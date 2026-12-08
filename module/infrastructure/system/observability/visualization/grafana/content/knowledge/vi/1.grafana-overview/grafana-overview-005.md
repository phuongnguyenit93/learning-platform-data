# Luồng dữ liệu từ backend đến biểu đồ người dùng nhìn thấy

Khi mở một dashboard, người dùng chỉ thấy một đường biểu diễn, một con số lớn hoặc một bảng log. Đằng sau kết quả đó là nhiều bước: ứng dụng phát sinh tín hiệu, hệ thống quan sát thu thập và lưu tín hiệu, Grafana gửi truy vấn phù hợp, dữ liệu trả về được chuẩn hóa, rồi panel chuyển dữ liệu thành hình ảnh. Hiểu rõ từng bước giúp xây dashboard chính xác và xác định lỗi xảy ra ở đâu khi biểu đồ không như mong đợi.

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana là lớp truy vấn, phân tích và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc data source tương thích. Grafana thường lưu cấu hình dashboard, người dùng và data source trong cơ sở dữ liệu cấu hình của nó; **dữ liệu quan sát gốc** thường nằm trong các backend chuyên dụng, không nằm trong dashboard.

## 1. Bức tranh tổng thể: hai luồng liên quan nhưng khác nhau

Có hai luồng cần phân biệt:

- **Luồng ghi (ingestion):** Dịch vụ và hạ tầng tạo metrics, logs, traces; hệ thống thu thập chuyển chúng đến Prometheus, Loki, Tempo. Luồng này có thể tiếp tục chạy ngay cả khi không ai mở dashboard.
- **Luồng đọc (query và render):** Người dùng mở dashboard hoặc Explore, Grafana hỏi data source theo khoảng thời gian và bộ lọc, nhận kết quả rồi dựng biểu đồ trong trình duyệt.

```mermaid
flowchart TB
    APP["Ứng dụng / hạ tầng"] --> INS["Instrumentation, exporters, collectors"]
    INS --> PROM[("Prometheus • Metrics")]
    INS --> LOKI[("Loki • Logs")]
    INS --> TEMPO[("Tempo • Traces")]

    USER["Người dùng"] --> UI["Trình duyệt: Grafana UI"]
    UI -->|"Panel queries, thời gian, variables"| SERVER["Grafana server / data source plugin"]
    SERVER <-->|"PromQL"| PROM
    SERVER <-->|"LogQL"| LOKI
    SERVER <-->|"TraceQL / trace ID"| TEMPO
    SERVER -->|"Kết quả / data frames"| UI
    UI --> TRANS["Transformations + field options"]
    TRANS --> PANEL["Time series / Stat / Table / Logs / Trace view"]
    PANEL --> USER
```

Sơ đồ mô tả tuyến phổ biến với data source được truy vấn qua Grafana server. Chi tiết có thể thay đổi tùy plugin và cấu hình truy cập, nhưng các ý chính vẫn là: **backend cung cấp dữ liệu, truy vấn chọn dữ liệu, panel quyết định cách hiển thị**.

### Backend nào chịu trách nhiệm cho tín hiệu nào?

| Loại tín hiệu | Cách tạo và lưu phổ biến | Ngôn ngữ/truy vấn | Kết quả Grafana có thể hiển thị |
|---|---|---|---|
| **Metrics** | Ứng dụng/exporter công bố counter, gauge, histogram; Prometheus thường *scrape* endpoint hoặc nhận qua cơ chế ghi tương thích | PromQL | Chuỗi giá trị theo thời gian, Stat, Gauge, Heatmap |
| **Logs** | Ứng dụng ghi log; Grafana Alloy hoặc collector/agent tương thích thu thập và chuyển đến Loki | LogQL | Dòng log có timestamp, nhãn và nội dung; số lượng log theo thời gian |
| **Traces** | Ứng dụng tạo spans với OpenTelemetry hoặc SDK tương thích; collector chuyển traces đến Tempo | TraceQL hoặc tra cứu trace ID | Các spans, quan hệ cha–con và thời lượng trong trace waterfall |

Một thao tác thanh toán có thể đồng thời làm tăng counter request, ghi một dòng log lỗi và tạo trace gồm nhiều spans. Ba tín hiệu có nguồn gốc chung nhưng **không tự động liên kết** chỉ vì ba backend đã được thêm vào Grafana: cần nhãn, trace ID và cấu hình liên kết phù hợp.

## 2. Dữ liệu được tạo và đưa đến backend như thế nào?

Giả sử dịch vụ `checkout` xử lý yêu cầu HTTP:

1. Ứng dụng tăng metric `http_server_requests_total{service="checkout",status="500"}` khi có phản hồi lỗi. Nếu có histogram thời lượng, ứng dụng cũng cập nhật các bucket tương ứng.
2. Ứng dụng xuất một bản ghi log, ví dụ `level=error service=checkout trace_id=abc123 message="payment timeout"`. Agent/collector đọc log và gửi tới Loki với các nhãn đã cấu hình.
3. SDK tracing tạo span cho yêu cầu và các lời gọi tới dịch vụ khác; các span mang cùng trace ID được gửi qua collector đến Tempo.
4. Backend lưu và lập chỉ mục theo mô hình của riêng nó. Prometheus chủ yếu lưu chuỗi số với nhãn; Loki lập chỉ mục theo nhãn của luồng log; Tempo lưu traces và hỗ trợ tìm kiếm theo khả năng/cấu hình của backend.

Hai lưu ý quan trọng:

- **Scrape khác push:** Prometheus thường chủ động kéo metrics từ endpoint `/metrics`; logs và traces thường được agent/collector đẩy đi. Không nên diễn giải mọi dữ liệu là ứng dụng gửi thẳng vào Grafana.
- **Nhãn quyết định khả năng tìm kiếm:** Metric có thể dùng nhãn `service="checkout"`, còn log dùng `service_name="checkout"` và trace dùng thuộc tính `resource.service.name="checkout"`. Cần hiểu ánh xạ giữa các hệ thống; đừng giả định cú pháp hoặc tên trường hoàn toàn giống nhau.

## 3. Điều gì xảy ra khi người dùng mở dashboard?

Một dashboard gồm nhiều panel; mỗi panel có thể có nhiều query hoặc nhiều data source. Với một panel Time series điển hình, đường đi gồm các bước sau.

### Bước 1 — Trình duyệt tải cấu hình dashboard

Grafana UI nhận định nghĩa dashboard: bố cục panel, truy vấn, data source, biến, lựa chọn hiển thị, liên kết và quyền truy cập. Người dùng chọn khoảng thời gian, chẳng hạn **Last 30 minutes**, cùng giá trị biến `service=checkout`. Cấu hình này xác định câu hỏi Grafana sẽ đặt ra, **chưa phải dữ liệu biểu đồ**.

### Bước 2 — Grafana hình thành truy vấn cụ thể

Trong panel, người xây dashboard cấu hình PromQL, LogQL hoặc query editor phù hợp. Grafana thay biến và các macro của nó, truyền thời gian bắt đầu/kết thúc, chế độ query, độ phân giải mong muốn (chẳng hạn `maxDataPoints`, `intervalMs`) và các tùy chọn khác.

Ví dụ, panel số yêu cầu mỗi giây dùng PromQL:

```promql
sum(
  rate(
    http_server_requests_total{
      service="$service"
    }[$__rate_interval]
  )
)
```

Khi `$service` là `checkout`, Grafana sẽ dùng giá trị đó để tạo truy vấn thực gửi đến Prometheus. `$__rate_interval` là macro của Grafana dành cho cửa sổ tính `rate()` phù hợp hơn với chu kỳ lấy mẫu và độ phân giải truy vấn. Các macro này **không phải cú pháp PromQL nguyên thủy** khi chạy trực tiếp trong Prometheus.

Nếu biến cho phép chọn nhiều dịch vụ hoặc chọn *All*, bộ lọc bằng regex thường phù hợp hơn, ví dụ `service=~"$service"`, đồng thời cần cấu hình cách biến mở rộng. Việc chọn sai toán tử `=`/`=~` là nguyên nhân thường gặp của panel trống.

### Bước 3 — Grafana gửi yêu cầu đến data source

Với các data source phía server phổ biến, trình duyệt gửi yêu cầu query đến Grafana backend, thường thông qua API như `/api/ds/query`. Grafana xác định data source/plugin, xử lý ngữ cảnh truy cập và dùng kết nối đã cấu hình để truy vấn backend tương ứng. Với Prometheus, điều này thường dẫn tới API truy vấn tức thời hoặc truy vấn theo khoảng thời gian; với Loki và Tempo, endpoint và kiểu kết quả sẽ khác.

Credentials và thông tin kết nối cần được cấu hình đúng cách tại data source; người dùng cuối không nên phải chèn mật khẩu backend trong query của panel. Một số plugin có cách thực thi hoặc cơ chế truy cập khác nhau, vì vậy không nên mặc định mọi truy vấn đều có tuyến mạng giống hệt nhau.

### Bước 4 — Backend thực thi truy vấn

Prometheus chọn các chuỗi metric phù hợp nhãn và khoảng thời gian, tính `rate()` và `sum()` rồi trả mẫu số theo từng mốc thời gian. Loki lọc stream/line theo LogQL và có thể tổng hợp số lượng log. Tempo tìm traces hoặc trả trace theo ID.

Đây là điểm phân biệt quan trọng: **Prometheus tính giá trị của PromQL; Grafana không tự tính lại toàn bộ PromQL từ metric thô**. Tương tự, LogQL được backend Loki xử lý, còn khả năng truy vấn TraceQL dựa vào Tempo.

### Bước 5 — Grafana nhận và chuẩn hóa kết quả

Data source plugin đưa kết quả về dạng dữ liệu mà panel có thể dùng; Grafana thường biểu diễn dữ liệu dưới dạng **data frames**. Một frame gồm các field có kiểu dữ liệu như `time`, `number`, `string`; field có thể kèm nhãn và metadata. Ví dụ khái niệm của một chuỗi request rate:

| Time (UTC) | Value | Labels |
|---|---:|---|
| 10:00:00 | 42,6 | `service=checkout` |
| 10:00:15 | 45,2 | `service=checkout` |
| 10:00:30 | 44,1 | `service=checkout` |

Đây là **minh họa dữ liệu đã tính theo request/giây**, không phải định dạng JSON bắt buộc của API. Log có thể có field timestamp, line và nhãn; kết quả trace có cấu trúc span/trace phù hợp với trình hiển thị traces. Không phải mọi loại tín hiệu đều biến thành một bảng số hai cột.

### Bước 6 — Panel biến dữ liệu thành hình ảnh

Trong đường đi của dashboard thông thường, Grafana frontend áp dụng các phép biến đổi được cấu hình cho panel, chẳng hạn lọc field, đổi tên field, tính toán bổ sung hoặc ghép dữ liệu. Sau đó panel đọc các field và tùy chọn hiển thị: đơn vị, chiều trục, màu, legend, threshold, value mapping và liên kết đến nơi điều tra tiếp.

Ví dụ:

- **Time series** đặt timestamp trên trục X và request/giây trên trục Y.
- **Stat** có thể rút kết quả thành giá trị cuối cùng hoặc tổng theo phép tính đã chọn.
- **Table** thể hiện các cột, có thể đổi tên, sắp xếp và áp dụng value mappings.
- **Logs** chú trọng timestamp, nhãn và nội dung từng dòng log.
- **Trace view** thể hiện các span theo thời gian và quan hệ gọi lẫn nhau.

Không phải mọi phép xử lý đều ở trình duyệt: data source, server-side expressions và một số plugin cũng có thể xử lý dữ liệu trước khi trả về. Nhưng với panel transformations thông thường, nên xem đây là **bước sau query**, khác với phép toán nằm trong PromQL/LogQL.

## 4. Những yếu tố khiến cùng backend cho ra hình ảnh khác nhau

| Thành phần | Nó thay đổi điều gì? | Ví dụ lỗi dễ gặp |
|---|---|---|
| **Time range** | Cửa sổ thời gian được hỏi, ví dụ 15 phút hay 24 giờ | Lỗi xảy ra hôm qua nhưng dashboard đang xem 15 phút gần nhất |
| **Resolution / step** | Mật độ điểm theo thời gian; Grafana cân nhắc độ rộng biểu đồ và các ngưỡng tối thiểu | Bước quá lớn khiến đỉnh tăng ngắn bị làm mờ |
| **Variables** | Giá trị được thay vào bộ lọc query | `service` trên metric khác tên nhãn của logs |
| **Query functions** | Ý nghĩa thống kê của giá trị | Vẽ counter tích lũy thay cho `rate()` rồi hiểu nhầm là lưu lượng hiện tại |
| **Transformations** | Field/hàng/chuỗi được giữ, ghép hoặc tính lại | `Reduce` làm mất trục thời gian, `Join` thiếu khóa ghép làm rỗng bảng |
| **Field options** | Cách con số được định dạng và trình bày | Giá trị latency tính bằng giây nhưng hiển thị với đơn vị millisecond |
| **Timezone** | Cách hiển thị mốc thời gian theo vùng giờ | Đọc nhầm thời điểm sự cố khi so sánh với log ở UTC |
| **Refresh interval** | Tần suất gửi truy vấn mới | Biểu đồ chưa cập nhật vì dashboard tắt auto-refresh |

Đặc biệt, `maxDataPoints` và `intervalMs` là chỉ dẫn/điều kiện giúp quyết định độ phân giải; không thể xem chúng là cam kết rằng mọi backend luôn trả chính xác một số điểm cố định.

## 5. Ví dụ xuyên suốt: từ HTTP 500 đến biểu đồ và trace

Một đội vận hành thấy tỷ lệ lỗi của `checkout` tăng lúc 10:05. Họ có thể đi từ một chỉ số tổng hợp đến chi tiết bằng ba loại tín hiệu.

**Bước A — Metrics cho biết “bao nhiêu, từ lúc nào”.** Panel Time series truy vấn tỷ lệ phản hồi HTTP 5xx:

```promql
100 *
sum(
  rate(http_server_requests_total{
    service="checkout",
    status=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_server_requests_total{
    service="checkout"
  }[$__rate_interval])
)
```

Nếu ứng dụng thực sự xuất metric và nhãn như ví dụ, kết quả là **tỷ lệ phần trăm lỗi trong lưu lượng** theo cửa sổ tính của `rate()`. Panel nên đặt unit là **Percent (0–100)**. Khi không có traffic hoặc thiếu series, biểu thức có thể trả *No data*; không nên tự hiểu *No data* là 0% lỗi. Tên metric/nhãn phải được điều chỉnh cho phù hợp dữ liệu thực tế.

Để xem độ trễ p95, khi backend dùng histogram cổ điển có metric bucket như dưới đây:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{
      service="checkout"
    }[$__rate_interval])
  )
)
```

Kết quả ở **giây** nếu metric bucket có hậu tố `_seconds_bucket` đúng như định nghĩa. Query này phù hợp với histogram cổ điển; native histogram hoặc tên metric khác cần biểu thức tương ứng.

**Bước B — Logs giải thích “đã có thông báo lỗi gì”.** Từ cùng khoảng thời gian và dịch vụ, mở Explore với Loki:

```logql
{service_name="checkout"} |= "timeout"
```

Explore trả các dòng log phù hợp. Nếu câu log có `trace_id`, người vận hành có thể mở liên kết đến trace tương ứng khi **derived field/data link** và data source Tempo đã được cấu hình. Một nhãn Loki `service_name` phải thực sự tồn tại trong dữ liệu đã ingest; Grafana không tự suy ra nó từ nhãn metrics.

**Bước C — Traces giải thích “request chậm/hỏng ở bước nào”.** Với Tempo, có thể tra cứu trace theo trace ID lấy từ log hoặc dùng TraceQL để tìm traces, ví dụ:

```traceql
{ resource.service.name = "checkout" }
```

Khi mở một trace, người dùng thấy tổng thời lượng, các spans của `checkout` và downstream services, trạng thái và thời điểm từng đoạn xử lý. Truy vấn TraceQL phụ thuộc dữ liệu span attributes thực sự được thu thập và khả năng tìm kiếm của Tempo.

Để đường đi **metrics → logs → traces** hoạt động liền mạch, hệ thống cần có các điểm nối rõ ràng: nhãn dịch vụ tương ứng, trace ID được đưa vào log, liên kết derived fields hoặc data links, và nếu dùng metrics exemplars thì phải xuất exemplars cùng cấu hình truy vấn/hiển thị phù hợp. Chỉ thêm ba data source vào dashboard không đủ để tự động ghép các tín hiệu.

## 6. Ba chỗ cần phân biệt: truy vấn, transformation và hiển thị

Xem một yêu cầu “tính request/giây, hiển thị một số duy nhất màu đỏ nếu vượt ngưỡng”:

1. **Query:** `rate()` và `sum()` trong PromQL tạo chuỗi request/giây; phép toán này chạy tại Prometheus.
2. **Transformation/reduction:** Panel có thể chọn giá trị cuối cùng của chuỗi hoặc biến đổi các field. Chọn *Last* khác *Mean* trên cùng khoảng thời gian, nên con số cuối khác nhau.
3. **Visualization/field config:** Stat hiển thị con số theo đơn vị `req/s` và đổi màu khi vượt threshold. Threshold chỉ định dạng theo điều kiện đã đặt; bản thân nó không chứng minh có alert đã phát đi.

Tương tự, một panel Table có thể lấy số lỗi và tổng số request từ hai query, ghép kết quả theo khóa/thời gian rồi tính tỷ lệ. Tuy nhiên nếu công thức cần xử lý thống kê của chuỗi thời gian, thường nên tính tại backend khi khả thi để đảm bảo ngữ nghĩa và hiệu suất, tránh ghép nhầm các timestamp hoặc nhãn.

**Grafana Alerting** là đường xử lý khác: quy tắc alert được đánh giá theo lịch tại hệ thống alerting, độc lập với việc người dùng có đang mở panel hay không. Một ngưỡng màu đỏ trong dashboard không tự tạo alert rule.

## 7. Khi biểu đồ sai hoặc trống, kiểm tra từ đâu?

Thay vì chỉ sửa màu hay panel, hãy truy ngược theo các lớp:

| Dấu hiệu | Khả năng thường gặp | Cách kiểm tra thực tế |
|---|---|---|
| *No data* ở mọi panel | Data source lỗi kết nối, query ngoài thời gian có dữ liệu, backend chưa ingest | Kiểm tra data source/connection, chạy truy vấn tối giản trong **Explore**, mở rộng time range |
| Một panel trống nhưng backend vẫn có dữ liệu | Sai tên metric, nhãn, biến, regex, query mode hoặc transformation | Xem **Query inspector** để đối chiếu truy vấn thực và response; tạm bỏ transformation |
| Đường tăng mãi dù lưu lượng ổn định | Đang vẽ giá trị counter tích lũy | So sánh metric thô với `rate(counter[window])` |
| Giá trị latency lệch 1.000 lần | Nhầm giây và millisecond | Đối chiếu tên metric, tài liệu instrument và unit panel |
| Sự cố ngắn không thấy trên chart | Time range hoặc step/độ phân giải quá thô | Thu hẹp khoảng thời gian, kiểm tra interval, min interval và `maxDataPoints` |
| Panel chậm | Truy vấn dài, nhiều chuỗi nhãn, regex tốn chi phí hoặc quá nhiều panel cùng refresh | Xem thời gian truy vấn trong inspector, giảm phạm vi query, cân nhắc recording rules/tối ưu backend |
| Không nhảy được từ log sang trace | Thiếu trace ID, parse sai field, chưa cấu hình derived field/data link | Kiểm tra dòng log thật, trường trace ID và cấu hình liên kết tới Tempo |

Cách điều tra có thể lặp lại:

1. Mở **Explore** và chạy query tối giản trực tiếp trên đúng data source.
2. Kiểm tra **time range, timezone, variable values** và nhãn thật trong dữ liệu.
3. Dùng **Query inspector** tại panel để xem query đã mở rộng biến, request, response và thông tin thời gian nếu được cung cấp.
4. So sánh dữ liệu trả về với phần hiển thị; tạm vô hiệu hóa transformations hoặc đổi panel sang Table để nhìn field.
5. Chỉnh lại query, phép biến đổi, unit hoặc link tùy nơi phát hiện sự khác biệt.

Nếu backend hoàn toàn không có mẫu/log/span trong thời gian đang xét, việc đổi loại biểu đồ không tạo ra dữ liệu mới.

## 8. Quyền truy cập và chi phí truy vấn nằm ở đâu?

- **Trình duyệt:** thể hiện dashboard, nhận tương tác, gửi truy vấn và render; việc mở panel hoặc đổi biến có thể tạo các truy vấn mới.
- **Grafana server và cấu hình data source:** xử lý phiên/ủy quyền ở mức ứng dụng, kết nối tới nguồn dữ liệu và sử dụng cấu hình bảo mật phù hợp. Cần phân quyền thư mục/dashboard và data source theo yêu cầu tổ chức; quyền xem dashboard không nên được xem là thay thế cho kiểm soát dữ liệu tại backend.
- **Backend quan sát:** quyết định dữ liệu có sẵn, giới hạn truy vấn và chi phí xử lý. Khoảng thời gian dài, nhiều chuỗi có cardinality cao, truy vấn log rộng hoặc refresh quá thường xuyên đều có thể gây tải lớn.

Dashboard có 10 panel có thể phát sinh nhiều truy vấn mỗi lần refresh; số lượng thực còn tùy số target, data source và cache. Khi xây dashboard cho trực sự cố, nên ưu tiên khoảng thời gian hợp lý, query chọn lọc, nhãn có ý nghĩa, giới hạn độ phân giải và interval refresh vừa đủ. Caching, recording rules hoặc cơ chế tối ưu sẵn có có thể giảm tải, tùy backend và phiên bản/cấu hình triển khai.

## 9. Bài thực hành nhỏ: tự lần theo một panel

Giả sử Prometheus đã có metric `http_server_requests_total` với nhãn `service`. Thực hiện trên một môi trường thử nghiệm có quyền truy cập:

1. Vào **Explore → Prometheus**, chạy `http_server_requests_total{service="checkout"}` và quan sát counter thô. Nếu không có dữ liệu, kiểm tra tên metric/nhãn trước khi tiếp tục.
2. Chạy `sum(rate(http_server_requests_total{service="checkout"}[$__rate_interval]))` và so sánh với counter: đây là request/giây, không phải tổng request tích lũy.
3. Tạo panel **Time series**, đặt time range khoảng 30 phút và unit phù hợp; thay đổi time range để quan sát số điểm và hình dạng biểu đồ.
4. Mở **Query inspector**; nhận diện query sau khi Grafana xử lý macro và nhìn response/data frames.
5. Đổi visualization sang **Stat**, thử phép giảm *Last* rồi *Mean*. Ghi nhận vì sao một chuỗi thời gian có thể dẫn đến hai con số khác nhau.
6. Nếu có Loki và Tempo, chạy truy vấn log theo dịch vụ rồi thử mở trace ID từ log; ghi lại các bước cấu hình còn thiếu nếu liên kết chưa hoạt động.

Sau bài thực hành, hãy tự trả lời: **dữ liệu đầu tiên xuất hiện ở đâu, query thực thi ở đâu, bước nào quyết định đơn vị và màu sắc, và nếu panel không có dữ liệu thì nên bắt đầu điều tra ở lớp nào?** Đó là cách sử dụng Grafana như công cụ phân tích hệ thống thay vì chỉ như một công cụ vẽ đồ thị.

## Ghi nhớ

Một biểu đồ Grafana có thể được mô tả bằng chuỗi **tín hiệu được tạo → backend lưu và truy vấn → Grafana nhận data frames → transformations và field options → panel render trong trình duyệt**. Để đọc biểu đồ đúng, luôn kiểm tra *nguồn dữ liệu, câu truy vấn, khoảng thời gian, phép biến đổi và đơn vị*; để điều tra sâu hơn, kết nối metrics, logs và traces bằng các nhãn và định danh chung đã được instrument và cấu hình rõ ràng.
