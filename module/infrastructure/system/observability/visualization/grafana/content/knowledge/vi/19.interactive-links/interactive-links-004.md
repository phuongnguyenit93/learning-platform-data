# Dùng nhãn chuỗi, tên trường và giá trị điểm dữ liệu trong liên kết

## 1. Mục tiêu: một cú nhấp phải mở đúng ngữ cảnh điều tra

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố. Ở chương **Liên kết tương tác**, bài này tập trung vào cách sử dụng **nhãn của chuỗi dữ liệu (series labels)**, **tên field**, **giá trị điểm dữ liệu được nhấp** và **các field cùng hàng** để tạo các **data links** đúng đối tượng, đúng số đo và đúng thời gian.

Giả sử Time series trên dashboard cho thấy tỷ lệ 5xx của `checkout` trong vùng `ap` tăng vào 14:10. Người trực ca nhấp vào một điểm đỏ để mở dashboard chi tiết. Liên kết đúng phải chuyển ngữ cảnh như:

- **Service:** `checkout`, không phải service đang chọn chung `All`.
- **Region:** `ap`, không phải region của một series khác.
- **Metric:** tỷ lệ lỗi 5xx, không nhầm với request rate hoặc latency.
- **Thời gian:** khoảng đang điều tra hoặc mốc của điểm được nhấp, tùy mục đích.
- **Quyền:** tài khoản đích có quyền truy cập dashboard/datasource tương ứng.

Một data link chỉ chứa URL cố định có thể mở trang đúng tên nhưng **sai đối tượng, sai thời điểm hoặc sai loại dữ liệu**. Ngược lại, một liên kết chứa biến ngữ cảnh phù hợp có thể đưa kỹ sư từ biểu đồ tổng quan sang metrics, logs hoặc traces liên quan mà ít phải nhập lại bộ lọc.

Sau bài học, bạn có thể:

1. Phân biệt **series name**, **field name**, **field labels**, **giá trị điểm được nhấp**, **giá trị của field khác cùng hàng** và **dashboard variables**.
2. Sử dụng các biến liên kết thường gặp như `${__series.name}`, `${__field.name}`, `${__field.labels.service}`, `${__value.raw}`, `${__value.time}` và `${__data.fields["route"]}` đúng theo **ngữ cảnh visualization thực tế**.
3. Thiết kế data link trong **Time series, Table, Stat** và những panel có hỗ trợ tương tác; giữ từ–đến và variables khi điều hướng sang dashboard khác.
4. Phân biệt **data links**, **dashboard links**, **panel links** và các cơ chế mở Explore/traces chuyên dụng; không dùng URL tùy tiện để giả lập chức năng chưa được hỗ trợ.
5. Tránh lỗi do field đổi tên, labels vắng mặt, nhiều query có tên `Value`, transformations làm thay đổi hàng/fields, giá trị null hoặc dữ liệu nhạy cảm.
6. Kiểm thử liên kết bằng **Panel Inspect, Explore, biến đơn/nhiều/All, URL cuối cùng và quyền người xem**.

> **Phạm vi phiên bản:** Tên biến nội bộ, danh sách biến gợi ý, cách click và tùy chọn mở link phụ thuộc phiên bản Grafana, datasource plugin và visualization. Các mẫu dùng cú pháp phổ biến của **Grafana data links**; hãy xem danh sách biến mà editor của bản đang chạy hỗ trợ và **thử URL thực tế**. Không mặc định mọi panel có sẵn tất cả biến ở mọi ngữ cảnh.

## 2. Mô hình bốn lớp ngữ cảnh trong một data link

Trước khi nhập URL, cần biết **giá trị đang được lấy từ đâu**. Có ít nhất bốn lớp:

| Lớp | Đến từ đâu? | Ví dụ | Câu hỏi trả lời |
| --- | --- | --- | --- |
| **Dashboard** | Time picker và các variables đã chọn | `environment=prod`, `service=All`, `Last 30m` | Người xem đang chọn phạm vi chung nào? |
| **Series / field** | Field trong Grafana data frame và metadata | Field `Value`, labels `service=checkout`, `region=ap` | Người xem nhấp vào chuỗi/field nào? |
| **Điểm dữ liệu** | Giá trị/timestamp của điểm hoặc cell được nhấp | `3.2`, `14:10:00` | Điểm/cell cụ thể nào đang được điều tra? |
| **Hàng liên quan** | Các fields khác của cùng row/data frame | `route=/payment`, `trace_id=abc...` | Có thuộc tính nào đi kèm bản ghi đó? |

```mermaid
flowchart TD
    A["Dashboard: environment, service, time range"] --> E["Data link URL"]
    B["Series/field: name và labels"] --> E
    C["Clicked value: raw và time"] --> E
    D["Same-row fields: route, trace_id..."] --> E
    E --> F["Dashboard/Explore/đích được phép"]
    F --> G["Đối chiếu đúng scope, thời gian, datasource và quyền"]
```

**Lưu ý quan trọng:** một giá trị từ **dashboard variable** không nhất thiết trùng với nhãn của **series được nhấp**. Ví dụ khi `$service = All` nhưng bạn click series `service=checkout`, điều hướng đến service checkout phải lấy **label của series**, không lấy biến `$service` đang là All.

Một link có thể kết hợp nhiều lớp, nhưng cần quyết định rõ **lớp nào có quyền ưu tiên** khi chúng khác nhau.

## 3. Các nhóm biến có thể xuất hiện trong data links

Dưới đây là một số cú pháp biến phổ biến trong liên kết của Grafana. **Biến nào được điền giá trị phụ thuộc field/cell/point được nhấp, data frame và visualization.**

| Biến minh họa | Giá trị muốn lấy | Tình huống phù hợp | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| `${__series.name}` | Tên hiển thị của chuỗi | Link từ một series trên biểu đồ | Tên có thể do legend/template tạo, không phải ID service |
| `${__field.name}` | Tên field được nhấp | Table hoặc Time series có nhiều fields | Có thể là `Value`, alias hoặc tên sau transformation |
| `${__field.labels.service}` | Giá trị label `service` của field | Prometheus series có label `service` | Label phải thật sự có trong field metadata |
| `${__field.labels.region}` | Giá trị label `region` | Drilldown theo vùng | Không suy ra region khi field thiếu label |
| `${__value.raw}` | Giá trị thô của điểm/cell | Từ một số đo hoặc một ô Table | Không nhầm numeric value với service/trace ID |
| `${__value.numeric}` | Giá trị số nếu ngữ cảnh cung cấp | Numeric metric, threshold liên quan | Không dùng cho text ID; kiểm tra số hữu hạn |
| `${__value.text}` | Giá trị ở dạng text hiển thị | Khi cần văn bản người đọc thấy | Mapping/unit/format có thể ảnh hưởng |
| `${__value.time}` | Mốc thời gian của điểm, khi hỗ trợ | Drilldown từ Time series | Không có bảo đảm cho mọi cell Table/Stat |
| `${__data.fields["route"]}` | Field `route` của cùng hàng | Table có `route` và `errors_5xx` cùng row | Field phải cùng row/frame và tồn tại |
| `${__data.fields[0]}` | Field ở vị trí index tương ứng | Demo cấu trúc data frame | Dễ gãy khi đổi thứ tự fields; ưu tiên tên |
| `$environment` hoặc `${environment}` | Dashboard variable có tên `environment` | Giữ môi trường người dùng đang chọn | Chọn single/multi/All và escaping đúng |
| `${__url_time_range}` | Các tham số time range của dashboard | Dashboard link giữ khoảng đang xem | Kiểm tra ký tự `?`/`&` và URL đích |
| `${__from}` và `${__to}` | Bắt đầu và kết thúc khoảng thời gian | Khi đích cần hai tham số riêng | Định dạng/tính tuyệt đối cần kiểm chứng |

Một số biến có thể tồn tại với cách viết **`$__field.name`** hoặc **`${__field.name}`**. Bài sử dụng dạng `${...}` cho dễ nhìn ranh giới tên biến trong URL; hãy dùng cú pháp mà editor phiên bản của bạn xác nhận.

**Không mặc định** biến `${__value.raw}` có thể lấy nguyên một cấu trúc JSON hoặc toàn bộ hàng, hay `${__series.name}` tự phân tích được labels từ một chuỗi tên hiển thị tùy ý.

## 4. Bộ dữ liệu mẫu: metrics và các trường theo request

Giả sử hệ thống checkout production có **hai query metrics** và một bảng điều tra:

**Time series — HTTP 5xx rate theo service/region:**

| Thời điểm | service | region | Tỷ lệ 5xx (%) | HTTP requests/s |
| --- | --- | --- | ---: | ---: |
| 14:09 | checkout | ap | 0,8 | 250 |
| 14:10 | checkout | ap | 3,2 | 260 |
| 14:11 | checkout | ap | 5,1 | 270 |
| 14:10 | checkout | eu | 0,2 | 140 |
| 14:10 | catalog | ap | 0,1 | 900 |

Các giá trị là giả định, được tính từ dữ liệu có mẫu số hợp lệ. Khi một điểm `3,2%` được nhấp, **giá trị point** là `3.2` theo thang phần trăm 0–100; nó **không phải** tên service hoặc region.

**Table — lỗi cụ thể theo route trong khoảng được chọn:**

| service | region | route | requests | errors_5xx | error_rate_pct | trace_id |
| --- | --- | --- | ---: | ---: | ---: | --- |
| checkout | ap | /payment | 4.000 | 160 | 4,0 | `trace-abc-demo` |
| checkout | ap | /cart | 8.000 | 48 | 0,6 | `trace-def-demo` |
| checkout | eu | /payment | 2.000 | 4 | 0,2 | `trace-ghi-demo` |

**Giả định quan trọng:** trường `trace_id` ở bảng chỉ là **ID ví dụ được chọn minh họa**, không thể mặc định lấy một trace đại diện duy nhất cho toàn bộ hàng aggregate có hàng nghìn requests. Trong hệ thống thật, link tới một trace ID phải được lấy từ bản ghi/exemplar cụ thể và có cơ sở tương quan rõ ràng.

Khi nhấp `error_rate_pct=4.0` ở hàng đầu, giá trị `${__value.raw}` có thể là **4.0**, còn `${__data.fields["route"]}` mong đợi là **/payment** nếu Table cung cấp ngữ cảnh cùng hàng như ví dụ.

## 5. Series name: tiện cho người đọc nhưng không luôn là khóa định danh

Một Time series Prometheus có thể được hiển thị với legend:

```text
checkout / ap
checkout / eu
catalog / ap
```

Khi click series đầu, `${__series.name}` có thể là `checkout / ap`. Giá trị này hữu ích khi **đặt title cho link** hay ghi chú, nhưng không nhất thiết phù hợp để truyền vào biến `service` của dashboard đích.

**Ví dụ sai:**

```text
/d/service-detail/service-detail?var-service=${__series.name}
```

Nếu series name là `checkout / ap`, dashboard đích có thể tìm service có tên **“checkout / ap”** và trả No data.

**Ví dụ phù hợp hơn:** lấy **field labels** tách biệt nếu thật sự có `service` và `region`:

```text
/d/service-detail/service-detail
  ?${__url_time_range}
  &var-service=${__field.labels.service}
  &var-region=${__field.labels.region}
```

> Các URL ví dụ được xuống dòng cho dễ đọc. Khi nhập vào Grafana, tạo **một URL hợp lệ trên một dòng** theo editor; kiểm tra URL cuối, escaping và tên biến của dashboard đích.

### 5.1. Field name không đồng nghĩa series name

Với một query Prometheus, **field name** trong data frame có thể là `Value`, trong khi series được hiển thị là `checkout / ap` nhờ labels hoặc legend format. Với Table SQL, field name có thể là `error_rate_pct`. Với Time series sau transformation, field name có thể trở thành `error_rate_pct {service="checkout"}` hoặc tên do editor tạo.

Vì vậy:

- `${__field.name}` trả thông tin về **field được click** theo data frame/editor.
- `${__series.name}` phản ánh **series đang hiển thị** khi ngữ cảnh hỗ trợ.
- `${__field.labels.service}` cố lấy label **service** nếu field metadata thực sự chứa nhãn đó.

Không thiết kế link bằng cách tách chuỗi display name tùy ý (`split("/")` trong URL, v.v.) nếu datasource đã cung cấp labels riêng. **Giữ labels là dữ liệu có cấu trúc** đáng tin hơn parsing lại tên trình bày.

## 6. Lấy nhãn series từ Prometheus đúng ngữ nghĩa

Giả định có counter `http_requests_total` với labels `environment`, `service`, `region` và `status`.

Một truy vấn request rate theo service và region:

```promql
sum by (service, region) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

Kết quả có thể chứa các series:

```text
{service="checkout", region="ap"}  → 260 requests/s
{service="checkout", region="eu"}  → 140 requests/s
{service="catalog", region="ap"}   → 900 requests/s
```

Khi field giữ labels `service` và `region`, link tương ứng:

```text
/d/service-region/service-region
  ?${__url_time_range}
  &var-service=${__field.labels.service}
  &var-region=${__field.labels.region}
```

**Lưu ý:** query ở trên cố định `environment="prod"` nhưng sau `sum by(service, region)`, label `environment` có thể **không còn nằm trong output series**. Vì vậy **`${__field.labels.environment}` có thể rỗng hoặc không được hỗ trợ**. Để truyền environment:
- Dùng **dashboard variable `${environment}`**, nếu dashboard thực sự chọn đúng environment và query dùng biến đó; hoặc
- Giữ `environment` ở tập labels kết quả bằng cách aggregate phù hợp nếu có lý do, rồi kiểm tra output.

**Đừng phát minh label mới từ tên dashboard.** Một query cố định prod và một dropdown đang ở staging là bất nhất phải sửa, không phải bù bằng hard-coded link.

### 6.1. Một nhãn có thể mất sau aggregation

Nếu PromQL sử dụng `sum by(service)`, label `region` không còn trong kết quả. Khi đó một link muốn drilldown theo region **không có thông tin cần thiết** từ series; nó không thể suy chính xác region chỉ dựa vào thời gian và service.

Giải pháp tùy mục tiêu:
1. Giữ region trong query `sum by(service, region)` khi cần drilldown theo region.
2. Link sang dashboard theo service và để người dùng chọn region ở đích.
3. Dùng một Table hoặc panel chi tiết khác có region để điều hướng.

Không cố đặt `var-region=ap` cố định cho mọi series khi giá trị không có trong dữ liệu.

## 7. Field name: chọn đúng metric khi panel có nhiều loại số đo

Một Table có các fields `requests`, `errors_5xx`, `error_rate_pct`, `p95_duration_ms`. Khi click:
- `${__field.name}` có thể cho biết cột được nhấp.
- `${__value.raw}` là giá trị trong cell đó.

Nếu người dùng click `error_rate_pct=4`, liên kết có thể dùng:

```text
/d/metric-explain/metric-explain
  ?${__url_time_range}
  &var-field=${__field.name}
  &var-value=${__value.raw}
```

Ví dụ này chỉ hữu ích nếu **dashboard đích thật sự có variables `field` và `value`**, đồng thời được thiết kế để giải thích metric. Không mặc định cứ thêm `var-field` vào URL là dashboard đích tự hiểu nên query metric nào.

**Không dùng tên field để xây một PromQL expression tùy ý từ URL**. Nếu người dùng có thể thao túng `field`, nó không phải danh sách metric được kiểm soát; cần thiết kế danh sách lựa chọn hoặc ánh xạ phía đích, bảo đảm quyền và cú pháp hợp lệ.

### 7.1. Những trường hợp name có thể thay đổi

- SQL query đổi alias `error_rate_pct` thành `error_pct`.
- Transformation **Organize fields** đổi tên/hide field.
- Query A và B đều trả cột `Value`.
- Prometheus legend format thay đổi theo labels.
- Panel chuyển từ Table sang Time series hoặc Reduce tạo field khác.

Để link bền:
- Ưu tiên **SQL aliases và metric naming ổn định**.
- Dùng matcher field override đủ hẹp.
- Tránh dựa trên **chỉ số field** khi có thể dùng tên.
- Kiểm thử URL sau mỗi thay đổi schema, transformations hoặc visualization.

## 8. Giá trị điểm: raw, numeric, text và time không thể thay thế tùy tiện

Một điểm trên Time series có thể có **timestamp** và **numeric value**. Một cell Table có thể là **string ID**, **route** hoặc **số**. Các biến liên quan tới điểm chỉ có ý nghĩa khi đúng loại.

| Biến | Ví dụ từ điểm lỗi checkout 14:10 | Dùng khi | Ngộ nhận cần tránh |
| --- | --- | --- | --- |
| `${__value.raw}` | `3.2` | Muốn truyền giá trị số gốc để xem/đối chiếu | Không phải `service` hay `status_code` nếu điểm đo error rate |
| `${__value.numeric}` | `3.2` nếu numeric | Đích cần số để hiển thị | Không chắc có số nếu cell là text/null |
| `${__value.text}` | Có thể hiển thị `3.2%` tùy formatter | Muốn đặt mô tả người đọc hiểu | Không dùng text đã format làm số đầu vào query |
| `${__value.time}` | Timestamp của datapoint nếu khả dụng | Liên kết gắn với sự kiện theo thời gian | Không có chắc trong bảng chỉ chứa aggregate |
| `${__field.name}` | `error_rate_pct` hoặc tên tương ứng | Muốn biết loại đo | Không phải giá trị được click |
| `${__field.labels.service}` | `checkout` nếu label tồn tại | Muốn biết đối tượng của series | Không phải tên field |

Ví dụ: `3.2` trên biểu đồ lỗi đang dùng unit **Percent (0–100)**, nhưng query phía sau có thể trả `0.032` và dùng **Percent (0–1)**. Nếu truyền `${__value.text}`, chuỗi kết quả có thể là `3.2%`; nếu truyền raw, có thể là `0.032`. Dashboard đích **không được tự suy đơn vị** chỉ từ một tham số `var-value`.

### 8.1. Timestamp của điểm khác time range dashboard

- **Điểm:** một mốc `14:10:00` trên Time series.
- **Dashboard:** toàn bộ `14:00–14:30`.
- **Rate window:** mỗi điểm có thể được tính từ `rate(...[5m])`, tức giá trị tại 14:10 tóm tắt dữ liệu vài phút trước đó.
- **Logs/traces:** sự kiện cụ thể có timestamps riêng, có thể có ingestion lag.

Vì vậy, lấy **`${__value.time}`** cho biết điểm nào đã được click, nhưng không tự tạo một khoảng từ–đến hợp lý để tra log. Nếu cần **“mở logs quanh spike”**, hãy dùng chức năng liên kết/Explore hỗ trợ chọn khoảng xung quanh điểm hoặc một dashboard đích được thiết kế nhận mốc và xác định cửa sổ theo quy tắc rõ. Không ghép thủ công biểu thức thời gian tùy ý vào URL rồi cho rằng mọi phiên bản Grafana sẽ tính toán nó.

## 9. Cùng một hàng Table: lấy thêm route, service và trace ID

Một trong những tính năng hữu ích nhất của Table data link là liên kết từ **một cell** nhưng đọc được **các fields khác thuộc cùng hàng** thông qua biến ngữ cảnh dữ liệu, khi visualization/phiên bản hỗ trợ.

Bảng đầu ra:

| service | route | region | status_code | duration_ms | trace_id |
| --- | --- | --- | ---: | ---: | --- |
| checkout | /payment | ap | 503 | 840 | `trace-abc-demo` |
| checkout | /cart | ap | 200 | 120 | `trace-def-demo` |

Tạo link trên field `status_code` hoặc `trace_id`; ý tưởng URL:

```text
/d/request-detail/request-detail
  ?${__url_time_range}
  &var-service=${__data.fields["service"]}
  &var-route=${__data.fields["route"]}
  &var-region=${__data.fields["region"]}
  &var-trace_id=${__data.fields["trace_id"]}
```

Khi click ô `status_code=503` ở hàng đầu, các giá trị mong đợi là `checkout`, `/payment`, `ap` và `trace-abc-demo` **nếu chúng thật sự nằm trong cùng data frame row**.

**Điều kiện cần:**

1. Mọi field được tham chiếu tồn tại sau query/transformations.
2. Các giá trị cùng row thực sự cùng một request/event, không bị join sai.
3. Tên fields khớp đúng **chữ hoa/chữ thường và alias** mà panel thấy.
4. URL được mã hóa đúng để `/payment`, khoảng trắng, ký tự `&` hoặc `?` trong giá trị không làm sai query string.
5. Dashboard đích có các variables tương ứng, có quyền phù hợp và không diễn giải ID giả thành trace thật.

### 9.1. Chọn field theo tên hay vị trí?

`${__data.fields["service"]}` phụ thuộc tên field, thường dễ đọc hơn `${__data.fields[0]}`. Nếu bạn thêm một cột `time` ở đầu Table, field index 0 có thể đổi nghĩa, làm link mang sai biến. Dùng index chỉ khi biết chính xác cấu trúc data frame **và đã kiểm thử lại sau thay đổi schema**.

### 9.2. Cùng hàng không phải cùng thực thể nếu join sai

Một Table có thể ghép Query A theo `(service, region)` và Query B theo `service`, khiến số lỗi/tên route bị lặp. Khi ấy `${__data.fields["region"]}` và `${__data.fields["errors_5xx"]}` có thể tồn tại trong cùng row **nhưng không cùng một phép đo có ý nghĩa**. Data link sẽ truyền dữ liệu “hợp lệ về cú pháp” nhưng sai nghiệp vụ.

Trước khi dựa vào same-row fields:
- Kiểm tra **join key có duy nhất**, grain và time bucket.
- Đối chiếu dữ liệu trong Explore/Inspect.
- Không chọn trace ID từ một bảng tổng hợp chỉ vì join được vào service.

## 10. Dashboard variable khác label của điểm được nhấp

Trong Grafana, một variable như `$service` thường phản ánh **lựa chọn toàn dashboard**. Một label như `${__field.labels.service}` phản ánh **series/field được nhấp**.

| Trạng thái | Dashboard variable `$service` | Series label `service` | Link nên lấy |
| --- | --- | --- | --- |
| Đang xem một service | checkout | checkout | Cả hai có thể trùng; vẫn xác nhận |
| Đang xem All services | All | checkout | **Label** nếu muốn đi vào checkout |
| Đang xem hai services | checkout + catalog | catalog | **Label** nếu muốn đi vào catalog |
| Series đã aggregate toàn bộ services | All | Không có `service` | Không thể tự suy một service cụ thể |
| Series có label nhưng dashboard variable không tồn tại | Không có | checkout | **Label**, nếu đích hỗ trợ |

**Quy tắc thiết kế:** nếu link nói **“Xem service được nhấp”**, hãy truyền **giá trị series/cell**. Nếu link nói **“Giữ toàn bộ phạm vi dashboard hiện tại”**, hãy truyền **dashboard variables**. Không dùng một link nhưng trộn hai ý định mà không phân biệt.

### 10.1. Tránh truyền hai giá trị đối nghịch cho cùng biến

Ví dụ URL có cả `var-service=All` và `var-service=checkout`. Tùy đích và cách xử lý URL, điều này có thể dẫn tới multi-value, chọn một giá trị hoặc tình trạng không mong muốn. Tạo **một quy tắc ưu tiên tường minh**:

- Link drilldown theo clicked series: chỉ truyền `var-service` từ **label/cell đã click**.
- Link “Xem cùng phạm vi”: giữ nguyên variable từ **dashboard**, không ghi đè theo một điểm.

Đối với multi-select, kiểm tra cách biểu diễn nhiều giá trị và xử lý All trên bản Grafana đang chạy.

## 11. Giữ time range: from/to và $__url_time_range

Một data link từ panel tổng quan sang dashboard chi tiết thường cần **giữ đúng khoảng thời gian đã chọn**. Cách dùng biến built-in phổ biến:

```text
/d/checkout-detail/checkout-detail
  ?${__url_time_range}
  &var-service=${__field.labels.service}
```

`${__url_time_range}` thường được dùng để sinh phần tham số **from/to** của phạm vi thời gian hiện tại trong bối cảnh hỗ trợ. Khi lắp URL, hãy kiểm tra:
- Đặt `?` **một lần** trước tham số đầu tiên.
- Các tham số tiếp theo phân cách bằng `&`.
- URL đích có query string sẵn hay không.
- Thời gian được truyền theo dạng mà đích chấp nhận; xem URL thực, không đoán.
- Nếu panel dùng **time override**, link mang time range nào? Đối chiếu phạm vi dashboard và panel thực trong editor/Inspect.

Có thể dùng biến `${__from}` và `${__to}` khi đích yêu cầu các tham số riêng, nhưng phải kiểm tra đơn vị/định dạng mà bản Grafana cung cấp. Tránh hard-code mốc cũ trong URL của dashboard trực ca.

### 11.1. Relative time và absolute time

Link dùng `Last 30 minutes` có thể có ý nghĩa **cửa sổ trượt** nếu giữ biểu thức tương đối; link tới incident ngày trước thường cần **khoảng tuyệt đối** để người khác thấy cùng sự kiện khi mở hôm sau. Cách chuyển sang absolute và các lựa chọn khi chia sẻ phụ thuộc tính năng của phiên bản; test bằng **reload URL tại thời điểm khác** khi độ ổn định lịch sử quan trọng.

### 11.2. Time picker không giống thời gian của điểm

Nếu bạn click điểm 14:10 trong dashboard `Last 24 hours`, truyền nguyên time range có thể mở quá nhiều logs. Khi mục tiêu là **drilldown chính xác quanh spike**, có thể:
1. Zoom dashboard tới cửa sổ liên quan rồi mới click link giữ time range.
2. Dùng tương tác mở Explore “around this point” hoặc chức năng tương tự **nếu được hỗ trợ**.
3. Thiết kế dashboard đích nhận `clicked_at` và chỉ xử lý thời gian theo quy tắc đã được kiểm chứng.

Không coi việc truyền `${__value.time}` đơn lẻ là đủ để thay thế from/to.

## 12. URL encoding: ký tự đặc biệt có thể làm link đổi nghĩa

Giá trị của label và field không phải lúc nào cũng đơn giản như `checkout`. Ví dụ:
- Route: `/checkout?promo=a&channel=web`.
- Service: `payment api`.
- Region/tag: `eu-west/blue`.
- Một label chứa ký tự `%`, `#` hoặc Unicode.

Nếu chèn thẳng vào query string:

```text
?var-route=/checkout?promo=a&channel=web
```

thì ký tự `&` có thể bị hiểu là **bắt đầu tham số URL mới**, không còn là một phần route. Data link phải **URL encode giá trị** trước khi đưa vào query parameters bằng cơ chế interpolation/formatter mà phiên bản hỗ trợ.

Ví dụ đường dẫn mong muốn có thể được biểu diễn ở query parameter dưới dạng:

```text
var-route=%2Fcheckout%3Fpromo%3Da%26channel%3Dweb
```

**Các bước kiểm thử:**
1. Dùng một route có dấu `/`, `?`, `&`, khoảng trắng và dấu Unicode nếu hệ thống có.
2. Xem URL đã tạo (chức năng preview hoặc Copy link khi có).
3. Mở dashboard đích và kiểm tra giá trị **giải mã ra đúng route gốc**.
4. Kiểm tra không bị encode hai lần: `%252F` khi cần `%2F` là một dấu hiệu.
5. Không tự áp một quy tắc chung “luôn encode toàn bộ URL”; chỉ encode **giá trị biến** khi chèn vào tham số, để cú pháp `?` và `&` của URL vẫn hoạt động.

Grafana có một số cú pháp **format options** khi nội suy biến; tên formatter và hỗ trợ cho built-in data-link variables cần xác minh ngay trong editor. Không chọn formatter chỉ theo cảm giác nếu đích nhận giá trị bị thay đổi.

## 13. Tạo data link trong panel editor: các bước chung

Thực hiện trên **bản sao dashboard** hoặc dashboard được phép chỉnh sửa.

1. Mở dashboard, chọn panel và **Edit**.
2. Kiểm tra query, Time range và visualization. Nếu các fields chưa có như mong đợi, xử lý datasource/transformations trước.
3. Chọn field cần có link trong **Field options** hoặc tạo **field override** với matcher đúng field; tìm mục **Data links** theo giao diện phiên bản.
4. Thêm link với **Title** mô tả hành động, ví dụ `Mở chi tiết service và region`.
5. Nhập **URL** sử dụng những biến có thật trong ngữ cảnh field/cell/point được nhấp.
6. Dùng menu **chọn biến** của editor nếu có thay vì nhớ mọi cú pháp thủ công.
7. Kiểm tra tùy chọn mở link (ví dụ mở tab mới hoặc một cú nhấp) nếu visualization/phiên bản cung cấp.
8. **Apply/Save**, chuyển sang View và **nhấp thử điểm/cell thực**.
9. Xem dashboard đích nhận đúng `from/to`, biến, tên field và giá trị; kiểm tra quyền người xem.
10. Sau khi thay query, field aliases, labels hoặc transformations, **thử lại link**.

**Lưu ý:** không phải mọi visualization đều có cùng cách click. Một số panel mở menu link khi click vào field/value; một số có tùy chọn **one-click** hoặc hành vi riêng. Không cho rằng chỉ cấu hình link là mọi khu vực của biểu đồ trở thành nút bấm.

### 13.1. Một link có title tốt giúp tránh nhầm ý định

So sánh:
- `Open`: không nói mở cái gì.
- `Xem chi tiết checkout`: tốt hơn, nhưng có thể sai nếu series là catalog.
- **`Xem service của chuỗi được nhấp`**: mô tả đúng hành vi.
- **`Tìm logs trong khoảng đang chọn`**: nêu rõ thời gian dùng scope dashboard, không hứa “quanh datapoint” nếu link không tự giới hạn.

## 14. Bài tập Time series: click theo service và region

Giả định có metric `http_requests_total` và labels như phần 6. Query request rate được tính ở PromQL, **Time series** hiển thị mỗi tổ hợp `(service, region)`.

**Mục tiêu:** click vào series `catalog / ap` sẽ mở dashboard chi tiết với:
- `var-service=catalog`.
- `var-region=ap`.
- Time range đang xem.
- Không kế thừa nhầm `Service=All` thành filter của đích.

Mẫu URL:

```text
/d/service-region/service-region
  ?${__url_time_range}
  &var-service=${__field.labels.service}
  &var-region=${__field.labels.region}
```

Thử nghiệm tối thiểu:

| Tình huống click | Giá trị mong đợi ở đích |
| --- | --- |
| Series checkout / ap | service=checkout, region=ap |
| Series checkout / eu | service=checkout, region=eu |
| Series catalog / ap | service=catalog, region=ap |
| Dashboard variable Service=All, click checkout / ap | Vẫn **checkout / ap** |
| Query đổi thành `sum by(service)` | Không giả định còn region; link cần sửa |
| Time picker đổi sang một incident cũ | Đích phải mở cùng khoảng liên quan |

**Không dùng** `${__value.raw}` để truyền `var-service`: ở Time series này raw value là **requests/s**, không phải tên dịch vụ.

### 14.1. Nhãn service có thể không nằm trong tên legend

Nếu legend format chỉ hiển thị `{{region}}`, series name có thể là `ap`, trong khi labels vẫn gồm `service=checkout`. Dùng `${__series.name}` làm service sẽ sai. Đó là một lý do quan trọng để ưu tiên **field labels** khi cần chọn một dimension.

## 15. Bài tập Table: click một giá trị, truyền các field cùng hàng

Giả định SQL query trả dữ liệu:

```sql
SELECT
  service,
  region,
  route,
  COUNT(*) AS requests,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) AS errors_5xx,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) / NULLIF(COUNT(*), 0),
    2
  ) AS error_rate_pct
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND environment = 'prod'
GROUP BY service, region, route
ORDER BY errors_5xx DESC, service, region, route;
```

Schema `http_request_events` là giả định. Query tạo **mỗi hàng cho một `(service, region, route)`**; có count/tỷ lệ cho cùng tập responses. `error_rate_pct` là phần trăm **0–100**.

**Mục tiêu:** khi click cell `errors_5xx` của `route=/payment`, mở dashboard theo **đúng service, region, route** của hàng ấy:

```text
/d/route-detail/route-detail
  ?${__url_time_range}
  &var-service=${__data.fields["service"]}
  &var-region=${__data.fields["region"]}
  &var-route=${__data.fields["route"]}
```

Các kiểm tra:
- Click ở **cột `errors_5xx`** và **cột `error_rate_pct`** của cùng hàng có truyền **cùng service/region/route** không?
- Đổi sort Table: data link còn lấy **cùng hàng** sau khi sắp xếp không?
- Thêm transformation **Organize fields** đổi alias `route` thành `http_route`: URL tham chiếu `route` có còn hợp lệ không?
- Một giá trị `route=/checkout?promo=a&channel=web` có được encode đúng không?
- Với hàng null hoặc field thiếu, đích có rõ trạng thái không, hay chuyển tới service/route sai?

**Không gán** `${__value.raw}` làm route khi link nằm trên cột `errors_5xx`; raw value khi đó là **số lỗi**, không phải chuỗi route.

## 16. Bài tập Stat/Gauge: giá trị đã reduce không phải một điểm gốc

Một Stat panel có thể giảm Time series bằng `Last`, `Last non-null`, `Mean` hoặc `Total`. Giá trị đang hiện có thể là **kết quả tổng hợp của nhiều điểm**, không phải một datapoint raw riêng.

Nếu link dùng `${__value.raw}` từ Stat:

- Nó có thể là **giá trị sau reducer**, ví dụ `3,2%` ở cuối chuỗi hoặc một số trung bình.
- `${__value.time}` có thể **không tương ứng một điểm có timestamp duy nhất**, đặc biệt với reducer Mean/Total.
- Nhãn series/field có thể còn hoặc bị thay đổi do transformations.
- Nếu reducer `Last non-null` bỏ qua một khoảng No data, một ô Stat có thể hiển thị **giá trị cũ**.

**Thiết kế phù hợp:** data link từ Stat thường tốt cho **“Mở dashboard chi tiết với cùng time range và service”**. Nếu mục tiêu là **“Mở logs quanh một spike cụ thể”**, Time series với điểm tương ứng hoặc một bảng events có timestamp rõ thường phù hợp hơn.

### 16.1. Một câu hỏi để kiểm tra tính đúng đắn

Người dùng click Stat `p95 = 850 ms`. Nếu link truyền `var-latency=850` đến dashboard logs, hệ thống logs có biết tìm **request nào** không? **Không**, vì p95 là thống kê của một phân phối, không chỉ định một request/trace duy nhất. Cần **exemplar, trace ID hoặc sự kiện tương quan thật** nếu muốn mở một trace cụ thể.

## 17. Loki: liên kết từ log row sang trace khi có ID thật

Một ứng dụng có thể ghi log JSON chứa trường `trace_id`:

```json
{
  "service_name": "checkout",
  "route": "/payment",
  "status_code": 503,
  "trace_id": "0123456789abcdef0123456789abcdef",
  "message": "upstream timeout"
}
```

Giả định query LogQL:

```logql
{service_name="checkout"} | json | __error__=""
```

Khi log được parse và có field/label `trace_id`, Grafana có thể cho phép liên kết từ ID sang Tempo qua **derived fields, trace correlation** hoặc data link được cấu hình theo plugin/phiên bản.

**Không mặc định** mọi log panel đều có data link theo `${__data.fields["trace_id"]}`; biến đó dành cho trường hợp data frame/visualization thật sự cung cấp field cùng hàng. Nếu đang xem raw Logs view mà các thuộc tính chỉ nằm trong chuỗi `Line`, cần **parser/derived field** hoặc một Table phù hợp để trích xuất trước.

### 17.1. Link qua dashboard chi tiết, không tự chế Explore URL phức tạp

Một phương án ít phụ thuộc chi tiết URL của Tempo là link sang **dashboard chi tiết** có biến `trace_id`:

```text
/d/trace-handoff/trace-handoff
  ?${__url_time_range}
  &var-trace_id=${__data.fields["trace_id"]}
```

Dashboard đích chỉ có ý nghĩa nếu nó đã **được thiết kế để nhận trace ID** và có cơ chế mở đúng datasource Tempo. Với tính năng tích hợp chính thức, sử dụng **derived fields/trace links** thường đáng tin hơn việc tự ghép một URL Explore dài chứa JSON state.

**Bảo mật:** trace ID, log line hoặc service name có thể không phải secret nhưng vẫn cần kiểm tra quyền/tenant và chính sách chia sẻ. Không nội suy **authorization token, cookie, email hoặc raw log message nhạy cảm** vào URL.

## 18. Tempo: phân biệt trace ID, span ID, field names và sampled data

Tempo giúp xem traces/spans và các attributes đã instrument. Một trace ID dùng để mở **một trace cụ thể**; span ID định danh **một span trong trace**. Nếu link từ một bảng spans, cần xác nhận đang dùng ID nào.

| Field | Ví dụ | Ý nghĩa | Link phù hợp |
| --- | --- | --- | --- |
| `trace_id` | Chuỗi hex của một trace thật | Trace cụ thể | Mở đúng trace khi datasource/tenant hỗ trợ |
| `span_id` | Chuỗi hex ngắn hơn | Một span trong trace | Chỉ định thêm trace context khi cần |
| `service.name` | checkout | Tên dịch vụ trong resource/span attributes | Filter service-level, không định danh trace |
| `duration_ms` | 840 | Thời lượng của span/trace theo định nghĩa | Tham khảo giá trị, không định danh request |
| `status_code` | 503 | HTTP response status nếu được instrument đúng | Lọc thuộc tính, không tự tạo trace ID |

Ví dụ TraceQL minh họa tìm traces theo service khi instrumentation hỗ trợ:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Query này không tạo **một trace đại diện duy nhất cho mọi request**. Nếu một Table chứa số liệu **p95 latency** theo service, không thể dùng `${__value.raw}` như trace ID để mở Tempo.

Một link đúng phải xuất phát từ **trace ID thực được gắn với sự kiện hoặc exemplar**, và việc mở trace cần tôn trọng sampling, retention, tenant và quyền truy cập.

## 19. Mối quan hệ giữa data link, panel link, dashboard link và Explore

| Loại liên kết | Ngữ cảnh sử dụng | Ưu thế | Hạn chế cần nhớ |
| --- | --- | --- | --- |
| **Data link** | Click field/cell/point trong visualization | Có thể dùng label, field name, value và time tùy ngữ cảnh | Không phải mọi visualization có mọi biến hoặc cùng click behavior |
| **Panel link** | Menu hoặc tiêu đề của một panel | Dễ cung cấp tài liệu/runbook hay dashboard liên quan | Thường không có một datapoint cụ thể để lấy `__value.raw` |
| **Dashboard link** | Điều hướng giữa dashboards | Phù hợp liên kết tổng quan → chi tiết, có tùy chọn giữ context | Không tự biết series đang được click trong một panel |
| **Explore / logs / trace integration** | Điều tra query, log hoặc trace | Có thể giữ query/nguồn dữ liệu theo khả năng tích hợp | URL state/biến có thể khác giữa phiên bản và plugin |
| **External runbook link** | Mở tài liệu vận hành được phép | Hướng dẫn xử lý sự cố rõ | Cần quyền và hạn chế truyền dữ liệu nhạy cảm |

**Quyết định nhanh:** muốn mở một dashboard chung từ tiêu đề trang, dùng **dashboard link**; muốn mở thông tin liên quan đến **một series/cell cụ thể**, dùng **data link**; muốn đi từ một log có trace ID sang Tempo, ưu tiên **cơ chế correlation/derived fields** có sẵn nếu môi trường hỗ trợ.

Đừng đặt link có title **“Open clicked trace”** trong panel không thực sự có trace ID.

## 20. Transformations có thể đổi tên field, labels và cấu trúc hàng

Data links phụ thuộc vào **data frame mà panel thật sự render**, không chỉ phụ thuộc cột/labels của query gốc.

| Transformation hoặc thay đổi | Điều có thể đổi | Hậu quả với link |
| --- | --- | --- |
| **Organize fields** | Tên hiển thị, thứ tự hoặc field bị ẩn | `${__field.name}` và tham chiếu same-row theo tên/index cần kiểm tra |
| **Labels to fields** | Labels được chuyển thành fields; frames có thể merge | `${__field.labels.service}` có thể không còn giống trước |
| **Join by field** | Hàng, fields, khóa liên kết | Một route và trace ID có thể bị ghép nhầm nếu khóa không unique |
| **Group by / Reduce** | Grain và số rows; tổng hợp giá trị | `${__value.raw}` là aggregate, không phải request event |
| **Filter fields / Filter data** | Bỏ cột hoặc hàng | Biến `${__data.fields["route"]}` có thể thiếu |
| **Convert field type** | Number thành string/time hoặc ngược lại | `${__value.numeric}` không còn phù hợp |
| **SQL alias / legend format** | Field name/series name | Regex override hoặc link theo tên có thể ngừng khớp |
| **Dashboard variable multi-select** | Số series/rows và filter scope | Link lấy `$service` khác link lấy clicked label |

### 20.1. Ví dụ một sai lầm sau Join by field

Query A trả `service, region, requests`, Query B trả `service, trace_id` với nhiều trace IDs cho mỗi service. Join theo `service` có thể nhân số hàng, rồi link trên `requests` truyền một `trace_id` **có vẻ thuộc cùng hàng** dù nó không phải trace của toàn bộ lượng request được đếm.

Trong một dashboard điều tra:
1. Đừng gắn một **trace ID ngẫu nhiên** vào một hàng aggregate chỉ vì join được theo service.
2. Cần một **event key/request ID** thực nếu muốn đối chiếu một–một.
3. Giữ aggregation phục vụ metrics và event/trace listing phục vụ drilldown riêng khi cần.
4. Kiểm tra **row count, join uniqueness và timestamps** trong Inspect trước khi dùng same-row variables.

## 21. Giá trị thiếu, labels không có và lỗi URL âm thầm

Không phải lần click nào cũng có đầy đủ các biến:

- Query đã aggregate bỏ `region` → `${__field.labels.region}` không có giá trị.
- Table không có `Time` → `${__value.time}` có thể vắng hoặc không xác định.
- Numeric field có `null` → `${__value.raw}` có thể không có giá trị hữu ích.
- Cột `trace_id` được ẩn/loại bởi transformation → `${__data.fields["trace_id"]}` không còn sẵn có trong ngữ cảnh.
- Dashboard variable `$service` là `All` → nếu link chờ một service cụ thể, không thể suy từ lựa chọn All.
- Link đích không có variable tên `service` → tham số `var-service` có thể bị bỏ qua.
- Link đích có yêu cầu quyền khác → click dẫn tới trang không có data hoặc bị từ chối.

**Không xử lý bằng cách điền string `unknown` vào mọi tham số.** Một dashboard đích nhận `service=unknown` có thể trông giống một service thật nhưng trả No data mà không giải thích được.

Cách làm tốt:
1. Thiết kế link chỉ trên **những fields đã có dữ liệu định danh**.
2. Dùng title/description cho biết link yêu cầu `service`/`route`/`trace_id`.
3. Có liên kết tổng quát hơn nếu thiếu dimension, ví dụ dashboard service-level thay vì route-level.
4. Kiểm tra null/No data trong nguồn và data frame.
5. Không tự biến link lỗi thành **“không có sự cố”**.

## 22. Bảo mật và kiểm soát điều hướng

URL chứa các biến nội suy là **đầu vào có thể quan sát, sao chép và đôi khi chỉnh sửa được**, không phải ranh giới bảo mật. Một người có URL có thể thay tham số `var-service` hoặc `var-tenant`.

Do đó:

- **RBAC và datasource permissions** phải áp ở đích. Không coi dashboard variable là cách cô lập dữ liệu tenant.
- Không truyền **API token, mật khẩu, cookie, access key, authorization header** hoặc dữ liệu cá nhân không cần thiết trong URL.
- Khi truyền `trace_id`, `user_id`, `IP` hoặc nội dung log, kiểm tra **phân loại dữ liệu, quyền người xem và retention**.
- Với **external URLs**, xem domain đích có được tổ chức phê duyệt không, và link có vô tình đưa thông tin nội bộ vào query string cho bên thứ ba không.
- Nếu user-controlled values được chèn vào URL, phải bảo đảm **encoding và kiểm soát destination** để tránh URL injection/open redirect hoặc phá cú pháp.
- Thử bằng tài khoản **người xem thực**, không chỉ tài khoản tác giả có quyền cao.
- Nếu dashboard được provisioning/Git quản lý, thay đổi links qua **nguồn cấu hình được phép**, không sửa trực tiếp rồi để bản provision ghi đè.

**Nguyên tắc:** data link truyền **ngữ cảnh tiện lợi**, còn quyền truy cập phải được thực thi bởi hệ thống đích.

## 23. Case study: click sai series làm mất 20 phút điều tra

Một nhóm SRE có Time series hiển thị 5xx rate cho ba chuỗi:

```text
checkout / ap
checkout / eu
catalog / ap
```

Dashboard đang chọn `Service = All`, `Environment = prod` và `Last 30m`. Lúc 14:10, chuỗi `checkout / ap` tăng lên **3,2%**. Data link ban đầu:

```text
/d/service-detail/service-detail
  ?var-service=${__series.name}
  &var-region=${region}
```

Kết quả:
- `var-service` nhận `checkout / ap`, không khớp service `checkout`.
- `${region}` là **dashboard variable**, vẫn đang chọn `All`, không phải `ap` của clicked series.
- Link không truyền time range nên dashboard chi tiết dùng thời gian mặc định khác.

Nhóm vận hành mở được dashboard nhưng không thấy lỗi; họ tưởng metric ban đầu là spike ảo. Sau khi đối chiếu query gốc, phát hiện link đã làm mất ba phần ngữ cảnh.

Nhóm sửa:

```text
/d/service-detail/service-detail
  ?${__url_time_range}
  &var-service=${__field.labels.service}
  &var-region=${__field.labels.region}
```

Sau đó kiểm tra click **cả ba series**, lựa chọn `Service=All` và `Service=checkout`, time range tương đối/tuyệt đối, URL encoding và tài khoản chỉ có quyền Viewer. Các giá trị được xác minh bằng Inspect và so với labels gốc.

**Bài học:** một URL có thể đúng cú pháp và mở trang thành công nhưng **sai đối tượng hoặc sai thời gian**. Kiểm thử phải chứng minh **đích nhận đúng dữ liệu của điểm/cell vừa nhấp**, không chỉ chứng minh “click có phản hồi”.

## 24. Thực hành từng bước trong Grafana

Bài thực hành thực hiện trên **dashboard được phép sửa hoặc bản sao học tập**. Không cần tạo user/trace giả trong production. Nếu môi trường thiếu một datasource/feature, mô tả rõ giới hạn thay vì khẳng định đã có tích hợp.

### Bước 1 — Xác định điều tra từ đâu đến đâu

Chọn một Time series request rate hoặc 5xx rate theo `(service, region)`. Mục tiêu: **nhấp series mở dashboard chi tiết cùng service/region/time range**. Ghi bộ filters và mốc sự kiện thực tế.

### Bước 2 — Kiểm chứng labels trong Explore

Chạy PromQL tương đương phần 6 trong Explore, xem output series. Xác nhận field thật sự có `service` và `region`. Nếu query chỉ `sum by(service)`, chưa đủ region để tạo link theo vùng.

### Bước 3 — Tạo Data link

Trong Panel editor, vào Data links/field override tương ứng. Tạo title `Xem service và region được nhấp`, URL gồm:

```text
/d/service-region/service-region?${__url_time_range}&var-service=${__field.labels.service}&var-region=${__field.labels.region}
```

Thay UID/slug dashboard theo đích thực có sẵn và kiểm chứng URL encoding. Không dùng chính ví dụ UID như một dashboard chắc chắn tồn tại.

### Bước 4 — Nhấp và kiểm tra URL cuối

Chọn điểm thuộc `checkout / ap`, `checkout / eu` và `catalog / ap`. Ghi:
- Series nào được nhấp.
- Giá trị link cho service/region.
- `from/to` mà dashboard đích nhận.
- Time range/query của đích.
- Link có chạy với tài khoản Viewer không.

### Bước 5 — Đối chiếu value và time

Tạo link thử nghiệm thứ hai có các biến `${__value.raw}`, `${__value.time}` và `${__field.name}` đưa vào dashboard demo có chỗ hiển thị chúng, nếu môi trường hỗ trợ. Ghi rõ **value đo cái gì và đơn vị gì**, không dùng nó làm ID request. So điểm 14:10 với time range `Last 30m` để thấy hai ngữ cảnh khác nhau.

### Bước 6 — Tạo Table có same-row context

Dùng dữ liệu SQL demo hoặc bảng thật có `service, region, route, errors_5xx`. Thêm data link trên `errors_5xx` đọc `${__data.fields["service"]}`, `${__data.fields["region"]}` và `${__data.fields["route"]}`. Thử đổi sort và xác minh link vẫn đúng hàng.

### Bước 7 — Thử alias và transformation

Trong bản thực hành, đổi `route` thành `http_route` bằng query alias hoặc transformation được phép. Quan sát link cũ có mất giá trị không. Sửa tham chiếu theo **field name thật sau xử lý**, rồi đọc lại.

### Bước 8 — Thử multi-select và All

Chọn `Service=All` rồi click một series checkout. Xác nhận link **đi vào checkout**, không giữ All khi mục tiêu là clicked service. Chọn nhiều services, thử một link riêng có mục tiêu giữ toàn bộ scope và xem cơ chế truyền multi-value của đích.

### Bước 9 — Thử một giá trị có ký tự đặc biệt

Với route chứa `?` hoặc `&`, kiểm tra URL encode và giá trị route ở dashboard đích. Không gắn raw log message chưa kiểm soát vào URL.

### Bước 10 — Kiểm tra Loki và Tempo

Nếu Loki có trace ID thật, thử derived field/trace link hoặc một Table data link tương ứng. Mở Tempo và kiểm tra ID, tenant và time range, không chỉ thấy trang Trace view mở. Nếu trace không được tìm thấy, kiểm tra sampling/retention/ingestion trước khi kết luận link sai.

### Bước 11 — Lưu, reload và kiểm thử quyền

Lưu dashboard theo quyền, reload và thử lại link sau thay đổi. Với dashboard quản lý bằng Git/provisioning, thực hiện qua nguồn đúng quy trình. Dùng tài khoản Viewer có quyền tương ứng để xác minh không có URL/data leakage.

## 25. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/sửa |
| --- | --- | --- |
| Link mở đúng dashboard nhưng “No data” | Truyền series name `checkout / ap` làm service | Dùng `${__field.labels.service}` khi có |
| Click checkout mà dashboard đích vẫn lọc All | Link dùng `$service` thay vì label điểm | Dùng clicked label/row để drilldown |
| Region rỗng trong link | Query đã loại label region bằng aggregation | Giữ label trong query hoặc bỏ filter vùng ở đích |
| Link chứa chữ `Value` thay vì tên metric | `${__field.name}` là field generic | Dùng alias/metadata hoặc dashboard variable phù hợp |
| Click cột errors nhưng route nhận `160` | Dùng `${__value.raw}` thay vì same-row route | Dùng `${__data.fields["route"]}` |
| Same-row field không tìm thấy | Alias/Organize fields/Filter fields đổi field | Xem fields sau transformations trong Inspect |
| Link lấy sai hàng sau Join | Khóa join N:M, grain không đúng | Sửa join/grain trước khi tạo link |
| Link không truyền được thời gian của click | Panel/reducer không có datapoint time | Dùng Time series hoặc field Time; kiểm tra `__value.time` |
| Đích mở Last 1h thay vì incident | URL thiếu `from/to` hoặc `__url_time_range` | Kiểm tra URL thực và time picker |
| Route có dấu `&` bị cắt | Value chưa được URL encode | Kiểm tra escaping và URL decode tại đích |
| Giá trị 0.032 hiển thị 0.032% | Thang 0–1 được dùng như 0–100 | Xác minh raw value và percent formatter |
| Link sang Loki không có logs | Labels/time range sai hoặc ingest lag | Explore theo datasource, label names và timestamps |
| Link Tempo không thấy trace | ID không thật, tenant/sampling/retention | Kiểm tra trace ID thực và quyền/coverage |
| Người xem gặp 403 | Thiếu quyền dashboard/datasource đích | Cấp quyền theo quy trình, không nhúng token |
| Link hoạt động khi tác giả xem nhưng Viewer không | Tác giả có quyền rộng hơn hoặc dữ liệu nhạy cảm | Kiểm thử Viewer, RBAC và datasource permissions |
| Sau deploy link ngừng hoạt động | Query alias/labels/dashboard UID thay đổi | Kiểm thử hồi quy và cập nhật source provisioning |
| Kết quả sai khi `Service=All` | Trộn dashboard variable với clicked label | Tách link “giữ scope” và link “drilldown điểm” |

## 26. Checklist trước khi phát hành data link

- [ ] Tôi biết link được nhấp từ **Time series, Table, Stat hay một panel khác**.
- [ ] Link lấy **đúng lớp ngữ cảnh**: dashboard, series/field, datapoint hoặc same-row.
- [ ] Nếu link cần service/region, labels/fields đó **thật sự tồn tại** trong output.
- [ ] Tôi không dùng **series name** thay cho **service ID** khi legend chứa nhiều labels.
- [ ] Tôi phân biệt **field name** với giá trị trong field.
- [ ] Tôi không nhầm **`${__value.raw}`** với route, trace ID hoặc request ID khi clicked field là metric numeric.
- [ ] Tôi hiểu **`${__value.time}`** là thời gian điểm (nếu có), không tự là time range dashboard.
- [ ] Các trường `${__data.fields["..."]}` thực sự nằm **cùng row có ý nghĩa** sau transformations.
- [ ] Query không vô tình bỏ label mà link cần khi aggregate.
- [ ] Nếu cần giữ scope tổng quan, các **dashboard variables** được truyền đúng; nếu drilldown, clicked value được ưu tiên rõ.
- [ ] Time range `from/to` được giữ theo mục tiêu và không bị panel override âm thầm thay nghĩa.
- [ ] Các giá trị chứa `/`, `?`, `&`, khoảng trắng hoặc Unicode **được URL encode**.
- [ ] Link có **title mô tả đúng hành động**, không hứa một trace cụ thể khi không có trace ID.
- [ ] Dashboard đích có **variables tương ứng**; không tự suy URL param sẽ tạo bộ lọc.
- [ ] Không truyền secrets, raw log nhạy cảm hoặc thông tin định danh không cần thiết.
- [ ] Quyền xem dashboard/datasource/tenant được kiểm tra từ tài khoản Viewer.
- [ ] Đã thử **nhiều series, nhiều hàng, time range khác nhau, All/multi-select, null và No data**.
- [ ] Sau Save/reload/provisioning, URL cuối cùng vẫn chuyển **đúng service, region, time và nguồn dữ liệu**.

## 27. Bài tập tự đánh giá và đáp án định hướng

**Câu hỏi 1 — series name và label:** Một series hiển thị `checkout / ap`, nhưng dashboard đích chỉ nhận `service=checkout` và `region=ap`. Vì sao `${__series.name}` không phù hợp để truyền vào `var-service`? Nêu biến ngữ cảnh cần có và điều kiện chúng hoạt động.

**Câu hỏi 2 — field name và value:** Trong Table có cột `errors_5xx=160`, `route=/payment`. Khi click cell 160, `${__field.name}` và `${__value.raw}` có ý nghĩa gì? Làm sao lấy route cùng hàng?

**Câu hỏi 3 — dashboard variable:** Bộ lọc dashboard `Service=All`, nhưng bạn click series `catalog / ap`. Nếu link có title “Xem service được nhấp”, phải truyền `All` hay `catalog`? Vì sao?

**Câu hỏi 4 — thời gian:** Dashboard đang xem `Last 24 hours`, người dùng click điểm lúc 14:10. Phân biệt `${__value.time}` với `${__url_time_range}`. Vì sao một link giữ 24 giờ có thể quá rộng khi tra logs quanh spike?

**Câu hỏi 5 — URL encoding:** Route `/checkout?promo=a&channel=web` được chèn vào `var-route` mà không encode. URL đích có thể bị diễn giải sai ra sao? Hãy mô tả cách kiểm thử.

**Câu hỏi 6 — transformations:** Query SQL đổi alias `route` thành `http_route`; panel thêm Organize fields. Những tham chiếu link nào cần xem lại và tại sao dùng field index có thể kém ổn định?

**Câu hỏi 7 — trace ID:** Một Stat hiển thị p95 latency `850 ms`; người dùng muốn “Mở trace chậm nhất”. Có thể dùng `${__value.raw}` làm trace ID không? Cần thêm bằng chứng/instrumentation nào?

### 27.1. Đáp án định hướng

1. Series name là **chuỗi hiển thị kết hợp service và region**. Khi output còn metadata labels, dùng `${__field.labels.service}` và `${__field.labels.region}`; xác minh trong Inspect/field metadata.
2. `${__field.name}` là tên field, ví dụ `errors_5xx`; `${__value.raw}` là `160`. Dùng `${__data.fields["route"]}` khi Table cung cấp cùng-row context.
3. Dùng **catalog**, vì link mô tả **series được click**. `All` chỉ là lựa chọn tổng dashboard.
4. `${__value.time}` chỉ mốc điểm nếu có, còn `${__url_time_range}` truyền phạm vi thời gian đang xem. Khi tra sự cố, cần một cửa sổ phù hợp quanh spike hoặc zoom trước khi drilldown.
5. Dấu `&` có thể bị hiểu thành query parameter mới, làm route bị cắt. Encode giá trị và xác minh route được giải mã đúng ở đích.
6. Cần kiểm tra `${__data.fields["route"]}`, field overrides và mọi link phụ thuộc name; index có thể đổi khi thêm/ẩn/reorder columns.
7. **Không**: p95 là số đo tổng hợp, không phải trace ID. Cần trace ID thật từ exemplar, log, span/search result hoặc một correlation đã được instrument và kiểm tra.

**Ghi nhớ:** **Data link đáng tin phải lấy đúng dữ liệu từ đúng đối tượng vừa nhấp**. Tên series dùng để trình bày, **labels và fields** mang ngữ cảnh có cấu trúc, **value/time** xác định điểm hoặc cell, còn **dashboard variables** xác định phạm vi tổng. Hãy kiểm tra các lớp này sau query/transformations, bảo toàn time range, mã hóa URL và xác minh quyền truy cập trước khi dùng một cú nhấp để đưa ra kết luận điều tra.

