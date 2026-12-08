# Truyền ngữ cảnh qua HTTP client, server và proxy trung gian

## Mục tiêu

Một trace chỉ mô tả được hành trình qua nhiều service khi các thành phần truyền đúng trace context qua ranh giới mạng. Trong HTTP, client gửi request mang ngữ cảnh truy vết; server trích xuất ngữ cảnh đó để tạo span nhận request; nếu server gọi tiếp một service khác, HTTP client instrumentation inject context mới vào request kế tiếp. Proxy hoặc API gateway nằm giữa các service cũng ảnh hưởng tới đường đi của những header này.

Jaeger v2 nhận và lưu span qua OTLP, sau đó cung cấp khả năng tìm kiếm và phân tích trace. Jaeger không tự chèn Trace ID vào HTTP request và cũng không tự sửa header qua proxy. Việc truyền context diễn ra trong ứng dụng, OpenTelemetry instrumentation, Micrometer Tracing hoặc proxy có tích hợp tracing.

Sau bài học, bạn có thể:

- Giải thích cách `traceparent`, `tracestate` và `baggage` được truyền qua HTTP.
- Phân biệt thao tác extract context ở server với inject context ở client.
- Cấu hình Spring Boot/Micrometer hoặc OpenTelemetry Java để propagation tự động.
- Kiểm tra proxy, gateway và load balancer có giữ hoặc cập nhật đúng trace headers.
- Nhận diện trace bị đứt, tạo root span ngoài ý muốn hoặc có span trùng.
- Thiết kế propagation an toàn qua ranh giới tin cậy và xử lý retry.

## Luồng context qua một request HTTP

Giả sử trình duyệt gọi `checkout-service`, service này gọi `inventory-service` qua một reverse proxy. Context được truyền theo các bước:

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant C as checkout-service
    participant P as Reverse proxy
    participant I as inventory-service
    U->>C: Request + traceparent
    Note over C: Extract context, tạo server span
    C->>P: Request + traceparent của client span
    Note over P: Chuyển tiếp header hoặc tạo span nếu có tracing
    P->>I: Request + trace context
    Note over I: Extract context, tạo server span
    I-->>P: HTTP response
    P-->>C: HTTP response
    C-->>U: HTTP response
```

Khi `checkout-service` nhận request, instrumentation của HTTP server đọc context từ header và tạo server span. Khi service gọi `inventory-service`, HTTP client instrumentation tạo client span con, inject context của client span vào request đi. Service đích extract context và tạo server span con tiếp theo. Các span có cùng Trace ID và quan hệ parent-child phù hợp nên Jaeger có thể hiển thị thành một trace liên tục.

Nếu reverse proxy chỉ chuyển tiếp HTTP mà không instrument tracing, nó thường không tạo span mới. Proxy cần chuyển tiếp các header propagation nguyên vẹn để backend extract được context. Nếu proxy có tracing instrumentation, nó có thể tạo server span cho request vào và client span cho request đi; lúc đó nó phải inject context của client span đi tới upstream.

## W3C Trace Context: các header cốt lõi

W3C Trace Context là định dạng propagation phổ biến trong OpenTelemetry. Hai header chính là `traceparent` và `tracestate`.

### `traceparent`

`traceparent` mang thông tin định danh và trạng thái sampling tối thiểu. Dạng version `00` có cấu trúc:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
│  │                                │                └─ trace-flags
│  │                                └────────────────── parent-id
│  └─────────────────────────────────────────────────── trace-id
└────────────────────────────────────────────────────── version
```

| Trường | Kích thước ở version `00` | Ý nghĩa |
|---|---:|---|
| Version | 2 ký tự hex | Phiên bản định dạng header |
| Trace ID | 32 ký tự hex | Định danh trace gồm 16 byte, không được toàn số 0 |
| Parent ID | 16 ký tự hex | Span ID của operation phát request, gồm 8 byte, không được toàn số 0 |
| Trace flags | 2 ký tự hex | Các cờ như sampled ở bit thấp nhất |

Ví dụ `01` ở trường flags cho biết bit sampled được đặt. Đây là gợi ý propagation về quyết định sampling của trace, không phải cam kết Jaeger đã lưu trace. Collector, sampler phía sau, lỗi export hoặc storage vẫn có thể khiến trace không xuất hiện.

Mỗi service khi tạo outbound request cần gửi `traceparent` đại diện cho span hiện tại ở phía gửi. Vì vậy, parent ID ở request downstream thường là Span ID của client span vừa được tạo, không phải luôn là Span ID của server span đầu tiên.

### `tracestate`

`tracestate` mang thông tin bổ sung dành cho vendor hoặc hệ thống tracing tương thích. Nó đi cùng `traceparent` để giữ metadata của các hệ thống tham gia trace propagation. Ứng dụng và proxy nên giữ lại các entry hợp lệ mà mình không sở hữu, đồng thời tuân thủ giới hạn và quy tắc định dạng của W3C.

Không dùng `tracestate` như nơi chứa dữ liệu nghiệp vụ tùy ý, token, thông tin người dùng hoặc payload lớn. Đây là metadata propagation có giới hạn kích thước và có thể đi qua nhiều service.

### `baggage`

OpenTelemetry định nghĩa W3C Baggage để truyền các cặp key-value tùy chọn qua context. Ví dụ:

```http
baggage: tenant-tier=gold,region=ap-southeast-1
```

Baggage khác `traceparent`: nó không định danh trace hoặc span, mà mang metadata cần truyền xuyên các service. SDK có thể đọc baggage và ghi một số giá trị vào span attributes theo cấu hình instrumentation. Việc baggage được gửi đi không có nghĩa Jaeger tự động hiển thị mọi giá trị đó; cần kiểm tra instrumentation và chính sách ghi attributes.

Chỉ đưa dữ liệu tối thiểu cần thiết vào baggage. Không truyền mật khẩu, access token, session ID, email, thông tin cá nhân hoặc dữ liệu nhạy cảm. Baggage có thể được gửi tới nhiều service và hệ thống bên ngoài ranh giới tin cậy ban đầu. Cần giới hạn số entry, độ dài key/value và tổng kích thước header.

## Extract context ở HTTP server

HTTP server instrumentation thực hiện hai việc chính:

1. Đọc các header propagation từ request đến.
2. Dùng context được extract làm parent remote cho server span mới.

Với W3C Trace Context, server đọc `traceparent` và `tracestate`. Nếu baggage propagation được bật, nó cũng đọc header `baggage`. Server không nên tự phân tích chuỗi header bằng cách cắt chuỗi hoặc regex; hãy dùng propagator của OpenTelemetry vì nó xử lý định dạng, version, giá trị không hợp lệ và các quy tắc chuẩn.

Trong Spring Boot, Micrometer Tracing/OpenTelemetry auto-configuration thường tích hợp với servlet hoặc reactive web instrumentation. Khi request tới, server span được tạo và đặt trong current context trong thời gian xử lý request. Các operation con được tạo trong thời gian này có thể dùng current context làm parent.

Nếu ứng dụng tự xây dựng OpenTelemetry SDK, cần cấu hình `ContextPropagators` phù hợp, ví dụ composite W3C Trace Context và W3C Baggage propagator. Nếu propagator bị thiếu hoặc cấu hình không đồng nhất, request vẫn chạy bình thường nhưng trace ở service đích có thể bắt đầu bằng một Trace ID mới.

### Khi header không hợp lệ hoặc bị thiếu

Nếu request không có `traceparent`, server thường tạo một root trace mới theo sampler của nó. Nếu header không hợp lệ, propagator không nên tin và dùng định danh sai; server sẽ xử lý như không có remote parent hợp lệ và tạo context mới theo hành vi SDK. Hành vi cụ thể với version tương lai hoặc header mở rộng tuân theo phiên bản W3C và implementation đang dùng.

Không nên tự sửa một header lỗi bằng cách đoán Trace ID hoặc Parent ID. Ghi log chẩn đoán ở mức phù hợp, loại bỏ header không hợp lệ và để SDK tạo context mới.

## Inject context ở HTTP client

HTTP client instrumentation lấy current context, tạo client span và inject context của span đó vào outbound request. Với W3C, request sẽ có `traceparent`; `tracestate` và `baggage` được truyền nếu có trong context và propagator hỗ trợ.

Trong Spring Boot, dùng các builder được auto-configure để giữ instrumentation:

```java
@Service
public class InventoryClient {

    private final RestClient client;

    public InventoryClient(RestClient.Builder builder) {
        this.client = builder
                .baseUrl("http://inventory-service")
                .build();
    }

    public InventoryItem find(String sku) {
        return client.get()
                .uri("/items/{sku}", sku)
                .retrieve()
                .body(InventoryItem.class);
    }
}
```

Builder do Spring quản lý có thể gắn Observation và tracing instrumentation. Nếu tự tạo `RestClient` bằng builder không được cấu hình hoặc dùng HTTP client không được instrument, outbound request có thể thiếu client span và propagation headers. Khi đó, cần thêm instrumentation tương ứng hoặc cấu hình builder theo hướng dẫn framework.

Với Java dùng OpenTelemetry API trực tiếp, nguyên tắc tương tự: tạo span trong context hiện tại, đặt context đó làm current trong lúc gửi request và dùng `TextMapPropagator.inject` với carrier của HTTP client. Không hard-code Trace ID/Span ID vào header vì mỗi request cần context riêng và SDK phải quản lý parent relationship.

## Proxy và API gateway ở giữa đường

Proxy có thể hoạt động theo hai cách khác nhau.

### Proxy chỉ chuyển tiếp request

Một reverse proxy không instrument tracing không cần tạo span. Nó cần chuyển tiếp các header propagation mà client gửi, đặc biệt `traceparent`, `tracestate` và `baggage`, tới upstream. Cần kiểm tra cấu hình header allowlist, denylist, header normalization và middleware bảo mật vì một số gateway chỉ cho phép một tập header đã khai báo.

Ví dụ Nginx cơ bản chuyển tiếp request headers mặc định:

```nginx
location / {
    proxy_pass http://application_backend;
    proxy_pass_request_headers on;
    proxy_set_header Host $host;
}
```

`proxy_pass_request_headers` mặc định là `on`; ví dụ nhấn mạnh rằng proxy không được tắt việc chuyển tiếp request headers nếu muốn upstream nhận các header propagation. Nếu cấu hình header allowlist riêng, thêm rõ `traceparent`, `tracestate` và `baggage` theo chính sách. Kiểm tra các rule rewrite hoặc xóa header ở cả ingress và egress.

### Proxy có tracing instrumentation

Một proxy hoặc gateway được instrument sẽ extract context của request đến và tạo span server hoặc span tương đương. Khi proxy gọi upstream, nó tạo outbound client span và inject context của span đó. Backend khi extract sẽ có quan hệ với span proxy, nhờ vậy trace thể hiện cả thời gian xử lý tại gateway và lời gọi upstream.

Trong trường hợp này, proxy không nên chỉ sao chép `traceparent` cũ từ request vào outbound request sau khi đã tạo client span. Nếu giữ nguyên parent ID cũ, span upstream có thể bị gắn trực tiếp dưới operation trước proxy và bỏ qua span client của proxy. Instrumentation phải inject context mới tương ứng với outbound span.

### Kiểm tra header bị thay đổi ở proxy

Khi trace đứt tại gateway, kiểm tra theo thứ tự:

1. Header `traceparent` có tới proxy từ client không?
2. Proxy có xóa, thay thế hoặc tạo lại header không?
3. Nếu proxy instrument, nó có tạo span và inject context outbound không?
4. Header có tới upstream sau khi qua middleware xác thực, rewrite và routing không?
5. Upstream có extract được context và tạo server span trong cùng Trace ID không?

Không log toàn bộ baggage hoặc header nhạy cảm ở production. Khi cần chẩn đoán, log Trace ID/Span ID đã được kiểm soát hoặc chỉ một phần metadata không nhạy cảm, tuân thủ chính sách dữ liệu của hệ thống.

## Ranh giới tin cậy và bảo mật context

Trace headers là dữ liệu do client gửi và có thể bị giả mạo. Một service công khai không nên mặc định tin mọi `traceparent`, `tracestate` hoặc baggage từ Internet. Kẻ gửi có thể cố gắng gắn request vào trace giả, thao túng cờ sampled hoặc đưa metadata lớn nhằm tiêu tốn tài nguyên.

Một số nguyên tắc:

- Xác định ranh giới tin cậy: gateway công khai có thể loại bỏ hoặc thay thế context đến từ nguồn không tin cậy trước khi tạo context nội bộ.
- Nếu cần giữ liên hệ với trace bên ngoài, cân nhắc tạo trace nội bộ mới và dùng span link để tham chiếu context bên ngoài thay vì kế thừa mù quáng.
- Giới hạn kích thước và số lượng baggage entry; chỉ allowlist các key được phép truyền.
- Không dùng baggage làm cơ chế phân quyền, xác thực tenant hoặc truyền secret.
- Không cho phép client tùy ý điều khiển sampling policy của hệ thống chỉ bằng trace flags.
- Bảo đảm proxy không ghi header nhạy cảm vào access log hoặc error log.
- Dùng TLS giữa client, proxy và service khi dữ liệu truyền qua mạng không tin cậy.

Sampling flag trong `traceparent` là một phần của propagation protocol, không phải bằng chứng rằng request đáng tin hoặc bắt buộc phải lưu. Sampler ở mỗi hệ thống vẫn cần tuân thủ chính sách vận hành của tổ chức.

## Retry, redirect và nhiều lần gọi upstream

Một HTTP request có thể tạo nhiều outbound attempts do retry, redirect hoặc failover. Mỗi attempt là một lần thực thi mạng riêng và có thể cần một client span riêng để phản ánh latency, status và lỗi của từng lần gọi. Instrumentation của HTTP client thường quản lý vòng đời span theo từng request/attempt; hãy xác minh behavior của thư viện đang dùng.

Khi proxy retry upstream, nếu proxy có tracing instrumentation, mỗi attempt nên được biểu diễn rõ ràng trong trace. Context của attempt cần được inject theo span client tương ứng. Nếu proxy chỉ forward headers và không tạo span, nó có thể chuyển cùng context theo chính sách của implementation; trace khi đó không thể hiện chi tiết từng attempt ở proxy.

Redirect sang một origin khác cần đánh giá chính sách header. Không tự động gửi baggage hoặc metadata nhạy cảm tới một domain không cùng ranh giới tin cậy. HTTP client và proxy nên tuân theo chính sách bảo mật header khi đổi origin.

## Kiểm chứng propagation bằng một ví dụ HTTP

Một request có thể mang các header minh họa:

```http
GET /orders/123 HTTP/1.1
Host: checkout.example.internal
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor-a=value1
baggage: tenant-tier=gold,region=ap-southeast-1
```

Đây là dữ liệu minh họa hợp lệ về hình dạng, không phải giá trị cần hard-code vào ứng dụng. Khi `checkout-service` nhận request, nó tạo server span với Trace ID được extract và Span ID mới. Khi gọi `inventory-service`, nó tạo client span mới và inject `traceparent` có cùng Trace ID nhưng parent ID mới. `inventory-service` tạo server span con của client span đó.

Để kiểm chứng trong môi trường local:

1. Khởi chạy Jaeger v2 với OTLP receiver và Query UI.
2. Instrument `checkout-service` và `inventory-service` bằng Micrometer Tracing/OpenTelemetry.
3. Đặt propagation format W3C ở hai service.
4. Gửi request qua reverse proxy tới checkout.
5. Dùng công cụ kiểm thử hoặc log có kiểm soát để xác nhận proxy chuyển tiếp header propagation.
6. Tìm trace của `checkout-service` trong Jaeger.
7. Kiểm tra span server ở checkout, span client gọi inventory và span server ở inventory có chung Trace ID, đúng parent relationship.
8. Thử xóa `traceparent` ở proxy trong môi trường local và quan sát upstream bắt đầu một trace mới.
9. Khôi phục forwarding rồi xác nhận trace liền mạch trở lại.

Không chỉ so sánh Trace ID. Hãy kiểm tra Parent Span ID và Span ID của từng operation để chắc chắn quan hệ cha con phản ánh đúng luồng gọi.

## Chẩn đoán lỗi trace bị đứt

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Mỗi service có Trace ID khác nhau | Server không extract context hoặc client không inject | Kiểm tra `traceparent`, propagator và client/server instrumentation |
| Trace có frontend nhưng thiếu service downstream | Proxy xóa header, outbound client không instrument hoặc request đi qua client khác | Kiểm tra header ở hai phía proxy và cấu hình HTTP client |
| Downstream span là root span | `traceparent` bị thiếu/không hợp lệ hoặc context không được kích hoạt | Kiểm tra header đến và current context trước khi tạo span |
| Downstream span có parent sai | Proxy forward `traceparent` cũ sau khi đã tạo span riêng | Để instrumentation inject context của outbound client span |
| Có span trùng cho một HTTP request | Java agent và framework instrumentation cùng tạo span | Kiểm tra các cơ chế auto-instrumentation và tracer provider |
| Trace ID liên tục nhưng thiếu span proxy | Proxy chỉ forward header và không có tracing instrumentation | Đây có thể là hành vi mong đợi; instrument proxy nếu cần quan sát nó |
| Baggage biến mất | Propagator không bật, proxy lọc header hoặc middleware loại bỏ | Kiểm tra baggage propagator và allowlist header |
| Baggage hoặc trace headers quá lớn | Nhiều key/value hoặc header bị nhân bản | Giới hạn entry, kích thước và loại bỏ metadata không cần thiết |
| Trace ngoài không đáng tin được kế thừa | Gateway tin context từ client công khai | Thiết kế trust boundary và chính sách tạo root/link tại gateway |

Quy trình khoanh vùng:

1. Lấy một request cụ thể và ghi Trace ID ở client, proxy và service đích.
2. Kiểm tra `traceparent` ngay trước và sau từng proxy boundary.
3. Xác định component nào tạo span mới và component nào chỉ forward header.
4. Kiểm tra propagator được cấu hình ở cả client và server.
5. Kiểm tra thư viện HTTP client có được instrument và dùng current context không.
6. Kiểm tra proxy header policy, retry, redirect và middleware xác thực.
7. Tìm trace trong Jaeger theo đúng Trace ID, sau đó so sánh Span ID và Parent Span ID.

Nếu OTLP receiver không nhận span, cần kiểm tra đường export riêng; propagation có thể đúng nhưng dữ liệu không tới Jaeger vì exporter, network, sampling hoặc storage lỗi.

## Checklist triển khai

- [ ] Client và server thống nhất W3C Trace Context hoặc propagation format đã chọn.
- [ ] HTTP server extract context trước khi tạo server span.
- [ ] HTTP client tạo client span và inject context của span đó.
- [ ] Proxy không instrument giữ nguyên các header propagation cần thiết.
- [ ] Proxy có instrumentation inject context outbound mới thay vì sao chép parent cũ.
- [ ] Header `traceparent`, `tracestate` và `baggage` được xử lý theo allowlist và giới hạn kích thước.
- [ ] Redirect và retry không làm lộ baggage sang origin ngoài ranh giới tin cậy.
- [ ] Gateway có chính sách đối với trace context do client không tin cậy cung cấp.
- [ ] Không dùng baggage hoặc trace flags cho xác thực và phân quyền.
- [ ] Trace được xác minh trong Jaeger bằng Trace ID, Span ID và Parent Span ID.
- [ ] Log và proxy access log không làm lộ dữ liệu nhạy cảm trong headers.

## Nguyên tắc ghi nhớ

HTTP server extract context từ request đến; HTTP client inject context của outbound span; proxy không instrument phải chuyển tiếp propagation headers; proxy có tracing phải inject context mới cho lời gọi upstream. `traceparent` liên kết trace và span, `tracestate` giữ metadata vendor, còn `baggage` truyền metadata tùy chọn. Hãy kiểm tra cả header và quan hệ Span ID/Parent Span ID, đồng thời đặt ranh giới tin cậy rõ ràng trước khi kế thừa context từ client bên ngoài.

## Tài liệu tham khảo

- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — định dạng `traceparent`, `tracestate` và quy tắc propagation.
- [W3C Baggage](https://www.w3.org/TR/baggage/) — định dạng và giới hạn baggage propagation.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — inject/extract context qua service boundary.
- [OpenTelemetry Propagators Specification](https://opentelemetry.io/docs/specs/otel/context/api-propagators/) — TextMapPropagator, composite propagator và API propagation.
- [Spring Boot Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — Micrometer Tracing, propagation và HTTP client instrumentation.
- [Jaeger v2 Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/) — nhận trace qua OTLP và truy vấn trong Jaeger.
