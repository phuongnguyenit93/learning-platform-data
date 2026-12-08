# Theo dõi một yêu cầu qua nhiều dịch vụ có lời gọi HTTP và cơ sở dữ liệu

Một request trong hệ thống phân tán thường đi qua nhiều service trước khi hoàn tất. Ví dụ, người dùng gửi yêu cầu tạo đơn hàng tới `checkout`; service này gọi `inventory` qua HTTP để kiểm tra tồn kho, sau đó truy vấn PostgreSQL để đọc và ghi dữ liệu đơn hàng. Khi request chậm, chỉ nhìn log của `checkout` không cho biết thời gian bị tiêu tốn ở lời gọi HTTP, ở câu truy vấn SQL hay ở chính service nhận request. Distributed tracing giải quyết vấn đề đó bằng cách nối các span thành một trace xuyên suốt request.

Bài thực hành này dùng Jaeger v2 làm backend truy vết, OpenTelemetry SDK để tạo và truyền trace context, OTLP để gửi telemetry và một Collector pipeline để xử lý rồi ghi span vào storage. Bạn sẽ tạo một request có thể nhận diện, theo dõi trace ID qua các service, kiểm tra span HTTP và database, đọc waterfall trong Jaeger, rồi dùng thời lượng và quan hệ cha-con để xác định tầng gây chậm.

## 1. Mục tiêu và kiến trúc bài thực hành

Kết thúc bài, bạn có thể:
- Theo dõi một request từ điểm vào tới các service downstream bằng cùng một trace ID.
- Phân biệt span server, span client và span truy vấn cơ sở dữ liệu.
- Xác định parent span, thời lượng và khoảng chờ giữa các thao tác.
- Tìm trace trong Jaeger Query theo service, operation, thời gian và trace ID.
- Nhận biết lỗi propagation, instrumentation, sampling hoặc export khi trace bị chia hay thiếu span.
- Dùng trace để đưa ra giả thuyết có bằng chứng về HTTP latency hoặc database latency.

Kiến trúc minh họa:

```mermaid
flowchart LR
    C["Client"] -->|HTTP| GW["Ingress / API gateway"]
    GW --> CH["checkout service"]
    CH -->|HTTP + trace context| INV["inventory service"]
    CH -->|JDBC / SQL| DB[("PostgreSQL")]
    CH -->|OTLP| COL["Jaeger v2 / OTLP receiver"]
    INV -->|OTLP| COL
    COL --> P["Processors and exporters"]
    P --> ST[("Trace storage")]
    ST --> Q["Jaeger Query / UI"]
```

Trong lab, `checkout` xử lý request chính. Nó gọi `inventory` qua HTTP và truy vấn database. Mỗi service có OpenTelemetry instrumentation. Các span được export qua OTLP tới Jaeger v2 hoặc Collector gateway; pipeline batch và export vào storage. Query đọc storage để hiển thị trace.

Có thể dùng môi trường local hoặc Kubernetes. Nếu dùng Kubernetes, các service có thể chạy trên nhiều pod và truy cập nhau qua Service DNS. Điều quan trọng của bài là luồng request và context propagation, không phải số lượng replica.

## 2. Chuẩn bị môi trường và dữ liệu thử nghiệm

Chuẩn bị các thành phần sau:
- Jaeger v2 với OTLP receiver được bật và storage backend có thể ghi/đọc trace.
- OpenTelemetry SDK hoặc auto-instrumentation agent cho từng service.
- Một HTTP endpoint ở `checkout` để nhận request thử nghiệm.
- Một HTTP endpoint ở `inventory` để kiểm tra tồn kho.
- PostgreSQL hoặc database tương đương có thể truy cập từ `checkout`.
- Jaeger UI/Query có thể truy cập từ máy thực hành.

Đặt tên service ổn định. Ví dụ:

| Service | `service.name` | Vai trò |
|---|---|---|
| API nhận request | `checkout` | Tạo đơn và điều phối luồng |
| Dịch vụ tồn kho | `inventory` | Kiểm tra số lượng sản phẩm qua HTTP |
| Database | Không phải service ứng dụng | Được mô tả qua database span attributes |

Gắn thêm Resource attributes như `service.version`, `deployment.environment.name`, `service.namespace`, `k8s.namespace.name` và `k8s.pod.name` nếu instrumentation hoặc Collector có cung cấp. `service.name` nên đại diện service logic, không dùng pod name vì pod đổi khi rollout.

Chọn dữ liệu test không nhạy cảm. Tạo một SKU thử nghiệm có tồn kho xác định và một request ID nghiệp vụ riêng. Không dùng email, token, thông tin thanh toán thật hoặc dữ liệu cá nhân trong span attributes.

## 3. Bật instrumentation cho HTTP và database

Ứng dụng cần tạo span cho request server, lời gọi HTTP client và thao tác database. Có thể dùng auto-instrumentation hoặc instrument thủ công. Tránh bật cả hai cho cùng một thư viện nếu điều đó tạo span trùng lặp.

Với HTTP, kiểm tra instrumentation ở cả hai phía:
- Server instrumentation tạo span khi request đi vào `checkout` và `inventory`.
- Client instrumentation tạo span khi `checkout` gọi `inventory`.
- W3C Trace Context propagator inject `traceparent` vào request và extract ở service đích.

Với database, JDBC/driver instrumentation có thể tạo client span cho thao tác SQL. Kiểm tra span chứa database system, operation, namespace hoặc connection metadata phù hợp với phiên bản semantic conventions. Tránh ghi password, connection string đầy đủ, literal SQL parameter hoặc dữ liệu nhạy cảm vào attributes.

Nếu dùng Java, OpenTelemetry Java agent có thể tự instrument HTTP client/server và JDBC driver tương thích. Nếu dùng SDK thủ công, cần cấu hình TracerProvider, exporter OTLP, propagator và instrumentation của framework. Tên thư viện và mức hỗ trợ phụ thuộc framework/driver version.

Ví dụ biến môi trường khái niệm cho service `checkout`:

```text
OTEL_SERVICE_NAME=checkout
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=lab
```

Đây là ví dụ OTLP/gRPC. Nếu dùng OTLP/HTTP, endpoint và protocol cần khớp receiver cùng SDK. Xác minh cú pháp của SDK đang dùng; một số SDK có biến endpoint riêng cho traces. Không giả định mọi ứng dụng đều đọc cùng một bộ biến.

## 4. Xác minh Jaeger v2 nhận được OTLP

Jaeger v2 dùng cấu hình theo mô hình OpenTelemetry Collector. Pipeline phải bật OTLP receiver, processor cần thiết và exporter/storage extension phù hợp với distribution. Không sao chép một file cấu hình đầy đủ từ release khác mà chưa kiểm tra component có trong image.

Trước khi chạy request, xác nhận:
1. OTLP/gRPC hoặc OTLP/HTTP receiver đang lắng nghe đúng endpoint và port.
2. Kubernetes Service trỏ tới pod Collector Ready và targetPort đúng.
3. NetworkPolicy, service mesh hoặc firewall cho phép service ứng dụng gửi telemetry.
4. Collector log không báo component thiếu, cấu hình sai hoặc lỗi khởi động.
5. Exporter có thể kết nối storage và Query đọc đúng backend.
6. Jaeger UI/Query truy cập được qua đường đã xác thực.

Cổng 4317 thường dùng cho OTLP/gRPC và 4318 cho OTLP/HTTP, nhưng cấu hình triển khai có thể thay đổi. Kiểm tra Service và receiver thực tế thay vì chỉ dựa vào số cổng mặc định.

## 5. Luồng request mẫu

Giả sử `checkout` cung cấp endpoint tạo đơn thử nghiệm và gọi `inventory` để kiểm tra SKU, sau đó chạy một truy vấn đọc database. Luồng logic:

1. Client gửi HTTP request tới `checkout`.
2. Server instrumentation của `checkout` tạo span server.
3. `checkout` gọi `inventory` qua HTTP; client instrumentation tạo span client và inject trace context.
4. `inventory` extract context, tạo span server cùng trace ID.
5. `inventory` trả kết quả tồn kho; span client ở `checkout` kết thúc.
6. `checkout` truy vấn PostgreSQL; JDBC instrumentation tạo database client span.
7. `checkout` hoàn tất response; span server kết thúc.
8. SDK export các span tới OTLP receiver; Collector xử lý và ghi vào storage.

Ví dụ lệnh gửi request (điều chỉnh URL và payload theo endpoint lab):

```bash
curl -i -X POST http://checkout.lab.example/orders \
  -H "Content-Type: application/json" \
  -H "X-Request-ID: lab-order-001" \
  -d '{"sku":"SKU-LAB-01","quantity":1}'
```

`X-Request-ID` chỉ là mã nghiệp vụ để đối chiếu log; nó không thay thế `traceparent` hay trace ID. Nếu endpoint yêu cầu authentication, dùng credential thử nghiệm được cấp và không ghi token vào báo cáo.

Gửi một request mỗi lần trong bước đầu để dễ tìm trace. Ghi lại timestamp UTC, HTTP status, request ID và service version. Sau khi xác nhận trace mẫu, mới tăng số request để thử tải.

## 6. Theo dõi trace context qua HTTP

W3C Trace Context dùng header `traceparent` để truyền trace ID, parent span ID và flags. Khi `checkout` gọi `inventory`, HTTP client instrumentation inject context hiện tại. Server instrumentation của `inventory` extract context và tạo span server thuộc cùng trace.

Ví dụ cấu trúc header (giá trị minh họa):

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Không tự tạo một header cố định cho mọi request trong production. SDK phải tạo và quản lý context đúng vòng đời. Header minh họa chỉ giúp nhận biết cấu trúc; trace ID và span ID thực tế sẽ thay đổi theo request.

Nếu `inventory` tạo trace ID khác, kiểm tra propagator ở cả hai service, HTTP client custom, ingress/proxy và middleware. Proxy có thể bỏ header nếu cấu hình allowlist không giữ `traceparent`/`tracestate`. Với gRPC, context thường đi qua metadata; với message queue, cần inject/extract context trong message carrier.

## 7. Đọc cây span kỳ vọng

Một trace mẫu có thể có cấu trúc logic như sau:

```mermaid
flowchart TB
    T["checkout: HTTP POST /orders (SERVER)"]
    T --> H["checkout: HTTP inventory check (CLIENT)"]
    H --> I["inventory: HTTP GET /stock (SERVER)"]
    T --> D["checkout: SELECT inventory/order (CLIENT / DB)"]
```

Đây là cây rút gọn. Framework có thể tạo thêm span middleware, serialization, connection acquisition hoặc transaction. Database client span thường là con của span đang thực hiện thao tác DB. Tên operation và attributes phụ thuộc instrumentation cùng semantic conventions.

Trong Jaeger, mở trace và kiểm tra:
- Tất cả span thuộc request có cùng trace ID nếu là luồng đồng bộ có propagation.
- Span server `checkout` bao phủ thời gian xử lý request.
- Span client HTTP nằm trong khoảng thời gian của span server cha.
- Span server `inventory` có parent relationship với lời gọi HTTP từ `checkout`.
- Database span nằm trong khoảng xử lý của `checkout` và có attributes mô tả DB operation.
- Status, exception event và timestamp phản ánh kết quả request.

Không kết luận có duplicate chỉ vì thấy nhiều span cùng tên hoặc cùng service. Một request có thể tạo nhiều thao tác HTTP/SQL hợp lệ. Dùng span ID và parent span ID để phân biệt.

## 8. Tìm trace trong Jaeger UI

Có thể tìm trace theo trace ID nếu ứng dụng hoặc log đã ghi ID. Nếu chưa có trace ID, dùng service, operation và khoảng thời gian hẹp để tìm request mẫu.

Quy trình:
1. Mở Jaeger UI đúng môi trường và backend.
2. Chọn service `checkout`.
3. Chọn operation tương ứng với endpoint tạo đơn.
4. Đặt time range bao quanh thời điểm gửi request, lưu ý timezone.
5. Chạy search và mở trace phù hợp.
6. Đối chiếu trace ID với log hoặc response nếu hệ thống có cung cấp.
7. Kiểm tra các span của `inventory` và database trong trace detail.
8. Lưu trace ID, thời gian và kết quả cần thiết vào ghi chú lab.

Nếu không thấy trace ngay, kiểm tra sampling, SDK export, Collector accepted/refused spans, exporter errors, storage indexing/refresh delay và Query time range. OTLP ACK không đồng nghĩa trace đã có thể tìm kiếm ngay trong UI.

## 9. Đọc waterfall và phân tích thời gian

Waterfall hiển thị span theo trục thời gian. Mỗi span có start time và duration; span con thường nằm trong khoảng thời gian của span cha. Dùng waterfall để xác định thao tác nào chiếm nhiều thời gian, nhưng nhớ rằng các span có thể chạy song song hoặc chồng lấp.

Ví dụ số liệu giả lập:

| Span | Duration | Diễn giải |
|---|---:|---|
| `checkout` server | 420 ms | Tổng thời gian xử lý request |
| HTTP client tới `inventory` | 85 ms | Thời gian gọi downstream theo góc nhìn client |
| `inventory` server | 72 ms | Thời gian xử lý phía service đích |
| Database SELECT | 260 ms | Thời gian client chờ thao tác DB |
| Phần còn lại | Khoảng 75 ms | Logic ứng dụng, middleware và overhead khác, có thể có phần chồng lấp |

Các số liệu chỉ minh họa. Không cộng duration của mọi span một cách máy móc để suy ra tổng latency vì span cha bao gồm span con, và các nhánh song song có thể chồng thời gian.

Nếu database span chiếm phần lớn thời gian của `checkout`, điều đó gợi ý cần xem query plan, index, lock, connection pool hoặc tải database. Trace chỉ cho biết thời gian quan sát ở client; cần database metrics/log/query plan để xác nhận nguyên nhân bên trong DB.

Nếu HTTP client span dài nhưng server span ngắn, phần chênh có thể nằm ở network, proxy, queueing, connection setup hoặc response transfer. Kiểm tra thêm metrics và log của gateway/service mesh.

## 10. Phân tích database span

Database instrumentation có thể ghi các thuộc tính như hệ quản trị, namespace/database, operation, collection/table hoặc query summary tùy semantic conventions và driver. Tên thuộc tính có thể thay đổi theo phiên bản OpenTelemetry; dùng dữ liệu thực tế của SDK thay vì giả định tất cả field đều có mặt.

Khi xem database span, tập trung vào:
- Operation như SELECT, INSERT hoặc UPDATE ở mức không tiết lộ dữ liệu.
- Database system và database name nếu policy cho phép.
- Duration, status và exception event.
- Số lần truy vấn trong một request và pattern N+1.
- Khoảng chờ connection pool nếu instrumentation thể hiện được.
- Tương quan với DB CPU, lock wait, slow query log và execution plan.

Không lưu SQL literal có tham số chứa email, token, địa chỉ hoặc dữ liệu nghiệp vụ nhạy cảm. Ưu tiên query summary hoặc statement đã chuẩn hóa và bỏ literal values. Không thêm toàn bộ connection string hoặc database credentials vào span.

Một span DB dài không tự chứng minh database engine chậm. Thời gian có thể gồm chờ connection, network round trip, proxy, transaction lock hoặc driver processing. Đối chiếu với metric database và pool để phân tách.

## 11. Phân tích lỗi HTTP và database

Chạy một request thành công trước để có baseline. Sau đó tạo các tình huống lỗi an toàn trong môi trường lab:

- HTTP downstream trả 404 cho SKU thử nghiệm không tồn tại.
- Inventory trả 503 có kiểm soát trong môi trường test.
- Database từ chối truy vấn do schema/permission test được thiết kế riêng.
- Database query chậm có giới hạn thời gian và dữ liệu thử nghiệm.

Với mỗi tình huống, kiểm tra:
1. Span nào có status error và exception event?
2. Lỗi xuất hiện ở span client, server hay database?
3. Trace ID có còn nhất quán qua các service?
4. Parent span ID có thể hiện đúng quan hệ gọi?
5. Log ứng dụng có cùng timestamp và request correlation ID không?
6. Collector có nhận và export span lỗi không?

Không cố tình gây lỗi trên database production hoặc chạy query làm khóa bảng. Dùng fixture, schema và tài khoản test có quyền giới hạn. Nếu tạo lỗi có thể gây retry, đặt giới hạn để tránh làm tăng tải.

## 12. Kiểm tra sampling và khả năng thiếu trace

Sampling quyết định trace nào được giữ. Head sampling ở SDK quyết định sớm; tail sampling trong Collector có thể giữ trace theo lỗi hoặc latency sau khi quan sát span. Nếu trace không xuất hiện, không kết luận instrumentation hỏng trước khi kiểm tra policy.

Để lab dễ quan sát, dùng sampling policy đủ cao hoặc giữ toàn bộ trace trong khoảng thử nghiệm ngắn, có kiểm soát. Không tắt sampling trên toàn production chỉ để tìm một request. Nếu dùng tail sampling, đảm bảo span của cùng trace được định tuyến tới sampler phù hợp để quyết định không dựa trên dữ liệu thiếu.

Ghi lại sampling policy, tỷ lệ dự kiến và số span bị dropped/refused. Khi so sánh hai môi trường, kiểm tra policy có giống nhau không; nếu không, số trace hiển thị sẽ không tương đương.

## 13. Kiểm tra Collector pipeline khi trace không xuất hiện

Theo dõi đường telemetry theo thứ tự:

| Tầng | Bằng chứng cần kiểm tra |
|---|---|
| SDK/exporter | OTLP endpoint, protocol, retry, timeout, export errors |
| Receiver | Accepted/refused spans, auth, protocol errors |
| Processor | Batch, memory limiter, filter/sampling decisions |
| Exporter queue | Queue utilization, oldest item age, retry và timeout |
| Storage | Bulk item errors, disk, shard, indexing latency |
| Query | Backend/index prefix, time range, permission và refresh delay |

Jaeger v2 distribution có thể đóng gói các component khác nhau. Kiểm tra receiver, processor và exporter thực tế có trong image, cùng schema cấu hình đúng release. Nếu Collector nhận span nhưng exporter lỗi, trace có thể chưa tới storage. Nếu storage đã ghi nhưng Query đọc backend khác, UI vẫn không tìm thấy trace.

## 14. Bài tập thực hành theo từng bước

**Bài tập A — trace thành công xuyên HTTP và database**

1. Gửi một request tạo đơn với SKU test tồn tại.
2. Tìm trace theo `checkout` và time range.
3. Ghi trace ID và xác định span server của `checkout`.
4. Xác định span client HTTP và span server của `inventory`.
5. Xác định database span và operation tương ứng.
6. Ghi duration, status và parent relationship.
7. Giải thích span nào chiếm nhiều thời gian nhất và dữ kiện nào hỗ trợ nhận định.

**Bài tập B — propagation bị mất**

1. Trong môi trường lab, cấu hình một test client hoặc service không inject trace context.
2. Gửi request qua `checkout` tới `inventory`.
3. Tìm các trace được tạo ở hai phía.
4. So sánh trace ID và parent span ID.
5. Bật lại propagator/instrumentation và chạy lại.
6. Xác nhận các span thuộc cùng trace sau khi sửa.

**Bài tập C — database chậm**

1. Dùng một query test có độ trễ được kiểm soát trong database lab.
2. Gửi request tạo đơn và tìm trace.
3. Đo database span so với HTTP span và span server tổng.
4. Kiểm tra database metrics hoặc execution plan.
5. Đề xuất một thay đổi có thể kiểm chứng, ví dụ index phù hợp hoặc giảm số lần truy vấn.
6. Chạy lại cùng request và so sánh trace trước/sau.

**Bài tập D — downstream HTTP lỗi**

1. Làm `inventory` trả lỗi test có kiểm soát.
2. Gửi request qua `checkout`.
3. Tìm span client và server có status lỗi.
4. Kiểm tra exception event và log correlation.
5. Khôi phục service và xác nhận trace mới thành công.

## 15. Ghi lại kết quả và bằng chứng

Mỗi lần chạy lab nên ghi:
- Mã bài test và request ID nghiệp vụ.
- Timestamp UTC, môi trường, namespace và service version.
- Trace ID và các span ID quan trọng.
- Service/operation, duration, status và parent relationship.
- Database system/operation đã được redact.
- Collector accepted/refused/exported spans và queue status.
- Sampling policy tại thời điểm chạy.
- Ảnh hoặc link trace trong hệ thống có quyền truy cập phù hợp.
- Nhận định bottleneck và bằng chứng đối chiếu từ metric/log/database.

Không đưa token, cookie, connection string, SQL parameter nhạy cảm hoặc payload người dùng vào báo cáo lab. Trace ID có thể mở dữ liệu qua Jaeger Query; chia sẻ theo quyền truy cập của môi trường.

## 16. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra tiếp theo |
|---|---|---|
| Chỉ thấy span `checkout` | Client/server instrumentation downstream thiếu hoặc propagation mất | `traceparent`, propagator, HTTP client/server instrumentation |
| `inventory` có trace ID khác | Context không được extract hoặc service tạo root span mới | Header/metadata ở ranh giới, SDK config |
| Có HTTP span nhưng thiếu DB span | JDBC/driver chưa instrument hoặc thao tác DB chạy ngoài context | Agent/SDK compatibility, datasource/driver instrumentation |
| Có span nhưng không thấy trong UI | Sampling, export lỗi, storage hoặc Query mismatch | Collector metrics/logs, backend, index prefix, time range |
| DB span dài bất thường | Query, lock, pool wait, network hoặc driver | DB metrics, query plan, connection pool |
| Trace thiếu ngẫu nhiên theo pod | Config drift, agent version khác hoặc NetworkPolicy | Pod revision, env, image digest, endpoints |
| Có nhiều span tương tự | Instrumentation chồng lặp hoặc nhiều thao tác hợp lệ | Span ID, parent ID, instrumentation source |
| Trace tới chậm | Batch timeout, exporter queue, consumer lag hoặc storage refresh | Queue age, retry, indexing latency |

Đi từ ứng dụng tới Collector, storage rồi Query; tránh thay nhiều cấu hình cùng lúc. Với mỗi giả thuyết, chọn một phép kiểm tra có thể bác bỏ hoặc xác nhận.

## 17. Checklist hoàn thành bài thực hành

- [ ] `checkout` và `inventory` có `service.name` ổn định.
- [ ] HTTP server/client instrumentation hoạt động ở hai service.
- [ ] W3C trace context được inject và extract qua lời gọi HTTP.
- [ ] Database driver được instrument và tạo span cho thao tác SQL.
- [ ] Ứng dụng gửi OTLP tới đúng Jaeger v2/Collector endpoint.
- [ ] Collector nhận, xử lý và export span không có lỗi bất thường.
- [ ] Jaeger Query tìm được trace theo trace ID hoặc service/time range.
- [ ] Trace có span server, HTTP client/server và database như kỳ vọng.
- [ ] Parent relationship và duration được giải thích đúng.
- [ ] Sampling policy và giới hạn dữ liệu được ghi lại.
- [ ] Có một test lỗi HTTP hoặc database trong môi trường lab.
- [ ] Nhận định bottleneck được đối chiếu bằng log/metrics/database evidence.
- [ ] Báo cáo không chứa credential, PII hoặc SQL literal nhạy cảm.

## 18. Kết quả mong đợi

Sau bài thực hành, bạn có thể mở một trace duy nhất và lần theo request từ `checkout` sang `inventory`, rồi tới thao tác database. Trace ID cho biết các span thuộc cùng request; span ID và parent span ID thể hiện quan hệ; waterfall cho biết thời gian từng thao tác; status và exception event cho thấy lỗi xảy ra ở đâu. Bạn cũng biết cách phân biệt lỗi propagation với sampling hoặc lỗi export/storage.

Jaeger v2 cung cấp góc nhìn xuyên service khi instrumentation và context propagation được cấu hình đúng. Để phân tích một request có cả HTTP và database, hãy bắt đầu từ một request test có thể tái hiện, xác nhận trace ID qua từng service, đọc span client/server và database, rồi đối chiếu duration với metric và log của hệ thống phụ thuộc. Một trace cho thấy vị trí thời gian bị tiêu tốn; dữ liệu từ HTTP gateway và database mới giúp xác nhận nguyên nhân sâu hơn.
