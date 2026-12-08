# Lần theo dữ liệu từ phản hồi nguồn đến từng bước biến đổi

## 1. Mục tiêu: tìm chính xác bước làm thay đổi dữ liệu

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống. Trong chương **Chẩn đoán và kiểm thử**, bài này hướng dẫn lần theo dữ liệu từ phản hồi datasource đến từng bước biến đổi và cuối cùng là panel.

Một panel có thể hiển thị sai dù query không báo lỗi:
- Prometheus trả 12 series, nhưng Time series chỉ vẽ 8 đường.
- SQL trả 100 rows, nhưng sau Join chỉ còn 73 rows.
- Loki trả log entries đúng, nhưng cột level biến mất sau Organize fields.
- Reduce làm mất timestamp, khiến người xem tưởng dữ liệu chỉ còn một điểm.
- Query Inspector cho thấy response đúng, nhưng Stat lại hiển thị giá trị khác do Reduce calculation hoặc field override.
- Table có cột route trùng lặp sau Labels to fields và Join by field.

Những triệu chứng này cần một phương pháp chẩn đoán theo **chuỗi dữ liệu**:
1. Query và request được gửi tới datasource.
2. Response thô datasource trả về.
3. Data frame Grafana tạo từ response.
4. Từng transformation theo thứ tự.
5. Field configuration và overrides.
6. Visualization nhận data frame cuối và render.

Sau bài học, bạn có thể phân biệt lỗi query/backend, lỗi chuyển đổi response, lỗi transformation và lỗi trình bày; đọc request/response/DataFrame JSON; kiểm tra input/output của từng transformation; xác định field name/type/labels/values; tìm lỗi do thứ tự Filter, Join, Reduce, Organize fields hoặc Calculate field; phân biệt unit formatter với phép tính; và lập bằng chứng trước/sau cho từng bước.

> **Phạm vi:** Tên tab, menu, DataFrame JSON và transformation options thay đổi theo Grafana version/datasource plugin. Các query, metric và bảng dữ liệu trong bài là ví dụ; hãy thay bằng schema thực tế đã xác minh.

## 2. Mô hình pipeline từ nguồn đến panel

Một panel Grafana kết hợp query datasource với visualization. Trong panel, Grafana có thể áp dụng transformations để xử lý kết quả query trước khi chuyển cho visualization; sau đó field options/overrides định dạng dữ liệu để hiển thị.

```mermaid
flowchart TD
    A["Panel query editor"] --> B["Datasource request"]
    B --> C["Backend executes query"]
    C --> D["Raw response"]
    D --> E["Datasource plugin maps response to DataFrames"]
    E --> F["Transformation 1"]
    F --> G["Transformation 2"]
    G --> H["Transformation N"]
    H --> I["Field config and overrides"]
    I --> J["Visualization renderer"]
    J --> K["Chart / Table / Stat / Logs / Trace"]
```

| Lớp | Nội dung | Công cụ kiểm tra |
| --- | --- | --- |
| Query | PromQL, LogQL, TraceQL, SQL, variables, range, step | Query editor, Query tab |
| Datasource/backend | Request, execution, response, errors | Query Inspector, datasource logs/metrics nếu có quyền |
| Data frame | Fields, types, labels, values, metadata | Query Inspector JSON/Data, Inspect Data |
| Transformations | Join, Reduce, Filter, Organize, Calculate... | Transformation editor, input/output debug |
| Field config | Unit, decimals, display name, thresholds, overrides | Standard options, Field overrides |
| Visualization | Trục, legend, cell, row, series và rendering | Panel preview, Table view, browser performance |

**Nguyên tắc:** tìm bước đầu tiên mà output khác expected input. Nếu response đã sai, sửa transformation phía sau chỉ che triệu chứng. Nếu response đúng và một transformation làm sai, không cần sửa query backend.

## 3. DataFrame: cấu trúc dữ liệu Grafana dùng để trình bày

Grafana chuyển kết quả query thành một hoặc nhiều **data frames**. Có thể hình dung một frame như một bảng có schema:
- **Name:** tên frame hoặc query/ref ID liên quan.
- **Fields:** các cột dữ liệu.
- **Field name:** tên cột/series.
- **Field type:** time, number, string, boolean hoặc loại phù hợp.
- **Labels:** metadata gắn với field/series, ví dụ service/route/instance.
- **Values:** các giá trị theo hàng hoặc điểm thời gian.
- **Field config:** unit, display name, decimals và thuộc tính trình bày.
- **Frame metadata:** thông tin bổ sung tùy datasource.

Ví dụ data frame dạng Table:

| Time | route | Value |
| --- | --- | ---: |
| 10:00:00 | /checkout | 12 |
| 10:00:00 | /payments | 4 |
| 10:00:00 | /orders | 7 |

Data frame Time series có thể biểu diễn một field Time và nhiều numeric fields, hoặc nhiều frames riêng cho từng series. Cách tổ chức chính xác tùy plugin và query result.

### 3.1. Labels và fields không phải lúc nào cũng là một

Trong Prometheus, một series được nhận diện bởi metric name và label set. Datasource có thể biểu diễn labels như metadata của numeric field hoặc chuyển chúng thành columns trong Table format.

Ví dụ:
- Label `service="checkout"` mô tả series.
- Field `Value` chứa sample values.
- Field `Time` chứa timestamps.
- Khi dùng Labels to fields, label có thể trở thành một column trong frame.

Đừng giả định label luôn là column. Hãy mở DataFrame JSON hoặc Inspect Data để xem plugin đã ánh xạ response thế nào.

### 3.2. Một query có thể trả nhiều frames

Một panel có thể chạy query A, B và C. Mỗi query có thể trả một frame, nhiều frames, frame rỗng, error hoặc frame với schema khác query còn lại. Trước khi Join, kiểm tra mỗi query có key chung, type tương thích và grain tương đương hay không.

## 4. Phân loại triệu chứng theo pipeline

| Triệu chứng | Lớp nên kiểm tra đầu tiên |
| --- | --- |
| Query báo timeout hoặc syntax error | Query/backend |
| Query trả 0 series | Variables, selector, time range, tenant/permissions |
| Query trả đúng series nhưng thiếu labels | Datasource response mapping hoặc query format |
| Data tab có rows nhưng panel trống | Data shape, field types, visualization compatibility |
| Data trước transform đúng, sau transform mất rows | Transformation order/Join/filter |
| Raw value đúng nhưng hiển thị sai đơn vị | Field config/override |
| Chỉ một field bị đổi tên/ẩn | Field override hoặc Organize fields |
| Table đúng nhưng chart không vẽ | Field type, Time field, visualization requirements |
| Query Inspector response nhỏ nhưng panel chậm | Transform/render/browser hoặc datasource processing |
| Explore đúng nhưng dashboard sai | Variables, panel override, transformations, permissions/context |

Không bắt đầu bằng cách thêm nhiều transformation mới. Trước tiên hãy ghi lại expected schema và so với output thật.
## 5. Bước 1 — kiểm tra query và request được gửi đi

Mở panel menu → Edit → Query inspector (tên có thể khác theo version). Trong Query tab, kiểm tra datasource UID/name; query/ref ID (A, B, C...); query expression cuối cùng sau khi interpolate variables; time range `from`/`to`; query type (Instant/Range/Both nếu datasource hỗ trợ); step/interval/min interval; query format; request parameters, errors và response status.

Ví dụ query Prometheus:

```promql
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

Nếu variable `$service` bị rỗng hoặc regex All value sai, query thực tế có thể không lọc đúng. Không chỉ nhìn expression trong editor; hãy xem query đã interpolate mà Grafana gửi đi.

### 5.1. So sánh cùng query trong Explore

1. Copy query expression cuối cùng.
2. Mở Explore với cùng datasource.
3. Dùng cùng absolute time range.
4. Dùng cùng query type/step nếu có.
5. Chạy query và xem kết quả.
6. Nếu Explore cũng sai, kiểm tra query/backend/permissions.
7. Nếu Explore đúng nhưng panel sai, chuyển sang data frame, transformations và field config.

Explore có thể có context khác dashboard: variables, panel time override, query options, datasource permissions hoặc tenant. Phải tái tạo các điều kiện liên quan trước khi kết luận.

## 6. Bước 2 — kiểm tra raw response và Query Inspector Stats

Query Inspector có thể giúp xem request/response, raw data và thống kê thực thi. Các tab/thông tin có thể gồm Query (request và response thô), Data (dữ liệu trả về), JSON (JSON response hoặc DataFrame JSON), Stats (query duration, processing time, số queries/rows/bytes tùy datasource/plugin) và Error (lỗi nếu query thất bại).

Trong Prometheus query editor, Query Inspector giúp xác nhận query đã được interpolate, time range/step và raw response. Stats giúp phân biệt query chậm và response lớn, nhưng không nhất thiết cho biết toàn bộ bytes backend đã scan trong storage.

### 6.1. Ba câu hỏi khi đọc Stats

1. **Query count:** panel có gửi nhiều request hơn dự kiến không?
2. **Duration:** request hoặc processing time có tăng đột biến không?
3. **Response size/rows:** datasource trả nhiều dữ liệu hơn panel cần không?

Ví dụ response 20 MB nhưng panel chỉ cần 4 cột: projection/filter nên đặt ở datasource nếu hỗ trợ. Response 50 KB nhưng query mất 20 giây: backend scan/aggregation có thể nặng. Query chạy 8 lần vì panel có nhiều ref IDs hoặc repeated panels: kiểm tra query layout/caching/refresh.

Không suy ra backend scan bytes từ response bytes. Một query có thể scan nhiều dữ liệu nhưng chỉ trả một aggregate nhỏ.

## 7. Bước 3 — kiểm tra DataFrame JSON và schema

Trong Query Inspector, chọn JSON/DataFrame JSON (tên option tùy phiên bản) để xem frame structure. Tìm số frames; frame nào thuộc query A/B; field names/types có đúng không; Time field có thực sự là time type; numeric value có bị chuyển thành string không; labels nằm trong field metadata hay thành columns; có field null/empty, duplicate keys hoặc duplicate timestamps không; có frame metadata báo preferred visualization/structure không.

Ví dụ schema mong đợi cho Table:

```json
{
  "schema": {
    "name": "A",
    "fields": [
      {"name": "route", "type": "string"},
      {"name": "requests_per_second", "type": "number"}
    ]
  },
  "data": {
    "values": [
      ["/checkout", "/payments"],
      [120, 45]
    ]
  }
}
```

Đây là ví dụ giản lược theo cấu trúc schema/data của DataFrame JSON, không phải response bắt buộc của mọi datasource. Schema thực có thể chứa typeInfo, config, labels, meta, length và các thuộc tính khác; values được lưu theo từng field (column), không phải từng row.

Nếu field Time được trả về dạng string, Time series panel có thể không nhận ra trục thời gian. Nếu numeric field là string "12.5", phép tính Reduce/threshold có thể không hoạt động như mong đợi.

## 8. Bước 4 — kiểm tra input/output từng transformation

Grafana áp dụng transformations theo **thứ tự hiển thị trong danh sách**. Output của một transformation trở thành input của transformation kế tiếp. Đổi thứ tự có thể đổi kết quả.

Khi debug:
1. Mở Edit panel → Transformations.
2. Chọn transformation cần kiểm tra.
3. Dùng biểu tượng debug/bug nếu phiên bản có để xem input và output.
4. Bật Table view để xem data shape cuối khi visualization khó vẽ.
5. Ghi số frames, fields và rows trước/sau.
6. Di chuyển transformation lên/xuống trong bản sao panel để kiểm tra giả thuyết.

### 8.1. Ví dụ pipeline đúng

Giả sử Query A trả số requests theo route, Query B trả số 5xx theo route. Muốn có bảng route, requests/s và errors/s:

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

Query B:

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service",
    status=~"5.."
  }[$__rate_interval])
)
```

Cả hai query nên dùng cùng environment/service/time range/rate window và trả một giá trị theo route tại cùng evaluation time nếu mục tiêu là bảng snapshot.

Một pipeline khả dĩ:
1. **Labels to fields** nếu route đang nằm trong labels thay vì cột.
2. **Organize fields** để giữ route và value, đặt tên rõ ràng.
3. **Join by field** trên route với join mode phù hợp.
4. **Organize fields** lần cuối để sắp xếp/đổi tên các cột.
5. **Sort by** errors/s giảm dần nếu bảng cần ưu tiên route có lỗi cao.

Join chỉ đúng nếu route là key duy nhất trong mỗi frame. Nếu một query còn nhiều rows theo timestamp/instance, phải aggregate hoặc thêm key trước khi join.

### 8.2. Ví dụ pipeline sai

Nếu áp **Reduce** lên từng query trước Join, dữ liệu có thể mất route/time dimension; nếu áp Filter fields để loại route trước Join, khóa join biến mất; nếu Join theo route nhưng mỗi route có nhiều timestamps, kết quả có thể nhân rows hoặc ghép sai.

Không có một thứ tự transformation tối ưu cho mọi panel. Thứ tự phải phục vụ grain và key của dữ liệu.

## 9. Các transformations thường gặp và cách kiểm tra

| Transformation | Mục đích | Lỗi cần phát hiện |
| --- | --- | --- |
| Organize fields | Đổi tên, ẩn, sắp xếp fields | Ẩn nhầm key hoặc field quan trọng |
| Filter fields by name | Giữ/bỏ field theo pattern | Regex loại mất cột do tên khác |
| Filter data by values | Lọc rows theo điều kiện | Điều kiện lọc loại cả rows hợp lệ |
| Reduce | Rút series thành một/một số giá trị | Mất time dimension hoặc chọn sai calculation |
| Labels to fields | Đưa labels thành columns | Sinh cột trùng hoặc frame rộng |
| Join by field | Kết hợp frames theo key | Key không duy nhất, join type làm rơi rows |
| Merge series/tables | Gộp các frames tương thích | Schema/labels khác nhau tạo field ngoài ý muốn |
| Add field from calculation | Tạo field tính toán | Sai operand, type hoặc unit |
| Sort by | Sắp xếp rows | Sort field sai hoặc sort trước khi aggregate |
| Limit | Giới hạn rows hiển thị | Cắt dữ liệu trước bước tính toán cần toàn bộ tập |
| Rename by regex | Đổi tên field | Regex match quá rộng hoặc gây trùng tên |

### 9.1. Reduce: chọn đúng calculation

Reduce có thể tạo một giá trị từ chuỗi thời gian:
- Last / Last not null: giá trị gần nhất.
- Mean: trung bình.
- Min/Max: cực trị.
- Sum: tổng các điểm (chỉ hợp lệ với semantics phù hợp).
- Count: số điểm.

Ví dụ CPU utilization thường cần Last hoặc Mean tùy câu hỏi; queue depth để phát hiện peak có thể cần Max; cumulative counter không nên Sum các sample raw theo cách tạo tổng vô nghĩa.

### 9.2. Join: kiểm tra cardinality

Trước khi Join, xác định key (route, service, timestamp...) có duy nhất không; kiểm tra kiểu dữ liệu key giữa frames có giống nhau không; đếm rows mỗi frame; kiểm tra null/duplicate keys; chọn join mode theo mục đích và hiểu rows nào có thể bị loại; so tổng trước/sau Join để phát hiện nhân rows hoặc mất dữ liệu.

Ví dụ Query A có 100 rows/route-time và Query B có 50 rows/route-time. Join chỉ theo route có thể tạo nhiều matches cho cùng route. Cần aggregate về một row/route hoặc join theo cả route và time nếu semantics yêu cầu.

## 10. Bước 5 — phân biệt transformation với field configuration

Sau transformations, Grafana còn áp dụng field configuration:
- Standard options: Unit, Decimals, Min/Max, Display name.
- Field overrides: áp dụng cấu hình cho field được match.
- Thresholds: ngưỡng màu/giá trị.
- Value mappings: chuyển giá trị thành nhãn.
- Color/display options: cách trình bày field.

Một field raw value 0.25 có thể được format thành 250 ms nếu unit seconds được hiểu đúng và formatter hỗ trợ prefix. Nhưng field configuration không nhất thiết thay đổi giá trị query gốc.

Phân biệt:
- **Query calculation:** thay đổi giá trị được backend tính.
- **Transformation calculation:** thay đổi/tạo field trong pipeline frame.
- **Unit formatter:** thay đổi cách giá trị được trình bày.
- **Display name:** thay đổi nhãn, không thay đổi giá trị.
- **Threshold/value mapping:** đổi màu hoặc nhãn hiển thị theo giá trị, không tự sửa nguồn.

### 10.1. Kiểm tra raw data và formatted data

Trong Panel Inspector/Query Inspector, chọn Data và kiểm tra tùy chọn hiển thị formatted data nếu có. So sánh raw query result, sau transformations, sau field options/overrides và giá trị cuối panel hiển thị.

Nếu raw là 0.25, transformed vẫn là 0.25, formatted là 250 ms, đó có thể chỉ là unit formatting đúng. Nếu transformed thành 250 rồi formatted thành 250 s, phép nhân và unit đang không nhất quán.

## 11. Bước 6 — xác minh visualization nhận đúng data shape

| Visualization | Data shape thường cần | Dấu hiệu sai |
| --- | --- | --- |
| Time series | Time field + numeric values | Không có trục thời gian, series biến mất |
| Stat | Một hoặc một số numeric fields sau calculation | Hiển thị nhiều Stat ngoài ý muốn |
| Table | Fields có kiểu phù hợp và rows | Cột trùng, value thành string |
| Heatmap | Histogram/bucket data theo time hoặc data format tương thích | Một đường đơn, trục bucket sai |
| Logs | Log time, line và metadata phù hợp | Mất line hoặc labels |
| Trace | Trace/span structure được datasource hỗ trợ | Trace tree không hiện hoặc span fields sai |

Nếu data shape cuối đúng nhưng visualization vẫn sai, kiểm tra visualization type, field selection, X/Y axis mapping, series/legend options, unit/overrides, null handling, panel width/height và rendering. Dùng browser console/performance nếu có dấu hiệu client-side issue.

## 12. Quy trình điều tra bằng Panel Inspector

Tên menu có thể khác giữa các phiên bản. Với panel có query data:
1. Mở panel menu → **Inspect**.
2. Xem **Data** để đọc fields/rows/series.
3. Xem **Stats** để xem số liệu query/processing mà plugin cung cấp.
4. Xem **Query** để kiểm tra request.
5. Xem **JSON** để xem panel/frame structure.
6. Nếu có nhiều queries, chọn result set/ref ID cần kiểm tra.
7. So dữ liệu trước/sau transformation nếu tùy chọn hỗ trợ.
8. Download CSV chỉ khi cần đối chiếu offline và được phép.

Panel Inspector có thể cho phép tải dữ liệu CSV bao gồm transformations; có tùy chọn xem dữ liệu trước khi field options/overrides được áp dụng. Không phải mọi panel/dashboard list đều có raw data để inspect.

### 12.1. Query Inspector trong Explore

Trong Explore:
1. Chạy query.
2. Mở Query inspector.
3. Xem Stats, Query, JSON, Data và Error nếu có.
4. Kiểm tra raw request/response và DataFrame JSON.
5. Dùng CSV/TXT/JSON export khi cần đối chiếu và có quyền.

Explore inspector hữu ích để xác minh datasource query độc lập với transformations của dashboard panel. Nếu dashboard có transformation, quay lại Panel Inspector để kiểm tra pipeline panel.
## 13. Prometheus: lần theo query từ PromQL tới series

Ví dụ query range:

```promql
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment"
  }[$__rate_interval])
)
```

Kiểm tra query type Range hay Instant/Both; Format Time series hay Table; `$environment` đã được interpolate đúng; Step/min step có làm thay đổi số points; labels còn lại sau `sum by (service)` đúng như mong muốn; số series có khớp số service đang hoạt động không; raw values có phải requests/second không.

Nếu dự kiến 4 services nhưng response có 1 series, xem query có `sum` mà không có `by` hay không. Nếu response có 200 series, xem labels nào chưa được aggregate. Nếu panel chỉ hiện 1 value, kiểm tra Instant query hoặc Reduce.

### 13.1. Query A/B và join

Ví dụ Query A tổng requests/s theo service và Query B errors/s theo service. Kiểm tra cả hai có cùng labels, evaluation time và query type trước khi Join. Nếu A có service checkout nhưng B không có series lỗi, quyết định join mode có thể làm row checkout biến mất; nếu cần giữ service có traffic và error rate zero, phải thiết kế query/merge/fallback có chủ đích và vẫn phân biệt missing telemetry.

## 14. Loki: phân biệt LogQL pipeline với Grafana transformations

Loki query có thể chọn streams qua label selector, lọc line, parse JSON/logfmt, trích xuất fields, tạo metric query bằng rate/count_over_time và format line/đổi cấu trúc output theo query language.

Ví dụ:

```logql
{environment="prod", service_name="checkout"}
  |= "timeout"
  | json
  | level="error"
```

Các bước `| json` và `| level="error"` là **LogQL pipeline stages** thực hiện trong truy vấn Loki. Chúng khác với Grafana transformation như Organize fields/Filter data by values sau khi datasource trả response.

Khi field level mất:
1. Xem LogQL response có parse/extract level không.
2. Mở Query Inspector Data/JSON.
3. Xem field level nằm trong labels, extracted fields hay log line.
4. Xem transformations có Filter/Organize làm ẩn field không.
5. Kiểm tra Logs visualization đang hiển thị metadata/labels nào.

### 14.1. Log result và metric result khác data shape

Log query trả entries có timestamp, line và labels/metadata. Metric query như:

```logql
sum by (service_name) (
  rate({environment="prod"} |= "timeout" [5m])
)
```

trả time series số log lines/second. Không dùng Logs visualization để hiển thị metric series như thể đó là raw log entries. Chọn visualization đúng loại output.

## 15. Tempo: trace structure và các bước biến đổi

Tempo trả trace data với spans và quan hệ parent/child. Query có thể là Search hoặc TraceQL tùy phiên bản/plugin:

```traceql
{ resource.service.name = "checkout" && duration > 200ms }
```

Khi trace không hiện đúng:
- Xác minh query có trả trace IDs.
- Kiểm tra time range và tenant.
- Kiểm tra result limit/sampling/retention.
- Xem trace JSON hoặc inspector nếu có.
- Phân biệt trace-level attributes với span-level attributes.
- Kiểm tra parent span ID và child span relationships.
- Tránh flatten/join toàn bộ span fields thành bảng lớn nếu mục tiêu là xem trace tree.

Tempo Explore/query inspector có thể cho biết query, stats và JSON/raw results tùy version. Giữ trace data ở cấu trúc mà visualization hỗ trợ; chỉ tạo Table khi cần báo cáo một số thuộc tính spans.

## 16. SQL: từ result set tới Table panel

Ví dụ query SQL trả một hàng mỗi service:

```sql
SELECT
  service,
  COUNT(*) AS request_count,
  SUM(CASE WHEN status BETWEEN 500 AND 599 THEN 1 ELSE 0 END) AS error_count
FROM request_events
WHERE $__timeFilter(event_time)
GROUP BY service
ORDER BY error_count DESC;
```

Kiểm tra Query Inspector cho thấy SQL đã interpolate macro chưa; response có đúng một row/service không; request_count/error_count là numeric hay string; event_time có timezone semantics đúng; Join có làm duplicate service rows không; Table sort theo raw numeric error_count, không theo string lexicographic.

Nếu kết quả trả 100, 20, 3 dưới dạng string, sort có thể cho thứ tự chữ thay vì số. Kiểm tra driver/plugin schema và cast ở SQL nếu cần. Đừng chỉ đổi Display name.

## 17. Ví dụ đầy đủ: tìm bước làm mất route

Mục tiêu: Table cần hiển thị route, request rate và 5xx rate.

| route | requests/s | errors/s |
| --- | ---: | ---: |
| /checkout | 120 | 1.2 |
| /payments | 45 | 3.5 |
| /orders | 70 | 0.2 |

Giả sử Query A trả 3 route, Query B trả 2 route có 5xx. Join theo route cần giữ cả route không có lỗi. Một transformation Filter fields by name vô tình bỏ field route.

Quy trình:
1. Inspect Query A: xác nhận 3 routes.
2. Inspect Query B: xác nhận 2 routes.
3. Inspect sau Labels to fields: xác nhận route đã thành column.
4. Inspect sau Organize fields: xác nhận route vẫn còn.
5. Inspect sau Join: kiểm tra join mode có giữ route chỉ có ở A không.
6. Inspect sau Filter fields: nếu route biến mất ở đây, đã tìm ra bước lỗi.
7. Sửa field filter/transform order.
8. Xác nhận output có 3 rows, route /orders có error rate zero hoặc missing theo semantics query đã chọn.

Đừng mặc định route không có row trong Query B nghĩa là errors/s bằng zero nếu scrape/query có thể thiếu dữ liệu. Cần positive control và metric completeness.

## 18. Kiểm thử có kiểm soát: baseline và từng bước

Một debug report có thể ghi bảng sau:

| Stage | Frames | Rows | Fields | Ví dụ expected |
| --- | ---: | ---: | ---: | --- |
| Query A response | 1 | 3 | 2 | route, requests/s |
| Query B response | 1 | 2 | 2 | route, errors/s |
| Labels to fields | 1 | 3 | 3 | Time/route/Value hoặc schema tương đương |
| Join by route | 1 | 3 | 3 | giữ 3 routes theo join mode |
| Organize fields | 1 | 3 | 3 | route, requests/s, errors/s |
| Final panel | 1 | 3 | 3 | Table render đúng |

Các số là ví dụ minh họa; data frame thực tế có thể có nhiều frames/fields hơn.

Quy tắc thử:
1. Lưu query gốc và output ban đầu.
2. Chỉ thay một transformation mỗi lần.
3. Ghi input/output row count, field names/types.
4. Kiểm tra totals trước/sau nếu phép biến đổi phải bảo toàn tổng.
5. Kiểm tra unique key và duplicate rows sau Join.
6. Kiểm tra nulls/No data.
7. Revert thử nghiệm nếu không cải thiện.
8. Lặp lại cùng time range/variables để so sánh có ý nghĩa.

## 19. Case study: dashboard có response đúng nhưng panel sai

### 19.1. Triệu chứng

Một dashboard Checkout có hai query: A là request rate theo route, trả 12 routes; B là 5xx rate theo route, trả 8 routes; Table chỉ còn 5 rows và cột route bị mất; Query Inspector response của A/B vẫn có dữ liệu mong đợi. Người trực nghĩ Prometheus thiếu metrics.

### 19.2. Điều tra

| Stage | Kết quả giả định | Kết luận |
| --- | --- | --- |
| Query A raw | 12 routes | Source A đúng |
| Query B raw | 8 routes | Chỉ routes có lỗi xuất hiện |
| Labels to fields | Route column có mặt | Chuyển label thành field thành công |
| Join by route | 8 rows | Join mode chỉ giữ keys giao nhau |
| Filter data by values | 5 rows | Điều kiện lọc loại thêm 3 rows |
| Organize fields | Route bị ẩn | Cấu hình field loại route khỏi bảng |
| Final Table | 5 rows, không có route | Lỗi nằm ở join mode và Organize fields |

### 19.3. Sửa và kiểm chứng

- Chọn join mode giữ toàn bộ routes từ Query A nếu mục tiêu là liệt kê mọi route có traffic.
- Nếu cần errors/s bằng zero cho route không có series B, xử lý missing values có chủ đích và chỉ khi đã xác minh telemetry đầy đủ.
- Giữ field route trong Organize fields.
- Sort theo errors/s numeric.
- So tổng request rate trước/sau.
- So tổng 5xx rate trước/sau trong cùng scope.
- Kiểm tra một route chỉ có ở A và một route có ở cả A/B.
- Ghi rõ row count và query result trong incident note.

Kết luận: query/backend đúng; Join làm rơi các route chỉ có ở Query A, Filter data by values loại thêm rows, và Organize fields ẩn route. Sửa đúng ba bước pipeline khôi phục bảng mà không thay PromQL.

## 20. Hiệu năng: xác định chi phí thuộc query, transform hay render

Một panel chậm có thể do backend query execution, response payload lớn, datasource plugin mapping/decoding, nhiều transformations hoặc Join phức tạp, nhiều fields/rows/series, browser render/virtualization, auto-refresh và concurrent users.

Dùng evidence:
- Query Inspector Stats: request timing, response size/rows nếu datasource cung cấp.
- Query tab: số request và query expression.
- DataFrame JSON: schema/frames.
- Transformation input/output: số rows/fields sau từng bước.
- Browser Performance/Network: transfer và render khi cần, tuân thủ chính sách không chia sẻ credentials.

Không kết luận backend nhanh chỉ vì transformation giảm còn 10 rows. Response có thể đã tải 100.000 rows vào Grafana. Không kết luận response nhỏ đồng nghĩa backend scan nhỏ.

### 20.1. Chuyển xử lý về datasource khi phù hợp

Nếu transformation chỉ filter rows, aggregate hoặc chọn columns:
- Ưu tiên WHERE, GROUP BY, projection và LIMIT ở SQL khi semantics đúng.
- Ưu tiên PromQL aggregation/filter để giảm series.
- Ưu tiên LogQL selector và pipeline stages để thu hẹp log streams.
- Ưu tiên TraceQL filter/search scope trước khi lấy trace details.
- Giữ transformation cho định hình frame/format mà datasource không thực hiện thuận tiện.

Không chuyển phép tính lên datasource chỉ để nhanh hơn nếu làm thay đổi semantics, đơn vị hoặc khả năng drilldown.

## 21. Những sai lầm chẩn đoán thường gặp

- Chỉ xem panel cuối mà không xem response gốc.
- Đổi query khi lỗi thực tế nằm ở transformation.
- Thêm Reduce để che nhiều series không mong muốn.
- Join theo key không duy nhất.
- Filter fields trước khi Join và vô tình xóa key.
- Dùng Limit transformation sau khi response lớn đã được tải.
- Nhầm field config unit với phép nhân/chia dữ liệu.
- Dùng Display name để đổi nghĩa metric.
- Nhầm LogQL parsing stages với Grafana transformations.
- Flatten trace tree và mất quan hệ parent/child.
- So sánh hai query khác time range/variables.
- Dùng screenshot làm bằng chứng thay cho raw values/schema.
- Không kiểm tra query errors hoặc empty frames.
- Bỏ qua permission/tenant context khi Explore khác dashboard.

## 22. Checklist trước khi sửa hoặc phát hành panel

- [ ] Tôi đã ghi lại query/ref ID, datasource, variables và time range.
- [ ] Tôi đã xem query cuối cùng sau khi interpolate.
- [ ] Tôi biết query type/format/step.
- [ ] Tôi đã kiểm tra request/response trong Query Inspector.
- [ ] Tôi đã đọc raw data và DataFrame JSON khi cần.
- [ ] Tôi xác nhận field names, types, labels, values và metadata.
- [ ] Tôi biết có bao nhiêu frames, rows, fields và series.
- [ ] Tôi đã xác định transformation đầu tiên làm output sai.
- [ ] Tôi kiểm tra thứ tự transformations.
- [ ] Tôi kiểm tra Join keys có unique và cùng type.
- [ ] Tôi kiểm tra Reduce calculation phù hợp metric semantics.
- [ ] Tôi giữ fields cần thiết trước/sau Organize fields.
- [ ] Tôi phân biệt Filter/Limit ở datasource với transformation phía Grafana.
- [ ] Tôi so raw, transformed và formatted values.
- [ ] Tôi kiểm tra field config, overrides, units và thresholds.
- [ ] Tôi xác nhận visualization nhận đúng data shape.
- [ ] Tôi dùng Table view/Inspect Data để debug panel khó render.
- [ ] Tôi kiểm tra No data, nulls, duplicate keys và empty frames.
- [ ] Tôi so totals trước/sau các phép biến đổi cần bảo toàn dữ liệu.
- [ ] Tôi đã test với cùng time range và variable selections.
- [ ] Tôi đã kiểm tra query duration/response size và browser render khi panel chậm.
- [ ] Tôi giữ data links/drilldown sang Explore, Loki và Tempo.
- [ ] Tôi xác minh Viewer permissions và tenant context.
- [ ] Tôi ghi lại evidence và cách rollback.

## 23. Câu hỏi tự đánh giá và đáp án định hướng

**Câu hỏi 1 — pipeline:** Kể tên các bước chính từ query editor tới visualization renderer. Ở đâu có thể làm thay đổi dữ liệu?

**Câu hỏi 2 — DataFrame:** Field name, field type, labels và values có vai trò gì?

**Câu hỏi 3 — Query Inspector:** Query tab, Data/JSON và Stats giúp trả lời những câu hỏi khác nhau nào?

**Câu hỏi 4 — transformation order:** Vì sao Filter fields by name trước Join có thể làm Join thất bại?

**Câu hỏi 5 — Reduce:** Vì sao Reduce trước Join có thể làm mất route/time key?

**Câu hỏi 6 — Join:** Query A có 100 rows/route-time và Query B có 50 rows/route-time. Join chỉ theo route có thể gây ra điều gì?

**Câu hỏi 7 — field config:** Unit formatter và Display name có thay đổi raw value không?

**Câu hỏi 8 — Prometheus:** Vì sao query trả 12 series nhưng Stat chỉ hiển thị một số?

**Câu hỏi 9 — Loki:** `| json` trong LogQL khác Organize fields trong Grafana như thế nào?

**Câu hỏi 10 — Tempo:** Vì sao không nên flatten trace tree thành bảng rộng nếu mục tiêu là xem quan hệ span?

**Câu hỏi 11 — hiệu năng:** Transformation Limit giữ 10 rows có chứng minh datasource chỉ gửi 10 rows không?

**Câu hỏi 12 — kiểm thử:** Bằng chứng nào cho thấy một transformation cụ thể là bước đầu tiên làm sai dữ liệu?

### 23.1. Đáp án định hướng

1. Query → datasource request/backend → response → data frame → transformations theo thứ tự → field config/overrides → visualization/render. Query, datasource mapping, transformations và field config đều có thể ảnh hưởng kết quả hiển thị.
2. Name nhận diện field; type xác định cách xử lý; labels mô tả series; values là dữ liệu thực.
3. Query cho biết request/expression; Data/JSON cho biết raw result/frame; Stats cho biết thời gian/response metrics mà datasource cung cấp.
4. Vì key join bị loại khỏi frame trước khi Join chạy.
5. Reduce có thể gộp series thành một giá trị và xóa dimension route/time cần để ghép.
6. Nhiều matches cho một route, nhân rows hoặc ghép không duy nhất; cần aggregate hoặc join bằng key đầy đủ.
7. Không. Chúng thay cách trình bày/nhãn; phép tính hoặc transformation mới thay đổi giá trị.
8. Stat có thể dùng Instant/Reduce hoặc cấu hình chỉ hiển thị một field; kiểm tra query type, labels và value options.
9. `| json` parse/extract trong truy vấn Loki; Organize fields định hình data frame sau khi Grafana nhận response.
10. Flatten có thể làm mất cấu trúc parent/child và làm tăng số rows/fields, khó hiểu trace tree.
11. Không. Transformation thường chạy sau khi response đã về Grafana; cần kiểm tra raw response/Query Inspector.
12. Input của transformation trước đó đúng, output của transformation nghi vấn sai; debug view/Inspect Data và số rows/fields xác nhận thay đổi xuất hiện lần đầu tại bước đó.

## 24. Tài liệu Grafana chính thức

- [Panel overview](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-overview/) — quan hệ giữa query, transformations, formatting và visualization.
- [The panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/) — xem Data, Stats, Query, JSON và dữ liệu trước/sau field options.
- [Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/) — query editors, expressions và transformations trong panel.
- [Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/) — thứ tự transformations và debug input/output.
- [Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/) — query type, format và Query Inspector.
- [Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/) — Stats, Query, JSON, Data và Error tabs.
- [Loki query editor](https://grafana.com/docs/grafana/latest/datasources/loki/query-editor/) — Builder/Code modes và LogQL.
- [Tempo query editor](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/) — Search, TraceQL, Service Graph và inspector.

## 25. Tổng kết: tìm bước sai đầu tiên, không đoán từ hình cuối

Khi một panel hiển thị dữ liệu sai, hãy lần theo từng lớp:
- **Query:** expression, variables, time range, type, format và step.
- **Datasource:** request, backend execution, response và lỗi.
- **DataFrame:** frames, fields, types, labels, values và metadata.
- **Transformations:** input/output từng bước, thứ tự, key và cardinality.
- **Field config:** units, display names, overrides, thresholds và mappings.
- **Visualization:** data shape, axis, legend, rows, cells và rendering.

Dùng Query Inspector để xem request/response, Panel Inspector để xem dữ liệu panel và transformation, DataFrame JSON để hiểu schema, và debug input/output để xác định chính xác bước thay đổi dữ liệu.

**Ghi nhớ:** một panel là kết quả của cả một pipeline. Muốn sửa đúng, hãy xác định **bước đầu tiên mà dữ liệu không còn đúng với kỳ vọng**, ghi lại input/output tại bước đó, rồi chỉ sửa nguyên nhân đã được chứng minh. Khi làm được điều này, bạn sẽ phân biệt được lỗi query, lỗi ánh xạ datasource, lỗi transformation và lỗi trình bày mà không phải thử ngẫu nhiên.



