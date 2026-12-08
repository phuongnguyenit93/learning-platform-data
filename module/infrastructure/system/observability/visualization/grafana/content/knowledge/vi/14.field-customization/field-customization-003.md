# Thiết lập min, max và giá trị hiển thị khi thiếu dữ liệu

Một dashboard Grafana có thể hiển thị thanh Gauge “CPU 95%”, bảng lỗi “0%” và một ô Stat “N/A”. Nhưng người xem chỉ có thể tin những con số ấy khi biết **phạm vi thang đo**, **đơn vị của dữ liệu** và **ý nghĩa của trạng thái thiếu dữ liệu**. Một tỷ lệ `0.95` đặt nhầm đơn vị phần trăm có thể bị đọc thành 0,95% hoặc 95%; một latency 2.500 ms với Max 1.000 ms có thể làm thanh Gauge đầy mà không cho thấy mức vượt; một mẫu bị mất hiển thị thành “0” có thể khiến người trực tưởng hệ thống đã hết lỗi.

Bài này thuộc chương **Tùy biến trường** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong module, người học thiết kế dashboard và truy vấn metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm là các **Field standard options**, đặc biệt **Min**, **Max** và **No value**, cùng cách thiết kế field overrides để các panels thể hiện dữ liệu một cách trung thực.

Sau bài học, bạn có thể:

- Giải thích khác biệt giữa **giá trị nguồn**, **đơn vị**, **thang hiển thị Min/Max**, **thresholds** và **trạng thái không có giá trị**.
- Chọn Min/Max phù hợp cho tỷ lệ, phần trăm, số đếm, latency, dung lượng, gauge và time series.
- Phân biệt tự động xác định thang đo, giới hạn cố định, tùy chọn tính giới hạn theo từng field và các tùy chọn trục thuộc loại panel cụ thể.
- Dùng **No value** và **Value mappings** để hiện “Chưa có dữ liệu” thay vì đánh đồng null, series rỗng và số 0 hợp lệ.
- Cấu hình overrides theo tên/kiểu trường mà không vô tình áp dụng một Min/Max cho các đại lượng có đơn vị khác nhau.
- Kiểm chứng hành vi trong Stat, Gauge, Bar gauge, Table, Time series và trong tình huống cảnh báo.
- Thử các trường hợp biên rồi ghi lại kết quả đủ để người khác tái hiện.

## 1. Phân biệt dữ liệu và cách hiển thị trước khi chỉnh field

Grafana nhận dữ liệu từ nguồn dưới dạng các **data frames** có field và values. Sau đó, panel áp dụng **transformations**, **field options**, **overrides** và cách vẽ riêng của visualization. Bốn lớp này liên quan nhưng không đồng nhất.

```mermaid
flowchart LR
    A["Nguồn: Prometheus / Loki / Tempo"] --> B["Query: số, series, bảng"]
    B --> C["Data frames + transformations"]
    C --> D["Field options: Unit, Min, Max, No value"]
    D --> E["Visualization: Stat / Gauge / Table / Time series"]
    E --> F["Người trực đọc kết quả"]
    G["Thresholds / value mappings / overrides"] --> D
```

Ví dụ Prometheus query trả số `0.072`, nghĩa là **7,2%** nếu chỉ số được định nghĩa dưới dạng tỷ lệ từ 0 đến 1. Grafana có thể:

- Định dạng số thành `7.2%` bằng unit phù hợp.
- Đặt Min = `0`, Max = `1` để Gauge biểu diễn 7,2% của toàn thang.
- Tô màu vàng/đỏ theo thresholds phù hợp với mục tiêu vận hành.
- Hiển thị thông báo thay thế nếu query không có giá trị dùng được.

Những thao tác này **không tự thay công thức** `errors / requests` được tính ở Prometheus. Một giá trị được hiển thị trông hợp lý có thể vẫn sai nếu tử số, mẫu số, nhãn hoặc khoảng thời gian của query không đúng.

| Khái niệm | Ví dụ | Vai trò | Không được hiểu thành |
| --- | --- | --- | --- |
| **Giá trị dữ liệu** | `0.072` | Kết quả query hoặc phép tính | Tự mang đơn vị phần trăm nếu chưa định nghĩa |
| **Unit** | Percent (0.0–1.0) | Định dạng/diễn giải đơn vị trên màn hình | Tự tính lại tỷ lệ từ counter |
| **Min/Max** | `0` và `1` | Đặt giới hạn thang hiển thị cho field/panel áp dụng | Ràng buộc backend chỉ cho trả giá trị trong khoảng |
| **Thresholds** | Vàng từ 2%, đỏ từ 5% | Phân loại/tô màu giá trị theo điều kiện | Grafana-managed alert rule đã được tạo |
| **No value** | “Chưa có dữ liệu” | Văn bản thay thế khi không có giá trị hiển thị phù hợp | Dữ liệu nguồn đã được bù hoặc tính lại |
| **Value mappings** | `null → “Không xác định”` | Ánh xạ các giá trị/trạng thái thành chữ/màu có chủ đích | Tạo sample thật hoặc sửa query |
| **Transformation** | Add field, Join, Reduce | Có thể thay cấu trúc và giá trị đầu vào panel | Đồng nghĩa định dạng field |

**Nguyên tắc:** nếu câu hỏi là **“số được tính như thế nào?”**, kiểm tra query và transformations. Nếu câu hỏi là **“số ấy được đọc như thế nào?”**, kiểm tra unit, Min/Max, mapping và visualization.

## 2. Min và Max có tác dụng gì?

Các tùy chọn **Min** và **Max** trong cấu hình trường thường đặt giới hạn dưới và trên của **thang hiển thị**. Chúng đặc biệt rõ trong Gauge, Bar gauge, các cách tô gauge trong Table và những visualization sử dụng giới hạn để tính mức lấp đầy hoặc phạm vi trục.

Ví dụ một gauge tỷ lệ sử dụng:

```text
Giá trị dữ liệu:     0.75
Unit:               Percent (0.0–1.0)
Min:                0
Max:                1
Hiển thị dự kiến:    75%
Thanh gauge:        khoảng 75% thang
```

Nếu đặt nhầm Max = `100` trong khi dữ liệu vẫn từ 0 đến 1, thanh Gauge chỉ lấp khoảng **0,75%** thang dù nhãn có thể hiển thị 75%. Ngược lại, nếu query trả giá trị `75` theo thang 0–100 nhưng bạn đặt Max = `1`, thanh dễ bị đầy từ rất sớm.

### 2.1. Min/Max không phải phép lọc dữ liệu

Đặt Min = 0, Max = 100 trên một field latency đang có giá trị 250 ms **không tự biến 250 thành 100** trong Prometheus. Tuy nhiên, visualization có thể **bão hòa**, cắt phần vẽ, thu gọn hoặc vẽ giá trị ở ngoài vùng mong muốn tùy loại panel và phiên bản. Vì vậy:

- Không suy luận rằng số thực chỉ tối đa bằng Max.
- Kiểm tra raw value trong Explore/Inspect Data khi thanh Gauge chạm trần.
- Nếu giá trị có thể vượt Max, dùng hiển thị chữ rõ ràng, cảnh báo vượt thang và thang hợp lý.
- Không dùng Min/Max để sửa phép đo sai hoặc dữ liệu không hợp lệ.

**Ví dụ:** p95 latency thực tế là **2.500 ms** nhưng Gauge bị đặt Max = **1.000 ms**. Thanh đầy cho thấy giá trị ở hoặc trên trần vẽ, không cho biết “p95 = 1.000 ms”. Tên, số hiển thị và tooltip phải làm rõ giá trị thực; để điều tra độ trễ, Time series với trục phù hợp thường tốt hơn một Gauge có giới hạn chặt.

### 2.2. Cân nhắc miền giá trị của đại lượng

| Đại lượng | Dữ liệu gốc | Min/Max nên cân nhắc | Ghi chú |
| --- | --- | --- | --- |
| Tỷ lệ lỗi dạng 0–1 | `0.05` = 5% | `0` đến `1` | Chọn unit Percent (0.0–1.0) |
| Tỷ lệ lỗi dạng 0–100 | `5` = 5% | `0` đến `100` | Chọn unit Percent (0–100) |
| Bộ nhớ sử dụng theo phần trăm | 0–100 nếu query nhân 100 | `0` đến `100` | Phải xác minh query trả theo thang nào |
| Độ lấp đầy queue có sức chứa cố định | 72 trên 100 slots | `0` đến `100` slots | Max nên phản ánh sức chứa **thật**, không phải số tùy chọn |
| Số request đang xử lý (in-flight) | Gauge nguyên | `0` và Max khi biết giới hạn | Nếu không có giới hạn vật lý, tránh đặt trần tùy tiện |
| CPU utilization mỗi core | Tùy công thức | 0–1 hoặc 0–100 | Tránh nhầm tổng CPU nhiều cores với % một core |
| Latency p95 | ms hoặc giây | Thường Min `0`, Max theo ngữ cảnh | Không dùng Max làm trần che outliers |
| Delta/lợi nhuận hoặc nhiệt độ | Có thể âm | Min có thể âm | Cố định Min = 0 sẽ giấu phần âm |
| Counter tích lũy | Tăng theo vòng đời và reset | Không có trần tổng cố định dễ đúng | Nên vẽ `rate/increase` cho hoạt động vận hành |

Giới hạn tốt phụ thuộc câu hỏi: với **Gauge phần trăm**, thang cố định 0–100% giúp so sánh; với **latency**, cố định trần quá thấp có thể che mức độ sự cố; với **delta** mang dấu âm, thang từ 0 là sai.

## 3. Tự động hay cố định Min/Max?

Trong nhiều visualization, Grafana có thể tự tính phạm vi từ dữ liệu. Tùy phiên bản và loại panel, các tùy chọn liên quan có thể gồm **Min**, **Max**, **Field min/max** hoặc giới hạn trục như **Soft min/Soft max**. Cần phân biệt mục đích thay vì cho rằng chúng giống nhau.

### 3.1. Thang tự động

Khi hệ thống tự chọn thang theo dữ liệu hiện thấy, biểu đồ thường tận dụng tốt diện tích. Tuy nhiên, hai Gauge có thể cùng “đầy 80%” dù một field là 8/10 và field kia là 80/100, nếu mỗi field được chuẩn hóa theo phạm vi riêng.

**Ưu điểm:** thấy rõ biến động trong dữ liệu hiện có.

**Nhược điểm:** thay time range hoặc thay dữ liệu có thể làm thang biến đổi, khiến so sánh trực quan giữa panels/fields khó chính xác.

### 3.2. Thang cố định

Thiết lập **Min/Max cố định** phù hợp khi có một miền giá trị tự nhiên hoặc ngưỡng so sánh đã được xác định: phần trăm 0–100, một queue có sức chứa cụ thể, dung lượng đã biết, hoặc thang SLO được nhóm thống nhất.

Ưu điểm của thang cố định là **màu/độ dài thanh có thể đối chiếu giữa các đối tượng**. Nhược điểm là khi giá trị vượt miền, thanh có thể bão hòa và không còn thể hiện mức vượt. Do đó cần kiểm tra con số thực tế và hiển thị trạng thái vượt giới hạn.

### 3.3. Field min/max theo từng field

Trong các visualization có tùy chọn **Field min/max**, phạm vi có thể được tính riêng cho từng field/series thay vì dùng chung một min/max. Điều này hữu ích khi nhiều series có đơn vị hoặc mức biến động rất khác nhau, nhưng cũng dễ gây **ảo giác tương đương**.

Ví dụ:

| Service | Queue depth thực | Max tính theo dữ liệu hiện có | Độ đầy dự kiến |
| --- | ---: | ---: | --- |
| checkout | 100 | 100 | 100% |
| payment | 5 | 5 | 100% |

Nếu mỗi service tự chọn Max theo đỉnh hiện có, hai thanh cùng đầy nhưng độ lớn khác nhau 20 lần. Đối với bảng ưu tiên vận hành, chọn **thang dùng chung** khi muốn người trực so giá trị tuyệt đối, hoặc ghi rõ mỗi field đang có thang riêng.

### 3.4. Soft min/max không đồng nghĩa hard Min/Max

Ở một số panel như Time series, **Soft min** và **Soft max** là gợi ý giới hạn trục: chúng có thể giúp trục bao gồm một miền mong muốn nhưng vẫn mở rộng khi dữ liệu vượt ra ngoài. Ngược lại, các giới hạn cứng hoặc Standard options Min/Max có thể định hình vùng hiển thị chặt hơn tùy panel.

Đừng giả định mọi loại panel đều có cùng tên hoặc hành vi. Khi triển khai, ghi:

1. Đây là **field Min/Max**, **axis Min/Max** hay **Soft min/max**?
2. Giá trị thực vượt Max được hiển thị thế nào?
3. Thang áp dụng cho toàn panel hay riêng từng field?
4. Đổi time range có làm phạm vi tự động thay đổi không?

**Kiểm chứng:** sử dụng một giá trị cố ý vượt trần trong dữ liệu lab, quan sát số gốc, trục và thanh gauge. Không dùng hệ thống production để tạo tải bất thường.

## 4. Ví dụ PromQL: biết thang trước khi chọn unit

### 4.1. Tỷ lệ HTTP 5xx ở thang 0–1

Giả sử Prometheus có counter ví dụ `http_requests_total` với labels `service`, `environment`, `status`. Query tỷ lệ lỗi:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[$__rate_interval]
  )
)
```

Kết quả `0.072` nghĩa **7,2%** khi tổng request trong cửa sổ phù hợp và mẫu số dương. Với Stat/Gauge:

| Tùy chọn | Cấu hình minh họa |
| --- | --- |
| Unit | Percent (0.0–1.0) |
| Min | `0` |
| Max | `1` |
| Decimals | `1` hoặc `2` tùy nhu cầu |
| No value | “Chưa đủ dữ liệu” |
| Thresholds ví dụ | Mức cảnh báo theo SLO thực tế; trong lab có thể dùng 2% và 5% |

**Trường hợp lỗi:** nếu tử số và mẫu số không cùng bộ lọc, unit/Min/Max sẽ không thể sửa một tỷ lệ đã tính sai. Nếu mẫu số bằng 0, kết quả có thể không hữu hạn hoặc rỗng, không nên dùng No value = `0%` để trông có vẻ bình thường.

Nếu thay query thành `100 * ratio`, kết quả sẽ ở thang 0–100. Khi đó **đổi cả Unit/Min/Max** cho phù hợp, không chỉ đổi nhãn.

### 4.2. CPU utilization minh họa

Với node-exporter, counter `node_cpu_seconds_total` có labels `instance`, `cpu`, `mode`. Một cách ước lượng phần CPU **không idle trung bình trên các core** của mỗi instance là:

```promql
1 - avg by (instance) (
  rate(
    node_cpu_seconds_total{
      mode="idle"
    }[5m]
  )
)
```

Với các instance được instrument đúng, giá trị thường được diễn giải theo thang **0–1**; ví dụ `0.83` ≈ 83% thời gian không idle trung bình. Có thể chọn Min = 0, Max = 1 và unit Percent (0.0–1.0).

Không nhầm biểu thức này với **tổng số CPU cores đang tiêu thụ**. Một query khác có thể trả giá trị lớn hơn 1 nếu cộng nhiều cores; đặt Max = 1 cho chỉ số số lõi tiêu thụ sẽ gây hiểu nhầm. Các phép đo CPU có giới hạn khác nhau tùy nhãn, mục tiêu và cách aggregate.

### 4.3. Gauge bộ nhớ: phần trăm và bytes

Nếu Prometheus có các gauge bộ nhớ phù hợp từ node-exporter:

```promql
1 -
(
  node_memory_MemAvailable_bytes
  /
  node_memory_MemTotal_bytes
)
```

Với vector matching phù hợp trên cùng instance, kết quả là tỷ lệ bộ nhớ **không còn available** theo nghĩa của hai metric đó; đây không đồng nghĩa hoàn toàn với tất cả khái niệm “used memory” của hệ điều hành.

Nếu hiển thị **tỷ lệ**: Unit Percent (0.0–1.0), Min = 0, Max = 1.

Nếu hiển thị **bytes available** trực tiếp: Unit bytes, Min = 0, còn Max có thể dựa trên `MemTotal` của đúng instance khi muốn biểu diễn dung lượng. Không đặt Max = 1 cho một field mà query đang trả nhiều tỷ bytes.

### 4.4. Latency không nên lấy trần hiển thị làm định nghĩa

Một query p95 từ classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="lab"
      }[$__rate_interval]
    )
  )
)
```

Metric ví dụ dùng đơn vị **giây**, không phải mili giây. Nếu kết quả `1.4`, đó là **1,4 giây** hoặc 1.400 ms. Trong Time series, đặt Unit dạng duration/seconds phù hợp, Min = 0 và cân nhắc Soft max khi muốn vẫn thấy những điểm vượt kỳ vọng. Trong Gauge giới hạn ở 1 giây, phải cho người trực biết số thật **vượt thang** chứ không được gọi là “1 s tối đa của hệ thống”.

## 5. No value: thay nhãn hiển thị, không tạo phép đo

**No value** trong Standard options cho phép chọn văn bản sẽ xuất hiện ở những vị trí panel không có giá trị hiển thị. Ví dụ “N/A”, “Chưa có mẫu”, “Không xác định” hoặc dấu “—”. Đây là **quy tắc trình bày**, không phải sửa dữ liệu gốc.

### 5.1. Phân biệt bốn tình huống

| Trạng thái | Ví dụ | Ý nghĩa | Nên hiện gì? |
| --- | --- | --- | --- |
| **Giá trị số 0 hợp lệ** | Counter lỗi được đo đủ, `rate = 0` | Có dữ liệu và không ghi nhận lỗi theo phép đo | `0` hoặc `0%` với unit đúng |
| **Trường có `null`** | Table có hàng service nhưng trường latency null | Hàng hiện diện, trường không có giá trị dùng được | “Chưa có số đo” hoặc “—” |
| **Không có series/frame** | Selector không khớp, target biến mất | Query không trả đối tượng cần đọc | “No data”/trạng thái không có dữ liệu; xem nguyên nhân |
| **`NaN` hoặc giá trị không hữu hạn** | `0/0`, phép chia không xác định | Kết quả toán học không hợp lệ cho KPI | “Không xác định” hoặc trạng thái đặc biệt đã kiểm tra |

Trong Grafana, **No value** không được bảo đảm sẽ xử lý identically mọi trường hợp: một panel không có frame, một field null, một số NaN, query error hoặc series không tồn tại có thể đi qua những đường xử lý khác nhau. Hãy **kiểm tra trực tiếp** trong visualization/version đang dùng.

Đặc biệt, **No data** khác **Error**: query trả rỗng không giống query bị timeout, sai quyền hay lỗi backend. Một chuỗi “N/A” trên Stat không giải thích được nguyên nhân, nên dashboard vận hành cần có thêm tín hiệu freshness/scrape hoặc thông báo lỗi rõ ràng.

### 5.2. Chọn chữ thay thế theo ngữ nghĩa

| Trường hợp | Chuỗi khuyến nghị | Chuỗi nên tránh |
| --- | --- | --- |
| p95 không đủ quan sát để tính | “Chưa có dữ liệu p95” | “0 ms” |
| Tỷ lệ lỗi khi mẫu số không hợp lệ | “Không xác định” | “0% lỗi” |
| Gauge queue bị mất sample | “Không có mẫu mới” | “Queue rỗng” |
| Service không có series nhưng được kỳ vọng | “Thiếu telemetry” **chỉ khi đã kiểm chứng** | “Offline” nếu chưa có bằng chứng |
| Một field bảng chưa có metadata | “—” hoặc “Chưa khai báo” tùy nguồn | “Không tồn tại” nếu chưa xác minh |

Không đặt No value thành “Healthy”, “OK” hoặc số 0 để ẩn các khoảng thiếu dữ liệu. Cách này đặc biệt nguy hiểm với latency, error rate, availability và các chỉ số quyết định việc gọi người trực.

### 5.3. No value khác Value mappings

**Value mappings** cho phép ánh xạ giá trị hoặc loại trạng thái theo các quy tắc, ví dụ giá trị cụ thể, khoảng số, regex hoặc **special values** như Null/NaN khi phiên bản hỗ trợ. Một mapping `0 → “Không có lỗi được đo”` có thể hữu ích với counter đã xác minh; một mapping `null → “Chưa có phép đo”` phù hợp hơn khi thiếu dữ liệu.

Trong thực hành:

1. Dùng **No value** để chọn fallback chung cho chỗ không có giá trị.
2. Dùng **Value mappings** khi muốn phân biệt nhiều trạng thái với chữ/màu/nhãn khác nhau.
3. Ghi rõ cái nào là **dữ liệu số gốc** và cái nào chỉ là **văn bản hiển thị**.
4. Thử cả null, không có series, NaN và query error để xác nhận quy tắc được áp dụng tại đúng đường hiển thị.

Nếu một mapping biến `null` thành “Healthy”, các panels đọc trường đó có thể trông an toàn dù nguồn quan sát bị lỗi. Ánh xạ giá trị là quyết định trải nghiệm đọc, không thể thay thế theo dõi chất lượng telemetry.

## 6. Xử lý thiếu dữ liệu trong Stat, Gauge, Table và Time series

Cùng một data frame có thể hiển thị khác nhau qua các visualization.

### 6.1. Stat: Last hay Last not null?

Stat thường cần một **calculation** (Reduce) để chọn giá trị đại diện:

- **Last:** lấy giá trị cuối của kết quả, có thể phản ánh null ở cuối nếu frame chứa null.
- **Last not null:** chọn giá trị cuối **không null** trong những điểm còn có, có thể là số đo từ nhiều phút trước.
- **Mean/Max/Total:** rút chuỗi theo phép tính khác, cần giải thích câu hỏi và đơn vị.

Nếu collector mất kết nối sau 10:15, Stat dùng **Last not null** có thể tiếp tục hiện p95 tại 10:15 khi dashboard đang ở 10:30. Dù không phải lỗi của phép reduce, **đọc nó là “p95 hiện tại” là sai**. Khi cần freshness, theo dõi timestamp sample cuối hoặc trạng thái thu thập bên cạnh.

Nếu query thực sự **không trả series nào**, phép Last not null cũng không thể tạo ra một số đo thật. No value hoặc trạng thái No data của panel có thể xuất hiện tùy cách reducer và visualization xử lý.

### 6.2. Gauge và Bar gauge: số và thang phải tương thích

Gauge dùng Min/Max để biểu diễn tỷ lệ lấp đầy. Ví dụ:

| Field | Giá trị thật | Min/Max | Hiển thị hợp lý |
| --- | ---: | --- | --- |
| Error ratio | `0.08` | 0–1 | 8% |
| Memory utilization | `0.92` | 0–1 | 92% |
| Queue depth | `75` | 0–100 slots | 75 slots trên sức chứa 100 |
| p95 latency | `2.5` giây | 0–1 giây (quá hẹp) | Phải thấy giá trị vượt thang; không diễn giải “đã đạt trần vật lý” |

Với **Bar gauge** có nhiều fields, phải phân biệt thang **dùng chung** và thang **từng field**. Khi hai thanh có đơn vị khác nhau, ví dụ requests/s và milliseconds, tốt hơn nên tách các cột/fields hoặc thiết kế riêng, tránh một thang duy nhất vô nghĩa.

Khi Gauge nhận No data, một chuỗi fallback có thể giúp người xem hiểu trạng thái, nhưng **không được tô màu như giá trị 0**. Kiểm tra cụ thể việc hiển thị empty gauge, placeholder hoặc màu theo mapping trên phiên bản hiện tại.

### 6.3. Table: một ô null không giống hàng không tồn tại

Giả sử Table ghép query traffic và query latency theo `service`:

| Service | Requests/s | p95 | Ghi chú |
| --- | ---: | ---: | --- |
| checkout | 120 | 800 ms | Có hai phép đo |
| catalog | 100 | — | Query latency không có giá trị |
| payment | — | — | Có hàng từ nguồn danh mục nhưng telemetry thiếu |

Với **outer join**, các hàng có thể được giữ và các ô không khớp có null. Với **inner join**, một hàng có thể biến mất hoàn toàn khi một phía thiếu. Thiết lập No value **chỉ thay văn bản tại ô trống**, không khôi phục hàng đã bị loại và cũng không chứng minh số liệu đang bằng 0.

Nếu muốn thấy các service **được kỳ vọng**, cần có danh sách từ inventory hoặc một nguồn đáng tin; chỉ dựa vào hai query metrics có thể bỏ mất service khi cả hai cùng không trả series.

### 6.4. Time series: Min/Max, null và đường nối

Trong Time series, Min/Max hoặc các axis options điều chỉnh phạm vi trục. Chúng **không tự điền các mẫu thiếu**. Những lựa chọn xử lý khoảng trống như **Connect null values** (tùy version/panel) liên quan cách vẽ đường qua null, khác hẳn No value trong Stat/Table.

Nếu CPU data có khoảng trống do scrape lỗi:

- **Không nối:** giữ khoảng hở để người trực biết phép đo thiếu.
- **Nối qua null:** đường trông liên tục nhưng không có thêm sample thật.
- **Fill zero bằng query/transformation:** tạo một giá trị 0 thay thế theo quy tắc đã chọn, có nguy cơ che telemetry lỗi.

Chỉ dùng các cách điền/nối khi **ngữ nghĩa nguồn cho phép**. Một query p95 không có mẫu không đồng nghĩa p95 = 0 ms.

## 7. Field overrides: áp dụng Min/Max/No value đúng đối tượng

Một panel Table có thể chứa cột error rate (%), p95 latency (ms) và requests/s. Nếu đặt **defaults** Min = 0, Max = 1 cho cả bảng, các cột milliseconds hoặc requests/s sẽ bị áp chung một thang không phù hợp. Cần **Field overrides** để chỉnh từng field/nhóm field.

### 7.1. Phân biệt defaults và overrides

| Phạm vi cấu hình | Tác dụng | Ví dụ |
| --- | --- | --- |
| **Field defaults** | Áp dụng cho các fields chưa có cấu hình ghi đè tương ứng | No value = “—” cho cả Table |
| **Override by field name** | Đặt tùy chọn riêng cho field có tên khớp | Error rate: unit %; Min=0, Max=1 |
| **Override by regex** | Áp dụng cho nhóm field có tên phù hợp | Tên chứa `latency` → unit time |
| **Override by field type** | Áp dụng theo kiểu field được hỗ trợ | Number fields định dạng số |
| **Override by query/Ref ID** | Khi loại matcher/panel/version hỗ trợ | Phân biệt các results A/B/C |

Tên matcher và thứ tự xử lý có thể thay đổi giữa các phiên bản. Nếu nhiều overrides cùng khớp một field và cùng thuộc tính, kết quả có thể phụ thuộc thứ tự áp dụng; hãy **kiểm tra hiệu lực sau cùng** trong panel thay vì đoán.

### 7.2. Ví dụ Table nhiều đơn vị

Giả sử Table có ba field số:

| Field name | Value mẫu | Định dạng đúng |
| --- | ---: | --- |
| `error_ratio` | 0.072 | Unit Percent (0–1), Min=0, Max=1, No value=“Không xác định” |
| `p95_latency_ms` | 1450 | Unit milliseconds, Min=0, Max không bó chặt nếu không cần |
| `requests_per_sec` | 280 | Unit requests/s, Min=0, Max theo sức chứa thực hoặc để tự động |

Thao tác khái niệm:

1. Trong **Field defaults**, đặt No value = “—” và lựa chọn chung thực sự phù hợp với mọi field.
2. **Add override** khớp `error_ratio`; đặt unit %, Min=0, Max=1, và No value phù hợp với tỷ lệ chưa tính được.
3. Thêm override khớp `p95_latency_ms`; đặt unit ms, Min=0, không để thừa Max=1.
4. Thêm override cho `requests_per_sec`, ghi rõ unit và giới hạn cần dùng.
5. Dùng **Inspect Data** và thử một giá trị bất thường/missing để xác nhận field nào đã nhận override nào.

Nếu tên field thay đổi sau transformation `Organize fields` hoặc alias query, matcher theo tên có thể **ngừng khớp**. Để dashboard dễ bảo trì, dùng tên trường ổn định và kiểm tra lại overrides sau mỗi lần đổi query/schema.

### 7.3. Ghi chú về regex và khả năng mở rộng

Một regex khớp `.*latency.*` có thể vô tình áp unit milliseconds cho cả `latency_seconds`. Hãy phân biệt **đơn vị trong tên trường** và có regex cụ thể hoặc matcher chính xác. Dữ liệu từ Tempo traces có thể dùng nanoseconds hoặc microseconds tùy nguồn/chế độ hiển thị; không tự coi mọi field chứa chữ duration là milliseconds.

Không nên “tái sử dụng” một override Min/Max giữa CPU ratio, HTTP error ratio và latency chỉ vì chúng đều là con số.

## 8. Thresholds, màu và Value mappings: những ranh giới khác Min/Max

**Min/Max đặt thang**, còn **Thresholds** phân loại giá trị để chọn màu/trạng thái. Một threshold có thể nằm bên trong, tại ranh giới hoặc vượt thang vẽ; cấu hình sai đơn vị sẽ làm màu sai ngay cả khi query đúng.

Ví dụ cho tỷ lệ HTTP 5xx dạng 0–1 trong lab:

| Giá trị gốc | Hiển thị | Ví dụ mức màu |
| --- | --- | --- |
| 0.005 | 0,5% | Trung tính/xanh nếu chính sách cho phép |
| 0.030 | 3,0% | Vàng khi từ 2% |
| 0.072 | 7,2% | Đỏ khi từ 5% |
| `null` | “Không xác định” | Không tô xanh chỉ vì không có số |

Ngưỡng **2%/5% chỉ minh họa trong lab**, không phải chuẩn SLO cho mọi dịch vụ. Nếu query trả 0–1 thì threshold tương ứng phải là **0.02** và **0.05**; đặt 2 và 5 sẽ không thể hiện đúng cảnh báo theo % trên dữ liệu gốc.

### 8.1. Màu không chứng minh điều kiện alerting

Một Gauge màu đỏ vì error ratio vượt threshold chỉ là **cách hiển thị panel**. Grafana-managed alerting cần một **query/expression được đánh giá phía server** theo chu kỳ, cùng các chính sách No Data/Error. Field Min/Max, No value, value mappings hay đổi màu **không tự thay đổi rule evaluation**.

Vì vậy:

- Đặt thresholds cho trải nghiệm người xem dựa trên định nghĩa đã được nhóm đồng thuận.
- Nếu cần thông báo sự cố, cấu hình riêng alert rules và thử với dữ liệu, No Data, query error.
- Không coi “No value = OK” là cách vô hiệu cảnh báo.
- Khi alert hiển thị khác panel, kiểm tra query, cách reduce, time range, backend, quyền và policies; không chỉ nhìn màu gauge.

### 8.2. Không dùng thang màu thay thế đơn vị

Nếu cột p95 là **milliseconds**, threshold 1.000 nghĩa 1 giây; nếu query trả **seconds**, cùng threshold 1.000 lại nghĩa 1.000 giây. Trong mọi phép đổi đơn vị, rà soát cả:

- Unit và số giá trị mà query thực sự trả.
- Min/Max.
- Thresholds.
- Value mappings theo range nếu có.
- Mô tả panel/tooltip.

Một con số “đỏ” chỉ hữu ích khi thang, đơn vị và điều kiện có ngữ nghĩa đúng.

## 9. Ví dụ cấu hình fieldConfig khi quản lý dashboard bằng mã

Trong quy trình **provisioning** hoặc version control, các lựa chọn field customization thường được lưu trong cấu hình JSON của panel, ví dụ dưới thuộc phần `fieldConfig`. Đây là **mảnh cấu hình minh họa cho một field tỷ lệ 0–1**, không phải dashboard JSON hoàn chỉnh hay lược đồ cố định của mọi phiên bản Grafana:

```json
{
  "fieldConfig": {
    "defaults": {
      "unit": "percentunit",
      "min": 0,
      "max": 1,
      "noValue": "Chưa có dữ liệu",
      "thresholds": {
        "mode": "absolute",
        "steps": [
          {"color": "green", "value": null},
          {"color": "yellow", "value": 0.02},
          {"color": "red", "value": 0.05}
        ]
      }
    },
    "overrides": []
  }
}
```

Ví dụ giả định panel chỉ có **error ratio** và quy tắc ngưỡng lab. Nếu bảng có nhiều loại fields, không dùng defaults Min=0/Max=1 như thế cho toàn bộ chúng; hãy đặt options riêng bằng overrides. Tên fields và cấu trúc JSON có thể thay đổi giữa các phiên bản/visualization; khi vận hành, lấy cấu hình **do Grafana thực tế xuất ra** rồi kiểm chứng sau khi import.

### Kiểm tra sau provisioning

1. Data source UID có khớp môi trường đích không?
2. Field names/Ref IDs từ query/transformations có giữ nguyên không?
3. Min/Max có áp đúng field và đơn vị không?
4. No value có xuất hiện đúng cho null và data frame rỗng không?
5. Color thresholds có nằm trên cùng thang dữ liệu nguồn không?
6. Data links từ field có giữ service/environment và time range không?
7. Dashboard sau import có biểu diễn **giá trị vượt Max** và **No Data** trung thực không?

Việc import JSON thành công chỉ chứng minh cấu hình được hệ thống chấp nhận ở mức nhất định; nó **không chứng minh** các con số đang được hiểu và trình bày đúng.

## 10. Kịch bản điều tra: một ô Gauge “0% lỗi” che mất gián đoạn thu thập

**Dữ liệu giả định:** Grafana có panel **Checkout HTTP 5xx ratio**, query nguồn trả tỷ lệ lỗi dưới dạng 0–1; Gauge Min=0, Max=1, unit Percent (0.0–1.0). Người trực thấy tỷ lệ lỗi đang 8%, rồi đột nhiên gauge hiển thị **0%** sau 10:20.

Khi xem data source, phát hiện các thời điểm minh họa:

| Thời điểm | Total requests/s | Error requests/s | Trạng thái scrape | Tỷ lệ có thể kết luận |
| --- | ---: | ---: | --- | --- |
| 10:18 | 100 | 8 | `up=1` | 8% |
| 10:19 | 100 | 8 | `up=1` | 8% |
| 10:20 | — | — | `up=0` | **Chưa biết**, scrape lỗi |
| 10:21 | — | — | Không có series `up` | **Chưa biết**, cần kiểm tra target/query |
| 10:22 | 0 | 0 | `up=1` | **Không xác định** theo công thức 0/0 |
| 10:23 | 120 | 0 | `up=1` | 0% |

Trong bảng minh họa này, 10:22 là tình huống có số đo 0 request/lỗi đúng ngữ nghĩa để thảo luận phép chia 0/0; việc `up=1` chỉ phản ánh scrape thành công và **không bảo đảm tự động mọi metric đủ dữ liệu**.

### Vì sao gauge ban đầu đánh lừa?

Người tạo panel đã cấu hình No value = “0%” hoặc dùng phép điền 0 trên query/transformation khi kết quả thiếu. Người xem thấy các thời điểm 10:20, 10:21 và 10:22 trông giống 10:23, dù chúng phản ánh **ba trạng thái khác nhau**:

- **10:20:** pipeline đo không thu được sample phù hợp.
- **10:21:** ngay cả series `up` cũng không có; có thể target biến mất, nhãn thay hoặc query sai.
- **10:22:** có request count là 0, phép chia lỗi/requests `0/0` không xác định.
- **10:23:** có request được đo và không có lỗi được ghi nhận, **0%** là kết quả hợp lệ.

### Thiết kế sửa

1. Giữ query tính ratio đúng ở Prometheus, **không ép mọi kết quả trống thành 0**.
2. Trong Gauge/Stat: Unit Percent (0–1), Min=0, Max=1; No value = “Chưa có tỷ lệ”.
3. Dùng mapping/ghi chú rõ cho trạng thái không xác định nếu cần, và kiểm tra hành vi với NaN thực tế.
4. Bổ sung panel requests/s và trạng thái scrape/freshness để người trực biết có đủ telemetry không.
5. Kiểm tra giá trị ở 10:23 hiển thị 0% và 10:20–10:22 **không** đồng nhất với nó.
6. Nếu có alerting, kiểm tra độc lập chính sách No Data/Error của rule và tình trạng target.

**Kết luận hợp lệ:** “Sau 10:20 dữ liệu tỷ lệ lỗi chưa đủ tin cậy cho tới khi quan sát phục hồi. Chỉ ở 10:23 mới có căn cứ từ phép đo để hiển thị 0% lỗi.” Không kết luận sự cố đã tự khắc phục chỉ từ một Gauge đổi màu.

## 11. Chẩn đoán những cấu hình Min/Max/No value thường sai

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
| --- | --- | --- |
| Gauge hiển thị 75% nhưng thanh rất ngắn | Dữ liệu 0–1, Max=100 | Đối chiếu raw value; dùng Max=1 |
| Thanh Gauge luôn đầy khi CPU đạt 20% | Dữ liệu 0–100 nhưng Max=1 hoặc một miền quá thấp | Kiểm tra query scale và unit |
| p95 đột ngột “chạm trần” 1 s | Max=1 s khiến visualization bão hòa | Mở Explore xem p95 thật, điều chỉnh thang |
| Bar gauges khác giá trị nhưng cùng đầy | Field min/max tự động cho từng field | Kiểm tra thang từng field; dùng thang chung nếu cần so sánh |
| Table hiển thị “0 ms” ở service mất metric | No value/mapping thay null bằng 0 | Đổi thành “Chưa có số đo”; kiểm tra nguồn |
| Stat tiếp tục hiển thị số cũ | Last not null giữ sample trước | Theo dõi độ mới của sample, không gọi số cũ là hiện tại |
| Panel trống dù đã đặt No value | Query không trả data frame/series hoặc bị Error | Kiểm tra query response, quyền, datasource, phiên bản/panel |
| Một cột latency bị áp Max=1 | Defaults hoặc regex override khớp quá rộng | Chọn matcher chính xác; kiểm tra field type và tên |
| Percent màu đỏ ở mức bất thường | Threshold dùng 5 thay vì 0.05 trên thang 0–1 hoặc ngược lại | Đồng bộ dữ liệu, unit và thresholds |
| No Data bị hiểu thành trạng thái Healthy | Mapping/null fallback có ý nghĩa sai | Dùng nhãn trung tính và cảnh báo thu thập riêng |
| Hai Time series có cùng thang dù khác đơn vị | Áp cùng axis/field Min/Max cho mọi series | Tách panel/trục, đặt unit và overrides đúng |
| Alert không kích hoạt dù Gauge màu đỏ | Màu panel không phải alert rule | Kiểm tra alert query, expression, evaluation, No Data/Error |
| Import dashboard làm field mất định dạng | Matcher theo field name/Ref ID thay đổi | Kiểm tra query schema và overrides sau provisioning |

### Trình tự kiểm tra tối thiểu

1. **Xem query gốc** trong Explore: giá trị là 0–1, 0–100, ms hay giây?
2. **Xem đầu ra transformations**: phép chia, join, reduce hay fill có làm đổi giá trị không?
3. **Xem field options**: Unit, Min, Max, No value và bảng màu.
4. **Xem overrides cuối cùng**: field nào thực sự nhận được tùy chọn nào?
5. **Thử dữ liệu biên**: bằng 0, null, không series, NaN, vượt Max và giá trị âm nếu được phép.
6. **So sánh các visualization**: Stat/Gauge/Table/Time series có cùng ý nghĩa dữ liệu không?
7. **Kiểm tra alert và drilldown riêng**: giao diện đọc không thay cơ chế đánh giá phía server.

## 12. Bài thực hành: tùy biến trường mà không che mất sự cố

### Chuẩn bị

Sử dụng Grafana lab với Prometheus hoặc một data source tương thích. Nếu thiếu dữ liệu thật, có thể dùng dữ liệu mẫu/TestData được môi trường cho phép để thực hành các trạng thái `0`, `0.08`, `null`, không có series và giá trị vượt Max; **phải ghi rõ** phần nào là giả lập. Không cắt collector hoặc làm hỏng hệ thống production để tạo tình huống No Data.

### Phần A — Thang đo và đơn vị

1. Tạo Stat và Gauge cho một **error ratio 0–1**, dùng query PromQL từ mục 4 hoặc dữ liệu mẫu đã xác minh.
2. Đặt Unit Percent (0.0–1.0), Min=0, Max=1, No value=“Chưa có dữ liệu”.
3. Với giá trị 0.08, xác nhận số hiển thị là 8% và Gauge lấp khoảng 8% thang.
4. Thử **Max=100** trong lab. Ghi hiện tượng thanh thay đổi và giải thích vì sao số có thể vẫn hiển thị là 8%.
5. Đưa Max về 1. Thử dữ liệu `1.2` và ghi hành vi khi vượt thang; không kết luận dữ liệu đã bị sửa thành 1.

### Phần B — No value, null và 0

6. Tạo Table hoặc Stat chứa lần lượt giá trị 0, null, không trả series và NaN/0/0 nếu lab có cách sinh dữ liệu phù hợp.
7. Đặt No value=“N/A”, quan sát trạng thái nào được áp dụng trong phiên bản cụ thể; chụp lại tên trạng thái bằng lời.
8. Thử Value mapping đặc biệt cho null (khi hỗ trợ) thành “Chưa có mẫu”; giữ số 0 là **0 hợp lệ**.
9. So sánh **Last** và **Last not null** trên một time series có null ở cuối; chỉ ra giá trị cũ có thể gây hiểu lầm.
10. Không dùng `or vector(0)` hoặc fill zero làm cách “sửa” chung mọi query trống; ghi lý do có thể che mất telemetry.

### Phần C — Field overrides

11. Tạo Table có `error_ratio` (0–1), `p95_latency_ms` và `requests_per_sec`, có cùng khóa service và thời điểm.
12. Đặt defaults No value=“—”. Tạo overrides theo đúng field name để mỗi cột nhận unit, Min/Max riêng.
13. Thử override regex khớp quá rộng trong lab và xem cột bị ảnh hưởng; sửa matcher để không làm sai latency hoặc requests/s.
14. Thêm thresholds 2% và 5% **trên thang 0–1**, ghi rõ chúng là ngưỡng minh họa.

### Phần D — Điều tra và chia sẻ

15. Giả lập bảng tình huống ở mục 10. Chỉ rõ thời điểm nào có 0% lỗi hợp lệ và thời điểm nào **không đủ dữ liệu**.
16. Dùng Explore đối chiếu raw query, Min/Max, unit và mapping; nếu có Loki/Tempo, giữ service/environment và time range khi mở bằng chứng hỗ trợ.
17. Nếu dashboard quản lý qua provisioning, xem cấu hình fieldConfig đã xuất và kiểm tra lại sau khi áp vào môi trường lab được phép.
18. Ghi cách panel xử lý No Data khác với error từ data source và cách alert rule xử lý theo cấu hình riêng.

### Phiếu kết quả

| Kiểm chứng | Cách ghi |
| --- | --- |
| Grafana version / panel type / data source | … |
| Field name, kiểu dữ liệu, query Ref ID | … |
| Raw value và đơn vị của nguồn | … |
| Unit hiển thị | … |
| Min/Max mặc định hay field override | … |
| Field min/max hoặc axis soft bounds có bật không? | … |
| No value / value mappings | … |
| 0 hợp lệ, null, no series, NaN hiển thị ra sao? | … |
| Dữ liệu vượt Max có còn thấy giá trị thật? | … |
| Thresholds và chính sách alert có bị nhầm không? | … |
| Link/truy vấn có thể tái hiện | … |
| Kết quả kiểm tra | PASS / FAIL / UNKNOWN |

**Tiêu chí đạt:** người học chứng minh được **cùng một giá trị nguồn phải có thang và đơn vị đúng**, **không có dữ liệu không biến thành 0**, **giá trị vượt Min/Max không bị hiểu nhầm**, và các overrides không áp sai giữa fields có ý nghĩa khác nhau. Mỗi thay đổi phải được kiểm tra trên dữ liệu gốc, không chỉ nhìn màu và độ đầy của gauge.

## 13. Câu hỏi tự kiểm tra

**1. Error ratio từ Prometheus là `0.05`. Muốn hiển thị 5% bằng Gauge nên đặt gì?**  
Nếu query giữ thang 0–1: Unit Percent (0.0–1.0), Min=0, Max=1. Không đặt Max=100 chỉ vì muốn nhìn thấy 100% ở cuối thanh.

**2. Có thể dùng Min/Max để ép Prometheus không trả giá trị lớn hơn Max không?**  
Không. Min/Max chủ yếu điều khiển thang hiển thị; muốn thay đổi dữ liệu/query phải làm tại nguồn hoặc phép tính có chủ đích, kèm giải thích.

**3. Vì sao hai Bar gauges đều đầy không chứng minh hai services có cùng giá trị?**  
Vì chúng có thể dùng Field min/max riêng, tức mỗi thanh được chuẩn hóa theo phạm vi khác nhau.

**4. No value đặt thành “0” có giải quyết được vấn đề thiếu metric không?**  
Không. Nó chỉ thay văn bản hiển thị và còn có thể làm mất dấu hiệu collector hoặc query đang lỗi.

**5. Giá trị `0/0` có đồng nghĩa 0% lỗi không?**  
Không. Đó là tỷ lệ không xác định nếu không có mẫu số hợp lệ. Chỉ có thể kết luận 0% khi có tổng request dương và numerator lỗi bằng 0 theo phép đo tin cậy.

**6. Vì sao cần overrides thay vì đặt Max=1 cho toàn Table?**  
Table có thể chứa error ratio (0–1), p95 (ms) và request rate (req/s). Chúng không dùng chung một thang và unit.

**7. Last not null có chứng minh giá trị là “hiện tại” không?**  
Không. Nó có thể chọn mẫu cũ còn trong range; cần kiểm tra timestamp hoặc freshness.

**8. Panel Gauge đỏ có tự kích hoạt alert trong Grafana không?**  
Không. Màu và thresholds ở field hiển thị khác cơ chế alert rule evaluation; cần cấu hình và thử alert riêng.

**9. Không có series `up` khác gì `up=0`?**  
`up=0` là sample cho thấy một lần scrape thất bại với target đang được theo dõi. Không có series có thể do target vắng mặt, nhãn không khớp hoặc dữ liệu không còn trong phạm vi query; không tự suy ra 0.

**10. Khi nào Soft max hữu ích hơn Max cố định?**  
Khi muốn trục bao gồm một mốc tham chiếu nhưng vẫn thấy dữ liệu vượt mốc đó, trong panel hỗ trợ tùy chọn này. Cần kiểm tra hành vi thực theo phiên bản.

## Ghi nhớ

**Min/Max cho biết thang hiển thị; No value cho biết phải trình bày thế nào khi không có giá trị phù hợp; cả hai không thay phép đo ở backend.** Chọn Min/Max từ **định nghĩa và đơn vị chỉ số**, không từ hình dáng đẹp mắt. Giữ khác biệt giữa **số 0 hợp lệ, null, series rỗng, NaN và query error**, dùng mapping trung thực, và kiểm tra overrides theo đúng field. Trong Grafana, một panel dễ đọc phải giúp người trực hiểu **giá trị đang là bao nhiêu, đang so trên thang nào, và khi nào dữ liệu không đủ để kết luận**.
