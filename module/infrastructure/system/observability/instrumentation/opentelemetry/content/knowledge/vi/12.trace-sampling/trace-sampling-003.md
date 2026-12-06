# AlwaysOn, AlwaysOff và TraceIdRatioBased

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích sampling là gì và vì sao SDK cần quyết định có ghi nhận span hay không.
- Phân biệt `AlwaysOn`, `AlwaysOff` và `TraceIdRatioBased` trong OpenTelemetry Java.
- Chọn sampler theo mục tiêu môi trường, lưu lượng, chi phí và yêu cầu điều tra.
- Dùng `ParentBased` để giữ quyết định sampling nhất quán qua các service boundary.
- Cấu hình sampler bằng Java SDK hoặc biến môi trường trong Java agent/SDK autoconfigure.
- Kiểm thử sampling, phân biệt span bị drop với lỗi propagation/export và nhận biết giới hạn của head sampling.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất. Khi ứng dụng có nhiều request và nhiều span cho mỗi request, ghi lại toàn bộ trace có thể làm tăng CPU, băng thông, dung lượng lưu trữ và chi phí truy vấn. Sampling giúp SDK chọn trace nào được ghi nhận và xuất đi.

OpenTelemetry Java cung cấp các sampler cơ bản như `AlwaysOn`, `AlwaysOff` và `TraceIdRatioBased`. Chúng quyết định ở thời điểm span được tạo. Với ứng dụng nhiều dịch vụ, sampler còn phải phối hợp với remote parent để các service không tự đưa ra quyết định mâu thuẫn cho cùng một trace. Vì vậy, cần hiểu từng sampler riêng lẻ và cách bọc chúng bằng `ParentBased`.

## 1. Sampling trong tracing

Sampling là cơ chế quyết định span/trace nào được ghi nhận để xử lý và export. Trong SDK, sampler được gọi khi tạo span. Kết quả ảnh hưởng đến việc span có được ghi lại hay không và sampled flag trong `SpanContext`.

Các mục tiêu chính:

- Giảm lượng telemetry cần xử lý và lưu trữ.
- Giữ đủ dữ liệu để phát hiện latency, lỗi và hành vi bất thường.
- Duy trì quan hệ trace xuyên các dịch vụ.
- Cân bằng khả năng điều tra với chi phí vận hành.

Các sampler trong bài này là **head samplers**: quyết định được đưa ra khi span bắt đầu, trước khi biết toàn bộ kết quả của request. Chúng không thể dựa vào exception hoặc tổng latency của cả trace nếu các thông tin đó chỉ xuất hiện sau khi span đã bắt đầu.

### 1.1. Sampling áp dụng cho traces

Sampler của OpenTelemetry SDK điều khiển việc ghi nhận traces. Nó không tự giảm metrics hoặc logs. Metrics có cơ chế kiểm soát dữ liệu và cardinality riêng; logs có mức severity, filter và pipeline riêng. Nếu muốn giảm tổng chi phí observability, cần thiết kế chính sách cho từng signal.

### 1.2. Quyết định sampling và SpanContext

Một span có thể có context hợp lệ dù SDK không ghi span đó. Khi trace không được sample, `SpanContext` vẫn có thể mang trace ID, span ID và sampled flag không bật để context tiếp tục được truyền sang downstream.

Vì vậy:

- `SpanContext.isValid()` trả lời context có trace/span ID hợp lệ hay không.
- `SpanContext.getTraceFlags().isSampled()` cho biết sampled flag có bật hay không.
- `Span.isRecording()` cho biết span hiện tại có đang ghi dữ liệu hay không.

Không dùng riêng `isValid()` để kết luận span được export. Cũng không kết luận propagation bị lỗi chỉ vì không thấy span trong backend.

## 2. Ba sampler cơ bản

| Sampler | Quyết định | Trường hợp sử dụng điển hình | Rủi ro chính |
|---|---|---|---|
| `AlwaysOn` | Ghi và sample mọi span | Development, test hoặc hệ thống nhỏ có lưu lượng thấp | Chi phí và volume tăng nhanh khi tải lớn. |
| `AlwaysOff` | Không ghi span nào | Tạm tắt tracing, kiểm thử không cần trace hoặc môi trường bị giới hạn | Mất khả năng điều tra trace nếu bật nhầm ở production. |
| `TraceIdRatioBased(r)` | Sample một tỷ lệ trace dựa trên trace ID | Production cần giới hạn volume theo tỷ lệ | Có thể bỏ lỡ request lỗi hiếm; cần theo dõi tỷ lệ và ngân sách dữ liệu. |

Các sampler này có thể được tạo bằng OpenTelemetry Java SDK:

```java
Sampler.alwaysOn();
Sampler.alwaysOff();
Sampler.traceIdRatioBased(0.10);
```

Tham số của `traceIdRatioBased` nằm trong khoảng từ `0.0` đến `1.0`. Giá trị `0.0` không chọn trace nào theo tỷ lệ; `1.0` chọn tất cả trace theo tỷ lệ. Giá trị `0.10` có nghĩa mục tiêu xấp xỉ 10% trace trong một tập lớn, không phải cứ đúng 10 request bất kỳ thì có một request được chọn.

## 3. AlwaysOn

`AlwaysOn` luôn trả quyết định ghi nhận và sample span. Đây là lựa chọn đơn giản khi cần nhìn thấy toàn bộ trace.

### 3.1. Cách hoạt động

Khi SDK tạo span, `AlwaysOn` chọn span đó để ghi và đánh dấu sampled. Nếu mọi service dùng cấu hình tương thích, trace có thể được thu thập đầy đủ từ các bước đầu đến các dependency.

### 3.2. Cấu hình trong Java SDK

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(Sampler.alwaysOn())
    // Add span processor and exporter for the environment.
    .build();
```

Đây là đoạn cấu hình sampler; ứng dụng vẫn cần cấu hình Resource, span processor, exporter và lifecycle của provider.

### 3.3. Khi nào nên dùng?

`AlwaysOn` hữu ích trong development hoặc integration test khi cần quan sát mọi bước của một luồng. Nó cũng có thể phù hợp với service có lưu lượng rất thấp và có ngân sách telemetry rõ ràng.

Với production có lưu lượng lớn, `AlwaysOn` có thể làm tăng đáng kể lượng span, dung lượng Collector queue và chi phí backend. Cần đánh giá tải thực tế trước khi bật trên toàn hệ thống.

## 4. AlwaysOff

`AlwaysOff` luôn từ chối ghi span. Đây là cách tắt trace recording ở SDK thông qua sampler.

### 4.1. Cách hoạt động

Span được tạo dưới dạng non-recording span. SDK không thu thập attributes/events để export như một span được sample. Tuy vậy, context vẫn có thể tồn tại để truyền trace identity qua các service boundary; sampled flag sẽ không bật.

Điểm này quan trọng: `AlwaysOff` không đồng nghĩa xóa toàn bộ Context hoặc tắt HTTP request. Nó điều khiển việc ghi traces. Request nghiệp vụ vẫn chạy bình thường nếu ứng dụng không tự phụ thuộc vào việc span đang recording.

### 4.2. Cấu hình trong Java SDK

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(Sampler.alwaysOff())
    .build();
```

### 4.3. Khi nào nên dùng?

`AlwaysOff` có thể dùng trong test không cần kiểm tra traces, hoặc tạm thời tắt trace recording theo quyết định vận hành. Trước khi dùng ở production, cần xác nhận đây là chủ đích và có cảnh báo cấu hình để tránh mất khả năng điều tra.

Không dùng `AlwaysOff` như một cách xử lý exporter đang lỗi. Nếu Collector hoặc backend gặp sự cố, sampler off chỉ làm mất thêm dữ liệu thay vì khắc phục pipeline.

## 5. TraceIdRatioBased

`TraceIdRatioBased` chọn trace dựa trên trace ID với tỷ lệ cấu hình. Quyết định mang tính xác định theo trace ID, nên cùng một trace ID sẽ cho kết quả sampling nhất quán khi các SDK dùng cùng quy tắc và tỷ lệ.

### 5.1. Ý nghĩa của tỷ lệ

Ví dụ:

| Ratio | Mục tiêu xấp xỉ | Cách hiểu |
|---:|---:|---|
| `0.01` | 1% trace | Giữ một mẫu nhỏ để quan sát volume lớn. |
| `0.05` | 5% trace | Giữ nhiều dữ liệu hơn khi ngân sách cho phép. |
| `0.10` | 10% trace | Tỷ lệ minh họa cho môi trường có lưu lượng vừa. |
| `0.25` | 25% trace | Giữ một phần tư trace theo quyết định dựa trên ID. |
| `1.00` | 100% trace | Tương đương chọn tất cả theo tỷ lệ. |

Đây là tỷ lệ kỳ vọng trên một số lượng trace đủ lớn. Với lưu lượng thấp hoặc trong một khoảng thời gian ngắn, số trace thực tế có thể lệch đáng kể khỏi tỷ lệ mục tiêu.

### 5.2. Cấu hình trong Java SDK

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(Sampler.traceIdRatioBased(0.10))
    .build();
```

Tỷ lệ nên được cấu hình theo môi trường và ngân sách. Không thay đổi ngẫu nhiên giữa các service trong cùng một trace vì có thể tạo ra trace bị thiếu đoạn hoặc khó so sánh.

### 5.3. Tính xác định theo trace ID

Sampler dùng trace ID thay vì tung một đồng xu mới cho từng span. Vì vậy, quyết định có tính ổn định cho cùng trace ID và không phụ thuộc tên span hoặc attributes được thêm sau đó.

Điều này giúp tránh trường hợp các span trong một trace bị chọn độc lập một cách ngẫu nhiên. Tuy nhiên, khi nhận remote parent, vẫn cần xử lý quyết định parent một cách tường minh; `ParentBased` là wrapper thường dùng để giữ quan hệ sampling qua boundary.

## 6. ParentBased và sampling xuyên dịch vụ

Trong hệ thống nhiều service, một service có thể nhận context từ upstream. Nếu upstream đã quyết định sample hoặc drop trace, downstream nên tôn trọng quyết định đó để trace không bị đứt đoạn.

`ParentBased` là sampler wrapper áp dụng quyết định theo trạng thái parent:

- Nếu không có parent, dùng root sampler được cấu hình, chẳng hạn `TraceIdRatioBased`.
- Nếu parent sampled, tiếp tục sample span con.
- Nếu parent không sampled, thường drop span con theo nhánh parent-based tương ứng.

Nhờ đó, root sampler quyết định tỷ lệ trace mới bắt đầu tại service; các service downstream tiếp tục theo quyết định được truyền qua W3C Trace Context.

### 6.1. Cấu hình ParentBased với TraceIdRatioBased

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(
        Sampler.parentBased(
            Sampler.traceIdRatioBased(0.10)))
    .build();
```

Ví dụ này đặt tỷ lệ 10% cho trace root. Khi một request đi vào từ service upstream có parent hợp lệ, `ParentBased` xử lý span mới theo trạng thái sampling của parent. Tên API có thể khác nếu dùng phiên bản SDK rất cũ; hãy đồng bộ phiên bản OpenTelemetry API/SDK trong dependency management.

### 6.2. Vì sao không chỉ dùng TraceIdRatioBased ở mọi nơi?

Nếu từng service tự quyết định sampling mà không xét parent, cấu hình có thể làm trace bị phân mảnh khi các service dùng tỷ lệ hoặc chính sách khác nhau. `ParentBased` làm rõ rằng quyết định ở root được truyền xuống các span con, trong khi root sampler chịu trách nhiệm chọn trace mới.

Đối với remote parent không sampled, downstream thường tiếp tục không sample. Nếu hệ thống có trust boundary không chấp nhận remote sampled flag, cần xử lý ở ingress bằng policy riêng; không dùng sampler như cơ chế xác thực.

## 7. Cấu hình qua Java agent và SDK autoconfigure

OpenTelemetry Java agent và SDK autoconfigure hỗ trợ cấu hình sampler bằng biến môi trường. Hai biến chính:

- `OTEL_TRACES_SAMPLER`: tên sampler.
- `OTEL_TRACES_SAMPLER_ARG`: tham số cho sampler cần đối số, ví dụ tỷ lệ.

Ví dụ AlwaysOn:

```bash
OTEL_TRACES_SAMPLER=always_on
```

Ví dụ AlwaysOff:

```bash
OTEL_TRACES_SAMPLER=always_off
```

Ví dụ TraceIdRatioBased 10%:

```bash
OTEL_TRACES_SAMPLER=traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Ví dụ ParentBased với root TraceIdRatioBased:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Các giá trị sampler được hỗ trợ phụ thuộc phiên bản agent/SDK autoconfigure. Hãy kiểm tra tài liệu của phiên bản đang triển khai và xác nhận biến môi trường thực sự được đọc. SDK builder tự cấu hình thủ công không tự động áp dụng mọi biến `OTEL_*` nếu ứng dụng không dùng autoconfigure.

### 7.1. Ví dụ chạy Java agent

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_TRACES_SAMPLER=parentbased_traceidratio
export OTEL_TRACES_SAMPLER_ARG=0.10
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Ví dụ dùng Collector nội bộ và gRPC cho minh họa. Production cần endpoint, TLS, xác thực và network policy phù hợp. Cấu hình sampler không thay thế cấu hình exporter.

## 8. Chọn sampler theo môi trường

| Môi trường | Lựa chọn có thể cân nhắc | Lý do |
|---|---|---|
| Local development | `AlwaysOn` | Dễ quan sát toàn bộ luồng khi debug. |
| Unit test không kiểm tra telemetry | `AlwaysOff` hoặc test SDK riêng | Tránh tạo dữ liệu không cần thiết. |
| Integration test kiểm tra trace | `AlwaysOn` hoặc sampler xác định | Kết quả test ổn định và dễ xác minh. |
| Staging | `AlwaysOn` khi tải thấp hoặc ratio phù hợp | Quan sát đầy đủ hơn trước khi production. |
| Production lưu lượng lớn | `ParentBased(TraceIdRatioBased(r))` | Kiểm soát volume và giữ quyết định nhất quán qua service. |
| Tạm dừng ghi trace theo quyết định vận hành | `AlwaysOff` | Tắt trace recording có chủ đích, kèm cảnh báo. |

Không có một ratio đúng cho mọi hệ thống. Hãy dựa vào request rate, số span trung bình mỗi trace, dung lượng span, retention, khả năng xử lý Collector và chi phí backend.

## 9. Ước lượng volume và chi phí

Một cách ước lượng ban đầu:

```text
sampled traces / second
    ≈ incoming requests / second × sampling ratio

spans / second
    ≈ sampled traces / second × average spans per trace
```

Ví dụ giả định service nhận 500 request/giây, ratio là 0.05 và mỗi trace trung bình có 12 span:

```text
sampled traces / second ≈ 500 × 0.05 = 25
spans / second ≈ 25 × 12 = 300
```

Đây là ước lượng đơn giản. Nó chưa tính background traces, retries, nhiều ingress, span links, traffic không đồng đều, kích thước payload hoặc thay đổi span count theo loại request. Dùng số liệu thật từ Collector/backend để điều chỉnh ratio.

### 9.1. Giới hạn của tỷ lệ cố định

`TraceIdRatioBased` không biết trace có lỗi hay chậm trước khi quyết định. Một lỗi hiếm có thể rơi vào nhóm bị drop. Nếu yêu cầu điều tra cần giữ trace lỗi hoặc latency cao, cần cân nhắc tail sampling ở Collector hoặc chính sách sampling khác phù hợp. Không thể dùng attributes chỉ được thêm sau khi span bắt đầu để điều khiển head sampler đã quyết định.

### 9.2. Theo dõi hiệu quả sampling

Theo dõi:

- Số request đầu vào và tỷ lệ trace được sample.
- Số span/giây và kích thước dữ liệu export.
- Collector queue, memory, retry và export failure.
- Dung lượng lưu trữ, retention và chi phí truy vấn.
- Khả năng quan sát lỗi hiếm và các luồng nghiệp vụ quan trọng.

Nếu ratio tăng nhưng Collector queue đã bão hòa, việc tăng thêm sampling có thể làm tình hình xấu hơn. Cần điều chỉnh đồng thời năng lực pipeline và ngân sách dữ liệu.

## 10. Sampling, propagation và trust boundary

Sampler và propagator giải quyết hai vấn đề khác nhau:

- Propagator truyền trace context qua HTTP/RPC/messaging.
- Sampler quyết định span có được ghi nhận hay không.

Một trace không sampled vẫn có thể truyền `traceparent` với sampled flag không bật. `ParentBased` downstream có thể tôn trọng quyết định đó. Tuy nhiên, remote context từ public client không tự động đáng tin chỉ vì header đúng định dạng.

Tại ingress, tổ chức cần quyết định có chấp nhận remote parent và sampled flag hay không. Với nguồn ngoài trust domain, có thể bắt đầu trace mới để sampler nội bộ quyết định, hoặc áp dụng policy tại gateway. Không dùng trace flags để cấp quyền hoặc thay thế authentication.

## 11. Kiểm thử ba sampler

Kiểm thử nên xác minh quyết định sampler và kết quả span, thay vì chỉ nhìn backend có dữ liệu hay không.

### 11.1. Kiểm thử AlwaysOn

- Tạo span với `AlwaysOn`.
- Xác nhận span được recording và sampled.
- Xác nhận span processor/exporter nhận span sau khi span kết thúc.

### 11.2. Kiểm thử AlwaysOff

- Tạo span với `AlwaysOff`.
- Xác nhận span không recording và sampled flag không bật.
- Xác nhận request vẫn xử lý bình thường.
- Kiểm tra context vẫn có thể được truyền nếu instrumentation tiếp tục inject trace context.

### 11.3. Kiểm thử TraceIdRatioBased

- Dùng trace ID cố định trong test để quyết định có thể tái lập.
- Kiểm tra ratio `0.0` không sample và ratio `1.0` sample tất cả root trace theo sampler.
- Với ratio trung gian, kiểm tra nhiều trace ID và đánh giá tỷ lệ thống kê; không yêu cầu một batch nhỏ phải đúng chính xác phần trăm.
- Xác nhận cùng trace ID cho quyết định ổn định.

### 11.4. Kiểm thử ParentBased

- Tạo root span và xác nhận root sampler áp dụng tỷ lệ.
- Tạo child từ parent sampled và xác nhận child theo parent decision.
- Tạo child từ parent không sampled và xác nhận nhánh parent-based tương ứng.
- Truyền context qua hai service test để kiểm tra trace không bị phân mảnh do cấu hình sampler khác nhau.

### 11.5. Kiểm thử cấu hình môi trường

Chạy ứng dụng bằng Java agent với `OTEL_TRACES_SAMPLER` và `OTEL_TRACES_SAMPLER_ARG`. Xác minh agent đọc đúng cấu hình bằng hành vi sampler và log chẩn đoán phù hợp. Không chỉ kiểm tra biến đã tồn tại trong process environment.

## 12. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có span nào | `AlwaysOff`, ratio bằng 0, sampler cấu hình sai hoặc exporter lỗi. | Kiểm tra `isRecording()`, sampled flag, sampler config và exporter. |
| Trace chỉ có span ở một service | Service downstream dùng sampler không tôn trọng parent hoặc propagation bị mất. | Kiểm tra ParentBased, remote context và `traceparent`. |
| Số trace thấp hơn ratio dự kiến trong thời gian ngắn | Lưu lượng mẫu nhỏ hoặc phân bố trace ID không đều trong khoảng quan sát. | Đánh giá trên khoảng thời gian và số lượng trace lớn hơn. |
| Volume tăng đột ngột | Ratio thay đổi, `AlwaysOn` được bật hoặc nhiều SDK/agent cùng export. | Kiểm tra cấu hình từng deployment và exporter ownership. |
| Không giữ được trace lỗi hiếm | Head sampling đã drop trace trước khi biết kết quả lỗi. | Cân nhắc tail sampling hoặc chính sách ưu tiên phù hợp. |
| Metrics/logs vẫn nhiều dù traces giảm | Trace sampler không điều khiển các signal khác. | Cấu hình metrics/logs riêng. |
| Biến môi trường không có tác dụng | SDK builder thủ công không dùng autoconfigure hoặc sai tên sampler. | Kiểm tra cách khởi tạo SDK và phiên bản hỗ trợ. |

## 13. Quy trình triển khai sampler

1. **Đo lưu lượng hiện tại.** Thu thập request rate, số span mỗi trace và kích thước span.
2. **Xác định ngân sách.** Chọn volume telemetry và retention có thể vận hành.
3. **Chọn root sampler.** Dùng `AlwaysOn` khi cần đầy đủ và tải thấp; dùng `TraceIdRatioBased` khi cần giới hạn volume.
4. **Bọc bằng ParentBased.** Với hệ thống phân tán, tôn trọng sampling decision của parent trong cùng trust domain.
5. **Cấu hình đúng nơi.** Dùng Java SDK builder hoặc Java agent/SDK autoconfigure; tránh tưởng rằng mọi biến môi trường tự động có hiệu lực.
6. **Kiểm thử nhiều trạng thái parent.** Bao gồm local root, remote sampled và remote not sampled.
7. **Quan sát pipeline.** Theo dõi Collector queue, exporter failure, volume và chi phí backend.
8. **Đánh giá trace bị bỏ lỡ.** Nếu cần giữ trace lỗi/slow, xem xét tail sampling hoặc chính sách nâng cao.

## 14. Những nhầm lẫn thường gặp

- **AlwaysOn chỉ bật export, không ảnh hưởng chi phí.** Nó làm mọi span được ghi và sample, nên volume có thể tăng nhanh.
- **AlwaysOff xóa mọi trace context.** Span không được ghi, nhưng context vẫn có thể hợp lệ và được propagation.
- **TraceIdRatioBased tung đồng xu riêng cho từng span.** Quyết định dựa trên trace ID để có tính xác định.
- **Ratio 10% đảm bảo đúng 10 trong mỗi 100 request.** Đây là tỷ lệ mục tiêu thống kê trên tập đủ lớn.
- **TraceIdRatioBased tự giải quyết mọi remote parent.** Dùng ParentBased để thể hiện rõ chính sách theo parent.
- **Sampling traces cũng giảm metrics và logs.** Mỗi signal cần chính sách riêng.
- **Head sampler có thể giữ trace chỉ sau khi thấy lỗi.** Quyết định head sampling xảy ra lúc span bắt đầu; tail sampling mới đánh giá trace sau đó.
- **Không thấy span nghĩa là exporter hỏng.** Có thể sampler đã drop span; cần kiểm tra quyết định trước khi điều tra pipeline.

## 15. Checklist tự đánh giá

- [ ] Tôi giải thích được sampling và thời điểm sampler quyết định.
- [ ] Tôi phân biệt `AlwaysOn`, `AlwaysOff` và `TraceIdRatioBased`.
- [ ] Tôi hiểu ratio là tỷ lệ mục tiêu dựa trên trace ID, không phải quota chính xác theo từng batch.
- [ ] Tôi biết `AlwaysOff` không đồng nghĩa xóa Context propagation.
- [ ] Tôi dùng `ParentBased` để giữ quyết định sampling xuyên service.
- [ ] Tôi cấu hình được sampler qua Java SDK hoặc `OTEL_TRACES_SAMPLER`.
- [ ] Tôi phân biệt sampling traces với chính sách metrics/logs.
- [ ] Tôi biết giới hạn của head sampling và khi nào cần tail sampling.
- [ ] Tôi kiểm thử local root, remote sampled và remote not sampled.
- [ ] Tôi theo dõi volume, Collector queue và chi phí sau triển khai.

## Kết luận

`AlwaysOn` ghi nhận mọi span, `AlwaysOff` không ghi span và `TraceIdRatioBased` chọn trace theo một tỷ lệ xác định dựa trên trace ID. Các sampler này cung cấp lựa chọn đơn giản cho nhu cầu quan sát và ngân sách khác nhau. Trong hệ thống Java/Spring Boot phân tán, nên xác định root sampling policy và dùng `ParentBased` để downstream tôn trọng quyết định của parent trong cùng trust domain. Cần nhớ sampler điều khiển traces, không điều khiển metrics hoặc logs; head sampling quyết định sớm nên không thể biết trước trace nào sẽ lỗi hoặc chậm. Hãy cấu hình sampler đúng nơi, kiểm thử cả trạng thái parent sampled/not sampled và theo dõi volume thực tế ở Collector/backend để cân bằng khả năng điều tra với chi phí vận hành.
