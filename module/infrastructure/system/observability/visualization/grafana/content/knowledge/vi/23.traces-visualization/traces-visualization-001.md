# Chọn nguồn tracing và tra cứu bằng trace ID

## 1. Tình huống: tìm đúng trace của một request lỗi

Dịch vụ `checkout` nhận một request thanh toán. Request đi qua các thành phần:

1. API gateway nhận HTTP request.
2. Checkout service xác thực giỏ hàng.
3. Checkout gọi payment service.
4. Payment service truy vấn database và gọi một nhà cung cấp bên ngoài.
5. Kết quả quay lại checkout rồi trả response cho client.

Metrics Prometheus cho thấy p95 latency tăng và HTTP 5xx xuất hiện. Logs Loki có dòng `upstream timeout` cùng một giá trị `trace_id`. Người trực cần mở trace tương ứng để xem service nào chậm, span nào lỗi và thời gian được tiêu tốn ở đâu.

Việc điều tra chỉ hiệu quả khi trả lời được ba câu hỏi:

- **Trace được lưu ở backend nào?** Tempo, Jaeger, Zipkin hay một tracing backend tương thích?
- **Grafana đang kết nối đúng backend và đúng môi trường không?** Một trace ID có thể tồn tại ở staging nhưng người dùng đang truy vấn production, hoặc ngược lại.
- **Giá trị đang có thực sự là trace ID?** Nó có thể là span ID, request ID, correlation ID hoặc một chuỗi bị cắt trong log.

Bài thuộc chương **Hiển thị trace** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; người học sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt trace, span, trace ID, span ID và request/correlation ID.
2. Chọn đúng Grafana data source theo tracing backend đang lưu dữ liệu.
3. Phân biệt **OTLP ingestion endpoint** với **query URL** mà Grafana dùng để đọc trace.
4. Kiểm tra kết nối, authentication, tenant, TLS và phạm vi truy cập của data source.
5. Tra cứu một trace bằng ID trong Grafana Explore.
6. Tìm traces bằng Search builder hoặc TraceQL khi chưa biết ID.
7. Đọc trace waterfall, root span, child spans, duration, attributes và status.
8. Nhận biết time range, retention, sampling và trace context propagation ảnh hưởng kết quả ra sao.
9. Liên kết Loki logs, Prometheus exemplars/metrics và Tempo traces.
10. Xử lý lỗi Trace not found, No data, ID không hợp lệ, timeout và khác biệt giữa các backend.

> **Nguyên tắc:** Trace ID là chìa khóa để truy xuất một trace trong đúng backend/tenant. Grafana không tự tạo trace từ ID, và một trace ID hợp lệ không đảm bảo trace còn được lưu, đã ingest đầy đủ hoặc người dùng có quyền đọc.

## 2. Trace và span: hiểu đúng đối tượng trước khi tra cứu

**Trace** biểu diễn hành trình của một request hoặc một đơn vị công việc qua một hay nhiều thành phần. **Span** biểu diễn một thao tác trong hành trình đó, chẳng hạn nhận HTTP request, gọi database hoặc gọi service khác.

Một trace thường có:

- **Root span:** thao tác gốc đại diện request ở service đầu vào.
- **Child spans:** thao tác con, có quan hệ cha/con với span khác.
- **Span attributes:** thông tin như service, operation, HTTP method/status, database system hoặc deployment version.
- **Events:** sự kiện xảy ra trong một span, nếu instrumentation ghi nhận.
- **Links:** liên kết tới span context khác khi quan hệ không thể mô hình hóa đơn giản bằng parent/child.

### 2.1. Trace ID và Span ID khác nhau

| Định danh | Phạm vi | Dùng để làm gì? |
| --- | --- | --- |
| **Trace ID** | Toàn bộ trace | Tìm tất cả spans thuộc cùng một trace |
| **Span ID** | Một span cụ thể | Xác định một thao tác trong trace |
| **Parent Span ID** | Quan hệ cha của span | Tái dựng cấu trúc gọi |
| **Request ID** | Theo quy ước ứng dụng/gateway | Định danh request ở một hệ thống |
| **Correlation ID** | Theo quy ước tích hợp | Liên kết các sự kiện giữa hệ thống |

Một trace có thể gồm hàng chục hoặc hàng trăm spans nhưng chỉ có **một trace ID chung**. Mỗi span có **span ID riêng**. Nếu nhập span ID vào trường Trace ID, truy vấn thường không trả về trace mong muốn.

Request ID hoặc correlation ID cũng không tự động là trace ID. Chỉ dùng chúng để tra trace khi hệ thống đã quy định mapping rõ ràng.

### 2.2. Hình dung một trace

```mermaid
flowchart TD
    A["Trace ID: T1<br/>Root span: checkout"] --> B["Span: validate cart"]
    A --> C["Span: call payment"]
    C --> D["Span: payment database"]
    C --> E["Span: external provider"]
    A --> F["Span: build response"]
```

Trong ví dụ, mọi spans thuộc cùng trace đều mang Trace ID T1. Mỗi span có Span ID riêng; các quan hệ cha/con cho biết thao tác nào gọi thao tác nào.

### 2.3. Trace ID không phải một bản ghi log

Trace ID là định danh, không chứa message, stack trace hay dữ liệu latency đầy đủ. Khi mở trace, backend trả về các spans đã lưu có liên quan. Nếu một service không propagate context hoặc không ghi span, trace có thể thiếu một đoạn dù Trace ID vẫn giống nhau ở những spans còn lại.

## 3. Định dạng trace ID và W3C Trace Context

Với OpenTelemetry, Trace ID được biểu diễn ở dạng hex gồm **32 ký tự**, tương ứng 16 bytes; Span ID có **16 ký tự hex**, tương ứng 8 bytes. W3C Trace Context truyền context qua header `traceparent`.

Ví dụ:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Cấu trúc phiên bản phổ biến `00`:

| Thành phần | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| Version | `00` | Phiên bản Trace Context |
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` | 32 ký tự hex |
| Parent ID | `00f067aa0ba902b7` | Span ID của caller |
| Trace flags | `01` | Cờ sampled trong ví dụ |

**Không dán toàn bộ header `traceparent` vào trường Trace ID.** Chỉ lấy phần trace ID giữa version và parent ID.

### 3.1. Kiểm tra một ID trước khi truy vấn

Với trace ID theo OpenTelemetry/W3C, có thể kiểm tra hình thức:

- Độ dài 32 ký tự.
- Chỉ chứa ký tự hex `0–9` và `a–f` (giá trị viết hoa có thể được chuẩn hóa tùy nguồn).
- Không phải toàn bộ 32 ký tự `0`.
- Không có dấu cách, tiền tố `0x` hoặc dấu phân cách.

Regex kiểm tra hình thức:

```regex
^[0-9a-fA-F]{32}$
```

Regex chỉ kiểm tra cấu trúc chuỗi, không xác nhận trace có tồn tại trong backend.
Theo OpenTelemetry, Trace ID toàn số 0 là giá trị không hợp lệ; vì vậy cần kiểm tra cả nội dung ID, không chỉ độ dài và ký tự hex.

### 3.2. Một số backend có thể chấp nhận định dạng khác

Grafana Zipkin query editor hiện hỗ trợ trace IDs dạng **16 hoặc 32 ký tự hex**. Các backend và định dạng legacy có thể có quy ước khác. Do đó:

- Không ép mọi ID thành 32 ký tự nếu backend tài liệu hóa 16 ký tự.
- Không tự thêm số 0 vào đầu ID để “sửa”.
- Không cắt ID dài thành 16 ký tự.
- Xác định backend/SDK đã phát ID trước khi chuẩn hóa.

### 3.3. Sampling flags không chứng minh trace đã được lưu

Trong header `traceparent`, trace flags có thể thể hiện sampled bit. Tuy nhiên việc có sampled flag không đảm bảo backend đã nhận, lưu, giữ đủ thời gian hoặc người dùng có quyền truy vấn. Collector, exporter, gateway và storage vẫn có thể làm mất dữ liệu.

## 4. Chọn tracing backend và Grafana data source

Grafana data source là cấu hình **đường đọc dữ liệu** từ tracing backend. Chọn data source phù hợp với hệ thống đang lưu traces; không chọn theo tên ID hoặc tên service.

### 4.1. So sánh các nguồn thường gặp

| Backend | Grafana data source | Cách tra cứu theo ID | Khi nào chọn |
| --- | --- | --- | --- |
| **Grafana Tempo** | Tempo | TraceQL editor nhập Trace ID trực tiếp; Search builder để tìm theo attributes | Hệ thống lưu traces trong Tempo, cần TraceQL và tích hợp Grafana |
| **Jaeger** | Jaeger | Query type TraceID; Search theo service, operation, tags, duration | Hệ thống có Jaeger query endpoint và muốn giữ backend Jaeger |
| **Zipkin** | Zipkin | Query type TraceID; có selector Service → Span → Trace | Hệ thống lưu traces trong Zipkin |
| **Backend tương thích khác** | Data source/plugin tương ứng | Theo query editor/API của plugin | Chỉ chọn khi plugin hỗ trợ trace view và lookup cần thiết |

Tempo, Jaeger và Zipkin có thể xuất hiện dưới dạng data sources được Grafana hỗ trợ sẵn hoặc plugin theo phiên bản. Trạng thái cài đặt/cập nhật plugin thay đổi theo Grafana release; kiểm tra Connections/Data sources trên instance thực tế.

### 4.2. Ma trận lựa chọn theo nhu cầu

| Nhu cầu | Tiêu chí ưu tiên |
| --- | --- |
| Tracing pipeline mới dùng OpenTelemetry | Chọn backend nhận OTLP và có query path được Grafana hỗ trợ; Tempo là lựa chọn tích hợp tự nhiên trong Grafana |
| Đã có Jaeger vận hành ổn định | Dùng Jaeger data source trỏ đúng query endpoint |
| Đã có Zipkin | Dùng Zipkin data source; xác minh độ dài Trace ID và query API |
| Cần TraceQL | Dùng Tempo data source |
| Cần Service Graph | Kiểm tra datasource/backend hỗ trợ và metrics/service graph được cấu hình |
| Cần trace-to-logs | Chọn nguồn có correlation với Loki/nguồn log và cấu hình cả hai phía |
| Nhiều môi trường/tenant | Tạo datasource tách biệt hoặc cơ chế routing được quản trị rõ ràng |

### 4.3. Không dùng một data source sai backend

Tempo data source không phải một adapter chung để truy vấn mọi Jaeger/Zipkin endpoint. Nếu backend là Jaeger, hãy dùng Jaeger datasource hoặc một gateway tương thích được tài liệu hóa; không chỉ thay URL Tempo thành Jaeger rồi kỳ vọng TraceQL hoạt động.

Tương tự, một data source tên `Tempo-prod` không chứng minh nó trỏ tới production. Hãy xác minh URL, tenant/header, auth và data source UID.

## 5. Phân biệt ingestion endpoint và query endpoint

Đây là lỗi cấu hình thường gặp nhất khi kết nối tracing.

Một pipeline điển hình:

```mermaid
flowchart LR
    A["Ứng dụng<br/>OpenTelemetry SDK"] -->|"OTLP gRPC/HTTP"| B["OpenTelemetry Collector"]
    B -->|"OTLP export"| C["Tempo distributor / receiver"]
    C --> D["Tempo storage / querier"]
    E["Grafana"] -->|"HTTP query API"| D
```

- **OTLP ingestion endpoint:** nơi SDK hoặc Collector gửi spans vào backend. Với OTLP, các cổng thường gặp là 4317 (gRPC) và 4318 (HTTP), tùy triển khai/cấu hình.
- **Tempo query endpoint:** nơi Grafana gửi truy vấn để đọc trace. Với Tempo self-managed, HTTP query URL thường có dạng `http://<TEMPO_HOST>:3200` theo cấu hình mặc định phổ biến.
- **Jaeger query endpoint:** ví dụ `http://<JAEGER_HOST>:16686` trong triển khai mặc định.
- **Zipkin query endpoint:** ví dụ `http://<ZIPKIN_HOST>:9411` trong triển khai mặc định.

Các cổng là giá trị mặc định phổ biến, không phải bắt buộc. Ingress, reverse proxy, service mesh hoặc cấu hình container có thể thay đổi URL/port.

### 5.1. Vì sao Grafana không nên trỏ vào OTLP receiver?

OTLP receiver nhận **dữ liệu trace được gửi vào**, không phải query API để Grafana tìm và đọc trace. Đặt URL data source Tempo thành `http://collector:4318` thường là sai vai trò nếu endpoint đó chỉ nhận OTLP.

Hãy xác định rõ:

- Ứng dụng/Collector gửi traces đi đâu?
- Backend lưu traces ở đâu?
- Grafana query backend qua URL/API nào?

### 5.2. Cloud và self-managed

Grafana Cloud có thể cung cấp Grafana Cloud Traces, một tracing data source đã được cấu hình sẵn dựa trên Tempo. Với Tempo self-managed, cần tự thêm Tempo data source và cấu hình URL, authentication, TLS/network theo môi trường.

Nếu Grafana và Tempo chạy trong Docker/Kubernetes, URL phải dùng hostname/service DNS có thể truy cập **từ phía Grafana server**, không phải hostname chỉ tồn tại trong browser của người dùng.

## 6. Cấu hình Tempo data source trong Grafana

Các bước giao diện có thể thay đổi theo release, nhưng quy trình cơ bản:

1. Đăng nhập bằng tài khoản có quyền quản trị data sources.
2. Mở **Connections → Data sources**.
3. Chọn **Add new data source** và tìm **Tempo**.
4. Đặt Name rõ ràng, ví dụ `Tempo-staging`.
5. Nhập query URL của Tempo, ví dụ `http://tempo:3200` nếu service DNS/port đúng trong mạng nội bộ.
6. Cấu hình authentication, TLS, custom headers hoặc tenant header theo triển khai.
7. Chọn các tính năng tích hợp như Trace to logs, Trace to metrics nếu cần và có backend đích.
8. Chọn **Save & test**.
9. Mở Explore và kiểm tra truy vấn Search/TraceQL.

### 6.1. Authentication và multi-tenancy

Một Tempo cluster có thể dùng tenant header, ví dụ `X-Scope-OrgID` trong môi trường multi-tenant tương thích với kiến trúc triển khai. Không tự thêm header này nếu backend không bật multi-tenancy hoặc yêu cầu tên khác.

Kiểm tra:

- Credential có đúng quyền đọc trace không?
- Tenant ID có đúng với nơi traces được ingest không?
- Reverse proxy có chuyển tiếp header cần thiết không?
- TLS certificate/CA có được Grafana server tin cậy không?
- Token có bị lộ trong dashboard JSON hoặc link chia sẻ không?

### 6.2. Nhiều data sources

Nếu có staging và production, nên đặt tên rõ ràng và quản lý quyền:

| Name | Backend | Environment | Mục tiêu |
| --- | --- | --- | --- |
| `Tempo-staging` | Tempo cluster staging | staging | Kiểm thử |
| `Tempo-prod` | Tempo cluster production | prod | Điều tra production |
| `Jaeger-legacy` | Jaeger query endpoint | legacy | Truy vấn traces cũ |

Không đặt tên mơ hồ như `Tempo 1`, `Tempo 2` nếu người trực dễ chọn nhầm.

### 6.3. Save & test chỉ xác minh một phần

Save & test thường kiểm tra kết nối/config cơ bản, nhưng không chứng minh:

- Traces đang được ingest.
- Trace ID bất kỳ có tồn tại.
- User hiện tại có quyền đọc mọi tenant.
- Trace view có đủ spans.
- TraceQL/Search/streaming đều hoạt động qua proxy.

Sau khi Save & test, vẫn phải tra một trace ID đã biết trong môi trường được phép.

## 7. Chọn Jaeger hoặc Zipkin data source khi backend tương ứng

### 7.1. Jaeger

Nếu tổ chức dùng Jaeger:

1. Connections → Add new connection → Jaeger.
2. Nhập query URL của Jaeger, ví dụ `http://localhost:16686` trong môi trường local tương ứng.
3. Cấu hình auth và các tùy chọn liên quan.
4. Save & test.
5. Mở Explore và chọn Query type **TraceID** hoặc **Search**.

Jaeger Search có thể lọc theo:

- Service Name.
- Operation Name.
- Tags.
- Minimum duration.
- Maximum duration.
- Limit số traces trả về.

TraceID query dùng để truy xuất một trace cụ thể khi đã biết ID.

### 7.2. Zipkin

Nếu tổ chức dùng Zipkin:

1. Connections → Add new connection → Zipkin.
2. Nhập query URL của Zipkin, ví dụ `http://localhost:9411` trong môi trường local tương ứng.
3. Save & test.
4. Mở Explore và chọn Query type **TraceID**.
5. Nhập ID theo định dạng backend hỗ trợ và chạy query.

Zipkin cũng có cascading selector theo **Service → Span → Trace**. Khi chưa có ID, người dùng có thể chọn service, operation/span rồi chọn trace từ danh sách trong time range.

### 7.3. Feature parity không giống nhau

Tempo, Jaeger và Zipkin có query editors, search options, service graph và correlation features khác nhau. Không giả định một cấu hình TraceQL có thể copy sang Jaeger/Zipkin. Ghi rõ data source type, plugin version và tính năng được hỗ trợ trong dashboard/runbook.

## 8. Tra cứu chính xác một trace ID trong Grafana Explore với Tempo

Đây là luồng chính khi người điều tra đã có Trace ID từ logs, metrics exemplar hoặc incident record.

### Bước 1 — Chọn đúng data source

1. Mở **Explore** từ menu Grafana.
2. Chọn data source Tempo đúng môi trường/tenant.
3. Xác minh tên data source; không dùng mặc định nếu dashboard có nhiều backend.

### Bước 2 — Chọn TraceQL editor

Trong query type/editor, chọn tab **TraceQL**.

### Bước 3 — Nhập trace ID

Nhập riêng Trace ID, ví dụ:

```text
4bf92f3577b34da6a3ce929d0e0e4736
```

Không nhập:

- Toàn bộ header `traceparent`.
- Span ID thay cho Trace ID.
- Request ID không có mapping.
- URL Tempo.
- Dấu ngoặc hoặc tiền tố `0x` không được backend yêu cầu.

### Bước 4 — Run query

Chọn **Run query** hoặc phím tắt được editor hỗ trợ (tài liệu Grafana hiện hành mô tả Shift+Enter cho TraceQL editor).

Nếu trace tồn tại và user có quyền, Grafana mở trace view chứa các spans mà backend trả về.

### Bước 5 — Đọc kết quả

Kiểm tra:

- Root span/service.
- Số spans và cấu trúc cha/con.
- Span có duration dài.
- Status/error attributes.
- Operation name và service name.
- Events/links/attributes có liên quan.
- Khoảng bắt đầu/kết thúc so với metrics/logs.

### 8.1. Trace ID query có cần time range không?

Một lookup theo ID khác với Search query theo attributes. Với Tempo, cấu hình **TraceID query** trong Additional settings có tùy chọn dùng time range để thêm giới hạn thời gian vào truy vấn; mặc định theo tài liệu hiện hành là disabled.

Có thể bật khi trace-by-ID lookup gặp vấn đề hiệu năng/timeout và biết khoảng thời gian phù hợp. Tuy nhiên, nếu chọn time range quá hẹp, trace có thể không được tìm thấy dù ID đúng. Khi cần, mở rộng time range hoặc tắt giới hạn theo policy.

### 8.2. Một trace view không nhất thiết đầy đủ

Trace có thể thiếu spans do:

- Một service không instrument.
- Context propagation bị đứt.
- Sampling hoặc tail-sampling policy.
- Collector/exporter lỗi.
- Backend ingest một phần.
- Retention hoặc query limits.
- Service nằm ở tenant/backend khác.

Không kết luận service không được gọi chỉ vì trace view không có span của service đó.

## 9. Tra cứu trace ID trong Jaeger và Zipkin

Không phải backend nào cũng dùng cùng giao diện TraceQL.

### 9.1. Jaeger TraceID query

1. Mở Explore.
2. Chọn Jaeger data source.
3. Chọn Query type **TraceID**.
4. Dán trace ID vào field Trace ID.
5. Chạy query (Shift+Enter theo query editor được tài liệu hiện hành mô tả).

Nếu chưa biết ID, chọn Query type **Search** và dùng Service Name, Operation Name, Tags, Min/Max Duration, Limit.

### 9.2. Zipkin TraceID query

1. Mở Explore.
2. Chọn Zipkin data source.
3. Chọn Query type **TraceID**.
4. Nhập ID vào Trace ID field.
5. Chạy query (Shift+Enter theo editor).

Zipkin query editor hỗ trợ trace IDs 16 hoặc 32 ký tự hex theo tài liệu hiện hành. Nếu chưa có ID, dùng selector Service → Span → Trace để chọn trace trong time range.

### 9.3. Bảng so sánh thao tác

| Bước | Tempo | Jaeger | Zipkin |
| --- | --- | --- | --- |
| Data source | Tempo | Jaeger | Zipkin |
| Query theo ID | TraceQL editor, nhập ID | Query type TraceID | Query type TraceID |
| Search không có ID | Search builder/TraceQL | Search form | Service/Span/Trace selector |
| Query language | TraceQL | Search form/API theo plugin | Search/TraceID theo plugin |
| Định dạng ID | Theo backend/OTel trace ID | Theo backend | 16 hoặc 32 hex theo docs |
| Service graph | Có khi cấu hình cần thiết | Tùy plugin/tính năng | Node graph/feature tùy phiên bản |

## 10. Search builder và TraceQL khi chưa biết trace ID

Nếu người dùng chỉ biết service, operation, duration hoặc attributes, hãy dùng Search thay vì thử đoán ID.

### 10.1. Tempo Search query builder

Trong Explore:

1. Chọn Tempo data source.
2. Chọn Query type **Search**.
3. Chọn một hoặc nhiều filters.
4. Có thể lọc theo Resource service name, Span name, Duration và tags.
5. Chọn time range phù hợp.
6. Run query.
7. Mở trace cần điều tra từ kết quả.

Search builder phù hợp khám phá dữ liệu và học cách tạo query. Nó sinh TraceQL ở phía sau; có thể xem/copy query sang TraceQL editor để tinh chỉnh.

### 10.2. TraceQL editor

TraceQL là ngôn ngữ truy vấn spans/traces của Tempo. Ví dụ lọc spans thuộc checkout có HTTP status từ 500 trở lên (tên attributes cần khớp instrumentation thực tế):

```traceql
{ resource.service.name = "checkout" && span.http.status_code >= 500 }
```

Cú pháp và attributes phụ thuộc TraceQL/backend version và dữ liệu đã ingest. Nếu Search builder trả tên attribute khác, dùng autocomplete hoặc xem span attributes để chọn đúng key.

### 10.3. Tìm trace gần nhất và tính không xác định của Search

Tempo Search có thể trả **N kết quả đầu tiên khớp trong phạm vi time range** theo thứ tự thực thi song song; các lần tìm giống nhau có thể trả kết quả khác nhau do tải hệ thống và độ trễ mạng.

Khi cần kết quả xác định là gần nhất, TraceQL có thể thêm:

```traceql
{ status = error } with (most_recent=true)
```

Đây là ví dụ minh họa cho truy vấn search, không thay thế lookup theo Trace ID. Dùng đúng cú pháp hỗ trợ bởi phiên bản Tempo/Grafana.

### 10.4. Search mặc định theo time range

Search builder của Tempo mặc định thường dùng **last hour** nếu người dùng không chọn khoảng khác. Một trace cũ hơn có thể không xuất hiện dù backend vẫn còn lưu. Chọn time range theo timestamp log/incident trước khi kết luận không có trace.

## 11. Trace ID từ logs Loki sang Tempo

Trong thực tế, trace ID thường được tìm thấy trong log line. Cần cấu hình Loki data source để trích xuất ID và tạo link tới Tempo.

Ví dụ log JSON:

```json
{
  "timestamp": "2026-12-08T06:12:30.123Z",
  "service_name": "checkout",
  "level": "error",
  "message": "payment upstream timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

### 11.1. Derived fields trong Loki

Trong Connections → Data sources → Loki → Additional settings → Derived fields:

- Name: `TraceID`.
- Type: Regex in log line nếu trace ID nằm trong body; hoặc Label nếu ID được lưu thành label/field phù hợp.
- Regex: một capture group lấy đúng trace ID.
- Internal link: bật và chọn Tempo data source.
- Query: `${__value.raw}` để truyền raw value.
- Có thể mở link ở tab mới theo workflow.

Regex mẫu cho JSON field:

```regex
"trace_id"\s*:\s*"([0-9a-fA-F]{32})"
```

Dùng **Show example log message** để xác minh capture group lấy đúng ID, không lấy nhầm dấu ngoặc hoặc một field khác.

### 11.2. Nếu trace ID nằm trong structured metadata/label

Chọn loại extraction phù hợp với nơi lưu ID. Khi chọn Type = Label, regex khớp **tên key/label**, không phải giá trị ID. Không chuyển trace ID thành indexed stream label có cardinality cao chỉ để tạo link; structured metadata hoặc derived field phù hợp hơn theo kiến trúc Loki.

### 11.3. Cả hai phía cần cấu hình cho correlation hai chiều

- **Loki datasource:** Derived fields để từ log mở trace.
- **Tempo datasource:** Trace to logs để từ span mở logs tương ứng, với data source logs, time shifts, tags và filter by trace ID/span ID nếu phù hợp.

Chỉ cấu hình Tempo mà bỏ Loki Derived fields là lỗi thường gặp: trace view có thể mở logs, nhưng log line không có link ngược về trace. Ngược lại, link từ log sang trace không tự tạo liên kết từ span sang logs.

## 12. Trace ID từ Prometheus metrics exemplars

Prometheus metrics có thể cung cấp **exemplars**: điểm tham chiếu tới một quan sát cụ thể, thường chứa trace ID. Điều này tạo đường đi từ metric spike tới trace mẫu.

Ví dụ một exemplar có thể mang:

```text
trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

### 12.1. Cần gì để exemplar link hoạt động?

- Instrumentation/SDK phải phát exemplar theo cấu hình hỗ trợ.
- Prometheus phải lưu/đọc exemplar theo phiên bản/cấu hình.
- Grafana Prometheus data source phải cấu hình exemplar trace ID label.
- Data source đích phải là tracing backend tương ứng (Tempo/Jaeger/Zipkin) và link/query mapping đúng.

### 12.2. Exemplar không phải mọi request

Exemplars là các mẫu tham chiếu, không phải danh sách đầy đủ mọi requests trong metric. Một p95 spike không bảo đảm có exemplar cho request chậm nhất. Nếu không có exemplar, dùng Loki logs hoặc Search builder theo service/time/attributes.

### 12.3. Không nhầm metric label với exemplar

Trace ID thường không nên là Prometheus metric label thông thường vì cardinality cực cao. Exemplar cung cấp cơ chế tham chiếu trace mà không biến mỗi trace thành một time series riêng.

## 13. Đọc trace sau khi tra cứu thành công

Một trace view có thể cung cấp waterfall/timeline các spans. Hãy đọc theo thứ tự:

1. **Root span:** xác định request và service bắt đầu.
2. **Service/operation:** hiểu mỗi span đại diện công việc nào.
3. **Start time và duration:** tìm khoảng kéo dài bất thường.
4. **Parent-child:** xem thao tác nào gọi thao tác nào.
5. **Status/error:** tìm spans báo lỗi.
6. **Attributes:** kiểm tra route, HTTP status, database system, peer service, version.
7. **Events/links:** tìm mốc và liên hệ bổ sung.
8. **Correlations:** mở logs/metrics liên quan khi đã có mapping.

### 13.1. Tổng duration và tổng duration của child spans khác nhau

Root span thường biểu diễn thời gian request tổng thể. Child spans có thể chạy song song, lồng nhau hoặc chỉ chiếm một phần thời gian. Không cộng duration tất cả spans để suy tổng thời gian request vì có thể **đếm trùng khoảng thời gian song song/lồng nhau**.

### 13.2. Tìm critical path

Một child span dài nằm trên đường thực thi request có thể ảnh hưởng latency tổng. Nhưng nếu các spans song song, span có duration dài nhất không nhất thiết là phần duy nhất quyết định thời gian root. Cần xem timeline và quan hệ cha/con.

### 13.3. Span lỗi không luôn là lỗi toàn request

Một span retry thất bại rồi lần sau thành công có thể vẫn xuất hiện error attribute; root span có thể trả thành công. Kiểm tra status ở từng span, root response và logs tương ứng.

### 13.4. Trace thiếu spans

Một trace có thể có khoảng trống do service không instrument, exporter lỗi, sampling hoặc propagation bị đứt. Không suy rằng service không được gọi chỉ vì span không xuất hiện.

## 14. Trace ID và context propagation giữa các services

Để các services ghi spans vào cùng trace, context phải được truyền xuyên suốt request. Với HTTP, W3C Trace Context thường dùng header `traceparent` và có thể có `tracestate`.

### 14.1. Luồng truyền context

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as Checkout
    participant B as Payment
    participant T as Trace Backend
    C->>G: Request
    G->>A: traceparent + request
    A->>B: propagate trace context
    A->>T: Export spans
    B->>T: Export spans
    T-->>G: Stored trace with shared Trace ID
```

Sơ đồ mô tả nguyên lý; export thực tế thường đi qua Collector và có thể bất đồng bộ.

### 14.2. Context propagation bị đứt

Nếu một service không nhận hoặc không chuyển tiếp context:

- Nó có thể tạo trace mới thay vì child span.
- Một request có thể xuất hiện thành nhiều traces riêng.
- Log line có trace ID khác với trace của gateway.
- Tempo trace view không có đầy đủ chuỗi service.

Kiểm tra SDK instrumentation, propagators, middleware, message headers và cấu hình Collector/exporter.

### 14.3. Async jobs và messaging

Với queue/message broker, trace context cần được inject vào message headers/metadata và extract ở consumer. Không giả định trace tự truyền qua Kafka/RabbitMQ/queue chỉ vì HTTP services đã dùng W3C propagation.

### 14.4. Không tạo trace ID mới ở từng hop nếu muốn một trace xuyên suốt

Một service có thể tạo root trace mới nếu không nhận context từ upstream. Khi đó ID thay đổi; đây là dấu hiệu cần kiểm tra propagation, không phải lỗi của Grafana lookup.

## 15. Sampling, retention và tính đầy đủ của trace

### 15.1. Head sampling

Head sampling quyết định có ghi trace ngay từ đầu hay không. Nếu request không được sample, trace có thể không có trong backend dù metrics/logs vẫn tồn tại.

### 15.2. Tail sampling

Tail sampling có thể giữ traces dựa trên thuộc tính/kết quả sau khi quan sát spans, ví dụ ưu tiên errors hoặc latency cao. Cần cấu hình Collector/backend phù hợp và đảm bảo tất cả spans của một trace được xử lý đúng policy.

### 15.3. Retention

Backend có thể xóa traces sau một khoảng thời gian. Trace ID từ incident cũ có thể hợp lệ nhưng dữ liệu đã hết retention. Không dùng time range Grafana để vượt qua retention của storage.

### 15.4. Ingest delay

Traces có thể tới backend chậm hơn logs hoặc metrics. Nếu vừa thấy log ID, trace chưa xuất hiện ngay; đợi pipeline ingest theo quy trình vận hành rồi thử lại, không tự kết luận instrumentation mất dữ liệu.

## 16. TraceID lookup, Search và time range: chọn đúng công cụ

| Tình huống | Cách làm |
| --- | --- |
| Có Trace ID chính xác | TraceID lookup trong Tempo/Jaeger/Zipkin |
| Chỉ có service + thời gian | Search builder hoặc query selector |
| Biết span name/operation | Search theo operation/span name |
| Biết HTTP status/error | Search/TraceQL theo attributes |
| Biết một log event | Loki Derived field mở trace |
| Thấy exemplar trên metric | Click exemplar nếu mapping trace datasource đã cấu hình |
| Muốn tìm nhiều traces lỗi | Search builder/TraceQL với time range hẹp |
| Muốn xem quan hệ service | Service Graph/Node Graph nếu backend hỗ trợ |

Không dùng Search builder với selector quá rộng trên time range dài nếu đã có Trace ID chính xác. Ngược lại, không đoán ID khi chỉ biết service và error; dùng Search để tìm trace phù hợp.

## 17. TraceQL ví dụ phục vụ điều tra

TraceQL tìm traces dựa trên span attributes và quan hệ spans. Tên attributes phụ thuộc instrumentation và conventions.

### 17.1. Tìm spans HTTP 5xx của checkout

```traceql
{ resource.service.name = "checkout" && span.http.status_code >= 500 }
```

Nếu dữ liệu dùng attribute cũ/khác namespace, query phải đổi theo tên thực. Dùng autocomplete và mở một trace mẫu để xem resource/span attributes.

### 17.2. Tìm spans kéo dài

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Đơn vị duration và toán tử cần khớp TraceQL version. Không nhầm duration của span với tổng duration của trace.

### 17.3. Tìm traces có lỗi

```traceql
{ status = error }
```

Kết quả phụ thuộc status được instrumentation/exporter ghi. Một log message có chữ `error` không tự làm span status thành Error.

### 17.4. Search builder hay TraceQL editor?

- Search builder phù hợp thao tác phổ biến bằng form và dropdown.
- TraceQL editor phù hợp query phức tạp, cấu trúc cha/con, aggregation hoặc tính năng Search builder chưa hỗ trợ.
- Trace ID lookup là đường truy cập một trace đã biết; không cần viết một bộ lọc rộng để tìm lại ID đó.

## 18. Cấu hình time range cho TraceID lookup

Một số datasource/backend có thể dùng time parameters cho trace-by-ID query; Tempo Additional settings có lựa chọn **Use time range in query**. Tùy chọn này có thể giảm phạm vi lookup khi backend chậm/timeout.

### 18.1. Khi nên bật

- Trace backend có lượng dữ liệu rất lớn.
- Trace ID có timestamp gần đúng từ log/incident.
- Query by ID có vấn đề hiệu năng và backend hỗ trợ giới hạn time range.
- Chính sách vận hành cần giới hạn query theo cửa sổ sự cố.

### 18.2. Khi cần cẩn trọng

- Người điều tra chỉ có timestamp của log, có thể lệch so với span start/end.
- Trace kéo dài qua nhiều phút/giờ.
- Clock skew hoặc ingest delay.
- Trace ID đúng nhưng khoảng thời gian chọn quá hẹp.

Mở rộng time range, thử một khoảng rộng hơn hoặc tắt time filter theo policy nếu lookup không thấy trace. Đừng kết luận ID sai ngay khi time range không khớp.

## 19. Bảo mật và phân quyền khi truy vấn trace

Trace attributes có thể chứa thông tin nhạy cảm: URL/query parameters, user IDs, email, database statements, tenant identifiers hoặc payload do instrumentation ghi vào.

- Cấp quyền đọc datasource theo tenant/environment.
- Không đặt credential/token trong dashboard variables hoặc link URL.
- Không chia sẻ Trace ID kèm trace details nếu chưa review data classification.
- Bảo vệ Tempo/Jaeger/Zipkin query endpoints bằng auth/network policy.
- Nếu multi-tenant, xác minh tenant header và mapping dashboard variable với policy server.
- Không dùng Trace ID như một bí mật thay cho authentication.
- Giới hạn time range/query limits phù hợp để tránh query scan quá rộng.
- Cấu hình logs/traces correlation sao cho không lộ log data của tenant khác.
- Dashboard viewer không mặc nhiên được quyền đọc mọi trace chỉ vì biết ID.

**Trace ID thường là định danh có thể chia sẻ trong hệ thống**, không phải access token. Nếu backend không kiểm tra quyền, người có ID có thể đọc trace; vì vậy authorization phải nằm ở backend/data source.

## 20. Provisioning và quản lý nhiều tracing data sources

Grafana cho phép cấu hình data sources bằng UI hoặc provisioning file. Với nhiều môi trường, nên quản lý datasource names/UIDs/URLs rõ ràng.

Ví dụ minh họa provisioning:

```yaml
apiVersion: 1
datasources:
  - name: Tempo-staging
    uid: tempo-staging
    type: tempo
    access: proxy
    url: http://tempo-staging:3200
    isDefault: false
  - name: Tempo-prod
    uid: tempo-prod
    type: tempo
    access: proxy
    url: http://tempo-prod:3200
    isDefault: false
```

Đây là cấu hình mẫu tối giản; cần bổ sung auth/TLS/headers/secret references theo môi trường. Không ghi credentials thật vào file ví dụ hoặc Git.

### 20.1. UID và tên

Dashboard query nên tham chiếu đúng datasource UID khi cần cố định nguồn. Tên datasource có thể thay đổi, nhưng UID cần được quản lý nhất quán giữa môi trường nếu dashboard JSON phụ thuộc nó.

### 20.2. Provisioned datasource có thể read-only trong UI

Nếu datasource được provisioning, một số trường có thể bị khóa trong giao diện. Cập nhật source provisioning theo quy trình và chờ reload/restart tương ứng; không cố sửa UI rồi nghĩ cấu hình đã được lưu bền vững.

### 20.3. Kiểm thử sau deploy

- Xác minh URL query endpoint từ mạng của Grafana server.
- Save & test hoặc kiểm tra health theo cơ chế triển khai.
- Chọn trace ID đã biết trong từng môi trường.
- Kiểm tra tenant/header.
- Thử Explore và dashboard links.
- Kiểm tra trace-to-logs/metrics links.
- Xác minh không trỏ nhầm production từ staging.

## 21. Troubleshooting: không tìm thấy trace hoặc trace không đầy đủ

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `Trace not found` | ID sai, trace chưa ingest hoặc hết retention | Kiểm tra raw ID, pipeline và retention |
| ID bị báo empty/invalid | Dán span ID/request ID hoặc chuỗi có prefix | Xác định đúng Trace ID và format |
| Tempo Save & test lỗi | URL/auth/TLS/network sai | Kiểm tra query endpoint từ Grafana server |
| Grafana trỏ vào OTLP port | Nhầm ingest với query endpoint | Dùng Tempo HTTP query URL |
| Explore chọn nhầm datasource | Nhiều môi trường/backend | Chọn datasource đúng tên/UID |
| Search không có kết quả | Time range quá hẹp hoặc filter quá rộng | Mở rộng time range, bỏ bớt filters |
| Search trả kết quả khác nhau | Tempo Search phân tán, trả first N | Dùng điều kiện cụ thể hoặc most_recent khi hỗ trợ |
| TraceID query timeout | Backend scan/query chậm | Cân nhắc time range parameters và kiểm tra storage |
| Trace có root nhưng thiếu child | Context propagation, sampling hoặc ingest lỗi | Kiểm tra spans/services và Collector |
| Trace chia thành nhiều IDs | Context không được propagate | Kiểm tra traceparent/message headers |
| Logs có ID nhưng Tempo không có trace | Sampling, exporter lỗi, retention hoặc tenant khác | Kiểm tra SDK/Collector/export/tenant |
| Tempo trace-to-logs không hiện | Thiếu Loki Derived fields hoặc config Tempo | Kiểm tra cả hai datasource |
| Log link mở sai trace | Regex capture sai hoặc field không đúng | Dùng sample log và kiểm tra raw ID |
| Exemplar không có link | Exemplar label/datasource mapping chưa cấu hình | Kiểm tra Prometheus exemplar settings |
| Trace view duration khác metric | Khác window, sampling hoặc scope | Đối chiếu cùng service/time/route |
| Streaming không hoạt động | Tempo/proxy không hỗ trợ HTTP2/gRPC hoặc stream config tắt | Kiểm tra backend/proxy/version |
| 401 Unauthorized | Credential/token thiếu hoặc sai | Kiểm tra auth config và quyền đọc |
| 403 Forbidden | User/tenant không được phép | Giữ nguyên policy, xin quyền đúng |
| Kết quả từ tenant khác | Header/tenant mapping sai | Kiểm tra datasource headers và backend |
| Trace cũ không tìm thấy | Retention đã xóa dữ liệu | Xác minh retention, không chỉ tăng time range |
| Một số service không có spans | Chưa instrument hoặc exporter chưa cấu hình | Kiểm tra SDK/collector/service |
| Trace ID bị cắt trong log | Field format/line truncation | Sửa logging pipeline, lấy ID từ raw source |
| TraceQL attribute không khớp | Semantic convention khác | Inspect attributes và dùng key thực |
| Jaeger/Zipkin query lỗi với TraceQL | Dùng sai query editor/backend | Chọn TraceID/Search theo datasource |
| Provisioning URL cũ | Dashboard/datasource config chưa cập nhật | Sửa nguồn provisioning và redeploy |

## 22. Bài thực hành A — Chọn và kiểm tra tracing data source

**Mục tiêu:** phân biệt backend, query endpoint và ingest endpoint.

### Bước 1 — Lập bản đồ pipeline

Ghi lại:

- SDK/instrumentation của ứng dụng.
- Collector/exporter (nếu có).
- Backend lưu traces.
- Query endpoint của backend.
- Grafana datasource name/UID.
- Tenant/environment.

Không đoán URL từ tên container; xác minh trong cấu hình triển khai được cấp quyền.

### Bước 2 — Chọn data source phù hợp

Nếu backend là Tempo, chọn Tempo. Nếu backend là Jaeger/Zipkin, chọn data source tương ứng. Ghi rõ các tính năng Search/TraceID/TraceQL có hỗ trợ.

### Bước 3 — Cấu hình và Save & test

Nhập query URL, auth/TLS/tenant cần thiết. Save & test.

### Bước 4 — Xác minh bằng trace đã biết

Dùng trace ID lab đã được cung cấp. Nếu Save & test pass nhưng ID không thấy, ghi riêng trạng thái kết nối và trạng thái dữ liệu.

**Tiêu chí đạt:** giải thích được tại sao URL OTLP receiver khác URL query của Grafana.

## 23. Bài thực hành B — Tra cứu trace ID trực tiếp trong Tempo

**Mục tiêu:** mở đúng một trace từ ID đã biết.

1. Mở Explore.
2. Chọn Tempo data source đúng environment.
3. Chọn TraceQL tab.
4. Dán trace ID lab 32 ký tự hex.
5. Run query.
6. Đọc root span, child spans, service, operation, duration và error status.
7. Thử nhập Span ID vào field Trace ID trong bản test và quan sát sự khác nhau; không sửa dữ liệu.

**Tiêu chí đạt:** tìm được trace đã biết và giải thích Trace ID bao phủ toàn trace còn Span ID chỉ định danh một span.

## 24. Bài thực hành C — Tra cứu ID với Jaeger và Zipkin

**Mục tiêu:** hiểu query editor khác nhau theo backend.

### Jaeger

1. Chọn Jaeger datasource.
2. Query type TraceID, nhập ID được cung cấp.
3. Chạy query.
4. Thử Search theo service, operation, tag và duration.

### Zipkin

1. Chọn Zipkin datasource.
2. Query type TraceID.
3. Nhập ID theo format backend hỗ trợ (16 hoặc 32 hex).
4. Thử selector Service → Span → Trace.

**Tiêu chí đạt:** không dùng cú pháp TraceQL Tempo cho Jaeger/Zipkin và không giả định ID format giống nhau trong mọi backend.

## 25. Bài thực hành D — Tìm trace khi không có ID

**Mục tiêu:** dùng Tempo Search builder/TraceQL.

1. Chọn Tempo datasource và Explore.
2. Query type Search.
3. Lọc Resource service name `checkout`.
4. Thêm duration hoặc HTTP status filter nếu dữ liệu có attributes.
5. Chọn time range có dữ liệu.
6. Run query, mở một trace kết quả.
7. Chọn Copy query to TraceQL editor (nếu UI hỗ trợ) và đọc query được tạo.

Ví dụ query cần điều chỉnh theo attributes thực:

```traceql
{ resource.service.name = "checkout" && span.http.status_code >= 500 }
```

**Tiêu chí đạt:** phân biệt Search theo điều kiện với lookup theo một ID chính xác.

## 26. Bài thực hành E — Từ Loki log mở Tempo trace

**Mục tiêu:** cấu hình Derived fields cho trace ID.

1. Dùng log lab có field `trace_id`.
2. Trong Loki datasource, thêm Derived field TraceID.
3. Dùng Regex in log line với một capture group đúng format.
4. Bật Internal link và chọn Tempo datasource.
5. Dùng `${__value.raw}` làm query value.
6. Dùng Show example log message để kiểm tra.
7. Mở log line, click link và xác minh trace ID được truyền nguyên vẹn.

**Tiêu chí đạt:** link mở đúng trace; biết link không tạo trace và cần kiểm tra retention/permissions.

## 27. Bài thực hành F — Đối chiếu từ Tempo span về Loki logs

**Mục tiêu:** cấu hình chiều ngược lại để điều tra cùng một request.

1. Mở Tempo datasource settings.
2. Chọn Loki datasource đích trong Trace to logs.
3. Map tags như `service.name` sang Loki label tương ứng nếu schema thực cho phép.
4. Thiết lập span start/end time shift phù hợp, ví dụ mở rộng vài giây hai phía.
5. Bật Filter by trace ID nếu log có trace ID.
6. Mở một trace và chọn span → Logs for this span.
7. Xác minh Loki query trả logs đúng service/time/trace ID.

**Tiêu chí đạt:** hiểu vì sao cần cấu hình cả Tempo side và Loki Derived fields side cho correlation hai chiều.

## 28. Bài thực hành G — Xử lý No data và Trace not found

**Mục tiêu:** phân biệt lỗi ID, time range, retention, ingest và permission.

Với một trace ID lab đã biết, kiểm tra theo thứ tự:

1. Kiểm tra độ dài/ký tự ID và xác nhận đó là Trace ID.
2. Kiểm tra datasource/UID và environment.
3. Kiểm tra authentication/tenant.
4. Mở rộng time range cho Search nếu đang dùng Search builder.
5. Với Tempo TraceID query, kiểm tra setting Use time range in query.
6. Xác minh Collector/exporter có gửi spans.
7. Kiểm tra retention và thời điểm trace được tạo.
8. Kiểm tra trace có sampled/partial không.
9. Đối chiếu raw trace ở backend nếu được cấp quyền.
10. Ghi lại lỗi cụ thể, không chỉ ghi “Grafana không tìm thấy”.

**Tiêu chí đạt:** đưa ra được giả thuyết có thể kiểm chứng thay vì kết luận ID sai ngay lập tức.

## 29. Bài thực hành H — Drilldown từ metrics exemplar và hoàn thiện dashboard

**Mục tiêu:** kết nối các tín hiệu observability.

1. Chọn Time series Prometheus có exemplar được cấu hình.
2. Xác minh exemplar chứa trace ID và data source trace đích đúng.
3. Click exemplar để mở trace.
4. Từ trace mở logs qua Tempo Trace to logs.
5. Từ log mở trace qua Loki Derived fields.
6. So time range/service/environment giữa ba nguồn.
7. Ghi lại nơi correlation không hoạt động và nguyên nhân.

Nếu môi trường lab không có exemplars, ghi N/A và dùng trace ID từ log. Không giả lập exemplar bằng cách thêm trace ID thành Prometheus metric label.

**Tiêu chí đạt:** có đường điều tra Prometheus → Tempo → Loki và quay lại trace, với ID và quyền truy cập được xác minh.

## 30. Checklist trước khi phát hành dashboard tra cứu trace

1. **Backend:** traces thực sự được lưu ở Tempo/Jaeger/Zipkin hay nguồn nào?
2. **Datasource:** chọn đúng plugin/data source type?
3. **Query URL:** trỏ tới query API, không phải OTLP receiver?
4. **Ingestion:** SDK/Collector có gửi spans tới backend?
5. **Network:** Grafana server truy cập được backend?
6. **Auth:** credential có quyền đọc?
7. **Tenant:** header/tenant đúng?
8. **TLS:** chứng chỉ và CA hợp lệ?
9. **Environment:** staging/prod không bị nhầm?
10. **ID:** trace ID đúng, không phải span ID/request ID?
11. **Format:** ID đúng quy ước backend (OTel 32 hex; Zipkin docs có 16/32)?
12. **Explore:** chọn đúng datasource và query type?
13. **Time range:** Search time range có chứa trace?
14. **TraceID params:** time range filtering có đang giới hạn lookup?
15. **Retention:** trace còn tồn tại?
16. **Sampling:** có khả năng trace không được sample?
17. **Propagation:** traceparent/context được chuyển qua services?
18. **Completeness:** trace có spans bị thiếu?
19. **TraceQL:** attributes đúng schema?
20. **Search:** giới hạn kết quả và tính không xác định đã được hiểu?
21. **Loki:** Derived fields regex/capture group đúng?
22. **Tempo:** Trace to logs map đúng tags/time shift?
23. **Prometheus:** exemplar mapping đúng nếu dùng?
24. **Privacy:** trace attributes không lộ PII/secrets?
25. **RBAC:** viewer chỉ đọc tenant/datasource được phép?
26. **Provisioning:** datasource UID/URL/auth được quản lý đúng?
27. **Regression:** thử ID hợp lệ, ID sai, ID hết retention, No data và 403?
28. **Runbook:** có hướng dẫn phân biệt lỗi ID, ingest, time range và quyền?

## 31. Câu hỏi tự kiểm tra

**Câu 1.** Trace ID và Span ID khác nhau thế nào?

*Đáp án:* Trace ID định danh toàn trace; Span ID định danh một thao tác/span cụ thể.

**Câu 2.** Với OpenTelemetry/W3C, Trace ID và Span ID thường dài bao nhiêu ký tự hex?

*Đáp án:* Trace ID 32 ký tự; Span ID 16 ký tự.

**Câu 3.** Có thể dán nguyên header `traceparent` vào Trace ID field không?

*Đáp án:* Không. Chỉ trích phần Trace ID từ header.

**Câu 4.** Grafana Tempo data source nên trỏ tới OTLP receiver 4318 hay Tempo query endpoint?

*Đáp án:* Tempo query endpoint; OTLP receiver dùng để ingest spans từ SDK/Collector.

**Câu 5.** Trong Tempo Explore, tra cứu một trace ID cụ thể ở đâu?

*Đáp án:* Chọn Tempo datasource, TraceQL tab, nhập Trace ID và Run query.

**Câu 6.** Khi chưa biết ID nhưng biết service và HTTP status, nên dùng gì?

*Đáp án:* Search builder hoặc TraceQL theo resource/span attributes và time range.

**Câu 7.** Vì sao Zipkin có thể chấp nhận ID 16 hoặc 32 ký tự hex?

*Đáp án:* Đó là các định dạng trace ID được Zipkin query editor tài liệu hóa; không áp một format chung cho mọi backend.

**Câu 8.** Trace not found có luôn nghĩa ID sai không?

*Đáp án:* Không. Có thể chưa ingest, hết retention, sai tenant, sampling hoặc time range/filter.

**Câu 9.** Vì sao một trace thiếu spans?

*Đáp án:* Instrumentation/context propagation bị đứt, sampling, exporter/ingest lỗi hoặc dữ liệu không đầy đủ.

**Câu 10.** Cần cấu hình gì để từ Loki log mở Tempo trace?

*Đáp án:* Loki Derived fields trích trace ID, bật Internal link và chọn Tempo datasource.

**Câu 11.** Cần cấu hình gì để từ Tempo span mở Loki logs?

*Đáp án:* Tempo Trace to logs, chọn Loki datasource, map tags/time shift và filter trace ID khi phù hợp.

**Câu 12.** Exemplar có đại diện cho mọi request không?

*Đáp án:* Không. Exemplars là các điểm tham chiếu mẫu, không phải danh sách đầy đủ mọi requests.

## 32. Tài liệu tham khảo chính thức và lưu ý phiên bản

Các menu/query editors và tính năng datasource thay đổi theo Grafana/plugin/backend version. Đối chiếu phiên bản đang vận hành:

- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/): khả năng hỗ trợ, Explore, TraceQL, Search và integrations.
- [Grafana — Configure the Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/): URL, authentication, streaming, trace correlations và provisioning.
- [Grafana — Query tracing data](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/): Search builder, TraceQL editor và trace query.
- [Grafana — Write TraceQL queries with the editor](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-editor/): query by Trace ID và editor.
- [Grafana — Search traces using the query builder](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-search/): filters, service/span/duration/tags và time range.
- [Grafana — Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/): hai chiều Tempo ↔ Loki, Derived fields và variables.
- [Grafana — Jaeger data source](https://grafana.com/docs/grafana/latest/datasources/jaeger/): query/editor và hỗ trợ Jaeger.
- [Grafana — Jaeger query editor](https://grafana.com/docs/grafana/latest/datasources/jaeger/query-editor/): Search và TraceID query.
- [Grafana — Zipkin data source](https://grafana.com/docs/grafana/latest/datasources/zipkin/): kết nối và hỗ trợ Zipkin.
- [Grafana — Zipkin query editor](https://grafana.com/docs/grafana/latest/datasources/zipkin/query-editor/): TraceID query, 16/32 hex và cascading selector.
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): TraceId/SpanId representations.
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/): cấu trúc traceparent/tracestate và context propagation.

Các ví dụ endpoint/ID/attributes trong bài là dữ liệu minh họa. Cần thay bằng backend, tenant, schema và phiên bản được triển khai; không dùng các URL ví dụ để truy cập hệ thống production.

## 33. Tổng kết

Để **chọn nguồn tracing và tra cứu bằng trace ID**, trước hết phải xác định backend lưu trace và dùng đúng Grafana data source: Tempo cho Tempo, Jaeger cho Jaeger, Zipkin cho Zipkin hoặc plugin tương ứng cho backend khác. Phân biệt **OTLP ingestion endpoint** với **query endpoint** của Grafana; kiểm tra auth, network, tenant, environment và retention.

Trace ID định danh toàn trace; Span ID định danh một span. Với OpenTelemetry/W3C, Trace ID thường là 32 ký tự hex, Span ID là 16 ký tự hex. Trong Grafana Explore, Tempo cho phép nhập trace ID ở TraceQL editor; Jaeger và Zipkin có query type TraceID riêng. Khi chưa biết ID, dùng Search builder/TraceQL hoặc selector theo service, operation, duration và attributes.

Sau khi mở trace, đọc root span, child spans, duration, status, attributes và quan hệ gọi. Kết hợp **Loki Derived fields**, **Tempo Trace to logs** và **Prometheus exemplars** để chuyển giữa logs, traces và metrics. Nếu không tìm thấy trace, kiểm tra ID, datasource, time range, ingest, propagation, sampling, retention và quyền truy cập trước khi kết luận.

Một dashboard tracing hữu ích phải đưa người điều tra tới **đúng backend, đúng trace, đúng môi trường và đúng ngữ cảnh**; trace view là bằng chứng để tiếp tục kiểm tra, không phải lời giải thích tự động cho nguyên nhân sự cố.
