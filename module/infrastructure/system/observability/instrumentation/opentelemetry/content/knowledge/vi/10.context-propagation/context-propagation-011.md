# Proxy, cổng API và ranh giới có thể làm mất ngữ cảnh

Trong hệ thống Java/Spring Boot, request thường đi qua nhiều lớp mạng trước khi đến ứng dụng: CDN, load balancer, reverse proxy, API gateway, service mesh sidecar rồi mới đến HTTP server. Mỗi lớp có thể chuyển tiếp request, tạo span riêng, thay đổi header hoặc kết thúc một miền tin cậy. Chỉ cần một hop loại bỏ hoặc ghi đè trace context sai cách, trace có thể bị tách thành nhiều phần hoặc quan hệ cha-con không còn phản ánh đúng luồng request.

W3C Trace Context dùng `traceparent` và `tracestate` để truyền thông tin tracing qua HTTP. Proxy cần xử lý các header này như metadata end-to-end theo chính sách rõ ràng. Nếu proxy chỉ chuyển tiếp request, nó thường giữ nguyên các header hợp lệ. Nếu gateway có instrumentation và tạo span cho chính nó, gateway phải extract context inbound rồi inject context outbound tương ứng với span hiện hành. Ở ranh giới Internet hoặc giữa các miền tin cậy, hệ thống còn cần quyết định có tiếp tục trace context do bên ngoài gửi đến hay khởi tạo trace mới.

## 1. Các lớp trung gian trong một request

Một luồng điển hình có thể gồm:

```mermaid
flowchart LR
    U[Client] --> C[CDN / Edge]
    C --> L[Load balancer]
    L --> G[API gateway]
    G --> M[Service mesh sidecar]
    M --> A[Spring Boot service]
    A --> D[Downstream service]
```

Mỗi lớp có thể thực hiện một hoặc nhiều vai trò:

| Lớp | Vai trò mạng | Vai trò tracing có thể có |
|---|---|---|
| CDN / edge proxy | Kết thúc TLS, cache, lọc request | Chỉ forward header hoặc tạo span cho request edge |
| Load balancer | Chọn upstream, health check | Thường chỉ chuyển tiếp; một số hệ thống có telemetry riêng |
| API gateway | Xác thực, routing, rate limit, biến đổi request | Tạo server span cho request vào và client span cho request ra |
| Service mesh sidecar | Proxy lưu lượng giữa dịch vụ | Có thể tạo span hoặc metric mạng nếu được cấu hình |
| Spring Boot application | Xử lý nghiệp vụ | Java agent hoặc instrumentation tạo server/client/database spans |

Không phải mọi hop đều cần tạo span. Proxy thuần chuyển tiếp có thể chỉ giữ context để ứng dụng downstream tiếp tục trace. Nếu proxy có instrumentation, span của nó nên phản ánh một thao tác có ý nghĩa và parent-child relationship phải đúng.

## 2. Hai cách xử lý context ở proxy

### Chuyển tiếp trong suốt (pass-through)

Proxy nhận request, giữ các header trace hợp lệ và gửi request đến upstream mà không tạo span đại diện cho thao tác proxy. Trong trường hợp này:

- `traceparent` được chuyển tiếp theo giá trị nhận được.
- `tracestate` hợp lệ được giữ lại theo giới hạn và quy tắc của W3C.
- Proxy không tự tạo trace ID hoặc parent span ID mới.
- Dịch vụ upstream extract context và tạo span con theo parent từ xa.

Pass-through phù hợp khi proxy không cần xuất hiện như một thao tác riêng trong trace. Nó đòi hỏi cấu hình header forwarding chính xác và không vô tình xóa metadata trong allowlist hoặc quy tắc rewrite.

### Terminate và tạo span mới tại gateway

Gateway có instrumentation thường tạo server span cho request inbound. Khi gateway gọi upstream, nó tạo client span hoặc dùng instrumentation outbound tương ứng, đặt span đó làm current rồi inject context mới vào request gửi đi.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as checkout-api
    C->>G: Request + traceparent (parent C1)
    Note over G: Extract C1, tạo server span G1
    G->>A: Request + traceparent (parent G2)
    Note over G: G2 là client span của gateway
    Note over A: Extract G2, tạo server span A1
    A-->>G: Response
    G-->>C: Response
```

Trace ID được giữ nguyên nếu gateway tiếp tục trace hiện tại. Parent ID outbound đổi thành span ID của gateway đang thực hiện lời gọi. Vì thế, không nên sao chép nguyên header inbound sang request outbound sau khi đã tạo span gateway; làm vậy sẽ bỏ qua span gateway trong quan hệ trace.

Nếu gateway chỉ tạo server span mà không tạo client span khi gọi upstream, nó vẫn có thể inject context của server span hiện hành. Tuy nhiên, client span riêng thường giúp phân biệt thời gian xử lý nội bộ gateway với thời gian gọi upstream và phù hợp hơn với mô hình client/server instrumentation.

## 3. `traceparent` và `tracestate` phải được xử lý như header end-to-end

`traceparent` mang version, trace ID, parent span ID và trace flags. `tracestate` mang các mục vendor-specific theo quy tắc W3C. Đây là metadata cần đi cùng request đến dịch vụ tiếp theo, không phải header hop-by-hop dùng để điều khiển kết nối giữa hai proxy liền kề.

Một proxy có thể làm mất context khi:

- Chỉ forward các header nằm trong allowlist nhưng chưa thêm `traceparent` và `tracestate`.
- Xóa header không nhận diện được trong quá trình chuẩn hóa request.
- Tạo một header mới với giá trị rỗng hoặc giá trị mặc định và ghi đè giá trị inbound.
- Gộp nhiều giá trị `traceparent` thành một chuỗi không hợp lệ.
- Loại `tracestate` vì giới hạn kích thước mà không có chính sách phù hợp.
- Chuyển request qua giao thức hoặc adapter mới nhưng quên ánh xạ metadata.

Tên HTTP header không phân biệt chữ hoa/chữ thường. Proxy có thể chuẩn hóa cách viết tên header, nhưng cần giữ nguyên giá trị và ngữ nghĩa. `traceparent` phải được xử lý theo parser tuân thủ W3C; không tự nối các giá trị trùng hoặc sửa các trường ID bằng chuỗi.

Với phiên bản `00`, header `traceparent` hợp lệ có bốn trường. Nhiều giá trị xung đột, trace ID/parent ID toàn số 0, sai độ dài hoặc sai định dạng đều có thể làm receiver bỏ qua context. Khi gateway tạo span mới, hãy để OpenTelemetry propagator tạo header outbound; đừng tự thay parent ID bằng cách chỉnh chuỗi.

`tracestate` có giới hạn về số mục và độ dài tổng thể. Khi gateway cập nhật mục của vendor mình, mục đó được đưa lên đầu danh sách; các mục hợp lệ của vendor khác cần được giữ nếu có thể. Nếu phải cắt giảm do giới hạn, tuân thủ quy tắc chuẩn thay vì xóa toàn bộ header theo mặc định.

## 4. Header allowlist, rewrite và chuẩn hóa

Nhiều gateway chỉ chuyển tiếp một tập header đã cho phép. Đây là biện pháp hợp lý để kiểm soát dữ liệu, nhưng allowlist cần bao gồm các header observability mà kiến trúc cho phép:

| Header | Mục đích | Xử lý cần thiết |
|---|---|---|
| `traceparent` | Truyền trace ID, parent span ID và flags | Giữ giá trị hợp lệ hoặc để propagator tạo giá trị mới sau khi tạo span gateway |
| `tracestate` | Trạng thái vendor-specific | Giữ và cập nhật theo W3C; tôn trọng giới hạn |
| `baggage` | Metadata key-value được phép truyền xuyên dịch vụ | Chỉ forward theo allowlist và chính sách dữ liệu; giới hạn kích thước |

Không phải mọi hệ thống đều cần forward baggage. Nếu gateway không cho phép baggage đi qua, cần xác định đó là chính sách có chủ đích và chấp nhận rằng metadata này không còn ở downstream. `baggage` không phải nơi chứa credential hoặc dữ liệu cá nhân.

Khi cấu hình proxy:

- Kiểm tra cả chiều inbound lẫn outbound; cấu hình nhận header không bảo đảm header được gửi tiếp.
- Kiểm tra rule remove, rename, overwrite và header size limits.
- Tránh tạo nhiều bản sao của `traceparent` hoặc `tracestate`.
- Nếu proxy chuyển HTTP/1.1 sang HTTP/2 hoặc gRPC, ánh xạ metadata đúng với transport đích.
- Đảm bảo middleware ghi đè request headers không xóa các header được instrumentation inject sau đó.
- Xác định rõ component nào sở hữu inject/extract để không có nhiều lớp cùng ghi đè context.

Với browser gọi API khác origin, CORS preflight cũng cần cho phép client gửi các header tracing cần thiết, chẳng hạn `traceparent` và `tracestate`; nếu dùng Baggage thì cần quyết định có cho phép `baggage` hay không. Cấu hình CORS phải giới hạn origin và header theo yêu cầu ứng dụng, không mở rộng tùy tiện chỉ để telemetry hoạt động.

## 5. Ranh giới tin cậy: tiếp tục trace hay bắt đầu trace mới?

Header tracing có thể do client bên ngoài tự tạo. Trace ID và sampled flag không phải bằng chứng xác thực. Ở ingress công khai, tổ chức cần xác định có tin trace context từ client hay không.

Hai chính sách thường gặp:

**Tiếp tục context inbound:** gateway extract `traceparent` và tiếp tục trace do client khởi tạo. Cách này hữu ích khi client thuộc cùng miền quan sát hoặc có yêu cầu trace xuyên biên giới rõ ràng. Cần bảo đảm sampler không để client ép hệ thống ghi nhận toàn bộ lưu lượng bằng sampled flag.

**Tạo trace mới tại ranh giới tin cậy:** gateway bỏ qua hoặc làm sạch context inbound theo chính sách, tạo trace gốc mới và inject context mới vào downstream. Cách này cô lập trace nội bộ khỏi metadata do nguồn bên ngoài kiểm soát. Nếu vẫn cần liên kết với trace bên ngoài để điều tra, có thể giữ một liên kết có kiểm soát bằng span links hoặc correlation metadata được phép, thay vì tin toàn bộ context inbound.

Quyết định phụ thuộc kiến trúc, không có một lựa chọn áp dụng cho mọi hệ thống. Cần thống nhất chính sách giữa gateway, service mesh và ứng dụng để tránh mỗi lớp tự ý tiếp tục hoặc khởi tạo lại trace.

Không dùng trace ID, `tracestate`, baggage hoặc sampled flag để quyết định quyền truy cập, danh tính người dùng, thanh toán hay tính hợp lệ của request. Các trường này chỉ phục vụ quan sát và có thể bị gửi từ nguồn không tin cậy.

## 6. Sampling tại ingress và các proxy

Nếu gateway tin parent sampled flag từ client không kiểm soát, client có thể cố tình gửi request với sampled flag bật để làm tăng lượng trace được giữ. Ngược lại, nếu gateway luôn loại context inbound hoặc áp dụng sampler không nhất quán, trace có thể bị chia cắt.

Với OpenTelemetry SDK, `ParentBased` sampler thường kế thừa quyết định sampling của parent; root sampler quyết định cho trace gốc. Ở ingress, hãy cấu hình root sampler và chính sách remote parent phù hợp với trust boundary. Có thể dùng sampler tùy chỉnh để xử lý remote parent theo quy tắc tổ chức. Nếu cần quyết định dựa trên kết quả hoàn chỉnh của request, tail sampling tại Collector là một lựa chọn, nhưng Collector cần nhận đủ các span liên quan và định tuyến các span cùng trace đến cùng đơn vị xử lý.

Proxy thuần pass-through không nên tự sửa sampled bit. Gateway có instrumentation phải để SDK/propagator thực hiện quyết định và tạo header outbound. Không thay đổi sampled bit bằng cách chỉnh chuỗi `traceparent` thủ công.

## 7. Service mesh và nguy cơ instrument trùng

Service mesh thường có sidecar hoặc proxy ở mỗi workload. Một số mesh có thể tạo telemetry cho request mạng; ứng dụng Spring Boot đồng thời có thể dùng OpenTelemetry Java agent để instrument HTTP server và client.

Nếu cả sidecar và ứng dụng cùng tạo span cho cùng một ranh giới mà không có thiết kế rõ ràng, trace có thể có các span lặp hoặc quan hệ cha-con khó hiểu. Cần quyết định lớp nào tạo span cho từng thao tác:

- Sidecar có thể tập trung vào latency và lỗi ở lớp mạng.
- Ứng dụng có thể tập trung vào span nghiệp vụ, framework và database.
- Nếu cả hai phát span, xác định cách truyền context giữa chúng và kiểm tra trace thực tế để bảo đảm không tạo vòng hoặc parent sai.

Không giả định sidecar tự động chia sẻ cùng một SDK hoặc cùng backend với ứng dụng. Sidecar có thể xuất telemetry riêng, dùng định dạng hoặc pipeline khác. Hãy kiểm tra cách cấu hình trace context propagation và backend của mesh đang triển khai.

## 8. HTTP, gRPC và message broker qua proxy

W3C Trace Context thường được truyền qua HTTP headers. Khi chuyển giao thức, lớp adapter phải ánh xạ context sang carrier tương ứng:

| Transport | Nơi mang context | Điều cần kiểm tra |
|---|---|---|
| HTTP/1.1 hoặc HTTP/2 | Request headers | `traceparent`, `tracestate` có được forward và không bị duplicate |
| gRPC | Metadata | Client/server instrumentation có inject/extract metadata tương thích |
| Message broker | Message headers/properties | Producer inject, consumer extract; broker không xóa metadata tùy chỉnh |
| Async worker | Context trong tiến trình hoặc metadata của message | Context được truyền qua executor; không phụ thuộc thread cũ |

Với batch consumer nhận nhiều message từ nhiều trace, không ép tất cả context thành một parent duy nhất. Span xử lý batch có thể dùng links đến các context nguồn. Khi message đi qua broker hoặc bridge, kiểm tra cả producer, broker connector và consumer; header có thể bị mất ở bất kỳ lớp nào.

## 9. Cách kiểm tra context bị mất ở hop nào

Đừng chỉ kiểm tra backend cuối cùng. Hãy chọn một request mẫu và quan sát header tại từng ranh giới:

1. **Client trước khi gửi:** xác nhận `traceparent` đã được inject và có trace ID hợp lệ.
2. **Proxy ingress:** xác nhận header nhận vào có mặt, không bị duplicate hoặc rewrite.
3. **Proxy egress:** xác nhận header được giữ nguyên nếu pass-through, hoặc được tạo lại từ span hiện hành nếu gateway instrumented.
4. **Ứng dụng Spring Boot nhận request:** kiểm tra server span có trace ID mong đợi và parent span ID tương ứng.
5. **Ứng dụng gọi downstream:** kiểm tra client span và header outbound; parent ID phải là span đang thực hiện lời gọi.
6. **Collector/backend:** sau khi xác nhận context và span được tạo, mới kiểm tra exporter, Collector pipeline và sampling nếu dữ liệu vẫn không xuất hiện.

Không ghi toàn bộ headers của request production vào log để chẩn đoán. Ghi có chọn lọc trạng thái hiện diện, định dạng hợp lệ và các ID cần thiết theo chính sách dữ liệu; tránh ghi baggage hoặc header xác thực.

### Bảng triệu chứng và nguyên nhân

| Triệu chứng | Điểm nghi ngờ | Kiểm tra tiếp theo |
|---|---|---|
| Trace ID đổi ngay sau API gateway | Gateway khởi tạo trace mới hoặc không extract inbound | Xác nhận trust policy và server span gateway |
| Trace ID giữ nguyên nhưng parent ID trỏ sai | Gateway forward header cũ sau khi đã tạo span mới | Kiểm tra client span và thời điểm inject outbound |
| Context mất ở một proxy cụ thể | Header allowlist, rewrite hoặc size limit | So sánh inbound/outbound headers tại proxy đó |
| `traceparent` có hai giá trị | Middleware hoặc proxy append thay vì replace đúng cách | Kiểm tra quy tắc duplicate header và parser receiver |
| HTTP trace tốt nhưng gRPC trace bị đứt | Metadata không được inject/extract ở transport gRPC | Kiểm tra client/server interceptor |
| Trace có span sidecar và app bị lặp | Hai lớp cùng instrument một ranh giới | Xác định ownership span và cấu hình mesh/agent |
| Chỉ thiếu một số trace, context vẫn đúng | Sampling hoặc lỗi export | Kiểm tra sampled flag, sampler, exporter và Collector |

## 10. Ví dụ cấu hình và vận hành OpenTelemetry Java

Với Java agent hoặc SDK autoconfigure, W3C Trace Context thường được bật bằng cấu hình propagator:

```bash
OTEL_PROPAGATORS=tracecontext
```

Nếu cần baggage và đã có chính sách cho phép truyền, có thể dùng:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

Với gateway Spring Boot tự cấu hình SDK, dùng `W3CTraceContextPropagator` và để instrumentation HTTP thực hiện inject/extract. Ví dụ khởi tạo propagator:

```java
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.sdk.OpenTelemetrySdk;

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
        .setPropagators(ContextPropagators.create(
                W3CTraceContextPropagator.getInstance()))
        .build();
```

Đây chỉ là phần cấu hình propagator. Một ứng dụng thực tế còn cần tracer provider, sampler, span processor, exporter và quản lý vòng đời SDK. Nếu Java agent hoặc Spring Boot starter đã sở hữu SDK, hãy cấu hình qua integration đó thay vì tạo thêm global SDK cạnh tranh.

Đối với proxy, cấu hình cụ thể phụ thuộc sản phẩm đang dùng. Dù dùng Nginx, Envoy, ingress controller, API gateway hay service mesh, review cần trả lời được:

- Header tracing nào được nhận và forward?
- Thành phần nào tạo span cho request inbound và outbound?
- Khi có span gateway, header outbound lấy context từ span nào?
- Có chính sách riêng cho request từ Internet không?
- Header duplicate, malformed và vượt giới hạn được xử lý ra sao?
- Baggage có được phép qua ranh giới này không?
- Có instrumentation trùng giữa sidecar và ứng dụng không?

## Checklist triển khai

- [ ] Vẽ đầy đủ các hop từ client đến ứng dụng và các dịch vụ downstream.
- [ ] Xác định mỗi proxy là pass-through hay có instrumentation tạo span.
- [ ] Giữ `traceparent` và `tracestate` hợp lệ qua allowlist, rewrite và protocol translation.
- [ ] Nếu gateway tạo span, inject context outbound từ span hiện hành thay vì forward header inbound cũ.
- [ ] Xử lý duplicate/malformed headers bằng thư viện tuân thủ W3C.
- [ ] Đặt trust policy rõ ràng cho context đến từ Internet hoặc miền không tin cậy.
- [ ] Cấu hình sampling tại ingress để không phụ thuộc mù quáng vào sampled flag bên ngoài.
- [ ] Chỉ forward baggage khi có allowlist, giới hạn kích thước và chính sách dữ liệu.
- [ ] Kiểm tra CORS preflight nếu browser client cần gửi header tracing cross-origin.
- [ ] Phân định ownership instrumentation giữa gateway, sidecar và Java agent.
- [ ] Xác minh trace ID và parent ID tại từng hop trước khi kiểm tra backend.

Proxy và gateway là các ranh giới quan trọng của context propagation. Proxy pass-through cần giữ metadata hợp lệ; gateway có instrumentation cần extract, tạo span và inject context mới theo span hiện hành. Ở ingress, chính sách trust và sampling quyết định có tiếp tục context bên ngoài hay bắt đầu trace nội bộ. Khi kiểm tra header tại từng hop và phân định rõ trách nhiệm giữa gateway, mesh và ứng dụng, trace xuyên dịch vụ Java/Spring Boot sẽ ít bị đứt đoạn và phản ánh đúng luồng xử lý hơn.
