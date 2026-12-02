# Kiểm tra dữ liệu theo trạng thái phiên giao thức

> **Chương:** Bảo vệ giao thức  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP; quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn EventLoop.  
> **Trọng tâm:** Một thông điệp hợp lệ về cú pháp **chưa chắc được phép xuất hiện ở thời điểm hiện tại**. Server phải kiểm tra dữ liệu theo trạng thái phiên do chính server quản lý: đã thiết lập TLS chưa, đã thương lượng phiên bản chưa, đã xác thực chưa, đang xử lý loại nghiệp vụ nào, và phiên đã đóng hay chưa.

## 1. Vì sao chỉ kiểm tra cú pháp là chưa đủ?

Giả sử một client TCP gửi bản tin `DATA 1 abc`. Bộ giải mã đã tách đúng frame, nội dung chỉ có ký tự hợp lệ, sequence number là số nguyên dương, payload dưới giới hạn kích thước. Tuy nhiên, nếu client chưa hoàn tất bước `AUTH`, server **không được xử lý `DATA`**. Ngược lại, một bản tin `AUTH` đúng định dạng cũng không được chấp nhận nếu phiên đã vào trạng thái `READY` và giao thức không cho phép xác thực lại.

Đó là khác biệt giữa **validation của từng message** và **validation theo phiên** (*stateful protocol validation*). Một parser tốt bảo vệ cấu trúc dữ liệu; một state machine tốt bảo vệ **thứ tự, quyền và ngữ nghĩa chuyển trạng thái**.

Các kiểu tấn công/lỗi điển hình:

- **Bỏ qua bước xác thực:** gửi `DATA` ngay sau khi kết nối hoặc sau `HELLO`, hy vọng handler nghiệp vụ chỉ kiểm tra format.
- **Đảo thứ tự thông điệp:** `AUTH` trước `HELLO`, hoặc dùng lệnh kết thúc trong khi một transaction chưa được chốt.
- **Phát lại/đảo sequence:** gửi lại request đã được xử lý, gửi nhảy số hoặc phản hồi trễ của phiên cũ.
- **Gửi dữ liệu trong lúc xác thực bất đồng bộ:** nhiều request có thể đi qua pipeline trước khi kết quả xác thực về.
- **Giả trạng thái phía client:** gửi cờ như `authenticated=true`, `phase=READY` rồi mong server tin theo.
- **Lạm dụng half-open session:** cố ý giữ một phiên ở bước handshake/xác thực để chiếm slot hoặc bộ nhớ.
- **Lợi dụng race condition:** chia sẻ một handler chứa state giữa nhiều `Channel` hoặc sửa state từ worker thread ngoài `EventLoop`.

**Nguyên tắc:** state có ý nghĩa bảo mật phải được tạo và cập nhật **ở server**, theo các sự kiện đã được xác minh, không dựa vào trạng thái do client tự khai báo.

### 1.1. Sau bài này người học làm được gì?

1. Phân biệt framing, validation cú pháp, validation ngữ nghĩa, authorization và validation theo state.
2. Mô hình hóa giao thức thành một finite-state machine (FSM) có chuyển trạng thái hợp lệ và trạng thái lỗi.
3. Dùng một instance Netty handler cho từng `Channel` để lưu trạng thái phiên một cách nhất quán trên `EventLoop`.
4. Chỉ chấp nhận thông điệp phù hợp với state hiện tại; sai thứ tự phải bị từ chối có kiểm soát.
5. Kết hợp TLS, authentication, sequence validation, timeout, giới hạn frame/WIP và quy tắc xử lý dữ liệu.
6. Thiết kế kiểm thử âm tính: bỏ qua AUTH, gửi lệnh sai state, replay, malformed frame, timeout và reconnect.

## 2. Nhiều lớp kiểm tra phải hoạt động cùng nhau

| Lớp | Ví dụ kiểm tra | Câu hỏi bảo mật |
| --- | --- | --- |
| **Transport/TLS** | Hoàn thành TLS handshake; client xác minh server certificate/hostname | Có đang nói chuyện với đúng peer trên kênh được bảo vệ? |
| **Framing** | `LengthFieldBasedFrameDecoder` hoặc `LineBasedFrameDecoder` có giới hạn | Byte stream đã tạo thành một message hoàn chỉnh, không quá lớn? |
| **Cú pháp** | Đúng câu lệnh, trường bắt buộc, kiểu số, encoding, độ dài | Message có đúng grammar đã công bố? |
| **Ngữ nghĩa** | Sequence dương, payload đúng miền giá trị, version hỗ trợ | Các giá trị có nghĩa và được phép không? |
| **Trạng thái phiên** | `DATA` chỉ khi `READY`; `AUTH` chỉ sau `HELLO` | Message có hợp lệ *ở thời điểm hiện tại* không? |
| **Xác thực & phân quyền** | Token/chứng chỉ hợp lệ; principal có quyền thực hiện lệnh | Ai gửi message và có được phép thực hiện nghiệp vụ này? |
| **Tài nguyên/giới hạn** | Deadline, per-session WIP, byte budget, rate limit | Một phiên có thể gây cạn tài nguyên hay không? |
| **Tính nhất quán nghiệp vụ** | Idempotency, transaction phase, kiểm tra version dữ liệu | Message có làm thay đổi trạng thái nghiệp vụ hợp lệ? |

Bộ giải mã chỉ thấy một frame hợp lệ **không thay thế** authorization. Một JWT hợp lệ **không thay thế** kiểm tra thứ tự transaction. TLS thành công **không tự đưa** phiên vào trạng thái nghiệp vụ đã xác thực.

Trong Netty, nên chia trách nhiệm rõ: decoder đặt ranh giới message; handler xác minh grammar; session handler giữ state, kiểm tra chuyển trạng thái và gọi logic nghiệp vụ; các bước tốn thời gian được offload đúng cách.

## 3. Mô hình FSM cho một phiên Netty

Xét một giao thức TCP demo dùng TLS và bản tin dạng dòng UTF-8. Server quy định:

1. Kết nối TLS phải xác thực xong trước khi đọc application command.
2. Client gửi `HELLO 1` để thương lượng protocol version 1.
3. Sau khi server trả `HELLO_OK`, client gửi `AUTH <token>`.
4. Nếu xác thực hợp lệ, server trả `AUTH_OK` và vào `READY`.
5. Trong `READY`, chỉ `PING`, `DATA <seq> <payload>` hoặc `QUIT` được chấp nhận.
6. Mọi vi phạm không thể phục hồi làm server chuyển sang `CLOSING`, trả lỗi ngắn nếu có thể và đóng kênh.

### 3.1. Các trạng thái và điều kiện chuyển

| State do server giữ | Message/sự kiện được phép | Điều kiện để chuyển | State kế tiếp |
| --- | --- | --- | --- |
| `TLS_HANDSHAKE` | Sự kiện TLS handshake | TLS thành công và chính sách TLS hợp lệ | `WAIT_HELLO` |
| `WAIT_HELLO` | `HELLO 1` | Đúng phiên bản, đúng grammar | `WAIT_AUTH` |
| `WAIT_AUTH` | `AUTH <token>` | Credential hợp lệ, còn trong deadline | `READY` |
| `READY` | `PING` | Không thay đổi quyền | `READY` |
| `READY` | `DATA <seq> <payload>` | Đúng sequence và payload | `READY` |
| `READY` | `QUIT` | Thực hiện kết thúc hợp lệ | `CLOSING` |
| **Bất kỳ state đang hoạt động** | Sai cú pháp, sai thứ tự, timeout nghiêm trọng | Không được xử lý nghiệp vụ | `CLOSING` |
| `CLOSING` | Không nhận thêm lệnh | Hủy timer, đóng Channel, dọn session state | Kết thúc |

```mermaid
stateDiagram-v2
    [*] --> TLS_HANDSHAKE
    TLS_HANDSHAKE --> WAIT_HELLO: TLS handshake OK
    TLS_HANDSHAKE --> CLOSING: TLS lỗi/timeout
    WAIT_HELLO --> WAIT_AUTH: HELLO 1
    WAIT_AUTH --> READY: AUTH hợp lệ
    READY --> READY: PING / DATA đúng sequence
    READY --> CLOSING: QUIT
    WAIT_HELLO --> CLOSING: Lệnh khác hoặc deadline
    WAIT_AUTH --> CLOSING: AUTH sai / lệnh khác / deadline
    READY --> CLOSING: Malformed / replay / vi phạm quyền
    CLOSING --> [*]: Channel closed
```

FSM phải được mô tả bằng **transition table** hoặc policy tương đương, thay vì hàng loạt câu `if` tùy tiện thiếu trạng thái mặc định. Mỗi trường hợp không được định nghĩa phải có hành vi xác định, thường là từ chối và đóng khi vi phạm giao thức nghiêm trọng (*fail closed*).

### 3.2. “State” là gì và không phải là gì?

- `channel.isActive()` là trạng thái transport; nó không thể thay cho `authenticated` hoặc `READY`.
- TLS handshake thành công cho phép xử lý application data qua kênh được bảo vệ, nhưng application authentication vẫn là bước riêng.
- Auth token hợp lệ cho biết danh tính theo cơ chế đã chọn; phải gắn **principal/permissions** do server thiết lập, không tin role do client gửi.
- State phiên thông thường là **per Channel**; reconnect tạo Channel/session mới. Nếu cần resume, phải dùng session ticket hoặc token được thiết kế, xác minh và ràng buộc với chính sách.
- Sequence trong demo chỉ chống việc gửi trùng/sai thứ tự **trong một phiên đang hoạt động**. Nó không bảo đảm chống replay giữa các lần reconnect; cần idempotency key/ledger lưu ở phía server cho mục tiêu đó.

## 4. Định nghĩa grammar và kiểm tra đầu vào trước khi chuyển state

Một giao thức phải có quy tắc rõ ràng cho bytes, giới hạn độ dài, lệnh, dấu phân cách, số và payload. Demo dùng dòng kết thúc bằng `\n` (chấp nhận CRLF nếu decoder chuẩn hóa), với các frame hợp lệ sau:

| Command | Định dạng | State hợp lệ | Ví dụ |
| --- | --- | --- | --- |
| HELLO | `HELLO 1` | `WAIT_HELLO` | `HELLO 1` |
| AUTH | `AUTH <token>` | `WAIT_AUTH` | `AUTH Abcd1234_secretDemo` |
| PING | `PING` | `READY` | `PING` |
| DATA | `DATA <seq> <payload>` | `READY` | `DATA 1 sample_01` |
| QUIT | `QUIT` | `READY` | `QUIT` |

Quy ước demo: chỉ chấp nhận ký tự ASCII hiển thị (0x20–0x7E), không chấp nhận byte điều khiển trong payload; token là chữ/số/`_`/`-` dài 16–128; payload của `DATA` dài 1–128 ký tự cùng tập ký tự; `seq` là số thập phân dương không có số 0 đứng đầu, tối đa 18 chữ số và phải đúng số tiếp theo của phiên.

**Không dùng `trim()` hoặc `split("\\s+")` một cách vô thức để “chấp nhận đại” mọi biến thể định dạng.** Nếu hợp đồng chỉ cho phép một dấu cách, các chuỗi `AUTH  token` hay `DATA 1 payload extra` cần bị từ chối, trừ khi grammar chủ đích cho phép. Parser có thể phân biệt canonical representation để tránh nhiều chuỗi khác nhau cùng được hiểu là một thông điệp.

### 4.1. Framing là rào chắn đầu tiên

TCP là dòng byte, không phải dòng message. Nếu không có decoder theo framing, một lần `channelRead()` có thể nhận nửa message hoặc nhiều message dính vào nhau.

Với line protocol, dùng:

```java
ch.pipeline().addLast(
        "frame", new LineBasedFrameDecoder(4096));
ch.pipeline().addLast(
        "text", new StringDecoder(StandardCharsets.UTF_8));
```

`LineBasedFrameDecoder(4096)` giới hạn chiều dài frame nhằm tránh tích lũy vô hạn. Khi một frame vượt giới hạn, decoder ném lỗi phù hợp và ứng dụng nên đóng hoặc xử lý theo chính sách. Không nên cố tiếp tục xử lý một stream khi cấu trúc framing đã mất đồng bộ.

Với giao thức nhị phân, dùng decoder khác phù hợp, ví dụ `LengthFieldBasedFrameDecoder` có `maxFrameLength`; cần kiểm tra integer overflow, giá trị length âm/không hợp lệ, trường checksum/signature nếu có và quy tắc endian.

### 4.2. Kiểm tra thứ tự khác với kiểm tra kiểu

Bản tin `DATA 1 abc` có thể vượt qua grammar và parse số nguyên. Nhưng nếu state là `WAIT_AUTH`, việc chỉ kiểm tra `DATA` ở handler business sẽ tạo lỗ hổng authorization bypass.

**Trình tự xử lý đúng** cho message đã decode:

```text
TLS/transport OK
    |
    v
Frame đủ và dưới maxFrameLength?
    |
    v
Character set + grammar hợp lệ?
    |
    v
State hiện tại có cho phép command?
    |
    v
Identity/authorization, value constraints, sequence/deadline hợp lệ?
    |
    v
Thực thi nghiệp vụ và chuyển state bằng sự kiện đã xác nhận
    |
    v
Trả response theo hợp đồng
```

Ở bài demo, việc so khớp grammar được thực hiện trong nhánh state để dễ đọc. Với giao thức lớn, có thể xây `parse → typed command → state transition`, nhưng **không được tạo side effect nghiệp vụ trước khi check state**.

## 5. Cài đặt server Netty bảo vệ giao thức bằng state machine

Mẫu dưới đây dùng **Java 17, Netty 4.1.x, TCP + TLS**. Nó chỉ minh họa authentication bằng một token từ biến môi trường; **không phải thiết kế hệ thống quản lý danh tính production**. Việc gửi token phải diễn ra qua TLS đã xác minh; trong sản phẩm thật cần mật mã/chính sách token, vòng đời/thu hồi, phân quyền theo principal, audit và chống brute-force.

Ứng dụng yêu cầu có sẵn chứng chỉ TLS server `certs/server.pem` và khóa riêng `certs/server.key`. Client phải tin CA phù hợp và xác minh hostname của chứng chỉ. Không dùng trust-all hoặc chuyển sang plaintext khi TLS lỗi.

### 5.1. Pipeline và vị trí lưu state

```text
TCP inbound bytes
    ↓
SslHandler                  → xác thực TLS, giải mã bytes
    ↓
LineBasedFrameDecoder       → cắt dòng, frame <= 4096 byte
    ↓
StringDecoder               → tạo String UTF-8
    ↓
IdleStateHandler            → phát READER_IDLE khi không có frame
    ↓
SessionHandler (mỗi Channel)→ FSM, grammar, auth, seq, deadline
    ↑
StringEncoder               → mã hóa String outbound
    ↑
Application responses
```

`SessionHandler` **không** được chia sẻ giữa nhiều `Channel`. Các field `state`, `nextSeq` và `authDeadline` được dùng trên `EventLoop` của Channel. Nếu phải làm xác thực I/O bất đồng bộ, cần thêm `AUTH_PENDING` và đưa kết quả về executor của Channel trước khi sửa state; phần tiếp theo phân tích trường hợp này.

### 5.2. Mã Java server đầy đủ

Tạo file `StatefulProtocolServer.java`:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class StatefulProtocolServer {
    private static final int PORT = 9443;

    public static void main(String[] args) throws Exception {
        // Token demo: tuyệt đối không ghi trực tiếp credential vào source.
        String expectedToken = System.getenv("NETTY_DEMO_TOKEN");
        if (expectedToken == null
                || !expectedToken.matches("[A-Za-z0-9_-]{16,128}")) {
            throw new IllegalStateException(
                    "NETTY_DEMO_TOKEN must be 16..128 URL-safe chars");
        }

        SslContext tls = SslContextBuilder
                .forServer(new File("certs/server.pem"),
                           new File("certs/server.key"))
                .build();

        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup io = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(boss, io)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            SslHandler ssl = tls.newHandler(ch.alloc());
                            ssl.setHandshakeTimeoutMillis(10_000);

                            ch.pipeline()
                                    .addLast("tls", ssl)
                                    .addLast("frame",
                                            new LineBasedFrameDecoder(4096))
                                    .addLast("text",
                                            new StringDecoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("encode",
                                            new StringEncoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("idle", new IdleStateHandler(
                                            60, 0, 0, TimeUnit.SECONDS))
                                    // Instance mới cho mỗi kết nối!
                                    .addLast("session",
                                            new SessionHandler(expectedToken));
                        }
                    });

            // sync() ở main; không gọi trong EventLoop.
            Channel listener = bootstrap.bind(PORT).sync().channel();
            System.out.println("Stateful protocol server at :" + PORT);
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            io.shutdownGracefully().syncUninterruptibly();
        }
    }

    enum State {
        TLS_HANDSHAKE, WAIT_HELLO, WAIT_AUTH, READY, CLOSING
    }

    static final class SessionHandler
            extends SimpleChannelInboundHandler<String> {
        private static final Pattern DATA = Pattern.compile(
                "DATA ([1-9][0-9]{0,17}) ([A-Za-z0-9_-]{1,128})");
        private static final Pattern TOKEN = Pattern.compile(
                "[A-Za-z0-9_-]{16,128}");

        private final byte[] expectedToken;
        private State state = State.TLS_HANDSHAKE;
        private long nextSeq = 1;
        private ScheduledFuture<?> authDeadline;

        SessionHandler(String token) {
            this.expectedToken = token.getBytes(StandardCharsets.US_ASCII);
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object event) throws Exception {
            if (event instanceof SslHandshakeCompletionEvent) {
                SslHandshakeCompletionEvent tlsEvent =
                        (SslHandshakeCompletionEvent) event;

                if (!tlsEvent.isSuccess()) {
                    // Không cho phép xử lý command nếu TLS lỗi.
                    ctx.close();
                    return;
                }
                state = State.WAIT_HELLO;
                authDeadline = ctx.executor().schedule(() -> {
                    if (state != State.READY && state != State.CLOSING) {
                        fail(ctx); // Không giữ session chưa auth vô hạn.
                    }
                }, 15, TimeUnit.SECONDS);
            } else if (event instanceof IdleStateEvent) {
                IdleStateEvent idle = (IdleStateEvent) event;
                if (idle.state() == IdleState.READER_IDLE) {
                    // Mốc im lặng theo frame đã decode, không thay
                    // thế timeout của từng request nghiệp vụ.
                    ctx.close();
                    return;
                }
            }

            super.userEventTriggered(ctx, event);
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {
            // Không tin Unicode control/unknown bytes trong protocol ASCII.
            if (!isVisibleAscii(line) || line.isEmpty()) {
                fail(ctx);
                return;
            }

            switch (state) {
                case WAIT_HELLO:
                    if (!line.equals("HELLO 1")) {
                        fail(ctx);
                        return;
                    }
                    state = State.WAIT_AUTH;
                    reply(ctx, "HELLO_OK\n");
                    return;

                case WAIT_AUTH:
                    if (!line.startsWith("AUTH ")) {
                        fail(ctx);
                        return;
                    }
                    String given = line.substring(5);
                    if (!TOKEN.matcher(given).matches()
                            || !MessageDigest.isEqual(
                                    given.getBytes(StandardCharsets.US_ASCII),
                                    expectedToken)) {
                        fail(ctx);
                        return;
                    }
                    // Chỉ server mới được xác lập READY sau khi check.
                    state = State.READY;
                    cancelAuthDeadline();
                    reply(ctx, "AUTH_OK\n");
                    return;

                case READY:
                    handleReady(ctx, line);
                    return;

                case TLS_HANDSHAKE:
                case CLOSING:
                default:
                    fail(ctx);
            }
        }

        private void handleReady(ChannelHandlerContext ctx, String line) {
            if (line.equals("PING")) {
                reply(ctx, "PONG\n");
                return;
            }

            if (line.equals("QUIT")) {
                state = State.CLOSING;
                cancelAuthDeadline();
                ctx.writeAndFlush("BYE\n")
                        .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            Matcher m = DATA.matcher(line);
            if (!m.matches()) {
                fail(ctx); // AUTH/HELLO lặp lại cũng bị từ chối.
                return;
            }

            long seq = Long.parseLong(m.group(1));
            if (seq != nextSeq || nextSeq == Long.MAX_VALUE) {
                fail(ctx); // Replay, nhảy số hoặc vượt ngân sách seq.
                return;
            }

            String payload = m.group(2);
            // Demo: chỉ có nghiệp vụ nhẹ, không blocking EventLoop.
            // Production: validate quyền/giới hạn trước side effect.
            nextSeq++;
            reply(ctx, "ACK " + seq + "\n");
            // Payload đã được xác minh nhưng không lưu ở demo.
            // ACK này không đại diện cho commit bền vững.
        }

        private static boolean isVisibleAscii(String line) {
            for (int i = 0; i < line.length(); i++) {
                char c = line.charAt(i);
                if (c < 0x20 || c > 0x7E) {
                    return false;
                }
            }
            return true;
        }

        private void reply(ChannelHandlerContext ctx, String response) {
            ctx.writeAndFlush(response)
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        private void fail(ChannelHandlerContext ctx) {
            if (state == State.CLOSING) {
                ctx.close();
                return;
            }
            state = State.CLOSING;
            cancelAuthDeadline();
            // Không trả raw exception hoặc secret cho peer.
            if (ctx.channel().isActive()
                    && ctx.channel().isWritable()) {
                ctx.writeAndFlush("ERR PROTOCOL\n")
                        .addListener(ChannelFutureListener.CLOSE);
            } else {
                ctx.close();
            }
        }

        private void cancelAuthDeadline() {
            if (authDeadline != null) {
                authDeadline.cancel(false);
                authDeadline = null;
            }
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx)
                throws Exception {
            state = State.CLOSING;
            cancelAuthDeadline();
            super.channelInactive(ctx);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Log nội bộ đã được phân loại; không đưa dữ liệu nhạy cảm
            // của request/token vào response trả cho client.
            System.err.println(
                    "Protocol/transport failure: "
                    + cause.getClass().getSimpleName());
            ctx.close();
        }
    }
}
```

### 5.3. Đọc mã theo các bất biến bảo mật

- `SslHandler` đứng **trước** frame decoder. `SslHandshakeCompletionEvent` thành công mới đưa state từ `TLS_HANDSHAKE` sang `WAIT_HELLO`. Nếu TLS thất bại, đóng kênh.
- `WAIT_HELLO` chỉ chấp nhận chính xác `HELLO 1`. Không có xử lý nghiệp vụ hoặc xác thực nào trước bước này.
- `WAIT_AUTH` chỉ chấp nhận `AUTH <token>`. Mã dùng `MessageDigest.isEqual` để tránh so sánh chuỗi thông thường; việc so sánh này **không thay cho** TLS, rate limit hoặc hệ thống cấp/thu hồi token thật.
- `READY` mới chấp nhận `PING`, `DATA`, `QUIT`. Một command `AUTH` lặp lại trong `READY` bị coi là vi phạm, thay vì mặc nhiên tạo luồng xác thực mới.
- `DATA` yêu cầu `seq == nextSeq`, nên replay cùng phiên hoặc nhảy số sẽ bị từ chối. Bộ đếm bắt đầu từ 1 cho mỗi Channel; tính đúng một lần xuyên reconnect phải được bảo vệ ở tầng khác.
- `reply()` ghi response bất đồng bộ và đóng nếu write thất bại. `ACK` trong demo chỉ xác nhận server đã nhận và qua kiểm tra, **không** có nghĩa nghiệp vụ đã commit vào database.
- `authDeadline` bắt đầu **sau TLS handshake**, tránh nhầm thời gian thương lượng TLS với thời gian client hoàn thành HELLO/AUTH; deadline được hủy khi `READY` hoặc đóng.
- `IdleStateHandler` phát hiện không có inbound frame sau khoảng 60 giây; nó không thay thế deadline từng request hoặc khả năng phát hiện peer chỉ gửi các PING vô nghĩa.
- Mỗi `Channel` có `SessionHandler` riêng. Không đánh dấu `@Sharable` rồi dùng chung các field mutable như `state` và `nextSeq` giữa các phiên.

**Một chi tiết triển khai:** biến `payload` trong ví dụ dùng để xác thực grammar và ranh giới state, chưa được ghi database. Trong ứng dụng thực, thực hiện authorization theo `principal` và resource trước khi gọi business handler; transition/sequence commit phải gắn với kết quả xử lý đáng tin, không chỉ với lúc nhận message.

### 5.4. Dòng lệnh hợp lệ và không hợp lệ

Một phiên hợp lệ (ứng dụng đã hoàn thành TLS handshake):

```text
Client -> HELLO 1
Server -> HELLO_OK
Client -> AUTH Abcd1234_secretDemo
Server -> AUTH_OK
Client -> DATA 1 order_01
Server -> ACK 1
Client -> PING
Server -> PONG
Client -> DATA 2 order_02
Server -> ACK 2
Client -> QUIT
Server -> BYE
[Server đóng kênh]
```

Chuỗi sau **không hợp lệ** dù `DATA` đúng cú pháp:

```text
Client -> HELLO 1
Server -> HELLO_OK
Client -> DATA 1 order_01    # Chưa AUTH
Server -> ERR PROTOCOL
[Server đóng kênh]
```

Tương tự, gửi lại `DATA 1 ...` sau khi đã ACK sequence 1 sẽ bị từ chối trong cùng phiên.

Token ví dụ trong transcript chỉ là ký hiệu dạy học. Khi chạy demo, dùng token đủ dài theo quy ước, cất trong biến môi trường, không dùng token thật trong logs, shell history hoặc transcript và không chia sẻ token giữa môi trường thử nghiệm và production.

## 6. Bất đồng bộ: đừng chuyển state trước khi xác minh xong

Code demo dùng một so sánh token cục bộ rất nhanh trên `EventLoop`. Trong production, authentication có thể phải gọi identity provider, database hoặc external policy service. **Không được chặn `EventLoop`** bằng `Future.get()`, `Thread.sleep()`, blocking HTTP client hay `sync()` trong handler.

### 6.1. Phải có trạng thái trung gian `AUTH_PENDING`

Một lỗi thiết kế phổ biến:

```java
// SAI: bắt đầu xác thực async nhưng đã mở quyền xử lý DATA.
authService.verifyAsync(token);
state = State.READY;
```

Đúng hơn, mở rộng FSM:

```mermaid
stateDiagram-v2
    WAIT_AUTH --> AUTH_PENDING: AUTH đúng grammar, bắt đầu verify
    AUTH_PENDING --> READY: verify success + principal hợp lệ
    AUTH_PENDING --> CLOSING: verify failed/timeout/cancel
    AUTH_PENDING --> CLOSING: command đến sai state
```

Tại `AUTH_PENDING`, nếu pipeline vẫn nhận inbound messages, phải có hành vi rõ: từ chối hoặc tạm dừng đọc và giữ **hard limit** cho frame đã decode; không đưa request vào queue nghiệp vụ không giới hạn. Khi callback xác thực trả về, chuyển kết quả về `ctx.executor()` để xử lý state của Channel trên đúng executor, và kiểm tra `ctx.channel().isActive()` cùng state hiện tại trước khi cấp quyền.

Một mô hình pseudocode:

```java
// Chỉ minh họa ý tưởng, không phải mã ghép trực tiếp vào demo.
state = State.AUTH_PENDING;
authService.verifyAsync(token).whenComplete((principal, error) -> {
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive() || state != State.AUTH_PENDING) {
            return; // Callback muộn, phiên đã đóng/hủy.
        }
        if (error != null || principal == null) {
            fail(ctx);
            return;
        }
        sessionPrincipal = principal; // Giá trị do server xác thực.
        state = State.READY;
        reply(ctx, "AUTH_OK\n");
    });
});
```

**Cần xử lý cả việc không lên lịch callback được** khi executor đang shutdown, timeout của `AUTH_PENDING` và cleanup dữ liệu đang giữ. `CompletableFuture` chạy ở thread pool không có nghĩa state per-Channel trở nên thread-safe.

### 6.2. Một request thuộc phase nào khi worker trả kết quả muộn?

Ví dụ có bước `TRANSFER_BEGIN → TRANSFER_COMMIT`. Nếu worker xử lý xong sau khi client đã hủy transaction, server không được áp kết quả vào state mới chỉ vì callback mang “success”. Có thể dùng:

- `transactionId`, `requestId` hoặc `generationId` do server quản lý.
- Kiểm tra trước khi commit: state hiện tại, principal, deadline, version và transaction ID khớp.
- Cơ chế compare-and-set/transaction ở kho dữ liệu cho state bền vững.
- Callback muộn không được hồi sinh phiên đã đóng.

FSM của Channel giúp kiểm tra thứ tự message ở tầng network. Với các thay đổi dữ liệu quan trọng, cần kết hợp **transactional consistency** ở tầng business/store; state trong RAM không đủ bảo vệ nhiều server instances.

## 7. Replay, sequence number và khôi phục phiên

Trong ví dụ, sequence phải tăng 1 với mỗi lệnh DATA. Điều này tạo bất biến:

```text
Chỉ ở READY mới nhận DATA.
DATA n chỉ hợp lệ nếu n == nextSeq.
Sau khi chấp nhận, nextSeq tăng theo quy tắc.
Mỗi phiên có bộ đếm riêng do server giữ.
```

Một kẻ gửi `DATA 5 foo` khi server đang chờ `DATA 1` bị từ chối. Gửi lại `DATA 1 foo` sau khi đã nhận ACK 1 cũng bị từ chối. Nhưng nếu kết nối mất và client tạo phiên mới, `nextSeq` trở lại 1; cùng một nghiệp vụ có thể được gửi lại.

Vì vậy:

| Mục tiêu | Cơ chế |
| --- | --- |
| Đúng thứ tự *trong một Channel* | Per-session sequence / FSM |
| Chống phát lại xuyên reconnect | Stable request ID, idempotency ledger hoặc replay window phù hợp |
| Chống giả mạo người gửi | TLS/mTLS, token hoặc chữ ký thông điệp theo chính sách |
| Chống commit trùng | Unique constraint, idempotent transaction và xử lý atomic |
| Khôi phục state sau reconnect | Resume token được xác minh, offset/version, snapshot/reconciliation |
| Chống hết hạn/giữ phiên cũ | Session expiry, generation/version, revoke và cleanup |

**Sequence number không tự chống replay giữa các phiên, cũng không phải mật mã chống giả mạo.** Đối với giao dịch như thanh toán, ACK phải phản ánh kết quả giao dịch có thể truy vết. Không tự retry một thao tác không idempotent chỉ vì Channel đóng trước lúc nhận ACK.

## 8. Tích hợp với ByteBuf, backpressure và TLS

### 8.1. Cơ chế sở hữu ByteBuf

Trong demo, `LineBasedFrameDecoder` tạo frame và `StringDecoder` chuyển thành `String`. `SessionHandler` không giữ inbound `ByteBuf` qua callback nên không cần tự `retain()`/`release()`.

Nếu nhận trực tiếp `ByteBuf` bằng `SimpleChannelInboundHandler<ByteBuf>`, Netty mặc định tự release message sau `channelRead0()`. Khi cần giao parsing/verification cho worker khác, hãy copy dữ liệu cần dùng hoặc `retainedDuplicate()` trước handoff, rồi release phần ownership mới ở worker `finally` và nhánh queue rejection.

Không bao giờ giữ reference tới một `ByteBuf` auto-release bên trong callback bất đồng bộ mà không giữ lifetime đúng hợp đồng. Việc `retain()` chỉ kéo dài lifetime, **không biến buffer mutable thành thread-safe**.

### 8.2. Per-session limits và backpressure

FSM không bảo vệ server khỏi DoS bằng cách gửi quá nhiều message hợp lệ. Cần thêm:

- **Framing bound:** `maxFrameLength`, giới hạn payload và decode errors.
- **Handshake/auth deadline:** không cho giữ hàng nghìn Channel ở `WAIT_AUTH` vô hạn.
- **Rate limit theo principal/IP/connection:** bảo vệ bước AUTH và command nhạy cảm; áp dụng chính sách không làm lộ danh tính.
- **Global/per-Channel WIP:** giới hạn request đang xử lý và queue; tránh một client độc chiếm worker.
- **Backpressure:** `setAutoRead(false)` khi đạt ngưỡng và bật lại theo low watermark, nhưng vẫn có hard admission check cho frame đã vào pipeline.
- **Outbound flow control:** `Channel.isWritable()` và `WriteBufferWaterMark`, không enqueue response vô hạn khi peer đọc chậm.
- **Timeout nghiệp vụ:** session idle khác với deadline của `AUTH_PENDING`, `TRANSFER_COMMIT` hoặc request cụ thể.

Gọi `CallerRunsPolicy` với một worker pool blocking từ Netty handler có thể khiến task chạy ngay trên `EventLoop` khi pool đầy. Dùng bounded queue, rejection rõ ràng và offload không blocking.

### 8.3. Tầm quan trọng của TLS

Trong mẫu, `AUTH` chứa credential. Nếu gửi qua plaintext TCP, bất kỳ đối tượng nào quan sát được đường truyền có thể đọc và phát lại token. Vì vậy demo dùng `SslHandler` bắt buộc; client phải xác minh chain và hostname, không dùng `InsecureTrustManagerFactory` để “sửa” lỗi certificate.

Kể cả có TLS:

- TLS handshake thành công không tương đương client có quyền gửi DATA.
- `HELLO` và `AUTH` vẫn cần grammar, state validation và authorization.
- Heartbeat chỉ xác nhận liveness theo giao thức, không thay cho xác thực danh tính.
- Một kết nối mới (dù có TLS session resumption) không tự sở hữu state nghiệp vụ cũ nếu protocol chưa xác minh việc resume.

## 9. Kiểm thử FSM, cả đường thành công lẫn đường từ chối

### 9.1. Ma trận kiểm thử âm tính

| Kịch bản | Dữ liệu/sự kiện | Kỳ vọng |
| --- | --- | --- |
| Happy path | TLS OK → HELLO → AUTH đúng → DATA 1 → DATA 2 → QUIT | Chỉ xử lý các bước hợp lệ; kết thúc sạch |
| Bỏ qua HELLO | `AUTH ...` ngay sau TLS | Không xác thực; `ERR PROTOCOL` và đóng |
| Bỏ qua AUTH | HELLO rồi `DATA 1 sample` | Không gọi business; đóng |
| Version sai | `HELLO 99` | Không thương lượng; đóng |
| AUTH lặp lại | Sau khi READY gửi lại `AUTH ...` | Từ chối vì sai state |
| DATA lặp | `DATA 1 x` hai lần trong một phiên | Chỉ lần đầu hợp lệ; lần sau đóng |
| DATA nhảy sequence | Server chờ 2 nhưng nhận 5 | Từ chối; không cập nhật state |
| Số không canonical | `DATA 0001 x`, `DATA -1 x` | Parser từ chối |
| Payload không hợp lệ | Có khoảng trắng, control char, quá dài | Từ chối |
| Frame không có delimiter, quá dài | Hơn `maxFrameLength` | Decoder báo lỗi, đóng |
| AUTH sai/timeout | Token sai hoặc không gửi trong deadline | Không bao giờ chuyển READY |
| TLS thất bại | Chứng chỉ/kênh TLS không hợp lệ | Không xử lý application command |
| Callback auth đến muộn | Channel đã đóng khi identity provider trả lời | Không mở lại quyền hoặc ghi response |
| Một client spam lệnh hợp lệ | Vượt WIP/byte/rate budget | Giảm đọc hoặc từ chối, không phình queue vô hạn |
| Reconnect rồi gửi lại request cũ | Sequence reset trên Channel mới | Tầng idempotency xử lý trùng xuyên phiên |

### 9.2. Kiểm thử state handler bằng EmbeddedChannel

`EmbeddedChannel` rất hữu ích để test **logic session** mà không mở socket thật. Có thể đưa trực tiếp `String` vào `SessionHandler` rồi phát một `SslHandshakeCompletionEvent.SUCCESS` mô phỏng đã hoàn tất handshake. Ví dụ bên dưới là mã test cùng package, sử dụng class nested `SessionHandler` trong mã demo:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

// Trong test class (dùng cùng package với server):
String token = "DemoCredential_2026";
EmbeddedChannel ch = new EmbeddedChannel(
        new StatefulProtocolServer.SessionHandler(token));

ch.pipeline().fireUserEventTriggered(
        SslHandshakeCompletionEvent.SUCCESS);
ch.writeInbound("HELLO 1");
Object hello = ch.readOutbound();
if (!"HELLO_OK\n".equals(hello)) {
    throw new AssertionError("Expected HELLO_OK");
}

ch.writeInbound("AUTH " + token);
Object auth = ch.readOutbound();
if (!"AUTH_OK\n".equals(auth)) {
    throw new AssertionError("Expected AUTH_OK");
}

ch.writeInbound("DATA 1 sample");
Object ack = ch.readOutbound();
if (!"ACK 1\n".equals(ack)) {
    throw new AssertionError("Expected ACK 1");
}

ch.finishAndReleaseAll();
```

Ở test này không gắn `SslHandler`/socket thật nên **không chứng minh TLS handshake có an toàn**; ta chỉ chủ động mô phỏng event để kiểm tra transition logic. Cần integration test riêng cho TLS, framing, certificate validation, timeout và thứ tự wire bytes. Với các scheduled tasks, dùng API thực thi/điều khiển thời gian của `EmbeddedChannel` phiên bản đang dùng; không giả định `writeInbound()` lập tức kích hoạt mọi timer.

### 9.3. Kiểm thử không bị side effect trước authorization

Với các handler chứa logic nghiệp vụ thật, nên dùng mock/stub có bộ đếm:

1. Gửi `DATA` ở `WAIT_HELLO`/`WAIT_AUTH` và xác nhận service business **chưa hề được gọi**.
2. Gửi DATA với sequence sai và xác nhận không có write vào database hoặc event broker.
3. Gửi AUTH sai và xác nhận session principal không được thiết lập.
4. Đóng Channel khi đang xác thực bất đồng bộ, xác nhận callback muộn không chuyển state sang READY.
5. Thực hiện concurrency test với nhiều `Channel` và token/sequence khác nhau, xác nhận state của một client không ảnh hưởng client khác.
6. Chạy leak detection ở mức phù hợp trong test khi parser/handler truyền `ByteBuf` qua ranh giới luồng.

## 10. Quan sát và xử lý lỗi trong production

Không chỉ đếm `bytes_received`; nên đo sự kiện **theo state và lý do từ chối**, với cardinality được kiểm soát.

| Metric/event | Ý nghĩa |
| --- | --- |
| `session.state.transitions` | HELLO, AUTH, READY và CLOSING theo lý do |
| `session.handshake.duration` | Thời gian TLS handshake, tách khỏi auth deadline |
| `session.auth.duration` | Thời gian xác thực thực tế |
| `session.protocol_violation.count` | Cú pháp, sai thứ tự, sequence/replay, version |
| `session.auth_failures.count` | Lỗi xác thực và ngưỡng/rate limits |
| `session.timeout.count` | Deadline setup, idle, request, downstream |
| `session.active_by_phase` | Số Channel đang chờ HELLO/AUTH/READY |
| `business.inflight`, `business.queue.depth` | Phát hiện overload phía nghiệp vụ |
| `netty.event_loop.lag` | Phát hiện blocking callback và timer chạy muộn |
| `channel.outbound.unwritable.time` | Peer đọc chậm hoặc backlog write buffer |

**Không log token, payload nhạy cảm, session keys, credentials hoặc nguyên văn thông báo chứa dữ liệu cá nhân.** Thay vào đó, log state, command type, reason code, request/correlation ID đã kiểm soát, địa chỉ peer theo chính sách lưu trữ log và trace khi cần.

Khi phát hiện nhiều vi phạm:

- Ưu tiên hạn chế ảnh hưởng bằng reject/close có kiểm soát; không đáp lại bằng stack trace hoặc dữ liệu nhạy cảm.
- Phân biệt lỗi do client sai giao thức với lỗi kết nối mạng, lỗi TLS và quá tải hệ thống.
- Kiểm tra protocol version rollout: client cũ và mới có thể không tương thích; nên hỗ trợ thương lượng có kiểm soát hoặc đóng rõ ràng.
- Nếu request đã ghi vào hệ thống bền vững nhưng response thất bại, áp dụng idempotency/reconciliation thay vì tự thực hiện lại thao tác.
- Mọi nới lỏng state validation phải được đánh giá bảo mật, kiểm thử âm tính và theo dõi rollback.

## 11. Bài tập củng cố

### Bài 1 — Vẽ state machine cho nghiệp vụ thanh toán

Thiết kế các trạng thái `NEW → AUTHENTICATED → PAYMENT_PREPARED → PAYMENT_COMMITTED → CLOSED`. Xác định lệnh nào hợp lệ mỗi phase, lệnh nào cần authorization và transaction deadline. Mô tả ứng xử khi nhận `COMMIT` trước `PREPARE` hoặc `COMMIT` bị gửi lại.

### Bài 2 — Bổ sung AUTH_PENDING bất đồng bộ

Sửa ví dụ để xác thực token trên một bounded worker pool hoặc asynchronous identity provider. Thêm `AUTH_PENDING`, không chặn `EventLoop`, không cho DATA đi qua trước khi auth thành công. Chỉ cấp `READY` nếu callback đúng phiên, còn active, chưa quá deadline và trả về principal có quyền.

### Bài 3 — Chống replay khi reconnect

Nâng giao thức demo bằng `requestId` ổn định và một idempotency store có unique constraint. Cho client gửi `DATA`, cắt kết nối ngay trước khi nhận ACK, rồi reconnect và retry. Chứng minh server không áp dụng cùng business side effect hai lần.

### Bài 4 — Chuyển sang protocol nhị phân

Thay line framing bằng `LengthFieldBasedFrameDecoder` và typed command decoder. Đặt upper bound cho frame, payload và integer values. Đảm bảo decoder không làm biến đổi state trước khi session validator xác nhận command hợp lệ.

### Bài 5 — Kiểm thử âm tính có hệ thống

Viết bảng kiểm thử toàn bộ cặp `(state, command)`. Với mỗi chuyển trạng thái không được định nghĩa, assert từ chối hoặc đóng kênh. Bổ sung fuzzing input, max-frame test, authentication timeout, worker callback muộn và kiểm tra không leak `ByteBuf`.

**Điểm cốt lõi:** Bảo vệ một giao thức Netty không chỉ là parse đúng bytes. Mọi message phải được kiểm tra **đúng phiên bản, đúng dữ liệu, đúng trạng thái, đúng quyền và đúng ngân sách tài nguyên** trước khi tạo side effect. FSM do server sở hữu, được cập nhật tuần tự trong `EventLoop` và được kiểm thử bằng cả đường hợp lệ lẫn đường vi phạm, là lớp phòng thủ cốt lõi chống bỏ qua bước xác thực, đảo thứ tự, replay và race condition.

