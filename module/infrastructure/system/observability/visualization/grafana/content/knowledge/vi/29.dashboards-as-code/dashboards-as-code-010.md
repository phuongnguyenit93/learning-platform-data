# Rà soát thay đổi truy vấn, biến, bố cục và quyền truy cập

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao review một thay đổi **Grafana dashboard-as-code** không thể chỉ xem JSON hợp lệ hay ảnh chụp dashboard đẹp mắt.
- Xác định phạm vi ảnh hưởng của một pull request (PR): truy vấn Prometheus/Loki/Tempo, dashboard variables, transformations, field options, layout, data links, data source bindings, quyền và provisioning.
- Đọc những phần quan trọng trong dashboard definition: `uid`, panel `id`, `targets`, `templating`, `gridPos`, field configuration và các tham chiếu nguồn dữ liệu; phân biệt schema theo phiên bản.
- Đối chiếu **ngữ nghĩa** PromQL/LogQL/TraceQL trước và sau thay đổi, gồm đơn vị, counter/gauge, rate window, aggregation labels, histogram, time range và phạm vi tenant.
- Kiểm tra biến single-value, Multi-value, All, regex interpolation và biến phụ thuộc có còn đúng và không mở rộng truy vấn bất ngờ.
- Đánh giá thay đổi vị trí/kích thước panel, thứ tự đọc, tiêu đề, units, color/thresholds, axes, tooltip, legend, transformations và liên kết điều tra.
- Nhận diện những thay đổi tác động **quyền truy cập thật** so với việc chỉ ẩn biến/cột hoặc đổi filter trong dashboard.
- Thiết lập quy trình review có kiểm soát: phân loại rủi ro, JSON/schema validation, diff dễ đọc, query checks, preview, thử quyền và test matrix.
- Mô tả cách Grafana provisioning/GitOps, data source UIDs, dashboard/folder UIDs, ownership và rollback ảnh hưởng đến việc triển khai.
- Viết nhận xét review có bằng chứng, phạm vi kiểm thử và điều kiện chấp nhận hoặc yêu cầu sửa.

## 1. Vì sao review dashboard cũng là review phần mềm?

Một dashboard Grafana phục vụ observability có thể điều hướng quyết định trực sự cố: ai bị ảnh hưởng, latency có vượt SLO không, instance nào có vấn đề và nên xem log hay trace nào. Khi dashboard được quản lý dưới dạng JSON, Jsonnet, Grafonnet, Terraform, Kubernetes custom resources hoặc một hình thức cấu hình có thể version control, một thay đổi nhỏ trong PR có thể tạo tác động lớn:

- Đổi `rate(...[5m])` thành `increase(...[5m])` nhưng giữ unit requests/s làm số hiển thị lệch ý nghĩa.
- Bỏ label `environment` khỏi selector khiến panel lẫn staging và production.
- Thay `sum by (service, instance)` bằng `sum by (service)` khiến mất khả năng phát hiện một instance lỗi.
- Bật Include All cho biến `service` và làm truy vấn Loki quét nhiều streams.
- Ẩn một field nhạy cảm trong Table nhưng backend vẫn cấp quyền đọc field đó.
- Đổi dashboard `uid` làm gãy runbook, alert links hoặc bookmark.
- Thu nhỏ panel SLO xuống dưới khu vực cuộn, khiến người trực bỏ sót tín hiệu quan trọng.

Tất cả những thay đổi này có thể **qua được JSON parser**. Do đó code review phải kiểm tra **tính đúng, tính dễ hiểu, hiệu năng và an toàn vận hành**.

### 1.1. Mục tiêu của review

Review trả lời bốn câu hỏi:

1. **Truy vấn:** số liệu mới còn đo đúng điều panel tuyên bố không?
2. **Biến:** lựa chọn người dùng có lọc đúng và an toàn trong các trường hợp single/multi/All không?
3. **Bố cục:** người xem còn hiểu đúng diễn biến, mức ảnh hưởng và hướng drilldown không?
4. **Quyền:** người xem được cấp quyền tới dữ liệu nào sau thay đổi, và policy nào thực thi điều đó?

### 1.2. Tiêu chí “merge được”

Một PR tốt không chỉ “đã chạy” mà có mô tả thay đổi, lý do, tác động, ví dụ kết quả trước/sau, bằng chứng kiểm thử trên đúng phạm vi và kế hoạch rollback. Những phần không thể thử phải được ghi rõ `NOT TESTED`, không được suy là đã PASS.

## 2. Từ dashboard UI đến định nghĩa lưu trong Git

Trong Grafana, dashboard có thể được lưu/export thành JSON hoặc một dạng cấu hình khác. Với mô hình JSON dashboard truyền thống, một số phần thường gặp là:

| Trường/nhóm | Vai trò | Rủi ro khi đổi |
| --- | --- | --- |
| `uid` | Định danh ổn định dùng trong URL/API | Gãy liên kết nếu đổi không chủ đích |
| `title`, `tags` | Khám phá và nhận diện dashboard | Tên sai hoặc mất khả năng tìm |
| `panels` | Các panels với query, visualization, config | Thay metric, độ rõ hay chức năng |
| `panels[].id` | Định danh panel trong dashboard | Links hoặc references theo panel ID có thể hỏng |
| `panels[].targets` | Queries và Ref IDs | Số liệu, phạm vi, hiệu năng thay đổi |
| `templating.list` | Dashboard variables | Các lựa chọn và query interpolation đổi |
| `gridPos` | Vị trí/kích thước panel ở bố cục grid truyền thống | Thứ tự đọc, chồng lấn, độ rộng |
| `fieldConfig` | Unit, thresholds, overrides | Có thể làm sai cảm nhận |
| `transformations` | Ghép, lọc, tính và đổi tên fields | Có thể đếm trùng hoặc ẩn dữ liệu |
| `links` và data links | Điều hướng giữa dashboards, Explore, logs/traces | Mất biến, sai time range, vượt quyền mong muốn |
| `time`, `refresh` | Range/refresh mặc định | Có thể che spike hoặc gây tải |
| Data source refs | Kết nối nguồn metrics/logs/traces | Trỏ nhầm production/staging/tenant |

Đây là các trường điển hình, **không phải schema duy nhất cho mọi Grafana version**. Một số mô hình dashboard mới hoặc công cụ sinh cấu hình có cấu trúc khác. Khi review, xác minh **định dạng nguồn đang dùng và cấu trúc thực tế sau render/export**.

### 2.1. Source code khác artifact được triển khai

Nếu repository dùng Jsonnet, Grafonnet, Terraform hoặc Helm, có thể có hai thứ:

- **Source**: mã/template mà tác giả sửa.
- **Rendered artifact**: dashboard JSON hoặc tài nguyên được apply thực sự.

Review cả logic nguồn và output sau render. Một thay đổi nhỏ ở helper/template có thể sửa hàng trăm panels, trong khi diff JSON lớn có thể chỉ do thứ tự key tự động thay đổi.

### 2.2. Không chỉnh trực tiếp file khác ngoài phạm vi PR

Trong workflow nhóm, PR phải nêu rõ dashboard nào được sửa, môi trường áp dụng và những tài nguyên liên quan. Không trộn refactor định dạng JSON với thay đổi SLO/query nếu có thể tách làm hai PR; diff càng có ý nghĩa, review càng chính xác.

## 3. Bốn luồng kiểm tra chính

~~~mermaid
flowchart TD
    A["Pull request: Dashboard-as-Code"] --> B["Xác định files và rendered diff"]
    B --> Q["Truy vấn: semantics và phạm vi"]
    B --> V["Variables: lựa chọn, interpolation"]
    B --> L["Layout: panel, unit, links"]
    B --> S["Security: quyền, datasource, tenant"]
    Q --> T["Static + query tests"]
    V --> T
    L --> P["Grafana preview + usability"]
    S --> R["Permission tests + architecture review"]
    T --> G{"Evidence đầy đủ?"}
    P --> G
    R --> G
    G -->|Chưa| F["Yêu cầu sửa hoặc bổ sung test"]
    G -->|Đạt| M["Merge theo quy trình và theo dõi deployment"]
    M --> W["Verify sau deploy / rollback khi cần"]
~~~

Mỗi luồng có thể được đánh dấu `PASS`, `FAIL` hoặc `NOT TESTED` theo bằng chứng. Một check thành công ở luồng layout **không thay thế** kiểm thử truy vấn hay quyền.

### 3.1. Risk-based review

| Thay đổi | Rủi ro thường gặp | Mức ưu tiên review |
| --- | --- | --- |
| Đổi khoảng trắng, key order | Diff nhiễu | Thấp nếu output xác nhận không đổi |
| Sửa display name/description | Người xem hiểu nhầm | Trung bình |
| Đổi unit, axes, thresholds | Đọc sai mức ảnh hưởng | Cao nếu panel SLO/sự cố |
| Đổi PromQL/LogQL/TraceQL | Số liệu và phạm vi thay đổi | Cao |
| Đổi biến All/regex/refresh | Query rộng, No data hoặc sai scope | Cao |
| Đổi data source UID/tenant | Có thể xem dữ liệu khác môi trường/quyền | Rất cao |
| Đổi dashboard UID/folder/quyền | Gãy links hoặc mở/đóng quyền | Rất cao |
| Đổi panel ID/data links | Drilldown hỏng | Trung bình–cao |
| Thêm public sharing hoặc credential | Rò thông tin/quyền | Rất cao |

Rủi ro cụ thể phụ thuộc môi trường và người dùng dashboard, không phải một thứ hạng cố định áp cho mọi PR.

## 4. Bắt đầu review bằng bản mô tả thay đổi

Một PR description hữu ích cần nói rõ:

~~~text
Dashboard: HTTP Service Overview
Current UID: http-overview
Motivation: lỗi error rate không hiển thị 5xx của các replica mới
Change types: PromQL + variable + legend
Data sources: Prometheus production, Loki production
Scope: service checkout/payment; environment production
Before: error rate thiếu một nhóm status_code
After: 5xx rate / all requests rate, cùng time window
Evidence: query outputs, screenshots, test matrix
Risks: Multi-value/All, label schema of old service
Rollback: revert PR + redeploy; verify links by stable UID
~~~

Không yêu cầu mọi PR phải có cùng mẫu cố định, nhưng reviewer cần biết **vì sao sửa và điều gì có thể bị ảnh hưởng** trước khi đọc từng dòng diff.

### 4.1. Xác nhận danh tính dashboard

Kiểm tra UID, folder/location, owner và môi trường deploy. Tên file `service-overview.json` không tự chứng minh dashboard đó đang chạy trên production nào. Mapping từ repository tới Grafana instance/folder/data source phải rõ trong pipeline.

### 4.2. Xác nhận nguồn chân lý

Dashboard provisioned từ file, Terraform, operator hoặc API automation có thể bị ghi đè khi đồng bộ. Review đúng nơi nguồn cấu hình được quản lý. Một thay đổi bằng UI chưa đồng bộ ngược vào Git có thể tạo drift.

## 5. Đọc diff có ngữ nghĩa, không chỉ đếm dòng

Dashboard JSON do Grafana export có thể đổi thứ tự key, metadata hoặc representation của panel options sau khi lưu. Một PR vài nghìn dòng chưa chắc làm đổi vài nghìn hành vi. Ngược lại, một thay đổi đúng **một ký tự** trong matcher cũng có thể làm query lộ nhiều series hơn.

### 5.1. Nhận diện loại diff

- **Query diff:** `expr` của Prometheus, LogQL, TraceQL; query options/Ref ID.
- **Variable diff:** `templating.list`, default/current, query, regex, All, multi, datasource.
- **Layout diff:** panel `gridPos`, type, group/row, panel ID, titles.
- **Display diff:** fieldConfig, transformations, thresholds, units/axes.
- **Access/config diff:** folder placement, data source binding, permissions resources, deployment/tenant config ngoài dashboard JSON.

### 5.2. Giảm nhiễu

Trong quy trình kỹ thuật của nhóm, có thể:

1. Chuẩn hóa JSON formatting/key ordering nhất quán.
2. So dashboard sau render thay vì chỉ source templates.
3. Tạo báo cáo diff trích xuất `panel ID → title → query → variable dependencies`.
4. Tách key metadata/generated fields khỏi thay đổi logic **chỉ khi đã xác nhận chúng thực sự vô hại**.
5. Ghi lý do khi regenerated JSON làm thay đổi cả loạt IDs/options.

Không xóa các field một cách tùy tiện chỉ để PR “sạch”, vì có thể làm Grafana đổi hành vi khi import.

## 6. Xác định query nào thực sự đã thay đổi

Một dashboard có thể có nhiều panels, mỗi panel có nhiều `targets` với `refId` như A, B, C. Sau đó panel có thể dùng transformations hoặc expressions để kết hợp kết quả.

Reviewer cần lập mapping:

| Panel | Ref ID | Data source | Trước | Sau | Rủi ro |
| --- | --- | --- | --- | --- | --- |
| HTTP rate | A | Prometheus | Fixed service | Service variable | Multi/All, scope |
| Error rate | A/B | Prometheus | Count lỗi và tổng | Đổi status filter | Tử/mẫu, thiếu series |
| Logs | A | Loki | `\|= "ERROR"` | JSON parse level | Log format, parser errors |
| Traces | A | Tempo | Service filter | Thêm duration | Attribute/units |
| Service health | A | Prometheus | `up` theo instance | `sum` theo service | Mất instance |

### 6.1. Không chỉ kiểm tra chuỗi query

Cùng biểu thức có thể cho kết quả khác nếu:

- Đổi data source hoặc tenant.
- Đổi time range/default refresh.
- Đổi Instant vs Range query.
- Đổi min interval/max data points.
- Đổi variable interpolation.
- Đổi transformations phía sau.

Vì vậy câu “không sửa PromQL” chưa chắc nghĩa là panel không đổi.

## 7. Review PromQL: loại metric, rate window và đơn vị

Các query sau dùng metric HTTP giả định `http_requests_total`, với labels `service`, `environment`, `status_code`.

### 7.1. Counter hay gauge?

`http_requests_total` là counter; thường xem tốc độ qua `rate` hoặc tổng tăng qua `increase`. Không vẽ giá trị counter thô như request rate.

Ví dụ thay đổi:

~~~diff
- sum(rate(http_requests_total{service="checkout"}[5m]))
+ sum(increase(http_requests_total{service="checkout"}[5m]))
~~~

Trước là **requests/s**, sau là **requests trong cửa sổ 5 phút**. Nếu panel vẫn có unit requests/s thì PR sai về semantics dù query chạy.

### 7.2. Window và sampling

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
~~~

`$__rate_interval` được Grafana Prometheus data source nội suy theo cấu hình scrape/interval. Khi PR đổi từ `[5m]` sang `[$__rate_interval]`, cần kiểm tra **range dài/ngắn, scrape interval, step và spike sensitivity**; không mặc định hai lựa chọn tương đương.

### 7.3. Resets, gaps, zero và No data

Review counter resets khi process restart và cách query xử lý missing series. Đừng thay `No data` thành zero một cách lặng lẽ trong panel hoặc alert nếu ý nghĩa chưa được xác nhận.

### 7.4. Phép cộng và units

PromQL cho phép cộng các time series, nhưng cú pháp hợp lệ không bảo đảm giá trị có thể cộng về mặt nghiệp vụ. Không cộng CPU percent của nhiều pods có quota khác nhau rồi gọi là “CPU usage % của service”. Nếu muốn tổng CPU, dùng CPU cores hoặc denominator chung phù hợp.

## 8. Review PromQL: label scope và aggregation

Aggregation có thể là thay đổi có rủi ro lớn nhất trong một PR.

### 8.1. Mất dimension

~~~diff
- sum by (service, instance) (rate(http_requests_total{environment="production"}[5m]))
+ sum by (service) (rate(http_requests_total{environment="production"}[5m]))
~~~

Hai query đều hợp lệ. Tuy nhiên query sau **mất `instance`**, nên không thể phát hiện instance nào có traffic hay error khác biệt. Nếu mục đích là dashboard fleet overview, đây có thể là lựa chọn có lý do; nếu là instance troubleshooting panel, đó là regression.

### 8.2. Bỏ environment filter

~~~diff
- rate(http_requests_total{service="checkout",environment="production"}[5m])
+ rate(http_requests_total{service="checkout"}[5m])
~~~

Query mới có thể trộn dữ liệu nhiều môi trường nếu cùng data source chứa chúng. Người review phải xác nhận đây là thay đổi có chủ đích, không chỉ nhìn chart có thêm nhiều series.

### 8.3. Labels biến mất sau query

Nếu data link dùng `${__field.labels.instance}` nhưng query mới `sum by (service)`, label instance không còn. Link có thể mất thông tin instance; review query và data links cùng nhau.

### 8.4. Regex mở rộng phạm vi

`service="checkout"` là exact match. `service=~"checkout.*"` có thể match các biến thể khác. Khi đổi sang biến:

~~~promql
http_requests_total{service=~"${service:regex}"}
~~~

cần thử lựa chọn single, multi, All và tên chứa dấu chấm/ký tự đặc biệt. Formatter giúp escape giá trị theo ngữ cảnh regex, **không phải authorization**.

## 9. Review tỷ lệ lỗi: tử số, mẫu số và traffic

Một query error rate % có thể là:

~~~promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    status_code=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}"
  }[$__rate_interval])
)
~~~

Reviewer cần xác minh:

1. Tử số đo đúng tập lỗi theo SLI, không lấy status_code khác quy ước.
2. Mẫu số là cùng request population, environment, service và time window.
3. Giá trị đã nhân 100 nên panel unit là percent (0–100), không phải percent (0.0–1.0).
4. Khi số lỗi bằng 0, exporter có phát series hay không; việc thiếu series không đồng nghĩa zero.
5. Khi mẫu số nhỏ hoặc bằng 0, panel/alert có behavior được định nghĩa.
6. Khi chọn nhiều services, `sum by (service)` đang trả một error rate **mỗi service**, không phải tổng trung bình fleet.

### 9.1. Không lấy trung bình trần các tỷ lệ

Một service có 2 lỗi/10 requests (20%) và service khác 10 lỗi/1.000 requests (1%). Trung bình hai phần trăm là 10,5%, nhưng tỷ lệ trên tổng hai population là 12/1.010 ≈ 1,19%. Phải định nghĩa tổng hợp đúng theo mục đích.

## 10. Review p95/p99: histogram đúng kiểu và đúng phạm vi

Với classic Prometheus histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval])
  )
)
~~~

### 10.1. Những thay đổi phải xem kỹ

- Bỏ `le` khỏi classic bucket aggregation làm `histogram_quantile` không còn đủ bucket semantics.
- Đổi `0.95` thành `0.99` nhưng title vẫn `p95`.
- Đổi metric `_bucket` sang summary `_sum` hoặc `_count` mà vẫn gọi percentile.
- Thay `by (service, le)` thành `by (le)` làm gộp toàn service population.
- Đổi histogram bucket boundaries hoặc metric schema giữa services mà vẫn aggregate chung.
- Đổi unit từ seconds sang milliseconds nhưng không nhân 1.000 hoặc format đúng.

### 10.2. P95 không cộng được

Không lấy `avg` của p95 từng instance rồi gọi là p95 của cả service. Nếu dùng histogram tương thích, phải tổng hợp buckets theo population hợp lệ trước khi tính quantile. Native histogram có cách query khác; kiểm tra loại metric thực.

### 10.3. Tail latency và traffic volume

Một p95 được tính từ rất ít requests có thể không đủ đại diện. Đặt request rate/count cạnh percentile; review panel sau khi thay biến All có còn hiển thị sample scope rõ không.

## 11. Review LogQL: labels, parser và khối lượng quét

LogQL không chỉ là chuỗi text. Một thay đổi selector có thể tăng số streams; một thay đổi parser có thể bỏ log entries không parse được.

Ví dụ:

~~~logql
{service_name=~"${service:regex}",environment=~"${environment:regex}"}
  | json
  | level="error"
~~~

### 11.1. So selector trước/sau

~~~diff
- {service_name="checkout",environment="production"} |= "ERROR"
+ {service_name=~".*",environment=~".*"} |= "ERROR"
~~~

Query sau có thể quét rộng hơn nhiều, tăng chi phí và trả log từ ngoài bối cảnh mong muốn. Regex matcher không giới hạn tenant nếu data source credential được cấp quyền rộng.

### 11.2. JSON parser có thể thay tập kết quả

`| json | level="error"` khác `|= "ERROR"`. Một bên lọc field đã parse, bên kia tìm substring. Một log không phải JSON hoặc có field level viết hoa/lowercase khác có thể bị xử lý khác. Review log format của các service/môi trường thực tế.

### 11.3. Log entries không phải failed requests

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name=~"${service:regex}",environment=~"${environment:regex}"}
      |= "ERROR" [5m]
  )
)
~~~

Đây là số **log entries chứa ERROR trong 5 phút**, không phải số HTTP requests lỗi. Nếu PR đổi title từ “Log error entries” thành “Failed requests” mà không đổi instrumentation, phải yêu cầu sửa.

### 11.4. Cần review performance

Kiểm tra stream selectors, time range, regexp/JSON parsing, cardinality và query limits. Không dùng `.*` quá rộng cho production log panels chỉ để tiện All.

## 12. Review TraceQL và liên kết Tempo

Một dashboard điều tra có thể dùng Tempo để tìm error traces hoặc slow spans:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

hoặc:

~~~traceql
{ resource.service.name =~ "${service:regex}" && duration > 500ms }
~~~

### 12.1. Kiểm tra attributes

`resource.service.name` phải tồn tại và có giá trị phù hợp; environment có thể là resource attribute khác với label của Prometheus. Không tự đoán rằng tên biến `environment` sẽ map vào đúng trace attribute.

### 12.2. Span vs trace semantics

Một span chậm không nhất thiết toàn trace chậm; parent span có thể bao gồm child spans, nên không cộng parent+child duration. PR thay filter hoặc panel title cần nói rõ đang tìm spans hay traces.

### 12.3. Data links cần giữ dấu vết điều tra

Từ Time series/Logs panel sang Tempo trace ID, kiểm tra đúng data source/tenant, URL encoding và quyền người xem. Biết trace ID không phải bằng chứng được cấp quyền đọc trace.

## 13. Review variables: tên, loại, query và defaults

Trong mô hình JSON truyền thống, variables thường nằm ở `templating.list`. Một PR đổi biến có thể ảnh hưởng mọi panel, kể cả khi không sửa dòng query nào.

| Thuộc tính biến | Câu hỏi review |
| --- | --- |
| Name | Có đổi tên khiến query/link cũ không resolve? |
| Type | Query, Custom, Data source, Text box, Interval có còn phù hợp? |
| Query | Có trả đúng choices theo môi trường/namespace? |
| Data source | Variable query trỏ đúng backend? |
| Multi-value | Panel matcher có hỗ trợ nhiều giá trị? |
| Include All | All có làm query quá rộng hoặc lẫn tenant? |
| Custom all value | Có phù hợp `=~` hay bị dùng cùng `=`? |
| Default/current | Có chọn pod/service không còn tồn tại? |
| Refresh | Khi đổi biến phụ thuộc/time range có làm mới đúng? |
| Hide | Chỉ là UX hay đang bị dùng sai làm biện pháp phân quyền? |
| Sort/Regex | Có làm biến mất lựa chọn hợp lệ hoặc match nhầm? |

### 13.1. Kiểm tra Query variable

Với Grafana Prometheus Classic variable editor, ví dụ:

~~~text
label_values(http_requests_total{environment=~"${environment:regex}"}, service)
~~~

`label_values` ở đây là helper của Grafana template variable query, **không phải hàm PromQL hợp lệ** cho panel expression.

### 13.2. Chained variables

~~~mermaid
flowchart TD
    E["environment"] --> C["cluster"]
    C --> N["namespace"]
    N --> S["service"]
    S --> I["instance / pod"]
    S --> R["route"]
~~~

Nếu đổi tên `environment` hoặc thay query để nó mất dependency, `service` có thể hiển thị lựa chọn từ môi trường khác. Kiểm thử ít nhất hai môi trường và một service trùng tên ở nhiều môi trường.

### 13.3. Hidden variable không là policy

Ẩn `service` hay đặt `environment` constant không cấp thêm quyền, cũng không hạn chế quyền backend. Nếu PR ghi “ẩn tenant dropdown để bảo vệ dữ liệu”, phải yêu cầu thiết kế authorization phù hợp thay vì chấp nhận UI change.

## 14. Review Multi-value, All và regex interpolation

Một query ban đầu cho một service:

~~~promql
http_requests_total{service="$service"}
~~~

Nếu PR bật Multi-value/All, exact matcher trên có thể không còn đúng. Một mẫu phù hợp với regex matcher:

~~~promql
http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}
~~~

### 14.1. Những trường hợp phải thử

1. Một service duy nhất.
2. Hai services.
3. All trong một environment.
4. All nhiều environments nếu được thiết kế và có quyền.
5. Service name chứa dấu chấm, dấu gạch nối hoặc regex metacharacters.
6. Service không còn data.
7. Biến có default cũ sau autoscaling/deploy.

### 14.2. Regex không thay thế chính sách truy cập

`:regex` giúp nội suy an toàn theo cú pháp regex. Một selector rộng không tạo ranh giới tenant. Data source permissions và backend policies vẫn quyết định dữ liệu nào được cấp.

### 14.3. Include All và repeated panels

Nếu PR bật All đồng thời `repeat` theo service, số panels/queries có thể tăng hàng chục hoặc hàng trăm lần. Cần test performance và cân nhắc dùng Table top-k, drilldown hoặc giới hạn scopes.

## 15. Review data source bindings và môi trường

Grafana dashboard JSON có thể tham chiếu data source bằng UID hoặc variable. Khi triển khai nhiều môi trường, cùng tên `Prometheus` không bảo đảm cùng backend.

### 15.1. Ví dụ rủi ro

~~~diff
- "datasource": {"type": "prometheus", "uid": "prom-staging"}
+ "datasource": {"type": "prometheus", "uid": "prom-production"}
~~~

Một thay đổi UID có thể làm dashboard staging query production hoặc ngược lại, tùy Grafana instance và permissions. Reviewer phải xác minh UID mapping tại **target deployment**, không suy từ tên string.

### 15.2. Data source variable khác environment variable

`environment=production` là một filter/label. `ds_prom=prom-staging` là một kết nối. Chúng **không tự đồng bộ**. Nếu cùng dashboard dùng cả hai, pipeline/variables phải bảo đảm cặp lựa chọn hợp lệ hoặc tách deployment.

### 15.3. Mixed data source

Một panel có thể trộn queries từ nhiều data sources. Review từng target `datasource` và transformations, không chỉ data source mặc định ở đầu panel.

### 15.4. Data source UID ổn định

Giữ UID ổn định theo môi trường giúp GitOps predictable. Đổi UID có thể làm queries, links hoặc alerts phụ thuộc gặp lỗi; cần migration plan và kiểm thử.

## 16. Review layout: panel ID, vị trí, kích thước và luồng đọc

Bố cục không chỉ là thẩm mỹ. On-call thường nhìn top row trong vài giây đầu. Một PR dời panel “Error rate” xuống rất sâu có thể làm mất ưu tiên.

### 16.1. Trường `gridPos` trong dashboard grid truyền thống

Một panel JSON thường có dạng minh họa:

~~~json
{
  "id": 7,
  "title": "HTTP Error Rate",
  "type": "timeseries",
  "gridPos": {"x": 0, "y": 0, "w": 12, "h": 8}
}
~~~

`x`, `y` là tọa độ lưới, `w`/`h` là kích thước trong layout tương ứng. Không mặc định mọi Grafana dashboard version vẫn dùng cùng `gridPos`; mô hình layout mới có thể khác.

### 16.2. Review tác động

- Có panel quan trọng bị đẩy xuống dưới phần cuộn?
- Hai panels dùng để so sánh có còn gần nhau và cùng time range?
- Panel width giảm khiến axis labels/legend bị cắt?
- Repeated rows có làm vỡ layout khi chọn Multi-value?
- Trên màn hình nhỏ, thông tin nào còn nhìn thấy?
- Có overlap/gaps bất thường?

### 16.3. Panel ID không phải decoration

Panel `id` có thể được dùng trong URLs/links, plugin configurations hoặc references khác. Nếu PR xóa rồi tạo panel mới với ID khác, cần kiểm tra links theo panel ID và dashboards embed liên quan.

### 16.4. Thứ tự panel trong JSON không bảo đảm thứ tự mắt đọc

Với layout grid, vị trí hình học mới quyết định cách xem. Đọc cả dữ liệu `gridPos` và preview thực; không suy chỉ từ thứ tự `panels[]`.

## 17. Review field config: units, thresholds, axes và stacking

Một PR không đổi query vẫn có thể dẫn đến kết luận sai nếu đổi cách hiển thị.

### 17.1. Unit mismatch

Ví dụ query trả ratio `0.12` (12%) nhưng unit mới chọn percent 0–100 có thể hiển thị 0,12% thay vì 12%; ngược lại query nhân 100 nhưng unit percent 0.0–1.0 có thể phóng đại lên 1.200%.

### 17.2. Thresholds

Nếu panel đổi threshold CPU từ 80% lên 95%, reviewer cần kiểm tra chính sách SLO/operational target, không coi đây là thay màu đơn thuần. Threshold panel **không tự thay đổi alert rule**; rà soát rule liên quan riêng.

### 17.3. Y-axis truncation

Time series trục Y bị cắt có thể có ích khi zoom dao động nhỏ, nhưng Bar chart dùng độ dài để so lượng thường cần gốc 0. Kiểm tra Min/Max, Soft min/max, linear/log scale, Axis placement và clip spikes.

### 17.4. Stacking

Không stack:

- Total requests cùng 5xx requests (đếm trùng).
- p50, p95, p99 latency (quantiles không cộng được).
- Heap used, committed và max (các mức bao hàm nhau).
- Histogram cumulative buckets.
- CPU percent nhiều pods với denominators không tương thích.

Normal/100% stacking chỉ phù hợp những thành phần không chồng lấn, cùng đơn vị và cùng phạm vi; với 100% stack cần panel total để thấy quy mô.

### 17.5. Dual-axis

CPU % và p95 latency ms dùng hai trục Y có thể tạo tương quan thị giác giả tùy scaling. Ưu tiên small multiples cùng time range khi không cần dual-axis thật sự.

## 18. Review transformations: trường nào còn tồn tại và phép join có đúng?

Grafana transformations có thể thực hiện Join by field, Labels to fields, Organize fields, Reduce, Merge hoặc Add field from calculation. Chúng có thể thay đổi semantics mà người viết PR không sửa query gốc.

### 18.1. Join sai khóa

Nếu ghép memory metrics và thread metrics theo `service` mà dữ liệu có nhiều instances, kết quả có thể ghép chéo hoặc bỏ sót. Cần join bằng khóa phù hợp như `service + instance` nếu pipeline/transform hỗ trợ và dữ liệu mỗi frame được chuẩn hóa.

### 18.2. Reduce có thể che spike

`Last` hoặc `Mean` hữu ích cho Stat nhưng có thể ẩn một incident spike. Nếu PR thay Time series bằng Stat, cần bảo đảm câu hỏi vận hành vẫn được trả lời.

### 18.3. Filter/Hide field không phải security

Một PR có thể ẩn field `customer_email` trong Table bằng Organize fields. Điều đó **không tự ngăn backend truy vấn/trả dữ liệu**. Nếu dữ liệu nhạy cảm, query/ingestion/backend authorization phải được rà soát riêng; đừng approve với lý do “đã ẩn trên UI”.

### 18.4. Data frame schema

Khi đổi transformations, kiểm tra tên field, labels, kiểu dữ liệu, nulls và Ref IDs. Data links/overrides có thể phụ thuộc field names mà transformation mới đã đổi.

## 19. Review data links, dashboard links và thời gian

Một dashboard chỉ hữu ích cho điều tra khi từ metric có thể mở đúng logs và traces với bối cảnh tương đương.

### 19.1. Truyền variables

Ví dụ URL minh họa tới dashboard logs:

~~~text
/d/logs-overview/log-explorer?var-service=${__field.labels.service}&var-environment=${__field.labels.environment}&${__url_time_range}
~~~

Trong Table, có thể dùng macro field của row, ví dụ `${__data.fields["service"]}`. Macro hoạt động tùy visualization/data frame; phải kiểm tra bằng **variable picker và URL preview** trên Grafana đang triển khai.

### 19.2. Giữ time range

Nếu PR bỏ `${__url_time_range}` hoặc lựa chọn “Include current time range”, logs đích có thể mở 1 giờ gần nhất thay vì incident 13:00–13:15. Không kết luận “không có log” khi đang nhìn sai thời gian.

### 19.3. Mapping labels

Prometheus có thể dùng `service`, Loki `service_name`, Tempo `resource.service.name`. Review mapping values của cùng service, không chỉ cùng tên biến.

### 19.4. Đường dẫn và UID

Thay dashboard `uid` hoặc link path cần kiểm tra runbooks, bookmarks, alert annotations và external references. URL sau PR phải mở đúng dashboard dưới quyền Viewer phù hợp.

### 19.5. Kiểm tra quyền ở dashboard đích

Một link đúng URL không tự cấp quyền tới Loki/Tempo. Người dùng có thể xem metric nhưng không được phép đọc raw logs/traces; review cả permission boundary và thông điệp khi bị từ chối.

## 20. Thay đổi quyền truy cập: thường nằm ngoài JSON dashboard

**Quan trọng:** dashboard JSON truyền thống không mặc định chứa đầy đủ mọi quyền trên Grafana folder, users, teams, data sources hoặc backend tenancy. Một PR chỉ sửa `panels` có thể không thay permission resources; ngược lại, một PR Terraform/GitOps có thể sửa **permissions** mà dashboard JSON không có diff.

### 20.1. Phân biệt bốn lớp

| Lớp | Câu hỏi review | Nguồn cấu hình có thể gặp |
| --- | --- | --- |
| Folder/dashboard | Ai được xem/sửa dashboard? | Grafana UI/API/Terraform/permission resources |
| Grafana role/RBAC | Ai có quyền query/edit/manage data sources và resources? | Org role, RBAC assignments, edition-specific config |
| Data source | Data source nào user/service account có thể query? | Data source config/permissions, access model |
| Backend | Credential/tenant nào được phép đọc metrics/logs/traces nào? | Auth gateway, tenant policy, backend tokens |

### 20.2. Rủi ro của shared credentials

Grafana có thể kết nối backend bằng service account/shared credential. Backend khi đó không nhất thiết biết danh tính Viewer riêng lẻ. Nếu credential quá rộng, hidden variable `service=checkout` không bảo vệ payment data. Review least privilege và tenant authorization.

### 20.3. Không nhầm “Hide variable” với policy

Một PR đổi variable `hide` hoặc ẩn cột Table chỉ đổi trải nghiệm hiển thị. Nếu mục đích PR là “ngăn team A xem team B”, cần có kiểm soát **được enforce tại data source/backend** cùng negative tests; không accept một UI-only change như bằng chứng bảo mật.

### 20.4. Grafana edition/version khác nhau

Một số khả năng data source permissions, fine-grained RBAC, LBAC hoặc public sharing có điều kiện theo version/edition/plugin. Review dựa vào hệ thống thực tế, không hứa một option tồn tại chỉ vì thấy trong một ảnh chụp tài liệu khác phiên bản.

## 21. Rủi ro riêng của Prometheus, Loki và Tempo

### 21.1. Metrics

Không dùng labels `tenant`/`environment` do dashboard tự lọc như tenant authorization. Nếu backend có dữ liệu nhiều tenants, quyền cần được enforcement theo authenticated principal/token hoặc gateway đáng tin cậy.

### 21.2. Logs

Loki có khái niệm multi-tenancy tùy cấu hình; một số triển khai dùng header `X-Scope-OrgID`. Phải xác minh gateway/backend không tin tenant ID do client tự chọn trái phép. Raw logs dễ có PII/tokens; ẩn field trong Logs panel không đủ.

### 21.3. Traces

Tempo trace ID và span attributes có thể chứa thông tin nhạy cảm. Không cho phép lấy trace chỉ vì có trace ID trong link; backend quyền vẫn phải kiểm tra. Redaction/allowlisting ở instrumentation/collector là phòng vệ quan trọng.

### 21.4. Data minimization

Giảm dữ liệu không cần thiết trước ingestion hoặc ở query/backend đã được cấp quyền. Đừng nhúng tokens, passwords, PII vào dashboard JSON, variables, annotations, links hoặc snapshots.

## 22. Provisioning và GitOps: thay đổi ở đâu sẽ được áp dụng?

Grafana có thể quản lý dashboards qua **file provisioning**, Terraform provider, Kubernetes operator hoặc API automation. Mỗi cách có nguồn chân lý và cơ chế đồng bộ riêng.

### 22.1. Ví dụ khái niệm file provisioning

~~~yaml
apiVersion: 1
providers:
  - name: team-dashboards
    type: file
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards/team
~~~

Đây là ví dụ **provider config**, không phải dashboard JSON và cũng không phải bảo đảm mọi lựa chọn là mặc định ở Grafana version đang dùng. Các option như `allowUiUpdates`, `disableDeletion`, `foldersFromFilesStructure` hoặc `updateIntervalSeconds` phải được review trong nguồn provisioning thực tế.

### 22.2. UI changes có thể bị ghi đè

Khi dashboard được provision từ files/Git, việc sửa bằng UI có thể không là source of truth. Một lần đồng bộ/redeploy có thể thay hoặc khôi phục state theo cấu hình. Vì vậy PR review phải xác định file nào quản lý dashboard thật.

### 22.3. Nguy cơ xóa dashboard

Đổi tên/move file, xóa provider hoặc đổi UID/folder mapping có thể khiến hệ thống xóa/di chuyển hoặc sinh dashboard khác tùy cơ chế provisioning và flags. Kiểm tra change plan của công cụ, không suy rằng “đổi đường dẫn JSON” là vô hại.

### 22.4. Permissions có thể quản lý ở tài nguyên khác

Dashboard/folder/data source permissions thường cần tài nguyên/automation riêng (ví dụ API/Terraform/role assignments). Nếu PR thay folder nhưng không cập nhật quyền, effective access có thể thay. Kiểm tra cả tài nguyên quyền, không chỉ JSON.

### 22.5. Quy tắc không nhúng secrets

Không đưa database passwords, API tokens hoặc tenant credentials vào dashboard JSON hay Git. Dùng secret management và cơ chế secure configuration được Grafana/backend hỗ trợ.

## 23. Xây quy trình CI review tự động: kiểm được gì?

CI có thể giảm lỗi lặp nhưng **không thay thế semantic review**.

### 23.1. Kiểm tra cơ bản

- File đúng định dạng JSON/YAML/Jsonnet/Terraform theo hệ thống.
- Render/generate không lỗi.
- Đáp ứng schema của công cụ/phiên bản mục tiêu nếu có validator tương thích.
- Dashboard UID không trùng ngoài chủ đích.
- Panel IDs không trùng trong cùng phạm vi khi mô hình yêu cầu duy nhất.
- Data source references không bị bỏ sót.
- Không có token/secret lộ trong repo.
- Không có URLs hardcoded tới môi trường sai.

### 23.2. Static lints có giới hạn

Rule “cấm regex `.*` trong mọi query” có thể gây false positive vì một số dashboard fleet overview cần query rộng có kiểm soát. Thay vì lệnh cấm tuyệt đối, yêu cầu chú giải, scope và kiểm thử performance cho các query rộng.

### 23.3. Kiểm tra queries

Có thể dùng parser/linter phù hợp PromQL/LogQL/TraceQL nếu tổ chức có công cụ tương thích, nhưng parse success không chứng minh metric tồn tại hoặc numerator/denominator đúng. Cần thêm test query trên backend dữ liệu test hoặc golden data.

### 23.4. Rendered diff

Với Jsonnet/Terraform, CI nên lưu artifact hoặc tạo báo cáo thay đổi sau render để reviewer thấy panel/query nào thực sự đổi.

### 23.5. Permission policy as code

Nếu sử dụng Terraform/role assignments, CI có thể báo những grant rộng hơn và yêu cầu reviewer chịu trách nhiệm. Chỉ dùng scanner/rule thực sự hiểu target schema; không suy rằng JSON dashboard không đổi nghĩa là quyền không đổi.

## 24. Functional checks trong Grafana staging

Một preview trên đúng Grafana version giúp kiểm tra những thứ static lint không thấy:

1. Dashboard render không lỗi.
2. Panel titles, axes, units và thresholds có thể đọc.
3. Variables load đúng, có phụ thuộc theo environment/service.
4. Multi-value/All được nội suy đúng.
5. Queries trả data thật hoặc synthetic test data có tính đại diện.
6. No data/missing series hiển thị hợp lý.
7. Time range và refresh không làm query backend quá tải.
8. Data links sang logs/traces mở đúng scope/time range.
9. Repeated panels không tràn layout.
10. Viewer/Editor permissions đúng yêu cầu.

### 24.1. Staging phải tương thích nhưng không cần dữ liệu production

Staging nên có metric schemas và data sources tương thích để kiểm thử hành vi. Dùng dữ liệu giả lập/sanitized và quyền test. Không sao chép secrets hoặc PII production chỉ để làm dashboard screenshot.

### 24.2. So cùng thời gian và labels

Nếu so trước/sau, chọn cùng data source, service, environment và absolute time range. Không so hai ảnh auto-time `Last 1h` chụp ở thời điểm khác rồi kết luận query thay đổi số liệu.

### 24.3. Khả năng phiên bản

Giao diện Dashboard edit, panel options, schema của plugins có thể khác theo version. Khi PR thay visualization type hoặc plugin dependency, thử trên Grafana version production mục tiêu.

## 25. Ma trận kiểm thử tối thiểu của một PR

| Trường hợp | Query | Variable | Layout/links | Permission |
| --- | --- | --- | --- | --- |
| Single service, production | Đúng số liệu | Chọn đúng | Đọc được | Viewer hợp lệ |
| Single service, staging | Không lẫn production | Chọn đúng | Title rõ | Không vượt quyền |
| Multi-value (2 services) | Grouping/units đúng | Regex đúng | Legend đủ | Backend scope đúng |
| All services (nếu hỗ trợ) | Không timeout/trùng | All đúng | Không sinh vô hạn panels | Không vượt tenant |
| Instance vừa restart | Counter/gaps hợp lý | Selector cập nhật | Uptime rõ | Không đổi quyền |
| Không có series | No data không bị gọi zero | Dropdown hợp lý | Thông điệp rõ | Không suy deny |
| High error rate | Tử/mẫu đúng | Range đúng | Threshold rõ | Không rò details |
| Drilldown log/trace | Cùng service/time | Context đúng | Link mở đúng | Đích có authorization |

### 25.1. Ghi nhận bằng chứng

Mỗi case nên có:

- Input service/environment/instance/time range.
- Data source UID và Grafana version.
- Query thực sau interpolation hoặc query inspector evidence.
- Kết quả số hoặc ảnh với units/axes.
- Kết quả PASS/FAIL/NOT TESTED và lý do.

Một screenshot Time series không thay bằng chứng cho permissions.

## 26. Ví dụ PR: chỉ ba dòng nhưng bốn rủi ro

**Bối cảnh giả định:** dashboard checkout production có error rate, service variable hidden, một link sang logs và panel ở hàng đầu.

### 26.1. Diff phần truy vấn

~~~diff
- sum(rate(http_requests_total{service="checkout",environment="production",status_code=~"5.."}[5m]))
+ sum(rate(http_requests_total{service=~"${service:regex}",status_code=~"5.."}[$__rate_interval]))
~~~

Nhận xét reviewer:

- Mất filter `environment`; có đang query staging và production chung?
- Rate interval đổi; test time ranges và scrape interval.
- Nếu `service` cho Multi-value/All, `sum` đang trả aggregate **gộp nhiều services**. Mục tiêu panel là tổng hay per-service?
- Query trên vẫn là **5xx requests/s**, không phải **error rate %**. Nếu title là Error Rate %, cần chia cho total requests và nhân 100.

### 26.2. Diff phần variable

~~~diff
- "multi": false
- "includeAll": false
+ "multi": true
+ "includeAll": true
~~~

Nhận xét reviewer:

- Cần thử Single/Multi/All, mặc định và regex formatting.
- Có giới hạn chọn All trong production không?
- Có repeated panels theo biến này không, và query budget bao nhiêu?

### 26.3. Diff phần layout

~~~diff
- "gridPos": {"x": 0, "y": 0, "w": 12, "h": 8}
+ "gridPos": {"x": 0, "y": 24, "w": 6, "h": 4}
~~~

Nhận xét reviewer:

- Panel lỗi đã bị đẩy xuống thấp và thu nhỏ; người trực còn thấy nó khi mở dashboard?
- Unit/threshold/legend có bị cắt trong viewport?
- Thứ tự đọc có phù hợp mục tiêu nhận diện sự cố không?

### 26.4. Diff quyền hoặc data source

~~~diff
- "datasource": {"type": "prometheus", "uid": "prom-tenant-checkout"}
+ "datasource": {"type": "prometheus", "uid": "prom-fleet"}
~~~

Nhận xét reviewer:

- Credential `prom-fleet` có thể đọc những tenant/services nào?
- Viewer checkout có quyền query datasource đó không?
- Backend có enforcement giới hạn checkout thật hay chỉ do hidden variable?
- Đây là thay đổi có rủi ro cao: cần approval của data owner/security theo quy trình.

### 26.5. Kết luận review mẫu

**Chưa approve** cho tới khi restore/giải thích environment scope, sửa định nghĩa error rate nếu cần, test Multi/All performance, xem preview layout và xác minh datasource/backend permissions. Lý do rõ ràng và có test cụ thể giúp tác giả sửa nhanh hơn nhận xét chung “query không ổn”.

## 27. Checklist dành cho tác giả PR

- [ ] Nêu dashboard UID, folder, môi trường, owner và mục tiêu thay đổi.
- [ ] Tách formatting-only khỏi thay đổi logic nếu có thể.
- [ ] Render/export output đúng Grafana version và kiểm tra diff.
- [ ] Ghi rõ panels/queries/variables/links bị ảnh hưởng.
- [ ] Đảm bảo PromQL counter/rate/increase phù hợp units.
- [ ] Xác minh aggregation labels không bị bỏ nhầm.
- [ ] Xác minh error rate tử/mẫu và low-traffic behavior.
- [ ] Xác minh histogram p95/p99 đúng loại/buckets.
- [ ] Kiểm tra LogQL selectors và JSON parser theo schema thật.
- [ ] Kiểm tra TraceQL attributes và span/trace semantics.
- [ ] Thử variables single, multi, All và regex special characters.
- [ ] Đảm bảo environment/service/instance không lẫn scopes.
- [ ] Data source UID đúng target environment/tenant.
- [ ] Kiểm tra fieldConfig units, axes, thresholds và stacking.
- [ ] Kiểm tra transformations và data links sau đổi labels/fields.
- [ ] Kiểm tra panel IDs, layout, responsive readability.
- [ ] Không đưa credentials/secrets/PII vào JSON, variables hoặc links.
- [ ] Không dùng hidden variables/fields làm biện pháp phân quyền.
- [ ] Kiểm thử Viewer role và negative cases theo phạm vi được cấp.
- [ ] Xác minh provisioning/Git source of truth và rollback.
- [ ] Đính kèm kết quả PASS/FAIL/NOT TESTED trung thực.

## 28. Checklist dành cho reviewer

- [ ] Tôi hiểu thay đổi nhằm sửa vấn đề gì và dashboard nào chịu ảnh hưởng.
- [ ] Tôi đã thấy rendered diff, không chỉ source template.
- [ ] Query mới đo cùng một SLI hoặc đã có giải thích thay đổi SLI.
- [ ] Metric types/units/window và histogram semantics đúng.
- [ ] Labels scope/aggregation không trộn môi trường hay mất dimension cần thiết.
- [ ] Missing series, No data, reset và low traffic đã được cân nhắc.
- [ ] Biến không đổi behavior ngoài dự kiến với Multi-value/All.
- [ ] Chained variable dependencies, defaults và data source phù hợp.
- [ ] Bố cục không che panel quyết định sự cố hoặc clip trục/threshold.
- [ ] Transformations không làm sai join, reduce hoặc field semantics.
- [ ] URL/time range và logs/traces links giữ đúng ngữ cảnh.
- [ ] UID và panel IDs ổn định khi không có yêu cầu migration.
- [ ] Tài nguyên folder/dashboard/data source permissions đã được rà soát nếu có thay đổi liên quan.
- [ ] Quyền backend/tenant không bị nới rộng không có phê duyệt.
- [ ] Hidden controls không được gọi nhầm là security control.
- [ ] Có kết quả query tests, preview, permission checks theo rủi ro.
- [ ] Staging/version tương thích môi trường đích.
- [ ] CI không thay thế những kiểm chứng cần reviewer quyết định.
- [ ] Có rollback và bước verify sau deploy.

## 29. Bài thực hành có hướng dẫn

**Điều kiện:** Có một repository/dashboard lab mẫu hoặc bản export hợp lệ của Grafana, Prometheus data source với metric HTTP thử nghiệm và quyền tạo dashboard thử. Loki/Tempo và policy tests có thể làm phần mở rộng nếu được cấp phép. Không chỉnh dashboard production hoặc thử vượt quyền một tenant không được cấp.

### Phần A — Review metadata và layout

1. Xác định UID/title/folder/data source references của dashboard.
2. Liệt kê panels theo `id`, title, type và vị trí.
3. Tạo một diff giả định chuyển panel Error Rate khỏi hàng đầu.
4. Xem preview và giải thích rủi ro về nhận diện sự cố.
5. Kiểm tra unit và threshold của error rate/p95.

### Phần B — Review PromQL

6. Chọn một query request rate counter.
7. So `rate(...[5m])` với `increase(...[5m])` và ghi đơn vị.
8. So `sum by (service, instance)` với `sum by (service)`.
9. Chỉnh một selector environment trong bản lab, nhận diện scope thay đổi.
10. Tạo error rate đúng tử/mẫu và kiểm tra case không có 5xx.
11. Nếu có histogram, kiểm tra `le` và p95 units.

### Phần C — Review variables

12. Tạo environment và service variables có phụ thuộc.
13. Thử single và Multi-value trong PromQL.
14. Thử Include All và đo số series/queries.
15. Kiểm tra service chứa dấu chấm trong tên.
16. Xác minh variable change cập nhật panels/legends/links.

### Phần D — Review drilldown và quyền

17. Tạo data link tới logs dashboard giữ service và time range.
18. Nếu có Loki, xác minh mapping `service`/`service_name`.
19. Nếu có Tempo, xác minh resource attributes và query.
20. Dùng account Viewer lab để thử đúng các quyền được cấp.
21. Nếu lab có scope A/B, làm negative tests với dữ liệu giả lập, không truy vấn ngoài quyền.
22. Chứng minh hidden variable chỉ ảnh hưởng UI, không đủ làm RBAC.

### Phần E — Review và handoff

23. Viết một PR description theo mẫu ở mục 4.
24. Ghi bảng thay đổi Query/Variable/Layout/Permission.
25. Đính kèm kết quả validation/preview dưới dạng PASS/FAIL/NOT TESTED.
26. Tạo nhận xét review cho một lỗi semantics và một lỗi scope.
27. Viết kế hoạch rollback/verify.

### Bảng nghiệm thu

| Hạng mục | Bằng chứng | Kết quả |
| --- | --- | --- |
| Identity | Dashboard UID/panel IDs hợp lý | PASS / FAIL / NOT TESTED |
| Rendered diff | Đã thấy output sau render | PASS / FAIL / NOT TESTED |
| Query semantics | Rate/error rate/p95 đúng | PASS / FAIL / NOT TESTED |
| Label scope | Environment/service/instance nhất quán | PASS / FAIL / NOT TESTED |
| Variables | Single/Multi/All/regex đã thử | PASS / FAIL / NOT TESTED |
| Data source | Mapping đúng environment/tenant | PASS / FAIL / NOT TESTED |
| Layout | Panel/axis/legend vẫn đọc được | PASS / FAIL / NOT TESTED |
| Transformations | Không sai join/field semantics | PASS / FAIL / NOT TESTED |
| Data links | Giữ đúng service và time range | PASS / FAIL / NOT TESTED |
| Permissions | Viewer/negative cases có evidence | PASS / FAIL / NOT TESTED |
| Performance | Không quá tải khi All hoặc refresh | PASS / FAIL / NOT TESTED |
| Provisioning | Source of truth và plan rõ | PASS / FAIL / NOT TESTED |
| Rollback | Có cách quay về và xác minh | PASS / FAIL / NOT TESTED |

## 30. Câu hỏi tự đánh giá

### Câu 1

Vì sao JSON parse thành công không đủ để approve một dashboard PR?

**Gợi ý:** JSON chỉ đúng cú pháp; metric, aggregation, quyền và trải nghiệm điều tra có thể vẫn sai.

### Câu 2

Đổi `rate(counter[5m])` sang `increase(counter[5m])` nhưng giữ unit requests/s sai ở đâu?

**Gợi ý:** Rate là requests/s; increase là số requests tăng trong cửa sổ 5 phút.

### Câu 3

`sum by (service, instance)` đổi sang `sum by (service)` có tác động gì?

**Gợi ý:** Mất dimension instance và khả năng tìm replica outlier.

### Câu 4

Khi thêm Multi-value/All, chỉ sửa selector `service="$service"` thành `service=~"${service:regex}"` là đủ chưa?

**Gợi ý:** Chưa; cần kiểm tra query scope, aggregation, repeated panels, performance và quyền backend.

### Câu 5

Đổi `uid` có thể làm gãy gì?

**Gợi ý:** Links, runbooks, bookmarks và các reference theo dashboard UID.

### Câu 6

Một panel bị ẩn bằng field override có chứng minh không ai có thể truy vấn data đó không?

**Gợi ý:** Không. Presentation khác authorization tại datasource/backend.

### Câu 7

Vì sao folder/dashboard permissions có thể thay đổi khi dashboard được move nhưng JSON panel không đổi?

**Gợi ý:** Folder permissions thường là tài nguyên/quy tắc riêng với queries/layout.

### Câu 8

Tại sao dùng cùng PromQL ở staging và production vẫn có thể trả data khác scope?

**Gợi ý:** Data source UID, credential, tenant và backend mapping khác nhau.

### Câu 9

Khi nào `No data` không phải kết quả authorization?

**Gợi ý:** Không có metric, sai label/time range, stale variable hoặc scrape gaps cũng gây No data.

### Câu 10

Vì sao cần xem rendered artifact với Jsonnet/Terraform?

**Gợi ý:** Một helper/source change có thể ảnh hưởng nhiều panels và data sources trong output.

## 31. Các lỗi review thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ đọc JSON parser result | Bỏ qua SLI sai | Semantic review và query tests |
| Chỉ nhìn screenshot | Bỏ qua query, permissions, links | Diff + Inspect + negative tests |
| Xem thay đổi `expr` nhưng không xem data source | Scope dữ liệu thay đổi ngầm | So UID/backend/tenant |
| Coi `increase` tương đương `rate` | Sai unit | Kiểm tra counter/window |
| Bỏ environment filter | Lẫn môi trường | Khóa scope/query review |
| Bỏ instance trong `sum by` | Mất outlier | So panel purpose và labels |
| Tính p95 từ average p95s | Latency quantile sai | Aggregate buckets đúng |
| Bật All không thử | Timeouts, query quá rộng | Test worst-case |
| Dùng `=` với Multi-value | No data | Regex interpolation đúng |
| Dùng hidden variable làm quyền | Không enforce backend | RBAC và tenant tests |
| Ẩn cột nhạy cảm ở Table | Dữ liệu vẫn có thể được query | Minimize/query policy |
| Chỉ review panels, bỏ transformations | Ghép fields sai | Review data frame pipeline |
| Đổi panel ID tùy tiện | Hỏng links | Migration/ID stability |
| Đổi UID không thông báo | Gãy bookmarks/runbooks | UID policy và link audit |
| Thay field unit/threshold không review | Hiểu sai mức ảnh hưởng | Threshold/units review |
| Dual Y/stacking tùy tiện | Tương quan hoặc tổng giả | Axes/stack semantics |
| Public link không được review | Lộ dashboard/data | Sharing/security checklist |
| Sửa UI trên provisioned dashboard | Bị rollback ngoài ý muốn | Sửa nguồn Git/provisioning |
| Trust No data là deny | Sai kết luận bảo mật | Test auth/tenancy policy |
| Không có rollback | Sự cố dashboard kéo dài | Revert + verify plan |

## 32. Triển khai, xác minh sau deploy và rollback

Sau merge, công việc chưa xong. Một dashboard có thể render đúng ở staging nhưng lỗi ở production vì data source UIDs, plugin version, labels hoặc permissions khác.

### 32.1. Trước triển khai

Ghi version/commit của dashboard, target Grafana instance/folder/UID, reviewer approvals, data source mapping và kết quả test. Với công cụ provisioning, xem plan/thay đổi dự kiến, đặc biệt khi có hành động delete/recreate.

### 32.2. Sau triển khai

1. Mở URL dashboard theo UID cũ (nếu UID được giữ).
2. Kiểm tra variables defaults và datasource.
3. So request rate, error rate, p95 với kết quả đã dự kiến.
4. Đổi service/environment và test links sang logs/traces.
5. Kiểm tra lỗi query, permissions và performance.
6. Xác minh dashboard quan trọng vẫn hiện ở vị trí hợp lý.
7. Ghi deployment timestamp để đối chiếu nếu xảy ra sự cố.

### 32.3. Khi phát hiện regression

Rollback theo source of truth: revert commit/rollback release, redeploy hoặc phục hồi dashboard version theo quy trình đã quản lý. Cần kiểm tra **khả năng revert** các tài nguyên ngoài JSON (folder permissions, data source UIDs, backend policies) vì một lệnh revert file dashboard không tự hoàn nguyên chúng.

### 32.4. Không dùng rollback UI để đi ngược GitOps

Nếu Git/provisioning liên tục đồng bộ, sửa tay trên UI có thể bị ghi đè. Trường hợp cần hotfix, nhóm phải có quy trình tạm dừng đồng bộ/đẩy hotfix vào nguồn chân lý rồi đối chiếu drift, tùy khả năng hệ thống.

### 32.5. Thông báo cho người trực

Nếu dashboard đổi tên, layout, SLI hoặc links, thông báo changelog ngắn cho SRE/on-call và cập nhật runbook. Một thay đổi dashboard có thể có tác động vận hành dù application code không thay.

## 33. Tài liệu tham khảo

- [Grafana: Provisioning dashboards](https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards) — cách quản lý dashboard từ file/provider.
- [Grafana: Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/) — nhận diện cấu trúc và ý nghĩa một số trường trong dashboard definition.
- [Grafana: Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/) — variable types, nội suy và phụ thuộc.
- [Grafana: Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/) — variable query và `$__rate_interval`.
- [Grafana: Configure transformations](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/) — Join, Reduce, Organize fields và data frames.
- [Grafana: Standard options and overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/) — units, axes, field options và presentation semantics.
- [Grafana: Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/) — nội suy macro, giữ context và drilldown.
- [Grafana: RBAC](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/) — quyền theo role/resource, lưu ý edition/version.
- [Prometheus: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) và [Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — selectors, rates, histograms.
- [Loki: LogQL](https://grafana.com/docs/loki/latest/query/) — log filters, parsers và metric queries.
- [Tempo: TraceQL](https://grafana.com/docs/tempo/latest/traceql/) — span/trace query semantics.

Link và tên menu trong tài liệu phụ thuộc phiên bản/edition/plugin. Các ví dụ query, dashboard UIDs, file paths và data source UIDs trong bài là **mẫu minh họa**, không phải cấu hình đã được kiểm thử trên một hệ thống production cụ thể.

## 34. Ghi nhớ

**Dashboard-as-code phải được review như một thay đổi hành vi của hệ thống quan sát, không chỉ là một thay đổi JSON.** Trước khi merge, xác định dashboard đang phục vụ câu hỏi vận hành nào; kiểm tra query đúng SLI, đơn vị, labels và backend; thử variables ở single/multi/All; kiểm tra bố cục, transformations, axes, thresholds và điều hướng từ metrics sang logs/traces.

Những thay đổi về `uid`, data source binding, folder và quyền có thể ảnh hưởng ngoài panel hiện tại. Dashboard JSON không nhất thiết chứa mọi quyền; hidden variables hoặc hidden fields không bảo vệ dữ liệu phía backend. **Quyền phải được thực thi ở Grafana/data source/backend theo mô hình thực tế**, với dữ liệu thử và negative tests được cấp phép.

Quy trình tốt là **review source và rendered diff → phân loại rủi ro → kiểm thử cú pháp/ngữ nghĩa → preview Grafana → kiểm tra quyền → merge có kiểm soát → verify sau deploy → rollback khi cần**. Chỉ gọi một thay đổi là an toàn và đúng khi bằng chứng tương ứng đã được ghi nhận; phần chưa kiểm thử phải được nêu rõ, không suy từ việc biểu đồ nhìn hợp lý.
