# Phối hợp tùy chọn chung với nhiều override mà không gây xung đột

## Mục tiêu bài học

Một Grafana Table của hệ thống `checkout-api` có bốn cột: **tỷ lệ lỗi**, **p95 latency**, **request rate** và **bộ nhớ**. Người thiết kế muốn mỗi cột hiển thị đúng đơn vị, có tên dễ đọc và màu phù hợp. Tuy nhiên, họ đặt **Unit = Percent** trong Standard options chung, sau đó tạo thêm một override theo regex `.*` để đổi màu và một override riêng cho `p95_latency` để hiển thị milliseconds. Kết quả là bảng có thể chứa các giá trị vô nghĩa: bộ nhớ hiện phần trăm, trường mới cũng bị định dạng nhầm, hoặc một quy tắc áp dụng rộng vô tình che cấu hình cụ thể.

Đó không phải lỗi của dữ liệu nguồn. Đây là lỗi **phạm vi áp dụng (scope)** và **tương tác giữa các quy tắc định dạng**.

Trong Grafana, **Standard options** cung cấp mặc định cho các fields phù hợp trong panel. **Field overrides** cho phép chỉ định các cấu hình khác cho **một hoặc một nhóm fields** theo matcher như tên trường, biểu thức chính quy, kiểu dữ liệu hay refId truy vấn, tùy phiên bản. Phối hợp hai lớp này một cách có chủ đích giúp dashboard nhất quán mà không làm hỏng các fields mới.

Bài thuộc chương **Tùy biến trường**, nằm trong module `OBSERVABILITY_VISUALIZATION_GRAFANA` về thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài này, bạn có thể:

1. Phân biệt **Standard options chung**, **override matcher**, **override properties**, và **cấu hình được áp dụng sau cùng cho từng field**.
2. Chọn đúng phạm vi cho **Unit, Decimals, Display name, Min/Max, Thresholds, Value mappings, Color scheme** và các thuộc tính visualization hỗ trợ.
3. Thiết kế nhiều overrides **không chồng lấn gây tranh chấp**; nhận diện nơi cần nhóm fields và nơi bắt buộc chọn theo field riêng.
4. Xử lý các fields từ nhiều queries hoặc data sources; hiểu tác động của **refId, labels, alias, transformations** và data frames.
5. Xác minh raw data và cấu hình hiển thị bằng **Inspect → Data, Query inspector, Explore** trong các trường hợp healthy, lỗi, null và dashboard variables thay đổi.
6. Duy trì cấu hình trong dashboard JSON/provisioning bằng cách kiểm thử khi schema hoặc phiên bản Grafana thay đổi.

> **Quy tắc thiết kế:** Dùng mặc định chung **chỉ cho những gì thật sự chung**. Mỗi override nên có **một mục đích rõ, matcher hẹp vừa đủ**, và nếu hai overrides cùng chạm một property trên một field, cần chủ động loại bỏ hoặc kiểm thử xung đột đó.

---

## 1. Bốn lớp của một field trong Grafana

Một giá trị đi qua nhiều bước trước khi trở thành chữ và màu trên màn hình:

```mermaid
flowchart LR
  A["Prometheus / Loki / SQL / nguồn khác"] --> B["Query A, B, C<br/>Data frames + labels"]
  B --> C["Transformations<br/>Join, Rename, Reduce..."]
  C --> D["Standard options<br/>mặc định cho fields"]
  D --> E["Field overrides<br/>matcher + properties"]
  E --> F["Visualization<br/>Table / Time series / Stat"]
  C -.-> G["Inspect Data / Query inspector<br/>kiểm tra dữ liệu trước format"]
```

Các bước trong sơ đồ là mô hình tư duy để debug. Tùy phiên bản/plugin và loại visualization, cách Grafana tổ chức display processor, overrides và transformations có chi tiết triển khai khác nhau. Điều quan trọng đối với người thiết kế là: **giá trị gốc và logic truy vấn không tự thay đổi chỉ vì một property định dạng được override**.

### 1.1. Standard options chung

Trong **Edit panel → Standard options** hoặc khu vực tương đương, bạn thường thấy:

- **Unit:** Số đang được đọc theo seconds, bytes, percent, requests/s...
- **Decimals:** Số chữ số thập phân trình bày.
- **Display name:** Tên field/series trong legend, tooltip, bảng hoặc Stat.
- **No value:** Chuỗi thay thế khi không có giá trị trong ngữ cảnh hỗ trợ.
- **Min/Max và một số thuộc tính hiển thị khác:** Tùy visualization và phiên bản.

Nếu đặt **Decimals = 2** làm mặc định, hầu hết các numeric fields phù hợp có thể nhận cùng độ chính xác trừ trường bị override. Nếu đặt **Unit = seconds** mặc định nhưng panel còn có **memory_bytes**, bạn đã tạo ra rủi ro ngay từ lớp mặc định.

### 1.2. Một override gồm gì?

Một Field override có hai phần:

1. **Matcher:** Chọn những field nào khớp. Ví dụ field tên `error_ratio`.
2. **Properties:** Các thuộc tính bị đặt khác với mặc định. Ví dụ Unit = percent 0–1, Decimals = 1, Display name = “HTTP 5xx ratio”.

Có thể hình dung:

```text
Override: "Error ratio"
  Matcher: field name == "error_ratio"
  Properties:
    Unit: Percent (0.0–1.0)
    Decimals: 1
    Display name: "HTTP 5xx ratio"
```

Đây là mô tả logic, không phải câu lệnh cấu hình nhập trực tiếp. Cùng một field có thể **khớp nhiều overrides**; đó là nguồn xung đột cần quản lý.

### 1.3. Mặc định khác với ngoại lệ

| Điều cần đặt | Áp mặc định chung khi | Dùng override khi |
| --- | --- | --- |
| Unit | Mọi numeric fields cùng đơn vị | Panel chứa % + ms + bytes hoặc nhiều đơn vị |
| Decimals | Mọi fields cần cùng độ chính xác trình bày | Tỷ lệ nhỏ cần 3 chữ số, count cần 0 |
| Display name | Chỉ có một field hoặc quy ước tên chung vẫn phân biệt được | Nhiều series cần tên theo service/region hoặc alias riêng |
| Color | Quy tắc màu có cùng ý nghĩa cho mọi fields | Một field tăng là xấu, field khác tăng là tốt |
| Thresholds | Tất cả fields có cùng thang/ngưỡng nghiệp vụ | Error ratio 5% và latency 500 ms khác ngưỡng |
| Min/Max | Các fields dùng cùng thang đo và cần so sánh | Có fields khác miền hoặc cần giữ cực trị |
| No value | Cách diễn giải missing giống nhau | Missing của một field có ngữ nghĩa đặc thù |
| Value mappings | Tất cả fields cùng mã trạng thái và contract | Chỉ trường `state_code` là enum; các số khác không phải |

**Đừng áp một cấu hình chung lên nhiều field chỉ vì chúng đều có type number.** Một numeric field có thể là counter, gauge, duration, tỷ lệ, enum hay timestamp.

---

## 2. Một bài toán cụ thể: bốn trường, bốn đơn vị

Giả sử Table trả kết quả sau cho môi trường production:

| service | error_ratio | p95_latency_seconds | request_rate | memory_bytes |
| --- | ---: | ---: | ---: | ---: |
| checkout-api | 0.038 | 0.42 | 84.7 | 1,073,741,824 |
| payment-api | 0.061 | 0.78 | 32.4 | 536,870,912 |
| catalog-api | 0.004 | 0.12 | 218.2 | 2,147,483,648 |

Ý nghĩa:

- `error_ratio = 0.038` là **fraction**, cần hiển thị **3,8%**.
- `p95_latency_seconds = 0.42` là **0,42 giây**, tương đương **420 ms**.
- `request_rate = 84.7` là **84,7 requests/giây**.
- `memory_bytes = 1,073,741,824` là **bytes**, tương đương **1 GiB**.
- `service` là chuỗi định danh, không cần Unit numeric.

### 2.1. Cách cấu hình gây lỗi

Người thiết kế đặt Standard options:

```text
Unit = Percent (0.0–1.0)
Decimals = 1
Display name = "Status"
```

Khi đó, nếu không có override đúng:

- Latency `0.42` có thể bị trình bày như **42%**.
- Request rate `84.7` có thể thành **8.470%** nếu field formatter hiểu theo fraction.
- Memory bytes mang định dạng tỷ lệ, hoàn toàn mất nghĩa.
- Nhiều fields có cùng tên “Status”, khiến Table hoặc legend khó phân biệt.

Thêm hàng loạt overrides sau đó để sửa từng trường là có thể, nhưng sẽ để lại **mặc định sai có nguy cơ ảnh hưởng field mới**. Cách tốt hơn là điều chỉnh ngay thiết kế lớp mặc định.

### 2.2. Thiết kế bền vững

Đặt Standard options chung chỉ cho thuộc tính an toàn, ví dụ:

```text
Decimals = 2
No value = "—"
Unit = None (không gán một đơn vị cụ thể cho mọi field)
Display name = mặc định theo field
```

Rồi áp các overrides:

| Matcher | Properties cần ghi đè | Kết quả mong muốn |
| --- | --- | --- |
| Field name = `error_ratio` | Unit Percent (0.0–1.0); Decimals 1; Display name “HTTP 5xx ratio” | **3,8%** |
| Field name = `p95_latency_seconds` | Unit seconds; Decimals 2; Display name “HTTP p95 latency” | **0,42 s** hoặc format time tương đương |
| Field name = `request_rate` | Unit requests/s; Decimals 1; Display name “HTTP requests/s” | **84,7 req/s** |
| Field name = `memory_bytes` | Unit bytes (IEC); Decimals 1; Display name “Resident memory” | **1,0 GiB** |
| Field name = `service` | Display name “Service” | **checkout-api** |

**Kết quả:** Nếu query sau này thêm field `error_budget_remaining`, field mới sẽ **không bị ép sai thành percent bởi một default toàn panel**. Tất nhiên vẫn cần thêm override/kiểm thử cho field mới khi nghiệp vụ yêu cầu.

### 2.3. Tại sao không đặt chung Display name?

Display name cố định mang tính áp dụng cho field. Nếu mọi fields đều thành “Health”, giá trị và đơn vị có thể đúng nhưng người dùng không biết đang đọc **tỷ lệ lỗi** hay **bộ nhớ**. Trong multi-field panel, để tên mặc định theo field hoặc đặt tên theo từng override là an toàn hơn.

---

## 3. Chọn matcher có chủ đích

Grafana cung cấp các kiểu matcher phổ biến trong Field overrides; tùy phiên bản/visualization có thể gồm:

| Kiểu matcher | Ví dụ | Phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **Fields with name** | `error_ratio` | Một field xác định | Đổi alias/transform có thể làm không khớp |
| **Fields with name matching regex** | `^latency_.*_seconds$` | Nhóm fields có quy ước tên ổn định | Regex quá rộng áp nhầm field |
| **Fields with type** | Number | Thuộc tính chung cho fields cùng type | Number gồm nhiều đơn vị và ý nghĩa |
| **Fields returned by query** | Query A/B | Nhóm fields cùng truy vấn và ngữ nghĩa | Query refId có thể đổi; transformation gộp frames |
| **Matcher khác do plugin/version cung cấp** | Theo điều kiện UI hiện có | Trường hợp chuyên biệt | Không thể suy ra hoạt động chỉ từ tên matcher |

Tên tùy chọn và vị trí cụ thể cần kiểm tra trên **Grafana đang triển khai**. Không phải mọi phiên bản hoặc panel đều cung cấp tất cả matcher giống nhau.

### 3.1. Matcher theo tên chính xác

Dùng khi một field có **định nghĩa duy nhất**:

```text
Fields with name: p95_latency_seconds
  Unit: seconds
  Decimals: 2
  Display name: HTTP p95 latency
```

Ưu điểm: dễ audit và ít trùng. Nhược điểm: nếu SQL đổi alias từ `p95_latency_seconds` thành `latency_p95_seconds`, override có thể không còn áp dụng.

**Cách bảo trì:** Đặt alias có hợp đồng ổn định và kiểm tra tên field sau transformations. Khi query thay đổi, đánh giá lại matcher.

### 3.2. Matcher theo regex

Giả sử nhóm latency fields cùng đơn vị seconds:

```text
http_latency_p50_seconds
http_latency_p95_seconds
http_latency_p99_seconds
```

Regex tương đối chặt:

```regex
^http_latency_p(50|95|99)_seconds$
```

Override áp cho cả ba:

```text
Unit = seconds
Decimals = 2
```

Có thể tạo override riêng cho p99 chỉ đổi **Display name** thành “HTTP p99 latency” mà không đụng Unit/Decimals. Đây là trường hợp **nhiều overrides cùng khớp nhưng không tranh chấp thuộc tính**, nếu phạm vi và tên vẫn ổn định.

Regex quá rộng như `.*latency.*` nguy hiểm vì có thể match cả:

- `latency_seconds`.
- `latency_ms`.
- `latency_bucket_count`.
- `latency_slo_ratio`.

Các fields trên **không cùng đơn vị**. Quy tắc matcher tốt là **khớp theo cả đại lượng và suffix đơn vị** khi tên field được quy chuẩn.

### 3.3. Matcher theo kiểu dữ liệu

Ví dụ tất cả numeric fields trong một bảng đều muốn có **Decimals = 2** mặc định. Matcher type Number có thể phù hợp cho yêu cầu này.

Nhưng gán **Unit = Percent** cho mọi numeric fields là không an toàn nếu có seconds, bytes, count hoặc state code.

**Quy tắc:** Matcher theo type thích hợp với **đặc điểm hiển thị ít phụ thuộc ngữ nghĩa**, không thích hợp để suy ra đơn vị đo hoặc mức độ nguy cấp.

### 3.4. Matcher theo query refId

Một panel Time series có nhiều queries:

- **A:** Error ratio (fraction 0–1).
- **B:** Request rate (requests/s).
- **C:** CPU usage (cores).

Có thể đặt override “Fields returned by query A” để Unit percent, query B để requests/s, query C để cores — **nếu kết quả thực tế vẫn giữ được association với refId**.

Đây là cách hữu ích khi **mỗi query trả nhiều series có cùng đại lượng**, ví dụ A trả error ratio theo từng region. Tuy nhiên:

- Một query có thể trả nhiều fields không đồng nhất sau transformations.
- RefId A/B/C có thể bị tái sắp xếp khi người thiết kế thay query.
- Join/Merge/Reduce hoặc data source plugin có thể làm nguồn gốc field khó nhận diện hơn.
- Nếu query A chứa cả latency và request count, áp Unit chung theo query vẫn sai.

Hãy xác minh **fields thực tế được matcher chọn** sau mọi thay đổi và không coi refId là hợp đồng ngữ nghĩa vĩnh viễn.

---

## 4. Cách xác định xung đột override

### 4.1. Xung đột là gì?

Hai overrides **xung đột** khi:

1. Chúng cùng khớp **một field**.
2. Cùng đặt **một property**.
3. Hai giá trị property **khác nhau hoặc mâu thuẫn về nghĩa**.

Ví dụ:

```text
Override A:
  Matcher = regex ".*latency.*"
  Unit = milliseconds

Override B:
  Matcher = name "p95_latency_seconds"
  Unit = seconds
```

Field `p95_latency_seconds` khớp cả A và B. Unit là một property được đặt **hai lần** với hai nghĩa đối lập. Kết quả có thể phụ thuộc **thứ tự và cơ chế áp dụng overrides trong phiên bản Grafana**; người bảo trì có thể thay thứ tự hoặc thêm một rule mà không nhận ra. Dù UI hiện tại cho kết quả đúng, cấu hình vẫn **khó bảo trì**.

### 4.2. Không phải mọi chồng lấn đều có hại

```text
Override A:
  Matcher = regex "^http_latency_p(50|95|99)_seconds$"
  Unit = seconds

Override B:
  Matcher = name "http_latency_p99_seconds"
  Display name = "HTTP p99 latency"
```

Field p99 khớp cả hai, nhưng:

- A chỉ đặt **Unit**.
- B chỉ đặt **Display name**.

Không có cùng property bị tranh chấp. Chồng lấn như vậy **có thể chấp nhận** nếu cả hai được ghi chú và kiểm thử. Tuy nhiên càng nhiều quy tắc chồng lấn, người bảo trì càng khó hình dung cấu hình cuối; ưu tiên thiết kế đơn giản khi có thể.

### 4.3. Ma trận xung đột

| Override 1 | Override 2 | Field bị ảnh hưởng | Đánh giá |
| --- | --- | --- | --- |
| Regex `^.*_seconds$`: Unit seconds | Name `p95_latency_seconds`: Display name rõ | `p95_latency_seconds` | **Có thể an toàn**, properties khác nhau |
| Regex `.*latency.*`: Unit ms | Name `p95_latency_seconds`: Unit seconds | `p95_latency_seconds` | **Xung đột Unit** |
| Type Number: Decimals 2 | Name `requests_total`: Decimals 0 | `requests_total` | **Đè có chủ đích hoặc xung đột**; cần ghi rõ và kiểm tra |
| Query A: Thresholds 0.05 | Name `error_ratio`: Thresholds 0.02/0.05 | `error_ratio` từ A | **Tranh chấp Thresholds** |
| Regex `^state_.*`: Value mappings enum | Name `state_age_seconds`: Unit seconds | `state_age_seconds` | **Có nguy cơ mapping sai** nếu regex bắt nhầm tuổi mẫu |
| Name `region`: Display name Region | Name `error_ratio`: Unit percent | Không chung field | **Không xung đột** |

Trường hợp **Number Decimals 2** và **requests_total Decimals 0** có thể là thiết kế “default chung → ngoại lệ cụ thể”, nhưng nếu chuyển vào **Standard options chung Decimals 2**, cấu hình rõ ràng hơn: override riêng cho requests_total là một ngoại lệ duy nhất, không cần hai override cạnh tranh.

### 4.4. Về thứ tự áp dụng

Trong các phiên bản Grafana, việc nhiều rules cùng khớp và cùng đặt property có thể dẫn tới hiệu lực phụ thuộc **thứ tự cấu hình/ghép override**. Tuy nhiên, không nên thiết kế dựa trên giả định rằng “rule có tên cụ thể luôn tự thắng regex” hoặc “rule phía trên luôn thắng” mà chưa kiểm tra UI và JSON thực tế.

**Quy trình an toàn:**

1. Liệt kê tất cả matchers cùng khớp field cần kiểm tra.
2. Liệt kê property trùng nhau.
3. Nếu property có hai giá trị khác nhau, ưu tiên **loại bỏ chồng lấn** hoặc chỉnh phạm vi matcher.
4. Nếu phải dùng ngoại lệ, ghi rõ thứ tự áp dụng đang được kiểm thử và kiểm tra trực tiếp panel ở phiên bản được triển khai.
5. Khi nâng cấp Grafana hoặc nhập dashboard JSON, chạy lại ma trận kiểm thử thay vì tin vào một thứ tự ghi nhớ.

---

## 5. Mẫu cấu hình có ít xung đột nhất

Một phương pháp thực dụng là chia thành **ba tầng**:

```mermaid
flowchart TB
  A["Tầng 1: Standard options<br/>mặc định an toàn, áp chung"]
  A --> B["Tầng 2: Override theo nhóm fields<br/>cùng định nghĩa/đơn vị"]
  B --> C["Tầng 3: Override theo field cụ thể<br/>tên/decimal/threshold riêng"]
  C --> D["Kiểm tra cấu hình cuối<br/>đúng field, đúng nghĩa, không tranh chấp"]
```

### Tầng 1 — Mặc định an toàn

Ví dụ panel nhiều đơn vị:

- **No value:** “—”, nếu phù hợp với thông điệp thiếu giá trị.
- **Decimals:** 2 cho numeric fields nếu đây là mức hiển thị phổ biến.
- **Display name:** Để theo field/labels, không đặt tên hằng số cho toàn panel.
- **Unit:** Không đặt một đơn vị chung trừ khi tất cả fields thật sự cùng đơn vị.
- **Thresholds:** Không dùng ngưỡng chung cho metrics khác nhau.

### Tầng 2 — Nhóm cùng đơn vị

Các fields có suffix `_seconds` và cùng là duration:

- Unit = seconds.
- Có thể đặt Decimals chung nếu độ chính xác như nhau.
- Matcher dựa vào regex **đủ hẹp** hoặc query refId khi ngữ nghĩa query rõ.

Một nhóm ratio fields có thể dùng Percent (0.0–1.0), nhưng chỉ khi schema xác nhận **mọi field trong nhóm đều là fraction**.

### Tầng 3 — Ngoại lệ

Ví dụ p99 cần Decimals = 3 và Display name riêng:

- Matcher theo tên chính xác.
- Chỉ thêm **Decimals = 3** và **Display name = HTTP p99 latency**.
- Không lặp lại Unit nếu đã được nhóm ở tầng 2 và không có xung đột.

Phương pháp này giúp người đọc hiểu “quy tắc chung → nhóm → ngoại lệ” mà không có một danh sách nhiều rule lặp đi lặp lại.

### Một trường hợp cần tách panel

Nếu hai fields có **đơn vị và câu hỏi hoàn toàn khác**, ví dụ p95 latency (ms) và error ratio (%), cho cả hai cùng trục Y trong Time series là khó diễn giải. Dù có overrides đúng Unit, biểu đồ vẫn có thể gây nhầm lẫn về thang đo.

Khi đó nên:

- **Tách thành hai panels** (dễ hiểu nhất).
- Hoặc dùng **trục trái/phải có nhãn rõ** nếu visualization hỗ trợ và thật sự cần xem tương quan.
- Kiểm tra axis placement, legend, thresholds và tooltip tương ứng.

**Overrides là công cụ định dạng, không thay thế lựa chọn visualization hợp lý.**

---

## 6. Thực hành với Time series có nhiều queries A/B/C

### 6.1. Bối cảnh

Đội on-call theo dõi `checkout-api` qua ba chỉ số:

- **Query A — HTTP 5xx ratio:** phần request lỗi trong tổng request.
- **Query B — Request throughput:** số requests mỗi giây.
- **Query C — p95 latency:** thời lượng requests theo giây.

Các truy vấn giả định instrumentation có labels `service`, `status` và histogram classic.

**A — Error ratio (fraction):**

```promql
sum(
  rate(http_requests_total{
    service="checkout-api", status=~"5.."
  }[$__rate_interval])
)
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout-api"
  }[$__rate_interval])),
  1e-9
)
```

**B — Requests/second:**

```promql
sum(
  rate(http_requests_total{
    service="checkout-api"
  }[$__rate_interval])
)
```

**C — p95 latency (seconds):**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout-api"
      }[$__rate_interval]
    )
  )
)
```

### 6.2. Cấu hình mong muốn

| Query | Raw value ví dụ | Unit | Decimals | Display name |
| --- | ---: | --- | ---: | --- |
| A | 0.038 | Percent (0.0–1.0) | 1 | HTTP 5xx ratio |
| B | 84.7 | requests/s | 1 | HTTP requests/s |
| C | 0.42 | seconds | 2 | HTTP p95 latency |

Không thể đặt Unit chung đúng cho cả ba. Vì vậy:

1. Standard options chung: không đặt Unit, không đặt Display name cố định.
2. Override cho fields của Query A: Percent (0.0–1.0).
3. Override cho Query B: requests/s.
4. Override cho Query C: seconds.
5. Display name có thể đặt qua query legend/alias hoặc matcher cụ thể, tránh mọi series trùng tên.
6. Nếu các queries trả nhiều series theo region, phải giữ **identity của region** trong Display name, không chỉ dùng ba tên hằng.

### 6.3. Đặt ngưỡng độc lập

Ví dụ chính sách minh họa:

- Error ratio **cảnh báo ≥2%**, **nghiêm trọng ≥5%**. Raw thresholds là `0.02` và `0.05` nếu query giữ fraction 0–1.
- Latency p95 **cảnh báo ≥0.5 s**, **nghiêm trọng ≥1 s**.
- Throughput không có một ngưỡng đỏ cố định nếu capacity khác nhau theo region.

Không tạo một override **Type Number → thresholds 0.05** cho cả A/B/C. Ngưỡng 0.05 có ý nghĩa với ratio nhưng vô nghĩa với 84.7 req/s hoặc latency 0.42 s.

### 6.4. Lưu ý về nhiều trục

Nếu vẫn chọn một Time series panel:

- Query A: tỷ lệ 0–1, có thể gán một trục riêng.
- Query B: req/s, nên tách panel hoặc cân nhắc một trục khác.
- Query C: seconds, thường nên tách riêng.

Một panel có **ba đơn vị** khó đọc ngay cả khi formatter đúng. Các overrides không bảo đảm người xem hiểu rõ ba thang. Chọn hình thức ưu tiên **tách panels** cho dashboard trực ca.

### 6.5. Kiểm chứng

1. Mở Query inspector, xác nhận A/B/C đã nội suy đúng variables và time range.
2. Kiểm tra mỗi query trả data frames/series với giá trị và labels phù hợp.
3. Xem overrides áp lên fields nào trong preview.
4. Đối chiếu giá trị raw với chữ/đơn vị hiển thị.
5. Đổi khoảng thời gian từ 30 phút sang 6 giờ; kiểm tra `$__rate_interval` và dữ liệu.
6. Thử biến region = All, không để legend mất định danh.

---

## 7. Thực hành với Table: nhiều numeric fields và một trường enum

### 7.1. Dữ liệu SQL

Giả sử PostgreSQL báo cáo có bảng `service_status_snapshot`. Mỗi hàng gồm:

- `service_name`.
- `error_ratio`: fraction từ 0–1.
- `p95_latency_ms`: milliseconds.
- `resident_memory_bytes`: bytes.
- `state_code`: enum 0/1/2 theo contract.

Query minh họa:

```sql
SELECT
  service_name,
  error_ratio,
  p95_latency_ms,
  resident_memory_bytes,
  state_code
FROM service_status_snapshot
WHERE environment = 'prod'
ORDER BY service_name;
```

Contract enum **giả định chỉ cho bài học**:

| Code | Nghĩa | Màu |
| --- | --- | --- |
| 0 | Bình thường | Xanh lá |
| 1 | Suy giảm | Vàng/cam |
| 2 | Có sự cố | Đỏ |

### 7.2. Cấu hình từng cột

| Field | Override | Giá trị ví dụ sau định dạng |
| --- | --- | --- |
| `service_name` | Display name = Service | checkout-api |
| `error_ratio` | Unit percent 0–1; Decimals 1; Display name 5xx ratio | 3.8% |
| `p95_latency_ms` | Unit milliseconds; Decimals 0; Display name p95 latency | 420 ms |
| `resident_memory_bytes` | Unit bytes (IEC); Decimals 1; Display name Memory | 1.0 GiB |
| `state_code` | Value mappings 0/1/2; Display name State | Suy giảm |

### 7.3. Nguy cơ khi đặt Value mappings quá rộng

Nếu override `Fields with type Number` chứa Value mapping:

```text
0 → Bình thường
1 → Suy giảm
2 → Có sự cố
```

thì một field khác, như `resident_memory_bytes` hoặc `p95_latency_ms`, khi có giá trị 0, 1 hoặc 2 có thể bị hiển thị thành nhãn trạng thái thay vì số. **Mapping phải chỉ áp cho `state_code`**.

### 7.4. Nguy cơ khi field bị đổi tên

Nếu một transformation **Organize fields** đổi tên `p95_latency_ms` thành `Latency` hoặc pivot biến nhiều cột thành fields mới, matcher theo tên ban đầu có thể không còn khớp. Vì vậy:

1. Đọc kết quả query.
2. Đọc **data frames sau transformations** trong Inspect → Data.
3. Xem tên field cuối mà panel cấu hình.
4. Chỉ sau đó thiết kế matcher.
5. Kiểm thử với tên mới trước khi lưu.

### 7.5. Null và No data

Nếu `error_ratio` là null vì tổng request bằng 0, không nên dùng No value = “0%”: null là **không tính được**, còn 0% nghĩa là có đủ mẫu và không có lỗi. Có thể hiển thị “Chưa đủ mẫu” hoặc “—” theo contract.

Nếu query không trả bất kỳ rows nào, đó là trường hợp **No data** riêng; Field override không tự tạo ra hàng cho service bị thiếu.

---

## 8. Transformations có thể làm “vỡ” matcher

Transformations được áp dụng để đổi hình dạng data frames trước khi visualization dựng kết quả. Những thao tác như **Join by field**, **Merge**, **Labels to fields**, **Rename by regex**, **Organize fields**, **Reduce** hoặc **Convert field type** có thể làm tên, số field, type hay labels khác so với query gốc.

### 8.1. Ví dụ rename làm override không khớp

Trước transformation:

```text
Fields:
  Time
  p95_latency_seconds
```

Override:

```text
Fields with name = p95_latency_seconds
Unit = seconds
```

Sau khi người khác đổi tên field thành `HTTP p95`, matcher có thể không còn nhắm đúng field cuối. Kết quả panel dùng default, dễ thiếu Unit.

**Cách phòng tránh:**

- Giữ tên kỹ thuật ổn định, đặt **Display name** riêng cho cách đọc của người dùng.
- Hoặc nếu cần rename thực, cập nhật matcher và kiểm thử trong cùng thay đổi.
- Đừng dựa vào một alias ngẫu nhiên do plugin sinh ra nếu có thể đặt alias chủ động.
- Với regex, dựa trên **quy ước đặt tên thực sự được duy trì**, không dựa trên tiền tố tình cờ.

### 8.2. Join có thể đổi cardinality và phân biệt fields

Giả sử query A có `region` và `error_ratio`, query B có `region` và `requests_per_sec`. Dùng **Join by field** theo region để tạo Table.

Nếu hai queries cùng có field tên `Value`, một join có thể tạo các fields có tên tương tự hoặc tự bổ sung hậu tố. Override `Fields with name = Value` có thể:

- Chỉ trúng một field.
- Trúng nhiều fields không mong muốn.
- Không còn trúng field nào sau khi plugin/transform đổi tên.

Giải pháp là dùng **alias rõ từ query** và kiểm tra schema sau join. Nếu có thể, đặt các fields `error_ratio` và `request_rate` trước khi ghép để mỗi field giữ một tên ngữ nghĩa ổn định.

### 8.3. Reduce làm mất chiều thời gian

Nếu một Time series được Reduce thành một giá trị per series, các properties như **Display name, Unit, Decimals** vẫn hữu ích, nhưng các cấu hình trục/time series hoặc field matchers phụ thuộc time fields có thể không còn ý nghĩa. Đừng chỉ copy overrides từ một Time series sang Stat/Table mà không kiểm thử output data frame mới.

### 8.4. Convert field type làm thay đổi logic

Một field `status_code` có thể là string `"503"` hoặc number `503`. Sau Convert field type:

- Matcher **Fields with type Number** có thể bắt đầu chọn field.
- Value mappings kiểu number/range có thể hoạt động khác.
- Một regex cho numeric values không còn tương đương regex cho string gốc.

Cần giữ sự phân biệt giữa **đổi kiểu ở data layer** và **đổi text hiển thị bằng Value mapping**.

---

## 9. Những lớp dễ bị nhầm là override

### 9.1. Unit vs chuyển đổi toán học

Ví dụ query Prometheus:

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

Output là **seconds** nếu bucket được định nghĩa theo giây. Đặt override Unit = milliseconds trên raw `0.42` sẽ khiến người xem hiểu `0.42 ms`, **sai 1.000 lần**.

Hai cách đúng:

- Giữ `0.42`, Unit = seconds (Grafana có thể format thành 420 ms khi phù hợp).
- Nhân `1000` trong query/transformation để thành `420`, Unit = milliseconds.

**Overrides không tự chữa được lỗi đơn vị upstream.**

### 9.2. Display name vs sửa tên field

Display name là tên **để trình bày**, không phải luôn là alias thay đổi tên raw field trong query hoặc data frame. Nếu một override mới dựa vào text đã hiển thị để match tiếp, có thể dẫn tới nhầm lẫn vì các lớp tên không nhất thiết trùng nhau.

Ưu tiên:

- Alias kỹ thuật ổn định để dùng trong schema và matcher.
- Display name rõ nghĩa, đọc được cho người vận hành.
- Data links và variables dùng đúng labels/field context, không chỉ dựa trên chữ đã format.

### 9.3. Thresholds vs alerting

Thresholds là cấu hình **trực quan hóa**; alert rule có query, evaluation interval, condition, pending period và No Data handling riêng.

Ví dụ panel có overrides:

- `error_ratio` màu đỏ từ `0.05`.
- `p95_latency_seconds` màu đỏ từ `1`.

Không vì cùng màu đỏ mà suy ra hai alerts giống nhau. Muốn cảnh báo tự động, phải kiểm tra **rule thực tế**, đơn vị và cửa sổ đánh giá.

### 9.4. Value mappings vs dữ liệu gốc

Override riêng `state_code` có thể map 0/1/2 thành “OK / DEGRADED / FAILED”. Nếu một field `requests_per_sec` cũng có giá trị 1, không được vô tình áp mapping làm chữ “DEGRADED”.

Value mappings thay cách hiển thị trong panel, **không biến tất cả mẫu 2 thành một lỗi** ở data source và không thay được phép group/count theo state.

### 9.5. Ẩn field không thay phân quyền

Ẩn field trong panel hoặc đổi Display name không bảo vệ dữ liệu nhạy cảm nếu người dùng vẫn có quyền truy vấn backend hoặc mở Inspect. Phân quyền phải được thực hiện ở **nguồn, data source, folder/dashboard và chính sách tổ chức**, không chỉ ở lựa chọn trình bày.

---

## 10. Mô hình chống xung đột khi có nhiều overrides

Có thể dùng một bảng kiểm kê quy tắc:

| Mã | Matcher | Properties | Mục đích | Dự kiến chọn |
| --- | --- | --- | --- | --- |
| R1 | Regex `^http_latency_p(50|95|99)_seconds$` | Unit seconds, Decimals 2 | Thời lượng HTTP | p50, p95, p99 |
| R2 | Name `http_latency_p99_seconds` | Decimals 3, Display name p99 | Đọc p99 chính xác hơn | p99 |
| R3 | Name `http_error_ratio` | Unit Percent (0–1), Decimals 2 | SLI lỗi | error ratio |
| R4 | Name `http_requests_per_second` | Unit req/s, Decimals 1 | Throughput | request rate |
| R5 | Name `worker_state_code` | Value mappings | Trạng thái worker | state code |

Ở bảng này, R1 và R2 **đều đặt Decimals** cho p99: đó là một **ngoại lệ có chủ đích nhưng vẫn có tranh chấp cùng property**. Hai cách làm rõ hơn:

**Cách A — chấp nhận ngoại lệ có kiểm thử:** R1 đặt Decimals 2 chung cho p50/p95/p99, R2 đặt 3 cho p99; kiểm tra Grafana áp dụng đúng kết quả ở phiên bản dùng và ghi rõ thứ tự.

**Cách B — tránh chồng thuộc tính:** Để Decimals 2 tại Standard options mặc định; R1 chỉ đặt Unit seconds; R2 chỉ đặt Decimals 3 và Display name p99. Cách B thường dễ bảo trì hơn nếu mọi fields khác cũng chấp nhận 2 decimals.

### Bảng kiểm “property collision”

Với mỗi field, xem xét:

| Field | Unit | Decimals | Display name | Thresholds | Mapping |
| --- | --- | --- | --- | --- | --- |
| `http_latency_p95_seconds` | R1 | Default | Query alias | Riêng nếu cần | Không |
| `http_latency_p99_seconds` | R1 | R2 | R2 | Riêng nếu cần | Không |
| `http_error_ratio` | R3 | R3 | Query alias | R3 hoặc rule riêng | Không |
| `http_requests_per_second` | R4 | R4 | Query alias | Nếu có định nghĩa | Không |
| `worker_state_code` | Default / None | Default | Query alias | Không bắt buộc | R5 |

**Cột nào có hai nguồn ghi khác nhau, phải giải thích hoặc thu hẹp rule.** Mục tiêu là mọi field đều có một cấu hình cuối có thể dự đoán được.

---

## 11. Thiết lập trong UI theo trình tự có thể tái sử dụng

1. **Chọn visualization đúng.** Time series để xem diễn biến, Table để xem fields khác đơn vị, Stat để xem một KPI.
2. **Xác minh query output.** Mở Query inspector/Inspect → Data, ghi field names, types, labels, refIds và values.
3. **Ghi hợp đồng hiển thị.** Tạo bảng field → unit → decimals → display name → thresholds/mapping.
4. **Đặt Standard options tối thiểu.** Chỉ áp các thuộc tính thật sự chung.
5. **Thêm một override theo nhóm.** Dùng matcher hẹp và đặt properties đồng nhất cho nhóm.
6. **Thêm overrides cụ thể.** Chỉ cho ngoại lệ thực sự cần, tránh lặp properties đã được đặt đúng.
7. **Kiểm tra từng field bằng preview.** Đừng chỉ nhìn một số đẹp; thử nhiều field cùng xuất hiện.
8. **Tạo ma trận xung đột.** Liệt kê fields có thể match nhiều overrides và các properties trùng.
9. **Thử biến đổi đầu vào.** Đổi service, region, time range, thêm/bớt series; xác minh matcher không vỡ.
10. **Xem log/trace liên quan nếu KPI nghi ngờ sai nghĩa.** Phân biệt lỗi trình bày với lỗi nguồn.
11. **Lưu panel/dashboard và export cấu hình** khi cần provisioning.
12. **Kiểm tra lại sau import hoặc nâng cấp** vì field schema, plugin và UI có thể thay đổi.

### Một quy ước đặt tên đề xuất

| Thành phần | Quy ước hữu ích |
| --- | --- |
| Query aliases | `error_ratio`, `request_rate`, `p95_latency_seconds` |
| Suffix đơn vị | `_seconds`, `_bytes`, `_ratio`, `_count` khi team thống nhất |
| Display name | `HTTP 5xx ratio`, `Requests/s`, `p95 latency` |
| Override matcher regex | Có neo `^...$`, theo ngữ nghĩa và suffix |
| Override comment/tài liệu | Ghi rõ tại description/provisioning review vì sao rule cần tồn tại |
| Thay đổi query/schema | Đi kèm cập nhật override và test matrix |

Không coi suffix theo tên metric là bằng chứng tuyệt đối. Một exporter cũ có thể đặt tên không đúng convention; nếu phát hiện, nên sửa instrumentation/query và ghi rõ đơn vị trong lúc chuyển đổi.

---

## 12. Cấu hình dashboard qua provisioning và kiểm tra JSON

Trong môi trường dùng Git/IaC, overrides là một phần của cấu hình panel. Đừng chỉ nhìn screenshot sau khi chỉnh UI; cần ghi nhận **matcher + properties** theo phiên bản Grafana đang chạy.

### 12.1. Mẫu cấu trúc minh họa

Một panel có thể chứa cấu trúc `fieldConfig` tương tự ví dụ sau. Đây là **đoạn JSON minh họa**; không phải dashboard hoàn chỉnh sẵn import. Tên ID/unit và schema có thể khác theo phiên bản.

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
          { "id": "displayName", "value": "HTTP p95 latency" }
        ]
      }
    ]
  }
}
```

Không nên copy nguyên ví dụ mà không kiểm chứng với schema/formatter của bản Grafana triển khai. Quy trình bền vững:

1. Tạo cấu hình **đúng trên UI** của phiên bản đang chạy.
2. Export dashboard JSON hoặc sử dụng API/provisioning format được hỗ trợ.
3. Xem diff: chỉ những matcher/properties mong muốn được thay.
4. Kiểm tra JSON không vô tình thêm override rộng như matcher cho mọi fields.
5. Đưa thay đổi vào version control và review bởi người hiểu metric semantics.
6. Deploy vào staging, kiểm tra data frame và value hiển thị.
7. Với production, thực hiện rollout/rollback theo quy trình nhóm.

### 12.2. Cảnh báo về đổi schema

Nếu một query SQL đổi cột `p95_latency_seconds` thành `p95_latency_ms`, nhưng JSON vẫn giữ Unit seconds ở override theo tên cũ:

- Override không còn match.
- Field mới có thể dùng default không có đơn vị.
- Người vận hành có thể đọc `420` mà không biết là 420 ms hay 420 s.

Vì vậy thay đổi schema phải có **kiểm thử tương thích với dashboard**, không chỉ kiểm tra query có trả row.

### 12.3. Không đặt secrets trong cấu hình ví dụ

Dashboard JSON, Query inspector và data links có thể chứa URIs, labels nội bộ, dữ liệu khách hàng, trace IDs hoặc các thông số khác. Không chia sẻ nguyên bản dữ liệu production ra nơi công khai nếu chưa làm sạch. Field overrides chỉ là cơ chế trình bày, không bảo vệ thông tin trong raw response.

---

## 13. Kiểm thử với các trường hợp biên

Một override “đúng trên một ảnh chụp” chưa đủ. Hãy kiểm thử trên các trạng thái khác nhau.

| Trường hợp | Điều kiểm tra | Kỳ vọng |
| --- | --- | --- |
| Healthy | Values và units bình thường | Mọi field được format đúng |
| Spike latency | p95 tăng từ 0.4 s lên 2 s | Không bị nhầm thành milliseconds hoặc bị clip vô ý |
| Error ratio nhỏ | 0.0004 fraction | Decimals không biến thành “0%” sai nghĩa |
| Zero | Queue depth = 0 | Vẫn hiện **0**, không bị mapping thành “OK” sai field |
| Null | Error ratio không tính được | Hiện “—” hoặc thông điệp có nghĩa, không giả 0% |
| No data | Query không trả series | Phân biệt mất dữ liệu với field null |
| Field mới | SQL thêm `error_budget_remaining` | Không bị áp nhầm Unit của field khác |
| Rename | `p95_latency_seconds` đổi alias | Phát hiện override mất hiệu lực |
| New region | `region=ap-southeast-2` | Tên legend vẫn đủ phân biệt |
| All regions | Nhiều series trong Query A | Override cùng đơn vị vẫn đúng; Display name không trùng |
| Transform join | Merge hai query thành Table | Matchers theo name/refId còn đúng không |
| Upgrade/import | Grafana/plugin phiên bản mới | Display values khớp contract, không đổi hành vi ngoài ý muốn |

### 13.1. Chênh lệch do Unit và Decimals

Raw ratio `0.0004` = **0.04%**.

- Unit Percent (0.0–1.0), Decimals = 2 → biểu diễn gần **0.04%**.
- Unit Percent (0.0–1.0), Decimals = 0 → biểu diễn gần **0%**.

Cả hai đều bắt nguồn từ một raw value, nhưng trường hợp thứ hai có thể che tín hiệu lỗi. Để đánh giá SLO, hãy chọn độ chính xác theo ngưỡng vận hành và kiểm tra raw khi gần biên.

### 13.2. Series không có label

Một Display name động dùng label region, ví dụ:

```text
${__field.labels.region} · HTTP 5xx ratio
```

Cần xác nhận field **có label region** sau query. Một query `sum(rate(...))` không có `by(region)` có thể làm label region mất, khiến tên rỗng hoặc giống nhau. Tránh dùng template thiếu fallback mà không thử với dữ liệu thực.

### 13.3. Multiple matching overrides

Giả sử có:

```text
R1: regex "^.*_seconds$" → Unit = seconds
R2: name "p95_latency_seconds" → Unit = milliseconds
```

Đây là **một test phải thất bại trong quá trình review** vì cùng field có hai Unit đối lập. Kết quả có hiện “đúng” hôm nay cũng không làm cấu hình an toàn. Hãy sửa thành:

```text
R1: regex "^.*_seconds$" → Unit = seconds
R2: name "p95_latency_seconds" → Display name = p95 latency
```

hoặc cố ý đổi **raw query output sang milliseconds** và đổi tên field suffix `_ms` trước khi gán Unit milliseconds.

---

## 14. Quy trình debug khi các overrides “đánh nhau”

Đôi khi người vận hành nói: “Tôi sửa Decimals=2 nhưng mỗi lần lưu/đổi query lại thành 0” hoặc “Tại sao field latency hiện percent khi source trả seconds?”. Thay vì thử đổi UI nhiều lần, hãy debug có bằng chứng.

### Bước 1 — Đọc giá trị và schema thực

Trong **Inspect → Data**, kiểm tra:

- Numeric field đang được hiển thị có tên nào?
- Có labels/metadata nào đi kèm?
- Data frame đến từ query nào nếu Inspector thể hiện?
- Field type là number hay string?
- Raw value `0.42` đang mang đơn vị gì?

Nếu response đã là `420` milliseconds, việc đổi Unit seconds là lỗi hiển thị. Nếu response là `0.42` seconds, Unit seconds là đúng.

### Bước 2 — Kiểm tra transformations

Bật/tắt các bước Join, Rename, Organize fields, Convert field type hoặc Reduce từng bước để xác định khi nào field name/type thay đổi. Không chỉnh override theo một tên tạm thời trước khi biết schema cuối.

### Bước 3 — Liệt kê tất cả matchers chọn field

Tìm:

- Matcher theo tên chính xác.
- Regex có thể khớp.
- Matcher theo type Number.
- Matcher theo refId Query A/B.
- Các rule cũ từ panel clone.

Dùng một bảng nhỏ ghi **field → matched rules → property cuối kỳ vọng**. Tập trung vào Unit, Decimals, Display name, Thresholds và mappings.

### Bước 4 — Loại bỏ chồng lấn có hại

Nếu hai rule đặt Unit khác nhau cho cùng field:

- Thu hẹp regex.
- Chuyển thuộc tính thật sự chung sang Standard options.
- Hoặc bỏ một rule thừa.
- Không chỉ đổi vị trí các rules và coi đó là sửa gốc trừ khi thứ tự là yêu cầu có chủ đích, được ghi nhận và kiểm thử.

### Bước 5 — Xác nhận trong preview và Inspector

So giá trị raw và hiển thị cho ít nhất:

- Một giá trị nhỏ.
- Một giá trị lớn.
- Một trường hợp zero/null.
- Một field được thêm hoặc đổi alias.
- Một trường hợp chọn All của dashboard variable.

### Bước 6 — Kiểm thử dashboard thật

Panel editor có thể có kích thước/variables/time range khác dashboard. Sau lưu:

- Refresh dashboard thật.
- Kiểm tra legend/tooltip/table header ở width người dùng.
- Xác nhận links sang Explore, Loki logs và Tempo traces vẫn giữ đúng labels/time range.
- Ghi lại thay đổi trong version control nếu có provisioning.

---

## 15. Anti-patterns cần tránh

| Anti-pattern | Vì sao nguy hiểm | Thay thế |
| --- | --- | --- |
| Đặt Unit percent mặc định cho Table nhiều đơn vị | Field mới tự bị format sai | Default Unit none, override riêng theo field |
| Matcher regex `.*` áp thresholds | Mọi numeric fields dùng chung ngưỡng vô nghĩa | Threshold theo metric contract |
| Một field match hai rules có Unit trái nhau | Kết quả phụ thuộc precedence, khó bảo trì | Thu hẹp matcher, loại xung đột |
| Đổi alias liên tục nhưng override byName cố định | Matcher ngừng hoạt động | Tên schema ổn định + test khi rename |
| Gắn Value mappings enum lên toàn bộ Number fields | Số 0 của CPU/requests bị đổi thành trạng thái | Override chỉ field state code |
| Dùng Display name hằng số cho mọi series | Mất định danh service/region | Alias theo labels, tên duy nhất |
| Dùng RefId A nhưng A chứa nhiều đại lượng | Một Unit/threshold áp cả fields khác nghĩa | Tách queries/panels hoặc override theo field |
| Chỉ nhìn màu để xác nhận state | Có thể màu do thresholds/mapping khác | So raw values, labels và rule |
| Dùng decimals 0 cho mọi tỷ lệ | Lỗi nhỏ hiện 0% | Độ chính xác theo SLO |
| Khóa trục Max để che spike | Che dữ liệu quan trọng | Soft bounds/auto scale + panel chi tiết |
| Dùng overrides thay query conversion | Đọc sai seconds/ms hoặc bytes/bits | Sửa phép đổi dữ liệu trước khi format |
| Clone panel mà giữ overrides cũ | Query mới có field/units khác | Audit lại toàn bộ override matrix |
| Copy dashboard JSON giữa versions mà không test | Schema/formatting có thể khác | Export từ UI đúng version, test staging |
| Dùng No value “OK” khi thiếu series | Che mất telemetry | Xử lý No Data/freshness riêng |

---

## 16. Case study: dashboard production báo sai “tất cả KPI đều xanh”

### 16.1. Hiện tượng

Dashboard có ba Table fields:

| Field | Raw | Nghĩa thực |
| --- | ---: | --- |
| `error_ratio` | 0.061 | 6.1% lỗi |
| `p95_latency_seconds` | 1.2 | 1.2 s |
| `request_rate` | 97 | 97 requests/s |

Một người thiết kế clone panel từ dashboard chỉ có error ratio. Panel mới giữ:

- Standard Unit Percent (0.0–1.0).
- Standard thresholds normal <0.05, critical ≥0.05.
- Override regex `.*` với Color scheme kiểu xanh/đỏ.
- Override name `p95_latency_seconds` với Display name “Latency”.
- Override name `request_rate` với Decimals 0.

Kết quả: ba fields đều bị đánh giá bằng **ngưỡng của error ratio**, và Unit được trình bày sai cho latency/request rate. Người trực ca có thể thấy màu hoặc số không phù hợp, tạo cảm giác dashboard ổn định hoặc báo động sai.

### 16.2. Phân tích nguyên nhân

Lỗi không nằm ở query nếu raw values đúng. Nguyên nhân:

1. **Default Unit dùng sai phạm vi:** Percent chỉ đúng với error_ratio.
2. **Default Thresholds dùng sai phạm vi:** Ngưỡng 0.05 chỉ có nghĩa với ratio.
3. **Regex `.*` quá rộng:** Không có tiêu chí ngữ nghĩa, match mọi fields.
4. **Overrides quá ít property cần sửa:** Chỉ đổi Display name/Decimals không sửa ngưỡng/đơn vị sai.
5. **Thiếu test field mới:** Panel clone giữ thiết kế cũ.

### 16.3. Cách khắc phục

**Đầu tiên:** Đưa Standard options về mức an toàn:

```text
Unit = None
Decimals = 2
Display name = theo field
Thresholds = chỉ khi một chính sách chung có nghĩa
```

**Tiếp theo:** Tạo overrides theo field:

| Field | Unit | Decimals | Thresholds |
| --- | --- | ---: | --- |
| error_ratio | Percent (0–1) | 1 | 0.02 / 0.05 (minh họa) |
| p95_latency_seconds | seconds | 2 | 0.5 / 1.0 s (minh họa) |
| request_rate | requests/s | 0 hoặc 1 | Chỉ đặt khi có capacity policy |

**Sau cùng:** Xóa/thu hẹp regex `.*` vì không có lý do nghiệp vụ cho một color/threshold rule chung cho cả ba.

### 16.4. Xác minh kết quả

- Error ratio `0.061` → **6.1%**, ngưỡng critical ≥5%.
- p95 `1.2` → **1.2 s**, ngưỡng critical ≥1 s nếu chính sách đặt vậy.
- Throughput `97` → **97 req/s**, không tự thành critical chỉ vì lớn hơn 0.05.
- Tooltip/Table header có tên rõ ràng.
- Query inspector tiếp tục trả **giá trị raw như trước**.
- Alert rules độc lập vẫn phải được kiểm tra ở evaluator; sửa màu panel không có nghĩa rule đã sửa.

### 16.5. Bài học rút ra

**Clone panel không đồng nghĩa clone ngữ nghĩa.** Một cấu hình override được tạo cho `error_ratio` có thể sai hoàn toàn khi field được đổi thành `request_rate`. Nên review unit, threshold, matcher và display name cùng lúc với query mỗi khi tái sử dụng panel.

---

## 17. Bài tập tự kiểm tra

### Bài 1 — Default hay override?

Một Table có `service_name` (string), `memory_bytes` (number), `error_ratio` (number) và `latency_seconds` (number). Người thiết kế muốn tất cả numeric fields hiển thị 2 chữ số thập phân, nhưng mỗi field có Unit khác nhau.

**Câu hỏi:** Nên đặt gì trong Standard options chung và đặt gì trong overrides?

### Bài 2 — Regex quá rộng

Hai fields `request_latency_seconds` và `request_latency_ms` cùng match regex `.*latency.*`. Override này đặt Unit seconds.

**Câu hỏi:** Rủi ro gì xảy ra và cách sửa regex thế nào?

### Bài 3 — Hai overrides cùng khớp

Override A chọn `^http_latency_p(50|95|99)_seconds$` và đặt Unit seconds. Override B chọn riêng `http_latency_p99_seconds` và đặt Decimals 3.

**Câu hỏi:** Đây có phải xung đột thuộc tính không? Vì sao?

### Bài 4 — Tranh chấp Unit

Override A theo regex `.*_seconds$` đặt Unit seconds. Override B theo tên `p95_latency_seconds` đặt Unit milliseconds.

**Câu hỏi:** Nếu hôm nay panel trông đúng, có nên giữ hai rules không?

### Bài 5 — Query refId

Một panel có query A trả error ratio theo region, query B trả throughput theo region. Bạn muốn mọi series của A hiển thị percent và mọi series của B hiển thị requests/s.

**Câu hỏi:** Matcher nào có thể phù hợp? Cần kiểm tra gì nếu có Join transformation?

### Bài 6 — SQL rename

Một SQL query đổi alias từ `resident_memory_bytes` thành `memory_used_bytes`. Override theo byName tên cũ biến mất.

**Câu hỏi:** Làm sao phát hiện và giảm rủi ro khi đổi schema?

### Bài 7 — Mã trạng thái

Một Table có `worker_state_code = 0` và `cpu_cores = 0`. Override theo Fields with type Number map 0 → “Chờ”.

**Câu hỏi:** Vì sao `cpu_cores` bị lỗi và nên sửa thế nào?

### Bài 8 — Unit và phép tính

PromQL histogram trả p95 `0.75` seconds. Override của panel đặt Unit milliseconds và Display name “750 ms”.

**Câu hỏi:** Dữ liệu raw có thay đổi không? Cần sửa thế nào để giá trị/Unit trung thực?

### Bài 9 — Thresholds

Raw error ratio là `0.035`. Policy cảnh báo 2%, critical 5%. Một override đặt thresholds `2` và `5` vì tưởng Grafana luôn lưu percent 0–100.

**Câu hỏi:** Tại sao sai, nên đặt ngưỡng ở raw number nào?

### Bài 10 — Tên động

Một query `sum by (region)(rate(...))` trả ba regions, nhưng Display name chung là “Traffic”.

**Câu hỏi:** Làm sao sửa để legend không trùng tên? Điều gì cần kiểm tra sau khi dashboard variable chọn All?

### Bài 11 — No data

Panel vẫn hiện “Healthy” vì Last (not null) lấy giá trị cũ cách đây 20 phút. Người thiết kế thêm override No value = “OK”.

**Câu hỏi:** Giải pháp này có giải quyết mất dữ liệu không?

### Bài 12 — Provisioning

Nhóm deploy dashboard JSON lên môi trường mới và nhận thấy một số fields không còn nhận overrides do plugin query trả aliases khác.

**Câu hỏi:** Đề xuất quy trình kiểm thử trước khi công bố.

### Bài 13 — Chồng lấn có chủ đích

Standard Decimals = 2, override theo regex `^latency_.*_seconds$` chỉ đặt Unit seconds, override theo tên `latency_p99_seconds` đặt Decimals 3 và Display name p99.

**Câu hỏi:** Vì sao thiết kế này thường dễ bảo trì hơn việc đặt Decimals 2 trong override regex rồi lại ghi Decimals 3 trong override riêng?

### Bài 14 — Tách panel hay tiếp tục override?

Một Time series panel có 12 series: 4 series p95 latency (seconds), 4 series HTTP ratio (%), 4 series throughput (req/s). Người vận hành không đọc được trục dù mọi Unit overrides chính xác.

**Câu hỏi:** Có nên giải quyết chỉ bằng thêm overrides không? Lựa chọn thiết kế nào tốt hơn?

### Đáp án tham khảo

1. Đặt **Decimals = 2** ở Standard options nếu phù hợp, không đặt Unit chung. Dùng overrides riêng cho `memory_bytes` → bytes, `error_ratio` → Percent (0–1), `latency_seconds` → seconds; để `service_name` là text.
2. Regex rộng sẽ gán seconds cho field milliseconds. Dùng pattern chặt như `^request_latency_seconds$` hoặc `^.*_latency_seconds$` theo quy ước tên thực, và tạo rule riêng cho `_ms`.
3. **Không**, A đặt Unit còn B đặt Decimals; hai properties khác nhau. Vẫn kiểm tra matcher đúng fields và giao diện cuối.
4. **Không nên.** Hai rules cùng đặt Unit trái nhau; loại bỏ chồng lấn hoặc thay đổi ngữ nghĩa/query rõ ràng. Không dựa vào thứ tự ngầm để bảo đảm đúng.
5. **Fields returned by query A/B** có thể phù hợp nếu mọi series trong mỗi query đồng nhất. Sau Join/Transform, kiểm tra frame provenance, field names và các series thực sự được chọn.
6. Kiểm tra **Inspect → Data** sau đổi query, update matcher, duy trì alias contract ổn định và đưa test schema/override vào review.
7. Number type không thể phân biệt code enum với CPU cores; mapping áp sai. Dùng **Fields with name = worker_state_code** và giữ CPU numeric.
8. Raw vẫn là `0.75` seconds; gắn Unit milliseconds là sai. Giữ Unit seconds, hoặc nhân `1000` để raw thành `750` rồi dùng Unit milliseconds. Display name không thay raw value.
9. Nếu field giữ fraction 0–1, ngưỡng raw phải là **0.02** và **0.05**. `2` và `5` là sai thang.
10. Dùng Display name/alias có label region, ví dụ `checkout-api · eu-west-1`; bảo đảm query giữ region và tên không trùng khi All trả nhiều series.
11. **Không.** Last (not null) có thể giữ dữ liệu cũ; No value không đo freshness. Cần xem timestamp/age, scrape health, No Data và policy riêng.
12. Export từ Grafana version thật, diff cấu hình, kiểm tra matcher trên data frames thực của môi trường mới, thử null/zero/new fields/rename và xác nhận UI trước rollout.
13. Decimals 2 chỉ có **một nguồn mặc định**, p99 là ngoại lệ duy nhất. Không có hai overrides tranh chấp cùng Decimals.
14. Thường nên **tách thành ba panels** hoặc tổ chức trục/legend minh bạch. Overrides đúng đơn vị không tự khiến ba thang giá trị trên cùng chart trở nên dễ đọc.

---

## 18. Checklist trước khi lưu dashboard

- [ ] Đã xác định **field name, type, labels, refId và raw unit** của mọi field.
- [ ] Standard options chung **không gán Unit/Thresholds vô nghĩa** cho fields khác đơn vị.
- [ ] Mỗi override có **matcher và mục đích rõ**.
- [ ] Regex matcher đủ chặt, không bắt nhầm fields có suffix đơn vị khác.
- [ ] Matcher theo refId được dùng khi dữ liệu mỗi query đồng nhất; đã thử sau transformations.
- [ ] Không có hai overrides cùng đặt **Unit/Thresholds/Value mappings** đối lập lên một field.
- [ ] Nếu có ngoại lệ về Decimals/Display name, logic và thứ tự được kiểm tra.
- [ ] Display name giữ identity cho series/regions; không trùng tên khi dùng All variables.
- [ ] Overrides theo tên không bị phá bởi alias/rename/Organize fields.
- [ ] Value mappings chỉ áp lên fields có cùng state contract.
- [ ] Decimals không biến lỗi nhỏ thành “0%” mà không có chú giải.
- [ ] Null, No Data và stale values được xử lý riêng, không coi là giá trị 0.
- [ ] Màu thresholds không bị nhầm với điều kiện alerting.
- [ ] Nếu có nhiều thang đo, đã cân nhắc **tách panels** hoặc có axis labels phù hợp.
- [ ] Đã kiểm thử dữ liệu healthy, spike, zero, null, no data, field mới và query rename.
- [ ] Đã kiểm tra thực tế bằng Inspect → Data/Query inspector và Explore.
- [ ] Đã thử dashboard trong environment/tenant và time range cần dùng.
- [ ] Dashboard JSON/provisioning được review, version-control và thử sau upgrade.
- [ ] Không dùng display formatting hoặc hide fields thay thế quyền truy cập data source.

## 19. Ghi nhớ và tài liệu tham khảo

Để phối hợp **Standard options** với nhiều **Field overrides** mà không gây xung đột, hãy bắt đầu từ **schema dữ liệu và ngữ nghĩa của từng field**, rồi chọn mức cấu hình nhỏ nhất cần thiết:

1. Standard options cho **mặc định thật sự áp dụng được cho mọi field liên quan**.
2. Override theo nhóm khi fields có **cùng đơn vị/định nghĩa**.
3. Override theo tên cụ thể khi cần **ngoại lệ**.
4. Kiểm tra mọi field có thể **khớp nhiều matcher**, đặc biệt nếu cùng property bị đặt các giá trị trái nhau.
5. Kiểm chứng lại với raw response, transformations và dashboard thực tế trước khi lưu hoặc provision.

Một panel dễ bảo trì không phải panel có ít overrides nhất bằng mọi giá, mà là panel có **phạm vi quy tắc rõ, không mâu thuẫn, đúng đơn vị và dễ kiểm thử**. Khi sự cố xảy ra, người trực ca cần đọc được sự thật từ Prometheus, Loki, Tempo và các data sources liên quan — không phải đi giải mã một hệ định dạng tự mâu thuẫn.

Tài liệu chính thức để tra cứu theo phiên bản Grafana:

- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/)
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/)
- [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
