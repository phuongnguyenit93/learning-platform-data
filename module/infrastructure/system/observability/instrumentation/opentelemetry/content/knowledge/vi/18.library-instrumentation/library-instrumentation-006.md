# Đo HTTP, RPC và ranh giới gọi dịch vụ

Một dịch vụ Spring Boot có thể nhận HTTP request, gọi một thư viện client nội bộ, gửi gRPC tới service khác rồi chờ kết quả. Nếu chỉ đo controller, trace cho biết request mất bao lâu nhưng không chỉ ra thời gian nằm ở lời gọi dịch vụ nào. Nếu mỗi lớp wrapper đều tự tạo span cho cùng một network call, trace lại có nhiều span trùng và khó đọc.

Instrumentation ở cấp thư viện cần đặt span tại ranh giới có ý nghĩa: khi một thành phần nhận request từ bên ngoài, khi nó gửi request tới dependency, hoặc khi nó thực hiện một RPC. HTTP và RPC có thể khác giao thức, nhưng cùng cần xác định client/server boundary, truyền context, ghi status và kết thúc span theo vòng đời của thao tác.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, các ứng dụng Java/Spring Boot dùng instrumentation tự động khi thư viện đã được hỗ trợ và bổ sung instrumentation cho wrapper hoặc RPC client riêng khi cần. Mục tiêu là giữ trace liên tục xuyên dịch vụ, đo đúng thời gian gọi và tránh ghi trùng cùng một thao tác.

## 1. Ranh giới gọi dịch vụ là gì?

Ranh giới gọi dịch vụ là điểm một thành phần gửi yêu cầu tới một thành phần khác qua một giao thức hoặc API có vòng đời độc lập. Một ranh giới thường có hai phía:

- **Client side:** tạo yêu cầu, gửi metadata, chờ phản hồi và xử lý lỗi transport/protocol.
- **Server side:** nhận yêu cầu, extract context, xử lý và trả kết quả.

Với HTTP, hai phía thường là HTTP client và HTTP server. Với RPC, hai phía có thể là gRPC stub và gRPC server implementation. Với thư viện nội bộ, ranh giới có thể nằm ở wrapper bao quanh một remote call.

```mermaid
sequenceDiagram
    participant H as HTTP ingress
    participant A as orders-api
    participant C as gRPC client library
    participant B as inventory-api
    H->>A: HTTP request
    Note over A: SERVER span
    A->>C: reserveStock()
    Note over C: INTERNAL hoặc CLIENT span theo boundary
    C->>B: gRPC ReserveStock
    Note over B: SERVER span
    B-->>C: gRPC response
    C-->>A: Result
    A-->>H: HTTP response
```

Trong trace, span phía client thường là parent của span phía server ở dịch vụ nhận. Trace ID được giữ xuyên suốt; mỗi thao tác có span ID riêng. Nếu có span nghiệp vụ nằm giữa HTTP ingress và RPC client, RPC client span là child của span nghiệp vụ đó.

## 2. Chọn đúng nơi tạo span

Đặt span ở ranh giới có thể trả lời một câu hỏi vận hành cụ thể:

| Ranh giới | Span kind thường dùng | Câu hỏi được trả lời |
|---|---|---|
| HTTP server nhận request | `SERVER` | Request vào service mất bao lâu và kết thúc thế nào? |
| HTTP client gửi request | `CLIENT` | Dependency HTTP nào chậm hoặc lỗi? |
| RPC server nhận method call | `SERVER` | Method RPC phía server xử lý ra sao? |
| RPC client gọi method | `CLIENT` | Lời gọi RPC tới service/method nào mất bao lâu? |
| Công việc nghiệp vụ bên trong service | `INTERNAL` | Bước nghiệp vụ nào tiêu tốn thời gian? |
| Wrapper chỉ chuyển tiếp một call đã instrument | Thường không cần span mới | Tránh tạo span trùng cho cùng network operation |

Không tạo span mới cho mọi method Java. Một span nên đại diện cho một đơn vị công việc có thời gian bắt đầu/kết thúc và có giá trị khi điều tra. Các helper thuần túy, getter, mapper hoặc hàm nội bộ quá nhỏ thường không cần span riêng.

## 3. Ưu tiên instrumentation tự động khi thư viện đã được hỗ trợ

OpenTelemetry Java Agent có thể instrument các HTTP client, server framework, gRPC và một số thư viện RPC phổ biến. Agent thường đảm nhiệm việc tạo span, inject/extract context và ghi các thuộc tính giao thức.

Trước khi thêm interceptor hoặc wrapper thủ công:

1. Xác định thư viện và phiên bản thực tế đang chạy.
2. Kiểm tra bản Java Agent có instrumentation tương ứng không.
3. Gửi một request thử và xem trace có client/server span chưa.
4. Kiểm tra span kind, parent, status, peer và method.
5. Chỉ bổ sung phần còn thiếu, chẳng hạn span nghiệp vụ hoặc attributes riêng.

Nếu Agent đã tạo gRPC client span, thêm `ClientInterceptor` khác cũng tạo span cho cùng call có thể làm trace xuất hiện hai client spans. Nếu cần bổ sung metadata, hãy cân nhắc interceptor chỉ thêm metadata hoặc span attributes theo cách được hỗ trợ, thay vì tạo một network span thứ hai.

## 4. HTTP boundary trong thư viện dùng chung

Với HTTP, server instrumentation thường lấy method, route template, response status và thời lượng. Client instrumentation ghi method, peer, status và thời gian chờ phản hồi. Semantic conventions giúp nhiều thư viện dùng cùng tên thuộc tính.

Một số thuộc tính HTTP thường gặp:

| Thuộc tính | Ý nghĩa |
|---|---|
| `http.request.method` | Method như `GET`, `POST` |
| `http.route` | Route template phía server, ví dụ `/orders/{orderId}` |
| `http.response.status_code` | HTTP status code |
| `server.address` / `server.port` | Địa chỉ và port của server hoặc peer theo ngữ cảnh |
| `url.scheme` | `http` hoặc `https` |
| `error.type` | Loại lỗi khi thao tác thất bại |

Không đưa URL đầy đủ có query nhạy cảm hoặc path chứa ID động vào span name hay metric dimension. Dùng route template phía server và peer/service name ổn định phía client. Tên attribute và yêu cầu bắt buộc có thể thay đổi theo phiên bản HTTP semantic conventions; hãy giữ một phiên bản quy ước nhất quán trong hệ thống.

## 5. RPC boundary và gRPC

RPC biểu diễn lời gọi method từ xa như một lời gọi hàm, nhưng có thêm network transport, serialization, deadline, status và metadata. Với gRPC, client gọi một method trên stub; server nhận method call và trả response hoặc status.

Ví dụ proto:

```protobuf
syntax = "proto3";

package inventory.v1;

service InventoryService {
  rpc ReserveStock(ReserveStockRequest)
      returns (ReserveStockResponse);
}

message ReserveStockRequest {
  string sku = 1;
  int32 quantity = 2;
}

message ReserveStockResponse {
  bool reserved = 1;
}
```

Một client span có thể mô tả lời gọi `inventory.v1.InventoryService/ReserveStock`; server span tương ứng mô tả method nhận ở `inventory-api`. Không dùng SKU, order ID hoặc payload làm span name. Method RPC có số lượng hữu hạn và phù hợp để định danh operation.

Các thuộc tính RPC phổ biến gồm hệ thống RPC, service, method, status và peer. Tùy phiên bản semantic conventions, tên có thể ở dạng cũ như `rpc.system`, `rpc.service`, `rpc.method`, `rpc.grpc.status_code`, hoặc dạng quy ước mới hơn như `rpc.system.name` và `rpc.response.status_code`. Không phát đồng thời hai bộ tên như hai phép đo khác nhau; chọn convention version của instrumentation và dùng nhất quán.

## 6. Gắn gRPC instrumentation vào client và server

Nếu không dùng Java Agent hoặc cần instrument gRPC thủ công, có thể dùng OpenTelemetry gRPC instrumentation library. API package và artifact phụ thuộc phiên bản integration; ví dụ sau minh họa cách tạo client/server interceptors bằng `GrpcTelemetry`:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.instrumentation.grpc.v1_6.GrpcTelemetry;
import io.grpc.ManagedChannel;
import io.grpc.ManagedChannelBuilder;
import io.grpc.Server;
import io.grpc.ServerBuilder;

GrpcTelemetry grpcTelemetry = GrpcTelemetry.create(openTelemetry);

ManagedChannel channel = ManagedChannelBuilder
        .forAddress("inventory-api", 9090)
        .usePlaintext()
        .intercept(grpcTelemetry.newClientInterceptor())
        .build();

Server server = ServerBuilder.forPort(9090)
        .addService(inventoryService)
        .intercept(grpcTelemetry.newServerInterceptor())
        .build();
```

Ví dụ giả định dependency gRPC instrumentation tương thích đã được thêm và `openTelemetry`, `inventoryService` được cung cấp bởi cấu hình ứng dụng. `usePlaintext()` chỉ phù hợp cho môi trường thử nghiệm được bảo vệ; production cần TLS. Nếu Java Agent đã instrument gRPC, không gắn thêm interceptors tạo spans tương tự.

Trong Spring Boot, tạo `GrpcTelemetry` một lần từ OpenTelemetry instance do Agent hoặc SDK integration cung cấp, rồi cấu hình interceptor cho channel/server factory. Tránh tạo SDK hoặc provider riêng trong từng bean. Với gRPC framework starter, kiểm tra cách starter quản lý channel và server để đăng ký interceptor đúng một lần.

## 7. Context propagation qua HTTP và RPC

Span client cần inject context vào request metadata; span server cần extract metadata trước khi tạo server span. Với HTTP, carrier là headers. Với gRPC, carrier là `Metadata`.

W3C Trace Context thường truyền qua `traceparent` và `tracestate`; gRPC instrumentation có thể chuyển các giá trị này vào metadata theo propagator đã cấu hình. Ví dụ:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

Luồng propagation:

1. HTTP server instrumentation extract context từ request headers.
2. Ứng dụng xử lý request trong context của server span.
3. gRPC client interceptor tạo client span và inject context vào gRPC metadata.
4. gRPC server interceptor extract context và tạo server span làm child.
5. Server span tiếp tục truyền context khi gọi dịch vụ khác.

Không chỉ copy trace ID bằng một metadata key tự đặt. Dùng propagator và instrumentation tương thích để truyền trace ID, span ID và trace flags đúng chuẩn. Không dùng trace metadata làm thông tin xác thực; metadata từ client bên ngoài cần được xem là dữ liệu không tin cậy.

## 8. Đo gRPC status và exception

gRPC có status code riêng, chẳng hạn `OK`, `INVALID_ARGUMENT`, `NOT_FOUND`, `DEADLINE_EXCEEDED`, `UNAVAILABLE` hoặc `INTERNAL`. Các status này không ánh xạ một-một sang HTTP status.

| gRPC status | Diễn giải thường gặp | Cách quan sát |
|---|---|---|
| `OK` | RPC hoàn tất thành công | Span kết thúc bình thường |
| `INVALID_ARGUMENT` | Request không hợp lệ theo hợp đồng | Thường là kết quả lỗi phía caller; đánh giá theo ngữ nghĩa API |
| `NOT_FOUND` | Không tìm thấy tài nguyên | Có thể là kết quả nghiệp vụ dự kiến |
| `DEADLINE_EXCEEDED` | Deadline của RPC đã hết | Ghi status/error type và điều tra latency/dependency |
| `UNAVAILABLE` | Service hoặc transport tạm thời không sẵn sàng | Có thể liên quan retry hoặc sự cố mạng |
| `INTERNAL` | Lỗi nội bộ phía server | Cần điều tra server implementation |

Instrumentation nên ghi RPC status theo semantic conventions của phiên bản đang dùng. Không tự đánh dấu mọi status khác `OK` là lỗi hệ thống mà không xét hợp đồng nghiệp vụ. Ví dụ `NOT_FOUND` có thể là kết quả bình thường của lookup tùy API.

Khi exception thoát khỏi RPC handler, ghi exception event và status `ERROR` theo trách nhiệm của span. Nếu exception được chuyển thành gRPC status có chủ đích, hãy tránh log stack trace lặp ở mọi lớp wrapper.

## 9. Deadline, timeout và retry

Deadline là một phần quan trọng của RPC. Client cần đặt deadline phù hợp để lời gọi không chờ vô hạn. Khi deadline hết, client có thể nhận `DEADLINE_EXCEEDED`; server có thể nhận cancellation nếu request không còn cần thiết.

Khi retry:

- Mỗi RPC attempt là một network operation riêng nếu instrumentation biểu diễn từng attempt.
- Span nghiệp vụ bên ngoài mô tả thao tác đầu cuối và kết quả cuối cùng.
- Một attempt `UNAVAILABLE` rồi retry thành công không có nghĩa thao tác nghiệp vụ cuối cùng thất bại.
- Không retry mọi status. `INVALID_ARGUMENT` thường không được giải quyết bằng retry; `UNAVAILABLE` có thể retry theo policy và deadline.
- Retry phải có giới hạn, backoff và deadline tổng thể.

Kiểm tra thư viện gRPC hoặc service mesh có retry tự động hay không. Nếu retry diễn ra ở transport/proxy, số client spans và attempt attributes có thể khác retry do application code điều khiển. Tránh thêm một vòng retry thứ hai ở wrapper mà không hiểu retry policy bên dưới.

## 10. Streaming RPC và vòng đời span

gRPC hỗ trợ unary, server streaming, client streaming và bidirectional streaming. Với unary RPC, span thường bao quanh một request/response. Với streaming, span có thể tồn tại trong suốt vòng đời stream, không chỉ đến lúc phương thức tạo stream trả về.

| Kiểu RPC | Vòng đời cần đo | Điểm kết thúc |
|---|---|---|
| Unary | Một request và một response | Khi response hoặc lỗi hoàn tất |
| Server streaming | Một request và nhiều message từ server | Khi stream hoàn tất, lỗi hoặc bị cancel |
| Client streaming | Nhiều message gửi lên và một response | Khi client đóng stream và nhận kết quả hoặc lỗi |
| Bidirectional streaming | Hai chiều message độc lập theo thời gian | Khi stream đóng, lỗi hoặc bị cancel |

Không kết thúc span ngay sau khi tạo stub call nếu stream vẫn đang hoạt động. Instrumentation interceptor thường quản lý vòng đời callback; nếu tự viết interceptor, cần xử lý đủ `onClose`, lỗi, cancellation và trường hợp callback không hoàn tất bình thường.

Với stream dài, một span có thể tồn tại lâu và giữ nhiều attributes/events. Không thêm một event cho từng message nếu volume lớn; cân nhắc metric đếm message và chỉ ghi event cho chuyển trạng thái quan trọng.

## 11. Viết wrapper client có instrumentation

Một thư viện nội bộ thường cung cấp API nghiệp vụ như `InventoryGateway.reserve()` thay vì để service gọi trực tiếp gRPC stub. Wrapper là nơi thích hợp để thêm span nghiệp vụ nếu nó thể hiện một operation riêng. Tuy nhiên, nếu gRPC instrumentation đã tạo client span, wrapper nên giữ vai trò tổ chức logic hoặc thêm attributes vào span phù hợp, không tạo một client span thứ hai cho cùng network call.

Ví dụ wrapper tạo span `INTERNAL` cho thao tác nghiệp vụ và để interceptor quản lý RPC span:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class InventoryGateway {
    private final Tracer tracer = GlobalOpenTelemetry.getTracer(
            "com.example.inventory.gateway", "1.0.0");
    private final InventoryServiceGrpc.InventoryServiceBlockingStub stub;

    public InventoryGateway(
            InventoryServiceGrpc.InventoryServiceBlockingStub stub) {
        this.stub = stub;
    }

    public ReserveStockResponse reserve(String sku, int quantity) {
        Span operation = tracer.spanBuilder("inventory.reserve")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = operation.makeCurrent()) {
            return stub.reserveStock(ReserveStockRequest.newBuilder()
                    .setSku(sku)
                    .setQuantity(quantity)
                    .build());
        } catch (RuntimeException exception) {
            operation.recordException(exception);
            operation.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            operation.end();
        }
    }
}
```

Trong ví dụ, `inventory.reserve` mô tả thao tác nghiệp vụ; gRPC client interceptor tạo span `CLIENT` cho RPC `ReserveStock`. Hai span có phạm vi khác nhau nên cùng tồn tại hợp lý. Nếu wrapper chỉ gọi đúng một RPC và không có ngữ nghĩa bổ sung, có thể không cần span `INTERNAL`.

Ví dụ dùng blocking stub. Với async/future stub hoặc streaming stub, không giữ `Scope` tới khi callback chạy; phải dùng context propagation và quản lý vòng đời theo callback/stream. `GlobalOpenTelemetry` chỉ phù hợp khi Agent hoặc SDK integration đã đăng ký instance toàn cục; trong ứng dụng quản lý SDK bằng Spring bean, inject `Tracer` từ bean đó.

## 12. Instrument thư viện dùng chung mà không phụ thuộc ứng dụng

Nếu phát triển một thư viện Java được nhiều ứng dụng sử dụng, instrumentation nên được thiết kế sao cho thư viện không tự quyết định exporter hoặc endpoint của từng ứng dụng.

Các nguyên tắc:

- Dùng OpenTelemetry API trong thư viện; để ứng dụng host cấu hình SDK, Resource, sampler và exporter.
- Đặt instrumentation scope name/version theo thư viện, không gắn tên ứng dụng vào scope.
- Tạo instrument một lần và tái sử dụng.
- Chỉ tạo span cho operation có ý nghĩa ở public API hoặc network boundary.
- Dùng semantic conventions hiện hành cho HTTP/RPC; custom attributes cần namespace riêng.
- Không bắt buộc người dùng thư viện phải dùng một backend cụ thể.
- Cung cấp cách tắt instrumentation nếu ứng dụng đã có agent tự động đo cùng boundary.

Thư viện không nên tạo `SdkTracerProvider`, `SdkMeterProvider` hoặc OTLP exporter riêng nếu ứng dụng đã sở hữu SDK. Một SDK riêng có thể tạo Resource khác, trace không liên kết với parent hiện tại và export trùng.

## 13. Metrics cho HTTP và RPC boundary

Spans cung cấp chi tiết từng call; metrics cho biết xu hướng tổng hợp. Các metric thường hữu ích gồm:

| Metric | Đại lượng | Dùng để |
|---|---|---|
| HTTP server request duration | Thời lượng request nhận vào | SLO, latency distribution |
| HTTP client request duration | Thời lượng request gửi đi | So sánh dependency latency |
| RPC server call duration | Thời lượng method RPC phía server | Phát hiện method chậm |
| RPC client call duration | Thời lượng call phía client | So sánh dependency và retry |
| Active requests/calls | Số operation đang chạy | Quan sát concurrency và saturation |
| Call count theo status | Số call theo kết quả | Error rate và availability |

Tên metric và instrument cụ thể phụ thuộc phiên bản semantic conventions/instrumentation. Dùng unit giây cho duration, tập status có giới hạn và service/method ổn định. Không đưa request ID, user ID, order ID hoặc raw payload vào metric attributes.

Không cộng thời lượng của các RPC call song song để suy ra latency đầu cuối. Một request có thể chạy nhiều call đồng thời; tổng thời lượng các span con không nhất thiết bằng thời gian của span cha.

## 14. Không đếm trùng giữa Agent, interceptor và wrapper

Các nguồn instrumentation có thể cùng hoạt động:

- Java Agent tự động instrument gRPC/HTTP client.
- gRPC `ClientInterceptor` hoặc `ServerInterceptor` được đăng ký thủ công.
- Wrapper nội bộ tạo span cho operation.
- Service code tạo span quanh cùng lời gọi.

Phân biệt hai trường hợp:

1. Wrapper tạo span `INTERNAL` cho một operation nghiệp vụ; interceptor tạo span `CLIENT` cho RPC. Hai span mô tả hai lớp khác nhau.
2. Agent và interceptor đều tạo `CLIENT` span cho cùng một RPC. Đây là duplicate instrumentation; cần giữ một cơ chế.

Để chẩn đoán, xem span kind, tên operation, parent-child tree và instrumentation scope. Nếu có hai client spans cùng method/peer/thời lượng lồng nhau mà không có boundary riêng, kiểm tra Agent và interceptor registration.

## 15. Bảo vệ dữ liệu ở HTTP/RPC metadata

HTTP headers và gRPC metadata có thể chứa thông tin xác thực hoặc dữ liệu cá nhân. Không capture tất cả headers/metadata vào spans hoặc logs.

Không ghi:

- `Authorization`, cookie, API key, bearer token hoặc session secret.
- Metadata chứa user email, số điện thoại hoặc dữ liệu thanh toán.
- Nội dung request/response protobuf đầy đủ nếu chưa có phân loại và redaction.
- Giá trị định danh duy nhất làm metric dimensions.
- Baggage do client không tin cậy gửi mà chưa được kiểm tra.

Chỉ cho phép một allowlist các header cần thiết. Với RPC, ưu tiên service/method/status và peer attributes; nếu cần correlation nghiệp vụ, dùng mã phân loại đã được phê duyệt thay vì payload.

## 16. Kiểm thử instrumentation ở ranh giới

Một test hữu ích cần kiểm tra cả trace tree lẫn hành vi protocol:

1. Gọi HTTP endpoint có downstream HTTP hoặc gRPC dependency.
2. Xác nhận có đúng một server span cho request ingress.
3. Xác nhận có đúng một client span cho mỗi network call thực tế.
4. Xác nhận server span downstream có cùng trace ID và đúng parent span ID.
5. Kiểm tra method/service/peer/status attributes.
6. Thử success, invalid argument, not found, unavailable và deadline exceeded.
7. Thử retry và xác nhận số attempt phản ánh đúng số lần gọi.
8. Với streaming RPC, thử complete, error và cancellation.
9. Xác nhận không có token hoặc payload nhạy cảm trong attributes/logs.
10. Xác nhận metrics có unit và cardinality phù hợp.

Có thể dùng in-memory span exporter hoặc test span processor trong integration test để kiểm tra span name, kind, parent, attributes, events và status. Với gRPC, dùng in-process server/channel cho test nhanh; thêm test qua Collector/backend khi cần xác nhận export end-to-end.

## 17. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| HTTP ingress có span nhưng RPC không có | gRPC instrumentation chưa được bật hoặc client chưa được hỗ trợ | Kiểm tra Agent compatibility hoặc interceptor registration |
| Có hai client spans cho một RPC | Agent và interceptor cùng instrument | So sánh span kind, scope và thời lượng; giữ một cơ chế |
| Trace bị tách ở RPC server | Metadata propagation không inject/extract đúng | Kiểm tra propagator, interceptor và metadata carrier |
| RPC status không phản ánh lỗi | Mapping gRPC status chưa đúng hoặc lỗi bị nuốt | Kiểm tra `Status`/exception tại client và server |
| Span kết thúc trước stream | Kết thúc khi stub trả stream object | Kết thúc tại terminal callback hoặc dùng integration hỗ trợ |
| Client span rất dài | Deadline thiếu, retry hoặc stream kéo dài | Kiểm tra deadline, attempt và loại RPC |
| Cardinality tăng | Đưa request payload/ID vào attributes | Chuẩn hóa service/method và loại dimension động |
| Span wrapper trùng client span | Wrapper tạo span cho đúng network call đã instrument | Đổi wrapper thành `INTERNAL` có ngữ nghĩa khác hoặc bỏ span |

## 18. Quy trình triển khai HTTP/RPC instrumentation

1. Liệt kê các HTTP và RPC boundaries trong service, bao gồm server, client và wrapper dùng chung.
2. Xác định Java Agent đã instrument thư viện nào và phiên bản nào được hỗ trợ.
3. Chọn một cơ chế sở hữu mỗi server/client span: Agent hoặc interceptor thủ công.
4. Tạo span `INTERNAL` chỉ cho operation nghiệp vụ có ý nghĩa riêng.
5. Bảo đảm HTTP headers hoặc gRPC metadata dùng propagator chuẩn để inject/extract context.
6. Chuẩn hóa method, route, service, peer, status và error attributes.
7. Đặt deadline, timeout, retry và cancellation policy rõ ràng.
8. Xử lý streaming theo vòng đời stream, không theo thời điểm method trả stream object.
9. Bổ sung metrics tổng hợp với attributes cardinality thấp.
10. Kiểm thử success, lỗi, retry, timeout, stream cancellation và duplicate instrumentation.
11. Xác nhận traces, metrics và logs tại Collector/backend trước khi phát hành.

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, HTTP và RPC instrumentation cần đặt đúng tại ranh giới gửi/nhận lời gọi. Client spans cho biết dependency được gọi và thời gian chờ; server spans cho biết method phía nhận xử lý thế nào; span nghiệp vụ giải thích công việc ở giữa. Khi propagation, status, timeout và vòng đời streaming được quản lý nhất quán, trace có thể theo request xuyên qua các thư viện và dịch vụ mà không tạo span trùng hoặc làm lộ metadata nhạy cảm.
