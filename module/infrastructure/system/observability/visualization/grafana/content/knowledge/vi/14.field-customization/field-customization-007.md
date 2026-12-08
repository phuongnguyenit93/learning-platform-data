# Dùng override theo truy vấn hoặc đặc điểm giá trị

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **field overrides** trong Grafana và phân biệt chúng với **Standard options**, **query**, **transformations**, **Value mappings**, **Thresholds** và **alert rules**.
- Chọn đúng **matcher** để áp dụng override theo **Query Ref ID**, tên trường, tên khớp regex, kiểu dữ liệu hoặc đặc điểm giá trị nếu phiên bản hỗ trợ.
- Cấu hình unit, decimals, Display name, màu sắc, trục, thresholds, value mappings và data links cho những trường cần tùy biến mà không ảnh hưởng các trường khác.
- Phân biệt **đặt kiểu hiển thị cho một trường** với **đổi phép tính hoặc lọc dữ liệu thật**; tránh nhầm tỷ lệ 0–1 với tỷ lệ 0–100, hoặc số lỗi với tốc độ lỗi.
- Kiểm tra phạm vi áp dụng và thứ tự overrides khi một field khớp nhiều quy tắc; xử lý các tình huống transformations đổi tên hoặc thay cấu trúc fields.
- Sử dụng overrides để trình bày kết quả từ Prometheus, Loki hoặc nguồn tương thích, rồi mở Explore và traces trong Tempo khi cần điều tra.

## 1. Vì sao cần override trong một panel?

Một panel Grafana có thể nhận nhiều **data fields** từ một hoặc nhiều query. Các field không nhất thiết có cùng ý nghĩa hoặc đơn vị:

| Field minh họa | Ý nghĩa | Unit thích hợp |
| --- | --- | --- |
| `checkout_requests_per_second` | Tốc độ request | requests/s |
| `checkout_http_5xx_percent` | Phần trăm HTTP 5xx trên tổng requests | percent (0–100) |
| `checkout_p95_latency_seconds` | Ước lượng độ trễ p95 | seconds |
| `scrape_status` | Mã trạng thái scrape 0/1 | Nhãn trạng thái đã xác minh |
| `trace_id` | Định danh trace liên quan | Chuỗi, không phải số đo |

Nếu sử dụng cùng một **unit**, **số chữ số thập phân** và **màu** cho tất cả, panel có thể dẫn tới cách đọc sai. Ví dụ, phần trăm `2.5` lại được hiển thị là `2.5 requests/s` hoặc một trace ID bị định dạng như số.

**Field override** là cách áp dụng một hay nhiều **thuộc tính trình bày riêng** cho tập field mà người thiết kế chọn bằng điều kiện khớp (*matcher*). Nhờ đó:

- Field tốc độ yêu cầu có thể có unit requests/s.
- Field tỷ lệ lỗi có thể có unit %, màu và thresholds khác.
- Cột trạng thái 0/1 có thể hiển thị thành “Scrape thành công”/“Scrape thất bại”.
- Cột trace ID có thể trở thành liên kết mở Tempo, nếu dữ liệu và quyền cho phép.

> **Nguyên tắc:** Override thay đổi **cách thể hiện kết quả**, không tự thay đổi PromQL/LogQL, không thu thập thêm telemetry, không sửa giá trị số ở backend và không tự tạo alert rule.

## 2. Standard options, override và dữ liệu thật nằm ở các lớp khác nhau

Các cấu hình field trong một visualization có thể được hiểu theo luồng:

~~~mermaid
flowchart TD
    A["Prometheus / Loki / data source tương thích"] --> B["Query A, B, C... theo Ref ID"]
    B --> C["Data frames: fields + labels + values"]
    C --> D["Transformations nếu được cấu hình"]
    D --> E["Standard options mặc định cho fields"]
    E --> F["Field overrides theo matchers"]
    F --> G["Visualization: Stat / Table / Time series..."]
    G --> H["Người trực xem, so sánh và drilldown"]
~~~

Sơ đồ diễn đạt **nguyên tắc thiết kế**, không cam kết mọi phiên bản Grafana thực thi từng thao tác theo đúng thứ tự nội bộ trên sơ đồ.

| Công cụ | Tác động chủ yếu | Ví dụ |
| --- | --- | --- |
| **Query (PromQL/LogQL...)** | Chọn dữ liệu và thực hiện phép tính ở backend | `rate` của counter, nhóm theo route |
| **Transformations** | Biến đổi dữ liệu đã trả về trong panel | Join theo service, Rename fields, Reduce |
| **Standard options** | Thiết lập mặc định cho các trường trong panel | Unit, decimals hoặc display name mặc định |
| **Field overrides** | Thiết lập riêng cho fields **khớp matcher** | Chỉ Query B dùng unit percent |
| **Value mappings** | Hiển thị giá trị rời rạc/dải giá trị bằng text và màu | `up=0` hiện “Scrape thất bại” |
| **Thresholds** | Quy ước vùng/mốc màu theo số | Tỷ lệ lỗi cao hơn 5% là màu cảnh báo |
| **Alert rules** | Đánh giá điều kiện theo lịch và gửi trạng thái/thông báo | Alert khi lỗi vượt ngưỡng đủ lâu |

**Standard options là nền; overrides là ngoại lệ có chủ đích.** Nếu tất cả fields cùng đơn vị và cách trình bày, không nhất thiết phải tạo override. Nhưng khi dữ liệu khác ý nghĩa, cố gắng giải quyết bằng một cấu hình chung thường gây sai lệch.

### 2.1. Query Ref ID không phải data source UID

Một panel có thể chứa:

~~~text
Data source UID = metrics-prod
Query Ref ID A  = requests/s
Query Ref ID B  = HTTP 5xx (%)
Query Ref ID C  = p95 latency
~~~

`metrics-prod` xác định **kết nối Grafana tới backend**, còn `A`, `B`, `C` định danh **truy vấn trong panel**. Matcher “Fields returned by query” (khi có) thường dùng **Query Ref ID**, không dùng UID của data source.

**Một query có thể trả nhiều series.** Nếu Query A nhóm theo `route` và trả 20 series, override theo Query A có thể áp dụng trên cả 20 fields kết quả liên quan, không chỉ một đường.

## 3. Các cách chọn field để áp dụng override

Trong **Overrides**, khi thêm override rule, Grafana cung cấp các lựa chọn matchers. Những tên sau thường gặp ở các phiên bản có hỗ trợ; chi tiết UI và matcher khả dụng có thể khác theo phiên bản hoặc loại visualization.

| Matcher | Chọn dựa trên | Khi nào hữu ích | Điều cần cảnh giác |
| --- | --- | --- | --- |
| **Fields with name** | Tên field cụ thể | Một cột `http_5xx_percent` duy nhất | Tên có thể thay đổi sau query/transform |
| **Fields with name matching regex** | Quy luật trong tên field | Các fields có tiền tố `latency_` | Regex quá rộng có thể match nhầm |
| **Fields with type** | Kiểu number, string, time... | Tất cả trường numeric cùng định dạng nền | Numeric có thể mang nhiều đơn vị khác nhau |
| **Fields returned by query** | Query Ref ID `A`/`B` | Query A throughput, B tỷ lệ lỗi | Một query có thể trả nhiều fields có ý nghĩa khác nhau |
| **Fields with values** (nếu có) | Đặc điểm giá trị/reducer/điều kiện mà editor hỗ trợ | Chọn những fields thỏa tiêu chí dữ liệu | Tập fields được chọn có thể thay đổi theo time range và dữ liệu |

Không phải mọi phiên bản đều có tất cả các mục với cùng tên. Hãy kiểm tra **matcher thực tế đang có trong editor**, thay vì dựa vào vị trí menu hoặc tên từ một hướng dẫn của phiên bản khác.

### 3.1. Match theo tên field cụ thể

Ví dụ Table sau transformation có các cột:

~~~text
service | requests_per_second | error_rate_percent | trace_id
~~~

Nếu chỉ `error_rate_percent` cần unit phần trăm, dùng **Fields with name** và chọn chính xác cột ấy. Tên matcher phải phù hợp với field name đang hiển thị ở giai đoạn cấu hình; có thể cần kiểm tra metadata field thực trong Query inspector hoặc bảng kết quả.

Đây là lựa chọn tốt khi **schema ổn định** và một field có ý nghĩa rõ ràng.

### 3.2. Match theo regex của tên field

Giả sử truy vấn trả:

~~~text
latency_p50_seconds
latency_p95_seconds
latency_p99_seconds
requests_per_second
~~~

Một regex có chủ đích:

~~~regex
^latency_p(50|95|99)_seconds$
~~~

chọn ba trường latency, không chọn tốc độ requests. Khi đó có thể đặt cùng một unit seconds cho cả nhóm.

**Lưu ý:** Regex ở matcher này được áp dụng trên **tên field**, không phải nội dung mọi dòng log hoặc giá trị metric. Nó không tương đương `=~` trong PromQL hay `|~` trong LogQL.

Tránh regex quá rộng như `.*` nếu panel có nhiều đơn vị. Nếu pipeline đổi tên field, regex có thể ngừng khớp hoặc khớp nhầm.

### 3.3. Match theo kiểu dữ liệu

Một Table có thể có ba loại fields:

| Field | Kiểu điển hình | Cách trình bày |
| --- | --- | --- |
| time | Time | Ngày/giờ theo cấu hình Grafana |
| service | String | Văn bản |
| latency_ms | Number | milliseconds |
| error_percent | Number | percentage |

Matcher **Fields with type: Number** tiện cho một thuộc tính chung như decimals hoặc cơ chế hiển thị số, nhưng **không nên dùng để đặt cùng unit cho mọi cột số** vì milliseconds và percentage không thể hiểu chung.

Kiểu dữ liệu được cung cấp bởi data frame của Grafana; cột chuỗi chỉ chứa chữ số không tự có cùng ý nghĩa với numeric field. Kiểm tra kiểu thực sau transformations.

### 3.4. Match theo Query Ref ID

Ví dụ:

- Query **A** sinh throughput, unit requests/s.
- Query **B** sinh tỷ lệ lỗi, unit percent (0–100).
- Query **C** sinh p95 latency, unit seconds.

Nếu panel giữ được nguồn query tương ứng trong kết quả, matcher theo Query Ref ID giúp đặt đơn vị cho **toàn bộ fields trả về từ từng query**. Cách này rất hữu ích khi tên series biến đổi theo service/route nhưng **ý nghĩa phép đo của query không đổi**.

Tuy nhiên, nếu Query A vừa trả giá trị số vừa trả thêm trường string hoặc có nhiều trường khác đơn vị, override theo A có thể quá rộng. Khi đó dùng matcher theo field name/type hoặc cấu trúc query phù hợp hơn.

### 3.5. Match theo đặc điểm giá trị: dùng có kiểm chứng

Một số phiên bản cung cấp **Fields with values** hoặc điều kiện chọn field dựa trên giá trị/tính toán được editor hỗ trợ. Ví dụ, một dashboard nhiều chuỗi có thể muốn nhấn mạnh các trường **đang có giá trị lớn**.

Nếu sử dụng matcher này:

1. Đọc rõ editor sử dụng **giá trị nào**: Last, Max, Min hoặc reducer/điều kiện nào đang thực sự được cung cấp.
2. Kiểm tra tiêu chí hoạt động trên **field/series** hay điểm dữ liệu riêng lẻ; không được mặc định rằng từng điểm vượt ngưỡng sẽ tự đổi style.
3. Thử time ranges và variables khác nhau, vì **field nào khớp** có thể thay đổi khi dữ liệu mới đến.
4. Ghi rõ ý nghĩa của mốc ngưỡng và đơn vị.

Nếu mục tiêu là **màu sắc thay đổi theo giá trị của từng ô hoặc trạng thái**, thông thường cần xem **Thresholds/Value mappings** và khả năng của visualization, không nhất thiết dùng matcher “Fields with values”.

## 4. Tình huống gốc: hai truy vấn trong cùng panel checkout

Giả sử Prometheus có counter `http_requests_total`, nhãn `service`, `environment`, `status`. Đội vận hành muốn xem throughput và tỷ lệ HTTP 5xx của checkout production.

### 4.1. Query A — tốc độ request

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[$__rate_interval]
  )
)
~~~

Kết quả có đơn vị **requests/second**. Một giá trị `120` có nghĩa khoảng 120 requests/s theo cửa sổ được dùng trong `rate`.

### 4.2. Query B — tỷ lệ HTTP 5xx theo phần trăm

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[$__rate_interval]
  )
)
~~~

Kết quả được nhân 100 nên dùng **thang phần trăm 0–100**. Một giá trị `2.5` tương ứng **2,5%**, không phải `0,025%` và cũng không phải 2,5 lỗi/s.

**Cẩn trọng:** Khi mẫu số bằng 0 hoặc series lỗi bị vắng mặt, biểu thức có thể không tạo được một tỷ lệ có nghĩa. Override unit percent **không chữa** kết quả NaN, missing series hoặc lỗi quy tắc tính SLI.

### 4.3. Thiết lập overrides theo Query Ref ID

Một cấu hình minh họa:

| Rule | Matcher | Thuộc tính override | Giá trị |
| --- | --- | --- | --- |
| Override 1 | Fields returned by query **A** | Unit | requests/sec |
| Override 1 | Fields returned by query **A** | Decimals | 1 |
| Override 2 | Fields returned by query **B** | Unit | percent (0–100) |
| Override 2 | Fields returned by query **B** | Decimals | 2 |
| Override 2 | Fields returned by query **B** | Thresholds | Mức độ lỗi do đội thống nhất |

Trong nhiều trường hợp nên **tách A và B thành hai panel** vì throughput và tỷ lệ lỗi có đơn vị khác nhau. Ví dụ trên dùng chung một panel để minh họa tính năng overrides; nếu bắt buộc vẽ chung, cần cấu hình trục/legend rõ ràng và không so trị số tuyệt đối của hai đơn vị như thể chúng cùng thang đo.

### 4.4. Hai lỗi dễ gặp

**Lỗi 1:** Đặt Unit = percent trong Standard options, sau đó chỉ override Query A thành requests/s. Nếu query B có các fields khác không mong đợi, chúng vẫn bị mặc định là phần trăm. Nên chọn default chỉ khi nó hợp lý với **đa số fields**, rồi override ngoại lệ.

**Lỗi 2:** Đặt mọi field tên `checkout` cùng một unit. A và B đều có label `service="checkout"` nên legend có thể trùng nhau, dù phép đo khác. Nếu matcher chỉ theo tên series, rule có thể áp dụng sai. Matcher theo Query Ref ID thường rõ hơn trong tình huống này, kèm legend tách `checkout · requests/s` và `checkout · HTTP 5xx (%)`.

## 5. Các thuộc tính thường cần override

Tùy visualization/phiên bản, Field overrides có thể hỗ trợ những nhóm thuộc tính sau. Không phải mọi thuộc tính đều có tác dụng trên mọi kiểu panel.

| Thuộc tính | Tác dụng | Ví dụ |
| --- | --- | --- |
| **Unit** | Cách diễn đạt đơn vị giá trị | seconds, milliseconds, bytes, requests/sec, percent |
| **Decimals** | Số chữ số thập phân hiển thị | 2 chữ số cho tỷ lệ lỗi |
| **Display name** | Tên dễ đọc của field | “HTTP 5xx (%)” |
| **Color** | Màu của series hoặc field | Tô nổi p95 hoặc 5xx |
| **Thresholds** | Mốc/vùng giá trị biểu diễn bằng màu | 1%, 5% với định nghĩa phù hợp |
| **Value mappings** | Chuyển số/chuỗi thành nhãn trạng thái | `0 → Failed`, `1 → Passed` nếu metric có ngữ nghĩa này |
| **Min / Max** | Giới hạn hiển thị của trục/gauge khi hỗ trợ | 0–100 cho tỷ lệ phần trăm |
| **Axis placement / scale** | Điều chỉnh trục ở Time series | Trục trái cho requests/s, phải cho % nếu bất khả kháng |
| **Line / fill / points / stacking** | Chỉnh kiểu biểu diễn từng series khi hỗ trợ | Làm đường lỗi nổi bật hơn |
| **Hide in area / series visibility** | Ẩn hoặc hiện field ở legend/tooltip/visualization | Giảm nhiễu trong vùng so sánh |
| **Data links** | Liên kết từ giá trị/field tới trang điều tra | Mở Loki hoặc Tempo từ trace ID |

### 5.1. Units chỉ đổi cách hiển thị, không phải định nghĩa phép đo

Nếu query trả `0.025` với ý nghĩa 2,5% dưới dạng **tỷ phần 0–1**, cần chọn unit phù hợp với tỷ phần. Nếu query trả `2.5` trên thang **phần trăm 0–100**, chọn unit percent theo thang tương ứng.

Chỉ đổi Unit sang percent **không biến** tổng lỗi thành tỷ lệ lỗi. Muốn có tỷ lệ phải tính **numerator/denominator** đúng phạm vi, thời gian và xử lý mẫu số 0.

Với latency, query tính `http_request_duration_seconds` thì dữ liệu mang đơn vị **giây**. Nếu Grafana tự chuyển khi hiển thị milliseconds, tránh nhân 1.000 trong query rồi vẫn khai báo nguồn là giây. Kiểm tra tooltip, legend và trục số sau override.

### 5.2. Display name: không làm mất danh tính chuỗi

Ví dụ một query Prometheus trả nhiều routes. Override với Display name cố định `Checkout 5xx` có thể khiến **mọi series trùng tên**.

Khi metadata labels được giữ trong field, Grafana hỗ trợ các biến nội suy Display name ở những nơi phù hợp, ví dụ:

~~~text
${__field.name}
${__field.labels.service}
${__field.labels.route}
~~~

Cách sử dụng chính xác phụ thuộc data frame và phiên bản. Với Prometheus, legend format `{{service}} · {{route}}` ở query editor cũng là một cách đặt tên theo nhãn.

Nếu sau phép `sum by (service)` không còn nhãn route, không thể dùng `{{route}}` để hiển thị route đúng. **Override không khôi phục nhãn đã bị query tổng hợp mất.**

### 5.3. Colors và kiểu đường

Có thể tô cố định một series quan trọng hoặc dùng palette theo tên để ổn định màu qua nhiều lần xem. Tuy nhiên:

- Màu cố định không chứng minh mức độ nghiêm trọng.
- Không dùng chỉ màu để phân biệt các series khi legend không rõ.
- Một đường màu đỏ không tự là một **alert**.
- Stacking các giá trị có quan hệ bao hàm (all requests và 5xx requests) có thể **đếm trùng**.
- Line width, fill opacity hoặc points là thiết lập **trình bày**, không thay độ phân giải gốc của metric.

## 6. Override theo đặc điểm giá trị: tách ba mục đích

Trong thực hành thường có ba yêu cầu đều được mô tả là “đổi màu theo giá trị” nhưng chúng khác nhau:

| Mục tiêu | Công cụ nên xem trước | Lý do |
| --- | --- | --- |
| **Chọn fields** vì thống kê của field đạt điều kiện | Matcher **Fields with values** nếu phiên bản hỗ trợ | Chọn cả field/series theo dữ liệu hoặc phép reducer |
| **Tô màu giá trị** khi đi qua các ngưỡng | **Thresholds** trong field config/override | Mốc số điều khiển màu của visualization phù hợp |
| **Đổi giá trị thành nhãn trạng thái** | **Value mappings** (Value/Range/Regex/Special) | Biến 0/1/2 hoặc dải số thành text/màu đọc được |

Ví dụ: field `error_rate_percent` có dữ liệu `0.5`, `2.0`, `6.0` ở ba thời điểm. Nếu muốn tô đỏ giá trị `6.0` và giữ màu bình thường ở `0.5`, ta cần xem **Thresholds và cách visualization áp dụng màu lên từng điểm/ô**. Một matcher chọn field theo `Max > 5` (nếu được hỗ trợ) có thể chọn **toàn bộ field**, không có nghĩa chỉ điểm `6.0` được tô đỏ.

### 6.1. Dùng thresholds đúng thang đo

Giả sử query B từ mục 4 có tỷ lệ lỗi thang 0–100. Đội vận hành thống nhất **ngưỡng minh họa**:

~~~text
Dưới 1%       → Trong mức kỳ vọng
Từ 1% đến <5% → Cần chú ý
Từ 5% trở lên → Tác động cao
~~~

Nếu dùng thresholds, các ngưỡng số tương ứng là 1 và 5 trên **thang 0–100**. Nếu query là tỷ phần 0–1 thì ngưỡng tương ứng phải là 0.01 và 0.05. Không áp chung hai bộ ngưỡng.

Trong panel Stat, calculation **Last** hoặc **Last (not null)** chọn giá trị nào để hiển thị cũng ảnh hưởng trạng thái màu. Last (not null) có thể giữ giá trị cũ khi telemetry vừa mất; cần giám sát **độ tươi dữ liệu** và No data riêng.

### 6.2. Value mappings theo field, không theo mọi giá trị trong bảng

Ví dụ một Table có:

| instance | scrape_status | requests_per_second |
| --- | ---: | ---: |
| api-1 | 1 | 140.2 |
| api-2 | 0 | 0.0 |
| api-3 | 1 | 98.7 |

Với Prometheus `up`, `1` là scrape thành công và `0` là scrape thất bại. Có thể dùng override **Fields with name: scrape_status** và áp dụng Value mappings:

~~~text
1 → "Scrape thành công" (màu theo quy ước)
0 → "Scrape thất bại"   (màu theo quy ước)
~~~

**Không áp mapping này cho `requests_per_second`.** Số `0.0` ở cột requests/s có thể là không có requests được quan sát, không phải scrape thất bại.

Nếu query không trả series cho api-2, mapping Null cũng **không tự tạo lại hàng api-2**. Phải phân biệt có một field null với hoàn toàn không có dòng dữ liệu.

### 6.3. Regex matcher và Regex value mapping khác nhau

Ví dụ có hai điều kiện:

- Field matcher regex `^latency_.*`: chọn **tên fields** latency để đặt unit milliseconds.
- Value mapping Regex `^ERR_.*`: chuyển **giá trị chuỗi** ERR_TIMEOUT hoặc ERR_DB thành “Lỗi ứng dụng” khi visualization hỗ trợ.

Hai quy tắc cùng dùng regular expressions nhưng hoạt động trên **hai đối tượng khác nhau**. Không dùng field name regex để lọc nội dung từng dòng log hoặc thay thế LogQL `|~`.

## 7. Thứ tự và phạm vi tác dụng của nhiều overrides

Một field có thể khớp đồng thời nhiều matcher, ví dụ:

1. Mặc định numeric fields dùng 2 chữ số thập phân.
2. Rule theo query B đặt unit percent (0–100).
3. Rule regex tên `.*error.*` đặt màu đỏ.
4. Rule riêng field `checkout_http_5xx_percent` đặt Display name “HTTP 5xx (%)”.

Khi có nhiều rules cùng đặt **một thuộc tính** như Color hoặc Unit, kết quả phụ thuộc cách Grafana áp dụng các overrides và thứ tự/cấu hình rule ở phiên bản đó. Trong các thiết lập thông thường, thứ tự các override có thể quyết định lựa chọn cuối cùng khi trùng thuộc tính, nhưng **không nên dựa vào lời đoán**: hãy kiểm chứng trực tiếp trên field đầu ra.

### 7.1. Nguyên tắc tránh xung đột

- Đặt **Standard options** cho thứ thực sự chung.
- Tạo **ít rules nhất** để truyền đạt đúng ý nghĩa.
- Ưu tiên matcher theo **Query Ref ID** cho những queries có đơn vị/ý nghĩa ổn định.
- Ưu tiên matcher theo **field name** cho cột đặc thù trong Table.
- Dùng regex hẹp, có neo đầu/cuối khi hợp lý.
- Tránh rules theo giá trị dễ thay đổi nếu mục tiêu phải giữ style nhất quán giữa các time ranges.
- Khi phải có nhiều rules chồng lấn, kiểm tra kết quả sau từng rule và ghi rõ quy ước.

### 7.2. Ví dụ xung đột dễ gây nhầm

Một override đặt **all numeric fields → bytes**, còn override khác đặt Query B → percent. Nếu thứ tự khiến percent bị ghi đè thành bytes, panel có thể hiển thị `2.5 B` thay vì `2.5%`.

Cách tốt hơn: **không đặt bytes cho mọi numeric fields** nếu panel chứa nhiều đơn vị. Đặt bytes chỉ cho nhóm fields mang ý nghĩa kích thước, rồi chọn percent cho Query B.

### 7.3. Khi đổi Ref ID hoặc đổi query

Nếu Query B được đổi Ref ID thành D, rule match “Fields returned by query B” có thể không còn áp dụng. Hãy kiểm tra lại overrides khi:

- Thêm hoặc xóa queries.
- Đổi Ref ID.
- Chuyển một query sang expression/transformations.
- Thay data source plugin hoặc query format.
- Sao chép panel sang dashboard khác.

**Ref ID là cấu trúc của panel**, không phải định danh nghiệp vụ tồn tại vĩnh viễn ở backend.

## 8. Query, transformations và overrides: điểm thường phát sinh lỗi

### 8.1. Sau transformation, tên và số fields có thể khác

Giả sử Query A và B trả:

~~~text
Query A: {service="checkout"} 120 requests/s
Query B: {service="checkout"} 2.5 percent
~~~

Một transformation **Join by field** hoặc **Labels to fields** có thể cho ra Table:

| service | Value #A | Value #B |
| --- | ---: | ---: |
| checkout | 120 | 2.5 |

Tên field thực tế phụ thuộc plugin, format và transformation. Nếu bạn đã match theo tên `Value` trước khi chuyển đổi, matcher có thể không còn khớp các cột `Value #A` và `Value #B`.

**Quy trình kiểm tra:** chạy query → xem Query inspector/data frame → áp transformation → kiểm tra tên/kiểu fields cuối → cấu hình override đúng đối tượng → kiểm chứng ô/đường được render.

### 8.2. Query matcher có thể không còn đủ chi tiết

Trong panel đã join, nguồn query của từng field có thể được giữ, thay đổi hoặc trở nên khó xác định qua các transformations tùy cấu trúc dữ liệu. Nếu matcher theo Ref ID cho kết quả bất ngờ, dùng field name matcher rõ ràng sau transformation; đừng mặc định mọi field sau join vẫn giữ tham chiếu A/B một cách dễ dự đoán.

### 8.3. Display name không sửa được phép join sai

Nếu Query A nhóm theo `service` còn Query B nhóm theo `service, route`, việc ghép chỉ theo service có thể nhân dòng hoặc gắn nhầm 5xx của route. Đổi tên cột thành “HTTP 5xx (%)” không làm phép tính trở nên đúng.

Kiểm tra **khóa join, độ hạt thời gian, service/environment/tenant và đơn vị** trước khi chỉnh phần trình bày.

### 8.4. Transformations có thể làm mất labels

PromQL:

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[$__rate_interval]
  )
)
~~~

giữ nhãn service và route. Nhưng nếu transformation chỉ giữ một field Value và bỏ metadata, Display name `${__field.labels.route}` có thể không nội suy như mong đợi. Hãy kiểm tra field labels và tên thực tế ở kết quả cuối.

## 9. Trình bày nhiều đơn vị trên Time series

Trong một Time series có throughput, phần trăm lỗi và latency, người trực rất dễ so sánh **chiều cao** của những đường không cùng đơn vị rồi rút ra kết luận sai.

### 9.1. Ưu tiên tách panel khi câu hỏi khác nhau

Thiết kế thường dễ đọc hơn:

| Panel | Query | Unit |
| --- | --- | --- |
| Checkout – Requests/s | A | requests/s |
| Checkout – HTTP 5xx rate (%) | B | percent (0–100) |
| Checkout – p95 latency (ms) | C | milliseconds với chuyển đổi đúng |

Người trực có thể so xu hướng theo **cùng trục thời gian** giữa các panel mà không đánh đồng trị số của các phép đo.

### 9.2. Nếu phải dùng cùng một panel

Trong những phiên bản Time series hỗ trợ field overrides cho trục:

1. Đặt unit riêng cho A và B.
2. Chỉ định trục thích hợp cho từng loại (ví dụ requests/s ở trái, % ở phải).
3. Hiển thị tên trục và legend rõ để phân biệt.
4. Không dùng stacking cho các đại lượng không cộng được.
5. Xem tooltip ở nhiều mốc để chắc người dùng nhận biết từng đơn vị.

**Trục đôi có thể gây hiểu nhầm về mức độ tương quan** khi mỗi trục tự thay đổi thang. Dùng nó khi lợi ích rõ ràng và có người đọc hiểu ngữ nghĩa, không phải chỉ để tiết kiệm diện tích dashboard.

### 9.3. Giới hạn Min/Max

Với tỷ lệ được xác định trên thang 0–100, Min 0 và Max 100 có thể là lựa chọn hợp lý để giữ nghĩa phần trăm. Nhưng nếu phần trăm chỉ thường dao động 0–1%, trục 0–100 có thể làm các biến động nhỏ khó nhìn; lúc đó có thể dùng panel riêng, tooltip và threshold phù hợp. Trục bị cắt quá hẹp có thể phóng đại thay đổi; luôn làm rõ mục tiêu so sánh.

Với **Gauge**, các giới hạn Min/Max cũng ảnh hưởng trực tiếp mức đầy của thanh. Không đặt Max = 1 cho một field phần trăm đã nhân 100.

## 10. Override trong Table: nhiều cột, nhiều ý nghĩa

Giả sử một Table phục vụ điều tra checkout có các cột:

| service | requests_per_second | http_5xx_percent | scrape_status | trace_id |
| --- | ---: | ---: | ---: | --- |
| checkout | 120.4 | 2.5 | 1 | 4bf92f3577b34da6a3ce929d0e0e4736 |
| inventory | 56.8 | 0.6 | 1 | Không có |
| payment | 41.2 | 6.1 | 0 | 1af92f3577b34da6a3ce929d0e0e4736 |

*Toàn bộ dữ liệu trên là minh họa.* Một trace ID trong bảng không mặc nhiên đại diện toàn service; để đúng nghiệp vụ cần ghi rõ ID đó liên quan tới request nào và thời gian nào. Nếu chỉ có số liệu tổng hợp theo service, việc đưa một trace ID đơn lẻ vào cùng hàng cần được thiết kế dữ liệu cẩn thận.

### 10.1. Thiết kế overrides theo từng cột

| Matcher | Override | Giá trị |
| --- | --- | --- |
| Fields with name `requests_per_second` | Unit, decimals | requests/s, 1 chữ số |
| Fields with name `http_5xx_percent` | Unit, thresholds | Percent (0–100); mốc minh họa 1%, 5% |
| Fields with name `scrape_status` | Value mappings | 1 = Scrape thành công; 0 = Scrape thất bại |
| Fields with name `trace_id` | Display name, data link | “Trace ID”; mở trace tương ứng trong Tempo nếu có |
| Fields with name `service` | Display name | “Dịch vụ” |

Một override theo **Fields with type: Number** đặt unit percent cho toàn bảng sẽ làm cột requests/s và scrape_status sai. Cần matcher theo **field name** hoặc quy tắc đủ hẹp.

### 10.2. Data links từ một trường

Với field `trace_id`, có thể cấu hình Data link để mở trace theo ID đang được chọn. Cơ chế biến được Grafana hỗ trợ phụ thuộc visualization, field và phiên bản; ví dụ thường gặp là tham chiếu đến giá trị của field hiện tại:

~~~text
${__value.raw}
~~~

Link đúng cần:

- UID/data source Tempo hợp lệ.
- Trace ID có thật, đúng định dạng và thuộc tenant được cấp quyền.
- Cơ chế chuyển hướng/URL do phiên bản và plugin hỗ trợ.
- Không nhúng token hoặc credential vào URL.

**Không tự xây link dựa trên trace ID giả định rồi ghi PASS.** Thử với trace ID thật có thể mở, và dùng Explore/trace view được Grafana hỗ trợ để tránh đường dẫn phụ thuộc một plugin/phiên bản không còn tương thích.

### 10.3. Value mapping không thay đổi phép tính

Nếu `scrape_status=0` được hiển thị thành “Scrape thất bại”, phép tính trung bình trên dữ liệu số 0/1 vẫn hoạt động trên các giá trị số gốc nếu query/transformation được cấu hình phù hợp; text là kết quả trình bày. Không dùng text này làm bằng chứng ứng dụng bị downtime nếu metric chỉ đo scrape.

## 11. Overrides với Loki logs và Tempo traces

### 11.1. LogQL metric query: unit số dòng log

Ví dụ:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout",environment="production"} |= "timeout" [5m]
  )
)
~~~

Giá trị là **số dòng log có “timeout” trong cửa sổ 5 phút**, không phải requests/s và cũng không nhất thiết là số request timeout. Nếu Query D sinh kết quả này, override theo Ref ID D có thể đặt Display name và unit kiểu count phù hợp.

Nếu panel đồng thời hiển thị **throughput Prometheus** và **count_over_time từ Loki**, hai phép đo không cùng ngữ nghĩa. Nên tách panel, hoặc dùng tên/trục/tooltip thật rõ nếu bắt buộc đặt chung.

### 11.2. Dòng log thật và trường level

Với một Table nhận các trường từ log parser, có thể có:

~~~text
timestamp | service_name | level | message | trace_id
~~~

Một override theo **Fields with name: level** và Value mappings có thể hiển thị `ERROR` thành “Lỗi”, `WARN` thành “Cảnh báo”. Tuy nhiên:

- Mapping chỉ có ích nếu field `level` thực sự tồn tại trong data frame.
- Regex mapper của **giá trị level** khác với matcher theo **tên field**.
- Không coi tên màu của log là SLO hay severity nghiệp vụ đã được xác nhận.
- Với `message`, cần giữ khả năng xem log nguyên bản để không đánh mất bằng chứng.

Nếu muốn lọc log ERROR, dùng LogQL phù hợp; override không tự lọc hàng ở Loki.

### 11.3. Tempo và trường trace ID

Một truy vấn TraceQL minh họa:

~~~traceql
{ resource.service.name = "checkout" }
~~~

thường phục vụ tìm traces hoặc spans liên quan; không mặc định trả một time series phù hợp với tất cả Time series overrides. Khi có bảng kết quả trace với fields như `traceID`, `duration` hoặc `service`, hãy:

1. Kiểm tra kiểu dữ liệu và unit của duration (giây, mili giây...).
2. Chọn đúng field bằng name/regex matcher để đặt Display name hoặc data link.
3. Không coi trace ID là một metric label; tránh cardinality cao.
4. Kiểm chứng sampling, thời gian lưu và quyền Tempo trước khi kết luận một link không có dữ liệu nghĩa là không có request.

## 12. Quy trình cấu hình overrides trên Grafana

Tên vị trí menu có thể khác theo phiên bản Grafana. Luồng thao tác khái niệm:

1. **Mở panel editor.** Chọn đúng data source UID và xác nhận query Ref IDs.
2. **Chạy query và xem dữ liệu đầu ra.** Xác định các fields, labels, types, units và số series bằng Table view/Explore/Query inspector nếu được hỗ trợ.
3. **Đặt Standard options tối thiểu.** Chỉ gán unit/decimals chung khi nó đúng cho tất cả hoặc phần lớn fields.
4. **Mở Overrides.** Tạo một override rule và chọn matcher phù hợp: Ref ID, name, regex, type hoặc value-based matcher nếu có.
5. **Add override property.** Đặt thuộc tính cần thay: Unit, Display name, Color, Thresholds, Value mappings, Axis, Data links...
6. **Kiểm tra tác động ngay trên panel.** Xem chính xác những đường/cột nào đổi; không dựa vào việc lưu rule thành công để kết luận đúng.
7. **Thêm rule thứ hai nếu cần.** Tránh các rules chồng lấn có cùng thuộc tính. Nếu có, kiểm tra kết quả cuối.
8. **Thử dữ liệu đa dạng.** Đổi time range, variables, nhiều series, thiếu dữ liệu và giá trị biên.
9. **Apply và Save dashboard.** Mở lại dashboard ở chế độ view để xác nhận cấu hình được lưu.
10. **Kiểm tra bằng role thực tế.** Data link và data source phải hoạt động với quyền của người trực, không chỉ tài khoản Admin.

### 12.1. Chọn matcher theo yêu cầu cụ thể

| Nhu cầu | Matcher nên xem đầu tiên |
| --- | --- |
| Mọi series trả về từ Query B có đơn vị % | **Fields returned by query B** |
| Chỉ cột `error_rate_percent` cần threshold màu | **Fields with name** |
| Tất cả cột tên `latency_*_seconds` dùng đơn vị giây | **Fields with name matching regex** |
| Các trường chuỗi cần quy tắc hiển thị chung | **Fields with type: String** nếu thuộc tính có ý nghĩa chung |
| Chỉ fields có Max vượt ngưỡng cần đánh dấu | **Fields with values** nếu hỗ trợ và thật sự phù hợp với mục tiêu |
| Từng giá trị 0/1 cần nhãn trạng thái | Override đúng field rồi đặt **Value mappings** |
| Giá trị lỗi vượt 5% cần đổi màu | Override đúng field rồi đặt **Thresholds** |

## 13. Kiểm chứng với dữ liệu thật: đừng chỉ nhìn màu

Sau khi cấu hình, phải đối chiếu ít nhất:

**Câu hỏi về dữ liệu**

- Đang đọc đúng data source UID, environment, tenant và time range?
- Prometheus query là `rate`, `increase` hay ratio? Unit phản ánh đúng biểu thức?
- Query A/B/C có trả nhiều series hoặc dữ liệu vắng mặt không?
- Kết quả của Loki là log lines/5m hay logs/s? Nếu trace search, bảng kết quả có fields nào?

**Câu hỏi về overrides**

- Matcher có chọn đúng fields hay chọn cả cột không liên quan?
- Đổi Ref ID có làm rule mất tác dụng không?
- Thêm variable multi-value có tạo series tên khác mà regex không khớp không?
- Rules có đè cùng thuộc tính và gây sai unit/color?
- Data link có giữ trace ID và điều kiện quyền khi mở Tempo?

**Câu hỏi về trải nghiệm người xem**

- Tooltip/legend có hiển thị cùng đơn vị và ngữ nghĩa?
- Null/No data có bị tô xanh hoặc hiển thị thành 0 một cách thiếu căn cứ?
- Có phân biệt ngưỡng màu với một alert rule thực sự đang chạy?
- Dashboard có còn đọc được trên màn hình hẹp hoặc khi số series tăng?

### 13.1. Trường hợp một field biến mất

Ví dụ `error_rate_percent` có thể không được trả khi query B không có series lỗi hoặc mẫu số không hợp lệ. Field override cho tên đó không tự sinh dữ liệu. Panel có thể chỉ còn Query A hoặc hiển thị No data tùy query/visualization.

Không dùng màu xanh của Query A để kết luận Query B không có lỗi. Phải kiểm tra Query inspector và tình trạng dữ liệu gốc.

### 13.2. Khi thay đổi định nghĩa metric

Nếu một lần release đổi latency từ seconds sang milliseconds hoặc đổi tên `http_status` thành `status_code`, các overrides có thể tiếp tục chạy nhưng hiển thị đơn vị sai, hoặc matcher ngừng áp dụng. Đội vận hành cần review query, overrides, thresholds, legend và links cùng nhau khi thay đổi instrumentation.

## 14. Dashboard provisioning và khả năng bảo trì

Trong môi trường quản lý dashboards bằng JSON/provisioning, overrides là một phần của cấu hình panel. Ví dụ trích đoạn **mang tính minh họa**:

~~~json
{
  "fieldConfig": {
    "defaults": {
      "decimals": 2
    },
    "overrides": [
      {
        "matcher": {
          "id": "byFrameRefID",
          "options": "B"
        },
        "properties": [
          {
            "id": "unit",
            "value": "percent"
          }
        ]
      }
    ]
  }
}
~~~

Đây là **trích đoạn để nhận diện ý tưởng**, không phải dashboard đầy đủ hoặc bảo đảm mọi phiên bản/plugin nhận nguyên văn matcher ID hay unit code đó. Cần **tạo rule trong Grafana đang dùng, export cấu hình thực tế và review** trước khi triển khai provisioning.

### 14.1. Quản lý thay đổi có chủ đích

- Ghi lý do từng rule và ý nghĩa field trong mô tả dashboard hoặc tài liệu liên quan.
- Giữ ít rules, tên field/query ổn định, tránh regex bao phủ nhiều đơn vị.
- Nếu dashboard được provision, sửa **nguồn cấu hình** theo quy trình của đội thay vì chỉ chỉnh UI.
- Sau khi thay query hay transformations, thực hiện kiểm tra render và điều kiện matching.
- Kiểm tra cấu hình trên bản staging/test với data source đúng phạm vi trước khi phát hành.
- Khi chuyển dashboard sang môi trường khác, đối chiếu data source UID và quyền; đúng matcher không đủ nếu backend sai.

## 15. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gán unit percent trong Standard options cho mọi numeric fields | Requests/s hoặc seconds bị gắn % | Dùng rule theo query/field đúng ngữ nghĩa |
| Đặt Query Ref ID B nhưng override chọn A | Màu/đơn vị đặt lên sai series | Đối chiếu Ref IDs và field đầu ra |
| Dùng regex `.*` để đặt unit milliseconds | Mọi field, kể cả bytes và %, bị đổi | Giới hạn regex bằng tên và mục đích |
| Chọn matcher Number cho field có nhiều đơn vị | Tất cả số có cùng style gây hiểu sai | Chọn theo name hoặc Ref ID |
| Tưởng “Fields with values” đổi màu từng điểm | Có thể đổi style cho cả field | Dùng thresholds phù hợp với kiểu hiển thị |
| Chỉ đổi Display name mà không sửa query lỗi | Tên đúng nhưng dữ liệu sai | Sửa truy vấn, scope và đơn vị tại nguồn |
| Sau Join, field đổi thành `Value #B` | Matcher theo tên cũ không chạy | Xem output sau transformations |
| Đổi Ref ID nhưng không cập nhật rule | Overrides ngừng áp dụng | Review khi chỉnh query hoặc expression |
| Hai rules cùng đặt Unit trái ngược | Kết quả khó dự đoán nếu không kiểm tra | Tối giản, sắp xếp rules và thử kết quả |
| Đặt cùng Display name cho 20 routes | Legend trùng, khó điều tra | Giữ nhãn phân biệt trong query/legend |
| Tỷ lệ 0–1 dùng thresholds của thang 0–100 | Màu trạng thái sai | Xác minh phép nhân 100 và unit |
| Coi `up=0` và requests/s=0 là cùng trạng thái | Đánh đồng scrape failure với không traffic | Mapping theo field và semantics |
| Tooltip Time series có nhiều trục nhưng không ghi đơn vị | So trị số sai | Tách panel hoặc ghi trục/legend rõ |
| Hide series rồi cho rằng nó không còn được query | Vẫn có thể được truy vấn/tính ở backend | Điều chỉnh query/filter để giảm tải |
| Màu đỏ từ threshold bị hiểu là alert | Không có thông báo chủ động | Cấu hình alert rule riêng |
| Link trace ID có cấu trúc URL cũ | Mở sai trang hoặc 404 | Kiểm thử link theo plugin/UID/role thực tế |
| No data được gán màu bình thường | Che sự cố telemetry | Phân biệt null, 0, absent và query error |
| Chỉnh rule trên dashboard provisioned chỉ bằng UI | Có thể bị lần provisioning sau ghi đè | Sửa nguồn cấu hình quản lý |

## 16. Bài thực hành có hướng dẫn

**Bối cảnh:** Có Grafana với Prometheus theo dõi checkout, Loki cung cấp logs và Tempo cho traces. Các tên metric, data source UID và labels dưới đây là **giả định lab**; nếu không có backend, có thể làm bản thiết kế và đánh dấu phần chưa thử là **NOT TESTED**.

### Phần A — Override theo Query Ref ID

1. Tạo một Time series panel có Query A từ mục 4.1, sau đó thêm Query B từ mục 4.2.
2. Xác nhận Ref IDs **A** và **B**; đối chiếu data source UID.
3. Đặt Standard options tối thiểu; thêm override **Fields returned by query A** để đặt unit requests/s.
4. Thêm override **Fields returned by query B** để đặt unit percent (0–100), 2 chữ số thập phân.
5. Mở tooltip để so kết quả khi có requests thật, giải thích vì sao hai trị số không nên so trực tiếp trên cùng một trục.
6. Tách thành hai panels hoặc thử trục trái/phải khi phiên bản hỗ trợ; ghi ưu/nhược của mỗi cách.

### Phần B — Override theo tên và regex

7. Tạo một Table có các fields `service`, `requests_per_second`, `error_rate_percent`, `scrape_status`.
8. Dùng **Fields with name** đặt unit cho từng cột số có ý nghĩa riêng.
9. Dùng Value mappings cho `scrape_status`: 1 = scrape thành công; 0 = scrape thất bại.
10. Nếu bảng có `latency_p50_seconds` và `latency_p95_seconds`, dùng regex `^latency_p(50|95)_seconds$` để áp dụng unit seconds.
11. Kiểm tra một cột số khác không bị áp nhầm unit latency.
12. Thử đổi tên một field bằng transformation và quan sát matcher còn khớp hay không.

### Phần C — Thử điều kiện giá trị

13. Nếu phiên bản có **Fields with values**, thiết lập một rule chọn field theo giá trị/reducer editor hỗ trợ; ghi rõ phạm vi field nào được chọn.
14. Đổi time range để kiểm tra liệu tập field được chọn có thay đổi không.
15. So với cách dùng **Thresholds** để tô màu giá trị vượt ngưỡng, giải thích sự khác nhau giữa chọn field và tô giá trị.
16. Kiểm tra giá trị bằng 0, null, series không xuất hiện và một ngưỡng ranh giới.

### Phần D — Từ field tới logs/traces

17. Thiết kế Table hoặc panel có một field trace ID từ dữ liệu thực được phép đọc.
18. Thêm data link đúng field, thử mở trace trong Tempo theo UID/quyền thực tế nếu có.
19. Trong Explore Loki, kiểm tra logs của cùng service, environment và time range; ghi rõ nếu trace ID không tồn tại do sampling.
20. Thử bằng role Viewer, sau đó Save dashboard và mở lại ở chế độ xem thông thường.

### Câu hỏi tự đánh giá

1. Vì sao Query A và Query B cần unit khác dù cùng trả nhãn `service="checkout"`?
2. Khi nào dùng matcher theo Ref ID tốt hơn matcher theo tên? Khi nào ngược lại?
3. Vì sao Regex field matcher `^latency_.*` không lọc được những dòng log chứa từ “latency”?
4. Chọn field theo **Max > 5** (nếu được hỗ trợ) có đồng nghĩa tất cả điểm của field đều lớn hơn 5 không?
5. Vì sao Thresholds và Value mappings không thay thế alert rules?
6. Nếu một transformation đổi tên cột, cần kiểm tra lại gì trong overrides?
7. Vì sao map null thành 0 hoặc đặt unit percent không thể tự sửa query không có dữ liệu?

### Tiêu chí hoàn thành

| Tiêu chí | Kết quả mong đợi |
| --- | --- |
| Scope | Mỗi override chọn đúng field/query được dự định |
| Unit | Requests/s, phần trăm và latency không bị trộn |
| Value | Các mã trạng thái và ranh giới được trình bày đúng |
| Data | Đã kiểm tra dữ liệu thô, output sau transformations và No data |
| Navigation | Link từ field tới logs/traces mở đúng nguồn khi có quyền |
| Maintainability | Rule còn đúng sau đổi query/variable hoặc đã được cập nhật |
| Validation | PASS/FAIL/NOT TESTED có bằng chứng rõ ràng |

## 17. Checklist trước khi lưu panel

- [ ] Đã biết field nào mang ý nghĩa gì, unit và thang dữ liệu thật.
- [ ] Đã xác định query Ref IDs và UID của data source, không nhầm hai loại định danh.
- [ ] Chỉ dùng Standard options cho thuộc tính thực sự chung.
- [ ] Matcher theo Ref ID/name/regex/type/value được chọn đúng phạm vi.
- [ ] Không có regex quá rộng hoặc rules chồng lấn gây sai Unit/Color/Display name.
- [ ] Sau transformations, tên và types của fields đã được kiểm tra lại.
- [ ] Không dùng Display name để che query tính sai hoặc thiếu labels.
- [ ] Thresholds theo đúng đơn vị và thang dữ liệu; không nhầm với alert rule.
- [ ] Value mappings chỉ áp dụng cho fields có cùng ngữ nghĩa.
- [ ] Màu, trục, legend và tooltip đủ rõ khi có nhiều series hoặc nhiều đơn vị.
- [ ] Null, No data và query errors không bị tô thành trạng thái “healthy” vô căn cứ.
- [ ] Data links trỏ đúng Grafana/Tempo/Loki với quyền và context phù hợp.
- [ ] Đã thử nhiều time ranges, variables và tình huống không có series.
- [ ] Dashboard đã Save, mở lại và nếu được provision đã cập nhật nguồn quản lý.

## 18. Ghi nhớ

**Field overrides cho phép cùng một Grafana panel trình bày các trường khác nhau đúng với ngữ nghĩa của chúng.** Chọn matcher theo **Query Ref ID** khi phép đo gắn chặt với từng query; theo **tên/regex/kiểu field** khi cấu trúc dữ liệu giúp xác định chính xác cột hoặc nhóm cần chỉnh; theo **đặc điểm giá trị** chỉ khi phiên bản hỗ trợ và kết quả đã được kiểm chứng. Sau đó mới đặt unit, màu, ngưỡng, nhãn trạng thái và liên kết.

Hãy nhớ sự khác biệt giữa **chọn field**, **đổi cách hiển thị giá trị**, **thay đổi dữ liệu qua query/transformation** và **đánh giá cảnh báo**. Override không tự khôi phục nhãn đã mất, sửa phép tính sai, tạo series vắng mặt hay cấp quyền truy vấn. Một panel đáng tin phải gắn đúng dữ liệu nguồn từ Prometheus/Loki/Tempo, thể hiện đơn vị và phạm vi rõ ràng, có thể kiểm chứng bằng Explore và giữ đúng ý nghĩa khi dashboard thay đổi.
