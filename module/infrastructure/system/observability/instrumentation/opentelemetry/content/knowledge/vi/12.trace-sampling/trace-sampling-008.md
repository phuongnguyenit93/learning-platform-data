# Chính sách ưu tiên lỗi, độ trễ hoặc luồng nghiệp vụ quan trọng

Một hệ thống Java/Spring Boot có thể tạo ra hàng triệu trace mỗi ngày. Lưu tất cả trace giúp điều tra đầy đủ nhưng làm tăng chi phí truyền dữ liệu, lưu trữ và truy vấn. Lấy mẫu theo một tỷ lệ cố định giảm tải, nhưng có thể bỏ qua đúng những request quan trọng: request bị lỗi, request chậm bất thường hoặc luồng nghiệp vụ có giá trị cao.

Một chính sách lấy mẫu hữu ích cần phân biệt hai thời điểm ra quyết định. **Head sampling** quyết định ngay khi span gốc bắt đầu, trước khi biết request sẽ thành công hay thất bại. **Tail sampling** chờ nhận các span của trace rồi mới quyết định, nhờ đó có thể ưu tiên lỗi, độ trễ thực tế hoặc thuộc tính nghiệp vụ được ghi trong trace. Hai cách có thể phối hợp, nhưng dữ liệu đã bị loại ở đầu nguồn sẽ không thể được Collector khôi phục.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, mục tiêu là thiết kế chính sách giữ lại trace có giá trị điều tra cao, đồng thời kiểm soát lưu lượng và tài nguyên của Collector.

## 1. Xác định trace nào đáng được giữ

Các nhóm trace thường cần ưu tiên:

| Nhóm | Điều kiện giữ | Giá trị điều tra |
|---|---|---|
| Trace có lỗi | Có span mang status `ERROR` | Cho biết lỗi phát sinh ở dịch vụ hoặc thao tác nào |
| Trace chậm | Tổng thời lượng trace vượt ngưỡng | Giúp tìm bottleneck và phụ thuộc phản hồi chậm |
| Luồng nghiệp vụ quan trọng | Có thuộc tính đánh dấu như `app.business.priority=critical` | Bảo đảm giao dịch quan trọng có trace để kiểm tra |
| Mẫu lưu lượng bình thường | Chọn một tỷ lệ nhỏ theo trace ID | Cung cấp baseline cho hành vi bình thường và so sánh xu hướng |

Ví dụ, một dịch vụ checkout có thể giữ mọi trace lỗi, mọi trace chậm hơn 1,5 giây, mọi trace của luồng thanh toán quan trọng và thêm 1% trace bình thường. Chính sách này giúp giữ lại dữ liệu phục vụ sự cố mà vẫn có mẫu đại diện cho hoạt động thường ngày.

Không phải trace nào cũng cần cùng một mức ưu tiên. Hãy xác định trước mục tiêu vận hành: điều tra lỗi, theo dõi SLO, kiểm tra giao dịch quan trọng, hay lấy baseline. Điều kiện lấy mẫu nên gắn với câu hỏi mà nhóm vận hành cần trả lời.

## 2. Head sampling và giới hạn khi ưu tiên lỗi

Head sampler đưa ra quyết định khi span được tạo. Với `parentbased_traceidratio`, span gốc được chọn theo tỷ lệ dựa trên trace ID; các span con thường tôn trọng quyết định của parent. Điều này giúp các dịch vụ trong cùng trace có quyết định nhất quán.

Ví dụ cấu hình Java Agent hoặc SDK Autoconfigure:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.05
```

Giá trị `0.05` tương ứng khoảng 5% trace gốc được chọn theo tỷ lệ. Các dịch vụ downstream dùng parent-based sampling sẽ tiếp tục theo sampled flag đã truyền trong trace context.

Head sampling có giới hạn quan trọng: tại thời điểm span gốc bắt đầu, sampler chưa biết request sẽ lỗi hay mất bao lâu. Một request được chọn có thể kết thúc thành công nhanh chóng; một request bị loại có thể trở thành lỗi nghiêm trọng sau đó. Vì vậy, head sampling theo tỷ lệ không thể bảo đảm giữ tất cả trace lỗi hoặc trace chậm.

Head sampling vẫn phù hợp khi:

- Cần giảm lưu lượng telemetry ngay tại ứng dụng.
- Chấp nhận chỉ giữ một mẫu của cả request thành công và thất bại.
- Muốn giữ nhất quán quyết định qua nhiều dịch vụ bằng parent-based sampling.
- Có thể xác định luồng quan trọng ngay lúc tạo span gốc và dùng custom sampler phù hợp.

Nếu mức độ quan trọng chỉ được biết sau khi nghiệp vụ chạy, ví dụ sau khi phát hiện lỗi hoặc chọn fallback, head sampler không thể dựa vào thông tin đó để thay đổi quyết định đã đưa ra. Khi cần ưu tiên theo kết quả cuối cùng, tail sampling phù hợp hơn.

## 3. Parent-based sampling giữ quyết định xuyên dịch vụ

Giả sử `checkout-api` tạo server span và gọi `payment-api`, sau đó `payment-api` gọi `ledger-api`. Với parent-based sampling, sampled flag trong context được truyền qua `traceparent` ảnh hưởng tới quyết định của các span downstream.

```mermaid
flowchart TD
    A[checkout-api: root sampler] -->|sampled=true| B[payment-api: honor parent]
    B -->|sampled=true| C[ledger-api: honor parent]
    D[checkout-api: root sampler] -->|sampled=false| E[payment-api: non-recording]
    E -->|sampled=false| F[ledger-api: non-recording]
```

Điều này tránh tình huống một dịch vụ giữ span còn dịch vụ tiếp theo lại tự chọn tỷ lệ độc lập, khiến trace bị thiếu đoạn. Các dịch vụ cần thống nhất propagator và sampler. Nếu một dịch vụ tạo trace mới hoặc bỏ qua parent context, trace có thể bị tách.

Parent-based sampling không giải quyết bài toán giữ trace lỗi bị head sampler loại ở đầu nguồn. Khi root trace có sampled flag tắt, các dịch vụ downstream thường tiếp tục không ghi span theo parent-based policy. Collector không thể giữ những span chưa từng được gửi tới nó.

## 4. Tail sampling quyết định sau khi quan sát trace

Tail sampling thường chạy trong OpenTelemetry Collector. Collector giữ các span đến theo trace ID trong một khoảng thời gian, chờ đủ dữ liệu cần thiết rồi đánh giá các policy. Vì đã quan sát được trạng thái lỗi, thời lượng và attributes, Collector có thể ưu tiên trace theo kết quả thực tế.

Một bộ policy thường có thể kết hợp:

- **Status code:** giữ trace có span status `ERROR`.
- **Latency:** giữ trace có thời lượng vượt ngưỡng.
- **String/numeric/boolean attribute:** giữ trace có thuộc tính đánh dấu luồng nghiệp vụ quan trọng hoặc điều kiện vận hành.
- **Probabilistic:** giữ một tỷ lệ nhỏ trace còn lại để làm baseline.

Với tập policy độc lập, trace thường được giữ nếu thỏa một policy trong tập. Nếu cần điều kiện kết hợp AND, dùng policy `and` hoặc `composite` được phiên bản Collector hỗ trợ. Hãy xác nhận semantics và component có mặt trong đúng distribution đang triển khai.

## 5. Ví dụ Collector giữ lỗi, trace chậm và giao dịch quan trọng

Ví dụ dưới đây giữ trace nếu có lỗi, thời lượng vượt 1.500 ms, được đánh dấu là giao dịch quan trọng, hoặc thuộc mẫu baseline 1%. `tail_sampling` chỉ xử lý traces; metrics và logs có pipeline riêng.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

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

      - name: keep-slow-traces
        type: latency
        latency:
          threshold_ms: 1500

      - name: keep-critical-business
        type: string_attribute
        string_attribute:
          key: app.business.priority
          values: ["critical"]

      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 1

  batch:
    timeout: 5s

exporters:
  otlp:
    endpoint: trace-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
```

Trong ví dụ:

- `keep-errors` giữ trace có span status `ERROR`.
- `keep-slow-traces` giữ trace có thời lượng lớn hơn ngưỡng cấu hình.
- `keep-critical-business` giữ trace có thuộc tính `app.business.priority=critical`.
- `baseline-sample` giữ một mẫu 1% để có dữ liệu bình thường.
- `decision_wait` quy định thời gian Collector chờ span trước khi đưa ra quyết định.
- `num_traces` và `expected_new_traces_per_sec` giúp Collector dự trù dung lượng theo số trace đang chờ và lưu lượng mới.

Đây là cấu hình minh họa. Tên component, trường cấu hình, exporter và khả năng policy phụ thuộc phiên bản Collector/distribution. Hãy kiểm tra cấu hình bằng đúng binary sẽ triển khai và điều chỉnh giới hạn bộ nhớ theo tải thực tế. `insecure: true` chỉ phù hợp cho ví dụ mạng thử nghiệm được bảo vệ; môi trường thật cần TLS và xác thực phù hợp.

## 6. Ứng dụng phải đánh dấu đúng lỗi và nghiệp vụ quan trọng

Tail sampling chỉ có thể quyết định dựa trên dữ liệu Collector nhận được. Nếu span lỗi không được đặt status `ERROR`, policy `status_code` có thể không nhận ra lỗi đó. Nếu luồng quan trọng không có attribute nhận diện, policy thuộc tính sẽ không giữ trace theo ý định.

Ví dụ đánh dấu một luồng thanh toán quan trọng khi tạo span nghiệp vụ:

```java
Span span = tracer.spanBuilder("checkout.submit")
        .setAttribute("app.business.priority", "critical")
        .startSpan();

try (Scope scope = span.makeCurrent()) {
    checkoutService.submit(command);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

Thuộc tính `app.business.priority` nên có tập giá trị nhỏ, ví dụ `critical`, `standard` hoặc `background`. Đặt nó trên span gốc hoặc span nghiệp vụ chắc chắn xuất hiện trong trace. Không dùng order ID, customer ID, email, số tiền chính xác hoặc giá trị tùy ý làm giá trị policy; chúng tạo cardinality cao và có thể làm lộ dữ liệu.

Với lỗi được xử lý bằng fallback, hãy đặt status theo kết quả của từng span. Span attempt thất bại có thể là `ERROR`, trong khi span nghiệp vụ hoàn tất thành công. Nếu mục tiêu là giữ mọi trace có lỗi phụ thuộc đã phục hồi, policy `status_code` sẽ giữ trace vì span attempt mang `ERROR`. Nếu chỉ muốn giữ lỗi đầu cuối, cần thiết kế policy dựa trên thuộc tính kết quả cuối cùng hoặc status của span đại diện cho thao tác đầu cuối.

## 7. Tail sampling yêu cầu nhận đủ span của cùng một trace

Tail sampler cần các span thuộc cùng trace để quyết định chính xác. Nếu span của một trace bị phân tán tới nhiều Collector instance độc lập, mỗi instance có thể chỉ thấy một phần trace và đưa ra quyết định sai.

Khi mở rộng tail sampling thành nhiều replica:

1. Định tuyến theo trace ID để mọi span của cùng trace tới cùng một tail-sampling instance.
2. Dùng lớp load balancing hỗ trợ routing key theo trace ID ở trước nhóm Collector.
3. Bảo đảm mọi dịch vụ gửi tới cùng lớp định tuyến và không có đường gửi bỏ qua nó.
4. Theo dõi tình trạng mất span, late spans và thời gian chờ quyết định.
5. Kiểm tra lại routing khi scale replica hoặc thay đổi topology.

```mermaid
flowchart LR
    A[Spring Boot services] --> B[OTLP ingress / load balancer]
    B -->|route by trace ID| C1[Tail sampler A]
    B -->|route by trace ID| C2[Tail sampler B]
    C1 --> D[Trace backend]
    C2 --> D
```

Không dùng round-robin đơn giản giữa nhiều tail sampler nếu nó có thể chia span cùng trace sang các replica khác nhau. Cấu hình load balancing cụ thể phụ thuộc Collector topology và resolver được dùng.

## 8. Cấu hình head sampling thế nào khi dùng tail sampling?

Nếu mục tiêu là giữ mọi trace lỗi hoặc chậm, các span cần được gửi tới Collector trước khi quyết định tail sampling. Nếu SDK head sampler chỉ gửi 5% trace, Collector chỉ có thể ưu tiên lỗi và trace chậm trong 5% đó.

Với tail sampling cần quan sát toàn bộ trace, cấu hình nguồn thường dùng sampler giữ tất cả span để Collector quyết định:

```bash
OTEL_TRACES_SAMPLER=always_on
```

Áp dụng nhất quán cho các dịch vụ trong đường đi của trace. Nếu một dịch vụ downstream vẫn dùng parent-based sampler và nhận sampled flag tắt từ upstream, nó có thể tiếp tục bỏ span trước khi gửi tới Collector.

Điều này làm tăng lưu lượng OTLP, CPU, bộ nhớ và băng thông giữa ứng dụng với Collector. Tail sampling chuyển nơi ra quyết định và cần tài nguyên để giữ trace trong thời gian chờ; nó không loại bỏ chi phí thu thập ban đầu.

Có thể chọn mô hình khác nếu không đủ tài nguyên:

- Giữ toàn bộ trace trong một nhóm dịch vụ hoặc luồng nghiệp vụ có yêu cầu cao.
- Dùng head sampling có tỷ lệ cho traffic bình thường và chấp nhận rằng lỗi bị loại ở nguồn không thể phục hồi.
- Dùng custom head sampler khi tính chất quan trọng đã biết ngay lúc tạo span gốc, rồi kết hợp tail sampling cho dữ liệu đã được gửi.
- Tách pipeline hoặc Collector pool theo nhóm workload nếu cần giới hạn blast radius và tài nguyên.

Không đặt `parentbased_traceidratio` ở nguồn với tỷ lệ thấp rồi tuyên bố Collector sẽ giữ được tất cả trace lỗi. Những trace không được ghi và gửi từ SDK sẽ không đến tail sampler.

## 9. Head sampling tùy chỉnh cho luồng quan trọng đã biết trước

Một số luồng nghiệp vụ có thể nhận diện ngay tại điểm vào, ví dụ endpoint xử lý giao dịch thanh toán hoặc thao tác quản trị nhạy cảm. Nếu cần giảm tải trước Collector, custom sampler có thể xem xét attributes được cung cấp ngay khi tạo span gốc.

Điểm cần lưu ý:

- Sampler chỉ có thể dùng thông tin có sẵn tại thời điểm `startSpan()`.
- Attribute được thêm sau khi span đã bắt đầu không thể thay đổi quyết định head sampling.
- Custom sampler cần được triển khai, kiểm thử và quản lý phiên bản như mã ứng dụng.
- Parent-based behavior cần được giữ để các dịch vụ downstream tôn trọng quyết định của trace.

Ví dụ ý tưởng: nếu request đã được phân loại là `critical` trước khi tạo root span, sampler có thể chọn `RECORD_AND_SAMPLE`; các request khác được chọn theo tỷ lệ. Đây là logic tùy chỉnh trong Java SDK, không phải khả năng tự động của `parentbased_traceidratio` chỉ nhờ thêm một attribute sau đó.

Khi dùng Java Agent với cấu hình sampler chuẩn qua `OTEL_*`, không giả định có thể khai báo mọi quy tắc nghiệp vụ phức tạp bằng biến môi trường. Cần xác nhận agent version hỗ trợ custom sampler/integration nào hoặc chuyển việc quyết định sang Collector tail sampling.

## 10. Chọn ngưỡng latency có ý nghĩa

Một ngưỡng latency cố định quá thấp có thể giữ phần lớn trace; ngưỡng quá cao có thể bỏ qua suy giảm mà người dùng đã cảm nhận. Nên chọn ngưỡng theo SLO và phân bố thời gian thực tế.

Ví dụ:

- API đọc thông thường có mục tiêu p95 dưới 300 ms: ngưỡng 1.000 ms có thể bắt được request bất thường.
- API checkout có mục tiêu p95 dưới 1 giây: ngưỡng 1.500 ms có thể phù hợp để bắt trace chậm rõ rệt.
- Job nền chạy vài phút: cần ngưỡng riêng, không dùng chung với HTTP request.

Không nên dùng một ngưỡng latency duy nhất cho mọi loại span nếu thời gian xử lý bình thường khác nhau nhiều. Có thể phân nhóm policy theo service, route hoặc workload class với attributes có cardinality thấp. Cũng cần tính đến clock skew, span thiếu và trace đến muộn khi phân tích thời lượng.

## 11. Ưu tiên lỗi nào và lỗi ở cấp nào?

`status_code` policy thường giữ trace khi có span mang status `ERROR`. Điều đó có nghĩa một lỗi đã được phục hồi ở span con vẫn có thể khiến toàn trace được giữ. Đây thường là điều mong muốn khi điều tra lỗi phụ thuộc, nhưng có thể làm tỷ lệ sample tăng nếu ứng dụng đánh dấu quá nhiều lỗi có thể dự đoán hoặc lỗi nghiệp vụ bình thường.

Hãy phân biệt:

| Loại tình huống | Cách biểu diễn | Tác động tới policy |
|---|---|---|
| Lỗi kỹ thuật chưa phục hồi | Span liên quan có status `ERROR` và exception event | Giữ trace theo status policy |
| Lỗi phụ thuộc đã fallback thành công | Span attempt có `ERROR`, span nghiệp vụ thành công | Trace vẫn được giữ nếu policy xem mọi span lỗi |
| Từ chối nghiệp vụ hợp lệ | Ghi outcome/attribute theo quy ước, không nhất thiết đặt `ERROR` | Không bị giữ như lỗi kỹ thuật trừ khi có policy riêng |
| Request thất bại cuối cùng | Span nghiệp vụ hoặc server span thể hiện lỗi theo semantic conventions | Giữ trace theo status policy |

Nếu muốn giữ riêng trace lỗi đầu cuối, có thể thêm thuộc tính như `app.operation.outcome=failure` trên span nghiệp vụ và dùng attribute policy. Khi đó cần bảo đảm attribute được đặt trước khi span kết thúc và Collector nhận được span đó.

## 12. Kiểm soát chi phí và giới hạn của tail sampling

Tail sampling cần giữ span trong bộ nhớ cho tới khi ra quyết định. Các yếu tố chính gồm:

- Số trace mới mỗi giây.
- Số span trung bình trong mỗi trace.
- Kích thước attributes và events.
- `decision_wait`.
- Số trace đồng thời được giữ (`num_traces`).
- Tốc độ exporter và khả năng tiếp nhận của backend.

Nếu `decision_wait` quá ngắn, Collector có thể quyết định trước khi span quan trọng đến. Nếu quá dài, số trace chờ tăng và cần nhiều bộ nhớ hơn. Nếu `num_traces` quá thấp so với tải, Collector có thể không giữ đủ trạng thái để đánh giá trace. Nếu backend chậm, exporter queue cũng có thể tăng độc lập với tail sampler.

Hãy đo lưu lượng đỉnh, kích thước trace và thời gian hoàn tất trace. Thiết kế headroom cho burst, theo dõi dropped spans và memory pressure, đặt memory limiter và giới hạn queue. Không coi các giá trị ví dụ trong cấu hình là sizing production.

## 13. Theo dõi chính sách sampling

Một chính sách sampling cũng cần được quan sát. Nên theo dõi:

- Tổng số trace nhận vào Collector.
- Số trace được giữ và bị loại theo từng policy nếu phiên bản processor cung cấp thống kê đó.
- Số trace đang chờ quyết định và tình trạng quá tải.
- Số span đến muộn hoặc trace thiếu span nếu có chỉ dấu tương ứng.
- Mức dùng CPU, memory, queue và lỗi exporter.
- Tỷ lệ trace lỗi, trace chậm và luồng quan trọng được giữ.

Đối chiếu metric nội bộ của Collector với backend để phát hiện chênh lệch giữa số trace được quyết định giữ và số trace thực sự xuất thành công. Health check của Collector không chứng minh rằng policy đang giữ đúng loại trace mong muốn.

## 14. Kiểm thử chính sách bằng các kịch bản có kiểm soát

Trước khi triển khai rộng, tạo các trace mẫu có điều kiện rõ ràng:

| Kịch bản | Thuộc tính/kết quả | Kết quả mong đợi |
|---|---|---|
| Request bình thường | Không lỗi, dưới ngưỡng latency, không critical | Chỉ được giữ nếu trúng baseline sample |
| Request lỗi | Một span status `ERROR` | Được giữ bởi `keep-errors` |
| Request chậm | Trace duration vượt 1.500 ms | Được giữ bởi `keep-slow-traces` |
| Luồng critical | `app.business.priority=critical` | Được giữ bởi policy nghiệp vụ |
| Critical nhưng lỗi | Critical và có status `ERROR` | Được giữ; kiểm tra policy nào match nếu có telemetry chẩn đoán |
| Primary lỗi, backup thành công | Attempt có `ERROR`, parent outcome success | Được giữ nếu policy giữ mọi span lỗi |
| Thiếu business attribute | Không có key priority | Không được giữ theo policy critical |
| Span đến muộn | Một phần trace đến sau `decision_wait` | Kiểm tra hành vi late-span theo phiên bản và topology |

Kiểm tra trace ID và quan hệ parent-child ở backend. Đặc biệt, xác nhận tất cả span của một trace được đưa đến cùng tail sampler; nếu không, kết quả policy không phản ánh toàn bộ trace.

## 15. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng head ratio thấp nhưng kỳ vọng giữ mọi lỗi | Trace lỗi bị loại trước khi Collector nhìn thấy | Gửi đủ trace tới tail sampler hoặc chấp nhận giới hạn rõ ràng |
| Không đặt span status `ERROR` | Policy lỗi không nhận diện được trace | Instrument exception/status theo ngữ nghĩa span |
| Đánh dấu mọi từ chối nghiệp vụ là lỗi | Tỷ lệ giữ trace tăng và gây nhiễu | Phân biệt lỗi kỹ thuật với kết quả nghiệp vụ hợp lệ |
| Không gắn business priority attribute | Trace quan trọng không match policy | Đánh dấu tại span gốc hoặc span nghiệp vụ ổn định |
| Attribute có giá trị tùy ý | Cardinality tăng và khó quản lý | Dùng enum/tập giá trị nhỏ, không chứa PII |
| Nhiều tail sampler nhận cùng trace theo round-robin | Mỗi instance chỉ thấy một phần trace | Route theo trace ID |
| `decision_wait` quá ngắn | Thiếu span khi đưa ra quyết định | Đo thời gian hoàn tất trace và tăng wait phù hợp |
| Capacity thấp hơn lưu lượng đỉnh | Mất trạng thái trace hoặc dữ liệu | Sizing theo trace/s, span/trace, kích thước và burst |
| Coi tail sampling không tốn tài nguyên | Collector quá tải vì nhận toàn bộ trace | Đo CPU, memory, network và exporter queue |

## 16. Quy trình thiết kế chính sách cho Java/Spring Boot

1. Phân loại trace cần giữ: lỗi, latency, nghiệp vụ critical và baseline.
2. Chọn nơi ra quyết định: head sampling, tail sampling hoặc kết hợp với giới hạn đã hiểu.
3. Nếu cần giữ lỗi/trace chậm sau khi biết kết quả, bảo đảm SDK gửi đủ trace tới Collector.
4. Chuẩn hóa status `ERROR` và exception events ở các span có trách nhiệm.
5. Đặt business priority attribute ổn định, ít giá trị và không nhạy cảm.
6. Cấu hình tail-sampling policies theo điều kiện và thứ tự xử lý phù hợp.
7. Route toàn bộ span cùng trace ID tới cùng tail-sampling instance.
8. Sizing `decision_wait`, `num_traces`, memory và exporter queue theo tải đo được.
9. Kiểm thử trace bình thường, lỗi, chậm, critical, fallback và span đến muộn.
10. Theo dõi số trace nhận/giữ/bỏ, dropped spans và tài nguyên Collector sau triển khai.

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chính sách tốt giữ được dữ liệu cần cho câu hỏi vận hành: lỗi nằm ở đâu, request nào chậm, và luồng nghiệp vụ nào cần điều tra. Head sampling giảm tải sớm nhưng không biết kết quả tương lai; tail sampling có thể ưu tiên theo kết quả thực tế nhưng cần nhận đủ span và tài nguyên để chờ quyết định. Kết hợp đúng hai cơ chế giúp ứng dụng Java/Spring Boot kiểm soát chi phí mà vẫn giữ được trace có giá trị cao.
