# Giới hạn số kết nối theo máy chủ và danh tính

Một TCP server không thể duy trì số connection vô hạn. Mỗi Channel sử dụng socket và tài nguyên hệ điều hành, pipeline handler, EventLoop scheduling, decoder cumulation, ByteBuf, TLS state, session metadata và có thể cả request/response đang chờ. Nếu chỉ đặt một giới hạn tổng, một client có thể chiếm phần lớn tài nguyên. Nếu chỉ giới hạn theo IP, nhiều người dùng chung NAT có thể chặn lẫn nhau; một đối tượng tấn công cũng có thể phân tán kết nối qua nhiều địa chỉ.

Admission control vì vậy thường cần nhiều lớp: **giới hạn toàn máy chủ**, **giới hạn theo địa chỉ peer trước xác thực**, và **giới hạn theo danh tính đã xác thực**. Mỗi connection được cấp một quota lease và phải trả lease đúng một lần khi Channel đóng. Các giới hạn này cần phối hợp với handshake timeout, giới hạn request in-flight, backpressure, giới hạn bộ nhớ và quota cấp cụm nếu server chạy nhiều instance.

Bài thuộc chương **TCP server** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module học cách xây dựng client/server bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và TCP/UDP; đồng thời quản lý ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel và tránh chặn EventLoop. Bài này tập trung vào giới hạn connection theo máy chủ và danh tính, cách triển khai an toàn trong Netty 4.x và kiểm thử vòng đời quota.

## 1. Vì sao phải giới hạn connection?

Một connection không chỉ là một socket. Trong server Netty, mỗi Channel có thể kéo theo:

- Socket và tài nguyên hệ điều hành.
- Đối tượng Channel, pipeline, handler và metadata.
- EventLoop registration và các task đang chờ.
- Decoder cumulation, inbound/outbound ByteBuf và TLS buffers.
- Session, principal, request map và timeout.
- Queue công việc backend, response đang chờ ghi và callback bất đồng bộ.

Nếu server nhận connection vô hạn, tài nguyên có thể cạn trước khi CPU đạt mức cao. Server có thể gặp lỗi mở file/socket, direct memory tăng, heap pressure, EventLoop lag hoặc backend queue bị nghẽn.

~~~text
Client connections
       |
       v
+--------------------------+
| TCP listener / accept    |
+--------------------------+
       |
       v
+--------------------------+
| Global server quota      |  tổng số Channel
+--------------------------+
       |
       v
+--------------------------+
| Pre-auth IP quota        |  nguồn mạng đã xác minh
+--------------------------+
       |
       v
+--------------------------+
| TLS + protocol handshake |
+--------------------------+
       |
       v
+--------------------------+
| Authentication           |
+--------------------------+
       |
       v
+--------------------------+
| Per-identity quota       |  tenant + principal
+--------------------------+
       |
       v
+--------------------------+
| Active session           |
+--------------------------+
~~~

**Giới hạn connection không thay thế giới hạn request.** Một client chỉ mở một connection vẫn có thể gửi hàng nghìn request đồng thời, giữ nhiều response hoặc tạo payload lớn. Ngược lại, một client có thể cần nhiều connection hợp lệ cho nhiều thiết bị hoặc luồng công việc. Hãy xác định rõ tài nguyên nào đang được giới hạn.

## 2. Ba lớp quota thường cần có

### 2.1. Giới hạn toàn máy chủ

Giới hạn tổng số Channel mà một server process chấp nhận duy trì. Ví dụ server chỉ cho phép tối đa 20.000 connection đồng thời. Khi đạt ngưỡng, connection mới bị từ chối hoặc đóng sớm theo chính sách.

Global limit bảo vệ tổng tài nguyên của process, nhưng không ngăn một IP hoặc một danh tính chiếm phần lớn quota.

### 2.2. Giới hạn theo địa chỉ IP trước xác thực

Giới hạn số connection đang mở từ cùng một địa chỉ nguồn. Đây là lớp hữu ích trước khi server biết client là ai.

IP limit có các hạn chế:

- Nhiều người dùng có thể chia sẻ một địa chỉ NAT, proxy doanh nghiệp hoặc mạng di động.
- Một người dùng có thể thay đổi địa chỉ IP hoặc dùng nhiều mạng.
- IPv6 privacy addresses có thể thay đổi theo thời gian.
- Nếu server nằm sau load balancer, địa chỉ socket nhìn thấy có thể chỉ là IP của proxy.

Vì vậy IP quota là **tín hiệu admission và chống lạm dụng**, không phải danh tính người dùng.

### 2.3. Giới hạn theo danh tính sau xác thực

Sau khi TLS/application authentication thành công, server có thể giới hạn số connection theo principal, tenant hoặc tài khoản. Ví dụ một tài khoản chỉ được duy trì tối đa 5 session đồng thời.

Identity quota phải dùng định danh chuẩn do authentication service cấp, không lấy username/header do client tự khai báo làm khóa quota. Với hệ thống multi-tenant, khóa nên bao gồm issuer, tenant và subject để tránh hai principal cùng tên bị gộp nhầm.

| Lớp | Thời điểm áp dụng | Khóa | Mục tiêu |
|---|---|---|---|
| Global server | Khi Channel được accept/active | Server process hoặc instance | Bảo vệ tổng tài nguyên |
| Per-IP | Trước authentication | Địa chỉ peer đã chuẩn hóa | Hạn chế một nguồn tạo nhiều connection |
| Per-identity | Sau authentication | Principal canonical | Công bằng theo người dùng/tenant |
| Per-tenant | Sau khi xác định tenant | Tenant ID | Bảo vệ ngân sách từng khách hàng |
| Per-device | Sau xác thực thiết bị | Device ID đã xác minh | Hạn chế một thiết bị chiếm session |
| In-flight requests | Sau khi parse request | Channel/principal/tenant | Bảo vệ backend và queue |

Không nhất thiết phải bật mọi lớp. Chọn theo threat model, loại client và ngân sách tài nguyên.

## 3. Phân biệt accept backlog và số connection đang hoạt động

Trong Netty, server TCP dùng `ServerBootstrap` để bind listener và nhận child Channel. Có hai khái niệm dễ bị nhầm:

- `SO_BACKLOG` điều chỉnh kích thước hàng đợi kết nối chờ được accept theo hành vi hệ điều hành.
- Global connection quota trong ứng dụng giới hạn số child Channel mà process cho phép duy trì sau khi chúng được accept và pipeline bắt đầu hoạt động.

~~~text
Client SYN
   |
   v
TCP stack / listen backlog
   |
   | kết nối hoàn tất, chờ accept
   v
Netty accept loop
   |
   v
Child SocketChannel được tạo
   |
   v
channelActive -> application admission quota
   |
   +---- quota OK ----> tiếp tục pipeline
   |
   +---- quota full --> close child Channel
~~~

`SO_BACKLOG` **không phải** giới hạn số connection đồng thời. Tăng backlog không làm server có khả năng phục vụ nhiều session hơn; nó chỉ thay đổi cách hệ điều hành xếp hàng connection chờ accept. Giới hạn file descriptor, kernel TCP settings và container limits vẫn cần được tính riêng.

Admission handler ở `channelActive` có thể đóng một Channel ngay khi quota đầy, nhưng socket đã được accept trong một khoảng thời gian ngắn. Nếu cần từ chối sớm hơn ở tầng mạng, có thể dùng load balancer, firewall, proxy hoặc giới hạn accept/connection tại hạ tầng; ứng dụng vẫn cần quota nội bộ vì các lớp ngoài không thay thế được kiểm soát theo identity.

## 4. IP quota phải tính đúng địa chỉ peer

Với child `SocketChannel`, địa chỉ nguồn TCP có thể đọc từ `channel.remoteAddress()`:

~~~java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketAddress;

static InetAddress peerAddress(SocketAddress remote) {
    if (!(remote instanceof InetSocketAddress address)) {
        return null;
    }
    return address.getAddress(); // Có thể null nếu chưa resolve.
}
~~~

Địa chỉ này là địa chỉ peer mà socket nhìn thấy. Nếu server nằm sau proxy/load balancer, peer có thể là proxy. Không được lấy header như `X-Forwarded-For` từ bất kỳ client nào rồi dùng nó làm khóa quota; client có thể giả mạo header đó.

Nếu cần địa chỉ client gốc:

1. Chỉ tin metadata địa chỉ từ proxy nằm trong danh sách trusted proxies.
2. Proxy phải xóa header do client gửi và tự ghi giá trị đã xác minh.
3. Xác định rõ thứ tự và quy tắc parse chuỗi proxy chain.
4. Giới hạn số hop và từ chối format sai.
5. Không dùng IP được proxy báo như danh tính xác thực.

Nếu sử dụng PROXY protocol, chỉ bật decoder trên listener được bảo vệ để client Internet không thể giả mạo metadata đó trực tiếp.

### NAT và fairness

Một mạng văn phòng có thể có hàng trăm thiết bị cùng đi ra qua một IP public. Nếu giới hạn chỉ 10 connection/IP, một tổ chức có thể bị từ chối dù mỗi người dùng đều hợp lệ. Với hệ thống consumer, IP quota có thể đặt tương đối rộng, kết hợp giới hạn theo identity sau auth.

IPv6 cũng cần chính sách rõ: giới hạn theo địa chỉ đầy đủ, theo prefix hoặc theo một nhóm mạng. Gộp toàn bộ một prefix quá rộng có thể ảnh hưởng người dùng không liên quan; dùng địa chỉ đầy đủ có thể bị né bằng privacy address. Đây là quyết định vận hành, không có một prefix phù hợp cho mọi mạng.

## 5. Identity quota chỉ áp dụng sau xác thực thành công

Trước authentication, server chưa biết principal thật. Một client có thể gửi tên tài khoản của người khác, tenant ID tùy ý hoặc device ID giả. Vì vậy:

- Dùng IP/global quota và handshake timeout trước xác thực.
- Chỉ cấp identity lease sau khi authentication service xác minh thành công.
- Khóa quota bằng canonical principal, không dùng display name hoặc trường client tự gửi.
- Với multi-tenant, bao gồm issuer và tenant trong khóa.
- Nếu một Channel đổi principal sau khi xác thực, phải có quy trình chuyển quota rõ ràng.
- Khi Channel đóng, identity lease phải được trả cùng global/IP leases.

Ví dụ khóa danh tính có thể là một record:

~~~java
record PrincipalKey(
        String issuer,
        String tenantId,
        String subjectId) {

    PrincipalKey {
        if (issuer == null || issuer.isBlank()
                || tenantId == null || tenantId.isBlank()
                || subjectId == null || subjectId.isBlank()) {
            throw new IllegalArgumentException(
                    "principal key must be canonical and non-empty");
        }
    }
}
~~~

Đừng ghép chuỗi bằng dấu phân cách tùy ý nếu thành phần có thể chứa chính dấu phân cách đó. Một record hoặc cấu trúc key có equality rõ ràng giúp tránh collision do cách serialize không nhất quán.

### Giới hạn trước và sau authentication

| Giai đoạn | Quota nên dùng | Rủi ro cần chặn |
|---|---|---|
| TCP accept/Channel active | Global + per-IP | Connection flood |
| TLS handshake | Global + per-IP + handshake concurrency | Chiếm socket và CPU TLS |
| Application HELLO/AUTH | Global + per-IP + handshake timeout/retry | Giữ connection chưa xác thực |
| Authenticated session | Global + per-IP + identity + tenant/device nếu cần | Một principal chiếm nhiều session |
| Request processing | In-flight count/bytes + backend queue | Một session gửi quá nhiều request |
| Outbound | Pending bytes + writable state | Client đọc chậm giữ memory |

Không đợi đến lúc authentication hoàn tất mới giới hạn connection. Một lượng lớn connection chưa xác thực vẫn có thể tiêu thụ socket, TLS state, ByteBuf và EventLoop tasks.

## 6. Cấp và trả quota như một lease

Mỗi lần tăng counter cần có một quyền sở hữu rõ ràng. Khi Channel được admission, cấp global lease và IP lease. Sau khi xác thực, cấp identity lease. Khi Channel đóng, trả identity lease nếu có, rồi trả IP và global lease.

~~~text
Channel accepted
     |
     v
tryAcquireGlobal()
     |
     v
tryAcquireIp()
     |
     v
TLS / application authentication
     |
     v
tryAcquireIdentity()
     |
     v
ACTIVE SESSION
     |
     v
channelInactive / cleanup
     |
     +--> releaseIdentity() (nếu có)
     +--> releaseIp()
     +--> releaseGlobal()
~~~

Đường từ chối cũng phải hoàn tác các lease đã cấp. Ví dụ global đã tăng nhưng IP quota thất bại thì global phải giảm ngay. Nếu không, mỗi lần từ chối lại làm counter bị rò.

**Không dùng số lần gọi `channelActive` làm số lần release.** Lifecycle có thể có nhiều nhánh: từ chối ngay, Channel đóng bất thường, handshake timeout, exception, server shutdown hoặc handler bị gỡ. Hãy giữ trạng thái lease theo Channel và làm cleanup idempotent.

## 7. Triển khai ConnectionQuota an toàn khi nhiều EventLoop cùng cấp phát

Nhiều EventLoop có thể xử lý Channel đồng thời. Dùng `AtomicInteger` cho tổng server và `ConcurrentHashMap.compute()` để cập nhật count theo từng key. Không dùng chuỗi thao tác `get -> if -> put` riêng rẽ vì hai thread có thể cùng nhìn thấy quota còn chỗ và cùng vượt giới hạn.

~~~java
import java.net.InetAddress;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class ConnectionQuota {
    private final int maxServer;
    private final int maxPerIp;
    private final int maxPerIdentity;

    private final AtomicInteger activeServer = new AtomicInteger();
    private final ConcurrentMap<InetAddress, Integer> byIp =
            new ConcurrentHashMap<>();
    private final ConcurrentMap<PrincipalKey, Integer> byIdentity =
            new ConcurrentHashMap<>();

    public ConnectionQuota(
            int maxServer, int maxPerIp, int maxPerIdentity) {
        if (maxServer <= 0 || maxPerIp <= 0 || maxPerIdentity <= 0) {
            throw new IllegalArgumentException("limits must be positive");
        }
        this.maxServer = maxServer;
        this.maxPerIp = maxPerIp;
        this.maxPerIdentity = maxPerIdentity;
    }

    public boolean tryAcquireServer() {
        for (;;) {
            int current = activeServer.get();
            if (current >= maxServer) {
                return false;
            }
            if (activeServer.compareAndSet(current, current + 1)) {
                return true;
            }
        }
    }

    public void releaseServer() {
        int remaining = activeServer.decrementAndGet();
        if (remaining < 0) {
            activeServer.incrementAndGet();
            throw new IllegalStateException("server quota released twice");
        }
    }

    public boolean tryAcquireIp(InetAddress ip) {
        return ip != null && tryAcquire(byIp, ip, maxPerIp);
    }

    public void releaseIp(InetAddress ip) {
        release(byIp, ip);
    }

    public boolean tryAcquireIdentity(PrincipalKey principal) {
        if (principal == null) {
            return false;
        }
        return tryAcquire(byIdentity, principal, maxPerIdentity);
    }

    public void releaseIdentity(PrincipalKey principal) {
        release(byIdentity, principal);
    }

    private static <K> boolean tryAcquire(
            ConcurrentMap<K, Integer> counts, K key, int limit) {
        AtomicBoolean acquired = new AtomicBoolean();
        counts.compute(key, (ignored, current) -> {
            int count = current == null ? 0 : current;
            if (count >= limit) {
                return current;
            }
            acquired.set(true);
            return count + 1;
        });
        return acquired.get();
    }

    private static <K> void release(
            ConcurrentMap<K, Integer> counts, K key) {
        AtomicBoolean released = new AtomicBoolean();
        counts.computeIfPresent(key, (ignored, current) -> {
            if (current <= 1) {
                released.set(true);
                return null;
            }
            released.set(true);
            return current - 1;
        });
        if (!released.get()) {
            throw new IllegalStateException(
                    "quota lease released twice or missing");
        }
    }

    public int activeServerConnections() {
        return activeServer.get();
    }

    public int activeForIp(InetAddress ip) {
        return byIp.getOrDefault(ip, 0);
    }

    public int activeForIdentity(PrincipalKey principal) {
        return byIdentity.getOrDefault(principal, 0);
    }
}
~~~

`ConcurrentHashMap.compute()` thực hiện cập nhật nguyên tử cho từng key. Hai IP khác nhau có thể được xử lý song song; cùng một IP được tuần tự hóa trong thao tác compute tương ứng. Global counter dùng CAS để không vượt giới hạn khi nhiều EventLoop cùng nhận Channel.

Code này là quota **trong một JVM**. Nó không tạo ra giới hạn chính xác toàn cluster nếu server có nhiều process hoặc nhiều pod. Cũng cần cân nhắc chi phí compute khi một IP rất nóng; quota là admission path nên nên đo dưới tải thực.

## 8. Gắn lease với vòng đời Channel

Handler admission được cài riêng cho mỗi child Channel và giữ thông tin lease đã cấp. Ví dụ sau áp dụng global + per-IP khi Channel active, rồi cung cấp phương thức để authentication handler cấp identity quota.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketAddress;

public final class ConnectionAdmissionHandler
        extends ChannelInboundHandlerAdapter {

    private final ConnectionQuota quota;
    private final InetAddress testPeerOverride;

    private InetAddress peerIp;
    private PrincipalKey identityKey;
    private boolean serverLease;
    private boolean ipLease;
    private boolean identityLease;

    public ConnectionAdmissionHandler(ConnectionQuota quota) {
        this(quota, null);
    }

    // Package-private seam để test EmbeddedChannel không cần socket thật.
    ConnectionAdmissionHandler(
            ConnectionQuota quota, InetAddress testPeerOverride) {
        this.quota = quota;
        this.testPeerOverride = testPeerOverride;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        InetAddress remoteIp = resolvePeerIp(ctx.channel().remoteAddress());

        if (remoteIp == null || !quota.tryAcquireServer()) {
            ctx.close();
            return;
        }
        serverLease = true;

        if (!quota.tryAcquireIp(remoteIp)) {
            releaseAll();
            ctx.close();
            return;
        }

        peerIp = remoteIp;
        ipLease = true;
        ctx.fireChannelActive();
    }

    private InetAddress resolvePeerIp(SocketAddress remote) {
        if (testPeerOverride != null) {
            return testPeerOverride;
        }
        if (!(remote instanceof InetSocketAddress address)) {
            return null;
        }
        return address.getAddress();
    }

    /** Gọi sau khi authentication đã xác minh principal. */
    public boolean onAuthenticated(
            ChannelHandlerContext ctx, PrincipalKey principal) {

        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException(
                    "identity quota must be acquired on Channel EventLoop");
        }
        if (!ctx.channel().isActive()
                || principal == null) {
            ctx.close();
            return false;
        }

        if (identityLease) {
            if (identityKey.equals(principal)) {
                return true;
            }
            // Đổi principal cần một thủ tục transfer quota riêng.
            ctx.close();
            return false;
        }

        if (!quota.tryAcquireIdentity(principal)) {
            ctx.close();
            return false;
        }

        identityKey = principal;
        identityLease = true;
        return true;
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        releaseAll();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        // Không cho việc gỡ admission handler làm Channel đang sống
        // thoát khỏi quota accounting.
        if (ctx.channel().isActive()) {
            ctx.close().addListener(future -> releaseAll());
        } else {
            releaseAll();
        }
        super.handlerRemoved(ctx);
    }

    private void releaseAll() {
        if (identityLease) {
            quota.releaseIdentity(identityKey);
            identityLease = false;
            identityKey = null;
        }
        if (ipLease) {
            quota.releaseIp(peerIp);
            ipLease = false;
            peerIp = null;
        }
        if (serverLease) {
            quota.releaseServer();
            serverLease = false;
        }
    }
}
~~~

Handler không có `@Sharable` vì nó giữ state lease riêng cho một Channel. Mọi thay đổi state/lease của handler được thực hiện trên EventLoop của Channel. Khi `channelInactive` và `handlerRemoved` cùng dẫn đến cleanup, các boolean lease đảm bảo mỗi quota được trả tối đa một lần.

Trong ứng dụng thật, hãy giữ admission handler trong pipeline suốt đời Channel. Việc gỡ handler khi Channel còn active sẽ đóng Channel theo ví dụ để tránh bỏ qua quota. Nếu cần thay đổi principal trong cùng session, hãy định nghĩa thao tác transfer: acquire quota mới trước, rồi release quota cũ sau khi chuyển thành công.

## 9. Gọi identity quota sau khi authentication hoàn tất

Authentication có thể chạy bất đồng bộ, ví dụ cần gọi identity provider hoặc kiểm tra chữ ký. Không được block EventLoop bằng JDBC, HTTP client đồng bộ hoặc `Future.get()`.

~~~text
Channel EventLoop
      |
      | HELLO / AUTH
      v
Authentication handler
      |
      | submit bounded task
      v
Business executor
      |
      | verify credentials / token
      v
Authentication result
      |
      | schedule back to Channel EventLoop
      v
ConnectionAdmissionHandler.onAuthenticated(...)
      |
      +---- quota granted ---> ACTIVE session
      |
      +---- quota full ------> close / generic limit response
~~~

Ví dụ tích hợp trong callback:

~~~java
// Callback có thể hoàn tất trên worker thread.
void onAuthenticationResult(
        ChannelHandlerContext ctx,
        PrincipalKey principalKey,
        boolean authenticated) {

    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return; // Connection đã đóng trong lúc auth chạy.
        }
        if (!authenticated) {
            ctx.close();
            return;
        }

        ConnectionAdmissionHandler admission =
                ctx.pipeline().get(ConnectionAdmissionHandler.class);

        if (admission == null
                || !admission.onAuthenticated(ctx, principalKey)) {
            return;
        }

        // Chỉ chuyển session sang ACTIVE sau khi identity lease được cấp.
        activateSession(ctx, principalKey);
    });
}
~~~

Callback truyền trực tiếp `PrincipalKey` đã được authentication service xác minh vào quota manager, tránh phải serialize thành chuỗi có nguy cơ collision. `activateSession` chỉ cập nhật session sau khi identity quota được cấp. Nếu callback chạy sau khi Channel đã đóng, không cấp quota và không tạo session.

Nếu EventLoop đang shutdown và không nhận task callback, ứng dụng cần cleanup tài nguyên authentication result ở phía executor. Không chuyển ByteBuf inbound sang worker chỉ để xác thực nếu có thể chuyển DTO/token đã copy; nếu bắt buộc giữ ByteBuf thì phải retain/copy và release đúng mọi nhánh.

## 10. Tích hợp vào ServerBootstrap

Admission handler phải được đặt sớm trong pipeline của child Channel để giới hạn global/IP trước TLS handshake và application parsing:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class QuotaTcpServer {
    private QuotaTcpServer() {}

    public static Channel bind(
            int port,
            EventLoopGroup boss,
            EventLoopGroup workers,
            ConnectionQuota quota) throws InterruptedException {

        return new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 512)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                        new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                                "admission",
                                new ConnectionAdmissionHandler(quota));

                        // TLS, frame decoder, codec, authentication
                        // và business handlers được cài sau admission.
                        installProtocolHandlers(ch.pipeline());
                    }
                })
                .bind(port)
                .sync() // Chỉ gọi từ startup thread.
                .channel();
    }

    private static void installProtocolHandlers(
            io.netty.channel.ChannelPipeline pipeline) {
        // Ứng dụng cài SslHandler, frame decoder,
        // authentication handler và business handler tại đây.
    }
}
~~~

`SO_BACKLOG` điều chỉnh accept queue; `ConnectionQuota` mới là giới hạn Channel của ứng dụng. `SO_KEEPALIVE` hỗ trợ phát hiện một số kết nối peer chết theo chính sách hệ điều hành, nhưng không thay idle timeout của protocol. Watermark là tín hiệu backpressure outbound, không phải tổng quota connection.

Trong production, boss/worker group và server Channel cần lifecycle coordinator để shutdown có deadline. Khi shutdown, dừng nhận connection mới, đóng hoặc drain child channels theo policy, để `channelInactive` trả lease, rồi mới dừng EventLoop groups.

## 11. Giới hạn handshake và connection chưa xác thực

Global/IP quota bảo vệ số Channel, nhưng một client có thể giữ connection chưa xác thực trong thời gian dài. Cần thêm:

- TLS handshake timeout.
- Application HELLO/AUTH deadline.
- Giới hạn số lần auth thất bại theo IP và principal đã xác minh.
- Giới hạn số handshake đang xử lý đồng thời.
- Bounded executor cho công việc xác thực.
- Rate limit cho các message bootstrap.
- Generic error hoặc close policy không tiết lộ số session hiện tại của tài khoản.

Có thể dùng SSL handshake timeout của Netty SSL handler tùy phiên bản API và `IdleStateHandler` cho application inactivity. Không nên dùng một timeout duy nhất cho mọi giai đoạn nếu TLS handshake và authentication có ngân sách thời gian khác nhau.

Kẻ tấn công có thể dùng nhiều IP để né per-IP; có thể mở nhiều connection chưa auth để né per-identity; hoặc dùng nhiều tài khoản để né identity quota. Do đó các lớp cần phối hợp với global limit, rate limit, challenge/abuse controls và hạ tầng mạng.

## 12. Quota connection khác quota request, memory và bandwidth

Một connection được chấp nhận không có nghĩa nó được phép tạo tài nguyên không giới hạn. Thiết kế server nên tách:

| Resource | Giới hạn ví dụ | Đơn vị |
|---|---|---|
| Active connections | Max toàn server, IP, identity | Channel |
| Concurrent handshakes | Max TLS/auth đang diễn ra | Handshake |
| In-flight requests | Max request chưa hoàn tất | Request |
| In-flight bytes | Tổng payload đang xử lý | Byte |
| Outbound pending | Watermark và queue cap | Byte/message |
| Rate | Request hoặc byte mỗi giây | req/s, bytes/s |
| Idle duration | Thời gian không có hoạt động hợp lệ | Giây |
| Per-tenant work | CPU/backend concurrency | Task/weight |
| File descriptors | Giới hạn process/container/OS | Descriptor |

Nếu mỗi connection được phép giữ tối đa 2 MiB inbound/outbound state, thì 10.000 connection có thể tạo ngân sách hàng chục GiB trước khi tính overhead. Đây chỉ là phép nhân ước lượng; thực tế cần đo ByteBuf capacity, TLS buffers, queue và memory ứng dụng.

### Backpressure khi Channel không writable

Khi `Channel.isWritable()` trả false, producer cần dừng/giảm tốc, hoãn tạo response hoặc từ chối công việc mới theo policy. Không tiếp tục enqueue ByteBuf vào một queue ứng dụng vô hạn. Với request xử lý backend bất đồng bộ, hãy giới hạn cả số task và tổng byte mà task đang giữ.

Global connection quota bảo vệ số Channel, nhưng backpressure bảo vệ **lượng dữ liệu và công việc trên từng Channel**. Cả hai đều cần thiết.

## 13. Quota process không phải quota toàn cluster

Nếu chạy 4 pod, mỗi pod có global limit 10.000, tổng cluster có thể chấp nhận tới khoảng 40.000 Channel, chưa kể connection phân bố không đều. Tương tự, identity limit 5 trên mỗi pod có thể cho phép một tài khoản mở nhiều hơn 5 session nếu nó kết nối tới nhiều pod.

Các cách giải quyết:

1. **Gateway/load balancer quota:** giới hạn tổng connection hoặc theo key ở tầng edge.
2. **Sticky routing:** route cùng principal tới một node/partition để local quota có ý nghĩa hơn; vẫn cần xử lý failover.
3. **Distributed lease service:** dùng storage có atomic operation để cấp/release quota theo identity trên toàn cụm.
4. **Partition ownership:** phân vùng principal để chỉ một nhóm node chịu trách nhiệm quota.
5. **Approximate quota:** chấp nhận sai số có kiểm soát nếu mục tiêu là fairness/abuse prevention chứ không phải billing hoặc security invariant.

Distributed lease phải xử lý node crash và network partition. Có thể dùng lease TTL/heartbeat, nhưng TTL quá ngắn sẽ giải phóng nhầm session đang sống khi heartbeat trễ; TTL quá dài làm quota bị giữ sau crash. Cần fencing token hoặc generation nếu việc tái sử dụng lease có thể tạo race với owner cũ.

Không gọi distributed database đồng bộ từ EventLoop mỗi lần `channelActive`. Dùng admission service bất đồng bộ/bounded, cache có thời hạn phù hợp hoặc gateway enforcement; nếu quota là invariant bảo mật/billing, thiết kế consistency rõ ràng.

## 14. Xử lý khi quota đã đầy

Khi quota đầy, chính sách cần nhất quán và tránh tiết lộ thông tin không cần thiết:

| Tình huống | Phản ứng gợi ý |
|---|---|
| Global server full | Đóng nhanh hoặc từ chối ở edge; ghi metric tổng |
| Per-IP full | Đóng nhanh, rate limit và log có sampling |
| Identity full sau auth | Trả lỗi chung `SESSION_LIMIT` nếu protocol cho phép, rồi đóng hoặc giữ phiên hiện tại theo policy |
| Handshake concurrency full | Từ chối trước khi gọi backend auth |
| Request in-flight full | Trả overload/retry-after hoặc tạm dừng đọc |
| Outbound non-writable | Dừng producer, giới hạn queue và timeout |
| Distributed quota service unavailable | Fail-open/fail-closed theo threat model, không ngầm bỏ quota |

Không trả về số session đang tồn tại hoặc địa chỉ IP của các phiên khác cho client không có quyền xem thông tin đó. Error code nên đủ để client biết có thể retry hay cần người dùng đóng một phiên, nhưng không tiết lộ danh sách session.

Với identity quota, cần định nghĩa chính sách khi đạt ngưỡng: từ chối connection mới, thay thế phiên cũ nhất, hoặc ưu tiên phiên có hoạt động. Nếu chọn kick-oldest, cần xác định thế nào là cũ, xử lý race giữa hai login đồng thời và bảo đảm không đóng nhầm phiên mới hơn. Không tự động kick phiên đang thực hiện giao dịch quan trọng nếu protocol chưa hỗ trợ handoff.

## 15. Metrics và vận hành

Theo dõi quota theo từng lớp:

| Metric | Loại | Ý nghĩa |
|---|---|---|
| `tcp_active_connections` | Gauge | Tổng Channel đang được quota quản lý |
| `tcp_connection_rejected_total{reason}` | Counter | Số lần từ chối theo global/IP/identity |
| `tcp_authenticated_sessions` | Gauge | Số session đã có identity lease |
| `tcp_identity_limit_rejected_total` | Counter | Từ chối do identity quota |
| `tcp_handshakes_in_flight` | Gauge | Số TLS/application handshake đang chạy |
| `tcp_auth_duration_seconds` | Histogram | Thời gian xác thực |
| `tcp_channel_non_writable` | Gauge/count | Số Channel không writable |
| `tcp_pending_outbound_bytes` | Gauge | Dữ liệu đang chờ ghi |
| `tcp_eventloop_lag_seconds` | Histogram/gauge | Độ trễ task EventLoop |

Không dùng IP, user ID, tenant ID hoặc session ID tùy ý làm metric label nếu cardinality có thể tăng không giới hạn. Với điều tra từng principal, dùng log/tracing có sampling và kiểm soát quyền truy cập; metric tổng hợp theo nhóm là phù hợp hơn.

Cần cảnh báo khi active connection tiến gần global cap, tỷ lệ reject tăng, handshake in-flight kéo dài, identity quota reject bất thường hoặc non-writable channels tăng. Một quota quá thấp có thể tạo từ chối hợp lệ; một quota quá cao làm mất tác dụng bảo vệ. Đặt ngưỡng dựa trên tải thực, resource budget và SLA.

## 16. Kiểm thử ConnectionQuota và vòng đời bằng JUnit 5/EmbeddedChannel

Kiểm thử phải chứng minh quota không vượt giới hạn khi connection đến đồng thời; từ chối ở lớp IP hoàn tác global lease; từ chối identity vẫn trả global/IP lease khi Channel đóng; `channelInactive` trả mỗi lease đúng một lần; và một principal không thể vượt giới hạn qua nhiều Channel trong cùng process.

### 16.1. Kiểm tra quota manager

~~~java
import org.junit.jupiter.api.Test;

import java.net.InetAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class ConnectionQuotaTest {

    @Test
    void globalLimitKhongBiVuotKhiAcquireDongThoi() throws Exception {
        ConnectionQuota quota = new ConnectionQuota(10, 100, 100);
        int workers = 40;
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger accepted = new AtomicInteger();

        Thread[] threads = new Thread[workers];
        for (int i = 0; i < workers; i++) {
            threads[i] = new Thread(() -> {
                ready.countDown();
                try {
                    start.await();
                    if (quota.tryAcquireServer()) {
                        accepted.incrementAndGet();
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });
            threads[i].start();
        }

        ready.await();
        start.countDown();
        for (Thread thread : threads) {
            thread.join();
        }

        assertEquals(10, accepted.get());
        assertEquals(10, quota.activeServerConnections());

        for (int i = 0; i < accepted.get(); i++) {
            quota.releaseServer();
        }
        assertEquals(0, quota.activeServerConnections());
    }

    @Test
    void ipAndIdentityLimitDuocDemTheoKey() throws Exception {
        ConnectionQuota quota = new ConnectionQuota(10, 2, 1);
        InetAddress ip = InetAddress.getByName("192.0.2.10");

        assertTrue(quota.tryAcquireIp(ip));
        assertTrue(quota.tryAcquireIp(ip));
        assertFalse(quota.tryAcquireIp(ip));

        PrincipalKey principal =
                new PrincipalKey("issuer", "tenant", "subject-1");
        assertTrue(quota.tryAcquireIdentity(principal));
        assertFalse(quota.tryAcquireIdentity(principal));

        quota.releaseIdentity(principal);
        quota.releaseIp(ip);
        quota.releaseIp(ip);

        assertEquals(0, quota.activeForIp(ip));
        assertEquals(0, quota.activeForIdentity(principal));
    }
}
~~~

Test concurrency dùng `CountDownLatch` để nhiều thread cùng thử acquire. Không chỉ kiểm tra kết quả cuối; cần bảo đảm số accepted không vượt `maxServer`.

### 16.2. Kiểm tra IP admission bằng EmbeddedChannel

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.net.InetAddress;

import static org.junit.jupiter.api.Assertions.*;

class ConnectionAdmissionHandlerTest {

    @Test
    void ipLimitTuChoiChannelThuHaiVaHoanTacGlobal() throws Exception {
        ConnectionQuota quota = new ConnectionQuota(10, 1, 2);
        InetAddress peer = InetAddress.getByName("192.0.2.20");

        EmbeddedChannel first = new EmbeddedChannel(
                new ConnectionAdmissionHandler(quota, peer));
        EmbeddedChannel second = new EmbeddedChannel(
                new ConnectionAdmissionHandler(quota, peer));

        try {
            assertTrue(first.isActive());
            assertFalse(second.isActive());
            assertEquals(1, quota.activeServerConnections());
            assertEquals(1, quota.activeForIp(peer));
        } finally {
            first.finishAndReleaseAll();
            second.finishAndReleaseAll();
        }

        assertEquals(0, quota.activeServerConnections());
        assertEquals(0, quota.activeForIp(peer));
    }

    @Test
    void identityLimitDuocCapSauAuthentication() throws Exception {
        ConnectionQuota quota = new ConnectionQuota(10, 10, 1);
        InetAddress ip1 = InetAddress.getByName("192.0.2.21");
        InetAddress ip2 = InetAddress.getByName("192.0.2.22");

        ConnectionAdmissionHandler handler1 =
                new ConnectionAdmissionHandler(quota, ip1);
        ConnectionAdmissionHandler handler2 =
                new ConnectionAdmissionHandler(quota, ip2);

        EmbeddedChannel first = new EmbeddedChannel(handler1);
        EmbeddedChannel second = new EmbeddedChannel(handler2);

        try {
            PrincipalKey identity =
                    new PrincipalKey("issuer", "tenant", "subject-42");
            assertTrue(handler1.onAuthenticated(
                    first.pipeline().context(handler1), identity));
            assertFalse(handler2.onAuthenticated(
                    second.pipeline().context(handler2), identity));

            assertEquals(1, quota.activeForIdentity(identity));
            assertFalse(second.isActive());
        } finally {
            first.finishAndReleaseAll();
            second.finishAndReleaseAll();
        }

        assertEquals(0, quota.activeServerConnections());
        assertEquals(0, quota.activeForIdentity(
                new PrincipalKey("issuer", "tenant", "subject-42")));
    }
}
~~~

`EmbeddedChannel` không mở socket thật; constructor override trong handler chỉ giúp test cung cấp một peer IP cố định. Production luôn lấy peer từ remote address đã được xác minh theo topology proxy. Test identity gọi phương thức admission trên EventLoop của EmbeddedChannel để mô phỏng authentication hoàn tất.

Bổ sung test cho client disconnect, TLS/application handshake timeout, authentication thất bại, callback auth đến sau khi Channel đóng, cleanup nhiều lần, handler removal, nhiều IP cùng principal, nhiều principal cùng IP và quota cluster-wide nếu hệ thống yêu cầu.

## 17. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ dùng `SO_BACKLOG` làm giới hạn connection | Backlog không giới hạn active child Channel | Global quota trong ứng dụng và giới hạn OS |
| Dùng `ChannelGroup.size()` làm admission atomic | Nhiều EventLoop có thể cùng thấy còn chỗ | Counter/lease atomic |
| Dùng `get` rồi `put` cho per-IP count | Race và vượt quota | `ConcurrentHashMap.compute()` hoặc atomic counter |
| Chỉ giới hạn IP | NAT user bị ảnh hưởng; attacker phân tán IP | Kết hợp global và identity quota |
| Dùng username client gửi làm identity key | Có thể giả mạo hoặc collision tenant | Principal canonical sau authentication |
| Tin X-Forwarded-For từ mọi peer | Client giả mạo địa chỉ | Chỉ tin trusted proxy và header đã sanitize |
| Không hoàn tác global khi IP quota fail | Counter global bị rò | Release các lease đã cấp trên nhánh từ chối |
| Release trong nhiều callback mà không guard | Double-release và counter âm | Lease boolean/idempotent cleanup |
| Cấp identity quota trước auth | Người chưa xác thực chiếm quota tài khoản | Chỉ cấp sau xác minh |
| Gọi auth blocking trên EventLoop | Tất cả Channel cùng loop bị chậm | Bounded executor, callback về EventLoop |
| Chỉ giới hạn connection, không giới hạn request | Một Channel tạo backlog không giới hạn | In-flight request/bytes và rate limit |
| Local quota nhưng kỳ vọng cluster quota | Một identity vượt limit qua nhiều pod | Gateway/distributed lease/partition ownership |
| Không timeout pre-auth connection | Socket bị giữ vô thời hạn | TLS và application handshake deadline |
| Tăng quota mà không đo resource budget | FD, heap/direct memory hoặc backend cạn | Load test và ngân sách mỗi connection |

## 18. Checklist vận hành trước khi mở server

- Global connection cap có dựa trên load test và memory/FD budget không?
- Per-IP policy có xét NAT, IPv6 và proxy topology không?
- Chỉ trusted proxy mới được cung cấp client address metadata?
- Identity key có canonical issuer/tenant/subject không?
- Identity quota chỉ cấp sau authentication thành công?
- Các nhánh từ chối có rollback lease đã cấp?
- `channelInactive`/shutdown/handler removal cleanup idempotent?
- TLS và application handshake có deadline riêng?
- Auth executor và số handshake in-flight có bounded?
- Có quota request, in-flight bytes và outbound queue riêng?
- Có backpressure khi Channel không writable?
- Cluster-wide quota có cần thiết hay local quota đủ?
- Có metrics cho active/rejected connections, handshake, identity và pending writes?
- Có test concurrent acquire, disconnect, timeout, auth failure và shutdown?
- Error response có tránh tiết lộ thông tin session của principal khác?

### Câu hỏi tự kiểm tra

1. **`SO_BACKLOG` có giới hạn số Channel đang active không?** Không. Nó liên quan tới hàng đợi connection chờ accept theo hệ điều hành.
2. **Global quota bảo vệ điều gì?** Tổng tài nguyên connection mà một server process cho phép duy trì.
3. **Vì sao cần per-IP quota trước authentication?** Vì server chưa biết danh tính thật nhưng vẫn phải bảo vệ socket và handshake resources.
4. **IP quota có thể ảnh hưởng người dùng hợp lệ nào?** Người dùng chia sẻ NAT/proxy hoặc mạng có nhiều thiết bị cùng public IP.
5. **Khi nào được cấp identity quota?** Sau khi authentication xác minh principal canonical.
6. **Vì sao không dùng username do client gửi làm quota key?** Nó có thể giả mạo, thiếu namespace hoặc trùng giữa tenant.
7. **Làm sao tránh vượt quota khi nhiều EventLoop cùng nhận Channel?** Dùng CAS/atomic operation hoặc `ConcurrentHashMap.compute()` cho từng key.
8. **Vì sao cần lease state theo Channel?** Để trả đúng các quota đã cấp khi close, timeout, reject hoặc shutdown.
9. **`channelInactive` có thể là đường cleanup chính không?** Có, nhưng cần cleanup idempotent và xử lý handler removal/lifecycle đặc biệt.
10. **Một local counter có giới hạn toàn cluster không?** Không; mỗi process chỉ biết Channel nó quản lý.
11. **Identity quota có thay thế request quota không?** Không; một connection vẫn có thể tạo nhiều request in-flight.
12. **Watermark có tự dừng producer không?** Không. Ứng dụng phải phản ứng với trạng thái writable và giới hạn queue.
13. **Có nên gọi database đồng bộ để kiểm tra quota trong `channelActive`?** Không trên EventLoop; dùng admission service bất đồng bộ/bounded hoặc edge enforcement.
14. **Khi quota identity đầy, có nên trả số session đang tồn tại?** Không nếu client không có quyền xem thông tin đó; dùng lỗi chung theo protocol.
15. **Tại sao phải test nhánh authentication callback đến muộn?** Channel có thể đã đóng; callback muộn không được tạo lease/session mới.

**Ghi nhớ:** Giới hạn connection an toàn cần phối hợp **global server quota**, **per-IP quota trước xác thực** và **per-identity quota sau xác thực**. Mỗi lần acquire là một lease phải được release đúng một lần; cập nhật counter phải nguyên tử vì nhiều EventLoop có thể chạy đồng thời. `SO_BACKLOG` không thay thế active connection cap, IP không phải danh tính, local counter không phải cluster quota và connection quota không thay thế request/memory/backpressure limits. Gắn admission với Channel lifecycle, xác thực trên executor có giới hạn, theo dõi metrics và kiểm thử cả đường từ chối, disconnect, timeout lẫn shutdown để server duy trì fairness và ngân sách tài nguyên dưới tải thực tế.
