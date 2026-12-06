# Phân biệt số chuỗi đang hoạt động với tốc độ tạo và mất chuỗi

Một hệ thống Prometheus có thể ghi nhận **100.000 time series trong TSDB head** suốt nhiều giờ, trong khi mỗi phút vẫn tạo hàng nghìn series mới và loại bỏ hàng nghìn series cũ. Nếu chỉ nhìn tổng số series, người vận hành dễ kết luận hệ thống ổn định. Trên thực tế, việc liên tục xuất hiện rồi biến mất các tổ hợp nhãn có thể khiến WAL, head block, chỉ mục, CPU, bộ nhớ và đường `remote_write` chịu tải đáng kể.

Trong chương **Thiết kế metric** của module `OBSERVABILITY_METRICS_PROMETHEUS`, bài này tập trung phân biệt **số lượng chuỗi đang tồn tại trong vùng head (cardinality tại một thời điểm)** với **tốc độ tạo và loại bỏ chuỗi (series churn)**. Đây là nền tảng để thiết kế nhãn, lý giải tác động từ scrape, discovery/relabeling, truy vấn PromQL, recording/alerting rules và kiểm soát hiệu năng TSDB khi tích hợp Grafana hoặc backend từ xa.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt số series hiện có, số series tạo mới trong một khoảng và số series đã bị loại khỏi TSDB head.
2. Đọc đúng `prometheus_tsdb_head_series`, `prometheus_tsdb_head_series_created_total`, `prometheus_tsdb_head_series_removed_total` và `scrape_series_added`.
3. Dùng PromQL xem xu hướng cardinality, tốc độ tạo/loại bỏ series và tìm scrape target gây churn.
4. Hiểu vì sao head series không đồng nghĩa với “series hiện đang phát mẫu”, vì sao removal có độ trễ và vì sao các chỉ số churn không phải đồng hồ đếm target mất kết nối.
5. Tìm nguyên nhân series churn từ nhãn động, nhãn Kubernetes, raw URL, request ID và vòng đời target; chọn cách instrument và relabel an toàn.
6. Thiết kế dashboard và cảnh báo tránh nhầm lẫn giữa **tăng cardinality** với **churn cao nhưng head series gần như không tăng**.

## 2. Danh tính series và hai phép đo khác nhau

Một time series được nhận dạng bằng **tên metric** (nhãn nội bộ `__name__`) cộng với toàn bộ các cặp **label name/value**. Timestamp và giá trị sample thay đổi mà không làm thay đổi danh tính series.

```text
http_requests_total{job="checkout",instance="api-1",method="GET",route="/pay"}
http_requests_total{job="checkout",instance="api-1",method="POST",route="/pay"}
http_requests_total{job="checkout",instance="api-2",method="GET",route="/pay"}
```

Đây là **ba series khác nhau**. Một request mới làm tăng giá trị Counter của series thứ nhất nhưng **không tạo series mới** nếu tất cả label vẫn giữ nguyên.

Ngược lại:

```text
http_requests_total{job="checkout",instance="api-1",request_id="req-10001"} 1
http_requests_total{job="checkout",instance="api-1",request_id="req-10002"} 1
http_requests_total{job="checkout",instance="api-1",request_id="req-10003"} 1
```

Mỗi `request_id` mới làm xuất hiện một danh tính series. Nếu request ID được tái tạo liên tục, series cũ ngừng nhận samples còn series mới liên tiếp xuất hiện.

### Hai câu hỏi vận hành phải được hỏi riêng

| Câu hỏi | Cần quan sát | Không nên suy ra |
|---|---|---|
| **Hiện TSDB head giữ bao nhiêu series?** | Gauge `prometheus_tsdb_head_series` | Không có nghĩa mọi series đều còn hiện diện trong lần scrape gần nhất |
| **Trong một khoảng thời gian, tạo thêm bao nhiêu series?** | Counter `prometheus_tsdb_head_series_created_total` với `rate()`/`increase()` | Không suy được từ snapshot head series |
| **Trong một khoảng thời gian, loại bỏ bao nhiêu series khỏi head?** | Counter `prometheus_tsdb_head_series_removed_total` với `rate()`/`increase()` | Không chính là số target mất hoặc số series trở nên stale đúng thời điểm đó |
| **Target nào đang đưa vào nhiều series mới?** | `scrape_series_added` theo `job` và `instance` | Không phải phép đo chính xác số series bị xóa khỏi TSDB |

**Cardinality** trong ngữ cảnh này thường chỉ **số lượng series hoặc số tổ hợp nhãn duy nhất** tại một phạm vi/thời điểm. **Churn** mô tả **mức biến động danh tính series qua thời gian**, thường đo bằng lượt tạo mới trên giây/phút và xem thêm lượt loại bỏ.

## 3. TSDB Head chứa những gì? Vì sao gọi “đang hoạt động” dễ gây nhầm?

Prometheus Server giữ dữ liệu mới nhất trong **TSDB head**, bảo vệ bằng Write-Ahead Log (WAL), sau đó tạo các TSDB blocks và thực hiện compact. Series không còn được xuất từ target không nhất thiết biến mất khỏi head ngay ở scrape tiếp theo. Cơ chế staleness, thời điểm tạo block, dọn head và lịch lưu trữ ảnh hưởng đến lúc series bị loại.

```mermaid
flowchart LR
    E["Exporter /metrics"] -->|"scrape"| I["Ingest samples + labels"]
    I --> H["TSDB head<br/>series đang được giữ"]
    I --> W["WAL"]
    H --> B["Blocks / compaction"]
    H --> C["Series mới vào head<br/>created_total"]
    H --> R["Series loại khỏi head<br/>removed_total"]
```

Sơ đồ mô tả quan hệ khái niệm; counter `created_total` và `removed_total` **ghi nhận sự kiện trong TSDB head**, không phải một bước chuyển mẫu riêng.

Có ba lớp khái niệm khác nhau:

1. **Series xuất trong scrape hiện tại:** các tổ hợp metric/labels mà exporter trả về tại một lượt scrape. Nếu target chết hoặc metric bị xóa, chúng không còn có mặt trong response.
2. **Series có thể trả về qua truy vấn tức thời:** phụ thuộc sample mới nhất, staleness marker và lookback delta của PromQL. Một series đã stale có thể không xuất hiện trong truy vấn instant.
3. **Series còn được TSDB head giữ:** bộ đếm `prometheus_tsdb_head_series` phản ánh series trong vùng head, kể cả trường hợp series chưa được loại bỏ khỏi cấu trúc lưu trữ dù không còn sample hiện hành cho instant query.

Ba số liệu này **không nhất thiết trùng nhau**. Khi cần biết nguồn metrics còn trả kết quả trên Grafana, đừng dùng head series làm đại diện chính xác. Khi cần sizing RAM/TSDB, `prometheus_tsdb_head_series` hữu ích hơn việc chỉ đếm các series còn hiển thị ở một instant vector.

> **Phạm vi:** Các chỉ số `prometheus_tsdb_head_...` áp dụng cho **Prometheus Server có TSDB cục bộ**. Prometheus Agent mode chủ yếu dùng Agent WAL để chuyển tiếp dữ liệu, không phục vụ TSDB query cục bộ như Server; các tên metric và khả năng quan sát cần được kiểm chứng trên đúng chế độ/phiên bản.

## 4. Ví dụ số head series ổn định nhưng churn vẫn cao

Giả sử hệ thống giữ khoảng 100.000 series. Mỗi phút xuất hiện 1.200 chuỗi mới do một ứng dụng gắn ID động vào nhãn; chuỗi cũ bị loại khỏi head theo các đợt dọn dẹp.

| Thời điểm (minh họa) | Head series | Tạo trong khoảng | Loại trong khoảng |
|---|---:|---:|---:|
| 10:00 | 100.000 | — | — |
| 10:05 | 100.100 | 6.000 | 5.900 |
| 10:10 | 100.050 | 6.100 | 6.150 |
| 10:15 | 100.000 | 5.950 | 6.000 |

Trong 15 phút, số series vẫn quanh **100.000**, nhưng đã có **18.050 lượt tạo mới** và **18.050 lượt loại khỏi head** theo bảng minh họa. Tốc độ tạo trung bình:

\[
\frac{18\,050}{15 \times 60} \approx 20{,}06\ \text{series/giây}
\]

Đây là ví dụ lý tưởng hóa; thời điểm loại bỏ ngoài thực tế thường **trễ so với lúc exporter ngừng xuất metric**, và không phải mỗi lượt loại bỏ là do một request hay target vừa biến mất.

Trái lại, một đợt mở rộng hệ thống từ 100.000 lên 200.000 series có thể khiến `head_series` tăng mạnh một lần nhưng sau đó **created rate** trở về gần 0. Hai tình huống yêu cầu hành động khác nhau:

- **Cardinality cao, churn thấp:** nhiều series được giữ liên tục, gây áp lực nền lên RAM/index/query.
- **Cardinality ổn định, churn cao:** các danh tính bị thay liên tục, gây áp lực vòng đời series, WAL, index và remote write dù số series hiện tại không tăng rõ.
- **Cardinality cao, churn cao:** vừa cần nhiều tài nguyên nền vừa liên tục tạo/quét dọn series; thường đáng ưu tiên điều tra.

### Ước tính số series mới qua thời gian

Nếu chỉ một metric sinh **500 giá trị `request_id` mới mỗi phút**, một ngày có thể xuất hiện:

\[
500 \times 60 \times 24 = 720\,000
\]

**720.000 danh tính series mới/ngày** cho metric đó, ngay cả khi trong từng phút chỉ có vài trăm request còn hoạt động. Đây không phải số series chắc chắn còn tồn tại cùng lúc trong TSDB head; nó cho thấy mức **biến động danh tính**. Nếu metric là classic Histogram với nhiều bucket, số series còn nhân lên theo các bucket, `_sum` và `_count`.

## 5. Ba self-metrics trọng tâm của Prometheus TSDB

Khi Prometheus tự scrape endpoint `/metrics` của mình, thường có ba metrics:

| Metric | Kiểu | Diễn giải |
|---|---|---|
| `prometheus_tsdb_head_series` | Gauge | Số series **đang tồn tại trong head block** của TSDB tại thời điểm đo. |
| `prometheus_tsdb_head_series_created_total` | Counter | Tổng số lượt series được **tạo trong head**, tính từ khi bộ đếm bắt đầu/reset. |
| `prometheus_tsdb_head_series_removed_total` | Counter | Tổng số lượt series **bị loại khỏi head**, tính từ khi bộ đếm bắt đầu/reset. |

Các bộ đếm `*_total` có thể reset khi Prometheus restart. Hãy sử dụng `rate()` hoặc `increase()` với **từng chuỗi counter trước khi tổng hợp**.

### 5.1. Số head series tại thời điểm hiện tại

```promql
prometheus_tsdb_head_series{job="prometheus"}
```

Truy vấn trả giá trị cho từng Prometheus Server đang được scrape, thường phân biệt bởi `instance`. Nếu có hai bản Prometheus HA cùng thu thập các target, **không tự động cộng** hai số để tuyên bố có chừng đó series duy nhất trên toàn nền tảng: hai máy có thể giữ bản sao của cùng nguồn.

Xem mức cao nhất trong một khoảng:

```promql
max_over_time(prometheus_tsdb_head_series{job="prometheus"}[6h])
```

Đây là cực đại **trên các mẫu đã scrape**, không bảo đảm bắt được đỉnh xảy ra giữa các lần scrape.

### 5.2. Tốc độ tạo series mới

```promql
rate(prometheus_tsdb_head_series_created_total{job="prometheus"}[5m])
```

Đơn vị: **lượt tạo series/giây** trên từng Prometheus Server. Muốn ước tính số lượt được tạo trong một giờ:

```promql
increase(prometheus_tsdb_head_series_created_total{job="prometheus"}[1h])
```

`rate()` và `increase()` có xử lý Counter reset thông thường và ngoại suy theo thời gian, nên `increase()` có thể trả **giá trị thập phân**; không coi nó là phép đếm tuyệt đối chính xác từng series.

### 5.3. Tốc độ loại series khỏi head

```promql
rate(prometheus_tsdb_head_series_removed_total{job="prometheus"}[5m])
```

```promql
increase(prometheus_tsdb_head_series_removed_total{job="prometheus"}[1h])
```

Lượt loại có thể xảy ra **theo đợt** trong quá trình dọn head/compaction, nên biểu đồ có thể nhảy vọt. Không suy ra rằng hệ thống đã xóa đúng số lượng series đó khỏi tất cả TSDB blocks hoặc remote storage. Dữ liệu lịch sử vẫn được giữ cho đến khi chính sách retention và compaction của từng nơi xử lý.

### 5.4. Có thể lấy created trừ removed để tính active series không?

Ở mức lý tưởng, thay đổi số phần tử tồn tại có dạng:

\[
\Delta\text{HeadSeries} \approx \text{Created} - \text{Removed}
\]

Nhưng trong thực tế **không dùng phép trừ đó thay thế** `prometheus_tsdb_head_series` để tính “active”. Lý do gồm:

- Hai counter có thể reset khi process restart; mẫu scrape và cửa sổ `rate()` có ngoại suy.
- Lượt loại series có thể bị trì hoãn và tạo spike theo lịch GC/head truncation.
- Giá trị Gauge đang đo snapshot của head, không phải tổng tích phân liên tục của hai rate query qua các cửa sổ bất kỳ.
- Các thay đổi ingestion, backfill, restart hoặc dữ liệu bị stale có thể khiến cách nhìn theo thời gian khác nhau.

Xem **cả ba biểu đồ**: Gauge head series, creation rate và removal rate. Mỗi biểu đồ trả lời một câu hỏi riêng.

## 6. Chỉ số theo scrape target: `scrape_series_added`

Ba metrics ở mục 5 là thông tin của **TSDB head trên toàn Prometheus Server**. Để khoanh vùng target nào liên tục tạo danh tính mới, dùng:

```promql
scrape_series_added{job="checkout"}
```

Prometheus tự tạo `scrape_series_added{job="...",instance="..."}`: **số series mới xấp xỉ trong lượt scrape vừa qua của target**. Đây là Gauge theo lượt scrape, **không phải Counter** tăng tích lũy. Khi muốn cộng tổng xấp xỉ số series mới trong các scrape của một khoảng, dùng:

```promql
# Top 10 target đưa nhiều series mới nhất trong một giờ.
topk(
  10,
  sum by (job, instance) (
    sum_over_time(scrape_series_added[1h])
  )
)
```

Nếu muốn xem theo job, gộp theo `job`:

```promql
topk(
  10,
  sum by (job) (
    sum_over_time(scrape_series_added[1h])
  )
)
```

**Lưu ý giới hạn:** `scrape_series_added` là **ước lượng dựa trên cache scrape target**, có thể cao hơn/thấp hơn lượt tạo trong TSDB thực tế. Khi target mới được discover, Prometheus restart hoặc cấu hình scrape thay đổi, cache khởi tạo lại có thể khiến lượng series “mới” tăng mạnh. Một lượt scrape bị lỗi cũng có thể tác động tới số đo. Vì vậy nó dùng để **xếp hạng nghi vấn và điều tra**, không phải số đếm tuyệt đối cần đối chiếu bằng phép cộng với counter head.

Truy vấn `sum_over_time(scrape_series_added[1h])` **cộng các giá trị trên từng lần scrape** trong một giờ; đây không phải `rate()` của một Counter. Khi so sánh các job có chu kỳ scrape khác nhau, cần xét **số lần scrape**, mức traffic và đặc tính target, nếu không sẽ thấy khác biệt do interval chứ không chỉ do nhãn.

### Đối chiếu số samples và series mới

```promql
scrape_samples_scraped{job="checkout"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout"}
```

```promql
scrape_series_added{job="checkout"}
```

Ví dụ một target luôn trả khoảng **3.000 samples/scrape**, nhưng `scrape_series_added` gần **1.000** ở phần lớn lượt scrape. Nếu scrape interval là 15 giây, đây là dấu hiệu nghi vấn về **churn rất cao**. Ngược lại target mới xuất hiện với 3.000 series ở **lượt scrape đầu tiên** là bình thường; cần quan sát qua nhiều chu kỳ để biết có vấn đề kéo dài không.

Không nhầm **samples** với **series**: một series có thể nhận hàng nghìn samples theo thời gian, còn các series mới có thể chỉ có một mẫu rồi mất.

## 7. Tại sao tăng số series và tăng churn khác nhau về hiệu năng?

| Hiện tượng | Cardinality cao và ổn định | Churn cao |
|---|---|---|
| TSDB head | Nhiều series tồn tại đồng thời, tăng sử dụng bộ nhớ | Series mới liên tục được tạo và series cũ dần bị GC; bộ nhớ/index biến động |
| WAL | Dòng samples của các series đang hoạt động | Thêm nhiều danh tính/metadata series và có thể tăng tải ghi/chuyển đổi |
| Index/chunks | Nhiều chuỗi để lập chỉ mục và quét khi query | Nhiều danh tính thay đổi qua blocks, tạo gánh nặng indexing, compact và retention |
| PromQL | Selector rộng có thể trả về rất nhiều series | Cửa sổ dài có thể phải xử lý nhiều series **khác nhau qua thời gian** dù từng thời điểm ít series |
| Remote write | Chi phí gửi theo số series và tốc độ samples | Nhiều metadata/series mới, áp lực queue, backend ingestion và quota churn |
| Phân tích sự cố | Tìm metric hoặc label có quá nhiều tổ hợp | Tìm label/target có vòng đời ngắn, tăng bộ đếm created/scrape series added |

Trong một cluster Kubernetes, các nhãn như `pod` hoặc `instance` tự nhiên thay đổi khi workload được reschedule. Churn do autoscaling **không tự động là lỗi**. Phải cân nhắc tỷ lệ thay đổi phù hợp với quá trình rollout, SLO và ngân sách tài nguyên. Điều đáng nghi là giá trị nhãn **đổi theo từng request, session, transaction** hoặc tạo metric name động liên tục.

### Cardinality vẫn có thể cao dù rate tạo mới bằng 0

Một metric có **30 route × 10 method × 6 status × 50 instance** có thể tạo tối đa:

\[
30 \times 10 \times 6 \times 50 = 90\,000\ \text{series}
\]

Nếu các nhãn ổn định, sau giai đoạn khởi tạo, **tốc độ tạo mới có thể thấp**, nhưng Prometheus vẫn phải giữ và truy vấn nhiều series. Khi thêm một nhãn mới `customer_id` có 50.000 giá trị, vấn đề vừa có thể tăng cardinality vừa làm churn liên tục.

### Churn vẫn có thể cao dù số head series ít biến động

Một exporter chỉ xuất `in_progress_requests{request_id="..."}` cho những request đang chạy có thể có rất ít request đồng thời. Nhưng mỗi request lại sinh một danh tính mới rồi ngừng xuất. Thay bằng:

- **Gauge** `in_progress_requests` với nhãn ổn định như `service` và `route` để đo số request đang xử lý.
- **Counter** `requests_total` để đếm request đã nhận/hoàn thành.
- **Histogram** `request_duration_seconds` để quan sát phân phối thời gian xử lý.

Khi cần gắn request ID để điều tra từng request, dùng **log/tracing** thay vì nhúng vào label Prometheus.

## 8. Tìm thủ phạm: metric name, nhãn và target

### 8.1. Bắt đầu từ dashboard của chính Prometheus

Một dashboard nên có ít nhất các panel:

1. `prometheus_tsdb_head_series`: số series trong head theo Prometheus instance.
2. `rate(prometheus_tsdb_head_series_created_total[5m])`: lượt tạo series/giây.
3. `rate(prometheus_tsdb_head_series_removed_total[5m])`: lượt loại series/giây.
4. `topk(10, sum by (job, instance) (sum_over_time(scrape_series_added[1h])))`: target nhiều series mới trong giờ.
5. `scrape_samples_post_metric_relabeling` và `up`: kích thước scrape và tính sẵn sàng.
6. `process_resident_memory_bytes`, hoạt động WAL/chunk và `remote_write` queue nếu có: tác động tài nguyên.

Đặt các panel cạnh nhau trong Grafana để đối chiếu **thời điểm rollout, HPA scale, target discovery biến động, thêm metric mới và spike CPU**. Khi dashboard dùng backend từ xa và có nhiều Prometheus HA replica, giữ labels phân biệt **collector/replica**; tránh cộng trùng dữ liệu.

### 8.2. Xem thống kê TSDB từ API

Prometheus Server có endpoint thống kê:

```bash
# Địa chỉ giả định chỉ dành cho Prometheus Server có TSDB query.
curl --fail --silent --show-error \
  'http://localhost:9090/api/v1/status/tsdb?limit=20'
```

Các mục thường thấy trong response:

| Trường | Nội dung cần quan sát |
|---|---|
| `headStats.numSeries` | Số series trong head block tại thời điểm gọi |
| `seriesCountByMetricName` | Những metric name có nhiều series |
| `labelValueCountByLabelName` | Nhãn có nhiều **giá trị phân biệt** |
| `memoryInBytesByLabelName` | Dung lượng ký tự của giá trị nhãn theo thống kê API |
| `seriesCountByLabelValuePair` | Các cặp label name/value xuất hiện trên nhiều series |

`memoryInBytesByLabelName` **không tương đương tổng RAM sử dụng bởi nhãn**. Đây là thống kê giúp xác định vùng điều tra. API cung cấp ảnh chụp cardinality chứ **không tự đo tốc độ tạo và mất**; cần kết hợp các counters và `scrape_series_added`. Endpoint này là **API đọc trạng thái**; không cần bật các Admin API xóa dữ liệu.

Ví dụ nếu `labelValueCountByLabelName` cho thấy `request_id` có hàng trăm nghìn giá trị, cần kiểm tra ngay instrumentation. Nếu `pod` có nhiều giá trị sau rollout, cần đối chiếu với lượng pod thực tế và số instance thay thế, tránh kết luận bằng một snapshot.

### 8.3. Phân tích TSDB bằng promtool

Nếu có quyền vận hành phù hợp và có **bản sao/snapshot hợp lệ** của dữ liệu TSDB:

```bash
# Ví dụ phân tích các blocks trong bản sao TSDB của Prometheus.
promtool tsdb analyze /path/to/tsdb-snapshot
```

`promtool tsdb analyze` hỗ trợ phân tích cardinality, label pairs và churn trong phạm vi block mà công cụ đọc. Nó **không** thay thế counters realtime ở head; do đó dùng cho điều tra sâu lịch sử hoặc kiểm chứng nhãn gây nhiều series. Đọc trợ giúp của đúng phiên bản `promtool tsdb analyze --help` để biết flags, phạm vi block và đầu ra. Không thử nghiệm trên dữ liệu production theo cách có nguy cơ sửa/xóa hoặc gây áp lực tài nguyên ngoài kế hoạch.

### 8.4. Có nên dùng PromQL đếm theo tên metric?

Với một tập metric đã được khoanh vùng, có thể đếm số series **đang có dữ liệu truy vấn ở thời điểm hiện tại**:

```promql
count by (__name__) (
  {__name__=~"checkout_.*",job="checkout"}
)
```

Đây là đếm **instant-vector series được truy vấn**, không bằng tổng series head TSDB và không đo churn. Tránh selector rộng trên toàn bộ kho dữ liệu trong dashboard có refresh dày: chính truy vấn điều tra có thể rất tốn bộ nhớ/CPU. Muốn xem top metric name của head block, API `/api/v1/status/tsdb` thường thích hợp hơn.

## 9. Nguyên nhân phổ biến và cách thiết kế lại labels

| Nguồn biến động | Ví dụ có vấn đề | Thay đổi nên xem xét |
|---|---|---|
| ID theo request | `request_id="0bd3..."` | Bỏ khỏi metric labels; dùng trace ID trong logs/traces |
| Raw URL có ID | `path="/orders/927381"` | Dùng route template `route="/orders/{id}"` |
| User, session hoặc token | `user_id="12345"` | Theo dõi theo nhóm hữu hạn như `tier="business"`; bảo vệ dữ liệu nhạy cảm |
| Timestamp hoặc số lần chạy | `run_id="20261206T..."` | Dùng Gauge timestamp lần chạy cuối, không dùng timestamp làm label |
| Metric name động | `checkout_request_927381_total` | Dùng một tên metric ổn định, gộp theo nhãn hữu hạn |
| Nhãn pod/instance ngắn hạn | Pod UID, container ID, instance IP đổi khi rollout | Chỉ giữ nhãn cần chẩn đoán; xét thêm aggregation theo `deployment`/`service` |
| Histogram quá nhiều chiều | 30 buckets × hàng nghìn route × nhiều replicas | Chọn buckets quanh SLO và giảm các nhãn biến động |
| Service discovery cấu hình sai | Mỗi lần scrape sinh target label thay đổi | Kiểm tra `relabel_configs`, `job`, `instance` và vòng đời target |

**Chú ý:** Không nên xóa toàn bộ nhãn `pod` hoặc `instance` chỉ vì chúng thay đổi; với monitoring hạ tầng, chúng thường cần thiết để xác định nơi lỗi. Quyết định dựa trên nhu cầu truy vấn/alert và khả năng tương quan với logs/traces.

### Ba vị trí có thể kiểm soát số series

1. **Instrumentation tại nguồn:** ưu tiên sửa tên metric, nhãn route, kiểu metric và số chiều ở đây. Đây là chỗ ngăn churn từ đầu, trước cả khi exporter xuất `/metrics`.
2. **Target relabeling (`relabel_configs`):** chọn hoặc sửa target và nhãn target **trước scrape**; hữu ích để bỏ target không cần theo dõi hoặc chuẩn hóa nhãn khám phá.
3. **Metric relabeling (`metric_relabel_configs`):** lọc hoặc thay đổi samples **trước ingestion**; có thể loại nhãn request ID nếu phù hợp, nhưng phải đánh giá nguy cơ nhiều series bị gộp về cùng labelset tạo duplicate samples.

Ví dụ giới hạn nhãn biến động từ một metric có nhãn `request_id` bằng **drop toàn bộ metric không mong muốn**, khi chưa thể sửa exporter:

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "checkout_request_debug_info"
        action: drop
```

Ví dụ này chỉ áp dụng nếu `checkout_request_debug_info` là metric dùng để debug và **không phải dữ liệu cần cho SLO/alert**. Nó loại series khỏi local TSDB nhưng endpoint exporter vẫn sinh dữ liệu và truyền qua HTTP; sửa instrumentation tại nguồn vẫn là giải pháp tốt hơn.

**Không xóa riêng nhãn `request_id` một cách máy móc** nếu các samples khác nhau của cùng metric sau khi xóa nhãn sẽ có cùng tên và labelset. Trong cùng một scrape, chúng có thể tạo **duplicate series/samples** và khiến scrape thất bại. Để chuyển từ “mỗi request một series” sang một Gauge/Counter/Histogram tổng hợp đúng nghĩa, phải sửa cách tạo giá trị tại ứng dụng.

`write_relabel_configs` trong `remote_write` chỉ lọc dữ liệu **được gửi ra backend từ xa**; nó không tự giảm cardinality của local TSDB ở Prometheus Server. Các giới hạn như `sample_limit` giới hạn samples mỗi lần scrape nhưng **không trực tiếp giới hạn tổng số danh tính series được tạo qua nhiều lần scrape**.

## 10. Chẩn đoán từ triệu chứng: ba tình huống đối lập

### Tình huống A — Head series tăng, created rate chỉ spike khi rollout

Một dịch vụ mới chạy thêm 50 replica, mỗi replica xuất 2.000 series. Tại thời điểm rollout, created rate tăng mạnh và head series tăng khoảng 100.000. Sau rollout, created rate giảm về gần 0.

**Kết luận sơ bộ:** cardinality tăng do mở rộng số replica; có thể là chủ đích. Kiểm tra khả năng đáp ứng của RAM, query, head chunks và remote backend, cân nhắc giảm nhãn/bucket hoặc cân đối scrape interval. Chỉ số churn thấp sau rollout không có nghĩa số series mới là “miễn phí”.

### Tình huống B — Head series ổn định nhưng created rate luôn cao

Một ứng dụng thêm `session_id` vào Counter. Đầu ngày tạo 1.000 series/s, cuối ngày phần lớn series cũ đã stale và bị GC theo lịch. Head series có thể dao động quanh một mức tương đối ổn định.

**Kết luận sơ bộ:** nghi churn từ label động. Tìm target có `scrape_series_added` cao **qua nhiều lượt**, tra thống kê `labelValueCountByLabelName` rồi kiểm tra exporter và code instrument. Loại bỏ nhãn không cần và đo lại cả creation rate lẫn head series.

### Tình huống C — Removed rate tăng đột ngột, nhưng scrape vẫn ổn

Sau một thời gian không tạo nhiều series mới, `prometheus_tsdb_head_series_removed_total` tăng vọt đúng lúc head block dọn dữ liệu cũ.

**Kết luận sơ bộ:** có thể là **đợt GC/truncation** bình thường của TSDB; xem cùng head series, created rate, tuổi dữ liệu, log compaction và tình trạng scrape trước khi gán cho outage. Việc một target biến mất không đồng nghĩa sẽ có một lượt removed tức thì ngay thời điểm mất target.

## 11. Thiết kế cảnh báo tránh hiểu nhầm churn

Ngưỡng cần thiết lập bằng baseline từ chính hệ thống. Các biểu thức sau chỉ là **ví dụ tham khảo**, giả định job self-scrape có nhãn `job="prometheus"`:

```yaml
groups:
  - name: prometheus-series-health
    interval: 30s
    rules:
      - record: instance:tsdb_head_series_created:rate5m
        expr: |
          rate(
            prometheus_tsdb_head_series_created_total{job="prometheus"}[5m]
          )

      - record: instance:tsdb_head_series_removed:rate5m
        expr: |
          rate(
            prometheus_tsdb_head_series_removed_total{job="prometheus"}[5m]
          )

      - alert: PrometheusHeadSeriesHigh
        expr: prometheus_tsdb_head_series{job="prometheus"} > 1000000
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Số series trong TSDB head cao tại {{ $labels.instance }}"

      - alert: PrometheusSeriesCreationSustained
        expr: |
          rate(
            prometheus_tsdb_head_series_created_total{job="prometheus"}[15m]
          ) > 100
        for: 20m
        labels:
          severity: warning
        annotations:
          summary: "Tốc độ tạo series kéo dài ở {{ $labels.instance }}"
```

**Điểm kiểm tra:** ngưỡng 1.000.000 series và 100 series/s ở trên chỉ để minh họa; không áp dụng nguyên xi vào production. Với node chỉ giữ 50.000 series, 100 series/s là rất lớn; với một cụm lớn có rollout thường xuyên, spike ngắn có thể bình thường.

Cảnh báo `PrometheusHeadSeriesHigh` theo Gauge hiện tại; `PrometheusSeriesCreationSustained` theo **rate của Counter** với khoảng `for` đủ để giảm báo động do khởi động lại hoặc đợt onboarding target ngắn. Nên dùng thêm tín hiệu tải bộ nhớ/CPU, mất scrape và remote write queue để ưu tiên xử lý. Một alert báo series churn không xác nhận đã mất metrics.

Không đánh giá recording/alerting rules tại **Prometheus Agent mode**, vì Agent không chạy rules cục bộ; phải đặt tại Prometheus Server hoặc backend/ruler tương thích. Kiểm tra rules bằng:

```bash
promtool check rules prometheus-series-health.yml
```

## 12. Bài thực hành: so sánh cardinality và churn trên một lab

### Chuẩn bị

- Một Prometheus **Server mode** có thể truy vấn PromQL và tự scrape endpoint `/metrics` của nó.
- Một exporter/ứng dụng thử nghiệm có một metric với nhãn ổn định và một metric có nhãn động; chỉ thực hành nhãn động trong lab, không tạo cardinality lớn ở production.
- Quyền xem `/api/v1/status/tsdb`, trang **Status → Targets**, và công cụ `curl`.

Ví dụ self-scrape đơn giản trong `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo
    static_configs:
      - targets: ["demo:8080"]
```

Thay `demo:8080` bằng địa chỉ exporter thực tế Prometheus truy cập được. Nếu Prometheus chạy trong container, `localhost:9090` là địa chỉ **bên trong container**, cần kiểm tra networking tương ứng.

### Phần A — Thử nhãn ổn định

Giữ cùng tên và nhãn, chỉ tăng Counter theo request:

```text
# TYPE demo_requests_total counter
demo_requests_total{route="/pay",method="POST"} 10
```

Sau nhiều lần scrape, nếu nhãn không đổi thì **không liên tục tạo series mới** cho từng request. Quan sát trong PromQL:

```promql
prometheus_tsdb_head_series{job="prometheus"}
```

```promql
rate(prometheus_tsdb_head_series_created_total{job="prometheus"}[5m])
```

Không kỳ vọng rate = 0 tuyệt đối: Prometheus và các target khác cũng tạo series, kể cả series phát sinh tự nhiên sau khi bật thêm tính năng.

### Phần B — Thử nhãn thay đổi ở mỗi lần scrape

Chỉ trong môi trường kiểm thử, thay giá trị nhãn `session_id` sau mỗi lần scrape:

```text
# Lần 1
demo_requests_by_session_total{session_id="session-001"} 1

# Lần 2
demo_requests_by_session_total{session_id="session-002"} 1

# Lần 3
demo_requests_by_session_total{session_id="session-003"} 1
```

So sánh:

```promql
scrape_series_added{job="demo"}
```

```promql
rate(prometheus_tsdb_head_series_created_total{job="prometheus"}[5m])
```

```promql
prometheus_tsdb_head_series{job="prometheus"}
```

`scrape_series_added` có thể tăng theo mỗi lượt thay label, trong khi head series chưa giảm ngay dù metric cũ không còn trong scrape. Tiếp tục quan sát lâu hơn để xem `prometheus_tsdb_head_series_removed_total` tăng theo đợt dọn head. **Đừng ép kết quả phải trùng nhau theo từng scrape**.

### Phần C — Tìm nguyên nhân và sửa metric

1. Gọi `curl -fsS 'http://localhost:9090/api/v1/status/tsdb?limit=20'`. Tìm metric `demo_requests_by_session_total` hoặc nhãn `session_id` trong thống kê cardinality.
2. Mở endpoint `/metrics` của `demo`, xác nhận nhãn đang đổi sau mỗi scrape.
3. Thay metric theo session bằng Counter tổng hợp với nhãn hữu hạn, ví dụ `demo_requests_total{route="/pay",method="POST"}`.
4. Quan sát `scrape_series_added` qua các lượt scrape sau thay đổi: lý tưởng nó giảm về gần 0 (không kể series khởi tạo hoặc các thay đổi từ nguồn khác).
5. Quan sát thêm `created_total`, `removed_total` và `head_series` để thấy các series cũ có thể còn trong head một thời gian; dữ liệu lịch sử vẫn có thể tồn tại trong blocks đến khi hết retention.
6. Kiểm tra rằng dashboard và alert vẫn trả lời đúng câu hỏi nghiệp vụ, không cần `session_id` để đếm throughput hay tính latency.

### Bốn câu hỏi tự đánh giá

1. **Head series giữ nguyên nghĩa là không có series mới?** Không. Có thể vừa tạo vừa loại nhiều series, tổng số hiện có gần như không đổi.
2. **`prometheus_tsdb_head_series_removed_total` tăng ngay khi pod bị xóa?** Không nhất thiết. Loại series khỏi TSDB head phụ thuộc vòng đời dữ liệu và dọn dẹp nội bộ.
3. **`scrape_series_added` là Counter có thể dùng `rate()` như `*_created_total`?** Không. Nó mô tả số series mới ước tính **trong lượt scrape**, nên dùng giá trị theo thời gian hoặc `sum_over_time()` khi cần cộng các lượt scrape.
4. **Bỏ `request_id` khỏi metric bằng relabel là luôn đủ?** Không. Nhiều samples có thể trở nên trùng labelset. Cách đúng là instrument phép đo tổng hợp phù hợp từ nguồn.

## 13. Checklist vận hành nhanh

| Việc cần kiểm tra | Tín hiệu | Hành động nếu bất thường |
|---|---|---|
| Head series có vượt ngân sách? | `prometheus_tsdb_head_series`, RAM, head chunks | Tìm tên metric/nội dung label có nhiều series, đo tải TSDB |
| Series mới có tăng liên tục? | `rate(prometheus_tsdb_head_series_created_total[5m])` | Tìm target churn qua `scrape_series_added` |
| Loại series có theo đợt? | `rate(prometheus_tsdb_head_series_removed_total[5m])` | Đối chiếu compaction/truncation, sự cố target, rollout |
| Target nào gây churn? | `topk(...sum_over_time(scrape_series_added[1h]))` | Kiểm tra `/metrics` và labels của target nghi vấn |
| Nhãn nào có quá nhiều giá trị? | `/api/v1/status/tsdb`, `promtool tsdb analyze` | Chuẩn hóa route, bỏ nhãn ID động, giảm tổ hợp nhãn |
| Local và remote đều chịu áp lực? | Head cardinality, queue pending, ingest rate backend | Kiểm tra `metric_relabel_configs` và `write_relabel_configs`, giới hạn backend |
| Sau sửa, biểu đồ vẫn có series cũ? | Head removal, stale markers, retention | Theo dõi đủ chu kỳ TSDB, phân biệt dữ liệu hiện hành và lịch sử |

## 14. Tài liệu tham khảo

- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): danh tính series theo tên metric và nhãn.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB head, WAL, blocks, retention và hành vi lưu trữ.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `scrape_series_added`, `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`.
- [Prometheus — HTTP API, TSDB stats](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-stats): thống kê head series, metric names, label names/values.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): đặt tên và thiết kế nhãn.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): target và metric relabeling, sample limits.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `increase()`, `sum_over_time()` và `max_over_time()`.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): phân tích các TSDB blocks bằng `promtool tsdb analyze`.

**Điểm cần nhớ:** `prometheus_tsdb_head_series` trả lời **“head đang giữ bao nhiêu series?”**, hai counter `created_total`/`removed_total` trả lời **“đã tạo/loại bao nhiêu trong khoảng?”**, còn `scrape_series_added` giúp tìm **“target nào đang sinh series mới?”**. Luôn quan sát cả **cardinality**, **churn** và **ý nghĩa nhãn**; đừng kết luận hệ thống ổn chỉ vì đường biểu diễn head series nằm ngang.
