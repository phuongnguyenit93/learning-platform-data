# Lấy mẫu theo quan hệ cha con và bảo toàn quyết định xuyên dịch vụ

## Mục tiêu

Trong hệ thống microservice, một request thường đi qua nhiều ứng dụng trước khi hoàn tất. Nếu mỗi service tự quyết định lấy mẫu độc lập, một trace có thể chỉ còn một vài đoạn: service đầu tiên giữ span nhưng service downstream bỏ span, hoặc service downstream giữ span trong khi span gốc không được gửi. Jaeger khi đó hiển thị trace không đầy đủ dù các service vẫn xử lý request bình thường.

OpenTelemetry giải quyết vấn đề nhất quán này bằng **ParentBased sampler**. Sampler ở root span đưa ra quyết định ban đầu; các span con kế thừa quyết định từ parent context. Quyết định được truyền qua ranh giới service bằng trace context, thường là W3C `traceparent`. Nhờ đó, các SDK có thể phối hợp để giữ hoặc loại toàn bộ một trace theo cùng một quyết định head sampling.

Trong module `OBSERVABILITY_TRACING_TOOLING_JAEGER`, cần hiểu rõ ranh giới trách nhiệm: ứng dụng và OpenTelemetry SDK quyết định head sampling; context propagation mang quyết định đó qua các service; Jaeger v2 tiếp nhận những span được gửi qua OTLP, xử lý pipeline, lưu trữ và cho phép truy vấn. Jaeger không thể khôi phục span đã bị SDK loại trước khi export.

Sau bài học, bạn có thể:

- Giải thích vì sao sampling độc lập ở từng service có thể làm trace bị phân mảnh.
- Cấu hình ParentBased sampler kết hợp TraceIdRatioBased sampler cho root span.
- Hiểu cách sampled flag trong W3C `traceparent` ảnh hưởng đến quyết định của service downstream.
- Phân biệt remote parent với local parent và các nhánh sampled/unsampled.
- Xác minh quyết định sampling xuyên qua nhiều service bằng Trace ID và Span ID.
- Nhận diện giới hạn của head sampling và khi nào cần tail sampling tại Collector.
- Chẩn đoán trace thiếu span do propagation, cấu hình sampler hoặc exporter.

## Vấn đề khi mỗi service lấy mẫu độc lập

Giả sử request đi qua `frontend`, `checkout` và `inventory`. Mỗi service dùng sampler xác suất 10% nhưng quyết định độc lập. Request có thể được giữ ở frontend, bị loại ở checkout và được giữ lại ở inventory nếu context bị đứt hoặc SDK không kế thừa parent decision. Khi đó Jaeger có thể nhận các span rời rạc thay vì một trace liên tục.

```mermaid
flowchart LR
    A[frontend<br/>giữ span] --> B[checkout<br/>loại span]
    B --> C[inventory<br/>giữ span độc lập]
    A -. trace bị thiếu đoạn .-> C
```

Vấn đề không nằm ở tỷ lệ sampling 10% tự thân. Vấn đề là các service không dùng chung một quyết định cho cùng trace. Sampling độc lập làm tăng xác suất trace chỉ còn một phần. Với trace có nhiều service, khả năng thiếu một hoặc nhiều đoạn càng lớn.

Một trace thường có một root span và nhiều span con. Nếu root được sample, các service downstream nên tiếp tục ghi nhận span con. Nếu root không được sample, các span con thông thường cũng không được export. Quyết định này cần được truyền cùng context, thay vì mỗi service tự tung một lần chọn ngẫu nhiên.

## Head sampling và ParentBased sampler

Head sampling diễn ra khi span bắt đầu, trước khi biết kết quả cuối của request. Sampler nhận thông tin có sẵn tại thời điểm đó như trace ID, span name, span kind, attributes ban đầu và parent context. Nó trả về quyết định ghi nhận span.

OpenTelemetry SDK cung cấp các dạng quyết định cơ bản:

| Quyết định | Ghi nhận span trong SDK | Được đánh dấu sampled để export |
|---|---|---|
| `DROP` | Không | Không |
| `RECORD_ONLY` | Có | Không |
| `RECORD_AND_SAMPLE` | Có | Có |

Trong ứng dụng thông thường, `RECORD_AND_SAMPLE` là quyết định cho phép span được gửi tới exporter. `DROP` tiết kiệm tài nguyên ở nguồn nhưng span không tới Jaeger. `RECORD_ONLY` có thể hữu ích cho một số instrumentation hoặc xử lý nội bộ, nhưng không nên mặc định rằng span này sẽ được export như span sampled.

### TraceIdRatioBased sampler

`TraceIdRatioBased` chọn root trace theo tỷ lệ dựa trên Trace ID. Ví dụ tỷ lệ `0.10` nghĩa là sampler chọn xấp xỉ 10% trace root trong dài hạn. Quyết định dựa trên định danh trace giúp một trace có kết quả ổn định, thay vì mỗi span tự chọn ngẫu nhiên.

Sampler này phù hợp làm root sampler khi cần kiểm soát tỷ lệ dữ liệu. Nó không tự giải quyết việc kế thừa quyết định từ parent; cần kết hợp với ParentBased để các span con theo cùng quyết định.

### ParentBased sampler

ParentBased sampler kiểm tra parent context trước. Nếu span có parent hợp lệ, sampler chọn nhánh tương ứng với trạng thái sampled của parent. Nếu không có parent hợp lệ, sampler gọi root sampler được cấu hình.

Các nhánh ParentBased thường được mô tả như sau:

| Loại parent | Parent sampled | Hành vi mặc định của ParentBased |
|---|---|---|
| Không có parent (root span) | Không áp dụng | Gọi root sampler, ví dụ TraceIdRatioBased |
| Remote parent | Có | `AlwaysOn` — giữ span con |
| Remote parent | Không | `AlwaysOff` — loại span con |
| Local parent | Có | `AlwaysOn` — giữ span con |
| Local parent | Không | `AlwaysOff` — loại span con |

Remote parent là context được extract từ service hoặc tiến trình khác, chẳng hạn từ HTTP header. Local parent là span cha đang tồn tại trong cùng tiến trình. Các nhánh mặc định giúp duy trì quyết định đã được đưa ra ở root khi trace đi qua nhiều service.

Một cấu hình ParentBased có thể dùng root sampler là TraceIdRatioBased với xác suất 10%. Root span quyết định giữ hay loại; các span con kế thừa sampled state từ parent. Nếu muốn thay đổi hành vi cho một nhánh parent, SDK cho phép cấu hình các delegate sampler riêng, nhưng cần có lý do vận hành rõ ràng và kiểm thử trên toàn bộ chuỗi service.

## Quyết định sampling đi qua W3C Trace Context

W3C Trace Context truyền thông tin trace qua HTTP bằng header `traceparent`. Header có dạng:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
│  │                                │                └─ trace-flags
│  │                                └────────────────── parent-id
│  └─────────────────────────────────────────────────── trace-id
└────────────────────────────────────────────────────── version
```

Bit thấp nhất trong `trace-flags` là sampled flag. Trong ví dụ, giá trị `01` cho biết sampled bit được đặt. Khi service downstream extract context, ParentBased sampler có thể dùng trạng thái này để quyết định có ghi nhận span con hay không.

Khi `checkout` nhận request từ `frontend`, nó extract `traceparent` và tạo server span. Khi `checkout` gọi `inventory`, HTTP client instrumentation tạo client span và inject context mới vào outbound request. Trace ID tiếp tục được giữ nguyên; parent ID trong header mới đại diện cho client span vừa tạo. `inventory` extract header và tạo server span con.

```mermaid
sequenceDiagram
    participant F as frontend
    participant C as checkout
    participant I as inventory
    F->>C: HTTP + traceparent sampled=1
    Note over C: ParentBased thấy remote parent sampled
    C->>I: HTTP + traceparent của client span sampled=1
    Note over I: ParentBased tiếp tục giữ span con
    I-->>C: Response
    C-->>F: Response
```

Sampled flag là thông tin propagation, không phải bằng chứng Jaeger đã lưu trace. Span vẫn có thể bị mất do exporter lỗi, network, Collector processor, storage hoặc retention. Ngoài ra, một hệ thống ở ranh giới tin cậy khác có thể áp dụng chính sách riêng thay vì tin hoàn toàn sampled flag từ client bên ngoài.

`tracestate` có thể mang metadata vendor-specific cùng trace context. Baggage mang các cặp key-value ứng dụng. Hai loại này không thay thế sampled flag và không phải cơ chế phân quyền.

## Cấu hình ParentBased sampler bằng OpenTelemetry SDK

### Cấu hình qua biến môi trường

OpenTelemetry SDK hỗ trợ cấu hình sampler bằng các biến môi trường chuẩn. Ví dụ chọn ParentBased với TraceIdRatioBased root sampler:

```bash
export OTEL_TRACES_SAMPLER=parentbased_traceidratio
export OTEL_TRACES_SAMPLER_ARG=0.10
```

Ý nghĩa:

- `OTEL_TRACES_SAMPLER` chọn ParentBased sampler với root sampler theo tỷ lệ Trace ID.
- `OTEL_TRACES_SAMPLER_ARG` đặt xác suất cho root sampler, ở đây là 10%.

Các biến này cần được SDK hoặc auto-configuration đang dùng hỗ trợ. Tên sampler và cú pháp chính xác có thể khác giữa SDK hoặc agent; hãy kiểm tra tài liệu của ngôn ngữ và phiên bản triển khai. Đặt cùng chính sách root ở các service để hành vi nhất quán khi context bị thiếu hoặc một operation bắt đầu trace mới.

### Cấu hình trực tiếp trong Java SDK

Nếu tự tạo OpenTelemetry SDK, có thể cấu hình sampler trực tiếp:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

Sampler rootSampler = Sampler.traceIdRatioBased(0.10);
Sampler sampler = Sampler.parentBased(rootSampler);

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .setSampler(sampler)
        .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
        .setTracerProvider(tracerProvider)
        .build();
```

Đây là ví dụ về cấu hình SDK thuần. Trong Spring Boot hoặc môi trường dùng Java agent, nên dùng cơ chế auto-configuration tương ứng thay vì tự tạo thêm một `SdkTracerProvider` thứ hai. Nhiều provider trong cùng ứng dụng có thể khiến instrumentation dùng provider khác nhau và trace bị chia tách.

### Cấu hình trong Spring Boot

Spring Boot với Micrometer Tracing cung cấp property sampling như `management.tracing.sampling.probability`. Property này cấu hình tỷ lệ lấy mẫu, nhưng hành vi parent-based cụ thể phụ thuộc tracer bridge và phiên bản được quản lý. Khi cần kiểm soát chính xác root sampler và các nhánh parent, xác minh SDK sampler thực tế qua dependency/version và cấu hình OpenTelemetry được hỗ trợ.

Ví dụ cấu hình tỷ lệ trong môi trường local:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

Tỷ lệ `1.0` hữu ích khi học và kiểm chứng vì giữ mọi root trace. Trong production, có thể dùng tỷ lệ thấp hơn cùng ParentBased sampler để span con kế thừa quyết định. Không suy luận rằng chỉ đặt sampling probability đã chứng minh mọi service đang dùng ParentBased; cần kiểm tra propagation và sampler implementation.

## Cấu hình nhất quán trên nhiều service

Để bảo toàn quyết định xuyên dịch vụ, các thành phần cần thống nhất các điểm sau:

1. **Propagation format:** các service phải hiểu cùng định dạng, thường là W3C Trace Context.
2. **Server extraction:** service nhận request phải extract context trước khi tạo server span.
3. **Client injection:** service gọi downstream phải inject context của outbound span vào request.
4. **ParentBased sampler:** span có parent hợp lệ phải kế thừa trạng thái sampled của parent.
5. **Root sampler:** các service cần chính sách root nhất quán cho trace mới hoặc context bị thiếu.
6. **Exporter:** các span được sample phải được gửi qua OTLP tới Jaeger v2 hoặc Collector gateway.

Ví dụ cấu hình môi trường cho nhiều service Java:

```bash
OTEL_SERVICE_NAME=checkout-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Mỗi service đặt `OTEL_SERVICE_NAME` riêng nhưng dùng cùng propagation format và sampler policy. Endpoint cần phân giải được từ vị trí chạy service. Nếu dùng OTLP/HTTP, chọn protocol và endpoint HTTP tương ứng, thường là cổng `4318` với path `/v1/traces` khi dùng endpoint signal-specific.

Nếu một service dùng ParentBased còn service khác luôn sample mọi span, service sau có thể ghi span ngay cả khi parent đã bị loại. Điều này tạo trace không đầy đủ hoặc trace fragment. Nếu mọi service dùng ParentBased nhưng một service không inject/extract context, service đó có thể tạo root trace mới và đưa ra quyết định độc lập. Cả cấu hình sampler lẫn propagation đều quan trọng.

## Ví dụ phân tích một quyết định

Giả sử `frontend` nhận request đầu tiên và tạo root span. Root sampler TraceIdRatioBased chọn trace này hay không.

| Root decision ở frontend | `checkout` nhận remote parent | ParentBased ở checkout | `inventory` nhận context từ checkout |
|---|---|---|---|
| Sampled | Sampled | Giữ span con | Sampled, tiếp tục giữ span |
| Not sampled | Not sampled | Loại span con | Not sampled, tiếp tục loại span |

Khi context được truyền đúng, các service downstream không tự chọn lại tỷ lệ cho trace đó. Điều này giữ cho trace nhất quán. Quyết định root có thể là giữ hoặc loại; ParentBased không làm tăng tỷ lệ của trace đã bị loại.

Nếu `checkout` không nhận được `traceparent`, nó xem request như một root mới và áp dụng root sampler riêng. Nó có thể chọn khác với quyết định ở frontend. Trong Jaeger, trace có thể xuất hiện thành hai Trace ID hoặc chỉ có một phần span.

## ParentBased không giải quyết mọi bài toán sampling

### Head sampling không biết kết quả cuối

ParentBased là cơ chế nhất quán quyết định head sampling, nhưng root sampler chạy trước khi biết request sẽ thành công, thất bại hay mất bao lâu. Nếu cần giữ mọi trace lỗi hoặc trace chậm, head sampler không thể dựa vào kết quả chưa xảy ra.

### Tail sampling tại Collector

Tail sampling đưa quyết định về Collector sau khi các span đã được nhận. Collector có thể giữ trace theo status lỗi, latency, attributes hoặc policy khác. Để tail sampling có đủ dữ liệu, SDK phải gửi các span cần thiết tới Collector; nếu head sampling loại trace ở nguồn, Collector không thể khôi phục span đã không được gửi.

Một mô hình phổ biến cho tail sampling là để SDK ghi và gửi toàn bộ trace tới một Collector gateway, sau đó gateway quyết định trace nào được export tới storage. Khi triển khai nhiều replica, các span cùng Trace ID cần được định tuyến tới cùng tail sampler instance có trạng thái. Điều này thường đòi hỏi một lớp load balancing theo Trace ID trước tail sampler.

### Span link không phải parent

ParentBased sampler dựa trên parent context. Span link chỉ tham chiếu tới một hoặc nhiều span context khác và không thiết lập parent-child relationship. Một consumer tạo root span mới rồi link tới nhiều message producer không tự động kế thừa sampling decision của từng producer chỉ vì có links.

Nếu cần sampling dựa trên link, phải chọn sampler hoặc pipeline có khả năng xét thông tin link và thiết kế rõ ràng. Không giả định ParentBased sẽ giữ trace chỉ vì link trỏ tới một span sampled.

### Ranh giới tin cậy

Một request từ Internet có thể gửi `traceparent` giả hoặc tự đặt sampled flag. Gateway không nên mặc định tin mọi context bên ngoài. Tùy chính sách, có thể tạo trace nội bộ mới và dùng span link để tham chiếu context ngoài, hoặc áp dụng một quy tắc trust boundary trước khi cho context đi vào mạng nội bộ. ParentBased chỉ kế thừa context mà nó nhận được; nó không xác thực nguồn gốc context.

## Jaeger v2 nhận dữ liệu đã được sampling như thế nào?

Ứng dụng Java hoặc service khác gửi span đã được SDK chọn qua OTLP. Jaeger v2 receiver tiếp nhận dữ liệu và chuyển qua traces pipeline. Processor có thể tiếp tục filter, enrich, batch hoặc thực hiện tail sampling nếu được cấu hình. Storage exporter ghi span còn lại vào backend. Jaeger Query/UI chỉ hiển thị dữ liệu đã được lưu và còn trong retention.

```mermaid
flowchart LR
    A[Root SDK sampler] --> B[ParentBased decision]
    B --> C[W3C traceparent]
    C --> D[Downstream SDK ParentBased]
    D --> E[OTLP exporter]
    E --> F[Jaeger v2 OTLP receiver]
    F --> G[Collector processors]
    G --> H[Storage exporter]
    H --> I[(Trace storage)]
    I --> J[Jaeger Query/UI]
```

Nếu SDK loại span ở head sampling, Jaeger không nhận span đó. Nếu SDK gửi span nhưng Jaeger filter loại, storage không lưu span. Nếu storage ghi thành công nhưng retention hết hạn, trace có thể không còn truy vấn được. Do đó, khi thấy trace thiếu span, hãy phân biệt lỗi propagation/sampling ở nguồn với filter, exporter và storage ở backend.

## Thực hành: bảo toàn sampling decision qua ba service

### Chuẩn bị

- Ba service hoặc ba endpoint mẫu: `frontend`, `checkout` và `inventory`.
- OpenTelemetry SDK/Java agent hoặc Micrometer Tracing có W3C propagation.
- Jaeger v2 nhận OTLP gRPC trên `4317` hoặc OTLP HTTP trên `4318`.
- Jaeger UI để tìm trace.

### Các bước

1. Cấu hình cả ba service dùng ParentBased sampler với root TraceIdRatioBased `0.10`.
2. Xác nhận HTTP server instrumentation extract W3C context.
3. Xác nhận HTTP client instrumentation inject context khi gọi service downstream.
4. Gửi nhiều request qua `frontend`.
5. Tìm trace được giữ trong Jaeger và kiểm tra các span của `checkout` và `inventory` có cùng Trace ID.
6. Kiểm tra Parent Span ID để xác nhận span client ở service gọi là parent của server span ở service nhận.
7. Gửi thêm request và quan sát các trace bị loại ở root không tạo span downstream được export.
8. Tạm thời tắt propagation ở một service trong môi trường local, gửi request và quan sát trace fragment hoặc root trace mới.
9. Bật propagation trở lại và xác nhận các service tiếp tục chia sẻ quyết định.

### Kết quả mong đợi

- Một trace được chọn ở root có span xuyên qua các service đã instrument.
- Các span con theo sampled decision của parent.
- Một trace bị loại ở root không xuất hiện một cách ngẫu nhiên ở service downstream khi ParentBased được cấu hình đúng.
- Khi propagation bị đứt, service downstream có thể tạo root mới và áp dụng root sampler độc lập.

Không dùng số lượng trace trong một mẫu nhỏ để kết luận tỷ lệ chính xác bằng 10%. TraceIdRatioBased là xác suất dài hạn; hãy gửi đủ request và so sánh tỷ lệ trên tập dữ liệu lớn hơn.

## Chẩn đoán khi trace bị phân mảnh

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Service đầu có trace nhưng downstream không có span | Parent sampled flag không được truyền hoặc downstream dùng sampler khác | Kiểm tra `traceparent`, ParentBased sampler và server extraction |
| Downstream có Trace ID mới | Thiếu hoặc không hợp lệ `traceparent` | Kiểm tra proxy/header forwarding và propagator |
| Downstream có span dù root không sampled | Service downstream dùng AlwaysOn hoặc tự tạo root trace | Kiểm tra sampler implementation và context hiện tại |
| Trace ID giống nhau nhưng thiếu một service | Span bị filter, export lỗi hoặc service không được instrument | Kiểm tra span ở receiver, processors và exporter |
| Các service sample với tỷ lệ khác nhau | Root sampler không đồng nhất hoặc context bị đứt | Chuẩn hóa cấu hình root sampler và propagation |
| Jaeger không có trace dù sampled flag là `01` | Exporter/network/receiver/storage lỗi hoặc dữ liệu hết retention | Kiểm tra SDK export logs, OTLP receiver, pipeline và storage |
| Trace ngoài được kế thừa ngoài ý muốn | Gateway tin context không đáng tin | Thiết kế trust boundary và chính sách tạo root/link |

Quy trình điều tra:

1. Lấy Trace ID của request và xác định service đầu tiên có span.
2. Kiểm tra `traceparent` tại ranh giới outbound của service đó.
3. So sánh header sau proxy với header tới server downstream.
4. Kiểm tra sampled flag và Parent Span ID.
5. Kiểm tra sampler thực tế của từng SDK hoặc Java agent.
6. Kiểm tra SDK exporter có gửi span hay không và receiver Jaeger có nhận được không.
7. Kiểm tra processor filter/sampling, storage exporter và truy vấn Jaeger.

Một sampled flag đúng chỉ xác nhận context mang trạng thái sampled. Nó không chứng minh exporter đã gửi, Collector đã nhận hoặc storage đã ghi dữ liệu.

## Checklist triển khai

- [ ] Root sampler được chọn rõ ràng, ví dụ TraceIdRatioBased với tỷ lệ đã xác định.
- [ ] Các service dùng ParentBased sampler để span con kế thừa parent decision.
- [ ] W3C Trace Context được bật nhất quán ở HTTP server và client.
- [ ] Proxy/gateway giữ hoặc cập nhật trace headers đúng theo vai trò instrumentation.
- [ ] Không có nhiều tracer provider hoặc auto-instrumentation tạo span trùng.
- [ ] Root sampler nhất quán giữa các service cho trường hợp không có parent.
- [ ] Sampling policy được kiểm tra khi trace đi qua nhiều ngôn ngữ/SDK.
- [ ] Baggage không bị nhầm với sampled flag và không chứa dữ liệu nhạy cảm.
- [ ] Gateway xử lý context từ nguồn không tin cậy theo trust boundary.
- [ ] Nếu dùng tail sampling, SDK gửi đủ span và routing giữ các span cùng Trace ID trên cùng sampler instance.
- [ ] Jaeger v2 nhận OTLP và lưu span đã được chọn.
- [ ] Đã kiểm tra trace trong Jaeger bằng Trace ID, Span ID và Parent Span ID.

## Nguyên tắc ghi nhớ

Root sampler đưa ra quyết định head sampling; ParentBased sampler giữ quyết định đó cho các span con. W3C `traceparent` truyền sampled flag và parent context qua HTTP. Khi client inject và server extract đúng, các service có thể cùng giữ hoặc loại một trace. Nếu context bị đứt, downstream có thể tạo root mới và quyết định độc lập. Jaeger v2 chỉ lưu những span thực sự tới pipeline và vượt qua các bước xử lý; nó không thể khôi phục dữ liệu đã bị loại ở SDK.

## Tài liệu tham khảo

- [OpenTelemetry Trace SDK Specification — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling) — sampler decisions, ParentBased và TraceIdRatioBased.
- [OpenTelemetry SDK Environment Variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/) — `OTEL_TRACES_SAMPLER` và `OTEL_TRACES_SAMPLER_ARG`.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — `traceparent`, sampled flag và propagation qua HTTP.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — inject/extract context giữa các service.
- [Jaeger v2 Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/) — nhận trace từ OpenTelemetry qua OTLP.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu hình receiver, processors, exporters và storage pipeline.
