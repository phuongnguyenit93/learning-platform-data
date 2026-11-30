# Tổ chức cấu hình khởi động theo môi trường

Một server Netty có thể sử dụng **cùng mã ứng dụng** trong môi trường phát triển (dev), kiểm thử gần thực tế (staging) và sản xuất (production), nhưng những giá trị khởi động như địa chỉ bind, cổng, TLS, số worker `EventLoop`, giới hạn frame và timeout thường khác nhau. Nếu các giá trị này bị viết cứng trong mã hoặc trộn lẫn với nghiệp vụ, ứng dụng dễ chạy nhầm cổng, mở endpoint không mong muốn, vô tình tắt TLS hoặc thiếu giới hạn tài nguyên khi triển khai.

Trong chương **Khởi tạo ứng dụng** của module `RUNTIME_NETWORK_ENGINE_NETTY`, mục tiêu là tổ chức cấu hình khởi động thành một quy trình **nạp → kiểm tra → tạo tài nguyên → bind → báo sẵn sàng → shutdown**, đồng thời giữ rõ ranh giới giữa trách nhiệm của Netty và chính sách của ứng dụng. Bài học sử dụng TCP server bất đồng bộ làm ví dụ; nguyên tắc tương tự áp dụng cho Netty client, UDP và các transport khác.

## 1. Vì sao cần cấu hình theo môi trường?

Hãy tưởng tượng một server nhận lệnh thiết bị:

- **Dev:** chạy trên laptop, chỉ bind vào `127.0.0.1`, dễ kết nối để debug; TLS có thể được tắt trong thử nghiệm nội bộ.
- **Staging:** chạy trong môi trường tích hợp, có TLS, gần với giới hạn payload và timeout của production; dùng chứng chỉ và hệ thống phụ thuộc của staging.
- **Production:** phải dùng endpoint được kiểm soát, TLS và xác thực theo chính sách, giới hạn kết nối/khung dữ liệu/hàng đợi và giám sát đầy đủ.

Nếu đổi những dòng Java như `.channel(...)`, `.childOption(...)` hoặc `SslHandler` bằng cách chỉnh tay mỗi khi deploy, hai bản triển khai có thể chạy **mã nguồn khác nhau**. Mục tiêu tốt hơn là xây cùng artifact rồi cung cấp bộ cấu hình tương ứng cho từng môi trường, kiểm tra nó trước khi server chấp nhận kết nối.

**Cần phân biệt:** “cấu hình theo môi trường” không có nghĩa dev được bỏ qua mọi kiểm soát. Dev có thể dùng endpoint và credentials thử nghiệm, nhưng bộ giải mã frame, quy tắc message và các kiểm tra dữ liệu đầu vào vẫn phải nhất quán với hợp đồng giao thức.

## 2. Phân loại cấu hình trước khi triển khai

| Nhóm | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| Danh tính môi trường | `NETTY_PROFILE=dev/stage/prod` | Chọn giá trị mặc định hợp lý và các ràng buộc bảo mật |
| Địa chỉ lắng nghe | `NETTY_BIND_HOST`, `NETTY_PORT` | Server lắng nghe ở đâu, chỉ loopback hay qua interface mạng |
| Transport & concurrency | NIO/epoll/kqueue, boss/worker threads | Cách EventLoop quản lý kết nối; phụ thuộc nền tảng và tải |
| Socket parent | `SO_BACKLOG` | Điều chỉnh hàng đợi chờ accept của listening channel |
| Socket child | `TCP_NODELAY`, `SO_KEEPALIVE` | Hành vi trên các kết nối TCP được accept |
| Protocol & memory | Max payload/frame, encoder/decoder, charset | Chống payload quá lớn, tách đúng thông điệp |
| Flow control | `WriteBufferWaterMark`, quota in-flight, `AUTO_READ` | Giới hạn dữ liệu đang chờ và phản ứng với peer chậm |
| Timeout | Read idle, TLS handshake, thời hạn xử lý nghiệp vụ | Ngăn tài nguyên bị giữ vô hạn, có chính sách khi quá hạn |
| TLS & identity | Có TLS hay không, cert/key, trust, mTLS | Bảo mật kênh và cách xác nhận peer |
| Quan sát & vận hành | Log level, metric labels, readiness, shutdown timeout | Xác định ứng dụng vận hành ổn định và chẩn đoán được |

Có ba nguyên tắc quan trọng:

1. **Tách giá trị và cơ chế.** `ServerBootstrap` dùng các giá trị đã được nạp và xác minh; bản thân nó không nên tự đọc hàng chục biến môi trường rải rác.
2. **Nhất quán theo môi trường.** Một cấu hình staging tốt phải kiểm tra giao thức và giới hạn tài nguyên giống production, trừ các khác biệt được định nghĩa rõ.
3. **Không nhúng bí mật vào mã.** Private key, mật khẩu khóa, token hay thông tin kết nối dịch vụ nên được cung cấp qua cơ chế quản lý secret phù hợp, thường ở dạng file mount/keystore hoặc nguồn secret được cấp quyền riêng.

### Ma trận gợi ý dev, staging và production

| Thuộc tính | Dev | Staging | Production |
| --- | --- | --- | --- |
| Bind host | `127.0.0.1` | Interface nội bộ hoặc sau ingress | Interface được phép bởi mạng và firewall |
| TCP port | `9000` | `9443` | `8443` (ví dụ; có thể khác) |
| TLS tại Netty | Có thể tắt cho thử nghiệm cục bộ | Bắt buộc theo chính sách ví dụ | Bắt buộc theo chính sách ví dụ |
| Chứng chỉ | Chứng chỉ dev nếu bật TLS | Secret của staging | Secret do hệ thống quản lý khóa/cert cấp |
| Worker threads | Ít để dễ quan sát | Theo cấu hình gần production | Điều chỉnh theo CPU và phép đo tải |
| Frame tối đa | Giống hợp đồng giao thức | Giống production | Giống staging, có giới hạn chặt |
| Read idle timeout | Cho phép debug hợp lý | Gần production | Phù hợp giao thức và heartbeat |
| Backpressure | Có watermark và giới hạn queue | Kiểm thử peer chậm | Giám sát và phản ứng với tải thật |
| Logging | Chi tiết nhưng tránh secret | Đủ để điều tra lỗi | Structured log/metric/tracing và hạn chế dữ liệu nhạy cảm |

Các con số cổng và thread là **ví dụ thiết kế**, không phải giá trị bắt buộc của Netty. Quan trọng là profile được khai báo rõ, giá trị có chủ sở hữu và thay đổi qua quy trình triển khai có kiểm soát. Nếu tổ chức kết thúc TLS tại một ingress/proxy tin cậy thay vì trong ứng dụng, cần thiết kế riêng ranh giới tin cậy và cấu hình nội bộ; ví dụ Java trong bài **chủ động bắt buộc TLS ở Netty cho staging/production**.

## 3. Nguồn cấu hình và thứ tự ưu tiên

Một cách đơn giản, dễ kiểm tra trong container là đọc từ **environment variables của process**:

~~~text
                        Deployment / Process
                  (dev, staging hoặc production)
                                 │
                   Environment variables
                                 │
                                 ▼
                    ServerSettings.load()
                    - parse kiểu dữ liệu
                    - kiểm tra tương quan
                    - fail fast nếu sai
                                 │
                                 ▼
                        Validated settings
                                 │
                 ┌───────────────┴───────────────┐
                 ▼                               ▼
          SslContext (nếu bật)          EventLoopGroups
                 │                               │
                 └───────────────┬───────────────┘
                                 ▼
                     ServerBootstrap + pipeline
                                 │
                             bind()
                                 │
                   ChannelFuture thành công
                                 │
                 Ready ở mức listening socket
~~~

Có nhiều hệ thống cấu hình khác: file YAML/JSON, JVM system properties, environment variables, config service hay secret manager. Không bắt buộc chọn một cách duy nhất, nhưng **thứ tự ưu tiên phải cố định và được công bố**, chẳng hạn: mặc định an toàn → cấu hình profile → cấu hình deployment → secret do nền tảng cung cấp. Đừng để hai nguồn cấu hình âm thầm ghi đè nhau theo thứ tự tình cờ.

Trong ví dụ dưới đây, ta chọn chính sách tối giản và dễ tái lập: **giá trị mặc định có điều kiện theo profile, sau đó environment variable ghi đè**. Không đọc file `.env` tự động; muốn dùng file đó khi chạy cục bộ cần công cụ triển khai nạp các biến vào process trước. Khi JVM đã chạy, việc sửa file cấu hình bên ngoài không tự làm `ServerBootstrap` thay đổi; hot reload phải được thiết kế riêng.

### Một tập biến cấu hình cụ thể

| Biến | Vai trò | Giá trị dev mặc định trong ví dụ |
| --- | --- | --- |
| `NETTY_PROFILE` | `dev`, `stage` hoặc `prod` | `dev` |
| `NETTY_BIND_HOST` | Địa chỉ/interface lắng nghe | `127.0.0.1` |
| `NETTY_PORT` | TCP port | `9000` |
| `NETTY_TLS_ENABLED` | Bật/tắt TLS | `false` trong dev; `true` ở stage/prod |
| `NETTY_TLS_CERT_FILE` | Đường dẫn file PEM certificate chain | Rỗng nếu không bật TLS |
| `NETTY_TLS_KEY_FILE` | Đường dẫn file PEM private key | Rỗng nếu không bật TLS |
| `NETTY_BOSS_THREADS` | Số EventLoop xử lý accept | `1` |
| `NETTY_WORKER_THREADS` | Số worker EventLoop | Giá trị nhỏ có giới hạn theo CPU |
| `NETTY_BACKLOG` | `SO_BACKLOG` của parent channel | `256` |
| `NETTY_MAX_PAYLOAD_BYTES` | Giới hạn byte mỗi frame payload | `65536` |
| `NETTY_READ_IDLE_SECONDS` | Giới hạn không nhận dữ liệu ứng dụng | `60` |
| `NETTY_WRITE_LOW_BYTES` | Watermark thấp của pending outbound | `32768` |
| `NETTY_WRITE_HIGH_BYTES` | Watermark cao | `65536` |

**Ràng buộc ví dụ:** stage/prod phải khai báo `NETTY_BIND_HOST` và `NETTY_PORT` rõ ràng; TLS không được tắt; đường dẫn cert/key phải tồn tại và đọc được; port phải nằm trong khoảng 1–65535; kích thước frame và số thread phải hợp lệ; watermark thấp phải nhỏ hơn watermark cao. Những điều kiện này cần được kiểm tra **trước khi bind**, để lỗi cấu hình không biến thành sự cố chỉ xuất hiện sau khi có client.

## 4. Nạp cấu hình thành kiểu dữ liệu bất biến và fail fast

Thay vì gọi `System.getenv("...")` trực tiếp trong từng `ChannelInitializer`, hãy nạp cấu hình **một lần** lúc khởi động, parse kiểu số/boolean/enum, kiểm tra tất cả điều kiện liên quan, sau đó truyền một object bất biến vào phần tạo Netty.

Ví dụ dùng **Java 17+** (với `record`) và Netty 4.x. `Settings.from(Map<String,String>)` có thể kiểm thử bằng dữ liệu giả; `System.getenv()` chỉ được dùng tại điểm vào ứng dụng.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Map;

public final class NettySettings {
    public enum Profile { DEV, STAGE, PROD }

    public record Settings(
            Profile profile,
            String bindHost,
            int port,
            boolean tlsEnabled,
            Path certFile,
            Path keyFile,
            int bossThreads,
            int workerThreads,
            int backlog,
            int maxPayloadBytes,
            int readIdleSeconds,
            int writeLowBytes,
            int writeHighBytes) {

        public static Settings from(Map<String, String> vars) {
            Profile profile = Profile.valueOf(
                    value(vars, "NETTY_PROFILE", "dev")
                            .toUpperCase(Locale.ROOT));

            // Không âm thầm bind public ở stage/prod.
            String host = value(vars, "NETTY_BIND_HOST",
                    profile == Profile.DEV ? "127.0.0.1" : "");
            String portText = value(vars, "NETTY_PORT",
                    profile == Profile.DEV ? "9000" : "");

            int port = parseInt("NETTY_PORT", portText);
            boolean tls = parseBoolean(vars, "NETTY_TLS_ENABLED",
                    profile != Profile.DEV);

            int bosses = intValue(vars, "NETTY_BOSS_THREADS", 1);
            int workers = intValue(vars, "NETTY_WORKER_THREADS",
                    Math.max(2, Math.min(8,
                            Runtime.getRuntime().availableProcessors())));
            int backlog = intValue(vars, "NETTY_BACKLOG", 256);
            int maxPayload = intValue(vars, "NETTY_MAX_PAYLOAD_BYTES",
                    64 * 1024);
            int readIdle = intValue(vars, "NETTY_READ_IDLE_SECONDS", 60);
            int low = intValue(vars, "NETTY_WRITE_LOW_BYTES", 32 * 1024);
            int high = intValue(vars, "NETTY_WRITE_HIGH_BYTES", 64 * 1024);

            if (host.isBlank() || port < 1 || port > 65535) {
                throw new IllegalArgumentException(
                        "NETTY_BIND_HOST/NETTY_PORT không hợp lệ");
            }
            if (bosses < 1 || workers < 1 || backlog < 1
                    || maxPayload < 1 || maxPayload > 16 * 1024 * 1024
                    || readIdle < 1 || low < 0 || high <= low) {
                throw new IllegalArgumentException(
                        "Thread, frame, idle hoặc watermark không hợp lệ");
            }
            if (profile != Profile.DEV && !tls) {
                throw new IllegalArgumentException(
                        "STAGE/PROD bắt buộc bật TLS trong chính sách ví dụ");
            }

            Path cert = null;
            Path key = null;
            if (tls) {
                String certName = value(vars, "NETTY_TLS_CERT_FILE", "");
                String keyName = value(vars, "NETTY_TLS_KEY_FILE", "");

                if (certName.isBlank() || keyName.isBlank()) {
                    throw new IllegalArgumentException(
                            "Bật TLS phải cung cấp cả PEM cert và key");
                }
                cert = Path.of(certName);
                key = Path.of(keyName);
                if (!Files.isRegularFile(cert) || !Files.isReadable(cert)
                        || !Files.isRegularFile(key)
                        || !Files.isReadable(key)) {
                    throw new IllegalArgumentException(
                            "File TLS không tồn tại hoặc không thể đọc");
                }
            }

            return new Settings(profile, host, port, tls, cert, key,
                    bosses, workers, backlog, maxPayload, readIdle,
                    low, high);
        }

        private static String value(Map<String, String> vars,
                String key, String fallback) {
            String value = vars.get(key);
            return value == null ? fallback : value.trim();
        }

        private static int intValue(Map<String, String> vars,
                String key, int fallback) {
            return parseInt(key, value(vars, key,
                    Integer.toString(fallback)));
        }

        private static int parseInt(String key, String text) {
            try {
                return Integer.parseInt(text);
            } catch (NumberFormatException e) {
                throw new IllegalArgumentException(
                        key + " phải là số nguyên", e);
            }
        }

        private static boolean parseBoolean(Map<String, String> vars,
                String key, boolean fallback) {
            String raw = value(vars, key,
                    Boolean.toString(fallback)).toLowerCase(Locale.ROOT);
            return switch (raw) {
                case "true" -> true;
                case "false" -> false;
                default -> throw new IllegalArgumentException(
                        key + " phải là true hoặc false");
            };
        }
    }
}
~~~

**Vì sao thiết kế như vậy?** Cấu hình bất biến giảm nguy cơ một connection nhận giới hạn A còn connection khác nhận giới hạn B do biến toàn cục bị thay đổi giữa lúc khởi chạy. Các lỗi như `NETTY_PORT=abc`, `NETTY_WRITE_LOW_BYTES` lớn hơn ngưỡng cao hoặc stage tắt TLS sẽ ném lỗi sớm, trước khi server công bố sẵn sàng.

Việc kiểm tra file tồn tại/đọc được chưa đủ để chứng minh certificate khớp private key hay chain đáng tin; bước tạo `SslContext` tiếp theo sẽ xác thực thêm định dạng và khả năng sử dụng. Với private key được mã hóa, keystore hoặc secret manager, cần cách nạp khóa phù hợp; mẫu trên giả định PEM key có thể đọc trực tiếp và **không log nội dung secret**.

## 5. Áp dụng Settings vào ServerBootstrap và child pipeline

Sau khi `Settings.from(System.getenv())` thành công, ứng dụng có thể khởi tạo một bộ Netty nhất quán với cấu hình đã xác minh. Ví dụ dưới đây dùng `NioEventLoopGroup` và `NioServerSocketChannel`, giao thức TCP **4-byte big-endian length-prefix + UTF-8 payload**. Server nhận `PING` và trả `PONG`. Đây là demo giao thức để tập trung vào bootstrap; production cần auth, authorization, logging phù hợp và kiểm soát request in-flight.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class ConfigurableNettyServer {
    public static void main(String[] args) throws Exception {
        // Fail fast trước khi tạo socket hoặc báo service ready.
        NettySettings.Settings cfg =
                NettySettings.Settings.from(System.getenv());

        // SslContext dùng chung; mỗi child tạo một SslHandler riêng.
        SslContext tlsContext = cfg.tlsEnabled()
                ? SslContextBuilder.forServer(
                        cfg.certFile().toFile(),
                        cfg.keyFile().toFile()).build()
                : null;

        EventLoopGroup bosses = new NioEventLoopGroup(cfg.bossThreads());
        EventLoopGroup workers = new NioEventLoopGroup(cfg.workerThreads());

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bosses, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, cfg.backlog())
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                        new WriteBufferWaterMark(
                                cfg.writeLowBytes(), cfg.writeHighBytes()))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        configurePipeline(ch.pipeline(), cfg, tlsContext);
                    }
                });

            Channel listening = bootstrap.bind(
                    new InetSocketAddress(cfg.bindHost(), cfg.port()))
                    .sync() // Chỉ chặn main thread.
                    .channel();

            // Không in private key, token hay secret vào log.
            System.out.printf("profile=%s host=%s port=%d tls=%b%n",
                    cfg.profile(), cfg.bindHost(), cfg.port(),
                    cfg.tlsEnabled());

            // Demo đợi đến khi listening Channel bị đóng.
            listening.closeFuture().sync();
        } finally {
            bosses.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    static void configurePipeline(ChannelPipeline p,
            NettySettings.Settings cfg, SslContext tlsContext) {
        if (tlsContext != null) {
            p.addLast("tls",
                    tlsContext.newHandler(p.channel().alloc()));
        }

        // Idle theo dữ liệu ứng dụng đã đi qua SslHandler nếu bật TLS.
        p.addLast("readIdle", new IdleStateHandler(
                cfg.readIdleSeconds(), 0, 0));

        // Frame = 4 byte length + payload (không gồm 4 byte header).
        p.addLast("frameDecoder", new LengthFieldBasedFrameDecoder(
                cfg.maxPayloadBytes() + 4, 0, 4, 0, 4));

        // Outbound: CommandHandler gửi ByteBuf payload.
        p.addLast("frameEncoder", new LengthFieldPrepender(4));
        p.addLast("command", new CommandHandler());
    }

    static final class CommandHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf payload) {
            // Đã có frame decoder giới hạn độ dài.
            String command = payload.toString(StandardCharsets.UTF_8);
            String response = "PING".equals(command)
                    ? "PONG" : "ERR:UNKNOWN_COMMAND";

            ctx.writeAndFlush(
                    Unpooled.copiedBuffer(
                            response, StandardCharsets.UTF_8))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            // SimpleChannelInboundHandler mặc định tự release payload.
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object event) throws Exception {
            if (event instanceof IdleStateEvent idle
                    && idle.state() == IdleState.READER_IDLE) {
                ctx.close();
                return;
            }
            super.userEventTriggered(ctx, event);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Thực tế cần log có ngữ cảnh; lỗi decode/TLS cần xử lý riêng.
            ctx.close();
        }
    }
}
~~~

Vì `CommandHandler` gọi `ctx.writeAndFlush(ByteBuf)`, outbound event bắt đầu từ handler đó và đi ngược qua `LengthFieldPrepender`, rồi `SslHandler` nếu có. Client phải dùng **cùng wire protocol**; một TCP `write` không phải một message. `LengthFieldBasedFrameDecoder` chỉ phát payload khi đã đủ byte, đồng thời chặn các frame vượt `maxFrameLength`.

Về vòng đời `ByteBuf`, `SimpleChannelInboundHandler<ByteBuf>` mặc định giải phóng message đầu vào sau `channelRead0()`. Buffer mới được giao cho `writeAndFlush()` sẽ do chuỗi outbound quản lý; ứng dụng không release lại ngay sau lệnh gửi. Nếu cần giữ dữ liệu sang task bất đồng bộ, phải quy định rõ ownership và `retain()/release()` cân bằng.

Lưu ý `IdleStateHandler` ở đây đóng kết nối sau thời gian **không có dữ liệu inbound**. Đó là một chính sách minh họa, không phù hợp mọi giao thức: client có thể gửi heartbeat thưa hơn timeout hoặc xử lý lâu giữa hai request. Trong production, hãy thiết kế timeout/heartbeat/close theo hợp đồng và chỉ số thực tế.

## 6. Tại sao mỗi lựa chọn cấu hình gắn với đúng cấp?

| Giá trị | Nơi dùng trong ví dụ | Lý do |
| --- | --- | --- |
| `bossThreads` | `new NioEventLoopGroup(...)` của bosses | Điều phối listening/accept, không phải một thread trên một client |
| `workerThreads` | Worker `NioEventLoopGroup` | I/O nhiều child, handler ngắn và không blocking |
| `backlog` | `option(SO_BACKLOG, ...)` | Thuộc listening/parent channel |
| `writeLowBytes / writeHighBytes` | `childOption(WRITE_BUFFER_WATER_MARK, ...)` | Thuộc từng kết nối TCP |
| `maxPayloadBytes` | Tạo `LengthFieldBasedFrameDecoder` trong `childHandler` | Mỗi child có decoder và trạng thái frame riêng |
| `readIdleSeconds` | `IdleStateHandler` mỗi child | Theo dõi hành vi nhận dữ liệu cho mỗi kết nối |
| `tlsContext` | `SslContext` tạo một lần; `SslHandler` tạo cho mỗi child | TLS state/handshake độc lập theo connection |
| `bindHost / port` | `bootstrap.bind(...)` | Địa chỉ listening socket |
| Profile và chính sách | `Settings.from(...)` trước bootstrap | Fail fast; tránh có một phần server mở cổng bằng cấu hình sai |

**`option(...)` và `childOption(...)` không hoán đổi cho nhau.** `SO_BACKLOG` thuộc listening socket, còn `TCP_NODELAY`, `SO_KEEPALIVE` và write-buffer watermark thuộc các socket kết nối đã accept.

**`handler(...)` và `childHandler(...)` cũng khác nhau:** `handler(...)` gắn với parent channel và thường dùng quan sát vòng đời accept; `childHandler(...)` khởi tạo pipeline cho từng client. Đặt decoder của mỗi kết nối vào parent sẽ không giải mã được payload ứng dụng từ các child.

## 7. Tách cấu hình transport và chính sách nghiệp vụ

Một cách tổ chức dễ bảo trì khi ứng dụng lớn hơn:

~~~text
Config source
  └── Environment/Profile + Secrets
           │
           ▼
      ServerSettings  (validated, immutable)
           │
           ├── TLS configuration
           ├── Netty transport settings
           ├── Protocol limits
           └── App runtime policies
                    │
                    ▼
               ServerFactory
                    │
          ┌─────────┴──────────┐
          ▼                    ▼
      Bootstrap            PipelineFactory
          │                    │
      Listening           Each child Channel
          │                    │
          └──────────┬─────────┘
                     ▼
                 Business service
~~~

Trong mã nguồn thực tế, `Settings` có thể tách thành các record `TransportSettings`, `TlsSettings`, `ProtocolSettings` và `BusinessLimits`. Tuy nhiên, chỉ chia lớp khi giúp kiểm tra rõ hơn; tránh tạo quá nhiều abstraction cho ứng dụng nhỏ.

Các phần cần được quản lý theo **chính sách** riêng:

- **EventLoop:** số thread không tự giải quyết truy vấn database đồng bộ. Handler phải tránh chặn; tác vụ nặng phải chuyển sang executor có giới hạn hoặc API async.
- **Backpressure:** `WriteBufferWaterMark` chỉ đưa ra trạng thái `Channel.isWritable()` và sự kiện `channelWritabilityChanged()`. Ứng dụng phải điều tiết nguồn gửi, hàng đợi in-flight và khả năng phục hồi khi writable trở lại.
- **Authentication/authorization:** bật TLS không đồng nghĩa đã xác thực tài khoản hoặc phân quyền lệnh. Với mTLS, còn cần trust manager và ánh xạ danh tính chứng chỉ thành quyền ứng dụng.
- **Timeout:** phân biệt connect timeout của **client** (`CONNECT_TIMEOUT_MILLIS`), read idle của child server, TLS handshake timeout và timeout nghiệp vụ. Không áp dụng client connect timeout như một giới hạn accept của `ServerBootstrap`.
- **Giao thức:** các giới hạn payload/encoding/version phải tương thích client-server, không nên thay ngẫu nhiên theo profile nếu điều đó làm đổi wire format.
- **Retry:** Netty không tự hiểu idempotency. Khởi động lại server hay client reconnect có thể khiến request được gửi lại; ứng dụng phải quy định cách chống xử lý trùng.

## 8. Bảo mật cấu hình khi đưa lên staging/production

Một số lỗi khởi động chỉ xuất hiện khi chuyển môi trường:

1. **Trỏ sai key/certificate:** tạo `SslContext` thất bại hoặc TLS handshake của client không thành công. Cần xác thực tệp và quan sát handshake failure, nhưng không log private key.
2. **Bật cổng trên `0.0.0.0` không chủ ý:** điều này bind mọi IPv4 interface phù hợp. Phải kiểm soát ingress, firewall và xác thực, không chỉ dựa vào việc có TLS.
3. **Dùng cert dev ở production:** cần quản lý vòng đời cấp phát, rotation, revoke và trust đúng môi trường.
4. **Đưa secret vào repository hoặc log startup:** biến môi trường có thể bị lộ qua hệ thống debug/process inspection tùy nền tảng; secret mount, keystore, quyền đọc file hạn chế thường phù hợp hơn khi có hỗ trợ.
5. **Cố tắt TLS vì debug:** không cho profile production âm thầm hạ chuẩn bảo mật. Đoạn `Settings` cố tình từ chối `NETTY_TLS_ENABLED=false` khi `STAGE/PROD`.
6. **Cho rằng TLS hoàn tất sau bind:** `bind()` thành công chỉ chứng minh listening channel hoạt động; TLS handshake xảy ra trên **từng child connection** và có thể thất bại độc lập.

Với chứng chỉ/khóa được thay trong filesystem, `SslContext` đã tạo không tự động đổi theo file mới trong ví dụ này. Cần quy trình **tạo lại context một cách an toàn hoặc triển khai lại instance**, đồng thời tính tới các kết nối đang hoạt động. Không cập nhật TLS state một cách tùy tiện giữa callback của nhiều EventLoop.

## 9. Kiểm thử cấu hình và pipeline tách biệt

Khi cấu hình được nạp thành dữ liệu bất biến, có thể kiểm thử rất nhiều lỗi **không cần mở cổng TCP**.

### 9.1. Kiểm thử fail fast của profile

~~~java
import org.junit.jupiter.api.Test;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;

class NettySettingsTest {

    @Test
    void devMacDinhChiBindLoopback() {
        NettySettings.Settings cfg =
                NettySettings.Settings.from(Map.of("NETTY_PROFILE", "dev"));

        assertEquals("127.0.0.1", cfg.bindHost());
        assertEquals(9000, cfg.port());
        assertFalse(cfg.tlsEnabled());
    }

    @Test
    void productionKhongDuocTatTls() {
        Map<String, String> vars = Map.of(
                "NETTY_PROFILE", "prod",
                "NETTY_BIND_HOST", "127.0.0.1",
                "NETTY_PORT", "8443",
                "NETTY_TLS_ENABLED", "false");

        assertThrows(IllegalArgumentException.class,
                () -> NettySettings.Settings.from(vars));
    }

    @Test
    void watermarkCaoPhaiLonHonThap() {
        assertThrows(IllegalArgumentException.class,
                () -> NettySettings.Settings.from(Map.of(
                        "NETTY_PROFILE", "dev",
                        "NETTY_WRITE_LOW_BYTES", "1024",
                        "NETTY_WRITE_HIGH_BYTES", "512")));
    }
}
~~~

Test này xác nhận **chính sách cấu hình**. Nó không khởi tạo `EventLoopGroup`, không cần cert thật và không gọi `bind()`, nên chạy nhanh và ổn định.

### 9.2. Kiểm thử pipeline bằng EmbeddedChannel

`EmbeddedChannel` cho phép mô phỏng các mảnh byte của TCP đưa vào decoder và kiểm tra dữ liệu outbound do handler tạo ra. Test sau tách **logic protocol** khỏi TLS/socket thật:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ConfigurableNettyServerTest {
    @Test
    void frameBiChiaNhoVanTraLoiTheoLengthPrefix() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        64 * 1024 + 4, 0, 4, 0, 4),
                new LengthFieldPrepender(4),
                new ConfigurableNettyServer.CommandHandler());

        try {
            // 00 00 00 04 50 49 4E 47 = length 4 + "PING".
            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 0}));
            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 4, 'P'}));
            assertNull(channel.readOutbound());

            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {'I', 'N', 'G'}));

            ByteBuf result = channel.readOutbound();
            assertNotNull(result);
            try {
                assertEquals(4, result.readInt());
                assertEquals("PONG",
                        result.toString(StandardCharsets.UTF_8));
            } finally {
                result.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test kiểm tra framing và logic phản hồi, **không** chứng minh `ServerBootstrap.bind()`, TCP readiness, TLS handshake hoặc thread count đã đúng. Cần thêm integration tests theo profile ở môi trường triển khai thử nghiệm: port đúng, kết nối được/từ chối đúng, cert được client tin cậy, handshake thất bại khi cert không hợp lệ, frame quá lớn bị xử lý đúng, idle timeout và shutdown.

Đặc biệt, đừng để test bất biến của `Settings` phụ thuộc vào environment thật của máy CI. Phương thức `from(Map<String,String>)` nhận input rõ ràng nên các test có thể chạy đồng nhất ở nhiều máy.

## 10. Quản lý startup, readiness và shutdown theo môi trường

Một luồng khởi động dễ chẩn đoán nên có các giai đoạn rõ ràng:

~~~text
LOAD SETTINGS
    │
    ▼
VALIDATE CONFIG + CERT/KEY
    │
    ├── lỗi → FAILED STARTUP (không mở cổng)
    │
    ▼
CREATE TLS CONTEXT, EVENT LOOP GROUPS
    │
    ▼
CONFIGURE BOOTSTRAP + CHILD PIPELINE
    │
    ▼
BIND LISTENING ADDRESS
    │
    ├── bind fail → CLEANUP + FAILED STARTUP
    │
    ▼
BIND SUCCESS
    │
    ▼
CHECK APP DEPENDENCIES / APPLICATION READINESS
    │
    ▼
READY TO SERVE
    │
    ▼
DRAIN → CLOSE CHILD CHANNELS → SHUTDOWN GROUPS
~~~

**Không đánh đồng bind success với readiness toàn ứng dụng.** Server có thể mở cổng thành công nhưng chưa kết nối được database, chưa tải xong cấu hình nghiệp vụ hoặc chưa sẵn sàng xử lý request. Readiness của orchestration (ví dụ Kubernetes) phải được điều khiển bằng các điều kiện đủ để phục vụ, không chỉ một câu log “listening”.

Khi dừng server, ứng dụng cần:

- Ngừng nhận kết nối mới bằng cách đóng listening channel.
- Ngừng nhận thêm workload và chờ các request in-flight hoàn tất trong một deadline.
- Đóng những child channel đang mở (có thể quản lý bằng `ChannelGroup`) và hủy tác vụ nghiệp vụ theo chính sách.
- Gọi `shutdownGracefully()` cho boss/worker và chờ trên thread điều phối vòng đời, tránh `sync()/await()` trong callback EventLoop.
- Đo thời gian shutdown và ghi lại số task còn dang dở; nếu vượt deadline, áp dụng phương án đóng nhanh có kiểm soát.

Đoạn server minh họa ở mục 5 xử lý việc **giải phóng EventLoopGroup trong `finally`**. Nó chưa cài đặt health endpoint, shutdown hook, drain các child channel và kiểm soát TLS rotation; đó là những yêu cầu triển khai cụ thể cần bổ sung khi đưa vào vận hành.

## 11. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Dev chạy được, prod không bind | Host/cổng không hợp lệ, quyền truy cập, cổng đã chiếm | Kiểm tra profile, địa chỉ triển khai và lỗi của `bind` future |
| Client không bắt tay TLS | Cert/key lỗi, trust sai, hostname verification hoặc protocol không tương thích | Kiểm tra TLS handler, handshake result, client trust/hostname |
| TCP đã kết nối nhưng ứng dụng chưa phản hồi | Framing giữa hai đầu không khớp, byte chưa đủ, decoder sai | So sánh wire format, test phân mảnh bằng `EmbeddedChannel` |
| Một môi trường có nhiều worker khác mong đợi | Tự suy ra thread count từ CPU nhưng chưa xác định giới hạn | Log chỉ số thread/config không nhạy cảm và đo hiệu năng |
| Tăng worker nhưng latency vẫn cao | JDBC đồng bộ hoặc CPU task chặn EventLoop | Đo thời gian handler và offload công việc nặng |
| Bộ nhớ tăng khi peer đọc chậm | Watermark không điều tiết producer/queue nghiệp vụ | Theo dõi writable event, backlog và số request in-flight |
| Thay env nhưng ứng dụng không đổi cổng | JVM chỉ nạp cấu hình khi startup | Restart hoặc triển khai cơ chế reload có thiết kế |
| Stage gửi request qua production | Dùng nhầm endpoint/secret của profile khác | Đặt tên secret theo môi trường, kiểm tra quyền, dùng isolation |
| Bind thành công nhưng readiness sai | Phụ thuộc bên ngoài chưa sẵn sàng | Phân biệt liveness, listening và application readiness |
| Stop server nhưng thread chưa kết thúc | Group/tác vụ/child channel chưa cleanup | Bảo đảm đường shutdown hoàn tất, đo deadline |

## 12. Tình huống áp dụng và câu hỏi tự kiểm tra

Một nhóm xây gateway Netty phục vụ 15.000 thiết bị TCP. Trên laptop, gateway chạy `127.0.0.1:9000`; staging và production chạy trong cụm riêng, TLS với certificate do hệ thống quản lý cấp, giới hạn payload 64 KiB và phản hồi sau khi storage đã xác nhận.

Thiết kế khởi động hợp lý là dùng **một lớp Settings bất biến**, có kiểm tra profile và ràng buộc bảo mật; `ServerBootstrap` nhận những thiết lập transport phù hợp, `childHandler` tạo pipeline có `SslHandler`, frame decoder, authentication và handler nghiệp vụ. Số worker và watermark được đo theo lưu lượng; ACK nghiệp vụ chỉ gửi khi hoàn tất tác vụ lưu trữ. Trong lần deploy mới, health/readiness chỉ chuyển sang ready sau khi cả bind và các điều kiện phục vụ khác đã hoàn tất.

Các câu hỏi tự kiểm tra:

1. **Có nên hard-code `0.0.0.0:8443` trong mọi profile không?** Không. Địa chỉ bind và cổng thuộc cấu hình deployment, phải được khai báo và kiểm tra theo môi trường.
2. **`NETTY_TLS_ENABLED=true` đã đủ bảo đảm an toàn production chưa?** Chưa. Cần certificate/trust đúng, auth/authorization, giới hạn tài nguyên và chính sách giao thức.
3. **Thay `NETTY_WORKER_THREADS` có bắt buộc restart server trong ví dụ không?** Có. Cấu hình chỉ được nạp một lần khi process khởi động.
4. **`SO_BACKLOG` và `WRITE_BUFFER_WATER_MARK` đặt cùng `childOption`?** Không. Backlog thuộc parent listening channel; watermark thuộc child channel.
5. **`bind().sync()` có được gọi ngay trong `channelRead0()` không?** Không nên. Nó có thể chặn EventLoop và làm chậm những kết nối khác.
6. **Khi staging có cert sai, nên để server bind trước rồi sửa sau?** Không. Validate và tạo TLS context trước bind để fail fast.
7. **Cấu hình theo môi trường có thay thế kiểm thử giao thức không?** Không. Vẫn cần test frame, ByteBuf ownership, lỗi, backpressure và integration tests với socket thật.

**Ghi nhớ:** Tổ chức cấu hình khởi động theo môi trường nghĩa là **nạp cấu hình có nguồn và thứ tự ưu tiên rõ ràng, kiểm tra trước khi bind, truyền cấu hình bất biến vào ServerBootstrap/pipeline, quan sát readiness và shutdown đúng vòng đời**. Netty cung cấp cơ chế mạng bất đồng bộ; ứng dụng chịu trách nhiệm bảo mật, chính sách tài nguyên, giao thức và cách mỗi môi trường được triển khai an toàn.
