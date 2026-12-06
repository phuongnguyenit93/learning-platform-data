# Giảm dữ liệu ở ứng dụng, lọc đích hoặc lọc mẫu đúng giai đoạn

## 1. Tình huống vận hành: TSDB phình to dù biểu đồ vẫn đơn giản

Giả sử nhóm SRE quản lý Prometheus cho một hệ thống thương mại điện tử. Mỗi service Java/Spring Boot xuất metrics ở `/actuator/prometheus`. Sau đợt triển khai mới, dashboard Grafana vẫn chỉ cần ba biểu đồ: request/s, tỷ lệ HTTP 5xx và p95 latency. Nhưng số series trong Prometheus tăng từ 100.000 lên hơn một triệu, dung lượng đĩa và WAL tăng, CPU scrape tăng và các truy vấn PromQL chậm đi.

Nhóm đưa ra bốn đề xuất:

1. Sửa ứng dụng để không xuất nhãn `order_id` và những metrics không dùng.
2. Bỏ scrape các Pod không thuộc môi trường production.
3. Giữ scrape mọi Pod nhưng dùng `metric_relabel_configs` để drop nhiều metric families.
4. Giữ nguyên mọi thứ ở Prometheus, chỉ giới hạn metric khi gửi tới remote storage hoặc chỉ lọc ở Grafana.

Cả bốn đều có thể hợp lý **trong một mục tiêu cụ thể**, nhưng chúng giải quyết chi phí ở **những giai đoạn khác nhau**. Chọn sai giai đoạn có thể tiết kiệm băng thông remote write nhưng không giảm dung lượng TSDB cục bộ, hoặc vô tình làm mất `up` của những target bắt buộc phải giám sát.

Bài thuộc chương **Hiệu năng** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Phạm vi liên kết các kỹ năng thu thập metrics chuỗi thời gian, scrape, discovery/relabeling, thiết kế nhãn, truy vấn PromQL, recording/alerting rules, lưu trữ TSDB và tích hợp Grafana. Trọng tâm là **giảm lượng dữ liệu ở đúng giai đoạn** mà vẫn giữ các tín hiệu vận hành có giá trị.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt chi phí **instrumentation/export**, **service discovery**, **network scrape**, **parse/relabel**, **local ingest**, **WAL/TSDB**, **remote write** và **query**.
- Ưu tiên sửa nhãn, metric families và histograms **tại ứng dụng/exporter** khi có thể.
- Dùng `relabel_configs` để lọc target **trước khi scrape**, tránh hẳn HTTP request tới target không cần.
- Dùng `metric_relabel_configs` để lọc samples **sau scrape nhưng trước local TSDB ingestion**.
- Dùng `write_relabel_configs` để giảm dữ liệu gửi remote endpoint, nhưng hiểu rằng nó **không giảm dữ liệu đã ingest local**.
- Phân biệt filtering với scrape frequency, sample/label/body limits, recording rules và Grafana panel filters.
- Kiểm tra tính hiệu quả bằng `up`, `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, `scrape_series_added` và metrics TSDB.
- Thiết kế rollout, rollback và runbook không làm mất khả năng quan sát hệ thống.

## 2. Sơ đồ các giai đoạn xử lý metrics

~~~mermaid
flowchart TD
    A["Ứng dụng / SDK / Exporter<br/>Tạo metrics + labels"] --> B["Service Discovery<br/>Targets ứng viên"]
    B --> C["relabel_configs<br/>Giữ/drop target"]
    C -->|"Targets được giữ"| D["HTTP scrape /metrics<br/>Tải và parse payload"]
    C -->|"Target bị drop"| X["Không scrape target"]
    D --> E["Gắn target labels<br/>metric_relabel_configs"]
    E -->|"Samples được giữ"| F["Local TSDB<br/>Head, WAL, blocks"]
    E -->|"Samples bị drop"| Y["Không ingest samples ấy"]
    F --> Q["PromQL / Recording rules<br/>Grafana dashboards"]
    F --> W["write_relabel_configs<br/>Lọc theo remote_write endpoint"]
    W --> R["Remote receiver / long-term storage"]
~~~

Sơ đồ là mô hình logic để chọn chiến lược, không phải danh sách mọi lớp nội bộ như cache, buffering hoặc WAL remote write. Điều quan trọng: **càng loại bỏ dữ liệu sớm, càng tránh được nhiều công đoạn phía sau**, nếu không làm mất tín hiệu cần thiết.

### 2.1. Bảng so sánh tác động chi phí

| Cách giảm dữ liệu | Diễn ra ở đâu? | Tránh tải payload scrape? | Tránh local TSDB ingest? | Giảm remote write? |
| --- | --- | --- | --- | --- |
| Không tạo metric/label ở nguồn | Instrumentation/exporter | Có, với dữ liệu không còn xuất | Có | Có |
| Không chọn target trong discovery | Bước tìm targets | Có nếu target không đi tới scrape | Có cho target ấy | Có |
| Drop target bằng `relabel_configs` | Trước HTTP scrape | Có | Có cho target ấy | Có |
| Drop samples bằng `metric_relabel_configs` | Sau tải/parse response | **Không** | Có với samples được drop | Có vì không ingest |
| Drop bằng `write_relabel_configs` | Trước gửi remote write | **Không** | **Không** | Có, theo endpoint |
| Chỉ filter trong PromQL/Grafana | Giai đoạn query/visualization | **Không** | **Không** | Không trực tiếp |
| Recording rule thay query phức tạp | Trong Prometheus rule engine | Không | Không; thường còn tạo series mới | Có thể thay chiến lược gửi nếu cấu hình thêm |
| Tăng `scrape_interval` | Trong scrape scheduling | Giảm số lần scrape theo thời gian | Thường giảm samples ingest theo thời gian | Thường giảm |
| `sample_limit`/`body_size_limit` | Hàng rào bảo vệ scrape | Không phải bộ lọc từng sample | Có thể làm **cả scrape thất bại** | Không có sample từ scrape lỗi |

Câu hỏi đầu tiên khi chọn biện pháp không phải “regex nào đẹp?”, mà là **muốn giảm loại chi phí nào, trong khi giữ lại tín hiệu nào?**

### 2.2. Khác biệt giữa target và series

- **Target:** một endpoint được scrape, ví dụ `checkout-a:8080/actuator/prometheus`.
- **Metric family:** tên metric và tập series liên quan, ví dụ `http_server_requests_seconds_*`.
- **Time series:** một metric name cùng **một bộ label name/value duy nhất**.
- **Sample:** một giá trị đo (float/native histogram) tại một thời điểm của một series.
- **Cardinality:** số lượng series khác nhau do metric names và các tổ hợp nhãn tạo ra.

Một target có thể xuất hàng chục nghìn series. Drop **một target** loại toàn bộ số liệu từ nó; drop **một metric family** chỉ loại những samples phù hợp. Vì vậy không thể dùng hai cách thay thế nhau mà không xét yêu cầu giám sát.

## 3. Tính trước bài toán cardinality và tốc độ ingest

### 3.1. Label combinations tạo ra series

Giả sử metric HTTP request có các dimensions:

~~~text
service:   1 giá trị trong dịch vụ đang xét
instance: 20 giá trị
route:    30 giá trị
method:    4 giá trị
status:    5 giá trị
~~~

Số tổ hợp *tiềm năng*:

~~~text
20 × 30 × 4 × 5 = 12.000 series
~~~

Không phải mọi tổ hợp đều xuất hiện trong thực tế; phép nhân là **cận ước lượng** khi mọi kết hợp có thể xuất hiện.

Nếu thêm một nhãn `order_id` có 100 giá trị trên mỗi tổ hợp, số series tiềm năng có thể lên tới:

~~~text
12.000 × 100 = 1.200.000 series
~~~

Số 100 order IDs là giả định minh họa; ID thực tế có thể tăng không giới hạn theo traffic. Đây là lý do Prometheus khuyến cáo không đưa user IDs, emails hoặc các trường cardinality cao vào metric labels.

### 3.2. Tốc độ tạo mẫu phụ thuộc số series và scrape interval

Nếu có khoảng 100.000 series, mỗi series xuất một float sample mỗi 15 giây:

~~~text
100.000 / 15 ≈ 6.667 samples/giây
~~~

Nếu thành 1.200.000 series:

~~~text
1.200.000 / 15 = 80.000 samples/giây
~~~

Đây chỉ là mô hình lý tưởng một sample/series/scrape. Series có thể vắng mặt trong scrape, histogram sinh nhiều series, stale markers và scrape failures làm kết quả khác. Tuy vậy phép tính giúp đánh giá mức độ tăng của **ingest rate, WAL, Head và disk**.

### 3.3. Mẫu nhiều không đồng nghĩa series nhiều

Một ứng dụng có ít series nhưng scrape mỗi giây có thể tạo **nhiều samples**; một ứng dụng với labels động có thể có rất nhiều **series ngắn sống** ngay cả khi số samples tương tự.

Cần theo dõi cả:

- **Active/head series:** số lượng đối tượng series.
- **Samples per scrape:** lượng mẫu mỗi target trả về.
- **New series/churn:** số chuỗi mới sinh ra theo thời gian.
- **Scrape duration/body size:** sức nặng thu thập.
- **Disk/WAL/compaction:** chi phí lưu trữ và phục hồi.
- **Query samples/latency:** chi phí tiêu thụ dữ liệu.

Đừng chỉ giảm số điểm Grafana rồi tuyên bố đã khắc phục cardinality.

## 4. Ưu tiên giảm dữ liệu ngay tại ứng dụng/exporter

Đây thường là điểm tối ưu **đầu tiên**, vì dữ liệu không được tạo/xuất sẽ không phải truyền qua mạng, parse, relabel, ghi WAL, lưu Head, compact hoặc gửi remote write.

### 4.1. Loại nhãn không giới hạn giá trị

**Không nên:**

~~~text
checkout_requests_total{
  method="GET",
  route="/orders/873928",
  user_id="user-100023",
  trace_id="0f17c9..."
}
~~~

**Nên:**

~~~text
checkout_requests_total{
  method="GET",
  route="/orders/{orderId}",
  outcome="success"
}
~~~

Chỉ dùng dimensions ổn định, có giới hạn giá trị và thật sự có ích cho việc nhóm/lọc SLO.

Những trường như `request_id`, `trace_id`, `order_id` nên đi vào **logs/traces hoặc exemplars phù hợp**, không vào nhãn time series theo mỗi request. Với exemplars, cũng cần tuân thủ khả năng, chi phí và chính sách dữ liệu của hệ thống đang dùng.

### 4.2. Bật đúng những metric families cần thiết

Ví dụ một ứng dụng xuất hàng trăm metrics debug không được dùng. Cân nhắc:

- Tắt collector/exporter không cần thiết.
- Không tạo metric per temporary resource khi không có nhu cầu vận hành.
- Tránh xuất trạng thái từng object nghiệp vụ có ID thay đổi liên tục.
- Ưu tiên số đếm tổng hợp theo các dimensions hữu hạn.
- Chọn histogram khi cần phân phối/SLO, nhưng không bật vô số buckets hoặc label combinations.

**Không tắt bừa** metrics về JVM/GC, HTTP errors, saturation hoặc queue nếu chúng phục vụ alerts và incident response. Hãy lập danh sách dashboard/rule dependencies trước khi loại metric.

### 4.3. Spring Boot / Micrometer: thiết kế nhãn đúng

Nếu ứng dụng dùng Micrometer, hãy tránh code kiểu:

~~~java
// Sai: tạo meter mới theo từng orderId.
Counter.builder("checkout_orders_processed")
    .tag("order_id", orderId)
    .register(meterRegistry)
    .increment();
~~~

Một phương án ổn định:

~~~java
// Đúng hơn: outcome thuộc tập giá trị hữu hạn.
String outcome = success ? "success" : "failure";
Counter.builder("checkout_orders_processed")
    .tag("outcome", outcome)
    .register(meterRegistry)
    .increment();
~~~

Các tên ở đây là **minh họa cho custom metric**. Trong một ứng dụng thật, đăng ký meter nên có quản lý phù hợp để không tạo nhiều lookup/đối tượng không cần thiết trên hot path. Nếu `outcome` nhận chuỗi exception tùy ý thì bản thân nó lại có thể thành nhãn cardinality cao; phải normalize về danh sách hữu hạn.

### 4.4. Chuẩn hóa URI trước khi metric được tạo

Khi ghi HTTP server metrics, nên ghi route template:

~~~text
uri="/api/orders/{id}"
~~~

thay vì path thực:

~~~text
uri="/api/orders/172783918"
~~~

Framework có thể hỗ trợ route templating theo phiên bản/instrumentation, nhưng **không tự giả định đã hoạt động**. Kiểm tra metrics ở `/actuator/prometheus` và thống kê số giá trị `uri` trên môi trường thật.

### 4.5. Giới hạn số nhãn bằng MeterFilter khi phù hợp

Micrometer có cơ chế `MeterFilter` để deny/rename hay giới hạn tags của một meter. Ví dụ ý tưởng Java:

~~~java
@Bean
MeterFilter limitHttpUris() {
    return MeterFilter.maximumAllowableTags(
        "http.server.requests", "uri", 100, MeterFilter.deny()
    );
}
~~~

Tên meter trong registry cần đối chiếu Spring Boot/Micrometer version và loại binder. Giới hạn tags là **hàng rào chặn bùng nổ**, không phải thay thế chuẩn hóa route labels; khi vượt ngưỡng, các series mới có thể bị **từ chối**, làm mất khả năng quan sát một phần traffic. Thiết kế đầy đủ cần telemetry về drops và thử nghiệm trước production.

### 4.6. Histogram buckets và cardinality

Classic histogram có các chuỗi liên quan như:

~~~text
http_request_duration_seconds_bucket{le="0.1",...}
http_request_duration_seconds_bucket{le="0.3",...}
http_request_duration_seconds_bucket{le="1",...}
http_request_duration_seconds_bucket{le="+Inf",...}
http_request_duration_seconds_sum{...}
http_request_duration_seconds_count{...}
~~~

Một histogram có 10 buckets cho một bộ nhãn tạo thêm nhiều series, rồi nhân tiếp theo `instance`, `route`, `method`, `status`. Chọn buckets theo SLO/độ chính xác cần thiết và chỉ bật histogram ở những metrics quan trọng. Native histograms có biểu diễn khác và cần tương thích exporter/Prometheus/remote backend; không đổi định dạng chỉ vì muốn giảm series khi chưa xác minh tương thích.

**Cân bằng:** xóa toàn bộ `_bucket` có thể làm hỏng `histogram_quantile()`, khiến alert p95 latency bị No data. Chi phí thấp hơn không có giá trị nếu mất tín hiệu SLO chính.

### 4.7. Khi không sở hữu source code

Với exporter bên thứ ba, có thể:

- Tắt các collectors qua flags/config được exporter hỗ trợ.
- Hạn chế số tài nguyên được exporter liệt kê nếu có tính năng filtering.
- Dùng recording/aggregation ở tầng trung gian chỉ khi backend thực sự hỗ trợ giảm dữ liệu trước khi Prometheus scrape.
- Dùng target/metric relabeling như biện pháp tiếp theo nếu không thể sửa source.

Không sửa text exposition bằng proxy tự viết không được kiểm thử; điều đó có thể gây format lỗi, metric name collision hoặc mất timestamp/histogram semantics.

## 5. Lọc cả target: `relabel_configs` trước scrape

`relabel_configs` nằm trong **scrape_config** và xử lý label set của những targets **trước khi Prometheus thực hiện HTTP scrape**.

### 5.1. Ví dụ static_configs cho môi trường prod và test

~~~yaml
scrape_configs:
  - job_name: checkout-mixed
    scrape_interval: 15s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-a:8080
          - checkout-b:8080
        labels:
          env: prod
          team: payments
      - targets:
          - checkout-test:8080
        labels:
          env: test
          team: payments

    relabel_configs:
      - source_labels: [env]
        regex: prod
        action: keep
~~~

Kết quả kỳ vọng:

| Target | `env` | Kết quả |
| --- | --- | --- |
| `checkout-a:8080` | prod | Giữ và scrape |
| `checkout-b:8080` | prod | Giữ và scrape |
| `checkout-test:8080` | test | Drop, **không scrape** |

Với 20.000 samples mỗi lần scrape từ target test, drop target sẽ tránh **cả network payload, parse, ingestion và remote write** cho target ấy.

**Hệ quả:** Prometheus không còn tạo `up` cho target bị drop như một active target. Nếu test/staging cũng cần observability, hãy chuyển chúng sang job hoặc Prometheus phù hợp, đừng âm thầm loại bỏ rồi diễn giải `up` trống là healthy.

### 5.2. Dùng metadata từ Service Discovery

Kubernetes Pod discovery cung cấp những nhãn nội bộ như:

~~~text
__meta_kubernetes_namespace
__meta_kubernetes_pod_name
__meta_kubernetes_pod_label_team
__meta_kubernetes_pod_annotation_prometheus_io_scrape
~~~

Một cấu hình minh họa:

~~~yaml
scrape_configs:
  - job_name: monitored-pods
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      - source_labels: [__meta_kubernetes_namespace]
        regex: production
        action: keep

      - source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_scrape
        regex: "true"
        action: keep

      - source_labels: [__meta_kubernetes_pod_label_team]
        regex: "payments|checkout"
        action: keep

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
        action: replace

      - source_labels: [__meta_kubernetes_pod_label_team]
        target_label: team
        action: replace
~~~

**Lưu ý:** đây chỉ là phần chính sách **lọc targets và gắn nhãn**. Để scrape Pods thực tế, cần xác định `__address__`, port, scheme, metrics path, target candidates và cơ chế annotation/ServiceMonitor phù hợp deployment. Không coi cấu hình minh họa là một scrape job production hoàn chỉnh cho mọi cluster. Nhiều Pod/container/ports có thể tạo candidates khác nhau; cần kiểm tra Service Discovery UI.

### 5.3. Vì sao nhãn `__meta_*` chỉ dùng trong target relabeling?

Prometheus gắn discovery metadata vào nhãn nội bộ trước target relabel. Những nhãn dạng `__meta_*` và các nhãn nội bộ liên quan được **loại bỏ sau giai đoạn target relabeling** trừ khi bạn copy thông tin cần dùng sang nhãn thông thường như `namespace`, `team`.

Không viết `metric_relabel_configs` rồi kỳ vọng vẫn nhìn thấy `__meta_kubernetes_pod_label_team`. Khi metric relabeling diễn ra, loại metadata này thường đã biến mất.

### 5.4. Target labels, `__address__` và `instance`

Một số nhãn nội bộ phục vụ định tuyến scrape:

- `__address__`: host:port mà Prometheus sẽ scrape.
- `__scheme__`: HTTP hoặc HTTPS.
- `__metrics_path__`: đường metrics endpoint.
- `__param_<name>`: tham số HTTP.
- `__tmp*`: nhãn tạm cho các bước relabel.

Sau khi target relabeling hoàn tất, nhãn bắt đầu bằng `__` thường bị loại, ngoại trừ các semantics nội bộ đã được xử lý. Nhãn `instance` thường được suy từ `__address__` nếu chưa được set.

Nếu rewrite `__address__` để dùng một proxy/exporter tập trung mà bỏ quên `instance`, nhiều targets có thể bị gộp nhầm danh tính. Thiết kế relabeling phải xét **source identity** và **scrape destination** riêng.

### 5.5. `keep`, `drop` và regex matching

Ví dụ:

~~~yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
~~~

Với `keep`, target chỉ còn khi chuỗi kết hợp từ `source_labels` khớp regex. Với `drop`, target bị loại khi regex khớp:

~~~yaml
relabel_configs:
  - source_labels: [env]
    regex: test|dev
    action: drop
~~~

Prometheus relabeling dùng regex kiểu RE2 và **mặc định full-match/anchored**. Nếu muốn khớp substring, cần regex bao phủ đủ ký tự, ví dụ `.*test.*`. Cú pháp `.*` quá rộng dễ drop nhầm targets; nên dùng các giá trị đã định nghĩa rõ.

### 5.6. Mỗi rule xử lý theo đúng thứ tự

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
    action: replace

  - source_labels: [namespace]
    regex: production
    action: keep
~~~

Rule thứ hai thấy nhãn `namespace` vì rule đầu đã tạo nó. Đảo thứ tự có thể làm `keep` không khớp và drop hết candidates.

Với nhiều `source_labels`, các values thường được nối bằng `separator` mặc định là dấu `;`. Ví dụ `[namespace, team]` có thể tạo chuỗi `production;payments`; regex phải khớp biểu diễn đó.

### 5.7. Chi phí được cắt và khả năng quan sát bị mất

Target filtering tránh toàn bộ scrape của target bị loại, nhưng cũng làm mất:

- `up` và `scrape_duration_seconds` cho target ấy.
- Metrics vận hành mà có thể chỉ target đó cung cấp.
- Dữ liệu dùng bởi alerts, service-level recording rules hoặc capacity dashboard.
- Khả năng nhận biết target ấy thực sự down hay đã bị discovery policy loại.

Trước rollout, kiểm tra target inventory, owner của scrape job và các alarms về expected targets. Nếu cần biết một target đã bị drop, sử dụng Service Discovery/Targets UI và đối chiếu expected inventory.

## 6. Lọc samples: `metric_relabel_configs` sau scrape, trước ingest

Khi phải giữ một target để giám sát nhưng không muốn ingest tất cả metrics mà nó xuất, dùng `metric_relabel_configs`.

### 6.1. Ví dụ loại metric family không cần thiết

~~~yaml
scrape_configs:
  - job_name: checkout
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-a:8080

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_request_payload_bytes|temporary_cache_object_count"
        action: drop
~~~

Prometheus vẫn:

1. Gửi HTTP request tới `checkout-a:8080/actuator/prometheus`.
2. Tải response và parse metrics.
3. Gắn các labels cần thiết, chạy `metric_relabel_configs`.
4. **Không ingest** samples có tên khớp regex vào local TSDB.
5. Ingest các samples khác còn hợp lệ.

Vì drop xảy ra **sau network scrape**, không nói “metric relabeling giảm băng thông scrape” — payload gốc vẫn được truyền. Nhưng nó có thể giảm lượng samples vào Head/WAL/TSDB và remote write.

### 6.2. Lọc theo `__name__` nhưng phải hiểu family

Một classic histogram:

~~~text
http_request_duration_seconds_bucket
http_request_duration_seconds_sum
http_request_duration_seconds_count
~~~

Nếu loại riêng `_bucket` nhưng giữ `_sum`/`_count`, bạn vẫn có thể tính mean từ sum/count, nhưng **không còn đủ bucket series cho classic histogram p95**.

Đừng drop chỉ bằng regex `.*bucket.*` trên toàn hệ thống nếu cảnh báo latency dùng `histogram_quantile()`. Hãy lập allowlist/denylist dựa trên những metric families thực sự không cần, kèm consumer dependency map.

### 6.3. Giữ whitelist metric names — có rủi ro

Ví dụ *chỉ dùng khi có inventory rõ ràng*:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "http_requests_total|process_resident_memory_bytes|jvm_memory_used_bytes"
    action: keep
~~~

Chính sách này drop mọi metric khác được scrape từ target. Ưu điểm: có thể giảm ingest mạnh. Nhược điểm: metric mới hữu ích sau nâng cấp ứng dụng/exporter sẽ **âm thầm không có trong TSDB**.

Nếu môi trường cần thay đổi metric names thường xuyên, whitelist chặt có thể khiến mất data mỗi lần deploy. Đặt kiểm thử/monitoring `scrape_samples_post_metric_relabeling`, xác nhận `up` và owner phê duyệt danh sách cần giữ.

### 6.4. Không áp dụng cho `up` và các series tự sinh

Tài liệu Prometheus nói rõ `metric_relabel_configs` **không áp dụng cho các time series tự động tạo ra như `up`**.

Do đó:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: up
    action: drop
~~~

**không** dùng được để xóa `up` theo cách bạn kỳ vọng. Các metric tự sinh về scrape health được tạo bởi Prometheus, không phải metric từ response exporter trong giai đoạn metric relabeling.

Nếu cần ngừng scrape target hoàn toàn, hãy dùng target filtering. Đừng nhầm `up=0` với `up` không còn vì target bị drop.

### 6.5. Lọc theo nhãn mẫu

Giả sử exporter cung cấp:

~~~text
application_task_events_total{service="checkout",stage="debug"} 150
application_task_events_total{service="checkout",stage="business"} 870
~~~

Có thể drop chỉ series debug:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__, stage]
    separator: ";"
    regex: "application_task_events_total;debug"
    action: drop
~~~

Thứ tự source labels và separator phải khớp giá trị thực. Nếu nhãn `stage` vắng mặt, chuỗi ghép khác; không tự áp dụng rule theo ý định thay cho kiểm thử.

### 6.6. `labeldrop` và `labelkeep` không giống drop samples

Ví dụ:

~~~yaml
metric_relabel_configs:
  - regex: "request_id"
    action: labeldrop
~~~

Nó **xóa nhãn** khỏi các samples, không drop samples đó. Nguy cơ: hai series ban đầu khác nhau **chỉ bởi request_id** có thể trở thành một label set sau relabel. Khi nhiều samples cùng timestamp tạo cùng label set, có thể phát sinh lỗi duplicate/out-of-order hoặc các tình huống xung đột dữ liệu.

**Không giải quyết nhãn cardinality động bằng cách xóa nhãn mù quáng sau scrape.** Thiết kế instrumentation đúng trước khi tạo series sẽ tránh lãng phí CPU và tránh collision. Nếu dùng labeldrop/labelkeep, phải chứng minh resulting label sets vẫn duy nhất và giữ ý nghĩa các dimensions.

### 6.7. Metric relabeling không phải giải pháp giảm CPU exporter

Exporter vẫn tính/định dạng và trả toàn bộ metrics trước khi Prometheus drop một phần. Nếu vấn đề là exporter mất 10 giây để render response hoặc payload quá lớn, **lọc ở nguồn/collector hoặc drop target** có tác động rõ hơn.

Metric relabeling phù hợp khi scrape target vẫn quan trọng và không thể tắt một số metrics ở nguồn; khi ấy mục tiêu chính là **giảm local ingest/storage**, không phải giảm nguồn tạo dữ liệu.

## 7. `write_relabel_configs`: lọc trước remote write

Prometheus có thể lưu dữ liệu cục bộ rồi gửi samples tới một remote backend dài hạn, ví dụ một hệ thống tương thích remote write. Dữ liệu được lọc bằng `write_relabel_configs` nằm ở một giai đoạn **sau local ingestion**, trước khi gửi tới từng remote endpoint.

### 7.1. Ví dụ chỉ gửi metrics ứng dụng

~~~yaml
remote_write:
  - url: https://remote-metrics.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "checkout_.*|http_requests_total"
        action: keep
~~~

URL là **placeholder minh họa**, không phải endpoint đang hoạt động. Phải cấu hình TLS/auth/tenant và secret management thật trước khi dùng.

Tác động:

- Local Prometheus **vẫn scrape và ingest** cả metric families ngoài whitelist.
- Các series bị loại ở remote write **vẫn có thể hiện diện trong local TSDB**.
- Remote endpoint chỉ nhận samples phù hợp whitelist (ngoại trừ hành vi metadata/remote write version cụ thể cần kiểm chứng).
- Chi phí egress/remote storage có thể giảm; CPU/memory/disk cục bộ **không được tối ưu ở các bước trước** chỉ vì thêm rule này.

### 7.2. Mỗi remote endpoint có thể có chính sách khác

~~~yaml
remote_write:
  - url: https://short-term.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [team]
        regex: payments
        action: keep

  - url: https://archive.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "business_.*"
        action: keep
~~~

Có thể lọc khác nhau theo mục tiêu remote receiver. Tuy nhiên việc gắn nhãn `team` cần ổn định trên samples và khớp policies; nếu thiếu nhãn, rule `keep` có thể loại hết series ngoài ý muốn.

Không đặt bearer token thật trong các ví dụ YAML; remote write có tính bảo mật và chi phí network riêng.

### 7.3. Remote write và external labels

Prometheus hỗ trợ `external_labels` để phân biệt cluster/replica khi gửi dữ liệu ra ngoài. Tài liệu hiện hành cho biết write relabeling được áp dụng **sau external labels**.

Điều này có nghĩa `write_relabel_configs` có thể dùng external label dimensions theo cấu hình thực, nhưng không nên dựa vào những nhãn chưa tồn tại tại thời điểm rule chạy.

### 7.4. `alert_relabel_configs` không lọc metric samples

Ngoài `relabel_configs`, `metric_relabel_configs` và `write_relabel_configs`, Prometheus có `alert_relabel_configs` trước khi gửi alerts tới Alertmanager.

Đó là **một pipeline khác**: nó thay đổi label set của alert, không giảm samples được scrape hay lưu trong TSDB. Không chuyển nhầm cấu hình để tối ưu ingest sang `alert_relabel_configs`.

## 8. Chọn giai đoạn đúng: ma trận quyết định

| Triệu chứng/đích tối ưu | Can thiệp ưu tiên | Vì sao? |
| --- | --- | --- |
| Label `user_id` sinh hàng triệu series | Sửa instrumentation/source labels | Ngăn tạo series ngay từ đầu |
| Exporter có nhiều collectors không dùng | Tắt collector tại exporter | Giảm render, network, parser, ingest |
| Prometheus scrape nhầm dev/staging | Target discovery filter/`relabel_configs` | Không scrape endpoint không thuộc phạm vi |
| Một target phải giữ `up` nhưng có metrics debug thừa | `metric_relabel_configs` | Vẫn giữ target health, giảm local ingest của metrics thừa |
| Local TSDB nhỏ, remote storage đang quá đắt | `write_relabel_configs` | Giảm gửi/lưu remote theo nhu cầu |
| CPU/network scrape quá cao, metric relabel đã drop 90% | Sửa exporter/source hoặc target selection | Metric relabel vẫn phải tải/parse payload |
| Chỉ biểu đồ trả quá nhiều series | Tối ưu PromQL/recording rules và labels | Giảm query output; xem cả ingest nếu cần |
| Target trả payload quá lớn, scrape bị timeout | Bớt metrics tại nguồn, điều chỉnh collectors | Giảm chi phí trước network/parse |
| Series churn cao khi rollout | Ổn định labels, instrumentation, discovery | Tránh tạo identity mới không cần thiết |
| Remote write chậm trong khi local vẫn tốt | Kiểm tra remote filters/queue/network/backend | Phân biệt bottleneck remote và TSDB |
| Cần giảm số samples/giây nhưng giữ tất cả families | Cân nhắc `scrape_interval` theo SLO | Bớt lần scrape, giảm độ phân giải |
| Cần bảo vệ khỏi exporter runaway | `sample_limit`/`label_limit` phù hợp | Hàng rào fail scrape, không phải tối ưu thường xuyên |

### 8.1. Một quyết định cần có bằng chứng về metric dependencies

Trước khi drop metric, kiểm tra:

- Những dashboards nào đang dùng metric?
- Alerting/recording rules nào phụ thuộc nó?
- Runbook cần metric này khi sự cố diễn ra không?
- Có team hoặc remote consumer nào khác phụ thuộc?
- Có metric thay thế cung cấp cùng ý nghĩa/đơn vị không?
- Nếu metric biến mất, có alert `absent()` hoặc telemetry coverage để phát hiện không?

Một metric không xuất hiện trong dashboard hiện tại vẫn có thể rất quan trọng khi điều tra sự cố hiếm gặp.

## 9. Các giới hạn `sample_limit`, `label_limit` và `body_size_limit`

Các limits trong `scrape_config` là **hàng rào bảo vệ** khi một target đột ngột xuất quá nhiều dữ liệu. Chúng không phải “drop bớt samples và lưu phần còn lại” theo nghĩa thông thường.

### 9.1. Ví dụ cấu hình limits

~~~yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: [checkout-a:8080]

    sample_limit: 50000
    label_limit: 30
    label_name_length_limit: 128
    label_value_length_limit: 512
    body_size_limit: 20MB
~~~

Các ngưỡng trên chỉ minh họa, phải tính theo exporter và nhu cầu thực tế. Một exporter Java có nhiều histogram buckets có thể cần giới hạn khác node-exporter; đặt quá thấp có thể làm scrape fail liên tục.

### 9.2. Nếu vượt sample limit, **cả scrape thất bại**

Tài liệu Prometheus quy định `sample_limit` áp dụng cho số samples **sau metric relabeling**. Nếu vượt giới hạn, **toàn bộ scrape được coi là thất bại**, không phải chỉ lấy 50.000 samples đầu rồi bỏ phần còn lại.

Khi một scrape fail, `up` cho target tương ứng có thể thành `0` và metrics ứng dụng không được ingest ở lần đó. Đặt limit không phù hợp có thể làm mất khả năng giám sát thay vì tiết kiệm an toàn.

### 9.3. Limits cho labels

- `label_limit`: số labels tối đa **trên mỗi sample** sau metric relabeling.
- `label_name_length_limit`: độ dài tối đa của từng label name, tính bằng **bytes**.
- `label_value_length_limit`: độ dài tối đa từng label value, cũng tính bằng bytes.

Nếu một sample vượt giới hạn sau metric relabeling, scrape có thể bị đánh dấu thất bại toàn bộ. Ký tự UTF-8 có thể dùng nhiều byte; không nhầm “512 bytes” với 512 ký tự Unicode.

### 9.4. `body_size_limit` diễn ra sớm hơn và có thể là tính năng experimental

Giới hạn body kiểm tra kích thước **response body chưa nén**. Nếu vượt, scrape bị fail — không phải Prometheus parse rồi chọn đúng 20 MB đầu.

Tài liệu Prometheus mô tả `body_size_limit` là tính năng **experimental** ở một số phiên bản. Kiểm tra phiên bản/chế độ bật tính năng trước khi đưa vào production.

### 9.5. `target_limit` bảo vệ số targets, không giảm mỗi target

Một job có thể cấu hình giới hạn số unique targets sau relabeling. Khi vượt, Prometheus có thể đánh dấu targets vượt giới hạn là failed mà không scrape, theo semantics/version cụ thể; tài liệu đánh dấu tùy chọn này experimental.

Đây không thay thế việc viết discovery selector đúng. Nếu một controller tạo 50.000 targets không cần thiết, nên sửa Service Discovery/target filtering trước khi dùng limit để chặn ngọn.

### 9.6. Scrape timeout và interval không phải bộ lọc labels

Ví dụ:

~~~yaml
scrape_interval: 30s
scrape_timeout: 10s
~~~

Nó thay đổi lịch thu thập và thời gian được phép cho một lần scrape. Nếu scrape timeout, toàn bộ lần scrape có thể thất bại. Giảm tần suất có thể giảm samples/giây, nhưng mất độ phân giải và phát hiện thay đổi chậm hơn.

Không tăng interval chỉ để che một exporter quá chậm mà chưa xem nguyên nhân và SLO. Với counter rate, cửa sổ `rate(...[5m])` cần đủ samples sau khi đổi interval.


## 10. Đo lường hiệu quả bằng metrics scrape và TSDB

### 10.1. Các metrics theo target

Prometheus tự tạo những metric quan sát lần scrape, thường gồm:

| Metric | Ý nghĩa |
| --- | --- |
| `up` | 1 khi scrape thành công; 0 khi scrape thất bại |
| `scrape_duration_seconds` | Thời lượng scrape |
| `scrape_samples_scraped` | Số samples target trả về ở lần scrape |
| `scrape_samples_post_metric_relabeling` | Số samples còn lại sau metric relabel |
| `scrape_series_added` | Số series mới được thêm trong lần scrape theo ngữ nghĩa metric |

Các metric này mô tả lần scrape; chúng không đồng nghĩa samples/giây hay tổng active series. Tùy phiên bản, có thể cần kiểm tra tài liệu và dữ liệu thực trước khi dùng.

### 10.2. Đo trước và sau metric relabeling

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

Một target được ví dụ:

~~~text
Samples exposed:         20.000
Samples after relabel:    8.000
Samples dropped:         12.000
Tỷ lệ dropped = 12.000 / 20.000 = 60%
~~~

Truy vấn chênh lệch:

~~~promql
clamp_min(
  scrape_samples_scraped{job="checkout"}
  - scrape_samples_post_metric_relabeling{job="checkout"},
  0
)
~~~

Với các scrape-generated metrics chuẩn của cùng target, nhãn `job/instance` thường khớp. Nếu có aggregation/relabeling đặc biệt, phải xác minh vector matching trước khi tin kết quả.

Tỷ lệ giữ lại, có guard tránh chia cho 0:

~~~promql
(
  100 *
  scrape_samples_post_metric_relabeling{job="checkout"}
  /
  scrape_samples_scraped{job="checkout"}
)
and on(job,instance)
(
  scrape_samples_scraped{job="checkout"} > 0
)
~~~

Đơn vị **phần trăm samples được giữ lại**. Khi target biến mất khỏi discovery, cả hai metrics có thể biến mất; vector rỗng không có nghĩa target đã “lọc 100% đúng”.

### 10.3. Tổng hợp theo job

~~~promql
sum by(job) (
  scrape_samples_scraped{job=~"checkout|payment"}
)
~~~

~~~promql
sum by(job) (
  scrape_samples_post_metric_relabeling{job=~"checkout|payment"}
)
~~~

Đây là tổng **samples của lần scrape quan sát** trên những target có series, không phải samples/s. Nếu toàn job scrape mỗi 15 giây và ổn định, có thể ước lượng:

~~~text
samples/s ≈ total samples per scrape / 15
~~~

Khi các targets có scrape intervals khác nhau hoặc mất scrape, phép chia chung không còn chính xác.

### 10.4. Scrape duration

~~~promql
scrape_duration_seconds{job="checkout"}
~~~

Nếu metric relabeling loại 80% samples nhưng scrape duration gần như không giảm, điều đó phù hợp vì exporter vẫn tạo payload và Prometheus vẫn tải/parse response.

Nếu tắt collector tại nguồn, scrape duration và payload **có thể** giảm thêm. Tuy nhiên mức giảm thực phụ thuộc CPU exporter, serialization, HTTP compression, network latency và cache.

### 10.5. Head series và ingestion

~~~promql
prometheus_tsdb_head_series
~~~

Metric này theo dõi số Head series của **Prometheus instance**, không chỉ một job. Series đã từng được ingest có thể tiếp tục tồn tại một thời gian, nên không nhất thiết giảm tức thì sau khi lọc.

Với counter nếu có ở phiên bản đang chạy:

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Trả **samples/giây** được append vào Head. Không viết `rate(scrape_samples_scraped[5m])` rồi gọi là ingest rate: `scrape_samples_scraped` là gauge.

Theo dõi thêm:

~~~promql
sum by(job) (scrape_series_added)
~~~

Giá trị này giúp thấy series mới/churn theo lần scrape, không phải một counter cộng dồn.

### 10.6. Xác minh độ phủ targets

~~~promql
count by(job) (up)
~~~

đếm targets có sample `up` hiện diện; còn:

~~~promql
sum by(job) (up)
~~~

đếm những series có giá trị `up=1`. Khi target bị lọc trước scrape, nó **không trở thành `up=0`** mà có thể không còn series. Giám sát expected target inventory bằng nguồn độc lập để phát hiện đối tượng bắt buộc bị mất.

### 10.7. Kỳ vọng tác động sau thay đổi

| Can thiệp | Samples scraped | Post-metric-relabel | Local ingest | Đọc kết quả |
| --- | --- | --- | --- | --- |
| Tắt metric tại nguồn | Giảm | Giảm | Giảm | Có thể giảm cả network và CPU exporter |
| Drop target | Mất series scrape metric cho target | Mất series | Không ingest target | Coverage thay đổi |
| Metric relabel drop | Gần như không đổi | Giảm | Giảm | Network vẫn tải payload gốc |
| Write relabel drop | Không đổi | Không đổi | Không đổi | Remote egress giảm |
| Grafana chỉ lọc output | Không đổi | Không đổi | Không đổi | Chỉ query/panel thay đổi |
| Tăng scrape interval | Samples/lần gần như không đổi | Samples/lần gần như không đổi | Samples/s thường giảm | Độ phân giải giảm |

Đây là xu hướng, phải đo thực tế thay vì dùng bảng để cam kết tỷ lệ tiết kiệm.

## 11. Ví dụ cấu hình tổng hợp và truy vết kết quả

Ví dụ một Prometheus giả định cần scrape hai checkout production targets, bỏ test target, loại metric debug, và chỉ gửi remote những samples mang nhãn `service="checkout"`.

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: checkout
    metrics_path: /actuator/prometheus

    static_configs:
      - targets: [checkout-a:8080, checkout-b:8080]
        labels:
          env: prod
          service: checkout
      - targets: [checkout-test:8080]
        labels:
          env: test
          service: checkout

    # Trước scrape: bỏ target không thuộc production.
    relabel_configs:
      - source_labels: [env]
        regex: prod
        action: keep

    # Sau scrape: bỏ hai metric families debug trước ingest.
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "checkout_debug_payload_bytes|checkout_temp_object_count"
        action: drop

    # Hàng rào bảo vệ; vượt ngưỡng -> cả scrape thất bại.
    sample_limit: 50000
    scrape_timeout: 10s

remote_write:
  - url: https://remote-metrics.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [service]
        regex: checkout
        action: keep
~~~

Đây là ví dụ học thuật; URL remote là placeholder, chưa có auth/TLS/tenant, các metric families và limits cần được xác minh. Không áp dụng trực tiếp trong production mà không có pipeline triển khai/rollback.

### 11.1. Lần theo các targets

| Target | Nhãn env | Target relabel | Metric debug | Remote write |
| --- | --- | --- | --- | --- |
| checkout-a | prod | Giữ và scrape | Bị drop trước local ingest | Các samples service=checkout được gửi |
| checkout-b | prod | Giữ và scrape | Bị drop trước local ingest | Các samples service=checkout được gửi |
| checkout-test | test | Bị drop trước scrape | Không tải payload | Không gửi samples |

Một rule giữ remote theo `service` giả định samples thực sự có nhãn đó sau ingest/external labels. Nếu thiếu nhãn, `keep` có thể bỏ toàn bộ dữ liệu mong muốn.

### 11.2. Xác minh trên Prometheus

~~~promql
up{job="checkout",env="prod"}
~~~

~~~promql
sum by(job) (scrape_samples_scraped)
~~~

~~~promql
sum by(job) (scrape_samples_post_metric_relabeling)
~~~

~~~promql
prometheus_tsdb_head_series
~~~

Kiểm tra metric nghiệp vụ cụ thể:

~~~promql
http_server_requests_seconds_count{service="checkout"}
~~~

Tên metric ứng dụng phải được xác minh trên môi trường triển khai; nếu framework chưa xuất nó thì không thể dùng query rỗng làm bằng chứng filter sai.

### 11.3. Phạm vi tiết kiệm thật sự

- Filter test target: tránh network và ingest từ target test.
- Filter metric debug: tránh ingest local nhưng không giảm payload HTTP từ target prod.
- Filter remote write: giảm dữ liệu gửi long-term endpoint, không giảm lượng đã được local ingest.

Nếu xóa phần metric relabel mà chỉ giữ write relabel, debug metrics **vẫn tồn tại local**.

## 12. Các tình huống chọn chính sách

### 12.1. Vendor exporter không sửa được mã nguồn

Exporter xuất 80.000 samples/scrape; chỉ 10.000 hữu ích.

1. Tìm exporter flags cho phép tắt collector.
2. Nếu target hoàn toàn không cần, drop target từ discovery.
3. Nếu phải giữ target, dùng metric relabel với danh sách metric families đã kiểm chứng.
4. Theo dõi `scrape_samples_scraped` còn cao và scrape duration.
5. Nếu CPU exporter/network là vấn đề chính, cần giảm nguồn xuất thay vì chỉ lọc sau scrape.

### 12.2. Kubernetes discovery quá rộng

Một job `role: pod` không lọc namespace/team, vô tình scrape nhiều temporary Pods.

1. Kiểm tra discovery metadata và Service Discovery UI.
2. Dùng selector ở source discovery nếu có.
3. Dùng target `relabel_configs` với `keep` trên namespace/annotation/team.
4. Xác minh chính xác port/path/scheme và targets được giữ.
5. Theo dõi expected target coverage, không chỉ đếm `up=0`.

Nếu không cần scrape Pod, **đừng dùng metric relabeling để drop 100% samples của Pod đó**, vì HTTP request và parse vẫn xảy ra.

### 12.3. Long-term storage chỉ cần SLI tổng hợp

Local Prometheus cần metrics đầy đủ cho 15 ngày điều tra sự cố; remote storage chỉ cần request rate, error ratio và selected latency aggregates.

Có thể dùng recording rules đã kiểm chứng kết hợp `write_relabel_configs` để giảm remote egress. Vẫn phải theo dõi các rule outputs và backend schema; policy remote không xóa raw local series.

### 12.4. Histogram quá nhiều buckets

Kiểm tra SLO thresholds và dashboards trước khi giảm buckets. Nếu p95 từ classic histogram là tín hiệu quan trọng, không drop `_bucket` một cách mù quáng.

Nếu đổi sang native histograms, xác minh exporters, Prometheus và remote backend có hỗ trợ cùng sample type/schema. Không tuyên bố native histogram luôn rẻ hơn trong mọi workload.

### 12.5. Tăng scrape interval từ 15s lên 60s

Samples/s có thể giảm xấp xỉ bốn lần khi các điều kiện khác giữ nguyên. Nhưng:

- Phát hiện lỗi scrape chậm hơn.
- `rate(...[1m])` có thể không đủ samples hoặc dễ nhiễu.
- Các SLO/alerting rules cần đánh giá lại thời gian phản ứng.
- Biến cố ngắn có thể không hiện trên metric.
- Số distinct label sets về cơ bản **không** tự giảm theo tỷ lệ bốn lần.

Đây là tradeoff độ phân giải, không phải chữa cardinality.


## 13. Rollout an toàn: kiểm tra đầy đủ trước khi giảm

### 13.1. Chốt danh sách metrics/targets bắt buộc

Trước khi viết drop rules, lập inventory gắn với owner:

~~~text
Targets cần giữ:
  checkout production instances
  critical database/node exporters

Metrics cần giữ:
  up
  HTTP request count, error rate
  histogram buckets cho p95 latency
  JVM / CPU / memory / GC cần cho runbook
  queue depth và consumer saturation

Consumers:
  Grafana dashboards
  recording/alerting rules
  remote write/long-term storage
  on-call runbooks
~~~

Danh sách trên là ví dụ. Mỗi tổ chức có metrics quan trọng khác nhau; không áp dụng một whitelist chung cho mọi dự án.

Nếu có alert `histogram_quantile()`, phải xác minh metric histogram còn đầy đủ sau filter. Nếu có alert `absent(metric)`, một thao tác giảm dữ liệu có thể khiến alert firing vĩnh viễn. Thống nhất những thay đổi schema trước khi rollout.

### 13.2. Đo baseline cùng phạm vi

Ghi lại ít nhất:

- Số targets được discovery và thực sự scrape.
- `up` và `scrape_duration_seconds`.
- `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling`.
- Series mới/churn trên từng target và Head series của Prometheus.
- Tốc độ TSDB sample append và disk/WAL.
- Remote write queue/egress nếu mục tiêu là remote.
- Query latency, dashboard samples, SLO/alerts quan trọng.

So sánh theo cùng các nhãn `job/instance/cluster` nếu chúng còn ổn định. Nếu rollout đổi cả labels, đối chiếu bằng nguồn inventory để không nhầm một series biến mất rồi series khác xuất hiện thành lợi ích hiệu năng.

### 13.3. Thay đúng một tầng tại một thời điểm

Ưu tiên trình tự:

~~~text
1. Instrumentation/exporter: giảm không cần thiết từ nguồn
2. Discovery/target relabel: loại endpoints không thuộc phạm vi
3. Metric relabel: loại samples từ targets cần giữ
4. Remote write relabel: lọc theo remote endpoint
5. Query tuning: tối ưu dùng dữ liệu đã được giữ
~~~

Không phải mọi hệ thống đều cần đủ năm bước. Mỗi thay đổi nên có mục tiêu/owner/rollback rõ để phân tích được kết quả.

### 13.4. Test YAML và semantics

Kiểm tra cú pháp:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

**PASS cú pháp không có nghĩa regex đúng về mặt nghiệp vụ**. Cần test trên target/label sets thật hoặc staging:

- Danh sách targets **trước và sau** `keep/drop` có đúng không?
- `__meta_*` còn tồn tại ở target phase không?
- Các metric families SLO có bị filter không?
- `labeldrop` có làm trùng identity của series không?
- Sau `metric_relabel_configs` có vượt `sample_limit` không?
- Remote write policy có match đúng external labels và tenant không?

Các rule tests bằng `promtool test rules` kiểm thử PromQL alert/recording rules trên dữ liệu input, **không tự kiểm thử toàn bộ target/metric relabel pipeline**; cần quan sát scrape/target thực tế riêng.

### 13.5. Canary và reload

Bắt đầu ở một môi trường/cụm/instance được phép:

~~~promql
up{job="checkout"}
~~~

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

Và chạy các query quan trọng từ Grafana/alerting rules.

Prometheus có thể reload config bằng SIGHUP; HTTP endpoint `/-/reload` chỉ khả dụng khi bật và cho phép theo chính sách. Không assume public HTTP reload mặc định; dùng pipeline triển khai được phê duyệt và kiểm tra Prometheus logs/config reload success.

### 13.6. Tiêu chí dừng/rollback

Rollback ngay nếu:

- Target quan trọng biến mất khỏi `up` hoặc scrape health bị lỗi.
- Một SLO dashboard hay recording/alerting rule mất dữ liệu.
- Sample/label/body limit mới gây scrape failure hàng loạt.
- Sau `labeldrop` xuất hiện lỗi duplicate label sets.
- Remote backend không còn nhận series thiết yếu.
- Scrape CPU/network không giảm dù đúng mục tiêu hiệu năng đặt ra và tác động observability là lớn.

Rollback chỉ khôi phục **dữ liệu cho các lần scrape sau đó**. Samples từng bị drop trước ingest hoặc trước remote write **không tự được backfill**. Vì vậy canary và kiểm chứng trước production quan trọng hơn sửa khi dữ liệu đã mất.

### 13.7. Sau khi rollout thành công

Giữ giám sát trong một khoảng đủ dài để thấy cả ingestion và compaction:

- Post-metric-relabel samples/scrape giảm theo dự kiến.
- Head series/churn ổn định và các blocks mới có size phù hợp.
- Scrape duration/network giảm nếu đã sửa source/target selection.
- Remote egress giảm nếu đã lọc remote.
- Alerting, dashboards và runbooks vẫn đọc được metrics cần thiết.
- Không có backlog remote write, TSDB corruption hoặc scrape failures mới.

Dung lượng các **blocks lịch sử** có thể còn cao đến khi retention/compaction loại chúng; đó không nhất thiết là filter không hoạt động.

## 14. Troubleshooting khi giảm dữ liệu làm hỏng giám sát

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Một job mất toàn bộ targets | Target `keep` matcher không khớp | Xem Service Discovery và regex |
| `up=1` nhưng metrics ứng dụng trống | Metric relabel whitelist/drop quá rộng | So sánh raw exporter và post-relabeled count |
| `scrape_samples_scraped` cao, post-relabeled thấp | Metric relabel đang lọc nhiều samples | Kiểm tra có đúng metric families được phép drop không |
| Hai metrics samples gần bằng nhau | Chưa filter hoặc filter không match | Xem `__name__`/labels và rule order |
| Post-relabeled count bằng 0 | Whitelist loại mọi metric từ exporter | Kiểm tra nghiệp vụ, đừng coi là thành công |
| `up=0` ngay sau đặt `sample_limit` | Số samples sau relabel vượt limit | Xem target scrape error và limit |
| `up=0` sau đặt `body_size_limit` | Payload uncompressed vượt ngưỡng | Giảm nguồn xuất; metric relabel chưa chạy kịp |
| P95 latency No data | Các series `_bucket` bị drop | Khôi phục histogram family hoặc instrument giải pháp đúng |
| `up==0` không phát hiện Pod lỗi | Pod bị drop trước scrape | Theo dõi expected targets/inventory riêng |
| Head series không giảm ngay | Series cũ còn tồn tại hoặc nhiều chuỗi mới tiếp tục sinh | Theo dõi qua thời gian và kiểm tra source |
| Local disk không giảm dù remote egress giảm | Chỉ dùng write relabel | Muốn local savings cần source/target/metric filtering |
| Exporter vẫn CPU cao | Metric relabel không giảm exporter render | Tắt collectors/metrics tại nguồn |
| Source giảm số metrics nhưng alert lỗi | Metrics phụ thuộc bị tắt | Đánh giá dependency map và rollback |
| Grafana ít series hơn, TSDB vẫn phình | Chỉ lọc ở query/panel | Sửa nguồn ingest |
| Series collisions hoặc duplicate errors | Labeldrop xóa nhãn định danh | Sửa metric dimensions từ nguồn |
| `metric_relabel_configs` không drop `up` | `up` do Prometheus tự tạo | Hiểu pipeline; target filter nếu thật sự không scrape |
| Remote write không còn dữ liệu | `write_relabel_configs keep` sai nhãn/regex | Kiểm tra external labels, tenant và backend |
| `promtool check config` PASS nhưng targets thiếu | YAML hợp lệ, policy sai | Canary và inspect discovered/dropped targets |
| Query rate bị rỗng sau tăng interval | Cửa sổ range quá ngắn | Tăng rate window có đủ samples; đánh giá SLO latency |
| Disk đầy trong compaction | Không đủ headroom, block mới và nguồn cùng tồn tại | Sizing/retention/ingest; không xóa file tay |

### 14.1. Khi target biến mất, `up==0` có thể không còn cảnh báo

~~~promql
up{job="checkout"} == 0
~~~

chỉ phát hiện targets đang được Prometheus biết nhưng scrape thất bại. Nếu target bị **lọc trước scrape**, nó không còn active `up` sample nên query có thể rỗng.

Để phát hiện **toàn bộ job** mất:

~~~promql
absent(up{job="checkout"})
~~~

Tuy nhiên `absent` không phát hiện được một replica bị mất nếu các replicas khác vẫn còn. Cần số replica mong đợi từ inventory/deployment cho yêu cầu coverage chính xác.

### 14.2. Labeldrop không thực hiện aggregation

Hai series:

~~~text
api_latency_seconds{uri="/orders/1",method="GET"} 0.2
api_latency_seconds{uri="/orders/2",method="GET"} 0.3
~~~

Nếu drop nhãn `uri`, cả hai thành:

~~~text
api_latency_seconds{method="GET"}
~~~

Điều đó **không** tạo average 0.25 hoặc sum 0.5. Nó có thể dẫn đến cùng label set cho hai mẫu, gây duplicate/out-of-order hoặc xung đột ý nghĩa. Muốn aggregation phải dùng phép tính có semantics ở nguồn hoặc PromQL/recording rules.

### 14.3. Histogram bị lọc mất bucket

Query:

~~~promql
histogram_quantile(
  0.95,
  sum by(service,le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

không thể tính p95 classic histogram nếu đã drop toàn bộ `_bucket`. Không chữa bằng cách thay No data thành 0; cần giữ những series phù hợp hoặc thay thiết kế metric sau khi kiểm chứng SLO.

### 14.4. Sample limit có thể qua nếu metric relabel đủ sớm

Giả sử:

~~~text
Samples exported: 70.000
sample_limit: 50.000
Metric relabel drops: 30.000
Remaining: 40.000
~~~

Vì sample limit áp dụng **sau metric relabeling**, scrape có thể đạt giới hạn 50.000. Nhưng exporter vẫn phải render/gửi 70.000 samples.

Ngược lại nếu `body_size_limit` đã bị vượt trong giai đoạn download, metric relabeling **không cứu** được lần scrape đó.

### 14.5. Vì sao disk không giảm tức thì?

TSDB đã lưu các series lịch sử trong blocks. Giảm instrumentation hoặc metric relabel chỉ ngăn những **samples tương lai** được ghi thêm; dữ liệu cũ còn theo retention/compaction. Đừng xóa `wal/`, `index` hoặc các ULID blocks thủ công để làm đẹp số liệu.

## 15. Ba cách giảm 80% samples có tác động khác nhau

Một exporter xuất 100.000 samples mỗi 15 giây. Nhóm mong muốn chỉ còn 20.000 samples được giữ.

### A — Giảm tại source

~~~text
Exporter output: 20.000 samples
Scrape network/parse: giảm theo output
Local ingest: 20.000
Remote write: thường giảm theo local
Exporter CPU: có thể giảm nếu không tạo metrics thừa
~~~

Đây là cách có khả năng tiết kiệm nhiều tầng nhất, nhưng phải bảo toàn metrics quan trọng.

### B — Lọc bằng metric relabeling

~~~text
Exporter output: 100.000 samples
Scrape network/parse: vẫn xử lý 100.000
Metric relabel: drop 80.000
Local ingest: 20.000
Remote write: nhận samples còn lại sau local ingest
~~~

Hữu ích khi không sửa exporter, nhưng CPU exporter và network tải payload gốc vẫn cao.

### C — Chỉ lọc write relabeling

~~~text
Exporter output: 100.000 samples
Scrape network/parse: vẫn 100.000
Local ingest: vẫn 100.000
Remote write: chỉ gửi 20.000 samples
~~~

Chỉ phù hợp nếu muốn tiết kiệm remote egress/storage; không chữa local TSDB/WAL quá tải.


## 16. Bài tập thực hành và đáp án

### Bài 1 — Lọc namespace không thuộc production

Prometheus có Kubernetes Pod discovery rộng, mục tiêu là **không gửi HTTP scrape** tới các Pods namespace `dev`. Chọn `relabel_configs`, `metric_relabel_configs` hay `write_relabel_configs`?

**Đáp án:** Dùng discovery filter hoặc `relabel_configs` trước scrape. Metric relabel vẫn tải/parse response, còn write relabel chỉ lọc dữ liệu gửi remote sau khi local ingest.

### Bài 2 — Target quan trọng nhưng metric debug thừa

Exporter cần giữ HTTP request metrics, `up` và JVM memory để phục vụ sự cố; riêng `debug_payload_bytes` không cần ingest. Nên làm gì?

**Đáp án:** Nếu có quyền sửa exporter/app, tắt metric debug ngay nguồn. Nếu không, dùng `metric_relabel_configs` với matcher `__name__` chính xác, không drop cả target.

### Bài 3 — Muốn giảm chi phí remote nhưng giữ local đầy đủ

Prometheus local cần giữ metrics nguyên vẹn 15 ngày. Remote long-term chỉ cần các SLI tổng hợp. Đâu là chỗ lọc?

**Đáp án:** `write_relabel_configs` cho remote endpoint; có thể kết hợp recording rules tạo SLI có semantics đúng. Local ingest không tự giảm.

### Bài 4 — Tính cardinality

HTTP metric có 20 instances, 30 routes, 4 methods và 5 status codes. Tối đa có bao nhiêu series nếu mọi kết hợp xuất hiện?

**Đáp án:** `20 × 30 × 4 × 5 = 12.000` series. Thêm nhãn có 100 giá trị mỗi kết hợp có thể tạo `1.200.000` series.

### Bài 5 — Ước lượng sample rate

Có 100.000 series xuất sample mỗi 15 giây. Tốc độ lý tưởng bao nhiêu?

**Đáp án:** Khoảng `100.000/15 ≈ 6.667 samples/s`. Cần hiệu chỉnh theo scrapes thất bại, series không có sample, scrape intervals khác nhau và data types.

### Bài 6 — Metric relabel drop bao nhiêu?

Một target có `scrape_samples_scraped=20.000` và `scrape_samples_post_metric_relabeling=8.000`.

**Đáp án:** Drop 12.000 samples, tỷ lệ **60%**. Không nói băng thông HTTP scrape giảm 60% vì exporter vẫn gửi 20.000 samples.

### Bài 7 — Vì sao `up` không bị drop?

Bạn đặt metric relabel regex đúng `up` nhưng series `up` vẫn xuất hiện.

**Đáp án:** `up` là time series được Prometheus tự tạo, không áp dụng metric relabeling như samples exporter. Nếu muốn bỏ target hoàn toàn, lọc target stage, nhưng cần kiểm tra coverage.

### Bài 8 — Labeldrop có tính average?

Hai series khác nhau chỉ bởi `uri` có giá trị 0.2 và 0.3 cùng timestamp. Xóa nhãn `uri` có tạo average=0.25 không?

**Đáp án:** Không. Nhãn bị xóa có thể làm các series trùng label set, phát sinh duplicate/out-of-order. Muốn average phải có phép aggregation đúng semantics ở nguồn hoặc PromQL/recording rule.

### Bài 9 — Sample limit

`sample_limit=50.000`, sau metric relabel còn 52.000 samples. Prometheus có ingest 50.000 đầu tiên không?

**Đáp án:** Không. Theo cấu hình Prometheus, **cả scrape được coi là thất bại** nếu vượt sample limit sau metric relabeling.

### Bài 10 — Body size limit

Body scrape chưa nén là 30 MB, `body_size_limit=20MB`, dù metric relabel dự định drop 90% samples. Điều gì xảy ra?

**Đáp án:** Scrape bị từ chối ở giới hạn body; metric relabel không thể cứu vì tác động sau giai đoạn tải body.

### Bài 11 — Regex anchored

Nhãn target `env="prod-east"`, rule `regex: prod` với `action: keep` có giữ target không?

**Đáp án:** Không. Relabel regex thường khớp toàn chuỗi. Nếu policy muốn các values bắt đầu bằng prod, dùng mẫu phù hợp như `prod.*`, nhưng cần tránh match nhầm.

### Bài 12 — Mất metadata

Một rule trong `metric_relabel_configs` dùng `__meta_kubernetes_namespace` và không match. Vì sao?

**Đáp án:** Nhãn discovery nội bộ đã được xử lý/loại sau target relabel. Copy giá trị cần thiết thành nhãn thường như `namespace` ở `relabel_configs`.

### Bài 13 — Thiếu một replica

Target prod-b đã bị target relabel drop. `up{job="checkout"}==0` có cảnh báo prod-b down không?

**Đáp án:** Không, vì target bị loại thì không có active `up` series tương ứng. Cần kiểm tra expected replica inventory và discovery coverage.

### Bài 14 — Tăng scrape interval

Tăng scrape interval từ 15s lên 60s có giảm cardinality label sets bốn lần không?

**Đáp án:** Không. Nó chủ yếu giảm mật độ samples theo thời gian, không loại bộ nhãn. Query rate/alerts cũng có thể thiếu độ phân giải.

### Bài 15 — Vì sao disk không giảm ngay?

Sau metric relabel, post-relabel samples giảm mạnh nhưng TSDB disk vẫn lớn. Rule có chắc sai?

**Đáp án:** Chưa. Blocks lịch sử vẫn tồn tại đến retention/compaction, Head series cũ cũng có lifecycle. Đo samples ingest mới và blocks mới trước khi kết luận.

### Bài 16 — Recording rule giảm raw ingest?

Bạn tạo recording rule `service:http_requests:rate5m` rồi đổi dashboard sang metric đó. Raw `http_requests_total` có tự biến mất khỏi TSDB không?

**Đáp án:** Không. Raw samples vẫn được scrape/ingest nếu không có filter riêng; recording rule tạo thêm time series cho kết quả tính toán.

### Bài 17 — Một policy drop debug đúng cú pháp

Viết `metric_relabel_configs` chỉ drop mọi metrics bắt đầu bằng `checkout_debug_`.

**Đáp án:**

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "checkout_debug_.*"
    action: drop
~~~

Prometheus relabel regex được full-match mặc định; chỉ dùng policy sau khi xác nhận không có metric cần thiết cùng prefix.

### Bài 18 — Hàng rào sample limit sau metric relabel

Exporter trả 70.000 samples, sample_limit=50.000, metric relabel loại 30.000. Scrape có vượt sample limit không?

**Đáp án:** Không nếu còn đúng 40.000 samples hợp lệ sau relabel; nhưng HTTP vẫn phải tải/parse payload gốc và có thể gặp body/time limits riêng.

### Bài 19 — Thứ tự relabeling

Có hai rules: một rule copy `__meta_kubernetes_namespace` vào nhãn `namespace`, rule còn lại keep khi `namespace="production"`. Nếu đảo thứ tự, điều gì có thể xảy ra?

**Đáp án:** Keep rule có thể không thấy nhãn `namespace` và drop tất cả candidates. Relabeling áp dụng tuần tự từ trên xuống.

### Bài 20 — Histogram và SLO

Bạn drop toàn bộ `http_server_requests_seconds_bucket` để giảm 40% samples; query p95 dùng `histogram_quantile()` trở thành No data. Nên giữ tối ưu không?

**Đáp án:** Không khi p95 là SLO/alert cần thiết. Cần phục hồi buckets hoặc thiết kế metric histogram mới được kiểm chứng về độ chính xác và tương thích.

### Bài 21 — Source reduction khác metric relabeling

Hai giải pháp đều giảm local ingest 80%. Giải pháp nào có khả năng giảm chi phí **CPU của exporter** và payload scrape?

**Đáp án:** Giảm ngay tại nguồn/collector. Metric relabeling chỉ chạy sau khi exporter đã tạo/gửi payload.

### Bài 22 — Nhiều remote endpoints

Prometheus có hai `remote_write` endpoints. Có thể dùng các chính sách filter khác nhau không?

**Đáp án:** Có. Mỗi endpoint có `write_relabel_configs` riêng. Xác minh external labels, auth/tenant và dữ liệu mong muốn ở từng receiver.

## 17. Checklist vận hành trước và sau khi giảm dữ liệu

- [ ] Xác định mục tiêu cụ thể: exporter CPU, scrape network, local TSDB, remote write hoặc query latency.
- [ ] Vẽ pipeline source → discovery → target relabel → scrape → metric relabel → TSDB → write relabel → remote.
- [ ] Phân biệt target, metric family, time series và sample.
- [ ] Tính cardinality từ các dimensions có khả năng nhân số series.
- [ ] Đo active Head series, samples/scrape, samples/s và series churn.
- [ ] Không đưa user/order/request/trace IDs vào metric labels.
- [ ] Chuẩn hóa dynamic URI thành route template tại instrumentation.
- [ ] Chỉ giữ metric families có giá trị giám sát/SLO/runbook.
- [ ] Tắt exporter collectors thừa nếu source có hỗ trợ.
- [ ] Kiểm tra histogram buckets/labels trước khi giảm số series.
- [ ] Ưu tiên giảm ở nguồn khi kiểm soát được instrumentation.
- [ ] Dùng discovery filter hoặc `relabel_configs` khi không cần scrape một target.
- [ ] Kiểm tra `__meta_*` và thứ tự target relabeling.
- [ ] Đảm bảo nhãn `job/instance/cluster/namespace` vẫn định danh đúng targets.
- [ ] Hiểu `keep/drop`, regex full-match và dấu phân cách của source labels.
- [ ] Xem Service Discovery/Targets UI để xác nhận không bỏ nhầm target.
- [ ] Dùng `metric_relabel_configs` để giảm local ingest của samples không cần.
- [ ] Không kỳ vọng metric relabeling giảm network payload/exporter CPU.
- [ ] Không dùng metric relabel để loại `up` do Prometheus tự sinh.
- [ ] Không drop `_bucket` khi p95 classic histogram còn phục vụ SLO.
- [ ] Không drop labels mà chưa kiểm tra nguy cơ collision.
- [ ] Dùng `write_relabel_configs` nếu chỉ muốn giảm remote egress/storage.
- [ ] Không coi write relabel/Grafana query/recording rule là giảm raw ingest.
- [ ] Không nhầm `alert_relabel_configs` với filter metrics.
- [ ] Hiểu `sample_limit`/`label_limit`/`body_size_limit` có thể làm cả scrape fail.
- [ ] Xem tradeoff `scrape_interval` và khả năng phát hiện sự cố.
- [ ] Đo `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling`.
- [ ] Theo dõi `up`, `scrape_duration_seconds` và `scrape_series_added`.
- [ ] Theo dõi `prometheus_tsdb_head_series` và sample append rate.
- [ ] Đối chiếu expected target inventory khi targets bị drop.
- [ ] Kiểm tra metric dependencies từ dashboards, recording/alerting rules và runbooks.
- [ ] Chạy `promtool check config` trước deploy/reload.
- [ ] Test regex/label rules trên sample labels thực ở staging hoặc canary.
- [ ] Rollout từng giai đoạn để phân biệt lợi ích và lỗi.
- [ ] Có owner, kế hoạch rollback và tiêu chí dừng.
- [ ] Không tuyên bố thành công nếu mất metric SLO quan trọng.
- [ ] Hiểu rollback không backfill dữ liệu đã từng bị loại.
- [ ] Không xóa WAL/TSDB blocks thủ công để chữa cardinality runaway.
- [ ] Ghi rõ chính sách giữ/drop và bằng chứng so sánh trước/sau.

**Điểm cốt lõi:** Giảm dữ liệu Prometheus chỉ hiệu quả khi chọn **đúng giai đoạn**. **Ứng dụng/exporter** quyết định dữ liệu nào được tạo; **target relabeling** quyết định target có được scrape hay không; **metric relabeling** chỉ giảm samples **sau khi tải/parse**, trước local TSDB; **write relabeling** chỉ giảm dữ liệu được gửi tới remote endpoint; còn **PromQL/Grafana filtering** thay đổi kết quả sử dụng dữ liệu chứ không giảm ingest. Mọi tối ưu cần được đánh giá bằng chi phí thực tế và phải giữ đúng các tín hiệu availability, latency, error rate và saturation phục vụ người trực vận hành.

## Tài liệu tham khảo

- [Prometheus — Configuration: scrape_config, relabel_configs, metric_relabel_configs, write_relabel_configs và sample limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Jobs and instances: up, scrape_samples_scraped và scrape_samples_post_metric_relabeling](https://prometheus.io/docs/concepts/jobs_instances/)
- [Prometheus — Instrumentation practices: label cardinality](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus — Metric and label naming: tránh unbounded label values](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Storage: Head, WAL, TSDB blocks, retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Query operators và aggregation](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — promtool check config](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/)
- [Grafana — Prometheus data source và query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
