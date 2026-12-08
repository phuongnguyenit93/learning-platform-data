# Trace bị thiếu do sampling, lọc dữ liệu hoặc hết ngân sách thử lại

Khi một Trace ID không xuất hiện trong Jaeger, nguyên nhân không nhất thiết nằm ở storage. Span có thể đã bị loại ngay trong SDK bởi sampling, bị filter ở Collector, không được export vì queue đầy, hoặc bị bỏ sau khi retry hết thời gian cho phép. Cũng có trường hợp trace đã được lưu nhưng Query chưa tìm thấy do refresh, time range hoặc backend reference sai. Muốn xác định đúng nguyên nhân, cần lần theo từng ranh giới của pipeline và đối chiếu bằng Trace ID cùng Span ID.

Sampling, filtering và retry có mục đích khác nhau. Sampling chủ động giảm tỷ lệ trace được giữ; filtering loại dữ liệu theo điều kiện; retry cố gắng chuyển tiếp dữ liệu khi thành phần downstream tạm thời lỗi. Khi ngân sách retry cạn, dữ liệu có thể bị bỏ dù trước đó đã được tiếp nhận. Nếu chỉ nhìn tổng số trace trong UI hoặc một chỉ số accepted của receiver, các trường hợp này rất dễ bị nhầm lẫn.

Bài học này xây dựng quy trình điều tra từ ứng dụng đến Jaeger storage, giải thích head sampling và tail sampling, nhận diện filter processor, phân tích retry budget và queue overflow, rồi hướng dẫn kiểm thử có kiểm soát. Kết quả cần đạt là phân loại được trace bị loại có chủ đích, trace bị drop do cấu hình, trace đang chờ retry, trace bị mất sau khi retry thất bại và trace đã lưu nhưng chưa searchable.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trace không được tạo, trace bị sampling, span bị filter và trace mất ở đường export.
- Đọc W3C Trace Context và hiểu ảnh hưởng của sampled flag.
- Phân biệt head sampling, parent-based sampling, tail sampling và remote sampling strategy.
- Nhận diện các filter processor và điều kiện loại span/trace trong Collector.
- Hiểu vì sao thứ tự processor ảnh hưởng đến quyết định sampling và cấu trúc trace.
- Phân tích retry budget, backoff, sending queue và queue overflow.
- Phân biệt retry ở SDK, Collector exporter, Kafka receiver và storage writer.
- Xác định các metric/log cần đối chiếu ở từng lớp.
- Dùng Trace ID và Span ID để xác minh trace đầy đủ hay một phần.
- Thử nghiệm sampling, filtering và storage outage trong lab.
- Đề xuất thay đổi cấu hình dựa trên bằng chứng, không chỉ tăng retry hoặc sampling rate.

## 1. Trace đi qua những ranh giới nào?

Một trace được tạo từ các span trong ứng dụng, được SDK xử lý sampling rồi export đến Collector hoặc Jaeger. Collector có thể chạy processor để lọc, lấy mẫu, batch và chuyển tiếp đến storage hoặc Kafka. Jaeger Query chỉ đọc dữ liệu đã được ghi vào backend trace storage.

Luồng tổng quát:

~~~mermaid
flowchart LR
    A["Application instrumentation"] --> B["SDK sampler"]
    B -->|sampled in| C["OTLP exporter"]
    B -->|sampled out| X["Không export span"]
    C --> D["Collector receiver"]
    D --> E["Processors: filter / sampling / batch"]
    E --> F["Exporter queue + retry"]
    F --> G["Kafka hoặc Jaeger storage"]
    G --> H["Trace storage"]
    H --> I["Jaeger Query"]
~~~

Trong kiến trúc có Kafka, thêm một ranh giới giữa exporter và storage:

~~~mermaid
flowchart LR
    A["Collector"] --> B["Kafka topic"]
    B --> C["Jaeger Ingester"]
    C --> D["Storage exporter"]
    D --> E["Trace storage"]
    E --> F["Jaeger Query"]
~~~

Ở mỗi ranh giới, câu hỏi cần trả lời khác nhau:

| Ranh giới | Câu hỏi | Bằng chứng |
|---|---|---|
| Instrumentation → SDK | Span có được tạo không? | Application instrumentation/log |
| SDK sampler | Span có được chọn để export không? | Sampler config, sampled flag, SDK metrics |
| SDK → Collector | Export request có thành công không? | OTLP response và exporter metrics |
| Receiver → processors | Collector có nhận span không? | Accepted/refused spans |
| Processors | Span/trace có bị loại không? | Filter/sampling config, dropped metrics |
| Exporter queue/retry | Batch có được gửi thành công không? | Queue size, send failures, retry logs |
| Kafka | Record đã được broker nhận và consumer xử lý chưa? | Producer result, offsets, consumer lag |
| Storage | Backend đã xác nhận ghi chưa? | Storage response, item-level errors |
| Query | Trace có thể tìm kiếm không? | Truy vấn theo Trace ID |

Một metric ở đầu pipeline không chứng minh các bước phía sau đã hoàn tất. Ví dụ receiver accepted tăng chỉ cho biết Collector nhận span; nó không xác nhận filter giữ lại span, exporter gửi thành công hoặc backend đã lưu.

## 2. Phân biệt trace không được tạo, trace bị sampling và trace bị mất

Trước khi điều tra storage, cần xác định trace có thực sự được tạo hay không.

- **Không được tạo:** code không tạo span, instrumentation chưa bao phủ đường code hoặc context không được truyền.
- **Bị sampling:** sampler quyết định không export span/trace.
- **Bị filtering:** span đã đến một processor nhưng bị loại theo điều kiện.
- **Export failure:** span được chọn nhưng không thể gửi đến Collector hoặc downstream.
- **Retry exhausted:** thành phần đã thử lại nhưng vượt thời gian/ngân sách hoặc queue không thể giữ thêm dữ liệu.
- **Storage rejection:** backend từ chối document/span, ví dụ mapping conflict hoặc lỗi xác thực.
- **Chưa searchable:** dữ liệu đã được ghi nhưng Query chưa thấy do refresh, index/alias hoặc truy vấn sai.
- **Trace partial:** một số span được giữ, số khác bị sampling/filter/drop hoặc không truyền được context.

Bảng phân biệt ban đầu:

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| Không có Trace ID ở bất kỳ lớp nào | Không tạo span hoặc SDK sample out | Instrumentation và SDK sampler |
| SDK không export span | Head sampler loại hoặc exporter lỗi | SDK sampler result và export response |
| Collector nhận ít span hơn ứng dụng gửi | Sampling ở SDK, network loss hoặc receiver rejection | SDK metrics, OTLP response |
| Receiver accepted cao nhưng exporter sent thấp | Processor drop, queue hoặc exporter failure | Processor config/metrics và exporter queue |
| Một trace chỉ có root hoặc thiếu child | Parent context mất, sampling không nhất quán hoặc filter span | Trace context và Span ID |
| Collector gửi thành công nhưng Ingester lag | Kafka consumer hoặc storage bottleneck | Consumer group lag và Ingester logs |
| Retry errors tăng rồi queue giảm bất thường | Retry budget hết hoặc queue overflow | Retry logs, enqueue failures, dropped spans |
| Storage write success nhưng Query không thấy | Refresh, index alias, time range hoặc Query target | Backend document và Query storage config |

Không gọi mọi trường hợp “mất trace”. Sampling có thể là hành vi đúng theo policy; filtering có thể là rule được thiết kế; retry exhaustion thường là lỗi độ tin cậy; còn Query visibility delay có thể chỉ là độ trễ bình thường.

## 3. Head sampling ở SDK

Head sampling đưa ra quyết định sớm khi span/trace bắt đầu, thường tại SDK trong ứng dụng. Vì quyết định được đưa ra trước khi biết toàn bộ diễn biến của request, head sampler không thể ưu tiên trace chỉ vì một span con về sau gặp lỗi hoặc tổng latency trở nên cao.

Các sampler thường gặp trong OpenTelemetry SDK:

- `AlwaysOn`: chọn mọi trace.
- `AlwaysOff`: không chọn trace nào.
- `TraceIdRatioBased`: chọn theo tỷ lệ dựa trên Trace ID.
- `ParentBased`: quyết định dựa trên trạng thái sampling của parent, kết hợp sampler cho root và các loại parent.

Tên và cách cấu hình cụ thể phụ thuộc SDK/ngôn ngữ. Không giả định biến môi trường hay option giống nhau ở mọi implementation.

### Sampled flag trong Trace Context

W3C Trace Context truyền trạng thái sampling trong cờ của `traceparent`. Ví dụ:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Phần cuối `-01` biểu thị sampled flag được bật. `-00` biểu thị sampled flag không được bật. Đây là thông tin để các thành phần downstream phối hợp quyết định tracing; không nên diễn giải nó như bằng chứng span đã được lưu trong Jaeger.

Nếu một service nhận context có sampled flag tắt và dùng ParentBased sampler, SDK thường kế thừa quyết định không lấy mẫu từ parent. Điều này giúp giữ tính nhất quán giữa các service, nhưng cũng có nghĩa một request đã bị loại ở đầu chuỗi khó có thể được khôi phục ở service phía sau.

### Ví dụ ParentBased sampler

Mẫu cấu hình khái quát cho SDK:

~~~text
Sampler: ParentBased(TraceIdRatioBased(0.10))
Root spans: sample 10%
Remote sampled parent: inherit sampled
Remote unsampled parent: inherit not sampled
Local sampled parent: inherit sampled
Local unsampled parent: inherit not sampled
~~~

Các option thực tế cần tra trong SDK của ngôn ngữ đang dùng. Mục tiêu là chọn tỷ lệ cho root trace và đảm bảo các span con theo cùng quyết định.

### Dấu hiệu sampling ở SDK

- Trace ID không xuất hiện ở Collector receiver.
- SDK sampler được cấu hình tỷ lệ thấp hoặc AlwaysOff.
- Số span được SDK export thấp hơn số span instrumentation tạo.
- ParentBased sampler kế thừa trạng thái unsampled từ upstream.
- Không có exporter error tương ứng với trace bị thiếu.

Nếu SDK đã sample out, Collector và Jaeger không thể lưu lại span đó vì chưa từng nhận nó. Tăng storage capacity hoặc retry budget sẽ không khôi phục được dữ liệu đã bị loại trước export.

## 4. Head sampling và tail sampling khác nhau thế nào?

Head sampling quyết định sớm; tail sampling đợi đủ thông tin về trace trong một khoảng thời gian rồi mới quyết định giữ hay loại. Tail sampling có thể chọn trace dựa trên lỗi, latency, attributes hoặc policy kết hợp.

| Tiêu chí | Head sampling | Tail sampling |
|---|---|---|
| Thời điểm quyết định | Khi trace/span bắt đầu | Sau khi nhận các span của trace trong decision window |
| Thông tin có sẵn | Chưa biết kết quả cuối | Có thể biết status, latency và attributes của các span đã đến |
| Chọn trace lỗi | Không thể dựa trên lỗi xảy ra sau quyết định | Có thể giữ trace có span ERROR |
| Bộ nhớ | Thường thấp hơn | Cần giữ trace/span chờ quyết định |
| Yêu cầu routing | Parent-based giúp đồng nhất context | Các span cùng Trace ID phải đến cùng tail sampler |
| Rủi ro | Bỏ lỡ lỗi hiếm do sample out sớm | Mất trace nếu span không đến đủ, decision window quá ngắn hoặc buffer đầy |

Tail sampling không thể phục hồi span đã bị head sampling loại ở SDK. Nếu SDK không export trace, tail sampler không có dữ liệu để đánh giá.

### Điều kiện để tail sampling hoạt động đúng

- SDK phải gửi đủ span cần thiết đến Collector.
- Các span cùng Trace ID phải được định tuyến đến cùng tail-sampling instance.
- Decision window phải đủ dài cho trace đến trễ.
- Bộ nhớ phải đủ cho số trace đang chờ.
- Các policy phải được kiểm tra theo đúng semantics của processor.
- Downstream exporter phải giữ dữ liệu sau khi tail sampler quyết định giữ.

Nếu các span của cùng trace bị phân phối ngẫu nhiên sang nhiều Collector replicas, mỗi tail sampler chỉ nhìn thấy một phần trace. Dùng load balancing theo Trace ID hoặc cơ chế routing bảo đảm trace affinity trước tail sampler.

### Ví dụ tail_sampling processor

Ví dụ sau dùng OpenTelemetry Collector Contrib. Chỉ sử dụng nếu distribution đang chạy có component `tail_sampling`; Jaeger v2 image không mặc nhiên chứa mọi Contrib processor.

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024

  tail_sampling:
    decision_wait: 15s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1500

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
~~~

Các con số chỉ minh họa cho lab. Cần sizing theo trace rate, số span/trace, kích thước attributes, decision window và giới hạn memory. `num_traces` không phải giới hạn tổng trace trong storage; nó liên quan đến năng lực giữ trace chờ quyết định của processor.

Nếu tail sampler hết bộ nhớ hoặc không thể giữ trace trong decision window, một số trace có thể bị drop hoặc quyết định không như mong đợi. Theo dõi processor metrics và log của đúng phiên bản để xác nhận hành vi thực tế.

## 5. Remote sampling strategy và thay đổi policy

Một số triển khai dùng remote sampling để SDK lấy sampling strategy từ Jaeger hoặc một control plane. Điều này cho phép thay đổi tỷ lệ theo service mà không phải phát hành lại ứng dụng.

Khi trace bị thiếu, kiểm tra:

- SDK có kết nối được endpoint remote sampling không?
- Strategy trả về có đúng service name không?
- Endpoint có trả policy mặc định khi service chưa được khai báo không?
- Cache strategy ở SDK còn giữ giá trị cũ không?
- Sampling policy có thay đổi gần thời điểm xảy ra sự cố không?
- Các service dùng cùng policy hoặc parent-based propagation không?

Remote sampling chỉ điều khiển quyết định sampler của SDK tương ứng. Nó không phải bằng chứng rằng Collector đã nhận span và không thay thế việc kiểm tra filter, exporter hay storage.

Ghi lại versioned sampling policy, thời điểm áp dụng và tỷ lệ theo service. Nếu một policy thay đổi từ 100% xuống 5%, số trace tìm được có thể giảm mạnh nhưng đó không phải storage outage.

## 6. Filtering trong OpenTelemetry Collector

Filter processor loại telemetry dựa trên điều kiện. Nó có thể loại span theo attributes, resource attributes, span name, status hoặc các biểu thức OTTL được hỗ trợ. Một rule quá rộng hoặc sai kiểu dữ liệu có thể vô tình loại nhiều span hơn dự kiến.

Ví dụ loại health-check spans:

~~~yaml
processors:
  filter/drop-health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [filter/drop-health, batch]
      exporters: [jaeger_storage_exporter]
~~~

Đây là ví dụ minh họa. Cú pháp OTTL và tên field phải được xác nhận với phiên bản filter processor đang dùng. Nếu attribute không tồn tại, kiểu dữ liệu khác hoặc điều kiện đánh giá lỗi, hành vi phụ thuộc `error_mode` và phiên bản component.

### Filter span khác filter trace

Một trace có thể chứa nhiều span. Nếu chỉ loại span `GET /health`, các span còn lại vẫn có thể được lưu; Jaeger hiển thị một trace không đầy đủ. Nếu policy loại mọi span thuộc trace hoặc sampling processor quyết định drop cả trace, Trace ID có thể biến mất hoàn toàn.

Cần phân biệt:

- **Span filtering:** chỉ bỏ span thỏa điều kiện.
- **Trace sampling:** quyết định giữ hoặc loại tập span của trace.
- **Resource filtering:** có thể loại toàn bộ span thuộc một resource/service.
- **Routing:** chuyển telemetry sang exporter/backend khác; trace có thể nằm ở nơi khác.
- **Transform:** đổi tên hoặc xóa attribute; truy vấn theo tag cũ có thể không tìm thấy dù trace vẫn tồn tại.

### Thứ tự processor rất quan trọng

Ví dụ nếu filter xóa span lỗi trước tail sampler, tail sampler không còn thấy trạng thái ERROR và có thể loại trace đáng lẽ được giữ. Nếu filter bỏ child span trước khi ghi, trace sẽ bị thiếu quan hệ dù root vẫn còn.

Nguyên tắc:

1. Đặt memory limiter sớm để bảo vệ tiến trình.
2. Đảm bảo tail sampler nhìn thấy các span cần cho policy.
3. Chỉ filter span sau quyết định tail sampling nếu policy phụ thuộc span đó.
4. Batch ở vị trí phù hợp sau các processor cần nhìn toàn bộ trace.
5. Kiểm tra pipeline thực tế và metrics sau mỗi thay đổi.

Không copy một thứ tự processor từ ví dụ khác mà không xác định mục tiêu policy.

## 7. Kiểm tra filter có vô tình loại dữ liệu không

Với mỗi filter rule, ghi rõ:

| Thuộc tính | Câu hỏi |
|---|---|
| Owner | Ai tạo và phê duyệt rule? |
| Scope | Rule áp dụng cho service, namespace hay mọi trace? |
| Condition | Điều kiện OTTL chính xác là gì? |
| Missing attribute | Nếu attribute không tồn tại thì giữ hay loại? |
| Error mode | Lỗi biểu thức có làm drop hay tiếp tục? |
| Expected volume | Ước tính số span bị loại? |
| Validation | Có fixture bao phủ match và non-match không? |
| Rollback | Cách tắt rule nếu tỷ lệ drop bất thường? |

Một filter rule cần có test cho cả trường hợp match và không match. Ví dụ, nếu muốn loại đúng health check, test một span có route `/health` và một span có route `/orders`; xác nhận chỉ span đầu bị loại.

Không dùng tổng số span giảm làm bằng chứng rule hoạt động đúng. Đối chiếu Trace ID/Span ID và processor dropped metrics.

## 8. Retry budget là gì?

Retry budget là giới hạn thời gian, số lần thử hoặc tài nguyên mà một thành phần dành để gửi lại dữ liệu sau lỗi tạm thời. Nó ngăn request hoặc queue chờ vô hạn, nhưng khi budget hết, dữ liệu có thể bị bỏ hoặc trả lỗi về upstream.

Retry xuất hiện ở nhiều lớp:

| Lớp | Thứ được retry | Cần kiểm tra |
|---|---|---|
| Application SDK exporter | OTLP export batch | SDK retry/backoff, timeout và exporter queue |
| Collector exporter | Batch gửi tới Jaeger storage, Kafka hoặc OTLP backend | retry_on_failure, max_elapsed_time, queue |
| Kafka producer | Record publish vào broker | producer retries, delivery timeout, acknowledgements |
| Kafka consumer/Ingester | Xử lý record và ghi storage | offset commit, message marking, retry |
| Jaeger storage writer | Bulk/CQL/insert operation | sync/async mode và backend response |
| Client gọi API | Request nghiệp vụ hoặc query | application retry policy, idempotency |

Không gộp các budget này thành một con số. SDK có thể đã retry thành công đến Collector, trong khi Collector exporter hết budget khi ghi storage. Hoặc Kafka producer đã publish record thành công nhưng Ingester retry storage quá lâu và consumer lag tăng.

### Exponential backoff

Retry thường dùng exponential backoff có giới hạn:

~~~text
delay(n) = min(initial_interval × multiplier^n, max_interval)
~~~

Có thể thêm jitter để tránh nhiều Collector cùng retry một lúc sau khi backend phục hồi. Các tham số thực tế tùy exporter/component.

### max_elapsed_time

OpenTelemetry Collector exporter helper có thể cấu hình `retry_on_failure.max_elapsed_time`. Giá trị này giới hạn tổng thời gian retry theo semantics của phiên bản component; một số phiên bản dùng 0 để biểu thị không giới hạn thời gian. Xác minh tài liệu đúng release trước khi dựa vào giá trị này trong production.

Không giới hạn retry vô thời hạn nếu queue chỉ nằm trong RAM và không có back-pressure/durability phù hợp. Khi process restart hoặc queue đầy, dữ liệu vẫn có thể mất.

## 9. Retry budget hết và queue overflow

Retry không tạo thêm capacity cho hệ thống. Nếu backend liên tục chậm hơn tốc độ dữ liệu đến, queue sẽ tăng cho đến khi đầy. Khi đầy, exporter có thể từ chối thêm batch, block caller hoặc báo lỗi tùy cấu hình.

Các tình huống:

- **Retry budget exhausted:** exporter dừng retry batch sau khi vượt giới hạn.
- **Queue full:** không còn chỗ giữ batch mới.
- **Enqueue failure:** batch không vào được queue.
- **Process restart:** queue trong memory mất nếu không persistent.
- **Backend rejects item:** retry vô ích nếu lỗi mapping/auth/schema là lỗi terminal.
- **Network timeout:** backend có thể đã nhận write nhưng response bị mất; retry có thể gây replay/duplicate.

Ví dụ cấu hình retry và sending queue:

~~~yaml
exporters:
  otlp:
    endpoint: telemetry-backend:4317
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 10m
    sending_queue:
      enabled: true
      num_consumers: 4
      queue_size: 5000
~~~

Các field và default phải được kiểm tra theo exporter/version. `queue_size` có thể được tính theo request hoặc theo sizer tùy implementation. Không coi con số 5000 là 5000 trace; một queue item có thể chứa batch với nhiều span.

### Queue trong RAM và persistent queue

Queue trong RAM giúp hấp thụ lỗi ngắn nhưng không tồn tại qua process restart. Một số exporter hỗ trợ persistent queue qua storage extension; component và cấu hình phải được xác minh trước khi sử dụng. Persistent queue cũng cần disk capacity, permission, backup/cleanup và monitoring.

Nếu dùng Kafka làm buffer, Kafka giữ record theo topic retention, nhưng Collector vẫn cần xử lý lỗi producer và Ingester cần commit offset sau khi storage write hoàn tất nếu muốn delivery guarantee phù hợp.

## 10. Storage writer sync/async ảnh hưởng retry ra sao?

Với Elasticsearch/OpenSearch, Jaeger storage writer có thể dùng sync hoặc async write mode:

- **Async:** đưa span vào client-side buffer và trả success trước khi bulk flush hoàn tất. Lỗi flush sau đó có thể không được truyền ngược về pipeline.
- **Sync:** chờ Bulk API và trả lỗi khi backend từ chối write, giúp exporter retry hoặc truyền lỗi về receiver.

Nếu mục tiêu là phát hiện storage write failure, sync mode giúp acknowledgement rõ hơn. Tuy nhiên, cần phối hợp pipeline và exporter queue để không có thành phần xác nhận sớm. Với Kafka Ingester, cần kiểm tra message marking và `wait_for_result` để offset không commit trước khi storage trả kết quả.

Sync mode không sửa được sampling hoặc filter. Nó cũng không tự bảo đảm dữ liệu không mất nếu retry budget, queue hoặc backend durability được cấu hình không phù hợp.

### Bulk HTTP success chưa đủ

Elasticsearch/OpenSearch Bulk API có thể trả HTTP 200 nhưng một số item bên trong bị từ chối. Cần kiểm tra từng item, mapping errors và poison-pill handling. Retry một document bị mapping conflict thường không làm nó thành công; cần sửa mapping/dữ liệu, drop theo policy hoặc chuyển dead-letter.

## 11. Kafka offset và retry của Ingester

Trong kiến trúc Collector → Kafka → Ingester → storage, Kafka có thể giữ record trong lúc storage unavailable. Tuy nhiên, điều đó chỉ có ích nếu Ingester không commit offset quá sớm.

Để giữ at-least-once semantics, kiểm tra:

- Kafka receiver message marking chỉ sau khi pipeline xử lý thành công.
- Lỗi xử lý không bị skip.
- Không có batch processor xác nhận trước storage write.
- Exporter queue dùng `wait_for_result: true` khi cần chờ storage result.
- Queue overflow được xử lý bằng back-pressure phù hợp.
- Retry không bỏ record ngoài ý muốn.
- Elasticsearch/OpenSearch dùng sync writer nếu cần truyền lỗi storage về pipeline.
- Kafka retention đủ dài cho outage và catch-up.

Ví dụ các phần cấu hình quan trọng:

~~~yaml
receivers:
  kafka:
    brokers: [kafka-1:9092, kafka-2:9092]
    traces:
      topics: [jaeger-spans]
      encoding: otlp_proto
    message_marking:
      after: true
      on_error: false

processors: []

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store
    retry_on_failure:
      enabled: true
      max_elapsed_time: 0
    queue:
      wait_for_result: true
      block_on_overflow: true
~~~

Đây là phần minh họa; cấu hình hoàn chỉnh cần có Jaeger storage extension, backend, service pipeline, authentication và queue sizing. At-least-once có thể replay record nếu Ingester ghi thành công nhưng dừng trước khi offset commit. Không gọi đây là exactly-once.

## 12. Sampling và filtering có thể tạo partial trace

Một trace có thể được lưu một phần nếu sampling/filtering không nhất quán giữa các service hoặc processor chỉ loại một số span.

Ví dụ:

- Service A sample in root span.
- Service B nhận context nhưng dùng sampler không kế thừa parent đúng cách.
- Child span ở B bị sample out.
- Jaeger lưu root span ở A nhưng không có child span ở B.

Hoặc filter loại span có `http.route` bằng `/checkout` nhưng giữ các span con ở payment service. Trace ID vẫn xuất hiện, nhưng timeline thiếu một phần quan hệ.

### Cách kiểm tra partial trace

1. Lấy Trace ID từ log/application response.
2. Truy vấn trace trực tiếp theo ID.
3. Ghi toàn bộ Span ID hiện có.
4. So sánh với manifest hoặc instrumentation expectation.
5. Kiểm tra parent span ID bị thiếu.
6. Kiểm tra service name của span còn lại.
7. Đối chiếu sampler và filter config ở từng service/Collector.
8. Kiểm tra exporter errors theo thời điểm span được tạo.

Không chỉ kiểm tra trace có xuất hiện hay không. Với trace quan trọng, hãy kiểm tra span completeness và parent-child edges.

## 13. Phân tích metric và log theo pipeline

Tên metric thay đổi theo OpenTelemetry Collector version và cách build distribution. Một số tên phổ biến trong các phiên bản hiện đại có prefix `otelcol_`; hãy xem endpoint metrics thực tế để xác nhận.

| Metric/nhóm | Ý nghĩa | Dấu hiệu cần tìm |
|---|---|---|
| `otelcol_receiver_accepted_spans` | Số span receiver chấp nhận | Có tăng theo traffic test không? |
| `otelcol_receiver_refused_spans` | Span receiver từ chối | Có tăng do overload/protocol không? |
| `otelcol_processor_dropped_spans` | Span bị processor drop | Có spike cùng thời điểm trace mất không? |
| `otelcol_exporter_sent_spans` | Span export thành công | Có thấp hơn accepted sau khi tính filter không? |
| `otelcol_exporter_send_failed_spans` | Span export thất bại | Có tăng khi backend unavailable không? |
| `otelcol_exporter_enqueue_failed_spans` | Không enqueue được span | Có queue overflow không? |
| Exporter queue size/capacity | Mức sử dụng queue | Queue có tăng tới giới hạn không? |
| Retry counters/logs | Số lần retry và lỗi | Budget có hết hoặc lỗi lặp không? |
| Kafka consumer lag | Record chưa được Ingester xử lý | Lag có tăng hoặc partition bị kẹt không? |

Tên metric cụ thể phải được xác minh trên phiên bản đang chạy; một số build không xuất tất cả metric trên. Đừng tạo alert trên một metric chưa tồn tại hoặc đã đổi tên.

### Log cần giữ

Ghi log có cấu trúc với:

- Timestamp UTC.
- Service name và deployment environment.
- Trace ID/Span ID nếu component có ghi.
- Component, pipeline và exporter name.
- Error type, status code và retry attempt.
- Queue size/capacity.
- Kafka topic, partition và offset.
- Storage backend/index và item-level rejection.

Tránh log toàn bộ span attributes hoặc payload có dữ liệu nhạy cảm. Trong production, dùng sampling/log level có kiểm soát và giữ đủ correlation fields để điều tra.

## 14. Quy trình điều tra trace bị thiếu

Dùng quy trình sau theo thứ tự, không nhảy thẳng đến storage.

### Bước 1 — Xác nhận Trace ID

Lấy Trace ID từ application log, test manifest hoặc response header. Kiểm tra định dạng 32 ký tự hex và không nhầm với Span ID. Xác nhận timestamp/time range và service name.

### Bước 2 — Xác nhận span được tạo

Kiểm tra instrumentation và SDK. Nếu ứng dụng không tạo span hoặc tạo context mới ngoài trace hiện tại, Jaeger không thể hiển thị span đó.

### Bước 3 — Kiểm tra SDK sampling

Đọc sampler config, parent-based behavior, remote sampling policy và sampled flag. Nếu sample out ở SDK, Collector không nhận span.

### Bước 4 — Kiểm tra OTLP export

Xác minh endpoint, TLS/auth, exporter response, timeout và retry. Nếu client nhận lỗi, kiểm tra liệu SDK có retry hay batch đã hết budget.

### Bước 5 — Kiểm tra Collector receiver

Tìm accepted/refused spans và receiver errors. Nếu receiver không nhận span, kiểm tra network, protocol, authentication, payload và resource limits.

### Bước 6 — Kiểm tra processors

Đọc thứ tự pipeline và từng filter/sampling rule. Đối chiếu dropped metrics, OTTL expression và resource attributes. Kiểm tra span bị drop hay trace bị loại toàn bộ.

### Bước 7 — Kiểm tra exporter queue và retry

Đối chiếu send failures, enqueue failures, queue saturation, retry budget và process restart. Xác định batch có còn được giữ để retry hay đã bị bỏ.

### Bước 8 — Nếu có Kafka, kiểm tra offset

Xác nhận record có trong topic, consumer group đã đọc đến đâu, lag theo partition và offset commit. Nếu offset đã tiến trong khi storage chưa ghi, kiểm tra message marking và wait-for-result.

### Bước 9 — Kiểm tra storage acknowledgement

Kiểm tra storage writer sync/async, backend response, bulk item failures, mapping conflict, authentication và cluster health.

### Bước 10 — Kiểm tra Query/search visibility

Tìm trực tiếp theo Trace ID. Kiểm tra Query storage reference, index/alias, time range, refresh delay và retention. Nếu document có trong backend nhưng Query không thấy, điều tra lớp đọc.

### Bảng quyết định nhanh

| Bằng chứng cuối cùng | Kết luận gần nhất | Hướng xử lý |
|---|---|---|
| Không có span ở Collector, sampled flag tắt | SDK sampling | Kiểm tra sampler/parent context |
| Receiver accepted, processor dropped tăng | Filter/sampling trong Collector | Kiểm tra rule và thứ tự processor |
| Exporter failed, queue tăng | Backend chậm/unavailable | Kiểm tra retry budget và capacity |
| Enqueue failed, queue đầy | Queue overflow | Tăng capacity có tính toán hoặc back-pressure |
| Kafka record tồn tại, lag tăng | Ingester chưa catch up | Kiểm tra storage và consumer |
| Offset đã commit, storage không có span | Acknowledgement/commit quá sớm hoặc record bị loại | Kiểm tra message marking và pipeline |
| Storage có document, Query rỗng | Search/query issue | Kiểm tra refresh, alias và Query target |
| Trace có root nhưng thiếu child | Partial trace | Kiểm tra sampling/filter/context propagation |

## 15. Kiểm thử sampling và filtering có kiểm soát

Tạo một lab với service name riêng và một bộ trace biết trước. Không dùng dữ liệu production để thử policy drop.

### Bộ trace kiểm thử

Tạo các nhóm:

- 100 trace bình thường.
- 20 trace có ít nhất một span status ERROR.
- 20 trace có latency vượt ngưỡng.
- 20 trace có attribute được filter.
- 20 trace không có attribute đó.
- 20 trace có nhiều service và parent-child spans.

Mỗi trace cần Trace ID duy nhất và manifest Span ID dự kiến. Dùng một run ID chung để lọc dữ liệu thử.

### Thử head sampling

1. Chạy sampler 100% để xác nhận instrumentation tạo đủ trace.
2. Ghi baseline Trace ID và Span ID.
3. Đổi sampler sang tỷ lệ thấp hơn, ví dụ 10%.
4. Gửi một tập lớn hơn để giảm sai số ngẫu nhiên.
5. Đối chiếu tỷ lệ trace được export.
6. Xác nhận trace sample out không xuất hiện ở Collector.
7. Khôi phục policy baseline.

Không kỳ vọng chính xác 10 trace trong mỗi 100 trace vì sampling theo xác suất; tỷ lệ quan sát cần được đánh giá trên tập đủ lớn.

### Thử tail sampling

1. Đảm bảo SDK export các trace đến Collector.
2. Route các span cùng Trace ID đến cùng tail sampler.
3. Tạo policy giữ trace có ERROR và trace chậm.
4. Tạo trace lỗi, trace chậm và trace bình thường.
5. Đợi hết decision window.
6. Kiểm tra trace nào được giữ.
7. Theo dõi memory, decision cache và dropped spans.
8. Thử tăng tải để đánh giá capacity.

Nếu Jaeger binary không có tail_sampling processor, dùng Collector distribution có component đó hoặc một lớp Collector phù hợp. Xác minh bằng component list trước khi triển khai.

### Thử filter

1. Tạo span có attribute match rule.
2. Tạo span không match.
3. Kiểm tra filter dropped metric.
4. Truy vấn Trace ID và so sánh Span ID.
5. Thử attribute bị thiếu hoặc sai kiểu.
6. Kiểm tra error_mode và log.
7. Tắt rule để xác nhận trace đầy đủ trở lại.

## 16. Kiểm thử retry budget và queue exhaustion

Chỉ thực hiện trong môi trường lab. Dùng backend test có thể chặn network hoặc trả lỗi có kiểm soát.

### Baseline

- Gửi 100 trace có manifest.
- Xác nhận tất cả trace searchable.
- Ghi exporter queue size, send latency và error counters.
- Ghi retry settings thực tế.
- Ghi thời gian từ export đến search visibility.

### Mô phỏng outage ngắn

1. Làm backend unavailable trong thời gian ngắn hơn retry budget.
2. Tiếp tục gửi trace có Trace ID mới.
3. Quan sát retry/backoff và queue.
4. Khôi phục backend trước khi budget hết.
5. Xác nhận queue drain và trace xuất hiện.
6. Đối chiếu manifest.

Kết quả mong đợi: nếu queue đủ và retry còn hiệu lực, batch có thể được gửi sau recovery.

### Mô phỏng outage dài

1. Làm backend unavailable lâu hơn retry budget.
2. Gửi trace với run ID khác.
3. Quan sát exporter send failures và queue.
4. Xác định thời điểm retry dừng hoặc queue đầy.
5. Khôi phục backend.
6. Kiểm tra batch nào còn được giữ, batch nào đã bị drop hoặc trả lỗi.
7. Đối chiếu Trace ID và Span ID.

Không giả định mọi exporter đều drop theo cùng cách khi budget hết. Một số trả lỗi về pipeline/client; một số có queue riêng; một số có thể tiếp tục retry khi cấu hình không giới hạn. Phải đọc semantics của component đang dùng và xác nhận bằng log/metrics.

### Queue saturation

Tăng test rate có kiểm soát cho đến khi queue tiến gần capacity. Quan sát:

- Queue size/capacity.
- Enqueue failures.
- Caller latency/back-pressure.
- Memory usage.
- Exporter failures.
- Retry count.
- Số Trace ID cuối cùng searchable.

Không tăng queue vô hạn. Queue lớn chỉ trì hoãn thời điểm đầy và tiêu thụ thêm RAM/disk; nó không sửa bottleneck backend.

## 17. Phân biệt retry của telemetry với retry của request nghiệp vụ

Application có thể retry HTTP request khi downstream lỗi. Mỗi lần retry có thể:

- Tiếp tục cùng trace context và tạo span attempt mới.
- Tạo một trace mới nếu context bị mất hoặc khởi tạo lại.
- Tạo nhiều Trace ID cho một thao tác nghiệp vụ.
- Tạo duplicate business operation nếu API không idempotent.

Telemetry exporter retry lại có mục đích khác: gửi lại batch span đã tạo. Vì vậy, một thao tác nghiệp vụ có thể có nhiều trace, và một trace có thể chứa nhiều attempt span.

Khi đối chiếu missing trace, ghi rõ:

- Trace ID của từng attempt.
- Parent-child relationship.
- Business request/correlation ID đã được bảo vệ.
- Export retries và application retries.
- Idempotency key nếu nghiệp vụ có dùng.

Không dùng business retry count làm số lần exporter retry. Cũng không gộp nhiều Trace ID thành một trace chỉ vì chúng cùng request ID.

## 18. Chọn policy để giữ trace có giá trị

Không phải mọi trace đều cần lưu với cùng tỷ lệ. Có thể kết hợp:

- Head sampling tỷ lệ thấp cho traffic bình thường.
- Parent-based propagation để các service nhất quán.
- Tail sampling giữ trace lỗi hoặc latency cao.
- Filter loại health-check hoặc noise đã xác định.
- Attribute/resource policy giữ các workload quan trọng.
- Retention khác nhau cho môi trường hoặc loại dữ liệu nếu storage hỗ trợ.

Tuy nhiên, head sampling thấp sẽ loại trace trước khi tail sampler nhìn thấy chúng. Nếu muốn tail sampling quyết định dựa trên lỗi/latency, phải bảo đảm upstream không loại trace đó trước. Có thể giữ 100% trong một phạm vi/route được chọn hoặc thiết kế head policy phù hợp với tail policy.

### Ưu tiên policy theo rủi ro

| Loại trace | Chính sách gợi ý | Lưu ý |
|---|---|---|
| Lỗi nghiêm trọng | Tail keep theo status ERROR | Chỉ hiệu quả nếu trace đến đầy đủ |
| Request chậm | Tail keep theo latency | Decision window và capacity phải đủ |
| Traffic bình thường | Head sample theo tỷ lệ | Đánh giá tỷ lệ trên volume lớn |
| Health check | Filter theo route/resource cụ thể | Tránh điều kiện quá rộng |
| Security/audit-sensitive flows | Policy giữ theo service/attribute được kiểm soát | Kiểm tra quyền truy cập và retention |
| Synthetic monitoring | Giữ tỷ lệ cao hoặc 100% trong phạm vi test | Dùng service name riêng |

Đừng đưa dữ liệu nhạy cảm vào attributes chỉ để làm sampling rule. Dùng resource/attribute ít nhạy cảm và giới hạn cardinality.

## 19. Bảng nguyên nhân và cách khắc phục

| Nguyên nhân | Dấu hiệu | Cách khắc phục |
|---|---|---|
| SDK head sampler loại trace | Không có ở Collector, sampled flag không bật | Sửa sampler policy hoặc tăng tỷ lệ cho service quan trọng |
| ParentBased kế thừa unsampled | Service con không export span | Kiểm tra propagation và sampler của upstream |
| Remote sampling policy sai | Một service giảm trace đột ngột | Kiểm tra policy version/cache/service name |
| Tail sampler không nhận đủ trace | Partial trace hoặc quyết định sai | Route theo Trace ID và tăng decision window/capacity |
| Filter OTTL quá rộng | Processor dropped spans tăng | Thu hẹp điều kiện và thêm test match/non-match |
| Filter trước tail sampler | Trace lỗi không được giữ | Đổi thứ tự để tail sampler nhìn thấy span cần thiết |
| Retry budget quá ngắn | Send failures rồi dừng retry | Tăng budget có tính toán hoặc sửa backend capacity |
| Queue quá nhỏ | Enqueue failures/queue full | Tính lại queue và bật back-pressure phù hợp |
| Process restart khi queue RAM còn dữ liệu | Mất batch đang chờ | Dùng persistent queue nếu component hỗ trợ hoặc Kafka buffer |
| ES/OS async writer | Client success nhưng bulk flush lỗi | Dùng sync nếu cần error propagation |
| Kafka offset commit sớm | Offset tiến nhưng storage thiếu trace | Message marking after, wait_for_result và retry |
| Poison pill/mapping rejection | Một batch lỗi lặp lại | Sửa mapping, drop theo policy hoặc dead-letter |
| Search refresh delay | Storage có document nhưng Query chưa thấy | Chờ refresh và kiểm tra index/alias |
| Query đọc sai backend | Writer có dữ liệu, UI không có | Đồng bộ storage reference và endpoint |
| Retention hết hạn | Trace cũ biến mất | Kiểm tra TTL/ILM và Kafka retention |

## 20. Mẫu báo cáo điều tra

Mỗi incident nên lưu bằng chứng theo Trace ID và thời điểm UTC:

~~~text
Incident ID:
Environment:
Jaeger version:
Collector distribution/version:
SDK language/version:
Storage backend/version:
Kafka enabled: yes/no

Trace ID:
Expected Span IDs:
Observed Span IDs:
Service names:
Time range UTC:

SDK sampler:
Parent sampled flag:
Remote sampling policy:
Collector filter rules:
Tail sampling policies:
Processor order:

Receiver accepted/refused:
Processor dropped:
Exporter sent/failed:
Exporter queue size/capacity:
Retry budget:
Retry attempts:
Kafka topic/partition/offset:
Consumer lag:
Storage write result:
Query result:

Classification:
- Not generated
- Sampled out
- Filtered
- Retry pending
- Retry exhausted
- Queue overflow
- Storage rejected
- Stored but not searchable
- Partial trace
- Unknown

Evidence links/log references:
Root cause:
Corrective action:
Validation after fix:
~~~

Không điền root cause chỉ từ một metric. Mỗi kết luận nên có ít nhất một bằng chứng trực tiếp như sampler decision, filter condition, exporter error, queue overflow, storage item response hoặc truy vấn backend.

## 21. Checklist vận hành

### Sampling và filtering

- [ ] Đã xác định sampler đang chạy trong từng SDK.
- [ ] Đã kiểm tra sampled flag và parent-based propagation.
- [ ] Đã phân biệt head sampling với tail sampling.
- [ ] Tail sampler nhận đủ span theo Trace ID.
- [ ] Đã kiểm tra decision window, memory và capacity.
- [ ] Filter rules có owner, scope và test match/non-match.
- [ ] Thứ tự filter/tail-sampling/batch phù hợp policy.
- [ ] Có metrics cho processor dropped spans.
- [ ] Có cách tắt/rollback policy khi drop tăng bất thường.

### Retry và queue

- [ ] Đã ghi retry budget ở SDK và từng Collector exporter.
- [ ] Đã hiểu max_elapsed_time của phiên bản đang dùng.
- [ ] Queue size được tính theo batch size và outage window.
- [ ] Có cảnh báo queue saturation và enqueue failure.
- [ ] Đã đánh giá RAM/disk và persistent queue.
- [ ] Storage writer trả lỗi đúng khi backend write thất bại.
- [ ] Kafka offset chỉ commit sau xử lý thành công nếu cần at-least-once.
- [ ] Poison pill có chính sách fail/drop/dead-letter rõ ràng.
- [ ] Đã thử outage ngắn và dài trong lab.

### Xác minh trace

- [ ] Có Trace ID/Span ID manifest cho test.
- [ ] Đã đối chiếu receiver accepted/refused.
- [ ] Đã đối chiếu processor dropped.
- [ ] Đã đối chiếu exporter sent/failed và queue.
- [ ] Đã kiểm tra Kafka topic/offset/lag nếu có.
- [ ] Đã kiểm tra storage acknowledgement và item-level failures.
- [ ] Đã tìm theo Trace ID, không chỉ service/time search.
- [ ] Đã kiểm tra số span và parent-child relationships.
- [ ] Đã phân biệt stored với searchable và retained.
- [ ] Root cause có bằng chứng và validation sau khi sửa.

## Kết luận

Trace bị thiếu có thể bắt nguồn từ sampling ở SDK, filter trong Collector hoặc retry/queue ở đường export. Sampling chủ động loại trace trước khi export; filtering loại span theo rule; retry exhaustion và queue overflow có thể làm mất batch sau khi hệ thống đã tiếp nhận. Hãy lần theo Trace ID qua từng ranh giới, kiểm tra sampler decision, processor dropped metrics, exporter queue/retry, Kafka offset và storage acknowledgement. Chỉ sau khi xác nhận backend có dữ liệu và Query đọc đúng nơi mới kết luận trace bị mất ở storage. Một quy trình điều tra theo định danh giúp phân biệt hành vi sampling mong muốn với lỗi pipeline và giúp sửa đúng lớp gây ra sự cố.

## Tài liệu tham khảo

- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Trace API — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling)
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/)
- [OpenTelemetry Collector Contrib — Filter Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/filterprocessor)
- [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [OpenTelemetry Collector — Exporter Helper](https://github.com/open-telemetry/opentelemetry-collector/tree/main/exporter/exporterhelper)
- [Jaeger v2.23 — Data Durability and Delivery Guarantees](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [Jaeger v2.23 — Kafka Buffer](https://www.jaegertracing.io/docs/2.23/storage/kafka/)
- [Jaeger v2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
