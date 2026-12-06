# Lấy mẫu tại đầu luồng (head sampling) và sau thu thập (tail sampling)

Một hệ thống phân tán có thể tạo ra hàng triệu spans mỗi ngày. Lưu toàn bộ traces giúp điều tra chi tiết nhưng làm tăng băng thông, bộ nhớ, dung lượng lưu trữ và chi phí truy vấn. Sampling chọn những traces được giữ lại để quan sát. Hai cách phổ biến là **head sampling**, quyết định ngay khi span bắt đầu trong SDK, và **tail sampling**, quyết định sau khi Collector đã nhận các spans của trace.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, sampling cần được thiết kế đồng bộ giữa các ứng dụng Java/Spring Boot và OpenTelemetry Collector. Bài này giải thích thời điểm và dữ liệu mà mỗi chiến lược có thể sử dụng, cách cấu hình sampler parent-based và tỷ lệ, cách dùng tail sampling policies, yêu cầu định tuyến trace, giới hạn bộ nhớ và cách kết hợp hai tầng.

## 1. Sampling giải quyết vấn đề gì?

Một trace có thể gồm nhiều spans từ nhiều dịch vụ. Khi lưu mọi trace, chi phí tăng theo lưu lượng, số dịch vụ và mức chi tiết instrumentation. Sampling giúp giảm lượng traces cần export hoặc lưu trữ trong khi vẫn giữ đủ dữ liệu để trả lời câu hỏi vận hành.

Một chính sách sampling tốt cần cân bằng:

- **Khả năng điều tra:** giữ các trace có lỗi, chậm hoặc liên quan đến luồng quan trọng.
- **Tính đại diện:** giữ một mẫu đủ đa dạng để phân tích hành vi chung.
- **Tính nhất quán:** các service trong cùng trace cần tuân theo quyết định tương thích.
- **Tài nguyên:** giới hạn CPU, bộ nhớ, băng thông và chi phí backend.
- **Độ trễ quyết định:** không giữ dữ liệu trong bộ nhớ lâu hơn mức cần thiết.

Sampling áp dụng cho traces. Nó không tự động lấy mẫu metrics hoặc logs. Metrics thường được tổng hợp theo chuỗi thời gian; logs có pipeline và chính sách thu thập riêng. Log có thể mang trace ID để liên kết với trace, nhưng việc trace bị loại không có nghĩa log tương ứng cũng tự động bị loại.

## 2. Head sampling: quyết định khi span bắt đầu

Head sampling diễn ra ở SDK trong tiến trình ứng dụng, tại thời điểm span được tạo. Sampler nhận thông tin có sẵn lúc bắt đầu, chẳng hạn trace ID, span kind, tên span, attributes ban đầu, links và parent context. Dựa trên thông tin đó, sampler quyết định span có được ghi nhận và xuất hay không.

Vì quyết định xảy ra trước khi operation hoàn tất, head sampler thường chưa biết:

- Span có kết thúc với lỗi hay không.
- Request mất bao lâu.
- Có retry hoặc fallback xảy ra sau đó hay không.
- Kết quả cuối cùng của toàn trace là gì.

Do đó, head sampling không thể chọn chính xác những trace chậm hoặc có lỗi dựa trên kết quả cuối cùng. Ưu điểm của nó là loại dữ liệu sớm: spans không được chọn có thể tránh phần lớn chi phí recording, queueing và export trong ứng dụng.

```mermaid
flowchart TD
    A[Request enters application] --> B[SpanBuilder.startSpan]
    B --> C[SDK head sampler]
    C -->|Keep| D[Record spans]
    C -->|Drop| E[Non-recording span]
    D --> F[SpanProcessor and exporter]
    F --> G[OpenTelemetry Collector]
    E --> H[No span data to export]
```

### 2.1. Always-on, always-off và tỷ lệ

Các sampler thường dùng trong OpenTelemetry Java:

| Sampler | Hành vi | Trường hợp sử dụng |
|---|---|---|
| `alwaysOn` | Giữ mọi span được tạo | Phát triển, kiểm thử hoặc gửi đủ trace đến tail sampler |
| `alwaysOff` | Không ghi nhận spans | Tắt tracing có chủ đích |
| `traceIdRatioBased(p)` | Chọn trace theo tỷ lệ dựa trên trace ID | Giảm lượng trace theo một tỷ lệ xác định |
| `parentBased(rootSampler)` | Tôn trọng quyết định của parent; dùng sampler chỉ định cho trace gốc | Duy trì quyết định sampling xuyên nhiều service |

Với tỷ lệ `p=0.10`, mục tiêu là giữ xấp xỉ 10% trace gốc. Tỷ lệ thực tế trên cửa sổ ngắn có thể dao động, đặc biệt khi lưu lượng thấp. Sampler tỷ lệ dựa trên trace ID giúp quyết định có tính xác định cho một trace ID; parent-based sampler giúp các span con tuân theo cờ sampling từ parent.

### 2.2. Parent-based sampling

Trong hệ thống nhiều dịch vụ, mỗi service không nên tự chọn ngẫu nhiên độc lập cho từng span con. Nếu service A giữ trace nhưng service B bỏ span của nó, trace sẽ bị thiếu đoạn và khó điều tra.

`ParentBased` xử lý theo trạng thái parent:

- Nếu có parent local hoặc remote đã được sample, span con tiếp tục được sample.
- Nếu parent đã bị drop, span con thường tôn trọng quyết định đó.
- Nếu không có parent (root span), sampler gốc được dùng để quyết định.

W3C Trace Context mang trace flags trong `traceparent`; cờ sampled cho biết quyết định sampling được truyền qua ranh giới dịch vụ. Instrumentation HTTP hoặc messaging inject/extract context để service downstream có thể tôn trọng quyết định của upstream.

Ví dụ cấu hình trong Java:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(Sampler.parentBased(
        Sampler.traceIdRatioBased(0.10)
    ))
    .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
    .build();
```

Hoặc cấu hình qua biến môi trường khi dùng SDK autoconfigure, Java agent hoặc starter tương thích:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Tên thuộc tính và khả năng bind phụ thuộc phiên bản SDK/distribution; cần xác minh đúng cơ chế khởi tạo đang sở hữu SDK. Khi đã dùng agent hoặc starter, không tạo thêm `SdkTracerProvider` chỉ để thay sampler.

### 2.3. Ưu và nhược điểm của head sampling

**Ưu điểm:**

- Quyết định sớm, giảm lượng spans được ghi và gửi từ ứng dụng.
- Dễ triển khai và ít cần trạng thái tập trung ở Collector.
- Có thể giữ tính nhất quán xuyên dịch vụ bằng parent-based sampling.
- Giảm chi phí mạng và bộ nhớ từ đầu pipeline.

**Giới hạn:**

- Không biết kết quả cuối của request nên không thể bảo đảm giữ mọi trace lỗi hoặc chậm.
- Một trace đã bị drop ở head sampling không thể được tail sampler khôi phục.
- Tỷ lệ cố định có thể bỏ qua những trường hợp hiếm nhưng quan trọng.
- Nếu các service không truyền context hoặc có sampler không tương thích, trace có thể bị thiếu spans.

## 3. Tail sampling: quyết định sau khi Collector nhận trace

Tail sampling diễn ra sau khi spans đã được export từ ứng dụng đến OpenTelemetry Collector. Collector giữ các spans theo trace ID trong bộ nhớ trong một khoảng thời gian, chờ thêm spans đến rồi đánh giá chính sách. Nhờ có thông tin về thời lượng, status và attributes cuối cùng, tail sampler có thể chọn trace theo kết quả thực tế.

Ví dụ, có thể giữ:

- Tất cả trace có span mang status `ERROR`.
- Trace có thời gian tổng thể vượt ngưỡng.
- Trace liên quan đến một route hoặc loại operation quan trọng.
- Một tỷ lệ trace bình thường để duy trì dữ liệu đại diện.

```mermaid
flowchart TD
    A[Services export spans] --> B[Collector receives spans]
    B --> C[Group spans by trace ID]
    C --> D[Buffer until decision window]
    D --> E[Evaluate tail policies]
    E -->|Keep| F[Export complete retained trace]
    E -->|Drop| G[Discard buffered trace]
```

Tail sampling có thể giữ trace lỗi hoặc chậm mà head sampling theo tỷ lệ không biết trước. Đổi lại, Collector cần bộ nhớ để giữ trace đang chờ quyết định và cần nhận được spans của cùng một trace trên cùng một instance xử lý tail sampling.

### 3.1. Những loại policy thường gặp

| Policy | Tiêu chí | Ví dụ |
|---|---|---|
| `status_code` | Status của spans trong trace | Giữ trace có span `ERROR` |
| `latency` | Thời lượng trace | Giữ trace chậm hơn 1.200 ms |
| `string_attribute` | Giá trị của string attribute | Giữ trace có `http.route=/checkout` |
| `numeric_attribute` | Giá trị số của attribute | Giữ trace có mức ưu tiên lớn hơn ngưỡng |
| `probabilistic` | Tỷ lệ chọn ngẫu nhiên có kiểm soát | Giữ 5% trace thông thường |
| `rate_limiting` | Giới hạn tốc độ trace được giữ | Giới hạn số trace mỗi giây |

Policy cụ thể và tên trường cấu hình phụ thuộc phiên bản Collector và distribution. Với nhiều policy độc lập trong cấu hình cơ bản, trace thường được giữ nếu thỏa ít nhất một policy (logic OR). Khi cần điều kiện kết hợp phức tạp, xem xét composite/AND policy được phiên bản Collector hỗ trợ.

### 3.2. Ví dụ cấu hình tail_sampling processor

Ví dụ sau minh họa pipeline traces tại Collector. Cấu hình giữ trace có lỗi, trace chậm hơn 1.200 ms và thêm 5% mẫu trace còn lại:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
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
          threshold_ms: 1200
      - name: sample-normal-traffic
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true # Chỉ minh họa trong mạng thử nghiệm tin cậy

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
```

Đây là cấu hình minh họa; cần đối chiếu schema của phiên bản Collector đang triển khai. `decision_wait`, `num_traces` và `expected_new_traces_per_sec` phải được chọn theo lưu lượng, độ trễ giữa các spans và bộ nhớ có sẵn. `memory_limiter` nên đứng sớm trong pipeline và `batch` thường đặt sau các processor cần xem toàn bộ trace. Không bật `insecure` khi gửi qua mạng không tin cậy; production cần TLS và xác thực phù hợp.

Trong ví dụ, các policy lỗi, chậm và probabilistic được đánh giá như các điều kiện giữ độc lập. Vì vậy, một trace bình thường có thể được giữ bởi policy probabilistic; trace lỗi hoặc chậm được giữ ngay cả khi không nằm trong mẫu 5%.

### 3.3. Decision window và trace đến muộn

`decision_wait` là khoảng thời gian Collector chờ spans của một trace trước khi đưa ra quyết định. Nếu quá ngắn, một số span đến muộn có thể không được xét cùng trace; nếu quá dài, Collector phải giữ nhiều trace trong bộ nhớ hơn và thời gian xuất dữ liệu tăng.

Không có một giá trị phù hợp cho mọi hệ thống. Cần đo:

- Thời gian từ span đầu tiên đến span cuối cùng trong trace.
- Độ trễ truyền qua mạng và message broker.
- Mức độ bất đồng bộ, retry và fan-out của request.
- Tỷ lệ trace không đầy đủ khi Collector đưa ra quyết định.

Với tác vụ bất đồng bộ kéo dài, một trace có thể có spans đến cách nhau lâu hơn request HTTP thông thường. Cần chọn decision window theo loại workload hoặc tách pipeline nếu cần chính sách khác nhau.

## 4. Điều kiện bắt buộc: các spans của cùng trace phải đến cùng tail sampler

Tail sampler cần gom spans theo trace ID để đánh giá trace như một đơn vị. Nếu một load balancer phân phối spans của cùng trace đến nhiều Collector instance khác nhau, mỗi instance chỉ nhìn thấy một phần trace. Khi đó policy latency hoặc status có thể đánh giá sai hoặc bỏ sót thông tin.

Khi scale tail sampling theo chiều ngang, cần định tuyến theo trace ID (trace-aware routing), để mọi span của một trace đi đến cùng tail-sampling Collector instance trong thời gian quyết định. Có thể dùng agent/forwarder Collector ở gần ứng dụng và load-balancing exporter hoặc cơ chế routing tương ứng ở tầng gateway.

```mermaid
flowchart LR
    A[Applications] --> B[Agent / Gateway Collectors]
    B --> C{Route by trace ID}
    C --> D[Tail sampler 1]
    C --> E[Tail sampler 2]
    C --> F[Tail sampler N]
    D --> G[Backend]
    E --> G
    F --> G
```

Không đặt tail sampling sau một load balancer round-robin thông thường nếu nó có thể chia các spans của cùng trace sang các instance khác nhau. Cần kiểm tra routing key và hành vi khi Collector instance khởi động lại hoặc scale in/out; thay đổi topology có thể ảnh hưởng các trace đang nằm trong buffer.

## 5. Tài nguyên và giới hạn vận hành của tail sampling

Tail sampling đổi chi phí lưu trace ở backend lấy chi phí giữ trace tạm thời tại Collector. Bộ nhớ phụ thuộc số trace đồng thời, số spans mỗi trace, kích thước attributes/events và decision window.

Các tham số cần theo dõi:

- `num_traces`: sức chứa số trace đang được xử lý/chờ quyết định.
- `expected_new_traces_per_sec`: ước lượng tốc độ trace mới để sizing cấu trúc dữ liệu.
- `decision_wait`: thời gian chờ trước khi quyết định.
- Giới hạn bộ nhớ của process và cấu hình memory limiter.
- Tỷ lệ trace bị loại do quá tải, timeout hoặc buffer đầy.
- Độ trễ từ khi span kết thúc đến khi trace được export.

Nếu trace đến nhanh hơn khả năng xử lý, Collector có thể chạm giới hạn bộ nhớ hoặc loại bỏ dữ liệu. Tăng `num_traces` không phải lúc nào cũng giải quyết được; cần tính lại memory budget, giảm kích thước attributes, giảm decision window khi phù hợp hoặc tăng số instance tail sampler có routing đúng.

Tail sampling cũng không thể khôi phục spans chưa từng được gửi đến Collector. Mất spans do exporter queue đầy, network failure, SDK head sampling hoặc Collector upstream drop đều làm trace không đầy đủ trước khi policy được đánh giá.

## 6. Kết hợp head sampling và tail sampling

Hai tầng có thể được kết hợp, nhưng phải hiểu rõ dữ liệu nào đi đến tail sampler.

### 6.1. Head sampling thấp rồi tail sampling

Nếu SDK chỉ gửi 10% trace đến Collector, tail sampler chỉ nhìn thấy 10% đó. Tail policies có thể chọn trace lỗi hoặc chậm trong tập đã nhận, nhưng không thể tìm thấy lỗi trong 90% trace đã bị head sampler loại.

Mô hình này phù hợp khi mục tiêu là giảm tải từ ứng dụng và chấp nhận rằng tail sampling chỉ tinh chỉnh một mẫu đã được chọn trước. Nó không phù hợp nếu yêu cầu là giữ mọi trace lỗi.

### 6.2. Head sampling rộng rồi tail sampling

Nếu muốn tail sampler lựa chọn dựa trên kết quả cuối, SDK cần gửi đủ spans đến Collector. Một cấu hình thường dùng là parent-based với root sampler `alwaysOn`, sau đó tail sampler giữ lỗi/chậm và một tỷ lệ trace bình thường:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(Sampler.parentBased(Sampler.alwaysOn()))
    .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
    .build();
```

Mô hình này giữ khả năng quyết định theo kết quả cuối tại Collector, nhưng ứng dụng vẫn phải recording và export nhiều spans hơn. Tail sampling giảm lượng dữ liệu đi tiếp đến backend lưu trữ; nó không loại bỏ chi phí truyền từ SDK đến Collector. Cần đặt Collector đủ gần ứng dụng và cấp tài nguyên phù hợp.

### 6.3. Chọn mô hình theo mục tiêu

| Mục tiêu | Chiến lược gợi ý | Đánh đổi |
|---|---|---|
| Giảm CPU, bộ nhớ và băng thông ngay tại ứng dụng | Head sampling | Có thể bỏ qua trace lỗi/chậm không được chọn |
| Giữ trace lỗi hoặc chậm theo kết quả cuối | Tail sampling với head sampling đủ rộng | Tăng lưu lượng từ SDK đến Collector và cần buffer |
| Giữ trace quan trọng trong khi giảm tải tổng thể | Head sampling có kiểm soát + tail policies | Tail chỉ xét những trace đã qua head sampling |
| Muốn mẫu đại diện cho traffic bình thường | Ratio/probabilistic policy | Cần đánh giá tính đại diện và tỷ lệ thực tế |

Không nên đặt cùng lúc nhiều tầng sampling mà không ghi rõ phạm vi và mục tiêu. Cần biết tỷ lệ nào được áp dụng tại SDK, tỷ lệ nào ở Collector và backend cuối cùng nhận được tập trace nào.

## 7. Sampling, parent context và các service bên ngoài

Một trace có thể đi qua service do nhiều nhóm hoặc nhà cung cấp vận hành. Parent-based sampler thường tôn trọng sampled flag nhận được từ upstream. Điều này giúp giữ tính nhất quán nhưng cũng có nghĩa service downstream có thể kế thừa quyết định sampling từ một caller bên ngoài.

Với ranh giới không tin cậy, cần cân nhắc chính sách trust và cấu hình propagator/sampler phù hợp. Không dùng sampled flag như bằng chứng xác thực. Sampling chỉ là quyết định thu thập telemetry; nó không cấp quyền truy cập hoặc thay đổi kết quả nghiệp vụ.

Nếu service nhận request không có parent hợp lệ, sampler gốc sẽ quyết định. Nếu nhận context từ upstream, parent-based sampler áp dụng quy tắc tương ứng. Cần kiểm tra trường hợp trace đi qua gateway có thay đổi hoặc loại bỏ Trace Context.

## 8. Sampling không thay thế instrumentation tốt

Sampling chọn spans nào được giữ, nhưng không sửa được thiết kế spans thiếu ý nghĩa. Trước khi tăng tỷ lệ sampling, cần bảo đảm:

- Tên span ổn định, không chứa ID hoặc giá trị động.
- Span kind phản ánh đúng server/client/producer/consumer/internal.
- Status và exception được ghi nhận chính xác để tail policy có thể nhận biết lỗi.
- Attributes cần cho policy (ví dụ route, operation) được tạo trước khi Collector đánh giá.
- Context propagation nối được spans xuyên dịch vụ.
- Attributes không chứa secret hoặc payload không cần thiết.

Nếu instrumentation không đặt span status `ERROR`, policy `status_code` có thể không giữ được trace lỗi như mong đợi. Nếu route attribute không tồn tại hoặc tên key khác với cấu hình, policy dựa trên route sẽ không khớp.

## 9. Quan sát hiệu quả của sampling

Sampling cần được kiểm chứng bằng cả ứng dụng và Collector. Theo dõi các tín hiệu sau:

| Chỉ số hoặc dấu hiệu | Điều cần xác nhận |
|---|---|
| Tỷ lệ trace được sample ở SDK | Có khớp tỷ lệ head sampler và parent behavior không |
| Số spans đến Collector | Có tương xứng với lưu lượng và cấu hình SDK không |
| Trace giữ theo từng tail policy | Policy lỗi/chậm/route/probabilistic có hoạt động không |
| Trace không đầy đủ | Có span đến muộn hoặc bị phân phối sang instance khác không |
| Bộ nhớ Collector | Có tăng theo số trace đang chờ quyết định không |
| Export errors/dropped spans | Có queue, timeout hoặc backend bottleneck không |
| Latency của sampling pipeline | Decision window có làm chậm việc trace xuất hiện không |

Một bài kiểm tra hữu ích tạo ba loại request: request thành công nhanh, request thất bại có span status `ERROR`, và request chậm vượt ngưỡng. Xác nhận trace lỗi/chậm được tail sampler giữ, request bình thường được giữ theo tỷ lệ, và tất cả spans của một trace hiển thị cùng trace ID.

## 10. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tail sampler không thấy trace lỗi | SDK head sampler đã drop trace | Tăng head sampling hoặc dùng root sampler phù hợp cho tail sampling |
| Trace chỉ có một phần spans | Spans bị route đến nhiều Collector hoặc đến muộn | Route theo trace ID và điều chỉnh decision window |
| Trace lỗi không được giữ | Span không có status `ERROR` hoặc policy sai key | Kiểm tra instrumentation, status và cấu hình policy |
| Collector tăng bộ nhớ liên tục | Decision window dài, trace concurrency cao hoặc buffer lớn | Sizing lại `num_traces`, window và memory limiter |
| Tail sampling làm trace xuất hiện chậm | `decision_wait` dài | Cân bằng độ đầy đủ với yêu cầu độ trễ |
| Không giữ đủ trace chậm | Span cuối đến sau khi quyết định hoặc latency policy không phù hợp | Kiểm tra thời điểm span, window và threshold |
| Tỷ lệ giữ thấp hơn mong đợi | Kết hợp head/tail sampling hoặc policy logic không đúng | Tính tỷ lệ qua từng tầng và xác minh semantics policy |

## 11. Quy trình thiết kế sampling cho Java/Spring Boot

1. Xác định mục tiêu: giảm tải ở ứng dụng, giữ lỗi/chậm, hay cân bằng cả hai.
2. Chọn head sampler ở SDK; dùng parent-based để giữ quyết định nhất quán giữa các service.
3. Nếu dùng tail sampling để chọn theo kết quả cuối, bảo đảm SDK gửi đủ spans cần thiết đến Collector.
4. Xác định policy theo status, latency, route hoặc tỷ lệ traffic bình thường.
5. Cấu hình tail sampling processor, memory limiter, decision window và capacity tại Collector.
6. Nếu scale ngang, định tuyến tất cả spans cùng trace ID đến cùng tail-sampling instance.
7. Kiểm tra status, attributes và context propagation mà policies phụ thuộc.
8. Thử request thành công, lỗi, chậm và bất đồng bộ; xác nhận trace đầy đủ.
9. Theo dõi bộ nhớ, dropped spans, export errors, decision latency và tỷ lệ giữ thực tế.
10. Ghi rõ sampling policy theo môi trường để người vận hành hiểu dữ liệu nào có thể đã bị loại.

## 12. Những điểm cần ghi nhớ

- Head sampling quyết định tại SDK khi span bắt đầu; nó giảm tải sớm nhưng chưa biết kết quả cuối của operation.
- Parent-based sampling giúp các service tuân theo sampled decision được truyền qua trace context.
- Tail sampling quyết định tại Collector sau khi nhận spans, nên có thể chọn trace theo lỗi, latency hoặc attributes cuối cùng.
- Tail sampling cần buffer, decision window, bộ nhớ và routing theo trace ID để gom đủ spans.
- Tail sampler không thể khôi phục trace đã bị head sampling hoặc tầng upstream loại bỏ.
- Kết hợp head sampling thấp với tail sampling chỉ chọn trong tập trace đã qua head sampling.
- Muốn tail sampling đánh giá rộng, SDK phải gửi đủ spans; chi phí từ ứng dụng đến Collector vì thế cao hơn.
- Sampling chỉ áp dụng cho traces; metrics và logs có pipeline/chính sách riêng.
- Instrumentation phải ghi status và attributes chính xác để tail policies hoạt động đúng.
