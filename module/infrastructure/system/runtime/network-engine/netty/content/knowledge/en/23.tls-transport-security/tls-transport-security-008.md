# Handshake timeout, thông báo lỗi và đóng kết nối TLS trong Netty

## 1. Bài toán: TCP kết nối được nhưng TLS chưa an toàn

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, chúng ta xây dựng client/server mạng bất đồng bộ bằng Netty, sử dụng `EventLoop`, `Channel`, `ChannelPipeline` và codec cho TCP, HTTP hoặc WebSocket. Khi bổ sung TLS, `SslHandler` xử lý bắt tay, mã hóa và giải mã dữ liệu ở lớp truyền tải. Một kết nối TCP vừa được thiết lập **chưa đồng nghĩa** với việc kết nối TLS đã hoàn tất, đã xác thực đúng peer hoặc sẵn sàng nhận dữ liệu nghiệp vụ.

Hãy tưởng tượng server Netty đang phục vụ dịch vụ WSS. Một client gửi `ClientHello` rồi ngừng trao đổi; nếu server không giới hạn thời gian bắt tay, tài nguyên kết nối có thể bị chiếm lâu. Một client khác gửi certificate không hợp lệ, server cần từ chối nhanh và ghi nhận lỗi có kiểm soát. Khi kết thúc một phiên hợp lệ, server còn phải cân nhắc việc gửi thông báo TLS `close_notify`, chờ phản hồi trong giới hạn và đóng socket để không giữ tài nguyên vô hạn.

Bài học này tập trung vào **ba trách nhiệm vận hành liên quan chặt chẽ**:

1. Đặt và hiểu hạn hoàn tất TLS handshake trong Netty.
2. Nhận diện, phân loại và quan sát lỗi handshake, lỗi I/O, lỗi xác thực chứng chỉ.
3. Đóng kết nối đúng tầng giao thức, quản lý `close_notify`, timeout đóng và dọn tài nguyên của `Channel`.

Sau bài học, bạn có thể cấu hình `SslHandler`, viết handler nhận sự kiện TLS, phân biệt các loại timeout và xây dựng quy trình đóng phù hợp cho cả TLS trên TCP lẫn HTTPS/WSS.

## 2. Vòng đời một Channel có TLS

Với TLS trực tiếp trên TCP (không phải giao thức nâng cấp kiểu STARTTLS), pipeline thường được bố trí:

```text
SocketChannel
  └─ SslHandler                ← TLS record, handshake, encrypt/decrypt
       └─ TlsLifecycleHandler ← Giám sát handshake/close/error
            └─ HTTP codec / TCP frame decoder
                 └─ Business handlers
```

Đối với WSS, phải hoàn tất **TCP connect → TLS handshake → HTTP Upgrade → WebSocket hoạt động**. Mỗi bước có thể thất bại và có giới hạn thời gian riêng.

```mermaid
stateDiagram-v2
    [*] --> TCP_CONNECTED: TCP connect thành công
    TCP_CONNECTED --> TLS_HANDSHAKING: SslHandler bắt đầu handshake
    TLS_HANDSHAKING --> TLS_READY: Handshake thành công
    TLS_HANDSHAKING --> FAILED: Timeout / TLS alert / xác thực thất bại / EOF
    TLS_READY --> APPLICATION_ACTIVE: HTTP Upgrade hoặc protocol init hoàn tất
    TLS_READY --> CLOSING: Đóng theo ứng dụng
    APPLICATION_ACTIVE --> CLOSING: Đóng theo ứng dụng
    APPLICATION_ACTIVE --> FAILED: I/O error / lỗi giải mã
    CLOSING --> CLOSED: close_notify / deadline / socket đóng
    FAILED --> CLOSED: Dọn tài nguyên
    CLOSED --> [*]
```

Một số tín hiệu cần phân biệt:

| Tín hiệu | Cho biết điều gì? | Không bảo đảm điều gì? |
| --- | --- | --- |
| `channelActive()` | TCP channel đã hoạt động | TLS đã bắt tay, certificate đã hợp lệ |
| `SslHandshakeCompletionEvent.SUCCESS` | TLS handshake đã hoàn tất theo TLS engine | HTTP Upgrade hoặc đăng nhập nghiệp vụ đã hoàn tất |
| `SslHandler.handshakeFuture()` thành công | Có thể coi TLS handshake đã thành công | Peer còn sống mãi về sau |
| `SslHandler.sslCloseFuture()` | Trạng thái đóng chiều TLS inbound theo quan sát của handler | HTTP/WebSocket close handshake đã diễn ra đầy đủ |
| `channelInactive()` | Channel không còn hoạt động | Peer đã gửi `close_notify` đúng quy trình |
| `ChannelFuture` của `writeAndFlush()` thành công | Netty đã hoàn tất thao tác ghi liên quan theo outbound pipeline | Ứng dụng ở phía bên kia đã đọc và xử lý dữ liệu |

**Nguyên tắc:** chỉ bắt đầu hoạt động yêu cầu TLS đã xác thực sau khi nhận thành công của handshake. Với WSS, còn phải chờ sự kiện hoàn tất WebSocket upgrade mới được gửi WebSocket frame nghiệp vụ.

## 3. Handshake timeout là gì?

TLS handshake là quá trình trao đổi thông điệp và thực hiện mật mã để hai peer thỏa thuận phiên bản TLS, bộ thuật toán, xác thực chứng chỉ và tạo khóa phiên. Đó là quá trình **bất đồng bộ**: Netty nhận byte từ socket, `SslHandler` giải mã TLS record và tiếp tục handshake khi có đủ dữ liệu.

**Handshake timeout** giới hạn khoảng thời gian mà `SslHandler` cho phép quá trình bắt tay tiếp diễn. Nó bảo vệ hệ thống trước các peer bị treo, mạng lỗi hoặc kết nối cố tình giữ ở trạng thái bắt tay quá lâu.

Trường hợp điển hình:

- Client kết nối TCP rồi không gửi `ClientHello`.
- Server hoặc proxy trả lời quá chậm, không gửi đủ dữ liệu để hoàn tất handshake.
- Peer ngắt giữa chừng hoặc thiết bị trung gian bỏ kết nối.
- Xác thực client certificate trong mTLS kéo dài do tải lớn hay cấu hình thực thi không phù hợp.
- `EventLoop` bị chặn khiến việc xử lý handshake hoặc timer trễ.

`SslHandler` cung cấp API:

```java
sslHandler.setHandshakeTimeoutMillis(8_000);
// Tương đương về ý nghĩa cấu hình:
// sslHandler.setHandshakeTimeout(8, TimeUnit.SECONDS);
```

Trong ví dụ, 8 giây là **giá trị minh họa**, không phải yêu cầu của TLS hay cấu hình tối ưu cho mọi mạng. Timeout thực tế phụ thuộc độ trễ mạng, loại thiết bị, TLS provider, hạ tầng proxy, tải máy chủ và yêu cầu nghiệp vụ.

### 3.1. Không nhầm với những timeout khác

| Timeout | Tầng áp dụng | Khi nào bắt đầu quan tâm? |
| --- | --- | --- |
| TCP connect timeout | TCP/Netty bootstrap phía client | Chưa kết nối được socket đến peer |
| **TLS handshake timeout** | `SslHandler` | Socket đã có, TLS handshake chưa hoàn tất |
| HTTP request / WebSocket upgrade timeout | Giao thức ứng dụng | TLS đã sẵn sàng, nhưng giao thức tiếp theo chưa hoàn tất |
| Idle timeout | Đọc/ghi khi kết nối hoạt động | Không có hoạt động theo chính sách, chưa chắc peer đã chết |
| Application heartbeat timeout | Ứng dụng | Peer không trả lời heartbeat theo thời hạn riêng |
| **TLS close_notify flush/read timeout** | Đóng kết nối TLS | Đang kết thúc một phiên TLS |

Đặt chỉ một handshake timeout rồi nghĩ rằng đã xử lý mọi loại treo là không đủ. Ví dụ, một kết nối đã handshake thành công nhưng không gửi HTTP request vẫn có thể giữ tài nguyên; phần đó thuộc chính sách request/idle timeout của ứng dụng.

## 4. Cấu hình SslHandler và pipeline phía server

Ví dụ sau dùng Netty 4.1 và TLS ngay từ đầu kết nối. Giả định certificate chain cùng khóa riêng của server đã được triển khai tại đường dẫn riêng, certificate khớp private key, và `SslContext` được xây dựng khi khởi động server.

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;

import java.io.File;

public final class SecureWebSocketServerInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext tlsContext;

    public SecureWebSocketServerInitializer(SslContext tlsContext) {
        this.tlsContext = tlsContext;
    }

    public static SslContext createTlsContext() throws Exception {
        return SslContextBuilder.forServer(
                new File("secrets/server-fullchain.pem"),
                new File("secrets/server-key.pem"))
                .build();
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        SslHandler tls = tlsContext.newHandler(ch.alloc());

        tls.setHandshakeTimeoutMillis(8_000);
        tls.setCloseNotifyFlushTimeoutMillis(3_000);
        tls.setCloseNotifyReadTimeoutMillis(2_000);

        ch.pipeline()
                .addLast("tls", tls)
                .addLast("tlsLifecycle", new TlsLifecycleHandler())
                .addLast("http", new HttpServerCodec())
                .addLast("httpAggregator", new HttpObjectAggregator(65_536))
                .addLast("ws", new WebSocketServerProtocolHandler("/ws"));
        // Handler nghiệp vụ WebSocket được nối sau "ws".
    }
}
```

Ý nghĩa cấu hình:

- **Mỗi channel có một `SslHandler` mới.** Không được chia sẻ `SslHandler` hoặc `SSLEngine` giữa các kết nối. `SslContext` thích hợp để dùng lại.
- **`SslHandler` đứng trước HTTP/WebSocket codec.** Giao thức phía sau chỉ nhận plaintext sau giải mã TLS, không nhận TLS record thô.
- **Đặt timeout trước khi thêm handler vào pipeline.** Handshake có thể bắt đầu khi channel hoạt động; cấu hình sẵn tránh tạo khoảng trống giữa lúc bắt đầu và đặt deadline.
- **Ba timeout có mục đích khác nhau.** `setHandshakeTimeoutMillis` quản lý bắt tay; hai tham số `close_notify` quản lý giai đoạn đóng an toàn.
- **Tạo context ngoài EventLoop.** Không đọc private key, trust store hoặc gọi secret manager chặn I/O trong `initChannel` cho mỗi kết nối. Ví dụ tạo context riêng nhằm minh họa; hãy tạo một lần, kiểm tra và truyền vào initializer.

Với TLS 1.3 và TLS 1.2, cấu hình phiên bản giao thức, cipher suite và certificate validation còn phụ thuộc provider/JDK và chính sách bảo mật. Những timeout trên không thay thế kiểm tra chuỗi chứng chỉ hoặc xác thực hostname ở phía client.

## 5. Theo dõi kết quả handshake bằng sự kiện

`SslHandler` phát `SslHandshakeCompletionEvent` vào pipeline khi handshake hoàn tất hoặc thất bại. Đây là cách tự nhiên để handler nghiệp vụ biết TLS đã sẵn sàng.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

public final class TlsLifecycleHandler extends ChannelInboundHandlerAdapter {

    private boolean handshakeReported;

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object event)
            throws Exception {
        if (event instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent completion =
                    (SslHandshakeCompletionEvent) event;

            // Mỗi Channel dùng một handler instance, không dùng @Sharable.
            if (!handshakeReported) {
                handshakeReported = true;

                if (completion.isSuccess()) {
                    // Ghi metric thành công ở đây.
                    // Với WSS, vẫn phải chờ HTTP Upgrade WebSocket.
                } else {
                    Throwable cause = completion.cause();
                    // Phân loại cause và ghi log/metric an toàn.
                    // Không gửi nguyên văn lỗi certificate cho client.
                    ctx.close();
                }
            }
        }

        // Cho handler phía sau quan sát được sự kiện nếu cần.
        super.userEventTriggered(ctx, event);
    }
}
```

Tại sao nên có trạng thái `handshakeReported`? Một lỗi có thể được quan sát qua **sự kiện handshake**, qua `handshakeFuture()` và sau đó qua `exceptionCaught()` hoặc `channelInactive()`. Khi tích hợp nhiều điểm giám sát, phải thống nhất nơi ghi metric để không đếm cùng một lần thất bại nhiều lần. Biến này chỉ minh họa cơ chế bảo vệ trong một handler; nếu hệ thống còn ghi metric trong listener khác, cần cùng một chính sách hợp nhất.

Trong pipeline WSS, một handshake TLS thành công chưa chứng minh đường dẫn HTTP `/ws` đã được upgrade. Sự kiện `WebSocketServerProtocolHandler.HandshakeComplete` thuộc **bước tiếp theo** và có thể có deadline độc lập.

### 5.1. Theo dõi bằng handshakeFuture

Ngoài event, một `SslHandler` có `handshakeFuture()` cho phép thành phần vừa khởi tạo kết nối chờ kết quả mà không cần tạo thêm handler riêng:

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.handler.ssl.SslHandler;

SslHandler tls = channel.pipeline().get(SslHandler.class);
if (tls != null) {
    tls.handshakeFuture().addListener((ChannelFutureListener) future -> {
        if (future.isSuccess()) {
            // TLS handshake thành công.
            // Bước tiếp theo có thể là HTTP Upgrade hoặc application auth.
        } else {
            Throwable cause = future.cause();
            // Phân loại và ghi metric (nếu chưa được ghi ở nơi khác).
            future.channel().close();
        }
    });
}
```

Đoạn trên giả định biến `channel` đã được tạo bởi client/server bootstrap và handler TLS đã được thêm vào pipeline. Khi viết client thật, bạn có thể đăng ký listener sau khi TCP connect thành công; nếu handshake đã hoàn tất, future vẫn có thể gọi listener theo cơ chế của Netty.

**Không dùng** `future.sync()` hoặc `await()` ngay trong `EventLoop`: thao tác chờ đồng bộ có thể chặn những channel khác và có nguy cơ deadlock. Hãy sử dụng listener và callback bất đồng bộ.

## 6. Phân loại nguyên nhân handshake thất bại

Một `SSLHandshakeException` chỉ là biểu hiện bên ngoài. Nguyên nhân gốc có thể thuộc nhiều nhóm:

| Nhóm lỗi | Dấu hiệu điển hình | Hướng xử lý |
| --- | --- | --- |
| **Hết hạn handshake** | `SslHandshakeTimeoutException` hoặc thông báo handshake timeout | Xem kết nối chậm, cấu hình timeout, tải CPU/EventLoop, client không gửi dữ liệu |
| **Không tin certificate chain** | `PKIX path building failed`, `unable to find valid certification path` | Kiểm tra trust store của phía xác minh và intermediate CA mà peer gửi |
| **Hostname mismatch** | `No subject alternative names matching...` | Kiểm tra SAN DNS/IP, host mong muốn, cấu hình endpoint identification |
| **Certificate hết hạn/chưa hiệu lực** | `CertificateExpiredException` hoặc `CertificateNotYetValidException` | Kiểm tra thời hạn, đồng hồ và quy trình gia hạn |
| **mTLS thiếu/không hợp lệ client certificate** | TLS alert như `certificate_required`, `bad_certificate`, `unknown_ca` | Kiểm tra `ClientAuth.REQUIRE`, key manager client, trust manager server |
| **Phiên bản/cipher không tương thích** | `protocol_version`, `handshake_failure`, `no cipher suites in common` | Kiểm tra TLS provider, phiên bản, cipher suite và cấu hình hai bên |
| **Sai giao thức trên cổng TLS** | `NotSslRecordException` | Kiểm tra client có gửi plaintext HTTP/TCP tới cổng HTTPS/WSS hay không |
| **Peer ngắt giữa handshake** | `ClosedChannelException`, `EOFException` hoặc `connection reset` | Kiểm tra đường mạng, proxy, timeout đồng thời và thao tác đóng client |
| **TLS record sai hoặc không giải mã được** | `SSLException`, các alert về bad record/MAC | Kiểm tra hỏng dữ liệu, proxy, cấu hình; không tiếp tục xử lý ứng dụng trên phiên lỗi |

Thông báo thực tế phụ thuộc phiên bản TLS, JDK, OpenSSL provider và cách exception được bọc bởi decoder. Ví dụ, trong `exceptionCaught()` bạn có thể thấy `DecoderException` bao ngoài `SSLException`. Vì vậy hãy phân tích **chuỗi nguyên nhân (cause chain)** trước khi gán mã lỗi quan sát.

Không phân loại mọi `SSLException` thành “chứng chỉ sai”. Một `SSLException` có thể phản ánh lỗi ciphertext, đóng bất ngờ, cấu hình giao thức hoặc bug trong mã tích hợp.

### 6.1. Không trả thông báo nội bộ về cho peer

Đối với kết nối TLS chưa bắt tay xong, server **không thể gửi một HTTP response đáng tin cậy** vì tầng HTTP chưa hoạt động trên kênh bảo mật. TLS engine có thể phát alert khi phù hợp, nhưng ứng dụng không nên cố gửi JSON/HTTP qua một handshake đã thất bại.

Trong logs nội bộ có thể ghi: thời điểm, nhóm lỗi, địa chỉ peer đã được chuẩn hóa/giới hạn, tên server cấu hình, ID request hoặc connection, phiên bản TLS nếu có, và nguyên nhân đã lọc. Tránh ghi private key, mật khẩu, plaintext credential, nội dung đầy đủ của certificate client nếu không cần, hoặc thông báo lỗi nguyên văn có thể chứa dữ liệu nhạy cảm.

Phía client nên nhận lỗi có ý nghĩa về chính sách, ví dụ “Không thể thiết lập kết nối an toàn” kèm mã nội bộ ổn định; không khuyến khích người dùng tắt kiểm tra chứng chỉ để tiếp tục.

## 7. Một helper đơn giản để phân loại lỗi

Đoạn mã Java sau minh họa việc đi sâu vào cause chain, xác định nhóm có thể quan sát bằng metric. Không nên dùng chuỗi exception message làm API hợp đồng lâu dài vì thông báo có thể khác giữa các provider.

```java
import io.netty.handler.ssl.NotSslRecordException;
import io.netty.handler.ssl.SslHandshakeTimeoutException;

import javax.net.ssl.SSLHandshakeException;
import javax.net.ssl.SSLException;
import java.security.cert.CertificateException;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

public final class TlsFailureClassifier {
    private TlsFailureClassifier() {}

    public static String category(Throwable error) {
        if (error == null) {
            return "unknown";
        }

        // Identity set ngăn lặp vô hạn nếu cause chain bị tạo sai.
        Set<Throwable> visited =
                Collections.newSetFromMap(new IdentityHashMap<>());

        boolean hasCertificateFailure = false;
        boolean hasHandshakeFailure = false;
        boolean hasGenericSslFailure = false;

        for (Throwable current = error;
             current != null && visited.add(current);
             current = current.getCause()) {

            if (current instanceof SslHandshakeTimeoutException) {
                return "handshake_timeout";
            }
            if (current instanceof NotSslRecordException) {
                return "not_tls_record";
            }
            if (current instanceof CertificateException) {
                hasCertificateFailure = true;
            }
            if (current instanceof SSLHandshakeException) {
                hasHandshakeFailure = true;
            } else if (current instanceof SSLException) {
                hasGenericSslFailure = true;
            }
        }

        if (hasCertificateFailure) return "certificate_validation";
        if (hasHandshakeFailure) return "handshake_failure";
        if (hasGenericSslFailure) return "ssl_error";
        return "transport_or_other";
    }
}
```

Đây là **phân loại ở mức khái quát**, chưa xử lý được mọi certificate validation failure bởi một số provider chỉ chuyển lỗi thành TLS alert hoặc message. Trên một hệ thống thực, nên kết hợp log root cause, thông tin TLS alert có sẵn, metric từ cả hai phía và bộ quy tắc phân loại được kiểm thử với provider đã chọn.

## 8. Timeout không phải lúc nào cũng chứng minh peer có lỗi

Ví dụ server giới hạn handshake trong 8 giây. Client có thể ở xa, sử dụng mạng di động yếu hoặc đi qua proxy có độ trễ bất thường. Nếu server bị nghẽn `EventLoop`, thao tác đọc TLS record và callback timer đều có thể bị trễ.

Do đó, khi tăng tỷ lệ handshake timeout, điều cần kiểm tra là:

- Phân bố thời gian TCP connect và TLS handshake theo loại client, vùng mạng và phiên bản ứng dụng.
- Tình trạng CPU, độ trễ scheduler, độ trễ `EventLoop` và các điểm chặn như I/O, `Thread.sleep()` hoặc truy vấn blocking trong handler.
- Tải kiểm tra certificate, mTLS và TLS provider, đặc biệt khi số kết nối mới tăng đột ngột.
- Giới hạn của proxy/load balancer, idle timeout phía trước và kết nối bị reset trước khi Netty nhận thông điệp hoàn chỉnh.
- Tần suất retry của client: retry đồng loạt có thể làm nghiêm trọng hơn tình trạng quá tải.

Giá trị timeout phải cân bằng khả năng chịu mạng chậm và nguy cơ giữ kết nối dở dang. Một deadline theo thời gian thực còn phụ thuộc khả năng EventLoop được lên lịch, nên timeout Netty là **cơ chế giới hạn vận hành**, không phải bảo đảm mọi kênh sẽ bị đóng chính xác ở từng mili giây.

Nếu cần bảo vệ chống lượng lớn kết nối bắt tay đồng thời, nên phối hợp giới hạn connection, giới hạn tốc độ tạo kết nối, quota per-IP phù hợp, load shedding và timeout. Chỉ tăng handshake timeout không giải quyết việc tài nguyên bị lạm dụng.

## 9. Đóng TCP, đóng TLS và đóng WebSocket là ba việc khác nhau

Một kết nối HTTPS/WSS có nhiều tầng giao thức, mỗi tầng có cách kết thúc:

| Tầng | Tín hiệu đóng | Ý nghĩa |
| --- | --- | --- |
| WebSocket | `CloseWebSocketFrame` | Thỏa thuận đóng phiên WebSocket, có thể kèm mã lý do |
| TLS | Alert `close_notify` | Bên gửi thông báo sẽ không gửi thêm dữ liệu ứng dụng trên chiều TLS này |
| TCP | FIN hoặc RST | Kết thúc hoặc hủy vận chuyển byte của socket |

Một frame WebSocket Close có thể được mã hóa thành TLS application data và gửi trước TLS `close_notify`. Tương tự, TLS `close_notify` được mang bên trong TLS record trước khi đóng transport.

**Không suy luận** rằng nhận TCP FIN/RST đồng nghĩa peer đã gửi `close_notify`, hoặc nhận WebSocket Close đồng nghĩa TLS handshake đóng đã hoàn tất.

### 9.1. Close_notify dùng để làm gì?

`close_notify` là một TLS alert thông báo kết thúc dữ liệu từ bên gửi. Việc đóng đúng quy trình giúp peer biết dòng TLS đã kết thúc theo ý định giao thức, hạn chế tình huống dữ liệu bị cắt đột ngột mà không thể phân biệt với lỗi truyền dẫn.

Trong TLS 1.3, đóng bằng `close_notify` liên quan đến chiều truyền dữ liệu tương ứng; hai phía có thể gửi thông báo đóng riêng. Cách ứng dụng thực hiện full-duplex close, half-close và chờ thông báo từ peer phụ thuộc TLS API/provider cùng chính sách giao thức tầng trên. Nên dùng cơ chế do `SslHandler` cung cấp thay vì tự xây TLS alert bằng byte.

Không phải mọi kết nối lỗi đều có thể đóng “lịch sự”. Khi handshake thất bại, socket bị reset hoặc TLS engine báo lỗi không thể phục hồi, phần mềm có thể phải đóng Channel ngay. Không nên tiếp tục ghi application data sau khi TLS đã thất bại.

## 10. Giới hạn thời gian close_notify trong SslHandler

Netty cho phép cấu hình hai timeout liên quan giai đoạn đóng:

```java
SslHandler tls = sslContext.newHandler(channel.alloc());

// Hạn cho việc flush thông báo close_notify ra transport.
tls.setCloseNotifyFlushTimeoutMillis(3_000);

// Hạn chờ peer phản hồi close_notify khi áp dụng cơ chế chờ đóng.
tls.setCloseNotifyReadTimeoutMillis(2_000);
```

Phân biệt rõ:

- **Close-notify flush timeout:** giới hạn khoảng đợi flush thông báo đóng. Nếu kênh không thể đẩy dữ liệu, Netty phải có lối thoát để không giữ socket mãi.
- **Close-notify read timeout:** giới hạn thời gian chờ nhận `close_notify` từ peer trong các đường đóng có áp dụng chờ phản hồi. Giá trị và hành vi cụ thể tùy phiên bản Netty/API, nên cần kiểm tra bằng integration test thực tế.
- **Handshake timeout:** áp dụng trước khi kết nối TLS sẵn sàng, không thay thế hai timeout đóng.

Những giá trị 3 và 2 giây ở đây là ví dụ. Chọn thời hạn quá ngắn có thể cắt dữ liệu đang flush hoặc làm client quan sát EOF bất thường; thời hạn quá dài có thể gây giữ Channel khi peer biến mất.

### 10.1. Đóng Channel qua pipeline

Khi ứng dụng muốn chấm dứt một kết nối TLS đã hoàn tất, sử dụng đường đóng của Channel:

```java
import io.netty.channel.ChannelFutureListener;

// Giả định ctx thuộc handler ở sau SslHandler trong pipeline.
ctx.close().addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        // Channel đã đóng thành công theo Future.
    } else {
        // Ghi nhận lỗi cleanup nếu cần; không retry close vô hạn.
    }
});
```

Khi lời gọi close đi qua `SslHandler` ở outbound pipeline, handler có cơ hội thực hiện hành vi đóng TLS, trong đó có gửi `close_notify` phù hợp trạng thái. **Không** tự tạo raw TLS alert hoặc gọi `Socket.close()` từ ngoài pipeline để thay thế cơ chế này trong trường hợp đóng chủ động.

Chú ý: mã ví dụ trên là **đóng kết nối TLS/TCP**, chưa xử lý đóng WebSocket có mã close/reason. Đối với WSS, nên xử lý trình tự đóng WebSocket trước khi đóng Channel, tùy cơ chế của `WebSocketServerProtocolHandler` và deadline của ứng dụng.

## 11. Theo dõi việc peer gửi close_notify

`SslHandler.sslCloseFuture()` cho phép quan sát khi TLS inbound đóng theo cách mà handler nhận biết. Có thể đăng ký listener để ghi nhận việc peer đóng, nhưng không được coi đó là thông báo nghiệp vụ xác nhận toàn bộ dữ liệu đã được xử lý.

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.handler.ssl.SslHandler;

SslHandler tls = channel.pipeline().get(SslHandler.class);
if (tls != null) {
    tls.sslCloseFuture().addListener((ChannelFutureListener) future -> {
        if (future.isSuccess()) {
            // Đã quan sát việc đóng TLS inbound.
        } else {
            // Đóng TLS inbound thất bại/bất thường nếu API báo như vậy.
        }
    });
}
```

Một số phiên bản Netty còn phát sự kiện `SslCloseCompletionEvent` để báo trạng thái đóng. Trong ứng dụng có nhiều phiên bản Netty, nên chọn cơ chế giám sát được hỗ trợ thống nhất và thử nghiệm rõ các trường hợp close bình thường, EOF đột ngột và reset.

`sslCloseFuture()` không thay thế `Channel.closeFuture()`:

- `sslCloseFuture` liên quan tới tầng TLS inbound.
- `closeFuture` liên quan tới vòng đời `Channel`.
- Một peer đóng TCP đột ngột có thể khiến Channel đóng mà không có `close_notify` hợp lệ.

Nếu ứng dụng cần bằng chứng nghiệp vụ rằng một thông điệp đã được xử lý, hãy thiết kế application-level acknowledgment; `close_notify` chỉ nói về kết thúc luồng TLS, không xác nhận đã ghi dữ liệu xuống database hoặc hoàn thành lệnh.

## 12. Quy trình đóng có kiểm soát cho WSS

Một client WSS bình thường có thể yêu cầu đóng bằng WebSocket Close frame. Server xử lý theo RFC 6455 trước khi đóng transport. Có thể mô tả chuỗi mong muốn:

```mermaid
sequenceDiagram
    participant C as WebSocket client
    participant S as Netty server
    Note over C,S: TCP + TLS + WebSocket đang hoạt động
    C->>S: CloseWebSocketFrame (TLS application data)
    S-->>C: CloseWebSocketFrame phản hồi
    Note over S: Đóng Channel qua SslHandler
    S-->>C: TLS close_notify (nếu có thể flush)
    C-->>S: TLS close_notify (tùy đường đóng của peer)
    Note over C,S: TCP FIN/đóng socket theo timeout
```

Đây là **chuỗi tham chiếu**, không phải bảo đảm từng bước đều hoàn tất khi peer mất kết nối. Trên thực tế, handler protocol có thể tự xử lý frame Close và phát lệnh đóng; cách thiết kế deadline còn tùy sản phẩm. Ứng dụng cần:

1. Ngừng tiếp nhận yêu cầu nghiệp vụ mới trên channel sắp đóng.
2. Cho WebSocket close handshake cơ hội hoàn tất nhưng đặt deadline.
3. Đóng Channel qua outbound pipeline để `SslHandler` xử lý TLS shutdown.
4. Dọn timeout/heartbeat task, queue, trạng thái phiên và reference của `ByteBuf` đang được ứng dụng sở hữu.

**Không** gọi `writeAndFlush(CloseWebSocketFrame).addListener(CLOSE)` một cách máy móc nếu chính sách đòi chờ peer trả lời Close frame; cách đó có thể đóng ngay sau khi write hoàn tất. Nếu cần theo dõi hai chiều, hãy dùng cơ chế close handshake của protocol handler hoặc một state machine riêng có hạn thời gian.

## 13. Khi TLS handshake thất bại phải đóng thế nào?

Khi bắt tay thất bại, kết nối chưa được coi là một phiên ứng dụng đã xác thực. Phản ứng đúng thường là:

- Ghi nhận nhóm lỗi thông qua `SslHandshakeCompletionEvent` hoặc `handshakeFuture()`, tránh đếm trùng.
- Đóng `Channel`; không cố gửi message HTTP/WebSocket hoặc tiếp tục giữ client với kỳ vọng tự sửa lỗi TLS trên cùng phiên.
- Để TLS provider/Netty phát alert phù hợp nếu trạng thái giao thức cho phép. Không giả định peer chắc chắn sẽ đọc được alert.
- Dọn các tài nguyên mà ứng dụng đã tạo: timer, queue, session chờ xác thực, metric gauge và các buffer đang được giữ.

### 13.1. ExceptionCaught không nên nuốt mọi ngoại lệ

Một handler giám sát nên phân biệt lỗi TLS đã được ghi nhận và lỗi của nghiệp vụ về sau. Ví dụ:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import javax.net.ssl.SSLException;

public final class ChannelFailureHandler extends ChannelInboundHandlerAdapter {

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        String category = TlsFailureClassifier.category(cause);

        if (cause instanceof SSLException
                || category.equals("handshake_timeout")
                || category.equals("not_tls_record")
                || category.equals("certificate_validation")
                || category.equals("handshake_failure")
                || category.equals("ssl_error")) {
            // Ghi metric/nhật ký theo nhóm, có thể kiểm tra đã ghi trước đó.
            ctx.close();
            return;
        }

        // Chính sách riêng cho lỗi ứng dụng; ví dụ tối thiểu: đóng kết nối.
        ctx.close();
    }
}
```

Ví dụ chỉ minh họa quyết định đóng, không có logging triển khai thật. Khi đã có `TlsLifecycleHandler` ghi metric handshake, hãy gộp điểm ghi thống kê theo Channel để tránh log/metric lặp. Đừng dùng `instanceof SSLException` ở lớp ngoài làm quy tắc duy nhất vì ngoại lệ có thể được bọc trong `DecoderException`.

## 14. Những sai lầm phổ biến khi cấu hình timeout

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Gửi application data ngay khi `channelActive` | Nghiệp vụ chạy trước khi danh tính peer được xác thực | Chờ `handshakeFuture()`/`SslHandshakeCompletionEvent.SUCCESS` |
| Dùng `ChannelOption.CONNECT_TIMEOUT_MILLIS` để thay handshake timeout | TCP connect xong nhưng handshake vẫn có thể treo | Cấu hình `SslHandler.setHandshakeTimeoutMillis(...)` |
| Gọi `sync()` trong callback EventLoop để đợi handshake | Chặn các Channel khác, có thể deadlock | Dùng listener bất đồng bộ |
| Cài timer riêng nhưng quên hủy khi handshake xong | Đóng nhầm kết nối hợp lệ | Ưu tiên API timeout của SslHandler; quản lý state/timer nếu tự mở rộng |
| Dùng quá nhiều `ReadTimeoutHandler` trước và trong TLS | Một timeout khác đóng kênh giữa handshake | Thiết kế deadline từng giai đoạn, hiểu thứ tự pipeline |
| Chỉ kiểm tra TCP `closeFuture()` | Không biết có nhận `close_notify` hay không | Theo dõi thêm trạng thái đóng inbound TLS khi cần |
| Tắt hostname verification để “sửa” lỗi handshake | Mất xác thực danh tính host | Cấp đúng chứng chỉ/SAN và cấu hình trust store/endpoint identification |
| Log nguyên certificate hoặc secret | Rò thông tin nhạy cảm | Log mã lỗi, metadata tối thiểu và giới hạn quyền xem |
| Ngay lập tức retry vô hạn với lỗi trust/certificate | Tăng tải nhưng lỗi chính sách không tự biến mất | Tách lỗi cấu hình/xác thực khỏi lỗi mạng tạm thời |
| Không dọn tài nguyên khi handshake bị hủy | Leak timer, queue, session hoặc buffer | Dọn trong `channelInactive`, `handlerRemoved` và callback thất bại |

Khi nâng cấp từ HTTP sang HTTPS/WSS, còn phải xác nhận proxy ở trước server **đang kết thúc TLS hay chuyển tiếp TLS end-to-end**. Nếu TLS đã được terminate tại proxy, backend có thể nhận HTTP/WebSocket plaintext. Đưa `SslHandler` vào backend plaintext một cách nhầm lẫn sẽ sinh lỗi `NotSslRecordException`; ngược lại, bỏ TLS khỏi backend mà proxy chuyển TLS record nguyên vẹn thì HTTP decoder cũng không hiểu dữ liệu.

## 15. Kiểm thử timeout và đóng kết nối

Nên có cả **unit test handler** và **integration test qua socket/TLS engine thật**. `EmbeddedChannel` hỗ trợ kiểm thử việc handler xử lý user event, chuyển tiếp message, cleanup và một số lịch task, nhưng không đủ để chứng minh hành vi xác thực certificate hay close_notify qua mạng thực.

### 15.1. Ma trận tình huống

| Trường hợp | Cách tạo | Kết quả mong đợi |
| --- | --- | --- |
| TLS handshake bình thường | Client tin certificate server, trả lời đầy đủ | `handshakeFuture` thành công trước deadline |
| Client gửi TCP rồi im lặng | Socket TCP kết nối nhưng không gửi TLS record | Handshake timeout, Channel bị đóng và cleanup |
| Sai trust anchor | Client dùng trust store không tin server | Handshake thất bại; client không gửi business request |
| Hostname mismatch | Client kết nối tên không có trong SAN | Bắt tay/xác minh endpoint thất bại theo cấu hình client |
| Client gửi plaintext vào cổng TLS | Gửi HTTP `GET /` không có TLS | Lỗi record/handshake, đóng Channel |
| Peer reset giữa handshake | Đóng socket đột ngột ở client | Handshake failure, không leak task hoặc buffer |
| Close bình thường | Server đóng sau khi app hoàn tất, client phản hồi | Đường đóng TLS kết thúc, socket đóng |
| Peer không trả `close_notify` | Client cố tình không đáp ứng thông báo TLS close | Đóng theo timeout thay vì chờ mãi |
| Client cắt socket sau khi gửi dữ liệu | RST/FIN không có TLS close handshake | Phân biệt close bất thường với đóng có close_notify |
| WSS Close hợp lệ | Client và server trao đổi WebSocket Close | Không tiếp tục gửi application frames sau khi bắt đầu close |
| Nhiều client bị timeout đồng thời | Tải nhiều handshake chưa hoàn tất | EventLoop không bị block, số active channel giảm sau deadline |

### 15.2. Gợi ý dựng integration test

1. Tạo CA/certificate test hợp lệ cho `localhost` và cấu hình trust store test; chạy server TLS Netty trên cổng loopback.
2. Dùng một client Netty có `SslHandler` và bật hostname verification, xác nhận handshake hoàn tất.
3. Dùng client TCP thuần mở socket rồi không gửi gì; chờ quá deadline và xác nhận server đóng. Đặt deadline nhỏ **chỉ trong test**, có sai số phù hợp scheduler.
4. Dùng client TLS cấu hình trust store sai để kiểm tra nhánh fail và tránh retry tự động.
5. Đóng chủ động từ hai phía và đối chiếu kết quả `sslCloseFuture()`, `closeFuture()`; thử thêm trường hợp abrupt close.
6. Lặp nhiều kết nối trong một đợt test tải, quan sát handshake latency, event-loop lag, số channel chưa hoàn tất handshake và lượng direct memory.

Trong unit test của handler xử lý event, có thể mô phỏng:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

EmbeddedChannel channel =
        new EmbeddedChannel(new TlsLifecycleHandler());

// Test logic phản ứng trước event, KHÔNG phải TLS handshake thật.
channel.pipeline().fireUserEventTriggered(
        SslHandshakeCompletionEvent.SUCCESS);

channel.finishAndReleaseAll();
```

Để kiểm thử timeout thực sự của `SslHandler`, cần có `SslHandler` và tiến trình handshake tương ứng. Nếu dùng `EmbeddedChannel` và các tác vụ thời gian mô phỏng, hãy kiểm tra khả năng hỗ trợ của phiên bản Netty; đừng giả định chỉ tạo event SUCCESS là đã kiểm thử TLS.

## 16. Theo dõi vận hành và điều chỉnh chính sách

Hệ thống production nên có các metric tối thiểu:

| Metric gợi ý | Tại sao cần? |
| --- | --- |
| `tls_handshake_started_total` | Tổng số kết nối đã bắt đầu TLS handshake |
| `tls_handshake_succeeded_total` | Số handshake hoàn tất |
| `tls_handshake_failed_total{reason}` | Phân loại lỗi mà không tạo nhãn có cardinality quá lớn |
| `tls_handshake_duration_seconds` | Histogram hoặc phân vị thời gian handshake |
| `tls_handshake_inflight` | Số channel đang bắt tay và đang giữ tài nguyên |
| `tls_close_notify_observed_total` | Số peer kết thúc TLS có thông báo được quan sát |
| `tls_abrupt_close_total` | Đóng không mong đợi, phục vụ điều tra mạng/proxy |
| `event_loop_lag_seconds` | Phân biệt mạng chậm với server không xử lý đúng hạn |

Ghi nhận timeout phải phân biệt **connect**, **handshake**, **idle**, **application response** và **TLS close**. Không kết luận server bị tấn công chỉ vì tỷ lệ timeout tăng; deploy proxy sai cấu hình hoặc một vùng mạng mất kết nối cũng có thể gây hiện tượng tương tự.

Khi thiết lập retry phía client:

- Lỗi mạng tạm thời có thể retry theo exponential backoff và jitter, giới hạn số lần.
- Lỗi certificate chain, hostname mismatch, khóa/cipher không phù hợp thường cần sửa cấu hình hoặc phát hành chứng chỉ; retry liên tục không giúp giải quyết.
- Nếu hệ thống có chính sách failover, mỗi endpoint phải được xác thực độc lập; không tự động tắt trust validation để chuyển traffic.

Trường hợp dừng server có kiểm soát, hãy dừng nhận kết nối mới trước, cho các giao dịch đang chạy khoảng thời gian hoàn tất, thực hiện close protocol của ứng dụng khi phù hợp, sau đó đóng Channel qua TLS pipeline trong một deadline tổng thể. Cuối cùng dọn resources và shutdown EventLoopGroup theo quy trình bất đồng bộ của Netty; không chặn EventLoop để chờ đồng loạt các channel.

## 17. Bài tập thực hành

**Bài 1 — Handshake deadline.** Tạo một server Netty có `SslHandler` với timeout 5 giây. Dùng một socket TCP thuần kết nối nhưng không gửi bytes. Dự đoán thời điểm kết nối bị đóng, sau đó đo thời gian thực tế và giải thích độ sai khác.

**Bài 2 — Ba loại lỗi.** Tạo ba client: trust store sai, hostname không trùng SAN, và plaintext TCP gửi đến cổng TLS. Phân loại lỗi trong metric sao cho không lộ thông tin nhạy cảm và không làm mất dấu root cause.

**Bài 3 — Đóng an toàn.** Với cặp TLS client/server hợp lệ, đo trạng thái `handshakeFuture`, `sslCloseFuture` và `closeFuture` khi đóng đúng quy trình. Thử lần hai bằng cách tắt socket đột ngột; so sánh tín hiệu giữa hai lần.

**Bài 4 — WSS theo thứ tự giao thức.** Triển khai WebSocket server qua TLS. Dùng listener riêng theo dõi TLS handshake và `WebSocketServerProtocolHandler.HandshakeComplete`, sau đó thực hiện Close frame đúng giao thức. Đảm bảo handler không gửi WebSocket message trước HTTP Upgrade.

**Bài 5 — EventLoop bị chặn.** Tạo một tác vụ chặn có kiểm soát trong môi trường test để quan sát handshake timeout và các timer bị trễ. Sửa thiết kế để tác vụ chặn chạy trên executor chuyên biệt, không nằm trên `EventLoop`.

## 18. Câu hỏi tự đánh giá

1. Vì sao `channelActive` không đủ để khẳng định TLS đã xác thực peer?
2. Handshake timeout và TCP connect timeout khác nhau về thời điểm và nguyên nhân như thế nào?
3. Tại sao không nên gọi `handshakeFuture().sync()` trong `EventLoop`?
4. Khi handshake thất bại, server có nên cố gửi HTTP 500 hay JSON báo lỗi hay không? Vì sao?
5. Một Channel đã đóng TCP có chắc chắn peer đã gửi `close_notify` không?
6. Vì sao không nên đếm cùng một handshake failure trong cả `SslHandshakeCompletionEvent` và `exceptionCaught`?
7. Khi nào cần đóng WebSocket ở tầng ứng dụng trước khi đóng TLS?
8. Vì sao timeout ở Netty không bảo đảm mọi kết nối đóng chính xác tại từng mili giây?

**Gợi ý trả lời:** (1) TCP chưa hoàn thành TLS; (2) connect giới hạn mở socket, handshake giới hạn xác thực TLS; (3) chặn EventLoop làm trì hoãn I/O và có thể deadlock; (4) HTTP chưa khả dụng trên kênh TLS bị lỗi, hãy ghi log/metric và đóng; (5) không; (6) tránh double counting; (7) khi phiên WSS đã được thiết lập và muốn đóng đúng RFC 6455; (8) timeout phụ thuộc scheduler, EventLoop và trạng thái runtime.

## 19. Kết luận

TLS handshake cần có deadline và được quan sát như một bước độc lập sau TCP connect. Trong Netty, sử dụng `SslHandler.setHandshakeTimeoutMillis(...)`, theo dõi `SslHandshakeCompletionEvent` hoặc `handshakeFuture()`, phân loại nguyên nhân lỗi và chỉ cho phép nghiệp vụ chạy khi TLS đã thành công. Khi đóng, phân biệt WebSocket Close, TLS `close_notify` và TCP close; cấu hình thời hạn flush/read close_notify để không giữ kênh mãi.

Một kết nối TLS được quản lý tốt là kết nối có **vòng đời rõ ràng**, lỗi được quan sát an toàn, không block EventLoop và luôn có đường dọn tài nguyên. Đây là nền tảng để vận hành HTTPS/WSS và các giao thức Netty trên TCP an toàn, ổn định dưới tải thực tế.

### Tài liệu tham khảo

- [RFC 8446 — TLS 1.3: Alerts và closure](https://www.rfc-editor.org/rfc/rfc8446#section-6.1).
- [RFC 5246 — TLS 1.2: Closure alerts](https://www.rfc-editor.org/rfc/rfc5246#section-7.2.1).
- [RFC 6455 — WebSocket: Closing Handshake](https://www.rfc-editor.org/rfc/rfc6455#section-7.1.2).
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html).
- [Netty 4.1 API — SslHandshakeCompletionEvent](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandshakeCompletionEvent.html).
- [Netty 4.1 API — SslHandshakeTimeoutException](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandshakeTimeoutException.html).
- [Netty 4.1 API — SslContextBuilder](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
