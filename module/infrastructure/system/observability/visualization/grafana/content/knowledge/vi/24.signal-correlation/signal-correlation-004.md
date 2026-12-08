# Đi từ log có trace ID đến trace tương ứng

## 1. Mục tiêu: biến một dòng log thành điểm vào của cuộc điều tra phân tán

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố. Trong chương **Liên kết tín hiệu**, bài này hướng dẫn một luồng điều tra cụ thể: **đọc trace ID từ một log entry, xác thực ID, rồi mở đúng trace tương ứng trong Grafana Tempo**.

Ví dụ, dashboard checkout cho thấy 5xx tăng lúc 14:10. Logs panel có dòng:

```json
{
  "service_name": "checkout",
  "environment": "prod",
  "level": "error",
  "message": "payment provider timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
```

Trace ID là chìa khóa để tìm toàn bộ trace đã được ghi nhận. Khi mở trace, người trực có thể xem các spans của checkout, payment, database và những dịch vụ khác đã propagate cùng trace context. Từ đó, một log message có thể dẫn tới **waterfall, span attributes, events, status và các dependency calls** liên quan.

Luồng này chỉ hoạt động nếu log thực sự ghi đúng trace ID, context được propagate, trace đã được gửi và lưu trong Tempo, và người xem có quyền truy cập cả hai datasource. **Có trace ID trong log không bảo đảm trace tồn tại hoặc được lưu.**

Sau bài học, bạn có thể:
1. Phân biệt **trace ID, span ID, request ID và W3C traceparent**.
2. Xác định trace ID nằm trong stream label, JSON/logfmt field, structured metadata hay plain text.
3. Tìm log bằng Loki/LogQL theo service, environment, time range và trace ID.
4. Kiểm tra định dạng/độ dài ID trước khi mở trace, tránh nhầm span ID hoặc request ID.
5. Cấu hình **derived fields/data links** để Grafana tạo liên kết từ log field sang Tempo.
6. Phân biệt **tra cứu trace trực tiếp bằng ID** với **TraceQL search** theo thuộc tính.
7. Xử lý các trường hợp trace không tìm thấy do sampling, propagation, tenant, retention, ingest lag hoặc ID sai.
8. Dùng logs, metrics và traces cùng scope để kiểm chứng giả thuyết sự cố.

> **Phạm vi ví dụ:** Bài dùng Grafana Loki, Grafana Tempo, LogQL và TraceQL. Tên menu, cách cấu hình derived fields và URL điều hướng có thể thay đổi theo phiên bản Grafana/plugin. Ưu tiên tùy chọn **Internal link tới Tempo datasource** nếu phiên bản hỗ trợ; tránh tự ghép URL frontend chưa được xác minh.

## 2. Trace ID, span ID và request ID khác nhau thế nào?

Ba ID này thường cùng xuất hiện trong log, nhưng có ý nghĩa khác nhau:

| ID | Nhận diện | Phạm vi | Dùng để |
| --- | --- | --- | --- |
| **Trace ID** | Một trace phân tán | Chung cho các spans thuộc trace đó | Tìm toàn bộ trace trong Tempo |
| **Span ID** | Một span cụ thể | Một thao tác trong trace | Xác định span/parent context cụ thể |
| **Request ID** | Một request theo quy ước ứng dụng/gateway | Phụ thuộc hệ thống | Tra cứu log, support ticket hoặc request record |
| **Correlation ID** | Một workflow/operation theo quy ước nghiệp vụ | Phụ thuộc cách sinh và propagate | Liên kết sự kiện qua nhiều hệ thống |
| **W3C traceparent** | Trace context header | Chứa trace ID, parent span ID và flags | Truyền context giữa services |

**Trace ID không phải Span ID.** Một trace có thể chứa hàng chục hoặc hàng trăm spans nhưng cùng một trace ID. Span ID thay đổi theo từng thao tác. Nếu copy span ID vào ô tìm trace ID, Tempo thường không tìm được trace tương ứng.

**Request ID cũng không tự là trace ID.** Ứng dụng có thể tạo request ID riêng, gateway có thể tạo ID khác, và trace ID được SDK tạo theo chuẩn tracing. Chỉ dùng request ID để mở Tempo khi hệ thống có mapping rõ ràng từ request ID sang trace ID.

## 3. Đọc W3C traceparent: lấy đúng đoạn trace ID

W3C Trace Context định dạng header traceparent phổ biến:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
│  │                                │                │
│  │                                │                └─ trace flags
│  │                                └────────────────── parent span ID
│  └─────────────────────────────────────────────────── trace ID
└────────────────────────────────────────────────────── version
```

Trong ví dụ:
- Version: `00`.
- Trace ID: `4bf92f3577b34da6a3ce929d0e0e4736` — **32 ký tự hex** (16 bytes).
- Parent span ID: `00f067aa0ba902b7` — **16 ký tự hex** (8 bytes).
- Trace flags: `01` — bit sampled được bật trong ví dụ.

Nếu log ghi toàn bộ traceparent, phải trích đúng **trace ID ở phần thứ hai**, không gửi cả chuỗi header vào trường Trace ID.

### 3.1. Trace flags không chứng minh trace đã có trong Tempo

Flag sampled trong traceparent cho biết sampling decision được truyền theo context tại thời điểm đó. Nó không bảo đảm:
- SDK/exporter đã gửi spans thành công.
- Collector không drop spans.
- Tempo đã ingest và giữ trace.
- Trace chưa hết retention.
- Người xem có quyền truy cập tenant chứa trace.

Một trace ID hợp lệ vẫn có thể không tìm thấy vì sampling hoặc lỗi pipeline. Ngược lại, một hệ thống có tail sampling có thể quyết định giữ/bỏ trace ở bước sau; đừng suy diễn kết quả lưu trữ chỉ từ một byte flags.

## 4. Xác định trace ID nằm ở đâu trong log

Trace ID có thể được ghi theo nhiều dạng.

**JSON field:**

```json
{
  "timestamp": "2026-12-08T07:10:12.421Z",
  "service_name": "checkout",
  "environment": "prod",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment provider timeout"
}
```

**Logfmt:**

```text
timestamp=2026-12-08T07:10:12.421Z service_name=checkout environment=prod trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=00f067aa0ba902b7 level=error msg="payment provider timeout"
```

**Plain text:**

```text
2026-12-08T07:10:12.421Z ERROR checkout payment provider timeout trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=00f067aa0ba902b7
```

**W3C header được log nguyên vẹn:**

```text
traceparent=00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Trước khi viết query, kiểm tra một log line thật đã được phép xem và xác định:
- Field nào chứa trace ID.
- Field có phải span ID hoặc request ID không.
- Giá trị có dấu ngoặc kép, prefix, dấu phân cách hoặc định dạng khác không.
- ID được log ở service nào, môi trường nào và theo timestamp nào.

Không mặc định mọi ứng dụng đều đặt tên field là `trace_id`; có thể là `traceId`, `traceID`, `otelTraceID` hoặc được parse từ `traceparent`.

## 5. Không đưa trace ID thành stream label của Loki

Trace ID có số lượng giá trị gần như khác nhau theo từng request. Nếu đưa mỗi trace ID thành **indexed stream label**, cardinality của Loki có thể tăng mạnh, tạo rất nhiều streams và làm chi phí ingest/query cao.

Thiết kế thường phù hợp hơn:
- Stream labels ổn định: `service_name`, `environment`, `region`, `cluster`, `namespace` khi có ích.
- Trace ID và span ID: lưu trong JSON/logfmt line hoặc **structured metadata** nếu pipeline/backend hỗ trợ.
- Khi query, dùng parser để trích trace ID hoặc dùng cơ chế metadata tương ứng.
- Tránh đưa request ID, user ID, session ID, raw URL và dữ liệu cá nhân thành indexed labels.

Ví dụ labels của stream:

```text
{service_name="checkout", environment="prod", region="ap"}
```

Trace ID nằm trong log entry:

```text
{"trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","message":"payment provider timeout"}
```

Điều này cho phép chọn service/environment bằng selector hiệu quả, rồi trích trace ID từ các dòng cần thiết. Nếu hệ thống dùng structured metadata, xác minh cú pháp truy vấn đúng với Loki version và ingestion pipeline.

## 6. Chọn đúng datasource, tenant và service trước khi tìm ID

Trong Grafana, **Loki datasource** dùng để tìm log; **Tempo datasource** dùng để mở trace. Hai datasource có thể nằm ở các tenants hoặc môi trường khác nhau.

Trước khi điều tra, xác minh:
1. Dashboard/Explore đang chọn Loki datasource đúng.
2. Tenant/workspace của Loki chứa log cần tìm.
3. Labels service/environment có đúng schema và values.
4. Tempo datasource trỏ tới môi trường tương ứng.
5. Tài khoản hiện tại có quyền đọc cả Loki và Tempo.
6. Time range bao phủ thời điểm log được ghi nhận, có xét ingest lag.
7. Trace retention chưa hết và backend Tempo đang hoạt động.

Ví dụ:
- `Loki-Prod` chứa logs checkout production.
- `Tempo-Prod` chứa traces production.
- `Loki-NonProd` và `Tempo-NonProd` là nguồn staging.

Tên chỉ mang tính minh họa. Chọn datasource theo cấu hình thực tế, không suy từ tên service hoặc dashboard. **Một ID hợp lệ nhưng mở nhầm Tempo staging sẽ không tìm thấy trace production.**

## 7. Tìm log chứa trace ID bằng LogQL

Giả sử Loki stream có labels `service_name` và `environment`, còn log line là JSON. Bắt đầu bằng selector:

```logql
{service_name="checkout", environment="prod"}
```

Thêm JSON parser để trích field:

```logql
{service_name="checkout", environment="prod"}
  | json
```

Lọc theo trace ID:

```logql
{service_name="checkout", environment="prod"}
  | json
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

Nếu muốn chỉ lấy log lỗi:

```logql
{service_name="checkout", environment="prod"}
  | json
  | level="error"
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

Các điều kiện:
- `trace_id` thực sự được JSON parser trích xuất.
- Field name đúng với JSON key; có thể khác case.
- Giá trị trace ID được copy nguyên vẹn.
- Selector service/environment khớp stream labels thật.
- Query time range đủ rộng để chứa log event.

Nếu JSON parser báo lỗi, kiểm tra `__error__` và log line thô trước khi lọc; không thêm `| __error__=""` ngay nếu mục tiêu là tìm nguyên nhân parse thất bại.

## 8. Tìm trace ID trong logfmt hoặc plain text

Với logfmt:

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

Với plain text, nếu ID được ghi dưới dạng chuỗi:

```logql
{service_name="checkout", environment="prod"}
  |= "4bf92f3577b34da6a3ce929d0e0e4736"
```

Plain-text search chỉ tìm chuỗi; nó không chứng minh chuỗi đó nằm trong field trace ID. Có thể cùng giá trị xuất hiện ở nội dung khác, payload hoặc một field không liên quan. Khi cần độ tin cậy, chuẩn hóa log schema và dùng JSON/logfmt parser.

Nếu log ghi W3C traceparent thay vì trace_id, có thể tìm chuỗi trace ID trong header để tìm log:

```logql
{service_name="checkout", environment="prod"}
  |= "4bf92f3577b34da6a3ce929d0e0e4736"
```

Sau đó kiểm tra log line và tách đúng phần trace ID. Không dùng toàn bộ traceparent làm trace ID.

## 9. Xác thực trace ID trước khi mở Tempo

Đối với W3C Trace Context và OpenTelemetry trace IDs:
- Trace ID thường có **32 ký tự hex** (16 bytes).
- Span ID thường có **16 ký tự hex** (8 bytes).
- Hex có thể được hiển thị chữ thường hoặc chữ hoa; hệ thống tìm kiếm thường chuẩn hóa nhưng hãy giữ giá trị gốc.
- ID toàn số 0 là giá trị invalid theo W3C Trace Context.
- Không cắt bớt ID, bỏ ký tự giữa hoặc nối thêm traceparent flags.
- Một request ID UUID có dấu gạch ngang không tự là trace ID hợp lệ theo định dạng này.

Ví dụ hợp lệ theo hình thức:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
span_id  = 00f067aa0ba902b7
```

Ví dụ sai khi đưa vào ô trace ID:
- `00-4bf92f...-00f067...-01` — toàn bộ traceparent.
- `00f067aa0ba902b7` — span ID, không phải trace ID.
- `req-8a7...` — request ID nội bộ chưa có mapping.
- `00000000000000000000000000000000` — trace ID all-zero invalid.

Một số hệ thống legacy có định dạng ID khác; khi đó tuân theo contract của instrumentation/backend, không ép mọi ID phải theo W3C nếu hệ thống không sử dụng chuẩn đó. Nhưng với OpenTelemetry/Tempo phổ biến, kiểm tra length và hex là bước xác minh hữu ích.

## 10. Mở trace trực tiếp bằng Trace ID trong Tempo

Khi đã có trace ID:
1. Mở **Explore** hoặc trace view được cấu hình.
2. Chọn **Tempo datasource** đúng môi trường/tenant.
3. Dùng chức năng **trace lookup/by ID** hoặc ô nhập Trace ID mà phiên bản cung cấp.
4. Dán trace ID đã xác thực, không dán span ID hay toàn bộ traceparent.
5. Mở kết quả và kiểm tra trace ID trên trang chi tiết có trùng chính xác không.
6. Xác nhận service names, timestamps và spans phù hợp log nguồn.

**Tra cứu theo ID khác TraceQL search.** Tra cứu trực tiếp yêu cầu một trace ID cụ thể; TraceQL tìm các traces/spans theo thuộc tính như service, duration, status hoặc span name. Nếu đã có ID từ log, bắt đầu bằng direct lookup thường rõ ràng hơn.

Một số phiên bản UI có thể đặt thao tác lookup trong datasource query editor hoặc trace view. Tên nút/menu thay đổi; dùng thao tác **Search/Find trace by ID** được cung cấp bởi phiên bản hiện tại.

## 11. TraceQL dùng để tìm kiếm theo thuộc tính, không thay thế ID lookup

Nếu không có trace ID, hoặc muốn tìm các trace tương tự, TraceQL có thể tìm theo resource/span attributes.

Ví dụ tìm traces checkout có duration lớn hơn 500 ms:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Tìm server spans của route checkout nếu instrumentation có attributes tương ứng:

```traceql
{ resource.service.name = "checkout" && kind = server && span.http.route = "/checkout" }
```

Tìm spans có status error nếu datasource/version hỗ trợ cú pháp tương ứng:

```traceql
{ status = error }
```

TraceQL tìm theo **nội dung trace đã lưu và thuộc tính có sẵn**. Nó không tự biến request ID thành trace ID, và không bảo đảm trả tất cả traces nếu time range, retention, sampling hoặc search limits hạn chế kết quả.

### 11.1. Khi nào dùng cách nào?

| Tình huống | Cách phù hợp |
| --- | --- |
| Log đã có trace ID hợp lệ | Direct trace lookup theo ID |
| Log chỉ có span ID nhưng biết trace ID từ context khác | Lấy trace ID qua log/parent context hoặc mapping |
| Chưa có ID, muốn tìm trace checkout chậm | TraceQL theo service/duration |
| Muốn tìm traces lỗi trong incident window | TraceQL theo status/service và time range |
| Muốn tìm mọi log entries cùng trace | LogQL theo trace ID |
| Muốn xem tất cả spans của một trace | Mở trace theo ID trong Tempo |

## 12. Tạo liên kết từ log field sang Tempo bằng derived fields

Để người trực ca không phải copy/paste ID, Grafana Loki datasource có thể hỗ trợ **Derived fields**. Một derived field trích giá trị từ log line bằng regex và hiển thị liên kết để mở nguồn khác, chẳng hạn Tempo.

Tên và vị trí UI phụ thuộc phiên bản Grafana; thường tìm trong cấu hình **Loki data source → Derived fields** hoặc khu vực tương đương.

Quy trình khái quát:
1. Mở Loki datasource đang dùng cho logs cần correlation.
2. Tìm phần **Derived fields**.
3. Đặt tên field dễ hiểu, ví dụ `TraceID`.
4. Cấu hình matcher/regex để bắt đúng trace ID từ log line.
5. Chọn **Internal link** nếu Grafana hỗ trợ link trực tiếp sang datasource khác.
6. Chọn Tempo datasource tương ứng.
7. Kiểm tra cách Grafana truyền giá trị trích xuất sang trace lookup; dùng UI-generated link/query.
8. Lưu cấu hình theo quyền và kiểm tra một log line có trace ID thật.
9. Mở Logs panel/Explore, nhấp field/link và xác minh trace mở đúng.

Ví dụ regex minh họa cho JSON line:

```regex
"trace_id"[[:space:]]*:[[:space:]]*"([0-9a-fA-F]{32})"
```

Regex này dùng **capture group 1** để lấy 32 ký tự hex. Nó chỉ phù hợp nếu JSON key thực sự là `trace_id`, giá trị là W3C-format ID và log line không bị escape/serialize theo dạng khác. Regex phải được thử trên log lines thực tế.

Với logfmt:

```regex
trace_id=([0-9a-fA-F]{32})
```

Nếu field nằm trong structured metadata hoặc parser output thay vì raw line, cách cấu hình derived field có thể khác. Hãy kiểm tra cơ chế của Grafana/Loki version đang dùng.

## 13. Internal link và external link: chọn đích phù hợp

**Internal link** thường phù hợp khi đích là datasource Tempo đã được cấu hình trong cùng Grafana:
- Grafana biết datasource đích.
- Người dùng được điều hướng trong cùng môi trường.
- Có thể giữ context và áp dụng quyền Grafana/datasource.
- Ít phải tự quản lý frontend URL.

**External link** có thể dùng khi trace viewer nằm ở hệ thống khác, nhưng cần:
- URL đích đã được tổ chức xác nhận.
- Trace ID được encode/đặt vào đúng parameter.
- HTTPS, authentication và tenant được xử lý đúng.
- Không đưa token/secret vào URL.
- Không hard-code URL nội bộ theo môi trường nếu dashboard được provision cho nhiều môi trường.

Không tự chế một URL Tempo chỉ vì biết trace ID. Frontend routes và query parameter có thể đổi giữa phiên bản. Ưu tiên chọn **Tempo datasource/internal link** trong UI và dùng link được Grafana tạo ra.

### 13.1. Link cần truyền đúng giá trị

Một liên kết đúng phải truyền **giá trị trace ID được capture**, không phải:
- Toàn bộ JSON log line.
- Span ID.
- Traceparent đầy đủ.
- Một dashboard variable đang là `All`.
- Chuỗi regex thay vì giá trị thực.

Sau khi nhấp, kiểm tra trace ID trên trang Tempo. Một link mở được một trace khác vẫn là lỗi correlation.

## 14. Data links từ Logs panel và field links trong Table

Ngoài derived fields của Loki datasource, dashboard có thể dùng **data links/field links** trong visualization:
- Logs panel có thể hiển thị extracted fields và link theo field nếu phiên bản hỗ trợ.
- Table panel có thể có cột `trace_id`, gắn data link cho từng giá trị.
- Một link có thể giữ `service`, `environment`, `region` và time range khi mở dashboard điều tra.

Khi tạo link:
1. Chọn field `trace_id`, không chọn toàn bộ log message.
2. Dùng giá trị raw của field, không dùng display text đã format.
3. Chọn datasource Tempo hoặc dashboard trace lookup phù hợp.
4. Giữ các biến service/environment nếu đích có dùng.
5. Kiểm tra single-value, multi-value và giá trị null.
6. Thử nhấp ở một dòng log và xác nhận trace ID đích.

Data links ở panel và derived fields ở datasource có thể là hai cơ chế khác nhau. Không tạo cả hai cùng lúc nếu chúng mở hai đích khác nhau, khiến người dùng không biết link nào là nguồn chuẩn.

## 15. Giữ service, environment và thời gian khi correlation

Trace ID thường đủ để xác định trace trong backend, nhưng context bổ sung giúp xác minh kết quả:
- Service tạo log.
- Environment/tenant.
- Region/cluster.
- Timestamp của log.
- Trace ID và span ID.
- Level/status/error message.

Một dashboard có variables `service`, `environment`, `region` có thể dùng cùng ý nghĩa trên Loki và Tempo, nhưng label names ở hai nguồn có thể khác nhau. Kiểm tra mapping, không giả định Prometheus, Loki và Tempo có chung schema.

**Time picker** quan trọng với LogQL và TraceQL search theo thời gian. Direct lookup bằng trace ID thường không cần tìm theo cùng cách time range như TraceQL, nhưng backend vẫn có retention, tenant và query constraints. Khi ID lookup trả kết quả, đối chiếu timestamps trong trace với timestamp log; xét timezone và ingest lag.

## 16. Vì sao log có trace ID nhưng Tempo không tìm thấy trace?

Một ID hợp lệ trong log có thể không dẫn đến trace vì:

| Nguyên nhân | Dấu hiệu | Cách kiểm tra |
| --- | --- | --- |
| **Sai ID field** | Copy nhầm span ID/request ID | Kiểm tra schema và định dạng ID |
| **Trace context không propagate** | Service con có trace mới hoặc không có spans liên quan | Xem instrumentation/middleware và headers |
| **Sampling** | Trace không được chọn lưu | Xem sampling policy và SDK/collector |
| **Export failure** | Spans không tới collector/backend | Kiểm tra exporter/collector errors và queue |
| **Ingestion delay** | Log đến trước trace hoặc ngược lại | Kiểm tra pipeline lag và thử lại sau |
| **Wrong Tempo datasource/tenant** | Trace có thể nằm ở môi trường khác | Kiểm tra datasource/tenant mapping |
| **Retention expired** | Trace đã bị xóa theo retention | Xem retention policy |
| **Malformed ID** | ID sai length/hex hoặc bị cắt | Kiểm tra raw log field |
| **Clock/time scope** | TraceQL search theo time range sai | Mở rộng time range; direct ID lookup riêng |
| **Permissions** | User không có quyền đọc tenant/datasource | Kiểm tra RBAC và datasource access |
| **Partial export** | Chỉ một số spans được gửi | Xem trace structure và collector telemetry |

Không kết luận ngay log sai hoặc Tempo lỗi. Tách các bước: **ID hợp lệ → đúng datasource/tenant → trace được ingest → retention còn → user có quyền**.

## 17. Sampling và trace ID: sự khác biệt giữa “đã tạo” và “đã lưu”

Ứng dụng có thể tạo trace context và ghi trace ID vào log ngay khi request bắt đầu. Sau đó:
- SDK head sampler có thể quyết định không record/export spans.
- Collector hoặc tail sampler có thể drop trace theo policy.
- Exporter có thể lỗi hoặc batch chưa được gửi.
- Tempo có thể ingest chậm hoặc từ chối dữ liệu.
- Trace có thể hết retention trước khi người trực mở lại.

Vì thế, **trace ID là correlation identifier, không phải bằng chứng trace payload đã tồn tại**.

Nếu cần giữ traces lỗi/chậm, tổ chức có thể cấu hình sampling policy phù hợp, nhưng cần xem xét chi phí, privacy và khả năng giữ toàn bộ trace. Không khuyến nghị bật 100% sampling chỉ để làm link luôn mở được nếu chưa đánh giá tải và dữ liệu.

## 18. Context propagation: trace có liền mạch qua các service không?

Để cùng một trace ID xuất hiện qua nhiều services:
1. Service nguồn tạo/nhận trace context.
2. Instrumentation inject context vào HTTP headers/message metadata.
3. Service đích extract context.
4. Span mới được tạo với đúng parent context hoặc link.
5. Logs ghi trace ID từ active span context.
6. Export pipeline gửi spans tới Tempo.

Với HTTP, W3C traceparent thường được dùng. Với messaging, context có thể được inject vào message headers/attributes. Proxy/gateway có thể loại header hoặc tạo context mới; service không instrument có thể làm đứt trace.

Kiểm tra:
- Header có được gửi qua boundary?
- Middleware có extract context trước khi tạo span?
- Có custom code ghi trace ID từ context đang hoạt động không?
- Async tasks có giữ context đúng không?
- Retry có tạo child/linked spans hay trace mới theo chủ ý?
- Log được phát **bên trong active span context** hay sau khi context đã kết thúc?

Một trace ID bị thay đổi giữa các service có thể là dấu hiệu propagation đứt, nhưng cũng có thể là hai workflow/trace độc lập được liên kết bằng span link. Xem trace structure và instrumentation trước khi kết luận.

## 19. Timestamp, timezone và ingest lag khi đối chiếu log với trace

Log line và trace spans có thể đến hai backend với tốc độ khác nhau:
- Ứng dụng ghi log tại event time.
- Collector batch log rồi gửi Loki.
- Traces được batch/export riêng tới Tempo.
- Backend ingest và index theo lịch riêng.
- Grafana hiển thị thời gian theo timezone đã chọn.

Khi click từ log sang trace:
- Xác nhận trace có span timestamp quanh thời điểm log.
- Kiểm tra service/operation/attributes có phù hợp.
- Nếu trace có vẻ sớm/muộn, xem clock skew giữa hosts.
- Mở rộng cửa sổ tìm kiếm nếu đang dùng TraceQL search.
- Không thay trace ID để “tìm kết quả gần nhất”; ID phải khớp chính xác.

Timestamp gần nhau hỗ trợ correlation, nhưng **trace ID trùng khớp** mới là định danh trực tiếp. Hai events cùng lúc không tự chứng minh thuộc cùng request.

## 20. Correlation với Prometheus: từ spike metric tới log và trace

Một luồng điều tra có thể bắt đầu từ:
- Prometheus: 5xx rate tăng.
- Grafana Alert list: rule `checkout_5xx_high` đang Firing.
- Loki: log `payment provider timeout` chứa trace ID.
- Tempo: trace tương ứng có payment client span kéo dài.

Ví dụ PromQL 5xx rate:

```promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
```

LogQL tìm timeout log entries:

```logql
{service_name="checkout", environment="prod", region="ap"}
  |= "payment provider timeout"
```

Sau khi tìm log có trace ID, mở Tempo theo ID. Trong trace:
- Kiểm tra payment client span duration/status.
- Xem server/dependency spans nếu có.
- Đối chiếu timestamps với metric spike.
- Xem retries và DB spans.

Metrics cho biết **mức độ/tần suất trên tập quan sát**, logs cho biết **sự kiện được ghi**, traces cho biết **đường đi của một request mẫu**. Không thay thế lẫn nhau.

## 21. Bảo mật và quyền truy cập của link correlation

Trace ID thường không phải secret xác thực, nhưng link từ log sang trace có thể mở dữ liệu vận hành nhạy cảm:
- Request attributes, route, tenant, user context.
- SQL/database metadata.
- Error messages và internal service topology.
- Events có thể chứa payload hoặc thông tin cá nhân nếu instrumentation không redact.

Thực hành:
1. Áp dụng RBAC cho Loki và Tempo datasource/tenant.
2. Chỉ cấp quyền trace details theo vai trò.
3. Redact PII/secrets trong logs và span attributes trước ingest.
4. Không đưa access token hoặc credential vào data link URL.
5. Không dùng trace ID làm cơ chế authorization.
6. Kiểm tra quyền khi link mở qua internal datasource; link thành công không có nghĩa user được phép đọc mọi trace.
7. Không gửi link trace production ra ngoài tổ chức nếu chưa được phép.
8. Với multi-tenant, bảo đảm log và trace cùng tenant hoặc mapping có kiểm soát.

Dashboard variables và hidden fields **không phải ranh giới bảo mật**. Backend permissions phải thực thi độc lập.

## 22. Case study: link từ log mở nhầm hoặc không mở được trace

Một incident giả định: dashboard checkout production có log lỗi:

```json
{
  "service_name": "checkout",
  "environment": "prod",
  "message": "payment provider timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
```

Người trực nhấp link `TraceID`, nhưng Tempo báo không tìm thấy trace.

### 22.1. Các khả năng

1. Regex derived field lấy nhầm `span_id` thay vì `trace_id`.
2. Link gửi cả `traceparent` hoặc giá trị đã bị cắt.
3. Link dùng Tempo staging trong khi log thuộc production.
4. Trace chưa được sample/record/export hoặc collector drop.
5. Trace đã hết retention.
6. User có quyền đọc Loki nhưng không có quyền đọc Tempo tenant.
7. Link dùng sai parameter/URL theo phiên bản Grafana.

### 22.2. Quy trình sửa

1. Mở raw log và copy giá trị `trace_id`.
2. Xác minh ID có 32 ký tự hex, không phải span ID 16 ký tự.
3. Chạy LogQL selector theo checkout/prod, parse JSON và xác nhận field.
4. Dùng direct trace lookup trong đúng Tempo production datasource.
5. Nếu không tìm thấy, kiểm tra tenant, retention, sampling và exporter/collector health.
6. Nếu direct lookup thành công nhưng link thất bại, sửa derived field/data link để trỏ đúng datasource và capture group.
7. Nhấp lại link trên một log entry khác có trace ID thật.
8. Xác minh trace ID ở trang đích trùng ID nguồn.
9. Ghi lại giới hạn: trace có thể không được lưu dù ID đã được tạo/log.

**Bài học:** phân biệt lỗi **trích ID**, lỗi **định tuyến link** và lỗi **trace availability**. Ba nhóm có cách kiểm tra khác nhau.

## 23. Bài thực hành: tạo liên kết từ log sang Tempo

Thực hiện trên Grafana sandbox hoặc dashboard bản sao có quyền sửa. Dùng log/trace mẫu không chứa dữ liệu nhạy cảm.

### Bước 1 — Chọn datasource

Chọn Loki datasource và Tempo datasource cùng môi trường thử nghiệm. Ghi lại datasource name/UID, tenant và quyền đọc.

### Bước 2 — Khám phá log schema

Trong Explore Loki, chạy selector service/environment. Mở một log line và xác định:
- Field trace ID.
- Field span ID.
- Request ID nếu có.
- Timestamp, service, environment.
- Log format: JSON, logfmt hay plain text.

### Bước 3 — Trích trace ID

Với JSON, chạy:

```logql
{service_name="checkout", environment="prod"}
  | json
  | trace_id != ""
```

Nếu parser syntax/field filter khác theo phiên bản, dùng query editor để kiểm tra. Copy một ID thực và xác thực định dạng.

### Bước 4 — Mở direct trace lookup

Mở Tempo Explore, nhập trace ID. Xác nhận trace tồn tại và service spans có liên quan. Ghi root span, trace timestamps và một child span quan trọng.

### Bước 5 — Cấu hình derived field

Trong Loki datasource settings, thêm derived field `TraceID`. Dùng regex phù hợp log format để capture đúng trace ID. Chọn internal link sang Tempo datasource nếu UI hỗ trợ. Lưu theo quyền được cấp.

### Bước 6 — Kiểm tra link

Mở lại Logs panel, tìm log line mẫu và nhấp field link. So trace ID ở trang Tempo với raw log. Thử thêm một trace khác và một log không có ID để xác nhận link không tạo đích sai.

### Bước 7 — Kiểm tra span ID

Nếu log có `span_id`, không gán nó vào link trace lookup. Giữ field riêng để điều tra span cụ thể khi trace viewer hỗ trợ. Giải thích vì sao span ID không thay trace ID.

### Bước 8 — Thử lỗi có kiểm soát

Trong môi trường thực hành, thử:
- Một ID có 16 ký tự hex.
- Một ID sai format.
- Một ID hợp lệ nhưng không có trace lưu.
- Một link sang datasource khác tenant.

Quan sát lỗi khác nhau và ghi nguyên nhân; không tạo trace giả trong production.

### Bước 9 — Correlate với metrics

Mở panel 5xx/RPS cùng time range, service và region. So timestamp của log và trace; kiểm tra metric spike có cùng incident window hay không. Không coi một trace là thống kê toàn traffic.

### Bước 10 — Save và readback

Save dashboard/datasource config theo quyền. Nếu provisioning/Git quản lý datasource hoặc dashboard, cập nhật nguồn đúng quy trình. Reload và thử link lại bằng tài khoản Viewer có quyền.

## 24. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Log có `trace_id` nhưng Tempo không tìm thấy | Sampling, export failure, tenant hoặc retention | Direct lookup đúng datasource; kiểm tra pipeline |
| Link mở trace sai | Regex capture sai hoặc truyền span ID | So giá trị capture với raw log |
| Link gửi cả `traceparent` | Regex bắt toàn header | Capture riêng đoạn thứ hai 32 hex |
| Trace ID có 16 ký tự | Đó có thể là span ID | Kiểm tra field name và W3C format |
| LogQL không lọc được trace ID | Field chưa parse hoặc schema khác | Chạy selector thô, `| json`/`| logfmt` |
| Query trace ID quá chậm | Selector service/time quá rộng, parser nhiều streams | Lọc service/environment trước, time range hẹp |
| Link không xuất hiện trên Logs panel | Derived field regex không match hoặc UI/plugin không hỗ trợ | Kiểm tra regex trên raw lines và datasource settings |
| Link mở sai môi trường | Tempo datasource UID/tenant sai | Đối chiếu Loki/Tempo environment mapping |
| Trace có ít spans hơn dự kiến | Instrumentation/propagation/sampling/collector | Kiểm tra context và exporter |
| Chỉ service đầu có trace ID | Header không propagate qua boundary | Kiểm tra inject/extract middleware |
| Direct ID lookup được nhưng TraceQL không thấy | Search time range/filters/retention khác | Bỏ filter, mở rộng time range, dùng ID lookup |
| TraceQL có kết quả nhưng ID lookup link lỗi | Link parameter hoặc capture sai | Dùng direct lookup và sửa internal link |
| Log và trace timestamps lệch | Timezone, ingest lag hoặc clock skew | So UTC/offset và host clocks |
| Viewer xem log nhưng không mở trace | RBAC/tenant permissions | Kiểm tra quyền Tempo datasource |
| Một ID xuất hiện ở nhiều log lines | Nhiều events/spans trong cùng trace | Đây có thể là bình thường; không deduplicate mất evidence |
| Không có log line trace ID | Logging không inject context hoặc field khác tên | Kiểm tra active span context và log instrumentation |

## 25. Checklist trước khi đưa trace link vào dashboard

- [ ] Tôi xác định field nào là **trace ID**, field nào là **span ID/request ID**.
- [ ] Tôi biết W3C traceparent gồm version, trace ID, parent span ID và flags.
- [ ] Tôi chỉ trích đúng trace ID, không dùng toàn bộ traceparent.
- [ ] Tôi xác thực ID theo định dạng instrumentation đang dùng.
- [ ] Trace ID không bị đưa thành high-cardinality Loki stream label.
- [ ] Tôi chọn đúng Loki datasource, Tempo datasource và tenant.
- [ ] Query LogQL lọc đúng service/environment/time trước khi parse.
- [ ] JSON/logfmt parser thực sự trích xuất đúng field.
- [ ] Derived field regex capture đúng nhóm ID trên log lines thật.
- [ ] Link dùng **Internal link/Tempo datasource** nếu được hỗ trợ và không tự ghép URL chưa xác minh.
- [ ] Direct trace lookup mở đúng ID và service spans.
- [ ] Tôi phân biệt direct ID lookup với TraceQL attribute search.
- [ ] Tôi hiểu sampled flag không bảo đảm trace đã được lưu.
- [ ] Tôi kiểm tra propagation, exporter, collector, retention và ingest lag khi trace không tồn tại.
- [ ] Link giữ đúng environment/tenant và quyền truy cập.
- [ ] Không đưa secrets/PII vào URL, logs hoặc span attributes.
- [ ] Metrics, logs và traces được đối chiếu cùng service, environment, region và time window.
- [ ] Dashboard/datasource provisioning được lưu và readback sau thay đổi.

## 26. Câu hỏi tự đánh giá và đáp án định hướng

**Câu hỏi 1 — định danh:** Trace ID và span ID khác nhau thế nào? Một trace có thể có bao nhiêu span IDs?

**Câu hỏi 2 — traceparent:** Với `00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01`, đoạn nào là trace ID, đoạn nào là span ID? Có gửi toàn chuỗi vào Tempo Trace ID lookup không?

**Câu hỏi 3 — Loki schema:** Vì sao query `{trace_id="..."}` có thể không tìm được log nếu trace ID nằm trong JSON body thay vì stream labels?

**Câu hỏi 4 — cardinality:** Vì sao không nên biến trace ID thành indexed stream label của Loki? Cách lưu nào phù hợp hơn?

**Câu hỏi 5 — link:** Derived field cần capture giá trị nào để mở Tempo? Vì sao internal link tới datasource thường dễ quản trị hơn hard-coded frontend URL?

**Câu hỏi 6 — lookup vs search:** Khi đã có trace ID, dùng direct lookup hay TraceQL? TraceQL phù hợp cho câu hỏi nào?

**Câu hỏi 7 — không tìm thấy trace:** Log có ID hợp lệ và trace flags sampled, nhưng Tempo không trả trace. Nêu ít nhất bốn nguyên nhân khác nhau.

**Câu hỏi 8 — correlation:** Hai logs cùng timestamp nhưng có trace ID khác nhau. Có thể coi chúng thuộc cùng request không? Cần evidence nào?

### 26.1. Đáp án định hướng

1. Trace ID nhận diện toàn trace; span ID nhận diện một span cụ thể. Một trace thường có nhiều span IDs nhưng chung trace ID.
2. Trace ID là `4bf92f3577b34da6a3ce929d0e0e4736`; span ID là `00f067aa0ba902b7`. Không gửi toàn `traceparent`; chỉ gửi trace ID.
3. Stream selector chỉ match labels đã index. JSON body phải được parse (`| json`) hoặc query bằng cơ chế structured metadata phù hợp trước khi filter field.
4. Trace ID gần như duy nhất mỗi request, làm cardinality/stream count tăng mạnh. Lưu trong JSON/logfmt line hoặc structured metadata.
5. Capture đúng 32-hex trace ID, không capture span ID hay toàn header. Internal link dùng datasource Grafana đã cấu hình, giảm hard-code URL và giữ điều hướng/quyền theo cấu hình.
6. Direct lookup dùng khi đã có ID cụ thể; TraceQL dùng tìm traces/spans theo service, duration, status hoặc attributes.
7. Sampling/drop policy, exporter failure, collector loss, ingest delay, wrong tenant/datasource, retention expiry, permission hoặc ID bị trích sai.
8. Không. Timestamp gần nhau chỉ là bằng chứng thời gian; cần trace ID, request ID mapping, parent/child context hoặc span links để xác nhận quan hệ.

**Ghi nhớ:** **trace ID là chìa khóa liên kết, nhưng chỉ mở được trace khi ID được trích đúng, context được propagate, trace được ingest/lưu và người dùng có quyền đọc**. Hãy bắt đầu từ log schema và Loki selector, xác thực ID, dùng derived field/internal link sang Tempo, rồi kiểm tra trace ID ở trang đích. Khi không tìm thấy trace, tách lỗi ID, link, tenant, sampling và pipeline thay vì kết luận vội.

