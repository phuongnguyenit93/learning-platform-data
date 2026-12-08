# Không có dịch vụ hoặc trace: xác minh đã phát sinh yêu cầu được đo

Khi Jaeger UI không hiển thị service hoặc trace, nguyên nhân chưa chắc nằm ở Jaeger. Có thể chưa có request thực tế đi qua ứng dụng, route chưa được instrument, SDK chưa tạo span, sampler loại trace, exporter không gửi OTLP, Collector từ chối dữ liệu, Jaeger chưa ghi được storage hoặc truy vấn đang dùng sai khoảng thời gian và bộ lọc.

Cách điều tra đáng tin cậy là lần theo một request có thể tái hiện từ đầu đến cuối. Trước tiên xác nhận request đã đến đúng ứng dụng và tạo ra span. Sau đó kiểm tra từng chặng truyền dữ liệu cho đến storage, cuối cùng mới điều tra cách Jaeger Query tìm trace. Mỗi bước cần có bằng chứng quan sát được như access log, trace ID, SDK/exporter log, receiver metrics, exporter metrics hoặc dữ liệu trong Query API.

## Hiểu đúng ý nghĩa của service list và trace search

Jaeger không phải service discovery. Danh sách service trong Jaeger UI được hình thành từ các span đã được ingest và lưu trong trace storage mà Query Service đang đọc. Việc một Deployment, Kubernetes Service hoặc process đang chạy không đảm bảo tên của nó xuất hiện trong Jaeger.

Tương tự, trace search chỉ tìm được trace đã đến storage, còn nằm trong retention và phù hợp với các điều kiện truy vấn. Một ứng dụng có thể hoạt động bình thường nhưng không có trace nếu chưa bật instrumentation, SDK sampling loại dữ liệu hoặc exporter không gửi được span.

| Quan sát | Điều có thể kết luận | Điều chưa thể kết luận |
| --- | --- | --- |
| Kubernetes Pod Ready | Pod vượt qua readiness probe | Ứng dụng đã nhận request được instrument |
| HTTP access log có request | Request đã đến tầng ghi log | SDK đã tạo span hoặc export thành công |
| SDK tạo span | Instrumentation đã tạo dữ liệu span | Span đã được gửi đến Collector/Jaeger |
| Collector accepted spans tăng | Receiver đã chấp nhận span | Span đã được ghi thành công vào storage |
| Exporter sent spans tăng | Exporter báo gửi thành công theo pipeline | Query Service đang đọc đúng storage |
| Service xuất hiện trong UI | Có dữ liệu span của service trong phạm vi Query | Mọi instance hoặc mọi request của service đều được tracing |
| Trace mở được | Trace được lưu và truy vấn được | Mọi span downstream của request đều có mặt |

Phân biệt các mốc này giúp tránh sửa nhầm tầng. Ví dụ, tăng replica Jaeger không khắc phục được việc ứng dụng chưa tạo span; mở rộng time range cũng không giúp nếu exporter đang gửi đến sai endpoint.

## Quy trình tổng thể: theo dấu một request cụ thể

~~~mermaid
flowchart TD
    A["Chọn một route thực sự có instrumentation"] --> B["Gửi request và xác nhận HTTP response"]
    B --> C["Xác nhận SDK tạo span và service.name"]
    C --> D["Kiểm tra sampling và OTLP exporter"]
    D --> E["Kiểm tra Collector receiver / processor"]
    E --> F["Kiểm tra exporter đến Jaeger ingest"]
    F --> G["Xác nhận storage ghi dữ liệu"]
    G --> H["Tìm trace trong Jaeger Query"]
    H --> I["Mở trace bằng trace ID và kiểm tra span"]
~~~

Ghi lại thời điểm request, hostname/route, HTTP status và trace ID nếu ứng dụng có log trace context. Dùng một request đơn giản, có thể tái hiện, và tránh tạo tải lớn trong lúc chẩn đoán.

## Bước 1: xác minh request đã thực sự phát sinh

Trước hết xác định ứng dụng nào cần xuất hiện trong Jaeger, route nào đã được instrument và môi trường nào đang được kiểm tra. Đừng bắt đầu bằng trang Search rồi chọn một service theo tên dự đoán.

### Gửi request đến đúng instance và route

Gọi một endpoint nghiệp vụ có instrumentation, không mặc định dùng endpoint health check. Nhiều ứng dụng loại trừ health, readiness và liveness route khỏi tracing để tránh tạo span liên tục.

Ví dụ:

~~~bash
curl --verbose \
  --header "Accept: application/json" \
  "https://app.example.internal/api/orders"
~~~

Thay hostname và path bằng endpoint thực tế của môi trường. Xác nhận DNS, TLS, HTTP status và response body. Nếu request bị chặn ở ingress, trả về từ cache hoặc đi đến một instance khác, request có thể không chạy qua process mà bạn đang kiểm tra.

Nếu có nhiều replica, ghi lại Pod nhận request từ access log hoặc ingress log. Một request chỉ đi qua một replica; kiểm tra một Pod không chứng minh tất cả replica đều được cấu hình giống nhau.

### Đối chiếu access log và application log

Tại cùng thời điểm gửi request, kiểm tra:

- Access log có ghi đúng route, method và status không?
- Request có đến đúng namespace, Deployment và Pod không?
- Có exception hoặc timeout khiến request dừng trước phần code được instrument không?
- Có log trace ID/span ID hoặc traceparent không?
- Ứng dụng có log lỗi exporter, sampler hoặc SDK shutdown không?

Nếu access log không có request, điều tra DNS, ingress, Service, NetworkPolicy, routing và ứng dụng trước. Nếu access log có request nhưng không có span, chuyển sang kiểm tra instrumentation và SDK.

### Chọn route có thể tạo span

Một route chỉ tạo span nếu framework instrumentation hoặc code thủ công đã gắn tracer vào đường xử lý đó. Ví dụ, instrumentation HTTP server có thể tạo span cho request vào ứng dụng, nhưng không tự động instrument mọi thư viện database, message queue hoặc client HTTP.

Kiểm tra:

1. Agent hoặc OpenTelemetry SDK có được khởi tạo trong process không?
2. Instrumentation tương ứng framework/server có được cài và kích hoạt không?
3. Route đang gọi có nằm trong danh sách exclude/ignore không?
4. Span được tạo ở đầu request hay chỉ ở một nhánh code cụ thể?
5. Ứng dụng có dùng đúng phiên bản SDK tương thích với runtime/framework không?

Đừng dùng một request health check làm phép thử duy nhất nếu health route bị loại khỏi tracing theo thiết kế.

## Bước 2: xác minh resource attributes và service.name

Jaeger nhóm span theo service name được ghi trong dữ liệu. Với OpenTelemetry, tên service thường đến từ resource attribute service.name. Nếu thuộc tính thiếu, sai hoặc thay đổi theo từng Pod, service list có thể không như mong đợi.

### Kiểm tra service.name

Đảm bảo mỗi ứng dụng có tên ổn định, dễ nhận diện. Ví dụ:

~~~text
service.name = checkout-api
service.namespace = commerce
deployment.environment.name = production
service.version = 2.4.1
~~~

Các thuộc tính bổ sung giúp phân biệt namespace, môi trường và phiên bản khi truy vấn. Chúng không thay thế service.name.

Với SDK hỗ trợ cấu hình resource qua biến môi trường:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production,service.version=2.4.1
~~~

Tên biến và cách merge resource attributes cần được xác nhận theo SDK ngôn ngữ đang dùng. Nếu cấu hình bằng code, kiểm tra resource cuối cùng được gắn vào tracer provider.

### Các lỗi đặt tên thường gặp

| Lỗi | Hệ quả |
| --- | --- |
| Không đặt service.name | Service có thể mang tên mặc định hoặc giá trị không mong muốn |
| Mỗi Pod dùng hostname làm service.name | Một service logic bị chia thành nhiều service |
| Dùng tên Deployment ở môi trường này và tên khác ở môi trường khác | Khó so sánh và truy vấn |
| Ghi đè resource trong quá trình khởi tạo SDK | Thuộc tính đã cấu hình không còn ở span |
| Dùng tên khác nhau giữa các service replica | Service list phân mảnh |
| Nhầm service.namespace với service.name | Truy vấn theo service name không khớp |

Không thêm Pod UID, request ID hoặc user ID vào service.name. Những giá trị có cardinality cao nên được đặt ở vị trí phù hợp nếu thực sự cần, và không nên dùng làm định danh service.

## Bước 3: xác minh SDK tạo và giữ span

Sau khi xác nhận request đã đến ứng dụng và resource có service.name, kiểm tra SDK có tạo span hay không.

### Kiểm tra sampler

Sampler quyết định span/trace nào được ghi nhận và export. Nếu cấu hình head sampling ở SDK chỉ giữ một tỷ lệ nhỏ request, một request thử nghiệm bất kỳ có thể bị loại dù instrumentation hoạt động.

Trong môi trường thử nghiệm cô lập, có thể tạm dùng sampler giữ toàn bộ trace để xác minh pipeline. Với OpenTelemetry SDK hỗ trợ biến môi trường:

~~~bash
OTEL_TRACES_SAMPLER=always_on
~~~

Không bật always_on tùy tiện ở production có lưu lượng lớn. Sau khi thử nghiệm, khôi phục chính sách sampling đã được phê duyệt.

Các tình huống cần kiểm tra:

- SDK dùng parent-based sampler và request kế thừa sampling decision từ upstream.
- Parent span có sampled flag bằng false nên downstream không export trace.
- SDK dùng ratio sampler với xác suất thấp; một request thử có thể không được chọn.
- Cấu hình sampler từ code ghi đè biến môi trường.
- Tail sampling ở Collector loại trace sau khi SDK đã export.

Head sampling ở SDK và tail sampling ở Collector là hai giai đoạn khác nhau. Nếu trace bị loại ở SDK, Collector không thể khôi phục các span chưa bao giờ được gửi đến.

### Kiểm tra span context

Với một request được instrument, xác minh span có:

- Trace ID hợp lệ.
- Span ID hợp lệ.
- Parent span ID phù hợp nếu là span con.
- Tên span phản ánh route hoặc operation.
- Start time và duration hợp lý.
- Resource attributes có service.name.
- Status và events được ghi khi có lỗi.

Nếu root span có nhưng span downstream không có, kiểm tra context propagation qua HTTP, gRPC, message broker hoặc thread/task boundary. Đây có thể là vấn đề propagation riêng, không phải toàn bộ Jaeger ingest.

## Bước 4: xác minh OTLP exporter và endpoint

SDK chỉ gửi span đến endpoint mà exporter được cấu hình. Endpoint sai, protocol sai hoặc cổng không mở sẽ khiến dữ liệu không đến Jaeger/Collector.

### Phân biệt OTLP gRPC và OTLP HTTP

Các cổng mặc định thường gặp:

| Protocol | Cổng mặc định | Ghi chú |
| --- | ---: | --- |
| OTLP gRPC | 4317 | Dùng HTTP/2 và gRPC |
| OTLP HTTP/protobuf | 4318 | HTTP request với protobuf payload |

Port có thể thay đổi theo cấu hình. Phải khớp protocol ở SDK, receiver và Service/Ingress.

Ví dụ cấu hình SDK:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Ví dụ HTTP/protobuf:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
~~~

Trong một số SDK, biến endpoint tổng thể được dùng làm base URL và SDK tự thêm path signal như /v1/traces; biến endpoint riêng cho traces có thể yêu cầu URL đầy đủ. Kiểm tra tài liệu SDK để tránh lỗi path hoặc scheme.

### Kiểm tra DNS và kết nối từ đúng Pod

Chạy kiểm tra từ namespace/network context của ứng dụng, không chỉ từ laptop:

~~~bash
kubectl -n commerce exec deploy/checkout-api -- \
  sh -c 'getent hosts otel-collector.observability.svc'
~~~

Kiểm tra TCP port:

~~~bash
kubectl -n commerce exec deploy/checkout-api -- \
  sh -c 'nc -vz otel-collector.observability.svc 4317'
~~~

Các lệnh phụ thuộc công cụ có trong image. Nếu image tối giản không có getent hoặc nc, dùng ephemeral debug container được phép hoặc kiểm tra DNS/network bằng công cụ quản trị phù hợp.

TCP connection thành công chỉ chứng minh có thể mở kết nối đến cổng; nó không xác nhận gRPC handshake, OTLP request hoặc exporter thành công.

### Kiểm tra TLS và certificate

Nếu endpoint dùng TLS:

- Hostname phải khớp DNS SAN của server certificate.
- SDK phải tin cậy CA ký certificate.
- Nếu receiver yêu cầu mTLS, SDK phải gửi client certificate/key hợp lệ.
- Clock của client/server phải chính xác để kiểm tra thời hạn certificate.
- Proxy/ingress phải hỗ trợ HTTP/2 nếu chuyển tiếp OTLP gRPC.

Không tắt xác minh certificate để sửa lỗi production. Hãy đọc lỗi exporter và log TLS để xác định CA, SAN, expiry hoặc client identity bị sai.

### Kiểm tra exporter log

Tìm các lỗi như:

- Connection refused hoặc DNS lookup failure.
- Deadline exceeded hoặc timeout.
- Unavailable/connection reset.
- Unauthenticated hoặc permission denied.
- TLS handshake failure hoặc unknown authority.
- Invalid content type hoặc protocol mismatch.
- Export failed, retry exhausted hoặc queue full.

Nếu exporter có retry và queue, một outage ngắn có thể chỉ tạo backlog. Theo dõi queue size, retry count và dropped data để xác định có mất span hay chưa.

## Bước 5: xác minh Collector receiver và pipeline

Trong kiến trúc có OpenTelemetry Collector, request trace đi qua receiver, processors và exporters. Một receiver chấp nhận span không có nghĩa exporter đã ghi thành công vào Jaeger storage.

~~~mermaid
flowchart LR
    A["SDK OTLP exporter"] --> B["Collector OTLP receiver"]
    B --> C["Processors"]
    C --> D["Batch / queue"]
    D --> E["Jaeger v2 hoặc storage exporter"]
    E --> F[("Trace storage")]
~~~

### Kiểm tra receiver

Xác nhận:

- Receiver OTLP đã được khai báo trong pipeline traces.
- Listener đang bind đúng interface và port.
- Kubernetes Service chọn đúng Pod và targetPort.
- Ingress/gateway chuyển tiếp đúng protocol.
- TLS/authentication khớp với client.
- Receiver không báo parse error hoặc refused spans.

Nếu receiver metrics có accepted spans tăng sau request thử, dữ liệu đã đến receiver. Nếu không tăng, quay lại SDK endpoint, network, protocol và receiver configuration.

### Kiểm tra processors

Processors có thể thay đổi hoặc loại dữ liệu:

- Filter processor có thể loại span theo thuộc tính hoặc điều kiện.
- Tail sampling có thể giữ hoặc loại trace sau khi gom span.
- Transform processor có thể đổi resource/span attributes.
- Memory limiter có thể từ chối dữ liệu khi áp lực bộ nhớ cao.
- Batch processor gom span trước khi export.

Kiểm tra thứ tự processor trong traces pipeline và điều kiện filter/sampling. Trong một số pipeline, batch trước tail sampling hoặc routing sai có thể khiến processor không quan sát được dữ liệu theo cách mong muốn.

Nếu có tail sampling, xác nhận tất cả span của một trace được định tuyến đến cùng collector instance hoặc cùng stateful sampling tier. Nếu span bị phân tán giữa nhiều instance, quyết định sampling có thể không đầy đủ.

### Kiểm tra exporter và queue

Kiểm tra exporter có:

- Đúng endpoint Jaeger v2 hoặc storage backend.
- Đúng protocol và TLS.
- Đúng credentials/authorization.
- Retry và sending queue phù hợp.
- Không bị backend từ chối do overload, mapping hoặc disk watermark.

Theo dõi sent spans, send failures, queue utilization, retry và dropped items. Tên metric cụ thể phụ thuộc Collector version và telemetry config; kiểm tra metrics endpoint thực tế thay vì giả định mọi bản build dùng cùng tên.

## Bước 6: xác minh Jaeger v2 ingest và storage

Jaeger v2 dùng pipeline dựa trên OpenTelemetry Collector. Cấu hình thực tế có thể gộp receiver, processor và storage exporter trong một tiến trình hoặc tách gateway/ingester. Cần xác định endpoint OTLP đang nhận dữ liệu và storage extension mà tiến trình sử dụng.

### Kiểm tra đúng Jaeger instance

Trong Kubernetes, xác minh:

- Service endpoint trỏ đến Pod đúng deployment.
- Pod dùng đúng image/version và config map/secret dự kiến.
- OTLP receiver có listen đúng port.
- Pipeline traces đã nối receiver với processor và exporter.
- Storage backend có cấu hình hợp lệ và trạng thái khỏe.
- Log Jaeger không có lỗi khởi tạo extension, exporter hoặc storage.

Không giả định mọi image Jaeger v2 có cùng port, component hoặc pipeline mặc định. Đối chiếu cấu hình của deployment đang chạy.

### Kiểm tra storage

Nếu Collector báo exporter thành công nhưng UI không thấy trace, xác minh Query Service và ingest exporter đang dùng cùng backend, cùng cluster/index/namespace hoặc tenant.

Kiểm tra:

- Backend có nhận write mới không?
- Index/collection có được tạo và refresh không?
- Có write rejection, bulk failure, mapping error hoặc disk watermark không?
- Retention/TTL có xóa dữ liệu ngay sau ingest không?
- Query Service có quyền đọc đúng index/tenant không?
- Clock và timestamp của span có nằm ngoài khoảng truy vấn không?

Với memory storage dùng cho demo, dữ liệu có thể mất khi process restart và không chia sẻ giữa các replica. Không dùng memory storage để kiểm chứng tính bền vững hoặc khả năng query xuyên replica trong production.

## Bước 7: tìm trace trong Jaeger UI và Query API

Sau khi xác nhận span đã được lưu, kiểm tra truy vấn:

1. Mở đúng Jaeger UI/Query Service của môi trường.
2. Chọn service name lấy từ resource thực tế, không tự gõ một tên gần giống.
3. Chọn khoảng thời gian bao phủ thời điểm request.
4. Bỏ các tag filter không cần thiết trong lần tìm đầu tiên.
5. Kiểm tra operation list sau khi chọn service.
6. Tăng time range nếu clock, ingest delay hoặc retention có thể ảnh hưởng.
7. Nếu có trace ID trong log, tìm trực tiếp theo ID.

### Service list trống

Nếu danh sách service trống, các khả năng chính là:

- Chưa có span nào được lưu vào storage đang truy vấn.
- Resource service.name bị thiếu hoặc dữ liệu có tên khác.
- Query Service đọc sai backend/index/tenant.
- Time range và storage behavior của phiên bản UI ảnh hưởng đến danh sách.
- Storage query lỗi hoặc thiếu quyền.

Service list có thể được tạo từ dữ liệu lưu trữ và không nhất thiết phụ thuộc time range giống trace search trong mọi phiên bản. Nếu list trống, kiểm tra storage và API response trước khi chỉ nới time range.

### Operation list trống

Kiểm tra đúng service đã chọn, span name thực tế, span kind và instrumentation. Một số operation chỉ xuất hiện khi request có đi qua route cụ thể hoặc khi dữ liệu của operation còn trong storage.

### Tìm theo trace ID

Nếu log ứng dụng có trace ID, dùng chức năng tìm trace ID trong UI hoặc Query API tương ứng phiên bản. Ví dụ endpoint phổ biến:

~~~bash
curl --fail --silent \
  "http://jaeger-query.observability.svc:16686/api/traces/TRACE_ID"
~~~

Thay TRACE_ID bằng giá trị thực tế. Endpoint và response schema cần khớp Jaeger version đang chạy. Nếu API trả không tìm thấy, xác minh trace ID, backend, retention, tenant và thời điểm ingest.

## Bước 8: xác minh context propagation giữa service

Nếu service đầu tiên xuất hiện nhưng service downstream không có trace hoặc không có span con, kiểm tra context propagation. OpenTelemetry thường truyền trace context qua W3C Trace Context, trong đó header traceparent mang trace ID, parent span ID và sampled flag.

Các lỗi thường gặp:

- HTTP client không được instrument nên không inject traceparent.
- Downstream server không được instrument hoặc không extract traceparent.
- Proxy/gateway xóa header trace context.
- Message producer/consumer không propagate context qua message metadata.
- Async worker tạo trace mới thay vì tiếp tục context hoặc liên kết bằng span link.
- ParentBased sampler kế thừa sampled=false.

Đối chiếu trace ID trong log của hai service. Nếu mỗi service có trace ID khác nhau, kiểm tra inject/extract và boundary giữa các framework. Nếu cùng trace ID nhưng thiếu một số span, kiểm tra sampling, exporter và instrumentation ở service đó.

## Bảng chẩn đoán nhanh

| Triệu chứng | Tầng cần kiểm tra đầu tiên | Bằng chứng cần tìm |
| --- | --- | --- |
| Không có access log | Ingress, Service, ứng dụng | Request có đến đúng Pod không? |
| Có access log nhưng không có span | Instrumentation, SDK | Tracer provider và server instrumentation có hoạt động không? |
| Có span local nhưng không export | Sampler, exporter SDK | Sampling decision và exporter error |
| DNS/connection đến Collector thất bại | Network, DNS, Service | Endpoint, port, NetworkPolicy, TLS |
| Collector không tăng accepted spans | Receiver/protocol | Receiver log, listener và OTLP protocol |
| Accepted spans tăng nhưng sent spans không tăng | Processor/queue/exporter | Filter, tail sampling, queue và exporter errors |
| Exporter gửi thành công nhưng không có trace | Jaeger/storage | Đúng backend, write rejection, index/tenant |
| Trace ID tìm được nhưng service list không đúng | Resource/query | service.name, Query backend và UI/API version |
| Root span có nhưng downstream thiếu | Context propagation/instrumentation | traceparent, span kind, downstream sampler |
| Chỉ một số request có trace | Sampling/filter | Sampled flag, ratio và filter conditions |
| Trace xuất hiện muộn | Queue/backend/refresh | Retry backlog, ingest delay, storage refresh |
| Trace cũ không tìm thấy | Retention/time | TTL, index lifecycle và time range |

## Bài thực hành: theo dấu một request từ ứng dụng đến Jaeger

Thực hiện trong môi trường thử nghiệm có thể quan sát log và metrics.

### Chuẩn bị

- Một ứng dụng có OpenTelemetry SDK và HTTP server instrumentation.
- Một route nghiệp vụ tạo request span.
- Collector hoặc Jaeger v2 OTLP receiver đã cấu hình.
- Jaeger Query/UI đọc đúng storage backend.
- Quyền đọc application log, Collector log và metrics.

### Thực hiện

1. Ghi lại service.name và endpoint OTLP của ứng dụng.
2. Chọn route đã instrument, tránh health check bị exclude.
3. Gửi một request và ghi lại timestamp, status, Pod và trace ID nếu có.
4. Xác nhận access log và application log có request.
5. Xác nhận SDK sampler cho phép request thử được export.
6. Kiểm tra exporter log và kết nối đến OTLP receiver.
7. Quan sát receiver accepted spans và exporter sent spans.
8. Kiểm tra Jaeger/storage log và write health.
9. Mở Jaeger UI, chọn đúng service và time range.
10. Tìm theo trace ID, mở trace và xác nhận root span.
11. Nếu thiếu downstream span, đối chiếu traceparent và instrumentation của service tiếp theo.

### Thử nghiệm lỗi có kiểm soát

Thực hiện từng thay đổi trong staging và hoàn nguyên sau khi ghi nhận kết quả:

- Đổi OTLP endpoint sang một hostname không tồn tại để quan sát exporter error.
- Dùng sai port/protocol để nhận diện mismatch.
- Tạm dùng sampler loại trace để xác nhận sampling ảnh hưởng kết quả.
- Thêm filter có điều kiện loại span để xác minh processor behavior.
- Dừng backend storage trong khoảng thời gian ngắn để quan sát queue/retry.
- Đặt time range quá hẹp rồi mở rộng để thấy ảnh hưởng truy vấn.

Không tạo lỗi trên production hoặc làm mất telemetry đang cần cho sự cố thật. Sau mỗi thử nghiệm, khôi phục cấu hình và xác nhận trace được gửi lại bình thường.

## Checklist trước khi kết luận Jaeger bị lỗi

- [ ] Request đã đến đúng ứng dụng và đúng Pod.
- [ ] Route được instrument và không nằm trong exclude list.
- [ ] SDK/tracer provider đã khởi tạo.
- [ ] Resource có service.name đúng.
- [ ] Sampling decision cho phép trace được export.
- [ ] OTLP endpoint, port và protocol khớp receiver.
- [ ] DNS, NetworkPolicy, TLS và authentication cho phép kết nối.
- [ ] Collector receiver chấp nhận span.
- [ ] Processor không loại span ngoài dự kiến.
- [ ] Exporter không bị lỗi hoặc queue đầy.
- [ ] Jaeger ingest pipeline và storage backend khỏe.
- [ ] Query Service đọc đúng backend/tenant/index.
- [ ] UI dùng đúng service, operation, time range và trace ID.
- [ ] Context propagation được xác minh nếu thiếu span downstream.

## Thực hành tốt

- Bắt đầu bằng một request có thể tái hiện và ghi lại thời điểm/trace ID.
- Xác nhận request thực sự đến đúng Pod trước khi điều tra tracing.
- Chọn route có instrumentation; không mặc định health endpoint tạo span.
- Chuẩn hóa service.name và resource attributes ở tất cả replica.
- Kiểm tra sampling decision trước khi cho rằng exporter làm mất trace.
- Phân biệt OTLP gRPC 4317 với OTLP HTTP 4318 và xác minh protocol thực tế.
- Kiểm tra từ network context của ứng dụng đến Collector, không chỉ từ máy cá nhân.
- Theo dõi receiver accepted, processor refused, exporter sent/failed và queue.
- Xác minh Jaeger ingest và Query Service dùng cùng storage backend.
- Dùng trace ID để truy vấn trực tiếp khi có thể.
- Nới time range và bỏ tag filters trong lần tìm đầu tiên.
- Kiểm tra W3C trace context khi root span có nhưng downstream span thiếu.
- Không bật always_on hoặc tắt TLS verification lâu dài ở production chỉ để thử.
- Lưu bằng chứng từng chặng để chuyển đúng nhóm phụ trách.

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – APIs](https://www.jaegertracing.io/docs/2.23/apis/)
- [Jaeger v2 – Deployment and configuration](https://www.jaegertracing.io/docs/2.23/deployment/)
- [OpenTelemetry – Getting started](https://opentelemetry.io/docs/getting-started/)
- [OpenTelemetry – SDK environment variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/)
- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Protocol – OTLP](https://opentelemetry.io/docs/specs/otlp/)
- [W3C – Trace Context](https://www.w3.org/TR/trace-context/)
- [Kubernetes – Debugging Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/)
