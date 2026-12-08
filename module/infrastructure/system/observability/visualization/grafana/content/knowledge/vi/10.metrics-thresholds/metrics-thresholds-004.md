# Kết hợp chỉ số lớn với đường xu hướng nhỏ

## Mục tiêu bài học

Trên một dashboard trực ca Grafana, con số **“HTTP 5xx = 3,8%”** giúp người vận hành nhận ra tình trạng hiện tại. Nhưng chỉ con số đó chưa cho biết lỗi **vừa tăng vọt, đang giảm dần hay đã duy trì ở mức cao nhiều giờ**. Ngược lại, một biểu đồ thời gian đầy đủ thể hiện diễn biến, nhưng chiếm nhiều diện tích và khiến người xem khó tìm ngay giá trị cần hành động.

**Kết hợp chỉ số lớn (big number) với đường xu hướng nhỏ (sparkline)** giải quyết hai nhu cầu trong cùng một vùng hiển thị: *đọc nhanh trạng thái hiện tại* và *nhìn hướng biến động gần đây*. Trong Grafana, **Stat visualization** thường phù hợp nhất cho mẫu thiết kế này; một **Time series panel** thu gọn hoặc hai panel bổ trợ cũng có thể được dùng khi cần kiểm soát bố cục riêng.

Bài thuộc chương **Chỉ số và ngưỡng**, trong module Grafana dùng để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Nội dung tập trung vào **thiết kế panel, truy vấn, cách tính giá trị đại diện, ngưỡng, đơn vị, time range và xác minh bằng Explore/Query inspector**; không coi sparkline là bằng chứng tự động về nguyên nhân sự cố.

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa **giá trị lớn** và **chuỗi dữ liệu hình thành sparkline**.
- Tạo Stat panel có số nổi bật và đường/miền xu hướng từ truy vấn Prometheus hoặc dữ liệu time series tương thích.
- Chọn **Last, Last (not null), Mean, Max** theo ý nghĩa của chỉ số; tránh nhầm “giá trị mới nhất” với “trung bình trong cả khoảng”.
- Thiết lập **Unit, Decimals, Thresholds, Value mappings, Color mode và Graph mode** nhất quán.
- Nhận diện rủi ro do **downsampling, dữ liệu đến muộn, missing values, biến động ngắn và khoảng thời gian không tương thích**.
- Thiết kế hàng KPI liên kết sang biểu đồ chi tiết, Loki logs và Tempo traces khi điều tra lỗi.

> **Nguyên tắc:** Giá trị lớn trả lời **“chỉ số đại diện là bao nhiêu?”**. Sparkline trả lời **“chỉ số đã thay đổi thế nào trong khoảng đang xem?”**. Cả hai cần được tính từ **cùng một định nghĩa dữ liệu**, trừ khi dashboard cố ý và công khai mô tả sự khác biệt.

---

## 1. Big number và sparkline bổ sung cho nhau như thế nào?

### 1.1. Hai tầng thông tin trong một thẻ chỉ số

Một ô KPI có thể chứa:

```text
┌──────────────────────────────────────────┐
│ HTTP 5xx ratio — checkout-api / prod     │
│                                          │
│              3,8%                        │
│                                          │
│      ▁▁▂▂▃▂▃▄▅▆▇▆▅▄▃▂                   │
│                                          │
│  Xu hướng: 30 phút · điểm cuối: 10:25    │
└──────────────────────────────────────────┘
```

Đây là bản phác thảo **mang tính minh họa**, không phải ảnh chụp giao diện hay danh sách trường cài đặt chính xác của mọi phiên bản Grafana.

- **3,8%** là giá trị được tính cho phần chữ lớn. Nếu Stat dùng phép rút gọn *Last* trên chuỗi kết quả, đây là điểm cuối của chuỗi trong time range, **không phải trung bình toàn khoảng**.
- **Sparkline** mô tả nhiều mẫu theo trật tự thời gian. Đường đi lên rồi giảm gợi ý biến động, không tự cho biết điểm tăng ở mốc thời gian chính xác nào nếu thiếu trục X/tooltip.
- **Tên chỉ số, đơn vị, dịch vụ và khoảng xem** là metadata bắt buộc để người xem không đoán ý nghĩa từ màu sắc.
- **Màu và ngưỡng** giúp xác định mức độ đáng chú ý, nhưng không thay thế định nghĩa SLI/SLO hoặc alert rule.

### 1.2. Không phải một biểu đồ thu nhỏ bất kỳ

Sparkline thường bỏ bớt **nhãn trục, ticks và chi tiết tương tác** để giữ bố cục gọn. Người xem nên hiểu nó là **ngữ cảnh nhanh**, không phải bằng chứng đủ để phân tích thời điểm spike, tốc độ tăng hay phân phối.

| Thành phần | Câu hỏi được trả lời | Những điều không thể khẳng định |
| --- | --- | --- |
| **Big number** | “Độ trễ p95 đang ở mức nào theo phép rút gọn đã chọn?” | “Đã tăng đều trong 30 phút” |
| **Sparkline** | “Dạng biến động gần đây ra sao?” | “Điểm cao nhất chính xác lúc 10:13:25” nếu không có time axis |
| **Thresholds/color** | “Giá trị đang thuộc vùng được định nghĩa là bình thường/cảnh báo?” | “Đã đủ điều kiện tạo alert” nếu rule khác query/cửa sổ |
| **Time series chi tiết** | “Spike xảy ra khi nào, kéo dài bao lâu, thuộc series nào?” | Nguyên nhân trực tiếp của sự cố |
| **Explore + logs/traces** | “Những bản ghi/spans nào liên quan?” | Chứng minh nhân quả nếu chỉ dựa vào tương quan theo thời gian |

### 1.3. Khi nào nên dùng mẫu này?

**Phù hợp:**

- Hàng chỉ số đầu trang: error ratio, p95 latency, request rate, saturation, queue depth.
- Dashboard executive/on-call cần quét nhanh nhiều dịch vụ, nhưng vẫn cần thấy dấu hiệu tăng/giảm.
- Thẻ tóm tắt theo từng `service`, `environment`, `region` hoặc `cluster` được kiểm soát cardinality.

**Ít phù hợp nếu:**

- Cần so sánh chính xác các mốc thời gian giữa nhiều series, đọc giá trị tại từng giây hoặc tìm pattern theo chu kỳ.
- Cần phân tích phân phối và percentiles của nhiều endpoint; một đường nhỏ không đủ chỗ.
- Dữ liệu cực thưa hoặc chỉ có một mẫu: sparkline có thể thành điểm/đường nằm ngang, không mang nhiều thông tin.
- Có nhiều đại lượng khác đơn vị trong cùng một panel: một số lớn và một sparkline không thể giải thích rõ nhiều thang đo.

Khi cần phân tích sâu, liên kết hoặc bố trí kèm **Time series panel có trục thời gian**.

---

## 2. Tách rõ giá trị hiển thị và dữ liệu tạo xu hướng

Đây là quyết định quan trọng nhất khi cấu hình Stat panel.

Giả sử query trả chuỗi tỷ lệ HTTP 5xx trong 30 phút:

| Thời điểm | Error ratio |
| --- | ---: |
| 10:00 | 0,008 |
| 10:05 | 0,012 |
| 10:10 | 0,025 |
| 10:15 | 0,060 |
| 10:20 | 0,050 |
| 10:25 | 0,038 |

Nếu dữ liệu trên đúng là một chuỗi time series, cùng bộ labels và cùng query:

- **Last** = `0.038` = **3,8%**.
- **Max** = `0.060` = **6,0%**.
- **Min** = `0.008` = **0,8%**.
- **Mean** trên *sáu điểm mẫu được đưa vào bảng* = `0.032166...` ≈ **3,22%**. Giá trị này là trung bình số học của các điểm mẫu, **không mặc nhiên bằng tỷ lệ lỗi gộp theo tất cả request**.
- **Sparkline** vẫn có thể thể hiện toàn chuỗi biến động nếu panel nhận dữ liệu time series và cài đặt hiển thị xu hướng phù hợp.

**Cùng một sparkline nhưng đổi Calculation** có thể cho số lớn rất khác. Vì vậy, tên panel nên cho biết đang hiển thị *latest*, *maximum*, *mean*, hay một phép tính khác.

### 2.1. Last và Last (not null)

- **Last:** Lấy giá trị cuối trong tập điểm được Grafana dùng cho phép rút gọn; nếu điểm cuối là null, hành vi hiển thị tùy chức năng/cách xử lý dữ liệu.
- **Last (not null):** Tìm giá trị hợp lệ cuối cùng trong dữ liệu nhận được; thường tiện với chuỗi có khoảng trống.
- **Rủi ro:** Giá trị cuối *khác null* có thể là một mẫu **đã cũ**. Stat vẫn hiển thị con số đẹp trong khi collector không còn gửi mẫu mới.

Ví dụ:

| Timestamp | Value |
| --- | ---: |
| 10:00 | 0,02 |
| 10:05 | 0,03 |
| 10:10 | *null* |
| 10:15 | *null* |

Nếu dùng **Last (not null)**, số lớn có thể vẫn là **3% ở 10:05** dù đồng hồ đã 10:15. Không được ghi “current 3%” nếu chưa xác minh **freshness**.

Một thẻ riêng về **tuổi mẫu cuối cùng** hoặc quy tắc xử lý *No data* là cần thiết cho những KPI quan trọng.

### 2.2. Max hay Mean có thể đúng hơn Last không?

Tùy câu hỏi:

| Mục tiêu | Phép tính phù hợp thường gặp | Lưu ý |
| --- | --- | --- |
| Giá trị gần nhất của gauge | Last / Last (not null) | Xác nhận timestamp mới |
| Đỉnh hàng đợi trong 1 giờ | Max | Thông báo rõ “Max (1h)”, không viết “Current” |
| Nhiệt độ trung bình của một tập điểm đều nhau | Mean | Cẩn trọng nếu sampling không đều hoặc missing data |
| Số request trong cửa sổ | Query `increase` hoặc phép tổng hợp phù hợp | Không lấy Last từ counter raw rồi gọi “requests/5m” |
| Tỷ lệ lỗi trong 30 phút | Query trực tiếp tỷ lệ gộp từ **tổng tử số và mẫu số** | Trung bình các tỷ lệ trên từng điểm không luôn tương đương |
| p95 latency theo cửa sổ gần nhất | Last của một time series histogram_quantile | Không dùng Mean của các p95 để gọi “p95 toàn 30 phút” |

**Không chọn Calculation chỉ để ra con số đẹp hoặc khớp cảm nhận.** Phải định nghĩa đại lượng trước, rồi dùng query/công thức phù hợp.

### 2.3. Dòng xu hướng có thể che việc dùng hai cửa sổ khác nhau

Một mô hình phổ biến là **big number = giá trị trong 5 phút gần nhất**, còn **sparkline = 60 phút gần nhất**. Đó là nhu cầu hợp lý, nhưng nếu chỉ dùng một range query kéo dài 60 phút rồi tính **Mean**, số lớn không đại diện đúng 5 phút cuối.

Có hai cách tiếp cận:

1. **Một chuỗi thống nhất:** Tạo time series trên 60 phút, mỗi điểm tính rate hoặc percentile bằng cửa sổ nhìn lùi 5 phút; Stat dùng Last. Big number là điểm cuối của chuỗi; sparkline là lịch sử các điểm được tính theo cùng công thức.
2. **Hai truy vấn riêng:** Query A tính KPI hiện tại trong 5 phút, query B tạo xu hướng 60 phút; trình bày bằng hai panels/bố cục có nhãn rõ hoặc dùng logic/transformations có kiểm soát. Cần chứng minh hai query cùng định nghĩa label, unit và numerator/denominator.

Tùy phiên bản Grafana, cách đưa nhiều frame vào một Stat panel có thể tạo **nhiều số** thay vì một số cộng với một sparkline. Không giả định một Stat panel bất kỳ có thể tự hiểu query nào là số chính, query nào là đường phụ.

---

## 3. Kiến trúc dữ liệu cho một Stat panel có sparkline

```mermaid
flowchart LR
  A["Ứng dụng / exporter<br/>metric counters, histograms"] --> B["Prometheus hoặc backend metrics"]
  B --> C["Grafana query range<br/>series theo thời gian"]
  C --> D["Data frame<br/>Time + Numeric Value"]
  D --> E["Reduce calculation<br/>Last / Max / Mean"]
  E --> F["Số KPI lớn<br/>đơn vị + ngưỡng"]
  D --> G["Graph mode / sparkline<br/>xu hướng nhỏ"]
  F --> H["Stat panel"]
  G --> H
  H --> I["Explore / Time series detail<br/>logs Loki / traces Tempo"]
```

Sơ đồ mô tả **luồng khái niệm**, không phải khẳng định Grafana luôn tạo hai truy vấn riêng cho phần chữ và sparkline. Stat có thể dùng **cùng một chuỗi thời gian** cho cả phép rút gọn và phần nền xu hướng.

### Yêu cầu về dữ liệu

Một sparkline có ý nghĩa thường cần:

- Trường **Time** có timestamp hợp lệ.
- Một hoặc một số trường **numeric** thuộc cùng ngữ nghĩa.
- Đủ điểm mẫu trong time range đã chọn; timestamps được sắp đúng.
- Độ phân giải hợp lý với biến động quan tâm.
- Không bị transformations làm mất cột thời gian hoặc rút toàn bộ frame thành một scalar trước khi Stat dựng xu hướng.

Nếu query trả **chỉ một scalar tức thời**, Grafana vẫn có thể vẽ một số lớn nhưng **không có lịch sử nhiều điểm để tạo sparkline**. Khi nguồn/visualization hỗ trợ, chọn **Range query** thay vì chỉ Instant nếu muốn đường xu hướng.

---

## 4. Tạo Stat panel hiển thị số lớn và đường xu hướng

Vị trí controls có thể thay đổi theo phiên bản Grafana hoặc edition, nhưng quy trình phổ biến với **Stat visualization** như sau.

### Bước 1 — Chuẩn bị time series

Ví dụ Prometheus query tạo chuỗi **request rate**, giả sử metric có nhãn `service`:

```promql
sum(
  rate(http_requests_total{
    service="checkout-api"
  }[$__rate_interval])
)
```

Đầu ra là **requests/second**. Dùng **Range query** trong panel/Explore để backend trả về nhiều thời điểm đánh giá. Nếu chỉ muốn một số cho “request rate hiện tại”, query instant vẫn có thể hợp lý, nhưng không tạo đủ lịch sử để vẽ đường xu hướng trong cùng cách dùng.

### Bước 2 — Chọn visualization và phép rút gọn

Trong **Edit panel**, chọn **Stat**. Ở phần cấu hình giá trị (thường có **Value options**):

- **Show → Calculate:** Hiển thị giá trị tính từ từng series/field theo Calculation được chọn; phù hợp để có một số đại diện.
- **Calculation → Last** hoặc **Last (not null):** Phù hợp khi muốn điểm gần nhất.
- Các lựa chọn như **Mean, Max, Min** dùng khi tiêu đề KPI mô tả trung bình/đỉnh, không phải “current”.
- **Show → All values** nếu có: thường tạo một số riêng cho nhiều hàng/giá trị; không phải mặc định tốt nhất cho “một số lớn + một xu hướng nhỏ”.

Tên điều khiển có thể khác đôi chút giữa bản Grafana và loại dữ liệu trả về. Quan trọng nhất là **thử với dữ liệu thật** và đối chiếu giá trị đã rút gọn.

### Bước 3 — Bật đường xu hướng

Trong các phiên bản Grafana có giao diện Stat tương ứng, tìm **Graph mode** và chọn **Area** để hiện miền/đường xu hướng nhỏ (*sparkline*). Chọn **None** nếu muốn chỉ hiện con số; một số bản có cách bố trí hoặc tên control khác.

Các control khác thường gặp:

- **Text mode:** Chọn hiển thị value, name hoặc cả hai tùy cách đặt tiêu đề.
- **Color mode:** Đặt màu cho value hoặc background theo thresholds/mappings; chọn phương án bảo đảm tương phản chữ.
- **Orientation / Text size:** Sắp xếp nội dung cho kích thước panel thực.
- **Wide layout** nếu bản hỗ trợ và có nhiều trường: kiểm tra ảnh hưởng đến vị trí con số.

**Mẹo:** Bật sparkline chỉ có tác dụng khi data frame có các điểm thời gian thích hợp. Nếu khung xu hướng trống, kiểm tra dữ liệu và query mode trước khi thay theme hoặc color.

### Bước 4 — Đặt Unit và ngưỡng

Với request rate, chọn Unit tương ứng **requests/sec** hoặc số mỗi giây phù hợp. Ví dụ field trả `75` có nghĩa là 75 requests/giây, **không phải** 75 requests trong cả giờ.

Thêm thresholds khi có một tiêu chuẩn có nghĩa: lỗi HTTP 5xx >2% là cảnh báo, >5% là nguy cấp theo *chính sách giả định*. Không áp thresholds tùy tiện cho request rate vì **lưu lượng cao** có thể là tín hiệu tốt hoặc xấu tùy capacity.

### Bước 5 — Giới hạn phạm vi và kiểm chứng

- Chọn dashboard time range ví dụ **Last 30 minutes**.
- Bật auto-refresh phù hợp với scrape interval và chi phí truy vấn, tránh refresh quá nhanh.
- Đặt tên panel đủ rõ: `Checkout requests/s — latest (30m trend)`.
- Kiểm tra tooltip/sparkline để thấy các mẫu thay đổi, và xác nhận số lớn tương ứng với Calculation được chọn.
- Đối chiếu giá trị trong **Explore**, **Inspect → Data** hoặc **Query inspector**, đặc biệt khi thấy số lớn không khớp biểu đồ chi tiết.

---

## 5. Ví dụ 1 — Thẻ HTTP 5xx ratio với sparkline

### 5.1. Query tạo time series theo thời gian

Giả định `http_requests_total` là counter và có labels `service`, `status`. Truy vấn PromQL:

```promql
sum(
  rate(http_requests_total{
    service="checkout-api",
    status=~"5.."
  }[$__rate_interval])
)
/
clamp_min(
  sum(
    rate(http_requests_total{
      service="checkout-api"
    }[$__rate_interval])
  ),
  1e-9
)
```

Đầu ra là **fraction** trong khoảng kỳ vọng 0–1. Chọn **Unit: Percent (0.0–1.0)**. Nếu query trả `0.038`, số lớn nên hiển thị khoảng **3,8%**.

> **Định nghĩa mẫu số:** Tỷ lệ chỉ có nghĩa nếu tử số và mẫu số thuộc cùng một tập request, dùng labels/filters nhất quán. Việc `clamp_min` ngăn chia cho 0 không tự bảo đảm độ tin cậy khi traffic quá thấp hoặc thiếu samples.

### 5.2. Cấu hình minh họa

| Thuộc tính | Giá trị / lựa chọn gợi ý | Tại sao |
| --- | --- | --- |
| Visualization | **Stat** | Cho một số lớn, gọn |
| Query type | **Range** | Cần nhiều điểm để tạo xu hướng |
| Show | **Calculate** | Một giá trị đại diện cho series |
| Calculation | **Last (not null)** có kiểm tra freshness | Đọc điểm hợp lệ gần nhất |
| Graph mode | **Area** | Hiện sparkline |
| Unit | **Percent (0.0–1.0)** | Query trả 0–1, không trả 0–100 |
| Decimals | Ví dụ **1** | Dễ đọc; tránh che sai lệch quá nhỏ |
| Color mode | **Value** hoặc phù hợp theme | Tô phần số theo thresholds |
| Thresholds giả định | Normal dưới `0.02`, warning từ `0.02`, critical từ `0.05` | Ngưỡng dùng **raw fraction**, tương đương 2% và 5% |
| Title | `Checkout 5xx — latest · 30m trend` | Không nhầm số lớn với mean/max |

Các mức 2%/5% chỉ minh họa; cần thay bằng **SLO, error budget hoặc tiêu chuẩn vận hành** của hệ thống thực.

### 5.3. Hai lỗi màu/ngưỡng kinh điển

**Lỗi thứ nhất:** PromQL đã nhân `100` để trả số `3.8` nhưng Unit vẫn là **Percent (0.0–1.0)**. Con số có thể bị hiểu thành **380%**; thresholds `0.02`/`0.05` cũng bị sai.

**Lỗi thứ hai:** Query trả fraction `0.038` nhưng thresholds được nhập **2** và **5** vì người biên soạn nghĩ rằng panel sẽ tự đổi 2 thành 2%. Hệ quả: màu ít khi chuyển ngưỡng dù người dùng thấy lỗi 3,8%.

**Quy tắc:** Cả **giá trị số hiển thị qua query** và **threshold values** cần nhất quán với đơn vị **được giữ trong data frame sau truy vấn và transformations**.

### 5.4. Làm gì nếu giá trị lớn không khớp đường xu hướng?

Giả sử số lớn là **3,8%**, còn sparkline có một đỉnh cao hơn trước đó. Điều này có thể **hoàn toàn đúng**: con số là *latest*, không phải *maximum*. Nếu muốn hiển thị **đỉnh trong 30 phút**, đổi Calculation thành **Max** và đặt tên “Peak 5xx (30m)”. Sparkline có thể giữ nguyên, nhưng ý nghĩa số lớn đã đổi.

Nếu nhìn sparkline thấy đuôi thấp trong khi số lớn cao, cần kiểm tra data freshness, query/transformations, missing samples và thời gian đánh giá, không chỉ thay colors.

---

## 6. Ví dụ 2 — p95 latency: chỉ số lớn không phải p95 của toàn bộ khoảng

Với ứng dụng export **classic histogram** `http_request_duration_seconds_bucket`, có thể dùng:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[$__rate_interval])
  )
)
```

Đầu ra là **seconds**, bởi ranh giới bucket `le` đo theo giây. Để tạo panel p95 + trend:

1. Chọn **Range query** để có chuỗi p95 tại nhiều mốc đánh giá.
2. Tạo **Stat**, **Show = Calculate**, **Calculation = Last**.
3. Chọn **Unit = seconds** (Grafana có thể tự định dạng thành mili giây nếu giá trị nhỏ).
4. Bật **Graph mode = Area**.
5. Đặt tên `Checkout p95 latency — latest (30m trend)`.
6. Thêm threshold giả định **0.5 seconds** nếu SLO yêu cầu p95 dưới 500 ms.

### Vì sao phép Mean dễ gây hiểu lầm?

Nếu chọn Calculation **Mean** trên chuỗi p95 từng mốc trong 30 phút, bạn lấy **trung bình của các p95 đã được tính trên nhiều cửa sổ**. Kết quả **không phải p95 của mọi request trong toàn 30 phút**.

Nếu cần p95 thực cho toàn bộ 30 phút, hãy truy vấn histogram trực tiếp với cửa sổ 30 phút (hoặc logic phù hợp kiểu histogram), ví dụ:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[30m])
  )
)
```

Truy vấn này tính một giá trị p95 dựa trên tốc độ tăng buckets trong cửa sổ 30 phút tại **mỗi thời điểm đánh giá**. Nếu dùng query Instant tại cuối time range, nó có thể tạo **một số đại diện cuối khoảng**, nhưng **không cung cấp nhiều điểm để vẽ sparkline trong cùng query**. Muốn cả hai, cần thiết kế đường xu hướng và số tổng hợp có ngữ nghĩa minh bạch, có thể tách hai panels/queries.

Không so sánh p95 của một request đơn lẻ trong Tempo với p95 của toàn tập: một span duration là quan sát của **một span**, không phải percentile toàn service.

---

## 7. Ví dụ 3 — Request rate, queue depth và memory

### 7.1. Request rate

```promql
sum(rate(http_requests_total{
  service="checkout-api"
}[$__rate_interval]))
```

- **Unit:** requests/s.
- **Calculation:** Last.
- **Sparkline:** Cho thấy traffic tăng hay giảm.
- **Màu:** Chỉ tô đỏ khi đã có **giới hạn capacity cụ thể**; traffic tăng không mặc nhiên là bất thường.

Đặt một thẻ **error ratio** bên cạnh **request rate** giúp phân biệt “số lượng lỗi tăng do traffic tăng” với “tỷ lệ lỗi thật sự tăng”.

### 7.2. Queue depth

Giả định metric gauge `payment_queue_depth` tồn tại:

```promql
sum(payment_queue_depth{service="payments"})
```

- **Unit:** items/requests đang chờ.
- **Calculation:** Last, kèm freshness.
- **Sparkline:** Hữu ích để thấy backlog tăng đều hay đột biến.
- **Threshold:** Dựa trên năng lực drain queue, SLA xử lý và thời gian chờ cho phép; không đặt chỉ vì “đường tăng trông xấu”.

Nếu query trả một số tức thời, muốn sparkline nên chuyển sang **range data** trong panel phù hợp thay vì chỉ dùng một instant result.

### 7.3. Memory resident

```promql
sum(process_resident_memory_bytes{
  job="checkout-api"
})
```

- **Unit:** bytes (SI hoặc IEC tùy quy ước).
- **Calculation:** Last.
- **Sparkline:** Nhìn xu hướng tăng dài hạn, nhưng một sparkline ngắn 15 phút không đủ khẳng định memory leak.
- **Threshold:** Gắn với giới hạn container/host tương ứng nếu mục tiêu là saturation. Một ngưỡng bytes cố định không tương đương trên các pod có memory limits khác nhau.

Với memory, thường hữu ích hơn khi thêm **tỷ lệ so với limit** nếu có telemetry đúng định nghĩa, thay vì tô màu tuyệt đối cho tất cả service.

---

## 8. Logs và traces có thể tạo trend nhỏ không?

**Có thể**, miễn là nguồn hoặc query trả **chuỗi thời gian số**, và người xem hiểu đúng số được đếm.

### 8.1. Loki: số dòng log timeout trong cửa sổ

Ví dụ LogQL:

```logql
sum(
  count_over_time(
    {service="checkout-api"} |= "timeout" [5m]
  )
)
```

Kết quả là **số dòng log khớp điều kiện trong cửa sổ nhìn lùi 5 phút**, ở mỗi thời điểm đánh giá. Nếu dùng panel **Stat + sparkline**:

- Con số lớn **Last** là số dòng log khớp trong cửa sổ gần nhất, không phải tổng số dòng trong cả 30 phút.
- Sparkline mô tả lịch sử **rolling count[5m]**.
- Đơn vị phù hợp là **lines per trailing 5 minutes**, không phải logs/second trừ khi dùng biểu thức tốc độ phù hợp.
- Một request có thể ghi nhiều logs, logging có thể bị rate limit/sampling; **không đồng nhất** số log timeout với số HTTP requests lỗi.

Nếu muốn hiển thị **logs/second**, có thể dùng một phép tính LogQL về tốc độ phù hợp, nhưng cần đặt đúng đơn vị.

### 8.2. Tempo: số lượng trace khác trace duration

Tempo thích hợp để xem từng trace hoặc truy vấn spans/traces theo những khả năng TraceQL/query mà triển khai hỗ trợ. Một trace được trả về dạng cấu trúc spans **không tự trở thành time series số** cho sparkline.

Để tạo thẻ `slow requests/s` hoặc `span error rate`, có thể sử dụng **span metrics** được sinh từ tracing (ví dụ metrics-generator/OTel spanmetrics) và lưu ở backend metrics như Prometheus/Mimir, sau đó query series numeric. Nguồn metric phải có sẵn; Grafana không tự tạo được một đường xu hướng đáng tin chỉ bằng cách mở một trace.

### 8.3. Liên kết để đi sâu

Một hàng KPI có thể gồm:

- **HTTP 5xx** từ Prometheus.
- **p95 latency** từ Prometheus.
- **Timeout log count** từ Loki.
- **Trace search link** sang Tempo qua Explore/data link và trace IDs/correlations nếu đã cấu hình.

Cả bốn hỗ trợ điều tra, nhưng các số liệu **không cùng mẫu số**. Khi sparkline của logs tăng cùng p95, đó là **tương quan**; phải đối chiếu traces, deployment, saturation và dependency telemetry trước khi kết luận nguyên nhân.

---

## 9. Năm nguyên tắc thiết kế một hàng KPI dễ đọc

### 9.1. Chọn 3–6 KPI quan trọng, không nhồi tất cả vào một hàng

Một dashboard on-call cho `checkout-api` có thể dùng bốn thẻ:

| Thẻ | Giá trị lớn | Sparkline | Hành động khi bất thường |
| --- | --- | --- | --- |
| **Traffic** | requests/s gần nhất | 30 phút | So với capacity và nguồn lỗi |
| **5xx ratio** | % gần nhất | 30 phút | Mở chi tiết theo route, status, version |
| **p95 latency** | ms/s gần nhất | 30 phút | Drill-down theo dependency/span |
| **Queue depth** | items gần nhất | 30 phút | So sánh drain rate, retries, worker health |

Các thẻ nên cùng **environment, service và time range**, ngoại trừ trường hợp cố ý khác và có ghi rõ. Người trực ca sẽ khó hiểu nếu error ratio nhìn 5 phút, p95 nhìn 1 giờ nhưng tiêu đề không tiết lộ.

### 9.2. Con số lớn phải có định nghĩa vận hành

Đặt tên `Error rate` có thể không đủ: đó là **requests/s** hay **% requests**? Tên tốt hơn:

- `Checkout 5xx ratio — latest, rolling 5m`.
- `Checkout p95 latency — latest, rolling 5m`.
- `Payment queue depth — latest gauge`.

Khi hai thẻ dùng thời gian nhìn lùi khác nhau, nêu rõ trong **description** hoặc title.

### 9.3. Màu là cảnh báo thứ cấp, không thay ngữ nghĩa

Một thẻ có chữ màu đỏ gây chú ý mạnh; chỉ dùng màu khi có chuẩn giải thích rõ. Có thể kết hợp:

- **Unit và thresholds:** Phù hợp metric.
- **Color mode:** Chỉ tô giá trị hoặc nền tùy độ nổi bật mong muốn.
- **Sparkline:** Hiện xu hướng; màu của vùng xu hướng không nhất thiết chứng minh mọi điểm trên đường đều nằm trong một trạng thái.
- **Description:** Mô tả cách tính, nguồn, giới hạn dữ liệu.

Không chỉ dựa vào màu (red/green) để diễn giải: người dùng có thể gặp vấn đề phân biệt màu hoặc dark/light theme. Giá trị, nhãn và ngưỡng cần tự giải thích được.

### 9.4. Chú ý kích thước màn hình

Sparkline càng nhỏ, càng dễ bỏ qua spike ngắn và khó hover chính xác. Trên dashboard nhiều cột:

- Kiểm tra ở **màn hình người trực ca thực sự dùng**.
- Tên panel ngắn nhưng đủ định nghĩa; không để chữ value cắt mất unit.
- Tránh quá nhiều chữ số thập phân trong big number.
- Nếu có cả value lẫn graph, thử các cỡ panel và layout trước khi publish.
- Khi cần đọc mốc thời gian spike, chuyển sang **Time series chi tiết**.

### 9.5. Mỗi KPI nên có lối mở đến dữ liệu chi tiết

Người trực ca thấy “5xx 5,2% và đang tăng” cần có cách đi tiếp:

1. Mở **Time series** phân rã theo `route`, `version` hoặc `zone`.
2. Sang **Explore/Loki** tìm logs trong khoảng spike.
3. Từ log hoặc exemplar, mở **Tempo trace** nếu có trace context.
4. Xem sự kiện deploy/annotations, giới hạn tài nguyên và backend dependencies.

Có thể dùng **data links, panel links hoặc dashboard links** theo cách Grafana/phiên bản cho phép. Link phải giữ đúng time range và variables/tenant; một URL chỉ mở trang Explore trống không phải correlation hữu ích.

---

## 10. Hiểu đúng thang thời gian, step và sparkline

### 10.1. Cùng metric, khác time range cho đường khác

Query:

```promql
sum(rate(http_requests_total{
  service="checkout-api"
}[$__rate_interval]))
```

Với dashboard chọn:

| Time range | Big number kiểu Last | Sparkline thể hiện | Rủi ro |
| --- | --- | --- | --- |
| Last 15m | Điểm cuối của series 15 phút | Hình dạng rất gần hiện tại | Khó thấy baseline dài |
| Last 1h | Điểm cuối của series 1 giờ | Có thể thấy chu kỳ ngắn và spike | Độ phân giải có thể bị điều chỉnh |
| Last 24h | Điểm cuối của series 24 giờ | Xu hướng ngày dài | Spike vài giây có thể bị làm mượt |
| Absolute 10:00–10:30 | Điểm cuối **trong khoảng cố định** | Lịch sử 10:00–10:30 | Không nên gọi là “now” nếu đang xem quá khứ |

Khi đổi dashboard time range, **sparkline và điểm cuối** có thể thay đổi vì query được đánh giá trên các mốc khác nhau. Vì vậy, hãy ghi rõ thời gian tương đối/absolute và refresh nếu người học so sánh hai lần chụp màn hình.

### 10.2. Sparkline không vẽ mọi sự kiện gốc

Một panel có width nhỏ và **Max data points** hạn chế có thể khiến Grafana/nguồn điều chỉnh step. Với Prometheus, các query range được đánh giá theo khoảng **step**; mỗi điểm `rate(...[$__rate_interval])` lại là ước lượng trong một cửa sổ.

Một spike ngắn vài giây có thể **không hiện rõ** trong sparkline 24 giờ, dù dữ liệu gốc còn tồn tại. Các bước kiểm tra:

- Mở **Time series panel** rộng hơn hoặc Explore.
- Giảm time range và xem các mẫu gần thời điểm spike.
- Kiểm tra step/Min interval/`$__rate_interval` ở Query inspector.
- Nếu cần phát hiện sự cố ngắn, xây alert theo query và evaluation phù hợp; đừng trông chờ sparkline thu nhỏ như detector chính.

### 10.3. Điểm cuối có thể là dữ liệu đến muộn

Một Stat dùng **Last (not null)** có thể vẫn hiển thị giá trị khi Prometheus scrape ngừng, Loki logs đến muộn hoặc SQL reporting batch bị trễ. Sparkline đôi khi “phẳng” hoặc có khoảng trống cuối nhưng số lớn không biến mất.

Với metric quan trọng, nên bổ sung một freshness indicator. Ví dụ đối với một series Prometheus có mẫu hiện tại:

```promql
time() - timestamp(up{job="checkout-api"})
```

Đơn vị là **seconds kể từ timestamp mẫu đang được chọn** ở thời điểm đánh giá. Đây **không phải** phép đo tổng quát độ trễ ingestion cho mọi backend, và nếu series đã biến mất khỏi lookback, query có thể không trả kết quả. Cần kiểm tra scrape health và backend khi sử dụng.

### 10.4. Khi sparkline có dữ liệu nhưng số là “No data”

Nếu Query inspector thấy raw series nhưng Stat tính ra No data, có thể:

- Calculation không phù hợp với field hoặc hàng cuối chứa null.
- Transformations đã đổi numeric field sang string, xóa field hoặc làm mất kết quả.
- Query refId A/B/C và expressions tham chiếu sai.
- **Value mappings** làm người xem thấy chữ khác giá trị.
- Unit, field overrides hoặc tên field sau transformation không khớp cấu hình.

Đừng tự đổi `No data` thành **0** để “panel đẹp hơn”; 0 là một phép đo hợp lệ, còn thiếu dữ liệu cần được điều tra riêng.

---

## 11. Thang đo sparkline: đừng chỉ nhìn độ dốc

### 11.1. Autoscale khiến biến động nhỏ trông rất lớn

Sparkline thường **không vẽ rõ trục Y**. Hai thẻ có thể cùng hiện đường tăng dốc:

- Thẻ A: Error ratio từ **0,1% lên 0,2%**.
- Thẻ B: Error ratio từ **2% lên 8%**.

Vì mỗi đường được co giãn theo dữ liệu của nó, hình dạng có thể giống nhau, nhưng **mức độ nghiêm trọng không tương đương**.

Phải luôn đọc **số lớn, Unit, ngưỡng và mô tả**. Nếu so sánh quy mô giữa các services, dùng một **Time series chi tiết với trục chung** hoặc bảng có giá trị tuyệt đối phù hợp.

### 11.2. Hard/soft bounds khác với tính ngưỡng

Nếu visualization/phiên bản hỗ trợ các tùy chọn **Min, Max, Soft min, Soft max**, chúng chi phối miền giá trị được vẽ, không thay thế phép tính trong query. Hard max có thể làm điểm ngoài dải bị cắt; soft max là mức gợi ý cho auto-scale khi có dữ liệu vượt ngưỡng.

Trong Stat sparkline, cách vẽ và các tùy chọn trục có thể ít chi tiết hơn Time series panel. Đừng suy ra rằng cài đặt axis cho một Time series sẽ áp dụng giống hệt lên mọi phiên bản Stat.

Nếu cần chứng minh chính xác điểm cực trị, hãy dùng **Time series panel hoặc Inspect → Data**. Sparkline chỉ làm nhiệm vụ tóm tắt.

### 11.3. Threshold phải cùng đơn vị field

Ví dụ p95 query trả `0.65` **seconds**. Mốc cảnh báo **500 ms** tương đương **0.5** trong truy vấn seconds. Không nhập threshold `500` rồi nghĩ Grafana tự hiểu mili giây vì tooltip hiển thị 650 ms.

Tương tự, ratio `0.05` tương đương 5%; ngưỡng 5% phải nhập `0.05` nếu field giữ thang 0–1, hoặc `5` nếu query đã nhân 100 và field giữ 0–100.

---

## 12. Khi cần KPI tổng hợp khác với điểm cuối của sparkline

Giả sử product owner muốn:

- **Số lớn:** % lỗi gộp của **30 phút**.
- **Sparkline:** % lỗi của mỗi cửa sổ **5 phút** theo thời gian.

Hai phép tính **không đồng nhất**. Tỷ lệ lỗi gộp 30 phút cần lấy tổng số lỗi chia tổng số requests trong 30 phút; không phải trung bình số học của các ratio 5 phút.

### 12.1. Tính ratio gộp 30 phút

Ví dụ với counter Prometheus, tại một thời điểm đánh giá:

```promql
sum(increase(http_requests_total{
  service="checkout-api",
  status=~"5.."
}[30m]))
/
clamp_min(
  sum(increase(http_requests_total{
    service="checkout-api"
  }[30m])),
  1e-9
)
```

Đơn vị **fraction 0–1**. Nếu dùng query **Instant**, biểu thức trả một giá trị hiện tại; không cung cấp sparkline 30 phút trong cùng một series chỉ có một điểm.

### 12.2. Tạo chuỗi xu hướng 5 phút

```promql
sum(rate(http_requests_total{
  service="checkout-api",
  status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout-api"
  }[5m])),
  1e-9
)
```

Với Range query trong time range 30 phút, biểu thức tạo các điểm tỷ lệ trong cửa sổ 5 phút tại các bước đánh giá. **Last** của chuỗi này là ratio của 5 phút cuối, không phải tỷ lệ gộp 30 phút.

### 12.3. Thiết kế trình bày để không trộn hai nghĩa

Có thể dùng:

- Một **Stat** cho “5xx ratio, total over 30m” dựa vào query aggregate 30 phút, kèm một **Time series nhỏ** cho “rolling 5m ratio”.
- Hai panels cạnh nhau trong một group KPI, cùng tiêu đề/chú giải giải thích cửa sổ.
- Một giải pháp composition dùng **hai queries và field selection/transformations** nếu phiên bản hỗ trợ, nhưng phải kiểm tra rằng **không xuất hiện hai số lớn hoặc sparkline sai nguồn**.

Trường hợp chưa có cách kết hợp gọn, **hai panels rõ ràng tốt hơn một Stat nhập nhằng**. Mục tiêu là truyền đạt dữ liệu trung thực, không cố ép tất cả vào một control.

---

## 13. Quy trình xây một hàng KPI hoàn chỉnh

### Bối cảnh

Đội vận hành một hệ `checkout-api` dùng:

- **Prometheus** lưu request counters và latency histograms.
- **Loki** lưu logs từ ứng dụng.
- **Tempo** lưu traces (nếu đã instrument và truyền trace context).
- **Grafana** để xem dashboard, Explore, variables, transformations, links và cấu hình phân quyền/provisioning.

Yêu cầu: khi trực ca mở dashboard production, phải biết **traffic, error ratio, p95 latency và backlog hiện tại**, đồng thời thấy xu hướng 30 phút.

### Bước 1 — Định nghĩa bốn đại lượng

| KPI | Query/metric | Đơn vị | Giảm điểm (reduction) |
| --- | --- | --- | --- |
| Request throughput | `sum(rate(http_requests_total[...]))` | requests/s | Last |
| HTTP 5xx ratio | `5xx rate / all requests rate` | fraction → % | Last |
| HTTP p95 latency | `histogram_quantile(0.95,...)` | seconds | Last |
| Queue depth | `sum(payment_queue_depth)` | items | Last |

Chỉ chọn **Last** khi “số hiện tại” đúng là mục đích. Nếu business question là “đỉnh backlog trong 30 phút”, chọn **Max** và đặt lại nhãn.

### Bước 2 — Tạo một panel chuẩn làm mẫu

Chọn thẻ HTTP 5xx. Đặt:

- Query Range với `$__rate_interval`.
- **Stat**, **Show Calculate**, **Calculation Last (not null)**.
- **Graph mode Area**, **Unit Percent (0.0–1.0)**.
- Thresholds dựa trên `0.02`/`0.05` giả định.
- Title và description có định nghĩa thời gian, environment.

Kiểm tra raw values và điểm cuối trong Explore. Nếu panel trống, kiểm tra query datasource/labels/interval trước khi chỉnh style.

### Bước 3 — Nhân cấu trúc, không nhân ngưỡng bừa bãi

Nhân panel để giữ bố cục có thể tiết kiệm thao tác, nhưng phải đổi:

- **Query** sang đúng metric.
- **Unit** theo đại lượng mới.
- **Thresholds** và Color mode theo chính sách của đại lượng.
- **Calculation** nếu không phải số hiện tại.
- **Title/Description** để tránh thẻ p95 vẫn mang tên 5xx.
- **Data links** theo nguồn và hành động điều tra phù hợp.

Đặc biệt, thresholds 5% lỗi không áp dụng cho queue depth hay bytes memory.

### Bước 4 — Kiểm tra ở nhiều điều kiện

Thử dashboard trong các trạng thái:

1. **Healthy:** Số và màu bình thường; sparkline ổn định.
2. **Spike:** Big number thay đổi, sparkline cho thấy peak hoặc lịch sử biến động.
3. **Hồi phục:** Số lớn trở lại vùng thường, sparkline vẫn lưu dấu spike trong time range.
4. **No data:** Panel không âm thầm hiện số cũ như hiện tại.
5. **Low traffic:** Error ratio có thể dao động lớn; nên nhìn request rate cùng lúc.
6. **Multi-series:** Thẻ không vô tình hiện nhiều số hoặc dùng Reduce khác mong muốn.
7. **Refresh/time range:** Thử 15m, 1h và absolute range để biết tác động của thời gian.

### Bước 5 — Liên kết hành động

Gắn links từ panel sang dashboard/truy vấn chi tiết hoặc Explore với các biến service, environment và khoảng thời gian phù hợp. Từ lỗi HTTP trong logs, có thể mở trace trong Tempo nếu logging/tracing đã được cấu hình tương ứng. Sparkline giúp quyết định **đi đâu tiếp**, chứ không tự trả lời “vì sao lỗi tăng”.

### Bước 6 — Provision và quản lý quyền

Khi tổ chức dùng file provisioning/IaC, lưu ổn định **dashboard JSON, data source UID, query definitions, units, thresholds và links**. Không chỉ copy ảnh panel: cấu hình truy vấn và reduction mới quyết định nội dung.

Dùng teams/folders/dashboard permissions và **quyền truy cập data source** phù hợp. Không coi việc ẩn một KPI hay không cho sửa panel là biện pháp bảo vệ dữ liệu trong backend nếu người dùng vẫn có quyền query data source.

---

## 14. Khắc phục sự cố: số lớn và sparkline không khớp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Big number đúng nhưng không có sparkline | Query Instant hoặc chỉ một numeric point | Kiểm tra query Range, frame Time+Value và Graph mode |
| Sparkline có điểm nhưng số lớn là No data | Reduction gặp null, transform đổi field, expression lỗi | Inspect Data, Value options và field type |
| Big number không trùng giá trị cuối của đường | Chọn Mean/Max hoặc kết quả có nhiều fields | Kiểm tra Calculation, refId, transformations |
| Số cuối trông ổn dù pipeline đã ngừng | Last (not null) lấy mẫu cũ | Kiểm tra timestamp cuối và metric freshness |
| KPI chuyển xanh/đỏ sai | Thresholds đặt theo thang % không khớp query | Kiểm tra raw fraction vs percent và Unit |
| Biểu đồ trông tăng mạnh nhưng giá trị đổi ít | Sparkline auto-scale | Mở Time series chi tiết với trục định nghĩa rõ |
| Đỉnh rất ngắn biến mất | Độ phân giải/thời gian tổng hợp quá thô | Giảm time range, xem step và raw data |
| Màu khác giữa dashboard và editor | Time range/variables khác, series/field overrides khác | So sánh query và field trong Query inspector |
| Panel hiện nhiều số nhỏ thay vì một KPI | Show All values hoặc nhiều numeric fields | Chọn Show Calculate, lọc field và kiểm tra grouping |
| Tỷ lệ lỗi tăng khi traffic gần bằng 0 | Mẫu số thấp hoặc series biến mất | Hiển thị request rate, kiểm tra numerator/denominator |
| Log count và HTTP 5xx khác nhau | Log count đếm dòng, không phải request | Ghi rõ đơn vị và nguồn; không bắt buộc bằng nhau |
| Sparkline chỉ còn đường ngang | Dữ liệu không đổi, downsampling mạnh hoặc filler null | Xem raw samples, step, missing-data handling |

### Dùng Query inspector theo đúng thứ tự

1. Ghi **service, environment, time range, refresh và data source UID**.
2. Mở **Inspect → Query** hoặc Query inspector, xem expression sau nội suy, query type, interval/step và response.
3. Kiểm tra **Data** có series thời gian không, timestamps cuối có mới không.
4. So sánh điểm cuối raw với số lớn tính theo Reduction.
5. Kiểm tra Transformations, Value options, Unit, Thresholds và Graph mode.
6. Đối chiếu bằng Explore hoặc một Time series panel cùng query để thấy trục rõ.
7. Sửa **một yếu tố mỗi lần** rồi Refresh lại.

Nhờ vậy, có thể phân biệt lỗi tại nguồn, sai phép tính, dữ liệu trễ và cấu hình hiển thị.

---

## 15. Những hiểu lầm cần tránh

**“Số lớn chính là giá trị hiện tại của hệ thống.”** Chưa chắc. Nó là kết quả của **Calculation** và tập dữ liệu trong time range. Last có thể cũ; Max là đỉnh quá khứ; Mean không nhất thiết là giá trị hiện tại.

**“Đường đi lên nghĩa là hệ thống đang xấu đi.”** Không phải với mọi chỉ số. Throughput tăng có thể tốt; backlog tăng có thể xấu; cache hit ratio tăng thường tốt; error ratio tăng thường xấu. Hướng tốt/xấu phụ thuộc **định nghĩa đại lượng và ngữ cảnh**.

**“Sparkline không có peak nên không có sự cố.”** Peak ngắn có thể bị downsampling, dữ liệu nguồn có thể chưa đến hoặc query có smoothing window. Mở Time series/Explore và kiểm tra raw data trước khi kết luận.

**“Con số màu đỏ nghĩa là alert đã firing.”** Color thresholds trong panel và **alert evaluator** là hai cấu hình riêng. Alerting có rule, evaluation interval, pending period, No Data behavior và expressions có thể khác.

**“Một panel đủ để tìm nguyên nhân.”** Stat + sparkline chỉ là **tổng quan**. Muốn xác định nguyên nhân cần phân rã metrics, xem logs/traces, thời điểm deploy và các giả thuyết cạnh tranh.

---

## 16. Bài tập thực hành và đáp án

### Bài 1 — Last hay Mean?

Một time series `queue_depth` trong năm mốc liên tiếp có giá trị `5, 10, 20, 15, 8`. Bạn muốn thẻ hiển thị số lượng item chờ **gần nhất** và vẫn thấy queue từng tăng lên 20.

**Câu hỏi:** Chọn Calculation nào? Big number nên là bao nhiêu? Sparkline nên thể hiện chuỗi nào?

### Bài 2 — Max có còn là “current”?

Một Stat panel hiển thị `1500 ms` trong khi dữ liệu p95 theo các điểm là `200, 300, 1500, 400, 250 ms`. Calculation được chọn là **Max**.

**Câu hỏi:** Tiêu đề “Current p95” có phù hợp không? Nên đổi tiêu đề hoặc Calculation thế nào?

### Bài 3 — Ratio và thresholds

PromQL trả `0.035` cho error ratio. Panel dùng **Percent (0.0–1.0)**. Chính sách giả định warning ≥ 2%, critical ≥ 5%.

**Câu hỏi:** Big number hiển thị bao nhiêu? Thresholds raw nên đặt ở các mức số nào?

### Bài 4 — Không có sparkline

Bạn dùng Prometheus **Instant query** cho `sum(rate(http_requests_total[5m]))`. Stat hiện `80 requests/s` nhưng không có đường nhỏ.

**Câu hỏi:** Những điều kiện cần kiểm tra để có sparkline?

### Bài 5 — Thẻ hiển thị 3% nhưng dữ liệu đã cũ

Stat đặt **Last (not null)**. Điểm gần nhất có giá trị 3% nhưng timestamp đã cách hiện tại 12 phút, trong khi Prometheus scrape mỗi 30 giây.

**Câu hỏi:** Có nên coi 3% là chỉ số hiện tại? Cần hiển thị/kiểm tra gì?

### Bài 6 — Trung bình các tỷ lệ

Trong 5 phút A có **1 lỗi / 10 requests = 10%**. Trong 5 phút B có **10 lỗi / 1000 requests = 1%**.

**Câu hỏi:** Trung bình hai tỷ lệ theo số học là bao nhiêu? Tỷ lệ lỗi gộp cả 10 phút là bao nhiêu? Nếu muốn big number “total 10m error ratio”, nên tính thế nào?

### Bài 7 — Sparkline và p95

Bốn điểm p95 của các cửa sổ nhỏ là `200, 300, 400, 500 ms`. Một người dùng lấy Mean để báo “p95 của toàn giờ = 350 ms”.

**Câu hỏi:** Phát biểu đó có chính xác không? Cần dữ liệu nào để tính p95 của toàn giờ?

### Bài 8 — Liên kết tín hiệu

Error ratio và Loki timeout-log count cùng tăng. Có thể kết luận ngay DB là nguyên nhân không? Hãy nêu ba bước drill-down từ KPI.

### Đáp án gợi ý

1. Chọn **Last/Last (not null)** nếu dữ liệu mới và có chất lượng phù hợp. Big number **8 items**. Sparkline diễn tả **5 → 10 → 20 → 15 → 8**.
2. Không phù hợp; 1500 là **đỉnh trong khoảng**, không phải current. Đổi tên `Peak p95 (window)` hoặc dùng Last để hiển thị **250 ms**.
3. Big number khoảng **3,5%**. Thresholds raw là **0.02** và **0.05**; không nhập 2 và 5 khi field giữ fraction.
4. Kiểm tra **Range query**, đủ nhiều mẫu có timestamp, Graph mode **Area**, field số, transformations và các query options; Instant query một điểm không tạo chuỗi xu hướng.
5. **Không.** Đây là mẫu cũ. Thêm chỉ báo freshness/last-sample age, kiểm tra scrape health, ingestion, query lookback và No Data handling; không ghi “live” nếu chưa xác nhận.
6. Trung bình hai tỷ lệ là **5,5%**, nhưng tỷ lệ gộp = **11/1010 ≈ 1,089%**. Muốn ratio toàn khoảng, lấy tổng lỗi chia tổng requests trong cùng 10 phút, không lấy Mean của hai ratios.
7. **Không.** Mean của các p95 không bằng p95 gộp. Cần phân phối/histogram buckets của toàn bộ request trong giờ (hoặc cách ước lượng thống kê phù hợp), rồi tính quantile trên phân phối tổng hợp.
8. **Chưa.** Cần mở Time series phân rã theo route/version/zone; đối chiếu Loki logs cùng thời gian, tìm trace ID; mở Tempo để xác định span chậm và kiểm tra dependency/config/deploy trước khi đưa ra giả thuyết nguyên nhân.

---

## 17. Checklist trước khi công bố thẻ KPI có sparkline

- [ ] Số lớn có **đại lượng, đơn vị, phạm vi và Calculation** rõ ràng.
- [ ] Sparkline lấy từ **time series có đủ timestamps và numeric points**, không phải instant scalar.
- [ ] Big number và sparkline dùng **cùng định nghĩa** hoặc nêu rõ nếu khác query/cửa sổ.
- [ ] Đã phân biệt **Last/Max/Mean** và tránh lấy Mean của ratios/p95 như một giá trị gộp.
- [ ] Unit khớp raw field sau query/transformation; không nhầm fraction với percent.
- [ ] Thresholds có cơ sở từ SLO/capacity và cùng đơn vị với giá trị field.
- [ ] Color mode và Graph mode đọc được ở cả giao diện sáng/tối, màn hình thực tế.
- [ ] Không dựa vào hướng sparkline khi chưa biết metric **tăng là tốt hay xấu**.
- [ ] Đã thử tình huống **spike, low traffic, No Data, late data và stale Last**.
- [ ] Đã kiểm tra số cuối trong **Explore / Query inspector**, đặc biệt khi dùng transformations.
- [ ] Có đường dẫn tới **Time series chi tiết, Loki logs, Tempo traces** nếu cần.
- [ ] Dashboard variables, data source UID, phân quyền và provisioning được kiểm tra.

## 18. Tổng kết và tài liệu đọc thêm

**Big number giúp đọc trạng thái, sparkline giúp đọc biến động.** Trong Grafana Stat panel, hai thành phần thường dùng chung chuỗi time series: **Calculation** chọn giá trị đại diện, còn **Graph mode** thể hiện xu hướng nhỏ. Một thẻ KPI tốt không chỉ đẹp mắt mà phải có định nghĩa chỉ số, đơn vị, time range, reduction, thresholds và độ mới dữ liệu đáng tin.

Khi thấy số lớn bất thường, hãy mở biểu đồ chi tiết và liên kết sang Explore/Prometheus, Loki, Tempo để tìm bằng chứng. Đừng suy ra nguyên nhân chỉ từ hình dạng sparkline hoặc màu của KPI.

Tài liệu chính thức để tra cứu theo phiên bản Grafana:

- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
