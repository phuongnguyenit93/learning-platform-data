# Phân biệt một chiều, request–response và server push

## 1. Một kết nối TCP có thể phục vụ nhiều kiểu trao đổi

Một ứng dụng chat hoặc hệ thống giám sát thường có ba nhu cầu cùng lúc:

- Thiết bị gửi telemetry lên server và không cần chờ một phản hồi nghiệp vụ cho từng bản tin.
- Client gửi lệnh và cần nhận kết quả tương ứng.
- Server chủ động gửi cảnh báo hoặc trạng thái mới xuống client khi có sự kiện.

Đó là ba **mẫu tương tác ở tầng ứng dụng**: one-way, request–response và server push. Chúng mô tả ai khởi tạo message và message có cần phản hồi nghiệp vụ hay không.

Điểm dễ nhầm là TCP không phải giao thức một chiều. Một kết nối TCP đã thiết lập là một byte stream **full-duplex**: hai đầu đều có thể gửi và nhận dữ liệu độc lập. Ứng dụng có thể chọn chỉ dùng một hướng, dùng request–response hoặc cho server push trên chính kết nối đó.

Bài **“Phân biệt một chiều, request–response và server push”** thuộc chương **TCP server** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**. Mô-đun học cách xây dựng client/server bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và TCP/UDP; đồng thời rèn quản lý ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel và tránh chặn event loop.

**Điều cần phân biệt:** TCP ACK xác nhận dữ liệu ở tầng transport đã được TCP peer nhận theo cơ chế TCP. Nó không chứng minh ứng dụng peer đã parse message, ghi dữ liệu vào database hoặc hoàn tất nghiệp vụ. Nếu nghiệp vụ cần xác nhận, protocol phải định nghĩa application-level acknowledgment.

## 2. Ba mẫu tương tác ở tầng ứng dụng

```mermaid
flowchart TB
    subgraph O["One-way — gửi một chiều"]
      O1["Sender"] -->|"Event / telemetry"| O2["Receiver"]
    end
    subgraph R["Request–response — yêu cầu và kết quả"]
      R1["Client"] -->|"Request + requestId"| R2["Server"]
      R2 -->|"Response + cùng requestId"| R1
    end
    subgraph P["Server push — server chủ động gửi"]
      P1["Client đăng ký subscription"] --> P2["Server"]
      P2 -->|"Event khi có thay đổi"| P1
    end
```

| Mẫu | Ai thường khởi tạo? | Có phản hồi nghiệp vụ? | Ví dụ |
| --- | --- | --- | --- |
| **One-way** | Một phía gửi | Không bắt buộc cho từng message | Telemetry, log, event ingest |
| **Request–response** | Client gửi request | Có response tương ứng | Đăng nhập, truy vấn, tạo đơn |
| **Server push** | Server gửi sau subscription hoặc theo sự kiện | Không cần request mới ngay trước mỗi event | Chat notification, giá realtime, cảnh báo |

Các mẫu này có thể cùng tồn tại trên một Channel. Ví dụ client gửi SUBSCRIBE, sau đó gửi request GET_STATUS, trong lúc server đẩy ALERT bất kỳ lúc nào.

### 2.1. Đây là contract của application protocol

TCP chỉ cung cấp luồng byte có thứ tự trên một kết nối. Nó không biết PING là request, ALERT là push hay METRIC là telemetry. Các ý nghĩa đó phải được định nghĩa trong wire protocol: message type, request ID, event ID, version, payload và quy tắc lỗi.

## 3. TCP full-duplex và vai trò của Netty Channel

Sau khi TCP handshake hoàn tất, hai đầu có thể gửi dữ liệu đồng thời. Một Channel Netty đại diện cho kết nối hoặc endpoint I/O và cung cấp API bất đồng bộ để đọc, ghi, đóng kết nối và truy cập pipeline.

```text
Client process                         Server process
    |                                       |
    |------ TCP connect / accept ---------->|
    |                                       |
    |---- request / telemetry ------------>|
    |<--- response / server event ----------|
    |---- another request ----------------->|
    |<--- push event ------------------------|
    |                                       |
    |<========== full-duplex ==============>|
```

Ở phía server, ServerChannel lắng nghe kết nối mới. Mỗi kết nối được accept tạo một child Channel riêng, có pipeline và lifecycle riêng. Nhiều child channel có thể được phân phối lên một số EventLoop hữu hạn.

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ApplicationChannelInitializer());

Channel serverChannel = bootstrap.bind(port).sync().channel();
```

`sync()` ở đây minh họa đoạn bootstrap trong main thread. Không gọi `sync()` hoặc `await()` để chờ I/O trong handler chạy trên EventLoop.

### 3.1. Một kết nối không đồng nghĩa một thread

Netty thường dùng event loop để phục vụ nhiều channel. Handler nhận callback khi có dữ liệu, ghi xong, channel writable thay đổi hoặc channel đóng. Không tạo một thread riêng cho mỗi message và không chặn EventLoop chờ response.

## 4. One-way: gửi message không chờ phản hồi nghiệp vụ

Trong mẫu one-way, sender gửi một message và tiếp tục công việc. Receiver xử lý message theo contract, nhưng không gửi response cho từng message.

Ví dụ thiết bị gửi telemetry:

```text
DEVICE → SERVER
type = TELEMETRY
deviceId = sensor-17
sequence = 8201
payload = temperature=24150 milli-C
```

Server có thể parse, validate, đưa vào queue hoặc lưu trữ. Client không đợi một TelemetryResponse cho từng bản tin.

### 4.1. One-way không có nghĩa fire-and-forget chắc chắn thành công

Sau khi gọi:

```java
ChannelFuture writeFuture = channel.writeAndFlush(message);
```

future báo kết quả của thao tác ghi trong pipeline/transport theo contract Netty. Nếu future thành công, điều đó không chứng minh business handler phía server đã xử lý hoặc dữ liệu đã commit vào database.

| Mức | Điều có thể kết luận |
| --- | --- |
| writeAndFlush future thành công | Netty hoàn tất thao tác write theo contract của channel |
| TCP ACK | TCP peer xác nhận nhận byte theo TCP |
| Application ACK | Ứng dụng peer đã nhận/xác nhận message theo protocol |
| Durable ACK | Hệ thống đã xác nhận lưu bền vững theo contract cụ thể |
| Business result | Nghiệp vụ đã hoàn tất và có kết quả |

Đừng đặt tên metric messages_processed chỉ dựa trên số write future thành công.

### 4.2. Khi nào one-way phù hợp?

- Telemetry có thể tổng hợp hoặc lấy mẫu.
- Log/event có thể được gửi tới hệ thống ingest riêng.
- Notification không yêu cầu người gửi chờ kết quả ngay.
- Dữ liệu có thể được retry theo batch hoặc reconcile sau.
- Tần suất cao và sender cần tránh round trip cho từng message.

Không phù hợp nếu sender cần biết kết quả xử lý chính xác trước khi tiếp tục, hoặc thao tác có rủi ro cao mà không có cơ chế xác nhận, retry và idempotency.

### 4.3. Application acknowledgment theo batch

One-way có thể được bổ sung ACK theo batch hoặc theo sequence window:

```text
Sender                         Receiver
  |--- event seq 1 ------------->|
  |--- event seq 2 ------------->|
  |--- event seq 3 ------------->|
  |<-- ACK through seq 3 --------|
```

ACK này không còn là one-way thuần túy cho từng message, nhưng giảm round trip so với ACK từng event. Contract cần xác định ACK là đã nhận, đã validate hay đã ghi bền vững.

## 5. Request–response: ghép request với kết quả

Trong request–response, client gửi một request và server gửi response tương ứng. Một request nên có định danh để client biết response nào thuộc về thao tác nào.

```text
Client → Server
type: GET_DEVICE_STATUS
requestId: 1042
deviceId: sensor-17

Server → Client
type: DEVICE_STATUS
requestId: 1042
status: ONLINE
lastSeen: ...
```

requestId là correlation ID ở tầng protocol. Nó đặc biệt quan trọng khi client gửi nhiều request mà không chờ từng response một.

### 5.1. Request–response tuần tự

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request 1
    S-->>C: Response 1
    C->>S: Request 2
    S-->>C: Response 2
```

Cách đơn giản nhất là gửi một request, chờ response, rồi mới gửi request tiếp theo. Ưu điểm là dễ quản lý state và thứ tự. Nhược điểm là round-trip latency nối tiếp nhau có thể giới hạn throughput.

### 5.2. Multiplex nhiều request đồng thời

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request id=101
    C->>S: Request id=102
    C->>S: Request id=103
    S-->>C: Response id=102
    S-->>C: Response id=103
    S-->>C: Response id=101
```

Response có thể về khác thứ tự nếu server xử lý bất đồng bộ. Client dùng requestId để hoàn tất đúng future. Nếu protocol bắt buộc response theo thứ tự request, server hoặc client phải có cơ chế tuần tự/reorder rõ ràng.

### 5.3. Correlation ID không phải idempotency key

- requestId dùng để ghép response với request đang chờ.
- idempotencyKey giúp server nhận diện lần retry của cùng một thao tác nghiệp vụ.
- eventId định danh một event được phát.
- sequence xác định vị trí event trong một stream.

Một ID có thể dùng chung nhiều vai trò nếu protocol định nghĩa rõ, nhưng không nên mặc định chúng thay thế nhau.

## 6. Pending request map ở client

Client bất đồng bộ thường giữ map từ requestId tới promise/future đang chờ. Khi response tới, handler tìm đúng entry, hoàn tất promise rồi xóa entry. Khi timeout hoặc write thất bại, entry cũng phải được xóa.

Một thiết kế đơn giản giữ state trên EventLoop của channel:

```java
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.ScheduledFuture;

public final class PendingRequest {
    final long requestId;
    final Promise<Response> promise;
    ScheduledFuture<?> timeoutTask;

    PendingRequest(long requestId, Promise<Response> promise) {
        this.requestId = requestId;
        this.promise = promise;
    }
}
```

Handler minh họa:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.ScheduledFuture;
import java.nio.channels.ClosedChannelException;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class ClientResponseHandler
        extends SimpleChannelInboundHandler<Response> {

    private final Map<Long, PendingRequest> pending = new HashMap<>();

    public Future<Response> sendRequest(
            ChannelHandlerContext ctx,
            Request request,
            long timeoutMillis) {

        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException(
                "Call sendRequest on the channel EventLoop");
        }

        Promise<Response> promise = ctx.executor().newPromise();
        PendingRequest entry =
            new PendingRequest(request.requestId(), promise);

        if (pending.putIfAbsent(request.requestId(), entry) != null) {
            promise.setFailure(
                new IllegalArgumentException("Duplicate requestId"));
            return promise;
        }

        entry.timeoutTask = ctx.executor().schedule(() -> {
            PendingRequest removed = pending.remove(request.requestId());
            if (removed != null) {
                removed.promise.tryFailure(
                    new TimeoutException("Request timed out"));
            }
        }, timeoutMillis, TimeUnit.MILLISECONDS);

        ctx.writeAndFlush(request).addListener(write -> {
            if (!write.isSuccess()) {
                PendingRequest removed = pending.remove(request.requestId());
                if (removed != null) {
                    removed.timeoutTask.cancel(false);
                    removed.promise.tryFailure(write.cause());
                }
            }
        });

        return promise;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Response response) {
        PendingRequest entry = pending.remove(response.requestId());
        if (entry == null) {
            // Response trễ, trùng hoặc request đã timeout/cancel.
            recordUnexpectedResponse(response);
            return;
        }

        entry.timeoutTask.cancel(false);
        entry.promise.trySuccess(response);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        for (PendingRequest entry : pending.values()) {
            entry.timeoutTask.cancel(false);
            entry.promise.tryFailure(new ClosedChannelException());
        }
        pending.clear();
        super.channelInactive(ctx);
    }
}
```

Đây là ví dụ minh họa cấu trúc; các kiểu Request, Response, TimeoutException, recordUnexpectedResponse cần được cung cấp trong ứng dụng. HashMap an toàn trong ví dụ vì mọi thao tác được ràng buộc trên cùng EventLoop. Nếu gọi từ thread khác, hãy schedule thao tác lên ctx.executor() thay vì truy cập map trực tiếp.

Trong implementation production, cần xử lý cả handlerRemoved, cancellation từ caller, request ID wraparound, giới hạn số pending request, timeout policy và shutdown. Không để map tăng không giới hạn khi peer không phản hồi.

## 7. Timeout, retry và idempotency

Timeout có nghĩa client không nhận response trong khoảng thời gian quy định. Nó **không chứng minh** server chưa thực hiện thao tác.

```text
Client                 Server
  |--- CREATE_ORDER ---->|
  |                      | commit order
  |      response lost   |
  |--- timeout           |
  |--- retry ------------>|
```

Nếu server xử lý retry như lệnh mới, có thể tạo hai đơn hàng. Với thao tác có side effect, dùng idempotency key và lưu kết quả theo key trong phạm vi phù hợp.

Quy tắc:

- Timeout theo SLA và loại request.
- Retry có backoff và jitter; không retry vô hạn.
- Chỉ retry thao tác an toàn hoặc có idempotency contract.
- Giới hạn retry budget theo request và toàn client.
- Phân biệt lỗi kết nối, lỗi tạm thời và lỗi nghiệp vụ không retry được.
- Response trễ sau timeout được xử lý như response không còn waiter.
- Server deduplicate idempotency key trong thời gian lưu giữ đã định nghĩa.

### 7.1. Request cancellation

Caller có thể hủy request khi không còn cần kết quả. Hủy promise phía client không tự dừng công việc ở server. Nếu protocol cần hủy thật, định nghĩa message CANCEL với request ID, đồng thời server chỉ hủy nếu operation còn có thể dừng an toàn.

## 8. Server push: server gửi dữ liệu không cần request mới

Server push là mẫu server chủ động phát event xuống client đã kết nối, thường sau khi client đăng ký nhận một loại dữ liệu.

```text
Client → Server: SUBSCRIBE topic="device/sensor-17"
Server → Client: SUBSCRIBED subscriptionId="sub-91"

... một lúc sau ...

Server → Client: EVENT
  subscriptionId="sub-91"
  eventId="evt-820"
  sequence=820
  payload={ "temperatureMilliC": 24150 }
```

Client không cần gửi request ngay trước mỗi EVENT. Server có thể gửi notification khi trạng thái thay đổi.

### 8.1. Push cần subscription contract

Một protocol push cần định nghĩa:

- Client đăng ký và hủy đăng ký như thế nào?
- Một channel có thể có nhiều subscription không?
- Subscription có phạm vi theo user, tenant hay resource?
- Event nào được phép gửi tới client nào?
- Có sequence number hoặc event ID không?
- Event có thể bị lặp hoặc bỏ lỡ không?
- Client reconnect có replay event cũ không?
- Subscription có hết hạn khi channel đóng không?

Không gửi push chỉ dựa trên một Channel còn active. Server phải kiểm tra authorization và quyền subscribe của principal.

### 8.2. Push không đồng nghĩa broadcast cho mọi client

Server có thể có hàng nghìn kết nối, nhưng mỗi event chỉ thuộc một nhóm subscriber. Cần quản lý membership theo topic/tenant/user, loại bỏ channel inactive và giới hạn fan-out.

Ví dụ đơn giản dùng ChannelGroup:

```java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

ChannelGroup subscribers =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

// Khi client subscribe sau khi đã được authorize:
subscribers.add(ctx.channel());

// Khi phát một event tới nhóm:
subscribers.writeAndFlush(event);
```

Đây chỉ là ví dụ quản lý nhóm. Production cần nhiều group theo topic, xác thực quyền, cleanup khi unsubscribe/channelInactive, giới hạn fan-out và chính sách khi subscriber chậm. Không dùng một group toàn cục cho mọi loại event nếu điều đó làm lộ dữ liệu giữa tenant.

Event dùng để broadcast nên là dữ liệu immutable trong suốt thời gian encode/ghi. Nếu payload chứa mảng byte hoặc collection mutable, không sửa nội dung sau khi phát; hãy tạo snapshot hoặc một message immutable phù hợp với serializer.

## 9. Một Channel có thể mang cả response và push

Khi request–response và push dùng chung TCP connection, client cần phân biệt loại message. Ví dụ envelope:

```json
{
  "version": 1,
  "type": "RESPONSE",
  "requestId": 1042,
  "payload": { "status": "ONLINE" }
}
```

```json
{
  "version": 1,
  "type": "EVENT",
  "subscriptionId": "sub-91",
  "eventId": "evt-820",
  "sequence": 820,
  "payload": { "temperatureMilliC": 24150 }
}
```

Client dispatcher phân luồng:

- RESPONSE: tìm pending request theo requestId.
- EVENT: tìm subscription theo subscriptionId, đưa tới consumer.
- ERROR: xử lý lỗi protocol/nghiệp vụ theo request ID nếu có.
- PING/PONG: heartbeat theo contract.

Không dựa vào “message đầu tiên là response, message tiếp theo là push”. Khi server có thể gửi push bất kỳ lúc nào, thứ tự xen kẽ là bình thường.

### 9.1. Push có thể đến trước response

Ví dụ client gửi SUBSCRIBE, server xác nhận subscription và ngay sau đó event mới được phát. Protocol cần quy định response SUBSCRIBED phải được ghi trước event đầu tiên hoặc event mang sequence/replay token để client xử lý race.

Một thiết kế dễ hiểu là server hoàn tất đăng ký và gửi SUBSCRIBED trước, sau đó mới cho phép publisher gửi event cho subscription đó trên cùng channel event loop.

## 10. One-way, request–response và push có thể kết hợp

```mermaid
sequenceDiagram
    participant C as Client
    participant S as TCP Server
    C->>S: TELEMETRY (one-way)
    C->>S: GET_STATUS requestId=11
    S-->>C: STATUS responseId=11
    C->>S: SUBSCRIBE topic=alerts
    S-->>C: SUBSCRIBED subscriptionId=7
    S-->>C: ALERT eventId=900
    C->>S: ACK_EVENT eventId=900
    C->>S: PING requestId=12
    S-->>C: PONG responseId=12
```

Ở đây telemetry không có ACK riêng; status và ping có request–response; alert là server push, nhưng application có thể gửi ACK event nếu cần xác nhận đã xử lý.

Đừng gắn một kiểu giao tiếp cố định với một socket. Hãy xác định semantics theo từng message type.

## 11. Xây dựng message envelope

Một envelope thống nhất giúp dispatcher phân biệt message type và correlation:

```java
public enum MessageType {
    REQUEST,
    RESPONSE,
    EVENT,
    ACK,
    ERROR,
    PING,
    PONG
}

public record Envelope(
    int protocolVersion,
    MessageType type,
    long requestId,
    String eventId,
    String subscriptionId,
    long sequence,
    byte[] payload
) {}
```

Đây là model minh họa. Protocol thật cần định nghĩa field nào có mặt cho từng type, độ dài tối đa, cách encode payload, byte order nếu binary và quy tắc unknown type.

| Type | Field bắt buộc | Mục đích |
| --- | --- | --- |
| REQUEST | requestId, payload | Yêu cầu server thực hiện |
| RESPONSE | requestId, payload hoặc error | Trả kết quả request |
| EVENT | eventId, subscriptionId, sequence, payload | Server push |
| ACK | eventId hoặc sequence | Xác nhận event theo contract |
| ERROR | code, message, requestId nếu liên quan | Báo lỗi |
| PING/PONG | nonce hoặc requestId | Kiểm tra liveness |

Không dùng một field id không phân biệt cho request, event, subscription và sequence nếu semantics không rõ.

## 12. Pipeline Netty cho protocol hai chiều

Một pipeline TCP có thể gồm:

```java
ch.pipeline().addLast(
    sslHandler,
    new LengthFieldBasedFrameDecoder(
        MAX_FRAME_LENGTH, 0, 4, 0, 4),
    new LengthFieldPrepender(4),
    new EnvelopeDecoder(),
    new EnvelopeEncoder(),
    new ApplicationDispatcher()
);
```

Inbound:

1. SslHandler giải mã TLS record thành plaintext bytes.
2. LengthFieldBasedFrameDecoder tách một frame hoàn chỉnh.
3. EnvelopeDecoder deserialize payload thành envelope.
4. ApplicationDispatcher phân luồng REQUEST/RESPONSE/EVENT.

Outbound đi ngược từ dispatcher:

1. EnvelopeEncoder mã hóa envelope thành bytes.
2. LengthFieldPrepender thêm length prefix.
3. SslHandler mã hóa TLS.
4. Transport gửi bytes.

Thứ tự trên giả định encoder nhận object Envelope, tạo ByteBuf payload, và prepender thêm prefix. Đảm bảo MAX_FRAME_LENGTH khớp kích thước prefix/payload theo contract; kiểm tra phiên bản và cấu hình codec cụ thể.

### 12.1. Dispatcher không nên làm nghiệp vụ nặng trên EventLoop

Dispatcher chỉ nên phân loại message, validate envelope cơ bản và chuyển tác vụ nặng sang executor có giới hạn. Khi worker hoàn tất, cập nhật state/write response trên EventLoop của channel.

Không gọi database đồng bộ, Future.get(), sync() hoặc sleep trong callback. Một handler chậm có thể làm trễ mọi channel cùng EventLoop.

## 13. Response và push cần chung quy tắc ordering

Trên một TCP connection, byte được gửi theo thứ tự đã ghi vào outbound stream. Nhưng nếu nhiều thread cùng gọi write, thứ tự nghiệp vụ có thể không giống thứ tự sự kiện phát sinh.

Để đảm bảo ordering cần:

- Quy mọi thao tác ghi qua EventLoop của channel.
- Gán sequence number tại nơi có thẩm quyền thứ tự.
- Nếu response phải đi trước event, thực hiện cả hai thao tác theo cùng event-loop task.
- Không giả định completion của worker future theo thứ tự request.
- Với fan-out, định nghĩa thứ tự theo từng subscriber thay vì toàn hệ thống.

Một event push không được chèn giữa hai byte của một frame khác nếu framing/encoder được dùng đúng; outbound pipeline phát các frame như các message byte liên tục. Tuy nhiên, các frame có thể xen kẽ theo thứ tự enqueue giữa nhiều producer. Đừng tự ghép header và payload thành nhiều lần ghi không đồng bộ nếu cần atomic framing; hãy tạo một frame hoàn chỉnh rồi ghi.

## 14. Backpressure: client chậm thì server push phải làm gì?

Server push có thể tạo lượng dữ liệu lớn hơn tốc độ client đọc. Nếu server cứ gọi writeAndFlush() cho mọi event, outbound buffer và pending queue có thể tăng tới khi cạn bộ nhớ.

Theo dõi channel.isWritable() và cấu hình write buffer watermark:

```java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

Handler có thể phản ứng:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        resumePush(ctx.channel());
    } else {
        pausePush(ctx.channel());
    }
    ctx.fireChannelWritabilityChanged();
}
```

resumePush/pausePush là logic ứng dụng. Khi channel không writable, có thể:

- Tạm dừng producer cho subscriber.
- Gộp event có thể coalesce, ví dụ chỉ giữ trạng thái mới nhất.
- Drop event telemetry có thể mất theo contract.
- Đẩy event vào bounded durable queue nếu cần replay.
- Ngắt subscriber quá chậm theo policy.
- Giảm tốc độ publisher bằng flow-control ở tầng ứng dụng.

Không phải event nào cũng được phép drop. Alert tài chính hoặc command audit có thể cần lưu bền vững/replay; telemetry trạng thái mới nhất có thể chỉ cần coalesce.

### 14.1. Quota theo channel và toàn server

Ngoài watermark, đặt giới hạn số request đang chờ response, số event pending mỗi subscription, tổng bytes pending outbound mỗi channel, tổng bytes pending trên toàn server, kích thước queue và tuổi event tối đa, số subscription trên một principal, retry/replay rate.

Watermark là tín hiệu writability, không phải ngân sách memory toàn hệ thống.

## 15. Heartbeat, liveness và channel lifecycle

Kết nối TCP có thể tồn tại khi ứng dụng peer không còn phản hồi. Heartbeat ở tầng ứng dụng giúp phát hiện liveness theo contract:

```text
Client → Server: PING nonce=abc
Server → Client: PONG nonce=abc
```

Hoặc server chủ động ping client nếu protocol yêu cầu. Đặt timeout dựa trên network latency, scheduling và idle policy. Đừng coi TCP keepalive, heartbeat và application response là cùng một thứ.

Các event Netty thường cần xử lý:

- channelActive: kết nối đã active, thiết lập session state.
- channelInactive: kết nối đóng, xóa pending requests/subscriptions.
- exceptionCaught: xử lý lỗi và quyết định close/forward.
- channelWritabilityChanged: pause/resume producer.
- handlerAdded/handlerRemoved: quản lý tài nguyên gắn với handler.

Khi channel đóng, phải fail pending request, hủy timeout, unregister subscription, giải phóng retained buffers/queue và tránh giữ reference tới channel lâu hơn cần thiết.

## 16. Server push và reconnect: sequence, replay, resync

TCP connection mất thì state trong bộ nhớ của channel không tự khôi phục. Khi client reconnect, server và client cần quy định subscription có được tạo lại và event bị lỡ được xử lý thế nào.

Một event có thể chứa eventId định danh duy nhất, sequence số thứ tự trong stream, subscriptionId, cursor vị trí client đã xác nhận và occurredAt nếu timestamp semantics được định nghĩa.

Ví dụ:

```text
Client reconnect:
  SUBSCRIBE topic=orders
  resumeAfterSequence=820

Server:
  SUBSCRIBED currentSequence=825
  EVENT sequence=821
  EVENT sequence=822
  ...
  EVENT sequence=825
```

Đây là replay contract. Server phải lưu event đủ lâu hoặc có cơ chế snapshot/resync. Nếu không có dữ liệu lịch sử, hãy gửi snapshot trạng thái hiện tại và chỉ rõ client không nhận được mọi event trong khoảng mất kết nối.

### 16.1. At-most-once, at-least-once và effectively-once

- **At-most-once:** event có thể mất nhưng không được phát lại; phù hợp một số telemetry không quan trọng.
- **At-least-once:** retry/replay để giảm mất dữ liệu, client có thể nhận trùng.
- **Effectively-once:** dùng event ID, deduplication và xử lý idempotent để đạt hiệu quả gần một lần trong phạm vi được định nghĩa.

Không hứa exactly-once end-to-end chỉ vì TCP đảm bảo thứ tự byte trong một connection. Reconnect, retry, crash và commit nghiệp vụ tạo ra bài toán khác.

## 17. Bảo mật subscription và phân quyền push

Server push là đường server chủ động gửi dữ liệu; lỗi phân quyền có thể làm rò rỉ dữ liệu giữa user hoặc tenant.

- Xác thực peer trước khi nhận subscription.
- Authorize từng topic/resource theo principal.
- Ràng buộc subscription với tenant/user session.
- Khi token/session hết hạn hoặc quyền thay đổi, thu hồi subscription.
- Giới hạn số topic và tốc độ đăng ký.
- Không tin subscriptionId do client tự đoán để nhận dữ liệu.
- Không gửi event nhạy cảm tới channel chỉ vì channel còn active.
- Log subscribe/unsubscribe và quyết định authorization mà không ghi token hoặc payload bí mật.

TLS bảo vệ kết nối, nhưng không tự quyết định client có quyền subscribe topic nào.

## 18. Kiểm thử bằng EmbeddedChannel

EmbeddedChannel giúp kiểm tra dispatcher và handler logic không cần socket thật. Ví dụ minh họa handler nhận response và event trên cùng pipeline.

```java
public final class InboundDispatcher
        extends SimpleChannelInboundHandler<Envelope> {

    private final Consumer<Envelope> responseConsumer;
    private final Consumer<Envelope> eventConsumer;

    public InboundDispatcher(
            Consumer<Envelope> responseConsumer,
            Consumer<Envelope> eventConsumer) {
        this.responseConsumer = responseConsumer;
        this.eventConsumer = eventConsumer;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Envelope message) {
        switch (message.type()) {
            case RESPONSE -> responseConsumer.accept(message);
            case EVENT -> eventConsumer.accept(message);
            default -> ctx.fireChannelRead(message);
        }
    }
}
```

Envelope ở đây là object Java không reference-counted. Nếu envelope giữ ByteBuf hoặc một ReferenceCounted payload, phải quy định ownership khi dispatch/forward.

### 18.1. Response và push được phân luồng riêng

```java
@Test
void dispatchesResponseAndEventOnSameChannel() {
    List<Envelope> responses = new ArrayList<>();
    List<Envelope> events = new ArrayList<>();

    EmbeddedChannel channel = new EmbeddedChannel(
        new InboundDispatcher(responses::add, events::add)
    );

    try {
        Envelope response = Envelope.response(10, "OK");
        Envelope event = Envelope.event("evt-1", "sub-1", 7);

        channel.writeInbound(response);
        channel.writeInbound(event);

        assertEquals(List.of(response), responses);
        assertEquals(List.of(event), events);
    } finally {
        channel.finishAndReleaseAll();
    }
}
```

Các factory Envelope.response(...) và Envelope.event(...) là method do model ứng dụng định nghĩa. Test minh họa routing theo message type.

### 18.2. Test pending request timeout và cleanup

Khi kiểm thử pending request handler, cần xác minh:

- Request ID được thêm vào map trước khi write.
- Response đúng ID hoàn tất đúng promise.
- Response ID không tồn tại được ghi nhận là late/unexpected.
- Timeout loại entry khỏi map và fail promise.
- Write failure dọn entry và timeout task.
- channelInactive fail tất cả request còn pending.
- Duplicate request ID bị từ chối.
- Pending request quota chặn client gửi quá nhiều request.

Dùng EmbeddedChannel và executor/scheduler phù hợp của test; nếu dùng scheduled task, chạy pending tasks theo API của EmbeddedChannel thay vì sleep thực tế.

### 18.3. Test server push

Kiểm thử:

- Client subscribe sau khi authorization thành công.
- Event chỉ đến đúng subscriber.
- Unsubscribe ngăn event tiếp theo.
- Channel inactive tự unregister.
- Event sequence tăng đúng.
- Reconnect với cursor được replay hoặc yêu cầu snapshot.
- Channel không writable làm producer pause/coalesce/drop theo policy.
- Queue vượt quota có hành vi rõ ràng.

EmbeddedChannel kiểm tra handler và pipeline. Nó không mô phỏng đầy đủ TCP disconnect, TLS handshake, network partition, nhiều process server hoặc tốc độ client thật; các trường hợp đó cần integration/load test.

## 19. Ma trận lựa chọn mẫu tương tác

| Tiêu chí | One-way | Request–response | Server push |
| --- | --- | --- | --- |
| Latency sender chờ | Không chờ business response từng message | Chờ hoặc nhận future sau | Không có request ngay trước event |
| Correlation ID | Có thể không cần, event ID hữu ích | Thường bắt buộc | Event ID/sequence hữu ích |
| Timeout | Write/transport và ACK nếu có | Timeout request rõ ràng | Subscription/heartbeat/idle timeout |
| Retry | Batch/replay theo contract | Idempotency và retry budget | Replay theo cursor/sequence |
| Backpressure | Giới hạn ingest queue | Giới hạn pending requests | Giới hạn event queue/fan-out |
| Ordering | Sequence nếu cần | Request ID; response có thể out-of-order | Sequence theo subscription |
| Reconnect | Reconcile/batch resend | Retry an toàn theo idempotency | Resubscribe/replay/snapshot |
| Use case | Telemetry, log | Command/query | Notification, realtime feed |

Không chọn pattern chỉ vì ít code hơn. Chọn theo semantics cần bảo đảm khi timeout, mất kết nối, retry, client chậm và server restart.

## 20. Những lỗi thường gặp

**Lỗi 1 — Nghĩ TCP ACK nghĩa là nghiệp vụ đã xử lý.** ACK ở transport không phải application ACK hay durable commit.

**Lỗi 2 — Nghĩ TCP connection chỉ truyền một chiều.** TCP là full-duplex; ứng dụng chọn pattern tương tác.

**Lỗi 3 — Dùng thứ tự response để ghép request.** Dùng request ID, vì response có thể out-of-order.

**Lỗi 4 — Dùng request ID thay idempotency key.** Correlation và deduplication có mục tiêu khác nhau.

**Lỗi 5 — Retry thao tác tạo side effect mà không idempotent.** Có thể tạo kết quả trùng.

**Lỗi 6 — Coi server push như response không có request ID.** Push cần event ID, subscription và sequence semantics riêng.

**Lỗi 7 — Cho push và response chung connection nhưng không có message type.** Client không thể phân luồng đáng tin cậy.

**Lỗi 8 — Không cleanup pending request khi channelInactive.** Promise và map giữ memory hoặc treo caller.

**Lỗi 9 — Broadcast tới mọi Channel đang active.** Có nguy cơ rò dữ liệu và fan-out không kiểm soát.

**Lỗi 10 — Không xử lý client chậm.** Push queue và outbound buffer có thể tăng không giới hạn.

**Lỗi 11 — Gọi database đồng bộ trên EventLoop.** Một channel chậm có thể làm trễ nhiều channel cùng loop.

**Lỗi 12 — Nghĩ reconnect tự khôi phục event đã mất.** Cần cursor, replay, snapshot hoặc chấp nhận gap.

**Lỗi 13 — Đảm bảo exactly-once chỉ bằng TCP.** Retry, crash và commit nghiệp vụ cần deduplication/idempotency.

**Lỗi 14 — Giữ Channel hoặc ByteBuf trong static collection không cleanup.** Có thể giữ tài nguyên sau khi client đã đóng.

## 21. Checklist thiết kế protocol tương tác

Trước khi triển khai, trả lời:

1. Message nào one-way, message nào request–response, message nào server push?
2. TCP connection có dùng hai chiều đồng thời không?
3. Envelope có type, requestId, eventId, subscriptionId, sequence phù hợp không?
4. Application ACK xác nhận nhận, xử lý hay lưu bền vững?
5. Timeout, cancellation và retry được định nghĩa thế nào?
6. Thao tác có side effect có idempotency key không?
7. Response được phép out-of-order không?
8. Push cần subscription, authorization và unsubscribe ra sao?
9. Reconnect có replay, cursor hay snapshot không?
10. Client chậm thì pause, coalesce, drop, persist hay disconnect?
11. Pending requests, subscriptions, event queue và outbound bytes có quota không?
12. Channel inactive dọn promise, timeout, subscription và buffer nào?
13. TLS/authentication/authorization được kiểm tra ở đâu?
14. Test có bao phủ response/push xen kẽ, timeout, retry, duplicate và reconnect không?

## 22. Câu hỏi tự kiểm tra và bài tập

1. Vì sao TCP full-duplex không có nghĩa ứng dụng bắt buộc phải dùng hai chiều?
2. TCP ACK khác application ACK và durable ACK thế nào?
3. One-way phù hợp với telemetry trong điều kiện nào? Khi nào cần ACK theo batch?
4. Request ID có nhiệm vụ gì? Nó khác idempotency key thế nào?
5. Vì sao response có thể về khác thứ tự request?
6. Pending request map cần cleanup ở timeout, write failure và channelInactive ra sao?
7. Timeout có chứng minh server chưa thực hiện command không?
8. Retry CREATE_ORDER cần cơ chế gì để tránh tạo đơn trùng?
9. Server push cần những field nào để hỗ trợ subscription và replay?
10. Vì sao push và response chung TCP connection phải có message type?
11. Làm sao bảo đảm SUBSCRIBED được gửi trước event đầu tiên?
12. ChannelGroup có đủ để làm authorization và quản lý tenant không?
13. Khi channel không writable, producer push nên phản ứng thế nào?
14. Vì sao watermark không thay thế quota toàn server?
15. TCP reconnect có khôi phục event đã mất không?
16. At-most-once và at-least-once khác nhau ra sao?
17. EventLoop cần xử lý phần nào của dispatcher; phần nào nên offload?
18. EmbeddedChannel test được những gì và cần integration test cho phần nào?

**Bài tập thực hành:** xây dựng một TCP server Netty có ba message type: TELEMETRY (one-way), GET_STATUS/STATUS (request–response có request ID) và SUBSCRIBE/EVENT (server push). Dùng một envelope và framing length-prefix. Viết client có pending request map, timeout và cleanup khi channel đóng; thêm subscriber registry có authorization, sequence và unsubscribe. Dùng EmbeddedChannel kiểm tra response/event xen kẽ, response out-of-order, timeout, duplicate request ID, event push và ByteBuf ownership. Sau đó chạy integration test với client đọc chậm, reconnect giữa event stream và TLS; đo pending bytes, event loop latency và queue size.

## 23. Ghi nhớ

**One-way, request–response và server push là ba mẫu tương tác ở tầng ứng dụng chạy trên transport TCP full-duplex.** One-way không mặc định bảo đảm nghiệp vụ đã xử lý; request–response cần correlation ID, timeout, cleanup và idempotency khi retry; server push cần subscription, authorization, event ID/sequence, replay và backpressure. Một TCP Channel có thể mang cả response lẫn event, vì vậy envelope và dispatcher phải phân biệt message type rõ ràng. Trong Netty, quản lý state theo EventLoop, không chặn callback, giới hạn pending request/queue/outbound bytes và dọn toàn bộ tài nguyên khi channel đóng. Dùng EmbeddedChannel kiểm tra routing/lifecycle, rồi xác minh reconnect, TLS, client chậm và ordering bằng integration test.
