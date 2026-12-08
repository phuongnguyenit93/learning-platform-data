# Mối liên hệ giữa nguồn dữ liệu, truy vấn, panel và dashboard trong Grafana

## 1. Bức tranh tổng thể

Grafana là nền tảng truy vấn và trực quan hóa dữ liệu quan sát hệ thống. Trong một dashboard Grafana, bốn khái niệm **nguồn dữ liệu (data source)**, **truy vấn (query)**, **panel** và **dashboard** tạo thành một chuỗi phụ thuộc:

1. **Nguồn dữ liệu** cho Grafana biết phải kết nối đến hệ thống nào và dùng cơ chế truy vấn nào.
2. **Truy vấn** xác định dữ liệu cần lấy: chuỗi thời gian, sự kiện log, trace hoặc kết quả tổng hợp.
3. **Panel** chạy một hoặc nhiều truy vấn, biến kết quả thành biểu đồ, bảng, số liệu hoặc hình thức hiển thị khác.
4. **Dashboard** tập hợp các panel, truyền ngữ cảnh chung như khoảng thời gian và biến lọc để người vận hành theo dõi một hệ thống từ nhiều góc nhìn.

```mermaid
flowchart LR
    B[(Backend quan sát<br/>Prometheus / Loki / Tempo)]
    DS[Data source<br/>kết nối và xác thực]
    Q[Query<br/>lọc và tổng hợp dữ liệu]
    P[Panel<br/>hiển thị kết quả]
    D[Dashboard<br/>tổ chức nhiều panel]
    V[Time range / Variables<br/>ngữ cảnh dashboard]

    B <--> DS
    DS --> Q
    Q --> P
    P --> D
    V --> Q
    V --> P
```

Điểm phân biệt quan trọng: **Prometheus, Loki, Tempo hoặc hệ thống tương thích mới là nơi tiếp nhận/lưu trữ/truy xuất tín hiệu theo kiến trúc triển khai; Grafana thường kết nối và truy vấn các hệ thống đó để hiển thị**. Việc tạo một data source trong Grafana không tự tạo metric, log hay trace. Một dashboard cũng không phải nơi lưu bản sao cố định của dữ liệu đang hiển thị; thông thường nó lưu **cấu hình** panel, truy vấn, bố cục, biến và các tùy chọn.

Trong mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`, người học dùng mối quan hệ này để thiết kế dashboard quan sát metrics, logs và traces, điều tra sự cố với Explore, điều chỉnh truy vấn bằng variables và transformations, liên kết các tín hiệu, đồng thời quản lý quyền truy cập và provisioning.

## 2. Bốn tầng cấu thành và trách nhiệm

| Thành phần | Chứa hoặc quyết định điều gì? | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|---|
| **Data source** | Kiểu nguồn, endpoint, xác thực, cấu hình kết nối | *Dữ liệu ở đâu và Grafana truy vấn bằng cách nào?* | Data source `prom-main` kết nối Prometheus; `loki-prod` kết nối Loki |
| **Query** | Biểu thức, bộ lọc, phép tổng hợp, khoảng thời gian truy vấn | *Muốn lấy đại lượng hay bản ghi nào?* | PromQL tính tỷ lệ lỗi HTTP 5xx; LogQL lọc log mức `error` |
| **Panel** | Một hoặc nhiều query, kiểu trực quan hóa, đơn vị, transformations, thresholds, data links | *Người xem cần nhìn kết quả dưới dạng nào?* | Time series tỷ lệ lỗi, Stat hiển thị request/giây, Logs panel |
| **Dashboard** | Nhiều panel, bố cục, time range, refresh, variables, liên kết và quyền quản lý | *Những góc nhìn nào cần đặt cạnh nhau để ra quyết định?* | Dashboard sức khỏe dịch vụ `checkout` |

Quan hệ này là **nhiều–một theo ngữ cảnh cấu hình**, không phải ràng buộc mỗi tầng chỉ có đúng một đối tượng:

- Một data source có thể được **nhiều query và nhiều panel** tái sử dụng.
- Một panel có thể chứa **nhiều query** (thường gắn nhãn `A`, `B`, ...) và phép tính kết hợp kết quả. Với cấu hình *Mixed data source*, panel còn có thể sử dụng các nguồn khác nhau; cần cân nhắc sự khác biệt về dữ liệu và đơn vị.
- Một dashboard chứa **nhiều panel**. Các panel có thể lấy metrics từ Prometheus, logs từ Loki và dữ liệu truy vết từ Tempo.
- Một query không quyết định kiểu biểu đồ: cùng dữ liệu có thể phù hợp với Time series, Stat hoặc Table, tùy câu hỏi vận hành.

### Nguồn dữ liệu là kết nối, không phải bản thân dữ liệu

Một cấu hình data source thường có tên, loại plugin, URL/endpoint, thông tin xác thực và các tùy chọn riêng cho hệ thống phía sau. Sau khi tạo nguồn, thao tác **Save & test** giúp xác nhận cấu hình kết nối ở mức mà plugin hỗ trợ. Tuy nhiên, kết nối thành công **không đảm bảo** có dữ liệu đúng metric, nhãn, log stream hay trace mà query đang yêu cầu.

| Tín hiệu | Backend thường gặp | Ngôn ngữ/cách truy vấn | Kết quả điển hình |
|---|---|---|---|
| Metrics | Prometheus hoặc nguồn tương thích PromQL | **PromQL** | Các chuỗi số có timestamp, tổng hợp theo nhãn |
| Logs | Loki | **LogQL** | Dòng log theo thời gian, có thể lọc hoặc tính metric từ log |
| Traces | Tempo | **TraceQL**, tra cứu theo trace ID và các khả năng tương thích | Trace gồm các span và quan hệ thực thi giữa dịch vụ |

Ví dụ, một hệ thống có thể thu thập metric qua exporter và Prometheus scrape, gửi log qua collector sang Loki, gửi span qua OpenTelemetry Collector sang Tempo. Grafana sử dụng ba data source để điều tra ba tín hiệu ấy. Nếu pipeline ingest ở một backend bị ngắt, chỉnh màu panel hay layout dashboard không khắc phục được khoảng trống dữ liệu.

## 3. Query nối data source với panel như thế nào?

Khi người dùng mở dashboard, Grafana xác định khoảng thời gian, biến được chọn và cấu hình của từng panel. Từ đó, panel gửi query đến data source phù hợp; plugin chuyển yêu cầu đến backend và nhận về dữ liệu. Grafana xử lý kết quả để hiển thị, tùy kiểu panel và cấu hình.

```mermaid
sequenceDiagram
    actor U as Người xem
    participant D as Dashboard
    participant P as Panel
    participant S as Grafana data source
    participant B as Backend quan sát
    U->>D: Chọn thời gian và biến dịch vụ
    D->>P: Cung cấp time range, biến, refresh
    P->>S: Query đã áp dụng biến và thời gian
    S->>B: Gửi truy vấn theo giao thức backend
    B-->>S: Trả dữ liệu / lỗi truy vấn
    S-->>P: Data frame / kết quả truy vấn
    P-->>U: Biểu đồ, bảng hoặc thông báo lỗi
```

Những lớp cấu hình dễ nhầm lẫn:

| Lớp | Ví dụ | Ý nghĩa |
|---|---|---|
| **Lọc tại backend** | `service=~"$service"` trong PromQL/LogQL | Giảm dữ liệu được trả về, xác định đúng phạm vi đo |
| **Tổng hợp tại backend** | `sum(rate(...))` trong PromQL | Tính giá trị ngay trong engine truy vấn của nguồn |
| **Transformation ở panel** | Join, Organize fields, Reduce | Biến đổi các data frame **sau khi đã nhận kết quả query**, phục vụ biểu diễn |
| **Visualization ở panel** | Time series, Table, Stat, Heatmap | Chọn cách biểu diễn; không sửa dữ liệu gốc trong backend |
| **Dashboard variable** | `$service`, `$environment` | Chèn giá trị lựa chọn vào query hoặc liên kết của nhiều panel |

Một panel không có dữ liệu có thể do nhiều nguyên nhân: data source không kết nối được, không có series/log khớp bộ lọc, time range sai, phép tính sinh giá trị không hợp lệ, hoặc transformation loại mất trường cần hiển thị. Do đó, cần kiểm tra **từ kết quả query trở ra**, thay vì mặc định lỗi thuộc visualization.

### Khoảng thời gian và độ phân giải

Dashboard thường có **time range chung** và **refresh interval**. Query theo thời gian nhận ngữ cảnh này; một số panel có thể đặt thời gian tương đối hoặc khoảng dịch riêng theo cấu hình. Khi mở 15 phút gần nhất rồi chuyển sang 24 giờ, cùng một PromQL có thể cho biểu đồ khác vì dữ liệu và bước lấy mẫu đã đổi.

Grafana cung cấp các macro/biến thời gian như `$__interval` và, trong Prometheus, `$__rate_interval`. Với truy vấn `rate()` trên counter Prometheus, `$__rate_interval` thường phù hợp hơn việc cố định cửa sổ `1m`, vì nó xét các yếu tố liên quan đến khoảng lấy mẫu và scrape. Đây vẫn là lựa chọn cần đối chiếu với dữ liệu thực tế. Refresh quá dày hoặc quá nhiều query nặng có thể tăng tải cho backend.

## 4. Ví dụ xuyên suốt: dashboard điều tra lỗi dịch vụ checkout

Giả sử một ứng dụng có dịch vụ `checkout` và `catalog`. Hệ thống gửi metrics đến Prometheus, logs đến Loki và traces đến Tempo. Để các ví dụ nhất quán, ta **giả định** metric và log đều có nhãn `service`, metric HTTP có nhãn `status`, histogram độ trễ có suffix `_bucket`, và trace có thuộc tính `resource.service.name`. Các tên này **phải kiểm tra lại theo instrumentation và pipeline thực tế**; Grafana không tự đồng bộ tên nhãn giữa các backend.

### Bước 1 — Tạo và xác minh data source

Trong giao diện cấu hình Grafana, tạo hoặc chọn các data source Prometheus, Loki và Tempo phù hợp môi trường. Kiểm tra endpoint, quyền truy cập và trạng thái kết nối theo hướng dẫn của từng plugin. Dùng **Explore** để chạy một query tối thiểu trên từng nguồn trước khi tạo panel. Explore giúp khảo sát nhãn, cấu trúc log, trace và kết quả query mà không phải sửa dashboard đang được sử dụng.

### Bước 2 — Định nghĩa biến lọc chung `$service`

Trong dashboard, tạo variable tên `service`, loại **Query**, dùng data source Prometheus. Một ví dụ biểu thức truy vấn danh sách nhãn trong cấu hình variable của Prometheus là:

```text
label_values(http_requests_total, service)
```

Chọn `checkout` để quan sát một dịch vụ. Nếu bật chọn nhiều giá trị hoặc chọn tất cả, cần dùng toán tử đối sánh regex `=~` trong PromQL/LogQL và bảo đảm cấu hình nội suy biến phù hợp. Variable **không tạo nhãn mới**; nó chỉ lấy/chèn các giá trị có sẵn. Nếu Loki dùng `service_name` còn Prometheus dùng `service`, mỗi query phải ánh xạ đúng tên nhãn phía nguồn đó.

### Bước 3 — Panel A: tỷ lệ HTTP 5xx từ Prometheus

Data source của panel là Prometheus. Dùng PromQL tính tỷ lệ request có `status` thuộc nhóm 5xx trên tổng số request:

```promql
sum(rate(http_requests_total{service=~"$service", status=~"5.."}[$__rate_interval]))
/
clamp_min(
  sum(rate(http_requests_total{service=~"$service"}[$__rate_interval])),
  1e-9
)
```

`rate()` tính tốc độ tăng của **counter** theo thời gian; `sum()` gộp các series; phép chia cho ra tỷ lệ lỗi trong khoảng `[0, 1]` nếu dữ liệu nhãn đầy đủ. `clamp_min()` tránh chia cho 0, nhưng khi không có traffic thì số `0` hoặc `No data` cần được giải thích cẩn thận: nó không chứng minh dịch vụ khỏe mạnh. Đặt visualization **Time series**, unit **Percent (0.0–1.0)** và ngưỡng cảnh báo tham khảo theo SLO thực tế. Kiểm tra metric có thật, `status` là mã HTTP ba chữ số và các series tử/mẫu cùng phạm vi.

Panel này trả lời **"Tỷ lệ lỗi thay đổi từ khi nào?"**, nhưng không trả lời nguyên nhân gây lỗi.

### Bước 4 — Panel B: độ trễ p95 từ Prometheus

Nếu backend xuất **classic histogram** `http_request_duration_seconds_bucket`, có thể tính p95:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service=~"$service"}[$__rate_interval])
  )
)
```

Hiển thị bằng **Time series**, unit **seconds (s)**. Cấu hình trên gộp tất cả series đã lọc vào một phân phối; nếu cần p95 theo endpoint hoặc instance, giữ thêm nhãn tương ứng trong `sum by (...)`. Công thức dùng **classic histogram**; nếu ứng dụng phát hành native histogram hoặc metric có tên khác, phải chọn biểu thức phù hợp định dạng thực tế. p95 cho biết độ trễ ở phân vị 95, không phải thời gian của một request cụ thể.

### Bước 5 — Panel C: log lỗi từ Loki

Chọn data source Loki, dùng LogQL:

```logql
{service=~"$service"} |= "error"
```

Hiển thị dạng **Logs** và giữ time range khớp các panel metrics. Phép lọc chuỗi `|=` trong ví dụ có phân biệt chữ hoa/chữ thường; nếu log dùng trường JSON `level`, hãy xem định dạng thật trong Explore và sử dụng parser/bộ lọc trường thích hợp. Một bản ghi có thể trông như sau:

```json
{"service":"checkout","level":"error","message":"payment timeout","trace_id":"4f2c..."}
```

Đây chỉ là dữ liệu minh họa. Nhãn Loki trong stream và trường JSON của **nội dung** log là hai khái niệm khác nhau; ví dụ `service` trong selector chỉ hoạt động nếu nó thực sự là **stream label**.

Panel log trả lời **"Lúc tỷ lệ lỗi tăng, hệ thống phát ra sự kiện gì?"**. Một log có `trace_id` còn có thể mở đường đến trace liên quan.

### Bước 6 — Mở trace tương ứng trong Tempo

Ở data source Tempo, dùng **Explore** để tra cứu bằng trace ID lấy từ log hoặc tìm trace theo các thuộc tính đã thu thập. Ví dụ TraceQL để tìm trace liên quan đến dịch vụ:

```traceql
{ resource.service.name = "checkout" }
```

Các điều kiện tìm kiếm chỉ có tác dụng khi thuộc tính tương ứng được thu thập, lưu giữ và hỗ trợ tra cứu. Khi mở một trace, xem các span, parent–child, thời gian thực thi, lỗi và lời gọi giữa dịch vụ để trả lời **"Request chậm/hỏng ở bước nào?"**. TraceQL trả về thông tin tìm kiếm trace; giao diện xem trace trình bày chi tiết các span. Dữ liệu Tempo không tự xuất hiện thành một đường time series chỉ vì đã thêm Tempo làm data source.

### Bước 7 — Đặt các panel lên một dashboard

Ví dụ bố cục:

| Vùng dashboard | Panel | Câu hỏi vận hành |
|---|---|---|
| Hàng đầu | HTTP 5xx rate (Time series) | Có sự gia tăng lỗi không, xuất hiện lúc nào? |
| Hàng đầu | Latency p95 (Time series) | Trải nghiệm request có xấu đi cùng lúc không? |
| Hàng tiếp | Error logs (Logs) | Có thông báo lỗi hoặc ngoại lệ nào liên quan? |
| Phần điều tra | Liên kết tới Explore/Tempo | Trace nào chứa request bị ảnh hưởng? |

Đặt variable `service` và time range ở cấp dashboard. Lưu ý mỗi panel vẫn cần cấu hình query và data source của chính nó. Dashboard giúp các panel **cùng ngữ cảnh quan sát** chứ không tự động kết hợp tất cả metrics, logs và traces thành một bộ dữ liệu duy nhất.

## 5. Liên kết giữa các tín hiệu: từ biểu đồ đến nguyên nhân

Điều tra sự cố hiệu quả thường đi theo hướng **metrics → logs → traces**, dù không bắt buộc bắt đầu ở metrics:

```mermaid
flowchart TD
    M[Metrics: tỷ lệ 5xx tăng<br/>Prometheus]
    L[Logs: timeout trong cùng thời gian<br/>Loki]
    T[Trace: span gọi payment chậm<br/>Tempo]
    H[Giả thuyết và bước xác minh<br/>điều tra nguyên nhân]
    M -->|Chọn thời điểm / dịch vụ| L
    L -->|trace_id tương ứng| T
    T --> H
```

Để chuyển ngữ cảnh có ý nghĩa giữa các nguồn, cần thiết kế **nhất quán định danh** ngay từ telemetry:

- Giữ giá trị nhận dạng dịch vụ/môi trường có thể đối chiếu giữa metrics, logs và traces, kể cả khi tên label khác nhau.
- Propagate **trace ID** qua các dịch vụ và chèn trace ID vào log nếu muốn đi từ một dòng log đến trace.
- Cấu hình **data links** của panel, **derived fields** ở Loki hoặc **exemplars** gắn metric với trace (nếu hệ thống hỗ trợ) để người dùng mở Explore/Tempo theo ngữ cảnh; các liên kết này cần được khai báo và kiểm tra, không tự xuất hiện ở mọi triển khai.
- Đảm bảo khoảng thời gian, quyền truy cập và retention của các nguồn đủ để tìm thấy tín hiệu liên quan. Một trace đã hết thời gian lưu giữ sẽ không thể mở lại dù link còn tồn tại.

**Ví dụ điều tra:** panel 5xx cho thấy đột biến vào 10:05; chuyển time range sang 10:00–10:10, lọc log `checkout`, phát hiện `payment timeout`, mở trace ID ở log và thấy span RPC tới `payment` mất nhiều thời gian. Đây là **chuỗi bằng chứng** hữu ích để kiểm tra giả thuyết về dependency, chưa đủ một mình để kết luận nguyên nhân gốc nếu không đối chiếu thêm sự kiện triển khai, tải hệ thống và các dữ kiện khác.

## 6. Vai trò của transformations, variables và tùy chọn panel

### Variables: điều khiển phạm vi query

Các variable có thể là danh sách từ query, custom values hoặc giá trị khác do người thiết kế cấu hình. Người xem chọn `service=checkout` và `environment=prod` thì những panel tham chiếu các biến đó mới nhận được bộ lọc tương ứng. Panel dùng bộ lọc cố định hoặc không sử dụng variable sẽ không tự đổi theo lựa chọn của người dùng.

Với bộ lọc nhiều giá trị, phải chú ý cách Grafana **format/escape** variable trong từng ngôn ngữ truy vấn: PromQL/LogQL thường dùng regex matcher khi chọn nhiều (`=~`), còn query TraceQL hoặc SQL có quy tắc khác. Không ghép biến chưa kiểm soát vào câu truy vấn mà không kiểm tra kết quả nội suy trong trình chỉnh sửa query.

### Transformations: xử lý kết quả sau query

Ví dụ một panel Table có hai query trả về `service, error_rate` và `service, request_rate`. Transformation **Join by field** có thể ghép hai kết quả theo `service`; **Organize fields** đổi tên và sắp thứ tự cột; **Reduce** có thể lấy giá trị cuối để hiển thị Stat. Cần hiểu cấu trúc data frame, khóa join và kiểu dữ liệu: ghép nhầm timestamp/nhãn làm số liệu khó hiểu hoặc tạo hàng trống. Nếu phép tổng hợp có thể làm ngay ở backend, nên cân nhắc thực hiện tại nguồn để giảm dữ liệu truyền về.

### Visualization, field options và threshold

Cùng một kết quả `0.042` có thể hiển thị thành **4.2%** khi đặt unit phần trăm dạng 0–1, nhưng thành **0.042%** hoặc giá trị khác nếu chọn sai unit. Ngưỡng màu đỏ không làm thay đổi query và cũng **không tự tạo alert rule**; cảnh báo có vòng đời, điều kiện đánh giá và cấu hình riêng. Một panel với dữ liệu chính xác nhưng sai unit, phép reduce hoặc trục biểu đồ có thể làm người xem hiểu sai tình trạng hệ thống.

## 7. Lưu dashboard, phân quyền và provisioning

Sau khi thiết kế, dashboard cần được **lưu** để chia sẻ. Cần phân biệt những cấu hình có vòng đời khác nhau:

| Đối tượng | Điều cần quản lý | Rủi ro khi nhầm lẫn |
|---|---|---|
| Data source | Endpoint, thông tin xác thực, quyền truy vấn, UID | Dashboard trỏ sai nguồn hoặc bị lỗi quyền |
| Query/panel | Câu truy vấn, threshold, transformation, panel links | Số liệu sai hoặc dashboard nặng |
| Dashboard/folder | Bố cục, variables, quyền xem/sửa và lịch sử thay đổi (tùy cấu hình) | Người dùng không xem được hoặc sửa nhầm dashboard |
| Provisioning | Cấu hình nguồn và định nghĩa dashboard được quản lý từ file/hệ thống cấu hình | Chỉnh sửa trực tiếp trong UI có thể bị ghi đè bởi nguồn cấu hình quản lý |

**Permissions** cần xét ít nhất ở dashboard/folder và khả năng truy cập data source/backend. Chỉ có quyền xem dashboard không luôn đồng nghĩa có quyền truy vấn mọi nguồn dữ liệu. Không đặt token, mật khẩu hoặc bí mật vào dashboard JSON, biến công khai hay URL liên kết. Trong môi trường nhiều nhóm, dùng nguồn dữ liệu và quyền phù hợp phạm vi truy cập, đặc biệt khi log chứa dữ liệu nhạy cảm.

**Provisioning** giúp định nghĩa nhất quán data source và dashboard trong cấu hình được quản lý bằng mã. Khi được quản lý như vậy, nguồn cấu hình cùng quá trình đồng bộ/triển khai cần được coi là nơi chỉnh sửa chính. UID ổn định của data source, quy ước đặt tên và liên kết giữa các môi trường giúp giảm tình trạng dashboard dùng đúng tên hiển thị nhưng trỏ nhầm nguồn.

## 8. Quy trình xử lý khi panel không có dữ liệu hoặc hiển thị sai

| Hiện tượng | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
| **No data** ở một panel | Time range, variable, filter, metric/label hoặc log stream có tồn tại không | Chạy query trực tiếp trong Explore; thử query tối thiểu rồi bổ sung bộ lọc |
| **Data source error** | Endpoint, xác thực, network, quyền truy vấn | Kiểm tra kết nối và lỗi cụ thể từ data source/backend |
| Biểu đồ toàn số 0 | Có traffic không, counter có series không, phép chia hay `rate()` có phù hợp không | Xem riêng tử số và mẫu số; kiểm tra loại metric và scrape interval |
| Giá trị/đơn vị bất thường | Unit, transformation, reduce, phép tổng hợp, phân vị | So kết quả query gốc với giá trị hiển thị; kiểm tra đơn vị seconds/milliseconds và percent |
| Chọn variable mà panel không đổi | Query có thật sự sử dụng `$service` không; cú pháp multi-value đúng không | Kiểm tra query sau khi nội suy biến và nhãn tại backend |
| Log có trace ID nhưng không mở được trace | Mapping derived field, data link, trace ID, retention, quyền Tempo | Thử tra cứu trace ID trực tiếp trong Explore/Tempo; kiểm tra cấu hình link |
| Dashboard tải chậm | Số panel, time range, refresh, query nặng, cardinality | Tối ưu truy vấn tại backend, giảm fan-out/độ phân giải khi thích hợp, giới hạn refresh |

Một cách gỡ lỗi thực tế là tách từng tầng: **(1) xác minh nguồn → (2) chạy query trong Explore → (3) xem kết quả query tại panel → (4) kiểm tra transformations/visualization → (5) kiểm tra biến và ngữ cảnh dashboard**. Cách này giúp định vị lỗi mà không phải xóa rồi tạo lại toàn bộ dashboard.

## 9. Bài thực hành tự kiểm tra

**Bối cảnh:** nhóm vận hành nhận thông báo `checkout` có tỷ lệ lỗi cao trong 30 phút vừa qua. Bạn có quyền đọc metrics ở Prometheus, logs ở Loki và traces ở Tempo.

Thực hiện các việc sau:

1. Trong **Explore**, xác minh có metric request và log của `checkout`; ghi lại tên metric/label thực tế thay vì mặc định các tên trong ví dụ.
2. Tạo dashboard có variable `service` và ba panel: tỷ lệ lỗi 5xx, p95 latency, error logs. Chọn khoảng thời gian 30 phút và kiểm tra các panel cùng đổi khi đổi `service`.
3. Giải thích vì sao panel tỷ lệ lỗi hiện `No data` khi chọn một dịch vụ chưa có request, đồng thời chỉ ra lý do không nên tự coi `No data` là 0% lỗi.
4. Từ một log có trace ID, thử mở trace trong Tempo; nếu không có link, mô tả cấu hình derived field/data link cần bổ sung và cách kiểm chứng trace còn tồn tại.
5. Xác minh unit tỷ lệ lỗi, unit latency và khoảng refresh. Lưu dashboard vào folder phù hợp; mô tả ai được xem/sửa và cách quản lý cấu hình khi dashboard được provision.

**Tiêu chí hoàn thành:** mỗi panel chỉ rõ data source và query của nó; dashboard chứa các panel với ngữ cảnh lọc/thời gian phù hợp; người học phân biệt được kết quả lấy từ backend với transformation/visualization; có quy trình cụ thể để lần từ metric bất thường đến log và trace liên quan.

## 10. Ghi nhớ

**Data source trả lời "truy vấn ở đâu"; query trả lời "lấy gì"; panel trả lời "hiển thị thế nào"; dashboard trả lời "đặt những tín hiệu nào cạnh nhau để theo dõi và điều tra".** Variables và time range làm ngữ cảnh xuyên suốt, transformations xử lý kết quả ở lớp panel, còn data links và trace ID giúp chuyển giữa metrics, logs, traces. Một dashboard có giá trị vận hành khi chuỗi liên kết này đúng với telemetry thực tế, truy vấn có thể kiểm chứng, quyền truy cập phù hợp và cấu hình được duy trì nhất quán.
