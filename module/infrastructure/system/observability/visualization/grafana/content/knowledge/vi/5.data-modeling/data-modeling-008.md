# Đơn vị dữ liệu gốc và đơn vị hiển thị

## Mục tiêu bài học

Một panel Grafana hiển thị **“p95 latency = 0,42 ms”** có vẻ rất tốt. Nhưng nếu dữ liệu gốc từ Prometheus thực chất là **0,42 giây**, thì độ trễ đúng phải hiểu là **420 ms**. Việc chọn sai đơn vị trong panel có thể khiến người trực ca đánh giá mức ảnh hưởng thấp hơn thực tế **1.000 lần**, dù truy vấn và dữ liệu nguồn hoàn toàn chính xác.

Trong chương **Mô hình dữ liệu** của module Grafana, người học cần xem đơn vị như một phần của **ngữ nghĩa dữ liệu**. Grafana giúp truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo và các nguồn tương thích; tính đúng đắn của dashboard phụ thuộc vào việc hiểu con số đang đo đại lượng nào, đơn vị ở nguồn, các phép tính đã áp dụng và cách hiển thị cho người xem.

Sau bài này, bạn có thể:

- Phân biệt **đơn vị gốc**, **đơn vị sau truy vấn/biến đổi** và **đơn vị hiển thị** của một field trong Grafana.
- Chọn đúng đơn vị thời gian, dữ liệu, tốc độ, tỷ lệ phần trăm, CPU và số đếm; phân biệt **SI/IEC**, **bit/byte**, **seconds/milliseconds**, **ratio/percent**.
- Viết truy vấn PromQL, LogQL hoặc SQL có ngữ nghĩa đơn vị rõ ràng; tránh cộng, chia hoặc biểu diễn sai bản chất.
- Thiết lập **Standard options → Unit**, **Decimals** và **Field overrides** cho panel; biết khi nào cần phép đổi đơn vị thực sự.
- Thiết kế dashboard/Explore, transformations, links và ngưỡng cảnh báo thống nhất với đơn vị của truy vấn.

> **Nguyên tắc chính:** Đơn vị là thuộc tính của **giá trị được đo và phép tính đã thực hiện**. Tùy chọn **Unit** trong Grafana chủ yếu kiểm soát cách **định dạng/hiển thị** giá trị. Chọn một nhãn đơn vị đẹp mắt không có nghĩa dữ liệu nguồn đã được chuyển đổi đúng.

---

## 1. Ba tầng đơn vị trong pipeline dữ liệu

Xét cùng một phép đo “thời gian xử lý request”:

1. **Đơn vị dữ liệu gốc:** Ứng dụng/exporter công bố giá trị `0.42` có đơn vị **giây**; trong Prometheus tên metric có thể kết thúc bằng `_seconds`.
2. **Đơn vị sau truy vấn:** PromQL trả về `0.42` giây. Nếu truy vấn nhân `1000` thì kết quả là `420` **mili giây**.
3. **Đơn vị hiển thị:** Trong Grafana, cấu hình field Unit là **seconds (s)** khi giá trị trả về là `0.42`; hoặc Unit là **milliseconds (ms)** khi giá trị trả về là `420`.

Grafana có thể **tự chọn tiền tố/định dạng phù hợp khi hiển thị** một đơn vị đã khai báo; chẳng hạn số giây nhỏ có thể được trình bày thành mili giây. Nhưng nếu một field mang số `0.42` giây mà ta ép Unit thành **milliseconds**, Grafana sẽ hiểu số đó là `0.42` mili giây, không tự hiểu rằng nó cần nhân `1000` để sửa ngữ nghĩa nguồn.

```mermaid
flowchart LR
    S["Nguồn phát tín hiệu<br/>0.42 seconds"] --> Q["Query<br/>0.42 seconds"]
    Q --> T["Có đổi đơn vị bằng phép tính?<br/>× 1000 → 420 ms"]
    Q -->|Không đổi giá trị| U1["Grafana Unit: seconds<br/>hiển thị phù hợp với giây"]
    T --> U2["Grafana Unit: milliseconds<br/>hiển thị phù hợp với mili giây"]
    Q -.->|Lỗi: gán nhãn ms cho số s| W["0.42 ms<br/>sai ngữ nghĩa 1000 lần"]
```

### Ba khái niệm cần ghi cạnh metric

| Khái niệm | Câu hỏi | Ví dụ đúng |
| --- | --- | --- |
| **Đại lượng (quantity)** | Đang đo cái gì? | Thời lượng một HTTP request |
| **Đơn vị của giá trị (value unit)** | Số này có nghĩa theo giây, mili giây, byte hay request? | `0.42 s` |
| **Cách trình bày (display formatting)** | Hiện con số và ký hiệu ra sao? | `420 ms` hoặc `0.42 s` |
| **Kiểu phép đo (metric type/semantics)** | Gauge, counter, histogram; số lượng hay tốc độ? | Bucket của histogram độ trễ, từ đó suy ra p95 |
| **Ngữ cảnh thời gian** | Đo tại thời điểm nào, hay trên cửa sổ nào? | p95 của request trong cửa sổ 5 phút |

Một dashboard đáng tin cần biết **cả đại lượng và kiểu phép đo**, không chỉ chọn ký hiệu đơn vị. Ví dụ `http_requests_total` là **counter số request**; `rate(http_requests_total[5m])` là **request/giây**; `increase(http_requests_total[5m])` là **số request tăng trong cửa sổ 5 phút** (ước lượng theo mẫu đã scrape).

## 2. Các họ đơn vị thường gặp trong observability

| Dữ liệu | Đơn vị ở nguồn hoặc sau phép tính | Gợi ý hiển thị Grafana | Lỗi dễ mắc |
| --- | --- | --- | --- |
| Thời lượng/latency | Giây (`s`), mili giây (`ms`), micro giây (`µs`) hoặc nano giây (`ns`) | Chọn đơn vị **khớp số trả về** | Gắn `ms` cho số có đơn vị `s` |
| Bộ nhớ/dung lượng | Byte (`B`) | Byte với SI/IEC tùy định nghĩa | Nhầm `MB` với `MiB` |
| Network traffic counter | Tổng số byte | Tổng byte; sau `rate`: **B/s** | Nhầm `B/s` với `bit/s` |
| HTTP request counter | Số request từ khi process bắt đầu | Số lượng; sau `rate`: **requests/s** | Dùng rate rồi gán unit “requests” |
| Tỷ lệ lỗi | Phân số `0–1` hoặc phần trăm `0–100` | **Percent (0.0–1.0)** hoặc **Percent (0–100)** đúng theo query | Hiển thị `0.05` thành `0.05%` khi thực tế là `5%` |
| CPU thời gian tích lũy | CPU-seconds | Sau `rate`: **CPU cores**; chuẩn hóa mới thành phần trăm | Hiểu `1.5 cores` là `1.5%` |
| Nhiệt độ | °C hoặc °F | Đúng hệ đơn vị và phép chuyển đổi | Đổi nhãn °C thành °F nhưng giữ nguyên số |
| Tiền tệ | VND, USD, EUR, v.v. | Ký hiệu tiền tệ đúng với nguồn | Gắn ký hiệu USD cho dữ liệu VND |
| Log duration field | Ví dụ `duration_ms` | ms nếu parser giữ nguyên; s nếu đã chia 1000 | Thấy field “duration” và tự đoán là seconds |
| Trace duration | Thời lượng suy từ spans theo encoding/schema nguồn | Đơn vị thời gian phù hợp sau khi plugin xử lý | Giả định mọi trường trace là millisecond |

### Một đơn vị không nói lên toàn bộ ý nghĩa

Hai phép đo đều có đơn vị “giây” nhưng khác bản chất:

- `process_cpu_seconds_total`: **tổng thời gian CPU đã tiêu thụ**, là counter; lấy `rate` suy ra số **CPU cores** đang sử dụng trung bình.
- `http_request_duration_seconds_sum`: **tổng thời lượng request**, cũng là counter; chia tốc độ tăng của `_sum` cho tốc độ tăng của `_count` suy ra **thời lượng trung bình trên request**.

Tương tự, `http_request_duration_seconds_bucket` có ranh giới bucket (`le`) đo bằng giây, nhưng **giá trị mẫu `_bucket` là số request tích lũy**, không phải số giây. Hàm `histogram_quantile` mới tạo ra giá trị độ trễ theo đơn vị của ranh giới bucket.

---

## 3. Các phép đổi đơn vị cơ bản và hệ quả trên dashboard

### 3.1. Giây, mili giây, micro giây và nano giây

| Giá trị tương đương | Diễn giải |
| --- | --- |
| `1 s = 1.000 ms` | Giây ↔ mili giây |
| `1 ms = 1.000 µs` | Mili giây ↔ micro giây |
| `1 µs = 1.000 ns` | Micro giây ↔ nano giây |
| `0,42 s = 420 ms` | Một request mất 420 mili giây |
| `750 ms = 0,75 s` | Độ trễ gần một giây |

Khi nguồn đã đo `420` **ms**, truy vấn chia `1000` sẽ tạo `0.42` **s**. Sau đó chỉ chọn **Unit = seconds**. Không vừa chia `1000` trong PromQL vừa thêm phép chia trong transformation, vì sẽ làm giá trị sai thêm 1.000 lần.

### 3.2. Byte, bit; SI và IEC

Đơn vị **bit** viết `b`, còn **byte** viết `B`:

- `1 B = 8 b`.
- `1 kB = 1.000 B`; `1 MB = 1.000.000 B` theo hệ **SI**.
- `1 KiB = 1.024 B`; `1 MiB = 1.048.576 B` theo hệ **IEC**.
- `10 MB/s` và `10 MiB/s` là hai tốc độ khác nhau; `10 MB/s = 80 Mb/s` nếu tính cùng hệ thập phân và không xét overhead.

Đây là một số lỗi dễ gặp khi theo dõi network và disk:

| Giá trị nguồn | Hiểu đúng | Cấu hình / tính toán |
| --- | --- | --- |
| `1048576` bytes | `1 MiB` hoặc khoảng `1.05 MB` | Nếu giữ raw bytes, chọn bộ hiển thị bytes/IEC hoặc bytes/SI theo nhu cầu |
| `12500000` B/s | `12.5 MB/s = 100 Mb/s` | Muốn bit/s, nhân `8` rồi chọn đơn vị bit/s |
| `1073741824` bytes | `1 GiB` hoặc khoảng `1.074 GB` | Chọn đúng cách biểu diễn dung lượng |
| `0.75` GB (decimal) | `750 MB` | Không gắn `GiB` khi nguồn theo SI |

Không nên ghi “MB” một cách tùy tiện trong tiêu đề nếu thực tế đang diễn đạt MiB. Với dashboard đa nhóm, nên thống nhất quy ước SI/IEC và ghi rõ trong mô tả panel.

### 3.3. Ratio và percent: hai thang số khác nhau

Giả sử trong 1.000 request có 50 request thất bại:

```text
error_ratio   = 50 / 1000 = 0.05      (phân số từ 0 đến 1)
error_percent = 0.05 * 100 = 5         (số phần trăm từ 0 đến 100)
```

Hai lựa chọn hiển thị thông dụng của Grafana tương ứng với:

- **Percent (0.0–1.0):** Dùng khi giá trị trả về là `0.05`; màn hình hiển thị khoảng **5%**.
- **Percent (0–100):** Dùng khi giá trị trả về là `5`; màn hình hiển thị **5%**.

Nếu kết quả query là `0.05` mà chọn kiểu phần trăm 0–100, người xem thấy khoảng **0.05%**, thấp hơn thực tế 100 lần. Nếu query đã nhân 100 mà lại chọn percent 0–1, giá trị hiển thị có thể thành **500%**.

**Phân biệt phần trăm với điểm phần trăm:** Tỷ lệ lỗi tăng từ 2% lên 5% là tăng **3 điểm phần trăm**, tương đương tăng tương đối **150%** so với mức ban đầu. Cách nói sai dễ dẫn tới đánh giá nhầm mức độ sự cố.

---

## 4. Bảng “hợp đồng đơn vị” của một metric

Trước khi tạo panel, hãy xem metadata về đại lượng. Một cách thực hành là lập bảng nhỏ:

| Metric / trường | Dạng | Đơn vị trước truy vấn | Phép tính thường dùng | Đơn vị sau truy vấn |
| --- | --- | --- | --- | --- |
| `process_resident_memory_bytes` | Gauge | bytes | Dùng trực tiếp | bytes |
| `http_requests_total` | Counter | requests | `rate(...[5m])` | requests/second |
| `node_network_receive_bytes_total` | Counter | bytes | `rate(...[5m])` | bytes/second |
| `process_cpu_seconds_total` | Counter | CPU-seconds | `rate(...[5m])` | CPU cores |
| `http_request_duration_seconds_sum` | Counter | seconds tích lũy | `rate(_sum) / rate(_count)` cùng phạm vi | seconds/request |
| `http_request_duration_seconds_bucket` | Histogram buckets | **số quan sát**; `le` tính bằng seconds | `histogram_quantile(...)` trên bucket rates | seconds |
| `log.duration_ms` | Trường log số | milliseconds | `avg_over_time(... unwrap ...)` | milliseconds |
| `orders.elapsed_ms` | Cột SQL số | milliseconds | `AVG(...)` hoặc chia `1000` | milliseconds hoặc seconds theo query |

Các tên metric minh họa; hệ thống cụ thể có thể dùng metric conventions khác. Tên có hậu tố `_seconds` hoặc `_bytes` gợi ý đơn vị theo convention của Prometheus, nhưng vẫn phải kiểm tra exporter và tài liệu instrumentation. Đừng suy diễn đơn vị từ tên panel.

### Vì sao phải ghi cả phép tính?

Đơn vị có thể thay đổi theo phép toán:

- `bytes / second = B/s`.
- `CPU-seconds / second = CPU cores`.
- `seconds accumulated / request count = seconds/request`.
- `failed requests / total requests = ratio`; nhân 100 thành percent.
- `requests/second × 60 = requests/minute`.
- `bytes + bytes` có nghĩa, nhưng **bytes + seconds** thì không có ý nghĩa vật lý nếu không định nghĩa một công thức mới.

Một biểu đồ có hai series khác đơn vị vẫn có thể vẽ được, nhưng sự gần nhau về đường biểu diễn **không chứng minh chúng cùng thang đo hay tương quan nhân quả**.

---

## 5. Prometheus/PromQL: giữ đơn vị xuyên suốt truy vấn

### 5.1. Độ trễ p95 từ classic histogram

Giả định ứng dụng expose `http_request_duration_seconds_bucket` là **classic histogram** với label `service`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout-api"
      }[5m]
    )
  )
)
```

**Đơn vị đầu ra: seconds**, vì ranh giới bucket `le` được định nghĩa bằng giây. Nếu query trả về `0.42`:

| Cách làm | Giá trị query | Unit Grafana | Diễn giải |
| --- | --- | --- | --- |
| Giữ nguyên | `0.42` | seconds (s) | Đúng: `0.42 s` hoặc tự định dạng khoảng `420 ms` |
| Đổi bằng phép tính `1000 * histogram_quantile(...)` | `420` | milliseconds (ms) | Đúng: `420 ms` |
| Không đổi query, gắn Unit = milliseconds | `0.42` | milliseconds (ms) | **Sai 1.000 lần** |
| Đã nhân 1000, vẫn khai báo Unit = seconds | `420` | seconds (s) | **Sai 1.000 lần** |

**Không lấy trung bình p95 của từng pod để ra p95 toàn service**. Với classic histogram cần tổng hợp bucket theo `le` và các chiều nhóm mong muốn trước khi gọi `histogram_quantile`. Native histograms dùng cú pháp truy vấn phù hợp riêng.

### 5.2. Request rate và request count

Giả định exporter có counter `http_requests_total`:

```promql
sum(
  rate(http_requests_total{service="checkout-api"}[5m])
)
```

Đầu ra là **requests/second**. Nếu query trả `35`, diễn giải đúng là tốc độ trung bình xấp xỉ **35 request/giây** trong cửa sổ 5 phút, không phải “35 request trong 5 phút”.

Để tính số request **tăng trong 5 phút**:

```promql
sum(
  increase(http_requests_total{service="checkout-api"}[5m])
)
```

Đầu ra là **requests per 5-minute window**; vì Prometheus ước lượng dựa trên các mẫu và xử lý counter reset, `increase` có thể trả giá trị không nguyên. Với một dashboard, nên đặt tên:

- `HTTP request rate (requests/s)` cho `rate`.
- `HTTP requests in trailing 5m` cho `increase`.

Việc chỉ thay đơn vị panel từ “requests/s” sang “requests” **không biến `rate` thành `increase`**.

### 5.3. Tỷ lệ lỗi: ratio hay percent?

Ví dụ truy vấn **tỷ lệ dạng phân số 0–1**:

```promql
sum(
  rate(http_requests_total{
    service="checkout-api", status=~"5.."
  }[5m])
)
/
clamp_min(
  sum(
    rate(http_requests_total{
      service="checkout-api"
    }[5m])
  ),
  1e-9
)
```

Chọn **Unit → Percent (0.0–1.0)**. Dùng `clamp_min` để tránh mẫu số bằng 0 nhưng vẫn cần hiểu rằng dữ liệu **rất ít request** sẽ tạo tỷ lệ dao động mạnh. Tên label `status` là ví dụ, không bảo đảm có ở mọi exporter.

Nếu muốn kết quả dạng **0–100**, viết:

```promql
100 *
sum(rate(http_requests_total{
  service="checkout-api",status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout-api"
  }[5m])),
  1e-9
)
```

Và chọn **Unit → Percent (0–100)**. Trước khi đặt ngưỡng “5%”, hãy thống nhất query đang trả `0.05` hay `5`.

### 5.4. Dung lượng và tốc độ byte

Để vẽ bộ nhớ đang dùng:

```promql
process_resident_memory_bytes{job="checkout-api"}
```

Đơn vị gốc là **bytes**. Giữ nguyên query và chọn một định dạng **bytes** phù hợp trong Grafana (SI/IEC tùy quy ước của dashboard). Không nhân/chia nếu chỉ muốn panel tự hiển thị ở mức KiB, MiB hoặc GiB.

Để vẽ tốc độ nhận dữ liệu:

```promql
sum by (instance) (
  rate(node_network_receive_bytes_total[5m])
)
```

Đơn vị là **B/s**. Nếu muốn **bit/s**, sửa query để nhân `8`:

```promql
8 * sum by (instance) (
  rate(node_network_receive_bytes_total[5m])
)
```

Đơn vị mới là **bit/s**. Chọn đúng định dạng trên panel. Không chỉ chuyển nhãn `B/s` sang `bit/s` mà giữ nguyên giá trị, vì sẽ nhỏ hơn thực tế 8 lần.

### 5.5. CPU: CPU-seconds không đồng nghĩa “phần trăm CPU”

Giả sử `process_cpu_seconds_total` là counter thời gian CPU tích lũy:

```promql
rate(process_cpu_seconds_total{job="checkout-api"}[5m])
```

Kết quả là **CPU-seconds/second ≈ số CPU cores đã sử dụng**. Ví dụ `1.5` có nghĩa là trung bình tiêu thụ năng lực tương đương **1,5 CPU cores**, không phải 1,5%.

Để đổi thành “% của **một core**”, có thể nhân `100` (1,5 cores = 150% một core), nhưng nếu muốn “% tổng CPU capacity được cấp cho container/host” thì cần **mẫu số capacity/quota chính xác**. Tùy môi trường, CPU usage có thể vượt 100% của một core mà hoàn toàn bình thường.

Ví dụ với node exporter, tỷ lệ CPU bận trên mỗi instance (giả sử dữ liệu idle được thu thập đủ cho các CPU cores):

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
```

Kết quả là **0–100%** mức bận trung bình các cores của instance theo cách đo này; chọn **Percent (0–100)**. Không dùng công thức này để suy ra mức sử dụng theo container quota nếu metric và mẫu số khác nhau.

---

## 6. Logs và traces: unit không luôn nằm trong tên metric

### 6.1. Log field có thể chứa millisecond dưới dạng số hoặc chuỗi

Ứng dụng ghi log:

```json
{
  "time": "2026-01-15T09:10:05Z",
  "service": "checkout-api",
  "route": "/checkout",
  "duration_ms": 420,
  "status": 500,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Giá trị `duration_ms = 420` là **mili giây** theo **contract của ứng dụng**. Nếu log chỉ ghi `duration = 420` mà không nêu unit, người điều tra phải kiểm tra instrumentation/schema log; không tự giả định seconds.

Với Loki, LogQL có thể dùng parser JSON và **unwrap** trường số để tổng hợp, ví dụ:

```logql
avg_over_time(
  {service="checkout-api"}
  | json
  | unwrap duration_ms
  | __error__="" [5m]
)
```

Kết quả ở đây là **milliseconds**, vì hàm trung bình giữ nguyên đơn vị của trường được unwrap. Mốc thời gian trên chart đến từ logs theo cấu hình Loki, không phải thời điểm `created_at` của database nghiệp vụ.

Để biểu diễn thành seconds, có thể đổi giá trị bằng phép chia `1000` trong truy vấn (nếu cú pháp biểu thức LogQL/data source hỗ trợ), hoặc dùng phép tính thích hợp trong Grafana. Sau đó phải đổi luôn cách khai báo Unit.

**Lưu ý:** Trường log phải parse được thành số; JSON string chứa hậu tố như `"420ms"` có thể cần tách/parse thêm. Label `service` chỉ tồn tại nếu pipeline Loki đã ánh xạ trường đó thành label; mỗi hệ thống có schema khác nhau.

### 6.2. Tempo spans và trace duration

Dữ liệu trace có timestamp bắt đầu/kết thúc cho spans; encoding gốc và kiểu trường do hệ tracing/OTLP quy định. Grafana Tempo/Explore có thể biểu diễn span duration theo đơn vị thân thiện như ms hoặc s. **Đừng suy ra đơn vị chỉ từ con số hiển thị trong payload hoặc log**; phải kiểm tra chuẩn của trường đó và phép xử lý của plugin/query.

Ví dụ Trace waterfall cho thấy:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
POST /checkout                    0.83 s
  ├─ validate-cart                 30 ms
  ├─ call payments                760 ms
  │   └─ wait-for-connection      700 ms
  └─ serialize-response            10 ms
```

`0.83 s` và `830 ms` là cùng thời lượng. Nếu đem duration trong Tempo so với log `duration_ms` và Prometheus histogram `_seconds`, cần đổi về **cùng đơn vị thực** và cùng phạm vi request, xem trace_id/service/version; một log và một trace không mặc nhiên đại diện cho p95 toàn service.

### 6.3. Sự khác nhau giữa đơn vị nguồn và phép đo khác

- **Log count:** `count_over_time(...[5m])` trả số **dòng log trong khoảng**; không phải logs/second, và không mặc nhiên là số request lỗi.
- **Trace duration:** thời gian của một span hoặc trace; không tự bằng latency HTTP end-to-end nếu tracing chưa phủ hết các bước.
- **Metrics p95:** percentile ước lượng trên phân phối requests của cửa sổ tương ứng; một trace duration đơn lẻ không phải p95.

Các giá trị đều có thể được hiển thị bằng ms hoặc “count”, nhưng **ngữ nghĩa thống kê** rất khác nhau.

---

## 7. SQL và nguồn cloud: hiểu giá trị trước khi chọn Unit

### 7.1. SQL: thời lượng có thể tính theo nhiều đơn vị

Giả sử PostgreSQL reporting database có bảng `request_audit` với `started_at` và `finished_at` kiểu timestamp. Muốn trả **seconds**:

```sql
SELECT
  $__time(started_at),
  EXTRACT(EPOCH FROM (finished_at - started_at)) AS duration_seconds
FROM request_audit
WHERE $__timeFilter(started_at)
  AND finished_at IS NOT NULL
ORDER BY started_at;
```

`EXTRACT(EPOCH FROM interval)` cho số giây. Trong Grafana, đặt **Unit = seconds**. Nếu muốn millisecond, dùng:

```sql
SELECT
  $__time(started_at),
  1000.0 * EXTRACT(EPOCH FROM (finished_at - started_at))
    AS duration_ms
FROM request_audit
WHERE $__timeFilter(started_at)
  AND finished_at IS NOT NULL
ORDER BY started_at;
```

Và đặt **Unit = milliseconds**. Đây là cú pháp minh họa cho **PostgreSQL**, không suy ra mọi SQL data source đều có `EXTRACT(EPOCH...)` hay macro giống nhau.

### 7.2. Epoch seconds và epoch milliseconds

Giả sử một nguồn trả timestamp Unix bằng số nguyên:

- `1700000000` có thể là **epoch seconds**.
- `1700000000000` có thể là **epoch milliseconds**.

Hai số chỉ cùng thời điểm nếu diễn giải bằng đơn vị tương ứng. Việc gán Unit “datetime” vào một field không tự sửa timestamp nguồn bị sai thang 1.000 lần; phải chọn macro/kiểu field và phép đổi epoch phù hợp với plugin.

Nếu SQL table có cột `created_at` hoặc `failed_at`, chọn cột theo **sự kiện muốn đo**. Cùng hiển thị thời gian nhưng “lúc tạo request” và “lúc giao dịch thất bại” là hai đại lượng khác nhau.

### 7.3. Cloud metric có unit và statistic riêng

CloudWatch, Azure Monitor, Google Cloud Monitoring có thể mô tả đơn vị trong metadata của metric, đồng thời cho chọn statistic/aggregation (Sum, Average, Maximum, v.v.) và period/alignment.

Ví dụ:

- CPU utilization có thể là **percent (0–100)** do provider cung cấp.
- Network data có thể là **bytes** theo khoảng thời gian, hoặc **bytes/second**, tùy metric và statistic.
- Một metric về thời gian chờ có thể tính bằng **milliseconds**, **seconds**, hay biểu diễn histogram/distribution.

Không áp dụng máy móc công thức `rate` của Prometheus vào số liệu CloudWatch dạng đã tổng hợp sẵn. Trước khi chuẩn hóa panel, hãy tra **định nghĩa metric, unit, period và statistic** trong nguồn cloud.

---

## 8. Cấu hình Unit, Decimals và Field overrides trên panel Grafana

Trong panel editor của Grafana, thông thường đi tới **Field → Standard options → Unit**. Vị trí/nội dung menu có thể thay đổi theo loại visualization, plugin và phiên bản Grafana.

### 8.1. Cách cấu hình đúng

1. Mở panel và kiểm tra **data source/query**, ví dụ Prometheus trả `0.42` giây.
2. Trong **Explore** hoặc panel Query inspector, xem giá trị trả về và suy ra unit dựa vào metric/biểu thức, không dựa trên nhãn đã đặt.
3. Ở **Standard options → Unit**, chọn **seconds (s)** vì field đang chứa giây.
4. Ở **Decimals**, chọn số chữ số thập phân để đọc thuận tiện; với các đơn vị hỗ trợ, Grafana có thể tự chọn tiền tố hiển thị.
5. Đặt **Title, description, legend** thể hiện đại lượng/cửa sổ: ví dụ `p95 HTTP latency — checkout-api (5m)`.
6. Nếu nhiều fields trong một panel có unit khác nhau, dùng **Overrides** để chọn đúng field rồi gán Unit cho từng field.

**Decimals chỉ ảnh hưởng định dạng số hiển thị**, không nâng độ chính xác của phép đo và không tạo thêm mẫu. Panel hiện `0.00` có thể do làm tròn, trong khi dữ liệu thực là `0.004`; cần tăng decimals hoặc chọn đơn vị hợp lý khi kiểm tra một metric nhỏ.

### 8.2. Khi một panel có nhiều series

Một số cách tổ chức phù hợp:

| Tình huống | Cách hiển thị hợp lý | Tránh |
| --- | --- | --- |
| p50, p95, p99 latency đều trả seconds | Một panel, cùng Unit = seconds | Một series gắn ms, một series gắn s khi chưa đổi giá trị |
| Memory used và memory limit đều bytes | Một panel, cùng Unit = bytes/IEC | Một field đã chia 1024², field kia raw bytes nhưng cùng “MiB” |
| CPU cores và CPU utilization percent | Hai panels, hoặc overrides + trục có nhãn rõ | Dùng một trục y chung như thể hai series cùng đơn vị |
| HTTP requests/s và error ratio | Hai panels, hoặc tách trục/field rõ ràng | Thống nhất Unit cho cả panel gây nhầm tốc độ với % |
| Byte/s và bit/s | Đổi về cùng đơn vị bằng phép tính có chủ đích | Đặt cùng nhãn B/s cho hai nguồn không đồng nhất |

**Field overrides** có thể đặt unit, decimals, min/max, thresholds cho từng field hoặc tập field phù hợp. Cần kiểm tra sau khi đổi alias/series name: rule override dựa trên tên field có thể không áp dụng nữa khi tên đổi. Một series mới không khớp override có thể quay về unit mặc định và hiển thị sai.

### 8.3. Transformation có thay đổi đơn vị gốc không?

Grafana có các **transformations** như Add field from calculation, Organize fields hoặc Reduce để xử lý data frames phục vụ hiển thị. Nếu dùng Add field from calculation nhân `1000` để tạo `duration_ms` thì **giá trị field mới đã đổi** từ seconds sang milliseconds; phải gán unit cho **field mới**, tránh dùng lại field seconds với nhãn ms.

Cần phân biệt:

- **Unit/Decimals/Display name:** Chủ yếu thay đổi **cách đọc** kết quả.
- **Query calculation/transformation:** Có thể thay đổi **giá trị số** và đơn vị toán học.
- **Định dạng legend hay rename field:** Không chứng minh dữ liệu đã được chuyển đổi.
- **Dashboard provisioning:** Lưu định nghĩa panel, unit và override để các môi trường dùng nhất quán; không thay đổi dữ liệu trong backend.

Nếu alert rule được đánh giá tại backend hoặc trong Grafana Alerting, hãy kiểm tra **biểu thức và ngưỡng trong chính rule**. Unit/Decimals của panel thường **không chuyển đổi giá trị mà alert evaluator so sánh**. Không lấy ngưỡng nhìn trên chart làm bằng chứng rule dùng cùng đơn vị.

---

## 9. Ngưỡng, trục, tooltip và liên kết tín hiệu

### 9.1. Threshold luôn phải có đơn vị ngầm định rõ ràng

Giả sử SLO quy định p95 latency dưới **500 ms**:

| Kết quả query | Đơn vị của field | Threshold số cần đặt | Ý nghĩa |
| --- | --- | --- | --- |
| `0.42` | seconds | `0.5` | 0,5 s = 500 ms |
| `420` | milliseconds | `500` | 500 ms |
| `0.42` | seconds nhưng đặt threshold `500` | `500` | **Sai:** tương đương 500 s |
| `420` | milliseconds nhưng đặt threshold `0.5` | `0.5` | **Sai:** 0,5 ms |

Thresholds của panel áp dụng lên giá trị field theo biểu thức/transformation của panel. Các rule alert có thể có query/expressions riêng; phải kiểm tra riêng các ngưỡng đó.

### 9.2. Trục y và tooltip dễ khiến người xem hiểu sai

- **Trục y** cần đơn vị và phạm vi: nếu panel biểu diễn error rate %, đừng để tooltip “0.05” rồi tiêu đề “5%” mà không giải thích.
- **Min/Max** có thể giúp so sánh nhất quán nhưng đừng cắt trục gây ấn tượng khác thường mà không thể hiện rõ.
- **Decimals quá ít** có thể làm số nhỏ thành 0; quá nhiều làm rối.
- **Legend** nên nêu entity và đơn vị/cửa sổ khi panel có nhiều chuỗi.
- **Unit tự scale** giúp đọc thuận tiện, nhưng người học phải biết số nền đang được hiểu theo unit nào.

### 9.3. Liên kết metric, log và trace phải giữ cả ngữ cảnh

Một data link từ latency panel sang Explore Loki/Tempo nên truyền **time range, service, environment hoặc trace ID** phù hợp. Link không tự chuyển đổi duration của log thành duration của histogram và không bảo đảm cùng tập requests.

Ví dụ điều tra:

1. Panel Prometheus p95 trả `0.82 s`, Grafana hiển thị tương đương khoảng `820 ms`.
2. Log trong Loki có `duration_ms = 900` cho một request lỗi.
3. Tempo cho thấy span chờ connection `0.75 s` cho cùng trace.
4. Người điều tra đổi về cùng hệ đơn vị để so sánh **820 ms, 900 ms, 750 ms**, rồi lưu ý rằng **p95 là thống kê tập request**, còn log/trace là một request cụ thể.

Không thể kết luận chênh lệch 80 ms giữa log và p95 là overhead của Grafana: hai số không đo cùng tập dữ liệu.

---

## 10. Tình huống thực hành: dashboard báo độ trễ “nhỏ bất thường”

### Bối cảnh

Hệ thống `checkout-api` tăng tỷ lệ timeout. Người trực ca thấy trên dashboard:

| Panel | Con số đang hiện | Data source | Giá trị thực trả về |
| --- | --- | --- | --- |
| HTTP p95 latency | `0.85 ms` | Prometheus | `0.85` từ histogram `_seconds_bucket` |
| Error ratio | `0.04%` | Prometheus | `0.04` từ số errors chia total requests |
| Network receive rate | `20 b/s` | Prometheus | `20` từ `rate(..._bytes_total[5m])` |
| Log average duration | `850 s` | Loki | `850` từ `duration_ms` |
| Failed requests alert threshold | `500` | Rule query p95 seconds | `500` trong rule không có conversion |

Chỉ nhìn dashboard, có thể kết luận dịch vụ nhanh, ít lỗi. Nhưng **cả năm chỗ đều sai hoặc thiếu đơn vị**:

1. p95 đúng là **0,85 s = 850 ms**, không phải 0,85 ms.
2. Error ratio `0.04` tương đương **4%**, không phải 0,04%.
3. Network result `20` từ counter bytes/second là **20 B/s**, tương đương 160 bit/s.
4. Trường log `850` đã là **850 ms**, không phải 850 s.
5. Nếu ngưỡng cảnh báo p95 là **500 ms**, rule query dùng seconds phải so với `0.5`, không phải `500`.

### Quy trình sửa

**Bước 1 — Kiểm tra đơn vị gốc.** Trong Explore hoặc Query inspector, xem truy vấn thực và metric/field name; đọc schema instrumentation, log field và dạng histogram. Ghi `seconds`, `fraction`, `B/s`, `milliseconds` vào bảng đơn vị.

**Bước 2 — Xác định có phép đổi số nào chưa.** Nếu PromQL đã nhân `1000` thì kết quả là ms; nếu giữ raw `0.85` thì đơn vị là s. Kiểm tra cả transformations trong panel để tránh đổi hai lần.

**Bước 3 — Sửa Grafana Standard options.** Chọn Unit seconds cho p95 raw; Percent (0.0–1.0) cho ratio; bytes/sec cho network; milliseconds cho log duration. Dùng field overrides nếu nhiều series chung panel.

**Bước 4 — Sửa ngưỡng.** Với query p95 seconds, đặt threshold số `0.5`; với query millis, đặt `500`. Kiểm tra riêng alert rule và panel, không mặc định chúng dùng chung phép tính.

**Bước 5 — Xác nhận sau khi sửa.** So sánh các giá trị mẫu đã biết với số hiển thị, tooltip và rule evaluation. Từ đó mới điều tra nguyên nhân timeout qua logs/traces. Nếu dashboard được provision, cập nhật định nghĩa nguồn để tránh lần triển khai sau khôi phục cấu hình sai.

### Một ví dụ so sánh trước/sau

| Đại lượng | Trước khi chuẩn hóa | Sau khi chuẩn hóa | Ý nghĩa |
| --- | --- | --- | --- |
| p95 latency | `0.85 ms` | **850 ms** | Hệ thống đang gần hoặc vượt ngưỡng |
| Error rate | `0.04%` | **4%** | Mức lỗi đáng chú ý |
| Network | `20 b/s` | **20 B/s = 160 b/s** | Chỉ là phép đổi đơn vị, không đổi dữ liệu |
| Log duration | `850 s` | **850 ms** | Phù hợp mức request latency mẫu |
| Alert p95 > 500 ms | So với `500` giây | So với **0.5 giây** | Cảnh báo đúng cùng thang đo |

Các con số chỉ nhằm minh họa lỗi đơn vị. Việc sửa cách hiển thị **không tự sửa sự cố hệ thống**; nó giúp người vận hành đánh giá tình trạng đúng.

---

## 11. Checklist thiết kế “unit-safe” cho dashboard

Trước khi chia sẻ hoặc provision một dashboard:

- [ ] Mỗi metric/trường có mô tả **đại lượng, đơn vị nguồn, kiểu dữ liệu** và khoảng đo.
- [ ] Với counter, đã xác định cần **total**, `rate` hay `increase`; unit sau phép tính phù hợp.
- [ ] Với histogram, đã xác định **đơn vị của bucket boundary** và của output sau `histogram_quantile`.
- [ ] Đã phân biệt **seconds/ms/µs/ns**, **B/b**, **SI/IEC** và **fraction/percent**.
- [ ] Truy vấn và transformations đổi đơn vị **có chủ đích, đúng một lần**.
- [ ] Standard options Unit và field overrides khớp đơn vị của **số trả về**.
- [ ] Titles, legends, axes và tooltips mô tả đúng **đơn vị, cửa sổ thời gian và phạm vi**.
- [ ] Ngưỡng panel và alert rules dùng số có **đơn vị phù hợp với query tại nơi đánh giá**.
- [ ] Đã thử một vài **giá trị mẫu biết trước** để phát hiện sai hệ số 8, 100, 1000 và 1024.
- [ ] Khi liên kết Prometheus/Loki/Tempo/SQL/cloud, đã đối chiếu **đơn vị, mốc thời gian, nhóm dữ liệu và ý nghĩa phép đo**.
- [ ] Nếu dashboard dùng provisioning, định nghĩa Unit, overrides và thresholds được quản lý thống nhất.

### Những câu nói cần sửa trước khi công bố

| Câu nói thiếu chính xác | Cách nói có thể kiểm chứng |
| --- | --- |
| “Memory là 512M.” | “Memory resident = 512 MiB (nguồn bytes, hiển thị IEC).” |
| “CPU = 1,5%.” | “Quy đổi từ CPU-seconds cho thấy process sử dụng trung bình 1,5 CPU cores.” |
| “Lỗi là 0,05.” | “Error ratio = 0,05, tương đương 5% requests trong 5 phút.” |
| “Latency là 420.” | “HTTP p95 latency = 420 ms trên cửa sổ 5 phút.” |
| “Traffic là 10 mega.” | “Receive throughput = 10 MB/s (SI), tương đương 80 Mb/s.” |

---

## 12. Bài tập và đáp án

### Bài 1 — Seconds hay milliseconds?

PromQL trả `0.275` từ `histogram_quantile` trên `http_request_duration_seconds_bucket`. Người vận hành đặt Grafana Unit thành milliseconds.

**Câu hỏi:** (a) Giá trị gốc có đơn vị gì? (b) Độ trễ đúng theo ms? (c) Có hai cách cấu hình panel đúng nào?

### Bài 2 — Hai loại percent

Panel A trả `0.08` từ `failed/total`. Panel B trả `8` sau khi nhân 100. Hãy chọn **Percent (0.0–1.0)** hoặc **Percent (0–100)** cho từng panel và cho biết người dùng nên thấy bao nhiêu phần trăm.

### Bài 3 — Tốc độ mạng

Một query PromQL `rate(node_network_receive_bytes_total[5m])` trả `1,250,000`. Hãy diễn giải theo **B/s**, **MB/s (SI)** và **Mb/s (SI)**. Có được đặt Unit bit/s cho query ban đầu mà không đổi giá trị không?

### Bài 4 — Counter, rate, increase

`http_requests_total` tăng khoảng 3.000 requests trong 5 phút; tốc độ trung bình tương đối ổn định. (a) `rate(...[5m])` có giá trị xấp xỉ bao nhiêu và đơn vị gì? (b) `increase(...[5m])` có giá trị xấp xỉ bao nhiêu và đơn vị gì?

### Bài 5 — CPU và alerts

`rate(process_cpu_seconds_total[5m]) = 1.2`. Người trực ca báo “CPU 1,2%” và một alert so sánh giá trị này với `80` vì ngưỡng thiết kế là “CPU 80%”. Hãy chỉ ra sai sót và dữ liệu còn cần để tính phần trăm capacity.

### Bài 6 — Debug nhiều nguồn

Prometheus báo request duration `0.9` từ metric seconds; Loki log `duration_ms=900`; Tempo trace có span `0.65 s`. Liệu số liệu mâu thuẫn? Có thể dùng cả ba số để khẳng định một request có p95 900 ms không?

### Đáp án gợi ý

1. (a) **seconds**; (b) `275 ms`; (c) giữ `0.275` + Unit seconds, hoặc nhân `1000` trong query/transformation thành `275` rồi dùng Unit milliseconds.
2. A dùng **Percent (0.0–1.0)**; B dùng **Percent (0–100)**. Cả hai hiển thị **8%**.
3. `1,250,000 B/s = 1.25 MB/s = 10 Mb/s` (SI). Muốn bit/s phải **nhân 8**, sau đó chọn Unit bit/s; chỉ đổi nhãn là sai.
4. (a) `3000 / 300 = 10 requests/s`; (b) khoảng `3000 requests trong cửa sổ 5 phút`. Kết quả thực tế là ước lượng theo samples, counter resets và cửa sổ.
5. `1.2` nghĩa là **1,2 CPU cores** theo trung bình; không phải 1,2%. Để tính “80% capacity” cần biết capacity/quota hoặc số cores định nghĩa làm mẫu số, dùng công thức nhất quán. Nếu so sánh query tính cores thì ngưỡng phải theo **cores**, hoặc phải chuẩn hóa sang phần trăm trước.
6. `0.9 s = 900 ms` và log `900 ms` có thể tương thích; span `650 ms` chỉ mô tả một phần thời gian của request. **p95 là thống kê trên tập requests**, không phải thuộc tính của một request đơn lẻ. Cần cùng trace ID/phạm vi và đơn vị để so sánh đúng.

---

## 13. Ghi nhớ và tài liệu tham khảo

Trong Grafana, **giá trị nguồn → truy vấn → phép biến đổi → định dạng hiển thị** là bốn bước cần xem riêng. Prometheus, Loki, Tempo, SQL và cloud providers có các chuẩn đơn vị khác nhau; một dashboard chỉ đáng tin khi mọi phép đổi và ngưỡng khớp đơn vị thực của số liệu. Đọc hiểu đơn vị tốt giúp phân tích sự cố, thiết kế panels, dựng variables và correlations, lập cảnh báo và provision dashboard chính xác.

Tài liệu chính thức có thể tham khảo:

- [Grafana — Configure standard options (Unit, Decimals)](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Data sources](https://grafana.com/docs/grafana/latest/datasources/)
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
