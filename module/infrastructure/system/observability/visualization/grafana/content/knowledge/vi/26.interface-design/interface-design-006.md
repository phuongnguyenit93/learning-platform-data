# Giới hạn số chuỗi, số nhóm và thông tin trong chú giải

## 1. Mục tiêu: ít đường hơn, nhiều thông tin hành động hơn

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Trong chương **Thiết kế giao diện**, bài này tập trung vào cách **giới hạn số chuỗi (series), số nhóm dữ liệu (groups) và thông tin trong chú giải (legend)** để dashboard dễ đọc, đúng nghĩa và đủ nhanh khi điều tra.

Một panel “HTTP Requests” vẽ đồng thời mọi service, instance, region, route và status có thể hiện ra hàng trăm đường cùng hàng trăm legend entries. Người trực ca không xác định được checkout đang lỗi, màu sắc lặp lại, tooltip dài và truy vấn có thể chậm. Vấn đề không phải luôn do thiếu tài nguyên: thiết kế đã giữ quá nhiều dimensions so với câu hỏi vận hành.

Mục tiêu không phải vẽ ít bằng mọi giá. Mục tiêu là **chọn độ hạt vừa đủ để trả lời một câu hỏi**, rồi giữ đường đi đến thông tin chi tiết qua dashboard links, variables, Table, Explore, logs và traces. Một biểu đồ tổng quan thường cần ít đường; một dashboard điều tra chi tiết có thể cần nhiều nhóm nhưng nên filter trước.

Sau bài học, bạn có thể:
1. Phân biệt raw time series, nhóm sau tổng hợp, điểm dữ liệu và legend entry.
2. Ước lượng sự bùng nổ tổ hợp labels, đồng thời phân biệt cardinality tại nguồn với series trả về cho panel.
3. Dùng PromQL/LogQL để tổng hợp ở đúng cấp độ trước khi vẽ.
4. Dùng Top N có chủ đích và nhận biết Top N thay thành viên theo thời gian.
5. Thiết kế legend ngắn, duy nhất, dễ phân biệt mà không làm mất scope quan trọng.
6. Chọn hình thức Table, Bar chart, Time series, Heatmap hoặc small multiples theo dữ liệu.
7. Phân biệt việc ẩn legend/series với việc thực sự giảm dữ liệu truy vấn.
8. Đánh giá trade-off giữa tính rõ ràng, hiệu năng và nguy cơ che mất các nhóm critical nhưng ít traffic.

> **Phạm vi ví dụ:** Các ví dụ dùng metric giả định `http_requests_total` với labels `environment`, `service`, `region`, `route`, `status`. Hệ thống Spring Boot/Micrometer có thể dùng `http_server_requests_seconds_count`, labels khác hoặc datasource khác. Hãy kiểm tra dữ liệu thật trong Explore. Giao diện Legend, Query options, Transformations và Field overrides có thể khác theo phiên bản Grafana.

## 2. Phân biệt “series”, “group” và “legend entry”

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Raw time series** | Một metric name với một bộ label values nhất định | `http_requests_total{service="checkout",instance="a",status="500"}` |
| **Nhóm sau query** | Kết quả của `sum by` hoặc phép tổng hợp khác | Một đường request rate/service |
| **Chuỗi hiển thị** | Một dãy điểm theo thời gian mà panel vẽ | Đường checkout |
| **Legend entry** | Tên giúp người xem nhận diện chuỗi | `checkout · 5xx` |
| **Sample/point** | Một giá trị tại một timestamp | 10:05:00 → 12,3 req/s |
| **Field/data frame** | Cấu trúc Grafana nhận và xử lý sau query | Một field time và nhiều fields số |

Một panel có 10 series × 600 points = 6.000 points. Một panel khác có 600 series × 10 points cũng = 6.000 points, nhưng panel sau khó hiểu hơn vì có đến 600 danh tính cần phân biệt. Hiệu năng không chỉ do tổng điểm: còn phụ thuộc số raw series backend phải đọc, query, transformations, refresh và browser rendering.

**Số series trên panel không đồng nghĩa số series Prometheus đang lưu.** Một query tổng hợp có thể trả 8 đường dù backend lưu hàng triệu series. Ngược lại, ẩn bớt đường bằng một tùy chọn giao diện không chắc làm datasource bớt xử lý các series đã truy vấn.

## 3. Vì sao giữ nhiều labels làm số nhóm bùng nổ?

Giả sử một metric HTTP có các dimensions:

| Label | Số giá trị giả định |
| --- | ---: |
| `service` | 12 |
| `region` | 5 |
| `route` | 15 |
| `status` | 4 |
| `environment` | 2 |

Nếu mọi tổ hợp đều tồn tại, tổng số tổ hợp lý thuyết:

```text
12 services × 5 regions × 15 routes × 4 statuses × 2 environments
= 7.200 combinations
```

Đây là **cận trên theo ví dụ**, không phải khẳng định có đúng 7.200 active series. Nhiều routes không tồn tại ở mọi service, có status chưa phát sinh; metric có thể còn labels method, instance hoặc exception. Cardinality thực tế phải đo từ dữ liệu thật.

Nếu người xem chỉ cần traffic theo service ở một environment, query có thể trả tối đa 12 nhóm trong ví dụ. Nếu cần traffic toàn môi trường, chỉ cần một nhóm.

### 3.1. Ba loại chi phí khác nhau

- **Source cardinality:** số label combinations được instrument và ingest. Muốn giảm thật sự thường phải chỉnh instrumentation/tags, relabeling hoặc retention strategy có chủ đích.
- **Query cost:** số raw series/samples backend cần đọc và aggregate; giảm số series đầu ra không có nghĩa mọi chi phí đọc đã biến mất.
- **Visual complexity:** số lines/bars, legend entries, tooltip values và lượng thông tin cần đọc để đưa ra quyết định.

Đừng nói query `sum by(service)` làm giảm số series gốc được Prometheus lưu. Nó **giảm độ chi tiết của kết quả query** dùng để hiển thị.

## 4. Đặt câu hỏi vận hành trước khi đặt giới hạn

| Câu hỏi | Độ hạt nên bắt đầu | Khi cần điều tra sâu |
| --- | --- | --- |
| Production có bất thường? | Một tổng RPS, error ratio, p95 | Theo service |
| Service nào gây tăng lỗi? | Theo service | Theo region/route |
| Checkout lỗi ở route nào? | Routes của checkout | Theo instance/status |
| Có instance nào khác biệt? | Theo instance của một service | Logs/trace của instance |
| Region nào có vấn đề? | Theo region | Theo service và region |
| Dependency nào chậm? | Theo dependency | Theo operation/route |

Một panel có 8–12 đường đôi khi vẫn dễ đọc nếu tên ngắn và đường phân biệt rõ. Một panel 3 đường vẫn có thể khó đọc nếu các đường chồng nhau hoặc unit khác nhau. Có thể lấy **5–10 đường làm điểm khởi đầu** cho biểu đồ so sánh, không xem đây là giới hạn cứng của Grafana.

Nếu phải trình bày hàng chục hoặc hàng trăm nhóm, nên cân nhắc Table/Bar chart, chia panel, dùng Top N có điều kiện hoặc tạo drilldown thay vì dùng một Time series duy nhất.

## 5. Kiến trúc ba tầng: overview → breakdown → detail

```mermaid
flowchart TD
    A["Overview: tổng RPS, error ratio, p95"] --> B["Breakdown: theo service hoặc region"]
    B --> C["Detail: routes hoặc instances của service đã chọn"]
    C --> D["Explore / Loki Logs / Tempo trace"]
    A --> E["Alert hoặc annotation chỉ ra biến động"]
    E --> C
```

- **Overview:** “Có vấn đề không?” — rất ít đường, Stat hoặc các trend có ý nghĩa.
- **Breakdown:** “Phần nào bị ảnh hưởng?” — theo một dimension rõ ràng, ví dụ service.
- **Detail:** “Nó xảy ra ở route/instance nào?” — thêm dimensions sau khi filter service/environment.
- **Explore:** “Sự kiện nào và nguyên nhân gì?” — query linh hoạt, logs, traces và raw labels.

Khi tạo data links, cố gắng giữ service, environment, region và time range để người trực không mất ngữ cảnh. Không đổ toàn bộ route×instance×status vào overview chỉ để tránh phải xây dashboard chi tiết.

## 6. Giảm series ngay từ PromQL aggregation

Giả sử counter `http_requests_total` có labels service, instance, region, route, method, status và environment. Một query thô:

```promql
rate(http_requests_total{environment="prod"}[5m])
```

có thể trả hàng trăm hoặc hàng nghìn series. Để xem **RPS theo service**:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Để xem **RPS toàn production**:

```promql
sum(
  rate(http_requests_total{environment="prod"}[5m])
)
```

Để xem **RPS theo region**:

```promql
sum by (region) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Label xuất hiện trong `by(...)` là dimension được giữ lại. Nếu group theo service,region,route,status, số nhóm có thể tăng rất nhiều. **Chỉ giữ label có ý nghĩa cho câu hỏi của panel.**

### 6.1. Rate trước, sum sau

Counter có thể reset khi instance restart. Cách làm thông thường:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Tính rate trên từng series rồi tổng hợp, để xử lý reset theo từng counter. Không coi `rate(sum(...)[5m])` là phép thay thế tương đương; cách viết thông thường này cũng không hợp lệ với range selector nếu không xây subquery, và có thể làm mất semantics reset.

### 6.2. `by` so với `without`

Có thể tổng hợp theo nhãn muốn bỏ:

```promql
sum without (instance, pod, route, method, status) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Nhưng `without` giữ mọi label khác không được liệt kê; nếu instrumentation thêm label, số nhóm có thể tăng ngoài dự tính. Với dashboard theo service cố định, `sum by(service)` thường kiểm soát shape rõ hơn. Chọn phép tổng hợp dựa trên labels thực tế, không đoán tên từ ví dụ.

## 7. Không tổng hợp sai semantics chỉ để có ít đường

### 7.1. Tỷ lệ lỗi theo service

```promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Tử và mẫu phải có **cùng service scope và time window**. Không lấy average các tỷ lệ lỗi của từng route để ra tỷ lệ toàn service: các routes có volumes khác nhau. Khi không có 5xx series, numerator có thể vắng; phân biệt **0 lỗi**, **0 traffic** và **mất telemetry** trước khi biểu diễn số 0.

### 7.2. P95 histogram không phải trung bình các p95

Với classic histogram có `_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
```

`le` phải được giữ khi tổng hợp buckets; đầu ra là một p95 series cho mỗi service. Không lấy `avg` của p95 theo instance để suy p95 toàn service. Nếu datasource dùng native histogram hoặc schema khác, dùng biểu thức phù hợp với loại metric thực tế.

### 7.3. Không gộp metric khác đơn vị lên một trục

Không đặt RPS, p95 seconds và CPU percent thành ba đường trên cùng một trục rồi gọi đó là panel “Health”. Các đại lượng khác đơn vị làm trực quan hóa gây hiểu lầm dù chỉ có ba series. Tách panels hoặc dùng cách hiển thị/đơn vị riêng có chủ đích.

## 8. Top N: giảm nhóm theo thứ hạng có định nghĩa

Ví dụ Top 8 routes theo RPS ở production:

```promql
topk(
  8,
  sum by (route) (
    rate(http_requests_total{environment="prod"}[5m])
  )
)
```

Top 8 routes của checkout:

```promql
topk(
  8,
  sum by (route) (
    rate(http_requests_total{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

Ghi rõ **Top N theo RPS**, không chỉ “Top routes”. Top N theo traffic khác Top N theo error count và khác Top N theo error ratio. Một route chỉ 5 requests với 4 errors có thể critical dù không nằm trong Top RPS.

### 8.1. Top N trong range query có thể tạo hơn N legend entries

Trong Prometheus range query, `topk(8,...)` được đánh giá tại **nhiều timestamps**. Danh sách 8 phần tử có thể thay đổi từng bước:
- 10:00: route A nằm trong Top 8.
- 10:05: A rớt xuống, B vào Top 8.
- 10:10: C lại vào Top 8.

Panel có thể thấy hơn 8 route names trong **toàn time range**, dù mỗi thời điểm chỉ chọn tối đa 8 phần tử. Các series có thể xuất hiện đứt đoạn theo thứ hạng.

Nếu cần **tập 8 routes cố định trong toàn cửa sổ**, hãy chọn ứng viên dựa trên một phép xếp hạng của cả cửa sổ/Instant query hoặc một tập labels đã được duyệt, rồi filter series cố định cho biểu đồ trend. Cần xác minh logic và chi phí truy vấn; `topk` dạng range đơn thuần không bảo đảm thành viên cố định.

### 8.2. Rủi ro Top N

- Top N thấp có thể che long-tail high-error.
- Top N chỉ theo traffic có thể che tỷ lệ lỗi cao nhưng volume thấp.
- Top N động làm legend biến đổi, khó theo dõi một route xuyên suốt.
- Top N theo một timestamp có thể không phản ánh cả incident window.

Bổ sung panel tổng, error rate/error count, denominator và drilldown. Đừng dùng Top N như cách loại bỏ vĩnh viễn những service ít traffic nhưng quan trọng với SLO.

## 9. Nhóm Other: giữ tổng nhưng giảm số nhãn hiển thị

Một panel chỉ vẽ Top 5 routes có thể che phần traffic của các route còn lại. Nếu cần cho thấy đóng góp tổng thể, giữ một total series riêng hoặc tạo nhóm **Other** với phạm vi rõ.

Tổng RPS production:

```promql
sum(rate(http_requests_total{environment="prod"}[5m]))
```

Tổng RPS Top 5 routes tại từng thời điểm:

```promql
sum(
  topk(
    5,
    sum by (route) (
      rate(http_requests_total{environment="prod"}[5m])
    )
  )
)
```

Phần còn lại:

```promql
clamp_min(
  sum(rate(http_requests_total{environment="prod"}[5m]))
  -
  sum(
    topk(
      5,
      sum by (route) (
        rate(http_requests_total{environment="prod"}[5m])
      )
    )
  ),
  0
)
```

Ý nghĩa là “mọi routes ngoài Top 5 **tại timestamp hiện tại**”. Thành viên nhóm Other có thể đổi theo thời gian. Không gọi đó là một nhóm route cố định. Phép trừ chỉ có nghĩa nếu cùng metric, scope, time range, unit, partition không chồng lấn và query không thiếu series bất ngờ. Khi cần audit, so tổng các phần với total; tránh dùng residual để che mismatch dữ liệu.

## 10. Đừng bỏ service critical vì traffic thấp

Traffic 10.000 requests với 100 errors (1%) khác 5 requests với 4 errors (80%). Top N theo RPS chỉ ưu tiên throughput, không ưu tiên mức ảnh hưởng hoặc độ tin cậy của tỷ lệ.

Một dashboard cân bằng có thể có:
- **Traffic panel:** Top N RPS và tổng RPS.
- **Error count panel:** số HTTP errors/s theo service.
- **Error ratio panel:** percent 5xx có denominator/số mẫu đi kèm khi volume thấp.
- **Alerts/annotations:** hiển thị vi phạm SLO, không phụ thuộc thứ hạng trong legend.
- **Table:** requests, errors, ratio, p95 và service trong cùng một hàng.

LogQL hoặc traces có thể giúp tìm nguyên nhân, nhưng đừng đưa từng trace ID vào time series metric labels. Một dashboard chỉ đẹp nhưng che tín hiệu critical là dashboard sai.

## 11. Loki: giới hạn streams và nhóm khi trực quan hóa logs

Loki lưu log entries trong các streams; một stream được phân biệt bằng stream labels. Để đọc log timeout của checkout:

```logql
{environment="prod", service_name="checkout"} |= "timeout"
```

Để vẽ tốc độ log lines timeout theo service:

```logql
sum by (service_name) (
  rate(
    {environment="prod", service_name=~".+"} |= "timeout" [5m]
  )
)
```

Nếu có nhiều services, có thể dùng Top N:

```logql
topk(
  5,
  sum by (service_name) (
    rate(
      {environment="prod", service_name=~".+"} |= "timeout" [5m]
    )
  )
)
```

**Semantics:** kết quả là **log lines/second**, không mặc định bằng số HTTP requests bị lỗi. Một request có thể ghi nhiều dòng, pipeline có thể drop log. Chọn selector service/environment/time trước, rồi lọc line và parse khi cần.

Không group theo `trace_id`, `request_id`, raw message hoặc user ID để đưa lên legend vì số nhóm có thể gần như bằng số events. Những ID đó dùng cho Logs/Explore và trace drilldown, không dùng cho overview metric chart.

## 12. Tempo: trace ID không phải dimension để vẽ đường tổng quan

Tempo trace view phù hợp để đọc một trace với spans và waterfall, không phải panel nhiều nghìn đường theo trace ID.

Nếu muốn có time series theo service/dependency:
- Dùng Prometheus metrics instrument đúng boundary.
- Hoặc metrics từ Tempo metrics-generator/service graphs nếu pipeline thật có bật.
- Nếu dùng TraceQL metrics được hỗ trợ, kiểm tra sampling, time range, retention và schema trước khi so với tổng requests.
- Chọn group như service, dependency hoặc operation, không chọn trace ID/span ID.

Trace ID là khóa **drilldown** để tới một yêu cầu mẫu. Số traces được tìm thấy không tự bằng số requests khi hệ thống sampled hoặc query bị giới hạn.

## 13. Transformations và joins có thể làm số nhóm tăng lại

Không chỉ query mới có thể tạo quá nhiều groups. Trong Grafana, kết quả nhiều queries có thể được xử lý qua Transformations như `Join by field`, `Labels to fields`, `Group by`, `Partition by values`, `Reduce` hoặc `Organize fields`.

Ví dụ:
- Query A trả 12 series theo service.
- Query B trả 40 series theo instance.
- Ghép theo service mà không kiểm tra một service có nhiều instances có thể tạo nhiều rows/fields hoặc những tổ hợp khó diễn giải.
- `Labels to fields` có thể chuyển các label values thành cột khiến Table rất rộng.
- `Partition by values` có thể biến giá trị của một field thành nhiều series, tương ứng với nhiều categories.
- `Group by` với quá nhiều fields có thể tái tạo chính label cardinality mà query aggregation đã giảm.

Trước khi dùng transformation, hãy xác định:
1. **Grain:** một row/series đại diện một service, instance, route hay timestamp?
2. **Key:** các fields dùng để join có duy nhất trong mỗi dataset không?
3. **Aggregation:** nhóm cuối cùng phục vụ câu hỏi gì, có trộn labels không?
4. **Completeness:** thiếu series/null có bị diễn giải thành 0 không?
5. **Cardinality:** số rows/fields/groups tăng hay giảm sau từng transformation?
6. **Inspect:** output từ `Inspect → Data` hoặc chế độ tương đương có đúng không?

Nếu logic có thể làm rõ hơn bằng query aggregation ngay tại datasource, thường nên làm ở đó trước khi dùng các transformations để trình bày. **Ẩn cột không tự đồng nghĩa giảm series backend phải trả.**

## 14. Legend: đủ phân biệt nhưng không thừa metadata

Chú giải (legend) phải trả lời: **“Đường này thuộc đối tượng nào?”** Không cần chép toàn bộ label set nếu panel title, variables và context đã diễn tả scope.

Ví dụ panel tên **Production · HTTP 5xx by service**:

| Legend entry | Đánh giá |
| --- | --- |
| `checkout` | Tốt nếu một đường/service |
| `catalog` | Tốt nếu một đường/service |
| `checkout · ap` | Tốt khi cần phân biệt region |
| `checkout /payments` | Tốt khi cần phân biệt route đã được lọc |
| `http_requests_total{environment="prod",service="checkout",instance="pod-734a...",region="ap",route="/payments",status="503"}` | Quá dài cho overview |
| `errors` và `errors` | Không đủ để phân biệt hai đường |
| `production checkout HTTP request error count rate` | Lặp scope đã có trong title |

Nguyên tắc:
- Bỏ thông tin cố định chung khỏi từng legend entry khi panel title đã cho biết.
- Giữ **tối thiểu các labels đủ để phân biệt mọi series còn lại**.
- Dùng cùng quy tắc đặt tên giữa các panel.
- Không đưa request ID, trace ID, pod hash dài hoặc dữ liệu nhạy cảm vào overview khi không cần.
- Có thể đặt metadata phụ trong panel description, tooltip hoặc links sang Explore.
- Tên phải có ý nghĩa vận hành, không chỉ là một mã số hoặc màu.

**Rút ngắn tên không thay thế được quyết định đúng về grouping.** Nếu có hai series cùng tên sau alias, người xem vẫn nhầm dù legend trông gọn hơn.

## 15. Query legend alias, Field Display name và nguy cơ trùng tên

Giả sử PromQL trả nhiều series theo service và region:

```promql
sum by (service, region) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Trong phần Legend/Alias của Prometheus query editor, nếu có thể dùng Grafana label templating, một alias hữu ích:

```text
{{service}} · {{region}}
```

Nếu query đã aggregate `sum by(service)` và chỉ trả một series/service, alias ngắn hơn:

```text
{{service}}
```

Grafana Field options có thể dùng **Display name** với field variables trong những ngữ cảnh được hỗ trợ, ví dụ:

```text
${__field.labels.service}
```

Hoặc:

```text
${__field.labels.service} · ${__field.labels.region}
```

Hai cơ chế trên khác nhau: **Prometheus query Legend alias** dùng label placeholders kiểu `{{service}}`; **Display name** sử dụng Grafana field variables phù hợp với panel/dataframe. Tên tùy chọn và khả năng nội suy cần được kiểm tra trong phiên bản Grafana hiện dùng.

### 15.1. Nếu có hai regions, không đặt cả hai là checkout

Kết quả raw đã aggregate:
- `service="checkout",region="ap"`
- `service="checkout",region="eu"`

Nếu alias chỉ `{{service}}`, hai series đều được đặt “checkout”. Điều này tạo **legend collision**: tooltip/legend khó phân biệt và có thể dẫn đến kết luận sai.

Hai giải pháp:
- Nếu không cần region: thay query thành `sum by(service)` và chỉ vẽ một đường checkout.
- Nếu cần region: giữ `sum by(service,region)` và alias `{{service}} · {{region}}`.

Cần xác minh **một legend entry trỏ đến đúng một series cần phân biệt**. Alias ngắn nhưng không duy nhất vẫn là lỗi thiết kế.

## 16. Legend mode, vị trí và calculations

Time series và một số visualizations của Grafana có thể cung cấp:
- Bật/tắt legend.
- Chế độ **List** hoặc **Table**.
- Vị trí dưới panel hoặc bên phải.
- Calculations như `Last`, `Last non-null`, `Min`, `Max`, `Mean`, `Total`.
- Sắp xếp theo tên series hoặc calculation khi UI hỗ trợ.

Một quy tắc thực hành:

| Số series và mục tiêu | Legend |
| --- | --- |
| Một đường, panel title đã nói rõ | Có thể ẩn legend |
| 2–5 đường, nhãn ngắn | List ở dưới hoặc bên phải |
| 6–12 đường, cần so giá trị hiện tại | Table với Last/Max tùy trường hợp |
| Hàng chục nhóm cần thứ hạng | Chuyển Table/Bar chart thay vì kéo dài legend |
| Màn hình nhỏ | Giảm nhóm, label ngắn, thử placement |
| Nhiều series cần phân biệt | Đừng ẩn legend nếu không có nhãn/interaction khác thay thế |

Không có ngưỡng cứng. Một legend table 12 hàng có thể hợp trên màn hình rộng nhưng chiếm nhiều chiều cao khi dashboard xem trên laptop/mobile.

### 16.1. Calculations không đồng nghĩa nhau

- `Last`: giá trị ở cuối range theo dữ liệu/renderer. Phân biệt với Last non-null.
- `Max`: điểm cao nhất trong time range, không phải p95.
- `Mean`: trung bình các data points hiện có; chưa chắc là weighted mean theo request count.
- `Total`: tổng data points; nếu mỗi điểm là req/s thì tổng các điểm **không tự là số HTTP requests** mà còn phụ thuộc step/sampling/window.

Chọn 1–2 calculations thật có ích cho quyết định. Bật cả Min/Max/Mean/Total/Last trên hàng chục series chỉ chuyển clutter từ đồ thị sang legend.

### 16.2. Thứ tự trong legend

Thứ tự có thể làm người xem tìm outlier nhanh hơn. Ví dụ Table mode sort giảm dần theo Max nếu muốn tìm spikes, hoặc theo Last nếu muốn tìm service đang nóng. Tuy nhiên, **sort ở legend không tương đương Top N ở datasource**. Một legend đã được sort vẫn có thể chứa hàng trăm entries; query backend không tự giảm chỉ vì sort.

## 17. Ẩn legend hoặc field không phải cách giảm cardinality

Có sự khác nhau giữa:
1. Không hiển thị phần legend.
2. Không render một hoặc vài series.
3. Không truy vấn những series không cần thiết.
4. Không ingest những high-cardinality labels tại nguồn.

Các thao tác 1–2 chủ yếu liên quan giao diện; thao tác 3 liên quan query; thao tác 4 cần thay đổi instrumentation/pipeline. Chúng không đồng nghĩa.

Ví dụ:
- Query trả 400 series.
- Người thiết kế dùng Override/Transformation để ẩn 390 series và giữ 10.
- Backend vẫn **có thể** đã phải đọc và trả 400 series trước khi Grafana xử lý, tùy cơ chế query/transform.
- Nếu thay PromQL bằng `sum by(service)` hoặc filter labels ngay tại source, số series đầu ra và dung lượng truyền có thể giảm.

Ưu tiên:
1. Chọn datasource/time range/environment/service đúng.
2. Tổng hợp/filter ở query đúng cấp độ.
3. Dùng Top N, biến hoặc recording rules khi có lý do.
4. Chuyển visualization nếu groups vẫn nhiều.
5. Sau cùng tinh chỉnh legend, overrides, tooltip.

Không dùng một toggle Hide để tuyên bố đã tối ưu Prometheus cardinality.

## 18. Chuyển visualization khi cần giữ nhiều nhóm

| Dữ liệu/câu hỏi | Visualization phù hợp | Lý do |
| --- | --- | --- |
| Xu hướng vài services | Time series | Dễ so đường theo thời gian |
| Top 20 routes tại một thời điểm | Bar chart hoặc Table | Xem thứ hạng dễ hơn 20 đường |
| 100 services × nhiều KPIs | Table có sort/filter | Giữ chi tiết mà không vẽ 100 đường |
| Phân phối latency theo buckets | Heatmap nếu metric/schema phù hợp | Thể hiện phân bố/thời gian |
| Mỗi service cần một trend riêng | Repeated panels/small multiples | Tránh overlap ở một chart |
| Một hoặc vài trạng thái tổng | Stat/Gauge | Nhấn kết quả chính |
| Nhiều log lines | Logs panel/Explore | Đọc sự kiện đúng loại dữ liệu |
| Một trace cụ thể | Tempo trace view | Xem spans/waterfall |

Không đưa raw categories tùy ý vào Heatmap rồi gọi đó là “latency distribution”. Heatmap có ý nghĩa khi bins/buckets, unit và thời gian được định nghĩa phù hợp. Khi so tỷ lệ lỗi theo service, một Table với requests, errors và ratio có thể hữu ích hơn một biểu đồ nhiều đường.

## 19. Màu sắc, line style, tooltip và khả năng tiếp cận

Đừng trông chờ vào 30 màu khác nhau để phân biệt 30 services. Màu sẽ lặp hoặc khó đọc, đặc biệt với những người có khác biệt về thị giác màu.

Thực hành:
- Giữ màu nhất quán cho series quan trọng trên các panel nếu khả thi.
- Không chỉ mã hóa tình trạng Firing/Normal bằng màu; kèm nhãn, threshold, line style hoặc annotation.
- Dùng độ tương phản đủ trên light/dark theme.
- Tránh line quá mỏng hoặc fill quá mờ khiến outlier biến mất.
- Nếu muốn highlight một service critical, dùng Field override có chủ đích và đặt title rõ.
- Chỉ stacking khi **tổng của các nhóm có nghĩa**; không stack p95 latency hoặc error ratio như các phần của một tổng.
- Tooltip cần hiển thị tên series đủ phân biệt, unit đúng và timestamp.

Kiểm tra trên màn hình laptop và mobile nếu người trực dùng cả hai. Một panel đẹp ở ảnh desktop có thể bị legend chiếm hết không gian khi hiển thị trong dashboard nhiều cột.

## 20. Dashboard variables và lựa chọn All có thể làm nhóm tăng đột biến

Variables như `environment`, `service`, `region`, `instance` giúp tái sử dụng dashboard; nhưng nếu All đồng thời chọn nhiều dimensions, truy vấn có thể bùng nhóm.

Ví dụ theo service:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"${service:regex}",
    region=~"${region:regex}"
  }[$__rate_interval])
)
```

Khi thiết kế:
1. Có default phù hợp: service hoặc environment chính, không luôn All.
2. Bật multi-value chỉ khi có bài toán so sánh nhiều mục.
3. Kiểm tra regex formatter và query preview khi chọn nhiều giá trị/All.
4. Không để All vừa mở mọi service vừa giữ mỗi instance×route×status trên overview.
5. Đảm bảo panel title/description cho biết scope đang xem.
6. Thử query ở time range 15m, 6h và khi nhiều variables được chọn.
7. Không dùng variable filter như một lớp bảo mật; datasource/tenant permissions phải thực thi độc lập.

Một variable chọn 50 services không nhất thiết tạo 50 đường nếu query là `sum(...)`, nhưng một variable chỉ chọn một service vẫn có thể tạo hàng trăm đường nếu group tiếp theo instance×route.

## 21. Max data points, step và refresh không thay thế giới hạn series

Grafana Query options có thể có:
- `Max data points`.
- `Min interval` hoặc query step.
- `$__interval` / `$__rate_interval`.
- Dashboard auto-refresh.
- Relative time hoặc time shift.

Những tùy chọn này ảnh hưởng tới **số điểm theo thời gian, khoảng query và tần suất chạy**, không mặc định làm giảm **số danh tính series**.

```text
10 series × 2.000 points = 20.000 points
10 series ×   400 points =  4.000 points

400 series × 400 points  = 160.000 points
```

Giảm Max data points giúp tránh quá nhiều điểm vẽ, nhưng 400 legend names vẫn là 400 danh tính. Backend có thể vẫn đọc nhiều raw series trước khi aggregate. Tăng query timeout hoặc result limit không thay thế được thiết kế đúng.

Chú ý:
- Step quá lớn có thể che spikes ngắn.
- Rate window cần đủ samples/scrape interval.
- Refresh quá nhanh có thể query lại khi chưa có samples mới.
- Long time range + nhiều labels + nhiều panels làm chi phí tăng.
- Giới hạn truyền dữ liệu không giải quyết được nguồn high-cardinality tags.

Tối ưu cần cân bằng **số groups, số points, thời gian và chi phí query**, không chỉ một nút settings.

## 22. Đo trước và sau: bằng chứng thay vì cảm giác

Trước khi đổi panel, ghi:
- Mục đích/câu hỏi vận hành.
- Metric/datasource và filters.
- Số series/query results và legend entries.
- Khoảng thời gian, query step và số points.
- Query duration, response size, errors hoặc partial results nếu công cụ cung cấp.
- Có nhìn thấy service/region cần điều tra hay không.

Sau khi thay đổi:
- So **total RPS** trước/sau nếu panel vẫn đo cùng đại lượng.
- So các outliers và các groups critical.
- Kiểm tra units và scope không đổi vô tình.
- Thử variables single/multi/All.
- Thử time range dài/ngắn và chiều rộng panel.
- Dùng Inspect → Data/Query Inspector hoặc tùy chọn tương đương.

Không nên tối ưu một panel từ 400 xuống 5 đường nếu 395 đường bị bỏ là nơi xảy ra lỗi. Hãy để Table, Alerts và drilldown tiếp cận được phần dữ liệu còn lại.

## 23. Case study: 7.200 tổ hợp được thay bằng bốn câu trả lời rõ ràng

Hệ thống giả định có 12 services, 5 regions, 15 routes, 4 status groups và 2 environments. Raw query có thể tạo tối đa 7.200 tổ hợp nếu mọi combination đều hiện diện.

**Vấn đề:** dashboard vẽ mọi tổ hợp; legend cuộn dài; màu lặp; người trực khó thấy checkout bị lỗi tại region cụ thể; chọn variable All làm query thêm nặng. Người thiết kế trước đó chỉ ẩn legend, không giảm groups.

### 23.1. Panel A — Production request rate by service

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Trong ví dụ có tối đa 12 đường theo service. Legend alias `{{service}}`. Đây là overview về traffic, không phải kết luận service đang khỏe.

### 23.2. Panel B — Production 5xx rate by service

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
```

Một service không phát sinh series 5xx có thể không hiện ở panel này. Không tự kết luận service đó có 0 lỗi nếu telemetry thiếu. Dùng panel tổng requests/availability để đối chiếu.

### 23.3. Panel C — Checkout Top 5 routes by RPS

```promql
topk(
  5,
  sum by (route) (
    rate(http_requests_total{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

Panel chỉ trả lời routes lớn theo traffic. Nếu cần route lỗi nhiều, có thể tạo Top N **theo error count** hoặc Table count/rate/error ratio riêng.

### 23.4. Panel D — Checkout 5xx ratio by region

```promql
100 *
sum by (region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by (region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
```

Giả sử có tối đa 5 regions. Nếu thiếu error numerator, series có thể rỗng; xem errors, requests và telemetry để phân biệt. Legend chỉ cần `{{region}}` vì service và environment đã rõ trong title.

### 23.5. Vì sao bố cục này tốt hơn?

- A trả lời traffic theo service.
- B phát hiện absolute 5xx rate theo service.
- C đưa người xem đến routes quan trọng của checkout.
- D khoanh vùng region bị ảnh hưởng.
- Mỗi panel có số nhóm gắn với câu hỏi và legend ngắn.
- Từ panel liên quan, người trực mở Table, Explore, Loki Logs hoặc Tempo trace.

Top N vẫn là bộ lọc có thể che long tail; vì vậy phải giữ panel totals/errors, cảnh báo và đường drilldown. Mục tiêu là **khả năng điều tra**, không phải chỉ số series nhỏ nhất.

## 24. Thực hành: giảm series nhưng không làm mất tín hiệu

Thực hiện trong Grafana sandbox hoặc dashboard bản sao có quyền sửa. Chỉ dùng datasource và dữ liệu được phép xem.

### Bước 1 — Xác minh schema thật

Mở Explore, chọn Prometheus. Xem metric request counter và labels thực tế. Với Spring Boot/Micrometer, tên có thể là `http_server_requests_seconds_count` chứ không phải `http_requests_total`. Ghi chính xác tên labels service/environment/route/instance/status.

### Bước 2 — Đo baseline raw query

```promql
rate(http_requests_total{environment="prod"}[5m])
```

Ghi số series, số legend entries, query duration/time range và mức dễ đọc. Không chạy quá dài nếu raw series rất nhiều.

### Bước 3 — Aggregate theo service

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

So số groups trước/sau. Tại timestamp tương đương, tổng các service rates nên phù hợp total rate cùng scope nếu không mất/đếm trùng observations.

### Bước 4 — Thêm đúng dimension phục vụ câu hỏi

```promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
```

Đánh giá số nhóm đã tăng có hợp lý với nhu cầu so region không. Nếu chỉ cần region, dùng `sum by(region)` là đủ.

### Bước 5 — Thử Top N và time range

Chạy Top 5 routes của checkout theo RPS. Đặt time range 15m rồi 6h. Quan sát tổng số legend entries; giải thích vì sao chúng có thể vượt 5 do membership thay đổi ở từng bước.

### Bước 6 — So với total và Other

Dùng cùng metric/filters/window để tính tổng Top 5 và total. Nếu tạo Other, xác nhận residual không âm do lỗi logic và hiểu Other là các routes ngoài Top 5 **tại mỗi thời điểm**.

### Bước 7 — Sửa legend

Đặt panel title `Checkout · RPS by region`. Nếu output là region, alias `{{region}}`; nếu output service+region, alias `{{service}} · {{region}}`. Kiểm tra collision và ví dụ tên quá dài.

### Bước 8 — Thử Legend List/Table

So Legend List/Table, vị trí Bottom/Right, Last/Max calculations. Chọn 1–2 calculations thực sự hữu ích. Nếu legend chiếm phần lớn chiều cao, giảm groups hoặc đổi visualization.

### Bước 9 — Thử Table và Bar chart

Với nhiều routes, chuyển sang Table hoặc Bar chart, sort theo RPS, errors hoặc error ratio. Kiểm tra denominator và status. Giải thích vì sao ranking dạng bảng dễ đọc hơn 40 đường trong một panel.

### Bước 10 — Test variables và màn hình nhỏ

Chọn một service, nhiều services rồi All. Chọn 15m rồi 6h. So series/legend entries, query duration và diện tích chiếm bởi legend. Không nhầm việc giảm Max data points là giảm số labels.

### Bước 11 — Kết nối logs/traces

Từ service có 5xx tăng, mở Loki Logs theo service/time; ghi rõ count/rate ở Loki là **log lines**, không tự bằng requests. Nếu log có trace ID, mở một trace Tempo để xem dependency spans. Không vẽ một đường cho mỗi trace ID.

### Bước 12 — Save và verify

Save dashboard theo quyền. Nếu provisioning/Git quản lý, cập nhật nguồn đúng quy trình hoặc làm trên bản sao. Reload và xác minh query, labels, units, titles, legend, links và variables; thử nhờ một người khác nhận diện service bất thường mà không giải thích trước.

## 25. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Vẽ raw counter theo mọi labels | Hàng trăm/nghìn series | Aggregate `sum by` theo dimension cần |
| Giữ instance×route×status trong overview | Legend quá tải | Tách overview và detail |
| Chọn Top N theo traffic để tìm lỗi | Che low-volume high-error | Có panel absolute errors/ratio/denominator |
| Nghĩ `topk(5)` range chỉ tạo 5 legend names | Thành viên đổi từng bước | Cố định ứng viên hoặc ghi rõ Top N động |
| Chỉ ẩn legend | Đường vẫn không nhận diện được | Giảm groups hoặc có nhãn thay thế |
| Ẩn fields rồi nghĩ backend nhẹ hơn | Query vẫn có thể đắt | Tổng hợp/filter tại datasource |
| Alias chỉ `service` khi group theo region | Nhiều đường trùng tên | Aggregate hoặc thêm region vào alias |
| Để full label set trong legend | Text quá dài | Giữ dimensions phân biệt |
| Legend có quá nhiều calculations | Không gian bị lấn | Giữ Last/Max có ý nghĩa |
| Lấy trung bình p95 nhiều instances | Latency service sai | Aggregate buckets trước quantile |
| Đếm Loki log lines như requests | Grain sai | Dùng HTTP metric hoặc ghi log lines |
| Đưa trace ID vào metric label | Cardinality rất cao | Chỉ dùng trace ID để drilldown |
| Giảm Max data points thay số series | Legend vẫn quá nhiều | Giảm group count ở query |
| Chỉ dùng màu cho nhiều series | Khó tiếp cận | Legend/line style/tooltip và ít nhóm |
| Chọn All khiến query quá rộng | Query chậm, legend rối | Default hợp lý, filters và drilldown |
| Other khác filter/window so với Top N | Total không khớp | Dùng cùng metric, scope và units |
| Group quá ít che lỗi theo region | Mất phân vùng | Cho phép drilldown đúng dimension |
| Không so total trước/sau | Có thể bỏ tín hiệu | Đối chiếu numbers và alerts |

## 26. Checklist trước khi phát hành dashboard

- [ ] Panel trả lời được **một câu hỏi vận hành rõ ràng**.
- [ ] Tôi phân biệt raw series, series sau query, legend entries và points.
- [ ] Tôi biết labels nào làm tăng cardinality tại nguồn.
- [ ] Query aggregate ở cấp độ phù hợp; mỗi label trong `by` có lý do.
- [ ] Counter dùng `rate/increase` đúng trước khi tổng hợp.
- [ ] Error ratio có numerator/denominator cùng scope; không average ratios.
- [ ] P95 histogram được tính sau khi aggregate buckets với `le`.
- [ ] Tôi không trộn nhiều đại lượng khác đơn vị vào cùng một trục.
- [ ] Top N ghi rõ N, đại lượng xếp hạng và time range.
- [ ] Tôi hiểu `topk` range có thể tạo hơn N legend entries.
- [ ] Tôi không bỏ mặc groups critical có traffic thấp.
- [ ] Other nếu có dùng cùng scope/window/unit và có giải thích dynamic membership.
- [ ] Legend ngắn, không lặp metadata chung, không có tên trùng.
- [ ] Legend calculations chỉ gồm 1–2 thông tin hữu ích.
- [ ] Tôi không coi hide legend/field là giảm source cardinality.
- [ ] Đã kiểm tra màu sắc, line style, contrast và màn hình nhỏ.
- [ ] Dashboard variables multi/All không vô tình mở query ngoài mục tiêu.
- [ ] Tôi phân biệt giảm Max data points với giảm số series.
- [ ] Có Table, drilldown, Explore để tiếp cận các nhóm bị ẩn/tổng hợp.
- [ ] Loki log lines và Tempo traces không bị hiểu nhầm thành request count.
- [ ] Đã dùng Inspect/Query Inspector để đo trước/sau và đối chiếu totals.
- [ ] Dashboard Save/reload vẫn giữ query, alias, units và links đúng.

## 27. Câu hỏi tự đánh giá và đáp án định hướng

**Câu hỏi 1 — cardinality:** Có 12 services, 5 regions, 15 routes, 4 statuses và 2 environments. Tối đa bao nhiêu tổ hợp? Có chắc mọi tổ hợp đều tạo series không?

**Câu hỏi 2 — aggregation:** Vì sao `sum by(service)(rate(http_requests_total[5m]))` thường tốt hơn raw `rate(http_requests_total[5m])` cho overview?

**Câu hỏi 3 — Top N:** Vì sao `topk(5, ...)` trong range query có thể tạo hơn 5 tên trong legend?

**Câu hỏi 4 — backend:** Tắt legend hoặc ẩn field có chắc giảm số series Prometheus lưu hoặc dữ liệu query không?

**Câu hỏi 5 — alias:** Query group theo `service,region` nhưng alias chỉ `{{service}}`. Vấn đề gì xảy ra và sửa thế nào?

**Câu hỏi 6 — errors:** Vì sao Top 5 routes theo RPS không thay thế Top 5 theo error ratio hoặc error count?

**Câu hỏi 7 — histogram:** Vì sao cần `sum by(le,service)(rate(bucket[5m]))` trước `histogram_quantile` để tính p95 service?

**Câu hỏi 8 — visualization:** Có 100 services và cần so requests, errors, p95. Một Line chart 100 đường hay Table sẽ phù hợp hơn?

**Câu hỏi 9 — resolution:** Giảm Max data points từ 2.000 xuống 300 nhưng vẫn có 400 legend entries. Bạn đã giảm gì và chưa giải quyết gì?

### 27.1. Đáp án định hướng

1. Tối đa **7.200 tổ hợp**, nhưng thực tế nhiều kết hợp không có observations, số series tồn tại có thể ít hơn hoặc nhiều hơn nếu còn dimensions khác.
2. Query tổng hợp loại dimensions dư thừa, tạo một nhóm/service và giúp trả lời câu hỏi service-level.
3. `topk` chọn 5 ở **mỗi timestamp**; thành viên biến đổi nên hợp danh sách trên toàn range có thể hơn 5.
4. Không. Ẩn legend/field chủ yếu là quyết định giao diện; source cardinality và backend query có thể không đổi.
5. Các regions của cùng service có tên giống nhau. Hoặc aggregate `sum by(service)`, hoặc giữ region và alias `{{service}} · {{region}}`.
6. Route ít traffic vẫn có thể high error ratio; cần xem absolute count, denominator và tỷ lệ lỗi, không chỉ traffic.
7. Bucket counters được aggregate để biểu diễn phân phối toàn service; trung bình p95 từng instance không phải p95 chung.
8. Table có sort/filter dễ trình bày nhiều rows/KPIs; mở service cụ thể để xem trend hoặc small multiples. Một chart 100 đường quá khó phân biệt.
9. Bạn giảm **độ phân giải số points theo thời gian**, chưa giảm **số danh tính series**; cần aggregate, filter, Top N có ý nghĩa hoặc đổi visualization.

**Ghi nhớ:** **giới hạn số chuỗi, số nhóm và thông tin trong chú giải là quyết định về ngữ nghĩa dữ liệu trước khi là quyết định thẩm mỹ**. Bắt đầu từ câu hỏi vận hành, tổng hợp đúng cấp độ tại datasource, dùng Top N với giới hạn được hiểu rõ, giữ legend ngắn nhưng duy nhất và tạo drilldown cho chi tiết còn lại. Dashboard tốt giúp người trực nhanh chóng nhìn ra bất thường rồi tới đúng bằng chứng, không phải dashboard vẽ được nhiều đường nhất.


