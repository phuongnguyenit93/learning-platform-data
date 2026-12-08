# Kiểm thử liên kết khi chọn nhiều giá trị hoặc không có dữ liệu

> **Chương:** Liên kết tương tác  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một dashboard Grafana có thể liên kết rất tốt khi người vận hành chỉ chọn `service=checkout`, nhưng hành vi thay đổi khi họ chọn **checkout và payment**, chọn **All**, hoặc khi một panel không có dữ liệu trong khoảng thời gian đang xem. Ví dụ, một data link có thể vô tình chuyển hai dịch vụ thành **một chuỗi `"checkout,payment"`**, để lại time range mặc định ở dashboard đích, hoặc không xuất hiện vì không còn data point nào để nhấp.

Bài học này tập trung vào **kiểm thử liên kết trong các trạng thái khó**, thay vì chỉ cấu hình một URL thành công ở trường hợp đơn giản. Người học sẽ kiểm tra **Dashboard links, Panel links, Data links**; cách truyền **Multi-value/All** qua các tham số `var-...`; mapping biến giữa hai dashboard; tương tác từ Table/Time series; hành vi khi **null, No data, query error, không có trace**, và giải pháp điều hướng ổn định ngay cả khi dữ liệu rỗng.

**Mục tiêu:** Biết xác định ngữ cảnh link cần giữ, đọc và đối chiếu URL thật, xây bộ ca kiểm thử có thể lặp lại, phát hiện lỗi nội suy và encoding, thiết kế fallback khi không có giá trị để click, kiểm tra quyền ở Prometheus/Loki/Tempo, và bàn giao kết quả PASS/FAIL có bằng chứng.

## 1. Liên kết dùng để làm gì trong điều tra sự cố?

Một dashboard **Service overview** có thể hiển thị số yêu cầu/giây, tỷ lệ lỗi và p95 latency. Khi nhận thấy checkout chậm, người xem muốn đi tới **Service details**, mở **Loki logs** hoặc một **Tempo trace** mà không phải nhập lại environment, cluster và thời điểm.

~~~mermaid
flowchart TD
    O["Overview: Prometheus RPS / 5xx / p95"] -->|"Dashboard link, mang time range + biến"| D["Service details"]
    O -->|"Data link theo service được click"| S["Một service cụ thể"]
    S --> L["Loki logs theo service + thời gian"]
    L -->|"trace_id thật, nếu có"| T["Tempo trace detail"]
    O -->|"Khi No data không có điểm để click"| F["Link điều hướng cố định tới điều tra / runbook"]
~~~

Khi kiểm thử, đừng chỉ hỏi “link có mở trang không?”. Một link tốt cần đạt cả bốn điều kiện:

1. **Đi đúng đích:** dashboard/panel/Explore/trang tài liệu được cấu hình và còn tồn tại.
2. **Giữ ngữ cảnh:** time range, timezone khi cần, environment, cluster, service và lựa chọn nhiều giá trị vẫn có ý nghĩa ở đích.
3. **Đọc đúng dữ liệu:** query đích thực sự sử dụng những biến đã truyền; biến thiếu/nhãn khác không bị âm thầm bỏ qua.
4. **Có đường đi khi dữ liệu rỗng:** người dùng vẫn có thể mở trang điều tra chung, nguồn dữ liệu hay runbook mà không phải nhấp vào điểm không tồn tại.

**Phân biệt:** “Link mở được” là kiểm thử URL; “Link dẫn tới bằng chứng đúng” là kiểm thử **chức năng observability**.

## 2. Phân biệt Dashboard link, Panel link và Data link

| Loại liên kết | Điểm đặt | Phụ thuộc một ô/điểm dữ liệu? | Phù hợp khi |
|---|---|---|---|
| **Dashboard link** | Khu vực liên kết trên dashboard | **Không** | Chuyển từ overview sang danh sách dashboard/Runbook, kể cả khi mọi panel No data |
| **Panel link** | Menu/tiêu đề của panel theo phiên bản | **Không yêu cầu chọn data point** | Mở dashboard chi tiết chung của panel hoặc tài liệu định nghĩa metric |
| **Data link** | Gắn với field/series/value của visualization | **Thường có**; điểm click phụ thuộc loại panel | Mở service/route/trace tương ứng hàng hay điểm đã chọn |
| **Ad hoc/cross-filtering** | Chọn giá trị để thêm điều kiện filter cấp dashboard | Tùy visualization/data source | Lọc các panel cùng nguồn, không nhất thiết điều hướng |

Trong **Time series**, người xem thường phải **nhấp vào đường hoặc điểm có dữ liệu** để mở Data link. Với **Table**, link gắn với ô/field; các visualization khác có cách kích hoạt riêng. Nếu chỉ có một link, vài loại panel mở link trực tiếp; nếu có nhiều, hiển thị menu chọn link.

**Tình huống rủi ro:** Panel Time series nhận **0 series**. Không có đường hoặc điểm để click. Một Data link `Investigate this sample` dù cấu hình đúng vẫn **không có nơi kích hoạt**. Hãy bổ sung Dashboard link hoặc Panel link **không phụ thuộc datapoint**, thay vì coi No data là lỗi của link.

## 3. Chuẩn bị hai dashboard minh họa

Giả sử môi trường lab có hai dashboard:

| Dashboard | UID minh họa | Các biến |
|---|---|---|
| **Service overview** | `LAB-OVERVIEW` | `environment`, `cluster`, `service` |
| **Service details** | `LAB-DETAILS` | `environment`, `cluster`, `service` |

Các UID này **chỉ là ký hiệu**, không phải dashboard có sẵn. Trong hệ thật, dùng UID lấy từ URL Grafana và xác nhận quyền xem đích.

### Danh sách tổ hợp hợp lệ

| environment | cluster | service |
|---|---|---|
| staging | stg-a | checkout |
| staging | stg-a | payment |
| staging | stg-b | inventory |
| production | prod-east | checkout |
| production | prod-east | payment |
| production | prod-west | search |

Biến `service` được cấu hình **Multi-value**, có thể bật **Include All**. Đây là **tập dữ liệu giả lập** để minh họa; danh sách thực phải đến từ metric catalog hoặc service inventory đáng tin.

Ở dashboard đích, một panel Prometheus ví dụ:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Metric/labels là **giả định của lab**, không phải dữ liệu Prometheus mặc định. Điểm cần kiểm thử là query **thực sự tham chiếu đủ biến**, không chỉ có dropdown trên màn hình. Giữ `environment` và `cluster` để tránh ghép checkout staging với checkout production.

## 4. URL variables: quy tắc quan trọng nhất với Multi-value

Grafana nhận các tham số URL có tiền tố `var-` làm giá trị dashboard variables. Với biến tên **service**, một giá trị:

~~~text
/d/LAB-DETAILS/service-details?var-service=checkout
~~~

**Hai giá trị** phải truyền bằng **hai tham số cùng tên**:

~~~text
/d/LAB-DETAILS/service-details?var-service=checkout&var-service=payment
~~~

Theo tài liệu Grafana, đó là cách để dashboard đích hiểu biến service được chọn **hai values**. Không thay bằng:

~~~text
var-service=checkout,payment
~~~

Chuỗi có dấu phẩy có thể bị hiểu là **một giá trị duy nhất** tên `checkout,payment`, trừ khi một lớp xử lý riêng của hệ thống tự tách; đây không phải định dạng URL Multi-value chuẩn nên dựa vào.

### Cùng với các biến khác và time range

~~~text
/d/LAB-DETAILS/service-details?var-environment=staging&var-cluster=stg-a&var-service=checkout&var-service=payment&from=now-30m&to=now
~~~

Khi mở, kiểm tra:

| Trường | Giá trị mong đợi |
|---|---|
| `environment` | staging |
| `cluster` | stg-a |
| `service` | checkout **và** payment |
| Time range | Last 30 minutes, relative to thời điểm mở |
| Query của panel đích | Lọc staging + stg-a + hai service |

Các URL ví dụ này là **đường dẫn tương đối**, giả định Grafana đang cùng host. Trong môi trường có subpath, orgId, reverse proxy hoặc domain khác, lấy link đúng qua UI. Đừng tự suy dashboard URL từ tên title nếu UID/slug thực tế khác.

### Khác biệt giữa tên biến và label hiển thị

Một variable có Name = `service`, Label = **Dịch vụ** vẫn dùng `var-service` trong URL. `var-Dịch_vụ` không phải tự động là alias của nó. Tương tự, nếu đích dùng Name = `service_name`, phải truyền `var-service_name` hoặc sửa tên biến tại đích; một URL thành công không chứng minh đích nhận đúng biến.

## 5. Dùng built-in link variables thay vì ghép tay mọi giá trị

Trong trình cấu hình **Data link**, nhập ký tự `$` hoặc dùng gợi ý của URL editor để xem những biến được Grafana hỗ trợ. Những biến quan trọng:

| Biến | Giá trị cung cấp | Dùng ở đâu |
|---|---|---|
| `${__all_variables}` | Các dashboard variable đang được chọn dưới dạng tham số URL | Giữ context khi hai dashboard có tên biến tương thích |
| `${__url_time_range}` | Tham số time range hiện tại | Giữ phạm vi thời gian trong ngữ cảnh URL phù hợp |
| `${__from}` và `${__to}` | Mốc bắt đầu/kết thúc | Ghép `from=...&to=...` tường minh |
| `${__field.labels.service}` | Giá trị label `service` của field/series được click | Đi từ Time series có label service |
| `${__data.fields["service"]}` | Giá trị field `service` cùng hàng Table đang click | Đi từ Table có cột service |
| `${__value.raw}` | Giá trị gốc của điểm được click | Chỉ khi giá trị là khóa có ý nghĩa để đưa vào link |
| `${__value.time}` | Timestamp của điểm được click (Unix milliseconds) | Tạo link tập trung vào thời điểm sự kiện khi có logic time/window |

Các biến `__field`, `__data` và `__value` **phụ thuộc dữ liệu được click**. Nếu dữ liệu rỗng, không có row/series thì không có các giá trị này để tạo link có ý nghĩa. Ngược lại, `__all_variables` và time range có thể dùng cho đường điều hướng dựa trên **trạng thái dashboard**.

### Mẫu Dashboard link ưu tiên cho Multi-value

Trong dashboard settings → **Links**, cấu hình link tới Service details và bật các lựa chọn **Include current template variable values** / **Include current time range** (tên thực tế tùy phiên bản). Đây là cách ít phải ghép URL thủ công nhất khi hai dashboard dùng cùng tên biến.

### Mẫu Data link giữ context

~~~text
/d/LAB-DETAILS/service-details?${__all_variables}&from=${__from}&to=${__to}
~~~

Khi `service` đang chọn checkout và payment, kiểm tra **URL được tạo ra** thực sự có hai tham số service. Đừng tự chèn dấu phẩy hoặc áp dụng formatter dành cho PromQL như `:regex` vào query parameter của dashboard.

### Formatter dành riêng cho URL

Tài liệu Grafana mô tả formatter `:queryparam`, ví dụ với biến theo tên thực `var-service` trong các môi trường dùng cú pháp đó:

~~~text
${var-service:queryparam}
~~~

Kết quả dạng minh họa khi chọn hai values:

~~~text
var-service=checkout&var-service=payment
~~~

**Hãy dùng đúng cú pháp do URL editor của phiên bản Grafana gợi ý** và xem kết quả nội suy, vì tên khai báo variable và cách tham chiếu trong URL cần đồng nhất. Khi ghép **hai biến bằng `:queryparam`**, phải tự thêm `&` ở giữa; formatter chỉ tạo separator **giữa nhiều giá trị của cùng một biến**, không tự nối mọi biến trong cả URL.

## 6. Khi chọn All, ý nghĩa đích phải được kiểm chứng

**Include All** không mặc nhiên giống với Multi-value liệt kê tất cả giá trị. Đó là **trạng thái đặc biệt của variable**, có thể biểu diễn thành `All` trong URL hoặc một **Custom all value** khi đưa vào query nguồn.

Theo tài liệu Data links, khi dùng formatter `:queryparam`, trạng thái All có thể được truyền dưới dạng:

~~~text
var-service=All
~~~

Điều này chỉ đúng nếu **dashboard đích có biến `service` được cấu hình hiểu All**. Nếu destination không bật Include All hoặc query của đích dùng literal `service="All"`, link có thể cho No data.

### Ba tình huống cần thử

| Source selection | Đích kỳ vọng | Bẫy |
|---|---|---|
| checkout | checkout | Trường hợp đơn giản |
| checkout + payment | Cả hai service | URL chỉ mang một literal chứa dấu phẩy |
| All | Đích ở trạng thái All với phạm vi đúng | Đích không hỗ trợ All hoặc dùng custom all value quá rộng |

### Custom all value

Nếu dùng Custom all value `.*` cho biến service, đây có thể là **regex filter** trong Prometheus, không phải danh sách giá trị thật. Một link chuyển `All` sang đích sẽ chỉ đúng khi **đích biết diễn giải trạng thái đó**. Nếu source và target có định nghĩa All khác nhau (ví dụ source All chỉ trong cluster hiện tại, target All trên toàn tổ chức), hai dashboard có thể hiển thị **khác tập dữ liệu** dù URL không lỗi.

**Kiểm tra bằng query thật:** Mở Query inspector của đích, xem matcher `service=~...` có giữ environment/cluster không. Không coi chữ **All** trên dropdown là bằng chứng hai dashboard đang chọn cùng phạm vi quan sát.

## 7. Một click vào một service khác với giữ toàn bộ lựa chọn

Khi source đang chọn **checkout + payment**, người dùng nhấp ô **checkout** trong Table. Có hai mong muốn nghiệp vụ khác nhau:

1. **Đi tới trang chi tiết của *checkout***: link cần ghi đè `service=checkout` và giữ các biến cha/time range.
2. **Đi tới trang so sánh *checkout và payment***: link cần giữ lựa chọn Multi-value, không ghi đè bằng ô đã click.

Đừng làm một URL duy nhất rồi kỳ vọng nó đáp ứng cả hai.

### Trường hợp A: giữ toàn bộ lựa chọn

~~~text
/d/LAB-DETAILS/service-details?${__all_variables}&from=${__from}&to=${__to}
~~~

**Kỳ vọng:** Tại đích cả checkout và payment vẫn được chọn.

### Trường hợp B: chỉ đi vào service được click

Ví dụ từ Table có cột `service`:

~~~text
/d/LAB-DETAILS/service-details?${__all_variables}&var-service=${__data.fields["service"]}&from=${__from}&to=${__to}
~~~

Theo hướng dẫn panel-to-panel filtering của Grafana, nếu vừa **Include all variables** vừa **đặt giá trị cho biến cụ thể**, hãy đặt phần biến chung **trước** phần biến muốn ghi đè. Nhưng URL có thể xuất hiện **nhiều tham số `var-service`**, nhất là khi source ở trạng thái Multi-value. Do đó, **phải kiểm tra giá trị thực tế của dropdown ở đích**, không chỉ xem chữ checkout nằm ở cuối URL.

Nếu môi trường đích **không áp dụng ghi đè như mong đợi**, lựa chọn chắc chắn hơn là **không truyền `service` cũ**, mà xây link có các biến cha được liệt kê tường minh:

~~~text
/d/LAB-DETAILS/service-details?var-environment=staging&var-cluster=stg-a&var-service=${__data.fields["service"]}&from=${__from}&to=${__to}
~~~

Với link tường minh, thay `staging` và `stg-a` bằng những **giá trị nguồn được nội suy đúng**, không hardcode cho dashboard production. Trong trường hợp chỉ cần click một service và giữ Environment/Cluster, một liên kết tường minh đúng mapping thường **dễ kiểm thử** hơn việc dựa vào các tham số trùng tên.

### Link title giúp người dùng hiểu quyết định

Đặt hai link riêng:

- **Compare selected services** — giữ Multi-value hiện tại.
- **Investigate clicked service** — mở đúng một service từ hàng/series được click.

Không đặt cả hai link cùng tên “Details” rồi khiến người xem không biết tại sao trang đích hiển thị một hay nhiều service.

## 8. Kiểm thử từ Table: field cùng hàng, value và null

Giả sử Table lỗi có dữ liệu:

| service | environment | cluster | error_ratio | trace_id |
|---|---|---|---:|---|
| checkout | staging | stg-a | 0.024 | `trace-demo-001` |
| payment | staging | stg-a | 0.004 | *null* |
| inventory | staging | stg-b | *null* | *null* |

Các trace IDs ở đây **chỉ là chuỗi giả lập**, không dùng để mở Tempo thật.

### Lấy khóa bằng field name

Trong Data link URL của field `service`, có thể dùng:

~~~text
var-service=${__data.fields["service"]}
~~~

Đối với Table, `__data.fields["service"]` lấy **giá trị cột service trên chính hàng được click**, khác với `__value.raw` ở cột `error_ratio` (là một số như 0.024). Trước khi áp dụng, mở **Inspect → Data** và xác minh tên field kỹ thuật thực tế; sau transformation `Organize fields`/rename, tên dùng trong link có thể cần điều chỉnh.

### Bốn ca kiểm thử Table

| Click | Giá trị nên lấy | Kết quả |
|---|---|---|
| Hàng checkout, cột service | checkout | Mở trang checkout |
| Hàng payment, cột error_ratio | `service` cùng hàng là payment | Link gắn với cột số vẫn truyền đúng service nếu tham chiếu đúng |
| Hàng inventory, error_ratio null | Service vẫn là inventory nhưng error ratio chưa có | Không tự gán tỷ lệ 0%; link chỉ hoạt động nếu ô/field còn tương tác |
| Table không có hàng nào | Không có giá trị cùng hàng | Không thể tạo một data-point link theo `__data.fields`; dùng fallback |

### Không dùng Index khi field order có thể đổi

`__data.fields[2]` lấy field theo vị trí và có thể sai nếu transformation thêm, bỏ hoặc sắp cột. Tên field như `__data.fields["service"]` thường dễ duy trì hơn, nhưng vẫn phải kiểm tra **đúng tên sau pipeline**.

## 9. Kiểm thử từ Time series: series labels và điểm dữ liệu

Ví dụ PromQL:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging",
      cluster="stg-a",
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
~~~

Các Time series có thể có labels `{environment="staging",cluster="stg-a",service="checkout"}`, nên Data link có thể sử dụng:

~~~text
var-service=${__field.labels.service}
~~~

**Không mặc định** dùng `__data.fields["service"]` nếu service chỉ tồn tại dưới dạng **label**, không phải cột cùng hàng. Nếu label chứa dấu chấm, cú pháp bracket được tài liệu hỗ trợ:

~~~text
${__field.labels["service.name"]}
~~~

### Cần kiểm tra loại sự kiện click

- Một Data link trên Time series có thể mở khi **click một điểm/đường**, không phải click khoảng trắng trong panel.
- `__field.labels.service` chỉ có giá trị khi field/series thực sự mang label đó; sau aggregation `sum(...)` không giữ label, link có thể không biết service.
- Khi tất cả series bị No data, không còn điểm để click; Data link không phải fallback.
- Nếu có nhiều series cùng tên hiển thị nhưng khác cluster, người xem có thể click nhầm; giữ cluster/label trong legend hoặc link.
- Nếu Data link dựa vào `__value.time`, đó là **timestamp của điểm**, không mặc nhiên là toàn bộ dashboard time range.

### Khi một sự cố cần mở đúng thời điểm

Một link điều tra có thể mang theo `__value.time` để tập trung vào một sự kiện, nhưng cần định nghĩa **khoảng bao quanh điểm** (ví dụ ±5 phút) bằng cách phù hợp với Grafana. Không biến timestamp đơn lẻ thành hai giá trị `from=to` rồi kỳ vọng log/traces có dữ liệu. Nếu không cần zoom quanh điểm, giữ **toàn bộ dashboard time range** bằng `__from`/`__to` sẽ đáng tin và dễ kiểm chứng hơn.

## 10. Time range và timezone: link đúng đích nhưng sai thời điểm vẫn thất bại

Grafana cho phép URL dashboard dùng tham số:

~~~text
from=now-30m&to=now
~~~

hoặc mốc thời gian epoch milliseconds:

~~~text
from=1796706000000&to=1796707800000
~~~

Hai số trong ví dụ **chỉ minh họa cú pháp epoch milliseconds**, không đại diện cho một incident được xác minh. Đừng lấy chúng làm thời gian hiện tại hay giả định timezone.

### Relative và absolute có hành vi khác nhau

| Kiểu range | Ví dụ | Khi mở link sau 10 phút |
|---|---|---|
| Relative | `from=now-30m&to=now` | Khoảng thời gian dịch chuyển theo thời điểm mở |
| Absolute | Hai mốc epoch milliseconds | Vẫn xem **cùng khoảng lịch sử** |
| Chỉ có `from`, thiếu `to` | Cấu hình không đầy đủ | Đích có thể dùng mặc định, cần kiểm tra |
| Không truyền cả hai | Dashboard đích dùng range đã lưu/mặc định | Dễ lệch incident |

Với cuộc điều tra incident **đã xảy ra**, ưu tiên absolute range nếu mục tiêu là một bằng chứng lịch sử nhất quán; với NOC live, relative range có thể hợp lý.

### Dùng built-ins

Trong Data link URL có thể viết:

~~~text
?${__all_variables}&from=${__from}&to=${__to}
~~~

`__from`/`__to` được Grafana nội suy thành thời gian phù hợp, giúp giữ đúng khoảng ở thời điểm click. Với `__url_time_range`, phải kiểm tra **dấu ? / &** đúng ngữ cảnh; đừng ghép hai dấu hỏi hoặc thiếu dấu nối khi đã có query params.

### Timezone

Dashboard có thể dùng timezone trình duyệt, UTC hoặc một timezone cố định. URL có thể có `timezone=...` trong những ngữ cảnh Grafana hỗ trợ, ví dụ `timezone=Asia%2FHo_Chi_Minh`. Đối chiếu mốc trục thời gian và log timestamps tại đích; **đừng suy timezone từ giờ hiển thị trên laptop**. Mốc epoch được hiểu độc lập với cách hiển thị múi giờ.

## 11. Khi không có dữ liệu, liên kết nào còn hoạt động?

Phải phân biệt **số 0**, **null ở một ô**, **không có hàng/series**, và **query error**:

| Trạng thái | Ví dụ | Có thể click data point? | Phương án điều tra |
|---|---|---|---|
| Số 0 hợp lệ | `errors_per_second=0` | Có thể nếu điểm/ô vẫn được render | Dùng Data link; kiểm tra 0 không bị nhầm mất dữ liệu |
| Null ở một field nhưng hàng còn | Table có service, error_ratio null | Có thể ở field khác; không chắc ở ô null | Link theo service/Time nếu còn giá trị |
| Không có hàng Table | Query trả 0 rows | **Không** có row để click | Dashboard link hoặc Panel link cố định |
| Time series không có series | Panel No data | **Không** có đường/điểm để click | Link điều tra từ header/panel/dashboard |
| Query error/permission denied | Request thất bại | Không thể dựa vào dữ liệu click | Link runbook, Explore/health check với quyền phù hợp |
| Tempo không có trace ID | Log không chứa `trace_id` | Không mở được trace cụ thể bằng ID | Mở trang tìm trace hoặc logs, ghi rõ giới hạn |

**Nguyên tắc:** No data không tự bằng **0 requests/s** hoặc **0% lỗi**. Một link điều tra tình huống mất telemetry phải giúp người dùng **tìm nguyên nhân**, không dẫn tới một URL cố mở “trace rỗng” và giả vờ mọi dữ liệu đều bình thường.

### Fallback nên tồn tại độc lập với data points

- **Dashboard link:** “Mở Service details” giữ Environment, Cluster, Service và time range hiện tại.
- **Panel link:** “Mở Explore / Kiểm tra nguồn” hướng đến nơi có thể chạy query kiểm chứng.
- **Runbook link:** “Metric unavailable / No data” mô tả các bước xử lý nguồn và quyền.
- **Panel description:** Chỉ rõ ý nghĩa No data và đường điều tra thay thế.

**Không viết logic “nếu No data thì click ô null để mở link”** nếu visualization thực sự không render ô đó. Link fallback phải có vị trí điều khiển/điều hướng **luôn truy cập được** trong phiên bản lab.

## 12. Thiết kế liên kết fallback theo mục tiêu vận hành

### Fallback A — Mở dashboard chi tiết với cùng lựa chọn

Giữ Multi-value/All qua **Dashboard link** và cấu hình include variables/time range. Đích phải có panels hiển thị No data hợp lý và links tới Explore/logs để tìm nguồn bị thiếu.

### Fallback B — Mở trang kiểm tra Prometheus/Loki

Khi một Time series không có series, một Panel/Dashboard link tĩnh có thể dẫn đến dashboard **Telemetry health** để kiểm tra:

- Up/scrape status hoặc metrics ingestion có còn dữ liệu không.
- Labels `environment, cluster, service` có bị đổi không.
- Time range có nằm ngoài retention hoặc sai timezone không.
- Có query error, rate limit hoặc permission error không.

**Không hardcode một truy vấn có tên metric không tồn tại** rồi coi link là hoạt động. Nếu đưa đến Explore, xác minh URL cấu hình được phiên bản Grafana hỗ trợ và data source còn có quyền truy vấn.

### Fallback C — Không có trace cụ thể

Khi log không có `trace_id` hoặc Tempo không lưu trace do sampling/retention, link “Open exact trace” không nên trỏ tới ID rỗng. Thay bằng **Open trace search** theo service, environment và time range nếu Tempo/TraceQL search có hỗ trợ và quyền đúng; hoặc mở Logs Drilldown để tìm sự kiện liên quan.

Trong nhiều trường hợp, một **Dashboard link rõ nhãn** là giải pháp ổn định hơn một Data link phụ thuộc giá trị null.

## 13. Truyền giá trị có ký tự đặc biệt: không bỏ qua URL encoding

Tên service thường đơn giản, nhưng route, namespace, tenant hoặc cluster có thể chứa **dấu gạch chéo, khoảng trắng, dấu & hoặc ký tự Unicode**.

| Giá trị gốc | Ví dụ URL-encoded | Nếu không encode |
|---|---|---|
| `checkout` | `checkout` | Thường không vấn đề |
| `/api/v1/checkout` | `%2Fapi%2Fv1%2Fcheckout` | Có thể bị xử lý nhầm với thành phần đường dẫn |
| `checkout & payment` | `checkout%20%26%20payment` | `&` bị hiểu là ranh giới hai tham số |
| `prod+blue` | `prod%2Bblue` | `+` có thể bị hiểu như space trong query string |
| `Môi trường thử` | Cần percent-encode UTF-8 | URL không nhất quán qua browser/proxy |

Ví dụ URL đã encode:

~~~text
/d/LAB-DETAILS/service-details?var-route=%2Fapi%2Fv1%2Fcheckout&var-service=checkout
~~~

**Cần kiểm chứng:** Cấu hình Data link ở UI Grafana có thể thực hiện một phần encoding khi nội suy built-in variables. Không encode thủ công thêm lần nữa nếu UI đã encode, vì `%2F` có thể bị biến thành `%252F`, khiến đích nhận chuỗi khác. Hãy mở link đã được tạo, xem URL thực, rồi kiểm tra **giá trị biến ở đích**.

### Không dùng một URL quá dài cho All

Multi-value với vài trăm service tạo hàng trăm tham số `var-service`; URL có thể rất dài và gặp giới hạn ở proxy, trình duyệt hoặc hệ thống chia sẻ. Nếu mục đích là “tất cả service trong cluster”, **Include All** có thể phù hợp hơn danh sách hàng trăm giá trị, nhưng phải xác minh All ở đích có đúng scope. Nếu cần một tập chọn tùy ý quá lớn, cân nhắc workflow khác (lọc nguồn theo nhóm hoặc dashboard trung gian), không giả định URL vô hạn độ dài.

### Không đưa bí mật vào URL

Không đưa token, session cookie, API key, email cá nhân, nội dung log nhạy cảm vào `var-...` hoặc link. URL có thể xuất hiện trong lịch sử trình duyệt, logs truy cập, referrer và ảnh chụp màn hình. Quyền backend vẫn quyết định ai được xem dữ liệu; mã hóa URL không phải mã hóa bảo mật.

## 14. Multi-value trong Prometheus, Loki, Tempo: nội suy phải đúng ngữ nghĩa

### Prometheus: dùng regex matcher khi chọn nhiều service

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Nếu service có hai giá trị, `:regex` giúp Grafana chuẩn bị matcher cho nhiều lựa chọn. Nếu đích dùng `service="$service"`, khi Multi-value nội suy thành pattern thì Prometheus có thể tìm **một literal không tồn tại** và trả No data. Chọn đúng định dạng cho **query backend**, không mang cú pháp `:regex` vào query parameters của URL dashboard.

### Loki: stream labels có thể khác tên

~~~logql
{environment=~"${environment:regex}",cluster=~"${cluster:regex}",service_name=~"${service:regex}"}
  |= "timeout"
~~~

Ở ví dụ này, tên biến dashboard vẫn là `service` nhưng Loki dùng stream label `service_name`. Người học phải xác nhận label thật; nếu `service_name` chỉ nằm trong JSON log body chứ không phải stream label, query cần điều chỉnh cách parse/filter.

### Tempo: không chuyển tên service thành trace ID

Tempo có resource/span attributes và trace IDs riêng. Link từ metrics/logs sang **một trace cụ thể** chỉ hợp lệ khi có `trace_id` thực và Tempo còn giữ trace. Chọn nhiều service trong dashboard **không** tạo được một trace ID đại diện.

Muốn drill-down khi Multi-value, có thể mở trang **Trace search** với bộ lọc dịch vụ/time range phù hợp; cần thử theo Tempo data source và phiên bản thực tế. Muốn mở exact trace, chỉ tạo Data link nếu hàng/điểm chứa **một trace ID hợp lệ**.

## 15. Kiểm thử trạng thái All hoặc giá trị không còn hợp lệ

Một dashboard có thể đã lưu `service=payment`, nhưng sau khi đổi cluster sang `stg-b` thì payment không còn trong danh sách. Link chứa `var-service=payment` vẫn hợp lệ về cú pháp URL, nhưng **không còn hợp lệ theo danh mục dịch vụ**.

### Thử các trường hợp sau

1. Trên Overview chọn staging/stg-a/payment và mở đích; xem danh sách/series đúng.
2. Đổi cluster sang stg-b; kiểm tra Service tự cập nhật hay còn lựa chọn cũ.
3. Mở URL cũ của payment ở stg-b; ghi hành vi: No data, reset sang giá trị khác hay giữ selection cũ (tùy version).
4. Chọn **All** trên source; mở đích, kiểm tra **All** của đích có cùng phạm vi hay không.
5. Tạm xóa một service khỏi catalog trong lab **nếu môi trường được phép**; kiểm tra URL cũ và cách người xem được hướng dẫn.

### Không tự thay một biến không hợp lệ bằng All

Khi mở link lỗi, thay `payment` bằng All có thể khiến dashboard **hiện nhiều service khác** và người xem tưởng payment đã hoạt động trở lại. Không dùng fallback All để che việc key không còn hợp lệ. Hãy hiển thị No data rõ ràng, chọn giá trị hợp lệ có chủ đích, hoặc cung cấp link tới catalog/service inventory.

**Lưu ý quyền:** Một biến không hiện production trong dropdown không bảo vệ production nếu data source vẫn cho phép người xem truy vấn. Phân quyền phải ở Grafana/backend.

## 16. Ma trận kiểm thử bắt buộc cho links

Mỗi hàng là một tình huống cần thử. Kết quả mong đợi là **ý nghĩa** ở đích, không chỉ mã HTTP hoặc việc trang có render.

| ID | Trạng thái nguồn | Loại link | Điều phải kiểm tra ở đích |
|---|---|---|---|
| T01 | service=checkout | Dashboard link | Một service, env/cluster/time range đúng |
| T02 | checkout + payment | Dashboard link | **Hai tham số** hoặc trạng thái multi hợp lệ, hai series đúng |
| T03 | service=All | Dashboard link | All được đích hiểu theo scope mong muốn |
| T04 | checkout + payment, click checkout | Data link **Investigate clicked** | Chỉ checkout, không vô tình giữ payment |
| T05 | checkout + payment, click checkout | Data link **Compare selected** | Vẫn checkout **và** payment |
| T06 | service tên có space, `&` hoặc `+` | Data link | Giá trị sau URL decoding đúng chính xác |
| T07 | time range absolute | Dashboard/Data link | Cùng hai mốc epoch/timezone hiển thị |
| T08 | time range relative | Dashboard/Data link | Relative range vẫn có ý nghĩa khi mở sau |
| T09 | Table có error_ratio null nhưng service có | Data link từ field hợp lệ | Link vẫn dùng service, không biến null thành zero |
| T10 | Table 0 hàng | Dashboard/Panel link fallback | Có đường tới điều tra dù không có ô để click |
| T11 | Time series 0 series | Dashboard/Panel link fallback | Không phụ thuộc điểm/đường không tồn tại |
| T12 | Query timeout/403 | Fallback/runbook | Thông báo lỗi đúng, không biến thành Healthy |
| T13 | Tempo thiếu trace_id | Trace search/fallback | Không mở exact trace với ID rỗng |
| T14 | Đích dùng biến `service_name` | Link mapping | Tham số đúng tên biến của đích |
| T15 | Cluster đổi, service cũ hết hợp lệ | Dashboard link | Không âm thầm trộn cluster hoặc chọn All |
| T16 | Người xem chỉ có quyền dashboard | Data link tới nguồn khác | Quyền nguồn được thực thi; có cách xử lý 403 |
| T17 | Browser back/new tab | Dashboard/Data link | State không gây kết quả sai khi quay lại |
| T18 | Dashboard được provisioning | Cả ba loại link | Sau Save/Reload/Deploy links còn đúng |

**Bằng chứng cần ghi:** phiên bản Grafana, UID nguồn/đích, data source, lựa chọn variables trước click, loại link, URL được tạo (đã che thông tin nhạy cảm), lựa chọn ở đích, time range, kết quả query/No data, PASS/FAIL và nguyên nhân.

### Điều kiện chấm PASS

- **PASS** khi hành vi phù hợp mục tiêu nghiệp vụ và chứng minh được bằng state/query.
- **FAIL** khi mở sai dịch vụ, sai thời gian, mất giá trị, data point link không có fallback, hoặc người xem không thể nhận ra lý do No data.
- **NOT APPLICABLE** khi môi trường không có Tempo hoặc visualization không hỗ trợ link kiểu đó; phải ghi rõ, không chấm PASS giả.

## 17. Quy trình kiểm thử thực tế từ UI Grafana

### Pha A — Kiểm tra nguồn và biến

1. Mở **Service overview** và **Service details** ở Grafana lab.
2. Ghi tên biến kỹ thuật `environment, cluster, service`, giá trị mặc định, Multi-value, Include All và Refresh.
3. Kiểm tra query của ít nhất một panel đích có dùng đủ selector.
4. Với Prometheus, xác nhận service/cluster labels có thật trong Explore.
5. Với Loki, xác nhận stream labels và time range. Với Tempo, ghi rõ có hay không có trace ID hợp lệ.

### Pha B — Thử Dashboard link khi có dữ liệu

6. Tạo Dashboard link từ overview sang details, bật tùy chọn mang current variables/time range.
7. Chọn staging/stg-a/checkout, nhấp link; kiểm tra query đích.
8. Chọn thêm payment; nhấp lại, xem **có đủ hai giá trị ở đích**.
9. Chọn All; ghi hành vi và định nghĩa All ở cả hai dashboard.
10. Đổi time range giữa 15m và 24h, thử link và xem trục thời gian đích.

### Pha C — Thử Data link theo một hàng hoặc series

11. Trong Table có field `service`, tạo một Data link **Investigate clicked service** dựa vào `__data.fields["service"]`.
12. Chọn source có Multi-value checkout + payment, click hàng checkout; đích phải tập trung đúng checkout.
13. Tạo Data link **Compare selected services** dùng current variables; click cùng hàng và so kết quả với bước 12.
14. Trong Time series có label service, tạo link dựa vào `__field.labels.service`, thử click series checkout và payment.
15. Thử Table có numeric field null; chọn field chứa service còn hợp lệ và kiểm tra không gán null thành 0.

### Pha D — Thử No data và lỗi nguồn

16. Trong dashboard lab, chọn một time range/biến không có dữ liệu **mà không làm thay đổi production**; quan sát Table 0 hàng và Time series 0 series.
17. Thử Data link theo điểm: ghi rõ không có điểm để click; **đây là giới hạn được dự đoán**.
18. Sử dụng Dashboard link hoặc Panel link **đã cấu hình sẵn**, mở trang điều tra, đối chiếu env/cluster/service/time range.
19. Thử lỗi nguồn/query nếu có môi trường giả lập được phép; phân biệt timeout/permission denied với No data.
20. Thử một log row không có trace ID: link “Open exact trace” không được sinh URL có ID rỗng; dùng link tìm kiếm thay thế.

### Pha E — Kiểm tra biên và bàn giao

21. Tạo một giá trị có khoảng trắng hoặc ký tự `&` trong dữ liệu lab an toàn; xác nhận URL encoding.
22. Thử URL cũ với service không còn ở cluster đã chọn; xác minh hành vi đích.
23. Thử Browser back/open in new tab, kiểm tra state source và destination.
24. Kiểm tra link với tài khoản có quyền hạn thích hợp; không sử dụng URL để bỏ qua RBAC.
25. Nếu dashboard do provisioning quản lý, lưu thay đổi trong cấu hình nguồn đã được phép và kiểm tra sau reload/deploy.

## 18. Ví dụ bài tập tính tay và kiểm thử URL

### Bài 1 — Multi-value đúng hay sai?

Hai đường dẫn:

~~~text
A: ?var-service=checkout&var-service=payment
B: ?var-service=checkout,payment
~~~

**Đáp án:** A là định dạng lặp tham số chuẩn cho hai giá trị. B có nguy cơ bị hiểu là một value literal. Thử thật trên đích và ghi dropdown, query đã nội suy.

### Bài 2 — Giữ cluster và hai services

Dashboard nguồn đang có:

~~~text
environment = staging
cluster = stg-a
service = [checkout, payment]
time range = 2026-12-08 09:00–10:00 (Asia/Ho_Chi_Minh, ví dụ)
~~~

Nêu tiêu chí URL:

1. Có `var-environment=staging`.
2. Có `var-cluster=stg-a`.
3. Có **hai** tham số `var-service`, một checkout, một payment; hoặc trạng thái formatter được Grafana bảo toàn tương đương và được chứng minh.
4. Có `from`/`to` phản ánh **chính khoảng cố định** đã chọn.
5. Đích thực thi query giới hạn staging/stg-a, không lấy cùng tên service ở production.

### Bài 3 — Click đúng một service

Nguồn đang chọn checkout + payment nhưng người dùng click hàng payment. Mục tiêu là **payment details**, không phải trang so sánh.

**Đáp án mong đợi:** Đích chỉ chọn payment. Nếu link chứa `__all_variables` và một `var-service` mới, phải kiểm chứng hành vi tham số trùng; nếu không đạt, tạo link truyền tường minh các biến cha và service mới, không truyền danh sách service cũ.

### Bài 4 — Không có dữ liệu

Service search chưa phát metrics trong 15 phút. Panel Time series No data. Người trực muốn mở trang kiểm tra ingest:

**Đáp án:** Không thể trông chờ Data link từ một điểm không tồn tại. Dùng **Dashboard link/Panel link** tới Telemetry health hoặc Explore phù hợp, giữ environment/time range, ghi rõ nguyên nhân vẫn cần điều tra. Không tự hiển thị `0 requests/s` khi chưa có bằng chứng.

### Bài 5 — Link trace

Table log có dòng lỗi, nhưng field `trace_id` là null. Data link `Open trace` được xây từ trace ID:

**Đáp án:** Không mở một trace URL có ID null. Cần có dữ liệu/logic chọn link phù hợp hoặc liên kết chung sang Tempo search/logs; thông báo rằng exact trace **không có sẵn**. Nếu trace ID tồn tại nhưng Tempo trả Not found, kiểm tra sampling, retention, data source UID và quyền.

## 19. Troubleshooting: vì sao link có vẻ đúng nhưng vẫn thất bại?

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| Đích chỉ nhận checkout dù nguồn chọn checkout + payment | Chỉ dùng một `var-service` hoặc formatter không phù hợp | Truyền tham số lặp / built-in giữ Multi-value |
| Đích nhận literal `checkout,payment` | Đã ghép bằng CSV | Dùng URL query params đúng format |
| Đích hiện `All` nhưng query No data | All không được cấu hình hoặc bị coi là literal | Kiểm tra Include All và matcher ở đích |
| Đích All trả cả production | Scope environment/cluster bị mất hoặc Custom all value quá rộng | Thêm/kiểm tra selector, quyền nguồn |
| Click hàng checkout nhưng đích vẫn chọn payment | `__all_variables` mang service cũ, ghi đè không đạt | Kiểm chứng tham số trùng; dùng link tường minh |
| Nhấp ô error_ratio đưa `0.024` làm tên service | Dùng `__value.raw` thay vì field service cùng hàng | Dùng `__data.fields["service"]` |
| Time series link hiện tên biến rỗng | Service là label nhưng link dùng tên field | Dùng `__field.labels.service` và Inspect |
| Service hiển thị đúng, Cluster sai | Không truyền cluster hoặc query đích không dùng biến | Kiểm tra mapping/URL/query |
| Mở đúng dashboard nhưng thời gian khác | Không mang `from/to`, link đặt relative thay vì absolute | Bật include range hoặc dùng built-ins |
| URL xuất hiện hai dấu `?` | Ghép `__url_time_range` sai vị trí | Kiểm tra query string và separators |
| Giá trị có dấu `&` bị cắt thành tham số khác | Không encode đúng | Dùng URL editor/encoding và thử dữ liệu thật |
| Giá trị thành `%252F` thay vì `%2F` | Double encoding | Kiểm tra lần encode tại UI và proxy |
| Table có cột service nhưng link không mở | Không cấu hình Data link trên field đó, UI/permission khác | Xem Field options, link title và panel |
| Table có 0 hàng, không có điểm để click | Link phụ thuộc row | Dùng Dashboard/Panel link fallback |
| Time series No data, không click được | Không có series | Dùng điều hướng độc lập dữ liệu |
| Field null, URL chứa text `null` | Link lấy giá trị không có dữ liệu | Chỉ gắn link vào field có khóa hợp lệ hoặc dùng fallback |
| Tempo link trả Not found | Trace ID sai, sampling/retention, sai data source | Đối chiếu trace ID, thời gian, quyền |
| Người xem bị 403 ở dashboard đích | Quyền thiếu | Kiểm tra RBAC/backend, không chỉnh URL để vượt quyền |
| Link cũ sau đổi tên variable không còn tác dụng | `var-...` không khớp tên kỹ thuật mới | Cập nhật mapping và test tất cả nguồn |
| Link chỉ hoạt động trên desktop | UI click/hover khác trên touch/kiosk | Thử thiết bị thật, dùng Dashboard link rõ |
| Link mất sau deployment | Dashboard do Git/provisioning quản lý | Chỉnh cấu hình nguồn, deploy và readback |
| Link qua nguồn khác hiện No data | Nhãn Prometheus/Loki khác, không có data mapping | Kiểm tra query tại từng data source |

**Quy trình gỡ lỗi chuẩn:** xác định loại link → kiểm tra nguồn có data point không → xem variable/current selection → lấy URL đã nội suy → đối chiếu `var-...` và `from/to` → xem query/labels ở đích → kiểm tra quyền/retention → thử lại tình huống Multi/All/No data.

## 20. Rubric nghiệm thu dành cho người học

| Hạng mục | PASS khi |
|---|---|
| Hiểu loại link | Phân biệt Dashboard/Panel/Data links và cross-filtering |
| Biến đúng tên | Dùng Name kỹ thuật, không nhầm Label hiển thị |
| Multi-value | Checkout + payment giữ **hai** giá trị ở đích |
| All | Đích hiểu All đúng phạm vi env/cluster |
| Click một giá trị | Đích chỉ chọn service được click, không lẫn lựa chọn cũ |
| URL encoding | Space, `&`, `+`, slash được giữ giá trị sau decode |
| Time range | Absolute/relative đúng theo mục tiêu và timestamp thực |
| Table | Lấy field cùng hàng, không nhầm số đo với service |
| Time series | Lấy series label đúng, không dựa vào field không tồn tại |
| Null/No data | Không tự biến thành 0; có fallback không dựa datapoint |
| Loki/Tempo | Giữ scope, dùng trace ID thật hoặc search fallback |
| Permission | Link không vượt quyền; lỗi 403 được nhận diện |
| Hiệu năng | Không tạo URL vô hạn hoặc query All không kiểm soát |
| Bảo trì | Sau Save/Reload/provisioning liên kết vẫn đúng |
| Bằng chứng | Ghi source state, URL, target state, query và PASS/FAIL |

### Mẫu biên bản

~~~text
Grafana version: [phiên bản lab]
Source dashboard UID: [UID thực]
Target dashboard UID: [UID thực]
Source time range + timezone: [ghi chính xác]
Source environment / cluster: [giá trị]
Source service selection: [checkout, payment / All / none]
Link type: [Dashboard / Panel / Data]
Link title: [giá trị người dùng thấy]
Click target: [hàng, series, panel menu, dashboard toolbar]
Generated URL (redacted): [đường dẫn đã bỏ thông tin nhạy cảm]
Destination variable state: [ghi]
Destination time range: [ghi]
Destination query and labels: [đúng / khác / lỗi]
Data state: [normal / zero / null / no series / query error]
Fallback available when no data: [yes / no]
Result: PASS / FAIL / NOT APPLICABLE
Finding / remediation: [mô tả có bằng chứng]
~~~

## 21. Checklist triển khai trong dashboard vận hành

1. **Quy định mục tiêu rõ:** giữ toàn bộ Multi-value hay đi sâu một giá trị được click?
2. **Dùng đúng loại link:** Dashboard/Panel link luôn truy cập được; Data link theo hàng/series khi dữ liệu tồn tại.
3. **Truyền Multi-value đúng định dạng:** lặp `var-service` cho từng giá trị, không mặc định dùng CSV.
4. **Xác nhận All ở cả hai phía:** cấu hình Include All, Custom all value và scope env/cluster đồng nhất.
5. **Giữ tên biến kỹ thuật:** `var-service` phải khớp Name của destination, không phải Label.
6. **Không phụ thuộc tham số trùng mơ hồ:** khi ghi đè lựa chọn đã có, thử thật hoặc truyền các biến cha tường minh.
7. **Giữ đúng thời gian:** absolute khi điều tra lịch sử, relative khi giám sát live; kiểm tra timezone.
8. **Encode giá trị:** space, Unicode, slash, `+` và `&` không được làm hỏng URL.
9. **Lấy dữ liệu click đúng nơi:** Table `__data.fields`, Time series `__field.labels`, đừng nhầm `__value.raw`.
10. **Không suy No data = zero:** null và mất series cần thông báo có ngữ nghĩa.
11. **Luôn có fallback độc lập dữ liệu:** Dashboard link, Panel link, runbook hoặc trang kiểm tra nguồn.
12. **Bảo toàn context liên tín hiệu:** Prometheus metrics, Loki logs, Tempo trace/search có nhãn, ID và quyền đúng.
13. **Kiểm thử 403, expired trace và stale URL:** link thành công về HTTP không đủ để kết luận dữ liệu đúng.
14. **Đo hiệu năng khi All/Multi lớn:** cardinality, URL length và latency ở nguồn.
15. **Không để lộ thông tin nhạy cảm:** dashboard variables/URLs không phải kho chứa token hoặc PII.
16. **Thử trên giao diện thực:** desktop, touch, kiosk và sau reload/deploy.
17. **Lưu hồ sơ PASS/FAIL:** ma trận bao phủ Single, Multi, All, null, No data, query error và missing permission.

**Ghi nhớ:** Liên kết tương tác đáng tin phải vượt qua **cả trường hợp có nhiều lựa chọn lẫn trường hợp không có dữ liệu**. Để truyền Multi-value, dùng **các tham số URL lặp lại hoặc cơ chế include variables của Grafana đã kiểm chứng**; để drill-down một hàng, lấy **đúng field/label của hàng đó**. Khi không có datapoint, phải có **đường điều tra độc lập dữ liệu**. Cuối cùng, chỉ đánh dấu PASS sau khi đã đối chiếu **giá trị đích, khoảng thời gian, query, quyền và nguồn bằng chứng**, không chỉ sau khi link mở một trang.

### Tài liệu tham khảo chính thức

- [Grafana — Configure data links and actions; variables, panel-to-panel filtering](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Dashboard URL variables; repeated parameters for Multi-value và time range](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/).
- [Grafana — Manage dashboard links; include current variables và time range](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Variable syntax và formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Add and manage variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/).
- [Grafana — Table visualization, data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/).
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).
