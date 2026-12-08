# Các điểm có thể mất dữ liệu từ SDK đến backend

Một trace chỉ xuất hiện trong Jaeger khi dữ liệu đi qua đầy đủ nhiều chặng: ứng dụng tạo span, SDK quyết định sampling, processor xử lý, exporter gửi OTLP, Collector hoặc Jaeger nhận dữ liệu, pipeline chuyển tiếp và storage ghi thành công. Mỗi chặng có thể loại bỏ, từ chối, giữ tạm hoặc làm mất dữ liệu khi quá tải, timeout, restart hay cấu hình sai. Vì vậy, khi không tìm thấy trace, cần xác định dữ liệu dừng ở đâu thay vì kết luận ngay storage bị lỗi.

Jaeger v2 nhận trace theo OpenTelemetry data model và có thể chạy pipeline dựa trên OpenTelemetry Collector. Tùy kiến trúc, ứng dụng có thể gửi OTLP trực tiếp tới Jaeger v2 hoặc gửi qua Collector gateway. Collector có thể làm batching, filtering, tail sampling, enrichment và export tới Jaeger. Backend storage tiếp tục có thể từ chối write, hết dung lượng hoặc gặp lỗi index. Mỗi lần chuyển tiếp cần có tín hiệu quan sát để biết số span được nhận, xử lý, export, từ chối và ghi thành công.

Bài học thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. Nội dung lập bản đồ các điểm có thể mất dữ liệu từ SDK đến backend, phân biệt sampling với lỗi vận chuyển, giải thích queue/retry/acknowledgement, hướng dẫn đọc metrics và logs ở từng chặng, đồng thời xây dựng quy trình kiểm thử độ bền dữ liệu trong môi trường Kubernetes.

## 1. Đường đi của trace từ ứng dụng tới Jaeger

Một kiến trúc phổ biến có các chặng:

~~~mermaid
flowchart LR
    A["Ứng dụng / OpenTelemetry SDK"] --> B["Sampler và span processor"]
    B --> C["OTLP exporter"]
    C --> D["Collector agent hoặc gateway"]
    D --> E["Processor pipeline"]
    E --> F["OTLP exporter"]
    F --> G["Jaeger v2 receiver"]
    G --> H["Jaeger v2 pipeline"]
    H --> I["Storage exporter"]
    I --> J[("Elasticsearch / OpenSearch / backend khác")]
    J --> K["Jaeger Query / UI"]
~~~

Trong một số deployment, Collector và Jaeger v2 có thể là cùng một tiến trình hoặc một pipeline tích hợp; trong deployment khác, Collector là gateway riêng. Dù kiến trúc nào, vẫn cần xác định ranh giới nhận dữ liệu và nơi dữ liệu được buffer.

| Chặng | Dữ liệu đang ở đâu? | Ví dụ điểm mất dữ liệu |
|---|---|---|
| Tạo span | Trong ứng dụng và SDK | Code không instrument, span chưa kết thúc, giới hạn span |
| Sampling | SDK sampler | Trace bị loại có chủ đích |
| SDK processor/exporter | Bộ nhớ hoặc queue của ứng dụng | Queue đầy, exporter lỗi, process restart |
| OTLP transport | Kết nối gRPC/HTTP | Timeout, DNS, TLS, network reset |
| Collector receiver | Process Collector | Từ chối request, quá tải, payload không hợp lệ |
| Collector processor | Pipeline và state tạm | Filter/drop, memory limiter, tail sampling |
| Collector exporter | Queue và retry state | Queue đầy, retry hết hạn, backend không nhận |
| Jaeger receiver/pipeline | Jaeger v2 process | Receiver lỗi, processor drop, pipeline không đúng |
| Storage exporter/backend | Write request và index | Write reject, shard unavailable, disk full |
| Query/UI | Kết quả tìm kiếm | Trace đã lưu nhưng query/filter/time range không phù hợp |

Điểm quan trọng là **mất dữ liệu** và **không nhìn thấy dữ liệu** không giống nhau. Sampling có thể chủ động loại trace; Collector có thể drop span do filter; exporter có thể chưa gửi được; storage có thể đã ghi nhưng query không tìm thấy do sai khoảng thời gian hoặc index mapping. Cần dùng số liệu của từng chặng để phân loại.

## 2. Phân biệt các trạng thái thường bị gọi chung là “mất trace”

Trước khi điều tra, thống nhất thuật ngữ:

| Trạng thái | Ý nghĩa | Có phải lỗi không? |
|---|---|---|
| Not instrumented | Ứng dụng không tạo span cho operation | Có thể là thiếu instrumentation |
| Not sampled | Sampler chủ động không giữ trace | Không, nếu đúng policy |
| Filtered | Processor hoặc policy chủ động loại span/trace | Không nếu có chủ đích và được ghi nhận |
| Dropped | Thành phần loại dữ liệu do giới hạn, lỗi hoặc cấu hình | Thường cần điều tra |
| Rejected | Receiver hoặc backend từ chối dữ liệu | Có |
| Queued | Dữ liệu đang chờ gửi/ghi | Chưa mất; cần theo dõi backlog |
| Retried | Thành phần đang thử gửi lại | Chưa chắc đã mất; có thể hết hạn retry |
| Exported/accepted | Thành phần phía trước đã nhận phản hồi thành công | Không đảm bảo trace đã truy vấn được ở mọi lớp sau |
| Stored | Backend đã ghi dữ liệu | Cần xác minh bằng query/backend |
| Not queryable | Dữ liệu tồn tại nhưng truy vấn không trả kết quả | Có thể là vấn đề query, retention hoặc index |

Một log “export success” ở SDK thường chỉ cho biết exporter nhận phản hồi thành công từ endpoint kế tiếp. Nếu endpoint đó là Collector, điều này không chứng minh Jaeger storage đã ghi dữ liệu. Tương tự, Collector nhận thành công không chứng minh exporter phía sau đã hoàn tất.

Hãy xác định ranh giới của mỗi acknowledgement. Cần metrics/log của exporter, receiver, storage và query để khép kín chuỗi.

## 3. Điểm mất dữ liệu ở ứng dụng và OpenTelemetry SDK

### 3.1. Không tạo span hoặc kết thúc span sai

Dữ liệu không thể export nếu span chưa được tạo hoặc không được kết thúc đúng cách. Các nguyên nhân thường gặp:

- Instrumentation chưa bao phủ operation cần theo dõi.
- Auto-instrumentation không được nạp hoặc bị tắt.
- Code tạo span nhưng không gọi end khi hoàn thành.
- Scope/context không được đóng đúng, làm mất parent-child relationship.
- Async task không truyền context sang thread hoặc callback.
- Exception path bỏ qua logic kết thúc span.
- SDK chưa được khởi tạo hoặc tracer lấy từ provider không đúng.

Với Java, dùng try-with-resources cho Scope và finally để kết thúc span. Không để span phụ thuộc vào một nhánh code chỉ chạy khi thành công.

~~~java
Span span = tracer.spanBuilder("order.process").startSpan();

try (Scope scope = span.makeCurrent()) {
    processOrder();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR, "Order processing failed");
    throw exception;
} finally {
    span.end();
}
~~~

Đây là ví dụ minh họa. Trong ứng dụng thực tế, ưu tiên instrumentation tự động cho HTTP, database và messaging; chỉ tạo custom span cho operation nghiệp vụ cần thêm ngữ cảnh.

### 3.2. SDK sampling loại trace

Head sampler quyết định khi span gốc được tạo. Nếu sampler trả về DROP, SDK không export trace đó. Collector và Jaeger sẽ không thể khôi phục dữ liệu đã bị loại ở SDK.

Ví dụ cấu hình tỷ lệ:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Với tỷ lệ 10%, một phần trace được chọn theo TraceId. Cần dùng parent-based sampling nhất quán giữa các service để các span con tuân theo quyết định của parent.

Khi trace không xuất hiện, kiểm tra sampler trước khi điều tra storage. Nếu sampling policy có chủ đích, hãy phân biệt số trace được tạo với số trace được chọn để export.

### 3.3. Span limits và processor trong SDK

SDK có thể áp dụng giới hạn số attributes, events hoặc links trên span. Khi vượt giới hạn, dữ liệu chi tiết có thể bị loại trong khi span vẫn được export. Đây là mất một phần nội dung span, không nhất thiết mất cả trace.

Kiểm tra dropped attribute/event/link counts nếu SDK và backend hiển thị. Đừng tăng limits ngay lập tức; xác định instrumentation có ghi quá nhiều dữ liệu hay không và dữ liệu nào thực sự cần cho điều tra.

### 3.4. BatchSpanProcessor và queue đầy

BatchSpanProcessor giữ span trong bộ nhớ trước khi export theo batch. Các tham số thường cần hiểu:

- Queue size: số span tối đa chờ trong queue.
- Max export batch size: số span tối đa trong một lần export.
- Scheduled delay: thời gian chờ trước khi export batch.
- Export timeout: giới hạn thời gian cho một lần export.

Nếu tốc độ tạo span cao hơn tốc độ export trong thời gian dài, queue có thể đầy. Span mới có thể bị drop theo hành vi của SDK. Process restart hoặc crash cũng làm mất các span còn nằm trong queue bộ nhớ.

Để chẩn đoán, so sánh tốc độ span được tạo, tốc độ export, queue utilization và số span dropped. Tên metrics cụ thể phụ thuộc SDK/language và phiên bản; kiểm tra metrics exporter hoặc log diagnostic của SDK đang chạy.

### 3.5. Shutdown và flush

Khi ứng dụng nhận SIGTERM hoặc container bị dừng, SDK cần có cơ hội flush span đang chờ. Nếu process kết thúc trước khi forceFlush/shutdown hoàn tất, queue chưa gửi có thể mất.

Trong Java, đóng OpenTelemetry SDK/provider theo lifecycle của ứng dụng và dành thời gian shutdown phù hợp. Trong Kubernetes, termination grace period cần đủ cho ứng dụng ngừng nhận request, hoàn tất operation đang chạy và flush telemetry.

Không gọi shutdown ngay khi bắt đầu xử lý request cuối cùng nếu vẫn còn span đang được tạo. Phối hợp readiness, graceful shutdown và exporter timeout.

### 3.6. Cấu hình endpoint và protocol

Sai endpoint hoặc protocol khiến exporter không kết nối được:

- SDK gửi gRPC tới cổng chỉ mở HTTP/protobuf.
- Endpoint thiếu scheme hoặc path cần thiết.
- DNS service name sai.
- Port Service không khớp container port.
- TLS certificate không hợp lệ.
- Authentication header thiếu hoặc sai.
- NetworkPolicy chặn kết nối.
- Proxy hoặc service mesh làm reset stream.

Các biến môi trường OTLP thường dùng:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc.cluster.local:4317
~~~

Nếu dùng OTLP/HTTP protobuf, protocol và endpoint cần khớp cấu hình receiver HTTP. Không suy ra protocol chỉ từ số port; kiểm tra Service, receiver config và startup logs.

## 4. Điểm mất dữ liệu trên đường truyền OTLP

OTLP thường dùng gRPC hoặc HTTP/protobuf. Trên đường truyền, dữ liệu có thể không đến receiver vì DNS, network, TLS, authentication hoặc timeout.

### 4.1. DNS và service discovery

Kiểm tra:

- Hostname exporter có phân giải được từ pod ứng dụng không.
- Kubernetes Service có tồn tại và chọn đúng pod endpoint không.
- EndpointSlice có địa chỉ ready không.
- Cổng Service targetPort khớp receiver endpoint không.
- NetworkPolicy cho phép traffic từ ứng dụng tới Collector không.

Một Service có thể tồn tại nhưng không có endpoint ready. Trong trường hợp đó, DNS vẫn phân giải nhưng kết nối không có backend nhận.

### 4.2. TLS và authentication

TLS handshake thất bại hoặc authentication bị từ chối khiến receiver không chấp nhận request. Kiểm tra certificate chain, SAN, CA bundle, thời hạn chứng chỉ, client certificate nếu dùng mTLS và token/header.

Không tắt TLS verification như cách khắc phục production. Nếu cần kiểm tra tạm thời, thực hiện trong môi trường cô lập và khôi phục cấu hình bảo mật sau đó.

### 4.3. Timeout và request size

Batch quá lớn có thể vượt giới hạn message size hoặc request timeout ở proxy/receiver. Ngược lại, batch quá nhỏ làm tăng số request và overhead. Tối ưu batch size theo throughput, latency và giới hạn của từng chặng.

Kiểm tra các giới hạn:

- gRPC max message size.
- HTTP request/body size.
- Proxy timeout và idle timeout.
- Receiver timeout.
- Exporter timeout.
- Network bandwidth và packet loss.

Nếu receiver từ chối payload quá lớn, giảm batch size hoặc điều chỉnh giới hạn có kiểm soát. Không chỉ tăng mọi timeout vì có thể làm backlog kéo dài và che giấu backend chậm.

### 4.4. Retry và acknowledgement

Exporter có thể retry một số lỗi tạm thời theo status code và cấu hình. Retry không bảo đảm thành công vô hạn. Nếu lỗi kéo dài vượt retry window, queue có thể đầy hoặc dữ liệu bị drop.

Một phản hồi thành công từ OTLP receiver chỉ xác nhận ranh giới receiver đã chấp nhận request theo semantics của endpoint. Nó không phải bằng chứng rằng mọi thành phần downstream đã ghi dữ liệu bền vững. Với pipeline nhiều tầng, cần theo dõi acknowledgement và exporter queue ở từng ranh giới.

Không giả định exactly-once delivery xuyên suốt SDK, Collector, Jaeger và storage. Retry hoặc replay có thể dẫn tới gửi lại; backend và pipeline cần xử lý theo semantics của sản phẩm. Khi thiết kế điều tra, không dựa vào số request exporter thành công như số trace duy nhất được lưu.

## 5. Điểm mất dữ liệu tại Collector receiver và processor

Collector là một ranh giới quan trọng. Nó có thể nhận dữ liệu từ nhiều ứng dụng, xử lý batch, enrichment, filtering, sampling và chuyển tiếp tới Jaeger.

### 5.1. Receiver không nhận hoặc từ chối dữ liệu

Nguyên nhân thường gặp:

- Receiver không được khai báo trong pipeline đang hoạt động.
- Protocol/cổng không khớp.
- TLS/authentication sai.
- Payload không hợp lệ hoặc vượt giới hạn.
- Collector quá tải hoặc hết tài nguyên.
- Connection refused do pod chưa ready.
- Request bị proxy hoặc load balancer reset.

Kiểm tra startup logs để xác nhận receiver đã bind đúng địa chỉ/cổng. Kiểm tra pipeline config để xác nhận receiver thực sự được tham chiếu trong traces pipeline.

### 5.2. Memory limiter

Memory limiter processor có thể từ chối telemetry khi bộ nhớ tiến gần giới hạn để bảo vệ Collector khỏi OOM. Đây là cơ chế bảo vệ, nhưng từ chối dữ liệu vẫn làm giảm trace tới backend.

Đặt memory limiter sớm trong pipeline theo hướng dẫn của Collector distribution và theo dõi số lần refusal, process RSS, GC, container memory limit và restart count. Nếu limiter thường xuyên kích hoạt, tìm nguyên nhân như queue quá lớn, tail sampling state quá nhiều, batch lớn hoặc ingest burst.

Tăng memory limit mà không tính pod limit và node capacity có thể khiến Kubernetes OOMKill Collector. Điều chỉnh cần dựa trên số liệu tải thực tế.

### 5.3. Filter và transform processor

Filter processor có thể loại span theo điều kiện. Transform hoặc attributes processor có thể xóa/đổi dữ liệu. Đây có thể là hành vi chủ đích để bảo vệ privacy hoặc giảm chi phí, nhưng rule sai có thể loại nhầm toàn bộ service hoặc operation.

Với mỗi processor có khả năng drop hoặc mutate, ghi rõ:

- Điều kiện áp dụng.
- Pipeline nào sử dụng.
- Số lượng span bị loại hoặc thay đổi nếu có metric.
- Owner và lý do policy.
- Cách kiểm thử trước rollout.

Nếu trace thiếu một span cụ thể nhưng các span khác còn lại, kiểm tra filter theo service.name, span name, attributes hoặc status. Nếu toàn bộ trace biến mất, kiểm tra policy có drop theo TraceId, resource hoặc route.

### 5.4. Tail sampling

Tail sampling giữ state của trace đang chờ quyết định. Nếu Collector restart trước decision, state trong bộ nhớ có thể mất. Nếu span đến muộn sau decision window, sampler có thể đã quyết định dựa trên trace chưa đầy đủ.

Các yếu tố cần xem:

- decision_wait.
- num_traces và expected_new_traces_per_sec.
- Memory usage.
- Span arrival delay.
- Routing tất cả span cùng TraceId tới cùng sampler instance.
- Export sau khi quyết định.
- Hành vi khi pod rollout hoặc scale.

Tail sampling có thể cố ý loại trace không khớp policy. Nếu một trace lỗi không tới Jaeger, xác định nó bị head sampling loại, không tới Collector, tới sau decision window hay bị tail policy loại.

### 5.5. Routing không nhất quán theo TraceId

Khi tail sampling chạy trên nhiều Collector replica, tất cả span của một trace cần được định tuyến tới cùng sampler instance. Kubernetes Service cân bằng kết nối không tự đảm bảo affinity theo TraceId cho mọi request/span.

Dùng load-balancing exporter hoặc tầng routing hỗ trợ consistent hashing theo TraceId. Kiểm thử khi scale up/down, rollout và pod restart. Nếu client span tới replica A nhưng server span tới replica B, mỗi sampler có thể chỉ nhìn thấy một phần trace.

## 6. Exporter queue, retry và backpressure

Sau processor, Collector exporter gửi span tới Jaeger v2 hoặc backend tiếp theo. Đây là nơi thường xuất hiện backlog khi storage chậm hoặc endpoint không khả dụng.

### 6.1. Sending queue

Sending queue giữ request/batch chờ export. Queue có thể ở memory hoặc dùng storage extension để persistent queue nếu exporter và distribution hỗ trợ.

| Loại queue | Ưu điểm | Rủi ro |
|---|---|---|
| In-memory queue | Nhanh, đơn giản | Mất dữ liệu đang chờ khi process restart/OOM |
| Persistent queue | Có thể giữ request qua restart nếu storage bền vững | Cần volume, capacity, permission và vận hành storage |
| Không queue | Ít state và độ trễ thấp | Backend lỗi có thể làm request thất bại ngay |

Persistent queue chỉ bảo vệ dữ liệu đã được enqueue thành công. Nó không khôi phục span bị drop trước queue, state tail sampling chưa được quyết định hoặc dữ liệu chưa tới Collector.

### 6.2. Queue đầy

Nếu exporter gửi chậm hơn tốc độ dữ liệu đến, queue tăng. Khi đạt capacity, request mới có thể bị từ chối hoặc drop tùy component/version/configuration.

Theo dõi:

- Queue size và capacity.
- Enqueue failed hoặc refused.
- Exporter send failed.
- Retry count.
- Backend request latency.
- Collector memory/disk usage.
- Queue storage errors.

Không chỉ tăng queue capacity. Queue lớn hơn giúp hấp thụ burst ngắn nhưng làm tăng thời gian dữ liệu nằm chờ và dung lượng cần thiết. Nếu backend mất kết nối lâu, queue cuối cùng vẫn đầy.

### 6.3. Retry window và exponential backoff

Retry giúp xử lý lỗi tạm thời như backend restart hoặc network interruption. Nhưng retry bị giới hạn bởi timeout, backoff, queue capacity và process lifecycle. Nếu backend không phục hồi trước khi queue đầy hoặc dữ liệu hết hạn retry, trace có thể mất.

Khi điều chỉnh retry, xem cả:

- Thời gian retry tối đa.
- Exponential backoff và jitter.
- Request timeout.
- Queue capacity.
- Backend recovery time.
- Thời gian lưu persistent queue.
- Thời hạn dữ liệu còn giá trị.

Retry vô hạn không thực tế; nó có thể giữ backlog mãi và làm hệ thống không phục hồi sau outage dài.

### 6.4. Backpressure

Backpressure xảy ra khi thành phần phía sau không theo kịp thành phần phía trước. Một Collector có thể nhận nhiều span hơn khả năng export tới Jaeger. Nếu không có queue đủ sức hấp thụ hoặc cơ chế giảm tải, dữ liệu bị từ chối hoặc drop.

Cần so sánh input rate với output rate và theo dõi queue growth. Khi backend chậm, xử lý nguyên nhân ở storage/exporter thay vì chỉ tăng replicas của receiver. Nếu scale Collector, đảm bảo routing và stateful processor vẫn đúng.

## 7. Jaeger v2 receiver và pipeline

Jaeger v2 nhận OTLP qua receiver được cấu hình và xử lý trace trong pipeline. Cần kiểm tra chính xác distribution và config đang chạy vì Jaeger v2 là Collector-based nhưng không nhất thiết đóng gói toàn bộ component Contrib.

### 7.1. Receiver và endpoint

Xác nhận:

- OTLP gRPC và/hoặc HTTP receiver được bật.
- Service/port Kubernetes trỏ đúng receiver.
- TLS/authentication đúng.
- NetworkPolicy cho phép Collector gửi.
- Jaeger pod readiness phản ánh receiver sẵn sàng.
- Resource limits đủ cho ingest.

Một container Running chưa chắc receiver đã bind hoặc pipeline đã khởi tạo thành công. Xem startup logs và health/readiness endpoint theo cấu hình deployment.

### 7.2. Processor trong Jaeger pipeline

Pipeline có thể có batch, memory limiter, filter hoặc processor khác tùy distribution. Mỗi processor có thể tác động đến dữ liệu. Kiểm tra cấu hình thực tế để biết:

- Span nào được giữ.
- Attribute nào được xóa.
- Processor nào có thể drop.
- Thứ tự xử lý.
- Giới hạn bộ nhớ và batch.
- Metrics/log nào phản ánh dropped/refused data.

Nếu một Collector upstream đã làm tail sampling, không áp dụng thêm policy khác trong Jaeger mà không hiểu xác suất giữ cuối cùng. Sampling hai tầng có thể làm giảm mạnh tỷ lệ trace lưu được.

### 7.3. Storage exporter và write path

Jaeger v2 gửi dữ liệu qua storage extension tương ứng. Exporter có thể trả lỗi khi backend không khả dụng hoặc từ chối write. Cần theo dõi exporter error, queue, retry và latency; đồng thời theo dõi health của Elasticsearch/OpenSearch hoặc backend khác.

Một receiver có thể trả thành công cho upstream sau khi đã nhận span, trong khi downstream exporter vẫn đang retry. Vì vậy, receiver success không đồng nghĩa storage write đã hoàn tất.

## 8. Điểm mất dữ liệu tại Elasticsearch/OpenSearch

Khi Jaeger dùng Elasticsearch/OpenSearch, dữ liệu có thể không được ghi vì:

- Cluster health không đủ để nhận write.
- Primary shard unavailable.
- Disk watermark khiến index chuyển read-only hoặc write bị chặn.
- Mapping conflict hoặc document rejected.
- Bulk request bị từ chối do thread pool queue đầy.
- Network timeout hoặc authentication failure.
- Index template/mapping không tương thích.
- Shard relocation, recovery hoặc merge gây quá tải.
- Quota hoặc giới hạn storage đạt ngưỡng.

### 8.1. Kiểm tra cluster và shard health

Các API ví dụ:

~~~http
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/shards?v
GET /_cat/indices?v
~~~

Kiểm tra write rejection, bulk failures và log backend. Cú pháp và metric cụ thể phụ thuộc Elasticsearch/OpenSearch version. Đối chiếu thời điểm exporter báo lỗi với thời điểm cluster có shard unavailable, disk watermark hoặc node pressure.

### 8.2. Disk watermark và read-only index

Khi disk vượt watermark, backend có thể hạn chế allocation hoặc chặn write vào index. Jaeger exporter có thể nhận lỗi dù OTLP receiver vẫn hoạt động.

Theo dõi disk usage, watermark state, index block và write failures. Giải phóng dung lượng theo quy trình backend, sau đó xác minh index đã cho phép ghi lại. Không xóa index trace quan trọng chỉ để làm giảm disk nếu chưa có retention/backup đã xác minh.

### 8.3. Bulk rejection và overload

Exporter có thể gửi bulk write. Khi thread pool hoặc write queue backend quá tải, một số request có thể bị reject. Kiểm tra bulk response, rejected counters, thread pool queue và indexing latency.

Tăng bulk size có thể giảm overhead nhưng tăng memory và thời gian xử lý mỗi request. Giảm bulk size có thể làm tăng request rate. Điều chỉnh theo thử nghiệm tải và tài liệu backend.

### 8.4. Mapping conflict và schema drift

Jaeger version, storage extension và backend mapping cần tương thích. Mapping conflict có thể khiến một phần document trong bulk request bị reject. Nếu exporter chỉ báo bulk request lỗi chung, xem chi tiết item-level failure và backend logs.

Không sửa mapping production tùy tiện. So sánh template với schema Jaeger version, thử migration trong staging và backup trước thay đổi.

## 9. Phân biệt dữ liệu chưa được lưu với lỗi truy vấn Jaeger

Trace có thể tồn tại trong storage nhưng không xuất hiện trong Jaeger UI vì:

- Time range không bao phủ thời điểm trace.
- Chọn sai service hoặc operation.
- Search filter dùng attribute không được index.
- Query service trỏ nhầm backend hoặc index prefix.
- Index bị đóng, alias thiếu hoặc mapping không phù hợp.
- Retention đã xóa dữ liệu cũ.
- Trace bị sampling và chưa từng được lưu.
- Query backend chậm hoặc trả lỗi.

Quy trình xác minh:

1. Ghi TraceId và timestamp từ ứng dụng/test client.
2. Mở Jaeger UI với time range bao phủ thời điểm.
3. Bỏ bớt service/operation/tag filters.
4. Kiểm tra Jaeger Query logs và storage connection.
5. Kiểm tra index inventory và backend health.
6. Nếu có quyền vận hành, xác minh document/record trong storage theo schema được hỗ trợ.
7. So sánh với Collector exporter metrics và Jaeger storage write metrics/logs.

Không truy vấn trực tiếp vào index theo một schema giả định hoặc dùng index pattern của release cũ. Xác định schema thật của deployment trước khi dùng backend API.

## 10. Metrics và logs để xác định điểm mất dữ liệu

Cần giám sát mỗi chặng thay vì chỉ một dashboard tổng hợp. OpenTelemetry Collector có internal telemetry cho receiver, processor, exporter và queue. Tên metric có thể thay đổi theo phiên bản, distribution hoặc cấu hình; kiểm tra endpoint telemetry thực tế và tài liệu của bản đang chạy.

Những nhóm chỉ số nên có:

| Nhóm | Điều cần theo dõi | Dấu hiệu bất thường |
|---|---|---|
| SDK | Span created/exported/dropped, queue utilization | Dropped tăng, export rate thấp |
| OTLP receiver | Accepted/refused requests hoặc spans | Refused tăng, receiver latency cao |
| Processor | Accepted/dropped spans, memory usage | Filter drop ngoài dự kiến, memory limiter refusal |
| Tail sampling | Trace pending, kept/dropped, decision latency | Pending tăng, decision trước khi đủ span |
| Exporter | Sent/failed requests, queue size/capacity, retry | Queue tăng, send failure kéo dài |
| Jaeger | Receiver/pipeline/exporter errors | Pipeline hoặc storage export lỗi |
| Storage | Write rejection, shard health, disk usage | Bulk reject, disk watermark, unavailable shard |
| Query | Query error/latency, index availability | Dữ liệu có thể đã lưu nhưng không truy vấn được |

### 10.1. Collector internal metrics

Tùy phiên bản Collector, có thể gặp các metric trong nhóm:

- Receiver accepted/refused spans.
- Processor accepted/refused/dropped spans.
- Exporter sent/failed spans.
- Exporter queue size/capacity.
- Process memory usage.
- Exporter enqueue failures.

Tên chính xác có thể khác giữa bản Collector và telemetry stability level. Không hardcode một tên metric trước khi kiểm tra endpoint Prometheus của binary đang chạy.

### 10.2. Correlate logs theo thời điểm

Khi phát hiện gap trong trace:

1. Ghi thời điểm request và service phát span.
2. Tìm log ứng dụng quanh thời điểm đó.
3. Tìm Collector receiver/exporter errors cùng thời điểm.
4. Tìm Jaeger receiver/storage errors.
5. Tìm Elasticsearch/OpenSearch rejection hoặc shard events.
6. Đối chiếu rollout/restart/OOMKill và network changes.

Nếu mọi lỗi bắt đầu đúng lúc Collector restart, kiểm tra queue persistence và tail sampling state. Nếu lỗi bắt đầu khi storage disk đầy, tập trung vào backend write path.

## 11. Kiểm thử độ bền dữ liệu end-to-end

Không thể chứng minh pipeline bền vững chỉ bằng một trace xuất hiện trong Jaeger. Cần tạo workload có số lượng và định danh biết trước, sau đó so sánh số span ở các ranh giới.

### 11.1. Thiết kế workload kiểm thử

Dùng service test tạo trace có:

- TraceId hoặc test correlation ID được ghi lại ở phía test harness.
- Số span dự kiến mỗi trace.
- Service và operation ổn định.
- Một số trace thành công và một số trace lỗi.
- Một số request song song để tạo tải.
- Timestamp bắt đầu/kết thúc.

Nếu dùng sampling, ghi rõ sampling policy và kỳ vọng số trace được chọn. Không so sánh số request tạo ra với số trace trong Jaeger mà bỏ qua sampling.

### 11.2. Đối chiếu số liệu theo từng chặng

Ví dụ bảng đối chiếu:

| Điểm đo | Số lượng kỳ vọng | Số lượng quan sát |
|---|---:|---:|
| Span được tạo trong test harness | 10.000 | Ghi từ workload |
| Span được SDK chọn để export | Theo sampling policy | SDK diagnostics |
| Span Collector receiver accepted | Bằng số span tới receiver | Receiver metrics |
| Span sau processor | Sau filter/sampling policy | Processor metrics |
| Span exporter gửi thành công | Theo queue/retry outcome | Exporter metrics |
| Span Jaeger storage ghi | Theo backend write outcome | Storage/backend evidence |
| Trace truy vấn được | Theo sampling và retention | Jaeger Query/UI |

Số lượng ở các chặng có thể khác do sampling, filtering, batching, retry và trace grouping. Cần so sánh cùng đơn vị: span với span, trace với trace, request với request. Một trace có nhiều span nên không thể so sánh trực tiếp trace count với span count.

### 11.3. Kiểm thử các tình huống lỗi có kiểm soát

Trong staging:

- Tạm dừng Jaeger receiver trong thời gian ngắn.
- Tạo network interruption giữa Collector và Jaeger.
- Làm backend chậm để quan sát queue growth.
- Restart Collector khi queue còn dữ liệu.
- Restart ứng dụng khi SDK còn span chờ export.
- Tạo tải vượt throughput bình thường trong thời gian ngắn.
- Thử policy tail sampling với span đến trễ.
- Kiểm tra storage khi disk gần ngưỡng cảnh báo.

Mỗi thử nghiệm cần xác định trước dữ liệu nào có thể bị mất, cách khôi phục và tiêu chí dừng. Không gây lỗi có chủ đích trên production nếu chưa có kế hoạch kiểm soát và phê duyệt vận hành.

### 11.4. Tiêu chí đánh giá

Một bài kiểm thử nên ghi:

- Tỷ lệ span/trace được tạo, sampled, received, exported và queryable.
- Số lượng drop/refusal/retry.
- Queue high-water mark và thời gian backlog được giải phóng.
- Thời gian phục hồi sau khi backend hoạt động lại.
- Dữ liệu mất khi restart/OOM hoặc rollout.
- Khả năng phân biệt drop có chủ đích với drop ngoài ý muốn.
- Kết quả restore/replay nếu có persistent queue hoặc Kafka buffer.

Không yêu cầu số lượng bằng nhau ở mọi chặng khi sampling/filtering đang bật. Yêu cầu là mọi chênh lệch phải giải thích được và phù hợp policy.

## 12. Tăng độ bền dữ liệu trong Kubernetes

### 12.1. Graceful shutdown

Cấu hình ứng dụng và Collector để nhận SIGTERM, ngừng nhận công việc mới, flush dữ liệu và thoát trong termination grace period. Đảm bảo readiness chuyển sang not-ready trước khi pod bị kết thúc để giảm request mới.

Nếu thời gian flush cần dài hơn grace period, Kubernetes có thể kill process trước khi hoàn tất. Theo dõi shutdown logs và số span còn pending khi dừng.

### 12.2. Persistent queue

Nếu exporter hỗ trợ persistent queue và storage extension phù hợp, mount persistent volume cho queue. Xác nhận:

- Queue được enqueue trước khi process xác nhận nhận dữ liệu.
- Volume tồn tại qua pod restart/reschedule.
- Chỉ một writer dùng queue nếu backend yêu cầu.
- Dung lượng volume đủ cho outage mục tiêu.
- Permission và file system hoạt động ổn định.
- Có cảnh báo queue storage gần đầy.

Persistent queue tăng khả năng phục hồi nhưng không phải hệ thống lưu trữ trace lâu dài. Queue vẫn có thể đầy, hỏng volume hoặc hết hạn dữ liệu theo policy.

### 12.3. Replicas và stateful processors

Tăng Collector replicas giúp tăng throughput nhưng các processor giữ state như tail sampling hoặc servicegraph cần routing và state management phù hợp. Một Service load balance ngẫu nhiên có thể gửi span của cùng TraceId tới nhiều replica.

Dùng consistent routing theo TraceId khi cần gom trace ở một sampler. Kiểm tra behavior khi rollout và thay đổi hash ring. Không chỉ tăng replica để giải quyết backlog nếu vấn đề là state không được chia đúng.

### 12.4. Resource requests và limits

Collector cần CPU, memory và disk phù hợp với peak ingest. Memory limit quá thấp gây OOMKill; quá cao có thể làm node pressure. Đặt requests dựa trên tải đo được và theo dõi throttling, GC, RSS, restart count.

Storage backend cũng cần capacity cho shard allocation, indexing, merge và snapshot. Collector queue bền vững không giúp nếu backend hết dung lượng trong thời gian dài.

## 13. Checklist điều tra khi một trace biến mất

Thực hiện theo thứ tự từ nguồn tới đích:

1. **Ứng dụng:** operation có được instrument và span có kết thúc không?
2. **Sampling:** SDK có chọn trace để export không?
3. **SDK queue:** có span dropped hoặc queue full không?
4. **Exporter:** endpoint, protocol, TLS, authentication và timeout đúng không?
5. **Network:** DNS, Service endpoints, NetworkPolicy và proxy có hoạt động không?
6. **Collector receiver:** receiver accepted hay refused?
7. **Processor:** filter, memory limiter hoặc tail sampling có loại dữ liệu không?
8. **Routing:** span cùng TraceId có tới đúng tail sampler không?
9. **Exporter queue:** queue còn capacity, retry còn hoạt động không?
10. **Jaeger receiver:** Jaeger v2 có nhận OTLP không?
11. **Jaeger pipeline:** processor hoặc exporter có lỗi/drop không?
12. **Storage:** backend có write rejection, disk watermark hoặc mapping conflict không?
13. **Query:** time range, service, filter và index path đúng không?
14. **Retention:** trace đã hết hạn hoặc index đã bị xóa chưa?

Khi đã xác định chặng đầu tiên có chênh lệch không giải thích được, tập trung vào chặng đó và chặng kế tiếp. Không cần thay đổi toàn bộ sampling, queue và storage cùng lúc vì sẽ làm mất khả năng xác định nguyên nhân.

## 14. Ma trận triệu chứng và nguyên nhân

| Triệu chứng | Điểm cần kiểm tra đầu tiên | Dữ liệu hỗ trợ |
|---|---|---|
| Không có trace từ một service | Instrumentation, SDK init, sampler | SDK logs, span created/exported |
| Trace thiếu một số span | Context propagation, span limits, processor filter | Trace tree, dropped counts |
| Trace chỉ mất khi app restart | SDK batch queue và shutdown | Shutdown logs, flush result |
| Mất trace khi Collector restart | Memory queue, persistent queue, tail sampler state | Queue metrics, pod events |
| Mất trace khi backend outage | Exporter retry và queue capacity | Send failures, queue fullness |
| Trace lỗi không được giữ | Head/tail sampling policy | Sampling decision và trace context |
| Chỉ mất một phía client/server | Routing, propagation, instrumentation | TraceId, SpanKind, peer attributes |
| Jaeger nhận nhưng storage không có | Jaeger storage exporter và backend | Exporter errors, bulk rejection |
| Trace có trong storage nhưng UI không thấy | Query path, index, filter, time range | Query logs, index inventory |
| Mất trace theo đợt tải cao | CPU/memory, queue, receiver refusal | Resource metrics, dropped/refused |
| Trace biến mất sau một khoảng ngày | Retention/TTL | Lifecycle policy, index deletion |
| Số trace ít hơn request | Sampling và span-per-request | Sampling rate, test harness counts |

## 15. Nguyên tắc thiết kế pipeline bền vững

- Ghi rõ đường đi và ranh giới acknowledgement từ SDK tới storage.
- Dùng parent-based sampling nhất quán giữa các service.
- Phân biệt sampling có chủ đích với dropped/refused ngoài ý muốn.
- Đặt queue phù hợp với burst và thời gian backend outage mục tiêu.
- Theo dõi queue utilization, retry và exporter failures.
- Dùng persistent queue khi cần giữ dữ liệu qua restart và component hỗ trợ.
- Cấu hình graceful shutdown cho ứng dụng và Collector.
- Bảo đảm OTLP endpoint, protocol, TLS và authentication đúng.
- Đặt memory limiter và resource limits theo tải đo được.
- Không filter dữ liệu nhạy cảm bằng rule quá rộng làm mất span cần thiết.
- Routing theo TraceId khi dùng tail sampling nhiều replica.
- Theo dõi backend write rejection, disk watermark và shard health.
- Kiểm tra query path riêng với write path.
- Kiểm thử outage, restart, overload và restore trong staging.
- Ghi lại sampling policy, retention và các điểm dữ liệu có thể bị loại.

## 16. Checklist hoàn thành

- [ ] Vẽ được đường đi từ SDK đến Jaeger storage.
- [ ] Phân biệt not sampled, filtered, dropped, rejected, queued và stored.
- [ ] Kiểm tra instrumentation và span lifecycle.
- [ ] Hiểu head sampling và ảnh hưởng tới dữ liệu không tới Collector.
- [ ] Kiểm tra BatchSpanProcessor queue và dropped spans.
- [ ] Cấu hình forceFlush/shutdown và Kubernetes termination grace period.
- [ ] Xác nhận OTLP protocol, endpoint, port, TLS và authentication.
- [ ] Kiểm tra receiver accepted/refused ở Collector.
- [ ] Kiểm tra filter, memory limiter và tail sampling processor.
- [ ] Routing tất cả span cùng TraceId tới cùng tail sampler khi cần.
- [ ] Theo dõi exporter queue, retry và send failures.
- [ ] Xác nhận Jaeger v2 receiver/pipeline và storage exporter hoạt động.
- [ ] Kiểm tra Elasticsearch/OpenSearch write rejection, shard và disk.
- [ ] Phân biệt storage write với query visibility.
- [ ] Đối chiếu số liệu theo cùng đơn vị span/trace/request.
- [ ] Có test outage/restart/overload trong staging.
- [ ] Có persistent queue hoặc buffer phù hợp nếu yêu cầu durability cần thiết.
- [ ] Có dashboard và cảnh báo cho mọi chặng quan trọng.

## Tài liệu tham khảo

- [OpenTelemetry — Collector resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [OpenTelemetry — Trace SDK sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling)
- [OpenTelemetry — OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry — Trace data model](https://opentelemetry.io/docs/specs/otel/trace/data-model/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Elasticsearch — Index and shard allocation](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-modules-allocation.html)
- [OpenSearch — Cluster health](https://opensearch.org/docs/latest/api-reference/cluster-api/cluster-health/)
- [Kubernetes — Pod lifecycle and termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
