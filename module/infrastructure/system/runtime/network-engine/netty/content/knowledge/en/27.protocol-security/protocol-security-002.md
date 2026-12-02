# Xác thực trước khi cho phép thao tác có đặc quyền

## 1. Bối cảnh: một kết nối TCP không đồng nghĩa được tin cậy

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, ứng dụng dùng `EventLoop`, `Channel`, `ChannelPipeline` và codec để xây dựng client/server bất đồng bộ trên TCP/UDP. Ta còn phải quản lý `ByteBuf`, reference counting, backpressure, TLS, các tác vụ nghiệp vụ và kiểm thử bằng `EmbeddedChannel` mà không chặn EventLoop. Khi server có những lệnh như xem số liệu quản trị, thay đổi cấu hình, xuất dữ liệu hoặc kích hoạt công việc quan trọng, việc đọc được một frame hợp lệ **không đủ** để cho phép thi hành lệnh.

Ví dụ, một TCP server nhận:

```text
AUTH <credential>
ADMIN GET_METRICS
```

Nếu handler xử lý lệnh quản trị chạy trước khi credential được xác minh, client có thể thực hiện thao tác có đặc quyền mà không cần đăng nhập. Nếu server xử lý `AUTH` bất đồng bộ nhưng vẫn cho các lệnh tiếp theo đi qua trong lúc chờ, lỗ hổng **race giữa xác thực và thao tác** vẫn tồn tại.

Đề bài **“Xác thực trước khi cho phép thao tác có đặc quyền”** thuộc chương **Bảo vệ giao thức**. Mục tiêu là thiết kế một ranh giới trong pipeline bảo đảm:

- Danh tính được xác minh bằng cơ chế đáng tin cậy trước khi cho phép thao tác cần xác thực.
- Quyền hạn được kiểm tra **ở đúng hành động/tài nguyên**, không chỉ tại thời điểm mở socket.
- Một phiên đang chờ xác thực, xác thực lỗi, hết hạn hoặc đã bị thu hồi không thể đi vào handler đặc quyền.
- Các callback xác thực bất đồng bộ phải trở về đúng ngữ cảnh Channel; không gây blocking EventLoop, race hoặc lưu `ByteBuf` đã release.
- Khi quá tải, hết thời gian, mất kết nối hoặc gặp dữ liệu không hợp lệ, server **fail closed** và giải phóng tài nguyên.

Sau bài, người học có thể triển khai authentication gate trong Netty, nối nó với authorization handler và kiểm thử rõ bằng chứng rằng một thao tác đặc quyền không chạy trước khi xác thực thành công.

## 2. Ba khái niệm cần phân biệt: kênh an toàn, danh tính và quyền

| Lớp kiểm soát | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Bảo vệ đường truyền** | Byte trên mạng có được mã hóa/toàn vẹn? Danh tính của peer có được TLS xác minh? | `SslHandler`, trust store, hostname verification, mTLS |
| **Authentication (AuthN)** | Yêu cầu hoặc kết nối này thuộc về ai? Bằng chứng danh tính có hợp lệ, còn hạn? | Token có chữ ký hợp lệ, session, chứng chỉ client được tin cậy |
| **Authorization (AuthZ)** | Danh tính đó có được làm hành động này trên tài nguyên này tại thời điểm này? | `metrics:read` cho tenant A, quyền quản trị trong phạm vi dự án |

**TLS không tự biến mọi client thành administrator.** Trong TLS thông thường, client xác minh server; server chưa chắc biết danh tính ứng dụng của client. mTLS có thể xác thực chứng chỉ client nhưng server vẫn phải ánh xạ chứng chỉ đó tới principal và kiểm tra quyền. Ngược lại, có token ứng dụng mà truyền qua TCP plaintext có thể làm lộ thông tin đăng nhập khi đi trên mạng không tin cậy.

Thực tế, nên có thứ tự:

```text
TCP connected
    ↓
TLS handshake và xác thực peer theo policy
    ↓
Giải mã frame, giới hạn độ dài và định dạng
    ↓
Authentication: xác minh credential và gắn danh tính đã kiểm chứng
    ↓
Authorization: kiểm tra hành động + tài nguyên + tenant + trạng thái phiên
    ↓
Thực thi thao tác có đặc quyền
    ↓
Ghi kết quả qua encoder/TLS và audit
```

AuthN và AuthZ là hai quyết định có thể thay đổi theo thời gian: một phiên được xác thực lúc 10:00 không có nghĩa mọi thao tác lúc 11:00 đều còn hợp lệ nếu credential hết hạn hoặc quyền bị thu hồi.

## 3. Xác định ranh giới tin cậy trong ChannelPipeline

Trong Netty, inbound đi từ đầu pipeline về cuối. Với TCP/TLS truyền lệnh văn bản, một pipeline điển hình:

```text
Socket / TCP ciphertext
          │
          ▼
SslHandler                 ← giải mã TLS; chỉ cho plaintext hợp lệ đi tiếp
          │
          ▼
LineBasedFrameDecoder      ← giới hạn độ dài frame; cắt ranh giới dòng
          │
          ▼
StringDecoder              ← tạo String từ UTF-8
          │
          ▼
AuthenticationGate         ← CHẶN mọi lệnh chưa được xác thực
          │
          ▼
PrivilegedCommandHandler   ← kiểm tra quyền từng lệnh rồi mới thi hành
          │
          ▼
Business / audit
```

Đường outbound về socket đi theo chiều ngược: `PrivilegedCommandHandler` ghi response qua `StringEncoder` và `SslHandler`. Phải hiểu `ctx.writeAndFlush(...)` bắt đầu outbound **từ vị trí `ctx`**, còn `channel.writeAndFlush(...)` bắt đầu từ phía cuối pipeline; handler gọi sai vị trí có thể vô tình bỏ qua encoder hoặc TLS.

### 3.1. Tính chất bắt buộc của authentication gate

Một gate đúng phải đáp ứng các bất biến:

1. **Chưa xác thực:** chỉ nhận loại thông điệp được phép cho giai đoạn xác thực, không `fireChannelRead` lệnh đặc quyền xuống handler sau.
2. **Đang xác minh:** không cho lệnh thứ hai vượt qua trong khi chờ callback; đặt giới hạn hoặc từ chối rõ.
3. **Xác thực thành công:** ghi nhận một principal đã được verifier kiểm chứng; chỉ lúc đó cho message nghiệp vụ đi tiếp.
4. **Hết hạn/thu hồi/thất bại:** xóa trạng thái và đóng hoặc yêu cầu xác thực lại theo giao thức có thiết kế rõ.
5. **Kênh đóng:** kết quả xác thực đến muộn không được làm sống lại Channel hoặc gắn danh tính vào phiên khác.

Không dựa vào tên lệnh do client tự khai như `isAdmin=true`, một header tùy ý hoặc thông tin người dùng chưa xác thực để quyết định quyền.

### 3.2. Gate phải nằm trên mọi đường tới thao tác đặc quyền

Nếu một pipeline khác (TCP port khác, WebSocket route khác, HTTP handler khác) gọi trực tiếp service có đặc quyền mà không đi qua gate, hệ thống vẫn có lỗ hổng. Gate ở tầng Netty là lớp bảo vệ quan trọng nhưng **business service** cũng nên có hợp đồng principal/permission rõ ràng để tránh các đường gọi nội bộ bỏ qua xác thực.

Đặc biệt, không thêm một handler có thể kích hoạt lệnh đặc quyền **trước** authentication gate trong inbound pipeline. Nếu thiết kế có handler tự sửa pipeline khi nâng cấp giao thức, phải bảo đảm gate được lắp đúng trước khi có byte nghiệp vụ được dispatch.

## 4. Chọn giao thức xác thực phù hợp

Có nhiều cách để server nhận bằng chứng danh tính. Chọn cơ chế tùy loại client, mức tin cậy và yêu cầu vận hành.

| Cơ chế | Cách dùng | Điều cần kiểm tra |
|---|---|---|
| **Opaque token** | Client gửi token; server tra cứu/kiểm chứng qua auth service | Token tồn tại, còn hạn, trạng thái bị thu hồi, audience/scope |
| **JWT có chữ ký** | Server kiểm chứng chữ ký bằng khóa tin cậy và các claim | Algorithm allowlist, issuer, audience, `exp`/`nbf`, key rotation; không tin claim chưa verify |
| **Session cookie** | Thường dùng HTTP/WebSocket qua browser | Session validity, cookie flags, Origin/CSRF theo threat model |
| **mTLS client certificate** | Client trình chứng chỉ ở TLS handshake | Chain trust, thời hạn, chính sách cert, identity mapping, authorization |
| **Challenge-response** | Server cấp nonce, client chứng minh sở hữu khóa/secret | Nonce khó đoán, hết hạn, dùng một lần, bind phiên; chống replay |

Ví dụ của bài sử dụng **opaque credential** được kiểm tra bất đồng bộ bởi một `CredentialVerifier`. Cách này cho phép tập trung vào state machine và pipeline; cách sinh, lưu, ký hoặc tra cứu token thuộc auth service chuyên trách. Ví dụ **không** tự viết hệ thống mật mã hoặc lưu password thô.

### 4.1. Credential không phải dữ liệu để ghi log

Không log toàn bộ `AUTH <credential>`, secret, private key, cookie, Authorization header hoặc toàn bộ TLS plaintext. Khi cần audit, ghi `requestId`, principal đã xác thực, hành động, tài nguyên, lý do deny đã chuẩn hóa và thời điểm. Cần giới hạn độ dài credential từ trước để tránh chiếm dụng RAM và CPU.

### 4.2. Chống replay và chia sẻ token

Một bearer token bị đánh cắp có thể được sử dụng lại trong thời gian còn hạn. TLS bảo vệ khi truyền nhưng không giải quyết việc token đã bị lộ từ log hay thiết bị. Với thao tác có nguy cơ cao, cân nhắc token ngắn hạn, revocation, audience binding, mTLS, proof-of-possession hoặc challenge/nonce phù hợp. Dữ liệu yêu cầu có tác dụng phụ còn cần idempotency key, kiểm tra phiên bản tài nguyên và chống request replay ở tầng nghiệp vụ.

## 5. State machine của kết nối và thời điểm được phép xử lý lệnh

Giả sử protocol TCP minh họa có hai loại message:

```text
AUTH <opaque-token>
ADMIN GET_METRICS
```

Quy ước: mỗi message kết thúc bằng newline, chỉ **một** lần xác thực trên mỗi Channel, các lệnh quản trị chỉ được xét sau khi authentication thành công. Chính sách của ví dụ là đóng Channel khi client gửi sai trình tự hoặc token không hợp lệ. Đây là lựa chọn **fail closed**, không phải yêu cầu bắt buộc mọi protocol đều phải đóng socket khi auth thất bại.

```mermaid
stateDiagram-v2
    [*] --> TLS_PENDING: TCP connected
    TLS_PENDING --> WAIT_AUTH: TLS handshake success
    TLS_PENDING --> CLOSED: TLS failed/timeout
    WAIT_AUTH --> VERIFYING: Nhận AUTH hợp lệ
    WAIT_AUTH --> CLOSED: Lệnh khác / auth timeout
    VERIFYING --> AUTHENTICATED: Verify success + principal valid
    VERIFYING --> CLOSED: Verify failure / extra command / close
    AUTHENTICATED --> CLOSED: Hết hạn / lỗi / ngắt kết nối
    AUTHENTICATED --> AUTHENTICATED: Lệnh được xét quyền riêng
    CLOSED --> [*]
```

Bất biến quan trọng là **trước AUTHENTICATED, không có message nghiệp vụ nào được forward đến handler đặc quyền**. Kể cả client gửi `AUTH` và `ADMIN GET_METRICS` trong cùng một TCP packet, decoder có thể tạo ra hai frame liên tiếp; khi token đang được xác minh, frame thứ hai phải bị chặn.

### 5.1. Không chờ đồng bộ kết quả xác thực trên EventLoop

Sai:

```java
// SAI khi đang chạy trong channelRead0() trên EventLoop.
boolean ok = authService.verifyBlocking(token);
if (ok) {
    ctx.fireChannelRead(command);
}
```

Nếu xác thực gọi database, dịch vụ identity hoặc thuật toán hash tốn thời gian, EventLoop sẽ bị chặn. Thay bằng API async thật hoặc offload qua executor có giới hạn. Khi verifier hoàn tất, chuyển callback về `channel.eventLoop()` để cập nhật state an toàn.

Một `CompletionStage` trả về từ verifier **không đảm bảo callback chạy trên EventLoop**. Callback có thể chạy ở worker hoặc inline trên thread vừa hoàn tất future.

## 6. Ví dụ Netty: pipeline có TLS, decoder và authentication gate

Mã minh họa sử dụng **Netty 4.1** cùng **Java 17+** (do dùng `record`). Dịch vụ có thể dùng Java 21 nhưng bản thân Netty không yêu cầu virtual thread để triển khai logic này.

### 6.1. Principal và hợp đồng verifier

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.CompletionStage;

record VerifiedIdentity(
        String subjectId,
        Set<String> permissions,
        Instant expiresAt) {
    VerifiedIdentity {
        Objects.requireNonNull(subjectId);
        Objects.requireNonNull(permissions);
        Objects.requireNonNull(expiresAt);
        permissions = Set.copyOf(permissions);
    }
}

interface CredentialVerifier {
    // Verifier trả về principal chỉ sau khi credential được kiểm chứng.
    // Từ chối bằng exceptional completion hoặc trả về null.
    CompletionStage<VerifiedIdentity> verify(String opaqueCredential);
}
```

`VerifiedIdentity` là đối tượng bất biến, xuất phát từ **auth service đã tin cậy**, không được tạo dựa trên claim do client gửi mà chưa kiểm tra chữ ký/trạng thái. `permissions` biểu diễn quyền đã cấp cho principal tại thời điểm verification; một số hành động cần kiểm tra lại quyền động gần lúc thực thi.

### 6.2. Cấu hình pipeline cho mỗi Channel

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

import java.nio.charset.StandardCharsets;

final class SecureCommandInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext serverTls;
    private final CredentialVerifier verifier;

    SecureCommandInitializer(
            SslContext serverTls, CredentialVerifier verifier) {
        this.serverTls = serverTls;
        this.verifier = verifier;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        SslHandler tls = serverTls.newHandler(ch.alloc());
        tls.setHandshakeTimeoutMillis(10_000);

        // TLS giải mã trước khi protocol decoder xử lý plaintext.
        p.addLast("tls", tls);
        p.addLast("frame", new LineBasedFrameDecoder(4096));
        p.addLast("textIn", new StringDecoder(StandardCharsets.UTF_8));
        p.addLast("textOut", new StringEncoder(StandardCharsets.UTF_8));

        // Mỗi kết nối có một state machine Auth riêng.
        p.addLast("auth", new AuthenticationGate(verifier));

        // Chỉ message đi qua Auth gate mới đến handler này.
        p.addLast("privileged", new PrivilegedCommandHandler());
    }
}
```

`serverTls` được tạo sẵn với chứng chỉ/private key hợp lệ và tái sử dụng cho nhiều Channel; `SslHandler` và `AuthenticationGate` được tạo **riêng cho mỗi Channel**. Không tái sử dụng một handler chứa trạng thái auth giữa các kết nối.

**Thứ tự pipeline:** `SslHandler` → frame decoder → text decoder → authentication gate → privileged handler. `StringEncoder` xử lý outbound khi gate hoặc privileged handler trả phản hồi. Nếu dùng proxy kết thúc TLS, cần xác định rõ hop nào được bảo vệ, không được dựa vào giá trị `X-Forwarded-*` từ client chưa được tin cậy để tự nhận kết nối an toàn.

### 6.3. AuthenticationGate: chặn trước, xác minh async, rồi mới forward

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;
import io.netty.util.AttributeKey;

import java.time.Instant;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

final class AuthenticationGate extends SimpleChannelInboundHandler<String> {

    static final AttributeKey<VerifiedIdentity> IDENTITY =
            AttributeKey.valueOf("lesson.security.verifiedIdentity");

    private static final int MAX_TOKEN_CHARS = 2048;
    private static final long AUTH_TIMEOUT_SECONDS = 5;

    private enum Phase {
        WAIT_AUTH, VERIFYING, AUTHENTICATED, CLOSED
    }

    private final CredentialVerifier verifier;
    private Phase phase = Phase.WAIT_AUTH;
    private boolean tlsReady;
    private ScheduledFuture<?> authDeadline;

    AuthenticationGate(CredentialVerifier verifier) {
        this.verifier = verifier;
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object event)
            throws Exception {
        if (event instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent tlsEvent =
                    (SslHandshakeCompletionEvent) event;
            if (!tlsEvent.isSuccess()) {
                terminate(ctx);
                return;
            }
            tlsReady = true;
            authDeadline = ctx.channel().eventLoop().schedule(() -> {
                if (phase != Phase.AUTHENTICATED) {
                    terminate(ctx);
                }
            }, AUTH_TIMEOUT_SECONDS, TimeUnit.SECONDS);
        }
        ctx.fireUserEventTriggered(event);
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        Channel ch = ctx.channel();

        // Chỉ cho ứng dụng hoạt động sau TLS handshake thành công.
        if (!tlsReady || phase == Phase.CLOSED || !ch.isActive()) {
            terminate(ctx);
            return;
        }

        if (phase == Phase.AUTHENTICATED) {
            VerifiedIdentity identity = ch.attr(IDENTITY).get();

            // Principal đã hết hạn => không cho lệnh đi tiếp.
            if (identity == null
                    || !identity.expiresAt().isAfter(Instant.now())
                    || line.startsWith("AUTH ")) {
                terminate(ctx);
                return;
            }

            // Chỉ ở đây mới cho message nghiệp vụ qua auth gate.
            // String không phải ReferenceCounted: forward trực tiếp được.
            ctx.fireChannelRead(line);
            return;
        }

        // Không cho gửi lệnh song song trong lúc xác minh credential.
        if (phase != Phase.WAIT_AUTH || !line.startsWith("AUTH ")) {
            terminate(ctx);
            return;
        }

        String token = line.substring("AUTH ".length());
        if (token.isEmpty()
                || token.length() > MAX_TOKEN_CHARS
                || token.chars().anyMatch(Character::isWhitespace)) {
            terminate(ctx);
            return;
        }

        phase = Phase.VERIFYING;
        final CompletionStage<VerifiedIdentity> stage;
        try {
            stage = verifier.verify(token);
            if (stage == null) {
                terminate(ctx);
                return;
            }
        } catch (RuntimeException failure) {
            terminate(ctx);
            return;
        }

        stage.whenComplete((identity, error) -> {
            // Không giả định callback của CompletionStage ở EventLoop.
            try {
                ch.eventLoop().execute(() -> {
                    if (phase != Phase.VERIFYING || !ch.isActive()) {
                        return; // Đã timeout/đóng hoặc kết quả đến muộn.
                    }

                    if (error != null || identity == null
                            || !identity.expiresAt().isAfter(Instant.now())) {
                        terminate(ctx);
                        return;
                    }

                    ch.attr(IDENTITY).set(identity);
                    phase = Phase.AUTHENTICATED;
                    cancelDeadline();

                    ctx.writeAndFlush("OK AUTH\n").addListener(future -> {
                        if (!future.isSuccess()) {
                            terminate(ctx);
                        }
                    });
                });
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop ngừng nhận task; không thể kích hoạt phiên.
            }
        });
    }

    private void cancelDeadline() {
        if (authDeadline != null) {
            authDeadline.cancel(false);
            authDeadline = null;
        }
    }

    private void terminate(ChannelHandlerContext ctx) {
        phase = Phase.CLOSED;
        cancelDeadline();
        ctx.channel().attr(IDENTITY).set(null);
        ctx.close(); // Fail closed; không tiết lộ nguyên nhân xác thực.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        phase = Phase.CLOSED;
        cancelDeadline();
        ctx.channel().attr(IDENTITY).set(null);
        super.channelInactive(ctx);
    }
}
```

**Giải thích các quyết định quan trọng:**

1. Gate chỉ chấp nhận credential **sau khi nhận `SslHandshakeCompletionEvent` thành công**. TLS thất bại dẫn tới đóng kết nối. Timeout handshake của `SslHandler` và timeout ứng dụng (5 giây sau TLS thành công) là hai cơ chế riêng.
2. Khi nhận `AUTH` hợp lệ về cú pháp, gate chuyển `WAIT_AUTH → VERIFYING` **trước** khi bắt đầu xác minh. Mọi frame khác đến khi đang `VERIFYING` đều không được forward.
3. `verifier.verify(...)` phải là API bất đồng bộ hoặc đã offload công việc blocking sang worker phù hợp. Đừng đặt JDBC hoặc hash password nặng trực tiếp trong method `verify` nếu method được gọi từ EventLoop.
4. Callback `whenComplete(...)` có thể chạy ở một thread khác, nên trạng thái `phase` và Channel attribute chỉ được cập nhật sau khi dispatch về `ch.eventLoop()`.
5. Trước khi gắn principal, gate kiểm tra Channel vẫn active, phase vẫn `VERIFYING` và credential chưa hết hạn. Kết quả xác thực đến muộn sau timeout không thể mở lại phiên.
6. Gate đặt principal đã xác minh vào `Channel.attr(...)` cho các handler phía sau, không dùng biến `static currentUser`, `ThreadLocal` chưa được truyền đúng hoặc dữ liệu do client tự khai.
7. Chỉ trong pha `AUTHENTICATED`, gate mới gọi `ctx.fireChannelRead(line)`. Vì message ở đây là `String` nên không có vấn đề reference counting. Nếu forward `ByteBuf` hoặc WebSocket frame từ `SimpleChannelInboundHandler`, cần `retain()`/chuyển ownership đúng cách.
8. Khi xác thực sai, timeout hoặc TLS lỗi, kết nối được đóng và principal bị xóa. Ví dụ không trả lỗi chi tiết như “token không tồn tại” hay “tài khoản có quyền gì” để tránh tiết lộ thông tin.

> **Phạm vi ví dụ:** code tập trung vào authentication gate trong pipeline mặc định chạy trên Channel EventLoop. Nếu gắn handler vào `EventExecutorGroup` riêng hoặc trộn callback từ nhiều executor, phải xác định lại quy tắc cập nhật state. Với tình huống cần retry AUTH hay refresh token trên cùng kết nối, cần mở rộng state machine có kiểm soát, không chỉ thay một cờ boolean.

## 7. Authorization vẫn phải kiểm tra trên mỗi hành động

Xác thực thành công chỉ cho biết **ai đang dùng kết nối**. Cần phân quyền tiếp cho từng message. Dưới đây là handler chỉ cho phép lệnh quản trị minh họa `ADMIN GET_METRICS` khi principal có quyền `metrics:read`. Handler không bao giờ nhận message chưa qua gate trong pipeline bình thường, nhưng vẫn kiểm tra principal để phòng sai cấu hình hoặc có đường gọi khác.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.time.Instant;

final class PrivilegedCommandHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String command) {
        VerifiedIdentity identity =
                ctx.channel().attr(AuthenticationGate.IDENTITY).get();

        // Defense in depth: handler không tin message đã qua gate.
        if (identity == null
                || !identity.expiresAt().isAfter(Instant.now())) {
            ctx.close();
            return;
        }

        if ("ADMIN GET_METRICS".equals(command)) {
            if (!identity.permissions().contains("metrics:read")) {
                ctx.writeAndFlush("ERR FORBIDDEN\n");
                return;
            }

            // Chỉ gọi tác vụ đọc nhẹ đã được cấp quyền.
            // Nếu tác vụ này phải chờ DB/SDK, offload khỏi EventLoop.
            ctx.writeAndFlush("OK METRICS_READY\n");
            return;
        }

        ctx.writeAndFlush("ERR UNKNOWN_COMMAND\n");
    }
}
```

Đoạn này chứng minh **vị trí kiểm tra quyền**, không phải endpoint số liệu thật. Khi dữ liệu phụ thuộc tenant, project hoặc một resource cụ thể, điều kiện `permissions.contains("metrics:read")` vẫn chưa đủ. Một policy đầy đủ cần có dạng:

```text
allow(principal, action, resource, tenant, context, time)
```

Trong đó:

- `principal`: danh tính đã xác minh, không lấy từ payload chưa đáng tin.
- `action`: thao tác cụ thể như đọc số liệu, sửa cấu hình, xuất báo cáo.
- `resource`: đối tượng thực đang bị truy cập.
- `tenant`: ranh giới tổ chức/tài khoản cần giữ cách ly.
- `context`: điều kiện bổ sung như trạng thái tài nguyên, loại client hoặc yêu cầu xác thực mạnh hơn.
- `time`: thời hạn principal, policy phiên và trạng thái thu hồi.

**Kiểm tra quyền ngay trước điểm thực thi đặc quyền.** Không chuyển một lệnh sang worker rồi cho worker làm việc trước khi authorization hoàn tất. Nếu authorization cần gọi dịch vụ bên ngoài, nó cũng phải là thao tác async/bounded, kèm request ID và kiểm tra lại trạng thái khi kết quả quay về.

### 7.1. Tránh lỗ hổng TOCTOU

TOCTOU (time-of-check to time-of-use) xảy ra khi quyền/tài nguyên thay đổi giữa lúc kiểm tra và lúc thực hiện. Ví dụ: kiểm tra tenant A có quyền sửa cấu hình, rồi vài giây sau task worker dùng quyền cũ để sửa cấu hình của tenant B. Các tác vụ có side effect cần đối chiếu resource và principal ở bước thực hiện, cân nhắc kiểm tra phiên bản bản ghi/transaction hoặc policy engine gần nguồn dữ liệu.

Nếu ứng dụng cần lập tức thu hồi quyền, một danh sách quyền được cache lúc AUTH sẽ không tự cập nhật. Có thể dùng token ngắn hạn, session revocation, version/epoch của quyền hoặc authorization service kiểm tra tại mỗi thao tác nhạy cảm.

## 8. Xác thực bất đồng bộ và bảo vệ EventLoop

Auth service có thể làm việc nặng: truy vấn database, gọi identity provider, kiểm tra credential, xử lý xác minh chữ ký hoặc rate limiter. Không được để các tác vụ này block EventLoop.

### 8.1. Tạo verifier từ worker pool có giới hạn

Ví dụ sau mô tả một bộ adapter cho **dịch vụ xác minh đồng bộ đã tồn tại**, được chạy trong executor có queue hữu hạn. Nội dung kiểm tra credential thật phải được thực hiện bởi hệ thống tin cậy; code này chỉ minh họa cách offload.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

interface BlockingCredentialService {
    VerifiedIdentity verifyBlocking(String token) throws Exception;
}

final class WorkerCredentialVerifier implements CredentialVerifier {
    private final BlockingCredentialService backend;
    private final ThreadPoolExecutor executor;

    WorkerCredentialVerifier(BlockingCredentialService backend) {
        this.backend = backend;
        this.executor = new ThreadPoolExecutor(
                4, 4, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(64),
                new ThreadPoolExecutor.AbortPolicy());
    }

    @Override
    public CompletionStage<VerifiedIdentity> verify(String credential) {
        CompletableFuture<VerifiedIdentity> promise =
                new CompletableFuture<>();

        try {
            executor.execute(() -> {
                try {
                    promise.complete(backend.verifyBlocking(credential));
                } catch (Exception failure) {
                    promise.completeExceptionally(failure);
                }
            });
        } catch (java.util.concurrent.RejectedExecutionException busy) {
            promise.completeExceptionally(busy);
        }
        return promise;
    }

    // Shutdown executor tại lifecycle của toàn service, không ở Channel.
}
```

**Tại sao dùng `AbortPolicy`?** Khi queue đầy, task bị từ chối và gate đóng kết nối, giữ hệ thống trong giới hạn. Nếu dùng `CallerRunsPolicy`, công việc xác minh blocking có thể bất ngờ chạy **ngay trên EventLoop**, phá vỡ mục tiêu offload.

Cần kết hợp giới hạn số request AUTH trên một IP/principal, timeout của backend, cơ chế chống brute-force và quota tổng. Không tạo hàng nghìn worker thread hoặc `CompletableFuture.supplyAsync(...)` với executor mặc định rồi hy vọng downstream tự chịu được.

### 8.2. Timeout không tự hủy công việc backend

Timer trong gate đóng Channel khi chưa xác thực sau 5 giây, nhưng một truy vấn xác minh đang chạy có thể vẫn chưa dừng. Backend phải có timeout ở driver/HTTP client; nếu hỗ trợ cancellation, có thể nối lifecycle request với task theo cơ chế an toàn. Đóng socket không tự khiến một truy vấn database đã gửi bị rollback hoặc kết thúc ngay.

### 8.3. Bảo mật khi trả kết quả AuthN

Không dùng kết quả `boolean true` để tiếp tục lấy tên và quyền từ client. Verifier nên trả về **principal do server xác định** cùng quyền hoặc thông tin đủ để kiểm tra quyền. Khi lỗi, giữ kết quả generic; không đưa stack trace, token, secret hoặc lý do chi tiết vào response cho client.

## 9. Chặn truy cập trước xác thực: các trường hợp race phổ biến

### 9.1. Client gửi nhiều frame cùng lúc

```text
TCP receive:
AUTH token-1\nADMIN GET_METRICS\n
              │
              ▼
LineBasedFrameDecoder tạo 2 String message
              │
              ├── AUTH → phase = VERIFYING; bắt đầu async verify
              │
              └── ADMIN ... → phase != WAIT_AUTH → đóng Channel
```

Không có chuyện handler lệnh đặc quyền được chạy “vì token có vẻ hợp lệ” trước khi verifier hoàn tất. Cờ `VERIFYING` được đặt trước callback async, do đó không tồn tại cửa sổ xử lý message thường trong thời gian kiểm tra credential.

### 9.2. Hai lần AUTH đồng thời

Nếu client gửi `AUTH A` rồi `AUTH B` khi lần A còn chờ, ví dụ chọn đóng kết nối. Với protocol cho phép reauthenticate, cần quy tắc **phiên/generation**: request auth thứ hai làm vô hiệu kết quả auth thứ nhất; mọi callback cũ phải kiểm tra generation trước khi cập nhật principal.

### 9.3. Kết quả đến sau khi Channel đóng

Một `CompletionStage` hoàn tất muộn không được tự động `channel.attr(...).set(...)` hoặc gửi `OK AUTH`. Callback phải được schedule về EventLoop, kiểm tra `isActive()` cùng pha `VERIFYING`, rồi mới cập nhật. `channelInactive()` phải dọn principal và timer.

### 9.4. Reconnection và phiên mới

Không giữ biến `static VerifiedIdentity currentIdentity` dùng chung giữa các Channel. Kết nối mới phải có state mới và trải qua xác thực đúng policy; danh tính của Channel cũ không được “kế thừa” chỉ vì cùng IP hoặc thiết bị tự khai cùng ID.

## 10. Bảo vệ trạng thái đăng nhập và phiên lâu dài

Xác thực tại đầu kết nối là bước cần thiết, nhưng phiên TCP/WebSocket có thể sống hàng giờ. Khi đó phải quy định:

- **Expiration:** trước khi phát lệnh đặc quyền, kiểm tra credential/session còn hạn; ví dụ gate kiểm tra `expiresAt` mỗi message.
- **Revocation:** nếu quyền/session bị thu hồi trước hạn, cần cơ chế cập nhật hoặc kiểm tra lại cho hành động nhạy cảm.
- **Session binding:** đảm bảo danh tính đã gắn với đúng Channel/stream và không bị ghi đè bởi thông điệp không đáng tin.
- **Reauthentication:** nếu protocol cho phép refresh, có trạng thái riêng và không để message nhạy cảm vượt qua lúc đang chuyển phiên.
- **Logout:** xóa principal và ngăn lệnh tiếp theo; nếu cần, thực hiện đóng có kiểm soát ở tầng giao thức.
- **Privilege change:** mọi cache quyền phải có thời hạn/phiên bản phù hợp; không dựa vào quyền cũ vô hạn.

Thông tin người dùng trong `Channel.attr(...)` là state **cục bộ của Channel**, không phải nguồn tin cậy vĩnh viễn. Với tác vụ nghiệp vụ kéo dài, nên tạo `RequestContext` bất biến chứa principal đã xác minh, request ID và deadline, đồng thời kiểm tra lại session/version tại thời điểm commit nếu thao tác có rủi ro.

## 11. Tương tác với ByteBuf, decoder và giao thức khác

### 11.1. Đừng dùng dữ liệu đã auto-release

Nếu authentication gate nhận `ByteBuf` hoặc `WebSocketFrame` thay vì `String`, `SimpleChannelInboundHandler<T>` có thể tự động release inbound message sau `channelRead0(...)`. Nếu cần forward hoặc offload, phải chuyển ownership đúng cách.

Sai:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    asyncVerify(input);
    // input có thể bị release ngay sau khi channelRead0 kết thúc.
}
```

Một cách an toàn khi credential nhỏ là copy thành byte[]/DTO **sau khi giới hạn kích thước**:

```java
byte[] tokenBytes = new byte[input.readableBytes()];
input.getBytes(input.readerIndex(), tokenBytes);
// Chuyển dữ liệu đã copy cho task xử lý, không giữ input.
```

Nếu cần giữ buffer cho callback, dùng `retain()`/`retainedDuplicate()` và release đúng một lần trong mọi nhánh (success, timeout, reject, error). Không log credential và cân nhắc thời gian lưu dữ liệu nhạy cảm trong bộ nhớ. Với String chứa token, Java không bảo đảm có thể xóa nội dung ngay khỏi heap; giảm retention và không tạo bản sao không cần thiết.

### 11.2. Giới hạn kích thước và cách parse

`LineBasedFrameDecoder(4096)` giới hạn frame ở tầng decoder; gate thêm giới hạn số ký tự của credential. Hai giới hạn phục vụ mục đích khác nhau:

- Giới hạn frame ngăn message quá dài làm tiêu tốn memory trước khi nhận dạng.
- Giới hạn token/challenge ngăn credential lớn bất thường hoặc request pre-auth phức tạp.
- Chỉ hỗ trợ cú pháp AUTH chính xác; không cho phép dấu xuống dòng, khoảng trắng thừa hoặc nhiều trường bất ngờ làm bypass parser.
- Nếu protocol là binary, phải kiểm tra length field, phiên bản message, loại command và byte order, tránh dùng parser khác nhau giữa auth gate và business handler.

Nên dùng **một bộ giải mã/chuẩn hóa thống nhất** cho cả gate và handler nghiệp vụ. Nếu gate hiểu lệnh theo regex khác với business handler, client có thể lợi dụng sự khác biệt để đưa lệnh đặc quyền qua đường parser không dự kiến.

### 11.3. WebSocket

Trong WebSocket, HTTP Upgrade được xử lý trước khi có WebSocket frames. Việc kết nối WSS thành công không tự xác thực người dùng. Cần xác thực ở thời điểm handshake HTTP (nếu phù hợp) hoặc qua một protocol message WebSocket riêng **trước** khi cho phép frame chứa thao tác có đặc quyền.

Với browser, không nên giả định mọi client có thể tùy ý đặt `Authorization` header cho WebSocket constructor. Cookie/session hoặc cơ chế token phù hợp cần được thiết kế với SameSite, Origin/CSRF và nguy cơ token lộ trong URL/log. **Origin không phải bằng chứng danh tính**. Khi gate quản lý message data, không làm hỏng Ping/Pong/Close và heartbeat của WebSocket; các control frame thường phải được xử lý theo giao thức ngay cả khi nghiệp vụ đang chờ xác thực.

### 11.4. HTTP/1.1 và HTTP/2

HTTP có thể cho nhiều request trên một kết nối; không thể luôn coi “Channel đã xác thực” là mọi request thuộc cùng principal. Với HTTP/1.1 keep-alive, proxy hoặc HTTP/2 multiplexing, mỗi request/stream có thể mang credential hoặc security context khác nhau.

- Kiểm tra auth/authz **cho từng HTTP request**, hoặc có session binding được thiết kế rõ.
- Với HTTP/2, giữ identity và authorization state theo **stream** khi giao thức cho phép nhiều principal, không gắn một người dùng duy nhất vào parent Channel theo mặc định.
- Không cho HTTP/2 stream chưa xác thực truy cập handler đặc quyền chỉ vì một stream khác đã đăng nhập.
- Việc flow control và backpressure của HTTP/2 cần quản lý ở cấp stream lẫn connection.

### 11.5. UDP

UDP không có connection lifecycle tương đương TCP `SocketChannel`. Không gắn danh tính vĩnh viễn vào một `DatagramChannel` chỉ vì đã nhận một datagram AUTH. Protocol UDP cần cơ chế xác thực **theo datagram hoặc session ứng dụng được định danh/kiểm chứng**, xử lý giả mạo địa chỉ nguồn, nonce/sequence và chống replay. Khi offload datagram, nhớ giữ `sender()` và vòng đời `ByteBuf` đúng.

## 12. Backpressure và giới hạn tài nguyên trước xác thực

Khách chưa xác thực là nhóm đặc biệt cần giới hạn tài nguyên, vì không thể tin rằng chúng sẽ cư xử đúng.

| Nguồn áp lực | Nguy cơ | Kiểm soát |
|---|---|---|
| Nhiều TCP/TLS connection mới | Cạn Channel, bộ nhớ, TLS handshake | Connection limit, handshake timeout, giới hạn theo nguồn khi phù hợp |
| Credential rất dài | Chiếm memory/CPU trong decoder/verifier | Max frame length, max credential size |
| Nhiều yêu cầu AUTH song song | Auth service bị quá tải | Một auth attempt tại một thời điểm/Channel, global bounded concurrency |
| Password/token thử liên tiếp | Brute-force, credential stuffing | Rate limit theo nhiều chiều, giám sát, chính sách lockout phù hợp |
| Verifier blocking trên EventLoop | Chậm cả các Channel cùng EventLoop | Worker pool có queue hữu hạn hoặc async API |
| Kết quả AUTH treo lâu | Kết nối giữ tài nguyên không hạn | Auth deadline, backend timeout, đóng Channel |
| Client nhận rất chậm | Outbound queue tăng dù chỉ trả lỗi | Giới hạn write queue, `isWritable`, timeout, fail closed |
| Hàng đợi business vô hạn | Memory tăng dù đã xác thực | Per-user/per-Channel quota và bounded queue |

**`WriteBufferWaterMark` chỉ phát tín hiệu writability**, không tự chặn mọi `write`. Đừng gửi hàng nghìn error response khi Channel đã unwritable; một chiến lược đơn giản cho lỗi xác thực là đóng kết nối ngay và ghi metric tổng hợp, không tạo response dài chứa nội dung nhạy cảm.

Với worker pool, không dùng `CallerRunsPolicy` cho việc xác minh blocking trên EventLoop; khi quá tải nên từ chối sớm. Nếu cần đợi ở admission, hãy đợi ngoài EventLoop và có giới hạn rõ ràng, không dùng `Thread.sleep()` hoặc `Future.get()` trong handler.

## 13. Kiểm thử bằng EmbeddedChannel: chứng minh gate không bị vượt qua

`EmbeddedChannel` giúp kiểm tra luồng qua handler mà không cần socket thật. Với authentication gate đang chờ TLS event, unit test có thể **bơm `SslHandshakeCompletionEvent.SUCCESS` để mô phỏng bước TLS đã hoàn tất**. Đây chỉ xác minh state machine; kiểm thử TLS thật vẫn cần client/server và chứng chỉ.

### 13.1. Test hành vi: trước AUTH không có lệnh đặc quyền

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.*;

CompletableFuture<VerifiedIdentity> pending = new CompletableFuture<>();

EmbeddedChannel ch = new EmbeddedChannel(
        new AuthenticationGate(token -> pending),
        new PrivilegedCommandHandler());

try {
    ch.pipeline().fireUserEventTriggered(
            SslHandshakeCompletionEvent.SUCCESS);

    // Một client chưa gửi AUTH đòi chạy lệnh có đặc quyền.
    ch.writeInbound("ADMIN GET_METRICS");

    assertFalse(ch.isActive());     // Gate đóng kết nối.
    assertNull(ch.readOutbound());  // Business không được tạo response.
} finally {
    ch.finishAndReleaseAll();
}
```

Ở test này không có `StringEncoder` vì kỳ vọng **không có outbound response nào**. Nếu thay đổi gate để gửi lỗi trước khi đóng, test cần quan sát response lỗi và vẫn chứng minh handler nghiệp vụ không chạy. Tốt nhất bổ sung một test probe/count trong handler đích để đếm số lần hành động thực sự được gọi.

### 13.2. Test AUTH bất đồng bộ: chỉ mở gate sau verifier

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Set;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.*;

CompletableFuture<VerifiedIdentity> pending = new CompletableFuture<>();

EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        new AuthenticationGate(token -> pending),
        new PrivilegedCommandHandler());

try {
    ch.pipeline().fireUserEventTriggered(
            SslHandshakeCompletionEvent.SUCCESS);

    ch.writeInbound("AUTH good-token");
    assertNull(ch.readOutbound());   // Vẫn đang VERIFYING.

    pending.complete(new VerifiedIdentity(
            "operator-1",
            Set.of("metrics:read"),
            Instant.now().plusSeconds(60)));
    ch.runPendingTasks();

    ByteBuf ack = ch.readOutbound();
    assertNotNull(ack);
    try {
        assertEquals("OK AUTH\n",
                ack.toString(StandardCharsets.UTF_8));
    } finally {
        ack.release();
    }

    ch.writeInbound("ADMIN GET_METRICS");
    ByteBuf result = ch.readOutbound();
    assertNotNull(result);
    try {
        assertEquals("OK METRICS_READY\n",
                result.toString(StandardCharsets.UTF_8));
    } finally {
        result.release();
    }
} finally {
    ch.finishAndReleaseAll();
}
```

Test này thể hiện ba điều: credential phải được verifier hoàn tất trước khi có `OK AUTH`, lệnh đặc quyền chỉ có response sau khi đã có principal, và message outbound đi qua `StringEncoder`. `readOutbound()` chuyển quyền sở hữu `ByteBuf` cho test, nên phải `release()`.

### 13.3. Test AUTH và lệnh đặc quyền cùng một đợt inbound

Giả lập:

```java
ch.pipeline().fireUserEventTriggered(
        SslHandshakeCompletionEvent.SUCCESS);
ch.writeInbound("AUTH good-token");
ch.writeInbound("ADMIN GET_METRICS"); // Trong lúc VERIFYING.
assertFalse(ch.isActive());
```

Ngay cả khi `pending` sau đó hoàn tất thành công, callback phải bỏ kết quả; không được gắn principal hoặc kích hoạt handler đặc quyền. Test này đặc biệt quan trọng vì TCP có thể dồn nhiều frame vào một lần đọc, còn `LineBasedFrameDecoder` có thể emit nhiều message liên tiếp.

### 13.4. Ma trận kiểm thử tối thiểu

| Ca thử | Kết quả mong đợi |
|---|---|
| Gửi lệnh đặc quyền trước `AUTH` | Gate chặn/đóng; không gọi service đặc quyền |
| `AUTH` hợp lệ, verifier chưa hoàn tất | Không có privileged execution và không có auth success sớm |
| Credential không hợp lệ hoặc verifier thất bại | Đóng/fail closed; principal không được gắn |
| Token hết hạn ngay khi verifier trả về | Từ chối xác thực |
| Principal hết hạn khi lệnh đến | Không forward lệnh đặc quyền |
| `AUTH` lặp khi đang `VERIFYING` | Từ chối theo policy; không race giữa hai callback |
| Client đóng khi verifier còn chạy | Late completion không làm sống lại phiên |
| Timeout auth | Channel đóng, timer cleanup, lệnh sau timeout bị chặn |
| Permission thiếu `metrics:read` | Trả forbidden; privileged action không thực thi |
| Quyền có nhưng sai tenant/resource | Bị từ chối bởi authorization policy ở resource |
| Token hợp lệ nhưng TLS handshake lỗi | Không vào auth phase; không dispatch business |
| Credential quá kích thước hoặc frame sai | Decoder/gate từ chối trước tác vụ auth tốn tài nguyên |
| Tấn công nhiều kết nối song song | Giới hạn resource và worker không làm nghẽn EventLoop |
| ByteBuf/frame được giữ bất đồng bộ | Retain/release hoặc copy đúng, không leak |
| WebSocket Ping/Pong/Close khi chưa Auth | Control frame vẫn được xử lý theo hợp đồng giao thức |
| HTTP/2 nhiều stream với credential khác nhau | Identity không bị rò giữa streams |

Đối với kiểm thử tích hợp, chạy client và server TCP/TLS thật, kiểm tra chứng chỉ, thứ tự handshake, timeout, tốc độ client chậm và connection close. Unit test bằng synthetic TLS event **không chứng minh** đã cấu hình certificate/trust đúng trong production.

## 14. Quan sát và audit quyết định bảo mật

Một hệ thống xác thực tốt phải có đủ bằng chứng để phát hiện hành vi bất thường, nhưng tránh tiết lộ thông tin nhạy cảm.

Các metric/audit hữu ích:

- `auth_attempt_total`, `auth_success_total`, `auth_failure_total`: số lần thử và kết quả xác thực.
- `auth_latency_ms`: thời gian verifier và thời gian chờ backend.
- `auth_timeout_total`, `auth_backend_rejected_total`: quá hạn hoặc quá tải.
- `preauth_command_rejected_total`: số lệnh bị chặn trước AUTH.
- `authorization_denied_total` theo action/resource category: phân biệt thiếu quyền, sai tenant và hết hạn phiên.
- `late_auth_result_dropped_total`: callback đến sau khi Channel đóng/timeout.
- `tls_handshake_failure_total`: lỗi TLS xảy ra trước AuthN.
- `channel_unwritable_ms` và queue depth: khả năng phục vụ response khi bị backpressure.
- `privileged_action_total`: số lần hành động đặc quyền thực sự đã thi hành, có request ID để đối chiếu audit.

Audit record thường gồm timestamp, correlation ID, principal đã kiểm chứng (nếu có), action, resource ID, tenant ID, allow/deny, kết quả thực thi, policy version và outcome. Khi chưa có principal, ghi trạng thái **unauthenticated** thay vì ghi tên do client tự khai. Không log token, password, session cookie, private key hoặc toàn bộ payload nghiệp vụ nhạy cảm.

## 15. Các lỗi triển khai phổ biến

| Lỗi | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
| Đặt business handler trước authentication gate | Lệnh đặc quyền có thể chạy trước kiểm tra danh tính | Đặt gate trước mọi handler nhận lệnh đặc quyền |
| Chỉ xác thực khi TCP connect | TCP chưa xác định danh tính ứng dụng | TLS/mTLS và AuthN phù hợp với protocol |
| Xem mTLS là tự có quyền admin | Chứng chỉ hợp lệ chưa chứng minh được quyền trên tài nguyên | Ánh xạ principal và kiểm tra AuthZ riêng |
| Gửi lệnh cho business trong lúc verifier đang chạy | Race khiến thao tác chạy trước `AUTH` | State `VERIFYING`, không forward bất kỳ business message |
| Gọi verifier blocking ngay trong EventLoop | Làm chậm nhiều Channel | Async verifier hoặc bounded worker |
| Dùng một biến static cho principal của mọi kết nối | Rò identity giữa client | State theo Channel/stream/request |
| Kiểm tra role một lần cho phiên vô hạn | Quyền hết hạn/thu hồi vẫn được dùng | Kiểm tra mỗi thao tác nhạy cảm, expiration/revocation |
| Tin dữ liệu `role=admin` trong request | Client tự nâng quyền | Chỉ tin claims từ verifier và server-side policy |
| AuthN success nhưng thiếu resource-level AuthZ | Cross-tenant access, IDOR | Kiểm tra action + resource + tenant |
| Log nguyên credential hoặc lỗi chi tiết | Rò secret, lộ thông tin tài khoản | Sanitized structured audit/metrics |
| Đặt timeout nhưng không dọn state | Kết quả auth đến muộn vẫn gắn principal | Kiểm tra phase/lifecycle trong EventLoop |
| Chuyển `ByteBuf` sang async không `retain()` | Use-after-release, leak | Copy DTO hoặc retain/release đúng |
| Chặn EventLoop bằng `Future.get()` | Deadlock/latency, gián đoạn TLS heartbeat | Completion callback |
| Queue AUTH/biz vô hạn | DoS, memory pressure | Bounded admission, timeout, rate limit |
| Gắn identity cho parent HTTP/2 Channel mặc định | Cross-stream identity leakage | Identity theo request/stream nếu cần |
| Dùng kết quả write future làm bằng chứng tác vụ thành công | Đánh đồng ghi socket với commit nghiệp vụ | Audit ở điểm commit, idempotency/ACK nghiệp vụ |

## 16. Bài tập thực hành: bảo vệ protocol điều khiển thiết bị

**Tình huống:** một server Netty nhận kết nối TCP/TLS từ thiết bị giám sát và ứng dụng quản trị. Các lệnh đọc trạng thái có quyền thấp, trong khi các lệnh `ADMIN EXPORT_REPORT` và `ADMIN UPDATE_CONFIG` có thể truy cập dữ liệu nhạy cảm hoặc thay đổi cấu hình. Auth service gọi database bất đồng bộ và đôi lúc mất 300 ms. Client có thể gửi nhiều frame trong cùng một lần TCP read, rớt mạng trong lúc xác thực hoặc dùng credential đã hết hạn.

Hãy thiết kế:

1. Pipeline inbound/outbound gồm `SslHandler`, decoder giới hạn kích thước, authentication gate, authorization handler và service nghiệp vụ. Chỉ rõ vị trí kiểm tra TLS/AuthN/AuthZ.
2. State machine cho từng Channel: chưa xác thực, đang xác minh, đã xác thực, đóng; chỉ ra các transition và hành vi đối với lệnh đến sớm.
3. Hợp đồng `CredentialVerifier` async/worker có queue hữu hạn, timeout và xử lý backend rejection mà không chặn EventLoop.
4. Chính sách gắn principal vào Channel/request, giữ đúng tenant và kiểm tra quyền trước `EXPORT_REPORT`/`UPDATE_CONFIG`.
5. Cách kiểm tra credential expiration/revocation khi phiên kéo dài và side effect chạy chậm, tránh TOCTOU.
6. Cách chuyển `ByteBuf` chứa credential tới task ngoài EventLoop mà không dùng buffer đã release; nêu ưu/nhược điểm copy và retain.
7. Bài test `EmbeddedChannel` chứng minh lệnh đặc quyền gửi ngay sau `AUTH` trong cùng đợt inbound không thể vượt gate khi verifier chưa trả kết quả.
8. Các ca test TLS fail, token hết hạn, client disconnect, quá tải auth service, HTTP/2/WebSocket adaptation và cross-tenant deny.
9. Dashboard với auth failures, pre-auth rejects, permission denies, late completions và privileged actions thực sự thành công; không ghi raw credential.

**Tiêu chí đạt:** không có thao tác đặc quyền nào chạy nếu chưa có danh tính đã kiểm chứng **và** authorization cho hành động/tài nguyên tương ứng; các callback không làm sống lại Channel đã đóng; không chặn EventLoop; không tạo queue vô hạn; mọi `ByteBuf` được quản lý đúng quyền sở hữu.

## 17. Ghi nhớ

- **TLS bảo vệ đường truyền, Authentication xác minh danh tính, Authorization quyết định quyền trên từng thao tác.** Cần cả ba lớp khi threat model yêu cầu.
- Đặt **AuthenticationGate trước privileged handler** và mặc định **deny** trong các trạng thái chưa xác thực/đang xác minh/hết hạn.
- Khi xác minh bất đồng bộ, **không forward lệnh trước khi callback thành công**; cập nhật state trên đúng Channel EventLoop.
- Chỉ dùng **principal do verifier tin cậy tạo ra**; kiểm tra expiration và policy ở thời điểm hành động.
- Không để một kết nối hay một HTTP/2 stream mượn danh tính của kết nối/stream khác.
- Giới hạn frame, số lần thử, thời gian xác thực, số task và outbound queue để chống DoS.
- Với `ByteBuf`, hiểu auto-release; copy hoặc `retain()/release()` khi đưa dữ liệu qua ranh giới async.
- Kiểm thử **negative path trước auth**, kết quả đến muộn, race, quyền theo tenant và TLS thật; đừng chỉ kiểm tra ca đăng nhập thành công.

### Tài liệu tham khảo

- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 6455 — WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
- [Netty 4.1 — ChannelPipeline](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html)
- [Netty 4.1 — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html)
- [Netty 4.1 — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
