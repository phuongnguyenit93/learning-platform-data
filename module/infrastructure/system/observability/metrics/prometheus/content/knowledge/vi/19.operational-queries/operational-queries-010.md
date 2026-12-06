# Kiểm tra đơn vị, nhãn, cửa sổ và dữ liệu đối chứng của từng truy vấn

## Mục tiêu bài học

Trong chương **Truy vấn vận hành** của module **OBSERVABILITY_METRICS_PROMETHEUS**, một biểu thức PromQL chạy thành công chưa chắc đã cung cấp số liệu đúng để vận hành. Prometheus có thể trả một giá trị số hợp lệ nhưng đội trực ca vẫn kết luận sai nếu chưa kiểm tra **đơn vị**, **nhãn**, **cửa sổ** và **dữ liệu đối chứng**.

Ví dụ: biểu đồ ghi “95% CPU” nhưng query trả giá trị 0,95 cores; dashboard ghi “5xx 3%” nhưng mẫu số chỉ có một service khác; alert “mất target” không firing vì source series đã biến mất; hoặc p99 tăng nhưng các buckets đã bị tổng hợp sai nhãn `le`. Những lỗi này không nhất thiết tạo **syntax error**.

Sau bài học, bạn có thể:

1. Lập **hợp đồng truy vấn** gồm mục tiêu nghiệp vụ, metric type, đơn vị đầu vào/đầu ra, bộ nhãn, phạm vi target, cửa sổ, bước đánh giá và đối chứng.
2. Kiểm tra phép chuyển đổi bytes/MB/MiB/GiB, giây/mili giây, request Counter thành requests/s, ratio 0–1 thành tỷ lệ phần trăm, CPU core thành % phù hợp mẫu số.
3. Dùng `by`, `without`, `on`, `ignoring` để kiểm soát dimension và tránh vector matching sai, đếm trùng hoặc tổng hợp các nguồn có phạm vi khác nhau.
4. Phân biệt `scrape_interval`, `evaluation_interval`, `[5m]`, query step, dashboard range, `offset`, `@`, lookback và staleness.
5. So sánh query với **nguồn đối chứng độc lập**: metrics gốc, `up`, số sample, exporter HELP/TYPE, access logs, inventory, deployment và báo cáo hệ thống liên quan.
6. Thực hiện quy trình kiểm tra **từ selector gốc → đơn vị → nhãn → cửa sổ → kiểm chứng → đưa vào Grafana/alerting**.
7. Viết và thử query cho throughput, HTTP error ratio, latency histogram, CPU, memory, disk, target health và recording rules.
8. Xử lý đúng **zero, No data, NaN, Inf, series stale** và query trả ít series hơn mong đợi.
9. Thực hành trên Prometheus có sẵn hoặc bằng các biểu thức tự tạo với `vector()`, rồi dùng bảng tiêu chí PASS/FAIL để review query trước production.

**Nguyên tắc xuyên suốt:** Mọi kết quả số từ PromQL phải trả lời được bốn câu hỏi — *đang đo gì, đơn vị nào, gồm những đối tượng nào và trong khoảng thời gian nào?* Sau đó mới hỏi *có bằng chứng độc lập xác nhận không?*

## 1. Vì sao query đúng cú pháp vẫn có thể sai trong vận hành?

Xét bốn biểu thức đều có thể được Prometheus chấp nhận:

```promql
http_requests_total

sum(http_requests_total)

rate(http_requests_total[5m])

sum(rate(http_requests_total[5m]))
```

Chúng cùng bắt đầu từ một Counter nhưng mang ý nghĩa khác nhau:

| Biểu thức | Đơn vị | Phạm vi | Ý nghĩa |
| --- | --- | --- | --- |
| `http_requests_total` | requests tích lũy | Từng series theo labels | Số lần sự kiện kể từ lần Counter bắt đầu/reset |
| `sum(http_requests_total)` | requests tích lũy | Toàn bộ các series được chọn | Tổng các Counter hiện tại, có thể gây hiểu nhầm khi process restart |
| `rate(http_requests_total[5m])` | requests/giây | Từng series | Tốc độ trung bình theo giây trong cửa sổ 5 phút |
| `sum(rate(http_requests_total[5m]))` | requests/giây | Các series được chọn | Tổng tốc độ sau khi từng Counter đã được xử lý reset |

Nếu dashboard đặt tiêu đề “Requests per minute” cho query thứ tư mà không nhân 60, biểu đồ bị **sai đơn vị**. Nếu selector không giới hạn đúng job/service, tổng có thể bao gồm nhiều ứng dụng; đó là **sai phạm vi nhãn**. Nếu tổ chức yêu cầu error rate 30 phút nhưng query dùng `[1m]`, có thể **sai cửa sổ**. Nếu nguồn log ghi 50 requests trong 1 phút nhưng dashboard nói 1.000/s, cần **đối chứng** trước khi kết luận tải thực tăng.

### 1.1. Mô hình kiểm tra bốn tầng

```mermaid
flowchart TD
    A["Câu hỏi vận hành<br/>SLI, capacity, health"] --> B["Tầng 1: Đơn vị<br/>type + phép chuyển đổi"]
    B --> C["Tầng 2: Nhãn<br/>identity + aggregation"]
    C --> D["Tầng 3: Cửa sổ<br/>scrape + query + step"]
    D --> E["Tầng 4: Đối chứng<br/>raw metrics + nguồn độc lập"]
    E --> F{"Dữ liệu hợp lệ?"}
    F -->|Có| G["Grafana / recording rule / alert"]
    F -->|Không| H["Điều tra nguồn, logic hoặc phạm vi"]
    H --> B
```

Không nên đi thẳng từ “query ra số” đến “đưa lên production”. Một thay đổi nhỏ trong instrumentation, tên nhãn, service discovery hay scrape interval có thể làm query **tiếp tục chạy** nhưng âm thầm trả về một tập dữ liệu khác.

### 1.2. Hợp đồng truy vấn ngắn gọn

Mỗi query quan trọng nên được mô tả trong ticket, README dashboard hoặc chú thích recording rule bằng các trường:

| Trường | Ví dụ |
| --- | --- |
| Câu hỏi | Tỷ lệ HTTP 5xx của checkout là bao nhiêu? |
| Tử số | Tốc độ HTTP requests có status 5xx |
| Mẫu số | Tốc độ **toàn bộ** HTTP requests trong cùng phạm vi |
| Metric/type | `http_requests_total` / Counter |
| Đơn vị nguồn | Requests tích lũy |
| Đơn vị output | Ratio 0–1 hoặc percentage 0–100 |
| Nhãn giữ lại | `cluster`, `service` |
| Nhãn lọc | `service="checkout"`, `status=~"5.."` |
| Cửa sổ | 5 phút cho phép `rate` |
| Nhịp scrape | 15 giây, nếu đúng với môi trường hiện tại |
| Query step | 30 giây cho dashboard; rule interval riêng |
| Đối chứng | Access logs, traffic Counter per-instance, `up`, inventory |
| Trường hợp thiếu dữ liệu | Không ghi 0% khi mất metric hoặc không có traffic |
| Owner | Nhóm chịu trách nhiệm instrumentation và alert |

Các tên metric/label trong tài liệu là **ví dụ**, phải đổi theo dữ liệu thật của hệ thống. Không sử dụng một câu PromQL mẫu như hợp đồng SLI đã xác nhận khi chưa kiểm tra HELP/TYPE và nhãn thực tế.

## 2. Bước 0: xác minh metric và sample type trước khi tính toán

Trước khi kiểm tra bốn tầng, cần xác minh **đầu vào tồn tại và mang ngữ nghĩa mong đợi**.

### 2.1. Chạy selector nguyên gốc

```promql
http_requests_total{service="checkout"}

up{job="checkout"}

process_resident_memory_bytes

node_memory_MemAvailable_bytes
```

Mở tab **Table** hoặc API để đọc **nhãn của từng series**. Hãy ghi lại:

- Metric name và labels: `job`, `instance`, `cluster`, `service`, `route`, `status`, `pod`...
- Kiểu dữ liệu có thật: float sample hay native histogram.
- Metric type theo metadata/exposition: Counter, Gauge, Histogram, Summary.
- Khoảng cách thời gian giữa các samples, số instances đang được Prometheus biết.
- Tình trạng target trong **Targets / Service Discovery**.

Nếu input selector rỗng thì đừng bắt đầu bằng `sum(...)` rồi đoán kết quả. Hãy điều tra metric name, labels, relabeling, target và scrape health.

### 2.2. Đối chiếu HELP/TYPE tại nguồn exporter

Phần exposition có thể chứa:

```text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",route="/pay",status="200"} 1028

# HELP checkout_queue_depth Current jobs waiting in queue.
# TYPE checkout_queue_depth gauge
checkout_queue_depth{service="checkout"} 11
```

**Counter** tích lũy và có thể reset sau restart. **Gauge** tăng hoặc giảm. Không áp dụng `rate` cho một Gauge chỉ vì metric có số, và cũng không dùng `count(metric)` để tính tổng request. Với Histogram cần phân biệt classic `_bucket`, `_sum`, `_count` và native histogram samples.

Nếu exporter đã thay đổi tên/hệ metric trong một rollout, queries có thể tiếp tục trả số từ **series cũ hoặc recording rules**. Vì vậy, so sánh với endpoint thực được scrape tại thời điểm kiểm tra.

### 2.3. Instant vector, range vector và scalar

```promql
up                                 # instant vector
up[5m]                             # range vector
count_over_time(up[5m])            # instant vector: số samples trong cửa sổ
vector(1)                          # instant vector, một phần tử
1                                  # scalar
rate(http_requests_total[5m])      # instant vector: requests/giây
```

Một hàm/aggregation có thể yêu cầu kiểu đầu vào cụ thể. Ví dụ `sum(up[5m])` không hợp lệ vì `sum` cần instant vector, trong khi `sum(rate(counter[5m]))` có kiểu phù hợp. `count_over_time(up[5m])` đếm **các samples scrape**, không phải số target. Câu hỏi đúng đòi chọn đúng phép tính.

### 2.4. Kiểm tra hệ thống có nhiều Prometheus/tenants

Hai Prometheus có thể cùng scrape một exporter, hoặc một metric đi qua federation/remote write rồi được query qua Mimir/Thanos. Lúc này phải ghi rõ:

- Prometheus datasource đang truy vấn là nguồn raw, federation hay backend hợp nhất?
- Có nhãn `cluster`/`replica`/`prometheus` để tránh trộn nhiều nguồn?
- Một target có được scrape hai lần với hai labelsets khác nhau?
- Remote read/dedup có thay đổi số lượng samples/series hoặc timestamps không?

Không coi việc có hai bản sao `http_requests_total` là hai lượt request thật. Cardinality và phạm vi từ backend query cũng là một phần hợp đồng nhãn.

## 3. Tầng 1 — Kiểm tra đơn vị và phép chuyển đổi

Đơn vị sai là nguồn lỗi phổ biến vì PromQL không tự ngăn bạn cộng bytes với seconds hoặc đặt một biểu thức ratios lên panel percent.

### 3.1. Bảng đối chiếu các đơn vị hay dùng

| Metric hoặc kết quả | Đơn vị gốc | Chuyển đổi cần thiết |
| --- | --- | --- |
| `process_resident_memory_bytes` | bytes | `/ (1024 * 1024)` → MiB |
| `node_filesystem_size_bytes` | bytes | `/ (1024 ^ 3)` → GiB |
| `http_request_duration_seconds` | giây / mẫu histogram | Giá trị float seconds `* 1000` → milliseconds |
| `rate(http_requests_total[5m])` | requests/giây | `* 60` → requests/phút |
| `increase(http_requests_total[5m])` | requests tăng ước tính trong 5 phút | Không phải requests/giây |
| `rate(process_cpu_seconds_total[5m])` | CPU-seconds/giây, gần tương đương CPU cores dùng | `* 100` → % của **một core**, không mặc nhiên % cả máy |
| `up` | 0 hoặc 1 cho mỗi target | Không phải uptime percentage theo thời gian |
| `errors / requests` | tỷ lệ 0–1 | `* 100` → tỷ lệ phần trăm 0–100 |
| `node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes` | ratio 0–1 | `* 100` nếu cần giá trị phần trăm |

**MB khác MiB:** 1 MB = 1.000.000 bytes, còn 1 MiB = 1.048.576 bytes. GiB dùng lũy thừa 1024, GB dùng lũy thừa 1000. Chọn đúng đơn vị trên trục Grafana.

### 3.2. Kiểm tra công thức bytes → MiB, GiB

```promql
process_resident_memory_bytes / (1024 * 1024)

node_filesystem_avail_bytes{mountpoint="/"} / (1024 ^ 3)
```

Nếu raw value là `2,147,483,648` bytes:

\[
\frac{2\,147\,483\,648}{1024^3} = 2\ \mathrm{GiB}
\]

Vì vậy kết quả 2 là **2 GiB**, không phải 2 bytes và cũng không phải 2 GB thập phân.

**Bẫy ưu tiên phép toán:**

```promql
process_resident_memory_bytes / 1024 * 1024
```

Phép `/` và `*` có cùng ưu tiên, kết hợp từ trái sang phải. Biểu thức về gần raw bytes, **không** đổi sang MiB. Viết ngoặc và kiểm tra bằng một giá trị mẫu tính tay.

### 3.3. Requests/giây khác requests trong cửa sổ

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

kết quả có đơn vị **requests/giây**. Nếu muốn requests/phút:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
) * 60
```

Nếu muốn mức tăng Counter trong một cửa sổ:

```promql
sum by (service) (
  increase(http_requests_total{service="checkout"}[5m])
)
```

`increase` dùng extrapolation giống nguyên tắc rate nên kết quả có thể là số **không nguyên**, mặc dù các event count ở nguồn là số nguyên. Không đòi `increase(...[5m])` luôn bằng đúng số requests của một cửa sổ log đã cắt theo ranh giới thời gian khác.

### 3.4. Ratio, phần trăm và “percentage points”

Đối với HTTP 5xx:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

Đây là **ratio**, ví dụ 0,025 nghĩa là 2,5%.

```promql
100 * (
  sum(rate(http_requests_total{status=~"5.."}[5m]))
  /
  sum(rate(http_requests_total[5m]))
)
```

cho giá trị **2,5** theo đơn vị phần trăm. Trong Grafana, nếu bạn dùng unit **Percent (0.0–1.0)**, hãy đưa vào giá trị ratio 0,025; nếu dùng unit **Percent (0–100)**, đưa vào 2,5. Nếu vừa `*100` trong PromQL vừa chọn loại unit tự nhân 100, panel có thể hiển thị 250% và gây nhầm.

**Percentage point** là chênh lệch hai giá trị phần trăm (ví dụ 2% lên 4% là +2 điểm phần trăm), không phải phép tăng tương đối 100%. Hãy ghi rõ đơn vị trong báo cáo SLO.

### 3.5. CPU: kiểm tra mẫu số và số core

```promql
rate(process_cpu_seconds_total{job="checkout"}[5m])
```

cho **CPU cores trung bình được process sử dụng**, ước lượng từ CPU-seconds/giây. Một process nhiều luồng có thể dùng hơn 1 core, tức kết quả lớn hơn 1.

```promql
rate(process_cpu_seconds_total{job="checkout"}[5m]) * 100
```

có thể hiển thị **% của một CPU core**, nên giá trị 250 có thể là process dùng 2,5 cores. Đừng tự gọi 250% là “CPU host 250%” hoặc lấy 2,5/0,01 thành một trạng thái không hợp lệ.

Muốn tỷ lệ **% tổng logical cores máy**, cần chia cho số cores liên quan và thống nhất phạm vi host/container. Muốn tỷ lệ CPU container so với quota CPU, phải dùng quota/limit của đúng container, tránh so tổng CPU process với quota của một pod khác.

### 3.6. Histogram: tránh chuyển đổi sai với native sample

Với **classic histogram**, các bucket boundaries `le` và sum có đơn vị seconds nếu instrumentation định nghĩa như vậy; muốn trình bày p95 bằng ms:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) * 1000
```

Kết quả `histogram_quantile` là float seconds, nên `*1000` đổi sang milliseconds hợp lý.

Với **native histogram**, phép `native_histogram * 1000` không đơn giản đổi trục duration: nó nhân **bucket populations, count và sum** theo định nghĩa toán tử histogram. Hãy tạo kết quả float phù hợp (chẳng hạn `histogram_avg(rate(...))` hoặc `histogram_quantile(...)`) rồi mới đổi đơn vị.

### 3.7. Kiểm tra đơn vị bằng dữ liệu đối chứng

Dùng một giá trị raw ở đúng timestamp:

- Raw memory `2,147,483,648` bytes → query GiB phải ~2.
- Raw Counter tăng ~300 trong 5 phút đều đặn → tốc độ xấp xỉ 1 request/s; `rate` có thể khác do scrape timing/reset/extrapolation.
- Raw process CPU tăng 75 CPU-seconds trong 30 giây → trung bình ~2,5 cores.
- Raw error ratio 5/200 → 0,025 hoặc 2,5%; không tự suy là 2,5 requests/s.

Bản đối chứng tính tay nên ghi **timestamp, nhãn và cửa sổ** để hai số có thể so được; không lấy sample từ instance A để đối chứng kết quả tổng mọi instances.

## 4. Tầng 2 — Kiểm tra nhãn và phạm vi đối tượng

Labels xác định identity của một time series. Query có thể cho giá trị hợp lý về mặt số học nhưng sai nếu vô tình trộn `cluster`, `tenant`, `namespace`, `service`, `route` hoặc `status`.

### 4.1. Khởi đầu bằng bảng nhãn thực tế

Giả sử input Counter có:

```text
http_requests_total{cluster="prod-a",service="checkout",instance="a",route="/pay",status="200"} 1200
http_requests_total{cluster="prod-a",service="checkout",instance="a",route="/pay",status="500"} 20
http_requests_total{cluster="prod-a",service="checkout",instance="b",route="/pay",status="200"} 800
http_requests_total{cluster="prod-a",service="checkout",instance="b",route="/pay",status="500"} 10
http_requests_total{cluster="prod-b",service="checkout",instance="a",route="/pay",status="200"} 350
```

Chạy những query read-only:

```promql
count(http_requests_total{service="checkout"})

count by (cluster,service) (http_requests_total{service="checkout"})

count by (cluster,service,instance,status) (
  http_requests_total{service="checkout"}
)
```

Dữ liệu mẫu có **5 series** — không phải 5 requests, không phải 5 targets và không phải 5 services. Nhãn `instance="a"` lặp lại giữa hai clusters, nên việc match chỉ theo `instance` sẽ nhầm hai nguồn.

### 4.2. `sum by(...)` chỉ giữ những nhãn được liệt kê

```promql
sum by (cluster, service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Mỗi cặp `(cluster,service)` tạo một series output với tốc độ tổng cộng. Nhãn `instance`/`route`/`status` đã được **gộp**. Khi kiểm tra lỗi theo route, việc bỏ `route` khiến không thể nhận ra route nào tăng traffic.

Nếu muốn giữ route:

```promql
sum by (cluster,service,route) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Nếu muốn tỷ lệ lỗi theo từng route, cả tử và mẫu cần cùng bộ nhãn `cluster,service,route` trước khi chia.

### 4.3. `without(...)` có thể giữ nhãn ngoài ý muốn

```promql
sum without (instance) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Phép này bỏ `instance` nhưng **giữ tất cả nhãn còn lại**, bao gồm `cluster`, `service`, `route`, `status`, và có thể `pod_uid`/`team` mới được thêm. Nó **không tương đương** `sum by(cluster,service)(...)`.

Đối với dashboard/recording rule lâu dài, `by` với danh sách nhãn cần giữ rõ ràng thường giúp hạn chế thay đổi không chủ ý khi instrumentation hoặc discovery thêm nhãn mới.

### 4.4. Phép vector–vector cần matching chính xác

```promql
node_filesystem_avail_bytes{mountpoint="/"}
/
node_filesystem_size_bytes{mountpoint="/"}
```

Nếu hai metrics có **cùng nhãn identity**, phép chia tạo tỷ lệ cho từng filesystem/instance. Nhưng nếu tử mang nhãn `fstype` còn mẫu không có, phép chia có thể không match và trả **vector rỗng**; đây không phải dấu hiệu dung lượng 0.

Có thể chỉ định khóa match phù hợp:

```promql
node_filesystem_avail_bytes{mountpoint="/"}
/
on(job,instance,device,mountpoint)
node_filesystem_size_bytes{mountpoint="/"}
```

**Chỉ dùng sau khi kiểm tra** mỗi phía có đúng một series theo bộ nhãn ấy. Một device/mountpoint có thể xuất hiện ở nhiều namespace/container/cluster. Khi đó phải bổ sung nhãn identity để tránh match sai hoặc báo duplicate-series.

Đừng vô tình dùng `on(instance)` trên một hệ multi-cluster hoặc trên hai metrics có nhiều filesystem cùng instance. Nếu RHS có nhiều series cùng khóa, phép số học có thể báo many-to-many/duplicate match.

### 4.5. `group_left` không sửa dữ liệu sai

Nếu một metric info có nhãn `team` mà traffic rate không có, phép enrich có thể sử dụng:

```promql
sum by (job,instance) (rate(http_requests_total[5m]))
*
on(job,instance) group_left(team)
target_info
```

Điều kiện là `target_info` đúng **một series trên mỗi (job,instance)**, và value phù hợp (thường là 1). Nếu có hai series info cho cùng khóa do target đổi metadata hoặc scrape lặp, join có thể lỗi hoặc nhân sai; cần sửa identity/chất lượng metric nguồn trước. Không dùng `group_left` để che một metric inventory không đáng tin.

### 4.6. Kiểm tra đếm trùng từ HA, federation và relabeling

Với hai Prometheus HA replicas cùng scrape một target, backend query có thể thấy hai bản sao mang nhãn `replica` khác nhau.

Một biểu thức:

```promql
sum by (service) (rate(http_requests_total[5m]))
```

có thể **nhân đôi traffic** nếu backend không deduplicate theo HA replica. Trước khi bỏ nhãn `replica` bằng aggregation, phải hiểu cơ chế dedup của Thanos/Mimir/Grafana Cloud và ranh giới nguồn. “Bỏ label” không tự loại một bản sao cùng dữ liệu; `sum` sẽ cộng cả hai.

Nguồn đối chứng ở đây là **danh sách target scrape**, cấu hình HA và backend query semantics, không chỉ bảng series output.

### 4.7. Tên nhãn không chuẩn hóa tự động

Instrumentation có thể dùng `status`, `code` hoặc `http_response_status_code` cho cùng khái niệm. `{status=~"5.."}` không match metrics có nhãn `code`. PromQL không tự chuyển các label names.

Thực hành:

```promql
count by (status) (http_requests_total{service="checkout"})
count by (code)   (http_requests_total{service="checkout"})
```

Chỉ sử dụng biểu thức phù hợp khi đã xem raw labels. Một query trả toàn bộ rỗng vì tên label sai dễ bị Grafana biến thành “0 errors” nếu có fallback bừa bãi.

## 5. Tầng 3 — Kiểm tra cửa sổ, nhịp thu thập và bước đánh giá

“5 phút” trong một dashboard có thể chỉ **năm phút lịch sử để tính rate**, hoặc “chỉ lấy dữ liệu năm phút gần nhất”, hoặc “mỗi năm phút mới có một điểm vẽ”. Các ý nghĩa đó khác nhau.

### 5.1. Năm loại thời gian cần phân biệt

| Khái niệm | Ví dụ | Ai điều khiển? | Cách hiểu đúng |
| --- | --- | --- | --- |
| `scrape_interval` | 15s | Cấu hình Prometheus job/global | Khoảng dự kiến giữa các lần thu sample |
| Range selector | `[5m]` | Biểu thức PromQL | Lấy samples trong cửa sổ 5 phút trước một thời điểm đánh giá |
| `evaluation_interval` | 30s | Prometheus rule group/global | Nhịp đánh giá recording/alerting rules |
| Query range step | 30s | Grafana/HTTP API caller | Khoảng giữa các thời điểm query được đánh giá khi vẽ series |
| Dashboard time range | Last 6h | Người dùng Grafana | Khoảng các timestamps cần hiển thị |
| Dashboard refresh | 10s | Grafana | Bao lâu tải lại query, **không tạo thêm scrape** |
| `lookback_delta` | Thường 5m theo cấu hình mặc định của Prometheus | Server/instant query override khi hỗ trợ | Tìm sample gần nhất cho instant selector, có xét stale |
| Exemplar/trace retention | Phụ thuộc backend | Storage config | Không phải range selector PromQL |

Ví dụ: `rate(http_requests_total[5m])` trên dashboard “Last 6h”, step 30s. Prometheus đánh giá khoảng **720 lần** cho 6 giờ theo bước 30 giây, mỗi lần đọc một cửa sổ 5 phút lùi từ timestamp ấy. Những cửa sổ **chồng lấp nhau**; không phải sáu giờ được chia thành các khối độc lập dài 5 phút.

### 5.2. Biên range selector và sai số tính tay

Trong Prometheus 3.x hiện hành, range selector dùng khoảng **mở ở biên trái, đóng ở biên phải**. Ở thời điểm `t`, `metric[5m]` lấy samples trong `(t−300s, t]`.

Giả sử scrape đúng:

| Mốc | Timestamp tương đối | Counter value |
| --- | ---: | ---: |
| A | 0s | 100 |
| B | 15s | 115 |
| C | 30s | 130 |
| D | 45s | 145 |
| E | 60s | 160 |

Nếu đánh giá `metric[1m]` tại 60s, sample A ở **đúng biên trái** không được chọn theo quy tắc hiện hành; các samples B–E được chọn. Những bản Prometheus cũ có thể có chi tiết biên khác nhau; tài liệu Prometheus 3.0 migration đã nêu thay đổi này. Không lấy giả định của một bản cũ để đối chứng query trên bản mới.

**Quan trọng:** `rate` còn thực hiện extrapolation tới biên cửa sổ và nhận diện reset; không bắt buộc bằng `(last−first)/60` theo cách tính tay đơn giản. Khi kiểm tra chính xác, cần xem samples thực tế, khoảng thời gian, phiên bản và thuật toán.

### 5.3. Cửa sổ quá ngắn: không đủ hai samples

Với `scrape_interval=15s`:

```promql
rate(http_requests_total[15s])
irate(http_requests_total[15s])
```

thường không đủ hai samples do khoảng truy vấn/căn chỉnh biên và jitter. Không có đủ samples, series có thể **bị loại khỏi output**, không phải tự động trả tốc độ 0.

Kiểm tra:

```promql
count_over_time(http_requests_total{job="checkout"}[1m])
```

Nó cho số samples ở từng series trong 1 phút, **không phải số requests**. Một series có count=1 thì `rate(...[1m])` không ước lượng được tốc độ cho series ấy.

**Hướng chọn range:** cần chứa nhiều samples, thông thường một vài lần scrape interval để chịu được jitter/missed scrapes. Với 15s scrape, thử `[1m]`/`[5m]` tùy câu hỏi; với 60s scrape, `[1m]` có thể không đáng tin.

### 5.4. Cửa sổ dài làm mượt nhưng có độ trễ phản ứng

```promql
rate(http_requests_total[1m])
rate(http_requests_total[5m])
rate(http_requests_total[30m])
```

- `[1m]`: nhạy với biến động ngắn hơn, dễ nhiễu khi traffic ít.
- `[5m]`: thường ổn định hơn cho vận hành và alert.
- `[30m]`: làm mượt dài, có thể che spike và thay đổi sau rollout.

Không có “cửa sổ chuẩn” cho mọi SLI. Lựa chọn phải gắn với câu hỏi: **traffic trend, incident detection, error budget burn-rate hay capacity**.

### 5.5. `rate` và `irate` không hoán đổi chỉ bằng range

```promql
rate(http_requests_total[5m])
irate(http_requests_total[5m])
```

`rate` dùng samples trong khoảng để ước tính tốc độ trung bình/giây, có reset handling và extrapolation. `irate` sử dụng **hai samples cuối** của cửa sổ. Tăng `irate(...[5m])` lên `irate(...[30m])` không tự làm mượt nếu hai samples cuối vẫn giống nhau.

`irate` có thể phù hợp khi xem burst trên Grafana. Theo tài liệu Prometheus, `rate` thường ưu tiên cho **alerts** vì `irate` rung có thể ngắt `for` và tạo false positives/false negatives. Trong query review, luôn ghi rõ ý nghĩa cửa sổ chứ không chỉ suffix `rate5m`.

### 5.6. Query step có thể bỏ lỡ spikes

Giả sử `irate` có đỉnh trong khoảng 15 giây quanh 12:00:45, nhưng Grafana lấy kết quả với `step=2m` và các timestamps không rơi vào khoảng đỉnh. Biểu đồ có thể **không hiển thị spike** dù samples scrape có mặt.

Đây là hiện tượng lấy mẫu thưa của kết quả PromQL (aliasing). Giảm step có thể giúp nhìn biến động ngắn, nhưng **không tạo dữ liệu mới giữa các lần scrape**. Cần cân bằng độ phân giải với chi phí query và số points.

### 5.7. `offset`: so với quá khứ nhưng phải cùng cửa sổ

Ví dụ so tốc độ tuần này với **cùng thời điểm tuần trước**:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)

sum by (service) (
  rate(http_requests_total{service="checkout"}[5m] offset 1w)
)
```

`offset 1w` phải đứng ngay sau **vector/range selector** (ví dụ `metric[5m] offset 1w`), không gắn sau `sum(...)` tùy tiện. Tất cả các tính toán sẽ xét cửa sổ tương ứng ở một tuần trước.

**Lưu ý đối chứng:**
- So khớp múi giờ và lịch kinh doanh nếu muốn “cùng giờ thứ Hai” trong hệ thống có daylight saving time.
- Có thể deployment tuần trước khác labels hoặc service topology.
- Nếu một series không còn hiện diện ở một trong hai thời điểm, phép chia trực tiếp hai vector có thể mất series vì matching.

### 5.8. `@` cố định timestamp để tái lập kết quả

Khi điều tra một incident lịch sử, tránh “chạy query lúc nào cũng là now”:

```promql
rate(http_requests_total[5m] @ 1609746000)
```

Timestamp ví dụ `1609746000` tương ứng thời điểm lịch sử. Bạn phải dùng timestamp của incident thật khi điều tra. `@` đi sau vector/range selector, và có thể đi cùng `offset` theo tài liệu Prometheus.

Có thể dùng:

```promql
http_requests_total @ start()
http_requests_total @ end()
```

Trong range query, `start()`/`end()` là mốc đầu/cuối của query range, **không thay đổi qua từng step**. Trong instant query, cả hai tương ứng evaluation time. Các biểu thức này không giống selector thông thường được đánh giá tại từng step.

### 5.9. Staleness, lookback và sample freshness

Instant selector `metric` thường chọn sample gần nhất trong khoảng lookback, trừ khi có stale marker. Khi exporter/target biến mất, series có thể không còn được chọn tại một evaluation time dù dữ liệu cũ vẫn nằm trong TSDB.

Để xem **tuổi của sample được chọn** theo giây:

```promql
time() - timestamp(up{job="checkout"})
```

Nhưng `up` là metric được Prometheus tạo cho scrape target: nếu target còn active dù scrape fail, `up=0` vẫn có timestamp mới. Nó **không** chứng minh dữ liệu nghiệp vụ upstream còn mới. Muốn kiểm tra upstream freshness, app cần Gauge timestamp thích hợp như `last_success_timestamp_seconds` và query:

```promql
time() - last_success_timestamp_seconds{service="checkout"}
```

Khi series biến mất hoàn toàn, query freshness dựa trên chính series ấy cũng có thể rỗng. Cần giám sát **missing metric/target** riêng.

### 5.10. Grafana `$__rate_interval` khác PromQL thuần

Grafana thường hỗ trợ biến `$__rate_interval` để chọn range đủ dài dựa trên scrape interval/độ phân giải panel:

```promql
rate(http_requests_total[$__rate_interval])
```

Đây là **template variable được Grafana thay thế**, không phải cú pháp query dùng trực tiếp trong Prometheus expression browser. Khi chuyển một query từ panel sang recording rule/alert, phải thay bằng một range cụ thể (ví dụ `[5m]`) và ghi lại lý do chọn.

## 6. Tầng 4 — Xây dựng dữ liệu đối chứng tin cậy

Đối chứng không phải là “một query khác cũng có dạng gần giống”. Cần có **điểm kiểm tra tương đối độc lập** hoặc ít nhất phép đo nguyên gốc để xác nhận suy luận.

### 6.1. Bốn lớp đối chứng

| Lớp | Nguồn | Cách đối chiếu | Hạn chế |
| --- | --- | --- | --- |
| Raw sample | Metric gốc từ exporter/TSDB | Xem Counter/Gauge/histogram buckets và timestamps | Cùng pipeline có thể cùng mang lỗi instrumentation |
| Health / completeness | `up`, `count_over_time`, scrape target API | Xác minh đủ samples, đúng targets | `up=1` không bảo đảm metric đúng hoặc đầy đủ |
| Hệ thống nghiệp vụ | Access logs, queue broker, database, order ledger | So số requests/orders/jobs cùng phạm vi và khoảng | Logging/sampling/filter có thể khác definitions |
| Inventory / cấu hình | Kubernetes replicas, CMDB, deployment, service discovery | Xác minh số thực thể kỳ vọng và labels | Desired state khác số target đang được scrape |

Tốt nhất là **đối chứng chéo hai pipeline có nguồn định nghĩa khác nhau**. Ví dụ dùng access logs của reverse proxy đối chiếu request count của ứng dụng, nhưng chỉ khi cả hai thống nhất phạm vi (có/không retry, health checks, internal traffic, status code).

### 6.2. Đối chứng tại cùng timestamp

Giả sử dashboard báo error ratio 5% lúc 13:00. Nếu một kiểm tra khác sử dụng 13:12 hoặc khoảng 12:45–13:00 trong khi dashboard tính 12:55–13:00, hai số không cùng cơ sở.

Một bản kiểm tra cần ghi:

```text
Query timestamp (UTC): 2026-12-06T06:00:00Z
Window:               5 minutes ending at query timestamp
Selector:             service="checkout", cluster="prod-a"
Grouping:             cluster, service
Expected unit:        fraction 0..1
Scrape interval:      15 seconds (from actual config)
Comparison:           access logs same service, same time, same traffic exclusions
Data quality:         targets UP; sufficient samples per counter
```

Timestamp và các thông số trên chỉ là **mẫu phiếu**. Không được khẳng định đây là dữ liệu thực của hệ thống người học.

### 6.3. Counter reset làm số tính tay khó khớp

Nếu process restart, Counter giảm từ 2.000 xuống 10. Tính `last−first` có thể ra số âm, nhưng `rate`/`increase` được thiết kế để điều chỉnh những reset mà samples cho phép phát hiện.

Ví dụ kiểm tra:

```promql
resets(http_requests_total{service="checkout"}[1h])

rate(http_requests_total{service="checkout"}[5m])

increase(http_requests_total{service="checkout"}[5m])
```

Khi đối chiếu với logs, phải ghi nhận khoảng server down, các requests không được scrape trước/sau restart và khả năng mất những reset giữa hai samples. `rate` không thể tái dựng chính xác các events đã xảy ra nhưng không được sample.

**Tính `rate` trước khi `sum`** để mỗi instance được xử lý reset riêng:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Không tổng hợp các Counter thô của nhiều instances thành một pseudo-Counter rồi mới rate vì reset của một instance có thể bị che bởi tăng trưởng của instance khác.

### 6.4. Khi log và Prometheus “không bằng nhau”

Một số khác biệt phổ biến:

- Reverse proxy đếm mọi HTTP request, nhưng app chỉ instrument những route qua handler.
- Log ghi status của edge, metric ghi status sau khi ứng dụng xử lý; retry nội bộ làm số lần khác nhau.
- Traces chỉ sample 10%, không thể trực tiếp coi số traces bằng số requests.
- Metrics scrape theo thời điểm, `rate` extrapolate qua biên, logs lọc sự kiện theo thời điểm wall clock.
- Caching/CDN/Ingress khiến app ít nhận requests hơn client gửi.
- Health checks hoặc metrics scrape bị tính/loại khác nhau.
- Một số processes restart, scrape fail hoặc target scale down làm mẫu thống kê thay đổi.
- Nhãn `route` dùng template `/users/{id}`, nhưng logs ghi path cụ thể theo người dùng.

Do đó, đối chứng dùng **ngưỡng sai số hợp lý và giải thích được**, không nhất thiết so hai số tuyệt đối bằng nhau đến đơn vị cuối.

### 6.5. Dữ liệu đối chứng tối thiểu cho query SLO

Với SLI “tỷ lệ 5xx của checkout”:

1. Query raw `http_requests_total` theo `cluster,service,instance,status`.
2. Query `up` per instance và kiểm tra coverage.
3. Query `rate(...)` của tử/mẫu **cùng cửa sổ và phạm vi**.
4. Kiểm tra zero traffic và missing metric.
5. So một khoảng có sự kiện biết trước: deployment/test traffic, log 5xx hoặc canary request.
6. Đối chiếu kết quả dashboard với câu query lưu trong ticket ở **cùng timestamp**.
7. Khi chuyển thành alert, kiểm tra `for`/evaluation interval và dạng dữ liệu khi một instance biến mất.

## 7. Kiểm tra zero, No data, NaN và Inf trước khi xác nhận query

Một trong những sai lầm nguy hiểm nhất là coi “không có dữ liệu” như “đã đo được 0”.

### 7.1. Bốn trạng thái khác nhau

| Trạng thái | Ví dụ PromQL | Ý nghĩa |
| --- | --- | --- |
| Float sample bằng 0 | `vector(0)` | Có một phần tử đang hiện diện với value 0 |
| Vector rỗng | `nonexistent_metric_for_lab` | Không có phần tử phù hợp tại evaluation time |
| `NaN` | `vector(0) / 0` | Có phần tử, nhưng phép toán không xác định |
| `+Inf` | `vector(1) / 0` | Có phần tử kết quả chia cho 0 |
| Query error | Expression type/parse error, timeout | Không có kết quả hợp lệ để kết luận bằng 0 |
| Target DOWN | `up{job="checkout"} == 0` | Có target đang được biết nhưng scrape lỗi |
| Target bị xóa | Có thể không còn `up` | Không có series tại thời điểm query |

`sum`/`count` trên vector rỗng không bắt buộc trả sample 0, nên một panel tự fill zero có thể che sự cố discovery.

### 7.2. Phần trăm lỗi khi không có traffic

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

Nếu tử và mẫu đều bằng 0, ratio có thể là `NaN`; nếu selector rỗng, output có thể rỗng. Không mặc định **0% lỗi** khi không có request hoặc khi pipeline metrics mất.

Trong SLO, “không có request” có thể mang nghĩa không đủ mẫu để đánh giá, chứ không phải “100% thành công” hay “0% thành công”. Cần chính sách rõ và nguồn traffic completeness độc lập.

### 7.3. `or vector(0)` có giới hạn

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
or vector(0)
```

Có thể bổ sung một sample không nhãn bằng 0 nếu biểu thức tổng hoàn toàn rỗng; nhưng nó không nói vì sao không có dữ liệu. Nếu LHS có các nhãn mà RHS không có, `or vector(0)` còn có thể tạo một series không nhãn **song song** với series LHS do set matching.

Trong môi trường multi-service, muốn fallback per-service phải có một **tập inventory cố định theo service** và phải hiểu rõ tình huống nào được phép diễn giải là 0. Không dùng fallback zero để che query lỗi hoặc mất target.

### 7.4. `up == 0` và `absent(up)` không thay thế nhau

```promql
up{job="checkout"} == 0

absent(up{job="checkout"})
```

- `up == 0` bắt những target được Prometheus biết đến mà scrape fail.
- `absent(...)` trả tín hiệu khi **không có bất kỳ series** match selector.
- Nếu job có ba targets mà một target bị xóa khỏi discovery, nhưng hai target còn UP, cả hai biểu thức có thể **không báo thiếu replica**.

Đối chứng thiếu replica cần so `count by(job)(up)` với expected inventory từ Kubernetes/CMDB hoặc metric desired replicas đáng tin cậy.

### 7.5. `bool` ảnh hưởng sự hiện diện của phần tử

```promql
up == 0
up == bool 0
```

So sánh không `bool` **lọc** những phần tử không đạt, còn `bool` trả value 1/0 cho những phần tử có match. `count(up == bool 0)` vẫn đếm tất cả target có `up`, không phải số DOWN.

Nếu muốn số target DOWN **kể cả row 0 cho job có target nhưng tất cả UP**:

```promql
sum by (job) (up == bool 0)
```

Nhưng nếu job không có bất kỳ series `up`, output vẫn không tự tạo row 0. Đây là lý do kiểm tra completeness phải tách khỏi phép tính tổng.

## 8. Quy trình review một truy vấn vận hành

Hãy áp dụng một quy trình ngắn, có thể thực hiện trước khi viết dashboard hoặc alert:

### Bước A — Chốt câu hỏi và mẫu số nghiệp vụ

Viết một câu cụ thể: “Tỷ lệ HTTP 5xx của **checkout service trong cluster prod-a, theo route, trong cửa sổ 5 phút**, tính từ requests mà app thực sự xử lý”.

Không viết mơ hồ “error rate checkout” nếu không biết có/không health checks, redirects, retries hay internal traffic.

### Bước B — Kiểm tra nguồn và types

Chạy raw selectors, xem HELP/TYPE, unit và labels. Đảm bảo Counter/Histogram hay Gauge có ngữ nghĩa phù hợp. Với histogram, xác định **classic vs native** trước khi viết `histogram_quantile`.

### Bước C — Tính đơn vị bằng một mẫu số dễ nhẩm

Chọn một sample/raw Counter delta/Gauge value để xác nhận conversion: bytes → GiB, seconds → ms, requests/s → requests/min, ratio → %.

### Bước D — Kiểm tra nhãn bằng bảng

```promql
count by (cluster,service,instance,status) (
  http_requests_total{service="checkout"}
)
```

Liệt kê các nhãn identity cần giữ và những nhãn được phép gộp. Đối với tử/mẫu ratio, bảo đảm các labels output cùng phạm vi và match một-một sau aggregation.

### Bước E — Kiểm tra cửa sổ và chất lượng samples

Ghi scrape interval, evaluation interval, range, query step, UTC timestamp. Kiểm tra:

```promql
count_over_time(http_requests_total{service="checkout"}[5m])
resets(http_requests_total{service="checkout"}[1h])
```

Không suy rằng `[5m]` có nghĩa năm phút dữ liệu chắc chắn đủ cho mọi series; có thể chỉ có 1 sample.

### Bước F — Đối chứng độc lập

Đối chiếu một sự kiện hoặc khoảng tải biết trước bằng access logs/Kubernetes inventory/metric độc lập. Kiểm tra ít nhất một tình huống bình thường và một tình huống lỗi/restart/scale.

### Bước G — Thử edge cases

Có zero traffic không? Mẫu số zero? Một target down? Một target biến mất? Một nhãn mới xuất hiện? Counter reset? Query trả `NaN`/`Inf`/vector rỗng? Có duplicate HA data?

### Bước H — Gắn hợp đồng vào dashboard/rule

Chọn unit và legend đúng. Với alert, ghi điều kiện `for`, ngưỡng, owner và nguồn kiểm tra missing metrics. Với recording rule, tên output phải phản ánh unit, dimension và window rõ ràng.

### Bước I — Lưu câu query và bằng chứng

Ghi lại raw query, phiên bản Prometheus, datasource, thời điểm UTC, unit, giữ/bỏ labels, sample completeness và kết quả đối chứng. Đây là **bộ bằng chứng tối thiểu** cho việc review sau incident.

### Bước J — Theo dõi sau deploy

Một query được review hôm nay có thể sai ngày mai khi đổi label names, SDK instrumentation, relabeling, scrape topology hoặc backend dedup. Hãy theo dõi số series, query warnings, alert coverage và dashboard No data sau rollout.

## 9. Ca vận hành A — Kiểm chứng tỷ lệ lỗi HTTP 5xx theo route

### 9.1. Xác định câu hỏi và mẫu số

“Tỷ lệ HTTP 5xx của checkout trong cluster prod-a, theo route, trong 5 phút vừa qua?” Phân số phải có **cùng phạm vi dịch vụ, cùng cửa sổ và cùng dimensions**:

\[
\mathrm{ErrorRatio} =
\frac{\mathrm{rate}(\mathrm{requests\ 5xx})}
{\mathrm{rate}(\mathrm{tất\ cả\ requests})}
\]

**Query trả tỷ lệ phần trăm 0–100:**

```promql
100 *
(
  sum by (cluster, service, route) (
    rate(
      http_requests_total{
        cluster="prod-a",
        service="checkout",
        status=~"5.."
      }[5m]
    )
  )
  /
  sum by (cluster, service, route) (
    rate(
      http_requests_total{
        cluster="prod-a",
        service="checkout"
      }[5m]
    )
  )
)
```

Điều kiện: metric thật có nhãn `status`, `service`, `cluster`, `route`. Không tự suy tên `status` nếu nguồn dùng `code`/`http_response_status_code`.

### 9.2. Kiểm tra bốn tầng

| Tầng | Câu hỏi kiểm chứng |
| --- | --- |
| Đơn vị | Tử và mẫu đều requests/giây; ratio không thứ nguyên; `*100` tạo giá trị phần trăm |
| Nhãn | Tử/mẫu đều giữ `cluster,service,route`; có trộn nhiều instances hay clusters không? |
| Cửa sổ | Cả hai dùng `[5m]` ở cùng evaluation timestamp; scrape có đủ hai samples không? |
| Đối chứng | Tổng requests 5xx và tổng requests trong access logs cùng route/time có gần khớp không? |

### 9.3. Đối chứng số học bằng bảng

Giả sử tại một evaluation timestamp, sau khi tính `rate` trên từng Counter rồi `sum`:

| Route | Requests không phải 5xx/s | 5xx/s | Tổng requests/s |
| --- | ---: | ---: | ---: |
| `/pay` | 100 | 5 | 105 |
| `/cart` | 40 | 0 | 40 |

Tại `/pay`:

\[
100 \times \frac{5}{105} \approx 4{,}7619\%
\]

Vậy kết quả của query, nếu labels và samples đúng, phải khoảng **4,76%**. Tại `/cart`, nếu Counter 5xx **thực sự có series** và rate bằng 0, kết quả là 0%. Nhưng nếu chưa từng có metric 5xx theo route này, **tử số có thể rỗng** và phép chia có thể không sinh hàng `/cart=0`. Đây là khác biệt giữa **zero có dữ liệu** và **không có data**.

### 9.4. Query đối chứng trước khi alert

```promql
# Kiểm tra các status label thực tế.
count by (cluster,service,route,status) (
  http_requests_total{service="checkout",cluster="prod-a"}
)

# Tốc độ traffic mẫu số.
sum by (cluster,service,route) (
  rate(http_requests_total{
    service="checkout",cluster="prod-a"
  }[5m])
)

# Kiểm tra target scrape.
up{job="checkout",cluster="prod-a"}
```

Khi đối chiếu với access logs, phải thống nhất định nghĩa **request**: ingress vs app, retries, health checks, requests nội bộ, raw path hay route template. Traces được sample 10% không thể được dùng trực tiếp làm tổng request đối chứng nếu chưa hiệu chỉnh và kiểm tra phương pháp sampling.

### 9.5. Tránh tỷ lệ ảo khi traffic thưa

Một lỗi trong hai requests cho tỷ lệ 50%, nhưng một lỗi trong 100.000 requests chỉ là 0,001%. Cùng một ngưỡng trên ratio chưa đủ để xác định mức độ ảnh hưởng nếu traffic quá thấp. Quy tắc SLO/alert có thể yêu cầu điều kiện traffic tối thiểu, multi-window burn rate và chính sách không đủ dữ liệu. Đây là quyết định **nghiệp vụ vận hành**, không phải thuộc tính tự có của PromQL.

## 10. Ca vận hành B — Kiểm chứng p95 latency từ histogram

### 10.1. Classic histogram: phải giữ `le`

Một classic histogram có thể xuất:

```text
http_request_duration_seconds_bucket{service="checkout",route="/pay",le="0.1"} 120
http_request_duration_seconds_bucket{service="checkout",route="/pay",le="0.5"} 920
http_request_duration_seconds_bucket{service="checkout",route="/pay",le="1.0"} 990
http_request_duration_seconds_bucket{service="checkout",route="/pay",le="+Inf"} 1000
http_request_duration_seconds_sum{service="checkout",route="/pay"} 225.0
http_request_duration_seconds_count{service="checkout",route="/pay"} 1000
```

Các bucket counters **cộng dồn theo `le`**, không phải buckets tách rời nhau. Query p95 classic histogram sau khi gộp instances:

```promql
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout"
      }[5m]
    )
  )
)
```

Review:

1. `_bucket` là Counter; `rate` áp dụng **trước** `sum` để xử lý reset từng instance.
2. `sum by(service,route,le)` **giữ `le`**, tránh phá cấu trúc classic histogram.
3. `histogram_quantile` trả **giây** khi metric duration được instrument bằng seconds.
4. p95 là **ước tính** từ histogram bucket distribution trên cửa sổ 5 phút, không phải một event duration chính xác.
5. Cần xem các buckets có `le="+Inf"` và số observations có hợp lệ không.

**Sai về cấu trúc classic histogram:**

```promql
histogram_quantile(
  0.95,
  sum by (service,route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Ở đây `le` đã bị mất; hàm không còn đủ thông tin bucket boundaries.

### 10.2. Native histogram: công thức khác

Nếu metric `http_request_duration_seconds` chứa **native histogram Counter samples**:

```promql
histogram_quantile(
  0.95,
  sum by (service,route) (
    rate(
      http_request_duration_seconds{
        service="checkout"
      }[5m]
    )
  )
)
```

Không cần `le` vì native histogram chứa cấu trúc buckets bên trong sample. **Đừng dùng công thức native khi nguồn chỉ có classic `*_bucket`**. Khi một series trộn float và native histogram samples trong cửa sổ, `rate` có thể loại phần tử kèm warning. Kiểm tra sample type và query annotations trước khi suy “p95=0”.

### 10.3. Đối chứng với observation count và average

Đối với classic histogram:

```promql
sum by (service,route) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service,route) (
  rate(http_request_duration_seconds_count[5m])
)
```

Đây là **average duration (seconds)**, không phải p95. Với duration không âm, sum thường có ngữ nghĩa Counter. Nếu observations có thể âm, `_sum` có thể giảm và `rate(_sum)` không còn phù hợp theo cách Counter thông thường.

Kiểm tra throughput của histogram:

```promql
sum by (service,route) (
  rate(http_request_duration_seconds_count[5m])
)
```

Nó thường có thể đối chiếu với request rate nhưng phải thống nhất phạm vi instrumentation (request nội bộ, lỗi, middleware, paths khác nhau). Nếu histogram quan sát nhiều hơn/ít hơn Counter HTTP, cần giải thích nguồn chênh.

### 10.4. Không lấy trung bình các p95 theo instance

Sai câu hỏi “p95 toàn service”:

```promql
avg by (service) (
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Đây là **trung bình các p95 per-series**, không phải p95 của toàn service. Mỗi instance có traffic khác nhau và phân phối khác nhau. Muốn p95 service, **gộp bucket rates trước rồi tính quantile**:

```promql
histogram_quantile(
  0.95,
  sum by (service,le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

### 10.5. Đổi đơn vị sau khi hàm trả float duration

```promql
histogram_quantile(
  0.95,
  sum by (service,le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) * 1000
```

Nếu raw p95 0,45 seconds, panel phải hiển thị gần 450 ms. Không nhân bucket Counter values với 1000 để đổi bucket boundaries — như vậy chỉ thay đổi số lượng observations, không đổi trục duration.

## 11. Ca vận hành C — Kiểm chứng CPU, memory và filesystem

### 11.1. CPU host: đúng core và mode

Node Exporter thường có `node_cpu_seconds_total{mode="idle",cpu="..."}`. Một công thức tỷ lệ busy per instance:

```promql
1 - avg by (instance) (
  rate(node_cpu_seconds_total{
    job="node",
    mode="idle"
  }[5m])
)
```

- `rate(idle CPU seconds)`: idle fraction từng core.
- `avg by(instance)`: trung bình qua các logical cores có sample.
- `1 -`: busy fraction 0–1; nhân 100 nếu panel dùng percent 0–100.

Nếu `instance` lặp ở nhiều clusters, giữ thêm `cluster`:

```promql
100 * (
  1 - avg by (cluster,instance) (
    rate(node_cpu_seconds_total{
      job="node",mode="idle"
    }[5m])
  )
)
```

**Đối chứng:** kiểm tra số CPU series với `count by(cluster,instance)(node_cpu_seconds_total{mode="idle"})` và danh sách cores thật. Nếu exporter thiếu một số cores, query vẫn có thể trả số nhưng trung bình sai phạm vi.

### 11.2. Process CPU không phải host CPU

```promql
rate(process_cpu_seconds_total{job="checkout"}[5m])
```

cho CPU-seconds/second, gần tương đương số cores mà process dùng. Nó có thể >1 ở ứng dụng multi-thread. Không so trực tiếp kết quả 2,5 cores với utilization host 0,75 rồi bảo hai nguồn mâu thuẫn — hai đại lượng có mẫu số khác nhau.

Muốn % CPU container theo quota, cần metric container usage và quota của **đúng cluster/namespace/pod/container**; không dùng số core tổng máy làm mẫu số khi mục tiêu là giới hạn container.

### 11.3. Memory available vs memory used

```promql
100 * (
  1 -
  node_memory_MemAvailable_bytes
  /
  node_memory_MemTotal_bytes
)
```

Đây là phần **memory không còn available theo ước tính kernel**, không nhất thiết bằng RSS của tất cả processes và cũng không phải `1 - MemFree/MemTotal`. Đối chứng với `/proc/meminfo` của **cùng host**, không lấy số của container ứng dụng rồi so với host.

### 11.4. Filesystem: available khác free

```promql
100 * (
  1 -
  node_filesystem_avail_bytes{
    job="node",mountpoint="/",fstype!~"tmpfs|overlay"
  }
  /
  node_filesystem_size_bytes{
    job="node",mountpoint="/",fstype!~"tmpfs|overlay"
  }
)
```

`avail_bytes` biểu thị không gian **còn khả dụng cho non-root**. Nó có thể khác `free_bytes` do reserved filesystem blocks. Vì vậy panel nên ghi “không còn khả dụng (%)” hoặc định nghĩa tương đương, không tự khẳng định là “disk used” chính xác theo mọi công cụ.

Đối chứng với `df` trên đúng host/mount/device. Bind mounts, overlays, network filesystems hoặc cùng device nhiều mountpoints dễ dẫn đến đếm trùng nếu sum toàn bộ `node_filesystem_*`.

### 11.5. Vector matching với container resource limits

Nếu dùng metric container memory và kube-state-metrics resource limit để tính tỷ lệ, phải khớp **cùng container** theo `cluster,namespace,pod,container` hoặc identity thực tế. Một số nguồn thêm `node`, `unit`, `resource`; cần lọc đúng dimensions trước khi join.

Không dùng `on(pod)` chung cho nhiều namespace hoặc nhiều containers trong một Pod. Một query trả vector rỗng có thể do labels mismatch, còn một query tạo duplicate match có thể do RHS nhiều series cùng khóa. Hai trường hợp phải sửa ở **lựa chọn nhãn và dữ liệu nguồn** thay vì thêm `group_left` tùy tiện.

## 12. Ca vận hành D — Kiểm chứng target health và inventory

### 12.1. `up` không đo sức khỏe nghiệp vụ

```promql
up{job="checkout"}
```

`up=1` chỉ có nghĩa Prometheus scrape target thành công. Ứng dụng vẫn có thể trả HTTP 500, mất kết nối database hoặc xử lý request chậm. `up=0` cho biết scrape không thành công với một target mà Prometheus **vẫn biết tới**. Đây không phải chứng minh người dùng bên ngoài không truy cập được service.

**Nguồn đối chứng:** application SLI, synthetic blackbox probe, ingress response codes, deployment health, tracing hoặc kiểm thử giao dịch thực tế — tùy mục tiêu.

### 12.2. Đếm targets, UP và DOWN

```promql
# Số series up có mặt (kể cả value 0).
count by (job) (up)

# Số targets UP trong những targets đã biết.
sum by (job) (up)

# Số targets DOWN, gồm row 0 nếu job có targets nhưng tất cả UP.
sum by (job) (up == bool 0)
```

Giả sử một job có `up=[1,0,1]`, kết quả lần lượt là **3**, **2**, **1**. Nếu cả ba targets bị gỡ khỏi discovery, các phép aggregation có thể trả **vector rỗng** chứ không tự sinh sample 0.

### 12.3. Đối chứng số replicas kỳ vọng

Trong Kubernetes, `count(up)` không nhất thiết bằng số Pod ready hoặc số replicas mong muốn:

- Một Pod có thể có **nhiều metrics endpoints**, tạo nhiều `up` series.
- Một Pod chưa đủ điều kiện discovery không được scrape dù còn tồn tại.
- Một target có thể bị drop trong `relabel_configs` và không có `up`.
- Kube-state-metrics/Deployment desired replicas và Prometheus targets đo **hai khái niệm khác nhau**.

Để phát hiện mất toàn bộ targets của một job:

```promql
absent(up{job="checkout"})
```

Nó không phát hiện “thiếu một trong ba replicas” nếu hai targets vẫn hiện diện. Muốn xác nhận chính sách tối thiểu N targets, cần **expected inventory** đáng tin, nhãn match phù hợp và xử lý riêng job rỗng.

### 12.4. Đọc target API

Nếu có quyền truy cập Prometheus API:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/targets' \
  --data-urlencode 'state=any'
```

Xem `activeTargets`, `droppedTargets`, scrape URL và labels. Target bị relabel drop không được Prometheus scrape, nên không đóng góp vào `up` trong query thông thường. Đây là đối chứng quan trọng khi tổng số targets bất ngờ giảm sau đổi service discovery.

Chỉ xuất các trường cần thiết vào ticket nội bộ; target API có thể chứa địa chỉ mạng, cấu hình hạ tầng hoặc labels không nên chia sẻ công khai.

## 13. Recording rules và alerting rules vẫn phải kiểm tra đủ bốn tầng

### 13.1. Recording rule: tên diễn đạt tốc độ và cửa sổ

```yaml
groups:
  - name: checkout-operational-queries
    interval: 30s
    rules:
      - record: cluster_service:http_requests:rate5m
        expr: |
          sum by (cluster,service) (
            rate(http_requests_total{
              service="checkout"
            }[5m])
          )

      - record: cluster_service:http_errors:rate5m
        expr: |
          sum by (cluster,service) (
            rate(http_requests_total{
              service="checkout",status=~"5.."
            }[5m])
          )
```

Các recording rules mới có đơn vị **requests/giây** theo cửa sổ 5 phút. Nhãn output là `cluster,service`. Nếu ghi tên `requests_per_minute` nhưng không nhân 60, query đã sai đơn vị ngay từ tên hợp đồng. Nếu label `cluster` không có ở nguồn, dữ liệu có thể bị gộp không như ý.

Trước khi đưa rules vào `prometheus.yml`, cần kiểm tra syntax bằng `promtool check rules <rule-file>` và quy trình triển khai thích hợp; bài này **không chạy lệnh**.

### 13.2. Không chia hai recording rules khác cửa sổ

```promql
cluster_service:http_errors:rate5m
/
cluster_service:http_requests:rate1h
```

Dù các labels có thể match, đây là tỷ lệ giữa **error rate 5 phút** và **request rate 1 giờ**, không phải tỷ lệ lỗi cùng cửa sổ. Nếu người dùng gọi nó là 5xx ratio 5 phút thì đó là lỗi định nghĩa.

Với tỷ lệ 5xx, cả tử/mẫu phải cùng cửa sổ, source scope, aggregation labels và units. Không sử dụng recording rules chỉ vì chúng có cùng hậu tố `rate` trong tên mà chưa kiểm tra definitions.

### 13.3. Alert: ngưỡng và `for` là hai cửa sổ ý nghĩa khác nhau

```yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (cluster,service) (
              rate(http_requests_total{
                service="checkout",status=~"5.."
              }[5m])
            )
            /
            sum by (cluster,service) (
              rate(http_requests_total{
                service="checkout"
              }[5m])
            )
          ) > 0.05
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ 5xx checkout cao tại {{ $labels.cluster }}"
```

- `rate(...[5m])`: tốc độ trung bình/giây qua cửa sổ 5 phút.
- `>0.05`: ngưỡng **5% khi output là ratio 0–1**, không phải 0,05%.
- `for:5m`: yêu cầu **điều kiện alert đúng liên tục** trong khoảng 5 phút theo các lần rule evaluation.
- `interval:30s`: nhịp đánh giá rule group; không phải scrape interval của target.

Nếu denominator zero, tử/mẫu rỗng hoặc metric thiếu, điều kiện có thể không tạo alert element. Không cho rằng alert “không firing” là chứng cứ service có 0% lỗi. Cần theo dõi scrape health, traffic completeness và danh sách target kỳ vọng.

### 13.4. Cảnh báo mất target và scrape fail riêng

```yaml
groups:
  - name: checkout-scrape
    rules:
      - alert: CheckoutScrapeFailed
        expr: up{job="checkout"} == 0
        for: 2m

      - alert: CheckoutTargetsAbsent
        expr: absent(up{job="checkout"})
        for: 2m
```

- Rule đầu phát hiện target đang **được biết đến nhưng scrape fail**.
- Rule thứ hai phát hiện **không còn bất kỳ `up` series nào** trong selector.
- Cả hai chưa đủ để phát hiện “thiếu 1/3 replicas” khi hai targets vẫn còn.

### 13.5. Chi phí series mới của recording rules

Một rule `sum by(instance,route,status,user_id)` có thể làm tăng số series mới trong TSDB theo từng labelset, thậm chí tạo churn khi ID động. Chỉ ghi rules cần thiết, nhất là query lặp lại/tốn tài nguyên. Nhiều phép đổi đơn vị bytes→MiB đơn giản có thể được xử lý ở Grafana nếu không cần hợp đồng time series dùng chung.

## 14. Grafana: biểu đồ đúng số nhưng sai cách trình bày

### 14.1. Panel phải có hợp đồng hiển thị

| Thuộc tính panel | Ví dụ đúng |
| --- | --- |
| Title | “Checkout HTTP 5xx ratio (%) — prod-a” |
| Unit | Percent (0–100) nếu PromQL nhân 100 |
| Legend | `{{cluster}} / {{service}} / {{route}}` nếu output còn ba nhãn đó |
| Time range | 6h gần nhất, ghi rõ timezone |
| Min interval/step | Phù hợp scrape interval và nhu cầu xem spike |
| Description | Cửa sổ `[5m]`, mẫu số, nguồn đối chứng và cách xử lý No data |
| Alert | Ngưỡng trên ratio/percent chính xác, có monitoring missing metrics |

Đừng đặt unit **Percent (0.0–1.0)** cho query đã nhân 100; đừng đặt unit MiB cho raw metric bytes. Grafana có thể chuyển đơn vị khi hiển thị, nhưng không sửa các phép tính sai trong PromQL.

### 14.2. Variables và lựa chọn “All”

```promql
http_requests_total{service=~"$service"}
```

`$service` là biến template của Grafana, **không phải literal PromQL cần gửi nguyên tới Prometheus expression browser**. Khi người dùng chọn “All”, nó có thể được thay bằng regex rất rộng theo cấu hình; query bỗng gộp nhiều services mà người viết chưa kiểm tra.

Trong review, cần ghi **query sau khi Grafana đã interpolate variables**, không chỉ query template. Tương tự, nhãn `cluster`/`namespace` cần được lọc rõ nếu một tên service được dùng ở nhiều môi trường.

### 14.3. Transformations không chữa được metric sai

Grafana hỗ trợ unit conversions, joins, reductions, renaming, null-value handling và nhiều transformations. Chúng có thể làm số liệu dễ đọc nhưng **không tự sửa**:

- Counter reset trước `sum`.
- Hai vectors không match labels.
- Histogram thiếu `le`.
- Target bị xóa khỏi service discovery.
- Query thiếu data bị đổi thành 0 không có chính sách.

Khi chẩn đoán, mở **Inspect/Query** hoặc Prometheus Explore để xem raw query và raw result trước transformations.

### 14.4. `$__rate_interval` không dùng trực tiếp trong recording rules

```promql
rate(http_requests_total[$__rate_interval])
```

Grafana thay biến `$__rate_interval` theo datasource và độ phân giải panel. Một alert/recording rule do Prometheus server đánh giá thường cần range PromQL **cụ thể**, ví dụ `[5m]`; không copy nguyên biến Grafana.

Nếu dashboard dùng `[2m]` sau interpolation còn alert dùng `[5m]`, hai giá trị có thể khác **ngay tại cùng timestamp**. Cần ghi lại khoảng đã thay thế khi so sánh.

### 14.5. Range query được đánh giá nhiều lần

Dashboard “Last 24h” thường sử dụng `/api/v1/query_range` và đánh giá cùng biểu thức tại **nhiều timestamps**. Mỗi step đọc cửa sổ tương ứng. Nếu người dùng đối chứng bằng instant query chạy “now”, hai kết quả có thể khác do timestamp/cửa sổ, không nhất thiết do dashboard sai.

Khi so, cần cùng datasource/backend, cùng query sau interpolation, cùng evaluation timestamp và cùng những labels còn trong output.

## 15. Hiệu năng, cardinality và độ tin cậy của query

### 15.1. Câu query càng rộng càng khó kiểm chứng

```promql
sum(rate(http_requests_total[5m]))
```

có thể gộp hàng triệu series toàn bộ system nếu không lọc service/cluster. Ngoài chi phí query, nó còn làm **mất mọi nhãn đối chứng**, rất khó biết nguồn nào tạo spike.

Hãy bắt đầu từ selector hẹp:

```promql
http_requests_total{
  cluster="prod-a",
  service="checkout"
}
```

sau đó xem `count by(instance,route,status)(...)` và chỉ gộp dimensions có chủ đích.

### 15.2. Cardinality tăng khi labels thay đổi

Nếu một Counter có 20 instances × 50 routes × 5 statuses × 4 methods, trần lý thuyết là **20.000 series** nếu mọi tổ hợp có mặt. Thêm `user_id`/`request_id` làm số series có thể tăng cực nhanh và query chậm. Không gắn ID động vào labels để đối chứng một request; dùng logs/tracing/exemplars khi phù hợp.

### 15.3. Query limit/timeouts không tương đương vector rỗng

HTTP API có thể trả:

- `status=success` và `data.result=[]`: query chạy thành công nhưng không có phần tử.
- `status=error`, HTTP 400/422: query/parameter sai.
- HTTP 5xx/timeout: backend không trả kết quả hợp lệ.
- `warnings` hoặc `infos`: một số elements bị loại hoặc có vấn đề kiểu histogram/query.

**Đừng biến timeout thành zero** trong app/dashboard. Không có result hợp lệ thì không thể khẳng định chỉ số bằng 0.

### 15.4. Tách lỗi query khỏi lỗi dữ liệu

Khi query chậm hoặc rỗng:

1. Chạy selector gốc nhỏ hơn.
2. Kiểm tra số series `count(...)`, số samples `count_over_time(...)` và `up`.
3. Kiểm tra các lỗi duplicate vector matching, histogram sample incompatibility hoặc giới hạn query.
4. Xem Prometheus query log/metrics nếu đã được bật, không bật profiling nhạy cảm trên production tùy tiện.
5. Điều chỉnh `step`/time range hoặc recording rules có kiểm soát, không đơn giản tăng timeout để che query có cardinality bất thường.

### 15.5. Dữ liệu đối chứng cũng cần kiểm tra nguồn

Không phải access logs, metrics từ Ingress hoặc inventory Kubernetes lúc nào cũng chính xác. Nguồn log có thể sampling, retry, lost logs hoặc clock skew; inventory desired state có thể khác available state; số scrape targets có thể khác số running pods. Mỗi lần đối chứng phải ghi **phạm vi, đơn vị, timestamp và định nghĩa dữ liệu** của cả hai phía.

## 16. Lab thực hành: kiểm chứng bốn tầng trên Prometheus

Lab được chia thành hai phần:

- **Phần A:** Chạy được trên bất kỳ Prometheus hỗ trợ PromQL, không cần exporter riêng; sử dụng `vector()` và các phép tính đơn vị/kiểu dữ liệu.
- **Phần B:** Khi Prometheus có ít nhất một target scrape (thường có thể scrape chính Prometheus), dùng `up` và metrics thực để kiểm tra labels, sample freshness, cửa sổ và query API.

**Điều kiện:** Có thể mở Prometheus expression browser hoặc Grafana Explore đã kết nối Prometheus; HTTP API truy vấn được nếu làm bước API. Lab không yêu cầu thay đổi cấu hình production. Tên metric ứng dụng trong các phần khác chỉ mang tính minh họa.

### 16.1. Lab A1 — Đơn vị có thể tính tay

Chạy **từng biểu thức thành một query độc lập**:

```promql
vector(2147483648)

vector(2147483648) / (1024 ^ 3)

vector(2147483648) / (1000 ^ 3)

vector(0.025)

vector(0.025) * 100

vector(2.5) * 60

vector(0) * 100
```

| Query | Kiểu | Kết quả và ý nghĩa |
| --- | --- | --- |
| `vector(2147483648)` | Instant vector | 2.147.483.648 bytes giả định |
| `... / (1024 ^ 3)` | Instant vector | 2 GiB |
| `... / (1000 ^ 3)` | Instant vector | 2,147483648 GB |
| `vector(0.025)` | Instant vector | Tỷ lệ 0,025 |
| `vector(0.025) * 100` | Instant vector | 2,5 (nếu đơn vị là %) |
| `vector(2.5) * 60` | Instant vector | 150 events/phút nếu đầu vào 2,5 events/s |
| `vector(0) * 100` | Instant vector | Một sample zero **thật** |

Hãy xem `resultType` và nhãn output, không chỉ đọc một con số trong panel. `vector(...)` trả instant vector một phần tử với tập nhãn rỗng; nó **không** tự tạo lịch sử Counter trong TSDB.

### 16.2. Lab A2 — Phân biệt empty, zero, Inf và NaN

```promql
vector(0)
vector(1) / 0
vector(0) / 0
nonexistent_metric_for_operational_lab
```

Kỳ vọng:

- `vector(0)` có một sample bằng 0.
- `vector(1) / 0` có một sample `+Inf`.
- `vector(0) / 0` có một sample `NaN`.
- Metric không tồn tại trả vector rỗng (nếu tên đó thật sự chưa có trên server).

**Không kết luận empty=0.** Nếu môi trường có metric trùng tên giả định, dùng tên không tồn tại khác.

### 16.3. Lab A3 — Dựng ba targets để kiểm tra nhãn và trạng thái

Tạo instant vector mô phỏng `up` gồm A=1, B=0, C=1 bằng một query:

```promql
label_replace(vector(1), "instance", "lab-a", "__name__", ".*")
or
label_replace(vector(0), "instance", "lab-b", "__name__", ".*")
or
label_replace(vector(1), "instance", "lab-c", "__name__", ".*")
```

Trong bài thực hành, `label_replace` đặt nhãn `instance` lên `vector()` một phần tử từ một chuỗi nguồn rỗng; `or` ghép ba labelsets khác nhau. Đây chỉ là dữ liệu **trong bộ nhớ query**, không được ghi vào TSDB.

Kỳ vọng đầu ra:

```text
{instance="lab-a"} 1
{instance="lab-b"} 0
{instance="lab-c"} 1
```

Dùng phép tổng hợp trên cùng biểu thức (lặp lại toàn bộ, PromQL không có biến `L`/`R` tự định nghĩa). Ví dụ:

```promql
count(
  label_replace(vector(1), "instance", "lab-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "lab-b", "__name__", ".*")
  or label_replace(vector(1), "instance", "lab-c", "__name__", ".*")
)
```

**Đáp án:** 3 — vì value 0 của B vẫn là một sample đang hiện diện.

Để đếm số targets UP trong tập giả định:

```promql
sum(
  label_replace(vector(1), "instance", "lab-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "lab-b", "__name__", ".*")
  or label_replace(vector(1), "instance", "lab-c", "__name__", ".*")
)
```

**Đáp án:** 2. Không nhầm `count` với `sum` khi metric là `up` 0/1.

### 16.4. Lab B1 — Kiểm tra một Prometheus đang scrape metrics thật

Chạy:

```promql
up

count by (job) (up)

sum by (job) (up)

sum by (job) (up == bool 0)
```

Nếu server chỉ scrape chính nó và healthy, kết quả tổng quát là một `up=1`, `count(up)=1` và `sum(up)=1`; số lượng thực phụ thuộc jobs đang được cấu hình. Nếu `up` rỗng, cần kiểm tra Targets và scrape configuration. Không thêm một job mới nếu môi trường hiện tại không cho phép.

### 16.5. Lab B2 — Kiểm tra sample count của cùng target

```promql
count_over_time(up[5m])

time() - timestamp(up)
```

Với scrape 15s đều đặn, khoảng 5 phút có thể chứa khoảng 20 samples tùy biên, thời điểm, jitter và missing scrapes. Không bắt buộc bằng đúng 20 ở mọi lần chạy. `time()-timestamp(up)` là **tuổi sample `up` đang được chọn**, không phải thời gian app đã khỏe.

Đọc thêm:

```promql
min_over_time(up[5m])

avg_over_time(up[5m])
```

`min_over_time(up[5m])` thấp nhất bằng 0 nếu trong cửa sổ có scrape fail. `avg_over_time(up[5m])` cho tỷ lệ những **samples scrape được chọn** có `up=1`, không mặc nhiên là availability SLI của người dùng, nhất là khi targets bị xóa khỏi discovery.

### 16.6. Lab B3 — Thử query `rate` trên một Counter thật

Nếu Prometheus tự scrape bản thân nó, thường có Counter về HTTP requests hoặc process CPU; tùy phiên bản/flags, có thể dùng:

```promql
process_cpu_seconds_total

rate(process_cpu_seconds_total[5m])

rate(process_cpu_seconds_total[5m]) * 100
```

Xác minh có đủ ít nhất hai samples trong cửa sổ, rồi giải thích:

- Raw Counter: CPU-seconds tích lũy.
- `rate`: CPU cores trung bình đã dùng.
- `*100`: phần trăm của một core, không phải % host.
- Đối chứng: số cores, activity của process, nhịp scrape và Counter reset.

Nếu metric không có trong môi trường, chọn một Counter thực từ exposition/Prometheus UI. **Đừng sửa query thành phép `rate` trên Gauge bất kỳ chỉ để có kết quả.**

### 16.7. Lab B4 — Cố định thời điểm bằng API

Với Prometheus API đang được truy cập hợp lệ:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count by (job) (up)' \
  --data-urlencode 'time=2026-12-06T00:00:00Z'
```

Hãy thay `time` bằng thời điểm **thực sự có dữ liệu** trên server đang dùng. Timestamp cố định giúp so hai query cùng thời điểm thay vì “now” liên tục thay đổi.

Ví dụ range query:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:10:00Z' \
  --data-urlencode 'step=30s'
```

Với range query này, `start`/`end` là thời điểm đầu/cuối (bao gồm hai biên), `step=30s` là nhịp đánh giá; nó **không** đổi scrape interval.

Kiểm tra HTTP status, `status`, `data.resultType`, `data.result`, `warnings`, `infos`. Một `result=[]` trên query thành công khác lỗi HTTP/PromQL.

### 16.8. Lab B5 — Đối chứng và ghi bằng chứng

Mẫu phiếu có thể điền trong ticket:

```text
Lesson: operational-queries-010
Metric: process_cpu_seconds_total
Metric type: Counter (verify HELP/TYPE)
Scope: actual job/instance/cluster labels
Raw timestamp UTC: ...
Scrape interval: ...
Range selector: [5m]
Query step: ...
Expected output unit: CPU cores
Derived output unit: % of one CPU core when multiplied by 100
Input sample completeness: ...
Counter reset observed: yes/no/unknown
Reference source: process OS CPU accounting or another independent metric
Discrepancy explained: ...
Decision: PASS / NEEDS_FIX / INSUFFICIENT_DATA
```

**Điểm quan trọng:** Có thể đánh dấu `INSUFFICIENT_DATA` nếu chỉ có một sample hoặc không biết nhãn identity đúng. Đừng ép PASS khi Prometheus chưa đủ dữ liệu để đánh giá.

## 17. Ma trận nghiệm thu cho query trên production

Dùng bảng dưới đây như một checklist review hoặc mục đánh giá trong pull request:

| Hạng mục | PASS khi | FAIL/Needs fix khi |
| --- | --- | --- |
| Metric source | Đúng tên, TYPE, HELP, instrumentation | Dùng Gauge như Counter hoặc metric bị đổi tên |
| Units | Cùng đơn vị giữa đầu vào/phép toán/hiển thị | Bytes gắn nhãn GiB, ratio bị nhân 100 hai lần |
| Scope | Đúng service/cluster/route/namespace | Gộp lẫn nhiều môi trường hoặc HA replicas |
| Labels | Grouping và vector matching có identity đủ | `on(instance)` nhầm giữa clusters; duplicate RHS |
| Window | Range phù hợp nhịp scrape và câu hỏi | `[15s]` với scrape 60s; alert cần 5m nhưng dùng 1m |
| Evaluation | Query timestamp/step/offset đã ghi | So hai kết quả khác timestamps |
| Freshness | Có samples hiện hành, biết cách xử lý stale | Mất metric bị hiển thị zero |
| Counters | `rate` trước `sum`, reset được xét | `sum` Counter trước rồi mới tính tốc độ |
| Histograms | Classic giữ `le`, native đúng kiểu | p95 từ buckets thiếu `le` |
| Baseline | Có raw sample và đối chứng độc lập hoặc sự kiện xác minh | Chỉ tin một query tổng hợp |
| Error states | No data, NaN, Inf, HTTP error được phân biệt | Chuyển mọi lỗi thành 0 |
| Dashboard | Unit, legend, variables, transformations phù hợp | Unit percent sai hoặc nhãn thiếu |
| Alerts | Ngưỡng, `for`, missing metric alerts có ngữ nghĩa | Alert không firing vì data mất |
| Cost | Query/cardinality/recording rules trong giới hạn | Query fanout lớn, dynamic labels |
| Documentation | Owner, query, thời điểm, phạm vi, quyết định được lưu | Không thể tái lập hoặc giải thích số liệu |

Một query chưa đủ nguồn đối chứng **không nên được ghi PASS**; nếu thiếu quyền truy cập hoặc pipeline chưa hoạt động, ghi rõ **INSUFFICIENT_DATA** để tránh kết luận giả.

## 18. Bài tập tình huống có đáp án

Các bài dưới đây dùng số liệu giả định để kiểm tra **ý nghĩa phép đo**, không giả định môi trường của người học có sẵn những metric này.

### Bài 1 — Bytes, MiB hay GB?

Một Gauge `process_resident_memory_bytes` có value `1,073,741,824`. Dashboard chạy:

```promql
process_resident_memory_bytes / (1024 ^ 3)
```

và ghi “Memory usage (GB)” với giá trị 1.

**Hỏi:** Có sai không?

**Đáp án:** Phép chia cho `1024³` cho **1 GiB**, không phải 1 GB. Nếu panel ghi GB (hệ 1000), phải dùng `/1000³`. Chỉ số còn là RSS process, không phải tổng memory host hay container limit. Đối chứng bằng metric nguồn cùng process/instance.

### Bài 2 — Tốc độ 2,5 được ghi thành “150 requests trong 5 phút”

```promql
rate(http_requests_total[5m]) * 60
```

trả 150. Panel ghi “150 requests trong 5 phút”.

**Đáp án:** Nếu `rate` raw là 2,5 requests/giây, nhân 60 cho **150 requests/phút** theo tốc độ trung bình, không phải số requests tích lũy chính xác trong cả 5 phút. Muốn mức tăng trong cửa sổ, cân nhắc `increase(http_requests_total[5m])` và hiểu extrapolation.

### Bài 3 — CPU 240% nghĩa là CPU sai?

```promql
rate(process_cpu_seconds_total[5m]) * 100
```

trả 240.

**Đáp án:** Điều này có thể biểu thị process dùng trung bình **2,4 logical CPU cores**, tức 240% của một core. Không có lỗi chỉ vì vượt 100. Muốn % host hoặc quota container, phải đưa đúng mẫu số và bộ nhãn identity vào công thức.

### Bài 4 — Error ratio trên hai nhóm nhãn khác nhau

Tử:

```promql
sum by (service,route) (
  rate(http_requests_total{status=~"5.."}[5m])
)
```

Mẫu:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Phép chia tạo vector rỗng hoặc thiếu nhiều routes. Vì sao?

**Đáp án:** Hai vế không có cùng bộ nhãn; phép vector–vector mặc định không match `route` ở tử với mẫu không có nhãn route. Nếu mục tiêu tỷ lệ lỗi **theo route**, tổng hợp mẫu theo `service,route`. Nếu mục tiêu theo service, tổng hợp cả hai vế theo `service`. Không dùng `group_left` để che một sai lệch định nghĩa numerator/denominator.

### Bài 5 — Series bị nhân đôi khi chuyển backend

Sau khi Grafana đổi từ Prometheus đơn sang backend query hợp nhất, `sum(rate(http_requests_total[5m]))` tăng gần gấp đôi nhưng traffic logs không tăng.

**Đáp án:** Kiểm tra có **hai bản sao HA** được query cùng lúc với nhãn `replica` khác nhau, có cấu hình dedup phù hợp không, hoặc job scrape trùng target. Chạy raw `count by(cluster,job,instance,replica)(http_requests_total)` nếu labels tồn tại, đối chiếu Targets và backend dedup semantics. Không nhân/chiếu tay kết quả 0,5 rồi coi là đã sửa nguồn.

### Bài 6 — Alert dùng `rate[1m]` với scrape 60s

Rule:

```promql
sum(rate(http_requests_total[1m])) > 100
```

nhưng nhiều lần không có output.

**Đáp án:** Với scrape interval 60s, cửa sổ 1m có nguy cơ thiếu hai samples do biên/jitter. Dùng `count_over_time(...[1m])` để xác minh, chọn range nhiều lần scrape interval và đánh giá lại mục tiêu phát hiện. Không gán output rỗng thành 0 requests/s.

### Bài 7 — p95 từ trung bình p95 của các Pod

Một dashboard tính `avg by(service)(histogram_quantile(0.95, rate(bucket[5m])))`.

**Đáp án:** Nó là trung bình của các p95 per-series, **không phải p95 toàn service**. Gộp bucket rates bằng `sum by(service,le)` trước, sau đó gọi `histogram_quantile(0.95, ...)`. Với native histogram dùng `sum by(service)` trên `rate(native_metric[5m])` theo đúng sample type.

### Bài 8 — Query trả 0 còn target mất khỏi discovery

Team dùng `up{job="checkout"} == 0` để cảnh báo; khi toàn bộ targets biến mất, alert không firing.

**Đáp án:** `up==0` chỉ bắt targets còn có `up` nhưng scrape fail. Khi selector rỗng, điều kiện không sinh alert element. Dùng `absent(up{job="checkout"})` để bắt mất toàn bộ job và đối chiếu expected replicas để phát hiện mất một phần targets.

### Bài 9 — No data có phải 0% lỗi?

Không có traffic hoặc metric HTTP không còn được scrape, panel error ratio rỗng; Grafana transformation chuyển thành 0.

**Đáp án:** Chưa đủ căn cứ. Có thể là không có requests, chưa từng có 5xx series, target mất hoặc query sai labels. Đầu tiên kiểm tra traffic denominator, `up`, raw Counter, số samples và logs. Tùy SLO, trường hợp không có traffic có thể là “không đủ dữ liệu” chứ không phải 0% lỗi.

### Bài 10 — So dữ liệu hôm qua với hôm nay

Một query rate giờ hiện tại được so với log snapshot hôm qua; kết quả khác 40%. Có thể kết luận instrumentation sai?

**Đáp án:** Không. Hai số không có cùng timestamp/cửa sổ, có thể khác do seasonality. Dùng `offset 1d` hoặc `@` để lấy đúng thời điểm, kiểm tra timezone, cùng labels/source scopes và thay đổi deployment. Ghi cả hai cửa sổ và số samples.

### Bài 11 — Namespace bị mất khi aggregation

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

trộn prod và staging vì cả hai dùng `service="checkout"`.

**Đáp án:** Giữ thêm `cluster,namespace` và lọc đúng môi trường, ví dụ `sum by(cluster,namespace,service)`. Đối chiếu raw labelsets. Nếu nguồn không có các nhãn ấy, sửa target relabeling/metric instrumentation thay vì hy vọng PromQL tự đoán.

### Bài 12 — Memory host đối chứng bằng container `free`

Người dùng so `node_memory_MemAvailable_bytes` trên host với lệnh `free` chạy bên trong một container có memory cgroup limit riêng, thấy lệch.

**Đáp án:** Hai nguồn có thể đo **hai phạm vi khác nhau**; phải so host `/proc/meminfo` với Node Exporter của cùng host hoặc chọn metric cgroup/container phù hợp. Thời điểm, permission, container visibility và Linux memory accounting cũng cần được xác định.

### Bài 13 — Counter reset bị coi là traffic âm

Một exporter Counter giảm từ 2000 xuống 10 sau restart. Người phân tích lấy `(10-2000)/300` và cho rằng traffic âm.

**Đáp án:** Counter reset là hiện tượng bình thường. Dùng `rate`/`increase` trên từng series rồi tổng hợp; xem `resets(counter[...])`. Không thể tái tạo hoàn toàn các requests giữa hai lần scrape nếu nguồn reset trong khoảng không quan sát được.

### Bài 14 — Query range step 5 phút bỏ lỡ spike 15 giây

`irate` hiển thị spike trong Explore khi step 15s nhưng đồ thị dashboard step 5m không thấy.

**Đáp án:** Query step quá thưa làm mất đỉnh giữa các timestamps đánh giá. Giảm step/độ phân giải để quan sát burst; phải nhớ dữ liệu vẫn giới hạn bởi scrape interval, và một đỉnh không tự đại diện tải trung bình trong 5 phút.

### Bài 15 — Native histogram bị biến mất khỏi phép tính

Sau rollout, `rate(http_request_duration_seconds[5m])` trả ít series hơn trước.

**Đáp án:** Có thể metric chuyển từ float sang native histogram giữa cửa sổ, gây mix sample types; `rate` có thể loại các elements với warning. Kiểm tra Prometheus API `warnings`/`infos`, type thực, version client và query histogram phù hợp; không tự gán 0 cho missing result.

### Bài 16 — Average memory mới “chứng minh” hệ thống khỏe?

`avg by(service)(process_resident_memory_bytes)` giảm 30% sau rollout.

**Đáp án:** Chưa đủ chứng minh ứng dụng dùng memory tốt hơn. Có thể một nhóm instances nhiều memory đã biến mất khỏi discovery, số replicas đổi hoặc source metric thay đổi. Đối chiếu `count by(service)(process_resident_memory_bytes)`, `up`, inventory và per-instance distribution; không chỉ xem average.

### Bài 17 — Đổi đơn vị hai lần ở Grafana

Query `100*(errors/requests)` trả value 2,5, panel chọn unit `Percent (0.0–1.0)` rồi hiển thị 250%.

**Đáp án:** Query đã trả **0–100**; panel dùng unit kỳ vọng ratio **0–1**. Đổi panel sang `Percent (0–100)` hoặc bỏ `*100` trong query, không sửa source metrics.

### Bài 18 — Khi nào ghi PASS?

Một query có đơn vị đúng, labels đúng và cửa sổ đúng, nhưng chưa ai kiểm tra source Counter type hoặc đối chiếu traffic logs; team muốn ghi PASS để kịp release.

**Đáp án:** Ghi **INSUFFICIENT_DATA** hoặc **NEEDS_REVIEW**, không ghi PASS. Cần ít nhất xác minh raw TYPE/HELP, completeness và một kiểm tra đối chứng phù hợp. Đánh dấu “đã chạy query thành công” không đồng nghĩa “đã xác nhận query đúng về nghiệp vụ”.

## 19. Runbook: truy vấn bất thường phải kiểm tra gì trước?

### 19.1. Bảng triệu chứng và bước xử lý

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra đầu tiên |
| --- | --- | --- |
| Giá trị xấp xỉ cao hơn 1024 lần | Nhầm bytes/MiB hoặc seconds/ms | Đối chiếu đơn vị HELP/TYPE và phép chuyển |
| CPU >100% | Đơn vị % của một core, process nhiều cores | Xem raw `rate(process_cpu_seconds_total[5m])` |
| Error ratio >1 | Tử/mẫu khác phạm vi hoặc dữ liệu sai | Tách tử/mẫu, kiểm tra unit/labels |
| Query tổng tăng gấp đôi sau chuyển backend | HA replicas bị cộng trùng, duplicate scrape | Xem raw labelsets/replica/dedup |
| Một số series biến mất sau thêm phép chia | Vector matching sai labels | Chạy từng vế, xem identity và duplicate groups |
| `rate` ra vector rỗng | Dưới hai samples, selector sai, stale | `count_over_time` và `up` |
| Alert không firing dù source lỗi | Missing metric bị hiểu như condition false | `absent`, `up` và raw query |
| Query trả `NaN` | `0/0` hoặc phép toán không xác định | Xem denominator và input samples |
| Query trả `+Inf` | Chia số dương cho zero | Điều tra mẫu số, không coi là giá trị hữu hạn |
| p95 sai/lạ sau aggregation | Thiếu `le` hoặc buckets không hợp lệ | Xem `_bucket` raw và `sum by(le,...)` |
| p95 thay đổi khi chuyển sang native | Schema/sample type, độ phân giải khác | Xem histogram type và version |
| Panel thiếu đỉnh traffic | Query step thưa, cửa sổ quá dài | So raw Counter, `rate[1m]` vs `rate[5m]` và step |
| Truy vấn lịch sử khác trong incident review | Timestamp/timezone/range/offset khác | Cố định UTC time và query text |
| Memory giảm sau rollout | Instances bị thay đổi, không phải tối ưu | `count` series, per-instance values và inventory |
| Dashboard báo 0 khi query API rỗng | Grafana fallback “No data → 0” | Inspect raw response và source health |
| Query timeout hoặc HTTP 5xx | Cardinality/query cost/backend | Thu hẹp selector, xem query status, không biến thành 0 |
| `up=1` nhưng nghiệp vụ lỗi | `up` chỉ là scrape health | Thêm SLI/synthetic probe/log/tracing độc lập |
| Ratio từ hai recording rules sai | Khác cửa sổ, đơn vị hoặc labels | Đọc `expr`/`record` definitions và evaluation interval |

### 19.2. Quy trình 12 bước khi on-call

1. **Ghi lại thời điểm UTC** và query hiện hành (bao gồm Grafana variables đã interpolate).
2. **Xác nhận datasource/backend** và có/không HA dedup/federation/remote read.
3. **Chạy metric selector raw** tại đúng thời điểm, xem sample values và labels.
4. **Xác minh TYPE/HELP** tại exporter hoặc API metadata, không đoán từ tên metric.
5. **Viết đơn vị đầu vào/đầu ra** lên giấy: requests/s, bytes, GiB, CPU cores, ms, ratio.
6. **Liệt kê nhóm nhãn identity** giữ/bỏ và các labels bắt buộc có ở hai phía phép chia/join.
7. **Đọc lịch scrape và window**: range selector, count samples, query step, rule interval, offset.
8. **Kiểm tra reset/staleness**: `resets`, `count_over_time`, `up`, `timestamp` khi phù hợp.
9. **Phân biệt zero/empty/NaN/Inf/query error** bằng raw API response.
10. **Đối chứng với nguồn độc lập** tại cùng scope/time như access logs, inventory hoặc health probe.
11. **Thử một tình huống biên**: không request, restart, target DOWN, target bị xóa, rollout đổi nhãn.
12. **Ghi kết luận và owner**: PASS, NEEDS_FIX hoặc INSUFFICIENT_DATA; nếu sửa query phải review lại bốn tầng và xem tác động alert/dashboard.

### 19.3. Mẫu báo cáo review ngắn

```text
QUERY_ID:
OWNER:
BUSINESS_QUESTION:
RAW_PROMQL:
DATASOURCE / VERSION:
METRIC / TYPE:
SOURCE_UNIT:
OUTPUT_UNIT:
LABEL_KEYS:
SELECTOR_SCOPE:
SCRAPE_INTERVAL:
RANGE_SELECTOR:
QUERY_STEP / RULE_INTERVAL:
EVALUATION_TIMESTAMP_UTC:
MISSING_DATA_POLICY:
COUNTER_RESET_CHECK:
INDEPENDENT_BASELINE:
EXPECTED_RANGE / TOLERANCE:
RESULT:
RISK / NEXT_ACTION:
```

Khi trả lời sự cố cho đội trực ca, ghi **vấn đề cụ thể** thay vì chỉ ghi “Prometheus query sai”. Ví dụ: “Đổi denominator từ all clusters sang prod-a để cùng phạm vi tử, p95 calculation giữ le, dashboard unit từ percent 0–1 sang 0–100” giúp người khác tái lập và kiểm tra.

## 20. Checklist cuối bài: một truy vấn có thể bàn giao được chưa?

- [ ] Query được viết theo câu hỏi vận hành cụ thể, có owner và cách diễn giải đầu ra.
- [ ] Raw metric name và TYPE/HELP đã được xác minh, không nhầm Counter/Gauge/Histogram.
- [ ] Đã xác định **đơn vị nguồn và đơn vị output**; MB/MiB, GB/GiB và s/ms không bị nhầm.
- [ ] Với CPU, đã xác định đầu ra là cores, % một core hay % host/container quota.
- [ ] Với ratio, tử và mẫu cùng đơn vị và cùng phạm vi; không nhân 100 hai lần.
- [ ] Các label selectors đúng với tên labels thực của exporter, không dùng sai `status`/`code`.
- [ ] Đã xác định rõ `by`/`without` giữ/bỏ labels nào và chúng có ảnh hưởng đến cardinality.
- [ ] Với phép vector–vector, identity matching đầy đủ để tránh mismatch hoặc duplicate.
- [ ] Với backend HA/federation, đã xác minh phương thức dedup và tránh sum hai replicas.
- [ ] Cửa sổ `[... ]` phù hợp câu hỏi; không nhầm query step với scrape interval.
- [ ] `count_over_time` cho thấy đủ samples để tính `rate`/`irate`.
- [ ] Đã hiểu `offset`/`@` và so query ở cùng evaluation timestamp/timezone.
- [ ] Counter reset được xử lý trước aggregation; không tính tốc độ từ pseudo-Counter tổng.
- [ ] Với classic histogram, `le` được giữ; với native histogram, sample type được xác minh.
- [ ] Không dùng trung bình p95 per-instance để đại diện p95 toàn service.
- [ ] Phân biệt sample bằng 0, vector rỗng, `NaN`, `Inf`, stale và query HTTP error.
- [ ] Có kiểm tra `up`, targets active/dropped và expected inventory khi dữ liệu biến mất.
- [ ] Có ít nhất một **dữ liệu đối chứng** độc lập hoặc phương án xác minh đã thực hiện.
- [ ] Không tự gán 0% lỗi khi không có traffic hoặc mất metric.
- [ ] Dashboard Grafana dùng unit, legend, variable scope và transformations đúng.
- [ ] Recording rule có tên phản ánh đơn vị, nhãn và cửa sổ; đã cân nhắc chi phí series mới.
- [ ] Alert ngưỡng và `for` dùng logic phù hợp, có giám sát missing metric/scrape failure riêng.
- [ ] API raw result được kiểm tra khi thấy No data, warnings/infos, lỗi query hoặc timeout.
- [ ] Query được thử trên ít nhất một thời điểm có dữ liệu, một tình huống bất thường và tình huống thiếu data nếu có thể.
- [ ] Có ghi evidence: raw query, timestamp UTC, data source, source metrics, kết quả và quyết định.
- [ ] Không ghi PASS khi vẫn thiếu unit/type/scope/baseline quan trọng.
- [ ] Biết rõ vì sao query phản ánh trạng thái hệ thống **đúng về ngữ nghĩa**, không chỉ vì nó có cú pháp PromQL hợp lệ.

## 21. Tài liệu tham khảo

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): kiểu dữ liệu, selector, nhãn, range selector, lookback, staleness, `offset`, `@` và subquery.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): số học, vector matching, `on`/`ignoring`, `by`/`without`, so sánh `bool` và các aggregation operators.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `irate`, `resets`, `timestamp`, `count_over_time`, `histogram_quantile` và các hàm histogram.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range`, `/api/v1/targets`, result types, timestamps, warnings/infos.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape interval, evaluation interval, relabeling, recording/alerting groups.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cú pháp rule groups và cách đánh giá recording rules.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): ngưỡng, `for` và biểu thức alerting.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic histograms, buckets, quantiles, SLO và các lưu ý aggregation.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): unit conventions, dimension labels và cardinality.
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): ngữ nghĩa Counter/Gauge và lựa chọn metrics.
- [Prometheus — Migration guide](https://prometheus.io/docs/prometheus/latest/migration/): thay đổi PromQL và range selector ở Prometheus 3.x.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): datasource config, queries, variables và rate interval.
- [Grafana — Visualizations](https://grafana.com/docs/grafana/latest/panels-visualizations/): panel units, legend, transformations và time series display.
