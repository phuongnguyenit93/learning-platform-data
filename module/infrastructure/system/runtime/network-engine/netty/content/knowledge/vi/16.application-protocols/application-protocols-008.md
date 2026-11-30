# State machine cho các thông điệp hợp lệ

## 1. Vì sao message đúng cú pháp vẫn có thể sai?

Một server Netty có thể nhận được message đã giải mã hoàn toàn đúng: header hợp lệ, độ dài chính xác, payload đúng schema. Nhưng message ấy vẫn có thể **không hợp lệ tại thời điểm nhận**.

Ví dụ client gửi REQUEST trước khi gửi HELLO và xác thực. Cú pháp request có thể đúng, nhưng phiên kết nối chưa được phép thực hiện nghiệp vụ. Tương tự, client đã gửi LOGOUT rồi vẫn gửi request mới; hoặc gửi AUTH lần thứ hai trong lúc lần xác thực đầu đang chờ backend.

Đó là lý do giao thức ứng dụng cần **state machine (máy trạng thái)**. Nó mô tả trạng thái hiện tại của phiên, message nào được chấp nhận ở trạng thái đó, và trạng thái tiếp theo sau mỗi sự kiện.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, state machine kết nối codec/framing với **ChannelPipeline**, **EventLoop**, TCP/UDP, TLS, **ByteBuf**, reference counting và backpressure. Mục tiêu là bảo đảm server xử lý đúng thứ tự thông điệp, từ chối message sai trạng thái nhất quán và không chặn I/O thread.

~~~text
Client kết nối
    |
    +---- REQUEST {id=7} --------> Server từ chối: chưa HELLO/AUTH
    |
    +---- HELLO {version=1} -----> Server chấp nhận
    |
    +---- AUTH {token=...} ------> Server đang xác thực
    |
    +---- REQUEST {id=7} -------> Server từ chối: AUTH chưa xong
    |
    +---- AUTH_OK <-------------- Server xác nhận phiên ACTIVE
    |
    +---- REQUEST {id=8} -------> Server xử lý
    |
    +---- LOGOUT ---------------> Server đóng phiên
~~~

State machine giải quyết câu hỏi: **“Message này có hợp lệ trong trạng thái hiện tại không?”** Nó bổ sung cho decoder vốn chỉ trả lời: “Các byte này có tạo thành một message đúng định dạng không?”

## 2. Bốn lớp kiểm tra một thông điệp

Không nên gộp mọi kiểm tra vào một hàm decode. Một message có thể qua bốn lớp:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Framing | Có đủ byte để tạo một frame không? | Length prefix, delimiter |
| Syntax/schema | Payload có cấu trúc và kiểu dữ liệu đúng không? | REQUEST có requestId và operation |
| Protocol state | Message này có được phép ở trạng thái hiện tại không? | Chưa AUTH thì không được REQUEST |
| Authorization/business | Chủ thể đã xác thực có quyền thực hiện hành động này không? | User không có quyền đọc tài nguyên |

Một message vượt qua framing và schema **không tự động được phép thực hiện**. Ngược lại, không nên dùng state machine để thay decoder: payload sai định dạng phải bị từ chối trước khi tạo đối tượng message đáng tin cậy.

### Phân biệt lỗi state với lỗi quyền

- **Sai state:** client gửi AUTH khi phiên đã ACTIVE, hoặc gửi REQUEST khi đang AUTHENTICATING.
- **Sai quyền:** phiên đã ACTIVE, nhưng principal không có quyền gọi operation.
- **Sai schema:** thiếu trường bắt buộc, sai type hoặc length vượt giới hạn.
- **Lỗi transport/security:** TLS handshake thất bại, channel inactive hoặc frame bị cắt.

Mỗi nhóm lỗi có cách phản hồi, metric và chính sách đóng kết nối khác nhau.

## 3. Thiết kế state machine cho vòng đời một kết nối

Một protocol có handshake và xác thực có thể dùng các trạng thái:

| State | Ý nghĩa | Message client thường được phép |
| --- | --- | --- |
| CONNECTED | TCP đã kết nối, chưa nhận HELLO | HELLO |
| AWAIT_AUTH | Đã thương lượng version/capability | AUTH |
| AUTHENTICATING | Đang chờ dịch vụ xác thực | Không nhận command nghiệp vụ |
| ACTIVE | Phiên đã xác thực và sẵn sàng | PING, REQUEST, LOGOUT |
| CLOSING | Đang kết thúc phiên | Không nhận request mới |
| CLOSED | Kết nối đã đóng | Không nhận message |

Đây là mô hình ví dụ; protocol thực tế có thể thêm NEGOTIATING, REAUTHENTICATING, DRAINING hoặc trạng thái khác. Điều quan trọng là **mỗi trạng thái có hợp đồng rõ ràng**.

~~~text
                    +------------------+
                    |    CONNECTED     |
                    +--------+---------+
                             |
                         HELLO hợp lệ
                             |
                             v
                    +------------------+
                    |    AWAIT_AUTH    |
                    +--------+---------+
                             |
                          AUTH hợp lệ
                             |
                             v
                    +------------------+
                    | AUTHENTICATING   |
                    +---+----------+---+
                        |          |
               xác thực OK      xác thực lỗi
                        |          |
                        v          v
                 +-------------+  +----------+
                 |    ACTIVE   |  | CLOSING  |
                 +------+------+  +-----+----+
                        |               |
              LOGOUT / lỗi nghiêm trọng |
                        |               |
                        v               |
                 +-------------+        |
                 |   CLOSING   |<-------+
                 +------+------+ 
                        |
                 channelInactive
                        |
                        v
                 +-------------+
                 |    CLOSED   |
                 +-------------+
~~~

### Chuyển trạng thái phải có điều kiện

Một transition được mô tả bằng:

**(state hiện tại, event/message) → (state tiếp theo, action)**

| State hiện tại | Message/event | State tiếp theo | Action |
| --- | --- | --- | --- |
| CONNECTED | HELLO hợp lệ | AWAIT_AUTH | Ghi nhận version/capability |
| CONNECTED | REQUEST | CLOSING hoặc reject | Báo sai thứ tự, đóng theo policy |
| AWAIT_AUTH | AUTH | AUTHENTICATING | Bắt đầu xác thực async |
| AWAIT_AUTH | PING | AWAIT_AUTH hoặc reject | Tùy protocol có cho heartbeat trước auth |
| AUTHENTICATING | AuthenticationSucceeded | ACTIVE | Gắn principal, trả welcome |
| AUTHENTICATING | AuthenticationRejected | CLOSING | Trả lỗi an toàn, đóng |
| ACTIVE | REQUEST hợp lệ | ACTIVE | Dispatch nghiệp vụ |
| ACTIVE | CANCEL hợp lệ | ACTIVE | Hủy request theo requestId nếu còn có thể |
| ACTIVE | PING | ACTIVE | Trả PONG |
| ACTIVE | LOGOUT | CLOSING | Dừng nhận request, kết thúc phiên |
| CLOSING | bất kỳ request mới | CLOSING | Drop/reject, không dispatch |
| bất kỳ state chưa CLOSED | channelInactive | CLOSED | Cleanup state và tài nguyên |

Không có transition ngầm. Nếu protocol cho phép một message ở nhiều state, hãy ghi rõ từng trường hợp và lý do.

## 4. State machine của kết nối khác state machine của request

Một kết nối có thể ACTIVE trong khi nhiều request đang được xử lý. Vì thế thường có **hai tầng state**:

~~~text
Connection state:
CONNECTED -> AWAIT_AUTH -> AUTHENTICATING -> ACTIVE -> CLOSING -> CLOSED

Request state (mỗi requestId):
RECEIVED -> VALIDATING -> IN_PROGRESS -> RESPONDING -> COMPLETED
                        |             |
                        |             +-> FAILED
                        +-> REJECTED
                        +-> TIMED_OUT
                        +-> CANCELLED
~~~

Ví dụ client gửi ba request trên cùng một TCP connection:

- Connection state vẫn là ACTIVE.
- Request id=101 đang IN_PROGRESS.
- Request id=102 đã COMPLETED.
- Request id=103 đang VALIDATING.

Không nên tạo một enum state duy nhất rồi trộn trạng thái từng request vào trạng thái kết nối. Điều đó làm các request song song ghi đè state của nhau.

### Request state có thể lưu ở đâu?

Với một channel, có thể dùng **Map<RequestId, PendingRequest>** trong handler per-channel. Mỗi entry giữ:

- Request ID và loại operation.
- State hiện tại.
- Deadline/timer.
- Promise/Future hoặc callback chờ kết quả.
- Thông tin cần thiết để hủy và cleanup.
- Số byte hoặc tài nguyên đang giữ, nếu có.

Map phải có **giới hạn số phần tử**, timeout và cleanup khi channel đóng. Không giữ request vô thời hạn chỉ vì connection còn active.

## 5. Định nghĩa message và transition trước khi viết handler

Ví dụ protocol demo có các message:

| Message | Vai trò | Trường chính |
| --- | --- | --- |
| HELLO | Bắt đầu phiên và thương lượng version | version, clientId, capabilities |
| AUTH | Gửi thông tin xác thực | token hoặc credential reference |
| PING | Kiểm tra liveness | optional timestamp |
| REQUEST | Gửi yêu cầu nghiệp vụ | requestId, operation, payload |
| CANCEL | Yêu cầu hủy một request | requestId |
| LOGOUT | Kết thúc phiên có chủ đích | optional reason |
| ERROR | Phản hồi lỗi protocol/nghiệp vụ | code, message, optional requestId |

Đây là một protocol minh họa. Hãy định nghĩa encoding thực tế (binary, JSON, Protobuf, v.v.), byte order, giới hạn payload, charset, versioning và semantics của từng field.

### Message hợp lệ cần nhiều hơn một enum type

Một REQUEST có thể hợp lệ về loại message nhưng sai vì:

- requestId rỗng hoặc trùng với request đang pending.
- operation không nằm trong danh sách hỗ trợ.
- Payload vượt giới hạn hoặc schema sai.
- Phiên chưa ACTIVE.
- Principal hiện tại không được phép thực hiện operation.
- Vượt số request in-flight tối đa.
- Deadline đã hết hoặc request đã bị cancel.

Vì vậy nên tách validateSchema, validateState, authorize và admitRequest thành các bước có mục đích riêng.

## 6. State handler trong Netty: kiểm soát message trước business logic

State handler thường đặt **sau framing/decoding** và **trước authentication/business handlers**. Nó nhận các object message đã được parse và quyết định có được đi tiếp không.

Ví dụ dùng **ChannelInboundHandlerAdapter** để minh họa:

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class ProtocolStateHandler
        extends ChannelInboundHandlerAdapter {

    public enum State {
        CONNECTED,
        AWAIT_AUTH,
        AUTHENTICATING,
        ACTIVE,
        CLOSING,
        CLOSED
    }

    private State state = State.CONNECTED;

    public State state() {
        return state;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof ClientMessage)) {
            reject(ctx, msg, "UNEXPECTED_MESSAGE_TYPE");
            return;
        }

        ClientMessage message = (ClientMessage) msg;

        if (!isAllowed(message)) {
            reject(ctx, msg, "MESSAGE_NOT_ALLOWED_IN_" + state);
            return;
        }

        if (message instanceof Hello &&
                !isSupportedVersion((Hello) message)) {
            reject(ctx, msg, "UNSUPPORTED_PROTOCOL_VERSION");
            return;
        }

        // Chỉ chuyển state sau khi message đã được xác nhận hợp lệ.
        if (message instanceof Hello) {
            state = State.AWAIT_AUTH;
        } else if (message instanceof Authenticate) {
            state = State.AUTHENTICATING;
        } else if (message instanceof Logout) {
            state = State.CLOSING;
        }

        ctx.fireChannelRead(msg); // Chuyển ownership cho handler sau.
    }

    private boolean isAllowed(ClientMessage message) {
        switch (state) {
            case CONNECTED:
                return message instanceof Hello;
            case AWAIT_AUTH:
                return message instanceof Authenticate;
            case AUTHENTICATING:
                return false; // Chờ kết quả xác thực nội bộ.
            case ACTIVE:
                return message instanceof Ping
                    || message instanceof Request
                    || message instanceof Cancel
                    || message instanceof Logout;
            case CLOSING:
            case CLOSED:
            default:
                return false;
        }
    }

    private boolean isSupportedVersion(Hello hello) {
        // Thay bằng tập version mà server thực sự hỗ trợ.
        return hello.version() == 1;
    }

    private void reject(
            ChannelHandlerContext ctx, Object msg, String code) {

        // Message bị từ chối không được chuyển xuống pipeline.
        ReferenceCountUtil.release(msg);

        if (state == State.CLOSING || state == State.CLOSED) {
            return;
        }

        state = State.CLOSING;
        ctx.writeAndFlush(new ProtocolError(code))
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event instanceof AuthenticationSucceeded) {
            if (state != State.AUTHENTICATING) {
                return; // Event cũ/không còn đúng state.
            }
            state = State.ACTIVE;
            ctx.writeAndFlush(new WelcomeMessage());
            ctx.fireUserEventTriggered(event);
            return;
        }

        if (event instanceof AuthenticationRejected) {
            if (state != State.AUTHENTICATING) {
                return;
            }
            state = State.CLOSING;
            ctx.writeAndFlush(new ProtocolError("AUTH_FAILED"))
                .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        ctx.fireUserEventTriggered(event);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        state = State.CLOSED;
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        state = State.CLOSING;
        ctx.close();
    }
}
~~~

**ClientMessage**, **Hello**, **Authenticate**, **Ping**, **Request**, **Logout**, **AuthenticationSucceeded**, **AuthenticationRejected**, **ProtocolError** và **WelcomeMessage** là các DTO/event do ứng dụng định nghĩa. Ví dụ tập trung vào transition; encoder phải biết cách mã hóa ProtocolError và WelcomeMessage thành outbound bytes.

### Vì sao handler không tự parse bytes?

State handler chỉ làm việc với message type và dữ liệu đã decode. Nó không nên tự đọc **ByteBuf**, tìm delimiter hoặc diễn giải length field. Việc tách trách nhiệm giúp:

- Decoder có thể kiểm thử framing/schema độc lập.
- State machine dễ test bằng DTO.
- Business handler không nhận request sai trạng thái.
- Lỗi framing và lỗi protocol-state được đo riêng.

### Vì sao dùng ReferenceCountUtil.release() ở nhánh reject?

Handler không forward message bị từ chối. Nếu message là **ByteBuf** hoặc holder reference-counted, handler đang kết thúc vòng đời của reference inbound nên cần release theo ownership. Với DTO thông thường, **ReferenceCountUtil.release()** không làm gì.

Trong ví dụ, message được forward bằng **ctx.fireChannelRead(msg)** thì state handler không release thêm; quyền xử lý thuộc downstream.

## 7. Xác thực bất đồng bộ: không giữ EventLoop trong lúc chờ

Xác thực thường cần gọi dịch vụ bên ngoài. Không gọi JDBC/HTTP blocking trong **channelRead()** để chờ kết quả. State handler chuyển sang AUTHENTICATING, rồi auth handler bắt đầu thao tác async.

~~~text
ProtocolStateHandler
   |
   | AUTH được phép; state = AUTHENTICATING
   v
AuthenticationHandler
   |
   | authenticateAsync()
   v
Auth service / worker
   |
   | hoàn tất trên thread backend
   v
Channel EventLoop
   |
   | fireUserEventTriggered(AuthenticationSucceeded/Rejected)
   v
ProtocolStateHandler
   |
   +--> ACTIVE hoặc CLOSING
~~~

Ví dụ handler:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;

public final class AuthenticationHandler
        extends SimpleChannelInboundHandler<Authenticate> {

    private final AuthService authService;

    public AuthenticationHandler(AuthService authService) {
        this.authService = authService;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Authenticate request) {

        final CompletionStage<Principal> result;
        try {
            result = authService.authenticateAsync(request);
        } catch (Exception error) {
            publish(ctx, new AuthenticationRejected());
            return;
        }

        result.whenComplete((principal, failure) -> {
            Object event = failure == null
                ? new AuthenticationSucceeded(principal)
                : new AuthenticationRejected();

            publish(ctx, event);
        });
    }

    private static void publish(
            ChannelHandlerContext ctx, Object event) {
        try {
            ctx.channel().eventLoop().execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.pipeline().fireUserEventTriggered(event);
                }
            });
        } catch (RejectedExecutionException shuttingDown) {
            // EventLoop đang shutdown; channel lifecycle sẽ cleanup.
        }
    }
}
~~~

**AuthService**, **Principal** và các event là kiểu của ứng dụng. authenticateAsync() phải thật sự trả về ngay và thực hiện I/O ở executor/client bất đồng bộ phù hợp. Nếu nó block trước khi trả CompletionStage, handler vẫn chặn EventLoop.

### Một số điểm phải giữ đúng

- ProtocolStateHandler đã chuyển sang AUTHENTICATING trước khi forward Authenticate.
- Khi backend hoàn tất, event được đưa về EventLoop của channel trước khi thay đổi state.
- Nếu channel đã inactive, callback không phát response lên kết nối đã đóng.
- Event cũ đến sau khi state đã chuyển khỏi AUTHENTICATING bị bỏ qua.
- Authenticate trong ví dụ là DTO không reference-counted. Nếu request giữ ByteBuf, auth service phải copy/retain đúng cách trước khi callback của SimpleChannelInboundHandler auto-release input.

Không dùng một biến state bị nhiều thread cập nhật trực tiếp. Hãy để state per-channel được sửa trên cùng EventLoop, hoặc dùng một mô hình đồng bộ khác có thể chứng minh an toàn.

## 8. Thứ tự pipeline và trách nhiệm của từng handler

Một pipeline TCP có thể được cài như sau:

~~~java
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline()
        .addLast("frame",
            new LengthFieldBasedFrameDecoder(4096, 0, 4, 0, 4))
        .addLast("decode", new ProtocolMessageDecoder())
        .addLast("encode", new ProtocolMessageEncoder())
        .addLast("state", new ProtocolStateHandler())
        .addLast("hello", new HelloHandler())
        .addLast("auth", new AuthenticationHandler(authService))
        .addLast("business", new BusinessHandler());
}
~~~

Các decoder/encoder, HelloHandler và BusinessHandler là thành phần ứng dụng cần triển khai theo wire protocol cụ thể. Trong ví dụ, ProtocolStateHandler xác nhận version HELLO được hỗ trợ trước khi chuyển sang AWAIT_AUTH; HelloHandler xử lý phản hồi thương lượng và tiêu thụ message HELLO.

Thứ tự có ý nghĩa:

| Handler | Inbound | Outbound |
| --- | --- | --- |
| frame | Tách frame từ TCP stream | Không xử lý |
| decode | ByteBuf frame → DTO | Không xử lý |
| encode | Không xử lý | DTO → ByteBuf |
| state | Kiểm tra message có hợp lệ trong state hiện tại | Có thể phát ProtocolError/Welcome |
| hello | Xử lý HELLO/version đã được state guard chấp nhận | Phát thông tin thương lượng |
| auth | Xác thực message AUTH | Không xử lý |
| business | Xử lý Request/Ping/Cancel/Logout | Phát response DTO |

Outbound đi ngược từ TAIL về HEAD. Khi state handler gọi **ctx.writeAndFlush(new ProtocolError(...))**, encoder nằm về phía HEAD nên có thể mã hóa error response.

**State handler phải nằm trước business handler theo chiều inbound.** Nếu đặt sau business handler, request sai trạng thái đã có thể gây side effect trước khi bị phát hiện.

## 9. Chỉ cập nhật state sau khi kiểm tra và admission thành công

Một lỗi phổ biến là đổi state quá sớm:

~~~java
state = State.ACTIVE;
if (!validateCredentials(request)) {
    reject();
}
~~~

Nếu xác thực thất bại, phiên đã bị đánh dấu ACTIVE trong một khoảng thời gian hoặc có thể để lại state không nhất quán.

Thứ tự hợp lý:

1. Kiểm tra loại message có được phép ở state hiện tại không.
2. Kiểm tra schema và các điều kiện cục bộ cần thiết.
3. Chuyển sang trạng thái trung gian nếu thao tác bất đồng bộ đang diễn ra (AUTHENTICATING).
4. Chỉ chuyển sang state đích sau khi có event kết quả hợp lệ.
5. Nếu lỗi, chuyển sang state lỗi/closing theo policy.
6. Cleanup timer, pending operation và dữ liệu theo ownership.

### Transition phải có một điểm commit

Với REQUEST, không chuyển request thành IN_PROGRESS chỉ vì nhận được một object. Cần kiểm tra:

- Request ID có hợp lệ và chưa được dùng?
- Connection có ACTIVE?
- Số request pending đã dưới giới hạn?
- Operation có được hỗ trợ?
- Principal có quyền?
- Deadline còn hiệu lực?

Chỉ sau khi **admission** thành công mới tạo entry pending và dispatch nghiệp vụ. Nếu worker queue từ chối task, request phải chuyển sang REJECTED/FAILED theo quy tắc, không để entry ở IN_PROGRESS mãi.

## 10. Request ID, sequence và message đến trùng

State machine của connection không đủ để xử lý mọi request. Protocol cần định nghĩa semantics cho ID và ordering.

### Correlation ID

Mỗi request nên có một ID đủ để ghép response:

~~~text
REQUEST { id=42, operation="GET_PROFILE" }
RESPONSE { id=42, status="OK", payload=... }
~~~

Nếu nhiều request chạy đồng thời, response có thể hoàn tất khác thứ tự:

~~~text
Request arrival:  41 ---- 42 ---- 43
Backend complete:       42 ---- 43 ---- 41
Response:         42 ---- 43 ---- 41
~~~

Nếu protocol cho phép out-of-order, client ghép response bằng ID. Nếu protocol yêu cầu trả đúng thứ tự, server phải có hàng đợi kết quả/reorder buffer **có giới hạn**, không được giữ kết quả vô hạn chỉ vì request trước bị chậm.

### Duplicate request ID

Khi nhận ID đang pending, server phải có policy rõ:

- Từ chối duplicate.
- Trả lại kết quả đã cache nếu operation idempotent và protocol hỗ trợ.
- Dùng idempotency key để tránh thực hiện side effect hai lần.
- Chỉ cho phép ID tái sử dụng sau khi request cũ đã kết thúc và thời hạn cache phù hợp.

Không coi việc một TCP connection giữ thứ tự byte là bảo đảm request không bị retry ở tầng ứng dụng. Client có thể gửi lại sau reconnect hoặc timeout.

### Sequence number và replay

Với protocol cần chống replay, có thể có sequence/nonce và kiểm tra cửa sổ hợp lệ. Chỉ kiểm tra sequence lớn hơn previous đơn giản có thể không phù hợp nếu cho phép out-of-order; phải định nghĩa rõ semantics. TLS bảo vệ kênh truyền nhưng không thay thế hoàn toàn idempotency hay replay policy ở tầng nghiệp vụ.

## 11. State machine và timeout

Các trạng thái trung gian thường có deadline:

| State/operation | Deadline ví dụ | Khi hết hạn |
| --- | --- | --- |
| CONNECTED chờ HELLO | handshake deadline | Đóng phiên chưa khởi tạo |
| AWAIT_AUTH | auth submission deadline | Reject/close |
| AUTHENTICATING | authentication timeout | Chuyển CLOSING, bỏ kết quả đến muộn |
| Request IN_PROGRESS | request deadline | Đánh dấu TIMED_OUT, hủy best-effort |
| CLOSING | graceful close deadline | Đóng channel nếu chưa hoàn tất |

Các con số phải được chọn theo protocol/service; bảng chỉ minh họa vị trí đặt deadline.

Một timeout event nên được xử lý trên EventLoop:

~~~java
ScheduledFuture<?> timeout = ctx.executor().schedule(
    () -> {
        if (state == State.AUTHENTICATING) {
            state = State.CLOSING;
            ctx.writeAndFlush(new ProtocolError("AUTH_TIMEOUT"))
                .addListener(ChannelFutureListener.CLOSE);
        }
    },
    3, TimeUnit.SECONDS);
~~~

Đây là khung mã, cần hủy timer khi xác thực hoàn tất và xử lý executor shutdown. Nếu backend trả về sau timeout, event AuthenticationSucceeded không được phép chuyển state CLOSING trở lại ACTIVE.

**Timeout không tự hủy side effect backend.** Nếu auth/RPC đã được gửi, cancellation chỉ best-effort; callback muộn phải được kiểm tra state/token trước khi thay đổi phiên.

## 12. Heartbeat và idle không làm thay đổi protocol state tùy tiện

PING/PONG giúp quan sát liveness, nhưng phải quy định được phép ở state nào:

- Có cho PING trước xác thực không?
- PING có gia hạn idle timeout không?
- PONG có correlation ID/timestamp không?
- PING liên tục có bị rate limit không?
- Khi CLOSING, có trả PONG không?

Một policy đơn giản: chỉ chấp nhận PING ở ACTIVE, trả PONG và giữ state không đổi. Nếu cần heartbeat trong handshake, phải thêm transition/rule riêng cho CONNECTED hoặc AWAIT_AUTH.

**IdleStateHandler** có thể phát **IdleStateEvent** khi không đọc/ghi trong khoảng thời gian cấu hình. State handler hoặc heartbeat handler cần quyết định gửi ping, đánh dấu suspect hay đóng kết nối. Đừng nhầm “không có byte trong một khoảng” với “protocol đã nhận LOGOUT”.

## 13. State machine và vòng đời Channel

Các callback lifecycle của Netty cũng là event trong state machine:

- channelActive: channel đã active ở tầng transport; có thể bắt đầu deadline chờ HELLO.
- channelInactive: kết nối không còn hoạt động; state phải terminal CLOSED.
- exceptionCaught: lỗi pipeline; chuyển CLOSING và thực thi policy.
- handlerRemoved: handler bị gỡ; nếu nó sở hữu state per-channel thì cần cleanup hoặc chuyển giao state có kiểm soát.
- closeFuture: quan sát thời điểm channel đóng từ thành phần quản lý bên ngoài.

**Channel.isActive()** không đồng nghĩa session đã xác thực. CLOSED là trạng thái protocol/lifecycle; nó khác trạng thái ACTIVE của TCP socket.

### Cleanup pending request khi channel đóng

Khi channelInactive() xảy ra:

1. Ngăn request mới.
2. Xóa pending registry của channel.
3. Hủy timer.
4. Yêu cầu cancel backend task nếu có API hỗ trợ.
5. Release retained ByteBuf mà handler/map đang sở hữu.
6. Không ghi response tới channel đã đóng.
7. Bảo đảm callback đến muộn không hoàn tất nhầm request hoặc giữ tài nguyên.

Worker đã nhận một retained reference riêng phải tự release reference đó trong finally; channel close không được release thay reference worker đang sử dụng.

## 14. State handler phải per-channel, không chia sẻ state nhầm giữa client

Một handler có field:

~~~java
private State state = State.CONNECTED;
~~~

đang lưu trạng thái cho **một instance handler**. Nếu cùng instance được dùng cho nhiều channel, client A gửi HELLO có thể làm client B bị coi như đã qua handshake.

Vì thế stateful handler thường được tạo mới trong ChannelInitializer:

~~~java
ch.pipeline().addLast("state", new ProtocolStateHandler());
~~~

Không đánh dấu **@Sharable** cho state handler trên. Nếu muốn dùng chung một handler, state phải được lưu theo channel (ví dụ AttributeKey) và mọi truy cập phải thread-safe, nhưng cách này thường phức tạp hơn tạo instance per-channel.

Một EventLoop có thể quản lý nhiều channel; điều đó không có nghĩa state của các channel được chia sẻ. Mỗi channel có pipeline/context và state session riêng.

## 15. TLS handshake và application state là hai state machine khác nhau

Với TLS, có ít nhất hai lớp trạng thái:

~~~text
Transport/TLS:
TCP_CONNECTED -> TLS_HANDSHAKING -> TLS_ESTABLISHED -> TLS_CLOSED

Application:
CONNECTED -> HELLO -> AWAIT_AUTH -> AUTHENTICATING -> ACTIVE -> CLOSING
~~~

Ứng dụng chỉ nên xử lý thông điệp nhạy cảm sau khi TLS handshake và xác minh peer/certificate hoàn tất theo security policy.

**SslHandler.handshakeFuture()** cung cấp kết quả bắt tay TLS. Không coi channelActive() là bằng chứng TLS đã sẵn sàng. Pipeline inbound thường đặt SslHandler trước frame decoder và message decoder để ứng dụng nhận plaintext:

~~~text
Inbound:
TCP -> SslHandler -> FrameDecoder -> MessageDecoder -> StateHandler

Outbound:
State/Business -> MessageEncoder -> SslHandler -> TCP
~~~

Handshake TLS thất bại là lỗi transport/security; nó không phải AUTH_FAILED của application protocol. Giữ hai state machine riêng giúp log, metric và phản hồi lỗi chính xác hơn.

## 16. TCP và UDP: state machine có ý nghĩa khác nhau

### TCP

Một TCP connection thường có một state machine per-channel. TCP giữ thứ tự byte, nhưng không giữ ranh giới message; decoder framing phải phát message hoàn chỉnh trước state handler.

Một connection có thể giữ state lâu dài qua nhiều request. Khi channel inactive, session state chuyển CLOSED và cleanup.

### UDP

UDP không có connection stream như TCP. Mỗi datagram có thể được xử lý độc lập; nếu protocol cần session, ứng dụng phải tự định danh bằng session ID/peer identity:

~~~text
Datagram { sessionId, sequence, messageType, payload }
                  |
                  v
          SessionRegistry[sessionId]
                  |
          validate expiry / sequence
                  |
             state machine
~~~

Cần cân nhắc:

- Không chỉ dùng địa chỉ IP:port làm danh tính lâu dài nếu client có thể đổi port/NAT mapping.
- Session phải có expiry và giới hạn số lượng.
- Sequence/nonce giúp phát hiện replay hoặc datagram cũ theo semantics đã định nghĩa.
- Datagram có thể mất, trùng hoặc đến sai thứ tự; state machine phải xác định message nào có thể retry.
- Fragmentation/reassembly phải có message ID, số mảnh, deadline và memory cap.

Không áp dụng mù quáng state machine TCP lên từng datagram như thể mọi datagram đến đúng thứ tự và chỉ một lần.

## 17. Lỗi protocol và chính sách đóng phiên

Không phải mọi message sai state đều phải xử lý giống nhau. Cần định nghĩa severity:

| Lỗi | Ví dụ | Policy có thể dùng |
| --- | --- | --- |
| Lỗi cú pháp/frame | Length âm, payload hỏng | Đóng ngay; không tin cậy framing |
| Sai thứ tự nghiêm trọng | REQUEST trước HELLO | ERROR rồi close |
| Xác thực thất bại | Token không hợp lệ | Error chung, close hoặc giới hạn retry |
| Không có quyền | Principal không được phép operation | Trả lỗi nghiệp vụ, có thể giữ session |
| Duplicate request | ID đang pending | Reject hoặc idempotent replay |
| Quá tải | In-flight/queue đầy | BUSY, throttle hoặc từ chối |
| Request timeout | Backend không kịp deadline | Trả timeout nếu channel còn active |
| Client logout | Message LOGOUT hợp lệ | Graceful close |
| Lỗi nội bộ | Bug hoặc service unavailable | Error có mã an toàn, log chi tiết nội bộ |

Không gửi stack trace hoặc chi tiết xác thực ra client. Response nên có error code ổn định; log nội bộ chứa correlation ID và nguyên nhân đã được lọc dữ liệu nhạy cảm.

### Chuyển sang CLOSING một cách đơn điệu

Một state machine an toàn thường không cho state quay từ CLOSING về ACTIVE. Khi đã bắt đầu đóng:

- Không dispatch request mới.
- Hủy/đóng admission cho request đang chờ.
- Có thể gửi một response cuối nếu protocol cho phép.
- Đặt deadline graceful close.
- Cuối cùng channelInactive đưa state thành CLOSED.

Một callback xác thực thành công đến muộn không được phép hồi sinh connection đang CLOSING.

## 18. Backpressure và giới hạn state

State machine có thể đúng về logic nhưng vẫn bị lạm dụng nếu client tạo quá nhiều công việc trong state ACTIVE.

Các giới hạn nên có:

- Số request in-flight tối đa mỗi channel.
- Số request toàn hệ thống.
- Kích thước frame/payload tối đa.
- Số message trong batch và số event mỗi giây.
- Bounded worker queue và policy khi reject.
- Deadline cho auth, request và close.
- Outbound watermarks và quota response.
- Giới hạn session UDP, fragment và reassembly bytes.

**Channel.isWritable()** cho biết áp lực outbound theo write buffer watermarks, không phải số request backend đang pending. Nên theo dõi riêng pendingRequests, worker queue depth, thời gian chờ và số byte retained.

Khi quá tải, admission handler có thể từ chối request mới trước khi dispatch. Nếu tạm **setAutoRead(false)**, cần một điều kiện rõ để bật đọc lại; nếu không, channel có thể bị kẹt và state machine không bao giờ nhận được message cần để tiếp tục.

## 19. Kiểm thử state machine bằng EmbeddedChannel

State machine có thể kiểm tra mà không cần socket thật. Test nên xác minh cả message được forward lẫn message bị từ chối.

Ví dụ bên dưới giả định các DTO Hello, Authenticate, Request, Ping, Logout, AuthenticationSucceeded, ProtocolError và WelcomeMessage đã được định nghĩa theo code state handler ở phần 6.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;

public final class ProtocolStateMachineCheck {

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ProtocolStateHandler guard = new ProtocolStateHandler();
        EmbeddedChannel channel = new EmbeddedChannel(guard);

        try {
            // 1. CONNECTED chỉ cho HELLO.
            channel.writeInbound(new Hello(1, "demo"));
            check(guard.state() == ProtocolStateHandler.State.AWAIT_AUTH,
                "HELLO should move to AWAIT_AUTH");
            check(channel.readInbound() instanceof Hello,
                "HELLO should be forwarded");

            // 2. AUTH được nhận, nhưng chưa được phép REQUEST.
            channel.writeInbound(new Authenticate("test-token"));
            check(guard.state() == ProtocolStateHandler.State.AUTHENTICATING,
                "AUTH should move to AUTHENTICATING");
            check(channel.readInbound() instanceof Authenticate,
                "AUTH should reach AuthenticationHandler");

            // 3. User event nội bộ mô phỏng backend xác thực thành công.
            channel.pipeline().fireUserEventTriggered(
                new AuthenticationSucceeded(new Principal("user-1")));
            check(guard.state() == ProtocolStateHandler.State.ACTIVE,
                "Auth success should activate session");
            check(channel.readOutbound() instanceof WelcomeMessage,
                "Server should send welcome");

            // 4. REQUEST chỉ được forward khi ACTIVE.
            channel.writeInbound(new Request("req-1", "GET_PROFILE"));
            check(channel.readInbound() instanceof Request,
                "Active request should be forwarded");

            // 5. LOGOUT chuyển phiên sang CLOSING.
            channel.writeInbound(new Logout());
            check(guard.state() == ProtocolStateHandler.State.CLOSING,
                "LOGOUT should move to CLOSING");
            check(channel.readInbound() instanceof Logout,
                "LOGOUT should reach business handler");

            // 6. Message tiếp theo không được dispatch.
            channel.writeInbound(new Ping());
            check(channel.readInbound() == null,
                "PING after LOGOUT must not reach downstream");
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Các constructor của DTO là minh họa; cần khớp với lớp thực tế của dự án. Test state guard độc lập với encoder nên WelcomeMessage có thể được đọc dưới dạng object outbound.

### Test thứ tự sai

Tạo một EmbeddedChannel mới chỉ có state guard, gửi Request trước Hello:

- Request không được forward xuống inbound queue.
- Handler chuyển sang CLOSING và phát ProtocolError.
- Close listener đóng channel.
- Không có business side effect nào được gọi.

Test riêng các trường hợp: AUTH lặp, request trong AUTHENTICATING, callback auth cũ sau timeout, request sau LOGOUT và channelInactive khi còn pending.

### Test state theo từng channel

Tạo hai EmbeddedChannel với hai ProtocolStateHandler khác nhau:

- Channel A nhận HELLO và chuyển AWAIT_AUTH.
- Channel B vẫn ở CONNECTED.
- Một transition của A không được làm thay đổi state B.

Test này bắt lỗi dùng chung instance handler/state cho nhiều kết nối.

## 20. Kiểm thử tích hợp và quan sát vận hành

EmbeddedChannel phù hợp với logic state transition, nhưng không mô phỏng đầy đủ TCP, TLS, worker concurrency hay áp lực mạng.

Integration test với socket thật nên bao gồm:

1. Client kết nối nhưng không gửi HELLO; server đóng khi handshake deadline hết.
2. Client gửi REQUEST trước HELLO; server từ chối.
3. HELLO đúng version, AUTH thành công, REQUEST hợp lệ.
4. AUTH thất bại hoặc timeout; không thể gửi REQUEST sau đó.
5. Client gửi nhiều request với ID khác nhau và backend hoàn tất sai thứ tự.
6. Client gửi duplicate request ID hoặc retry sau reconnect.
7. Client gửi LOGOUT trong khi request đang pending.
8. Client ngắt kết nối khi backend đang xử lý; callback muộn không ghi response.
9. Gửi frame sai length/schema và xác minh policy đóng.
10. Tải cao với worker queue đầy, nhiều request in-flight và channel không writable.

Metric hữu ích:

| Metric | Câu hỏi được trả lời |
| --- | --- |
| Số channel theo state | Có nhiều phiên mắc ở AUTHENTICATING không? |
| Transition count theo loại | Client thường vi phạm state nào? |
| Invalid message count/code | Lỗi protocol hay client version mismatch? |
| Authentication latency/failure | Backend auth có chậm hoặc lỗi? |
| Pending requests per channel | Có client tạo quá nhiều request? |
| Request timeout/cancel | Backend hoặc mạng có chậm? |
| Duplicate request ID | Client retry hoặc protocol bug? |
| EventLoop lag | Handler có blocking/CPU-heavy không? |
| Outbound writable ratio | Server đang chịu áp lực ghi? |
| Session cleanup count | Channel đóng có dọn state đúng không? |

Không ghi token, mật khẩu hoặc payload riêng tư vào metric label/log. Dùng error code hữu hạn và correlation ID được kiểm soát.

## 21. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| Chỉ kiểm tra message có decode được không | Request đúng schema nhưng sai thứ tự vẫn chạy | State validation trước business handler |
| Dùng một boolean authenticated cho mọi state | Không biểu diễn AUTH đang chờ, closing, reauth | Enum/state machine có transition rõ |
| Chuyển ACTIVE trước khi auth hoàn tất | Request lọt vào khi chưa xác thực | AUTHENTICATING rồi mới ACTIVE |
| Sửa state từ worker thread trực tiếp | Race giữa timeout, close và auth callback | Đưa event về channel EventLoop |
| Dùng state handler chung cho mọi channel | Client này làm thay đổi state client khác | Instance per-channel |
| Cho REQUEST chạy trước HELLO vì payload hợp lệ | Vi phạm protocol sequence | Kiểm tra state và transition |
| Không giới hạn request pending | Memory/worker queue tăng vô hạn | Admission control, quota và deadline |
| Không xử lý callback auth đến muộn | Hồi sinh phiên đã đóng hoặc timeout | Token/state check trên EventLoop |
| Dùng TCP ordering như bảo đảm response ordering | Backend hoàn tất ngược thứ tự | Correlation ID hoặc reorder buffer |
| Coi TLS established là user authenticated | Nhầm xác thực kênh với xác thực ứng dụng | Tách TLS state và application state |
| Dùng TCP connection state cho UDP datagram | Giả định sai về delivery/order | Session registry có expiry/sequence |
| Đóng channel nhưng không dọn pending map/timer | Leak state và retained buffers | Cleanup trên channelInactive/close |
| Gửi chi tiết exception ra client | Lộ nội bộ và dữ liệu nhạy cảm | Error code ổn định, log nội bộ |
| Coi setAutoRead(false) là giải pháp quá tải duy nhất | Request đã nhận vẫn tồn tại; có thể kẹt đọc | Giới hạn in-flight/queue và resume read |
| Cho LOGOUT rồi vẫn nhận request mới | Side effect sau khi session đóng | CLOSING là trạng thái terminal cho admission |

## 22. Bài tập vận dụng

**Tình huống:** một server Netty dùng TCP và TLS. Sau handshake TLS, client phải gửi HELLO version 2, sau đó AUTH. Khi xác thực thành công, client được phép gửi nhiều REQUEST đồng thời. Client có thể CANCEL request hoặc LOGOUT trong lúc một request đang xử lý.

1. **TLS handshake xong thì connection đã ACTIVE chưa?** Chưa. TLS bảo vệ transport; application protocol vẫn cần HELLO và AUTH.
2. **REQUEST trước HELLO cần xử lý ở đâu?** State handler sau decoder và trước business handler phải từ chối.
3. **AUTH đang chờ backend, client gửi REQUEST thì sao?** Theo policy strict, từ chối/drop và có thể đóng; không dispatch nghiệp vụ khi chưa ACTIVE.
4. **Nhiều REQUEST đồng thời nên lưu state ở đâu?** Map theo request ID trong session per-channel, có giới hạn và timeout.
5. **Hai response hoàn tất khác thứ tự thì xử lý sao?** Dùng correlation ID nếu protocol cho out-of-order; nếu cần thứ tự, có reorder buffer giới hạn.
6. **CANCEL có chắc chắn dừng backend không?** Không. Cancellation best-effort; backend task và ByteBuf ownership phải cleanup theo hợp đồng riêng.
7. **LOGOUT trong lúc request pending có làm tất cả request tự rollback không?** Không. Cần policy drain/cancel/deadline; side effect đã xảy ra không tự rollback.
8. **Callback AUTH success đến sau khi connection CLOSING thì sao?** Bỏ event theo state/token, không chuyển lại ACTIVE.
9. **Nếu dùng một ProtocolStateHandler có field state và đánh dấu Sharable thì sao?** State của nhiều client có thể dùng chung; phải tạo instance per-channel hoặc lưu state theo channel với đồng bộ đúng.
10. **EmbeddedChannel có đủ chứng minh TLS và TCP fragmentation ngoài thực tế không?** Không. Cần socket integration test và TLS test thật.
11. **Nếu client gửi 100.000 request trong ACTIVE, state machine có tự bảo vệ tài nguyên không?** Không. Cần in-flight cap, worker queue hữu hạn, frame limit và backpressure.
12. **Một message đúng schema nhưng principal không có quyền có phải lỗi state không?** Không. Đó là lỗi authorization/business, tách khỏi state validation.

### Checklist thiết kế state machine

- [ ] Liệt kê state của connection và state của từng request riêng biệt.
- [ ] Định nghĩa message/event được phép trong mỗi state.
- [ ] Mỗi transition có điều kiện, action và state tiếp theo rõ ràng.
- [ ] Kiểm tra syntax/schema trước state; authorization sau khi có principal.
- [ ] Chỉ chuyển state đích sau khi thao tác bất đồng bộ thực sự thành công.
- [ ] Đưa state mutation về cùng EventLoop hoặc mô hình đồng bộ có thể chứng minh.
- [ ] Tạo stateful handler riêng cho từng channel.
- [ ] Có token/correlation ID để callback cũ không hoàn tất nhầm request mới.
- [ ] Đặt deadline cho handshake, auth, request và graceful close.
- [ ] Cleanup pending request, timer và ByteBuf khi channel inactive.
- [ ] Có in-flight limit, queue cap, frame limit và backpressure.
- [ ] Tách TLS handshake khỏi application authentication.
- [ ] Định nghĩa riêng semantics TCP và UDP.
- [ ] Kiểm thử valid/invalid order, timeout, cancel, duplicate, close và nhiều channel.
- [ ] Có integration test socket/TLS ngoài EmbeddedChannel.

**Ghi nhớ:** state machine làm cho protocol có **trình tự và quyền hợp lệ rõ ràng**. Decoder xác định message có đúng định dạng; state handler xác định message có được phép ở thời điểm hiện tại; authorization xác định principal có quyền thực hiện. Giữ state per-channel trên EventLoop, chuyển trạng thái sau khi điều kiện hoàn tất, và cleanup mọi request khi timeout/close để Netty server không xử lý nhầm message, không rò rỉ tài nguyên và không chặn I/O.
