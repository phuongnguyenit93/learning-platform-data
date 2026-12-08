# Cấu hình đơn vị, số chữ số và tên hiển thị qua Standard options

## Mục tiêu bài học

Một dashboard Grafana hiển thị ba số trong cùng một hàng: **`0.042`**, **`8493200`** và **`0.3567`**. Người trực ca không biết số nào là tỷ lệ lỗi, số nào là dung lượng, số nào là độ trễ. Sau khi người thiết kế chọn nhầm **Unit = milliseconds** cho một field chứa **seconds**, dashboard còn có thể báo sai mức độ nghiêm trọng của sự cố dù truy vấn vẫn chạy thành công.

Trong Grafana, nhóm cấu hình **Standard options** giúp quy định cách một **field** được hiển thị: chọn **Unit** (đơn vị), **Decimals** (số chữ số thập phân), **Display name** (tên hiển thị) và một số thiết lập chung khác. Ba tùy chọn đầu là nền tảng để người xem hiểu con số nhanh, chính xác và nhất quán giữa các panels.

Bài thuộc chương **Tùy biến trường** của module `OBSERVABILITY_VISUALIZATION_GRAFANA`: thiết kế dashboards truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để hỗ trợ điều tra sự cố hệ thống.

Sau bài này, bạn có thể:

1. Phân biệt **giá trị dữ liệu gốc**, **giá trị sau query/transformation** và **cách định dạng hiển thị** trong Grafana.
2. Cấu hình chính xác **Unit, Decimals, Display name** trong **Field → Standard options** cho các kiểu panel được hỗ trợ.
3. Chọn đúng họ đơn vị cho **duration, byte, bit, throughput, percent, count, CPU, timestamps** và biết khi nào phải chuyển đổi giá trị trong query.
4. Tránh hiểu sai do **làm tròn số**, nhãn không rõ nghĩa, nhãn động bị trùng hoặc field overrides áp vào nhầm chuỗi.
5. Dùng **Field overrides** để hiển thị nhiều fields với tên/đơn vị/độ chính xác khác nhau trong cùng một panel.
6. Kiểm tra kết quả bằng **Explore, Inspect → Data và Query inspector**, hiểu rằng định dạng của panel không thay dữ liệu backend và không tự thay đổi ngưỡng của alert rule.
7. Xây dựng quy ước định dạng và lưu cấu hình qua dashboard provisioning để dễ bảo trì.

> **Nguyên tắc xuyên suốt:** **Đúng đơn vị trước, rồi mới đẹp mắt.** Standard options chủ yếu quyết định cách Grafana **diễn đạt giá trị đang có**, không phải công cụ chữa lỗi truy vấn, sửa lỗi instrumentation hay tạo độ chính xác mới cho dữ liệu.

---

## 1. Standard options nằm ở đâu trong luồng dữ liệu?

Một giá trị có thể đi qua nhiều lớp trước khi xuất hiện trên màn hình:

```mermaid
flowchart LR
  A["Ứng dụng / exporter<br/>http_latency = 0.42 s"] --> B["Data source<br/>Prometheus / Loki / Tempo / SQL"]
  B --> C["Query<br/>trả về 0.42"]
  C --> D["Transformations<br/>tùy chọn"]
  D --> E["Field data frame<br/>Value = 0.42"]
  E --> F["Standard options<br/>Unit / Decimals / Display name"]
  F --> G["Panel<br/>ví dụ: p95 latency = 420 ms"]
  E -.-> H["Inspect Data / Query inspector<br/>đối chiếu giá trị thực"]
```

Ví dụ một exporter cung cấp độ trễ `0.42` **giây**:

- Nguồn đo `0.42 seconds`.
- PromQL có thể trả nguyên `0.42`.
- Field trong Grafana chứa giá trị số `0.42`.
- Chọn **Unit = seconds** để Grafana định dạng thời lượng hợp lệ; tùy cách hiển thị, hệ thống có thể dùng tiền tố thích hợp để biểu diễn như **420 ms**.
- Nếu người thiết kế chỉ chọn **Unit = milliseconds** khi field vẫn chứa `0.42` **giây**, Grafana sẽ hiểu **0.42 milliseconds** và gây sai nghĩa một hệ số 1.000.

Nếu muốn query trả `420` **milliseconds**, phải thực hiện phép đổi **`0.42 × 1000`** ở query hoặc transformation rồi mới chọn Unit milliseconds cho field mới.

### 1.1. Cần phân biệt ba câu hỏi

| Câu hỏi | Ví dụ | Được quyết định chủ yếu ở đâu? |
| --- | --- | --- |
| **Đang đo gì?** | Thời lượng HTTP request | Instrumentation/schema và truy vấn |
| **Số trả về mang đơn vị gì?** | `0.42 seconds` | Instrumentation, toán tử/hàm query và transformations |
| **Người dùng sẽ đọc số thế nào?** | `420 ms`, nhãn “p95 checkout” | Standard options, overrides và visualization |

Chọn tên hiển thị “Thời gian phản hồi” **không tự biến một counter thành thời lượng**. Chọn Unit percent **không tự sửa mẫu số** của tỷ lệ lỗi. Đặt Decimals bằng 0 **không biến số thập phân thành số đếm chính xác**.

### 1.2. Field là gì?

Grafana thường tổ chức kết quả thành **data frames**, mỗi frame chứa các **fields** (ví dụ `Time`, `Value`, `service`, `region`). Field có thể mang type, labels, metadata và giá trị.

Ví dụ:

| Time | Value | Label service |
| --- | ---: | --- |
| 10:00 | 0.20 | checkout-api |
| 10:01 | 0.42 | checkout-api |
| 10:02 | 0.50 | checkout-api |

Một Time series panel có thể dùng field `Time` làm trục X và field `Value` làm trục Y. Khi có nhiều series với labels khác nhau, một panel có thể có nhiều fields hoặc frames cần đặt tên và định dạng khác nhau.

**Standard options** có thể là cấu hình mặc định cho nhiều fields của panel; **Field overrides** cho phép thay đổi lựa chọn theo field cụ thể. Khả năng áp dụng từng thuộc tính khác nhau theo loại visualization và phiên bản Grafana.

---

## 2. Tìm Standard options trong giao diện Grafana

Quy trình thường gặp:

1. Mở dashboard có panel cần sửa.
2. Mở menu của panel rồi chọn **Edit** hoặc thao tác chỉnh sửa tương đương.
3. Xác nhận data source, query và dữ liệu trả về. Nếu panel không có dữ liệu, ưu tiên giải quyết query trước.
4. Trong vùng cấu hình bên phải của panel editor, tìm nhóm **Field → Standard options** hoặc mục **Standard options** theo phiên bản.
5. Mở lần lượt **Unit**, **Decimals**, **Display name**.
6. Quan sát **preview** của panel, kiểm tra cả value, legend, tooltip, table cell và cách hiển thị trên các kích thước panel.
7. Nếu nhiều fields cần quy tắc khác nhau, dùng **Overrides** thay vì đặt một cấu hình chung sai cho tất cả.
8. Lưu panel/dashboard theo quyền được cấp, sau đó xác minh lại ở dashboard thật.

Trong một số giao diện, vị trí nhóm **Field** hoặc tùy chọn liên quan khác đi giữa Stat, Time series, Table, Bar gauge và các plugin visualization. Không nên ghi nhớ một đường click duy nhất như quy luật bất biến.

### Các lựa chọn chung cần nhận diện

| Standard option thường gặp | Vai trò | Điều cần lưu ý |
| --- | --- | --- |
| **Unit** | Định dạng số và hậu tố/tiền tố đơn vị | Phải tương thích với đơn vị thực của field |
| **Decimals** | Số chữ số sau dấu thập phân khi trình bày | Không đổi dữ liệu gốc hay độ chính xác của sensor |
| **Display name** | Tên field/series được hiển thị | Không nhất thiết đổi tên metric tại nguồn |
| **No value** | Chuỗi thay thế khi field thiếu giá trị trong ngữ cảnh được hỗ trợ | Không đồng nghĩa tự xử lý mọi tình huống query No data |
| **Min / Max** | Giới hạn hiển thị của trường/trục hoặc visualization hỗ trợ | Có thể che phần vượt trục; không lọc raw samples |
| **Field min/max** nếu có | Cho phép tính min/max theo field thay vì chung | Cần kiểm tra khi so nhiều series |
| **Color scheme** nếu có | Cách chọn màu cho field/giá trị | Không thay alert rule hoặc ngữ nghĩa dữ liệu |

Bài tập trung vào **Unit, Decimals và Display name**, nhưng cần nhận ra những thuộc tính liên quan để không nhầm chúng với phép tính hoặc cảnh báo.

---

## 3. Unit: chọn đơn vị đúng với giá trị được truy vấn

### 3.1. Unit là lớp định dạng, không phải hợp đồng đo đạc

Grafana có bộ định dạng đơn vị cho duration, dữ liệu, percent, tốc độ, thời gian, tiền tệ và nhiều loại khác. Khi chọn một Unit, Grafana có thể định dạng giá trị bằng tiền tố tương ứng hoặc quy tắc biểu diễn thích hợp.

Tuy nhiên, **Grafana không thể đoán exporter đã dùng đơn vị nào chỉ từ con số**. Nếu query trả `500`, đó có thể là:

- `500 seconds`;
- `500 milliseconds`;
- `500 bytes`;
- `500 requests/s`;
- `500 HTTP requests`;
- hoặc một mã trạng thái.

Cần kiểm tra tên metric, tài liệu instrumentation, query expressions, field type và schema nguồn để chọn đúng.

### 3.2. Bảng đơn vị observability thường gặp

| Đại lượng | Giá trị field trả về | Unit nên chọn | Lỗi phổ biến |
| --- | --- | --- | --- |
| Duration Prometheus có suffix `_seconds` | `0.42` seconds | **seconds (s)** | Gắn milliseconds khi chưa nhân 1000 |
| Duration từ log field `duration_ms` | `420` milliseconds | **milliseconds (ms)** | Gắn seconds vì nhầm loại field |
| Resident memory `_bytes` | `1048576` bytes | **bytes**, SI/IEC theo quy ước | Ghi MB khi muốn MiB |
| Network receive rate từ `rate(..._bytes_total)` | `1250000` B/s | **bytes/sec** | Gắn bits/sec khi chưa nhân 8 |
| Request counter tăng trong cửa sổ | `2500` requests | **count / requests** | Gắn requests/s khi dùng `increase` |
| Request rate từ `rate(..._total)` | `35` requests/s | **requests/sec** hoặc rate unit tương ứng | Gắn “35 requests” |
| Error ratio tính lỗi/tổng | `0.038` fraction | **Percent (0.0–1.0)** | Chọn percent 0–100 |
| Error ratio đã nhân 100 | `3.8` phần trăm | **Percent (0–100)** | Chọn percent 0–1, hiện ~380% |
| CPU consumption qua `rate(process_cpu_seconds_total)` | `1.2` CPU cores | **cores / none** kèm nhãn rõ | Hiểu là 1.2% CPU |
| Queue depth gauge | `52` items | **none/count** hoặc suffix rõ | Gắn requests/sec |
| Timestamp | Giá trị time theo schema | **Date & time** hoặc field time chuyên dụng | Nhầm epoch seconds với milliseconds |

**Lưu ý:** Tên Unit cụ thể trong menu có thể khác giữa Grafana versions. Đối chiếu ý nghĩa của đơn vị đã chọn với số thực ở preview, không chỉ dựa vào tên gần giống.

### 3.3. Giây, mili giây và micro giây

Các quan hệ cơ bản:

```text
1 second      = 1,000 milliseconds
1 millisecond = 1,000 microseconds
1 microsecond = 1,000 nanoseconds

0.42 seconds  = 420 milliseconds
420 ms        = 0.42 seconds
```

Ví dụ PromQL tính p95 từ classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
```

Với histogram `_seconds_bucket` theo Prometheus convention, **output là giây**, vì ranh giới bucket `le` là thời lượng tính bằng giây. Nếu kết quả `0.42`, chọn Unit **seconds**. Nếu muốn field thực mang **milliseconds**, dùng phép nhân:

```promql
1000 *
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
```

Query thứ hai cho khoảng `420`; lúc này Unit **milliseconds** là phù hợp.

**Không thực hiện cả phép nhân 1000 trong query lẫn phép nhân 1000 ở transformation** nếu chỉ muốn đổi seconds → milliseconds. Mọi phép đổi phải có đúng một nguồn chịu trách nhiệm, được ghi trong query/description.

### 3.4. Byte, bit, SI và IEC

Một byte có **8 bits**:

- `1 B = 8 b`.
- `1 kB = 1,000 B`; `1 MB = 1,000,000 B` theo hệ **SI**.
- `1 KiB = 1,024 B`; `1 MiB = 1,048,576 B` theo hệ **IEC**.

Ví dụ:

| Giá trị raw | Theo SI | Theo IEC | Ý nghĩa |
| ---: | --- | --- | --- |
| `1,048,576 B` | ≈1.049 MB | 1 MiB | Một lượng bytes duy nhất, hai kiểu scale |
| `1,000,000 B` | 1 MB | ≈0.954 MiB | Không nên gọi đồng thời 1 MB và 1 MiB |
| `1,250,000 B/s` | 1.25 MB/s | ≈1.192 MiB/s | Tốc độ bytes/giây |
| `1,250,000 B/s × 8` | 10 Mb/s | — | Đổi sang bits/sec bằng phép tính |

Nếu metrics network đã là `bytes/sec`, **chọn bit/sec trong Unit không tự áp hệ số 8 theo ý đồ đo lường của bạn**. Muốn đổi ngữ nghĩa đầu ra, kiểm tra phép đổi tại query/transformation, rồi dùng Unit phù hợp.

Grafana có thể tự scale số lớn thành kB, MB, KiB hoặc MiB theo loại Unit đã chọn. Hãy thống nhất SI/IEC giữa panels trong một dashboard, ghi rõ quy ước nếu số liệu dùng để so sánh capacity hoặc chi phí.

### 3.5. Percent: phân biệt fraction 0–1 và percent 0–100

Giả sử có 38 request lỗi trong 1,000 request:

```text
error_ratio    = 38 / 1000 = 0.038
error_percent  = error_ratio * 100 = 3.8 (%)
```

Cấu hình:

| Query trả | Nghĩa raw | Unit Grafana | Người xem nên đọc |
| ---: | --- | --- | --- |
| `0.038` | Fraction 0–1 | **Percent (0.0–1.0)** | **3.8%** |
| `3.8` | Number 0–100 | **Percent (0–100)** | **3.8%** |
| `0.038` | Fraction 0–1 | Percent (0–100) | **0.038%: sai 100 lần** |
| `3.8` | Number 0–100 | Percent (0.0–1.0) | **380%: sai 100 lần** |

Đây là lỗi nguy hiểm trong dashboard SLO vì dễ làm incident trông nghiêm trọng hơn hoặc nhẹ hơn thực tế.

Ví dụ query trả **fraction**:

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

Chọn **Percent (0.0–1.0)**. Nếu thêm `100 *` ở đầu toàn bộ biểu thức, đổi Unit sang **Percent (0–100)** và điều chỉnh thresholds tương ứng.

Đừng gọi `0.038` là “3,8%” khi chưa biết đó thực sự là **tỷ lệ số lỗi/tổng**; một giá trị dạng fraction khác có thể biểu diễn CPU fraction, cache hit ratio hoặc xác suất theo công thức khác.

### 3.6. Thời gian theo timestamp không giống duration

Hai trường đều dùng từ “time” nhưng ý nghĩa khác:

- `created_at`, `Time`, `timestamp`: **mốc thời gian**.
- `duration_ms`, `latency_seconds`, `elapsed`: **khoảng thời gian**.

Đừng đặt Unit “date & time” cho độ trễ `420ms`. Ngược lại, đừng gán Unit seconds cho một cột epoch timestamp mà không kiểm tra schema:

- `1700000000` có thể là **epoch seconds**.
- `1700000000000` có thể là **epoch milliseconds**.

Chỉ định field time và chuyển đổi đúng epoch unit ở query/data source khi cần; việc đổi Unit không chắc sửa được timestamp đã parse sai.

---

## 4. Decimals: số chữ số sau dấu thập phân

**Decimals** điều khiển cách Grafana trình bày phần thập phân của giá trị, ví dụ:

| Raw value | Decimals | Cách hiển thị minh họa |
| ---: | ---: | --- |
| `3.14159` | 0 | `3` |
| `3.14159` | 1 | `3.1` |
| `3.14159` | 2 | `3.14` |
| `0.0048` | 2 | `0.00` |
| `0.0048` | 4 | `0.0048` |
| `38.276` | 1 | `38.3` |

Bảng giả định format số thông thường với quy tắc làm tròn quen thuộc. **Dấu phân cách hàng nghìn và thập phân** có thể thay đổi theo locale/cấu hình trình bày; giá trị raw không đổi.

### 4.1. Làm tròn không tạo độ chính xác

Nếu sensor đo nhiệt độ với sai số ±0.5 °C, đặt Decimals = 6 không làm cảm biến chính xác đến micro-degree. Nếu query chỉ có mẫu mỗi 60 giây, Decimals = 3 cũng không bổ sung các quan sát bị thiếu.

Với error ratio nhỏ, Decimals quá ít có thể đặc biệt nguy hiểm:

| Raw fraction | Unit | Decimals | Cách đọc gợi ý |
| ---: | --- | --- | --- |
| `0.00048` | Percent (0.0–1.0) | 0 | Gần `0%`, che đi lỗi đang có |
| `0.00048` | Percent (0.0–1.0) | 2 | Khoảng `0.05%` |
| `0.042` | Percent (0.0–1.0) | 1 | `4.2%` |

**Không dùng “0.0%” trên panel làm bằng chứng rằng thực sự không có lỗi.** Xem raw values, độ chính xác cần thiết và cửa sổ quan sát.

### 4.2. Chọn số chữ số theo đại lượng

| Loại field | Gợi ý khởi đầu | Lưu ý |
| --- | --- | --- |
| Số workers/requests đã đếm chính xác | 0 | Nếu `increase`/rate trả số lẻ do ước lượng, không vội coi raw là integer |
| CPU utilization percent | 1 hoặc 2 | Cần đủ để phát hiện biến động quan trọng |
| Error ratio percent | 1–3 tùy mức lỗi/SLO | Mức rất nhỏ cần nhiều chữ số hơn |
| Latency hiển thị ở ms | 0–2 tùy thang đo | p99 vài micro giây có thể cần scale unit khác |
| Memory bytes hiển thị MiB/GiB | 1–2 | Tùy mức cần so capacity |
| Throughput MB/s | 1–2 | Tránh đọc sai vì hiển thị quá ít chữ số |
| Tỷ lệ phần trăm nhỏ hơn 0.01% | Cần thêm digits hoặc đổi cách trình bày | Đừng ép thành 0% |

Đây là **gợi ý thiết kế**, không phải quy tắc bắt buộc. Với một dashboard có ngưỡng **4.95%**, hiển thị 1 decimal có thể làm các mức 4.94% và 4.96% cùng gần 4.9%/5.0% tùy làm tròn; người dùng không thể xác nhận ngưỡng chính xác chỉ từ label đã format.

### 4.3. Decimals không đổi logic threshold hoặc alert rule

Giả sử raw `p95_latency_seconds = 0.496` và ngưỡng SLO `0.5`:

- Decimals = 1 với Unit seconds có thể cho biểu diễn gần `0.5 s`.
- Raw vẫn là `0.496 s`, thấp hơn `0.5 s`.
- Một rule so `p95 > 0.5` không nên được suy ra từ chữ “0.5 s” đã làm tròn.

**Thresholds và alert evaluator dùng giá trị sau biểu thức/transform liên quan, không phải con số đã được làm tròn để người xem đọc.** Khi gần ngưỡng, hãy mở raw data/tooltip với độ chính xác thích hợp.

### 4.4. Không nên dùng Decimals để che lỗi phép tính

Ví dụ `rate(http_requests_total[5m])` trả `9.73 requests/s`. Nếu một người đặt Decimals = 0 để thẻ hiện **10**, đó là cách định dạng hợp lệ cho một đại lượng rate **nếu nhãn rõ “≈10 req/s”**. Nhưng không được đổi tên field thành **“10 requests”** vì rate và count là hai đại lượng khác nhau.

Tương tự, SQL `COUNT(*)` trả một số nguyên có thể hiển thị 0 decimals; còn phép chia `failed/total` trả fraction phải giữ đủ độ chính xác để không biến lỗi nhỏ thành 0.

---

## 5. Display name: đổi tên trường để dễ hiểu

**Display name** quy định tên field/series như người dùng nhìn thấy trong legend, tooltip, table header, Stat label và các nơi visualization hỗ trợ. Nó không nhất thiết sửa tên metric, label hoặc alias tại data source.

Ví dụ Prometheus trả:

```text
http_request_duration_seconds_bucket{service="checkout-api",le="0.5"}
```

Sau query histogram p95, data frame có thể có một field với tên tự sinh như `Value` hoặc nhãn biểu thức khó đọc. Thay vì để người vận hành đoán ý nghĩa, có thể đặt **Display name = “Checkout p95 latency”**.

### 5.1. Ba mức đặt tên

| Lớp | Ví dụ | Phạm vi ảnh hưởng |
| --- | --- | --- |
| Metric/field ở nguồn | `http_requests_total` | Instrumentation, storage, query |
| Alias/legend tại query | `checkout-api · 5xx` | Tên series được data source/query gửi vào Grafana |
| Standard options → Display name | `HTTP 5xx requests/s` | Tên hiển thị của field theo cấu hình panel |

Cả ba có thể cùng tồn tại. Tránh chồng chéo logic đặt tên ở quá nhiều lớp mà không có quy ước; khi đổi alias, field overrides dựa trên tên cũ có thể không còn khớp.

### 5.2. Tên phải nói rõ đại lượng và thời gian

| Tên chưa tốt | Tên rõ hơn | Vì sao |
| --- | --- | --- |
| `Value` | `Checkout p95 latency` | Người xem biết đại lượng |
| `Requests` | `HTTP request rate (req/s)` | Phân biệt rate với count |
| `Errors` | `5xx ratio, rolling 5m` | Phân biệt fraction với số dòng log |
| `Memory` | `Resident memory (MiB)` nếu field thực là MiB | Đơn vị rõ |
| `CPU` | `Process CPU usage (cores)` | Tránh hiểu nhầm là percent |
| `Total` | `Payment failures in last 15m` | Nêu phạm vi |
| `Status` | `Payment worker state` | Nêu đối tượng và loại trạng thái |

Nếu **Unit** đã hiển thị rõ bên cạnh số, Display name không nhất thiết phải lặp lại ký hiệu unit trong mọi trường hợp. Nhưng ở bảng nhiều trường, thêm đơn vị vào header có thể giúp người đọc và khi xuất dữ liệu. Đừng viết “MiB” trong tên khi raw field vẫn là bytes và Unit không tương ứng.

### 5.3. Display name động theo field và labels

Một số phiên bản Grafana hỗ trợ **template variables cho Display name** dựa trên metadata field, chẳng hạn:

```text
${__field.name}
${__field.labels}
${__field.labels.service}
```

Sau khi thay placeholder bằng cú pháp Grafana phù hợp, người dùng có thể tạo nhãn có chứa tên field hoặc label service. Ví dụ nếu field có label `service=checkout-api`, mẫu `${__field.labels.service}` có thể hiện **checkout-api**.

Khi dùng nhãn động:

- Kiểm tra label **thực sự tồn tại** trong data frame sau query và transformations.
- Nếu nhiều fields có cùng `service` nhưng khác `region`, chỉ dùng service có thể tạo **nhiều series cùng tên**.
- Nếu một query xóa hết labels bằng `sum(...)`, không thể kỳ vọng Display name lấy lại label đã mất.
- Tên field/labels được lấy từ metadata có thể thay đổi khi data source/plugin hoặc cách query được sửa.
- Cú pháp interpolation và cách render giá trị rỗng cần được xác minh theo phiên bản Grafana đang dùng.

### 5.4. Tên trùng nhau là lỗi nghiêm trọng khi debug

Giả sử có ba chuỗi:

```text
http_requests_total{service="checkout-api",region="ap-southeast-1"}
http_requests_total{service="checkout-api",region="eu-west-1"}
http_requests_total{service="checkout-api",region="us-east-1"}
```

Nếu **Display name** cố định của cả ba là `Checkout traffic`, legend có thể hiện ba mục cùng chữ. Người trực ca sẽ không biết đường nào là vùng nào.

Tốt hơn: đặt tên động theo **service + region**, hoặc dùng query legend/alias rõ:

```text
checkout-api · ap-southeast-1
checkout-api · eu-west-1
checkout-api · us-east-1
```

Nếu dashboard có variable `region` và mỗi lần chỉ chọn một vùng, có thể dùng tên ngắn hơn. Nhưng phải kiểm tra trường hợp người dùng chọn **All regions** hoặc multi-select: tên không được trở thành mơ hồ.

### 5.5. Display name không phải panel title

- **Panel title** mô tả chủ đề toàn panel.
- **Display name** mô tả **field/series** bên trong panel.
- **Legend** hiện tên các series và các calculation bổ sung tùy cấu hình.

Ví dụ panel title **“HTTP request rate by region”**, ba Display names là **“ap-southeast-1”**, **“eu-west-1”**, **“us-east-1”**. Đặt Display name cho tất cả là toàn bộ panel title có thể khiến legend bị lặp và khó đọc.

---

## 6. Một panel có nhiều fields: Standard options và Field overrides

### 6.1. Vì sao một bộ Standard options chưa đủ?

Giả sử một Table chứa:

| service | error_ratio | p95_latency_seconds | memory_bytes |
| --- | ---: | ---: | ---: |
| checkout-api | 0.038 | 0.42 | 1,073,741,824 |
| payment-api | 0.021 | 0.78 | 2,147,483,648 |
| catalog-api | 0.005 | 0.12 | 536,870,912 |

Nếu đặt Unit mặc định toàn panel là **Percent (0.0–1.0)**, cả latency và memory có thể bị định dạng vô nghĩa. Tương tự, Decimals=0 thích hợp cho count nhưng có thể che giá trị ratio nhỏ.

Cần dùng **Field overrides**, mỗi override áp riêng cho field cần quy tắc đặc biệt:

| Field | Unit | Decimals | Display name |
| --- | --- | ---: | --- |
| `error_ratio` | Percent (0.0–1.0) | 1–2 | `HTTP 5xx ratio` |
| `p95_latency_seconds` | seconds | 2–3 tùy cách scale | `HTTP p95 latency` |
| `memory_bytes` | bytes (IEC nếu thống nhất) | 1 | `Resident memory` |

Trường `service` là danh mục text; không cần Unit số và không nên bị ép theo decimals.

### 6.2. Cách tạo override

1. Trong **Edit panel**, đi tới tab/khu vực **Overrides**.
2. Chọn **Add field override**.
3. Chọn matcher phù hợp, ví dụ **Fields with name** rồi nhập đúng field `error_ratio`.
4. Thêm properties như **Unit**, **Decimals**, **Display name** cho field đó.
5. Tạo overrides tương tự cho latency và memory.
6. Xác minh tên field trong **Inspect → Data** có đúng sau alias/transformation không.
7. Kiểm tra các dòng có 0, null, giá trị rất nhỏ/rất lớn để phát hiện formatter sai.
8. Quay về dashboard thật và thử thay variables/time range, vì các kết quả động có thể sinh field names khác.

### 6.3. Lưu ý về matching và thứ tự cấu hình

- **Standard options** là giá trị chung/default trong panel.
- **Overrides** đặt các khác biệt theo tập field được matcher chọn.
- Nếu cùng field khớp nhiều overrides và các properties xung đột, kết quả có thể phụ thuộc cách Grafana áp dụng cấu hình; nên tránh nhiều rule chồng lấn không rõ thứ tự và kiểm tra trực tiếp trên panel.
- Matcher **by name** phụ thuộc tên field; rename do query alias hoặc **Organize fields** có thể làm rule bị trượt.
- Nếu match bằng **regex**, bảo đảm regex không bắt nhầm field giống tên; test với tất cả fields, kể cả fields xuất hiện khi chọn All.
- Đừng thay **Display name** cho fields đang được dùng làm identity quan trọng đến mức legend và data links không còn phân biệt được.

### 6.4. Ví dụ cấu hình JSON khái niệm khi provisioning

Khi dashboard được quản lý bằng JSON/IaC, một phần cấu hình panel có thể có cấu trúc tương tự:

```json
{
  "fieldConfig": {
    "defaults": {
      "decimals": 2,
      "noValue": "—"
    },
    "overrides": [
      {
        "matcher": {
          "id": "byName",
          "options": "error_ratio"
        },
        "properties": [
          { "id": "unit", "value": "percentunit" },
          { "id": "decimals", "value": 1 },
          { "id": "displayName", "value": "HTTP 5xx ratio" }
        ]
      },
      {
        "matcher": {
          "id": "byName",
          "options": "p95_latency_seconds"
        },
        "properties": [
          { "id": "unit", "value": "s" },
          { "id": "decimals", "value": 2 },
          { "id": "displayName", "value": "HTTP p95 latency" }
        ]
      }
    ]
  }
}
```

Đây chỉ là **đoạn trích minh họa**, không phải dashboard JSON hoàn chỉnh có thể import ngay. IDs/properties/unit registry có thể khác theo Grafana version và plugin. Cách an toàn khi provisioning là **cấu hình bằng UI trong phiên bản đang triển khai, export dashboard JSON thực, xem diff rồi đưa vào version control**. Tránh tự dự đoán schema đầy đủ từ ví dụ.

**Lưu ý:** Provisioning lưu cấu hình hiển thị và query, không sửa số liệu trong Prometheus/Loki/Tempo. Việc giấu một field bằng định dạng hiển thị cũng không thay thế phân quyền backend.

---

## 7. Standard options liên quan nhưng dễ bị nhầm

### 7.1. No value không đồng nghĩa No data

**No value** có thể dùng một chuỗi thay thế để hiển thị cho field/giá trị không có dữ liệu trong tình huống visualization hỗ trợ, ví dụ:

- `—`
- `Chưa có mẫu`
- `Không xác định`

Nhưng hãy phân biệt:

| Hiện tượng | Ví dụ | Điều nên làm |
| --- | --- | --- |
| Field có một giá trị `0` | `failed_requests = 0` | Hiển thị 0 thật, đừng gọi “No data” |
| Field có `null` | Row tồn tại nhưng `error_ratio = null` | Có thể dùng No value phù hợp, điều tra nguyên nhân null |
| Query không trả frame/series | PromQL selector sai, Loki chưa ingest | Kiểm tra **No data** của query/panel, không chỉ No value |
| Giá trị `NaN` hoặc ±Inf | Phép tính không hợp lệ hoặc giới hạn số học | Xử lý theo kiểu dữ liệu và điều kiện query |
| Field có giá trị cũ | Last not null từ 10 phút trước | Kiểm tra freshness; No value không tự cảnh báo stale |

**Không dùng No value = “OK”** để che sự cố thiếu telemetry. Nếu panel không có dữ liệu, người dùng cần biết điều đó khác với trạng thái hệ thống bình thường.

### 7.2. Min/Max là phạm vi trình bày, không lọc dữ liệu

Một số field options cho phép đặt **Min, Max** hoặc tính min/max theo field.

Ví dụ error ratio đang trong miền 0–1. Hard Max=1 có thể phù hợp khi metric được xác minh thật sự không vượt phạm vi, nhưng nếu phép tính sai khiến raw >1, phần vượt có thể bị che trên biểu đồ. Dùng **Query inspector** để xác nhận số; đừng chỉ nhìn trục.

Min/Max **không tự đổi `0.038` thành `3.8%`**, không tự bỏ mẫu và không thay điều kiện alerting.

### 7.3. Color scheme, thresholds và mappings là công việc khác

| Nhu cầu | Công cụ |
| --- | --- |
| Hiển thị `0.038` thành `3.8%` | **Unit** |
| Hiển thị `3.84%` thành `3.8%` | **Decimals** |
| Đổi nhãn `Value` thành `HTTP 5xx ratio` | **Display name** |
| Tô vàng khi error ratio vượt 2% | **Thresholds/Color scheme** với raw threshold đúng |
| Đổi raw code `3` thành “Thất bại” | **Value mapping** |
| Nhân 100 hoặc chia 1000 | **Query calculation / transformation** |
| Cảnh báo khi error ratio trên SLO trong thời gian dài | **Alert rule** với điều kiện và evaluation riêng |

Không dùng Thresholds để sửa unit, không dùng Display name để sửa field type, không dùng Value mapping để thay đổi thuật toán thống kê.

---

## 8. Thực hành 1: chuẩn hóa p95 latency của Prometheus

### Bối cảnh

Một panel Time series của `checkout-api` dùng query:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout-api",
        environment="prod"
      }[$__rate_interval]
    )
  )
)
```

Kết quả ví dụ là `0.42` seconds tại mốc mới nhất. Người thiết kế muốn:

- Đọc độ trễ dễ dàng, khoảng **420 ms**.
- Hiển thị đủ thông tin nếu latency tăng lên vài giây.
- Legend mang tên dễ hiểu.
- Chỉ dùng một mức decimals hợp lý.

### Quy trình

1. Chạy query trong **Explore**, xác nhận histogram metric tồn tại và giá trị/labels đúng.
2. Mở **Edit panel → Standard options**.
3. Đặt **Unit = seconds (s)** vì query trả seconds.
4. Đặt **Decimals** theo độ chính xác cần đọc, ví dụ 2 nếu hiển thị seconds hoặc số thích hợp khi Grafana tự scale sang ms.
5. Đặt **Display name = “Checkout p95 latency”**.
6. Trong panel title, viết **“HTTP p95 latency — checkout-api · prod”**.
7. Kiểm tra tooltip/legend; nếu Unit tự đổi scale từ 0.42 s thành khoảng 420 ms, đó là cách format hợp lệ.
8. Mở **Inspect → Data / Query inspector** và xác nhận raw value vẫn khoảng `0.42`.
9. Tạo data link từ khoảng spike sang Loki/Tempo nếu hệ thống có correlation ID và quyền cần thiết.
10. Lưu dashboard hoặc cập nhật provisioning phù hợp.

### Một cấu hình sai điển hình

| Hạng mục | Cách làm sai | Vì sao sai |
| --- | --- | --- |
| Query | Trả `0.42` seconds | Query đúng |
| Unit | Chọn **milliseconds** | Hiểu `0.42` như `0.42 ms` |
| Decimals | Đặt 0 | Có thể hiện **0 ms**, che độ trễ thật |
| Display name | `Fast requests` | Tên thiên vị/kết luận không được dữ liệu chứng minh |
| Threshold | `500` | Nếu field raw seconds thì ngưỡng này nghĩa là 500 s, không phải 500 ms |

Cách sửa là **Unit seconds**, display name đúng ngữ nghĩa và threshold `0.5` khi SLO là 500 ms. **Không phải chỉ tăng Decimals** để khiến số trông “có vẻ đúng”.

---

## 9. Thực hành 2: tỷ lệ lỗi và số request trên một dashboard

### Bối cảnh

Đội vận hành muốn hai Stat panels:

1. **HTTP 5xx ratio (%)**, hiển thị 1 chữ số thập phân.
2. **HTTP request rate (req/s)**, hiển thị 0–1 chữ số thập phân.

### Query A: error ratio

```promql
sum(rate(http_requests_total{
  job="checkout-api",status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    job="checkout-api"
  }[5m])),
  1e-9
)
```

Đầu ra `0.038` là **fraction**. Cấu hình:

- **Unit:** Percent (0.0–1.0).
- **Decimals:** 1.
- **Display name:** `5xx ratio · checkout-api`.
- **Thresholds minh họa:** `0.02` cho 2%, `0.05` cho 5%; cần dựa trên SLO thật.

### Query B: request rate

```promql
sum(rate(http_requests_total{
  job="checkout-api"
}[5m]))
```

Đầu ra ví dụ `84.7` **requests/second**. Cấu hình:

- **Unit:** requests/s hoặc kiểu rate phù hợp trong danh mục.
- **Decimals:** 1.
- **Display name:** `HTTP request throughput`.
- **Thresholds:** Không lấy ngưỡng 5% của error ratio áp cho request rate; mức traffic tốt/xấu tùy capacity và thiết kế hệ thống.

### Bài học

Cả hai queries dùng `rate`, nhưng một query tính **ratio**, query còn lại tính **requests/s**. Việc cả hai trả về những số thập phân không khiến chúng có cùng đơn vị.

Khi xếp chung trên dashboard, title và descriptions phải nêu **đơn vị và cửa sổ**. Tránh tình huống tất cả panels đều tên “Value” và cùng chọn một Unit/Decimals chung.

---

## 10. Thực hành 3: Table nhiều trường từ PostgreSQL

Giả sử database báo cáo có bảng `service_health_hourly`:

- `bucket_start`: timestamp đầu khoảng.
- `service_name`: tên service.
- `failed_requests`, `total_requests`: số đếm.
- `p95_duration_ms`: p95 milliseconds đã tổng hợp đúng theo định nghĩa hệ thống.
- `memory_bytes`: giá trị bytes.

Ví dụ query minh họa dành cho PostgreSQL:

```sql
SELECT
  service_name,
  SUM(failed_requests)::double precision
    / NULLIF(SUM(total_requests), 0) AS error_ratio,
  MAX(p95_duration_ms) AS peak_p95_duration_ms,
  MAX(memory_bytes) AS peak_memory_bytes
FROM service_health_hourly
WHERE $__timeFilter(bucket_start)
GROUP BY service_name
ORDER BY error_ratio DESC NULLS LAST;
```

**Cảnh báo về ngữ nghĩa:** `MAX(p95_duration_ms)` là **đỉnh của các p95 bucket** trong khoảng, **không phải p95 tổng hợp trên tất cả requests**. `MAX(memory_bytes)` là **đỉnh memory**, không phải memory hiện tại. Tên field đã đặt để tránh gây nhầm.

### Cấu hình đề xuất theo field

| Field raw | Unit | Decimals | Display name |
| --- | --- | ---: | --- |
| `service_name` | Text, không cần numeric Unit | — | Service |
| `error_ratio` | Percent (0.0–1.0) | 2 | HTTP error ratio |
| `peak_p95_duration_ms` | milliseconds (ms) | 0 | Peak bucket p95 latency |
| `peak_memory_bytes` | bytes (IEC) | 1 | Peak memory |

Nếu database trả `error_ratio = null` khi tổng request bằng 0, hãy dùng No value phù hợp để thể hiện **“Không đủ traffic”** nếu định nghĩa dashboard cho phép; không ép nó thành 0%, vì 0/0 không phải tỷ lệ lỗi bằng 0.

Để sửa từng field, dùng **Overrides**. Với một Table chứa text và nhiều numeric fields, áp một Unit chung là lỗi bố cục rất dễ xảy ra.

### Vấn đề số chữ số khi export

Một số tùy chọn export trong Inspector có thể tải **formatted data** hoặc raw data tùy phiên bản. Nếu cần báo cáo chính xác, hãy xác định **đang export số đã format/làm tròn hay giá trị raw**. Không lấy bảng screenshot 2 decimals làm nguồn cho phép tính tài chính/SLO cần độ chính xác hơn.

---

## 11. Logs, traces và field tùy biến

### 11.1. Loki: duration trích từ JSON logs

Ví dụ log:

```json
{
  "time": "2026-12-08T03:10:05Z",
  "service": "checkout-api",
  "duration_ms": 425.75,
  "status": 500,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Nếu Loki pipeline/query biến `duration_ms` thành **numeric field** có giá trị `425.75`, chọn:

- **Unit = milliseconds**.
- **Decimals = 1 hoặc 2** tùy giá trị cần đọc.
- **Display name = HTTP request duration**.
- Field `status` có thể cần **Value mapping** hoặc đơn vị count/status phù hợp, không được áp milliseconds.
- Field `trace_id` là string identifier; giữ nguyên định danh để liên kết sang Tempo, không định dạng thành số.

Một truy vấn metric từ Loki có thể là:

```logql
avg_over_time(
  {service="checkout-api"}
  | json
  | unwrap duration_ms
  | __error__="" [5m]
)
```

Nếu source thực sự đo `duration_ms` bằng milliseconds, output sau `avg_over_time` vẫn là **milliseconds**, vì trung bình các durations giữ cùng đơn vị. Đặt Unit phù hợp trong Time series/Stat. Nếu log schema thay đổi sang `duration_seconds`, update query và panel Unit đồng bộ.

Không phải mọi trường log JSON tự động trở thành field số để dùng Standard options. Phải kiểm tra **parser, field type, query output và transformations** trong Explore/Inspector trước.

### 11.2. Tempo: trace span duration

Tempo thường cung cấp spans với start/end timestamps và duration theo schema tracing/OTLP. Khi dùng Grafana Explore/trace view, plugin có thể đã định dạng duration. Nếu chuyển dữ liệu trace thành **bảng số** hoặc **span metrics** ở backend metrics, phải xác nhận **đơn vị của field sau query** trước khi chọn Unit.

Ví dụ một span duration là 0.75 seconds, tương đương 750 milliseconds. Không chỉ vì trong waterfall hiện “750 ms” mà kết luận mọi field xuất ra từ trace đều đã ở milliseconds. Tương tự, một span duration **không phải p95 latency** của toàn bộ HTTP requests.

### 11.3. Chuỗi có đơn vị ở cuối không phải số thuần

Nếu log có field `"duration": "425ms"` là chuỗi, chỉ đặt Unit = milliseconds cho field text không đủ để thực hiện thống kê số học. Cần parse thành **numeric 425** và xác định đơn vị **milliseconds** trong pipeline hoặc query/transformation phù hợp.

Tránh dùng Display name để che field type sai. Nếu bảng có cột duration dạng text, khả năng sort theo chữ có thể khiến `"100ms"` đứng trước `"20ms"` theo thứ tự từ điển; để sort đúng theo thời lượng, phải chuẩn hóa giá trị số.

---

## 12. Display name động với variables và nhiều series

### 12.1. Khác nhau giữa dashboard variable và display-name variable

Grafana có **dashboard variables** như `$service`, `$environment` và các **display-name variables** lấy metadata field. Hai nhóm có mục tiêu khác:

- **Dashboard variables:** Thường ảnh hưởng query và tập dữ liệu được truy vấn (ví dụ chọn service).
- **Display-name variables:** Dùng để xây tên field/series từ metadata đang có.

Không tự giả định rằng đổi Display name sẽ thay selector của query. Nếu cần lọc service, sửa query/variables. Nếu cần tên legend dễ đọc, sửa Display name/legend alias.

### 12.2. Ví dụ bảng ba regions

Giả sử PromQL:

```promql
sum by (region) (
  rate(http_requests_total{
    service="checkout-api"
  }[5m])
)
```

Kết quả có ba series, mỗi series có label `region`. Đặt Display name hằng số `Checkout requests/s` cho cả ba có thể khiến legend trùng tên.

Một template sử dụng label:

```text
Checkout · ${__field.labels.region}
```

Ví dụ hiển thị:

```text
Checkout · ap-southeast-1
Checkout · eu-west-1
Checkout · us-east-1
```

Nếu series không có label `region` vì query đã aggregate hết, template không còn đủ metadata. Cách sửa là **giữ label cần thiết trong query** hoặc chọn alias/tên khác, không dựng giá trị region từ thứ tự series.

### 12.3. Kiểm tra khả năng hiển thị

1. Chọn nhiều values trong variable `region` nếu có.
2. Xem **Inspect → Data** để kiểm tra labels thực.
3. Xem legend và tooltip: mỗi series có tên duy nhất không?
4. Nếu có nhiều fields sau transformations, xem tên gốc có bị đổi hoặc trùng.
5. Kiểm tra width nhỏ và dark/light theme; Display name quá dài có thể bị truncate.
6. Giữ tên đầy đủ trong tooltip/data links hoặc description khi cần.

Mục tiêu của Display name là **tăng tính nhận dạng**, không phải che đi labels có ý nghĩa để tối giản giao diện.

---

## 13. Kiểm tra bằng Explore và Query inspector trước khi kết luận đã đúng

Một thay đổi Unit/Decimals/Display name có thể làm panel **trông hợp lý hơn** mà vẫn che lỗi dữ liệu. Hãy dùng quy trình xác minh lặp lại được.

### 13.1. Quy trình sáu bước

**Bước 1 — Chốt ngữ cảnh.** Ghi lại dashboard/panel, data source UID, service/region/environment, time range và query refId A/B/C.

**Bước 2 — Xem query đã được gửi.** Trong **Inspect → Query / Query inspector**, kiểm tra PromQL/LogQL/SQL sau khi nội suy variables và macros, query mode Instant/Range, step/min interval và from/to.

**Bước 3 — Xem raw response/data frames.** Trong **Inspect → Data** hoặc các tab inspector tương ứng, tìm giá trị số thực, field name, labels, timestamp và type.

**Bước 4 — Xác nhận đơn vị tại nguồn và sau phép tính.** Ví dụ `rate(bytes_total[5m])` là B/s, `increase(bytes_total[5m])` là bytes, SQL `AVG(duration_ms)` vẫn là ms.

**Bước 5 — So với Standard options.** Unit có cùng đại lượng không? Decimals có che số nhỏ không? Display name có phản ánh metric/cửa sổ/labels đúng không? Override có áp nhầm field khác không?

**Bước 6 — Kiểm chứng tại dashboard.** Refresh trong đúng time range, thử healthy/spike/No data, kiểm tra tooltip, legend, table headers và alert rule riêng nếu có.

### 13.2. Ví dụ ghi lại bằng chứng

| Mục kiểm tra | Quan sát | Ý nghĩa |
| --- | --- | --- |
| Query | `histogram_quantile(0.95,...)` trên `_seconds_bucket` | Output seconds |
| Raw field | `0.42` | 0.42 s |
| Unit | seconds | Phù hợp |
| Display | ≈420 ms hoặc 0.42 s theo định dạng | Hai biểu diễn của cùng thời lượng |
| Decimals | 2 | Đọc được nhưng không tạo độ chính xác |
| Display name | `Checkout p95 latency` | Rõ đại lượng |
| Threshold query rule | `0.5` seconds | Tương đương 500 ms |

### 13.3. Khi panel hiện khác Explore

Có thể do:

- Panel và Explore dùng time range/step khác.
- Panel dùng Relative time hoặc Time shift riêng.
- Query sau nội suy variables khác.
- Transformations trong panel thay field values/types/names.
- Unit/Decimals/Display name/overrides khác.
- Stat dùng **Last (not null)** trên dữ liệu cũ, còn Explore dùng Instant tại thời điểm khác.
- Một số plugin làm caching hoặc xử lý query theo mode riêng.

Đừng chỉ nhìn số đã được format để xác định nơi sai. So sánh **cùng query, cùng data source, cùng from/to và cùng phép tính**.

---

## 14. Tình huống thực hành: dashboard checkout có ba lỗi định dạng

### Bối cảnh

Dashboard production có các panels:

| Panel | Query raw | Hiển thị trước | Sai sót |
| --- | --- | --- | --- |
| HTTP p95 latency | `0.72` từ metric seconds | `0.72 ms` | Gắn nhầm Unit |
| Error ratio | `0.041` từ failed/total | `0.04%` | Dùng Percent (0–100) cho fraction |
| Network receive | `1250000` B/s | `1,250,000 b/s` | Nhầm bit và byte, đồng thời quá nhiều chữ số |

Ngoài ra, cả ba field đều có Display name `Value`, khiến tooltip/legend khó phân biệt.

### Bước A — Kiểm tra raw query

1. Vào Explore/Query inspector.
2. Ghi raw values và metric types.
3. Xác nhận p95 histogram bucket unit seconds, error ratio là fraction, network là rate của bytes counter.
4. Không sửa queries chỉ vì số hiển thị không đẹp nếu raw query đã có ngữ nghĩa đúng.

### Bước B — Sửa Unit

| Field | Unit đúng | Diễn giải sau khi sửa |
| --- | --- | --- |
| p95 raw `0.72` | **seconds** | `0.72 s = 720 ms` |
| Ratio raw `0.041` | **Percent (0.0–1.0)** | `4.1%` |
| Network raw `1250000` | **bytes/sec** | `1.25 MB/s` theo SI hoặc ≈1.192 MiB/s theo IEC |

Nếu nghiệp vụ thật sự muốn network **bits/sec**, đổi giá trị `×8` trong query/transformation rồi dùng Unit bits/sec. Không chỉ sửa ký hiệu.

### Bước C — Chọn Decimals và Display name

| Field | Decimals gợi ý | Display name |
| --- | ---: | --- |
| p95 latency | Theo scale hiển thị, ví dụ 2 ở seconds | `Checkout p95 latency` |
| Error ratio | 1 | `Checkout HTTP 5xx ratio` |
| Network | 2 | `Checkout receive throughput` |

Đặt title và descriptions rõ phạm vi: production, service và rolling window. Nếu panel có nhiều fields, tạo overrides đúng tên để mỗi field có đơn vị riêng.

### Bước D — Xác minh ngưỡng

Giả định SLO:

- p95 dưới 500 ms ⇒ ngưỡng raw seconds **`0.5`**.
- Error ratio dưới 2% ⇒ ngưỡng raw fraction **`0.02`**.

Raw p95 `0.72` và ratio `0.041` đều vượt các ngưỡng trên. **Decimals và Unit không thay điều kiện so sánh thực**. Kiểm tra thresholds trong panel và alert rule tại evaluator; chúng có thể được thiết lập độc lập.

### Bước E — Kết nối sang logs/traces

Nếu p95 tăng:

1. Mở Time series có đủ trục thời gian, không chỉ Stat được làm tròn.
2. Dùng data links/Explore mở Loki logs theo service và time range quanh spike.
3. Từ log có trace ID, mở Tempo để xem spans nếu correlation được instrument.
4. Ghi nhận sự kiện deploy, retries, database wait hoặc nguyên nhân cạnh tranh.
5. Không kết luận lỗi do “Grafana 720 ms” chỉ vì Unit đã sửa; các tín hiệu khác mới giúp xác định nguồn chậm.

### Đầu ra mong đợi

Dashboard trở nên dễ đọc **mà không làm thay đổi dữ liệu nguồn**. Ba giá trị đã được đặt đúng unit; người vận hành có thể hiểu ngữ nghĩa và điều tra tiếp thay vì suy luận từ các ký hiệu sai.

---

## 15. Những lỗi phổ biến và cách khắc phục

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| p95 0.5 ms trong khi trace gần 500 ms | Raw p95 seconds bị gắn Unit milliseconds | Inspect raw, chọn seconds hoặc nhân 1000 đúng cách |
| Error ratio 0.04% thay vì 4% | Raw 0.04 fraction, Unit percent 0–100 | Chọn Percent (0.0–1.0) |
| Panel hiện 0.0% dù có errors | Decimals quá thấp | Tăng decimals/đổi scale; xem raw |
| Số đếm HTTP hiện dấu thập phân | Rate/increase/aggregation là giá trị ước lượng hoặc Unit/Decimals không phù hợp | Xác nhận query semantics, không ép hiểu là integer |
| Memory hiện MB nhưng báo cáo dùng MiB | SI và IEC lẫn nhau | Thống nhất kiểu unit và ghi rõ |
| Tooltip có nhiều “Value” | Display name/legend alias không mang identity | Đặt tên theo field và labels |
| Tên các region bị trùng | Display name hằng số trên nhiều series | Dùng template label `region` hoặc legend alias |
| Override không còn tác dụng | Query/transform đổi field name | Kiểm tra Inspector Data và matcher |
| CPU hiện 1.5% khi raw 1.5 cores | Unit % sai | Xác định query và capacity denominator trước khi chuyển % |
| Metric rỗng nhưng panel hiển thị OK | No value/Value mapping hoặc Last not null che missing/stale | Kiểm tra No Data và timestamp |
| Alert báo critical còn panel chỉ hiện 0.5 | Panel làm tròn, alert dùng raw và query/window khác | So sánh raw/threshold/evaluation độc lập |
| SQL cột duration là string | Parser chưa chuyển thành numeric | Chuẩn hóa kiểu field trước khi format |
| Network bits/sec sai 8 lần | Gắn unit khác nhưng không đổi giá trị | Đổi số ×8 hoặc dùng bytes/sec |
| Tên vẫn khó đọc trong Table | Display name quá dài, width hẹp | Chọn tên ngắn phân biệt, giữ metadata/drill-down |
| Một override áp vào tất cả numeric fields | Regex matcher quá rộng | Thu hẹp field matcher và thử mọi trường hợp |
| Export CSV khác screenshot | Raw vs formatted data | Xác nhận chế độ export, không xem rounded value là raw |

---

## 16. Câu hỏi tự kiểm tra

### Câu 1 — Seconds và milliseconds

PromQL trên histogram `http_request_duration_seconds_bucket` trả `0.275`. Người học chọn Unit milliseconds và hiển thị `0.275 ms`.

**Hỏi:** Raw đang đo bằng đơn vị gì, độ trễ tương đương theo ms là bao nhiêu, và có hai cách cấu hình đúng nào?

### Câu 2 — Hai kiểu phần trăm

Một query trả `0.075` từ số request lỗi chia tổng request. Một query khác nhân 100 để trả `7.5`.

**Hỏi:** Chọn Unit nào cho từng field để cả hai cùng biểu diễn **7.5%**?

### Câu 3 — Decimals gây hiểu lầm

Raw error ratio là `0.00048`, Unit đã chọn Percent (0.0–1.0). Panel chỉ hiện `0%`.

**Hỏi:** Có đủ cơ sở kết luận không có request lỗi? Nên kiểm tra gì?

### Câu 4 — Display name trùng nhau

PromQL `sum by (region)(rate(http_requests_total[5m]))` trả ba regions. Display name đang cố định là `Traffic` cho cả ba.

**Hỏi:** Vì sao legend khó đọc, và cách đặt tên nào hữu ích hơn?

### Câu 5 — Field overrides

Một Table có `error_ratio`, `latency_seconds` và `memory_bytes`. Cả ba bị định dạng % do Standard options Unit chung.

**Hỏi:** Cần cấu hình gì để từng cột đúng đơn vị và decimals?

### Câu 6 — Rate và count

`rate(http_requests_total[5m])` trả `25.5`; `increase(http_requests_total[5m])` trả `7650`.

**Hỏi:** Hai kết quả có đơn vị gì? Có thể chỉ chọn Unit khác nhau để coi chúng là cùng một đại lượng không?

### Câu 7 — Dữ liệu null

Một Table có một row `error_ratio=null` do mẫu số bằng 0. Người thiết kế đặt No value = `0%`.

**Hỏi:** Có vấn đề gì? Nên hiển thị hoặc diễn giải thế nào?

### Câu 8 — CPU

`rate(process_cpu_seconds_total[5m])` trả `1.5`. Người học đặt Unit Percent (0–100) và Display name `CPU usage`.

**Hỏi:** Sai ở đâu? Cần thêm thông tin gì nếu muốn hiển thị % CPU capacity?

### Câu 9 — Alerting và làm tròn

Panel p95 hiển thị `0.5 s` do Decimals=1, nhưng raw là `0.496 s`. Rule so sánh `p95 > 0.5 s`.

**Hỏi:** Có thể kết luận rule phải firing chỉ từ chữ 0.5 s trên panel không?

### Câu 10 — Logs và traces

Loki có field `duration_ms=420`; Tempo cho biết một span khoảng `0.42 seconds`.

**Hỏi:** Hai số có thể tương đương về thời lượng không? Khi cấu hình field Grafana, điều gì cần kiểm tra để tránh sai đơn vị?

### Câu 11 — Provisioning

Dashboard JSON được copy từ môi trường dev sang prod. Trong prod, query đổi alias `p95_latency_seconds` thành `latency_p95_seconds`. Override theo tên cũ không hoạt động.

**Hỏi:** Cách xử lý và cách ngăn lỗi lặp lại?

### Câu 12 — Tên hiển thị và dashboard title

Một panel title là `HTTP request rate by region`, ba series đều có Display name `HTTP request rate by region`.

**Hỏi:** Nên tổ chức title và Display name như thế nào để không mất identity?

### Đáp án gợi ý

1. Raw là **seconds**; `0.275 s = 275 ms`. Giữ `0.275` + Unit seconds, hoặc nhân `1000` thành `275` và chọn Unit milliseconds.
2. `0.075` dùng **Percent (0.0–1.0)**; `7.5` dùng **Percent (0–100)**. Cả hai hiện **7.5%**.
3. **Không.** Raw ratio tương đương **0.048%**, có lỗi; 0% chỉ là kết quả làm tròn. Xem raw values, request counts và tăng Decimals thích hợp.
4. Tên cố định làm **ba series không phân biệt được**. Dùng label `region` trong Display name/legend, ví dụ `Checkout · ap-southeast-1`.
5. Tạo **Field overrides**: ratio → Percent (0–1), latency → seconds, memory → bytes/IEC; đặt Decimals và Display name cho từng field, giữ Service/text không bị áp Unit số.
6. `rate` là **requests/s**, `increase` là **số requests tăng trong 5 phút** (ước lượng). Đơn vị khác vì phép tính khác; không đồng nhất chỉ bằng định dạng.
7. **Sai.** Null do không có mẫu số không tương đương 0% lỗi. Dùng “Không đủ dữ liệu/không có requests” theo contract, xử lý No Data và xem lại query.
8. `1.5` là **1.5 CPU cores** tiêu thụ trung bình, không phải 1.5%. Muốn % capacity phải biết số cores/quota/resource limit đúng định nghĩa và công thức chuẩn hóa.
9. **Không.** Số làm tròn 0.5 không xác định raw có vượt 0.5 hay không. Raw `0.496 < 0.5`; kiểm tra rule query/evaluation ở nơi thực thi.
10. **Có thể:** 420 ms = 0.42 s. Xác nhận log schema, span field/type, phép đổi ở query/transformation và Unit của mỗi field; không suy ra chỉ từ Display name.
11. Kiểm tra field names thực trong Inspector, sửa matcher hoặc dùng tên/label ổn định, export JSON từ Grafana version thực và đưa thay đổi vào version control. Test dev/prod với data frames khác nhau.
12. Panel title mô tả **đại lượng chung**; Display names cần phân biệt **từng region**, không lặp toàn bộ title.

---

## 17. Checklist trước khi lưu hoặc provision panel

- [ ] Biết **đại lượng, đơn vị nguồn và đơn vị sau query** cho mọi numeric field.
- [ ] **Unit** được chọn theo giá trị số thực, không theo cảm giác từ tên metric.
- [ ] Đã phân biệt **seconds/ms**, **bytes/bits**, **SI/IEC**, **ratio 0–1 và percent 0–100**.
- [ ] Nếu muốn đổi đơn vị toán học, đã đổi **trong query hoặc transformation** có chủ đích.
- [ ] **Decimals** đủ để đọc những biến động quan trọng nhưng không giả vờ tăng độ chính xác.
- [ ] Không hiểu số được làm tròn thành giá trị dùng để so alert/threshold.
- [ ] **Display name** mô tả đại lượng, context và cửa sổ khi cần; không có các series trùng tên gây hiểu nhầm.
- [ ] Đã phân biệt **Panel title**, **query legend/alias** và **Display name**.
- [ ] Nếu có nhiều fields, đã dùng **Overrides** và thử các matcher trên dữ liệu thật.
- [ ] Field names/labels sau transformations vẫn khớp quy tắc cấu hình.
- [ ] **No value** không che sự khác biệt giữa null, zero, No data và stale value.
- [ ] Query inspector/Inspect Data đã được dùng để đối chiếu raw với display.
- [ ] Tooltips, legend, table headers và Stat labels đọc được trên màn hình thực.
- [ ] Thresholds và alert rules được xác minh độc lập với Unit/Decimals/Display name.
- [ ] Logs/traces giữ định danh và field type cần thiết cho drill-down.
- [ ] Cấu hình Standard options/overrides được lưu và kiểm thử trong dashboard provisioning.
- [ ] Không dùng format/ẩn field thay thế bảo mật dữ liệu hoặc phân quyền data source.

## 18. Tổng kết và tài liệu tham khảo

Ba thao tác **Unit, Decimals, Display name** giúp biến dữ liệu kỹ thuật thành con số và nhãn có thể đọc trong dashboard Grafana:

- **Unit** cho biết giá trị phải được diễn đạt theo hệ đo nào và có thể kích hoạt cách format/scale phù hợp.
- **Decimals** kiểm soát cách trình bày phần thập phân, nhưng không tạo độ chính xác mới.
- **Display name** biến tên field/series thành nhãn dễ hiểu và giữ identity của dữ liệu khi có nhiều chuỗi.

Khi một panel trả kết quả sai nghĩa, ưu tiên kiểm tra **raw values, schema, query và transformations** trước khi chỉnh Standard options. Với nhiều fields khác đơn vị, dùng **Field overrides**. Khi đổi query, source hoặc dashboard provisioning, kiểm tra lại những tên và units được lưu để tránh một cấu hình hiển thị cũ làm hỏng cách hiểu dữ liệu mới.

Tài liệu chính thức để tra cứu theo phiên bản Grafana:

- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/)
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
