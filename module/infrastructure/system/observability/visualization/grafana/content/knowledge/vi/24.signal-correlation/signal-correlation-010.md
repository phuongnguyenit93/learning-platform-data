# Kiểm tra liên kết khi trace bị lấy mẫu hoặc dữ liệu đã hết thời gian lưu

> **Chương:** Liên kết tín hiệu  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một biểu đồ Prometheus cho thấy latency tăng cao. Người vận hành click exemplar để mở trace, nhưng Tempo trả về **Trace not found**. Một log trong Loki cũng có trace ID, nhưng liên kết sang Tempo lại không mở được. Điều này **không tự chứng minh trace ID sai**. Trace có thể đã bị sampling loại bỏ trước khi đến Tempo; trace từng được lưu nhưng đã hết retention; ứng dụng chưa gửi span; trace chưa được ingest hoàn chỉnh; hoặc liên kết bị cấu hình sai datasource, tag, regex hay time range.

Để xử lý chính xác, phải tách ba câu hỏi:

1. **Trace có được tạo và truyền đi không?** Instrumentation, context propagation và collector có tạo/nhận span?
2. **Trace có được giữ và còn tồn tại không?** Sampling có chọn trace này? Tempo đã ingest chưa? Retention còn cho phép truy vấn?
3. **Liên kết có truy vấn đúng dữ liệu không?** Trace ID, datasource, tenant, tags, query và time range có khớp?

Metrics và logs có thể còn nguyên trong khi trace cụ thể không tồn tại. Exemplar hoặc log trace ID chỉ là **tham chiếu tới một trace**, không phải bản sao trace và cũng không bảo đảm trace được lưu. Ngược lại, trace có thể tồn tại nhưng link không hiện do cấu hình correlation sai.

**Sau bài học, người học có thể:** phân biệt sampling với retention và lỗi correlation; đọc head/tail sampling; kiểm tra trace ID từ exemplar và log; cấu hình Tempo trace-to-logs/trace-to-metrics, Loki derived fields và Prometheus exemplars; tìm trace bằng Explore/TraceQL; nhận diện trường hợp trace không thể khôi phục; chọn fallback từ metrics/logs; và viết kết luận có bằng chứng thay vì khẳng định trace bị mất do một nguyên nhân chưa kiểm chứng.

## 1. Bản đồ nguyên nhân: trace không mở được không chỉ có một lý do

~~~mermaid
flowchart TD
    A["Click link / exemplar / trace ID"] --> B{"Tempo tìm thấy trace?"}
    B -->|"Có"| C["Mở trace"]
    B -->|"Không"| D{"Trace ID, datasource, tenant, query đúng?"}
    D -->|"Không"| E["Sửa correlation / scope / query"]
    D -->|"Có"| F{"Trace từng được gửi tới Tempo?"}
    F -->|"Chưa rõ"| G["Kiểm tra SDK, collector, distributor và ingest metrics"]
    F -->|"Không"| H["Instrument / propagation / export pipeline"]
    F -->|"Có"| I{"Trace bị sampling loại?"}
    I -->|"Có"| J["Trace không được lưu; điều tra bằng metrics/logs hoặc điều chỉnh sampling"]
    I -->|"Không / chưa rõ"| K{"Đã hết retention hoặc chưa query được block?"}
    K -->|"Có"| L["Trace không còn trong phạm vi lưu; dùng nguồn lưu trữ khác nếu có"]
    K -->|"Không"| M["Kiểm tra ingest delay, live-store, block-builder, storage và query errors"]
~~~

Một quy trình điều tra đáng tin không nhảy thẳng từ **404/No trace** sang “sampling đã bỏ trace”. Trước hết xác minh URL/Trace ID và data source. Sau đó xác minh trace đã đi qua pipeline. Cuối cùng mới phân biệt sampling, retention và vấn đề lưu trữ/truy vấn.

### Bốn trạng thái cần gọi đúng tên

| Tình huống | Trace trong Tempo | Metrics/logs liên quan | Ý nghĩa |
|---|---|---|---|
| **Sampled out** | Không được lưu theo quyết định sampling | Có thể vẫn tồn tại | Pipeline quyết định không giữ trace |
| **Expired by retention** | Đã từng có, sau đó bị xóa khỏi vùng lưu giữ | Có thể vẫn còn nếu retention khác | Dữ liệu trace đã hết thời gian lưu |
| **Not ingested / dropped before Tempo** | Chưa từng tới backend hoặc bị drop trước đó | Có thể vẫn có | Lỗi instrumentation/export/pipeline hoặc sampling ở upstream |
| **Correlation/query failure** | Có thể vẫn tồn tại | Có thể vẫn có | Link không truy vấn đúng trace hoặc không tạo được link |

Không dùng một thông báo “Trace not found” để phân biệt bốn tình huống này. Cần nhiều nguồn bằng chứng.

## 2. Sampling và retention là hai cơ chế khác nhau

**Sampling** quyết định trace nào được gửi/giữ trong pipeline. **Retention** quyết định dữ liệu đã lưu được giữ bao lâu trước khi bị xóa. Chúng xảy ra ở những giai đoạn khác nhau:

~~~text
Application / SDK
   → Head sampling (có thể loại trước khi export)
   → Collector / Alloy
   → Tail sampling (đánh giá trace rồi giữ hoặc loại)
   → Tempo ingest / storage
   → Retention / compaction xóa block hết hạn
~~~

| Đặc điểm | Sampling | Retention |
|---|---|---|
| Câu hỏi | Trace nào được giữ? | Trace được giữ tới khi nào? |
| Thời điểm | Trước hoặc trong quá trình export/ingest, tùy chiến lược | Sau khi dữ liệu được lưu |
| Tác động | Trace không được chọn có thể chưa từng xuất hiện trong Tempo | Trace đã tồn tại nhưng sau này không còn truy vấn được |
| Dấu hiệu | Sampling policy/decision, collector pipeline, sample flags | Block retention, tenant override, compaction/deletion |
| Khả năng mở lại | Không có bản lưu thì không thể khôi phục từ ID | Sau khi bị xóa, cần archive/backup khác nếu có |

Một trace ID có trong log không chứng minh trace được lưu. Một metric vẫn có điểm dữ liệu không chứng minh exemplar trỏ tới trace còn tồn tại. Và một trace ID không tìm thấy không chứng minh ứng dụng chưa từng tạo trace.

## 3. Head sampling: quyết định sớm trong trace lifecycle

**Head sampling** đưa ra quyết định lấy mẫu ở đầu trace, thường tại SDK hoặc collector trước khi toàn bộ spans của request được biết. Chiến lược đơn giản, chi phí thấp và có thể giảm lượng dữ liệu export ngay từ ứng dụng.

Ví dụ một sampler ratio 10%:

~~~text
1000 traces bắt đầu ở ứng dụng
→ khoảng 100 traces được chọn (tùy cơ chế xác suất)
→ khoảng 900 traces không được export theo quyết định sampler
~~~

Đây là **ví dụ kỳ vọng thống kê**, không bảo đảm chính xác 100/900 ở từng batch nhỏ.

### Ưu điểm và giới hạn

- Giảm traffic và chi phí trước khi trace rời ứng dụng/collector.
- Quyết định nhanh, ít yêu cầu giữ toàn bộ trace trong collector.
- Có thể bỏ một request lỗi nếu quyết định sample được đưa ra trước khi biết request kết thúc lỗi.
- Các service downstream cần tiếp tục context và sampling decision nhất quán; nếu mỗi service tự quyết định độc lập, trace có thể thiếu spans hoặc rời rạc.

Với W3C Trace Context, trường flags trong header traceparent mang thông tin sampled flag. Tuy nhiên, sampled flag **không phải bằng chứng Tempo đã nhận hoặc lưu trace**. Nó thể hiện quyết định trong context propagation theo instrumentation/sampler; export có thể thất bại hoặc backend vẫn không còn dữ liệu.

### Khi nào head sampling phù hợp?

- Môi trường có lượng trace rất lớn và cần giới hạn chi phí ngay tại nguồn.
- Cần tỷ lệ lấy mẫu ổn định cho lưu lượng bình thường.
- Có metrics độc lập để theo dõi toàn bộ traffic, kể cả traces không được sample.
- Có policy ưu tiên hoặc cơ chế riêng cho các loại request quan trọng nếu yêu cầu vận hành cần thiết.

**Rủi ro điều tra:** Nếu một request hiếm gặp bị head sampler loại, log có thể giữ trace ID và metrics vẫn có thể ghi nhận lỗi, nhưng Tempo không có trace để mở.

## 4. Tail sampling: quyết định sau khi quan sát trace

**Tail sampling** đợi collector nhận toàn bộ hoặc phần lớn spans của trace, sau đó mới áp dụng policy để quyết định giữ hoặc loại. Điều này cho phép ưu tiên:

- Trace có span status Error.
- Trace có latency cao.
- Trace thuộc service, tenant hoặc operation quan trọng.
- Một tỷ lệ nhỏ traces bình thường để làm baseline.

### Ví dụ policy

~~~text
Nếu trace có status=ERROR       → giữ
Nếu duration > 2s               → giữ
Nếu service thuộc checkout      → giữ theo policy đã duyệt
Nếu không khớp policy ưu tiên   → sample một tỷ lệ nhỏ
~~~

Đây là logic minh họa; cấu hình thật phụ thuộc collector/Alloy processor và phiên bản.

### Yêu cầu vận hành của tail sampling

Tail sampler phải nhận spans của cùng trace tại cùng một decision point. Hệ thống thường cần **routing theo trace ID** để tất cả spans của trace đi tới đúng collector instance giữ trạng thái trace. Cần đủ bộ nhớ, decision wait và xử lý late spans; nếu spans phân tán hoặc đến sau thời gian chờ, trace có thể không đầy đủ.

### Tail sampling không cứu được trace đã bị head sampling loại

Nếu SDK đã drop trace trước khi export, tail sampler phía sau không thể đánh giá error/latency của trace đó vì không nhận được spans. Nếu mục tiêu là giữ metrics đầy đủ cho toàn traffic, hãy tạo metrics **trước sampler** hoặc instrument metrics độc lập.

## 5. Sampling có thể làm mất liên kết nhưng không làm mất metrics/logs

Một ứng dụng có thể phát ba loại telemetry theo các đường pipeline khác nhau:

~~~mermaid
flowchart TD
    APP["Application: request checkout"] --> MET["Metrics counter / histogram"]
    APP --> LOG["Log record có trace_id"]
    APP --> TRACE["Trace spans"]
    TRACE --> SAMPLE{"Sampler"}
    SAMPLE -->|"Keep"| TEMPO["Tempo"]
    SAMPLE -->|"Drop"| DROP["Không có trace trong Tempo"]
    MET --> PROM["Prometheus"]
    LOG --> LOKI["Loki"]
    PROM --> EX["Exemplar có trace ID (nếu được phát)"]
    EX --> TEMPO
    LOG --> DER["Loki derived field"]
    DER --> TEMPO
~~~

Trong sơ đồ, log và exemplar có thể giữ **trace ID của trace bị drop**. Khi click link, Tempo không tìm thấy trace. Đây là hệ quả bình thường của sampling nếu các tín hiệu không bị sample đồng bộ theo cùng quyết định.

### Phân biệt các kết luận

| Bằng chứng | Kết luận có thể đưa ra | Không thể kết luận |
|---|---|---|
| Prometheus có request count/error rate | Request/metric đã được ghi nhận theo instrumentation | Trace tương ứng tồn tại |
| Loki có log chứa trace ID | Log entry có ID đó | Tempo đã ingest trace |
| Exemplar chứa trace ID | Metric có tham chiếu tới trace mẫu | Trace còn trong retention |
| Tempo trả trace theo ID | Trace hiện truy vấn được | Tất cả traces cùng metric đều được lưu |
| Trace không tìm thấy | Query hiện tại không trả trace | Sampling chắc chắn là nguyên nhân |

### Ví dụ

Trong 10 phút:

| Nguồn | Dữ liệu giả lập |
|---|---:|
| Prometheus request counter tăng | 10.000 requests |
| Loki log entries có trace ID | 10.000 entries (giả định một log/request) |
| Trace sampling ratio | 10% head sampling |
| Tempo traces kỳ vọng | Khoảng 1.000 traces |

Nếu người vận hành click một trace ID trong 9.000 request không được sample, Tempo không trả trace là **đúng theo policy**. Tuy nhiên, metrics và logs vẫn có thể phục vụ phân tích tỷ lệ lỗi, service và thời điểm.

## 6. Exemplars: dấu mốc dẫn tới trace mẫu

**Exemplar** là một trace đại diện gắn với một phép đo trong một khoảng thời gian, thường xuất hiện như dấu nổi bật trên biểu đồ metric. Nó giúp chuyển từ xu hướng tổng hợp sang một request cụ thể để điều tra.

Exemplar **không phải trace storage**. Nó là metadata/reference, thường chứa trace ID (và có thể span ID hoặc labels) để mở trace backend.

### Điều kiện để Prometheus exemplar hoạt động

1. Ứng dụng/client library phải **phát exemplar** có trace ID liên quan.
2. Prometheus phải bật exemplar storage nếu tự quản lý Prometheus; cần kiểm tra flag/cấu hình của phiên bản đang chạy.
3. Exemplar phải được scrape/ingest theo định dạng hỗ trợ; hướng dẫn Grafana lưu ý exemplar cần **OpenMetrics**, không phải exposition Prometheus text format truyền thống.
4. Grafana Prometheus datasource phải bật/định nghĩa exemplar links và chọn đúng tracing datasource (Tempo).
5. Query/panel phải ở kiểu hỗ trợ exemplars; Prometheus Instant query không trả exemplar như Range query.

### Cấu hình link trong Prometheus data source

Trong Grafana:

1. Mở **Connections → Data sources → Prometheus**.
2. Tìm phần **Exemplars**.
3. Thêm exemplar link.
4. Bật **Internal link** và chọn đúng Tempo datasource.
5. Xác nhận label name dùng để lấy trace ID (ví dụ traceID hoặc tên mà client thực sự phát).
6. Nếu dùng URL bên ngoài thay Internal link, dùng macro __value.raw theo hướng dẫn.
7. Save & test nếu UI hỗ trợ, rồi mở Explore/Time series và kiểm tra exemplar star.

### Ví dụ metric exposition (minh họa)

~~~text
# HELP http_request_duration_seconds Request latency
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{le="0.5"} 42 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736"} 0.34
~~~

Dòng ví dụ cho thấy một exemplar có trace ID liên quan tới một observation. Định dạng thực tế phụ thuộc OpenMetrics/client library; không tự viết exporter bằng cách nối chuỗi nếu client library có hỗ trợ exemplar API.

### Vì sao exemplar có thể 404?

- Trace đã bị sampling loại.
- Trace từng được lưu nhưng đã hết retention.
- Exemplar trỏ tới Tempo datasource khác.
- Trace ID không đúng format hoặc bị cắt.
- Prometheus scrape exemplar không được bật/hỗ trợ.
- Link đang dùng sai label name hoặc data source mapping.

Exemplar chỉ cho một **ví dụ đại diện** trong tập metric. Không dùng số exemplar để suy ra tổng số trace hay tỷ lệ sampling nếu không có thống kê riêng.

## 7. Trace ID: kiểm tra định dạng và context propagation

Trace ID định danh một distributed trace. Với W3C Trace Context, trace ID có dạng **32 ký tự hexadecimal** (16 bytes), khác span ID có **16 ký tự hexadecimal** (8 bytes).

Ví dụ:

~~~text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
span_id  = 00f067aa0ba902b7
~~~

Một số hệ thống/log format có thể dùng tên field trace_id, traceId, traceID hoặc TraceId. Cần xác nhận format thực tế thay vì giả định một tên duy nhất.

### Trace ID hợp lệ chưa chắc có trace

Trace ID đúng 32 hex chỉ chứng minh chuỗi có định dạng phù hợp. Nó không chứng minh:

- SDK đã export spans.
- Collector đã nhận đủ spans.
- Sampling policy đã giữ trace.
- Tempo đã ingest và flush trace.
- Trace còn trong retention.

### Context propagation

Để các service nối spans thành một trace:

1. Service nguồn tạo span và context.
2. Context được inject vào request header (ví dụ W3C traceparent) hoặc propagation format đã cấu hình.
3. Service đích extract context và tạo child span với cùng trace ID.
4. Logs có thể ghi cùng trace ID để correlation.
5. Collector export spans tới Tempo.

Nếu context bị mất ở một hop, service downstream có thể tạo trace mới. Khi đó log IDs, trace IDs và metrics vẫn tồn tại nhưng không còn cùng một trace tree.

### Kiểm tra trace ID trước khi điều tra sampling

- Không nhầm span ID với trace ID.
- Không cắt leading zeros.
- Không đổi chữ hoa/thường theo cách làm hỏng parser/custom link.
- Kiểm tra field name và regex capture group.
- Kiểm tra ID được URL encode đúng và không thêm dấu ngoặc/khoảng trắng.
- Đối chiếu ID trong log với ID trong exemplar và TraceQL query.

## 8. Tìm trace trực tiếp trong Tempo Explore

Khi có trace ID, hãy bỏ qua link bị nghi ngờ và thử truy vấn trực tiếp:

1. Mở **Explore**.
2. Chọn đúng **Tempo datasource**.
3. Chọn query type **TraceQL** (hoặc Search/TraceID theo giao diện/version).
4. Nhập trace ID vào chế độ tìm kiếm trace ID.
5. Run query và ghi response/error.

TraceQL editor hỗ trợ truy vấn theo Trace ID. Search builder cũng có thể tìm traces theo service name, span name, duration và attributes.

### Phân biệt ba kết quả

| Kết quả | Ý nghĩa |
|---|---|
| Trace trả về spans | Trace đang truy vấn được trong datasource/scope đó |
| No results / not found | Query không tìm thấy trace trong phạm vi hiện tại; cần tiếp tục kiểm tra |
| Query error / timeout / permission error | Không thể kết luận trace có hay không; truy vấn chưa hoàn tất thành công |

### Không dùng search rộng để kết luận trace ID cụ thể

Tìm service checkout và thấy các trace khác không chứng minh trace ID cần tìm tồn tại. Phải tìm **đúng trace ID** hoặc xác minh trace bằng span/attributes có correlation rõ ràng. Tương tự, search không trả kết quả có thể do time range/attribute search khác; exact ID query là bước đối chứng quan trọng.

## 9. TraceQL để tìm trace theo thuộc tính khi không có ID

Khi trace ID không còn hoặc không được ghi vào log, có thể tìm traces theo service, operation, status, duration và attributes nếu trace còn được lưu.

Ví dụ TraceQL minh họa:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

Ví dụ tìm span có duration lớn hơn một giây (cú pháp attribute/duration có thể cần chỉnh theo editor/version):

~~~traceql
{ resource.service.name = "checkout" && duration > 1s }
~~~

**Search theo thuộc tính không khôi phục trace bị drop/expired.** Nó chỉ tìm các trace còn tồn tại và phù hợp điều kiện. Nếu sampling chỉ giữ error/high-latency traces, Search có thể thiên về những trường hợp bất thường; đừng coi phân phối Search là toàn bộ traffic.

### Search builder và TraceQL editor

- **Search builder:** tiện chọn service, span name, duration, status và attributes bằng UI.
- **TraceQL editor:** phù hợp query phức tạp hơn, structural operators, spanset logic và truy vấn theo Trace ID.
- **Exact trace lookup:** dùng ID cụ thể để xác nhận một trace có truy vấn được không.

Ghi query thực tế, datasource, time range và error message khi lập biên bản; ảnh chụp kết quả search không đủ nếu không biết filter.

## 10. Retention của Tempo: trace đã có nhưng không còn được giữ

Tempo lưu traces thành blocks trong backend storage. Cơ chế compaction/retention quản lý thời gian giữ blocks; khi hết hạn, dữ liệu có thể bị xóa theo chu kỳ xử lý retention. **Time picker của Grafana không thể mở rộng retention của backend.**

### Thời gian lưu phải kiểm tra ở backend

Trong Tempo self-managed, cấu hình compaction có thuộc tính block_retention; tài liệu cấu hình hiện hành mô tả giá trị mặc định là **336h (14 ngày)** nếu không được override. Giá trị triển khai thật có thể khác do:

- Cấu hình global compaction.block_retention.
- Tenant-specific overrides.
- Version và chế độ triển khai Tempo.
- Chính sách lưu trữ của Grafana Cloud hoặc backend quản lý.
- Archive/backup hoặc storage lifecycle policies bên ngoài Tempo.

**Không lấy 14 ngày làm cam kết retention của mọi hệ thống.** Đọc cấu hình thực tế và hỏi người vận hành backend nếu không có quyền.

### Retention và thời điểm xóa

Retention thường được thực hiện bởi compaction/retention jobs theo chu kỳ; trace vừa qua ngưỡng retention có thể không biến mất chính xác cùng một giây. Tuy nhiên, sau khi block đã bị xóa và không có archive/backup, query Tempo không thể tái tạo trace chỉ từ trace ID.

### Ví dụ

Giả sử:

- Tempo block retention: 7 ngày.
- Log retention: 30 ngày.
- Metrics retention: 90 ngày.
- Incident xảy ra 12 ngày trước.

Khi điều tra:

| Signal | Có thể còn dữ liệu? | Cách dùng |
|---|---|---|
| Tempo trace | Có thể đã hết retention | Không kết luận sampling nếu trước đây có trace |
| Loki logs | Có thể còn | Tìm trace ID, lỗi, deployment, request context |
| Prometheus metrics | Có thể còn | Xem RED/latency/traffic theo service/time |

Các thời hạn trên chỉ là **giả định lab**. Trong môi trường thật, lấy thời gian retention từng backend.

## 11. Khi trace không tìm thấy: phân biệt retention với sampling

Chỉ nhìn một trace ID không tìm thấy thì không thể biết nó bị sampling hay hết retention. Hãy tìm thêm bằng chứng:

| Câu hỏi | Bằng chứng hữu ích | Diễn giải |
|---|---|---|
| Trace có từng được gửi tới Tempo không? | Collector export logs, distributor received spans metrics | Có thể xác nhận đường ingest |
| Sampling policy có drop không? | SDK sampler config, collector tail-sampling decision logs/metrics | Có thể xác nhận sampling decision |
| Trace có được lưu trước đây không? | Search/trace archive, incident snapshot, prior query result | Có thể chứng minh từng tồn tại |
| Trace hết retention chưa? | block_retention, tenant overrides, compaction/deletion history | Đối chiếu tuổi trace với retention |
| Query đúng không? | Exact trace ID, datasource UID, tenant, query inspector | Loại trừ lỗi correlation/query |
| Backend có đang truy vấn dữ liệu mới/cũ đúng không? | Live-store, block-builder, object storage, query errors | Phát hiện ingest/query/storage failure |

### Các metrics Tempo hữu ích

Tài liệu troubleshooting Tempo đề xuất kiểm tra các metrics như:

- tempo_distributor_spans_received_total: spans distributor nhận được.
- tempo_live_store_traces_created_total: traces được tạo trong live-store.
- tempo_receiver_accepted_spans: spans được receiver chấp nhận, có thể phân theo receiver.

Tên metric/labels và khả năng có mặt phụ thuộc phiên bản/deployment. Dùng Prometheus/metrics endpoint thực tế để xác minh; **giá trị tăng của metric toàn hệ không chứng minh trace ID cụ thể đã được ingest**.

### Chẩn đoán theo thứ tự

1. Copy trace ID từ log/exemplar và xác minh format.
2. Chọn đúng Tempo datasource/tenant.
3. Chạy exact trace ID query.
4. Kiểm tra khoảng thời gian và search filters.
5. Kiểm tra distributor/collector receive metrics và export errors.
6. Xác minh sampler decision ở SDK/collector.
7. Đối chiếu tuổi trace với block retention và tenant overrides.
8. Nếu trace gần đây, kiểm tra ingest lag/live-store/block-builder/object storage.
9. Ghi kết luận theo bằng chứng, hoặc ghi **chưa xác định** nếu thiếu telemetry/policy logs.

## 12. Tempo trace-to-logs: hai phía đều phải được cấu hình

Grafana hỗ trợ mở logs liên quan từ span trong Tempo và đi ngược từ log line trong Loki về trace. Hai hướng dùng cấu hình khác nhau.

### Hướng A — Trace → Logs

Tempo datasource điều khiển cách Grafana tìm logs khi người dùng click span:

1. Mở **Connections → Data sources → Tempo**.
2. Tìm phần **Trace to logs**.
3. Chọn Loki datasource.
4. Cấu hình **Span start time shift** và **Span end time shift**.
5. Map span/resource tags sang Loki stream labels đúng tên.
6. Chọn Filter by trace ID hoặc custom query theo thiết kế.
7. Save và mở trace để kiểm tra link **Logs for this span**.

Span timestamp có độ chính xác milliseconds nhưng log lines thường được ghi hơi trước/sau span boundary. Nếu shift bằng 0, log có thể nằm ngoài cửa sổ query. Tài liệu Grafana gợi ý một điểm bắt đầu phổ biến là **-2s** cho start shift và **+2s** cho end shift; các hệ thống khác có thể cần khoảng khác.

### Hướng B — Logs → Trace

Loki datasource cần **Derived fields**:

1. Mở **Connections → Data sources → Loki**.
2. Trong **Additional settings → Derived fields**, chọn Add.
3. Đặt tên field, ví dụ TraceID.
4. Chọn Regex in log line hoặc Label theo cấu trúc dữ liệu.
5. Regex phải có capture group lấy đúng trace ID.
6. Bật **Internal link** và chọn Tempo datasource đúng.
7. Query/value dùng giá trị trace ID được trích, theo cấu hình UI.
8. Save & test và thử với một log line có trace ID thật.

Ví dụ regex nếu log có trace_id=<32-hex-id>:

~~~regex
trace_id=([0-9a-fA-F]{32})
~~~

Nếu log format là traceID=... hoặc JSON traceId, phải dùng regex tương ứng. Nếu các service phát field names khác nhau, có thể cần nhiều derived fields hoặc chuẩn hóa log schema.

### Cả hai phía đều cần thiết

| Hướng | Cấu hình cần có |
|---|---|
| Trace → Logs | Tempo datasource: Loki target, time shifts, tags/custom query |
| Logs → Trace | Loki datasource: Derived field, regex/label extraction, internal Tempo link |

Chỉ cấu hình Tempo trace-to-logs **không tự tạo link từ Loki log line về Tempo**. Tương tự, chỉ tạo Loki derived field không đủ để span view tự truy vấn logs theo tags/time window.

## 13. Mapping tags và labels: tên phải khớp chính xác

Ví dụ spans có attributes:

~~~text
resource.service.name = "checkout"
resource.k8s.namespace.name = "staging"
resource.k8s.pod.name = "checkout-7d9f"
~~~

Loki stream labels:

~~~text
service_name="checkout"
namespace="staging"
pod="checkout-7d9f"
~~~

Tempo trace-to-logs mapping cần:

| Span tag/resource attribute | Loki label |
|---|---|
| service.name | service_name |
| k8s.namespace.name | namespace |
| k8s.pod.name | pod |

Nếu cấu hình nhầm service.name → service, trong khi Loki stream label là service_name, link có thể không trả logs mà không có lỗi hiển thị rõ. Đây là **correlation mapping failure**, không phải sampling.

### Không biến trace ID thành stream label bừa bãi

Trace ID có cardinality rất cao, thường khác nhau theo từng request. Không nên mặc định index trace_id thành Loki stream label vì có thể tạo số streams rất lớn. Hãy dùng:

- Trace ID trong log body/structured metadata và Loki derived field.
- Structured metadata theo khả năng/version/schema của Loki.
- Các stream labels có cardinality thấp như service, namespace, cluster.

### Custom query

Nếu built-in tags không đủ, Tempo trace-to-logs có thể dùng custom LogQL query dựa trên span attributes. Ví dụ minh họa:

~~~logql
{service_name="checkout", namespace="staging"} |= "trace_id"
~~~

Query thực tế nên nhận giá trị từ span context qua template variables theo hướng dẫn phiên bản, đồng thời filter trace ID ở pipeline/body nếu phù hợp. Không đặt trace ID vào selector như stream label nếu nó không thực sự là label.

## 14. Trace-to-metrics: span có thể mở metrics ngay cả khi trace bị drop?

Grafana Tempo datasource có cấu hình **Trace to metrics** để từ span điều hướng tới Prometheus hoặc datasource metrics tương thích. Link này cần:

- Tempo datasource.
- Prometheus-compatible datasource.
- Metrics tương ứng với service/span, ví dụ request count và duration.
- Tag mappings đúng với labels/attributes của metrics.

Tính năng trace-to-metrics **không yêu cầu Tempo metrics-generator**; nó chỉ điều hướng tới metrics đã tồn tại trong backend metrics.

### Cấu hình

1. Mở Tempo datasource → Trace to metrics.
2. Chọn Prometheus datasource.
3. Cấu hình span start/end time shifts nếu cần.
4. Map tags từ span attributes/resource sang metric labels.
5. Có thể dùng basic query hoặc custom queries phù hợp.
6. Mở trace và kiểm tra link **Metrics for this span**.

### Metrics từ trace khác với metrics độc lập

Tempo metrics-generator có thể tạo span metrics/service graph từ các spans đã ingest. Nếu traces bị head sampled trước khi tới Tempo, metrics-generator chỉ nhìn thấy sample và metrics sinh ra có thể không đại diện toàn bộ traffic. Nếu tail sampling xảy ra sau collector metrics generation, metrics tạo **trước sampler** có thể bao phủ cả traffic.

### Lưu ý ratio-based sampling

Tempo có cơ chế hỗ trợ scale metrics với **fixed ratio-based sampling** khi sampling ratio được ghi lại trên span (ví dụ attribute hoặc W3C tracestate threshold theo cấu hình). Đây là tình huống chuyên biệt; không áp dụng multiplier tùy tiện cho tail sampling vì tail policy giữ trace theo error/latency/attributes, không phải một tỷ lệ cố định đồng đều.

**Fallback quan trọng:** Nếu exact trace không có nhưng Prometheus metrics độc lập còn dữ liệu, vẫn có thể xem traffic/error/latency theo service và time range. Nếu metrics được tạo từ sampled traces, phải biết sampling stage và multiplier trước khi coi chúng đại diện toàn hệ thống.

## 15. Correlations tổng quát trong Grafana

Ngoài các cấu hình riêng của Tempo datasource, Grafana có **Correlations** để tạo liên kết theo context từ một datasource tới query khác hoặc external URL. Tính năng này linh hoạt hơn cho những mapping không nằm trong các trace-to-logs/metrics defaults.

Theo tài liệu hiện hành, **Trace correlations** cần Grafana 12 trở lên và quyền Admin để cấu hình hoặc provision. Trong trace view, correlation có thể tạo link tới logs, metrics, profiles hoặc hệ thống ngoài, sử dụng span/resource attributes làm tham số.

### Khi nào dùng built-in trace links?

- Trace → Logs chuẩn qua Tempo/Loki: bắt đầu với Trace to logs.
- Logs → Trace qua trace ID trong log: Loki Derived fields.
- Trace → Metrics query trong Prometheus: Trace to metrics.
- Custom route/query tới datasource khác, external URL, hoặc logic mapping riêng: Trace correlations.

### Kiểm tra correlation

1. Xác nhận phiên bản Grafana hỗ trợ feature.
2. Xác nhận target datasource và quyền.
3. Xác nhận span attribute thực sự tồn tại, đúng scope (resource/span).
4. Xác nhận template variables trong correlation dùng đúng tên attribute.
5. Chạy thử với một span có đầy đủ attributes.
6. Kiểm tra URL/query được tạo và kết quả tại đích.

Không tạo correlation chỉ dựa vào tên tag tưởng tượng; hãy xem span details/JSON để xác nhận key và value thật.

## 16. Khi trace đã hết retention: điều gì còn làm được?

Nếu Tempo đã xóa block hết hạn, trace không thể mở lại bằng cách:

- Tăng Grafana time range.
- Tăng query timeout.
- Thay TraceQL selector.
- Tạo thêm data link từ log.
- Chạy lại cùng trace ID.

Những thao tác này chỉ thay đổi cách truy vấn hoặc điều hướng; chúng không phục hồi dữ liệu đã bị xóa.

### Fallback theo câu hỏi

| Câu hỏi điều tra | Fallback nếu trace không còn |
|---|---|
| Lỗi tăng vào lúc nào? | Prometheus error rate, latency, traffic; Loki timestamps |
| Service/operation nào bị ảnh hưởng? | Metrics theo service/route; logs theo labels/structured fields |
| Có deployment/config change không? | Dashboard annotations, deployment events, audit logs |
| Request cụ thể đã báo lỗi gì? | Loki logs theo request ID/trace ID nếu còn |
| Dependency nào chậm? | Metrics service/dependency, logs timeout, service graph nếu dữ liệu còn |
| Một trace đại diện còn không? | Tìm trace khác cùng service/operation/time/status nếu còn retention |
| Sự kiện có xảy ra nhiều lần? | Metrics/business counters hoặc event store phù hợp |

### Giới hạn của fallback

- Logs có thể không đầy đủ hoặc có nhiều entries cho cùng request.
- Metrics là aggregate; không tái tạo được từng span.
- Service graph từ trace cũng có thể bị ảnh hưởng bởi sampling.
- Trace khác cùng service chỉ là ví dụ tương tự, không phải trace gốc.
- Không có trace ID nghĩa là không thể khẳng định chính xác thứ tự spans của request ban đầu.

Trong incident report, ghi rõ **trace gốc không còn truy vấn được** và tách kết luận dựa trên metrics/logs khỏi những chi tiết chỉ có trace mới chứng minh được.

## 17. Tối ưu sampling để vẫn giữ được traces quan trọng

Sampling policy cần phản ánh mục tiêu điều tra và chi phí:

| Chính sách | Ưu điểm | Rủi ro/giới hạn |
|---|---|---|
| Head ratio thấp | Giảm chi phí sớm, dễ vận hành | Có thể bỏ request lỗi hiếm |
| Head ratio cao | Giữ nhiều trace hơn | Tăng ingest/storage cost |
| Tail keep errors | Giữ nhiều trace bất thường nếu spans đến đủ | Collector cần buffer, routing và capacity |
| Tail keep slow traces | Tập trung latency outliers | Phải chọn threshold đúng; có thể miss span late |
| Tail + baseline sample | Có cả lỗi/slow và mẫu bình thường | Policy phức tạp hơn, cần giám sát |
| Fixed ratio sampling | Dễ ước lượng population khi ratio ổn định | Cần metadata/multiplier chính xác; không phù hợp policy bias |

### Không chỉ nhìn sampling percentage

Một policy “10%” có thể không giữ đúng 10% ở từng service/tenant nếu có nhiều nhánh policy, drop rules, parent-based decisions hoặc điều kiện khác. Cần kiểm tra:

- Sampler type và stage.
- Sampling decision/attributes/tracestate.
- Policy precedence và fallback.
- Collector routing theo trace ID cho tail sampling.
- Export failures và late spans.
- Tỷ lệ trace nhận được ở Tempo so với trace bắt đầu ở ứng dụng.
- Metrics được sinh trước hay sau sampling.

### Đặt mục tiêu rõ ràng

Ví dụ một policy vận hành có thể là:

~~~text
Giữ 100% trace có ERROR (nếu tail sampler nhìn thấy toàn trace)
Giữ trace duration > 2s
Giữ 5% baseline traces bình thường
Giám sát riêng số spans received, sampled, dropped và export failures
~~~

Các tỷ lệ và ngưỡng là ví dụ lab. Cần đo tải thực, khả năng collector, ngân sách và yêu cầu compliance trước khi áp dụng.

## 18. Dashboard quan sát sampling và trace availability

Không nên chỉ có dashboard xem trace. Cần theo dõi **đường tạo, lấy mẫu, ingest, lưu trữ và truy vấn**.

### Các chỉ số có thể theo dõi

| Lớp | Ví dụ chỉ số/tín hiệu | Câu hỏi |
|---|---|---|
| SDK / Application | Spans started/exported, sampler decisions nếu instrument | App có tạo/export spans không? |
| Collector | Accepted/refused/exported spans, tail sampling decision counts, queue/retry | Collector có nhận và gửi đúng không? |
| Tempo Distributor | tempo_distributor_spans_received_total | Tempo có nhận spans không? |
| Tempo Live-store | tempo_live_store_traces_created_total | Trace mới có được tạo trong live-store? |
| Tempo storage | Block-builder/compactor errors, object storage availability | Blocks có được ghi/compact/giữ đúng không? |
| Query path | Search/TraceQL errors, latency, timeout | Truy vấn có hoạt động không? |
| Correlation | Links present/absent, failed lookups nếu có instrumentation | Link có tìm đúng datasource/ID không? |

Không phải mọi deployment expose cùng metrics. Dùng metrics/logs thật của version đang chạy; không tạo panel cho metric chưa được xác nhận tồn tại.

### RED metrics có thể bao phủ traffic dù traces được tail-sampled

Nếu cần RED metrics cho toàn bộ traffic, hãy tạo span metrics/service graph **trước tail sampler** trong collector pipeline. Nếu tạo metrics trong Tempo sau khi traces đã bị head-sampled trước ingest, các metric sinh ra chỉ đại diện phần trace được gửi đến Tempo, trừ khi fixed ratio sample được ghi và scale theo cơ chế được hỗ trợ.

### Cẩn thận khi chạy hai metrics generators

Nếu vừa tạo span metrics ở collector vừa bật Tempo metrics-generator, có thể có **hai bộ series** tương tự, làm tăng cardinality/chi phí và gây double count nếu dashboard cộng cả hai. Chọn một generation path có chủ đích và đặt tên/data source/labels rõ ràng.

## 19. Troubleshooting: trace link không mở hoặc không xuất hiện

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Exemplar click trả 404 | Trace sampled out/expired hoặc sai Tempo datasource | Exact trace ID query, datasource mapping, sampling/retention |
| Exemplar không hiện trên panel | Prometheus exemplar storage/format/query type chưa đúng | Kiểm tra OpenMetrics, exemplar feature, Range query |
| Trace → Logs link không xuất hiện | Chưa chọn Loki datasource hoặc span tag trống | Tempo Trace to logs settings, span attributes |
| Trace → Logs link mở nhưng No data | Time shifts quá hẹp, label mapping sai, logs ngoài retention | Tăng shift hợp lý, xác minh Loki labels/time |
| Loki log line không có link Tempo | Chưa cấu hình Derived fields | Loki Additional settings → Derived fields |
| Derived field link sai trace ID | Regex capture group sai hoặc field name khác | Test regex với sample log line |
| Chỉ một số service có link | Một số service thiếu trace ID/tag hoặc format không thống nhất | Chuẩn hóa log schema, thêm derived field |
| Trace ID có trong log nhưng Tempo không tìm thấy | Trace bị sample/drop/expired hoặc chưa ingest | Kiểm tra collector/Tempo metrics và policy |
| TraceQL search trả rỗng | Sai datasource/time range/attributes hoặc trace không còn | Exact ID, search builder, query inspector |
| Trace search timeout | Query rộng, backend/index/blocks hoặc resource pressure | Thu hẹp time range/selector, kiểm tra backend |
| Trace-to-metrics link không xuất hiện | Chưa chọn metrics datasource hoặc tag mapping sai | Tempo Trace to metrics, span attributes |
| Trace-to-metrics link mở No data | Metric labels/time range không khớp | Kiểm tra query, shift, scrape/retention |
| Logs và traces lệch vài giây | Span/log timestamps không trùng | Điều chỉnh span time shifts |
| Link chỉ hoạt động với Admin | Viewer thiếu quyền datasource/dashboard | Kiểm tra RBAC và datasource access |
| Trace hiện một phần spans | Export failures, late spans, tail sampler routing/wait | Collector logs, trace completeness, pipeline |
| Trace mới không thấy ngay | Ingest lag/live-store/block flush | Distributor, live-store, block-builder |
| Trace cũ không thấy | Block retention hoặc block storage/query issue | Retention config, tenant overrides, compaction |
| Một trace ID tìm thấy ở datasource A nhưng không ở B | Sai Tempo instance/tenant/region | Kiểm tra UID, tenant, routing |
| Trace ID bị cắt | Regex, URL encoding, field extraction | So raw value 32-hex (nếu W3C) |
| Trace ID đúng nhưng spans bị chia trace khác | Context propagation bị đứt | Kiểm tra traceparent/inject/extract ở service hop |

### Trình tự điều tra ngắn

1. Xác minh trace ID raw và đúng datasource.
2. Tìm exact ID trực tiếp trong Tempo Explore.
3. Nếu query lỗi, xử lý datasource/query/permission trước.
4. Nếu không có kết quả, kiểm tra ingest metrics và collector.
5. Xác minh sampling stage/policy.
6. Đối chiếu tuổi trace với retention/tenant overrides.
7. Kiểm tra live-store/block-builder/storage nếu trace mới hoặc cũ bất thường.
8. Kiểm tra correlation configuration nếu trace tồn tại nhưng link không xuất hiện.
9. Dùng metrics/logs fallback và ghi rõ giới hạn.

## 20. Ma trận kiểm thử lấy mẫu, retention và correlation

| ID | Tình huống | Trace lookup | Metrics/logs | Kết quả cần kết luận |
|---|---|---|---|---|
| T01 | Trace được giữ và còn retention | Có | Có thể có | Link và lookup hoạt động |
| T02 | Head sampler drop trace | Không | Có thể còn | Không có trace do sampling nếu policy/decision chứng minh |
| T03 | Tail sampler drop trace bình thường | Không | Có thể còn | Policy giữ errors/slow, drop baseline |
| T04 | Trace từng lưu nhưng hết retention | Không | Có thể còn lâu hơn | Expired; không gọi là sampled out |
| T05 | Trace chưa export tới Tempo | Không | Metrics/logs có thể có | Kiểm tra SDK/collector/export |
| T06 | Tempo ingest delay | Có thể chưa | Metrics/logs đã có | Kiểm tra distributor/live-store/block flush |
| T07 | Exemplar trỏ datasource sai | Không qua link | Metric vẫn có | Correlation config failure |
| T08 | Exemplar trỏ trace sampled out | Không | Metric/exemplar có | Reference tồn tại nhưng trace không được giữ |
| T09 | Loki derived field regex sai | Trace có thể tìm trực tiếp | Log có trace ID | Logs → Trace link failure |
| T10 | Tempo trace-to-logs tag mismatch | Trace có | Loki có logs | Span → Logs link failure |
| T11 | Span/log boundary lệch 1–2s | Trace có | Logs có | Time shift cần điều chỉnh |
| T12 | Trace ID đúng, span ID bị dùng nhầm | Không | Log có IDs | Sửa loại ID |
| T13 | Tenant khác nhau | Không ở tenant hiện tại | Có ở tenant khác | Scope/permission mismatch |
| T14 | Metrics generator chạy sau head sampling | Trace subset | Metrics subset | Không coi RED metrics là full traffic |
| T15 | Metrics generation trước tail sampling | Trace subset | RED metrics có thể đủ population | Xác nhận pipeline order |
| T16 | Query rộng bị timeout | Không rõ | Có | Query failure, chưa kết luận trace absent |

## 21. Bài thực hành: chẩn đoán trace ID không mở được

**Bối cảnh lab:** Grafana có Prometheus, Loki và Tempo data sources; một ứng dụng demo phát metrics, logs có trace ID và OpenTelemetry traces. Người học phải tìm nguyên nhân khi một link từ metric exemplar hoặc log line mở ra trang Tempo không có trace.

### Pha A — Xác minh nguồn và định dạng

1. Ghi Grafana version, Tempo/Loki/Prometheus datasource UIDs và tenant nếu có.
2. Tạo hoặc chọn một request lab có trace ID W3C 32 ký tự hex.
3. Xác minh log line thực sự chứa ID, không phải span ID.
4. Xác minh trace context được inject/extract qua các service.
5. Chạy exact trace ID lookup trong Tempo Explore và lưu kết quả.

### Pha B — Trace-to-logs và Logs-to-trace

6. Trong Tempo datasource, cấu hình Trace to logs trỏ đúng Loki.
7. Map span resource attributes sang Loki labels thật, ví dụ service.name → service_name.
8. Bắt đầu với span time shifts -2s/+2s nếu phù hợp dữ liệu lab; mở Logs for this span.
9. Trong Loki datasource, tạo Derived field với regex capture group phù hợp trace_id.
10. Bật Internal link và chọn Tempo datasource; thử log line có ID hợp lệ.
11. Thử một log line thiếu trace ID hoặc sai format; xác nhận link không xuất hiện/không tạo giá trị sai.

### Pha C — Exemplar từ Prometheus

12. Xác minh exporter/client library hỗ trợ exemplars và Prometheus lưu exemplar.
13. Xác minh format scrape tương thích OpenMetrics theo môi trường lab.
14. Cấu hình exemplar link trong Prometheus datasource trỏ đúng Tempo.
15. Mở Range query trên Time series, bật exemplars và click một marker.
16. Ghi trace ID từ exemplar và chạy exact lookup độc lập.

### Pha D — Mô phỏng sampling

17. Dùng collector/SDK lab với head sampler ratio thấp hoặc cấu hình tail sampler có policy; không thay đổi production.
18. Tạo một request bình thường và một request lỗi/latency cao.
19. Quan sát sampler decision và xem trace nào được gửi tới Tempo.
20. Xác nhận metrics/logs có thể vẫn ghi nhận request bình thường dù trace không có.
21. Nếu dùng tail sampling, kiểm tra tất cả spans của trace đi đến decision point phù hợp và collector có đủ capacity/wait.
22. Ghi sampling stage, ratio/policy, decision evidence và trace IDs thử nghiệm.

### Pha E — Mô phỏng retention

23. Không giảm retention trên production. Trong môi trường cô lập, dùng backend/test tenant có thời gian retention ngắn được quản trị viên phê duyệt.
24. Ghi thời gian trace được ingest và cấu hình block retention/tenant override.
25. Sau khi retention job/compaction thực hiện, thử exact lookup trace cũ.
26. So với metrics/logs có retention dài hơn (nếu lab cung cấp).
27. Giải thích vì sao tăng Grafana time range không khôi phục trace đã xóa.

### Pha F — Fallback và báo cáo

28. Khi trace không có, tìm metrics RED theo service/time range.
29. Tìm Loki logs theo service, time range, request ID hoặc trace ID nếu log còn.
30. Tìm một trace khác cùng operation/status để lấy ví dụ, ghi rõ đó không phải trace gốc.
31. Phân loại nguyên nhân: sampling, retention, ingest/query, correlation hoặc chưa xác định.
32. Lập báo cáo với bằng chứng và giới hạn; không khẳng định nguyên nhân nếu chỉ có No results.

### Bằng chứng cần nộp

| Hạng mục | Tiêu chí PASS |
|---|---|
| Trace ID | Đúng định dạng và phân biệt trace ID/span ID |
| Datasource | Ghi đúng Tempo/Loki/Prometheus UID và tenant |
| Direct lookup | Có kết quả hoặc lỗi chính xác từ Explore |
| Sampling | Có stage/policy/decision evidence, không suy từ 404 |
| Retention | Có cấu hình/tenant override và tuổi dữ liệu |
| Ingest | Có collector/distributor evidence nếu cần |
| Trace-to-logs | Tempo target, tags, time shifts đúng |
| Logs-to-trace | Loki derived field, regex, internal link đúng |
| Exemplars | Prometheus exemplar storage/format/link đúng |
| Fallback | Metrics/logs dùng cùng scope/time và nêu rõ giới hạn |
| Safety | Chỉ thay đổi lab; không sửa production retention/sampling |
| Conclusion | Phân loại nguyên nhân có bằng chứng hoặc ghi chưa xác định |

## 22. Mẫu incident note khi trace không tìm thấy

~~~text
Incident: [ID/title]
Observed at: [timestamp + timezone]
Service / environment / cluster: [scope]
Trace ID: [redacted or approved identifier]
Source link: [exemplar / Loki derived field / data link]
Grafana version: [version]
Tempo datasource UID / tenant: [scope]
Direct TraceQL lookup: [found / no result / error]
Trace ingestion evidence: [collector/distributor metrics/logs]
Sampling stage and policy: [SDK head / collector tail / none / unknown]
Sampling decision evidence: [record]
Trace age: [duration]
Tempo block retention / tenant override: [actual config or unknown]
Loki log availability: [yes/no/time range]
Prometheus metric availability: [yes/no/time range]
Correlation config: [tags / regex / time shifts / datasource]
Classification: [sampled out / expired / not ingested / query failure / correlation failure / unknown]
Fallback evidence: [metrics/logs/other trace]
Limitations: [what cannot be reconstructed]
Next action: [owner and follow-up]
~~~

### Ví dụ kết luận tốt

> “Loki còn log trace_id và Prometheus còn request/error metrics trong khoảng 10:00–10:15. Exact lookup trên Tempo datasource tempo-staging không trả trace. Collector tail-sampling decision log ghi trace ID này bị drop theo baseline policy. Vì vậy đây là trace sampled out; metrics/logs vẫn dùng được để xác định thời điểm và service bị ảnh hưởng, nhưng không thể khôi phục span tree của request này.”

### Ví dụ kết luận chưa đủ bằng chứng

> “Tempo trả No results nên trace đã bị sampling.”

Câu này chưa loại trừ retention, ingest failure, tenant mismatch, sai ID, query error hoặc link configuration. Cần ghi **chưa xác định** cho tới khi có bằng chứng.

## 23. Câu hỏi tự đánh giá

1. Phân biệt sampling với retention theo thời điểm và tác động tới trace.
2. Vì sao log line có trace ID không chứng minh Tempo có trace?
3. Head sampling quyết định ở giai đoạn nào và có giới hạn gì với lỗi hiếm?
4. Tail sampling cần điều kiện gì để đánh giá toàn bộ trace?
5. Vì sao tail sampler không thể giữ trace đã bị SDK head sampler drop?
6. Exemplar là gì và khác trace storage ra sao?
7. Những điều kiện nào cần có để Prometheus exemplar link tới Tempo hoạt động?
8. Vì sao Prometheus Instant query không phải lựa chọn xem exemplars?
9. Trace ID W3C khác span ID về độ dài/ý nghĩa thế nào?
10. Cần kiểm tra gì khi trace ID bị cắt hoặc regex không match?
11. TraceQL exact ID query khác Search theo service/duration như thế nào?
12. Vì sao Search thấy trace khác cùng service không chứng minh trace ID gốc tồn tại?
13. Retention của Tempo được quản lý ở đâu và vì sao không lấy mặc định làm SLA?
14. Vì sao tăng Grafana time range không khôi phục trace đã hết retention?
15. tempo_distributor_spans_received_total chứng minh điều gì và không chứng minh điều gì?
16. Vì sao Trace to logs và Loki Derived fields cần cấu hình cả hai phía cho liên kết hai chiều?
17. Span start/end time shift giúp xử lý vấn đề gì?
18. Vì sao tag mapping phải khớp chính xác Loki stream labels?
19. Vì sao không nên dùng trace ID làm Loki stream label thông thường?
20. Trace-to-metrics có cần Tempo metrics-generator không?
21. Metrics-generator sau head sampling có thể không đại diện toàn traffic ra sao?
22. Vì sao metrics generation trước tail sampling có thể giữ RED metrics cho toàn traffic?
23. Khi nào ratio-based sample multiplier có thể áp dụng và vì sao không áp dụng tùy tiện cho tail sampling?
24. Nếu trace không còn, metrics/logs có thể chứng minh điều gì và không thể tái tạo điều gì?

## 24. Checklist trước khi kết luận trace bị mất

1. **Xác minh Trace ID:** đúng trace ID, không nhầm span ID, không bị cắt/encode sai.
2. **Chọn đúng Tempo datasource và tenant:** không suy từ tên hiển thị.
3. **Chạy exact lookup:** dùng Explore/TraceQL trực tiếp, tách link failure khỏi trace absence.
4. **Đọc query errors:** No results khác timeout, permission denied hoặc datasource failure.
5. **Kiểm tra context propagation:** traceparent inject/extract qua các service.
6. **Kiểm tra ingestion:** collector export, Tempo distributor, live-store và block-builder.
7. **Kiểm tra sampling stage:** SDK/head/collector tail và policy decision.
8. **Kiểm tra retention thật:** global block retention, tenant overrides, Cloud policy và archive.
9. **Phân biệt sampled out và expired:** cần policy evidence hoặc retention/history, không chỉ 404.
10. **Kiểm tra exemplars:** OpenMetrics, exemplar storage, label name và đúng Tempo link.
11. **Kiểm tra Trace to logs:** Loki datasource, time shifts, span tags và custom query.
12. **Kiểm tra Logs to trace:** Loki Derived fields, regex capture, Internal link và Tempo datasource.
13. **Kiểm tra Trace to metrics:** datasource, tag mapping, metric labels và time shifts.
14. **Không index trace ID bừa bãi:** tránh stream cardinality cao trong Loki.
15. **Dùng fallback đúng:** metrics cho aggregate, logs cho sự kiện đã ghi, trace khác cho ví dụ tương tự.
16. **Nêu rõ giới hạn:** không tuyên bố tái dựng spans/request nếu trace gốc không còn.
17. **Bảo vệ dữ liệu:** redaction IDs/PII/secrets trong screenshot, URL và incident report.
18. **Thử trong lab:** không thay sampling/retention production khi chỉ cần chứng minh một tình huống.
19. **Ghi bằng chứng:** source, time range, tenant, config, query, result và classification.
20. **Nếu thiếu bằng chứng, ghi chưa xác định:** không đoán sampling hoặc retention từ một lỗi link.

**Ghi nhớ:** Sampling quyết định trace nào được giữ; retention quyết định trace đã lưu còn tồn tại bao lâu; correlation quyết định Grafana có tìm đúng trace từ metrics/logs hay không. Một trace ID trong log hoặc exemplar chỉ là **đường dẫn tới dữ liệu**, không bảo đảm dữ liệu đích còn tồn tại. Khi trace không mở được, hãy tìm trực tiếp bằng Tempo Explore, xác minh ingest/sampling/retention và kiểm tra cấu hình liên kết. Nếu trace gốc không còn, dùng metrics và logs để tiếp tục điều tra, đồng thời ghi rõ những chi tiết không thể khôi phục.

### Tài liệu tham khảo chính thức

- [Grafana Tempo — Sampling: head, tail and correlation implications](https://grafana.com/docs/tempo/latest/set-up-for-tracing/instrument-send/set-up-collector/tail-sampling/).
- [Grafana Tempo — Unable to find traces](https://grafana.com/docs/tempo/latest/troubleshooting/querying/unable-to-see-trace/).
- [Grafana Tempo — Configuration and block retention](https://grafana.com/docs/tempo/latest/configuration/).
- [Grafana — Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/).
- [Grafana — Troubleshoot Tempo correlation issues](https://grafana.com/docs/grafana/latest/datasources/tempo/troubleshooting/).
- [Grafana — Configure trace to metrics correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-metrics/).
- [Grafana — Trace correlations](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/trace-correlations/).
- [Grafana — Write TraceQL queries and search by Trace ID](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-editor/).
- [Grafana — Search traces using the query builder](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-search/).
- [Grafana — Configure Prometheus exemplars](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/).
- [Grafana — Introduction to exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/).
- [Grafana Tempo — Choose where to generate metrics from traces](https://grafana.com/docs/tempo/latest/metrics-from-traces/where-to-generate-metrics/).
- [Grafana Tempo — Handling sampled traces in span metrics](https://grafana.com/docs/tempo/latest/metrics-from-traces/span-metrics/span-metrics-metrics-generator/).
