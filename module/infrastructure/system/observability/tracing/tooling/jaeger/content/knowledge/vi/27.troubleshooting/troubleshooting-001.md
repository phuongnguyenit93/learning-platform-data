# Khoanh vùng theo chuỗi SDK–mạng–receiver–pipeline–storage–query–UI

Khi một trace không xuất hiện trong Jaeger, chỉ nhìn vào giao diện thường không đủ để xác định lỗi. Trace có thể chưa được SDK tạo, exporter không gửi được, request bị chặn trên mạng, receiver từ chối, Collector pipeline drop dữ liệu, storage ghi thất bại, Query Service đọc sai backend hoặc UI không hiển thị đúng response. Cần lần theo đường đi của telemetry từ ứng dụng đến màn hình, xác minh từng chặng bằng một trace ID có thể kiểm soát.

Bài này xây dựng quy trình khoanh vùng cho Jaeger v2 theo chuỗi **SDK → mạng → receiver → pipeline → storage → query → UI**. Mỗi chặng có tín hiệu thành công, bằng chứng cần thu thập, lỗi thường gặp và bước kiểm tra tiếp theo. Mục tiêu là tìm được hop đầu tiên mà dữ liệu không còn đi tiếp, thay vì thay đổi đồng thời nhiều cấu hình và làm mất dấu nguyên nhân.

Jaeger v2 sử dụng mô hình component dựa trên OpenTelemetry Collector. Receiver, processor, exporter, extension, storage và cách expose Query Service có thể khác nhau theo distribution, phiên bản build và deployment. Tên component, metric, port, API path và cấu hình ví dụ trong bài cần được đối chiếu với image/config đang chạy. Không giả định mọi bản Jaeger v2 đều có cùng receiver, exporter hoặc metric name.

## 1. Nhìn toàn bộ đường đi của trace

Một đường đi điển hình:

~~~text
Application
  |
  | OpenTelemetry SDK
  | create spans, propagate context
  v
SDK exporter / local batch
  |
  | OTLP gRPC or OTLP HTTP
  v
Network / DNS / TLS / proxy / service
  |
  v
Jaeger v2 OTLP receiver
  |
  v
Collector pipeline
  | receivers
  | processors
  | exporters
  v
Storage backend
  |
  v
Jaeger Query Service
  |
  | API response
  v
Jaeger UI
~~~

Mỗi chặng trả lời một câu hỏi riêng:

| Chặng | Câu hỏi cần xác minh | Bằng chứng chính |
|---|---|---|
| SDK | Span có được tạo và export không? | SDK diagnostics, exporter result, local span count |
| Mạng | Request có tới đúng receiver không? | DNS, TCP, TLS, proxy/service logs |
| Receiver | OTLP payload có được nhận không? | Receiver accepted/refused, protocol response |
| Pipeline | Span có qua processor và exporter không? | Pipeline metrics, drop/error counters, component logs |
| Storage | Trace có được ghi bền vững không? | Write success/failure, backend health, trace lookup |
| Query | Query Service có đọc đúng storage và trả trace không? | API status/body, query logs, backend config |
| UI | Browser có gọi API và render response đúng không? | Browser network, console, selected time range/filter |

Lỗi đầu tiên trên chuỗi thường là nơi cần xử lý. Ví dụ, nếu receiver không có request thì thay đổi index mapping không giúp ích; nếu API trả trace đầy đủ nhưng UI không hiện, tăng SDK exporter queue không giải quyết vấn đề.

## 2. Dùng trace ID canary làm điểm neo

Một trace ID xác định giúp so sánh bằng chứng giữa các hệ thống. Tạo một request kiểm thử có thể nhận diện, ghi lại trace ID, thời điểm UTC, service name, operation và môi trường. Nếu ứng dụng không cho phép chỉ định trace ID, lấy ID từ log hoặc response context sau khi request chạy.

Một canary hữu ích nên:

- Gửi qua cùng SDK/exporter và network path với traffic cần kiểm tra.
- Có service.name và environment rõ ràng.
- Có root span cùng ít nhất một child span để kiểm tra parent-child.
- Có một attribute an toàn, dễ nhận diện, ví dụ diagnostic.run_id.
- Dùng dữ liệu tổng hợp, không chứa customer data hoặc secret.
- Được gửi với tần suất thấp, có giới hạn và sampling policy đã biết.
- Có thể truy vấn lại bằng trace ID.

Ví dụ log ứng dụng:

~~~text
event=trace_canary
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
service.name=checkout-api
environment=staging
diagnostic.run_id=canary-2026-12-09-001
timestamp=2026-12-09T03:15:00Z
~~~

Trace ID trên chỉ là giá trị minh họa. Khi thực hành, dùng ID thực được sinh từ request của môi trường test.

### Ghi lại mốc thời gian theo UTC

Ghi thời điểm:

1. Request bắt đầu.
2. SDK kết thúc root span hoặc flush batch.
3. Collector nhận request.
4. Exporter publish/ghi thành công.
5. Storage xác nhận write.
6. Query API lần đầu trả trace.
7. UI hiển thị trace.

Các mốc này giúp đo ingestion delay và xác định hop gây chậm. Đồng bộ clock của application, collector, broker và storage; nếu clock lệch, log correlation có thể dẫn tới kết luận sai.

## 3. Quy trình khoanh vùng nhanh

Khi có báo cáo “trace không thấy trong Jaeger”, thực hiện theo thứ tự:

1. Xác nhận trace ID, service, environment và time range.
2. Kiểm tra SDK có tạo span và exporter có thử gửi.
3. Kiểm tra DNS, route, port, TLS và proxy từ đúng workload.
4. Kiểm tra receiver có nhận request và trả lỗi protocol nào.
5. Kiểm tra từng processor và exporter trong pipeline.
6. Kiểm tra storage write, backend health và dữ liệu đã persist.
7. Gọi Query API trực tiếp bằng đúng endpoint/auth.
8. Nếu API trả trace, kiểm tra browser network và UI filters.
9. Đối chiếu một trace canary thành công với trace bị lỗi.
10. Chỉ thay đổi cấu hình ở hop đã có bằng chứng lỗi; sau thay đổi chạy lại canary.

Không bắt đầu bằng restart toàn bộ stack. Restart có thể xóa log tạm, làm thay đổi queue/offset và che mất dấu hiệu của lỗi ban đầu.

## 4. Phân loại triệu chứng trước khi điều tra

| Triệu chứng | Nhóm nghi vấn đầu tiên |
|---|---|
| Không có span trong log ứng dụng | Instrumentation hoặc sampling SDK |
| Span có trong SDK nhưng export error | Exporter, endpoint, auth hoặc network |
| Collector không thấy request | DNS, route, proxy, listener hoặc port |
| Receiver báo refused/invalid | Protocol, payload, auth, limit hoặc receiver config |
| Receiver accepted nhưng pipeline drop | Processor, filter, memory limiter hoặc routing |
| Exporter lỗi liên tục | Storage/Kafka/network downstream hoặc auth |
| Storage khỏe nhưng trace không query được | Write path, index/schema, tenant hoặc time range |
| Query API trả 404/empty | Trace chưa persist, sai backend, sai ID hoặc query scope |
| Query API trả dữ liệu nhưng UI trống | Browser, UI config, filter, API route hoặc parsing |
| Trace thiếu một số span | Sampling, propagation, partial export hoặc dropped batches |
| Trace xuất hiện rất muộn | Queue, retry, Kafka lag, storage indexing hoặc query delay |

Triệu chứng chỉ giúp chọn nơi bắt đầu. Hãy xác minh bằng dữ liệu của chính trace ID đang điều tra.

## 5. Hop 1 — kiểm tra OpenTelemetry SDK

SDK là nơi span được tạo, gắn context và chuyển cho exporter. Nếu SDK không tạo span, các tầng phía sau không thể tự khôi phục dữ liệu chưa từng được gửi.

### Xác minh instrumentation

Kiểm tra:

- Tracer provider đã được khởi tạo trước khi instrument ứng dụng.
- Instrumentation library được đăng ký đúng với framework/client.
- Root span được tạo cho request cần quan sát.
- Child span được tạo tại các thao tác downstream quan trọng.
- service.name có giá trị ổn định.
- Resource attributes phản ánh đúng service version và environment.
- Span kết thúc đúng lúc, không bị bỏ quên do code path không gọi End().
- Exception/status được ghi theo semantics phù hợp.

Nếu chỉ có một span root, có thể instrumentation chưa bao phủ database/client hoặc context không được truyền sang thư viện downstream. Đừng kết luận Jaeger làm mất span khi SDK chưa tạo chúng.

### Kiểm tra sampling ở SDK

Sampling có thể quyết định span/trace nào được ghi hoặc export. Kiểm tra:

- Sampler được cấu hình ở SDK hay ở Collector.
- Parent-based sampler có nhận đúng parent context không.
- Sampling probability/rule có loại trace canary không.
- Có head sampling ở SDK và tail sampling downstream cùng lúc không.
- Sampling decision có nhất quán giữa các service không.

Với head sampling, trace có thể bị loại trước khi gửi OTLP. Với tail sampling, Collector cần nhận đủ dữ liệu liên quan trước khi quyết định; cấu hình sai hoặc thiếu trace affinity có thể làm trace không đầy đủ. Ghi rõ sampling policy trong incident notes.

### Kiểm tra exporter và batch processor trong SDK

SDK thường batch span trước khi export. Một số lỗi thường gặp:

- Endpoint sai hoặc có path không phù hợp với protocol.
- Dùng OTLP/gRPC nhưng cấu hình URL cho HTTP, hoặc ngược lại.
- Export timeout quá ngắn.
- Batch queue đầy khi downstream chậm.
- Retry/backoff không đủ hoặc process kết thúc trước khi flush.
- Shutdown hook không gọi force flush/shutdown theo hướng dẫn SDK.
- TLS certificate hoặc token không hợp lệ.

Kiểm tra log exporter và diagnostic hooks theo ngôn ngữ/runtime. Không bật debug logging vô hạn trong production vì có thể tạo lượng log lớn hoặc lộ metadata nhạy cảm.

### OTLP gRPC và OTLP HTTP

OTLP hỗ trợ gRPC và HTTP/protobuf. Client và receiver phải thống nhất:

| Thuộc tính | OTLP gRPC | OTLP HTTP |
|---|---|---|
| Transport | HTTP/2 | HTTP/1.1 hoặc HTTP/2 tùy triển khai |
| Endpoint | Host/port của gRPC receiver | Base URL và path theo OTLP HTTP |
| Response | gRPC status | HTTP status |
| Proxy | Phải hỗ trợ gRPC/HTTP2 | Cần giữ đúng path và content type |
| Kiểm tra | gRPC health/tooling/log | curl hoặc HTTP client |

Không suy ra protocol chỉ từ port number. Kiểm tra receiver config và exporter config thực tế. Một cổng có thể được map qua Service/Ingress sang port khác.

### Kết quả mong đợi ở SDK

Sau khi gửi canary:

- Ứng dụng tạo được root span.
- Trace ID xuất hiện trong log hoặc context.
- Exporter không báo permanent error.
- Batch được flush trước khi process kết thúc.
- Số span exported tăng tương ứng.

Nếu SDK báo export thành công nhưng collector không nhận, chuyển sang kiểm tra network và receiver. Export success có thể chỉ có nghĩa request được chấp nhận ở tầng transport; cần kiểm tra tiếp accepted/refused ở receiver.

## 6. Hop 2 — kiểm tra mạng từ đúng workload

Không kiểm tra kết nối từ laptop rồi kết luận Pod ứng dụng cũng kết nối được. DNS, NetworkPolicy, service mesh sidecar, proxy, route và certificate có thể khác giữa các network namespace.

### Xác minh endpoint

Ghi lại:

- Hostname mà SDK sử dụng.
- Port đích.
- Protocol OTLP.
- Service/Ingress/Gateway đích.
- TLS hay plaintext.
- Có proxy hoặc service mesh sidecar không.
- Namespace và Pod nguồn.
- NetworkPolicy áp dụng cho source/destination.

So sánh endpoint cấu hình trong SDK với listener thực tế của receiver. Với Kubernetes, phân biệt containerPort, Service port, targetPort, NodePort và Ingress route.

### DNS và service discovery

Kiểm tra DNS từ Pod ứng dụng:

~~~bash
kubectl exec -n <APP_NAMESPACE> <APP_POD> -- nslookup <OTLP_HOST>
~~~

Nếu image không có nslookup, dùng ephemeral debug container hoặc công cụ DNS có sẵn được phê duyệt. Kiểm tra kết quả A/AAAA, search domain và thời gian phân giải. Với service Kubernetes, xác nhận Service tồn tại trong namespace và selector trỏ đúng Pod.

DNS thành công chỉ xác minh tên phân giải được; nó không chứng minh route hoặc listener hoạt động.

### TCP và port reachability

Từ đúng Pod hoặc debug container trong cùng network boundary, thử mở TCP tới host/port. Dùng nc, curl hoặc công cụ phù hợp với image. Nếu TCP timeout:

- Kiểm tra NetworkPolicy egress ở namespace nguồn.
- Kiểm tra NetworkPolicy ingress ở namespace đích.
- Kiểm tra firewall/security group.
- Kiểm tra Service selector và EndpointSlice.
- Kiểm tra receiver có bind đúng interface/port.
- Kiểm tra service mesh authorization/routing.

Nếu TCP refused, có thể không có listener, Service trỏ sai targetPort hoặc Pod chưa ready. Nếu timeout, thường cần kiểm tra route/filter/firewall trước.

### TLS và mTLS

TLS lỗi có thể xuất hiện dưới dạng handshake failure, unknown authority, hostname mismatch hoặc certificate expired. Kiểm tra:

- CA bundle mà client tin cậy.
- SAN/hostname của server certificate.
- Certificate chain đầy đủ.
- Thời hạn certificate và clock.
- Client certificate nếu dùng mTLS.
- SNI và TLS termination ở proxy/ingress.
- TLS mode giữa từng hop.

Không tắt certificate verification như giải pháp lâu dài. Nếu cần phép thử tạm thời trong lab, ghi rõ đây chỉ là phép thử cô lập để phân biệt lỗi trust chain; khôi phục verify ngay sau đó.

### Proxy và service mesh

Proxy có thể:

- Không hỗ trợ HTTP/2/gRPC upstream.
- Rewrite sai OTLP HTTP path.
- Loại bỏ authorization metadata/header.
- Đặt request body limit quá thấp.
- Timeout trước khi batch export hoàn tất.
- Route tới receiver khác environment.
- Chặn certificate hoặc SNI.

Đối chiếu access log của proxy với timestamp và source workload. Nếu request không có ở proxy, lỗi nằm trước proxy hoặc SDK chưa gửi. Nếu proxy ghi upstream reset/timeout, kiểm tra kết nối từ proxy đến receiver.

## 7. Hop 3 — kiểm tra OTLP receiver

Receiver là điểm đầu tiên trong Jaeger v2/Collector pipeline nhận OTLP. Cần xác minh receiver đang chạy, listener đúng protocol và request có được chấp nhận.

### Kiểm tra cấu hình receiver

Đối chiếu:

- Receiver type có hỗ trợ OTLP protocol client dùng không.
- gRPC/HTTP listener đã được bật.
- Endpoint bind đúng interface.
- Port và Service mapping chính xác.
- TLS/authenticator được gắn vào đúng receiver nếu cần.
- Resource limit/request size phù hợp.
- Receiver có nằm trong traces pipeline được bật không.

Trong Collector configuration, khai báo receiver chưa chắc đã làm nó hoạt động; receiver cần được tham chiếu trong service.pipelines. Tương tự, extension cần được khai báo và bật trong service nếu component yêu cầu.

### Quan sát accepted và refused

Tìm metric receiver hoặc telemetry nội bộ có thể cho biết:

- Số spans accepted.
- Số spans refused.
- Request count và request errors.
- Payload decode/validation failures.
- Queue/receiver backpressure nếu component expose.

Tên metric thay đổi theo Collector version và distribution. Kiểm tra endpoint metrics thực tế và tài liệu của component; không copy metric name từ một bản build khác mà không xác minh.

### Diễn giải response OTLP

Với OTLP/gRPC, kiểm tra gRPC status và message. Với OTLP/HTTP, kiểm tra HTTP status cùng response body theo protocol. Một request thành công ở HTTP/TCP không đồng nghĩa mọi span đã được pipeline persist; response chỉ xác nhận hành vi của receiver/export path tại mức protocol được định nghĩa.

Nếu receiver trả invalid argument hoặc decode error:

- Xác minh client và server dùng schema/protocol tương thích.
- Kiểm tra payload encoding và content type.
- Kiểm tra kích thước batch.
- Kiểm tra resource/span field không hợp lệ.
- Kiểm tra proxy có làm biến đổi body không.

Nếu receiver trả unauthenticated/permission denied, kiểm tra token, certificate, audience, issuer và policy của đúng receiver.

### Receiver không có request

Nếu SDK báo export nhưng receiver không ghi nhận request:

1. So sánh endpoint thực tế từ SDK.
2. Kiểm tra DNS/Service/EndpointSlice.
3. Kiểm tra proxy access log.
4. Kiểm tra receiver listener và port mapping.
5. Kiểm tra network policy/firewall.
6. Kiểm tra request có đến một replica hoặc cluster khác không.

Tránh scale receiver khi request chưa tới receiver; scale không sửa được DNS hoặc route sai.

## 8. Hop 4 — kiểm tra Collector pipeline

Receiver accepted chỉ có nghĩa dữ liệu đã qua cửa nhận. Processor có thể biến đổi, lọc, sample, batch, giới hạn hoặc drop dữ liệu trước khi exporter ghi xuống backend.

### Đọc pipeline theo thứ tự

Một pipeline traces khái niệm:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

Đây là pipeline minh họa để giải thích luồng, không phải cấu hình production đầy đủ hoặc bảo đảm tương thích với mọi Jaeger v2 distribution. Exporter debug chỉ phù hợp kiểm tra có kiểm soát; không thay storage exporter đang dùng.

Đọc cấu hình runtime đã được mount/parse, không chỉ đọc file trong repository. Pod có thể đang chạy revision cũ do ConfigMap chưa rollout hoặc Helm release chưa được áp dụng.

### Kiểm tra processor theo thứ tự

Với mỗi processor, hỏi:

1. Có điều kiện filter/drop không?
2. Có đổi resource attributes hoặc span attributes không?
3. Có sampling decision không?
4. Có memory limiter từ chối dữ liệu không?
5. Có batch queue đầy hoặc timeout không?
6. Có tail sampling chờ đủ trace hay loại trace không?
7. Processor có metric/log thể hiện accepted/refused/dropped không?

Một processor có thể xử lý thành công một phần dữ liệu nhưng drop phần khác. So sánh accepted, refused, dropped và output counts qua các thành phần nếu có metric.

### Filter và transform

Kiểm tra filter expression có vô tình loại:

- Service name mới.
- Environment hoặc namespace.
- Span kind cụ thể.
- Operation name.
- Attribute thiếu hoặc đổi kiểu.
- Status code.
- Trace có parent context không hợp lệ.

Nếu dùng transform processor, xác minh tên resource/attribute sau biến đổi. UI search có thể lọc theo service.name khác với giá trị gốc nếu processor rewrite resource.

### Memory limiter và backpressure

Khi memory vượt giới hạn, processor có thể từ chối dữ liệu để bảo vệ process. Theo dõi:

- Memory usage và limit.
- Refused spans.
- GC pressure hoặc restart/OOMKilled.
- Exporter queue size/capacity.
- Batch size và flush latency.

Tăng memory limit không phải lúc nào cũng đúng nếu container limit, node capacity hoặc exporter throughput là bottleneck. Xác định thành phần gây áp lực trước khi thay đổi.

### Batch processor

Batching gom span thành request lớn hơn để tăng hiệu quả. Batch quá lớn có thể vượt request size, tăng memory hoặc bị proxy/backend từ chối. Batch timeout dài làm trace xuất hiện chậm hơn nhưng không nhất thiết mất dữ liệu.

So sánh batch size, timeout, exporter queue và receiver max request size. Không giảm batch size một cách tùy tiện nếu downstream đang bị nghẽn; điều đó có thể tăng số request và overhead.

### Tail sampling

Tail sampling quyết định sau khi thu thập trace, thường cần đủ span của trace trước khi quyết định giữ/bỏ. Kiểm tra:

- Sampling processor có nhận đủ span từ mọi service không.
- Trace ID affinity/partitioning có giữ các span của cùng trace về cùng collector instance không.
- Decision wait và expected new traces có phù hợp với latency của workload không.
- Memory/storage buffer có đủ cho số trace đang chờ không.
- Policy có loại trace canary hoặc error trace không.
- Decision cache và late-arriving spans được xử lý thế nào.

Nếu span của cùng trace đến các collector khác nhau, tail sampler có thể ra quyết định trên dữ liệu không đầy đủ. Kiểm tra routing/load balancing và thiết kế trace-aware trước khi điều chỉnh policy.

### Routing và exporter

Một pipeline có thể route theo resource attribute, tenant hoặc service. Xác minh canary đang đi đến exporter đúng. Có thể receiver nhận dữ liệu nhưng exporter route tới storage khác hoặc pipeline không có exporter phù hợp.

Kiểm tra exporter:

- Endpoint/backend chính xác.
- Authentication và TLS.
- Queue và retry.
- Timeout.
- Throttling hoặc rate limit.
- Partial success và rejected spans.
- Storage response errors.

Không coi log “export request sent” là bằng chứng write đã hoàn tất. Tìm response hoặc metric xác nhận exporter thành công.

## 9. Hop 5 — kiểm tra storage backend

Storage là nơi trace phải được lưu để Query Service đọc lại. Lỗi có thể nằm ở connectivity, authentication, capacity, schema, indexing hoặc write semantics.

### Kiểm tra kết nối và danh tính

Xác minh từ đúng Pod Jaeger/ingester:

- DNS và endpoint storage.
- TCP/TLS connectivity.
- CA, certificate và hostname.
- Username/password, token hoặc workload identity.
- Role có quyền ghi vào index/table/bucket cần thiết.
- NetworkPolicy/firewall giữa ingester và backend.

Không thử credential bằng cách đưa secret lên command line hoặc ticket. Dùng secret reference và log đã redact.

### Kiểm tra capacity và health

Theo dõi theo backend:

- CPU, memory và disk.
- Disk watermark hoặc volume capacity.
- Rejected writes, bulk failures hoặc write queue.
- Shard/table/partition health.
- Replication lag.
- Connection pool saturation.
- Write latency và timeout.
- Compaction/merge/indexing backlog.

Storage có thể trả lỗi do hết dung lượng hoặc quá tải dù network vẫn thông. Tăng exporter retry khi backend đã quá tải có thể làm queue và memory tăng thêm.

### Kiểm tra schema và index

Với backend có index/schema:

- Index/template/mapping có tồn tại không.
- Field type có xung đột sau thay đổi attribute không.
- Tên index hoặc data stream có khớp ngày/environment không.
- Backend version có hỗ trợ mapping/query được sử dụng không.
- Migration hoặc rollover có hoàn tất không.
- Có lỗi rejected document do field quá dài hoặc sai kiểu không.

Đừng xóa index hoặc thay mapping trong lúc điều tra chỉ để thử. Trước thay đổi schema, cần hiểu phạm vi dữ liệu và có backup theo quy trình backend.

### Ghi thành công nhưng chưa truy vấn thấy

Một số backend cần thời gian refresh/index hoặc có visibility delay. Kiểm tra write acknowledgement, indexing/refresh delay và query semantics. Phân biệt:

- Record đã được nhận vào buffer.
- Write đã được xác nhận.
- Data đã searchable.
- Query Service đọc đúng index/tenant.

Chỉ xác nhận trace tồn tại khi query bằng trace ID trả đúng payload trong backend/query path thực tế.

## 10. Hop 6 — kiểm tra Query Service và API

Nếu storage đã có trace nhưng UI không thấy, gọi Query API trực tiếp giúp tách lỗi backend/query khỏi lỗi browser.

### Xác minh Query Service

Kiểm tra:

- Query Service đang chạy và ready.
- Endpoint kết nối tới đúng storage cluster/database.
- Storage credentials có quyền đọc.
- Index/table prefix, tenant và environment đúng.
- Query Service version tương thích với storage schema.
- API route được expose qua đúng gateway/ingress.
- Authentication và authorization hợp lệ.

Một lỗi cấu hình phổ biến là ingest ghi vào một storage cluster nhưng Query Service đọc cluster khác. So sánh endpoint, namespace, secret reference và deployment revision của cả hai phía.

### Truy vấn trace ID trực tiếp

Đường dẫn API và schema phụ thuộc Jaeger release. Dùng OpenAPI contract hoặc API documentation đúng phiên bản đang chạy để xác định operation lấy trace theo ID. Không đoán endpoint từ một phiên bản khác.

Ví dụ minh họa:

~~~bash
curl --fail-with-body \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <TOKEN>' \
  'https://tracing.example.internal/<TRACE_LOOKUP_PATH>/<TRACE_ID>'
~~~

TRACE_LOOKUP_PATH là placeholder, phải thay bằng path trong API contract của deployment. Nếu API không dùng bearer token, bỏ header theo auth scheme thực tế. Không đặt token trong URL và không lưu secret trong shell history.

Ghi nhận:

- HTTP status hoặc gRPC status.
- Request ID/correlation ID.
- Response body đã redact.
- Trace ID được truy vấn.
- Query Service instance và backend target.
- Thời điểm request.

### Diễn giải kết quả

| Kết quả | Hướng kiểm tra |
|---|---|
| 200 và trace có spans | Query path hoạt động; điều tra UI |
| 200 nhưng trace rỗng | Sai ID, trace chưa searchable, tenant/filter hoặc API semantics |
| 404 | Path/route hoặc trace lookup semantics; kiểm tra API version |
| 401 | Credential thiếu/hết hạn/sai audience |
| 403 | Principal hợp lệ nhưng không đủ quyền |
| 429 | Rate limit hoặc query capacity |
| 5xx | Query Service hoặc storage backend lỗi |
| Timeout | Backend query chậm, network hoặc timeout config |

Không kết luận 404 luôn có nghĩa trace không tồn tại. Gateway có thể rewrite path, API có thể dùng semantics khác hoặc authorization layer có thể che giấu resource.

## 11. Hop 7 — kiểm tra Jaeger UI

Khi Query API trả đúng trace nhưng UI không hiển thị, tập trung vào browser, UI config và query parameters.

### Kiểm tra filter và time range

- Chọn đúng service.
- Chọn đúng operation.
- Đặt time range bao phủ timestamp của trace.
- Xóa tag/filter không cần thiết.
- Kiểm tra timezone và clock.
- Tìm theo trace ID trực tiếp nếu UI hỗ trợ.
- Xác nhận environment/tenant đang chọn.

Trace có thể được query thành công nhưng bị ẩn do time range hoặc service filter. Một trace vừa ingest có thể chưa xuất hiện trong search list ngay lập tức, dù lookup theo ID đã hoạt động.

### Browser Network

Mở Developer Tools → Network và kiểm tra:

- Request API nào được gửi khi search/open trace.
- Request URL và query parameters.
- HTTP status.
- Response body và content type.
- CORS/preflight.
- Redirect hoặc auth challenge.
- Request bị block, cancelled hoặc timeout.

Nếu response API có trace nhưng UI trống, kiểm tra parsing/schema mismatch hoặc JavaScript error. Nếu request không tới Query Service, xem UI base path, reverse proxy rewrite và auth session.

### Browser Console

Tìm:

- JavaScript exception.
- JSON parse error.
- CORS error.
- CSP violation.
- Mixed content.
- Failed resource load.
- UI/API version mismatch.

Không đưa cookie, bearer token hoặc nội dung trace nhạy cảm vào ảnh chụp/log chia sẻ. Redact trước khi gửi cho nhóm khác.

## 12. Kiểm tra propagation khi trace thiếu span

Trace có thể tồn tại nhưng thiếu span ở một service. Khi đó cần kiểm tra context propagation xuyên qua HTTP, gRPC, queue hoặc async boundary.

### W3C Trace Context

Các service thường truyền context qua header traceparent và có thể có tracestate. Kiểm tra:

- Client inject header trước khi gửi request.
- Server extract header khi nhận request.
- Proxy không xóa hoặc rewrite sai header.
- Middleware instrumentation được cài ở cả client và server.
- Context không bị thay bằng root context mới giữa chuỗi.
- Async consumer lấy context từ message metadata nếu framework hỗ trợ.

Một child span không có parent liên kết có thể là trace mới do propagation bị mất. So sánh trace ID ở log client và server để xác định điểm context bị đứt.

### HTTP và gRPC

Với HTTP, kiểm tra header propagation qua gateway/load balancer. Với gRPC, kiểm tra metadata interceptor ở client/server. Với message queue, kiểm tra cách inject/extract context vào message headers/attributes.

Không tự truyền toàn bộ baggage chứa dữ liệu nhạy cảm. Chỉ propagate context cần thiết và áp dụng giới hạn kích thước.

### Async và batch jobs

Trace của producer và consumer có thể dùng span link thay vì parent-child trực tiếp. Không kết luận propagation lỗi chỉ vì UI không hiển thị một cây span duy nhất. Kiểm tra semantics của instrumentation và links trong trace data.

## 13. Kiểm tra sampling và trace completeness

Sampling là nguyên nhân phổ biến khiến một số trace hoặc span không xuất hiện:

- SDK head sampler loại toàn bộ trace trước export.
- Parent-based sampler giữ/bỏ theo parent decision.
- Collector filter processor drop span.
- Tail sampling policy loại trace theo status/latency/attribute.
- Tail sampling nhận span không đầy đủ do routing hoặc timeout.
- Sampling decision khác nhau giữa các service.

Để khoanh vùng:

1. Tạo canary có sampling policy dự kiến giữ lại.
2. Ghi lại sampler type và probability/rules.
3. So sánh SDK exported count với receiver accepted count.
4. Kiểm tra processor drop/refused metrics.
5. Kiểm tra tail sampler decision metrics/logs.
6. So sánh span count trong trace với instrumentation expectation.

Không tăng sampling rate toàn production chỉ để debug một trace. Có thể tạo canary service hoặc rule tạm thời có phạm vi nhỏ, thời hạn rõ ràng và được kiểm soát.

## 14. Kiểm tra mất dữ liệu trong queue và batch

Queue nằm ở SDK exporter, Collector exporter hoặc message broker. Mỗi queue có capacity và retry semantics riêng.

Các dấu hiệu:

- Queue size tăng liên tục.
- Queue capacity chạm giới hạn.
- Send failures/retries tăng.
- Export timeout.
- Process restart/OOM.
- Broker consumer lag.
- Shutdown trước khi flush.

Kiểm tra queue ở từng tầng, không chỉ queue cuối. Một SDK queue đầy có thể drop span trước khi Collector thấy request; Kafka lag có thể làm trace xuất hiện muộn sau khi receiver và pipeline đã hoạt động.

Nếu có Kafka:

- Kiểm tra producer publish errors.
- Kiểm tra broker health, leader và ISR.
- Kiểm tra consumer group lag theo partition.
- Kiểm tra retention headroom.
- Kiểm tra offset commit semantics.
- Kiểm tra ingester storage write success.

Lag bằng zero không chứng minh trace đã được persist; consumer có thể commit offset theo semantics riêng trong khi downstream write thất bại. Xác minh trace ID qua storage/query.

## 15. Metrics và log cần thu thập ở từng hop

Tên metric chính xác phụ thuộc SDK, Collector version, Jaeger distribution và exporter. Bảng sau là nhóm tín hiệu cần tìm, không phải danh sách tên metric đảm bảo có sẵn:

| Hop | Metrics | Logs/events |
|---|---|---|
| SDK | Spans started/ended, exported, queue size, export failures | Export timeout, serialization, shutdown flush |
| Network | Connection count, TLS failures, proxy 4xx/5xx, latency | DNS, connect timeout, handshake, upstream reset |
| Receiver | Accepted/refused spans, request count/errors | Decode, auth, invalid payload, request size |
| Pipeline | Processor accepted/dropped/refused, memory, queue | Filter decision, memory limiter, batch/export errors |
| Storage | Write rate/latency/errors, disk, shard/replica health | Rejected write, mapping, auth, timeout |
| Query | Request rate, latency, error rate, backend errors | Query timeout, index not found, auth denial |
| UI | Browser API request latency/status | Console exception, parse error, CORS/CSP |

### Correlate log

Khi component log có trace ID hoặc request ID, dùng chúng để nối các sự kiện. Không phải mọi log ở receiver/exporter đều gắn trace ID vì batch có thể chứa nhiều trace. Trong trường hợp đó, dùng timestamp, source Pod, request ID, batch metrics và canary marker.

### Không dùng trace ID làm metric label

Trace ID có cardinality rất cao. Dùng nó trong log hoặc trace context để điều tra, không thêm làm label của Prometheus time series. Metric labels nên là service, component, protocol, result, namespace hoặc các chiều cardinality thấp.

## 16. Chẩn đoán theo tình huống end-to-end

### Tình huống A: SDK có span, receiver không nhận

Dấu hiệu:

- Log ứng dụng có trace ID.
- SDK exporter báo retry/timeout hoặc không có response.
- Receiver accepted count không tăng.

Kiểm tra:

1. Endpoint và protocol trong SDK.
2. DNS từ Pod ứng dụng.
3. TCP/HTTP2/TLS.
4. Proxy, Service và EndpointSlice.
5. NetworkPolicy/firewall.
6. Receiver listener và access log.

Nếu proxy ghi request nhưng receiver không có, kiểm tra proxy upstream route và TLS giữa proxy với receiver.

### Tình huống B: Receiver nhận nhưng exporter không ghi

Dấu hiệu:

- Receiver accepted tăng.
- Pipeline metrics cho thấy processor hoạt động.
- Exporter errors/retries tăng hoặc storage write không tăng.

Kiểm tra:

1. Pipeline traces có đúng exporter.
2. Filter/transform/sampling có drop canary không.
3. Exporter endpoint và authentication.
4. Queue fullness, timeout và retry.
5. Storage health, capacity và write rejection.

Không chỉ nhìn receiver accepted. Cần tìm output evidence sau từng processor và exporter.

### Tình huống C: Storage có trace nhưng Query API không trả

Dấu hiệu:

- Backend xác nhận document/record tồn tại.
- Query API trả empty, 404 hoặc 5xx.

Kiểm tra:

1. Query Service có trỏ đúng cluster/database không.
2. Index/table name và tenant scope.
3. Mapping/schema và timestamp range.
4. Search refresh/indexing delay.
5. Query Service version compatibility.
6. Read credentials và backend errors.

Nếu backend query trực tiếp tìm thấy trace nhưng Query Service không tìm thấy, tập trung vào query configuration, index selection và API semantics.

### Tình huống D: Query API trả đúng nhưng UI không hiển thị

Dấu hiệu:

- API lookup theo trace ID trả trace đầy đủ.
- Browser UI báo empty hoặc lỗi render.

Kiểm tra:

1. UI gọi đúng API base path.
2. Browser network status và response.
3. Authentication/session/cookie.
4. CORS, CSP và reverse proxy rewrite.
5. UI/API version mismatch.
6. Time range, filter và timezone.
7. JavaScript console errors.

Đừng thay đổi ingest pipeline khi API đã chứng minh trace tồn tại và UI mới là hop đầu tiên có lỗi.

### Tình huống E: Trace có root span nhưng thiếu child span

Dấu hiệu:

- Root span có mặt.
- Một hoặc nhiều service downstream không có span.
- Một số service khác vẫn xuất hiện.

Kiểm tra:

1. Instrumentation ở service thiếu span.
2. Context propagation qua client/proxy/message.
3. SDK sampler ở service đó.
4. Exporter endpoint và credentials.
5. Collector routing/filter theo resource.
6. Tail sampling và trace affinity.
7. Service có dùng tracer provider khác hoặc endpoint khác không.

### Tình huống F: Trace xuất hiện muộn

Dấu hiệu:

- Export không báo lỗi nghiêm trọng.
- Trace ID cuối cùng xuất hiện nhưng chậm.
- Queue, retry hoặc storage indexing có độ trễ.

Kiểm tra:

1. SDK batch timeout/flush.
2. Collector exporter queue và retry.
3. Kafka lag nếu có.
4. Ingester processing và storage write latency.
5. Backend refresh/index delay.
6. Query cache hoặc search refresh interval.

Đo end-to-end visibility delay thay vì gán mọi độ trễ cho một metric riêng.

## 17. Công cụ kiểm tra trên Kubernetes

Các lệnh sau là mẫu. Thay placeholder bằng namespace, Pod, Service và container đúng môi trường. Chỉ chạy lệnh đọc trạng thái; không xóa Pod, reset offset hoặc sửa tài nguyên trong bước chẩn đoán ban đầu.

### Pod và container state

~~~bash
kubectl get pods -n <NAMESPACE> -o wide
kubectl describe pod -n <NAMESPACE> <POD_NAME>
kubectl logs -n <NAMESPACE> <POD_NAME> -c <CONTAINER> --since=30m
~~~

Tìm restart count, OOMKilled, readiness/liveness failures, image version, node placement và events. Nếu Pod có nhiều container, kiểm tra đúng container receiver/query/sidecar.

### Service và EndpointSlice

~~~bash
kubectl get svc -n <NAMESPACE>
kubectl describe svc -n <NAMESPACE> <SERVICE_NAME>
kubectl get endpointslice -n <NAMESPACE> \
  -l kubernetes.io/service-name=<SERVICE_NAME>
~~~

Xác nhận Service selector có endpoint ready, port và targetPort khớp listener. Một Service tồn tại nhưng EndpointSlice rỗng sẽ không chuyển request đến Pod.

### NetworkPolicy

~~~bash
kubectl get networkpolicy -A
kubectl describe networkpolicy -n <NAMESPACE> <POLICY_NAME>
~~~

Kiểm tra cả ingress và egress policy. Một policy ở namespace đích có thể chặn receiver; policy ở namespace nguồn có thể chặn SDK exporter. Nếu dùng CNI có policy logs, đối chiếu timestamp và source/destination.

### Kiểm tra config đang mount

~~~bash
kubectl get pod -n <NAMESPACE> <POD_NAME> -o yaml
kubectl describe configmap -n <NAMESPACE> <CONFIGMAP_NAME>
~~~

Chỉ đọc đúng resource cần thiết. Tránh in secret hoặc environment variables có credential. Đối chiếu ConfigMap revision, mount path và rollout time để biết Pod có đang chạy config mới hay không.

## 18. Kiểm tra trực tiếp HTTP receiver hoặc Query API

Với OTLP HTTP, có thể dùng một client test tương thích OTLP để gửi payload tổng hợp. Đừng gửi JSON tùy ý đến receiver nếu payload không đúng OTLP schema. Đối chiếu path và content type theo receiver contract.

Ví dụ kiểm tra reachability của endpoint HTTP:

~~~bash
curl -vk https://<OTLP_HOST>:<OTLP_HTTP_PORT>/
~~~

Request GET ở root chỉ có thể cho biết một số thông tin TLS/route; nó không chứng minh OTLP traces endpoint chấp nhận payload. Dùng request OTLP hợp lệ để kiểm tra ingest.

Với Query API, dùng operation theo OpenAPI contract của Jaeger release. Lưu status và response đã redact. Không đoán path mặc định hoặc dùng một endpoint từ tài liệu phiên bản khác.

## 19. Phân biệt lỗi do cấu hình và lỗi do capacity

Lỗi cấu hình thường có tính ổn định và có thể tái hiện:

- Sai hostname/port/protocol.
- TLS CA hoặc token sai.
- Receiver không nằm trong pipeline.
- Exporter trỏ sai storage.
- Filter expression loại canary.
- Query Service trỏ nhầm backend.
- UI base path hoặc API route sai.

Lỗi capacity thường thay đổi theo tải:

- Queue tăng theo thời gian.
- Timeout chỉ xảy ra khi traffic cao.
- Memory limiter refused tăng.
- Broker lag tăng.
- Storage write latency và rejection tăng.
- Query latency tăng khi shard/cluster quá tải.
- Pod restart/OOM khi burst.

So sánh thời điểm lỗi với traffic, resource utilization và queue depth. Không scale mọi thành phần cùng lúc; scale một hop có thể làm downstream quá tải hơn.

## 20. Xử lý khi chỉ một phần service bị mất trace

Nếu một số service vẫn có trace, còn service khác không có:

- So sánh service.name, environment và resource attributes.
- So sánh OTLP endpoint, protocol và credentials.
- So sánh SDK version và instrumentation setup.
- Kiểm tra deployment config drift.
- Kiểm tra egress NetworkPolicy theo namespace.
- Kiểm tra sampler theo service.
- Kiểm tra Collector routing/filter theo resource.
- Kiểm tra service có dùng sidecar/agent khác không.

Đừng giả định tất cả service dùng chung exporter endpoint chỉ vì một số service hoạt động. Có thể một nhóm workload đang gửi tới collector cũ hoặc cluster khác.

### Canary theo từng namespace

Đặt canary nhỏ trong mỗi namespace hoặc nhóm network boundary quan trọng. So sánh:

- SDK export success.
- Receiver accepted.
- Pipeline output.
- Storage write.
- Query API lookup.

Nếu canary namespace A thành công và B thất bại, tập trung khác biệt network/config/identity giữa hai namespace.

## 21. Xử lý sau khi tìm được hop lỗi

Khi đã xác định hop đầu tiên không hoạt động:

1. Lưu log/metric/config revision làm bằng chứng.
2. Xác định thay đổi nhỏ nhất có thể sửa nguyên nhân.
3. Kiểm tra tác động đến traffic và downstream.
4. Thử trong staging hoặc với canary có phạm vi hẹp.
5. Thay đổi một nhóm cấu hình tại một thời điểm.
6. Chạy lại trace ID canary.
7. Xác minh trace đầy đủ qua Query API và UI.
8. Theo dõi metrics sau thay đổi trong một khoảng đủ dài.
9. Ghi nguyên nhân gốc và biện pháp phòng ngừa.

Nếu cần restart component, ghi lại trạng thái queue, offset, Pod events và log trước khi restart. Với Kafka hoặc batch queue, hiểu rõ hành vi replay/duplicate trước khi thao tác.

## 22. Mẫu incident record

Ghi nhận thông tin tối thiểu để người khác tiếp tục điều tra:

~~~yaml
incident:
  started_at: "2026-12-09T03:15:00Z"
  environment: staging
  service: checkout-api
  trace_id: "4bf92f3577b34da6a3ce929d0e0e4736"
  symptom: "trace not visible in Jaeger UI"
  first_failing_hop: "network-to-receiver"
  evidence:
    sdk_export: "attempted"
    receiver_accepted: "no matching request"
    query_api: "not yet tested"
  config_revision: "deployment-or-git-revision"
  jaeger_image: "deployed-image-digest"
  next_action: "verify service endpoint and NetworkPolicy"
~~~

Đây là mẫu ghi nhận sự cố, không phải schema Jaeger. Không đưa token, cookie, customer data hoặc raw payload nhạy cảm vào incident record.

## 23. Checklist khoanh vùng end-to-end

### SDK

- [ ] Tracer provider và instrumentation đã khởi tạo.
- [ ] Root/child span được tạo và kết thúc đúng.
- [ ] service.name và resource attributes đúng.
- [ ] Sampling policy giữ canary.
- [ ] Exporter dùng đúng OTLP protocol/endpoint.
- [ ] Batch queue không đầy và shutdown flush hoạt động.

### Network

- [ ] DNS phân giải đúng từ workload nguồn.
- [ ] Service/EndpointSlice có endpoint ready.
- [ ] TCP route và port mapping đúng.
- [ ] NetworkPolicy/firewall cho phép traffic.
- [ ] Proxy/service mesh hỗ trợ protocol.
- [ ] TLS/mTLS chain, SAN, SNI và thời hạn hợp lệ.

### Receiver

- [ ] Receiver đúng protocol và listener đang hoạt động.
- [ ] Receiver được tham chiếu trong traces pipeline.
- [ ] Request tới đúng replica/environment.
- [ ] Accepted/refused metrics và response được kiểm tra.
- [ ] Auth, payload size và schema hợp lệ.

### Pipeline

- [ ] Runtime config khớp revision mong đợi.
- [ ] Processor không drop canary ngoài dự kiến.
- [ ] Memory limiter và batch không gây backpressure.
- [ ] Tail sampling có đủ trace và routing phù hợp.
- [ ] Exporter đúng endpoint, auth, TLS và queue.
- [ ] Export success/failure có bằng chứng.

### Storage

- [ ] Ingest/exporter kết nối đúng backend.
- [ ] Backend health, disk, shard/table và replication ổn.
- [ ] Write errors/rejections không tăng.
- [ ] Schema/index/table tương thích.
- [ ] Trace đã persist và searchable.

### Query

- [ ] Query Service ready và đọc đúng backend.
- [ ] Endpoint/API version đúng.
- [ ] Authentication/authorization hợp lệ.
- [ ] Tenant, index, time range và query semantics đúng.
- [ ] Lookup theo trace ID trả payload mong đợi.

### UI

- [ ] Browser gọi đúng API route.
- [ ] Network response có trace.
- [ ] Time range, service và tag filters đúng.
- [ ] Không có CORS/CSP/auth/JavaScript errors.
- [ ] UI/API version và response schema tương thích.

## 24. Nguyên tắc cần nhớ

- Khoanh vùng theo thứ tự SDK → mạng → receiver → pipeline → storage → query → UI.
- Dùng trace ID canary, timestamp UTC và resource attributes để nối bằng chứng giữa các hop.
- SDK không tạo hoặc không export span thì Jaeger không thể hiển thị chúng.
- TCP thành công không chứng minh OTLP receiver chấp nhận payload.
- Receiver accepted không chứng minh processor và exporter đã ghi storage.
- Storage write acknowledgement không nhất thiết đồng nghĩa dữ liệu đã searchable ngay lập tức.
- Query API trả trace đầy đủ là bằng chứng để chuyển điều tra sang UI/browser.
- Sampling, context propagation, queue, retry và tail sampling có thể gây thiếu hoặc trễ span.
- Metric name và endpoint phụ thuộc Jaeger/Collector distribution cùng phiên bản; xác minh runtime config.
- Không restart toàn stack hoặc thay nhiều cấu hình trước khi thu thập bằng chứng.
- Sau sửa lỗi, chạy lại canary và xác minh trace qua cả Query API lẫn UI.

Một quy trình chẩn đoán tốt luôn tìm được điểm đầu tiên mà trace không còn đi tiếp. Bắt đầu từ SDK và giữ một trace ID canary xuyên suốt, kiểm tra network cùng receiver, lần theo processor/exporter đến storage, rồi gọi Query API trước khi kết luận UI có lỗi. Bằng chứng ở từng hop giúp sửa đúng nguyên nhân, giảm thay đổi không cần thiết và xác nhận rằng trace đã đi trọn đường từ ứng dụng đến người vận hành.
