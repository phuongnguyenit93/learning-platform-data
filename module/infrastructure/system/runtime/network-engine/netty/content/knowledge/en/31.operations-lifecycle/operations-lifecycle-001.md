# Quyền sở hữu EventLoopGroup, resolver và connection pool

Trong một ứng dụng Netty, `EventLoopGroup`, nhóm phân giải địa chỉ và connection pool đều là tài nguyên sống lâu hơn một request. Chúng tạo hoặc quản lý thread, resolver và socket; vì vậy cần có chủ sở hữu rõ ràng, phạm vi dùng chung hợp lý và thứ tự đóng tài nguyên nhất quán. Bài học này đặt ba thành phần vào cùng một mô hình vòng đời để tránh tạo tài nguyên lặp lại, đóng nhầm tài nguyên đang được dùng hoặc làm cạn pool khi tải tăng.

Phạm vi thuộc module `RUNTIME_NETWORK_ENGINE_NETTY`: xây dựng client/server bất đồng bộ với Netty, tổ chức EventLoop, Channel, pipeline và transport TCP/UDP. Trọng tâm ở đây là quản lý tài nguyên trong suốt thời gian ứng dụng chạy và khi ứng dụng dừng.

## 1. Nhìn tài nguyên theo quyền sở hữu

Một cách tổ chức dễ vận hành là để một thành phần cấp ứng dụng hoặc cấp dịch vụ tạo và sở hữu các tài nguyên hạ tầng. Các client, server và pool sử dụng chúng thông qua cấu hình được truyền vào. Thành phần sử dụng tài nguyên không tự ý đóng tài nguyên dùng chung.

| Tài nguyên | Vai trò | Chủ sở hữu phù hợp | Phạm vi thường dùng |
|---|---|---|---|
| `EventLoopGroup` | Tạo và quản lý các `EventLoop`; đăng ký Channel và thực thi tác vụ I/O | Runtime của ứng dụng hoặc dịch vụ | Dùng chung cho nhiều Channel và nhiều Bootstrap có cùng vòng đời |
| `AddressResolverGroup` | Cung cấp resolver cho các `EventExecutor`/EventLoop và quản lý vòng đời resolver tương ứng | Runtime hoặc client subsystem tạo nhóm resolver | Dùng chung cho các kết nối cần cùng chính sách DNS |
| `ChannelPool` | Quản lý việc tạo, cho mượn, thu hồi và tái sử dụng Channel kết nối tới một đích | Client subsystem sở hữu kết nối tới endpoint đó | Thường một pool cho mỗi endpoint hoặc nhóm cấu hình tương đương |
| `Channel` | Một kết nối cụ thể, cùng pipeline và trạng thái giao thức của nó | Pool quản lý Channel được pool tạo; client quản lý Channel độc lập | Một kết nối TCP hoặc một kết nối transport cụ thể |

Quyền sở hữu có nghĩa là thành phần đó chịu trách nhiệm tạo, cấu hình, đóng và theo dõi trạng thái tài nguyên. Quyền sử dụng chỉ cho phép gọi các thao tác phù hợp trong thời gian tài nguyên còn hoạt động. Chẳng hạn, một pool có thể dùng `EventLoopGroup` của runtime để tạo Channel, nhưng không được shutdown nhóm đó nếu runtime còn server hoặc client khác đang dùng.

```mermaid
flowchart TD
    A[Application Runtime] --> B[EventLoopGroup]
    A --> C[AddressResolverGroup]
    A --> D[Client Subsystem]
    D --> E[Connection Pool]
    E --> F[Channel A]
    E --> G[Channel B]
    B -. đăng ký và chạy I/O .-> F
    B -. đăng ký và chạy I/O .-> G
    C -. phân giải hostname .-> E
```

Sơ đồ thể hiện quan hệ quản lý ở mức kiến trúc. Resolver được Bootstrap sử dụng khi cần phân giải địa chỉ; EventLoopGroup cung cấp EventLoop để đăng ký Channel và xử lý I/O. Pool quản lý các Channel mà nó cho mượn, còn runtime điều phối thời điểm đóng các tài nguyên dùng chung.

## 2. EventLoopGroup: tạo một lần, dùng trong suốt vòng đời dịch vụ

`EventLoopGroup` là nhóm các `EventLoop`. Mỗi EventLoop vừa là executor xử lý tác vụ, vừa là nơi đăng ký và xử lý I/O cho các Channel. Khi Channel được đăng ký, Netty gán Channel vào một EventLoop; trong vòng đời đăng ký đó, các sự kiện I/O và tác vụ gắn với Channel thường được xử lý tuần tự trên EventLoop đã chọn.

Điều này tạo ra hai hệ quả vận hành:

- Tạo `NioEventLoopGroup` cho mỗi request hoặc mỗi kết nối làm tăng số thread và chi phí quản lý tài nguyên không cần thiết. Một nhóm có thể phục vụ nhiều Channel.
- Một handler chặn EventLoop sẽ làm chậm các Channel khác được xử lý trên cùng EventLoop. Không chạy truy vấn đồng bộ chậm, chờ khóa lâu, `sleep`, hoặc xử lý CPU nặng trực tiếp trong luồng I/O.

### 2.1. Phân biệt nhóm cho server và client

Với server TCP dùng `ServerBootstrap`, thường cấu hình hai nhóm:

- **Boss group** đăng ký server Channel và nhận các kết nối mới.
- **Worker group** đăng ký các Channel kết nối của client sau khi accept và xử lý I/O của chúng.

Với client dùng `Bootstrap`, nhóm được cấu hình qua `group(...)`; các Channel client được đăng ký vào nhóm đó. Một `EventLoopGroup` có thể được chia sẻ bởi nhiều Bootstrap và nhiều client nếu chúng thuộc cùng phạm vi quản lý và có chung vòng đời.

```java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup();

ServerBootstrap serverBootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            // Cài đặt decoder, encoder và application handler.
        }
    });
```

Đây là cấu hình minh họa phần sở hữu group; ứng dụng vẫn cần bind server, theo dõi các Channel con và đóng chúng khi dừng. Số thread của group nên được quyết định dựa trên tải I/O, mức xử lý trong handler và tài nguyên máy. Tăng số thread không tự động giải quyết handler bị chặn hoặc xử lý CPU quá tải.

### 2.2. Không gắn vòng đời group vào Channel

Channel sử dụng EventLoop do group cấp, nhưng Channel không sở hữu toàn bộ group. Đóng một Channel chỉ kết thúc kết nối đó; nó không có nghĩa các EventLoop dùng chung cần dừng. Ngược lại, shutdown group có thể khiến nhiều Channel đang đăng ký không còn khả năng tiếp tục I/O.

Vì vậy, tránh các mẫu sau:

```java
// Không nên: tạo và shutdown group cho từng lần gọi.
EventLoopGroup group = new NioEventLoopGroup();
try {
    new Bootstrap().group(group);
    // Thực hiện một kết nối.
} finally {
    group.shutdownGracefully();
}
```

Thay vào đó, tạo group trong constructor hoặc giai đoạn khởi động của runtime/client service, truyền nó vào Bootstrap, rồi chỉ shutdown khi chủ sở hữu bước vào giai đoạn dừng. Nếu nhiều thành phần cùng dùng group, cần một chủ sở hữu cấp cao điều phối shutdown; từng thành phần con không được tự đóng group dùng chung.

## 3. Resolver: chính sách phân giải địa chỉ cũng có vòng đời

Khi kết nối bằng hostname, Netty cần chuyển hostname thành địa chỉ IP trước khi hoàn tất kết nối. `AddressResolverGroup` cung cấp resolver phù hợp với `EventExecutor` và quản lý các resolver được tạo ra cho nhóm executor đó. Có thể cấu hình nhóm resolver vào `Bootstrap` bằng `resolver(...)`.

Netty có nhiều lựa chọn. `DefaultAddressResolverGroup.INSTANCE` dùng cơ chế phân giải địa chỉ mặc định của JVM. Khi cần kiểm soát DNS ở mức ứng dụng, như TTL, negative cache, name server hoặc loại địa chỉ ưu tiên, có thể dùng `DnsAddressResolverGroup` từ module `netty-resolver-dns`.

Không nên mặc định rằng mọi cách phân giải hostname đều có cùng đặc tính bất đồng bộ. Resolver dựa trên cơ chế JVM có thể chịu độ trễ của name service trên hệ điều hành hoặc môi trường triển khai. Nếu yêu cầu độ trễ DNS có thể dự đoán được, cần kiểm soát cache và name server, hoặc muốn tránh phụ thuộc vào đường phân giải đồng bộ của JVM, hãy cân nhắc DNS resolver của Netty và đo hành vi trong môi trường thực tế.

Ví dụ tạo DNS resolver group:

```java
AddressResolverGroup<InetSocketAddress> resolverGroup =
    new DnsAddressResolverGroup(
        new DnsNameResolverBuilder()
            .channelType(NioDatagramChannel.class)
            .nameServerProvider(
                DnsServerAddressStreamProviders.platformDefault())
            .ttl(30, 300)
            .negativeTtl(5));
```

Đoạn mã minh họa chính sách DNS có cache kết quả thành công trong khoảng TTL được cấu hình và cache kết quả âm trong thời gian ngắn. Các giá trị TTL phải phù hợp với chính sách DNS và yêu cầu cập nhật địa chỉ của hệ thống; chúng không phải giá trị tối ưu chung cho mọi môi trường. Khi dùng DNS resolver của Netty, cần có dependency `netty-resolver-dns` tương thích với phiên bản Netty đang dùng.

Gắn resolver group vào Bootstrap:

```java
Bootstrap clientBootstrap = new Bootstrap()
    .group(ioGroup)
    .channel(NioSocketChannel.class)
    .resolver(resolverGroup)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            // Cài đặt pipeline cho kết nối client.
        }
    });
```

Khi dùng `connect(host, port)`, Bootstrap có thể sử dụng resolver đã cấu hình để xử lý hostname. Nếu ứng dụng đã có `InetSocketAddress` được phân giải, cần hiểu rõ địa chỉ đó có còn phù hợp với DNS rotation, failover và thời gian sống của bản ghi hay không.

### 3.1. Chọn resolver theo yêu cầu

| Nhu cầu | Hướng lựa chọn | Điều cần kiểm tra |
|---|---|---|
| Ứng dụng đơn giản, chấp nhận cơ chế phân giải của JVM | `DefaultAddressResolverGroup.INSTANCE` | Hành vi resolver mặc định và tác động của DNS lookup trong môi trường triển khai |
| Cần TTL, negative cache hoặc tùy chỉnh DNS | `DnsAddressResolverGroup` | TTL, name server, timeout, số truy vấn và dependency `netty-resolver-dns` |
| Dùng hostname có nhiều địa chỉ hoặc cần IPv4/IPv6 theo chính sách | Resolver DNS với cấu hình loại địa chỉ phù hợp | Thứ tự địa chỉ, khả năng kết nối và hành vi fallback |

Không nên tạo một `AddressResolverGroup` mới cho từng lần `connect`. Hãy tạo group trong phạm vi runtime/client subsystem và tái sử dụng. Nếu dùng singleton mặc định của Netty, coi đó là tài nguyên dùng chung của thư viện; không đóng singleton từ một thành phần con. Với resolver group do ứng dụng tự tạo, chủ sở hữu của group phải gọi `close()` sau khi subsystem đã ngừng tạo kết nối và không còn thao tác phân giải địa chỉ đang diễn ra.

Resolver group không thay thế `EventLoopGroup` và cũng không phải connection pool. Nó giải quyết tên địa chỉ và quản lý resolver; pool quản lý Channel kết nối đã được tạo. Đóng resolver group quá sớm có thể làm hỏng các lần phân giải hostname tiếp theo, dù các Channel đã kết nối vẫn đang truyền dữ liệu.

## 4. Connection pool: giới hạn và tái sử dụng Channel

Tạo kết nối TCP có chi phí thiết lập socket, bắt tay giao thức và có thể cả TLS. Với client gửi nhiều request tới cùng endpoint, pool giúp tái sử dụng các Channel đang hoạt động và giới hạn số kết nối đồng thời.

Netty cung cấp `ChannelPool`, `SimpleChannelPool` và `FixedChannelPool` trong `io.netty.channel.pool`. `FixedChannelPool` cho phép giới hạn số Channel được acquire đồng thời và số yêu cầu acquire đang chờ. Cần cấu hình giới hạn này theo năng lực của server, giới hạn file descriptor, độ trễ mục tiêu và mức song song của client.

Một pool thường thuộc về client subsystem kết nối tới một endpoint và một bộ cấu hình nhất quán. Ví dụ, pool tới `orders.internal:8443` có thể dùng TLS, timeout và pipeline riêng; không nên tái sử dụng cùng pool cho một endpoint có chính sách TLS hoặc giao thức khác. Nếu hệ thống kết nối tới nhiều endpoint, quản lý pool bằng khóa định danh rõ ràng như host, port, protocol và cấu hình bảo mật.

```java
ChannelPool pool = new FixedChannelPool(
    clientBootstrap,
    new ChannelPoolHandler() {
        @Override
        public void channelCreated(Channel channel) {
            // Ghi nhận metric hoặc trạng thái Channel mới.
            // Pipeline đã được cấu hình bởi Bootstrap.handler(...).
        }

        @Override
        public void channelAcquired(Channel channel) {
            // Ghi nhận lúc Channel được cấp cho một tác vụ.
        }

        @Override
        public void channelReleased(Channel channel) {
            // Ghi nhận lúc Channel được trả lại pool.
        }
    },
    32);
```

Trong ví dụ này, `32` là giới hạn số Channel được pool cấp đồng thời theo constructor đang dùng; con số thực tế phải được đo và cấu hình. Khi đạt giới hạn, yêu cầu acquire có thể phải chờ hoặc thất bại tùy cấu hình timeout và hàng đợi. Cần đặt giới hạn số acquire đang chờ và thời gian chờ để hàng đợi không tăng vô hạn khi server chậm.

### 4.1. Vòng đời một Channel trong pool

```mermaid
stateDiagram-v2
    [*] --> Creating: pool cần kết nối
    Creating --> Idle: kết nối thành công
    Creating --> Closed: kết nối thất bại
    Idle --> Leased: acquire thành công
    Leased --> Idle: release sau khi hoàn tất trao đổi
    Leased --> Closed: lỗi hoặc trạng thái giao thức không an toàn
    Closed --> Creating: pool tạo kết nối thay thế
    Idle --> Closed: pool đóng hoặc loại bỏ Channel
    Closed --> [*]
```

Một lần `acquire()` tạo ra một lease: tác vụ hiện tại chịu trách nhiệm hoàn tất trao đổi giao thức rồi trả Channel về pool đúng một lần. Nếu thao tác lỗi làm Channel không còn an toàn để tái sử dụng, cần đóng hoặc loại Channel theo chính sách pool/health check. Không giữ Channel vô thời hạn sau khi acquire; việc đó làm giảm số kết nối khả dụng và có thể khiến các tác vụ khác chờ mãi.

### 4.2. Acquire và release phải bao trọn request/response

Các API pool là bất đồng bộ. `pool.acquire()` trả về một Netty `Future<Channel>`; `pool.release(channel)` cũng trả về Future. Tác vụ chỉ được release sau khi toàn bộ trao đổi đã kết thúc, ví dụ response tương ứng đã được nhận và giải mã.

```java
pool.acquire().addListener((Future<Channel> acquireFuture) -> {
    if (!acquireFuture.isSuccess()) {
        result.completeExceptionally(acquireFuture.cause());
        return;
    }

    Channel channel = acquireFuture.getNow();
    CompletionStage<Response> exchange = sendAndReceive(channel, request);

    exchange.whenComplete((response, error) -> {
        if (error != null) {
            // Nếu Channel có thể còn dữ liệu dở dang hoặc trạng thái giao thức
            // không xác định, hãy loại bỏ nó theo chính sách của ứng dụng.
            channel.close().addListener(closeFuture ->
                pool.release(channel).addListener(releaseFuture ->
                    result.completeExceptionally(error)));
            return;
        }

        pool.release(channel).addListener(releaseFuture -> {
            if (!releaseFuture.isSuccess()) {
                result.completeExceptionally(releaseFuture.cause());
            } else {
                result.complete(response);
            }
        });
    });
});
```

Đây là khung minh họa luồng bất đồng bộ; `sendAndReceive(...)` và `result` là thành phần do ứng dụng định nghĩa. Trong triển khai thực tế, cần xử lý riêng trường hợp release thất bại sau khi đã có response, bảo đảm hoàn tất `result` đúng một lần, và kiểm tra cách pool đang dùng xử lý Channel đã đóng. Với `FixedChannelPool`, việc trả lại lease là cần thiết để pool cập nhật số lượng Channel đang được mượn và phục vụ yêu cầu đang chờ.

Không được release ngay sau `writeAndFlush()` nếu response vẫn chưa đến. Hoàn tất ghi dữ liệu chỉ chứng minh thao tác ghi đã được xử lý ở tầng transport; nó không chứng minh server đã xử lý request hoặc client đã nhận response. Cũng không nên cho hai request độc lập cùng sử dụng một Channel theo kiểu request/response tuần tự nếu giao thức không hỗ trợ ghép cặp response an toàn. Với giao thức multiplexing như HTTP/2, nhiều stream có thể dùng chung một Channel nhưng cần quản lý stream và giới hạn đồng thời theo cơ chế của giao thức.

### 4.3. Backpressure và độ khỏe của pool

Pool chỉ có ích khi giới hạn của nó phản ánh năng lực thực tế. Theo dõi ít nhất:

- Số Channel đang được acquire, số Channel idle và số yêu cầu đang chờ.
- Thời gian chờ acquire, thời gian kết nối và thời gian hoàn tất request.
- Tỷ lệ acquire timeout, connect failure, Channel bị đóng và release failure.
- Số lần tạo kết nối mới, số lần tái sử dụng và số Channel bị loại bỏ bởi health check.

Nếu thời gian acquire tăng, hàng đợi chờ tăng liên tục hoặc tỷ lệ timeout cao, có thể pool quá nhỏ, lease bị giữ quá lâu, server phản hồi chậm hoặc lưu lượng vượt năng lực xử lý. Tăng `maxConnections` một cách máy móc có thể chuyển áp lực sang server và làm tình trạng tệ hơn. Hãy kiểm tra thời gian giữ lease và năng lực endpoint trước khi tăng giới hạn.

Nên đặt timeout cho connect, acquire và request ở các tầng tương ứng. Timeout acquire bảo vệ hàng đợi pool; connect timeout giới hạn thời gian thiết lập kết nối; request timeout giới hạn thời gian chờ phản hồi theo giao thức. Đây là các giới hạn khác nhau và cần được đo riêng. Health check chỉ xác định một số điều kiện sống của Channel; nó không bảo đảm server vẫn có thể xử lý đúng nghiệp vụ.

## 5. Phối hợp vòng đời của ba tài nguyên

Thứ tự khởi tạo và đóng phải phản ánh quan hệ phụ thuộc:

1. Runtime tạo `EventLoopGroup`.
2. Runtime tạo resolver group nếu ứng dụng sở hữu resolver riêng.
3. Client subsystem cấu hình `Bootstrap` với group và resolver, sau đó tạo pool.
4. Pool tạo và quản lý các Channel khi có yêu cầu kết nối.
5. Khi dừng, ứng dụng ngừng nhận công việc mới và ngừng cấp lease mới.
6. Chờ các lease đang hoạt động hoàn tất trong thời hạn cho phép; sau đó đóng hoặc loại bỏ các Channel còn lại và đóng pool.
7. Đóng resolver group do ứng dụng sở hữu.
8. Cuối cùng shutdown `EventLoopGroup` và chờ Future kết thúc trên luồng điều phối shutdown.

Nếu một `EventLoopGroup` được chia sẻ giữa nhiều client subsystem hoặc cả server, chỉ runtime cấp cao nhất mới shutdown group đó sau khi tất cả thành phần phụ thuộc đã dừng. Một pool không được đóng group của client khác chỉ vì pool của nó đã đóng.

### 5.1. Ví dụ quản lý group của server

Server cần theo dõi cả server Channel lẫn các Channel kết nối đã accept. Đóng server Channel dừng việc nhận kết nối mới; các kết nối hiện hữu cần được drain hoặc đóng theo chính sách ứng dụng. `ChannelGroup` là một cách thuận tiện để tập hợp các Channel con.

```java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup();
ChannelGroup childChannels =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
Channel serverChannel = null;

try {
    ServerBootstrap bootstrap = new ServerBootstrap()
        .group(bossGroup, workerGroup)
        .channel(NioServerSocketChannel.class)
        .childHandler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel channel) {
                childChannels.add(channel);
                // Cài đặt pipeline cho kết nối mới.
            }
        });

    serverChannel = bootstrap.bind(8080).sync().channel();
    serverChannel.closeFuture().sync();
} finally {
    if (serverChannel != null) {
        serverChannel.close().syncUninterruptibly();
    }
    childChannels.close().awaitUninterruptibly();
    workerGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS)
        .syncUninterruptibly();
    bossGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS)
        .syncUninterruptibly();
}
```

Đoạn mã giả định phần khởi tạo và shutdown chạy trên luồng điều phối của ứng dụng. Không gọi `sync()`, `await()` hoặc chờ shutdown đồng bộ từ chính EventLoop đang xử lý Channel, vì thao tác đó có thể chặn EventLoop và gây deadlock hoặc làm I/O ngừng tiến triển. Với server cần graceful drain, hãy ngừng nhận request mới, chờ request đang xử lý trong một thời hạn, rồi mới đóng các Channel con.

### 5.2. Trình tự shutdown cho client subsystem

Với client dùng pool, có thể tổ chức shutdown theo giao diện cấp dịch vụ như sau:

```java
void stopClientSubsystem() {
    acceptingRequests.set(false);  // Từ chối công việc mới.
    stopNewPoolAcquires();         // Không cấp thêm lease.
    awaitOutstandingLeases();      // Chờ trong thời hạn cấu hình.

    pool.close();                  // Đóng pool và Channel idle do pool quản lý.
    resolverGroup.close();         // Chỉ đóng nếu subsystem sở hữu group này.

    ioGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS)
        .syncUninterruptibly();    // Chỉ runtime sở hữu group mới thực hiện.
}
```

Các hàm `stopNewPoolAcquires`, `awaitOutstandingLeases` và `acceptingRequests` là logic điều phối của ứng dụng, không phải API Netty. Cần thiết kế hàng rào ngừng acquire để không xuất hiện lease mới trong lúc drain. Nếu `ioGroup` được chia sẻ, việc shutdown phải chuyển lên runtime; subsystem chỉ đóng pool và resolver group mà nó thực sự sở hữu.

`shutdownGracefully(...)` khởi động quá trình dừng có trật tự và trả về Future. Có thể chờ Future từ thread shutdown của ứng dụng để biết group đã kết thúc. Không chờ Future này trong handler hoặc EventLoop. Thời hạn shutdown nên đủ cho các tác vụ đang chạy kết thúc nhưng vẫn có giới hạn để tiến trình không treo vô hạn.

## 6. Các lỗi vòng đời thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Tạo EventLoopGroup trong mỗi request | Nhiều thread, tăng chi phí và khó kiểm soát shutdown | Tạo group ở cấp runtime/service và tái sử dụng |
| Pool tự shutdown EventLoopGroup dùng chung | Client hoặc server khác mất khả năng I/O | Tách rõ quyền sở hữu; chỉ runtime sở hữu group mới shutdown |
| Đóng resolver trước khi ngừng tạo kết nối | Các lần connect cần DNS có thể thất bại | Ngừng request/acquire mới, drain kết nối rồi đóng resolver |
| Release Channel ngay sau khi ghi request | Response có thể đến khi Channel đã được cấp cho request khác | Chỉ release sau khi trao đổi giao thức hoàn tất |
| Không release khi xử lý lỗi | Pool cạn lease dù Channel không còn được sử dụng | Dùng một đường hoàn tất bảo đảm release hoặc loại Channel đúng cách |
| Hàng đợi acquire không có giới hạn | Bộ nhớ và độ trễ tăng khi endpoint quá tải | Giới hạn pending acquire, đặt timeout và trả lỗi có kiểm soát |
| Dùng chung pool cho endpoint/cấu hình khác nhau | Sai đích kết nối hoặc sai chính sách bảo mật | Định danh pool theo endpoint và cấu hình giao thức/TLS |
| Chờ đồng bộ trên EventLoop | Chặn I/O, có thể deadlock | Chuyển chờ sang thread điều phối hoặc nối chuỗi Future/CompletionStage |
| Shutdown group trước khi đóng Channel | Channel bị gián đoạn và tác vụ đóng có thể không hoàn tất như dự kiến | Đóng server/client Channel và pool trước, group sau cùng |

Một dấu hiệu quan trọng là lỗi chỉ xuất hiện khi tải cao hoặc khi deploy/restart: pool có thể đang giữ lease quá lâu, pending acquire không được giới hạn, hoặc shutdown diễn ra khi Channel vẫn có request đang chạy. Hãy đối chiếu metric pool với log vòng đời Channel và trạng thái EventLoop để tìm đúng điểm nghẽn.

## 7. Nguyên tắc thiết kế có thể áp dụng

- Ghi rõ ai tạo và ai đóng từng `EventLoopGroup`, `AddressResolverGroup` và `ChannelPool` trong sơ đồ thành phần hoặc tài liệu vận hành.
- Tạo group và resolver ở cấp phù hợp với vòng đời của dịch vụ; tránh khởi tạo chúng trong handler hoặc đường xử lý request.
- Chia sẻ EventLoopGroup khi các thành phần có vòng đời tương thích; không chia sẻ tài nguyên chỉ vì tiện nếu chính sách shutdown của chúng khác nhau.
- Tạo pool theo endpoint và cấu hình kết nối; đặt giới hạn kết nối, pending acquire và timeout có căn cứ.
- Xem mỗi lần acquire là một lease cần được hoàn tất đúng một lần, kể cả khi request thất bại hoặc Channel bị đóng.
- Không chặn EventLoop; mọi thao tác chờ shutdown hoặc drain phải được điều phối từ thread bên ngoài EventLoop.
- Khi shutdown, ngừng công việc mới, drain công việc đang chạy, đóng pool/resolver thuộc sở hữu của subsystem rồi mới đóng EventLoopGroup ở cấp runtime.
- Đo thời gian acquire, số lease, số Channel idle, connect failure và thời gian shutdown để phát hiện lỗi vận hành sớm.

Khi áp dụng các nguyên tắc này, vòng đời của thread I/O, phân giải hostname và kết nối được quản lý theo cùng một ranh giới sở hữu. Điều đó giúp client/server Netty dùng lại tài nguyên ổn định, giới hạn áp lực lên endpoint và dừng dịch vụ có kiểm soát.
