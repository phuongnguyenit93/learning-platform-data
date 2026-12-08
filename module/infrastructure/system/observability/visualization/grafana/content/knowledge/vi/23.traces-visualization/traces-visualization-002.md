# Tìm trace bằng thuộc tính và TraceQL khi dùng Tempo

Khi một người dùng báo checkout chậm, dashboard metrics có thể cho thấy p95 latency tăng nhưng chưa chỉ ra request nào bị ảnh hưởng. Logs có thể cho thấy timeout, nhưng vẫn cần biết timeout xuất hiện ở span nào, service nào gọi dependency nào và thời gian bị tiêu tốn ở đâu. **Distributed trace** nối các spans của một request xuyên qua nhiều service. Với **Grafana Tempo**, người vận hành có thể tìm trace bằng **thuộc tính (attributes)** như service, operation, HTTP status, environment, database system, duration hoặc trạng thái span; khi bộ lọc trực quan không đủ diễn đạt, **TraceQL** cho phép viết truy vấn có cấu trúc để tìm đúng tập trace cần điều tra.

Bài học thuộc chương **Hiển thị trace** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm bài này là **tìm trace bằng thuộc tính và TraceQL khi dùng Tempo**, hiểu sự khác nhau giữa resource attributes, span attributes và trace intrinsics, đồng thời biết đọc kết quả tìm kiếm trong Grafana.

> **Nguyên tắc:** TraceQL tìm những trace có spans thỏa điều kiện; một trace thường gồm nhiều spans thuộc nhiều service. **Thuộc tính dùng để lọc phải thực sự được ghi trong trace**, đúng scope và đúng tên. Không có kết quả tìm kiếm không tự chứng minh request chưa xảy ra: sampling, retention, ingestion delay, time range, tenant hoặc attribute mismatch đều có thể khiến trace không xuất hiện.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích cấu trúc **trace, span, parent/child, resource attributes, span attributes và intrinsic fields**.
2. Phân biệt tìm kiếm bằng **Search form**, tìm theo **Trace ID** và truy vấn bằng **TraceQL** trong Grafana/Tempo.
3. Tìm trace theo **service, operation, span name, HTTP status, status error, duration, environment, region và custom attributes**.
4. Viết TraceQL selector với điều kiện chuỗi, số, duration, boolean và regex phù hợp với dữ liệu thực tế.
5. Kết hợp nhiều điều kiện bằng AND/OR và hiểu điều kiện áp dụng cho spanset.
6. Dùng **structural expressions** để tìm trace có quan hệ giữa span thuộc frontend và span thuộc backend.
7. Phân biệt span khớp điều kiện với toàn bộ trace được mở trong trace viewer.
8. Dùng time range, query limit và thuộc tính có tính chọn lọc để tìm trace hiệu quả.
9. Điều tra trường hợp không tìm thấy trace do sampling, retention, tenant, attribute naming hoặc ingestion.
10. Liên kết trace với logs và metrics qua trace ID, data links và derived fields trong Grafana.
11. Bảo vệ trace data và tránh đưa thông tin nhạy cảm vào attributes.
12. Kiểm chứng truy vấn bằng Explore, trace details, query inspector và bài thực hành.

## 2. Trace, span và cấu trúc phân tán

### 2.1. Trace là một lần thực thi xuyên nhiều thành phần

Một request checkout có thể đi qua:

~~~text
Browser
  └── API Gateway
        └── checkout-service
              ├── inventory-service
              │     └── inventory database
              └── payment-service
                    └── payment provider
~~~

Một **trace** tập hợp các spans liên quan đến cùng một hành trình xử lý. Trace có một **Trace ID** dùng để nhận diện toàn bộ trace. Mỗi **span** có Span ID riêng, thời điểm bắt đầu/kết thúc, tên operation, status, kind, attributes và quan hệ với span cha.

### 2.2. Trace và span khác nhau

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **Trace** | Toàn bộ hành trình của một request/operation phân tán | Tạo đơn hàng checkout |
| **Span** | Một đơn vị công việc trong trace | HTTP POST /orders |
| **Parent span** | Span gọi hoặc bao bọc một span khác | checkout gọi inventory |
| **Child span** | Công việc con được tạo trong context của parent | inventory query database |
| **Trace ID** | Định danh trace | Một chuỗi ID duy nhất |
| **Span ID** | Định danh span | Một ID riêng trong trace |
| **Resource** | Thông tin về entity phát ra telemetry | service.name=checkout |
| **Span attributes** | Thuộc tính của operation cụ thể | http.response.status_code=503 |

Một trace có thể có spans từ nhiều services. Lọc theo service thường tìm trace có **ít nhất một span phù hợp**; trace viewer sau đó cho phép xem các span liên quan khác trong trace, tùy cách UI trình bày kết quả.

### 2.3. Parent/child và thời gian

~~~text
Trace: checkout request
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

checkout POST /orders       1.20s  [root]
  ├── inventory GET /stock  0.15s
  │     └── inventory DB   0.04s
  └── payment POST /charge 0.90s  [ERROR]
        └── payment DB     0.70s
~~~

Nếu root span kéo dài 1,20 giây và payment span kéo dài 0,90 giây, phần lớn thời gian có thể nằm ở nhánh payment. Nhưng cần xem **span start/end, overlap, queueing và concurrency**; không cộng duration của mọi child spans để suy ra tổng latency vì các spans có thể chạy song song hoặc lồng nhau.

## 3. Attributes và intrinsic fields

TraceQL có thể lọc theo các thuộc tính được lưu trong trace. Trước khi viết query, cần biết thuộc tính thuộc **resource**, **span** hay nhóm **intrinsic** do tracing backend cung cấp.

### 3.1. Resource attributes

Resource attributes mô tả entity phát ra spans, thường dùng chung cho nhiều spans của cùng resource:

| Attribute minh họa | Ý nghĩa |
|---|---|
| `resource.service.name` | Tên service |
| `resource.service.namespace` | Namespace logic của service |
| `resource.deployment.environment.name` | Môi trường deployment theo schema tương ứng |
| `resource.host.name` | Host phát ra span |
| `resource.k8s.namespace.name` | Kubernetes namespace |
| `resource.cloud.region` | Cloud region nếu được instrument |

Tên chính xác phụ thuộc OpenTelemetry semantic conventions và pipeline telemetry. Các hệ thống cũ có thể dùng tên environment hoặc deployment khác. Hãy xem attributes thực tế trong trace details trước khi sao chép query.

### 3.2. Span attributes

Span attributes mô tả operation cụ thể:

| Attribute minh họa | Ý nghĩa |
|---|---|
| `span.http.request.method` | HTTP method |
| `span.http.route` | Route template |
| `span.http.response.status_code` | HTTP response status |
| `span.db.system.name` | Loại database theo schema mới |
| `span.db.operation.name` | Tên thao tác DB nếu được instrument |
| `span.messaging.system` | Hệ thống messaging |
| `span.net.peer.name` | Peer hoặc endpoint đích |
| `span.error.type` | Loại lỗi nếu instrumentation có ghi |

Một số hệ thống cũ có thể dùng `http.method`, `http.status_code`, `db.system` hoặc tên custom. TraceQL không tự đoán alias; hãy dùng **đúng key đang có trong trace**.

### 3.3. Intrinsic fields

Tempo/TraceQL cung cấp một số trường nội tại có ý nghĩa chung, không cần ứng dụng ghi chúng như custom attributes. Các trường thường dùng gồm:

| Intrinsic | Ý nghĩa |
|---|---|
| `name` | Tên span |
| `duration` | Thời lượng span |
| `status` | Trạng thái span |
| `kind` | Loại span: server, client, internal, producer, consumer... |
| `trace:id` | Trace ID |
| `span:id` | Span ID |
| `parent:id` | Parent Span ID |
| `rootName` | Tên root span |
| `rootServiceName` | Service của root span |

Tên và tập intrinsic được hỗ trợ có thể thay đổi theo phiên bản Tempo. Dùng tài liệu TraceQL tương ứng và query editor của instance đang triển khai.

### 3.4. Resource và span scope không thể tùy tiện thay thế

Một trace có thể chứa spans từ **checkout**, **inventory** và **payment**. Resource attribute `service.name` trả lời span đến từ service nào. Span attribute `http.response.status_code` trả lời operation đó có status gì.

~~~traceql
{ resource.service.name = "checkout" }
~~~

Tìm trace có span thuộc resource checkout.

~~~traceql
{ span.http.response.status_code >= 500 }
~~~

Tìm trace có span mang HTTP response status từ 500 trở lên, nếu key này tồn tại trong dữ liệu.

Không dùng resource service name để giả định tất cả spans trong trace đều chạy trên service đó.

## 4. Ba cách tìm trace trong Grafana Tempo

| Cách tìm | Khi nào dùng | Đặc điểm |
|---|---|---|
| **Search form / Search builder** | Cần lọc nhanh theo service, operation, status, duration, tags | Chọn điều kiện qua UI; phù hợp người mới |
| **TraceQL editor** | Cần AND/OR, regex, điều kiện số hoặc quan hệ cấu trúc | Biểu đạt chính xác và có thể lưu vào query/panel |
| **Trace ID lookup** | Đã có Trace ID từ log, ticket hoặc request context | Mở trực tiếp trace cụ thể nếu còn lưu và có quyền |

Search form thường tạo truy vấn tương đương hoặc gần với điều kiện TraceQL. TraceQL hữu ích khi điều kiện phức tạp hơn các trường mà Search builder cung cấp.

### 4.1. Search builder

1. Mở **Explore** trong Grafana.
2. Chọn data source **Tempo**.
3. Chọn chế độ **Search** hoặc giao diện tìm kiếm tương ứng.
4. Chọn service, span name/operation, duration, status hoặc attributes.
5. Chọn time range phù hợp.
6. Chạy query.
7. Xem danh sách traces phù hợp và mở trace cần điều tra.

Tên control có thể khác giữa phiên bản Grafana và Tempo datasource plugin. Một số phiên bản hiển thị Search form và TraceQL trong các tab riêng; một số bố trí query editor khác.

### 4.2. TraceQL editor

TraceQL editor cho phép viết truy vấn trực tiếp:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

Điều kiện này tìm traces có spans thuộc checkout và span status là error, theo ngữ nghĩa TraceQL của phiên bản.

### 4.3. Tìm theo Trace ID

Khi logs có trace ID, người vận hành có thể dùng trường **Trace ID** hoặc chức năng mở trace tương ứng trong Grafana/Tempo. Trace ID là khóa định danh, không phải truy vấn attributes.

Nếu trace đã hết retention, bị sampling bỏ qua, chưa ingest hoặc nằm trong tenant khác, tra theo ID vẫn có thể không trả kết quả.

## 5. TraceQL cơ bản: selector và điều kiện

Một truy vấn TraceQL thường dùng **spanset selector** đặt trong dấu ngoặc nhọn:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Selector mô tả các spans cần tìm. Tempo trả về những traces có kết quả phù hợp để người dùng mở và xem.

### 5.1. Tìm theo service

~~~traceql
{ resource.service.name = "checkout" }
~~~

Dùng khi biết service đang gặp sự cố.

### 5.2. Tìm theo span name

~~~traceql
{ name = "POST /orders" }
~~~

Tên span phụ thuộc instrumentation. Nếu span name chứa route động hoặc tên khác, query phải khớp dữ liệu thật.

### 5.3. Tìm theo status

~~~traceql
{ status = error }
~~~

Tìm spans có status error. Đây là trạng thái span do instrumentation ghi; không phải mọi HTTP 4xx/5xx đều tự động được ánh xạ giống nhau trong mọi framework. Kiểm tra status thực tế của spans.

### 5.4. Tìm theo duration

~~~traceql
{ duration > 500ms }
~~~

Tìm spans có duration lớn hơn 500 milliseconds.

Có thể dùng đơn vị thời gian phù hợp như ms, s, m theo cú pháp phiên bản. Không nhập số trần rồi mặc định nó là milliseconds; ghi rõ đơn vị.

### 5.5. Tìm theo HTTP status

~~~traceql
{ span.http.response.status_code >= 500 }
~~~

Nếu dữ liệu dùng semantic convention cũ, key có thể là `span.http.status_code`. Kiểm tra trace details để chọn tên đúng.

## 6. So sánh chuỗi, số và regex

TraceQL hỗ trợ các phép so sánh trên attributes theo kiểu dữ liệu. Kiểu của attribute quan trọng: một status được lưu dạng string có thể cần so sánh khác với status numeric.

### 6.1. Chuỗi bằng nhau/khác nhau

~~~traceql
{ resource.service.name = "payment" }
~~~

~~~traceql
{ span.http.request.method != "GET" }
~~~

Dùng khi attribute có kiểu chuỗi và giá trị chính xác đã biết.

### 6.2. Numeric comparisons

~~~traceql
{ span.http.response.status_code >= 500 }
~~~

~~~traceql
{ span.retry.count > 2 }
~~~

Ví dụ thứ hai chỉ hợp lệ nếu instrumentation ghi `retry.count` dưới dạng numeric span attribute.

### 6.3. Regex

~~~traceql
{ name =~ "GET.*orders" }
~~~

Regex hữu ích khi tên operation có nhiều biến thể. Tránh regex quá rộng nếu time range lớn vì truy vấn có thể phải kiểm tra nhiều spans.

### 6.4. Giá trị không tồn tại và kiểu dữ liệu

Một attribute có thể không được ghi trên mọi span. Query so sánh với attribute vắng mặt không tương đương attribute có giá trị rỗng hoặc số 0. Nếu cần tìm spans có/không có attribute, dùng toán tử kiểm tra presence/absence mà phiên bản TraceQL hỗ trợ và xác minh bằng dữ liệu mẫu.

Không giả định mọi field trong JSON log đã tự động xuất hiện trong span attributes. Chỉ những field được instrumentation/exporter ghi vào trace mới có thể được tìm theo TraceQL.

## 7. Kết hợp điều kiện bằng AND và OR

### 7.1. AND: thu hẹp cùng tập spans

Ví dụ tìm spans checkout có lỗi và kéo dài hơn 500 ms:

~~~traceql
{
  resource.service.name = "checkout"
  && status = error
  && duration > 500ms
}
~~~

Tất cả điều kiện phải được thỏa trong phạm vi spanset mà biểu thức lọc. Điều này giúp giảm kết quả và tập trung vào trace có tín hiệu cụ thể.

### 7.2. OR: tìm nhiều trường hợp

~~~traceql
{
  resource.service.name = "checkout"
  && (
    status = error
    || span.http.response.status_code >= 500
  )
}
~~~

Truy vấn tìm spans checkout có status error hoặc HTTP response status từ 500 trở lên.

### 7.3. Phủ định và điều kiện loại trừ

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.request.method != "GET"
}
~~~

Dùng điều kiện loại trừ để bỏ những nhóm không cần. Tuy nhiên, attribute vắng mặt có thể ảnh hưởng cách đánh giá điều kiện phủ định; kiểm tra ngữ nghĩa missing attribute của phiên bản và instrumentation trước khi dùng trong báo cáo chính thức.

### 7.4. Viết query từ hẹp đến rộng

Khi kết quả quá nhiều:

1. Thêm `resource.service.name`.
2. Thêm status hoặc operation.
3. Thêm duration threshold.
4. Thêm environment/region/version nếu có.
5. Thu hẹp time range.
6. Mở một trace mẫu và xác nhận từng điều kiện.

Không bắt đầu với query quá rộng trên toàn bộ trace retention nếu chưa có lý do.

## 8. Tìm trace theo service, environment và deployment

### 8.1. Service là điểm bắt đầu

~~~traceql
{ resource.service.name = "checkout" }
~~~

Sau đó có thể mở rộng bằng environment:

~~~traceql
{
  resource.service.name = "checkout"
  && resource.deployment.environment.name = "prod"
}
~~~

Tên environment attribute tùy instrumentation. Một số hệ thống có thể dùng `deployment.environment` hoặc một custom attribute khác. Xem resource attributes của span trước khi dùng.

### 8.2. Tìm theo version

~~~traceql
{
  resource.service.name = "checkout"
  && resource.service.version = "2026.12.08"
}
~~~

Điều này hữu ích khi một deployment mới làm latency hoặc error tăng. Version cần được ghi nhất quán trên resource của các spans.

### 8.3. Tìm theo region hoặc cluster

~~~traceql
{
  resource.service.name = "checkout"
  && resource.cloud.region = "ap-southeast-1"
}
~~~

Có thể thay bằng Kubernetes cluster/namespace hoặc custom region attribute đã được instrument.

### 8.4. Một trace có nhiều service

Khi tìm `resource.service.name = "checkout"`, kết quả có thể chứa trace mà root span ở gateway và child span ở checkout. Mở trace view để thấy **toàn bộ cây spans**, không chỉ span thỏa selector. Điều này rất hữu ích để xem upstream caller và downstream dependencies.

## 9. Tìm theo HTTP operation và response

### 9.1. HTTP 5xx

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.response.status_code >= 500
}
~~~

Dùng khi muốn tìm traces có span HTTP trả 5xx.

### 9.2. POST request chậm

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.request.method = "POST"
  && duration > 1s
}
~~~

### 9.3. Một route cụ thể

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.route = "/orders"
  && span.http.request.method = "POST"
}
~~~

Route template ổn định thường tốt hơn raw URL chứa order ID hoặc user ID. Nếu instrumentation chỉ ghi span name thay vì route attribute, dùng key thực tế có trong trace.

### 9.4. HTTP status và span status không giống nhau

- **HTTP response status code** là kết quả giao thức HTTP.
- **Span status** là trạng thái telemetry của span.
- Một framework có thể không đánh dấu mọi HTTP 4xx thành span error.
- Một span có thể lỗi do timeout/network mà không có HTTP response status.

Khi điều tra, kết hợp status code, span status, exception events và duration thay vì giả định một field bao trùm mọi lỗi.

## 10. Tìm theo database, messaging và dependency

### 10.1. Database spans

~~~traceql
{
  span.db.system.name = "postgresql"
  && duration > 200ms
}
~~~

Tìm spans thao tác database chậm, nếu attribute được instrument và tên field đúng.

Có thể bổ sung service gọi DB:

~~~traceql
{
  resource.service.name = "checkout"
  && span.db.system.name = "postgresql"
  && duration > 200ms
}
~~~

### 10.2. Messaging spans

~~~traceql
{
  span.messaging.system = "kafka"
  && duration > 500ms
}
~~~

Tìm spans liên quan messaging. Attribute conventions có thể thay đổi theo phiên bản OpenTelemetry; xem tên thực tế trước khi dùng.

### 10.3. Downstream dependency

Một trace có thể cho thấy checkout chờ payment hoặc inventory. Tìm span client có peer/target tương ứng nếu instrumentation có ghi:

~~~traceql
{
  resource.service.name = "checkout"
  && span.net.peer.name = "payment"
  && duration > 300ms
}
~~~

Nếu service name của dependency được lưu ở resource của child span thay vì peer attribute, dùng structural expression để tìm quan hệ giữa hai spans.

### 10.4. Bảo vệ dữ liệu nhạy cảm

Không tìm hoặc hiển thị raw SQL statement, authorization header, session token, email hay payload chứa PII nếu không có mục đích và quyền phù hợp. Attributes nên được thiết kế theo nguyên tắc tối thiểu; trace search không phải lý do để đưa secrets vào telemetry.

## 11. Structural TraceQL: tìm quan hệ giữa các spans

Một trong những điểm mạnh của TraceQL là truy vấn cấu trúc trace, không chỉ lọc từng attribute độc lập.

### 11.1. Tìm trace có frontend gọi backend

~~~traceql
{ resource.service.name = "frontend" }
>>
{ resource.service.name = "backend" }
~~~

Toán tử cấu trúc `>>` biểu thị span phù hợp phía sau là **descendant** của span phù hợp phía trước trong cùng trace. Nó giúp tìm trace có một nhánh frontend dẫn tới backend.

### 11.2. Tìm checkout gọi payment có lỗi

~~~traceql
{ resource.service.name = "checkout" }
>>
{
  resource.service.name = "payment"
  && status = error
}
~~~

Truy vấn này tìm traces có span checkout là ancestor của span payment bị lỗi, theo quan hệ cấu trúc được ghi trong trace.

### 11.3. Tìm backend chậm bên dưới gateway

~~~traceql
{ resource.service.name = "api-gateway" }
>>
{
  resource.service.name = "inventory"
  && duration > 500ms
}
~~~

Dùng để tìm trace mà một span inventory chậm nằm dưới span gateway. Điều này hữu ích khi gateway latency tăng nhưng chưa biết dependency nào gây chậm.

### 11.4. Phân biệt descendant với direct child

`>>` diễn tả quan hệ **descendant**, không nhất thiết là con trực tiếp. Một nhánh có thể đi qua nhiều spans trung gian. Nếu bài toán cần quan hệ parent/child trực tiếp, hãy dùng structural operator phù hợp mà phiên bản TraceQL hỗ trợ và xác minh bằng trace mẫu; đừng đọc `>>` thành “ngay lập tức là child”.

### 11.5. Trace không phải lúc nào cũng có đầy đủ quan hệ

Nếu context propagation bị đứt, spans có thể không nối thành một cây hoàn chỉnh. Một query cấu trúc không tìm thấy quan hệ có thể do instrumentation, sampling hoặc propagation, chứ không nhất thiết service không gọi nhau.

## 12. Root span và root service

Root attributes giúp tìm trace theo operation đầu tiên hoặc service khởi tạo hành trình.

### 12.1. Tìm trace bắt đầu ở frontend

~~~traceql
{ rootServiceName = "frontend" }
~~~

### 12.2. Tìm root operation

~~~traceql
{ rootName = "POST /checkout" }
~~~

Tên root intrinsic và cách hỗ trợ phụ thuộc phiên bản Tempo. Khi không có root intrinsic tương ứng trong query editor, lọc theo span name/resource attributes và kiểm tra trace viewer.

### 12.3. Root service khác service có span lỗi

Một trace có thể bắt đầu ở API gateway, sau đó checkout gọi payment và payment lỗi. Intrinsic `rootServiceName` có thể là gateway trong khi span lỗi thuộc payment. Để điều tra dependency, lọc theo service/attribute của span lỗi hoặc dùng structural query.

## 13. Tìm trace bằng Trace ID

### 13.1. Khi nào Trace ID là lựa chọn tốt nhất?

- Ticket hỗ trợ đã ghi trace ID.
- Log entry có trace ID.
- Một metric exemplar liên kết đến trace.
- Người dùng báo một request cụ thể thất bại.
- Cần mở đúng trace thay vì tìm hàng trăm traces tương tự.

### 13.2. Quy trình tra cứu

1. Sao chép Trace ID đầy đủ từ log hoặc ticket.
2. Mở Grafana **Explore** và chọn Tempo.
3. Dùng ô **Trace ID** hoặc chức năng tìm trace theo ID của datasource/UI.
4. Chọn tenant và time range phù hợp nếu giao diện yêu cầu.
5. Mở trace và kiểm tra root span, child spans, status, duration và attributes.
6. Nếu không tìm thấy, xác minh ID không bị cắt/biến đổi, trace còn retention và tài khoản có quyền đọc tenant.

### 13.3. Trace ID không phải bí mật hoặc quyền truy cập

Biết Trace ID chỉ cung cấp định danh. Tempo/Grafana vẫn phải áp dụng authentication, tenant isolation và authorization. Không dùng Trace ID làm credential, không gửi nó công khai nếu trace có metadata nhạy cảm.

### 13.4. Không có trace ID thì tìm bằng attributes

Khi chỉ biết service, status và thời điểm, dùng Search builder hoặc TraceQL. Thu hẹp time range và các thuộc tính để giảm số kết quả, sau đó mở trace phù hợp để xác nhận request/operation.

## 14. Tìm trace trong Grafana Explore từng bước

Tên menu có thể khác theo phiên bản, nhưng luồng thao tác chung như sau.

### 14.1. Chọn Tempo datasource

1. Mở **Explore**.
2. Chọn data source **Tempo**.
3. Chọn query mode **Search** hoặc **TraceQL**.
4. Chọn time range tương ứng với thời điểm sự cố.
5. Đảm bảo tổ chức/tenant context đúng.

### 14.2. Dùng Search form

1. Chọn service `checkout`.
2. Chọn span name hoặc operation nếu biết.
3. Thêm status `error` hoặc HTTP status >= 500 nếu trường đó được expose trong UI.
4. Đặt duration threshold nếu chỉ muốn spans chậm.
5. Thêm attributes như environment/version/region nếu có.
6. Chạy query và xem kết quả.
7. Mở một trace để xác minh các điều kiện có đúng ý nghĩa.

### 14.3. Chuyển sang TraceQL

Khi cần structural query hoặc điều kiện kết hợp, mở TraceQL editor và nhập:

~~~traceql
{
  resource.service.name = "checkout"
  && status = error
  && duration > 500ms
}
~~~

Chạy query, xem kết quả và mở trace. Nếu syntax error, kiểm tra attribute name, kiểu dữ liệu, dấu ngoặc, toán tử và hỗ trợ của phiên bản.

### 14.4. Đọc trace details

Khi mở trace:

- **Waterfall/timeline:** thứ tự và khoảng thời gian spans.
- **Span list/tree:** quan hệ parent/child.
- **Attributes:** resource và span attributes.
- **Events:** exception hoặc event gắn với span nếu được instrument.
- **Status:** trạng thái span.
- **Links:** quan hệ tới trace/span khác nếu có.
- **Trace ID:** định danh để chia sẻ nội bộ hoặc liên kết từ logs.

Không chỉ nhìn span dài nhất; kiểm tra span nào là critical path và có overlap với spans khác.

## 15. Time range, sampling và retention

### 15.1. Time range giới hạn phạm vi tìm kiếm

Một TraceQL query đúng vẫn có thể không có kết quả nếu dashboard đang ở **Last 15 minutes** nhưng sự cố xảy ra 2 giờ trước. Bắt đầu với khoảng thời gian rộng vừa đủ rồi thu hẹp theo timestamp log/alert.

### 15.2. Ingestion delay

Một trace mới có thể chưa searchable ngay do quá trình ingest, batching, block creation hoặc backend query path. Nếu request vừa xảy ra, thử lại sau khoảng trễ phù hợp với hệ thống và kiểm tra telemetry pipeline.

### 15.3. Sampling

Head sampling hoặc tail sampling có thể chỉ giữ một phần traces. Tùy chính sách, traces thành công và traces lỗi có thể có xác suất giữ khác nhau.

- Không tìm thấy trace không chứng minh request chưa xảy ra.
- Tỷ lệ trace có status error không tự động là request error ratio.
- Nếu muốn SLI chính xác trên toàn traffic, ưu tiên metrics được instrument đầy đủ.
- Xác minh sampling policy và sampling decision khi phân tích missing trace.

### 15.4. Retention và compaction

Trace đã hết retention có thể không còn tìm được dù log/metric vẫn tồn tại. Retention của Tempo có thể khác Loki và Prometheus. Khi điều tra sự cố cũ, kiểm tra thời gian lưu dữ liệu từng backend.

### 15.5. Timestamp và clock skew

Span timestamps đến từ nhiều hosts/services. Clock skew có thể làm waterfall hiển thị thứ tự hoặc thời gian không như kỳ vọng. Kiểm tra đồng bộ thời gian và context propagation khi span con có vẻ bắt đầu trước span cha.

## 16. Tối ưu truy vấn TraceQL

### 16.1. Bắt đầu với thuộc tính chọn lọc

Một query rộng:

~~~traceql
{ duration > 1ms }
~~~

có thể khớp rất nhiều spans. Thêm service và time range phù hợp:

~~~traceql
{
  resource.service.name = "checkout"
  && duration > 500ms
}
~~~

### 16.2. Ưu tiên resource/service và thuộc tính có ích cho search

Các thuộc tính được backend cấu hình để tìm kiếm/index hoặc được hỗ trợ trong search path có thể có hiệu năng tốt hơn. Không giả định mọi custom attribute đều có cùng chi phí hoặc cùng khả năng được index. Kiểm tra cấu hình Tempo và tài liệu phiên bản.

### 16.3. Tránh regex quá rộng

~~~traceql
{ name =~ ".*" }
~~~

Một regex khớp gần như mọi span không giúp thu hẹp tập kết quả. Dùng regex khi cần nhiều operation cụ thể; nếu biết giá trị chính xác, dùng equality.

### 16.4. Thu hẹp thời gian và giới hạn kết quả

- Chọn time range theo alert/log timestamp.
- Thêm service/status/duration.
- Dùng giới hạn kết quả UI/query phù hợp.
- Mở trace mẫu để xác minh trước khi mở rộng tìm kiếm.
- Kiểm tra query duration và backend resource nếu truy vấn chậm.

### 16.5. Cardinality và attribute design

Không biến mọi ID thành attribute được dùng trong mọi dashboard query. Trace ID và Span ID có tính duy nhất cao, hữu ích cho lookup cụ thể nhưng không phù hợp để nhóm thành hàng nghìn series. Attributes nên phản ánh service, operation, environment, version và dependency có giá trị điều tra.

## 17. Liên kết metrics, logs và traces trong Grafana

Một trace thường hữu ích nhất khi mở từ tín hiệu đã phát hiện sự cố.

~~~mermaid
flowchart TD
    P["Prometheus panel<br/>error ratio hoặc p95 tăng"] --> L["Loki Explore<br/>lọc service/env/time"]
    L --> T["Tempo trace<br/>mở bằng trace_id"]
    P --> E["Exemplar / data link<br/>nếu đã cấu hình"]
    E --> T
    T --> D["Đọc span tree, duration,<br/>status và attributes"]
    D --> R["Xác định dependency hoặc<br/>operation gây lỗi/chậm"]
~~~

### 17.1. Từ log sang trace bằng trace ID

Một log JSON có thể chứa:

~~~json
{
  "service": "checkout",
  "level": "error",
  "message": "payment timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

Grafana Loki datasource có thể cấu hình **derived fields/data links** để biến trace ID thành liên kết mở Tempo. Cấu hình cần khớp tên field, datasource UID và URL/trace link của instance.

### 17.2. Từ metrics sang trace bằng exemplars

Prometheus histogram có thể lưu exemplars gắn với trace ID nếu instrumentation, exporter và pipeline hỗ trợ. Khi Grafana hiển thị exemplar marker, người dùng có thể mở trace liên quan để điều tra latency sample cụ thể.

Exemplar chỉ là mẫu liên kết; không phải mọi observation đều có exemplar và không phải mọi trace đều được giữ.

### 17.3. Từ trace quay lại logs

Một số cấu hình Grafana/Tempo cho phép truy vấn logs liên quan dựa trên trace ID hoặc resource attributes. Cần thiết lập trace-to-logs đúng datasource, labels và query mapping. Không giả định tính năng tự hoạt động nếu Loki và Tempo chưa được liên kết.

### 17.4. Bảo toàn ngữ cảnh

Khi chuyển giữa panels/Explore:
- Giữ time range phù hợp.
- Truyền service/environment/region nếu có.
- Dùng trace ID thật thay vì tạo ID giả.
- Xác nhận datasource/tenant đúng.
- Không truyền secrets hoặc PII trong URL.

## 18. Tìm theo thuộc tính nghiệp vụ và custom attributes

Không phải mọi sự cố đều được mô tả bằng HTTP status. Instrumentation có thể ghi custom attributes cho event nghiệp vụ.

~~~traceql
{
  resource.service.name = "payment"
  && span.payment.provider = "bank-a"
  && span.payment.result = "declined"
}
~~~

Hoặc tìm operation xử lý order có retry count lớn:

~~~traceql
{
  resource.service.name = "checkout"
  && span.retry.count >= 3
}
~~~

Các key này chỉ là ví dụ. Cần xác minh:
- Field có thực sự được ghi không?
- Giá trị có đúng kiểu string/numeric/boolean?
- Field nằm ở resource hay span?
- Có được giữ qua sampling/exporter?
- Có nhạy cảm hoặc chứa dữ liệu cá nhân không?

### 18.1. Không đưa toàn bộ payload nghiệp vụ vào attributes

Trace attributes nên chứa dữ liệu vừa đủ để phân tích, không phải bản sao toàn bộ request/response. Tránh:
- Password, token, API key.
- Authorization/Cookie headers.
- Email, phone, địa chỉ hoặc PII không cần thiết.
- Raw SQL chứa dữ liệu người dùng.
- Nội dung request body nhạy cảm.

Dùng mã phân loại, trạng thái tổng quát hoặc identifier giả danh khi cần đối chiếu, theo chính sách dữ liệu của tổ chức.

## 19. Multi-tenancy và quyền truy cập trace

### 19.1. Trace ID không vượt qua tenant boundary

Trong môi trường Tempo multi-tenant, tenant context phải được thiết lập bởi gateway/proxy hoặc cơ chế xác thực đáng tin cậy. Người dùng không thể tự thay tenant ID trong dashboard variable để mở trace thuộc tenant khác.

### 19.2. Quyền ở Grafana và Tempo là các lớp liên quan

- Quyền xem dashboard/folder quyết định ai được mở nội dung dashboard.
- Quyền truy vấn data source quyết định ai có thể dùng nguồn theo cấu hình Grafana.
- Tenant/backend policy quyết định trace nào được trả về.
- Explore và trace links vẫn phải tuân thủ quyền ở thời điểm request.

Ẩn panel TraceQL hoặc giấu trace ID không thay thế authorization.

### 19.3. Không lộ metadata ngoài quyền

Search theo service, environment, tenant hoặc custom attributes có thể làm lộ tên service và hoạt động hệ thống nếu metadata endpoint không được giới hạn. Kiểm tra cả kết quả search và quyền xem attributes, không chỉ quyền mở trace detail.

## 20. No data: chẩn đoán trước khi kết luận

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Không có trace cho service | Sai service name hoặc resource attribute | Mở trace mẫu, kiểm tra resource attributes |
| HTTP status filter không có kết quả | Sai key cũ/mới hoặc kiểu dữ liệu | Kiểm tra span attributes và schema |
| Duration query không khớp | Nhập sai đơn vị hoặc span duration khác mong đợi | Xem duration của span mẫu |
| Trace ID lookup không tìm thấy | ID bị cắt, retention hết, sampling hoặc sai tenant | So sánh ID gốc, tenant và thời điểm |
| Search form có kết quả nhưng TraceQL không có | Query syntax, scope hoặc key không khớp | Đối chiếu query được tạo và attribute names |
| TraceQL trả quá nhiều kết quả | Query rộng, thiếu time range/filter | Thêm service, status, duration |
| Structural query không tìm thấy | Context propagation đứt hoặc quan hệ không đúng | Mở trace mẫu, kiểm tra parent IDs |
| Trace thiếu spans | Sampling, instrumentation hoặc exporter | Kiểm tra sampling và pipeline |
| Span có status unset | Instrumentation không set status | Dùng status code/exception attributes phù hợp |
| Traces mới chưa thấy | Ingestion/search delay | Kiểm tra pipeline và thử lại |
| Trace cũ không còn | Retention/compaction | Kiểm tra retention policy |
| Không mở được link từ Loki | Derived field/trace datasource UID sai | Kiểm tra mapping và datasource |
| Query bị từ chối | RBAC/tenant/backend policy | Kiểm tra quyền được cấp |
| Trace search chậm | Time range rộng hoặc attributes ít chọn lọc | Thu hẹp thời gian và filter |

### 20.1. Quy trình điều tra No data

1. Xác minh Tempo datasource đang chọn đúng.
2. Xác minh tenant/organization context.
3. Mở time range rộng hơn nhưng vẫn phù hợp retention.
4. Thử service name chính xác từ trace đã biết.
5. Bỏ từng điều kiện TraceQL để tìm điều kiện làm kết quả rỗng.
6. Kiểm tra resource/span attribute keys và kiểu dữ liệu.
7. Kiểm tra ingestion, sampling, retention và query errors.
8. Nếu có trace ID từ log, dùng lookup trực tiếp.
9. Ghi lại query cuối cùng và nguyên nhân đã xác minh.

Không đổi quyền hoặc tenant để thử đọc dữ liệu ngoài phạm vi được cấp.

## 21. Thực hành A — Tìm trace checkout có lỗi

**Mục tiêu:** Tìm các traces chứa span checkout có status error hoặc HTTP status 5xx.

### 21.1. Chuẩn bị

1. Mở Grafana Explore.
2. Chọn Tempo datasource của lab.
3. Chọn time range có dữ liệu.
4. Mở một trace checkout mẫu và ghi lại resource service name, span status và HTTP status attribute.

### 21.2. Tìm bằng TraceQL

~~~traceql
{
  resource.service.name = "checkout"
  && status = error
}
~~~

Nếu span status không được ghi nhưng HTTP status có dữ liệu:

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.response.status_code >= 500
}
~~~

Nếu schema lab dùng `span.http.status_code`, sửa key theo đúng attribute được ghi.

### 21.3. Xác minh kết quả

- Mở một trace.
- Tìm span khớp điều kiện.
- Xác nhận service, operation, status, timestamp và duration.
- Xem các spans cha/con để tìm dependency liên quan.
- Đối chiếu log cùng trace ID nếu có.

**Tiêu chí đạt:** Giải thích được vì sao trace được trả về và chỉ ra span cụ thể thỏa điều kiện.

## 22. Thực hành B — Tìm trace có dependency chậm

**Mục tiêu:** Tìm trace trong đó checkout gọi payment và span payment kéo dài hơn 500 ms.

~~~traceql
{ resource.service.name = "checkout" }
>>
{
  resource.service.name = "payment"
  && duration > 500ms
}
~~~

Các bước:

1. Chọn time range có traffic lab.
2. Chạy query.
3. Mở một trace kết quả.
4. Kiểm tra span checkout có phải ancestor của span payment.
5. Đọc timeline và xem các child spans bên dưới payment.
6. Xem span status, exception events và database/network attributes.
7. Đối chiếu logs và metrics của payment trong cùng thời điểm.

**Tiêu chí đạt:** Phân biệt được descendant với child trực tiếp và không cộng duration các spans chồng lấn một cách máy móc.

## 23. Thực hành C — Tìm trace từ log và kiểm tra attribute naming

### 23.1. Tìm trace ID từ Loki

~~~logql
{env="prod", service="checkout"} |= "payment timeout"
~~~

Mở một log entry có trace ID. Sao chép ID đầy đủ.

### 23.2. Mở trace trong Tempo

1. Quay lại Explore.
2. Chọn Tempo.
3. Dùng Trace ID lookup nếu datasource UI hỗ trợ.
4. Mở trace và xem spans.
5. Ghi lại tên thật của service, HTTP status, environment và duration attributes.

### 23.3. Xây TraceQL theo attribute thật

Ví dụ sau khi xác nhận key:

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.response.status_code >= 500
  && duration > 500ms
}
~~~

Nếu query không trả kết quả, thử bỏ từng điều kiện và kiểm tra field type. Không đổi tên attribute dựa trên phỏng đoán.

**Tiêu chí đạt:** Tìm đúng trace từ log, xác nhận attribute keys và chạy được TraceQL trên dữ liệu thực của lab.

## 24. Alerting và metric queries từ trace

TraceQL Search hữu ích cho điều tra và tìm spans. Khi cần chuỗi số liệu theo thời gian, một số phiên bản Tempo hỗ trợ **TraceQL metrics** với các phép tổng hợp trên spansets. Khả năng cụ thể phụ thuộc phiên bản, datasource plugin và cấu hình backend.

Ví dụ minh họa về một TraceQL metrics query:

~~~traceql
{
  resource.service.name = "checkout"
  && status = error
}
| rate()
~~~

Đây là ví dụ cần xác minh trong TraceQL metrics editor của phiên bản đang dùng. Nó biểu diễn tốc độ spans khớp điều kiện, không tự động là request error ratio nếu một request có nhiều spans.

### 24.1. Trace search và alerting khác nhau

- Search query tìm trace cụ thể để điều tra.
- TraceQL metrics có thể tổng hợp spans thành số liệu khi tính năng hỗ trợ.
- Alert rule có evaluation interval, pending period, No Data/Error policy và notification riêng.
- Panel trace search không tự phát alert chỉ vì có trace error.

Đối với SLI/SLO trên toàn traffic, ưu tiên metrics được instrument đầy đủ. Traces có thể bị sampling, nên cần thận trọng khi dùng trace counts như tổng request counts.

### 24.2. Không nhầm span count với request count

Một trace có thể chứa hàng chục spans. Nếu query đếm spans có status error, một request có thể đóng góp nhiều hơn một span. Chỉ dùng số liệu đó làm request error ratio nếu đã xác định và chứng minh cách quy đổi phù hợp.

## 25. Checklist trước khi lưu truy vấn/dashboard

- [ ] Tôi xác định đúng service, environment và tenant.
- [ ] Tôi phân biệt trace, span, parent và child.
- [ ] Tôi biết attribute đang ở resource hay span scope.
- [ ] Tôi kiểm tra tên attribute thực tế trong trace details.
- [ ] Tôi phân biệt intrinsic fields với custom attributes.
- [ ] Tôi dùng đúng kiểu dữ liệu string/numeric/boolean và duration unit.
- [ ] Tôi chọn đúng Search form, TraceQL editor hoặc Trace ID lookup.
- [ ] Tôi thu hẹp time range trước khi chạy query rộng.
- [ ] Tôi hiểu AND/OR và điều kiện spanset.
- [ ] Tôi hiểu `>>` là descendant, không mặc định là direct child.
- [ ] Tôi xác minh span khớp điều kiện trong trace viewer.
- [ ] Tôi kiểm tra status code và span status không đồng nhất.
- [ ] Tôi tính đến sampling, retention và ingestion delay.
- [ ] Tôi không coi No data là bằng chứng request chưa xảy ra.
- [ ] Tôi tránh regex quá rộng và query cardinality cao.
- [ ] Tôi không đưa secrets, token hoặc PII vào attributes.
- [ ] Tôi xác minh trace ID link từ Loki/Prometheus exemplar.
- [ ] Tôi kiểm tra datasource UID, tenant và quyền truy cập.
- [ ] Tôi không coi span count là request count.
- [ ] Tôi kiểm tra TraceQL metrics/alerting theo phiên bản trước khi sử dụng.
- [ ] Tôi lưu dashboard và mở lại kiểm tra query, time range, links.

## 26. Câu hỏi tự kiểm tra

**Câu 1.** Trace và span khác nhau như thế nào?

**Câu 2.** Attribute `resource.service.name` khác `span.http.response.status_code` ở điểm nào?

**Câu 3.** Query `{ resource.service.name = "checkout" }` có nghĩa toàn bộ spans trong trace đều thuộc checkout không?

**Câu 4.** Khi nào nên dùng Search form, TraceQL editor và Trace ID lookup?

**Câu 5.** Query `duration > 500ms` lọc duration của trace hay span?

**Câu 6.** Vì sao `status = error` không thể thay thế mọi bộ lọc HTTP 5xx?

**Câu 7.** Toán tử `>>` diễn tả quan hệ gì?

**Câu 8.** TraceQL không tìm thấy trace. Có thể kết luận request không xảy ra không?

**Câu 9.** Biết Trace ID có tự cấp quyền đọc trace không?

**Câu 10.** Vì sao không nên dùng trace count làm request error ratio khi chưa xác minh sampling và số spans/request?

**Câu 11.** Nếu Search form có kết quả nhưng TraceQL không có, nên kiểm tra điều gì trước?

**Câu 12.** Tại sao cần kiểm tra resource/span attribute names thay vì giả định OTel key luôn giống nhau?

### Gợi ý đáp án

1. Trace là toàn bộ hành trình phân tán; span là một operation trong trace.
2. Resource attribute mô tả entity phát telemetry; span attribute mô tả operation cụ thể.
3. Không. Nó tìm trace có span thuộc resource checkout; trace có thể chứa spans từ nhiều services.
4. Search form cho lọc trực quan; TraceQL cho điều kiện phức tạp/cấu trúc; Trace ID lookup khi đã có ID.
5. Duration của span trong spanset được truy vấn, không mặc định là tổng thời gian toàn trace.
6. Span status và HTTP status là hai khái niệm; framework có thể ánh xạ khác nhau và có lỗi không có response code.
7. Quan hệ descendant trong cùng trace.
8. Không. Sampling, retention, ingestion, time range, tenant và attributes có thể ảnh hưởng.
9. Không. Authentication/authorization và tenant policy vẫn áp dụng.
10. Một trace có nhiều spans và traces có thể bị sample; count không đại diện mọi request.
11. Attribute key/scope, kiểu dữ liệu, cú pháp, time range và query builder semantics.
12. Semantic conventions và instrumentation có thể khác phiên bản; phải kiểm tra dữ liệu thực.

## 27. Ghi nhớ

Tìm trace hiệu quả trong Grafana Tempo bắt đầu từ việc hiểu **trace structure và attribute scope**. Dùng resource attributes để xác định service/environment/deployment, span attributes để lọc HTTP/database/messaging operations, và intrinsic fields như name, duration, status hoặc kind để tìm operation phù hợp. **Search form** thuận tiện cho bộ lọc cơ bản; **TraceQL** biểu đạt điều kiện kết hợp và quan hệ descendant; **Trace ID lookup** mở trực tiếp trace khi đã có định danh.

Khi truy vấn không có kết quả, kiểm tra time range, tenant, attribute names/types, sampling, retention và ingestion trước khi kết luận. Khi mở trace, đọc span tree, timeline, status, events và attributes để xác định dependency thực sự gây lỗi/chậm. Kết nối Tempo với Loki và Prometheus giúp chuyển từ tín hiệu tổng quan sang request cụ thể, nhưng **Trace ID không cấp quyền truy cập và trace count không mặc nhiên là request count**. Dùng dữ liệu có cấu trúc, quyền truy cập đúng và query được xác minh trên phiên bản thực tế để việc điều tra có căn cứ.
