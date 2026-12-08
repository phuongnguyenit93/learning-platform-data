# Xử lý nhiều lựa chọn và tùy chọn All

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích sự khác biệt giữa **biến dashboard chọn một giá trị**, **Multi-value** và **Include All** trong Grafana.
- Cấu hình các biến lọc service, environment, cluster, namespace hoặc instance và xác nhận tập lựa chọn đến từ đúng data source.
- Nội suy đúng biến nhiều giá trị trong **PromQL** và **LogQL**, đặc biệt là phân biệt toán tử `=` với `=~` và cách dùng `${variable:regex}`.
- Hiểu cách Grafana xử lý **All mặc định** so với **Custom all value**, nguy cơ regex quá rộng và khác biệt giữa tập tùy chọn hiện tại với toàn bộ dữ liệu backend.
- Kiểm tra các biến phụ thuộc (*chained variables*), legend và phép tổng hợp khi chuyển từ một service sang nhiều service.
- Thiết kế việc truyền time range và bộ lọc sang dashboard khác, Explore Loki hoặc Tempo mà không nhầm bộ lọc giao diện với cơ chế phân quyền.
- Phát hiện vấn đề hiệu năng, thiếu dữ liệu, sai môi trường, truy vấn quá rộng và sửa bằng Query inspector, Explore cùng các trường hợp kiểm thử cụ thể.

## 1. Một dashboard phục vụ một đối tượng hay nhiều đối tượng?

Một dashboard Grafana dùng theo dõi hệ thống quan sát có thể bắt đầu với một dịch vụ `checkout`. Khi phạm vi mở rộng, người trực cần so sánh:

- Checkout và inventory có cùng tăng HTTP 5xx không?
- Lỗi chỉ xuất hiện ở cluster production phía Đông hay trên nhiều cluster?
- Từng namespace trong cluster có bị ảnh hưởng giống nhau không?
- Tất cả instance thuộc một service có đang được Prometheus scrape thành công không?

Nếu mỗi đối tượng cần một dashboard riêng, việc bảo trì query, panels, thresholds và links sẽ nhanh chóng tốn công. **Dashboard variables** cho phép thay giá trị lọc trong các truy vấn và tùy chọn panel mà không phải sửa nhiều bản sao dashboard.

Giả sử có một biến tên `service` với các giá trị tùy chọn:

~~~text
checkout
inventory
payment
~~~

Ba tình huống quan sát:

| Kiểu lựa chọn | Người dùng chọn | Ý nghĩa mong muốn |
| --- | --- | --- |
| Single-value | checkout | Chỉ các series thuộc checkout |
| Multi-value | checkout và payment | Các series thuộc **một trong hai service**, sau đó nhóm đúng |
| Include All | All | Toàn bộ các **giá trị được định nghĩa là All** trong phạm vi dữ liệu được phép xem |

**Không được mặc định rằng All đồng nghĩa “mọi service ở mọi môi trường”.** Phạm vi lựa chọn có thể đã bị giới hạn bởi biến khác, truy vấn lấy danh sách, Custom all value, quyền backend, data source UID và bộ lọc đặt cứng trong PromQL/LogQL.

> **Nguyên tắc:** Biến chọn **phạm vi cần hỏi**; truy vấn và phép nhóm quyết định **kết quả có ý nghĩa gì**; backend và quyền quyết định **dữ liệu nào thực sự truy cập được**.

## 2. Phân biệt giá trị biến, tùy chọn và kết quả truy vấn

Để tránh lỗi, cần tách ba lớp:

1. **Options:** các giá trị mà Grafana hiển thị để người dùng chọn.
2. **Current selection:** một hay nhiều giá trị, hoặc lựa chọn All.
3. **Interpolated query:** câu truy vấn thực mà data source nhận sau khi Grafana thay biến.

~~~mermaid
flowchart LR
    A["Data source hoặc danh sách Custom"] --> B["Variable options"]
    B --> C["Single / Multi / All selection"]
    C --> D["Grafana nội suy định dạng của biến"]
    D --> E["PromQL, LogQL hoặc query của plugin"]
    E --> F["Backend kiểm tra quyền và trả dữ liệu"]
    F --> G["Panels, labels, legends và links"]
~~~

Ví dụ cùng một selection checkout + payment có thể được nội suy:

~~~text
Một chuỗi regex: checkout|payment
Một danh sách CSV: checkout,payment
Một chuỗi văn bản: checkout + payment
~~~

Mỗi dạng phục vụ một cú pháp khác nhau. Dùng danh sách CSV ở vị trí backend mong đợi **một regex** có thể trả dữ liệu sai hoặc lỗi cú pháp. Vì vậy phải biết **query language và định dạng nội suy** trước khi dán biến vào query.

### 2.1. Variable name khác label name

Một biến Grafana tên `service` có thể dùng để lọc một label Prometheus tên `service`, nhưng hai tên **không bắt buộc** giống nhau. Loki có thể dùng `service_name`, trong khi Tempo dùng resource attribute `service.name`.

| Lớp | Ví dụ | Vai trò |
| --- | --- | --- |
| Grafana variable | `service` | Giá trị lựa chọn trong dashboard |
| Prometheus label | `service` | Thuộc tính metric dùng trong PromQL |
| Loki stream label | `service_name` | Thuộc tính log stream dùng trong LogQL |
| Tempo resource attribute | `service.name` | Thuộc tính resource của spans, dùng trong TraceQL |

Các tên trong bảng là **minh họa**. Hãy kiểm tra telemetry thật trước khi triển khai; không giả định mọi pipeline có cùng quy ước.

### 2.2. Variable name khác Ref ID và data source UID

`service` là biến; `A` và `B` có thể là **Query Ref ID** của các truy vấn panel; `metrics-prod` có thể là **UID data source** Prometheus. Chúng thuộc ba cơ chế khác nhau. Biến không tự đổi UID hay truy vấn khác nếu bạn chưa tham chiếu nó trong nơi được hỗ trợ.

## 3. Cấu hình Multi-value và Include All

Trên Grafana, mở dashboard ở chế độ có quyền chỉnh sửa, tìm phần **Settings / Variables** hoặc đường dẫn tương đương trong phiên bản hiện tại. Tạo hoặc sửa biến; ví dụ biến Query tên `service`.

Một thiết kế minh họa:

| Thuộc tính | Giá trị gợi ý | Điều cần kiểm tra |
| --- | --- | --- |
| **Name** | `service` | Tên dùng trong query là duy nhất và không mơ hồ |
| **Type** | Query | Dữ liệu tùy chọn đến từ nguồn thực |
| **Data source** | Prometheus production | UID và credential đúng phạm vi |
| **Query** | Lấy label values của `service` theo điều kiện phù hợp | Không trộn service staging và production |
| **Multi-value** | Bật | Có thể chọn nhiều service |
| **Include All option** | Bật khi cần | Xác nhận tập All và cách nội suy |
| **Custom all value** | Để trống lúc bắt đầu | Để Grafana xây từ các options hiện có |
| **Refresh** | Theo tải dashboard hoặc thay time range nếu thích hợp | Danh sách options không bị cũ hay quá nặng |
| **Sort** | Theo tên, nếu hữu ích | Giúp người dùng tìm lựa chọn |

Đường dẫn UI và cách cấu hình Query variable khác nhau tùy Grafana/plugin. Prometheus variable query editor có thể cung cấp các loại truy vấn **Label values**, **Metrics**, **Query result**...; cú pháp `label_values(...)` trong một số giao diện là **cú pháp biến Grafana**, không phải PromQL để chạy nguyên văn qua HTTP Prometheus query API.

### 3.1. Chọn nhiều giá trị

Với **Multi-value**, người dùng có thể chọn `checkout` và `payment` cùng lúc. Nếu query được viết đúng, bộ lọc sẽ tìm những series có service khớp **một trong hai giá trị**.

**Chọn nhiều không có nghĩa tự động tạo hai panel.** Một query có thể tạo nhiều series, hoặc cộng chúng thành một series nếu phép tổng hợp bỏ label service. Phải thiết kế `sum by (...)` đúng với câu hỏi so sánh.

### 3.2. Bật All có ý nghĩa gì?

**Include All** thêm lựa chọn All vào control. Khi người dùng chọn All, cách Grafana nội suy phụ thuộc:

- Tập options hiện tại của biến.
- Variable có phụ thuộc vào môi trường/cluster khác không.
- Trường **Custom all value** có rỗng hay không.
- Định dạng nội suy `regex`, mặc định theo plugin hay định dạng khác.

Không thể kết luận tất cả target được phép truy cập chỉ vì dropdown hiện chữ **All**. Một biến lấy options từ danh sách 20 service không thể tự suy ra 21 service khác nếu queries và option source không cung cấp chúng, trừ khi đã đặt Custom all value có ý nghĩa rộng hơn.

### 3.3. Lựa chọn All và Custom all value không giống nhau

Nếu **Custom all value để trống**, Grafana thường nội suy All theo **các option values của biến**, sử dụng định dạng do data source và biểu thức yêu cầu. Với Multi-value Prometheus, kết quả có thể là regex dạng các option values ghép lại sau khi escape.

Nếu **Custom all value được đặt**, ví dụ `.*`, Grafana dùng giá trị tùy biến đó khi All được chọn; nó **không nhất thiết chỉ bao gồm các options trong dropdown** và thường không được tự escape như các lựa chọn bình thường. Điều này có thể làm truy vấn rất rộng.

**Khuyến nghị khởi đầu:** để trống Custom all value, dùng nội suy `:regex` đúng chỗ và xác minh query thực. Chỉ đặt custom regex khi có một lý do được tài liệu hóa, kiểm tra đầy đủ phạm vi và hiểu hệ quả.

## 4. PromQL: tại sao Multi-value cần regex matcher?

Giả sử metric:

~~~text
http_requests_total{service="checkout",environment="production",status="200"}
http_requests_total{service="payment",environment="production",status="500"}
http_requests_total{service="inventory",environment="production",status="200"}
~~~

Với một lựa chọn đơn, truy vấn có thể dùng:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Nhưng nếu thay `checkout` bằng một biến chọn **checkout và payment**, cú pháp exact match không còn phù hợp:

~~~promql
sum(rate(http_requests_total{service="$service"}[5m]))
~~~

Sau khi nội suy Multi-value, query có thể chứa giá trị biểu diễn danh sách, không phải tên một service duy nhất. Matcher `=` tìm **một chuỗi chính xác** và không thể tự hiểu regex `checkout|payment` là “checkout hoặc payment”.

### 4.1. Cú pháp nên dùng

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Chỗ quan trọng:

- `=~` là toán tử **regex label matcher** của PromQL.
- `${service:regex}` yêu cầu Grafana nội suy biến theo regex phù hợp khi có nhiều giá trị.
- `sum by (service)` giữ service để các đường không bị gộp thành một.
- `$__rate_interval` là macro của Grafana cho cửa sổ tính `rate`; nó **không phải** giá trị của biến `service`.
- `environment="production"` vẫn giới hạn query vào production, **kể cả khi service chọn All**.

Giả sử người dùng chọn checkout và payment, biểu thức sau nội suy có thể tương đương:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service=~"checkout|payment"
    }[5m]
  )
)
~~~

`[5m]` chỉ là ví dụ một cửa sổ mà macro có thể tạo ra; **không được giả định nó luôn bằng 5 phút**. Muốn biết giá trị thực, kiểm tra truy vấn đã được Grafana nội suy ở Query inspector.

### 4.2. Tại sao dùng :regex thay cho nối chuỗi thủ công?

Giả sử service có tên `checkout.api`. Trong regex, dấu chấm có nghĩa “một ký tự bất kỳ” nếu không được escape. Để lọc đúng tên literal, cần dạng tương đương:

~~~text
checkout\.api
~~~

Định dạng `:regex` giúp Grafana escape các ký tự đặc biệt trong **giá trị được chọn bình thường** khi xây regex. Tránh tự nối tên thành chuỗi regex chưa escape.

**Ngoại lệ đáng lưu ý:** một **Custom all value** đã được nhập có thể được dùng nguyên văn mà không trải qua cùng quy tắc escape. Nếu đặt custom value `.*`, đó là một biểu thức regex có chủ đích, không phải tên literal của một service.

### 4.3. Khi biến chỉ chọn một giá trị nhưng dùng =~ có được không?

Có. Nếu nội suy thành `checkout` thì `service=~"checkout"` phù hợp với service ấy. Với Prometheus, regex label matching được áp dụng theo quy tắc so khớp nhãn của PromQL; nó không phải phép tìm chuỗi con tùy ý.

Một dashboard cho phép cả single, multi và All có thể dùng **một mẫu query nhất quán** với `=~"${service:regex}"`. Tuy nhiên, truy vấn regex có thể khác query exact match về tối ưu/ý nghĩa khi dùng wildcard; hãy đo hiệu năng khi scope lớn.

### 4.4. Nếu bỏ by (service), chuyện gì xảy ra?

~~~promql
sum(
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Truy vấn vẫn hợp lệ, nhưng trả **một tổng chung** cho các service đã chọn. Đây là đúng nếu panel có tiêu đề **“Tổng requests/s của tập service đang chọn”**. Nó **không phù hợp** nếu người dùng kỳ vọng ba đường riêng cho checkout, payment, inventory.

**Bài học:** Multi-value quyết định **tập dữ liệu lọc**, còn `by (service)` quyết định **chiều được giữ lại để so sánh**.

## 5. All: tập option values hay một regex mở rộng?

All dễ gây lỗi vì người thiết kế thường nghĩ một chữ “All” có một nghĩa duy nhất. Hãy xét hai cách triển khai.

### 5.1. All mặc định, không có Custom all value

Giả sử Query variable hiện chỉ liệt kê:

~~~text
checkout
inventory
payment
~~~

Với All mặc định, Grafana có thể tạo regex bao gồm **các option values** tương ứng, ví dụ:

~~~text
checkout|inventory|payment
~~~

Nếu một service mới `billing` đã có metrics trong backend nhưng chưa xuất hiện trong options của biến (do query lấy options bị lọc hoặc chưa refresh), All mặc định **chưa chắc bao gồm billing**.

Điều này hữu ích khi muốn “All” nghĩa là **tất cả các giá trị mà dropdown này cho phép chọn**, nhưng cần quan tâm tới refresh của query variable và các biến cha.

### 5.2. Custom all value bằng .*

Khi dùng một biến cho bộ lọc PromQL regex và đặt:

~~~text
Custom all value: .*
~~~

query `service=~"${service:regex}"` khi chọn All có thể trở thành:

~~~promql
http_requests_total{environment="production",service=~".*"}
~~~

Điều này có nghĩa là mọi giá trị service phù hợp regex trong phạm vi còn lại, **không còn giới hạn chỉ ba options ở dropdown**. Regex `.*` cũng khớp chuỗi rỗng; trong PromQL, một matcher có thể khớp chuỗi rỗng còn có thể khớp cả series **không có label đó**, tùy biểu thức và quy tắc lựa chọn series.

Nếu muốn chỉ các series có giá trị service **không rỗng**, trong một số thiết kế có thể dùng:

~~~text
Custom all value: .+
~~~

Nhưng `.+` vẫn chọn một phạm vi rộng và chỉ đúng khi nhãn service thực sự mang giá trị không rỗng. Không dùng hai lựa chọn này như cơ chế phân quyền hoặc như lời bảo đảm chất lượng instrumentation.

### 5.3. All của biến con thường chỉ nằm trong phạm vi biến cha

Ví dụ:

~~~text
environment = production
cluster     = cluster-east
namespace   = All
~~~

Nếu options của `namespace` được tính bằng query đã lọc theo environment và cluster, All mặc định thường bao gồm **các namespace được liệt kê trong cluster-east của production**.

Nếu người viết lại đặt Custom all value thành `.*` nhưng query panel không giữ bộ lọc cluster, việc chọn All có thể lấy namespace **từ cluster khác**. Đây là lỗi do **thiết kế query**, không phải do Grafana tự thay quyền.

Muốn duy trì scope, giữ các nhãn cha trong mọi query liên quan:

~~~promql
sum by (namespace) (
  rate(
    http_requests_total{
      environment="production",
      cluster=~"${cluster:regex}",
      namespace=~"${namespace:regex}"
    }[$__rate_interval]
  )
)
~~~

### 5.4. “All” không có nghĩa tổng số là đúng

Nếu All chọn nhiều service và query thực hiện `sum(...)`, tổng số yêu cầu phụ thuộc:

- Metric chỉ chứa một đại diện cho mỗi request hay nhiều bản sao?
- Query có cộng trùng các instance/replica không?
- Có lọc đúng môi trường, route, method, tenant không?
- Có dữ liệu thiếu hoặc bị downsample không?
- Các series có cùng unit và semantics không?

Một regex đúng chỉ giải quyết **phạm vi lọc**, không bảo đảm phép cộng không đếm trùng.

## 6. Định dạng nội suy các biến Multi-value

Grafana có các **advanced variable format options**. Lựa chọn nào phù hợp phụ thuộc query language, plugin và vị trí biến được sử dụng.

| Cú pháp minh họa | Ý nghĩa thường gặp | Tình huống phù hợp |
| --- | --- | --- |
| `${service:regex}` | Regex ghép các giá trị, có escape theo quy tắc | PromQL/LogQL matcher `=~` |
| `${service:pipe}` | Ghép bằng dấu `|`; không mặc nhiên cùng cơ chế escape với regex | Chỉ dùng khi định dạng đích cần pipe |
| `${service:csv}` | Danh sách tách bằng dấu phẩy | Một số truy vấn/URL cần CSV, không phải label matcher |
| `${service:text}` | Văn bản hiển thị của lựa chọn, thường kết hợp nhiều nhãn | Title/description, không phải lúc nào hợp lệ trong query |
| `${service:raw}` | Nội suy ít/không áp dụng định dạng riêng của data source | Chỉ dùng khi hiểu rõ cú pháp và rủi ro |
| `${service:queryparam}` | Biểu diễn một hoặc nhiều query parameters cho biến khi được hỗ trợ | Link muốn mang nhiều lựa chọn |

Các format options này **không phải chức năng lọc quyền** và không có cùng quy tắc escape. Để đảm bảo chính xác, xem **query đã nội suy** hoặc URL thật được tạo ra, đặc biệt với text chứa dấu chấm, dấu gạch chéo, dấu ngoặc, khoảng trắng hoặc ký tự đặc biệt.

### 6.1. Ví dụ so sánh các format

Cho hai lựa chọn:

~~~text
checkout
payment-api
~~~

Các chuỗi minh họa:

~~~text
regex: checkout|payment-api
pipe:  checkout|payment-api
csv:   checkout,payment-api
text:  checkout + payment-api
~~~

Trong ví dụ đơn giản này, regex và pipe có thể nhìn giống nhau, nhưng **không nên suy ra chúng có cùng hành vi escape**. Khi có các ký tự regex như `.`, `(`, `)` hoặc `+`, sự khác biệt có thể làm truy vấn chọn sai series.

### 6.2. Không đặt định dạng không phù hợp vào vị trí PromQL

Sai về mặt ý định khi biến có nhiều giá trị:

~~~promql
http_requests_total{service="${service:csv}"}
~~~

Nếu nội suy thành `checkout,payment`, Prometheus sẽ tìm **một service có tên chứa dấu phẩy**, không phải hai services.

Phù hợp hơn:

~~~promql
http_requests_total{service=~"${service:regex}"}
~~~

Ngay cả khi cú pháp đúng, cần xét label thật và các filter khác. Nếu một biến tên `service` được chèn vào biểu thức không đặt trong dấu nháy, cần kiểm tra cú pháp riêng của plugin thay vì sao chép ví dụ string matcher.

### 6.3. Custom all value không tự bảo đảm escape

Nếu nhập một Custom all value chứa ký tự có ý nghĩa trong cú pháp truy vấn, hãy xem nó như **một phần query do người thiết kế chủ động đưa vào**. Không sử dụng chuỗi tùy biến từ nguồn không đáng tin để tạo query hoặc URL; không coi `:raw` là một cách “sửa” lỗi nội suy khi chưa hiểu ngôn ngữ đích.

## 7. Ví dụ hoàn chỉnh: ba panel Prometheus dùng cùng biến

Giả sử dashboard có hai biến:

~~~text
environment: production hoặc staging (single-value)
service: checkout, inventory, payment (multi-value và Include All)
~~~

Các tên metric/labels là minh họa; trong hệ thống thật cần xác nhận chúng tồn tại và cùng định nghĩa.

### 7.1. Panel A — requests/s của từng service

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

- **Title:** Requests/s theo service.
- **Unit:** requests/s.
- **Legend:** `{{service}} · requests/s`.
- Khi chọn **checkout + payment**, kết quả mong muốn là một đường của mỗi service (nếu có dữ liệu).
- Khi chọn **All**, số đường có thể tăng; cần kiểm soát số series, legend và chi phí.

Nếu yêu cầu là **tổng throughput của tập service**, đổi `sum by (service)` thành `sum` và đặt tên panel đúng là **Tổng requests/s của tập đang chọn**.

### 7.2. Panel B — HTTP 5xx/s của từng service

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

- **Title:** HTTP 5xx/s theo service.
- **Unit:** requests/s của status 5xx.
- **Legend:** `{{service}} · HTTP 5xx/s`.
- Không gọi đây là “Error rate (%)” vì chưa chia cho tổng requests.

### 7.3. Panel C — HTTP 5xx rate (%) của từng service

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

- **Title:** HTTP 5xx rate (%) theo service.
- **Unit:** percent theo thang 0–100.
- Phép chia khớp từng service vì cả tử số và mẫu số được tổng hợp `by (service)`.
- Nếu mẫu số bằng 0 hoặc series lỗi không tồn tại, kết quả có thể không có giá trị có nghĩa; **không tự coi thiếu dữ liệu là 0%**.
- Với nhiều service, nên so thêm traffic để tránh đánh giá mức ảnh hưởng chỉ từ tỷ lệ lỗi trên tập mẫu quá nhỏ.

### 7.4. Ba panel phải cùng phạm vi

Một dashboard nhất quán cần:

| Thành phần | Panel A | Panel B | Panel C |
| --- | --- | --- | --- |
| Environment | Cùng lựa chọn | Cùng lựa chọn | Cùng lựa chọn |
| Service Multi-value | Cùng tập | Cùng tập | Cùng tập |
| Grouping | `service` | `service` | `service` |
| Unit | requests/s | 5xx requests/s | percent |
| Rate window | Cùng định nghĩa hoặc được giải thích | Cùng định nghĩa | Cùng định nghĩa |
| Mục đích | Lưu lượng | Tốc độ lỗi | Tỷ lệ lỗi |

Nếu một panel dùng `service="$service"` trong khi hai panel còn lại dùng `service=~"${service:regex}"`, dashboard có thể hiển thị dữ liệu nhất quán khi chọn một service nhưng bị lệch khi chọn nhiều.

## 8. Multi-value với Loki và LogQL

Loki dùng **log stream labels** trong selector, ví dụ `service_name` và `environment`. Nếu dashboard tái sử dụng biến `service` từ Prometheus, cần map nó tới tên label Loki thật.

### 8.1. Lọc logs của nhiều services

~~~logql
{environment="$environment",service_name=~"${service:regex}"} |= "timeout"
~~~

Đây là **log query** trả log lines khớp từ các streams được chọn và có chuỗi “timeout” trong nội dung. Nếu chọn checkout và payment, bộ lọc `service_name=~"..."` dự kiến chọn streams của hai service ấy.

**Chú ý:** `|= "timeout"` lọc nội dung dòng log; nó **không phải** toán tử Multi-value của Grafana. Cú pháp label regex `=~` áp dụng ở bộ chọn stream, còn phép lọc dòng log dùng một ngôn ngữ riêng.

### 8.2. Tạo metric query từ logs

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="$environment",service_name=~"${service:regex}"} |= "timeout" [5m]
  )
)
~~~

Kết quả là **số dòng log chứa timeout trong mỗi cửa sổ 5 phút theo service_name**, không phải số request timeout duy nhất hoặc error rate (%). Nếu muốn so tốc độ dòng log theo giây, cần dùng phép tính phù hợp và đổi unit.

Với All, LogQL metric query có thể mở ra rất nhiều streams; lọc bằng label được index phù hợp, giữ khoảng thời gian có chủ đích và kiểm tra chi phí. Không dùng một truy vấn rộng quét log toàn hệ thống chỉ để làm nền trang tổng quan.

### 8.3. Vì sao các service có thể xuất hiện khác nhau giữa Prometheus và Loki?

Một service có metrics nhưng không có logs phù hợp trong khoảng đã chọn, hoặc dùng nhãn stream khác. Những nguyên nhân có thể gồm:

- Loki stream dùng `app` thay vì `service_name`.
- Logs bị sampling/filter hoặc chưa ingest.
- Biến `service` lấy options từ Prometheus, chưa đại diện đúng danh sách nhãn của Loki.
- Backend Loki có tenant hoặc quyền khác.
- Một service không phát log chứa `timeout` nên query rỗng.

**Không suy ra rằng service “không có lỗi” chỉ vì không xuất hiện trong LogQL kết quả.** Dùng Explore để kiểm tra log stream thật và so với metric traffic/error.

## 9. Tempo và TraceQL: không sao chép cú pháp máy móc

Tempo giúp tìm traces/spans; thuộc tính service thường được lưu trong resource attributes, chẳng hạn `resource.service.name` theo cú pháp TraceQL.

Một ví dụ truy vấn cho **một service**:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Trong các phiên bản TraceQL hỗ trợ regex trên thuộc tính chuỗi, có thể thiết kế truy vấn nhiều service tương tự:

~~~traceql
{ resource.service.name =~ "${service:regex}" }
~~~

Nhưng **không được mặc định mọi plugin/phiên bản hỗ trợ giống Prometheus**: cần xác nhận cú pháp TraceQL, variable interpolation và cách kết quả tìm kiếm được trả về trong Explore của instance đang dùng.

### 9.1. Multi-value không biến trace search thành metric time series

Chọn All service có thể làm TraceQL tìm trên một phạm vi rộng hơn, nhưng danh sách traces kết quả chịu:

- Search limits, time range và truy vấn có thể quét nhiều dữ liệu.
- Sampling, retention và chất lượng instrument.
- Tenant, data source UID và quyền của người điều tra.

Một trace search không tự thành series requests/s hoặc error rate. Muốn metrics từ traces, cần span metrics/metrics-generator hoặc pipeline tương ứng được **cấu hình và xác minh**, rồi truy vấn backend metrics phù hợp.

### 9.2. Dùng All trong traces có luôn hợp lý?

Thông thường không nên bật All cho một cuộc điều tra cụ thể nếu cần thu hẹp một trace của checkout. Hãy dùng All để khám phá phạm vi khi có lý do, sau đó chọn service và time range phù hợp, mở trace ID thật nếu có.

Khi di chuyển từ Prometheus panel sang Tempo, nên mang theo service, environment, time range, tenant và trace ID (nếu có). Một link không có trace ID có thể chỉ mở màn hình tìm kiếm, chưa dẫn tới trace liên quan.

## 10. Biến phụ thuộc (chained variables) khi chọn nhiều và All

Giả sử dashboard lọc theo thứ bậc:

~~~text
environment
    └── cluster
          └── namespace
                └── service
~~~

Khi thay environment, các lựa chọn cluster và namespace cần thay đổi theo. Nếu cho phép Multi-value và All ở nhiều cấp, số tổ hợp và chi phí query có thể tăng rất nhanh.

### 10.1. Tại sao cần phụ thuộc?

Với môi trường production có hai cluster:

| Environment | Cluster | Namespace |
| --- | --- | --- |
| production | east | checkout |
| production | west | checkout |
| staging | test | checkout |

Nếu chọn `environment=production`, `cluster=east`, danh sách namespace lý tưởng chỉ lấy các giá trị phù hợp với tập này, thay vì cho người dùng chọn namespace chỉ có ở staging.

### 10.2. Ví dụ query cho biến con

Khi nguồn tùy chọn dựa trên Prometheus, một dạng Grafana variable query thường thấy:

~~~text
label_values(
  up{environment="$environment",cluster=~"${cluster:regex}"},
  namespace
)
~~~

Trong một số giao diện, cú pháp trên được cấu hình bằng **Query type = Label values** cùng các label filters, thay vì nhập nguyên văn `label_values(...)`. Đây **không phải PromQL raw query**. Cần xác minh parser của phiên bản Grafana đang sử dụng.

### 10.3. Lưu ý với nhiều lựa chọn ở biến cha

Nếu biến `cluster` cho phép nhiều giá trị, bộ lọc namespace ở query lấy options cũng phải dùng matcher phù hợp `cluster=~"${cluster:regex}"`; nếu dùng `cluster="$cluster"`, danh sách namespace có thể trống hoặc sai.

**Biến con phụ thuộc biến cha không tự đảm bảo query panel luôn đúng scope.** Mọi query panels vẫn phải có các bộ lọc cha cần thiết, nhất là khi Custom all value ở biến con dùng regex rộng.

### 10.4. Thứ tự refresh và dữ liệu cũ

Khi query variable có options từ backend, Grafana có thể làm mới theo cấu hình **On dashboard load** hoặc **On time range change**, và cập nhật biến phụ thuộc khi selection cha đổi. Tên/lựa chọn cụ thể tùy phiên bản.

Nếu người dùng chọn production nhưng dropdown service vẫn chứa đối tượng staging:

1. Kiểm tra query lấy service options có thật sự lọc `environment` không.
2. Kiểm tra biến con đang tham chiếu đúng tên biến cha.
3. Kiểm tra refresh, caching hoặc lựa chọn cũ không còn nằm trong options.
4. Kiểm tra metadata của metric/labels và UID data source.
5. Kiểm tra query panel có điều kiện môi trường thật không.

### 10.5. Tránh tổ hợp không có dữ liệu

Cho phép chọn cluster A + B và namespace X + Y có thể tạo tập kết hợp mà một số cặp không tồn tại. Điều đó không nhất thiết là lỗi cú pháp, nhưng có thể khiến panel thiếu series hoặc hiển thị ít nhóm hơn kỳ vọng.

Khi so sánh theo namespace ở nhiều cluster, nên giữ **cả cluster và namespace** trong `group by` nếu tên namespace có thể trùng, ví dụ `sum by (cluster, namespace)`. Nếu chỉ nhóm `by (namespace)`, các namespace cùng tên ở hai cluster có thể bị cộng gộp.

## 11. Thiết kế All để giữ dashboard có thể đọc được

Một dropdown dễ dùng không bảo đảm các panel còn dễ đọc. Khi chọn All, số series có thể tăng từ 3 lên 100 hoặc hơn.

### 11.1. Legend và tên series phải giữ chiều phân biệt

Nếu query giữ `service` và `route`:

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Legend đề xuất:

~~~text
{{service}} · {{route}} · requests/s
~~~

Chỉ dùng `{{route}}` khi nhiều service có thể làm các route giống nhau xuất hiện dưới tên trùng lặp. Khi lựa chọn có nhiều môi trường, cần giữ `environment` nếu muốn so riêng từng môi trường.

### 11.2. Không cố hiển thị mọi instance nếu mục tiêu là tổng quan

Nếu một service có hàng trăm pods và All chọn 20 services, query nhóm theo `instance` có thể trả hàng nghìn series. Nên thiết kế theo tầng:

1. Overview: tổng hợp theo service hoặc cluster, số series vừa đủ.
2. Service details: lọc xuống một service, nhóm theo route/instance.
3. Explore: truy vấn chi tiết khi sự cố đã được khoanh vùng.

Khi cần Top N, xác định rõ tiêu chí xếp hạng và thời gian. `topk` trên **range query** có thể làm tập Top N thay đổi theo mỗi thời điểm; để có xếp hạng toàn cửa sổ cần truy vấn/aggregation đúng ngữ nghĩa.

### 11.3. Tên panel phải phản ánh lựa chọn All

Tránh title cố định **“Checkout – Error rate (%)”** nếu biến `service` cho phép All và query có thể trả kết quả payment/inventory. Tên rõ nghĩa hơn:

~~~text
HTTP 5xx rate (%) theo service
~~~

Hoặc dùng biến trong title nếu Grafana nội suy đúng:

~~~text
HTTP 5xx rate (%) – $service
~~~

Với Multi-value, chuỗi thay thế có thể dài. Nên kiểm tra title ở chế độ All và khi chọn hơn 10 giá trị, tránh tạo một heading không đọc được.

## 12. Hiệu năng và cardinality khi chọn All

Chọn All có thể tăng lượng dữ liệu cần query:

| Thay đổi | Tác động tiềm năng |
| --- | --- |
| Từ một service sang 30 services | Số series sau grouping có thể tăng |
| Thêm `route`/`instance` vào `by (...)` | Số nhóm/đường có thể tăng mạnh |
| Custom all value `.*` | Bộ lọc có thể khớp rộng hơn các option values |
| Time range từ 1 giờ sang 7 ngày | Dữ liệu nguồn và thời gian đánh giá tăng |
| Dashboard auto refresh thường xuyên | Nhiều truy vấn lặp lại tới backend |
| Query variable liệt kê hàng nghìn label values | Dropdown chậm, khó chọn và tốn truy vấn |

**Không phải cứ dùng regex matcher là chậm**. Hiệu năng thực phụ thuộc label index, số series khớp, query expression, time range, backend và plugin. Điều cần đo là request, số series trả về, thời gian query và tải khi chọn All.

### 12.1. Các biện pháp giảm tải

- Giữ bộ lọc cứng cho environment/tenant phù hợp khi dashboard được thiết kế riêng.
- Giới hạn options của biến vào nhóm service hợp lệ và có trách nhiệm quản lý.
- Dùng overview theo service trước khi đi sâu theo pod/route.
- Hạn chế dùng All ở biến rất lớn như instance nếu mục tiêu không cần toàn bộ.
- Chọn time range/Max data points và refresh interval phù hợp.
- Với Loki, ưu tiên stream selector có nhãn hữu ích thay vì regex quá rộng rồi quét toàn bộ logs.
- Dùng Query inspector để đo thay vì suy luận tốc độ chỉ từ cảm giác giao diện.

### 12.2. Cardinality khác độ dài dropdown

Một dropdown có 20 service vẫn có thể lọc hàng triệu time series nếu mỗi service có nhiều route, status, instance và các nhãn động. Chi phí phụ thuộc **tập series thực** và phép tổng hợp, không chỉ số mục trong variable.

Nếu telemetry dùng request ID hoặc user ID làm metric label, chọn All có thể bộc lộ vấn đề cardinality nghiêm trọng. Cần sửa instrumentation/pipeline hoặc cách query, không dùng Multi-value như biện pháp thay thế.

## 13. All và Multi-value không phải cơ chế phân quyền

Đây là nguyên tắc bắt buộc khi thiết kế dashboard có dữ liệu production, staging hoặc nhiều tenant:

**Biến dashboard chỉ chọn điều kiện truy vấn.** Người dùng có thể đổi lựa chọn hoặc tạo URL chứa query parameters cho variables, tùy quyền và cấu hình. Đó không phải rào chắn bảo mật.

Để giới hạn dữ liệu đúng, phải kiểm soát ở các lớp:

- Quyền Grafana đối với dashboard/folder.
- Quyền sử dụng data source trong Grafana theo cấu hình.
- Backend authentication/authorization, tenant isolation và phạm vi dataset.
- Chính sách credential, token, proxy, RBAC và auditing khi áp dụng.

Một ví dụ sai lầm: dashboard chỉ hiển thị biến environment có option production, rồi giả định người xem không thể truy vấn staging. Nếu cùng credential/backend cho phép truy vấn staging thì **dropdown không thay thế phân quyền backend**.

### 13.1. URL có thể chứa lựa chọn biến

Khi chia sẻ một dashboard, query parameters có thể mang lựa chọn variables, thường với tiền tố `var-`. Một URL minh họa cho hai giá trị:

~~~text
/d/sample-uid/observability?var-service=checkout&var-service=payment&var-environment=production
~~~

Đây là URL **minh họa**, không khẳng định `sample-uid` tồn tại. Tên variable trong link phải trùng với biến dashboard đích. Một số định dạng link và cơ chế build URL cho phép dùng `${service:queryparam}` để tạo các tham số tương ứng; hãy kiểm tra **URL được xuất ra thực tế** của Grafana/phiên bản đang sử dụng.

### 13.2. Link sang dashboard khác cần giữ đúng scope

Một link từ overview khi đang chọn checkout + payment có thể đưa người dùng tới dashboard chi tiết chỉ cho phép **một service**. Trong trường hợp đó:

1. Quyết định link nên mang một service cụ thể hay giữ multi-selection.
2. Kiểm tra dashboard đích đã bật Multi-value tương thích.
3. Truyền time range, environment và các filters quan trọng theo cơ chế Grafana hỗ trợ.
4. Mở dashboard đích và xem Query inspector/tiêu đề để xác nhận scope.

**Không được giả định một link mặc định giữ mọi biến và mọi time range.** Đặc biệt, `All` của dashboard nguồn có thể có tập options khác với `All` của dashboard đích.

### 13.3. Không nhúng credential vào URL

Không đưa API key, bearer token hoặc dữ liệu nhạy cảm vào custom variable, link hoặc dashboard title. URL có thể đi vào browser history, logs và hình ảnh chia sẻ. Khi link sang Explore Loki/Tempo, dùng cơ chế đã được Grafana hỗ trợ và kiểm tra quyền độc lập.

## 14. Quy trình cấu hình thực hành trong Grafana

Tên và vị trí các nút có thể thay đổi theo phiên bản. Một luồng phù hợp:

1. Mở dashboard, chọn chế độ chỉnh sửa và vào **Variables**.
2. Tạo biến `environment` (single-value) và chọn tập môi trường phù hợp.
3. Tạo biến Query `service`, chọn data source thật; dùng loại query lấy label values hoặc phương thức tương đương để tạo options.
4. Bật **Multi-value** và **Include All option** cho `service`.
5. Để **Custom all value** trống trong lần thử đầu.
6. Chạy query variable để kiểm tra danh sách options; xác nhận loại bỏ service không liên quan nếu yêu cầu scope như vậy.
7. Trong panel Prometheus, dùng `service=~"${service:regex}"` và nhóm `by (service)` khi muốn so từng service.
8. Chọn một service, hai services rồi All; mở Query inspector để xem biểu thức nội suy và số series.
9. Với Loki, dùng label thật `service_name=~"${service:regex}"` và xác nhận logs/metric query có nghĩa.
10. Thử một biến phụ thuộc, chẳng hạn `cluster` và `namespace`; bảo đảm query lấy options và query panels đều có filter cha.
11. Nếu có Tempo, thử tìm traces theo đúng cú pháp và khả năng plugin; không coi tìm kiếm rỗng là bằng chứng không có request.
12. Kiểm tra legend, time range, dashboard links, quyền và chi phí khi chọn All.
13. **Apply/Save dashboard** rồi mở lại; kiểm tra selection và hành vi thực tế sau reload.

### 14.1. Query inspector là bằng chứng quan trọng nhất

Khi người dùng nói “chọn All mà không thấy dữ liệu”, đừng đoán theo dropdown. Xem:

| Cần kiểm tra | Dấu hiệu |
| --- | --- |
| Selection | Đang chọn một, nhiều hay All? |
| Nội suy | `${service:regex}` trở thành chuỗi gì? |
| Matcher | `service=~` hay `service=`? |
| Data source | UID/backend có đúng không? |
| Time range | Có nằm trong khoảng metric/log/trace tồn tại? |
| Variables cha | Có đang lọc environment/cluster ngoài mong đợi? |
| Response | Không có series, có lỗi query, hay có dữ liệu bị transformation ẩn? |
| Cardinality | Số series và thời gian thực thi tăng bao nhiêu khi All? |

Nếu có thể, so query đã nội suy trong Explore cùng data source và time range. Không mặc định **No data = 0**.

## 15. Những lỗi hay gặp và cách sửa

| Lỗi | Biểu hiện | Cách xử lý |
| --- | --- | --- |
| Bật Multi-value nhưng vẫn dùng `service="$service"` | Một lựa chọn chạy, hai lựa chọn rỗng | Dùng `=~"${service:regex}"` khi cần regex |
| Dùng `${service:csv}` ở label matcher exact | Backend tìm một tên chứa dấu phẩy | Chọn format regex và `=~` |
| Dùng `:pipe` cho tên chứa ký tự regex | Regex có thể khớp nhầm | Ưu tiên `:regex` và kiểm tra escape |
| Custom all value là `.*` không có bộ lọc cha | Chọn dữ liệu ngoài scope dự định | Giữ filter environment/tenant/cluster ở query |
| Nghĩ All chỉ là các options dù đã đặt custom regex | Regex có thể khớp thêm giá trị | Kiểm tra query nội suy và xóa custom nếu không cần |
| Query biến con dùng `cluster="$cluster"` khi cluster Multi-value | Options của namespace rỗng | Dùng regex matcher thích hợp |
| Query panel bỏ filter cluster nhưng options có lọc cluster | Panel trả nhiều dữ liệu hơn dropdown ngụ ý | Thêm filter cha vào tất cả query liên quan |
| Chỉ `sum(...)` khi muốn so nhiều services | Mất nhãn service, chỉ còn một đường tổng | Giữ `sum by (service)` |
| Legend chỉ có `{{route}}` khi Multi-service | Các routes cùng tên bị trùng legend | Giữ service trong grouping và legend |
| Chọn All ở biến instance có hàng nghìn giá trị | Dashboard rất chậm, tooltip khó đọc | Tổng hợp ở service/cluster, chỉ drilldown khi cần |
| Chọn All rồi quy kết “đã có dữ liệu tất cả service” | Có thể thiếu telemetry của service không tồn tại trong options | Kiểm tra inventory, options và nguồn |
| Thay query variable nhưng không refresh | Dropdown còn options cũ | Xem logic refresh/cached options và query |
| Đổi environment mà query Loki giữ production cứng | Metrics và logs không cùng phạm vi | Đối chiếu từng data source và biến |
| Copy matcher PromQL trực tiếp sang TraceQL không thử | Trace query có thể sai cú pháp/plugin | Kiểm tra TraceQL và interpolation thực |
| Nhầm No data với lỗi 0% | Che lỗi thu thập hoặc denominator 0 | Thiết kế chính sách No data độc lập |
| Gắn biến vào URL rồi tưởng đã cấp quyền | Truy vấn vẫn chịu authorization | Bảo vệ ở Grafana/backend/tenant |
| Dashboard đích không có Multi-value | Link truyền hai service nhưng chỉ một được chọn | Kiểm tra định nghĩa và URL đích |
| Kích hoạt All ở mọi biến cùng lúc | Số tổ hợp quá lớn, nặng backend | Thiết kế scope theo tầng, giới hạn danh sách |

## 16. Tình huống điều tra: lỗi tăng ở hai services

Giả sử người trực nhận alert về HTTP 5xx tổng của cụm ứng dụng. Dashboard có ba service `checkout`, `inventory`, `payment`.

### Bước 1 — Chọn một service và xác minh

Chọn `service=checkout`, `environment=production`. Kiểm tra requests/s, HTTP 5xx/s và tỷ lệ lỗi. Nếu không có dữ liệu, kiểm tra UID, metric name, labels và time range trước khi đổi lựa chọn.

### Bước 2 — Chọn nhiều service để so

Chọn `checkout` và `payment`. Query `sum by (service)` với regex matcher trả hai đường nếu cả hai có dữ liệu phù hợp. Legend phải chứa tên service, không chỉ chữ `HTTP 5xx`.

### Bước 3 — Chọn All để xem bối cảnh

Chọn All và xác nhận số service mới xuất hiện. Nếu chỉ còn đúng ba service của dropdown, điều đó phù hợp với All mặc định khi options đầy đủ. Nếu custom regex `.*` được đặt, kết quả có thể gồm cả series có nhãn khác hoặc không có label service; kiểm tra scope.

### Bước 4 — Thu hẹp theo cluster

Nếu checkout và payment chỉ lỗi tại cluster-east, đặt `cluster=cluster-east` và giữ matcher cluster trong PromQL/LogQL. Nếu dashboard không có biến cluster, mở dashboard chi tiết hoặc Explore để lọc theo nhãn cụ thể.

### Bước 5 — Điều tra logs

Mở Explore Loki với cùng service, environment và time range:

~~~logql
{environment="production",service_name=~"checkout|payment"} |= "error"
~~~

Query cụ thể chỉ để minh họa; kiểm tra nhãn stream và log message thật. Nếu hai service đều phát log lỗi, cần đối chiếu số request và lỗi nghiệp vụ; số log lines không đồng nghĩa số request lỗi.

### Bước 6 — Mở traces

Tìm trace ID từ logs/exemplars nếu có, mở Tempo để xem spans và dependency. Nếu trace không tồn tại do sampling/retention, ghi nhận là chưa có trace bằng chứng; không suy ra request chưa từng xảy ra.

### Bước 7 — Kết luận giới hạn

Một kết luận chặt chẽ: *“Trong dữ liệu production đã truy vấn, checkout và payment đều có HTTP 5xx tăng tại khoảng X; cần kiểm tra các traces và dependency chung trước khi xác định nguyên nhân.”* Không kết luận All đã bao quát tất cả service của tổ chức nếu chưa xác minh options và backend scope.

## 17. Bài thực hành

### Phần A — Single, Multi và All

1. Tạo biến Query `service` có ba option checkout/inventory/payment từ data source có dữ liệu.
2. Bật Multi-value và Include All, để trống Custom all value.
3. Viết panel PromQL requests/s theo `sum by (service)` với `${service:regex}`.
4. Chạy lần lượt một lựa chọn, hai lựa chọn và All; ghi query nội suy, số series và legend.
5. Đổi sang `sum(...)` (không `by`) và giải thích vì sao nhiều service trở thành một đường tổng.
6. Đổi lại để panel so được từng service.

### Phần B — Custom all value và ký tự đặc biệt

7. Thêm vào môi trường lab một lựa chọn tên có dấu chấm hoặc ký tự đặc biệt nếu dữ liệu có sẵn; kiểm tra `:regex` có escape như mong đợi.
8. Đặt Custom all value `.*` để thử trong phạm vi được phép; so nội suy và số series với All mặc định.
9. Kiểm tra có series thiếu label service hoặc service mới ngoài options hay không.
10. Khôi phục cấu hình an toàn sau thử nghiệm; ghi chú vì sao custom regex rộng không phù hợp với dashboard chung nếu không có filter cha.

### Phần C — Biến phụ thuộc

11. Tạo biến `cluster` và `namespace` nếu telemetry có labels liên quan.
12. Bật Multi-value cho cluster, cho phép chọn hai clusters.
13. Sửa query options của namespace để dùng `cluster=~"${cluster:regex}"`.
14. Thử All ở namespace và kiểm tra query panel vẫn lọc cluster thật.
15. Thử hai namespace cùng tên ở hai clusters, giải thích tác dụng của `sum by (cluster, namespace)`.

### Phần D — Logs, traces và link

16. Dùng Loki log query với `service_name=~"${service:regex}"`; kiểm tra kết quả trên một và nhiều services.
17. Đối chiếu truy vấn log lines với LogQL metric query đếm dòng; không gọi log count là request count.
18. Nếu Tempo có dữ liệu và plugin hỗ trợ, thử TraceQL tìm nhiều service và ghi kết quả kiểm chứng cú pháp.
19. Tạo link sang dashboard chi tiết, kiểm tra Multi-value của đích và time range được truyền đúng.
20. Mở dashboard bằng quyền Viewer; xác nhận quyền truy cập dữ liệu không phụ thuộc vào chữ All.

### Bảng nghiệm thu

| Trường hợp | Mong đợi | Ghi nhận |
| --- | --- | --- |
| Một service | Chỉ kết quả service được chọn | PASS / FAIL / NOT TESTED |
| Hai services | Đúng hai nhóm khi có dữ liệu | PASS / FAIL / NOT TESTED |
| All mặc định | Kết quả khớp tập options hiện tại và filter cha | PASS / FAIL / NOT TESTED |
| Custom All `.*` | Hiểu rõ khác biệt phạm vi và số series | PASS / FAIL / NOT TESTED |
| Service có ký tự regex | Không khớp nhầm tên khác | PASS / FAIL / NOT TESTED |
| Biến phụ thuộc | Không rò scope sang cluster/environment khác | PASS / FAIL / NOT TESTED |
| Loki | Regex chọn đúng streams/service labels | PASS / FAIL / NOT TESTED |
| Tempo | TraceQL và interpolation được xác minh hoặc ghi chưa thử | PASS / FAIL / NOT TESTED |
| Link & permission | Đúng biến, time range, dashboard đích và quyền | PASS / FAIL / NOT TESTED |
| Hiệu năng | Thời gian query và số series được kiểm tra khi All | PASS / FAIL / NOT TESTED |

**Tiêu chí đạt:** Người học tạo được một panel hoạt động với single/multi/All, giải thích được query nội suy và giới hạn All, giữ labels để so các groups, xác định trường hợp No data đúng nghĩa và kiểm chứng được scope qua nhiều data sources.

## 18. Checklist trước khi chia sẻ dashboard

- [ ] Tên biến rõ ràng; labels được lọc đúng nguồn dữ liệu và scope.
- [ ] Multi-value được bật khi người dùng thật sự cần so nhiều đối tượng.
- [ ] Include All chỉ bật khi panel có ý nghĩa và có khả năng chịu tải với tập nhiều giá trị.
- [ ] Custom all value để trống hoặc được tài liệu hóa, không vô tình dùng regex quá rộng.
- [ ] PromQL/LogQL sử dụng đúng `=~` và định dạng `:regex` khi chọn nhiều values.
- [ ] Truy vấn không trộn `=` với chuỗi multi-values ở cùng một filter.
- [ ] Các variables cha và con đều lọc đúng khi chọn Multi và All.
- [ ] `sum by (...)` giữ đủ nhãn để không cộng nhầm các nhóm cần so.
- [ ] Panel title, legend và unit phản ánh đúng khi chọn All.
- [ ] Dashboard không quá nhiều series/không quét log rộng ngoài nhu cầu.
- [ ] Query inspector xác nhận biểu thức nội suy, UID, time range và dữ liệu thực tế.
- [ ] Null/No data/query error không bị hiểu là 0 lỗi hoặc 0% lỗi.
- [ ] Link sang dashboard/Explore giữ biến, time range và tenant khi cần.
- [ ] Tài khoản Viewer có quyền đúng theo cấu hình Grafana/backend; variable không dùng thay phân quyền.
- [ ] Đã Save dashboard và thử lại sau reload với single, multi và All.

## 19. Ghi nhớ

**Multi-value cho phép chọn một tập giá trị; All cho phép chọn tập giá trị được cấu hình là All.** Cả hai đều phải được hiểu cùng với **query interpolation**, bộ lọc cha, dữ liệu nguồn và quyền backend. Trong PromQL/LogQL, cách thông dụng để lọc nhiều label values là `=~"${service:regex}"`; một matcher exact `=` không tự hiểu một danh sách là nhiều đối tượng.

Khi muốn **so nhiều service**, hãy giữ nhãn trong phép tổng hợp; khi muốn **tổng của các service**, hãy đặt tên panel đúng với phép gộp. All mặc định dựa vào options có thể khác Custom all value như `.*`; vì thế phải kiểm chứng request thực tế, cardinality, time range và scope trên Query inspector. Hãy thiết kế overview dễ đọc, dùng Explore để điều tra sâu, bảo vệ dữ liệu bằng quyền Grafana/backend và không bao giờ coi một dropdown All là bằng chứng rằng hệ thống đã quan sát hoặc được phép truy cập mọi dịch vụ.
