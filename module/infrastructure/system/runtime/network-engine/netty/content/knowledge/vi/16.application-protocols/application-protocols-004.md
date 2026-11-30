# Mã yêu cầu và tương quan request–response

> **Chương:** Giao thức ứng dụng  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Một client có thể gửi nhiều request trên cùng một kết nối TCP trước khi nhận response. Server xử lý chúng bất đồng bộ, nên response có thể quay về **khác thứ tự gửi**. Nếu client chỉ dựa vào “response tiếp theo thuộc request gần nhất”, nó sẽ ghép nhầm kết quả, trả dữ liệu sai cho caller hoặc làm hỏng trạng thái ứng dụng.

Cách giải quyết là đưa **mã yêu cầu (request ID / correlation ID)** vào wire protocol. Client tạo một ID trong phạm vi kết nối, gửi ID cùng request và lưu một mục chờ trong bảng pending. Server giữ nguyên ID khi tạo response. Khi response quay lại, client lấy ID để tìm đúng promise/future đang chờ, hoàn tất đúng request và xóa trạng thái tương ứng.

Trong Netty, đây là nền tảng cho **multiplexing nhiều request đồng thời trên một Channel**. Muốn triển khai đúng, cần nghĩ cùng lúc về ID, pending map, timeout, write failure, response đến muộn, duplicate response, Channel đóng, giới hạn số request đang chờ và quyền sở hữu state trên EventLoop.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một kết nối TCP cần request ID khi nhiều request đang được xử lý đồng thời.
2. Thiết kế wire format có trường correlation ID và quy định ID được tạo, giữ nguyên, kiểm tra và tái sử dụng thế nào.
3. Phân biệt request ID với connection ID, sequence number, idempotency key và business transaction ID.
4. Xây pending map theo từng Channel để ghép response với đúng request.
5. Xử lý response về không theo thứ tự mà không ghép nhầm kết quả.
6. Dùng `Promise<Response>`/`Future<Response>` để trả kết quả bất đồng bộ cho caller.
7. Xử lý timeout, write failure, cancellation, late response, duplicate response và Channel inactive.
8. Giữ pending map trên executor sở hữu handler để tránh race giữa nhiều thread.
9. Giới hạn số request in-flight và bộ nhớ pending để chống overload.
10. Viết codec Netty 4.x cho request/response có length-prefix và correlation ID.
11. Kiểm thử request ID, response đảo thứ tự, timeout/close và wire format bằng `EmbeddedChannel`.
12. Hiểu giới hạn của correlation ID khi retry, reconnect, streaming, TLS và giao thức hai chiều.

## 2. Vấn đề: response không nhất thiết về theo thứ tự request

Giả sử client gửi hai request:

- `GET_USER(101)` cần truy vấn cache nhanh;
- `GET_REPORT(102)` cần tổng hợp dữ liệu lâu hơn.

Client gửi `GET_USER` trước, `GET_REPORT` sau. Server có thể xử lý `GET_REPORT` ở worker khác và trả response theo thứ tự ngược lại:

```text
Thứ tự gửi:
  Request A ───────────────────────────────►
  Request B ───────────────────────────────►

Thứ tự hoàn thành:
  Response B ◄─────────────────────────────
  Response A ◄─────────────────────────────
```

TCP bảo đảm thứ tự **bytes trên một luồng**, nhưng không bắt server hoàn tất nghiệp vụ theo thứ tự request. Nếu server gửi response B trước A, TCP sẽ chuyển bytes B trước A. Client phải biết response B thuộc request B nào.

### Cách ghép theo thứ tự là không an toàn

Một client đơn giản có thể giữ queue:

```java
Queue<Promise<Response>> pending = new ArrayDeque<>();

// Khi gửi request:
pending.add(promise);

// Khi nhận response:
Promise<Response> first = pending.remove();
first.trySuccess(response);
```

Cách này chỉ đúng nếu protocol và server **bắt buộc response theo đúng thứ tự request**, không có multiplexing hoặc xử lý song song làm đảo thứ tự. Khi response B về trước A, queue sẽ hoàn tất promise A bằng kết quả B.

Nếu muốn cho phép nhiều request đồng thời và response out-of-order, cần một khóa tương quan có trong cả request lẫn response.

## 3. Request ID là gì?

Request ID là một giá trị do bên gửi request tạo ra để nhận diện **một lần trao đổi request–response** trong một phạm vi được giao thức quy định.

```text
Request:
  type       = REQUEST
  requestId  = 9001
  payload    = "GET_USER:42"

Response:
  type       = RESPONSE
  requestId  = 9001
  payload    = "{...user data...}"
```

Client lưu:

```text
pending[9001] = Promise<Response>
```

Khi response `requestId=9001` đến, client tìm `pending[9001]`, xóa mục đó, hủy timeout và hoàn tất promise tương ứng.

### Những tính chất cần có

- **Duy nhất trong phạm vi pending:** Không được có hai request đang chờ trên cùng scope cùng ID.
- **Được giữ nguyên:** Server phải sao chép ID request sang response tương ứng.
- **Có thể parse ổn định:** Kiểu dữ liệu, byte order và độ dài trường phải được quy định.
- **Có giới hạn vòng đời:** Khi success, failure, timeout, cancel hoặc close, mục pending phải được dọn.
- **Không mang ý nghĩa quyền truy cập:** Biết ID không chứng minh caller đã xác thực hoặc được phép xem dữ liệu.
- **Không cần bí mật:** ID dùng để tương quan, không phải token xác thực hay mã hóa.

Request ID không nhất thiết phải duy nhất toàn hệ thống. Với pending map **theo từng Channel**, ID có thể chỉ cần duy nhất trong một kết nối. Nếu map dùng chung toàn process hoặc request có thể sống qua reconnect, scope phải được mở rộng.

## 4. Thiết kế wire format có correlation ID

Ví dụ trong bài dùng TCP length-prefix:

```text
+----------------------+-----------------------------------------+
| 4-byte body length   | Body                                    |
| big-endian           |                                         |
+----------------------+-----------------------------------------+
                       | version | type | requestId | payload |
                       | 1 byte  | 1 B  | 8 bytes   | N bytes |
```

Quy ước:

| Trường | Kích thước | Ý nghĩa |
| --- | ---: | --- |
| `bodyLength` | 4 byte | Số byte body, không tính prefix |
| `version` | 1 byte | Phiên bản protocol, hiện tại `1` |
| `type` | 1 byte | `0x01` request, `0x02` response, `0x03` error response |
| `requestId` | 8 byte | Số nguyên dương 64-bit, big-endian |
| `payload` | Phần còn lại | UTF-8, có thể rỗng |

Body có header cố định 10 byte. Payload tối đa trong ví dụ là 8182 byte nếu giới hạn body 8192 byte.

Ví dụ request ID 9001 (`0x0000000000002329`) gửi lệnh `PING`:

```text
00 00 00 0E             bodyLength = 14
01                      version = 1
01                      type = REQUEST
00 00 00 00 00 00 23 29 requestId = 9001
50 49 4E 47             UTF-8 "PING"
```

Response tương ứng phải mang cùng ID:

```text
00 00 00 0E             bodyLength = 14
01                      version = 1
02                      type = RESPONSE
00 00 00 00 00 00 23 29 requestId = 9001
50 4F 4E 47             UTF-8 "PONG"
```

Nếu response là lỗi theo protocol, `type=0x03` và payload mô tả lỗi theo schema đã định nghĩa. Đây vẫn là **response của request 9001**; nó khác với lỗi ghi socket hoặc lỗi encode ở `ChannelFuture`.

### Tại sao dùng 64-bit?

Một ID 64-bit dương có không gian rất lớn, giảm nguy cơ tái sử dụng trong vòng đời một connection dài. Protocol thực tế có thể dùng 32-bit, UUID, cặp `(connectionEpoch, sequence)` hoặc ID dạng chuỗi; cần cân bằng kích thước header, khả năng tương thích và phạm vi duy nhất.

Không dùng `System.currentTimeMillis()` đơn lẻ làm request ID: nhiều request có thể được tạo trong cùng millisecond, đồng hồ có thể điều chỉnh và nhiều process có thể trùng giá trị.

## 5. Scope của ID: connection, process hay toàn hệ thống?

Chọn scope trước khi viết pending map:

| Scope | Ví dụ | Ưu điểm | Điều cần lưu ý |
| --- | --- | --- | --- |
| Theo Channel | `pendingById` trong handler của mỗi connection | Nhỏ, đơn giản, ID có thể bắt đầu lại khi reconnect | Không dùng map chung để tra mà thiếu Channel |
| Theo client process | Atomic sequence dùng cho nhiều Channel | Dễ log/trace giữa các kết nối | Map phải phân biệt connection/session |
| Toàn hệ thống | UUID hoặc ID có namespace | Hữu ích qua nhiều service | Header lớn hơn, không thay thế auth |
| Theo stream/session | `(streamId, sequence)` | Hỗ trợ streaming hoặc multiplex phức tạp | Cần state machine và cleanup theo stream |

Trong ví dụ, `ResponseCorrelationHandler` là instance riêng cho một client Channel và sở hữu map riêng. Do đó ID chỉ cần duy nhất trong **các request đang pending trên Channel đó**.

### Nếu cả hai phía đều có thể khởi tạo request?

Một giao thức hai chiều có thể cho client gửi request tới server đồng thời server cũng chủ động gửi request tới client. Khi đó hai phía có thể cùng chọn `requestId=1`.

Có thể giải quyết bằng:

- Không gian ID riêng cho từng hướng (ví dụ bit cao phân biệt initiator);
- Trường `origin`/`initiatorId`;
- Cặp `(initiator, requestId)`;
- Hoặc quy định một bên duy nhất được khởi tạo request trên connection.

Không dựa vào giả định “server chỉ trả response” nếu giao thức cho phép push hoặc callback hai chiều.

## 6. Pending map: bảng nối ID với Promise

Pending map giữ trạng thái của các request đã gửi nhưng chưa nhận kết quả:

```text
requestId ───────► PendingRequest
                    ├── Promise<Response>
                    ├── timeout task
                    ├── request metadata (nếu cần)
                    └── deadline / cancellation state
```

Ví dụ:

```java
Map<Long, PendingRequest> pendingById = new HashMap<>();
```

Với mỗi request:

1. Tạo ID chưa được dùng trong map.
2. Tạo promise/future cho kết quả response.
3. Đưa `id → pending` vào map **trước khi ghi request**.
4. Đặt timeout.
5. Ghi request chứa ID.
6. Khi response đến, lấy đúng mục theo ID, xóa khỏi map, hủy timeout và hoàn tất promise.
7. Nếu write thất bại, timeout hoặc Channel đóng, xóa mục và fail promise.

**Đăng ký pending trước khi write** là quan trọng. Nếu đăng ký sau khi gửi, response nhanh có thể đến trước lúc map có entry, khiến client coi response hợp lệ là unknown/late.

### Vì sao map thường chỉ được truy cập trên EventLoop?

Một Channel Netty có EventLoop sở hữu các callback pipeline. Nếu mọi thao tác đọc/ghi pending map được tuần tự hóa trên EventLoop, có thể dùng `HashMap` thông thường thay vì concurrent map:

- `request(...)` từ thread khác gửi một task về EventLoop;
- `channelRead0(...)` xử lý response trên EventLoop;
- timeout task cũng chạy trên EventLoop;
- `channelInactive(...)` dọn toàn bộ pending trên EventLoop.

Cách này giảm race và làm rõ owner của state. Nếu thiết kế cho phép nhiều thread truy cập map trực tiếp, phải dùng cấu trúc thread-safe và vẫn cần kiểm soát các race giữa timeout, response, cancellation và close.

## 7. Request ID khác những loại ID nào?

Tên gọi gần nhau nhưng ý nghĩa khác:

| Loại ID | Mục đích | Có thay thế request ID không? |
| --- | --- | --- |
| Request/correlation ID | Ghép một response với request đang chờ | Đây là mục tiêu của bài |
| Connection ID | Nhận diện một kết nối/session | Không; một connection có nhiều request |
| Trace ID | Theo dõi một trace xuyên nhiều service | Không; một trace có thể chứa nhiều request/span |
| Span ID | Nhận diện một đơn vị công việc trong trace | Không |
| Idempotency key | Nhận diện một thao tác logic để tránh thực hiện lặp khi retry | Không; có thể tồn tại qua nhiều lần request |
| Sequence number | Thứ tự hoặc vị trí trong một luồng | Không; có thể tăng nhưng không tự biểu thị pending request |
| Business transaction ID | Nhận diện nghiệp vụ dài hạn | Không; một transaction có thể tạo nhiều RPC |

Một request có thể mang cả `requestId`, `traceId` và `idempotencyKey`. Không gộp chúng vào một trường chỉ vì đều là chuỗi/số nhận diện.

### Correlation ID không bảo đảm idempotency

Nếu client timeout rồi gửi lại request, server có thể đã xử lý lần đầu nhưng response bị trễ hoặc mất do connection đóng. Gửi lại với request ID mới sẽ tạo một lần tương quan mới, nhưng **không chứng minh thao tác nghiệp vụ chỉ được thực hiện một lần**.

Với thao tác có side effect, cần idempotency key và chính sách deduplication ở server. Request ID phục vụ vòng đời request–response; idempotency key phục vụ semantics thực thi nghiệp vụ.

## 8. Luồng request–response có thể hoàn tất out-of-order

Giả sử ba request đang pending:

```text
pending:
  1001 → Promise A
  1002 → Promise B
  1003 → Promise C
```

Response về theo thứ tự `1003`, `1001`, `1002`:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C: pending[1001]=A, [1002]=B, [1003]=C
    C->>S: Request 1001
    C->>S: Request 1002
    C->>S: Request 1003
    S-->>C: Response 1003
    Note over C: Hoàn tất Promise C
    S-->>C: Response 1001
    Note over C: Hoàn tất Promise A
    S-->>C: Response 1002
    Note over C: Hoàn tất Promise B
```

Client không cần reorder response để ghép đúng promise; map xử lý trực tiếp theo ID. Nếu business caller yêu cầu hiển thị theo thứ tự ban đầu, đó là một lớp điều phối kết quả khác, không phải lý do để làm sai correlation layer.

### Một request, một response hay nhiều response?

Ví dụ của bài quy định **một request có đúng một response cuối cùng**. Nếu protocol hỗ trợ streaming/chunked response:

- Dùng request ID để nhận diện stream;
- Thêm `sequence`/`chunkIndex`;
- Có cờ `END` hoặc loại message kết thúc;
- Pending entry chỉ được xóa khi nhận final response hoặc lỗi/cancel;
- Giới hạn số chunk và bytes đang giữ.

Không xóa pending sau chunk đầu nếu còn response tiếp theo hợp lệ.

## 9. Khi response đến: tìm, hoàn tất và dọn pending

Handler inbound nhận một DTO `Response` đã được decoder parse:

```java
PendingRequest pending = pendingById.remove(response.requestId);
if (pending == null) {
    // Không còn request đang chờ: late, duplicate hoặc ID lạ.
    return;
}

pending.cancelTimeout();
pending.promise.trySuccess(response);
```

Trình tự có ý nghĩa:

1. `remove` trước để response duplicate sau đó không hoàn tất lại cùng request.
2. Hủy timeout vì request đã có kết quả.
3. Hoàn tất promise bằng response.
4. Caller nhận kết quả qua listener hoặc continuation.

`trySuccess` hữu ích vì promise có thể đã bị cancel bởi caller. Nếu `trySuccess` trả false, không được giả định caller vẫn nhận response; nhưng entry đã được lấy khỏi map và timeout phải được dọn.

### Response lỗi ở tầng protocol

Nếu `response.type == ERROR`, promise vẫn có thể hoàn tất **thành công ở tầng transport/correlation** với một `Response` mang lỗi nghiệp vụ/protocol. Caller kiểm tra type và payload để xử lý.

Đừng dùng `promise.tryFailure(...)` chỉ vì server trả một response lỗi hợp lệ. `tryFailure` nên dành cho timeout, Channel đóng, write failure hoặc lỗi local khiến không thể hoàn tất request theo hợp đồng.

### Response không có ID đang chờ

Các trường hợp có thể gặp:

- Response tới sau timeout;
- Caller đã cancel future;
- Server gửi duplicate response;
- ID không thuộc connection;
- Bug protocol hoặc client/server không thống nhất scope.

Có thể tăng metric `lateOrUnknownResponses`, log có sampling và bỏ qua. Với protocol strict, số lượng lớn response lạ có thể là lỗi giao thức cần đóng connection. Không bao giờ ghép response lạ vào “request kế tiếp”.

## 10. Timeout: pending không thể tồn tại vô hạn

Mỗi request cần deadline/timeout phù hợp. Khi timeout xảy ra:

1. Kiểm tra entry đó vẫn là entry đang pending của ID.
2. Xóa entry khỏi map.
3. Hủy timer nếu cần (timer hiện tại đã chạy).
4. Fail promise bằng `TimeoutException`.
5. Response đến muộn sau đó sẽ không tìm thấy pending entry và bị xử lý theo chính sách late response.

Timeout phải chạy trên executor sở hữu pending map, thường là EventLoop của Channel.

### Timeout local không tự hủy xử lý ở server

Client timeout chỉ có nghĩa **caller không còn chờ kết quả theo deadline local**. Server có thể vẫn đang truy vấn database hoặc thực hiện side effect. Nếu muốn hủy nghiệp vụ phía server, protocol cần một message cancel riêng có request ID, và server phải hỗ trợ cancellation semantics.

### Timeout phải gắn với mục pending cụ thể

Một timer cũ không được xóa nhầm request mới nếu ID đã được tái sử dụng. Vì vậy `failPending(id, expectedPending, cause)` nên kiểm tra entry hiện tại có đúng identity với entry mà timer tạo ra hay không.

Dùng 64-bit ID và không tái sử dụng ID còn pending làm xác suất va chạm rất thấp, nhưng kiểm tra identity vẫn bảo vệ logic khỏi callback cũ.

## 11. Write failure và Channel inactive

Request có thể không đến server vì Channel đã đóng hoặc outbound write thất bại. Khi đó pending promise cần fail và map phải được dọn.

Write failure chỉ cho biết thao tác ghi local không hoàn tất thành công theo hợp đồng Netty; nó **không phải bằng chứng giao dịch rằng peer chắc chắn chưa nhận byte nào**. Dữ liệu có thể đã được ghi một phần hoặc đã tới peer trước khi lỗi được phát hiện. Với request có side effect, retry vẫn cần idempotency policy.

### Write failure

```java
ChannelFuture writeFuture = ctx.writeAndFlush(request);
writeFuture.addListener(future -> {
    if (!future.isSuccess()) {
        failPending(request.requestId, pending,
                    future.cause());
    }
});
```

`failPending` chỉ xóa đúng entry đang chờ, hủy timeout và gọi `tryFailure`. Nếu response đã về trước khi listener failure chạy, entry không còn trong map; callback failure cũ không được làm hỏng trạng thái mới.

### Channel inactive

Khi Channel đóng, mọi request còn pending trên Channel đó không thể nhận response qua chính kết nối này:

```java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    ClosedChannelException cause = new ClosedChannelException();

    for (PendingRequest entry : pendingById.values()) {
        entry.cancelTimeout();
        entry.promise.tryFailure(cause);
    }
    pendingById.clear();

    ctx.fireChannelInactive();
}
```

Không để caller chờ timeout hàng phút chỉ vì Channel đã đóng. Khi handler bị remove khỏi pipeline trong lúc còn pending, cũng cần fail/cleanup các entry hoặc bảo đảm một owner khác tiếp nhận việc dọn.

### Reconnect tạo scope mới

Pending map gắn với Channel cũ không được tự động dùng cho Channel mới. Khi reconnect:

- Fail hoặc chuyển trạng thái request cũ theo chính sách;
- Tạo handler/session mới;
- Không gửi response của Channel cũ vào map của Channel mới;
- Nếu cần retry, tạo request mới theo protocol và idempotency policy.

## 12. Cancellation, response đến muộn và duplicate response

Caller có thể không còn quan tâm kết quả:

```java
Future<Response> result = correlationHandler.request(
    "GET_USER:42", 3, TimeUnit.SECONDS);

// Caller không muốn chờ nữa.
result.cancel(false);
```

Cancellation local nên xóa pending entry và hủy timeout để giải phóng state. Tuy nhiên:

- Request có thể đã được gửi đi.
- Server có thể vẫn xử lý và gửi response.
- Response đến sau cancellation sẽ không còn pending entry.
- Cancel future không rollback side effect phía server.

Nếu cần cancel thực sự, gửi control message như `CANCEL(requestId)` và định nghĩa server phản hồi `CANCELLED`, `TOO_LATE` hoặc kết quả đã hoàn tất.

### Duplicate response

Sau khi response đầu tiên đã remove pending, response thứ hai cùng ID là duplicate/late. Không hoàn tất promise lần nữa. Đừng tự tạo pending mới cho cùng ID chỉ để “nhận” duplicate.

### Late response sau timeout

Ví dụ:

```text
t=0s   gửi request 5001, deadline 2s
t=2s   timeout → remove pending[5001], fail promise
t=3s   response 5001 đến → không có pending, đếm late response
```

Nếu client tái sử dụng ID 5001 ngay sau timeout trong cùng connection, response cũ có thể bị ghép nhầm vào request mới. Vì vậy không tái sử dụng ID sớm; sequence 64-bit tăng đơn điệu trong vòng đời Channel là lựa chọn đơn giản. Nếu buộc phải tái sử dụng, cần thêm generation/epoch hoặc drain protocol để phân biệt.

## 13. Code Netty 4.x: DTO và wire codec

Phần tiếp theo là một client minh họa có thể đặt trong cùng package. Protocol dùng body:

```text
[length: 4 BE][version: 1][type: 1][requestId: 8][payload: UTF-8]
```

`RequestEncoder` ghi toàn bộ frame outbound. `ResponseDecoder` nhận body đã được `LengthFieldBasedFrameDecoder` tách ra. Các DTO giữ dữ liệu String immutable nên correlation handler không cần giữ ByteBuf sau khi decode.

### 13.1. DTO

```java
final class Request {
    final long requestId;
    final String payload;

    Request(long requestId, String payload) {
        if (requestId <= 0) {
            throw new IllegalArgumentException("requestId must be positive");
        }
        if (payload == null) {
            throw new IllegalArgumentException("payload is required");
        }
        this.requestId = requestId;
        this.payload = payload;
    }
}

final class Response {
    static final int TYPE_SUCCESS = 0x02;
    static final int TYPE_ERROR = 0x03;

    final long requestId;
    final int type;
    final String payload;

    Response(long requestId, int type, String payload) {
        this.requestId = requestId;
        this.type = type;
        this.payload = payload;
    }
}
```

Các class có thể là nested static classes trong một file demo. Ví dụ rút gọn không dùng Lombok để thấy rõ kiểu dữ liệu và constructor.

### 13.2. Request encoder

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToByteEncoder;

import java.nio.charset.StandardCharsets;

final class RequestEncoder extends MessageToByteEncoder<Request> {
    static final int VERSION = 1;
    static final int TYPE_REQUEST = 0x01;
    static final int MAX_BODY_BYTES = 8192;
    static final int FIXED_HEADER_BYTES = 10;

    RequestEncoder() {
        super(Request.class);
    }

    @Override
    protected void encode(ChannelHandlerContext ctx,
                          Request request,
                          ByteBuf out) {
        byte[] payload = request.payload.getBytes(StandardCharsets.UTF_8);
        int bodyLength = FIXED_HEADER_BYTES + payload.length;

        if (bodyLength > MAX_BODY_BYTES) {
            throw new EncoderException("Request body too large");
        }

        out.writeInt(bodyLength);
        out.writeByte(VERSION);
        out.writeByte(TYPE_REQUEST);
        out.writeLong(request.requestId);
        out.writeBytes(payload);
    }
}
```

Length được tính theo byte UTF-8. `MessageToByteEncoder` nhận `ByteBuf out` do Netty cấp; không tự tạo buffer phụ, gọi `ctx.write()` hoặc release `out` trong `encode`.

### 13.3. Response decoder

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.List;

final class ResponseDecoder extends MessageToMessageDecoder<ByteBuf> {
    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf body,
                          List<Object> out) throws Exception {
        final int fixedHeader = 10;
        if (body.readableBytes() < fixedHeader) {
            throw new CorruptedFrameException("Response header is truncated");
        }

        int version = body.readUnsignedByte();
        int type = body.readUnsignedByte();
        long requestId = body.readLong();

        if (version != RequestEncoder.VERSION) {
            throw new CorruptedFrameException("Unsupported protocol version");
        }
        if (type != Response.TYPE_SUCCESS && type != Response.TYPE_ERROR) {
            throw new CorruptedFrameException("Unexpected response type");
        }
        if (requestId <= 0) {
            throw new CorruptedFrameException("Invalid requestId");
        }

        byte[] payload = new byte[body.readableBytes()];
        body.readBytes(payload);

        final String text;
        try {
            text = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(payload))
                .toString();
        } catch (CharacterCodingException invalidUtf8) {
            throw new CorruptedFrameException("Invalid UTF-8 response", invalidUtf8);
        }

        out.add(new Response(requestId, type, text));
    }
}
```

`ResponseDecoder` nhận body đã được bỏ length-prefix. Base class quản lý release input ByteBuf được chấp nhận. Nếu response có payload nhị phân, nên dùng DTO chứa byte array hoặc kiểu dữ liệu immutable phù hợp thay vì ép sang String.

## 14. Code Netty 4.x: correlation handler phía client

Handler dưới đây sở hữu pending map của một Channel. Các thao tác trên map chỉ chạy trên executor của context:

- `request(...)` có thể được gọi từ thread bất kỳ;
- request được đưa về EventLoop;
- response, timeout, write failure và channelInactive xử lý trên cùng executor;
- map dùng `HashMap` vì không bị truy cập đồng thời;
- mỗi entry có promise và timeout task;
- khi kết thúc, entry được xóa và timeout bị cancel.

### 14.1. Cấu trúc pending entry

```java
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.ScheduledFuture;

final class PendingRequest {
    final Promise<Response> promise;
    ScheduledFuture<?> timeoutTask;

    PendingRequest(Promise<Response> promise) {
        this.promise = promise;
    }

    void cancelTimeout() {
        if (timeoutTask != null) {
            timeoutTask.cancel(false);
            timeoutTask = null;
        }
    }
}
```

`PendingRequest` không giữ ByteBuf; payload request là String immutable và response decoder phát DTO độc lập. Nếu DTO chứa reference-counted data, phải bổ sung ownership và cleanup tương ứng.

### 14.2. Handler hoàn chỉnh

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;

import java.nio.channels.ClosedChannelException;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class ResponseCorrelationHandler
        extends SimpleChannelInboundHandler<Response> {

    private static final int MAX_PENDING = 256;
    private final Map<Long, PendingRequest> pendingById = new HashMap<>();

    // Handler được tạo cho một Channel; request() có thể được gọi
    // từ thread khác nên context được publish qua volatile.
    private volatile ChannelHandlerContext context;

    // Chỉ đọc/ghi trên executor sở hữu handler.
    private long nextRequestId;
    private long lateOrUnknownResponses;
    private boolean removed;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.context = ctx;
        this.removed = false;
    }

    public Future<Response> request(String payload,
                                    long timeout,
                                    TimeUnit unit) {
        if (payload == null) {
            throw new IllegalArgumentException("payload is required");
        }
        if (timeout <= 0 || unit == null) {
            throw new IllegalArgumentException("timeout must be positive");
        }

        ChannelHandlerContext current = context;
        if (current == null) {
            throw new IllegalStateException("Handler is not installed");
        }

        Promise<Response> result = current.executor().newPromise();
        Runnable start = () -> startRequest(
            current, payload, timeout, unit, result);

        if (current.executor().inEventLoop()) {
            start.run();
        } else {
            try {
                current.executor().execute(start);
            } catch (RejectedExecutionException stopping) {
                result.tryFailure(stopping);
            }
        }
        return result;
    }

    private void startRequest(ChannelHandlerContext ctx,
                              String payload,
                              long timeout,
                              TimeUnit unit,
                              Promise<Response> result) {
        if (result.isCancelled()) {
            return;
        }
        if (removed || !ctx.channel().isActive()) {
            result.tryFailure(new ClosedChannelException());
            return;
        }
        if (pendingById.size() >= MAX_PENDING) {
            result.tryFailure(new IllegalStateException(
                "Too many pending requests on this Channel"));
            return;
        }

        final long id;
        try {
            id = allocateRequestId();
        } catch (IllegalStateException exhausted) {
            result.tryFailure(exhausted);
            return;
        }

        PendingRequest entry = new PendingRequest(result);
        pendingById.put(id, entry);

        try {
            entry.timeoutTask = ctx.executor().schedule(
                () -> failPending(
                    id, entry,
                    new TimeoutException("Request timed out: " + id)),
                timeout,
                unit
            );
        } catch (RejectedExecutionException stopping) {
            pendingById.remove(id);
            result.tryFailure(stopping);
            return;
        }

        // Cancellation chỉ dọn trạng thái local; nó không tự hủy
        // công việc đã được gửi tới server.
        result.addListener(future -> {
            if (future.isCancelled()) {
                executeOnOwner(ctx, () -> removePending(id, entry));
            }
        });

        ChannelFuture writeFuture =
            ctx.writeAndFlush(new Request(id, payload));

        writeFuture.addListener((ChannelFutureListener) future -> {
            if (!future.isSuccess()) {
                Throwable cause = future.cause() != null
                    ? future.cause()
                    : new IllegalStateException("Request write failed");
                failPending(id, entry, cause);
            }
        });
    }

    private long allocateRequestId() {
        // Không tái sử dụng ID còn pending. Sequence 64-bit dương
        // gần như không wrap trong vòng đời connection thực tế.
        for (long attempts = 0;
             attempts <= (long) pendingById.size();
             attempts++) {
            nextRequestId = nextRequestId == Long.MAX_VALUE
                ? 1
                : nextRequestId + 1;

            if (!pendingById.containsKey(nextRequestId)) {
                return nextRequestId;
            }
        }
        throw new IllegalStateException("No free requestId available");
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                Response response) {
        PendingRequest entry = pendingById.remove(response.requestId);

        if (entry == null) {
            // Có thể là response đến muộn, duplicate hoặc ID lạ.
            lateOrUnknownResponses++;
            return;
        }

        entry.cancelTimeout();
        // Response lỗi protocol vẫn là response hợp lệ ở tầng
        // correlation; caller kiểm tra response.type để xử lý.
        entry.promise.trySuccess(response);
    }

    private void failPending(long id,
                             PendingRequest expected,
                             Throwable cause) {
        if (pendingById.get(id) != expected) {
            return;
        }

        pendingById.remove(id);
        expected.cancelTimeout();
        expected.promise.tryFailure(cause);
    }

    private void removePending(long id, PendingRequest expected) {
        if (pendingById.get(id) != expected) {
            return;
        }

        pendingById.remove(id);
        expected.cancelTimeout();
    }

    private void executeOnOwner(ChannelHandlerContext ctx, Runnable task) {
        if (ctx.executor().inEventLoop()) {
            task.run();
            return;
        }

        try {
            ctx.executor().execute(task);
        } catch (RejectedExecutionException stopping) {
            // Executor đang shutdown; lifecycle cleanup sẽ failAll
            // nếu handler còn được gọi tới.
        }
    }

    private void failAll(Throwable cause) {
        for (PendingRequest entry : pendingById.values()) {
            entry.cancelTimeout();
            entry.promise.tryFailure(cause);
        }
        pendingById.clear();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        failAll(new ClosedChannelException());
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        removed = true;
        failAll(new IllegalStateException("Correlation handler removed"));
        context = null;
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Protocol decode lỗi: đóng connection để tránh tiếp tục
        // với stream không còn đáng tin cậy.
        ctx.close();
    }

    // Chỉ đọc trên executor sở hữu handler; phục vụ metrics/test.
    long lateOrUnknownResponses() {
        return lateOrUnknownResponses;
    }

    int pendingCount() {
        return pendingById.size();
    }
}
```

Handler ở đây là inbound response consumer, còn `ctx.writeAndFlush` dùng pipeline outbound có `RequestEncoder` đứng trước context. Không cần biến correlation handler thành outbound observer chỉ để ghi request.

### Vì sao map dùng HashMap?

`pendingById` chỉ được đọc/ghi trên executor của handler:

- `startRequest` được schedule về executor;
- `channelRead0` chạy trên executor của pipeline;
- timer được schedule trên cùng executor;
- write future listener gắn với Channel cũng được điều phối theo executor;
- `channelInactive` và `handlerRemoved` chạy trong lifecycle pipeline.

Nếu thay đổi thiết kế để đọc map trực tiếp từ nhiều thread, không được tiếp tục dùng HashMap mà không đồng bộ. Nhưng kể cả dùng `ConcurrentHashMap`, vẫn cần xử lý atomic race giữa timeout/response/cancel/close; thread-safe map không tự giải quyết lifecycle.

### Một lưu ý về request bị cancel

Nếu caller cancel sau khi request đã được ghi, listener xóa entry local và hủy timeout. Server vẫn có thể xử lý request. Response đến sau sẽ được đếm là late/unknown. Muốn server dừng công việc, protocol phải có message cancellation riêng.

## 15. Pipeline client và cách gọi request

Pipeline client được thêm theo thứ tự:

```java
pipeline.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(
        RequestEncoder.MAX_BODY_BYTES + 4, 0, 4, 0, 4))
 .addLast("responseDecoder", new ResponseDecoder())
 .addLast("requestEncoder", new RequestEncoder())
 .addLast("correlation", correlationHandler);
```

Inbound đi xuôi:

```text
TCP bytes → frameDecoder → responseDecoder → correlation
```

Outbound từ `ctx.writeAndFlush(new Request(...))` trong `ResponseCorrelationHandler` đi ngược về HEAD, nên nó gặp `requestEncoder` trước:

```text
correlation context
    → requestEncoder
    → transport
```

### Ví dụ Bootstrap

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.util.concurrent.Future;

import java.util.concurrent.TimeUnit;

public final class CorrelatedClient {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup();
        ResponseCorrelationHandler correlation =
            new ResponseCorrelationHandler();

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.TCP_NODELAY, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast("frameDecoder",
                            new LengthFieldBasedFrameDecoder(
                                RequestEncoder.MAX_BODY_BYTES + 4,
                                0, 4, 0, 4))
                         .addLast("responseDecoder", new ResponseDecoder())
                         .addLast("requestEncoder", new RequestEncoder())
                         .addLast("correlation", correlation);
                    }
                });

            Channel channel =
                bootstrap.connect("127.0.0.1", 9000).sync().channel();

            Future<Response> result = correlation.request(
                "PING", 3, TimeUnit.SECONDS);

            result.addListener(future -> {
                if (result.isSuccess()) {
                    Response response = result.getNow();
                    if (response.type == Response.TYPE_SUCCESS) {
                        System.out.println(response.payload);
                    } else {
                        System.err.println("Remote error: " + response.payload);
                    }
                } else {
                    System.err.println("Request failed: " + result.cause());
                }
                channel.close();
            });

            // Chờ Channel đóng trên main thread; không chặn EventLoop.
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
```

Ví dụ giả định server ở `127.0.0.1:9000` hiểu đúng wire protocol và echo lại request ID. `sync()` ở `main` là chờ bootstrap/close trên thread khởi động; không gọi `sync()` bên trong handler hoặc EventLoop callback.

## 16. Server phải giữ nguyên request ID khi tạo response

Phía server nhận request đã decode thành DTO:

```java
void handleRequest(ChannelHandlerContext ctx, Request request) {
    String result = service.execute(request.payload);

    Response response = new Response(
        request.requestId,
        Response.TYPE_SUCCESS,
        result
    );

    ctx.writeAndFlush(response);
}
```

Nếu service chạy bất đồng bộ, hãy capture **request ID và dữ liệu DTO cần thiết** trong task, rồi dùng đúng ID khi tạo response:

```java
long requestId = request.requestId;
String payload = request.payload;

businessExecutor.execute(() -> {
    Result result = service.execute(payload);

    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return;
        }
        ctx.writeAndFlush(new Response(
            requestId, Response.TYPE_SUCCESS, result.value()));
    });
});
```

Đây là pseudocode: cần bounded executor, rejection/error handling, deadline, cleanup và kiểm tra context/Channel lifecycle. Không giữ ByteBuf inbound trong lambda nếu handler sau callback sẽ auto-release; parse thành DTO hoặc copy/retain theo ownership rõ ràng.

Server **không tạo request ID mới** cho response. Nó giữ ID do peer gửi để peer đó tìm đúng pending entry. Nếu server cần gọi RPC tới service khác, request ID của outgoing RPC là một scope khác; có thể lưu mapping giữa incoming request và outgoing future, nhưng không nhầm hai ID.

## 17. Timeout, write failure và cleanup trong một bảng

| Sự kiện | Pending map | Promise | Timer |
| --- | --- | --- | --- |
| Response thành công | Remove ID | `trySuccess(response)` | Cancel |
| Response lỗi hợp lệ | Remove ID | `trySuccess(errorResponse)` | Cancel |
| Timeout | Remove đúng entry | `tryFailure(TimeoutException)` | Task đang chạy/kết thúc |
| Write thất bại | Remove đúng entry | `tryFailure(cause)` | Cancel |
| Caller cancel | Remove đúng entry | Đã canceled | Cancel |
| Channel inactive | Remove tất cả | Fail tất cả | Cancel tất cả |
| Handler removed | Remove tất cả | Fail tất cả | Cancel tất cả |
| Response không có pending | Không đổi | Không đổi | Không có |
| Response duplicate | Không đổi | Không hoàn tất lần hai | Không có |

### Vì sao phải kiểm tra identity của pending entry?

Timer của request A có thể đã được schedule; A timeout, entry bị xóa. Nếu code sai tái sử dụng cùng ID cho request B, callback cũ của A không được phép xóa B. Hàm `failPending(id, expected, cause)` so sánh identity entry hiện tại trước khi remove, tránh callback cũ phá trạng thái mới.

Cách đơn giản hơn vẫn là không tái sử dụng ID trong vòng đời connection; identity check là lớp bảo vệ bổ sung.

## 18. Out-of-order, concurrency và giới hạn pending

Request ID cho phép multiplexing, nhưng **không tự đặt giới hạn tải**. Nếu client gửi một triệu request mà không chờ, pending map và response queue có thể chiếm bộ nhớ rất lớn.

Các giới hạn cần thiết:

- `maxPendingRequestsPerChannel`;
- `maxPendingRequestsPerClient` nếu một client có nhiều Channel;
- giới hạn tổng pending trên process;
- timeout và deadline theo loại request;
- giới hạn kích thước payload và response;
- bounded executor queue ở server;
- theo dõi `Channel.isWritable()` và outbound watermarks;
- reject/backpressure trước khi pending map vượt ngưỡng.

Ví dụ chính sách đơn giản: nếu `pendingById.size() >= 256`, trả future fail bằng `TooManyPendingRequestsException` và không ghi request. Trong hệ thống thực tế, có thể xếp hàng request ở producer nhưng queue đó cũng phải bounded.

### In-flight count không giống số bytes pending

256 request mỗi request 20 byte khác 256 request mỗi request 8 MiB. Ngoài số lượng, hãy theo dõi ước lượng bytes pending hoặc quota theo payload/response size.

### Khi Channel không writable

`Channel.isWritable()` và `channelWritabilityChanged` báo trạng thái outbound buffer theo watermarks. Có thể tạm ngừng producer gửi thêm request hoặc xếp vào bounded queue. Không dùng nó làm bằng chứng server đã xử lý response; đó là tín hiệu flow control ở phía ghi.

## 19. Request ID, retry và idempotency

Một request timeout có thể đã được server thực hiện nhưng response chưa tới client. Client không thể kết luận “server chưa nhận” chỉ từ timeout.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request ID 7001, transfer 100
    Note over S: Thực hiện transfer
    S--xC: Response bị mất do connection lỗi
    Note over C: Timeout
    C->>S: Retry
```

Nếu retry bằng ID mới, server có thể thực hiện nghiệp vụ lần hai. Nếu retry cùng ID, server chỉ tránh thực hiện lặp khi nó có **deduplication store/idempotency semantics**; chỉ nhìn correlation ID trong pending map không đủ vì map client không tồn tại trên server sau reconnect.

Thiết kế an toàn cho side effect:

- Có idempotency key độc lập với request ID;
- Server lưu kết quả theo idempotency key và caller/tenant scope;
- Quy định thời gian lưu deduplication record;
- Trả kết quả đã lưu khi nhận retry hợp lệ;
- Kiểm tra authorization trên từng request;
- Dùng request ID để tương quan response của từng lần gửi, idempotency key để nhận diện cùng thao tác logic.

Với query read-only, retry thường đơn giản hơn nhưng vẫn cần tính tới consistency và tải.

## 20. Streaming và nhiều response cho một request

Một request có thể trả nhiều message: kết quả tìm kiếm theo trang, stream dữ liệu, sự kiện tiến độ hoặc chunks của file. Khi đó mô hình `Map<requestId, Promise<Response>>` một-response không đủ.

Có thể định nghĩa:

```text
requestId | messageType | sequence | flags | payload
  9001    | CHUNK       |    0     | MORE  | ...
  9001    | CHUNK       |    1     | MORE  | ...
  9001    | CHUNK       |    2     | END   | ...
```

Pending entry lúc này chứa subscriber/stream state:

- Kiểm tra sequence để phát hiện thiếu hoặc trùng chunk;
- Xử lý backpressure nếu consumer đọc chậm;
- Giới hạn tổng bytes/chunks buffer;
- Hủy timeout theo deadline stream;
- Chỉ remove pending khi nhận `END`, error hoặc cancel;
- Không để một request ID nhận chunks vô hạn.

Một cách khác là dùng protocol stream ID và sequence number riêng. Đừng coi mỗi chunk là một response cuối cùng rồi remove pending ngay chunk đầu.

## 21. Bảo mật và tính toàn vẹn của correlation

Request ID không phải secret và không nên dùng làm bằng chứng xác thực. Kẻ tấn công có thể đoán ID nếu sequence tăng đơn giản. Nếu một peer gửi response có ID trùng pending, correlation handler có thể hoàn tất promise bằng payload giả **nếu peer không được xác thực hoặc kết nối không được bảo vệ đúng cách**.

Biện pháp:

- Xác thực peer và dùng TLS khi threat model yêu cầu;
- Chỉ chấp nhận response trên đúng Channel/session;
- Validate version, message type, request ID và kích thước frame;
- Không chấp nhận ID âm/0 nếu protocol quy định ID dương;
- Không log payload nhạy cảm;
- Giới hạn số response lạ/duplicate để phát hiện protocol abuse;
- Không dùng request ID thay cho authorization;
- Nếu cần chống replay qua reconnect, dùng session epoch/nonce hoặc cơ chế protocol phù hợp.

TLS bảo vệ tính bí mật/toàn vẹn trên đường truyền theo cấu hình chứng chỉ; nó không tự giải quyết replay nghiệp vụ hoặc idempotency.

## 22. TCP, TLS và UDP: correlation vẫn ở tầng ứng dụng

### TCP

TCP cung cấp byte stream có thứ tự, nhưng không cung cấp request/response ID. Correlation nằm trong application protocol. Length-prefix/delimiter chỉ xác định ranh giới frame; request ID xác định frame response thuộc request nào.

### TLS

`SslHandler` giải mã TLS records trước khi application framing/decoder đọc plaintext. TLS không thay thế request ID. Response sau khi giải mã vẫn phải mang ID để client ghép đúng promise.

### UDP

UDP có ranh giới datagram, nhưng không đảm bảo giao datagram, thứ tự hoặc không trùng. Request ID vẫn hữu ích để ghép response với request, đặc biệt khi có retry. Tuy nhiên protocol UDP còn cần timeout, retransmission, duplicate suppression, sequence, giới hạn datagram và chống amplification. Correlation ID không tự tạo độ tin cậy như TCP.

### Kết hợp nhiều Channel

Một client có thể mở nhiều TCP Channel tới cùng server. Mỗi Channel có pending map riêng và ID sequence riêng; response phải được xử lý trong đúng Channel đã gửi request. Nếu chuyển pending map sang cấp client, key phải bao gồm connection/session identity, không chỉ request ID.

## 23. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm thử codec và handler trong bộ nhớ. Ta cần xác nhận:

- Request encoder ghi đúng request ID;
- Correlation handler gửi request qua encoder đúng pipeline;
- Hai request có thể nhận response đảo thứ tự;
- Timeout/write failure/Channel inactive dọn pending;
- Response lạ không hoàn tất request khác;
- Mỗi pending promise chỉ hoàn tất một lần.

### 23.1. Test out-of-order response

Test cô lập correlation handler không cần codec: request outbound được lấy dưới dạng DTO `Request`, response được đưa trực tiếp vào handler.

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.Future;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class ResponseCorrelationHandlerTest {
    @Test
    void correlatesResponsesThatArriveOutOfOrder() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler();
        EmbeddedChannel ch = new EmbeddedChannel(handler);

        try {
            Future<Response> first =
                handler.request("FIRST", 1, TimeUnit.MINUTES);
            Future<Response> second =
                handler.request("SECOND", 1, TimeUnit.MINUTES);

            Request request1 = ch.readOutbound();
            Request request2 = ch.readOutbound();

            assertNotNull(request1);
            assertNotNull(request2);
            assertNotEquals(request1.requestId, request2.requestId);

            // Response thứ hai về trước.
            ch.writeInbound(new Response(
                request2.requestId, Response.TYPE_SUCCESS, "RESULT-2"));

            assertTrue(second.isSuccess());
            assertFalse(first.isDone());

            // Response đầu tiên về sau.
            ch.writeInbound(new Response(
                request1.requestId, Response.TYPE_SUCCESS, "RESULT-1"));

            assertTrue(first.isSuccess());
            assertEquals("RESULT-1", first.getNow().payload);
            assertEquals("RESULT-2", second.getNow().payload);
            assertEquals(0, handler.pendingCount());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test này chứng minh response được ghép theo ID, không theo thứ tự queue. Timeout dài để không ảnh hưởng test; `finishAndReleaseAll()` đóng channel và handler fail/cleanup pending còn lại nếu test thất bại giữa chừng.

### 23.2. Test Channel inactive fail mọi request

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.Future;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class CorrelationCloseTest {
    @Test
    void channelCloseFailsPendingRequests() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler();
        EmbeddedChannel ch = new EmbeddedChannel(handler);

        Future<Response> result =
            handler.request("WAIT", 1, TimeUnit.MINUTES);

        try {
            assertEquals(1, handler.pendingCount());
            ch.close();
            ch.runPendingTasks();

            assertTrue(result.isDone());
            assertFalse(result.isSuccess());
            assertEquals(0, handler.pendingCount());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

### 23.3. Test pipeline và wire format

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class CorrelatedClientPipelineTest {
    @Test
    void requestIdIsWrittenAndResponseCompletesSameFuture() {
        ResponseCorrelationHandler correlation =
            new ResponseCorrelationHandler();

        EmbeddedChannel ch = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                RequestEncoder.MAX_BODY_BYTES + 4, 0, 4, 0, 4),
            new ResponseDecoder(),
            new RequestEncoder(),
            correlation
        );

        try {
            Future<Response> result =
                correlation.request("PING", 1, TimeUnit.MINUTES);

            ByteBuf requestWire = ch.readOutbound();
            long requestId;
            try {
                assertNotNull(requestWire);
                assertEquals(14, requestWire.readInt());
                assertEquals(1, requestWire.readUnsignedByte());
                assertEquals(RequestEncoder.TYPE_REQUEST,
                    requestWire.readUnsignedByte());
                requestId = requestWire.readLong();

                byte[] payload = new byte[4];
                requestWire.readBytes(payload);
                assertEquals("PING",
                    new String(payload, StandardCharsets.UTF_8));
            } finally {
                if (requestWire != null) requestWire.release();
            }

            // Tạo response frame đúng format, rồi chia thành hai mảnh.
            ByteBuf response = Unpooled.buffer();
            response.writeInt(14);
            response.writeByte(1);
            response.writeByte(Response.TYPE_SUCCESS);
            response.writeLong(requestId);
            response.writeBytes("PONG".getBytes(StandardCharsets.UTF_8));

            byte[] wire = new byte[response.readableBytes()];
            response.readBytes(wire);
            response.release();

            ch.writeInbound(Unpooled.wrappedBuffer(
                Arrays.copyOfRange(wire, 0, 5)));
            assertFalse(result.isDone());

            ch.writeInbound(Unpooled.wrappedBuffer(
                Arrays.copyOfRange(wire, 5, wire.length)));

            assertTrue(result.isSuccess());
            assertEquals(requestId, result.getNow().requestId);
            assertEquals("PONG", result.getNow().payload);
            assertEquals(0, correlation.pendingCount());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test pipeline xác nhận outbound đi qua `RequestEncoder`, inbound đi qua frame decoder và response decoder, rồi correlation handler hoàn tất đúng promise. Hai mảnh response mô phỏng TCP fragmentation; test không mở socket thật.

### 23.4. Test response không có pending ID

Gửi một `Response` với ID không có trong map. Handler phải tăng counter late/unknown và không hoàn tất bất kỳ promise nào khác. Có thể mở rộng test out-of-order để chèn response lạ giữa hai response hợp lệ.

### Giới hạn của EmbeddedChannel

Nó không kiểm chứng TCP kernel, TLS handshake, packet loss, socket partial write, scheduling nhiều thread thật, throughput hoặc backpressure với slow peer. Hãy thêm integration test với client/server TCP thật cho timeout, disconnect, reconnect, response đảo thứ tự và tải nhiều request đồng thời.

## 24. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Ghép response theo thứ tự gửi | Response out-of-order hoàn tất nhầm promise | Dùng request ID và pending map |
| Đăng ký pending sau khi write | Response nhanh có thể đến trước entry | Đưa pending vào map trước write |
| Server tạo ID mới cho response | Client không tìm thấy pending | Echo đúng request ID |
| Dùng map global nhưng key chỉ là request ID | Hai Channel có thể trùng ID | Scope map theo Channel hoặc thêm connection key |
| Không xóa pending khi timeout | Map tăng vô hạn | Remove entry và cancel timer |
| Timeout xóa entry mới cùng ID | Callback cũ phá request khác | Kiểm tra identity pending entry |
| Channel đóng nhưng caller vẫn chờ | Promise chỉ fail khi timeout | Fail all trong `channelInactive` |
| Write failure không dọn pending | Future treo hoặc timer còn chạy | Listener fail và remove đúng entry |
| Cancel future nhưng tưởng server dừng | Side effect vẫn có thể tiếp tục | Protocol cancel riêng nếu cần |
| Response đến muộn được ghép vào ID tái sử dụng | Sai kết quả request | Tránh tái sử dụng sớm; dùng epoch nếu cần |
| Xem response ERROR là write failure | Trộn business error với transport error | Hoàn tất response, caller kiểm tra type |
| Không giới hạn pending | OOM khi producer nhanh hơn server | In-flight limit, bounded queue, deadline |
| Dùng request ID làm idempotency key | Retry có thể lặp side effect | Trường idempotency riêng |
| Tin request ID là secret | Không có xác thực | Auth/TLS/authorization độc lập |
| Dùng HashMap từ nhiều thread | Race/corruption | Confine map vào EventLoop hoặc đồng bộ đúng |
| Chặn EventLoop bằng `sync()` | Làm đứng nhiều Channel | Listener/future bất đồng bộ |
| Không phân biệt streaming response | Remove pending quá sớm | Sequence và END marker |
| Chỉ test request đơn lẻ | Không phát hiện out-of-order | Test nhiều pending và đảo response |
| Chỉ test EmbeddedChannel | Bỏ sót network/TLS/flow control | Thêm integration test socket thật |

## 25. Bài tập thực hành

### Bài A — Ghép ba response đảo thứ tự

Gửi request ID 101, 102, 103; nhận response 103, 101, 102. Viết test chứng minh mỗi promise nhận đúng payload, không phụ thuộc thứ tự.

### Bài B — Thêm timeout

Thêm timeout 100 ms cho request. Khi timeout, pending entry phải bị remove, promise fail bằng `TimeoutException`. Sau đó gửi response cùng ID và xác nhận nó được xem là late response, không làm sống lại future đã fail.

### Bài C — Thử write failure

Đóng EmbeddedChannel hoặc thêm outbound handler từ chối request trước transport. Xác nhận write future failure làm pending promise fail và timer được cancel.

### Bài D — Request cancellation

Caller cancel future trước khi request task được thực thi và sau khi request đã được ghi. Xác định pending map có được dọn không, server có thể vẫn xử lý trong trường hợp nào và response muộn được xử lý ra sao.

### Bài E — Bounded in-flight

Đặt `maxPendingRequestsPerChannel=128`. Gửi 129 request mà chưa có response. Request thứ 129 phải bị từ chối hoặc được backpressure theo policy; không được tạo pending entry vượt hạn mức.

### Bài F — Reconnect và retry

Gửi một request có side effect, mô phỏng response bị mất và client reconnect. Thiết kế `requestId`, `connectionEpoch` và `idempotencyKey` sao cho retry không thực hiện nghiệp vụ hai lần.

### Bài G — Bidirectional request

Mở rộng protocol để server cũng gửi request tới client. Thiết kế namespace ID theo initiator hoặc dùng cặp `(origin, requestId)`. Kiểm thử hai request có cùng số sequence nhưng khác hướng.

### Bài H — Streaming response

Một request trả ba chunks. Thêm sequence và cờ END; pending entry chỉ kết thúc sau chunk cuối. Giới hạn bytes buffered khi consumer đọc chậm.

### Câu hỏi tự đánh giá

1. Vì sao TCP không bảo đảm response hoàn tất theo thứ tự request?
2. Correlation ID được tạo ở đâu và ai phải giữ nguyên nó?
3. Vì sao pending map phải được cập nhật trước `writeAndFlush`?
4. Vì sao pending map theo Channel có thể dùng `HashMap` nếu mọi thao tác chạy trên EventLoop?
5. Response out-of-order được ghép như thế nào?
6. Timeout cần xóa những state nào?
7. Vì sao response đến muộn không được ghép vào request mới có cùng ID?
8. Write future failure khác response lỗi protocol ở đâu?
9. Khi Channel inactive, các promise đang chờ cần được xử lý thế nào?
10. Caller cancel future có dừng server xử lý không?
11. Request ID khác idempotency key như thế nào?
12. Khi server cũng chủ động gửi request, cần mở rộng scope ID ra sao?
13. Một streaming request nên xóa pending lúc nào?
14. Vì sao giới hạn số pending request quan trọng với backpressure?
15. Correlation ID có phải secret hoặc cơ chế authorization không?
16. `EmbeddedChannel` kiểm chứng được những phần nào của correlation và còn thiếu integration test nào?
17. Vì sao server phải echo ID thay vì tạo một ID response khác?
18. Nếu retry qua connection mới, cần xem xét connection epoch và idempotency như thế nào?

## 26. Ghi nhớ

**Request ID nối một response với đúng request đang chờ, ngay cả khi nhiều request chạy đồng thời và response quay về không theo thứ tự gửi.** Mỗi Channel nên có pending map riêng hoặc một khóa đủ scope; đăng ký entry trước khi write; server giữ nguyên ID; response handler remove đúng entry, cancel timeout và hoàn tất promise. Write failure, timeout, cancel, Channel inactive và handler removal đều phải dọn pending. Response lạ/duplicate/late không được ghép vào request khác. Request ID không thay thế idempotency key, authentication hay application ACK. Muốn multiplexing an toàn, cần giới hạn pending/in-flight, xử lý reconnect và streaming rõ ràng, giữ state trên executor sở hữu Channel, rồi kiểm thử out-of-order, timeout và close bằng `EmbeddedChannel` kết hợp integration test TCP/TLS thật.

