# W3C traceparent, tracestate và tính tương thích với hệ thống đang tích hợp

Distributed tracing chỉ phát huy tác dụng khi các dịch vụ có thể nối span của mình vào cùng một trace. Trong một request đi qua gateway, Java service, message broker và các dịch vụ downstream, mỗi thành phần cần truyền và tiếp nhận ngữ cảnh truy vết nhất quán. W3C Trace Context chuẩn hóa cách mang định danh trace và thông tin trạng thái qua các ranh giới này bằng hai HTTP header chính: `traceparent` và `tracestate`.

Jaeger v2 nhận các span đã được instrument và gửi qua OTLP. Nó lưu Trace ID, Span ID, quan hệ cha-con và dữ liệu span để truy vấn. Việc đọc `traceparent` từ request, tạo span con và ghi context vào request kế tiếp thường do OpenTelemetry SDK, Java agent, framework instrumentation hoặc thư viện propagation thực hiện. Vì vậy, khả năng tương thích giữa hệ thống phụ thuộc vào propagator ở từng dịch vụ và cách proxy, gateway, message broker chuyển tiếp metadata.

Bài học giải thích định dạng W3C Trace Context, cách `traceparent` và `tracestate` thay đổi qua từng hop, cách cấu hình propagator trong Java/OpenTelemetry, cùng phương pháp tích hợp với hệ thống dùng B3 hoặc header Jaeger cũ. Bạn cũng sẽ thực hành kiểm tra header và chẩn đoán trace bị tách hoặc mất quan hệ giữa các dịch vụ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của W3C Trace Context trong distributed tracing.
- Đọc và kiểm tra định dạng `traceparent`, Trace ID, Parent ID và trace flags.
- Hiểu cách tạo context con khi một service nhận request rồi gọi service khác.
- Giải thích mục đích và giới hạn của `tracestate`.
- Phân biệt `tracestate` với W3C Baggage.
- Cấu hình W3C propagator trong OpenTelemetry Java agent hoặc SDK.
- Tích hợp hệ thống dùng W3C, B3 hoặc định dạng Jaeger cũ qua chiến lược chuyển đổi phù hợp.
- Kiểm tra propagation qua HTTP, gRPC, proxy và message broker.
- Chẩn đoán trace bị chia nhỏ, header bị mất hoặc context không hợp lệ.

## 1. Trace context giải quyết vấn đề gì?

Một trace biểu diễn hành trình xử lý của một request hoặc workflow. Mỗi service tạo span để mô tả thao tác cục bộ. Muốn Jaeger hiển thị các span thành một trace thống nhất, các service phải biết request hiện tại thuộc trace nào và span hiện tại có quan hệ với span trước đó ra sao.

Ví dụ, một request checkout đi qua các thành phần:

```mermaid
flowchart LR
    A["Client"] --> B["API Gateway"]
    B --> C["Order Service"]
    C --> D["Payment Service"]
    C --> E["Inventory Service"]
    D --> F["Payment Provider"]
```

Nếu gateway tạo một Trace ID nhưng không truyền context cho Order Service, Order Service có thể bắt đầu một trace mới. Jaeger khi đó hiển thị hai trace độc lập thay vì một hành trình. Nếu Order Service truyền đúng context cho Payment và Inventory, các span của chúng có thể được liên kết vào cùng trace.

W3C Trace Context định nghĩa một định dạng trung lập với vendor để truyền thông tin nhận diện trace qua các giao thức dựa trên HTTP. Các thư viện instrumentation có thể đọc context ở đầu vào, đặt nó làm parent cho span mới và inject context mới vào lời gọi tiếp theo.

W3C Trace Context không tự tạo span và không gửi span đến Jaeger. Nó chỉ vận chuyển thông tin liên kết. OpenTelemetry SDK/agent dùng thông tin này để tạo quan hệ span; exporter gửi span đã tạo qua OTLP; Jaeger lưu và truy vấn dữ liệu.

## 2. Cấu trúc header traceparent

Header `traceparent` mang phiên bản định dạng, Trace ID, Parent ID và trace flags. Với phiên bản hiện hành `00`, cấu trúc có dạng:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Cấu trúc tổng quát:

```text
version-trace-id-parent-id-trace-flags
```

| Thành phần | Độ dài với version 00 | Ý nghĩa |
|---|---:|---|
| `version` | 2 ký tự hex | Phiên bản định dạng Trace Context |
| `trace-id` | 32 ký tự hex | Định danh trace 128 bit |
| `parent-id` | 16 ký tự hex | Định danh span cha 64 bit |
| `trace-flags` | 2 ký tự hex | Các cờ điều khiển hoặc gợi ý xử lý trace |

Các dấu gạch ngang phân tách bốn phần. Với version 00, header có 55 ký tự. Hexadecimal được truyền ở dạng chữ thường theo quy tắc chuẩn hóa của W3C.

### Trace ID

Trace ID có độ dài 16 byte, biểu diễn bằng 32 ký tự hex. Nó định danh toàn bộ trace và phải giữ nguyên qua các span thuộc cùng hành trình.

Ví dụ:

```text
4bf92f3577b34da6a3ce929d0e0e4736
```

Trace ID toàn số 0 không hợp lệ. SDK tạo trace mới phải sinh định danh ngẫu nhiên đủ độ dài và tránh giá trị toàn 0. Khi một service tiếp nhận context hợp lệ, nó giữ Trace ID của trace cha và dùng nó cho span con.

### Parent ID

Parent ID có độ dài 8 byte, biểu diễn bằng 16 ký tự hex. Nó là Span ID của operation trước đó trong quan hệ cha-con. Giá trị toàn 0 không hợp lệ.

Khi service B nhận request có `traceparent` từ service A, SDK của B dùng Parent ID trong header làm remote parent. Sau đó B tạo span mới với Span ID riêng. Khi B gọi service C, B inject một `traceparent` mới: Trace ID giữ nguyên, Parent ID được thay bằng Span ID của span đang hoạt động tại B.

Vì thế, không nên sao chép nguyên header `traceparent` của request đến sang request downstream sau khi đã tạo span mới. Instrumentation phải inject context của span hiện tại để trace phản ánh đúng quan hệ cha-con.

### Trace flags

Trace flags là một byte biểu diễn bằng hai ký tự hex. Trong version 00, bit thấp nhất (bit 0) là cờ sampled:

| Giá trị thường gặp | Ý nghĩa của bit sampled |
|---|---|
| `00` | Bit sampled bằng 0 |
| `01` | Bit sampled bằng 1 |

Ví dụ header kết thúc bằng `01` cho biết cờ sampled đang được đặt. Các bit khác được dành cho mục đích mở rộng và không nên tự gán ý nghĩa ngoài quy định của phiên bản Trace Context đang dùng.

Cờ sampled truyền quyết định hoặc gợi ý sampling qua các ranh giới dịch vụ. Nó không phải bằng chứng rằng span đã được export thành công, collector đã nhận span hay storage đã ghi dữ liệu. Một trace có sampled flag vẫn có thể không xuất hiện trong Jaeger nếu exporter lỗi, processor loại dữ liệu hoặc backend không ghi được.

## 3. Quy tắc hợp lệ và xử lý traceparent

Với version 00, một `traceparent` hợp lệ phải có đúng cấu trúc và độ dài. Các trường ID phải là hex hợp lệ, không được toàn số 0. Version `ff` được dành riêng và không hợp lệ. Nếu header sai định dạng, receiver phải bỏ context không hợp lệ thay vì cố đoán ý nghĩa.

Một số tình huống cần chú ý:

- Thiếu header: ứng dụng thường tạo trace mới khi bắt đầu operation được instrument.
- Header sai độ dài hoặc chứa ký tự không phải hex: bỏ context đó và bắt đầu trace mới theo chính sách SDK.
- Trace ID hoặc Parent ID toàn 0: context không hợp lệ.
- Có nhiều header `traceparent` xung đột: không chọn ngẫu nhiên một giá trị; xử lý theo quy tắc W3C và thư viện propagation.
- Version chưa được hỗ trợ: không diễn giải các trường mở rộng theo giả định của version 00.
- Header bị proxy sửa hoặc cắt: kiểm tra giới hạn header và quy tắc forward ở từng hop.

Không nên tự viết parser Trace Context trong ứng dụng nghiệp vụ nếu đã có OpenTelemetry SDK. Parser tự viết dễ bỏ qua trường hợp header lỗi, version mới hoặc quy tắc chuẩn hóa.

### Ví dụ đọc header

Giả sử request đến có:

```http
GET /orders/42 HTTP/1.1
Host: order.internal
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Diễn giải:

- Version: `00`.
- Trace ID: `4bf92f3577b34da6a3ce929d0e0e4736`.
- Remote parent Span ID: `00f067aa0ba902b7`.
- Sampled flag: bit 0 được đặt.

Nếu Order Service tạo span server mới, span đó có Trace ID trên nhưng có Span ID mới. Khi gọi Payment Service, context được inject sẽ mang Span ID mới này làm Parent ID.

## 4. Vòng đời traceparent qua nhiều service

Một request đi qua nhiều service sẽ tạo ra chuỗi context. Mỗi service nhận context của span trước đó, tạo span cục bộ và inject context của span mới vào lời gọi downstream.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Order Service
    participant P as Payment Service
    C->>G: Request
    Note over G: Tạo trace T, span G
    G->>O: traceparent(T, span G)
    Note over O: Tạo span O, parent=G
    O->>P: traceparent(T, span O)
    Note over P: Tạo span P, parent=O
    P-->>O: Response
    O-->>G: Response
    G-->>C: Response
```

Các định danh thay đổi theo từng hop:

| Hop | Trace ID | Parent ID trong header gửi đi |
|---|---|---|
| Gateway → Order | Giữ Trace ID T | Span ID của Gateway |
| Order → Payment | Giữ Trace ID T | Span ID của Order |
| Payment → Provider | Giữ Trace ID T | Span ID của Payment |

Trace ID được giữ nguyên. Parent ID được cập nhật để chỉ span hiện tại đang phát sinh lời gọi tiếp theo. Mỗi service tạo Span ID riêng cho operation của mình.

Nếu một service chỉ forward request mà không instrument, nó có thể chuyển tiếp context hiện có. Nếu service có tạo span, thư viện instrumentation nên inject context đang active để downstream trở thành child của span đó.

### Quan hệ bất đồng bộ

Với message queue, producer inject context vào message metadata hoặc message headers. Consumer extract context từ message trước khi tạo span xử lý. Cách làm này liên kết producer và consumer qua cùng Trace ID.

Với fan-out, một operation có thể phát nhiều message. Các consumer tạo span độc lập theo từng message. Trong một số workflow, quan hệ logic phù hợp với span link hơn là tạo cây cha-con đơn giản, đặc biệt khi một consumer tổng hợp nhiều message từ các trace khác nhau.

Không nên đặt trace context vào phần payload nghiệp vụ nếu broker hỗ trợ metadata/header riêng. Metadata giúp tách thông tin vận chuyển khỏi schema dữ liệu ứng dụng.

## 5. Tracestate: thông tin trạng thái theo vendor

Header `tracestate` bổ sung thông tin trạng thái do các vendor tracing hoặc thành phần trong hệ thống sử dụng. Nó đi cùng `traceparent` nhưng không thay thế Trace ID, Parent ID hay trace flags.

Ví dụ:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: acme=opaquevalue,congo=t61rcWkgMzE
```

Mỗi member có dạng `key=value`. Key định danh vendor hoặc namespace; value là dữ liệu opaque theo quy ước của vendor đó. Một service không hiểu member của vendor khác không nên tự ý diễn giải hoặc sửa giá trị.

Một số quy tắc quan trọng của W3C:

- Tổng độ dài header `tracestate` không vượt quá 512 ký tự.
- Danh sách không có quá 32 member.
- Key trong cùng danh sách phải duy nhất.
- Giá trị được coi là opaque đối với vendor không sở hữu key.
- Khi thêm hoặc cập nhật member, phải tuân theo quy tắc thứ tự và định dạng của W3C.
- Khi header không hợp lệ hoặc vượt giới hạn, implementation xử lý theo quy tắc chuẩn; không nên giữ một phần tùy tiện rồi giả định trạng thái còn nguyên vẹn.

### Vì sao cần giữ tracestate?

Một hệ thống có thể dùng nhiều backend hoặc vendor tracing trong quá trình chuyển đổi. Vendor có thể lưu thông tin sampling, routing hoặc trạng thái nội bộ trong member của mình. Khi request đi qua service không dùng vendor đó, service vẫn nên giữ nguyên các member không thuộc quyền quản lý của nó nếu implementation hỗ trợ và header còn hợp lệ.

Nếu một service xóa toàn bộ `tracestate`, Trace ID vẫn có thể được nối đúng, nhưng thông tin vendor-specific có thể mất. Điều này có thể ảnh hưởng đến sampling hoặc tính tương thích giữa các hệ thống quan sát.

Không nên tự tạo key tùy ý để lưu dữ liệu nghiệp vụ. Tracestate dành cho trạng thái tracing theo quy ước vendor; dữ liệu nghiệp vụ cần dùng thuộc tính span hoặc W3C Baggage với chính sách bảo vệ phù hợp.

## 6. Phân biệt traceparent, tracestate và baggage

Ba khái niệm thường xuất hiện cùng nhau nhưng có mục đích khác nhau:

| Thành phần | Header | Mục đích |
|---|---|---|
| Trace Context | `traceparent` | Định danh trace, parent span và trace flags |
| Vendor state | `tracestate` | Lưu trạng thái opaque theo vendor tracing |
| Baggage | `baggage` | Truyền các cặp key-value tùy chọn qua ranh giới dịch vụ |

Baggage không phải một phần của `traceparent`. Nó cũng không phải nơi lưu Trace ID hoặc quyết định sampling. Baggage có thể mang thông tin tương quan như tenant tier hoặc vùng xử lý, nhưng giá trị sẽ được truyền qua nhiều service và có thể bị ghi log. Không đưa password, token, email, dữ liệu cá nhân hoặc thông tin nhạy cảm vào baggage nếu không có cơ chế kiểm soát rõ ràng.

Tracestate dành cho vendor tracing; baggage dành cho metadata ứng dụng cần truyền xuyên service. Nếu chỉ cần nối span, `traceparent` là thành phần quan trọng nhất.

## 7. Cấu hình W3C propagator trong OpenTelemetry Java

OpenTelemetry Java hỗ trợ W3C Trace Context propagation. Java agent thường dùng W3C Trace Context và W3C Baggage làm propagator mặc định. Có thể chỉ định rõ propagator qua biến môi trường để tránh phụ thuộc vào giá trị mặc định của bản agent.

Ví dụ:

```bash
export OTEL_PROPAGATORS=tracecontext,baggage
export OTEL_SERVICE_NAME=order-service
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector:4317

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar order-service.jar
```

Trong đó:

- `tracecontext` bật W3C Trace Context propagator.
- `baggage` bật W3C Baggage propagator.
- Các biến `OTEL_EXPORTER_OTLP_*` cấu hình đường xuất span đến Jaeger qua OTLP.
- `OTEL_SERVICE_NAME` đặt danh tính service trong resource.

Nếu chỉ muốn truyền Trace Context, có thể cấu hình `OTEL_PROPAGATORS=tracecontext`. Baggage chỉ cần bật khi ứng dụng thực sự sử dụng nó và đã có chính sách kiểm soát dữ liệu.

### Cấu hình trong Java SDK

Khi tự khởi tạo OpenTelemetry SDK, có thể thiết lập W3C propagator rõ ràng. Ví dụ minh họa:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.sdk.OpenTelemetrySdk;

TextMapPropagator propagator = TextMapPropagator.composite(
    W3CTraceContextPropagator.getInstance(),
    W3CBaggagePropagator.getInstance()
);

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setPropagators(ContextPropagators.create(propagator))
    .build();
```

Đây là phần cấu hình propagator; ứng dụng hoàn chỉnh còn cần cấu hình tracer provider, resource, span processor và OTLP exporter. Nếu SDK đã được khởi tạo qua autoconfiguration hoặc framework integration, tránh tạo thêm một OpenTelemetry instance riêng ngoài dự kiến vì có thể khiến instrumentation dùng các instance khác nhau.

### Injection và extraction

TextMapPropagator sử dụng carrier abstraction để đọc hoặc ghi metadata trên request. Với HTTP, carrier thường là tập header. Instrumentation của framework hoặc client library thường tự inject/extract context.

Nếu phải tích hợp thủ công, cần tuân theo vòng đời:

1. Extract context từ request đến.
2. Tạo server span với context đã extract làm parent.
3. Đặt span context vào Context hiện hành trong khi xử lý.
4. Trước khi gọi downstream, inject context hiện hành vào request đi.
5. Kết thúc span khi operation hoàn tất.

Không nên tự đặt header `traceparent` bằng cách nối chuỗi Trace ID và Span ID nếu SDK có thể thực hiện injection. SDK đảm nhiệm việc tạo Span ID, cập nhật flags và giữ định dạng đúng.

## 8. Tương thích với B3 và Jaeger propagation cũ

Không phải hệ thống nào cũng sử dụng W3C Trace Context. Một số hệ thống cũ dùng B3 hoặc định dạng propagation Jaeger truyền thống.

| Định dạng | Header thường gặp | Đặc điểm |
|---|---|---|
| W3C Trace Context | `traceparent`, `tracestate` | Chuẩn trung lập vendor, Trace ID 128 bit |
| B3 single header | `b3` | Gói trace ID, span ID, sampling và parent sampling trong một header |
| B3 multi header | `X-B3-TraceId`, `X-B3-SpanId`, `X-B3-Sampled` | Chia thông tin thành nhiều header |
| Jaeger propagation cũ | `uber-trace-id` | Định dạng riêng của Jaeger đời trước |

Jaeger v2 nhận OTLP span; receiver OTLP không tự động chuyển đổi các HTTP propagation header của request nghiệp vụ. Việc chuyển đổi xảy ra ở ứng dụng, OpenTelemetry SDK/agent, gateway hoặc thư viện propagation đặt tại ranh giới giữa các hệ thống.

### Chiến lược tích hợp hệ thống hỗn hợp

Giả sử API Gateway dùng B3, còn Java service mới dùng W3C. Có thể chọn một trong các cách:

1. **Chuyển đổi tại gateway:** gateway extract B3, tạo hoặc tiếp tục context trong SDK và inject W3C sang downstream.
2. **Cấu hình composite propagator:** chỉ khi SDK và distribution đang dùng có hỗ trợ các propagator cần thiết. Extract có thể nhận nhiều định dạng; inject có thể phát một hoặc nhiều định dạng theo chính sách.
3. **Chuẩn hóa dần ở biên hệ thống:** giữ adapter tại các service legacy, sau đó chuyển dần toàn bộ traffic sang W3C.

Ví dụ cấu hình Java agent dùng W3C và B3 nếu bản agent đã đóng gói B3 propagator tương ứng:

```bash
OTEL_PROPAGATORS=tracecontext,baggage,b3
```

Giá trị propagator được hỗ trợ phụ thuộc phiên bản và distribution. Hãy kiểm tra tài liệu của agent/SDK trước khi bật `b3` hoặc `b3multi`. Không giả định một giá trị propagator có sẵn chỉ vì nó tồn tại trong một bản OpenTelemetry Collector hoặc thư viện khác.

### Tránh tạo hai trace độc lập

Lỗi phổ biến trong hệ thống hỗn hợp là gateway nhận B3 nhưng service downstream chỉ đọc W3C. Nếu gateway không chuyển đổi hoặc inject W3C, downstream sẽ bắt đầu trace mới. Mỗi hệ thống vẫn có trace riêng và cả hai có thể xuất đến cùng Jaeger, nhưng không thể nối thành một trace duy nhất.

Khi migration, hãy kiểm tra cả chiều extract và inject ở mỗi ranh giới. Nếu service nhận được B3 nhưng chỉ phát W3C, downstream phải hỗ trợ W3C. Nếu một service phát cả B3 và W3C, cần bảo đảm hai định dạng mang cùng Trace ID và Span ID; nếu không, kết quả có thể bị phân nhánh hoặc chọn sai parent.

## 9. Kiểm tra propagation bằng HTTP

Có thể kiểm tra ứng dụng đã instrument bằng cách gửi request có sẵn W3C header. Ví dụ:

```bash
curl -v http://localhost:8080/orders/42 \
  -H "traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01" \
  -H "tracestate: acme=opaquevalue"
```

Ứng dụng cần có instrumentation đọc W3C context. Khi nhận header hợp lệ, server span thường tiếp tục Trace ID được gửi vào. Nếu endpoint gọi downstream, client instrumentation sẽ inject context mới chứa Span ID của server span.

Trong PowerShell:

```powershell
$headers = @{
    traceparent = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
    tracestate = "acme=opaquevalue"
}
Invoke-WebRequest -Uri "http://localhost:8080/orders/42" -Headers $headers
```

Sau khi request hoàn tất, mở Jaeger UI và tìm Trace ID:

```text
4bf92f3577b34da6a3ce929d0e0e4736
```

Nếu service đã được instrument và sampler cho phép ghi trace, trace có thể xuất hiện trong Jaeger. Nếu không xuất hiện, kiểm tra exporter OTLP, receiver, sampling và pipeline storage; riêng việc request được trả HTTP 200 không chứng minh trace đã được lưu.

### Kiểm tra header ở từng hop

Để xác định service nào làm mất context, ghi log tạm thời tại gateway và các service ở môi trường thử nghiệm:

- Header `traceparent` nhận vào.
- Trace ID và Span ID của span hiện tại.
- Header `traceparent` gửi ra downstream.
- Kết quả extract/inject và lỗi parsing nếu có.

Không ghi toàn bộ baggage hoặc tracestate vào log production nếu có thể chứa dữ liệu nội bộ. Với trace ID, có thể dùng trường log có cấu trúc để liên kết log và trace mà không làm lộ dữ liệu request.

## 10. Tương thích qua HTTP, gRPC, proxy và message broker

### HTTP

HTTP header names không phân biệt chữ hoa/chữ thường. Proxy và gateway phải giữ lại hoặc chuyển tiếp `traceparent` và `tracestate` nếu chính sách tracing yêu cầu. Cần kiểm tra:

- Middleware có extract context trước khi tạo server span hay không.
- HTTP client instrumentation có inject context trước khi gửi request hay không.
- Proxy có allowlist hoặc strip header tùy chỉnh không.
- CORS có cho phép các header cần thiết trong browser request không.
- Giới hạn tổng kích thước header có làm mất `tracestate` hoặc baggage không.

### gRPC

gRPC mang metadata qua HTTP/2. Propagator phải inject và extract các giá trị trace context trong metadata theo quy tắc của gRPC và thư viện OpenTelemetry tương ứng. Kiểm tra interceptor của client/server và cấu hình proxy có giữ metadata. Không tự thêm tiền tố `grpc-` vào tên metadata trace context.

### Message broker

Với Kafka, RabbitMQ hoặc broker tương tự, context được truyền qua message headers hoặc metadata. Producer inject context trước khi publish; consumer extract context trước khi tạo span xử lý.

Với batch consumer xử lý nhiều message thuộc nhiều trace, một span consumer có thể cần links đến các context nguồn thay vì chọn một parent duy nhất. Thiết kế này giúp biểu diễn quan hệ nhiều nguồn chính xác hơn.

### Proxy và service mesh

Service mesh có thể tạo span riêng, inject context hoặc điều chỉnh sampling. Nếu cả proxy và ứng dụng đều instrument, cần hiểu quan hệ span và tránh tạo các span trùng lặp không cần thiết. Kiểm tra cấu hình propagation của mesh để bảo đảm W3C header không bị ghi đè hoặc loại bỏ.

## 11. Bảo mật và ranh giới tin cậy

Trace context là metadata điều khiển liên kết telemetry, không phải thông tin xác thực. Không dùng Trace ID, Parent ID, trace flags hoặc tracestate để cấp quyền truy cập.

Một request bên ngoài có thể tự gửi `traceparent`. Hệ thống cần xem context inbound là dữ liệu không đáng tin cậy và áp dụng chính sách phù hợp ở ranh giới tin cậy:

- Không dùng trace context làm bằng chứng người gửi đã được xác thực.
- Không để trace flags từ bên ngoài ép hệ thống lưu toàn bộ trace nếu sampling policy không cho phép.
- Kiểm tra giới hạn độ dài header để tránh header quá lớn.
- Không đưa dữ liệu nhạy cảm vào tracestate hoặc baggage.
- Cân nhắc bắt đầu trace mới tại ranh giới public nếu chính sách bảo mật hoặc cô lập tenant yêu cầu.
- Giữ khả năng liên kết nội bộ bằng correlation ID hoặc cơ chế liên kết an toàn nếu context bên ngoài bị loại bỏ.

Việc tiếp tục Trace ID từ request bên ngoài giúp theo dõi hành trình xuyên ranh giới, nhưng cũng có thể cho phép bên gửi tạo các trace ID tùy ý. Hãy cân bằng nhu cầu tương quan với chính sách tin cậy và sampling.

## 12. Chẩn đoán trace bị tách hoặc mất quan hệ

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Mỗi service có Trace ID khác nhau | Một hop không extract hoặc không inject context | So sánh header vào/ra ở từng service |
| Có Trace ID nhưng span không có parent mong đợi | Parent ID không được dùng hoặc instrumentation tạo root span mới | Kiểm tra active Context và server/client instrumentation |
| Trace bị tách sau gateway | Gateway strip header hoặc chuyển đổi B3/W3C không đầy đủ | Kiểm tra propagation policy và adapter tại gateway |
| `tracestate` biến mất | Middleware loại bỏ header, header vượt giới hạn hoặc implementation không giữ state | So sánh state ở hai phía và đọc log parser |
| Java không nhận context | `OTEL_PROPAGATORS` sai hoặc agent không instrument framework | Kiểm tra cấu hình agent, phiên bản và header nhận vào |
| gRPC tạo trace mới | Metadata không được inject/extract hoặc interceptor thiếu | Kiểm tra client/server instrumentation và proxy |
| Consumer không nối với producer | Message header không được ghi hoặc extract | Kiểm tra producer inject và consumer extraction |
| Trace có nhưng không được lưu | Sampling, exporter hoặc collector pipeline loại dữ liệu | Kiểm tra sampled flag, SDK sampler, receiver và exporter metrics |
| Hai trace chồng lặp sau migration | Composite propagator hoặc adapter phát hai định dạng không nhất quán | Đối chiếu Trace ID/Span ID giữa B3 và W3C |

### Quy trình điều tra

**Bước 1 — Ghi nhận một request kiểm thử.** Chọn endpoint có thể gọi lặp lại, ghi thời điểm và Trace ID đầu vào. Dùng cùng một request để so sánh giữa các service.

**Bước 2 — Xác minh header tại gateway.** Kiểm tra `traceparent` có đúng định dạng và được giữ qua middleware/proxy hay không. Nếu hệ thống dùng B3, xác định adapter nào chịu trách nhiệm chuyển đổi.

**Bước 3 — Kiểm tra extraction ở service nhận.** Xác nhận OpenTelemetry propagator đang bật W3C Trace Context và server instrumentation sử dụng context được extract làm parent.

**Bước 4 — Kiểm tra injection ở client.** Xác nhận outbound request mang Trace ID đang hoạt động và Parent ID bằng Span ID của operation hiện tại.

**Bước 5 — Kiểm tra đường bất đồng bộ.** Nếu request đi qua queue, xác nhận producer ghi context vào message metadata và consumer extract trước khi tạo span.

**Bước 6 — Kiểm tra Jaeger.** Tìm theo Trace ID, đối chiếu service và timeline. Nếu context đúng nhưng trace thiếu span, điều tra sampling, exporter, receiver và storage.

**Bước 7 — Kiểm tra tính tương thích.** Đối chiếu phiên bản agent/SDK, danh sách propagator, proxy và service mesh. Thay đổi từng ranh giới một để tìm điểm làm mất context.

## 13. Checklist tương thích trước khi tích hợp

- [ ] Các service thống nhất W3C Trace Context hoặc có adapter chuyển đổi ở ranh giới.
- [ ] `traceparent` được extract trước khi tạo server span.
- [ ] Outbound client inject context của span đang hoạt động.
- [ ] Trace ID giữ nguyên trong cùng hành trình.
- [ ] Parent ID thay đổi theo Span ID của từng hop.
- [ ] Header lỗi hoặc ID toàn 0 được xử lý như context không hợp lệ.
- [ ] `tracestate` được giữ và cập nhật theo quy tắc W3C.
- [ ] Baggage không bị nhầm với tracestate và không chứa dữ liệu nhạy cảm.
- [ ] Java agent/SDK bật đúng propagator.
- [ ] B3 hoặc Jaeger legacy headers được hỗ trợ có chủ đích trong giai đoạn migration.
- [ ] HTTP proxy, gRPC metadata và message broker giữ context.
- [ ] Sampling policy không bị điều khiển tùy tiện từ request không tin cậy.
- [ ] Trace kiểm thử được tìm thấy trong Jaeger với quan hệ span mong đợi.
- [ ] Log và metric có thể giúp xác định hop đầu tiên làm đứt context.

## Kết luận

W3C Trace Context tạo ra quy ước chung để truyền Trace ID, parent span và trace flags qua các dịch vụ. `traceparent` giữ liên kết cốt lõi của trace; `tracestate` mang thông tin opaque theo vendor; baggage phục vụ metadata ứng dụng với chính sách riêng. Để các span xuất hiện thành một trace thống nhất trong Jaeger, từng service phải extract context đầu vào và inject context của span hiện tại ra downstream. Trong hệ thống hỗn hợp B3, Jaeger legacy và W3C, cần có propagator hoặc adapter được cấu hình rõ ràng tại từng ranh giới.

## Tài liệu tham khảo

- [W3C Trace Context — Recommendation](https://www.w3.org/TR/trace-context/)
- [W3C Baggage — Recommendation](https://www.w3.org/TR/baggage/)
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry Java — Propagators](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Java — Agent Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [Jaeger v2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
