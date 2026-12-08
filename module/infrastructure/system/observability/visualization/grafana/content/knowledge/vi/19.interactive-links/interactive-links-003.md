# Truyền thời gian và lựa chọn biến sang điểm đến

> **Chương:** Liên kết tương tác  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một dashboard Grafana hiển thị checkout có tỷ lệ HTTP 5xx tăng đột biến. Người trực ca bấm link sang dashboard chi tiết, nhưng trang đích mở **30 phút gần nhất** thay vì khoảng thời gian sự cố, biến **service** quay về **All**, và dashboard đang chọn **staging** lại mở dữ liệu của **production**. Link vẫn mở được, nhưng người dùng đã mất ngữ cảnh quan trọng nhất để điều tra.

Một liên kết observability hữu ích cần truyền đúng hai nhóm trạng thái:

1. **Time range:** mốc bắt đầu/kết thúc, tương đối hay tuyệt đối, timezone và thời điểm của sự kiện nếu có.
2. **Dashboard variable selections:** environment, cluster, service, namespace, route hoặc các lựa chọn đang hoạt động trên dashboard nguồn.

Grafana hỗ trợ truyền trạng thái này qua **Dashboard links, Panel links và Data links**, sử dụng các tham số URL như from, to, timezone và var-name. Các built-in variables như `${__url_time_range}`, `${__from}`, `${__to}`, `${__all_variables}` giúp tạo liên kết theo ngữ cảnh. Tuy nhiên, dashboard đích phải có **biến tương thích và query thực sự tham chiếu chúng**; việc chỉ thấy giá trị trong URL không bảo đảm panel đã lọc đúng.

**Sau bài học, người học có thể:** cấu hình dashboard link giữ time range và template variables; tạo data link từ Table/Time series; phân biệt giữ toàn bộ lựa chọn với chỉ truyền giá trị được click; kiểm tra Multi-value/All; xử lý relative/absolute time; giữ environment/cluster khi mở logs hoặc traces; đọc URL đã nội suy và chứng minh query đích nhận đúng state.

## 1. Mô hình: từ trạng thái nguồn tới truy vấn đích

~~~mermaid
flowchart TD
    S["Dashboard nguồn"] --> T["Time picker: from / to"]
    S --> V["Template variables: environment / cluster / service"]
    T --> L["Dashboard link / Panel link / Data link"]
    V --> L
    L --> U["URL: from, to, timezone, var-*"]
    U --> D["Dashboard đích"]
    D --> DV["Biến đích nhận giá trị"]
    D --> Q["Query tham chiếu biến và time range"]
    DV --> Q
    Q --> R["Metrics / Logs / Traces đúng scope"]
~~~

Quy trình đúng có bốn bước:

1. Dashboard nguồn có trạng thái rõ ràng: time range và lựa chọn variables.
2. Link chuyển trạng thái bằng URL parameters hoặc tùy chọn Include current values của Grafana.
3. Dashboard đích nhận các tham số vào đúng variables, cùng khoảng thời gian.
4. Queries của panels đích sử dụng các variables đó và truy vấn đúng data source/labels.

Nếu bước 2 truyền đúng nhưng bước 3 có tên biến khác, trạng thái có thể bị bỏ qua. Nếu bước 3 nhận đúng nhưng query không tham chiếu biến, panel vẫn hiển thị dữ liệu rộng hơn. Nếu đích không có quyền đọc datasource, link không thể tạo quyền mới.

### Phân biệt những thứ được truyền

| Thành phần | Ví dụ URL | Ý nghĩa |
|---|---|---|
| Time range | from=now-1h&to=now | Một giờ tương đối tính từ lúc mở |
| Absolute time | from=1796706000000&to=1796709600000 | Hai epoch timestamps tính bằng milliseconds |
| Variable | var-service=checkout | Giá trị của dashboard variable có Name là service |
| Multi-value | Hai tham số var-service lặp lại | Hai giá trị được chọn cho biến Multi-value |
| Timezone | timezone=utc hoặc timezone được hỗ trợ | Cách hiển thị mốc thời gian ở dashboard đích |
| Dashboard identity | /d/<uid>/<slug> | Định danh dashboard đích bằng UID |

Các UID và epoch trong ví dụ là **minh họa**, không phải dashboard hay sự kiện thực có sẵn trong workspace.

## 2. Ba loại link và lựa chọn phù hợp

| Loại link | Đặt ở đâu | Truyền trạng thái gì? | Phù hợp khi |
|---|---|---|---|
| **Dashboard link** | Dashboard settings → Links | Có thể Include current time range và current template variable values | Từ overview sang dashboard khác; không phụ thuộc data point |
| **Panel link** | Panel options → Links | Có thể thêm URL parameters và built-in variables | Từ một panel sang trang chi tiết chung của panel |
| **Data link** | Field/series/value trong visualization | Có thể truyền current variables, time range và giá trị vừa click | Đi sâu vào đúng service, route, pod hoặc trace liên quan |

### Chọn theo câu hỏi vận hành

- Muốn mở **dashboard chi tiết với đúng environment, cluster, service và thời gian đang chọn** → Dashboard link có Include current values.
- Muốn từ một panel traffic mở **dashboard logs cùng service/time range** → Panel link hoặc Data link, tùy có cần giá trị click không.
- Muốn click hàng checkout trong Table để mở **chính checkout** → Data link lấy field cùng hàng.
- Muốn dashboard vẫn mở được khi panel không có dòng/điểm → Dashboard link hoặc Panel link không phụ thuộc datapoint.
- Muốn chuyển sang hệ thống bên ngoài → URL tường minh, map đúng tham số mà hệ đích hiểu; không mặc định hệ ngoài hiểu Grafana variables.

**Data link không tự là cross-filtering.** Data link thường mở URL/đích khác; cross-filtering thay đổi filter state trên dashboard hiện tại. Hai thao tác có thể xuất hiện trong cùng panel nhưng cần kiểm thử riêng.

## 3. Chuẩn bị dashboard nguồn và đích

Giả sử lab có hai dashboard:

| Dashboard | UID giả định | Variables |
|---|---|---|
| **Service overview** | LAB-OVERVIEW | environment, cluster, service |
| **Service details** | LAB-DETAILS | environment, cluster, service |

Các UID chỉ dùng để minh họa URL. Trong hệ thật, lấy UID từ URL hoặc dashboard settings; không đoán từ tiêu đề hiển thị.

### Thiết kế variables

| Variable Name | Label hiển thị | Ví dụ values | Cấu hình đáng chú ý |
|---|---|---|---|
| environment | Environment | staging, production | Query/Custom, Single-value |
| cluster | Cluster | stg-a, prod-east | Query phụ thuộc environment |
| service | Service | checkout, payment, inventory | Query phụ thuộc cluster; có thể Multi-value/All |

**Name** là định danh kỹ thuật dùng trong URL; **Label** chỉ là tên người xem thấy. Nếu Name là service, URL phải dùng var-service, kể cả Label là “Dịch vụ”.

### Query đích phải tham chiếu biến

Ví dụ PromQL trên dashboard details:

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

Metric/labels là ví dụ. Thay bằng metric thật và xác nhận labels trong Explore. Nếu URL có var-service=checkout nhưng query đích không tham chiếu biến service, service vẫn không được lọc theo lựa chọn đó.

### Mapping giữa tên biến nguồn và đích

Để truyền tự động bằng Include current template variable values, hai dashboard nên dùng **cùng variable names**. Nếu dashboard nguồn dùng service nhưng đích dùng service_name, tham số var-service không tự biến thành var-service_name. Khi tên khác, tạo mapping tường minh trong link hoặc chuẩn hóa tên biến.

## 4. URL parameters của Grafana

Grafana dùng các query parameters chuẩn:

| Parameter | Ý nghĩa | Ví dụ |
|---|---|---|
| from | Thời điểm bắt đầu | from=now-1h hoặc epoch milliseconds |
| to | Thời điểm kết thúc | to=now hoặc epoch milliseconds |
| timezone | Timezone hiển thị | timezone=utc, timezone=browser hoặc timezone được hỗ trợ |
| var-name | Giá trị template variable | var-environment=staging |
| refresh | Chu kỳ refresh dashboard khi được hỗ trợ | refresh=30s |
| viewPanel | Mở một panel cụ thể trong chế độ xem panel khi phù hợp | viewPanel=12 |

Đường dẫn dashboard thường có dạng:

~~~text
/d/LAB-DETAILS/service-details?var-environment=staging&var-cluster=stg-a&var-service=checkout&from=now-1h&to=now
~~~

Grafana nhận biến bằng tiền tố var- và **Name kỹ thuật** của biến. Các query parameters khác phải được đặt sau dấu ? đầu tiên và nối bằng &.

### URL tương đối và URL tuyệt đối

**Relative time:**

~~~text
from=now-1h&to=now
~~~

Khi người dùng mở link sau 10 phút, time range sẽ dịch chuyển theo thời điểm mở. Đây là lựa chọn thường hợp lý cho dashboard giám sát live.

**Absolute time:**

~~~text
from=1796706000000&to=1796709600000
~~~

Hai giá trị là epoch milliseconds, giữ cùng khoảng lịch sử dù người dùng mở link muộn hơn. Đây là lựa chọn phù hợp khi điều tra một incident đã xảy ra, lập báo cáo hoặc cần tái hiện bằng chứng.

### Không nhầm from/to với variable

from và to là trạng thái time picker của dashboard, **không phải template variables**. var-from và var-to là hai biến khác nếu dashboard thực sự khai báo chúng. Khi kiểm tra URL, đừng thêm tiền tố var- vào time range.

## 5. Giữ time range bằng Dashboard link

Dashboard link là cách thuận tiện khi muốn từ overview mở dashboard khác và **giữ nguyên trạng thái chung**.

### Cấu hình qua UI

1. Mở **Service overview**.
2. Chọn **Dashboard settings → Links** (tên điều hướng có thể khác theo phiên bản).
3. Chọn **Add dashboard link**.
4. Chọn dashboard đích **Service details** hoặc nhập URL đích theo UID.
5. Đặt title dễ hiểu, ví dụ **Open service details**.
6. Bật **Include current time range**.
7. Bật **Include current template variable values**.
8. Chọn cách mở same tab/new tab theo workflow.
9. Save dashboard và thử với ít nhất hai tổ hợp environment/cluster/service khác nhau.

Tên checkbox có thể khác đôi chút giữa các phiên bản. Hãy xác nhận URL thực sự có from, to và các tham số var-* sau khi click.

### Khi hai dashboard dùng chung variable names

Ví dụ source đang chọn:

~~~text
environment = staging
cluster = stg-a
service = checkout
time range = now-1h to now
~~~

Link đích mong đợi tương đương:

~~~text
/d/LAB-DETAILS/service-details?var-environment=staging&var-cluster=stg-a&var-service=checkout&from=now-1h&to=now
~~~

Đây là hình thức minh họa của các tham số được Grafana thêm khi bật Include options; không nhất thiết UI luôn tạo đúng chuỗi theo thứ tự này.

### Điều kiện nghiệm thu

- Dashboard đích mở đúng UID.
- Dropdown environment/cluster/service nhận đúng giá trị.
- Time picker hiển thị đúng range.
- Query đích đã nội suy đúng labels.
- Nếu variable phụ thuộc, danh sách options và current value vẫn hợp lệ.
- Nếu đích không có dữ liệu, trạng thái No data được giải thích; không âm thầm đổi sang một môi trường khác.

## 6. Giữ current variables bằng __all_variables

Trong Data links và Panel links, built-in variable `${__all_variables}` có thể đưa **các dashboard template variables hiện tại** vào URL. Nó hữu ích khi source và destination dùng cùng variable names.

### Ví dụ

~~~text
/d/LAB-DETAILS/service-details?${__all_variables}
~~~

Nếu dashboard nguồn đang có environment=staging, cluster=stg-a và service=checkout, Grafana sẽ nội suy các tham số tương ứng dạng var-environment, var-cluster, var-service. Giá trị thực phụ thuộc trạng thái variables và cấu hình Grafana tại lúc link được tạo.

### Giữ cả variables và time range

~~~text
/d/LAB-DETAILS/service-details?${__all_variables}&${__url_time_range}
~~~

`${__url_time_range}` tạo các tham số URL cho time range hiện tại. Đây là cách ngắn gọn để giữ cả variable selections và time range khi mở một dashboard tương thích.

### __all_variables không thay thế kiểm tra mapping

- Nếu đích dùng tên biến khác, tham số vẫn mang tên nguồn.
- Nếu đích không có biến tương ứng, giá trị có thể bị bỏ qua.
- Nếu query đích không tham chiếu biến, data scope có thể không đổi.
- Nếu nguồn dùng biến ẩn hoặc biến có nhiều giá trị, hãy kiểm tra URL và trạng thái ở đích.
- Không coi __all_variables là quyền truy cập; nó chỉ truyền state.

Khi chỉ cần truyền một vài variables, có thể ghi tường minh để dễ review và tránh đưa những biến không liên quan sang dashboard đích.

## 7. __url_time_range, __from và __to

Grafana cung cấp các built-in variables để mang trạng thái thời gian.

| Built-in | Nội dung | Dùng khi |
|---|---|---|
| `${__url_time_range}` | Tham số URL from và to hiện tại | Giữ nguyên time range của dashboard nguồn |
| `${__from}` | Mốc bắt đầu dưới dạng timestamp milliseconds | Tự tạo URL với time range tường minh |
| `${__to}` | Mốc kết thúc dưới dạng timestamp milliseconds | Tự tạo URL với time range tường minh |
| `${__value.time}` | Timestamp của datapoint đang click, khi context hỗ trợ | Mở ngữ cảnh tại một điểm dữ liệu |

### Mẫu giữ range hiện tại

~~~text
/d/LAB-DETAILS/service-details?${__url_time_range}
~~~

### Mẫu ghép thủ công

~~~text
/d/LAB-DETAILS/service-details?from=${__from}&to=${__to}
~~~

Không cần vừa dùng __url_time_range vừa thêm from/to lần nữa. Hai cách có cùng mục tiêu; dùng một cách rõ ràng để tránh query parameters lặp.

### Link từ một datapoint

Trong Time series, nếu Data link được kích hoạt từ một datapoint, __value.time có thể cung cấp timestamp của điểm đó. Có thể truyền timestamp này sang trang đích để mở đúng thời điểm, nếu destination hỗ trợ cách nhận tương ứng.

~~~text
/d/LAB-DETAILS/service-details?from=${__value.time}&to=${__value.time}
~~~

Ví dụ này mở một mốc thời gian duy nhất, **không tự tạo cửa sổ ±5 phút**. Muốn xem context xung quanh điểm, hãy giữ current range hoặc thiết kế một destination có khoảng thời gian phù hợp. Không giả định Data link template tự hỗ trợ phép cộng/trừ timestamp nếu không có formatter/tính năng tương ứng được Grafana cung cấp.

## 8. Truyền biến tường minh bằng var-name

Khi muốn truyền chính xác một số biến, có thể viết URL:

~~~text
/d/LAB-DETAILS/service-details?var-environment=staging&var-cluster=stg-a&var-service=checkout
~~~

Điều này phù hợp khi:

- Chỉ muốn truyền environment và service.
- Destination có tên biến khác, cần map rõ.
- Muốn click một hàng và chỉ mở service đó.
- Muốn bỏ một biến cũ đang được chọn trên dashboard nguồn.

### Mapping khi tên biến khác nhau

Giả sử dashboard nguồn có Name service nhưng dashboard đích dùng service_name. URL phải gửi:

~~~text
/d/LAB-DETAILS/service-details?var-service_name=checkout
~~~

Nếu muốn map cả environment và cluster:

~~~text
/d/LAB-DETAILS/service-details?var-env=staging&var-cluster_name=stg-a&var-service_name=checkout
~~~

Tên đích là Name thật của từng variable; Label hiển thị không quyết định tham số.

### Không truyền nhầm giá trị mặc định

Nếu link viết cứng var-service=checkout, mọi lần click đều mở checkout dù nguồn đang chọn payment. Đây là **giá trị cố định**, không phải current selection. Với link cần phản ánh trạng thái nguồn, dùng Include current values hoặc built-ins; với link theo row, dùng field/label được click.

## 9. Truyền biến từ Data link của Table

Một Table có thể có các cột:

| environment | cluster | service | error_ratio |
|---|---|---|---:|
| staging | stg-a | checkout | 0.065 |
| staging | stg-a | payment | 0.012 |
| staging | stg-b | inventory | 0.000 |

Muốn click vào hàng checkout và mở trang chi tiết, Data link cần lấy giá trị **từ đúng hàng đang chọn**.

### Ví dụ URL template

~~~text
/d/LAB-DETAILS/service-details?var-environment=${__data.fields["environment"]}&var-cluster=${__data.fields["cluster"]}&var-service=${__data.fields["service"]}&${__url_time_range}
~~~

Các built-in `${__data.fields["..."]}` tham chiếu giá trị field trong row đang click, nếu field tồn tại và Data link được cấu hình ở context phù hợp. Trước khi dùng:

1. Mở **Inspect → Data** và xác minh tên field thực tế.
2. Kiểm tra transformations không đổi tên/ẩn field.
3. Tạo Data link trên field thích hợp (thường là service hoặc field được người dùng click).
4. Click hàng checkout và xem URL đã nội suy.
5. Xác nhận destination nhận đủ environment, cluster, service và time range.

### Click giá trị service hay giữ toàn bộ lựa chọn?

Hai mục tiêu khác nhau:

- **Investigate clicked service:** URL lấy service từ hàng, truyền environment/cluster cùng hàng và current time range.
- **Compare selected services:** URL giữ current variables qua __all_variables, không ghi đè service bằng một giá trị row.

Đặt title khác nhau để người dùng hiểu lựa chọn. Không trộn hai mục tiêu vào một link khó dự đoán.

### Không dùng tên field phỏng đoán

Nếu Table có display name Service name nhưng field kỹ thuật là service_name, cú pháp __data.fields phải tham chiếu field thật theo Data frame. Kiểm tra sau các transformations Organize fields, Rename by regex hoặc SQL query; đừng dựa vào tiêu đề cột nhìn thấy.

## 10. Truyền biến từ Data link của Time series

Trong Time series, một service thường là **label của series**, không phải field cột như Table. Khi click một đường có labels:

~~~text
/d/LAB-DETAILS/service-details?var-service=${__field.labels.service}&${__url_time_range}
~~~

Nếu cần cả cluster:

~~~text
/d/LAB-DETAILS/service-details?var-cluster=${__field.labels.cluster}&var-service=${__field.labels.service}&${__url_time_range}
~~~

__field.labels chỉ có thể dùng khi series/field thực sự mang labels đó. Nếu query đã sum(...) bỏ mất service/cluster labels, Data link không thể lấy giá trị không còn trong kết quả.

### Khi field label có dấu chấm

Với label name không thuận tiện dùng dot notation, Grafana hỗ trợ cú pháp bracket trong những context phù hợp, ví dụ:

~~~text
${__field.labels["service.name"]}
~~~

Xác minh danh sách variables trong editor của phiên bản Grafana đang dùng; không tự sửa tên label theo display name.

### Click datapoint khác click legend/series

Tùy visualization và cấu hình, context của Data link có thể là field/series hoặc datapoint. __value.time, __value.raw và __field.labels.service không có cùng ý nghĩa:

- __value.time: timestamp của datapoint.
- __value.raw: số liệu của datapoint.
- __field.labels.service: label định danh service của series.

Đừng dùng __value.raw làm var-service; khi click RPS=125, destination có thể nhận service tên 125.

## 11. Multi-value và All khi truyền sang destination

Nếu variable service cho phép Multi-value, URL phải giữ được nhiều giá trị. Grafana URL variable syntax hỗ trợ lặp tham số cùng tên:

~~~text
var-service=checkout&var-service=payment
~~~

Không mặc định gộp thành:

~~~text
var-service=checkout,payment
~~~

Chuỗi có dấu phẩy có thể bị hiểu là **một giá trị duy nhất**, không phải hai lựa chọn độc lập.

### Formatter queryparam

Grafana hỗ trợ formatter queryparam cho việc tạo query parameters từ variable, ví dụ:

~~~text
${service:queryparam}
~~~

Với Multi-value, formatter có thể tạo các tham số var-service lặp lại. Dùng cú pháp gợi ý trong URL editor của phiên bản Grafana, rồi kiểm tra URL thực; không tự ghép CSV.

### Truyền All

Khi variable có **Include All**, URL có thể biểu diễn trạng thái All bằng tham số var-service=All theo cơ chế Grafana. Dashboard đích phải có cấu hình All tương thích; nếu đích không bật Include All hoặc dùng custom all value khác, query có thể hiểu All là literal và trả No data.

**All cũng cần giữ scope cha.** All services trong staging/stg-a không nhất thiết tương đương All services trên toàn bộ environments. Hãy truyền environment và cluster cùng với All, và xác minh query đích vẫn có selector đúng.

### Giữ All so với liệt kê mọi service

All có thể là một pattern/Custom all value (ví dụ regex .* ) chứ không phải danh sách tất cả service hiện có. Khi chuyển sang dashboard đích:

- Kiểm tra đích có cùng ý nghĩa All.
- Kiểm tra Custom all value và query formatter.
- Không giả định source và destination có cùng danh mục service.
- Nếu cần một danh sách cụ thể, dùng Multi-value thật và xác minh các tham số lặp.

## 12. Relative time và absolute time: chọn đúng theo mục tiêu

| Mục tiêu | Kiểu time range phù hợp | Lý do |
|---|---|---|
| Giám sát liên tục, mở link để xem “một giờ vừa qua” | Relative now-1h to now | Cập nhật theo lúc mở |
| Điều tra incident đã kết thúc | Absolute timestamps | Giữ đúng khoảng lịch sử |
| So sánh trước/sau deploy | Absolute hoặc các khoảng tương đối được định nghĩa rõ | Hai dashboard phải dùng cùng biên |
| Click datapoint để xem cùng khoảng đang quan sát | Current range qua __url_time_range | Không đổi scope khi chuyển dashboard |
| Mở chính xác một timestamp | __value.time hoặc absolute range hẹp | Xem mốc được click |

### Ví dụ sai thường gặp

Dashboard nguồn đang xem sự cố từ 10:00 đến 10:15. Link chỉ có:

~~~text
/d/LAB-DETAILS/service-details?var-service=checkout
~~~

Dashboard đích không nhận from/to, nên dùng range mặc định hoặc range đã lưu. Người dùng thấy checkout nhưng ở một giờ khác và có thể kết luận sai rằng lỗi đã biến mất.

### Cách giữ time range

~~~text
/d/LAB-DETAILS/service-details?var-service=checkout&${__url_time_range}
~~~

Hoặc:

~~~text
/d/LAB-DETAILS/service-details?var-service=checkout&from=${__from}&to=${__to}
~~~

### Relative range thay đổi theo thời điểm mở

Nếu nguồn đang dùng now-1h to now, link có thể giữ relative range. Nếu người dùng click lúc 10:15 và mở lúc 10:18, destination hiển thị 09:18–10:18, không phải 09:15–10:15. Đây là hành vi đúng của relative range.

Nếu yêu cầu là xem đúng incident 10:00–10:15, hãy chuyển sang **absolute range** trước khi chia sẻ link hoặc dùng mốc epoch được giữ cố định.

## 13. Timezone và timestamp

Grafana xử lý thời gian nội bộ theo timestamps, còn timezone ảnh hưởng cách **hiển thị** mốc thời gian. Dashboard có thể theo browser, UTC hoặc timezone IANA được hỗ trợ.

Ví dụ:

~~~text
from=1796706000000&to=1796709600000&timezone=utc
~~~

Hai mốc là epoch milliseconds trong ví dụ minh họa. Khi destination dùng cùng timestamps nhưng timezone hiển thị khác, dữ liệu được truy vấn vẫn thuộc cùng instant/range; giờ hiển thị có thể khác.

### Kiểm tra khi logs và traces lệch giờ

1. Ghi from, to trong URL thực.
2. Xác nhận timezone của dashboard đích.
3. Kiểm tra timestamp của Loki entries và Tempo spans theo UTC/epoch.
4. Đối chiếu mốc bắt đầu/kết thúc trên time picker và panel.
5. Không cộng/trừ 7 giờ vào URL epoch chỉ vì browser đang ở UTC+7.

### Time range giữ nguyên không đồng nghĩa dữ liệu đồng bộ

Prometheus, Loki và Tempo có thể có ingest delay, scrape interval, retention hoặc sampling khác nhau. Cùng from/to giúp cùng khoảng thời gian yêu cầu, nhưng không đảm bảo cả ba nguồn có đầy đủ dữ liệu cho mọi timestamp. Khi một nguồn No data, kiểm tra freshness/retention thay vì tự đổi time range.

## 14. Giữ ngữ cảnh khi đi từ Metrics sang Logs và Traces

Trong observability, ba nguồn có thể đặt tên trường khác nhau:

| Tín hiệu | Nguồn | Ví dụ field/label |
|---|---|---|
| Metrics | Prometheus | service, cluster, environment |
| Logs | Loki | service_name, cluster, environment |
| Traces | Tempo | resource.service.name, trace_id, span attributes |

Một dashboard variable có thể mang tên chung service, nhưng mỗi query cần map đúng trường của nguồn.

### Từ Metrics sang Logs

PromQL:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

Data link tới dashboard logs:

~~~text
/d/LAB-LOGS/checkout-logs?var-environment=staging&var-service=${__field.labels.service}&${__url_time_range}
~~~

Query Loki đích có thể dùng:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}"}
~~~

Đây là mapping minh họa: Prometheus label service được truyền vào dashboard variable service, rồi LogQL áp dụng lên Loki stream label service_name. Phải xác minh Loki thực sự có label này; nếu service chỉ là JSON field thì query cần parse/filter theo schema.

### Từ Logs sang Trace

Một log record có trace_id hợp lệ có thể tạo Data link tới Tempo trace detail. URL đích cần:

- Dùng **trace ID thật** từ log field/structured metadata.
- Chọn đúng Tempo data source/organization nếu URL flow yêu cầu.
- Giữ time range hoặc dùng trace detail route phù hợp.
- Không tự sinh trace ID từ service name.
- Chấp nhận rằng sampling/retention có thể khiến trace không còn tồn tại.

### Không biến service selection thành trace ID

service=checkout chỉ định một service; nó không định danh một request. Muốn mở một trace cụ thể cần trace_id. Muốn tìm nhiều traces theo service/time, dùng trace search hoặc TraceQL phù hợp với version/datasource, không dùng exact trace link với một service value.

## 15. Truyền trạng thái khi tên biến khác nhau

Không phải dashboard nào cũng dùng cùng schema variables. Có thể mapping thủ công:

| Source variable | Destination variable | URL parameter |
|---|---|---|
| environment | env | var-env=... |
| cluster | cluster_name | var-cluster_name=... |
| service | service_name | var-service_name=... |

Ví dụ Data link từ Table:

~~~text
/d/LAB-DETAILS/service-details?var-env=${__data.fields["environment"]}&var-cluster_name=${__data.fields["cluster"]}&var-service_name=${__data.fields["service"]}&${__url_time_range}
~~~

### Quy tắc mapping

1. Đích phải khai báo variable có Name đúng với parameter.
2. Giá trị phải thuộc domain hợp lệ của variable đích.
3. Query đích phải tham chiếu variable đó.
4. Nếu variable đích phụ thuộc biến khác, truyền biến cha trước/đồng thời để dropdown và query có context.
5. Kiểm tra URL đã nội suy và current values tại đích.

### Tránh nhầm variable name với data label

Tên query label có thể là service_name, dashboard variable có thể là service, và Data link lấy field service. Ba tên này khác nhau nhưng có thể được map có chủ đích. Ghi rõ mapping trong dashboard description hoặc tài liệu vận hành.

## 16. Variables phụ thuộc và thứ tự khởi tạo ở destination

Ví dụ:

- environment chọn staging hoặc production.
- cluster query danh sách cluster theo environment.
- service query danh sách service theo cluster.

Khi link chỉ truyền var-service=checkout mà không truyền environment/cluster, destination có thể:

- Giữ default environment/cluster.
- Refresh query variable và loại bỏ giá trị checkout nếu nó không hợp lệ.
- Hiển thị giá trị cũ nhưng query không có dữ liệu.
- Hiển thị danh sách service khác với nguồn.

### Cách thiết kế ổn định

1. Truyền **biến cha** environment và cluster cùng service.
2. Đảm bảo variables phụ thuộc refresh theo đúng lựa chọn cha, nếu cấu hình dùng refresh on dashboard load/time range.
3. Kiểm tra service=checkout có thuộc cluster vừa chọn.
4. Xem Query inspector của destination để xác nhận query đã nội suy đúng.
5. Nếu giá trị không hợp lệ, thể hiện No data/invalid scope rõ ràng thay vì tự đổi sang All.

### Chú ý khi dùng hidden variables

Hidden variables vẫn có thể ảnh hưởng query. Nếu chúng cần được giữ để duy trì tenant/namespace/region, hãy truyền chúng bằng Include current variables hoặc tham số tường minh. Đừng cho rằng biến ẩn không quan trọng vì người dùng không thấy control.

**Bảo mật:** hidden variable không phải security boundary. Phân quyền phải được áp dụng ở Grafana RBAC và datasource/backend.

## 17. Giữ trạng thái khi link có sẵn query parameters

Một URL có thể đã chứa orgId, viewPanel, var-* hoặc tham số của plugin. Khi thêm time range/variables:

- Chỉ dùng **một dấu ?** để bắt đầu query string.
- Dùng & để nối những parameters tiếp theo.
- Tránh thêm cùng parameter from/to nhiều lần.
- Tránh lặp var-service với hai ý nghĩa mâu thuẫn.
- Nếu URL có fragment #..., kiểm tra cấu trúc fragment của ứng dụng đích.

Ví dụ URL đã có query string:

~~~text
/d/LAB-DETAILS/service-details?orgId=1&var-service=checkout&from=now-1h&to=now
~~~

Nếu thêm var-cluster, nối bằng &var-cluster=stg-a, không thêm dấu ? thứ hai.

### __all_variables và ghi đè một biến

Nếu dùng:

~~~text
/d/LAB-DETAILS/service-details?${__all_variables}&var-service=${__data.fields["service"]}
~~~

URL có thể chứa **nhiều tham số var-service**: danh sách từ source và giá trị từ row click. Không giả định parameter xuất hiện sau luôn ghi đè parameter trước theo mọi version/browser/destination. Nếu mục tiêu là một service duy nhất, cách dễ kiểm thử hơn là **liệt kê rõ các biến cha** và chỉ gửi var-service từ row click, không kèm current service selection cũ.

## 18. URL encoding và giá trị có ký tự đặc biệt

Giá trị variable có thể chứa space, slash, dấu &, +, Unicode hoặc ký tự đặc biệt. URL query phải giữ đúng giá trị sau decode.

| Giá trị | Dạng encode minh họa | Rủi ro nếu không encode |
|---|---|---|
| checkout | checkout | Thấp |
| /api/v1/checkout | %2Fapi%2Fv1%2Fcheckout | Slash có thể bị nhầm với path segment |
| checkout & payment | checkout%20%26%20payment | & bị hiểu là tham số mới |
| prod+blue | prod%2Bblue | + có thể được decode thành space |
| Môi trường thử | UTF-8 percent encoding | Không nhất quán qua browser/proxy nếu xử lý sai |

### Dùng URL editor và kiểm tra giá trị cuối

Grafana có thể xử lý một phần encoding khi nội suy variables/built-ins. Không tự encode thêm nếu chuỗi đã được encode, vì double encoding biến %2F thành %252F. Hãy:

1. Tạo Data link bằng built-in variables trong editor.
2. Click một giá trị chứa ký tự đặc biệt trong môi trường lab.
3. Copy URL được tạo.
4. Mở destination và xem variable current value thực.
5. Nếu sai, xác định encoding ở bước nội suy, browser hay proxy trước khi sửa.

**Không đưa secrets, tokens, API keys, PII hoặc nội dung log nhạy cảm vào URL variables.** URL có thể xuất hiện trong browser history, access logs, referrer và ảnh chụp màn hình.

## 19. Các trường hợp link mở được nhưng truyền sai

| Triệu chứng | Nguyên nhân khả dĩ | Cách sửa |
|---|---|---|
| Đúng dashboard nhưng time range về mặc định | Thiếu from/to hoặc Include current time range | Bật include time range hoặc dùng __url_time_range |
| Đúng service nhưng sai cluster | Chỉ truyền service | Truyền cả cluster/environment |
| Dashboard đích chọn All dù nguồn chọn checkout | Sai variable name hoặc Include current variables chưa bật | Kiểm tra var-Name và URL thực |
| URL có var-service=checkout nhưng query không lọc | Query đích không tham chiếu variable | Kiểm tra PromQL/LogQL/TraceQL |
| Source service, destination service_name | Tên variable khác nhau | Map sang var-service_name |
| Multi-value bị gộp thành một literal | CSV trong URL | Dùng tham số lặp/queryparam |
| All trả toàn bộ production | Thiếu biến cha hoặc Custom all value quá rộng | Truyền environment/cluster và xem matcher |
| Link click một hàng nhưng vẫn giữ nhiều services cũ | __all_variables kèm thêm service click | Truyền tường minh biến cha và một service |
| Link mở đúng giờ nhưng giờ hiển thị lệch | Timezone khác | Kiểm tra timezone và timestamps |
| Link từ datapoint mở đúng một instant nhưng không có context | from=to=__value.time | Dùng current range hoặc destination có cửa sổ riêng |
| Table Data link truyền rỗng | Field name không đúng/field đã bị transformation loại | Inspect Data frame, dùng đúng field |
| Time series Data link truyền số thay vì service | Dùng __value.raw thay label | Dùng __field.labels.service |
| Loki panel No data sau link metrics | Label mapping khác hoặc selector không đúng | Map service sang service_name thật |
| Tempo exact trace không mở | Trace ID rỗng/sai/hết retention | Kiểm tra ID thật và trace search fallback |
| URL có hai dấu ? | Ghép query parameters sai | Dùng & sau query string đầu tiên |
| Giá trị có & bị cắt | URL chưa encode | Kiểm tra URL editor và decoded value |
| %252F xuất hiện ở destination | Double encoding | Bỏ một bước encode |
| Hidden variable bị mất | Không include variable ẩn | Truyền tường minh hoặc include current variables |
| Giá trị service biến mất khi đổi cluster | Variable phụ thuộc refresh và service không thuộc cluster | Truyền biến cha, kiểm tra option query |
| Link hoạt động với admin nhưng không với viewer | Quyền dashboard/datasource khác | Kiểm tra RBAC/backend |
| Link mất sau provisioning | Sửa trên UI không nằm trong nguồn quản lý | Cập nhật dashboard JSON/provisioning được quản lý |

## 20. Ma trận kiểm thử thời gian và variables

| ID | Trạng thái nguồn | Link | Kết quả mong đợi ở đích |
|---|---|---|---|
| L01 | staging / stg-a / checkout / last 1h | Dashboard link | Đủ ba variables và relative range |
| L02 | production / prod-east / payment / absolute range | Dashboard link | Đúng scope và cùng hai mốc absolute |
| L03 | checkout + payment | Dashboard link | Multi-value được giữ, không thành CSV |
| L04 | service=All, cluster=stg-a | Dashboard link | All trong đúng cluster |
| L05 | Table row checkout | Data link | Environment/cluster/service của row |
| L06 | Time series label payment | Data link | Service từ field label |
| L07 | Time series datapoint | Data link | Time range giữ đúng; nếu dùng timestamp point, đích hiểu rõ instant |
| L08 | Variable names khác nhau | Data link mapping | Source service tới destination service_name |
| L09 | Cluster đổi, service cũ không hợp lệ | Dashboard link | No data/invalid selection rõ, không âm thầm đổi scope |
| L10 | Variable hidden chứa namespace | Dashboard link | Namespace được giữ nếu cần cho query |
| L11 | Timezone UTC ở nguồn, browser ở đích | Dashboard link | Timestamps giữ nguyên, hiển thị timezone được giải thích |
| L12 | Service có dấu &/slash | Data link | Destination nhận đúng decoded value |
| L13 | Link đã có orgId | Dashboard link | Query parameters được nối đúng |
| L14 | Panel nguồn No data | Dashboard/Panel link | Vẫn điều hướng được, không phụ thuộc datapoint |
| L15 | Viewer không có datasource permission | Link tới dashboard logs | Quyền vẫn được áp dụng, không bypass |

### Tiêu chí PASS

- URL có đúng from/to hoặc built-in time range.
- Time picker đích cho thấy đúng khoảng tương đối/tuyệt đối.
- Variables đích nhận đúng values và đúng tên kỹ thuật.
- Query đích tham chiếu variables, selector/labels đúng.
- Multi-value/All giữ đúng ý nghĩa.
- Data link từ row/series lấy đúng context được click.
- No data và quyền thiếu được xử lý rõ ràng.
- Không có duplicate parameters gây kết quả không xác định.

## 21. Quy trình thực hành qua UI Grafana

### Pha A — Chuẩn bị

1. Chọn một dashboard lab làm **Service overview** và một dashboard làm **Service details**.
2. Ghi UID thật, Grafana version và base URL/subpath nếu có.
3. Ghi Name/Label, type, Multi-value, Include All và dependency của từng variable.
4. Xác minh queries của destination sử dụng đúng variables.
5. Chọn một relative range và một absolute range để thử.

### Pha B — Dashboard link

6. Mở Dashboard settings → Links.
7. Tạo link tới Service details.
8. Bật Include current time range và Include current template variable values.
9. Chọn staging/stg-a/checkout; mở link và ghi target state.
10. Chọn production/prod-east/payment; mở lại và xác minh values đã đổi.
11. Đặt absolute time range; mở link và xác nhận destination giữ cùng hai timestamps.

### Pha C — Data link

12. Trên Table có cột environment, cluster, service, tạo Data link với __data.fields.
13. Click hàng checkout và kiểm tra URL đã nội suy.
14. Trên Time series có label service, tạo Data link với __field.labels.service.
15. Click series payment và xác nhận destination nhận payment, không phải raw datapoint value.
16. Thử Multi-value source: so link giữ toàn bộ selection với link chỉ mở service được click.

### Pha D — Logs và traces

17. Tạo link từ metrics sang Loki dashboard, map variable service sang stream label thực service_name.
18. Giữ current time range và environment/cluster.
19. Nếu log có trace ID thật, tạo link tới Tempo exact trace; nếu không có, dùng trace search/dashboard fallback.
20. Xác nhận destination không coi service name là trace ID và không tự đổi time range.

### Pha E — Kiểm tra lỗi và bàn giao

21. Thử một service không thuộc cluster hiện tại; kiểm tra No data/invalid state.
22. Thử giá trị có ký tự đặc biệt trong lab; kiểm tra URL encoding.
23. Thử link khi source panel không có data; Dashboard link vẫn phải truy cập được.
24. Thử bằng viewer có quyền phù hợp; xác nhận RBAC và datasource permissions.
25. Save/reload/deploy theo workflow lab và thử lại.
26. Ghi URL đã redacted, source state, destination state, query và PASS/FAIL.

### Mẫu biên bản nghiệm thu

~~~text
Grafana version: [version]
Source dashboard UID: [UID]
Destination dashboard UID: [UID]
Source variable names: [environment, cluster, service]
Destination variable names: [ghi tên thật]
Source values: [staging, stg-a, checkout]
Source time range: [relative/absolute, from, to]
Source timezone: [UTC/browser/IANA]
Link type: [Dashboard / Panel / Data]
Generated URL (redacted): [URL]
Destination variable state: [values]
Destination time range: [from, to, timezone]
Destination query: [selector/labels đúng hay sai]
Data source permissions: [PASS/FAIL]
Result: PASS / FAIL / NOT APPLICABLE
Finding: [evidence and remediation]
~~~

## 22. Bài tập tự kiểm tra

1. Dashboard nguồn có service=checkout, cluster=stg-a, environment=staging, time range now-1h to now. Viết các URL parameters cần thiết để destination giữ state.
2. Destination có Name service_name, source có Name service. Tham số nào phải xuất hiện trong URL?
3. Source chọn checkout và payment. Vì sao var-service=checkout,payment có thể sai?
4. Dashboard link Include current variables có tự bảo đảm query đích lọc đúng không? Nêu điều kiện còn thiếu.
5. Khác biệt giữa __url_time_range và __from/__to?
6. Khi nào relative time phù hợp hơn absolute time?
7. Khi nào cần absolute time để tái hiện incident?
8. Vì sao timezone có thể làm giờ hiển thị khác nhưng không đổi instant được truy vấn?
9. Data link từ Table lấy service bằng built-in nào?
10. Data link từ Time series lấy service label bằng built-in nào?
11. Vì sao __value.raw không thích hợp làm service variable?
12. Một datapoint link đặt from và to bằng cùng __value.time cho bạn xem gì?
13. Làm thế nào giữ cả environment/cluster khi click một service trong Table?
14. Khi nào không nên dùng __all_variables cho link click một row?
15. Vì sao hidden variable vẫn có thể cần truyền sang dashboard đích?
16. Nếu Loki dùng label service_name còn dashboard variable là service, mapping được thực hiện ở đâu?
17. Một link có URL đúng nhưng panel đích không đổi service: cần kiểm tra query nào?
18. Vì sao link không được dùng để vượt quyền truy cập datasource?
19. Cần kiểm tra gì khi variable service phụ thuộc cluster?
20. Vì sao No data ở source panel không làm Dashboard link mất khả năng hoạt động?

## 23. Troubleshooting: link giữ sai thời gian hoặc biến

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Destination về default time range | Thiếu from/to | Include current time range hoặc __url_time_range |
| Destination đúng service nhưng sai environment | Không truyền variable cha | Thêm var-environment |
| Destination đúng environment nhưng sai cluster | Cluster variable bị bỏ hoặc mapping sai | Truyền var-cluster, kiểm tra query |
| Dashboard link không mang variables | Chưa bật Include current template variable values | Bật option hoặc dùng __all_variables |
| __all_variables không map tên khác | Destination variable name khác source | Tạo mapping tường minh |
| Data link từ Table ra empty | Field không tồn tại hoặc matcher không đúng | Inspect Data frame, sửa field reference |
| Data link từ Time series ra empty | Label không còn sau aggregation | Giữ label trong query hoặc dùng field khác |
| Multi-value bị gộp thành một literal | CSV trong URL | Dùng tham số lặp hoặc queryparam |
| All quá rộng | Thiếu biến cha/Custom all value không tương thích | Giới hạn environment/cluster |
| Absolute incident bị dịch theo thời gian | Link truyền relative range | Truyền epoch from/to |
| Relative range không giống thời điểm click | Relative range tính tại thời điểm mở | Dùng absolute nếu cần tái hiện |
| Giờ hiển thị lệch 7 tiếng | Timezone khác | Kiểm tra timezone, không sửa epoch |
| Tempo link nhận service name | Mapping nhầm field | Dùng trace ID thật |
| URL hỏng vì & hoặc + | Encoding sai | Kiểm tra URL editor và decoded value |
| Link mở panel không có data | Query đích khác scope/time | So source state, target variables, query |
| Link không hoạt động với viewer | Permission thiếu | Kiểm tra dashboard/datasource RBAC |
| Link mất sau deploy | Chỉnh UI không cập nhật provisioning source | Cập nhật cấu hình nguồn theo quy trình |

## 24. Checklist trước khi chia sẻ một link observability

1. **Đích đúng UID:** dùng dashboard UID thật, không đoán từ title/slug.
2. **Time range đúng mục tiêu:** relative cho live, absolute cho incident lịch sử.
3. **Giữ timezone rõ:** ghi UTC/browser/IANA nếu giờ hiển thị quan trọng.
4. **Giữ current variables:** bật Include options hoặc dùng built-ins.
5. **Name đúng:** URL dùng var-Name, không dùng Label.
6. **Mapping rõ:** nếu source/destination khác tên variable, tạo parameter đích tường minh.
7. **Giữ scope cha:** environment, cluster, namespace phải theo cùng service.
8. **Query đích dùng biến:** kiểm tra PromQL/LogQL/TraceQL thực tế.
9. **Multi-value/All:** kiểm tra tham số lặp và ý nghĩa Custom All.
10. **Data link đúng context:** Table dùng field trong row, Time series dùng series labels.
11. **Không nhầm timestamp point với range:** __value.time là một instant, không tự tạo cửa sổ.
12. **URL encoding:** không double encode và không để ký tự đặc biệt tách query parameters.
13. **No data fallback:** Dashboard/Panel link phải dùng được khi không có datapoint.
14. **Quyền truy cập:** link không cấp thêm quyền; kiểm tra viewer role và datasource access.
15. **Bảo vệ dữ liệu:** không truyền secrets/PII trong URL.
16. **Kiểm thử URL thực:** xem source state, generated URL, target variables, target time range và query.
17. **Bảo trì:** lưu thay đổi trong dashboard JSON/provisioning nếu hệ thống quản lý bằng Git/IaC.

**Ghi nhớ:** Một link Grafana chỉ đáng tin khi **điểm đến nhận đúng cả thời gian lẫn lựa chọn biến**. Dashboard links thuận tiện để giữ trạng thái chung; Data links giúp truyền giá trị cụ thể từ row/series; __all_variables và __url_time_range giúp bảo toàn ngữ cảnh khi tên biến tương thích. Sau khi mở link, luôn kiểm tra dropdown, time picker và query đích. **URL đúng chưa đủ; dữ liệu đích phải đúng scope và đúng thời điểm.**

### Tài liệu tham khảo chính thức

- [Grafana — Create dashboard URL variables: from, to, timezone, var-*](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/).
- [Grafana — Manage dashboard links: include current variables and time range](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Configure data links and actions: built-in variables and field values](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Variable syntax and formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Add and manage dashboard variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/).
- [Grafana — Loki data source and LogQL](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source and trace links](https://grafana.com/docs/grafana/latest/datasources/tempo/).
