# Đi từ panel đến Explore hoặc công cụ điều tra bên ngoài trong Grafana

## 1. Từ tín hiệu trên panel đến bằng chứng cần kiểm tra

Một dashboard giám sát có thể cho thấy **HTTP 5xx ratio** của dịch vụ `checkout` tăng từ 0,3% lên 4,2% trong 15 phút. Một Stat chuyển đỏ giúp người trực nhận biết vấn đề, nhưng bản thân Stat không trả lời được: request lỗi thuộc route nào, metric có bị mất mẫu không, log nào ghi timeout, trace nào cho thấy dependency chậm, và có bản triển khai nào diễn ra cùng lúc?

Người trực cần chuyển từ **panel đang xem** đến một nơi cho phép **điều tra chủ động**:

- **Grafana Explore:** xem và chỉnh query, thay phạm vi thời gian, thay selector, so kết quả metrics/logs/traces khi các data source tích hợp hỗ trợ.
- **Công cụ bên ngoài:** runbook, hệ thống quản lý sự cố/ticket, log search, APM/tracing, bảng triển khai hoặc hệ thống inventory của tổ chức.
- **Liên kết tới một dấu vết cụ thể:** từ label, một điểm dữ liệu, `trace_id` trong log hoặc exemplar tới trang chứa ngữ cảnh tương ứng.

Bài học thuộc chương **Liên kết tương tác** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Phạm vi mô-đun là thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### Kết quả học tập

Sau bài này, người học có thể:

1. Quyết định **mở Explore**, dùng **Panel link/Data link**, hay chuyển tới **hệ thống ngoài** cho từng câu hỏi điều tra.
2. Mở query từ panel trong Explore theo chức năng thực sự được hỗ trợ; xác minh **data source, query, biến và time range** có được giữ đúng không.
3. Tạo Data link dựa trên **series label**, **giá trị điểm**, **field cùng hàng Table** và **dashboard variables**, thay vì hard-code đối tượng sai.
4. Thiết kế URL mang **service, environment, route, pod, khoảng thời gian và trace ID** khi cần; phân biệt URL encoding với regex/string escaping.
5. Xây luồng **Prometheus metric → Explore Loki logs → Tempo trace** và liên kết tới runbook/ticket mà không nhầm ngữ nghĩa metrics/logs/traces.
6. Kiểm tra **an toàn, phân quyền, dữ liệu nhạy cảm, No data, tính tương thích phiên bản và provisioning** trước khi dùng link trong vận hành.

> **Nguyên tắc:** Liên kết điều tra hữu ích phải mang theo **bằng chứng và ngữ cảnh đủ để kiểm chứng**. Một nút “Explore” mở sai data source, hay một link ticket chỉ có tên service nhưng mất thời điểm sự cố, đều dễ dẫn tới kết luận sai.

## 2. Bốn hướng đi từ cùng một panel

Giả sử panel tên **“Checkout HTTP 5xx ratio – 15m”** hiển thị Time series từ Prometheus. Người trực thấy điểm bất thường lúc 10:12.

| Mục tiêu ngay sau khi nhấp | Đích phù hợp | Cần giữ gì? | Không được suy ra |
|---|---|---|---|
| Xem PromQL và thay selector, cửa sổ rate | **Grafana Explore với Prometheus** | Query, data source, service/environment, thời gian | Một điểm trên biểu đồ là một request cụ thể |
| Tìm log timeout cùng giai đoạn | **Explore với Loki** | Service/environment, khoảng thời gian, nhãn thực của log | Một log timeout luôn là HTTP 5xx request |
| Mở request có trace ID cụ thể | **Tempo Trace view** hoặc công cụ tracing ngoài | **Trace ID hợp lệ**, nguồn/tenant và quyền | p95 spike tự cho biết trace ID nào gây ra |
| Theo quy trình xử lý lỗi | **Runbook, ticket, incident tool** | Service, môi trường, mốc thời gian, link tới bằng chứng | URL/ticket tự chứng minh nguyên nhân hoặc cấp quyền |

```mermaid
flowchart TD
    P[Panel 5xx ratio có spike]
    E[Explore Prometheus<br/>kiểm tra query/labels/rate]
    L[Explore Loki<br/>tìm logs cùng thời gian]
    T[Tempo Trace view<br/>mở trace_id thật]
    R[Runbook / ticket / incident<br/>công cụ bên ngoài]
    P -->|Mở Explore/query hiện có| E
    P -->|Data/Panel link có filter| L
    E -->|Điều tra thêm| L
    L -->|Log có trace_id| T
    P -->|External link| R
    E -->|Đính kèm query/bằng chứng| R
    T -->|Đính kèm trace URL| R
```

**Explore không phải hệ thống lưu sự cố.** Đây là nơi kiểm tra/truy vấn dữ liệu tương tác. Ticket hoặc runbook lại giúp ghi nhận diễn biến, chủ sở hữu và bước phản ứng. Một luồng điều tra tốt cho phép **đi qua các nguồn** và **quay lại dashboard** mà không mất đối tượng hay thời gian.

## 3. Phân biệt cách mở Explore với Panel link và Data link

### 3.1. Chức năng mở Explore từ panel

Trên những phiên bản, visualization và data source được hỗ trợ, menu của panel có thể có hành động như **Explore** hoặc **Open in Explore**. Hành động này thường là con đường tiện lợi nhất để **mang query hiện có sang môi trường khám phá**, thay vì tự xây một URL chứa trạng thái Explore.

Tuy nhiên, cần **kiểm tra thực tế** những phần đã được mang qua:

- Data source và query ở panel có được mở đúng trong Explore không?
- Biến dashboard như `service` đã được nội suy hay Explore còn biểu thức `$service` không được giải quyết?
- Có giữ **dashboard time range**, panel relative time override hoặc time shift hay không?
- Nếu panel có nhiều queries (A, B, C), Explore mở một hay nhiều query?
- Có giữ transformation và field overrides không? **Không nên mặc định** chúng xuất hiện trong Explore; Explore thường tập trung vào dữ liệu/query.

**Không phỏng đoán** hành vi chỉ từ tên hành động. Một số data source/plugin hoặc chế độ visualization không có lựa chọn này; khi đó sử dụng cơ chế liên kết được hỗ trợ và kiểm tra kết quả.

### 3.2. Panel link

**Panel link** là đường dẫn được cấu hình cho **toàn panel**, ví dụ “Mở Logs của checkout” hoặc “Runbook HTTP 5xx”. Nó hợp lý nếu hành động không phụ thuộc **một điểm giá trị cụ thể**, hoặc dashboard variables đã chứa đủ ngữ cảnh.

Ví dụ panel tổng quan chỉ có một `service=checkout`; link mở một công cụ tìm log theo service/time range có thể lấy trực tiếp biến dashboard. Nhưng panel gồm nhiều series `checkout`, `catalog`, `payment` thì một Panel link chung **không tự biết người trực muốn series nào**.

### 3.3. Data link

**Data link** được gắn với field, row hoặc điểm/series có khả năng tương tác tùy visualization. Data link phù hợp khi:

- Người trực nhấp **hàng service=payment** trong Table và cần mở đúng payment.
- Người trực nhấp một điểm time series và muốn sử dụng **series label/timestamp**.
- Người trực nhấp một `trace_id` trong bảng logs và muốn mở **trace cụ thể**.

Mỗi loại panel có cách click khác nhau; có thể nhấp vào tên field, giá trị, điểm trên đường, tooltip/menu hoặc một mục `One click` nếu phiên bản hỗ trợ. **Không giả định một cú nhấp vào bất kỳ chỗ nào trên panel đều có cùng context**.

### 3.4. Dashboard link khác gì?

**Dashboard link** chủ yếu phục vụ điều hướng ở phạm vi dashboard, thường có tùy chọn chuyển time range/variables hiện tại. Bài này tập trung vào **panel → Explore/công cụ ngoài**: một liên kết từ một giá trị cụ thể cần Data link, còn một hành động chung của panel cần Panel link hoặc lệnh Explore có sẵn.

| Cơ chế | Đầu vào tự nhiên | Khả năng chọn đúng điểm/hàng | Lưu ý |
|---|---|---|---|
| Menu **Explore** | Query đang định nghĩa panel | Không nhất thiết | Kiểm tra query/time/datasource khi mở |
| **Panel link** | Context dashboard/panel | Thường không tự nhận context từng điểm | Phù hợp runbook hoặc công cụ lọc theo biến |
| **Data link** | Context field/row/series/điểm | Có thể, tùy visualization | Cần xác minh biến context thật |
| **Dashboard link** | Variables/time chung của dashboard | Không phải lựa chọn chính cho một điểm | Phù hợp chuyển dashboard |

## 4. Xác định hợp đồng điều tra trước khi viết link

Mỗi đích cần tập thông tin tối thiểu. Hãy viết thành **hợp đồng điều hướng**:

| Thông tin | Vai trò | Nơi lấy | Kiểm tra khi sang đích |
|---|---|---|---|
| `service` | Chọn workload | Dashboard variable, series label, field của Table | Đúng **value** mà nguồn đích hiểu |
| `environment` | Tránh nhầm prod/staging | Variable, field, ngữ cảnh đã kiểm soát | Không rơi khỏi filter hoặc vượt tenant |
| `cluster` / `namespace` | Thu hẹp phạm vi hệ thống | Nhãn, biến | Có thật ở nguồn đích |
| `route` | Điều tra endpoint | Route template label hoặc log field | Không nhầm raw path có ID riêng |
| `pod` | Xem đối tượng cụ thể | Series label/field | Nguồn đích cũng biết pod đó |
| `from` / `to` | Cửa sổ sự cố | Dashboard time range hoặc khoảng quanh điểm | Cùng mốc tuyệt đối, đúng đơn vị |
| `trace_id` | Định danh trace | Log/exemplar có ID thật | Chuỗi hợp lệ, vẫn còn trong retention |
| `datasource/tenant` | Nguồn và biên quyền | Cấu hình, quyền backend | Không dùng tham số URL thay quyền thật |

**Không phải mọi link cần mọi trường.** Runbook chung có thể chỉ cần loại sự cố và service; một trace link cần trace ID. Nhưng nếu người dùng điều tra spike vào hôm qua, **khoảng thời gian tuyệt đối** thường quan trọng hơn việc giữ dropdown “Last 1h”.

### 4.1. Giá trị kỹ thuật khác nhãn hiển thị

Dropdown có thể hiển thị **“Checkout API”** nhưng value query là `checkout`. Truyền text thay cho value có thể làm Loki/Prometheus trả No data. Tương tự, `resource.service.name` của Tempo là tên attribute, không mặc định là nhãn `service` như Prometheus.

### 4.2. Click từ bảng và click từ biểu đồ có nguồn ngữ cảnh khác nhau

Trong Table, service thường nằm ở **cột cùng hàng**. Trong Time series, service có thể nằm trong **field labels**. Trong Stat, giá trị hiển thị có thể là `0.042` còn service lấy từ **variable/label**, không phải từ số 0.042.

Khi cấu hình, ghi rõ “field nào chứa định danh”, thay vì chỉ thử một trường hợp trùng hợp giá trị.

## 5. Bước 1: mở query gốc từ panel trong Explore

### 5.1. Quy trình thực hành

1. Mở dashboard chứa panel cần điều tra.
2. Chọn **service/environment** đúng và khoanh vùng **time range** chứa bất thường.
3. Mở menu panel, tìm hành động **Explore / Open in Explore** nếu UI phiên bản hiện tại cung cấp.
4. Trong Explore, xác minh **data source** được chọn đúng, ví dụ Prometheus production.
5. Kiểm tra **query expression** sau khi chuyển, nhất là selectors, variables, step và rate window.
6. Xác minh thời gian **From/To**; chú ý panel có time override/time shift.
7. Chạy lại query, thử **Table view** hoặc xem raw series/labels để xác định đúng service và nguồn.
8. Tạo bản query thử (sửa selector, mở rộng một nhãn, đổi bước) để tìm nguyên nhân; không sửa dashboard production ngay.
9. Nếu cần quay lại, dùng đường điều hướng hiện có, link dashboard gốc hoặc browser history phù hợp.

**Lưu ý:** Không phải mọi panel đều có nút Explore; không phải mọi phiên bản chép đầy đủ state từ panel, nhất là transformations/field overrides. Nếu muốn xác nhận “panel đang hiển thị 4,2%” mà Explore raw trả 0.042, đó có thể chỉ do Unit Percent (0.0–1.0), không phải khác dữ liệu.

### 5.2. Ví dụ PromQL: tỷ lệ HTTP 5xx

Giả sử ứng dụng xuất counter `http_requests_total` với labels `service`, `environment` và `status`. Các tên này là **giả định học tập**, phải xác minh trong Explore.

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Trong Explore:

- Kết quả `0.042` là **tỷ số 0–1**, hiển thị trong panel với Unit Percent (0.0–1.0) là **4,2%**.
- Kiểm tra cùng population giữa **tử số** (5xx) và **mẫu số** (tất cả requests).
- Thay `service` hoặc `status` chỉ khi người trực biết các labels đó được instrument đúng.
- Kiểm tra **mẫu số bằng 0/thiếu** thay vì coi No data là 0% lỗi.
- Nếu mục tiêu là lỗi từng route, có thể đổi grouping sang `route` **khi label có thật**, nhưng phải giữ đúng phạm vi và cửa sổ.

**Mở Explore giúp kiểm tra câu hỏi dữ liệu**, không chỉ xem lại màu đỏ của panel.

### 5.3. Explore và Grafana transformations

Panel có thể áp **Calculate field, Reduce, Join, Filter** rồi mới hiển thị. Khi mở Explore, data source query có thể **chưa** mang theo kết quả transformations như panel.

Ví dụ:

- Query A trả 5xx count; query B trả request count.
- Transformation trong panel tính `error_ratio = A/B`.
- Explore chỉ hiển thị query A/B riêng hoặc dạng dữ liệu gốc, **không nhất thiết có field `error_ratio`**.

Khi cần tái hiện chính xác, ghi cả **query result, thứ tự transformations và Value options/Calculation của visualization**. Dùng Panel inspector/Inspect data theo khả năng phiên bản để phân biệt raw frame và kết quả sau transformations.

## 6. Bước 2: đào sâu metrics trong Explore trước khi đổi nguồn

Khi một Time series báo spike, cần xác minh nó là **bất thường thật** hay **cách query/lấy mẫu tạo ảo giác**.

### 6.1. Câu hỏi kiểm tra metrics

| Hiện tượng trên panel | Kiểm tra trong Explore |
|---|---|
| 5xx ratio tăng | Tử/mẫu riêng, traffic denominator, region/route/pod, data freshness |
| p95 tăng | Histogram buckets, range window, phân phối, số request và aggregation |
| Throughput giảm đột ngột | Counter reset, scrape gap, pod mất scrape, thay traffic thật |
| Queue sâu hơn | Giá trị gauge thực, thay capacity, backlog qua thời gian |
| CPU “90%” | Raw CPU cores, mẫu số quota/capacity, Unit có chọn sai không |
| Stat đỏ nhưng đường cuối xanh | Stat dùng Max hay Last, Instant vs Range, time overrides |

Giả sử panel dùng:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="${environment}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Khi mang sang Explore, cần kiểm tra các **biến dashboard đã được nội suy đúng**. Nếu Explore không có cùng variable context, hãy sử dụng **query đã nội suy hoặc selector cố định hợp lệ để chẩn đoán**; không giả định `${service:regex}` tự hoạt động ở mọi nơi/phiên bản.

### 6.2. Query type quyết định con số nào bạn đang nhìn

- **Range query:** chuỗi qua nhiều timestamp, phù hợp tìm lúc spike và xu hướng.
- **Instant query:** kết quả tại một thời điểm đánh giá, phù hợp xem snapshot.
- **`rate(counter[5m])`:** requests/s tính trên cửa sổ 5 phút tại từng evaluation time.
- **`increase(counter[20m])`:** ước lượng số tăng trong cửa sổ 20 phút, không phải tốc độ/s.
- **`max_over_time(gauge[20m])`:** đỉnh các mẫu gauge trong cửa sổ, khác `max(gauge)` theo các series tại một thời điểm.

Việc chuyển một biểu đồ Range sang query Instant hoặc đổi cửa sổ rate làm **thay dữ liệu được hỏi**, không chỉ cách trình bày. Vì vậy nên giữ query gốc làm mốc so sánh trước khi chỉnh.

## 7. Đi từ metrics panel sang Loki Explore

Khi 5xx ratio tăng, một bước hợp lý là xem **logs cùng service và khoảng thời gian**. Có hai hướng thực dụng:

1. **Có sẵn Logs panel/link:** từ panel metrics bấm link “Xem logs checkout”, hoặc dùng tính năng drilldown của Grafana/plugin nếu hỗ trợ.
2. **Không có link tự động:** mở Explore, chọn Loki data source và áp filter tương ứng theo labels thật; sau đó xây một Panel link/Data link có kiểm thử cho lần sau.

### 7.1. LogQL minh họa

Giả sử Loki có stream labels `environment` và `service`:

```logql
{environment="prod", service="checkout"} |= "timeout"
```

Điều kiện `|= "timeout"` tìm **dòng log chứa chuỗi literal**. Dùng Logs mode/visualization để đọc timestamps và message. Nếu muốn đếm **số dòng log chứa timeout trong cửa sổ 15 phút**:

```logql
sum by (service) (
  count_over_time(
    {environment="prod", service="checkout"} |= "timeout" [15m]
  )
)
```

Đầu ra của `count_over_time` là **log lines/15m** khi đánh giá tại một thời điểm, **không tự là số request HTTP 5xx**. Một request có thể tạo nhiều log hoặc không tạo log; việc chọn Loki/metrics phải dựa trên câu hỏi điều tra.

### 7.2. Link mang selector sang Loki khác link mở query Prometheus

Mở Explore từ **Prometheus panel** thường hữu ích để kiểm tra **PromQL**. Nó không có nghĩa Grafana tự chuyển:

```text
Prometheus service="checkout"
        ↓ tự động?
Loki {service="checkout"}
```

thành một query LogQL hợp lệ. Muốn đi sang Loki phải có **cơ chế correlation/link đã cấu hình** hoặc người trực chủ động chọn Loki và tạo query. Tên nhãn có thể khác, ví dụ Prometheus dùng `service`, Loki lại dùng `app`.

### 7.3. Mở logs từ một điểm bất thường

Nếu người trực nhấp điểm 10:12 trên Time series:

- Cần **service/environment** của series đó.
- Cần **time range quanh 10:12** hoặc giữ khoảng sự cố đã khoanh; tránh chỉ dùng “Last 1h” hiện tại.
- Cần selector LogQL hợp lệ và giới hạn đủ hẹp.
- Nên ghi rõ link dẫn tới **Logs**, không hứa rằng điểm metrics chỉ tới một log cụ thể.

Trong trường hợp data link không có khả năng tạo range quanh click, giữ **dashboard absolute time range** và để người trực zoom thêm trong Explore. Không tự chèn biểu thức toán vào URL mà phiên bản Grafana không hỗ trợ.

## 8. Từ Loki log sang Tempo trace hoặc APM bên ngoài

Một log có thể chứa `trace_id` và `span_id` do ứng dụng ghi nhận thông qua distributed tracing context.

Ví dụ dữ liệu JSON minh họa:

```json
{
  "timestamp": "2026-12-08T03:12:41Z",
  "service": "checkout",
  "level": "error",
  "message": "payment dependency timeout",
  "trace_id": "4a7d1c9be60f4ab2bf627e931eab17d0",
  "span_id": "9cfd1208a35b61a4"
}
```

Trace ID trên là **giả định**. Nếu log không có trace ID, không thể suy từ `service=checkout` và timestamp ra **một trace duy nhất**.

### 8.1. Derived fields và correlation

Với Loki data source, những phiên bản/configuration hỗ trợ có thể định nghĩa **derived fields** để trích `trace_id` từ log và tạo link tới **Tempo** hoặc nguồn tracing khác. Nếu log là JSON, cần xem plugin trích từ parsed fields, regex trên log line hay một cơ chế khác.

Quy trình ý tưởng:

1. Instrument dịch vụ để log chứa **trace ID thật**, thuộc cùng trace được export sang Tempo/APM.
2. Trong Loki data source, cấu hình cách trích trường theo **log format thực**.
3. Gắn link nội bộ tới **Tempo data source** nếu UI/plugin hỗ trợ, hoặc URL ngoài theo contract của tracing system.
4. Mở một log có trace ID, bấm link và xác nhận đến **đúng trace**.
5. Thử trường hợp log **không có trace ID**, ID sai định dạng, trace hết retention hoặc người xem thiếu quyền.

**Derived field không tự tạo telemetry:** nếu Tempo không thu được trace vì sampling, lỗi ingest hay retention thì link có thể mở mà không thấy trace.

### 8.2. Metric exemplars

Prometheus/OpenMetrics có thể mang **exemplars** chứa thông tin tương quan như trace ID, nếu instrumentation, collector, storage và Grafana hỗ trợ. Một điểm exemplar trên Time series có thể cung cấp link tới trace mà nó đại diện.

**Không phải mọi metric sample đều có exemplar**; exemplar cũng không tự đại diện cho request gây toàn bộ spike. Nếu muốn điều tra một request cụ thể, người trực cần đối chiếu timestamp, labels và trace thực.

### 8.3. TraceQL khác mở Trace ID trực tiếp

Một biểu thức TraceQL:

```traceql
{ resource.service.name = "checkout" }
```

tìm traces liên quan một service (theo chức năng search, version, sampling/retention). Nó **không tự mở** trace có ID xác định. Một link với `trace_id` cần dùng cách mở **Trace view/trace ID** được Tempo hoặc công cụ APM đích hỗ trợ. Hãy dùng link/điều hướng chính thức do plugin sinh ra nếu có, thay vì tự đoán URL nội bộ của Trace view.

## 9. Đi ra công cụ điều tra bên ngoài: ba dạng sử dụng

Không phải điều tra nào cũng kết thúc trong Grafana. Nhiều tổ chức có runbook, công cụ incident/ticket và APM/log search riêng.

| Hệ thống ngoài | Câu hỏi giải quyết | Thông tin nên truyền | Nguy cơ |
|---|---|---|---|
| **Runbook** | Khi 5xx tăng thì làm gì? | Loại sự cố, service, môi trường khi thích hợp | Link sai phiên bản runbook, hướng dẫn cũ |
| **Incident/ticket** | Ai xử lý, diễn biến, bằng chứng? | Service, severity đã xác nhận, From/To, link dashboard/Explore | URL chứa dữ liệu nhạy cảm; tạo ticket trùng |
| **APM/Tracing** | Request hoặc dependency nào chậm? | Trace ID/thời gian/tenant theo API của công cụ | Nhầm trace, mất sampling/retention |
| **External log search** | Dòng log nào giải thích lỗi? | Service, env, query/cửa sổ thời gian, quyền | Query syntax không tương thích |
| **Deploy/release tool** | Có release liên quan mốc lỗi không? | Service, env, thời gian và version nếu có | Trùng thời điểm không chứng minh nhân quả |
| **Inventory/on-call** | Owner/service phụ trách là ai? | Service ID hoặc ownership key | Mismatch tên service, dữ liệu owner cũ |

### 9.1. Runbook link

Đường dẫn runbook thường **ít cần dữ liệu động**:

```text
https://runbooks.example.invalid/services/checkout/http-5xx
```

Đây là **URL minh họa**, không phải địa chỉ dùng thật. Nếu nhiều service có runbook riêng, nên tạo **mapping service → URL được quản trị**. Đừng cho giá trị bất kỳ từ log điều khiển domain của liên kết.

### 9.2. Link tới trang tìm kiếm của công cụ ngoài

Một hệ thống ngoài có thể nhận `service` và `environment` qua query parameters:

```text
https://investigate.example.invalid/search?service=checkout&environment=prod
```

**Không có chuẩn chung** cho tên tham số, format thời gian hay kiểu query của các công cụ APM, ticket, log search. Muốn link thực sự hoạt động, cần đọc **URL contract của công cụ đích** theo hướng dẫn tổ chức và thử với dữ liệu kiểm chứng.

### 9.3. Link tạo ticket không nên tự suy severity

Một Stat đỏ chỉ chứng minh **mốc threshold hiển thị** đã bị vượt theo cấu hình panel; **không** chứng minh đây là incident severity P1 hay Grafana Alerting đã kích hoạt. Nếu link tới form ticket có field `severity`, hãy để người trực/triage xác nhận hoặc dùng nguồn severity có thẩm quyền, không tự gán theo màu panel.

## 10. Dữ liệu nào có thể dùng khi tạo link?

### 10.1. Dashboard variables

Những biểu thức như `${service}`, `${environment}` thường đại diện **giá trị của biến dashboard**. Khi dùng trong URL, cần escape cho **URL**, không phải escape regex:

```text
https://investigate.example.invalid/search?service=${service:percentencode}&env=${environment:percentencode}
```

Đây là **mẫu ý tưởng**; xác minh modifier `:percentencode`, interpolation và URL thực trên phiên bản/loại link đang dùng. Biến `service` cho phép Multi-value đòi hỏi cách truyền **nhiều giá trị** mà công cụ ngoài hỗ trợ; không mặc nhiên rằng chuỗi `checkout,catalog` có nghĩa như hai tham số.

### 10.2. Biến của Data link theo điểm/field/hàng

Trong Data link, Grafana có những biến ngữ cảnh thường gặp:

| Biểu thức minh họa | Ngữ cảnh cung cấp | Điểm cần kiểm tra |
|---|---|---|
| `${__value.raw}` | Giá trị thô của ô/điểm được nhấp | 0.042 là ratio, **không phải service** |
| `${__value.time}` | Timestamp gắn với một điểm, nếu được hỗ trợ | Đơn vị/định dạng và có tồn tại không |
| `${__field.name}` | Tên field được click | Có phải metric name hay chỉ alias? |
| `${__field.labels.service}` | Label `service` nếu field có metadata đó | Label có thật ở frame/series này không |
| `${__data.fields["service"]}` | Giá trị cột `service` trong cùng hàng, nếu loại panel hỗ trợ | Table field có đúng tên/kiểu không |
| `${__data.fields["trace_id"]}` | Field `trace_id` của hàng, khi có | ID đúng định dạng, không rỗng |
| `${__series.name}` | Tên series, nếu visualization hỗ trợ | Tên hiển thị có thể không phải service ID |

**Không thể chọn tùy tiện một biểu thức rồi tin rằng ở mọi visualization đều có dữ liệu tương ứng.** Data link variables được cung cấp theo loại panel/field và phiên bản. Trong Table, các field theo hàng thường hữu ích; trong Time series, labels của series hoặc timestamp có thể tự nhiên hơn.

### 10.3. Ví dụ lỗi dùng nhầm giá trị

Table:

| service | env | error_ratio |
|---|---|---:|
| checkout | prod | 0.042 |
| catalog | prod | 0.003 |

Nếu gắn link vào field `error_ratio` và dùng:

```text
https://investigate.example.invalid/search?service=${__value.raw}
```

thì click checkout **có thể truyền `service=0.042`**, hoàn toàn sai. Nếu hỗ trợ field cùng hàng, thay bằng context của `service`:

```text
https://investigate.example.invalid/search?service=${__data.fields["service"]}
```

**Kiểm tra URL đã sinh**, nhất là escape, tên field sau transformations và quyền truy cập. Nếu environment cũng có ở hàng, cân nhắc lấy cả `env` từ row thay vì giả định dashboard luôn ở prod.

### 10.4. Field aliases và transformations ảnh hưởng Data link

Một Table có thể dùng **Organize fields** để đổi tên `service` thành “Dịch vụ”. Tùy transformation/field context, biểu thức tham chiếu `__data.fields["service"]` có thể không còn tìm đúng field.

Quy trình an toàn:

1. Xác định **field name thực tế ở output frame**.
2. Chọn biến link theo **field đang có**, không chỉ theo tên query ban đầu.
3. Thử link trên **hai hàng khác nhau**.
4. Khi sửa schema/transformations, chạy lại kiểm thử Data link.

## 11. Truyền khoảng thời gian: ngữ cảnh quan trọng nhất khi điều tra

### 11.1. Relative khác absolute time

Một dashboard “Last 15m” phù hợp giám sát liên tục, nhưng link tới một công cụ ngoài được nhấp **hai giờ sau khi spike** không thể mặc nhiên dùng “Last 15m” để tái hiện vụ việc.

- **Theo dõi live:** relative time range có thể phù hợp nếu mục tiêu luôn là dữ liệu mới nhất.
- **Điều tra sự cố đã xảy ra:** chọn **absolute From/To** trước khi mở link, hoặc tạo cửa sổ quanh event bằng cơ chế được hỗ trợ.
- **Postmortem/ticket:** nên lưu timestamp có timezone/định dạng được định nghĩa rõ.

Ví dụ sự cố giả định **08/12/2026, 10:05–10:20 tại Asia/Ho_Chi_Minh (UTC+07:00)**. Khoảng UTC tương ứng là **03:05–03:20Z**. URL của hệ thống ngoài có thể muốn epoch milliseconds, epoch seconds, hoặc ISO 8601 — **không tự đổi đơn vị nếu chưa biết contract**.

### 11.2. Các biến URL/time của Grafana

Trong một số ngữ cảnh data link phiên bản Grafana hỗ trợ:

```text
${__url_time_range}
${__all_variables}
${__from}
${__to}
```

- `__url_time_range` có mục đích cung cấp **tham số khoảng thời gian theo dạng URL** (có thể đã bao gồm dấu `?` mở đầu).
- `__all_variables` có mục đích cung cấp các tham số `var-...` hiện tại.
- `__from` / `__to` thường đại diện các mốc thời gian nội bộ; format và đơn vị cần xác minh theo tính năng đang dùng.

Đối với **liên kết sang dashboard Grafana khác**, có thể sử dụng tùy chọn UI **Keep time range / Include current template variables** nếu có. Với **công cụ ngoài**, không mặc định nó hiểu `from`, `to` hay `var-service` của Grafana; phải chuyển theo URL contract riêng.

### 11.3. Dấu phân tách URL và encoding

Nếu `__url_time_range` đã sinh một chuỗi bắt đầu bằng `?from=...`, thêm một `?` nữa sẽ thành `??from=...` không đúng. Nếu URL đã có query string, nối bằng `&` chứ không mở thêm `?`.

Một mẫu minh họa khi Grafana hỗ trợ đúng các biến liên quan:

```text
/d/<uid>/<slug>${__url_time_range}&${__all_variables}
```

Mẫu này **không phải URL phổ quát**: nếu biến rỗng hoặc cách nội suy khác, cần chỉnh. Đối với link bên ngoài, ưu tiên UI link editor và kiểm chứng URL cuối cùng; không dán raw string chưa mã hóa chỉ vì nó chạy được với `checkout`.

### 11.4. Panel time override và thời gian của điểm

Một panel có thể có **Relative time override** hoặc **Time shift** riêng. Link lấy **dashboard time range** chưa chắc đúng khoảng truy vấn thực của panel. Data link theo điểm có thể cung cấp timestamp của điểm click nếu hỗ trợ, nhưng truyền timestamp không tự tạo cửa sổ ±5 phút.

Khi cần mở đúng sự kiện:

1. Ghi nhận **timestamp điểm** hoặc khoảng zoom của panel.
2. Xác minh nội dung time variables mà link hỗ trợ.
3. Dùng absolute range tương ứng trong Explore/công cụ đích.
4. Khi không có cách tính window chính thức trong link editor, **không tự bịa cú pháp tính toán URL**; cho người trực chỉnh khoảng thời gian ở Explore.

## 12. Multi-value, All và escape URL

### 12.1. Ba loại escape khác nhau

| Ngữ cảnh | Ví dụ | Ý nghĩa |
|---|---|---|
| **Regex** trong PromQL/LogQL | `service=~"${service:regex}"` | Escape ký tự đặc biệt regex; hỗ trợ nhiều values theo ngữ cảnh |
| **SQL string literal** | `service IN (${service:sqlstring})` | Bao chuỗi/escape dấu nháy theo SQL |
| **URL query value** | `service=${service:percentencode}` | Mã hóa giá trị để `&`, khoảng trắng không phá URL |
| **Grafana dashboard query params** | `${service:queryparam}` | Tạo tham số kiểu `var-service=...` theo chức năng được hỗ trợ |

Đừng sử dụng `:regex` thay cho URL encoding, hoặc `:raw` chỉ để “làm link chạy”. Giá trị `api.v2`, `checkout & payment` hoặc một route có `/`, `?` cần được xử lý theo ngữ cảnh đích, không chỉ theo tên người xem nhìn thấy.

### 12.2. Multi-value

Với `service` gồm `checkout` và `catalog`, dashboard Grafana có thể dùng các tham số lặp:

```text
?var-service=checkout&var-service=catalog
```

Formatter `${service:queryparam}` ở những ngữ cảnh hỗ trợ có thể tạo chính các cặp key/value, nên **không bọc thêm `var-service=` trước nó**. Nhưng hệ thống APM bên ngoài có thể chỉ nhận `services=checkout,catalog` hoặc JSON filter trong một query string — phải làm theo contract của nó, không copy cú pháp Grafana sang.

### 12.3. Include All

`All` có thể nội suy thành một tập values, một custom all value hoặc wildcard do plugin/biến định nghĩa. Một link đến công cụ ngoài cần biết **All nghĩa là gì**. Dùng literal `All` làm tên service có thể trả No data hoặc truy vấn ngoài phạm vi. Khi link từ **một hàng Table**, ưu tiên truyền service cụ thể của hàng đó hơn variable đang ở trạng thái All.

### 12.4. URL length và dữ liệu lớn

Nếu Multi-value chọn hàng trăm pod, query string dài có thể vượt giới hạn của browser/proxy/công cụ đích, hoặc tạo truy vấn rất nặng. Hãy giới hạn số giá trị, chọn một đối tượng cụ thể, hoặc dùng cơ chế lưu state/server-side filter chính thức của công cụ ngoài khi có. Không đưa cả nội dung log dài hoặc stack trace vào URL chỉ để tiện chia sẻ.

## 13. Tạo Panel link tới runbook và Data link tới trang điều tra

### 13.1. Panel link: runbook HTTP 5xx

**Mục đích:** khi nhìn thấy panel “HTTP 5xx ratio”, người trực có đường rõ ràng tới quy trình ứng phó.

Quy trình:

1. Kiểm tra URL runbook thật được tổ chức quản lý, owner và phiên bản tài liệu.
2. Mở Panel editor/menu liên kết theo UI của phiên bản đang chạy.
3. Thêm **Panel link** có title rõ như “Runbook – HTTP 5xx”.
4. Truyền service/environment nếu runbook có hỗ trợ tham số.
5. Chọn mở tab mới chỉ khi trải nghiệm người trực cần giữ dashboard trong cùng tầm nhìn.
6. Thử link bằng tài khoản viewer và môi trường staging/prod.

Một link runbook **không tự gọi API thay đổi cấu hình**; nếu đường dẫn trỏ đến một hành động thay đổi trạng thái, cần xem đây là thao tác khác với điều hướng đơn thuần và phải có cơ chế kiểm soát/confirmation theo công cụ đích.

### 13.2. Data link: Table service → external log search

Giả sử Table có:

| service | environment | errors_5xx |
|---|---|---:|
| checkout | prod | 57 |
| catalog | prod | 3 |

Thiết kế link theo row context (minh họa):

```text
https://logs.example.invalid/search?service=${__data.fields["service"]}&env=${__data.fields["environment"]}
```

Đây là **phác thảo cú pháp interpolation**, không bảo đảm automatic URL encoding cho mọi phiên bản/plugin. Link chỉ được coi là đúng sau khi:

- Nhấp checkout → URL có checkout/prod.
- Nhấp catalog → URL có catalog/prod.
- Giá trị chứa khoảng trắng hoặc `&` vẫn giữ nguyên **ý nghĩa sau decoding**.
- Công cụ ngoài chấp nhận names và time parameters đúng contract.
- Tài khoản viewer có quyền hợp lệ với logs đó.

Nếu panel link editor cho phép dùng **data field formatter** để URL-encode giá trị theo cơ chế đã được xác minh, hãy dùng nó. Nếu không, ưu tiên link/bộ tích hợp chính thức của công cụ đích thay vì tự chèn nội dung chưa an toàn.

### 13.3. Data link: trace ID → APM

Nếu Table có một field `trace_id`, một link có thể mang ID tới APM:

```text
https://traces.example.invalid/trace/<trace-id>
```

Nhưng đường dẫn thực phải theo **router/API và định dạng ID của APM đích**. Nếu plugin Tempo có cơ chế **internal link**, thường nên dùng để tránh hard-code UID/path. Một trace ID **không phải secret theo mặc định**, nhưng vẫn có thể là dữ liệu nghiệp vụ nhạy cảm tùy chính sách; không chia sẻ đại trà nếu không cần.

## 14. Tránh những liên kết an toàn về mặt cú pháp nhưng sai ngữ nghĩa

### 14.1. Đúng URL, sai đối tượng

Một Stat có raw `0.042` nhưng data link truyền `service=0.042` vì dùng `__value.raw` sai context. Link vẫn mở, song query logs trả rỗng. Sửa bằng cách lấy `service` từ label/field/variable thực.

### 14.2. Đúng service, sai environment

Overview hiển thị prod, nhưng link ra công cụ ngoài mặc định staging. Người trực thấy “không có lỗi” và tưởng hệ thống đã phục hồi. Hãy truyền `environment` rõ và xác minh tenant/source.

### 14.3. Đúng service, sai thời gian

Overview khoanh spike hôm trước; link tới công cụ ngoài mở “Last 15m”. Cần chuyển absolute From/To theo contract và timezone phù hợp.

### 14.4. Đúng metric, sai đơn vị

Panel hiển thị `4,2%` từ raw `0.042`, còn trang ngoài nhận `0.042` nhưng tưởng đây là 0,042%. Nếu link truyền giá trị số để lập ticket/threshold, cần ghi rõ **raw domain và unit**, không lấy text đã format rồi tự suy đơn vị.

### 14.5. Đúng trace ID, thiếu quyền hoặc hết retention

Link có thể mở đúng màn hình Tempo/APM nhưng không thấy trace. Điều này **không chứng minh ID không tồn tại lúc sự cố**: sampling, retention, ingest delay, tenant mismatch và permissions đều có thể là nguyên nhân.

## 15. An toàn, phân quyền và kiểm soát dữ liệu khi rời Grafana

### 15.1. Một link không cấp thêm quyền

- Quyền dashboard/folder quyết định ai xem/sửa dashboard.
- Datasource permission và backend tenant isolation quyết định ai có thể truy vấn metrics/logs/traces.
- Công cụ ngoài có **tài khoản, SSO hoặc RBAC riêng**.
- Truyền `service=prod` hoặc `tenant=x` trong URL **không** cho phép vượt qua chính sách backend.

Đừng chỉ ẩn một Panel link với người không có quyền rồi coi đó là cơ chế bảo mật. Link điều hướng và quyền đọc dữ liệu là hai lớp độc lập.

### 15.2. Không đưa secrets/PII vào URL

URL có thể đi vào **browser history, access logs, proxy, hệ thống analytics, referrer** hoặc bị chia sẻ trong ticket/chat. Hạn chế:

- API keys, access tokens, passwords, session tokens.
- Địa chỉ email, số điện thoại, nội dung log nhạy cảm.
- Raw SQL/query chứa thông tin không được phép chia sẻ.
- Trace URL có tenant/context nhạy cảm khi công cụ ngoài không được phê duyệt.

Nếu cần truyền dữ liệu lớn hoặc nhạy cảm, dùng workflow/công cụ có xác thực và policy phù hợp; không mã hóa base64 hay URL-encode rồi coi như dữ liệu đã được bảo mật. **Encoding không phải encryption**.

### 15.3. Ngăn open redirect và link không tin cậy

Nếu một field/log có thể chứa URL do user nhập, **không tự động dùng nguyên giá trị đó làm host đích**. Chỉ cho phép domain/route đã được phê duyệt, xác minh HTTPS, tránh scheme không mong muốn, và không biến data link thành cơ chế mở một trang độc hại.

Nếu data link dẫn sang công cụ hỗ trợ hành động ghi/xóa/sửa, điều hướng không nên âm thầm kích hoạt hành động nguy hiểm chỉ vì nhấp một điểm dữ liệu; công cụ đích phải áp quyền và xác nhận phù hợp.

### 15.4. Chia sẻ ngữ cảnh tối thiểu

Một link runbook chỉ cần `service` và loại lỗi; đừng gửi toàn bộ variables nếu có `customer_id` hoặc `tenant_secret`. Một link tới Tempo chỉ cần trace ID/tenant hợp lệ; đừng nhét cả log message.

**Quy tắc tối thiểu hóa:** chỉ truyền những trường cần cho hành động tiếp theo, tới domain được phép, dưới quyền đúng.

## 16. Hiệu năng và tính tái hiện khi mở công cụ ngoài

Một link từ panel tổng quan tới Loki hoặc công cụ log search có thể vô tình mở query trên toàn bộ tenant trong 30 ngày. Điều này vừa chậm vừa có thể tốn chi phí.

Hãy thiết kế:

1. Service/environment/namespace đủ hẹp.
2. From/To quanh khoảng nghi vấn, có thể thêm biên độ hợp lý để xét ingestion delay.
3. Filter theo trường được index hoặc stream labels phù hợp, tránh regex quá rộng.
4. Giới hạn kết quả/phân trang theo khả năng backend; **LIMIT ở UI** không tự giảm dữ liệu backend xử lý.
5. Nếu công cụ ngoài dùng timezone khác, truyền timestamps có timezone/đơn vị rõ.
6. Lưu link tới **dashboard/query đã xác minh** trong ticket; không chỉ lưu ảnh chụp thiếu labels/time.

**Tính tái hiện:** link với absolute time range thường phù hợp postmortem hơn link “Last 1 hour”. Nhưng dữ liệu vẫn có thể hết retention; nếu sự cố quan trọng, cần lưu bằng chứng theo quy trình bảo toàn dữ liệu của tổ chức, không dựa vào URL có thể hết hạn.

## 17. Chẩn đoán khi nhấp link mà không tìm được bằng chứng

| Hiện tượng | Nguyên nhân khả dĩ | Bước kiểm tra |
|---|---|---|
| Không thấy mục “Explore” trong panel | Visualization/plugin/phiên bản/permission không hỗ trợ ở vị trí đó | Kiểm tra UI thực, dùng Explore thủ công hoặc link có hỗ trợ |
| Explore mở sai data source | Chuyển state không trọn vẹn hoặc nguồn panel khác | Chọn datasource đúng, so query ID/selector |
| Explore trả kết quả khác panel | Transformations, Value options, Unit, time override | So raw frames/query và sau transformations |
| Nhấp Table checkout lại tìm catalog | Link hard-code hoặc row field reference sai | Xem URL sau click và field name thật |
| Link mang `service=0.042` | `__value.raw` là tỷ lệ lỗi, không phải service | Lấy label/service column hoặc biến đúng |
| Query ngoài trả No data | Sai env, time, label, retention, auth hoặc data thực sự thiếu | Kiểm tra từng lớp, không coi No data là 0 |
| URL chỉ nhận một nửa service có dấu `&` | Chưa encode URL value | Dùng formatter/link builder phù hợp |
| Multi-value thành chuỗi literal `All` | Không hiểu variable interpolation | Xem URL thực và contract công cụ đích |
| Trace link mở không thấy trace | ID không hợp lệ, sampling, retention, tenant hoặc quyền | Kiểm tra log ID, plugin, source và policy |
| Logs có timestamp lệch Metrics | Timezone, event time/ingest time, overrides | So absolute timestamps và độ trễ |
| URL ngoài quá dài | Chọn nhiều values hoặc nhét query/log dài | Giảm context hoặc dùng saved search chính thức |
| Viewer truy cập bị từ chối | RBAC/SSO backend | Kiểm tra quyền đúng, không né quyền |

### 17.1. Quy trình debug theo từng lớp

```mermaid
flowchart TD
    A[Click từ panel không dẫn tới<br/>bằng chứng mong muốn]
    B{Đích/URL có mở đúng?}
    C[Kiểm tra link type, UID/path,<br/>domain, encoding, quyền]
    D{Đúng service / environment<br/>và field context?}
    E[Kiểm tra variable vs row/labels,<br/>__value.raw, multi/All]
    F{Khoảng thời gian<br/>và timezone đúng?}
    G[Kiểm tra From/To, override,<br/>timestamp điểm/ingest]
    H{Query và datasource<br/>trong đích đúng?}
    I[Kiểm tra selector, query mode,<br/>plugin, labels, permissions]
    J[Kiểm tra missing telemetry,<br/>sampling, retention, No data]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F
    F -->|Không| G
    F -->|Có| H
    H -->|Không| I
    H -->|Có| J
```

## 18. Ma trận kiểm thử trước khi triển khai

Đừng chỉ thử một link với một service có tên đơn giản. Cần kiểm thử hành vi ở nhiều trạng thái.

| Trường hợp | Thao tác | Kết quả cần xác minh |
|---|---|---|
| Panel Prometheus | Mở Explore từ panel 5xx | Query, datasource, time range đúng hoặc khác biệt được nhận biết |
| Table row checkout | Click link sang log search | Đúng checkout/prod, không hard-code catalog |
| Table row catalog | Click hàng khác | Đúng catalog, không lặp kết quả checkout |
| Time series nhiều service | Click một điểm checkout | Link biết đúng series và timestamp theo tính năng panel |
| Service `api.v2` | Click với dấu chấm | Không làm sai regex hoặc URL |
| Service có dấu `&` | Click với ký tự URL đặc biệt | Giá trị không bị tách thành tham số khác |
| Multi-value | Chọn checkout, catalog | Công cụ đích nhận đúng nhiều giá trị nếu hỗ trợ |
| Include All | Chọn All | Không tự hiểu “All” là service literal |
| Sự cố cũ | Chọn absolute range hôm trước | Explore/công cụ ngoài hiển thị đúng giai đoạn |
| Loki log có trace ID | Nhấp link trace | Mở đúng ID/tenant, không nhầm service search |
| Loki log không có trace ID | Nhấp/quan sát | Không tạo URL ID rỗng hoặc sai |
| Tempo không có trace vì sampling | Mở link trace | Thấy No data hợp lý, không khẳng định không có request |
| Viewer không có quyền | Mở link tới nguồn restricted | Bị chặn đúng ở công cụ đích |
| Nâng cấp Grafana/plugin | Mở tất cả link sau import/provision | Data link variables và UI vẫn hoạt động |
| Ẩn/rename field qua transformation | Click Table link | Cú pháp `__data.fields[...]` vẫn trỏ đúng field |

## 19. Provisioning và quản lý liên kết như một phần của hệ thống

Với dashboard-as-code hoặc provisioning, links cũng cần được kiểm soát phiên bản, không chỉ panel queries:

1. **Lưu cấu hình link** đúng schema/version Grafana đích; không tự bịa JSON cho Explore state hoặc data links.
2. **Đặt title dễ hiểu** cho mỗi link; phân biệt Explore, Runbook, Logs, Trace, Incident ticket.
3. **Quản lý external domains theo môi trường** (dev/staging/prod), tránh staging link sang production ngoài ý muốn.
4. **Không hard-code secrets hoặc PII** trong dashboard JSON.
5. **Duy trì hợp đồng tên biến/field**: đổi `service` thành `app` hoặc `trace_id` thành `traceId` có thể làm hỏng link.
6. **Kiểm tra exports/imports và plugin capabilities** sau nâng cấp; Explore URLs có thể dùng schema trạng thái khác giữa các phiên bản.
7. **Test với viewer có quyền thực tế**, không chỉ tài khoản admin.
8. **Giữ link quay về dashboard gốc** hoặc breadcrumb/đường điều hướng rõ khi ra Explore hoặc công cụ ngoài.

### 19.1. Vì sao không hard-code URL trạng thái Explore?

Explore có thể encode **query, data source, panel/panes và thời gian** theo cấu trúc thay đổi bởi phiên bản, chế độ hoặc plugin. Một URL copy từ môi trường cũ có thể mở sai/không mở ở môi trường mới.

Khi mục tiêu là mở query của panel **trong cùng Grafana**, ưu tiên **lệnh Explore được UI hỗ trợ**. Khi cần chia sẻ một Explore search đã cấu hình, dùng **Share/Copy link** do phiên bản đó sinh ra, rồi kiểm chứng trên đúng instance/permissions. Không invent một mẫu `/explore?query=...` và giả định plugin nào cũng hiểu.

### 19.2. Phân biệt tính năng native và extension

Grafana, một số plugin và công cụ bên ngoài có thể hỗ trợ **correlations**, **derived fields**, **exemplar links** hoặc workflow điều tra chuyên biệt. Chỉ khai thác khi:

- Phiên bản đang chạy **có tính năng**;
- Plugin đã được cài và cấu hình đúng;
- Field/label cần nối **thực sự tồn tại**;
- Người xem có **quyền** ở nguồn và đích;
- Cú nhấp tạo ra **đúng query/trace** với time context phù hợp.

Nếu thiếu một điều kiện, dùng một Panel link rõ ràng hoặc hướng dẫn người trực mở Explore thủ công có thể đáng tin hơn một liên kết “thông minh” không kiểm chứng.

## 20. Bài thực hành: từ 5xx spike tới logs, traces và runbook

**Bối cảnh giả định:** dashboard `Checkout Observability` có Prometheus và Loki; Tempo đã được tích hợp cho một phần requests. Sự cố mô phỏng xảy ra **08/12/2026, từ 10:05 đến 10:20 tại Asia/Ho_Chi_Minh**. Tổ chức có một runbook và công cụ tìm kiếm log bên ngoài; địa chỉ URL thực được cung cấp trong môi trường thực hành.

### Phần A — Kiểm tra từ panel sang Explore

1. Chuẩn bị một Time series **HTTP 5xx ratio** từ Prometheus, dùng counter/labels thật của môi trường test.
2. Chọn `environment=prod`, `service=checkout` và một **absolute time range** bao quanh khoảng 10:05–10:20.
3. Mở menu panel, thử **Explore/Open in Explore** nếu có.
4. Ghi lại: data source, PromQL đã nội suy, From/To, step/rate window và số series; so với panel gốc.
5. Chạy query riêng cho 5xx numerator và requests denominator; giải thích tại sao một điểm ratio raw 0.042 được hiển thị 4,2%.
6. Nếu Explore không mang transformations từ panel, so bản dữ liệu gốc trong Explore với frame sau transformation bằng Inspect.

### Phần B — Tạo hai loại link trên panel

7. Thêm **Panel link “Runbook – HTTP 5xx”** dẫn tới runbook test được phép, không truyền token hoặc log message.
8. Tạo Table có cột `service`, `environment` và `error_ratio` cho ít nhất hai services.
9. Thêm **Data link “Tìm logs của service này”** vào Table, lấy service/environment **của hàng** khi cơ chế panel hỗ trợ.
10. Nhấp hai hàng khác nhau và so URL thật; kiểm tra không dùng `__value.raw` của error_ratio làm service.
11. Thử tên service có dấu `.` hoặc `&`; xác nhận escaping/encoding giữ nguyên ý nghĩa.

### Phần C — Drilldown Loki và Tempo

12. Mở Loki Explore với service/environment và absolute range của sự cố, tìm `timeout` bằng LogQL.
13. So log query với LogQL metric query `count_over_time`; ghi rõ **log lines** khác HTTP error requests.
14. Nếu log có `trace_id`, dùng derived field/link đã cấu hình để mở trace tương ứng trong Tempo.
15. Nếu trace không tìm thấy, liệt kê khả năng sampling, retention, ID sai, thiếu quyền hoặc ingest delay; không suy thành “không có request”.
16. Nếu metric có exemplar chứa trace ID, thử link exemplar → trace và so context timestamp/labels.

### Phần D — Công cụ ngoài, bảo mật và vận hành

17. Tạo link tới công cụ log search ngoài theo contract thật của công cụ; truyền service/environment/time range đúng **đơn vị mà nó chấp nhận**.
18. Thử link không truyền thời gian và quan sát vì sao công cụ mở Last 1h làm mất sự cố; sửa theo absolute range.
19. Thử bằng tài khoản viewer ít quyền; đảm bảo link không vượt RBAC/tenant.
20. Kiểm tra link không chứa secrets/PII, không nhận domain tùy ý từ dữ liệu log.
21. Đưa cấu hình link vào quy trình lưu/provision dashboard, thử sau khi reload hoặc import vào instance test.
22. Ghi một đoạn báo cáo ngắn nêu rõ **panel phát hiện, query trong Explore, log/traces bằng chứng, runbook liên quan và những giới hạn dữ liệu**.

### Tiêu chí đạt

| Năng lực | Bằng chứng cần trình bày |
|---|---|
| Panel → Explore | Đúng data source/query/time, biết phát hiện context không được giữ |
| Link đúng loại | Phân biệt menu Explore, Panel link và Data link |
| Context theo điểm/hàng | Service, environment, timestamp/trace ID lấy từ nơi có thật |
| Escape/encoding | URL không hỏng với dấu `&`, regex không nhầm dấu `.` |
| Time semantics | Giữ absolute From/To và hiểu timezone/epoch units |
| Metrics → Logs | Có thể tìm Loki logs đúng service/time, không nhầm log count với HTTP count |
| Logs → Traces | Mở trace ID thật qua liên kết được hỗ trợ, xử lý thiếu trace |
| External investigation | Có runbook/log search link đúng contract và đúng domain |
| Bảo mật | Không lộ secrets, RBAC ở backend vẫn thực thi |
| Quản trị | Link được kiểm thử sau provision/nâng cấp và có đường quay lại |

## 21. Tự kiểm tra kiến thức

1. Khi nào nên dùng **Open in Explore** thay vì tạo link URL thủ công tới Explore?
2. Vì sao một panel có query A/B và Calculate field có thể hiện số khác dữ liệu mở trong Explore?
3. Panel link và Data link khác nhau ở điểm nào khi Table có ba hàng service?
4. Click ô `error_ratio=0.042` thì `__value.raw` thường là gì? Có được dùng làm service ID không?
5. Vì sao một điểm Prometheus metrics không tự chỉ ra log hoặc trace cụ thể?
6. Khi đi từ Prometheus sang Loki, vì sao không thể giả định cả hai đều có nhãn `service`?
7. `trace_id` trong log cần điều kiện gì để mở được Tempo Trace view?
8. `__url_time_range` khác `__all_variables` ở mục đích nào?
9. Khi một link ngoài mở khoảng “Last 1h” thay vì khoảng spike hôm trước, nên sửa lớp nào?
10. Tại sao `checkout & payment` cần URL encoding nhưng `api.v2` dùng trong regex cần cách escape khác?
11. Multi-value từ Grafana có mặc nhiên tương thích với bộ lọc của một công cụ APM bên ngoài không?
12. Chỉ ẩn Panel link tới hệ thống production có bảo vệ được dữ liệu production không?
13. Vì sao không đưa access token vào query string của URL dù đã percent-encode?
14. Khi Tempo không tìm được trace có ID từ log, có thể kết luận request đó chưa xảy ra không?
15. Vì sao link từ panel có time shift/relative time override cần được kiểm chứng riêng?
16. Khi nâng cấp Grafana/plugin, những thành phần nào trong đường panel → Explore/external tool có thể bị ảnh hưởng?

**Gợi ý:** (1) khi muốn mang query hiện có theo cơ chế native; (2) transformation/field display có thể không đi cùng; (3) Data link mang row/point context; (4) 0.042, không; (5) metrics là tổng hợp, cần exemplar/log trace context; (6) instrumentation khác; (7) ID hợp lệ, trace được export/còn retention, quyền; (8) thời gian và tập variables; (9) From/To của URL theo contract đích; (10) URL encoding khác regex escaping; (11) không; (12) không, backend RBAC mới bảo vệ; (13) URL có thể bị log/chia sẻ, encoding không bảo mật; (14) không; (15) thời gian query panel có thể khác dashboard; (16) query state, plugins, variable interpolation, field names, URL contract và quyền.

## 22. Ghi nhớ

**Đi từ panel đến Explore hoặc công cụ điều tra bên ngoài** là bước chuyển từ tín hiệu trực quan sang **truy vấn, bằng chứng và hành động điều tra có thể kiểm chứng**. Dùng chức năng **Explore** được Grafana hỗ trợ để mở query của panel khi phù hợp; dùng **Panel link** cho hành động chung như runbook, **Data link** khi phải lấy đúng hàng/series/điểm, và **derived fields/exemplars** khi có `trace_id` thật để liên kết Loki–Tempo. Luôn kiểm tra **service, environment, nguồn dữ liệu, raw unit, timestamp, From/To và cách encode**, đặc biệt khi đi từ Prometheus sang LogQL/TraceQL hoặc hệ thống ngoài. Link không thay quyền backend, không đảm bảo dữ liệu còn trong retention và không làm thay phép thống kê của metric. Một liên kết chỉ được xem là đạt khi mở đúng đích, trả đúng **ngữ cảnh vụ việc** và giúp người trực bước gần hơn tới nguyên nhân chứ không chỉ mở được một trang web.
