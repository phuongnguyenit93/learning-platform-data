# Giữ khoảng thời gian cùng lựa chọn biến trong liên kết

Một người trực nhận cảnh báo rằng dịch vụ **checkout** ở môi trường **production** tăng lỗi trong 15 phút vừa qua. Họ mở Grafana, chọn cluster `ap-southeast-1`, service `checkout`, route `POST /orders` và khoảng thời gian xảy ra sự cố. Từ một bảng lỗi họ nhấn liên kết sang dashboard chi tiết. Dashboard đích lại hiện service mặc định `inventory` và khoảng **Last 6 hours**. Biểu đồ vẫn có dữ liệu, nhưng không còn trả lời đúng câu hỏi. Khi link được gửi cho đồng nghiệp, người nhận cũng không tái hiện được những gì người trực vừa nhìn thấy.

Đây là lỗi **mất ngữ cảnh điều tra**. Một liên kết hữu ích không chỉ đưa người xem đến đúng dashboard; nó còn giữ **khoảng thời gian**, **lựa chọn biến** và, khi có thể, **đối tượng dữ liệu đang được chọn**. Bài học hướng dẫn cách thiết kế, chia sẻ, kiểm thử và bảo vệ những liên kết này trong Grafana để hai người có thể thảo luận cùng một sự kiện thay vì xem hai bộ dữ liệu khác nhau.

Bài thuộc chương **Chia sẻ và phân quyền** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Phạm vi module là thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Nội dung này tập trung vào việc **giữ khoảng thời gian cùng lựa chọn biến trong liên kết**, không phải hướng dẫn tổng quát mọi tính năng chia sẻ Grafana.

Sau bài học, bạn có thể:

- Phân biệt **đường dẫn dashboard**, **phạm vi thời gian** và **giá trị variables** trong URL.
- Chọn **relative time** để theo dõi liên tục hoặc **absolute time** để tái hiện một sự cố lịch sử.
- Truyền `from`, `to` và các tham số `var-<name>` khi chia sẻ dashboard.
- Dùng các biến liên kết tích hợp như `${__url_time_range}` và `${__all_variables}` đúng bối cảnh, không tạo tham số trùng.
- Hiểu giới hạn của **All**, **multi-value**, **chained variables**, biến ẩn và variables có tên khác nhau giữa hai dashboards.
- Thiết kế dashboard links, panel links và data links giữ lại context khi drill down theo service, route hoặc instance.
- Chia sẻ truy vấn **Explore**/Loki/Tempo theo time range, datasource và query đang chọn mà không phỏng đoán URL nội bộ.
- Phân biệt **link giữ ngữ cảnh** với **quyền truy cập dữ liệu**: một link không cấp quyền xem datasource, tenant hoặc dashboard.
- Kiểm tra, xử lý lỗi và bàn giao một bộ deep links có thể tái hiện trong quy trình trực sự cố.

## 1. Liên kết điều tra là một hợp đồng về ngữ cảnh

### 1.1. Đúng trang chưa chắc đúng dữ liệu

Một URL Grafana có thể mở được mà vẫn **sai về mặt nghiệp vụ**. Ví dụ:

| Thành phần | Ngữ cảnh nguồn | Trang đích sai | Hệ quả |
| --- | --- | --- | --- |
| Environment | production | staging | Nhìn số liệu môi trường thử nghiệm |
| Service | checkout | inventory | Điều tra nhầm service |
| Cluster | ap-southeast-1 | all clusters | Lỗi bị che khuất bởi vùng khỏe |
| Route | POST /orders | All routes | Tỷ lệ lỗi bị pha loãng |
| Time | 10:15–10:30 | Last 6 hours | Spike ngắn mất độ nổi bật |
| Datasource | Prometheus production | Prometheus staging | Các số có vẻ hợp lý nhưng sai nguồn |

Trước khi thiết kế link, ghi rõ câu hỏi đích: “Mở dashboard endpoint cho **checkout / POST /orders / production** trong **đúng khoảng xảy ra lỗi**.” Mỗi phần của câu hỏi cần có nơi lưu hoặc cách truyền tương ứng.

### 1.2. Bốn lớp ngữ cảnh cần phân biệt

1. **Đích đến:** dashboard UID, panel hoặc Explore view.
2. **Thời gian:** khoảng `from`–`to` và cách hiểu relative/absolute.
3. **Bộ lọc:** environment, cluster, namespace, service, route và các template variables.
4. **Nguồn dữ liệu và danh tính:** datasource, tổ chức (organization), tenant, quyền truy cập và tình trạng ingestion.

URL có thể chuyển lớp 1–3 và một số định danh của lớp 4. **Quyền truy cập thực tế** vẫn do Grafana, datasource và hệ thống phía sau quyết định.

### 1.3. Sơ đồ hành trình điều tra

```mermaid
flowchart TD
    A["Dashboard sức khỏe checkout<br/>production, route POST /orders<br/>10:15–10:30"] --> B["Data link: Route details"]
    B --> C["Dashboard endpoint<br/>giữ time + service + route"]
    C --> D["Explore: Loki logs<br/>lọc service + time + trace ID nếu có"]
    C --> E["Explore: Tempo traces<br/>truy vấn/Trace ID trong cùng incident window"]
    D --> F["Hồ sơ điều tra<br/>link + mô tả + bằng chứng"]
    E --> F
```

Nếu một bước tự quay về time range hoặc biến mặc định, chuỗi điều tra bị ngắt. Nếu một người không có quyền xem Loki/Tempo, link có thể mở Grafana nhưng vẫn không trả dữ liệu.

### 1.4. Quy tắc thiết kế đơn giản

Với mỗi liên kết, trả lời:

- Người dùng nhấn link từ **đâu** và muốn đến **đâu**?
- Thời gian được **giữ nguyên**, **cố định** hay **thu hẹp quanh một điểm**?
- Những variables nào phải giữ? Những variables nào phải thay bằng giá trị của row/series được chọn?
- Tên variable ở dashboard đích có giống dashboard nguồn không?
- Người nhận có quyền đọc dashboard, datasource và tenant phù hợp không?
- Sau khi mở, người nhận có thể đối chiếu time range, service và route trên giao diện không?

## 2. Hiểu URL dashboard của Grafana

### 2.1. Thành phần cơ bản

Một URL dashboard ví dụ:

```text
https://grafana.example.internal/d/checkout-health/service-health
  ?orgId=1
  &from=now-1h
  &to=now
  &var-environment=production
  &var-cluster=ap-southeast-1
  &var-service=checkout
```

Phần trên được xuống dòng cho dễ đọc; khi sử dụng thực tế, URL là một dòng liên tục. Ý nghĩa:

| Thành phần | Vai trò |
| --- | --- |
| `/d/checkout-health/service-health` | Truy cập dashboard; `checkout-health` là **dashboard UID** trong ví dụ |
| `orgId=1` | Chỉ rõ organization context nếu môi trường dùng nhiều orgs |
| `from=now-1h` | Bắt đầu cách hiện tại một giờ |
| `to=now` | Kết thúc tại hiện tại |
| `var-environment=production` | Chọn variable tên `environment` |
| `var-cluster=ap-southeast-1` | Chọn variable tên `cluster` |
| `var-service=checkout` | Chọn variable tên `service` |

Tên `service-health` sau UID là slug mô tả để URL dễ đọc; **UID** mới là định danh ổn định nên dùng cho dashboard links. Đừng hard-code slug để làm khóa nhận diện. Một dashboard đổi title có thể có slug khác, còn UID được thiết kế để giữ ổn định nếu không cố ý thay.

### 2.2. Cú pháp `var-<name>`

Grafana sử dụng tham số query **`var-` cộng tên variable** để khôi phục giá trị của template variable:

```text
var-environment=production
var-service=checkout
var-route=POST%20%2Forders
```

Giá trị `POST /orders` được URL-encode thành `POST%20%2Forders` trong ví dụ. Ký tự khoảng trắng, dấu `/`, `&`, `+`, `#` và Unicode cần được xử lý bằng URL encoding đúng. Không nối chuỗi raw user input vào link mà bỏ qua encoding.

**Tên biến cần trùng nhau** giữa URL và variable cấu hình tại dashboard đích. `var-env=production` không chọn biến tên `environment`; nếu tên khác, phải ánh xạ tường minh.

### 2.3. Truyền nhiều biến cùng lúc

Ví dụ một URL lịch sử với một environment và một service:

```text
/d/checkout-health/service-health?from=1730000000000&to=1730003600000&var-environment=production&var-service=checkout
```

Hai timestamp trong ví dụ là **Unix milliseconds**, cách nhau đúng **3.600.000 ms = 1 giờ**. Đây là một khoảng minh họa, không phải thời điểm sự cố hiện tại. Người nhận sẽ mở vào khoảng cố định dù click link sau nhiều ngày, nếu dữ liệu vẫn còn trong retention.

### 2.4. Dashboard UID, panel ID và biến có vai trò khác nhau

```text
/d/<dashboard-uid>/<slug>?from=...&to=...&var-service=...
```

`dashboard-uid` xác định dashboard; `var-service` chỉ là input cho dashboard đó. Cùng một dashboard có thể hiển thị nhiều service nhờ variables, nhưng link không tự biết nên chọn service nào nếu thiếu tham số. Với panel-level sharing, Grafana có thể thêm tham số hoặc đường dẫn dành riêng cho panel tùy phiên bản; nên dùng tính năng Share của chính panel để lấy URL đúng thay vì đoán cấu trúc.

### 2.5. Timezone là cách hiển thị, không phải phép đổi ý nghĩa thời gian

Unix milliseconds đại diện cùng một thời điểm tuyệt đối dù người xem ở múi giờ khác. Tuy nhiên, nhãn thời gian trên Grafana có thể hiển thị theo timezone dashboard hoặc browser/user profile. Khi ghi biên bản incident, nên ghi kèm timezone (ví dụ UTC hoặc Asia/Ho_Chi_Minh) để tránh nhầm giữa thời điểm của sự kiện và cách trình bày.

Không chỉ viết “10:15–10:30” nếu nhóm có nhiều múi giờ. Với sự cố quan trọng, ghi thêm khoảng UTC hoặc timestamp tuyệt đối.

## 3. Thời gian: relative hay absolute?

### 3.1. Relative time — phù hợp theo dõi hiện tại

Ví dụ:

```text
?from=now-30m&to=now
?from=now-1h&to=now
?from=now-24h&to=now
```

Các khoảng này **trôi theo thời điểm người dùng mở link**. Người nhận mở sau một ngày sẽ xem một giờ gần nhất của ngày hôm sau, không phải đúng giờ xảy ra sự cố ban đầu.

Nên dùng relative time khi:

- Làm bookmark dashboard trực ca.
- Gắn link cố định trong runbook.
- Mở service health để quan sát hiện trạng.
- Một quy trình vận hành luôn hỏi “trong 15 phút vừa qua”.

### 3.2. Absolute time — phù hợp tái hiện một sự cố

Ví dụ:

```text
?from=1730000000000&to=1730000900000
```

Hiệu hai giá trị là **900.000 ms = 15 phút**. Người nhận mở hôm nay hay sau vài ngày vẫn yêu cầu cùng khoảng thời gian, trừ khi dữ liệu đã hết retention hoặc không còn quyền truy cập.

Nên dùng absolute time khi:

- Bàn giao incident giữa ca trực.
- Chia sẻ bằng chứng trong ticket/postmortem.
- So sánh dashboard, logs và traces tại một thời điểm đã biết.
- Yêu cầu người khác tái hiện biểu đồ/sự kiện cụ thể.

### 3.3. “Giữ current time range” và “đóng băng current incident window” khác nhau

Một link sinh từ trạng thái relative có thể tiếp tục giữ `now-1h`. Điều này **giữ lựa chọn time range**, nhưng **không cố định thời điểm tuyệt đối**. Ngược lại, copy link sau khi chọn một khoảng absolute sẽ giữ cửa sổ incident cụ thể.

Vì vậy:

1. Nếu mục tiêu là xem hiện trạng: giữ relative.
2. Nếu mục tiêu là tái hiện sự cố: chuyển Grafana time picker sang absolute range trước khi copy link.
3. Mở thử link trong một tab mới và kiểm tra nhãn From/To.
4. Ghi rõ loại thời gian trong nội dung tin nhắn: “link thời gian cố định” hoặc “link Last 1 hour”.

### 3.4. Thời gian của một điểm và khoảng quanh điểm

Một data link xuất phát từ một điểm Time series có thể truyền timestamp điểm đó. Tuy nhiên, **một timestamp không thay thế khoảng thời gian**: xem logs tại đúng 1 ms thường không tìm được bản ghi vì clock skew/ingest delay.

Trong hệ thống hỗ trợ, có thể dùng quy ước `time` và `time.window` của Grafana để tạo khoảng quanh một điểm; khả năng sử dụng và cú pháp cần kiểm tra với version/panel cụ thể. Một cách dễ kiểm soát hơn là tạo link sang Explore bằng giao diện, rồi xác nhận kết quả có cửa sổ trước/sau sự kiện đủ rộng.

Ví dụ, event tại 10:20:00 có thể được điều tra trong 10:15:00–10:25:00 thay vì 10:20:00 chính xác. Cửa sổ 10 phút là ví dụ, phải điều chỉnh theo propagation, logging delay và yêu cầu của đội.

### 3.5. Time range của dashboard không giống range vector trong PromQL

Dashboard đang xem Last 1 hour nhưng query:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

vẫn tính **rate theo cửa sổ 5 phút tại từng thời điểm đánh giá**. Việc giữ dashboard `from`/`to` không bắt buộc mọi query phải dùng cùng một range-vector window. Cần đọc tên panel và query description để biết SLI đang tính 5 phút, 1 giờ hay 30 ngày.

### 3.6. Cùng khoảng thời gian nhưng dữ liệu vẫn có thể khác

Hai người mở cùng absolute link có thể thấy kết quả khác vì:

- Datasource backend còn nhận dữ liệu trễ.
- Recording rules hoặc query engine đã cập nhật.
- Retention/compaction đã xóa hoặc thay đổi dữ liệu.
- Một người có quyền/tenant khác.
- Timezone chỉ đổi nhãn; filters hoặc variable defaults khác.
- Panel được sửa sau khi link được tạo.

Một URL là cách **tái tạo điều kiện truy vấn**, không phải bản snapshot bất biến của kết quả. Muốn lưu bằng chứng đã chốt, cần kèm export/ảnh/biên bản theo chính sách dữ liệu và không nhầm snapshot với live dashboard.

## 4. Giữ lựa chọn dashboard variables

### 4.1. Một variable chứa tên, giá trị và kiểu lựa chọn

Dashboard Grafana có thể sử dụng các Query, Custom, Text box, Constant, Datasource, Interval hoặc Ad hoc filters variables (tùy phiên bản và datasource). Với mục tiêu truyền link, quan trọng nhất là:

- **Variable name:** khóa URL, ví dụ `service`, không phải display label.
- **Giá trị được chọn:** ví dụ `checkout`.
- **Kiểu lựa chọn:** single, multi-value hoặc Include All.
- **Query/nguồn tạo options:** ảnh hưởng tới việc giá trị có còn hợp lệ ở dashboard đích.
- **Dependencies:** biến service có thể phụ thuộc biến environment và cluster.

Nếu người xem chọn biến có nhãn “Dịch vụ” nhưng tên kỹ thuật là `app`, URL dùng `var-app=checkout`, không dùng `var-Dịch%20vụ=checkout`.

### 4.2. Một lựa chọn

Nguồn và đích đều định nghĩa variable `service`. Truyền:

```text
?var-service=checkout
```

Dashboard đích sẽ cố chọn giá trị đó. Nếu `checkout` không có trong các options do datasource/query trả về, giao diện có thể áp dụng hành vi khác theo cấu hình và version; không nên cho rằng link đã giữ đúng biến chỉ vì URL có chữ `checkout`.

### 4.3. Nhiều lựa chọn và tham số trùng tên

Trong URL Grafana, một multi-value variable có thể được biểu diễn bằng tham số lặp:

```text
?var-service=checkout&var-service=inventory
```

Đây là **hai giá trị của cùng biến**, không phải hai tên biến khác nhau. Dashboard đích phải bật Multi-value và options phải chứa cả hai giá trị để khôi phục đúng lựa chọn.

Với query Prometheus, một lựa chọn multi-value thường yêu cầu regex matcher:

```promql
sum by (service) (
  rate(http_requests_total{service=~"$service"}[5m])
)
```

Khi sử dụng Grafana variable, cú pháp có thể viết `service=~"$service"` hoặc cách formatting chính thức như `service=~"${service:regex}"` tùy hoàn cảnh. Dùng equality matcher `service="$service"` với chuỗi nhiều lựa chọn có thể làm kết quả trống hoặc không như mong đợi.

### 4.4. Include All không đồng nghĩa danh sách cố định

Một biến có thể cho phép **All**. Lựa chọn All có thể được lưu dưới một giá trị đặc biệt và mở rộng thành tập options hiện tại, hoặc dùng **Custom all value** do người quản trị cấu hình.

Các điểm cần kiểm tra:

- All ở dashboard nguồn và dashboard đích có cùng ý nghĩa?
- Custom all value có dùng regex `.*` hay một selector đặc biệt không?
- Hai dashboards có cùng datasource/tenant và label population không?
- Tập services có thay đổi từ khi link được tạo không?

**Không thay All bằng một danh sách cố định** chỉ để tạo URL rồi gọi đó là “giữ nguyên All”: một service thêm sau này sẽ không nằm trong danh sách cũ. Ngược lại, link chọn “All” có thể mở rộng theo dữ liệu ở thời điểm truy vấn mới, nên nó **không bảo đảm cùng tập series lịch sử**.

### 4.5. Chained variables phải khôi phục đúng thứ tự logic

Ví dụ dashboard có:

```text
environment → cluster → namespace → service → route
```

Query tạo options của `service` phụ thuộc `namespace` và `environment`. Nếu link chỉ truyền `var-service=checkout` mà quên `var-environment=production`, dashboard đích có thể mặc định staging và không còn option checkout.

Một link đầy đủ hơn:

```text
?var-environment=production
&var-cluster=ap-southeast-1
&var-namespace=commerce
&var-service=checkout
&var-route=POST%20%2Forders
```

Các dòng là một query string duy nhất khi ghép lại. Trong thực tế, có thể chỉ cần các biến bắt buộc để định danh chính xác service; tuy nhiên, những chiều lọc ảnh hưởng trực tiếp tới kết quả phải được truyền hoặc được dashboard đích xác nhận bằng cách khác.

### 4.6. Biến ẩn vẫn ảnh hưởng kết quả

Một variable có thể được ẩn khỏi thanh lựa chọn nhưng vẫn xuất hiện trong query, ví dụ `tenant`, `region` hoặc `datasource`. Nếu link bỏ qua biến ẩn quan trọng, dashboard đích có thể dùng default không phù hợp.

Tuy nhiên, **ẩn biến không phải cách bảo vệ dữ liệu**. Nếu quyền truy cập chỉ dựa trên giá trị `var-tenant` từ URL, người dùng có thể chỉnh URL và yêu cầu tenant khác. Cần enforce quyền ở backend/datasource và giới hạn data scope theo danh tính thực.

### 4.7. Biến khác tên giữa hai dashboards

Dashboard nguồn dùng `service` nhưng dashboard đích dùng `app`. Khi đó việc gửi `var-service=checkout` không tự động chọn `app`. Cần mapping:

```text
Source variable: service
Destination variable: app
Destination URL: ?var-app=checkout
```

Ví dụ khi tên biến được nội suy từ dashboard nguồn:

```text
/d/target-uid/target-dashboard?var-app=${service}
```

Macro `${service}` là giá trị của variable `service` ở nguồn. Đối với ký tự đặc biệt hoặc nhiều giá trị, kiểm tra **URL encoding và formatting** trong Grafana version đang dùng thay vì tự ghép query string ngẫu nhiên.

### 4.8. Biến Text box cần giới hạn đầu vào

Một Text box variable có thể nhận route, trace ID hoặc chuỗi tìm kiếm. Nếu dùng đầu vào này để tạo URL, cần URL-encode giá trị và tránh lộ secrets/PII. Trong truy vấn, người triển khai phải dùng syntax và escaping thích hợp cho PromQL/LogQL/TraceQL; **URL encoding không đồng nghĩa escaping an toàn cho ngôn ngữ truy vấn**.

Nếu giá trị đến từ row data, không mặc định nó thuộc danh sách options của variable đích. Luôn kiểm tra kết quả sau khi mở link.

### 4.9. Interval và datasource variables

Một dashboard có variable `interval` hoặc variable chọn Prometheus/Loki/Tempo datasource. Nếu link giữ service/time nhưng datasource variable trở lại mặc định, câu trả lời có thể đến từ một nguồn khác. Cần kiểm tra:

- Dataset có thật ở datasource đích không?
- Datasource UID có thuộc đúng environment/organization không?
- Variable datasource có nên truyền cho người nhận hay được khóa theo deployment?
- Interval variable có làm thay đổi cách aggregate/rate so với nguồn không?

Với dashboard cần kiểm soát nghiêm ngặt, quản trị datasource qua UID/permissions/provisioning và cho phép variables chỉ trong phạm vi hợp lệ.

## 5. Dashboard link, panel link và data link: khi nào dùng?

### 5.1. Dashboard links

**Dashboard link** thường phù hợp để điều hướng từ một dashboard sang một dashboard liên quan:

- Từ `Checkout Service Health` sang `Checkout API Detail`.
- Từ `Application Overview` sang `Kubernetes Workload`.
- Từ service health sang dashboard SLO hoặc dependency.

Trong giao diện chỉnh dashboard, mục **Links** cho phép thêm link tới dashboards hoặc URL khác. Với loại dashboard link có tùy chọn, bật những lựa chọn tương đương **Include current time range** và **Include current template variable values**. Tên tùy chọn có thể khác giữa các phiên bản.

Không chỉ tick các tùy chọn rồi mặc định mọi thứ đã đúng: nếu dashboard đích dùng tên biến khác, biến nguồn không tương ứng có thể bị bỏ qua. Hãy mở link và xác minh destination time picker/variables.

### 5.2. Panel links

**Panel link** gắn với một panel, ví dụ một Time series `Inventory latency` liên kết tới dashboard dependency hoặc runbook. Khi tạo link, dùng các biến được Grafana hỗ trợ để điền time range và variables. Một panel link không nhất thiết biết người dùng định chọn series nào nếu panel có nhiều series; nếu cần truyền chính giá trị row/series, **data link** phù hợp hơn.

### 5.3. Data links

**Data link** gắn với một field, điểm, series hoặc ô/bản ghi trong visualization, tùy panel. Nó thích hợp để:

- Nhấn `POST /orders` trong Table để chuyển tới route details.
- Nhấn một error point để mở khoảng thời gian quanh timestamp.
- Nhấn một instance trong Bar gauge để mở pod diagnostics.
- Nhấn Trace ID trong logs để mở một trace Tempo.

Data link có thể dùng các giá trị dữ liệu theo context, nhưng cú pháp field macros và khả năng chọn field phụ thuộc Grafana version và visualization.

### 5.4. So sánh nhanh

| Loại link | Đích | Ngữ cảnh khả dụng | Rủi ro hay gặp |
| --- | --- | --- | --- |
| Dashboard link | Dashboard khác | Time range và current variables | Biến tên khác, option không tồn tại |
| Panel link | Dashboard/URL từ panel | Dashboard time/variables, một số panel context | Link không biết row/series được chọn |
| Data link | URL/dashboard/Explore từ data point/field | Time, variables, field/series/value | Field macro sai, URL encoding lỗi, biến đích bị trùng |
| Share dashboard link | Dashboard hiện tại | Current time/variables tùy cách share/version | Gửi relative thay vì absolute cho incident |
| Explore shared link | Explore view | Datasource/query/time range theo trạng thái Explore | Đoán URL serialization, datasource/tenant mismatch |

### 5.5. Nguồn link không phải nguồn quyền

Một dashboard link đã được cấu hình thành công vẫn có thể trả trang **Access denied**, query error hoặc No data. Dashboard permissions, Grafana organization, datasource permissions và backend tenancy là các lớp độc lập. Điều tra link lỗi bằng cách phân biệt **không mở được giao diện** với **mở được nhưng sai dữ liệu**.

## 6. Các macro hữu ích trong Grafana data links

### 6.1. `${__url_time_range}`

Macro nội suy khoảng thời gian của dashboard/visualization thành các tham số URL, phù hợp để chuyển sang dashboard khác:

```text
/d/route-detail-uid/route-detail?${__url_time_range}
```

Trong ví dụ, nếu dashboard nguồn đang xem một khoảng cố định, link đích sẽ mang theo `from` và `to` tương ứng. Macro này giúp tránh tự ghép timestamps bằng tay.

**Lưu ý dấu phân cách:** khi URL chưa có query string thì dùng dấu `?` trước tham số đầu tiên; nếu đã có `?orgId=1` thì cần nối các tham số còn lại bằng `&` phù hợp. Kiểm tra link được render để tránh `??`, `&&` hoặc thiếu dấu `&`.

### 6.2. `${__from}` và `${__to}`

Trong những ngữ cảnh Grafana hỗ trợ, dùng:

```text
/d/route-detail-uid/route-detail?from=${__from}&to=${__to}
```

Các macro này thường nội suy mốc Unix milliseconds của khoảng hiện tại. Khi cần định dạng ngày cho hệ thống khác, tham khảo các format tùy theo Grafana version; không tự sửa timestamp milliseconds thành seconds mà không kiểm tra API đích yêu cầu đơn vị nào.

### 6.3. `${__all_variables}`

Macro này giúp chuyển các template variables hiện có:

```text
/d/target-uid/target-dashboard?${__all_variables}
```

Ví dụ khi nguồn đã chọn production, checkout, một danh sách routes, macro có thể tạo các `var-*` query parameters tương ứng. Khi đích có tên variables trùng khớp, cách này giảm số lượng mapping thủ công.

**Không dùng `${__all_variables}` như cơ chế vượt quyền.** Giá trị được truyền chỉ là yêu cầu lọc; Grafana và backend vẫn phải xác thực quyền truy cập dữ liệu.

### 6.4. Kết hợp thời gian và toàn bộ variables

Một mẫu đơn giản cho dashboard đích dùng **cùng tên biến**:

```text
/d/target-uid/target-dashboard?${__url_time_range}&${__all_variables}
```

Sau khi lưu link, click thử để kiểm tra URL thực có dạng:

```text
/d/target-uid/target-dashboard?from=1730000000000&to=1730000900000&var-environment=production&var-service=checkout
```

Giá trị trên chỉ minh họa cấu trúc. Tên và giá trị variables thực sự phụ thuộc dashboard nguồn, các selection đang dùng và tính năng nội suy của phiên bản Grafana.

### 6.5. Đừng thêm một biến hai lần

Ví dụ **có vấn đề**:

```text
/d/route-detail-uid/route-detail?${__url_time_range}&${__all_variables}&var-route=POST%20%2Forders
```

Nếu `__all_variables` đã sinh `var-route`, URL có hai giá trị khác nhau cho cùng một biến. Với variable single-select hoặc multi-select, kết quả có thể không phản ánh ý định của người dùng.

**Cách sửa:**

- Dùng `__all_variables` nếu muốn giữ nguyên route đã chọn ở nguồn **và không ghi đè**.
- Hoặc truyền **tường minh** chỉ các variables cần thiết và tự đặt route từ row được chọn.
- Hoặc điều chỉnh tên biến nguồn/đích để không trùng và kiểm thử link.

Ví dụ chỉ truyền time và hai variables nguồn rồi chọn route theo row:

```text
/d/route-detail-uid/route-detail?${__url_time_range}&var-environment=${environment}&var-service=${service}&var-route=${__data.fields["route"]}
```

Ví dụ này giả định `environment` và `service` là **single-select** ở nguồn. Với multi-value, cần kiểm tra formatting/URL encoding thay vì ghép chuỗi nhiều giá trị vào một tham số một cách mù quáng.

### 6.6. Lấy giá trị field trong data link

Data link có thể dùng các giá trị theo context; trong nhiều Grafana versions, cú pháp dạng:

```text
${__data.fields["route"]}
${__value.raw}
${__value.time}
```

Trong đó:

- `__data.fields["route"]` lấy giá trị field tên route từ row/frame tương ứng nếu có.
- `__value.raw` dùng giá trị gốc của điểm/ô được chọn (không phải định dạng hiển thị có đơn vị).
- `__value.time` dùng timestamp của data point khi context cung cấp.

Không giả định macro sẽ tồn tại trên mọi panel, query format hoặc loại data frame. Hãy sử dụng trình chọn biến của **Data links editor** và chức năng Preview/Save/Test ở phiên bản đang chạy; tên field có thể thay đổi sau transformations như Organize fields hoặc Labels to fields.

### 6.7. Scope và percent-encoding

Khi truyền giá trị chứa dấu cách, `/`, `&` hoặc Unicode, link được tạo phải URL-encode đúng. Một số Grafana variable formatting options (ví dụ `:percentencode`) hỗ trợ encoding cho URL, nhưng xử lý nhiều giá trị có thể khác cách dùng tham số lặp. Hãy kiểm tra URL **sau khi nội suy** và kết quả trên dashboard đích.

**Không encode toàn bộ URL như một giá trị**, vì như vậy các dấu `?` và `&` cũng bị encode khiến query string mất cấu trúc. Chỉ encode các giá trị cần truyền theo đúng ngữ cảnh. Không dùng raw URL string interpolation thay cho bước kiểm tra dữ liệu untrusted hoặc escaping cho query language.

## 7. Thực hành tạo và dùng các liên kết trên giao diện Grafana

### 7.1. Chia sẻ một dashboard đang được lọc

Quy trình cho người trực:

1. Mở dashboard nguồn và xác nhận đúng **Grafana organization**.
2. Chọn `environment`, `cluster`, `namespace`, `service` và các variables có ảnh hưởng.
3. Đặt time picker đúng cửa sổ điều tra.
4. Nếu đang bàn giao **incident cụ thể**, chọn **absolute time range**; nếu đang tạo bookmark vận hành, dùng relative range có chủ đích.
5. Dùng **Share / Copy link** hoặc tính năng chia sẻ dashboard tương ứng trong phiên bản Grafana.
6. Mở URL vừa copy trong tab mới; kiểm tra toolbar variables và time picker **trước khi đọc biểu đồ**.
7. Gửi link cùng một câu tóm tắt service, environment, thời điểm và dữ liệu mà người nhận cần nhìn.

Ví dụ một dòng chú thích hữu ích:

> “Checkout / production / POST /orders, cửa sổ cố định 10:15–10:30 UTC; xem panel 5xx error ratio rồi mở route details. Nếu không thấy dữ liệu, kiểm tra quyền Prometheus production và retention.”

**Không dựa vào chữ “Copy link” để giả định mọi trường context đều được mang theo.** Kiểm tra URL đã sinh, đặc biệt khi chia sẻ từ toolbar khác nhau, chọn short URL hoặc thay đổi version.

### 7.2. Thêm dashboard link có truyền context

Trong màn hình chỉnh sửa dashboard:

1. Mở phần **Dashboard settings → Links** (hoặc UI tương đương).
2. Thêm link tới một dashboard đích hoặc URL.
3. Đặt title mô tả mục đích, ví dụ `Xem chi tiết API checkout`.
4. Nếu UI có các tùy chọn, bật **include current time range** và **include current template variable values** khi cần giữ ngữ cảnh.
5. Chọn mở trong cùng tab hoặc tab mới theo nhu cầu người trực.
6. Lưu dashboard.
7. Đặt nguồn ở một service/time range **không phải mặc định**, click link và xác minh ở dashboard đích.

Nếu dashboard nguồn/đích có tên variable khác nhau, dùng URL tùy chỉnh truyền tường minh `var-...`; UI “include current variables” không thể tự đoán `service` phải ánh xạ sang `app`.

### 7.3. Thêm panel link

Panel `p95 latency — checkout` có thể dẫn tới dashboard dependency:

1. Mở panel edit và phần **Links / Panel links** tùy version.
2. Đặt title `Điều tra dependency latency`.
3. Trỏ tới dashboard UID ổn định hoặc URL phù hợp.
4. Bổ sung macro cho time range và variables nếu UI không tự thêm.
5. Lưu và mở thử từ dashboard đang lọc production/checkout.

Nếu panel có nhiều routes hoặc series và người dùng cần mở đúng route được chọn, hãy chuyển sang **Data link**.

### 7.4. Thêm data link từ một bảng route

Giả sử một Table có các fields `route`, `requests_per_second`, `error_ratio` và `service`. Ý định: người trực nhấn row `POST /orders` để xem đúng route trong dashboard chi tiết.

1. Xác nhận field `route` có giá trị route template ổn định (không phải path có order ID).
2. Mở panel editor và phần **Data links / Links**.
3. Đặt title `Xem route trong dashboard chi tiết`.
4. Thêm URL với time macro và mapping cho variables/field route.
5. Dùng công cụ Insert variable của editor nếu có, thay vì gõ thuộc tính field theo trí nhớ.
6. Lưu panel, nhấn một row thực và kiểm tra URL đích.
7. Thử một route chứa dấu `/`, dấu cách hoặc ký tự đặc biệt để kiểm tra encoding.

Nếu data link field không có trong query output hoặc bị transformation ẩn/đổi tên, link có thể trỏ vào đường dẫn sai hay chứa chuỗi chưa nội suy.

### 7.5. Kiểm thử với lựa chọn không mặc định

Nên kiểm thử lần đầu với:

```text
Time range: 2 giờ trước tới 1 giờ trước (absolute)
Environment: staging
Service: inventory
Route: GET /stock/{sku}
```

Lựa chọn cố ý khác defaults giúp lỗi rơi về “production/checkout/Last 6 hours” lộ ngay. Sau khi đạt, thử tiếp production checkout theo bài tập.

### 7.6. Save, copy, paste và short link

Một dashboard có thay đổi chưa được lưu có thể khác với dashboard người nhận thấy. Khi link liên quan đến cấu hình panel hoặc variable mới, **save trước khi gửi** nếu được phép. Với short URL, người nhận có thể thấy đường dẫn ngắn nhưng vẫn cần xác minh nó dẫn tới đúng time/variables; short URL không chứng minh nội dung đã được snapshot hoặc khóa quyền.

### 7.7. Link đến dashboard ngoài Grafana hiện tại

Một external URL có thể dẫn tới Grafana instance khác:

```text
https://grafana.ops.example/d/target-uid/detail?from=1730000000000&to=1730000900000&var-service=checkout
```

Khi đó phải kiểm tra **cả** hostname, organization, datasource và variable names. Cùng service `checkout` nhưng hai Grafana instances dùng metrics schema hoặc data retention khác nhau có thể hiển thị kết quả khác. Không gửi link từ môi trường nội bộ sang đối tác nếu host và quyền không cho phép.

## 8. Giữ context khi đi từ metrics sang Loki và Tempo

### 8.1. Liên kết tín hiệu không chỉ là đổi trang

Một dashboard Prometheus có thể cho biết error rate của checkout tăng từ 10:15 đến 10:30. Người trực muốn xem:

- **Logs Loki:** những lỗi cụ thể trong khoảng này, đúng service/environment.
- **Traces Tempo:** những requests chậm hoặc lỗi trong khoảng này, hoặc một Trace ID đã biết.
- **Dashboard dependency:** latency/error rate của inventory, database hoặc payment ở cùng thời gian.

Mỗi đích có cách biểu diễn bộ lọc khác nhau. Ví dụ Prometheus có label `service`, Loki có stream label `service_name`, Tempo có resource attribute `service.name`. Chỉ chuyển chuỗi `checkout` chưa đủ nếu query selector không tương ứng với schema đích.

### 8.2. Mở Explore từ dashboard bằng tính năng có sẵn

Khi muốn tiếp tục phân tích một query, ưu tiên dùng **Explore** action từ panel phù hợp:

1. Mở panel menu, chọn **Explore** hoặc thao tác tương đương nếu có.
2. Xác nhận Explore chọn đúng datasource UID.
3. Xác nhận time picker giữ đúng khoảng muốn điều tra.
4. Kiểm tra query có được mang theo và đã interpolate variables chưa.
5. Điều chỉnh query nếu cần, rồi dùng **Share/Copy link** từ Explore để bàn giao cho người khác.

URL Explore có thể dùng cấu trúc query-state được encode theo từng phiên bản Grafana. **Không tự đoán schema `left=...` hoặc `panes=...`** rồi viết link cố định khi chưa xác minh tính tương thích. UI của chính version đang sử dụng là nguồn đáng tin cậy nhất để tạo Explore link.

### 8.3. Ví dụ khái niệm với Loki

Trong Loki Explore, query cho checkout có thể trông như:

```logql
{service_name="checkout", environment="production"}
| json
| level="error"
```

Đây là query minh họa; labels và field `level` có thể khác với hệ thống thật. Khi chuyển từ dashboard qua Loki, cần giữ **cửa sổ incident** và xác minh query đang lọc đúng service/namespace/tenant.

Nếu người dùng chỉ share một link Explore với query nhưng time range trở thành Last 1 hour, họ có thể không thấy logs của sự cố sáng hôm trước. Ngược lại, logs có thể đến trễ vài giây/phút; cần nới rộng time range có chủ đích nếu muốn bao phủ sự kiện ở ranh giới.

### 8.4. Liên kết từ logs tới một trace cụ thể

Loki datasource có thể được cấu hình **Derived fields** để trích Trace ID từ log message và liên kết sang Tempo. Khi dùng:

- Log phải thực sự có Trace ID; request ID không luôn đồng nghĩa Trace ID.
- Derived field regex/JSON extraction phải trích đúng ID, không kèm dấu ngoặc hay dấu câu dư.
- Datasource Tempo UID và tenant phải đúng.
- Trace ID phải còn trong retention và người nhận phải có quyền đọc.
- Nếu có time context, nên giữ cửa sổ đủ rộng quanh trace để điều tra các metrics/logs liên quan.

Trace ID là khóa để mở một trace cụ thể, nhưng không thay thế service/environment/time range khi người trực cần đối chiếu các tín hiệu khác.

### 8.5. Liên kết từ trace sang logs và metrics

Grafana Tempo có thể cấu hình **Trace to logs** và **Trace to metrics**. Khi mở từ Span details:

- Kiểm tra service và resource attributes.
- Xác nhận time shift quanh span đủ cho logging delay/clock skew.
- Kiểm tra mapping tag labels giữa Tempo và Loki/Prometheus.
- Nếu query dựa trên Trace ID/Span ID, xác nhận log thật có các fields đó.
- So sánh time window ở Explore với span start/end thay vì giả định mở link là hoàn hảo.

Một link chỉ lọc theo service và thời gian có thể trả logs của **nhiều requests**; không coi mọi log line trong kết quả đều thuộc trace đang mở.

### 8.6. Tempo TraceQL Search và thời gian tìm kiếm

Ví dụ tìm traces checkout có lỗi:

```traceql
{ resource.service.name = "checkout" && status = error }
```

Hoặc tìm traces dài:

```traceql
{ resource.service.name = "checkout" && trace:duration > 1s }
```

Các query dùng resource scope, không phải Prometheus label matcher. Search chỉ trả traces thuộc time range có dữ liệu tìm kiếm; điều này khác với **tra cứu trực tiếp một Trace ID**. Với kết quả không xuất hiện, kiểm tra ingestion delay, retention, datasource/tenant và attribute names thay vì chỉ sửa màu/truy vấn.

### 8.7. Time context so với trace context

| Chuyển hướng | Khóa cần nhất | Context bổ sung nên giữ |
| --- | --- | --- |
| Prometheus → dashboard dependency | Service/route | Environment, cluster, time |
| Prometheus → Loki | Service labels | Environment, namespace, time, route |
| Loki log → Tempo trace | Trace ID | Tenant, service, time để đối chiếu |
| Tempo span → Loki | Span/Trace ID nếu log hỗ trợ | Service, time window quanh span |
| Tempo → dashboard metrics | Service/operation | Environment, cluster, incident time |
| Dashboard → Explore query | Datasource/query | Time, variables đã được interpolate |

Đừng chuyển source variable một cách máy móc sang query của datasource khác; mỗi tầng có **hợp đồng labels/attributes** riêng.

### 8.8. Không đặt dữ liệu nhạy cảm vào liên kết tương quan

Nếu một request có `user_id`, `email`, token hoặc query string nhạy cảm, không đưa raw values vào URL để tiện filter. Dùng Trace ID hoặc correlation ID không nhạy cảm theo chính sách khi được phép, và kiểm soát quyền đọc logs/traces ở backend. URLs có thể xuất hiện trong lịch sử trình duyệt, proxy logs, ticket hoặc công cụ chat.

## 9. Bảo mật và phân quyền khi chia sẻ link

### 9.1. Link là địa chỉ, không phải giấy phép

Một URL có `orgId`, `var-tenant` và datasource UID không tự tạo quyền truy cập. Người nhận vẫn chịu kiểm soát của:

- Session/SSO và Grafana organization membership.
- Folder/dashboard permissions, team và role.
- Datasource permissions nếu deployment/edition có tính năng này.
- Authorization ở Prometheus/Loki/Tempo proxy, gateway hoặc backend.
- Quy tắc multi-tenancy và các chính sách bảo mật riêng.

Khi người nhận gặp Access denied, **không** giải quyết bằng cách chỉnh `orgId` hay `var-tenant` để thử vượt phạm vi. Cần yêu cầu quyền theo quy trình tổ chức.

### 9.2. Dashboard viewer khác datasource viewer

Một người có thể xem dashboard shell nhưng query panels trả Forbidden/No data vì datasource không cho phép. Một số tổ chức cũng phân biệt quyền xem metrics tổng hợp với quyền xem logs/traces chứa dữ liệu nhạy cảm.

Khi bàn giao:

1. Xác định dashboard folder mà người nhận cần.
2. Xác định datasource/dataset liên quan.
3. Không gửi link tới tenant mà người nhận không được phép xem.
4. Nếu thiếu quyền, mô tả nguồn dữ liệu và yêu cầu quyền phù hợp; không dán raw secrets/cookies vào ticket.

### 9.3. URL query parameters có thể lộ thông tin

Trong trình duyệt và nhiều hệ thống trung gian, URL có thể bị lưu trong:

- Browser history và bookmark.
- Ticket, chat thread, email và screenshot.
- Reverse proxy/access logs.
- Analytics hoặc logging của dịch vụ trung gian nếu cấu hình có thu thập URLs.
- Referrer headers khi điều hướng ra ngoài, tùy browser/referrer policy.

Do đó, **không đưa password, API key, bearer token, session cookie hoặc PII** vào `var-*`, query string hay URL để chia sẻ dashboard. Một biến hidden vẫn có thể nằm trong URL; hidden UI không làm nó bí mật.

### 9.4. Multi-tenant là ranh giới quyền, không phải lựa chọn tùy thích

Ví dụ dashboard nguồn có `var-tenant=team-a`. Khi link qua Loki/Tempo, không thể chỉ lấy giá trị này làm bằng chứng người nhận được quyền truy cập tenant team-a. Backend phải enforce danh tính tenant và quyền tương ứng.

Một user tự sửa `var-tenant=team-b` phải **không** được truy cập dữ liệu ngoài quyền. Đây là yêu cầu kiến trúc truy cập, không phải nhiệm vụ của Data link macro.

### 9.5. Link live, snapshot và public sharing khác nhau

**Live dashboard link** thường yêu cầu quyền tương ứng để truy vấn và có thể thay đổi kết quả theo dữ liệu/time range. **Snapshot** hoặc phương thức chia sẻ public có thể tạo ra trải nghiệm truy cập và mức lộ dữ liệu khác, tùy phiên bản/cấu hình Grafana.

Không coi snapshot là một live dashboard có thể drill down đầy đủ. Không sử dụng public sharing hoặc snapshot của dữ liệu sản xuất nhạy cảm nếu chưa có quy trình phê duyệt; có thể cần xóa hoặc làm sạch dữ liệu trước khi chia sẻ ra bên ngoài.

### 9.6. Short URL không phải bí mật

Một URL ngắn chỉ làm link gọn hơn. Người có URL và quyền truy cập phù hợp vẫn có thể mở; tùy tính năng, metadata link có thể được lưu trên Grafana. **Không dùng việc rút gọn URL như cơ chế che giấu data scope hoặc tài khoản**, và không coi link khó đoán là authorization.

### 9.7. Dashboard provisioning và UID

Trong workflow Git/provisioning, giữ dashboard UID ổn định để liên kết từ runbook/ticket không bị gãy khi triển khai phiên bản mới. Nếu đổi UID, kiểm tra mọi dashboard/panel/data links trỏ tới UID cũ. Datasource UID của Prometheus/Loki/Tempo cũng cần được ánh xạ chính xác giữa staging và production.

Đừng sửa một dashboard production provisioned chỉ trong UI mà không cập nhật source of truth. Sau deploy, chạy link test để xác nhận URL vẫn chuyển đúng time range, variables và quyền.

## 10. Các mẫu liên kết thường dùng và cách kiểm tra

### 10.1. Mẫu A — Bookmark theo dõi hiện trạng của một service

Mục đích: mở service health bất cứ lúc nào để xem một giờ gần nhất.

```text
/d/checkout-health/service-health?from=now-1h&to=now&var-environment=production&var-service=checkout
```

**Kỳ vọng:** dashboard đích luôn chọn production/checkout và **Last 1 hour** tính từ thời điểm mở. Người nhận không nên hiểu link này là bằng chứng của sự cố hôm qua.

**Thử:** mở ngay và mở lại sau một khoảng thời gian; kiểm tra time picker vẫn hiện relative range phù hợp.

### 10.2. Mẫu B — Handoff một incident đã có thời gian cố định

Mục đích: người trực ca tiếp theo cần nhìn đúng dữ liệu mà ca trước đã xem.

```text
/d/checkout-health/service-health?from=1730000000000&to=1730000900000&var-environment=production&var-service=checkout&var-route=POST%20%2Forders
```

**Kỳ vọng:** cùng khoảng 15 phút, cùng environment/service/route. Nếu route không được định nghĩa là variable ở dashboard đích, tham số sẽ không có tác dụng như mong đợi.

**Thử:** mở trong tab mới, rồi thử thêm bằng một tài khoản người xem đã được phép; so time picker và variable bar. Nếu retention đã xóa dữ liệu, link có thể vẫn đúng nhưng không còn kết quả.

### 10.3. Mẫu C — Dashboard link giữa hai trang cùng bộ biến

Mục đích: từ service health tới dependency health với cùng lựa chọn:

```text
/d/dependency-uid/dependency-health?${__url_time_range}&${__all_variables}
```

**Kỳ vọng:** time picker và các variables trùng tên ở dashboard đích khôi phục đúng giá trị. Nếu nguồn có `route` mà đích không có, biến đó không nhất thiết tác động tới query.

**Thử:** chọn staging/inventory và một absolute range khác default trước khi click.

### 10.4. Mẫu D — Hai dashboards dùng tên biến khác nhau

Mục đích: dashboard nguồn có `environment`/`service`, dashboard đích có `env`/`app`:

```text
/d/api-detail-uid/api-detail?${__url_time_range}&var-env=${environment}&var-app=${service}
```

**Kỳ vọng:** hai variables đích `env` và `app` được chọn bằng values tương ứng. Ví dụ này giả định `environment` và `service` là single-select, values an toàn cho URL hoặc được encoding phù hợp.

**Thử:** đổi source sang service không phải mặc định; xem liệu destination variable options có thực sự chứa value đó.

### 10.5. Mẫu E — Data link từ bảng theo route

Mục đích: người trực click một row chứa `GET /stock/{sku}`. Nguồn và đích đều có variables `environment`/`service`; chỉ route cần lấy từ row:

```text
/d/route-detail-uid/route-detail?${__url_time_range}&var-environment=${environment}&var-service=${service}&var-route=${__data.fields["route"]}
```

**Kỳ vọng:** destination route hiển thị đúng route template mà người dùng đã click, không phải route đang chọn trong dashboard source. Cấu hình data link được thử với field name thực tế sau transformations; kiểm tra URL encoding cho dấu `/`, dấu cách và ngoặc nhọn.

**Lỗi cần tránh:** vừa thêm `${__all_variables}` vừa thêm `var-route` theo row làm trùng key và gây kết quả không đoán được.

### 10.6. Mẫu F — Multi-value service selection

Mục đích: so sánh hai services trong cùng khoảng:

```text
/d/service-compare-uid/compare?from=now-1h&to=now&var-environment=production&var-service=checkout&var-service=inventory
```

**Kỳ vọng:** cả checkout và inventory được chọn. Dashboard đích phải bật Multi-value cho `service` và PromQL phù hợp, ví dụ `service=~"${service:regex}"`, để không làm mất cả hai chuỗi dữ liệu.

**Thử:** quan sát biến `service` hiển thị hai lựa chọn và panel có đúng hai series. Sau đó thử quay về single-select.

### 10.7. Mẫu G — Link từ Time series tới thời điểm xảy ra lỗi

Mục đích: người dùng click một điểm có lỗi tăng mạnh và muốn xem logs quanh thời điểm đó. Đây là trường hợp cần **event timestamp** hơn là toàn dashboard range:

- Dùng field-time macro từ Data link editor nếu panel hỗ trợ.
- Xác định cửa sổ điều tra, ví dụ 5 phút trước và 5 phút sau.
- Cấu hình link sang dashboard/Explore theo cơ chế range quanh điểm mà Grafana version hỗ trợ.
- Tránh hard-code cấu trúc Explore state chưa xác minh.
- Mở thử một data point và xác nhận logs trong cửa sổ có event tương ứng.

**Lưu ý:** chuyển nguyên time range có thể hữu ích để giữ bối cảnh; nhưng với một điểm duy nhất trong biểu đồ 30 ngày, một cửa sổ quanh điểm có thể giúp điều tra hiệu quả hơn. Hãy nói rõ ý định link: `Xem cả khoảng` hay `Xem quanh điểm này`.

### 10.8. Mẫu H — Link trong runbook tới service của người đọc

Một runbook có thể chứa liên kết **tĩnh** theo service và relative range:

```text
https://grafana.ops.example/d/service-health-uid/health?from=now-30m&to=now&var-service=checkout&var-environment=production
```

Link này giúp mở nhanh hiện trạng. Khi tạo incident ticket, người trực nên copy lại link với absolute window sau khi đã xác nhận thời điểm sự cố. Hai mục tiêu khác nhau, không dùng chung một link mà không chú thích.

### 10.9. Mẫu I — So sánh cùng sự cố trên hai Grafana instances

Nếu Grafana A và B dùng các datasource/backend khác nhau, URL:

```text
https://grafana-b.example/d/checkout-uid/health?from=1730000000000&to=1730000900000&var-service=checkout
```

có thể mở dashboard B với cùng cửa sổ, nhưng **chưa bảo đảm cùng dữ liệu**. Phải kiểm tra organization, tenant, datasource UID, retention, metric labels và timezones. Không sao chép `orgId` từ Grafana A sang B nếu hai instance có tổ chức khác nhau.

## 11. Trường hợp điều tra: 5xx checkout bị “biến mất” sau khi click

### 11.1. Tình huống giả định

Hôm qua lúc 10:15–10:30 UTC, checkout production phát sinh 5xx trên route `POST /orders`. Một người trực thấy:

| Panel/thuộc tính | Giá trị nguồn |
| --- | --- |
| Time picker | 10:15–10:30 UTC, absolute |
| Environment | production |
| Cluster | ap-southeast-1 |
| Service | checkout |
| Route | POST /orders |
| Request rate | 84 req/s |
| 5xx error ratio | 4,8% |
| p95 latency | 1.420 ms |

Số liệu và thời điểm là minh họa học tập. Người trực click `Open route details`, nhưng dashboard đích hiện **Last 6 hours / staging / inventory / All routes**, error ratio chỉ còn 0,1%. Người xem mới có thể kết luận nhầm rằng sự cố đã hết hoặc alarm sai.

### 11.2. Phân tích lỗi

Kiểm tra URL nguồn và URL đích:

```text
Source intent:
  from=absolute-incident-start
  to=absolute-incident-end
  var-environment=production
  var-service=checkout
  var-route=POST%20%2Forders

Broken target:
  /d/route-detail-uid/detail

Result:
  destination applies its own default time and variables
```

Link hỏng không truyền context; dashboard đích mở đúng địa chỉ nhưng không còn đúng cuộc điều tra.

### 11.3. Sửa liên kết

Giả sử hai dashboards có cùng tên `environment`, `cluster`, `service`, `route`. Trong dashboard link, bật các tùy chọn giữ current time range và variables; hoặc thiết kế data link có macro:

```text
/d/route-detail-uid/detail?${__url_time_range}&${__all_variables}
```

Nếu route của nguồn được chọn trong **một Table row** nhưng dashboard source không có route variable hoặc đang chọn All, dùng explicit field macro thay vì `__all_variables` cho route:

```text
/d/route-detail-uid/detail?${__url_time_range}&var-environment=${environment}&var-service=${service}&var-route=${__data.fields["route"]}
```

Lưu ý service/environment trong ví dụ này là single-select. Giá trị route cần được URL-encode và xác minh trong dashboard đích.

### 11.4. Thử lại với chính incident window

1. Quay về dashboard nguồn và chọn lại absolute window.
2. Chọn production/checkout/route.
3. Click link sau khi lưu cấu hình.
4. So sánh `from`, `to` và variables trong URL đích.
5. Mở toolbar time picker và variable selection; xác nhận bằng mắt.
6. Đối chiếu RPS/5xx/p95 trong cùng event population và datasource.
7. Nếu giá trị vẫn khác, kiểm tra query windows, filters, status semantics và recording rules thay vì quy hết cho link.

### 11.5. Đối chiếu Loki và Tempo

Từ dashboard route detail, mở Explore Loki và kiểm tra logs của checkout trong incident window. Nếu một log có Trace ID, mở Tempo trace tương ứng rồi dùng span details để tìm inventory/database/payment dependency.

Liên kết đúng time window và variables giúp người trực tìm **đúng tập bằng chứng**; nó không tự chứng minh database là nguyên nhân gốc. Cần đọc logs, status, span duration, metrics saturation và release context.

### 11.6. Bàn giao có thể tái hiện

Thông điệp trong incident ticket nên có:

> “Cửa sổ cố định 10:15–10:30 UTC; Grafana production, service checkout, route POST /orders. Dashboard lỗi và dashboard route details dùng cùng absolute window. 5xx ratio của route khoảng 4,8%; kiểm tra Loki logs và Tempo traces qua link từ route details. Nếu dữ liệu khác, xác minh datasource/tenant và query window trước khi kết luận.”

Đính kèm link được kiểm chứng và mô tả context bằng chữ để người nhận phát hiện ngay nếu link mở sai.

## 12. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xác minh/sửa |
| --- | --- | --- |
| Link mở đúng dashboard nhưng sai time range | Không truyền `from`/`to`; dashboard đích dùng default | Xem URL, bật include current time hoặc thêm macro; so time picker |
| Người nhận thấy Last 1 hour thay vì incident hôm qua | Link relative `now-1h` | Chọn absolute range trước khi copy; xác nhận millisecond timestamps |
| Link absolute mở không có dữ liệu | Time range đã hết retention hoặc datasource/tenant sai | Kiểm tra availability và quyền, không tự đổi sang hiện tại |
| Chọn checkout nhưng đích hiện inventory | Thiếu `var-service` hoặc destination tên biến khác | Xem variable name nguồn/đích và mapping |
| `var-env` không tác động tới `environment` | Tên biến không khớp | Dùng `var-environment` hoặc mapping đúng tên đích |
| Link truyền environment nhưng service vẫn sai | Chained variables khôi phục theo options khác | Chuyển đủ parent variables, kiểm tra refresh/dependencies |
| Có cả checkout và inventory nhưng panel chỉ một series | Query dùng equality matcher với multi-value | Dùng matcher/format thích hợp, kiểm tra query đã interpolate |
| Link chọn All nhưng đích hiện tập service khác | All phụ thuộc options/query/tenant tại đích | So Custom all value, datasource và time range; ghi scope |
| Link tạo hai lựa chọn route ngoài ý muốn | Trùng `var-route` giữa `__all_variables` và field override | Truyền route một lần; dùng explicit parameters |
| Dấu `&` trong route khiến mất các biến sau | Giá trị chưa URL-encode | Encode **giá trị**; kiểm tra URL sau nội suy |
| Link có `??` hoặc `&&` | Ghép macro với `?`/`&` sai | Tách query string và kiểm tra thứ tự tham số |
| Link hiển thị nguyên văn `${__url_time_range}` | Macro không hỗ trợ ở vị trí đó hoặc link chưa qua renderer Grafana | Dùng Data link editor/tính năng chính thức; kiểm tra macro context |
| Data link từ Table route trống | Field đổi tên/bị ẩn hoặc không nằm trong data frame | Kiểm tra Inspect data, field path, transformations |
| Link từ Time series mở sai điểm | Dùng raw value thay timestamp, hoặc field không có time | Xem Data link variables; chọn time field và kiểm tra kết quả |
| Một dashboard mở được nhưng panel báo Forbidden | Quyền datasource/backend thiếu | Xác minh role và datasource/tenant permissions |
| Link trả 404 sau deploy | Dashboard UID thay đổi hoặc bị xóa | Kiểm tra dashboard UID và provisioning/source of truth |
| Link sang Grafana khác mở sai org | Sao chép `orgId` từ instance khác | Chọn organization đúng ở đích; kiểm tra login và datasource |
| Link Explore Loki chỉ tìm logs gần đây | Time range không được share hoặc query bị reset | Copy link từ Explore đã chọn khoảng đúng; kiểm tra time picker |
| Query Loki có logs service khác | Tag mapping `service`/`service_name` sai hoặc thiếu tenant | Kiểm tra stream labels, scope và query đã sinh |
| Trace ID có nhưng Tempo báo không tìm thấy | Không ingest, hết retention, wrong datasource/tenant hoặc ID sai | Xác minh ID, Tempo datasource và ingestion/retention |
| Bảng số khác nhau dù time URL giống | Query windows, interval hoặc recording rules khác | So PromQL/TraceQL/LogQL và time range từng panel |
| Người nhận thấy UTC khác giờ địa phương | Grafana timezone/browser khác | Ghi timezone rõ, so absolute timestamps |
| Chia sẻ short URL nhưng người nhận không tái hiện được | Link bị tạo từ trạng thái khác, chưa kiểm thử | Mở link mới và so variables/time trước khi bàn giao |
| Một variable bị ẩn nhưng vẫn ảnh hưởng query | URL không truyền biến ẩn quan trọng | Kiểm tra tất cả variables/query filters; khóa scope ở backend |
| Link tới logs lộ dữ liệu nhạy cảm trong ticket | Query string chứa PII/token | Không chia sẻ raw secrets; dùng correlation ID và cơ chế quyền |
| Click link được nhưng kết quả khác vài phút sau | Ingestion delay/retention/backend cập nhật | Ghi thời điểm kiểm tra, time window cố định và bằng chứng khi cần |

### 12.1. Quy trình khắc phục theo lớp

Khi nhận “link không đúng”, đi theo thứ tự:

1. **Đích:** hostname, dashboard UID/panel/Explore có đúng không?
2. **Tổ chức/quyền:** user có đăng nhập đúng org và có quyền?
3. **Thời gian:** from/to là relative hay absolute? Đơn vị có phải milliseconds?
4. **Variables:** có đủ `var-*` và đúng tên đích? Có duplicate keys không?
5. **Giá trị:** các option có tồn tại ở đích không? All/multi-value có nhất quán?
6. **Dependencies:** environment/cluster/namespace có làm service bị reset?
7. **Datasource:** panel đích lấy dữ liệu từ UID/tenant nào?
8. **Query:** label scopes, time windows và interval có tương đương?
9. **Render/interpolation:** macro đã được nội suy/URL-encode đúng chưa?
10. **Dữ liệu:** có ingest delay, retention, missing metrics/traces/logs không?

Đừng thay nhiều thiết lập cùng lúc. Ghi lại URL và biến trước/sau một thay đổi để biết lỗi nằm ở tầng nào.

### 12.2. Dữ liệu trống khác lỗi link

Một link đúng có thể mở **No data** khi:

- Không có traffic trong time range.
- Metric label không tồn tại do version mới.
- Trace sampling khiến yêu cầu cụ thể không được lưu.
- Logs/metrics/traces chưa được ingest hoặc đã hết retention.
- Người xem không có quyền.

Hãy phân biệt **liên kết không khôi phục ngữ cảnh** với **liên kết khôi phục đúng nhưng không có dữ liệu**. Không biến No data thành 0 hoặc chuyển sang service khác chỉ để có biểu đồ.

### 12.3. Tên biến trùng không bảo đảm cùng ý nghĩa

Hai dashboards đều có `service` nhưng một nơi định nghĩa là tên Kubernetes workload, nơi khác là OpenTelemetry `service.name`. Các giá trị có thể khác hoặc ánh xạ nhiều–một. Khi link chuyển sang dashboard chi tiết, phải xác định **hợp đồng danh tính service**: tên nào, môi trường nào, namespace nào, có được normalize không.

### 12.4. Kiểm tra đúng time range nhưng còn mất route

Khi link từ Table một route cụ thể mà dashboard nguồn chọn `route=All`, macro `__all_variables` sẽ giữ **All** chứ không biết route người dùng vừa click. Cần lấy route từ **row data**. Đây là một trong những khác biệt quan trọng nhất giữa link theo dashboard context và link theo data point context.

### 12.5. Query variable của đích có thể thay đổi sau khi time range đổi

Một số variables được cấu hình refresh on time range change. Khi mở link với một khoảng sự cố cũ, danh sách service/route có thể chỉ chứa labels xuất hiện trong khoảng đó. Nếu giá trị truyền không tồn tại trong option list, destination có thể không hiển thị đúng lựa chọn. Kiểm tra query variable và thời gian khi chẩn đoán, không chỉ so URL.

## 13. Ma trận kiểm thử trước khi công bố liên kết

### 13.1. Kiểm thử dựa trên mục tiêu, không chỉ click một lần

Lập ma trận để liên kết được thử trong các tình huống có thể làm lộ lỗi:

| Trường hợp | Time | Variables | Kỳ vọng |
| --- | --- | --- | --- |
| Bookmark vận hành | Relative `now-1h` | production/checkout | Link luôn mở một giờ gần nhất |
| Incident lịch sử | Absolute 15 phút | production/checkout/route | Mở đúng cửa sổ cũ |
| Biến không mặc định | Absolute | staging/inventory | Đích không tự trở về production/checkout |
| Multi-value | Relative hoặc absolute | checkout + inventory | Hai lựa chọn được giữ |
| Include All | Relative | All services | Đích dùng All với ngữ nghĩa được ghi rõ |
| Chained variables | Absolute | environment/cluster/namespace/service | Con có option hợp lệ theo cha |
| Row data link | Absolute | route từ row | Đích chọn đúng route đã click |
| Đổi tên biến giữa dashboards | Absolute | source service → target app | Mapping khớp |
| Chuyển Prometheus → Loki | Absolute | service + environment | Logs đúng stream và time |
| Chuyển Loki → Tempo | Theo Trace ID | tenant + trace | Trace mở đúng |
| User thiếu quyền | Bất kỳ | Bất kỳ | Access denied đúng chính sách, không lộ dữ liệu |
| Không có dữ liệu | Absolute ngoài retention | Bất kỳ | Thông báo No data, không đổi scope âm thầm |

### 13.2. Bốn câu hỏi nghiệm thu

Một link được xem là đạt yêu cầu nếu:

1. **Đúng đích:** đã mở đúng dashboard/Explore/panel được yêu cầu?
2. **Đúng thời gian:** From/To có cùng ý nghĩa với nguồn hoặc incident window?
3. **Đúng bộ lọc:** environment, service, route, cluster và các biến liên quan có khớp?
4. **Đúng quyền và dữ liệu:** datasource/tenant có đúng; người nhận thấy dữ liệu trong phạm vi được cấp?

Kết quả **Access denied đúng chính sách** không phải “link đã hoàn toàn hỏng”; điều đó cho thấy cần xử lý quyền riêng. Tuy nhiên, một link chưa thể được nghiệm thu cho nhóm người nhận mục tiêu nếu họ không thể hoàn thành workflow cần thiết.

### 13.3. Cách ghi bằng chứng kiểm tra

Một mẫu bảng bàn giao:

| Trường | Ví dụ ghi nhận |
| --- | --- |
| Link source | Checkout Service Health, panel 5xx by route |
| Link target | Checkout Route Detail, UID `route-detail-uid` |
| Action | Click row `POST /orders` |
| Source time | Absolute 10:15–10:30 UTC |
| Destination time | Absolute 10:15–10:30 UTC |
| Source variables | production/checkout |
| Destination variables | production/checkout/POST /orders |
| Datasource/tenant | Prometheus production / tenant được phép |
| Link access | PASS với tài khoản có quyền |
| Data match | Đã đối chiếu query/event population |
| Result | PASS / FAIL / NOT_VERIFIED |

Không ghi API token, cookie, session ID hoặc URL chứa secrets vào bảng nghiệm thu.

### 13.4. Phân biệt kiểm tra cú pháp và kiểm tra tác động

- **Cú pháp:** URL có `from`/`to`/`var-*`, đúng separators/encoding.
- **Giao diện:** destination time picker/variables khôi phục đúng.
- **Dữ liệu:** cùng câu hỏi vận hành trả kết quả có thể đối chiếu.
- **Quyền:** người được ủy quyền truy cập được; người không có quyền không được lộ dữ liệu.

Chỉ đạt bước đầu tiên không có nghĩa link dùng được trong sự cố. Cần kiểm tra cả bốn lớp khi công bố liên kết quan trọng.

### 13.5. Hướng dẫn ghi link trong runbook

Runbook nên có hai loại link:

- **Live context:** bookmark `now-30m` để bắt đầu ca trực hoặc triage hiện tại.
- **Incident replay:** hướng dẫn người trực chọn absolute window và copy URL cùng values đã chọn; có thể cung cấp một ví dụ minh họa.

Ghi rõ dashboards nào có variable names khác nhau và links nào cần quyền Loki/Tempo. Khi đổi UID, rename variables hoặc cập nhật provisioning, đây là nơi cần review lại.

## 14. Bài thực hành: chia sẻ dashboard giữ đúng time và variables

### 14.1. Mục tiêu và điều kiện

Trong một Grafana lab được phép truy cập, thiết kế và kiểm thử các liên kết giữa:

- **Dashboard A:** `Checkout Service Health`, có các variables `environment`, `cluster`, `service`.
- **Dashboard B:** `Checkout Route Detail`, có thêm variable `route`.
- **Panel Table:** chứa danh sách routes và error ratio, có Data link tới Dashboard B.
- **Explore:** Prometheus là nguồn metrics; Loki/Tempo là tùy chọn để mở logs/traces.

Điều kiện lab:

- Có quyền **xem** cả hai dashboards và quyền **chỉnh sửa** dashboard/panel lab nếu phải tạo link.
- Có Prometheus datasource hoặc test data được quản trị của lab.
- Có ít nhất hai giá trị service/environment hợp lệ để thử **non-default**.
- Nếu không có Loki/Tempo hoặc không có đủ quyền, ghi **NOT_VERIFIED** thay vì tuyên bố link hoạt động.
- Không sửa folder, permissions, production dashboard hay datasource thật khi chưa được ủy quyền.

### 14.2. Bộ ngữ cảnh thử nghiệm

Sử dụng dữ liệu **giả định để lập test case**:

```text
Source dashboard: Checkout Service Health
Target dashboard: Checkout Route Detail
Source variables:
  environment = production
  cluster = ap-southeast-1
  service = checkout
Selected row:
  route = POST /orders
Incident window:
  fixed 15-minute interval (absolute, UTC)
Secondary test:
  environment = staging
  service = inventory
  relative time = now-1h to now
```

Người học phải thay bằng values thực tế của lab. Không suy ra rằng routes/services này đã có trong Prometheus/Loki/Tempo nếu chưa kiểm tra.

### Phần A — Kiểm tra dữ liệu và thiết kế bộ biến

1. Ghi Grafana version, organization và dashboard folder của lab.
2. Ghi dashboard UID nguồn/đích, khác với dashboard title hoặc slug.
3. Xác định Prometheus datasource UID thực tế cho cả hai dashboard.
4. Xác định tên kỹ thuật và display label của mọi variable nguồn.
5. Xác định tên kỹ thuật và options của mọi variable đích.
6. Ghi rõ biến nào single-select, multi-value hoặc Include All.
7. Kiểm tra parent dependencies: environment → cluster → service → route.
8. Xác nhận các routes trong Table là route templates, không chứa request IDs nhạy cảm.

### Phần B — Tạo URL cố định có thể tái hiện

9. Mở Dashboard A, chọn production/checkout hoặc values hợp lệ của lab.
10. Chọn một absolute time range dài 15 phút trong time picker.
11. Xác nhận FROM/TO hiện đúng timezone mong muốn.
12. Copy dashboard link bằng UI hiện hành; ghi URL vào tài liệu lab được phép.
13. Kiểm tra URL có time params và các `var-*` cần thiết.
14. Mở link trong tab mới hoặc browser session được phép; xác nhận cùng time range và variables.
15. Nếu link thiếu context, chỉnh lại cách share và test; không chỉ sửa dashboard default.
16. Ghi riêng một relative link `now-1h` làm bookmark và giải thích vì sao nó không tái hiện cửa sổ incident sau một ngày.

### Phần C — Tạo dashboard link giữ ngữ cảnh

17. Trong Dashboard A, mở phần Dashboard Links/Settings thích hợp.
18. Tạo link tới Dashboard B với tên hành động rõ: `Xem chi tiết route checkout`.
19. Bật include current time range khi UI hỗ trợ.
20. Bật include current template variables khi dashboards dùng chung tên biến.
21. Nếu tên biến khác, tạo mapping bằng URL parameters `var-<destination-name>`.
22. Lưu cấu hình và click link khi source đang ở **non-default** time/variables.
23. So From/To và selected variables ở Dashboard B với Dashboard A.
24. Ghi PASS/FAIL cho trường hợp service hoặc route không tồn tại trong variable options của đích.

### Phần D — Tạo data link theo row

25. Trong Dashboard A, chọn panel Table chứa field `route` và kiểm tra frame/field names.
26. Tạo Data link có title `Điều tra route đang chọn`.
27. Thêm time macro `${__url_time_range}` hoặc cơ chế UI tương đương.
28. Truyền environment và service từ source variables, hoặc dùng `${__all_variables}` nếu không cần ghi đè biến trùng.
29. Truyền `var-route` từ field route của row đã click, không lấy nhầm route=All ở dashboard source.
30. Kiểm tra URL không chứa hai `var-route` trái nhau.
31. Click row có ký tự đặc biệt như `POST /orders` và xác minh URL encoding.
32. Xác nhận Dashboard B đang hiển thị đúng route và absolute time window.

### Phần E — Kiểm tra nhiều lựa chọn và datasource

33. Nếu dashboard hỗ trợ multi-value, chọn hai services và copy link; xác minh cả hai được khôi phục ở đích.
34. Thử Include All; ghi rõ ý nghĩa All ở nguồn/đích và query matcher dùng `=~` khi cần.
35. Chuyển environment sang staging; kiểm tra chained variables không rơi về default sai.
36. Mở Panel menu → Explore nếu có; kiểm tra time range và Prometheus datasource UID.
37. Nếu có Loki, mở logs cho service/time range tương ứng; kiểm tra stream labels, query và quyền.
38. Nếu có Tempo, mở một Trace ID hợp lệ hoặc TraceQL search; kiểm tra tenant, time range và quyền.

### Phần F — Bảo mật, thử lỗi và bàn giao

39. Kiểm tra link không chứa password, token, cookie, email hoặc request payload nhạy cảm.
40. Dùng một tài khoản được phép xem (nếu lab cung cấp) để thử link và xác nhận quyền chính xác; không thử vượt quyền.
41. Thử một time window không có dữ liệu hoặc ngoài retention; phân biệt No data với link sai context.
42. Thử link sau khi đổi variable/route và xác nhận không có stale value hoặc duplicate key.
43. Ghi rõ kết quả theo ma trận: đích, thời gian, variables, query/datasource và quyền.
44. Hoàn thành phiếu kết quả và bàn giao link đã được kiểm thử cùng mô tả ngữ cảnh cho người nhận.

### 14.3. Phiếu kết quả

| Hạng mục | Ghi nhận |
| --- | --- |
| Grafana version / organization | … |
| Source/target dashboards và UIDs | … |
| Datasource UID/tenant | … |
| Biến nguồn và biến đích | … |
| Chained variables | PASS / FAIL / NOT_APPLICABLE |
| Absolute time link | PASS / FAIL |
| Relative bookmark | PASS / FAIL |
| Dashboard link giữ time | PASS / FAIL |
| Dashboard link giữ variables | PASS / FAIL |
| Data link lấy route từ row | PASS / FAIL |
| Có duplicate `var-*` không? | YES / NO |
| URL encoding giá trị đặc biệt | PASS / FAIL |
| Multi-value / All | PASS / FAIL / NOT_APPLICABLE |
| Explore giữ datasource/query/time | PASS / FAIL / NOT_VERIFIED |
| Loki correlation | PASS / FAIL / NOT_VERIFIED |
| Tempo correlation | PASS / FAIL / NOT_VERIFIED |
| Truy cập đúng quyền | PASS / FAIL / NOT_VERIFIED |
| Không lộ sensitive query parameters | PASS / FAIL |
| Link mở sau retention | No data được giải thích / FAIL / NOT_VERIFIED |
| Tài liệu context đi kèm | PASS / FAIL |
| Kết luận cuối | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** một người khác mở được URL với **cùng absolute time window và cùng environment/service/route**; link theo row giữ đúng route được click; không lộ secrets hoặc dùng link để vượt quyền. Khi có multi-value/All, lựa chọn được khôi phục theo đúng ngữ nghĩa, không tự mặc định lại. Những bước không thể thử với datasource/tenant thật phải được ghi **NOT_VERIFIED**, không được báo PASS dựa trên một URL trông đúng cú pháp.

## 15. Câu hỏi tự kiểm tra

**1. Vì sao link mở đúng dashboard vẫn có thể làm điều tra sai?**  
Vì dashboard có thể dùng time range, service, route, environment hoặc datasource mặc định khác nguồn. Mở đúng trang chưa đồng nghĩa mở đúng tập dữ liệu.

**2. Những thành phần nào cần được xem là ngữ cảnh của một link?**  
Đích đến (dashboard UID/panel/Explore), thời gian, variables/filters, datasource/tenant và quyền truy cập.

**3. `from=now-1h&to=now` khác absolute time thế nào?**  
Relative range trôi theo thời điểm mở. Absolute range cố định những mốc thời gian nên phù hợp tái hiện incident.

**4. Khi bàn giao một sự cố xảy ra hôm qua, nên dùng loại thời gian nào?**  
Chọn **absolute window**, ghi kèm timezone rồi mở lại link để kiểm tra. Không dùng một relative link nếu mục tiêu là xem đúng sự cố hôm qua.

**5. Grafana thường biểu diễn absolute timestamps trong URL bằng đơn vị nào?**  
Unix **milliseconds** cho các tham số `from`/`to` trong các mẫu URL dashboard thông dụng; cần kiểm tra contract của hệ thống đích nếu liên kết sang ứng dụng khác.

**6. Cú pháp truyền biến `service` vào URL dashboard là gì?**  
`var-service=checkout`. Phần sau `var-` phải trùng **tên biến kỹ thuật** ở dashboard đích.

**7. Một link có `var-env=production` có chọn variable tên `environment` không?**  
Không tự động. Phải dùng `var-environment=production` hoặc ánh xạ đúng tên variable đích.

**8. Vì sao cần truyền parent variables trong chained variables?**  
Vì danh sách options của biến con có thể phụ thuộc environment/cluster/namespace. Thiếu parent có thể làm biến con không hợp lệ hoặc reset về default.

**9. Một multi-value variable có thể hiện diện thế nào trong URL?**  
Ví dụ `var-service=checkout&var-service=inventory`. Dashboard đích phải hỗ trợ nhiều lựa chọn và query selector phù hợp.

**10. Vì sao All không phải danh sách cố định?**  
All có thể mở rộng theo tập options/datasource/tenant hiện có. Tập values có thể thay đổi theo thời gian và không phải bằng chứng rằng cùng các services luôn được chọn.

**11. Macro `${__url_time_range}` giải quyết việc gì?**  
Giúp nội suy time range hiện tại thành các tham số URL phù hợp khi chuyển dashboard; tránh tự chép from/to thủ công.

**12. Macro `${__all_variables}` giải quyết việc gì?**  
Giúp truyền template variables hiện có, hữu ích khi dashboard nguồn và đích dùng cùng tên biến. Vẫn cần kiểm tra options/mapping.

**13. Vì sao không nên nối `${__all_variables}` rồi thêm `var-route` nếu nguồn đã có route variable?**  
Vì có thể tạo **duplicate parameters** hoặc giá trị trái nhau. Hãy chọn giữ nguyên biến hoặc đặt route từ row theo một cách duy nhất.

**14. Dashboard link khác data link ở điểm nào?**  
Dashboard link chuyển trang dựa trên dashboard context; data link có thể lấy thêm context của **row/field/series/value** được người dùng chọn.

**15. Vì sao nên dùng Data link cho Table top routes?**  
Vì người dùng muốn mở **route của row vừa click**, không nhất thiết là route variable đang được chọn trên toàn dashboard.

**16. Vì sao route chứa dấu `&` cần URL-encoding?**  
Vì dấu `&` trong query string phân tách các tham số. Nếu nằm trong giá trị mà không encode, URL có thể bị phân tích sai.

**17. Vì sao không nên tự dựng Explore URL từ các tham số ghi nhớ?**  
Vì serialized Explore state và query pane structure có thể thay đổi theo phiên bản. Dùng giao diện Grafana để tạo link rồi kiểm tra datasource/query/time.

**18. Link từ Loki log tới Tempo yêu cầu điều gì ngoài Trace ID?**  
Trace ID phải đúng và có dữ liệu trong Tempo; datasource/tenant, retention và quyền truy cập phải phù hợp. Cần xác nhận log thực sự chứa Trace ID, không chỉ request ID.

**19. Link có `var-tenant=team-a` có tự cấp quyền xem tenant team-a không?**  
Không. Authorization phải được thực thi bởi Grafana/datasource/backend, không dựa vào giá trị URL do người dùng có thể sửa.

**20. Bốn phép kiểm cơ bản trước khi công bố link là gì?**  
Đúng đích, đúng thời gian, đúng variables/filters và đúng quyền/datasource. Cần mở thử link với context không mặc định và ghi rõ trường hợp NOT_VERIFIED.

## 16. Tài liệu tham khảo và phạm vi phiên bản

Những tài liệu chính thức giúp tra cứu UI, macro và mô hình truy cập:

1. [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/): tên variable, lựa chọn, multi-value, All, dependent variables và URL parameters.
2. [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): data links, global/time macros, field/value variables và cách cấu hình.
3. [Grafana — Dashboards](https://grafana.com/docs/grafana/latest/dashboards/): tạo, quản lý và điều hướng dashboards.
4. [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/dashboards/share-dashboards-panels/): lấy/copy links, chia sẻ dashboards/panels và các phương thức xuất dữ liệu.
5. [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/): làm việc với queries/datasources, time range và chia sẻ Explore view.
6. [Grafana — Configure Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/): Tempo, TraceQL, trace-to-logs/metrics và những tùy chọn tích hợp.
7. [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): cú pháp selectors, pipeline và điều kiện lọc log.
8. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): label matchers, range/instant selectors và ngữ nghĩa truy vấn.
9. [Grafana — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/): quyền và vai trò trong Grafana.
10. [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/): quản lý dashboards và datasource bằng cấu hình, tính ổn định của định danh.

**Lưu ý phiên bản:** tên menu như `Dashboard settings → Links`, tên tùy chọn Include current time range/Include current template variables, cách encode Explore state, macro context và các quyền quản trị có thể khác tùy Grafana version, plugin và edition. Dùng **UI của phiên bản đang chạy** và tài liệu phù hợp để tạo/kiểm tra link, đặc biệt khi liên kết giữa nhiều Grafana instances hoặc datasources khác nhau. Các URL, UIDs, labels và timestamps trong bài là **ví dụ minh họa**, không phải tài nguyên đã được xác minh trong môi trường production của người học.

## Ghi nhớ

**Một liên kết Grafana tốt phải bảo toàn câu hỏi điều tra.** Dùng `from`/`to` để giữ thời gian, phân biệt relative bookmark với absolute incident replay; dùng `var-<name>` để truyền lựa chọn biến theo **tên thực ở dashboard đích**. Với dashboards cùng schema variables, các macro như `${__url_time_range}` và `${__all_variables}` giúp tạo data links, nhưng phải kiểm tra multi-value, All, chained variables, URL encoding và tránh tham số trùng. Khi drill down từ metrics sang Loki/Tempo, chuyển đúng service/route/time context và xác minh datasource, query và tenant. **URL không cấp quyền truy cập**, không phải snapshot bất biến và không nên chứa secrets/PII. Cuối cùng, hãy mở thử link từ một lựa chọn không mặc định và xác nhận cả **đích, thời gian, variables lẫn dữ liệu/quyền** trước khi gửi cho người khác.
