# gRPC service, protobuf và cách kiểm tra status, metadata

Một ứng dụng có thể gọi Java service trực tiếp đúng nhưng thất bại khi hai hệ thống nói chuyện qua gRPC: server trả `Status.INVALID_ARGUMENT` mà client chỉ đọc exception message; tenant được truyền qua metadata nhưng interceptor không kiểm phân quyền; proto3 scalar không phân biệt “chưa gửi” với giá trị mặc định; hoặc deadline/cancellation khiến transaction ghi xong dù client đã bỏ cuộc. Những lỗi này nằm ở **giao thức và ranh giới tích hợp**, không phải chỉ ở thuật toán nghiệp vụ.

**gRPC service, protobuf và cách kiểm tra status, metadata** là học cách xác minh đầy đủ hợp đồng giữa client và server: schema trên wire, tên phương thức, request/response, status code, response headers/trailers, error details, deadline và streaming. Kiểm thử phải quan sát điều **client thật nhận được** và, khi mục tiêu là integration, đối chiếu side effect đã commit trong database hoặc messaging.

Bài thuộc chương **Giao thức dịch vụ** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Học phần hướng tới kiểm thử tích hợp API, service, database, messaging và phụ thuộc ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI.

**Sau bài học**, người học có thể:

- Đọc và thiết kế hợp đồng gRPC `.proto` với service, message, enum và field numbers ổn định.
- Phân biệt protobuf message, gRPC response status, initial metadata và trailing metadata.
- Kiểm status bằng `io.grpc.Status.Code`, không suy từ HTTP/2 status hoặc exception text.
- Gửi/thu metadata qua interceptor/stub, bao gồm ASCII và binary keys.
- Dùng JUnit/grpc-java in-process để kiểm contract nhanh và dùng server/channel thật để kiểm network path.
- Kiểm deadline, cancellation, streaming, authentication và version compatibility có chủ đích.
- Kết hợp gRPC service thật với PostgreSQL Testcontainers để xác minh committed state, error mapping và fixture trong CI.

## 1. gRPC đặt thêm lớp hợp đồng bên trên HTTP/2

Trong kiến trúc phổ biến của grpc-java, client gọi method trên generated stub. Code generated từ `.proto` serialize request thành protobuf binary, gửi qua HTTP/2 tới gRPC server, server gọi handler, rồi trả response hoặc kết thúc với gRPC status và metadata.

```mermaid
sequenceDiagram
    participant J as JUnit / gRPC Stub
    participant C as ManagedChannel
    participant N as HTTP/2 Transport
    participant G as Server interceptor
    participant S as CheckoutGrpcService
    participant DB as PostgreSQL
    J->>C: CreateOrder(request)
    C->>N: Serialize protobuf + metadata
    N->>G: RPC /checkout.v1.CheckoutService/CreateOrder
    G->>S: Kiểm auth, tenant, request-id
    S->>DB: Lưu order trong transaction
    DB-->>S: Commit thành công
    S-->>G: CreateOrderResponse
    G-->>N: Response + gRPC status + metadata
    N-->>C: Deserialize protobuf
    C-->>J: Response hoặc StatusRuntimeException
```

Một hệ thống có thể có cả REST/JSON và gRPC, nhưng không nên coi hai contract tương đương:

| Đặc điểm | REST/JSON thông dụng | gRPC/protobuf thông dụng |
|---|---|---|
| RPC endpoint | HTTP method + URL | Service/method định danh trong `.proto` |
| Payload | JSON bytes | Protobuf binary |
| Kiểu dữ liệu | JSON type + validation | Protobuf field types/presence + validation |
| Thành công/thất bại | Thường dùng HTTP status | gRPC `Status.Code` trong kết quả RPC |
| Metadata | HTTP headers | gRPC metadata (initial/trailing) |
| Streaming | SSE/NDJSON/WebSocket hoặc cách khác | Unary/client-stream/server-stream/bidi-stream |
| Versioning | URL/media type/schema contract | Field numbers, enum values, service/method compatibility |

**Điểm quan trọng:** gRPC thường dùng HTTP/2 với `:status 200` ngay cả khi RPC kết thúc bằng lỗi nghiệp vụ như `NOT_FOUND`; gRPC status nằm trong giao thức gRPC, thường được mang bởi trailers. Không viết test kiểm lỗi gRPC chỉ bằng HTTP status 200/404/500. Khi dùng gRPC-Web, proxy hoặc transcoding, cần kiểm đường transport thực của cấu hình đó thay vì suy từ gRPC thuần.

## 2. Protobuf `.proto` là nguồn hợp đồng cần bảo vệ

Ví dụ contract cho dịch vụ đơn hàng:

```proto
syntax = "proto3";

package checkout.v1;

option java_multiple_files = true;
option java_package = "com.example.checkout.grpc";
option java_outer_classname = "CheckoutProto";

service CheckoutService {
  rpc CreateOrder(CreateOrderRequest) returns (CreateOrderResponse);
  rpc GetOrder(GetOrderRequest) returns (GetOrderResponse);
  rpc WatchOrderEvents(WatchOrderRequest) returns (stream OrderEvent);
}

message OrderItem {
  string product_code = 1;
  int32 quantity = 2;
}

message CreateOrderRequest {
  string tenant_id = 1;
  string client_reference = 2;
  repeated OrderItem items = 3;
  optional string idempotency_key = 4;
}

enum OrderState {
  ORDER_STATE_UNSPECIFIED = 0;
  ORDER_STATE_CREATED = 1;
  ORDER_STATE_PAID = 2;
  ORDER_STATE_CANCELLED = 3;
}

message CreateOrderResponse {
  string order_id = 1;
  OrderState state = 2;
}

message GetOrderRequest {
  string tenant_id = 1;
  string order_id = 2;
}

message GetOrderResponse {
  string order_id = 1;
  string tenant_id = 2;
  OrderState state = 3;
}

message WatchOrderRequest {
  string tenant_id = 1;
  string order_id = 2;
}

message OrderEvent {
  string order_id = 1;
  OrderState state = 2;
  string event_id = 3;
}
```

Ở đây `service CheckoutService` định nghĩa ba phương thức, trong đó hai unary và một server-streaming. Generated Java classes và stub names phụ thuộc plugin/codegen version/options; với cấu hình minh họa này, thường có `CheckoutServiceGrpc`, `CreateOrderRequest`, `CreateOrderResponse` và các message classes trong Java package đã chỉ định.

### 2.1. Field number quan trọng hơn tên Java property

Protobuf binary xác định field chủ yếu bằng **field number** và wire type, không phải tên biến Java. Ví dụ:

```proto
string tenant_id = 1;
string client_reference = 2;
```

Đổi field number `1` và `2` sau khi đã deploy có thể làm client cũ hiểu dữ liệu sai ngay cả khi tên field nhìn hợp lý. Tương tự, tái sử dụng number đã xóa có thể khiến message cũ bị diễn giải theo ý nghĩa mới.

Quy tắc thực hành:

- Không renumber hoặc tái sử dụng field number đã công bố.
- Không tái sử dụng enum numeric value đã có ý nghĩa khác.
- Với field bị xóa, cân nhắc dùng `reserved` để ngăn tái sử dụng số và tên.
- Kiểm compatibility ở cả hướng client cũ → server mới và client mới → server cũ khi rolling deployment yêu cầu.
- Không suy rằng mọi thay đổi “wire compatible” đều **semantically compatible**.

Ví dụ:

```proto
message OldCustomer {
  reserved 4, 7 to 9;
  reserved "legacy_code";
  string id = 1;
  string display_name = 2;
}
```

`reserved` ngăn schema mới tái dùng field numbers/names đã được loại, tránh phá dữ liệu lịch sử.

### 2.2. Proto3 scalar mặc định và presence

Đối với proto3 scalar thường như `string tenant_id = 1`, generated getter có thể trả `""` khi field không xuất hiện trên wire. Nếu client gửi `tenant_id: ""` tường minh và client không gửi field, việc đọc `getTenantId()` theo implicit presence không phân biệt hai tình huống.

Với:

```proto
optional string idempotency_key = 4;
```

Generated API phù hợp có thể có `hasIdempotencyKey()` để xác định field có được set hay không.

| Kiểu field | Nếu không gửi | Cần chú ý |
|---|---|---|
| `string` proto3 implicit presence | `""` | Không phân biệt absent và explicit empty chỉ qua getter |
| `int32` proto3 implicit presence | `0` | Không phân biệt absent và explicit zero theo implicit presence |
| `bool` proto3 implicit presence | `false` | Không phân biệt absent và explicit false |
| `optional string` | Presence có thể kiểm bằng `has...()` | Phù hợp API cần phân biệt absent/empty |
| Message field | Có field presence | Kiểm `has...()` thay vì chỉ nhìn default instance |
| `oneof` | Một lựa chọn đang được chọn hoặc không | Kiểm `get...Case()` và conflict semantics |
| `repeated` | Danh sách rỗng | Không có null-element semantics |
| Enum | Numeric default là giá trị 0 | Định nghĩa `UNSPECIFIED=0` rõ ràng |

Khi `quantity = 0` không hợp lệ, phải có domain/protobuf validation; protobuf parser **không tự xem giá trị zero là lỗi**. Nên dùng `UNSPECIFIED = 0` cho enum và chủ động từ chối nếu không hợp lệ.

### 2.3. `oneof` và tình huống input mơ hồ

```proto
message PaymentTarget {
  oneof target {
    string card_token = 1;
    string wallet_id = 2;
  }
}
```

Generated API có thể biết lựa chọn nào đang set. Nhưng đừng dùng `oneof` để che nhu cầu validation khác như token rỗng, không có lựa chọn nào, hay lựa chọn bị cấm bởi user permissions. Test cần kiểm các trường hợp trống, hợp lệ, không hợp lệ và các variant theo nghiệp vụ.

## 3. Binary protobuf và JSON mapping không giống nhau

Protobuf binary không gửi một JSON object với keys `tenant_id`/`client_reference`. Trong proto3, JSON mapping có convention riêng (thường tên lowerCamel như `tenantId`, `clientReference` nếu không có tùy chọn name), nhưng binary payload dựa trên field number.

Điều này ảnh hưởng cách viết assertion:

- Với gRPC thuần, test gửi generated protobuf message qua stub.
- Với REST ↔ gRPC transcoding, **phải có test riêng** cho JSON mapping, HTTP path và status translation.
- Không dùng Jackson DTO naming strategy để suy ra field names của protobuf JSON mapping.
- Không dùng snapshot raw serialized bytes làm assertion ổn định nếu contract không yêu cầu bytes giống hệt; Protobuf có quy tắc encoding và thứ tự serialization có thể thay đổi khi thêm unknown fields/options.
- Với `string` trên wire, protobuf sử dụng UTF-8 theo quy tắc encoding của protobuf; kiểm dữ liệu tiếng Việt qua serialize/parse.
- Unknown fields có thể được giữ trong nhiều đường xử lý binary, nhưng không mặc định mọi gateway/JSON conversion giữ chúng; kiểm các ranh giới transformation cụ thể.

### 3.1. Test round-trip protobuf

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class ProtobufRoundTripTest {
    @Test
    void keepsVietnameseTextAndOptionalPresence() throws Exception {
        CreateOrderRequest original = CreateOrderRequest.newBuilder()
            .setTenantId("tenant-vi")
            .setClientReference("Đơn hàng của Ánh ☕")
            .addItems(
                OrderItem.newBuilder()
                    .setProductCode("sach-tieng-viet")
                    .setQuantity(2)
                    .build()
            )
            .setIdempotencyKey("idem-123")
            .build();

        byte[] encoded = original.toByteArray();
        CreateOrderRequest decoded =
            CreateOrderRequest.parseFrom(encoded);

        assertThat(decoded.getClientReference())
            .isEqualTo("Đơn hàng của Ánh ☕");
        assertThat(decoded.getItemsCount()).isEqualTo(1);
        assertThat(decoded.getItems(0).getQuantity()).isEqualTo(2);
        assertThat(decoded.hasIdempotencyKey()).isTrue();
        assertThat(decoded.getIdempotencyKey())
            .isEqualTo("idem-123");
    }

    @Test
    void distinguishesMissingOptionalFromExplicitEmpty() {
        CreateOrderRequest absent = CreateOrderRequest.newBuilder()
            .build();
        CreateOrderRequest empty = CreateOrderRequest.newBuilder()
            .setIdempotencyKey("")
            .build();

        assertThat(absent.hasIdempotencyKey()).isFalse();
        assertThat(empty.hasIdempotencyKey()).isTrue();
        assertThat(empty.getIdempotencyKey()).isEmpty();
    }
}
```

Test trên kiểm generated protobuf encoding/decoding. Nó **không** khởi động gRPC server, không kiểm status, không kiểm transport và không chứng minh database đã lưu dữ liệu.

## 4. Bốn kiểu RPC và ý nghĩa khi test

| Kiểu RPC | Cú pháp proto | Hành vi cần xác minh |
|---|---|---|
| Unary | `rpc Get(Request) returns (Response);` | Một response hoặc terminal error |
| Server streaming | `rpc Watch(Request) returns (stream Event);` | Thứ tự/số lượng events, terminal status, cancellation |
| Client streaming | `rpc Upload(stream Item) returns (Summary);` | Server nhận nhiều input, aggregate và kết quả |
| Bidirectional streaming | `rpc Chat(stream Message) returns (stream Message);` | Dòng gửi/nhận độc lập, flow control, half-close, cancel |

Trong unary Java blocking stub, method thường trả một message hoặc ném `StatusRuntimeException`. Với async stub, request/response được xử lý qua `StreamObserver`.

### 4.1. Không dùng `Thread.sleep` để “đợi stream”

Với streaming, test cần đồng bộ bằng `CountDownLatch`, `CompletableFuture`, bounded queue hoặc Reactor publisher bridge phù hợp:

- Assert item nào đã nhận, theo thứ tự **trong cùng stream** khi contract yêu cầu.
- Assert `onCompleted()` hoặc `onError(...)` đúng đường kết thúc.
- Đặt timeout hữu hạn để tránh CI treo.
- Chủ động cancel khi server stream được thiết kế chạy dài hạn.
- Ngừng producer/server sau test.
- Không giả định thứ tự toàn cục giữa **hai streams độc lập**.

### 4.2. gRPC không có nghĩa mọi phương thức đều async ở tầng Java

Blocking stub làm caller thread chờ unary response. Async stub giao tiếp qua callback. Future stub trả future cho những RPC được hỗ trợ. Một test dùng blocking stub vẫn kiểm gRPC thật khi channel kết nối server thực; ngược lại, một test gọi trực tiếp service implementation không kiểm HTTP/2/protobuf transport.

## 5. gRPC status: hợp đồng kết thúc một RPC

Một RPC kết thúc thành công với `Status.Code.OK`. Nếu thất bại, grpc-java biểu diễn lỗi qua `Status` hoặc `StatusRuntimeException` trên client. Những mã thông dụng:

| gRPC status | Ý nghĩa thường dùng | Ví dụ nghiệp vụ |
|---|---|---|
| `OK` | Thành công | Tạo order và nhận response |
| `INVALID_ARGUMENT` | Request có tham số không hợp lệ, độc lập trạng thái hiện tại | `quantity <= 0` |
| `NOT_FOUND` | Resource không tồn tại | Không tìm thấy order ID |
| `ALREADY_EXISTS` | Resource đã tồn tại | Business key bị trùng khi tạo mới |
| `FAILED_PRECONDITION` | Trạng thái hệ thống/resource không đáp ứng điều kiện | Thanh toán order đã cancel |
| `OUT_OF_RANGE` | Chỉ số/range vượt giới hạn phù hợp contract | Cursor ngoài phạm vi |
| `UNAUTHENTICATED` | Thiếu hoặc sai authentication credentials | Không có token hợp lệ |
| `PERMISSION_DENIED` | Đã có identity nhưng không được phép hành động | Tenant A truy cập order tenant B |
| `RESOURCE_EXHAUSTED` | Hết quota/limit | Rate limit hoặc quota được áp dụng |
| `DEADLINE_EXCEEDED` | Deadline client không được đáp ứng | DB/network không hoàn tất đúng hạn |
| `CANCELLED` | RPC bị hủy | Client chủ động cancel stream |
| `UNAVAILABLE` | Service tạm không thể phục vụ | Server/network dependency không sẵn |
| `INTERNAL` | Lỗi nội bộ bất thường | Bug/exception không nằm trong contract |
| `DATA_LOSS` | Dữ liệu bị hỏng/mất nghiêm trọng | Integrity failure thật sự |
| `UNKNOWN` | Lỗi không ánh xạ rõ | Lỗi/cause chưa xác định |

Một số status codes có ý nghĩa đặc thù, ví dụ `ABORTED` cho operation bị abort thường do concurrency conflict; `UNIMPLEMENTED` cho RPC chưa hỗ trợ; `UNAVAILABLE` thường là một ứng viên retry **nếu** nghiệp vụ cho phép. Không tự retry mọi non-OK status, nhất là các operation ghi không có idempotency key.

### 5.1. Tránh gán status tùy tiện theo HTTP convention

Không có quy tắc bắt buộc “HTTP 409 → gRPC ABORTED” trong mọi nghiệp vụ. Cần xác định domain contract:

- Trùng một resource khi create: `ALREADY_EXISTS` có thể thích hợp.
- Trạng thái order không cho phép update: `FAILED_PRECONDITION`.
- Transaction conflict có thể retry at a higher level: `ABORTED` theo semantics phù hợp.
- Thiếu credentials: `UNAUTHENTICATED`; đã xác thực nhưng không có quyền: `PERMISSION_DENIED`.

Một test nên kiểm exact `Status.Code` cho contract, không chỉ “call throw exception”.

### 5.2. HTTP/2 `:status` không thay thế `grpc-status`

gRPC status thường đi qua initial/trailing metadata trên HTTP/2 (trailers hoặc trailers-only). Một proxy có thể trả HTTP 200 nhưng gRPC `NOT_FOUND`; hoặc transport bị lỗi trước khi nhận status đáng tin. Trong grpc-java, assert bằng:

```java
StatusRuntimeException error = assertThrows(
    StatusRuntimeException.class,
    () -> blockingStub.getOrder(request)
);

assertThat(error.getStatus().getCode())
    .isEqualTo(Status.Code.NOT_FOUND);
```

Đừng đoán gRPC status từ HTTP status, string của exception hoặc log. Response error thường **không có** một `GetOrderResponse` bình thường để test tiếp.

## 6. Status code, description, trailers và exception cause

`Status` có code, description tùy chọn và cause nội bộ Java. `StatusRuntimeException` chứa `Status` và có thể mang `Metadata` trailers.

```java
Metadata trailers = new Metadata();

Metadata.Key<String> errorCodeKey = Metadata.Key.of(
    "x-error-code",
    Metadata.ASCII_STRING_MARSHALLER
);

trailers.put(errorCodeKey, "ORDER_NOT_FOUND");

responseObserver.onError(
    Status.NOT_FOUND
        .withDescription("Order does not exist")
        .asRuntimeException(trailers)
);
```

Test client:

```java
StatusRuntimeException error = assertThrows(
    StatusRuntimeException.class,
    () -> blockingStub.getOrder(request)
);

assertThat(error.getStatus().getCode())
    .isEqualTo(Status.Code.NOT_FOUND);

Metadata trailers = error.getTrailers();
assertThat(trailers).isNotNull();
assertThat(trailers.get(errorCodeKey))
    .isEqualTo("ORDER_NOT_FOUND");
```

Giả định `blockingStub` là generated blocking stub kết nối tới server triển khai behavior trên.

**Điều nên assert ổn định:**

- `Status.Code` chính xác.
- Error code machine-readable trong trailers hoặc rich error details nếu contract công bố.
- Trường metadata tương quan như `x-request-id` khi contract yêu cầu.
- Không có side effect trái contract ở DB/broker.

**Điều không nên assert quá giòn:** toàn bộ status description là câu tiếng Anh cụ thể, Java stack trace, message của JDBC driver hoặc thứ tự của metadata không được hợp đồng định nghĩa.

### 6.1. Không lộ exception nội bộ qua status description

Server không nên dùng `Status.INTERNAL.withDescription(exception.toString())` để lộ SQL, credentials hoặc PII. Nội dung công khai nên là thông báo an toàn; chi tiết chẩn đoán đặt trong log nội bộ có correlation ID. Test có thể kiểm response error **không** chứa chuỗi connection URL, token hoặc stack trace khi đó là yêu cầu bảo mật.

## 7. Metadata: headers, trailers và định dạng key

gRPC metadata là tập key/value được vận chuyển cùng RPC, thường được dùng cho authentication, correlation ID, tracing, feature flags và error details.

| Loại | Thời điểm | Ví dụ sử dụng |
|---|---|---|
| Request metadata | Client gửi trước message | `authorization`, `x-request-id` |
| Initial response metadata | Server gửi trước response messages hoặc trước khi kết thúc | `x-server-version`, `x-request-id` |
| Trailing metadata | Server gửi lúc kết thúc RPC | `grpc-status`, error code, quota info |
| Binary metadata | Giá trị bytes, key kết thúc `-bin` | Opaque binary context theo contract |

gRPC metadata key theo convention dùng ASCII lowercase và có ràng buộc cú pháp. Các key do ứng dụng đặt không nên sử dụng prefix `grpc-` vì dành cho nội bộ giao thức. Binary metadata key phải có suffix `-bin` để dùng binary marshaller.

```java
Metadata.Key<String> REQUEST_ID = Metadata.Key.of(
    "x-request-id",
    Metadata.ASCII_STRING_MARSHALLER
);

Metadata.Key<byte[]> DEBUG_CONTEXT = Metadata.Key.of(
    "x-debug-context-bin",
    Metadata.BINARY_BYTE_MARSHALLER
);
```

**Đừng cho rằng metadata là “request body thứ hai”.** Nó thích hợp cho context cross-cutting, không nên chứa một business object lớn, bí mật nhạy cảm hoặc PII không cần thiết; HTTP/2/gRPC có giới hạn header size có thể khiến RPC lỗi nếu metadata quá lớn.

### 7.1. Metadata có thể có nhiều giá trị cho cùng key

Một key có thể xuất hiện nhiều lần. API đọc một giá trị đơn lẻ và API đọc tất cả values có semantics khác nhau. Nếu contract không cho phép nhiều `x-request-id` hoặc identity metadata, cần quy định xử lý trùng (reject/normalize) rõ ràng; không chọn giá trị đầu/cuối tùy tiện mà không kiểm.

### 7.2. Không coi `x-tenant-id` là bằng chứng đã xác thực

Header/metadata do client gửi là dữ liệu **không đáng tin cho đến khi được xác thực và ủy quyền**. Một test mang `x-tenant-id: tenant-A` không tự chứng minh user có quyền trên tenant A. Server cần kiểm credentials và chính sách authorization; test nên bao phủ cả thiếu credentials, credentials sai, user hợp lệ khác tenant và người dùng có quyền hợp lệ.

## 8. Deadlines, cancellation và retry ảnh hưởng contract

Trong grpc-java có thể đặt deadline trên stub:

```java
CheckoutServiceGrpc.CheckoutServiceBlockingStub limited =
    blockingStub.withDeadlineAfter(3, TimeUnit.SECONDS);

CreateOrderResponse response = limited.createOrder(request);
```

Deadline là ngân sách thời gian cho RPC. Nếu RPC không hoàn tất trước deadline, client có thể thấy `DEADLINE_EXCEEDED`. Điều này **không tự chứng minh** server đã rollback mọi thay đổi: server có thể đã commit DB trước khi response về tới client, hoặc downstream I/O đã có side effect.

### 8.1. Đừng retry create vô điều kiện sau timeout

```mermaid
sequenceDiagram
    participant C as Client
    participant S as gRPC Service
    participant DB as PostgreSQL
    C->>S: CreateOrder(idem-123)
    S->>DB: INSERT + COMMIT order
    DB-->>S: Success
    Note over C: Deadline hết trước khi nhận response
    C-->>C: DEADLINE_EXCEEDED
    C->>S: Retry CreateOrder(idem-123)
    S->>DB: Lookup theo idempotency key
    DB-->>S: Trả order đã tạo
    S-->>C: Cùng logical result
```

Test retry cần dùng **cùng** logical idempotency key trong một scenario, và key **khác nhau** giữa các test/worker. Kết quả mong đợi phụ thuộc contract: server có thể trả cùng response hoặc code chỉ rõ request đã thực hiện; quan trọng là không tạo trùng side effect.

### 8.2. Cancellation không phải transaction rollback

Client hủy call hoặc deadline trôi có thể khiến server `Context.current().isCancelled()` được cập nhật. Nhưng code đã commit DB không tự rollback chỉ vì cancellation. Khi kiểm cancellation:

1. Trigger cancel trong client có điều khiển.
2. Đợi callback/trạng thái cancellation theo giao thức.
3. Assert giải phóng stream/resource phù hợp.
4. Query committed DB/outbox state nếu nghiệp vụ yêu cầu.
5. Không suy từ một exception `CANCELLED` rằng mọi side effect đã bị thu hồi.

## 9. Chọn tầng test đúng mục tiêu

| Tầng | Công cụ | Chứng minh | Chưa chứng minh |
|---|---|---|---|
| Proto round-trip | Generated protobuf classes/JUnit | Binary encode/decode, presence | RPC/status/transport |
| Service logic unit | Gọi domain service với mocks | Validation và mapping nghiệp vụ | gRPC interceptor, HTTP/2 |
| gRPC in-process | `InProcessServerBuilder` và in-process channel | Generated stub → grpc service, status, metadata | Real socket, TLS, proxy, network |
| gRPC network local | `ServerBuilder`/Netty + `ManagedChannel` | Transport HTTP/2 local, protobuf, status | Deployment ingress/TLS nếu plaintext |
| Application integration | Spring Boot + gRPC server + PostgreSQL Testcontainers | RPC → real service → DB/commit | Broker nếu chưa nối |
| Messaging integration | PostgreSQL outbox + broker/consumer | Event publication, retry/idempotency | External deployment config nếu chưa kiểm |
| Deployment smoke | Running environment + client | Real credentials, proxy/LB, TLS/ALPN | Mọi business edge case |

Không cần khởi động PostgreSQL để kiểm từng `Status.INVALID_ARGUMENT` do protobuf request thiếu field, nếu đó là validation thuần ở gRPC layer. Ngược lại, test in-process với fake service không được gọi là đã kiểm database transaction.

## 10. Chuẩn bị grpc-java, code generation và test dependencies

Trong dự án Java, các protobuf/gRPC classes thường được sinh từ `.proto` bằng Protobuf compiler (`protoc`) và gRPC Java plugin. Gradle/Maven plugin phải tạo code **trước khi** biên dịch các classes dùng `CheckoutServiceGrpc`.

Ví dụ dependencies trong Gradle Kotlin DSL với BOM/version quản lý tương thích:

```kotlin
dependencies {
    implementation("io.grpc:grpc-protobuf")
    implementation("io.grpc:grpc-stub")

    // Transport chạy server/client HTTP/2 qua Netty:
    runtimeOnly("io.grpc:grpc-netty-shaded")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.grpc:grpc-testing")
    testImplementation("io.grpc:grpc-inprocess")

    // Chỉ cần cho bài test database thật:
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Đây là **khung dependency**, không thay thế cấu hình Protobuf Gradle plugin (`protoc` và `protoc-gen-grpc-java`), BOM gRPC, plugin version hoặc runtime Java/Netty của dự án. Không ghép grpc-core, grpc-stub, grpc-protobuf, codegen plugin và transport từ các version không tương thích. Với Spring Boot, chọn dependency management và phiên bản Testcontainers/Google protobuf runtime cùng nhau.

### 10.1. Tối thiểu những import hữu ích

```java
import io.grpc.ManagedChannel;
import io.grpc.Server;
import io.grpc.Status;
import io.grpc.StatusRuntimeException;
import io.grpc.Metadata;

import io.grpc.inprocess.InProcessChannelBuilder;
import io.grpc.inprocess.InProcessServerBuilder;
import io.grpc.stub.StreamObserver;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
```

Code examples dưới đây giả định `.proto` ở mục 2 đã được generate đúng Java package. Các lớp service, DTO, annotations và repository là ví dụ để người học tích hợp vào cấu trúc project thực, **không phải** một tập tin đơn có thể biên dịch độc lập nếu chưa có generated sources/configuration.

## 11. Kiểm unary RPC bằng gRPC in-process

`InProcessServerBuilder` và `InProcessChannelBuilder` dùng transport in-process, cho phép test chạy generated stub và server handler qua gRPC runtime mà không mở TCP socket. Đây là lựa chọn phản hồi nhanh khi muốn kiểm method dispatch, protobuf message, status/metadata và interceptor logic.

Ví dụ test service triển khai trực tiếp generated base:

```java
import io.grpc.Metadata;
import io.grpc.Status;
import io.grpc.stub.StreamObserver;

final class FakeCheckoutGrpcService
        extends CheckoutServiceGrpc.CheckoutServiceImplBase {

    private static final Metadata.Key<String> ERROR_CODE =
        Metadata.Key.of(
            "x-error-code",
            Metadata.ASCII_STRING_MARSHALLER
        );

    @Override
    public void createOrder(
            CreateOrderRequest request,
            StreamObserver<CreateOrderResponse> observer) {

        if (!request.hasIdempotencyKey()
                || request.getIdempotencyKey().isBlank()) {
            Metadata trailers = new Metadata();
            trailers.put(ERROR_CODE, "MISSING_IDEMPOTENCY_KEY");

            observer.onError(
                Status.INVALID_ARGUMENT
                    .withDescription("Idempotency key required")
                    .asRuntimeException(trailers)
            );
            return;
        }

        if (request.getItemsCount() == 0
                || request.getItemsList().stream()
                    .anyMatch(item -> item.getQuantity() <= 0)) {
            Metadata trailers = new Metadata();
            trailers.put(ERROR_CODE, "INVALID_ORDER_ITEMS");

            observer.onError(
                Status.INVALID_ARGUMENT
                    .withDescription("Invalid items")
                    .asRuntimeException(trailers)
            );
            return;
        }

        observer.onNext(
            CreateOrderResponse.newBuilder()
                .setOrderId("order-created-in-test")
                .setState(OrderState.ORDER_STATE_CREATED)
                .build()
        );
        observer.onCompleted();
    }

    @Override
    public void getOrder(
            GetOrderRequest request,
            StreamObserver<GetOrderResponse> observer) {

        if (!request.getOrderId().equals("order-1")) {
            Metadata trailers = new Metadata();
            trailers.put(ERROR_CODE, "ORDER_NOT_FOUND");

            observer.onError(
                Status.NOT_FOUND
                    .withDescription("Order does not exist")
                    .asRuntimeException(trailers)
            );
            return;
        }

        observer.onNext(
            GetOrderResponse.newBuilder()
                .setOrderId("order-1")
                .setTenantId(request.getTenantId())
                .setState(OrderState.ORDER_STATE_CREATED)
                .build()
        );
        observer.onCompleted();
    }
}
```

Đây là fake gRPC service dùng **hợp đồng gRPC thật** nhưng không kết nối DB, và cố ý giữ dữ liệu in-memory đơn giản. Nó phù hợp kiểm status/metadata/serialization ở tầng protocol, không chứng minh persistence.

### 11.1. JUnit Jupiter lifecycle cho in-process server

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

import io.grpc.ManagedChannel;
import io.grpc.Metadata;
import io.grpc.Server;
import io.grpc.Status;
import io.grpc.StatusRuntimeException;
import io.grpc.inprocess.InProcessChannelBuilder;
import io.grpc.inprocess.InProcessServerBuilder;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutGrpcInProcessTest {

    private Server server;
    private ManagedChannel channel;
    private CheckoutServiceGrpc.CheckoutServiceBlockingStub stub;

    @BeforeEach
    void start() throws IOException {
        String name = InProcessServerBuilder.generateName();

        server = InProcessServerBuilder.forName(name)
            .directExecutor()
            .addService(new FakeCheckoutGrpcService())
            .build()
            .start();

        channel = InProcessChannelBuilder.forName(name)
            .directExecutor()
            .build();

        stub = CheckoutServiceGrpc.newBlockingStub(channel)
            .withDeadlineAfter(3, TimeUnit.SECONDS);
    }

    @AfterEach
    void stop() throws InterruptedException {
        if (channel != null) {
            channel.shutdownNow();
            channel.awaitTermination(3, TimeUnit.SECONDS);
        }
        if (server != null) {
            server.shutdownNow();
            server.awaitTermination(3, TimeUnit.SECONDS);
        }
    }

    @Test
    void validRequestReturnsCreatedStatusAndResponse() {
        CreateOrderRequest request = CreateOrderRequest.newBuilder()
            .setTenantId("tenant-A")
            .setClientReference("ref-100")
            .setIdempotencyKey("idem-100")
            .addItems(
                OrderItem.newBuilder()
                    .setProductCode("book-1")
                    .setQuantity(2)
                    .build()
            )
            .build();

        CreateOrderResponse response = stub.createOrder(request);

        assertThat(response.getOrderId())
            .isEqualTo("order-created-in-test");
        assertThat(response.getState())
            .isEqualTo(OrderState.ORDER_STATE_CREATED);
    }

    @Test
    void missingIdempotencyKeyUsesInvalidArgumentAndErrorTrailer() {
        CreateOrderRequest request = CreateOrderRequest.newBuilder()
            .setTenantId("tenant-A")
            .addItems(
                OrderItem.newBuilder()
                    .setProductCode("book-1")
                    .setQuantity(1)
                    .build()
            )
            .build();

        StatusRuntimeException error = assertThrows(
            StatusRuntimeException.class,
            () -> stub.createOrder(request)
        );

        assertThat(error.getStatus().getCode())
            .isEqualTo(Status.Code.INVALID_ARGUMENT);

        Metadata.Key<String> codeKey = Metadata.Key.of(
            "x-error-code",
            Metadata.ASCII_STRING_MARSHALLER
        );

        assertThat(error.getTrailers()).isNotNull();
        assertThat(error.getTrailers().get(codeKey))
            .isEqualTo("MISSING_IDEMPOTENCY_KEY");
    }

    @Test
    void missingOrderReturnsNotFound() {
        GetOrderRequest request = GetOrderRequest.newBuilder()
            .setTenantId("tenant-A")
            .setOrderId("no-such-order")
            .build();

        StatusRuntimeException error = assertThrows(
            StatusRuntimeException.class,
            () -> stub.getOrder(request)
        );

        assertThat(error.getStatus().getCode())
            .isEqualTo(Status.Code.NOT_FOUND);
    }
}
```

**Điều đã kiểm**: generated stub truyền request tới gRPC service, server phát response hoặc error, client quan sát đúng status/trailers, protobuf message được chuyển đúng qua in-process transport.

**Điều chưa kiểm**: HTTP/2 socket, TLS, proxy/load balancer, database transaction và messaging. `directExecutor()` giúp test đơn giản, nhưng không mô phỏng mọi đặc tính thực của thread pools, scheduling hay network; nếu test timing/streaming/concurrency, cần executor/lifecycle phù hợp.

### 11.2. Tránh khẳng định `OK` từ status của một unary response không lỗi?

Với blocking stub, nhận được response hợp lệ từ unary RPC có nghĩa client đã thấy RPC thành công theo grpc-java behavior trong điều kiện bình thường; không cần tự tạo một status object và assert `Status.OK` ở unit test giả. Khi muốn quan sát status/trailers **trực tiếp**, có thể capture trailing metadata bằng client interceptor, hoặc dùng async client call API cấp thấp nếu contract cần.

## 12. Test request metadata đi qua stub và server interceptor

Initial request metadata không nên được hardcode trong proto message nếu nó là correlation hoặc authentication context. Với grpc-java, có thể gắn metadata vào stub bằng client interceptor.

### 12.1. Gửi ASCII metadata

```java
import io.grpc.Metadata;
import io.grpc.stub.MetadataUtils;

Metadata.Key<String> REQUEST_ID = Metadata.Key.of(
    "x-request-id",
    Metadata.ASCII_STRING_MARSHALLER
);

Metadata outgoing = new Metadata();
outgoing.put(REQUEST_ID, "it-request-123");

CheckoutServiceGrpc.CheckoutServiceBlockingStub withHeaders =
    stub.withInterceptors(
        MetadataUtils.newAttachHeadersInterceptor(outgoing)
    );

CreateOrderResponse response = withHeaders.createOrder(request);
```

`request` phải hợp lệ theo `CreateOrderRequest` trong ví dụ trước. `newAttachHeadersInterceptor` là helper hữu ích trong test, còn production thường gắn tracing/auth bằng ClientInterceptor, CallCredentials hoặc framework integration phù hợp.

**Chú ý:** đây là metadata do client tự khai báo. Gửi `x-request-id` chỉ cho phép correlation; không phải bằng chứng server đã sử dụng nó. Cần assertion ở server interceptor hoặc response metadata.

### 12.2. Server interceptor đọc request ID

```java
import io.grpc.ForwardingServerCall;
import io.grpc.Metadata;
import io.grpc.ServerCall;
import io.grpc.ServerCallHandler;
import io.grpc.ServerInterceptor;
import io.grpc.Status;

final class RequestIdInterceptor implements ServerInterceptor {

    static final Metadata.Key<String> REQUEST_ID =
        Metadata.Key.of(
            "x-request-id",
            Metadata.ASCII_STRING_MARSHALLER
        );

    @Override
    public <ReqT, RespT> ServerCall.Listener<ReqT> interceptCall(
            ServerCall<ReqT, RespT> call,
            Metadata headers,
            ServerCallHandler<ReqT, RespT> next) {

        String requestId = headers.get(REQUEST_ID);

        if (requestId == null || requestId.isBlank()) {
            call.close(
                Status.INVALID_ARGUMENT.withDescription(
                    "Missing x-request-id"
                ),
                new Metadata()
            );
            return new ServerCall.Listener<ReqT>() {};
        }

        ServerCall<ReqT, RespT> wrapped =
            new ForwardingServerCall.SimpleForwardingServerCall<>(call) {

                @Override
                public void sendHeaders(Metadata responseHeaders) {
                    responseHeaders.put(REQUEST_ID, requestId);
                    super.sendHeaders(responseHeaders);
                }

                @Override
                public void close(Status status, Metadata trailers) {
                    trailers.put(REQUEST_ID, requestId);
                    super.close(status, trailers);
                }
            };

        return next.startCall(wrapped, headers);
    }
}
```

Đây là interceptor minh họa correlation ID, **không phải authentication interceptor**. Nó kiểm header có mặt và echo lại. Trong production, không phản chiếu vô điều kiện mọi metadata nhạy cảm từ client; chỉ echo những key được thiết kế và validate an toàn.

Gắn interceptor vào service trong test:

```java
server = InProcessServerBuilder.forName(name)
    .directExecutor()
    .addService(
        ServerInterceptors.intercept(
            new FakeCheckoutGrpcService(),
            new RequestIdInterceptor()
        )
    )
    .build()
    .start();
```

`ServerInterceptors.intercept(...)` tạo service definition đã bọc interceptor. Nếu nhiều interceptors cho auth, tracing, exception translation, thứ tự áp dụng có thể ảnh hưởng outcome; test bảo đảm thứ tự thực sự phù hợp.

### 12.3. Capture initial headers và trailers trên client

```java
import java.util.concurrent.atomic.AtomicReference;

import io.grpc.Channel;
import io.grpc.ClientInterceptors;
import io.grpc.Metadata;
import io.grpc.stub.MetadataUtils;

AtomicReference<Metadata> responseHeaders =
    new AtomicReference<>();
AtomicReference<Metadata> responseTrailers =
    new AtomicReference<>();

Metadata outgoing = new Metadata();
outgoing.put(RequestIdInterceptor.REQUEST_ID, "it-123");

Channel decoratedChannel = ClientInterceptors.intercept(
    channel,
    MetadataUtils.newAttachHeadersInterceptor(outgoing),
    MetadataUtils.newCaptureMetadataInterceptor(
        responseHeaders,
        responseTrailers
    )
);

CheckoutServiceGrpc.CheckoutServiceBlockingStub decoratedStub =
    CheckoutServiceGrpc.newBlockingStub(decoratedChannel)
        .withDeadlineAfter(3, TimeUnit.SECONDS);

CreateOrderResponse result = decoratedStub.createOrder(
    validRequest
);

assertThat(result.getOrderId()).isNotBlank();

assertThat(responseHeaders.get()).isNotNull();
assertThat(responseHeaders.get().get(
    RequestIdInterceptor.REQUEST_ID
)).isEqualTo("it-123");

assertThat(responseTrailers.get()).isNotNull();
assertThat(responseTrailers.get().get(
    RequestIdInterceptor.REQUEST_ID
)).isEqualTo("it-123");
```

Khung này giả định server đã gắn `RequestIdInterceptor` như trên và `validRequest` thỏa điều kiện trong `FakeCheckoutGrpcService`. `MetadataUtils.newCaptureMetadataInterceptor` có trong grpc-java version phù hợp; việc capture hai metadata objects qua `AtomicReference` trong cùng test chỉ dành cho call được quan sát rõ. Nếu dùng cùng interceptor cho **nhiều concurrent calls**, các reference chung có thể bị ghi đè; cần capture riêng từng call hoặc thiết kế client interceptor gắn correlation phù hợp.

### 12.4. Metadata trả về khi lỗi

Khi server phát `onError(Status.NOT_FOUND.asRuntimeException(trailers))`, client bắt `StatusRuntimeException` và đọc `getTrailers()`. Có thể capture metadata bằng interceptor, nhưng với error trailer đơn giản, `getTrailers()` thường đủ.

Không assert initial response metadata luôn xuất hiện: có những lỗi đến từ interceptor/auth trước khi server gửi initial headers, hoặc transport lỗi trước khi nhận header. Contract cần phân biệt trường nào **bắt buộc kể cả với error** và trường nào chỉ dành cho success.

## 13. Kiểm binary metadata và size/encoding

gRPC metadata ASCII khác protobuf string, binary metadata dùng `-bin`:

```java
Metadata.Key<byte[]> CONTEXT_KEY = Metadata.Key.of(
    "x-context-bin",
    Metadata.BINARY_BYTE_MARSHALLER
);

byte[] bytes = new byte[] { 1, 2, 3, 4 };

Metadata requestMetadata = new Metadata();
requestMetadata.put(CONTEXT_KEY, bytes);

assertThat(requestMetadata.get(CONTEXT_KEY))
    .containsExactly(1, 2, 3, 4);
```

Đoạn code trên chỉ kiểm `Metadata` object cục bộ; để kiểm transport thật, gắn nó vào stub và assert server nhận đúng bytes qua interceptor. Không base64 encode thủ công thêm một lần nếu library đã xử lý gRPC binary metadata wire representation; tương tự, không giả định metadata ASCII là một nơi an toàn để gửi arbitrary Unicode hoặc binary data.

### 13.1. Metadata có giới hạn

Các HTTP/2/gRPC servers thường đặt giới hạn kích thước header metadata; chi tiết phụ thuộc transport/proxy/configuration. Nếu gửi một JSON payload lớn vào `x-debug-context`, RPC có thể fail trước business logic. Test nên kiểm giới hạn và thông báo lỗi ở layer thích hợp khi hệ thống cần policy này, không in payload lớn vào CI logs.

### 13.2. Request ID không nên mang dữ liệu nhạy cảm

Correlation ID nên là token ngắn, không có PII, và có format được kiểm soát. Tránh dùng email, số tài khoản hoặc session token làm metadata key/value chỉ để thuận tiện log. Nếu cần truyền `authorization`, phải dùng TLS/transport phù hợp và xử lý logging redaction.

## 14. Test auth và tenant metadata qua server interceptor

Một số hệ thống truyền token ở `authorization`; interceptor xác minh token, trích xuất principal, rồi gắn identity vào gRPC `Context` cho handler.

Quy tắc:

- Không cho rằng `x-tenant-id` tự chứng minh user thuộc tenant đó.
- Xác định sự khác nhau giữa `UNAUTHENTICATED` (thiếu/sai identity) và `PERMISSION_DENIED` (identity hợp lệ nhưng không được phép).
- Với test in-process, có thể gắn fake authentication verifier để kiểm policy; với test integration thật, dùng verifier/credential chain phù hợp.
- Đừng log raw Bearer token hoặc secrets trong metadata dump.
- Nếu auth diễn ra ở gateway, cần một test **qua gateway thật** để bảo vệ đường đó, không chỉ gọi server trong-process.

### 14.1. Gắn principal vào Context

Ví dụ conceptual interceptor:

```java
static final Context.Key<String> PRINCIPAL =
    Context.key("authenticated-principal");

@Override
public <ReqT, RespT> ServerCall.Listener<ReqT> interceptCall(
        ServerCall<ReqT, RespT> call,
        Metadata headers,
        ServerCallHandler<ReqT, RespT> next) {

    String token = headers.get(AUTHORIZATION_KEY);

    String principal = authVerifier.verifyAndExtractPrincipal(token);

    if (principal == null) {
        call.close(
            Status.UNAUTHENTICATED.withDescription(
                "Invalid credentials"
            ),
            new Metadata()
        );
        return new ServerCall.Listener<ReqT>() {};
    }

    Context context = Context.current()
        .withValue(PRINCIPAL, principal);

    return Contexts.interceptCall(
        context, call, headers, next
    );
}
```

Đây là **pseudocode có định hướng**: `AUTHORIZATION_KEY` và `authVerifier` phải được khai báo/inject an toàn, exception verification cần được bắt/ánh xạ thành `UNAUTHENTICATED` thay vì lộ stack trace, và token validation phải có thời hạn/chữ ký/issuer/audience/permissions theo hệ thống.

Test nên assert identity được truyền tới handler, quyền tenant được kiểm tại boundary thực, và client không nhận thông tin nhạy cảm khi bị từ chối.

### 14.2. Ma trận auth/status tối thiểu

| Input | Server behavior | Expected status |
|---|---|---|
| Không có credentials | Không chạy business operation | `UNAUTHENTICATED` |
| Token sai chữ ký/hết hạn | Không đọc dữ liệu nhạy cảm | `UNAUTHENTICATED` |
| Token hợp lệ, không có quyền tenant | Không lộ resource tenant khác | `PERMISSION_DENIED` hoặc policy phù hợp |
| Token hợp lệ, order của tenant đúng | Trả response và audit theo contract | `OK` |
| Token hợp lệ, order không tồn tại | Không lộ thông tin ngoài policy | `NOT_FOUND` |
| Request ID thiếu nhưng policy bắt buộc | Trả lỗi rõ ràng | `INVALID_ARGUMENT` hoặc contract tương ứng |

Không biến một auth test thành test network/TLS nếu verifier là mock, và không tuyên bố test đã kiểm JWT signature nếu mock verifier luôn trả principal.

## 15. Status mapping từ exception của service và database

Một gRPC adapter tốt không cho internal exceptions rò rỉ thành status tùy ý. Ví dụ:

| Lỗi nội bộ | Status dự kiến theo contract | Điều cần kiểm thêm |
|---|---|---|
| Validation lỗi | `INVALID_ARGUMENT` | Error details/trailers công khai |
| Không tìm thấy order | `NOT_FOUND` | Không lộ resource ngoài tenant |
| Business key đã tồn tại | `ALREADY_EXISTS` | Idempotent behavior theo policy |
| Order đã cancel không thể thanh toán | `FAILED_PRECONDITION` | Committed state không đổi |
| Optimistic concurrency conflict | `ABORTED` hoặc `FAILED_PRECONDITION` theo semantics | Retry policy có idempotency |
| PostgreSQL tạm không sẵn | `UNAVAILABLE` hoặc status quy định | Không làm mất/trùng transaction |
| Bug bất ngờ | `INTERNAL` | Không lộ SQL/stack trace |

Ví dụ adapter xử lý domain error:

```java
try {
    Order order = orderService.create(request);

    observer.onNext(toResponse(order));
    observer.onCompleted();
} catch (InvalidOrderException ex) {
    observer.onError(
        Status.INVALID_ARGUMENT
            .withDescription("Invalid order request")
            .asRuntimeException()
    );
} catch (OrderConflictException ex) {
    observer.onError(
        Status.ALREADY_EXISTS
            .withDescription("Order reference already exists")
            .asRuntimeException()
    );
} catch (Exception ex) {
    log.error("CreateOrder failed; requestId={}", requestId, ex);
    observer.onError(
        Status.INTERNAL
            .withDescription("Internal service error")
            .asRuntimeException()
    );
}
```

Đây là khung minh họa; trong code thực nên gom error mapping ở boundary đã được thiết kế, giữ domain exception types và gRPC status ổn định, không đẩy `StatusRuntimeException` lẫn `onCompleted` cho cùng call. Không catch rồi trả `OK`/empty response khi database đã fail trừ khi fallback là một phần contract rõ ràng.

### 15.1. Kiểm không có side effect khi request invalid

Một gRPC test:

```java
StatusRuntimeException error = assertThrows(
    StatusRuntimeException.class,
    () -> stub.createOrder(
        CreateOrderRequest.newBuilder()
            .setTenantId(tenantId)
            .setClientReference(ref)
            .build()
    )
);

assertThat(error.getStatus().getCode())
    .isEqualTo(Status.Code.INVALID_ARGUMENT);
```

Nếu mục tiêu là integration từ RPC vào DB, cần thêm:

```java
Long committedRows = jdbc.queryForObject(
    "SELECT COUNT(*) FROM purchase_orders "
        + "WHERE tenant_id = ? AND external_ref = ?",
    Long.class,
    tenantId,
    ref
);

assertThat(committedRows).isZero();
```

Không chỉ assert lỗi ở client; server có thể đã ghi một phần trước khi mapping exception. Query committed state bên ngoài transaction đang lỗi giúp kiểm side effect theo contract.

## 16. Kiểm server streaming: onNext, terminal và cancel

Giả sử `WatchOrderEvents` trả `OrderEvent` liên tục hoặc hữu hạn. Với async stub và `StreamObserver`, test có thể gom item và chờ terminal signal một cách hữu hạn.

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

List<OrderEvent> events = new CopyOnWriteArrayList<>();
AtomicReference<Throwable> terminalError =
    new AtomicReference<>();
CountDownLatch terminal = new CountDownLatch(1);

CheckoutServiceGrpc.CheckoutServiceStub async =
    CheckoutServiceGrpc.newStub(channel)
        .withDeadlineAfter(3, TimeUnit.SECONDS);

async.watchOrderEvents(
    WatchOrderRequest.newBuilder()
        .setTenantId("tenant-A")
        .setOrderId("order-1")
        .build(),
    new StreamObserver<OrderEvent>() {
        @Override
        public void onNext(OrderEvent event) {
            events.add(event);
        }

        @Override
        public void onError(Throwable error) {
            terminalError.set(error);
            terminal.countDown();
        }

        @Override
        public void onCompleted() {
            terminal.countDown();
        }
    }
);

assertThat(terminal.await(3, TimeUnit.SECONDS)).isTrue();
assertThat(terminalError.get()).isNull();
assertThat(events).hasSize(2);
assertThat(events.get(0).getState())
    .isEqualTo(OrderState.ORDER_STATE_CREATED);
assertThat(events.get(1).getState())
    .isEqualTo(OrderState.ORDER_STATE_PAID);
```

Ví dụ giả định server stream **hữu hạn** và phát đúng hai events. Nếu API stream vô hạn, không được đợi `onCompleted`; phải nhận n item cần thiết rồi cancel call bằng API có khả năng cancellation (`ClientResponseObserver`/`ClientCallStreamObserver` hoặc `Context.CancellableContext` theo thiết kế client), sau đó kiểm cleanup.

### 16.1. Flow control và backpressure

gRPC streaming có flow control ở transport/runtime; không nên cho rằng gọi `observer.onNext` đồng nghĩa bytes đã đi tới client hoặc consumer downstream đã xử lý. Khi cần kiểm producer không vượt demand/buffer, dùng API kiểm soát readiness/manual flow control phù hợp của grpc-java, với giới hạn bộ nhớ và timeout rõ.

Một test chỉ gom danh sách events không đủ để đo backpressure, throughput hoặc memory pressure của stream lớn. Test performance và network fault cần môi trường riêng.

### 16.2. Một stream có một terminal signal

Trong một RPC hợp lệ, stream kết thúc bằng `onCompleted()` hoặc `onError(...)` theo hợp đồng observer. Đừng gọi cả hai, đừng gửi `onNext` sau terminal và đừng bỏ hẳn terminal nếu stream được định nghĩa hữu hạn. Test cần kiểm các đường kết thúc khác nhau chứ không chỉ danh sách item.

## 17. Rich error details và contract versioning

Khi chỉ có `Status.Code` và mô tả ngắn là chưa đủ, một số hệ thống dùng `google.rpc.Status` cùng `Any` details và các standard details như `BadRequest`, `ErrorInfo`, `RetryInfo`, tùy client/server ecosystem.

Cần phân biệt:

- `io.grpc.Status`: biểu diễn code/description/cause phía grpc-java.
- `google.rpc.Status`: protobuf message giàu thông tin, có `details`.
- `io.grpc.protobuf.StatusProto`: helper chuyển đổi giữa rich status protobuf và gRPC status exception nếu dependency/version phù hợp.

Khi công bố rich error contract, test nên kiểm **type URL, field violations, domain reason, retry delay** và backward compatibility; không chỉ parse câu `grpc-message`. Các details là protobuf schema nên cũng phải tuân thủ quy tắc field numbers/versioning và không chứa thông tin nhạy cảm.

### 17.1. Không dựa vào `grpc-message` làm machine-readable error code

`grpc-message` có encoding/transport semantics và mô tả dành cho con người. Đừng phân nhánh nghiệp vụ dựa trên text `"Order does not exist"`. Dùng `Status.Code` và machine-readable error details/trailers đã công bố.

### 17.2. Error details qua proxy có thể thay đổi

Không phải mọi gateway/transcoder giữ nguyên binary trailers/rich error details. Nếu client thật đi qua Envoy/API gateway, cần test đường đó để xác minh `grpc-status`, custom metadata, auth và retry behavior đã được forward đúng. In-process test không bảo vệ cấu hình proxy.

## 18. Kiểm gRPC qua socket thật với Spring Boot và PostgreSQL Testcontainers

Để xác minh ranh giới **generated client stub → HTTP/2 transport → gRPC handler thật → service thật → PostgreSQL**, cần mở server port và kết nối channel thật, thay vì chỉ dùng `InProcessServerBuilder`. Dự án phải có gRPC transport implementation (ví dụ `grpc-netty-shaded`), service được Spring quản lý và datasource PostgreSQL thực.

### 18.1. Kiến trúc bài integration test

```mermaid
flowchart LR
    TEST["JUnit Jupiter"] --> STUB["Generated blocking stub"]
    STUB --> NET["ManagedChannel + HTTP/2 localhost"]
    NET --> SERVER["gRPC Server port 0"]
    SERVER --> ADAPTER["Spring CheckoutGrpcService bean"]
    ADAPTER --> BUSINESS["OrderService @Transactional"]
    BUSINESS --> REPO["JPA / JdbcTemplate"]
    REPO --> PG[("PostgreSQL Testcontainers")]
    BUSINESS --> OUT["OutboxWriter"]
    OUT --> PG
```

Chọn `ServerBuilder.forPort(0)` để hệ điều hành cấp cổng động, tránh hai CI workers cùng cố dùng port 9090. Sau `server.start()`, lấy `server.getPort()` để tạo channel. Client sử dụng `usePlaintext()` **chỉ cho HTTP/2 cục bộ trong test**; production phải dùng TLS/credentials theo kiến trúc bảo mật.

### 18.2. Test với Spring TestContext và dynamic PostgreSQL connection

Giả sử:

- `CheckoutApplication` là Spring Boot root.
- `CheckoutGrpcService` là Spring bean kế thừa `CheckoutServiceGrpc.CheckoutServiceImplBase`.
- Service delegate sang business `OrderService` Spring-managed.
- Application dùng Flyway/Liquibase tạo bảng `purchase_orders` và có JDBC driver PostgreSQL.
- Một request hợp lệ tạo order với `id` UUID, `tenant_id` UUID, `external_ref` text.
- Các phụ thuộc ngoài khác (payment/broker) được cấu hình theo ranh giới test, không gửi request production.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import io.grpc.ManagedChannel;
import io.grpc.ManagedChannelBuilder;
import io.grpc.Server;
import io.grpc.ServerBuilder;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class CheckoutGrpcPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("checkout_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired
    CheckoutServiceGrpc.CheckoutServiceImplBase grpcService;

    @Autowired
    JdbcTemplate jdbc;

    private Server grpcServer;
    private ManagedChannel channel;

    @BeforeEach
    void startGrpcServer() throws IOException {
        grpcServer = ServerBuilder.forPort(0)
            .addService(grpcService)
            .build()
            .start();

        channel = ManagedChannelBuilder
            .forAddress("127.0.0.1", grpcServer.getPort())
            .usePlaintext() // Chỉ localhost integration test.
            .build();
    }

    @AfterEach
    void stopGrpcServer() throws InterruptedException {
        if (channel != null) {
            channel.shutdownNow();
            channel.awaitTermination(5, TimeUnit.SECONDS);
        }
        if (grpcServer != null) {
            grpcServer.shutdownNow();
            grpcServer.awaitTermination(5, TimeUnit.SECONDS);
        }
    }

    @Test
    void grpcCreateOrderCommitsRealPostgresRow() {
        UUID tenantId = UUID.randomUUID();
        String ref = "it-" + UUID.randomUUID();
        String idempotencyKey = "idem-" + UUID.randomUUID();

        CreateOrderRequest request =
            CreateOrderRequest.newBuilder()
                .setTenantId(tenantId.toString())
                .setClientReference(ref)
                .setIdempotencyKey(idempotencyKey)
                .addItems(
                    OrderItem.newBuilder()
                        .setProductCode("book-1")
                        .setQuantity(2)
                        .build()
                )
                .build();

        CreateOrderResponse response =
            CheckoutServiceGrpc.newBlockingStub(channel)
                .withDeadlineAfter(10, TimeUnit.SECONDS)
                .createOrder(request);

        UUID orderId = UUID.fromString(response.getOrderId());

        assertThat(response.getState())
            .isEqualTo(OrderState.ORDER_STATE_CREATED);

        Long committed = jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_orders "
                + "WHERE id = ? AND tenant_id = ? "
                + "AND external_ref = ?",
            Long.class,
            orderId,
            tenantId,
            ref
        );

        assertThat(committed).isEqualTo(1L);
    }
}
```

**Đây là khung tích hợp có giả định**, không phải một bài Java độc lập nếu thiếu generated protobuf sources, domain entities, migration, beans, driver và cấu hình gRPC service. Đường SQL, tên bảng và Spring Boot properties phải được điều chỉnh theo schema thật.

**Chứng minh nếu cấu hình đúng:**

- Client sử dụng generated stub, serialization và local TCP/HTTP/2 transport thật.
- Spring bean gRPC handler thực được đăng ký trên server.
- Business service/repository kết nối PostgreSQL container.
- Unary RPC hoàn tất và query JDBC độc lập nhìn thấy order đã commit theo contract.

**Chưa chứng minh:**

- TLS/ALPN, ingress, mTLS, auth của production nếu chỉ dùng plaintext local.
- Broker đã nhận event nếu test không kiểm broker.
- Event async/consumer đã xử lý order.
- Transaction nhiều statement rollback nguyên tử chỉ từ một test success.
- Mọi dữ liệu của worker khác đều được cô lập nếu vẫn dùng shared DB/Redis ngoài container.

### 18.3. Committed state phải khác với persistence context đang mở

`@Transactional` trên method **JUnit test** có thể khiến assertion đọc dữ liệu chưa commit hoặc tạo ranh giới khác production. Khi mục tiêu là chứng minh create đã commit, không bọc toàn bộ test trong transaction rollback mặc định. Gọi service qua Spring bean/proxy, chờ RPC kết thúc, rồi đọc trên connection/transaction độc lập.

Nếu server handler tự tạo thread/async continuation hoặc gọi service không qua Spring proxy, transaction boundary có thể khác kỳ vọng; phải xác minh configuration thực tế. `save()` của JPA không đồng nghĩa `COMMIT`, và `flush()` cũng chưa phải bằng chứng transaction đã hoàn tất thành công.

### 18.4. Kiểm error gRPC cùng absence of committed side effect

Test negative quan trọng:

```java
String ref = "it-" + UUID.randomUUID();
UUID tenantId = UUID.randomUUID();

CreateOrderRequest invalid = CreateOrderRequest.newBuilder()
    .setTenantId(tenantId.toString())
    .setClientReference(ref)
    .setIdempotencyKey("idem-" + UUID.randomUUID())
    .addItems(
        OrderItem.newBuilder()
            .setProductCode("book-1")
            .setQuantity(0)
            .build()
    )
    .build();

StatusRuntimeException error = assertThrows(
    StatusRuntimeException.class,
    () -> blockingStub.createOrder(invalid)
);

assertThat(error.getStatus().getCode())
    .isEqualTo(Status.Code.INVALID_ARGUMENT);

Long rows = jdbc.queryForObject(
    "SELECT COUNT(*) FROM purchase_orders "
        + "WHERE tenant_id = ? AND external_ref = ?",
    Long.class,
    tenantId,
    ref
);

assertThat(rows).isZero();
```

Ví dụ này giả định `blockingStub` đã được xây dựng từ channel network của test và `jdbc` trỏ đúng PostgreSQL container. Nó kiểm **terminal status lẫn database side effect**. Không ghi nhận thành công chỉ vì client nhận lỗi như mong đợi: ứng dụng có thể đã lưu một phần order rồi mới trả error.

## 19. Deadline, kết quả commit không chắc chắn và idempotency

Một tình huống thường gặp: client bị `DEADLINE_EXCEEDED` nhưng PostgreSQL đã commit. Cần test idempotency theo logical request và query committed state.

```text
T0 Client CreateOrder(tenant-A, idem-123)
T1 Server INSERT order + outbox
T2 PostgreSQL COMMIT
T3 Client deadline hết khi response chưa tới
T4 Client retry CreateOrder(tenant-A, idem-123)
T5 Server tìm existing result theo idempotency key
T6 Không tạo order thứ hai
```

### 19.1. Kịch bản cần kiểm

1. Fixture có tenant/externalRef/idempotencyKey riêng cho test invocation.
2. Tạo một call mà response bị trễ hoặc ngắt kết nối **sau khi commit** bằng test hook/transport fault có kiểm soát.
3. Quan sát client nhận status phù hợp, có thể là `DEADLINE_EXCEEDED` hoặc `UNAVAILABLE` theo failure mode.
4. Gọi lại với **cùng idempotency key**.
5. Query committed database state: đúng một logical order, không có duplicate outbox theo contract.
6. Kiểm response retry có dùng đúng ID/state cũ hay không.
7. Cleanup theo ownership; không xóa dữ liệu worker khác.

Không cố ép điều kiện bằng `Thread.sleep(100)` trong service thực vì CI scheduling không xác định. Dùng barrier/latch/test hook để biết giao dịch đã commit rồi mới can thiệp transport/response, nếu hệ thống cho phép. Gắn timeout và log correlation ID.

### 19.2. Retry policy phải gắn với semantic RPC

Một unary read-only `GetOrder` có thể retry trong một số lỗi transient nếu deadline còn đủ. Một create/payment operation có thể gây side effect, vì vậy retry chỉ an toàn khi server có cơ chế idempotency theo contract và xử lý duplicate. `UNAVAILABLE` không tự động có nghĩa “server chắc chắn chưa chạy request”.

### 19.3. Cần truyền deadline xuống dependency như thế nào?

Client deadline nên được phân bổ/truyền vào downstream calls theo thiết kế. Khi server gọi một payment service hoặc gRPC service khác mà không truyền deadline, upstream client có thể đã hủy nhưng downstream vẫn tiếp tục tải hoặc ghi side effect.

Test tích hợp cần phân biệt:

- Client deadline đã hết và status nhận được.
- Server handler có thấy cancellation không.
- Downstream call có dừng/hạn thời gian không.
- PostgreSQL transaction đã commit hay rollback.
- Idempotency/reconciliation có bảo toàn invariant sau retry không.

## 20. Test protobuf compatibility giữa hai phiên bản ứng dụng

Một schema thay đổi có thể compile được nhưng vẫn phá client cũ vì thay đổi **ý nghĩa field**, required-by-business validation hoặc status mapping.

### 20.1. Loại thay đổi nên kiểm

| Thay đổi protobuf | Rủi ro | Test đề xuất |
|---|---|---|
| Thêm field number mới | Client cũ không hiểu field | Client cũ parse response server mới |
| Xóa field rồi reuse number | Wire bị diễn giải sai | Schema compatibility gate, reserved numbers |
| Đổi kiểu field | Wire compatibility tùy type, có thể mất data | Golden messages và compatibility tooling |
| Thêm enum numeric value | Client cũ không hiểu variant | Unknown enum handling |
| Đổi enum numeric value | Client cũ hiểu sai semantic | Block breaking change |
| Thêm `optional`/đổi presence | Default/absent semantics khác | Test `has...()` và request validation |
| Đổi tên service/method | RPC path thay đổi | Old stub gọi new server |
| Thêm validation bắt buộc cho field mới | Old clients thiếu field bị từ chối | Cross-version request tests |
| Thay status/error detail contract | Client retry/error mapping khác | Golden error/status tests |
| Thay metadata auth/tenant policy | Client cũ bị từ chối | Client compatibility matrix |

### 20.2. Golden wire fixtures có ích khi nào?

Có thể lưu **binary payload được tạo bằng phiên bản client cũ** làm test fixture rồi parse bằng classes version mới, hoặc tạo payload từ hai generated schemas trong mô-đun test được cấu hình tránh class-name collision. Khi làm vậy cần kiểm:

- Field values giữ ý nghĩa theo contract.
- Unknown enum/fields không gây lỗi ứng dụng nếu policy cho phép.
- Required-by-business validation tương thích với data cũ.
- Không dựa vào byte-for-byte equality của toàn serialized output khi không được hợp đồng yêu cầu.

Không đổi field number hoặc dựa vào field name để giải thích wire binary. Dùng công cụ schema-breaking-check trong CI khi có hệ sinh thái hỗ trợ, nhưng vẫn cần integration tests cho semantic compatibility.

### 20.3. Proto3 unknown enum

Client cũ có thể gặp enum numeric value được server mới phát mà nó chưa biết. Generated Java có thể biểu diễn giá trị không nhận diện qua API tương ứng như `UNRECOGNIZED` hoặc raw value. Không viết application `switch` giả định mọi enum đều nằm trong những giá trị đã có; hãy định nghĩa fallback hoặc error policy.

## 21. Kiểm messaging/outbox sau gRPC

Một `CreateOrder` gRPC có thể commit order và outbox record trong một PostgreSQL transaction, rồi một publisher gửi event tới broker.

```mermaid
sequenceDiagram
    participant C as gRPC Client
    participant S as CheckoutGrpcService
    participant DB as PostgreSQL
    participant P as Outbox Publisher
    participant MQ as Broker
    participant R as Consumer
    C->>S: CreateOrder(idem-123)
    S->>DB: BEGIN / INSERT order / INSERT outbox
    S->>DB: COMMIT
    S-->>C: Response + OK
    P->>DB: Read committed outbox
    P->>MQ: Publish OrderCreated
    MQ->>R: Deliver event
    R->>R: Apply idempotent side effect
```

Các mốc cần tách:

| Mốc | Ý nghĩa | Test |
|---|---|---|
| gRPC trả `OK` | Client nhận RPC success | Stub assertion |
| PostgreSQL commit | Order và outbox rows thực sự tồn tại | JDBC/repository đọc độc lập |
| Broker ack | Broker chấp nhận event theo API | Producer/broker integration |
| Consumer processed | Downstream state đạt kết quả cuối | Poll state theo eventId/correlationId |
| Retry/duplicate | Một logical effect theo contract | Reuse eventId khi giả lập duplicate |

**Không suy** từ `CreateOrderResponse` thành công rằng consumer đã xử lý event. Ngược lại, nếu gRPC trả `DEADLINE_EXCEEDED`, outbox event có thể đã được publish nếu transaction trước đó đã commit.

Để chờ consumer, dùng bounded polling (ví dụ Awaitility), không dùng fixed sleep. Seed event ID riêng cho mỗi test invocation; khi cố ý test duplicate delivery, gửi **cùng logical event ID** hai lần trong scenario đó.

## 22. Test TLS, gateway, proxy và network failures ở đúng tầng

In-process server bỏ qua HTTP/2 socket và TLS, nên không phát hiện:

- TLS certificate chain/hostname verification.
- mTLS identity và quyền của client certificate.
- ALPN và HTTP/2 compatibility qua load balancer.
- Request/response metadata bị gateway loại hoặc đổi.
- Deadline propagation qua gateway.
- Server reflection/health checks nếu deployment yêu cầu.
- Max message sizes, compression và flow-control behavior trên network thực.
- gRPC-Web hoặc HTTP/JSON transcoding status translation.
- HTTP/2 connection reset/GOAWAY và retry behavior.

### 22.1. Tầng kiểm thử đề xuất

**Local network test**: server/channel kết nối TCP localhost để bảo vệ generated stub, protobuf serialization, gRPC status/trailers và transport behavior cơ bản. Có thể dùng self-signed test cert khi contract cần TLS.

**Deployment smoke**: client thật kết nối endpoint môi trường deploy với credential/cert do test cấp, kiểm DNS, proxy, ALPN, auth và deadline.

**Fault injection**: ngắt network sau commit, restart server trong long-running stream, hoặc hạn chế metadata size; chạy trên môi trường riêng có quyền sở hữu, không phá shared CI.

### 22.2. Tránh làm test dễ flaky chỉ để “realistic”

Không cần tất cả business validation tests đi qua TLS gateway production-like; nhóm unit/in-process nhanh có thể bảo vệ status/metadata logic tốt hơn với ít chi phí. Duy trì vài bài end-to-end quan trọng với timeout, tracing, readiness và test fixtures rõ, tránh phụ thuộc internet/public service không kiểm soát.

## 23. Ma trận test contract gRPC/status/metadata

| ID | Tình huống | Công cụ/tầng | Kỳ vọng |
|---|---|---|---|
| G01 | Protobuf encode/decode Unicode | Generated message/JUnit | Giữ đúng giá trị |
| G02 | Proto3 optional absent/empty | Generated message | `has...()` phân biệt |
| G03 | Field number compatibility | Schema gate/golden wire | Không đổi semantic |
| G04 | Unary thành công | In-process stub | Response đúng, `OK` |
| G05 | Request quantity 0 | In-process/network | `INVALID_ARGUMENT`, không ghi DB |
| G06 | Get order không tồn tại | In-process/network | `NOT_FOUND` |
| G07 | Trùng business key | PostgreSQL integration | `ALREADY_EXISTS`/contract, invariant DB |
| G08 | Order sai state | Application integration | `FAILED_PRECONDITION` |
| G09 | Thiếu auth | Interceptor | `UNAUTHENTICATED` |
| G10 | Khác tenant sau auth | Auth + DB | `PERMISSION_DENIED` hoặc policy |
| G11 | Request ID metadata | Stub → server interceptor | Giá trị nhận đúng |
| G12 | Initial response metadata | Capture interceptor | Header công bố đúng |
| G13 | Error trailer | Client exception | `x-error-code` đúng |
| G14 | Binary metadata | Client ↔ server | Bytes/encoding đúng |
| G15 | Metadata size vượt ngưỡng | Network/gateway | Lỗi theo cấu hình |
| G16 | Deadline hết trước hoàn tất | Network/test hooks | `DEADLINE_EXCEEDED`/policy |
| G17 | Timeout sau DB commit | Service + PostgreSQL | Retry cùng key không nhân đôi |
| G18 | Client cancel server-stream | Async stub | Cancel, resource cleanup |
| G19 | Server-stream hữu hạn | Async StreamObserver | Đúng items/order/terminal |
| G20 | Client-stream/bidi-stream | Async stub | Aggregate/half-close/error theo contract |
| G21 | gRPC HTTP/2 local port động | Network stub | Không phụ thuộc port cố định |
| G22 | Client cũ ↔ server mới | Compatibility | Field/status/meta được hỗ trợ |
| G23 | Transaction rollback | PostgreSQL Testcontainers | Không có committed row trái contract |
| G24 | Outbox/broker | DB + broker Testcontainers | Event đến consumer đúng correlation |
| G25 | Hai CI workers | Fixture isolation | Không trùng tenant/ref/idempotency |
| G26 | Server TLS/gateway | Deployment smoke | Auth/ALPN/metadata đúng |
| G27 | Server unavailable | Fault injection | `UNAVAILABLE` và retry policy |
| G28 | Internal exception | Server error mapper | `INTERNAL` không lộ secret |
| G29 | Unknown enum value | Schema test | Fallback/error policy đúng |
| G30 | Parallel streaming | Network streaming test | Không trộn events giữa calls |

**Ưu tiên theo risk**: bắt đầu từ G01–G14 cho contract cơ bản, chọn một số G17–G24 cho integration nhiều tầng, và chỉ triển khai G25–G30 theo hạ tầng/rủi ro thực. Không biến mỗi case validation thành full broker/PostgreSQL test nếu kiểm hẹp đã đủ.

## 24. Những lỗi thường khiến test xanh giả

| Anti-pattern | Vì sao sai | Cách cải thiện |
|---|---|---|
| Test gọi thẳng domain service nhưng đặt tên gRPC IT | Bỏ qua protobuf/stub/interceptor | Dùng generated stub + server thật/in-process |
| Dùng HTTP status để assert gRPC error | Lỗi RPC ở `grpc-status` | Assert `Status.Code` |
| Chỉ assert `assertThrows(Exception.class)` | Không kiểm error contract | Assert đúng `StatusRuntimeException`/code |
| Assert toàn `grpc-message` | Message dễ đổi, có thể leak internal | Assert code/error details machine-readable |
| Bỏ qua trailers | Không kiểm error code/correlation | Đọc `getTrailers()` hoặc interceptor |
| Coi request metadata là đã auth | Client có thể tự đặt tenant | Token validation + authorization |
| Gửi binary bằng ASCII metadata | Encoding sai hoặc invalid | Key `-bin` và binary marshaller |
| Không có deadline | RPC treo làm CI không kết thúc | `withDeadlineAfter` phù hợp |
| Retry create sau timeout với key mới | Có thể tạo duplicate | Idempotency key giữ nguyên |
| Chỉ kiểm RPC `OK` | Chưa chứng minh commit/data | Query PostgreSQL committed state |
| Test DB dưới `@Transactional` rollback rồi gọi đã kiểm commit | Commit không xảy ra | Service transaction riêng, đọc độc lập |
| Tạo `.proto` mới thay số field | Breaking wire changes | Giữ field numbers, reserved |
| Chỉ test server mới với client mới | Không phát hiện mixed-version deployment | Old/new compatibility tests |
| In-process test tuyên bố kiểm TLS/proxy | Không có socket/gateway | Network/deployment smoke |
| `Thread.sleep` chờ streaming | Flaky và không kiểm terminal | CountDownLatch/timeout/cancel |
| Không shutdown channel/server | Thread/resource leaks | `@AfterEach` có deadline |
| Dùng cố định port 9090 | Xung đột CI workers | `ServerBuilder.forPort(0)` |
| Dùng cùng tenant/ref/idempotency key trong mọi test | Trùng committed rows/events | Per-invocation UUID |
| Nhầm `CANCELLED` nghĩa là DB rollback | Side effect có thể đã commit | Query state và reconciliation |
| Bỏ qua metadata capture khi calls song song | AtomicReference dùng chung bị ghi đè | State/capture theo call |
| Dùng mock PostgreSQL để khẳng định native SQL đúng | Không có DB engine thực | Testcontainers với migration thật |

## 25. Quy trình chẩn đoán lỗi gRPC integration trên CI

### 25.1. Bắt đầu từ status và correlation ID

Khi test báo `StatusRuntimeException`, xác định:

1. `Status.Code` cụ thể, không chỉ exception message.
2. Request method/service full name và build/proto schema version.
3. Deadline và thời điểm của call.
4. Request/response metadata keys được phép ghi log, không lộ values nhạy cảm.
5. Error trailers/rich details nếu có.
6. Server log với correlation ID và kết quả auth/validation.
7. Database/outbox committed state theo ID test.
8. Transport/TLS/proxy nếu in-process test xanh mà network test đỏ.

### 25.2. Bảng triệu chứng

| Triệu chứng | Khả năng cao | Cần kiểm |
|---|---|---|
| `UNIMPLEMENTED` khi client gọi | Server chưa đăng ký service/method hoặc routing sai | Proto package/service name, registry, proxy |
| `INVALID_ARGUMENT` với request “đúng” | Presence/default/validation khác kỳ vọng | Field numbers, optional, server validation |
| `UNAUTHENTICATED` chỉ trên CI | Thiếu auth metadata/token/cert | Interceptor, secret config, clock, TLS |
| `PERMISSION_DENIED` một số tenants | Authorization sai scope | Principal và tenant mapping |
| `NOT_FOUND` nhưng DB có row | Sai tenant/datasource/transaction visibility | DB URL, committed row, tenant |
| `DEADLINE_EXCEEDED` khi CI tải cao | Budget nhỏ, DB/threads/connection slow | Deadline, metrics, resource |
| `UNAVAILABLE` ngẫu nhiên | Server lifecycle/port/gateway/network | Start readiness, channel, proxy |
| Missing trailers | Error trước interceptor hoặc proxy strip | Capture cả initial/trailing; transport |
| Duplicate order sau retry | Idempotency thiếu hoặc key khác | DB unique constraint, request key |
| Message parse sai | Schema/codegen version drift | Field number/type, compatibility gate |
| Unicode lỗi | Transcoding hoặc text conversion sai | Protobuf binary round-trip, gateway |
| Stream test treo | Chưa terminal/cancel hoặc deadline | Observer callbacks, bounded wait |
| Chạy riêng xanh, cả suite lỗi | Context/cache/container lifecycle hoặc fixture trùng | Spring cache, port, UUID, shutdown |
| RPC thành công nhưng broker không có event | Outbox/publisher async chưa hoàn tất | Outbox committed, broker ack, consumer |
| Wrong error code | Exception mapping tùy tiện | Domain→Status contract table |

### 25.3. Log cho gRPC phải có giới hạn

Nên ghi gRPC full method, status code, elapsed time, correlation/request ID, deadline, tenant ID đã được xử lý an toàn và event/order ID phù hợp. Không dump raw `authorization`, mTLS secrets, toàn binary metadata hay dữ liệu cá nhân. Nếu dùng distributed tracing, bảo đảm trace context và baggage được propagate theo cấu hình đã định nghĩa, không giả định gRPC tự sao chép mọi custom metadata.

## 26. Thực hành: thiết kế bộ kiểm gRPC Checkout

**Bối cảnh:** Checkout cung cấp `CreateOrder`, `GetOrder` và `WatchOrderEvents`. Client là service khác dùng generated protobuf stub; backend là PostgreSQL, outbox và event broker. Một API gateway có thể đặt TLS/auth trước gRPC server. Nhóm muốn kiểm contract nhanh và kiểm side effect thật mà không làm mọi test nặng như nhau.

### 26.1. Cấp A — Protobuf và error mapping nhanh

- Tạo request có tên tiếng Việt và `optional idempotency_key`.
- Round-trip `toByteArray()/parseFrom()`, assert field presence.
- Kiểm request quantity 0, thiếu item, thiếu idempotency key.
- Assert `INVALID_ARGUMENT` và error code trailer.
- Test enum `UNSPECIFIED` và unknown value theo compatibility policy.
- Không khởi động PostgreSQL cho những ca chỉ phụ thuộc validation.

### 26.2. Cấp B — In-process status/metadata

- Dựng `InProcessServerBuilder` và generated stub.
- Gắn request-id interceptor.
- Kiểm missing request ID và response echo metadata.
- Kiểm `NOT_FOUND`, `ALREADY_EXISTS` và `FAILED_PRECONDITION` theo contract fake adapter.
- Kiểm server-stream hữu hạn với latch và terminal signal.
- Shutdown channel/server sau test.

### 26.3. Cấp C — Full gRPC → PostgreSQL integration

- Dùng `@SpringBootTest` và PostgreSQL Testcontainers; chạy migration thật.
- Đăng ký Spring-managed gRPC handler trên port động.
- Tạo tenant/ref/idempotency key riêng cho invocation.
- Gọi `CreateOrder` qua network stub và assert response.
- Query order/outbox committed state bằng JDBC/repository độc lập.
- Gửi duplicate create cùng key và assert không tạo thêm order.
- Kiểm lỗi rollback không để committed data trái contract.
- Nếu test consumer, thêm broker và chờ side effect theo eventId với timeout.
- Không dùng test-level `@Transactional` để giả commit.
- Cleanup theo quyền sở hữu; không `TRUNCATE` DB dùng chung.

### 26.4. Cấp D — Mixed-version và deployment

- Dùng binary client cũ gọi server mới, và chiều ngược lại nếu release policy cần.
- Kiểm auth/TLS/ALPN, gateway trailers và deadline propagation.
- Chạy smoke test trên environment được cấp, không trên production endpoints nếu chưa được phép.
- Tách test destructive/fault injection khỏi môi trường chia sẻ.

### 26.5. Given–When–Then mẫu

```text
Given:
  PostgreSQL Testcontainer đã chạy migrations.
  gRPC CheckoutService Spring bean đăng ký trên TCP port động.
  Tenant, externalRef và idempotencyKey riêng cho invocation.
  Client có metadata auth/request-id phù hợp.

When:
  Client gọi CreateOrder bằng protobuf valid.
  Server commit order + outbox trong transaction.
  Client nhận CreateOrderResponse.

Then:
  RPC status OK, response order_id/state đúng.
  Initial/trailing metadata khớp contract.
  PostgreSQL có đúng một committed row theo tenant/ref.
  Outbox row tương ứng có eventId đúng.
  Retry cùng idempotencyKey không tạo duplicate.
  Mọi resource được đóng/dọn theo ownership.
```

### 26.6. Câu hỏi tự đánh giá

1. Vì sao HTTP/2 `:status 200` không có nghĩa một gRPC call có `Status.OK`?
2. `getStatus().getCode()` và `getTrailers()` cung cấp hai loại thông tin khác nhau như thế nào?
3. Vì sao không assert toàn văn `grpc-message` như một error code máy đọc?
4. `string tenant_id` proto3 có phân biệt unset và explicit empty không? `optional string` khác gì?
5. Đổi field number và tái sử dụng một số đã xóa có rủi ro gì?
6. Vì sao `ORDER_STATE_UNSPECIFIED=0` hữu ích trong proto3 enum?
7. Test in-process có kiểm TLS, ALPN, reverse proxy hay socket thật không?
8. Dùng `x-tenant-id` do client gửi có chứng minh người gọi có quyền trên tenant đó không?
9. Binary metadata cần loại key/marshaller nào?
10. Vì sao initial headers có thể không xuất hiện khi RPC lỗi rất sớm?
11. Nếu metadata interceptor capture dùng chung AtomicReference cho hai calls song song, có vấn đề gì?
12. `DEADLINE_EXCEEDED` có chứng minh DB rollback thành công không?
13. Khi retry CreateOrder sau deadline, giữ nguyên hay đổi idempotency key?
14. Vì sao test `@Transactional` đọc row chưa commit có thể tạo false positive?
15. Khi streaming không kết thúc, vì sao cần cancel và bounded wait?
16. Client cũ gặp enum value mới thì ứng dụng nên có policy gì?
17. Dùng Testcontainers PostgreSQL là đủ để kiểm broker consumer chưa?
18. Làm sao tách lỗi serializer, gRPC error mapper và PostgreSQL transaction?
19. Cổng `0` giúp gì khi chạy nhiều CI workers?
20. Khi nào cần một bài test đi qua gateway/TLS thật?

## 27. Checklist trước khi đưa gRPC integration tests vào CI

- [ ] `.proto` có field numbers ổn định, enum zero/`UNSPECIFIED` và reserved numbers cần thiết.
- [ ] Test tách protobuf binary contract khỏi JSON/transcoding contract.
- [ ] Có test optional presence/default, Unicode, repeated và oneof khi schema sử dụng.
- [ ] Các tests gọi generated stub thay vì chỉ gọi trực tiếp Java handler khi kiểm gRPC protocol.
- [ ] Assert exact `Status.Code` cho success/error, không suy từ HTTP status.
- [ ] Error details/trailers được kiểm bằng machine-readable fields theo contract.
- [ ] Metadata keys ASCII/binary có format đúng, không dùng reserved `grpc-` prefix.
- [ ] Server auth/authorization đã xác thực principal trước khi tin tenant metadata.
- [ ] Test thiếu/sai credentials và khác tenant bảo vệ không lộ dữ liệu.
- [ ] Có deadline hữu hạn; streaming có terminal/cancel và timeout.
- [ ] Server/channel được shutdown và await termination phù hợp.
- [ ] In-process tests không bị tuyên bố là đã kiểm network/TLS/proxy.
- [ ] Network tests sử dụng cổng động, không trùng giữa CI workers.
- [ ] Spring-managed service/transaction và generated gRPC handler được kết nối thật.
- [ ] PostgreSQL container chạy migration thật, JDBC/ORM hướng đúng datasource.
- [ ] Assertions kiểm committed state ngoài test transaction chưa commit.
- [ ] Invalid RPC không ghi partial data trái business contract.
- [ ] Retry timeout giữ cùng idempotency key; các invocations độc lập dùng key riêng.
- [ ] Outbox/broker/consumer có assertion riêng khi nằm trong phạm vi test.
- [ ] Có test client/server phiên bản khác nhau khi rolling deployment yêu cầu.
- [ ] Có fault-injection/deadline tests ở môi trường cô lập, không phá shared services.
- [ ] Fixtures tenant/ref/order/event IDs độc lập giữa workers, cleanup theo ownership.
- [ ] Log có status/method/request ID đủ chẩn đoán nhưng không lộ token/PII.
- [ ] Test nhanh về proto/status và test nặng về DB/network được phân tầng trong CI.
- [ ] Báo cáo kết quả nói chính xác ranh giới đã kiểm: in-process, TCP, PostgreSQL, broker hay gateway.

## Kết luận

**Hợp đồng gRPC không chỉ là một message protobuf có đúng field.** Client và server còn phải thống nhất method, field numbers, presence/default semantics, status code, metadata headers/trailers, authentication context, deadline, cancellation và streaming lifecycle. Khi test chỉ kiểm Java service trực tiếp hoặc chỉ bắt bất kỳ exception nào, các lỗi tại ranh giới này dễ bị bỏ sót.

Một chiến lược đáng tin kết hợp **JUnit + protobuf round-trip**, **grpc-java in-process tests** để kiểm status/metadata nhanh, **network stub/server tests** để bảo vệ HTTP/2 transport, và **Spring TestContext + PostgreSQL Testcontainers** để kiểm giao dịch cùng committed state thật. Khi fixture riêng theo invocation, retry có idempotency, resource có timeout và cleanup an toàn, bộ integration test gRPC sẽ phản ánh đúng những rủi ro giao thức và side effect trong CI mà không đánh đồng độ xanh của test với khả năng hoạt động của toàn hệ thống.


