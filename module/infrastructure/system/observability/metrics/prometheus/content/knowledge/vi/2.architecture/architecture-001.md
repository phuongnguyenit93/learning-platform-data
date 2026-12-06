# Luồng dữ liệu từ ứng dụng đến bộ thu thập, TSDB và truy vấn

## 1. Bức tranh kiến trúc

Prometheus là hệ thống giám sát dựa trên **chuỗi thời gian** (time series). Mỗi lần thu thập, Prometheus lấy các mẫu đo (sample) gồm **tên metric, tập nhãn (labels), giá trị và thời điểm**. Các mẫu được lưu trong cơ sở dữ liệu chuỗi thời gian (TSDB), sau đó có thể được đọc bằng PromQL, hiển thị trên Grafana hoặc dùng để đánh giá cảnh báo.

Trong kiến trúc thông dụng, ứng dụng cung cấp số liệu qua HTTP endpoint `/metrics`. **Prometheus chủ động gọi endpoint theo chu kỳ** (mô hình *pull*); ứng dụng không cần mở kết nối để đẩy từng phép đo về Prometheus. Nếu dịch vụ không hỗ trợ định dạng Prometheus, một **exporter** có thể chuyển số liệu từ hệ thống đó thành endpoint tương thích.

```mermaid
flowchart LR
    A["Ứng dụng<br/>Instrumentation"] --> B["Endpoint /metrics<br/>hoặc exporter"]
    D["Service discovery<br/>và cấu hình target"] --> E["Target relabeling"]
    E --> F["Scrape theo chu kỳ"]
    B --> F
    F --> G["Metric relabeling"]
    G --> H["Prometheus TSDB<br/>Head, WAL, blocks"]
    H --> I["PromQL / HTTP API"]
    I --> J["Grafana / Dashboard"]
    H --> K["Recording & alerting rules"]
    K -->|Recording: ghi series mới| H
    K -->|Alert: gửi thông báo| L["Alertmanager"]
    H -.->|Remote write: tùy chọn| M["Kho lưu trữ từ xa"]
```

Sơ đồ có **hai nhánh đầu vào** của một lần scrape: nhánh bên trái tạo số liệu tại ứng dụng; nhánh discovery xác định **địa chỉ nào** Prometheus cần gọi và gắn **nhãn nhận diện** cho target. Chỉ khi hai nhánh gặp nhau, một scrape cụ thể mới xảy ra.

| Thành phần | Nhận đầu vào | Vai trò và đầu ra |
| --- | --- | --- |
| Instrumentation / exporter | Sự kiện, trạng thái của ứng dụng hoặc hệ thống | Cập nhật counter, gauge, histogram; công bố mẫu đo qua `/metrics` |
| Service discovery | Target tĩnh, Kubernetes, cloud, file discovery… | Tạo danh sách endpoint có thể scrape, kèm metadata |
| Target relabeling | Địa chỉ và metadata của target | Giữ/bỏ target, biến đổi nhãn trước khi kết nối |
| Scrape manager | Các target sau relabel | Gửi HTTP request định kỳ, phân tích kết quả, tạo metric sức khỏe scrape |
| Metric relabeling | Những series vừa lấy được | Lọc/đổi nhãn các mẫu **trước khi ghi TSDB** |
| TSDB | Mẫu đo đã qua xử lý | Ghi, lập chỉ mục, lưu theo thời gian, hỗ trợ truy vấn |
| Query engine và rule evaluator | Series trong TSDB | Thực thi PromQL cho API, dashboard, recording rule và alerting rule |

## 2. Từ hành vi ứng dụng đến endpoint `/metrics`

Ví dụ một API nhận HTTP request. Mã instrumentation tăng `http_requests_total` sau mỗi request; bộ đo thời gian phản hồi có thể là histogram `http_request_duration_seconds`. Khi Prometheus gọi `/metrics`, ứng dụng xuất ra **giá trị hiện tại** của các bộ đo, chứ không phải một danh sách từng request.

```text
# HELP http_requests_total Total HTTP requests processed.
# TYPE http_requests_total counter
http_requests_total{method="GET",route="/orders/:id",status="200"} 1248
http_requests_total{method="POST",route="/orders",status="500"} 7

# HELP active_requests Number of requests currently being processed.
# TYPE active_requests gauge
active_requests{route="/orders/:id"} 3
```

Ba ý cần phân biệt:

- **Metric name** biểu diễn đại lượng đang đo (ví dụ `http_requests_total`); **labels** chia đại lượng đó thành các chuỗi thời gian độc lập. Trong ví dụ, mỗi tổ hợp `method`, `route`, `status` tạo một series khác nhau.
- **Counter** thường tăng dần trong vòng đời tiến trình và có thể về 0 khi tiến trình khởi động lại; truy vấn tốc độ phải xử lý reset bằng `rate()` hoặc `increase()`. **Gauge** có thể tăng, giảm tùy trạng thái. Histogram có các series `_bucket`, `_sum`, `_count` để hỗ trợ phân tích phân bố.
- Endpoint trả về định dạng exposition. Thông thường Prometheus gắn thời điểm scrape cho mẫu; không nên tự gắn timestamp vào từng mẫu nếu không có nhu cầu đặc biệt. Endpoint chỉ là nơi đọc trạng thái metric, không phải nơi lưu lịch sử TSDB.

Với phần mềm không thể tự instrumentation (máy chủ Linux, cơ sở dữ liệu, thiết bị mạng), có thể dùng `node_exporter`, exporter cho database hoặc exporter tương ứng. Exporter đọc nguồn gốc dữ liệu, rồi công bố thành `/metrics` cho Prometheus scrape.

## 3. Target discovery và relabeling quyết định *scrape ở đâu*

Prometheus tổ chức các endpoint thành **scrape targets**. Target có địa chỉ kết nối (thường là `host:port`), đường dẫn, scheme và các nhãn. Danh sách target có thể được khai báo tĩnh hoặc cập nhật động từ Kubernetes, cloud API, Consul, file discovery…

Ở giai đoạn **service discovery**, Prometheus thu thập danh sách địa chỉ và metadata. **`relabel_configs`** được chạy *trước khi gửi HTTP request*, cho phép chọn target, viết lại địa chỉ, đổi đường dẫn/port hoặc chuẩn hóa các nhãn định danh. Những nhãn nội bộ có tiền tố `__` chủ yếu phục vụ cấu hình trong giai đoạn này; phần lớn không được lưu như nhãn metric.

Prometheus thường gắn hai nhãn cơ bản:

- `job`: nhóm target có chung cấu hình scrape, chẳng hạn `api`.
- `instance`: định danh của target, mặc định dựa trên địa chỉ sau khi xử lý relabeling nếu chưa được thiết lập.

Ví dụ cấu hình tối thiểu có hai instance API:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: api
    metrics_path: /metrics
    scrape_timeout: 10s
    static_configs:
      - targets:
          - api-1:8080
          - api-2:8080
        labels:
          environment: production
```

Với cấu hình này, Prometheus cố scrape mỗi instance khoảng 15 giây một lần. Series xuất ra từ ứng dụng sẽ được phân biệt thêm bằng `job="api"`, `instance="api-1:8080"` hoặc `instance="api-2:8080"`, và `environment="production"`. Các nhãn từ target giúp truy vấn gộp hoặc lọc theo nguồn số liệu.

**Hai loại relabeling không cùng vị trí trong pipeline:**

| Cấu hình | Thời điểm chạy | Tác dụng tiêu biểu |
| --- | --- | --- |
| `relabel_configs` | Sau discovery, **trước scrape** | Loại hẳn target, đổi endpoint, ánh xạ metadata thành nhãn |
| `metric_relabel_configs` | **Sau scrape**, trước TSDB | Loại một metric/series, đổi hoặc xóa nhãn của mẫu đo |

Ví dụ `metric_relabel_configs` có thể bỏ các metric debug xuất ra từ API:

```yaml
# Đặt bên trong scrape_configs của job tương ứng
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'debug_.*'
    action: drop
```

Cấu hình này **không giảm số byte API trả về trong HTTP response**; Prometheus vẫn tải và phân tích response rồi mới bỏ mẫu trước khi lưu. Muốn giảm lưu lượng scrape và tải phía ứng dụng, cần kiểm soát metric tại nguồn hoặc thay đổi chính danh sách target. Các metric tự sinh của Prometheus như `up` không chịu bộ lọc `metric_relabel_configs`.

## 4. Một chu kỳ scrape diễn ra như thế nào?

Mỗi target được Prometheus lên lịch theo `scrape_interval`; một lượt thu thập có thể diễn ra theo trình tự:

1. Xác định URL, labels, timeout và các thông số của target đã qua target relabeling.
2. Gửi HTTP request tới endpoint; nhận nội dung exposition từ ứng dụng/exporter.
3. Parse tên metric, labels, giá trị và các thông tin liên quan. Nếu request lỗi, timeout hoặc dữ liệu không hợp lệ khiến scrape thất bại, Prometheus ghi nhận trạng thái thất bại.
4. Kết hợp nhãn mục tiêu với nhãn của metric, áp dụng `metric_relabel_configs` lên các mẫu thu được.
5. Đưa mẫu hợp lệ vào TSDB cùng mốc thời gian, để các truy vấn và rules có thể nhìn thấy chúng.

Prometheus tạo `up{job="api",instance="..."}` với giá trị **1 khi scrape thành công, 0 khi thất bại**. Đây là metric về **khả năng thu thập**, không chứng minh API có xử lý nghiệp vụ thành công. `scrape_duration_seconds` thể hiện thời gian scrape và `scrape_samples_scraped` cho biết số mẫu nhìn thấy từ endpoint trước metric relabeling.

Ví dụ API vẫn phục vụ request nhưng mạng từ Prometheus đến `/metrics` bị chặn: `up=0` dù ứng dụng có thể đang chạy. Ngược lại, `up=1` trong khi tỷ lệ HTTP 500 tăng mạnh: endpoint metrics hoạt động nhưng nghiệp vụ đang có lỗi.

### Nhãn và thời gian làm nên một chuỗi

Prometheus phân biệt series dựa trên **tên metric + toàn bộ tập nhãn**. Hai mẫu cùng tổ hợp nhãn nhưng có timestamp khác nhau là hai điểm trên *cùng một series*. Khi instance khởi động lại, counter có thể giảm đột ngột; `rate()` được thiết kế để xử lý sự giảm do reset trong cửa sổ tính toán.

Nếu target ngừng được scrape, không có điểm dữ liệu nghiệp vụ mới được ghi cho target đó; truy vấn instant sau một khoảng thời gian có thể không còn trả về series cũ do cơ chế staleness/lookback. Vì vậy, **thiếu dữ liệu** khác với **giá trị bằng 0**. Dashboard và cảnh báo phải tính đến điều này.

## 5. Dữ liệu đi vào TSDB và được truy vấn ra sao?

Prometheus TSDB vận hành tại server Prometheus. Khi nhận các mẫu đo, dữ liệu mới được duy trì trong **head block** và được ghi vào **write-ahead log (WAL)** để hỗ trợ phục hồi sau sự cố. Dữ liệu được tổ chức thành các chunk và chuyển thành các block bền vững trên đĩa; block ban đầu thường bao phủ khoảng **2 giờ**, sau đó có thể được compact thành block lớn hơn. Index giúp tìm series bằng tên metric và labels, còn chunk giúp đọc các giá trị theo khoảng thời gian.

```mermaid
flowchart LR
    A["Scraped samples"] --> B["TSDB head<br/>series + chunks"]
    A --> C["WAL<br/>khôi phục sau crash"]
    B --> D["Persisted blocks<br/>chunks + index"]
    D --> E["Compaction<br/>và retention"]
    B --> F["PromQL engine"]
    D --> F
```

**Retention** quyết định thời gian hoặc dung lượng dữ liệu cục bộ được giữ lại. TSDB tối ưu cho dữ liệu chuỗi thời gian, nhưng mỗi series mới cũng tốn RAM, index và đĩa; số series hoạt động phụ thuộc mạnh vào **cardinality** của labels. `remote_write` có thể gửi mẫu đo sang hệ thống lưu trữ ngoài phục vụ mục tiêu lưu trữ lâu dài hoặc tập trung; việc này là nhánh bổ sung và không làm mất vai trò TSDB cục bộ trong luồng scrape thông thường.

**PromQL** truy vấn trực tiếp các series mà Prometheus có thể đọc. Một *instant query* đánh giá biểu thức tại một thời điểm; *range query* đánh giá lặp lại nhiều thời điểm để vẽ đồ thị. Các biểu thức thường áp dụng bộ lọc label, tính tốc độ, tính tỷ lệ và tổng hợp nhiều instance.

```promql
# Một series up cho từng instance
up{job="api"}

# Tốc độ request/giây của cả job API, gộp mọi instance
sum(rate(http_requests_total{job="api"}[5m]))

# Tỷ lệ lỗi 5xx trong 5 phút, theo route
sum by (route) (rate(http_requests_total{job="api",status=~"5.."}[5m]))
/
sum by (route) (rate(http_requests_total{job="api"}[5m]))
```

Ở biểu thức trên, `rate(...[5m])` sử dụng **các mẫu trong cửa sổ 5 phút**, không lấy hiệu đơn giản của hai giá trị hiển thị; `sum` gộp các instance. Cửa sổ cần đủ dài so với `scrape_interval` để có đủ điểm và tránh biểu đồ chập chờn. Phép chia không có mẫu số hợp lệ có thể tạo ra kết quả thiếu dữ liệu hoặc giá trị không hữu hạn; dashboard/rule thực tế cần kiểm tra cả lưu lượng.

Grafana dùng **Prometheus làm data source** và gọi HTTP API để chạy PromQL, sau đó biến kết quả thành biểu đồ/bảng. Grafana không cần truy cập file TSDB trực tiếp. Một dashboard có thể cập nhật liên tục nhưng độ mới vẫn bị giới hạn bởi thời điểm scrape, chu kỳ refresh và độ trễ đánh giá truy vấn.

## 6. Recording rules và alerting rules nằm ở đâu?

Prometheus đánh giá rules theo `evaluation_interval` hoặc chu kỳ của từng rule group. Cả hai loại rule đều **đọc dữ liệu từ TSDB bằng PromQL**, nhưng đầu ra khác nhau:

- **Recording rule** lưu kết quả biểu thức thành **series mới** trong TSDB (chẳng hạn `job:http_requests:rate5m`). Nhờ vậy, dashboard hoặc rule khác có thể tái sử dụng kết quả đã tính thay vì chạy lại phép gộp nặng.
- **Alerting rule** đánh giá điều kiện (chẳng hạn target mất kết nối liên tục trong 5 phút), theo dõi thời gian duy trì qua `for` và tạo trạng thái alert. Khi đã cấu hình Alertmanager, Prometheus gửi alert tới đó để nhóm, khử lặp, định tuyến và thông báo.

```yaml
groups:
  - name: api-observability
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total{job="api"}[5m]))

      - alert: ApiMetricsTargetDown
        expr: up{job="api"} == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được metrics từ {{ $labels.instance }}"
```

Đoạn trên là **nội dung file rules**; để có hiệu lực, Prometheus phải tham chiếu file qua `rule_files`, và muốn gửi thông báo thì phải cấu hình kết nối Alertmanager. Recording/alerting rules không chạy trong ứng dụng và không phải thành phần của endpoint `/metrics`.

## 7. Truy vết một request xuyên suốt pipeline

Giả sử có hai API instance, `api-1:8080` và `api-2:8080`, mỗi instance có counter riêng. Một request `GET /orders/42` thành công trên instance 1 sẽ tạo luồng sau:

1. Ứng dụng tăng counter cho `method="GET"`, `route="/orders/:id"`, `status="200"` trên instance 1.
2. Đến lượt scrape kế tiếp, Prometheus gọi `http://api-1:8080/metrics`; API xuất giá trị counter mới.
3. Target của job `api` đã được gắn nhãn `instance="api-1:8080"`, `environment="production"`. Sau metric relabeling, Prometheus ghi mẫu counter mới vào head/WAL của TSDB.
4. Khi Grafana chạy `sum(rate(http_requests_total{job="api"}[5m]))`, query engine lấy các mẫu trong cửa sổ tương ứng từ head hoặc block, tính tốc độ riêng từng series rồi cộng kết quả cả hai instance.
5. Một recording rule dùng biểu thức tương tự có thể ghi series tổng hợp về TSDB; alerting rule có thể dùng cùng nguồn dữ liệu để phát hiện bất thường.

**Điểm then chốt:** từng API instance giữ **counter cục bộ**, Prometheus lấy snapshot định kỳ, TSDB bảo tồn lịch sử, và **PromQL tạo góc nhìn tổng hợp**. Nếu một instance có counter tăng từ 100 lên 160 giữa các lần scrape, Prometheus chỉ thấy các snapshot tại thời điểm scrape; hệ thống không có một bản ghi riêng cho từng request.

## 8. Quan sát và xử lý lỗi theo từng chặng

| Triệu chứng | Kiểm tra ở chặng nào | Hướng xử lý |
| --- | --- | --- |
| Target không xuất hiện trong trang Targets | Service discovery / `relabel_configs` | Kiểm tra danh sách service, selector, relabel loại nhầm target |
| Target có mặt nhưng `up=0` | Kết nối và scrape | Kiểm tra URL `/metrics`, DNS, mạng, HTTP status, TLS, timeout, endpoint |
| `up=1` nhưng thiếu metric | Instrumentation và `metric_relabel_configs` | Kiểm tra metric tại endpoint, điều kiện tạo series, quy tắc drop |
| Series có nhiều nhãn hoặc quá nhiều series | Nguồn metric / nhãn sau relabel | Tránh `user_id`, `request_id`, URL động; dùng route dạng template, khống chế cardinality |
| Dashboard trống hoặc số liệu gián đoạn | TSDB / PromQL / thời gian | Kiểm tra bộ lọc `job`, `instance`, khoảng truy vấn, scrape interval, staleness, retention |
| Scrape chậm hoặc quá tải | Scrape manager / target / TSDB | Đo `scrape_duration_seconds`, số mẫu/target, thời gian endpoint trả lời và tải tài nguyên |
| Alert không gửi được thông báo | Rule evaluation / Alertmanager | Kiểm tra rule đang firing, kết nối Alertmanager, route, silence |

Có thể bắt đầu điều tra bằng trang **Status → Targets** và **Status → Service Discovery** của Prometheus, sau đó thử các biểu thức `up`, `scrape_duration_seconds`, `scrape_samples_scraped` và truy vấn metric nghiệp vụ trong giao diện Prometheus. Nếu nhãn chứa giá trị biến thiên cao, mỗi tổ hợp nhãn có thể sinh một series mới ở mỗi request; việc thêm nhiều instance hoặc rút ngắn `scrape_interval` càng làm tăng lượng mẫu được ghi. Chọn bộ nhãn ổn định là quyết định kiến trúc cần đưa ra từ lúc instrumentation.

## 9. Những nguyên tắc cần nhớ

1. **Ứng dụng/exporter công bố giá trị hiện tại**; Prometheus quyết định target và thời điểm lấy mẫu thông qua discovery, relabeling và lịch scrape.
2. **Target relabeling trước scrape; metric relabeling sau scrape, trước storage.** Vị trí áp dụng quyết định khả năng tiết kiệm chi phí mạng hoặc TSDB.
3. **TSDB lưu mẫu theo metric + labels + thời gian**; WAL, head, blocks, index và retention giải quyết các nhu cầu lưu, truy xuất, phục hồi và dọn dữ liệu.
4. **PromQL là lớp truy vấn chung** cho API, dashboard, recording rules và alerting rules. Grafana hỏi Prometheus qua API; Alertmanager xử lý thông báo từ alerts của Prometheus.
5. **`up=1` xác nhận scrape thành công**, còn sức khỏe nghiệp vụ phải đánh giá bằng metric chuyên biệt. Thiếu sample không đồng nghĩa giá trị bằng 0; thiết kế nhãn và cửa sổ truy vấn ảnh hưởng trực tiếp đến độ đúng và chi phí vận hành.
