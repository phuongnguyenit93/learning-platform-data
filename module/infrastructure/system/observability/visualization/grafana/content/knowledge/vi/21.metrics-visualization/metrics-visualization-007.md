# Đặt đơn vị, tỷ lệ và cách làm tròn phù hợp với dữ liệu trong Grafana

## 1. Mục tiêu: một con số chỉ có ý nghĩa khi biết nó đo cái gì

Trong một ca trực, panel Grafana hiển thị **3,7%** HTTP 5xx, **320 ms** p95 latency, **120 requests/s** và **1 GiB** bộ nhớ. Người trực có thể hiểu nhanh khi các số đi kèm **đơn vị đúng, phép tính đúng, độ chính xác phù hợp**. Nhưng chỉ một lựa chọn sai trong Standard options cũng có thể khiến cùng raw value `0.037` xuất hiện thành **0,037%** thay vì **3,7%**, hoặc làm `0.8` CPU cores bị đọc thành **80% CPU** khi chưa xác định quota.

Đây không chỉ là lỗi thẩm mỹ: đơn vị và cách làm tròn sai có thể làm đội vận hành đánh giá nhầm **mức ảnh hưởng, trạng thái SLO hoặc nhu cầu mở rộng tài nguyên**.

Bài học thuộc chương **Hiển thị metric** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Phạm vi học là thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **giá trị thô**, **đại lượng được đo**, **phép tính query/transformation**, **Unit/Decimals** và **văn bản được hiển thị**.
2. Chọn đúng kiểu **Percent (0.0–1.0)** hay **Percent (0–100)**; biết cách xác định numerator/denominator.
3. Đặt đơn vị **seconds/milliseconds**, **bytes/bits**, **SI/IEC**, **count/rate**, **CPU cores/% quota** và các loại metric thường gặp.
4. Chọn **Decimals** đủ để giữ thông tin quan trọng mà không tạo cảm giác đo chính xác hơn thực tế.
5. Áp **Field overrides** phù hợp khi một Table hoặc panel có nhiều numeric fields khác đơn vị.
6. Dùng đúng đơn vị raw cho **Thresholds, Min/Max, Gauge và các trục**; không nhầm với phép tính điều kiện của Grafana Alerting.
7. Kiểm chứng bằng **Explore, Query inspector, Inspect data, dữ liệu biên và No data/staleness**.
8. Xây một dashboard metrics thực hành với đường điều tra sang Loki logs và Tempo traces mà không làm sai ngữ nghĩa.

> **Quy tắc nền tảng:** Trước khi mở menu Unit, trả lời ba câu: **Số raw hiện tại là bao nhiêu? Nó biểu diễn đại lượng nào? Nó được tính trên population và cửa sổ thời gian nào?** Khi đã biết ba điều này, mới chọn định dạng hiển thị.

## 2. Luồng hình thành một giá trị trên panel

```mermaid
flowchart LR
    A[Telemetry nguồn<br/>counter / gauge / histogram]
    B[Backend query<br/>rate / increase / ratio / p95]
    C[Data frame<br/>Time / field / labels / raw values]
    D[Transformations<br/>calculate / reduce / join]
    E[Field options & overrides<br/>unit / decimals / display name]
    F[Visualization<br/>Table / Stat / Gauge / Time series]
    A --> B --> C --> D --> E --> F
```

Có thể xem mỗi lớp bằng một câu hỏi:

| Lớp | Câu hỏi cần kiểm tra | Ví dụ |
|---|---|---|
| **Instrumentation/source** | Đo đại lượng gì, raw unit nào? | `http_request_duration_seconds` lưu giây |
| **Query/backend** | Có tính tốc độ, tỷ lệ, phân vị không? | `rate(http_requests_total[5m])` trả requests/s |
| **Data frame** | Field kiểu number/time hay string? | `error_ratio=0.037` là number |
| **Transformations** | Có nhân/chia, giảm series, nối bảng không? | `error_percent=error_ratio*100` |
| **Field display** | Formatter đọc số theo unit nào? | Percent (0.0–1.0), 1 decimal |
| **Visualization** | Stat dùng Last hay Max, trục/threshold ra sao? | Stat “Current 5xx ratio” dùng Last |

**Phân biệt quan trọng:** Chọn Unit hoặc Decimals thường **không làm lại phép toán tạo raw value** trong data frame. Đổi `0.037` thành `3.7` bằng query hoặc transformation là **tính lại giá trị**, trong khi hiển thị `0.037` thành **3,7%** bằng formatter Percent (0.0–1.0) là **thể hiện** số theo một quy ước.

Grafana có thể tự đổi **bội số đơn vị khi render** (ví dụ giây sang ms hoặc bytes sang MiB) theo loại unit/độ lớn và phiên bản. Việc này vẫn cần phân biệt với chuyện raw metric đã được instrument hoặc tính ra **đơn vị vật lý nào**.

## 3. Chuẩn bị “hợp đồng đo lường” cho mỗi field

Trước khi thiết kế panel, lập bảng nhỏ cho các metric chính:

| Field/metric | Raw value ví dụ | Đại lượng vật lý | Phạm vi/time window | Đích hiển thị |
|---|---:|---|---|---|
| `http_5xx_ratio` | 0.037 | Tỷ số 5xx / tất cả HTTP requests | `checkout/prod`, rate 5m | **3,7%** |
| `http_request_rate` | 120 | HTTP requests/second | `checkout/prod`, rate 5m | **120 req/s** |
| `http_p95_seconds` | 0.320 | Giây của phân vị 95 | `checkout/prod`, histogram 5m | **320 ms** hoặc **0,320 s** |
| `memory_working_set_bytes` | 1073741824 | Bytes | Pod tại thời điểm đo | **1 GiB** |
| `network_receive_bytes_per_second` | 125000 | Bytes/s | Interface, rate 5m | **125 kB/s** theo SI |
| `cpu_usage_cores` | 0.8 | CPU cores | Pod, rate 5m | **0,8 cores** |
| `queue_depth` | 42 | Số items đang chờ | Queue tại thời điểm đo | **42 items** |
| `scrape_up` | 1 | Trạng thái scrape 0/1 | Target Prometheus | **Scrape OK** nếu mapping đúng |

Các tên field và số trong bảng **chỉ là dữ liệu minh họa**. Không giả định ứng dụng nào cũng có các metrics/labels trên. Trong Explore, cần xác nhận tên metric, type, unit, labels, ranh giới instrument và timestamp.

### 3.1. Đơn vị có thể bao gồm cả cửa sổ thời gian

`120 requests/s` và `120 requests trong 5 phút` là hai đại lượng khác nhau dù cùng ghi số **120**. Tương tự `40 log lines/5m` khác `40 log lines/s`.

Vì vậy title/description của panel nên ghi cả **time aggregation** khi cần:

- **HTTP throughput – requests/s (rate 5m)**;
- **HTTP errors – requests (increase 15m)**;
- **Timeout log lines – count in 15m**;
- **Queue depth – items (last)**.

Unit chỉ mô tả một phần ngữ nghĩa. Không để Unit che khuất **cách query tạo số**.

## 4. Phần trăm: hai dạng raw thường gặp và lỗi nhân 100 hai lần

### 4.1. Percent (0.0–1.0) và Percent (0–100)

Grafana có các loại Unit dành cho phần trăm ứng với **hai miền raw value**:

| Raw value | Ý nghĩa gốc | Unit phù hợp | Kết quả hiển thị kỳ vọng |
|---:|---|---|---:|
| `0.037` | Tỷ số trong miền 0–1 | **Percent (0.0–1.0)** | **3,7%** |
| `3.7` | Phần trăm đã nhân 100 | **Percent (0–100)** | **3,7%** |
| `0.004` | Tỷ số 0–1 | Percent (0.0–1.0) | **0,4%** |
| `0.83` | Fraction sử dụng tài nguyên | Percent (0.0–1.0) | **83%** |
| `83` | Percentage point value | Percent (0–100) | **83%** |

**Lỗi 1:** raw `0.037` nhưng chọn Percent (0–100) → hiện gần **0,037%**, sai thấp hơn thực tế **100 lần**.

**Lỗi 2:** query đã nhân `0.037 × 100 = 3.7` nhưng vẫn chọn Percent (0.0–1.0) → có thể hiện **370%**, sai cao hơn thực tế **100 lần**.

### 4.2. Công thức tạo tỷ lệ mới là phần quyết định

Với 37 HTTP 5xx trên 1.000 requests:

\[
\text{error ratio}=\frac{37}{1000}=0.037,
\qquad
\text{error percent}=100\times 0.037=3.7.
\]

Đó là **hai cách biểu diễn số cho cùng một đại lượng**, nhưng raw field khác nhau. Khi dùng Unit Percent (0.0–1.0), giữ raw `0.037`; khi dùng Percent (0–100), giữ raw `3.7`. Không cùng lúc nhân 100 trong query rồi chọn formatter cũng nhân 100.

### 4.3. Mẫu số quyết định liệu tỷ lệ có đáng tin

Tỷ lệ `1/2=50%` và `500/1000=50%` có cùng phần trăm nhưng mức ảnh hưởng/sự ổn định thống kê rất khác nhau. Một Table điều tra nên hiển thị **error_count**, **request_count** và **error_ratio** cạnh nhau.

Không lấy trung bình các tỷ lệ có mẫu số khác nhau rồi gọi là tỷ lệ tổng. Ví dụ:

| Khoảng | HTTP 5xx | Requests | Tỷ lệ |
|---|---:|---:|---:|
| Bucket A | 5 | 100 | 5% |
| Bucket B | 5 | 900 | 0,556% |

- **Trung bình số học hai tỷ lệ** ≈ `(5%+0.556%)/2 = 2.778%`.
- **Tỷ lệ của tất cả requests** = `(5+5)/(100+900)=1%`.

Muốn đánh giá SLI trên toàn 2 bucket, thường cần **tổng tử số / tổng mẫu số**, không `Mean` của tỷ lệ từng bucket. Unit Percent không sửa được phép toán sai.

### 4.4. Tỷ lệ có thể vượt 100% không?

Một đại lượng là **fraction of total** trên population nhất quán thường nằm trong `[0,1]`. Nếu error ratio >1 (100%), cần kiểm tra duplicate counting, mẫu số khác nguồn/window, query vector matching hoặc telemetry lỗi. **Đừng chỉ đặt Max=100 trên Gauge để che số vượt phạm vi**.

Ngược lại, một đại lượng như `growth rate` có thể lớn hơn 100% hoặc âm, vì nó **không phải tỷ lệ phần của tổng**. Cần ghi rõ tên và miền hợp lệ thay vì áp trục 0–100 cho mọi metric có dấu %.

## 5. Chọn độ chính xác: Decimals khác chất lượng phép đo

### 5.1. Ví dụ cùng raw value với các mức làm tròn

Giả sử tỷ lệ lỗi raw là `0.02483`, tương đương **2,483%**:

| Decimals | Kết quả có thể được hiển thị | Raw value trong frame |
|---:|---:|---:|
| 3 | 2,483% | 0.02483 |
| 2 | 2,48% | 0.02483 |
| 1 | 2,5% | 0.02483 |
| 0 | 2% | 0.02483 |

Chọn `Decimals=1` cho dashboard vận hành có thể giúp đọc nhanh. Nhưng một mục tiêu SLO rất sát ngưỡng cần **precision đủ để người trực phân biệt**.

**Decimals không thay raw**, không thay số liệu backend và **không tự đổi logic alert rule**. Nó chỉ điều khiển mức chi tiết **được hiển thị** theo formatter tương ứng.

### 5.2. Làm tròn có thể che lỗi nhỏ thành “0%”

Giả sử raw ratio `0.00004` → **0,004%**. Với Percent (0.0–1.0) và chỉ một chữ số sau dấu phẩy, panel có thể hiện **0,0%** dù lỗi thật **khác 0**.

Điều này cần đặc biệt cẩn thận với:

- Error budget rất nhỏ;
- Tỷ lệ lỗi thấp nhưng volume lớn;
- Packet loss, retry ratio;
- Success rate ở mức `99,99%`;
- Availability và các SLO có nhiều số 9.

Ví dụ **99,95%** có thể bị làm tròn thành **100,0%** ở một số phép format/precision, nhưng điều đó **không chứng minh** availability tuyệt đối. Trong báo cáo, nên tăng precision, cung cấp tử/mẫu hoặc hiển thị counts nếu tác động đáng kể.

### 5.3. Độ phân giải nguồn và chữ số có nghĩa

Nếu sensor cập nhật mỗi phút và đo tới 0,1 °C, hiển thị `31,000000 °C` không tạo thêm độ chính xác. Tương tự, percentile từ histogram có sai số phụ thuộc buckets/distribution; hiển thị 6 số thập phân không làm phép ước lượng đáng tin hơn.

Chọn Decimals theo:

1. **Độ chính xác thực** của nguồn/loại phép tính;
2. **Ngưỡng hành động** (mức khác biệt người trực cần phát hiện);
3. **Biến động tự nhiên** của chỉ số;
4. **Không gian panel** (Stat nhỏ cần dễ đọc; Table phục vụ điều tra có thể nhiều chữ số hơn);
5. **Quy ước báo cáo** (cùng field trên các dashboard cùng nhóm nên nhất quán).

### 5.4. Mẫu đúng ở biên threshold

Giả sử threshold cảnh báo là **3%** (raw `0.03`):

| Raw ratio | Percent thật | Với 1 decimal | So với ngưỡng raw 3% |
|---:|---:|---:|---|
| 0.0294 | 2,94% | 2,9% | Dưới |
| 0.0298 | 2,98% | 3,0% | **Vẫn dưới** |
| 0.0300 | 3,00% | 3,0% | **Bằng ngưỡng** |
| 0.0304 | 3,04% | 3,0% | Trên nếu điều kiện `>0.03` |

Cả ba trường hợp sau có thể hiển thị `3,0%`, nhưng việc điều kiện **`>`, `>=`** dùng trong rule/threshold sẽ phân biệt chúng. Vì vậy, **không xác định kết quả alert chỉ bằng văn bản số đã làm tròn**. Khi debug, xem raw value/biểu thức rule và tăng Decimals nếu cần.

## 6. Thời gian: seconds, milliseconds, microseconds, nanoseconds

Nhiều metrics OpenTelemetry/Prometheus lưu duration theo **seconds**, trong khi người đọc quan tâm **milliseconds**. Nhưng hệ thống khác có thể lưu dữ liệu raw theo ms hoặc ns. Đầu tiên phải biết **unit của dữ liệu nguồn**.

### 6.1. Bảng quy đổi đơn vị vật lý

| Thời lượng thực | Seconds | Milliseconds | Microseconds | Nanoseconds |
|---|---:|---:|---:|---:|
| 320 ms | 0.320 s | 320 ms | 320.000 µs | 320.000.000 ns |
| 1.5 s | 1.5 s | 1.500 ms | 1.500.000 µs | 1.500.000.000 ns |
| 0.4 ms | 0.0004 s | 0.4 ms | 400 µs | 400.000 ns |

**Grafana Unit phải phản ánh raw input**. Nếu raw `0.320` là **seconds**, chọn họ đơn vị thời gian ứng với seconds; formatter có thể tự hiển thị tương đương **320 ms** tùy unit/auto-scale. Nếu muốn numeric field mới thực sự là **320 milliseconds**, có thể dùng query hoặc transformation nhân 1.000 trước rồi cấu hình unit milliseconds. Đừng chỉ gắn nhãn “ms” lên raw seconds rồi hiểu `0.320` như 320 ms.

### 6.2. Ngưỡng latency phải theo raw domain

SLO p95 latency yêu cầu **không quá 250 ms**:

- Query trả **seconds**: threshold raw là **0.250**.
- Query đã nhân `×1000` và trả **milliseconds**: threshold raw là **250**.

Nếu đặt Thresholds ở `250` trong khi raw duration chỉ `0.320 seconds`, màu panel có thể luôn “an toàn”, dù thực tế **320 ms > 250 ms**.

### 6.3. Duration không tự là timestamp

Hai khái niệm cần tách:

- **Duration:** `0.32 s` hoặc `320 ms` — độ dài thời gian của một request/span.
- **Timestamp:** `2026-12-08T03:12:00Z` — mốc xảy ra sự kiện.

Đặt Unit seconds cho một timestamp epoch không biến nó thành một thời gian có ý nghĩa trên trục nếu field/time type và đơn vị epoch sai. Khi đọc time series, cần field `Time` chuẩn, timezone nhất quán và dữ liệu duration ở field numeric.

## 7. Dữ liệu bộ nhớ, ổ đĩa và mạng: bytes, bits, SI và IEC

### 7.1. SI và IEC

| Quy ước | Ký hiệu | Số bytes | Ví dụ |
|---|---|---:|---|
| SI | **kB** | 1.000 bytes | 1 kB = 1.000 B |
| SI | **MB** | 1.000.000 bytes | 1 MB = 10^6 B |
| SI | **GB** | 1.000.000.000 bytes | 1 GB = 10^9 B |
| IEC | **KiB** | 1.024 bytes | 1 KiB = 2^10 B |
| IEC | **MiB** | 1.048.576 bytes | 1 MiB = 2^20 B |
| IEC | **GiB** | 1.073.741.824 bytes | 1 GiB = 2^30 B |

Raw `1073741824` bytes = **1 GiB**, nhưng ≈ **1,0737 GB**. Hai kết quả đều mô tả **cùng lượng bytes** theo hai hệ chia khác nhau.

Nếu nguồn xuất `container_memory_working_set_bytes` (tên và semantics cần xác nhận), field raw là **bytes**. Chọn Unit họ **Data (IEC) bytes** nếu người vận hành quen MiB/GiB; chọn SI khi báo cáo tiêu chuẩn/ổ đĩa/network theo quy ước thập phân. **Ghi rõ hệ đơn vị**, không đặt tiêu đề “Memory: 1 GB” khi formatter đang dùng GiB.

### 7.2. Bits khác bytes

`1 byte = 8 bits`. Nếu một NIC nhận `125000 bytes/second`:

\[
125000\,\text{B/s}\times 8
=1000000\,\text{bit/s}
=1\,\text{Mb/s}.
\]

Đây là **phép tính nhân 8** khi muốn tạo numeric field theo bit/s. Không coi lựa chọn đơn vị `bits/second` trên raw bytes/second là một công thức đảm bảo thực hiện phép đổi đại lượng đúng nghĩa. Cần xác định query/transformation hay formatter đang đổi gì, rồi kiểm chứng raw và displayed value.

**Khác biệt biểu tượng:** `B` thường là byte; `b` thường là bit. Không dùng “MBps” và “Mbps” thay nhau.

### 7.3. Tốc độ dữ liệu phải được tính từ counter

Ví dụ một counter mạng `node_network_receive_bytes_total`:

```promql
sum by (device) (
  rate(
    node_network_receive_bytes_total{
      device!~"lo|veth.*"
    }[5m]
  )
)
```

Nếu metric và labels tồn tại đúng trong hệ thống, kết quả là **bytes/second** theo interface được chọn. Đặt Unit **bytes/s** tương ứng, có thể auto-scale thành kB/s, MB/s hoặc KiB/s/MiB/s tùy lựa chọn. Muốn numeric result tính bằng bits/s:

```promql
8 *
sum by (device) (
  rate(
    node_network_receive_bytes_total{
      device!~"lo|veth.*"
    }[5m]
  )
)
```

Lúc này chọn Unit tương ứng **bits/s**. Selector `device!~...` là ví dụ; cần xác minh nhãn và cardinality ở nguồn thật. Tổng nhiều interface có thể **đếm trùng traffic** nếu interface ảo/veth/bridge cùng ghi nhận một gói; không cộng chỉ vì tất cả mang unit B/s.

### 7.4. Dung lượng hiện tại khác tốc độ thay đổi dung lượng

`node_filesystem_avail_bytes` là snapshot bytes còn lại; `rate(network_bytes_total[5m])` là bytes/s. Chọn Unit bytes/s cho filesystem available **không tự làm ra tốc độ thay đổi đĩa**, cũng không nói được một ổ đầy nhanh thế nào.

Khi cần dự đoán time-to-full phải định nghĩa phép tính xu hướng, khoảng quan sát và khả năng dự báo; không suy từ một snapshot.

## 8. Count, rate và tỷ lệ: không nhầm số tích lũy với tốc độ

### 8.1. Counter, gauge, histogram mang ngữ nghĩa khác nhau

| Kiểu dữ liệu | Ví dụ | Raw unit thường gặp | Phép/query cần chọn |
|---|---|---|---|
| **Counter** | `http_requests_total` | Requests tích lũy | `rate` → requests/s; `increase` → requests trong window |
| **Gauge** | `queue_depth` | Items tại thời điểm | Last/Max/Mean theo mục tiêu |
| **Histogram buckets** | `http_request_duration_seconds_bucket` | Số quan sát tích lũy theo ngưỡng bucket | `rate` và `histogram_quantile` để ước lượng phân vị |
| **Gauge fractional** | `used_bytes / capacity_bytes` | Tỷ số 0–1 | Percent (0.0–1.0) |

Với `http_requests_total` raw là `600000`, đặt Unit requests/s chỉ làm số **trông có suffix**, không biến counter tích lũy thành tốc độ.

### 8.2. PromQL cho throughput

```promql
sum by (service) (
  rate(
    http_requests_total{environment="prod"}[5m]
  )
)
```

Query trả **requests/second** nếu cùng một request chỉ được đếm một lần trong các series được tổng. Grafana Unit có thể chọn `requests/s` hay một dạng rate generic phù hợp phiên bản; quan trọng nhất là **tên panel và description nói rõ đây là requests/s**, không “tổng số requests”.

### 8.3. PromQL cho request count trong một khoảng

```promql
sum by (service) (
  increase(
    http_requests_total{environment="prod"}[15m]
  )
)
```

Đây là **ước lượng số requests tăng trong 15 phút** theo đặc tính Prometheus `increase`; kết quả có thể là số thập phân do ngoại suy. Nếu báo cáo “tổng request 15m”, hãy diễn giải đúng cơ chế ước lượng và data completeness; không đơn giản cộng những điểm counter raw lại.

Trong Stat, khi query đã trả **một giá trị snapshot của total 15m** ở dạng Instant, không tiếp tục `Sum` một Range query nhiều cửa sổ chồng lặp rồi gọi là total cả giai đoạn.

### 8.4. CPU cores không tự là %

Giả sử:

```promql
sum by (pod) (
  rate(
    container_cpu_usage_seconds_total{
      namespace="production",
      container!="",
      container!="POD"
    }[5m]
  )
)
```

Counter CPU seconds/s cho kết quả thông thường đo bằng **CPU cores đã sử dụng**. Raw `0.8` ≈ sử dụng **0,8 CPU core**, không tự là **80% quota**.

Nếu pod có CPU quota/limit hợp lệ **4 cores** và usage là **0,8 cores**:

\[
\text{CPU quota utilization}=\frac{0.8}{4}=0.2=20\%.
\]

Nếu quota là **1 core**, cùng usage `0.8` mới tương ứng **80%**. Nếu không có quota, cần xác định mẫu số mong muốn (host cores, allocated capacity, requested cores hay giới hạn khác); không tự coi 1 core là 100% CPU. Thực tế có thể có throttling, CPU time accounting và quota động, nên phải kiểm tra labels/nguồn trước khi làm phép chia.

### 8.5. Số lượng và đơn vị “đơn vị đếm”

Một metric `active_connections=220` nên hiển thị **220 connections**, không phải `220 requests/s`. `queue_depth=42` nên là **42 items**, không phải `42 ms`. Grafana có thể không có một unit chuyên biệt cho mọi danh từ; dùng unit count/none và title rõ ràng sẽ chính xác hơn ép một unit gần giống nhưng khác nghĩa.

## 9. Latency p50/p95/p99: đơn vị giống nhau chưa có nghĩa phép tính giống nhau

Giả sử latency được instrument qua classic histogram `http_request_duration_seconds_bucket`.

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod"
      }[5m]
    )
  )
)
```

Khi tên metric thể hiện đúng unit seconds và bucket aggregation hợp lệ, kết quả là **p95 latency ước lượng theo seconds**; raw `0.320` nên được trình bày thành **320 ms** hoặc `0,320 s`.

### 9.1. Vì sao không lấy Mean của p95 pod?

Nếu pod A p95=100 ms và pod B p95=600 ms, Mean=350 ms **không tự là p95 của toàn service**. Phân vị toàn service phụ thuộc **phân phối và số lượng requests**, phải tính từ histogram/phân phối phù hợp.

### 9.2. p95 của 5 phút khác “p95 toàn 1 giờ”

Một Time series gồm nhiều điểm p95 được tính từ **cửa sổ 5 phút**. Chọn Reduce Max trên series này có ý nghĩa **đỉnh p95 của các cửa sổ 5 phút trong khoảng xem**, không phải p95 của mọi request trong 1 giờ. Đặt title/description theo phép tính thực.

### 9.3. Dùng chung một trục cho latency hợp nghĩa

p50, p95 và p99 cùng là duration nên có thể dùng **cùng trục thời gian/đơn vị seconds (formatter hiển thị ms)**. Nếu thêm throughput requests/s lên cùng trục Y, hai đại lượng không so trực tiếp được bằng chiều cao đường; nên dùng **hai panel** hoặc cấu hình axes/unit riêng thật rõ.

## 10. Standard options và Field overrides trong Grafana

Trong Panel editor, cấu hình thường có phần **Standard options** cho các trường dữ liệu và **Overrides** để đặt quy tắc khác nhau theo field/series.

### 10.1. Những tùy chọn cần hiểu

| Tùy chọn | Tác động | Không làm gì? |
|---|---|---|
| **Unit** | Chọn cách formatter hiểu và thể hiện numeric value | Không tự sửa logic `rate`, `ratio`, `p95` trong nguồn |
| **Decimals** | Độ chính xác hiển thị | Không sửa raw query hoặc alert evaluation |
| **Display name** | Tên/legend/column title | Không đổi metric hoặc label trong Prometheus |
| **Min / Max / Soft min/max** | Miền hoặc gợi ý miền trục/gauge tùy panel | Không thay sample raw, không sửa query |
| **Thresholds** | Vùng màu/trạng thái trực quan ở panel | Không tự tạo Grafana Alerting rule |
| **Color scheme** | Cách gán màu | Không chứng minh severity nghiệp vụ |
| **Value mappings** | Thay văn bản trình bày các giá trị/trạng thái | Không tự đổi số raw hoặc trạng thái backend |
| **No value** | Text cho trường hợp không có giá trị hiển thị | Không tạo telemetry còn thiếu |

### 10.2. Khi Table có nhiều đơn vị

Một Table tổng quan:

| service | error_ratio | p95_seconds | throughput_rps | memory_bytes |
|---|---:|---:|---:|---:|
| checkout | 0.037 | 0.320 | 120 | 1073741824 |
| catalog | 0.004 | 0.145 | 85 | 536870912 |

Nếu đặt **Standard Unit = Percent (0.0–1.0)** cho **tất cả numeric fields**, Grafana sẽ hiểu nhầm latency 0.320 thành **32%**, throughput 120 thành một phần trăm lớn và memory thành phần trăm vô nghĩa.

Dùng **Field overrides**:

1. Match `error_ratio` → Percent (0.0–1.0), Decimals 1 hoặc 2.
2. Match `p95_seconds` → seconds (formatter thích hợp cho duration), Decimals đủ.
3. Match `throughput_rps` → requests/s, thích hợp với rate numeric.
4. Match `memory_bytes` → bytes (IEC) hoặc (SI) theo quy ước đã chọn.
5. Đặt Display name ngắn: “HTTP 5xx ratio”, “p95 latency”, “HTTP throughput”, “Memory working set”.
6. Kiểm tra Table sau transformations, vì tên field **có thể thay đổi** khiến override matcher không còn khớp.

### 10.3. Chọn matcher override đúng phạm vi

Overriding theo field name, regex hoặc field type tùy tính năng UI:

- **Field name cụ thể** ít nhầm nếu schema ổn định.
- **Regex** giúp áp một đơn vị cho nhóm nhiều latency series; nhưng regex quá rộng có thể làm sai các fields khác.
- **Field type number** rất rộng: không được mặc định mọi number có cùng đơn vị.
- **Fields returned by query** có thể cần phân biệt A/B khi query nhiều nguồn; bảo đảm match không nuốt những field khác tên sau Join/Transform.

Một override được thiết kế sai có thể làm số **trông có vẻ hợp lý** nhưng sai ngữ nghĩa. Hãy thử tối thiểu hai fields khác unit và một biến dashboard đổi service trước khi lưu.

### 10.4. Transformation đổi giá trị khác field formatter

Giả sử query A trả:

```text
service=checkout
error_ratio=0.037
p95_seconds=0.320
```

- Formatter Percent (0.0–1.0): raw error ratio vẫn `0.037`.
- **Add field from calculation** `error_percent = error_ratio * 100`: field mới raw `3.7`; lúc này chọn Percent (0–100).
- **Convert field type** có thể biến string `"0.037"` thành number `0.037`; nếu parse fail sẽ ra null/không hợp lệ, Unit không sửa được.
- **Reduce Max** trên một series ratio: thay giá trị đại diện theo **đỉnh**, không chỉ định dạng.

Khi debug, phải xem **query → data frame → transformations → field config → visualization**. Chỉ nhìn text cuối panel không cho biết số đã bị nhân/chia hoặc rút gọn ở đâu.

## 11. Thresholds, Min/Max và cách hiểu màu sắc

### 11.1. Thresholds dùng giá trị của field theo miền raw

Ví dụ SLO yêu cầu error ratio `<3%`:

| Field raw | Unit hiển thị | Mốc 3% cần nhập trong Thresholds |
|---|---|---:|
| ratio `0.037` | Percent (0.0–1.0) | **0.03** |
| percent `3.7` | Percent (0–100) | **3** |

Tương tự, latency thô `0.320 seconds` và ngưỡng 250 ms → threshold raw **0.250** nếu chưa nhân 1.000.

**Không lấy con số trên tooltip đã format** làm số cần nhập vào threshold nếu raw domain khác.

### 11.2. Min/Max dùng để đặt thang, không sửa số

Một Gauge tỷ lệ sử dụng có raw `0.83` nên đặt phạm vi thường từ **0 đến 1** khi field là fraction (và formatter Percent 0–1). Với field raw **83** theo percentage points, thang thường là **0 đến 100**.

Một Time series error ratio có thể chọn Min=0, Max=1 để thể hiện toàn bộ miền 0–100%, nhưng nếu muốn thấy dao động nhỏ quanh 3% có thể chọn miền hợp lý hơn **mà phải thể hiện rõ**. Trục bị cắt/zoom làm biến động trông lớn hơn hoặc nhỏ hơn; nên tránh dùng scale gây hiểu nhầm.

Không dùng hard Max chỉ để che **số vượt 100% do query sai**; cần xử lý vấn đề đo lường.

### 11.3. Trục tuyến tính hay logarithmic?

- **Linear** thường dễ hiểu với error ratio, latency và utilization khi miền nhìn vừa.
- **Logarithmic** có thể hỗ trợ dữ liệu có nhiều bậc độ lớn, nhưng giá trị **0/âm** cần xử lý riêng, và người trực phải hiểu khoảng cách trục không còn tuyến tính.
- **Stacked** biểu đồ chỉ có nghĩa khi các phần tử **cộng được**; không stack error ratio với latency hoặc CPU % khác mẫu số.
- **Percent stacking** là tỷ lệ từng phần so với tổng các series đang hiển thị tại mỗi thời điểm; nó **không tự tương đương** tỷ lệ error requests/all requests.

### 11.4. Màu trên panel khác cảnh báo

Một Stat tô đỏ khi raw ratio >0.03 là **quy tắc hiển thị**. Grafana Alerting có query, condition/reduction, evaluation interval, pending period, No Data/Error và notification policies riêng. Đổi màu panel **không tự thay đổi alert rule**; không dùng màu để tuyên bố người trực đã được thông báo.

## 12. Chọn số đại diện cho Stat/Gauge và hiệu ứng của việc làm tròn

Một Time series có thể có các điểm error ratio:

| Time | Raw ratio | Hiển thị Percent 0–1 |
|---|---:|---:|
| 10:00 | 0.010 | 1,0% |
| 10:05 | 0.070 | 7,0% |
| 10:10 | 0.030 | 3,0% |
| 10:15 | 0.020 | 2,0% |

- Stat chọn **Last = 0.020 → 2,0%**: điểm hợp lệ cuối trong frame.
- Stat chọn **Max = 0.070 → 7,0%**: đỉnh của những điểm trong time range.
- **Mean = 0.0325 → 3,25%**: trung bình bốn tỷ lệ, không tự là tỷ lệ của mọi requests nếu số request mỗi bucket khác.

**Decimals** chỉ đổi độ chính xác **sau khi chọn phép đại diện**. Nếu Stat có title “Current error ratio” nhưng Calculation=Max, số vẫn có thể được format đẹp **7,0%** nhưng title **sai ngữ nghĩa**.

### 12.1. Last not null và sự cố mất telemetry

Nếu mẫu cuối là null, lựa chọn **Last not null** có thể giữ một số đã cũ. Panel hiển thị `2,0%` không chứng minh tỷ lệ hiện tại còn 2,0%. Nên bổ sung:

- Kiểm tra **timestamp mẫu cuối** và scrape/ingest freshness;
- Phân biệt No data, null, 0 thật, NaN/Inf;
- Cấu hình giá trị thiếu dễ nhìn, không tự mapping thiếu dữ liệu thành “Healthy”.

### 12.2. Text “No data” khác hiển thị “0”

Giả sử PromQL trả **không có series** vì metric chưa xuất, data source lỗi hoặc environment không có workload. Việc đặt “No value = 0” chỉ sửa **text trên panel**, không tạo dữ liệu thô và có thể che mất sự cố telemetry.

Trong một SLO dashboard, **0% lỗi** phải có cơ sở rằng nguồn **đang quan sát đủ requests** và ghi nhận 0 lỗi; không thể suy từ query rỗng.

## 13. Prometheus: xây một bộ panels đơn vị nhất quán

Giả sử ứng dụng có `http_requests_total` và `http_request_duration_seconds_bucket` với labels `service, environment, status, le` phù hợp. Query templates dưới đây chỉ là ví dụ; cần xác nhận schema và selector thật ở Explore.

### 13.1. HTTP 5xx ratio (0–1) trong 5 phút

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

- **Raw unit:** ratio 0–1, khi mẫu số hợp lệ.
- **Field Unit:** Percent (0.0–1.0).
- **Decimals:** 1–2 tùy ngưỡng và độ tin cậy.
- **Thresholds:** ví dụ 3% cần raw **0.03**.
- **Title:** “HTTP 5xx ratio (5m)” thay vì chỉ “Errors”.
- **Cần xem thêm:** numerator/denominator và traffic để hiểu ý nghĩa.

Nếu dịch vụ không có 5xx series hoặc denominator bằng 0, query có thể không trả tỷ lệ hợp lệ; phải kiểm tra No data/missing series.

### 13.2. Throughput requests/s

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

- **Raw unit:** HTTP requests/s.
- **Field Unit:** một unit rate phù hợp, title/tooltip cần ghi rõ `requests/s`.
- **Decimals:** thường 0–2 theo scale; throughput nhỏ dưới 1 req/s cần đủ chữ số.
- **Không gọi** `120 requests/s` là “120 requests trong 5 phút”.

### 13.3. Tổng requests 15 phút

```promql
sum by (service) (
  increase(http_requests_total{
    environment="prod"
  }[15m])
)
```

- **Raw unit:** ước lượng requests trong cửa sổ 15m.
- **Field Unit:** count hoặc none; suffix “requests” trong title/description.
- **Decimals:** nếu `increase` trả thập phân do ngoại suy, cần thống nhất cách trình bày; không tự nói đây là số request được kiểm đếm chính xác đến từng event.

### 13.4. p95 latency seconds

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod"
      }[5m]
    )
  )
)
```

- **Raw unit:** seconds.
- **Field Unit:** seconds/time duration, formatter có thể hiển thị ms.
- **Threshold 250 ms:** raw **0.25**.
- **Title:** “HTTP p95 latency (5m)” chứ không “Average latency”.
- **Cần kiểm tra:** histogram buckets, labels và population hợp lệ.

## 14. Loki và Tempo: cùng con số không có nghĩa cùng đơn vị

### 14.1. Loki log events khác metrics counter

Đọc log timeout:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Đây là **logs query**, không trả ngay throughput requests/s. Đếm số log lines timeout trong 15 phút:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [15m]
  )
)
```

Kết quả có đơn vị **log lines trong cửa sổ 15 phút**. Nếu dùng:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

thì đơn vị là **log lines/s**. Không tự gắn Unit “HTTP requests/s” nếu một request có thể tạo nhiều log, hoặc log bị sampling/drop.

**Cách format đúng:** count thành số dòng log; rate thành lines/s, các labels/titles cần tách khỏi HTTP metrics.

### 14.2. Tempo span duration

Một TraceQL tìm traces liên quan service, khi datasource/plugin hỗ trợ:

```traceql
{ resource.service.name = "checkout" }
```

Một span duration trong Trace view có thể được biểu diễn bằng ms hoặc µs tùy UI và dữ liệu. Đây là **độ dài một span**, không tự đại diện **p95 của toàn service**.

Nếu một trace có duration 320 ms, đừng ghi Stat `p95=320 ms` chỉ bằng cách lấy value đó và đặt Unit ms. p95 toàn service cần **phân phối/histogram metrics**, cùng population, sampling và cửa sổ hợp lệ.

### 14.3. Liên kết điều tra đa tín hiệu

```mermaid
flowchart TD
    A[Stat: 5xx ratio 3,7%<br/>raw 0.037, unit Percent 0-1]
    B[Time series: 5xx ratio,<br/>traffic và p95 đúng unit]
    C[Explore Prometheus<br/>numerator / denominator]
    D[Explore Loki<br/>timeout logs cùng service/time]
    E[Tempo Trace view<br/>trace_id có thật]
    A --> B --> C --> D
    D -->|Log có trace_id và có quyền| E
```

Một link dashboard/Explore nên giữ **service, environment và absolute time range** khi điều tra sự cố lịch sử. Nếu mở đúng trang nhưng đổi sang staging hoặc “Last 1h” thay vì thời gian spike, người trực có thể thấy số liệu khác và hiểu nhầm lỗi đã hết.

## 15. Hướng dẫn thao tác trên Grafana Panel editor

Tên menu/cách bố trí có thể thay đổi theo phiên bản Grafana và plugin; sử dụng những lựa chọn thực sự hiện trong instance.

### 15.1. Chuẩn bị

1. Mở **Explore** với datasource đúng, chạy query để xác minh **raw number, labels, field type, time range**.
2. Ghi lại unit mà **metric name/instrumentation** quy định (seconds/bytes/requests/cores/fraction).
3. Chọn loại panel phù hợp: **Time series** cho xu hướng, **Stat** cho đại diện, **Gauge** cho thang, **Table** khi có nhiều trường khác đơn vị.
4. Dùng query hoặc transformation **tính tỷ lệ/tốc độ/chuyển đổi vật lý** trước khi format; kiểm tra output field.

### 15.2. Cấu hình Unit và Decimals

5. Trong Panel editor, tìm **Standard options → Unit**, chọn loại khớp với raw domain: Percent 0–1, seconds, bytes (IEC/SI), rate hoặc count.
6. Đặt **Decimals** theo ngưỡng hành động và độ chính xác nguồn; thử dữ liệu rất nhỏ, quanh threshold và lớn.
7. Đặt **Display name** chỉ rõ đại lượng và cửa sổ nếu cần; không ghi “CPU %” cho raw cores.
8. Với nhiều field, thêm **Overrides** cho từng field/series, tránh dùng Percent cho mọi number.

### 15.3. Ngưỡng, thang và giá trị đại diện

9. Với Stat/Gauge, xem **Value options/Calculation**: Last, Last not null, Max, Mean theo câu hỏi.
10. Đặt **Thresholds theo raw numeric domain**, ví dụ ratio 3% là 0.03; latency 250ms raw seconds là 0.25.
11. Đặt **Min/Max** khi cần, hiểu rằng chúng thay miền trục/thang gauge chứ không sửa raw.
12. Kiểm tra **No value, value mappings** để không che No data hoặc số 0 thật.

### 15.4. Lưu và kiểm chứng

13. So **raw Explore/Inspect data** với giá trị panel đã hiển thị.
14. Nếu panel có transformations, kiểm tra **thứ tự Calculate → Reduce/Join/Organize** và field names sau bước đó.
15. Đổi `environment`, `service`, time range; xác minh override vẫn match và unit vẫn đúng.
16. Dùng **Query inspector** để xem query sau nội suy, dữ liệu và lỗi query theo khả năng phiên bản.
17. Lưu dashboard, thêm description và một liên kết Explore cho việc kiểm chứng khi có sự cố.

**Nhắc lại:** Field configuration giúp **người đọc hiểu đúng số**; query và transformations mới định nghĩa **con số đang được tính**.

## 16. Những lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm chứng/sửa |
|---|---|---|
| Ratio 0.037 hiện 0,037% | Chọn Percent 0–100 thay 0–1 | Xem raw, chọn Percent 0–1 |
| Ratio 3.7 hiện 370% | Đã nhân 100 rồi lại chọn Percent 0–1 | Chọn Percent 0–100 hoặc bỏ nhân 100 |
| SLO 3% nhưng Stat không đổi màu | Threshold nhập 3 trong khi raw 0–1 | Đặt raw 0.03, kiểm tra phép so sánh |
| Latency 0.320 seconds bị đọc là 0,320 ms | Unit raw bị hiểu thành milliseconds | Xác minh instrument seconds và formatter seconds |
| p95 320ms nhưng threshold 250 không kích hoạt | Raw seconds=0.32, threshold nhập 250 | Threshold raw 0.25, hoặc chuyển numeric field sang ms đúng |
| Memory 1 GiB hiện ~1,074 GB | Khác hệ IEC/SI | Chọn hệ và ghi nhãn rõ, không coi là mất dữ liệu |
| Network 125000 B/s hiện 125000 bits/s | Không nhân 8 để đổi đại lượng | Query *8 rồi định dạng bits/s |
| CPU usage 0.8 ghi “80% quota” | Thiếu mẫu số quota/capacity | Tính ratio từ usage cores và quota rõ |
| Requests total trông như requests/s | Chọn suffix rate cho raw counter | Dùng `rate` hoặc `increase` phù hợp |
| 0,004% lỗi hiện 0,0% | Decimals quá ít | Tăng precision, so raw và counts |
| Availability 99,95% hiện 100,0% | Làm tròn che phần thiếu | Tăng precision, nêu SLO và error budget |
| Table p95 bị format % | Standard Unit áp toàn bộ number | Dùng Field overrides theo field |
| Stat “Current” hiện giá trị đỉnh | Calculation=Max thay Last | Xem Value options, sửa title/Calculation |
| Gauge nhìn an toàn dù raw >100% | Trục bị ép Max=1 hoặc query sai | Kiểm tra raw ratio và clipping |
| No data hiện 0 xanh | No value/mapping/Fill null che thiếu telemetry | Phân biệt missing/null/stale với zero |
| Logs “requests/s” từ Loki | LogQL `rate` là log lines/s | Sửa unit/title, không gọi là request count |
| Màu panel đỏ nhưng không có alert | Threshold chỉ thuộc visualization | Kiểm tra Grafana Alerting rule riêng |
| Tooltip và panel khác decimals | Field overrides, tooltip formatting hoặc transform khác | Xem field config và raw data |

### 16.1. Sơ đồ chẩn đoán nhanh

```mermaid
flowchart TD
    A[Số hoặc unit trong panel lạ]
    B{Query raw & nguồn<br/>đã đúng chưa?}
    C[Kiểm tra instrumentation,<br/>rate/ratio, labels, mẫu số]
    D{Transformations có đổi<br/>numeric values/frame?}
    E[Kiểm tra Calculate, Reduce,<br/>Join, Convert type]
    F{Unit khớp raw domain?}
    G[Chọn Percent 0-1/0-100,<br/>seconds, bytes, cores...]
    H{Decimals/Threshold/Min-Max<br/>hợp mục đích?}
    I[Kiểm tra rounding, SLO,<br/>gauge scale, mapping]
    J[Kiểm tra No Data, sample age,<br/>time range, lưu description]
    A --> B
    B -->|Không| C --> J
    B -->|Có| D
    D -->|Không| E --> J
    D -->|Có| F
    F -->|Không| G --> J
    F -->|Có| H
    H -->|Không| I --> J
    H -->|Có| J
```

## 17. Tỷ lệ, đơn vị và bảo mật dữ liệu không phải cùng một bài toán

### 17.1. Một Unit đẹp không làm metric đáng tin hơn

Một số có ba chữ số thập phân và màu sắc đúng vẫn có thể sai nếu:

- Counter bị reset nhưng query tính chênh raw;
- Histogram buckets thiếu/mất nhãn;
- Tỷ lệ lỗi dùng numerator và denominator khác population;
- Số liệu được **sampling** hoặc scrape thiếu;
- Một series đang **stale** nhưng Stat dùng Last not null;
- Kết quả join nhiều nguồn nhân hàng hoặc loại hàng;
- Time range/step làm đường biểu diễn bỏ lỡ spike ngắn.

**Đầu tiên kiểm chứng dữ liệu**, sau đó định dạng. Cấu hình visualization không thay cho kiểm định dữ liệu đo.

### 17.2. Định dạng/ẩn field không phải kiểm soát truy cập

Nếu query trả thông tin nhạy cảm từ Loki, Tempo hoặc database, Field override/Organize fields để ẩn cột **không phải bảo mật**. Dữ liệu có thể vẫn tồn tại trong query response/Inspect/export tùy phiên bản. Cần kiểm soát nguồn, tenant, data source permissions và backend RBAC.

Không đưa PII, API key hoặc token vào Display name, labels, URLs hoặc tooltip.

### 17.3. Provisioning và quản trị nhất quán

Khi dashboard được quản lý qua version control/provisioning, nên review:

1. **Queries**: raw domain/unit có đổi không? Counter/rate/histogram có cùng ý nghĩa không?
2. **Transformations**: có nhân 100, nhân 1000, chia capacity hay đổi field type không?
3. **fieldConfig.defaults**: Unit, Decimals, Thresholds, Min/Max, Value mappings có đồng bộ với raw domain?
4. **fieldConfig.overrides**: regex/matcher có còn khớp field sau đổi query/labels không?
5. **Visualization calculation**: Stat dùng Last/Max/Mean phù hợp title không?
6. **Alert rule riêng**: nếu SLI/ngưỡng đổi, logic server-side và unit threshold có cần review tương ứng?
7. **Permissions/links**: viewer có thể xem dữ liệu được phép và mở Explore đúng scope không?

Không tự đoán khóa JSON unit hoặc schema từ bản Grafana khác. Có thể export cấu hình từ **phiên bản đích** rồi kiểm thử UI/dashboard render trước khi promote production.

## 18. Bài thực hành: chuẩn hóa đơn vị cho dashboard checkout

**Bối cảnh:** đội SRE theo dõi `checkout` và `catalog` ở `prod`. Prometheus có counters HTTP, histogram latency và metrics CPU/memory; Loki có logs; Tempo có trace của một phần requests. Mục tiêu là một dashboard mà người xem **hiểu ngay mỗi con số và không bị đánh lừa bởi làm tròn**.

### Phần A — Tính tay để biết raw domain

1. Với checkout có **37 HTTP 5xx trên 1.000 requests**, tính ratio `0.037` và percent `3.7%`.
2. Ghi hai lựa chọn đúng: raw `0.037` + Percent (0.0–1.0), hoặc raw `3.7` + Percent (0–100).
3. Tính `0.320 seconds = 320 ms` và ngưỡng 250 ms = `0.250 seconds`.
4. Tính `1073741824 bytes = 1 GiB ≈ 1.074 GB`.
5. Tính `125000 B/s = 1000000 bit/s = 1 Mb/s`.
6. Với CPU 0,8 cores và quota 4 cores, tính utilization `0.2 = 20%`.

### Phần B — Tạo panels

7. Trong Explore, xác minh tên metrics/labels thực; không tạo unit từ suy đoán.
8. Tạo panel **Time series 5xx ratio (5m)** bằng PromQL tỷ số 5xx/all; chọn Percent (0–1) và Decimals 2.
9. Tạo Stat **HTTP throughput (requests/s)** bằng `rate`, không dùng raw counter với suffix rate.
10. Tạo Stat hoặc Time series **p95 latency** từ histogram, chọn unit seconds theo raw domain; đối chiếu 0.320 s tương đương 320 ms.
11. Tạo panel **Memory working set** raw bytes, chọn IEC; ghi rõ GiB/MiB.
12. Tạo panel **Network receive throughput** bytes/s, rồi một bản bits/s với query nhân 8; so kết quả.
13. Tạo panel **CPU cores** và nếu có quota dữ liệu thật, một panel ratio utilization theo công thức rõ.

### Phần C — Field overrides, rounding và thresholds

14. Tạo Table có fields `service, error_ratio, p95_seconds, throughput_rps, memory_bytes`.
15. Đặt Overrides đúng cho từng numeric field; không để Unit Percent áp lên p95, throughput hoặc memory.
16. Đặt ngưỡng error ratio 3% bằng raw **0.03**, và p95 250 ms bằng raw **0.25 seconds** nếu query chưa đổi đơn vị.
17. Thử error ratio raw `0.0298` và `0.0304`; quan sát rằng cả hai có thể hiện 3,0% khi Decimals=1 nhưng nằm **hai phía ngưỡng raw**.
18. Thử ratio raw `0.00004`; quan sát 0,0% khi precision thấp và tăng Decimals đủ để thấy 0,004%.
19. Thử No data, null và một mẫu cũ; kiểm tra Stat không tự hiển thị 0% “Healthy”.

### Phần D — Điều tra và kiểm chứng

20. Mở Explore Prometheus để so query raw, denominator và timestamp; dùng Query inspector khi cần.
21. Chuyển sang Loki logs của checkout cùng service/environment/time range và ghi rõ `log lines/s` khác `requests/s`.
22. Nếu log có `trace_id` thật, mở Tempo; phân biệt span duration với p95 toàn service.
23. Thử panel Stat dùng Max thay Last và đổi title cho đúng; không chỉ sửa màu/Decimals.
24. Lưu dashboard, ghi description của từng panel gồm metric, query window, raw unit, display unit và giới hạn độ chính xác.
25. Export/provision trên môi trường test và kiểm tra overrides/thresholds sau import; chỉ cập nhật alert rule độc lập khi logic SLI đòi hỏi.

### Tiêu chí đạt

| Tiêu chí | Bằng chứng |
|---|---|
| Percent đúng | Raw 0.037 hiển thị 3,7%; raw 3.7 cũng đúng khi dùng Percent 0–100 |
| SLO threshold | Raw ratio threshold 0.03, không phải 3 |
| Thời lượng | 0.320 s tương ứng 320 ms; threshold 0.25 s |
| SI/IEC | 1073741824 B = 1 GiB ≈ 1,074 GB |
| Bytes/bits | 125000 B/s ×8 = 1 Mb/s |
| CPU quota | 0,8/4 cores = 20%, không là 80% |
| Counter/rate | Throughput có `rate`; count trong cửa sổ dùng `increase` phù hợp |
| Precision | Không khẳng định 0% chỉ từ raw rất nhỏ bị làm tròn |
| Overrides | Từng field Table có đơn vị đúng |
| No data | Null/stale/No Data khác 0 thật |
| Điều tra | Explore/Loki/Tempo cùng ngữ cảnh, không nhầm log count/latency |
| Quản trị | Description và provisioning được kiểm tra |

## 19. Câu hỏi tự kiểm tra

1. Raw `0.037` là error ratio. Vì sao Percent (0–100) không phải lựa chọn phù hợp?
2. Nếu query đã nhân 100 và trả `3.7`, nên dùng Percent (0–1) hay Percent (0–100)?
3. Khi 0,004% hiển thị thành 0,0%, dữ liệu nguồn có thật sự bằng 0 không?
4. Ngưỡng 3% tương ứng số raw nào nếu field là ratio 0–1?
5. `0.320` latency được instrument bằng seconds; vì sao không được tùy tiện chọn milliseconds để hiểu nó là 320 ms?
6. `1073741824` bytes khác nhau thế nào khi dùng SI và IEC?
7. `125000 B/s` tương đương bao nhiêu bit/s?
8. Một CPU process dùng 0,8 cores trên quota 4 cores: utilization là bao nhiêu?
9. `http_requests_total` là counter. Chỉ đổi Unit requests/s đã tính throughput đúng chưa?
10. Vì sao Mean của p95 ở hai pod không tự cho p95 service?
11. Vì sao Mean của hai tỷ lệ 5% và 0,556% không bằng tỷ lệ tổng 1% trong ví dụ?
12. Tại sao Thresholds trên panel không đồng nghĩa rule Grafana Alerting?
13. Một Table có p95 seconds và error ratio. Vì sao phải dùng Overrides?
14. Một Stat có Max=7,0% nhưng title “Current error ratio”; cần sửa gì?
15. Vì sao No data không nên được mapping thành “0% khỏe”?
16. Khi dùng LogQL `rate`, đơn vị đầu ra có nhất thiết là HTTP requests/s?
17. Một trace có duration 320 ms; có đủ căn cứ ghi p95=320 ms không?
18. Làm sao so raw value, transformations và formatter khi hai panel hiển thị khác số?
19. Vì sao cố định Max=1 trên Gauge không chữa query ratio >1?
20. Khi đổi field name ở query hoặc transformation, cần kiểm tra phần nào của panel?

**Gợi ý:** (1) vì 0.037 là fraction 0–1; (2) Percent 0–100; (3) không, kiểm tra raw; (4) 0.03; (5) raw unit là seconds, formatter không được đọc sai raw; (6) 1 GiB ≈ 1.074 GB; (7) 1.000.000 bit/s; (8) 20%; (9) chưa, cần `rate`; (10) cần phân phối/histogram tổng; (11) mẫu số các bucket khác nhau; (12) chỉ định dạng màu; (13) fields khác unit; (14) đổi Calculation sang Last hoặc title thành Peak; (15) thiếu telemetry khác 0; (16) không, là log lines/s; (17) không; (18) Explore/Inspect/Query inspector; (19) trục không đổi raw; (20) Overrides và link/labels liên quan.

## 20. Ghi nhớ

**Đặt đơn vị, tỷ lệ và cách làm tròn phù hợp với dữ liệu** là phần thiết yếu của diễn giải metric. Trước tiên xác định **raw domain và phép query**, sau đó chọn **Unit** đúng (Percent 0–1 hay 0–100, seconds/ms, bytes/bits, SI/IEC, count/rate, cores/quota), **Decimals** đủ hữu ích và **Field overrides** cho các trường khác đơn vị. **Thresholds, Min/Max và màu sắc** phụ thuộc miền raw và tác động tới cách nhìn, không tự sửa metric hoặc tạo alert rule. Đừng để làm tròn che lỗi nhỏ, để No data trông như 0, hoặc để CPU cores biến thành phần trăm thiếu mẫu số. Khi phân tích sự cố, luôn đi từ **Explore query → data frame → transformations → formatting → panel**, giữ rõ thời gian, nguồn, population và links sang Loki/Tempo khi cần chứng cứ. Một dashboard đáng tin không chỉ có số đẹp: **mỗi con số phải có đơn vị, phép tính và độ chính xác mà người trực có thể kiểm chứng**.
