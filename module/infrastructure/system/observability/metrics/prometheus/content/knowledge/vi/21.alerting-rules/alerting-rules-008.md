# Cảnh báo mất dữ liệu và khác biệt với cảnh báo vượt ngưỡng

## Mục tiêu bài học

Một dashboard báo CPU 95% và một dashboard **không còn hiển thị CPU** là hai tín hiệu hoàn toàn khác nhau. Trong trường hợp đầu, hệ thống giám sát **có dữ liệu và phát hiện một giá trị vượt ngưỡng**. Trong trường hợp sau, ta chưa biết CPU thực tế bao nhiêu: metric có thể đã đổi tên, exporter ngừng phát, target bị xóa khỏi service discovery, scrape thất bại, một recording rule không tạo kết quả, hoặc chính hệ thống giám sát gặp sự cố.

Sai lầm nguy hiểm là dùng biểu thức `cpu_usage > 0.9` rồi mặc định **không có alert nghĩa là CPU khỏe**. Nếu series CPU biến mất, phép so sánh đó có thể trả **vector rỗng**, nghĩa là không có phần tử nào kích hoạt alert — dù hệ thống đang mất khả năng quan sát.

Bài thuộc chương **Quy tắc cảnh báo** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nội dung áp dụng trong quy trình vận hành Prometheus: scrape, service discovery, relabeling, thiết kế labels, PromQL, recording/alerting rules, TSDB, Grafana và phân tích hiệu năng/cardinality. Trọng tâm là **phát hiện mất dữ liệu bằng ngữ nghĩa PromQL đúng** và thiết kế các lớp cảnh báo bổ trợ, không che phủ sự cố bằng giá trị 0 giả.

Sau bài học, bạn có thể:

1. Phân biệt **threshold violation**, **scrape failure**, **target discovery loss**, **metric absence**, **sparse samples**, và **stale business heartbeat**.
2. Giải thích vì sao `metric > threshold` không báo khi metric biến mất và vì sao `== bool` dễ tạo alert giả.
3. Dùng đúng `up == 0`, `absent()`, `absent_over_time()`, `present_over_time()`, `count_over_time()`, `unless on(...)` và `time() - last_success_timestamp_seconds`.
4. Xác định đối tượng **được kỳ vọng phải tồn tại** trước khi gửi alert “mất dữ liệu”; tránh nhầm một metric tùy chọn/nhàn rỗi là lỗi.
5. Chọn `for`, `keep_firing_for` và cửa sổ lịch sử theo đặc điểm scrape interval, batch cadence, SLA và mức nhiễu.
6. Viết rules YAML cho từng loại mất dữ liệu, thiết kế labels/annotations để người trực vận hành biết **đang thiếu cái gì**.
7. Kiểm chứng bằng Prometheus Expression Browser, API, `promtool check rules`, `promtool test rules` và một quy trình thực hành an toàn.

## 1. Bốn tình huống trông giống “không có dữ liệu” trên dashboard

Giả sử một target Node Exporter có nhãn `job="node"`, `instance="node-1:9100"` và metric `node_memory_MemAvailable_bytes`.

| Tình huống | `up` | Metric memory | Ý nghĩa nghiệp vụ |
|---|---|---|---|
| A. Node khỏe, memory có sample | `up=1` | Có giá trị, ví dụ 8 GiB | Dữ liệu hiện diện; có thể đánh giá threshold. |
| B. Scrape thất bại nhưng target vẫn được biết | `up=0` | Metric có thể stale/vắng | Lỗi truy cập/exporter/scrape; cần điều tra target. |
| C. Target bị loại khỏi service discovery | **Không còn series `up` hiện hành** | Metric vắng | Không thể dùng `up==0` để phát hiện target đã biến mất. |
| D. Scrape vẫn thành công nhưng collector/metric biến mất | `up=1` | Metric vắng | Lỗi instrumentation, collector, cấu hình hoặc đổi tên metric. |

Đây chưa phải toàn bộ: metric vẫn có thể **có sample mới nhưng giá trị không được cập nhật về mặt nghiệp vụ** (ví dụ job backup không chạy nhưng exporter liên tục scrape giá trị last success cũ). Trường hợp đó cần kiểm tra **thời điểm sự kiện thực**, không chỉ sự hiện diện của sample.

### 1.1. Ba câu hỏi phải tách riêng

```text
(1) Có target được kỳ vọng đang được scrape không?
              ↓
(2) Scrape target đó có thành công không?
              ↓
(3) Metric / sự kiện nghiệp vụ được kỳ vọng có đang cập nhật không?
              ↓
(4) Nếu dữ liệu có mặt: giá trị có vượt ngưỡng cảnh báo không?
```

Không nên thay một câu hỏi bằng câu hỏi khác. `up=1` chứng minh **lần scrape gần nhất của target được xem là thành công**; nó không bảo đảm **mọi metric quan trọng** có mặt hoặc giá trị của chúng phản ánh một job vừa chạy.

### 1.2. “Không có alert” là trạng thái thiếu bằng chứng, không phải bằng chứng khỏe mạnh

Nếu alerting rule:

```yaml
- alert: NodeMemoryLow
  expr: node_memory_MemAvailable_bytes{job="node"} < 2 * 1024^3
  for: 5m
```

thì khi memory metric **biến mất khỏi vector**, biểu thức không trả phần tử cho target đó. Alert `NodeMemoryLow` của target có thể trở về inactive/resolved sau các quy tắc thời gian tương ứng. Điều này **không có nghĩa memory đã phục hồi**.

Vì vậy một hệ thống giám sát đáng tin cậy thường cần **ít nhất hai lớp**:

- **Cảnh báo chỉ số**: dữ liệu có mặt và giá trị vượt ngưỡng.
- **Cảnh báo chất lượng dữ liệu**: target/metric/heartbeat cần thiết không còn được cập nhật.

## 2. Ngữ nghĩa PromQL: giá trị 0, vector rỗng và mẫu stale

### 2.1. Scalar 0 không giống vector rỗng

Giả sử tại timestamp `t`:

```promql
http_request_error_fraction{job="checkout"}
```

Trường hợp có sample:

```text
{job="checkout",instance="api-1"} 0
```

nghĩa là một **series có mặt** và giá trị float bằng 0.

Trường hợp không có sample:

```text
<empty vector: không có phần tử>
```

nghĩa là **không có phần tử để đánh giá** ở mốc này. Không được phép tự suy từ “không thấy error fraction” thành “error fraction = 0%”.

### 2.2. Bộ so sánh thông thường có tính **lọc**

```promql
http_request_error_fraction{job="checkout"} > 0.05
```

- Nếu có sample giá trị `0.10`, kết quả chứa series đó, giá trị vẫn là `0.10`.
- Nếu có sample `0.02`, kết quả **không chứa** series đó.
- Nếu **không có sample**, kết quả cũng **không chứa** series đó.

Hai nguyên nhân cuối cho cùng biểu hiện vector rỗng, nhưng **rủi ro vận hành trái ngược**. Cần một câu hỏi presence riêng để phân biệt.

### 2.3. `bool` không dùng một mình làm alert threshold

```promql
http_request_error_fraction{job="checkout"} > bool 0.05
```

So sánh với `bool` trả **0 hoặc 1 cho những phần tử có mặt và được so sánh hợp lệ**:

```text
{job="checkout",instance="api-1"} 0   # điều kiện sai
{job="checkout",instance="api-2"} 1   # điều kiện đúng
```

**Alerting rule coi một phần tử output là một alert active bất kể sample value của nó là 0 hay 1.** Vì vậy:

```yaml
# SAI: vẫn alert trên series có giá trị 0 từ bool.
- alert: ErrorRateHighWrong
  expr: http_request_error_fraction > bool 0.05
```

Cách đúng thường là **không dùng `bool`**:

```yaml
- alert: ErrorRateHigh
  expr: http_request_error_fraction > 0.05
```

Hoặc nếu cần kết quả bool làm input trung gian thì tiếp tục **lọc chỉ các giá trị 1**:

```promql
(http_request_error_fraction > bool 0.05) == 1
```

Ngay cả trong trường hợp này, **series thiếu vẫn không được tạo ra**; presence cần cảnh báo riêng.

### 2.4. Prometheus sử dụng lookback và stale markers

Một instant-vector selector như:

```promql
node_memory_MemAvailable_bytes{job="node"}
```

chọn sample gần nhất trước timestamp đánh giá nếu nó còn trong **lookback window** (mặc định thường là 5 phút, điều chỉnh được bằng cấu hình). Nếu metric không còn được phát hoặc target bị xóa, Prometheus dùng **staleness markers** trong những tình huống nhất định để ngừng trả series trước khi lookback hết.

Điều quan trọng:

- Không có sample trong **một lần scrape** không nhất thiết bằng “không có sample trong mọi cửa sổ query”.
- Instant selector có thể còn hiển thị sample trước đó nếu chưa có stale marker và vẫn trong lookback.
- Sau khi stale được đánh dấu, series không còn được chọn tại các mốc phía sau; staleness marker **không được coi là một raw sample số hợp lệ** trong phép tính thông thường.
- Range selectors như `metric[5m]` vẫn có thể thấy raw samples hợp lệ **đã được ghi trước sự kiện stale** nếu chúng còn nằm trong cửa sổ.
- Scrape failures, mất service discovery và dữ liệu remote có độ trễ có thể có timeline khác nhau; cần đối chiếu timestamps.

Không chọn window `[5m]` đơn thuần vì lookback mặc định là 5 phút. Cửa sổ cần dựa trên **scrape interval, thời gian khắc phục được chấp nhận và semantics alert**.

## 3. Cảnh báo vượt ngưỡng: chỉ có nghĩa khi series hiện diện

### 3.1. Ví dụ CPU utilization

Nếu đã có recording rule trả tỷ lệ CPU busy theo instance (float Gauge, từ 0 đến 1):

```promql
instance:cpu_utilization:ratio_rate5m{
  job="node"
} > 0.90
```

Chỉ những instance có series utilization **và vượt 90%** mới hiện diện ở kết quả. Tên recording metric trên là **ví dụ**, cần tạo rule đúng từ raw Counter `node_cpu_seconds_total` trước khi dùng.

Để tạo trực tiếp một tỷ lệ busy không phụ thuộc recording rule minh họa:

```promql
(
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{
      job="node",
      mode="idle"
    }[5m])
  )
) > 0.90
```

Chọn `job` và `instance` phù hợp với nhãn thật của Node Exporter và hiểu rằng `rate(idle)` có thể biến mất nếu raw samples không đủ.

### 3.2. Ví dụ memory threshold

```promql
node_memory_MemAvailable_bytes{job="node"} < 2 * 1024^3
```

Đây là câu hỏi “có sample **dưới 2 GiB** tại mốc đánh giá hay không?”. Nó **không** phát hiện target mất tích. Một host có memory thực sự còn 1 GiB nhưng exporter down sẽ **không tạo alert từ biểu thức này** nếu metric không còn sample được chọn.

### 3.3. Phân biệt mức hiện tại với tốc độ biến đổi

```promql
# Ngưỡng hiện tại:
node_filesystem_avail_bytes{job="node",mountpoint="/var"}
  < 5 * 1024^3

# Xu hướng dung lượng giảm nhanh (Gauge, bytes/s):
deriv(node_filesystem_avail_bytes{
  job="node",mountpoint="/var"
}[6h]) < -(1024^3 / 3600)
```

Hai biểu thức này đều **phụ thuộc có dữ liệu phù hợp**. Nếu filesystem metric biến mất, chúng không tự trở thành “lỗi mất dữ liệu”. Một cảnh báo presence độc lập giúp phân biệt **thực trạng đĩa** với **mất khả năng đo đĩa**.

### 3.4. Tại sao `metric == 0` không phải absence alert?

```promql
some_queue_depth == 0
```

chỉ trả những series **đang có sample bằng 0**. Nếu `some_queue_depth` vắng, kết quả **rỗng**. Do đó nó phù hợp hỏi “queue depth có bằng 0 không?” nhưng **không** hỏi “queue depth đã không còn tồn tại?”.

Ngược lại, `metric != 0` cũng không bắt missing series: không có sample thì không có phần tử để so sánh.

## 4. Cảnh báo scrape thất bại bằng `up == 0`

### 4.1. Prometheus tạo metric `up` như thế nào?

Với một **scrape target còn được khám phá và theo dõi**:

- `up{job="node",instance="node-1:9100"} = 1` khi lần scrape gần nhất **thành công** theo góc nhìn Prometheus.
- `up{...} = 0` khi lần scrape gần nhất **thất bại**.
- Nếu target **không còn trong danh sách active targets**, Prometheus có thể không còn series `up` hiện hành cho target đó.

Trong một vài hệ thống có proxy/gateway hoặc các trình thu thập trung gian, `up=1` của **gateway** không chứng minh tất cả upstream exporters khỏe. Cần hiểu chính xác target nào được Prometheus scrape.

### 4.2. Quy tắc InstanceDown tiêu chuẩn

```yaml
groups:
  - name: scrape-health.rules
    interval: 1m
    rules:
      - alert: NodeExporterScrapeDown
        expr: up{job="node"} == 0
        for: 3m
        labels:
          severity: warning
          category: observability
        annotations:
          summary: "Không scrape được {{ $labels.instance }}"
          description: "Prometheus còn biết target nhưng các lần scrape gần đây thất bại. Kiểm tra network, port, TLS/auth, exporter và target status."
```

`for: 3m` nghĩa là alert chỉ chuyển **firing** khi phần tử của biểu thức tiếp tục hiện diện đủ thời gian ba phút qua các lần đánh giá liên tiếp; trước đó nó ở trạng thái **pending**.

**Không cần** dùng `up == bool 0`. Nếu làm vậy, `up=1` sẽ tạo output 0 nhưng vẫn trở thành một alert active vì có phần tử.

### 4.3. Những gì `up == 0` không thấy

```promql
up{job="node"} == 0
```

**không** tạo cảnh báo cho:

- Một target **chưa từng được service discovery tạo ra**.
- Một target đã bị xóa khỏi service discovery, làm series `up` không còn hiện hành.
- Một workload bị dừng nhưng scrape target định danh lại, trong khi job cũ đã mất.
- Một metric ứng dụng biến mất nhưng target vẫn scrape trả HTTP hợp lệ, nên `up=1`.
- Một batch job không thực thi, nhưng Node Exporter vẫn scrape bình thường.

Nếu các tình huống này quan trọng, cần **nguồn kỳ vọng** (inventory, desired state hoặc heartbeat riêng), ngoài `up`.

### 4.4. Câu hỏi ngược: Có target nào thuộc job này không?

```promql
absent(up{job="node"})
```

Nếu **không có bất kỳ series `up` thuộc job node** tại thời điểm đánh giá, `absent` trả một phần tử giá trị 1, thường có nhãn `job="node"` được suy ra. Nếu **còn một target** thuộc job, biểu thức trả **vector rỗng**.

Đây là kiểm tra **toàn job không có target**; nó **không phát hiện một target bị mất trong 100 target còn lại**. Để phát hiện từng target, cần danh sách target được kỳ vọng, trình bày ở mục 7.

## 5. `absent()`: phát hiện hoàn toàn không có series phù hợp

### 5.1. Cú pháp và hành vi

```promql
absent(node_memory_MemAvailable_bytes{job="node"})
```

`absent(v instant-vector)`:

1. Trả **vector rỗng** nếu `v` có **bất kỳ** phần tử nào (float hoặc histogram).
2. Trả một instant vector chứa **một phần tử giá trị 1** nếu `v` **không có phần tử nào**.
3. Có thể **suy ra một vài nhãn từ selector** (thường các matcher bằng chính xác) cho output, nhưng không bảo đảm khôi phục đầy đủ các nhãn đã thiếu.

Một số ví dụ:

```promql
# Tại thời điểm đánh giá: thiếu hoàn toàn mọi series node_memory... thuộc job node?
absent(node_memory_MemAvailable_bytes{job="node"})

# Thiếu hoàn toàn metric cho một target cụ thể?
absent(node_memory_MemAvailable_bytes{
  job="node",instance="node-1:9100"
})

# Cẩn thận: chỉ biết thiếu TOÀN BỘ tập instance khớp regex.
absent(node_memory_MemAvailable_bytes{
  job="node",instance=~"node-.*:9100"
})
```

Trong ví dụ cuối, `absent` **không sinh một alert cho từng instance** khớp regex; nó chỉ hỏi tập có **bất kỳ phần tử nào** hay không.

### 5.2. Vì sao `absent(sum(metric))` thường không giữ nhãn?

```promql
absent(sum(node_memory_MemAvailable_bytes{job="node"}))
```

Nếu input không có metric, `sum(...)` cũng thường không trả phần tử; `absent` trả kết quả giá trị 1 nhưng **không thể suy ra đầy đủ labels từ một biểu thức đã tổng hợp**. Tài liệu Prometheus minh họa output có thể là `{}`.

Nếu alert cần `job`, `cluster`, `instance` rõ ràng, nên thiết kế **nguồn tập kỳ vọng** thay vì kỳ vọng `absent` tự tạo inventory.

### 5.3. Tránh absent trên biểu thức đã lọc ngưỡng

Phản ví dụ:

```promql
absent(node_memory_MemAvailable_bytes{job="node"} < 2 * 1024^3)
```

Điều này trả 1 khi **không có node nào dưới 2 GiB**, có nghĩa toàn bộ nodes có thể **đang khỏe**, chứ không phải memory metric đã biến mất! Lý do: `absent` kiểm tra **kết quả đã lọc**, không kiểm tra raw metric tồn tại.

Nếu muốn phát hiện metric vắng, dùng `absent(metric_selector)`. Nếu muốn biết metric vượt ngưỡng, dùng `metric < threshold` và không bao nó trong `absent`.

### 5.4. Một rule cho metric bắt buộc của một target cố định

```yaml
- alert: CriticalNodeMemoryMetricAbsent
  expr: |
    absent(node_memory_MemAvailable_bytes{
      job="node",
      instance="node-1:9100"
    })
  for: 5m
  labels:
    severity: warning
    category: observability
  annotations:
    summary: "Thiếu memory metric của node-1"
    description: "Không có series node_memory_MemAvailable_bytes cho target được cấu hình cố định. Xem cả up, service discovery và collector."
```

Rule này thích hợp nếu target **luôn được kỳ vọng tồn tại**, tên instance ổn định, và metric thực sự bắt buộc. Nếu target thay theo autoscaling, dùng `absent` với một instance hard-coded có thể tạo alert giả sau khi instance đã được thay thế hợp lệ.

## 6. `absent_over_time()`: thiếu dữ liệu trong **cả cửa sổ**

### 6.1. Cú pháp

```promql
absent_over_time(
  node_memory_MemAvailable_bytes{
    job="node",
    instance="node-1:9100"
  }[10m]
)
```

`absent_over_time(v range-vector)` trả **một phần tử giá trị 1** nếu **không có bất kỳ sample hợp lệ nào** của tập series được chọn trong **toàn bộ cửa sổ 10 phút**. Nếu có **ít nhất một** sample (float hoặc histogram) trong cửa sổ, hàm trả **vector rỗng**.

Điểm khác `absent`:

| Hàm | Câu hỏi | Đơn vị quan sát |
|---|---|---|
| `absent(metric)` | Ở **mốc evaluation hiện tại**, instant selector có trả bất kỳ series nào không? | Sự hiện diện hiện tại, chịu lookback/staleness. |
| `absent_over_time(metric[10m])` | Có **bất kỳ raw sample nào trong 10 phút qua** không? | Sự hiện diện trong cửa sổ lịch sử. |

Ví dụ cuối cùng thu được sample thật lúc 12:00 rồi hoàn toàn mất cập nhật:

| Evaluation time | `absent_over_time(metric[10m])` |
|---|---|
| 12:05 | **Rỗng**: 12:00 còn trong range. |
| 12:09 | **Rỗng**: vẫn có raw sample trong range. |
| Sau khoảng 12:10 | Có thể trả **1**, vì cửa sổ mới không còn raw sample. |

Thời điểm chính xác bị ảnh hưởng bởi quy tắc biên range, bước đánh giá và timestamp của sample cuối. Đừng hiểu `[10m]` là chờ **đúng tuyệt đối** 10 phút tính theo đồng hồ khi rule chỉ evaluate mỗi phút.

### 6.2. Rule cho một job quan trọng cố định

```yaml
- alert: CriticalJobMetricAbsentTenMinutes
  expr: |
    absent_over_time(
      batch_job_last_completion_timestamp_seconds{
        job="batch-metrics",
        task="nightly-sync"
      }[10m]
    )
  labels:
    severity: warning
    category: observability
  annotations:
    summary: "Không có sample heartbeat metric của nightly-sync trong 10 phút"
    description: "Kiểm tra metric export, scrape target, relabeling và pipeline. Đây không phải khẳng định job chưa chạy."
```

**Cảnh báo về tính phù hợp:** nếu `batch_job_last_completion_timestamp_seconds` chỉ được push/phát **mỗi đêm một lần** và Prometheus không scrape lại giá trị cũ, window 10 phút rõ ràng **không phù hợp**. Nếu giá trị được Node Exporter textfile collector phát ở **mỗi scrape**, alert này có thể **không bao giờ kích hoạt** dù batch không chạy nhiều ngày, vì sample mới liên tục mang lại **cùng giá trị cũ**. Với batch, thường cần kiểm tra **giá trị timestamp của lần hoàn thành/success cuối**; xem mục 9.

### 6.3. `absent_over_time` không tìm được từng phần tử bị mất trong một nhóm

```promql
absent_over_time(node_memory_MemAvailable_bytes{job="node"}[10m])
```

không tạo “một alert cho mỗi node thiếu memory”. Chỉ cần **một node còn samples** trong 10 phút là biểu thức trả vector rỗng. Để tìm từng instance thiếu, phải so sánh một **tập kỳ vọng** với sự hiện diện của metric, như mục 7.

### 6.4. `[10m]` và `for: 5m` có thể cộng thời gian phát hiện

```yaml
- alert: CriticalMetricMissing
  expr: absent_over_time(my_required_metric{job="core"}[10m])
  for: 5m
```

Nếu metric vừa ngừng xuất hiện sau sample cuối, `absent_over_time` cần **cả cửa sổ 10 phút** không chứa sample để bắt đầu trả 1; sau đó alert mới vào **pending** và phải thỏa `for: 5m` để thành firing. Tổng thời gian phát hiện xấp xỉ **15 phút cộng độ lệch lịch đánh giá**, không phải chỉ 5 phút.

Điều này có thể là chủ đích để giảm false positives, nhưng cũng có thể quá trễ cho lỗi nghiêm trọng. Chọn window và `for` đồng thời, ghi rõ mục tiêu phát hiện, thay vì cộng hai độ trễ mà không biết.

## 7. Muốn biết **node nào thiếu**: cần một tập đối tượng kỳ vọng

Đây là ý tưởng quan trọng nhất khi hệ thống có nhiều instances.

### 7.1. Dùng `up` làm baseline khi target vẫn được scrape

Giả sử mọi target `job="node"` đều **phải** xuất metric `node_memory_MemAvailable_bytes`. Ta muốn phát hiện target có `up=1` nhưng **không có memory metric**:

```promql
(
  up{job="node"} == 1
)
unless on (job, instance)
(
  node_memory_MemAvailable_bytes{job="node"}
)
```

Cơ chế:

1. Vế trái là những target đang có `up=1`.
2. Vế phải là những memory series hiện hữu.
3. `unless on(job,instance)` giữ **target bên trái** nếu **không có bất kỳ memory series nào** mang cùng `(job,instance)` ở vế phải.
4. Kết quả giữ **nhãn và giá trị của `up` ở vế trái** — giá trị ở đây có thể bằng **1**, nhưng alert được kích hoạt do **thiếu match metric**, không phải do `up` thấp.

Ví dụ:

```text
up{job="node",instance="node-1:9100"} 1
up{job="node",instance="node-2:9100"} 1

node_memory_MemAvailable_bytes{job="node",instance="node-1:9100"} 8.1e9
# node-2 không còn memory sample
```

Query `unless` trả:

```text
{job="node",instance="node-2:9100"} 1
```

**Không có series memory của node-2**, nhưng nhờ baseline `up`, alert vẫn mang được nhãn `instance="node-2:9100"`.

### 7.2. Rule cho exporter còn hoạt động nhưng thiếu metric

```yaml
- alert: NodeMemoryMetricMissing
  expr: |
    (
      up{job="node"} == 1
    )
    unless on (job, instance)
    (
      node_memory_MemAvailable_bytes{job="node"}
    )
  for: 5m
  labels:
    severity: warning
    category: telemetry
  annotations:
    summary: "Node Exporter {{ $labels.instance }} đang thiếu memory metric"
    description: "Scrape target vẫn up=1 nhưng không tìm thấy node_memory_MemAvailable_bytes cùng job/instance. Kiểm tra collector, cấu hình và tên metric."
```

Rule chỉ đúng nếu **mọi target thuộc job node đều bắt buộc cung cấp metric memory**. Nếu job node chứa nhiều loại exporter/OS không hỗ trợ metric này, phải lọc `up` theo nhóm target thực sự được kỳ vọng, hoặc tách scrape jobs/labels mô tả capability.

### 7.3. Nhiều metric theo cùng instance không đồng nghĩa “đủ mọi chiều”

Ví dụ `node_filesystem_avail_bytes` có thể chứa nhiều series theo `device`, `mountpoint`, `fstype`. Query:

```promql
up{job="node"} == 1
unless on(job, instance)
node_filesystem_avail_bytes{job="node"}
```

chỉ phát hiện **một instance không có filesystem sample nào**, chứ không phát hiện một mount `/var` bị mất trong khi mount `/` vẫn có.

Nếu cần bảo vệ **từng filesystem/mount** cố định, baseline cũng phải định danh **mount được kỳ vọng**:

```promql
expected_filesystem_info{job="node"} == 1
unless on (job, instance, device, mountpoint)
present_over_time(node_filesystem_avail_bytes{job="node"}[10m])
```

Đây là mô hình cần một metric inventory riêng `expected_filesystem_info`, có đúng nhãn `(job,instance,device,mountpoint)` và giá trị 1 cho mỗi filesystem cần theo dõi. Nếu mountpoint/device động hoặc có nhiều nhãn định danh thiếu nhất quán, thiết kế này cần được điều chỉnh.

### 7.4. `present_over_time`: cần metric có raw sample gần đây

```promql
present_over_time(
  node_memory_MemAvailable_bytes{job="node"}[10m]
)
```

trả **1 cho mỗi series có ít nhất một raw sample trong 10 phút**; không trả phần tử cho series không có sample trong window.

Kết hợp baseline để phát hiện metric thiếu suốt 10 phút dù target vẫn `up=1`:

```promql
(
  up{job="node"} == 1
)
unless on (job, instance)
present_over_time(
  node_memory_MemAvailable_bytes{job="node"}[10m]
)
```

Đây là **một alert cho mỗi node thiếu metric hoàn toàn trong window**, thay vì `absent_over_time(...)` chỉ trả tối đa **một** kết quả cho toàn selector.

**Chú ý về cửa sổ:** `present_over_time` chỉ cần **một** raw sample trong 10 phút để coi “hiện diện”. Nó không phát hiện trường hợp scrape interval 15 giây nhưng 10 phút chỉ thu được 2 samples. Muốn giám sát độ đầy đủ, xem `count_over_time` tại mục 8.

### 7.5. Nguồn kỳ vọng độc lập: phát hiện target đã biến mất khỏi discovery

Nếu node biến mất khỏi service discovery, **`up` của node có thể cũng biến mất**. Không thể lấy tập `up` hiện hành làm baseline để tìm chính node đó.

Giả sử một hệ thống inventory độc lập phát metric:

```text
expected_scrape_target_info{cluster="prod-a",job="node",instance="node-1:9100"} 1
expected_scrape_target_info{cluster="prod-a",job="node",instance="node-2:9100"} 1
```

Metric này là **ví dụ instrumentation tự thiết kế** và phải được phát từ một **nguồn inventory độc lập với các targets cần giám sát**. Nếu nó cũng biến mất khi node lỗi, phép so sánh sẽ không còn baseline.

Tìm các target được kỳ vọng **nhưng không hề có `up` hiện hành**:

```promql
(
  expected_scrape_target_info{job="node"} == 1
)
unless on (cluster, job, instance)
up{job="node"}
```

Nếu một target **đang có `up=0`**, vế phải vẫn có phần tử, nên nó **không** được trả bởi query này; đó là trường hợp **scrape failed**, đã có alert riêng từ `up==0`.

Nếu muốn một alert gộp “target không scrape thành công” bao gồm cả **up=0** và **không có up**:

```promql
(
  expected_scrape_target_info{job="node"} == 1
)
unless on (cluster, job, instance)
(
  up{job="node"} == 1
)
```

Nó giữ các expected targets **không có một series up=1 tương ứng**. Tuy nhiên cảnh báo gộp không chỉ rõ **scrape thất bại** hay **target mất discovery**; tốt hơn thường là hai alerts khác tên và mức độ để người trực vận hành biết đường chẩn đoán.

### 7.6. Để `unless` hoạt động, nhãn phải cùng nghĩa và đồng nhất

Không tự viết `on(cluster,job,instance)` nếu:

- Inventory dùng `instance="node-1"` nhưng `up` dùng `instance="node-1:9100"`.
- Một phía có `cluster` còn phía kia không có.
- `instance` bị relabeling thành IP ở một bên nhưng tên DNS ở bên kia.
- Cùng một target thuộc hai tenant/cluster nhưng key chỉ có `job,instance`, dẫn đến match sai.

Phải chuẩn hóa **nhãn định danh** ở nguồn hoặc chọn match key phù hợp. Dùng:

```promql
count by (cluster, job, instance) (
  expected_scrape_target_info{job="node"}
) > 1
```

để phát hiện **inventory duplicates** theo khóa logic. `unless` cho phép nhiều-nhiều theo kiểu phép tập hợp, nhưng nhiều records inventory cùng khóa có thể tạo **nhiều alerts trùng mục đích** hoặc nhãn phân biệt không mong muốn; tốt nhất mỗi expected target có một record.

## 8. Không chỉ “có”: giám sát độ đầy đủ của samples

### 8.1. `count_over_time` đếm raw samples trong cửa sổ

```promql
count_over_time(
  node_memory_MemAvailable_bytes{job="node"}[10m]
)
```

Nếu `scrape_interval=15s` và scrape đều đặn, cửa sổ 10 phút thường có khoảng **40 raw samples** cho mỗi series (số chính xác phụ thuộc timestamps và biên cửa sổ).

Nếu chỉ đếm được 3 samples trong 10 phút, exporter hoặc pipeline có thể đã gặp lỗi gián đoạn ngay cả khi `up=1` ở lần scrape mới nhất.

### 8.2. Một rule kiểm tra metric thiếu **hoặc quá thưa**

Đặt mục tiêu: với một target `up=1`, memory metric cần có **ít nhất 10 samples** trong 10 phút. Ví dụ:

```promql
(
  up{job="node"} == 1
)
unless on (job, instance)
(
  count_over_time(
    node_memory_MemAvailable_bytes{job="node"}[10m]
  ) >= 10
)
```

Vế phải chỉ giữ những series có **đủ 10 samples**; `unless` giữ mọi target đang up mà **không có bất kỳ memory series nào đáp ứng ngưỡng**.

Ưu điểm:

- Metric hoàn toàn biến mất: không có phần tử bên phải → alert có thể active.
- Metric chỉ có 3 raw samples: comparison `>= 10` loại phần tử bên phải → alert có thể active.
- Metric có từ 10 raw samples trở lên: vế phải match → target không còn trong kết quả alert.

**Ngưỡng 10 là minh họa**, không phải chuẩn chung. Phải chọn theo scrape interval, expected sample count, thời gian bảo trì, failed scrapes được chấp nhận, và độ trễ ingest.

### 8.3. Vì sao `count_over_time(metric[10m]) < 10` không đủ?

```promql
count_over_time(
  node_memory_MemAvailable_bytes{job="node"}[10m]
) < 10
```

Query này trả những series **có ít nhất một sample** trong range nhưng đếm được dưới 10. Nếu một series **hoàn toàn không có sample**, `count_over_time` thường **không sinh một phần tử giá trị 0** cho nó; vì thế alert có thể bỏ sót đúng target mất metric hoàn toàn.

Cách an toàn hơn là dựa trên **tập target expected** và dùng `unless` với những series đạt yêu cầu, như mục 8.2.

### 8.4. Sample count ≠ số lần job nghiệp vụ chạy

Một exporter có thể phát lại Gauge `last_backup_success_timestamp_seconds` mỗi 15 giây, làm `count_over_time(...[10m])≈40` dù backup **đã ba ngày không chạy**. Điều đó chứng minh chỉ số **được thu thập thường xuyên**, không chứng minh **backup thường xuyên thành công**.

Với cron/batch, phải kiểm tra **thời gian nghiệp vụ** hoặc số lần hoàn thành job thật, không chỉ raw sample count.

## 9. Heartbeat nghiệp vụ: có sample mới nhưng giá trị đã cũ

### 9.1. Vấn đề với cron, backup và batch

Một job backup chạy lúc 02:00 mỗi ngày. Node Exporter textfile collector hoặc một exporter khác liên tục phát:

```text
local_backup_last_success_timestamp_seconds{task="daily-backup"} 1796100000
```

Đây là Gauge chứa **Unix timestamp (giây) của lần backup thành công cuối**. Giả sử exporter phát lại giá trị này mỗi 15 giây. Khi backup **không chạy thành công trong hai ngày**, Prometheus vẫn ghi sample **mới** cho Gauge cũ.

Những truy vấn:

```promql
absent(local_backup_last_success_timestamp_seconds)

absent_over_time(local_backup_last_success_timestamp_seconds[1h])

count_over_time(local_backup_last_success_timestamp_seconds[1h])
```

đều có thể chỉ ra dữ liệu đang hiện diện và được scrape đều. Chúng **không chứng minh backup đã chạy gần đây**.

### 9.2. Tính “tuổi” của lần thành công cuối

```promql
time() -
local_backup_last_success_timestamp_seconds{
  job="node",task="daily-backup"
}
```

Kết quả có đơn vị **giây kể từ lần thành công cuối**, với điều kiện exporter xuất giá trị Unix seconds hợp lệ:

| Giá trị | Diễn giải |
|---:|---|
| `3600` | Thành công cuối cách khoảng 1 giờ. |
| `90000` | Thành công cuối cách khoảng 25 giờ. |
| `172800` | Thành công cuối cách khoảng 48 giờ. |

Ví dụ phát hiện backup chưa thành công trong hơn 26 giờ:

```promql
time() -
local_backup_last_success_timestamp_seconds{
  job="node",task="daily-backup"
} > 26 * 3600
```

**Đây là alert stale event/heartbeat**, không phải alert **vắng raw time series**. Nếu bản thân Gauge timestamp cũng biến mất, biểu thức trên có thể trả vector rỗng và phải có lớp presence alert riêng.

### 9.3. Alert stale heartbeat và alert metric missing nên tách riêng

```yaml
groups:
  - name: backup-heartbeat.rules
    interval: 1m
    rules:
      - alert: DailyBackupSuccessOverdue
        expr: |
          time() -
          local_backup_last_success_timestamp_seconds{
            job="node",task="daily-backup"
          } > 26 * 3600
        for: 10m
        labels:
          severity: warning
          category: backup
        annotations:
          summary: "Daily backup quá hạn thành công trên {{ $labels.instance }}"
          description: "Giá trị Unix timestamp của lần thành công cuối đã quá 26 giờ; kiểm tra scheduler, exit code và lưu trữ backup."

      - alert: BackupHeartbeatMetricMissing
        expr: |
          (
            up{job="node"} == 1
          )
          unless on (job, instance)
          present_over_time(
            local_backup_last_success_timestamp_seconds{
              job="node",task="daily-backup"
            }[10m]
          )
        for: 5m
        labels:
          severity: warning
          category: telemetry
        annotations:
          summary: "Không có timestamp metric backup trên {{ $labels.instance }}"
          description: "Exporter còn scrape được nhưng metric last_success chưa có sample trong 10 phút."
```

Rule `BackupHeartbeatMetricMissing` **giả định tất cả targets `job="node"` đều phải xuất `task="daily-backup"`**. Nếu chỉ một nhóm hosts chạy backup, hãy lọc baseline `up` theo nhãn capability như `role="backup"` hoặc dùng inventory expected tasks độc lập, tránh alert nhầm ở hosts không có nhiệm vụ backup.

### 9.4. Tại sao `timestamp(metric)` khác giá trị của `*_timestamp_seconds`?

```promql
timestamp(local_backup_last_success_timestamp_seconds)
```

trả **timestamp của sample được Prometheus lựa chọn** (thời điểm sample được ghi theo semantics TSDB). Nếu exporter scrape lại một Gauge có **giá trị giữ nguyên** mỗi 15 giây, `timestamp(metric)` vẫn có thể rất mới.

Ngược lại:

```promql
local_backup_last_success_timestamp_seconds
```

là **giá trị nghiệp vụ**: Unix timestamp của lần backup thành công cuối. Vì vậy:

```promql
# Độ tuổi của sample metric được thu thập:
time() - timestamp(local_backup_last_success_timestamp_seconds)

# Độ tuổi của sự kiện nghiệp vụ:
time() - local_backup_last_success_timestamp_seconds
```

Hai biểu thức **không tương đương**. Đầu tiên có thể rất nhỏ (metric được scrape mới); thứ hai có thể rất lớn (backup quá hạn).

Nếu exporter gửi sample timestamps riêng thay vì dùng scrape timestamp, cần hiểu ngữ nghĩa của instrumentation và cấu hình `honor_timestamps` trước khi kết luận sample freshness.

### 9.5. Trường hợp job chưa bao giờ thành công

Một exporter có thể khởi tạo `last_success_timestamp_seconds = 0` khi chưa có lần thành công nào. Khi đó `time() - 0` rất lớn và alert quá hạn sẽ kích hoạt — điều này thường hợp lý nếu một backup **phải từng thành công**.

Nhưng một job mới được triển khai cần **grace period** trước lần chạy đầu tiên. Có thể đặt:

- Thời điểm bắt đầu theo một Gauge như `job_created_timestamp_seconds` để so với SLA từ lần triển khai.
- Lịch chạy dự kiến và quy tắc qua lần chạy đầu.
- Một initial-state metric có semantics rõ ràng (never-run vs failed vs successful).

Không tự chọn `0` làm “thành công mới nhất” nếu nó thực chất có nghĩa “chưa từng chạy”.

### 9.6. Khi dùng textfile collector

Với Node Exporter textfile collector:

- Có thể ghi Gauge `local_backup_last_success_timestamp_seconds` bằng Unix seconds **ở phần giá trị**.
- Không gắn **client-side sample timestamp** vào từng dòng trong file textfile collector; Node Exporter textfile collector không hỗ trợ sample timestamps theo cách này.
- Ghi file `.prom` theo cách **atomic** để scrape không đọc được bản ghi nửa chừng.
- Theo dõi `node_textfile_scrape_error` và `node_textfile_mtime_seconds` khi có; chúng kiểm tra lỗi đọc file và tuổi file, **khác** với tuổi sự kiện success trong Gauge.

File `.prom` được scrape lại không đồng nghĩa cron job chạy lại. Nếu script bị treo và file không đổi, `last_success` vẫn giữ timestamp cũ; alert stale event mới có thể phát hiện đúng.

## 10. Chọn thời gian cảnh báo: cửa sổ, `for`, `keep_firing_for`

### 10.1. Vòng đời của một alerting rule

```mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Pending: expr bắt đầu trả series
    Pending --> Firing: điều kiện giữ đủ for
    Pending --> Inactive: expr không còn trả series trước for
    Firing --> Inactive: điều kiện hết (không keep_firing_for)
    Firing --> Firing: keep_firing_for còn hiệu lực sau khi expr hết
```

Ngữ nghĩa thực tế:

- **Inactive:** không có alert instance active tương ứng bộ nhãn.
- **Pending:** biểu thức liên tục trả phần tử nhưng chưa đủ `for`.
- **Firing:** biểu thức đã giữ đủ `for` và có thể được gửi cho Alertmanager.
- **Resolved/inactive:** sau khi điều kiện mất và các khoảng giữ được áp dụng, Prometheus dừng gửi như một cảnh báo firing.

Prometheus **đánh giá alert dựa trên sự hiện diện của phần tử trong vector**, không dựa vào việc phần tử có giá trị 1 hay 0. Các labels của alert instance phải đủ ổn định để duy trì trạng thái `for`.

### 10.2. `for` chống nhiễu nhưng có độ trễ phát hiện

```yaml
- alert: NodeExporterScrapeDown
  expr: up{job="node"} == 0
  for: 3m
```

Ví dụ evaluation interval 1 phút, scrape thất bại bắt đầu trước mốc 12:00:

| Evaluation time | Trạng thái lý thuyết |
|---|---|
| 12:00 | Điều kiện xuất hiện → **pending**. |
| 12:01 | Tiếp tục pending. |
| 12:02 | Tiếp tục pending. |
| 12:03 | Điều kiện vẫn giữ → **firing**. |

Nếu exporter phục hồi và `up=1` tại 12:02, biểu thức `up==0` không còn phần tử; trạng thái pending của lần này kết thúc, không có alert firing.

### 10.3. `keep_firing_for` giữ cảnh báo sau khi điều kiện hết

```yaml
- alert: NodeExporterScrapeDown
  expr: up{job="node"} == 0
  for: 3m
  keep_firing_for: 5m
```

`keep_firing_for: 5m` giúp tránh alert **flapping** khi `up` lúc 0 lúc 1, hoặc khi dữ liệu tạm mất trong một thời gian ngắn. Nó giữ alert **đang firing** trong khoảng sau lần gần nhất điều kiện còn thỏa mãn.

Nhưng cần hiểu tradeoff:

- Nó **không biến một alert chưa từng đủ `for` thành firing**.
- Nó **không sửa dữ liệu mất**, không thay thế một alert telemetry riêng.
- Nó có thể giữ một alert sau khi thực trạng đã phục hồi; người trực vận hành cần xem timestamp và raw metric để biết trạng thái hiện tại.

### 10.4. Bảng chọn thời gian theo nguồn tín hiệu

| Dấu hiệu | Ví dụ interval | Biểu thức gợi ý | Hướng chọn thời gian |
|---|---|---|---|
| Scrape lỗi | Scrape 15s | `up==0` | `for` vài phút để tránh trục trặc ngắn; theo SLO. |
| Một metric mất khỏi exporter | Scrape 15s | `up==1 unless metric` | `for` phù hợp với lookback/stale. |
| Metric hoàn toàn không có raw sample | Scrape 15s | `absent_over_time(metric[10m])` | Chỉ báo sau khi **toàn window** không có sample; cân nhắc `for` cộng thêm. |
| Metric lấy được quá ít mẫu | Scrape 15s | `up==1 unless count_over_time(metric[10m])>=N` | Chọn N theo số scrape kỳ vọng và tolerated failures. |
| Backup thành công quá hạn | Hằng ngày | `time()-last_success > 26h` | Căn theo lịch, thời gian chạy tối đa, grace period. |
| Target mất khỏi service discovery | Inventory cập nhật định kỳ | `expected_info unless up` | Cần baseline độc lập; thời gian chờ phụ thuộc autoscaling/maintenance. |

Không áp dụng cùng một `for: 5m` cho mọi loại nguồn. Một alert phát hiện mất toàn bộ scrape có yêu cầu phản ứng khác với job chạy một lần/ngày.

### 10.5. Một quy tắc cho một nguồn mất dữ liệu — tránh giữ nhãn thay đổi

Nếu một expression alert thay đổi label `pod_uid` hoặc `container_id` sau mỗi rollout, nó có thể tạo **alert instances khác nhau**, làm `for` bị tính lại. Cân nhắc đặt alert theo nhãn logic bền vững (`cluster,namespace,service`) khi mục tiêu là service-level, nhưng vẫn giữ nhãn vật lý cần thiết cho điều tra.

Không xóa tất cả nhãn chỉ để giảm alert count, vì có thể làm nhiều targets hợp nhất thành một sự cố không rõ nguồn.

## 11. “Điền 0 cho missing” có thể che lỗi — hoặc tạo alert giả

### 11.1. Vì sao `or vector(0)` nguy hiểm?

```promql
my_metric or vector(0)
```

`vector(0)` là **một phần tử giá trị 0 không có nhãn**. Nó không tự biết các nhãn `job`/`instance` của những series bị thiếu. Với một vector có nhiều series phân nhãn, phép `or` có thể tạo **thêm một series không nhãn**, thay vì điền 0 đúng mỗi target.

Trong một alert:

```yaml
# SAI: kết quả chứa 0 vẫn được coi là một alert active.
- alert: MyMetricHighWrong
  expr: my_metric or vector(0)
```

Rule có thể cảnh báo liên tục vì có ít nhất một phần tử từ `vector(0)`, ngay cả khi `my_metric` khỏe.

### 11.2. Điền 0 chỉ khi nghiệp vụ cho phép

Một số metric như Counter errors có thể không tạo series **cho một tổ hợp label chưa từng xảy ra lỗi**. Khi đó có thể muốn biểu diễn **0 lỗi** cho một target **đang hoạt động**, với baseline cụ thể:

```promql
(
  sum by (job, instance) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
)
or on (job, instance)
(
  0 * up{job="api"}
)
```

Nếu metric errors thiếu nhưng `up` có target, biểu thức có thể tạo float 0 cho target đó từ baseline. **Nhưng đây chỉ là lựa chọn có điều kiện**, không chứng minh target thật sự không có lỗi: nếu lỗi do instrumentation bị hỏng hoặc counters đột ngột biến mất, việc điền 0 có thể **che mất sự cố**.

Ngoài ra `0 * up` luôn bằng 0 với cả `up=0`; vì vậy nếu mục tiêu là “0 lỗi trên target scrape thành công”, nên lọc baseline:

```promql
0 * (up{job="api"} == 1)
```

và có alert `up==0` riêng.

### 11.3. Đừng dùng bool vector để phát cảnh báo trực tiếp

```promql
my_metric == bool 0
```

có thể trả **0 cho metric != 0** và **1 cho metric == 0**, nhưng **cả hai đều là phần tử output**. Để làm alert chỉ khi bằng 0, dùng:

```promql
my_metric == 0
```

hoặc `(my_metric == bool 0) == 1` nếu bắt buộc phải dùng bool ở bước trung gian.

### 11.4. Không tự suy “no data” nghĩa là 0 trong Grafana

Grafana có thể có tùy chọn transform/null handling (nối điểm, hiển thị zero, No value), nhưng đây là **cách trình bày giao diện**, không tự biến một missing series thành kết quả đo bằng 0 của Prometheus.

Một alert Grafana-managed có thể có chính sách riêng cho trạng thái **No Data** hoặc **Error**, khác alerting rules của Prometheus. Không đồng nhất hai engine: luôn xác nhận alert đang được thực thi ở **Prometheus** hay **Grafana Alerting** rồi kiểm tra semantics tương ứng.

## 12. Monitoring the monitor: khi chính Prometheus không còn chạy

### 12.1. Hạn chế của cơ chế cảnh báo tự thân

Mọi rule ở trên đều được **Prometheus đánh giá định kỳ**. Nếu Prometheus **bị tắt**, rule không chạy, không có alert mới được gửi từ instance đó — kể cả rule:

```promql
absent(up{job="prometheus"})
```

Không thể trông chờ Prometheus đang tắt tự phát hiện rằng nó đã tắt. Đây là giới hạn cơ bản của hệ thống self-monitoring.

### 12.2. Giám sát từ bên ngoài hoặc HA

Các lựa chọn:

- **Prometheus độc lập khác** scrape endpoint health/metrics của Prometheus chính, alert theo `up==0` khi target vẫn được kỳ vọng.
- **External blackbox probe** (HTTP/TCP hoặc API readiness) từ một monitoring domain độc lập, không dùng cùng một failure domain.
- **HA monitoring** với routing/dedup alert phù hợp trong Alertmanager để giảm gián đoạn khi một replica lỗi.
- **Watchdog/dead man's switch** gửi một tín hiệu đều đặn qua pipeline alerting tới hệ thống giám sát bên ngoài.

**Cẩn thận:** nếu cả hai Prometheus HA replicas đều phụ thuộc cùng cluster, network, Alertmanager hoặc storage, một lỗi chung vẫn có thể làm cả hệ thống mất khả năng báo động. Thiết kế failure domains cần phù hợp mức rủi ro.

### 12.3. Watchdog chỉ có ích khi có người kiểm tra “mất heartbeat”

Ví dụ:

```yaml
- alert: Watchdog
  expr: vector(1)
  labels:
    severity: none
    category: monitoring-pipeline
  annotations:
    summary: "Tín hiệu heartbeat cho giám sát đường đi cảnh báo"
```

Rule liên tục có một phần tử kết quả, vì vậy alert Watchdog thường luôn firing nếu Prometheus và rule engine hoạt động.

**Chính bản thân Watchdog firing không chứng minh pipeline còn tốt.** Cần một **bên ngoài** kỳ vọng nhận heartbeat qua Alertmanager/integration và báo lỗi khi **không nhận được** tín hiệu trong thời gian cho phép. Thiết kế route Alertmanager phù hợp; không để Watchdog đánh thức on-call như một incident liên tục.

### 12.4. Lỗi rule evaluation cũng là mất khả năng quan sát

Ngay cả khi Prometheus vẫn chạy và scrape vẫn thành công, alerting rules có thể **không đánh giá được** do query lỗi, thiếu tài nguyên, dữ liệu không tương thích hoặc rule group chạy quá chậm.

Những metric tự giám sát như `prometheus_rule_evaluation_failures_total` và `rule_group_iterations_missed_total` (nếu có trong phiên bản/nhóm label đang dùng) giúp phát hiện rule evaluations thất bại/bị skip; theo dõi API Rules, logs và `prometheus_rule_group_last_duration_seconds` hoặc các metric tương ứng với phiên bản thực.

Không thiết kế một alert quan trọng **chỉ** dựa trên chính rule group đang thường xuyên lỗi mà không có một cơ chế giám sát độc lập.

## 13. Một bộ alerting rules mẫu có phân lớp nguyên nhân

Ví dụ minh họa dưới đây gồm các tín hiệu **khác nhau**, không cố gộp mọi hiện tượng vào một alert duy nhất. Trước khi áp dụng, cần thay selector `job="node"`, `instance`, `cluster`, tên metrics và các ngưỡng theo hệ thống thật.

```yaml
groups:
  - name: node-observability-health
    interval: 1m
    rules:
      # Lớp 1: Target còn được discovery thấy nhưng scrape thất bại.
      - alert: NodeExporterScrapeDown
        expr: up{job="node"} == 0
        for: 3m
        keep_firing_for: 2m
        labels:
          severity: warning
          failure_layer: scrape
        annotations:
          summary: "Scrape failed: {{ $labels.instance }}"
          description: "Kiểm tra target status, endpoint /metrics, TLS/auth và mạng."

      # Lớp 2: Target up nhưng metric memory bắt buộc mất hoàn toàn.
      - alert: NodeMemoryMetricAbsent
        expr: |
          (up{job="node"} == 1)
          unless on (job, instance)
          present_over_time(
            node_memory_MemAvailable_bytes{job="node"}[5m]
          )
        for: 2m
        labels:
          severity: warning
          failure_layer: metric
        annotations:
          summary: "Thiếu memory metric: {{ $labels.instance }}"
          description: "Node Exporter còn up, nhưng 5 phút không có raw sample memory."

      # Lớp 3: Có metric nhưng số samples quá ít so với scrape interval.
      - alert: NodeMemoryTelemetrySparse
        expr: |
          (up{job="node"} == 1)
          unless on (job, instance)
          (
            count_over_time(
              node_memory_MemAvailable_bytes{job="node"}[10m]
            ) >= 20
          )
        for: 3m
        labels:
          severity: warning
          failure_layer: telemetry-quality
        annotations:
          summary: "Mẫu memory không đủ: {{ $labels.instance }}"
          description: "Dữ liệu memory có dưới 20 samples/10 phút hoặc vắng hoàn toàn."

      # Lớp 4: Dữ liệu có mặt và thực sự vượt ngưỡng.
      - alert: NodeMemoryAvailableLow
        expr: |
          node_memory_MemAvailable_bytes{job="node"} < 2 * 1024^3
        for: 10m
        labels:
          severity: critical
          failure_layer: resource
        annotations:
          summary: "Memory khả dụng thấp: {{ $labels.instance }}"
          description: "MemAvailable dưới 2 GiB liên tục 10 phút. Kiểm tra memory pressure và workload."

      # Lớp 5: Cả job không còn target up nào (không phải từng node).
      - alert: AllNodeTargetsDisappeared
        expr: absent(up{job="node"})
        for: 5m
        labels:
          severity: critical
          failure_layer: discovery
        annotations:
          summary: "Không còn target nào thuộc job node"
          description: "Kiểm tra scrape_config và discovery; nếu dự kiến có nodes, inventory/SD có thể lỗi."
```

### 13.1. Tránh chồng chéo cảnh báo

`NodeMemoryMetricAbsent` và `NodeMemoryTelemetrySparse` có thể **cùng kích hoạt** khi một target up nhưng hoàn toàn mất metric. Điều này không sai về mặt PromQL, nhưng có thể tạo **hai thông báo cho một nguyên nhân**.

Lựa chọn vận hành:

- Chỉ giữ một alert “sparse or missing” khi cùng runbook, dùng `unless ... (count_over_time>=N)`.
- Dùng hai alerts với mức độ hoặc runbook khác nhau, rồi cấu hình Alertmanager grouping/inhibition nếu muốn một alert suppress alert khác.
- Không suppress “memory low” chỉ vì metric stale nếu cần biết có sự cố nghiêm trọng trước khi mất dữ liệu; quyết định dựa trên mức rủi ro và SLO.

### 13.2. AllNodeTargetsDisappeared vẫn cần một assumption rõ

Rule `absent(up{job="node"})` dựa trên giả định **luôn phải có ít nhất một target** trong job node. Nếu môi trường ephemeral được scale-to-zero hợp lệ, alert này có thể không thích hợp.

Để phát hiện **từng node biến mất khỏi discovery**, không dùng mỗi rule đó; cần `expected_scrape_target_info unless up` như mục 7.5. Nếu inventory cũng mất, có thể cần một alert kiểm tra chính **nguồn inventory** và một external monitoring service.

### 13.3. Alert labels và annotations khác nhau về vai trò

`labels` (ví dụ `severity`, `failure_layer`, `team`, `cluster`) định danh, phân tuyến và nhóm alert instances; thay đổi chúng có thể ảnh hưởng trạng thái `for`, dedup và notification routes.

`annotations` dùng mô tả, hướng dẫn xử lý và liên kết runbook. Chúng có thể dùng template:

```yaml
annotations:
  summary: "Exporter {{ $labels.instance }} không scrape được"
  description: "Metric up hiện tại = {{ $value }} cho job {{ $labels.job }}."
```

Nhưng với alert `absent(...)`, các nhãn `instance` có thể **không tồn tại**; khi đó template `{{ $labels.instance }}` sẽ không cung cấp định danh hữu ích. Phải thiết kế nhãn output theo câu hỏi alert và tránh suy ra một instance cụ thể từ `absent` tổng thể.

### 13.4. Alertmanager xử lý notification, không thay PromQL

Prometheus đánh giá biểu thức và xác định alert pending/firing. **Alertmanager** có thể grouping, deduplication, inhibition, silences và routing đến kênh trực vận hành. Một silence ở Alertmanager có thể **không gửi thông báo** dù alert vẫn đang firing.

Vì vậy khi debug “không nhận được cảnh báo”, kiểm tra cả:

1. Biểu thức PromQL có trả output không?
2. Rule ở trạng thái inactive/pending/firing?
3. Rule group có evaluate thành công không?
4. Alert có được gửi tới Alertmanager không?
5. Alertmanager có route đúng, bị silence/inhibition hay lỗi notification receiver không?

“No notification” không đồng nghĩa “No active alert”, và cả hai đều không đồng nghĩa “Service healthy”.

## 14. Quy trình điều tra khi dashboard mất đường biểu diễn

### Bước 1 — xác định datasource, query và timestamp

Dashboard Grafana đang hỏi **raw metric**, **recorded metric**, **remote backend** hay **Grafana-managed alert**? Một biểu đồ range query có `step` khác với instant query tại timestamp hiện tại; đôi khi một series xuất hiện rời rạc do PromQL lọc, không phải scrape thực sự ngừng.

Ghi lại:

- Metric name và toàn bộ label selectors.
- Start/end/step và timezone.
- Thời điểm cuối **có raw sample** và thời điểm đầu **không còn**.
- Prometheus/backend instance thực sự được query.

### Bước 2 — xem target có trong discovery không

Kiểm tra trang **Status → Targets**, hoặc HTTP API tương ứng:

```bash
curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
```

Kiểm tra `job`, `instance`, target health, lần scrape cuối và scrape error. Nếu target **không còn trong active targets**, cần xem service discovery, relabeling, cấu hình scrape và lý do workload được tạo/xóa; đừng chỉ tìm `up==0`.

### Bước 3 — kiểm tra `up` tại đúng mốc

```promql
up{job="node",instance="node-1:9100"}
```

| Kết quả | Hướng điều tra |
|---|---|
| 1 | Scrape mới nhất thành công; chuyển sang kiểm tra metric ứng dụng. |
| 0 | Scrape failed; kiểm tra endpoint/network/auth/timeout. |
| Rỗng | Chưa thấy/không còn target ở thời điểm query, hoặc labels sai; xem discovery/inventory. |

Lưu ý: nếu label `instance` của target thực là DNS hoặc IP khác, query rỗng có thể do **selector sai**, không nhất thiết target mất.

### Bước 4 — kiểm tra metric gốc và sự tồn tại

```promql
node_memory_MemAvailable_bytes{
  job="node",instance="node-1:9100"
}

absent(node_memory_MemAvailable_bytes{
  job="node",instance="node-1:9100"
})

count_over_time(node_memory_MemAvailable_bytes{
  job="node",instance="node-1:9100"
}[10m])
```

Đừng kiểm tra chỉ bằng `node_memory_MemAvailable_bytes < threshold`; khi no data, truy vấn đó không trả cảnh báo nhưng không chứng minh ngưỡng đã an toàn.

### Bước 5 — phân biệt thiếu raw metric với lỗi recording rule

Nếu raw metric có dữ liệu nhưng:

```promql
job:node_memory_available_bytes:avg5m
```

không có dữ liệu, hãy kiểm tra rules page, evaluation errors, label grouping, rule file và việc nguồn raw chỉ có trong khoảng ngắn hơn window cần thiết.

Recording rule mất series có thể do output empty, lỗi vector matching, mixed sample types, group limit hoặc missed group iterations; không nên quy lỗi cho exporter trước khi kiểm tra.

### Bước 6 — kiểm tra kỹ thuật query và labels

Với metrics nhiều chiều:

```promql
node_filesystem_avail_bytes{job="node"}
```

phải xem `device`, `mountpoint`, `fstype` và các labels. Một series biến mất khỏi query `mountpoint="/var"` khi mount thay đổi tên/thiết bị là **sự kiện thay đổi thực thể**; không nhất thiết là toàn target down.

Các biểu thức PromQL như `sum by(...)`, `topk(...)`, `on(...)` có thể **giảm/tách nhãn hoặc loại series** khỏi output. Nếu metric gốc còn mà biểu thức cuối mất, kiểm tra từng tầng.

### Bước 7 — kiểm tra Alertmanager nếu rule thực sự firing

Nếu Prometheus đã hiển thị alert firing mà không nhận được notification, điều tra routes/silences/inhibition và receiver. Nếu Prometheus không còn chạy, chuyển sang hệ thống giám sát độc lập thay vì chờ một rule trong Prometheus tự kích hoạt.

## 15. Tình huống đặc biệt dễ nhầm

| Hiện tượng | Câu hỏi cần hỏi | Biểu thức / giải pháp phù hợp |
|---|---|---|
| `up=0`, metric không còn | Scrape target có thất bại? | `up == 0` |
| `up` biến mất cùng target | Target còn trong desired inventory không? | `expected_scrape_target_info unless on(K) up` |
| Một node thiếu metric, các nodes khác vẫn có | Node nào bị mất metric? | `(up==1) unless on(K) metric` |
| Cả job không còn metric | Có bất kỳ series nào không? | `absent(metric{job="..."})` |
| Trong 10m qua không có raw sample | Cửa sổ có hoàn toàn trống không? | `absent_over_time(metric[10m])` |
| Có một sample trong 10m nhưng scrape kỳ vọng 40 | Mẫu có đủ dày? | `count_over_time(metric[10m])` với baseline kỳ vọng |
| Node up, memory quá thấp | Có sample và vượt ngưỡng? | `node_memory_MemAvailable_bytes < threshold` |
| Backup không chạy nhưng timestamp metric vẫn được scrape | Lần success cuối cách bao lâu? | `time()-last_success_timestamp_seconds > deadline` |
| Grafana No Data nhưng Prometheus rule không alert | Alert chạy ở engine nào? | Phân biệt Prometheus vs Grafana Alerting và query type |
| Alert có giá trị `0` nhưng vẫn firing | Có dùng `bool` trong `expr` không? | Dùng comparison lọc, tránh bool output trực tiếp |
| Mọi alerts đều ngừng thông báo | Monitoring pipeline có hoạt động? | External probe/HA/watchdog |
| Alert trước firing sau đó resolved lúc metric mất | Kết quả threshold có trở thành empty vector? | Kiểm tra alert telemetry song song |
| Một mount biến mất, host vẫn có filesystem khác | Khóa expected gồm mount nào? | Inventory per filesystem + `unless on(job,instance,device,mountpoint)` |

### 15.1. Case study: lỗi network hay lỗi collector?

Một server `node-2` mất memory metric trong 15 phút.

**Quan sát 1:**

```text
up{instance="node-2:9100"} = 0
node_memory_MemAvailable_bytes{instance="node-2:9100"} = absent
```

Kết luận phù hợp: **scrape thất bại** là đầu mối trước tiên. Không đủ bằng chứng để kết luận collector memory có lỗi. Kiểm tra cổng, HTTP response, TLS, exporter hoặc network.

**Quan sát 2:**

```text
up{instance="node-2:9100"} = 1
node_memory_MemAvailable_bytes{instance="node-2:9100"} = absent
```

Kết luận phù hợp: target scrape được, nhưng metric bị bỏ/đổi hoặc collector không hoạt động. Kiểm tra collector config, exporter logs, metric name, metrics endpoint và relabeling (`metric_relabel_configs` có thể loại metric sau scrape).

**Quan sát 3:**

```text
up{instance="node-2:9100"} = absent
expected_scrape_target_info{instance="node-2:9100"} = 1
```

Kết luận phù hợp: **target không còn có `up` hiện hành dù inventory vẫn kỳ vọng**. Điều tra discovery, target relabeling và inventory drift. Không cho rằng `up=0` nếu series `up` đã biến mất.

### 15.2. Case study: batch overdue nhưng không có lỗi scrape

Một backup từng thành công lúc 01:00 ba ngày trước. Node Exporter vẫn trả HTTP 200 và phát:

```text
up{job="node",instance="backup-1:9100"} 1
local_backup_last_success_timestamp_seconds{task="daily-backup"} <timestamp 3 ngày trước>
```

`absent(metric)` và `absent_over_time(metric[10m])` **không** phát hiện overdue nếu metric được scrape lại mỗi 15 giây. **Cảnh báo đúng** kiểm tra `time() - last_success_timestamp_seconds`. Đồng thời duy trì alert telemetry để phát hiện metric biến mất thực sự.

## 16. Kiểm thử alerting rules thay vì chỉ nhìn cú pháp

### 16.1. Kiểm tra cấu hình bằng `promtool check rules`

Trong môi trường lab, lưu rules minh họa thành `missing-data.rules.yml`, sau đó chạy:

```bash
promtool check rules missing-data.rules.yml
```

Lệnh này kiểm tra cú pháp và cấu trúc rules file, **không kết nối Prometheus runtime**, không giả lập một target mất tích và không chứng minh alert biểu diễn đúng ngữ nghĩa. Muốn kiểm tra trạng thái và labels khi samples thay đổi, cần **unit test** hoặc kiểm tra trên một Prometheus lab.

### 16.2. Mẫu rules dành riêng cho unit test

**File minh họa `missing-data.lab.rules.yml`:**

```yaml
groups:
  - name: missing-data-lab
    interval: 1m
    rules:
      - alert: LabNodeExporterDown
        expr: up{job="node"} == 0
        for: 2m
        labels:
          severity: warning

      - alert: LabNodeMemoryMetricMissing
        expr: |
          (up{job="node"} == 1)
          unless on (job, instance)
          present_over_time(
            node_memory_MemAvailable_bytes{job="node"}[2m]
          )
        for: 1m
        labels:
          severity: warning
```

Hai rules này tách nguyên nhân: **down** chỉ xét `up=0`, còn **metric missing** chỉ xét target `up=1` và thiếu sample memory trong hai phút.

### 16.3. Mẫu kiểm thử alert firing qua thời gian

**File minh họa `missing-data.lab.test.yml`:**

```yaml
rule_files:
  - missing-data.lab.rules.yml
evaluation_interval: 1m

tests:
  # Test A: target bắt đầu down lúc 2m, for=2m → firing từ 4m.
  - name: scrape-down
    interval: 1m
    input_series:
      - series: 'up{job="node",instance="node-a:9100"}'
        values: '1 1 0 0 0 0'
      - series: 'node_memory_MemAvailable_bytes{job="node",instance="node-a:9100"}'
        values: '1024x5'
    alert_rule_test:
      - eval_time: 3m
        alertname: LabNodeExporterDown
        exp_alerts: []

      - eval_time: 4m
        alertname: LabNodeExporterDown
        exp_alerts:
          - exp_labels:
              job: node
              instance: node-a:9100
              severity: warning

  # Test B: target vẫn up nhưng memory sample chuyển stale.
  - name: missing-memory
    interval: 1m
    input_series:
      - series: 'up{job="node",instance="node-b:9100"}'
        values: '1x6'
      - series: 'node_memory_MemAvailable_bytes{job="node",instance="node-b:9100"}'
        values: '1024 stale _ _ _ _ _'
    alert_rule_test:
      - eval_time: 4m
        alertname: LabNodeMemoryMetricMissing
        exp_alerts:
          - exp_labels:
              job: node
              instance: node-b:9100
              severity: warning
```

Chạy trong thư mục chứa **cả hai file**:

```bash
promtool test rules missing-data.lab.test.yml
```

Giải thích các ký hiệu:

- `1x6` là bảy samples có giá trị 1 tại các bước một phút, bắt đầu từ mốc 0.
- `stale` mô phỏng sample marker báo series đã stale.
- `_` biểu diễn **mẫu thiếu tại mốc** trong test notation.
- `for: 2m` yêu cầu kết quả còn hiện diện đủ hai phút để alert từ pending sang firing.
- `exp_alerts: []` kiểm tra tại mốc đó **chưa có firing alert** tương ứng.

**Giới hạn của ví dụ:** thời gian transition chi tiết cần được chạy với đúng `promtool` phiên bản triển khai. Đây là bộ file minh họa **để người học tự thực thi** trong lab, không phải khẳng định chúng đã được chạy tại máy tính/repository trong bài này.

### 16.4. Test đúng trường hợp “không thấy metric” khác “giá trị bằng 0”

Với một metric `demo_queue_depth`:

```text
t=0m: series {job="demo"} có sample value=0
t=1m: series có sample value=7
t=2m: series stale, không còn sample hợp lệ
```

Các biểu thức cần phân biệt:

```promql
# Tại t=0m: có thể trả phần tử 0 → nếu đưa trực tiếp làm alert, sẽ alert.
demo_queue_depth{job="demo"}

# Tại t=0m: trả phần tử value=0; t=1m: rỗng; t=2m: rỗng.
demo_queue_depth{job="demo"} == 0

# Sau khi series không còn trong instant selector: trả 1.
absent(demo_queue_depth{job="demo"})

# Sau khi cả window không còn raw samples: trả 1.
absent_over_time(demo_queue_depth{job="demo"}[5m])
```

Một unit test tốt nên khẳng định **mốc chuyển trạng thái**, **label set alert** và **thời gian duy trì**, chứ không chỉ “query có kết quả hay không”.

### 16.5. Test khi một target trong nhiều targets biến mất

Giả sử ba nodes A, B, C cùng có `node_memory_MemAvailable_bytes` nhưng B mất metric. Query:

```promql
absent(node_memory_MemAvailable_bytes{job="node"})
```

vẫn trả **rỗng** vì A và C còn dữ liệu. Unit test cần chứng minh:

```promql
(
  up{job="node"} == 1
)
unless on (job, instance)
node_memory_MemAvailable_bytes{job="node"}
```

chỉ trả B. Đây là lý do không chỉ test `absent(...)` với **toàn bộ job bị mất**, mà phải test cả **một phần nhỏ bị mất**.

### 16.6. Kiểm tra qua HTTP API ở cùng timestamp

```bash
# Xem biểu thức ở mốc cụ thể.
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=(up{job="node"} == 1) unless on(job,instance) node_memory_MemAvailable_bytes{job="node"}' \
  --data-urlencode 'time=2026-12-01T12:00:00Z'

# Xem trạng thái rules / alerts hiện tại.
curl -fsS 'http://localhost:9090/api/v1/rules'
curl -fsS 'http://localhost:9090/api/v1/alerts'
```

Trong query API, kiểm tra **`status`**, dữ liệu result, `warnings` và `infos` nếu backend có trả. Một API response `status="success"` với `data.result=[]` chỉ chứng minh biểu thức không tạo output ở mốc đó; không tự chứng minh tất cả targets khỏe.

## 17. Thiết kế runbook và ưu tiên xử lý

### 17.1. Phân loại failure layer giúp tránh điều tra sai hướng

| Alert | Lớp sự cố | Điều tra trước | Không nên kết luận |
|---|---|---|---|
| `NodeExporterScrapeDown` | Scrape / network | Targets page, scrape error, exporter endpoint | “CPU/memory chắc chắn quá ngưỡng.” |
| `AllNodeTargetsDisappeared` | Discovery / cấu hình | Scrape configs, service discovery, relabeling | “Mọi node đã chết.” |
| `NodeMemoryMetricAbsent` | Collector / instrumentation | /metrics có metric không, metric relabeling, exporter flags | “Node đang hết memory.” |
| `NodeMemoryTelemetrySparse` | Sampling / scrape quality | Scrape interval, failures, pipeline delays | “Ứng dụng đang trả 0.” |
| `DailyBackupSuccessOverdue` | Scheduler / nghiệp vụ | Lịch chạy, exit code, last success, nơi lưu backup | “Exporter đã down.” |
| `NodeMemoryAvailableLow` | Tài nguyên thực | Memory pressure, workload, leak, OOM | “Metric bị mất.” |
| `Watchdog` bị mất bên ngoài | Monitoring pipeline | Prometheus, rule engine, Alertmanager, transport, receiver | “Không còn incident nào.” |

### 17.2. Khi thiết kế severity

Một số gợi ý, **không phải chuẩn áp dụng cho mọi đội vận hành**:

- **Critical:** mất quan sát trên toàn cụm production quan trọng, hoặc hạ tầng giám sát không còn truyền tín hiệu, hoặc nguồn dữ liệu của một alert SLO cực kỳ quan trọng bị mất.
- **Warning:** một exporter down trong thời gian ngắn, một metric ít quan trọng bị mất, hay tỉ lệ raw samples thiếu tăng.
- **Info:** một workload đã scale-to-zero đúng kế hoạch, hoặc dữ liệu kỳ vọng theo sự kiện không còn cần sau khi job kết thúc.

Mức độ quan trọng phụ thuộc **khả năng phục hồi, phạm vi ảnh hưởng, SLO và mức cần phản ứng của con người**; không nên đặt mọi metric absence thành critical.

### 17.3. Tạo link runbook và dashboard có ngữ cảnh

Ví dụ:

```yaml
annotations:
  summary: "Node {{ $labels.instance }} mất memory metric"
  description: "Scrape đang thành công nhưng memory collector không cung cấp sample cần thiết."
  runbook_url: "https://docs.example.net/runbooks/node-metric-absent"
```

`runbook_url` ở đây là **URL minh họa**. Trong hệ thống thật phải trỏ đúng tài liệu vận hành nội bộ, không để một link giả khiến on-call không có hướng dẫn.

Một runbook tối thiểu cần:

1. **Đối tượng kỳ vọng** và ý nghĩa của metric.
2. Đường truy cập exporter /metrics và Prometheus Targets.
3. PromQL truy vấn `up`, selector raw metric và test presence.
4. Các nhãn phân biệt cluster, namespace, service, instance.
5. Dấu hiệu cần escalate (mất toàn cluster, lỗi nhiều jobs, nguồn inventory cũng mất).
6. Khi nào được silence (maintenance đã được chấp thuận, autoscaling hợp lệ).

### 17.4. Không dùng một alert để thay thế chính sách dữ liệu

Cảnh báo mất dữ liệu không thay thế:

- **Kiểm soát thay đổi nhãn và tên metric** ở instrumentation.
- **Sự đồng nhất của scrape configs và discovery**.
- **Cardinality/retention budget** để tránh backend quá tải.
- **QA của recording rules** và vector matching.
- **Kiểm soát quyền truy cập** theo tenant.
- **Runbook ứng phó** khi hệ thống giám sát hoàn toàn không khả dụng.

Một dashboard “xanh” được tạo bằng cách thay No Data thành zero có thể đẹp hơn, nhưng thường kém an toàn hơn một dashboard hiển thị rõ **thiếu dữ liệu**.

## 18. Bài thực hành có lời giải

**Bối cảnh chung:** giả sử có Prometheus scrape Node Exporter với `job="node"`. Những metrics `expected_scrape_target_info` và `local_backup_last_success_timestamp_seconds` là **metrics do môi trường mẫu tự cung cấp**, không phải metric chuẩn có sẵn trên mọi Prometheus. Các ví dụ sử dụng tên và nhãn minh họa; cần thay theo exporter thực tế.

### 18.1. Bài 1 — metric bằng 0 hay không còn tồn tại?

Tại 12:00, `demo_queue_depth{instance="a"} = 0`. Tại 12:05, series này đã stale và không còn raw samples hiện hành.

**Hỏi:** lúc 12:00 và 12:05, `demo_queue_depth == 0` cho kết quả thế nào?

**Lời giải:** tại 12:00, biểu thức có **một phần tử giá trị 0** vì phép so sánh lọc và điều kiện đúng. Tại 12:05, sau khi series đã stale, biểu thức không còn phần tử. **Không có phần tử** khác **có phần tử bằng 0**.

### 18.2. Bài 2 — `bool` trong alert

Một metric có `cpu_ratio=0.3` và alert được viết:

```yaml
- alert: CpuHighWrong
  expr: cpu_ratio > bool 0.9
```

**Hỏi:** alert có thể active không?

**Lời giải:** **có**, vì biểu thức có thể trả sample **0** cho series đang không vượt ngưỡng. Alerting rule dựa vào **sự hiện diện của output vector**, không dựa vào giá trị 0/1. Sửa thành `cpu_ratio > 0.9` hoặc lọc kết quả bool bằng `==1`.

### 18.3. Bài 3 — target scrape lỗi và `up=0`

`up{job="node",instance="a"}=0` liên tục bốn phút. Viết alert kích hoạt sau ít nhất ba phút.

**Lời giải:**

```yaml
- alert: NodeExporterScrapeDown
  expr: up{job="node",instance="a"} == 0
  for: 3m
```

Điều kiện này yêu cầu target còn được phát hiện để có series `up`; nếu target biến mất khỏi discovery, phải dùng lớp cảnh báo khác.

### 18.4. Bài 4 — một node mất trong 100 nodes

Trong job node có 100 targets. Một node B mất `node_memory_MemAvailable_bytes` nhưng 99 nodes khác vẫn có metric. Vì sao:

```promql
absent(node_memory_MemAvailable_bytes{job="node"})
```

không phát hiện B?

**Lời giải:** `absent` chỉ trả 1 khi **không có bất kỳ series nào trong toàn selector**. Vì còn 99 nodes có metric, output của `absent` rỗng. Muốn biết B, dùng baseline:

```promql
(up{job="node"} == 1)
unless on(job, instance)
node_memory_MemAvailable_bytes{job="node"}
```

với điều kiện B vẫn `up=1` và nhãn matching đúng.

### 18.5. Bài 5 — sự khác nhau giữa `absent` và `absent_over_time`

Một metric vừa stale, nhưng sample hợp lệ cuối cùng cách hiện tại hai phút. Với `[10m]`, `absent_over_time(metric[10m])` có trả 1 ngay không?

**Lời giải:** **không** nếu sample cuối vẫn nằm trong cửa sổ 10 phút. `absent(metric)` có thể trả 1 ở instant hiện tại sau khi stale, nhưng `absent_over_time` chờ tới khi **toàn cửa sổ không còn raw sample hợp lệ**.

### 18.6. Bài 6 — vì sao `up==0` không thấy target bị xóa?

Một ServiceMonitor hoặc target relabeling thay đổi khiến `node-3:9100` không còn là active target. Hệ thống không còn `up{instance="node-3:9100"}` hiện hành.

**Lời giải:** `up==0` chỉ kiểm tra các phần tử `up` có giá trị 0. Nó **không sinh series mới** cho node-3 đã mất. Cần danh sách **expected target** độc lập:

```promql
expected_scrape_target_info == 1
unless on (cluster, job, instance)
up
```

và xác nhận các nhãn `cluster,job,instance` đồng nhất giữa hai phía.

### 18.7. Bài 7 — số raw samples quá thưa

Một target scrape interval 15 giây, trong 10 phút chỉ có 3 samples memory. `up=1` tại lần scrape gần nhất. Viết query bắt target không có đủ 10 samples.

**Lời giải:**

```promql
(up{job="node"} == 1)
unless on (job, instance)
(
  count_over_time(node_memory_MemAvailable_bytes{job="node"}[10m]) >= 10
)
```

Nếu chỉ dùng `count_over_time(metric[10m]) < 10`, những target **không có sample nào** có thể không xuất hiện ở kết quả; baseline `up` giúp phát hiện cả hoàn toàn mất và quá thưa.

### 18.8. Bài 8 — timestamp của sample khác timestamp nghiệp vụ

Một backup chưa chạy thành công 48 giờ nhưng Node Exporter vẫn xuất `last_success_timestamp_seconds` mỗi 15 giây.

**Hỏi:** biểu thức nào phát hiện backup quá hạn 26 giờ?

**Lời giải:**

```promql
time() -
local_backup_last_success_timestamp_seconds{
  job="node",task="daily-backup"
} > 26 * 3600
```

`time()-timestamp(metric)` có thể rất nhỏ vì sample vừa được scrape; nó không phản ánh **tuổi sự kiện backup**.

### 18.9. Bài 9 — `absent` trên biểu thức đã lọc ngưỡng

Tất cả nodes có memory khả dụng trên 10 GiB. Điều gì xảy ra với:

```promql
absent(node_memory_MemAvailable_bytes{job="node"} < 2 * 1024^3)
```

**Lời giải:** inner comparison không có phần tử nào do **mọi node đều trên ngưỡng thấp**, nên `absent` có thể trả 1 và gây **alert giả**. Để cảnh báo thiếu metric, dùng `absent(node_memory_MemAvailable_bytes{job="node"})` hoặc baseline per-instance. Không bao threshold expression trong `absent` rồi gọi đó là “mất metric”.

### 18.10. Bài 10 — một mount biến mất nhưng host còn mounts khác

Một host có hai filesystem `/` và `/var`. Metric của `/var` biến mất, `/` vẫn còn.

**Hỏi:** vì sao `(up==1) unless on(job,instance) node_filesystem_avail_bytes` không báo?

**Lời giải:** vế phải vẫn có **một filesystem sample** cùng job/instance, đủ để lọc target khỏi kết quả. Muốn theo dõi từng mount, phải có inventory expected per mount với nhãn `job,instance,device,mountpoint` và ghép theo **đủ khóa**:

```promql
expected_filesystem_info == 1
unless on(job, instance, device, mountpoint)
present_over_time(node_filesystem_avail_bytes[10m])
```

### 18.11. Bài 11 — tại sao `for` và range absence cộng thời gian?

Một alert sử dụng `absent_over_time(metric[10m])` và `for:5m`. Sau sample cuối, khi nào có thể firing?

**Lời giải:** sau khoảng **10 phút cửa sổ không còn sample**, biểu thức mới bắt đầu trả 1; sau đó cần **thêm 5 phút duy trì** để firing. Tổng khoảng **15 phút** cộng độ lệch evaluation, nếu không có sample nào trở lại.

### 18.12. Bài 12 — `keep_firing_for` có giúp mất dữ liệu tự phục hồi?

Một alert đã firing; biểu thức không còn trả series vì exporter vừa mất metric. Cấu hình `keep_firing_for: 5m` có nghĩa gì?

**Lời giải:** alert có thể **tiếp tục firing trong khoảng giữ** sau lần cuối điều kiện còn thỏa, giúp tránh flapping/resolution giả. Nó **không khôi phục metric** và có thể làm người trực vận hành chưa biết sự cố đã hết hay chỉ dữ liệu bị mất. Phải có alert telemetry riêng.

### 18.13. Bài 13 — target down và metric missing khác severity

Một API không thể scrape, `up=0`. Đồng thời biểu thức kiểm tra memory metric thiếu không trả gì vì baseline được lọc `up==1`.

**Lời giải:** đây là thiết kế có chủ đích: ưu tiên **scrape-down alert**, không gửi thêm memory-missing alert do hậu quả của scrape failure. Nếu muốn phân biệt cả collector lỗi, chỉ kiểm tra sau khi exporter đã trở lại `up=1`.

### 18.14. Bài 14 — `absent_over_time` trên batch chỉ phát mỗi ngày

Một metric được gửi **một lần/ngày**, không được exporter phát lại giữa các lần chạy. Alert:

```promql
absent_over_time(batch_job_completed_total[10m])
```

có phù hợp không?

**Lời giải:** thường **không**, vì metric có thể hoàn toàn vắng raw sample hầu hết thời gian giữa hai lần chạy dù job hoạt động theo đúng lịch. Phải dùng **cửa sổ theo cadence** hoặc một metric được scrape liên tục với giá trị **last completion/last success Unix seconds**, kết hợp alert freshness đúng SLA.

### 18.15. Bài 15 — autoscaling về 0 có phải mất target?

Một service scale-to-zero theo lịch, và `absent(up{job="worker"})` trả 1.

**Lời giải:** query đúng về mặt quan sát, nhưng **alert có thể sai nghiệp vụ** nếu không cần worker nào ở thời điểm đó. Phải đối chiếu desired replicas hoặc inventory theo thời gian. Cảnh báo nên hỏi “target được kỳ vọng có hiện diện không?”, không giả định mọi job cần có ít nhất một instance 24/7.

### 18.16. Bài 16 — Alertmanager silence

Prometheus hiển thị `NodeExporterScrapeDown` đang firing, nhưng on-call không nhận notification. Có thể kết luận Prometheus không chạy?

**Lời giải:** không. Cần kiểm tra Alertmanager routes, grouping, inhibition, silences, receiver và lỗi gửi notification. Prometheus tính alert; Alertmanager xử lý notification. Firing không đồng nghĩa receiver chắc chắn đã gửi/nhận.

### 18.17. Bài 17 — Watchdog dùng cho mục đích gì?

Một alert `Watchdog` luôn firing với `expr: vector(1)`. Nó chứng minh điều gì?

**Lời giải:** chứng minh **ở phía Prometheus**, rule có thể tạo ra tín hiệu định kỳ khi nó hoạt động. Muốn kiểm tra **toàn bộ pipeline**, một hệ thống **bên ngoài** phải giám sát sự có mặt của tín hiệu đi qua Alertmanager. Nếu chỉ xem Watchdog trong Prometheus, chưa kiểm tra được việc notification được giao đến bên ngoài.

### 18.18. Bài 18 — một alert threshold biến mất sau khi exporter down

Trước 12:00, `node_memory_MemAvailable_bytes < 2GiB` đang firing. Từ 12:00 exporter không scrape được, sample memory stale. Có nên xem alert threshold resolved là memory đã phục hồi?

**Lời giải:** **không**. Rule threshold có thể hết output vì thiếu metric chứ không phải memory tăng. Kiểm tra `up==0`, presence, lịch sử sample và tình trạng exporter. Có thể dùng `keep_firing_for` cho threshold để tránh resolution giả trong một khoảng ngắn, nhưng phải **duy trì telemetry alert riêng**.

### 18.19. Bài 19 — kiểm tra nhãn `cluster` trong inventory matching

Expected inventory có `{cluster="prod-a",job="node",instance="10.0.0.1:9100"}`, nhưng `up` chỉ có `job` và `instance`. Query dùng `unless on(cluster,job,instance)`.

**Lời giải:** hai phía có nhãn `cluster` không đồng nhất, nên chúng có thể **không match dù cùng target vật lý**, tạo cảnh báo target “mất” giả. Phải chuẩn hóa cluster label hoặc chọn matching key được kiểm chứng là duy nhất; **không bỏ cluster vô điều kiện** nếu hai clusters dùng cùng địa chỉ instance.

### 18.20. Bài 20 — khi một rule không đánh giá được

Một recording rule tạo request rate không còn cập nhật. Raw Counter vẫn có và `up=1`. Có phải exporter down không?

**Lời giải:** chưa đủ bằng chứng. Kiểm tra rule evaluation status, logs, missed group iterations, query errors, grouping labels và khả năng rule output bị vượt `limit`. Alert “thiếu dữ liệu” có thể cần theo dõi **recorded metric** riêng bên cạnh raw metrics và scrape health.

### 18.21. Lab thực hành theo chuỗi lỗi

Trong **môi trường lab**, không làm gián đoạn production:

1. Chạy một exporter mẫu và xác nhận có `up=1` cùng một metric Gauge được scrape.
2. Tạo hai alerts: một theo threshold của Gauge, một theo `up==0`.
3. Giả lập Gauge **vượt ngưỡng**; ghi nhận alert threshold pending/firing sau `for`.
4. Cho exporter tạm ngừng trả metric nhưng vẫn trả HTTP 200; đối chiếu `up=1`, raw metric vắng và alert `(up==1) unless metric`.
5. Đặt metric trở lại; xem alert missing trở về inactive khi mẫu hợp lệ xuất hiện.
6. Tắt exporter hoặc ngắt endpoint scrape trong lab; xác nhận `up=0` và threshold alert có thể không còn dữ liệu.
7. Tạm bỏ target khỏi service discovery; xem `up` hiện hành biến mất thay vì bằng 0, đối chiếu inventory nếu có.
8. Dùng `absent_over_time(metric[5m])` và ghi lại độ trễ tới khi window thực sự không còn raw sample.
9. Gửi một Gauge timestamp success cố định, tiếp tục scrape định kỳ, xác nhận `time()-last_success` tăng dù `count_over_time` vẫn nhiều.
10. Chạy `promtool check rules` và `promtool test rules` với dữ liệu mẫu (kể cả `stale` và `_`).
11. So sánh `for` và `keep_firing_for`; ghi rõ khi nào alert pending/firing/resolved.
12. Đối chiếu Prometheus Alerts với Alertmanager notification và kiểm tra silences/inhibition chỉ trong môi trường thử nghiệm.

**Tiêu chí hoàn thành:** người học chứng minh được **năm trường hợp riêng** — threshold, scrape down, mất discovery, thiếu metric nhưng up, và heartbeat nghiệp vụ quá hạn — với PromQL, timestamp, nhãn alert và một hướng chẩn đoán khác nhau cho từng loại.

## 19. Checklist trước khi triển khai cảnh báo mất dữ liệu

- [ ] Đã xác định **metric/target nào bắt buộc phải tồn tại** và trong điều kiện nào (kể cả autoscaling/maintenance).
- [ ] Đã tách cảnh báo **vượt ngưỡng tài nguyên** khỏi cảnh báo **thiếu dữ liệu**.
- [ ] Biết `up=0` là **scrape failed khi target còn trong discovery**, không phải target biến mất.
- [ ] Nếu cần phát hiện target mất discovery, có **tập expected** độc lập với target cần quan sát.
- [ ] Không dùng `absent(metric{job="..."})` để kết luận **mỗi instance** có đủ metric.
- [ ] Dùng `absent` khi hỏi thiếu **toàn selector** tại mốc; `absent_over_time` khi hỏi thiếu **toàn cửa sổ**.
- [ ] Khi cần alert theo target, dùng **baseline + `unless on(match_labels)`** và kiểm tra nhãn ở hai phía.
- [ ] Với metrics nhiều chiều như filesystem, đã định nghĩa đúng **khóa expected đầy đủ** (`device`, `mountpoint` ...).
- [ ] Nếu muốn biết sample density, dùng `count_over_time` nhưng không giả định missing series được trả giá trị 0.
- [ ] Với batch/cron/backup, so **time() với giá trị timestamp nghiệp vụ**; không chỉ `timestamp(metric)` hay sự hiện diện metric.
- [ ] Đã tách **metric absent** và **stale event value** khi chúng có nguyên nhân khác nhau.
- [ ] Không dùng `metric > bool threshold` hoặc `metric == bool 0` làm alert trực tiếp.
- [ ] Không điền `0` cho missing bằng `or vector(0)` khi không có semantic baseline và quy tắc nghiệp vụ.
- [ ] Cửa sổ `[Xm]`, `for`, `keep_firing_for` và evaluation interval có độ trễ phát hiện chấp nhận được.
- [ ] Alert labels ổn định và đủ phân biệt đúng đối tượng; annotations có hướng chẩn đoán/runbook phù hợp.
- [ ] Đã tính tới cases metric đổi tên, label thay đổi, Collector bị tắt, metric relabeling làm drop và target biến khỏi SD.
- [ ] Đã kiểm tra trạng thái rule và đường gửi Alertmanager: firing có thể bị silence hoặc notification lỗi.
- [ ] Có giải pháp giám sát **Prometheus/Alertmanager từ bên ngoài** hoặc dead man's switch cho sự cố monitor chết.
- [ ] Rules YAML vượt qua `promtool check rules` và có bài kiểm thử trạng thái `pending/firing/no-data` trong môi trường lab.
- [ ] Đã kiểm tra selector, cardinality, nguồn expected và khả năng báo trùng khi nhiều alert cùng phát hiện một failure layer.

## 20. Ghi nhớ cốt lõi

**Cảnh báo vượt ngưỡng chỉ cho biết dữ liệu đang có đã vi phạm một điều kiện; nó không chứng minh dữ liệu luôn được thu thập đầy đủ.**

Những biểu thức nền tảng:

```promql
# 1. Một target vẫn được biết nhưng scrape thất bại:
up{job="node"} == 0

# 2. Toàn job không có up series nào:
absent(up{job="node"})

# 3. Toàn selector không có sample trong 10 phút:
absent_over_time(required_metric{job="node"}[10m])

# 4. Một target up nhưng metric bắt buộc vắng:
(up{job="node"} == 1)
unless on(job, instance)
required_metric{job="node"}

# 5. Một target up nhưng metric thiếu samples trong 10 phút:
(up{job="node"} == 1)
unless on(job, instance)
(count_over_time(required_metric{job="node"}[10m]) >= 10)

# 6. Target biến khỏi discovery nhưng vẫn nằm trong inventory:
expected_scrape_target_info == 1
unless on(cluster, job, instance)
up

# 7. Bản ghi batch success có dữ liệu nhưng đã quá hạn:
time() - last_success_timestamp_seconds > 26 * 3600
```

Các tên `required_metric`, `expected_scrape_target_info` và `last_success_timestamp_seconds` ở đây là **tên mô phỏng**, không bảo đảm có trong Prometheus thực tế. Chúng cần thay bằng metrics exporter/inventory đã instrument và kiểm chứng.

Muốn alert đáng tin cậy, phải có **tập đối tượng kỳ vọng**, **khóa labels ổn định**, **hiểu thời gian mẫu**, **biết ngữ nghĩa metric** và **giám sát chính pipeline cảnh báo**.

## 21. Tài liệu tham khảo

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, `keep_firing_for`, labels/annotations, pending/firing, Alertmanager.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent`, `absent_over_time`, `present_over_time`, `count_over_time`, `timestamp` và `time`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selectors, lookback, staleness, time evaluation và nhãn.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): comparison filtering, `bool`, `unless on(...)`, `or`, `and` và vector matching.
- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule group evaluation, limit, query offset và missed evaluations.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, `alert_rule_test`, `promql_expr_test`, cú pháp `stale` và `_`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant query, range query, `/api/v1/targets`, `/api/v1/alerts` và `/api/v1/rules`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape jobs, discovery, relabeling và thời gian thu thập.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): routing, silencing, inhibition, grouping và receiver notifications.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): labels ổn định và cardinality để tránh cảnh báo trùng hoặc mất match.
