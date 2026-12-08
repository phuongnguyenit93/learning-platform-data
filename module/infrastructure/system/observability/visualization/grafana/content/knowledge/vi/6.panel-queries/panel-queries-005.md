# Đặt tên truy vấn, chuỗi và nhãn để kết quả dễ nhận diện

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **tên panel**, **mã tham chiếu truy vấn** (query Ref ID), **metric name**, **labels**, **tên chuỗi trong legend** và **Display name** của một trường dữ liệu trong Grafana.
- Đặt tên giúp người xem biết **đang đo gì, ở đâu, bằng phép tính nào và theo đơn vị gì**, đặc biệt khi một panel có nhiều series.
- Dùng các nhãn còn lại sau phép tổng hợp PromQL để tạo legend dễ hiểu, tránh chuỗi trùng tên và tránh làm mất thông tin phân biệt.
- Đọc và đặt tên hợp lý cho kết quả logs từ Loki, traces từ Tempo, cũng như kết quả transformations và expressions trong Grafana.
- Kiểm tra cách đặt tên bằng các trường hợp thực tế: thay đổi biến lọc, nhiều môi trường, nhãn thiếu, dữ liệu rỗng và bảng xếp hạng phục vụ điều tra sự cố.

## 1. Vì sao tên hiển thị là một phần của độ tin cậy?

Grafana trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc backend tương thích. Một panel có thể chạy đúng truy vấn và hiển thị đúng số liệu, nhưng người vận hành vẫn hiểu sai nếu không xác định được **đường nào biểu thị dịch vụ nào**, hoặc con số đang đại diện cho **số lỗi, tốc độ lỗi hay tỷ lệ lỗi**.

Giả sử cùng một panel chứa ba đường có chú giải:

| Chú giải khó hiểu | Điều chưa rõ |
| --- | --- |
| Series 1 | Tín hiệu, dịch vụ, đơn vị và phạm vi đều không rõ |
| checkout | Đây là throughput, tỷ lệ lỗi hay độ trễ? |
| A | Chỉ là mã truy vấn, không mô tả ý nghĩa của kết quả |

Nếu panel được dùng để phân tích sự cố production, chú giải như **checkout · POST /payments · 5xx/s** hữu ích hơn vì nêu được dịch vụ, route và phép đo. Tuy nhiên, chỉ nên hiển thị các thông tin thật sự có trong truy vấn hoặc được xác nhận bằng bộ lọc, không tự thêm từ ngữ khiến người xem tin rằng dữ liệu đã được lọc theo một môi trường mà thực tế chưa lọc.

**Quy tắc cơ bản:** Tên rõ nghĩa phải nhất quán với **truy vấn và đơn vị**, không chỉ làm đẹp legend. Để người khác đọc đúng biểu đồ, hãy cho họ biết tín hiệu gì, phạm vi nào, phép tổng hợp nào và các đường khác nhau ở chiều dữ liệu nào.

## 2. Các tầng đặt tên trong một panel Grafana

Một tên có thể xuất hiện ở nhiều nơi nhưng không đồng nghĩa với nhau:

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Tên panel** | Checkout – HTTP 5xx theo route (req/s) | Nêu câu hỏi hoặc mục đích của cả panel |
| **Data source** | Metrics – Production, UID `metrics-prod` | Xác định kết nối Grafana dùng để truy vấn backend |
| **Query Ref ID** | `A`, `B`, `C` | Nhận diện từng truy vấn hoặc biểu thức **trong panel**, phục vụ tham chiếu kết quả |
| **Metric name** | `http_requests_total` | Tên phép đo được instrumentation/backend công bố |
| **Metric labels** | `service="checkout"`, `route="/payments"` | Các thuộc tính phân biệt series và dùng để lọc, nhóm dữ liệu |
| **Tên chuỗi/legend** | checkout · /payments · 5xx/s | Chỉ ra một đường hoặc một bộ dữ liệu đang được vẽ |
| **Display name** | Checkout /payments – 5xx/s | Tên trường hiển thị ở visualization, có thể đặt bằng field options/overrides |
| **Tên cột trong bảng** | Route, Requests/s, HTTP 5xx/s | Giải thích rõ giá trị của từng cột |

**Query Ref ID** và **data source UID** hoàn toàn khác nhau: `A` chỉ định một truy vấn trong panel, còn `metrics-prod` chỉ định kết nối Grafana tới backend. Tên chuỗi trong legend cũng không phải query Ref ID, vì **một truy vấn A có thể tạo ra hàng chục series** từ các nhóm nhãn khác nhau.

Một mô hình đọc panel:

~~~mermaid
flowchart TD
    P["Panel: Checkout – 5xx/s theo route"] --> DS["Data source UID: metrics-prod"]
    P --> A["Query Ref ID: A"]
    A --> Q["PromQL: group by service, route"]
    Q --> S1["Series: checkout /payments"]
    Q --> S2["Series: checkout /orders"]
    S1 --> L1["Legend: checkout · /payments · 5xx/s"]
    S2 --> L2["Legend: checkout · /orders · 5xx/s"]
~~~

Data source và query có thể được chọn trong trình soạn panel; biểu đồ sau đó sử dụng nhãn hoặc các thiết lập hiển thị để đặt tên từng series. Nếu người dùng chỉ đổi chữ trong legend, dữ liệu ở backend **không tự đổi**.

### 2.1. Tên panel đặt theo câu hỏi vận hành

Một tiêu đề tốt nên trả lời được: *Đây là chỉ số gì, của dịch vụ nào và dùng đơn vị nào?*

| Tên chung chung | Tên đề xuất | Lý do |
| --- | --- | --- |
| Requests | Checkout – Requests/s | Nêu đối tượng và tốc độ |
| Errors | Checkout – HTTP 5xx (%) | Phân biệt tỷ lệ với số lỗi |
| Latency | Checkout – p95 latency (ms) | Nêu percentile và đơn vị |
| Top 5 | Top 5 routes theo số HTTP 5xx/s | Nêu tiêu chí xếp hạng |
| CPU | Node CPU utilization (%) | Nêu tài nguyên và phép đo |

Nếu tiêu đề dùng biến Grafana như `$service`, `$environment`, hãy xác minh giá trị hiện tại đã được chọn. Khi chụp ảnh hoặc trích số liệu ra báo cáo, cần ghi cả thời gian, môi trường và bộ lọc để tránh mất ngữ cảnh.

### 2.2. Ref ID là mã kỹ thuật bên trong panel

Trong query editor, các truy vấn thường có Ref ID như `A`, `B`. Grafana expressions và một số transformations có thể tham chiếu các kết quả này. Ví dụ:

| Ref ID | Ý nghĩa được người thiết kế ghi lại | Loại dữ liệu |
| --- | --- | --- |
| A | Throughput checkout (requests/s) | Time series từ Prometheus |
| B | Tốc độ yêu cầu HTTP 5xx (requests/s) | Time series từ Prometheus |
| C | Tỷ lệ lỗi (%) tính từ A/B | Một series kết quả được tính |

Việc đặt mô tả ý nghĩa cho A, B, C trong tài liệu panel hoặc tên hiển thị giúp dễ đọc, nhưng không được đổi nhãn thành lời khẳng định sai. Ở Grafana, **Ref ID vẫn là ký hiệu dành cho tham chiếu truy vấn**; tên thân thiện với người xem nằm ở panel title, legend và field display options.

Nếu hai series là **throughput** và **lỗi HTTP 5xx**, cả hai không nên cùng có legend `checkout`, dù chúng được lấy từ cùng dịch vụ. Hãy đặt lần lượt **checkout · requests/s** và **checkout · 5xx/s**, hoặc tách panel khi nhiệm vụ quan sát khác nhau.

## 3. Nhãn metrics quyết định danh tính chuỗi

Với Prometheus, một time series được phân biệt bởi **metric name** và tập **label/value** của nó. Ví dụ:

~~~text
http_requests_total{service="checkout",environment="production",route="/payments",status="200"}
http_requests_total{service="checkout",environment="production",route="/payments",status="500"}
http_requests_total{service="checkout",environment="production",route="/orders",status="200"}
~~~

Ba dòng cùng dùng metric name nhưng là ba series vì nhãn khác nhau. Khi dùng PromQL để tính toán hoặc gộp số liệu, **các nhãn được giữ lại** quyết định có bao nhiêu chuỗi kết quả và legend có thể hiển thị những thành phần nào.

### 3.1. Nhãn nên thể hiện thông tin hữu ích cho vận hành

Thông thường nên ưu tiên các chiều có ý nghĩa, giới hạn số giá trị và ổn định qua thời gian:

- **environment:** production, staging hoặc môi trường được cấp phép.
- **service:** tên dịch vụ, chẳng hạn checkout, inventory.
- **cluster/namespace/region:** phạm vi hạ tầng cần khoanh vùng.
- **route/method/status:** thuộc tính hữu ích khi tìm endpoint có lỗi hoặc độ trễ bất thường.
- **instance/pod:** chỉ nên giữ trên biểu đồ khi mục tiêu là tìm một instance cụ thể.

Không đưa **request ID, user ID, trace ID hoặc URL có ID tùy biến** thành metric label nếu chúng sinh giá trị gần như duy nhất cho mỗi request. Cardinality cao tạo nhiều series, tăng chi phí truy vấn và khiến legend không thể đọc. Các ID chi tiết phù hợp hơn ở logs/traces hoặc cơ chế liên kết giữa tín hiệu.

Nhãn cần phản ánh instrumentation thật; các tên như `service`, `service_name` hay `job` **không mặc định đồng nghĩa** trên mọi backend. Khi thiết kế dashboard, cần thống nhất cách ánh xạ giữa metrics của Prometheus, streams của Loki và resource attributes của Tempo.

### 3.2. Phép tổng hợp có thể làm biến mất nhãn

Giả sử các series metrics có nhãn `service`, `environment`, `route`, `status` và `instance`. Truy vấn:

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[5m]
  )
)
~~~

Ở kết quả sau `sum by (service, route)`, Prometheus giữ nhãn **service** và **route**, còn các chiều như instance, environment và status không còn dùng để phân biệt series của kết quả. Tất cả giá trị phù hợp được cộng lại trong từng nhóm service/route.

Vì vậy một legend template hợp lý cho Prometheus là:

~~~text
{{service}} · {{route}} · 5xx/s
~~~

Ví dụ đầu ra:

~~~text
checkout · /payments · 5xx/s
checkout · /orders · 5xx/s
~~~

Đơn vị thực của biểu thức là **requests/second** cho các HTTP request có status 5xx, vì `rate` đang tính tốc độ tăng của counter. Ký hiệu “5xx/s” là dạng chú giải ngắn; có thể dùng “HTTP 5xx requests/s” nếu đối tượng học cần rõ hơn.

**Không dùng `{{instance}}` trong legend của kết quả trên** vì sau phép tổng hợp không còn nhãn instance. Một alias lấy nhãn đã mất có thể rỗng, lặp hoặc hiển thị theo cơ chế fallback của plugin và phiên bản; không nên xem đó là bằng chứng dữ liệu sai.

### 3.3. Giữ lại nhãn khi cần so sánh nhóm đó

Nếu cần nhìn lỗi theo instance:

~~~promql
sum by (service, instance) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[5m]
  )
)
~~~

Legend tương ứng:

~~~text
{{service}} · {{instance}} · 5xx/s
~~~

Nếu cần xem **môi trường production và staging cạnh nhau** và nguồn dữ liệu thật sự chứa cả hai, truy vấn phải giữ nhãn environment:

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      service="checkout",
      environment=~"production|staging"
    }[5m]
  )
)
~~~

Legend:

~~~text
{{environment}} · {{service}} · requests/s
~~~

Lưu ý rằng **tên legend không tạo ra khả năng so sánh** nếu truy vấn đã gộp tất cả môi trường bằng `sum(...)`. Muốn phân biệt, hãy giữ đúng nhãn trong biểu thức trước, rồi đặt tên.

## 4. Đặt tên chuỗi bằng Legend và Display name

### 4.1. Legend template của Prometheus

Trong trình soạn truy vấn Prometheus của Grafana, có thể cấu hình tên chuỗi bằng **Legend** (thường có chế độ tự động hoặc custom, tùy phiên bản). Dạng template quen thuộc:

~~~text
{{service}} / {{route}}
~~~

Grafana thay phần trong dấu ngoặc kép bằng giá trị nhãn tương ứng khi nhãn tồn tại ở kết quả. Trong bảng dưới:

| Nhãn sau truy vấn | Template | Tên được kỳ vọng |
| --- | --- | --- |
| service=checkout, route=/payments | `{{service}} / {{route}}` | checkout / /payments |
| service=checkout, route=/orders | `{{service}} / {{route}}` | checkout / /orders |
| service=inventory, route=/stock | `{{service}} / {{route}}` | inventory / /stock |

Chú giải chỉ dùng `{{service}}` sẽ tạo **nhiều đường cùng tên** khi còn nhiều route. Đây là lỗi diễn giải thường gặp: người xem có thể tưởng Grafana vẽ trùng dữ liệu hoặc tưởng một đường đại diện toàn dịch vụ.

Khi một biến dashboard cố định service và environment, có thể rút gọn legend để khỏi lặp. Nhưng tiêu đề panel hoặc bộ lọc đang hiển thị vẫn cần giữ thông tin phạm vi. Khi sử dụng chế độ chọn nhiều service, chú giải rút gọn có thể mất khả năng phân biệt và phải được kiểm tra lại.

### 4.2. Display name trong field options

Grafana cho phép đặt **Display name** ở các field standard options/overrides; tùy trường hợp có thể dùng các biến nội suy tham chiếu tên và nhãn field, ví dụ:

~~~text
${__field.name}
${__field.labels.service}
${__field.labels.route}
~~~

Ý nghĩa: lấy tên hoặc giá trị nhãn của **field hiện tại** khi data frame có thông tin đó. Nếu field đã bị transformation làm mất metadata nhãn hoặc nhãn không tồn tại, nội suy có thể không cho kết quả như mong muốn. Kiểm tra kết quả trực tiếp trên panel sau khi thiết lập.

Tên trường để hiển thị có thể thay đổi qua **field overrides** hoặc transformations; điều này không tự đổi label trong Prometheus hay khóa để backend lọc dữ liệu. Với panel có nhiều query, nên chọn đúng field bằng matcher và tránh override quá rộng gây đặt cùng tên cho toàn bộ series.

### 4.3. Khi nào dùng Legend, Display name hay Transformations?

| Nhu cầu | Cách tiếp cận |
| --- | --- |
| Đặt tên từng series Prometheus theo nhãn | Legend format của query hoặc field display options |
| Đổi tên tất cả series theo quy tắc hiển thị | Field override/Display name; kiểm tra từng kết quả |
| Đổi tên cột của Table sau khi ghép dữ liệu | Transformation như Organize fields hoặc Rename by regex khi có ích |
| Bỏ nhãn dư khỏi kết quả để giảm số series | Sửa PromQL/LogQL và phép tổng hợp ở nguồn; đổi Display name không loại bỏ series |
| Đổi tên nhãn thực của telemetry xuyên hệ thống | Thay instrumentation/processing ở pipeline có kiểm soát; không chỉ sửa legend |

Nên ưu tiên làm đúng **ngữ nghĩa dữ liệu ở query**, sau đó mới đổi phần trình bày ở panel. Nếu transformation làm gộp hoặc đổi field, cần kiểm tra xem tên còn mô tả đúng kết quả cuối hay không.

## 5. Trường hợp nhiều truy vấn trong cùng panel

Một panel Grafana có thể có nhiều query. Mỗi query có Ref ID riêng và có thể trả về một hay nhiều series.

Ví dụ muốn so sánh **toàn bộ requests/s** và **HTTP 5xx requests/s** của checkout trong cùng khung thời gian:

**Truy vấn A – Throughput:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{service="checkout",environment="production"}[5m]
  )
)
~~~

**Truy vấn B – Tốc độ HTTP 5xx:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[5m]
  )
)
~~~

Nếu cả hai query cùng dùng legend `{{service}}`, cả hai series đều mang tên **checkout**. Người xem khó biết đường nào là tổng lưu lượng, đường nào là lỗi.

Đặt legend riêng:

| Query | Legend |
| --- | --- |
| A | `{{service}} · all requests/s` |
| B | `{{service}} · HTTP 5xx/s` |

Hai đường có cùng đơn vị **requests/s**, vì vậy có thể so sánh trên cùng trục. Nhưng chúng đại diện cho hai tập có quan hệ bao hàm (HTTP 5xx là một phần tổng số requests), nên tránh **stack** chúng như hai thành phần độc lập vì sẽ đếm trùng.

Nếu thay mục tiêu thành **tỷ lệ lỗi theo %**, hãy hiển thị nó trong panel riêng hoặc với cách biểu diễn làm rõ đơn vị. Không nên đặt error rate (%) và request throughput (requests/s) trên cùng trục rồi suy luận đường cao hơn nghĩa là tác động lớn hơn.

### 5.1. Expressions có thể tham chiếu Query A và Query B

Trong các trường hợp phù hợp, một Grafana Math expression có thể tham chiếu kết quả bằng Ref ID:

~~~text
$B / $A * 100
~~~

Giả sử A và B là các chuỗi một giá trị cho cùng dịch vụ và cùng thời điểm, kết quả C biểu diễn tỷ lệ HTTP 5xx theo phần trăm. Đây là **biểu thức của Grafana**, không phải truy vấn PromQL nhập nguyên văn vào Prometheus. Cần xét việc ghép series theo nhãn/thời gian, khác độ phân giải, dữ liệu bị thiếu và mẫu số bằng 0. Nếu cả hai chỉ số đã có trong Prometheus, có thể tính trực tiếp trong PromQL để làm rõ phép toán và tránh biến đổi không cần thiết sau khi truy vấn.

Khi dùng expressions, đặt tên hiển thị cho **kết quả cuối C** là *HTTP 5xx rate (%)*. Không dùng chung tên với A hoặc B vì ba kết quả có ý nghĩa khác nhau.

### 5.2. Tên thống nhất với giá trị đã tính

Một query có thể cho:

- **Số lỗi cộng dồn:** counter thô, đơn vị requests, không đại diện lỗi hiện tại.
- **Tốc độ lỗi:** `rate` của counter, đơn vị requests/s.
- **Số lỗi trong cửa sổ:** `increase`, đơn vị requests trong khoảng thời gian xác định.
- **Tỷ lệ lỗi:** lỗi chia tổng requests, đơn vị % hoặc tỷ phần 0–1 tùy biểu thức.

Không đặt cả bốn là “Errors” nếu chúng cùng có mặt trong dashboard. Khi dùng Stat, cần chỉ rõ calculation như điểm cuối, trung bình hoặc giá trị tổng hợp theo khoảng; phép reduce sai có thể khiến tên đúng từ đầu không còn mô tả đúng số cuối cùng.

## 6. Ví dụ độ trễ: nhãn, percentile và đơn vị

Giả sử checkout xuất classic histogram về thời gian xử lý:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, route) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        environment="production"
      }[5m]
    )
  )
)
~~~

Các điểm quan trọng:

1. `http_request_duration_seconds_bucket` là series bucket dùng để tính histogram; việc gộp giữ nhãn `le` theo yêu cầu tính toán.
2. Kết quả cuối của `histogram_quantile` là **ước lượng p95**, đơn vị giây nếu metric được instrument bằng giây.
3. Sau hàm này, nhãn `le` không dùng để định danh từng kết quả percentile. Tên legend nên dựa vào **service** và **route** được giữ lại.
4. Đặt panel unit thành **seconds** hoặc **milliseconds** theo cách hiển thị đã được Grafana chuyển đổi. Không nhân 1000 trong query rồi lại giả định kết quả vẫn là giây.

Legend gợi ý:

~~~text
{{service}} · {{route}} · p95 latency
~~~

Tên panel gợi ý: **Checkout – p95 request latency (ms)**, với điều kiện thiết lập đơn vị hiển thị đúng.

Không gắn tên “Average latency” lên series p95. Cũng không đặt “p95 latency toàn hệ thống” nếu biểu thức chỉ lọc checkout, hoặc nếu vừa giữ route nên thực tế có một p95 riêng cho mỗi route.

## 7. Logs và traces cần cách đặt tên khác metrics

### 7.1. Loki: phân biệt tên log stream và nội dung dòng log

Loki dùng tập nhãn để chọn **log stream**, ví dụ:

~~~logql
{service_name="checkout",environment="production"} |= "timeout"
~~~

Biểu thức trên trả về **các dòng log phù hợp**, không mặc nhiên tạo một time series như truy vấn PromQL. Khi xem log trong Explore, người điều tra cần đọc timestamp, nhãn stream, message và các trường được trích xuất (nếu có), thay vì chỉ đọc legend.

Nếu cần biểu diễn **số dòng chứa timeout trong cửa sổ 5 phút**:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout",environment="production"} |= "timeout" [5m]
  )
)
~~~

Đây là truy vấn LogQL tạo **metric series từ logs**. Tên đúng nên là **Checkout – log lines containing timeout (5-minute count)** hoặc bản dịch rõ nghĩa tương đương. Không gọi nó “HTTP timeout rate” nếu log có thể xuất nhiều dòng cho một request hoặc bỏ sót request lỗi.

Nếu dùng legend/Display name cho series Loki, chỉ tham chiếu những nhãn có trong kết quả và những định dạng mà plugin/visualization đang hỗ trợ. Không coi trường JSON mới trích xuất từ nội dung log là nhãn stream gốc nếu pipeline chưa chuyển nó thành nhãn theo thiết kế.

### 7.2. Tempo: service, span và trace ID mang ý nghĩa riêng

Trong Tempo, một trace gồm nhiều spans có quan hệ. Thông tin phục vụ nhận diện có thể gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `resource.service.name` | Tên dịch vụ tạo ra span, khi instrumentation gửi đúng thuộc tính |
| Span name | Tên công việc/operation, ví dụ gọi API hoặc truy vấn database |
| Trace ID | Định danh một trace để tra cứu/liên kết |
| Span ID | Định danh một span trong trace |
| Timestamp/duration/status | Bối cảnh thời gian, độ dài và dấu hiệu lỗi |

Ví dụ một truy vấn TraceQL để tìm traces liên quan checkout:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Khi xem trace, nên giữ được tên service và span có nghĩa để nhận ra chỗ chậm; không thể thay thế việc instrument tên operation chính xác bằng cách đổi legend của dashboard. Trace ID hữu ích để điều hướng từ log sang trace nhưng **không phù hợp làm label của metric có cardinality cao**.

### 7.3. Tên tín hiệu phải thống nhất khi liên kết

Metrics có thể dùng `service="checkout"`; logs dùng `service_name="checkout"`; traces dùng `resource.service.name="checkout"`. Ba tên trường không nhất thiết giống nhau về cú pháp, nhưng nên được ánh xạ nhất quán theo quy ước telemetry.

Khi chuyển từ panel metrics sang Explore Loki hoặc Tempo, hãy giữ các điều kiện thực sự liên quan: environment/cluster, service, khoảng thời gian và trace ID (nếu có). Tên legend chỉ là **gợi ý hiển thị**, không thay thế nhãn được truyền vào truy vấn đích hay cấu hình data links.

## 8. Display name và transformations với bảng nhiều nguồn

Một panel Table có thể lấy hai query:

- A: **Requests/s theo route**.
- B: **HTTP 5xx/s theo route**.

Nếu mỗi query trả về các trường có tên mặc định `Value`, sau khi join theo route bảng có thể chứa **Value #A**, **Value #B** hoặc tên tự động khác tùy kiểu dữ liệu và phiên bản. Người xem phải đoán cột nào là gì.

Thiết kế kết quả mong muốn:

| Route | Requests/s | HTTP 5xx/s | Error rate (%) |
| --- | ---: | ---: | ---: |
| /payments | 120 | 12 | 10,0 |
| /orders | 250 | 2 | 0,8 |
| /cart | 180 | 0 | 0,0 |

*Bảng trên chỉ là dữ liệu minh họa để học cách đặt tên.* Phần trăm được tính từ số lỗi chia tổng request khi số liệu cùng khoảng và cùng route.

Hãy thực hiện join/transformations theo **khóa đúng** (route, environment, service nếu cần), rồi dùng **Organize fields**, **Display name** hoặc cơ chế đổi tên được hỗ trợ để đặt tên cột theo nghĩa thực. Cần kiểm tra mỗi cột sau biến đổi có đơn vị chính xác.

**Cẩn trọng:** Nếu hai query đã gộp dữ liệu theo các nhãn khác nhau, join có thể nhân dòng, gắn nhầm giá trị hoặc tạo giá trị rỗng. Đổi tên trường chỉ làm kết quả dễ đọc, không sửa được việc **join sai khóa** hoặc **tính tỷ lệ sai mẫu số**.

### 8.1. Ví dụ trích đoạn JSON của một panel

~~~json
{
  "title": "Checkout - HTTP 5xx/s by route",
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-prod"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "sum by (service, route) (rate(http_requests_total{service="checkout",environment="production",status=~"5.."}[5m]))",
      "legendFormat": "{{service}} · {{route}} · 5xx/s"
    }
  ]
}
~~~

Đây là **trích đoạn minh họa** các trường liên quan đến tên và tham chiếu, chưa phải JSON panel đầy đủ để import. Nó cho thấy `title`, `datasource.uid`, `refId` và `legendFormat` có vai trò khác nhau. Khi dùng dashboard JSON thật, vị trí hoặc thuộc tính có thể phụ thuộc loại panel/plugin và phiên bản Grafana; nên kiểm tra định dạng được Grafana xuất ra từ panel đã cấu hình.

## 9. Các lỗi đặt tên thường gặp và cách khắc phục

| Lỗi | Hậu quả trong điều tra | Cách sửa |
| --- | --- | --- |
| Hai query cùng legend `checkout` | Không phân biệt được tổng requests với 5xx | Thêm tên phép đo hoặc query role vào từng legend |
| Legend chứa `{{instance}}` nhưng query `sum by (service)` | Nhãn không còn trong kết quả; tên thiếu hoặc trùng | Giữ instance nếu thật sự cần hoặc đổi legend theo nhãn được giữ |
| Panel tên “Error rate (%)” nhưng query chỉ tính `rate` lỗi | Người xem tưởng tỷ lệ, trong khi số là lỗi/s | Tính tỷ lệ đúng mẫu số hoặc sửa tên thành 5xx/s |
| Panel p95 ghi “Average latency” | Đánh đồng percentile với giá trị trung bình | Đặt p95/p99 đúng cách và đơn vị rõ ràng |
| Bỏ nhãn environment khi so sánh production/staging | Các chuỗi bị cộng gộp, không thể nhìn theo môi trường | Giữ environment trong grouping và legend |
| Gắn ID request vào label metric | Cardinality cao, truy vấn tốn chi phí và legend quá dài | Để ID trong logs/traces và liên kết drill-down |
| Đổi tên legend nhưng không sửa điều kiện lọc | Legend nói production dù query lấy staging | Kiểm tra query, data source UID và bộ lọc thật |
| Lấy tên backend như tên metric | Người xem không biết query đang trả tín hiệu gì | Tách data source name, metric name và tên phép tính |
| Đặt cùng một Display name cho toàn bộ fields | Bảng hoặc biểu đồ xuất hiện nhiều trường trùng tên | Dùng override/rename theo field hoặc query cụ thể |
| Tên cột “Value” sau transformation | Không rõ giá trị, đơn vị hoặc khoảng tính | Đổi thành Requests/s, 5xx/s, Error rate (%) |
| Sử dụng label trống mà không xử lý | Legend bị thiếu thông tin hoặc khó phân biệt | Kiểm tra instrumentation; chọn fallback hoặc phân tách scope khác |
| Nhồi mọi nhãn vào legend | Legend dài, chiếm chỗ và mất trọng tâm | Giữ vài chiều đủ phân biệt; đưa chi tiết sang tooltip/Table/Explore |

### 9.1. Kiểm tra tên hiển thị theo nhiều tình huống

Một legend nhìn đúng với **một service** chưa chắc còn đúng nếu biến `$service` chuyển sang chọn nhiều service. Hãy kiểm tra ít nhất:

1. Chỉ một service, một environment, một route.
2. Nhiều route hoặc nhiều instance.
3. Nhiều service hoặc nhiều environment nếu dashboard cho phép.
4. Một series thiếu nhãn tùy chọn.
5. Kết quả No data hoặc query lỗi (không nhầm là giá trị 0).
6. Truy vấn được thay đổi từ raw counter sang rate, increase hoặc ratio.

Nếu thêm một nhãn vào phép `group by`, cần kiểm tra lại số lượng series, legend, khả năng đọc và chi phí truy vấn. Nếu bỏ một nhãn khỏi kết quả, cần cập nhật alias tham chiếu nhãn đó.

## 10. Quy trình đặt tên có thể áp dụng cho mọi panel

**Bước 1 — Viết câu hỏi rõ ràng.** Ví dụ: *Endpoint checkout nào có nhiều HTTP 5xx trên mỗi giây nhất trong 30 phút vừa qua?*

**Bước 2 — Xác định phép đo và đơn vị.** Metric counter HTTP requests, lọc status 5xx, dùng rate theo cửa sổ 5 phút, đơn vị requests/s. Không viết “error rate (%)” khi chưa chia cho tổng requests.

**Bước 3 — Xác định chiều cần phân biệt.** Cần biết route nào: giữ `route`. Nếu dashboard có nhiều service hoặc môi trường, giữ thêm `service`/`environment` khi thích hợp.

**Bước 4 — Viết query và kiểm tra nhãn đầu ra.** Dùng Query inspector, Explore hoặc bảng tạm để xem series và labels thật. Đọc xem phép `sum by` có giữ đủ nhãn cho legend hay chưa.

**Bước 5 — Đặt tên theo nhiều tầng.** Panel title nói chung về mục đích; query Ref ID A/B giúp tham chiếu nội bộ; legend chỉ rõ từng series; Display name/cột Table diễn đạt đúng phép đo và đơn vị.

**Bước 6 — Kiểm tra tính nhất quán.** Xem nhiều route, dịch vụ, môi trường; so giá trị/đơn vị; đối chiếu data source UID và biến lọc. Điều chỉnh tên khi thay đổi query hoặc transformations.

**Bước 7 — Tạo đường điều tra.** Khi thấy series `checkout · /payments · 5xx/s` tăng đột biến, người trực có thể mở Explore Loki theo checkout, production, thời gian tương ứng và tìm trace ID nếu được ghi nhận. Chú giải rõ giúp xác định đường cần điều tra, nhưng chính link và truy vấn đích phải giữ ngữ cảnh.

## 11. Bài tập thực hành

### Tình huống A — Chẩn đoán legend trùng tên

Cho truy vấn:

~~~promql
sum by (service, route) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Legend hiện tại: `{{service}}`.

1. Giải thích vì sao nhiều đường có thể cùng tên `checkout`.
2. Đặt một legend mới phân biệt được từng route.
3. Nếu giữ thêm `status` trong phép tổng hợp, tên legend phải thay đổi thế nào để phân biệt HTTP 200 và 500?
4. Nếu muốn chỉ xem một service và một route cố định, có thể rút gọn legend đến mức nào mà vẫn giữ được ngữ cảnh?

### Tình huống B — Sửa sai ngữ nghĩa

Một panel có:

- Title: **Checkout – Error rate (%)**.
- Query: `sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))`.
- Legend: **checkout % errors**.

Hãy chỉ ra sai lệch. Đề xuất **hai cách sửa**: giữ truy vấn và đổi tên/đơn vị phù hợp; hoặc giữ mục tiêu hiển thị tỷ lệ % và bổ sung phép tính mẫu số đúng. Giải thích điều gì xảy ra khi không có traffic hoặc series lỗi vắng mặt.

### Tình huống C — Dashboard metrics, logs và traces

Thiết kế một panel checkout production có **ba yếu tố định danh rõ ràng**: panel title, Prometheus legend và liên kết tới Explore Loki hoặc Tempo. Nêu:

- Query Ref ID khác data source UID như thế nào?
- Những labels nào cần giữ trong kết quả PromQL để legend có ý nghĩa?
- Tên service và trace ID cần được truyền thế nào để mở đúng dữ liệu trong backend khác?
- Vì sao không nên dùng trace ID làm metric label?

### Tự đánh giá

Một câu trả lời tốt phải phân biệt **tên nhìn thấy** với **danh tính dữ liệu thật**, không nhầm Ref ID với UID, không đặt phần trăm cho giá trị requests/s, không tạo legend trùng tên và chỉ dùng các nhãn hiện hữu trong kết quả. Khi đề xuất một alias, hãy nêu cụ thể query nào sinh nó và cách người trực kiểm chứng tính đúng đắn.

## 12. Ghi nhớ

**Một chuỗi có tên tốt giúp người trực hiểu đúng một phép đo trước khi phải mở trình soạn truy vấn.** Trong Grafana, panel title mô tả mục tiêu, Query Ref ID định danh truy vấn nội bộ, metric name và labels định nghĩa dữ liệu tại nguồn, còn legend/Display name giúp con người phân biệt các kết quả được biểu diễn. Đừng dùng tên hiển thị để che đi một truy vấn thiếu nhãn hoặc sai đơn vị. Khi dashboard mở rộng từ một service sang nhiều service, hoặc kết hợp panels, variables, transformations và liên kết metrics–logs–traces, phải kiểm tra lại tên cùng với chính các series và bộ lọc thực tế.
