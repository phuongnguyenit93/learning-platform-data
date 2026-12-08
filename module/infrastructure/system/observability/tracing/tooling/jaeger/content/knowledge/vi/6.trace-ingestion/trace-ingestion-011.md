# Đánh giá dữ liệu không hợp lệ, span quá lớn và yêu cầu bị từ chối

Jaeger v2 tiếp nhận trace qua pipeline dựa trên OpenTelemetry Collector. Một request OTLP có thể bị từ chối ngay tại lớp mạng, khi receiver giải mã payload, trong processor, khi exporter ghi storage hoặc ở một gateway nằm giữa ứng dụng và Jaeger. Vì vậy, việc không tìm thấy trace trong Jaeger UI chưa đủ để kết luận dữ liệu đã bị mất ở storage.

Khi điều tra, cần phân biệt ba tình huống: **dữ liệu không hợp lệ** không đáp ứng cấu trúc hoặc quy tắc của trace; **dữ liệu quá lớn** vượt giới hạn của một request, một span hoặc backend; và **yêu cầu bị từ chối** bởi receiver, proxy, processor, exporter hoặc storage. Mỗi tình huống có dấu hiệu và cách khắc phục khác nhau. Bài này trình bày cách nhận diện, đo kích thước, đọc phản hồi OTLP và lần theo điểm từ chối trong pipeline Jaeger v2.

## 1. Đường đi của một request OTLP và các điểm có thể bị từ chối

Một request export trace thường đi qua các bước:

~~~text
Ứng dụng / OpenTelemetry SDK
          |
          v
Exporter của SDK
          |
          v
Ingress / proxy / load balancer (nếu có)
          |
          v
Jaeger v2 - OTLP receiver
          |
          v
Collector processors
          |
          v
Storage exporter
          |
          v
Trace storage
          |
          v
Jaeger Query / UI
~~~

Từng chặng có thể tạo ra một kiểu lỗi khác nhau:

| Điểm kiểm tra | Nguyên nhân thường gặp | Bằng chứng nên thu thập |
|---|---|---|
| SDK/exporter | Span không được tạo, sampler loại bỏ, exporter queue đầy hoặc lỗi serialize | Log ứng dụng, SDK exporter metrics, cấu hình sampling |
| Proxy/Ingress | Sai endpoint, timeout, body size limit, TLS hoặc xác thực | HTTP status, proxy access/error log, request size |
| OTLP receiver | Payload không giải mã được, sai giao thức, message/body vượt giới hạn | Phản hồi OTLP, receiver log và metric |
| Processor | Filter loại span, memory limiter từ chối dữ liệu hoặc processor lỗi | Pipeline config, processor metrics và log |
| Storage exporter | Backend không sẵn sàng, lỗi xác thực, timeout hoặc giới hạn ghi | Exporter send errors, retry và storage client log |
| Storage | Document/span quá lớn, dung lượng hoặc index limit, lỗi ghi | Backend log, write rejection, dung lượng và index health |
| Query/UI | Dữ liệu đã ghi nhưng chưa được index, ngoài time range hoặc điều kiện tìm kiếm sai | Trace ID, query response, index và retention |

Một ứng dụng có thể nhận phản hồi thành công ở một chặng nhưng dữ liệu vẫn chưa xuất hiện trong giao diện. Ví dụ, receiver đã nhận request nhưng processor lọc span; hoặc collector publish/forward thành công nhưng storage exporter thất bại sau đó. Hãy lần theo cùng trace ID hoặc thông tin tương quan qua từng tầng.

## 2. Nhận diện dữ liệu trace không hợp lệ

OTLP dùng Protobuf hoặc JSON mapping để biểu diễn dữ liệu OpenTelemetry. Receiver trước hết phải giải mã được payload theo giao thức. Sau đó, dữ liệu cần có cấu trúc phù hợp với mô hình trace và các component phía sau phải xử lý được những giá trị được gửi.

### Trace ID và span ID

Trace ID xác định trace, span ID xác định span trong trace. Theo mô hình dữ liệu OpenTelemetry:

- Trace ID có độ dài 16 byte và không được là toàn byte zero.
- Span ID có độ dài 8 byte và không được là toàn byte zero.
- Parent span ID, nếu có, phải có độ dài hợp lệ; span gốc không có parent.
- Các span cùng trace phải dùng cùng trace ID.

Nếu instrumentation tùy biến tự tạo ID sai độ dài, để ID toàn zero hoặc làm mất context khi truyền qua ranh giới dịch vụ, trace có thể bị từ chối, bị tách thành trace khác hoặc trở nên khó liên kết. Dùng SDK OpenTelemetry chuẩn thường giúp tránh lỗi định dạng ID.

### Timestamp và quan hệ thời gian

Span có thời điểm bắt đầu và kết thúc. Timestamp phải được tạo theo đơn vị và định dạng của OTLP; với dữ liệu Protobuf, trường thời gian được biểu diễn bằng Unix time nanoseconds. Nếu ứng dụng tự chuyển đổi milliseconds thành nanoseconds sai hệ số, thời điểm có thể nằm ngoài khoảng tìm kiếm hoặc tạo duration bất thường.

Hãy kiểm tra:

- End time không sớm hơn start time.
- Đồng hồ giữa các máy được đồng bộ.
- Không chuyển nhầm milliseconds, microseconds và nanoseconds.
- Giá trị timestamp không tràn hoặc bị đặt về 0 do lỗi chuyển đổi.

Clock skew giữa các máy có thể khiến thứ tự span nhìn không hợp lý, ngay cả khi request đã được nhận. Đây là vấn đề chất lượng dữ liệu và phân tích trace; không phải lúc nào cũng là lỗi transport.

### Span kind, status và cấu trúc thuộc tính

Span kind phải thuộc một giá trị hợp lệ của mô hình OpenTelemetry, chẳng hạn INTERNAL, SERVER, CLIENT, PRODUCER hoặc CONSUMER. Status mô tả kết quả của thao tác và không dùng để thay thế span kind. Attributes là các cặp key/value có kiểu dữ liệu được OTLP hỗ trợ; events và links cũng có cấu trúc riêng.

Các lỗi instrumentation thường gặp:

- Đặt giá trị thuộc tính sai kiểu, ví dụ gửi object tùy ý thay cho kiểu AnyValue hợp lệ.
- Tự serialize JSON vào một trường có kiểu khác hoặc gửi payload nhị phân không đúng định dạng.
- Tạo event hoặc link mà thiếu thông tin định danh cần thiết.
- Gán tên thuộc tính không nhất quán khiến dữ liệu khó truy vấn.
- Tạo span với tên hoặc resource attribute rỗng do cấu hình instrumentation thiếu.

Không phải mọi thuộc tính không theo semantic conventions đều làm request bị từ chối. Nhiều thuộc tính chỉ làm giảm khả năng tìm kiếm hoặc phân tích. Cần tách lỗi cấu trúc OTLP khỏi vấn đề quy ước đặt tên, chất lượng dữ liệu và chính sách lọc.

### Resource và instrumentation scope

Resource mô tả nguồn tạo telemetry, thường có các thuộc tính như service.name, service.namespace, service.instance.id và deployment.environment.name. Instrumentation scope mô tả thư viện tạo span. Nếu resource bị gắn sai, trace có thể xuất hiện dưới service khác hoặc khó nhóm đúng trong Jaeger. Đây thường là vấn đề gán metadata, không nhất thiết là dữ liệu không hợp lệ ở tầng transport.

Khi điều tra, kiểm tra cả resource attributes và span attributes. Không chỉ tìm kiếm theo tên service mà bỏ qua trace ID, vì service name có thể khác với dự kiến.

## 3. Span quá lớn và request quá lớn là hai giới hạn khác nhau

Một span có thể chứa nhiều attributes, giá trị attribute dài, nhiều events hoặc links. Tuy nhiên, OTLP thường truyền nhiều span trong một Export request. Do đó, cần phân biệt:

1. **Kích thước một span:** lượng dữ liệu của một span sau khi serialize.
2. **Kích thước một OTLP request:** tổng kích thước của tất cả resource, scope, span và metadata trong batch.
3. **Kích thước body sau proxy hoặc giải nén:** có thể khác với kích thước dữ liệu trên đường truyền.
4. **Kích thước bản ghi ở storage:** backend có thể có giới hạn document, field, index hoặc payload riêng.

Một request có thể vượt giới hạn vì chứa rất nhiều span nhỏ, dù không span nào bất thường. Ngược lại, một span duy nhất với stack trace hoặc payload lớn cũng có thể làm request vượt ngưỡng. Giảm batch size có thể giải quyết request quá lớn do nhiều span, nhưng không làm một span đơn lẻ nhỏ đi.

### Những trường thường làm span phình to

- Attribute chứa request/response body hoặc object đã serialize.
- Stack trace dài, exception message lớn hoặc dữ liệu debug lặp lại.
- Quá nhiều attributes có giá trị dài.
- Số lượng lớn events hoặc links.
- Nội dung baggage hoặc metadata bị sao chép vào nhiều span.
- Ghi toàn bộ SQL statement, GraphQL query, URL có tham số hoặc thông tin người dùng vào span.

Không nên đưa toàn bộ payload nghiệp vụ vào trace. Tracing dùng để mô tả luồng và chẩn đoán; lưu payload lớn làm tăng chi phí truyền, bộ nhớ, lưu trữ và truy vấn, đồng thời có thể đưa dữ liệu nhạy cảm vào hệ thống quan sát.

## 4. Các giới hạn kích thước nằm ở đâu?

Không có một giới hạn duy nhất áp dụng cho toàn bộ hệ thống. Mức cho phép thực tế là giới hạn thấp nhất trên đường đi của request:

| Thành phần | Giới hạn có thể gặp | Hướng kiểm tra |
|---|---|---|
| SDK/exporter | Batch queue, giới hạn bộ nhớ, timeout và kích thước request của client | SDK config, exporter logs và metrics |
| gRPC receiver | Kích thước message nhận tối đa | OTLP receiver config và gRPC error |
| HTTP receiver | Kích thước request body tối đa | OTLP receiver config và HTTP response |
| Ingress/proxy | Body size, header size, timeout, buffering | Ingress annotations/config và proxy logs |
| Service mesh/gateway | Request limit, timeout, retry và protocol translation | Route policy, sidecar logs và telemetry |
| Processor | Bộ nhớ, giới hạn batch hoặc logic lọc | Memory limiter, batch/filter config và metrics |
| Kafka (nếu có) | Kích thước message/batch và broker/topic policy | Producer, broker và consumer config |
| Storage exporter/backend | Kích thước document, field, request hoặc batch write | Exporter config và backend rejection logs |

Ở OTLP receiver của OpenTelemetry Collector, cấu hình gRPC có trường giới hạn kích thước message nhận và cấu hình HTTP có thể có giới hạn request body. Tên trường và schema cần đối chiếu với phiên bản component trong image Jaeger v2 đang chạy. Một proxy đứng trước receiver cũng có thể áp dụng giới hạn thấp hơn, khiến việc chỉ tăng giới hạn ở Jaeger không giải quyết được lỗi.

Giới hạn message của gRPC/HTTP thường áp dụng cho **toàn bộ request**, không phải giới hạn riêng cho từng span. Giới hạn storage có thể áp dụng theo document hoặc batch ghi. Đừng nhầm các ngưỡng này với memory limiter của Collector.

## 5. Phân biệt memory limiter, batch và giới hạn kích thước

Ba cơ chế thường bị hiểu nhầm:

| Cơ chế | Mục đích | Không giải quyết điều gì |
|---|---|---|
| Memory limiter | Giữ bộ nhớ Collector trong ngưỡng, tránh tiến trình bị OOM | Không cắt ngắn một attribute hoặc làm span quá lớn trở nên hợp lệ |
| Batch processor | Gom nhiều telemetry item để giảm overhead và điều chỉnh kích thước batch theo cấu hình | Không tự chia một span đơn lẻ thành nhiều span và không bảo đảm request luôn dưới giới hạn transport |
| Receiver message/body limit | Chặn request vượt kích thước cho phép trước hoặc trong quá trình giải mã | Không giới hạn riêng từng attribute hoặc document của storage |

Ví dụ: nếu một request có 5.000 span nhỏ và vượt gRPC receive limit, giảm batch size ở SDK có thể giúp chia thành nhiều request. Nhưng nếu một span có attribute chứa 20 MB JSON, giảm batch size xuống một span vẫn không làm span đó nhỏ hơn. Cần loại bỏ hoặc rút gọn attribute ở nơi tạo dữ liệu.

Memory limiter là cơ chế bảo vệ tài nguyên, không phải công cụ làm sạch dữ liệu. Khi limiter từ chối telemetry vì áp lực bộ nhớ, cần xem receiver/exporter metrics và log để biết dữ liệu bị từ chối ở đâu. Tăng giới hạn bộ nhớ mà không giảm payload hoặc kiểm soát tốc độ có thể chỉ trì hoãn OOM.

## 6. Phản hồi OTLP: lỗi toàn bộ và partial success

Không chỉ nhìn HTTP status hoặc gRPC status. OTLP có thể báo cáo partial success trong response export traces. Khi một phần span bị từ chối, response có thể chứa:

- Số lượng span bị từ chối trong trường rejected_spans.
- Thông điệp giải thích trong trường error_message.

Trong trường hợp partial success, transport status có thể vẫn biểu thị request đã được xử lý. Vì vậy, exporter không nên coi mọi response thành công là bằng chứng tất cả span đều được tiếp nhận. Client cũng không nên tự động gửi lại toàn bộ request chỉ vì response partial success; việc retry có thể tạo duplicate cho phần đã được nhận.

Nếu toàn bộ request không thể xử lý, receiver hoặc proxy có thể trả lỗi transport thay vì partial success. Mã lỗi cụ thể phụ thuộc giao thức và component:

| Dấu hiệu | Ý nghĩa có thể có | Việc cần làm |
|---|---|---|
| HTTP 400 | Payload hoặc request không hợp lệ, sai content type hoặc lỗi parse | Đọc response body và receiver log |
| HTTP 413 | Request body vượt giới hạn ở receiver hoặc proxy | So sánh body size với từng giới hạn |
| HTTP 429 | Bị giới hạn tốc độ hoặc quota | Kiểm tra rate limit, retry policy và backpressure |
| HTTP 5xx | Lỗi server, upstream hoặc exporter/storage tùy điểm trả lỗi | Xác định response do proxy hay Jaeger tạo |
| gRPC INVALID_ARGUMENT | Request không hợp lệ hoặc không thể xử lý theo schema | Kiểm tra payload và receiver log |
| gRPC RESOURCE_EXHAUSTED | Hết tài nguyên hoặc vượt giới hạn message/quota | Kiểm tra message size, memory và quota |
| gRPC UNAVAILABLE | Receiver hoặc upstream tạm thời không sẵn sàng | Kiểm tra health, mạng và retry |
| Response có partial_success | Một phần span bị từ chối | Đọc rejected_spans và error_message; xác định span bị loại |

Các mã trên là dấu hiệu chẩn đoán phổ biến, không phải bảng ánh xạ cố định cho mọi Jaeger v2 deployment. Reverse proxy có thể tự tạo HTTP 413 hoặc 502; receiver có thể trả mã khác tùy lỗi. Luôn ghi lại endpoint đã gọi, giao thức, status, response body và log của thành phần trực tiếp trả lời.

## 7. Cấu hình giới hạn ở OTLP receiver

Ví dụ sau minh họa cách đặt giới hạn request ở receiver và bảo vệ bộ nhớ cho một pipeline trace. Các trường cấu hình phải được xác nhận với phiên bản OTLP receiver và memory limiter có trong image Jaeger v2 thực tế.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        max_recv_msg_size_mib: 16
      http:
        endpoint: 0.0.0.0:4318
        max_request_body_size: 16777216

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256
  batch:
    send_batch_size: 512
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

Trong ví dụ, giới hạn gRPC và HTTP được đặt ở receiver; memory limiter kiểm soát bộ nhớ tiến trình; batch điều chỉnh cách gom span trước khi export. Backend primary cần được khai báo trong storage extension phù hợp. Đây là đoạn minh họa cho cách phân tầng cấu hình, chưa phải cấu hình production hoàn chỉnh.

Khi thay đổi giới hạn:

1. Ghi lại giá trị hiện tại và hash cấu hình.
2. Xác định giới hạn nào đang từ chối request bằng status, log hoặc metric.
3. Tăng giới hạn có kiểm soát ở đúng tầng, nếu payload hợp lệ và tài nguyên đủ.
4. Kiểm tra proxy/Ingress, receiver, exporter và storage có ngưỡng tương thích.
5. Thử với dữ liệu đại diện, theo dõi bộ nhớ và latency.
6. Ghi lại kết quả trước/sau và quyết định có giữ thay đổi hay không.

Không tăng tất cả giới hạn cùng lúc. Điều đó khiến khó xác định tầng nào gây lỗi và có thể làm tăng nguy cơ OOM hoặc quá tải storage.

## 8. Giảm kích thước span ở nơi tạo dữ liệu

Giải pháp bền vững thường bắt đầu ở instrumentation:

- Chỉ ghi attributes có ích cho truy vấn và điều tra.
- Thay request/response body bằng kích thước, content type, status hoặc một mã tương quan.
- Giới hạn độ dài exception message và stack trace nếu framework hỗ trợ.
- Tránh sao chép cùng một metadata lớn vào mọi span con.
- Không gắn token, cookie, authorization header, dữ liệu cá nhân hoặc bí mật vào span.
- Dùng event cho sự kiện quan trọng thay vì nhồi nhiều bản sao vào attributes.
- Với payload lớn, lưu dữ liệu ở hệ thống chuyên dụng và chỉ đưa một ID tham chiếu an toàn vào trace.

Ví dụ, thay vì gắn toàn bộ request body:

~~~text
Không nên:
http.request.body = toàn bộ JSON của đơn hàng

Nên cân nhắc:
http.request.body.size = 18432
order.type = "standard"
order.id_hash = "hash đã được phê duyệt"
~~~

Chỉ dùng hash hoặc identifier khi đã đánh giá khả năng suy ngược và chính sách dữ liệu. Hash một giá trị có miền đầu vào nhỏ vẫn có thể bị dò. Không đưa dữ liệu nhạy cảm vào trace chỉ vì đã mã hóa hoặc băm mà chưa có đánh giá phù hợp.

Nếu cần rút gọn attributes, hãy thực hiện trước khi export hoặc dùng processor transform/attributes đã được xác minh trong bản Collector đang chạy. Không giả định mọi processor có thể cắt chuỗi, giới hạn số events hoặc thay đổi mọi kiểu AnyValue. Hãy thử trên dữ liệu mẫu và kiểm tra trace sau biến đổi.

## 9. Phân biệt bị từ chối với bị lọc hoặc bị sampling

Một span không xuất hiện trong Jaeger có thể đã bị loại có chủ đích, chưa từng được gửi hoặc bị từ chối:

| Trường hợp | Dấu hiệu | Cách xác minh |
|---|---|---|
| Head sampling loại trace | SDK không export trace đó | Kiểm tra sampler và sampled flag |
| Filter processor loại span | Receiver nhận dữ liệu nhưng pipeline drop theo điều kiện | Kiểm tra filter config và processor metrics |
| Receiver từ chối request | HTTP/gRPC error hoặc receiver refusal metric | Kiểm tra response và receiver log |
| Partial success | Response có rejected_spans lớn hơn 0 | Ghi lại error_message và số span bị từ chối |
| Exporter/storage lỗi | Receiver nhận nhưng exporter send failures tăng | Kiểm tra exporter retry và backend log |
| Query không tìm thấy | Dữ liệu có thể đã ghi nhưng không nằm trong điều kiện tìm kiếm | Truy vấn theo trace ID, service và time range rộng hơn |

Sampling là chính sách chọn trace để lưu; rejection là kết quả xử lý không thành công hoặc giới hạn. Không nên tăng sampling rate để sửa lỗi payload, cũng không nên tăng request size limit để khắc phục filter đang loại span theo chủ đích.

## 10. Quy trình tái hiện lỗi span lớn

Để tìm ngưỡng và tầng gây lỗi, tạo một phép thử có kiểm soát:

1. Bắt đầu với một trace nhỏ đã biết là hợp lệ và xác nhận xuất hiện trong Jaeger.
2. Giữ nguyên image, receiver, storage, endpoint và generator.
3. Tăng dần một yếu tố duy nhất, ví dụ độ dài một attribute hoặc số lượng events.
4. Ghi số byte của OTLP request, số span, status và response body.
5. Lặp lại để xác định ngưỡng bắt đầu bị từ chối.
6. Nếu một span đơn lẻ vẫn thất bại khi batch chỉ có một span, kiểm tra kích thước span và giới hạn receiver/storage.
7. Nếu một span gửi được nhưng batch nhiều span thất bại, kiểm tra request size, proxy và batch limit.
8. Nếu receiver nhận nhưng storage export thất bại, giữ nguyên payload và kiểm tra backend rejection.

Không chỉ dùng số ký tự của JSON để ước lượng kích thước OTLP. Protobuf encoding có overhead riêng; compression thay đổi kích thước trên đường truyền; một request có resource/scope metadata dùng chung hoặc lặp lại tùy cách encode. Đo payload thực tế ở giao thức đang sử dụng nếu cần xác định ngưỡng chính xác.

Một bảng kết quả thử nghiệm nên có:

| Lần thử | Số span | Kích thước request | Kích thước span lớn nhất | Status/partial success | Số span bị từ chối | Kết quả trong Jaeger |
|---|---:|---:|---:|---|---:|---|
| A | 1 | Ghi số đo | Ghi số đo | Ghi phản hồi | Ghi số đo | PASS/FAIL |
| B | 10 | Ghi số đo | Ghi số đo | Ghi phản hồi | Ghi số đo | PASS/FAIL |
| C | 100 | Ghi số đo | Ghi số đo | Ghi phản hồi | Ghi số đo | PASS/FAIL |

Thay các ô hướng dẫn bằng số đo thật. Không dùng ví dụ giả định làm giới hạn mặc định cho môi trường khác.

## 11. Chẩn đoán trong Kubernetes

Trong Kubernetes, request có thể đi qua nhiều tầng: ứng dụng, sidecar, service mesh, Ingress/Gateway, Service và collector pod. Mỗi tầng có thể áp dụng timeout, body size limit, connection limit hoặc retry.

Kiểm tra theo thứ tự:

1. Xác nhận ứng dụng đang dùng đúng OTLP endpoint, protocol và TLS.
2. Kiểm tra log exporter ở ứng dụng và số span đã export.
3. Kiểm tra Ingress/Gateway policy, body size limit và access log.
4. Xác định Service đang trỏ tới đúng Jaeger v2 collector pods.
5. Đọc receiver logs/metrics ở collector và so sánh với request count phía ứng dụng.
6. Kiểm tra processor refusal/drop, memory usage và restart/OOMKilled.
7. Kiểm tra exporter errors, backend logs và storage capacity.

Nếu collector pod bị OOMKilled, xem lại memory limit của container, memory limiter và kích thước/tốc độ ingest. Tăng Kubernetes memory limit không thay thế việc kiểm soát payload; cần đánh giá cả số request đồng thời và hàng đợi exporter.

Với nhiều replica, hãy kiểm tra tất cả pod. Một số pod có thể dùng ConfigMap mới, pod khác chưa rollout; request có thể được load balancer gửi tới replica có cấu hình cũ. Ghi lại image digest, config hash và pod identity khi so sánh log.

## 12. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Hành động ưu tiên |
|---|---|---|
| HTTP 413 trước khi tới collector | Ingress hoặc proxy body limit | Kiểm tra access log và tăng đúng giới hạn nếu payload hợp lệ |
| gRPC RESOURCE_EXHAUSTED | Message quá lớn hoặc tài nguyên/quota cạn | Đo kích thước request, kiểm tra receiver limit và memory |
| INVALID_ARGUMENT hoặc lỗi parse | OTLP payload sai schema/encoding | Kiểm tra content type, serializer, trace/span ID và payload |
| HTTP/gRPC thành công nhưng rejected_spans lớn hơn 0 | Partial success | Đọc error_message và xác định loại span bị từ chối |
| Một span đơn lẻ không gửi được | Span chứa attribute/event/link quá lớn hoặc storage giới hạn | Rút gọn payload và kiểm tra storage rejection |
| Batch nhiều span bị từ chối nhưng span đơn lẻ thành công | Tổng request vượt giới hạn | Giảm batch size và kiểm tra proxy/receiver limit |
| Receiver nhận nhưng storage không có dữ liệu | Processor drop hoặc exporter/storage lỗi | Kiểm tra pipeline metrics và exporter/backend logs |
| Dữ liệu biến mất sau restart | Memory storage hoặc queue không bền vững | Xác nhận persistence và độ bền của từng queue |
| Chỉ một số replica từ chối | Cấu hình/image không đồng nhất hoặc tài nguyên lệch | So sánh pod config hash, image digest và resource usage |
| Trace có trong storage nhưng không tìm thấy | Query time range, service name, index hoặc retention | Truy vấn theo trace ID và kiểm tra backend/query logs |

## 13. Checklist vận hành

Khi xử lý một request bị từ chối, ghi lại:

- Trace ID, service name, operation và thời điểm UTC.
- OTLP protocol, endpoint, content type và transport status.
- Response body hoặc gRPC status; có partial_success, rejected_spans và error_message không?
- Kích thước request đã serialize và số span trong batch.
- Kích thước span lớn nhất, số attributes, events và links.
- Image digest, receiver config, proxy/Ingress limits và processor pipeline.
- Memory usage, queue size, exporter failures và pod restart/OOM events.
- Storage backend, write rejection và query result.

Chỉ thay đổi một giới hạn hoặc một yếu tố payload trong mỗi lần thử. Sau thay đổi, gửi lại cùng kịch bản và so sánh status, rejected span count, memory, latency và dữ liệu xuất hiện trong Jaeger. Lưu cấu hình trước/sau để có thể hoàn tác nếu tăng giới hạn làm hệ thống tiêu thụ quá nhiều tài nguyên.

## 14. Kết luận

Dữ liệu không hợp lệ, span quá lớn và request bị từ chối là các vấn đề khác nhau, dù đều có thể khiến trace không xuất hiện trong Jaeger. Hãy xác định điểm đầu tiên từ chối dữ liệu bằng phản hồi OTLP, log và metrics của receiver, processor, exporter, proxy và storage. Đọc cả partial success thay vì chỉ dựa vào HTTP/gRPC success.

Khi request quá lớn, đo riêng kích thước span và kích thước toàn batch; kiểm tra giới hạn ở SDK, receiver, proxy, Kafka nếu có và storage. Memory limiter bảo vệ tiến trình, batch điều chỉnh cách gom telemetry, còn giảm attributes/events lớn phải được xử lý ở instrumentation hoặc processor phù hợp. Tăng giới hạn chỉ sau khi xác nhận payload hợp lệ, tài nguyên đủ và mọi tầng trên đường đi có cấu hình tương thích.
