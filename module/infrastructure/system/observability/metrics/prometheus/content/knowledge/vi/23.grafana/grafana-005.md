# Chọn đơn vị, chú giải và cách biểu diễn dữ liệu thiếu

## Mục tiêu bài học

Một dashboard Grafana có thể dùng đúng PromQL mà vẫn khiến người xem hiểu sai. Ví dụ:

- `rate(http_requests_total[5m])` được tính bằng **request/giây** nhưng panel ghi “requests” làm người dùng tưởng đây là tổng request.
- Một tỷ lệ lỗi bằng `0.025` được hiển thị là “0.025%”, trong khi đúng ra là **2,5%** nếu dùng thang fraction 0–1.
- Hai series `instance` khác nhau cùng có legend “CPU” nên không thể biết đường nào thuộc host nào.
- Một exporter ngừng gửi số liệu trong 10 phút, nhưng biểu đồ được **nối đường qua khoảng trống**, tạo cảm giác hệ thống hoạt động bình thường.
- Một Stat panel hiện `0` cho ô không có dữ liệu, khiến đội vận hành tưởng lỗi thật bằng 0.

Những vấn đề này nằm giữa **ngữ nghĩa dữ liệu**, **PromQL trả kết quả** và **cách Grafana trình bày**, không thể giải quyết chỉ bằng chọn một màu sắc đẹp.

Bài thuộc chương **Grafana** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Module bao quát vận hành Prometheus từ mô hình metrics theo chuỗi thời gian, scrape, service discovery và relabeling tới PromQL, recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality. Trọng tâm của bài này là **chọn đơn vị đúng, chú giải giúp nhận diện đối tượng, và thể hiện dữ liệu thiếu mà không đánh tráo thành giá trị khỏe mạnh**.

Sau bài học, bạn có thể:

1. Phân biệt **giá trị PromQL**, **đơn vị và thang đo thực**, và **đơn vị định dạng** của panel.
2. Cấu hình `Standard options → Unit / Decimals / Display name / No value`, sử dụng field overrides khi các series có ý nghĩa khác nhau.
3. Chọn đúng `percent (0.0–1.0)` hoặc `percent (0–100)`; hiểu bytes, bits, seconds, milliseconds, requests/s, CPU cores và Unix timestamps.
4. Thiết kế legend theo `job`, `instance`, `cluster`, `namespace`, `route`; phân biệt tên qua Prometheus query editor và display name của field.
5. Dùng legend List/Table, các giá trị `Last`, `Min`, `Max`, `Mean` và hiểu khi nào chúng gây hiểu nhầm.
6. Phân biệt **sample có giá trị 0**, **null**, **NaN**, **không có series**, **stale sample**, và **lỗi query/datasource**.
7. Thiết kế khoảng trống dữ liệu bằng `Connect null values`, `Disconnect values`, `Show points` và `No value` mà không che mất sự cố giám sát.
8. Sử dụng `up`, `absent`, `absent_over_time`, `unless`, `count_over_time` và tuổi heartbeat để tạo **bằng chứng dữ liệu có mặt** song song với các panels giá trị.
9. Kiểm chứng dữ liệu bằng Grafana Explore/Query Inspector và so kết quả với Prometheus API, tránh nhầm query step, `$__rate_interval` và số lần scrape.

> **Lưu ý phiên bản:** Bài mô tả các khái niệm và tên tùy chọn trong tài liệu **Grafana hiện hành**; vị trí một số nút, chế độ legend, màu sắc và loại visualization có thể đổi theo phiên bản hay plugin. Luôn xác minh panel thật của đội mình. Những metric names không có trong bộ metrics mặc định được đánh dấu là **minh họa**, không giả định tự tồn tại trong TSDB.

## 1. Ba lớp cần phân biệt trước khi chỉnh dashboard

```mermaid
flowchart LR
    A["Exporter: Counter/Gauge/Histogram + labels"] --> B["Prometheus scrape, TSDB"]
    B --> C["PromQL: rate / ratio / quantile / aggregate"]
    C --> D["Grafana data frame: thời gian, series, giá trị"]
    D --> E["Unit / Display name / Legend / Null behavior"]
    E --> F["Time series / Stat / Table / Gauge"]
    F --> G["Người trực vận hành hiểu hệ thống"]
```

### 1.1. Lớp metric — thứ thực sự đã được đo

```text
http_requests_total{cluster="prod-a",job="api",instance="api-1:8080"} 12000
node_memory_MemAvailable_bytes{instance="node-1:9100"} 8589934592
local_backup_last_success_timestamp_seconds{task="daily-backup"} 1796100000
```

Các số là **dữ liệu minh họa**. Ở lớp này:

- `http_requests_total` là Counter, số lần request tích lũy; không phải requests/giây.
- `node_memory_MemAvailable_bytes` là Gauge, số **bytes** còn khả dụng tại thời điểm scrape.
- `local_backup_last_success_timestamp_seconds` là Gauge lưu **Unix seconds** của một sự kiện nghiệp vụ; khác timestamp của mẫu được scrape.

### 1.2. Lớp PromQL — thứ dữ liệu đã được biến đổi thành

```promql
# Requests/giây.
sum by (cluster, job) (
  rate(http_requests_total[5m])
)

# Dung lượng GiB nếu chủ đích chuyển ngay trong query.
node_memory_MemAvailable_bytes / 1024^3

# Tuổi của backup success, đơn vị seconds.
time() - local_backup_last_success_timestamp_seconds
```

Nếu query đã **chia bytes cho 1024³**, kết quả là **GiB**. Nếu sau đó panel lại chọn đơn vị `bytes (IEC)`, Grafana sẽ hiểu số `8` là 8 bytes và hiển thị khác mong đợi. Đây là lỗi **chuyển đổi hai lần hoặc chọn sai base unit**.

### 1.3. Lớp Grafana — đổi **cách hiển thị**, không tự sửa dữ liệu

Theo tài liệu Grafana, `Standard options` thay đổi cách field được **hiển thị**. Việc chọn `Unit = bytes`, `Unit = percent`, `Decimals = 2` hoặc `Display name` không tự làm Prometheus tính lại `rate`, không bổ sung sample còn thiếu và không sửa nhãn sai trong TSDB.

Ví dụ một kết quả PromQL trả `0.025`:

| Query thật trả | Unit hiển thị | Ý nghĩa người xem thấy |
|---:|---|---|
| `0.025` | Percent (0.0–1.0) | **2.5%** |
| `0.025` | Percent (0–100) | **0.025%** |
| `2.5` | Percent (0–100) | **2.5%** |
| `2.5` | Percent (0.0–1.0) | **250%** |

Lựa chọn phải dựa trên **biểu thức trả về**, không dựa vào việc dashboard designer muốn nhìn con số nào.

## 2. Thiết lập Unit: xác nhận đại lượng, thang và thời gian

### 2.1. Đường đi trong panel editor

Với panel `Time series`, `Stat`, `Gauge` hoặc `Table` có hỗ trợ Standard options:

1. Mở dashboard và chọn panel cần chỉnh → **Edit**.
2. Xem Query để biết chính xác biểu thức PromQL và datasource.
3. Trong phần **Standard options**, chọn **Unit** phù hợp với **giá trị query hiện đang trả**.
4. Chỉnh **Decimals**, **Display name**, **No value** và min/max khi cần.
5. Nếu một panel chứa các fields khác đơn vị, tạo **Overrides** theo field name, regex, query hoặc label để mỗi field có unit phù hợp.
6. Xem cả tooltip, legend, y-axis và Stat values trước khi **Save** dashboard.

Chú ý: chọn Unit **không sửa raw time series** trong Prometheus. Nếu muốn đổi giá trị thực (ví dụ seconds → milliseconds cho một recording rule), phải làm phép toán đúng ở PromQL hoặc downstream transformation và cập nhật unit tương ứng.

### 2.2. Bảng tra nhanh đơn vị nên chọn

| Đại lượng/PromQL | Đơn vị raw/query | Gợi ý Unit trong Grafana | Lỗi thường gặp |
|---|---|---|---|
| `node_memory_MemAvailable_bytes` | **bytes** | Bytes (IEC), tự hiển thị MiB/GiB | Chia `1024³` rồi vẫn chọn Bytes. |
| `rate(node_network_receive_bytes_total[5m])` | **bytes/s** | Bytes/sec (IEC hoặc SI theo quy ước) | Dùng Bits/sec mà không biết Grafana đổi cách định dạng. |
| `8 * rate(..._bytes_total[5m])` | **bits/s** | Bits/sec | Nhân 8 rồi lại tính chuyển bit một lần nữa. |
| `rate(http_requests_total[5m])` | **requests/s** | Requests/sec hoặc đơn vị `/s` phù hợp | Ghi Requests tổng. |
| `increase(http_requests_total[1h])` | **requests trong 1h** | Requests/none (count) | Ghi requests/s. |
| `histogram_quantile(0.95, ...)` từ seconds histogram | **seconds** | Time → seconds (hiển thị ms khi nhỏ) | Chọn milliseconds khi query đang trả seconds. |
| `time() - last_success_timestamp_seconds` | **seconds duration** | Duration (seconds) | Chọn Date/time timestamp. |
| `last_success_timestamp_seconds` | **Unix seconds absolute** | Date/time theo Unix seconds | Chọn duration và đọc nhầm. |
| `sum(rate(node_cpu_seconds_total{mode!="idle"}[5m]))` | **CPU seconds/s ≈ cores** | None / CPU cores (custom label) | Hiển thị % cho giá trị cores. |
| `1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m]))` | **fraction 0–1** | Percent (0.0–1.0) | Percent (0–100) khi chưa nhân 100. |
| `100 * (1 - avg(rate(...)))` | **percent 0–100** | Percent (0–100) | Chọn Percent (0.0–1.0). |
| `up` | **0 hoặc 1** | None/short; Value mappings `0→DOWN,1→UP` | Dùng % và suy ra service health. |

Lưu ý: tên từng Unit trong dropdown có thể hiển thị khác nhau theo phiên bản Grafana; chọn **đúng họ và thang** của đơn vị, không chỉ khớp phần chữ.

### 2.3. Bytes, KiB/MiB/GiB và bits

`node_memory_MemAvailable_bytes = 8589934592` tương ứng **8 GiB** vì `1 GiB = 1024³ bytes`.

Hai cách biểu diễn hợp lý:

```promql
# Đề xuất: giữ đúng base unit từ exporter.
node_memory_MemAvailable_bytes{job="node"}
```

Trong Grafana chọn **Bytes (IEC)**, panel có thể định dạng giá trị thành `8 GiB`. Hoặc:

```promql
# Đã chuyển đơn vị ở lớp PromQL.
node_memory_MemAvailable_bytes{job="node"} / 1024^3
```

Lúc này query trả số `8` theo GiB; chọn **custom unit GiB** hoặc tên trục ghi GiB một cách rõ ràng, **không chọn Bytes**.

Với network traffic, phân biệt:

```promql
# Bytes/giây.
rate(node_network_receive_bytes_total{device="eth0"}[5m])

# Bits/giây.
8 * rate(node_network_receive_bytes_total{device="eth0"}[5m])
```

Nếu Grafana định dạng bytes/s dưới dạng bits/s, hãy kiểm tra phần chuyển thang có thực hiện phép nhân 8 ở tầng hiển thị trước khi thêm `*8` ở PromQL. **Không tính hai lần**.

### 2.4. CPU: cores khác percent của một host

```promql
sum by (instance) (
  rate(node_cpu_seconds_total{mode!="idle"}[5m])
)
```

Tổng qua nhiều CPU cores có thể là `2.3`, nghĩa là tương đương **2,3 cores sử dụng**; nó không có nghĩa **230% CPU utilization của toàn host** theo cách so 0–100%.

Nếu muốn tỷ lệ trung bình busy của mỗi CPU:

```promql
1 -
avg by (instance) (
  rate(node_cpu_seconds_total{mode="idle"}[5m])
)
```

Kết quả là **fraction** thường nằm trong khoảng 0–1; Grafana nên chọn Percent (0.0–1.0). Với host có nhiều cores, tỷ lệ này cho biết mức sử dụng trung bình trên các CPU samples đang có, không phải số cores tuyệt đối. Cần xử lý scrape labels và hoạt động hotplug nếu muốn giám sát chính xác.

### 2.5. Histogram quantile là thời gian, không phải tỷ lệ %

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Kết quả `0.28` là **ước lượng p95 latency = 0,28 giây**, không phải “95%”, “0,28%”, hoặc “28%”. Tham số `0.95` trong hàm xác định **vị trí quantile**, còn giá trị trả có **đơn vị quan sát gốc**.

Native histogram khác classic ở bước tổng hợp (không có `le`):

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Nếu metric là native histogram Counter đo seconds, kết quả vẫn là **seconds**. Chọn Unit thời gian (seconds), hoặc nhân 1000 trong query rồi chọn milliseconds, không cả hai.

### 2.6. Unix timestamp khác duration và sample timestamp

```promql
local_backup_last_success_timestamp_seconds{task="daily-backup"}
```

Trả Unix seconds của **lần hoàn thành nghiệp vụ**; chọn Date/time theo Unix seconds nếu muốn thấy ngày giờ cuối thành công.

```promql
time() -
local_backup_last_success_timestamp_seconds{task="daily-backup"}
```

Trả **số seconds đã trôi qua** kể từ khi hoàn thành; chọn Duration (seconds), không chọn Date/time.

Ngoài ra:

```promql
time() - timestamp(local_backup_last_success_timestamp_seconds)
```

đo **độ tuổi sample đang được Prometheus chọn**, không phải độ tuổi sự kiện backup. Hai con số có thể rất khác nếu exporter phát lại một giá trị timestamp cũ trong mỗi scrape.

## 3. Decimals, min/max, thresholds và các lựa chọn hình thức

### 3.1. Số chữ số thập phân không tăng độ chính xác

`Decimals = 2` biến một con số như `0.123456` thành hiển thị `0.12` ở đơn vị đang chọn. Nhưng nó không làm mất phần thập phân khỏi **giá trị PromQL lưu trong TSDB**. Ngược lại, `Decimals = 6` cũng không làm phép nội suy histogram chính xác hơn.

Ví dụ:

| Giá trị PromQL | Unit | Decimals | Hiển thị minh họa |
|---:|---|---:|---|
| `0.2547` | Percent (0–1) | 1 | `25.5%` |
| `0.2547` | Percent (0–1) | 3 | `25.470%` |
| `0.38244` | Seconds | 1 | Có thể tự đổi sang `382.4 ms` tùy formatter |
| `8589934592` | Bytes (IEC) | 2 | `8.00 GiB` |

Nếu dashboard dùng thresholds sát nhau, không được giả định giá trị đã được làm tròn trong legend cũng chính là giá trị mà rule alert hoặc PromQL dùng để so sánh.

### 3.2. Min, Max và màu không biến dữ liệu vượt ngưỡng thành an toàn

Trong `Standard options`, **Min/Max** ảnh hưởng đến thang hiển thị, màu theo tỷ lệ hoặc các visualization kiểu Gauge/Bar gauge; chúng không mặc nhiên cắt/clamp giá trị thật trong Prometheus.

Ví dụ CPU percent panel có `Min=0, Max=100` với dữ liệu theo thang **0–100**. Nếu query raw trả fraction 0–1 mà bạn đặt Max=100, gauge có thể nhìn gần như trống dù CPU đang 90%. Hãy quyết định **thang PromQL** trước rồi thiết lập Min/Max tương ứng:

| Query CPU trả | Unit | Min / Max phù hợp |
|---|---|---|
| `0.9` | Percent (0–1) | Thang raw 0–1, hoặc auto khi hợp lý |
| `90` | Percent (0–100) | Thang raw 0–100 |

Thresholds hiển thị đỏ/vàng cũng cần cùng **thang raw** của giá trị field. Một mốc 0.9 trong fraction khác hẳn 90 trong percent 0–100. Với alerting rules của Prometheus, ngưỡng được quyết định bởi **PromQL trong rule**, không được thay đổi chỉ bằng chỉnh màu panel.

### 3.3. Trục Y: một hay hai đơn vị?

Một panel có:

```promql
# Query A: throughput requests/s.
sum by (job) (rate(http_requests_total[5m]))

# Query B: p95 latency giây.
histogram_quantile(0.95, sum by(job,le)(rate(http_request_duration_seconds_bucket[5m])))
```

Hai giá trị **khác đại lượng**: số requests/s và thời gian seconds. Đặt cả hai trên **cùng trục Y** mà không giải thích dễ gây hiểu nhầm:

- Ưu tiên **hai panels riêng**: Throughput và p95 latency.
- Nếu cần tương quan trên cùng panel, dùng **Field overrides** để gán Unit/Axis placement riêng, có **nhãn trục Y** rõ ràng và màu/line style khác nhau.
- Không dùng `Stack series` cho dữ liệu khác đơn vị; cộng requests/s với seconds không có nghĩa toán học.

### 3.4. Field overrides áp dụng cho một nhóm fields

Các cách chọn đối tượng override thường gồm: theo **field name**, **regex field name**, **query** hoặc **field type**. Sử dụng khi một panel trả nhiều series có các đơn vị khác nhau hoặc một series cần định dạng riêng.

Ví dụ panel có Query A trả `cpu_busy_ratio` và Query B trả `memory_available_bytes`:

- Query A → Unit **Percent (0–1)**.
- Query B → Unit **Bytes (IEC)** và có thể dùng trục Y bên phải.
- Chọn legend rõ ràng `CPU busy · instance` và `Mem available · instance`.

**Không** áp một Unit vào tất cả fields nếu chúng khác ngữ nghĩa; `Standard options` mặc định tác động lên tất cả fields tương ứng, còn overrides điều chỉnh theo từng nhóm.

## 4. Chú giải (legend): muốn đọc được phải biết series thuộc ai

### 4.1. Một metric name không đủ phân biệt nhiều time series

Ví dụ query:

```promql
sum by (cluster, job, instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

có thể trả:

```text
{cluster="prod-a",job="api",instance="api-1:8080"} 125
{cluster="prod-a",job="api",instance="api-2:8080"} 90
{cluster="prod-b",job="api",instance="api-1:8080"} 70
```

Nếu legend chỉ hiển thị `api`, ba đường **trùng tên** và người xem không thể nhận biết `api-1` tại prod-a khác `api-1` tại prod-b. Tệ hơn, khi xảy ra sự cố on-call có thể mở nhầm cluster.

Legend hữu ích cần phản ánh **đơn vị thực thể và nhãn phân biệt**:

```text
prod-a / api-1:8080
prod-a / api-2:8080
prod-b / api-1:8080
```

### 4.2. Legend ở Prometheus query editor: Auto, Verbose, Custom

Trong Grafana Prometheus datasource query editor có các chế độ:

| Chế độ | Hành vi | Khi nào nên chọn |
|---|---|---|
| **Auto** | Hiển thị các nhãn giúp phân biệt series, có thể ẩn nhãn chung | Dashboard đơn giản, ít series. |
| **Verbose** | Hiển thị tên và giá trị nhiều nhãn hơn | Debug nhãn, thay đổi label schema. |
| **Custom** | Tự chọn template như `{{cluster}} / {{instance}}` | Panel dùng trong vận hành, cần tên ổn định dễ hiểu. |

Ví dụ custom legend:

```text
{{cluster}} / {{instance}}
```

Với các series ví dụ, nó tạo chú giải theo cluster và instance. Một số query editor versions có thể dùng tên `Legend` hoặc `Legend format`; cú pháp placeholder `{{label_name}}` thường được hỗ trợ với Prometheus datasource.

**Quan trọng:** Legend format trong query editor chỉ đổi **tên hiển thị**, không thêm `cluster` hay `instance` vào kết quả PromQL nếu chúng đã bị `sum by(job)` loại bỏ.

### 4.3. Cái giá của việc bỏ nhãn trước khi hiển thị

```promql
# Chỉ còn job ở output:
sum by (job) (
  rate(http_requests_total[5m])
)
```

Sau phép tổng hợp này, legend `{{cluster}} / {{instance}}` **không thể hiện đúng** vì PromQL không còn hai nhãn đó. Bạn phải sửa grouping nếu muốn biểu đồ so sánh per-instance:

```promql
sum by (cluster, job, instance) (
  rate(http_requests_total[5m])
)
```

Vì vậy xây legend là một cách **kiểm tra hợp đồng nhãn**: nếu không đủ labels định danh, phải xem lại câu hỏi nghiệp vụ và PromQL, không điền thủ công một tên sai cho tất cả series.

### 4.4. Chọn đúng nhãn để không tạo chú giải dài vô ích

Không cần hiển thị mọi nhãn do Prometheus scrape:

```text
{cluster="prod-a",environment="production",job="api",instance="api-1:8080",
 service="api",endpoint="metrics",replica="prom-a",pod_uid="..."}
```

Nếu bảng hiện có hàng trăm series, legend chứa tất cả labels sẽ rất khó đọc. Chọn khóa xác định đúng thứ người xem cần:

- Per-instance: `{{cluster}} / {{instance}}`.
- Per-Pod: `{{cluster}} / {{namespace}} / {{pod}}`.
- Per-route: `{{job}} · {{route}}`, có thể thêm `cluster` nếu multi-cluster.
- Per-service: `{{cluster}} / {{namespace}} / {{service}}`.
- Per-HTTP status class: `{{job}} · {{status}}` (nếu query còn nhãn `status`).

Tránh đưa `request_id`, `session_id` hoặc `user_id` vào nhãn metric chỉ để legend chi tiết hơn: các nhãn biến động cao sẽ gây **cardinality explosion** từ lúc ingest, và có thể làm lộ định danh không cần thiết trên dashboard.

### 4.5. Thiết kế legend cho nhiều clusters và nhiều tenants

Nếu `instance` là một IP nội bộ, hai cluster có thể cùng `instance="10.0.0.8:9100"`. Một legend chỉ `{{instance}}` sẽ **trùng**.

```text
prod-a / 10.0.0.8:9100
prod-b / 10.0.0.8:9100
```

Trong multi-tenant, có thể cần cả `tenant` để định danh, nhưng chỉ hiển thị những thông tin mà người dùng dashboard có quyền xem. Cấu hình chú giải **không thay thế** phân quyền datasource/tenant ở backend.

### 4.6. Display name trong Standard options và biến field của Grafana

Ngoài Legend format của Prometheus query editor, Grafana có **Standard options → Display name** cho field, hỗ trợ các biểu thức theo field metadata. Một số ví dụ từ tài liệu:

| Cú pháp Display name | Ý nghĩa |
|---|---|
| `${__field.name}` | Tên field gốc, không kèm labels |
| `${__field.displayName}` | Tên field theo cách mặc định gồm ngữ cảnh labels |
| `${__field.labels}` | Các labels của field |
| `${__field.labels.instance}` | Chỉ giá trị label `instance` |
| `${__field.labels.cluster} / ${__field.labels.instance}` | Ghép cluster/instance khi hai label tồn tại |
| `${__field.labels.__values}` | Danh sách các label values |

Ví dụ viết trong ô Display name:

```text
CPU · ${__field.labels.cluster} / ${__field.labels.instance}
```

Trên field có cả cluster và instance, panel có thể hiển thị `CPU · prod-a / node-1:9100`.

**Lưu ý:** cú pháp `{{instance}}` trong **Prometheus legend template** không phải cú pháp `${__field.labels.instance}` ở **Grafana Display name**. Dùng đúng chỗ, tránh sao chép nhầm.

### 4.7. Thứ tự ưu tiên và cách debug legend

Một query có thể đồng thời có:

- Prometheus query editor **Custom Legend**.
- Standard options **Display name**.
- Một hoặc nhiều **Field overrides** đổi Display name.
- **Transformations** đổi tên field.

Khi legend hiển thị khác dự kiến, hãy kiểm tra **cả các tầng** theo thứ tự cấu hình panel. Một override cụ thể có thể làm người xem không thấy tên từ query legend.

Không cố tạo hai series trùng legend rồi tin rằng chúng cũng là cùng series trong TSDB. Tên chú giải là **presentation metadata**; định danh time series Prometheus vẫn dựa trên metric name và tập nhãn thực.

## 5. Legend List, Table, Placement và Values

### 5.1. List so với Table

Với visualization **Time series**, phần `Legend` có thể chọn:

- **Visibility:** bật/tắt chú giải.
- **Mode = List:** danh sách tên series, gọn và dễ nhìn.
- **Mode = Table:** bảng tên series kèm các số thống kê được chọn.
- **Placement = Bottom/Right:** chọn vị trí.
- **Values:** thêm các phép tính như Last, Min, Max, Mean theo options khả dụng.
- **Limit/Overflow/Width:** kiểm soát số mục và không gian chú giải khi có nhiều series.

Một panel có 4 series với legend dài thường phù hợp List/Bottom; một panel chẩn đoán 15 instances có thể phù hợp Table/Right kèm `Last` và `Max` để so sánh.

### 5.2. Những con số trong legend là thống kê trên **các data points panel nhận**

Giả sử panel tải một khoảng thời gian và có samples:

```text
Instance A CPU%:
12:00 → 40
12:01 → 80
12:02 → 60
```

Một legend Table có thể hiển thị:

| Calculation | Minh họa | Ý nghĩa |
|---|---:|---|
| Last | 60 | Mẫu cuối trong dữ liệu có sẵn |
| Min | 40 | Giá trị nhỏ nhất trong vùng thời gian panel lấy |
| Max | 80 | Giá trị lớn nhất trong vùng thời gian panel lấy |
| Mean | 60 | Trung bình **các điểm dữ liệu được đưa vào phép tính** |

Với query `rate` hay `histogram_quantile`, `Mean` của nhiều điểm theo thời gian **không tự đồng nghĩa** với mean latency hoặc mean của mọi request. Nó có thể là **trung bình các p95 theo thời điểm**, không phải p95 tổng hợp của toàn khoảng.

### 5.3. Last và Last (not null) có thể che dữ liệu thiếu

Một series:

```text
12:00 → 10
12:01 → 12
12:02 → null
12:03 → null
```

Tùy reducer mà panel hỗ trợ:

- **Last** có thể phản ánh giá trị cuối là `null`.
- **Last (not null)** có thể vẫn hiện `12` mặc dù **hai mốc sau không có số đo**.

Vì vậy Stat panel dùng “Last non-null” cho health metric có thể cho người xem cảm giác tình trạng **hiện tại** vẫn là 12 dù dữ liệu cuối cùng đã cũ. Khi cần freshness, bổ sung panel `up`, `timestamp(metric)`, `time()-timestamp(metric)` hoặc cảnh báo thiếu raw samples.

### 5.4. Sorting trong Table không phải “Top N theo PromQL”

Trong Legend Table, người xem có thể sort theo Last/Max. Đây là **sắp xếp hiển thị** những series đã được query trả về, không tương đương tạo truy vấn:

```promql
topk(5, some_metric)
```

`topk(5,...)` loại bớt phần tử trong **PromQL** tại từng evaluation timestamp; còn sort legend chỉ sắp thứ tự các rows đã hiện diện. Nếu trên range query bạn dùng `topk(5,...)`, membership Top 5 có thể thay đổi theo thời gian và biểu đồ có **hơn 5 đường**.

### 5.5. Tránh quá nhiều đường và chú giải trùng

Nếu có hàng trăm containers:

- Dùng dashboard variables `cluster`, `namespace`, `job` để thu hẹp truy vấn theo nhu cầu.
- Dùng `sum by(...)` đúng mức: per-service vs per-instance.
- Dùng label/field visibility filter **chỉ để tập trung quan sát** khi dữ liệu vẫn cần đầy đủ trong panel.
- Không tin rằng việc ẩn series trong legend làm giảm chi phí Prometheus query; dữ liệu đã được lấy để hiển thị/khử hiển thị.
- Xem xét recording rules cho các truy vấn aggregate dùng lặp lại.

Tóm lại, legend tốt **không phải dài nhất**, mà là **đủ phân biệt các series có ý nghĩa**, ổn định giữa các lần xem và đọc được khi hệ thống có vấn đề.

## 6. “Dữ liệu thiếu” có ít nhất sáu trạng thái khác nhau

Trước khi cấu hình cách vẽ null, phải hiểu **nguồn gốc** của khoảng trống. Một chart không có đường chưa chắc là lỗi exporter; một đường liên tục chưa chắc nghĩa là không có mất mẫu.

| Trạng thái | Prometheus/Grafana có gì? | Ví dụ | Cách phản ánh nên cân nhắc |
|---|---|---|---|
| **Zero thật** | Một sample hợp lệ giá trị `0` | Queue depth = 0; error rate = 0 | Vẽ đường ở 0, hiện `0` có đơn vị. |
| **Null trong data frame** | Field có mốc nhưng giá trị null | Một nguồn SQL điền NULL ở một bucket thời gian | Vẽ khoảng trống hoặc biểu diễn thiếu, không tự nhận 0. |
| **Không có sample ở một số timestamps** | Series có điểm đầu và cuối, nhưng giữa không có điểm | Target chỉ scrape được hai lần trong 10 phút | Kiểm tra timestamp, query step; có thể dùng disconnect threshold. |
| **Một series biến mất** | Các series khác vẫn tồn tại, series này không có dữ liệu hiện tại | Pod bị xóa; exporter metric bị drop | Hiển thị tình trạng metric/target và xác minh expected inventory. |
| **Toàn selector không có series** | Query trả vector/matrix rỗng | Sai metric name, job được scale-to-zero hoặc discovery lỗi | Panel No data là cảnh báo **chưa rõ nguyên nhân**, cần kiểm tra query. |
| **NaN / ±Inf / lỗi query** | Giá trị không hữu hạn hoặc datasource query lỗi | Chia 0, biểu thức histogram không hỗ trợ, timeout | Phân biệt với null, xem Query Inspector, sửa query/nguồn. |

### 6.1. Zero mang thông tin; missing mang **sự thiếu bằng chứng**

```text
12:00  metric = 5
12:01  metric = 0     ← Có số đo, kết quả thật bằng zero.
12:02  không sample   ← Không biết giá trị thực lúc 12:02.
12:03  metric = 7
```

Nếu dashboard điền 0 tại 12:02, người xem có thể kết luận queue đã hết việc hoặc số request về 0 khi thực tế exporter không phát được dữ liệu. Vấn đề nghiêm trọng hơn khi:

- Error rate bị điền 0 → hệ thống bị tưởng là **không có lỗi**.
- CPU usage bị điền 0 → node bị tưởng là **nhàn rỗi**.
- Capacity bị điền 0 → có thể tạo **cảnh báo cạn dung lượng giả**.
- Counter rate bị điền 0 → sai đồ thị tải và tích phân lưu lượng.

Nguyên tắc là **không suy ra zero từ thiếu quan sát**, trừ khi nghiệp vụ và baseline cho phép.

### 6.2. Khi nào zero có thể là kết quả hợp lệ dù series gốc không xuất hiện?

Một exporter có thể chỉ tạo Counter `http_requests_total{status="500"}` sau khi **đã từng có** request 500. Nếu chưa từng có lỗi, series này chưa tồn tại. Dashboard muốn hiển thị lỗi/s = 0 cần một baseline **chứng minh service có mặt** và một quy tắc dữ liệu rõ ràng.

Ví dụ về lựa chọn có chủ đích:

```promql
sum by (job, instance) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
or on (job, instance)
0 * (up{job="api"} == 1)
```

Truy vấn có thể cung cấp 0 cho các target `up=1` mà không có lỗi 5xx series, **nếu** instrumentation thực sự cho phép diễn giải không có 5xx series là không có 5xx requests. Nó **không** sửa được trường hợp collector/exporter ngừng phát lỗi 5xx sai cách trong khi scrape vẫn trả thành công.

**Giới hạn:** Đây là phép toán số/tập hợp từ PromQL, không phải cài đặt `No value` ở Grafana; nó tạo **phần tử dữ liệu** 0 có nhãn rõ ràng ở query. Phải triển khai cảnh báo telemetry nếu thiếu series còn có thể là sự cố.

### 6.3. Dữ liệu missing có thể do **thời gian** chứ không phải null value

Prometheus range query đánh giá một instant expression theo nhiều mốc `start + n × step`. Nếu tại một mốc biểu thức không trả series A thì panel có thể:

- Không có hàng dữ liệu cho A ở mốc đó.
- Có một null sau khi Grafana căn chỉnh nhiều fields/data frames theo timeline.
- Có đoạn nối giữa hai points còn lại, tùy cách visualization xử lý gaps.

Do đó **Connect null values = Never** có thể chưa đủ để ép đường đứt ở mọi khoảng mất sample nếu trong dữ liệu không có điểm null tường minh giữa hai điểm. Khi cần thể hiện khoảng giãn thời gian đáng ngờ giữa hai mẫu, xem **Disconnect values** và kiểm tra raw timestamps.

## 7. Cách biểu diễn khoảng trống trên Time series

### 7.1. `Connect null values`: Never, Always, Threshold

Trong Time series panel, phần **Graph styles → Connect null values** có ba lựa chọn:

| Chế độ | Hành vi hiển thị | Rủi ro/ứng dụng |
|---|---|---|
| **Never** | Giữ đường đứt ở các khoảng null/gaps được nhận diện | Lựa chọn dễ kiểm toán khi đang theo dõi telemetry loss. |
| **Always** | Nối đường qua các nulls đã có giữa những điểm quan sát | Có thể che dấu khoảng mất đo. |
| **Threshold** | Nối những khoảng trống nhỏ, ngắt những khoảng vượt threshold | Hợp lý khi chấp nhận jitter ngắn nhưng không muốn che gap lớn. |

Ví dụ:

```text
Thời gian:      12:00    12:01    12:02    12:03    12:04
Giá trị:           10       11     null     null       18

Never:         ●──●               ●
Always:        ●──●───────────────●
Threshold:     tùy ngưỡng khoảng gap đã chọn
```

Đây là **sơ đồ trực quan**, không phải các điểm liên tục được Prometheus đo và lưu. Khi kết nối null, Grafana **chỉ nối đoạn vẽ**, không tự tạo raw samples ở 12:02, 12:03 trong TSDB.

**Khuyến nghị mặc định cho dashboard hạ tầng:** giữ các khoảng thiếu có ý nghĩa vận hành được nhìn thấy. Chỉ chọn Always khi biết dữ liệu có bản chất sparse và đường nối là một lựa chọn trình bày đã được giải thích.

### 7.2. `Disconnect values`: khi chỉ có hai điểm cách xa nhau

Giả sử data frame chỉ còn:

```text
12:00 → 10
12:01 → 11
12:12 → 18
```

Không có các hàng null tại 12:02–12:11. Một visualization có thể vẽ đoạn thẳng nối từ 12:01 đến 12:12, khiến người xem tưởng có đo liên tục.

Tùy phiên bản, **Disconnect values → Threshold** cho phép ngắt đường khi khoảng cách giữa hai điểm vượt ngưỡng. Trong ví dụ scrape interval dự kiến 15s nhưng có khoảng cách 11 phút, một ngưỡng theo thời gian phù hợp có thể làm lộ đoạn mất đo.

Điều cần biết:

- `Connect null values` chủ yếu xử lý **những null/gaps đã được biểu diễn trong data frame**.
- `Disconnect values` giúp **ngắt những đoạn nối dài bất thường giữa các points** theo threshold.
- Cả hai là tùy chọn **hiển thị**, không tự sinh các alerts về missing data.
- Kiểm tra behavior trên **Grafana version và datasource thực tế**, bởi field null handling có thể phụ thuộc query result shape.

### 7.3. `Show points`, style Lines/Bars/Points và các giới hạn

Trong **Graph styles**:

- **Style = Lines** tốt cho xu hướng liên tục của Gauge/rate có nhiều samples.
- **Style = Points** giúp thấy các thời điểm **thật sự có sample**, hữu ích khi cần điều tra dữ liệu thưa hoặc irregular.
- **Style = Bars** phù hợp tổng số sự kiện theo từng bucket thời gian có ý nghĩa (ví dụ increase mỗi giờ); cần giải thích cách nhóm/cửa sổ để không hiểu thành raw event log.
- **Show points = Always/Auto/Never** quyết định có vẽ dấu điểm lên đường hay không.

Ví dụ khi debug scrape gaps, dùng **Lines + Show points = Always**, giảm line width hoặc dùng Points để kiểm tra timestamps. Nhưng lưu ý các points Grafana nhận có thể là **kết quả evaluation của range query**, không nhất thiết là mọi raw scrape sample từ exporter. Muốn thấy raw mẫu rõ hơn, phải dùng selector và query step/resolution phù hợp.

### 7.4. Chọn step/interpolation không thể bù dữ liệu không có

Một biểu đồ có `step=1m` trong khi scrape 15s có thể hiển thị một điểm mỗi phút từ PromQL, mặc dù raw data có nhiều hơn. Ngược lại `step=5s` không khiến Prometheus **tạo thêm raw scrape samples**.

Chọn interpolation `Smooth` hoặc `Linear` chỉ ảnh hưởng **hình dạng đoạn nối**, không có nghĩa giá trị bên trong khoảng đã được quan sát. Với các tín hiệu boolean/trạng thái như `up`, style **Steps** hoặc State timeline có thể phù hợp hơn đường cong Smooth vì không cần nội suy “up=0.5”.

### 7.5. Ví dụ đưa một gap hiện ra bằng hai panel

**Panel A — CPU busy:**

```promql
1 -
avg by (cluster, instance) (
  rate(node_cpu_seconds_total{mode="idle"}[$__rate_interval])
)
```

Chọn **Unit Percent (0–1)**, legend `{{cluster}} / {{instance}}`, không điền null bằng zero. Bật Points hoặc Disconnect threshold khi cần thấy gap.

**Panel B — Scrape health:**

```promql
up{job="node"}
```

Chọn Unit None, value mapping `0→DOWN`, `1→UP`, legend cùng khóa. Khi CPU vắng nhưng up vẫn 1, có thể là metric/collector/cửa sổ rate. Khi up=0, điều tra scrape; khi cả up vắng, điều tra discovery/labels/query source.

Panel B **không chứng minh CPU metric có mặt** — nếu cần bảo đảm nó, bổ sung một query presence cụ thể như mục 11.

## 8. `No value` và Value mappings: có ý nghĩa nhưng không tạo dữ liệu

### 8.1. Standard options → `No value`

Trong `Standard options`, Grafana có trường **No value** để chọn văn bản hiển thị khi một **field value trống hoặc null**. Mặc định thường là dấu gạch ngang `-`.

Ví dụ:

| Dữ liệu | No value tùy chọn | Hình thức |
|---|---|---|
| Field có `null` | `Chưa có dữ liệu` | Ô Stat/Table có thể hiện văn bản thay vì số |
| Field có `0` | Bất kỳ | Vẫn hiện số `0` theo Unit hoặc mapping |
| Field có `NaN` | Mapping `Special → NaN` | Có thể hiện `Không xác định` khi visualization hỗ trợ |
| Query **không trả field/series nào** | Không bảo đảm xử lý bằng No value như một field null | Có thể hiện panel `No data` hoặc trạng thái riêng |

**Không dùng `No value = 0`** khi 0 được hiểu là bình thường/khỏe mạnh. Đây chỉ là **chữ hiển thị** cho field trống, không có bằng chứng đã đo được 0.

### 8.2. Value mappings theo giá trị và trạng thái đặc biệt

Grafana có **Value mappings** để đổi số sang trạng thái trực quan:

```text
Metric: up{job="node"}

Value 1  → "UP"    / xanh
Value 0  → "DOWN"  / đỏ
Special Null → "NO DATA" / xám hoặc màu cảnh báo
```

Ở trường hợp này, không có sample `up` **không đồng nghĩa 0**. Nếu không còn field tương ứng, mapping Special Null có thể **không có ô để áp dụng**; hãy thiết kế dashboard health có nguồn expected inventory hoặc query absence riêng nếu cần.

### 8.3. Có nên dùng dấu gạch ngang, Unknown hay No data?

| Loại field | Cách thể hiện thiếu dữ liệu | Lý do |
|---|---|---|
| CPU, memory, disk, throughput | `No data`, `—`, `Unknown`, hoặc panel trạng thái rõ | Không suy luận thấp/cao khi chưa có phép đo. |
| Error rate | `Không có dữ liệu`, không dùng `0%` | 0% chỉ đúng khi có mẫu số và dữ liệu lỗi đáng tin cậy. |
| Batch last success timestamp | `Chưa từng thành công` khi biết rõ chưa có sự kiện | Phải có metric/sự kiện xác nhận never-run, không tự suy từ absence. |
| `up` | `DOWN` chỉ cho `0`; `UP` chỉ cho `1`; `UNKNOWN` cho missing | Phân biệt scrape failed và target mất discovery. |
| Queue depth | `0` nếu exporter xác nhận queue rỗng | Queue không có metric chưa chắc queue rỗng. |

### 8.4. Stat panel và reducer `Last (not null)`

Stat panel thường hiển thị một số nổi bật: Last/Last not null/Mean/Max của field. Nếu dùng **Last (not null)**, nó có thể tiếp tục hiển thị **giá trị cũ** trong khoảng thời gian dashboard đang tải, kể cả khi gần hiện tại đã thiếu sample.

Để không che dấu dữ liệu stale:

1. Kiểm tra **timestamp của sample cuối** trong Query Inspector/Explore.
2. Nếu cần, tạo một Stat riêng hiển thị `time() - timestamp(metric)` với Unit Duration.
3. Với critical targets, tạo alert **thiếu dữ liệu** riêng trên Prometheus/Grafana Alerting theo ngữ nghĩa phù hợp.
4. Có thể dùng time range ngắn hơn nếu câu hỏi thực sự là “hiện tại”, nhưng hãy hiểu rằng `step`, lookback và scrape interval vẫn tác động tới kết quả.

**Một ô Stat có số đẹp không chứng minh dữ liệu mới.** Đó là lý do nên xem cùng lúc value và freshness.

### 8.5. Transformations fill/reduce có thể thay đổi cách người dùng hiểu raw data

Một số data sources/query types hỗ trợ fill null bằng zero hoặc previous value; Grafana có transformations, Value mappings và reducers khác nhau. Tuy nhiên chúng không nên được dùng để **suy diễn một giá trị đo không có bằng chứng**.

Nếu cần filling có chủ đích:

- Tài liệu hóa **tại sao missing là zero** hoặc **tại sao giá trị được phép giữ nguyên**.
- Chỉ áp dụng ở bước có dữ liệu baseline đầy đủ; tránh tạo hàng giả cho cả những instances đã biến mất.
- Đặt tên panel rõ ràng như “Error count (missing error series treated as 0 when target UP)” nếu chính sách cho phép.
- Duy trì **Raw/Telemetry Health** view độc lập để không che việc collector mất mẫu.

Không đồng nhất `No value` với query fill, `Connect null`, hay transform **Fill missing values**: chúng can thiệp ở **những tầng khác nhau** và có hậu quả khác nhau.

## 9. Prometheus query step, scrape interval và vì sao biểu đồ có gaps

### 9.1. Scrape interval khác query evaluation step

Giả sử:

```text
Prometheus scrape interval = 15s
Dashboard time range      = 6 giờ
Grafana query step        = 1m
PromQL rate window        = 5m
```

Ở đây:

- Exporter gửi raw samples qua Prometheus scrape mỗi ~15 giây.
- Grafana gọi **range query**; Prometheus đánh giá biểu thức tại các mốc cách nhau ~1 phút.
- Tại mỗi mốc, `rate(counter[5m])` sử dụng các raw samples trong **cửa sổ nhìn ngược 5 phút**.
- Grafana nhận mỗi output timestamp là **một điểm đã tính**, không nhất thiết mọi raw sample.

```mermaid
flowchart TB
    A["Raw scrape 15s: • • • • • • • •"] --> B["rate(counter[5m]) tại nhiều mốc"]
    B --> C["Range query step=1m"]
    C --> D["Grafana nhận các điểm đã tính mỗi 1m"]
    D --> E["Unit/legend/gaps do panel quyết định"]
```

Nếu panel hiển thị một đường “phẳng hơn” khi chọn time range dài, có thể vì **step tăng/ít điểm được query**, chứ không phải exporter đã ngừng thay đổi. Kiểm tra **Query Inspector** để xem step thực sự và số điểm.

### 9.2. Vì sao `rate(counter[$__interval])` có thể rỗng?

`$__interval` là một biến Grafana được tính theo time range, độ rộng panel và query settings; nó thường được dùng cho grouping/resolution. Khi zoom vào một khoảng rất ngắn, biến này có thể **nhỏ hơn scrape interval** hoặc quá nhỏ để `rate` có đủ hai samples trong cửa sổ.

```promql
# Dễ thiếu ít nhất hai samples ở các mức zoom.
rate(http_requests_total[$__interval])
```

Nếu scrape mỗi 15 giây mà `$__interval` bằng 10 giây, nhiều mốc evaluation sẽ không chứa đủ hai Counter samples → output có thể rỗng.

### 9.3. Dùng `$__rate_interval` cho Prometheus rate/increase

Grafana cung cấp:

```promql
sum by (cluster, job) (
  rate(http_requests_total[$__rate_interval])
)
```

Theo tài liệu Grafana, `$__rate_interval` được thiết kế để tạo cửa sổ đủ rộng cho `rate()` và `increase()`, dựa trên **query interval và scrape interval**. Công thức khái quát:

```text
$__rate_interval = max($__interval + scrape_interval, 4 × scrape_interval)
```

Với scrape interval 15 giây, một cấu hình phổ biến có cửa sổ tối thiểu khoảng **60 giây**, nhưng giá trị thực còn tùy query interval. Chức năng này giúp tránh nhiều gaps do cửa sổ quá ngắn khi zoom.

**Giới hạn quan trọng:**

- `$__rate_interval` **không tạo raw samples mới** nếu exporter down.
- Nó không sửa nhãn bị sai hoặc target biến khỏi service discovery.
- Nó **không bắt buộc** phải bằng chính xác 5 phút; windows tự đổi khi người dùng zoom/time range thay đổi.
- Cửa sổ lớn hơn làm rate **ổn định** hơn nhưng có thể làm sự biến động tức thời khó quan sát.
- Với một recording rule đã tính `rate5m`, **không áp rate lần nữa** lên chuỗi recorded Gauge-like chỉ vì muốn dùng biến này.

Nếu bài toán cần một SLO alert với window **cố định** để so sánh nhất quán, dùng recording/alerting rules với cửa sổ được xác định rõ trong Prometheus; dashboard có thể dùng cách hiển thị động nhưng không thay định nghĩa cảnh báo.

### 9.4. Min step và Step trong query editor

Trong Prometheus query editor, **Min step** đặt giới hạn dưới cho interval giữa các điểm của query. Nó có thể ảnh hưởng query resolution và cách tính biến rate interval tùy phiên bản/configuration.

Ví dụ:

- Scrape interval thực: 30 giây.
- Grafana Prometheus datasource được cấu hình scrape interval: 15 giây.
- Nếu dùng mặc định sai, `$__rate_interval` có thể chọn window không phù hợp với dữ liệu thực.

Cần cấu hình scrape interval của datasource đúng với target mà query dùng, và kiểm tra **Min step theo query** khi targets có lịch scrape khác nhau. Trong một Prometheus có nhiều scrape jobs khác interval, không thể mặc định một thiết lập Min step tối ưu cho mọi panel.

### 9.5. Range vs Instant query trong Grafana

| Loại query | Ý nghĩa | Ví dụ dùng |
|---|---|---|
| **Range** | Đánh giá biểu thức nhiều lần trong khung thời gian với step | Time series CPU, throughput, p95 theo thời gian |
| **Instant** | Đánh giá biểu thức tại một thời điểm | Stat “up hiện tại”, bảng Top N **hiện tại**, label inventory |

Một Time series panel thường dùng **Range**; một Stat có thể dùng **Instant** khi cần trạng thái ở thời điểm hiện tại. Nếu dùng Range rồi reducer `Last (not null)`, hãy đảm bảo không vô ý lấy một số đo **cũ** từ cuối khung thời gian hiển thị.

### 9.6. Lookback và staleness của Prometheus

Một instant selector:

```promql
node_memory_MemAvailable_bytes{instance="node-1:9100"}
```

có thể dùng sample gần nhất trong lookback window (thường mặc định 5 phút) nếu nó chưa bị đánh dấu stale. Khi target bị xóa khỏi discovery hoặc scrape thất bại, Prometheus có semantics **staleness markers** để dừng chọn series.

Do đó:

- Range query có thể **còn hiển thị sample trước khi stale** ở một vùng lịch sử.
- Một target `up=0` có thể tồn tại trong khi memory metric đã biến mất.
- Nếu target không còn active discovery, ngay cả `up` có thể không còn series hiện hành.
- Không có điểm trong panel không tự chứng minh exporter ngừng chạy; selector nhãn hoặc query step vẫn có thể sai.

Đừng điều tra gap bằng mỗi một tùy chọn `Connect null values`: phải xác minh **PromQL có trả dữ liệu ở những evaluation timestamps đó hay không**.

### 9.7. Cùng dữ liệu nhưng time range khác có thể trông khác

Khi mở dashboard:

1. Last 15 minutes → Grafana có thể query nhiều điểm gần scrape interval.
2. Last 7 days → Grafana có thể chọn step lớn hơn để giới hạn số điểm.
3. Người xem thấy một spike ở 15 phút nhưng gần như không thấy ở 7 ngày.

Chưa thể khẳng định spike “biến mất khỏi TSDB”: nó có thể bị **sampling/thay đổi step** hoặc bị che bởi phép aggregation trong query. Dùng Explore, zoom vùng spike, xem Min step/Max data points và raw query để xác minh.

## 10. PromQL cho các panel thể hiện chất lượng telemetry

### 10.1. `up`: scrape thành công hay thất bại

```promql
up{job="node"}
```

Đây là một Gauge do Prometheus tạo cho **các target còn được quản lý**, với 1 = lần scrape gần nhất thành công, 0 = scrape thất bại. Vẽ bằng State timeline/Stat hoặc Time series Steps, mapping rõ:

```text
1 → UP
0 → DOWN
Missing series → UNKNOWN / NO DATA (không tự coi là DOWN)
```

Nhãn `cluster` có thể có hoặc không, tùy target relabeling/external labels/query layer. Legend nên dùng **các nhãn thực sự tồn tại và định danh được target**.

### 10.2. `absent()`: có hoàn toàn thiếu metric ở mốc hiện tại?

```promql
absent(node_memory_MemAvailable_bytes{job="node"})
```

Hàm trả **1 nếu không có bất kỳ series phù hợp nào**, hoặc vector rỗng nếu có ít nhất một. Nó **không tạo một phần tử cho mỗi node thiếu metric**.

Một panel Stat “Missing metric?” có thể dùng query này cho **một target cố định** hoặc toàn job, nhưng đừng để “No data” của chính biểu thức `absent` bị hiểu nhầm là lỗi: khi **có metric**, `absent` hợp lệ sẽ trả **vector rỗng** theo định nghĩa.

Nếu muốn một **chỉ số 0/1 cho toàn selector** khi metric có/không, cần xây baseline/logic có chủ đích, không coi `absent` luôn trả một Gauge 0.

### 10.3. `absent_over_time()`: thiếu suốt cửa sổ

```promql
absent_over_time(
  node_memory_MemAvailable_bytes{
    job="node",instance="node-1:9100"
  }[10m]
)
```

Trả một phần tử 1 nếu **không có bất kỳ raw sample hợp lệ nào** trong cửa sổ 10 phút. Nếu có một mẫu, kết quả rỗng.

Khác biệt:

- `absent(metric)` hỏi tại một evaluation instant sau lookback/staleness.
- `absent_over_time(metric[10m])` hỏi **toàn bộ 10 phút có mẫu nào không**.

Hai hàm không thay thế cho nhau, và đều cần thiết kế selectors đúng.

### 10.4. Cần biết từng instance thiếu metric: dùng `unless`

Một panel Table có thể liệt kê targets đang scrape thành công nhưng thiếu memory metric:

```promql
(
  up{job="node"} == 1
)
unless on (job, instance)
node_memory_MemAvailable_bytes{job="node"}
```

Ý nghĩa: giữ các target `up=1` mà **không có memory series có cùng job/instance**. Output mang labels từ `up`; có thể dùng Table/Stat với legend `{{instance}}`.

Đây là **test presence của metric**, không chứng minh memory thấp hoặc cao. Nếu nhiều node mất metric nhưng Prometheus vẫn có `up=1`, chúng hiện diện trong kết quả.

Nếu `up` và memory metric có label `cluster` đồng nhất, ở hệ thống multi-cluster có thể cần `on(cluster,job,instance)` để tránh ghép nhầm các targets cùng instance ở hai cluster.

### 10.5. Nếu target biến khỏi service discovery, `up` cũng có thể biến mất

```promql
(
  expected_scrape_target_info{job="node"} == 1
)
unless on (cluster, job, instance)
up{job="node"}
```

Giả sử `expected_scrape_target_info` là metric **inventory tự instrument** từ một nguồn độc lập, có các nhãn định danh target. Query liệt kê những target **được kỳ vọng** nhưng không có `up` tương ứng.

Nếu hệ thống không có inventory độc lập, không thể xây một danh sách mọi target đáng lẽ phải có chỉ từ `up` hiện tại. Có thể so sánh với danh sách lịch sử hoặc desired state, nhưng phải có quy tắc rõ **bao lâu một target được phép mất** khi autoscaling.

### 10.6. Có mẫu trong cửa sổ không? `present_over_time` và `count_over_time`

```promql
# 1 nếu có raw sample trong 10m cho từng series hiện diện.
present_over_time(
  node_memory_MemAvailable_bytes{job="node"}[10m]
)

# Số raw samples của mỗi series trong 10m.
count_over_time(
  node_memory_MemAvailable_bytes{job="node"}[10m]
)
```

Ví dụ target scrape 15 giây: trong 10 phút có thể khoảng 40 raw samples. Nếu chỉ có hai samples, metric **được thu thập rất thưa** dù `present_over_time` vẫn trả 1.

**Cẩn thận:** `count_over_time(metric[10m])` trên một series **không có sample nào** thường không sinh phần tử 0; muốn phát hiện cả series mất hoàn toàn thì phải có baseline các targets kỳ vọng:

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

Query này liệt kê targets up mà **không có memory metric đạt tối thiểu 10 samples/10m**. Ngưỡng 10 chỉ là ví dụ, phải chọn theo scrape interval và độ trễ ingest thực tế.

### 10.7. Có sample mới nhưng sự kiện nghiệp vụ vẫn quá hạn

```promql
time() - local_backup_last_success_timestamp_seconds{
  job="node",task="daily-backup"
}
```

Hiển thị **Duration seconds** cho tuổi sự kiện backup. Đồng thời có thể query:

```promql
time() - timestamp(
  local_backup_last_success_timestamp_seconds{
    job="node",task="daily-backup"
  }
)
```

để xem độ tuổi của sample được scrape. Khi exporter tiếp tục scrape cùng một giá trị last_success cũ, **sample age gần 0** nhưng **business event age lớn**. Dashboard nên phân biệt rõ trong panel title/legend.

### 10.8. Cảnh báo và biểu đồ khác nhau về mục tiêu

Những query presence ở trên có thể dùng trong **Grafana panels** để điều tra và cũng có thể làm cơ sở cho **Prometheus alerting rules**. Tuy nhiên:

- Grafana **vẽ** những điểm/fields query trả ra, không tự phát incident chỉ vì đường bị đứt.
- Prometheus alerting rule kích hoạt khi expression trả **phần tử vector** đủ thời gian `for`, không tự hiểu null trong panel.
- Grafana-managed Alerting có cơ chế **No Data/Error** riêng và phụ thuộc cấu hình của alert rule.

Không suy từ trạng thái màu hoặc nối điểm trong panel ra trạng thái firing/resolved của alert engine.

## 11. Query Inspector và Explore: xác minh bằng chứng thay vì đoán qua hình

### 11.1. Khi panel “No data” — kiểm tra gì đầu tiên?

Lần lượt:

1. **Time range** có phù hợp? Dashboard timezone có đang hiển thị khoảng bạn muốn?
2. **Datasource** có đúng Prometheus/backend/tenant/cluster?
3. **PromQL** có metric name đúng và labels thực sự tồn tại?
4. Query là **Range** hay **Instant**?
5. `step`, Min step, `$__interval` và `$__rate_interval` đang là gì?
6. Raw query có trả dữ liệu trong **Grafana Explore**?
7. **Query Inspector** có response/error/timeout/warnings và result series không?
8. Nếu raw có mà panel rỗng, kiểm tra **Transformations**, field overrides, filters, panel type và unit.

### 11.2. Phân biệt “không có series” với “có series nhưng bị làm rỗng”

Giả sử:

```promql
sum by (job) (rate(http_requests_total[5m]))
```

trả kết quả, nhưng panel cuối dùng `topk`, transformations hoặc field filters nên chỉ thấy một đường. Có thể:

- PromQL đã loại series theo logic.
- Một transformation của Grafana ẩn fields.
- Legend visibility filter đã giấu những đường không cần quan sát.
- Cấu hình query chọn Instant khi panel cần Range.

Không được kết luận Prometheus **mất dữ liệu** chỉ từ việc một đường biến mất trên biểu đồ tổng hợp.

### 11.3. So cùng biểu thức qua Prometheus HTTP API

```bash
# Instant query: dùng để xem labels và giá trị tại mốc hiện tại.
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="node"}'

# Range query: kiểm tra points trả về trong 10 phút.
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'start=2026-12-01T12:00:00Z' \
  --data-urlencode 'end=2026-12-01T12:10:00Z' \
  --data-urlencode 'step=15s'
```

Các timestamps và `localhost` là **ví dụ lab**, không phải endpoint live của người học. Nếu Grafana chạy container riêng, `localhost:9090` trong container Grafana **không nhất thiết là Prometheus**; kiểm tra datasource URL và mạng thực.

### 11.4. Dữ liệu trả ra qua API có thể khác vì evaluation timestamps

Grafana có thể điều chỉnh range query start/end theo step. Vì vậy một query API cùng văn bản PromQL nhưng start/end/step khác có thể trả **số điểm khác** hoặc biến mất một đoạn ngắn.

Khi so sánh, giữ cùng:

- Backend/datasource.
- Query expression (bao gồm selectors đã được thay các dashboard variables).
- Evaluation timestamp hoặc start/end/step.
- Cửa sổ rate/quantile đúng được thay từ macro.
- Trạng thái external labels, replica dedup và downsampling (nếu query layer có).

### 11.5. Đọc timestamps để xác minh “dữ liệu cũ”

```promql
time() - timestamp(up{job="node"})
```

Kết quả là tuổi sample `up` được chọn, tính bằng seconds; khác với **thời gian target liên tục khỏe**, khác với **thời điểm lần scrape thành công cuối** khi `up=0`.

`timestamp(metric)` chỉ cho timestamp của sample hiện diện; nếu series không được chọn, không có phần tử. Đừng cố đặt unit seconds cho `timestamp(metric)` rồi diễn giải nó như duration; muốn duration phải tính `time() - timestamp(metric)`.

## 12. Grafana Alerting: No Data khác Missing Series

Grafana có hệ thống **Grafana-managed Alerting** bên cạnh **Prometheus-managed alerting rules**. Một dashboard có “No data” không đồng nghĩa một Prometheus alert được kích hoạt; cả **nơi evaluation diễn ra** và **chính sách No Data** đều quan trọng.

### 12.1. No Data: toàn bộ query không trả dữ liệu

Giả sử một Grafana-managed alert theo p95:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) > 0.5
```

Nếu query không trả **series nào**, cần hỏi vì sao:

- Không có requests hoặc không đủ raw samples trong `rate` window?
- Instrumentation không xuất classic buckets?
- `job`/`cluster` selector sai?
- Prometheus không truy cập được backend?
- Query timeout hoặc error?

Grafana Alerting cho phép cấu hình chính sách khi **No Data hoặc all values null**. Theo tài liệu Grafana hiện hành, các lựa chọn thường gồm:

| Trạng thái/Chính sách | Tác động ở mức alert engine | Rủi ro cần cân nhắc |
|---|---|---|
| **No Data** (mặc định ở cấu hình được mô tả trong docs) | Có thể tạo một alert riêng như `DatasourceNoData` | Cần route/runnbook, tránh bỏ qua vì tên khác alert gốc. |
| **Alerting** | Chuyển trạng thái alert sang cảnh báo khi không có data | Dễ phù hợp service bắt buộc luôn có metric; có thể false positive khi scale-to-zero hợp lệ. |
| **Normal** | Coi không có data là không cảnh báo | Rất nguy hiểm nếu exporter biến mất là sự cố. |
| **Keep Last State** | Giữ trạng thái trước đó khi thiếu data | Tránh flapping ngắn nhưng có thể giữ trạng thái khỏe quá lâu khi mất đo. |

Vị trí và cách mô tả trong UI có thể khác theo phiên bản. Đây là **chính sách Grafana-managed alert**, không phải thuộc tính `for` trong Prometheus rule.

### 12.2. Missing Series: một phần series biến mất, phần khác vẫn có

Giả sử query theo `region`:

```text
12:00: region=a p95=0.2s; region=b p95=0.3s
12:01: region=a p95=0.2s; region=b mất hẳn series
12:02: region=a p95=0.2s; region=b vẫn không có series
```

Toàn query vẫn trả **region=a**, nên nó **không phải No Data của toàn query**. Một engine chỉ kiểm tra ngưỡng p95 từ những series còn tồn tại sẽ không có một số đo p95 mới để kết luận trạng thái của region=b.

Trong Grafana-managed Alerting, cơ chế xử lý **missing series** có thể khác với No Data toàn query; hãy đọc trạng thái từng alert instance, rule evaluation history và chính sách series eviction/resolve trong phiên bản thực tế.

Nếu cần báo động chắc chắn cho mọi region/instance **được kỳ vọng**, hãy dùng biểu thức PromQL có **baseline inventory + `unless on(...)`**, hoặc triển khai một rule alert telemetry riêng. Không trông chờ mỗi p95 threshold alert phát hiện mọi region bị mất.

### 12.3. Prometheus alerting rules có một ngữ nghĩa khác

Prometheus alerting rule:

```yaml
- alert: ApiP95LatencyHigh
  expr: |
    histogram_quantile(
      0.95,
      sum by (job, le) (
        rate(http_request_duration_seconds_bucket[5m])
      )
    ) > 0.5
  for: 10m
```

chỉ có phần tử cho job mà biểu thức trả ra; nếu metric biến mất, phần tử alert tương ứng có thể không còn. Prometheus **không tự tạo `DatasourceNoData`** như chính sách Grafana-managed ở trên.

Muốn giám sát mất dữ liệu trong Prometheus, tạo các alert riêng như:

```yaml
- alert: ApiExporterScrapeDown
  expr: up{job="api"} == 0
  for: 3m

- alert: ApiLatencyMetricMissing
  expr: |
    (up{job="api"} == 1)
    unless on (job, instance)
    present_over_time(
      http_request_duration_seconds_count{job="api"}[10m]
    )
  for: 3m
```

Rule thứ hai giả định **mọi target `job=api` cần xuất classic histogram `_count`**. Nếu một target dùng **native histogram** hoặc metric khác, phải đổi metric/logic. Tên metric không phải ví dụ universal.

### 12.4. No Data và Query Error cũng khác nhau

- **No Data:** truy vấn chạy được nhưng không có data đáp ứng điều kiện.
- **Error:** backend không thực hiện được truy vấn, authentication fail, timeout, truy vấn sai cú pháp hoặc datasource không khả dụng.

Hai tình huống cần **chính sách cảnh báo và runbook khác**. Một dashboard hiển thị `No data` khi thiếu series không cho biết query có trả warning hoặc error không. Kiểm tra Query Inspector và lịch sử rule evaluation.

## 13. Thiết kế một dashboard “giá trị + độ tin cậy dữ liệu”

Một dashboard vận hành quan trọng không nên chỉ có CPU, p95 hay error ratio. Nên làm cho **việc mất khả năng quan sát** hiển thị rõ bằng một nhóm panels riêng.

### 13.1. Bố cục gợi ý

```text
╔════════════════════════════════════════════════════════════════════╗
║ Cluster / Namespace / Service selectors, time range, datasource     ║
╠════════════════════════════════════════════════════════════════════╣
║ Scrape targets UP/DOWN  | Missing metrics | Last data age           ║
╠════════════════════════════════════════════════════════════════════╣
║ Requests/s     | HTTP error rate %      | p95 latency (seconds)    ║
╠════════════════════════════════════════════════════════════════════╣
║ CPU busy %     | Memory available (GiB) | Capacity / disk health   ║
╠════════════════════════════════════════════════════════════════════╣
║ Diagnostic table: target / labels / samples in last 10 minutes      ║
╚════════════════════════════════════════════════════════════════════╝
```

Đây là bố cục minh họa, không phải screenshot giao diện Grafana. Ý tưởng:

1. **Hàng đầu:** target và metric freshness là bối cảnh xác nhận liệu các con số dưới có đáng tin.
2. **Hàng nghiệp vụ:** throughput/error ratio/p95 có Unit, title và legend rõ.
3. **Hàng tài nguyên:** CPU %, memory/disk bytes được tách trục.
4. **Hàng diagnostic:** bảng raw values, labels và timestamp để điều tra khi một đường bị mất.

### 13.2. Panel A — API throughput mỗi service

```promql
sum by (cluster, job) (
  rate(http_requests_total{environment="production"}[$__rate_interval])
)
```

| Thuộc tính | Gợi ý |
|---|---|
| Visualization | Time series |
| Title | `HTTP requests/s · production` |
| Unit | Requests/s (hoặc `/s` có nhãn requests) |
| Legend | `{{cluster}} / {{job}}` |
| Query type | Range |
| Connect null | Never hoặc Threshold được xác minh |
| Show points | Auto; Always khi debug gaps |

Nếu hệ thống không có `environment` label, selector này sẽ làm query rỗng. Cần xác minh raw labels thay vì tự thêm giả định vào query.

### 13.3. Panel B — HTTP 5xx error ratio

```promql
sum by (cluster, job) (
  rate(http_requests_total{
    environment="production",
    status=~"5.."
  }[$__rate_interval])
)
/
on (cluster, job)
sum by (cluster, job) (
  rate(http_requests_total{
    environment="production"
  }[$__rate_interval])
)
```

| Thuộc tính | Gợi ý |
|---|---|
| Title | `HTTP 5xx rate (% of requests)` |
| Unit | Percent (0–1), vì query trả **fraction** |
| Legend | `{{cluster}} / {{job}}` |
| Min/Max | 0–1 raw nếu cần một trục cố định |
| Threshold | Ví dụ 0.01 tương ứng 1% raw, nếu đúng SLO |

**Cảnh báo:** nếu một job chưa từng có 5xx series, tử có thể vắng nên panel cũng có thể thiếu series thay vì hiện 0%. Nếu chính sách nghiệp vụ cho phép xem vắng 5xx là zero khi service còn alive, cần bổ sung baseline **có chủ đích** trong PromQL và alerting rule kiểm tra metric total.

### 13.4. Panel C — p95 latency classic histogram

```promql
histogram_quantile(
  0.95,
  sum by (cluster, job, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[$__rate_interval])
  )
)
```

| Thuộc tính | Gợi ý |
|---|---|
| Title | `p95 HTTP latency` |
| Unit | Seconds (time) |
| Legend | `{{cluster}} / {{job}}` |
| Threshold | Ví dụ raw 0.5 = 0.5 seconds |
| Connect null | Không tự điền 0; cảnh báo khi không đủ raw histogram samples |

Không chọn `Percent` chỉ vì tham số quantile là 0.95. Nếu hệ thống dùng **native histogram**, sử dụng base native metric và bỏ `le`:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, job) (
    rate(http_request_duration_seconds{
      environment="production"
    }[$__rate_interval])
  )
)
```

### 13.5. Panel D — CPU busy per-instance

```promql
1 -
avg by (cluster, instance) (
  rate(node_cpu_seconds_total{
    job="node",mode="idle"
  }[$__rate_interval])
)
```

| Thuộc tính | Gợi ý |
|---|---|
| Title | `CPU busy ratio · nodes` |
| Unit | Percent (0–1) |
| Legend | `{{cluster}} / {{instance}}` |
| Visualization | Time series |
| Min / Max | Raw 0 / 1 nếu muốn trục 0–100% ổn định |
| Companion panel | `up{job="node"}` |

Đừng dùng `sum` của busy fractions rồi gọi là **% host** nếu nó biểu diễn CPU cores. Luôn xác định mẫu số/thang đo mong muốn.

### 13.6. Panel E — Memory available

```promql
node_memory_MemAvailable_bytes{job="node"}
```

| Thuộc tính | Gợi ý |
|---|---|
| Title | `Memory available` |
| Unit | Bytes (IEC) |
| Legend | `{{cluster}} / {{instance}}` (nếu có cluster) |
| Style | Time series Lines + Points khi debug |
| No value | `Không có dữ liệu` hoặc dấu gạch ngang |

Với `8589934592` raw bytes, người dùng nên thấy xấp xỉ **8 GiB**. Không chia `/1024^3` trong query rồi vẫn gán unit Bytes (IEC).

### 13.7. Panel F — bảng thiếu memory metric khi target vẫn up

```promql
(
  up{job="node"} == 1
)
unless on (job, instance)
node_memory_MemAvailable_bytes{job="node"}
```

Panel Table hiển thị nhãn `job`/`instance`/`cluster` của những target **đang scrape được** nhưng không có memory series. Ở đây giá trị output có thể là **1**, nhưng nó là **giá trị up của baseline**, không phải “memory bằng 1 byte”.

Nên đặt title `Targets UP but missing memory metric`, không đặt `Memory usage` để tránh hiểu sai giá trị.

### 13.8. Panel G — tuổi dữ liệu hoặc tuổi sự kiện

```promql
time() -
local_backup_last_success_timestamp_seconds{task="daily-backup"}
```

Gợi ý:

- Visualization: Stat hoặc Time series.
- Unit: Duration seconds.
- Title: `Time since last successful backup`.
- Legend/Display name: `{{cluster}} / {{instance}} / {{task}}` khi nhãn có mặt.
- Threshold: dựa lịch backup thực, ví dụ 26 giờ.
- No value: `Chưa xác định`, không phải `0 s`.

Đừng nhầm giá trị này với **tuổi sample** của exporter. Nếu dashboard cần cả hai, tạo hai fields được đặt tên khác nhau.

## 14. Giao diện dễ hiểu cần **hợp đồng đơn vị và nhãn**

### 14.1. Tạo một hợp đồng mô tả panel

Với mỗi panel production, ghi những nội dung:

| Thuộc tính | Ví dụ |
|---|---|
| Câu hỏi nghiệp vụ | p95 request latency theo cluster/job |
| Metric source | `http_request_duration_seconds_bucket` classic histogram |
| PromQL | `histogram_quantile(0.95, sum by(cluster,job,le)(rate(...[5m])))` |
| Ý nghĩa số trả về | Ước lượng ngưỡng p95, đơn vị seconds |
| Query type | Range |
| Bước dữ liệu | Từ query step theo dashboard |
| Chú giải | `cluster / job` |
| Missing policy | Gap/no data giữ nguyên; có panel scrape & metric freshness |
| Alert liên quan | P95 high và latency metrics absent riêng |
| Nguồn kiểm chứng | Explore + Prometheus query API |

Thông tin này có thể đặt ở **Panel description** hoặc tài liệu vận hành. Người dùng mới không cần đoán vì sao đơn vị và legend được cấu hình như vậy.

### 14.2. Nhiều team dùng chung dashboard

Khi có namespaces/services/tenants:

- Các dashboard variables nên lấy từ labels có thực trong datasource.
- Với biến multi-select, selector PromQL thường dùng matcher regex như `namespace=~"$namespace"` khi cơ chế variable interpolation phù hợp; tránh kết luận query sai nếu một variable expansion khác dự kiến.
- Chú giải nên có đúng các nhãn định danh mà đội vận hành dùng để tìm owner/runbook.
- Nếu team/owner metadata có thể đổi, đừng hard-code trong Display name để “gắn nhãn” các series có thể thuộc team khác.
- Field overrides bằng regex có thể thay đổi cách vẽ nhiều fields; kiểm tra các fields mới sau khi onboarding một service.

Trong production, tên chú giải và màu sắc nên ổn định giữa các dashboard tương tự. Một service có thể được nhìn thấy trên các panels khác nhau mà vẫn có cùng khóa hiển thị `cluster / namespace / service`.

### 14.3. Khi nào nên tách panel thay vì hai trục?

Tách panel nếu:

1. Hai metrics khác đơn vị hoàn toàn.
2. Một metric có ngưỡng sức khỏe khác (p95 vs CPU).
3. Thang Y của một metric có thể che tín hiệu nhỏ của metric kia.
4. Chú giải sẽ quá dài và gây khó theo dõi.
5. Các trạng thái No Data cần xử lý khác nhau.

Hai trục Y có thể hữu ích để so tương quan nhanh, nhưng người xem có thể bị đánh lừa bởi việc scale hai trục độc lập. Nếu chọn hai trục, luôn ghi rõ Unit mỗi bên.

## 15. Hiệu năng, cardinality và giới hạn của cách chỉ ẩn series

### 15.1. Legend không giải quyết cardinality trong TSDB

Giả sử metric có các nhãn:

```text
cluster=3
job=20
instance=12 mỗi job
route=200
status=6
```

Số tổ hợp lý thuyết tối đa là:

```text
3 × 20 × 12 × 200 × 6 = 864000 series
```

Chỉ đổi **Legend format** thành `{{job}}` sẽ khiến nhiều series **trùng chú giải**, nhưng không giảm số series Prometheus ingest hoặc query. Điều này che khuất vấn đề thay vì sửa.

Nếu panel chỉ muốn throughput mỗi job, dùng:

```promql
sum by (cluster, job) (
  rate(http_requests_total[$__rate_interval])
)
```

thay vì query mọi route/status/instance rồi ẩn chúng trên Grafana.

### 15.2. Gộp quá nhiều cũng làm mất tính điều tra

Mặt khác:

```promql
sum(rate(http_requests_total[$__rate_interval]))
```

chỉ trả một tổng; nó có thể cộng cả staging và production, nhiều cluster và nhiều tenants nếu datasource trả chúng. Một panel tổng global có thể hợp lý, nhưng nếu muốn điều tra lỗi theo service thì phải giữ ít nhất `cluster,job` hoặc các nhãn định danh phù hợp.

**Mục tiêu không phải ít series nhất**, mà là đủ mức phân giải cho câu hỏi trong chi phí có thể kiểm soát.

### 15.3. `topk()` giảm output nhưng không luôn giảm công việc Prometheus

```promql
topk(
  10,
  sum by (cluster, instance) (
    rate(http_requests_total[$__rate_interval])
  )
)
```

Truy vấn vẫn phải **đọc/tính** các series ứng viên để xếp hạng. `topk(10)` không nhất thiết giảm phần tính toán phía trước thành 10 series. Trên range query, tập Top 10 được chọn tại từng timestamp, nên có thể hiện **hơn 10 đường** xuyên suốt biểu đồ vì membership thay đổi.

Nếu cần một panel Table “Top N hiện tại”, dùng **Instant query**. Nếu muốn line chart cho Top N **cố định theo giá trị cuối khoảng**, cần kỹ thuật chọn membership ở một mốc cố định và truy vấn lại quá khứ; không lẫn hai mục tiêu.

### 15.4. Giới hạn số điểm và downsampling

Grafana có thể điều chỉnh query resolution theo time range, độ rộng panel và **Max data points**. Nếu mở một dashboard cả năm, đừng mong nhìn từng spike 15 giây như khi zoom một giờ.

Ở một số backend Prometheus-compatible có downsampling/query frontend, dữ liệu quá khứ có thể được trả theo độ phân giải khác. Cần kiểm tra:

- Query step thật từ Query Inspector.
- Rate window và dữ liệu raw.
- Recording rule interval (metric đã ghi một sample/phút không thể có raw samples mỗi 5 giây).
- Retention và mức downsampling của backend.
- Type của query (Instant/Range) và cách Grafana transform.

Đừng sửa mất spike chỉ bằng cách tăng **Decimals** hoặc **Line width**; vấn đề có thể ở cách query/aggregation.

### 15.5. Đặt nhãn thực thể có tính ổn định

Một label `pod_uid` có thể đổi khi rollout, tạo một series mới; legend `{{pod}}` có thể vẫn cùng tên khi Pod cùng tên được tạo lại, dẫn đến những đoạn dữ liệu nối sai ý nghĩa đối tượng.

Để so **workload logic**, có thể tổng hợp theo `cluster,namespace,workload`. Để điều tra **Pod vật lý**, giữ `pod` hoặc `uid` khi cần. Không tùy tiện bỏ UID nếu câu hỏi liên quan một phiên bản Pod cụ thể, cũng không mặc định giữ mọi UID cho dashboard service-level dài hạn.

## 16. Bảng xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra / sửa |
|---|---|---|
| Error fraction 0.025 hiển thị 0.025% | Chọn Percent (0–100) dù query trả fraction 0–1 | Đổi sang Percent (0–1), hoặc nhân 100 rồi chọn 0–100. |
| CPU hiển thị 250% | Query trả cores 2.5 nhưng panel gán percent fraction | Đổi Unit cores hoặc tính tỷ lệ CPU busy đúng. |
| Memory raw 8 GiB hiển thị 8 bytes | Query đã chia `1024³` nhưng Unit vẫn Bytes | Giữ raw bytes và Unit IEC, hoặc đặt custom GiB cho query đã chia. |
| Network traffic lệch 8 lần | Nhầm bits và bytes / nhân 8 hai lần | So raw `_bytes_total`, `rate` và unit formatter. |
| p95 hiển thị % | Chọn Unit theo `φ=0.95` thay vì theo đầu ra histogram | Dùng Time seconds; φ chỉ là vị trí quantile. |
| Timestamp last backup hiển thị như thời lượng | Dùng Date/time cho duration hoặc ngược lại | Phân biệt giá trị Unix seconds và `time()-last_success` seconds. |
| Nhiều đường đều tên “api” | Legend bỏ nhãn instance/cluster | Thêm labels cần thiết vào query output và legend template. |
| Legend custom `{{instance}}` rỗng | Query `sum by(job)` đã bỏ instance | Giữ instance đúng mức hoặc đổi legend theo job. |
| Tên legend không theo query custom | Field Display name / override đã ghi đè | Kiểm tra Standard options/Overrides/Transformations. |
| Legend Mean p95 bị diễn giải thành p95 toàn ngày | Mean reducer áp trên chuỗi các p95 theo thời gian | Tính p95 trên histogram phân phối cho khoảng mong muốn; đặt label rõ. |
| “Last” trông mới nhưng sample thực cũ | Dùng Last (not null) trong range dài | Kiểm tra sample timestamp và missing data panel. |
| Đường nối liền qua 10 phút exporter down | Connect null Always hoặc không có explicit null | Dùng Never/Disconnect threshold, xem raw points và `up`. |
| Connect null Never mà đường vẫn nối gap | Dữ liệu chỉ có hai điểm xa nhau, không có hàng null ở giữa | Kiểm tra `Disconnect values`, data frame và query step. |
| Stat hiện 0 khi metric không có | No value hoặc transform fill thành zero | Trả về No data/Unknown trừ khi policy xác nhận zero hợp lệ. |
| `absent(metric{job=...})` rỗng dù một instance mất metric | Những instance khác vẫn có sample | Dùng expected baseline + `unless on(...)`. |
| CPU/p95 panel mất nhưng `up=1` | Metric không có, không đủ raw samples cho rate hoặc query labels sai | Xem exporter metrics, count_over_time và Query Inspector. |
| `up=0` trên một target | Scrape thất bại | Kiểm tra Targets page, exporter endpoint, network, auth. |
| `up` biến mất hoàn toàn | Target không được discovery, query nhãn sai hoặc backend mất | So inventory/SD và source; đừng tự suy `up=0`. |
| Last backup age vẫn 0 dù backup quá hạn | Query dùng `timestamp(metric)` của sample mới | Dùng **giá trị** last_success timestamp để trừ `time()`. |
| Dashboard có No data nhưng không có Grafana alert | Rule Alerting chính sách No Data khác hoặc panel không có alert | Kiểm tra alert evaluation engine, No Data policy. |
| Grafana alert thiếu một region nhưng query vẫn có dữ liệu | No Data toàn query khác Missing Series | Dùng per-region expected baseline, xem alert instance state. |
| Metric raw có nhưng panel không vẽ | Transformations, overrides, query type hoặc field type không phù hợp | Dùng Explore/Query Inspector, tắt từng transformation để kiểm tra. |
| Dashboard tải chậm vì hàng nghìn series | Cardinality và query quá rộng | Thu hẹp selectors, aggregate đúng mức, recording rules; đừng chỉ rút gọn legend. |

### 16.1. Phân loại lỗi theo tầng

Một cách debug ít mất thời gian:

```text
1. Không có raw metric trong Prometheus?
   → Instrumentation / scrape / discovery / relabeling / ingestion.

2. Có raw nhưng PromQL cho empty vector?
   → Selector, step/window, rate không đủ sample, aggregation, matching.

3. PromQL có series nhưng Grafana không vẽ?
   → Datasource/query type, transformations, field type, overrides,
      legend visibility, unit/axis hoặc panel visualization.

4. Có đường nhưng giải thích sai?
   → Unit, tên panel/legend, last vs last non-null, nối gaps, phép lấy mean.

5. Không thấy cảnh báo?
   → Kiểm tra engine Prometheus hay Grafana, rule expression, No Data state,
      Alertmanager routes/silences và monitoring pipeline.
```

### 16.2. Các nhãn không có cùng ý nghĩa ở mọi nguồn

Một metric có `instance="api-1:8080"` và metric `up` có `instance="10.0.0.5:8080"` không thể ghép bằng `on(instance)` nếu chúng định danh cùng một đối tượng nhưng dùng format khác nhau. Không sửa Grafana legend để “nhìn như cùng host” rồi giả định PromQL sẽ match; phải chuẩn hóa labels từ instrumentation/scrape/relabeling hoặc chọn khóa xác thực.

### 16.3. Khi biểu đồ bị âm hoặc Infinity

Một query có:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

có thể trả `NaN` khi mẫu số bằng 0 (không có requests). Cách xử lý:

- Xác minh hai vế cùng đối tượng và thời gian.
- Khi không có traffic, hiển thị `N/A` hoặc có chính sách “không đủ điều kiện đánh giá tỷ lệ”.
- Nếu có điều kiện volume tối thiểu, thiết kế filter theo volume bằng PromQL/alert rule.
- Không điền `0%` chỉ để làm panel xanh.

Một phép tính Counter rate đúng thường không âm sau xử lý resets, nhưng cần kiểm tra instrumentation và lựa chọn metric. Đừng lấy **ý nghĩa** từ Unit hay màu khi PromQL đã sai.

## 17. Quy trình review dashboard trước khi công bố

### Bước 1 — ghi rõ metric và loại đo

Lấy 1–2 raw series, xác định Counter/Gauge/classic/native histogram; xem help/type nếu exporter công bố.

### Bước 2 — xác định output của PromQL

Kể tên **đơn vị và thang raw**:

```text
rate(http_requests_total[5m])         → requests/s
increase(http_requests_total[1h])     → requests trong 1 giờ
node_memory_MemAvailable_bytes        → bytes
1 - avg(rate(cpu_idle_counter[5m]))   → fraction CPU busy 0-1
histogram_quantile(0.95, histogram)   → seconds nếu histogram đo seconds
time() - last_success_timestamp       → duration seconds
```

### Bước 3 — thiết lập Unit/Decimals/min/max đúng

Chọn một cách chuyển unit: **PromQL đổi số** hoặc **Grafana formatter đổi hiển thị**, tránh làm cả hai mà không kiểm chứng raw scale. Thiết lập thresholds theo **raw field values**.

### Bước 4 — chọn đúng level và labels

Xác định chart muốn mỗi `cluster/job` hay mỗi `instance`; so output labels với legend. Không dựa vào legend để khôi phục nhãn đã mất.

### Bước 5 — xử lý missing data theo policy

Giữ gaps quan trọng nhìn thấy; không auto điền zero. Xác định khi nào muốn nối null ngắn, khi nào phải disconnect gap dài, và liệu Stat/legend Last non-null có che sample stale không.

### Bước 6 — thêm panel telemetry health

Ít nhất có `up` hoặc danh sách expected targets khi hệ thống cần giám sát ổn định; với metrics quan trọng thêm `absent`/`unless` hoặc sample freshness. Cẩn thận khi `up` cũng biến mất do discovery.

### Bước 7 — kiểm chứng ở hai time ranges

Xem một khoảng ngắn (để thấy raw gaps) và một khoảng dài (để thấy downsampling/query step). Xác minh tooltip, y-axis units, legend uniqueness, Last/Max/Mean reducers.

### Bước 8 — kiểm tra các tình huống biên

Mô phỏng trong môi trường lab:

- Một metric có sample 0.
- Một metric thiếu sample.
- Một target scrape down.
- Một target biến mất khỏi discovery.
- Một value ratio không có mẫu số.
- Một Pod được tạo lại với UID mới.
- Một metric mang label mà query không có.

Không chỉ test tình huống service khỏe, vì nhiều dashboard trông đẹp **chỉ khi mọi metric luôn đầy đủ**.

### Bước 9 — xác minh Alerting

Nếu dashboard đi kèm cảnh báo, xác định **Prometheus rule hay Grafana-managed Alerting**, test No Data/Missing Series/query error và notification route. Panel `No data` **không** tương đương một alert firing.

### Bước 10 — tài liệu và vận hành

Ghi panel description gồm nguồn metric, unit/scale, legend label contract, phương án xử lý missing data và runbook. Tạo review khi instrumentation, label naming hoặc Grafana version thay đổi.

## 18. Bài thực hành có lời giải

**Bối cảnh chung:** các câu hỏi dùng một Prometheus datasource trong Grafana; giả định labels được nêu thực sự tồn tại. Các metric như `http_requests_total`, `http_request_duration_seconds_bucket` và `node_memory_MemAvailable_bytes` cần có exporter phù hợp. Các giá trị số chỉ dùng minh họa.

### 18.1. Bài 1 — Percent 0–1 hay Percent 0–100?

Một query tính:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

trả `0.025`. Cần hiện **2.5%** trong Grafana. Chọn Unit nào?

**Lời giải:** chọn **Percent (0.0–1.0)**, vì query trả fraction 0–1. Nếu chọn **Percent (0–100)** thì con số có thể hiển thị `0.025%` sai thang. Một lựa chọn khác là nhân PromQL với 100 để trả `2.5` rồi chọn Percent (0–100), nhưng không làm cả hai bước chuyển đổi.

### 18.2. Bài 2 — Bytes thành GiB

`node_memory_MemAvailable_bytes` trả `8589934592`. Muốn nhìn 8 GiB thì nên làm gì?

**Lời giải:** giữ raw metric và chọn **Bytes (IEC)**; Grafana định dạng ra khoảng 8 GiB. Hoặc chia `/1024^3` ở query để trả `8` rồi dùng custom unit GiB. Không chia query rồi lại dùng bytes formatter.

### 18.3. Bài 3 — Đơn vị của `rate` và `increase`

Hai query:

```promql
rate(http_requests_total[5m])
increase(http_requests_total[1h])
```

đều nhận Counter, nhưng trả đơn vị nào?

**Lời giải:** `rate` trả **requests/giây**; `increase` trả **số requests tăng được ngoại suy trong 1 giờ**. Chọn unit requests/s cho rate, count/requests cho increase. Không đọc `increase(...[1h])` là requests/giờ trừ khi bạn còn chủ ý chia cho thời gian.

### 18.4. Bài 4 — CPU 2.4 cores có phải 240%?

`sum by(instance)(rate(node_cpu_seconds_total{mode!="idle"}[5m]))` trả `2.4` trên host 8 cores. Người làm dashboard chọn Percent (0–1), kết quả hiển thị 240%. Có đúng không?

**Lời giải:** query trả **2,4 CPU seconds/second ≈ 2,4 cores**, không phải fraction 0–1 của toàn host. Nếu muốn tỷ lệ CPU busy trung bình toàn host, tính `1 - avg by(instance)(rate(node_cpu_seconds_total{mode="idle"}[5m]))`, rồi chọn Percent (0–1). Với 2,4 cores trên 8 cores, tỷ lệ sử dụng tương đương **30%** nếu các cores và metric semantics tương ứng.

### 18.5. Bài 5 — p95 latency không phải phần trăm

`histogram_quantile(0.95,...)` trả `0.36` từ histogram duration đo seconds. Panel phải hiển thị gì?

**Lời giải:** p95 **0,36 giây** (khoảng 360 ms). Chọn Unit **Time → seconds**. `0.95` là quantile rank, không phải unit của kết quả. Chọn Percent sẽ sai.

### 18.6. Bài 6 — Legend trùng ở hai clusters

Query trả hai series:

```text
{cluster="prod-a",instance="10.0.0.8:9100"} 0.30
{cluster="prod-b",instance="10.0.0.8:9100"} 0.70
```

Legend Custom `{{instance}}` bị trùng. Làm thế nào?

**Lời giải:** dùng `{{cluster}} / {{instance}}` trong **Prometheus query editor**, hoặc `${__field.labels.cluster} / ${__field.labels.instance}` trong **Standard options → Display name**. Hai trường này dùng cú pháp khác nhau và đều cần query giữ hai labels.

### 18.7. Bài 7 — `sum by(job)` làm legend mất instance

```promql
sum by (job) (rate(http_requests_total[5m]))
```

Trong Grafana, legend `{{instance}}` không còn giá trị. Sửa ở đâu?

**Lời giải:** output của `sum by(job)` đã **bỏ instance**. Nếu cần mỗi instance là một đường, sửa PromQL thành:

```promql
sum by (cluster, job, instance) (
  rate(http_requests_total[5m])
)
```

Chỉ đổi template legend không khôi phục nhãn đã bị gộp.

### 18.8. Bài 8 — Last (not null) có thể gây hiểu lầm

Trong range panel có:

```text
12:00 → 50
12:01 → 70
12:02 → null
12:03 → null
```

Stat chọn **Last (not null)** có thể hiển thị bao nhiêu?

**Lời giải:** có thể hiển thị `70`, giá trị **cuối khác null**, dù hai mốc gần hiện tại không có phép đo. Điều này không khẳng định current value = 70. Nên bổ sung độ tuổi sample, `up` hoặc missing-data alert khi đó là metric quan trọng.

### 18.9. Bài 9 — Connect null Always có sửa dữ liệu?

Một panel có hai raw samples lúc 12:00 và 12:10, ở giữa không có dữ liệu. Chọn **Connect null values = Always** có nghĩa Prometheus đã ghi mọi giá trị ở giữa không?

**Lời giải:** **không**. Đây chỉ là lựa chọn **nối đoạn vẽ**. Prometheus không sinh raw samples mới; biểu đồ có thể che 10 phút thiếu đo. Cần kiểm tra raw timestamps, `up` và dùng đường đứt/Disconnect threshold khi khoảng trống quan trọng.

### 18.10. Bài 10 — Vì sao Connect null Never vẫn chưa hiện gap?

Data frame có samples:

```text
12:00 → 10
12:01 → 12
12:20 → 20
```

Không có hàng nào ghi `null` tại các phút 12:02–12:19. Vì sao chọn **Never** có thể vẫn vẽ đoạn nối?

**Lời giải:** tùy data frame, visualization có thể chỉ thấy **hai điểm liên tiếp trong dữ liệu** mà không có explicit null marker. Cần xem **Disconnect values → Threshold**, query step, dữ liệu thô và field transforms; không kết luận source ổn chỉ vì một đường liên tục.

### 18.11. Bài 11 — `up=0` và `up` vắng khác nhau?

Node A có `up{instance="a"}=0`, node B không còn series `up` hiện hành. Hai trường hợp giống nhau không?

**Lời giải:** **không**. A là target còn được Prometheus biết nhưng scrape thất bại. B có thể bị xóa khỏi discovery, thay nhãn instance, hoặc truy vấn sai scope; muốn biết B **được kỳ vọng** phải có cần inventory/desired state.

### 18.12. Bài 12 — Vì sao `absent(metric)` không báo một node mất?

Trong 100 nodes, 99 nodes vẫn có memory metric, chỉ node B thiếu. Query:

```promql
absent(node_memory_MemAvailable_bytes{job="node"})
```

có trả B không?

**Lời giải:** **không**. `absent` trả 1 **chỉ khi cả selector không có phần tử nào**. Nếu 99 nodes còn, query rỗng. Dùng baseline:

```promql
(up{job="node"} == 1)
unless on(job, instance)
node_memory_MemAvailable_bytes{job="node"}
```

để tìm các target đang up nhưng thiếu memory metric (với giả định nhãn matching đúng).

### 18.13. Bài 13 — Target biến khỏi discovery

Một node B từng có `up=1` nhưng giờ không được service discovery tìm thấy, nên không còn `up` hiện hành. Query `up==0` có báo B không?

**Lời giải:** không, vì **không có phần tử up** để so sánh. Cần một metric/nguồn expected inventory **độc lập**:

```promql
expected_scrape_target_info{job="node"} == 1
unless on(cluster, job, instance)
up{job="node"}
```

`expected_scrape_target_info` là **metric minh họa do hệ thống tự tạo**, không phải metric có sẵn ở mọi Prometheus.

### 18.14. Bài 14 — Khi nào `count_over_time` là 0?

Một series không có raw sample nào trong cửa sổ 10 phút. Query:

```promql
count_over_time(node_memory_MemAvailable_bytes[10m]) < 10
```

có luôn trả một phần tử 0 cho series hoàn toàn vắng không?

**Lời giải:** **không**. Range selector không có samples cho series đó thường không tạo phần tử; `count_over_time` không được hiểu là tự “điền 0 cho mọi instance thiếu”. Hãy tạo baseline `up`/inventory và dùng `unless` để phát hiện cả vắng hoàn toàn lẫn quá thưa.

### 18.15. Bài 15 — Data age của backup khác sample age

Exporter liên tục scrape Gauge `local_backup_last_success_timestamp_seconds` cũ cách ba ngày. Nếu dùng:

```promql
time() - timestamp(local_backup_last_success_timestamp_seconds)
```

thì số trả có thể chỉ vài giây. Vì sao?

**Lời giải:** `timestamp(metric)` là timestamp của **sample vừa được Prometheus chọn**, có thể rất mới do mỗi lần scrape vẫn phát lại cùng giá trị. Muốn biết **tuổi lần success nghiệp vụ**, dùng:

```promql
time() - local_backup_last_success_timestamp_seconds
```

và đặt **Unit Duration seconds**. Muốn hiện ngày giờ success cuối, query trực tiếp Gauge timestamp rồi chọn Unix Date/time unit.

### 18.16. Bài 16 — `$__interval` hay `$__rate_interval`?

Scrape interval 30 giây; Grafana zoom rất gần khiến `$__interval=10s`. Biểu thức:

```promql
rate(http_requests_total[$__interval])
```

không có dữ liệu. Nên thay đổi gì?

**Lời giải:** dùng `$__rate_interval` khi query rate/increase trong Grafana Prometheus datasource:

```promql
rate(http_requests_total[$__rate_interval])
```

và đảm bảo datasource/Min step phản ánh scrape interval thực. `rate` cần đủ raw samples, nhưng điều chỉnh window không thể cứu một target thực sự không được scrape.

### 18.17. Bài 17 — No Data và Missing Series

Một Grafana-managed alert trả p95 theo hai regions. Region A vẫn có dữ liệu, Region B không còn. Đây có nhất thiết là **No Data toàn query** không?

**Lời giải:** không. Query vẫn trả region A, nên đó là trường hợp **một alert instance/series bị mất**, không phải toàn query No Data. Cần xem cách Grafana xử lý missing series theo phiên bản hoặc tạo baseline expected regions + PromQL absence alert riêng. Không trông chờ policy No Data toàn query phát hiện chắc chắn mọi instance bị mất.

### 18.18. Bài 18 — `or vector(0)` có thể tạo legend lạ

Query:

```promql
rate(http_requests_total{job="api"}[5m]) or vector(0)
```

có thể tạo một series không có label `instance` bên cạnh các series gốc. Vì sao?

**Lời giải:** `vector(0)` tạo **một sample giá trị 0 không có nhãn**. Nó không tự điền 0 cho **từng instance**. Nếu cần zero fallback, dùng baseline `0 * (up{job="api"} == 1)` với `or on(job,instance)` trong trường hợp nghiệp vụ cho phép; phải giám sát metric absence độc lập.

### 18.19. Bài 19 — Mean của các p95

Grafana Table Legend hiển thị `Mean=0.4s` cho một đường p95 mỗi phút suốt một ngày. Có thể nói “p95 latency của toàn ngày = 0.4s” không?

**Lời giải:** không. Đây có thể là **mean của các p95 được tính tại các mốc**, không phải p95 của toàn bộ requests trong ngày. Muốn p95 toàn khoảng, phải tính từ histogram counts/buckets với phạm vi/window phù hợp, không lấy trung bình các quantiles.

### 18.20. Bài 20 — Một panel “0 errors” nhưng backend down

Panel error ratio được cấu hình `No value = 0%`. Prometheus datasource không trả dữ liệu do timeout. Người trực vận hành nhìn thấy 0% và kết luận hệ thống không có lỗi. Sai ở đâu?

**Lời giải:** `No value` không phải measurement; nó có thể làm một ô trống trông như kết quả khỏe nếu field null, trong khi **query/datasource đã lỗi**. Phải hiển thị rõ **No data/Error**, có cảnh báo về query/backend health, và không xem sự thiếu dữ liệu là 0% lỗi. Nếu query không có field, No value cũng không bảo đảm tạo một Stat value đúng nghĩa.

### 18.21. Lab kiểm chứng trên Grafana/Prometheus

Hãy thực hiện trong **dashboard và datasource môi trường thử nghiệm**:

1. Xác nhận datasource là Prometheus đúng môi trường, có metric `up` và một Counter/Gauge phù hợp.
2. Tạo Time series query `rate(http_requests_total[$__rate_interval])` và quan sát Unit mặc định.
3. Tạo panel bytes sử dụng `node_memory_MemAvailable_bytes`; chọn Bytes IEC và xác nhận đơn vị hiển thị.
4. Tạo hai phiên bản một ratio: query trả 0–1 với Percent (0–1), và query nhân 100 với Percent (0–100); so sánh.
5. Tạo p95 classic histogram (nếu nguồn có), đặt Unit Seconds và xác minh 0.2 s có thể hiện khoảng 200 ms.
6. Đặt legend Prometheus Custom `{{cluster}} / {{instance}}`; xác nhận output labels có hai nhãn đó.
7. Thử Display name `${__field.labels.instance}` và một field override; xem tác động đến legend.
8. Chuyển legend List ↔ Table, chọn Last/Min/Max/Mean; kiểm tra ý nghĩa từng phép giảm dữ liệu trên khoảng thời gian.
9. Tạo data test có một mẫu `null`, so Connect null values Never/Always/Threshold và quan sát phần đường.
10. Thử tình huống có hai điểm xa nhau **không có null ở giữa**, cấu hình Disconnect values threshold nếu phiên bản hỗ trợ.
11. Tạo Stat panel dùng Last (not null), làm data có null ở cuối; xem vì sao giá trị cũ có thể vẫn được hiển thị.
12. Trong lab, mô phỏng exporter trả `up=0`, metric biến mất nhưng `up=1`, và một target biến mất khỏi discovery; so bảng raw PromQL.
13. Mở Explore và Query Inspector cho từng tình huống; ghi lại query, step, timestamps, số series và lỗi datasource (nếu có).
14. Tạo panel health `up` với value mappings 1→UP, 0→DOWN; thiết kế riêng trường hợp missing.
15. Tạo panel hoặc query `up==1 unless on(job,instance) required_metric` để hiển thị target thiếu metric nếu hệ thống có metric bắt buộc.
16. Kiểm chứng một Grafana-managed alert No Data rule và phân biệt với trường hợp chỉ một region mất trong khi các region khác còn; không thử route thông báo thật gây phiền trong production.
17. Review số series/cardinality, Unit, legend, No value, alert engine và panel description trước khi lưu dashboard.

**Tiêu chí hoàn thành:** người học giải thích được **giá trị PromQL gốc, đơn vị/thang đúng, nhãn còn lại, logic chú giải, khoảng mất dữ liệu được vẽ ra sao, và tình trạng đo có đáng tin hay không**, đồng thời xác minh bằng Query Inspector/Explore.

## 19. Checklist chọn đơn vị, chú giải và biểu diễn dữ liệu thiếu

### 19.1. Trước khi chỉnh Unit

- [ ] Đã biết metric **Counter, Gauge, classic/native histogram** hay recorded metric nào.
- [ ] Đã biết PromQL trả **bytes, bytes/s, bits/s, seconds, duration, count, requests/s, CPU cores hay fraction**.
- [ ] Không áp dụng `rate` trên recorded metric vốn đã là rate.
- [ ] Nếu query trả fraction 0–1, chọn **Percent (0–1)**; nếu đã nhân 100, chọn **Percent (0–100)**.
- [ ] Nếu raw là bytes, có thể chọn IEC bytes trực tiếp; không chia GiB rồi vẫn chọn Unit Bytes.
- [ ] Không gắn percent cho CPU cores hoặc p95 histogram duration.
- [ ] Đã phân biệt **Unix timestamp absolute** với **duration kể từ sự kiện**.
- [ ] Min/Max và thresholds tương ứng với **thang raw field**.
- [ ] Decimals đủ đọc, nhưng không quảng cáo precision vượt độ chính xác metric gốc.
- [ ] Khi panel có metrics khác đơn vị, đã tách panel hoặc dùng **field overrides/axis** đúng.

### 19.2. Trước khi cấu hình Legend

- [ ] Đã xác định đối tượng mỗi đường: `job`, `instance`, `namespace/service` hay `route/status`.
- [ ] Query giữ đủ **nhãn cần để phân biệt các đường**, kể cả `cluster` khi có IP trùng.
- [ ] Legend Custom Prometheus dùng `{{label}}`; Grafana Display name dùng `${__field.labels.label}`.
- [ ] Không dùng cùng legend text cho nhiều series khác nhau mà thiếu giải thích.
- [ ] Legend không nhồi các nhãn scrape không cần thiết như `endpoint`, `monitor`, `replica`.
- [ ] Không cần đưa user/request ID vào TSDB chỉ để viết legend chi tiết.
- [ ] Legend Table Values (Last/Min/Max/Mean) được đặt tên **đúng nghĩa thống kê**.
- [ ] Không gọi **mean của p95 theo thời gian** là **p95 của mọi requests trong toàn khoảng**.
- [ ] Last (not null) không được coi là bằng chứng sample hiện hành.
- [ ] Field overrides/transformations không vô tình ghi đè Display name.

### 19.3. Trước khi xử lý null hoặc No data

- [ ] Có phân biệt **0 thật**, **null**, **không có sample**, **series mất**, **NaN** và **query error**.
- [ ] `No value` không được dùng để biến unknown/error thành kết quả khỏe (như 0% errors).
- [ ] `Connect null values` được chọn phù hợp; không nối các gaps dài nếu mất đo là tín hiệu sự cố.
- [ ] `Disconnect values` được cân nhắc khi points cách xa dù không có explicit null.
- [ ] `Show points` và raw query được dùng để điều tra timestamps khi cần.
- [ ] Cửa sổ `rate` phù hợp scrape interval; dùng `$__rate_interval` trong Grafana Prometheus query khi phù hợp.
- [ ] Query step/Min step/Max data points và time range không khiến người xem nhầm data sparse với data không tồn tại.
- [ ] Có panel `up`/freshness/metric presence cho hệ thống cần quan sát ổn định.
- [ ] Nếu muốn tìm **từng target mất metric**, không chỉ dùng `absent(metric{job=...})` cho toàn job.
- [ ] Khi một target biến khỏi discovery, có expected inventory nếu cần phát hiện sự mất đó.
- [ ] Khi dùng timestamp heartbeat, đã trừ **giá trị last success** chứ không chỉ sample timestamp.
- [ ] Với Grafana-managed alert, đã kiểm tra chính sách **No Data**, **Error** và **Missing Series** theo phiên bản.
- [ ] Với Prometheus-managed alert, đã có rules riêng cho scrape down/metric absent nếu cần.
- [ ] Đã dùng Explore/Query Inspector hoặc API kiểm chứng những đoạn thiếu; không chỉ sửa presentation rồi coi hoàn tất.

### 19.4. Trước khi bàn giao dashboard vận hành

- [ ] Panel title nói rõ đại lượng và nhóm đối tượng.
- [ ] Panel description chứa nguồn query, Unit, cửa sổ, labels và chính sách missing.
- [ ] Số series/cardinality và thời gian query nằm trong ngân sách vận hành.
- [ ] Dashboard đã được xem ở time range ngắn/dài, mobile/desktop hoặc kích thước phổ biến.
- [ ] Có thể tìm đúng target từ legend, không nhầm cluster/namespace.
- [ ] Đã kiểm thử một giá trị bằng 0, một sample null/mất, và một lỗi datasource.
- [ ] Có đường dẫn runbook hoặc panel debug cho các trường hợp mất telemetry.
- [ ] Mọi thay đổi về nhãn, query units và cách điền null đều được review như thay đổi **ngữ nghĩa dashboard**.

## 20. Tổng kết những nguyên tắc cần nhớ

**Grafana hiển thị kết quả PromQL, chứ không thay thế ngữ nghĩa PromQL.** Khi đọc dashboard cần tự trả lời được:

1. **Con số này đo gì?** Là Counter tích lũy, rate/giây, Gauge, ratio fraction hay quantile?
2. **Unit đúng thang chưa?** Percent 0–1 khác Percent 0–100; bytes khác GiB; seconds khác milliseconds; cores khác utilization %.
3. **Mỗi đường là của ai?** Legend phải phản ánh bộ nhãn còn lại sau PromQL aggregation, nhất là `cluster`/`instance`/`namespace`.
4. **Có dữ liệu thật ở mọi thời điểm được vẽ không?** Nối null chỉ là quyết định hiển thị; Last (not null) có thể là số cũ; No value không phải số đo 0.
5. **Thiếu dữ liệu có quan trọng không?** `up=0`, metric absent, mất discovery, sample quá thưa và heartbeat nghiệp vụ quá hạn có nguyên nhân và cách cảnh báo khác nhau.
6. **Có thể chứng minh từ nguồn không?** Dùng Explore, Query Inspector và Prometheus API để phân biệt query rỗng, datasource lỗi, step khác, nhãn sai và presentation issue.

Một dashboard tốt không phải dashboard **luôn có đường đẹp**, mà là dashboard **không làm người trực vận hành hiểu nhầm khi dữ liệu không còn đáng tin**.

## 21. Tài liệu tham khảo chính thức

### Grafana — cấu hình panel và datasource

- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/): Unit, Decimals, Display name, No value, Min/Max và Field overrides; giải thích việc định dạng không thay đổi dữ liệu gốc.
- [Grafana — Configure a legend](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-legend/): Visibility, List/Table, Placement, Values, series visibility và sorting.
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/): Connect null values, Disconnect values, Show points, interpolation, stack, axes, legend và value mappings.
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/stat/): single-value/reduce calculations, field naming, standard options và sparkline.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Legend Auto/Verbose/Custom, query type, Min step, Builder/Code và Query Inspector.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__interval`, `$__rate_interval`, scrape interval và variables trong dashboard.
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): lọc/gộp/biến đổi fields và hệ quả khi dữ liệu hiển thị không còn giống query result gốc.
- [Grafana — Handle missing data in Grafana Alerting](https://grafana.com/docs/grafana/latest/alerting/guides/missing-data/): No Data so với Missing Series, phương án xử lý missing data và cảnh báo riêng.
- [Grafana — Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): datasource URL, kết nối và thiết lập query/scrape interval.

### Prometheus — dữ liệu và truy vấn gốc

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, evaluation timestamps, lookback/staleness và selectors.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `absent`, `absent_over_time`, `present_over_time`, `count_over_time`, `time` và `timestamp`.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, `on`, `unless`, `or`, vector matching và comparison semantics.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): định danh một time series qua metric name và labels.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range` và cách đọc raw result/timestamps.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): các ngưỡng và sự hiện diện của alert instances khi series bị thiếu.
- [Prometheus — Grafana integration](https://prometheus.io/docs/visualization/grafana/): dùng PromQL và legend templates trên Grafana với Prometheus datasource.
