# Dùng Table khi cần so sánh nhiều thuộc tính cùng lúc

Một dashboard Grafana thường có nhiều Time series cho request rate, error rate, p95 latency và số request đang xử lý. Chúng giúp thấy **điều gì thay đổi theo thời gian**, nhưng khi cần trả lời “Trong 20 dịch vụ, dịch vụ nào đang có nhiều lỗi, latency cao và lưu lượng đáng kể?” thì việc lần lượt đọc 20 biểu đồ có thể chậm và khó đối chiếu. **Table** đưa nhiều thuộc tính của cùng một đối tượng vào **một hàng**, giúp sắp xếp, lọc, so sánh và chọn điểm cần điều tra tiếp.

Bài học thuộc chương **Bảng và danh mục** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn, trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Bài này tập trung vào việc **chọn đúng tình huống dùng Table, mô hình hóa hàng/cột và tránh bảng nhìn đẹp nhưng so sánh sai ngữ nghĩa**.

Sau bài học, bạn có thể:

- Nhận biết khi nào Table hiệu quả hơn Time series, Stat hoặc Logs visualization.
- Xác định **đơn vị của một hàng** (grain), khóa định danh và bộ thuộc tính cần đối chiếu.
- Tạo bảng so sánh dịch vụ từ Prometheus bằng các query trả giá trị theo cùng thời điểm, rồi dùng transformations khi cần.
- Phân biệt hàng thiếu, ô null, giá trị 0 và tỷ lệ không xác định khi ghép nhiều kết quả.
- Dùng định dạng số, thresholds, màu, sorting và data links để biến Table thành điểm xuất phát cho drilldown.
- Kiểm tra hiệu năng, độ đầy đủ dữ liệu, quyền truy cập và khả năng duy trì dashboard qua provisioning.

## 1. Table giải quyết câu hỏi nào?

Time series phù hợp để phát hiện *mốc bắt đầu và hình dạng* của biến động. Table phù hợp để trả lời *những đối tượng nào cần chú ý và chúng khác nhau ở những thuộc tính gì*. Hai kiểu hiển thị hỗ trợ lẫn nhau, không phải thay thế hoàn toàn.

| Câu hỏi vận hành | Cách xem nên ưu tiên | Vì sao |
| --- | --- | --- |
| Error rate bắt đầu tăng lúc nào? | **Time series** | Trục thời gian thể hiện diễn tiến, đỉnh và sự hồi phục |
| Dịch vụ nào có error rate, latency và traffic đáng chú ý nhất? | **Table** | Mỗi hàng là một dịch vụ, nhiều chỉ số đặt cạnh nhau |
| Tỷ lệ lỗi toàn cụm hiện tại là bao nhiêu? | **Stat** kèm bối cảnh | Một số nổi bật đủ để trả lời câu hỏi hẹp |
| Các log timeout cụ thể có nội dung gì? | **Logs/Explore**, có thể Table khi cần so sánh trường | Giữ timestamp, nội dung và thuộc tính bản ghi |
| Request nào có span chậm ở bước inventory? | **Trace view/Explore**, có thể danh sách truy vết | Cần đi từ danh sách kết quả vào waterfall của trace |
| Những pod nào có memory cao, restart nhiều và thuộc cùng namespace? | **Table** | So sánh đồng thời nhiều thuộc tính của từng pod |
| Hai khu vực có cùng lúc gặp sự cố không? | Time series kết hợp Table | Table khoanh vùng đối tượng, đường thời gian đối chiếu diễn biến |

**Dấu hiệu nên dùng Table:** phải đối chiếu **nhiều thuộc tính có ý nghĩa khác nhau trên cùng một tập đối tượng**. Nếu chỉ có một số cần nhấn mạnh, Stat có thể gọn hơn. Nếu mục tiêu chính là hiểu thay đổi từng giây, Table có thể làm mất diễn biến cần thiết.

### Một bảng tốt giúp người đọc đưa ra quyết định

Giả sử đây là dữ liệu minh họa từ môi trường lab, cùng một cửa sổ tính:

| Dịch vụ | Request/s | 5xx (%) | p95 (ms) | In-flight | Bước tiếp theo |
| --- | ---: | ---: | ---: | ---: | --- |
| checkout | 120 | 7,2% | 1.840 | 65 | Mở lỗi theo route và trace |
| inventory | 90 | 0,8% | 930 | 31 | Xem latency theo dependency |
| catalog | 310 | 0,1% | 180 | 20 | Tiếp tục theo dõi |
| payment | 15 | 5,0% | 420 | 4 | Kiểm tra số lỗi và lưu lượng thấp |

Đây là **bảng ví dụ**, không đại diện dữ liệu thật của một hệ thống. Người đọc có thể ưu tiên checkout, nhưng không nên kết luận nguyên nhân chỉ vì p95 và 5xx cùng cao. Với payment, 5% ở traffic thấp cần xem số request thực tế và cửa sổ thống kê để đánh giá mức độ tin cậy.

## 2. Thiết kế đúng “một hàng là gì” trước khi thiết kế cột

Trong mô hình dữ liệu, **grain** là mức chi tiết của mỗi hàng. Nếu chưa định nghĩa grain, Table dễ tạo hàng trùng, làm sai phép join hoặc khiến người đọc so sánh không cùng đối tượng.

Ví dụ ba thiết kế khác nhau:

| Grain | Khóa hàng | Thuộc tính hợp lý |
| --- | --- | --- |
| Mỗi **dịch vụ** trong môi trường lab | `environment + service` | Request/s, error rate, p95, số replica |
| Mỗi **dịch vụ tại một khu vực** | `environment + region + service` | RPS theo region, 5xx theo region, latency theo region |
| Mỗi **route của một dịch vụ** | `environment + service + route` | RPS, lỗi/s, error rate, p95 theo route |

Một hàng `service=checkout` không thể đồng thời chứa giá trị **request/s toàn cầu** và **latency chỉ của region A** mà không ghi rõ phạm vi. Hai giá trị có thể đúng riêng lẻ nhưng **không so sánh được như các thuộc tính của cùng một hàng**.

### Xác định khóa có ổn định không

Khóa nên đại diện chính xác cho đối tượng trong thời gian hiển thị:

- `service` riêng lẻ có thể đủ cho dashboard **chỉ xem một environment**; không đủ nếu nhiều environment dùng cùng tên dịch vụ.
- `pod` hoặc `instance` có thể đổi sau deploy; bảng theo pod phù hợp để quan sát runtime nhưng không nên xem một tên pod là định danh nghiệp vụ bất biến.
- `route` phải có quy ước chuẩn hóa. Giá trị đường dẫn thô chứa ID người dùng, như `/orders/123`, có thể tạo cardinality cao; nên instrument route template như `/orders/{id}` theo thiết kế hệ thống.
- Khi dữ liệu đến từ hai nguồn, `service` và `service_name` có thể biểu diễn cùng ý niệm nhưng **không tự trở thành cùng một khóa**. Phải ánh xạ rõ.

**Tránh một hàng cho mọi sample:** nếu bạn muốn bảng “tình trạng các dịch vụ hiện tại”, không cần một hàng cho mỗi timestamp của mọi service. Nên chọn **một giá trị phù hợp cho mỗi service tại cùng mốc/cửa sổ**, hoặc chuyển sang thiết kế lịch sử theo hàng thời gian có chủ đích.

## 3. Phân biệt nhóm thuộc tính trên một hàng

Đừng gom các con số vào một bảng mà bỏ qua kiểu metric và cửa sổ tính.

| Cột | Bản chất | Đơn vị | Cửa sổ/điều kiện cần ghi |
| --- | --- | --- | --- |
| `request_rate` | Tốc độ tăng counter | req/s | `rate(counter[5m])` hoặc cửa sổ có chủ đích |
| `errors_per_sec` | Tốc độ tăng error counter | errors/s | Cùng tập request và thời gian với request rate |
| `error_rate` | Tỷ lệ errors/requests | % | Mẫu số dương, điều kiện lọc thống nhất |
| `p95_latency` | Phân vị độ trễ | s hoặc ms | Đúng loại histogram, tập buckets và cửa sổ |
| `inflight` | Gauge | concurrent requests | Đánh giá tại thời điểm và phạm vi pod phù hợp |
| `last_seen` | Độ mới của mẫu | giây hoặc timestamp | Loại sample, thời điểm đánh giá |
| `owner`, `runbook` | Metadata | văn bản/link | Nguồn quản trị metadata rõ ràng |

Một bảng mạnh thường có các nhóm cột **định danh → sức khỏe → khả năng chịu tải → dữ liệu vận hành → hành động**. Ví dụ:

1. **Nhận diện:** service, environment hoặc region.
2. **Sức khỏe:** error rate, latency p95/p99, độ sẵn sàng theo chỉ báo đã định nghĩa.
3. **Quy mô/tải:** requests/s, concurrent requests hoặc queue depth.
4. **Độ tin cậy của phép đo:** freshness, sample count, target scrape; thiếu dữ liệu phải hiển thị rõ.
5. **Hành động:** data link mở dashboard chi tiết, Explore logs hoặc runbook được cấp phép.

Không bắt buộc nhồi mọi cột vào một Table. Nếu bảng rộng đến mức người đọc phải cuộn ngang liên tục, nên tách thành bảng theo mục tiêu hoặc dùng drilldown thay vì cố hiển thị mọi thuộc tính.

## 4. Chuẩn bị dữ liệu từ Prometheus: một giá trị theo mỗi dịch vụ

Giả sử Prometheus có các metric minh họa:

- `http_requests_total{service,environment,status}`: counter số request đã ghi nhận.
- `http_request_duration_seconds_bucket{service,environment,le}`: bucket của **classic histogram** độ trễ HTTP theo giây.
- `http_inflight_requests{service,environment,instance}`: gauge số request đang xử lý trên mỗi instance, nếu hệ thống thực sự instrument chỉ số này.

Tên metric/labels có thể khác trong hệ thống của bạn. Các câu PromQL sau mô tả phương pháp, **không phải** dữ liệu mặc định của Grafana.

### 4.1. Query A: tốc độ request theo service

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

Kết quả là mỗi service một giá trị **requests/giây** tại thời điểm query được đánh giá. `rate` tính trên từng series counter trước, sau đó `sum` gộp instance và các labels không giữ lại. Cách này xử lý reset của từng counter hợp lý hơn việc cộng counter thô trước khi tính rate.

### 4.2. Query B: tỷ lệ HTTP 5xx theo service

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

Tỷ lệ trả về có dạng `0.072` tương ứng 7,2%, nếu có dữ liệu và mẫu số hợp lệ. Dùng unit Grafana **Percent (0.0–1.0)** để hiển thị đúng. Tử và mẫu đang cùng lọc environment, cùng cửa sổ rate và cùng nhóm nhãn `service`.

Nếu denominator bằng 0, không đủ sample hoặc không có metric, tỷ lệ có thể trống, không hữu hạn hay không xác định. **Không tự biến ô trống thành 0%**: mất telemetry khác với thực sự có 0 request lỗi.

### 4.3. Query C: p95 từ classic histogram

Với metric classic histogram `http_request_duration_seconds_bucket` có label `le`:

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

Kết quả là **p95 theo service**, với đơn vị **giây**. Đây là phân vị ước lượng từ histogram buckets, không phải giá trị chính xác của từng request. Nếu muốn hiển thị mili giây, chọn đơn vị thích hợp trong Grafana để đổi cách hiển thị, hoặc nhân `1000` trong query **và** ghi đơn vị ms cho nhất quán.

Lưu ý:

- Query này dành cho **classic histogram**. Native histogram có cú pháp và phép tổng hợp tương ứng khác; không sao chép công thức bucket nếu metric không có `_bucket` và `le`.
- Phải gom buckets có cùng ranh giới `le` của từng nhóm; không lấy **trung bình p95 của các pod** để tính p95 toàn dịch vụ.
- Một service không phát bucket, có ít mẫu hoặc không đủ dữ liệu có thể cho kết quả trống/khó diễn giải. Bảng cần thể hiện giới hạn thay vì tô xanh giá trị thiếu.

### 4.4. Query D: gauge in-flight theo service

```promql
sum by (service) (
  http_inflight_requests{
    environment="lab"
  }
)
```

Đây là phép cộng các số **đang xử lý tại thời điểm đánh giá**. Chỉ phù hợp nếu gauge mỗi instance đếm một tập request riêng, không phải các instance cùng xuất một giá trị toàn cục. Không dùng `rate()` một cách máy móc cho gauge.

### 4.5. Chọn Instant để làm bảng “hiện tại”

Để có bảng **mỗi service một hàng ở thời điểm quan sát**, thông thường dùng **Instant query** (trong query options của Prometheus data source, theo giao diện phiên bản). Như vậy A/B/C/D mỗi query đánh giá tại một mốc, còn `$__rate_interval` vẫn xác định cửa sổ nhìn lùi dùng cho rate.

Nếu chạy A/B/C ở chế độ **Range**, kết quả chứa nhiều điểm theo thời gian. Việc chuyển kết quả thành một bảng mỗi service đòi hỏi Reduce, chọn giá trị cuối hoặc một quy tắc khác; phương pháp này có thể tạo khác biệt so với Instant khi mốc cuối/step không giống nhau.

**Last not null** có thể trả một số đo cũ dù sample mới đã biến mất. Nếu bảng dùng để trực vận hành, cần kiểm tra thêm **độ mới** và trạng thái nguồn. Một giá trị cũ trông có vẻ hợp lệ vẫn có thể nguy hiểm hơn ô “No data” rõ ràng.

## 5. Tạo Table panel trong Grafana theo từng bước

Vị trí của các mục menu như **Edit panel**, **Queries**, **Transformations**, **Field options**, **Cell options** hoặc **Data links** có thể thay đổi theo phiên bản/edition; quy trình thao tác dưới đây dựa trên khái niệm chung.

### Bước 1 — Xác định quyết định mà bảng phục vụ

Viết tiêu đề nêu rõ đối tượng, phạm vi và thời gian, ví dụ: **Service health — lab, last 5m window** hoặc **Checkout routes — current rates**. Tránh tiêu đề chung `Metrics` vì người dùng sẽ không biết đang nhìn gauge, rate hay tổng tích lũy.

Chọn **grain = một service trong một environment**. Nếu dashboard cố định `environment=lab`, khóa cột `service` có thể đủ. Khi mở nhiều environments, phải giữ `environment` trong khóa và các queries.

### Bước 2 — Viết queries có cùng grain và thời gian

Thêm A/B/C/D tương ứng `request_rate`, `error_rate`, `p95_latency`, `inflight`. Dùng cùng Prometheus data source và điều kiện môi trường. Kiểm tra từng query trong Explore hoặc bảng data của panel để chắc chắn:

- A/B/C/D trả số liệu theo **cùng bộ service** hoặc biết rõ có trường hợp thiếu.
- Phép tính rate dùng cùng cửa sổ, sample đủ và timestamps phù hợp.
- A/B/C/D đều có label `service` với ý nghĩa tương đương.
- D có thật trong instrumentation hay không; nếu không có, bỏ cột thay vì tạo số giả.

### Bước 3 — Chọn visualization Table và xem data frames

Chọn **Table**. Trong **Inspect → Data** hoặc phần xem kết quả truy vấn (tùy phiên bản), xác nhận dữ liệu đầu vào có cột/thông tin `service` và trường số tương ứng.

Đừng bắt đầu bằng cách đổi màu và ẩn cột. Nếu dữ liệu đầu vào đã sai mức độ tổng hợp, mọi cài đặt hiển thị sau đó đều chỉ làm sai lệch trông dễ nhìn hơn.

### Bước 4 — Chuẩn hóa và ghép dữ liệu khi cần

Các kết quả Prometheus có thể được Grafana trình bày thành data frames dạng series hoặc bảng tùy **Format** và **Instant/Range**. Khi cần, sử dụng:

- **Labels to fields** để đưa `service` thành field/cột dễ ghép.
- **Join by field** theo `service` khi các frames có khóa chung và mỗi service chỉ có một giá trị ở thời điểm/cửa sổ đang so sánh.
- **Organize fields by name** để đổi tên, chọn và sắp xếp cột sau khi đã có cấu trúc mong muốn.
- **Filter fields by name** để bỏ những cột không cần người đọc nhìn.
- **Convert field type** nếu giá trị được trả về thành chuỗi nhưng cần so sánh dạng số.

Đối với nhiều query cùng có trường `Value`, cần **phân biệt rõ kết quả A/B/C/D** trước hoặc sau bước ghép, tùy phiên bản hỗ trợ alias/transform. Nếu sau join xuất hiện các cột trùng tên hoặc `Time` không tương thích, hãy quan sát frame trung gian và điều chỉnh, không giả định Table đã tự ghép chính xác.

**Chú ý về khóa ghép:** nếu dữ liệu có cả `environment` và `service`, chỉ ghép trên `service` có thể trộn lab với production. Phương án an toàn là giữ dashboard cố định một environment, tạo khóa ghép đã chuẩn hóa theo đúng grain ở nguồn, hoặc dùng cơ chế join có khả năng thể hiện đầy đủ khóa đã được kiểm chứng. Không tự cho rằng mọi biến thể **Join by field** đều hỗ trợ nhiều khóa phức hợp giống nhau.

### Bước 5 — Đặt tên và đơn vị rõ ràng

| Tên cột hiển thị | Nguồn | Unit gợi ý | Cần giải thích |
| --- | --- | --- | --- |
| Service | Label `service` | Text | Một hàng là một service |
| Requests/s | Query A | requests/sec | Tốc độ trung bình theo rate window |
| 5xx (%) | Query B | Percent (0.0–1.0) | Tỷ lệ lỗi, không phải lỗi/s |
| p95 latency | Query C | seconds hoặc ms | Phân vị từ histogram, cùng window |
| In-flight | Query D | Count | Gauge tại thời điểm đánh giá |

Grafana **field options** như Unit/Decimals/Display name giúp biểu diễn. Chúng không thay đổi công thức đo. Nếu query trả `0.072`, đặt unit % kiểu 0.0–1.0 để hiển thị `7.2%`; nếu dùng kiểu 0–100 sẽ làm kết quả sai cách đọc.

### Bước 6 — Tô màu có chủ đích và cho phép mở chi tiết

Với Table, những khả năng thường gặp là:

- **Thresholds và màu ô/chữ** để nhấn mạnh error rate hoặc latency vượt ngưỡng đã chọn; màu là chỉ dẫn trực quan, không tự tạo Grafana alert rule.
- **Cell display mode** như colored text/background, gauge hoặc sparkline (khả năng tùy phiên bản và dữ liệu) để làm nổi bật tín hiệu chính.
- **Sorting** theo 5xx, p95 hoặc traffic để ưu tiên dịch vụ cần xem trước.
- **Data links** tại trường Service hoặc cột số để mở dashboard chi tiết/Explore với service, environment và time range phù hợp.
- **Column width và cách hiển thị văn bản** để tránh cột tên dịch vụ quá dài che các cột KPI.

Khi tô màu error rate, dùng **ngưỡng theo mục tiêu SLO hoặc chính sách của hệ thống**, không tự tuyên bố “trên 5% luôn là đỏ” cho mọi dịch vụ. Với traffic thấp, tô đỏ một tỷ lệ 100% có thể hữu ích để phát hiện request lỗi, nhưng cần đặt số request cạnh đó để người xem thấy quy mô tác động.

## 6. Transformations: thứ tự thay đổi kết quả

Transformations là thao tác trên **data frames đã trả về**, không phải một ngôn ngữ truy vấn mới bên trong Prometheus. Chúng hữu ích để tổ chức Table, nhưng không tự sửa nhãn sai hay hoàn thành một phép đo đã thiếu.

```mermaid
flowchart TD
    A["A: request/s theo service"] --> L["Đưa labels thành fields nếu cần"]
    B["B: 5xx rate theo service"] --> L
    C["C: p95 latency theo service"] --> L
    D["D: in-flight theo service"] --> L
    L --> J["Join theo khóa service phù hợp grain"]
    J --> O["Organize fields / đổi tên / chọn cột"]
    O --> F["Units, thresholds, sorting, data links"]
    F --> T["Table: mỗi service một hàng"]
```

### Kết quả giả định trước và sau Join

Query A:

| service | requests_per_sec |
| --- | ---: |
| checkout | 120 |
| catalog | 310 |

Query B:

| service | error_rate |
| --- | ---: |
| checkout | 0.072 |
| catalog | 0.001 |

Sau khi ghép đúng khóa và định dạng:

| service | Requests/s | 5xx (%) |
| --- | ---: | ---: |
| checkout | 120 | 7,2% |
| catalog | 310 | 0,1% |

Nếu một query trả **nhiều hàng có cùng service**, join có thể nhân số hàng hoặc tạo kết quả không mong muốn tùy kiểu join. Ví dụ Query A vẫn có label `instance`, còn Query B đã tổng hợp theo `service`: A có thể có ba hàng checkout, B chỉ một. Trước khi join, **đưa cả hai về đúng grain** bằng PromQL `sum by (service)` hoặc phương pháp tương ứng tại nguồn.

### Join theo thời gian khác join theo dịch vụ

Join theo `Time` hợp lý khi muốn bảng mỗi hàng là **một timestamp** có nhiều trường số theo thời gian, ví dụ lưu lượng và CPU tại cùng điểm đánh giá. Join theo `service` hợp lý khi muốn bảng **mỗi dịch vụ một hàng**. Không chọn khóa chỉ vì đó là field đầu tiên hệ thống hiển thị.

Nếu một nguồn có các timestamp cách nhau 15 giây và nguồn còn lại cách 1 phút, exact join theo Time có thể làm mất nhiều hàng. Khi đó cần xác định một bước resampling/window phù hợp hoặc truy vấn Instant để so sánh tại thời điểm thống nhất, thay vì tự điền 0 cho những timestamp không khớp.

### Tính cột trong Table

Nếu A là số request/s và B là số request lỗi/s, một Table có thể tạo cột mới bằng **Add field from calculation** với phép `B / A` sau khi ghép. Nhưng muốn kết quả đúng cần:

- A và B dùng cùng định nghĩa request, service/environment/route và cửa sổ tính.
- Các cột là số, không phải chuỗi văn bản có dấu %.
- Mẫu số dương; trường hợp 0/0 phải được biểu diễn theo chính sách, không tự coi là 0%.
- Các hàng có khóa ổn định và không bị nhân do join.

Đối với **SLI quan trọng**, một query PromQL tính tỷ lệ tại nguồn thường dễ kiểm tra và tái dùng trong alerting hơn phép tính chỉ hiện diện trong panel transformation. **Panel transformations không tự tham gia đánh giá Grafana-managed alert rules**.

## 7. Dữ liệu thiếu và sai lệch khi ghép nhiều thuộc tính

Giả sử bảng chi tiết route của checkout:

| Route | Requests/s | Errors/s | 5xx (%) | Latency p95 |
| --- | ---: | ---: | ---: | --- |
| `GET /items` | 100 | 0 | 0% | 150 ms |
| `POST /orders` | 40 | 3 | 7,5% | 1.500 ms |
| `POST /refunds` | 0 | 0 | — | — |
| `GET /health` | — | — | — | — |

Hai dòng cuối **không giống nhau**:

- **POST /refunds:** giả sử đã có bằng chứng đếm request/lỗi được ghi nhận là 0 trong cửa sổ. Tỷ lệ `0/0` không xác định và p95 không có đủ request để tính; hiển thị “—” hoặc **No data** có chủ đích.
- **GET /health:** không có kết quả truy vấn phù hợp. Có thể metric không được instrument, nhãn sai, target thiếu hoặc truy vấn không gồm route này. Không được thay tất cả bằng 0.

### Các trường hợp Table cần thể hiện trung thực

| Trạng thái dữ liệu | Ví dụ | Cách ứng xử |
| --- | --- | --- |
| Số 0 hợp lệ | Errors/s = 0 trong khi traffic > 0 và dữ liệu đủ | Hiển thị 0; có thể coi là không ghi nhận lỗi theo phép đo |
| Giá trị null | Join có hàng service nhưng thiếu p95 | Hiển thị trống/No data, tìm nguồn thiếu |
| Thiếu cả hàng | Không có series của service được kỳ vọng | Xác minh danh sách dịch vụ/target, không tự loại mà không nêu |
| NaN hoặc vô cực | Chia cho 0, phép tính không xác định | Không ép thành giá trị KPI tốt |
| Giá trị cũ | Dùng Last not null trên time series đã ngừng cập nhật | Bổ sung freshness và trạng thái ingest |
| Dữ liệu có độ trễ | Logs/traces đến sau metrics | Ghi thời điểm cập nhật; không so tuyệt đối nếu chưa căn chỉnh |

**Inner join** có thể xóa hoàn toàn đối tượng thiếu một thuộc tính, tạo bảng trông đầy đủ nhưng mất đúng dịch vụ đang lỗi instrumentation. **Outer join** giữ hàng và cho thấy cột trống, nhưng cần một nguồn danh sách service kỳ vọng đáng tin cậy để biết còn đối tượng nào bị thiếu từ tất cả queries.

Với bảng trực vận hành, **thiếu dữ liệu cũng là một tín hiệu**. Khi có thể, thêm cột `data_freshness` hoặc `scrape_status` để người trực phân biệt dịch vụ khỏe với hệ thống giám sát mất khả năng quan sát.

## 8. Sắp xếp và màu: bảng ưu tiên phải có quy tắc rõ

Table thường được dùng làm **danh sách ưu tiên điều tra**. Tuy nhiên, một thứ tự sắp xếp chỉ có ý nghĩa nếu biết điều gì đang được tối ưu.

### Sorting theo lỗi, latency và lưu lượng

- **5xx (%) giảm dần:** phát hiện dịch vụ có tỷ lệ thất bại cao, nhưng dễ ưu tiên một service rất ít traffic nếu không có cột quy mô.
- **Errors/s giảm dần:** gần hơn với lưu lượng request lỗi đang phát sinh; vẫn cần biết mức độ nghiêm trọng theo nghiệp vụ.
- **p95 latency giảm dần:** khoanh vùng dịch vụ chậm; nên xem requests/s và số mẫu của histogram.
- **Requests/s giảm dần:** tìm dịch vụ tải cao; nhiều traffic không đồng nghĩa dịch vụ bất thường.

Có thể tạo cột xếp hạng rủi ro tổng hợp, nhưng công thức cần minh bạch và được kiểm chứng, không dùng phép cộng vô nghĩa giữa % lỗi và mili giây. Nếu hai nhóm chỉ số có ngưỡng và ưu tiên khác nhau, đặt các cột cạnh nhau và cho phép người dùng sắp xếp trực tiếp thường dễ giải thích hơn.

### Chọn thresholds không gây hiểu lầm

Nếu dịch vụ có SLO 99,9% thành công trong một cửa sổ đã định nghĩa, ngưỡng tỷ lệ lỗi phải gắn với mục tiêu và cách tính thực tế. Một quy tắc màu minh họa:

| Màu | Mục đích | Cách mô tả |
| --- | --- | --- |
| Trung tính | Không có điều kiện nổi bật hoặc chưa đánh giá | “Không có cảnh báo từ quy tắc này” |
| Vàng | Chạm ngưỡng cần xem xét | “Kiểm tra traffic, thời gian và xu hướng” |
| Đỏ | Vượt ngưỡng vận hành đã xác nhận | “Ưu tiên drilldown, không tự khẳng định nguyên nhân” |

Không tô xanh ô dữ liệu thiếu. “0% lỗi” và “không tính được % lỗi” phải có cách thể hiện khác nhau. Khi Table dùng thresholds màu, nên hỗ trợ người gặp khó khăn phân biệt màu bằng **văn bản, số và nhãn trạng thái**.

## 9. Table như cửa ngõ drilldown metrics, logs và traces

Một bảng so sánh hiệu quả không dừng ở việc sắp xếp số: người trực có thể chọn một hàng để **đi sâu có ngữ cảnh**.

```mermaid
flowchart LR
    T["Table: sức khỏe các service"] --> P["Dashboard chi tiết service"]
    T --> M["Explore Prometheus: RPS / 5xx / p95"]
    P --> L["Explore Loki: logs theo service/time"]
    L --> R["Tempo trace theo trace_id nếu có"]
    R --> P
```

### Data links từ cột service hoặc giá trị

Một data link nên giữ tối thiểu:

- **Service** của hàng được chọn và **environment/region** của cùng hàng hoặc dashboard.
- **Time range** đang dùng để so sánh; nếu điều tra sự cố đã xảy ra, ưu tiên khoảng tuyệt đối khi chia sẻ lại.
- **Data source/đích dashboard** đúng cho môi trường và quyền truy cập.
- **Route** hoặc **instance** nếu grain của bảng chi tiết hơn service.

Ví dụ, khi nhấp vào hàng `checkout`, đích có thể mở dashboard “Checkout detail” với `service=checkout` và `environment=lab`, đồng thời giữ From–To. Nếu người xem muốn tìm log lỗi, link tiếp theo sang Loki có thể dùng `service_name="checkout"`. **Tên label của Prometheus và Loki không nhất thiết trùng nhau**, cần cấu hình mapping rõ ràng.

### Các dạng liên kết khác

- **Runbook link:** dẫn tới hướng dẫn xử lý sự cố đã được phê duyệt và cập nhật.
- **Logs link:** sang Explore Loki với selector và khoảng thời gian phù hợp.
- **Trace link:** khi một dòng log hoặc hàng trace có `trace_id`, liên kết tới Tempo đúng UID/backend.
- **Dashboard link:** sang trang cụ thể theo service/route để xem Time series và annotations.

Không bịa hoặc tự tạo Trace ID trong Table nếu nguồn không cung cấp nó. Một **hàng metric tổng hợp theo service** thường đại diện hàng nghìn request, không có một Trace ID duy nhất gắn với toàn hàng. Drilldown metrics → logs → trace cụ thể đòi hỏi bước chọn request/log/exemplar có correlation phù hợp.

### Phân quyền và URL nhạy cảm

Table chỉ hiển thị dữ liệu mà query/transformations đã thu thập; **ẩn cột** không phải biện pháp kiểm soát truy cập. Nếu cần hạn chế dữ liệu production hoặc tenant, thực thi giới hạn ở datasource/backend và quyền Grafana phù hợp.

Không đưa token, cookie, thông tin cá nhân hoặc nội dung log nhạy cảm vào data links. Một URL có thể bị ghi lại trong lịch sử trình duyệt, logs của proxy hoặc ticket; chỉ truyền nhãn/định danh được phép chia sẻ.

## 10. Bảng log và danh sách trace: khi nào nên dùng?

Table không chỉ dành cho metrics. Tuy nhiên, phải phân biệt việc so sánh **nhiều thuộc tính của một bản ghi** với yêu cầu đọc **dòng sự kiện theo thời gian**.

### 10.1. LogQL: danh sách bản ghi với nhiều trường

Giả sử Loki có logs dạng JSON cho checkout, với `status`, `route`, `duration_ms` và `trace_id`. Query minh họa:

```logql
{service_name="checkout", environment="lab"}
  | json
  | status >= 500
```

Query chỉ có ý nghĩa nếu log thực tế là JSON phù hợp, trường `status` được trích xuất và mang giá trị so sánh được. **Log stream query** trả các dòng log/sự kiện; nếu cần xem timestamp, nội dung chi tiết, mức log và ngữ cảnh, **Logs visualization trong Explore** có thể phù hợp hơn một Table cố ép các trường.

Table phù hợp khi cần đối chiếu:

| Timestamp (UTC) | Route | Status | Duration | Trace ID |
| --- | --- | ---: | ---: | --- |
| 10:20:01 | POST /orders | 504 | 2.180 ms | (ID thực nếu có) |
| 10:20:04 | POST /orders | 502 | 1.650 ms | (ID thực nếu có) |

Đây là **bảng minh họa**. Hãy kiểm tra cách plugin trả trường và chuyển log lines thành columns theo khả năng phiên bản/transformations; không giả định mọi LogQL query đều tạo sẵn các cột phù hợp Table.

**Giới hạn quan trọng:** Explore hoặc data source có thể áp dụng log line limit. Một Table chỉ chứa các dòng log được trả về, không phải toàn bộ log của hệ thống. Không lấy số dòng đang hiển thị để kết luận tổng lỗi nếu chưa thực hiện một LogQL **metric query** thích hợp.

Ví dụ đếm log lỗi theo service trong mỗi cửa sổ 5 phút:

```logql
sum by (service_name) (
  count_over_time(
    {environment="lab"} |= "timeout" [5m]
  )
)
```

Giá trị trên là **số dòng log khớp `timeout`**, không mặc định bằng số request HTTP lỗi. Muốn làm một bảng tổng số lỗi trong thời gian người dùng chọn, cân nhắc truy vấn Instant với `[$__range]` và bộ lọc đã kiểm chứng.

### 10.2. Danh sách traces với Tempo

Một query TraceQL có thể tìm các spans của dịch vụ:

```traceql
{ resource.service.name = "checkout" }
```

Tùy phiên bản Tempo và Grafana, Explore trả danh sách kết quả tìm kiếm trace có thể chứa Trace ID, start time, duration và các trường liên quan. **Trace view dạng waterfall** vẫn là nơi đọc thứ tự và thời lượng các spans của request cụ thể.

Một Table danh sách trace hữu ích để so sánh nhiều request **đã được thu thập**, nhưng không phải thước đo đầy đủ error rate toàn dịch vụ vì tracing có thể sampling và retention. Nếu một trace không xuất hiện, có thể do sampling, mất ingest, sai thời gian hoặc hết lưu trữ, không tự chứng minh request chưa từng xảy ra.

## 11. Hiệu năng: nhiều cột không đồng nghĩa nhiều dữ liệu thô

Một Table có 10 cột cho 30 dịch vụ có thể rất hữu ích; một Table gom tất cả samples, pods, routes và log lines trong nhiều ngày có thể trở nên khó đọc và tốn tài nguyên.

### Bốn chiến lược giữ bảng vừa đủ

1. **Tổng hợp theo grain tại nguồn.** Dùng `sum by (service)` hoặc phép tính tương đương trước khi đưa dữ liệu về Grafana. Tránh đưa hàng nghìn instance vào một Table chỉ để hiển thị 20 dịch vụ.
2. **Lọc sớm.** Dùng query selectors cho `environment`, `service`, `cluster` hoặc nhóm cần quan sát. Một transformation ẩn hàng **sau truy vấn** không giảm chi phí backend đã thực thi.
3. **Chọn Instant hoặc khoảng dữ liệu đúng mục đích.** Bảng “hiện tại” không cần mọi điểm trong 24 giờ; bảng lịch sử có thể cần time series/aggregation khác.
4. **Giới hạn số cột/đối tượng cần quyết định.** Tập trung vào thuộc tính hành động được; thêm link sang dashboard chi tiết cho phần còn lại.

### Cardinality và join

Nếu query A trả mỗi `service` 20 series do chưa bỏ label `instance`, và query B trả mỗi service một series, phép join ở Grafana có thể tạo nhiều kết quả hoặc tiêu tốn tài nguyên. Cần sửa ở nguồn để cả hai có cùng grain, **không chỉ xóa cột instance khỏi giao diện**.

Một Table ghép nhiều data sources có thể gặp khác biệt độ trễ ingest, retention, quyền và timestamps. Chỉ ghép khi có **khóa tương thích**, cách căn chỉnh thời gian và lý do nghiệp vụ rõ ràng; nếu không, tốt hơn là dùng các panels riêng và data links.

### Sorting và giới hạn số hàng

Việc sort phía giao diện có thể chỉ sắp xếp **những hàng đã được trả về**. Nếu backend query đã giới hạn/top-k thì người đọc không thể xem các đối tượng bị loại, dù thay cách sort. Hãy ghi rõ “Top N by 5xx rate” hay “All services in lab” đúng với query.

Đừng chỉ sắp xếp theo số tuyệt đối khi cần đánh giá tỷ lệ; cũng đừng chỉ sắp xếp theo tỷ lệ mà bỏ qua traffic. Với dịch vụ có volume thấp, nên hiển thị numerator, denominator hoặc số mẫu hỗ trợ phân tích.

## 12. Kịch bản điều tra: bảng để xác định dịch vụ cần đào sâu

**Bối cảnh giả định:** Sau deploy, nhóm nhận được báo cáo “người dùng gặp timeout khi đặt hàng”. Dashboard tổng cho thấy p95 tăng, nhưng chưa rõ dịch vụ nào cần kiểm tra trước.

### Bước 1 — Chọn phạm vi và câu hỏi

Đặt time range tuyệt đối bao gồm thời điểm deploy và khoảng bất thường. Chọn environment/cluster đúng. Câu hỏi đầu tiên: **Dịch vụ nào có đồng thời lỗi cao, latency tăng và traffic đáng kể?**

### Bước 2 — Dựng bảng sức khỏe

Mỗi hàng là một service, có request/s, 5xx (%), p95 latency, in-flight và dấu hiệu độ mới dữ liệu nếu có. Query gốc dùng cùng time range và bộ lọc, tính trên counter/histogram/gauge theo đúng kiểu dữ liệu.

### Bước 3 — Sắp xếp có giải thích

Sắp xếp theo error rate giảm dần, đồng thời nhìn request/s. Nếu payment có 50% lỗi với 2 request và checkout có 7% lỗi với 120 req/s, không được tự động kết luận cái nào quan trọng hơn nếu chưa xem tác động người dùng và mục tiêu nghiệp vụ. Cột này giúp **ưu tiên kiểm chứng**, không quyết định nguyên nhân.

### Bước 4 — Drilldown

Chọn checkout, mở Time series error rate và p95 theo route. Từ mốc lỗi, mở Loki logs theo service/time, rồi trace của request cụ thể trong Tempo nếu có Trace ID. Giữ region/environment và thời gian khi di chuyển.

### Bước 5 — Phân biệt bằng chứng và giả thuyết

| Quan sát | Nhận định có căn cứ | Điều chưa thể kết luận |
| --- | --- | --- |
| Checkout p95 và 5xx tăng | Checkout đang có bất thường đo được | Inventory là nguyên nhân gốc |
| Inventory latency cũng tăng | Cần xem dependency và thứ tự thời gian | Mọi request checkout đều bị inventory ảnh hưởng |
| Log “inventory timeout” xuất hiện | Có log timeout phù hợp | Tất cả request lỗi đều có log |
| Trace checkout có span inventory chậm | Request cụ thể chậm ở span này | Tỷ lệ lỗi toàn hệ thống chỉ từ trace |

Bảng đưa ra **đích điều tra hợp lý**. Time series, logs và traces mới giúp kiểm chứng diễn biến, phạm vi và giả thuyết.

## 13. Bài thực hành: bảng sức khỏe dịch vụ có thể drilldown

### Chuẩn bị

Sử dụng Grafana và Prometheus lab có metrics request, histogram latency và gauge nếu được instrument. Nếu chưa có dữ liệu phù hợp, có thể mô tả kết quả kỳ vọng bằng bảng mẫu; ghi rõ phần chưa chạy được thay vì bịa bằng chứng. Không thao tác gây gián đoạn production.

### Phần A — Thiết kế grain và cột

1. Chọn **mỗi service trong lab là một hàng**. Ghi các nhãn khóa thực tế và lý do không trộn staging/production.
2. Lập thiết kế cột ít nhất gồm: service, requests/s, 5xx (%) và p95 latency; thêm in-flight nếu metric có thật.
3. Với mỗi cột, ghi kiểu dữ liệu, đơn vị, nguồn, cửa sổ tính và cách biểu diễn khi thiếu dữ liệu.

### Phần B — Xây queries

4. Trong Explore, kiểm tra metric/labels thực tế; chạy Query A cho request rate, B cho tỷ lệ lỗi và C cho p95 từ histogram tương thích.
5. Dùng **Instant query** để bảng phản ánh một thời điểm/cửa sổ nhất quán, ghi timestamp đánh giá và `$__rate_interval` được nội suy.
6. Kiểm tra từng query chỉ có một giá trị mỗi service. Nếu còn nhiều instance/route, sửa bước tổng hợp tại nguồn.

### Phần C — Tạo Table

7. Tạo panel Table, kiểm tra data frames gốc trước khi biến đổi.
8. Nếu cần, áp dụng Labels to fields và Join by field theo đúng khóa; đổi tên và sắp cột bằng Organize fields.
9. Đặt đơn vị phù hợp, độ chính xác số vừa đủ và thresholds đã được giải thích.
10. Sắp xếp bảng theo 5xx (%) hoặc p95, đối chiếu Requests/s để tránh hiểu sai các dịch vụ ít traffic.

### Phần D — Kiểm tra trường hợp biên

11. Thử một service không có p95 vì thiếu histogram. Quan sát null/No data và giải thích vì sao không được điền 0 ms.
12. Thử một service có total requests bằng 0 trong cửa sổ: tỷ lệ `0/0` không xác định; mô tả cách bảng phân biệt không traffic với không ingest.
13. Nếu query A và B có khác khóa, quan sát kết quả join và sửa để không làm mất/nhân hàng.
14. Thử thay time range hoặc rộng panel; ghi rõ tác động của `$__rate_interval` tới các số trong bảng.

### Phần E — Từ bảng tới điều tra

15. Thêm data link từ cột Service sang dashboard chi tiết hoặc Explore trên cùng môi trường/time range.
16. Nếu có Loki, mở logs của một service được chọn; nếu có Tempo và trace ID hợp lệ, mở waterfall trace tương ứng.
17. Ghi biên bản một hàng đáng chú ý: “tại thời gian nào, metrics nào lệch, mức traffic bao nhiêu, bằng chứng logs/traces gì, điều gì chưa xác minh?”.

### Phiếu đánh giá kết quả

| Tiêu chí | Điều cần chứng minh |
| --- | --- |
| Grain và khóa | Mỗi dịch vụ xuất hiện đúng một hàng trong phạm vi đã chọn |
| Định nghĩa chỉ số | RPS, 5xx %, p95 có nguồn, đơn vị và cửa sổ rõ ràng |
| Ghép dữ liệu | Không làm mất/nhân hàng do sai khóa hoặc sai thời điểm |
| Dữ liệu thiếu | Không biến null, NaN, 0/0 thành tình trạng khỏe |
| Khả năng đọc | Sorting, column names, units, thresholds có ý nghĩa |
| Drilldown | Link giữ service/environment và time range, mở đúng nguồn |
| Hiệu năng | Không tải hàng nghìn samples chỉ để hiển thị bảng nhỏ |

**Tiêu chí hoàn thành:** Một đồng nghiệp có thể nhìn vào Table để chọn đúng service cần xem sâu hơn, hiểu từng cột được tính như thế nào, không nhầm lỗi dữ liệu với giá trị 0, và chuyển tiếp tới metrics, logs, traces mà không mất ngữ cảnh.

## 14. Câu hỏi tự kiểm tra

**1. Có ba biểu đồ riêng cho traffic, lỗi và p95. Khi nào Table hữu ích hơn?**  
Khi cần so sánh **cùng lúc cả ba thuộc tính trên nhiều service** và chọn service để điều tra. Time series vẫn cần để xem thời điểm, diễn biến và quan hệ thời gian.

**2. Tại sao phải xác định grain trước khi Join by field?**  
Vì nếu query A có nhiều hàng mỗi service còn query B một hàng, phép join có thể nhân hoặc làm mất dữ liệu. Các queries phải thống nhất về khóa và mức độ tổng hợp.

**3. Một ô p95 trống nên hiển thị 0 ms cho đẹp bảng không?**  
Không. Nó có thể do thiếu histogram, ít mẫu, sai selector hoặc mất telemetry. 0 ms là một phát biểu khác về phép đo.

**4. Tỷ lệ lỗi bằng 10% của service có 2 request có thể so trực tiếp với 5% của service có 100.000 request không?**  
Cần xem số đếm, traffic, cửa sổ và tác động nghiệp vụ. Phần trăm giúp so mức tương đối nhưng không phản ánh một mình quy mô sự cố hay độ chắc chắn.

**5. Vì sao không nên tính p95 của cả service bằng trung bình p95 của từng pod?**  
Phân vị không cộng/trung bình trực tiếp như số đếm. Với classic histogram, cần tổng hợp bucket phù hợp rồi tính phân vị theo nhóm.

**6. Table chỉ hiển thị 500 dòng log thì có thể nói hệ thống có đúng 500 log lỗi trong kỳ không?**  
Không. Query/Explore có thể giới hạn số dòng và các filters khác. Cần LogQL metric query và phạm vi đo phù hợp để đếm toàn bộ bản ghi khớp.

**7. Ẩn cột tenant bằng transformation có bảo đảm người xem không truy cập được tenant khác không?**  
Không. Ẩn cột là thao tác hiển thị; quyền và cách ly dữ liệu phải thực thi ở data source/backend và chính sách Grafana.

**8. Một Table được tô đỏ khi 5xx cao có tự tạo cảnh báo vận hành không?**  
Không. Thresholds ở panel là trình bày trực quan. Alert rules cần query/expressions và đánh giá theo cơ chế cảnh báo được hỗ trợ.

## Ghi nhớ

**Dùng Table khi phải so sánh nhiều thuộc tính của cùng một tập đối tượng và quyết định đối tượng nào cần điều tra tiếp.** Hãy xác định **một hàng đại diện điều gì**, thống nhất khóa và cửa sổ tính, lấy dữ liệu đúng loại từ Prometheus/Loki/Tempo, rồi mới dùng transformations để tổ chức thành các cột. Đặt tên, đơn vị, màu và sorting có chủ đích; thể hiện trung thực ô thiếu, tỷ lệ không xác định và độ mới của dữ liệu. Một Table tốt là **bản đồ ưu tiên điều tra** — người dùng có thể chọn một hàng, đi tới Time series, Explore logs và trace liên quan mà không đánh mất bối cảnh sự cố.
