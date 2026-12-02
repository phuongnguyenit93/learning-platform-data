# Đổi chứng chỉ và vòng đời cấu hình TLS

> **Chương:** TLS và bảo mật đường truyền  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty; hiểu EventLoop, Channel, pipeline handler, codec và TCP/UDP; quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn EventLoop.

Chứng chỉ TLS không tồn tại mãi mãi: chứng chỉ hết hạn, khóa riêng cần luân chuyển, tên miền đổi, CA được thay thế, dịch vụ triển khai mTLS hoặc cấu hình TLS phải nâng cấp. Với Netty, chỉ **ghi đè file PEM trên ổ đĩa** không đồng nghĩa mọi `SslHandler` đang chạy sẽ lập tức dùng chứng chỉ mới. Mỗi TLS connection sở hữu một `SSLEngine`/`SslHandler`; engine này được tạo từ cấu hình TLS tại thời điểm thiết lập connection.

Thiết kế rotation tốt phải đồng thời giải được bốn câu hỏi:

1. **Đọc và kiểm tra** chứng chỉ/khóa mới như thế nào, tránh nạp bản hỏng?
2. **Công bố cấu hình mới một cách nguyên tử** để connection mới dùng nó ra sao?
3. **Connection cũ** tiếp tục hoạt động hay bị drain/đóng trong trường hợp nào?
4. **Quan sát, rollback và thu hồi tài nguyên** như thế nào khi có lỗi hoặc sự cố khóa?

Bài này triển khai một giải pháp **hot reload chứng chỉ TLS trên Netty 4.2**, mặc định dùng JSSE/JDK provider để làm rõ concurrency và lifecycle, sau đó mở rộng tới OpenSSL native, SNI nhiều tên miền, ALPN, mTLS, chứng chỉ client, session resumption, kiểm thử và runbook vận hành.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích khác biệt giữa certificate chain, private key, trust anchors, `SslContext`, `SSLEngine` và `SslHandler`.
- Thiết kế state `LOADED → VALIDATED → ACTIVE → RETIRING → RELEASED` cho từng phiên bản cấu hình.
- Đổi certificate/key không cần restart listener bằng `AtomicReference` trỏ tới snapshot bất biến.
- Chỉ khởi tạo `SslHandler` mới cho từng accepted Channel, không tái sử dụng một handler cho nhiều Channel.
- Hiểu rõ existing TLS connections không tự renegotiate để nhận leaf certificate mới.
- Phân biệt server certificate rotation, client truststore/CA rotation và client certificate rotation của mTLS.
- Xử lý SNI, TLS ALPN và thay đổi certificate một cách nhất quán.
- Xác định chính sách fail-safe, rollback, drain, session resumption và key-compromise emergency rotation.
- Thiết kế watcher/poller có debounce, đọc phiên bản file nhất quán và không block EventLoop.
- Kiểm thử certificate swap, hostname verification, handshake, TLS version, mTLS và tình huống lỗi bằng integration test.

## 2. Các đối tượng có vòng đời khác nhau

| Đối tượng | Chức năng | Phạm vi / vòng đời |
| --- | --- | --- |
| Server certificate / leaf cert | Định danh endpoint TLS cho client xác thực. | Được cấp/phát hành, có `notBefore`/`notAfter`, serial, SAN; có thể thay định kỳ. |
| Certificate chain | Đường dẫn từ leaf tới intermediate CA; thường không bao gồm root CA. | Được gửi cho peer trong handshake khi cần; đi cùng một phiên bản material. |
| Private key | Chứng minh server sở hữu khóa gắn với leaf cert. | Secret tối mật, phải match leaf; đổi khi rotation/rekey. |
| Trust anchors / truststore | Chứng chỉ CA hoặc pin mà phía xác thực tin cậy. | Vòng đời riêng với server certificate; có thể có overlap CA cũ/mới. |
| `SslContext` | Cấu hình và factory TLS cấp service/generation. | Tái sử dụng qua nhiều connection; tạo lại khi config/material đổi. |
| `SSLEngine` | TLS protocol state cho một TLS connection. | Mỗi connection tạo engine riêng. |
| `SslHandler` | Handler Netty bọc `SSLEngine` để handshake, encrypt/decrypt. | Mỗi Channel một handler, đặt sớm trong pipeline. |
| `Channel` | TCP connection cụ thể. | Có thể sống lâu hơn thời điểm cấu hình TLS bị thay. |
| `ServerBootstrap`/listener | Bind socket để nhận connection. | Thường không cần bind lại khi chỉ thay chứng chỉ. |

**Bất biến quan trọng:** Một `SslContext` có thể được nhiều Channel dùng để tạo **những** `SslHandler` khác nhau. Một `SslHandler` hoặc `SSLEngine` không được chia sẻ như singleton giữa các connection.

~~~mermaid
flowchart TB
    FILES["Cert chain + private key + TLS policy"] --> BUILD["Build + validate candidate"]
    BUILD --> SNAP["Atomic TLS snapshot v2"]
    SNAP --> ACCEPT["New accepted TCP Channel"]
    ACCEPT --> ENGINE["New SSLEngine / SslHandler"]
    ENGINE --> HS["TLS handshake"]
    HS --> APP["Application pipeline"]
    OLD["Existing Channel: SslHandler v1"] --> OLDAPP["Tiếp tục phiên hiện tại hoặc drain"]
    SNAP -. "Không thay engine đang chạy" .-> OLD
~~~

### Ví dụ để tránh hiểu nhầm

Server có 2.000 WebSocket connections giữ lâu; lúc 12:00 operator thay cert v1 bằng cert v2. Nếu dùng thiết kế snapshot, các kết nối **accept sau rotation** sử dụng cấu hình v2 (trừ race đã bắt đầu khởi tạo với snapshot v1). 2.000 kết nối đã handshake trước đó vẫn dùng khóa phiên TLS đang có, không tự đổi leaf certificate giữa phiên. Nếu cần bắt buộc loại bỏ chứng chỉ/khóa cũ, phải có chiến lược **drain/close/reconnect** theo deadline.

## 3. Vòng đời của một thế hệ cấu hình TLS

~~~mermaid
stateDiagram-v2
    [*] --> STAGED: Cert/key được giao
    STAGED --> VALIDATING: Đọc material nhất quán
    VALIDATING --> REJECTED: Invalid SAN/key/chain/policy
    VALIDATING --> VALIDATED: Build + handshake test PASS
    VALIDATED --> ACTIVE: Publish snapshot nguyên tử
    ACTIVE --> RETIRING: Snapshot mới thay thế
    RETIRING --> RELEASED: Hết connection phụ thuộc và cleanup
    REJECTED --> [*]: Giữ snapshot cũ
    RELEASED --> [*]
~~~

**Tách chuẩn bị khỏi công bố:**

1. **Stage:** tải certificate chain, key, password hoặc secret reference; đọc một **phiên bản nhất quán**.
2. **Validate:** kiểm tra parse, key ↔ cert match, chuỗi CA, SAN/hostname, hiệu lực, key usage, TLS protocols, mTLS policy; làm handshake probe thực.
3. **Build:** tạo `SslContext` mới trên một thread quản lý/chuyên dụng.
4. **Publish:** hoán đổi một reference tới snapshot đã sẵn sàng bằng atomic operation; không sửa các field của snapshot sau đó.
5. **Observe:** kiểm tra new-handshake success, leaf fingerprint/serial, lỗi hostname và tỷ lệ lỗi sau rotation.
6. **Retire:** giữ các connection cũ theo policy, drain nếu bắt buộc; chỉ giải phóng native context khi không còn owner.
7. **Rollback:** nếu canary thất bại, công bố lại một **snapshot đã được kiểm chứng**, không cố sửa state của các `SSLEngine` đang chạy.

Các mốc `VALIDATED` và `ACTIVE` không nên được gộp. `SslContextBuilder.build()` thành công chỉ cho biết xây context thành công; **chưa chứng minh** mọi client trong hệ thống tin cậy chain mới, hostname khớp hoặc handshake/ALPN hoạt động như kỳ vọng.

## 4. Chọn chính sách rotation trước khi viết code

| Tình huống | Cách chuyển đổi | Xử lý existing connections |
| --- | --- | --- |
| Gia hạn cert cùng hostname/CA, không thay key khẩn | Hot swap context; canary handshake. | Cho chạy đến khi tự đóng; drain theo quota/tính chất app nếu cần. |
| Đổi private key có kiểm soát | Hot swap cert + key như một bundle. | Có thể cho tiếp tục; giám sát session resumption và drain dần. |
| Đổi CA/intermediate | Stage chain và trust policy, overlap CA nếu cần. | Kiểm tra client fleet tin CA mới trước cutover. |
| Chứng chỉ bị cấp sai SAN | Giữ snapshot cũ nếu còn an toàn, sửa candidate và retry. | Không ảnh hưởng connection cũ. |
| Key compromise | Dùng cert/key mới, thu hồi cert, rotate session ticket keys, drain/đóng connection liên quan càng sớm càng tốt theo incident policy. | Đóng chủ động khi yêu cầu bảo mật vượt yêu cầu liên tục. |
| Thêm bắt buộc mTLS | Triển khai trust anchors và client cert trước; bật `ClientAuth.REQUIRE` theo canary. | Existing sessions chưa được re-authenticate; cần reconnect để áp dụng chính sách mới. |
| Hạ phiên bản/cipher không an toàn | Thay TLS context sau kiểm thử tương thích; thường cần policy drain. | Connection đã negotiated trước đó không tự đổi protocol/cipher. |

**Fail-safe khi reload không hợp lệ:** với trường hợp gia hạn thường kỳ, giữ TLS snapshot đang phục vụ **nếu nó vẫn đạt yêu cầu an toàn**; báo `RELOAD_FAILED` và alert. Không âm thầm dùng certificate đã hết hạn, bị thu hồi hoặc khóa đã lộ mà không có quyết định incident/availability rõ ràng.

## 5. Netty: SslContext bất biến, SslHandler theo connection

Trong Netty, thường cấu hình pipeline server theo thứ tự:

~~~text
Accepted SocketChannel
  HEAD
    SslHandler            (TLS handshake, decrypt/encrypt)
    [ALPN selector]       (nếu có HTTP/2; sau khi TLS handshake chọn h2)
    HttpServerCodec       (hoặc HTTP/2 codec được cài theo ALPN)
    BusinessHandler
  TAIL
~~~

`SslHandler` cần đứng trước các decoder/encoder ứng dụng khi nhận traffic TLS. Nếu có SNI, `SniHandler` được đặt ở đầu pipeline và chọn `SslContext` theo hostname ClientHello, sau đó cài `SslHandler` phù hợp; **không** cài một `SslHandler` độc lập song song trước `SniHandler`.

~~~java
// ĐÚNG: đọc snapshot hiện tại tại lúc khởi tạo child Channel.
SslContext context = tlsSnapshots.current().context();
SslHandler sslHandler = context.newHandler(channel.alloc());
sslHandler.setHandshakeTimeoutMillis(10_000);
channel.pipeline().addFirst("tls", sslHandler);

// SAI: tạo một SslHandler toàn cục rồi gắn cho nhiều Channel.
// static final SslHandler SHARED = context.newHandler(...);
~~~

Khi certificate thay đổi, đừng gọi `setCertificate(...)` lên một `SSLEngine` đang handshake hoặc tự sửa private key/KeyManager trong context đang dùng mà không có concurrency contract. Thiết kế dễ kiểm soát nhất là **tạo context mới rồi chuyển reference atomically** cho các Channel mới.

### Vì sao ví dụ mặc định dùng JDK provider?

`SslProvider.JDK` tận dụng JSSE, giảm phức tạp cleanup native reference-counted context trong bài về rotation. Nếu production dùng `SslProvider.OPENSSL` hoặc `OPENSSL_REFCNT` để tăng hiệu năng/tính năng, vòng đời native và retain/release cần xem riêng (phần sau); không được bê nguyên cách thu gom JDK context sang native context.

## 6. Mẫu thiết kế: TLS snapshot + atomic swap

Giả sử server được cấp một bộ PEM gồm:

~~~text
certs/releases/
  release-104/
    fullchain.pem    # Leaf certificate + intermediate certificates.
    privkey.pem      # Khóa riêng của leaf; quyền truy cập giới hạn.
  release-105/
    fullchain.pem
    privkey.pem
~~~

**Điểm thiết kế:** Không chỉnh sửa `fullchain.pem` rồi `privkey.pem` ngay trên cùng đường dẫn đang được đọc; hai file có thể đến từ hai lần phát hành khác nhau. Hãy dùng **versioned directory** chứa một bundle hoàn chỉnh, sau đó cập nhật pointer tới phiên bản mới khi validation thành công.

Ví dụ Java 17/Netty 4.2 dùng một `AtomicReference<TlsSnapshot>`. Mỗi snapshot chứa đủ `generation`, `SslContext` và metadata, tránh race giữa một `AtomicLong` version độc lập và một reference context.

~~~java
import io.netty.buffer.ByteBufAllocator;
import io.netty.handler.ssl.ClientAuth;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;

import javax.net.ssl.SSLException;
import java.nio.file.Path;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

record TlsMaterial(
        Path fullChainPem,
        Path privateKeyPem,
        String keyPassword,
        String releaseId) {
    TlsMaterial {
        Objects.requireNonNull(fullChainPem);
        Objects.requireNonNull(privateKeyPem);
        Objects.requireNonNull(releaseId);
    }
}

record TlsSnapshot(
        long generation,
        String releaseId,
        SslContext context,
        Instant loadedAt) {}

@FunctionalInterface
interface TlsCandidateValidator {
    void verify(TlsMaterial material, SslContext candidate) throws Exception;
}

final class ReloadableTlsContext {
    private final AtomicReference<TlsSnapshot> active;

    ReloadableTlsContext(TlsMaterial initial,
                         TlsCandidateValidator validator) throws Exception {
        SslContext first = build(initial);
        validator.verify(initial, first);
        this.active = new AtomicReference<>(
            new TlsSnapshot(1L, initial.releaseId(), first, Instant.now()));
    }

    TlsSnapshot current() {
        return active.get();
    }

    SslHandler newHandler(ByteBufAllocator allocator) {
        TlsSnapshot snapshot = active.get();
        return snapshot.context().newHandler(allocator);
    }

    // Chạy trên thread quản lý, KHÔNG chạy từ Netty EventLoop.
    synchronized TlsSnapshot rotate(
            TlsMaterial nextMaterial,
            TlsCandidateValidator validator) throws Exception {
        TlsSnapshot old = active.get();

        // Build riêng; candidate chưa thể phục vụ client.
        SslContext candidate = build(nextMaterial);
        validator.verify(nextMaterial, candidate);

        TlsSnapshot next = new TlsSnapshot(
            old.generation() + 1L,
            nextMaterial.releaseId(),
            candidate,
            Instant.now());
        active.set(next); // Điểm công bố duy nhất, atomic.
        return next;
    }

    private static SslContext build(TlsMaterial material)
            throws SSLException {
        return SslContextBuilder
            .forServer(
                material.fullChainPem().toFile(),
                material.privateKeyPem().toFile(),
                material.keyPassword())
            .sslProvider(SslProvider.JDK)
            .protocols("TLSv1.3", "TLSv1.2")
            .clientAuth(ClientAuth.NONE)
            .build();
    }
}
~~~

### Điều gì được bảo đảm?

- `active.get()` là atomic: không nhìn thấy một snapshot được xây dựng nửa chừng.
- `rotate()` được `synchronized` để hai lệnh rotation từ control plane không đè lên generation của nhau.
- Nếu `build` hoặc `validator.verify` ném exception, `active` **không đổi**. Control plane phải ghi metric, cảnh báo và thử lại theo policy; không dừng toàn bộ server vì một phiên bản candidate lỗi.
- Một child Channel đọc snapshot trước lần swap có thể dùng bản cũ; đây là race hợp lệ của **point-in-time selection**. Các Channel đọc sau swap sẽ thấy snapshot mới.
- JDK `SslContext` cũ không bị thay đổi. `SSLEngine`/`SslHandler` đã tạo tiếp tục tồn tại trong connection cũ, không bị cưỡng ép dùng cert mới.

### Điều gì chưa được bảo đảm?

Đây là **lõi hot swap**, chưa bao gồm authorization để gọi `rotate`, nguồn phát hành secret, canary handshake thực, watcher, multi-host SNI hay cluster rollout. `TlsCandidateValidator` là một contract **bắt buộc triển khai**, không nên đưa lambda `(m,c) -> {}` làm "validation" trong production.

Với native `ReferenceCountedOpenSslContext`, không thể chỉ `active.set(next)` và lập tức `release()` old context nếu còn handler hoặc tiến trình tạo handler đang sử dụng nó. Cần giải pháp snapshot lease/reference accounting riêng; ví dụ cố ý dùng `SslProvider.JDK` để tránh bẫy lifetime này.

## 7. Lắp vào ServerBootstrap: new handler ở mỗi Channel

`ReloadableTlsContext` sở hữu snapshot hiện hành ở cấp service. `ChannelInitializer` chỉ nhận nó qua constructor; khi accept connection, initializer tạo **SslHandler mới** cho chính Channel đó.

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslHandler;

import java.nio.charset.StandardCharsets;

final class ReloadableTlsInitializer
        extends ChannelInitializer<SocketChannel> {
    private final ReloadableTlsContext tls;

    ReloadableTlsInitializer(ReloadableTlsContext tls) {
        this.tls = tls;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        TlsSnapshot snapshot = tls.current();
        SslHandler ssl = snapshot.context().newHandler(ch.alloc());
        ssl.setHandshakeTimeoutMillis(10_000);

        ch.pipeline()
            .addLast("tls", ssl)
            .addLast("line", new LineBasedFrameDecoder(8192))
            .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
            .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
            .addLast("echo", new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String request) {
                    ctx.writeAndFlush("OK:" + request + "\n")
                       .addListener(future -> {
                           if (!future.isSuccess()) ctx.close();
                       });
                }

                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    ctx.close();
                }
            });

        ssl.handshakeFuture().addListener(future -> {
            if (future.isSuccess()) {
                // Metric: TLS handshake success theo generation/releaseId.
                recordTlsHandshakeSuccess(snapshot.generation());
            } else {
                // Metric: TLS handshake failure; có thể là client không tin
                // cert, mismatch protocol, timeout hoặc lỗi transport.
                recordTlsHandshakeFailure(
                    snapshot.generation(), future.cause());
                ch.close();
            }
        });
    }

    private static void recordTlsHandshakeSuccess(long generation) {
        // Metric hook của ứng dụng.
    }

    private static void recordTlsHandshakeFailure(
            long generation, Throwable cause) {
        // Metric hook, không ghi secret.
    }
}
~~~

Pipeline minh họa TLS + line-framed echo; không phải HTTP hoặc WebSocket. Khi module dùng HTTP/1.1, HTTP/2 hoặc WebSocket, thay phần codec ứng dụng bằng protocol handlers đúng loại, còn nguyên tắc **`SslHandler` đứng ở đầu** vẫn giữ nguyên.

Ví dụ cấu hình listener Netty 4.2 NIO:

~~~java
EventLoopGroup boss =
    new MultiThreadIoEventLoopGroup(1, NioIoHandler.newFactory());
EventLoopGroup workers =
    new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());

ServerBootstrap server = new ServerBootstrap()
    .group(boss, workers)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 128)
    .childHandler(new ReloadableTlsInitializer(tls));

Channel listener = server.bind("0.0.0.0", 8443)
    .syncUninterruptibly().channel();

// listener.closeFuture().syncUninterruptibly() trên lifecycle thread;
// cuối vòng đời: đóng child Channels, shutdownGracefully cả hai group.
~~~

Các import tương ứng: `ServerBootstrap`, `MultiThreadIoEventLoopGroup`, `NioIoHandler`, `EventLoopGroup`, `ChannelOption`, `NioServerSocketChannel` và `Channel`. Không gọi `syncUninterruptibly()` trong EventLoop; đoạn trên giả định đang ở startup/lifecycle thread.

## 8. Thực hiện reload: chuẩn bị, kiểm thử, công bố

Một entrypoint control plane có thể nhận đường dẫn tới **release immutable** và gọi:

~~~java
// Chạy trên executor quản trị độc lập với EventLoop:
TlsMaterial next = new TlsMaterial(
    Path.of("/secrets/tls/releases/105/fullchain.pem"),
    Path.of("/secrets/tls/releases/105/privkey.pem"),
    null,
    "release-105");

try {
    TlsSnapshot promoted = tls.rotate(next, (material, candidate) -> {
        // Triển khai ngoài EventLoop:
        // 1. Kiểm tra hạn, SAN, chain, trust, cert/key tương ứng.
        // 2. Chạy handshake thực dùng candidate ở listener canary.
        // 3. Verify hostname, ALPN/mTLS policy và fingerprint mong đợi.
        validateAndProbeCandidate(material, candidate);
    });
    logRotationSuccess(promoted.generation(), promoted.releaseId());
} catch (Exception failure) {
    logRotationRejected(failure);
    // Giữ snapshot cũ; không đổi pointer active.
}
~~~

`validateAndProbeCandidate`, `logRotationSuccess` và `logRotationRejected` là hàm của control plane phải triển khai; đoạn này không tuyên bố candidate đã được kiểm chứng nếu validation/probe bỏ trống.

Nếu chỉ xây context nhưng không thử handshake, bạn có thể bỏ sót lỗi như:

- Chain không chứa intermediate cần thiết, client không xây được trust path.
- Leaf không có SAN khớp hostname được client dùng.
- Private key và certificate không cùng cặp (một số lỗi chỉ bộc lộ khi build hoặc handshake).
- CA mới chưa được deploy vào truststore của client.
- TLS protocol/cipher/ALPN không còn tập giao nhau giữa server và các client được hỗ trợ.
- Cert chưa có hiệu lực, đã hết hạn hoặc bị cấp sai Extended Key Usage.
- Hostname trong SNI trỏ nhầm cert của tenant khác.

Khi `rotate` trả success, tất cả Channel **mới chọn snapshot sau thời điểm publish** sẽ dùng version mới. Không cần `ServerBootstrap.bind()` lại và không cần restart EventLoopGroup.

### Không xây context ở EventLoop

Đọc PEM, parse X.509, tạo key managers, kiểm tra chain và gọi endpoint canary có thể tốn CPU/I/O. Đừng thực hiện chúng trong `channelRead()`, `channelActive()` hoặc handler callback. Dùng một executor riêng có giới hạn; chỉ swap `AtomicReference` sau khi candidate sẵn sàng.

~~~java
ExecutorService reloadExecutor = Executors.newSingleThreadExecutor(
    runnable -> new Thread(runnable, "tls-reload"));

// Khi có version mới:
reloadExecutor.execute(() -> {
    try {
        tls.rotate(nextMaterial, validator);
    } catch (Exception failure) {
        reportReloadFailure(failure);
    }
});

// Khi service shutdown: reloadExecutor.shutdown();
~~~

Tránh tự khởi chạy nhiều job reload đè nhau nếu watcher báo liên tiếp. Một executor có hàng đợi **không giới hạn** cũng không lý tưởng; có thể dùng cơ chế coalescing "chỉ giữ revision mới nhất", debounce và queue nhỏ khi quản lý thực tế.

## 9. Existing TLS connections: hot swap không phải re-handshake

Đây là giới hạn quan trọng nhất của rotation.

~~~text
11:59  Client A ---handshake cert v1---> Channel A / SslHandler v1
12:00  admin publishes TlsSnapshot v2
12:01  Client B ---handshake cert v2---> Channel B / SslHandler v2
12:02  Client A continues its existing encrypted session (no new leaf)
~~~

Một Channel đã handshake sẽ tiếp tục dùng TLS session state và traffic keys đang negotiated. Thay `SslContext` không:

- Tự gửi certificate mới trên connection cũ.
- Bắt browser/client xác thực hostname lại ngay trên cùng connection.
- Biến một kết nối mTLS không yêu cầu client cert thành đã xác thực client.
- Cập nhật cipher/version đã negotiated của connection cũ.
- Thu hồi ngay các TLS sessions và session tickets mà peer có thể còn dùng.

Nếu chính sách yêu cầu chỉ cho phép thế hệ chứng chỉ mới sau thời điểm T, có thể:

1. Ngừng nhận request mới trên connection cũ.
2. Gửi thông báo/quy tắc drain ở tầng ứng dụng (ví dụ WebSocket Close 1001; HTTP/2 GOAWAY; HTTP/1.1 `Connection: close` khi phù hợp).
3. Đợi in-flight requests hoàn tất trong deadline, đóng Channel cũ.
4. Ép client reconnect để thực hiện handshake với generation mới.

Với key compromise, không nên chờ kết nối cũ sống nhiều ngày chỉ vì hot swap leaf đã hoàn tất; vận hành cần policy khẩn rõ ràng.

### Quan hệ với TLS 1.3 KeyUpdate

TLS 1.3 KeyUpdate có thể cập nhật **symmetric traffic keys** trong phiên đã kết nối, nhưng không thay thế server certificate/key của lần xác thực ban đầu. Đừng nhầm key update với certificate rotation; muốn peer thấy certificate mới, thường cần một **full handshake mới trên connection mới**.

## 10. Session resumption, session cache và TLS tickets

TLS session resumption giúp client tái sử dụng trạng thái phiên, giảm chi phí handshake. Nhưng nó khiến việc kiểm chứng "new client đã nhận cert mới" phức tạp hơn: **resumed session có thể không truyền lại certificate chain đầy đủ như full handshake**.

| Trường hợp | Điều cần lưu ý |
| --- | --- |
| TLS 1.2 session ID/cache | Có thể resume từ session state cũ nếu cache/peer cho phép. |
| TLS 1.2 session tickets | Ticket do server phát hành có thể vẫn hợp lệ trong thời gian cấu hình. |
| TLS 1.3 PSK/session tickets | Resumption không đồng nghĩa full certificate exchange mới. |
| Cert/key cũ bị compromise | Cần xem xét session cache/ticket keys/PSK lifetime cùng với certificate, không chỉ thay PEM. |
| Probe chứng chỉ mới | Dùng full handshake mới, fresh client context/session cache hoặc test tool tắt resumption thích hợp. |
| Cluster nhiều node | Ticket/session key sharing và certificate generations có thể khiến các node có biểu hiện khác nhau. |

Không khẳng định mọi phiên resumed đều gửi leaf cert mới; cũng không khẳng định Netty/JDK sẽ giữ cache cũ hay xóa cache theo một hành vi duy nhất trên mọi provider. Hãy **đo và test theo provider/configuration thực tế**. Để bảo đảm cert/khóa mới có hiệu lực theo policy nghiêm ngặt, kết hợp rotation với kiểm soát session/tickets và drain connection.

TLS 1.3 `early data` (0-RTT), nếu được hỗ trợ và bật trong stack, có rủi ro replay ở ứng dụng. Rotation không loại bỏ rủi ro này; chỉ cho phép request idempotent/được bảo vệ tương ứng. Không bật một tính năng vì "TLS 1.3 mới hơn" nếu chưa kiểm tra semantics.

## 11. SNI: nhiều hostname, một TCP listener

Một endpoint có thể phục vụ `api.example.com` và `chat.example.com` bằng hai chứng chỉ khác nhau trên cùng port 443. Client gửi SNI hostname trong ClientHello; `SniHandler` của Netty chọn `SslContext` dựa trên mapping.

~~~text
TLS ClientHello SNI=api.example.com
             |
         SniHandler
             |
 AtomicReference<SniSnapshot>
             |
      api.example.com  -> SslContext API v5
      chat.example.com -> SslContext Chat v8
      default          -> SslContext default
             |
      SslHandler phù hợp
             |
   Handshake / application codecs
~~~

Để rotate nhất quán các host, build một **domain mapping mới** rồi atomically swap cả mapping, thay vì thay một số entry của map đang được các EventLoop đọc:

~~~java
import io.netty.handler.ssl.SniHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.util.DomainNameMapping;
import io.netty.util.DomainNameMappingBuilder;
import io.netty.util.Mapping;
import java.util.concurrent.atomic.AtomicReference;

final class ReloadableSniContexts {
    private final AtomicReference<DomainNameMapping<SslContext>> active;

    ReloadableSniContexts(DomainNameMapping<SslContext> initial) {
        active = new AtomicReference<>(initial);
    }

    void promote(DomainNameMapping<SslContext> validated) {
        active.set(validated);
    }

    SniHandler newHandler() {
        Mapping<String, SslContext> lookup =
            hostname -> active.get().map(hostname);
        return new SniHandler(lookup);
    }

    static DomainNameMapping<SslContext> mapping(
            SslContext defaultCtx,
            SslContext apiCtx,
            SslContext chatCtx) {
        return new DomainNameMappingBuilder<SslContext>(defaultCtx)
            .add("api.example.com", apiCtx)
            .add("chat.example.com", chatCtx)
            .build();
    }
}
~~~

Trong child Channel initializer, gắn `newSniHandler` ở **đầu pipeline**; nó thực hiện lựa chọn theo SNI/ClientHello. Không cài cùng lúc một `SslHandler` độc lập ở vị trí trước nó:

~~~java
ch.pipeline().addFirst("sni", reloadableSni.newHandler());
// Sau SNI: cài handler ứng dụng theo negotiated protocol.
~~~

### Các lưu ý bắt buộc với SNI

- SNI hostname là dữ liệu **client khai báo**, không phải bằng chứng định danh client. Dùng SAN validation và auth ở tầng TLS/ứng dụng.
- Domain wildcard, IDN/punycode và hostname casing cần policy rõ ràng; không tự viết regex match domain tùy tiện.
- Khi hostname không có mapping, mapping ví dụ trả về default context; production cần quyết định fallback có an toàn cho multi-tenant hay phải từ chối handshake.
- SNI chỉ chọn cert; HTTP Host/`:authority` vẫn phải validate với routing/tenant policy để tránh domain-fronting hoặc cross-tenant confusion.
- Hỗ trợ SNI và certificate rotation phải đồng bộ với ALPN và trust policy nếu mỗi hostname phục vụ protocol khác nhau.
- Khi dùng native OpenSSL context cho nhiều host, snapshot mapping phải giữ reference của **tất cả context** đến khi không còn ai có thể chọn chúng.

## 12. ALPN: không làm hỏng HTTP/2 khi thay chứng chỉ

ALPN cho phép TLS client/server chọn protocol ứng dụng, thường là `h2` hoặc `http/1.1`. Certificate rotation không nên vô tình bỏ cấu hình ALPN đã hoạt động.

~~~java
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;

SslContext h2Context = SslContextBuilder
    .forServer(chainFile, keyFile, password)
    .sslProvider(SslProvider.JDK)
    .protocols("TLSv1.3", "TLSv1.2")
    .applicationProtocolConfig(new ApplicationProtocolConfig(
        ApplicationProtocolConfig.Protocol.ALPN,
        ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
        ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
        ApplicationProtocolNames.HTTP_2,
        ApplicationProtocolNames.HTTP_1_1))
    .build();
~~~

Đoạn này là một **phần builder** trong cùng hàm build TLS context; các biến `chainFile`, `keyFile`, `password` phải được cung cấp từ bundle đã xác minh, và `SslProvider` phải import từ Netty. Sau `SslHandler`, `ApplicationProtocolNegotiationHandler` chọn pipeline HTTP/2 hoặc HTTP/1.1 theo negotiated ALPN; không gửi HTTP/2 frames trên connection đã negotiated `http/1.1`.

**Kiểm thử rotation với HTTP/2:** probe phải gửi SNI đúng, xác thực cert/hostname, đọc negotiated ALPN và thực sự gửi HTTP/2 preface/request. Handshake TLS success nhưng ALPN rơi về `http/1.1` không đủ để khẳng định service `h2` khỏe mạnh.

Nếu chỉ hỗ trợ h2, chính sách khi ALPN không chọn `h2` phải rõ ràng (fail handshake/close connection theo thiết kế), không lặng lẽ dùng HTTP/1.1 codecs cho HTTP/2 traffic.

## 13. mTLS: server cert và client trust không chung một vòng đời

mTLS buộc cả hai phía xác thực certificate: server cung cấp server cert, đồng thời **server xác thực client cert** dựa trên trust manager/client CA; client xác thực server dựa trên trust anchors của nó.

Ví dụ server bắt buộc client certificate:

~~~java
SslContext mtlsServer = SslContextBuilder
    .forServer(serverChainPem, serverPrivateKeyPem, password)
    .sslProvider(SslProvider.JDK)
    .trustManager(clientCaBundlePem)
    .clientAuth(ClientAuth.REQUIRE)
    .protocols("TLSv1.3", "TLSv1.2")
    .build();
~~~

Ở đây:

- `serverChainPem` + `serverPrivateKeyPem`: chứng chỉ/khóa để **server chứng minh danh tính**.
- `clientCaBundlePem`: CA mà server **tin để xác thực client certificates**.
- `ClientAuth.REQUIRE`: client phải trình chứng chỉ hợp lệ trong handshake; `OPTIONAL` vẫn cần authz policy ở application nếu certificate không bắt buộc.
- `ClientAuth.NONE`: không yêu cầu client certificate; đó là mặc định thường gặp cho TLS server thông thường.

### Thứ tự rotation mTLS an toàn

1. **Stage trust CA mới** trên các server, tạm thời tin cả CA cũ và CA mới nếu chính sách cho phép.
2. Cấp phát client cert mới, cho client rollout/kiểm tra handshake.
3. Theo dõi adoption: bao nhiêu connections đang dùng client cert issuer cũ/mới.
4. Đến deadline, không cho client cert cũ truy cập nữa: gỡ trust anchor cũ, drain/reconnect existing connections.
5. Nếu cần rotation server leaf/CA đồng thời, thực hiện theo đợt nhỏ để tránh cả hai phía cùng mất trust.

Đừng giả định xây lại server `SslContext` với `ClientAuth.REQUIRE` sẽ tái xác thực các session TLS đã handshake trước đó. Mọi thay đổi policy client auth cho connection cũ phải có chiến lược reconnect/re-authentication riêng.

### Client certificate cũng có thể hot rotate

Ở Netty client, `SslContextBuilder.forClient()` dùng `keyManager(clientChain, clientKey)` nếu mTLS; `trustManager(serverCa)` để xác thực server:

~~~java
SslContext clientContext = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .keyManager(clientChainPem, clientKeyPem)
    .trustManager(serverCaPem)
    .protocols("TLSv1.3", "TLSv1.2")
    .build();

SslHandler tlsHandler =
    clientContext.newHandler(ch.alloc(), "api.example.com", 443);
SSLParameters params = tlsHandler.engine().getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
tlsHandler.engine().setSSLParameters(params);
ch.pipeline().addFirst("tls", tlsHandler);
~~~

Hostname verification là bắt buộc cho HTTPS-style endpoints; cấu hình `newHandler(alloc, host, port)` cung cấp peer host cho TLS/SNI/session handling nhưng **không tự thay thế** việc bật endpoint identification phù hợp với provider. Tên đối tác và trust CA cần đến từ policy đã tin cậy, không lấy từ HTTP request chưa được xác thực.

Client có thể có snapshot riêng cho **identity** (client certificate/key) và **trust** (server CA/pins), hoặc gộp cả hai trong một immutable client `SslContext` để publish đồng bộ. Kiểm thử handshake và hostname verification với server thật trước khi đổi trên production.

## 14. Tự động nhận diện version mới: WatchService, poll và secret mounts

Đa số dịch vụ không muốn operator restart process khi chứng chỉ được cấp lại. Tuy nhiên "watch file rồi reload ngay" dễ nạp **nửa bundle**:

~~~text
01. cert-manager / secret agent viết fullchain mới
02. file watcher nhận sự kiện của fullchain
03. ứng dụng reload ngay, nhưng privkey vẫn là bản cũ
04. build/handshake lỗi, hoặc nạp chứng chỉ sai thế hệ
05. privkey mới được cập nhật sau vài mili-giây
~~~

Thiết kế tốt hơn:

~~~text
ACME / Vault / cert-manager / K8s Secret
      |
      v
Stage một release bundle bất biến
      |
      v
Atomic update revision pointer / manifest
      |
      v
Watcher hoặc poll nhận "release-id đã đổi"
      |
      v
Debounce + check version identity
      |
      v
Single TLS reload executor: build → validate → probe → publish
      |
      v
Telemetry + rollback nếu probe sau promotion suy giảm
~~~

### WatchService không phải bằng chứng "file đã hoàn chỉnh"

Java `WatchService` có thể nhận nhiều event, gộp event, mất event trong một số điều kiện; ở Kubernetes projected secrets, dữ liệu có thể được update qua **symlink switch** thay vì ghi trực tiếp lên file mà watcher đang theo dõi. Network filesystems/container mounts cũng có hành vi khác nhau.

Một phương án thực tế:

- Nhà phát hành ghi bundle vào thư mục revision mới và chỉ công bố một **manifest release-id** khi đầy đủ.
- Ứng dụng đọc manifest + file theo cùng revision, không dùng một cặp đường dẫn mutable đang viết dở.
- Watch cả **thư mục/pointer** phù hợp môi trường, hoặc poll revision/hash có chu kỳ được kiểm soát để khắc phục missed event.
- Coalesce các event lặp, bỏ qua revision đang active và tránh cùng lúc chạy nhiều rotation.
- Nếu ứng dụng đọc trong lúc pointer thay đổi, xác minh release-id trước/sau hoặc đọc từ versioned directory đã chốt.
- Giới hạn retry/backoff với jitter; không parse PEM liên tục nhiều nghìn lần khi secret provider bị lỗi.

### Hash/fingerprint cần dùng đúng mục đích

Có thể dùng SHA-256 fingerprint của **leaf certificate** hoặc version ID làm nhãn kiểm toán; tránh log private key hoặc hash của private key làm metric label. Fingerprint của cert đủ cho tình huống "đang phục vụ leaf nào" nhưng **không thể thay thế** việc validate issuer, chain, SAN, EKU, thời gian và trust.

Không để private key trong repository, image Docker, command-line argv hoặc environment biến dài hạn nếu có thể dùng secret store/mount an toàn. Giới hạn quyền đọc (`0400`/`0600` tùy runtime/OS), audit truy cập và xóa tạm file khi không cần nữa. Ghi log chỉ đường dẫn/revision đã được kiểm soát, không dump material.

## 15. Validation trước khi publish: checklist theo thứ tự

Một validator thực tế nên có ít nhất các lớp kiểm tra sau:

| Lớp kiểm tra | Phát hiện lỗi gì? | Cách kiểm chứng |
| --- | --- | --- |
| Định dạng | PEM/DER hỏng, thiếu block, private key bị mã hóa sai. | Parse X.509 + build `SslContext`. |
| Hiệu lực thời gian | Chưa có hiệu lực, đã hết hạn, lệch đồng hồ. | `X509Certificate.checkValidity()` theo trusted clock. |
| Cặp khóa | Leaf không match private key. | Tạo context và thử ký/handshake đầy đủ. |
| X.509 attributes | Sai SAN, EKU `serverAuth`, key usage, algorithm/security bits. | Certificate parser + policy checker. |
| Chain | Thiếu intermediate hoặc thứ tự chain không đúng. | Full handshake với truststore client thật hoặc tương đương. |
| Tên miền | SAN không chứa hostname client kết nối. | Client TLS xác minh endpoint identification. |
| Policy TLS | Version, cipher, sig alg, ALPN không tương thích. | Probe từ client matrix (`h2`, HTTP/1.1, mTLS...). |
| SNI | Mapping host trỏ nhầm leaf hoặc default tenant. | Probe từng hostname với SNI và verify cert. |
| Client-auth trust | Client CA, mTLS bắt buộc, revocation policy. | Probe có/không có client cert + cert từ CA không tin. |
| Availability | Reload đồng thời với accept, timeout và memory pressure. | Canary/integration tests + load test. |

### Kiểm tra hạn chứng chỉ bằng Java

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.time.Duration;
import java.time.Instant;

static X509Certificate checkLeafValidity(Path pem) throws Exception {
    X509Certificate leaf;
    try (InputStream in = Files.newInputStream(pem)) {
        leaf = (X509Certificate) CertificateFactory
            .getInstance("X.509")
            .generateCertificate(in); // Chứng chỉ đầu tiên phải là leaf.
    }
    leaf.checkValidity();
    Duration left = Duration.between(
        Instant.now(), leaf.getNotAfter().toInstant());
    if (left.compareTo(Duration.ofDays(7)) < 0) {
        throw new IllegalStateException(
            "Chứng chỉ còn dưới 7 ngày trước khi hết hạn");
    }
    return leaf;
}
~~~

Ngưỡng **7 ngày** chỉ minh họa chính sách rotation, không phải thông số mặc định của Netty. Với ACME/short-lived cert cần chọn thời điểm cảnh báo/renew phù hợp (ví dụ % vòng đời). `CertificateFactory.generateCertificate` ở đây giả định file PEM đặt **leaf trước**; nếu bundle order khác, hãy parse danh sách và chọn leaf theo policy, không mặc định cert đầu tiên là leaf.

**Đọc X.509 và checkValidity chưa đủ để đánh giá trust.** Phải kiểm chứng chain/hostname/EKU với TLS client thật hoặc PKIX validator phù hợp; cũng phải bảo đảm key pair khớp.

### Kiểm thử song song bản cũ và candidate

Trước khi publish, có thể mở một canary listener trên port loopback dùng **candidate context** (không đụng production listener), rồi kết nối từ client có trust config thật. Probe phải kiểm tra:

1. TLS handshake hoàn tất trong deadline.
2. Peer leaf serial/fingerprint đúng expected revision.
3. Endpoint identification (DNS SAN/hostname) thành công.
4. TLS version/cipher negotiated nằm trong policy.
5. ALPN selected protocol đúng: `h2`, `http/1.1` hoặc custom.
6. Nếu mTLS, client certificate được verify, và client thiếu/không tin cậy bị từ chối.
7. Có thể gửi một request/response ứng dụng đơn giản qua TLS, không chỉ mở socket.

Không nên dùng `trustAll` hoặc bỏ hostname verification khi đánh giá candidate production; test như vậy có thể "PASS" ngay cả khi cert bị cấp sai hoặc CA không tin cậy.

## 16. Rollback, lỗi reload và fail-safe decision

Sau khi publish, mọi new handshake có thể bắt đầu dùng snapshot mới. Nhưng rollback cần phân biệt **cấu hình sai** và **material cũ không còn an toàn**.

| Lỗi | Hành động |
| --- | --- |
| Candidate PEM/parse/key mismatch | Không publish; giữ snapshot cũ nếu còn tin cậy. |
| Candidate không khớp SAN / client không tin CA | Không publish; sửa cert/chain hoặc rollout trust. |
| Một subset client không hỗ trợ TLS policy mới | Dừng rollout, phân tích compatibility; rollback nếu policy cho phép. |
| Snapshot đã publish gây handshake failure tăng | Thực hiện rollback bằng publish một snapshot đã validate, giám sát new handshakes. |
| Old certificate hết hạn | Không rollback về cert hết hạn như giải pháp mặc định; khôi phục bằng cert hợp lệ khác. |
| Old private key bị lộ | Không rollback về compromised key; incident response, revoke/drain/ticket rotation. |
| CA cũ bị distrust | Không dùng lại chain cũ chỉ vì app vẫn chạy với một số client. |
| Agent không thể tải cert mới | Alert sớm trước expiry, retry có backoff, giữ known-good cho đến deadline an toàn. |

### Một invariant hữu ích

> **Chỉ promote snapshot đã xác minh, và chỉ rollback về một snapshot vẫn đáp ứng chính sách bảo mật hiện tại.**

Snapshot `generation` là số thứ tự **promotion nội bộ**; đừng dùng `generation++` làm bằng chứng leaf cert khác. Cùng cert có thể được nạp lại do thay ALPN/trust policy. Lưu cả release ID, SHA-256 fingerprint, expiry và state metadata để audit.

Nếu rollback xảy ra do certificate mismatch, các connections đã handshake bằng candidate lỗi vẫn đang chạy; chỉ swap pointer không chữa chúng. Có thể cần đóng/drain connection gắn với candidate generation, nhất là khi policy bảo mật yêu cầu.

## 17. OpenSSL/native provider: xử lý reference counting

`SslContext` tạo bởi Netty có thể dùng JDK/JSSE hoặc native provider. Không phải mọi provider có cùng lifecycle tài nguyên.

| Provider | Vòng đời chính | Lưu ý khi hot reload |
| --- | --- | --- |
| `SslProvider.JDK` | Java `SSLContext`/`SSLEngine`, GC quản lý các object Java. | Swap immutable snapshot thường dễ nhất; vẫn đóng Channel/threads đúng cách. |
| `SslProvider.OPENSSL` | Native TLS context / objects được Netty quản lý theo implementation. | Cần xem tài liệu provider và version; không tự suy đoán khi nào native memory được giải phóng. |
| `SslProvider.OPENSSL_REFCNT` | Native `ReferenceCountedOpenSslContext` đếm reference. | Cần retain/release an toàn theo owner và ngăn release khi Channel đang tạo handler hoặc handshake còn dùng context. |

### Cạm bẫy nguy hiểm

~~~java
SslContext old = active.getAndSet(newContext);
((ReferenceCounted) old).release(); // KHÔNG làm mù quáng!
~~~

Ngay trước hoặc sau thao tác swap, một EventLoop khác có thể đã đọc `old` nhưng chưa gọi `newHandler`. Nếu context native bị giải phóng lúc đó, tạo engine mới từ reference đã chết sẽ gây lỗi/race. Ngược lại, **không bao giờ release** context native cũ cũng gây memory leak sau nhiều đợt rotation.

Với `OPENSSL_REFCNT`, thiết kế đúng cần một **lease/ref-count ownership protocol**: khi nhận snapshot, reader phải lấy quyền sử dụng an toàn, tạo handler, sau đó giảm lease; retired snapshot chỉ release owner reference khi không còn reader/handler cần giữ context. Trong implementation cụ thể, tham khảo Javadoc của `ReferenceCountedOpenSslContext`, `SslHandler` và release semantics của Netty version đang khóa. Nếu chưa có native ownership design được kiểm chứng, **ưu tiên JDK provider** cho hot reload đầu tiên.

### ByteBuf ownership vẫn giữ nguyên

Cert rotation không xóa quy tắc reference counting của message:

- Inbound `ByteBuf` và outbound `ByteBuf` có ownership riêng của pipeline.
- Một `ByteBuf` đã handoff qua `ctx.writeAndFlush` không được release thêm trong Future listener.
- Ứng dụng phải dọn queue chưa handoff khi Channel đóng hoặc handshake fail.
- `SslHandler` có thể giữ dữ liệu encrypted/handshake pending; đừng tháo nó khỏi pipeline giữa lúc Channel đang chạy chỉ để đổi cert.
- Đóng Channel theo policy rồi giải phóng tài nguyên phù hợp; không tự sửa internal `SSLEngine` buffers.

## 18. Handshake lifecycle, timeout và phân loại lỗi

Sau khi `SslHandler` được thêm vào Channel, TLS handshake diễn ra bất đồng bộ. `handshakeFuture()` báo thành công hoặc thất bại. Ngay cả khi `Channel.isActive()` là `true`, handshake có thể chưa hoàn tất; dữ liệu ứng dụng chưa nên được coi là đã xác thực.

~~~mermaid
sequenceDiagram
    participant Client
    participant Socket as TCP Channel
    participant TLS as SslHandler
    participant App as Business handler
    Client->>Socket: TCP connect
    Socket->>TLS: new SSLEngine from snapshot generation G
    Client->>TLS: ClientHello, SNI/ALPN, key exchange
    TLS-->>TLS: Validate/complete handshake
    alt Handshake success
        TLS-->>App: handshakeFuture success
        Client->>TLS: Encrypted application data
        TLS->>App: Decrypted request
    else Handshake failed / timed out
        TLS-->>App: handshakeFuture failure
        TLS-->>Socket: close
    end
~~~

### Lỗi thường gặp theo nguyên nhân

| Triệu chứng | Khả năng chính | Cách xác minh |
| --- | --- | --- |
| `SSLHandshakeException: PKIX path building failed` ở client | Client không tin CA/thiếu intermediate, không phải Netty "không đọc file". | Truststore/chain của client, certificate path. |
| `No subject alternative DNS name matching ...` | SAN không khớp hostname kết nối. | Leaf SAN và endpoint identification; SNI. |
| `handshake_failure` / `no cipher suites in common` | TLS version/cipher/signature algorithm không giao nhau. | Client matrix, server config, JDK security policy. |
| `bad_certificate` / client certificate required | mTLS cert sai, thiếu hoặc không tin CA. | Server trust manager, client key manager và EKU. |
| `certificate_expired` | Cert hết hạn hoặc đồng hồ sai. | `notAfter`, `notBefore`, NTP/time skew. |
| `unknown_ca` | Chain không được peer tin. | Các CA và intermediate được deploy. |
| Handshake timeout | Network, CPU stall, client treo, incomplete handshake, handshake quá chậm. | Handshake duration, EventLoop latency, timeout. |
| ALPN chọn `http/1.1` thay vì `h2` | Candidate thiếu ALPN config hoặc client không hỗ trợ h2. | `SslHandler.applicationProtocol()`/client negotiated protocol. |
| TLS đóng khi gửi request đầu | Handshake chưa thành công, application pipeline sai protocol hoặc peer đóng. | Lifecycle callback và decoder exception. |
| Một số node dùng leaf mới, node khác vẫn leaf cũ | Rotation chưa phân phối đồng bộ; load balancer trỏ nhiều instance. | Per-instance generation/fingerprint và canary theo từng node. |

### Không leak nguyên nhân nhạy cảm

Log đúng **loại** lỗi, generation, hostname đã chuẩn hóa, Channel ID, protocol/cipher và thời gian handshake. Tránh log PEM/private key, nội dung TLS decrypted nhạy cảm hoặc toàn bộ chứng chỉ client ở mức INFO. Giới hạn cardinality của SNI hostname theo allowlist/domain mapping, không dùng input SNI tùy ý làm metric label.

## 19. Probe thực với JSSE client và hostname verification

`EmbeddedChannel` hữu ích để test pipeline logic và các callback, nhưng không thay thế phép thử **full TLS handshake** với trust/hostname verification. Ví dụ sau kết nối một **canary listener loopback** nhưng vẫn xác thực hostname ứng dụng `api.example.com` và gửi SNI của hostname đó.

~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SNIHostName;
import java.net.Socket;
import java.security.SecureRandom;
import java.security.cert.X509Certificate;
import java.util.List;

public final class TlsProbe {
    static X509Certificate check(
            String remoteAddress, int port, String expectedDnsName)
            throws Exception {
        // Fresh SSLContext để hạn chế tái sử dụng cached TLS sessions cũ.
        SSLContext trustedClient = SSLContext.getInstance("TLS");
        trustedClient.init(null, null, new SecureRandom());

        try (Socket tcp = new Socket(remoteAddress, port);
             SSLSocket ssl = (SSLSocket) trustedClient
                 .getSocketFactory()
                 .createSocket(tcp, expectedDnsName, port, true)) {

            ssl.setSoTimeout(5_000);
            SSLParameters params = ssl.getSSLParameters();
            params.setEndpointIdentificationAlgorithm("HTTPS");
            params.setServerNames(List.of(new SNIHostName(expectedDnsName)));
            params.setApplicationProtocols(
                new String[] { "h2", "http/1.1" });
            ssl.setSSLParameters(params);

            ssl.startHandshake();
            String selected = ssl.getApplicationProtocol();
            if (!"h2".equals(selected) && !"http/1.1".equals(selected)) {
                throw new AssertionError("ALPN unexpected: " + selected);
            }

            X509Certificate leaf =
                (X509Certificate) ssl.getSession().getPeerCertificates()[0];
            leaf.checkValidity();
            return leaf;
        }
    }
}
~~~

**Quan trọng khi dùng probe:**

- Ví dụ trên sử dụng default JVM trust managers (không có `trustAll`), vì thế CA nội bộ/self-signed sẽ bị từ chối trừ khi JVM có truststore tin cậy phù hợp. Với private PKI, khởi tạo `SSLContext` bằng trust managers do ứng dụng quản lý an toàn.
- Nếu service chỉ phục vụ h2, yêu cầu `"h2".equals(selected)` thay vì chấp nhận cả hai.
- `SSLSocket.setSoTimeout` áp dụng cho read operations; muốn kiểm soát **TCP connect timeout**, tạo socket qua `connect(InetSocketAddress, timeout)` trước khi bọc TLS.
- Kết quả `X509Certificate` chứng minh peer gửi leaf ở handshake này; cần so fingerprint/serial/SAN expected release và cân nhắc truststore CA.
- Khi mTLS, probe phải cấu hình client certificate/key; ngược lại phép thử có thể thất bại đúng thiết kế khi server yêu cầu client auth.
- Để test handshake **không phải resumed session**, dùng fresh client `SSLContext` hoặc công cụ test với session resumption bị vô hiệu hóa theo provider.
- Không dùng một probe h2-only rồi kết luận cấu hình HTTP/1.1 hoặc WebSocket cũng đúng: test từng protocol ứng dụng.

### Probe có đủ để xác nhận rotation không?

Chưa. Probe một hostname/port có thể trúng một instance trong load balancer; nếu service chạy nhiều node, cần kiểm tra generation và leaf fingerprint ở **từng node** hoặc từng deployment canary. Đồng thời phải xác minh traffic thật sau promotion, không chỉ certificate field.

## 20. EmbeddedChannel và integration tests nên phân cấp thế nào?

Tách rõ ba lớp kiểm thử để tránh test sai mục tiêu.

### Lớp A — Unit test snapshot

Không cần socket thực. Mục tiêu: khi `build`/`validator` thất bại, `AtomicReference` không đổi; khi thành công, generation tăng một lần; không có state nửa chừng khi nhiều reader cùng gọi `current()`.

~~~java
// Pseudo-assertions trong test harness:
TlsSnapshot before = tls.current();
try {
    tls.rotate(invalidMaterial, (material, candidate) -> {
        throw new IllegalStateException("Candidate rejected by policy");
    });
    throw new AssertionError("Expected validation failure");
} catch (IllegalStateException expected) {
    // Test giữ nguyên generation.
}
if (tls.current() != before) {
    throw new AssertionError("Invalid TLS candidate must not be promoted");
}
~~~

Thử thêm: 50 threads liên tục lấy `tls.current()` trong lúc một thread rotate; tất cả phải thấy **một snapshot đầy đủ**, không thấy generation v2 đi với context v1. Mẫu unit test dùng versioned record làm state atomically.

### Lớp B — EmbeddedChannel pipeline test

Tạo `EmbeddedChannel` chứa `SslHandler` và kiểm tra handler được chèn đầu pipeline, timeout được cấu hình, `SslHandler` được **tạo khác instance cho hai Channel**. Có thể mô phỏng đôi TLS client/server handlers bằng cách chuyển encrypted outbound buffers qua hai EmbeddedChannel, nhưng bài test đó phải xử lý handshake tasks và ref counting chặt chẽ.

Không kết luận chỉ từ việc thêm `SslHandler` vào `EmbeddedChannel` rằng client certificate chain đã đáng tin. `EmbeddedChannel` không có DNS/SNI/PKIX trust tự động nếu bạn chưa thiết lập đầy đủ hai phía.

### Lớp C — TLS integration/canary test

Đây là kiểm thử quyết định có promote candidate hay không:

1. Bind server cục bộ/instance canary với context mới, dùng port riêng hoặc namespace riêng.
2. Tạo **trusted JSSE client** hoặc Netty TLS client với hostname verification.
3. Xác minh certificate leaf serial/fingerprint, SAN/CA chain, protocol/cipher, ALPN và request/response.
4. Với mTLS, kiểm tra cả client cert hợp lệ, thiếu cert, cert hết hạn và CA không tin.
5. Mở một connection sử dụng v1, promote v2, mở connection mới và xác nhận nó thấy v2; v1 vẫn hoạt động cho đến khi bị drain.
6. Tạo candidate hỏng, xác minh active generation không đổi và new handshakes vẫn qua bản known-good.
7. Rollback về generation được phép, xác minh new connections dùng bản rollback; old connections không được tự biến đổi.
8. Chạy lặp lại dưới tải accept đồng thời để bắt race, timeout và native memory leaks.

### Kiểm thử rotation không thể chỉ chạy sau khi expired

Đặt cảnh báo/renew từ **trước** hạn cert; trong test, dùng cert ngắn hạn hoặc clock kiểm soát được, không chờ certificate production hết hạn mới phát hiện bug. Mục tiêu là chứng minh đường đi từ cấp mới tới công bố/rollback hoạt động **khi hệ thống vẫn đang phục vụ traffic**.

## 21. Quan sát generation, chứng chỉ và rủi ro đang tăng

Gợi ý metrics/telemetry:

| Metric / field | Giá trị đo | Cảnh báo |
| --- | --- | --- |
| `tls_active_generation` | Version snapshot hiện hành trên từng instance. | Node lệch generation sau rollout window. |
| `tls_active_cert_not_after_timestamp` | Expiry timestamp của leaf. | Thời gian còn lại dưới ngưỡng. |
| `tls_active_cert_serial` / fingerprint trong metadata | Leaf đang phục vụ, dùng kiểm toán; không dùng label cardinality cao. | Fingerprint không khớp release mong đợi. |
| `tls_reload_attempts_total` | Tổng thử load candidate. | Tăng thất bại liên tục. |
| `tls_reload_failures_total{reason}` | Nhóm lỗi parse/validate/handshake/policy. | Reload failure gần expiry. |
| `tls_reload_duration_seconds` | Thời gian build/validate/probe. | Bất thường hoặc probe chậm. |
| `tls_handshake_success_total` | Handshake success theo instance/generation. | Success rate giảm sau promotion. |
| `tls_handshake_failures_total{cause}` | Lỗi handshake theo cause class đã giới hạn. | Tăng hostname/CA/protocol mismatch. |
| `tls_handshake_duration_seconds` | Latency handshake. | TLS CPU/entropy/client latency tăng. |
| `tls_connections_by_generation` | Số Channel đang sống theo generation. | Connection cũ tồn tại quá deadline drain. |
| `tls_negotiated_protocol` / `tls_alpn_selected` | TLS version và ALPN thực. | Unexpected downgrade hoặc no h2. |
| `tls_mtls_client_issuer_distribution` | Client cert issuer đã chuẩn hóa. | CA cũ còn quá nhiều kết nối. |

### Một sự cố thực tế có thể có hai mặt

`tls_active_generation` trên mọi node đều = 7, nhưng client vẫn báo cert cũ. Nguyên nhân có thể là session resumption, old TCP connections đang sống, CDN/TLS termination ở phía trước, load balancer trỏ nhầm service, hoặc SNI mapping trả default context sai.

Vì vậy, telemetry cần phân biệt:

- **Cert ở TLS termination thực tế**: proxy/CDN/ingress hay ứng dụng Netty?
- **Snapshot hiện hành**: context mà listener sẽ chọn cho connection mới.
- **Đã handshake theo generation nào**: ghi nhận tại thời điểm tạo `SslHandler`.
- **Session có resumption hay không**: nếu provider hỗ trợ metric.
- **Client có thấy đúng leaf/full handshake không**: kiểm tra bên ngoài process.

Một chỉ số duy nhất "TLS config reload success" không đủ để khẳng định khách hàng đã dùng cert mới.

## 22. Runbook đổi chứng chỉ TLS không dừng listener

Runbook sau phù hợp khi ứng dụng **tự terminate TLS bằng Netty**. Nếu TLS kết thúc ở ingress/proxy/CDN thì nơi rotate thật có thể là ingress controller, load balancer hoặc secret store của edge; không thể chỉ sửa `SslContext` trong service backend.

### Trước rotation

1. Xác định TLS termination point, danh sách hostname/SNI, client TLS versions, ALPN và mTLS policy.
2. Kiểm tra leaf serial, fingerprint, SAN, issuer, chain, `notAfter` trên **tất cả production instances**.
3. Chọn deadline: cert còn hiệu lực bao lâu, rollback được bao lâu, có key compromise không?
4. Cấp leaf + key + chain cho release mới; kiểm soát quyền truy cập và giữ material trong secret store/immutable bundle.
5. Xác minh private key match leaf, chain và CA trust từ phía client.
6. Nếu đổi CA, phải rollout trust anchors của client trước hoặc có overlap phù hợp.
7. Chuẩn bị alert/dashboards và rollback target vẫn hợp lệ về bảo mật.

### Trong rotation

1. Stage release bundle trên canary; chạy `build` và validator.
2. Thử full handshake (không dùng `trustAll`), hostname, SNI, TLS versions và ALPN.
3. Kiểm tra mTLS positive/negative test nếu policy yêu cầu.
4. Promote immutable snapshot trên **một instance canary**, không thay toàn cluster cùng lúc.
5. Mở new connections đến đúng instance và xác nhận leaf mới.
6. Theo dõi handshake success/failure, latency và application errors.
7. Nếu canary ổn định, rollout từng nhóm instance; bảo đảm generation hội tụ trước deadline.
8. Theo dõi kết nối cũ; drain/close theo chính sách, đặc biệt với WebSocket/HTTP2 long-lived.

### Sau rotation

1. Kiểm tra tất cả node đã serving đúng fingerprint (full handshake mới).
2. Kiểm tra traffic production thực, không chỉ port TLS mở.
3. Với mTLS/CA rotation, xác nhận các client đã chuyển cert/CA theo kế hoạch.
4. Thu hồi/chặn certificate cũ theo policy; loại bỏ secret material không còn cần.
5. Dọn session cache/tickets/old native contexts an toàn theo provider và incident policy.
6. Ghi audit trail: ai/nguồn nào promote, release ID, time, result, rollback/canary evidence.
7. Cập nhật expiry alert theo leaf mới và lịch renew kế tiếp.

**Tiêu chí thành công:** new full handshakes thấy cert đúng; client được hỗ trợ vẫn xác thực/trao đổi dữ liệu bình thường; active connections được quản lý đúng deadline; không có leak native memory/Channel và không phải restart listener.

## 23. Graceful drain khi certificate cũ cần rời khỏi hệ thống

Hot swap là bước **publish**; drain là bước **hoàn thành migration**. Trong ứng dụng có kết nối lâu dài, chỉ swap pointer có thể để old generation tồn tại hàng giờ hoặc hàng ngày.

Một cơ chế hữu ích là gắn generation vào Channel lúc initializer tạo `SslHandler`:

~~~java
import io.netty.util.AttributeKey;
import io.netty.channel.Channel;

static final AttributeKey<Long> TLS_GENERATION =
    AttributeKey.valueOf("tls.generation");

static void initializeTls(Channel ch, ReloadableTlsContext provider) {
    TlsSnapshot selected = provider.current();
    ch.attr(TLS_GENERATION).set(selected.generation());
    SslHandler tls = selected.context().newHandler(ch.alloc());
    ch.pipeline().addFirst("tls", tls);
}
~~~

Từ đây, có thể theo dõi child Channel qua `ChannelGroup` hoặc connection registry gắn generation. Khi cần retire generation cũ:

~~~text
ACTIVE gen 5: accepts new connections
RETIRED gen 4: no new selection, existing channels still present
  |
  +-- HTTP/1.1: stop keep-alive / trả Connection: close nếu phù hợp
  +-- HTTP/2: GOAWAY, drain streams tới deadline
  +-- WebSocket: ngừng producer, Close(1001), chờ reply/timeout
  +-- Custom TCP: application-level shutdown signal nếu có protocol
  |
  +-- deadline elapsed -> close residual Channels
  |
  +-- all old channels gone -> eligible to retire old resources
~~~

### Không đóng hàng chục nghìn kết nối cùng một thời điểm nếu không khẩn

Mass reconnect có thể gây "thundering herd" trên TLS CPU, authentication backend và downstream services. Với renewal bình thường, drain từng batch, thêm jitter/backoff và respect connection capacity. Với **key compromise**, chính sách an toàn có thể bắt buộc đóng gấp hơn, chấp nhận tradeoff availability.

Nếu Channel đang phục vụ request in-flight, phải phân biệt "không nhận request mới" với "không cho response đang chạy gửi tiếp". Đóng socket cứng ngay giữa write có thể làm mất response; graceful drain cần deadline và termination signal phù hợp protocol.

### Các phần phải dọn riêng

- TLS Channel và handler do Netty sở hữu: đóng Channel/nhận `channelInactive()` theo lifecycle.
- App buffers chưa handoff: giải phóng hoặc hủy task có giới hạn.
- Worker executor riêng: ngừng nhận và shutdown theo policy, không chờ trong EventLoop.
- Cert/key trong file staging: xóa/thu hồi khi không cần và theo chính sách lưu secret.
- Native context: release theo ownership protocol, **sau** khi không còn reader/lease.
- Cache/certificate metadata: xóa phiên bản hết vòng đời, giữ audit log không chứa secret.

## 24. Bảo mật vòng đời private key và chuỗi tin cậy

Certificate rotation là một phần của **key lifecycle management** chứ không chỉ là cập nhật file.

| Rủi ro | Kiểm soát đề xuất |
| --- | --- |
| Private key bị ghi trong git/image/log | Dùng secret store, mount ephemeral, permissions tối thiểu, quét secret. |
| Cert mới nhưng reuse private key đã lộ | Sinh key pair mới, thực thi incident response, revoke cert cũ. |
| Cert bị cấp sai SAN | Validate SAN/hostname trước publish; canary hostname verification. |
| Root/intermediate bị đổi âm thầm | Quản lý trust bundle theo revision và đánh giá chain. |
| CA mới chưa tới client fleet | Deploy trust trước identity; overlap có deadline. |
| Server cert hết hạn do agent không chạy | Expiry alert + dự phòng quy trình cấp bằng tay có kiểm soát. |
| Secret file cập nhật nửa chừng | Versioned immutable bundle + atomic pointer; không reload mỗi file event. |
| Cert/key cũ giữ quá lâu trên disk | Retention policy, xóa an toàn theo storage/secret-store capability. |
| Session tickets vẫn hợp lệ quá lâu sau sự cố | Xem xét session ticket lifetime/keys, drain và reset theo provider. |
| TLS renegotiation bị dùng để cố ép cert mới | Không dựa vào renegotiation; yêu cầu reconnect/full handshake. |
| Downgrade TLS version/cipher | TLS policy rõ ràng, kiểm thử client matrix, cảnh báo negotiated mismatch. |
| SNI và Host routing lệch nhau | Validate hostname/tenant trong application/gateway. |

### Mô hình trust đúng chiều

Đối với HTTPS thông thường:

~~~text
Server presents: leaf + intermediate chain
Client trusts:  root/intermediate anchors theo client truststore
Client verifies: chain + time + SAN hostname + key usage + policy
~~~

Đối với mTLS bổ sung:

~~~text
Client presents: client leaf + chain
Server trusts:   client issuing CA(s) theo server trustManager
Server verifies: client cert chain + validity + EKU + mapping identity/authorization
~~~

**Chứng chỉ client hợp lệ về mặt CA không tự động có quyền truy cập.** Ứng dụng còn cần ánh xạ subject/SAN/SPIFFE ID tới principal, role và authorization policy; truststore chỉ xác nhận **certificate authentication**, không thay thế policy truy cập.

## 25. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân điển hình | Hướng khắc phục |
| --- | --- | --- |
| Ghi file PEM mới nhưng server vẫn trả leaf cũ | `SslContext` được build một lần khi startup và không reload. | Tạo context mới, atomic publish cho Channel mới. |
| Reload thành công nhưng existing WebSockets vẫn thấy trạng thái cũ | Existing `SslHandler` không đổi cert. | Drain/reconnect theo policy, không thay engine giữa phiên. |
| Chỉ một số client lỗi sau rotation | Chain/CA/SAN/ALPN/cipher không phù hợp tập client đó. | Client compatibility matrix, full handshake canary. |
| CA mới làm mTLS khách hàng mất kết nối | Trust CA mới chưa được rollout trước client identity. | Overlap CA có kiểm soát, rollout theo giai đoạn. |
| TLS 1.3 resumption làm khó kiểm chứng cert | Session được resume, không có full cert exchange như mong đợi. | Fresh client context, kiểm tra full handshake và ticket policy. |
| `SSLHandshakeException: PKIX ...` | Client không tin chain mới. | Sửa intermediate/truststore, không dùng trustAll. |
| Handshake timeout tăng ngay sau reload | EventLoop đang build cert, disk I/O hoặc CPU/SSL overload. | Build off EventLoop, canary, giám sát TLS CPU. |
| Memory native tăng sau mỗi rotation | Không release retired OpenSSL ref-counted contexts. | Snapshot lease/refcount protocol hoặc JDK provider. |
| Crash/race khi release context cũ | Premature release khi Channel khác đang tạo `SslHandler` từ snapshot cũ. | Đồng bộ lease trước khi release; không release mù quáng. |
| SNI A nhận cert của tenant B | Mapping update từng entry, fallback/sai hostname. | Atomic mapping snapshot, allowlist, SNI probes. |
| HTTP/2 không lên sau gia hạn cert | ALPN config bị bỏ khỏi context candidate. | Thử negotiated protocol và request h2 trước promote. |
| Một node không reload | Missed file watch event hoặc secret mount đổi symlink. | Poll version ID + watcher, metrics per instance. |
| Reload liên tục dù cert không đổi | Watcher phát nhiều event/không coalesce revision. | Debounce và bỏ qua revision/fingerprint active. |
| Rollback khiến hệ thống dùng key đã lộ | Rollback không kiểm tra security policy hiện tại. | Chỉ rollback về snapshot còn an toàn. |
| Client handshake vẫn thành công dù server cert sai hostname | Client bỏ qua endpoint identification. | Bật hostname verification, dùng SNI đúng. |
| Private key xuất hiện trong logs hoặc heap dump | Dump object/config quá rộng. | Redact, restrict dump access, secret handling. |
| Không thể nói generation nào phục vụ connection | Chỉ log active generation lúc query, không lưu snapshot lúc Channel init. | Gắn generation vào Channel khi tạo `SslHandler`. |
| Bị rớt request sau khi drain | Đóng TCP trước khi hoàn thành request/response. | Áp dụng graceful protocol shutdown, deadline và retry/idempotency. |

## 26. Bài tập thực hành

### Bài 1 — Hot swap chứng chỉ với một listener không restart

Tạo hai bộ certificate chain + private key phục vụ cùng hostname lab (khóa khác nhau). Dùng `ReloadableTlsContext` và `ReloadableTlsInitializer` trong TCP TLS echo server.

Yêu cầu:

1. Startup với release A và xác nhận TLS echo thành công.
2. Mở connection A, ghi lại leaf certificate/fingerprint ở client.
3. Promote release B bằng `rotate` sau khi validator kiểm tra đầy đủ.
4. Mở connection B; xác nhận handshake mới nhận leaf B.
5. Xác nhận listener vẫn cùng port và connection A còn hoạt động cho đến khi chủ động đóng.
6. Chạy phiên bản candidate C lỗi; xác nhận không thay active generation.
7. Đo tỷ lệ handshake success, active generation và thời gian reload.

**Tiêu chí đạt:** đổi cert mà không bind lại port hoặc stop EventLoopGroup; không có Channel dùng context nửa chừng; candidate lỗi không phá existing traffic.

### Bài 2 — TLS certificate SAN/CA/ALPN validation matrix

Chuẩn bị client matrix theo các tình huống:

| Case | Input | Kỳ vọng |
| --- | --- | --- |
| 1 | DNS SAN hợp lệ, CA được tin | TLS handshake thành công. |
| 2 | DNS SAN sai, CA đúng | Hostname verification thất bại. |
| 3 | SAN đúng, CA không tin | PKIX/trust verification thất bại. |
| 4 | Certificate đã hết hạn | Validation/publish bị từ chối. |
| 5 | Cert + private key không match | Build/handshake bị từ chối trước publish. |
| 6 | Client chỉ hỗ trợ protocol bị server loại | Handshake không thành công. |
| 7 | Server yêu cầu h2, candidate thiếu ALPN | Canary h2 phải FAIL. |
| 8 | mTLS server REQUIRE, client không có cert | Handshake mTLS không thành công. |
| 9 | mTLS client đúng cert/CA | Handshake và endpoint authorization đạt. |
| 10 | Session resume được phép sau rotate | Không mặc định kết luận đã nhận leaf mới; dùng full-handshake probe. |

### Bài 3 — SNI nhiều tenant

Dùng `ReloadableSniContexts` để phục vụ hai hostname trên một port. Rotate cert của hostname A nhưng giữ hostname B:

1. Tạo mapping generation 1 gồm hai certificate context.
2. Thực hiện full handshake với SNI A, SNI B và hostname không có mapping.
3. Build mapping mới, chỉ thay context của A và giữ context B.
4. Atomically publish mapping; lặp lại handshake tests.
5. Xác nhận B không mất trust, A thấy cert mới, unknown SNI đi theo policy đúng.
6. Dưới tải song song, xác minh không bao giờ có entry mapping nửa chừng.

### Bài 4 — Mất file event và reload lỗi

Mô phỏng watcher báo thay đổi `fullchain.pem` trước `privkey.pem`. Sau đó thử cập nhật bằng versioned directory và một manifest:

- Không promote một bundle nửa chừng.
- Bỏ qua các event lặp của cùng release ID.
- Khi job reload đang chạy, coalesce để xử lý release mới nhất.
- Nếu secret store tạm thời unreachable, retry có backoff và vẫn alert expiry.
- Nếu hết hạn thật sự, thực thi fail-safe/incident policy thay vì tiếp tục vô thời hạn.

### Bài 5 — Kết nối lâu dài và emergency rotation

Mở 100 WebSocket/TCP TLS connections và giữ chúng sống. Promote release mới; quan sát old generation còn bao nhiêu Channel. Thiết kế:

1. Graceful drain cho renewal bình thường trong 5 phút với jitter.
2. Emergency drain trong trường hợp key bị compromise.
3. Certificate revocation/CA notification.
4. Session tickets/PSK cache handling theo provider.
5. Giám sát reconnect storm, handshake CPU và error budget.

**Không đưa một flow `Thread.sleep` blocking vào EventLoop để thực hiện drain.** Dùng scheduled tasks, Futures và ChannelGroups theo lifecycle.

## 27. Câu hỏi tự đánh giá

1. **Vì sao thay file cert không tự đổi chứng chỉ trên connection cũ?** Vì `SslHandler/SSLEngine` đã được tạo và handshake trước đó; TLS session không tự thay leaf cert.
2. **`SslContext` có dùng chung được không?** Có, để làm factory cho nhiều connection; nhưng không dùng chung **một `SslHandler`** cho nhiều Channel.
3. **Điểm công bố cấu hình mới nên là gì?** Một atomic swap của snapshot bất biến đã validate.
4. **Tại sao generation và context nên nằm chung record?** Để reader không thấy version và context của hai revision khác nhau.
5. **Tại sao build cert không nên chạy trong EventLoop?** Parse key/chain, I/O và probe có thể block/tiêu thụ CPU khiến các Channel cùng EventLoop bị chậm.
6. **Nếu reload lỗi thì làm gì?** Không promote candidate, alert; giữ snapshot known-good nếu còn an toàn.
7. **Nếu private key cũ bị lộ thì có được rollback về nó không?** Không; phải theo incident response, rotate key, revoke và drain/ticket policy.
8. **Session resumption có bảo đảm peer thấy certificate mới không?** Không; cần full handshake test và xem policy tickets/cache.
9. **TLS 1.3 KeyUpdate có thay leaf certificate không?** Không; nó cập nhật traffic keys, không thay xác thực server ban đầu.
10. **SNI mapping có nên sửa từng entry trong map đang phục vụ không?** Không; nên build mapping mới rồi swap atomic.
11. **SNI hostname đã đủ để xác thực client chưa?** Không; SNI chỉ là tên do client khai báo để chọn cert.
12. **ALPN liên quan gì đến cert rotation?** Candidate TLS context phải giữ cấu hình h2/http1; handshake thành công nhưng negotiated protocol sai vẫn là lỗi rollout.
13. **mTLS dùng server cert/key và client truststore cho hai mục đích nào?** Server định danh chính mình và xác thực chứng chỉ client.
14. **Bật `ClientAuth.REQUIRE` có làm existing connections bị authenticate lại không?** Không; cần kết nối/handshake mới hoặc cơ chế re-authentication riêng.
15. **Vì sao watcher event có thể báo sai thời điểm?** Có thể nhận trước khi cert/key được ghi cùng revision; symlink mount và hệ điều hành còn tạo missed/duplicate events.
16. **`SslProvider.OPENSSL_REFCNT` có thể release context cũ ngay sau swap không?** Không nếu còn reader/handler giữ ownership; phải có lease/ref-count protocol.
17. **`handshakeFuture()` báo gì?** Trạng thái handshake của một `SslHandler`/connection, không phải health của toàn cluster.
18. **Vì sao probe phải bật hostname verification?** Để phát hiện cert tin CA nhưng SAN không khớp endpoint.
19. **Đóng 10.000 connections cùng lúc có hại gì?** Tạo reconnect storm, tăng TLS CPU và tải backend.
20. **TLS termination ở ingress thì sửa SslContext backend có thay cert client thấy không?** Thường không; phải rotate nơi kết thúc TLS thật sự.

## 28. Checklist triển khai production

- [ ] Đã xác định đúng TLS termination point và tất cả hostnames/SNI/ports.
- [ ] Có inventory leaf fingerprint/serial/expiry, issuer, chain và owner.
- [ ] Cert/key/chain đặt trong immutable release bundle; không cập nhật nửa file.
- [ ] Private key được bảo vệ bởi secret store và quyền tối thiểu.
- [ ] Có validator format, notBefore/notAfter, SAN, EKU, key match và client trust.
- [ ] Có canary full handshake với hostname verification và ALPN/mTLS test.
- [ ] `SslContext` được build ngoài EventLoop và atomically promote.
- [ ] `SslHandler` là instance mới cho từng child Channel.
- [ ] Snapshot chứa generation, release ID và metadata nhất quán.
- [ ] Candidate lỗi không làm gián đoạn active snapshot.
- [ ] Có chính sách rollback chỉ về material còn an toàn.
- [ ] Existing connections/long-lived streams có drain policy theo deadline.
- [ ] Có thiết kế session resumption/ticket rotation khi cần bảo mật nghiêm ngặt.
- [ ] Native OpenSSL contexts có ownership/release policy đã kiểm thử (nếu dùng).
- [ ] Trust CA/client identity mTLS rollout đúng thứ tự và có overlap khi cần.
- [ ] TLS version/cipher/ALPN không bị thay đổi ngoài ý muốn.
- [ ] Watcher/poller không phụ thuộc vào event duy nhất, có debounce và revision dedupe.
- [ ] Reload trigger được xác thực/ủy quyền, có audit log và rate limit.
- [ ] Metrics per-instance về generation, expiry, handshake errors, ALPN và connections theo version.
- [ ] Test rollback, invalid candidate, concurrent accept và memory leak.
- [ ] Không đọc secret hoặc build context trong pipeline EventLoop.
- [ ] Không ghi private key/token vào log, metric labels hoặc exceptions trả client.

## 29. Tài liệu tham khảo

- [Netty 4.2 — `SslContext`](https://netty.io/4.2/api/io/netty/handler/ssl/SslContext.html): TLS context factory, `newHandler` và provider options.
- [Netty 4.2 — `SslContextBuilder`](https://netty.io/4.2/api/io/netty/handler/ssl/SslContextBuilder.html): server/client certificates, private keys, trust managers, protocols và ALPN.
- [Netty 4.2 — `SslHandler`](https://netty.io/4.2/api/io/netty/handler/ssl/SslHandler.html): handshake Future, timeout, encrypt/decrypt và Channel lifecycle.
- [Netty 4.2 — `SslProvider`](https://netty.io/4.2/api/io/netty/handler/ssl/SslProvider.html): JDK/OpenSSL providers và khả năng native.
- [Netty 4.2 — `ReferenceCountedOpenSslContext`](https://netty.io/4.2/api/io/netty/handler/ssl/ReferenceCountedOpenSslContext.html): native ref-counted context lifetime.
- [Netty 4.2 — `SniHandler`](https://netty.io/4.2/api/io/netty/handler/ssl/SniHandler.html): chọn TLS context theo Server Name Indication.
- [Netty 4.2 — `ApplicationProtocolNegotiationHandler`](https://netty.io/4.2/api/io/netty/handler/ssl/ApplicationProtocolNegotiationHandler.html): lắp application pipeline sau ALPN.
- [Netty 4.2 — `ChannelInitializer`](https://netty.io/4.2/api/io/netty/channel/ChannelInitializer.html) và [`ChannelFuture`](https://netty.io/4.2/api/io/netty/channel/ChannelFuture.html): lifecycle và completion bất đồng bộ.
- [Java 17 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/17/security/java-secure-socket-extension-jsse-reference-guide.html): `SSLContext`, `SSLEngine`, trust/identity managers và TLS sessions.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): handshake, session resumption, KeyUpdate.
- [RFC 6066 — TLS Extensions](https://www.rfc-editor.org/rfc/rfc6066): SNI và các TLS extensions.
- [RFC 7301 — TLS ALPN](https://www.rfc-editor.org/rfc/rfc7301): thương lượng application protocol.
- [RFC 5280 — Internet X.509 PKI](https://www.rfc-editor.org/rfc/rfc5280): certificate fields và path validation.
- [RFC 8555 — ACME](https://www.rfc-editor.org/rfc/rfc8555): giao thức tự động cấp/renew certificate.

> **Ghi nhớ:** Rotation đúng trong Netty là **xây `SslContext` mới → validate đầy đủ → atomic publish cho các Channel mới → quan sát và drain các Channel cũ → thu hồi material/native resources an toàn**. Đừng nghĩ thay file PEM tương đương thay certificate trên mọi kết nối đang chạy, và đừng giải phóng native context cũ khi vẫn có reader/handler sử dụng nó.
