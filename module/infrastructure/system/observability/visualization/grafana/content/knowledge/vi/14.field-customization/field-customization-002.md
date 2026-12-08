# Phân biệt đổi định dạng với thay đổi giá trị dữ liệu trong Grafana

## 1. Mục tiêu: nhìn thấy khác đi không có nghĩa số liệu đã đổi

Trong Grafana, cùng một giá trị từ data source có thể hiển thị dưới nhiều hình thức: `0.025`, `2.5%`, `0.03` sau làm tròn, hoặc một trạng thái màu vàng. Người xem rất dễ tưởng các cách trình bày này là **những phép đo khác nhau**. Thực tế, có những thao tác chỉ **đổi cách hiển thị (formatting)**, trong khi những thao tác khác **tính toán, chuyển kiểu, lọc hoặc tổng hợp** làm thay đổi giá trị hay tập dữ liệu mà panel sử dụng.

Bài học thuộc chương **Tùy biến trường** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`: thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics từ Prometheus, logs từ Loki, traces từ Tempo hoặc nguồn tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài này, người học có thể:

1. Phân biệt **giá trị dữ liệu gốc**, **kết quả query**, **data frame sau transformations** và **giá trị hiển thị**.
2. Biết khi nào đổi **unit, decimals, display name, value mappings, color, thresholds** mà không thay giá trị số trong dữ liệu.
3. Nhận diện thao tác **thực sự tạo giá trị mới** như PromQL/LogQL/SQL calculations, Calculate field, Reduce, Group by, Convert field type.
4. Cấu hình field standard options và overrides phù hợp từng series/column; không gắn nhầm unit và threshold.
5. Kiểm chứng bằng Explore, Table/Inspect, Query inspector và bài kiểm tra giá trị biên.
6. Tránh dùng đổi hình thức để che `No data`, tạo ảo giác hệ thống khỏe hoặc thay thế phân quyền và alert rules.

> **Nguyên tắc cốt lõi:** Trước khi chỉnh một field, hãy xác định bạn muốn **đổi nhãn/cách đọc** hay **đổi đại lượng/công thức**. Unit và màu sắc có thể làm người xem hiểu khác đi, nhưng chúng **không sửa định nghĩa metric** hoặc những gì backend đã đo.

## 2. Bốn tầng cần tách biệt

Một giá trị trong panel đi qua các tầng khái niệm:

```mermaid
flowchart LR
    A[Data source<br/>raw metrics/logs/traces]
    B[Query / Expressions<br/>lọc, rate, ratio, aggregate]
    C[Data frame<br/>Transformations, field types]
    D[Field configuration<br/>unit, decimals, name,<br/>mapping, thresholds]
    E[Visualization<br/>Stat, Table, Time series...]
    A --> B --> C --> D --> E
```

**Tầng A — nguồn lưu trữ:** Prometheus có counter, gauge và histogram; Loki có dòng log; Tempo có trace/span. Chỉ thay panel không làm Prometheus lưu thêm mẫu hoặc Tempo sinh thêm trace.

**Tầng B — query:** biểu thức PromQL, LogQL, TraceQL, SQL hoặc một phép tính query/expression có thể tạo ra **giá trị kết quả khác** dữ liệu gốc. Ví dụ `rate(http_requests_total[5m])` biến counter tích lũy thành tốc độ request/giây.

**Tầng C — data frame và transformations:** Grafana nhận kết quả thành các field và hàng; có thể chuyển kiểu, tính field mới, giảm series, nhóm, join, lọc hoặc sắp xếp. Những thao tác này có thể thay đổi **dữ liệu đầu vào mà visualization nhìn thấy**, nhưng không đồng nghĩa cập nhật dữ liệu lưu ở backend.

**Tầng D — field configuration:** Standard options và overrides mô tả **cách trình bày field** như tên hiển thị, đơn vị, số chữ số thập phân, min/max, thresholds và value mappings. Trong trường hợp thông thường chúng **không tính lại các giá trị số của data frame**.

**Tầng E — visualization:** Table, Stat, Gauge, Bar gauge, Time series, Logs hoặc Trace view trình bày dữ liệu. Một kiểu panel có thể áp dụng phép Reduce để lấy một giá trị đại diện; người xem cần biết **đó là phép tính gì**, không kết luận chỉ từ hình dạng.

### 2.1. Ví dụ xuyên suốt: tỷ lệ lỗi HTTP 5xx

Giả sử dữ liệu hợp lệ cho `checkout` cho kết quả tỷ lệ lỗi:

```text
Raw query result:              0.025
Field unit:                    Percent (0.0-1.0)
Decimals:                      1
Displayed value:               2.5%
Data-frame numeric value:      0.025
```

Nếu đổi `Decimals` từ 1 thành 0, kết quả hiển thị có thể thành **3%**. Giá trị số thực **vẫn là 0.025**, không phải tỷ lệ lỗi đã tăng từ 2,5% lên 3% vì ứng dụng sinh thêm lỗi. Ngược lại, nếu thêm phép tính `value * 100` ở query hoặc transformation, kết quả số mới thành **2.5**; khi ấy phải sử dụng đơn vị tương ứng với miền **0–100**.

## 3. Bảng phân loại: chỉ định dạng hay tạo dữ liệu mới?

| Thao tác trong Grafana | Đổi cách hiển thị? | Đổi giá trị/tập dữ liệu mà panel dùng? | Lưu ý |
|---|---|---|---|
| **Unit** (seconds, bytes, percent...) | **Có** | Thông thường **không** | Định dạng theo đơn vị; nếu chọn đơn vị sai, số nhìn sai nghĩa |
| **Decimals** | **Có** | **Không** | Làm tròn khi hiển thị, không làm tròn kết quả query |
| **Display name** | **Có** | **Không** | Đổi tên được trình bày, không đổi backend label |
| **Color scheme, thresholds** | **Có** | **Không** | Màu/ngưỡng hiển thị không tự là alert rule |
| **Value mappings** | **Có** | **Không** | Ví dụ 1 → “UP”, 0 → “DOWN”; số gốc vẫn 1/0 |
| **Min/Max của Gauge** | **Có** | **Không** | Thang hiển thị thay đổi, không sửa raw value |
| **Field overrides** áp các tùy chọn trên | **Có** | Thường **không** | Chỉ áp cho field được match; kiểm tra scope |
| **Query: rate, ratio, sum, histogram_quantile** | Có thể đổi cách hiểu | **Có**, tạo giá trị kết quả mới | Không tự thay dữ liệu lưu trong Prometheus |
| **Transformation: Calculate field** | Có thể | **Có**, tạo field/giá trị mới | Ví dụ nhân 100, tính tỷ số |
| **Transformation: Reduce** | Có | **Có**, nhiều điểm thành một giá trị | `Last`, `Mean`, `Max` không tương đương |
| **Transformation: Group by / Join** | Có thể | **Có**, thay bảng kết quả | Cần đúng khóa, đơn vị và phép tổng hợp |
| **Transformation: Convert field type** | Có thể | **Có thể**, vì đổi biểu diễn/kiểu giá trị | Parse sai có thể tạo null hoặc mất độ chính xác |
| **Transformation: Filter data by values** | Có thể | **Có**, thay tập hàng | Hàng bị loại không còn trong panel |
| **Query filter / dashboard variable** | Không chỉ định dạng | **Có**, thay phạm vi query | Variable là bộ lọc, không phải quyền truy cập |

**Phân biệt hai nghĩa của “giá trị không đổi”:** đổi field configuration thường không làm thay giá trị số trong data frame; thay transformation/query có thể làm thay **kết quả panel**, nhưng vẫn **không ghi đè samples/logs/traces đã lưu ở backend**. Muốn thay dữ liệu ở nguồn cần thay instrumentation hoặc pipeline và xử lý vòng đời dữ liệu theo hệ thống riêng.

## 4. Standard options: định dạng field đúng nghĩa

Trong Panel editor, các tùy chọn Standard options của field (tên chính xác tùy Grafana version/visualization) thường bao gồm `Unit`, `Decimals`, `Display name`, `Min/Max`, `Color scheme`, `No value` hoặc các mục liên quan.

### 4.1. Unit: cách đọc số, không phải công thức số

Một số ví dụ:

| Giá trị query | Đại lượng thực | Unit phù hợp | Ý nghĩa trình bày |
|---|---|---|---|
| `0.025` | Tỷ lệ lỗi (0–1) | **Percent (0.0–1.0)** | 2,5% |
| `2.5` | Tỷ lệ lỗi đã nhân 100 | **Percent (0–100)** | 2,5% |
| `0.250` | Duration tính bằng giây | **seconds** | 0,25 s hoặc 250 ms tùy formatter |
| `250` | Duration tính bằng mili giây | **milliseconds** | 250 ms |
| `1048576` | Bytes | **bytes** | Có thể được hiển thị theo KB/MB hoặc KiB/MiB tùy chuẩn |
| `120` | HTTP requests/second | **requests/s** nếu có lựa chọn phù hợp | 120 requests/s |
| `0.8` | CPU cores từ CPU-seconds/second | **cores** | Không tự là 80% CPU |

Đổi field từ **seconds** sang **milliseconds** trong menu unit **không bảo đảm dữ liệu số được nhân 1000**. Nếu query trả `0.250` giây nhưng bạn khai báo `milliseconds`, Grafana có thể hiểu số ấy là `0.250 ms` thay vì 250 ms. Hãy chọn **đúng đơn vị của số gốc** để formatter thực hiện hiển thị với tiền tố thích hợp, hoặc **tính chuyển đơn vị thật sự** rồi khai báo unit mới. Luôn đối chiếu query raw với nhãn đơn vị.

**Bytes SI và IEC:** cách hiển thị `MB` (lũy thừa 1000) và `MiB` (lũy thừa 1024) có thể khác. Số byte raw không đổi chỉ vì bạn chọn một chuẩn hiển thị; không tự gắn nhãn “MB” khi hệ thống yêu cầu MiB hoặc ngược lại.

### 4.2. Chọn đúng hệ phần trăm 0–1 và 0–100

Trong Grafana có hai kiểu phần trăm phổ biến:

- **Percent (0.0–1.0):** dữ liệu `0.025` sẽ hiển thị khoảng **2,5%**.
- **Percent (0–100):** dữ liệu `2.5` sẽ hiển thị khoảng **2,5%**.

Hai lựa chọn phục vụ **hai miền giá trị raw khác nhau**. Chọn sai có thể làm dashboard hiển thị tỷ lệ lỗi lệch **100 lần**. Ví dụ `0.025` với đơn vị Percent (0–100) được hiểu như **0,025%**, không phải 2,5%.

```promql
# Trả tỷ số 0-1: dùng Percent (0.0-1.0)
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
```

Nếu viết `100 * (biểu thức trên)`, query trả miền **0–100** và cần Unit tương ứng. Đừng vừa nhân 100 trong query vừa chọn Unit kiểu 0–1. Trong ví dụ này `http_requests_total`/nhãn `status` là giả định, cần xác minh trong Explore trước khi sử dụng production.

### 4.3. Decimals: giảm số chữ số, không tăng độ chính xác

Giả sử raw `0.02483` và unit Percent (0.0–1.0):

| Decimals | Ví dụ hiển thị | Giá trị số từ query |
|---|---|---:|
| 3 | 2,483% | 0.02483 |
| 2 | 2,48% | 0.02483 |
| 1 | 2,5% | 0.02483 |
| 0 | Khoảng 2% với phép làm tròn thông thường | 0.02483 |

Nếu số là rất nhỏ, ví dụ raw ratio `0.00004`, việc hiển thị quá ít chữ số có thể khiến người xem thấy **0%** và tưởng thật sự không có lỗi. Hãy chọn precision và ngữ cảnh phù hợp, có thể dùng Table/tooltip với nhiều chữ số hơn khi cần. **Số thập phân nhiều không có nghĩa metric chính xác hơn nguồn đo.**

### 4.4. Display name: đổi tên để dễ đọc

Prometheus series có thể mang tên dài với nhiều nhãn. Field display name hoặc override có thể hiển thị:

```text
Tên metric/query thực tế: http_requests_total{service="checkout",environment="prod"}
Tên panel/legend:        Checkout · HTTP requests/s
```

Đổi legend **không đổi tên metric đã lưu**, không tạo label `service` mới và không làm biến dashboard tự lọc theo tên hiển thị. Nếu cần đổi field name trong **data frame** cho bước transform kế tiếp, hãy dùng thao tác có chủ đích ở query/transformations, không suy rằng `Display name` luôn thay schema.

### 4.5. Min/Max và scale: thay thước đo, không thay số

Với Gauge hiển thị queue utilization raw `0.82`:

- Min=0, Max=1: thanh phản ánh 82% thang **0–100%**.
- Min=0, Max=0.9: cùng raw `0.82` gần chạm cuối thang hơn.

**Không có phép đo mới nào xảy ra.** Thay min/max chỉ thay **hình ảnh tương đối** và có thể làm người xem tưởng “mức sử dụng” tăng khi thang đổi. Chỉ chọn giới hạn có cơ sở (capacity, SLO hoặc vùng quan sát được mô tả rõ); tránh auto-range nếu dashboard cần so trạng thái giữa các lần xem.

Tương tự, trục tuyến tính/logarithmic hoặc cách nối null trong Time series có thể thay hình dạng đường nhưng không làm thay các mẫu gốc. Phải dùng chú giải rõ khi scale khác nhau.

## 5. Value mappings và thresholds: thay cách diễn giải

### 5.1. Value mappings không viết lại raw values

Giả sử metric `up{job="checkout"}` trả:

| Raw | Value mapping | Text được hiển thị |
|---:|---|---|
| 1 | Value=1 → `UP` | UP |
| 0 | Value=0 → `DOWN` | DOWN |
| null | Special value hoặc No value có chủ đích | No data / Không có mẫu |

`up` là trạng thái **scrape target**, không phải lời khẳng định toàn bộ ứng dụng đang phục vụ request đúng. Mapping 1 → “Hoạt động bình thường” có thể là **diễn giải quá mức**; ghi “Scrape OK” thường chuẩn xác hơn.

Value mappings có thể map **một giá trị, một khoảng hoặc trường hợp đặc biệt** tùy loại field/version. Ví dụ chia tỷ lệ lỗi thành `Bình thường` / `Cảnh báo` / `Nghiêm trọng` ở lớp hiển thị; raw error ratio vẫn giữ nguyên nếu không dùng transformation. Không dùng value mapping để che việc query trả null hay số đo đã quá cũ.

### 5.2. Thresholds tô màu theo giá trị, không tính lại tỷ lệ

Giả sử query trả 5xx ratio `0.025`, unit Percent (0.0–1.0), nhóm vận hành chọn **ngưỡng minh họa** warning 1% và critical 3%. Trong chế độ thresholds **Absolute**, cấu hình giá trị thô:

- Base: xanh;
- threshold `0.01`: vàng;
- threshold `0.03`: đỏ.

Kết quả `0.025` sẽ hiển thị **2,5%** và màu tương ứng vùng vàng. **Màu không làm giá trị 0.025 đổi thành 0.01 hay 0.03.** Không có một ngưỡng 1%/3% chung cho mọi hệ thống; phải dựa vào SLO, cấu hình và trách nhiệm nhóm sở hữu.

Ở threshold mode **Percentage**, mốc có thể được tính theo vị trí tương đối giữa Min và Max của field. `Percentage=85` với Min=10, Max=30 tương ứng giá trị **27** (10 + 0.85×20), không phải raw 0.85 hoặc 85. **Threshold Percentage không giống unit Percent (0.0–1.0)**; hai khái niệm thường bị nhầm.

### 5.3. Màu panel khác quy tắc cảnh báo

Field thresholds, Color scheme và Value mappings là **cấu hình hiển thị panel**. Chúng **không tự thiết lập Grafana Alerting**, không tạo rule chạy nền và không tự gửi thông báo.

Muốn cảnh báo phải có alert rule riêng: biểu thức query và reduction, điều kiện/ngưỡng, evaluation interval, pending period, No Data/Error behavior và tuyến gửi thông báo theo hệ thống hiện có. Hai nơi nên cùng **định nghĩa đại lượng, unit và thời gian**, nhưng không nên cho rằng chỉ cần đổi màu là alert thay đổi.

## 6. Field overrides: định dạng đúng field, không sửa backend

Khi panel có nhiều series/columns, áp một unit hoặc một số decimals cho **mọi field** có thể làm sai. Grafana hỗ trợ **field overrides** để áp tùy chọn hiển thị cho field được chọn theo **tên, regex hoặc kiểu field** (các matcher cụ thể tùy phiên bản).

Ví dụ Table trả ba trường:

| service | error_ratio | p95_seconds |
|---|---:|---:|
| checkout | 0.025 | 0.320 |
| catalog | 0.004 | 0.145 |

Nên đặt:

- `error_ratio`: Percent (0.0–1.0), Decimals 1, Display name “HTTP 5xx ratio”.
- `p95_seconds`: seconds, Decimals phù hợp, Display name “p95 latency”.
- `service`: string, Display name “Service”; **không** gắn unit số học.

Nếu đặt một unit Percent cho cả Table, latency `0.320 seconds` có thể bị hiển thị nhầm thành **32%**; đó là sai nghĩa hoàn toàn.

### 6.1. Một quy trình tạo overrides

1. Trong Panel editor, chạy query và xem dữ liệu gốc trước.
2. Mở phần **Overrides**, chọn matcher đúng field (`error_ratio`, `p95_seconds` hoặc regex có kiểm soát).
3. Thêm các thuộc tính như Unit, Decimals, Display name, Thresholds hoặc Color.
4. Xem panel với **nhiều series hoặc nhiều field** để bảo đảm override không áp nhầm.
5. Đổi dashboard variable/time range, kiểm tra field name/labels có thay đổi và matcher còn đúng không.
6. Dùng Inspect/Table để so raw và formatted. Ghi lý do override quan trọng vào mô tả panel.

**Cạm bẫy regex:** một override theo regex quá rộng có thể match cả `error_ratio` và `success_ratio`; cả hai có cùng unit nhưng **chiều tốt/xấu khác nhau**. Nếu áp màu đỏ cho giá trị cao của cả hai, người xem sẽ nghĩ success ratio cao là xấu. Phải cấu hình ngưỡng riêng cho từng đại lượng.

### 6.2. Rename trong transformation khác Display name

**Display name** đổi cách hiện tên field. Trong khi đó, transformation như **Organize fields by name** có thể **đổi tên field trong data frame kết quả panel**, sắp xếp hoặc ẩn trường trước các bước hiển thị; tác động đến những xử lý kế tiếp tùy thứ tự transformations. Cả hai vẫn không đổi schema đang được lưu ở Prometheus, Loki hay Tempo. Nếu muốn chuẩn hóa metric label tại nguồn, phải dùng quy trình instrumentation/collector/backend, không chỉ sửa field trong Grafana.

## 7. Những thao tác thực sự làm thay đổi giá trị truy vấn hoặc data frame

### 7.1. Query calculations: PromQL, LogQL và SQL

Với Prometheus, từ counter request ta có thể tính throughput:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Raw `http_requests_total` là **số đếm tích lũy**; query mới trả **requests/second**. Đổi unit của raw counter sang “requests/s” **không** tương đương việc sử dụng `rate()`.

Loki có metric query:

```logql
sum by (service) (
  rate({service="checkout", environment="prod"} |= "timeout" [5m])
)
```

Query trả **log lines/second** được tính từ log records; khác với query log thô chỉ trả từng dòng. Chỉ đổi unit trên Logs panel không thể biến một dòng văn bản thành tốc độ log.

Ví dụ PostgreSQL trong Grafana:

```sql
SELECT
  service,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600)
    * 100.0 / NULLIF(COUNT(*), 0) AS error_percent
FROM http_requests
WHERE $__timeFilter(created_at)
GROUP BY service;
```

Đây là query SQL giả định, không phải cú pháp chung cho mọi data source. Vì đã nhân **100**, field `error_percent` có miền **0–100** và nên dùng Percent (0–100); nếu muốn miền 0–1, bỏ `*100.0` và đặt Unit (0.0–1.0). `NULLIF` tránh chia cho 0, nhưng query vẫn cần nguồn/bản ghi có nghĩa. Bảng và cột là ví dụ cần xác minh khi triển khai.

### 7.2. Calculate field: phép tính tạo field mới

Giả sử data frame đã có:

| service | error_ratio |
|---|---:|
| checkout | 0.025 |
| catalog | 0.004 |

Nếu sử dụng transformation **Add field from calculation** (hoặc chức năng tính field tương đương) để nhân `error_ratio × 100`, frame có thêm field `error_percent`:

| service | error_ratio | error_percent |
|---|---:|---:|
| checkout | 0.025 | **2.5** |
| catalog | 0.004 | **0.4** |

Đây là **giá trị dữ liệu mới ở tầng kết quả panel**, không chỉ là đổi format. Unit của `error_percent` là Percent (0–100). Nếu tiếp tục dùng Percent (0–1), kết quả sẽ lại bị nhân phần trăm khi hiển thị.

**Khi nào cần phép tính thật?** Khi kết quả mới sẽ được dùng trong phép tính tiếp, join, so ngưỡng với dữ liệu khác đã chuẩn hóa, export có số theo miền yêu cầu hoặc công thức nghiệp vụ thực sự đổi. Nếu chỉ cần người xem nhìn “2,5%”, đặt Unit đúng trên raw `0.025` là đủ và ít rủi ro hơn.

### 7.3. Reduce: nhiều điểm thành một đại diện

Một query Range có thể trả các giá trị error ratio:

| time | error_ratio |
|---|---:|
| 10:00 | 0.010 |
| 10:05 | 0.050 |
| 10:10 | 0.015 |
| 10:15 | 0.025 |

Nếu Stat/Gauge dùng phép giảm (Reduce):

- **Last = 0.025**: giá trị cuối trong series.
- **Max = 0.050**: đỉnh cao nhất trong các điểm được xét.
- **Mean = 0.025**: trung bình đơn giản của bốn giá trị ở ví dụ này.

Cùng Unit Percent (0–1), chúng hiển thị lần lượt **2,5%**, **5,0%**, **2,5%**, nhưng **ý nghĩa khác nhau**. `Mean` của các error ratio tại từng bước không nhất thiết bằng **tổng lỗi / tổng requests** của toàn khoảng nếu lưu lượng khác nhau giữa các thời điểm. Nếu mục tiêu là tỷ lệ lỗi cả khoảng, phải tính đúng tử/mẫu theo cùng population và cửa sổ, không trông chờ Reduce Mean tự làm đúng.

### 7.4. Convert field type: thay cấu trúc/kiểu, không chỉ cách in

Ví dụ data source trả `"42"` là **string**; Grafana transformation `Convert field type` có thể parse thành **number** 42. Khi chuyển kiểu, giá trị dùng cho tính toán và filter thay đổi từ chuỗi sang số; chuỗi không hợp lệ có thể trở thành null.

Tương tự, parse timestamp text thành **time** cần định dạng và timezone phù hợp; một chuỗi trông giống ngày tháng không tự là timestamp chính xác. Không gọi Convert field type là “chỉ làm đẹp” vì bước này có thể làm mất thông tin hoặc tạo giá trị không hợp lệ khi parsing sai.

### 7.5. Group, join và filter

**Group by** có thể cộng nhiều pod thành một service; **Join by field** ghép hai bảng theo khóa; **Filter data by values** loại những hàng không thỏa điều kiện. Chúng tác động đến **tập dữ liệu của panel**, không chỉ màu/nhãn.

Ví dụ: cộng CPU `cores` của ba pod có thể cho tổng cores dùng, nhưng lấy trung bình ba **p95 latency** của pod không ra p95 toàn service. Chọn phép tổng hợp phải dựa trên toán học của đại lượng chứ không dựa vào transformation có sẵn.

## 8. Phân biệt dữ liệu raw, giá trị sau transform và giá trị hiển thị

Một quy trình kiểm chứng nên đối chiếu **ba cột khái niệm**:

| Cấp kiểm chứng | Ví dụ với 5xx ratio | Nó giúp phát hiện điều gì? |
|---|---|---|
| **Query response / giá trị từ backend** | `0.025` | Query trả đúng miền 0–1 không? |
| **Data frame sau transformations** | `0.025` hoặc `2.5` nếu đã nhân 100 | Có phép Calculate/Reduce/Join/filter nào thay số? |
| **Giá trị hiển thị** | `2,5%`, `3%`, hoặc `Cảnh báo` | Formatter/mapping/threshold có làm người xem hiểu sai? |

**Trình tự nên làm:**

1. Chạy query trong **Explore**; kiểm tra time range, labels, source và giá trị số thực.
2. Trong Panel editor, chuyển sang **Table/Inspect** để xem các field và số liệu nhận được.
3. Xem danh sách **Transformations**, tạm kiểm tra kết quả trước/sau từng bước nếu UI cho phép.
4. Mở **Query inspector** để so query/request/response mà plugin gửi và trả về (tính năng và vị trí tùy version).
5. Kiểm tra **Field standard options + Overrides** để biết unit, decimals, mapping, threshold áp cho field nào.
6. So hình ảnh trong Stat/Gauge/Time series với các giá trị trên; thử một giá trị biên và một trường hợp No data.
7. Lưu mô tả panel ghi rõ đại lượng raw, công thức, reduce, unit và nghĩa của màu.

Trong một số phiên bản Grafana, phần Inspect Data có tùy chọn áp/bỏ transformations; mặc định hoặc nhãn nút có thể khác. Đừng giả định bảng Inspect luôn là “dữ liệu gốc” nếu panel đang có biến đổi. Query inspector và việc chạy query tối thiểu trong Explore là cách đối chiếu độc lập.

## 9. Những bẫy thường gặp với metrics, logs và traces

### 9.1. Prometheus: counter không trở thành rate nhờ đổi unit

`http_requests_total = 900000` là tổng tích lũy của counter tại một thời điểm. Nếu đặt unit “requests/s” cho field raw, Grafana chỉ **gắn cách trình bày** theo requests/s; nó không tính tốc độ.

Muốn rate cần một query như `rate(http_requests_total[5m])` sau khi xác minh metric là counter; muốn tổng số request trong 30 phút có thể dùng `increase(counter[30m])` với ngữ nghĩa ước lượng và reset của counter. Thay unit không tương đương đổi công thức.

### 9.2. Gauge CPU cores không thành CPU percent nếu thiếu mẫu số

Giả sử `rate(container_cpu_usage_seconds_total[5m])=0.8`. Giá trị này thường được diễn giải là **0,8 CPU cores**. Muốn tỷ lệ CPU so quota 2 cores, phải có dữ liệu quota đáng tin và phép tính `0.8/2 = 0.4` (40%). Chọn Unit Percent (0–1) cho raw 0.8 sẽ hiển thị 80%, nhưng đó là **80% của cái gì?** Nếu không có denominator, phần trăm ấy không có cơ sở.

### 9.3. Loki: đổi tên log level không chuyển logs thành metric

Một log event JSON như:

```json
{
  "service": "checkout",
  "level": "error",
  "message": "payment timeout",
  "trace_id": "4f2c8ab40ff14708a68237b613bad4d1"
}
```

Value mapping `error → "Lỗi"` chỉ đổi text hiển thị. Muốn biểu đồ tốc độ **số dòng log lỗi/giây**, cần LogQL metric query với `rate(...[5m])` và bộ lọc/nhãn thực; muốn **HTTP 5xx ratio**, cần thêm mẫu số request và instrumentation đo HTTP phù hợp. Một dòng log ERROR có thể phát sinh ngoài một request hoặc nhiều dòng cùng request.

### 9.4. Tempo: format duration của một span không tạo p95 toàn service

Trong Tempo, một trace có nhiều spans với thời lượng. Đổi cách hiện thời lượng từ seconds sang milliseconds giúp đọc span, nhưng không thể biến **một span 800 ms** thành **p95 latency 800 ms** của hàng nghìn request. p95 cần phép tổng hợp trên **phân phối mẫu** với cách thu thập và sampling phù hợp; có thể dùng histogram metrics đã được instrument hoặc pipeline sinh span metrics nếu hạ tầng hỗ trợ.

Ngoài ra, đổi display name của trace/span trong giao diện không thay các resource/span attributes mà TraceQL dùng để tìm kiếm. Nếu cần đồng nhất định danh `service` giữa nguồn, phải cấu hình telemetry và liên kết tương ứng.

## 10. Cấu hình panel minh họa: một query, ba cách hiển thị

Giả sử query Prometheus đã được kiểm chứng trả `error_ratio = 0.0248` cho checkout tại thời điểm đánh giá.

### Phương án A — Chỉ đổi cách hiển thị

Trong **Stat panel**:

- Value: `0.0248` (giữ nguyên).
- Unit: **Percent (0.0–1.0)**.
- Decimals: **2**.
- Display name: **Checkout · HTTP 5xx ratio**.
- Thresholds Absolute: 0.01 cảnh báo, 0.03 nghiêm trọng, theo chính sách **minh họa**.

Panel hiển thị khoảng **2,48%**, màu theo ngưỡng. **Không có phép nhân 100 thực sự trong data frame chỉ vì Unit được đặt Percent (0–1)**.

### Phương án B — Thay đổi dữ liệu ở tầng panel

Giữ query raw 0.0248 nhưng dùng transformation **Calculate field × 100** tạo `error_percent=2.48`, sau đó:

- Unit: **Percent (0–100)**.
- Thresholds Absolute: **1** và **3**.
- Decimals: **2**.

Người xem vẫn thấy **2,48%**. Tuy nhiên data frame sau transformation có một field số khác và downstream transforms sẽ làm việc với số 2.48; nếu không đổi thresholds từ 0.01/0.03 sang 1/3, ngưỡng sẽ sai.

### Phương án C — Thay đổi query ở backend

Thay biểu thức PromQL bằng `100 * (tử số/mẫu số)` để trả thẳng **2.48**; unit và ngưỡng giống phương án B. Bản ghi counter gốc tại Prometheus vẫn không đổi. Cách này có thể thuận tiện cho nhiều panel cần dùng cùng miền 0–100, nhưng phải thống nhất công thức và không nhân 100 lần nữa ở transformations.

| Tình huống | Query result | Frame sau transform | Hiển thị đúng | Threshold cảnh báo raw |
|---|---:|---:|---|---:|
| A: Format Percent 0–1 | 0.0248 | 0.0248 | 2,48% | 0.01 |
| B: Calculate ×100 | 0.0248 | 2.48 | 2,48% | 1 |
| C: Query ×100 | 2.48 | 2.48 | 2,48% | 1 |

**Cùng một chữ “2,48%” không bảo đảm field số giống nhau.** Khi ghép nhiều series, thiết lập thresholds, export dữ liệu hoặc tạo alert rule, phải biết dữ liệu đang ở miền 0–1 hay 0–100.

## 11. No data, 0, NaN và số cũ: đừng “làm đẹp” để che lỗi

| Trường hợp | Ý nghĩa có thể có | Cách xử lý an toàn |
|---|---|---|
| **0** | Kết quả số thực sự bằng 0 theo query và telemetry hiện có | Hiển thị 0 nếu đã kiểm chứng nguồn |
| **Null/No data** | Query không trả giá trị/series hợp lệ | Ghi nhận thiếu dữ liệu; kiểm tra nhãn, time range, scrape/ingest |
| **NaN/Inf** | Phép tính không xác định, có thể do mẫu số 0 | Sửa công thức, xử lý trường hợp không xác định có chủ đích |
| **Giá trị cuối cũ** | Reduce Last/Last not null đang giữ điểm trước khi pipeline dừng | Hiển thị freshness hoặc kiểm tra timestamp/scrape |
| **Giá trị nhỏ bị làm tròn thành 0** | Formatter có quá ít chữ số | Tăng decimals, xem raw và ghi rõ ngưỡng phát hiện |
| **Mapping null thành “OK”** | Quy tắc hiển thị gây hiểu sai | Dùng “Không có dữ liệu” hoặc trạng thái riêng |

**Không nên dùng Value mapping/No value để biến null thành “Khỏe”.** Điều đó không khôi phục dữ liệu mất, chỉ khiến người trực không thấy pipeline đang gặp vấn đề. Đặc biệt với Grafana alerting, cần cấu hình No Data/Error trong alert rule thay vì dựa vào màu panel.

Một Stat dùng `Last not null` vẫn có thể hiển thị 0.5% khi mẫu cuối cách hiện tại 2 giờ. Nếu muốn chữ “hiện tại”, cần có điều kiện dữ liệu còn mới, cấu hình time range/rule đúng và một cách quan sát sức khỏe nguồn, không chỉ đổi Display name thành “Current”.

## 12. Ranh giới bảo mật và vận hành của tùy biến field

**Ẩn field, đổi tên, value mapping hay transformation chỉ là xử lý dữ liệu cho panel**, không thay cho:

- Quyền truy cập data source/folder/dashboard do Grafana và backend/gateway quản lý.
- Kiểm soát tenant, phạm vi truy vấn và việc loại bỏ PII/secrets ở backend hoặc pipeline.
- Phân quyền chỉnh sửa dashboard, quản lý phiên bản và provisioning để hạn chế sửa ngưỡng/mapping production không qua review.

Ví dụ bảng có `user_email` cùng `error_ratio`. Dùng **Organize fields** để ẩn email khỏi bảng **không nên được coi là biện pháp bảo vệ PII**, vì dữ liệu có thể vẫn được trả trong response/query inspector, được export hoặc xuất hiện qua data links tùy cấu hình. Cần loại bỏ hoặc kiểm soát field nhạy cảm **ở nguồn/query và quyền truy cập**.

Tương tự, nếu dashboard được provision từ JSON/config, các `fieldConfig.defaults` và `fieldConfig.overrides` có thể được định nghĩa qua mã; thay đổi UI có thể bị cấu hình provisioning ghi đè. Khi cập nhật unit hoặc thresholds, hãy sửa đúng nguồn sự thật của dashboard, review sự khác nhau giữa **formatting** và **query/transformations**, rồi kiểm chứng cùng bộ số liệu mẫu.

## 13. Quy trình kiểm tra nhanh khi số trên panel “thay đổi bất ngờ”

```mermaid
flowchart TD
    A[Giá trị trên panel trông khác]
    B{Query trong Explore<br/>trả số raw như kỳ vọng?}
    C[Kiểm tra nguồn, nhãn,<br/>time range và query]
    D{Data frame sau transform<br/>còn cùng giá trị?}
    E[Kiểm tra Calculate, Reduce,<br/>Group, Join, Convert type]
    F{Chỉ phần hiển thị khác?}
    G[Kiểm tra Unit, Decimals,<br/>Display name, mappings,<br/>thresholds, overrides]
    H[Đối chiếu query/frame/display<br/>và mô tả đại lượng]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F
    F -->|Có| G
    F -->|Không rõ| H
    C --> H
    E --> H
    G --> H
```

### Checklist trước khi lưu dashboard

- [ ] Có thể mô tả đại lượng, nguồn đo, population, time range và unit raw?
- [ ] Unit đúng **miền dữ liệu** (0–1 so với 0–100, seconds so với milliseconds)?
- [ ] Decimals chỉ phục vụ đọc dễ hơn, không che số rất nhỏ thành 0?
- [ ] Display name không tự nhận là đã đổi metric/label ở backend?
- [ ] Overrides match đúng field và không áp màu/unit nhầm cho field khác?
- [ ] Thresholds Absolute được nhập theo **raw value** hay theo giá trị đã transform đúng?
- [ ] Value mappings giữ riêng No data, 0 và trạng thái lỗi?
- [ ] Nếu dùng Calculate/Reduce/Join, đã kiểm chứng giá trị mới và phép tổng hợp?
- [ ] Không hiểu màu đỏ/xanh của panel là hệ thống alerting đã được cấu hình?
- [ ] Dữ liệu nhạy cảm được bảo vệ tại nguồn/quyền, không chỉ ẩn bằng UI?
- [ ] Đã so query raw, data frame, giá trị hiển thị và thử giá trị biên?
- [ ] Mô tả dashboard/provisioning ghi rõ trường nào đã thay công thức, trường nào chỉ đổi format?

## 14. Bài thực hành: một lỗi định dạng, một phép tính thật

**Bối cảnh giả định:** Dashboard checkout tại môi trường `prod` sử dụng Prometheus có counter `http_requests_total` với labels `service`, `environment`, `status`. Loki có logs JSON với `level` và `trace_id`; Tempo lưu traces. Nhóm trực phát hiện panel `Checkout 5xx` hiển thị 0,025% trong khi truy vấn trả raw 0.025.

### Phần A — Nhận diện lỗi định dạng

1. Trong **Explore**, chạy query tính 5xx ratio đúng tử/mẫu và khoảng rate. Ghi lại raw `0.025`.
2. Trong Stat panel, xem Unit hiện tại. Giải thích vì sao **Percent (0–100)** hiển thị 0,025%, trong khi **Percent (0.0–1.0)** hiển thị 2,5%.
3. Sửa Unit đúng, giữ nguyên query; chụp/ghi hai số raw và formatted. Đây là **formatting**, không phải query mới.
4. Đổi Decimals 2 → 1 → 0, giải thích vì sao số hiển thị khác nhưng giá trị raw vẫn 0.025.
5. Đặt threshold Absolute cảnh báo 1% và nghiêm trọng 3%; nêu raw threshold phù hợp với query 0–1 là **0.01, 0.03**.

### Phần B — Thực hiện phép tính thật

6. Tạo field mới `error_percent = error_ratio × 100` bằng Calculate field nếu phiên bản hỗ trợ.
7. Chọn Percent (0–100), threshold Absolute 1 và 3; so kết quả với phần A. Giải thích vì sao cả hai hiển thị 2,5% nhưng **giá trị sau transformation khác nhau**.
8. Đổi Reduce từ Last sang Max trong khoảng chứa một spike; ghi số đổi là do **phép Reduce**, không phải formatter.
9. Xóa/bỏ transformation Calculate và chỉ đổi Unit mà không cập nhật thresholds; phát hiện vì sao màu cảnh báo sai.

### Phần C — Kiểm chứng với dữ liệu đa tín hiệu

10. Tạo Table có `service`, `error_ratio` và `p95_seconds`. Dùng overrides để đặt Percent (0–1) cho ratio và seconds cho latency; giải thích vì sao không dùng cùng unit cho cả hai.
11. Trong Loki, xem một log ERROR và thử mapping hiển thị `error → “Lỗi”`. Phân biệt đổi text này với metric query `rate(...)` tính log lines/s.
12. Mở một trace Tempo có duration và đổi formatter duration nếu UI hỗ trợ; giải thích vì sao điều đó không tạo p95 latency của toàn dịch vụ.
13. Thử trường hợp `No data`/Last not null với giá trị cũ: đề xuất thông báo rõ ràng, không mapping thành “OK”.
14. Trình bày đường drilldown khi 5xx ratio cao: Stat/Time series → Loki logs cùng service/time range → Tempo theo trace ID; kiểm tra quyền người xem và provisioning.

### Tiêu chí đánh giá

| Năng lực | Dấu hiệu đạt |
|---|---|
| Phân biệt tầng dữ liệu | Nêu được raw backend, query result, data frame sau transform, formatted display |
| Unit và decimals | `0.025` có thể hiển thị 2,5% mà không cần nhân query |
| Giá trị mới | Calculate ×100 trả raw mới `2.5`, dùng Percent (0–100) |
| Thresholds | Biết 0.01/0.03 khác 1/3 do miền giá trị |
| Reduce | Last/Max/Mean là phép tính có ý nghĩa khác nhau |
| Overrides | Unit/định dạng theo từng field, không áp nhầm |
| An toàn | Không giấu No data bằng mapping hoặc ẩn PII chỉ bằng UI |
| Liên kết tín hiệu | Không nhầm formatting log/trace với tính metric từ log/trace |

## 15. Tự kiểm tra

1. Raw `0.018` là tỷ lệ HTTP 5xx. Chỉ cần hiển thị 1,8%: sửa Unit hay nhân 100 trong query? Cách nào làm data frame thay số?
2. Raw `0.4` là CPU cores. Tại sao đặt Unit Percent (0.0–1.0) để hiện 40% có thể sai?
3. `Decimals=0` làm tỷ lệ lỗi 0,4% hiển thị 0%. Có thể kết luận dịch vụ không lỗi không?
4. Mapping `up=1` sang `OK` có thay `up` raw không? Từ `up=1` có kết luận mọi request đều thành công không?
5. Một Gauge có raw 0.85, đặt Min=0, Max=1 rồi đổi Max=2. Giá trị số có thay không? Người xem có thể hiểu nhầm điều gì?
6. Một Stat hiện “Last=2%”, còn Time series có spike 10%. Nếu đổi Stat sang Max thì có phải query raw thay không? Giá trị hiển thị đại diện điều gì?
7. Tại sao khi dùng transformation nhân 100 phải đổi cả Unit lẫn thresholds?
8. Vì sao ẩn cột email trong Table không thay thế kiểm soát truy cập dữ liệu?

**Gợi ý:** (1) Unit 0–1 chỉ đổi cách hiển thị, nhân 100 tạo giá trị mới; (2) thiếu quota/capacity; (3) không, phải xem raw; (4) không, `up` chỉ thể hiện scrape target; (5) số raw không đổi nhưng mức trên thang thay; (6) Reduce thay đại diện, không đổi mẫu backend; (7) miền raw đổi 0–1 sang 0–100; (8) data vẫn có thể tồn tại trong query/response.

## 16. Ghi nhớ

**Đổi định dạng (field configuration)** là làm số liệu **được trình bày khác**: unit, decimals, display name, color, thresholds, min/max và value mappings. **Thay đổi giá trị dữ liệu ở tầng kết quả** là tính toán hoặc xử lý số/field: PromQL `rate/ratio`, LogQL `count_over_time/rate`, SQL calculations, Grafana transformations như Calculate field, Reduce, Group by, Join và Convert field type. Hai nhóm thao tác có thể cho **cùng text trên màn hình** nhưng khác dữ liệu dùng cho phép tính tiếp hoặc alert. Khi thiết kế dashboard Grafana cho metrics–logs–traces, luôn kiểm chứng **raw → query → frame → display**, giữ đúng đơn vị và mẫu số, hiển thị trung thực `No data`, và không dùng màu/format để thay thế alerting hoặc phân quyền.
