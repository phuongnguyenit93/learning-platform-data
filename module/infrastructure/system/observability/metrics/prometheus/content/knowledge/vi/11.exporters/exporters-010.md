# Đánh giá độ tin cậy, chi phí thu thập và ý nghĩa của metric do exporter cung cấp

## Mục tiêu bài học

Một exporter có thể trả về endpoint `/metrics` rất nhanh nhưng đang đọc dữ liệu cũ; có thể vẫn trả HTTP 200 khi hệ thống phía sau bị lỗi; hoặc có thể cung cấp hàng nghìn metrics mà chỉ một phần nhỏ hữu ích cho vận hành. Vì thế, đánh giá exporter không nên dừng ở việc thấy target **UP** trong Prometheus.

Bài thuộc chương **Exporter** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`. Nó nối hoạt động scrape, discovery và relabeling với chất lượng metric, chi phí TSDB, truy vấn PromQL và alerting/Grafana. Sau bài học, bạn có thể:

1. Phân biệt sức khỏe của **Prometheus scrape**, tiến trình **exporter**, **collector** và **nguồn dữ liệu** được đo.
2. Kiểm tra tính đúng đắn của metric về tên, loại đo, đơn vị, phạm vi, tính mới, độ đầy đủ và nhãn.
3. Ước lượng số sample, số series, băng thông, tải lên hệ thống nguồn và tác động lên TSDB.
4. Chọn scraper interval, timeout, giới hạn sample và các collector theo nhu cầu thực tế.
5. Dùng PromQL, `promtool` và thử nghiệm lỗi để kiểm chứng một exporter, không nhầm kết quả 0 với missing data.
6. Thiết kế dashboard/alert theo nhiều tầng và đưa ra quyết định giữ, tối ưu hoặc thay thế exporter.

**Nguyên tắc trung tâm:** Một metric chỉ hữu ích khi biết **nó đo gì, đo từ đâu, ở thời điểm nào, có còn đáng tin không và tốn bao nhiêu chi phí để tiếp tục thu thập**.

## 1. Exporter nằm ở đâu trong hệ thống Prometheus?

**Exporter** là chương trình lấy trạng thái hoặc số liệu từ một nguồn chưa có Prometheus instrumentation thích hợp, biến đổi chúng thành định dạng metrics mà Prometheus có thể scrape. Nguồn có thể là OS, DBMS, message broker, thiết bị mạng, hệ thống SaaS hoặc một ứng dụng cũ.

Ví dụ:

| Nguồn | Exporter/phương án thường gặp | Dữ liệu đo |
|---|---|---|
| Host Linux | Node Exporter | CPU, memory, disk, network, filesystem |
| Cơ sở dữ liệu | Exporter tương ứng DBMS, phiên bản được lựa chọn riêng | Số connection, trạng thái replication, counters về workload |
| Dịch vụ HTTP/DNS/TCP từ góc nhìn bên ngoài | Blackbox Exporter | Probe thành công, latency của các bước probe |
| Switch/router, thiết bị không cài được agent | SNMP Exporter | Counter/gauge từ OID/MIB thiết bị |
| JVM hoặc dịch vụ cũ | JMX Exporter hoặc custom exporter | Số liệu từ MBeans và trạng thái JVM |
| Ứng dụng do đội ngũ tự phát triển | Client library trực tiếp **hoặc** exporter thích hợp | Request, latency, errors, saturation |

**Không phải lúc nào cũng cần exporter.** Nếu quản lý mã nguồn ứng dụng, instrument bằng Prometheus client library thường đơn giản và sát ngữ nghĩa nghiệp vụ hơn. Exporter hữu ích khi phải chuyển đổi mô hình metrics của hệ thống ngoài hoặc không thể sửa ứng dụng.

~~~mermaid
flowchart LR
    SRC["Host / DB / SaaS / thiết bị"] -->|"API, query, sysfs hoặc SNMP"| EX["Exporter và collectors"]
    EX -->|"HTTP /metrics"| PR["Prometheus scrape"]
    PR --> REL["Metric relabeling"]
    REL --> DB["TSDB"]
    DB --> Q["PromQL / rules / Grafana"]
    EX --> HM["Exporter tự giám sát"]
    PR --> SM["up, scrape_duration, sample counts"]
    HM --> DB
    SM --> DB
~~~

### 1.1. Exporter gần nguồn đo hay tập trung?

Hướng dẫn Prometheus thường ưu tiên một exporter giám sát **một instance ứng dụng**, đặt gần nguồn đo nếu hợp lý. Điều này giúp các target được gán nhãn rõ ràng và Prometheus thực hiện discovery thay vì exporter phải ẩn nhiều instance phía sau.

Tuy nhiên, có ngoại lệ: Blackbox Exporter, SNMP Exporter và một số exporter truy cập thiết bị từ xa thường chạy tập trung rồi nhận **target cần probe** qua tham số. Khi đó, cần phân biệt:

- **Địa chỉ exporter:** nơi Prometheus gửi HTTP scrape.
- **Địa chỉ đối tượng được đo:** DB/website/thiết bị thực tế.
- **Nhãn `instance`:** phải được gắn đúng đối tượng muốn theo dõi; trong mô hình multi-target, nó thường khác host của exporter.

Một exporter tự đổi ngẫu nhiên sang DB replica khác sau mỗi scrape mà vẫn giữ cùng nhãn `instance` có thể làm counter reset và biểu đồ khó hiểu. Nếu mỗi instance quan trọng, nên theo dõi riêng từng instance để giữ định danh ổn định.

## 2. Độ tin cậy có nhiều tầng, không chỉ là up

### 2.1. Sáu lớp cần kiểm tra

| Lớp | Câu hỏi | Tín hiệu | Giới hạn |
|---|---|---|---|
| **1. Discoverability** | Prometheus còn nhìn thấy target không? | `/targets`, danh sách discovery, presence của `up` | Target biến khỏi discovery có thể không có `up=0` |
| **2. HTTP scrape** | Prometheus kết nối, nhận và parse response thành công không? | `up`, Last Scrape Error, `scrape_duration_seconds` | `up=1` chưa chứng minh backend khỏe |
| **3. Exporter/collector** | Tiến trình và từng collector hoạt động đúng không? | Metrics `process_*`/`go_*` nếu có; collector success/error | Endpoint còn sống có thể xuất tập metric thiếu |
| **4. Nguồn dữ liệu** | DB, thiết bị, endpoint bị đo còn truy cập và đo thành công không? | Exporter-specific `*_up`/`*_scrape_error`, `probe_success` | Ý nghĩa phụ thuộc exporter; không suy ra từ tên |
| **5. Tính mới và đầy đủ** | Dữ liệu thuộc thời điểm hiện tại, có đủ nhóm cần thiết không? | Source timestamp, exporter refresh age, sample count, expected series | Sample cũ có thể được xuất lại với giá trị hợp lệ |
| **6. Ngữ nghĩa và tích hợp** | Giá trị, nhãn và PromQL có phản ánh thực trạng không? | Metric contract, unit tests, dashboard/alert validation | Metric sai đơn vị vẫn có thể scrape thành công |

Đánh giá đáng tin cậy phải kết hợp các lớp. Không nên gọi một exporter “đạt chuẩn production” chỉ vì `curl /metrics` trả HTTP 200 và Prometheus hiển thị `up=1`.

### 2.2. up chỉ nói về lần scrape của Prometheus

Prometheus tự tạo:

~~~text
up{job="exampledb-exporter",instance="exampledb-exporter:9187"} 1
scrape_duration_seconds{job="exampledb-exporter",instance="exampledb-exporter:9187"} 0.43
scrape_samples_scraped{job="exampledb-exporter",instance="exampledb-exporter:9187"} 1200
scrape_samples_post_metric_relabeling{job="exampledb-exporter",instance="exampledb-exporter:9187"} 1000
~~~

Ý nghĩa:

- `up=1`: HTTP scrape đã được Prometheus xử lý thành công.
- `up=0`: scrape lỗi (timeout, HTTP status không phù hợp, payload invalid, lỗi TLS, sample limit, v.v.).
- **Không có `up`:** selector không khớp, target biến khỏi discovery hoặc series đã stale. Không phải là `up=0`.
- `scrape_duration_seconds` và các sample counts đo **lần lấy metrics**, không đo request/transaction nghiệp vụ.

Nếu exporter còn sống nhưng không đăng nhập được DB, nó có thể vẫn trả một payload hợp lệ (Prometheus `up=1`) kèm metric báo lỗi kết nối tới DB. Khi đó alert chỉ có `up==0` sẽ bỏ sót tình huống backend không sẵn sàng.

### 2.3. Exporter-specific up và collector success

Exporter cụ thể có thể xuất một metric riêng, ví dụ:

~~~text
# HELP exampledb_exporter_backend_up Whether the last DB collection succeeded.
# TYPE exampledb_exporter_backend_up gauge
exampledb_exporter_backend_up 0
~~~

**Đây là tên metric giả định của một custom exporter**, không phải metric chuẩn sẵn có trên mọi database exporter. Cần đọc danh mục metrics của đúng phiên bản exporter để biết ý nghĩa và cách đặt tên.

Với **Node Exporter**, có hai metric đã được dự án ghi nhận:

~~~text
node_scrape_collector_success{collector="filesystem"} 1
node_scrape_collector_duration_seconds{collector="filesystem"} 0.012
~~~

- `node_scrape_collector_success=1`: collector chỉ định thành công trong vòng thu thập.
- `node_scrape_collector_success=0`: collector không thu được dữ liệu đúng cách, dù exporter có thể còn trả HTTP 200.
- `node_scrape_collector_duration_seconds`: thời lượng của **collector**, không phải tổng thời gian scrape do Prometheus đo.

Nếu exporter bật nhiều collectors, một collector thất bại có thể làm mất một phần dữ liệu mà vẫn cho `up=1`. Muốn đánh giá độ tin cậy phải xem **collector success** và metrics bị thiếu.

### 2.4. Blackbox Exporter: up khác probe_success

Với Blackbox Exporter, Prometheus thường scrape endpoint `/probe` trên máy exporter, còn exporter thực hiện HTTP/TCP/DNS probe tới đích được chọn. Hai tầng này có trạng thái khác nhau:

~~~text
up{job="blackbox-http",instance="https://example.invalid/health"} 1
probe_success{job="blackbox-http",instance="https://example.invalid/health"} 0
~~~

**Cách hiểu:** Prometheus lấy được kết quả probe từ exporter, nhưng **probe tới dịch vụ đích thất bại**. Đây có thể là một sự cố thật của dịch vụ bên ngoài, không phải lỗi đường scrape.

Ngược lại, nếu `up=0`, Prometheus có thể không scrape được chính exporter hoặc response probe không hợp lệ; khi đó `probe_success` có thể absent thay vì bằng 0. Vì vậy, cần hai alert riêng: lỗi lấy kết quả probe và probe thất bại.

### 2.5. Sức khỏe nhiều tầng: bảng quyết định

| `up` | Backend/collector metric | Dữ liệu ứng dụng | Cách đọc |
|---|---|---|---|
| 1 | 1 / success | Có và hợp lý | Đường scrape và nguồn đo có vẻ hoạt động, vẫn cần kiểm tra freshness/semantics |
| 1 | 0 / failed | Có một phần | Exporter trả metrics nhưng nguồn/collector lỗi hoặc thiếu dữ liệu |
| 0 | Không có sample mới | Không có dữ liệu mới | Scrape thất bại; xem Last Error thay vì suy ra backend down |
| Không có series | Không có series | Có thể không có series | Target có thể biến khỏi discovery, thay label hoặc Prometheus dừng |
| 1 | 1 / success | Giá trị cũ lặp lại | Có thể cache stale, lỗi refresh hoặc thực sự không có thay đổi; xem source timestamp |

## 3. Chọn cách phản ánh lỗi nguồn trong exporter

Theo hướng dẫn viết exporters của Prometheus, khi exporter không lấy được nguồn có hai mẫu thiết kế phổ biến.

**Mẫu A — trả HTTP 5xx khi không có metrics hữu ích:** Prometheus đặt `up=0`. Cách này dễ vận hành cho trường hợp “mọi dữ liệu từ nguồn đều thất bại”, nhưng không phân biệt tự thân exporter down với lỗi backend.

**Mẫu B — vẫn trả HTTP 200 với metric lỗi/`*_up` riêng:** Prometheus `up=1`, còn `exampledb_exporter_backend_up=0` hoặc metric tương ứng báo nguồn không lấy được. Cách này phù hợp khi exporter vẫn còn **metrics hữu ích khác**, như lỗi collector, process metrics hoặc trạng thái các nguồn còn lại.

Không có lựa chọn nào đúng tuyệt đối cho mọi exporter. Cần ghi rõ trong metric contract và test:

1. Khi nguồn đứt kết nối, exporter trả HTTP status nào?
2. Metric lỗi được xuất với giá trị bao nhiêu? Có giữ các metrics cũ không?
3. Nếu không có quan sát, metric biến mất hay được xuất bằng 0?
4. Nếu có nhiều collector, có báo lỗi riêng cho mỗi collector hay chỉ lỗi tổng?
5. Các metrics còn lại có được hiểu là **dữ liệu còn mới** hay chỉ là cache?

### 3.1. Không biến “không đọc được” thành số 0

Giả sử nguồn DB có `db_connections_active=134`. Khi kết nối lỗi, exporter xuất `db_connections_active=0` sẽ khiến dashboard hiểu nhầm tất cả connection đã biến mất. Giá trị 0 là số đo **có ý nghĩa**, còn “không đọc được” là **trạng thái dữ liệu không hợp lệ/không có quan sát**.

Tùy hợp đồng metric, có thể:

- Bỏ sample không thể đo và xuất metric `*_up=0` hoặc `*_scrape_error=1`.
- Giữ cache có chỉ báo **timestamp lần lấy nguồn thành công** và một validity metric riêng; người dùng truy vấn phải nhìn thấy độ cũ.
- Nếu mọi thông tin đều không đáng tin, trả lỗi scrape theo thiết kế của exporter.

Không phát NaN hoặc 0 vô điều kiện để “lấp chỗ trống”; cả hai có thể làm sai PromQL và alert khi không được định nghĩa trước.

### 3.2. Dữ liệu hết hạn và cache

Exporter có thể được phép cache phép thu thập rất tốn kém, nhưng phải công khai chu kỳ cập nhật. Ví dụ hợp đồng có thể định nghĩa:

~~~text
# HELP exampledb_last_successful_collection_timestamp_seconds Unix time of last successful DB fetch.
# TYPE exampledb_last_successful_collection_timestamp_seconds gauge
exampledb_last_successful_collection_timestamp_seconds 1796510000

# HELP exampledb_exporter_backend_up Whether the last DB collection succeeded.
# TYPE exampledb_exporter_backend_up gauge
exampledb_exporter_backend_up 1
~~~

Đây là metric mẫu của custom exporter. Với timestamp, dùng PromQL:

~~~promql
time()
-
exampledb_last_successful_collection_timestamp_seconds
~~~

Nếu giá trị lớn hơn 120 giây trong hệ thống **kỳ vọng refresh mỗi 30 giây**, dữ liệu có thể stale **ngay cả khi `up=1`**. Ngưỡng phải dựa trên nguồn và cách cache thật, không phải một con số áp dụng đồng loạt. Metric timestamp **cần được cập nhật khi đọc nguồn thành công**, không cập nhật chỉ vì exporter trả lại cache.

Sự khác biệt quan trọng: **sample timestamp của Prometheus** phản ánh thời điểm scrape; nếu exporter gửi lại số đo cũ nhưng không báo source timestamp, lần scrape mới có thể khiến dữ liệu trông rất mới dù **nội dung đã cũ**.

## 4. Đánh giá ý nghĩa của từng metric, không chỉ kiểm tra tên

Một exporter đáng tin phải có tài liệu giải thích metric **đo đại lượng gì, đơn vị nào, từ nguồn nào, dưới phạm vi nào và được cập nhật khi nào**.

### 4.1. Bản kiểm kê ngữ nghĩa

| Thuộc tính | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| **Tên** | Có mô tả đúng đại lượng và subsystem? | `exampledb_connections_active` |
| **Metric type** | Counter, gauge, histogram, summary hay untyped? | Active connections là gauge |
| **Đơn vị** | Seconds, bytes, ratio, count hay đơn vị vendor? | Duration nên là giây; size nên là byte |
| **Nguồn** | OS, API, DB query, cache hay exporter process? | Số sessions từ DB instance |
| **Phạm vi** | Một process, một instance, một cluster hay tổng fleet? | Node-local khác cluster-wide |
| **Thời điểm** | Đo khi scrape hay phản ánh lần refresh trước? | Timestamp fetch thành công |
| **Cửa sổ thời gian** | Giá trị hiện tại, kể từ restart hay tổng trong 1 phút? | Counter kể từ restart |
| **Nhãn** | Nhãn nào phân biệt nguồn và chiều đo? | `instance`, `database`, `state` |
| **Tình trạng lỗi** | Khi không đọc được, sample mất, zero hay stale cache? | `*_up=0` cùng sample absent |
| **Phiên bản** | Định nghĩa/nhãn có đổi theo exporter/DB version? | Tên metric mới sau upgrade |

**Metric contract** nên được review trước khi dùng làm SLO hoặc paging alert. Một tên giống nhau giữa hai exporter không đảm bảo chúng cùng đơn vị, cùng phạm vi và cùng thời điểm đo.

### 4.2. Phân biệt counter, gauge và histogram

Ví dụ metrics dạng text của một exporter giả định:

~~~text
# HELP exampledb_connections_active Current active connections observed in one DB instance.
# TYPE exampledb_connections_active gauge
exampledb_connections_active{database="orders"} 134

# HELP exampledb_queries_total Total queries reported by the database since statistics reset.
# TYPE exampledb_queries_total counter
exampledb_queries_total{database="orders",result="ok"} 153290

# HELP exampledb_query_duration_seconds Query duration observations.
# TYPE exampledb_query_duration_seconds histogram
exampledb_query_duration_seconds_bucket{database="orders",le="0.01"} 100
exampledb_query_duration_seconds_bucket{database="orders",le="0.1"} 190
exampledb_query_duration_seconds_bucket{database="orders",le="+Inf"} 200
exampledb_query_duration_seconds_sum{database="orders"} 7.6
exampledb_query_duration_seconds_count{database="orders"} 200
~~~

**Giả định quan trọng:** Đây là ví dụ minh họa một custom exporter. Không thể mặc định exporter database bất kỳ có đúng những tên metric trên.

- `exampledb_connections_active` là **gauge**: được tăng hoặc giảm theo trạng thái hiện tại, không dùng `rate()` để tìm “tốc độ connection”.
- `exampledb_queries_total` là **counter**: đếm số query theo nguồn, có thể reset khi DB thống kê reset hoặc server restart; dùng `rate()`/`increase()` trước khi `sum()`.
- `exampledb_query_duration_seconds` là **classic histogram**: các bucket `le` đếm cộng dồn; cần tính rate của `_bucket` rồi `histogram_quantile()`. Các số liệu histogram giả định phải xuất từ **quan sát thực** chứ không nên tổng hợp sai từ một gauge “average latency” mà vendor trả về.

Nếu backend chỉ cung cấp **số trung bình** chứ không có phân phối quan sát, exporter không thể khôi phục một histogram chính xác từ mỗi số trung bình. Đừng mô tả một phép đo suy diễn là phân phối gốc.

### 4.3. Câu hỏi về reset, phạm vi và tính cộng gộp

Hai counter có cùng tên `queries_total` từ hai DB replica có thể cộng được **chỉ khi** chúng đại diện cho hai phần workload tách biệt. Nếu mỗi replica báo một **cùng giá trị tổng cấp cluster**, cộng hai replica sẽ đếm đôi.

Tương tự:

- `sum(node_memory_MemAvailable_bytes)` có thể hợp lý để ước lượng lượng memory available trên tập host đã chọn, nhưng **không** nên gọi là memory available của một node.
- `avg(exampledb_connections_active)` cho “trung bình theo instance”, không cho tổng connection toàn cluster.
- `max()` trên queue depth có thể phản ánh điểm tắc nặng nhất, trong khi `sum()` cho tổng backlog.
- Số counter có reset giữa hai scrape có thể ảnh hưởng rate; exporter nên giữ định danh instance ổn định để Prometheus phát hiện reset đúng.
- Histogram/summaries có sai số định nghĩa khác nhau. Không cộng p95 đã tính trên từng replica để suy ra p95 fleet-wide.

Khi đọc HELP/TYPE, cần xem cả **sự kiện tạo số đếm**, **lúc reset**, **nguồn có trùng với nguồn khác không** và **đơn vị**. Một metric hợp lệ về syntax vẫn có thể gây quyết định sai nếu tổng hợp sai ngữ nghĩa.

### 4.4. Tránh metrics trùng chức năng và total bị đếm đôi

Theo hướng dẫn Prometheus, exporter không nên sao chép cùng metrics host/process nếu Node Exporter hoặc client library đã cung cấp cùng dữ liệu, trừ khi có lý do rõ. Nó làm tăng chi phí và tạo hai nguồn sự thật khác nhau.

Ví dụ không tốt:

~~~text
# Nếu hai giá trị đầu đã mô tả toàn bộ workload:
exampledb_queries_total{result="ok"} 100
exampledb_queries_total{result="error"} 4
exampledb_queries_total{result="total"} 104
~~~

Query `sum(exampledb_queries_total)` sẽ trả **208** thay vì 104. Nên bỏ series `result="total"` và để PromQL tự cộng, hoặc xuất một metric tên khác nếu tổng thực sự có phạm vi khác.

Tương tự, không cần exporter xuất hàng loạt “average 1m/5m/15m”, min/max từ thời điểm không rõ khi Prometheus có thể tính rate/window rõ ràng từ counters/sum/count. Tránh các metrics không có thời gian đo được định nghĩa.

## 5. Đánh giá chi phí thu thập theo từng lớp

Một exporter tạo chi phí ở **nhiều nơi cùng lúc**: hệ thống nguồn chịu các API calls/SQL queries; tiến trình exporter tiêu tốn CPU/RAM; mạng truyền response; Prometheus parse và ingest; TSDB/WAL lưu sample và index; rules, Grafana và remote write tiếp tục dùng tài nguyên.

| Chi phí | Nơi phát sinh | Chỉ số/bằng chứng cần xem |
|---|---|---|
| **Lấy dữ liệu nguồn** | DB/thiết bị/vendor API | Thời gian truy vấn, query count, CPU/IO của nguồn, API quota |
| **Exporter process** | Host/container exporter | CPU/RAM, số goroutine/process, lỗi collector và collector duration |
| **HTTP scrape** | Exporter + mạng + Prometheus | `scrape_duration_seconds`, response bytes, timeout, failures |
| **Ingest** | Prometheus TSDB/head/WAL | `scrape_samples_post_metric_relabeling`, `scrape_series_added`, `prometheus_tsdb_head_series` |
| **Lưu trữ dài hạn** | TSDB blocks/remote backend | Dung lượng thực, retention, compression, queue lag, số samples ghi |
| **Truy vấn/alert** | Prometheus, Grafana, recording rules | Query duration, rule evaluation duration, label cardinality |
| **Tích hợp bên ngoài** | Remote write, Alertmanager, dashboards | Traffic/queue, read amplification, khả năng đáp ứng SLO |

Một exporter có payload nhỏ nhưng chạy câu SQL `COUNT(*)` quét bảng lớn sau mỗi 15 giây có thể làm DB bị ảnh hưởng mạnh, dù Prometheus chỉ nhận vài sample. Ngược lại, Node Exporter có chi phí query nguồn thấp nhưng một collector mở rộng có thể xuất rất nhiều series, làm TSDB và query tốn kém.

### 5.1. Chi phí theo thời gian và timeout

Ví dụ một job:

~~~yaml
scrape_configs:
  - job_name: exampledb-exporter
    scrape_interval: 30s
    scrape_timeout: 15s
    static_configs:
      - targets: ["exampledb-exporter:9187"]
~~~

Hãy đo:

~~~promql
scrape_duration_seconds{job="exampledb-exporter"}
~~~

~~~promql
max_over_time(scrape_duration_seconds{job="exampledb-exporter"}[30m])
~~~

~~~promql
up{job="exampledb-exporter"} == 0
~~~

Nếu scrape mất 13–14 giây trong job có timeout 15 giây, đây là dấu hiệu **biên an toàn hẹp**. Không có ngưỡng 80% đúng cho mọi exporter: workload, độ biến động và tần suất lỗi mới quyết định biên hợp lý.

Trong phiên bản có `extra_scrape_metrics`, bật:

~~~yaml
scrape_configs:
  - job_name: exampledb-exporter
    scrape_interval: 30s
    scrape_timeout: 15s
    extra_scrape_metrics: true
    static_configs:
      - targets: ["exampledb-exporter:9187"]
~~~

Sau đó xem tỷ lệ thời lượng dùng hết timeout:

~~~promql
scrape_duration_seconds{job="exampledb-exporter"}
/
scrape_timeout_seconds{job="exampledb-exporter"}
~~~

**`scrape_timeout` không được lớn hơn `scrape_interval`.** Tăng timeout một cách vô điều kiện có thể khiến sự cố kéo dài và che nguyên nhân query/exporter chậm; giảm interval có thể làm số lần truy vấn nguồn tăng đáng kể.

### 5.2. Công thức số sample/ngày

Một mô hình ước lượng đơn giản:

\[
N_{\mathrm{day}} \approx
N_{\mathrm{targets}}
\times N_{\mathrm{samples/scrape}}
\times \frac{86400}{\mathrm{scrape\ interval\ (s)}}
\]

Giả sử:

- Có **40 exporter targets**.
- Mỗi target xuất khoảng **2.000 sample được ingest** mỗi scrape.
- `scrape_interval` = **15 giây**.
- Mọi target được scrape thành công liên tục.

Khi đó:

\[
40 \times 2000 \times \frac{86400}{15}
= 460\,800\,000\ \text{samples/ngày}.
\]

Đây là **ước lượng samples do exporter cung cấp**, chưa cộng mọi metrics scrape tự sinh, recording rule samples, stale markers và những nguồn khác. Nó **không** phải số giao dịch và **không trực tiếp cho biết dung lượng disk**.

Nếu chuyển cùng workload từ 15 giây sang 30 giây:

\[
40 \times 2000 \times \frac{86400}{30}
= 230\,400\,000\ \text{samples/ngày}.
\]

Về mặt lý thuyết, số lần scrape và tổng sample giảm một nửa. Đổi lại, độ phân giải thời gian thấp đi; query `rate()` trên cửa sổ quá ngắn có thể thiếu sample và detection latency có thể tăng. Chọn interval cần dựa trên yêu cầu quan sát thực, không đơn thuần để tiết kiệm disk.

### 5.3. Băng thông ≠ chi phí TSDB

Giả sử body `/metrics` chưa nén là **500 kB** mỗi target mỗi scrape và có 40 target, 15 giây một lần. Băng thông payload thô ước tính:

\[
500\,000 \times 40 \times \frac{86400}{15}
=115\,200\,000\,000\ \text{byte/ngày}
\approx 115.2\ \mathrm{GB/ngày}.
\]

Đây chỉ là **ước lượng kích thước response không nén**. Trong vận hành, HTTP compression, header, giao thức, network topology và cache có thể khiến lưu lượng thực khác số này. Dung lượng WAL/TSDB cũng khác vì cách mã hóa chuỗi thời gian, nén block, index, số nhãn và series churn.

Hai nguyên nhân chính làm chi phí khó dự đoán từ “số sample”:

1. **Cardinality:** nhiều series có ít sample vẫn có thể tạo index/churn tốn kém.
2. **Kích thước một sample và nhãn:** native histogram chứa cấu trúc bucket, còn các loại sample/label khác có chi phí khác nhau.

Vì vậy, hãy đo **cả** sample rate, series count, payload bytes, storage size và tốc độ query, thay vì dùng một hệ số byte/sample cố định như bảo đảm.

### 5.4. Series cardinality và nhãn động

Số series của một metric có thể xấp xỉ bằng tích số giá trị trên từng nhãn nếu mọi tổ hợp đều tồn tại.

Giả sử exporter xuất metric `exampledb_query_duration_seconds_bucket` theo:

- 3 databases,
- 4 query classes,
- 5 status groups,
- 12 classic histogram buckets kể cả `+Inf`.

Số series bucket có thể là:

\[
3\times4\times5\times12=720.
\]

Nếu thêm nhãn `query_id` với hàng nghìn giá trị, cardinality có thể tăng nhiều bậc. Mỗi sample mới tạo khi query ID đổi thường tồn tại không lâu, tạo **series churn** và khiến TSDB head/index phải làm thêm việc.

Các nhãn không nên đưa vào metric do exporter cung cấp: full SQL text, transaction ID, session ID có thay đổi liên tục, request ID, email, access token hoặc nội dung lỗi nguyên văn. Thay bằng nhóm hữu hạn như `query_class`, `result`, `database` hoặc `error_type`.

Theo dõi:

~~~promql
scrape_series_added{job="exampledb-exporter"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

**`scrape_series_added` là số series mới ước tính trong một scrape**, không phải counter tích lũy. Không áp dụng `rate()` như với counter request. `prometheus_tsdb_head_series` biểu diễn số active head series trên **toàn Prometheus server**, không chỉ job exporter; cần tách phạm vi khi điều tra.

### 5.5. Đo sample count trước và sau metric relabeling

Các metrics tự sinh:

~~~promql
scrape_samples_scraped{job="exampledb-exporter"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="exampledb-exporter"}
~~~

~~~promql
scrape_samples_scraped{job="exampledb-exporter"}
-
scrape_samples_post_metric_relabeling{job="exampledb-exporter"}
~~~

Nếu scrape có 3.000 sample trước relabeling và 2.000 sample sau, tức **khoảng 1.000 sample đã bị loại**. Điều này có thể giảm chi phí local ingestion, nhưng **không giảm số mẫu exporter phải tạo hoặc truyền qua mạng** — relabeling xảy ra sau scrape.

Không dùng `rate(scrape_samples_scraped[5m])` để biểu thị tốc độ ingest: đây là **gauge sample count của từng lần scrape**, không phải counter cộng dồn. Nếu cần ước lượng samples/s, dùng số sample mỗi scrape chia **scrape interval cấu hình** trong tính toán dung lượng, đồng thời kiểm tra số scrape thành công và biến động thực tế.

### 5.6. Giới hạn bảo vệ tài nguyên

Ví dụ cấu hình tham khảo:

~~~yaml
scrape_configs:
  - job_name: exampledb-exporter
    scrape_interval: 30s
    scrape_timeout: 15s
    sample_limit: 8000
    body_size_limit: 8MB
    extra_scrape_metrics: true
    static_configs:
      - targets:
          - "exampledb-exporter:9187"
~~~

- `sample_limit` giới hạn số sample **sau metric relabeling**; vượt giới hạn làm **toàn bộ scrape thất bại**, dẫn đến `up=0`.
- `body_size_limit` giới hạn kích thước response chưa nén; vượt giới hạn cũng làm scrape thất bại.
- `label_limit` cùng giới hạn độ dài tên/giá trị nhãn giúp giảm rủi ro ingest label cực lớn.
- Các limits không thay thế việc thiết kế instrumentation hợp lý. Giới hạn quá thấp có thể làm mất hoàn toàn lần scrape quan trọng.

Với `extra_scrape_metrics: true`, có thể kiểm tra:

~~~promql
scrape_samples_post_metric_relabeling{job="exampledb-exporter"}
/
(scrape_sample_limit{job="exampledb-exporter"} > 0)
~~~

Lọc `scrape_sample_limit > 0` vì giá trị **0 có nghĩa là không đặt giới hạn**, không phải exporter bị cấm xuất sample.

Lệnh kiểm tra cấu hình:

~~~bash
promtool check config prometheus.yml
~~~

Dùng `promtool` **cùng phiên bản** với server mục tiêu để tránh chênh lệch về parser và options.

## 6. Chi phí thu thập trên hệ thống nguồn

### 6.1. Mỗi scrape có thể là một truy vấn tốn kém

Một exporter database có thể chạy nhiều query thống kê mỗi lần Prometheus scrape. Nếu có 3 Prometheus replica hoặc nhiều workspace độc lập cùng scrape exporter, số lần đọc nguồn có thể nhân lên mà người quản trị DB không nhận ra.

Ví dụ giả định:

- Một lần scrape chạy **8 câu query** tới DB.
- Prometheus scrape mỗi **15 giây**.
- Có **2 máy Prometheus** cùng scrape một exporter.

Số query thống kê mỗi phút:

\[
8\times\frac{60}{15}\times2 = 64\ \text{query/phút}.
\]

Nếu mỗi câu query gọi một view hệ thống nhanh, chi phí có thể chấp nhận được. Nếu query scan bảng lớn hoặc giữ lock, ảnh hưởng production có thể nghiêm trọng. **Không đánh giá exporter chỉ từ số sample trả về**.

Khi đánh giá chi phí nguồn, đo tối thiểu:

1. Số lệnh/query/API call mỗi lần scrape và khoảng thời gian thực thi.
2. Tải CPU, disk IO, lock contention của hệ thống nguồn.
3. Số Prometheus/agents đang scrape cùng exporter.
4. API quota và giới hạn rate nếu exporter đọc SaaS/cloud provider.
5. Khả năng giới hạn collector và tần suất phù hợp với tốc độ thay đổi nguồn.
6. Khi lỗi hoặc timeout, exporter có **retry storm** hoặc mở quá nhiều connection không?

### 6.2. Đồng bộ theo scrape, có cache khi cần

Hướng dẫn viết exporter của Prometheus ưu tiên các phép thu thập **diễn ra khi Prometheus scrape**, thay vì exporter âm thầm chạy hệ thống lịch riêng rồi trả dữ liệu không có cách kiểm chứng độ mới. Với thao tác đặc biệt đắt, cache có thể hợp lý nếu được mô tả rõ trong HELP/tài liệu và có metric freshness.

Nếu cache:

~~~text
# HELP exampledb_last_successful_collection_timestamp_seconds Unix time of the last successful backend fetch.
# TYPE exampledb_last_successful_collection_timestamp_seconds gauge
exampledb_last_successful_collection_timestamp_seconds 1796500000
~~~

Có thể xây cảnh báo dựa trên:

~~~promql
time() - exampledb_last_successful_collection_timestamp_seconds > 120
~~~

Giá trị 120 giây chỉ là **ngưỡng ví dụ**; phải đặt theo chu kỳ refresh đã cam kết của exporter. Timestamp này chỉ được cập nhật khi **fetch nguồn thành công**; nếu luôn cập nhật timestamp khi `/metrics` được gọi, nó chỉ đo tuổi response của exporter và che giấu stale data.

Khi exporter phải đọc API chậm hơn `scrape_timeout`, không nên kéo dài timeout vô hạn. Xem khả năng tiền tính/cache có cơ chế độ mới, hạ tần suất collector, thay endpoint thống kê hoặc tách job thu thập nặng.

### 6.3. Bật từng collector, đo trước và sau

Node Exporter có nhiều collector, một số bị tắt theo mặc định vì **cardinality cao, chạy lâu hoặc tốn tài nguyên host**. Nếu cần thêm một collector, nên:

1. Ghi baseline `up`, `scrape_duration_seconds`, `scrape_samples_post_metric_relabeling`, `scrape_series_added` và CPU/RAM của exporter.
2. Bật **một** collector trên một host thử nghiệm.
3. Xem `node_scrape_collector_success{collector="..."}` và `node_scrape_collector_duration_seconds{collector="..."}`.
4. Kiểm tra số metric/labels mới, đặc biệt khi host có nhiều thiết bị/filesystem/containers.
5. So sánh ảnh hưởng lên node, network, TSDB và thời gian scrape.
6. Quyết định giữ collector nếu thông tin thu được mang lại khả năng phát hiện sự cố xứng đáng với chi phí.

Các collector bị tắt không nhất thiết xuất `node_scrape_collector_success=0`; thiếu series collector có thể chỉ vì nó không được bật. Không tự suy ra “collector lỗi” từ sự vắng mặt nếu chưa biết collector có nằm trong cấu hình kỳ vọng không.

## 7. Chiến lược tối ưu không làm mất ngữ nghĩa metric

| Biện pháp | Có giảm chi phí nguồn? | Có giảm băng thông scrape? | Có giảm TSDB? | Rủi ro |
|---|---|---|---|---|
| **Tắt collector không cần** | Thường có | Có | Có | Mất tín hiệu chẩn đoán |
| **Sửa exporter/nguồn để giảm metric và labels** | Có thể | Thường có | Thường có | Cần thay instrumentation và kiểm thử |
| **Tăng scrape interval** | Thường có | Có | Có | Giảm độ phân giải, tăng thời gian phát hiện |
| **metric_relabel_configs action drop** | Không | Không | Có | Bỏ nhầm metrics/rules, không giảm payload |
| **write_relabel_configs trước remote write** | Không | Không giảm scrape | Chỉ giảm phía remote nếu dùng đúng | Remote thiếu dữ liệu, local không giảm |
| **Giảm histogram buckets/độ phân giải** | Có thể | Thường có | Thường có | Sai số percentile/SLO cao hơn |
| **Giữ nhãn ít biến động** | Có thể | Có thể | Có, giảm cardinality/churn | Mất chiều phân tích hoặc trùng series nếu bỏ tùy tiện |
| **Recording rules** | Không | Không | Thêm series đã tổng hợp, nhưng có thể giảm chi phí query | Thêm lưu trữ và yêu cầu quản trị rules |
| **Giới hạn sample/body/labels** | Không chắc | Không tránh được mọi chi phí trước khi kiểm tra | Bảo vệ khỏi quá tải | Scrape thất bại hoàn toàn khi vượt ngưỡng |

**Không dùng `labeldrop` để “gộp” dữ liệu.** Nếu các series từng khác nhau chỉ bởi label bị xóa, chúng có thể trở thành cùng một metric identity và bị từ chối do duplicate samples. Để tính tổng, giữ series hợp lệ rồi dùng PromQL `sum by(...)`; để giảm chi phí ingest, sửa nguồn hoặc thiết kế metric/collector sao cho không phát ra series thừa ngay từ đầu.

Khi exporter có hàng chục nghìn series, lựa chọn tối ưu nên dựa trên **giá trị của từng nhóm metric cho câu hỏi vận hành**: metric nào dùng trong SLO/paging, metric nào dùng debug, metric nào có thể chỉ lấy trong sự cố, và metric nào trùng với nguồn khác.

## 8. Lab đánh giá exporter theo luồng end-to-end

Các ví dụ bên dưới dùng **tên dịch vụ giả định** trong một mạng có thể phân giải DNS tương ứng. Cấu hình này là tài liệu thực hành, **không phải cấu hình production đã chạy thử**; trước khi áp dụng cần thay hostname, phiên bản exporter, mật khẩu/certificates và quy tắc mạng.

### 8.1. Cấu hình ba loại job

~~~yaml
global:
  scrape_interval: 30s
  scrape_timeout: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: node
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["node-exporter:9100"]
        labels:
          environment: lab

  - job_name: exampledb-exporter
    scrape_interval: 30s
    scrape_timeout: 15s
    sample_limit: 8000
    body_size_limit: 8MB
    extra_scrape_metrics: true
    static_configs:
      - targets: ["exampledb-exporter:9187"]
        labels:
          environment: lab

  - job_name: blackbox-http
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://example.invalid/healthz
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115
~~~

**Điểm quan trọng:**

- `node-exporter:9100` là ví dụ Node Exporter; kiểm tra collector được bật và hệ điều hành hỗ trợ.
- `exampledb-exporter:9187` chỉ đại diện cho một **custom exporter giả định**; các tên metrics `exampledb_*` trong bài là ví dụ để định nghĩa một hợp đồng đo. Không suy ra PostgreSQL/MySQL exporter thực tế có cùng metrics.
- Blackbox job gửi scrape tới `blackbox-exporter:9115` nhưng truyền URL mục tiêu bằng `__param_target`, rồi gắn URL vào nhãn `instance`. Nhờ vậy `probe_success` phản ánh đối tượng được probe; `up` phản ánh khả năng scrape kết quả probe.
- Địa chỉ `example.invalid` là domain minh họa; phải thay bằng endpoint thử nghiệm có quyền truy cập nếu cần kết quả probe thành công.
- Chỉ bật `sample_limit`, `body_size_limit` và thời gian timeout sau khi có baseline. Nếu ngưỡng quá thấp, hệ thống có thể báo `up=0` dù exporter hoạt động.

Nếu cần kiểm tra thêm một database exporter có TLS/auth, sử dụng `scheme: https`, `authorization` hoặc `basic_auth`, `tls_config` theo cấu hình thực tế; không đưa secret vào target URL hoặc Git. Exporter cũng nên dùng thông tin đăng nhập **read-only, ít quyền nhất** đối với nguồn đo.

### 8.2. Kiểm tra endpoint ngoài Prometheus

Từ cùng mạng với Prometheus:

~~~bash
# Kiểm tra HTTP response và Content-Type bằng GET.
curl -sS -D - -o /dev/null \
  http://node-exporter:9100/metrics

# Lấy toàn bộ exposition và kiểm tra chuẩn/lint.
curl -fsS http://node-exporter:9100/metrics \
  | promtool check metrics --extended
~~~

`promtool check metrics` kiểm tra sự nhất quán của metrics được xuất và có tùy chọn `--extended` cho phân tích cardinality. Nó **không** xác nhận nguồn backend khỏe hoặc giá trị có đúng với nguồn dữ liệu hay không. Nếu HTTP request thất bại, phải kiểm tra **exit code của curl** riêng; pipeline có thể trả kết quả của chương trình cuối và che lỗi ở bước tải dữ liệu.

Kiểm tra cấu hình Prometheus:

~~~bash
promtool check config prometheus.yml
~~~

Đọc kết quả discovery và relabeling cho một job:

~~~bash
promtool check service-discovery prometheus.yml blackbox-http
~~~

`check service-discovery` giúp kiểm tra cách target/labels được tạo, nhưng không thay cho test probe end-to-end hoặc test truy cập mạng từ môi trường deployment.

### 8.3. Đối chiếu nguồn dữ liệu

Với một exporter DB, quy trình kiểm tra một metric như `exampledb_connections_active`:

1. Chọn một instance và thời điểm cụ thể.
2. Query trực tiếp **view/command thống kê chính thức của DB** bằng tài khoản read-only (theo hướng dẫn DBMS đang dùng).
3. Lấy output của exporter trong cùng khoảng thời gian.
4. So sánh **đơn vị**, **scope instance/database**, và thời điểm refresh; xem có cache, sampling hoặc filter nào không.
5. Khi có sai lệch, đọc HELP/TYPE của exporter, cách đổi đơn vị và phiên bản exporter/DB.
6. Kiểm tra các tình huống biên: không connection, DB offline, permission bị thu hồi, query quá chậm, counter reset sau restart.

Nếu metric đo **nguồn khác thời điểm**, không nên kỳ vọng bằng nhau tuyệt đối mọi lúc. Cần định nghĩa sai số chấp nhận được và cách đồng bộ thời điểm trước khi kết luận exporter sai.

## 9. Dashboard PromQL giám sát sức khỏe và chi phí exporter

Để đánh giá exporter thực tế, nên xây dashboard theo **job** và **instance** với ít nhất bốn nhóm:

| Nhóm | PromQL gợi ý | Ý nghĩa |
|---|---|---|
| Scrape thành công | `up{job=~"node|exampledb-exporter|blackbox-http"}` | 0/1 theo target |
| Thời lượng scrape | `scrape_duration_seconds{job=~"node|exampledb-exporter|blackbox-http"}` | Seconds |
| Lượng sample | `scrape_samples_post_metric_relabeling{job=~"node|exampledb-exporter|blackbox-http"}` | Sample per scrape |
| Số series mới | `scrape_series_added{job=~"node|exampledb-exporter|blackbox-http"}` | New series per scrape |
| Node collector | `node_scrape_collector_success{job="node"}` | 0/1 theo collector |
| Blackbox probe | `probe_success{job="blackbox-http"}` | 0/1 theo đích probe |
| Nguồn DB (ví dụ tự thiết kế) | `exampledb_exporter_backend_up{job="exampledb-exporter"}` | 0/1 nguồn DB |
| Tính mới DB (ví dụ tự thiết kế) | `time() - exampledb_last_successful_collection_timestamp_seconds` | Tuổi dữ liệu, giây |

Một số truy vấn minh họa:

~~~promql
# Số target hiện có trong mỗi job.
count by (job) (
  up{job=~"node|exampledb-exporter|blackbox-http"}
)
~~~

~~~promql
# Số target scrape thành công theo job.
sum by (job) (
  up{job=~"node|exampledb-exporter|blackbox-http"}
)
~~~

~~~promql
# Duration lớn nhất của mỗi target trong 30 phút.
max_over_time(
  scrape_duration_seconds{job="exampledb-exporter"}[30m]
)
~~~

~~~promql
# Collector Node Exporter bị lỗi.
node_scrape_collector_success{job="node"} == 0
~~~

~~~promql
# Blackbox probe thất bại nhưng scrape exporter thành công.
(probe_success{job="blackbox-http"} == 0)
and on (job, instance) (up{job="blackbox-http"} == 1)
~~~

~~~promql
# Số mẫu bị loại bởi metric relabeling.
scrape_samples_scraped{job="exampledb-exporter"}
-
scrape_samples_post_metric_relabeling{job="exampledb-exporter"}
~~~

**Không hiểu “không có dữ liệu” là 0**. Nếu metric `probe_success` hoặc `exampledb_exporter_backend_up` không tồn tại, nguyên nhân có thể là cấu hình exporter, collector chưa bật, lỗi scrape hoặc metric đổi tên. Truy vấn so sánh `metric==0` **không bắt** trường hợp series absent; cần kiểm tra `up` và presence riêng.

Khi hiển thị trong Grafana:

- Dùng đơn vị **seconds**, **bytes**, **samples per scrape** đúng với metric.
- Đặt legend theo `job`/`instance`; với Node Exporter collector có thể thêm `collector`.
- Đặt panel về **target count** cạnh tỷ lệ UP để không bị đánh lừa khi một target biến khỏi discovery.
- Dùng bảng hoặc time series cho sample count và series added; tập trung vào **thay đổi sau deployment** và mức tăng kéo dài.
- Cùng dashboard kỹ thuật cần một panel SLO/blackbox hướng người dùng để tránh coi scrape khỏe là service khỏe.

## 10. Ví dụ alerting rules theo từng tầng

Các rules sau là **khung tham khảo**. Chỉ dùng những biểu thức cho metrics thực sự tồn tại trong phiên bản exporter của bạn. Đặc biệt `exampledb_exporter_backend_up` là metric giả định phải được custom exporter định nghĩa trước.

~~~yaml
groups:
  - name: exporter-quality
    interval: 30s
    rules:
      - alert: ExporterScrapeFailed
        expr: up{job=~"node|exampledb-exporter|blackbox-http"} == 0
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Exporter scrape thất bại tại {{ $labels.instance }}"
          description: "Kiểm tra target error, timeout, TLS, HTTP và sample limits."

      - alert: NodeExporterCollectorFailed
        expr: node_scrape_collector_success{job="node"} == 0
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Collector {{ $labels.collector }} của {{ $labels.instance }} lỗi"

      - alert: BlackboxEndpointProbeFailed
        expr: |
          (probe_success{job="blackbox-http"} == 0)
          and on (job, instance)
          (up{job="blackbox-http"} == 1)
        for: 3m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Probe tới {{ $labels.instance }} thất bại"

      - alert: ExampleDBSourceUnavailable
        expr: |
          (exampledb_exporter_backend_up{job="exampledb-exporter"} == 0)
          and on (job, instance)
          (up{job="exampledb-exporter"} == 1)
        for: 3m
        labels:
          severity: warning
          team: database
        annotations:
          summary: "Nguồn DB không thu thập được dù exporter scrape thành công"

      - alert: ExampleDBDataStale
        expr: |
          time()
          - exampledb_last_successful_collection_timestamp_seconds{
              job="exampledb-exporter"
            } > 120
        for: 3m
        labels:
          severity: warning
          team: database
        annotations:
          summary: "Dữ liệu nguồn DB quá 120 giây chưa được refresh"
~~~

**Phạm vi và hạn chế:**

- `for` giảm nhiễu do lỗi ngắn hạn, không thay cho khả năng phát hiện no-data.
- `up=0` không phát hiện khi cả job/target biến khỏi discovery và không còn series. Có thể dùng `absent(up{job="exampledb-exporter"})` để phát hiện **toàn bộ job mất**, hoặc so sánh target count với inventory dự kiến.
- `node_scrape_collector_success=0` phát hiện collector được chạy và báo thất bại; collector không được bật có thể không xuất series nào.
- `probe_success=0` không thay cho `up=0`. Một lần scrape exporter bị lỗi có thể khiến probe_success không có sample mới.
- Quy tắc stale chỉ hợp lệ nếu exporter **thực sự xuất** `exampledb_last_successful_collection_timestamp_seconds` với ngữ nghĩa đã quy định.
- Threshold 120 giây chỉ là ví dụ; một nguồn refresh mỗi 10 phút sẽ cần cách kiểm tra khác.
- Các alert cần được kiểm tra bằng `promtool check rules` và thử nghiệm với dữ liệu phù hợp, không chỉ kiểm tra parser YAML.

Cảnh báo toàn bộ job không có target:

~~~promql
absent(up{job="exampledb-exporter"})
~~~

Nhắc lại: câu truy vấn này **không phát hiện một target mất trong job còn các target khác**. Để giám sát fleet, dùng số target kỳ vọng từ orchestrator hoặc inventory độc lập.

## 11. Kiểm thử độ tin cậy và hiệu năng trước khi chấp nhận exporter

Một bộ kiểm tra tối thiểu có thể tổ chức như sau:

| Thử nghiệm | Tác động mô phỏng | Bằng chứng mong đợi |
|---|---|---|
| **Khởi động bình thường** | Exporter và backend khỏe | `up=1`; metrics/HELP/TYPE hợp lệ; sample count ổn định |
| **Dừng exporter** | Prometheus không truy cập endpoint | `up=0` cho target còn trong discovery; log lỗi rõ |
| **Dừng DB/nguồn** | Exporter còn chạy nhưng không đọc được backend | Theo hợp đồng: `*_up=0`/scrape error/5xx; không phát zero giả |
| **Lỗi một collector** | Permission/endpoint của một collector thất bại | Collector success/error phản ánh lỗi; các dữ liệu còn hợp lệ được giữ nếu thiết kế cho phép |
| **Nguồn chậm** | Query/API bị delay | Duration tăng, không làm backend quá tải; timeout/cancellation đúng |
| **Cache không refresh** | Chặn job đọc nguồn trong vài chu kỳ | Tuổi `last_successful_collection` tăng; dashboard không hiểu sample cũ là fresh |
| **Nhãn động bất thường** | Tăng số ID/đối tượng | Series count/churn tăng có thể quan sát, có giới hạn hoặc điều chỉnh |
| **Vượt sample_limit** | Xuất nhiều sample hơn limit | Lần scrape bị từ chối; `up=0` và error có thể điều tra |
| **Thay phiên bản exporter** | Thêm/bỏ collector hoặc đổi metric name | Dashboard/rules được cập nhật sau khi so sánh metric contract |
| **Chạy song song Prometheus** | Tăng số scraper trong phạm vi kiểm soát | Chi phí DB/API, CPU, network không vượt ngân sách |

Khi thiết kế thử nghiệm lỗi, sử dụng **staging, replica cô lập hoặc mô phỏng** nếu thao tác có thể ảnh hưởng production. Không cố tình làm DB production ngừng hoạt động để kiểm tra exporter nếu chưa có quy trình kiểm thử riêng và được cho phép.

### 11.1. Cách ghi bảng kết quả đánh giá

Nên lưu một bản nghiệm thu ngắn theo từng exporter, ví dụ:

| Tiêu chí | Bằng chứng | Kết quả |
|---|---|---|
| Endpoint hợp lệ | Output `promtool check metrics` | PASS/FAIL |
| Ngữ nghĩa metric | So sánh với thống kê nguồn và HELP/TYPE | PASS/FAIL |
| Failure behavior | Test DB inaccessible/timeout | PASS/FAIL |
| Cache/freshness | Tuổi dữ liệu và thời gian refresh | PASS/FAIL |
| Chi phí nguồn | Query count, CPU/IO, API quota | PASS/FAIL |
| Chi phí Prometheus | Duration, sample count, series count, TSDB baseline | PASS/FAIL |
| Bảo mật | TLS, token, RBAC/read-only, network policy | PASS/FAIL |
| Dashboard/alert | SLO, no-data, collector errors, routing | PASS/FAIL |

Đừng đưa số liệu hoặc trạng thái PASS vào tài liệu khi chưa đo trong môi trường cần triển khai. Mục đích bảng là tạo **hợp đồng nghiệm thu có bằng chứng**.

## 12. Ba tình huống ra quyết định

### Tình huống A — Prometheus UP nhưng DB không truy cập được

- `up=1`.
- `exampledb_exporter_backend_up=0` (metric custom đã định nghĩa).
- `exampledb_connections_active` không còn sample mới.

**Đánh giá:** Đường scrape tốt nhưng nguồn thống kê DB lỗi. Không báo “DB có 0 connection”. Cần xem credentials, DB network, collector logs và quyền query nguồn. Alert nên giám sát cả lớp scrape và backend.

### Tình huống B — Node Exporter có collector chậm

- `up=1`.
- `node_scrape_collector_duration_seconds{collector="filesystem"}` tăng.
- `scrape_duration_seconds` cũng tăng gần timeout.
- Sau bật collector mở rộng, số sample và series tăng mạnh.

**Đánh giá:** Xác định collector gây chi phí bằng metrics collector, đo CPU/IO và số series, sau đó cân nhắc disable/tinh chỉnh. Không vội chỉ tăng timeout; nếu collector quét nhiều mount/thiết bị thì sửa cấu hình collector mới giải quyết nguyên nhân.

### Tình huống C — Blackbox target hỏng, exporter vẫn khỏe

- `up{job="blackbox-http"}=1`.
- `probe_success{job="blackbox-http"}=0`.

**Đánh giá:** Exporter có thể đã thực hiện probe thành công về mặt kỹ thuật và trả kết quả rằng dịch vụ đích không đạt điều kiện. Alert chính cho outage là `probe_success==0`, còn `up==0` báo lỗi thu thập/prober. Nếu probe tới nhiều URL, nhớ gắn `instance` về đích đã probe, không phải host exporter.

## 13. Checklist chọn và vận hành exporter

- [ ] Biết lý do cần exporter thay vì direct instrumentation.
- [ ] Mỗi exporter có phạm vi nguồn đo rõ ràng; nhiều target không bị ẩn sau cùng một `instance` gây nhầm counter.
- [ ] Phân biệt `up` của scrape, sức khỏe tiến trình exporter, collector success và backend/probe success.
- [ ] Có kiểm thử khi exporter lỗi, nguồn lỗi, collector lỗi, timeout và dữ liệu cache quá hạn.
- [ ] HELP/TYPE, đơn vị, metric kind, phạm vi, reset semantics và tập labels được tài liệu hóa.
- [ ] Không biến “không lấy được dữ liệu” thành giá trị 0 khỏe mạnh.
- [ ] Metrics cache có chỉ báo tuổi dữ liệu; timestamp chỉ cập nhật khi nguồn fetch thành công.
- [ ] Không có dynamic labels như request ID, user ID, transaction ID, full SQL hay token.
- [ ] Không có series `total` trùng các lát cắt khiến `sum()` đếm đôi.
- [ ] Đã đo scrape duration, sample count, series churn, cost của DB/API và hiệu quả collector.
- [ ] `scrape_interval`/`scrape_timeout` được chọn từ yêu cầu detection và thời gian thu thập thực.
- [ ] Các giới hạn `sample_limit`, body size, labels được dùng thận trọng để tránh scrape fail hàng loạt.
- [ ] Biết sự khác biệt giữa tối ưu tại nguồn, metric relabeling và write relabeling.
- [ ] Đã thử `promtool check metrics --extended` và `promtool check config` theo version đích.
- [ ] Dashboard/alerts theo dõi both scrape health **và** chất lượng dữ liệu nguồn.
- [ ] Credentials có quyền tối thiểu, endpoint metrics không công khai trái phép, TLS/auth và secret quản lý đúng.
- [ ] Có baseline trước/sau bật collector và nâng version exporter để so sánh chi phí/metric contract.

**Kết luận:** Một exporter đáng tin không phải exporter có nhiều metrics nhất. Nó là exporter cung cấp **ít nhất những metrics cần thiết nhưng đủ đúng, đủ mới, có ngữ nghĩa rõ, biểu thị lỗi trung thực**, và làm được điều đó trong ngân sách CPU, IO, API calls, băng thông, series, TSDB và query đã chấp nhận. Đánh giá các lớp **Prometheus scrape → exporter/collector → nguồn → dữ liệu và freshness → truy vấn/alert** trước khi dựa vào metric để ra quyết định vận hành.

## Tài liệu tham khảo

1. [Prometheus — Writing exporters](https://prometheus.io/docs/instrumenting/writing_exporters/)
2. [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
3. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
4. [Prometheus — Jobs and instances: up, duration và số sample scrape](https://prometheus.io/docs/concepts/jobs_instances/)
5. [Prometheus — Configuration reference: scrape limits, timeout và relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
6. [Prometheus — Promtool: check metrics, check config và cardinality](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
7. [Node Exporter — Collectors, success và duration](https://github.com/prometheus/node_exporter)
8. [Blackbox Exporter — Probe metrics và multi-target pattern](https://github.com/prometheus/blackbox_exporter)
9. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
