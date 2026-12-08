# Phối hợp khoảng thời gian và quyền truy cập khi chuyển tín hiệu

Khi dashboard Prometheus cho thấy tỷ lệ lỗi tăng, người trực thường cần mở logs trong Loki và traces trong Tempo để tìm nguyên nhân. Nếu dashboard đích mở ở một khoảng thời gian khác, service variable bị mất, hoặc người xem không có quyền truy vấn data source, việc chuyển tín hiệu có thể dẫn đến kết quả dễ hiểu nhầm: log không xuất hiện, trace không tìm thấy, hoặc người dùng thấy dashboard trống dù sự cố đã được ghi nhận.

Trong Grafana, **signal correlation** là quá trình chuyển từ một tín hiệu quan sát sang tín hiệu liên quan, đồng thời giữ đủ ngữ cảnh như **thời gian, service, environment, region, trace ID và tenant**. Việc chuyển có thể thực hiện bằng dashboard links, panel data links, Explore, derived fields, trace-to-logs, logs-to-traces và exemplars. Tuy nhiên, liên kết chỉ truyền ngữ cảnh truy vấn; nó không tự cấp quyền truy cập dữ liệu.

Bài học thuộc chương **Liên kết tín hiệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm bài này là **phối hợp khoảng thời gian và quyền truy cập khi chuyển tín hiệu**, giúp người vận hành điều tra liên tục mà vẫn tôn trọng ranh giới dữ liệu.

> **Nguyên tắc:** Một liên kết điều tra tốt phải giữ **đúng khoảng thời gian và đúng bộ lọc cần thiết**, nhưng quyền truy cập phải được kiểm tra lại ở dashboard, data source và backend đích. Không nhúng token, password hoặc tenant tùy ý vào URL. Nếu không có quyền hoặc dữ liệu không tồn tại, giao diện phải thể hiện đúng trạng thái đó.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao thời gian, service, environment, region và tenant là ngữ cảnh cần giữ khi chuyển giữa metrics, logs và traces.
2. Phân biệt **dashboard link**, **panel link**, **data link**, **Explore link**, **derived field** và **trace-to-logs**.
3. Truyền khoảng thời gian qua URL Grafana bằng tham số `from` và `to`.
4. Truyền dashboard variables bằng tham số `var-<variable-name>` và giữ lựa chọn hiện tại khi mở dashboard khác.
5. Dùng built-in data link variables để truyền thời gian và labels của series.
6. Hiểu khác biệt giữa timestamp của event, span start time, log ingestion time và timezone hiển thị.
7. Thiết kế cửa sổ thời gian có phần đệm trước/sau để điều tra nguyên nhân xuất hiện trước hoặc sau tín hiệu.
8. Liên kết từ metrics sang traces bằng exemplars, từ logs sang traces bằng trace ID và từ traces sang logs bằng trace-to-logs.
9. Phân biệt quyền xem dashboard, quyền truy vấn data source, quyền tenant và quyền ở backend.
10. Giải thích vì sao URL, dashboard variable hoặc Trace ID không phải cơ chế cấp quyền.
11. Thiết kế liên kết phù hợp với multi-tenancy, RBAC và data source proxy.
12. Kiểm thử các đường dẫn thành công, No data, thiếu quyền, sai tenant và mất ngữ cảnh trước khi phát hành dashboard.

## 2. Ngữ cảnh cần giữ khi chuyển tín hiệu

Một sự cố có thể được phát hiện ở một hệ thống nhưng nguyên nhân nằm ở hệ thống khác. Ví dụ:

- Prometheus cho thấy p95 latency của checkout tăng.
- Loki ghi nhận sự kiện `payment timeout`.
- Tempo có trace thể hiện span payment gọi database chậm.
- Một deployment mới chỉ ảnh hưởng production ở region apac.

Nếu chuyển từ panel metrics sang Explore mà chỉ giữ service nhưng mất time range, người trực có thể nhìn nhầm log của một giờ khác. Nếu giữ thời gian nhưng mất environment, kết quả có thể trộn staging với production.

### 2.1. Các thành phần ngữ cảnh

| Thành phần | Ví dụ | Vai trò khi chuyển |
|---|---|---|
| **Time range** | 14:00–14:15 UTC | Giữ cùng thời điểm sự cố |
| **Service** | `checkout` | Giới hạn đúng thành phần |
| **Environment** | `prod` | Không trộn production và staging |
| **Region/cluster** | `apac`, `cluster-a` | Tìm đúng phạm vi triển khai |
| **Route/operation** | `POST /orders` | Tập trung vào thao tác cụ thể |
| **Trace ID** | ID của request | Mở đúng trace khi đã có ID |
| **Tenant** | Tenant do backend xác thực | Giới hạn dữ liệu được phép truy cập |
| **Datasource** | Prometheus, Loki hoặc Tempo UID | Chọn đúng nguồn dữ liệu |

Không phải mọi liên kết đều cần truyền tất cả các trường. Hãy truyền những giá trị thực sự cần cho query đích; giữ URL gọn và tránh lộ dữ liệu không cần thiết.

### 2.2. Một hành trình điều tra

~~~mermaid
flowchart LR
    M["Prometheus panel<br/>checkout p95 tăng"] --> L["Loki Explore<br/>cùng time range + service"]
    L --> T["Tempo trace<br/>mở bằng trace ID"]
    T --> D["Đọc span tree<br/>và dependency"]
    D --> M2["Quay lại metrics<br/>xác minh phạm vi ảnh hưởng"]
~~~

Mỗi bước trả lời một câu hỏi khác nhau: **mức độ ảnh hưởng**, **sự kiện đã ghi**, **request cụ thể** và **operation gây chậm**. Khoảng thời gian và bộ lọc phải đủ nhất quán để so sánh được.

## 3. Khoảng thời gian trong Grafana

Grafana dùng khoảng thời gian dashboard/panel để quyết định dữ liệu cần truy vấn. Khi mở liên kết sang dashboard hoặc Explore, cần hiểu tham số thời gian và cách hệ thống biểu diễn chúng.

### 3.1. Relative time và absolute time

Hai kiểu phổ biến:

- **Relative:** `from=now-1h&to=now` — một giờ gần nhất tính tại thời điểm mở.
- **Absolute:** `from=<epoch-milliseconds>&to=<epoch-milliseconds>` — hai mốc thời gian cụ thể.

Relative time tiện cho dashboard vận hành thường xuyên. Absolute time phù hợp khi điều tra incident đã xảy ra và muốn mọi người mở đúng cùng một khoảng.

Ví dụ URL dashboard:

~~~text
/d/abc123/checkout-overview?from=now-30m&to=now
~~~

Ví dụ URL dùng mốc tuyệt đối:

~~~text
/d/abc123/checkout-overview?from=1796712000000&to=1796712900000
~~~

Các số trong ví dụ là epoch milliseconds minh họa. Khi tạo link thực tế, nên dùng giá trị thời gian do Grafana cung cấp trong data link variables hoặc chức năng Copy link.

### 3.2. Tham số from và to

- `from` là thời điểm bắt đầu.
- `to` là thời điểm kết thúc.
- Grafana URL thường chấp nhận relative expressions hoặc epoch milliseconds.
- Nếu thiếu một tham số, dashboard có thể dùng mặc định hoặc time range hiện tại tùy ngữ cảnh.
- Khi cần tái hiện chính xác incident, truyền cả hai.

Không tự chuyển epoch seconds thành milliseconds hoặc ngược lại. Nhầm đơn vị có thể làm dashboard mở ở năm rất xa hoặc một khoảng thời gian không liên quan.

### 3.3. Timezone không thay đổi thời điểm tuyệt đối

Một timestamp UTC và cùng timestamp hiển thị ở timezone địa phương là **một thời điểm**, chỉ khác cách trình bày. Grafana có thể hiển thị theo browser timezone, dashboard timezone hoặc UTC.

Khi chia sẻ incident giữa các đội ở nhiều khu vực:

- Dùng UTC trong mô tả incident và log annotations nếu có thể.
- Truyền thời điểm tuyệt đối qua URL khi cần tái hiện chính xác.
- Ghi timezone trong tài liệu/ticket.
- Không cộng hoặc trừ offset hai lần khi chuyển đổi.

### 3.4. Event time khác ingestion time

Log có thể đến Loki trễ; span có thể được ingest sau khi request hoàn tất. Timestamp của log event/span mô tả thời điểm sự kiện theo instrumentation, còn ingestion time mô tả lúc backend nhận dữ liệu.

Một panel metrics tại 14:05 có thể hiển thị spike trong khi log liên quan chỉ searchable sau đó. Khi điều tra dữ liệu mới, cần xét ingestion delay và thử mở rộng cửa sổ thời gian vừa đủ.

## 4. Chọn cửa sổ thời gian khi chuyển tín hiệu

Không phải lúc nào cũng nên truyền nguyên time range. Một dashboard tổng quan có thể mở 6 giờ, nhưng khi click vào một điểm spike tại 14:05, người vận hành chỉ cần logs/traces quanh thời điểm đó.

### 4.1. Giữ nguyên khoảng thời gian

Dùng khi:
- So sánh cùng một giai đoạn trên metrics, logs và traces.
- Đích là dashboard chi tiết cùng service.
- Điều tra theo incident window đã xác định.
- Người dùng cần đối chiếu nhiều panel trên cùng timeline.

Ví dụ:

~~~text
/d/def456/service-drilldown?from=1796712000000&to=1796712900000&var-service=checkout&var-env=prod
~~~

### 4.2. Dùng cửa sổ tập trung quanh một điểm

Nếu click vào điểm thời gian `t`, có thể mở cửa sổ từ **t − 2 phút** đến **t + 5 phút**. Phần đệm giúp nhìn thấy nguyên nhân xuất hiện trước spike và tác động tiếp diễn sau spike.

Đây là một lựa chọn điều tra, không phải quy tắc cố định. Chọn phần đệm dựa trên:
- Độ dài request/trace.
- Ingestion delay.
- Độ trễ queue và retry.
- Chu kỳ scrape metrics.
- Thời điểm deploy hoặc thay đổi cấu hình.

### 4.3. Không thu hẹp quá mức

Một trace bắt đầu trước mốc spike và kết thúc sau mốc đó có thể bị bỏ sót nếu time range quá hẹp. Tương tự, lỗi downstream có thể xuất hiện trước khi dashboard tổng hợp phản ánh latency.

Nếu không chắc, mở rộng cửa sổ, xác định event timestamp và sau đó thu hẹp.

### 4.4. Không mở rộng tùy tiện

Cửa sổ quá rộng có thể:
- Tăng số lượng log entries và traces cần truy vấn.
- Làm kết quả khó đọc.
- Tăng chi phí query.
- Hiển thị sự kiện từ deployment/incident khác.

Dùng time range nhỏ nhất vẫn bao phủ hành trình cần điều tra.

## 5. Truyền dashboard variables qua URL

Grafana dùng query parameter dạng `var-<name>` để truyền giá trị cho dashboard variable.

### 5.1. Ví dụ variables

Giả sử dashboard đích có variables:
- `$service`
- `$env`
- `$region`

URL có thể truyền:

~~~text
/d/def456/service-drilldown?from=now-30m&to=now&var-service=checkout&var-env=prod&var-region=apac
~~~

Tên parameter phải khớp chính xác tên variable trong dashboard. `var-service` tương ứng variable tên `service`.

### 5.2. Multi-value variables

Nếu variable cho phép nhiều giá trị hoặc All, cách biểu diễn và encoding phụ thuộc Grafana và loại variable. Không tự nối các giá trị tùy ý rồi giả định query sẽ hiểu đúng.

Khi tạo link từ panel:
- Dùng built-in data link variable hoặc lựa chọn Include current template variables nếu có.
- Kiểm tra URL do Grafana tạo.
- Mở link bằng cùng dashboard variable definitions.
- Xác minh multi-value/All được nội suy đúng ở query đích.

### 5.3. Include current template variables

Dashboard links và data links có thể cung cấp tùy chọn giữ các template variables hiện tại. Dùng tùy chọn này khi dashboard đích có cùng tên variables và cùng ý nghĩa.

Không truyền một biến `service` từ dashboard nguồn sang dashboard đích nếu hai biến có ngữ nghĩa khác nhau, ví dụ một bên là caller service còn bên kia là destination service.

### 5.4. Giá trị variable không phải bộ lọc bảo mật

Người dùng có thể chỉnh URL hoặc thay `var-env=prod` thành `var-env=staging`. Vì vậy, variables chỉ giúp lựa chọn dữ liệu cho giao diện/query. **Authorization phải được thực thi ở Grafana và backend data source**, không dựa vào việc ẩn lựa chọn trong dropdown.

## 6. Dashboard links và panel data links

Grafana cung cấp nhiều loại liên kết. Chọn đúng loại sẽ giúp người dùng giữ ngữ cảnh mà không tạo URL khó bảo trì.

| Loại link | Gắn ở đâu | Mục đích |
|---|---|---|
| **Dashboard link** | Dashboard settings | Chuyển sang dashboard liên quan |
| **Panel link** | Panel options | Mở dashboard/URL liên quan tới panel |
| **Data link** | Field/series/value trong panel | Chuyển từ một giá trị cụ thể sang chi tiết |
| **Explore link** | Panel hoặc Explore UI | Mở query trong Explore |
| **Derived field link** | Loki datasource/log details | Tạo link từ field trong log, ví dụ trace ID |
| **Trace-to-logs** | Tempo datasource/trace view | Tìm logs liên quan tới trace |
| **Exemplar link** | Metrics panel | Mở trace liên quan observation nếu được cấu hình |

### 6.1. Dashboard link

Dùng khi mọi người cần chuyển từ dashboard overview sang dashboard service detail. Có thể giữ time range và template variables qua cấu hình link.

### 6.2. Data link

Dùng khi click một điểm hoặc giá trị cụ thể. Ví dụ click series `checkout` trong panel error rate để mở dashboard chi tiết của checkout.

### 6.3. Explore link

Dùng khi cần chuyển sang chế độ điều tra tự do. Grafana có thể tạo link Explore dựa trên datasource và query hiện tại. Do cấu trúc URL Explore có thể thay đổi theo phiên bản, ưu tiên chức năng tạo/copy link của Grafana thay vì tự xây payload URL phức tạp.

### 6.4. Chọn link đích theo mục tiêu

- Muốn xem thêm KPI cùng service → dashboard detail.
- Muốn đọc từng log entry → Loki Explore.
- Muốn mở đúng trace → Tempo trace link/Trace ID.
- Muốn thử query khác → Explore.
- Muốn mở runbook → URL tài liệu vận hành được phê duyệt.

## 7. Dùng built-in variables trong data links

Data links có thể dùng các biến nội bộ của Grafana để tạo URL dựa trên dữ liệu panel.

### 7.1. Giữ time range hiện tại

Trong data link, các biến `__from` và `__to` có thể cung cấp mốc thời gian hiện tại của dashboard/panel dưới dạng epoch milliseconds.

Ví dụ:

~~~text
/d/def456/service-drilldown?from=${__from}&to=${__to}
~~~

Khi click, Grafana thay thế các placeholder bằng giá trị runtime. Nếu tự gõ URL trong nơi không hỗ trợ data link interpolation, placeholder có thể không được thay thế.

### 7.2. Truyền label của series

Nếu query trả series có label `service`, data link có thể dùng field-label variable phù hợp, ví dụ:

~~~text
/d/def456/service-drilldown?from=${__from}&to=${__to}&var-service=${__field.labels.service}
~~~

Tên field/label phải khớp kết quả query và phiên bản Grafana. Kiểm tra preview URL trong editor trước khi lưu.

### 7.3. Truyền trace ID

Nếu một field trong bảng chứa trace ID, data link có thể mở trace theo ID qua Tempo datasource hoặc dashboard trung gian. Hãy dùng cấu hình link do Grafana/Tempo hỗ trợ; không ghép một URL giả định nếu chưa xác minh route và datasource UID.

### 7.4. URL encoding

Giá trị có khoảng trắng, dấu `/`, `?`, `&`, `#` hoặc ký tự đặc biệt phải được encode đúng. Dùng chức năng interpolation/encoding của Grafana và kiểm tra URL cuối cùng. Không tự nối raw log message hoặc SQL vào URL vì có thể làm hỏng link và lộ dữ liệu nhạy cảm.

## 8. Chuyển từ metrics sang logs

Một panel Prometheus thường cho thấy **điều gì đang thay đổi**: error ratio tăng, request rate giảm hoặc p95 latency tăng. Loki có thể giúp xem **sự kiện cụ thể** quanh thời điểm đó.

### 8.1. Ví dụ dashboard nguồn

Panel có query theo service:

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod", status=~"5.."}[5m])
)
~~~

Khi click series checkout, dashboard đích cần nhận:
- `service=checkout`
- `env=prod`
- `from` và `to` của cửa sổ hiện tại hoặc cửa sổ tập trung.
- Region nếu panel đang nhóm theo region.

### 8.2. Mở Loki Explore

Query đích có thể là:

~~~logql
{env="prod", service="checkout"} |= "timeout"
~~~

Đây là ví dụ minh họa; log labels thực tế có thể khác. Nếu cần điều tra mọi logs trong cửa sổ, bỏ line filter `timeout` để không bỏ sót nguyên nhân khác.

### 8.3. Giữ time range khi chuyển

Một dashboard link có thể truyền `from` và `to`. Nếu muốn mở cửa sổ quanh điểm được click, dùng timestamp của điểm dữ liệu trong data link và áp dụng phần đệm phù hợp. Hãy xác nhận giá trị timestamp đó là thời gian của điểm/field, không phải thời điểm trình duyệt click.

### 8.4. Metrics và logs có thể không khớp tuyệt đối

- Prometheus scrape theo chu kỳ; một điểm rate đại diện cửa sổ tổng hợp.
- Loki lưu event theo timestamp trong log; log có thể đến trễ.
- Metrics có thể ghi request count đầy đủ, logs có thể bị sampling hoặc drop.
- Một request có thể sinh nhiều log entries.

Vì vậy, giữ time range giúp so sánh cùng giai đoạn nhưng không đảm bảo hai nguồn có cùng độ bao phủ hoặc cùng đơn vị quan sát.

## 9. Chuyển từ logs sang traces bằng trace ID

Một log entry có thể chứa Trace ID. Đây là đường dẫn nhanh từ event cụ thể tới toàn bộ distributed trace.

### 9.1. Ví dụ log có trace ID

~~~json
{
  "timestamp": "2026-12-08T14:05:12Z",
  "service": "checkout",
  "env": "prod",
  "level": "error",
  "message": "payment timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

### 9.2. Derived fields trong Loki datasource

Grafana Loki datasource có thể cấu hình **Derived fields** để nhận diện trace ID trong log line và tạo liên kết tới Tempo.

Một cấu hình thường cần:
- Tên field/label hiển thị, ví dụ `TraceID`.
- Regex trích trace ID từ nội dung log hoặc parsed field.
- Datasource Tempo đích hoặc URL phù hợp.
- Cách chuyển trace ID sang trace view.
- Cấu hình internal link/external link theo nhu cầu.

Cú pháp regex và các trường cấu hình cụ thể phụ thuộc datasource plugin/Grafana version. Dùng giao diện datasource configuration và kiểm tra link trên log mẫu.

### 9.3. Mở đúng trace

Khi click trace ID:
1. Grafana lấy ID từ log entry.
2. Link mở Tempo datasource/trace view đã cấu hình.
3. Trace view tìm trace có ID đó.
4. Người dùng cần có quyền truy vấn Tempo và tenant chứa trace.

Nếu trace ID bị cắt, log có format khác hoặc trace hết retention, link có thể mở nhưng không tìm thấy trace.

### 9.4. Trace ID không thay thế time range/tenant

Trace ID thường đủ để định danh trace, nhưng backend vẫn cần tenant context và quyền. Nếu có nhiều tenants, cấu hình link phải dùng datasource/tenant được cấp, không lấy tenant từ một field log do người dùng kiểm soát.

## 10. Chuyển từ traces sang logs

Trace viewer giúp tìm span chậm hoặc lỗi. **Trace-to-logs** giúp mở các log entries liên quan đến trace hoặc span đó.

### 10.1. Cấu hình Trace to logs

Tempo datasource trong Grafana có thể cấu hình mapping tới Loki, thường dựa trên:
- Loki datasource UID.
- Resource attributes hoặc span attributes cần chuyển thành log filters.
- Trace ID/span ID nếu log schema có ghi các ID này.
- Các tags/labels cần thiết như service, namespace, environment.
- Time range tương đối quanh span/trace.

Tên option và mức hỗ trợ tùy phiên bản Grafana/Tempo datasource. Kiểm tra phần Trace to logs của datasource settings.

### 10.2. Ví dụ query log theo trace ID

~~~logql
{env="prod", service="checkout"} |= "4bf92f3577b34da6a3ce929d0e0e4736"
~~~

Query trên chỉ là minh họa khi trace ID xuất hiện trong log line. Nếu trace ID là JSON field, dùng JSON parser/filter hoặc derived field phù hợp. Nếu trace ID không được log, không thể tạo correlation chính xác chỉ bằng cách truyền service name.

### 10.3. Chọn khoảng thời gian quanh span

Một trace có thể kéo dài vài giây hoặc vài phút. Khi mở logs:
- Giữ khoảng thời gian chứa span start/end.
- Có thể thêm phần đệm trước/sau để tìm log trước khi lỗi xảy ra.
- Dùng trace ID để thu hẹp chính xác hơn.
- Không chỉ lọc theo service nếu trace đi qua nhiều services.

### 10.4. Span ID và trace ID có phạm vi khác nhau

Trace ID tìm tất cả log events liên quan toàn hành trình nếu các service ghi cùng ID. Span ID có thể giúp tập trung vào một operation cụ thể nếu ứng dụng log span ID. Không giả định mọi logger đều ghi cả hai.

## 11. Chuyển từ metrics sang traces bằng exemplars

**Exemplar** là một mẫu observation có thể liên kết tới trace, thường hữu ích khi điều tra histogram latency.

### 11.1. Điều kiện cần

Để click từ metrics sang trace:
- Instrumentation phải ghi exemplar/trace context.
- Client/exporter và Prometheus phải hỗ trợ lưu exemplar.
- Grafana panel phải bật/hiển thị exemplars phù hợp.
- Trace ID trong exemplar phải được giữ trong Tempo.
- Tempo datasource và trace link phải được cấu hình.

Không phải mọi request đều có exemplar; exemplar không thay thế trace sampling policy.

### 11.2. Ví dụ điều tra latency

1. Mở panel p95 hoặc histogram của checkout.
2. Chọn exemplar marker gần thời điểm latency tăng.
3. Mở trace liên quan.
4. Xem span tree và tìm operation chiếm critical path.
5. Mở logs liên quan để đọc exception hoặc dependency message.

### 11.3. Exemplar không phải mẫu đại diện toàn bộ traffic

Exemplar giúp chọn một observation cụ thể để điều tra. Không dùng một exemplar đơn lẻ để suy ra nguyên nhân của toàn bộ spike hoặc đại diện toàn bộ request population.

## 12. Phối hợp nhiều tín hiệu trên cùng một timeline

Khi các nguồn dùng cùng thời gian, dashboard có thể trình bày:
- Request rate và error ratio từ Prometheus.
- Log event rate hoặc log volume từ Loki.
- Trace search/results hoặc exemplars từ Tempo.
- Deployment annotations và incident markers.

### 12.1. Dùng cùng timezone và mốc thời gian

Đảm bảo các panels dùng cùng dashboard time range hoặc time override có chủ đích. Nếu một panel dùng relative time override riêng, ghi rõ vì nó có thể không đồng bộ với các panel còn lại.

### 12.2. Dùng annotations cho thay đổi hệ thống

Ghi mốc deploy, config change, feature flag hoặc incident start. Khi click sang logs/traces, giữ mốc thời gian quanh annotation để xác định tín hiệu nào thay đổi trước.

### 12.3. Không nhầm thời điểm hiển thị với thời điểm xử lý

- Metrics có scrape/evaluation interval.
- Logs có event timestamp và ingestion delay.
- Traces có span timestamps từ nhiều service.
- Dashboard có timezone hiển thị.

Khi so sánh, xem độ trễ và clock skew. Một tín hiệu hiển thị trước không nhất thiết đã xảy ra trước nếu nguồn timestamp không đồng bộ.

## 13. Quyền truy cập: dashboard, data source và backend

Một liên kết có thể mở được dashboard nhưng query không chạy. Hoặc người dùng có thể xem dashboard nhưng không được truy vấn Explore. Đó là vì quyền thường có nhiều lớp.

| Lớp quyền | Kiểm soát điều gì? | Ví dụ |
|---|---|---|
| **Authentication** | Ai đang đăng nhập | SSO, OAuth, local account |
| **Organization** | Người dùng đang ở tổ chức Grafana nào | Org A hoặc Org B |
| **Folder/dashboard permissions** | Ai được xem/sửa dashboard | Viewer, Editor, Admin hoặc team permissions |
| **Datasource permissions** | Ai được query data source theo edition/cấu hình | Team được phép dùng Loki |
| **RBAC** | Quyền thao tác chi tiết | Query datasource, edit datasource, manage alert |
| **Backend authorization** | Dữ liệu nào thực sự được trả về | Tenant, namespace, project, account |
| **Network/proxy policy** | Đường đi tới backend | Grafana server proxy, gateway, private network |

### 13.1. Quyền xem dashboard không tự cấp quyền data source

Một người có thể xem panel đã được chia sẻ nhưng không có quyền tạo query mới trong Explore. Tùy cấu hình Grafana, panel query có thể chạy qua server-side datasource proxy với quyền/identity của Grafana hoặc theo cơ chế xác thực riêng.

Cần kiểm tra chính sách thực tế của tổ chức: ai được xem dashboard, ai được query datasource, và backend đánh giá identity/tenant nào.

### 13.2. Datasource permissions tùy edition và cấu hình

Các tính năng phân quyền data source và RBAC chi tiết có thể khác giữa Grafana OSS, Enterprise và Grafana Cloud, cũng như phiên bản và cấu hình triển khai. Không giả định mọi instance có cùng bộ permission controls.

Dùng cơ chế mà tổ chức đang triển khai; nếu không có datasource-level permissions, cần kiểm soát qua organization, proxy, backend auth hoặc các lớp hạ tầng khác.

### 13.3. Quyền Explore có thể khác quyền dashboard

Explore thường cho phép người dùng tự tạo query. Một người chỉ cần xem dashboard có thể không cần quyền Explore hoặc quyền query rộng. Cấp quyền theo vai trò công việc và data source cần thiết.

## 14. Multi-tenancy: giữ đúng tenant khi chuyển tín hiệu

Loki và Tempo thường có thể được triển khai với tenant isolation. Prometheus-compatible backends cũng có thể phân vùng dữ liệu theo tenant/project.

### 14.1. Tenant context phải đáng tin cậy

Một số triển khai Loki/Tempo dùng header như `X-Scope-OrgID` do gateway hoặc reverse proxy thiết lập. Cách truyền tenant phụ thuộc kiến trúc. Không để người dùng tự nhập tenant tùy ý vào dashboard variable rồi gửi thẳng tới backend.

### 14.2. Dashboard variable không phải tenant authorization

Ví dụ `$tenant=team-a` chỉ là một giá trị query. Nếu backend tin một header do client kiểm soát, người dùng có thể thử đổi tenant. Tenant phải được xác định/kiểm tra bởi lớp xác thực đáng tin cậy.

### 14.3. Liên kết phải mở trong tenant đã được cấp

Khi mở từ Loki sang Tempo:
- Dùng Tempo datasource đã cấu hình đúng tenant/auth.
- Không lấy tenant ID từ log body hoặc query parameter không tin cậy.
- Xác minh người dùng có quyền với tenant đích.
- Nếu không có quyền, hiển thị access denied theo đúng cơ chế.

### 14.4. Không trộn dữ liệu giữa tenants

Không tạo dashboard tổng hợp cross-tenant nếu chưa có quyền và mục đích rõ ràng. Một link có thể truyền service name và thời gian, nhưng tenant boundary vẫn phải được áp dụng độc lập.

## 15. URL, secrets và thông tin nhạy cảm

URL có thể xuất hiện trong browser history, reverse proxy logs, audit logs, referrer headers hoặc được chia sẻ qua ticket/chat.

Không đưa vào URL:
- Password, API key, bearer token hoặc session cookie.
- Authorization headers.
- Raw log message có PII.
- SQL statement chứa dữ liệu người dùng.
- Tenant credential hoặc secret dùng để đổi tenant.
- Payload request/response nhạy cảm.

Chỉ truyền những giá trị truy vấn cần thiết như time range, service, environment, region hoặc trace ID theo chính sách nội bộ.

### 15.1. Trace ID có thể là dữ liệu nhạy cảm theo ngữ cảnh

Trace ID thường không phải credential, nhưng trace có thể chứa metadata nội bộ. Chỉ chia sẻ link tới người có quyền truy cập. Tránh đưa trace ID vào public URL hoặc kênh bên ngoài nếu không được phép.

### 15.2. Dùng datasource proxy và secret management

Credentials của data source nên được lưu trong cấu hình/secret store của Grafana hoặc nền tảng triển khai. Không đặt credentials trong dashboard JSON, data link URL hoặc provisioning file không được bảo vệ.

### 15.3. Chia sẻ link không đồng nghĩa chia sẻ dữ liệu

Người nhận cần đăng nhập và có quyền. Một URL dashboard chỉ xác định tài nguyên và query context; nó không nên mang theo credential hoặc tự mở rộng quyền.

## 16. Xây data link chuyển từ panel sang dashboard chi tiết

Giả sử dashboard tổng quan có panel error ratio theo service. Người trực click series checkout để mở dashboard chi tiết.

### 16.1. Điều kiện nguồn

Panel query trả labels:
- `service`
- `region`
- `env`

Dashboard đích có variables cùng tên và ý nghĩa.

### 16.2. Cấu hình link

Trong panel editor:
1. Mở phần **Data links**.
2. Thêm link tới dashboard service detail.
3. Bật tùy chọn giữ time range nếu có.
4. Bật tùy chọn include current template variables nếu phù hợp.
5. Nếu cần, dùng biến field labels để truyền service/region.
6. Đặt title rõ, ví dụ **Open service investigation**.
7. Preview URL và kiểm tra giá trị nội suy.

Ví dụ URL minh họa:

~~~text
/d/def456/service-drilldown?from=${__from}&to=${__to}&var-service=${__field.labels.service}&var-region=${__field.labels.region}&var-env=prod
~~~

Nếu env cũng là label của series, có thể lấy từ field label tương ứng thay vì hardcode `prod`. Hardcode chỉ phù hợp khi panel được cố định production và tên panel nói rõ điều đó.

### 16.3. Kiểm tra dashboard đích

- Variables tồn tại đúng tên.
- `from`/`to` không bị đảo hoặc sai đơn vị.
- Service/region được nội suy đúng.
- User có quyền xem dashboard và query datasource đích.
- Dashboard đích không mặc định ghi đè time range truyền vào.

## 17. Tạo luồng link từ Loki sang Tempo

### 17.1. Kiểm tra log schema

Xác nhận log có field trace ID ổn định, ví dụ `trace_id`, `traceID` hoặc `trace.id`. Tên có thể khác giữa ứng dụng.

### 17.2. Cấu hình derived field

Trong Loki datasource:
1. Mở datasource settings với quyền cấu hình.
2. Tìm phần **Derived fields**.
3. Đặt tên field hiển thị.
4. Thêm regex hoặc mapping trích trace ID.
5. Chọn Tempo datasource đích nếu UI hỗ trợ internal link.
6. Lưu và thử trên log entry mẫu.

### 17.3. Xác minh link

Click link và xác nhận:
- Trace ID đầy đủ.
- Tempo datasource UID đúng.
- Tenant/auth context đúng.
- Trace còn trong retention.
- Người dùng có quyền truy vấn Tempo.

Nếu link lỗi, copy Trace ID và thử lookup trực tiếp trong Explore để phân biệt lỗi link với lỗi dữ liệu/quyền.

## 18. Tạo luồng link từ Tempo sang Loki

Trong Tempo datasource settings, tìm cấu hình **Trace to logs** hoặc tính năng tương đương.

Mapping có thể gồm:
- Loki datasource UID.
- Service/resource attribute tương ứng với Loki label.
- Environment/namespace/region.
- Trace ID field hoặc query mapping.
- Time range quanh span.

Ví dụ mapping về mặt ý nghĩa:

| Trace/resource field | Loki label/field |
|---|---|
| `service.name` | `service` |
| `deployment.environment.name` | `env` |
| `k8s.namespace.name` | `namespace` |
| `trace_id` | Field trong log body/structured metadata nếu có |

Tên key thực tế phải khớp schema. Sau khi cấu hình, mở trace và dùng action tìm logs; xác minh query trong Loki Explore.

## 19. Giữ ngữ cảnh khi mở Explore

Explore là nơi người dùng thử query mới và mở rộng điều tra. Link Explore nên mang:
- Data source đúng.
- Query khởi đầu hữu ích.
- Time range.
- Variables hoặc labels liên quan.
- Trace ID nếu đang mở log/trace cụ thể.

Grafana có thể tạo Explore link dựa trên panel query. Cấu trúc URL Explore và query state có thể khác theo phiên bản; ưu tiên tính năng **Explore** hoặc **Copy link** của Grafana để tạo link hợp lệ.

Không tự mã hóa JSON query state dài trong URL bằng tay nếu chưa kiểm tra định dạng của phiên bản.

## 20. Lỗi thường gặp khi chuyển tín hiệu

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Dashboard đích mở sai thời gian | Thiếu `from`/`to` hoặc unit timestamp sai | Kiểm tra URL và epoch milliseconds |
| Dashboard mở Last 1 hour thay vì incident window | Link không giữ time range | Bật keep time range hoặc truyền cả hai mốc |
| Service variable trống | Thiếu `var-service` hoặc tên sai | So sánh tên variable với URL parameter |
| Region bị mất | Link chỉ truyền service | Truyền thêm `var-region` |
| Multi-value variable lọc sai | Encoding/format không đúng | Preview link và kiểm tra query nội suy |
| Logs không có event dù metrics có spike | Time range lệch, log delay, sampling hoặc labels khác | Mở rộng cửa sổ và kiểm tra log coverage |
| Tempo không tìm thấy trace | Trace ID sai, retention, sampling hoặc tenant | Lookup trực tiếp và kiểm tra tenant |
| Link từ log không hoạt động | Derived field regex/mapping sai | Kiểm tra trace ID được trích |
| Trace-to-logs trả log của service khác | Mapping labels/resource sai | Kiểm tra service/environment mapping |
| Link mở dashboard nhưng panel No data | Người dùng thiếu quyền query hoặc datasource sai | Kiểm tra datasource permission và backend auth |
| Viewer mở được dashboard nhưng không dùng Explore | Quyền dashboard khác quyền Explore/query | Kiểm tra role và datasource access |
| Tenant khác xuất hiện | Tenant context bị cấu hình sai | Kiểm tra gateway/proxy/backend policy |
| URL chứa token hoặc PII | Link truyền dữ liệu nhạy cảm | Xóa trường nhạy cảm khỏi link, rotate secret nếu đã lộ |
| Timezone hiển thị khác | Browser/dashboard timezone khác nhau | Chọn UTC hoặc ghi rõ timezone |
| Trace bắt đầu ngoài cửa sổ logs | Cửa sổ quá hẹp hoặc span dài | Mở rộng phần đệm trước/sau |
| Explore query state bị hỏng | Tự xây URL theo schema phiên bản khác | Dùng Copy link/Explore UI |
| Data link không nội suy | Placeholder sai context hoặc field không tồn tại | Kiểm tra preview và field labels |
| Link quá rộng, query chậm | Truyền time range lớn và thiếu filters | Thu hẹp range, thêm service/region |
| User đổi variable để truy cập dữ liệu khác | Dựa vào UI variable như cơ chế bảo mật | Thực thi authorization ở backend |

## 21. Quy trình kiểm thử một signal handoff

Trước khi phát hành dashboard, kiểm tra cả đường đi thành công và thất bại.

### 21.1. Test ngữ cảnh

1. Mở dashboard nguồn với time range tuyệt đối đã biết.
2. Chọn một service, environment và region.
3. Click data link.
4. Xác nhận URL truyền đúng `from`, `to`, `var-service`, `var-env`, `var-region`.
5. Kiểm tra dashboard đích hiển thị cùng khoảng thời gian.

### 21.2. Test tín hiệu

1. Chọn một điểm metrics có timestamp xác định.
2. Mở Loki logs cùng cửa sổ.
3. Tìm một log entry có trace ID.
4. Mở trace trong Tempo.
5. Từ trace mở lại logs nếu trace-to-logs được cấu hình.
6. So sánh timestamp, service, environment và operation.

### 21.3. Test quyền

Dùng các tài khoản/nhóm thử nghiệm đã được cấp:
- Người có quyền xem dashboard và query data source.
- Người chỉ có quyền xem dashboard.
- Người không có quyền truy vấn tenant đích.

Xác nhận mỗi nhóm thấy đúng kết quả theo chính sách. Không dùng tài khoản quyền cao để kết luận rằng link hoạt động với mọi người.

### 21.4. Test tình huống lỗi

- Trace ID không tồn tại.
- Log không có trace ID.
- Time range không có dữ liệu.
- Tenant không được phép.
- Datasource bị tắt hoặc lỗi.
- Variable không có giá trị.
- Trace/log chưa ingest hoặc đã hết retention.

Mỗi trường hợp cần thông báo rõ: No data, permission denied, datasource error hoặc missing context.

## 22. Bài thực hành A — Tạo dashboard link giữ thời gian và variables

**Mục tiêu:** Từ dashboard overview mở dashboard service detail mà giữ service, environment, region và time range.

1. Tạo dashboard nguồn có variables `service`, `env`, `region`.
2. Tạo panel metrics có series labels phù hợp.
3. Thêm Data link hoặc Dashboard link tới dashboard detail.
4. Bật giữ time range/current variables nếu giao diện hỗ trợ.
5. Nếu dùng URL tùy chỉnh, truyền `from`, `to` và các `var-` parameters.
6. Preview link với service `checkout`, env `prod`, region `apac`.
7. Click link và xác minh giá trị ở dashboard đích.
8. Thử đổi service và xác minh link thay đổi đúng.

Ví dụ URL minh họa:

~~~text
/d/def456/service-drilldown?from=${__from}&to=${__to}&var-service=${__field.labels.service}&var-env=prod&var-region=${__field.labels.region}
~~~

**Tiêu chí đạt:** Dashboard đích nhận đúng time range và các variables; người học giải thích được variable không phải cơ chế phân quyền.

## 23. Bài thực hành B — Từ log sang trace và quay lại

**Điều kiện lab:** Ứng dụng ghi trace ID trong log; Grafana có Loki và Tempo datasource được cấp quyền.

1. Mở Loki Explore và tìm log `payment timeout`.
2. Xác nhận field trace ID đầy đủ.
3. Dùng derived field link hoặc copy Trace ID.
4. Mở trace trong Tempo.
5. Kiểm tra span payment, duration, status và child spans.
6. Dùng Trace to logs để quay lại Loki nếu đã cấu hình.
7. Xác nhận time range và service filters phù hợp.
8. Thử một trace ID không tồn tại và quan sát thông báo.

**Tiêu chí đạt:** Người học chuyển được logs → trace → logs và xác định được link, dữ liệu, quyền là ba điều kiện khác nhau.

## 24. Bài thực hành C — Kiểm tra quyền khi chuyển dashboard

**Mục tiêu:** Xác nhận link không vượt qua quyền của người nhận.

1. Dùng dashboard được cấp cho nhóm Viewer.
2. Mở dashboard detail bằng data link.
3. Xác nhận viewer có thể xem panel theo quyền được cấp.
4. Mở Explore và kiểm tra quyền query datasource theo chính sách.
5. Dùng tài khoản thử nghiệm không có quyền tenant Tempo để mở trace link.
6. Xác nhận backend từ chối đúng cách và không trả metadata ngoài quyền.
7. Ghi lại quyền tối thiểu cần có cho từng bước.

**Tiêu chí đạt:** Phân biệt được dashboard access, datasource query access và tenant/backend authorization; không dựa vào variable để bảo vệ dữ liệu.

## 25. Câu hỏi tự kiểm tra

**Câu 1.** Khi chuyển từ dashboard Prometheus sang Loki Explore, vì sao phải giữ `from` và `to`?

**Câu 2.** Grafana URL parameter `var-service=checkout` có tác dụng gì?

**Câu 3.** Relative time và absolute time khác nhau thế nào khi chia sẻ incident?

**Câu 4.** Vì sao nên thêm phần đệm trước/sau khi mở logs quanh một điểm spike?

**Câu 5.** `__from` và `__to` trong data link dùng để làm gì?

**Câu 6.** Dashboard variable có thể dùng để giới hạn quyền truy cập tenant không?

**Câu 7.** Derived field trong Loki giúp chuyển từ log sang trace như thế nào?

**Câu 8.** Trace-to-logs cần mapping nào để tìm đúng log?

**Câu 9.** Exemplar có đại diện mọi request không?

**Câu 10.** Vì sao một user xem được dashboard vẫn có thể không được dùng Explore?

**Câu 11.** Link mở được Tempo nhưng không tìm thấy trace. Cần kiểm tra điều gì?

**Câu 12.** Vì sao không đưa bearer token hoặc tenant secret vào URL?

**Câu 13.** Event timestamp và ingestion timestamp khác nhau như thế nào?

**Câu 14.** Vì sao nên dùng chức năng Copy link/Explore của Grafana thay vì tự mã hóa URL Explore?

### Gợi ý đáp án

1. Để logs được truy vấn trong cùng incident window với metrics.
2. Chọn giá trị cho dashboard variable tên `service`.
3. Relative thay đổi theo thời điểm mở; absolute giữ đúng hai mốc incident.
4. Để bao phủ nguyên nhân xảy ra trước spike và tác động tiếp diễn sau đó.
5. Truyền mốc bắt đầu/kết thúc hiện tại của dashboard/panel vào URL đích.
6. Không. Variable là bộ lọc UI/query; backend authorization phải thực thi tenant boundary.
7. Trích trace ID từ log và tạo link mở Tempo trace tương ứng.
8. Loki datasource UID, trace ID/field mapping, service/environment labels và time range phù hợp.
9. Không. Exemplar là mẫu observation có trace link, không bao phủ toàn traffic.
10. Quyền xem dashboard và quyền query datasource/Explore là các lớp khác nhau.
11. Trace ID đầy đủ, tenant, retention, sampling, ingestion và quyền.
12. URL có thể bị lưu trong history, logs, referrer hoặc chia sẻ ngoài ý muốn.
13. Event timestamp là lúc sự kiện xảy ra; ingestion timestamp là lúc backend nhận dữ liệu.
14. Cấu trúc URL/query state Explore thay đổi theo phiên bản; UI tạo link tương thích hơn.

## 26. Checklist trước khi phát hành signal links

- [ ] Link giữ đúng time range bằng `from` và `to`.
- [ ] Timestamp dùng đúng epoch milliseconds hoặc relative expression.
- [ ] Timezone và incident timestamp được ghi rõ.
- [ ] Có phần đệm thời gian phù hợp cho logs/traces.
- [ ] Các variables `var-<name>` khớp tên và ngữ nghĩa dashboard đích.
- [ ] Multi-value variables được encode và kiểm tra sau nội suy.
- [ ] Data link dùng đúng field/label và built-in variables.
- [ ] Dashboard link, panel link, data link và Explore link được chọn đúng mục tiêu.
- [ ] Derived field trích đúng trace ID từ log.
- [ ] Tempo trace-to-logs mapping đúng datasource và labels.
- [ ] Exemplar link được kiểm tra trên observation thực.
- [ ] Dashboard access, datasource access và backend authorization được kiểm tra riêng.
- [ ] Tenant context được thiết lập bởi lớp xác thực đáng tin cậy.
- [ ] Không lấy tenant ID từ log body hoặc variable do người dùng tùy ý đổi.
- [ ] Không nhúng token, password, PII hoặc raw log message vào URL.
- [ ] Người dùng không có quyền nhận trạng thái denied đúng cách.
- [ ] No data được phân biệt với permission denied và datasource error.
- [ ] Link được kiểm tra với tài khoản có quyền và tài khoản quyền hạn chế.
- [ ] URL Explore được tạo bằng UI/cơ chế tương thích phiên bản.
- [ ] Dashboard được lưu và mở lại để kiểm tra toàn bộ signal handoff.

## 27. Ghi nhớ

Chuyển tín hiệu trong Grafana chỉ hữu ích khi người vận hành giữ được **ngữ cảnh đúng**: khoảng thời gian, service, environment, region, trace ID và datasource cần thiết. Dùng `from`/`to` để giữ incident window, `var-<name>` để truyền dashboard variables, data links để chuyển từ series/field cụ thể, derived fields để mở trace từ logs, trace-to-logs để quay lại log context và exemplars để điều tra observation metrics.

**Quyền truy cập là một lớp độc lập với liên kết.** Người dùng cần được xác thực và có quyền phù hợp ở dashboard, data source, organization/tenant và backend. Variables, Trace ID hoặc URL không cấp quyền; không nhúng secrets vào URL và không để client tự quyết định tenant. Kiểm thử cả trường hợp thành công, No data, sai tenant và thiếu quyền. Khi time range và authorization đều đúng, đường đi metrics → logs → traces trở thành một quy trình điều tra liền mạch, có thể lặp lại và an toàn.
