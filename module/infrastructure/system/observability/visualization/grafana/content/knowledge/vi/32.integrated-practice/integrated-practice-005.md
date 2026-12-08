# Ghép metric có đơn vị khác nhau và kiểm chứng từng bước tính toán

## 1. Mục tiêu bài thực hành

Trong chương **Thực hành tổng hợp** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học xây dựng một dashboard giúp đánh giá tình trạng dịch vụ bằng nhiều loại metrics từ Prometheus, sau đó trình bày và kiểm chứng kết quả trong Grafana. Các metric có thể biểu diễn những đại lượng hoàn toàn khác nhau: lưu lượng requests/giây, tỷ lệ lỗi phần trăm, độ trễ mili giây, CPU utilization phần trăm, dung lượng bộ nhớ byte hoặc số lượng kết nối.

Khi ghép các metric vào một dashboard, điều quan trọng là **giữ đúng ý nghĩa và đơn vị của từng đại lượng**. Không thể cộng trực tiếp `250 requests/s + 420 ms + 65% CPU` để tạo ra một tổng có ý nghĩa. Phải xác định đại lượng cần tính, kiểm tra thứ nguyên của từng đầu vào, chuyển đổi đơn vị nếu cần, rồi kiểm chứng từng bước trung gian.

Bài thực hành dùng tình huống dịch vụ **checkout** trong môi trường `lab`. Người học sẽ:

1. Phân biệt metric thô, metric dẫn xuất, đơn vị hiển thị và thứ nguyên vật lý.
2. Xác định metric nào có thể cộng, chia hoặc so sánh hợp lệ.
3. Tính request rate và error rate từ Prometheus counters.
4. Tính error ratio (%) từ hai rate có cùng đơn vị.
5. Tính p95 latency từ histogram và đổi seconds sang milliseconds đúng cách.
6. Tính CPU utilization và memory utilization theo phần trăm.
7. Đối chiếu từng công thức với giá trị mẫu bằng phép tính tay.
8. Kiểm tra label population, time window, vector matching và trường hợp thiếu dữ liệu.
9. Dùng Grafana panels, expressions, transformations và units để trình bày kết quả.
10. Kiểm chứng bằng Explore, Query Inspector, Stat/Table và dashboard time range.
11. Thực hiện một bài lab tổng hợp, ghi expected/actual và xác định sai lệch.
12. Đưa ra kết luận vận hành có caveats, không để một chỉ số tổng hợp che khuất metric thành phần.

**Kết quả cuối:** một dashboard có thể đọc cùng lúc request rate, error ratio, p95 latency, CPU và memory; mọi phép tính dẫn xuất có công thức, đơn vị, population và cách kiểm chứng rõ ràng.

## 2. Thứ nguyên, đơn vị và phép tính hợp lệ

Trước khi viết PromQL hoặc thêm panel, hãy xác định **đại lượng đang đo**. Đơn vị là cách biểu diễn đại lượng; thứ nguyên cho biết bản chất của nó.

### 2.1. Phân biệt các khái niệm

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Đại lượng | Request throughput | Số request được metric ghi nhận trong mỗi đơn vị thời gian |
| Thứ nguyên | Requests/time | Bản chất của request rate |
| Đơn vị | `requests/s` | Cách biểu diễn cụ thể |
| Giá trị số | `250` | Chỉ có ý nghĩa khi biết đại lượng và đơn vị |
| Unit formatter | `req/s` trong Grafana | Cách trình bày giá trị trên panel |
| Numeric conversion | `0.42 s × 1000` | Thay đổi giá trị số và đơn vị thành `420 ms` |

**Unit formatter không tự động sửa công thức.** Nếu query trả `0.42` giây nhưng panel được gán đơn vị milliseconds, Grafana có thể hiển thị `0.42 ms`, sai ý nghĩa. Phải đổi số thành `420` trước khi gán unit `ms`, hoặc giữ số `0.42` và gán unit seconds.

### 2.2. Quy tắc kiểm tra thứ nguyên

| Phép toán | Điều kiện | Ví dụ hợp lệ |
|---|---|---|
| Cộng/trừ | Hai đại lượng cùng thứ nguyên và population/time semantics tương thích | `250 req/s - 5 req/s = 245 req/s` |
| Nhân với hằng số không đơn vị | Giữ thứ nguyên của metric | `0.42 s × 1000 = 420 ms` |
| Chia hai đại lượng cùng thứ nguyên | Kết quả không thứ nguyên | `5 req/s ÷ 250 req/s = 0.02` |
| Chia đại lượng khác thứ nguyên | Tạo đại lượng dẫn xuất mới, phải giải thích | `bytes ÷ seconds = bytes/s` |
| So sánh với threshold | Threshold phải dùng cùng đơn vị và cùng semantics | `p95_ms > 500 ms` |
| Cộng các phần trăm | Chỉ hợp lệ khi chúng biểu diễn các phần không trùng lặp của cùng một tổng theo cùng định nghĩa | Tỷ trọng từng nhóm trong một population |

### 2.3. Những phép tính không hợp lệ

Không cộng trực tiếp:

- `requests/s + milliseconds`
- `CPU percent + bytes`
- `error ratio + p95 latency`
- `free memory bytes + memory utilization percent`

Không so sánh threshold `500` với một giá trị chưa xác định là seconds hay milliseconds. Không cộng phần trăm CPU của nhiều hosts rồi gọi đó là CPU utilization trung bình; cần xác định muốn average, weighted average hay tổng số cores đang dùng.

### 2.4. Cùng đơn vị vẫn chưa chắc cùng ý nghĩa

Hai metric cùng đơn vị `requests/s` vẫn có thể không so sánh được nếu:

- Một metric tính toàn bộ traffic, metric kia chỉ tính một route.
- Một metric dùng environment `lab`, metric kia dùng `production`.
- Một metric là rate 1 phút, metric kia là rate 5 phút.
- Một metric tính requests nhận vào, metric kia tính requests hoàn tất.
- Một metric đếm retry như request mới, metric kia loại retry.

Vì vậy, kiểm tra thứ nguyên là bước đầu; còn phải kiểm tra **scope, population, window và semantics**.

## 3. Bối cảnh lab và bộ dữ liệu tham chiếu

### 3.1. Tình huống

Nhóm SRE theo dõi service `checkout` và cần trả lời:

- Dịch vụ đang nhận bao nhiêu requests mỗi giây?
- Tỷ lệ HTTP 5xx là bao nhiêu?
- 95% requests có thời gian xử lý không vượt quá bao lâu?
- CPU và memory đang sử dụng bao nhiêu phần trăm?
- Nếu các chỉ số cùng xấu đi, có bằng chứng để điều tra tiếp hay không?

### 3.2. Scope cố định

| Thuộc tính | Giá trị lab |
|---|---|
| Service | `checkout` |
| Environment | `lab` |
| Dashboard range | Absolute range 10:00–10:15, 08/12/2026 |
| Rate window | 5 phút |
| Prometheus scrape interval | 15 giây (giả định của lab) |
| CPU target | Node phục vụ workload checkout |
| Memory target | Cùng node với CPU sample |
| Histogram | Classic histogram `http_request_duration_seconds_bucket` |

Các giá trị là dữ liệu mô phỏng để tính tay. Trong hệ thống thật, phải lấy label names, scrape interval, retention và metric schema từ môi trường đang kiểm tra.

### 3.3. Giá trị tham chiếu tại một thời điểm

| Metric | Giá trị mẫu | Đơn vị |
|---|---:|---|
| Total request rate | 250 | requests/s |
| HTTP 5xx rate | 5 | requests/s |
| p95 request duration | 0.420 | seconds |
| Average CPU idle fraction | 0.35 | ratio, từ 0 đến 1 |
| Memory total | 16 | GiB |
| Memory available | 4 | GiB |

Từ các số trên, ta kỳ vọng:

- Error ratio: `5 / 250 × 100 = 2%`.
- p95 latency: `0.420 × 1000 = 420 ms`.
- CPU utilization: `(1 - 0.35) × 100 = 65%`.
- Memory utilization: `(1 - 4 / 16) × 100 = 75%`.

Các giá trị này là **answer key của dataset giả lập**, không phải ngưỡng SLO mặc định cho mọi dịch vụ.

## 4. Chuẩn hóa đơn vị trước khi xây dashboard

### 4.1. Bảng đơn vị đề xuất

| Đại lượng | Metric nguồn thường gặp | Đơn vị chuẩn của dashboard | Ghi chú |
|---|---|---|---|
| Request rate | Counter `http_requests_total` qua `rate()` | `req/s` | Rate, không phải counter total |
| Error rate | Counter 5xx qua `rate()` | `req/s` | Cùng population/window với total |
| Error ratio | Error rate / total rate | `%` | Không thứ nguyên trước khi nhân 100 |
| Latency p95 | Histogram bucket `_seconds_bucket` | `ms` hoặc `s` | Chỉ đổi một lần |
| CPU utilization | Idle CPU fraction | `%` | Từ ratio 0–1 |
| Memory utilization | Available/total bytes | `%` | Tử số/mẫu số cùng đơn vị bytes |
| Memory available | `node_memory_MemAvailable_bytes` | `GiB` hoặc `bytes` | Ghi rõ hệ số 1024 |

### 4.2. SI và binary units

Đối với bytes:

- `1 kB = 1000 bytes`.
- `1 KiB = 1024 bytes`.
- `1 MB = 1,000,000 bytes`.
- `1 MiB = 1,048,576 bytes`.
- `1 GiB = 1,073,741,824 bytes`.

Nếu query chuyển bytes sang GiB, chia cho `1024^3` (hay `1073741824`). Nếu dùng unit formatter `bytes` của Grafana, có thể để giá trị raw bytes và để formatter tự chọn prefix; không chia query rồi lại gán unit bytes cho số đã đổi thành GiB.

### 4.3. Phần trăm: ratio 0–1 hay percent 0–100?

Ví dụ `0.02` là ratio 2%. Có hai cách:

1. Giữ query trả `0.02`, dùng unit **Percent (0.0–1.0)** để formatter hiển thị 2%.
2. Nhân query với `100`, trả `2`, dùng unit **Percent (0–100)**.

Không nhân 100 rồi lại chọn formatter nhân 100 thêm lần nữa. Khi xem JSON/Inspector, hãy ghi rõ query trả ratio hay percent.

### 4.4. Seconds và milliseconds

`0.420 seconds = 420 milliseconds`. Chọn một cách thống nhất:

- Query trả seconds; panel unit seconds.
- Query nhân `1000` trả milliseconds; panel unit milliseconds.

Không đồng thời nhân `1000` trong query và cấu hình một transformation khác cũng nhân `1000`.

## 5. Quy trình thực hành và kiểm chứng từng bước

Mỗi phép tính trong dashboard phải có bốn phần:

1. **Input:** metric nguồn, labels, datasource và time window.
2. **Formula:** biểu thức, toán tử, aggregation và vector matching.
3. **Expected intermediate:** giá trị trung gian có thể kiểm tra độc lập.
4. **Output:** giá trị cuối, unit và cách hiển thị.

### 5.1. Thứ tự làm việc

~~~mermaid
flowchart TD
    A[Chốt scope và time range] --> B[Kiểm metric nguồn]
    B --> C[Kiểm đơn vị và semantics]
    C --> D[Viết query từng đầu vào]
    D --> E[Kiểm giá trị trung gian trong Explore]
    E --> F[Viết phép tính dẫn xuất]
    F --> G[Kiểm output và unit]
    G --> H[Đưa vào panel và dashboard]
    H --> I[Regression test và ghi bằng chứng]
~~~

### 5.2. Kiểm chứng theo hai đường

- **Đường số học:** dùng giá trị mẫu và tính tay để xác minh công thức.
- **Đường dữ liệu:** chạy query trong Explore/Inspector với cùng time range, labels và datasource để xác minh dữ liệu thực.

Hai đường phải thống nhất. Nếu công thức đúng nhưng query đầu vào sai scope, output vẫn sai. Nếu query trả đúng nhưng panel formatter sai, số hiển thị vẫn sai.

### 5.3. Không trộn các lần lấy mẫu khác nhau

Khi kiểm tra các metric đồng thời:

- Giữ cùng dashboard time range và timezone.
- Ghi rõ mỗi query có rate window riêng.
- Kiểm các series được đánh giá ở cùng timestamps.
- Với histogram và counters, dùng scrape/ingestion coverage tương thích.
- Không ghép số từ hai thời điểm khác nhau rồi gọi là một trạng thái hệ thống.

### 5.4. Mẫu bảng tính trung gian

| Bước | Input | Phép tính | Expected | Unit |
|---|---|---|---:|---|
| A | Total requests counter | `rate(counter[5m])` rồi `sum` | 250 | req/s |
| B | 5xx counter | `rate(counter[5m])` rồi `sum` | 5 | req/s |
| C | A và B | `100 × B / A` | 2 | % |
| D | Histogram buckets | `histogram_quantile(0.95, ...)` | 0.420 | s |
| E | D | `D × 1000` | 420 | ms |
| F | CPU idle | `100 × (1 - idle)` | 65 | % |
| G | Memory total/available | `100 × (1 - available/total)` | 75 | % |

Nếu một bước không khớp expected, dừng tại bước đó để kiểm nguồn, population, window và phép tính trước khi tiếp tục.

## 6. Tính request rate và HTTP 5xx rate

### 6.1. Counter và rate

Metric dạng counter tăng dần theo thời gian, ví dụ:

`http_requests_total`

Không dùng trực tiếp giá trị counter như request rate. `rate()` tính tốc độ tăng trung bình mỗi giây trên một cửa sổ.

### 6.2. Query A — Total request rate

~~~promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="lab"
  }[5m])
)
~~~

Ý nghĩa:

- `rate(...[5m])`: requests mỗi giây trên cửa sổ 5 phút.
- `sum(...)`: cộng các series trong đúng scope checkout/lab.
- Output unit: `requests/s`.

### 6.3. Query B — HTTP 5xx rate

~~~promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="lab",
    status=~"5.."
  }[5m])
)
~~~

Query này giả định metric có label `status` chứa mã HTTP dạng `500`, `502`, ... Nếu schema dùng `status_code`, `code` hoặc tên khác, phải sửa theo metric thật.

### 6.4. Kiểm tra A và B

Expected từ dataset:

| Query | Kết quả | Unit |
|---|---:|---|
| A — Total request rate | 250 | req/s |
| B — 5xx request rate | 5 | req/s |

Kiểm:

- B không được lớn hơn A nếu hai query cùng population và status 5xx là subset của tổng.
- A và B dùng cùng time window, service, environment và scrape coverage.
- Không cộng các series trùng lặp do replica/duplicate scrape.
- Không bỏ label tenant/cluster cần thiết trong hệ thống multi-tenant.

Nếu B lớn hơn A, dừng lại: có thể query total đã lọc mất series, query 5xx đang nhân đôi, hoặc hai metric khác semantics.

## 7. Tính error ratio từ hai rate cùng đơn vị

Đây là phép ghép metric quan trọng đầu tiên: cả numerator và denominator đều là requests/second, nên tỷ số không còn thứ nguyên.

### 7.1. Công thức

`Error ratio (%) = 100 × (HTTP 5xx rate / Total request rate)`

Với dữ liệu mẫu:

`100 × (5 req/s ÷ 250 req/s) = 2%`

`req/s` triệt tiêu ở tử và mẫu; kết quả là tỷ lệ không thứ nguyên, biểu diễn bằng phần trăm.

### 7.2. Query C — Error ratio

~~~promql
100 *
sum(
  rate(http_requests_total{
    service="checkout",
    environment="lab",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout",
    environment="lab"
  }[5m])
)
~~~

Output numeric là `2`, unit cần chọn **Percent (0–100)**.

### 7.3. Kiểm chứng từng bước

| Bước | Giá trị | Unit |
|---|---:|---|
| A — total rate | 250 | req/s |
| B — 5xx rate | 5 | req/s |
| B / A | 0.02 | ratio |
| 100 × B / A | 2 | % |

Không chỉ nhìn panel C. Chạy A và B độc lập trong Explore, ghi giá trị/time window/labels, sau đó mới đối chiếu C.

### 7.4. Điều kiện bắt buộc

- Numerator là tập con của denominator.
- Cùng service, environment, tenant, cluster và route scope (nếu có).
- Cùng counter semantics và rate window.
- Cùng scrape/ingestion coverage.
- Không tính cả request lỗi ngoài population nhưng bỏ request thành công khỏi denominator.

### 7.5. Khi total rate bằng zero hoặc không có series

Nếu denominator bằng 0, phép chia không xác định; nếu denominator không có series, query có thể trả empty result. Không dùng `clamp_min(denominator, 1)` để ép ra 0%, vì điều đó tạo một kết quả giả khi không có traffic.

Panel cần thể hiện **No data/Unavailable** hoặc một trạng thái không xác định phù hợp. Nếu muốn hiển thị 0%, phải có bằng chứng denominator dương và numerator bằng 0 trong cùng scope.

### 7.6. Error rate khác error ratio

| Metric | Giá trị mẫu | Unit |
|---|---:|---|
| 5xx rate | 5 | req/s |
| 5xx ratio | 2 | % |

Không đặt tên panel `Error rate (%)` nếu query đang trả `req/s`. Dùng tên rõ `HTTP 5xx rate (req/s)` hoặc `HTTP 5xx ratio (%)`.

## 8. Tính p95 latency và đổi seconds sang milliseconds

Histogram latency có các bucket tích lũy. Hàm `histogram_quantile()` ước lượng quantile từ bucket rates; nó không đơn giản là lấy trung bình hoặc chọn bucket thứ 95.

### 8.1. Query p95 từ classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      environment="lab"
    }[5m])
  )
)
~~~

Với metric classic histogram, label `le` phải được giữ trong aggregation để hàm tính quantile. Nếu cần p95 theo route, dùng `sum by (route, le)` và kiểm route labels có cùng population.

### 8.2. Ví dụ kiểm tra nội suy bucket

Giả sử bucket rates trong cùng cửa sổ có dạng:

| Bucket `le` (s) | Cumulative rate (req/s) |
|---:|---:|
| 0.20 | 210 |
| 0.52 | 250 |
| +Inf | 250 |

Total observation rate là 250 req/s. Vị trí p95:

`0.95 × 250 = 237.5 observations/s`

Nằm giữa bucket 0.20 s (210) và 0.52 s (250). Nội suy tuyến tính:

`0.20 + ((237.5 - 210) / (250 - 210)) × (0.52 - 0.20)`

`= 0.20 + (27.5 / 40) × 0.32 = 0.42 s`

Đây là ví dụ tính xấp xỉ của classic histogram, không phải phân vị chính xác từ từng request thô.

### 8.3. Đổi seconds sang milliseconds

`0.42 s × 1000 ms/s = 420 ms`

Có hai cách thực hiện:

**Cách A — giữ seconds**

- Query trả `0.42`.
- Panel unit: seconds.
- Title: `Checkout p95 latency (s)`.

**Cách B — đổi số sang milliseconds**

~~~promql
1000 *
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      environment="lab"
    }[5m])
  )
)
~~~

- Query trả `420`.
- Panel unit: milliseconds (`ms`).
- Title: `Checkout p95 latency (ms)`.

Chọn một cách, không áp dụng cả hai.

### 8.4. Kiểm tra sai lệch thường gặp

- Query đã nhân 1000 nhưng panel vẫn gán unit seconds.
- Query trả seconds nhưng panel gán unit milliseconds mà không chuyển số.
- Dùng `avg()` trên bucket values thay cho `histogram_quantile()`.
- Aggregation bỏ label `le`.
- Gộp routes/instances khác scope ngoài ý muốn.
- Dùng p95 của từng instance rồi average các p95 để gọi là p95 toàn fleet.
- Không có đủ bucket samples hoặc histogram chưa được scrape trong time range.

**Lưu ý:** p95 toàn fleet thường được tính từ bucket rates đã aggregate rồi mới gọi `histogram_quantile()`. Các histogram cần dùng bucket boundaries tương thích khi aggregate. Trung bình các quantile của từng node không tương đương quantile của toàn bộ requests.

## 9. Tính CPU utilization theo phần trăm

CPU metric thường là counter thời gian CPU tích lũy theo từng core/mode. `rate()` chuyển nó thành tỷ lệ thời gian CPU mỗi giây; từ đó có thể tính tỷ lệ idle và utilization.

### 9.1. Query CPU idle fraction

~~~promql
avg by (instance) (
  rate(node_cpu_seconds_total{
    job="node",
    mode="idle"
  }[5m])
)
~~~

Với Node Exporter, mỗi CPU/core có series theo mode. `avg by (instance)` lấy trung bình idle fraction trên các cores của instance.

### 9.2. Query CPU utilization percent

~~~promql
100 * (
  1 -
  avg by (instance) (
    rate(node_cpu_seconds_total{
      job="node",
      mode="idle"
    }[5m])
  )
)
~~~

Output là phần trăm CPU đang bận theo định nghĩa này, trong khoảng xấp xỉ 0–100.

### 9.3. Tính tay

CPU idle fraction = 0.35:

`CPU utilization = (1 - 0.35) × 100 = 65%`

| Bước | Giá trị | Unit |
|---|---:|---|
| Average idle fraction | 0.35 | ratio |
| Busy fraction | 1 - 0.35 = 0.65 | ratio |
| CPU utilization | 0.65 × 100 = 65 | % |

### 9.4. Không nhầm CPU cores với CPU percent

Ví dụ `rate(process_cpu_seconds_total[5m])` có thể biểu diễn số CPU cores đang tiêu thụ (CPU-seconds/second), không phải phần trăm. Nếu process dùng 1.5 cores trên host có 4 cores, utilization tương ứng 37.5% theo cách quy đổi này; phải biết CPU capacity và scope.

Không gán unit percent cho một metric cores mà chưa chuyển đổi. Nếu dashboard đo container CPU quota, phải dùng đúng quota/limit của container làm mẫu số thay vì số cores toàn node.

### 9.5. Kiểm population

- `mode="idle"` phải tồn tại và labels `job`/`instance` đúng.
- Có đủ series cho cores trong instance.
- Không gộp các hosts rồi dùng `avg` nếu ý nghĩa cần weighted utilization theo tổng CPU capacity.
- Cùng time window và scrape coverage.
- Panel ghi rõ đang xem per-instance hay aggregate.

## 10. Tính memory utilization và dung lượng

Memory có thể hiển thị dạng bytes/GiB hoặc utilization percent. Hai panel này liên quan nhưng không thay thế nhau.

### 10.1. Query memory utilization

~~~promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{
    job="node",
    instance="checkout-node-01"
  }
  /
  node_memory_MemTotal_bytes{
    job="node",
    instance="checkout-node-01"
  }
)
~~~

Tử số và mẫu số đều là bytes; tỷ số không thứ nguyên, nhân 100 cho percent.

### 10.2. Tính tay

Memory total = 16 GiB; available = 4 GiB:

`Memory utilization = (1 - 4 / 16) × 100 = 75%`

| Bước | Giá trị | Unit |
|---|---:|---|
| Available / total | 4 / 16 = 0.25 | ratio |
| Used fraction | 1 - 0.25 = 0.75 | ratio |
| Utilization | 0.75 × 100 = 75 | % |

### 10.3. Available khác free

Trên Linux, `MemAvailable` là ước lượng memory có thể cấp cho workload mà không cần swap đáng kể; nó khác `MemFree`. Dùng `MemFree` thay `MemAvailable` có thể làm dashboard báo memory pressure quá mức. Vì vậy, `1 - MemAvailable / MemTotal` là một ước lượng utilization theo định nghĩa này, không phải phép đo trực tiếp mọi loại memory allocation.

### 10.4. GiB display

Nếu query giữ raw bytes, chọn Grafana unit bytes để formatter tự hiển thị KiB/MiB/GiB. Nếu query chia cho `1073741824`, title/unit phải là GiB và không được formatter coi số đó là bytes lần nữa.

### 10.5. Kiểm điều kiện

- Memory total phải lớn hơn 0.
- Available và total cùng instance/tenant/time.
- Metric schema phải đúng exporter/OS.
- Không lấy available từ một node và total từ node khác.
- Nếu có container memory limit, không dùng host memory làm mẫu số khi câu hỏi là container utilization.

## 11. Bảng tổng hợp đầu vào và kết quả

Sau khi hoàn thành các query, dashboard lab có bảng tham chiếu:

| Chỉ số | Công thức | Expected | Unit |
|---|---|---:|---|
| Total request rate | `sum(rate(http_requests_total[5m]))` | 250 | req/s |
| HTTP 5xx rate | `sum(rate(http_requests_total{status=~"5.."}[5m]))` | 5 | req/s |
| HTTP 5xx ratio | `100 × 5xx rate / total rate` | 2 | % |
| p95 latency | `histogram_quantile(0.95, ...)` | 0.420 | s |
| p95 latency (converted) | `p95_seconds × 1000` | 420 | ms |
| CPU utilization | `100 × (1 - idle_fraction)` | 65 | % |
| Memory utilization | `100 × (1 - available / total)` | 75 | % |

Các công thức ngắn trong bảng tóm tắt logic, không thay thế selectors, labels và aggregation đầy đủ trong các query ở trên.

### 11.1. Kiểm tra tính nhất quán

- Error rate 5 req/s là một phần của 250 req/s; ratio phải nằm trong 0–100% nếu population hợp lệ.
- p95 seconds và p95 milliseconds phải biểu diễn cùng quantile và time window.
- CPU idle fraction 0.35 phải tương ứng CPU utilization 65%.
- Memory available 4/16 GiB phải tương ứng utilization 75%.
- Không lấy các giá trị tại những timestamps khác nhau để tạo một dòng “trạng thái hiện tại”.

### 11.2. Phân biệt metric đo trực tiếp và metric dẫn xuất

| Loại | Ví dụ | Cần lưu ý |
|---|---|---|
| Raw counter/gauge | `http_requests_total`, `MemAvailable` | Có semantics và đơn vị gốc |
| Rate | `rate(http_requests_total[5m])` | Phụ thuộc cửa sổ |
| Ratio | Error rate / total rate | Cần cùng population |
| Quantile | `histogram_quantile(0.95, ...)` | Ước lượng từ buckets |
| Converted value | p95 × 1000 | Cùng đại lượng, đơn vị mới |
| Aggregated value | `sum by (...)` hoặc `avg by (...)` | Phải chọn đúng ý nghĩa tổng hợp |

## 12. Ghép các query trong Grafana Expressions

Có hai cách phổ biến để tạo metric dẫn xuất:

- Viết toàn bộ phép tính trong một PromQL expression.
- Tách các query thành targets A/B rồi dùng **Grafana Math expression** để kết hợp response.

Với phép tính quan trọng, hãy ưu tiên biểu thức dễ kiểm tra và có thể chạy độc lập trong Explore. Expressions hữu ích khi muốn tái sử dụng targets, nhưng cần kiểm label matching và timestamps.

### 12.1. Tạo hai query targets

Trong panel Time series hoặc Stat:

**Query A — total request rate**

~~~promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="lab"
  }[5m])
)
~~~

**Query B — HTTP 5xx rate**

~~~promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="lab",
    status=~"5.."
  }[5m])
)
~~~

Đặt Ref ID tương ứng là `A` và `B`.

### 12.2. Tạo Math expression C

Trong Grafana Expression, tạo query `C` với biểu thức:

~~~text
$B / $A * 100
~~~

Expected: `5 / 250 × 100 = 2`. Đặt unit **Percent (0–100)** và title `HTTP 5xx ratio`.

### 12.3. Khi vector labels không khớp

Nếu A được group by `service` nhưng B group by `service, route`, vector matching có thể không khớp như mong đợi hoặc cho ra một tập kết quả khác. Kiểm:

- A/B có cùng label keys cần dùng không?
- Có duplicate series hoặc cardinality khác nhau không?
- Có cần aggregate cả hai về cùng dimensions trước khi chia không?
- Timestamps/step của hai targets có đồng nhất không?

Đối với một dashboard checkout tổng, có thể `sum` cả hai thành một series tổng như ví dụ. Nếu muốn theo service, phải giữ cùng label `service` ở A và B. Không xóa labels tùy tiện để biểu thức chạy.

### 12.4. Math expression đổi seconds sang milliseconds

Nếu query D trả p95 seconds:

~~~text
$D * 1000
~~~

Đặt unit cho expression mới là milliseconds. Không thay đổi query D nếu vẫn cần tái sử dụng giá trị seconds ở panel khác.

### 12.5. Kiểm chứng expressions

| Ref ID | Nội dung | Expected | Unit |
|---|---|---:|---|
| A | Total request rate | 250 | req/s |
| B | 5xx rate | 5 | req/s |
| C | `$B / $A * 100` | 2 | % |
| D | p95 histogram | 0.420 | s |
| E | `$D * 1000` | 420 | ms |

Ẩn query A/B khỏi visualization nếu muốn chỉ hiện C/E, nhưng vẫn phải kiểm được chúng trong editor/Inspector. Không xóa targets đầu vào rồi mất khả năng giải thích phép tính.

## 13. Transformations: khi nào dùng và khi nào không

Transformations xử lý **data frames sau khi query trả dữ liệu**. Chúng hữu ích để ghép bảng, đổi tên/sắp xếp fields hoặc tính toán giữa các cột. Chúng không thay thế việc xác định đơn vị trong query và không sửa semantics của metric nguồn.

### 13.1. Phân biệt ba lớp

| Lớp | Ví dụ | Trách nhiệm |
|---|---|---|
| PromQL | `100 * error_rate / total_rate` | Tính trên dữ liệu backend |
| Grafana Expression | `$B / $A * 100` | Kết hợp query results/series |
| Transformation | Join, Organize fields, Add field from calculation | Biến đổi data frames để hiển thị |

Không nên đưa một phép tính cốt lõi vào chuỗi transformations dài nếu có thể diễn đạt rõ bằng PromQL/recording rule. Nhưng transformations rất phù hợp khi ghép bảng summary từ các nguồn đã được kiểm chứng.

### 13.2. Ví dụ bảng tổng hợp

Giả sử có các query đã kiểm:

| Query | Fields |
|---|---|
| A | `service`, `request_rate_req_s` |
| B | `service`, `error_ratio_percent` |
| C | `service`, `p95_latency_ms` |
| D | `service`, `cpu_utilization_percent` |

Có thể dùng Join by field theo `service`, rồi Organize fields để tạo bảng:

| Service | Request rate (req/s) | 5xx ratio (%) | p95 (ms) | CPU (%) |
|---|---:|---:|---:|---:|
| checkout | 250 | 2 | 420 | 65 |

Mỗi cột vẫn giữ unit riêng. Việc đặt chúng cạnh nhau trong một bảng không có nghĩa có thể cộng các cột.

### 13.3. Join by field

Trước khi join:

- Mỗi frame có đúng một row/series theo service mong đợi.
- Field `service` tồn tại ở mọi frame và cùng kiểu.
- Không có duplicate keys làm nhân số rows.
- Các query cùng time window hoặc đã được quy định rõ cách lấy sample.

Nếu join theo timestamp, phải cân nhắc query step và độ lệch thời gian. Hai series có timestamp gần nhau nhưng không bằng nhau có thể không match.

### 13.4. Add field from calculation

Transformation này có thể tạo field mới từ các fields trong cùng frame. Dùng nó khi các cột đầu vào có semantics tương thích:

- `error_rate_req_s / total_rate_req_s` tạo ratio.
- `p95_seconds * 1000` tạo milliseconds.

Không tạo field `health_total` bằng cách cộng request rate, latency và CPU percent. Nếu phép tính cần dữ liệu từ nhiều frames, kiểm join/alignment trước.

### 13.5. Inspect trước và sau transformations

Trong Panel Inspector, kiểm:

1. Data response ban đầu.
2. Số fields/rows trước transformation.
3. Số fields/rows sau mỗi transformation.
4. Tên, kiểu và đơn vị của field mới.
5. Null/NaN/Inf và duplicate rows.

Nếu một transformation làm mất rows, xác định đúng bước đó trước khi sửa query datasource.

## 14. Thiết kế dashboard để giữ rõ đơn vị

Dashboard tốt giúp người trực **đọc đúng từng đại lượng** trong vài giây.

### 14.1. Bố cục gợi ý

~~~text
Checkout — Service health (lab)
  Row 1: Traffic
    [Request rate: req/s] [5xx rate: req/s] [5xx ratio: %]
  Row 2: Latency
    [p50: ms] [p95: ms] [p99: ms]
  Row 3: Resources
    [CPU utilization: %] [Memory utilization: %]
    [Memory available: GiB]
  Row 4: Correlation
    [Logs] [Traces] [Deploy annotations]
  Row 5: Calculation audit
    [Table: inputs, formula, output, unit]
~~~

Đây là bố cục logic, không phải yêu cầu phải có đúng số panel trên mọi dashboard.

### 14.2. Mỗi panel cần title và unit rõ ràng

| Title | Unit | Query output |
|---|---|---|
| Request rate | requests/sec | req/s |
| HTTP 5xx rate | requests/sec | req/s |
| HTTP 5xx ratio | percent (0–100) | 2 |
| p95 latency | milliseconds | 420 |
| CPU utilization | percent (0–100) | 65 |
| Memory utilization | percent (0–100) | 75 |
| Memory available | bytes formatter/GiB | 4 GiB |

Đặt unit ở **Standard options → Unit** hoặc vị trí tương ứng theo Grafana version. Ghi đơn vị trong title/description nếu panel có nhiều series hoặc unit không hiển thị rõ.

### 14.3. Không dùng chung một trục cho đại lượng khác đơn vị

Không vẽ request rate `250 req/s` và p95 latency `420 ms` trên cùng một trục Y như thể cùng đơn vị. Các lựa chọn:

- Dùng panels riêng, cùng trục thời gian X.
- Dùng hai axes trái/phải nếu có lý do trình bày và gắn nhãn unit rất rõ.
- Dùng bảng để so sánh giá trị cùng timestamp.

Khuyến nghị cho dashboard vận hành: **panels riêng theo đơn vị**, để tránh người xem hiểu sai scale hoặc threshold.

### 14.4. Thresholds phải cùng đơn vị

Ví dụ:

- p95 threshold warning: `500 ms`, critical: `1000 ms`.
- CPU threshold warning: `70%`, critical: `90%`.
- 5xx ratio warning: `1%`, critical: `5%`.

Đây là threshold minh họa, không phải SLO mặc định. Nếu query p95 đang trả seconds thì threshold phải là `0.5 s` và `1 s`, không phải 500 và 1000.

### 14.5. Description giải thích semantics

Panel description nên nêu:

- Metric nguồn và aggregation.
- Rate window/quantile.
- Population/service/environment.
- Unit và quy đổi đã thực hiện.
- Cách diễn giải và giới hạn (ví dụ p95 là estimate từ histogram).

Không đưa công thức dài vào title; đặt công thức/nguồn trong description hoặc calculation audit table.

## 15. Chuẩn hóa dữ liệu giữa nhiều service hoặc instance

Khi dashboard chuyển từ một service sang nhiều service, phép tính có thể đổi ý nghĩa nếu aggregation không nhất quán.

### 15.1. Average không luôn là weighted average

Giả sử:

| Service | Request rate | Error ratio |
|---|---:|---:|
| checkout | 250 req/s | 2% |
| payment | 10 req/s | 10% |

Trung bình số học của hai error ratios là 6%. Nhưng error ratio tổng của cả hai service là:

`((250 × 2%) + (10 × 10%)) / (250 + 10) × 100`

`= (5 + 1) / 260 × 100 = 2.3077%`

Nếu muốn error ratio của toàn population, phải cộng numerator và denominator rồi chia; không average phần trăm theo service nếu traffic khác nhau.

### 15.2. Weighted ratio trong PromQL

~~~promql
100 *
sum(
  rate(http_requests_total{
    environment="lab",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    environment="lab"
  }[5m])
)
~~~

Query trên tính ratio toàn bộ population trong environment lab. Nếu muốn giữ theo service, group numerator và denominator cùng `service` trước khi chia.

### 15.3. Average CPU và weighted CPU

Average CPU utilization giữa hai nodes 2-core và 64-core không nhất thiết phản ánh mức sử dụng tổng của cluster. Nếu câu hỏi là tỷ lệ CPU capacity đang dùng trên toàn cluster, cần:

`sum(cores_used) / sum(cores_available) × 100`

Không average các percentages khi capacity khác nhau mà không nói rõ ý nghĩa.

### 15.4. Quantile không cộng được

Không cộng p95 của hai services để có p95 toàn fleet; cũng không average p95 theo service để có p95 toàn fleet. Nếu dùng classic histograms có cùng bucket boundaries, aggregate bucket rates theo dimensions mong muốn rồi tính quantile trên bucket tổng hợp.

### 15.5. Kiểm label grouping

Khi giữ `service`, `instance`, `route`, `cluster`:

- Query numerator và denominator phải group tương thích.
- Vector matching phải rõ.
- Không vô tình nhân số series khi join.
- Nếu aggregate cluster, xác định có loại duplicate replicas hay không.
- Ghi rõ panel đang hiển thị per-service hay fleet-wide.

## 16. Chuẩn hóa về thang 0–100 khi cần một chỉ số tổng hợp

Đôi khi nhóm muốn có một Stat panel tổng hợp để nhanh chóng sắp xếp mức độ cần điều tra. Khi đó không cộng raw metrics có đơn vị khác nhau. Có thể **chuẩn hóa từng metric theo ngưỡng đã được thống nhất** thành một thang chung, rồi mới kết hợp.

Đây là risk index minh họa, không phải SLO, error budget hoặc một quy chuẩn Grafana. Phải hiển thị các metric thành phần cạnh chỉ số tổng hợp.

### 16.1. Định nghĩa thang risk

Chọn ngưỡng giả lập:

| Metric | Bắt đầu tăng risk | Risk tối đa | Giá trị hiện tại |
|---|---:|---:|---:|
| 5xx ratio | 0% | 5% | 2% |
| p95 latency | 200 ms | 1000 ms | 420 ms |
| CPU utilization | 70% | 95% | 65% |

Quy tắc chuẩn hóa:

`risk(x) = clamp(100 × (x - low) / (high - low), 0, 100)`

Với error ratio, low = 0 và high = 5%. Với latency, low = 200 ms và high = 1000 ms. Với CPU, low = 70% và high = 95%.

### 16.2. Tính từng risk component

**Error risk**

`100 × 2 / 5 = 40`

**Latency risk**

`100 × (420 - 200) / (1000 - 200) = 27.5`

**CPU risk**

Vì CPU hiện tại 65%, thấp hơn ngưỡng bắt đầu 70%:

`clamp(100 × (65 - 70) / (95 - 70), 0, 100) = 0`

### 16.3. Kết hợp có trọng số

Giả sử owner chọn weights:

| Component | Weight |
|---|---:|
| Error risk | 0.50 |
| Latency risk | 0.30 |
| CPU risk | 0.20 |
| **Tổng** | **1.00** |

Risk index:

`0.50 × 40 + 0.30 × 27.5 + 0.20 × 0 = 28.25`

Output là một điểm không thứ nguyên trên thang 0–100 theo **mô hình nội bộ đã định nghĩa**.

### 16.4. Điều kiện để index có ý nghĩa

- Mọi component đã được chuẩn hóa theo cùng hướng: giá trị lớn hơn nghĩa là rủi ro lớn hơn.
- Ngưỡng low/high và weights có owner, rationale và version.
- Missing/No data không được biến thành risk 0.
- Không thay component data bằng default 0 nếu query lỗi.
- Hiển thị error ratio, p95 và CPU riêng để người xem hiểu nguyên nhân của score.
- Kiểm score có thể bị một metric thấp che metric rất cao; cân nhắc max/critical override nếu chính sách yêu cầu.

### 16.5. Không dùng index làm kết luận tự động

Một error ratio 6% có thể cần xử lý ngay dù latency/CPU thấp và weighted index chưa cao. Nếu một SLO/alert có ngưỡng độc lập, không được để score tổng hợp ghi đè trạng thái cảnh báo đó.

### 16.6. Triển khai

Có thể tính từng component trong PromQL recording rules, Grafana Expressions hoặc pipeline dữ liệu phù hợp. Hãy lưu công thức và thresholds ở nguồn quản lý chính thức, kiểm từng component độc lập trước khi ghép score. Nếu Grafana Expression cần matching series, đảm bảo labels và timestamps tương thích.

## 17. Kiểm soát time window, labels và vector matching

Phép tính đúng về đại số vẫn có thể sai nếu các đầu vào đại diện cho những tập dữ liệu khác nhau.

### 17.1. Cùng time window

Trong lab:

- Request rate: `rate(...[5m])`.
- Error rate: `rate(...[5m])`.
- Histogram bucket rates: `rate(...[5m])`.
- CPU idle: `rate(...[5m])`.
- Memory gauges: đánh giá tại cùng dashboard timestamp/range.

Nếu A dùng 1 phút còn B dùng 15 phút, error ratio sẽ ghép hai cửa sổ khác nhau. Kết quả vẫn có thể là một số phần trăm hợp lệ về cú pháp, nhưng không trả lời đúng câu hỏi cùng thời điểm.

### 17.2. Giữ labels có ý nghĩa

Ví dụ query per-service:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab"
  }[5m])
)
~~~

Query 5xx tương ứng cũng phải giữ `service` nếu định chia từng service. Nếu một bên group by `service`, bên kia group by `cluster`, phép chia không còn tương ứng từng service.

### 17.3. Vector matching

PromQL binary operations ghép các series dựa trên labels theo quy tắc vector matching. Khi một bên có nhiều series hơn:

- Có thể cần aggregation trước khi chia.
- Có thể cần `on(...)`/`ignoring(...)` khi matching có chủ đích.
- Many-to-many matching không hợp lệ trong nhiều trường hợp.
- `group_left`/`group_right` chỉ nên dùng khi semantics của cardinality đã rõ.

Không thêm `ignoring()` chỉ để làm lỗi biến mất. Trước tiên giải thích mỗi series đại diện cho population nào.

### 17.4. Các timestamps và step

Grafana Expressions thường cần các series có timestamps tương thích. Nếu một query instant và query kia range, hoặc hai query có step khác nhau, expression có thể trả kết quả không mong đợi.

Kiểm Query Inspector:

- Query type: instant/range.
- Start/end.
- Step/interval.
- Ref ID.
- Datasource UID.
- Labels và số lượng series.

### 17.5. Missing data trong phép tính

Không thay missing series bằng zero nếu chưa có semantics rõ. Ví dụ không thấy 5xx series có thể có nghĩa:

- Thực sự chưa có request 5xx trong khoảng đó.
- Instrumentation không tạo series khi không có error.
- Scrape/ingestion thiếu dữ liệu.
- Label filter loại hết series.

Nếu cần biểu diễn zero khi không có event, phải dựa trên metric tổng/telemetry health và quy tắc rõ ràng. Không thể suy ra zero từ một empty vector một cách an toàn.

## 18. Kiểm thử dashboard và từng bước tính toán

### 18.1. Test matrix

| ID | Thành phần | Kiểm tra | Expected |
|---|---|---|---|
| M01 | Scope | service/environment/tenant | checkout/lab đúng |
| M02 | Time | absolute range/timezone | Cùng khoảng đã chọn |
| M03 | Request rate | Query A | 250 req/s |
| M04 | 5xx rate | Query B | 5 req/s |
| M05 | Error ratio | B/A × 100 | 2% |
| M06 | Histogram | p95 seconds | 0.420 s |
| M07 | Conversion | seconds × 1000 | 420 ms |
| M08 | CPU | 1 - idle fraction | 65% |
| M09 | Memory | 1 - available/total | 75% |
| M10 | Grafana unit | Standard options | Unit không double-convert |
| M11 | Expressions | A/B, D×1000 | C=2, E=420 |
| M12 | Transformation | Join by service | Một row đúng scope |
| M13 | No data | Denominator/target thiếu | Không biến thành zero |
| M14 | Multi-service | Weighted ratio | Ratio tổng tính từ sums |
| M15 | Dashboard | Titles/thresholds/description | Mỗi panel có unit/semantics rõ |

### 18.2. Kiểm tra độc lập từng query

Với mỗi query:

1. Chạy trong Explore, không dựa vào panel.
2. Xác nhận datasource UID và environment.
3. Chọn absolute time range.
4. Xem raw result và labels.
5. Ghi output numeric và unit.
6. Tính tay với dataset mẫu.
7. Đưa vào panel và so kết quả.

### 18.3. Kiểm tra phép tính dẫn xuất

Với error ratio:

- Xác nhận A = 250 req/s.
- Xác nhận B = 5 req/s.
- Tính 5/250 = 0.02.
- Nhân 100 = 2%.
- Kiểm panel unit Percent (0–100).

Với p95:

- Xác nhận query histogram trả seconds.
- Tính 0.420 × 1000 = 420.
- Kiểm panel unit ms.
- Kiểm threshold đang dùng ms, không dùng s.

Với CPU/memory:

- Xác nhận đầu vào là ratio hoặc cùng đơn vị bytes.
- Kiểm numerator/denominator cùng labels và timestamp.
- Tính tay trước khi hiển thị percent.

### 18.4. Negative tests

Thực hiện trong lab hoặc dashboard test:

- Chọn time range không có samples.
- Chọn service không tồn tại.
- Chọn variable All.
- Dùng một query có denominator bằng 0.
- Dùng một target không có quyền.
- Tạo frame không match join key.

Expected là hệ thống biểu diễn No data/error/Unavailable phù hợp, không tạo ra một giá trị có vẻ hợp lệ nhưng sai.

### 18.5. Bằng chứng cần lưu

~~~text
Dashboard UID:
Panel ID:
Grafana version:
Datasource UID:
Service/environment/tenant:
Absolute time range/timezone:
Query A / raw value / unit:
Query B / raw value / unit:
Formula:
Intermediate result:
Final result:
Panel unit and title:
Expected / actual:
Inspector evidence:
Reviewer / date:
~~~

Không đưa secrets, raw customer data hoặc credentials vào bằng chứng kiểm thử.

## 19. Troubleshooting: lỗi khi ghép metrics khác đơn vị

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| p95 lớn gấp 1000 lần | Seconds bị gán unit ms hoặc nhân 1000 hai lần | Xem raw query output và panel unit |
| p95 nhỏ hơn 1000 lần | Query trả seconds nhưng panel coi là milliseconds | Xác nhận numeric conversion và unit |
| Error ratio lớn hơn 100% | Numerator/denominator khác scope, double count hoặc status matcher sai | Chạy A/B độc lập, so labels và populations |
| Error ratio là NaN/Inf | Total rate bằng 0 hoặc phép chia không xác định | Kiểm denominator và No data handling |
| Error ratio rỗng | A/B labels hoặc timestamps không match | Query Inspector và vector matching |
| CPU hiển thị 0.65% thay vì 65% | Ratio 0–1 bị dùng với unit Percent (0–100) | Nhân 100 hoặc chọn Percent (0–1) |
| CPU hiển thị 6500% | Đã nhân 100 nhưng formatter lại scale ratio | Kiểm unit mode 0–1/0–100 |
| Memory utilization âm hoặc >100% | Tử/mẫu không cùng instance/time hoặc metric semantics khác | Kiểm matching labels và memory metrics |
| Memory panel khác expected GiB | Nhầm GB/GiB hoặc formatter double-convert | Kiểm hệ số 1000/1024 và raw bytes |
| Bảng tổng hợp có nhiều dòng trùng | Join keys duplicate hoặc query chưa aggregate | Kiểm số rows trước/sau join |
| Một service ratio khác tổng fleet | Average percentages không weighted theo traffic | Cộng error rate và total rate rồi chia |
| p95 fleet thấp bất thường | Average các p95 per-node hoặc aggregation sai buckets | Aggregate histogram buckets rồi tính quantile |
| Threshold không đổi màu đúng | Threshold dùng unit khác query | So threshold và numeric unit |
| Panel chung trục làm đường biến mất | Scale/units khác nhau nhiều bậc | Tách panels hoặc dùng axes có nhãn rõ |
| Expression không trả kết quả | Ref ID sai, labels/steps không khớp | Kiểm A/B frames, timestamps, matching |
| CPU container vượt 100% | Đang hiển thị cores used hoặc dùng host denominator | Kiểm quota/limit và unit |
| CPU cluster average gây hiểu nhầm | Average percentages giữa hosts capacity khác nhau | Dùng weighted cores_used/cores_available |
| Panel trông có số nhưng dữ liệu thiếu | Partial data bị aggregation che | Kiểm target coverage và telemetry health |

### 19.1. Trình tự khoanh vùng khi giá trị sai

~~~mermaid
flowchart TD
    A[Giá trị dashboard sai] --> B{Raw query có đúng?}
    B -->|Không| C[Kiểm metric, labels, window, aggregation]
    B -->|Có| D{Phép tính dẫn xuất đúng?}
    D -->|Không| E[Kiểm thứ nguyên, ratio, matching, conversion]
    D -->|Có| F{Panel formatter đúng?}
    F -->|Không| G[Kiểm unit, thresholds, field overrides]
    F -->|Có| H{Population và timestamp tương thích?}
    H -->|Không| I[Đồng bộ scope, labels, time range]
    H -->|Có| J[Chấp nhận kết quả hoặc điều tra dữ liệu]
    C --> K[Chạy lại từ input đầu tiên]
    E --> K
    G --> K
    I --> K
~~~

### 19.2. Phân biệt lỗi tính toán và lỗi hiển thị

Nếu Explore trả `0.42` và panel hiện `0.42 ms`, raw value có thể đúng nhưng unit display sai. Nếu Explore trả `420` còn panel hiện `420000 ms`, có thể conversion bị lặp trong transformation. Luôn so **numeric raw result** trước khi sửa formatter.

## 20. Lab tổng hợp: xây dashboard checkout với unit audit

### 20.1. Mục tiêu

Xây một dashboard lab có ít nhất bốn nhóm metrics, mỗi nhóm có đơn vị rõ ràng; tạo error ratio và p95 conversion; kiểm chứng mọi phép tính bằng expected values.

### 20.2. Điều kiện chuẩn bị

- Grafana lab có quyền tạo dashboard/panels.
- Prometheus datasource đã được cấu hình và test trong đúng environment.
- Metrics giả lập hoặc sample data tương đương các tên metric trong bài.
- Node Exporter metrics cho CPU/memory nếu thực hành phần resource.
- Absolute time range có dữ liệu.
- Người học biết datasource UID, service label và environment label của lab.

Nếu metric nào không tồn tại, ghi rõ BLOCKED/NOT AVAILABLE và dùng dataset giả lập để tính tay; không tự thay metric bằng một đại lượng khác.

### 20.3. Bước 1 — Tạo dashboard và variables

Tạo dashboard `Checkout — Unit audit (lab)` và hai variables:

| Variable | Type | Giá trị lab |
|---|---|---|
| `environment` | Custom hoặc Query | `lab` |
| `service` | Query/Custom | `checkout` |

Chọn absolute time range 10:00–10:15 ngày 08/12/2026 theo timezone của lab. Kiểm current value và datasource UID trước khi thêm panel.

### 20.4. Bước 2 — Tạo panel request rate

Dùng Query A ở mục 6.2.

- Title: `Checkout request rate`.
- Unit: requests/sec.
- Expected: 250 req/s.
- Kiểm selector service/environment và rate window 5m.

### 20.5. Bước 3 — Tạo panel 5xx rate và ratio

Tạo panel 5xx rate từ Query B:

- Title: `HTTP 5xx rate`.
- Unit: requests/sec.
- Expected: 5 req/s.

Tạo panel error ratio từ Query C hoặc Grafana Expression:

- Title: `HTTP 5xx ratio`.
- Unit: Percent (0–100).
- Expected: 2%.
- Kiểm numerator là subset của denominator.

### 20.6. Bước 4 — Tạo panel p95 latency

Dùng histogram query ở mục 8.1. Chọn một trong hai cách:

- Giữ seconds, unit seconds, expected 0.420 s.
- Nhân 1000, unit milliseconds, expected 420 ms.

Ghi trong description cách đổi unit. Đặt threshold cùng unit với query output.

### 20.7. Bước 5 — Tạo CPU và memory panels

CPU:

- Dùng query CPU utilization ở mục 9.2.
- Unit Percent (0–100).
- Expected 65%.

Memory:

- Dùng query memory utilization ở mục 10.1.
- Unit Percent (0–100).
- Expected 75%.

Nếu dùng node khác, cập nhật instance và dataset expected đồng bộ. Không dùng CPU từ một node và memory từ node khác rồi gọi là một tài nguyên thống nhất.

### 20.8. Bước 6 — Tạo bảng calculation audit

Tạo Table panel hoặc bảng ghi chú có các cột:

| Input | Raw value | Unit | Formula | Output |
|---|---:|---|---|---:|
| Total request rate | 250 | req/s | Input | 250 req/s |
| 5xx rate | 5 | req/s | Input | 5 req/s |
| Error ratio | 5 / 250 | ratio | × 100 | 2% |
| p95 latency | 0.420 | s | × 1000 | 420 ms |
| CPU idle | 0.35 | ratio | (1 - x) × 100 | 65% |
| Memory available/total | 4 / 16 | ratio | (1 - x) × 100 | 75% |

Không gộp tất cả các outputs thành một cột numeric duy nhất không có unit.

### 20.9. Bước 7 — Kiểm tra dashboard

~~~text
1. Mở Explore và chạy riêng từng query.
2. Ghi raw value, labels, time range và datasource UID.
3. Tính tay error ratio, p95 conversion, CPU và memory.
4. So panel unit với numeric result.
5. Kiểm threshold và title.
6. Thử đổi service/environment nếu lab có nhiều options.
7. Thử time range không có data để xác nhận No data không bị đổi thành zero.
8. Kiểm Table transformation/join nếu đã dùng.
9. Lưu dashboard và ghi lại kết quả test.
~~~

### 20.10. Đáp án tổng hợp

| Panel | Expected | Unit |
|---|---:|---|
| Request rate | 250 | req/s |
| HTTP 5xx rate | 5 | req/s |
| HTTP 5xx ratio | 2 | % |
| p95 latency | 420 | ms |
| CPU utilization | 65 | % |
| Memory utilization | 75 | % |

### 20.11. Tiêu chí đạt

- Mọi panel dùng đúng datasource, labels và time range.
- Mỗi phép tính có input và intermediate value kiểm tra được.
- Không có double conversion hoặc threshold sai unit.
- Error ratio dùng cùng population cho numerator/denominator.
- p95 được tính từ bucket rates đúng và có caveat về histogram estimate.
- CPU/memory cùng instance và được quy đổi đúng.
- No data/zero/error được phân biệt.
- Người học giải thích được vì sao không thể cộng raw metrics khác đơn vị.

## 21. Bài tập tự kiểm tra

### Bài tập A — Cộng hai metric khác đơn vị

**Tình huống:** request rate là 120 req/s và p95 là 300 ms. Có thể cộng để ra 420 không?

**Đáp án:** không. Hai đại lượng có thứ nguyên khác nhau. Chúng có thể được hiển thị cạnh nhau, nhưng không cộng trực tiếp.

### Bài tập B — Error ratio

**Tình huống:** total rate 400 req/s, 5xx rate 8 req/s.

**Đáp án:** `8 / 400 × 100 = 2%`. Cần xác nhận numerator là subset của denominator.

### Bài tập C — Double conversion

**Tình huống:** query trả 0.25 seconds, panel hiện 0.25 ms.

**Đáp án:** raw value là seconds. Giữ query và chọn unit seconds, hoặc nhân query với 1000 để trả 250 rồi chọn milliseconds.

### Bài tập D — CPU percent

**Tình huống:** CPU idle fraction là 0.20.

**Đáp án:** `(1 - 0.20) × 100 = 80%`.

### Bài tập E — Memory percent

**Tình huống:** total 32 GiB, available 8 GiB.

**Đáp án:** `(1 - 8 / 32) × 100 = 75%`.

### Bài tập F — Không có traffic

**Tình huống:** total request rate bằng zero và error rate cũng zero. Panel error ratio nên hiện 0% hay No data?

**Đáp án:** ratio không xác định khi denominator bằng zero. Không tự diễn giải thành 0%; hiển thị unavailable/No data hoặc trạng thái riêng theo policy.

### Bài tập G — Weighted average

**Tình huống:** service A 100 req/s với 1% lỗi; service B 10 req/s với 10% lỗi. Error ratio toàn fleet là bao nhiêu?

**Đáp án:** `((100 × 1%) + (10 × 10%)) / 110 × 100 = 1.8182%`. Trung bình số học 5.5% là sai cho toàn population này.

### Bài tập H — p95 aggregation

**Tình huống:** p95 node A là 100 ms, node B là 500 ms. Có thể lấy trung bình thành p95 fleet 300 ms?

**Đáp án:** không. Với classic histogram có bucket boundaries tương thích, aggregate bucket rates trước rồi tính quantile.

### Bài tập I — CPU cores

**Tình huống:** process dùng 1.5 CPU cores trên host 4 cores.

**Đáp án:** `1.5 / 4 × 100 = 37.5%` theo host capacity. Metric cores không tự động là percent.

### Bài tập J — Memory bytes

**Tình huống:** query đã chia raw bytes cho 1073741824 để ra GiB, panel vẫn chọn unit bytes.

**Đáp án:** sai formatter. Gán unit GiB cho số đã chuyển, hoặc giữ raw bytes và để Grafana formatter tự scale.

### Bài tập K — Expression không khớp

**Tình huống:** A group by service, B group by cluster; expression `$B / $A` không trả series.

**Đáp án:** labels không đại diện cùng dimensions. Aggregate hoặc group hai bên cùng scope trước khi chia; không bỏ labels tùy tiện.

### Bài tập L — Normalized risk

**Tình huống:** error ratio 2%, ngưỡng tối đa 5%; latency 420 ms, range risk 200–1000 ms.

**Đáp án:** error risk = 40; latency risk = 27.5. Chỉ kết hợp khi weights/ngưỡng đã được owner xác nhận và các component vẫn hiển thị riêng.

### Checklist nghiệm thu

**Nguồn và scope**

- [ ] Xác nhận metric name, datasource UID, labels, tenant và environment.
- [ ] Giữ cùng time range, timezone và rate window cho các phép tính liên quan.
- [ ] Xác nhận population numerator/denominator tương thích.

**Đơn vị và công thức**

- [ ] Ghi thứ nguyên và unit của từng input.
- [ ] Chỉ cộng/trừ các đại lượng cùng thứ nguyên.
- [ ] Ratio được tính từ hai đại lượng cùng semantics.
- [ ] Seconds/milliseconds và bytes/GiB được đổi đúng một lần.
- [ ] CPU cores không bị gán nhầm unit percent.
- [ ] p95 được tính từ histogram buckets phù hợp.
- [ ] Weighted aggregation dùng sums khi population có traffic khác nhau.

**Grafana**

- [ ] Query A/B được kiểm độc lập trong Explore.
- [ ] Expressions có Ref IDs và labels/timestamps tương thích.
- [ ] Transformations không làm mất rows hoặc nhân duplicate rows.
- [ ] Unit, title, thresholds và descriptions thống nhất.
- [ ] Không dùng chung một trục cho metrics khác đơn vị nếu gây hiểu nhầm.
- [ ] No data/zero/error được phân biệt.
- [ ] Có bảng hoặc bằng chứng kiểm từng bước tính toán.

## 22. Tài liệu tham khảo chính thức

### Grafana

- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/): units, field options và thresholds.
- [Grafana — Expressions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/expression-queries/): Math expressions và kết hợp query results.
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): transformations trên data frames.
- [Grafana — Panel Inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): kiểm tra query, data, stats và JSON.
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/): biểu đồ chuỗi thời gian và field options.

### Prometheus và telemetry semantics

- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): counters, gauges, histograms và metric semantics.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, histogram_quantile và hàm tính toán.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): arithmetic, comparison và vector matching.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming, units và labels.
- [OpenTelemetry — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): metric points, temporality, aggregation và units.

**Ghi nhớ:** **Không ghép raw metrics khác đơn vị bằng phép cộng tùy tiện.** Hãy xác định thứ nguyên, unit, population và time window; tính từng input độc lập; chuyển đổi số và formatter đúng một lần; sau đó mới tạo ratio, quantile hoặc normalized score. Request rate và error rate có thể chia để ra error ratio; p95 seconds có thể đổi sang milliseconds; CPU idle và memory available có thể chuyển thành utilization percent khi mẫu số đúng. Dùng Explore, Query Inspector và bảng audit để kiểm chứng từng bước, giữ các panel thành phần hiển thị rõ và không để một chỉ số tổng hợp che khuất dữ liệu thiếu hoặc tình trạng vi phạm SLO.

