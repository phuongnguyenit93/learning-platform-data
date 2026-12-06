# delta, idelta và deriv cho dữ liệu có ngữ nghĩa gauge

## Mục tiêu bài học

Một Gauge trong Prometheus mô tả một đại lượng **có thể tăng hoặc giảm**: nhiệt độ CPU, dung lượng đĩa còn trống, lượng bộ nhớ khả dụng, số kết nối đang mở, số công việc đang chờ hoặc độ sâu hàng đợi. Khi xem đồ thị các đại lượng đó, người vận hành thường hỏi ba câu khác nhau:

1. **“Trong một khoảng thời gian, giá trị đã thay đổi bao nhiêu?”** → `delta()`.
2. **“Giữa hai lần đo gần nhất, giá trị đã thay đổi bao nhiêu?”** → `idelta()`.
3. **“Xu hướng thay đổi trung bình mỗi giây của nhiều lần đo là bao nhiêu?”** → `deriv()`.

Ba hàm có vẻ giống nhau vì đều phân tích thay đổi của một time series, nhưng chúng **không cho kết quả có cùng đơn vị**, **không dùng cùng số mẫu** và **không thể hoán đổi**. Dùng sai hàm dễ dẫn đến cảnh báo thiếu dung lượng đĩa hoặc xu hướng tăng nhiệt độ không đáng tin cậy.

Bài thuộc chương **Hàm PromQL** của module **OBSERVABILITY_METRICS_PROMETHEUS**, nối tiếp kiến thức về scrape, discovery/relabeling, loại metric, truy vấn PromQL, recording/alerting rules, lưu trữ TSDB, Grafana, chi phí truy vấn và cardinality.

Sau bài học, bạn có thể:

- Hiểu đúng cú pháp đầu vào `range-vector`, đầu ra `instant-vector` và thời điểm đánh giá của ba hàm.
- Phân biệt chênh lệch **đầu–cuối được ngoại suy**, chênh lệch **hai mẫu cuối**, và **độ dốc hồi quy tuyến tính**.
- Tính, kiểm tra dấu và **đơn vị** của các kết quả trên Gauge thực tế.
- Giải thích ảnh hưởng của scrape interval, mẫu thiếu, cửa sổ quá ngắn, bước truy vấn `step`, nhiễu, nhảy bậc và staleness.
- Không dùng `delta`/`idelta`/`deriv` để thay thế `rate`/`increase` của **Counter**.
- Thiết kế một số cảnh báo và bài thực hành với CPU temperature, free disk, memory, queue depth.

## 1. Gauge có ngữ nghĩa khác Counter thế nào?

### 1.1. Gauge: giá trị trạng thái tại từng thời điểm

Gauge biểu diễn **mức hiện tại** của một hiện tượng. Ví dụ:

```text
# HELP node_memory_MemAvailable_bytes Memory information field MemAvailable_bytes.
# TYPE node_memory_MemAvailable_bytes gauge
node_memory_MemAvailable_bytes 8589934592

# HELP example_queue_depth Number of jobs currently waiting.
# TYPE example_queue_depth gauge
example_queue_depth{queue="orders"} 37
```

Đây là dữ liệu minh họa, không phải output từ máy thật. Một Gauge có thể tăng, giảm hoặc đứng yên:

| Thời điểm | `example_queue_depth` | Diễn giải |
|---|---:|---|
| 12:00 | 10 | 10 công việc đang chờ |
| 12:01 | 18 | Hàng đợi tăng |
| 12:02 | 12 | Worker xử lý được bớt |
| 12:03 | 25 | Hàng đợi lại tăng |
| 12:04 | 20 | Hàng đợi giảm |

Điều này **không phải Counter reset** khi giảm từ 18 xuống 12 hay từ 25 xuống 20. Đó là biến động bình thường của trạng thái.

### 1.2. Counter: tăng tích lũy, reset khi khởi động lại

Counter như `http_requests_total` thường tăng theo thời gian và có thể reset về 0 khi ứng dụng khởi động lại:

```text
12:00   100
12:01   120
12:02   135
12:03     3   # Sau restart/reset
12:04    17
```

Nếu lấy chênh lệch đơn thuần, ta có thể nhận số âm rất lớn trong khi số request đã **tăng**. Vì vậy:

```promql
# Counter: đúng mục đích, có xử lý reset.
rate(http_requests_total[5m])
increase(http_requests_total[5m])

# Không dùng để tính tốc độ/khối lượng request từ Counter.
delta(http_requests_total[5m])
idelta(http_requests_total[5m])
deriv(http_requests_total[5m])
```

Về cú pháp, PromQL có thể chấp nhận các lệnh trên khi input là float samples; tuy nhiên **ngữ nghĩa nghiệp vụ sai**. Prometheus không tự sửa lỗi chọn nhầm Gauge/Counter cho các float time series chỉ vì tên hàm.

### 1.3. Chọn hàm bằng câu hỏi

| Câu hỏi | Loại dữ liệu | Hàm gợi ý | Kết quả |
|---|---|---|---|
| Nhiệt độ thay đổi bao nhiêu trong 30 phút? | Gauge | `delta(temp_celsius[30m])` | °C |
| Hai lần đo nhiệt độ cuối lệch bao nhiêu? | Gauge | `idelta(temp_celsius[2m])` | °C |
| Nhiệt độ đang có xu hướng tăng bao nhiêu °C/giây? | Gauge | `deriv(temp_celsius[30m])` | °C/s |
| Bộ nhớ khả dụng đã thay đổi bao nhiêu byte trong 1 giờ? | Gauge | `delta(node_memory_MemAvailable_bytes[1h])` | bytes |
| Số request/giây trung bình trong 5 phút? | Counter | `rate(http_requests_total[5m])` | requests/s |
| Số request tăng trong 5 phút, có xử lý reset? | Counter | `increase(http_requests_total[5m])` | requests (ngoại suy) |

`delta`, `idelta` và `deriv` không thay thế các hàm thống kê `avg_over_time`, `min_over_time`, `max_over_time`. Nếu muốn biết mức cao nhất đã đạt, **không** suy ra nó từ chênh lệch giữa các mẫu.

## 2. Cú pháp chung và loại dữ liệu PromQL

Ba hàm được gọi với một **range vector**:

```promql
delta(metric_gauge{job="node-exporter"}[30m])
idelta(metric_gauge{job="node-exporter"}[2m])
deriv(metric_gauge{job="node-exporter"}[1h])
```

`metric[30m]` yêu cầu PromQL tìm **các raw samples của mỗi time series** trong cửa sổ 30 phút trước thời điểm đánh giá. Một instant vector như `metric` đứng một mình **không phải** đầu vào đúng kiểu cho ba hàm:

```promql
# SAI VỀ KIỂU: metric là instant vector, không phải range vector.
delta(node_memory_MemAvailable_bytes)

# ĐÚNG: range vector.
delta(node_memory_MemAvailable_bytes[30m])
```

Kết quả là **instant vector**: tại một thời điểm đánh giá, mỗi series đầu vào có thể đóng góp **một giá trị thay đổi/xu hướng** (hoặc không có phần tử nếu không đủ mẫu hợp lệ).

### 2.1. Cửa sổ thời gian và sample cuối

Tại thời điểm đánh giá `t`, selector `metric[5m]` thông thường xem các mẫu trong khoảng:

```text
(t - 5 phút, t]
```

Biên trái **mở** và biên phải **đóng**. Một mẫu nằm đúng `t−5m` không thuộc cửa sổ, nhưng mẫu nằm đúng `t` thuộc cửa sổ.

**Điểm cần phân biệt:** `[5m]` là độ dài dữ liệu quá khứ để tính hàm. Nó **không** phải `step` của HTTP `query_range`. Một biểu đồ có thể tính `delta(metric[5m])` **mỗi 1 phút**, tức là các cửa sổ năm phút liên tiếp chồng lấn nhiều.

### 2.2. Scrape thực tế không bắt buộc trùng các mốc cửa sổ

Nếu Prometheus scrape mỗi 15 giây nhưng bị jitter hoặc timeout, raw samples có thể nằm ở:

```text
12:00:08, 12:00:23, 12:00:38, 12:01:09, ...
```

Không nên giả định cửa sổ `[1m]` luôn chứa đúng bốn mẫu. Số raw samples phụ thuộc lịch scrape thực, sự cố exporter, thời gian ingest, retention và staleness.

## 3. `delta()`: chênh lệch đầu–cuối trong một cửa sổ được ngoại suy

### 3.1. Ý nghĩa

`delta(v range-vector)` ước lượng **độ thay đổi giá trị Gauge trên toàn cửa sổ**. Đối với float samples, Prometheus dùng **giá trị đầu tiên và cuối cùng** trong range vector, rồi **ngoại suy** chênh lệch để đại diện cho toàn thời lượng của selector.

```promql
delta(node_memory_MemAvailable_bytes{job="node-exporter"}[1h])
```

Đọc là: “Trong khoảng một giờ tính đến thời điểm query, lượng bộ nhớ khả dụng thay đổi khoảng bao nhiêu byte?”.

- Kết quả **dương**: tại điểm cuối, trạng thái cao hơn điểm đầu (sau cách xử lý ngoại suy).
- Kết quả **âm**: trạng thái thấp hơn điểm đầu.
- Kết quả **bằng hoặc gần 0**: mức đầu–cuối gần nhau; **không** chứng minh hệ thống không có các biến động mạnh bên trong cửa sổ.

Nếu metric có đơn vị bytes, kết quả `delta` cũng có **bytes**. Nếu metric có đơn vị °C, kết quả vẫn là **°C**, **không phải °C/giây**.

### 3.2. Ngoại suy nghĩa là gì?

Ví dụ một Gauge có raw samples trong cửa sổ `(11:55,12:00]`:

| Mốc sample | Giá trị |
|---|---:|
| 11:55:30 | 10 |
| 11:57:00 | 13 |
| 11:58:30 | 16 |
| 12:00:00 | 19 |

Chênh lệch **raw đầu–cuối** là:

```text
19 - 10 = +9 đơn vị
```

Nhưng raw sample đầu xuất hiện **30 giây sau** biên trái cửa sổ. `delta()` có quy tắc ngoại suy tới biên của selector, do đó kết quả **có thể gần +10**, không đơn thuần bằng `+9`. Giá trị chính xác do thuật toán Prometheus và thời điểm các mẫu quyết định.

Ngoại suy giải thích vì sao `delta()` **có thể trả số thập phân** ngay cả khi mọi raw sample là số nguyên. Điều này không phải lỗi làm tròn hoặc mất dữ liệu.

> **Không định nghĩa `delta()` bằng phép trừ cố định “mẫu cuối − mẫu đầu” mà bỏ qua ngoại suy.** Phép trừ mô tả lõi thay đổi, còn hàm trả giá trị đã được điều chỉnh theo thời lượng cửa sổ.

### 3.3. Ví dụ dữ liệu Gauge tăng và giảm

Nhiệt độ CPU tăng:

```promql
delta(cpu_temperature_celsius{instance="host-a:9100"}[30m])
```

Nếu kết quả là `2.4`, nghĩa là nhiệt độ đã tăng **ước lượng khoảng 2,4°C trong 30 phút**. Không có nghĩa nhiệt độ hiện tại bằng 2,4°C.

Dung lượng khả dụng giảm:

```promql
delta(node_filesystem_avail_bytes{
  job="node-exporter",
  mountpoint="/var"
}[1h])
```

Kết quả `-2147483648` (nếu xuất hiện) tương ứng ước lượng giảm **2 GiB**. Đây không tự động là lỗi: bộ nhớ/đĩa khả dụng giảm có thể do hoạt động bình thường; phải so sánh với ngưỡng và bối cảnh.

Đổi sang GiB cho dashboard:

```promql
delta(node_filesystem_avail_bytes{
  job="node-exporter",mountpoint="/var"
}[1h]) / 1024^3
```

**Lưu ý:** `node_filesystem_avail_bytes` là Gauge gắn với filesystem. Nếu host có nhiều `device`, `fstype` hay bản mount lặp, cần xem label set và lựa chọn series phù hợp; không cộng vô điều kiện nhiều series trỏ tới cùng một volume.

### 3.4. Khi nào `delta()` gây hiểu nhầm?

Giả sử queue depth trong 5 phút:

```text
10 → 50 → 120 → 40 → 10
```

Đầu và cuối đều bằng 10 nên `delta()` có thể gần **0**, dù queue từng đạt **120** và có giai đoạn quá tải. Nếu yêu cầu biết mức cao nhất, dùng:

```promql
max_over_time(example_queue_depth{queue="orders"}[5m])
```

Nếu cần biết mức biến động rộng nhất, có thể xét:

```promql
max_over_time(example_queue_depth{queue="orders"}[5m])
-
min_over_time(example_queue_depth{queue="orders"}[5m])
```

Phép chênh lệch cực trị đo **biên độ trong cửa sổ**, khác với thay đổi từ đầu đến cuối. Cũng không suy ra tổng số công việc đi qua queue từ chỉ số Gauge depth; muốn đo throughput phải instrument Counter riêng.

## 4. `idelta()`: thay đổi tức thời giữa **hai raw samples cuối**

### 4.1. Ý nghĩa

`idelta(v range-vector)` trả **giá trị cuối − giá trị ngay trước nó** trong cửa sổ, **không ngoại suy** ra toàn thời lượng `[5m]`. Các mẫu cũ hơn trong cửa sổ **không trực tiếp được dùng** để tính chênh lệch.

```promql
idelta(cpu_temperature_celsius{instance="host-a:9100"}[2m])
```

Đọc là: “Giữa hai mẫu nhiệt độ gần nhất nằm trong 2 phút vừa qua, nhiệt độ đã thay đổi bao nhiêu °C?”.

### 4.2. Ví dụ tính đúng bằng tay

Giả sử tại evaluation timestamp 12:00:00, các mẫu `example_queue_depth` là:

| Sample timestamp | Giá trị |
|---|---:|
| 11:56:00 | 10 |
| 11:58:00 | 25 |
| 11:59:00 | 22 |
| 12:00:00 | 27 |

Với `idelta(example_queue_depth[5m])`:

```text
Hai mẫu cuối: 22 tại 11:59 và 27 tại 12:00
idelta = 27 - 22 = +5 công việc
```

Không lấy `27 - 10 = 17`, cũng không lấy trung bình của các lần thay đổi trước.

Điều này phù hợp khi người vận hành cần nhận ra **biến động gần nhất** hoặc một lần nhảy trạng thái bất ngờ. Tuy nhiên kết quả rất nhạy với nhiễu của hai mẫu cuối.

### 4.3. `idelta` không có đơn vị “mỗi giây”

Với nhiệt độ:

```promql
idelta(cpu_temperature_celsius[2m])
```

Kết quả là **°C**, không phải °C/s. Với Gauge bytes, kết quả là bytes. Nếu hai raw samples cuối cách nhau 15 giây, một chênh lệch +5 khác về tốc độ với cùng chênh lệch +5 khi hai mẫu cách nhau 60 giây.

Không chia máy móc `idelta(metric[2m]) / 15` và gọi đó là tốc độ nếu scrape interval thực tế có thể thay đổi hoặc thiếu scrape. Khi cần **độ dốc trung bình mỗi giây**, `deriv` trên nhiều raw samples thường phù hợp hơn cho Gauge có xu hướng tương đối tuyến tính; nếu bài toán đòi hỏi đúng tốc độ giữa hai mẫu cuối, phải xử lý cẩn thận cả **khoảng thời gian thực giữa hai sample timestamps**.

### 4.4. Tại sao cửa sổ vẫn quan trọng dù chỉ đọc hai mẫu cuối?

`idelta()` chỉ xem hai raw samples cuối **nằm trong cửa sổ yêu cầu**. Nếu chỉ một mẫu nằm trong `[1m]`, nó không có hai giá trị để trừ, nên có thể **không trả series**. Mở rộng `[5m]` có thể lấy được hai raw samples, nhưng đồng thời chúng có thể đã cách nhau xa nếu có scrape gaps.

```promql
# Khi scrape interval ~15s và dữ liệu tương đối đầy đủ
idelta(node_load1{job="node-exporter"}[2m])
```

Chọn range đủ lớn để có ít nhất hai mẫu trong những điều kiện scrape bình thường, nhưng đừng mặc định “range lớn → phản ánh thay đổi tức thời ở hiện tại” nếu metric đã ngừng cập nhật: cần kết hợp freshness và sức khỏe scrape.

### 4.5. Bẫy với sample cuối bị nhiễu

Một máy đo nhiệt độ có ba giá trị liên tiếp:

```text
40.0 → 40.1 → 45.0
```

`idelta()` trả **+4,9°C**. Đó có thể là một spike thực hoặc một mẫu lỗi. `deriv()` trên 30 phút sẽ đánh giá xu hướng dựa trên **nhiều mẫu hơn**, nhưng không phải bộ lọc loại mọi outlier; vẫn cần kiểm tra raw samples, ngưỡng nghiệp vụ và chất lượng instrumentation.

## 5. `deriv()`: độ dốc hồi quy tuyến tính theo giây

### 5.1. Khác biệt cốt lõi

`deriv(v range-vector)` ước lượng **đạo hàm theo thời gian** của các Gauge **float samples** trong range vector bằng **hồi quy tuyến tính đơn giản** (*simple linear regression*, phương pháp bình phương tối thiểu).

```promql
deriv(node_filesystem_avail_bytes{
  job="node-exporter",mountpoint="/var"
}[6h])
```

Kết quả có đơn vị **bytes/giây**. Nếu âm, vùng đĩa khả dụng có xu hướng giảm; nếu dương, nó có xu hướng tăng. Độ dốc bằng gần 0 nghĩa là **xu hướng tuyến tính tổng thể** gần bằng phẳng, không có nghĩa mọi sample đều giữ nguyên.

So sánh đơn vị:

| Hàm | Điều được tính | Đơn vị cho `node_filesystem_avail_bytes` | Ý nghĩa giá trị âm |
|---|---|---|---|
| `delta(...[1h])` | Chênh lệch đầu–cuối có ngoại suy trên toàn giờ | bytes | Dung lượng khả dụng cuối nhỏ hơn đầu |
| `idelta(...[1h])` | Chênh lệch **hai raw samples cuối** trong giờ | bytes | Lần đo mới nhất nhỏ hơn lần ngay trước |
| `deriv(...[1h])` | Độ dốc hồi quy của nhiều điểm trên giờ | bytes/giây | Xu hướng giảm dung lượng khả dụng |

### 5.2. Ví dụ hồi quy với dữ liệu tuyến tính

Giả sử một Gauge `example_queue_depth` có dữ liệu:

| Thời điểm | Giây tính từ 12:00 | Giá trị |
|---|---:|---:|
| 12:00 | 0 | 10 |
| 12:01 | 60 | 12 |
| 12:02 | 120 | 14 |
| 12:03 | 180 | 16 |

Các điểm nằm đúng trên đường thẳng `value = 10 + (2/60) × seconds`. Vì vậy:

```text
deriv(...) = +2/60 = +0,033333... công việc/giây
```

Nếu cần đọc theo **phút** trên dashboard:

```promql
deriv(example_queue_depth{queue="orders"}[5m]) * 60
```

Với dữ liệu lý tưởng như trên và cửa sổ thực sự chỉ chứa bốn điểm đã cho, kết quả là khoảng **+2 công việc/phút**. Đây chỉ là **độ dốc mức queue depth**, không phải throughput công việc xử lý/phút. Để đo số job đến/được xử lý, cần Counter `jobs_enqueued_total` / `jobs_processed_total`.

### 5.3. Cách hồi quy dùng **tất cả** mẫu hợp lệ

Cho các cặp thời gian `t_i` và giá trị Gauge `y_i`, độ dốc lý tưởng của hồi quy tuyến tính được tính bằng:

```text
slope = Σ[(t_i - mean(t)) × (y_i - mean(y))]
        ------------------------------------
               Σ[(t_i - mean(t))²]
```

Prometheus sử dụng timestamps thực của raw samples, nên nếu scrape bị lệch lưới nó vẫn xét đúng khoảng cách thời gian giữa các điểm. Độ dốc có đơn vị **đơn vị của metric / giây**, bất kể `step` bên ngoài là bao nhiêu.

Đặc tính nổi bật:

- Dùng **toàn bộ float samples** trong cửa sổ, không chỉ hai điểm biên.
- Thể hiện xu hướng tương đối tuyến tính khi dữ liệu có nhiễu.
- Có thể bỏ qua những dao động ngắn nhưng **không miễn nhiễm với outlier** hoặc thay đổi cấu trúc đột ngột.
- **Không xử lý Counter reset như `rate()`**; do đó chỉ nên dùng với Gauge.
- Cần ít nhất **hai float samples hợp lệ** để ước lượng độ dốc.

### 5.4. Ví dụ một chuỗi không tuyến tính

```text
Độ sâu hàng đợi: 10 → 60 → 10 → 70 → 10
```

Thay đổi đầu–cuối gần 0 nên `delta()` có thể gần 0. Hai điểm cuối có chênh lệch `10−70 = −60` nên `idelta()` có thể rất âm. Hồi quy tuyến tính của toàn bộ cửa sổ có thể cho độ dốc gần 0 nếu các biến động cân đối, dù mức queue từng rất cao.

Vì vậy khi giám sát **đỉnh cao nguy hiểm**, dùng:

```promql
max_over_time(example_queue_depth{queue="orders"}[5m])
```

Không dùng `deriv()` thay cho cảnh báo quá tải hiện tại nếu ý định là vượt ngưỡng queue depth.

### 5.5. So sánh `deriv` và `predict_linear`

`deriv()` trả **slope** (đơn vị/giây). `predict_linear(gauge[window], seconds_ahead)` dùng hồi quy tuyến tính để **dự đoán giá trị tương lai** từ xu hướng, chứ không trả độ dốc:

```promql
# Xu hướng giảm dung lượng đĩa (bytes/giây).
deriv(node_filesystem_avail_bytes{mountpoint="/var"}[6h])

# Giá trị dung lượng dự đoán sau 4 giờ.
predict_linear(
  node_filesystem_avail_bytes{mountpoint="/var"}[6h],
  4 * 3600
)
```

Không diễn giải `deriv(...) < 0` là “đĩa chắc chắn hết trong một giờ”. Muốn dự báo hết dung lượng cần biết **dung lượng hiện tại**, độ dốc, giới hạn và giả định rằng xu hướng tiếp diễn; dự báo tuyến tính kém tin cậy với workload theo lịch, bước nhảy dung lượng hoặc việc dọn file đột ngột.

## 6. Bảng so sánh ba hàm

| Tiêu chí | `delta(range)` | `idelta(range)` | `deriv(range)` |
|---|---|---|---|
| Dữ liệu nên dùng | Gauge | Gauge | Gauge |
| Câu hỏi | Thay đổi trên **toàn khoảng**? | Thay đổi **giữa hai mẫu mới nhất**? | **Xu hướng tốc độ** thay đổi? |
| Các mẫu chính dùng cho float | Mẫu đầu và mẫu cuối | Hai mẫu cuối | Tất cả float samples |
| Phương pháp | Chênh lệch có **ngoại suy tới toàn window** | Trừ trực tiếp, **không ngoại suy toàn window** | Hồi quy tuyến tính |
| Đơn vị trả về | Cùng đơn vị Gauge | Cùng đơn vị Gauge | Đơn vị Gauge **trên giây** |
| Tối thiểu | Hai mẫu phù hợp | Hai mẫu phù hợp | Hai float samples |
| Nhạy với hai mẫu cuối | Có (mẫu cuối ảnh hưởng kết quả) | Rất cao | Thường ít hơn nếu nhiều điểm, nhưng vẫn nhạy nhiễu/outlier |
| Bỏ qua biến động ở giữa | Có, khi tính lõi chênh lệch đầu–cuối | Có, dùng hai mẫu cuối | Không, hồi quy dùng toàn bộ điểm |
| Xử lý Counter reset | **Không** | **Không** | **Không** |
| Giá trị âm | Mức cuối giảm | Hai mẫu cuối giảm | Xu hướng giảm theo thời gian |

Không nên xếp ba hàm theo mức “chính xác” tổng quát. **Mỗi hàm trả lời một câu hỏi khác nhau**. Ví dụ `idelta()` có thể rất phù hợp để phát hiện một lần nhảy trạng thái, trong khi `deriv()` thích hợp để mô tả xu hướng nhiều điểm. Khi mục tiêu chỉ là giá trị hiện tại của Gauge, **không cần cả ba**:

```promql
node_filesystem_avail_bytes{mountpoint="/var"}
```

## 7. Ví dụ vận hành: bộ nhớ, đĩa, nhiệt độ và hàng đợi

### 7.1. Bộ nhớ khả dụng thay đổi trong 30 phút

```promql
delta(node_memory_MemAvailable_bytes{
  job="node-exporter",instance="host-a:9100"
}[30m]) / 1024^3
```

Đơn vị kết quả là **GiB**, không phải GiB/giây. Nếu kết quả `-1.5` thì lượng bộ nhớ khả dụng đã giảm ước lượng 1,5 GiB so với đầu cửa sổ. Điều này có thể do cache, tải công việc hoặc hiện tượng khác, **không đủ để chẩn đoán memory leak**.

Để biết mức sử dụng **hiện tại** hoặc áp lực bộ nhớ, cần xét thêm những metric tương ứng và hành vi ứng dụng.

### 7.2. Đĩa khả dụng giảm với tốc độ nào?

```promql
# Byte/giây
deriv(node_filesystem_avail_bytes{
  job="node-exporter",mountpoint="/var"
}[6h])

# GiB/giờ
deriv(node_filesystem_avail_bytes{
  job="node-exporter",mountpoint="/var"
}[6h]) * 3600 / 1024^3
```

Nếu kết quả là `-0.7 GiB/giờ` thì trong **cửa sổ sáu giờ**, hồi quy tuyến tính gợi ý dung lượng khả dụng giảm với tốc độ khoảng 0,7 GiB mỗi giờ. Đây là **một xu hướng**, không phải bảo đảm giờ tiếp theo sẽ giảm đúng 0,7 GiB.

Không lấy thêm `rate(node_filesystem_avail_bytes[6h])`: metric này là Gauge, không phải Counter, và `rate` có thể hiểu các lần giảm như reset.

### 7.3. Hàng đợi mới nhất tăng hay giảm?

```promql
idelta(example_queue_depth{queue="orders"}[2m])
```

Nếu +12, hai mẫu gần nhất chênh nhau 12 công việc; **không** có nghĩa “12 công việc/giây”, cũng không cho biết tổng số job đến queue. Khi cần tổng job đã enqueue trong 5 phút:

```promql
increase(example_jobs_enqueued_total{queue="orders"}[5m])
```

Hai metric **Gauge depth** và **Counter enqueued_total** mô tả hai hiện tượng khác nhau.

### 7.4. Nhiệt độ có xu hướng tăng?

```promql
deriv(cpu_temperature_celsius{job="sensors"}[20m]) * 60
```

Kết quả đơn vị **°C/phút**. Nếu muốn cảnh báo nguy cơ quá nhiệt, đừng chỉ nhìn slope: nhiệt độ có thể **đã rất cao nhưng ổn định**, khi đó `deriv≈0`. Kết hợp điều kiện **nhiệt độ hiện tại** và **độ dốc**, hoặc đặt cảnh báo ngưỡng nhiệt độ riêng.

### 7.5. Không dùng Gauge Counter giả

Một exporter có metric `failed_jobs_total` nhưng lại reset nó về 0 sau mỗi phút không theo vòng đời Counter; tên và ngữ nghĩa của metric đã không nhất quán. Đừng “sửa” nó bằng `delta()` một cách mù quáng. Nên sửa instrumentation/định nghĩa metric ở nguồn. PromQL không thay thế được việc phân loại chính xác bản chất đại lượng.

## 8. Cửa sổ đánh giá, `step` và số mẫu hợp lệ

### 8.1. Ba hàm được tính lại tại mỗi mốc query

Một API range query:

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=deriv(node_filesystem_avail_bytes{mountpoint="/var"}[1h])' \
  --data-urlencode 'start=2026-12-01T12:00:00Z' \
  --data-urlencode 'end=2026-12-01T13:00:00Z' \
  --data-urlencode 'step=5m'
```

Yêu cầu Prometheus **đánh giá lại** `deriv(...[1h])` ở các mốc 12:00, 12:05, 12:10, ..., 13:00. Ở mỗi mốc `t`, biểu thức sử dụng các raw samples trong cửa sổ `(t-1h, t]`; các cửa sổ của các mốc liền nhau **chồng lên nhau 55 phút**.

Tham số `step=5m` **không** làm Prometheus scrape mỗi 5 phút. Nếu `scrape_interval=15s` và các scrape thành công, mỗi cửa sổ 1 giờ có thể chứa hàng trăm raw samples. Kết quả là **độ dốc đánh giá theo khoảng cách 5 phút**, chứ không phải “độ dốc giữa hai scrape cách nhau 5 phút”.

### 8.2. Khi cửa sổ chứa ít hơn hai mẫu

| Dữ liệu trong cửa sổ | `delta` | `idelta` | `deriv` |
|---|---|---|---|
| Không có mẫu | Không trả kết quả cho series đó | Không trả | Không trả |
| Một mẫu float | Không đủ hai điểm | Không đủ hai điểm | Không đủ hai điểm |
| Hai mẫu float | Có thể trả thay đổi ngoại suy | Chênh lệch hai mẫu | Độ dốc giữa hai điểm |
| Nhiều mẫu float | Xét mẫu đầu/cuối và ngoại suy | Chỉ hai mẫu cuối | Hồi quy toàn bộ các mẫu |

**Không có kết quả** không giống kết quả **bằng 0**. Nếu muốn phát hiện các đích giám sát mất dữ liệu, phải xét riêng `up`, sự hiện diện của metric, trạng thái discovery và khoảng thời gian có dữ liệu.

Một cửa sổ quá ngắn so với scrape interval có thể chỉ chứa một mẫu. Ví dụ:

```promql
# Có thể trả vector rỗng khi scrape mỗi 60 giây.
deriv(node_memory_MemAvailable_bytes[30s])
```

Nếu scrape 60 giây, cửa sổ `[30s]` thường không chứa hai điểm. Đặt cửa sổ dài hơn (ví dụ `[5m]` hoặc `[15m]` tùy bài toán), đồng thời kiểm tra tỉ lệ scrape thành công.

### 8.3. Mẫu thiếu và ảnh hưởng tới kết luận

Giả sử scrape bình thường cách nhau 15 giây, nhưng trong năm phút exporter mất kết nối. Khi phục hồi, một biểu thức `idelta(gauge[10m])` có thể chọn hai mẫu cuối **cách nhau hơn năm phút** nếu chúng vẫn nằm trong cửa sổ. Kết quả là chênh lệch **hai lần đo cuối**, không phải biến động trong 15 giây gần nhất.

`deriv(gauge[10m])` cũng có thể dựa trên một tập rất ít mẫu và cho slope khó tin cậy. `delta(gauge[10m])` còn có thể ngoại suy tới biên cửa sổ khi các điểm cách xa ranh giới.

Vì thế:

1. Kiểm tra `up{job="..."}` và lỗi scrape; `up=1` chỉ nói lần scrape gần nhất thành công, không bảo đảm cửa sổ lịch sử đầy đủ.
2. Quan sát **số raw samples** bằng `count_over_time(gauge[window])`.
3. Nếu data đã mất vì stale hoặc target biến mất, phân biệt “không trả series” với “Gauge đang ổn định”.
4. Khi cần cảnh báo quan trọng, cân nhắc điều kiện đủ raw samples và khoảng thời gian giám sát liên tục.

Ví dụ:

```promql
count_over_time(node_filesystem_avail_bytes{
  job="node-exporter",mountpoint="/var"
}[6h])
```

Hàm `count_over_time` đếm raw samples trong cửa sổ, **không** đếm số lần Prometheus đã đánh giá `deriv` ở các `step`. Nếu 6 giờ có rất ít mẫu dù cấu hình scrape là 15 giây, phải điều tra tình trạng thu thập.

### 8.4. Nhãn thay đổi có thể tạo nhiều series

Một Pod thay mới, địa chỉ IP thay đổi, hoặc relabeling tạo `instance` khác sẽ khiến Prometheus lưu dữ liệu dưới **label set mới**. Các hàm `delta`, `idelta` và `deriv` xử lý **từng series riêng**, không tự ghép dữ liệu của hai Pod chỉ vì chúng cùng tên ứng dụng.

Ví dụ `deriv(node_filesystem_avail_bytes[6h])` trên một Node Exporter ổn định và trên hai container thay nhau chạy không có cùng ý nghĩa. Nếu cần một xu hướng ứng dụng logic qua nhiều replicas, phải cân nhắc cách **tổng hợp Gauge** và vấn đề node/replica thay đổi; không nên tùy ý `sum` trước/sau các hàm rồi mặc định chúng tương đương.

## 9. Ngữ nghĩa Histogram và các kiểu sample mới

Phần lớn ví dụ Gauge thông dụng như temperature, free bytes, memory availability là **float samples**. Tuy nhiên Prometheus hiện đại có thể lưu **native histogram samples**, trong đó có những histogram mang ngữ nghĩa **gauge**.

Các hàm có hỗ trợ khác nhau:

| Hàm | Float Gauges | Gauge native histograms | Mixed float/hist samples |
|---|---|---|---|
| `delta` | Có, chênh lệch được ngoại suy | Có, áp dụng phép chênh lệch tương ứng lên thành phần histogram | Một range chứa hỗn hợp hai kiểu thường bị **loại khỏi kết quả**, kèm warning. |
| `idelta` | Có, chênh lệch hai mẫu cuối | Có, chênh lệch hai mẫu histogram cuối | Nếu **hai mẫu cuối** khác kiểu, series thường bị loại, có warning. |
| `deriv` | Có, hồi quy trên float samples | **Không** tính slope trực tiếp cho histogram-only series | Với mixed range, chỉ float samples được dùng và có thể có annotation; histogram-only bị bỏ qua. |

Đây là **chi tiết nâng cao** dành cho Prometheus có native histograms, không thay đổi nguyên tắc chính của bài: chọn hàm theo **ngữ nghĩa Gauge hay Counter**. Trong Prometheus hỗ trợ native histograms, loại histogram có thể mang thông tin “counter histogram” hoặc “gauge histogram”, nên những thao tác không phù hợp có thể sinh warning.

Không áp dụng `delta` cho một **Counter native histogram** chỉ vì histogram có buckets; khi thành phần có ngữ nghĩa Counter cần dùng `rate`/`increase` thích hợp. Khi debug một truy vấn thiếu series, xem cả **warnings/infos** trong API response chứ không chỉ `data.result`.

## 10. So sánh với các hàm liên quan

| Hàm | Dành cho | Ý nghĩa | Điểm khác |
|---|---|---|---|
| `rate(counter[5m])` | Counter | Tốc độ tăng trung bình mỗi giây, có xử lý reset | Khác `deriv` vì Counter reset không được xem là xu hướng giảm. |
| `irate(counter[5m])` | Counter | Tốc độ tăng dựa trên hai mẫu cuối và xử lý reset | Khác `idelta` về **đơn vị/giây** và ngữ nghĩa Counter. |
| `increase(counter[5m])` | Counter | Tổng mức tăng có xử lý reset và ngoại suy trong window | Khác `delta` vì reset Counter được xử lý. |
| `delta(gauge[5m])` | Gauge | Thay đổi mức Gauge trên toàn cửa sổ | Đơn vị gốc, dùng đầu/cuối và ngoại suy. |
| `idelta(gauge[5m])` | Gauge | Chênh lệch hai mẫu Gauge cuối | Đơn vị gốc, không ngoại suy. |
| `deriv(gauge[5m])` | Gauge float | Xu hướng hồi quy tuyến tính/giây | Dùng nhiều điểm, đơn vị/giây. |
| `max_over_time(gauge[5m])` | Gauge | Mức cao nhất được đo trong window | Không đo thay đổi; phát hiện spike. |
| `min_over_time(gauge[5m])` | Gauge | Mức thấp nhất được đo trong window | Không đo thay đổi. |
| `avg_over_time(gauge[5m])` | Gauge | Trung bình các mẫu trong window | Không trực tiếp trả slope hoặc delta. |
| `changes(gauge[5m])` | Giá trị float/hist phù hợp | Số lần giá trị thay đổi qua các mẫu liên tiếp | Không nói mức thay đổi bao nhiêu. |
| `predict_linear(gauge[6h], 3600)` | Gauge float | Ước lượng giá trị sau 1 giờ | Dùng hồi quy để **dự đoán mức**, không trả slope. |

**Lưu ý về `irate`:** kết quả của hai mẫu Counter cuối được tính dưới dạng tốc độ **mỗi giây** và có logic reset Counter; nó không phải `idelta` đổi tên. Vì thế không viết `irate(cpu_temp_celsius[5m])` khi metric biểu diễn nhiệt độ.

### 10.1. Ví dụ phản ví dụ về Counter reset

Counter có ba raw samples:

```text
t0:  200
t1:  240
t2:   15  # Reset sau restart
```

`idelta(counter[5m])` giữa hai mẫu cuối trả **15−240 = −225** (đơn vị count). Nó dễ bị diễn giải sai thành “số request âm”. Trong khi đó, `irate(counter[5m])` nhận biết Counter reset theo quy tắc của hàm và ước lượng tốc độ tăng từ các mẫu mới nhất, với khoảng thời gian thực giữa chúng.

`delta(counter[5m])` cũng có thể âm vì chênh lệch đầu/cuối, và `deriv(counter[5m])` có thể cho slope âm do reset. Do đó **không dùng cả ba hàm Gauge** để tìm số request tăng.

## 11. Thiết kế alerting rules từ biến động Gauge

Một cảnh báo tốt cần trả lời **vấn đề nghiệp vụ** và xem xét cả **mức hiện tại**, **tốc độ/xu hướng** và **chất lượng dữ liệu**.

### 11.1. Cảnh báo dung lượng đĩa giảm nhanh

Ví dụ phát hiện xu hướng giảm hơn **1 GiB/giờ** trong một cửa sổ sáu giờ:

```promql
deriv(node_filesystem_avail_bytes{
  job="node-exporter",mountpoint="/var"
}[6h]) < -(1024^3 / 3600)
```

Vế phải có đơn vị bytes/giây (xấp xỉ `−298.262 bytes/s`). Điều kiện chỉ nói xu hướng **đang tiêu tốn dung lượng nhanh**, không nói rằng volume đã sắp đầy. Một volume rất lớn có thể giảm nhanh nhưng chưa nguy cấp; một volume gần hết có thể giảm chậm nhưng vẫn cấp bách.

Kết hợp với điều kiện ngưỡng:

```promql
(
  node_filesystem_avail_bytes{
    job="node-exporter",mountpoint="/var"
  } < 5 * 1024^3
)
and on (job, instance, device, mountpoint, fstype)
(
  deriv(node_filesystem_avail_bytes{
    job="node-exporter",mountpoint="/var"
  }[6h]) < -(1024^3 / 3600)
)
```

Phép `and on(...)` yêu cầu có một series match ở vế phải với các nhãn đã chọn. Với dữ liệu thực tế, cần xác nhận nhãn của `node_filesystem_avail_bytes` và chọn bộ nhãn định danh filesystem phù hợp. Tránh chồng lẫn mounts/container volumes và thiết kế alert đúng với SLA thực.

### 11.2. Cảnh báo một lần nhảy bất thường

Giả sử sensor báo nhiệt độ nhiệt độ CPU từ 55°C sang 67°C trong một lần scrape:

```promql
idelta(cpu_temperature_celsius{job="sensors"}[2m]) > 10
```

Điều kiện phát hiện bước nhảy trên 10°C giữa hai raw samples cuối. **Không** diễn giải thành “nhiệt độ tăng >10°C mỗi phút” nếu thời gian thực giữa hai samples không đúng một phút.

Vì `idelta` chỉ dùng **hai mẫu cuối**, sau khi có mẫu mới giá trị có thể nhanh chóng giảm. Quy tắc `for: 5m` có thể không phù hợp nếu muốn bắt một sự kiện nhảy ngắn; hãy cân nhắc cảnh báo không có `for` hoặc giám sát dấu hiệu bằng log/event counter, cùng với ngưỡng nhiệt độ hiện tại. Nếu sensor có nhiễu đo, cần lọc nhiễu và kiểm tra ngưỡng trước khi đưa vào production.

### 11.3. Cảnh báo biến động bộ nhớ khả dụng

```promql
delta(node_memory_MemAvailable_bytes{
  job="node-exporter"
}[30m]) < -2 * 1024^3
```

Câu hỏi của rule là “bộ nhớ khả dụng giảm ước lượng hơn 2 GiB trong 30 phút”, **không** phải “còn dưới 2 GiB”. Nếu cần cảnh báo thiếu bộ nhớ hiện tại, so sánh trực tiếp Gauge:

```promql
node_memory_MemAvailable_bytes{job="node-exporter"} < 2 * 1024^3
```

Trong thực tế, tổng lượng RAM, memory pressure, cache và hành vi ứng dụng ảnh hưởng việc chọn ngưỡng. Hai biểu thức phải được đánh giá theo mục tiêu riêng.

### 11.4. Ví dụ rules file có tên và chú thích rõ

```yaml
groups:
  - name: gauge-trends.rules
    interval: 1m
    rules:
      - alert: FilesystemFreeSpaceDecliningRapidly
        expr: |
          deriv(node_filesystem_avail_bytes{
            job="node-exporter",mountpoint="/var"
          }[6h]) < -(1024^3 / 3600)
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Dung lượng khả dụng đang giảm nhanh trên {{ $labels.instance }}"
          description: "Kiểm tra mức hiện tại, dọn file theo lịch và các raw samples trước khi dự báo."

      - alert: GaugeSamplesMissing
        expr: |
          up{job="node-exporter"} == 1
          unless on(job, instance)
          count_over_time(node_memory_MemAvailable_bytes{
            job="node-exporter"
          }[10m]) >= 2
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Thiếu mẫu Gauge bộ nhớ trên {{ $labels.instance }}"
```

Rule `GaugeSamplesMissing` minh họa cách dùng **tập target kỳ vọng là những Node Exporter scrape thành công** để phát hiện Gauge thiếu hoặc quá ít mẫu. Nếu một exporter không cung cấp metric đó theo thiết kế, phải **lọc lại nhóm target mong đợi**; nếu không sẽ tạo false positives.

Kiểm tra cú pháp rules file:

```bash
promtool check rules /etc/prometheus/rules/gauge-trends.yml
```

Các lệnh và ví dụ trên chỉ là mẫu kiến trúc: cần lưu file rules, cấu hình `rule_files`, reload Prometheus và xác nhận trong môi trường lab trước khi áp dụng thực tế. Không phải mọi máy đều có mount `/var` riêng; một rule nên khớp label set đúng với mục tiêu.

## 12. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `delta()` không trả số nguyên dù raw samples nguyên | Hàm **ngoại suy tới toàn range** | Xem timestamp mẫu đầu/cuối và giới hạn cửa sổ. |
| `idelta()` trả +5 nhưng `delta()` trả +20 | `idelta` chỉ hai mẫu cuối; `delta` xem đầu/cuối toàn cửa sổ | Xem raw samples và phân biệt câu hỏi. |
| `deriv()` trả số âm rất nhỏ | Đơn vị là **mỗi giây**, không phải mỗi giờ | Nhân `3600` khi muốn đơn vị/giờ. |
| `deriv()` không trả kết quả | Ít hơn hai **float samples**, hoặc chỉ có histogram | Dùng `count_over_time`, kiểm tra sample type. |
| `idelta()` không trả kết quả khi range ngắn | Chỉ có 0–1 sample trong cửa sổ | Mở rộng range hợp lý, kiểm tra scrape interval. |
| `idelta()` thay đổi mạnh từng điểm Grafana | Nhạy với hai mẫu cuối và nhiễu | Dùng `deriv`/`avg_over_time` nếu cần xu hướng êm hơn. |
| `delta()` gần 0 nhưng hệ thống từng spike | Mức đầu và cuối gần bằng nhau | Xem `max_over_time`/`min_over_time` và raw data. |
| Dùng `delta(counter[5m])` thấy mức tăng âm | Counter reset không được xử lý | Sử dụng `increase`/`rate`. |
| Dùng `deriv(counter[5m])` thấy slope bất thường | Hồi quy qua Counter reset | Dùng `rate` cho Counter. |
| Dashboard thiếu điểm ở một số step | Series stale, range thiếu raw samples hoặc selector sai | So sánh từng evaluation time và `up`. |
| Kết quả khác khi đổi `step` của graph | Cửa sổ được đánh giá ở các mốc khác nhau | So sánh cùng timestamp và cùng range. |
| Một Gauge không còn cập nhật nhưng trend trông ổn | Stale/missing sample bị nhầm với giá trị ổn định | Kiểm tra `timestamp()`, `up`, target và inventory. |
| Histogram bị lược bỏ khỏi `deriv` | `deriv` chỉ tính float samples | Xem API warnings/infos và sample type. |
| Cảnh báo quá nhiều target | Không lọc đúng `job`, `instance`, `mountpoint` hoặc label cardinality cao | Xem nhãn trong TSDB và giới hạn selector. |

### 12.1. Một trình tự debug hiệu quả

1. **Xác nhận metric là Gauge theo nghiệp vụ**, không chỉ dựa vào tên và type trong HELP.
2. Truy vấn **metric gốc** tại thời gian cần kiểm tra: `metric{labels...}`.
3. Xem **mức thay đổi trong các raw samples** và số lượng mẫu: `count_over_time(metric[window])`.
4. Chạy cả `delta`, `idelta`, `deriv` cùng một cửa sổ và kiểm tra **đơn vị khác nhau** trước khi so sánh.
5. Nếu thấy `NaN`, vector rỗng hoặc warning, kiểm tra ít nhất hai mẫu, giá trị ±Inf, mẫu float/native histogram trộn, scrape gaps và staleness.
6. Với đồ thị, kiểm tra **start/end/step** và window thực của Grafana; cùng một cửa sổ `[1h]` không có nghĩa là một lần tính mỗi giờ.
7. Khi tạo alert, phân biệt cảnh báo **trạng thái hiện tại**, **bước nhảy**, **xu hướng** và **thiếu dữ liệu**.

## 13. Bài thực hành có lời giải

### 13.1. Bài 1 — chênh lệch hai mẫu cuối

Một Gauge có các raw samples theo thứ tự:

```text
t=12:00, value=10
t=12:01, value=18
t=12:02, value=12
t=12:03, value=21
```

Giả sử toàn bộ các mẫu trên nằm trong cửa sổ lúc đánh giá 12:03. `idelta(metric[5m])` là bao nhiêu?

**Đáp án:** `21−12 = +9` đơn vị Gauge. Không lấy `21−10=11` vì đó là chênh lệch mẫu đầu–cuối, không phải hai mẫu cuối.

### 13.2. Bài 2 — chiều thay đổi của delta

Dung lượng đĩa khả dụng có giá trị đầu cửa sổ 80 GiB và cuối cửa sổ 76 GiB; các mẫu đủ gần biên. Dự đoán **dấu** và **đơn vị** của `delta(node_filesystem_avail_bytes[1h])`.

**Đáp án:** kết quả **âm**, đơn vị **bytes** (hoặc GiB sau khi chia `1024^3`). Giá trị tuyệt đối ước lượng phụ thuộc ngoại suy, không bắt buộc bằng chính xác 4 GiB nếu mẫu đầu/cuối không nằm đúng biên.

### 13.3. Bài 3 — độ dốc hồi quy tuyến tính

Gauge mẫu:

```text
t=0s    y=10
t=60s   y=12
t=120s  y=14
t=180s  y=16
```

Giả sử các mẫu thuộc cùng range. `deriv(metric[4m])` là bao nhiêu?

**Đáp án:** `+2/60 ≈ +0,03333` đơn vị/giây vì dữ liệu nằm đúng đường thẳng tăng hai đơn vị mỗi phút. Nhân `60` để hiển thị **+2 đơn vị/phút**.

### 13.4. Bài 4 — delta khác idelta

Trong cửa sổ, raw samples là:

```text
10, 50, 20, 100, 11
```

**Yêu cầu:** không cần tính ngoại suy chính xác, giải thích `delta` và `idelta` nhìn thấy điều gì, và nên dùng hàm nào để bắt mức 100.

**Đáp án:** `delta` dựa trên đầu 10 và cuối 11, nên mức thay đổi tổng thể nhỏ, có thể gần 0 hoặc một chút dương sau ngoại suy. `idelta` = `11−100 = −89`, phản ánh lần giảm mới nhất. Để bắt mức cao nhất 100 dùng `max_over_time(metric[window])`; `deriv` không có mục tiêu phát hiện đỉnh đơn lẻ.

### 13.5. Bài 5 — Counter reset

Counter `http_requests_total` tăng `100 → 120 → 3` do restart.

**Câu hỏi:** có nên dùng `delta()` hoặc `deriv()` để tính request/giây không?

**Đáp án:** không. Chọn `rate(http_requests_total[5m])` vì Counter có reset và cần tốc độ/giây; nếu muốn số request tăng trong khoảng, dùng `increase(http_requests_total[5m])`.

### 13.6. Bài 6 — thiếu mẫu

Target scrape mỗi 60 giây, nhưng bạn truy vấn `idelta(metric[20s])` tại một thời điểm bất kỳ.

**Đáp án:** phần lớn thời điểm không có đủ hai raw samples trong cửa sổ 20 giây nên không có kết quả. Tăng cửa sổ phù hợp với scrape interval và kiểm tra dữ liệu thực. **Không** biến một kết quả rỗng thành `0` mà chưa xác định lý do.

### 13.7. Bài 7 — đơn vị và chuyển đổi

`deriv(node_filesystem_avail_bytes[6h])` trả `−500000`. Ý nghĩa theo đơn vị nào? Giá trị tính theo GiB/giờ là bao nhiêu?

**Đáp án:** `−500000 bytes/giây`. Đổi sang GiB/giờ:

```text
(-500000 bytes/s) × 3600 s/h ÷ 1024³ bytes/GiB
≈ -1,68 GiB/h
```

Nghĩa là dung lượng trống có xu hướng giảm khoảng 1,68 GiB mỗi giờ trên cửa sổ đã chọn.

### 13.8. Bài 8 — bước đánh giá và khoảng dữ liệu

Client dùng `query_range step=1m` với:

```promql
deriv(node_memory_MemAvailable_bytes[30m])
```

**Đáp án:** Prometheus tính một giá trị slope tại **mỗi mốc cách nhau 1 phút**, từ các raw samples trong cửa sổ **30 phút trước mốc đó**. Không phải lấy hai mẫu cách nhau 1 phút rồi trừ; đó không phải cách `deriv` hoạt động.

### 13.9. Bài 9 — điều kiện cảnh báo

Một host có 100 GiB đĩa khả dụng và tốc độ giảm `−2 GiB/giờ`; host khác còn 2 GiB nhưng đang giữ nguyên. Nếu alert chỉ dùng:

```promql
deriv(node_filesystem_avail_bytes[6h]) < -(1024^3/3600)
```

host nào có thể kích hoạt?

**Đáp án:** host thứ nhất có thể kích hoạt vì xu hướng giảm vượt 1 GiB/giờ; host thứ hai có thể **không** kích hoạt vì slope≈0, mặc dù đang rất ít dung lượng. Cần **cảnh báo ngưỡng dung lượng tuyệt đối** bên cạnh cảnh báo xu hướng.

### 13.10. Bài 10 — chọn hàm đúng với câu hỏi

Hãy ghép câu hỏi với hàm thích hợp:

| Câu hỏi | Đáp án |
|---|---|
| Nhiệt độ tăng bao nhiêu trong một giờ? | `delta(cpu_temp_celsius[1h])` |
| Hai lần đo queue gần nhất thay đổi bao nhiêu job? | `idelta(example_queue_depth[2m])` |
| Dung lượng đĩa có xu hướng giảm bao nhiêu byte mỗi giây? | `deriv(node_filesystem_avail_bytes[6h])` |
| Tổng request tăng bao nhiêu trong 5 phút với Counter reset? | `increase(http_requests_total[5m])` |
| Giá trị queue lớn nhất trong 10 phút? | `max_over_time(example_queue_depth[10m])` |
| Dự đoán dung lượng còn trống sau 4 giờ với xu hướng tuyến tính? | `predict_linear(node_filesystem_avail_bytes[6h],4*3600)` |

Tên metrics trong bảng là ví dụ. Với Node Exporter và exporter khác nhau, cần kiểm tra tên thực tế và tập nhãn đang có trong TSDB.

### 13.11. Lab trên Prometheus và Grafana

1. Tìm một **Gauge thực** như `node_memory_MemAvailable_bytes` hoặc `node_filesystem_avail_bytes`; xem labels `instance`/`device`/`mountpoint`.
2. Chọn cùng một series và thời điểm; chạy `metric`, `delta(metric[30m])`, `idelta(metric[30m])`, `deriv(metric[30m])`.
3. Ghi lại **đơn vị**, **dấu** và **số raw samples** qua `count_over_time(metric[30m])`.
4. Thay cửa sổ từ 30 phút sang 2 giờ: ghi nhận tại sao `delta` khác, `idelta` có thể giống nếu hai mẫu cuối không đổi, và `deriv` phản ánh xu hướng dài hơn.
5. Chuyển dashboard sang range query với `step=1m` rồi `step=5m`: so sánh **các timestamp** và tránh so giá trị ở hai mốc khác nhau như cùng một quan sát.
6. Khi có môi trường kiểm thử, tạo một Gauge tăng đều, một Gauge có spike và một Counter reset; xác minh các hàm trả kết quả phù hợp ý nghĩa dữ liệu.
7. Kiểm tra missing data bằng cách tắt exporter **trong lab**, không làm gián đoạn hệ thống thật; đối chiếu `up` và các kết quả vector rỗng.

**Tiêu chí hoàn thành:** người học giải thích được **đơn vị** và **độ dài dữ liệu** của mỗi phép đo, không nhầm giữa Counter và Gauge, biết xử lý cửa sổ thiếu mẫu và chọn alert cho trạng thái/xu hướng đúng mục tiêu.

## 14. Checklist ghi nhớ

- `delta(gauge[window])`: **thay đổi Gauge đầu–cuối được ngoại suy cho toàn cửa sổ**; đơn vị kết quả bằng đơn vị Gauge, không phải mỗi giây.
- `idelta(gauge[window])`: **chênh lệch hai raw samples cuối** trong cửa sổ; không ngoại suy, không tự chia cho khoảng thời gian giữa hai mẫu.
- `deriv(gauge[window])`: **độ dốc hồi quy tuyến tính/giây** từ nhiều float samples; không phải chênh lệch đầu/cuối và không phải bộ lọc outlier.
- Cả ba cần **ít nhất hai mẫu thích hợp**; vector rỗng do thiếu dữ liệu không đồng nghĩa kết quả bằng 0.
- Chọn **Gauge** cho ba hàm; với **Counter** có reset, dùng `rate`/`irate`/`increase` tùy câu hỏi, không cố suy luận tốc độ bằng `delta` hoặc `deriv`.
- `[5m]` là cửa sổ sample tại mỗi evaluation time; `step` của range query là khoảng cách **đánh giá lại** biểu thức và không thay đổi lịch scrape.
- `delta≈0` hay `deriv≈0` **không** bảo đảm không từng có spike; dùng `max_over_time`/`min_over_time` cho cực trị và alert mức hiện tại riêng.
- Với native histograms, `delta` và `idelta` có quy tắc trên **gauge histograms**; `deriv` chỉ xử lý float samples. Đọc API warnings/infos khi có mixed sample types.
- Khi dựng dashboard/alert, kiểm tra **labels, đơn vị, số raw samples, khoảng scrape, staleness, cardinality và ý nghĩa nghiệp vụ** trước khi diễn giải một con số xu hướng.

## Tài liệu tham khảo

- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): tài liệu chuẩn của `delta()`, `idelta()`, `deriv()`, `rate()`, `increase()`, `predict_linear()` và các hàm `*_over_time()`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range-vector selectors, time evaluation, lookback, sample types và native histograms.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): đơn vị/biểu thức số, toán tử so sánh, aggregation và vector matching.
- [Prometheus — Native Histograms](https://prometheus.io/docs/specs/native_histograms/): Gauge vs Counter histogram samples, tác động của mixed sample types với `delta`/`idelta`/`deriv`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range queries, `step`, timestamps và warnings/infos trong response.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, annotations và đánh giá rules.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): đặt tên Gauges/Counters, đơn vị đo và kiểm soát cardinality.
