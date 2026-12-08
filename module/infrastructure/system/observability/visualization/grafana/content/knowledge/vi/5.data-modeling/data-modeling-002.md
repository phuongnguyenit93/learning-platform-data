# Trường dữ liệu, kiểu giá trị, nhãn và cấu hình hiển thị

## 1. Vì sao cần hiểu mô hình dữ liệu trước khi dựng dashboard?

Cùng một kết quả truy vấn có thể được Grafana hiển thị dưới dạng đường thời gian, bảng, stat hoặc gauge. Tuy nhiên, một panel chỉ có ý nghĩa khi người xây dựng hiểu **dữ liệu gồm những trường nào, mỗi trường mang kiểu gì, các nhãn phân biệt đối tượng nào và đơn vị hiển thị có phù hợp hay không**.

Ví dụ, một truy vấn trả giá trị `0.035`. Nếu đó là **tỷ lệ lỗi dưới dạng phần của 1**, panel có thể hiển thị `3.5%`; nếu cấu hình nhầm đơn vị **Percent (0–100)**, người xem lại đọc thành `0.035%`. Hai biểu đồ có thể dùng cùng số liệu đầu vào nhưng đưa đến quyết định vận hành khác nhau.

Bài học nằm trong chương **Mô hình dữ liệu** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Phạm vi module là thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích, kết hợp Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Vì vậy, chúng ta xem mô hình dữ liệu từ cả hai phía: **nguồn phát ra tín hiệu** và **kết quả mà panel Grafana nhận để hiển thị**.

Sau bài này, người học có thể:

1. Phân biệt **field**, **field type**, **field value**, **field label** và **field configuration** trong kết quả của Grafana.
2. Nhìn vào truy vấn metrics/logs/traces để nhận ra **đơn vị đo**, **thời gian**, **nhãn phân nhóm** và **trường ngữ cảnh**.
3. Chọn cách hiển thị theo dữ liệu: time series, stat, table, logs hay trace waterfall.
4. Áp dụng **standard options**, **field overrides**, **value mappings** và **transformations** có chủ đích.
5. Tránh các lỗi gây hiểu sai như nhầm `0` với `No data`, đổi đơn vị hiển thị mà không đổi phép đo, hoặc dùng nhãn có cardinality quá cao.

## 2. Từ dữ liệu nguồn tới data frame trong Grafana

Grafana giao tiếp với các **data source plugins**. Mỗi plugin truy vấn nguồn dữ liệu rồi cung cấp kết quả ở dạng mà Grafana có thể xử lý. Một mô hình quan trọng trong Grafana là **data frame**: tập hợp các **fields** có cùng số lượng phần tử, trong đó mỗi field có tên, kiểu dữ liệu, mảng giá trị và metadata liên quan.

```mermaid
flowchart LR
  S["Nguồn dữ liệu<br/>Prometheus / Loki / Tempo / SQL"] --> Q["Data source query<br/>Truy vấn và khoảng thời gian"]
  Q --> F["Data frame(s)<br/>Fields · Types · Values · Labels"]
  F --> T["Transformations<br/>Đổi cấu trúc kết quả nếu cần"]
  T --> C["Field configuration<br/>Units · Decimals · Mappings · Overrides"]
  C --> V["Visualization<br/>Time series · Stat · Table · Logs"]
```

Không phải plugin và truy vấn nào cũng tạo ra cùng một số frame hoặc cùng dạng field. Một truy vấn time series có thể trả nhiều series; một truy vấn dạng bảng có thể trả các cột số và chuỗi; kết quả logs/traces cũng có cấu trúc riêng thích hợp với Explore. Sơ đồ trên mô tả **luồng xử lý khái niệm**, không phải lời khẳng định mọi plugin đều phải đi qua cùng một bước biến đổi.

### 2.1. Ví dụ một data frame dạng bảng

Giả sử kết quả đã được chuẩn hóa thành bảng sau:

| Time | service | environment | requests_per_second | error_ratio |
| --- | --- | --- | ---: | ---: |
| 10:00:00 | checkout | prod | 120 | 0.012 |
| 10:01:00 | checkout | prod | 135 | 0.035 |
| 10:02:00 | checkout | prod | 128 | 0.018 |

Ở cách nhìn dạng bảng:

- `Time` là **field thời gian**.
- `service` và `environment` là các **field chuỗi**.
- `requests_per_second` và `error_ratio` là **field số**.
- Các hàng chứa những **giá trị cụ thể** tại từng thời điểm.

Nếu truy vấn Prometheus trả kết quả time series, thông tin `service="checkout"` và `environment="prod"` thường được gắn vào **labels của một chuỗi** thay vì xuất hiện như hai cột chuỗi trong mọi hàng. Phân biệt hai cách biểu diễn giúp tránh nhầm lẫn giữa **nhãn của series** và **field hiển thị như một cột**.

### 2.2. Ví dụ một chuỗi metrics có labels

Một series được nhận diện bởi tên metric và bộ nhãn, chẳng hạn:

```text
http_requests_total{
  service="checkout",
  environment="prod",
  instance="checkout-01",
  status="200"
}
```

Giá trị của series thay đổi theo thời gian, nhưng bộ nhãn xác định **đối tượng cụ thể mà chuỗi đo**. Khi query dùng `sum by (service)`, Grafana nhận kết quả đã tổng hợp theo dịch vụ, vì vậy các nhãn như `instance`, `status` có thể không còn trong series trả về.

**Mấu chốt:** dữ liệu trả về quyết định thông tin sẵn có. Nếu truy vấn đã loại bỏ `instance`, field override hay transformation thông thường **không thể tự khôi phục giá trị instance gốc**. Muốn phân tích theo instance, cần thay đổi truy vấn hoặc khai thác một nguồn kết quả khác.

## 3. Field: tên, kiểu dữ liệu, giá trị, nhãn và metadata

Trong mô hình data frame, một field có thể được hiểu bằng các thuộc tính sau:

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Name** | Tên field do data source hoặc phép biến đổi cung cấp | `Time`, `Value`, `latency_p95_seconds` |
| **Type** | Loại giá trị mà Grafana dùng để xử lý | time, number, string, boolean |
| **Values** | Các quan sát trong field | `120`, `135`, `128` |
| **Labels** | Metadata nhận diện series, khi có | `service=checkout`, `environment=prod` |
| **Config / display metadata** | Quy tắc trình bày field | unit, display name, decimals, thresholds |
| **State / nulls** | Dữ liệu có thể thiếu hoặc không hợp lệ ở một số vị trí | `null` khi không có quan sát |

Về mặt sử dụng, cần tách rõ:

- **Field type** mô tả dạng dữ liệu xử lý được. Field số có thể làm đầu vào cho phép toán hay trục số; field thời gian giúp xác định trục X của time series.
- **Field labels** mô tả đối tượng hoặc chiều phân nhóm, không phải bản thân giá trị đo.
- **Field configuration** quyết định cách người xem **đọc** giá trị. Gắn đơn vị `milliseconds` không tự nhân một kết quả tính theo giây lên 1.000; đơn vị và phép biến đổi phải được hiểu nhất quán.
- **Panel visualization** quyết định kiểu trình bày và hành vi tương tác. Cùng một numeric field có thể được vẽ thành time series hoặc lấy giá trị đại diện để hiển thị bằng stat.

### 3.1. Các kiểu field thường gặp

| Kiểu | Dữ liệu phù hợp | Cách dùng phổ biến | Lỗi thường gặp |
| --- | --- | --- | --- |
| **Time** | Dấu thời gian | Trục X cho time series, thời điểm log | Sai múi giờ, nhầm timestamp với chuỗi |
| **Number** | RPS, lỗi, CPU, latency, tỷ lệ | Time series, stat, bar, gauge, phép tính | Nhầm đơn vị, cộng/trung bình sai |
| **String** | Service, route, message, status text | Cột trong table, tên đối tượng, thông tin sự kiện | Coi chuỗi `"42"` là số `42` |
| **Boolean** | Trạng thái đúng/sai | Table hoặc value mapping thành Bật/Tắt | Hiểu nhầm Boolean là số liên tục |
| **Các kiểu/cấu trúc đặc thù khác** | Kết quả plugin, traces hay dữ liệu phức tạp | Visualization/Explore phù hợp | Giả định mọi kết quả đều có dạng time + number |

Không nên coi `Counter`, `Gauge` và `Histogram` của Prometheus là ba **field types** khác của Grafana. Đó là **ngữ nghĩa của metrics tại nguồn**. Khi truy vấn đưa về một giá trị số, Grafana vẫn cần hiểu cách tổng hợp từ metric nguồn để không hiển thị sai.

### 3.2. Null, No data, NaN và số 0

Bốn trường hợp sau không tương đương:

| Trạng thái | Ý nghĩa có thể có | Cách diễn giải |
| --- | --- | --- |
| **0** | Quan sát có giá trị bằng không | Có thể thật sự không có lỗi, hoặc có phép tính trả 0 |
| **null** | Một ô/vị trí không có giá trị | Có thể bị thiếu mẫu, thiếu field, hoặc kết quả phép join |
| **No data** | Query hoặc panel không nhận dữ liệu phù hợp | Kiểm tra nguồn, phạm vi thời gian, bộ lọc, quyền |
| **NaN / ±Inf** | Kết quả số không xác định hoặc vô hạn | Có thể xuất hiện từ phép tính như chia cho 0 |

Ví dụ, tỷ lệ `errors / requests` không có nghĩa khi mẫu số là 0. Nếu panel tự thay thiếu dữ liệu bằng 0% lỗi, người xem dễ hiểu nhầm hệ thống đang khỏe. Cần xem lại ngữ nghĩa phép tính và cách trình bày trạng thái thiếu dữ liệu.

## 4. Labels: chiều phân nhóm và danh tính chuỗi

**Label** là cặp khóa–giá trị, chẳng hạn `service="checkout"`, `environment="prod"`, `cluster="hcm-1"`. Labels giúp lọc, nhóm và so sánh dữ liệu. Với metrics dạng chuỗi thời gian, **mỗi tổ hợp nhãn khác nhau có thể tạo một series riêng**.

### 4.1. Nhãn trong Prometheus

Giả sử metric `http_requests_total` có các nhãn:

```text
service="checkout"
environment="prod"
instance="checkout-01"
route="/checkout"
status="200"
```

Muốn xem thông lượng theo `service` và `route`:

```promql
sum by (service, route) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Kết quả là **requests/s cho mỗi tổ hợp service và route**. Vì phép tổng hợp chỉ giữ lại `service` và `route`, các nhãn `instance` và `status` không còn ở series kết quả.

Nếu muốn so sánh các instance, thay nhóm thành `sum by (service, instance)`. Nếu muốn tính tỷ lệ lỗi, cần định nghĩa tử và mẫu với cùng phạm vi lọc; **không thể suy ra tỷ lệ lỗi chỉ từ một series request tổng khi nhãn status đã bị loại bỏ**.

### 4.2. Nhãn trong Loki và trường trích xuất từ log

Loki sử dụng **stream labels** để tổ chức và chọn tập logs. Ví dụ:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Trong log có JSON, có thể trích xuất các trường như `level`, `duration_ms`, `trace_id` để lọc/hiển thị mà không cần biến mọi trường thành nhãn index:
 
```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Cần phân biệt **nhãn của stream dùng để lựa chọn dữ liệu** với **trường được parse từ nội dung từng log event**. Dù một parser có thể tạo nhãn trong quá trình thực thi LogQL, điều đó không đồng nghĩa mọi trường đều đã là index label lúc ingest. Trường `trace_id` thường là ngữ cảnh giá trị rất đa dạng; biến nó thành nhãn index cho mỗi request có thể làm tăng cardinality mạnh.

Đo số lần xuất hiện log lỗi không tự đồng nghĩa số request thất bại, vì một request có thể sinh nhiều log hoặc không có log nào.

### 4.3. Attributes trong Tempo và quan hệ với labels

Một distributed trace gồm các spans, thường mang **resource attributes** như tên dịch vụ và **span attributes** như phương thức HTTP, mã trạng thái hay thao tác database. Có thể xem chúng như những chiều mô tả để tìm kiếm/điều tra, nhưng không nên gọi tất cả là **nhãn metrics**. Cơ chế index, truy vấn và chi phí của traces có thể khác Prometheus và Loki.

Trong Explore với Tempo, người học thường tìm trace theo dịch vụ, thuộc tính/span phù hợp rồi mở **trace waterfall** để xem thứ tự và thời lượng các bước. Nếu log có `trace_id`, data link được cấu hình đúng có thể mở trace tương ứng. Trường này phục vụ **tương quan sự kiện**, không phải nhãn tạo một metrics series cho từng request.

### 4.4. Bảng chọn labels có chủ đích

| Trường ngữ cảnh | Nên đặt ở đâu, tùy nguồn? | Lý do |
| --- | --- | --- |
| `service`, `environment` | Metrics labels, Loki stream labels, resource attributes | Ổn định, hữu ích để lọc và nhóm |
| `cluster`, `region` | Labels hoặc attributes phù hợp | Phân tích phạm vi ảnh hưởng |
| `route` đã chuẩn hóa | Metrics labels nếu số lượng hữu hạn | Phân rã độ trễ và lỗi theo API |
| `status_code` | Metrics label khi phù hợp | Xây tỷ lệ lỗi theo nhóm mã |
| `trace_id`, `request_id` | Log fields, trace context | Liên kết từng yêu cầu mà không tạo series metrics riêng |
| `user_id`, URL chứa ID động | Thường không nên là metrics/index labels | Nguy cơ cardinality lớn và dữ liệu nhạy cảm |

**Cardinality** là số lượng tổ hợp nhãn phân biệt. Ví dụ, có 10 services × 3 environments × 100 instances × 20 routes × 5 status groups về lý thuyết có thể tạo rất nhiều series nếu mọi tổ hợp xuất hiện. Cardinality cao làm tăng tải lưu trữ, chi phí và độ phức tạp truy vấn; cần chọn nhãn theo câu hỏi vận hành thay vì gắn mọi trường có thể thu thập.

## 5. Kiểu dữ liệu và ngữ nghĩa metric quyết định truy vấn

Trước khi định cấu hình panel, hãy xác định metric là **counter, gauge hay histogram** và đơn vị gốc là gì. Đây là thuộc tính của dữ liệu tại nguồn, không phải nút chọn visualization.

| Metric nguồn | Ý nghĩa | Truy vấn thường phù hợp | Đơn vị kết quả |
| --- | --- | --- | --- |
| Counter `http_requests_total` | Tổng số request tích lũy | `rate()`, `increase()` | Requests/s hoặc requests trong cửa sổ |
| Gauge `requests_in_flight` | Số request đang xử lý tại thời điểm đo | Giá trị tức thời, `sum by (...)` nếu có ý nghĩa | Requests |
| Classic histogram `http_request_duration_seconds_bucket` | Bucket lũy tích của thời lượng | `histogram_quantile()` trên tốc độ bucket đã tổng hợp | Seconds |
| Counter theo status | Số request theo mã phản hồi | Tử/số mẫu từ các rate có cùng phạm vi | Phần của 1 hoặc % |

### 5.1. Dùng đúng ngữ nghĩa khi chọn trường số

Giả sử metric và nhãn bên dưới **đã được instrument trong lab**.

**Thông lượng RPS:**

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
```

Đây là tốc độ trên giây; panel chọn unit **requests/s**. Nếu truy vấn trả counter tích lũy mà vẫn ghi “requests/s”, dashboard sẽ sai nghĩa.

**Tỷ lệ lỗi HTTP 5xx:**

```promql
sum(rate(http_requests_total{
  environment="prod",
  service="checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  environment="prod",
  service="checkout"
}[5m]))
```

Kết quả theo **thang 0–1** khi có mẫu số hợp lệ. Chọn **Percent (0.0–1.0)** để panel định dạng `0.035` thành `3.5%`; nếu nhân 100 trong PromQL thì phải chọn **Percent (0–100)**. Tránh nhân 100 **hai lần** hoặc quên nhân trong cả truy vấn lẫn cấu hình. Nếu không có traffic hoặc không có series lỗi khớp, hãy xử lý tình trạng kết quả rỗng/không xác định theo dữ liệu thật; không mặc định suy diễn thành 0%.

**Độ trễ p95 từ classic histogram:**

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

Vì metric gốc tính theo **seconds**, kết quả là số giây. Có thể hiển thị theo milliseconds qua một **cách định dạng/thang đo được kiểm chứng**, hoặc nhân 1000 trong truy vấn và đặt đơn vị milliseconds. Không gắn ký hiệu ms vào giá trị `0.8` đang mang nghĩa `0.8 seconds` rồi cho rằng đã đổi thành `800 ms`. Nếu dùng Grafana unit family tự động hiển thị thang thời gian, cần kiểm tra số trên panel có đúng ngữ nghĩa qua ví dụ biết trước.

**Không tính trung bình các giá trị p95 theo instance** để tạo p95 toàn dịch vụ: phân vị cần được tính từ dữ liệu histogram/tập quan sát đủ phù hợp ở phạm vi tổng hợp. Native histogram có cú pháp và đặc tính riêng, không sao chép máy móc truy vấn classic histogram.

## 6. Chọn cấu trúc kết quả để hiển thị: time series và table

### 6.1. Kết quả time series

Time series cần **dấu thời gian và giá trị theo thời điểm**. Với metric RPS theo `service`, nhiều series có thể xuất hiện:

| Time | checkout RPS | payment RPS |
| --- | ---: | ---: |
| 10:00 | 120 | 115 |
| 10:01 | 135 | 127 |
| 10:02 | 128 | 121 |

Một cách biểu diễn rộng (*wide*) là một field thời gian và nhiều field số. Một cách biểu diễn dài (*long*) có thể chứa cột `time`, `service` và `value`, cần được nhận diện/chuyển đổi thích hợp để vẽ nhiều series. Chi tiết cách chuyển giữa các dạng phụ thuộc loại data source và các transformations khả dụng.

**Time series** phù hợp khi câu hỏi liên quan xu hướng: lỗi bắt đầu tăng lúc nào, p95 kéo dài bao lâu, RPS của các services diễn biến ra sao. Nếu thiếu timestamp đúng kiểu, Grafana có thể không hiển thị như mong muốn; một chuỗi thời gian được biểu diễn thành string không tự trở thành time chỉ vì tên cột là `time`.

### 6.2. Kết quả dạng bảng

Table phù hợp khi cần **đọc từng bản ghi** hoặc so sánh nhiều thuộc tính một lúc:

| route | request_rate | error_ratio | p95_seconds |
| --- | ---: | ---: | ---: |
| `/checkout` | 120 | 0.035 | 0.81 |
| `/cart` | 85 | 0.008 | 0.24 |
| `/catalog` | 210 | 0.004 | 0.15 |

Có thể cấu hình từng field:

- `request_rate` → unit requests/s.
- `error_ratio` → Percent (0.0–1.0).
- `p95_seconds` → duration/seconds, làm tròn phù hợp.
- `route` → text; nếu có dashboard chi tiết thì thêm data link theo route.

Lưu ý bảng trên chỉ là **kết quả minh họa có sẵn**. Muốn tạo bảng thực từ nhiều truy vấn hoặc nhiều frame, cần xác định cách ghép theo `route`, cách xử lý missing values và đồng nhất phạm vi thời gian.

### 6.3. Khi nào dùng Stat, Gauge hoặc Bar chart?

- **Stat:** người trực ca cần một giá trị đại diện như error ratio hiện tại; phải ghi rõ panel đang dùng **last**, **mean**, **max** hay phép reduction nào. “Last not null” không đồng nghĩa “thời điểm hiện tại” nếu dữ liệu đã ngừng cập nhật.
- **Gauge:** giá trị có **thang/giới hạn có ý nghĩa**, chẳng hạn mức sử dụng dung lượng hoặc tỷ lệ; min/max phải phù hợp với đơn vị. Không tự đặt max=100 cho giá trị thang 0–1.
- **Bar chart hoặc table:** xếp hạng route, môi trường, cluster theo một chỉ số đã định nghĩa. Tránh xếp hạng chỉ theo p95 khi route quá ít request, vì kết quả ít mẫu có thể gây nhiễu.
- **Logs/trace waterfall:** dữ liệu sự kiện và chuỗi spans thường cần giao diện chuyên dụng trong Explore để giữ timestamp, nội dung và quan hệ giữa spans.

## 7. Field configuration: diễn giải đúng một giá trị

Trong editor của panel, các mục **Standard options** và cấu hình liên quan có thể đặt theo field. Tên và vị trí các mục có thể thay đổi theo phiên bản Grafana hoặc visualization plugin, nhưng nguyên tắc ngữ nghĩa không đổi.

| Cấu hình | Tác dụng | Ví dụ đúng | Sai lầm cần tránh |
| --- | --- | --- | --- |
| **Display name** | Đặt tên thân thiện cho field/series | `Checkout error rate` | Tên gọi mô tả phép đo khác với query |
| **Unit** | Định dạng số và đơn vị trên panel | Percent cho tỷ lệ, seconds cho latency | Dùng đơn vị sai thang; mặc định ký hiệu nghĩa là đã đổi phép đo |
| **Decimals** | Số chữ số sau dấu phẩy khi hiển thị | `3.5%` thay vì `3.53271%` | Làm tròn quá mức che mất thay đổi nhỏ |
| **Min / Max** | Giới hạn trục hoặc miền hiển thị theo visualization | 0–100 cho % thang 0–100 | Cắt phần dữ liệu khiến biểu đồ nhìn ổn định giả tạo |
| **Thresholds** | Đánh dấu mức đáng chú ý bằng màu/đường | Error rate > ngưỡng vận hành đã thống nhất | Đặt ngưỡng tùy tiện không có SLO/định nghĩa |
| **Value mappings** | Ánh xạ giá trị hoặc khoảng sang nhãn hiển thị | `true` → `Healthy` khi đúng nghĩa của field | Ánh xạ `null` → `Healthy` và che thiếu dữ liệu |
| **No value** | Nội dung khi không có giá trị hiển thị | `No data` / `Unknown` | Giả định thiếu dữ liệu là 0 |
| **Data links** | Mở dashboard/Explore/URL khác với ngữ cảnh | Từ series lỗi sang logs cho service và thời gian hiện tại | Link mất nhãn và time range |
| **Color / style** | Nhấn mạnh trạng thái hoặc phân biệt chuỗi | Màu nhất quán theo ngưỡng và ngữ cảnh | Dùng màu đỏ/xanh như bằng chứng nguyên nhân |

### 7.1. Unit là cách trình bày; phép đo vẫn phải được xác minh

Ví dụ ratio `0.035` sẽ được người xem hiểu rất khác tùy cấu hình:

| Giá trị truy vấn | Cách cấu hình | Cách đọc mong đợi |
| ---: | --- | --- |
| 0.035 | Percent (0.0–1.0) | 3.5% |
| 3.5 | Percent (0–100) | 3.5% |
| 0.035 | Percent (0–100) | 0.035% — sai nếu kỳ vọng 3.5% |
| 350 | Milliseconds | 350 ms, nếu nguồn thật sự trả milliseconds |
| 0.35 | Seconds | 0.35 s; tương đương 350 ms về ý nghĩa |

Với thời lượng, một số tùy chọn đơn vị của Grafana **tự đổi cách trình bày theo độ lớn**. Hãy đọc giá trị thử biết trước và xác nhận logic conversion; không nên dựa vào tên unit mà bỏ qua đơn vị gốc của metric.

### 7.2. Thresholds và value mappings không thay alerting

Thresholds giúp nhấn mạnh một giá trị trong giao diện, chẳng hạn đổi màu khi error rate vượt 1%. Điều này **không đồng nghĩa** Grafana đã tạo một alert rule, lịch đánh giá hoặc kênh thông báo. Muốn cảnh báo vận hành cần cấu hình alerting riêng với query, cửa sổ đánh giá, điều kiện và routing phù hợp.

Value mapping cũng chỉ quy định cách **hiển thị**. Nếu dữ liệu nguồn trả `null`, ánh xạ thành “OK” không khiến dịch vụ thật sự khỏe. Các trạng thái thiếu dữ liệu nên được xử lý minh bạch.

## 8. Field overrides: áp cấu hình đúng vào trường cần thiết

**Overrides** cho phép chọn một nhóm fields theo tiêu chí rồi áp dụng cấu hình riêng. Điều này hữu ích khi một table hoặc time series có nhiều trường khác loại.

Ví dụ bảng có ba numeric fields: `requests_per_second`, `error_ratio`, `p95_seconds`. Không thể đặt **một đơn vị chung** mà vẫn diễn giải đúng cả ba. Ta có thể:

1. Giữ các standard options chung ở mức hợp lý.
2. Tạo override áp dụng cho field `requests_per_second` → requests/s.
3. Tạo override cho `error_ratio` → Percent (0.0–1.0), decimals thích hợp.
4. Tạo override cho `p95_seconds` → seconds; threshold theo mục tiêu đã thống nhất.
5. Kiểm tra từng cột trong table hoặc mỗi series khi tên field/labels thay đổi.

Tùy visualization và phiên bản, có thể chọn field theo **tên chính xác**, **biểu thức khớp tên**, **kiểu field**, **query/ref ID** hoặc điều kiện được hỗ trợ. Matcher dùng regex linh hoạt nhưng có thể vô tình chọn quá nhiều fields sau khi query thay đổi; cần kiểm tra phạm vi áp dụng.

**Thứ tự và phạm vi cấu hình quan trọng:** khi field nhận nhiều tùy chọn, cấu hình riêng/override có thể thay thế lựa chọn chung; nếu nhiều overrides cùng khớp, kết quả phụ thuộc cách Grafana áp dụng từng quy tắc. Đọc lại cấu hình của field thực tế và xem preview, thay vì giả định một override luôn thắng trong mọi phiên bản.

### 8.1. Tên series cần giữ ngữ cảnh labels

Giả sử dashboard có nhiều series `http_requests_total` theo `service`. Nếu tất cả đều đổi tên thành “Request rate”, legend có thể chứa những đường **khó phân biệt**. Tên hiển thị cần bảo toàn ngữ cảnh như `checkout — prod`, `payment — prod` hoặc áp dụng nhãn dựa trên series nếu dữ liệu trả về có labels phù hợp.

Tên hiển thị được định dạng đẹp **không thay đổi danh tính của series trong Prometheus**. Nếu cần so sánh theo `route`, phải giữ `route` trong kết quả truy vấn hoặc cung cấp field tương ứng, không chỉ thêm chữ “Route” vào display name.

## 9. Transformations: đổi cấu trúc kết quả trước khi hiển thị

**Transformations** áp dụng cho dữ liệu đã được data source trả về để panel có thể lọc, kết hợp, tổ chức hay tính toán thêm. Đây là bước xử lý phía Grafana cho mục đích trình bày; nó **không sửa dữ liệu gốc** ở Prometheus, Loki, Tempo.

| Nhu cầu | Nhóm transformation thường phù hợp | Lưu ý |
| --- | --- | --- |
| Ẩn field kỹ thuật, đổi thứ tự hoặc tên cột | **Organize fields** | Có thể cần một frame phù hợp; kiểm tra tên sau khi query đổi |
| Chuyển labels của series thành cột trong table | **Labels to fields** | Chỉ có thể đưa ra nhãn còn hiện diện trong kết quả |
| Chọn một giá trị tóm tắt từ nhiều điểm | **Reduce** | Last, max, mean mang ngữ nghĩa khác nhau |
| Lọc chỉ một số fields | **Filter fields by name** | Regex/field names có thể thay đổi khi source query đổi |
| Tạo field tính toán từ các fields sẵn có | **Add field from calculation** | Cần đồng nhất đơn vị, phạm vi và thứ tự dòng |
| Ghép kết quả theo trường khóa | **Join by field / Merge** phù hợp | Tránh ghép sai đối tượng, sai timestamp hoặc nhân bản hàng |
| Chuẩn hóa kiểu dữ liệu khi cần và được hỗ trợ | **Convert field type** | Chuỗi không hợp lệ có thể thành giá trị thiếu |

### 9.1. Ví dụ: từ series theo route thành bảng vận hành

Giả sử Prometheus trả giá trị RPS cho từng route với labels `service` và `route`. Để tạo table:

1. Truy vấn metrics theo `route`, giữ nhãn cần phân tích bằng `sum by (service, route)`.
2. Chọn dạng kết quả thích hợp, ví dụ **instant query** khi muốn một giá trị đại diện ở thời điểm xem; cách này phụ thuộc data source/query editor.
3. Dùng **Labels to fields** nếu cần đưa `service` và `route` thành các cột.
4. Dùng **Organize fields** để ẩn cột không cần thiết, đặt tên dễ hiểu và sắp xếp.
5. Dùng **field overrides** cho RPS, error ratio và latency; không áp một unit cho mọi field.
6. Nếu kết hợp nhiều query, xác nhận các kết quả được ghép **đúng route và service**. Một phép join chỉ theo route có thể nhầm hai môi trường khác nhau.

**Sai lầm phổ biến:** dùng phép join giữa bảng RPS theo `(service, route)` và bảng p95 theo `(route)` rồi ngầm giả định chúng cùng phạm vi. Trước khi ghép, xác định khóa và điều kiện lọc của cả hai bên.

### 9.2. Khi nào nên tính ở data source thay vì transformation?

Các phép tính đòi hỏi hiểu rõ kiểu metric, cửa sổ thời gian hoặc nhãn nguồn thường nên được thực hiện tại nguồn:

- Tính `rate()` của counter trong Prometheus.
- Tính p95 từ histogram ở phạm vi tổng hợp mong muốn.
- Lọc log theo labels và nội dung trước khi đưa quá nhiều dữ liệu sang panel.
- Chọn trace/spans phù hợp trong Tempo.

Transformations phù hợp để **trình bày và kết hợp kết quả đã được tính đúng**. Chúng không thể khôi phục một nhãn bị query loại bỏ, tái tạo log chưa thu thập hoặc sửa được phép tính ratio sai mẫu số.

## 10. Liên kết dữ liệu giữa panels, Explore, logs và traces

Mô hình trường và nhãn còn quyết định khả năng **di chuyển từ tín hiệu bất thường sang bằng chứng**.

Ví dụ, khi error rate của series `service="checkout"` tăng:

1. Từ panel metrics, mở data link tới dashboard chi tiết hoặc Explore của Loki.
2. Chuyển **service, environment và time range** tới đích dưới dạng biến/bộ lọc phù hợp.
3. Trong Loki, lọc log theo service, thời gian và trường liên quan; nếu log chứa `trace_id` hợp lệ, mở trace trong Tempo.
4. Trong Tempo, xem spans để hiểu yêu cầu đi qua phụ thuộc nào và bước nào chậm.

```mermaid
flowchart LR
  M["Prometheus<br/>Error rate theo service"] -->|service + environment + time| L["Loki Explore<br/>Logs theo ngữ cảnh"]
  L -->|trace_id| T["Tempo Explore<br/>Trace waterfall"]
  M -->|Data link khác| D["Dashboard chi tiết<br/>Route và latency"]
```

**Điều kiện để liên kết hoạt động:**

- Labels/tên trường giữa các nguồn phải có **quy ước ánh xạ**. Prometheus có `job` không đồng nghĩa Loki tự có `service` với cùng giá trị.
- Logs cần có `trace_id` đủ đúng định dạng; trace phải còn trong nguồn và người dùng phải có quyền truy cập.
- Data link phải truyền đúng ngữ cảnh và encode giá trị phù hợp khi xây URL. Chỉ thêm nút liên kết không tự tạo quan hệ giữa các tín hiệu.
- Variables trong dashboard giúp đổi phạm vi hiển thị, nhưng **không phải cơ chế phân quyền**. Quyền truy cập phải được thực thi ở Grafana và hệ thống dữ liệu liên quan.

## 11. Thực hành: dựng hai panels cùng một bảng từ mô hình dữ liệu

**Tình huống:** đội vận hành muốn theo dõi checkout ở `prod`. Nguồn Prometheus có metric `http_requests_total`, nhãn `service`, `environment`, `route`, `status`. Đây là dữ liệu **giả định** để người học thay bằng tên thật trong lab.

### Bước 1 — Khảo sát dữ liệu đầu vào

Trong **Explore**, chọn data source Prometheus và thử query tổng:

```promql
sum(rate(http_requests_total{
  service="checkout",
  environment="prod"
}[5m]))
```

Kiểm tra query có dữ liệu trong khoảng xem, đơn vị là request/s và không có lỗi dữ liệu nguồn. Nếu dữ liệu thiếu, kiểm tra tên metric/labels trước khi dựng panel.

### Bước 2 — Tạo panel Requests/s theo route

Dùng PromQL:

```promql
sum by (route) (
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[5m])
)
```

Chọn **Time series** và cấu hình:

- Display name hoặc legend có thông tin `route`.
- Unit requests/s.
- Trục thời gian đúng time range dashboard.
- Không hiển thị quá nhiều route động; cân nhắc table hoặc lọc top-N theo câu hỏi vận hành.
- Data link tùy chọn tới Explore logs theo `checkout` và khoảng thời gian.

**Kết quả mong đợi:** một đường theo từng route hợp lệ; giá trị có đơn vị requests/s và có thể đối chiếu trong Explore.

### Bước 3 — Tạo panel Error ratio của checkout

Dùng một query tỷ lệ:

```promql
sum(rate(http_requests_total{
  service="checkout",
  environment="prod",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",
  environment="prod"
}[5m]))
```

Chọn **Time series** hoặc **Stat** tùy câu hỏi. Với tỷ lệ thang 0–1, đặt **Percent (0.0–1.0)**. Nếu dùng Stat, xác nhận phép reduce là **Last not null** hay giá trị khác và dữ liệu còn tươi. Không đặt ngưỡng 1% như một quy tắc chung nếu đội chưa có SLO hoặc yêu cầu nghiệp vụ tương ứng.

**Kết quả mong đợi:** dữ liệu tỷ lệ đúng đơn vị và hiển thị minh bạch khi không có traffic hoặc khi series lỗi không tồn tại.

### Bước 4 — Tạo table phân rã theo route

Tạo panel Table sử dụng query RPS theo route hoặc những kết quả bổ sung tương thích. Trong editor, xem data frame/field names thực tế, cân nhắc **Labels to fields** và **Organize fields** để tạo các cột `route` và `requests/s`. Nếu thêm error ratio theo route, tính với cùng phạm vi và chọn khóa ghép chính xác. Dùng override để mỗi numeric field có đơn vị đúng.

**Kết quả mong đợi:** người học đọc được route nào có traffic lớn và không nhầm cột RPS với tỷ lệ lỗi.

### Bước 5 — Kiểm tra ý nghĩa, không chỉ giao diện

Thử lần lượt:

1. Đổi time range từ 15 phút sang 1 giờ, xem dữ liệu có thay đổi hợp lý không.
2. Giả lập tình huống không có dữ liệu bằng cách chọn phạm vi có chủ đích; xác nhận panel không tự gọi thiếu dữ liệu là “0 lỗi”.
3. Đối chiếu query trong Explore và tên/nhãn hiển thị trong panel.
4. Nếu dùng variables, thử chọn service/environment khác và xác nhận label matcher nhận đúng giá trị.
5. Nếu có Loki/Tempo, thử data link từ series và kiểm tra đích nhận đúng ngữ cảnh.
6. Save dashboard, tải lại trang rồi xác nhận field options và overrides vẫn giữ đúng; với dashboard provisioned, kiểm tra nguồn cấu hình theo quy trình của lab.

## 12. Các lỗi mô hình dữ liệu thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách tiếp cận |
| --- | --- | --- |
| Giá trị lỗi 0.035 nhưng panel hiển thị 0.035% | Nhầm scale percent 0–1 với 0–100 | Kiểm tra query nhân 100 chưa và unit đã chọn |
| p95 = 0.8 nhưng panel ghi 0.8 ms | Metric gốc là giây, hiển thị sai đơn vị | Dùng seconds hoặc chuyển đổi có kiểm chứng sang ms |
| Một biểu đồ có hàng nghìn series | Nhiều nhãn động hoặc query giữ quá nhiều dimensions | Chọn nhãn có chủ đích, chuẩn hóa route, tổng hợp phù hợp |
| Mọi series cùng tên “Latency” | Đặt display name làm mất nhãn phân biệt | Giữ service/route/instance quan trọng trong legend |
| Table ghép sai RPS và p95 | Join thiếu khóa hoặc time range khác | Xác minh khóa, bộ lọc, time alignment |
| Field số là chuỗi nên không vẽ được | Data source/parser trả `"12.5"` thay vì number | Kiểm tra source schema; chuyển kiểu nếu có hỗ trợ |
| Panel trống dù Explore có dữ liệu | Biến, transformations, override, phạm vi khác nhau | So sánh query và data frame sau từng bước |
| Graph nối qua đoạn không có mẫu | Null handling che khoảng trống | Cấu hình xử lý missing values đúng ngữ nghĩa |
| “No data” bị hiển thị thành “Healthy” | Value mapping hoặc default che thiếu dữ liệu | Dùng trạng thái không xác định, kiểm tra ingestion |
| Logs có trace ID nhưng không mở được trace | Chưa cấu hình liên kết, trace ID sai hoặc hết retention | Kiểm tra trường log, data link, nguồn Tempo và quyền |
| Thay label thành tên cột nhưng thiếu giá trị | Label đã bị aggregate loại bỏ | Thay query để giữ chiều cần thiết |
| Dashboard cho viewer lộ dữ liệu ngoài phạm vi | Dùng variables để giả định hạn chế truy cập | Thiết lập phân quyền và bảo vệ data source đúng lớp |

## 13. Checklist trước khi chia sẻ dashboard

Với mỗi panel, trả lời lần lượt:

- **Tên phép đo:** Field này biểu diễn điều gì — tổng counter, rate, gauge, tỷ lệ hay phân vị?
- **Kiểu và đơn vị:** Dữ liệu là number/string/time; đơn vị gốc và unit hiển thị có khớp không?
- **Phạm vi:** Query lọc service, environment, route, khoảng thời gian và nhãn nhóm nào?
- **Nhãn:** Series trong legend có phân biệt đúng đối tượng; có loại nhãn không ổn định/cardinality cao không?
- **Giá trị thiếu:** Null, NaN, No data và số 0 có được xử lý minh bạch?
- **Phép tính:** Tử/mẫu của tỷ lệ, phương pháp histogram, reduction trong stat, khóa join có đúng?
- **Cách trình bày:** Time series, table, stat và field overrides có phục vụ câu hỏi vận hành?
- **Đường điều tra:** Có thể mở logs/traces với đúng context và quyền không?
- **Tính bền vững:** Dashboard đã Save hoặc được quản lý đúng qua provisioning; field config còn đúng sau tải lại?
- **Khả năng kiểm chứng:** Có thể chạy lại query trong Explore và giải thích vì sao panel hiển thị đúng giá trị?

## 14. Tổng kết

Trường dữ liệu (*field*) cho Grafana biết một phần kết quả có **tên, kiểu và giá trị** nào; labels xác định **đối tượng hoặc chiều phân nhóm**; field configuration và overrides quyết định **cách người dùng nhìn và đọc dữ liệu**. Transformations hỗ trợ chuẩn hóa và tổ chức kết quả để hiển thị nhưng không thay thế phép truy vấn đúng ngữ nghĩa tại nguồn.

Hiểu mối quan hệ giữa **metric semantics, field types, labels, units và visualization** là điều kiện để xây dashboard đáng tin cậy. Khi metrics từ Prometheus, logs từ Loki và traces từ Tempo mang ngữ cảnh liên kết được, Grafana không chỉ vẽ biểu đồ mà còn hỗ trợ người vận hành đi từ số liệu bất thường tới bằng chứng cụ thể của sự cố.
