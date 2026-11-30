# Xử lý bind hoặc connect thất bại

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chúng ta xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP. Các kỹ năng quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop chỉ phát huy tác dụng khi ứng dụng xử lý **lỗi khởi tạo và kết nối** một cách rõ ràng.

Bài này thuộc chương **Khởi tạo ứng dụng**. Chủ đề là **xử lý `bind` hoặc `connect` thất bại**: phân biệt loại lỗi, xác định giai đoạn lỗi, đọc kết quả bất đồng bộ bằng `ChannelFuture`, giải phóng tài nguyên và quyết định có nên thử lại. Một server chỉ nên công bố "sẵn sàng" sau khi bind thành công; một client không được coi TCP connect thành công là bằng chứng TLS hoặc nghiệp vụ đã sẵn sàng.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt `bind()` trên TCP server/UDP endpoint và `connect()` trên TCP client, cùng vai trò của địa chỉ local/remote.
2. Nhận diện lỗi **cấu hình**, **đăng ký Channel**, **bind**, **DNS**, **connect**, **TLS** và **giao thức ứng dụng**.
3. Xử lý `ChannelFuture` bằng `addListener(...)` hoặc `await()/sync()` ở đúng thread.
4. Đọc `future.cause()`, ghi log có ngữ cảnh và không gộp mọi lỗi thành "không kết nối được".
5. Dọn Channel, task và `EventLoopGroup` khi khởi tạo thất bại mà không làm rò tài nguyên.
6. Áp dụng retry có backoff, jitter, giới hạn số lần hoặc deadline và tránh retry lỗi không thể phục hồi.
7. Xây dựng các ví dụ Netty NIO để quan sát bind thành công/thất bại và connect thành công/thất bại.
8. Thiết kế kiểm thử có thể lặp lại và biết giới hạn của `EmbeddedChannel` đối với lỗi socket thật.

## 2. `bind` và `connect` làm gì?

Hai thao tác thường xuất hiện lúc tạo ứng dụng Netty nhưng có ý nghĩa khác nhau.

| Thao tác | Đối tượng thường dùng | Ý nghĩa | Kết quả thành công |
|---|---|---|---|
| `ServerBootstrap.bind(local)` | `NioServerSocketChannel` | Yêu cầu OS dùng một IP–port local và mở TCP listener | Server Channel được bind/lắng nghe, có thể nhận kết nối |
| `Bootstrap.connect(remote)` | `NioSocketChannel` | Yêu cầu thiết lập TCP connection tới peer | Client Channel đã kết nối TCP đến remote |
| `Bootstrap.bind(local)` | `NioDatagramChannel` | Mở UDP endpoint tại địa chỉ local | Channel có thể nhận/gửi UDP datagram tại local port |
| `Bootstrap.connect(remote)` với UDP | `NioDatagramChannel` | Đặt peer mặc định/điều kiện nhận datagram theo semantics UDP | **Không** có TCP handshake hay bảo đảm peer đang tồn tại |

Ví dụ server bind `127.0.0.1:8080`, client connect tới `127.0.0.1:8080`:

```text
TCP server                          TCP client
NioServerSocketChannel              NioSocketChannel
bind(local=127.0.0.1:8080)          connect(remote=127.0.0.1:8080)
        |                                   |
        v                                   v
Listening Channel                    Connected Channel
        |
       accept
        |
        v
Accepted child NioSocketChannel
(local=127.0.0.1:8080,
 remote=127.0.0.1:<ephemeral-port>)
```

**Bind thành công không có nghĩa mọi client có thể tới server.** Một server chỉ bind loopback không nhận được kết nối trực tiếp từ máy khác. Còn firewall, network namespace, port mapping, routing và khả năng server xử lý sau accept.

**Connect thành công chỉ xác nhận kết nối ở tầng transport.** Phía server có thể chưa xác thực, chưa xử lý request, hoặc đang chờ TLS handshake. Nếu ứng dụng không nhận được response sau connect, cần phân loại sang giai đoạn **sau kết nối**, thay vì xem đó là connect failure.

### Local, remote và port `0`

- Server TCP dùng `bind("127.0.0.1", 0)` để yêu cầu OS chọn port khả dụng. Port thực lấy từ `channel.localAddress()` sau khi bind future thành công.
- Client TCP thường **không cần** gọi `localAddress(...)`; hệ điều hành tự chọn local interface/ephemeral port khi kết nối.
- `0.0.0.0` và `::` là địa chỉ **bind wildcard** trong môi trường phù hợp, không phải địa chỉ đích đáng tin cậy để client truy cập.
- `localhost` có thể được phân giải thành IPv4 hoặc IPv6 tùy OS/JDK/cấu hình; test cần xác định IP family nên dùng `127.0.0.1` hoặc `::1` rõ ràng.

## 3. Lỗi có thể xảy ra ở nhiều thời điểm

`Bootstrap` và `ServerBootstrap` không phải bản thân kết nối. Chúng chứa cấu hình để Netty tạo Channel mới khi gọi `connect` hoặc `bind`.

```mermaid
flowchart TD
    A["Cấu hình Bootstrap/ServerBootstrap"] --> B{"Cấu hình hợp lệ?"}
    B -- "Không" --> X["Lỗi cấu hình / exception đồng bộ"]
    B -- "Có" --> C["Tạo & đăng ký Channel vào EventLoop"]
    C --> D{"Registration OK?"}
    D -- "Không" --> E["Failed future / exception"]
    D -- "Có" --> F{"bind hoặc connect"}
    F -- "Thất bại" --> G["ChannelFuture failure<br/>cause()"]
    F -- "Thành công" --> H["Channel active / listener bound"]
    H --> I["TLS, codec, request/response"]
    I -- "Lỗi" --> J["Lỗi giai đoạn sau connect"]
    G --> K["Ghi log, cleanup, quyết định retry"]
    E --> K
    X --> K
```

Các nhóm lỗi cần phân biệt:

**1. Lỗi cấu hình ngay khi gọi API:** thiếu `group`/`channel`/`handler`, loại Channel không hợp lệ, truyền option sai kiểu, tham số không hợp lệ, hoặc runtime không hỗ trợ transport. Một số trường hợp ném exception **đồng bộ** trước khi ứng dụng nhận được future. Bọc ranh giới khởi tạo bằng `try/finally` thích hợp.

**2. Lỗi khi tạo/đăng ký Channel:** nhóm EventLoop đã shutdown, không khởi tạo được Channel, transport không tương thích, giới hạn tài nguyên. `ChannelFuture` có thể thất bại trước khi I/O đến socket đích.

**3. Lỗi bind TCP/UDP:** cổng đã chiếm, địa chỉ không tồn tại trên interface đang dùng, quyền bị từ chối hoặc giới hạn tài nguyên OS.

**4. Lỗi DNS/địa chỉ đích:** hostname không phân giải được, remote port không hợp lệ, cấu hình resolver sai hoặc phân giải kéo dài.

**5. Lỗi connect TCP:** server từ chối, không có tuyến, gói bị drop hoặc vượt connect timeout.

**6. Lỗi sau kết nối:** TLS handshake không thành công, codec lỗi, xác thực thất bại, server đóng channel hoặc request timeout. Đây là các lỗi quan trọng nhưng cần ghi nhận đúng **giai đoạn**.

> **Quy tắc:** nếu lời gọi `bind/connect` trả về một `ChannelFuture`, hãy xem trạng thái và `cause()` của future đó. Nếu API ném exception đồng bộ trước khi trả future, xử lý tại ranh giới gọi API. Không đánh dấu thành công trước khi future thực sự báo thành công.

## 4. Đọc ChannelFuture: thao tác đã kết thúc hay chưa?

Các phương thức `ServerBootstrap.bind(...)` và `Bootstrap.connect(...)` thường trả một `ChannelFuture` ngay, trong khi tiến trình I/O diễn ra bất đồng bộ.

```java
ChannelFuture future = bootstrap.connect("127.0.0.1", 8080);

future.addListener((ChannelFutureListener) completed -> {
    if (completed.isSuccess()) {
        System.out.println("Connected: " +
            completed.channel().remoteAddress());
    } else {
        Throwable failure = completed.cause();
        System.err.println("Connect failed: " + failure);
        completed.channel().close();
    }
});
```

Đoạn này giả định `bootstrap` đã được cấu hình `group`, loại Channel và `handler`. Listener được gọi khi future hoàn tất; không gọi `sync()/await()` ngay bên trong listener để chờ thêm một future phụ thuộc cùng EventLoop.

| API | Cách hiểu đúng |
|---|---|
| `future.isDone()` | Future đã hoàn tất thành công, lỗi hoặc bị hủy |
| `future.isSuccess()` | Tác vụ hoàn tất thành công |
| `future.cause()` | Nguyên nhân khi thất bại; thường `null` nếu không có lỗi |
| `future.isCancelled()` | Tác vụ bị hủy |
| `future.addListener(...)` | Đăng ký callback được chạy khi future hoàn tất |
| `future.await()` | Chờ hoàn tất; **không tự ném** nguyên nhân của future khi task lỗi |
| `future.sync()` | Chờ hoàn tất và truyền lỗi ra caller theo cơ chế của Netty |
| `future.channel()` | Channel liên quan đến tác vụ, kể cả khi tác vụ thất bại trong những tình huống phổ biến |

Đừng hiểu `future.cause() == null` khi **future chưa hoàn tất** là dấu hiệu thành công. Kiểm tra `isDone()` và `isSuccess()` tại đúng thời điểm.

### `sync()` trong main và listener trên EventLoop

Khi viết ứng dụng Java có phương thức `main` chuyên khởi động:

```java
ChannelFuture bindFuture = serverBootstrap.bind("127.0.0.1", 8080);
bindFuture.await();             // Chỉ chờ ở thread main.
if (!bindFuture.isSuccess()) {
    System.err.println(bindFuture.cause());
    // Cleanup và báo startup failure.
}
```

Đây là cách rõ ràng khi thread main được phép chờ khởi tạo. Còn trong `channelRead`, `channelActive`, `channelWritabilityChanged` hoặc handler khác trên EventLoop, **không gọi `sync()`, `await()` hay `Thread.sleep()` để đợi socket**. Hành vi đó có thể làm đứng EventLoop, trì hoãn hàng loạt Channel hoặc dẫn đến deadlock.

**Lưu ý khi hủy:** `ChannelFuture` có thể bị cancel; không được quy mọi lần `!isSuccess()` thành exception mạng. Với startup, quyết định hủy, close, timeout và shutdown cần được tổ chức theo trạng thái của ứng dụng.

## 5. Các loại lỗi thường gặp và hướng xử lý

Lỗi thực tế phụ thuộc Java/Netty/OS, không nên suy loại exception chỉ từ một câu log. Những lớp và thông điệp dưới đây là các trường hợp điển hình.

| Loại lỗi/triệu chứng | Thường xuất hiện khi | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|---|
| `java.net.BindException: Address already in use` | Bind vào IP–port đã được dùng hoặc quy tắc socket không cho dùng chung | Listener hiện tại, local IP/port, quy tắc bind | Sửa port/cấu hình, giải phóng listener cũ; đừng retry liên tục cùng tham số |
| `java.net.BindException: Cannot assign requested address` | Bind IP không thuộc interface phù hợp | IP thực của máy/container, network namespace | Chọn interface/local IP hợp lệ |
| `SocketException: Permission denied` hoặc lỗi quyền | Bind bị chặn bởi OS/chính sách | Quyền chạy, firewall/chính sách, port hạn chế | Sửa quyền/cấu hình, không retry mù |
| `java.net.ConnectException: Connection refused` | Remote từ chối TCP connect | IP/port đích, listener đã chạy chưa, policy reject | Sửa endpoint hoặc retry có giới hạn nếu service đang khởi động |
| `io.netty.channel.ConnectTimeoutException` | TCP connect không hoàn thành trước connect timeout | Routing, firewall/drop, network, địa chỉ đích | Kiểm tra mạng, deadline và retry có giới hạn |
| `java.net.NoRouteToHostException` | Hệ thống báo không có tuyến/tuyến không khả dụng | Network route, VPN, namespace, gateway | Khắc phục mạng; chỉ retry nếu tình huống có thể tạm thời |
| `java.net.UnknownHostException` hoặc lỗi resolver | Không phân giải được hostname | DNS, tên miền, search domain, resolver | Sửa hostname/DNS, có thể retry có giới hạn nếu DNS tạm lỗi |
| `ClosedChannelException`, lỗi deregister, executor shutdown | Channel bị đóng/nhóm EventLoop không còn hoạt động | Lifecycle, shutdown race, thứ tự close/connect | Ngăn connect sau shutdown; tạo Channel mới khi được phép |
| `SSLHandshakeException` / TLS handshake future failure | TCP đã kết nối nhưng bắt tay TLS lỗi | CA/cert, hostname, SNI, protocol, TLS server | Phân loại TLS riêng, sửa cấu hình tin cậy |
| `ReadTimeoutException` / response timeout | Connect đã thành công, peer không phản hồi kịp | Server, codec, deadline request, backpressure | Đóng hoặc retry **request** theo chính sách nghiệp vụ |

**Không phải mọi thông điệp lỗi đều xuất hiện với cùng wording trên Linux, Windows và macOS.** Dùng loại exception, `cause` chain, địa chỉ và giai đoạn lỗi, thay vì chỉ so khớp chuỗi `getMessage()`.

Ví dụ `Connection refused` cho biết **kết nối bị từ chối**; nó không chứng minh duy nhất rằng server đã tắt, bởi firewall có chế độ chủ động reject. Ngược lại, timeout có thể do nhiều nguyên nhân; **timeout không chứng minh server chắc chắn offline**.

## 6. Xử lý bind thất bại: server phải biết mình đã sẵn sàng chưa

Một server TCP thường dùng:

```java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel child) {
            child.pipeline().addLast(new ServerHandler());
        }
    });

ChannelFuture bindFuture = server.bind("127.0.0.1", 8080);
```

`ServerHandler` là handler nghiệp vụ minh họa. Với `ServerBootstrap`, `childHandler(...)` thiết lập pipeline cho **accepted TCP Channel**, còn `handler(...)` thuộc listening Channel.

### 6.1. Chỉ đánh dấu healthy/ready khi bind thành công

Sai:

```java
server.bind("127.0.0.1", 8080);
readiness.setReady(true); // Sai: bind có thể chưa hoàn tất hoặc đã lỗi.
```

Ý định đúng:

```java
server.bind("127.0.0.1", 8080)
    .addListener((ChannelFutureListener) result -> {
        if (!result.isSuccess()) {
            readiness.setReady(false);
            logBindFailure(result.cause());
            result.channel().close();
            return;
        }

        Channel listener = result.channel();
        readiness.setReady(true);
        System.out.println("Bound to " + listener.localAddress());
    });
```

Ở đây `readiness` và `logBindFailure` là thành phần **do ứng dụng định nghĩa**. Đoạn trích minh họa callback thành công/thất bại, chưa bao gồm shutdown của toàn bộ server. Readiness phải phụ thuộc vào **mọi tài nguyên thực sự cần để phục vụ** (ví dụ nhiều listener, kết nối backend), chứ không chỉ một cờ tự đặt.

### 6.2. Đừng nhầm bind port `0` với lỗi cấu hình

Trong unit/integration test, để OS chọn cổng khả dụng:

```java
ChannelFuture bound = server.bind("127.0.0.1", 0);

bound.addListener((ChannelFutureListener) result -> {
    if (result.isSuccess()) {
        System.out.println(
            "Actual bound address: " + result.channel().localAddress()
        );
    } else {
        System.err.println("Bind failed: " + result.cause());
    }
});
```

Port `0` chỉ dùng để **yêu cầu OS chọn port khi bind**; sau đó phải lấy port thật từ `localAddress()` để client kết nối. Không truyền port `0` làm remote endpoint cho client như thể đó là cổng dịch vụ đang lắng nghe.

### 6.3. SO_REUSEADDR không phải cách sửa mọi xung đột port

`ChannelOption.SO_REUSEADDR` chịu ngữ nghĩa của transport và OS. Nó có thể ảnh hưởng khả năng bind/rebind trong một số tình huống, nhưng **không bảo đảm** hai TCP listener bất kỳ có thể chiếm cùng IP–port hay sửa một server đang chạy sai cấu hình. `SO_REUSEPORT` là tính năng khác, thường có điều kiện hỗ trợ riêng. Khi thấy "Address already in use", ưu tiên tìm listener đang chiếm cổng và giải quyết vòng đời của ứng dụng.

### 6.4. Nhiều listener phải xử lý thành công một phần

Nếu ứng dụng cần bind cả HTTP và quản trị nội bộ:

```text
bind listener HTTP      -> success
bind listener admin     -> failure
                           |
                           v
             server chưa đủ điều kiện READY
             đóng listener HTTP đã bind
             dừng khởi động / báo lỗi rõ ràng
```

Hãy theo dõi danh sách các Channel đã bind thành công và **rollback** tài nguyên đã mở nếu không đạt điều kiện startup. Nếu kiến trúc cho phép chạy chế độ suy giảm (degraded), điều đó phải là chính sách tường minh, không để trạng thái nửa sẵn sàng do vô tình bỏ qua future lỗi.

## 7. Ví dụ server NIO: phát hiện và báo bind failure

Tạo `BindFailureDemo.java` trong dự án Java có dependency **Netty 4.1.x**. Chương trình nhận port tùy chọn, mặc định `8080`, chạy listener TCP trên loopback trong tối đa 60 giây rồi đóng. Khi bind thất bại, chương trình ghi nguyên nhân và dọn EventLoopGroup.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.util.ReferenceCountUtil;

import java.util.concurrent.TimeUnit;

public final class BindFailureDemo {
    private BindFailureDemo() {}

    public static void main(String[] args) throws InterruptedException {
        int port = args.length > 0 ? Integer.parseInt(args[0]) : 8080;

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        Channel listener = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new ChannelInboundHandlerAdapter() {
                                @Override
                                public void channelActive(
                                        ChannelHandlerContext ctx) {
                                    System.out.println("Accepted: " +
                                        ctx.channel().remoteAddress());
                                    ctx.fireChannelActive();
                                }

                                @Override
                                public void channelRead(
                                        ChannelHandlerContext ctx,
                                        Object message) {
                                    // Chỉ kiểm tra connect: không dùng payload.
                                    ReferenceCountUtil.release(message);
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    System.err.println(
                                        "Child failure: " + cause
                                    );
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            ChannelFuture bind = server.bind("127.0.0.1", port);

            // Chỉ chờ trong main; await không ném nguyên nhân bind error.
            bind.await();

            if (!bind.isSuccess()) {
                System.err.println(
                    "BIND FAILED local=127.0.0.1:" + port +
                    ", cause=" + bind.cause()
                );
                bind.channel().close().syncUninterruptibly();
                return;
            }

            listener = bind.channel();
            System.out.println("BIND OK: " + listener.localAddress());

            // Dừng demo tự động để thread và port được giải phóng.
            Channel activeListener = listener;
            activeListener.eventLoop().schedule(
                () -> activeListener.close(), 60, TimeUnit.SECONDS
            );
            activeListener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

**Cách quan sát lỗi bind:**

1. Chạy một instance với port `8080`, thấy `BIND OK`.
2. Trong khi instance đầu còn chạy, khởi động instance thứ hai với cùng local IP và port. Trong cấu hình TCP listener thông thường, instance thứ hai sẽ báo `BIND FAILED` và nguyên nhân tương ứng.
3. Đổi instance thứ hai sang port khác (ví dụ `8081`) hoặc `0`; quan sát bind thành công nếu điều kiện môi trường cho phép.
4. Thử bind IP **không thuộc interface thực** trong môi trường kiểm thử để quan sát lỗi địa chỉ; không nên nhầm với connect failure.

Port, chính sách chia sẻ socket và nội dung exception có thể khác theo OS; nếu tình huống xung đột không tái hiện như dự kiến, kiểm tra trực tiếp socket options và quy tắc bind của nền tảng. **Chương trình này là bài tập**, không phải TCP application server đầy đủ: nó chỉ ghi nhận kết nối và bỏ nội dung nhận được.

**Dọn tài nguyên:** Nhánh bind lỗi đóng channel liên quan, rồi `finally` shutdown cả hai nhóm EventLoop. Nhánh thành công đóng listener sau 60 giây; trong server sản xuất, listener được đóng theo tín hiệu shutdown có kiểm soát và tất cả active child Channel cũng phải được xử lý theo chính sách dừng dịch vụ.

## 8. Xử lý connect thất bại: client cần phân biệt remote không sẵn sàng và cấu hình sai

TCP client cơ bản:

```java
Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
    .handler(new ChannelInboundHandlerAdapter());

ChannelFuture connect = bootstrap.connect("127.0.0.1", 8080);
```

### Những câu hỏi nên trả lời theo thứ tự

1. **Hostname có được phân giải không?** Nếu dùng tên miền, kiểm tra resolver, cache, IPv4/IPv6 và môi trường DNS. Đường dẫn DNS có timeout riêng; đừng mặc định `CONNECT_TIMEOUT_MILLIS` bao trùm mọi bước.
2. **Địa chỉ và port đích có đúng không?** Không dùng nhầm cổng host với cổng container; kiểm tra rằng server bind interface thích hợp.
3. **Có route đến đích không?** Kiểm tra gateway, VPN, firewall và network namespace.
4. **TCP connection bị từ chối hay bị timeout?** Refused khác với timeout; cách xử lý/khả năng retry có thể khác.
5. **Sự kiện đã tới giai đoạn nào?** Connect future success, `channelActive`, TLS handshake và application response là những mốc khác nhau.
6. **Ứng dụng đã có chính sách retry chưa?** Cần đặt trần retry, tránh nhiều client cùng tái kết nối dồn dập.

```text
connect(remote)
      |
      +-- DNS error / invalid address --> sửa endpoint, resolver
      |
      +-- Connection refused ----------> kiểm tra listener, port, firewall
      |
      +-- Timeout / no route ----------> kiểm tra đường mạng, deadline
      |
      +-- Success ---------------------> TCP Channel active
                                           |
                                           +-- TLS handshake fail?
                                           |
                                           +-- Auth/application timeout?
```

**Client không được dùng lại một Channel đã kết nối thất bại/đã đóng** để thử thiết lập lại TCP như thể đó là socket còn nguyên trạng. Hãy tạo một kết nối mới bằng một lần `Bootstrap.connect(...)` mới. Một `Bootstrap` đã cấu hình có thể được tái sử dụng để tạo nhiều Channel, với điều kiện quản lý đúng lifecycle.

## 9. Ví dụ client NIO: kiểm tra connect failure và cleanup

Tạo `ConnectFailureDemo.java`, chạy trên Java cùng dependency Netty. Mặc định kết nối `127.0.0.1:8080`; nhận host/port khác qua tham số dòng lệnh. Sau khi connect thành công, ví dụ chỉ in hai endpoint và đóng Channel. Khi lỗi, lấy nguyên nhân từ connect future; toàn bộ EventLoopGroup được giải phóng qua `finally`.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;

public final class ConnectFailureDemo {
    private ConnectFailureDemo() {}

    public static void main(String[] args) throws InterruptedException {
        String host = args.length > 0 ? args[0] : "127.0.0.1";
        int port = args.length > 1 ? Integer.parseInt(args[1]) : 8080;

        EventLoopGroup group = new NioEventLoopGroup(1);
        Channel client = null;

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new ChannelInboundHandlerAdapter() {
                                @Override
                                public void channelActive(
                                        ChannelHandlerContext ctx) {
                                    System.out.println("TCP active");
                                    ctx.fireChannelActive();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable error) {
                                    System.err.println(
                                        "Channel error: " + error
                                    );
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            ChannelFuture connect = bootstrap.connect(host, port);

            // Chỉ blocking trong main của ví dụ.
            connect.await();

            if (!connect.isSuccess()) {
                System.err.println(
                    "CONNECT FAILED remote=" + host + ":" + port +
                    ", cause=" + connect.cause()
                );
                connect.channel().close().syncUninterruptibly();
                return;
            }

            client = connect.channel();
            System.out.println(
                "CONNECT OK local=" + client.localAddress() +
                ", remote=" + client.remoteAddress()
            );
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

**Thử nghiệm:**

- Chạy `BindFailureDemo 8080`, sau đó chạy `ConnectFailureDemo 127.0.0.1 8080`. Client sẽ thấy `CONNECT OK` nếu server vẫn còn chạy.
- Chạy client đến một cổng không có listener TCP trong môi trường test. Bạn có thể thấy `ConnectException: Connection refused`; **không cam kết** cổng bất kỳ như `65000` chắc chắn luôn trống trên mọi máy.
- Nếu dùng host không hợp lệ về DNS, quan sát nguyên nhân phân giải. Nếu mạng chủ động drop packet, có thể thấy timeout; kết quả phụ thuộc firewall và route thực tế.
- Quan sát port local của client được OS tự chọn, thường khác `8080`.

**Về sự kiện `exceptionCaught`:** một lỗi tại `connectFuture` không nhất thiết phải được phát lại thành `exceptionCaught` của handler theo cùng cách trên mọi đường lỗi. **Luôn kiểm tra chính future của connect**. Handler `exceptionCaught` vẫn cần để xử lý lỗi phát sinh trong vòng đời Channel sau đó.

**Về `await()`:** nó chỉ chờ kết quả trong `main` của bài demo. Trong ứng dụng server/client tích hợp nhiều Channel, cách ưu tiên thường là `addListener(...)` và quản lý lifecycle theo sự kiện, tránh chặn thread EventLoop.

## 10. Mẫu xử lý thất bại hoàn toàn bất đồng bộ

Trong ứng dụng Netty có EventLoop đang phục vụ I/O, xử lý bind/connect bằng listener:

```java
ChannelFuture connect = bootstrap.connect(remoteHost, remotePort);

connect.addListener((ChannelFutureListener) result -> {
    Channel channel = result.channel();

    if (result.isSuccess()) {
        System.out.println("Connected: " + channel.remoteAddress());

        channel.closeFuture().addListener(
            (ChannelFutureListener) closed -> {
                System.out.println("Connection closed: " +
                    closed.channel().id());
                // Thông báo cho connection manager để cập nhật state.
            }
        );
    } else {
        System.err.println(
            "Connect error: " + result.cause()
        );
        channel.close();
        // Thông báo lỗi, hoặc hẹn lịch retry theo chính sách.
    }
});
```

`bootstrap`, `remoteHost` và `remotePort` được giả định đã cấu hình. Callback ở đây **không** gọi `sync()` hoặc chờ đồng bộ.

Cần thêm **ranh giới startup/lifecycle** ở tầng ứng dụng:

- Sau khi bind server thành công: đăng ký health/readiness đúng lúc.
- Sau khi bind server thất bại: báo startup failure, đóng những listener đã mở trước đó, giải phóng groups.
- Sau khi connect client thành công: ghi nhận active Channel, chuẩn bị TLS/auth nếu có, thiết lập request tracker và close handler.
- Sau khi connect client thất bại: đóng Channel liên quan, kết thúc hoặc hẹn một lần retry theo policy.
- Khi ứng dụng shutdown: chặn yêu cầu connect/retry mới, hủy scheduled task, đóng Channel và sau đó shutdown shared EventLoopGroup.

Nếu `EventLoopGroup` dùng chung cho nhiều client logic, **một connect thất bại không được shutdown nhóm ngay**, vì sẽ làm hỏng những Channel còn hoạt động. Nhóm chỉ nên được đóng bởi **component thực sự sở hữu vòng đời của nó**.

## 11. Khi nào nên retry, khi nào phải fail fast?

Không có một bảng quyết định đúng cho mọi hệ thống. Khả năng retry phụ thuộc lỗi có **tạm thời** hay không, mục tiêu dịch vụ, thời hạn và số lần thử đã xảy ra.

| Tình huống | Hướng ưu tiên | Lý do |
|---|---|---|
| Server bind port bị ứng dụng khác chiếm | Fail fast và cảnh báo cấu hình/vận hành | Retry cùng IP–port thường không giải quyết xung đột |
| Server bind vào IP không tồn tại | Fail fast | Tham số local không hợp lệ trong môi trường hiện tại |
| TCP connect bị refused trong lúc service đối tác vừa khởi động | Retry có backoff/deadline | Listener có thể sẵn sàng sau |
| TCP connect timeout do mạng tạm thời | Retry có giới hạn, kèm quan sát network | Có thể phục hồi, nhưng retry quá mức tăng tải |
| DNS lỗi tạm thời | Retry theo TTL/cache và deadline | Resolver/network có thể phục hồi |
| Hostname viết sai hoặc port sai cố định | Sửa cấu hình | Retry vô hạn che khuất nguyên nhân |
| TLS hostname mismatch/certificate không tin cậy | Dừng và sửa cấu hình trust/endpoint | Retry cùng tham số không khắc phục lỗi xác thực |
| Hết hạn tổng cho yêu cầu của người dùng | Fail/timeout nghiệp vụ | Kết quả đến muộn có thể không còn giá trị |
| Ứng dụng đang shutdown | Hủy retry | Không tạo Channel mới khi tài nguyên đang đóng |

Một retry chỉ hợp lệ khi được **kiểm soát**. Dù lỗi có vẻ tạm thời, hệ thống phải đặt giới hạn và phản ánh tình trạng đang kết nối lại cho các thành phần phụ thuộc.

### Backoff có jitter để tránh reconnect storm

Giả sử nhiều nghìn client kết nối cùng một service và service restart. Nếu tất cả retry mỗi 100 ms đúng cùng thời điểm, server vừa hồi phục có thể bị quá tải ngay.

Công thức minh họa:

```text
baseDelay = 200 ms
maxDelay  = 10_000 ms
attempt   = 1, 2, 3...

cap = min(maxDelay, baseDelay × 2^(attempt - 1))
delay = random(0, cap)        // "full jitter"
```

Đây là **chính sách ví dụ**. Trong thực tế, cần giới hạn overflow khi nhân số mũ, chọn cách lấy jitter hợp lý và không bỏ qua **deadline tổng**. Retry không nên vượt quá thời gian mà yêu cầu/phiên ứng dụng còn có ý nghĩa.

## 12. Thiết kế connection manager có retry và giới hạn

Giả mã state machine:

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> CONNECTING: start
    CONNECTING --> CONNECTED: connect success
    CONNECTING --> BACKOFF: recoverable failure
    CONNECTING --> FAILED: non-retryable / budget exhausted
    BACKOFF --> CONNECTING: timer fired
    BACKOFF --> STOPPING: shutdown
    CONNECTED --> BACKOFF: unexpected close + retry allowed
    CONNECTED --> STOPPING: shutdown
    STOPPING --> STOPPED: close / cancel / cleanup
    FAILED --> STOPPED: cleanup
    STOPPED --> [*]
```

Một thuật toán an toàn cần quản lý các biến theo **một execution context**:

```text
state = IDLE
attempts = 0
activeChannel = none
scheduledRetry = none

start():
    if state != IDLE: return
    state = CONNECTING
    attemptConnect()

attemptConnect():
    if stopping or deadlineExpired: return
    attempts++
    future = bootstrap.connect(remote)
    future.addListener(result -> {
        if stopping:
            close(result.channel)
            return

        if result.isSuccess:
            activeChannel = result.channel
            state = CONNECTED
            attempts = 0
            observe closeFuture of this specific channel
        else:
            close(result.channel)
            if retryable(result.cause) and withinBudget(attempts):
                state = BACKOFF
                scheduledRetry = scheduler.schedule(attemptConnect, delay)
            else:
                state = FAILED
                report failure
    })

shutdown():
    set stopping flag
    cancel scheduledRetry
    close activeChannel
    wait/observe close without blocking EventLoop
    owner shuts down EventLoopGroup after all channels stop
```

Giả mã này **chưa** bao gồm chi tiết xử lý race. Khi viết Java thật, phải tính đến:

- **Không cho hai `connect()` chạy song song** cho cùng một logical client nếu policy chỉ cho một connection.
- Callback connect hoặc close từ Channel cũ có thể đến **muộn** sau khi connection mới đã được tạo. Gắn **generation/attempt ID** và bỏ qua event cũ, nhưng vẫn đóng tài nguyên liên quan.
- Hủy `ScheduledFuture` khi stop. Việc hủy có thể không ngăn callback đã bắt đầu; callback vẫn cần kiểm tra trạng thái stop.
- Dùng một `EventLoop` hoặc executor rõ ràng để sở hữu state; nếu callback chạy ở executor khác, chuyển cập nhật state về owner executor.
- Khi đã kết nối được, **không tự động gửi lại** mọi request cũ: retry ở mức request cần idempotency, correlation ID hoặc cơ chế chống thực thi trùng.
- Giới hạn **in-flight requests**, lượng byte buffer và thời gian chờ khi offline. Một queue vô hạn có thể gây OOM trong thời gian reconnect kéo dài.

### Ví dụ một lịch retry không chặn EventLoop

Trích đoạn sau giả định có `EventLoop eventLoop`, `Bootstrap bootstrap` và các biến quản lý state của một client. Đây là **một ý tưởng triển khai**, không phải class độc lập đầy đủ:

```java
long delayMillis = 500; // Giá trị ví dụ; nên áp backoff + jitter.

ScheduledFuture<?> nextRetry = eventLoop.schedule(() -> {
    if (!stopping && !connected && attempts < MAX_ATTEMPTS) {
        // Mỗi lần connect tạo một Channel mới.
        ChannelFuture attempt = bootstrap.connect(host, port);
        attempt.addListener((ChannelFutureListener) future -> {
            if (future.isSuccess()) {
                onConnected(future.channel());
            } else {
                onConnectFailed(future.cause());
                future.channel().close();
            }
        });
    }
}, delayMillis, TimeUnit.MILLISECONDS);
```

`stopping`, `connected`, `attempts`, `MAX_ATTEMPTS`, `host`, `port`, `onConnected` và `onConnectFailed` là thành phần **do ứng dụng định nghĩa**. Cần import `ScheduledFuture`, `TimeUnit`, `ChannelFuture` và `ChannelFutureListener`; ứng dụng phải lưu `nextRetry` để hủy khi dừng. **Không dùng `Thread.sleep(...)` trong listener/handler** để thực hiện delay.

## 13. Connect timeout không thay thế timeout của toàn bộ quy trình

Một kết nối tới dịch vụ thực tế có nhiều giai đoạn:

```mermaid
sequenceDiagram
    participant App as Client app
    participant DNS as Resolver
    participant TCP as TCP transport
    participant TLS as TLS handler
    participant API as Application protocol
    App->>DNS: resolve hostname
    DNS-->>App: IP hoặc DNS error
    App->>TCP: connect IP:port
    TCP-->>App: TCP success / connect failure
    App->>TLS: handshake (nếu TLS)
    TLS-->>App: handshake success / failure
    App->>API: request
    API-->>App: response / timeout
```

| Giai đoạn | Tín hiệu/lựa chọn kiểm soát | Điều không thể suy ra |
|---|---|---|
| DNS | Resolver timeout/caching và deadline tổng | TCP đã kết nối |
| TCP connect | `CONNECT_TIMEOUT_MILLIS` và connect future | TLS đã hoàn tất |
| TLS handshake | `SslHandler.handshakeFuture()` và handshake timeout | Server đã xác thực nghiệp vụ |
| Gửi request | Write future, connection writability | Request đã được xử lý |
| Chờ response | Response timeout/`IdleStateHandler` tùy giao thức | Connect timeout sẽ tự cắt request treo |
| Toàn bộ operation | Deadline tổng + cancellation | Một future riêng đã bao phủ mọi giai đoạn |

Có thể xảy ra: TCP connect thành công sau 50 ms, TLS handshake lỗi ngay; hoặc TLS hoàn tất nhưng server không trả lời trong 20 giây. **Hai trường hợp đều không phải TCP connect failure.** Ghi đúng giai đoạn giúp vận hành và retry chính xác.

### TLS lỗi không nên “thử đến khi được” nếu cấu hình chứng chỉ sai

Netty thường đặt `SslHandler` vào pipeline. Sau khi TCP Channel active, theo dõi `handshakeFuture()` hoặc sự kiện handshake. Đảm bảo kiểm tra chuỗi chứng chỉ, tên máy (endpoint identification/hostname verification), SNI, trust roots và phiên bản TLS theo yêu cầu bảo mật. Không sửa lỗi bằng trust manager bỏ qua xác thực hoặc vô hiệu hóa kiểm tra hostname.

Khi TLS handshake lỗi, đóng Channel, báo lỗi **TLS** và quyết định policy. Reconnect cùng endpoint với cùng cấu hình sai sẽ tiếp tục thất bại; nên fail fast đối với lỗi không thể khắc phục nếu chưa thay đổi cấu hình hoặc chứng chỉ.

## 14. Lỗi sau khi connect: channel có thể chết lúc nào?

Một connect future đã thành công không đảm bảo Channel sẽ còn active ngay khi callback nghiệp vụ chạy sau đó. Peer có thể đóng kết nối, timeout hoặc network bị ngắt.

Những cơ chế cần dùng cùng nhau:

- `channelInactive(...)`: xử lý thay đổi trạng thái active; giải phóng request state, báo connection manager nếu cần reconnect.
- `channel.closeFuture()`: đăng ký listener chờ thao tác đóng hoàn tất.
- `exceptionCaught(...)`: ghi nhận lỗi pipeline/handler phù hợp và đóng khi cần.
- `ChannelFuture` của từng `write`: xử lý write failure; ghi thành công không có nghĩa peer đã nhận/commit nghiệp vụ.
- Heartbeat/`IdleStateHandler` và request timeout: phát hiện sự im lặng dài của peer theo nghiệp vụ.

**Đừng dựa vào một callback duy nhất cho toàn bộ lỗi.** Lỗi connect nằm trên connect future; lỗi request có thể nằm ở response tracker; TLS có handshake future riêng; việc đóng socket phản ánh qua close future và lifecycle callbacks. Để tránh double cleanup, hãy thiết kế thao tác dọn state **idempotent**.

### Khi response có thể đến sau khi yêu cầu đã timeout

Ví dụ request A đã timeout và ứng dụng retry. Channel cũ có thể nhận response A muộn, hoặc request A có thể đã được server xử lý dù client không biết. Muốn retry an toàn, giao thức cần request ID và quy tắc idempotency/deduplication; không phải chỉ cần mở TCP Channel mới.

Đặc biệt với thao tác thanh toán, ghi dữ liệu hoặc kích hoạt tác vụ, **retry transport không tự đảm bảo exactly once**. Phải xác định semantics của tầng nghiệp vụ.

## 15. Cleanup đúng cách khi bind/connect thất bại

Trong Netty có nhiều đối tượng sống ở các vòng đời khác nhau:

```text
Ứng dụng / client manager
    |
    +-- EventLoopGroup (chia sẻ cho nhiều Channel)
    |
    +-- Bootstrap / ServerBootstrap (cấu hình)
    |
    +-- Channel đang CONNECTING/ACTIVE/CLOSING
    |       |
    |       +-- ChannelPipeline, handler state
    |       +-- pending writes / ByteBuf
    |       +-- closeFuture / scheduled tasks
    |
    +-- request tracker / retry timer / queue ứng dụng
```

Thứ tự shutdown thường hợp lý:

1. Đánh dấu component ở trạng thái **stopping**, dừng tạo yêu cầu kết nối/bind hoặc retry mới.
2. Hủy retry timer, request deadline và các scheduled task thuộc component.
3. Đóng các Channel hiện tại; xử lý write/pending request theo policy.
4. Đợi hoàn tất đóng ở thread thích hợp hoặc qua future listener; giải phóng các buffer ứng dụng còn sở hữu.
5. Khi các Channel do group quản lý không còn cần I/O, gọi `group.shutdownGracefully()` và quan sát future hoàn tất.

Không thực hiện `sync()`, `await()` của shutdown trong một handler trên chính EventLoop bị shutdown. Nếu nhóm EventLoop thuộc nhiều client khác, **chỉ owner mới được shutdown**.

### Ai giải phóng ByteBuf?

Nếu ứng dụng đã chuyển quyền sở hữu `ByteBuf` qua `channel.write(...)`/`writeAndFlush(...)`, pipeline/Netty chịu trách nhiệm phần outbound đã nhận quyền sở hữu; đừng `release` lại cùng tham chiếu vô điều kiện.

Ngược lại, nếu **ứng dụng vẫn giữ `ByteBuf` trong queue riêng** vì chưa connect hoặc đang backpressure, ứng dụng phải giải phóng nó ở mọi nhánh hủy/retry/timeout, hoặc chuyển quyền sở hữu đúng cách khi gửi. Khi Channel lỗi/đóng, không giữ queue chờ vô thời hạn.

`SimpleChannelInboundHandler<ByteBuf>` thường tự release message mà nó nhận và xử lý sau `channelRead0` theo mặc định. Nếu muốn giữ buffer cho tác vụ bất đồng bộ, cần `retain` hoặc copy trước khi callback trả về và giải phóng đúng thời điểm.

### Bind fail trong server đa thành phần

Nếu khởi động gồm nhiều thành phần như metrics listener, API listener và backend client, đừng chỉ shutdown một group mà bỏ quên nhóm khác. Tầng startup coordinator nên lưu những tài nguyên đã tạo thành công và dọn theo thứ tự phù hợp khi bất kỳ điều kiện readiness bắt buộc nào thất bại.

## 16. Chẩn đoán bind/connect bằng địa chỉ và log có cấu trúc

Khi gặp lỗi, log ít nhất:

| Trường | Vì sao hữu ích |
|---|---|
| `operation` = `bind` hoặc `connect` | Tách lỗi listener khỏi lỗi client |
| `transport` = TCP/UDP + Channel class | Tránh hiểu nhầm semantics |
| `localAddress` được yêu cầu | Kiểm tra bind sai interface/port |
| `remoteAddress` được yêu cầu | Kiểm tra endpoint client nhắm tới |
| `channel.id()` nếu có | Ghép log theo connection attempt |
| `attempt/generation` | Phân biệt nhiều retry và callback đến muộn |
| `phase` = DNS/TCP/TLS/request/shutdown | Tránh phân loại sai |
| `elapsedMs` và deadline | So timeout với độ trễ thực tế |
| `cause class` + stack trace hữu ích | Đọc nguyên nhân thay vì mỗi message |
| `OS/JDK/Netty/config` khi cần | Chẩn đoán khác biệt nền tảng |

Ví dụ log minh họa:

```text
level=ERROR operation=bind transport=TCP
local=127.0.0.1:8080 phase=bind
causeClass=java.net.BindException
causeMessage="Address already in use"

level=WARN operation=connect transport=TCP
attempt=2 remote=10.0.0.20:8443 phase=tcp_connect
elapsedMs=3005 retryScheduledMs=720
causeClass=io.netty.channel.ConnectTimeoutException
```

Không log token, mật khẩu, payload nhạy cảm hoặc toàn bộ dữ liệu phiên chỉ để phân tích kết nối. Với hostname, cân nhắc tránh ghi quá nhiều thông tin về người dùng hoặc endpoint nội bộ vào log công khai.

### Quy trình kiểm tra môi trường

Khi bind lỗi:

1. Xác định địa chỉ bind theo process thực tế (host, container, namespace).
2. Kiểm tra service/socket đang nghe đúng protocol/port chưa.
3. Xem địa chỉ có thực sự thuộc interface đang chạy không.
4. Kiểm tra quyền và quy tắc network policy của môi trường.
5. Nếu nhiều lần khởi động bị chồng nhau, kiểm tra lifecycle/healthcheck để tránh hai instance cùng tranh cổng.

Khi connect lỗi:

1. Xác định hostname/IP sau phân giải, IP family và port.
2. Kiểm tra server có listener tại **địa chỉ mạng có thể truy cập** hay không.
3. Xác minh route, firewall, proxy, VPN, security group hoặc container port mapping.
4. Đối chiếu nguyên nhân refused/timeout/DNS/TLS bằng log **từng giai đoạn**.
5. Chỉ bật retry khi có policy và thời hạn rõ ràng.

Các công cụ hệ điều hành như `ss` trên Linux hoặc `Get-NetTCPConnection` trên PowerShell có thể giúp kiểm tra listener/socket; kết quả chỉ phản ánh thời điểm lấy mẫu. Không dựa vào một lệnh ping thành công để kết luận cổng TCP dịch vụ chắc chắn có thể kết nối.

## 17. Kiểm thử lỗi có kiểm soát

Không thể dựa hoàn toàn vào các phép thử kết nối ngoài Internet: route, firewall, DNS và timeout rất khó lặp lại. Hãy chia kiểm thử thành **logic handler** và **I/O thật**.

### 17.1. Kiểm thử phản ứng của handler với lỗi được tiêm

`EmbeddedChannel` chạy pipeline trong bộ nhớ, hữu ích để kiểm tra handler giải phóng state hay đóng Channel khi nhận sự kiện exception. Ví dụ:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;

import java.net.ConnectException;
import java.util.concurrent.atomic.AtomicInteger;

public final class ErrorHandlerCheck {
    public static void main(String[] args) {
        AtomicInteger errors = new AtomicInteger();

        EmbeddedChannel channel =
            new EmbeddedChannel(new ChannelInboundHandlerAdapter() {
                @Override
                public void exceptionCaught(ChannelHandlerContext ctx,
                                            Throwable cause) {
                    errors.incrementAndGet();
                    ctx.close();
                }
            });

        try {
            channel.pipeline().fireExceptionCaught(
                new ConnectException("injected for test")
            );
            channel.runPendingTasks();

            if (errors.get() != 1 || channel.isOpen()) {
                throw new AssertionError(
                    "Expected one error and a closed Channel"
                );
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

**Giới hạn quan trọng:** phép thử trên **chủ động phát `exceptionCaught`**. Nó **không kiểm tra** hành vi `Bootstrap.connect()`, lỗi từ `ChannelFuture`, Java NIO `Selector` hay bind của OS; không được suy rằng connect failure luôn tự chui vào `exceptionCaught` theo đúng đường test này.

### 17.2. Integration test bind

Các trường hợp phù hợp:

1. **Bind loopback port `0` thành công:** lấy port thực rồi kết nối client.
2. **Bind cùng IP–port xung đột:** mở listener thứ nhất và thử listener thứ hai trong chính môi trường kiểm thử; xác minh ghi nhận failure và cleanup. Lưu ý quy tắc reuse của OS.
3. **Bind địa chỉ local không có interface:** kiểm tra lỗi địa chỉ, nhưng chọn môi trường test cô lập.
4. **Bind lỗi sau khi listener khác đã mở:** mô phỏng startup nhiều listener, xác minh rollback và readiness không bật.
5. **Shutdown:** đóng listener, hủy task, shutdown groups và kiểm tra không còn port bị giữ.

Không gán một port cố định rồi kỳ vọng luôn trống trong CI. Dùng port `0` cho nhánh thành công; trong nhánh xung đột, giữ listener đang mở để tạo điều kiện gây lỗi.

### 17.3. Integration test connect

1. **Connect thành công:** mở listener loopback port `0`; lấy port thực và kết nối.
2. **Connect bị refused:** đóng listener rồi thử connect tới port đã giải phóng, nhưng hiểu có thể có race nếu một process khác chiếm port ngay sau đó.
3. **Connect bị timeout:** dùng môi trường mô phỏng drop/network policy có kiểm soát; không chọn bừa một IP rồi kỳ vọng luôn timeout, vì một OS có thể trả lỗi route/refused ngay.
4. **DNS lỗi:** đưa vào resolver có thể kiểm soát để tạo lỗi phân giải xác định.
5. **Retry/backoff:** tách scheduler/clock/policy khỏi socket, test số lần thử, delay và hủy khi shutdown.
6. **Connect thất bại sau khi nhóm EventLoop bắt đầu shutdown:** xác minh không mở connection mới, không làm rò task/Channel.
7. **TLS lỗi:** kết nối TCP tới TLS server test với chứng chỉ không hợp lệ theo chính sách trust; xác minh phân loại là handshake failure.
8. **Response timeout:** TCP + TLS thành công nhưng server không trả lời; xác minh deadline request và cleanup.

Các giả định về thời điểm chuyển trạng thái EventLoop và socket phụ thuộc OS. Hãy đặt timeout đủ phù hợp cho CI, log giai đoạn rõ, và tách các test dễ bị dao động khỏi unit test logic.

## 18. Những sai lầm phổ biến

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Gọi `bind()` rồi đánh dấu server ready ngay | Bind chưa hoàn tất hoặc đã lỗi | Đợi future success trước khi công bố readiness |
| Gọi `connect()` rồi gửi request trên Channel tùy ý chưa active | Gửi sai vòng đời hoặc thất bại | Gắn listener, chờ connect thành công hoặc logic `channelActive` |
| Chỉ ghi `"connect failed"` | Không phân biệt refused, timeout, DNS | Ghi `cause()`, endpoint, phase, attempt |
| Giả sử connect failure luôn đi qua `exceptionCaught` | Bỏ sót lỗi ngay trên future | Xử lý connect `ChannelFuture` trực tiếp |
| Dùng `sync()`/`await()`/`Thread.sleep()` trong EventLoop | Chặn I/O, có thể deadlock | Dùng callback và scheduled task |
| Retry vô hạn mỗi vài ms | Reconnect storm, tốn CPU/socket | Backoff + jitter + attempt/deadline budget |
| Retry TLS certificate/hostname mismatch vô hạn | Không sửa được cấu hình sai | Fail fast và báo đúng lỗi TLS |
| Tái sử dụng Channel đã failed/closed | Lifecycle sai, connect tiếp tục lỗi | Gọi `Bootstrap.connect()` để tạo Channel mới |
| Một connect lỗi liền shutdown EventLoopGroup dùng chung | Làm hỏng các Channel khác | Chỉ owner của group được shutdown |
| Không hủy reconnect timer khi stop | Mở Channel mới sau shutdown | Dùng state stopping, cancel task và check state trong callback |
| Giữ queue request/`ByteBuf` vô hạn khi mất kết nối | Rò tài nguyên, OOM | Đặt quota bytes/in-flight/TTL, giải phóng ownership |
| Xem TCP connect success là TLS/request success | Báo ready sai tầng, gửi quá sớm | Tách TCP, TLS, authentication và response future |
| Dùng `SO_REUSEADDR` như phép sửa mọi bind conflict | Có thể làm sai semantics socket/OS | Kiểm tra process, địa chỉ và chính sách bind |
| Kết luận từ một lần ping thành công | TCP port vẫn có thể bị chặn/tắt | Kiểm tra trực tiếp dịch vụ và lỗi của connect |
| Bắt exception rồi bỏ qua | Ứng dụng lặng lẽ chạy trong trạng thái lỗi | Báo lỗi/metric, cleanup, readiness chính xác |

## 19. Bài tập thực hành

### Bài 1 — Phân loại lỗi qua kết quả tương ứng

Cho các tình huống: **hai server tranh cổng**, **hostname bị gõ sai**, **đường truyền drop SYN**, **server không lắng nghe**, **TLS certificate không đáng tin**, **request không nhận phản hồi**. Hãy xác định:

- Giai đoạn thất bại (bind/DNS/TCP connect/TLS/request).
- Future/callback cần theo dõi.
- Dữ liệu cần log.
- Có nên retry hay fail fast, và với giới hạn nào.

### Bài 2 — Thực nghiệm xung đột cổng

Chạy hai instance `BindFailureDemo` dùng cùng port. Ghi lại `future.cause()` của instance thất bại và xác minh group được shutdown. Sau đó dùng port `0` cho một instance, lấy port thật, thực hiện kết nối với `ConnectFailureDemo`.

### Bài 3 — Viết client kết nối lại có giới hạn

Từ `ConnectFailureDemo`, bổ sung connection manager không chặn EventLoop có:

- Tối đa 5 lần connect cho một phiên thử.
- Backoff tăng dần với jitter và deadline tổng.
- Chỉ một connect/retry task đang hoạt động.
- Một generation ID để bỏ callback từ kết nối cũ.
- Shutdown hủy retry và đóng Channel.

Kiểm tra trạng thái `IDLE / CONNECTING / BACKOFF / CONNECTED / STOPPED` dưới điều kiện server mở lại trong lúc client đang retry.

### Bài 4 — Phân biệt các loại timeout

Thiết kế client dùng DNS, TCP connect, TLS handshake và request-response. Đặt một deadline tổng 10 giây (ví dụ học tập). Khi một giai đoạn hoàn tất, truyền thời gian còn lại cho giai đoạn tiếp theo; đừng đặt mỗi giai đoạn một timeout 10 giây rồi vô tình vượt quá deadline tổng.

### Bài 5 — Quản lý request an toàn khi reconnect

Client đã gửi request ghi dữ liệu, TCP connection đứt trước khi nhận ACK. Hãy giải thích vì sao gửi lại nguyên request có thể tạo bản ghi trùng; thiết kế idempotency key, correlation ID và phương án xác minh trạng thái trước khi retry.

### Câu hỏi nhanh có định hướng trả lời

1. **`bind()` trả future ngay thì listener đã chắc chắn sẵn sàng chưa?** Chưa; phải kiểm tra future thành công.
2. **`await()` tự ném lỗi bind/connect như `sync()` không?** Không; cần xem `isSuccess()` và `cause()`.
3. **Có thể gọi `sync()` trong handler EventLoop khi kết nối lỗi không?** Không; có nguy cơ chặn hoặc deadlock.
4. **Connect refused có luôn đồng nghĩa server bị tắt không?** Không; còn có trường hợp firewall/policy reject.
5. **Connect success có chứng minh TLS handshake success không?** Không; cần quan sát handshake future.
6. **Retry có thể dùng lại một Channel đã closed không?** Không; một lần `Bootstrap.connect()` mới tạo Channel mới.
7. **Một TCP client connect lỗi có nên shutdown EventLoopGroup dùng chung cho 100 client không?** Không; lifecycle group thuộc component sở hữu.
8. **EmbeddedChannel có kiểm tra bind vào port 8080 thật không?** Không; cần integration test socket/transport thực.

## 20. Điều cần ghi nhớ

Khi khởi tạo Netty client/server, **`bind` và `connect` là các tác vụ bất đồng bộ có thể thất bại**. Server chỉ sẵn sàng khi các listener bắt buộc bind thành công; client chỉ có TCP Channel sẵn sàng sau connect future success. TLS handshake và request/response là những mốc khác, với timeout và cách xử lý lỗi riêng.

Một đường xử lý đáng tin cậy bao gồm **đúng kết quả future, đúng nguyên nhân lỗi, đúng quyết định retry, đúng giới hạn tài nguyên và đúng cleanup**. Hãy tránh chặn EventLoop, giới hạn scheduled retry và pending `ByteBuf`, chỉ shutdown `EventLoopGroup` khi owner dừng, và kiểm thử cả lỗi thành công lẫn thất bại trong điều kiện có kiểm soát. Đó là nền tảng để các pipeline TCP/UDP, TLS, codec và backpressure của Netty hoạt động ổn định khi hệ thống gặp lỗi mạng thực tế.
