# Tách logic nghiệp vụ khỏi quản lý socket

> **Chương: TCP server**  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và TCP/UDP; quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop.  
> **Mục tiêu:** Sau bài học, bạn có thể thiết kế một TCP server trong đó **Netty chịu trách nhiệm kết nối, byte stream, codec và I/O**, còn **business service chịu trách nhiệm quy tắc nghiệp vụ**. Hai bên giao tiếp qua đối tượng Java bất biến và hợp đồng rõ ràng; business logic có thể được kiểm thử mà không cần mở socket.

## 1. Vì sao cần tách hai loại trách nhiệm?

Một ví dụ TCP server ban đầu thường đưa mọi thứ vào `channelRead0`:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {

    // Sai về tổ chức: parsing, database, nghiệp vụ và response
    // đều nằm trong một handler phụ thuộc Netty.
    int length = input.readInt();
    String operation = readOperation(input, length);

    User user = jdbcRepository.findUser(operation); // Blocking I/O!
    boolean allowed = user != null && user.isEnabled();

    ByteBuf reply = ctx.alloc().buffer();
    reply.writeBoolean(allowed);
    ctx.writeAndFlush(reply);
}
~~~

Đây là **ví dụ phản diện**, không phải chương trình đầy đủ: `readOperation`, `User` và `jdbcRepository` chỉ mô tả các phần bị trộn với nhau. Nó có một số vấn đề:

- Business rule gắn chặt với `ByteBuf` và `ChannelHandlerContext`.
- Mỗi unit test nghiệp vụ cần dựng pipeline/Channel hoặc mock Netty.
- Thay TCP bằng HTTP, gRPC hay job queue buộc sao chép logic.
- JDBC/HTTP blocking chạy trên EventLoop có thể làm chậm nhiều kết nối.
- Parser, domain error, transport error và cleanup buffer chen vào cùng hàm.
- Khó áp giới hạn kích thước, correlation ID, timeout và bảo mật theo đúng lớp.
- Handler có state dễ bị tái sử dụng sai giữa nhiều Channel.

**Nguyên tắc:** Chỉ transport adapter được biết về socket/Channel/ByteBuf. Business service xử lý những dữ liệu mà ứng dụng hiểu, không cần biết dữ liệu đến từ TCP hay từ test.

### 1.1. Mục tiêu không phải tạo thật nhiều lớp

Tách trách nhiệm có ích khi ranh giới phản ánh những thứ có thể thay đổi **độc lập**. Một server nhỏ vẫn có thể chỉ cần:

- `BusinessService`: quy tắc nghiệp vụ Java thuần;
- `WireProtocol`: đổi text theo giao thức thành request/response;
- `NettyHandler`: nhận request đã decode, gọi service, gửi response;
- `ServerBootstrap`: bind socket, dựng pipeline và shutdown.

Không cần đưa Spring, cơ sở dữ liệu hay microservices vào một bài Netty để chứng minh tính phân lớp.

## 2. Mô hình phụ thuộc đúng hướng

~~~mermaid
flowchart LR
    C["TCP client"] --> T["Netty transport / pipeline"]
    T --> P["Protocol adapter"]
    P --> A["Application handler"]
    A --> S["BusinessService interface"]
    S --> D["Business logic / domain"]
    D --> S
    S --> A
    A --> P
    P --> T
    T --> C
~~~

Sơ đồ mô tả **luồng thực thi**. Về **phụ thuộc mã nguồn**, domain và service contract không import Netty:

~~~text
transport.netty  ----> application.contract
       │                       ▲
       ├----> protocol --------┤
       │                       │
       └----> application.impl ┘

application.contract:
    BusinessRequest, BusinessReply, BusinessService

application.impl:
    DefaultBusinessService

protocol:
    WireProtocol.parse / WireProtocol.format

transport.netty:
    ServerBootstrap, ChannelInitializer, codecs, handler
~~~

Có thể dùng tổ chức thư mục như trên; ví dụ không bắt buộc phải có từng module build riêng.

| Tầng | Được biết | Không nên biết |
|---|---|---|
| TCP transport | Socket, Channel, EventLoop, Future, TLS, writeability | Cách tính quy tắc nghiệp vụ |
| Framing/codec | Header length, charset, message boundary, `ByteBuf` ownership | Repository hay chính sách kinh doanh |
| Protocol adapter | Cấu trúc wire: `id|command|payload`, lỗi malformed | EventLoop, socket lifecycle |
| Application handler | Gọi service, giới hạn in-flight, gửi response, ánh xạ lỗi | Chi tiết tính toán nghiệp vụ |
| Business service | DTO, business rules, dependency nghiệp vụ | Netty `ChannelHandlerContext`, `ByteBuf`, IP/port, flush |

**Định hướng then chốt:** Domain có thể chạy và được test trong JVM mà không tạo một `EventLoopGroup` nào.

## 3. Định nghĩa contract của ứng dụng trước

Ta dùng giao thức mẫu để dễ nối các tầng.

### 3.1. Wire format

Mỗi TCP frame được mã hóa:

~~~text
[4-byte unsigned payload length, big-endian][UTF-8 payload]
~~~

Payload request là một chuỗi:

~~~text
requestId|COMMAND|body
~~~

Ví dụ:

~~~text
17|UPPER|Xin chào Netty
18|COUNT|A🙂B
19|ECHO|xin|chao
~~~

Trong đó:

- `requestId` là số nguyên dương dạng ASCII decimal để correlation;
- `COMMAND` là token chữ hoa ASCII với độ dài giới hạn;
- `body` là phần còn lại của payload, **có thể chứa dấu `|`**;
- Response dùng `requestId|STATUS|body`;
- `STATUS` là `OK`, `BAD_COMMAND`, `OVERLOADED` hoặc `FAILED` trong ví dụ;
- Payload UTF-8 tối đa 8192 bytes; server kiểm tra trước khi decode thành String.

**Lưu ý:** Protocol mẫu không có authentication và không dùng requestId làm bằng chứng danh tính. Trong production, authorization phải dựa trên session/identity đã xác thực, không tin requestId do client tự điền.

### 3.2. DTO Java bất biến, không chứa Netty

Java 11 chưa có record chính thức; dùng class immutable để ví dụ chạy với Java 11:

~~~java
// BusinessRequest.java
public final class BusinessRequest {
    private final long id;
    private final String command;
    private final String body;

    public BusinessRequest(long id, String command, String body) {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        this.id = id;
        this.command = java.util.Objects.requireNonNull(command);
        this.body = java.util.Objects.requireNonNull(body);
    }

    public long id() {
        return id;
    }

    public String command() {
        return command;
    }

    public String body() {
        return body;
    }
}
~~~

~~~java
// BusinessReply.java
public final class BusinessReply {
    private final long id;
    private final String status;
    private final String body;

    private BusinessReply(long id, String status, String body) {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        if (!status.matches("[A-Z_]{1,24}")) {
            throw new IllegalArgumentException("invalid status");
        }
        this.id = id;
        this.status = status;
        this.body = java.util.Objects.requireNonNull(body);
    }

    public static BusinessReply of(
            long id, String status, String body) {
        return new BusinessReply(id, status, body);
    }

    public long id() {
        return id;
    }

    public String status() {
        return status;
    }

    public String body() {
        return body;
    }
}
~~~

DTO chỉ chứa primitive và String immutable; chúng không cần `retain()/release()`, không có `Channel` và không phụ thuộc IO thread. Có thể kiểm thử constructors/validation bằng JUnit thuần.

### 3.3. BusinessService độc lập transport

~~~java
// BusinessService.java
import java.util.concurrent.CompletionStage;

public interface BusinessService {
    CompletionStage<BusinessReply> handle(BusinessRequest request);
}
~~~

Trả về `CompletionStage` thay vì `ChannelFuture` là một lựa chọn có chủ đích:

- Service không import Netty;
- Adapter không cần biết nội bộ service tính toán thế nào;
- Service có thể trả kết quả tức thì, qua database async, hoặc qua executor;
- Caller (Netty adapter) quyết định ở đâu gửi response;
- Có thể dùng fake service trong `EmbeddedChannel` test.

Đây không phải yêu cầu mọi service phải bất đồng bộ. Với nghiệp vụ ngắn, service có thể trả `CompletableFuture.completedFuture(...)`.

## 4. Business logic thuần Java

Một service tối giản thực hiện ba lệnh:

- `ECHO`: trả nguyên body;
- `UPPER`: viết hoa theo `Locale.ROOT`;
- `COUNT`: đếm số Unicode code points của body (không đếm bytes);
- Lệnh khác: trả `BAD_COMMAND`.

~~~java
// DefaultBusinessService.java
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public final class DefaultBusinessService implements BusinessService {
    @Override
    public CompletionStage<BusinessReply> handle(
            BusinessRequest request) {

        final BusinessReply reply;

        switch (request.command()) {
            case "ECHO":
                reply = BusinessReply.of(
                    request.id(), "OK", request.body());
                break;

            case "UPPER":
                reply = BusinessReply.of(
                    request.id(), "OK",
                    request.body().toUpperCase(Locale.ROOT));
                break;

            case "COUNT":
                int count = request.body().codePointCount(
                    0, request.body().length());
                reply = BusinessReply.of(
                    request.id(), "OK", Integer.toString(count));
                break;

            default:
                reply = BusinessReply.of(
                    request.id(), "BAD_COMMAND", "unknown-command");
                break;
        }

        return CompletableFuture.completedFuture(reply);
    }
}
~~~

Service này không import `io.netty.*`, không biết request đến từ TCP hay HTTP. Cùng một service có thể được gọi từ unit test, command-line app hoặc một adapter khác.

### 4.1. Vì sao không dùng ctx.writeAndFlush trong service?

Nếu service gọi `ctx.writeAndFlush`:

- Service phải nhận `ChannelHandlerContext`;
- Unit test phải dựng Netty;
- Timeout/channel disconnect có thể bị xử lý ở nhiều chỗ;
- Thay wire format hoặc transport có thể kéo theo sửa business code.

Service chỉ nên trả `BusinessReply` hoặc ném/trả lỗi nghiệp vụ qua contract. **Chính adapter** chịu trách nhiệm encode/gửi response.

### 4.2. Lỗi nghiệp vụ và lỗi giao thức không giống nhau

| Loại lỗi | Ví dụ | Tầng phát hiện | Phản ứng |
|---|---|---|---|
| Wire malformed | Không có hai dấu `|` hoặc id không hợp lệ | Protocol decoder | Đóng kết nối hoặc báo bad-request theo protocol |
| Request hợp lệ, command không hỗ trợ | `NO_SUCH_COMMAND` | BusinessService | Reply `BAD_COMMAND` |
| Business dependency thất bại | Database timeout | BusinessService/adapter | Reply `FAILED` an toàn hoặc đóng kết nối |
| Frame quá lớn | Header length > max | Framing codec | Reject trước business |
| Write outbound thất bại | Peer đóng socket | Netty transport | Close/cleanup theo Channel lifecycle |

Không đưa `IOException` hoặc `ChannelFuture` vào business domain chỉ để báo “không gửi được bytes”.

## 5. Protocol adapter: parse và format không chạm socket

`WireProtocol` chuyển **String wire đã framing** thành DTO và ngược lại. Nó không biết Netty, socket hay bộ đếm in-flight.

~~~java
// WireProtocol.java
public final class WireProtocol {
    private WireProtocol() {}

    public static BusinessRequest parseRequest(String wire) {
        if (wire == null) {
            throw new IllegalArgumentException("null request");
        }

        int first = wire.indexOf('|');
        int second = first < 0 ? -1 : wire.indexOf('|', first + 1);

        if (first < 1 || first > 19
                || second <= first + 1) {
            throw new IllegalArgumentException("bad request shape");
        }

        String idText = wire.substring(0, first);

        // Chỉ chấp nhận decimal ASCII và tránh dấu +/-.
        for (int i = 0; i < idText.length(); i++) {
            char c = idText.charAt(i);
            if (c < '0' || c > '9') {
                throw new IllegalArgumentException("bad id");
            }
        }

        final long id;
        try {
            id = Long.parseLong(idText);
        } catch (NumberFormatException bad) {
            throw new IllegalArgumentException("id overflow", bad);
        }
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }

        String command = wire.substring(first + 1, second);
        if (!command.matches("[A-Z_]{1,16}")) {
            throw new IllegalArgumentException("bad command token");
        }

        // Dấu | trong body hợp lệ: chỉ hai dấu đầu là separator.
        String body = wire.substring(second + 1);
        return new BusinessRequest(id, command, body);
    }

    public static String formatReply(BusinessReply reply) {
        java.util.Objects.requireNonNull(reply);
        return reply.id() + "|" + reply.status() + "|" + reply.body();
    }
}
~~~

### 5.1. Vì sao parse chỉ hai dấu phân cách?

Giả sử request là:

~~~text
12|ECHO|hello|netty
~~~

Nếu dùng `String.split("\\|")` không kiểm soát số phần, có thể tách body thành hai trường. Parser trên tìm hai dấu đầu; phần body được giữ nguyên `"hello|netty"`. Protocol này không yêu cầu escape dấu `|` trong body.

### 5.2. Parser không làm I/O

`WireProtocol` không:

- Đọc socket hoặc gọi `readBytes`;
- Tự tạo/release `ByteBuf`;
- Gọi database hoặc business service;
- Gọi `ctx.fireChannelRead`;
- Chờ thread, EventLoop hay Future.

Nó là một hàm chuyển đổi có thể unit test trực tiếp, gồm cả dữ liệu malformed và boundary length.

### 5.3. UTF-8 strict và Unicode normalization là các quyết định riêng

`StringDecoder(StandardCharsets.UTF_8)` là tiện lợi nhưng chính sách xử lý malformed input phụ thuộc codec. Nếu giao thức yêu cầu từ chối mọi byte UTF-8 không hợp lệ, cần một `CharsetDecoder` dùng `CodingErrorAction.REPORT` hoặc decoder tương đương trước bước parse.

Không tự động trim/lowercase/normalize body trong transport adapter nếu giao thức/ứng dụng chưa quy định: chuỗi chuẩn hóa có thể ảnh hưởng chữ ký, định danh hoặc dữ liệu người dùng.

## 6. Netty adapters: chuyển ByteBuf và String thành DTO

Ta chia phần giao thức khỏi business thành hai handler:

- `RequestDecoder`: nhận `String` từ `StringDecoder`, gọi `WireProtocol.parseRequest` và phát `BusinessRequest`;
- `ReplyEncoder`: nhận `BusinessReply`, gọi `WireProtocol.formatReply`, giới hạn bytes UTF-8 rồi phát `String`.

~~~java
// RequestDecoder.java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.util.List;

public final class RequestDecoder
        extends MessageToMessageDecoder<String> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            String wire,
            List<Object> out) {
        try {
            out.add(WireProtocol.parseRequest(wire));
        } catch (IllegalArgumentException malformed) {
            throw new CorruptedFrameException(
                "Invalid request syntax", malformed
            );
        }
    }
}
~~~

~~~java
// ReplyEncoder.java
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageEncoder;
import io.netty.handler.codec.TooLongFrameException;

import java.util.List;

public final class ReplyEncoder
        extends MessageToMessageEncoder<BusinessReply> {

    private final int maxPayloadBytes;

    public ReplyEncoder(int maxPayloadBytes) {
        if (maxPayloadBytes <= 0) {
            throw new IllegalArgumentException("invalid max size");
        }
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            BusinessReply reply,
            List<Object> out) {

        String wire = WireProtocol.formatReply(reply);

        // Length-prefix đếm bytes sau UTF-8, không phải String.length().
        if (ByteBufUtil.utf8Bytes(wire) > maxPayloadBytes) {
            throw new TooLongFrameException(
                "Outbound reply exceeds max payload");
        }

        out.add(wire); // StringEncoder tiếp tục đổi String thành ByteBuf.
    }
}
~~~

### 6.1. Vì sao vẫn dùng StringEncoder/StringDecoder?

Đây là phân công trách nhiệm:

| Thành phần | Input | Output |
|---|---|---|
| `LengthFieldBasedFrameDecoder` | TCP ByteBuf stream | Một `ByteBuf` payload hợp lệ |
| `StringDecoder(UTF_8)` | Payload ByteBuf | String |
| `RequestDecoder` | String | BusinessRequest |
| `BusinessService` | BusinessRequest | CompletionStage BusinessReply |
| `ReplyEncoder` | BusinessReply | String wire |
| `StringEncoder(UTF_8)` | String wire | ByteBuf |
| `LengthFieldPrepender(4)` | ByteBuf | Length-prefixed outbound bytes |

Tầng nào cũng có hợp đồng rõ. Đổi từ text sang protobuf có thể thay codec/protocol adapters mà không phải sửa business service, miễn DTO và contract nghiệp vụ không đổi.

### 6.2. Không vô tình tạo auto-release kép

`MessageToMessageDecoder` và `MessageToMessageEncoder` quản lý reference-counted input thuộc các kiểu mà chúng xử lý. Ở đây input của `RequestDecoder` là String, của `ReplyEncoder` là `BusinessReply`, đều không phải reference-counted objects. ByteBuf inbound được `StringDecoder` xử lý theo contract của lớp codec; ByteBuf outbound thuộc pipeline sau `write`.

Nếu viết decoder tự forward chính `ByteBuf` input, phải kiểm tra auto-release/`retain()`. Đừng đưa `ByteBuf` vào DTO business rồi quên release khi async task bị cancel.

## 7. Application handler mỏng: chỉ điều phối, không tính nghiệp vụ

`ApplicationHandler` chỉ nhận `BusinessRequest`, gọi `BusinessService` và gửi `BusinessReply`. Nó nắm **state của một kết nối**: số request đang xử lý (`inFlight`). Không chia sẻ cùng instance handler cho nhiều child Channel.

### 7.1. Bản minh họa bất đồng bộ với CompletionStage

~~~java
// ApplicationHandler.java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.Objects;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;

public final class ApplicationHandler
        extends SimpleChannelInboundHandler<BusinessRequest> {

    private final BusinessService service;
    private final int maxInFlight;

    // Chỉ callback trên owner EventLoop mới sửa biến này.
    private int inFlight;

    public ApplicationHandler(BusinessService service, int maxInFlight) {
        this.service = Objects.requireNonNull(service);
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be > 0");
        }
        this.maxInFlight = maxInFlight;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            BusinessRequest request) {

        if (inFlight >= maxInFlight) {
            // Không đưa thêm request vào service.
            // Trả lỗi nhỏ rồi đóng để tránh spam OVERLOADED vô hạn.
            ctx.writeAndFlush(BusinessReply.of(
                request.id(), "OVERLOADED", "too-many-requests"))
               .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        inFlight++;

        final CompletionStage<BusinessReply> work;
        try {
            work = Objects.requireNonNull(
                service.handle(request), "service returned null stage");
        } catch (RuntimeException failure) {
            inFlight--;
            writeFailure(ctx, request.id());
            return;
        }

        // Completion có thể đến từ bất kỳ worker thread nào.
        work.whenComplete((reply, failure) -> {
            try {
                // Luôn quay về EventLoop của Channel để sửa state
                // và gửi response. Kể cả khi future đã complete ngay.
                ctx.executor().execute(() -> {
                    inFlight--;

                    if (!ctx.channel().isActive()) {
                        // Peer đã ngắt; không gửi response vào Channel cũ.
                        return;
                    }

                    BusinessReply response;
                    if (failure != null
                            || reply == null
                            || reply.id() != request.id()) {
                        response = BusinessReply.of(
                            request.id(), "FAILED", "internal-error");
                    } else {
                        response = reply;
                    }

                    ctx.writeAndFlush(response)
                       .addListener(
                           ChannelFutureListener.CLOSE_ON_FAILURE);
                });
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop đã ngừng nhận task: Channel đang shutdown.
                // Không có ByteBuf nào được giữ trong closure này.
                // Production còn phải dọn/cancel resource của service.
            }
        });
    }

    private static void writeFailure(
            ChannelHandlerContext ctx, long id) {
        ctx.writeAndFlush(
            BusinessReply.of(id, "FAILED", "internal-error"))
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Wire/framing error: không nên để domain sửa socket.
        // Production: ghi metric/log có kiểm soát, không log payload.
        ctx.close();
    }
}
~~~

**Tách lớp được bảo toàn:** business service không hề biết `ctx` hay socket. Chỉ adapter chuyển domain reply thành outbound write và quyết định đóng Channel khi protocol/transport lỗi.

### 7.2. Vì sao quay lại ctx.executor()?

`CompletionStage.whenComplete` có thể chạy ngay trong caller thread khi Future đã completed, hoặc trong thread xử lý database/worker khi Future hoàn tất. Đừng mặc định callback luôn ở EventLoop.

Khi cần cập nhật `inFlight` (state per Channel) và gọi outbound write có thứ tự nhất quán với các Channel events, hãy đưa tác vụ về `ctx.executor()`. Việc gọi `execute` không phải chờ đồng bộ, nên không block EventLoop.

### 7.3. Phân biệt adapter state và business state

`inFlight` là **trạng thái điều phối transport/application admission**, không phải business rule “tài khoản có quyền mua hay không”. Giới hạn pending request thuộc server adapter/config. Còn quy tắc tính UPPER/ECHO/COUNT nằm trong `BusinessService`.

### 7.4. Correlation ID và thứ tự response

Nếu hai request `7|...` và `8|...` được xử lý bất đồng bộ, response `8` có thể hoàn thành trước `7`. Demo dùng request ID trong reply để client đối chiếu. Nếu protocol bắt buộc response theo thứ tự nhận, cần một per-Channel ordered-response queue hoặc serialize xử lý; không được giả định `CompletionStage` hoàn thành theo thứ tự submit.

### 7.5. Giới hạn và trường hợp cần bổ sung

Đây là code học tập, không phải lifecycle manager production. `inFlight` được giảm khi Future hoàn thành trên EventLoop; nếu Channel đóng trước khi Future hoàn thành, task có thể vẫn chạy và giữ tài nguyên ứng dụng. Hệ thống thật cần cancellation/deadline, theo dõi các request đang chạy và cleanup khi `channelInactive`. Khi EventLoop ngừng nhận task, không còn an toàn để chỉnh `inFlight` từ worker thread; Channel/handler đã được đóng và state sẽ bị loại bỏ.

Đặc biệt, `maxInFlight` bảo vệ số request đang xử lý trên **một** Channel, nhưng không giới hạn tổng queue của service dùng chung. Tầng thực hiện business async phải có queue/budget toàn server.

## 8. ServerBootstrap chỉ dựng và quản lý transport

`ServerBootstrap` không tự hiểu nghiệp vụ. Nó bind địa chỉ, cấu hình boss/worker, child options và pipeline; injection một instance `BusinessService` qua constructor của handler.

### 8.1. Server hoàn chỉnh cho ví dụ

Mỗi đoạn Java được lưu thành file cùng package (hoặc mặc định cùng package trong ví dụ). Mã sau giả định đã có các lớp `BusinessRequest`, `BusinessReply`, `WireProtocol`, `BusinessService`, `DefaultBusinessService`, `RequestDecoder`, `ReplyEncoder` và `ApplicationHandler` ở các mục trước.

~~~java
// TcpServerMain.java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;

public final class TcpServerMain {
    private static final String HOST = "127.0.0.1";
    private static final int PORT = 9000;
    private static final int MAX_PAYLOAD_BYTES = 8192;
    private static final int MAX_IN_FLIGHT = 32;

    private static final ChannelGroup CHILDREN =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    public static void main(String[] args) throws InterruptedException {
        // Business được tạo/inject độc lập với Netty.
        final BusinessService service = new DefaultBusinessService();

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listener = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        CHILDREN.add(child);

                        child.pipeline()
                            // Inbound: TCP bytes -> frame.
                            .addLast("frameIn",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_PAYLOAD_BYTES + 4,
                                    0, 4, 0, 4))
                            // Outbound: ByteBuf -> length-prefixed.
                            .addLast("frameOut",
                                new LengthFieldPrepender(4))
                            // Inbound: ByteBuf -> String.
                            .addLast("stringIn",
                                new StringDecoder(StandardCharsets.UTF_8))
                            // Outbound: String -> ByteBuf.
                            .addLast("stringOut",
                                new StringEncoder(StandardCharsets.UTF_8))
                            // Outbound: BusinessReply -> String.
                            .addLast("replyOut",
                                new ReplyEncoder(MAX_PAYLOAD_BYTES))
                            // Inbound: String -> BusinessRequest.
                            .addLast("requestIn", new RequestDecoder())
                            // Handler per Channel, service có thể dùng chung
                            // nếu implementation thread-safe.
                            .addLast("application",
                                new ApplicationHandler(
                                    service, MAX_IN_FLIGHT));
                    }
                });

            listener = bootstrap.bind(HOST, PORT).sync().channel();
            System.out.println("Listening: " + listener.localAddress());

            // Main thread được phép chờ; EventLoop callback không được sync().
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }

            CHILDREN.close().awaitUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();

            // Nếu service có executor/connection pool riêng:
            // phải drain và đóng chúng theo lifecycle của application.
        }
    }
}
~~~

### 8.2. Đường inbound chính xác

~~~text
Client TCP bytes
  → frameIn: LengthFieldBasedFrameDecoder
      kiểm tra max 8192+4, tích lũy bytes chưa đủ
  → stringIn: StringDecoder(UTF-8)
      ByteBuf payload -> String
  → requestIn: RequestDecoder
      String wire -> BusinessRequest
  → application: ApplicationHandler
      gọi BusinessService.handle(request)
~~~

`LengthFieldBasedFrameDecoder` sẽ phát **0..N frames** từ một input chunk. Business service không phải biết TCP fragmentation/coalescing.

### 8.3. Đường outbound chính xác

~~~text
ApplicationHandler.ctx.writeAndFlush(BusinessReply)
  → replyOut: ReplyEncoder
      BusinessReply -> wire String, kiểm tra max byte length
  → stringOut: StringEncoder(UTF-8)
      String -> ByteBuf
  → frameOut: LengthFieldPrepender(4)
      thêm 4 byte length header
  → Netty transport -> TCP socket
~~~

Vì outbound đi **từ tail về head**, thứ tự đăng ký `frameOut`, `stringOut`, `replyOut`, `requestIn`, `application` là có chủ đích. `requestIn` là inbound handler nên outbound event đi qua nó mà không bị nó xử lý.

Đừng đảo `stringOut` và `frameOut`: prepender phải nhận ByteBuf sau StringEncoder, không phải String thô.

### 8.4. Parent Channel khác child Channel

- Listening `NioServerSocketChannel` dùng để accept.
- Mỗi `SocketChannel` child có pipeline riêng và được gắn với worker EventLoop.
- `CHILDREN` quản lý kết nối đã accept để shutdown; nó không chứa business logic.
- Đóng listener ngăn nhận kết nối mới nhưng không tự giải quyết mọi child Channel.
- Demo chờ listener đóng ở main; ứng dụng production cần tín hiệu shutdown, drain deadline và đóng service executor.

## 9. Tách I/O và business vẫn phải xử lý ownership

Nguyên tắc quan trọng: **BusinessService không nhận ByteBuf**. Lớp adapter chịu trách nhiệm chuyển dữ liệu thành immutable DTO trước khi request thoát khỏi Netty callback.

### 9.1. Boundary đúng

~~~text
ByteBuf network input
  → LengthFieldBasedFrameDecoder
  → StringDecoder
  → RequestDecoder
  → BusinessRequest (không reference-counted)
  → BusinessService
~~~

`StringDecoder` xử lý input ByteBuf theo contract của codec, không đưa ByteBuf vào object business. Service xử lý String/primitive nên không cần `retain/release`.

### 9.2. Boundary sai

~~~java
public CompletionStage<BusinessReply> handle(
        ByteBuf inbound,
        ChannelHandlerContext ctx) {

    return CompletableFuture.supplyAsync(() -> {
        // SAI: inbound có thể auto-release trước khi worker chạy.
        int command = inbound.readInt();
        // Domain bị phụ thuộc Netty/transport.
        ...
    });
}
~~~

Đây là ví dụ phản diện. Nếu giữ ByteBuf qua callback, phải copy/retain với ownership và cleanup; nhưng tốt hơn cho loại bài toán này là parse thành DTO bất biến ngay trong pipeline.

### 9.3. Outbound Future thất bại không trả buffer về caller

Gọi `ctx.writeAndFlush(reply)` chuyển message vào outbound pipeline; encoder tạo ByteBuf và pipeline/transport quản lý lifecycle của nó. Listener ở handler chỉ xử lý `ChannelFuture`, không tự release buffer mà encoder đã phát.

Nếu một encoder custom loại bỏ message thay vì forward, nó phải thực hiện cleanup/promise failure theo hợp đồng codec. Không giải phóng hai lần từ business layer.

## 10. Async business, bounded queue và EventLoop

Tách service khỏi Netty **không tự động** làm service non-blocking. Nếu implement `handle` bằng lời gọi JDBC đồng bộ rồi trả `completedFuture`, lời gọi JDBC vẫn đã chạy **ngay trên EventLoop** trước khi Future được trả về.

### 10.1. Mẫu sai: completedFuture sau công việc blocking

~~~java
@Override
public CompletionStage<BusinessReply> handle(BusinessRequest req) {
    Row row = blockingJdbcQuery(req.body()); // Chạy tại thread gọi!
    return CompletableFuture.completedFuture(
        BusinessReply.of(req.id(), "OK", row.value()));
}
~~~

`CompletableFuture.completedFuture` không biến công việc xảy ra trước nó thành bất đồng bộ.

### 10.2. Mẫu offload với queue có giới hạn

~~~java
// ExampleBlockingBusinessService.java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;

public final class ExampleBlockingBusinessService
        implements BusinessService {

    private final ExecutorService businessPool;
    private final BlockingRepository repository;

    public ExampleBlockingBusinessService(
            ExecutorService businessPool,
            BlockingRepository repository) {
        this.businessPool = Objects.requireNonNull(businessPool);
        this.repository = Objects.requireNonNull(repository);
    }

    @Override
    public CompletionStage<BusinessReply> handle(
            BusinessRequest request) {

        // supplyAsync trả ngay; code blocking ở worker pool.
        return CompletableFuture.supplyAsync(() -> {
            String value = repository.load(request.body());
            return BusinessReply.of(request.id(), "OK", value);
        }, businessPool);
    }
}
~~~

`BlockingRepository` đại diện interface nghiệp vụ do ứng dụng định nghĩa:

~~~java
public interface BlockingRepository {
    String load(String key);
}
~~~

### 10.3. Tạo pool bounded thay vì queue vô hạn

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor pool = new ThreadPoolExecutor(
    4,
    4,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(256),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

`AbortPolicy` làm task submission bị từ chối khi pool quá tải. Application handler bắt synchronous exception khi gọi service và trả `FAILED` trong demo; production có thể dùng một error contract riêng cho overload.

**Tránh `CallerRunsPolicy` với công việc blocking trong đường EventLoop**: khi queue đầy, policy đó có thể chạy task ngay trên thread gọi, tức EventLoop, làm mất mục tiêu offload.

### 10.4. CompletableFuture không là cơ chế cancellation toàn diện

Nếu request timeout hoặc Channel inactive, hủy Future không bảo đảm database call/HTTP blocking đang chạy bị ngắt. Repository/driver cần timeout riêng; service cần biết khi nào task được phép tiếp tục; executor cần cleanup queue khi shutdown.

Tầng transport quyết định request còn liên quan tới Channel nào, còn service quản lý cleanup tài nguyên nghiệp vụ. Đừng gửi `ChannelHandlerContext` sâu vào repository chỉ để hủy.

## 11. Backpressure đặt ở adapter, không phải business rule

Business service có thể trả dữ liệu nhanh hơn client nhận. Transport adapter biết:

- `Channel.isWritable()`;
- `channelWritabilityChanged()`;
- `WRITE_BUFFER_WATER_MARK`;
- `AUTO_READ`;
- Số pending writes và in-flight requests trên kết nối.

Business service **không nên** phải kiểm tra `isWritable()`: đó là trạng thái socket.

### 11.1. Các tầng phải có giới hạn độc lập

| Tầng | Giới hạn mẫu | Ai chịu trách nhiệm |
|---|---|---|
| Frame inbound | 8192 bytes | Framing codec |
| Request syntax | id và command hợp lệ | Protocol adapter |
| In-flight per Channel | 32 requests | ApplicationHandler |
| Worker queue | 256 tasks | Business executor |
| Response frame | 8192 bytes | ReplyEncoder |
| Pending outbound bytes | Watermarks | Netty transport |
| Global concurrency | Theo capacity server | Admission controller ứng dụng |
| Business deadline | Theo SLA | Service/use-case orchestration |

Một `maxInFlight` per Channel không đủ nếu có hàng nghìn Channel và mỗi Channel đều đạt giới hạn. Cần thêm global/tenant quota và monitoring, nhưng các hạn mức này nên được cấu hình rõ theo owner.

### 11.2. Dừng đọc khi quá tải

Một triển khai production có thể tắt `AUTO_READ` khi application backlog đạt ngưỡng và bật lại khi đã giảm:

~~~java
ctx.channel().config().setAutoRead(false);
// Sau khi backlog giảm trên chính EventLoop:
ctx.channel().config().setAutoRead(true);
~~~

Hai dòng là mẫu ý tưởng, **không đặt liên tiếp vô điều kiện**. Các thành phần kiểm soát đọc phải thống nhất một owner và watermark, tránh handler A tắt nhưng handler B bật đọc quá sớm.

Demo sử dụng phản hồi `OVERLOADED` rồi đóng kết nối khi vượt `maxInFlight`, tránh một peer gửi vô hạn request tiếp tục đẩy error responses vào outbound queue.

### 11.3. Lỗi outbound không biến thành lỗi nghiệp vụ

Nếu write Future thất bại do client disconnect, không sửa kết quả của `BusinessService` thành “nghiệp vụ thất bại” hay retry lại side effect kinh doanh. Một request có thể đã được xử lý thành công nhưng response không tới client.

Nếu cần xử lý exactly-once/idempotency, hãy dùng request ID, idempotency key và transaction semantics ở tầng nghiệp vụ, không suy ra từ `writeAndFlush` thành công.

## 12. Error mapping theo ranh giới

| Sự kiện | Nơi xử lý | Hành vi gợi ý |
|---|---|---|
| Header length vượt max | Frame decoder / exceptionCaught | Đóng child Channel |
| UTF-8 malformed (strict protocol) | Text decoder | Báo protocol violation |
| String không đúng `id|command|body` | RequestDecoder | `CorruptedFrameException`, đóng child |
| Command không hỗ trợ | BusinessService | `BusinessReply(BAD_COMMAND)` |
| Business operation thất bại | Service/ApplicationHandler | `FAILED` với nội dung an toàn |
| Quá in-flight | ApplicationHandler | `OVERLOADED` và close sau flush |
| Không thể encode response | ReplyEncoder / write Future | Fail write, close hoặc policy |
| Client disconnect | Channel lifecycle | Bỏ write, cancel request nếu có thể |
| Server shutdown | Bootstrap/lifecycle owner | Drain, close child và executor |

### 12.1. Không trả stack trace cho client

Một lỗi nội bộ có thể chứa SQL, secret hoặc thông tin triển khai. Wire response chỉ nên trả mã an toàn như `FAILED|internal-error`. Chi tiết nguyên nhân được ghi vào log/trace theo chính sách, không nhúng trực tiếp vào payload client.

### 12.2. Không đóng listener vì một request malformed

Trường hợp input xấu của một client thường chỉ cần đóng **child Channel** đó. Listening Channel tiếp tục accept các client khác. Những lỗi hạ tầng toàn server mới cần cân nhắc dừng listener.

## 13. Lifecycle: transport đóng không có nghĩa task đã dừng

Một kết nối có các sự kiện:

~~~text
REGISTERED → ACTIVE → READ/WRITE → INACTIVE → UNREGISTERED
~~~

`ChannelPipeline` có thể nhận `channelInactive`, `exceptionCaught` và Future completion. Business service không nên trực tiếp override các callback này.

### 13.1. Điều gì xảy ra khi client đóng giữa request?

- Netty đóng hoặc chuyển child Channel sang inactive;
- Frame decoder xử lý/release cumulation theo lifecycle;
- Handler per Channel không được gửi response mới;
- Business task đã submit có thể vẫn đang chạy;
- Service và admission controller phải kết thúc/cancel theo contract;
- Metrics ghi nhận disconnect độc lập với kết quả nghiệp vụ.

Nếu ứng dụng có request cancellation, thiết kế một handle/application token có thể cancel, truyền **giá trị cancellation** qua interface; đừng truyền cả `Channel` vào domain.

### 13.2. Graceful shutdown cần hai nhóm tài nguyên

**Transport resources:** listener, child Channels, boss/worker EventLoopGroups, pipeline state.

**Application resources:** business executor, database pool, request leases, timers, các external connections.

Một trình tự hợp lý:

1. Đặt trạng thái server draining, không nhận request mới;
2. Đóng listening Channel;
3. Chờ in-flight work trong thời hạn hữu hạn;
4. Đóng child Channels còn lại;
5. Cancel/cleanup task chưa hoàn tất hoặc bị loại khỏi queue;
6. Shutdown business executor/repository;
7. Shutdown EventLoopGroups và kiểm tra lỗi.

Đoạn `TcpServerMain` ở trên minh họa đóng listener/child/EventLoop; service demo không sở hữu pool nên không cần bước shutdown riêng. Nếu đổi sang blocking service, chính application lifecycle phải bổ sung việc drain/đóng pool đúng lúc.

## 14. Kiểm thử business không cần socket

Lợi ích lớn nhất của separation là **unit test business rule độc lập**. Không cần `EmbeddedChannel`, port TCP, EventLoop hay `ByteBuf`.

~~~java
// DefaultBusinessServiceTest.java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class DefaultBusinessServiceTest {
    private final BusinessService service =
        new DefaultBusinessService();

    @Test
    void uppercasesVietnameseText() {
        BusinessRequest request =
            new BusinessRequest(7, "UPPER", "xin chào");

        BusinessReply reply = service.handle(request)
            .toCompletableFuture().join();

        assertEquals(7, reply.id());
        assertEquals("OK", reply.status());
        assertEquals("XIN CHÀO", reply.body());
    }

    @Test
    void countsUnicodeCodePointsNotUtf8Bytes() {
        BusinessRequest request =
            new BusinessRequest(8, "COUNT", "A🙂B");

        BusinessReply reply = service.handle(request)
            .toCompletableFuture().join();

        assertEquals("OK", reply.status());
        assertEquals("3", reply.body());
    }

    @Test
    void reportsUnknownCommandWithoutNetty() {
        BusinessReply reply = service.handle(
            new BusinessRequest(9, "OTHER", "anything"))
            .toCompletableFuture().join();

        assertEquals("BAD_COMMAND", reply.status());
    }
}
~~~

Đây là test nhanh, ổn định, dễ chạy hàng nghìn case vì không cần I/O. Nó kiểm tra business semantics, không kiểm tra wire framing.

### 14.1. Test protocol parser độc lập

~~~java
// WireProtocolTest.java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class WireProtocolTest {
    @Test
    void keepsPipeCharactersInsideBody() {
        BusinessRequest request =
            WireProtocol.parseRequest("12|ECHO|hello|netty");

        assertEquals(12, request.id());
        assertEquals("ECHO", request.command());
        assertEquals("hello|netty", request.body());
    }

    @Test
    void rejectsMalformedAndOverflowingIds() {
        assertThrows(IllegalArgumentException.class,
            () -> WireProtocol.parseRequest("abc|ECHO|x"));

        assertThrows(IllegalArgumentException.class,
            () -> WireProtocol.parseRequest(
                "9999999999999999999|ECHO|x"));

        assertThrows(IllegalArgumentException.class,
            () -> WireProtocol.parseRequest("0|ECHO|x"));
    }

    @Test
    void serializesReplyWithoutSocket() {
        BusinessReply reply =
            BusinessReply.of(42, "OK", "done");

        assertEquals("42|OK|done",
            WireProtocol.formatReply(reply));
    }
}
~~~

**Ranh giới test:** parser xử lý String wire, không cần kiểm tra TCP fragmentation ở đây. Fragmentation thuộc frame decoder và phải kiểm tra ở adapter/pipeline test.

## 15. EmbeddedChannel kiểm thử toàn đường chuyển đổi

`EmbeddedChannel` cho phép dựng pipeline giống server thật nhưng không mở socket. Fake `BusinessService` trả reply lập tức để test các adapter cùng nhau.

### 15.1. Test hai request trong một input chunk

~~~java
// SeparatedTcpPipelineTest.java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.*;

final class SeparatedTcpPipelineTest {
    private static final int MAX = 8192;

    private static EmbeddedChannel channel(BusinessService service) {
        return new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                MAX + 4, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new ReplyEncoder(MAX),
            new RequestDecoder(),
            new ApplicationHandler(service, 32)
        );
    }

    private static void appendRequest(ByteBuf dst, String wire) {
        byte[] data = wire.getBytes(StandardCharsets.UTF_8);
        dst.writeInt(data.length);
        dst.writeBytes(data);
    }

    @Test
    void decodesAndRespondsWithoutRealSocket() {
        List<BusinessRequest> seen = new ArrayList<>();

        BusinessService fake = request -> {
            seen.add(request);
            return CompletableFuture.completedFuture(
                BusinessReply.of(request.id(), "OK", request.body())
            );
        };

        EmbeddedChannel ch = channel(fake);
        ByteBuf incoming = Unpooled.buffer();
        ByteBuf output = Unpooled.buffer();

        appendRequest(incoming, "11|ECHO|hello");
        appendRequest(incoming, "12|ECHO|hello|netty");

        try {
            ch.writeInbound(incoming);
            ch.runPendingTasks();

            assertEquals(2, seen.size());
            assertEquals(11, seen.get(0).id());
            assertEquals(12, seen.get(1).id());

            // LengthFieldPrepender có thể phát header và body
            // thành nhiều ByteBuf, không phải một buffer/response.
            ByteBuf part;
            while ((part = ch.readOutbound()) != null) {
                try {
                    output.writeBytes(
                        part, part.readerIndex(), part.readableBytes());
                } finally {
                    part.release(); // Test nhận ownership qua readOutbound.
                }
            }

            List<String> replies = new ArrayList<>();
            while (output.isReadable()) {
                assertTrue(output.readableBytes() >= 4);
                long length = output.readUnsignedInt();
                assertTrue(length <= MAX);
                assertTrue(length <= output.readableBytes());

                replies.add(output.readCharSequence(
                    (int) length, StandardCharsets.UTF_8).toString());
            }

            assertEquals(
                List.of("11|OK|hello", "12|OK|hello|netty"),
                replies
            );
        } finally {
            output.release();
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 15.2. Cái gì đã được test?

Test này dùng **một** inbound `ByteBuf` chứa hai frame:

- `LengthFieldBasedFrameDecoder` tách hai payload;
- `StringDecoder` tạo hai String;
- `RequestDecoder` tạo hai `BusinessRequest`;
- Fake service nhận hai request;
- `ApplicationHandler` gửi hai `BusinessReply`;
- `ReplyEncoder`, `StringEncoder`, `LengthFieldPrepender` tạo đúng wire responses;
- Test release các ByteBuf outbound do `readOutbound` bàn giao.

Đây là integration test ở cấp pipeline nhưng không kiểm tra kernel/socket thật.

### 15.3. Test CompletionStage chưa hoàn tất

Muốn chứng minh adapter không block và chỉ gửi response sau khi service hoàn tất:

~~~java
@Test
void sendsResponseOnlyAfterAsyncServiceCompletes() {
    java.util.concurrent.CompletableFuture<BusinessReply> pending =
        new java.util.concurrent.CompletableFuture<>();

    BusinessService fake = request -> pending;
    EmbeddedChannel ch = channel(fake);

    ByteBuf incoming = Unpooled.buffer();
    appendRequest(incoming, "21|ECHO|later");

    try {
        ch.writeInbound(incoming);
        ch.runPendingTasks();
        assertNull(ch.readOutbound());

        pending.complete(
            BusinessReply.of(21, "OK", "later"));
        ch.runPendingTasks();

        // Response có thể gồm header và payload ByteBuf riêng.
        ByteBuf first = ch.readOutbound();
        assertNotNull(first);
        try {
            assertTrue(first.isReadable());
        } finally {
            first.release();
        }

        // finishAndReleaseAll sẽ dọn các outbound buffers còn lại.
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

Kết quả quan trọng: khi Future chưa complete, handler không block để chờ. Sau khi complete, event được đưa về executor của Channel rồi outbound mới xuất hiện.

### 15.4. Test protocol violation

Dùng `EmbeddedChannel` gửi frame có length > max và xác minh framing decoder từ chối trước business; gửi String thiếu separator để xác minh `RequestDecoder` phát `CorruptedFrameException` và business không được gọi. Trong pipeline demo, `ApplicationHandler.exceptionCaught(ctx,cause)` xử lý exception bằng cách **đóng child Channel**, nên test đúng là xác minh Channel inactive, không bắt buộc `writeInbound` phải ném exception ra ngoài:

~~~java
@Test
void malformedRequestClosesChannelWithoutCallingService() {
    java.util.concurrent.atomic.AtomicInteger calls =
        new java.util.concurrent.atomic.AtomicInteger();

    BusinessService fake = req -> {
        calls.incrementAndGet();
        return java.util.concurrent.CompletableFuture.completedFuture(
            BusinessReply.of(req.id(), "OK", "unexpected"));
    };

    EmbeddedChannel ch = channel(fake);
    ByteBuf bad = Unpooled.buffer();
    appendRequest(bad, "bad-protocol");

    try {
        ch.writeInbound(bad);
        ch.runPendingTasks();
        assertEquals(0, calls.get());
        assertFalse(ch.isActive());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

Khi kiểm thử lỗi, hãy lựa chọn *một* contract đúng với error handler thực tế: throw, fail Future, close Channel hoặc response báo lỗi. Không bắt mọi tầng phải làm cả bốn.

## 16. Client TCP probe để kiểm tra ranh giới thật

Để kiểm tra wire format qua TCP loopback, dùng Java Socket:

~~~java
// TcpProbe.java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class TcpProbe {
    private static void writeFrame(
            DataOutputStream out, String text) throws Exception {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    private static String readFrame(
            DataInputStream in) throws Exception {
        int bytes = in.readInt();
        if (bytes < 1 || bytes > 8192) {
            throw new IllegalStateException("Invalid response length");
        }

        byte[] payload = new byte[bytes];
        in.readFully(payload);
        return new String(payload, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);

            DataOutputStream out =
                new DataOutputStream(socket.getOutputStream());
            DataInputStream in =
                new DataInputStream(socket.getInputStream());

            writeFrame(out, "1|UPPER|xin chào");
            writeFrame(out, "2|ECHO|hello|netty");
            out.flush();

            System.out.println(readFrame(in));
            System.out.println(readFrame(in));
        }
    }
}
~~~

Kết quả kỳ vọng về ngữ nghĩa là:

~~~text
1|OK|XIN CHÀO
2|OK|hello|netty
~~~

Client đọc theo length-prefix; không giả định một `InputStream.read` tương đương một response. `DataOutputStream.writeUTF` dùng modified UTF-8 và length format riêng, **không** tương đương giao thức đã định nghĩa.

### 16.1. Unit test và integration test kiểm tra khác nhau

| Loại test | Không cần socket? | Kiểm tra |
|---|---|---|
| BusinessService test | Có | Quy tắc nghiệp vụ, output, errors |
| WireProtocol test | Có | Parse/format, malformed/overflow |
| EmbeddedChannel test | Có | Codec, Channel handler, framing, Future và ownership |
| TCP loopback integration | Không | Bind/accept, kernel TCP, byte stream, client disconnect |
| TLS integration | Không | `SslHandler`, cert/trust, handshake và framing sau decrypt |
| Load/fault test | Không | Backpressure, slow client, timeout, graceful shutdown |

Một test chỉ kiểm tra service không bảo đảm TCP framing đúng. Ngược lại, một test socket thành công không chứng minh mọi business rule đúng.

## 17. Khi nào tách thêm repository, authorization và use case?

Khi chương trình lớn hơn, service có thể dùng các interface:

~~~java
public interface UserRepository {
    java.util.concurrent.CompletionStage<User> load(long userId);
}

public interface PermissionChecker {
    boolean canAccess(User user, Resource resource);
}
~~~

Các kiểu `User` và `Resource` là domain model. Repository implementation có thể dùng JDBC hoặc async database client, nhưng **BusinessService** chỉ phụ thuộc vào contract, không nhận `ChannelHandlerContext`.

### 17.1. Đừng để transport identity trở thành domain identity

`ctx.channel().remoteAddress()` mô tả endpoint TCP, không chứng minh danh tính người dùng. NAT, proxy, load balancer hoặc reconnect khiến IP/port không phải một principal đáng tin. Nếu business cần quyền truy cập, adapter nên lấy identity từ TLS client authentication hoặc application authentication đã xác minh và chuyển thành một đối tượng `AuthenticatedPrincipal` theo contract, không tự lấy remote IP làm user ID.

### 17.2. Không đưa ChannelId vào transaction nghiệp vụ

`ChannelId` tốt cho log/tracing và quản lý connection lifecycle. Nó không phải business transaction ID và không thay idempotency key. Correlation ID trên wire dùng để ghép response với request; việc tránh side-effect trùng phải do business contract/transaction xử lý.

### 17.3. Tách để thay transport chứ không phải bỏ quan tâm Netty

Giữ business độc lập không có nghĩa quên bảo mật network. TLS handshake, framing max size, read timeout, write failure, backpressure và buffer lifecycle vẫn là trách nhiệm bắt buộc của Netty adapter.

## 18. Code review: dấu hiệu đang trộn socket vào nghiệp vụ

| Mùi thiết kế | Rủi ro | Hướng cải thiện |
|---|---|---|
| Service method nhận `ChannelHandlerContext` | Domain phụ thuộc Netty | Thay bằng immutable request/context cần thiết |
| Repository trả `ByteBuf` | Lộ ownership ra khỏi transport | Đổi sang domain DTO/bytes độc lập có contract |
| Handler chứa nhiều `if/else` tính nghiệp vụ | Khó unit test, tái sử dụng | Đưa vào `BusinessService` |
| Handler gọi JDBC blocking | Chặn EventLoop | Async driver hoặc bounded worker pool |
| Service gọi `ctx.writeAndFlush` | Transport side-effect chen vào use case | Trả `BusinessReply` |
| Business tự đọc length field | Lặp parser, thiếu max size | Framing decoder trước service |
| Domain ném `TooLongFrameException` | Domain phụ thuộc codec | Domain validation exception/response riêng |
| `@Sharable` cho handler có `inFlight` | Trộn state giữa Channel | Handler per child hoặc state được đồng bộ |
| Service dùng `ChannelId` làm user identity | Authentication sai | Truyền principal đã xác thực |
| Future callback sửa field per Channel từ pool thread | Race | Dispatch về `ctx.executor()` |
| Async task không cancel khi channelInactive | Work tồn tại quá lâu | Deadline, cancellation token, cleanup |
| Queue không giới hạn | OOM khi client burst | Per-Channel/global budgets, reject/backpressure |
| Test business bắt buộc mở port TCP | Kết dính quá chặt | Pure service tests, protocol tests |

### 18.1. Những câu hỏi kiểm tra từng lời gọi

Khi thấy `ctx.fireChannelRead`, hỏi: message đã qua decoder nào, ai sẽ release nó?

Khi thấy `ctx.writeAndFlush`, hỏi: message có đúng kiểu outbound encoder nhận không, write failure được xử lý thế nào?

Khi thấy `CompletionStage.whenComplete`, hỏi: callback ở thread nào và có chạm state Channel không?

Khi thấy business code gọi JDBC, hỏi: có đang chạy trong EventLoop không và queue có giới hạn không?

Khi thấy parser đọc một trường length, hỏi: có validate trước cast/cấp phát và giới hạn toàn frame không?

## 19. Bài tập thực hành

### Bài tập 1 — Vẽ boundary

Cho một handler vừa parse ByteBuf vừa gọi database và viết response. Chia thành transport, codec, protocol, application handler và service. Chỉ rõ phụ thuộc Java nào được phép đi qua boundary.

### Bài tập 2 — Dùng Service trong hai adapter

Viết một `BusinessService` cho lệnh `UPPER`, sử dụng nó từ Netty TCP adapter và một command-line adapter. Chứng minh không cần import Netty trong service.

### Bài tập 3 — Parse request an toàn

Viết parser cho `id|command|body`. Thử id bằng 0, id quá `Long.MAX_VALUE`, command có ký tự lạ và body chứa nhiều dấu `|`. Đảm bảo lỗi syntax không vào service.

### Bài tập 4 — Truy vết outbound order

Với `ReplyEncoder`, `StringEncoder` và `LengthFieldPrepender`, nêu thứ tự addLast và thứ tự chạy thực tế từ `ctx.writeAndFlush(BusinessReply)` đến socket.

### Bài tập 5 — Hoàn tất Future từ thread khác

Một service hoàn tất `CompletionStage` trong thread của database driver. Vì sao không sửa `inFlight` trực tiếp ở đó? Dùng `ctx.executor().execute(...)` và mô tả đường shutdown khi executor đã bị reject.

### Bài tập 6 — Thứ tự response

Hai request `id=10` và `id=11` cùng Channel. Service xử lý id 11 nhanh hơn. Thiết kế client dùng correlation ID; nếu giao thức yêu cầu đúng thứ tự, nêu cách làm per-Channel serial queue hoặc ordered completion.

### Bài tập 7 — Backpressure nhiều tầng

Per-Channel giới hạn 32 requests, server có 1.000 connections, executor queue 256. Vì sao vẫn cần global admission control? Đề xuất phản ứng khi `Channel.isWritable()==false`.

### Bài tập 8 — ByteBuf ownership

Chỉ ra owner của ByteBuf inbound qua framing/StringDecoder và ByteBuf outbound sau StringEncoder/LengthFieldPrepender. Vì sao không truyền inbound ByteBuf thẳng vào business service?

### Bài tập 9 — Thử malformed và channelInactive

Viết `EmbeddedChannel` test cho syntax lỗi, frame quá lớn và Channel đóng trước khi service Future hoàn tất. Khẳng định service không được gọi với malformed request, và không write sau khi Channel inactive.

### Bài tập 10 — Graceful shutdown

Thiết kế trình tự đóng listener, drain request in-flight, đóng child Channels, cancel task/lease và shutdown EventLoopGroup. Phân biệt trách nhiệm transport lifecycle và business resources.

### Bài tập 11 — Authentication boundary

Bổ sung một đối tượng `AuthenticatedPrincipal` được adapter tạo sau xác thực. Đưa principal vào application request context, không sử dụng `remoteAddress` làm identity. Test một request không được xác thực không tới service bảo vệ.

### Bài tập 12 — Đổi transport

Giữ `BusinessService` nguyên vẹn nhưng đổi wire protocol text sang protobuf (hoặc HTTP) ở adapter. Xác định các file phải đổi và các test business không cần đổi.

## 20. Checklist trước khi giao TCP server

- [ ] Business service không import `io.netty.*`.
- [ ] DTO business là object Java có ownership rõ, ưu tiên immutable.
- [ ] Protocol parse/format độc lập socket và được unit test.
- [ ] Netty adapter chỉ xử lý I/O, pipeline, admission, error mapping và lifecycle.
- [ ] Framing đặt trước String/JSON/protobuf decoder.
- [ ] Inbound frame size/charset/malformed policy có giới hạn.
- [ ] Outbound ReplyEncoder/StringEncoder/LengthFieldPrepender đúng chiều.
- [ ] Không dùng `String.length()` làm số byte UTF-8.
- [ ] Business không gọi `ctx.writeAndFlush` trực tiếp.
- [ ] Không giữ `ByteBuf` vào business Future/queue nếu không có ownership/cleanup rõ.
- [ ] Handler per Channel không bị `@Sharable` khi có mutable state.
- [ ] `CompletionStage` có thể complete ở thread khác; state Channel được truy cập trên owner EventLoop.
- [ ] Không chạy blocking I/O trong `channelRead0`; worker pool có queue giới hạn.
- [ ] Có per-Channel/global limit, backpressure và write failure handling.
- [ ] Có deadline/cancellation/cleanup khi peer disconnect.
- [ ] Correlation ID khác authentication và idempotency key.
- [ ] Lỗi business được chuyển thành response an toàn; lỗi protocol không rò payload.
- [ ] Unit test business, parser và EmbeddedChannel pipeline riêng biệt.
- [ ] Integration test TCP/TLS thật cho accept, fragmentation, disconnect và shutdown.
- [ ] Shutdown giải phóng cả Netty resources và application resources.

**Kết luận:** Tách logic nghiệp vụ khỏi quản lý socket không chỉ là chuyển vài dòng từ `channelRead0` sang một class khác. Đó là thiết kế một **ranh giới có dữ liệu và ownership rõ ràng**: Netty quản lý accept/read/write, framing, codec, backpressure và Channel lifecycle; protocol adapter chuyển wire format thành DTO; business service xử lý quy tắc ứng dụng không phụ thuộc Netty. Nhờ vậy, cùng một service có thể được kiểm thử trực tiếp, tái sử dụng qua transport khác và vận hành an toàn với request bất đồng bộ, lỗi mạng và tải cao.
