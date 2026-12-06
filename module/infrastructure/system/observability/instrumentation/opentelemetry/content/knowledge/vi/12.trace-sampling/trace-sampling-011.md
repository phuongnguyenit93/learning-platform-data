# Lấy mẫu nhiều tầng và nguy cơ loại dữ liệu trước quyết định cuối

Một trace trong ứng dụng Java/Spring Boot có thể đi qua nhiều service, HTTP client, database và message broker. Nếu giữ mọi trace, hệ thống quan sát có thể tốn nhiều CPU, bộ nhớ, băng thông và chi phí lưu trữ. Sampling giúp chọn trace cần gửi đến backend. Tuy nhiên, khi sampling diễn ra ở nhiều tầng, dữ liệu có thể bị loại trước khi tầng sau có đủ thông tin để đưa ra quyết định tốt hơn.

Điểm cần hiểu rõ là **thời điểm sampling**. Head sampling quyết định khi span bắt đầu; tail sampling đợi các span đến Collector rồi mới xét trace. Nếu SDK đã loại trace trước khi export, Collector không thể khôi phục những span đó để quyết định dựa trên lỗi hoặc độ trễ. Thiết kế nhiều tầng phải xác định tầng nào có quyền đưa ra quyết định cuối, tầng nào chỉ giảm tải và cách giữ tính nhất quán giữa các service.

## 1. Sampling trong đường đi của trace

Sampling là cơ chế chọn trace hoặc span được ghi nhận và export. Trong OpenTelemetry, quyết định sampling tại SDK được thực hiện khi span được tạo. Hệ thống cũng có thể sampling ở Collector hoặc backend sau khi đã nhận dữ liệu.

~~~mermaid
flowchart TD
    A["Request đến Java/Spring Boot"] --> B["SDK tạo span"]
    B --> C{"Head sampler"}
    C -->|Drop| D["Không export span"]
    C -->|Record and sample| E["Span processor / OTLP exporter"]
    E --> F["OpenTelemetry Collector"]
    F --> G{"Tail sampling"}
    G -->|Keep| H["Backend lưu trace"]
    G -->|Drop| I["Loại trace"]
    H --> J["Backend retention / query policy"]
~~~

Có thể chia các tầng thành:

- **SDK hoặc Java Agent:** sampling tại thời điểm tạo span, thường gọi là head sampling.
- **OpenTelemetry Collector:** tail sampling sau khi nhận các span từ ứng dụng.
- **Backend hoặc nền tảng ingest:** có thể tiếp tục áp dụng quota, retention hoặc sampling riêng.

Các tầng này không có cùng lượng thông tin. SDK biết context và thuộc tính có tại thời điểm bắt đầu span. Collector có thể quan sát nhiều span đã kết thúc và đánh giá trạng thái, thời lượng hoặc thuộc tính của cả trace. Backend nhận dữ liệu sau các quyết định trước đó.

Sampling trace không tự động sampling metrics và logs. Ba signal có pipeline và yêu cầu lưu trữ khác nhau, dù trace ID/span ID có thể liên kết log với trace.

## 2. Head sampling: quyết định sớm tại SDK

Head sampling quyết định ngay khi span được tạo. Với trace mới, sampler thường chọn giữ hoặc loại dựa trên trace ID, tỷ lệ cấu hình, thuộc tính có sẵn lúc bắt đầu hoặc quy tắc khác.

Ưu điểm:

- Giảm lượng span được ghi và export ngay trong ứng dụng.
- Giảm băng thông từ service đến Collector.
- Giảm tải cho exporter và hạ tầng tiếp nhận.
- Quyết định nhanh, không cần giữ toàn bộ trace trong bộ nhớ để chờ.

Giới hạn quan trọng là sampler thường chưa biết kết quả cuối của request. Tại thời điểm span bắt đầu, ứng dụng chưa biết request có lỗi, chậm hoặc tạo exception hay không. Vì vậy, head sampler khó giữ riêng trace lỗi hoặc vượt ngưỡng latency nếu tín hiệu đó chỉ xuất hiện sau khi xử lý hoàn tất.

Ví dụ, nếu SDK chỉ lấy 10% trace đầu vào, 90% trace còn lại có thể không được export. Một Collector phía sau không thể chọn lại trace đã bị loại ở SDK.

## 3. Parent-based và trace ID ratio sampling

Trong ứng dụng phân tán, các service cần đưa ra quyết định sampling nhất quán. Nếu mỗi service tự chọn tỷ lệ độc lập, một trace có thể chỉ còn một số span rời rạc.

Parent-based sampler giúp span con tuân theo quyết định của span cha được truyền qua context. Root sampler quyết định cho trace mới; span con thường kế thừa cờ sampled từ parent context.

Ví dụ cấu hình Java SDK:

~~~java
SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSampler(
            Sampler.parentBased(
                Sampler.traceIdRatioBased(0.10)
            )
        )
        .addSpanProcessor(
            BatchSpanProcessor.builder(spanExporter).build()
        )
        .build();
~~~

Trong ví dụ, root span dùng tỷ lệ trace ID ratio 10%; span con tuân theo quyết định sampling của parent. Các service nhận cùng trace context có thể giữ quyết định nhất quán nếu chúng dùng parent-based sampling và propagation hoạt động đúng.

Với Java Agent hoặc SDK auto-configuration, có thể cấu hình bằng biến môi trường:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Tỷ lệ 0.10 chỉ là ví dụ. Giá trị phù hợp phụ thuộc lưu lượng, chi phí, dung lượng Collector và yêu cầu điều tra.

Parent-based sampler không tự sửa được context propagation bị mất. Nếu outbound request không mang trace context hoặc service đích không extract context, service đích có thể tạo root span và tự đưa ra quyết định sampling khác. Khi đó trace có thể bị tách thành nhiều phần.

## 4. Sampling decision được truyền qua trace context

W3C Trace Context dùng header `traceparent` để truyền trace ID, parent span ID và trace flags. Trong trace flags, sampled bit cho biết trace được đánh dấu sampled hay không.

Với parent-based sampler, service nhận request có thể dựa vào cờ sampled của remote parent để quyết định span con. Đây là lý do propagation và sampling phải được thiết kế cùng nhau.

- Parent được đánh dấu sampled: child span thường tiếp tục được sample theo nhánh remote-parent-sampled.
- Parent không được đánh dấu sampled: child span thường bị loại theo nhánh remote-parent-not-sampled của parent-based sampler.
- Không có parent context hợp lệ: sampler xử lý span như root và áp dụng root sampler.
- Context bị mất hoặc bị ghi đè: trace có thể tách thành nhiều root hoặc có sampling decision không đồng nhất.

Không tự chỉnh sampled bit trong header để ép service khác export trace. Hãy dùng sampler và propagator chuẩn, đồng thời kiểm tra cấu hình tại các service có tham gia trace.

Nếu Collector thực hiện tail sampling sau khi SDK đã export span, quyết định keep/drop của Collector không thể quay ngược thời gian để thay đổi header `traceparent` đã được gửi trong request. Vì vậy, sampling tại SDK và sampling tại Collector cần có vai trò rõ ràng.

## 5. Tail sampling: quyết định sau khi Collector nhận trace

Tail sampling đợi các span của trace đến Collector rồi mới đánh giá. Chính sách có thể dựa trên:

- Trace có span status ERROR.
- Trace có thời lượng vượt ngưỡng.
- Trace chứa thuộc tính service, route hoặc loại nghiệp vụ quan trọng.
- Trace đi qua một service cần theo dõi.
- Trace có event hoặc thuộc tính thỏa điều kiện.
- Trace được chọn theo tỷ lệ hoặc chính sách kết hợp.

Tail sampling có thể giữ trace chậm hoặc lỗi dù phần lớn request bình thường. Đây là ưu thế so với head sampling khi kết quả cuối chỉ biết sau khi request hoàn tất.

Nhưng tail sampling chỉ có thể xét dữ liệu mà Collector thực sự nhận được. Nếu SDK hoặc proxy phía trước đã drop trace, Collector không thể phục hồi các span bị thiếu.

Tail sampling cũng cần thời gian chờ để thu thập các span của trace. Nếu một span đến muộn sau khi Collector đã ra quyết định, trace có thể bị thiếu span hoặc xử lý theo hành vi late-span của phiên bản/cấu hình đang dùng.

## 6. Ví dụ cấu hình tail sampling tại Collector

Ví dụ sau minh họa Collector nhận OTLP, giữ trace lỗi hoặc trace chậm, rồi export trace được chọn sang backend:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 512

  tail_sampling:
    decision_wait: 15s
    num_traces: 50000
    expected_new_traces_per_sec: 3000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000

  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
~~~

Đây là cấu hình minh họa cho một Collector instance. Trong môi trường production, thay endpoint, TLS và giới hạn bộ nhớ theo hạ tầng thực tế; xác minh tên và tính năng của processor theo phiên bản Collector đang chạy.

Trong ví dụ:

- `decision_wait` là khoảng thời gian Collector chờ span trước khi đưa ra quyết định.
- `num_traces` giới hạn số trace được giữ trong bộ nhớ để chờ quyết định.
- `expected_new_traces_per_sec` giúp processor ước lượng nhu cầu bộ nhớ theo lưu lượng.
- `memory_limiter` bảo vệ Collector khi áp lực bộ nhớ tăng.
- `batch` gom dữ liệu sau bước tail sampling trước khi export.

Các policy ví dụ giữ trace có span lỗi hoặc vượt ngưỡng latency. Khi phối hợp nhiều policy, hãy xác nhận semantics kết hợp OR/AND và cấu hình phù hợp với phiên bản Collector. Không chọn `decision_wait`, `num_traces` hoặc giới hạn bộ nhớ theo cảm tính; cần dựa vào tốc độ trace, số span mỗi trace, kích thước span và thời gian hoàn tất của request.

## 7. Nguy cơ loại dữ liệu trước quyết định cuối

Đây là vấn đề trung tâm của sampling nhiều tầng. Một tầng sampling sớm có thể loại trace mà tầng sau cần để đánh giá.

Ví dụ:

1. Java Agent chỉ export 10% trace theo head sampling.
2. Collector tail sampling nhận được một phần nhỏ trace.
3. Collector muốn giữ mọi trace có lỗi hoặc latency trên một giây.
4. Một request lỗi nằm trong 90% đã bị SDK loại nên không bao giờ đến Collector.
5. Tail sampler không thể biết trace đó đã lỗi và không thể giữ nó.

| Tầng | Dữ liệu nhìn thấy | Rủi ro |
|---|---|---|
| SDK head sampler | Context và dữ liệu có tại thời điểm tạo span | Loại trace trước khi biết kết quả cuối |
| Exporter/agent gateway | Span đã được SDK ghi và gửi | Queue đầy hoặc retry thất bại làm thiếu span |
| Collector tail sampler | Các span Collector đã nhận | Trace thiếu span, đến muộn hoặc bị phân tán qua nhiều Collector |
| Backend sampling/retention | Trace đã qua các tầng trước | Tiếp tục loại trace cần cho điều tra hoặc hết thời hạn lưu |

Một khi span đã bị loại và không export, các tầng sau không thể suy ra chính xác nội dung đã mất. Đây là lý do không nên kết hợp head sampling tỷ lệ thấp với tail sampling kỳ vọng quyết định trên toàn bộ lưu lượng.

## 8. Kết hợp head và tail sampling

Có hai chiến lược phổ biến, mỗi chiến lược phù hợp với một mục tiêu khác nhau.

### 8.1. Ưu tiên tail sampling để quyết định theo kết quả

Nếu mục tiêu là giữ trace lỗi, trace chậm hoặc trace có thuộc tính đặc biệt, hãy để Collector nhận đủ trace candidate trước khi ra quyết định cuối.

Với Java Agent, cấu hình sampler có thể dùng:

~~~bash
OTEL_TRACES_SAMPLER=always_on
~~~

Trong cách triển khai này, SDK ghi nhận và export các span để Collector đánh giá. Collector giữ trace phù hợp với policy và drop phần còn lại.

Ưu điểm:

- Tail sampler có thể đánh giá lỗi và latency sau khi xử lý.
- Có thể kết hợp nhiều tiêu chí trên cùng trace.
- Tránh mất trace lỗi chỉ vì head sampler đã loại trước đó.

Đánh đổi:

- Ứng dụng gửi lượng telemetry lớn hơn đến Collector.
- Collector cần nhiều bộ nhớ và năng lực xử lý hơn.
- Cần định tuyến trace đúng instance và cấu hình cửa sổ quyết định phù hợp.
- Khi Collector quá tải hoặc mất dữ liệu, trace candidate có thể không đến được quyết định cuối.

Nếu một service vẫn dùng sampler tỷ lệ thấp trong khi các service khác export toàn bộ, tail sampler có thể chỉ nhận được một phần trace. Cần thống nhất chiến lược sampling giữa các service tham gia cùng trace.

### 8.2. Dùng head sampling để giới hạn tải, chấp nhận tail sampling chỉ trên tập con

Trong hệ thống có lưu lượng rất lớn hoặc giới hạn băng thông, có thể dùng head sampling trước để giảm tải, rồi tail sampling trên tập trace đã qua head sampler.

Ví dụ:

- Head sampling giữ 20% trace.
- Collector tail sampling giữ 25% trong số trace đã nhận.

Nếu hai quyết định độc lập và áp dụng tuần tự, tỷ lệ cuối xấp xỉ 5% lưu lượng ban đầu. Tuy nhiên, tail sampler chỉ có thể chọn trong 20% đã được chuyển đến nó. Trace bị head sampler loại không có cơ hội được giữ dù chúng chứa lỗi.

Cách này giảm tải nhưng không bảo đảm giữ tất cả trace lỗi hoặc chậm. Cần ghi rõ giới hạn này trong chính sách quan sát và không mô tả tail sampling như thể nó đã đánh giá toàn bộ traffic.

## 9. Tỷ lệ sampling nhiều tầng và xác suất mất trace

Nếu các tầng sampling độc lập và mỗi tầng giữ một tỷ lệ xác suất riêng, tỷ lệ cuối có thể ước tính bằng tích các tỷ lệ.

| Tầng | Tỷ lệ giữ |
|---|---:|
| SDK head sampling | 50% |
| Collector tail sampling trên tập đã nhận | 20% |
| Backend sampling | 50% |
| Tỷ lệ cuối xấp xỉ | 5% |

Công thức trong trường hợp các quyết định độc lập:

~~~text
P(giữ cuối) = p1 × p2 × ... × pn
~~~

Đây chỉ là mô hình ước lượng. Trong thực tế, parent-based sampling tạo quyết định có tương quan giữa các span cùng trace; policy tail sampling có thể dựa trên lỗi hoặc latency chứ không phải xác suất độc lập; backend có thể áp dụng quota theo tenant hoặc service. Vì vậy, không phải lúc nào cũng có thể nhân các tỷ lệ cấu hình để suy ra tỷ lệ thực tế.

Nên đo số trace ở từng tầng và so sánh:

- Số trace root được tạo tại ứng dụng.
- Số span/trace được export từ SDK.
- Số trace Collector nhận.
- Số trace được tail sampler giữ.
- Số trace backend xác nhận ingest và lưu trữ.

Nếu chỉ nhìn tỷ lệ ở backend, khó xác định dữ liệu đã mất ở SDK, mạng, Collector hay backend.

## 10. Tất cả span của một trace phải đến cùng tail sampler

Tail sampling cần gom các span theo trace ID trước khi quyết định. Nếu các span của cùng trace bị phân tán đến nhiều Collector instance, mỗi instance chỉ nhìn thấy một phần trace và có thể đưa ra quyết định thiếu thông tin.

Trong triển khai nhiều Collector:

- Dùng một gateway hoặc routing layer trước nhóm tail-sampling Collector.
- Định tuyến theo trace ID để các span cùng trace đến cùng một instance.
- Giữ cấu hình và policy nhất quán giữa các instance.
- Theo dõi rebalance, restart và thay đổi topology vì chúng có thể ảnh hưởng các trace đang chờ quyết định.
- Tính toán capacity theo số trace đồng thời, không chỉ số request mỗi giây.

Collector nhận telemetry từ nhiều service có thể dùng load-balancing exporter hoặc tầng routing hỗ trợ consistent hashing theo trace ID. Cấu hình cụ thể phụ thuộc phiên bản Collector và kiến trúc triển khai. Không dùng round-robin thông thường cho đầu vào tail sampler nếu nó làm các span của cùng trace đi đến các instance khác nhau.

## 11. Cấu hình Java/Spring Boot theo mục tiêu sampling

### 11.1. Head sampling với tỷ lệ cho root trace

Khi cần giảm tải ngay tại ứng dụng, có thể cấu hình Java Agent:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Cấu hình này giữ khoảng 10% root trace theo sampler ratio và cho span con tuân theo parent decision. Nó không bảo đảm giữ mọi trace lỗi.

### 11.2. Export đầy đủ candidate cho tail sampling

Khi Collector là nơi đưa ra quyết định tail sampling, cấu hình SDK/agent để không loại trace trước khi export, ví dụ:

~~~bash
OTEL_TRACES_SAMPLER=always_on
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Áp dụng nhất quán cho các service cần tham gia quyết định tail sampling. Cần kiểm tra các agent extension, starter và cấu hình riêng có ghi đè sampler hay không.

### 11.3. Không trộn policy mà không biết điểm quyết định

Nếu một số service dùng `always_on`, service khác dùng ratio sampler, và gateway còn sampling thêm lần nữa, tail sampler sẽ chỉ nhìn thấy một phần trace. Tài liệu triển khai nên chỉ rõ:

- Ai quyết định sampling đầu tiên?
- Ai đưa ra quyết định cuối?
- Tầng nào được phép drop trace?
- Các service có tuân theo parent decision không?
- Có policy ngoại lệ cho service quan trọng hoặc môi trường production không?
- Có chỉ số nào xác nhận trace không bị mất ngoài ý muốn?

## 12. Chọn policy tail sampling theo giá trị vận hành

Tail sampling hữu ích nhất khi policy phản ánh câu hỏi điều tra thực tế.

| Nhu cầu | Tiêu chí có thể dùng | Lưu ý |
|---|---|---|
| Giữ trace lỗi | Span status ERROR | Instrumentation phải đặt status phù hợp |
| Giữ trace chậm | Trace latency vượt ngưỡng | Chọn ngưỡng theo SLO và phân phối latency |
| Giữ hoạt động quan trọng | `service.name`, route hoặc thuộc tính nghiệp vụ | Dùng giá trị ổn định, tránh cardinality không kiểm soát |
| Giữ trace theo tenant/tier | Baggage hoặc attribute đã được allowlist | Không đưa dữ liệu nhạy cảm vào baggage |
| Lấy mẫu nền để quan sát xu hướng | Probabilistic hoặc rate-limited policy | Theo dõi tỷ lệ thực tế và độ đại diện |

Nếu muốn giữ trace có lỗi, instrumentation phải đánh dấu span lỗi đúng cách. Chỉ ghi log ERROR không nhất thiết làm span status trở thành ERROR. Nếu muốn giữ trace chậm, hãy xác định cách processor tính latency và chọn ngưỡng phù hợp với SLO.

Không nên giữ mọi trace của một endpoint chỉ vì tên route chứa ID động. Dùng route template và thuộc tính chuẩn hóa để tránh policy phụ thuộc giá trị duy nhất.

## 13. Dung lượng và cửa sổ quyết định của Collector

Tail sampler cần giữ các span trong bộ nhớ cho đến khi đủ điều kiện quyết định hoặc hết thời gian chờ. Dung lượng phụ thuộc:

- Tốc độ trace mới mỗi giây.
- Số span trung bình trong một trace.
- Kích thước span và attributes.
- Thời gian `decision_wait`.
- Số trace đồng thời đang chờ.
- Số lượng policy và chi phí đánh giá.
- Số Collector instance và phân bố tải.

Nếu `decision_wait` quá ngắn, các span đến muộn có thể không được xét cùng trace. Nếu quá dài, số trace chờ tăng và bộ nhớ cần thiết cũng tăng. Nếu `num_traces` quá thấp so với lưu lượng, processor có thể phải đưa ra quyết định hoặc xử lý trace theo hành vi giới hạn của phiên bản đang dùng trước khi trace hoàn chỉnh.

Cần giám sát memory usage, số trace đang chờ, số trace bị evict hoặc dropped, số span đến muộn, throughput và exporter errors. Kết hợp memory limiter, autoscaling có kiểm soát và định tuyến theo trace ID.

Không tăng `decision_wait` đơn thuần để giải quyết trace thiếu span nếu nguyên nhân thực sự là routing sai hoặc SDK đã drop dữ liệu.

## 14. Sampling, log correlation và metrics

Sampling trace làm giảm số trace có thể truy vấn, nhưng logs và metrics có thể tiếp tục được thu thập theo chính sách riêng.

- Log record có trace ID vẫn có thể tồn tại dù trace tương ứng không được export hoặc đã bị Collector drop.
- Metrics tổng hợp có thể vẫn phản ánh toàn bộ request, kể cả những request không có trace được giữ.
- Exemplars có thể tham chiếu trace không còn được lưu, tùy pipeline và backend.
- Khi điều tra lỗi, log có thể là đầu mối để tìm trace ID nhưng backend không tìm thấy trace vì sampling đã loại nó.

Không nên suy luận rằng một log không có trace trong backend nghĩa là request không xảy ra. Hãy kết hợp metrics tổng thể, logs, traces được giữ và chỉ số sampling ở từng tầng.

## 15. Quy trình kiểm chứng sampling nhiều tầng

Trước khi triển khai policy mới, nên chạy một tập request thử có cả thành công, lỗi và độ trễ khác nhau.

1. Gửi request bình thường để xác nhận trace được tạo và propagation qua các service.
2. Gửi request cố ý tạo lỗi để xác nhận span status ERROR và tail policy giữ trace.
3. Gửi request vượt ngưỡng latency để xác nhận latency policy.
4. Gửi request qua nhiều service và message broker để xác nhận tất cả span đến cùng tail sampler.
5. Kiểm tra trace bị head sampler loại không xuất hiện ở Collector, xác nhận giới hạn của tầng sampling sớm.
6. So sánh số trace SDK export, Collector nhận, Collector giữ và backend ingest.
7. Thử tăng lưu lượng để kiểm tra memory limiter, `num_traces`, `decision_wait` và queue.
8. Khởi động lại hoặc scale Collector để quan sát tác động với trace đang chờ quyết định.
9. Xác minh logs và metrics vẫn có thể hỗ trợ điều tra request không có trace được giữ.

Khi kết quả không khớp, phân loại nơi mất dữ liệu: SDK sampler, exporter queue, network, routing, tail sampler hay backend ingest.

## 16. Checklist thiết kế sampling nhiều tầng

- [ ] Đã xác định tầng nào thực hiện head sampling và tầng nào thực hiện tail sampling.
- [ ] Đã xác định nơi đưa ra quyết định cuối cùng.
- [ ] Không head-drop trace trước khi Collector nếu yêu cầu tail sampler đánh giá toàn bộ traffic.
- [ ] Parent-based sampler và propagation được cấu hình nhất quán giữa các service.
- [ ] Đã hiểu sampled bit trong `traceparent` và tác động đến child span.
- [ ] Các span cùng trace được định tuyến đến cùng tail-sampling Collector.
- [ ] `decision_wait`, `num_traces` và memory limit được tính theo lưu lượng thực tế.
- [ ] Policy giữ trace lỗi và trace chậm được kiểm chứng bằng request thử.
- [ ] Đã đo trace ở từng tầng để phát hiện dữ liệu mất trước quyết định cuối.
- [ ] Backend sampling hoặc retention không vô tình loại các trace cần giữ.
- [ ] Logs, metrics và exemplars được diễn giải đúng khi trace bị sampling.
- [ ] Có kế hoạch theo dõi Collector memory, late spans, dropped traces và exporter errors.

## 17. Kết luận

Sampling nhiều tầng giúp cân bằng chi phí và giá trị chẩn đoán, nhưng quyết định sớm có thể làm mất dữ liệu mà tầng sau cần. Head sampling tại SDK giảm tải nhanh nhưng thường chưa biết trace có lỗi hoặc chậm hay không. Tail sampling tại Collector có thể đánh giá kết quả sau khi nhận span, nhưng chỉ làm được điều đó với dữ liệu đã đến Collector.

Nếu muốn tail sampling quyết định trên toàn bộ trace, SDK và các service tham gia cần export đầy đủ các span candidate; Collector phải nhận đủ span của mỗi trace và giữ chúng trong thời gian chờ phù hợp. Nếu dùng head sampling để giảm tải trước, cần chấp nhận rằng tail sampling chỉ đánh giá tập con đã được giữ. Thiết kế rõ vai trò từng tầng, propagation nhất quán, routing theo trace ID và đo số trace qua từng bước giúp tránh loại dữ liệu trước quyết định cuối.
