# Số chuỗi đang hoạt động, số mẫu mỗi giây và mức tiêu thụ bộ nhớ

Một hệ Prometheus đang dùng 3 GiB RAM và thu khoảng 5.000 mẫu/giây. Sau một lần triển khai, RAM tăng lên 6 GiB; nhưng tốc độ mẫu/giây vẫn gần như không đổi. Điều gì xảy ra? Có thể ứng dụng vừa bổ sung nhãn `request_id` làm tăng **số chuỗi phân biệt**, hoặc số chuỗi mới được tạo rồi mất liên tục làm tăng **series churn**. Ngược lại, khi rút `scrape_interval` từ 30 giây xuống 15 giây, số mẫu/giây có thể tăng gần gấp đôi mà số chuỗi trong Head không đổi nhiều. Nếu một truy vấn PromQL nặng khiến nhiều dữ liệu được giữ trong bộ nhớ tạm thời, RAM tăng dù cả hai đại lượng TSDB kia đều ổn định.

Để vận hành hiệu năng Prometheus, cần phân tích **đồng thời**:

1. **Số chuỗi đang hoạt động** — bao nhiêu bộ nhãn cần được theo dõi và có thể tạo chi phí index, Head, chunks?
2. **Số mẫu được tiếp nhận mỗi giây** — tốc độ ingest qua append, WAL/chunks và công việc phải xử lý?
3. **Mức tiêu thụ bộ nhớ** — RAM thực của tiến trình/container, heap Go, Head/index, memory-mapped chunks, cache, truy vấn và các bộ đệm khác?

Bài thuộc chương **Hiệu năng** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Nội dung áp dụng từ kiến trúc scrape, discovery, relabeling, metric design đến TSDB, recording/alerting rules, PromQL, Grafana và kiểm soát cardinality. **Không có công thức “1 time series = X bytes RAM” đúng cho mọi version, workload và môi trường**: muốn dự toán phải đo cả chuỗi, mẫu, churn và các thành phần sử dụng bộ nhớ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **metric name**, **labelset/time series**, **sample** và **scrape target**.
2. Giải thích vì sao `prometheus_tsdb_head_series` là **số chuỗi Head đang quản lý**, không đồng nhất với số target `up=1` hay toàn bộ series trên các block lịch sử.
3. Tính tốc độ ingest bằng `rate(prometheus_tsdb_head_samples_appended_total[5m])`, đúng cách tổng hợp theo labels khi metric có `type`.
4. So sánh samples **scraped**, samples **sau metric relabeling** và samples **đã append thực tế**, không lấy nhầm một giá trị Gauge thành samples/giây.
5. Dùng các Counter `created_total` và `removed_total` để phát hiện **series churn**, nhất là khi tổng Head series không tăng.
6. Phân biệt **process RSS**, **Go heap allocated/in-use**, **container memory** và disk/WAL; hiểu vì sao chúng không có quan hệ tuyến tính đơn giản.
7. Dự đoán mức sample throughput từ số series và `scrape_interval` trong điều kiện giả định rõ ràng.
8. Phát hiện tác động của labels cardinality cao, native histograms, recording rules, scrape failures và query load.
9. Thiết kế Grafana dashboard, baseline, cảnh báo có điều kiện và runbook điều tra RAM/ingestion.
10. Đánh giá biện pháp giảm tải theo đúng nguyên nhân mà không làm mất metrics hoặc làm mù cảnh báo.

## 2. Ba biến đo, ba câu hỏi khác nhau

| Đại lượng | Câu hỏi | Metric hoặc nguồn đo | Đơn vị |
|---|---|---|---|
| **Head series** | TSDB Head hiện giữ bao nhiêu series identity? | `prometheus_tsdb_head_series` | series |
| **Sample append rate** | Có bao nhiêu samples được append mỗi giây? | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | samples/s |
| **Resident process memory** | Tiến trình Prometheus chiếm bao nhiêu RAM resident? | `process_resident_memory_bytes{job="prometheus"}` | bytes |
| **Go heap allocated** | Go runtime hiện có bao nhiêu bytes được cấp phát sống trên heap? | `go_memstats_heap_alloc_bytes`, nếu exporter/version có | bytes |
| **Container memory** | Cgroup/container đang chịu mức sử dụng RAM nào? | `container_memory_working_set_bytes` hoặc nguồn cgroup khác | bytes |
| **Series churn** | Bao nhiêu Head series mới/xóa mỗi giây? | `rate(prometheus_tsdb_head_series_created_total[5m])` và `removed_total` | series/s |

**Điểm mấu chốt:** một time series là danh tính của **tập nhãn**. Nó có thể phát sinh hàng nghìn samples theo thời gian nhưng vẫn chỉ là **một series**. Ngược lại, một nhãn có giá trị động khiến nhiều labelsets khác nhau có thể tạo **nhiều series**, mỗi series chỉ có một vài samples. Hai trường hợp có thể tiêu thụ throughput tương tự nhưng chi phí bộ nhớ/index rất khác.

```mermaid
flowchart TD
    SRC["Exporter / Service Discovery / Relabel"] --> TS["Bộ nhãn xác định series"]
    SRC --> SAM["Scrape interval và mẫu theo thời gian"]
    TS --> HEAD["Head index + series state + chunks"]
    SAM --> APP["Append + WAL + chunks"]
    HEAD --> MEM["RAM: Go heap / mmap / RSS"]
    APP --> MEM
    APP --> DISK["Disk/WAL/blocks"]
    QUERY["PromQL queries, rule evaluation"] --> MEM
    REMOTE["Remote write queue/buffers"] --> MEM
    ENV["Go GC, allocator, cgroup, OS cache"] --> MEM
```

Sơ đồ cho thấy **series count** và **samples/s** là hai động lực quan trọng nhưng **không đủ để giải thích hoàn toàn RAM**. Các truy vấn song song, remote write, mmap, Go GC và hệ điều hành cũng tác động.

## 3. Time series và sample khác nhau thế nào?

Giả sử exporter gửi:

```text
http_requests_total{job="checkout",instance="a",route="/orders",code="200"} 120
http_requests_total{job="checkout",instance="a",route="/orders",code="500"} 4
http_requests_total{job="checkout",instance="b",route="/orders",code="200"} 80
```

Ở lần scrape sau, cùng ba labelsets có thể tăng thành:

```text
http_requests_total{job="checkout",instance="a",route="/orders",code="200"} 135
http_requests_total{job="checkout",instance="a",route="/orders",code="500"} 5
http_requests_total{job="checkout",instance="b",route="/orders",code="200"} 94
```

Đó vẫn là **ba series**, nhưng đã có **sáu sample observations** qua hai lần scrape. Sample thường có **timestamp + giá trị float**; nếu dùng native histogram, một sample có thể là histogram phức hợp. Tên metric được biểu diễn bởi nhãn `__name__`.

Một lần thay `instance="a"` thành `instance="a-v2"` tạo những **series mới**, không phải chỉ đổi giá trị của series cũ. Khi pods thay thường xuyên, số series Head có thể tăng trong giai đoạn chồng lấp dù số replicas sẵn sàng không đổi.

### 3.1. Ba tên dễ gây nhầm

**Metric family** `http_requests_total` có thể có hàng chục nghìn series do labels. **Target** `checkout-a:8080` có thể xuất hàng nghìn series. **Sample** là một giá trị theo timestamp của một series. Vì vậy:

```text
1 target ≠ 1 metric family ≠ 1 series ≠ 1 sample
```

Một `count(up)` không thay thế `prometheus_tsdb_head_series`; một `rate(http_requests_total[5m])` đo **requests/s của ứng dụng**, không phải **samples/s Prometheus đã append**.

## 4. “Đang hoạt động” có nhiều cách hiểu

Trong trao đổi hiệu năng, “active series” có thể ám chỉ:

| Cách hiểu | Ví dụ truy vấn/nguồn | Ý nghĩa và giới hạn |
|---|---|---|
| **Series nằm trong Head** | `prometheus_tsdb_head_series` | Tổng series mà Head còn quản lý, kể cả một số series đã stale/chưa được dọn |
| **Series có sample hiện hành tại T** | `count({__name__=~"...",job="api"})` | Chỉ series thuộc selector ở T và còn hợp lệ qua lookback/staleness |
| **Series có samples trong cửa sổ** | `count(count_over_time(metric[5m]))` | Series có float hoặc histogram samples được hàm đếm nhận biết trong cửa sổ; không phải tổng toàn TSDB |
| **Series xuất hiện trong lịch sử** | `/api/v1/series` theo khoảng thời gian, TSDB blocks | Có thể gồm series đã biến mất, không phải tập active hiện tại |
| **Targets đang healthy** | `sum(up == 1)` | Số target đang scrape thành công, không phải số series |

**Không gọi mọi đại lượng trên là “số chuỗi đang hoạt động” rồi so trực tiếp**. Khi dùng đồ thị, ghi rõ **Head series** hoặc **instant matching series**, kèm phạm vi Prometheus Server.

### 4.1. Head là một cửa sổ vận hành, không phải retention đầy đủ

Head giữ dữ liệu mới để ghi và truy vấn; các block bất biến lưu dữ liệu cũ. Một series chỉ xuất hiện trong lịch sử nhiều ngày trước vẫn có thể được query trong TSDB blocks nhưng **không còn nằm trong Head hiện tại**. Ngược lại, series trong Head có thể vừa stale và không trả về instant query ở mốc mới.

Do đó `prometheus_tsdb_head_series` là **chỉ báo chi phí Head/index**, không phải số series unique trong toàn bộ retention, và cũng không phải số Counter đang tăng.

## 5. Query nền tảng: số series trong Head

```promql
prometheus_tsdb_head_series{job="prometheus"}
```

Mỗi Prometheus Server có một TSDB Head của riêng nó. Trong một cluster gồm hai Prometheus replicas giám sát cùng targets, mỗi replica có series count riêng. Đừng cộng hai replicas rồi gọi đó là **số series unique của hệ thống**; rất có thể phần lớn labelsets trùng lặp.

Để lấy **đỉnh Head series quan sát trong một ngày**:

```promql
max_over_time(
  prometheus_tsdb_head_series{job="prometheus"}[1d]
)
```

Để xem giá trị trung bình của các samples đo trong một giờ:

```promql
avg_over_time(
  prometheus_tsdb_head_series{job="prometheus"}[1h]
)
```

Đây là **sample-weighted average**, không phải time integral chính xác nếu scrape gaps/interval thay đổi. Vì metric là **Gauge**, có thể tăng và giảm; không dùng `rate(prometheus_tsdb_head_series[5m])` để đo tốc độ tạo series. Dùng Counter `created_total` và `removed_total` ở phần sau.

### 5.1. Độ thay đổi ròng không phải tốc độ tạo series

```promql
delta(
  prometheus_tsdb_head_series{job="prometheus"}[1h]
)
```

`delta` trên Gauge ước lượng **thay đổi ròng số series trong một giờ** (series, có thể âm), không phải số lần tạo series. Ví dụ tạo 30.000 và xóa 29.000 series trong giờ đó cho delta khoảng +1.000, **không thể hiện đầy đủ churn**.

Nếu cần xu hướng trơn cho báo cáo:

```promql
deriv(
  prometheus_tsdb_head_series{job="prometheus"}[1h]
)
```

Đơn vị **series/giây của đường xu hướng tuyến tính Gauge**. Không thay nó cho tốc độ sự kiện tạo/xóa thật.

## 6. Ingestion rate: samples đã append mỗi giây

Metric nội bộ được Prometheus TSDB công bố:

```promql
prometheus_tsdb_head_samples_appended_total{job="prometheus"}
```

Đây là **Counter**, tổng số samples append vào Head được ghi nhận theo thời gian. Ở những phiên bản hiện đại metric có thể có nhãn `type` phân biệt `float` và `histogram`. Vì vậy nên kiểm tra series thực:

```promql
prometheus_tsdb_head_samples_appended_total
```

Sau đó tính tốc độ:

```promql
sum by (job, instance) (
  rate(
    prometheus_tsdb_head_samples_appended_total{
      job="prometheus"
    }[5m]
  )
)
```

Kết quả là **samples/s cho từng Prometheus Server** (được nhận diện bởi `job,instance`), cộng qua các loại sample khi có nhãn `type`. Giữ nhãn `instance` để không trộn các Prometheus HA replicas.

### 6.1. Vì sao phải dùng `rate` trước `sum`?

Counter reset sau restart. Với nhiều series có `type`, nếu cộng Counter raw trước rồi mới tính rate, một reset/chuyển kiểu nhãn có thể bị che. Phép:

```promql
sum by (job, instance) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
```

xử lý Counter reset **trên từng series**, rồi cộng rates. Nếu muốn xem riêng các kiểu sample:

```promql
sum by (job, instance, type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
```

**Lưu ý:** các giá trị `type` có thể thay đổi theo phiên bản; không hardcode filter `type="histogram"` trước khi xác nhận series có nhãn đó. Nếu metric không xuất, kiểm tra `/metrics` thực, đừng báo 0 samples/s.

### 6.2. “Một histogram sample” có thể nặng hơn một float sample

Native histogram có thể biểu diễn cả phân phối trong một sample phức hợp; số append events/s không biểu diễn kích thước byte hay chi phí bucket decoding/memory giống float. Nếu tổng `samples/s` không đổi nhưng tỷ trọng native histograms tăng, RAM/CPU/WAL/disk vẫn có thể thay đổi.

Khi version có metrics theo số native histograms/buckets, xem thêm:

```promql
prometheus_tsdb_head_native_histogram_series{job="prometheus"}
```

```promql
prometheus_tsdb_head_native_histogram_buckets{job="prometheus"}
```

Các metrics này đã xuất hiện trong các phiên bản Prometheus hiện đại nhưng **không được giả định tồn tại trên mọi deployment**. Đọc output thực trước khi xây alert.

## 7. Phân biệt “samples được scrape” với “samples đã append”

Sau mỗi scrape, Prometheus thường công bố những metrics gắn với `job` và `instance` của **target**:

| Metric | Loại | Diễn giải |
|---|---|---|
| `scrape_samples_scraped` | Gauge | Số samples exporter công bố trong **lần scrape gần nhất** |
| `scrape_samples_post_metric_relabeling` | Gauge | Số samples còn lại **sau metric relabeling** của lần scrape |
| `scrape_series_added` | Gauge | Số lượng series ước lượng mới được thêm trong lần scrape |
| `scrape_duration_seconds` | Gauge | Thời gian thực hiện lần scrape |
| `up` | Gauge | 1 nếu lần scrape thành công, 0 nếu thất bại |

**`scrape_samples_scraped` và `scrape_samples_post_metric_relabeling` không phải Counter**; chúng không tích lũy theo thời gian và **không dùng `rate(scrape_samples_scraped[5m])`** để tính samples/s.

### 7.1. Ước lượng samples/s từ một target scrape đều

Nếu một target có 2.000 samples sau metric relabeling mỗi 20 giây:

```text
Expected rate ≈ 2.000 / 20 = 100 samples/s
```

Với một số target groups có interval cố định:

```promql
# Ước lượng theo giả định tất cả targets trong job cùng scrape 15 giây/lần.
sum by (job) (
  scrape_samples_post_metric_relabeling{
    job="checkout"
  }
) / 15
```

Đây chỉ là **ước lượng lý thuyết** khi có đủ scrapes, interval 15s và samples/scrape tương đối ổn định. Không phải số append thực vì:

- Scrape thất bại/timeout sẽ không tạo lượng samples kỳ vọng.
- Target có interval riêng, không phải mọi job dùng 15s.
- Sample có thể bị từ chối do timestamps/duplicate/out-of-order/limits.
- Prometheus tự tạo các series như `up`/scrape metrics.
- Recording rules cũng ghi samples vào local TSDB.
- Một số metrics bị chuyển đổi/histogram sample có chi phí khác nhau.

**Hãy dùng Counter append thực** để biết tổng ingestion và metrics per-target để khoanh vùng **nguồn**.

### 7.2. So trước/sau metric relabeling

```promql
scrape_samples_scraped{job="checkout"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout"}
```

Nếu một target công bố 10.000 samples nhưng chỉ còn 2.000 sau relabeling, đã loại một phần lớn samples theo chính sách. Trước khi coi đó là tối ưu thành công, **kiểm tra metrics bị drop có phục vụ SLO/alerts không**. Metric relabeling không áp dụng cho một số series scrape tự sinh như `up`, nên không suy đơn giản rằng mọi sample trên mọi bước sẽ bị lọc cùng cách.

### 7.3. Một sample limit vượt ngưỡng có thể làm cả scrape thất bại

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    sample_limit: 5000
    static_configs:
      - targets: [checkout-a:8080]
```

Theo cấu hình Prometheus, `sample_limit` là **giới hạn số samples chấp nhận được trong mỗi lần scrape sau metric relabeling**. Nếu vượt, **toàn bộ scrape có thể được đánh dấu thất bại**, không phải âm thầm giữ đúng 5.000 samples tốt nhất.

Đây là **lan can bảo vệ** hợp lệ nhưng có nguy cơ làm mất quan sát nếu đặt quá thấp; alert `up==0` và kiểm tra exporter/relabeling phải đi cùng. Không dùng `sample_limit` như cách nén dữ liệu mà không ghi nhận chính sách và phạm vi loại bỏ.

## 8. Vì sao RAM không thể suy trực tiếp bằng “series × samples/s”?

Một mô hình tư duy:

```text
Process RSS
  ├─ Go heap: series metadata, index structures, allocations, GC
  ├─ Go runtime: stacks, internal pools, allocator overhead
  ├─ Memory-mapped Head chunks / TSDB block pages đang resident
  ├─ Query execution: vectors, postings, temporary buffers
  ├─ Remote write / WAL / HTTP buffers
  └─ Shared libraries, kernel accounting và các vùng process khác
```

**Đây là sơ đồ phân loại logic**, không phải công thức cộng các metrics Go heap và RSS một cách chính xác. Một số trang mmap/buffers có thể được tính chồng trong các số đo, còn container working set có cách accounting khác theo cgroup.

### 8.1. Head series và index cost

Mỗi labelset mới cần lưu/định danh series, tra cứu labels và quản lý chunks. **Số series** ảnh hưởng RAM cho các cấu trúc index/Head. Tuy nhiên per-series cost không cố định vì:

- Số labels và **độ dài label values** khác nhau.
- Có bao nhiêu chunks/series và tần suất sample.
- Có bao nhiêu series mới/mất, allocator/GC có hoàn trả RAM chưa.
- Định dạng sample là float hay native histogram.
- Version Prometheus, kiến trúc CPU, Go runtime và kiểu index.
- Head compaction, block cache và tác vụ query đang chạy.

Vì vậy câu “một series = 3 KB RAM” nếu nghe được chỉ là **heuristic từ một hệ/phiên bản cụ thể**, không phải điều kiện thiết kế áp dụng mọi nơi. Dự toán cần **đo thực** với traffic, labelsets và truy vấn đại diện.

### 8.2. Ingestion rate tác động CPU/disk/WAL và một phần RAM

Nhiều samples/s hơn gây nhiều append, encode, WAL writes và dữ liệu mới. Nhưng nếu số series ổn định, TSDB có thể nén nhiều samples liên tiếp vào chunks tương đối hiệu quả. Ngược lại, nhiều series mỗi series chỉ vài mẫu thường tạo overhead cao hơn trên mỗi sample.

**Số mẫu/giây tăng** cũng có thể làm tăng RAM của buffers và query processing; **không thể** kết luận RAM phải tăng theo cùng tỷ lệ.

### 8.3. Truy vấn có thể tăng RAM mà không tăng ingest

Ví dụ query:

```promql
sum by (job) (
  rate(http_requests_total{environment="production"}[7d])
)
```

Đầu ra có thể chỉ vài series nhưng engine phải xử lý rất nhiều samples trong 7 ngày, nhất là khi range/subquery lớn. Một dashboard mở 50 panels hoặc nhiều clients hỏi đồng thời có thể tạo memory pressure **độc lập với Head series count hiện tại**.

**Giải pháp đầu tiên không phải tăng retention hoặc drop metrics**, mà điều tra query cost, số concurrent queries, selectors và thời gian.

## 9. Quan sát RAM: RSS, Go heap và container memory

### 9.1. Process resident memory

```promql
process_resident_memory_bytes{job="prometheus"}
```

Giá trị là **bytes resident** của process mà exporter đo được. Đối với Prometheus Server tự scrape `/metrics`, đây là thước đo trực tiếp hữu ích để biết tiến trình đang hiện diện bao nhiêu bộ nhớ trong RAM theo cách OS báo cáo.

Đổi sang GiB để đọc dễ hơn:

```promql
process_resident_memory_bytes{job="prometheus"} / 1024^3
```

**Chú ý cú pháp:** Trong PromQL, `^` là phép lũy thừa; `1024^3` biểu diễn `1024³`. Tuy nhiên biểu thức này **chỉ đổi đơn vị**, không khẳng định toàn bộ RSS là Go heap hay do TSDB Head.

### 9.2. Go heap allocated

```promql
go_memstats_heap_alloc_bytes{job="prometheus"}
```

Metric Go runtime này biểu diễn dung lượng heap objects được cấp phát sống theo cách bộ cấp phát/GC theo dõi. Nó **không** đo toàn bộ RSS; không tính đầy đủ memory-mapped files, stack memory và các vùng native khác.

### 9.3. Go heap in-use / Sys

Khi exporter có các metrics:

```promql
go_memstats_heap_inuse_bytes{job="prometheus"}
```

```promql
go_memstats_sys_bytes{job="prometheus"}
```

- `heap_inuse_bytes` gần với những spans heap đang được runtime giữ cho objects, **không nhất thiết chỉ là live object bytes**.
- `sys_bytes` đại diện bộ nhớ được Go runtime xin từ OS theo các nhóm quản lý của runtime, không phải tổng RSS chính xác.
- Các metrics `go_memstats_*` có thể được thay thế/bổ sung bằng runtime metrics khác theo phiên bản Go/client; **kiểm tra `/metrics` thực trước**.

Với hệ dùng cgroup, đối chiếu thêm memory limit/working set theo **container metrics đã được ingest**; ví dụ:

```promql
container_memory_working_set_bytes{
  namespace="monitoring",
  container="prometheus"
}
```

**Không mặc định** nhãn `namespace` và `container` tồn tại hay tên `prometheus` khớp mọi deployment. Metric từ cAdvisor/Kubelet có thể có nhiều series duplicate (ví dụ container rỗng/POD), nên phải lọc identity chính xác trước khi cộng.

### 9.4. RSS không bằng container working set

RSS của một process chỉ đo **trang resident của process** theo báo cáo OS. Container memory có thể tính thêm cache, file-backed pages, tmpfs, các tiến trình khác, tùy cgroup version và exporter. Một container có RSS Prometheus 4 GiB nhưng working set 5 GiB **không nhất thiết** có leak 1 GiB: hai phép đo có phạm vi/accounting khác nhau.

**Để đánh giá OOMKill**, xem **container memory usage so với memory limit** và events của orchestrator; không chỉ nhìn Go heap.

## 10. Bộ PromQL tối thiểu cho ba chỉ số chính

Ba panel quan trọng nhất trên một Grafana dashboard:

**Panel A — Head series**

```promql
prometheus_tsdb_head_series{
  job="prometheus"
}
```

**Panel B — Appended samples/s**

```promql
sum by (job, instance) (
  rate(
    prometheus_tsdb_head_samples_appended_total{
      job="prometheus"
    }[5m]
  )
)
```

**Panel C — Process RSS (GiB)**

```promql
process_resident_memory_bytes{
  job="prometheus"
} / 1024^3
```

**Cần chọn đúng cùng Prometheus Server** khi đối chiếu ba panel. Ví dụ nếu dashboard của một Prometheus giám sát **hai** Prometheus Servers, dùng biến `instance` để tránh đọc series của hai server khác nhau rồi suy quan hệ không tồn tại.

### 10.1. Bảng diễn giải nhanh

| Head series | Samples/s | RSS | Giả thuyết ưu tiên |
|---|---|---|---|
| Tăng mạnh | Gần như không đổi | Tăng | Nhiều labelsets mới, mỗi series ít samples; high cardinality/churn |
| Ổn định | Tăng mạnh | Có thể tăng ít/nhiều | Scrape interval ngắn hơn hoặc thêm samples vào các series cũ |
| Ổn định | Ổn định | Tăng đột ngột | Query concurrency, Go heap/GC, mmap, cache, remote write buffers |
| Giảm mạnh | Giảm mạnh | Chưa giảm ngay | Scrape targets mất hoặc relabel drop; Head memory chưa được GC/truncate |
| Tăng nhẹ | Tăng mạnh | Tăng mạnh | Nhiều targets mới, nhiều samples, query/remote buffers cũng có thể tăng |
| Ổn định | Ổn định | Ổn định | Baseline ổn định, **không chứng minh mọi target healthy** |

**Bảng chỉ gợi ý giả thuyết**. Một thay đổi scrape config có thể đồng thời tăng targets và giảm interval; không thể gán nguyên nhân chỉ từ hướng biến động của ba con số.

## 11. Dự toán samples/s từ series và scrape interval

Với các series có sample ở **mỗi lần scrape thành công**, cùng interval `T` giây và không có tác động khác:

\[
R_{\text{expected}} \approx \frac{S_{\text{sampled}}}{T}
\]

Trong đó:

- `S_sampled` là số series thực sự nhận **một sample ở mỗi scrape**, không phải toàn bộ Head series.
- `T` là scrape interval tính theo giây.
- `R_expected` có đơn vị **samples/s**.

**Ví dụ A:**

```text
Số series có sample mỗi scrape = 60.000
Scrape interval = 15 giây
Expected samples/s = 60.000 / 15 = 4.000 samples/s
```

**Ví dụ B:**

```text
Số series có sample mỗi scrape = 60.000
Scrape interval = 30 giây
Expected samples/s = 60.000 / 30 = 2.000 samples/s
```

Chỉ thay interval từ 30s xuống 15s có thể **nhân đôi sample rate** mà không đổi series identity. Tác động lên CPU, WAL, disk ingest và network phụ thuộc hệ thống; RAM không được khẳng định nhân đôi.

### 11.1. Nhiều jobs với interval khác nhau

Nếu:

| Job | Series có sample/scrape | Interval | Samples/s ước lượng |
|---|---:|---:|---:|
| `node` | 20.000 | 15s | 1.333,3 |
| `application` | 50.000 | 30s | 1.666,7 |
| `batch` | 8.000 | 60s | 133,3 |
| **Tổng** | 78.000 | Khác nhau | **3.133,3** |

Công thức đúng là:

\[
R_{\text{expected}} \approx \sum_{j=1}^{n}\frac{S_j}{T_j}
\]

Không lấy `78.000 / 15` nếu jobs có intervals khác nhau. Cộng thêm recording-rule evaluations hoặc các series tự sinh sẽ làm append thực khác số ước lượng scrape thuần.

### 11.2. Tại sao Head series không thay thế `S_sampled` trong công thức?

Giả sử Head có 80.000 series nhưng trong 30 giây chỉ có 45.000 series còn được scrape đều. 35.000 series còn lại có thể stale/churn hoặc thuộc target vừa biến mất. Nếu tính `80.000 / 30` sẽ **ước lượng quá cao** số samples thực sự vào trong giai đoạn đó.

**Cách kiểm tra:** dùng `scrape_samples_post_metric_relabeling` theo target và Counter append thực; đừng lấy Head series rồi ép mọi series đều có mẫu mỗi kỳ.

## 12. Ngược lại: samples/s không quyết định số series

Xét hai hệ thống:

| Hệ thống | Series ổn định | Scrape interval | Samples/s | Tính chất |
|---|---:|---:|---:|---|
| A | 30.000 | 10s | 3.000 | Nhiều samples trên tập series tương đối nhỏ |
| B | 90.000 | 30s | 3.000 | Nhiều series hơn, mẫu trên mỗi series thưa hơn |

Hai hệ có **cùng 3.000 samples/s**, nhưng Head/index metadata của B có thể lớn hơn do số labelsets. Về RAM, không khẳng định B luôn gấp 3 lần A vì kích thước nhãn, chunks, query, Go GC và memory accounting khác.

**Phương pháp dự toán:** dùng `series` để hiểu chi phí danh tính/index/Head, `samples/s` để hiểu ingest/WAL/CPU, và **RSS đo thực tế** để kiểm tra phần bộ nhớ tổng.

## 13. Series churn: khi Head series ổn định nhưng áp lực tăng

Metric Counters:

```promql
prometheus_tsdb_head_series_created_total{job="prometheus"}
```

```promql
prometheus_tsdb_head_series_removed_total{job="prometheus"}
```

Tính:

```promql
rate(
  prometheus_tsdb_head_series_created_total{
    job="prometheus"
  }[5m]
)
```

```promql
rate(
  prometheus_tsdb_head_series_removed_total{
    job="prometheus"
  }[5m]
)
```

Kết quả là **series tạo/s** và **series xóa khỏi Head/s**, không phải samples/s.

### 13.1. Ví dụ churn cao nhưng biến động ròng thấp

Trong một giờ:

```text
Head series đầu giờ          250.000
Head series mới tạo           72.000
Head series removed           70.000
Head series cuối giờ         252.000

Thay đổi ròng:               +2.000
Series created trung bình:    20 series/s
Series removed trung bình:    19,44 series/s
```

Nếu chỉ nhìn `head_series`, tăng chưa tới 1%; nhưng TSDB đã xử lý **72.000 identities mới**. Churn có thể tăng overhead labels/chunks/index/WAL, tăng memory allocations và làm lịch sử query phải xem nhiều series ngắn ngủi.

### 13.2. Tốc độ churn không phải Counter sample rate

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
/
clamp_min(
  prometheus_tsdb_head_series,
  1
)
```

Biểu thức trên cho tỷ lệ **new series/s trên mỗi Head series**, ví dụ 0.0001/s. Nó là chỉ số **tham chiếu** để so cùng một Server qua thời gian, không phải xác suất memory leak hay ngưỡng alert chuẩn. Nếu Head series tạm bằng 0, `clamp_min` tránh chia 0 nhưng **không làm số liệu thiếu trở thành hợp lệ**; trong sự cố mất scrape nên có cảnh báo riêng.

### 13.3. Churn của pods khác với churn của request IDs

**Churn hợp lệ:** rollout 100 pods, nhãn `pod` đổi theo replica, series mới xuất hiện vài phút. **Churn có vấn đề:** mỗi request thêm `request_id`, làm series mới liên tục tạo ra theo traffic và khó nén.

Điều tra cần xem tên/giá trị nhãn đang tăng và có giới hạn tự nhiên hay không. Không xóa `pod` khỏi mọi metric nếu hệ thống cần chẩn đoán theo pod; có thể cần giảm nhãn không cần thiết ở **một số metric families** hoặc dùng aggregation/recording rules phù hợp.

## 14. Cardinality: nhiều nhãn tạo chi phí bộ nhớ

Số series tối đa theo tích các chiều (trong trường hợp mọi tổ hợp đều xuất hiện):

\[
S_{\max}=\prod_{i=1}^{k}|\text{giá trị của nhãn }i|
\]

Ví dụ:

| Nhãn | Giá trị phân biệt giả định |
|---|---:|
| `method` | 4 |
| `route` | 50 |
| `code` | 5 |
| `instance` | 20 |
| **Tích tối đa** | **20.000 series** |

Nếu thêm `customer_id` với 10.000 giá trị, tích lý thuyết lên **200 triệu labelsets** trong trường hợp tổ hợp đầy đủ. Thực tế ít khi có mọi tổ hợp, nhưng chỉ cần một phần nhỏ cũng có thể gây cardinality explosion.

### 14.1. Anti-pattern: label value chứa ID động

```text
http_requests_total{route="/users/10001",method="GET"} 1
http_requests_total{route="/users/10002",method="GET"} 1
http_requests_total{route="/users/10003",method="GET"} 1
```

Đúng hơn cho giám sát route-level:

```text
http_requests_total{route="/users/{id}",method="GET"} 3
```

Đây là **minh họa cách chuẩn hóa nhãn route tại instrumentation**, không phải phép cộng những series khác nhau sau khi TSDB đã ingest để thay nguyên trạng metric gốc.

**Không đưa** email, session token, request ID, raw URL chứa thông tin riêng tư vào labels; ngoài áp lực RAM, dữ liệu này có thể bị lộ qua API series/metadata và các kho lưu trữ thứ cấp.

### 14.2. Không nhầm `topk` giữa values và sources

`topk(10, prometheus_tsdb_head_series)` chỉ chọn **Prometheus Servers có Head series count lớn nhất**. Nó không cho biết mười metric names sinh nhiều series nhất. Muốn tìm nguồn cardinality, dùng:

- `/api/v1/status/tsdb` (Head cardinality statistics).
- Công cụ `promtool tsdb analyze` trên snapshot/copy hợp lệ khi cần điều tra block.
- `/api/v1/series`, `/api/v1/labels` và `/api/v1/label/<name>/values` với selector/time scope giới hạn.
- Metrics `scrape_samples_post_metric_relabeling` và `scrape_series_added` để khoanh vùng target.

**Đừng dùng selector quá rộng** để liệt kê mọi series trên Prometheus production. Ví dụ `{__name__=~".*"}` không thỏa điều kiện selector phải có matcher không khớp chuỗi rỗng, còn các selector hợp lệ nhưng quá rộng cũng có thể tạo query rất nặng.

## 15. API đọc thống kê cardinality để xác định nguồn

Prometheus HTTP API có:

```bash
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/status/tsdb' \
  --data-urlencode 'limit=10'
```

Các trường thường có:

| Trường trong `data` | Ý nghĩa |
|---|---|
| `headStats.numSeries` | Số series được Head track theo API |
| `headStats.chunkCount` | Chunks liên quan Head |
| `seriesCountByMetricName` | Metric names có nhiều series |
| `labelValueCountByLabelName` | Nhãn có nhiều giá trị phân biệt |
| `memoryInBytesByLabelName` | Thống kê ước lượng dung lượng label values theo cách API định nghĩa |
| `seriesCountByLabelValuePair` | Các cặp label/value có số series lớn |

**Không hiểu `memoryInBytesByLabelName` là RAM vật lý mà cả nhãn đó đang chiếm**. Theo tài liệu API, giá trị có thể được tính dựa trên **độ dài các giá trị nhãn**, không bao gồm mọi overhead Go objects/index/allocator. Nó hữu ích để định vị nhãn có values dài/nhiều, **không thể cộng để suy ra RSS của Prometheus**.

### 15.1. Nên truy vấn API status khi nào?

1. Trước và sau rollout có cardinality bất thường.
2. Khi `head_series` tăng nhanh nhưng samples/s không tăng tương ứng.
3. Khi `series_created_total` tăng liên tục.
4. Khi một metric family/label bắt đầu có nhiều giá trị phân biệt không dự kiến.

**Không gọi endpoint trong vòng lặp chặt 1 giây** như một scrape job mới; đây là API thống kê, chi phí có thể cao nếu Head lớn. Dùng khi điều tra, giảm tần suất, theo dõi phiên bản/format.

## 16. Sự khác biệt giữa RAM tiến trình, Head memory và disk

Mức nén disk có thể rất thấp tính trên mỗi float sample: tài liệu Prometheus gợi ý **khoảng 1–2 bytes/sample** cho bài toán dung lượng disk trong những trường hợp điển hình. **Không áp số đó lên RAM của một series**.

### 16.1. Disk capacity là một bài toán khác

Ước lượng:

\[
\text{disk sample payload} \approx
\text{retention seconds}\times
\text{appended samples/s}\times
\text{bytes/sample}
\]

Với 5.000 samples/s, retention 15 ngày:

```text
15 ngày = 1.296.000 giây
Số samples ≈ 5.000 × 1.296.000 = 6.480.000.000
Payload ước lượng 1–2 bytes/sample ≈ 6,48–12,96 GB
```

Đây là **ước lượng phần lưu samples theo giả định float samples dễ nén**; tổng disk còn WAL, index, Head chunks, compaction, churn, native histograms, hệ số dự phòng. Nó **không** dự báo Go heap/RSS.

### 16.2. Head blocks và WAL

Samples mới đi vào Head; WAL ghi nhật ký phục hồi. Head có các chunks được memory-map trong `chunks_head/`, trong khi blocks lịch sử có `chunks/` và `index`. Mmap/resident pages có thể xuất hiện trong RSS/cgroup memory theo cách hệ điều hành quản lý trang.

Nếu disk/retention tăng từ 15d lên 30d, **không có nghĩa RAM phải tăng gấp đôi**: phần lớn dữ liệu cũ được lưu trên disk blocks. Nhưng query đọc dài hơn, file cache, block index loading và những workload khác có thể tăng bộ nhớ lúc truy vấn. Không bảo đảm RAM không đổi.

### 16.3. GC của Go có thể làm RSS trễ so với churn

Khi Head giảm nhiều series sau một đợt dọn dẹp, Go heap objects có thể được GC thu hồi, nhưng Go runtime/OS không nhất thiết trả ngay mọi trang bộ nhớ. RSS có thể **giảm chậm hoặc theo từng bước**, nên không kết luận “giảm labels không có tác dụng” chỉ vì RSS không hạ trong vài phút.

**Quan sát nhiều giờ cùng workload**, kiểm tra heap allocated/GC, quy mô Head và query load; đừng cưỡng bức GC hoặc restart Prometheus production chỉ để làm đẹp biểu đồ RAM.

## 17. Thay đổi scrape interval: trade-off giữa samples/s và phát hiện sự cố

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: api-critical
    scrape_interval: 15s
    static_configs:
      - targets:
          - api-1:8080
          - api-2:8080

  - job_name: batch-background
    scrape_interval: 60s
    static_configs:
      - targets:
          - batch-1:9090
```

Đây là cấu hình **minh họa lab**, không cung cấp TLS/auth/discovery production. `scrape_timeout` không được lớn hơn `scrape_interval` áp dụng cho job. Chọn interval dựa trên SLO phát hiện sự cố, tốc độ thay đổi metric và khả năng chịu tải của exporter/Prometheus.

Tăng interval từ 15s → 60s có thể giảm sample rate khoảng bốn lần nếu series và scrape success giữ nguyên; nhưng:

- Alert expression `rate(counter[1m])` có thể chỉ có rất ít samples, nhất là sau restart/gaps.
- Spike ngắn có thể bị bỏ lỡ.
- Dữ liệu Grafana thưa, có thể không phù hợp với SLO latency/availability.
- Số series Head không nhất thiết giảm tương ứng; một series chỉ có ít samples hơn.

**Không tăng scrape interval để chữa high cardinality** khi mỗi request vẫn tạo labelset mới. Khi ấy cần sửa metric design tại nguồn.

## 18. Recording rules, exporters và native histogram cũng ảnh hưởng ingest

### 18.1. Recording rules tạo series mới

```yaml
groups:
  - name: api-traffic
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

Mỗi lần đánh giá, recording rule có thể ghi sample vào một hoặc nhiều **series kết quả**. Nếu `expr` giữ label `route`, `instance` hay `user_id`, số recorded series có thể rất lớn. Vì vậy `samples_appended_total` phản ánh cả những nguồn ghi nội bộ phù hợp, không chỉ samples exporter scrape.

**Không bỏ mọi labels để tiết kiệm RAM mà làm mất yêu cầu nghiệp vụ.** Chọn `sum by(...)` đúng chiều dashboard/alert, xác định rõ cardinality output và expected labelsets.

### 18.2. Một classic histogram có nhiều float series

Classic histogram có các series `_bucket{le="..."}`, `_sum`, `_count`. Nếu có 20 bucket boundaries cho mỗi tổ hợp nhãn, số series liên quan tới histogram tăng mạnh theo số buckets và labelsets.

Native histogram có thể giảm số series bằng việc biểu diễn nhiều buckets trong **một histogram sample phức hợp**, nhưng:

- RAM/CPU mỗi sample không giống float.
- Native histogram buckets/schema vẫn cần tài nguyên.
- Một số hàm PromQL và remote storage cần hỗ trợ sample type tương thích.
- Tốc độ samples/s không trực tiếp đo **bytes/s hoặc histogram buckets/s**.

**Đừng coi 1.000 histogram samples/s bằng đúng chi phí của 1.000 float samples/s**. Đo type-specific throughput, memory và CPU sau migration.

### 18.3. Exemplars, remote write và scrape generated samples

Exemplars có thể đi kèm metric observations và cần storage/buffers riêng khi được bật. Remote write thường cần queues/buffers/WAL reader; nếu backend chậm, pressure có thể tăng không giống Head series trend.

Trên **Prometheus Server mode**, local TSDB vẫn nhận samples dù remote write đang bật; nếu chỉ muốn thu và đẩy từ xa qua **Agent mode**, đó là kiến trúc khác với local queryable TSDB. Không đổi mode/retention chỉ để khắc phục biểu đồ RSS mà chưa hiểu tác dụng tới query và alerting.

## 19. Dashboard vận hành nên giữ ba trục cùng timestamp

Đề xuất một dashboard cho **mỗi Prometheus Server** với variables `job`, `instance` và `environment/cluster` nếu labels thật sự có:

| Panel | Biểu thức | Đơn vị / cách đọc |
|---|---|---|
| Head series | `prometheus_tsdb_head_series` | series |
| Đỉnh Head series 1h | `max_over_time(prometheus_tsdb_head_series[1h])` | series |
| Samples appended/s | `sum by(job,instance)(rate(prometheus_tsdb_head_samples_appended_total[5m]))` | samples/s |
| Samples/s theo type | `sum by(job,instance,type)(rate(prometheus_tsdb_head_samples_appended_total[5m]))` | float/hist samples/s nếu nhãn tồn tại |
| Created series/s | `rate(prometheus_tsdb_head_series_created_total[5m])` | series/s |
| Removed series/s | `rate(prometheus_tsdb_head_series_removed_total[5m])` | series/s |
| RSS | `process_resident_memory_bytes` | bytes (hiển thị GiB) |
| Go heap alloc | `go_memstats_heap_alloc_bytes` | bytes |
| Go heap in-use | `go_memstats_heap_inuse_bytes` | bytes |
| Head chunks | `prometheus_tsdb_head_chunks` | chunks |
| Native histogram series | `prometheus_tsdb_head_native_histogram_series` | series, tùy version |
| Target scrape size | `scrape_samples_post_metric_relabeling` | samples/scrape |
| Target success | `up` | 1/0, kiểm tra expected inventory |
| Prometheus CPU | `rate(process_cpu_seconds_total[5m])` | CPU seconds/s, không phải CPU% nếu chưa chuẩn hóa |
| Container memory | `container_memory_working_set_bytes` | bytes, xác nhận target labels/identity |

### 19.1. Căn nhãn ở các panel

Ví dụ Prometheus Server tự scrape `/metrics` bằng `job="prometheus"`, nhưng `scrape_samples_post_metric_relabeling{job="checkout"}` thuộc **targets ứng dụng**. Không để Grafana variable `job` lọc mọi panel cùng lúc mà vô tình ẩn panel TSDB khi chọn job ứng dụng. Thiết kế variables rõ:

- `prometheus_instance`: Server nào đang được xem.
- `target_job`: Job ứng dụng nào là nguồn ingest.
- `target_instance`: Target nguồn nào tăng series/scrape.

**Dùng time range chung** khi so đỉnh RSS, Head series và append rate. Không so max RSS trong 7 ngày với giá trị Head series tại 5 phút hiện tại rồi suy quan hệ tuyến tính.

### 19.2. Bổ sung annotations theo sự kiện

Nếu dùng Grafana, gắn các mốc:

- Deploy version ứng dụng/exporter có thay đổi metric labels.
- Thay scrape config hoặc metric relabeling.
- Bật native histogram.
- Thêm recording rules hoặc Grafana dashboard nặng.
- Restart Prometheus, cập nhật Go/runtime, thay memory limit.

Những mốc đó giúp phân biệt regression bởi rollout với biến động workload hợp lệ.

## 20. Alerting có điều kiện: series, throughput và memory

**Không có một ngưỡng series hoặc RAM chung cho mọi Prometheus.** Một server ingest 1 triệu series với cấu hình phù hợp có thể chạy ổn định; một server giới hạn RAM thấp có thể OOM ở mức nhỏ hơn nhiều. Ví dụ thresholds sau **chỉ để luyện cách xây rule**, phải thay theo baseline, số replica, SLO và hạn mức tài nguyên.

### 20.1. Đột biến Head series so với hai giờ trước

```yaml
groups:
  - name: prometheus-capacity-signals
    interval: 1m
    rules:
      - alert: PrometheusHeadSeriesGrowthUnexpected
        expr: |
          prometheus_tsdb_head_series{job="prometheus"}
            >
          1.5 * (
            prometheus_tsdb_head_series{job="prometheus"} offset 2h
          )
        for: 20m
        labels:
          severity: warning
        annotations:
          summary: "Head series tăng bất thường tại {{ $labels.instance }}"
          description: "Head series hiện tại cao hơn 1,5 lần so với 2 giờ trước."
```

Biểu thức so cùng **labelset** với mẫu cũ (`offset 2h`), không so series count của Server A với B. Nếu hai giờ trước không có dữ liệu, rule có thể **không trả kết quả**, vì thế cần giám sát `up` và inventory; không diễn giải empty = bình thường.

### 20.2. Sample append rate tăng so với baseline

```yaml
groups:
  - name: prometheus-ingestion-signals
    rules:
      - alert: PrometheusSampleIngestionSpike
        expr: |
          (
            sum by (job, instance) (
              rate(
                prometheus_tsdb_head_samples_appended_total{
                  job="prometheus"
                }[5m]
              )
            )
            >
            1.8 *
            sum by (job, instance) (
              rate(
                prometheus_tsdb_head_samples_appended_total{
                  job="prometheus"
                }[5m] offset 1h
              )
            )
          )
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Tốc độ append samples tăng trên {{ $labels.instance }}"
          description: "Samples/s vượt 1,8 lần baseline trước đó một giờ."
```

Chú ý `offset 1h` nằm **sau range selector** `[5m]` trong mỗi thành phần `rate(...)`. Với Counter, áp `rate` trước khi `sum` để xử lý reset từng series. Rule sẽ **không đủ dữ liệu** khi Prometheus vừa khởi động/chưa có một giờ lịch sử. Không nên dùng làm cảnh báo duy nhất cho ingress bất thường.

### 20.3. RSS cao kéo dài

```yaml
groups:
  - name: prometheus-memory-signals
    rules:
      - alert: PrometheusProcessResidentMemoryHigh
        expr: |
          process_resident_memory_bytes{job="prometheus"}
            > 8 * 1024 * 1024 * 1024
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "RSS của {{ $labels.instance }} vượt ngưỡng minh họa 8 GiB"
          description: "Đối chiếu cgroup memory limit, Head series, churn và query concurrency."
```

**Ngưỡng 8 GiB hoàn toàn là ví dụ.** Trong production, ưu tiên phần trăm sử dụng **đúng memory limit của container/pod** từ một exporter đáng tin. Chỉ số RSS process cũng không trực tiếp bằng working set cgroup.

### 20.4. Cảnh báo mất metric và scrape coverage riêng

```promql
up{job="prometheus"} == 0
```

Giá trị `up=0` phát hiện scrape target còn được discover nhưng lần scrape thất bại. Khi target biến mất hẳn khỏi discovery, `up` có thể **không còn series**, nên cần một nguồn expected inventory/blackbox check độc lập. Nếu Prometheus tự dừng, nó **không thể tự đánh giá alert** của mình; cần một nguồn giám sát bên ngoài cho hệ giám sát cốt lõi.

**Khuyến nghị:** kết hợp alert theo tài nguyên và alert mất coverage; chỉ số vượt ngưỡng mà scrape thất bại có thể không fire vì query rỗng.

## 21. Phân biệt biến động bình thường và sự cố

Sự thay đổi các metrics không phải lúc nào cũng xấu:

| Sự kiện | Head series | Samples/s | RAM | Cách diễn giải |
|---|---|---|---|---|
| Thêm 10 targets scrape đều | Có thể tăng | Thường tăng | Có thể tăng | Mở rộng phạm vi giám sát hợp lệ |
| Tăng scrape interval 15s → 60s | Gần ổn định | Có thể giảm khoảng 4x | Có thể thay đổi ít | Trade-off độ phân giải và throughput |
| Rollout pod mới thay pod cũ | Tăng tạm hoặc dao động | Có thể ổn định | Có thể tăng tạm | Series churn do labels thay |
| Bật label request_id | Tăng/churn mạnh | Có thể thay đổi nhẹ | Rủi ro tăng mạnh | Cardinality lỗi từ instrumentation |
| Bật thêm recording rule theo job | Tăng một ít | Tăng theo eval rate | Có thể tăng nhẹ | Chi phí đổi lấy query speed |
| Thêm recording rule theo raw URL | Có thể tăng mạnh | Có thể tăng | Có thể tăng mạnh | Cần review group labels |
| Native histogram rollout | Có thể giảm số series | Số samples không phản ánh bytes | Có thể thay đổi | Đo thêm buckets/encoding cost |
| Mở dashboard query 30 ngày | Ổn định | Ổn định | Có thể tăng mạnh | Query allocation/mmap, không phải ingest |
| Remote write backend chậm | Thường ổn định | Local append có thể ổn định | Có thể tăng theo queues | Điều tra queue/buffer/lag riêng |
| Prometheus restart | Chỉ số có thể dao động | Counter reset | RAM giảm/tăng theo replay | Phân tích restart/WAL replay |

**Yêu cầu trước khi kết luận:** xem thời điểm deploy/config change, traffic thật, chất lượng scrape, OOM events và log runtime cùng các đồ thị.

## 22. Runbook A — RSS tăng, Head series tăng, samples/s không đổi

**Triệu chứng điển hình:** bộ nhớ process tăng từ 3 GiB → 5 GiB, Head series tăng từ 100.000 → 220.000, appends vẫn 5.000 samples/s.

1. **Xác nhận cùng Server:** `job,instance` của RSS và Head series phải cùng một Prometheus, không trộn HA replicas.
2. **Kiểm tra thời điểm:** có rollout, exporter update, rule mới hoặc relabeling thay đổi?
3. **So tốc độ churn:** `rate(prometheus_tsdb_head_series_created_total[5m])` và `removed_total` có tăng không?
4. **Xem API cardinality:** `/api/v1/status/tsdb?limit=20` để tìm metric names, label names/value pairs lớn.
5. **Khoanh vùng nguồn:** xem `scrape_samples_post_metric_relabeling`/`scrape_series_added` theo target; đối chiếu những series có labels mới.
6. **Xem nhãn động:** request ID, raw route, endpoint path, user ID, build timestamp, session ID, queue/task name động.
7. **Kiểm tra memory:** `go_memstats_heap_alloc_bytes` có tăng cùng RSS không? Có mmap/query load hay native histograms khác không?
8. **Sửa tại nguồn:** chuẩn hóa labels trong instrumentation, bỏ chiều thừa hoặc giảm cardinality có chủ đích.
9. **Xác minh sau sửa:** đừng kỳ vọng RSS giảm ngay vì Head/WAL/chunks/Go allocator cần thời gian dọn.
10. **Ghi nhận:** biểu đồ trước/sau, số series mới, samples/s, RSS và tác động tới dashboards/alerts.

**Tránh phản xạ:** chỉ tăng RAM limit mà không xử lý nhãn không giới hạn. Tăng memory có thể trì hoãn OOM nhưng không ngăn số series tiếp tục phát triển theo traffic.

## 23. Runbook B — samples/s tăng nhưng Head series gần như không đổi

**Ví dụ:** Head series từ 120.000 → 123.000; appends từ 4.000 → 8.000 samples/s; RSS tăng nhẹ.

1. Kiểm tra scrape interval có đổi từ **30s → 15s** hoặc số lần scrape tăng do duplicate jobs.
2. Kiểm tra các targets mới và samples/scrape trước/sau.
3. Đối chiếu `up` để biết scrape thành công; thiếu dữ liệu không thể chỉ suy từ samples/s thấp.
4. Kiểm tra recording rules mới, interval đánh giá mới hoặc metric outputs mới.
5. Kiểm tra native histogram migration: cùng sample rate nhưng chi phí mỗi sample có thể khác.
6. Xem CPU ingest/WAL disk I/O, scrape duration và TSDB compaction.
7. Nếu ingest vượt ngân sách, đánh giá tăng scrape interval **có điều kiện** và loại metrics không cần thiết.
8. Nếu throughput tăng hợp lệ, sizing CPU/WAL/disk/RAM lại theo baseline mới, không tự coi là bug.

**Không kết luận:** samples/s tăng x2 ⇒ RSS chắc chắn x2. Đó là hai phép đo khác và phụ thuộc workload.

## 24. Runbook C — RAM tăng nhưng cả series và samples/s đều ổn định

**Đây là dấu hiệu rất quan trọng**, vì chỉ nhìn ingest dễ bỏ sót:

1. Xác định RAM nào tăng: process RSS, Go heap allocated, heap in-use hay container working set?
2. Kiểm tra có đợt query_range 7–30 ngày, subqueries, join nhiều labelsets, Grafana panels tăng hay không.
3. Xem query engine stats/logs, concurrent queries và query timeout/resource limit.
4. Kiểm tra remote write queue backlog và network tới remote storage nếu có.
5. Xem GC/Go allocator/heap profile theo quy trình được phép, không chạy profiling nặng vô điều kiện trong production.
6. Xem mmap/file cache, page residency, TSDB compaction/replay, OOM/restarts nếu workload có thay đổi.
7. Nếu chỉ working set container tăng nhưng RSS không đổi, xem file cache/cgroup accounting và các tiến trình khác.
8. Thu thập dữ liệu **trước khi restart**, nếu an toàn; restart có thể che triệu chứng tạm thời và làm WAL replay tạo tải mới.
9. Khi đã xác định nguồn, tối ưu query/queue/retention/TSDB hoặc application control tương ứng.

**Không kết luận “memory leak trong Head” chỉ vì RSS tăng** khi Head series và samples/s không tăng.

## 25. Runbook D — Head series và samples/s đồng loạt giảm

Chỉ số giảm có thể là tối ưu thành công **hoặc mất quan sát**.

| Khả năng | Tín hiệu bổ sung |
|---|---|
| Scrape targets biến mất khỏi discovery | Target list/expected inventory giảm, `up` series biến mất |
| Exporter lỗi scrape | `up=0`, scrape duration/HTTP errors |
| Metric relabeling mới drop nhiều samples | `scrape_samples_post_metric_relabeling` giảm so với `scrape_samples_scraped` |
| `sample_limit` bị vượt | Scrape bị đánh dấu thất bại, không chỉ cắt bớt samples |
| Tăng `scrape_interval` | Samples/s giảm, series có thể vẫn tồn tại trong Head |
| Tắt recording rule | Series output mới ngừng append, sau đó Head series giảm theo lifecycle |
| Giảm cardinality có chủ đích | Created/churn giảm, series count giảm sau một khoảng |
| Prometheus vừa restart | Các Counters reset, Head/replay thay đổi; xem logs và `process_start_time_seconds` |

**Không đóng sự cố chỉ vì memory giảm**. Nếu service metrics cần cho alert bị mất do relabeling/timeout, Prometheus có thể dùng ít RAM hơn nhưng độ tin cậy giám sát đã kém đi.

## 26. Các thao tác giảm tải: lựa chọn theo nguyên nhân

| Biện pháp | Chủ yếu tác động | Trade-off |
|---|---|---|
| Chuẩn hóa route thành template | Series count/churn | Mất phân biệt từng raw URL — thường là chủ đích đúng |
| Bỏ `request_id`/`user_id` khỏi labels | Series count/churn/index RAM | Dùng logs/traces cho truy vết chi tiết |
| Lọc metrics không cần thiết trước ingest | Samples/s và series count | Có thể mất quan sát; cần review SLO/alerts |
| Tăng scrape interval có kiểm soát | Samples/s, network/WAL | Kém độ phân giải; rate có thể thiếu mẫu |
| Giảm số target duplicate | Series count và samples/s | Phải bảo đảm HA/discovery đúng |
| Cấu hình `sample_limit` | Ngăn scrape quá lớn | **Có thể fail cả scrape**, tạo lỗ quan sát |
| Tối ưu query range/step/regex | Query RAM/CPU | Có thể mất chi tiết hoặc đổi ý nghĩa query |
| Giảm query concurrency/budget | Peak query RAM | Latency của người dùng có thể tăng |
| Recording rules aggregation đúng nhóm | Query CPU khi dùng lặp lại | Thêm stored series/samples, evaluation cost |
| Điều chỉnh remote write queue | Buffers/throughput network | Có thể tăng lag/drop theo chính sách khi nghẽn |
| Mở rộng CPU/RAM | Năng lực phục vụ | Không giải quyết labels vô hạn |
| Phân chia scrape jobs giữa servers | Head/ingest mỗi Server | Vận hành phức tạp, dedup/query layer riêng |
| Điều chỉnh retention | Disk và phạm vi query lịch sử | Không phải cách trực tiếp giảm RAM Head |

### 26.1. Phân biệt `metric_relabel_configs` và `write_relabel_configs`

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: [checkout-a:8080]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
```

Ví dụ chỉ bỏ một nhóm metrics `debug_*` **trước local TSDB ingest**; nếu nhóm này cần cho dashboards/alerts thì không phù hợp. Mỗi filter phải có danh sách allow/drop được review và theo dõi `scrape_samples_post_metric_relabeling` sau triển khai.

`write_relabel_configs` trên `remote_write` chỉ chọn samples gửi đi remote backend, **không tự giảm local TSDB samples/s** của Server mode. Không dùng nó để mong giảm `prometheus_tsdb_head_series`.

### 26.2. Không quên metrics tự sinh

Ngay cả khi metric relabeling drop nhiều metrics của exporter, Prometheus vẫn tự tạo một số series scrape như `up` và `scrape_duration_seconds`; bạn không thể xem `scrape_samples_post_metric_relabeling=0` rồi kết luận local ingest từ target tuyệt đối bằng 0. Ngoài ra recording rules có thể append samples độc lập.

## 27. Capacity planning cho RAM: đo độ nhạy trên workload thực

**Không lấy disk bytes/sample làm RAM bytes/series**. Thay vào đó:

1. Chọn cấu hình Prometheus, Go runtime, retention, số target, query load, memory limit giống production dự kiến.
2. Đo baseline Head series `S0`, append rate `R0`, process RSS `M0` và peak container memory trong một cửa sổ đủ dài.
3. Tăng workload **có kiểm soát** trên môi trường staging/lab; ví dụ thêm 20% labelsets thực tế, giữ query/ingest patterns ổn định khi có thể.
4. Đo Head series `S1`, sample rate `R1`, RSS `M1`, số series mới/xóa, histogram types, CPU/GC.
5. Ước lượng độ nhạy quan sát `(M1-M0)/(S1-S0)` **chỉ trong dải thử và điều kiện đã kiểm soát**.
6. Thử thay scrape interval để khảo sát thay đổi `R` khi `S` gần ổn định.
7. Thử query concurrency đại diện riêng để đo peak RSS ngoài ingest.
8. Cộng headroom cho deployment churn, compaction, WAL replay, remote write backlog và các truy vấn đắt.
9. Đặt ngưỡng cảnh báo theo **% container limit, tốc độ tăng RSS, Head/cardinality và SLO**.
10. Lặp lại benchmark khi nâng Prometheus/Go/JDK exporter hoặc thay histogram type.

### 27.1. Ví dụ độ nhạy **không phải hằng số**

Giả sử lab có:

```text
Baseline:
  Head series = 100.000
  RSS = 1,8 GiB
  Samples/s = 4.000

Sau khi thêm 20.000 series ổn định:
  Head series = 120.000
  RSS = 2,1 GiB
  Samples/s = 4.800
```

Sai lầm là lấy `0,3 GiB / 20.000` rồi công bố “RAM mỗi series chuẩn = khoảng 16 KiB”. Trong phép thử, **samples/s cũng tăng 20%**, cộng với tác động GC/mmap/chunks, nên mức tăng RAM không được quy hoàn toàn cho series metadata.

Muốn ước lượng riêng ảnh hưởng của series count, phải giữ sample rate/type/query load gần như không đổi hoặc xây mô hình nhiều biến. **Không có phép đo đơn giản nào bảo đảm tách hoàn toàn các thành phần runtime**.

## 28. Bài thực hành A — xác minh bộ ba series, samples/s, RAM

### Yêu cầu

Cần một Prometheus Server **lab hoặc read-only endpoint được phép** và quyền chạy PromQL; không cần tạo/đổi scrape config trong production. Khi `job="prometheus"` không khớp self-scrape job thật, thay selector theo nhãn thực đã quan sát.

### Bước 1. Xác nhận server có metric

```promql
up{job="prometheus"}
```

```promql
prometheus_tsdb_head_series{job="prometheus"}
```

```promql
prometheus_tsdb_head_samples_appended_total{job="prometheus"}
```

```promql
process_resident_memory_bytes{job="prometheus"}
```

**Nếu một metric không có**, kiểm tra `/metrics`, version và scrape labels; không tự thay missing thành 0 và không gán lỗi cho TSDB ngay.

### Bước 2. Tính samples/s

```promql
sum by (job, instance) (
  rate(
    prometheus_tsdb_head_samples_appended_total{
      job="prometheus"
    }[5m]
  )
)
```

Chọn một `instance`, lưu ba số liệu tại cùng timestamp:

| Timestamp | Head series | Samples/s | Process RSS (GiB) |
|---|---:|---:|---:|
| T0 | *Đọc từ môi trường* | *Đọc từ môi trường* | *Đọc từ môi trường* |
| T0 + 30 phút | *Đọc lại* | *Đọc lại* | *Đọc lại* |

### Bước 3. Nhận xét

1. `head_series` là Gauge hay Counter? **Gauge**.
2. `head_samples_appended_total` là Gauge hay Counter? **Counter**.
3. Vì sao nên dùng `rate` trên Counter thay vì đọc tổng raw? Counter raw tăng theo tuổi process và reset khi restart.
4. Nếu có hai series `type="float"` và `type="histogram"`, tại sao dùng `sum by(job,instance)`? Để cộng throughput cả hai kiểu cho **cùng** Server.
5. RAM có tăng cùng phần trăm với samples/s không? Quan sát thực tế, **không giả định**.
6. Nếu dữ liệu của một self-scrape target không có, phải kiểm tra gì? `up`, targets, labels, exporter/version.

**Tiêu chí đạt:** ghi rõ đơn vị và phạm vi của từng số. Không dùng số series để trả lời câu hỏi samples/s.

## 29. Bài thực hành B — tính tay và phát hiện giả định sai

Một hệ thống giả lập có:

```text
Scrape job A:
  Series nhận đủ mẫu mỗi scrape: 24.000
  Interval: 15s
Scrape job B:
  Series nhận đủ mẫu mỗi scrape: 36.000
  Interval: 30s
Scrape job C:
  Series nhận đủ mẫu mỗi scrape: 12.000
  Interval: 60s

Recording rules:
  600 series output, evaluate mỗi 60s
```

### Câu hỏi 1: samples/s ước lượng

| Nguồn | Công thức | Kết quả |
|---|---|---:|
| A | 24.000/15 | 1.600 samples/s |
| B | 36.000/30 | 1.200 samples/s |
| C | 12.000/60 | 200 samples/s |
| Recording rules | 600/60 | 10 samples/s |
| **Tổng ước lượng** | 1.600 + 1.200 + 200 + 10 | **3.010 samples/s** |

Giả định **mọi scrape thành công**, mọi series có một sample/scrape, mọi rule output có một sample mỗi kỳ, không tính các metrics tự sinh, staleness markers, duplicate/rejected samples và samples khác. Vì vậy 3.010 là **ước lượng mô hình**, không phải giá trị Counter appends/s phải khớp chính xác.

### Câu hỏi 2: số series

Từ cấu hình trên, tổng số series **được lấy mẫu đều theo các nguồn liệt kê** có thể ước tính 24.000 + 36.000 + 12.000 + 600 = **72.600 labelsets**, **nếu** không trùng định danh và tất cả outputs tồn tại.

**Nhưng `prometheus_tsdb_head_series` có nhất thiết bằng 72.600 không?** Không. TSDB còn có metrics tự sinh, stale/previous targets, rule outputs không tồn tại ở tất cả kỳ, duplicate labelsets hoặc Head lifecycle. Đừng biến phép tính hợp lý thành một assertion chính xác cho Head.

### Câu hỏi 3: giảm samples/s

Nếu chỉ đổi job B từ 30s thành 60s:

```text
Sample rate B mới = 36.000/60 = 600 samples/s
Tổng mới ≈ 1.600 + 600 + 200 + 10 = 2.410 samples/s
Mức giảm ≈ 600 samples/s ≈ 19,9%
```

Không kết luận Head series giảm 19,9% hoặc RAM giảm 19,9%. Nhãn của job B không đổi, nhưng dữ liệu thưa hơn và có thể ảnh hưởng độ nhạy alerts.

### Câu hỏi 4: tăng cardinality nhưng không đổi sample rate

Nếu job A đổi labels để tạo 48.000 series nhưng mỗi series mới chỉ nhận sample trong **một nửa số lần scrape trung bình** (giả định), throughput có thể vẫn gần 1.600 samples/s. Tuy nhiên metadata/churn và memory pressure có thể tăng. Điều này cho thấy **samples/s không xác định duy nhất cardinality**.

## 30. Bài thực hành C — tìm nguồn cardinality bất thường bằng API

### Bối cảnh

Sau release mới, Head series tăng 100.000 → 230.000 trong 20 phút; samples/s chỉ tăng 8%, RSS tăng 45%.

### Bước 1: đo series churn

```promql
rate(
  prometheus_tsdb_head_series_created_total[5m]
)
```

```promql
rate(
  prometheus_tsdb_head_series_removed_total[5m]
)
```

Nếu created tăng rất cao còn removed trễ, Head count có thể phình ra tạm. Nếu cả hai cao, có churn liên tục. Cần nhìn labels để biết nguồn.

### Bước 2: xem TSDB status

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/status/tsdb' \
  --data-urlencode 'limit=20'
```

Tìm `seriesCountByMetricName` và `labelValueCountByLabelName`. Nếu label `route` có từ 40 giá trị lên 50.000, xác minh exporter mới có dùng raw URL thay route template không. **Không nhìn tổng memoryInBytesByLabelName rồi suy ra exact RAM**.

### Bước 3: xem target nguồn

```promql
topk(
  10,
  scrape_samples_post_metric_relabeling
)
```

```promql
topk(
  10,
  scrape_series_added
)
```

Chú ý `scrape_series_added` là **Gauge cho lần scrape**, không phải Counter “created series in TSDB” tính liên tục. Nó giúp tìm targets tạo series mới tại các lần scrape gần nhất; không dùng `rate(scrape_series_added[5m])` như tốc độ tạo series chắc chắn.

### Bước 4: kiểm tra một metric cụ thể

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  --data-urlencode 'start=2026-12-06T08:00:00Z' \
  --data-urlencode 'end=2026-12-06T09:00:00Z'
```

**Thận trọng:** `/api/v1/series` có thể trả một lượng labels lớn. Chỉ chạy selector hẹp/time range ngắn trên môi trường cho phép; có thể dùng một bản staging hoặc chọn metric nhỏ để kiểm tra pattern nhãn.

### Bước 5: kết luận

Đề xuất tối đa hai hướng:

- Sửa instrumentation để `route` dùng template như `/orders/{id}`, loại request/user IDs động.
- Nếu một metric `debug_*` không cần cho SLO/alerts, dùng `metric_relabel_configs` drop có review và giám sát trước/sau.

Không áp chính sách drop hàng loạt lên production nếu chưa biết dashboards/alerts nào đang dùng metric. Sau sửa, đo lại **created/s, Head series, append rate, RSS** và so cùng mức traffic.

## 31. Bài thực hành D — phân tích memory theo các kịch bản

### Kịch bản A: Head series tăng

```text
Head series:        100.000 → 200.000
Appended samples/s: 4.000 → 4.200
Go heap alloc:      1,2 GiB → 2,1 GiB
RSS:                2,6 GiB → 4,0 GiB
```

**Giả thuyết hợp lý:** metric labels mới/high cardinality, nhất là nếu created series/s tăng; kiểm tra TSDB status, label values và deploy. **Không kết luận chắc chắn** tất cả RSS mới thuộc Head vì còn query/GC/mmap.

### Kịch bản B: throughput tăng

```text
Head series:        120.000 → 121.000
Appended samples/s: 4.000 → 8.000
Go heap alloc:      1,2 GiB → 1,3 GiB
RSS:                2,5 GiB → 2,7 GiB
```

**Giả thuyết hợp lý:** scrape interval rút ngắn hoặc output samples trên các series hiện có tăng. Đây là phản ví dụ rõ: **samples/s tăng 2x nhưng RSS chỉ tăng 8%** (trên số liệu minh họa); không có hệ số nhân RAM cố định.

### Kịch bản C: truy vấn tiêu bộ nhớ

```text
Head series:        120.000 → 120.500
Appended samples/s: 4.100 → 4.080
Go heap alloc:      1,3 GiB → 3,0 GiB
RSS:                2,5 GiB → 5,2 GiB
Sự kiện: dashboard query_range 30 ngày, 20 panels × nhiều users
```

**Giả thuyết hợp lý:** query engine allocations/concurrency; xem query stats/logs, không chỉnh labels/ingestion trước. Nhưng vẫn cần kiểm tra remote write, compaction và Go runtime để xác minh.

### Kịch bản D: RSS giảm nhưng monitoring hỏng

```text
Head series:        300.000 → 100.000
Appended samples/s: 8.000 → 2.000
RSS:                6,0 GiB → 3,0 GiB
up{job="checkout"}: một số targets 0 hoặc biến mất
```

**Không coi đây là tối ưu thành công.** Kiểm tra targets, scrape timeout/sample_limit, discovery và metric relabeling. RAM giảm có thể do Prometheus **không còn thu đủ metrics**.

### Bảng nộp kết quả

| Kịch bản | Giả thuyết đầu tiên | Bằng chứng cần thêm | Điều không được suy |
|---|---|---|---|
| A | High cardinality | TSDB status + churn + labels | RSS tăng hoàn toàn do Head |
| B | Scrape interval / ingestion thay đổi | Job configs + per-target samples | RSS phải tăng 2x |
| C | Query memory | Query stats/concurrency/logs | TSDB ingest gây leak |
| D | Missing coverage | Targets + up + relabeling | RAM thấp nghĩa là tốt |

## 32. Bảng xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| `prometheus_tsdb_head_series` tăng nhanh | Labels động, targets mới, recording rules, churn | Xem TSDB stats và series created/removed |
| Head series đứng yên nhưng RSS tăng | Query allocations, Go GC, mmap, remote write buffers | So Go heap vs RSS, query logs, queues |
| Appended samples/s rỗng | Thiếu metric, selector sai, chưa đủ Counter samples | Xem `/metrics`, `up`, cửa sổ `rate` |
| `rate(head_series[5m])` trông lạ | Dùng `rate` trên Gauge | Dùng `delta`/`deriv` cho trend hoặc Counters created/removed |
| `rate(scrape_samples_scraped[5m])` âm/dương | Áp Counter rate lên Gauge của lần scrape | So Gauge trực tiếp và scrape interval |
| Samples/s tăng nhưng series không tăng | Scrape interval ngắn hơn, recording rules | Xem config và append breakdown |
| Series giảm nhưng alert biến mất | Targets down/discovery drop/metric relabel | Kiểm tra coverage, không coi giảm RAM là thành công |
| `sample_limit` khiến up=0 | Scrape vượt sample limit | Sửa instrumentation/relabeling hoặc ngưỡng có baseline |
| RSS vượt container limit khi Go heap thấp | mmap/native/file cache/other process accounting | Xem cgroup metrics và process breakdown |
| Go heap alloc tăng sau restart | Replay/head rebuild/GC chưa ổn định | Theo dõi theo thời gian, logs/replay |
| Series created/s tăng do pod rollout | Labels theo pod thay đổi hợp lệ | So release events, đo ổn định sau rollout |
| Series created/s cao lâu dài | Raw request ID/URL, ephemeral labels | Sửa instrumentation, giới hạn cardinality |
| Histogram series giảm nhưng RAM không giảm | Native hist sample lớn hơn float | Xem sample types/buckets, memory thực |
| Query OOM dù ingestion thấp | Range/query concurrency cao | Tối ưu PromQL, step, selectors, budgets |
| Disk tăng dù RAM ổn | Sample rate/retention/WAL/compaction | Dự toán disk riêng, không xóa WAL |
| CPU tăng cùng samples/s | Nhiều append/scrapes/serialization | Xem CPU, scrape interval, exporter behavior |
| Hai HA replicas có 500K series mỗi cái | Trùng targets được scrape bởi hai servers | Không cộng thành 1M unique nếu có dedup |
| `/api/v1/status/tsdb` chậm | Head lớn, API thống kê tốn tài nguyên | Gọi có điều kiện, không poll dày |
| RSS giảm rất chậm sau fix labels | Head/chunks/Go allocator/GC lifecycle | Đo qua compaction và dài hạn, tránh restart tùy tiện |
| Rate bị spike sau reset | Counter reset, cửa sổ chưa đủ dữ liệu | Dùng `rate` đúng, xem raw values/timestamps |

## 33. Câu hỏi kiểm tra kiến thức

1. **Head series là loại metric gì?** Gauge.
2. **Appended samples total là loại metric gì?** Counter.
3. **Mẫu/giây tính thế nào từ Counter?** `rate(prometheus_tsdb_head_samples_appended_total[5m])` rồi tổng theo labels cần thiết.
4. **`scrape_samples_scraped` có phải Counter không?** Không, Gauge cho lần scrape gần nhất.
5. **`count(up)` có bằng Head series count không?** Không, nó đếm các series `up` đang thấy, không phải mọi metric.
6. **Tăng scrape interval từ 15s lên 30s tác động gì?** Có thể giảm samples/s gần một nửa nếu mọi điều kiện khác giữ nguyên.
7. **Số series có chắc giảm khi interval tăng?** Không; định danh labels vẫn thế.
8. **Thêm label `request_id` có thể gây gì?** Cardinality/churn cao, index/Head/WAL overhead tăng.
9. **Tại sao appends/s ổn định mà RAM có thể tăng?** Query, buffers, Go heap/GC, mmap, churn/labels.
10. **`process_resident_memory_bytes` có bằng Go heap alloc?** Không.
11. **Container working set có bằng process RSS?** Không nhất thiết.
12. **Series created và removed cùng cao, Head series ổn định nói lên điều gì?** Churn cao, net change nhỏ.
13. **Một histogram sample có chi phí bằng float sample không?** Không thể mặc định.
14. **`memoryInBytesByLabelName` trong TSDB status có phải RAM chính xác của nhãn?** Không.
15. **`--storage.tsdb.retention.time` giảm có chắc giảm Head RAM ngay?** Không; chủ yếu quyết định vòng đời blocks.
16. **`write_relabel_configs` có làm Head series giảm không?** Không tự giảm; nó lọc đường remote write.
17. **`metric_relabel_configs` có thể giúp giảm local ingest không?** Có, nhưng phải review mức mất thông tin.
18. **Vượt `sample_limit` thì Prometheus chỉ giữ đúng N samples đầu tiên?** Không; cả scrape có thể bị đánh dấu lỗi.
19. **Giảm RSS sau deploy có đủ kết luận tối ưu tốt?** Không; cần kiểm tra coverage và SLO.
20. **Vì sao không dùng 2 bytes/sample của disk cho RAM?** Disk compression và Head/Go heap/mmap có cấu trúc/chi phí khác.
21. **Hai Prometheus HA replicas mỗi cái có 100K series có chắc 200K unique không?** Không.
22. **Nếu query_range kéo dài mà ingest ổn định, RAM có thể tăng không?** Có, do temporary query allocations.
23. **Để xác định metric family cardinality cao nên xem ở đâu?** `/api/v1/status/tsdb` và các API metadata/`promtool tsdb analyze` trên snapshot.
24. **Một series stale có thể vẫn thuộc Head không?** Có thể, tùy Head lifecycle và thời điểm.
25. **Khi RAM chạm ngưỡng, sửa bước nào trước?** Xác minh nguồn qua RSS/heap/head/samples/churn/query/coverage rồi mới chọn biện pháp.

## 34. Checklist đưa dashboard hiệu năng vào production

| Hạng mục | Tiêu chí đạt |
|---|---|
| Nguồn dữ liệu | Prometheus Server tự xuất metrics và được scrape đáng tin |
| Labels server | `job,instance` phân biệt từng Prometheus Server/replica |
| Head | Panel `prometheus_tsdb_head_series`, baseline và peak có ý nghĩa |
| Ingestion | `rate(head_samples_appended_total[5m])`, tổng theo type khi có |
| Sample type | Xác nhận float/native histogram và schema labels theo version |
| Scrape | `scrape_samples_scraped` và `post_metric_relabeling` theo target |
| Coverage | `up`, expected inventory, kiểm tra missing targets/metrics |
| Churn | Created/removed rate, rollback/deploy markers |
| Process RAM | RSS bytes và GiB, không nhầm Go heap |
| Go runtime | Heap alloc/inuse/sys khi metric tồn tại |
| Container RAM | Cgroup memory và limit, correct pod/container selector |
| Query memory | Concurrency, query durations, max-samples/errors |
| Remote write | Queue/backlog/latency khi có backend từ xa |
| Cardinality | TSDB status theo metric/label-value, xem dynamic labels |
| Scrape policy | `scrape_interval`/`sample_limit` được review, không che metrics quan trọng |
| Recording rules | Có kiểm soát output cardinality và chi phí evaluation |
| Histograms | So classic/native theo series/sample-size/bucket count |
| Disk | Dự toán retention/WAL/blocks tách khỏi RAM budget |
| Alerts | Ngưỡng theo baseline và memory limit, có `for`, missing-data path |
| Capacity | Có headroom cho rollout, queries, replay, GC và mmap |
| Validation | Có diễn tập bốn kịch bản A–D và kết quả từ hệ thật |
| Change management | Có bản ghi trước/sau khi thay instrumentation/relabel/interval |
| Security | Không đưa ID nhạy cảm vào label, kiểm soát truy cập metadata API |

## 35. Tài liệu tham khảo chính thức

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): Head/WAL/blocks, retention, công thức disk samples × bytes/sample và giới hạn local storage.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): series identity qua metric name/labels và samples theo thời gian.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `up`, `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, `scrape_series_added`.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): quản lý nhãn và cardinality để tránh overhead RAM/CPU/disk.
- [Prometheus — HTTP API, TSDB stats](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-stats): `/api/v1/status/tsdb` và ý nghĩa thống kê label values/cardinality.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `delta`, `deriv`, `max_over_time`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `sample_limit`, `metric_relabel_configs` và `write_relabel_configs`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): các series mới do rule evaluation và nguyên tắc nhóm nhãn.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): biểu thức điều kiện, `for` và labels/annotations.
- [Prometheus — PromQL HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query endpoints, metadata APIs và thống kê.
- [Prometheus — Query log](https://prometheus.io/docs/guides/query-log/): điều tra expensive PromQL queries và chú ý overhead/riêng tư.
- [Prometheus — TSDB Head metrics source](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go): tên và ý nghĩa những counters/gauges được TSDB Head export theo source version.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): histogram samples/buckets và chi phí riêng so với float samples.
- [Go Prometheus exporter metrics](https://pkg.go.dev/github.com/prometheus/client_golang/prometheus/collectors): Go runtime và process collector metrics theo phiên bản client.

**Ghi nhớ:** **Head series** đo số labelsets Head đang quản lý; **appended samples/s** đo tốc độ dữ liệu được ghi vào TSDB; **process RSS/Go heap/container memory** đo những phạm vi bộ nhớ khác nhau. Không có hệ số nhân phổ quát từ series hoặc samples/s sang RAM. Để chẩn đoán chính xác cần quan sát **cả ba trục**, bổ sung **series churn, scrape coverage, native histogram types, query/remote-write workload**, đo trên **cùng Prometheus Server và cùng khoảng thời gian**, rồi mới quyết định điều chỉnh metric labels, scrape interval, queries hoặc tài nguyên.
