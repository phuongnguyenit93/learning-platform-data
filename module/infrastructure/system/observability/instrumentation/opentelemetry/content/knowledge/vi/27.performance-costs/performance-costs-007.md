# Lấy mẫu trace và giới hạn lượng logs

OpenTelemetry tạo thêm công việc cho ứng dụng và hạ tầng: instrument framework, tạo span, ghi metric, chuyển log record, serialize OTLP, gửi qua mạng, xử lý ở Collector và lưu trữ tại backend. Khi lưu lượng request hoặc log tăng, chi phí CPU, bộ nhớ, network, ingest và truy vấn cũng tăng. Sampling traces và kiểm soát lượng logs giúp giữ lại dữ liệu có giá trị chẩn đoán trong ngân sách tài nguyên.

Với ứng dụng Java/Spring Boot, cần phân biệt **sampling trace** với **lọc hoặc sampling logs**. Trace sampling quyết định trace nào được ghi nhận và export. Log filtering/sampling quyết định log record nào được giữ hoặc chuyển tiếp. Hai chính sách có thể phối hợp qua `trace_id`/`span_id`, nhưng không nên áp dụng cùng một tỷ lệ cho mọi loại dữ liệu. Metrics phục vụ SLI/SLO thường cần được giữ ổn định; sampling traces không phải lý do để bỏ các phép đo metrics quan trọng.

## Chi phí đến từ đâu?

Chi phí telemetry có thể xuất hiện ở nhiều lớp:

- **Trong JVM:** instrumentation, tạo span/attribute, ghi log, đo thời gian và đồng bộ context.
- **SDK:** sampling, batch, queue, serialize và export.
- **Mạng:** số request OTLP, payload bytes, TLS và retry.
- **Collector:** receiver, processor, tail sampling, queue, memory và CPU.
- **Backend:** ingest, index, lưu trữ, retention và truy vấn.
- **Vận hành:** dashboard, alert, điều tra và quản lý cardinality.

Một chính sách sampling có thể giảm chi phí backend nhưng không nhất thiết giảm toàn bộ chi phí. Head sampling tại SDK giảm số trace được export từ ứng dụng. Tail sampling tại Collector có thể giữ trace lỗi/chậm tốt hơn, nhưng Collector vẫn phải nhận và giữ spans trước khi ra quyết định; vì vậy network và memory ở Collector vẫn chịu tải gần với lượng spans được gửi tới.

## Ước lượng volume traces

Có thể ước lượng dữ liệu trace được giữ theo công thức gần đúng:

\[
V_{day} = R \times S \times B \times 86{,}400 \times P
\]

Trong đó:

- (R): số request mỗi giây.
- (S): số span trung bình trên mỗi request.
- (B): kích thước trung bình của một span sau serialize.
- (P): tỷ lệ trace được giữ lại (từ 0 đến 1).

Ví dụ một dịch vụ có 1.000 request/giây, trung bình 8 spans/request, 1,5 KB/span và head sampling giữ 5% trace:

\[
1{,}000 \times 8 \times 1.5\text{ KB} \times 86{,}400 \times 0.05
\approx 51.8\text{ GB/ngày}
\]

Đây là ước lượng payload thô, chưa tính compression, protocol overhead, metadata, replication, index và retention. Kích thước span thực tế thay đổi theo số attributes, events, links và stack trace. Hãy đo từ môi trường staging/production để thay số liệu giả định bằng số liệu thực.

Tương tự, log volume có thể ước lượng bằng:

\[
V_{logs/day} = L \times B_l \times 86{,}400 \times P_l
\]

Trong đó (L) là log records/giây, (B_l) là bytes trung bình mỗi record và (P_l) là tỷ lệ record được giữ. Log burst do exception lặp hoặc debug logging có thể làm volume tăng nhanh hơn mức trung bình; nên theo dõi p95/p99 và burst rate, không chỉ trung bình ngày.

## Head sampling tại Java Agent hoặc SDK

Head sampling quyết định giữ trace khi root span được tạo. Quyết định được mã hóa vào sampling flag của trace context và được các service downstream kế thừa khi dùng parent-based sampler. Ưu điểm là giảm số spans được export ngay từ ứng dụng, qua đó giảm network, Collector ingest và backend storage.

Nhược điểm là quyết định được đưa ra trước khi biết toàn bộ kết quả request. Nếu trace bị loại ở đầu, downstream thường tiếp tục không ghi spans theo quyết định parent-based; lỗi hoặc latency phát sinh sau đó có thể không có trace để điều tra.

### Cấu hình Java Agent

Ví dụ giữ khoảng 10% trace bằng parent-based trace ID ratio sampler:

```bash
export OTEL_TRACES_SAMPLER=parentbased_traceidratio
export OTEL_TRACES_SAMPLER_ARG=0.10
```

`0.10` tương ứng tỷ lệ mục tiêu khoảng 10% cho root trace được quyết định tại tiến trình. Các span con tuân theo sampling decision của parent. Nếu nhiều service cùng tham gia một trace, cần dùng parent-based propagation để tránh mỗi service tự chọn một tỷ lệ độc lập gây trace không nhất quán.

### Cấu hình bằng OpenTelemetry Java SDK

Nếu ứng dụng tự khởi tạo SDK, có thể đặt sampler trong `SdkTracerProvider`:

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .setSampler(Sampler.parentBased(
                Sampler.traceIdRatioBased(0.10)))
        .build();
```

Chỉ cấu hình SDK trực tiếp khi ứng dụng sở hữu SDK. Nếu Java Agent hoặc Spring Boot starter đã quản lý provider, dùng cấu hình được hỗ trợ bởi thành phần đó; không tạo provider thứ hai chỉ để thay sampler.

## Parent-based sampling và tính nhất quán xuyên dịch vụ

Parent-based sampler giúp giữ quyết định sampling nhất quán theo trace context:

- Nếu span cha đã được sample, span con tiếp tục được sample.
- Nếu span cha đã không được sample, span con thường không tự bật recording.
- Nếu không có parent, root sampler quyết định theo chính sách cấu hình.

Điều này rất quan trọng với hệ thống nhiều service. Nếu mỗi service dùng sampler độc lập, một trace có thể chỉ còn vài đoạn rời rạc. Khi propagation bị đứt ở HTTP client, messaging hoặc async boundary, service nhận request có thể coi nó là root mới và đưa ra quyết định khác.

Hãy kiểm thử trace context propagation qua HTTP, queue/message broker, executor và reactive pipeline. Sampling chỉ nhất quán khi context được truyền đúng và các service tôn trọng parent decision.

## Head sampling và tail sampling

| Tiêu chí | Head sampling | Tail sampling |
| --- | --- | --- |
| Thời điểm quyết định | Khi root span bắt đầu. | Sau khi Collector nhận đủ dữ liệu trong một khoảng chờ. |
| Thông tin có sẵn | Context và attributes có ở đầu request. | Có thể xét status, latency, attributes và spans cuối trace. |
| Khả năng ưu tiên trace lỗi/chậm | Hạn chế nếu lỗi chỉ xuất hiện sau quyết định. | Có thể giữ trace lỗi/chậm theo policy. |
| Chi phí ứng dụng/network | Giảm sớm số spans được export. | Ứng dụng gửi nhiều spans hơn tới Collector. |
| Chi phí Collector | Thấp hơn tương ứng với volume đã giảm. | Cao hơn vì cần giữ state chờ quyết định. |
| Yêu cầu topology | Parent-based propagation nhất quán. | Cần trace affinity để spans cùng trace tới cùng Collector instance. |

Head sampling phù hợp khi cần giới hạn volume mạnh và có thể chấp nhận bỏ qua một phần trace lỗi hiếm. Tail sampling phù hợp khi cần ưu tiên giữ trace theo kết quả cuối cùng, đổi lại cần thêm tài nguyên và topology phức tạp hơn.

## Tail sampling tại Collector

Tail sampling thường được cấu hình trong Collector Contrib bằng `tail_sampling` processor. Ví dụ dưới đây giữ trace có lỗi, trace có latency từ một giây trở lên và một tỷ lệ nhỏ trace còn lại:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 3000
    spike_limit_mib: 600
  tail_sampling:
    decision_wait: 10s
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
          threshold_ms: 1000
      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
  batch: {}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/traces]
```

Các policy trong ví dụ được kết hợp theo logic giữ trace nếu khớp một trong các policy. Như vậy, trace lỗi hoặc chậm được giữ; trace còn lại có khoảng 5% cơ hội được giữ theo policy xác suất. Kiểm tra tài liệu của Collector Contrib version đang dùng vì tên component, policy và các tùy chọn có thể thay đổi.

`decision_wait` là khoảng thời gian Collector chờ spans của trace trước khi quyết định. Nếu đặt quá ngắn, spans đến muộn có thể không được tính vào quyết định; nếu quá dài, state phải được giữ lâu hơn và tiêu thụ nhiều bộ nhớ. `num_traces` và `expected_new_traces_per_sec` giúp sizing bộ nhớ/state theo throughput. Cần đo tải thực tế và theo dõi dropped spans, late spans cùng memory pressure.

### Tail sampling cần trace affinity

Các spans thuộc cùng Trace ID phải đến cùng instance đang giữ state của trace đó. Nếu load balancer phân phối spans ngẫu nhiên tới nhiều gateway replica, mỗi replica có thể chỉ nhìn thấy một phần trace và đưa ra quyết định thiếu dữ liệu.

Khi triển khai nhiều Collector gateway có tail sampling, dùng routing/load balancing theo Trace ID hoặc topology được thiết kế để giữ trace affinity. Một Kubernetes Service round-robin thông thường không tự bảo đảm các spans cùng trace tới cùng replica.

### Không thể tail-sample dữ liệu đã bị head-sample loại bỏ

Nếu Java Agent đã loại trace ở head sampling, Collector không nhận được spans để tail sampling xem xét. Khi muốn tail sampling quyết định theo lỗi/chậm, upstream cần gửi đầy đủ trace tới lớp Collector thực hiện quyết định, thường dùng sampler phù hợp như `always_on` ở SDK/agent và kiểm soát volume tại Collector.

Ví dụ cấu hình agent gửi spans tới Collector tail sampler:

```bash
export OTEL_TRACES_SAMPLER=always_on
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

Đặt `always_on` làm tăng lượng spans ứng dụng export. Chỉ dùng khi Collector có đủ capacity, tail sampling có sizing phù hợp và trace affinity đã được cấu hình. Nếu không cần tail sampling, head sampling thường đơn giản và tiết kiệm tài nguyên hơn.

## Giới hạn lượng logs theo severity

Logs có thể tăng đột biến do debug logging, exception lặp, retry loop hoặc request burst. Trước khi sampling, hãy xác định log nào cần giữ:

- DEBUG/TRACE: thường hữu ích khi phát triển hoặc điều tra có thời hạn; có thể tắt hoặc giảm sampling ở production.
- INFO: giữ các sự kiện vận hành quan trọng, lọc log lặp hoặc ít giá trị.
- WARN: thường cần giữ vì báo hiệu degradation hoặc fallback.
- ERROR/FATAL: ưu tiên giữ để phục vụ phản ứng sự cố; nếu volume tăng đột biến, cần rate control có chủ đích và cảnh báo riêng.
- SECURITY/AUDIT: không áp dụng sampling tùy tiện nếu có yêu cầu kiểm toán, tuân thủ hoặc điều tra bảo mật.

Không dùng một tỷ lệ sampling chung cho mọi severity. Ví dụ, có thể loại DEBUG ở production nhưng vẫn giữ WARN/ERROR. Với log audit, dùng pipeline lưu trữ có durability, integrity và retention riêng nếu yêu cầu cao hơn log vận hành thông thường.

## Lọc log DEBUG tại Collector

Ví dụ `filter` processor loại bỏ log TRACE/DEBUG khi `severity_number` được producer chuẩn hóa:

```yaml
processors:
  filter/drop_debug:
    error_mode: ignore
    logs:
      log_record:
        - 'severity_number > 0 and severity_number < SEVERITY_NUMBER_INFO'

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_debug, batch]
      exporters: [otlp/logs]
```

Điều kiện này loại severity đã biết thấp hơn INFO và giữ INFO trở lên. `severity_number` bằng 0 thường biểu thị chưa xác định; điều kiện có `> 0` giữ record đó thay vì vô tình xóa. Nếu producer dùng severity text hoặc mapping khác, chuẩn hóa trước khi filter. `filter` processor và OTTL cần có trong Collector distribution/version đang chạy; validate cấu hình và kiểm tra log thực tế trước khi áp dụng.

Lọc tại Collector giúp giảm backend ingest nhưng dữ liệu đã đi qua ứng dụng, SDK và mạng tới Collector. Nếu cần giảm cả chi phí trước Collector, hãy điều chỉnh log level, appender hoặc sampling policy ở ứng dụng. Cần thống nhất chính sách ở hai lớp để tránh producer gửi quá nhiều dữ liệu không cần thiết.

## Sampling log lặp và rate limiting

Ngoài severity filtering, có thể giảm log volume bằng các cách:

- **Sampling xác suất:** giữ một tỷ lệ log trong nhóm có đặc điểm ổn định, phù hợp với log lặp và không mang tính kiểm toán.
- **Rate limiting:** giới hạn số record trong một khoảng thời gian để một lỗi lặp không chiếm hết pipeline.
- **Deduplication/coalescing ở ứng dụng:** gom các thông điệp giống nhau thành một log tổng hợp kèm số lần xuất hiện.
- **Giảm verbosity:** chỉ bật DEBUG trong thời gian điều tra, có thời hạn và phạm vi service rõ ràng.
- **Giữ first/last occurrence:** với một số lỗi lặp, giữ lần đầu và lần gần nhất, đồng thời phát metric đếm số lần xảy ra.

Khả năng sampling/rate limit trực tiếp trong Collector phụ thuộc component và phiên bản. Nếu dùng probabilistic log sampler, chọn khóa ổn định để tránh cùng một loại sự kiện bị giữ/bỏ không nhất quán; kiểm tra component hỗ trợ log signal trong distribution. Không viết custom filter xóa log theo message text tự do nếu có thể làm mất thông tin về một lỗi mới.

Với ERROR/WARN tăng đột biến, có thể sampling các stack trace lặp nhưng vẫn cần giữ metric counter về tổng số lỗi và log mẫu đủ để điều tra. Không chỉ nhìn số log còn lại để suy ra tổng số lỗi sau khi sampling.

## Liên kết logs với traces

Log record có thể chứa `trace_id` và `span_id` để người vận hành mở trace liên quan. Điều này giúp giảm nhu cầu lưu toàn bộ chi tiết trong mọi log record. Tuy nhiên:

- Giữ trace context trong structured logs khi có span hiện hành.
- Không dùng `trace_id` hoặc `span_id` làm metric dimension vì cardinality rất cao.
- Log ngoài request context vẫn cần service, environment và event fields phù hợp.
- Sampling logs độc lập có thể giữ log nhưng bỏ trace tương ứng, hoặc ngược lại; cần xác định mục tiêu liên kết.
- Không xóa ERROR logs chỉ vì trace đã được sample; log có thể là nguồn chẩn đoán duy nhất.

Nếu cần đảm bảo một trace được giữ thì các log liên quan cũng được giữ, cần policy liên kết theo trace ID và kiểm thử thực tế. Không giả định head sampling trace tự động điều khiển log sampling nếu pipeline không có cơ chế nối hai quyết định.

## Không sampling metrics SLI/SLO một cách tùy tiện

Metrics thường là dữ liệu đã được tổng hợp. Nếu giảm ngẫu nhiên một phần metric measurements, counter, histogram hoặc gauge có thể mất ý nghĩa hoặc tạo sai lệch. Để giảm chi phí metrics, ưu tiên:

- Giảm cardinality bằng cách loại bỏ attributes có ID động.
- Chọn tập metric thực sự phục vụ SLI/SLO và vận hành.
- Điều chỉnh collection interval theo yêu cầu độ phân giải.
- Dùng aggregation/view phù hợp trước export.
- Tách metric debug khỏi metric cảnh báo quan trọng.

Nếu dùng delta temporality hoặc reader có collection interval, cần hiểu tác động của missed export và process restart. Không dùng trace sampling rate để suy ra metrics cũng chỉ cần giữ cùng tỷ lệ.

## Kiểm soát cardinality và payload

Sampling giảm số record được giữ nhưng không sửa được cardinality của record còn lại. Với traces/logs, tránh ghi các giá trị định danh không cần thiết như user ID, session ID, order ID, cache key, raw URL hoặc exception message vào dimensions được index rộng rãi. Với metrics, cardinality cao có thể làm tăng chi phí ingest và query ngay cả khi số metric name ít.

Giảm payload bằng cách:

- Chọn attributes có giá trị chẩn đoán rõ ràng.
- Không capture request/response body mặc định.
- Redact dữ liệu nhạy cảm trước khi export.
- Giới hạn stack trace hoặc event lặp theo chính sách.
- Chuẩn hóa route template thay cho URL động.
- Kiểm soát số lượng span events và links.

## Ước lượng ngân sách theo tín hiệu

Một bảng ngân sách có thể bắt đầu như sau và được thay bằng số đo thực tế:

| Tín hiệu | Đầu vào cần đo | Cách giảm volume | Điều cần bảo vệ |
| --- | --- | --- | --- |
| Traces | Request/s, spans/trace, bytes/span | Head/tail sampling, giảm attributes/events, loại spans không cần. | Trace lỗi/chậm và ngữ cảnh xuyên dịch vụ. |
| Logs | Records/s, bytes/record, phân bố severity | Severity filter, sampling log lặp, rate limit, giảm verbosity. | WARN/ERROR và security/audit theo chính sách. |
| Metrics | Data points/s, số series, cardinality | Giảm dimensions, chọn metric, điều chỉnh interval/aggregation. | SLI/SLO, saturation và cảnh báo quan trọng. |

Không nên chỉ tối ưu theo chi phí backend. Giảm volume quá mạnh có thể làm đội vận hành không còn đủ dữ liệu để xác định nguyên nhân sự cố. Hãy xem chi phí cùng thời gian phát hiện, thời gian điều tra và tỷ lệ sự cố có đủ telemetry.

## Quy trình xây sampling policy

1. Xác định câu hỏi vận hành mà mỗi trace/log/metric cần trả lời.
2. Đo request rate, spans/request, log records/giây, payload size và cardinality.
3. Xác định trace nào cần ưu tiên: lỗi, latency cao, service quan trọng hoặc luồng nghiệp vụ đặc biệt.
4. Chọn head sampling nếu cần giảm volume sớm; chọn tail sampling nếu cần quyết định dựa trên kết quả cuối trace.
5. Thiết kế parent-based propagation và trace affinity cho các service/Collector liên quan.
6. Phân loại logs theo severity; lọc DEBUG/TRACE và sampling log lặp có kiểm soát.
7. Giữ security/audit logs theo yêu cầu riêng; không áp dụng sampling không được phê duyệt.
8. Giữ metrics SLI/SLO ổn định; giảm cardinality trước khi nghĩ tới giảm số measurements.
9. Kiểm thử lỗi, latency cao, burst logs, queue saturation và backend outage.
10. So sánh volume, chi phí, dropped telemetry và khả năng điều tra trước/sau khi đổi policy.

## Kiểm thử sampling và log limits

Trong staging, chạy các tình huống:

- Request bình thường để đo tỷ lệ trace được giữ.
- Request lỗi và request vượt latency threshold để xác minh tail policy.
- Nhiều service nối tiếp để xác minh parent-based sampling và propagation.
- Async/message processing để xác minh trace context không bị đứt.
- Burst DEBUG logs để xác nhận filter/rate limit hoạt động.
- Burst ERROR logs để xác minh chính sách không làm mất toàn bộ bằng chứng lỗi.
- Security/audit event để xác nhận chúng không bị sampling trái yêu cầu.
- Collector restart hoặc tail sampler overload để quan sát memory, late spans và dropped data.

Theo dõi số trace được ghi, spans received/exported/dropped, log records theo severity, queue size, Collector memory, backend ingest và chi phí lưu trữ. Kiểm tra cả trace completeness, không chỉ phần trăm sample.

## Lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Head sampling quá thấp | Trace lỗi hiếm có thể không được ghi. | Tăng tỷ lệ có chủ đích hoặc dùng tail sampling cho lỗi/chậm. |
| Mỗi service tự chọn sampler độc lập | Một trace bị đứt đoạn giữa các service. | Dùng parent-based sampler và kiểm thử propagation. |
| Dùng head sampling rồi mong tail sampler phục hồi trace bị drop | Collector không nhận spans đã bị loại. | Gửi đủ spans tới tail sampler hoặc chọn head sampling phù hợp. |
| Tail sampling không có trace affinity | Các spans cùng trace nằm ở nhiều gateway, quyết định thiếu dữ liệu. | Routing theo Trace ID. |
| `decision_wait` quá ngắn | Spans đến muộn không được xét. | Đo network/processing delay và điều chỉnh thời gian chờ. |
| Lọc toàn bộ logs dưới ERROR | Mất WARN/INFO có ích cho điều tra degradation. | Phân loại severity theo nhu cầu và kiểm thử. |
| Sampling audit/security logs | Mất bằng chứng cần lưu giữ. | Dùng pipeline audit durable riêng. |
| Sampling metrics SLO như traces | Làm sai số đo và alert. | Giữ metrics quan trọng, giảm cardinality/interval có kiểm soát. |
| Chỉ lọc log ở Collector | Ứng dụng vẫn chịu chi phí tạo và gửi log tới Collector. | Điều chỉnh verbosity ở ứng dụng nếu cần giảm chi phí đầu-cuối. |

## Checklist triển khai

- Đo volume và payload của traces, logs, metrics trước khi chọn tỷ lệ.
- Dùng parent-based sampler để duy trì quyết định trace xuyên dịch vụ.
- Chọn head hoặc tail sampling theo mục tiêu điều tra và ngân sách Collector.
- Nếu tail sampling, bảo đảm đủ spans tới Collector và trace affinity.
- Giữ trace lỗi/chậm theo policy đã kiểm thử.
- Lọc TRACE/DEBUG hoặc sampling log lặp theo severity và mục đích.
- Giữ WARN/ERROR đủ để điều tra; bảo vệ security/audit theo yêu cầu riêng.
- Không sampling metrics SLI/SLO tùy tiện; ưu tiên giảm cardinality.
- Giới hạn attributes, events, body và dữ liệu nhạy cảm.
- Theo dõi sampled, received, exported, refused và dropped theo từng tín hiệu.
- Kiểm thử burst, lỗi, latency cao, async propagation và backend outage.

Lấy mẫu trace và giới hạn lượng logs là cách kiểm soát chi phí mà vẫn giữ dữ liệu cần thiết để vận hành. Head sampling giảm volume ngay trong Java Agent/SDK; tail sampling có thể ưu tiên trace lỗi/chậm nhưng cần Collector giữ state và định tuyến theo Trace ID. Logs nên được kiểm soát theo severity, lọc DEBUG/TRACE và giảm log lặp; security/audit logs cần chính sách riêng. Giữ metrics SLI/SLO ổn định, đo volume thực tế và kiểm thử trace completeness để cân bằng chi phí với khả năng chẩn đoán.
