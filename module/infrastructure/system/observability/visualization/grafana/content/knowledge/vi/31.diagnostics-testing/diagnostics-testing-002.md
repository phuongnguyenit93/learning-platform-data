# Kiểm tra No data do khoảng thời gian, bộ lọc hoặc biến rỗng

## 1. Mục tiêu bài học

Trong chương **Chẩn đoán và kiểm thử** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học sử dụng Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Một panel hiện **No data** không nhất thiết có nghĩa hệ thống không phát sinh hoạt động. Nguyên nhân có thể nằm ở khoảng thời gian đang chọn, timezone, retention, selector, label, biến dashboard, data source UID, quyền truy cập hoặc chính dữ liệu telemetry.

Chẩn đoán đúng cần trả lời ba câu hỏi:

1. **Nguồn có dữ liệu trong thời điểm đó không?**
2. **Query có chọn đúng dữ liệu và đúng phạm vi không?**
3. **Grafana có đang hiển thị kết quả theo đúng cách không?**

Nếu nhầm No data với zero, người trực có thể báo hệ thống không có lỗi trong khi Prometheus đã ngừng scrape. Nếu nhầm một biến rỗng với backend hỏng, nhóm có thể xử lý sai nơi. Nếu mở rộng time range nhưng bỏ selector environment, người xem có thể vô tình gộp production và staging.

Sau bài học, người học có thể:

1. Phân biệt **No data**, giá trị zero, query error, partial data và dữ liệu stale.
2. Kiểm tra dashboard time range, panel relative time/time shift, timezone và refresh.
3. Phân biệt dashboard range, query window, scrape interval, query step và retention.
4. Chẩn đoán Prometheus selectors, labels, instant/range queries và rate windows.
5. Chẩn đoán Loki stream selectors, label names, time range và LogQL filters.
6. Chẩn đoán Tempo TraceQL, trace ID, sampling và retention.
7. Kiểm tra dashboard variables, default/current value, All, multi-value và chained variables.
8. Hiểu cách Grafana interpolate variables và vì sao `=`/`=~` có thể cho kết quả khác nhau.
9. Dùng Explore, Query Inspector và panel editor để tách lỗi query khỏi lỗi hiển thị.
10. Xây dựng quy trình điều tra có thứ tự, không mở rộng dữ liệu hoặc quyền tùy tiện.
11. Thực hành với ba data sources và một lab có đáp án tham chiếu.
12. Ghi nhận, phân loại và ngăn lỗi No data tái diễn.

> **Phạm vi:** tên metric, labels, service, thời gian và kết quả trong ví dụ là giả lập. Menu, query editor và macro có thể thay đổi theo Grafana/data source plugin version. Phải kiểm tra schema thực tế của môi trường; không suy ra backend production từ tên hiển thị.

## 2. Hiểu đúng các trạng thái: No data, zero, error và stale

Trước khi đổi time range hoặc sửa query, hãy xác định chính xác Grafana đang báo trạng thái nào.

| Trạng thái | Ý nghĩa | Ví dụ | Kết luận được phép |
|---|---|---|---|
| **No data / empty result** | Query hợp lệ nhưng không có series/rows phù hợp | Selector không khớp label nào | Chưa đủ dữ liệu để kết luận |
| **Zero** | Query trả về giá trị số 0 | Counter rate bằng 0 trong scope có telemetry | Đại lượng đo được bằng 0 theo query |
| **Query error** | Datasource/plugin không thực hiện được query | HTTP 401/403/timeout/parse error | Query chưa được đánh giá thành công |
| **Partial data** | Một phần targets/series trả dữ liệu, phần khác thiếu/lỗi | Một cluster không scrape | Kết quả không đại diện đầy đủ scope |
| **Stale data** | Giá trị/series không còn được cập nhật như mong đợi | Scrape dừng nhưng dashboard còn hiển thị sample gần nhất trong một panel/cache | Phải kiểm timestamp/freshness |
| **Null/NaN/Inf** | Kết quả không phải số hữu hạn dùng được | Mẫu số bằng 0, phép chia không xác định | Không đồng nghĩa zero |

### 2.1. Ví dụ: 0 lỗi khác với không có dữ liệu

Giả sử panel HTTP 5xx rate:

- Query trả `0` và request rate vẫn lớn hơn 0: có thể kết luận không quan sát thấy 5xx trong population/window đó.
- Query trả **No data** vì selector không có series: chưa biết có lỗi hay không.
- Query trả lỗi quyền: không có bằng chứng về tình trạng dịch vụ.
- Query trả một giá trị cũ: cần xác minh scrape timestamp và freshness.

Không dùng value mapping để biến tất cả các trạng thái trên thành **Healthy**. Không thay No data bằng zero chỉ để panel có màu xanh.

### 2.2. Câu hỏi đầu tiên trước khi sửa

1. Panel có báo query error cụ thể không?
2. Query có trả rỗng trong Explore không?
3. Có dữ liệu nào khác trong cùng data source/time range không?
4. Một biến đang rỗng hoặc có giá trị không tồn tại không?
5. Panel có transformation/reducer làm mất kết quả không?

### 2.3. Lưu đồ chẩn đoán tổng quát

~~~mermaid
flowchart TD
    A[Panel hiện No data] --> B{Có query error?}
    B -->|Có| C[Kiểm tra kết nối, quyền, cú pháp, timeout]
    B -->|Không| D[Chạy query trong Explore]
    D --> E{Explore có dữ liệu?}
    E -->|Không| F[Kiểm tra time range, labels, variables, retention]
    E -->|Có| G[Kiểm tra panel transformations, filters, reducer]
    F --> H{Query tối thiểu có dữ liệu?}
    H -->|Không| I[Kiểm tra nguồn telemetry và scope]
    H -->|Có| J[Khôi phục từng filter/variable]
    G --> K[Đối chiếu kết quả và cách hiển thị]
    I --> L[Phân loại nguyên nhân và ghi bằng chứng]
    J --> L
    K --> L
    C --> L
~~~

## 3. Quy trình khoanh vùng theo thứ tự

Khi gặp No data, thay đổi một yếu tố mỗi lần. Nếu đồng thời đổi time range, bỏ labels, đổi datasource và tắt transformation, bạn sẽ không biết nguyên nhân thực sự.

### 3.1. Bảy bước kiểm tra

1. **Ghi lại trạng thái:** dashboard UID, panel ID, datasource UID/type, thời gian, variables và thông báo lỗi.
2. **Kiểm time range:** chọn khoảng có sự kiện đã biết, kiểm timezone, panel relative time và refresh.
3. **Kiểm nguồn:** xác minh data source có kết nối và backend có telemetry trong khoảng đó.
4. **Giảm query:** chạy query tối thiểu rồi thêm lại từng selector/filter.
5. **Kiểm variables:** xem current/default/options và query sau interpolation.
6. **Kiểm panel:** so Explore với panel, transformations, expressions, field filters và reducer.
7. **Xác nhận:** khôi phục cấu hình đúng, chạy lại task, ghi root cause và bằng chứng.

### 3.2. Ghi bằng chứng trước khi chỉnh sửa

Mẫu ghi nhận:

~~~text
Dashboard UID:
Panel ID / title:
Grafana version:
Datasource type / UID:
Environment / tenant:
Dashboard time range / timezone:
Panel relative time / time shift:
Variable current values:
Query expression (đã loại thông tin nhạy cảm):
Query error hoặc empty result:
Known event / expected sample:
Kết quả Explore:
Kết quả Panel Inspector:
Thay đổi từng bước:
Nguyên nhân được xác nhận:
~~~

Không đưa token, raw PII, log lines nhạy cảm hoặc trace baggage vào ticket thông thường.

### 3.3. Không bắt đầu bằng cách bỏ mọi bộ lọc

Nếu bỏ toàn bộ selectors làm panel có dữ liệu, điều đó chỉ cho biết **một hoặc nhiều selectors đang loại hết series**. Nó chưa chứng minh selector nào sai. Khôi phục từng điều kiện để tìm đúng filter gây rỗng, đồng thời bảo đảm không gộp tenants/environments trái phép.

## 4. Kiểm tra dashboard time range và timezone

Time picker trên dashboard quyết định khoảng thời gian Grafana gửi cho phần lớn range queries. Một query đúng vẫn trả No data nếu range không chứa dữ liệu hoặc quá cũ so với retention.

### 4.1. Relative và absolute time range

Ví dụ:

- `Last 15 minutes`: khoảng thời gian thay đổi theo thời điểm hiện tại.
- `Last 6 hours`: phù hợp xem diễn biến gần đây, nhưng có thể không bao gồm incident hôm qua.
- Absolute range: từ `2026-12-08 09:20` đến `2026-12-08 09:35` theo timezone đã xác định.

Khi tái hiện incident lịch sử, **absolute range** giúp các lần kiểm thử xem cùng một sự kiện. Với dữ liệu live, relative range tiện theo dõi nhưng không phù hợp để so sánh hai lần test cách xa nhau.

### 4.2. Timezone và UTC

Grafana có thể hiển thị theo timezone của browser, timezone dashboard hoặc UTC tùy lựa chọn. Backend thường lưu timestamps theo Unix time/UTC. Một sự kiện lúc 09:30 Asia/Ho_Chi_Minh tương ứng 02:30 UTC trong ví dụ ngày có offset UTC+7.

Khi log line có timestamp `02:30Z` mà dashboard đang hiển thị giờ địa phương `09:30`, đó có thể là cùng một sự kiện. Đừng mở rộng time range chỉ vì đọc nhầm timezone.

### 4.3. Time range của panel

Panel có thể cấu hình **Relative time** hoặc **Time shift** riêng, làm khoảng query khác dashboard time picker. Khi panel No data:

1. Mở Edit panel.
2. Xem Query options.
3. Kiểm Relative time và Time shift.
4. Tạm loại bỏ cấu hình riêng trong bản test nếu cần đối chiếu.
5. Khôi phục giá trị ban đầu sau khi xác định nguyên nhân.

Một panel so sánh “tuần trước” có thể không có dữ liệu nếu retention ngắn hơn khoảng so sánh.

### 4.4. Refresh và dữ liệu chưa kịp ingest

Auto-refresh không tạo dữ liệu mới; nó chỉ chạy lại query. Nếu pipeline ingest có độ trễ, khoảng `Last 5 minutes` có thể chưa chứa events vừa phát sinh. Kiểm:

- Scrape interval và ingestion delay.
- Log shipping/batching delay.
- Trace exporter/collector queue.
- Dashboard refresh interval.
- Query range có kết thúc quá sát thời điểm hiện tại không.

Không tăng refresh quá dày khi backend đang chậm. Việc đó có thể tăng tải mà không làm dữ liệu đến sớm hơn.

### 4.5. Các macro thời gian khác nhau

Trong Prometheus datasource, `$__rate_interval` và `$__interval` được Grafana nội suy theo panel resolution, scrape interval và cấu hình query. Chúng không phải cùng khái niệm với dashboard time range:

| Thành phần | Ý nghĩa |
|---|---|
| Dashboard range | Khoảng tổng thể được chọn |
| Query step / interval | Khoảng cách giữa các điểm trong range query |
| Rate window | Cửa sổ tính rate của counter |
| Scrape interval | Chu kỳ Prometheus lấy sample |
| Refresh interval | Chu kỳ Grafana chạy lại query |

### 4.6. Thử một khoảng có known data

Nếu không biết khoảng nào có dữ liệu:

1. Tìm một incident/deploy/test event đã xác nhận.
2. Ghi absolute start/end và timezone.
3. Dùng đúng service/tenant.
4. Chạy query tối thiểu trên Explore.
5. Nếu không còn dữ liệu, kiểm retention trước khi thay đổi dashboard.

Không suy đoán rằng `Last 24 hours` luôn có dữ liệu; data source có thể chỉ lưu vài giờ hoặc đang ingest chậm.

## 5. Kiểm tra Prometheus: time range, selector và series

Prometheus range query cần series phù hợp và sample trong khoảng đánh giá. Selector không khớp labels hoặc metric name cũ sẽ trả empty vector dù data source vẫn hoạt động.

### 5.1. Bắt đầu với `up`

Trong Explore, chọn đúng Prometheus datasource rồi chạy:

~~~promql
up
~~~

Nếu có dữ liệu, xem labels `job`, `instance` và thời điểm sample. Điều này cho biết targets được scrape trong scope trả về. Nó không bảo đảm metric ứng dụng cụ thể tồn tại.

Nếu `up` cũng No data, kiểm:

- Datasource UID/URL/tenant.
- Query permissions và authentication.
- Time range/retention.
- Prometheus API reachability.
- Backend có dữ liệu tại thời điểm đó không.

### 5.2. Xác minh metric name

Thử một metric đã biết, ví dụ:

~~~promql
http_requests_total
~~~

Nếu `up` có nhưng metric này không có:

- Ứng dụng có expose metric đó không?
- Scrape job có target đúng không?
- Metric có bị đổi tên sau instrumentation/exporter update?
- Metric là recording rule chưa được tạo ở backend đích?
- Metric chỉ xuất hiện khi có request hoặc sự kiện?

Không thay metric bằng một metric “gần giống” mà không xác minh semantics.

### 5.3. Thêm selectors từng bước

Bắt đầu:

~~~promql
http_requests_total
~~~

Sau đó:

~~~promql
http_requests_total{service="checkout"}
~~~

Tiếp:

~~~promql
http_requests_total{service="checkout", environment="lab"}
~~~

Cuối cùng:

~~~promql
http_requests_total{
  service="checkout",
  environment="lab",
  status=~"5.."
}
~~~

Nếu kết quả mất ở một bước, kiểm tên label, giá trị label, kiểu dữ liệu và scope. Prometheus phân biệt label không tồn tại với label có giá trị khác; selector chính xác có thể loại hết series.

### 5.4. Kiểm label names và values

Query:

~~~promql
count by (job, service, environment) (
  http_requests_total
)
~~~

Trong PromQL, label không tồn tại được xử lý như giá trị rỗng khi so khớp; matcher có giá trị không rỗng như `{environment="lab"}` sẽ không khớp series thiếu label đó. Kiểm labels trên chính metric, không suy ra từ một metric khác. Các labels có thể khác giữa exporters hoặc instrumentation versions.

### 5.5. Instant query và range query

- **Instant query:** đánh giá expression tại một timestamp.
- **Range query:** đánh giá expression tại nhiều bước trong khoảng thời gian.

Một instant query ở “now” có thể không trả dữ liệu nếu series không có sample gần thời điểm hiện tại; range query lịch sử vẫn có thể có. Ngược lại, query range quá rộng có thể gặp giới hạn backend hoặc quá nhiều dữ liệu.

Khi so sánh Explore và panel, xác nhận query type/mode và thời điểm đánh giá giống nhau.

### 5.6. Counter rate và cửa sổ quá ngắn

~~~promql
sum by (service) (
  rate(http_requests_total{
    service="checkout",
    environment="lab"
  }[5m])
)
~~~

Nếu dùng cửa sổ nhỏ hơn khoảng scrape hoặc có quá ít samples, `rate()` có thể không trả được kết quả hữu ích. Dùng `$__rate_interval` khi phù hợp với Grafana Prometheus datasource; kiểm scrape interval, Min step và range thực tế.

Không sửa No data bằng cách tăng range tùy tiện nếu nó làm thay đổi câu hỏi. Ghi rõ cửa sổ tính toán và population.

### 5.7. Kiểm metric có thể chỉ tồn tại khi có hoạt động

Một số series không được tạo cho đến khi ứng dụng phát sinh request hoặc sự kiện. Không thấy `status="500"` có thể do chưa từng có series 500, không phải selector hỏng. Hãy kiểm metric tổng, recording rules, telemetry health và cách query biểu diễn missing series.

## 6. Kiểm tra Loki: stream selector và LogQL filters

Loki chỉ trả về log streams khớp **stream selector** và các filters phía sau. Một label sai, tenant sai, khoảng thời gian không còn retention hoặc pipeline chưa ingest đều có thể dẫn tới No data.

### 6.1. Bắt đầu bằng selector rộng trong scope được phép

Trong Explore, chọn đúng Loki datasource/tenant. Nếu schema lab dùng label `service_name`:

~~~logql
{service_name="checkout"}
~~~

Sau đó thêm environment:

~~~logql
{service_name="checkout", environment="lab"}
~~~

Rồi thêm filter nội dung:

~~~logql
{service_name="checkout", environment="lab"} |= "timeout"
~~~

Nếu query đầu có logs nhưng query thứ hai không, kiểm label `environment` và giá trị. Nếu query thứ hai có logs nhưng query thứ ba không, chuỗi filter có thể không xuất hiện trong log lines.

Không bỏ tenant authorization hoặc mở rộng truy vấn sang tất cả streams để “tìm cho ra”; giữ đúng quyền và dùng một sample đã được phép.

### 6.2. Phân biệt stream labels và parsed fields

- **Stream labels** nằm trong selector `{...}` và xác định log stream.
- **Parsed fields** được tạo bởi parser như `| json`, `| logfmt` hoặc parser khác.
- **Line filters** như `|=`, `!=`, `|~` lọc nội dung log.
- **Label filters** phía sau parser lọc fields/labels đã có.

Ví dụ:

~~~logql
{service_name="checkout", environment="lab"}
| json
| level="error"
|= "payment"
~~~

Nếu field `level` không tồn tại hoặc parser không nhận dạng JSON, điều kiện `level="error"` có thể loại hết kết quả. Hãy thử từng stage:

~~~logql
{service_name="checkout", environment="lab"}
| json
~~~

Sau đó xem detected fields/labels trong Explore, rồi mới thêm filters.

### 6.3. Kiểm đúng tên label

Các pipeline khác nhau có thể đặt tên label là `app`, `service`, `service_name`, `namespace`, `k8s_namespace_name` hoặc tên custom. Không giả định metric label của Prometheus và Loki stream label giống nhau.

Nếu selector `{service="checkout"}` trả rỗng, dùng Explore label browser/stream selector builder để xem labels hiện có trong tenant và time range. Đối chiếu với cấu hình ingestion/label mapping đã được phê duyệt.

### 6.4. Filter regex và ký tự đặc biệt

Ví dụ:

~~~logql
{service_name=~"checkout|payment", environment="lab"}
~~~

Regex matcher có thể khác exact matcher; ký tự regex trong variable phải được escape/interpolate đúng. Nếu chọn một giá trị hoạt động nhưng multi-value không hoạt động, kiểm query sau interpolation và cách Grafana định dạng regex. Không đổi thành selector không giới hạn nếu điều đó mở rộng tenant/scope.

### 6.5. Kiểm pipeline ingest và retention

Nếu selector cơ bản cũng rỗng:

- Agent/collector có đang gửi logs không?
- Label pipeline có đổi tên hoặc drop label không?
- Loki tenant/header có đúng không?
- Log timestamp có nằm trong time range không?
- Retention đã xóa dữ liệu lịch sử chưa?
- Ingestion delay hoặc out-of-order rejection có xảy ra không?
- Data source URL/permissions có thay đổi không?

Một stream có thể tồn tại nhưng không có log lines trong khoảng đã chọn. Không kết luận Loki down chỉ từ một selector.

### 6.6. Log count khác số requests

Metric query:

~~~logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "timeout" [5m]
  )
)
~~~

Đếm số log entries khớp trong cửa sổ 5 phút, không mặc nhiên bằng số HTTP requests timeout. Nếu dashboard dùng log count làm proxy cho request count, kiểm logic ghi log có thể ghi nhiều dòng cho một request hoặc không ghi đủ.

## 7. Kiểm tra Tempo: trace search, TraceQL và sampling

Tempo có thể trả No data dù ứng dụng có request vì trace không được tạo, không được gửi, bị sampling, đã hết retention hoặc query sai resource/span attributes.

### 7.1. Xác minh data source và trace ID đã biết

Nếu có trace ID lab còn trong retention:

1. Chọn đúng Tempo datasource.
2. Mở trace ID trực tiếp qua Explore/trace search.
3. Xác minh tenant và time range.
4. Kiểm trace có spans và service names như mong đợi.

Nếu trace ID trực tiếp không mở được, chưa nên sửa TraceQL; trước tiên kiểm ID có hợp lệ, backend có trace và quyền truy cập không.

### 7.2. TraceQL tối thiểu

~~~traceql
{ resource.service.name = "checkout" }
~~~

Sau đó thêm environment nếu instrumentation có resource attribute tương ứng:

~~~traceql
{
  resource.service.name = "checkout"
  && resource.deployment.environment = "lab"
}
~~~

Rồi thêm điều kiện span:

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
  && span:status = error
}
~~~

Nếu query rỗng sau khi thêm điều kiện, kiểm attribute có thực sự tồn tại và kiểu/giá trị có đúng không. `service.name` thường là resource attribute theo OpenTelemetry semantic conventions, nhưng `environment` có thể được instrument theo tên khác hoặc không có.

### 7.3. Sampling và retention

- **Head/tail sampling:** có thể loại bỏ một số traces trước khi lưu.
- **Ingestion/export failure:** trace không tới Tempo.
- **Retention:** trace cũ đã bị xóa.
- **Search window/limits:** truy vấn rộng có thể không tìm thấy hoặc bị giới hạn.
- **Tenant:** trace ID được tìm trong sai tenant.

Không có trace không chứng minh request chưa xảy ra. Nếu dashboard dùng exemplar, trace đó có thể không còn tồn tại khi người xem mở link vì retention hoặc sampling/storage path.

### 7.4. Kiểm span và trace structure

Một trace có thể chứa nhiều spans; một span lỗi không nhất thiết làm toàn bộ trace mang status error theo cách query đang lọc. Kiểm:

- Resource attributes và span attributes thực tế.
- Span kind và status.
- Parent-child relationship.
- Thời gian bắt đầu/kết thúc.
- Service graph/correlation fields.

Nếu panel tìm `span:status = error` nhưng instrumentation chỉ ghi exception event mà không set span status, query có thể rỗng. Đó là vấn đề instrumentation/schema, không phải chỉ time range.

### 7.5. Correlation metrics → logs → traces

Khi từ Prometheus exemplar hoặc Loki derived field mở Tempo:

- Trace ID có được truyền đầy đủ không?
- Link có đúng Tempo datasource UID/tenant không?
- Service/environment labels có được ánh xạ sang trace resource attributes không?
- Time range có đủ rộng không?
- Viewer có quyền đọc trace không?

Một link sai có thể tạo cảm giác “không có trace” dù trace vẫn tồn tại ở đúng tenant/backend.

## 8. Kiểm tra dashboard variables: current, default và options

Biến dashboard có thể ảnh hưởng trực tiếp query, panel title, links và data source. Nếu biến rỗng hoặc mang giá trị cũ, query có thể trở thành selector không khớp series.

### 8.1. Phân biệt ba giá trị

| Giá trị | Ý nghĩa |
|---|---|
| **Default value** | Giá trị được cấu hình để dùng ban đầu hoặc khi reset |
| **Current value** | Lựa chọn hiện tại trên dashboard/session |
| **Options** | Các giá trị mà variable query trả về và cho phép chọn |

Một variable có default `checkout` nhưng options hiện tại không còn `checkout` có thể gây trạng thái stale/empty tùy cấu hình và phiên bản. Kiểm current và options, không chỉ xem title.

### 8.2. Mở cấu hình variables

Trong dashboard, mở **Dashboard settings → Variables** (tên menu có thể thay đổi theo version). Với từng biến:

1. Xem Name, Type và Label.
2. Xem datasource/query hoặc custom options.
3. Xem Current/Default selection.
4. Xem Multi-value và Include All.
5. Xem Refresh policy và dependencies.
6. Xem Sort, Regex, Hide và các tùy chọn khác.
7. Thử Preview of values nếu phiên bản hỗ trợ.

### 8.3. Query variable phụ thuộc Prometheus

Ví dụ variable `service` lấy values từ label:

~~~text
label_values(http_requests_total{environment="$environment"}, service)
~~~

Đây là ví dụ cú pháp query variable của Grafana Prometheus datasource, không phải PromQL panel query thông thường. Nếu metric hoặc label không tồn tại, variable options có thể rỗng.

Thử query nền:

~~~promql
count by (service) (
  http_requests_total{environment="lab"}
)
~~~

Nếu query nền không có dữ liệu, sửa variable UI không đủ; cần xác minh metric/label/tenant/time range.

### 8.4. Custom variable

Variable kiểu Custom có options được nhập thủ công, ví dụ:

~~~text
checkout,payment,frontend
~~~

Sau deploy, tên service có thể đổi thành `checkout-api`; custom list cũ vẫn còn nhưng query không khớp. Rà soát options khi application/service naming thay đổi.

### 8.5. Data source variable

Variable type **Data source** cho phép chọn datasource phù hợp một plugin type, nhưng:

- Options phụ thuộc datasource hiện có và quyền.
- Datasource UID có thể khác giữa environments.
- Panel phải thực sự dùng biến datasource đó.
- Một số targets/annotations/links có thể vẫn hard-code UID cũ.

Nếu biến datasource hiện rỗng, kiểm plugin type và danh sách datasource được phép; không tự đổi sang datasource default nếu chưa xác minh backend.

### 8.6. Chained variables

Ví dụ:

~~~text
environment -> cluster -> namespace -> service -> instance
~~~

Khi đổi biến cha, Grafana cần refresh options của biến con theo dependency. Nếu `environment=lab` không có `cluster=prod-a`, biến cluster cũ có thể vẫn giữ giá trị không còn hợp lệ và kéo các biến sau thành rỗng.

Thử theo thứ tự từ trên xuống:

1. Chọn environment hợp lệ.
2. Chờ cluster options refresh.
3. Chọn cluster trong danh sách mới.
4. Kiểm namespace options.
5. Chọn service/instance.
6. Xác nhận panel query được cập nhật.

Không chỉ nhấp refresh dashboard nhiều lần; cần tìm biến đầu tiên không trả options hợp lệ.

## 9. Multi-value, Include All và variable interpolation

Một query có thể hoạt động khi chọn một giá trị nhưng trả No data khi chọn All. Nguyên nhân thường là **matcher, formatting hoặc giá trị All** không phù hợp với query.

### 9.1. Exact matcher và regex matcher

Với một giá trị duy nhất, query có thể dùng:

~~~promql
http_requests_total{service="$service"}
~~~

Khi bật Multi-value/Include All, Grafana có thể nội suy thành nhiều giá trị được nối bằng regex. Matcher phù hợp thường là:

~~~promql
http_requests_total{service=~"$service"}
~~~

Đừng áp dụng thay đổi máy móc. Kiểm query sau interpolation trong Query Inspector, bởi variable format, datasource và cách escape ảnh hưởng chuỗi cuối cùng.

### 9.2. Ví dụ query với formatter regex

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}"
  }[$__rate_interval])
)
~~~

Formatter `:regex` giúp Grafana escape/format nhiều giá trị thành biểu thức regex phù hợp. Kiểm tra kết quả nội suy thực tế, nhất là khi giá trị chứa dấu chấm, dấu gạch ngang hoặc ký tự đặc biệt.

### 9.3. Include All và Custom all value

Nếu Custom all value được cấu hình, chuỗi được dùng có thể là regex như `.*`, nhưng behavior phụ thuộc datasource/query. Nếu All để trống theo mặc định, Grafana có thể tạo biểu thức từ toàn bộ options hiện có.

Kiểm:

- All có bao gồm mọi options hay chỉ một subset?
- Có options từ production/staging trộn lẫn không?
- Regex `.*` có mở rộng scope quá rộng không?
- Query có dùng đúng matcher regex?
- Backend có chịu được cardinality/query cost khi All không?

**All là tiện ích lọc, không phải ranh giới bảo mật.**

### 9.4. Biến rỗng và chuỗi rỗng

Nếu variable hiện không có options:

- Query có được nội suy thành `service=""` không?
- Regex formatter có thành biểu thức không khớp không?
- Query có bỏ hẳn selector hoặc tạo selector sai cú pháp không?
- Có biến cha rỗng khiến biến con không chạy không?
- Có thể do người dùng không có quyền nhìn thấy options?

Đừng thay biến rỗng thành wildcard một cách tự động; điều đó có thể làm query rộng hơn dự kiến.

### 9.5. URL parameters và current selection

Dashboard URL có thể truyền variable values qua tham số `var-<name>`. Link có thể đặt một service không còn tồn tại hoặc một datasource UID không có trong instance đích.

Thử mở:

- Dashboard không có variable URL parameters.
- Dashboard với một giá trị hợp lệ.
- Dashboard với giá trị cũ/không tồn tại.
- Dashboard với multi-value.

Kiểm tra Grafana xử lý current value ra sao, và người xem có nhận biết biến đang rỗng/không hợp lệ không.

## 10. Query Inspector và Explore: tìm query thật sự đã chạy

Query được viết trong editor có thể khác query đã gửi backend do interpolation, macros, time range, datasource UID hoặc panel settings.

### 10.1. Dùng Query Inspector

Mở menu panel và chọn **Inspect** (hoặc Panel Inspector tùy phiên bản). Kiểm:

- **Query:** request đã gửi, datasource, expression và query options.
- **Data:** response frames/fields/series trả về.
- **Stats:** thời gian xử lý, số rows/series hoặc thông tin hiệu năng có sẵn.
- **Error/Notice:** lỗi parse, timeout, authorization, datasource.
- **JSON:** cấu hình panel có thể giúp so với baseline.

Không copy token hoặc raw data nhạy cảm từ Inspector vào ticket. Chỉ lưu expression và error đã được làm sạch.

### 10.2. Đối chiếu Explore

1. Mở panel query trong Explore khi tính năng hỗ trợ.
2. Xác nhận đúng datasource UID.
3. Giữ cùng time range/timezone và query mode.
4. Kiểm query sau khi variables đã được nội suy.
5. Tạm chạy query tối thiểu trong Explore.
6. Thêm selector/filter trở lại từng bước.

Nếu Explore cũng rỗng, nguyên nhân có thể ở query/source/time range. Nếu Explore có dữ liệu nhưng panel không, xem transformation, panel filter, reducer và field config.

### 10.3. Query response khác panel display

Ví dụ Explore có 100 rows nhưng panel Table không hiện dòng:

- Transformation filter có thể loại toàn bộ rows.
- Join by field không match keys.
- Organize fields có thể hide fields.
- Reduce có thể chuyển series thành một giá trị.
- Panel có thể filter theo value hoặc field override.

Kiểm response trước/sau từng transformation. Không sửa query datasource nếu backend đã trả dữ liệu đúng.

### 10.4. Kiểm macro/interpolation

Với Prometheus, `$__rate_interval`, `$__interval`, `$__range` và variables có thể được thay bằng giá trị thực trước khi query gửi đi. Nếu macro bị dùng ở datasource không hỗ trợ hoặc vị trí không hợp lệ, query có thể lỗi hoặc không trả như mong đợi.

Query Inspector giúp xem request đã nội suy. So sánh với một truy vấn thủ công có cùng khoảng thời gian và selector.

## 11. Kiểm tra transformations, expressions và reducer

Khi Explore trả dữ liệu nhưng panel hiện No data, hãy kiểm tra những bước Grafana thực hiện **sau khi query trả response**. Một transformation hoặc filter có thể loại toàn bộ rows/series.

### 11.1. Xác định điểm mất dữ liệu

~~~mermaid
flowchart LR
    A[Datasource query] --> B[Response frames]
    B --> C[Transform A]
    C --> D[Transform B]
    D --> E[Expression / Reduce]
    E --> F[Panel visualization]
    B -. Inspect .-> G[Kiểm dữ liệu thô]
    C -. Inspect .-> H[Kiểm sau Transform A]
    D -. Inspect .-> I[Kiểm sau Transform B]
~~~

Mở panel editor và tắt từng transformation **trong bản test hoặc bản sao**, không sửa dashboard production để thử. Xác định bước đầu tiên khiến response rỗng.

### 11.2. Join by field

Một Table panel có thể join Query A và Query B theo field timestamp, service hoặc instance. Nếu field đổi tên sau instrumentation/plugin update, join không match và kết quả có thể rỗng.

Kiểm:

- Query A/B có trả rows riêng không?
- Field join có cùng tên, kiểu và giá trị không?
- Timestamp có cùng độ phân giải/timezone không?
- Join mode có giữ đúng rows không?
- Một bên có duplicate keys làm nhân dòng không?

### 11.3. Filter by value và Organize fields

Transformation **Filter by value** có thể loại mọi dòng nếu điều kiện dùng field không còn tồn tại hoặc kiểu dữ liệu đổi. **Organize fields** có thể ẩn hoặc sắp xếp lại field; việc ẩn không nhất thiết xóa dữ liệu khỏi response/export.

Kiểm schema/field names ở đầu pipeline trước khi sửa panel title.

### 11.4. Reduce và Stat

Stat panel thường cần reducer như Last, Last non-null, Min, Max hoặc Mean. Nếu query trả series nhưng toàn bộ samples null hoặc không có giá trị trong range, reducer có thể không tạo giá trị hiển thị.

Thử:

1. Xem raw series trong Inspector.
2. Kiểm timestamp cuối và null samples.
3. Kiểm reducer đang chọn.
4. Kiểm panel có time shift/relative time riêng không.
5. Kiểm field config/value mapping có chuyển null thành trạng thái gây nhầm không.

### 11.5. Expression và phép chia

~~~text
A = error requests/s
B = total requests/s
C = 100 * A / B
Stat = Last non-null của C
~~~

Nếu B bằng 0 hoặc A/B không align theo timestamps/labels, C có thể là NaN/Inf hoặc không có kết quả. Không coi đó là zero. Kiểm A và B riêng, sau đó mới kiểm expression.

### 11.6. Kiểm nhiều query targets

Một panel có thể có targets A/B/C từ các nguồn khác nhau. Nếu A có dữ liệu còn B không:

- Có thể transformation yêu cầu tất cả targets.
- Có thể join không match.
- Có thể target B bị quyền từ chối hoặc timeout.
- Có thể một datasource UID bị thay đổi.

Ghi trạng thái từng target; không kết luận toàn panel “backend hỏng” nếu chỉ một target gặp vấn đề.

## 12. Kiểm data source, UID, quyền và telemetry health

Nếu query tối thiểu vẫn rỗng, cần xác minh **nguồn Grafana đang hỏi đúng backend** và backend có dữ liệu.

### 12.1. Kiểm type, name và UID

| Thuộc tính | Câu hỏi |
|---|---|
| Data source type | Đang dùng Prometheus, Loki hay Tempo đúng plugin không? |
| Name | Tên hiển thị có gây nhầm giữa lab/staging/prod không? |
| UID | Panel/variable có tham chiếu đúng UID của instance này không? |
| URL/endpoint | Grafana có kết nối đúng backend/proxy không? |
| Tenant/auth | Header/credential/role có đúng phạm vi không? |
| Default | Chỉ các thao tác dùng default có thể dựa vào nó; panel hard-code UID có thể không đổi |

Tên giống nhau không chứng minh UID/backend giống nhau. Kiểm từng panel và variable, nhất là dashboard import hoặc provision từ môi trường khác.

### 12.2. Save & test không xác nhận metric tồn tại

Data source test thành công thường cho biết Grafana có thể liên lạc/kiểm tra một phần cấu hình. Nó **không bảo đảm** metric, log stream hoặc trace cần thiết tồn tại trong time range. Sau Save & test, chạy query tối thiểu phù hợp:

~~~promql
up
~~~

~~~logql
{service_name="checkout"}
~~~

~~~traceql
{ resource.service.name = "checkout" }
~~~

Mỗi query chỉ có ý nghĩa khi labels/attributes đúng với schema thật.

### 12.3. Quyền và tenant

Một Viewer có thể mở dashboard nhưng query bị từ chối do data source/backend permissions. Hoặc một datasource có quyền quá rộng và dashboard variable chỉ đang lọc bề mặt.

Kiểm:

- Viewer có quyền truy vấn datasource không?
- Backend tenant header có đúng không?
- Data source proxy/auth có dùng credential đúng không?
- Explore có cho phép query trực tiếp không?
- Có query error 401/403 bị panel thể hiện thành No data/empty state không?

Không giải quyết bằng cách cấp Admin hoặc bỏ tenant filter. Cần cấp đúng quyền tối thiểu và kiểm lại bằng role thật.

### 12.4. Telemetry pipeline và freshness

Khi backend query không có dữ liệu, lần theo pipeline:

~~~text
Application / exporter
    -> Agent / collector
    -> Scrape / log shipping / trace export
    -> Ingestion / distributor
    -> Storage / retention
    -> Query frontend / API
    -> Grafana data source
    -> Dashboard panel
~~~

Xác định lớp đầu tiên không có dữ liệu. Ví dụ:

- Prometheus target down: kiểm scrape target và exporter.
- Loki stream vắng: kiểm log agent, labels, ingestion limits.
- Tempo không có traces: kiểm OTLP exporter, collector queue, sampling và tenant.
- Backend có data nhưng Grafana không query được: kiểm URL, auth, datasource plugin, permissions.

### 12.5. Partial data

Nếu dashboard gộp nhiều clusters/regions, một nguồn thiếu dữ liệu có thể bị che bởi các nguồn còn lại. Kiểm coverage theo labels/targets và thông báo rõ panel đang hiển thị partial result. Không kết luận “toàn hệ thống healthy” chỉ từ các series còn lại.

## 13. Ma trận nguyên nhân và phép thử nhanh

| Nhóm nguyên nhân | Phép thử đầu tiên | Nếu PASS thì kiểm tiếp |
|---|---|---|
| Time range | Chọn absolute range có known event | Panel relative time, timezone, retention |
| Timezone | Đổi browser/dashboard sang UTC để đối chiếu | Timestamp trong logs/traces |
| Refresh/ingestion | Kiểm sample/log/trace timestamp mới nhất | Scrape/collector delay, queue |
| Metric name | Chạy metric không selector | Exporter/instrumentation/recording rule |
| Label selector | Thêm từng matcher | Tên/giá trị label, case, regex |
| Prometheus rate | Thử range window đủ samples | Scrape interval, step, min interval |
| Loki stream | Chạy selector tối thiểu | Label mapping, tenant, retention |
| Loki parser/filter | Bỏ từng pipeline stage | Field names, JSON/logfmt parse |
| Tempo trace ID | Mở trace ID known-good | Tenant, retention, sampling |
| TraceQL | Chỉ lọc service | Resource/span attributes, span status |
| Variable options | Preview/query variable | Datasource UID, refresh policy, permission |
| Multi-value/All | Chọn một giá trị trước | Regex formatter, custom All value |
| Chained variables | Chọn biến cha đầu tiên | Refresh/dependency của biến con |
| Datasource mapping | Chạy query tối thiểu trực tiếp | UID, endpoint, tenant, auth |
| Transformation | Tắt từng bước trên bản test | Join keys, filter fields, reduce |
| Panel rendering | Explore có data, panel không | Field config, unit, null mapping |
| Permission | Test Viewer và query error | Folder, datasource, backend role |

## 14. Lab A: chẩn đoán No data do time range

### 14.1. Mục tiêu và dữ liệu lab

Dashboard lab có panel request rate của service checkout. Một event giả lập được ghi nhận từ **09:20 đến 09:35 ngày 08/12/2026, timezone Asia/Ho_Chi_Minh**. Dữ liệu chỉ dùng để luyện tập; cần tạo hoặc chọn một time range có event tương ứng trong môi trường thực hành.

### 14.2. Tình huống

Người học mở dashboard lúc buổi chiều và thấy panel No data khi chọn Last 15 minutes. Người học biết đã có event buổi sáng và cần tái hiện.

### 14.3. Bước thực hiện

1. Ghi dashboard UID, panel ID, datasource UID và time range ban đầu.
2. Mở time picker và chọn absolute range 09:20–09:35 theo Asia/Ho_Chi_Minh.
3. Kiểm dashboard timezone và browser timezone.
4. Mở panel Query options, xem Relative time/Time shift.
5. Mở Explore với cùng datasource, query và range.
6. Xác minh query tối thiểu trả dữ liệu trước khi thêm filters.
7. Đưa dashboard về cấu hình dự kiến và kiểm lại.

### 14.4. Đáp án tham chiếu

- Last 15 minutes là relative range tính từ thời điểm hiện tại, không chứa event buổi sáng.
- Absolute range có known event cho phép tái hiện cùng dữ liệu.
- Nếu Explore có dữ liệu ở absolute range nhưng panel vẫn rỗng, kiểm panel relative time/time shift, transformations và panel query options.
- Nếu Explore cũng rỗng, kiểm timezone, retention và datasource trước.

**Đạt:** người học giải thích được vì sao thay đổi time range giải quyết được tình huống, nhưng không nhầm việc này với sửa metric hoặc mở rộng selector.

## 15. Lab B: chẩn đoán No data do selector/label

### 15.1. Mục tiêu

Tìm matcher đầu tiên làm query Prometheus trả empty result và sửa selector theo schema lab đã xác nhận.

### 15.2. Dataset giả lập

Metric có labels:

~~~text
http_requests_total{
  service="checkout",
  environment="lab",
  status="200"
}
~~~

Query ban đầu bị lỗi:

~~~promql
http_requests_total{
  service="checkout",
  env="lab"
}
~~~

### 15.3. Các bước

1. Chạy query `up` trong Explore để xác minh datasource có series.
2. Chạy query `http_requests_total` không selector.
3. Thêm `service="checkout"`.
4. Thêm matcher `env="lab"` và ghi kết quả.
5. Đối chiếu labels thật; nhận thấy metric dùng `environment`, không phải `env`.
6. Sửa thành selector đúng trong bản test.
7. Thêm status matcher sau khi xác nhận có series phù hợp.

### 15.4. Đáp án

No data do label name sai. Datasource có thể vẫn hoạt động và time range vẫn đúng. Sửa đúng label name là đủ; không cần bỏ mọi filters hoặc đổi datasource.

**Đạt:** người học xác định được chính xác điều kiện gây rỗng và chứng minh bằng query tối thiểu + selector từng bước.

## 16. Lab C: chẩn đoán biến rỗng, All và chained variables

### 16.1. Mục tiêu

Phân biệt variable options rỗng với query panel rỗng, sau đó xác minh multi-value/All và thứ tự refresh của chained variables.

### 16.2. Kịch bản

Dashboard có các biến:

~~~text
environment -> cluster -> service
~~~

Default là environment `lab`, nhưng URL mở dashboard truyền `var-environment=production`. Người dùng không có quyền hoặc production datasource không có trong lab; biến cluster/service trở thành rỗng.

### 16.3. Các bước

1. Mở Dashboard settings → Variables.
2. Ghi Current/Default/options của environment.
3. Kiểm URL có `var-environment` không.
4. Chọn một environment hợp lệ trong lab.
5. Chờ cluster options refresh; chọn cluster có trong danh sách.
6. Chọn service hợp lệ và xem panel query.
7. Thử multi-value/All và xem query sau interpolation trong Query Inspector.
8. Xác nhận datasource UID và quyền query không bị đổi ngoài ý muốn.

### 16.4. Đáp án tham chiếu

- URL parameter có thể override current selection; default không nhất thiết là current.
- Chained variables phụ thuộc biến cha; giá trị cũ có thể làm biến con rỗng.
- Nếu variable query dùng datasource UID không có trong lab hoặc Viewer không có quyền, options có thể không trả kết quả như mong đợi.
- Với Prometheus multi-value, regex matcher/formatter phù hợp có thể cần thiết; xác minh query đã nội suy thay vì đoán.
- All không phải cách bỏ giới hạn bảo mật.

**Đạt:** người học xác định được biến đầu tiên rỗng, sửa đúng dependency/scope và chứng minh panel query chạy với một giá trị và All theo yêu cầu.

## 17. Lab D: chẩn đoán logs và traces cùng khoảng thời gian

### 17.1. Mục tiêu

Kiểm tra No data trong Loki/Tempo khi dashboard overview có metrics, và xác định vấn đề nằm ở selector, time range, tenant, sampling hay correlation link.

### 17.2. Dataset giả lập

Một sự kiện checkout trong lab:

- Prometheus có request counter trong khoảng 09:20–09:35.
- Loki có log message `payment_upstream_timeout` lúc 09:24.
- Tempo có trace tham chiếu còn trong retention, với resource service là checkout.

Đây là dữ liệu minh họa; nếu lab không có đủ ba nguồn, ghi phần chưa thể thử là BLOCKED/NOT AVAILABLE.

### 17.3. Các bước kiểm tra

1. Chọn absolute time range và timezone đã thống nhất.
2. Trong Loki, chạy selector service tối thiểu rồi thêm environment và line filter.
3. Nếu Loki trả rỗng, xem stream labels, tenant, ingestion và retention.
4. Trong Tempo, mở trace ID tham chiếu trước.
5. Chạy TraceQL chỉ lọc service, sau đó mới thêm environment/span status.
6. Từ panel metrics nhấp data link/exemplar và xác nhận Tempo UID/tenant/time range.
7. Dùng Viewer để kiểm quyền và kết quả.

### 17.4. Đáp án tham chiếu

- Metrics có dữ liệu không chứng minh logs/traces đã ingest.
- Loki có thể dùng label `service_name`, trong khi Prometheus dùng `service`; không copy selector giữa hai nguồn.
- Tempo có thể không tìm trace nếu trace bị sampling/retention, hoặc attribute không tồn tại.
- Nếu query trực tiếp có kết quả nhưng link từ dashboard không có, kiểm parameters, datasource UID và time range của link.

**Đạt:** người học phân biệt được lỗi dữ liệu nguồn với lỗi correlation/drilldown, và không kết luận root cause từ một log hoặc trace đơn lẻ.

## 18. Troubleshooting: triệu chứng và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Mọi panel cùng No data | Time range, datasource UID, tenant hoặc backend | Chạy query tối thiểu trên Explore, kiểm source và range |
| Chỉ một panel No data | Selector, panel relative time, transformation | Inspect query, bỏ từng filter trong bản test |
| Last 15 minutes rỗng, lịch sử có data | Không có traffic mới, ingest delay hoặc scrape dừng | Kiểm latest sample và telemetry health |
| Absolute range có data, panel vẫn rỗng | Relative time/time shift riêng, panel filter | Query options và transformations |
| Đổi browser timezone thấy dữ liệu | Đọc nhầm timestamp/timezone | Xác nhận UTC/local offset và absolute range |
| `up` có, metric app không có | Exporter/instrumentation/recording rule hoặc metric name | Kiểm scrape target và metric family |
| Query có data khi bỏ label | Label name/value sai | Thêm lại matcher từng bước |
| Regex selector rỗng | Matcher/interpolation/escaping sai | Xem query sau interpolation |
| Prometheus rate rỗng | Range window thiếu samples, scrape interval | Kiểm $__rate_interval, Min step và samples |
| Loki selector có data, filter rỗng | Chuỗi log khác, parser/filter field sai | Bỏ từng pipeline stage |
| Loki không có stream | Tenant, labels, ingestion hoặc retention | Kiểm agent, stream labels và backend |
| Tempo không có trace | Sampling, retention, tenant hoặc trace ID sai | Mở known-good trace ID và kiểm TraceQL |
| Variable options rỗng | Query variable, datasource UID hoặc quyền | Preview variable query và datasource |
| Chọn All thì No data | Exact matcher thay vì regex/multi interpolation | Query Inspector và thử single/multi/All |
| Chained variable bị rỗng | Biến cha đổi nhưng con giữ current cũ | Refresh từ biến cha xuống |
| Explore có data, panel không | Transformations, reducer, field config | Inspect response và tắt từng bước trên bản sao |
| Một target có data, target khác lỗi | Mixed datasource/permission/timeout | Kiểm từng target riêng |
| Stat giữ số cũ | Last non-null hoặc stale sample | Kiểm timestamp, null và scrape health |
| Query trả 401/403 | Authentication/permissions | Kiểm Viewer, datasource và backend policy |
| Query timeout | Time range rộng, cardinality cao, regex quá rộng | Thu hẹp đúng scope, tối ưu query và backend |
| Dashboard import từ môi trường khác bị rỗng | Datasource UID/labels/variables khác | Kiểm mapping, query và label schema |

### 18.1. Phân biệt lỗi query và lỗi render

~~~mermaid
flowchart TD
    A[No data trong panel] --> B[Inspect query]
    B --> C{Backend trả response?}
    C -->|Không| D[Time / selector / variable / source / permission]
    C -->|Có| E{Response có rows/series?}
    E -->|Không| F[Empty result: filter hoặc telemetry]
    E -->|Có| G[Transformation / reducer / field config / renderer]
    D --> H[Chạy query tối thiểu trong Explore]
    F --> H
    G --> I[Kiểm panel từng bước]
    H --> J[Khôi phục điều kiện và xác minh]
    I --> J
~~~

### 18.2. Khi cần dừng điều tra và chuyển owner

Chuyển cho người quản lý backend/data source khi:

- Datasource không kết nối hoặc auth bị từ chối.
- Prometheus target/scrape mất trên nhiều dashboards.
- Loki ingestion/tenant hoặc retention có vấn đề.
- Tempo không ingest traces hoặc tenant search không hoạt động.
- Có nguy cơ truy vấn vượt tenant hoặc hiển thị dữ liệu nhạy cảm.
- Query load tăng cao có thể ảnh hưởng backend.

Người thiết kế dashboard không nên tự thay backend credentials, tenant headers hoặc retention policy để làm panel hiện số.

## 19. Case study: No data sau khi đổi biến service

### 19.1. Bối cảnh

Nhóm SRE nhận báo cáo dashboard Checkout health đột nhiên mất request rate và p95. Prometheus data source test thành công; các dashboard khác vẫn có dữ liệu.

Dashboard có các biến:

~~~text
environment -> cluster -> service -> route
~~~

Sau một đợt deploy, nhóm đã đổi tên label từ `app` sang `service_name` trong telemetry pipeline. Dashboard cũ vẫn dùng variable query và panel selector theo `app`.

### 19.2. Quan sát ban đầu

| Thành phần | Trạng thái |
|---|---|
| Datasource Prometheus | Save & test thành công |
| Query `up` | Có series |
| Query request metric không selector | Có series |
| Variable environment | Có options |
| Variable cluster | Có options |
| Variable service | Rỗng |
| Panel request rate | No data |
| Panel p95 | No data |

### 19.3. Điều tra

1. Ghi current/default values và absolute time range.
2. Mở variable service, thấy query dùng label `app`.
3. Chạy query kiểm labels mới trên metric:

~~~promql
count by (service_name, environment) (
  http_requests_total
)
~~~

4. Kết quả có `service_name="checkout"` nhưng không có label `app`.
5. Sửa variable query trong dashboard test để lấy label `service_name`.
6. Kiểm panel queries vẫn lọc theo `app`; sửa từng selector sang `service_name` theo schema thực tế.
7. Kiểm chained variable route và data links.
8. Chọn checkout, xác nhận request rate/p95 có dữ liệu và links mở đúng.

### 19.4. Nguyên nhân gốc

Datasource và time range không hỏng. Telemetry schema đã thay label name nhưng **dashboard variables và panel selectors chưa được cập nhật đồng bộ**. Variable service rỗng khiến các query phụ thuộc nó trở thành selector không khớp.

### 19.5. Biện pháp phòng ngừa

- Quản lý metric/label schema changes như API contract.
- Có test query variable và panel selectors trong CI/staging.
- Khi đổi labels, cập nhật cả panels, chained variables, annotations và links.
- Dùng dashboard canary và known-good dataset.
- Thêm cảnh báo telemetry health để phân biệt service không có traffic với scrape/ingestion mất.

**Bài học:** Save & test thành công không chứng minh variable/query có thể tìm thấy series; kiểm tra query nền và label schema là bước riêng.

## 20. Ghi nhận, khắc phục và phòng ngừa tái diễn

### 20.1. Mẫu issue

~~~text
Issue ID:
Dashboard UID / panel ID:
Datasource type / UID:
Grafana version:
Environment / tenant:
Absolute time range / timezone:
Variable current/default/options:
Query ban đầu:
Query sau interpolation:
Expected result / known event:
Actual: No data / zero / error / partial / stale
Explore result:
Inspector result:
First condition causing empty result:
Root cause:
Fix:
Regression tests:
Owner / reviewer:
~~~

### 20.2. Phân loại nguyên nhân

| Nhóm | Ví dụ | Owner thường phù hợp |
|---|---|---|
| Dashboard/time | Relative range, timezone, panel time shift | Dashboard owner |
| Query/schema | Metric/label/LogQL/TraceQL đổi | Observability/instrumentation owner |
| Variables | Options, All, chained dependencies | Dashboard owner |
| Datasource/permissions | UID, auth, tenant, backend access | Grafana/platform owner |
| Telemetry pipeline | Scrape, log shipping, trace export, retention | SRE/telemetry pipeline owner |
| Panel rendering | Transformation, reducer, plugin | Dashboard/plugin owner |

Một lỗi có thể liên quan nhiều owner; giữ một người chịu trách nhiệm điều phối và theo dõi đến khi xác minh xong.

### 20.3. Kiểm tra sau khi sửa

1. Tái hiện cùng absolute time range và cùng scope.
2. Chạy query tối thiểu để xác nhận backend.
3. Thêm lại filters/variables từng bước.
4. Kiểm single, multi-value và All.
5. Kiểm Explore và panel Inspector.
6. Kiểm Viewer, links và các nguồn liên quan.
7. Chạy lại case regression và ghi bằng chứng.

Không đóng issue chỉ vì panel hiện một giá trị. Cần xác nhận **đúng metric, đúng tenant, đúng time range và đúng cách diễn giải**.

### 20.4. Phòng ngừa

- Tạo dashboard variables dựa trên labels đã được chuẩn hóa.
- Quản lý metric/log/trace schema và thay đổi labels trong review.
- Dùng absolute known-event ranges cho regression tests.
- Thêm telemetry health panels và phân biệt No data với zero.
- Kiểm variable defaults sau deploy và datasource mapping giữa environments.
- Theo dõi retention, ingestion lag, scrape health và sampling.
- Dùng Query Inspector khi panel và Explore không nhất quán.
- Không tự động thay biến rỗng bằng wildcard hoặc zero.

## 21. Bài tập tự kiểm tra và checklist

### Bài tập A — No data hay zero?

**Tình huống:** Panel 5xx ratio trả No data, request rate cũng No data. Có thể báo 0% lỗi không?

**Đáp án:** không. Query chưa có dữ liệu để đánh giá. Kiểm time range, source, scrape/ingestion và selector trước.

### Bài tập B — up có nhưng app metric không có

**Tình huống:** Query `up` trả series, query `http_requests_total` rỗng.

**Đáp án:** Prometheus có dữ liệu về targets, nhưng metric ứng dụng có thể không được instrument/scrape, đổi tên hoặc chưa xuất hiện. Kiểm exporter và metric schema.

### Bài tập C — Label sai

**Tình huống:** Metric có label `environment`, query dùng `env="lab"`.

**Đáp án:** selector không khớp schema. Kiểm labels thật và sửa tên chính xác, không bỏ mọi filters.

### Bài tập D — Last 15 minutes rỗng

**Tình huống:** Incident xảy ra buổi sáng, người học mở dashboard buổi chiều.

**Đáp án:** relative range không chứa incident. Dùng absolute range đã xác minh và timezone đúng.

### Bài tập E — Loki parser

**Tình huống:** Stream selector trả logs, thêm `| json | level="error"` thì rỗng.

**Đáp án:** field level có thể không tồn tại, parser không parse được JSON hoặc giá trị khác. Kiểm từng stage và sample log.

### Bài tập F — Tempo trace

**Tình huống:** TraceQL không trả trace nhưng request metrics có dữ liệu.

**Đáp án:** sampling, retention, trace export, tenant hoặc resource attributes có thể khác. Mở known-good trace ID và thử query service tối thiểu.

### Bài tập G — All

**Tình huống:** Chọn service đơn lẻ có data, chọn All thì No data.

**Đáp án:** kiểm multi-value interpolation, exact/regex matcher và custom All value; xem query thực tế trong Inspector.

### Bài tập H — Chained variable

**Tình huống:** Đổi environment từ lab sang staging nhưng cluster vẫn là giá trị cũ không tồn tại.

**Đáp án:** refresh và chọn lại biến theo thứ tự cha → con; xác minh biến đầu tiên rỗng.

### Bài tập I — Explore có data, panel rỗng

**Tình huống:** Query trong Explore trả 100 rows, Table panel không hiển thị.

**Đáp án:** kiểm transformations, join key, filter, organize fields và panel-specific query options.

### Bài tập J — Save & test

**Tình huống:** Datasource Save & test thành công nhưng panel không có metric.

**Đáp án:** kết nối datasource không chứng minh metric/labels/time range tồn tại. Chạy query tối thiểu và xác minh backend.

### Bài tập K — No data do retention

**Tình huống:** Trace ID từ tuần trước không tìm được, trace mới hôm nay mở bình thường.

**Đáp án:** kiểm retention và sampling. Trace cũ có thể đã bị xóa; không kết luận plugin hỏng chỉ từ ID đó.

### Bài tập L — Partial data

**Tình huống:** Dashboard gộp ba clusters, hai clusters có data và một cluster mất scrape.

**Đáp án:** kết quả là partial, không đại diện toàn bộ hệ thống. Kiểm coverage/target health và nêu rõ phần thiếu.

### Checklist điều tra No data

**Time và nguồn**

- [ ] Ghi dashboard UID, panel ID, datasource UID/type.
- [ ] Kiểm absolute/relative range, timezone, panel relative time/time shift.
- [ ] Kiểm retention, scrape/ingestion delay và latest sample.
- [ ] Xác minh datasource URL, tenant, auth và quyền.

**Query và variables**

- [ ] Chạy query tối thiểu trong Explore.
- [ ] Thêm selectors/filters từng bước.
- [ ] Xác minh metric names, labels và values.
- [ ] Kiểm variable current/default/options và query sau interpolation.
- [ ] Thử single, multi-value, All và chained variables.
- [ ] Phân biệt Prometheus rate window/step với dashboard time range.
- [ ] Với Loki, kiểm stream selector và từng parser/filter stage.
- [ ] Với Tempo, kiểm trace ID, TraceQL attributes, sampling và retention.

**Panel và kết luận**

- [ ] Kiểm Query Inspector/Panel Inspector.
- [ ] Kiểm transformations, expressions, joins và reducers.
- [ ] Phân biệt No data, zero, error, partial và stale.
- [ ] Không đổi No data thành zero/Healthy khi chưa có bằng chứng.
- [ ] Xác minh lại bằng known event và đúng role.
- [ ] Ghi root cause, fix, owner và regression test.

## 22. Tài liệu tham khảo

### Grafana

- [Grafana — Dashboard time range controls](https://grafana.com/docs/grafana/latest/visualizations/dashboards/use-dashboards/): time picker, timezone và dashboard interactions.
- [Grafana — Variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): dashboard variables, options, dependencies và interpolation.
- [Grafana — Add template variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): Query, Custom, Data source, Multi-value và Include All.
- [Grafana — Query Inspector / Panel Inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): query, data, stats và errors.
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): transformations và cách biến đổi response.
- [Grafana — Configure query options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): relative time, time shift và query options.

### Prometheus, Loki và Tempo

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, labels, instant và range queries.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase và histogram quantiles.
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): stream selectors, line filters, parsers và metric queries.
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): resource/span attributes và trace queries.
- [OpenTelemetry — Semantic conventions](https://opentelemetry.io/docs/specs/semconv/): tên attributes và conventions của telemetry.

**Ghi nhớ:** **No data không đồng nghĩa zero, và query có dữ liệu không đồng nghĩa panel đang đúng.** Hãy kiểm theo thứ tự: time range/timezone/retention → datasource/tenant → query tối thiểu → selectors/labels → variables và interpolation → transformations/reducer → links và quyền. Dùng Explore và Query Inspector để tìm chính xác điểm dữ liệu biến mất; kiểm riêng Prometheus, Loki và Tempo vì mỗi nguồn có schema, retention và cách truy vấn khác nhau. Thay đổi từng yếu tố, giữ đúng scope và xác nhận bằng một sự kiện đã biết trước khi kết luận hoặc sửa dashboard.
