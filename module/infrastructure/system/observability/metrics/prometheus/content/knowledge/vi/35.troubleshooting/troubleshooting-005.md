# Mẫu trùng thời điểm, sai thứ tự và xung đột nhãn giữa nhiều nguồn

Một cụm Prometheus xuất hiện log **“Error on ingesting samples with different value but same timestamp”** ngay sau khi triển khai relabeling. Một cụm khác báo **“out of order sample”** khi hai Collector replicas gửi OTLP batch tới cùng receiver. Tình huống khó hơn: không thấy lỗi trong logs, nhưng đường đồ thị CPU hoặc request Counter nhảy bất thường do hai exporters bị gán **cùng metric name và cùng tập labels**.

Cả ba đều liên quan tới **nhận dạng time series và thứ tự ghi mẫu**. Prometheus không giữ “tên nguồn gửi” như một chiều nhận dạng ngầm; **metric name và toàn bộ các label pairs sau chuyển đổi** mới quyết định sample thuộc series nào. Hai nguồn tạo cùng labelset có thể tranh ghi vào một series, bị từ chối hoặc âm thầm trộn dữ liệu khi timestamps tăng đều.

Bài thuộc chương **Xử lý sự cố** của module **OBSERVABILITY_METRICS_PROMETHEUS**, nằm trong lộ trình vận hành Prometheus từ scrape, service discovery, relabeling và PromQL đến recording/alerting rules, TSDB, remote storage, OpenTelemetry, Grafana và quản lý cardinality.

**Kết quả học tập**

1. Phân biệt duplicate timestamp, out-of-order, too-old/out-of-bounds và trùng nhãn tạo ra xung đột nhận dạng.
2. Đọc cùng một **series identity** qua các bước exporter → target/metric relabel → TSDB; tìm đúng nhãn đã bị mất.
3. Phân biệt scrape timestamp, explicit exporter timestamp, OTLP TimeUnixNano, Remote Write timestamp và thời điểm nhận request.
4. Điều tra bằng Prometheus logs, self-metrics, Targets/Service Discovery API, PromQL và source exposition.
5. Hiểu đúng honor_labels, honor_timestamps, external_labels, recording rules, HA dedup và remote-write ordering.
6. Đánh giá giới hạn và chi phí của out_of_order_time_window; không dùng nó để che lỗi identity.
7. Xây runbook, cảnh báo, kế hoạch khắc phục và kiểm thử có số liệu rõ ràng.

## 1. Nền tảng: series identity và quy tắc append

### 1.1. Một time series được nhận diện bằng gì?

Prometheus lưu dữ liệu thành chuỗi theo **metric name** (có thể biểu diễn như nhãn __name__) và tập **key=value labels**. Ví dụ:

~~~text
http_requests_total{
  job="checkout",
  instance="10.0.1.10:8080",
  method="GET",
  code="200"
}
~~~

Nếu instance thay thành 10.0.1.11, đó là một series khác. Nếu job/instance/method/code của hai nguồn trùng hết, TSDB **không biết** chúng thực sự đến từ hai tiến trình khác nhau.

### 1.2. Thứ tự viết labels không tạo identity mới

~~~text
http_requests_total{job="checkout",instance="a",code="200"} 100
http_requests_total{code="200",instance="a",job="checkout"} 105
~~~

Hai dòng có cùng series identity, vì thứ tự các labels không quan trọng. Không thể giải quyết collision bằng đảo vị trí labels, thay đổi vị trí dòng trong /metrics hay đổi thứ tự request HTTP.

### 1.3. Sample có ba chiều quan trọng

Một sample float đơn giản có dạng:

~~~text
(series_identity, timestamp, value)
~~~

Ví dụ:

~~~text
S = {__name__="http_requests_total",job="checkout",instance="a"}
(S, timestamp=1000 ms, value=20)
(S, timestamp=2000 ms, value=25)
~~~

Khi sample đến theo timestamp tăng dần, TSDB thường ghi bình thường. Nếu timestamp bằng hoặc cũ hơn mẫu đã ghi, cần xét duplicate, out-of-order và chế độ OOO.

### 1.4. Thời điểm nhận không đồng nghĩa sample timestamp

~~~text
Arrival 12:05:15 → sample timestamp 12:05:10
Arrival 12:05:16 → sample timestamp 12:05:05
~~~

Điểm thứ hai **đến sau**, nhưng timestamp của observation **cũ hơn** điểm đã ghi. Đây là out-of-order, dù HTTP/TCP packets đến đúng thứ tự mạng.

Khi phân tích, ghi riêng **observation time**, **sample timestamp do producer/receiver gắn** và **arrival/ingestion time**.

### 1.5. job/instance thường phân biệt scrape targets

~~~text
Target A: job="checkout", instance="pod-a:9100"
Target B: job="checkout", instance="pod-b:9100"
~~~

Hai nguồn không collision chỉ vì cùng metric name. Nếu target relabel sửa instance cả hai thành **checkout**, và không còn nhãn khác phân biệt, chúng có thể trở thành một series.

### 1.6. Hai cách hiểu từ “duplicate” rất khác nhau

- **Duplicate target discovery:** một endpoint có nhiều nguồn phát hiện. Có thể được dedup trong một scrape pool hoặc bị scrape trùng ở các scrape jobs khác nhau.
- **Duplicate time-series sample:** sau tất cả biến đổi, hai samples có cùng metric name/labels và cùng timestamp; nếu values khác nhau có nguy cơ bị reject.
- **Duplicate monitoring workload:** hai HA Prometheus replicas scrape cùng service, nhưng gửi ra backend thành hai series có replica labels khác nhau. Không phải TSDB collision, song có thể bị **double-count** ở query nếu không dedup.

Không kết luận “duplicate timestamp” chỉ vì hai targets trỏ tới cùng hostname; phải xem **labelset cuối** và **timestamp/value**.

### 1.7. Các đường ghi vào TSDB

~~~mermaid
flowchart LR
  A["Exporter A"] --> D["Discovery / target relabel"]
  B["Exporter B"] --> D
  D --> SCR["HTTP scrape"]
  SCR --> M["Metric relabel"]
  M --> TSDB["Prometheus TSDB"]
  OTLP["OTLP receiver"] --> TSDB
  RW["Remote Write receiver"] --> TSDB
  RULE["Recording rules"] --> TSDB
  TSDB --> G["PromQL / Grafana"]
~~~

OTLP/Remote Write receiver chỉ có trong topology có cấu hình cho phép; sơ đồ nêu các con đường dữ liệu có thể dẫn tới **cùng TSDB series**. Chúng có thể sinh lỗi khác nhau trong logs, nhưng quy tắc identity vẫn là nền tảng.

## 2. Phân loại timestamp conflicts và khả năng chấp nhận

### 2.1. Bảng tình huống float sample

Giả sử series S đã nhận sample tại **T=2000ms**, **V=20**, và OOO support mặc định **tắt**:

| Sample mới | Quan hệ | Hành vi phổ biến | Tên tình huống |
|---|---|---|---|
| (3000ms, 21) | Mới hơn | Chấp nhận | In-order |
| (2000ms, 20) | Bằng T, cùng V | Có thể bỏ qua như no-op | Same timestamp, same value |
| (2000ms, 25) | Bằng T, khác V | Reject | Duplicate timestamp, different value |
| (1500ms, 19) | Cũ hơn | Reject | Out-of-order |
| (1900ms, 19) khi OOO window phù hợp | Cũ hơn nhưng trong window | Có thể chấp nhận | OOO ingestion |
| Timestamp rất cũ, ngoài TSDB bounds | Ngoài phạm vi | Reject | Out-of-bounds / too-old |

Đây là mô hình phổ biến cho **float samples**. Native histograms, exemplars, start timestamps, head boundaries và feature gates có thể thêm ràng buộc hoặc counters riêng. Cần xác minh trên đúng phiên bản Prometheus và backend.

### 2.2. Same-time same-value không chứng minh topology đúng

~~~text
S @12:00:00 = 8
S @12:00:00 = 8  (sample lặp)
~~~

Thông thường Prometheus sẽ không ghi mẫu lặp thứ hai như một sample độc lập. Không có lỗi “different value” **không đồng nghĩa không có duplicate sources**: có thể HA replicas gửi cùng point, một exporter retry, hoặc hai targets vô tình expose cùng dữ liệu.

### 2.3. Same-time different-value

~~~text
S @12:00:00 = 8
S @12:00:00 = 12
~~~

Cùng identity và timestamp nhưng giá trị khác dẫn tới lỗi **duplicate sample for timestamp**. Scrape log có thể ghi **Error on ingesting samples with different value but same timestamp**, còn remote-write handler thường ghi thông báo reject kèm labelset/timestamp.

Prometheus **không cộng** thành 20, không giữ hai phiên bản có cùng timestamp và không tự chọn “nguồn đúng”.

### 2.4. Out-of-order không đòi timestamp trùng

~~~text
S @12:00:10 = 10
S @12:00:15 = 15
S @12:00:12 = 12  (tới muộn sau mẫu t=15)
~~~

Với window mặc định 0s, sample 12s thường bị reject do out-of-order. Không có quan hệ nào bắt buộc giữa value=12 và timestamp=12; TSDB quan tâm thứ tự timestamp cho **cùng series**.

### 2.5. Out-of-bounds và too-old

Theo cấu hình hiện hành:

- Khi OOO window **tắt**, samples có thể bị phân loại out-of-order hoặc out-of-bounds theo timestamp relative to series và TSDB head/block ranges.
- Khi OOO window **bật**, những samples không in-order nhưng nằm **trước ranh giới của cửa sổ** bị phân loại **too-old**.
- Việc tên lỗi chuyển từ out-of-order sang too-old sau khi đổi cấu hình không chứng minh data loss đã hết.

Cần theo dõi accepted OOO, rejected too-old và duplicate **đồng thời**; một counter giảm có thể chỉ là đổi loại lỗi.

### 2.6. Ghi xen kẽ hai nguồn có thể không báo lỗi

~~~text
Source A: S @12:00:00 = 100
Source B: S @12:00:05 = 850
Source A: S @12:00:10 = 110
Source B: S @12:00:15 = 900
~~~

Timestamps tăng nên TSDB có thể **chấp nhận toàn bộ**, dù giá trị lần lượt 100→850→110→900. Counter rate có thể tưởng A/B switching là resets, tạo dữ liệu sai mà không có log duplicate hoặc out-of-order.

**Vì vậy không tìm thấy lỗi ingest không phải bằng chứng không có label collision.** Cần so nguồn raw /metrics với labelset cuối và mốc thời gian của kết quả.

### 2.7. Trong cùng một exporter cũng có thể duplicate

~~~text
# TYPE worker_queue_depth gauge
worker_queue_depth{queue="main"} 12
worker_queue_depth{queue="main"} 17
~~~

Hai samples cùng metric+labels trong một exposition có thể gây xung đột khi parse/ingest. Không cần hai Targets mới có lỗi. Phải sửa exporter instrumentation hoặc registry để một time series có một giá trị đại diện tại cùng scrape time.

### 2.8. Trùng workload nhưng khác labels chỉ gây double-count

~~~text
requests_total{job="checkout",instance="a",replica="r1"} 100
requests_total{job="checkout",instance="a",replica="r2"} 100
~~~

Đây là hai series khác nhau do replica label. Nếu query cộng cả hai thì 200, có thể bị double-count nếu đều đo cùng requests. Không xóa replica label một cách mù quáng để “dedup”, vì việc đó có thể chuyển lỗi từ double-count sang ingest collision.

### 2.9. Đơn vị timestamp cũng là nguồn gây lỗi

Text exposition dùng **Unix milliseconds** cho optional explicit timestamps, ví dụ:

~~~text
temperature_celsius{sensor="a"} 22.4 1730000000000
~~~

OTLP dùng **TimeUnixNano** (nanoseconds). Nếu gửi giây vào field milliseconds hoặc đưa nanoseconds vào field milliseconds, samples có thể bị coi là rất cũ/quá tương lai. Phân biệt **timezone hiển thị**, **epoch unit** và **clock skew**; đừng sửa timestamps bằng cách cộng/chia tùy đoán.

## 3. Xung đột nhãn từ discovery đến TSDB

### 3.1. Nhìn labelset ở chặng cuối

~~~text
Exporter:
  requests_total{method="GET"} 120

Target labels:
  job=checkout, instance=pod-a:9100, cluster=east

Final sample:
  requests_total{method="GET",job="checkout",instance="pod-a:9100",cluster="east"}
~~~

Để phân biệt hai sources, hãy so **final series identity** sau target relabel, honor_labels và metric relabel. Hai source URLs khác nhau không chứng minh labelsets khác nhau.

### 3.2. Sai lầm ghi đè instance thành constant

Ví dụ **nguy hiểm** khi hai targets là hai tiến trình độc lập:

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-a:9100", "checkout-b:9100"]
    relabel_configs:
      - action: replace
        target_label: instance
        replacement: checkout
~~~

Nếu không còn nhãn nào phân biệt, cả hai tạo labelset như:

~~~text
requests_total{job="checkout",instance="checkout"}
~~~

Lúc cùng timestamp có thể reject; lúc timestamps tăng xen kẽ có thể trộn values. Đổi scrape interval để tránh cùng millisecond chỉ **che triệu chứng**, không sửa series identity.

### 3.3. Giữ nhãn service riêng, để instance độc lập

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-a:9100", "checkout-b:9100"]
        labels:
          service: checkout
~~~

Prometheus giữ instance khác nhau và thêm service dùng cho grouping. Muốn cộng request rate:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Tổng hợp **sau khi lưu từng Counter riêng**, không hợp nhất labelsets tại ingestion.

### 3.4. Metric relabel có thể làm mất nhãn phân biệt

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'pod|instance'
~~~

Nếu hai sources vốn chỉ khác instance/pod, rule này có thể làm series collide. Tài liệu Prometheus lưu ý phải bảo đảm metrics vẫn unique sau **labeldrop/labelkeep**. Metric relabel không áp dụng lên automatically generated **up**; do đó up=1 **không chứng minh** exporter business metrics chưa bị hợp nhất.

### 3.5. Normalize labels cần hiểu semantics

~~~text
Source A: endpoint="/api/v1/orders"
Source B: endpoint="/api/v2/orders"
Normalized: endpoint="/api/orders"
~~~

Nếu nhãn version mất, hai Counter của các endpoints khác nhau có thể thành cùng series. Muốn giảm route cardinality, hãy aggregate có ý nghĩa ở instrumentation/exporter hoặc giữ dimension cần thiết, không merge hai streams bằng string rewriting.

### 3.6. Cùng endpoint trong hai scrape jobs

~~~yaml
scrape_configs:
  - job_name: checkout-a
    static_configs:
      - targets: ["exporter:9100"]
  - job_name: checkout-b
    static_configs:
      - targets: ["exporter:9100"]
~~~

Hai scrape pools khác job mặc định chưa tạo cùng identity vì nhãn job khác. Nhưng có thể tạo **double-count** nếu query cộng cả hai. Nếu sau relabel cả job và instance trở thành cùng labels, một TSDB collision có thể xảy ra. Trong một scrape pool, duplicate target entries có thể được dedup; cần xem cả service-discovery targets và active targets.

### 3.7. honor_labels: false (mặc định)

Khi exporter expose labels như **job** hoặc **instance** trùng tên với target labels, Prometheus mặc định ưu tiên target labels và đổi nhãn từ exporter thành **exported_job**, **exported_instance**.

~~~yaml
honor_labels: false
~~~

Đây không phải cơ chế chống mọi collision. Nếu target labels đã không phân biệt, hoặc một bước relabel sau đó loại exported/instance, samples vẫn có thể collide.

### 3.8. honor_labels: true cần có chủ đích

~~~yaml
scrape_configs:
  - job_name: federation
    honor_labels: true
    static_configs:
      - targets: ["upstream-prometheus:9090"]
~~~

Với true, Prometheus ưu tiên nhãn exporter khi conflict, phù hợp với federation/Pushgateway trong những thiết kế cụ thể. Nhưng nếu hai sources cùng expose instance="shared", setting này có thể bỏ nhãn target vốn phân biệt chúng. **Không bật honor_labels toàn cục để chữa lỗi nhãn** mà chưa hiểu ownership.

### 3.9. Recording rules cũng có thể ghi cùng identity

~~~yaml
groups:
  - name: derived-a
    rules:
      - record: service:requests:rate5m
        expr: vector(1)
  - name: derived-b
    rules:
      - record: service:requests:rate5m
        expr: vector(2)
~~~

Hai rule groups tạo cùng metric name và labelset. Khi evaluate trùng timestamp có thể conflict; khi evaluate lệch, series có thể luân phiên 1,2 **mà không có log reject**. Quy định một owner cho mỗi recording metric name/label contract; dùng promtool test rules để bảo vệ output nhãn và giá trị.

### 3.10. Không tạo nhãn ngẫu nhiên để tránh lỗi

Thêm request_id, session_id hay current timestamp làm nhãn khiến mỗi sample trở thành một series mới, phá Counter continuity và tạo cardinality explosion. Nhãn phân biệt phải **ổn định theo nguồn thật** như job, instance, cluster, workload hoặc stream partition được quản lý.

## 4. Timestamps từ scrape, exporter, OTLP và remote write

### 4.1. Scrape mặc định gắn thời điểm thu thập

Nếu exporter không cung cấp explicit timestamp, Prometheus gắn scrape timestamp cho samples. Khi hai active scrape targets có cùng final labels, hai scrapes trùng millisecond có thể gây duplicate; nếu không trùng thời điểm, series bị trộn xen kẽ.

### 4.2. Explicit timestamp có thể lặp hoặc đi lùi

~~~text
sensor_temperature_celsius{sensor="a"} 24.1 1730000000000
~~~

Exporter được phép cung cấp optional Unix **milliseconds** timestamp trong text exposition. Nếu exporter luôn trả cùng timestamp nhưng value biến động, sẽ có same-timestamp different-value error. Nếu timestamp đứng yên và value không đổi, mẫu mới có thể bị bỏ qua và metric trở nên cũ.

### 4.3. honor_timestamps=true mặc định

~~~yaml
scrape_configs:
  - job_name: sensor
    honor_timestamps: true
    static_configs:
      - targets: ["sensor-exporter:9100"]
~~~

Khi true, explicit timestamp được tôn trọng. Source clock skew, timestamp cache, nhầm seconds/milliseconds hoặc hai batch jobs gửi cùng timestamp có thể tạo lỗi. Kiểm tra giá trị thực trước khi đổi cấu hình.

### 4.4. honor_timestamps=false là thay semantics

~~~yaml
scrape_configs:
  - job_name: sensor
    honor_timestamps: false
    static_configs:
      - targets: ["sensor-exporter:9100"]
~~~

Prometheus bỏ explicit timestamps và dùng scrape timestamp. Có thể thích hợp cho live snapshot exporter gắn timestamp sai; nhưng **không** sửa hai nguồn cùng final labelset và **không** phù hợp nếu observation time của batch history là dữ liệu có giá trị nghiệp vụ. Cần thử trên staging và document tác động.

### 4.5. track_timestamps_staleness khác với OOO

~~~yaml
track_timestamps_staleness: true
~~~

Tùy chọn này điều khiển chèn staleness markers cho các metrics có explicit timestamps khi chúng biến mất hoặc target down. Nó không ngăn duplicate, không sắp xếp samples, không sửa label identity. Kiểm tra version và staleness semantics nếu thay.

### 4.6. OTLP TimeUnixNano phải đổi đơn vị chính xác

~~~text
Unix seconds:       1730000000
Unix milliseconds:  1730000000000
Unix nanoseconds:   1730000000000000000
~~~

OTLP dùng **TimeUnixNano**, trong khi Prometheus sample timestamps thường ở milliseconds. Một translator đổi đơn vị sai có thể biến sample thành quá cũ hoặc quá xa tương lai. Không coi timezone hiển thị là timestamp units.

### 4.7. OTLP batching và nhiều Collector replicas

Một collector gửi dữ liệu sau khi batch có thể truyền sample có timestamp cũ hơn sample đã được replica khác gửi trước. Đây là OOO theo **sample time**, dù mỗi HTTP request đều thành công và app clock đúng. Kiểm tra receiver resource-to-label translation, routing per series và duplicate streams khi nhiều replicas fan-in.

### 4.8. Remote Write và concurrency

Remote Write senders có thể shard queues và retry. Một Prometheus sender thường duy trì ordering per series, nhưng **hai senders độc lập** không phối hợp order. Khi cả hai gửi vào backend với cùng final labels, batch của B chứa T2 có thể tới trước batch của A chứa T1.

Giám sát cả **sender retries/rejects** lẫn **receiver ingest errors**; HTTP 2xx ở một lớp khác không chứng minh mọi samples được lưu.

### 4.9. Arrival time và observation time là hai giá trị khác

Một event đo ở 12:00 nhưng Collector chỉ gửi lúc 12:05 vẫn có observation timestamp=12:00. Với window cho phép, ingest có thể chấp nhận late data; nhưng khi ép mọi points về arrival time, lịch sử và PromQL rate/SLO có thể sai ý nghĩa.

Chọn chính sách cho **live scrape snapshot** khác với **batch historical data**. Không áp cùng một thủ thuật đổi timestamps cho tất cả.

### 4.10. Cần ghi rõ các mốc trong incident

~~~text
Original exporter/OTLP timestamp:
Unit and timezone:
Arrival timestamp at receiver:
Last accepted timestamp for series:
Rejected timestamp and error:
Labelset as seen by receiver:
Scrape interval and honor_timestamps:
Batch latency and retry:
OOO window and receiver version:
~~~

Một lỗi too-old có thể do clock skew, sai timestamp units, stale batch hoặc nhãn đã bị gộp. Bảng thời gian giúp chọn đúng nhánh điều tra.

## 5. Nhiều Prometheus/Collector replicas, external_labels và HA dedup

### 5.1. HA Prometheus không phải cùng một TSDB local

Giả sử:

~~~text
Prometheus A scrapes exporter E → local TSDB A
Prometheus B scrapes exporter E → local TSDB B
Both remote_write to shared backend C
~~~

Hai local TSDB độc lập không collide với nhau. Rủi ro phát sinh tại **backend C** nếu hai streams từ A/B được quy về cùng final labelset và timestamps không tương thích, hoặc query C **double-count** vì cả hai replicas còn hiện.

### 5.2. Nhãn external_labels được dùng khi giao tiếp ra ngoài

Ví dụ A:

~~~yaml
global:
  external_labels:
    cluster: production-east
    replica: prom-a
~~~

Ví dụ B:

~~~yaml
global:
  external_labels:
    cluster: production-east
    replica: prom-b
~~~

Theo tài liệu Prometheus, external labels được gắn khi giao tiếp với hệ thống ngoài như remote write/Alertmanager **nếu series chưa có nhãn đó**. Chúng **không tự thay local series identity** của scrape trong TSDB A/B.

**Điểm quyết định:** mỗi replica label phải khác khi backend cần phân biệt streams; cluster label phải có semantics ổn định, không trùng giữa cụm độc lập không liên quan.

### 5.3. Nếu cả hai replicas dùng cùng external labels

~~~text
A remote series: cpu_usage{job="node",instance="n1",cluster="east",replica="same"}
B remote series: cpu_usage{job="node",instance="n1",cluster="east",replica="same"}
~~~

Receiver nhìn cùng labelset. A/B không có đồng hồ scrape đồng bộ hoàn hảo; khi một mẫu cũ đến sau mẫu mới, có thể reject OOO. Khi cùng timestamp mà giá trị khác, duplicate conflict. Ngay cả khi không reject, interleaving cũng có thể làm dữ liệu bị trộn.

### 5.4. Khi replica labels khác nhau

~~~text
cpu_usage{job="node",instance="n1",cluster="east",replica="prom-a"}
cpu_usage{job="node",instance="n1",cluster="east",replica="prom-b"}
~~~

Không còn TSDB identity collision ở backend chỉ vì cùng đo một target. Nhưng một truy vấn:

~~~promql
sum by (cluster) (cpu_usage)
~~~

có thể cộng **hai phép đo cùng nguồn**, dẫn đến double-count. Backend có thể cung cấp HA dedup ở query/ingest, nhưng đó là **khả năng và cấu hình riêng của backend**, không phải tính năng mọi PromQL query tự có.

### 5.5. Đừng drop replica label trước khi backend nhận

Một cấu hình write relabel nguy hiểm:

~~~yaml
remote_write:
  - url: "https://metrics-backend.example.net/api/v1/write"
    write_relabel_configs:
      - action: labeldrop
        regex: replica
~~~

Nếu A/B đều áp dụng, hai streams đến receiver có thể không phân biệt được. Backend có thể reject hoặc trộn. Trừ khi backend có một **HA ingestion contract** cụ thể xử lý replicas dựa trên headers/metadata, không coi việc drop nhãn là một kỹ thuật dedup.

### 5.6. HA dedup cần xác định ai là authority

Các mô hình có thể là:

- **Query-time dedup**: nhận hai series có replica labels, query layer chọn/ghép mẫu theo chính sách.
- **Ingest-time HA tracker**: backend nhận cả hai, nhưng chọn một replica đang active cho một cluster/tenant theo cơ chế riêng.
- **Source-side sharding**: một series chỉ có một writer chịu trách nhiệm gửi, có failover/routing được kiểm soát.

Không có một cấu hình chung hợp lệ cho mọi backend. Ghi rõ backend tên/version, tenant, replica-label name, dedup mode, failover behavior, query semantics và chính sách xử lý late samples.

### 5.7. Phân biệt HA duplicate với hai workloads khác nhau

Hai Pods phục vụ request riêng không phải HA duplicate theo nghĩa cùng tập metrics. Nếu chúng có cùng nhãn replica hay instance do cấu hình lỗi, không được chọn “một trong hai” rồi bỏ data: phải **giữ hai series riêng** và dùng sum trong PromQL khi cần.

Nếu hai Prometheus replicas cùng scrape một Pod, có thể dedup theo replica. Nếu hai Pods A/B xử lý traffic khác nhau, không được HA dedup như thể chúng cùng một nguồn.

### 5.8. OTLP receiver fan-in từ nhiều Collector replicas

~~~mermaid
flowchart LR
  SDK["OTel SDK"] --> CA["Collector A"]
  SDK --> CB["Collector B"]
  CA --> RX["Prometheus OTLP receiver"]
  CB --> RX
  RX --> DB["TSDB"]
~~~

Nếu SDK point bị fan-out tới A/B, receiver có thể nhận duplicate samples. Nếu stream bị chia hai hướng hoặc retries/batch reorder, có thể có OOO. Nếu cả hai paths convert attributes khác nhau, có thể tạo cả **data duplication** lẫn **label collision**.

Giải pháp đúng tùy topology: tránh fan-out ngoài chủ đích, sticky routing theo series, giữ service.instance.id, có stateful temporality conversion thống nhất và dùng dedup ở receiver/backends có hỗ trợ. Không mặc định tăng OOO window xử lý duplicate.

### 5.9. Federation và Pushgateway

Ở federation, upstream metrics đã có job/instance labels cần được giữ khi scrape. honor_labels=true có thể thích hợp, nhưng nếu hai upstreams có cùng series labels mà không có nhãn cluster/upstream phân biệt, federation target vẫn có thể collide.

Pushgateway cho phép batch/push jobs nhưng không thay thế per-instance dynamic scraping; grouping keys và labels phải được thiết kế sao cho nhiều producers không ghi chồng cùng series ngoài ý muốn.

### 5.10. Ma trận quyết định HA

| Tình huống | Có TSDB collision? | Có rủi ro double-count? | Hướng xử lý |
|---|---|---|---|
| Hai local Prometheus độc lập, chưa gửi chung | Không giữa hai local TSDB | Nếu query aggregate hai nguồn | Thiết kế HA query rõ |
| Hai remote-write streams cùng final labels | Có thể | Có thể trộn/reject | Replica identity hoặc ingest dedup |
| Hai streams khác replica labels | Chưa collision | Có, nếu sum cả hai | Backend query-time HA dedup |
| Hai Pods khác workloads bị gán cùng instance | Có thể | Có thể mất/sai data | Khôi phục nguồn identity |
| Hai collector paths fan-out cùng SDK points | Có thể | Có | Fan-out policy/idempotence |
| Recording rules trùng tên/labels | Có thể | Có thể bị trộn | Một owner một metric contract |

## 6. out_of_order_time_window: khi nào nên bật và khi nào không?

### 6.1. Mặc định không chấp nhận out-of-order

Prometheus configuration:

~~~yaml
storage:
  tsdb:
    out_of_order_time_window: 0s
~~~

**0s là mặc định**. Trong chế độ này, với series thường, mẫu có timestamp nhỏ hơn mới nhất đã append bị từ chối; out-of-bounds có rule riêng theo TSDB block/head boundaries.

### 6.2. Cửa sổ nhận mẫu trễ có điều kiện

Ví dụ môi trường đã có dữ liệu đến muộn hợp lệ:

~~~yaml
storage:
  tsdb:
    out_of_order_time_window: 5m
~~~

Theo tài liệu TSDB, window được xét tương đối với **TSDB.MaxTime** trong server mode. Mẫu non-in-order có timestamp **>= MaxTime - window** có thể được chấp nhận nếu thỏa các ràng buộc khác; mẫu cũ hơn là **too-old**.

Đây **không phải** lời hứa chấp nhận mọi mẫu cũ hơn sample mới nhất của một series tới 5 phút trong mọi backend/chế độ/feature.

### 6.3. Ví dụ định lượng

Giả sử TSDB.MaxTime=12:00:00, window=5m, và các samples có identity hợp lệ:

| Sample timestamp | Cách biệt với MaxTime | Kết quả có thể |
|---|---:|---|
| 12:00:01 | Mới hơn | In-order; accept theo các checks khác |
| 11:58:00 | -2m | Within OOO window |
| 11:55:00 | -5m | Đúng boundary, có thể accept |
| 11:54:59 | -5m01s | Too-old |
| 11:58:00 trùng một sample đã có nhưng value khác | -2m | Duplicate timestamp vẫn là conflict |

Cửa sổ xử lý **mẫu trễ**, không phân giải bất đồng giá trị ở cùng timestamp.

### 6.4. Vì sao docs OpenTelemetry có ví dụ 30m?

Hướng dẫn Prometheus làm backend OTLP đưa cấu hình:

~~~yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
~~~

cho trường hợp batching và nhiều Collector replicas không giữ global ordering. **30m là một ví dụ** trong tài liệu, không phải ngưỡng mặc định hay luôn tối ưu. Chọn window theo phân phối độ trễ thực tế (p99/max), yêu cầu data freshness, retention, khả năng chịu tải và ngân sách TSDB.

### 6.5. Những gì OOO window không sửa được

- **Same timestamp, different value**: phải loại conflict giữa writers.
- **Cùng labelset từ hai nguồn khác nhau**: vẫn trộn data.
- **Sai timestamp units hoặc clock drift cực lớn**: samples vẫn too-old/future.
- **Counter reset do hai writers xen kẽ**: có thể tạo rate giả.
- **Remote backend không hỗ trợ OOO**: window ở Prometheus local không tự bật receiver khác.
- **Scrape metric_relabel loại mất nhãn**: cần sửa identity.
- **Collector gửi DELTA nhưng receiver cần CUMULATIVE**: cần convert temporality đúng.

Nếu nguyên nhân là collision, bật OOO window có thể **giảm lỗi log nhưng chấp nhận thêm dữ liệu không đáng tin**.

### 6.6. Chi phí của OOO ingestion

Ngoài đường ghi chuẩn theo thứ tự, hệ thống có thể cần **bộ nhớ, write buffers/WAL hoặc WBL, compaction và query work** để giữ/chèn samples trễ; mức tăng phụ thuộc tải và phiên bản TSDB. Nếu để window dài không kiểm soát, latency, memory và disk footprint có thể tăng.

Không khẳng định window 30m không có cost; phải đo workload thực, kích thước samples/buckets và tác động compaction.

### 6.7. Bật thử cần điều kiện nghiệm thu

~~~text
Baseline 24h:
  total incoming samples/sec:
  rejected OOO/sec:
  rejected duplicate/sec:
  rejected too-old/sec:
  accepted OOO/sec:
  ingestion/query latency:
  WAL/disk/memory:
After limited rollout:
  same metrics, plus critical query correctness:
Rollback:
  exact config/version and action plan:
~~~

Chỉ chấp nhận rollout nếu giảm **dropped legitimate late data** mà không mở thêm collisions/duplicate và TSDB SLO vẫn đạt.

### 6.8. Không quên compatibility của sample type và version

Native histogram, exemplars, start timestamp synthesis hoặc những feature gates khác có thể có hạn chế ordering riêng. Ví dụ một số tính năng tạo start timestamp yêu cầu ordered samples và có thể reject out-of-order dù TSDB window đã bật. Đọc **feature_flags** và TSDB docs đúng phiên bản; không tổng quát hóa từ một loại float sample.

### 6.9. Không thay receiver policy bằng một cờ sender

Prometheus local out_of_order_time_window ảnh hưởng ingestion theo TSDB đó. Một remote-write destination như Mimir/Thanos Receive/managed backend có cửa sổ/cơ chế ingestion riêng, nếu có. Không giả định cờ trên sender **mặc định áp cho receiver**.

### 6.10. Giữ source time khi có lý do nghiệp vụ

Với batch data hợp lệ, cho phép late samples trong phạm vi phù hợp thường tốt hơn ép timestamp về arrival time nếu observation time quan trọng. Tuy nhiên alert SLA theo thời gian thực có thể cần một metric **lag/freshness** riêng; việc mẫu cũ được ingested sau 5 phút không nghĩa pipeline đáp ứng freshness SLO 30 giây.

## 7. Điều tra bằng self-metrics, logs và API

### 7.1. Đừng chỉ nhìn Grafana No data

Một ingestion path có thể drop một phần samples trong khi Grafana vẫn có đường đồ thị. Một label collision khác có thể làm Counter nhảy bất thường mà không có log. Bằng chứng tối thiểu phải có **ingest counters**, **log nguồn gây lỗi**, **final labelset**, **sample timestamp**, **raw source** và **query result**.

### 7.2. Counters lỗi từ scrape manager

Trong mã nguồn Prometheus scrape manager hiện có:

~~~text
prometheus_target_scrapes_sample_duplicate_timestamp_total
prometheus_target_scrapes_sample_out_of_order_total
prometheus_target_scrapes_sample_out_of_bounds_total
~~~

Đây là số samples bị reject vì cùng timestamp khác giá trị, sai thứ tự hoặc vượt phạm vi thời gian ở đường scrape.

Các Counter trên **không mặc định mang label job/instance của target gây lỗi**. Phải truy vấn chúng từ **self-scrape Prometheus server** đang gặp sự cố rồi dùng log **scrape_pool**, **target**, **num_dropped** để tìm exporter cụ thể.

### 7.3. Truy vấn số rejected samples trong 10 phút

~~~promql
increase(
  prometheus_target_scrapes_sample_duplicate_timestamp_total[10m]
)
~~~

~~~promql
increase(
  prometheus_target_scrapes_sample_out_of_order_total[10m]
)
~~~

~~~promql
increase(
  prometheus_target_scrapes_sample_out_of_bounds_total[10m]
)
~~~

Khi monitor nhiều Prometheus replicas, nên lọc theo **Prometheus self-monitoring job/instance/cluster**, không đọc những metrics này như per-exporter counters.

### 7.4. Các counters từ TSDB head

Mã nguồn TSDB hiện dùng một số counters (thường với label **type**):

~~~text
prometheus_tsdb_duplicate_samples_total
prometheus_tsdb_out_of_order_samples_total
prometheus_tsdb_out_of_bound_samples_total
prometheus_tsdb_too_old_samples_total
prometheus_tsdb_head_out_of_order_samples_appended_total
prometheus_tsdb_head_samples_appended_total
~~~

- **duplicate_samples_total:** reject tại Append hoặc drop tại Commit do timestamp đã có.
- **out_of_order_samples_total:** ingest thất bại khi OOO tắt.
- **out_of_bound_samples_total:** ingest thất bại do bounds khi OOO tắt.
- **too_old_samples_total:** mẫu ngoài OOO window khi OOO bật.
- **head_out_of_order_samples_appended_total:** OOO samples thực sự được append.
- **head_samples_appended_total:** tổng samples được append; không phải số observations nghiệp vụ.

Tính khả dụng/tên metrics có thể khác theo Prometheus version và TSDB implementation, nên xác minh trên /metrics thực của server.

### 7.5. Đọc accept và reject cùng lúc

~~~promql
sum by (type) (
  rate(prometheus_tsdb_too_old_samples_total[5m])
)
~~~

~~~promql
sum by (type) (
  rate(prometheus_tsdb_head_out_of_order_samples_appended_total[5m])
)
~~~

Nếu accepted OOO tăng nhưng too-old vẫn tăng, phải đo phân phối delay. Nếu duplicate vẫn tăng, window không giải quyết conflict timestamp. Counters là tín hiệu ingest chứ chưa chứng minh Count/Rate ở query đúng.

### 7.6. Tìm tên metric khi nâng version

~~~promql
{__name__=~"prometheus_(target_scrapes_sample_.*|tsdb_.*(duplicate|out_of_order|out_of_bound|too_old).*)"}
~~~

Đây là query khám phá cho self-metrics, không phải alert lâu dài. Trên hệ thống lớn, lọc theo đúng Prometheus self-scrape target hoặc dùng /metrics để tránh scan nhiều series không cần thiết.

### 7.7. Log messages và ngữ cảnh phải thu thập

~~~text
Error on ingesting samples with different value but same timestamp
Error on ingesting out-of-order samples
duplicate sample for timestamp
out of order sample
sample timestamp outside of allowed range
~~~

Câu chữ/log level thay đổi theo phiên bản và ingestion path. Luôn lấy **scrape_pool, target, series labelset, timestamp, component, num_dropped hoặc HTTP response** nếu có. Không chỉ grep một câu rồi đoán root cause.

### 7.8. Targets và Service Discovery API

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/targets?state=any'
~~~

So sánh **activeTargets**, **droppedTargets**, **labels**, **discoveredLabels**, **scrapeUrl**, **health**, **lastError**, **lastScrape**. Một URL khác không bảo đảm labelset cuối khác; hai scrape pools có thể cùng tạo output labels.

Danh sách dropped targets có thể bị giới hạn; rỗng không có nghĩa chưa từng có targets bị drop.

### 7.9. Series API chỉ hiển thị identity đã thấy

~~~bash
curl -fsSG 'http://prometheus-lab:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}'
~~~

Một series bị **hai sources trộn** vẫn xuất hiện như **một labelset** trong API. Series API không truy hồi những rejected samples và không ghi provenance theo từng sample. Cần raw exporters/logs để xác định writers.

### 7.10. Kiểm tra freshness và Counter resets

~~~promql
timestamp(http_requests_total{job="checkout"})
~~~

~~~promql
time() - timestamp(http_requests_total{job="checkout"})
~~~

~~~promql
resets(http_requests_total{job="checkout"}[30m])
~~~

Một spike resets sau khi thay relabeling có thể gợi ý hai Counters bị trộn, nhưng cũng có thể do process restart thật. Đối chiếu source process_start_time_seconds, deploy timestamps và raw /metrics trước khi kết luận.

### 7.11. TSDB status là thống kê, không phải bằng chứng provenance

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/tsdb'
~~~

Có thể trả series count và thống kê label names/values theo phiên bản. Series count giảm mạnh sau labeldrop là dấu hiệu cần kiểm tra, nhưng **không thể nhìn API này và biết hai writers nào đã merge**.

### 7.12. Không coi up=1 là bảo đảm mọi sample append thành công

Tùy cách scrape handling của phiên bản, một số samples có thể bị reject trong khi target vẫn đang expose metrics. Dù up khỏe, nếu self-counters báo duplicate/out-of-order, phải xem kỹ **mức độ mất mẫu và chất lượng dữ liệu**. Nếu up=0, cũng chưa chắc là timestamp lỗi: xem Targets lastError.

## 8. Runbook: từ lỗi ingest tới nguyên nhân gốc

### 8.1. Ma trận điều tra nhanh

| Triệu chứng | Nghi phạm | Bằng chứng |
|---|---|---|
| Duplicate timestamp ngay sau relabel | Hai writers thành cùng final labelset | Targets labels, config, log series |
| OOO chỉ ở remote backend | HA multi-senders, queue, write relabel | Sender/receiver logs, replica labels |
| Too-old sau Collector outage | Batch trễ quá window | Observation vs arrival time |
| Out-of-bounds sau migration | Nhầm epoch unit/clock | Timestamp, NTP, max time |
| Counter nhảy xen kẽ nhưng không log | Hai writers trộn theo thời gian | Raw /metrics cả hai, TSDB query |
| Chỉ một metric family lỗi | Duplicates trong exposition | Raw sample labels + timestamps |
| HA rate cao gấp đôi | Chưa dedup replicas | Query backend và replica labels |
| Recording metric nhảy qua lại | Hai rule groups cùng output labels | Recording rules, eval timestamps |
| Bật OOO nhưng duplicate tăng | Same-time different-value | Duplicate counter |
| up=1 nhưng một số metric vắng | Partial rejection/filter/query sai | Scrape counters, metric relabel |

### 8.2. Bước 1 — cố định nơi xảy ra lỗi

~~~text
Incident time range (UTC):
Component and version:
  local Prometheus / remote receiver / OTLP / recording
Affected metric + full labels:
One rejected sample timestamp/value:
Last accepted timestamp/value:
Error string + source log + num_dropped:
Scrape target or remote sender:
Expected source inventory:
Business/dashboard impact:
~~~

Không đổi cấu hình local TSDB nếu lỗi chỉ xuất hiện ở remote backend có chính sách thời gian và dedup riêng.

### 8.3. Bước 2 — xác nhận lỗi còn tăng

Theo dõi **increase/rate** các self-counters trong 5–10 phút trên đúng Prometheus instance. Nếu log chỉ nói về lỗi lịch sử đã ngừng sau rollback, chuyển sang đánh giá sample loss và phòng tái phát; không tăng OOO window để chữa logs cũ.

### 8.4. Bước 3 — tìm hai writers khả nghi

- Scrape path: Active Targets, Scrape URL, discoveredLabels, final target labels.
- OTLP path: service.name, service.instance.id, resource attributes, Collector fan-out/retries.
- Remote path: sender replicas, external_labels, write_relabel_configs, backend tenant.
- Recording path: cùng record name và output labels ở hai rule groups.

Phải so **đầy đủ final labelset**, không chỉ metric name và job. Nếu có hai labels khác nhau như replica=prom-a/replica=prom-b thì chưa có identity collision, nhưng query tổng có thể double-count.

### 8.5. Bước 4 — kiểm tra source /metrics

Trên môi trường có quyền:

~~~bash
curl -fsS 'http://checkout-a:9100/metrics'
curl -fsS 'http://checkout-b:9100/metrics'
~~~

So các dòng cùng metric name, labels, values và optional timestamps. Nếu hai dòng trùng ngay trong **một response**, sửa exporter. Nếu raw labels khác nhưng TSDB labels trùng, xem target/metric relabeling.

### 8.6. Bước 5 — lập timeline bằng UTC

~~~text
Writer A:
  observation timestamp, emitted timestamp, arrival time
Writer B:
  observation timestamp, emitted timestamp, arrival time
Receiver:
  previous accepted timestamp, rejected timestamp, TSDB.MaxTime
Config:
  OOO window, honor_timestamps, target identity
~~~

Nếu T mới nhỏ hơn T đã nhận nhưng đúng cùng một stream hợp lệ, xem late data/OOO. Nếu hai streams cùng identity, sửa nhãn trước.

### 8.7. Bước 6 — audit relabeling

| Nhãn | Writer A raw | Writer B raw | Final |
|---|---|---|---|
| __name__ | requests_total | requests_total | requests_total |
| job | checkout | checkout | checkout |
| instance | pod-a | pod-b | checkout |
| cluster | east | east | east |

Instance bị thay thành một constant tạo xung đột. Mọi thay đổi **labeldrop, labelkeep, replace, write_relabel_configs** đều cần xem xét như một phép biến đổi identity, không chỉ là kỹ thuật đặt tên.

### 8.8. Bước 7 — phân biệt nguồn ghi recording rules

Nếu exporter metrics phân biệt đúng nhưng recording metric bị lặp/collision, kiểm tra hai rules có cùng **record**, **nhãn đầu ra** và **evaluation times**. Không đổ lỗi network scrape khi raw sources hoàn toàn hợp lệ.

### 8.9. Bước 8 — xác định samples đã mất

Samples bị reject không tự xuất hiện lại khi sửa labels hoặc bật window. Ghi:

~~~text
Affected metrics/series and time range:
Rejected samples count and counter coverage:
Potentially interleaved samples without errors:
Dependency: recording/alerting/SLO/Grafana:
Is source data still available for replay?
Approved backfill path and safeguards:
~~~

Không đưa ra con số mất mẫu chính xác nếu chỉ có rejection counters mà **không đo được những series bị trộn âm thầm**.

### 8.10. Bước 9 — sửa có thể rollback

~~~text
Root cause:
  relabel overwrites instance with common value
Fix:
  retain unique per-target instance
  add shared service label for aggregation
Validation:
  two distinct series and correct rates
Risk:
  historical bad series remains until retention expires
Rollback:
  reviewed config changes, not blind revert to bad identity
~~~

Sửa labelset tạo series mới; dashboard/rules selectors cũng có thể cần cập nhật.

### 8.11. Bước 10 — nghiệm thu trong nhiều scrape intervals

1. Hai writers có stable, distinct final identities.
2. Rejected counters duplicate/OOO/too-old ngừng tăng ngoài mức dự kiến.
3. Các samples tại đúng timestamp/labels query được.
4. Counter rates/histogram Count và Sum không còn bất thường.
5. Backend HA dedup không double-count.
6. TSDB head series/memory không tăng vô hạn vì nhãn mới.
7. Alerting/recording rules và Grafana vẫn đúng.
8. Remote-write backlog/receiver error được xác minh độc lập.

### 8.12. Bước 11 — ghi loại lỗi

~~~text
CLASS:
  DUPLICATE_SAME_TIME_DIFFERENT_VALUE
  OUT_OF_ORDER
  TOO_OLD_OR_OUT_OF_BOUNDS
  LABEL_COLLISION_WITHOUT_REJECTION
  HA_DOUBLE_COUNT

LAYER:
  exporter, discovery, target_relabel, metric_relabel,
  recording_rules, collector, remote_write, receiver

CHANGE:
  timestamp fix, preserve labels, routing, backend HA dedup,
  bounded OOO, rollback, approved backfill
~~~

### 8.13. Bước 12 — tránh hành động phá hủy dữ liệu

Không xóa TSDB/WAL, chỉnh block files, gọi delete_series hoặc clean_tombstones chỉ để làm biến mất lỗi ingest. Những cách này không ngăn two writers tiếp tục phát cùng series identity và có thể mất dữ liệu. Backfill/replay muốn làm phải có quy trình được duyệt và test duplicate/ordering trước.

### 8.14. Một câu kết luận đủ bằng chứng

**Đạt:** “Sau khi target relabel thay instance của pod-a và pod-b thành checkout, hai exporters tạo cùng series. Scrape logs báo duplicate timestamps tại 10:02 UTC; khôi phục distinct instance labels làm rejection counter dừng tăng và rates ổn định.”

**Không đạt:** “Prometheus bị lỗi nên tăng out_of_order_time_window từ 0s lên 30m.”

## 9. Các mẫu khắc phục đúng tầng

### 9.1. Mẫu A: giữ nguồn identity khi scrape hai exporters

**Không nên** ghi đè instance của tất cả targets cùng service thành một constant. **Nên** để Prometheus gắn instance theo địa chỉ target, còn một label riêng để group:

~~~yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    static_configs:
      - targets:
          - "checkout-a:9100"
          - "checkout-b:9100"
        labels:
          service: checkout
          environment: staging
~~~

Expected series identities:

~~~text
requests_total{service="checkout",instance="checkout-a:9100",job="checkout"}
requests_total{service="checkout",instance="checkout-b:9100",job="checkout"}
~~~

Không thêm label "instance" trong static labels với cùng giá trị cho cả hai. Các labels thật còn có method, route, status tùy exporter.

### 9.2. Mẫu B: không drop nhãn identity tại metric relabel

Một rule:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'pod_uid|request_id'
~~~

có thể hợp lý **chỉ khi** các nhãn còn lại bảo đảm series uniqueness đúng semantic. Nếu pod_uid là định danh duy nhất giúp phân biệt hai writers, drop có thể gây collision; cần xét labelset đủ ngữ cảnh.

Để giảm cardinality không hợp nhất streams khác nhau, ưu tiên instrumentation với normalized route labels, bounded labels và tránh dynamic per-request values ngay từ SDK/exporter.

### 9.3. Mẫu C: honor_labels chỉ dùng khi có contract

~~~yaml
scrape_configs:
  - job_name: external-federation
    honor_labels: true
    static_configs:
      - targets: ["upstream-prometheus:9090"]
~~~

Đường federation có thể cần tôn trọng nhãn source. Nhưng trước khi bật, phải xác minh upstream cluster/instance labels phân biệt các series; nếu không có, thêm nhãn nguồn một cách có ý nghĩa và giới hạn phạm vi.

Với scrape ứng dụng thông thường, mặc định honor_labels:false thường giữ target identity rõ hơn. Không thay đổi chỉ để xóa nhãn exported_instance khỏi dashboard.

### 9.4. Mẫu D: xử lý exporter explicit timestamp bị lỗi

Nếu exporter trả timestamp cũ hoặc không tăng khi gửi snapshot hiện tại, cách ưu tiên là **sửa exporter** để timestamps theo thời điểm observation, hoặc không đính explicit timestamp nếu là live scrape snapshot.

Chỉ dùng:

~~~yaml
honor_timestamps: false
~~~

cho đúng job sau khi xác minh **observation timestamp không bắt buộc**, và đã test effects on freshness/alerts. Đây là một quyết định thay semantics, không thay cách các sources được phân biệt bằng labels.

### 9.5. Mẫu E: phân biệt remote-write HA replicas

Prometheus replica A:

~~~yaml
global:
  external_labels:
    cluster: production-east
    replica: prometheus-a
~~~

Prometheus replica B:

~~~yaml
global:
  external_labels:
    cluster: production-east
    replica: prometheus-b
~~~

Hai giá trị replica phải khác, cluster ổn định. Kế tiếp cấu hình HA dedup ở backend theo **tài liệu riêng của backend** và kiểm tra query không double-count. External labels outbound không giải quyết label collision giữa hai local scrape targets trong cùng Prometheus.

### 9.6. Mẫu F: tránh write relabel làm mất HA identity

Trước khi dùng:

~~~yaml
write_relabel_configs:
  - action: labeldrop
    regex: 'replica|cluster'
~~~

phải chứng minh backend có cơ chế authoritative dedup khác. Nếu không, hai senders có thể tạo final series trùng ở remote receiver. Giữ các labels cần thiết, tránh strip chúng chỉ để số series nhìn nhỏ hơn.

### 9.7. Mẫu G: OTLP resource attributes

Khi ingest OTLP vào Prometheus, tên service/resource và nhãn phân biệt instance phải được chuyển nhất quán. Một ví dụ cấu hình **chỉ dành cho version hỗ trợ**:

~~~yaml
otlp:
  promote_resource_attributes:
    - service.name
    - service.instance.id
    - k8s.cluster.name
    - k8s.namespace.name
~~~

Đây là lựa chọn có thể tăng cardinality. Kiểm tra **labels thực được tạo ra** sau OTel translation và rules của job/instance; không nghĩ mọi resource attribute mặc định được promote. Nếu hai collectors chuyển đổi cùng data thành hai labelsets khác nhau, có thể có double counting; nếu làm mất instance, có thể collision.

### 9.8. Mẫu H: tránh hai recording rules viết cùng output

Thay vì:

~~~yaml
groups:
  - name: group-a
    rules:
      - record: service:requests:rate5m
        expr: vector(1)
  - name: group-b
    rules:
      - record: service:requests:rate5m
        expr: vector(2)
~~~

đặt **hai metric names có ý nghĩa khác nhau** nếu thực sự đo hai tín hiệu, hoặc hợp nhất definition thành **một recording rule** duy nhất. Sử dụng **promtool check rules** và **promtool test rules** để bảo vệ tên, labels và query semantics.

### 9.9. Mẫu I: OOO hợp lệ ở đúng receiver

Chỉ sau khi loại trừ identity collision và có bằng chứng late data hợp lệ:

~~~yaml
storage:
  tsdb:
    out_of_order_time_window: 5m
~~~

Nên có change record mô tả vì sao chọn 5m, max observed lateness, metrics accepted/rejected, TSDB CPU/RAM/disk và rollback. Không tăng window vô hạn; không copy config đó vào **remote-write sender** khi lỗi thực nằm ở **receiver backend**.

### 9.10. Chọn giải pháp theo nguyên nhân

| Root cause | Sửa đúng | Sửa sai thường thấy |
|---|---|---|
| Two targets same labels | Khôi phục distinct instance/source label | Tăng timeout hoặc thay scrape schedule |
| Exporter fixed timestamp | Sửa timestamp tại exporter | Thêm random label mỗi sample |
| Batch legitimate OOO | Bounded window + ordered routing | Tắt tất cả timestamp không cần review |
| OTLP multiple collector fan-in | Sticky routing/dedup/temporality policy | Bật 30m window rồi coi xong |
| HA remote replica collision | Distinct external replica labels + backend HA policy | Drop replica label ở write relabel |
| HA data double-count | Query/ingest dedup đúng backend | Sum tất cả replicas |
| Recording rules same output | Một owner hoặc different metric names | Đổi evaluation ticks để tránh trùng |
| Wrong epoch unit | Sửa converter/source | Sửa time() trong Grafana |
| Too-old beyond retention | Evaluate replay/backfill authorized path | Xóa TSDB để “reset” |

## 10. Cảnh báo ingest errors và quan sát tính đúng dữ liệu

### 10.1. Cấu hình alert rules minh họa

Các Counter dưới đây thuộc **Prometheus self-metrics**, nên chỉ áp dụng khi bạn đang scrape metrics của chính Prometheus server. Labels job/instance ở rules này định danh **Prometheus self target**, không phải exporter gây duplicate.

~~~yaml
groups:
  - name: prometheus-ingestion-integrity
    interval: 30s
    rules:
      - alert: PrometheusScrapeDuplicateTimestamps
        expr: |
          rate(
            prometheus_target_scrapes_sample_duplicate_timestamp_total[5m]
          ) > 0
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Prometheus is rejecting conflicting duplicate timestamps"
          description: "Inspect scrape manager logs and target labels; avoid blindly raising OOO window."

      - alert: PrometheusScrapeOutOfOrderSamples
        expr: |
          rate(
            prometheus_target_scrapes_sample_out_of_order_total[5m]
          ) > 0
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Prometheus scrape has out-of-order rejected samples"
          description: "Check exporter explicit timestamps, label collisions and current TSDB policy."

      - alert: PrometheusTsdbTooOldSamples
        expr: |
          rate(
            prometheus_tsdb_too_old_samples_total[5m]
          ) > 0
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "TSDB rejected samples older than its OOO window"
          description: "Inspect sample timestamps, batch age, receiver window and TSDB.MaxTime."
~~~

Đây là rule file ví dụ, **không tự được tải vào Prometheus**. Phải test syntax và alert evaluation bằng đúng phiên bản, đặt severity/routing phù hợp. Nếu TSDB OOO support không bật, too_old counter có thể không tăng ngay cả khi out-of-order rejected tăng.

### 10.2. Không nhầm bộ đếm lỗi với per-target alert

~~~promql
rate(prometheus_target_scrapes_sample_duplicate_timestamp_total[5m])
~~~

là thống kê lỗi ở scrape manager, không tự mang nhãn target đã gây lỗi. Alert annotation chỉ nên nói **server ingest có rejected samples**, liên kết runbook và logs, tránh hiển thị instance self target như exporter lỗi.

### 10.3. Grafana dashboard cho lỗi TSDB

| Panel | Query/tín hiệu | Hạn chế |
|---|---|---|
| Duplicate at scrape | rate(prometheus_target_scrapes_sample_duplicate_timestamp_total[5m]) | Không có provenance từng source |
| OOO rejected at scrape | rate(prometheus_target_scrapes_sample_out_of_order_total[5m]) | Không hiển thị accepted OOO |
| TSDB too old | rate(prometheus_tsdb_too_old_samples_total[5m]) | Thường chỉ relevant với OOO bật |
| Accepted OOO | rate(prometheus_tsdb_head_out_of_order_samples_appended_total[5m]) | Accept không chứng minh data semantics đúng |
| TSDB head series | prometheus_tsdb_head_series | Series count thấp có thể do collision/drop |
| Latest sample time | time() - timestamp(metric) | Không đo toàn bộ series absence |
| Counter resets | resets(counter[30m]) | Restart hợp lệ cũng tăng |
| Backend send failures | Remote write sender/receiver self-metrics | Tên khác theo backend/version |

### 10.4. Chọn ngưỡng dựa trên business risk

Một sample bị reject trong 5 phút chưa chắc cần page, nhưng nếu đó là một Counter critical cho alert SLO, mất mẫu có thể quan trọng. Chọn **for**, severity và grouping dựa trên tần suất, error budget và tính sẵn có của nguồn khác. Tuyệt đối không dùng một threshold global rồi paging mọi shards mà không có phân biệt.

### 10.5. Alert when there are no self-metrics

Một Prometheus process chết sẽ ngừng expose chính các Counter đo ingest. Nếu chỉ chạy rules bên trong nó, không thể tự báo sự cố hoàn toàn. Cần **external monitor / Prometheus replica ở failure domain khác** và kiểm tra notification delivery.

### 10.6. Đo coverage của việc tự giám sát

~~~promql
up{job="prometheus-self"}
~~~

~~~promql
absent(up{job="prometheus-self"})
~~~

Những biểu thức này hoạt động khi có một Prometheus khác vẫn evaluate và quan sát được nguồn, hoặc khi local query còn chạy. Một local self-alert khi process chết sẽ không thực hiện; không nhầm **absence logic** với HA.

### 10.7. Đo chất lượng dữ liệu sau fix

Chỉ số “không có rejected samples” là chưa đủ. Với một Counter trước đây bị trộn, so:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

với tổng rates từ **hai series distinct per instance** và số request thực theo logs/test load. Nếu vẫn double-count, có thể backend đang lưu hai HA replicas chưa dedup. Nếu rate rất cao do false resets, rà xét bị trộn lịch sử và queries span khoảng cắt đổi labels.

### 10.8. Tránh dùng sum trực tiếp hai Counter của HA replicas

Nếu hai Prometheus replicas cùng scrape một exporter, query raw backend có thể chứa hai bản sao. **sum without(replica)** có thể double-count, không tự tạo HA dedup. Dùng dedup của backend nếu có hoặc chọn đúng canonical replica theo policy.

Nếu **hai ứng dụng replicas khác workload**, sum rates của chúng là phù hợp và không được HA dedup. Phải xác định rõ hai sources có đo **cùng events** hay **events disjoint**.

### 10.9. Cảnh báo xung đột im lặng khó viết một PromQL đơn

Khi hai sources cùng labelset nhưng timestamps không trùng, TSDB đã lưu chúng thành một series. PromQL **không có provenance** để tách A/B trở lại. Một alert dựa trên resets, variance hay sudden change chỉ là **heuristic**, cần corroboration bằng labels của sources và cấu hình.

Để phòng ngừa, review relabel transformations và contract tên/nhãn khi deploy là bắt buộc, không chỉ theo dõi counters lúc runtime.

### 10.10. Một acceptance SLO hữu ích

~~~text
For critical metrics:
  0 unexpected rejected duplicate samples during 30m validation
  0 unexpected OOO/too-old rejected samples during 30m validation
  Correct final identity for every expected writer
  Query population matches expected sources
  Rate/Histogram Count consistent with known traffic
  HA dedup verified at backend and Grafana
  No unbounded increase in TSDB head series
~~~

Đây là **bộ tiêu chí ví dụ** cho staging/validation; production có thể cần khác theo known late data policy và ưu tiên nghiệp vụ. Không dùng một mẫu số mặc định cho tất cả ingest paths.

## 11. Lab: mô phỏng collisions, ordering và nhận diện sai lầm

### 11.1. Phạm vi lab

Tất cả data và hostnames trong phần này là **giả định**. Có thể làm các câu tính tay không cần truy cập hệ thống. Nếu muốn thử trên Prometheus thật, chỉ sử dụng môi trường lab/receiver đã được cấp quyền; **không gửi samples trùng, cũ hoặc timestamp tương lai vào production**, không bật remote-write receiver công khai chỉ để thử nghiệm.

### 11.2. Bộ dữ liệu S cho các tình huống đơn giản

~~~text
Series S:
  requests_total{job="checkout",instance="a"}

Samples đến theo thứ tự:
  1) T=1000ms, V=10
  2) T=2000ms, V=20
  3) T=2000ms, V=20
  4) T=2000ms, V=30
  5) T=1500ms, V=15
  6) T=3000ms, V=35

OOO window: disabled
~~~

### 11.3. Bài A — samples 1 và 2

**Hỏi:** Hai mẫu đầu tiên có hợp lệ không?

**Đáp án:** Thường hợp lệ. Cùng identity, timestamp tăng 1000→2000ms; Counter 10→20 phù hợp.

### 11.4. Bài B — sample 3

**Hỏi:** Sample 3 có T=2000ms, V=20 trùng hẳn sample 2. Có nhất thiết tạo một error khác-value không?

**Đáp án:** Không. Same-time same-value có thể được xem như no-op/duplicate vô hại đối với giá trị; không tạo một sample thứ hai cùng timestamp. Vẫn cần tìm nguyên nhân gửi lặp nếu lặp liên tục.

### 11.5. Bài C — sample 4

**Hỏi:** Sample 4 T=2000ms, V=30, khác sample 2 đã nhận. Đây là lỗi nào?

**Đáp án:** **Duplicate timestamp with different value**. TSDB không cộng 20+30 và không lưu hai values khác nhau tại T=2000ms trong cùng series.

### 11.6. Bài D — sample 5

**Hỏi:** T=1500ms nhưng đến sau T=2000ms. Đây là lỗi nào khi OOO support tắt?

**Đáp án:** **Out-of-order**. Mẫu không trùng timestamp, nhưng timestamp đi lùi so với series đã append.

### 11.7. Bài E — sample 6

**Hỏi:** Sau các rejected points, T=3000ms, V=35 có thể ghi bình thường?

**Đáp án:** Có thể, nếu sample vẫn qua các validations khác; timestamp mới hơn 2000ms. Một rejected sample trước đó không có nghĩa TSDB không thể nhận mọi sample mới trong tương lai.

### 11.8. Bài F — log nào phù hợp?

**Hỏi:** Có log “Error on ingesting samples with different value but same timestamp”. Lỗi thuộc sample 4 hay sample 5?

**Đáp án:** Sample 4. Sample 5 là out-of-order, không phải same timestamp.

### 11.9. Bài G — case hai nguồn trộn không lỗi

~~~text
Final labelset S is identical for A and B
A: T=00s, V=100
B: T=05s, V=800
A: T=10s, V=110
B: T=15s, V=810
~~~

**Hỏi:** Có bắt buộc xuất hiện duplicate/out-of-order error?

**Đáp án:** Không, vì timestamps tăng. Nhưng data bị trộn hai Counters; raw requests rates và reset interpretation có thể sai. Cần sửa labels/owner ngay cả khi rejection counters bằng 0.

### 11.10. Bài H — instance labels bảo vệ hai nguồn

~~~text
A: requests_total{job="checkout",instance="pod-a"} 100
B: requests_total{job="checkout",instance="pod-b"} 800
~~~

**Đáp án:** Hai series khác nhau; muốn total requests rate dùng sum rate qua instances. Nếu cả hai là cùng workload sao chép từ HA sources, cần phân biệt với hai Pods xử lý events khác nhau.

### 11.11. Bài I — target relabel tạo collisions

~~~yaml
relabel_configs:
  - action: replace
    target_label: instance
    replacement: checkout
~~~

**Hỏi:** Vì sao ví dụ trên rủi ro với Pods A và B?

**Đáp án:** Biến nhãn instance khác nhau thành cùng constant, có thể khiến mọi metrics trùng nhau sau target relabel. Hướng sửa: giữ instance riêng, thêm shared service label.

### 11.12. Bài J — honor_labels=false

Exporter expose:

~~~text
requests_total{job="custom",instance="inside-app"} 10
~~~

Target có job="checkout", instance="pod-a:9100" và honor_labels=false.

**Đáp án:** Prometheus ưu tiên target job/instance; exporter values có thể được chuyển thành exported_job/exported_instance để bảo tồn, nên final identity có target job/instance. Không nhầm labels này với các labels tạo mới sau metric relabel.

### 11.13. Bài K — honor_labels=true

Vẫn ví dụ J, nếu honor_labels=true:

**Đáp án:** Khi conflict, exporter job/instance được giữ, target conflict labels bị bỏ. Nếu nhiều exporters đều expose job="custom", instance="inside-app", có rủi ro collision. Chỉ bật khi có contract như federation và đã kiểm tra final identity.

### 11.14. Bài L — metric relabel loại nhãn Pod

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'pod|instance'
~~~

**Đáp án:** Có thể merge series từ nhiều Pods vốn chỉ khác pod/instance. up không bị metric_relabel_configs ảnh hưởng như exporter samples, nên up=1 không chứng minh dữ liệu nghiệp vụ còn đúng.

### 11.15. Bài M — hai scrape pools cùng exporter

~~~text
job=checkout-static, instance=exporter:9100
job=checkout-k8s,    instance=exporter:9100
~~~

**Đáp án:** Khác job labels nên là hai series riêng, chưa có TSDB collision. Nhưng nếu sum mọi jobs có thể đếm trùng cùng workload; sau label normalization về cùng job thì có thể collision.

### 11.16. Bài N — phân biệt external labels ở local và remote

Prometheus A/B cùng scrape exporter, external_labels replica=prom-a/prom-b.

**Đáp án:** External labels phân biệt streams khi giao tiếp ra ngoài nếu không bị ghi đè/drop, không tự phân biệt local scrape targets trong một server. Cần backend HA dedup nếu query cả A/B.

### 11.17. Bài O — remote write bỏ nhãn replica

~~~yaml
write_relabel_configs:
  - action: labeldrop
    regex: replica
~~~

**Đáp án:** Có thể hợp nhất hai HA replica streams tại receiver, gây OOO/duplicate. Không được mặc định đây là một cách dedup an toàn.

### 11.18. Bài P — duplicate HA aggregation

Hai replicas cùng ghi Counter rate tương đương 100 req/s từ cùng exporter, có nhãn replica khác nhau.

**Đáp án:** Query sum qua cả hai không dedup có thể báo 200 req/s. Cần backend dedup theo contract hoặc chọn replica canonical; không xóa nhãn trước ingest tùy tiện.

### 11.19. Bài Q — OOO window boundary

Giả sử TSDB.MaxTime=12:00:00 và window=5m:

~~~text
Sample 11:58:00 → trong window
Sample 11:55:00 → đúng boundary
Sample 11:54:59 → trước window
~~~

**Đáp án:** Hai mẫu đầu có thể được chấp nhận nếu không trùng và thỏa các conditions khác; mẫu cuối là too-old. Tính theo MaxTime, không chỉ wall-clock ở thời điểm query.

### 11.20. Bài R — duplicate nằm trong OOO window

T=11:58 nằm trong window nhưng TSDB đã có value 10 ở chính timestamp đó, sample mới value 99.

**Đáp án:** **Same timestamp conflicting duplicate** vẫn cần từ chối. OOO window không có nghĩa ghi nhiều giá trị cho một thời điểm.

### 11.21. Bài S — không bật 30m vô điều kiện

Tài liệu OTLP có ví dụ 30m, nhưng nguồn chỉ trễ 20s khi Collector batching. Có bắt buộc chọn 30m?

**Đáp án:** Không. Chọn window từ phân phối delay thực, risk, TSDB resource budget và backend support; khi source label collision thì sửa identity trước.

### 11.22. Bài T — timestamp conversion

~~~text
Unix seconds = 1730000000
Milliseconds = 1730000000000
Nanoseconds  = 1730000000000000000
~~~

**Đáp án:** Các con số biểu diễn gần cùng một thời điểm nhưng khác đơn vị; nhầm fields có thể làm reject out-of-bounds. OTLP TimeUnixNano không phải Prometheus text exposition timestamp milliseconds.

### 11.23. Bài U — Collector batch nhận muộn

Hai points cùng labelset có observation times 12:00:10 và 12:00:05, point 12:00:10 đến receiver trước.

**Đáp án:** Point 12:00:05 là late/out-of-order dù arrival order tăng. Nếu data là historical hợp lệ, có thể dùng ordered routing hoặc bounded OOO window; không đổi nó thành t=12:00:11 chỉ để append trừ khi đổi semantics có chủ đích.

### 11.24. Bài V — hai recording rules cùng metric

Một group record service:requests:rate5m=1, group khác record cùng name/labels=2.

**Đáp án:** Có nguy cơ same-time conflict hoặc silent interleaving. Một recording metric phải có owner/definition rõ; sửa bằng cách hợp nhất hoặc đổi metric name/labels đúng semantics.

### 11.25. Bài W — self metric nào báo duplicate ở scrape?

**Đáp án:** **prometheus_target_scrapes_sample_duplicate_timestamp_total**. Đây là Counter từ scrape manager, không mặc định mang labels của target gây lỗi. Đọc logs để tìm scrape_pool/target.

### 11.26. Bài X — accepted OOO vs rejected too-old

**Đáp án:** **prometheus_tsdb_head_out_of_order_samples_appended_total** đếm OOO đã append; **prometheus_tsdb_too_old_samples_total** đếm mẫu quá cũ bị từ chối ở chế độ OOO. Cần xem cả hai, cùng các duplicate counters, trên đúng version.

### 11.27. Bài Y — query freshness

~~~promql
time() - timestamp(requests_total{job="checkout"})
~~~

**Đáp án:** Đo tuổi sample được chọn ở evaluation time, không cho biết writer nào đã gửi nếu series đã bị merge, và có thể empty khi series stale.

### 11.28. Bài Z — series API và hai sources

**Hỏi:** Query /api/v1/series chỉ trả một labelset. Có chắc chỉ một exporter đang gửi?

**Đáp án:** Không. Hai exporters trùng final labelset vẫn chỉ thành một series identity; cần Targets, raw /metrics, logs và label transforms để chứng minh provenance.

### 11.29. Bài AA — Counter resets

**Hỏi:** resets(requests_total[30m]) tăng sau đổi relabel, có chắc collision không?

**Đáp án:** Không. Reset thật do process restart cũng gây tăng. Correlate process_start_time_seconds, deployment, timestamp sequence và source metrics.

### 11.30. Bài AB — accepted không nghĩa dữ liệu đúng

**Hỏi:** Sau bật OOO, rejected OOO về 0 nhưng p95/request rate bất thường. Có thể kết luận fix thành công?

**Đáp án:** Không. Mở window có thể nhận thêm samples từ nguồn sai identity; cần kiểm tra đúng series, Count/Sum, aggregation và dedup.

### 11.31. Bài AC — xác định nguồn từ HTTP 400

Receiver remote write trả 400 duplicate sample for timestamp, sender vẫn scrape local bình thường.

**Đáp án:** Điều tra final remote labels, write_relabel_configs, external_labels, HA sender overlap và receiver logs; local up=1 không chứng minh backend ingest thành công.

### 11.32. Bài AD — khi nào cần replay/backfill?

Một số samples bị reject trong incident, nhưng source lịch sử còn lưu. Có thể đẩy lại qua endpoint production luôn không?

**Đáp án:** Không. Replay/backfill cần cơ chế được hỗ trợ chính thức, xét retention, timestamps, collisions và idempotence, có phê duyệt, backup/rollback và test trên staging.

### 11.33. Mẫu báo cáo lab

~~~text
LAB:
  Source identity A/B:
  Final labelset after transformations:
  Input timestamp/value sequence:
  OOO window and TSDB.MaxTime:
  Expected accepts, rejects and reason:
  Self metric and log evidence:
  Raw source comparison:
  Query result/Counter resets:
  Proposed fix and affected labels:
  Acceptance and rollback:
  PASS / CONDITIONAL / FAIL / NOT RUN:
~~~

Người học phải xác định được **nguyên nhân đúng tầng**, không chỉ đọc tên lỗi rồi tăng một cấu hình.

## 12. Case study: các nguyên nhân giống triệu chứng nhưng khác cách sửa

### 12.1. Case A — target relabel làm hai sources cùng identity

**Bối cảnh:** hai ứng dụng checkout-a/b expose requests_total. Ban đầu chúng có instance labels riêng, nhưng một commit thay toàn bộ instance bằng constant checkout để tạo legend ngắn trên Grafana.

| Giờ UTC | Sự kiện | Dấu hiệu |
|---|---|---|
| 09:00 | A/B có instance khác nhau | Hai Counter series hợp lệ |
| 09:15 | Reload relabel config | Cùng instance="checkout" |
| 09:16 | Hai scrapes gần nhau | Duplicate timestamp conflicts |
| 09:17 | Hai scrapes xen kẽ | Counter zigzag nhưng có thể không log |
| 09:20 | Alert rate bất thường | Fake reset do trộn hai nguồn |
| 09:25 | Khôi phục distinct instance | Tạo series mới, lỗi ngừng tăng |

**Root cause:** final labels từ hai exporters trở thành một TSDB identity. **Sửa:** bảo toàn instance, thêm service label để grouping. Dữ liệu cũ bị merge sẽ tồn tại trong khoảng retention, không tự được sửa khi đổi nhãn.

**Không sửa bằng:** tăng OOO window hoặc điều chỉnh scrape offsets để tránh chạm cùng timestamp.

### 12.2. Case B — batch đến muộn nhưng identity hợp lệ

Một SDK xuất đúng resource identity và TimeUnixNano. Collector retry một batch bị chậm:

~~~text
12:00:00 Receiver accepts S @12:00:00
12:04:00 Receiver accepts S @12:04:00
12:04:20 Old batch arrives with S @12:02:00
~~~

Không có nguồn khác tranh identity; mẫu T12:02 thuộc cùng stream, nhưng đến sau mẫu T12:04. Với OOO window 0s nó có thể bị reject. Nếu dùng bounded window phủ đủ khoảng trễ, TSDB có thể chấp nhận.

**Khắc phục:** kiểm tra routing/queue/retries trước; nếu cần hỗ trợ late data, đo max lateness để chọn window vừa đủ, theo dõi accepted OOO/too-old và resource overhead.

### 12.3. Case C — HA replicas cùng external labels khi remote_write

Hai Prometheus replicas A/B cùng scrape exporter E, đều remote_write tới backend C. Do copy-paste cả hai gắn:

~~~text
cluster="east"
replica="same"
job="node"
instance="n1:9100"
~~~

Tại local A/B không có conflict vì mỗi server sở hữu một TSDB. Nhưng ở backend C, two senders thành cùng series; timestamp có thể trùng hoặc đi ngược theo thứ tự gửi. C có thể reject và dashboards mất dữ liệu.

**Khắc phục:** unique replica labels ở outbound series và backend HA dedup rõ ràng. Nếu chỉ thêm replica labels mà không dedup ở query, HA duplicate vẫn có thể tạo **double count** khi aggregate.

### 12.4. Case D — recording rule collisions không cần scrape

~~~yaml
groups:
  - name: frontend
    rules:
      - record: service:error_rate5m
        expr: vector(0.01)
  - name: backend
    rules:
      - record: service:error_rate5m
        expr: vector(0.15)
~~~

Nếu hai groups evaluate vào timestamps khác nhau, một series có thể luân phiên 0.01→0.15 mà không reject. **Sửa:** một owner cho một recording metric name/label contract, hoặc đặt tên khác theo semantics; unit test recording output.

### 12.5. So sánh các case

| Case | Vấn đề | Có cần OOO window? | Sửa ưu tiên |
|---|---|---|---|
| A | Target label collision | Không | Khôi phục source identity |
| B | Legitimate late batch | Có thể | Ordered routing, bounded window |
| C | HA remote identity collision | Không phải sửa chính | Distinct replicas + HA dedup |
| D | Recording output trùng | Không | Owner/unique rule outputs |

Một bộ triệu chứng “Grafana spikes và một số samples bị reject” không chỉ ra được tầng gây lỗi. Phải dùng full labels/timestamps/counters để phân biệt.

## 13. Kế hoạch kiểm thử và triển khai an toàn

### 13.1. Validation config khác validation ingestion

~~~bash
promtool check config prometheus.yml
promtool check rules rules.yml
promtool test rules rules_test.yml
~~~

Đây là các lệnh **minh họa** để chạy ở repo/test workspace có quyền. Syntax/rule unit testing không tự kiểm tra identity collision giữa hai scrape sources hay TSDB append behavior thực.

### 13.2. Kiểm tra exposition từ exporter lab

Nếu phiên bản promtool hỗ trợ:

~~~bash
curl -fsS 'http://exporter-lab:9100/metrics' | promtool check metrics
~~~

Có thể phát hiện vấn đề exposition/metrics design, nhưng nó **không tự mô phỏng target relabel** hoặc so hai endpoints để tìm final labelset collision. Cần bước đối chiếu final labels riêng.

### 13.3. Contract của hai sources

~~~text
Source A:
  job=checkout, instance=a, requests_total=100
Source B:
  job=checkout, instance=b, requests_total=200
Expected:
  two distinct TSDB series
  sum=300 only if A/B count disjoint events
~~~

Nếu A/B là HA replicas đo cùng events, sum thành 300 là sai; khi đó cần backend dedup hoặc chọn canonical source theo policy.

### 13.4. Thử OOO boundary ở môi trường cô lập

~~~text
TSDB.MaxTime=12:00:00, window=5m
T=11:58:00 → potentially accepted (within window)
T=11:54:59 → too old
T=11:58:00 already exists but new value differs → conflict
~~~

Không gửi synthetic bad timestamps vào production. Test phải xác minh counters, stored samples và query results, không chỉ HTTP response.

### 13.5. Test collision không phát sinh rejection

Trong staging riêng, mô phỏng hai sources cùng identity, timestamps tăng xen kẽ. Hệ thống cần phát hiện **final identity không unique** qua config/inventory review; không phụ thuộc duplicate rejected counter. Đây là test quan trọng nhất để phòng lỗi âm thầm.

### 13.6. Tự động review những thay đổi nhãn nguy hiểm

- Có action **replace** instance thành constant?
- Có **labeldrop/labelkeep** ảnh hưởng instance, pod, cluster, replica, source?
- Có hai scrape jobs trỏ cùng endpoint ngoài chủ đích?
- Có hai recording rules cùng output name/label dimensions?
- OTLP translator có giữ đủ source identity?
- Remote **write_relabel_configs** có drop nhãn HA dedup?
- Có test labelset của ít nhất hai sources sau mọi transforms?

Static analysis chỉ phát hiện nguy cơ; người review cần hiểu data semantics và ownership.

### 13.7. Tiêu chí PASS sau sửa

~~~text
SOURCES:
  Known expected writers and per-source identity
  Stable distinct final labelsets
  Bounded cardinality

INGEST:
  No unexpected duplicate/OOO/too-old rejects
  Legitimate late samples accepted within policy
  Correct timestamp units and observation times

QUERY:
  Rates/Count/Sum agree with source population
  No interleaving and no HA double-count
  Recording/alert rules still correct

OPERATIONS:
  Logs/counters monitored
  Version/config change documented
  Safe rollback available
  No unauthorized data deletion or replay
~~~

### 13.8. Canary rồi mới rollout rộng

Thay relabel ở staging hoặc một shard trước, quan sát nhiều scrape intervals và so query. Thay OTLP/remote write cần đo retry queues; một rollback có thể khiến pending data được gửi với **nhãn cũ** sau khi series mới đã xuất hiện. Có kế hoạch cutover labels và hậu kiểm lịch sử.

### 13.9. Rollback không đơn giản quay lại lỗi cũ

Nếu sửa collision bằng distinct instance labels, rollback về config cũ gây collision có thể không chấp nhận được; cần một cấu hình dự phòng an toàn. Nếu OOO window gây memory pressure và phải giảm về 0, legitimate late data có thể lại bị reject; phải đồng thời sửa nguồn delay.

### 13.10. Định nghĩa ownership

~~~text
Metric name and semantic:
Source process/exporter/SDK:
Labels required for series identity:
Labels used only for aggregation:
Scrape job and target relabel:
Metric/write relabel:
Remote backend tenant + HA dedup policy:
Maximum expected lateness:
Owner and runbook link:
~~~

Lưu contract này vào quy trình thay đổi để một team không xóa nhãn identity chỉ nhằm giảm cardinality trong khi team khác dùng metric cho SLO.

## 14. Checklist nghiệm thu và nguồn tra cứu

### 14.1. Checklist xác minh series identity

- [ ] Đã ghi đủ **__name__ và toàn bộ label pairs** của một sample bị ảnh hưởng?
- [ ] Đã xác định số sources thực sự phát metric này, không chỉ số series trong TSDB?
- [ ] Đã so labels trước/sau **target relabeling**?
- [ ] Đã so labels trước/sau **metric relabeling**?
- [ ] Nếu dùng remote write, đã so labels sau **external_labels** và **write_relabel_configs**?
- [ ] Đã kiểm tra nhãn **job/instance** của exporters theo honor_labels?
- [ ] Không còn action thay instance của nhiều targets bằng cùng constant?
- [ ] Không có labeldrop/labelkeep làm mất identity bắt buộc?
- [ ] Có phân biệt HA replicas **cùng observation set** với app replicas **khác observation sets**?
- [ ] Không thêm request_id/random/timestamp label để chữa duplicate, gây cardinality explosion?
- [ ] Recording metrics có tên/nhãn/owner duy nhất theo semantics?
- [ ] Có kiểm tra trường hợp nhiều writers ghi xen kẽ mà **không có rejection logs**?

### 14.2. Checklist timestamps

- [ ] Có ghi sample timestamp, arrival time và TSDB last accepted/MaxTime?
- [ ] Timestamp dùng UTC, đúng đơn vị seconds/milliseconds/nanoseconds của protocol?
- [ ] Exporter live scrape có thực sự cần explicit timestamp không?
- [ ] honor_timestamps được chọn có ý thức, không dùng false chỉ để che collision?
- [ ] Clock/NTP/TSDB retention được xác minh khi out-of-bounds?
- [ ] Có phân biệt duplicate timestamp cùng giá trị với khác giá trị?
- [ ] Có phân biệt out-of-order với too-old/out-of-bounds?
- [ ] Có đo batch/queue/retry lateness khi OTLP/remote-write?
- [ ] Có xem tác động của start_timestamp, native histograms hoặc feature gates khi phù hợp?
- [ ] Cửa sổ OOO được chọn theo delay thực, không mặc định 30m?
- [ ] Không coi OOO window là cách giải quyết same timestamp conflict?

### 14.3. Checklist Prometheus và remote storage

- [ ] Đã xác định lỗi ở **local TSDB**, OTLP receiver hay **remote receiver backend**?
- [ ] Đã đọc scrape manager counters duplicate/out-of-order/out-of-bounds theo Prometheus self target?
- [ ] Đã đọc TSDB counters duplicate/OOO/too-old và accepted OOO khi có?
- [ ] Có log scrape_pool, target, timestamp, series labels hoặc sender ID?
- [ ] Targets API/Service Discovery đã được kiểm tra cùng labelset sau relabel?
- [ ] Không suy source provenance chỉ từ /api/v1/series?
- [ ] Có kiểm tra remote-write sender/receiver 4xx/retries/backlog?
- [ ] Hai HA Prometheus có distinct replica external labels tại backend khi cần?
- [ ] Backend dedup config và query semantics đã được xác nhận theo vendor/version?
- [ ] Không drop replica/cluster labels ở write_relabel khi chưa có backend dedup contract?
- [ ] Đã xác minh không double-count khi query nhiều replicas?
- [ ] Không nhầm absence of rejected samples với absence of collision?

### 14.4. Checklist chất lượng dữ liệu và an toàn

- [ ] Counter rate/resets trước và sau sửa phù hợp với source semantics?
- [ ] Histogram Count/Sum/bucket distribution không bị trộn nhiều sources?
- [ ] Grafana/query selector không bỏ nhãn quan trọng hoặc cộng chéo tenants?
- [ ] Có đo cardinality, TSDB head series và memory sau khi thêm labels phân biệt?
- [ ] Đã xác định khoảng thời gian cũ bị trộn hoặc rejected, và impact thực tế?
- [ ] Không khẳng định samples bị reject sẽ tự hồi phục khi reload config?
- [ ] Có kế hoạch backfill/replay được hỗ trợ nếu business cần khôi phục lịch sử?
- [ ] Có test hậu kiểm nhiều scrape intervals, không chỉ một lần up=1?
- [ ] Alert rules dùng đúng self-metrics của Prometheus đang gặp sự cố?
- [ ] Có monitor độc lập khi Prometheus không còn tự evaluate alerts?
- [ ] Không xóa TSDB/WAL hoặc gọi admin delete APIs để che lỗi?
- [ ] Có bản rollback/canary an toàn và change record?

### 14.5. Bảng ghi nhớ chống nhầm lẫn

| Điều quan sát | Kết luận được | Chưa chứng minh được |
|---|---|---|
| Duplicate timestamp reject | Cùng series+timestamp có conflict | Hai sources nào là root cause |
| OOO reject | Sample time đi sau cùng series theo thứ tự không hợp lệ | Mọi late sample đều sai dữ liệu |
| Too-old reject | Nằm ngoài OOO window/bounds cho phép | Nên tăng window lên 30m |
| No ingest errors | Không thấy rejection | Không có silent label collision |
| up=1 | Scrape hoạt động theo trạng thái hiện tại | Mọi samples business đều đúng |
| Two distinct replica labels | Hai remote series riêng | Backend đã dedup khi query |
| Head series giảm | Số series active giảm | Giảm cardinality hợp lệ |
| Counter resets tăng | Counter có những lần giảm được phát hiện | Chắc chắn label collision |
| Accepted OOO tăng | TSDB nhận thêm samples đến muộn | Data source/identity đúng |
| Sample freshness tốt | Có một sample mới theo query | Tất cả source streams được lưu |

### 14.6. Template biên bản điều tra

~~~text
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
TOPIC: Mẫu trùng thời điểm, sai thứ tự và xung đột nhãn giữa nhiều nguồn

INCIDENT:
  Start/end UTC:
  Local Prometheus or remote backend:
  Component/version:
  Scrape job/target or sender:
  Metric name, full labelset:
  Original source count and ownership:

SAMPLES:
  Last accepted timestamp/value:
  Rejected timestamp/value:
  Timestamp units:
  Arrival time / batch lag:
  OOO window and TSDB.MaxTime:
  Error class and log line:

LABEL TRANSFORMATIONS:
  Target labels before/after:
  honor_labels / honor_timestamps:
  Metric relabel:
  External labels/write relabel:
  OTLP resource mapping:
  HA dedup policy:

EVIDENCE:
  Scrape manager error counters:
  TSDB accepted/rejected counters:
  Raw source exposition:
  Targets API:
  Query and rate/reset behavior:
  Affected labels/time ranges:
  Business impact:

ACTION:
  Root cause:
  Fix:
  Validation window:
  Before/after comparison:
  Rollback and owner:
  Remaining historical gaps:
  PASS / CONDITIONAL / FAIL:
~~~

**Chỉ kết luận PASS** khi có chứng cứ về đúng labelset per writer, timestamp behavior, ingestion acceptance và query correctness. Nếu rejection counters đã về 0 nhưng chưa chứng minh hết silent collisions/double-count, ghi **CONDITIONAL**.

### 14.7. Tài liệu Prometheus chính thức

1. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric names, label pairs và time-series identity.
2. [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): nhãn job/instance của scrape targets.
3. [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): honor_labels, honor_timestamps, relabeling, external_labels, write_relabel và out_of_order_time_window.
4. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): Targets API, Series API, TSDB status, query/query_range và read-only diagnostics.
5. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, WAL, retention và remote storage integration.
6. [Prometheus — OpenTelemetry guide](https://prometheus.io/docs/guides/opentelemetry/): Collector batching, multiple replicas, OTLP receiver, OOO ingestion và resource labels.
7. [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): sample ordering, sharding và transport.
8. [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): protocol evolution và receiver capability.
9. [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL queues, retries và backlog.
10. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): series selectors, timestamps, staleness và lookback.
11. [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): timestamp, time, rate, resets và aggregation diagnostics.
12. [Prometheus — Relabeling documentation](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): labeldrop/labelkeep/replace semantics và nhãn đặc biệt.
13. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule group intervals, recording metric names và labels.
14. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions, for, labels và annotations.
15. [Prometheus — Rule unit testing](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): deterministic test cases cho recording/alerting outputs.
16. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): những chức năng TSDB/start timestamps có ordering requirements riêng.
17. [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): preserve nguồn metric labels khi scrape upstream Prometheus.

### 14.8. Nguồn mã Prometheus và phân tích chuyên sâu

18. [Prometheus source — scrape/metrics.go](https://github.com/prometheus/prometheus/blob/main/scrape/metrics.go): tên Counter rejected samples trong scrape manager.
19. [Prometheus source — tsdb/head.go](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go): head-series, duplicate, out-of-order, too-old và accepted OOO self-metrics.
20. [Prometheus source — remote write handler](https://github.com/prometheus/prometheus/blob/main/storage/remote/write_handler.go): xử lý lỗi Append trên remote-write receiver.
21. [PromLabs — Understanding duplicate samples and out-of-order timestamp errors](https://promlabs.com/blog/2022/12/15/understanding-duplicate-samples-and-out-of-order-timestamp-errors-in-prometheus/): phân tích của Julius Volz về xung đột giữa targets, recording rules, cùng timestamp và silent interleaving.
22. [OpenTelemetry — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): TimeUnixNano, source identity/resource attributes và temporality.
23. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): backend/datasource query trong các triển khai Grafana.

**Lưu ý phiên bản:** Những self-metric names, TSDB error categories, OOO window implementation và Remote Write/native histogram details có thể thay đổi theo phiên bản và backend. Các links vào source **main** mô tả code hiện hành, không bảo đảm cùng implementation với một bản phát hành cũ. Khi điều tra thật, lấy phiên bản server/receiver, kiểm tra metrics trên chính process đó và tra tài liệu/source tag tương ứng.

**Kết luận:** Mẫu trùng timestamp, out-of-order và xung đột nhãn chỉ có thể xử lý đúng khi xác định được **ai là writer, time series identity cuối là gì, timestamp là thời gian nào, và TSDB nhận hay từ chối sample vì quy tắc nào**. Mở out_of_order_time_window có thể giúp late data hợp lệ nhưng **không giải quyết same-time conflicting values hay hai sources mất nhãn phân biệt**. Ngược lại, giữ replica labels có thể chặn collision ở backend nhưng vẫn cần HA dedup để không double-count. Một quy trình vận hành tốt kết hợp **logs, scrape/TSDB counters, Targets và API, raw source samples, PromQL sanity checks**, rồi sửa đúng tầng và xác nhận qua nhiều chu kỳ với rollback rõ ràng.
