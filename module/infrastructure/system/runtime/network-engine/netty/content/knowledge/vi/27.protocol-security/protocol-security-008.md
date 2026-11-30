# Giới hạn kết nối, request rate và tài nguyên theo client

Trong mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, Netty hỗ trợ xây dựng client/server bất đồng bộ dựa trên `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP. Chính vì mỗi kết nối và thông điệp có thể tạo công việc mới, một client lỗi hoặc cố ý gửi quá nhiều dữ liệu có thể làm cạn file descriptor, bộ nhớ, CPU, thread xử lý nghiệp vụ hoặc kết nối đến cơ sở dữ liệu. **Bảo vệ giao thức** cần giới hạn tài nguyên ở nhiều lớp, ngay từ lúc chấp nhận kết nối cho đến khi hoàn tất request.

Bài học này tập trung vào ba câu hỏi: *một client được giữ bao nhiêu kết nối*, *được gửi bao nhiêu yêu cầu trong một khoảng thời gian* và *được chiếm bao nhiêu tài nguyên trong lúc xử lý*. Đây là ba hạn mức khác nhau; chỉ giới hạn request mỗi giây không chặn được client mở hàng nghìn socket nhàn rỗi, cũng không chặn được một request duy nhất tiêu thụ quá nhiều bộ nhớ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **connection limit**, **request rate limit**, **in-flight limit** và **resource quota**; chọn đơn vị tính phù hợp theo IP, danh tính đã xác thực, Channel và toàn hệ thống.
- Đặt giới hạn ở đúng vị trí trong Netty pipeline, gồm giai đoạn trước TLS, giải mã frame, xác thực và xử lý nghiệp vụ.
- Viết handler giới hạn kết nối và token bucket đơn giản, bảo đảm cập nhật đếm an toàn khi có nhiều `EventLoop`.
- Dùng `Channel.isWritable()`, giới hạn queue, timeout và reference counting để tránh quá tải và rò rỉ `ByteBuf`.
- Thiết kế phản hồi khi vượt quota, quan sát metric và kiểm thử các tình huống abuse, kết nối chậm, NAT, proxy và nhiều node.

## 2. Bắt đầu từ mô hình đe dọa và ngân sách tài nguyên

Một endpoint nhận frame TCP dài tối đa 64 KiB có thể bị quá tải theo nhiều cách:

1. **Connection flood:** client mở nhiều Channel nhưng hầu như không gửi dữ liệu; mỗi Channel vẫn chiếm socket, đối tượng pipeline và trạng thái TLS.
2. **Request flood:** client giữ ít kết nối nhưng đẩy hàng chục nghìn request/giây; decoder, authentication và business handler đều phải làm việc.
3. **Slow client / slowloris:** client gửi header/frame rất chậm hoặc đọc phản hồi chậm, giữ tài nguyên và buffer lâu.
4. **Large payload / decompression bomb:** một request có kích thước, số trường, độ lồng nhau hoặc tỷ lệ giải nén bất thường.
5. **Expensive request:** rate thấp nhưng mỗi truy vấn tốn giây CPU, connection pool hoặc gọi dịch vụ bên ngoài.
6. **Retry storm:** nhiều client tự retry đồng thời sau lỗi; tổng tải tăng ngay lúc server yếu nhất.
7. **High-cardinality identity:** client tạo nhiều ID/địa chỉ nguồn khiến bảng đếm quota tăng mãi.

Cần một ngân sách **hữu hạn, rõ đơn vị và có cơ chế thu hồi** cho từng tài nguyên.

| Loại giới hạn | Ví dụ minh họa | Bảo vệ khỏi | Khi nào thu hồi |
| --- | --- | --- | --- |
| Kết nối đang mở theo IP | Tối đa 20 Channel/IP | Flood socket và trạng thái pipeline | Khi Channel đóng hoặc handler gỡ khỏi pipeline |
| Kết nối đồng thời toàn server | Tối đa 10.000 Channel | Quá ngưỡng file descriptor, heap/TLS | Khi Channel đóng |
| TLS handshake đang diễn ra | Tối đa 200 handshake toàn server, timeout 10 s | Cạn CPU và state khi bắt tay TLS | Handshake hoàn tất, thất bại hoặc timeout |
| Tốc độ request theo principal | 5 request/s, burst 20 | Flood lệnh qua kết nối hợp lệ | Token được nạp lại theo thời gian |
| Request đang xử lý | Tối đa 8 in-flight/client | Nhiều request chậm chiếm CPU/DB | Khi xử lý logic kết thúc hoặc bị hủy |
| Kích thước frame | Tối đa 64 KiB/frame | Phình buffer và parse payload lớn | Khi frame xử lý xong |
| Dữ liệu outbound đang chờ | Ngưỡng cao/thấp của `WriteBufferWaterMark` | Client nhận chậm, outbound tăng | Khi dữ liệu được flush và giải phóng |
| Dung lượng queue mỗi client | Tối đa N phần tử và M byte | Dồn hàng đợi không giới hạn | Khi lấy khỏi queue, hủy hoặc timeout |
| Tổng ngân sách bộ nhớ | Cảnh báo/giới hạn ở cấp tiến trình | Nhiều client nhỏ cộng dồn gây OOM | Theo vòng đời buffer và job |

**Các con số trong bảng là giả định để minh họa, không phải giá trị mặc định hoặc khuyến nghị dùng chung.** Hãy chọn hạn mức từ đo đạc lưu lượng, công suất CPU, giới hạn file descriptor, cỡ message, SLA và thử tải; tách mức bình thường, burst và mức chịu đựng khi sự cố.

Một cách ước lượng ban đầu: nếu mỗi Channel giữ trung bình 48 KiB trạng thái và mỗi request in-flight giữ 80 KiB, thì 10.000 Channel cùng 10.000 request in-flight sẽ chiếm xấp xỉ 1,22 GiB cho riêng hai nhóm trạng thái này (10.000 × (48 + 80) KiB), chưa gồm TLS native memory, direct buffer, thread, cache và overhead khác. Cần đo số thực tế thay vì mặc định kết quả tính là footprint cố định.

## 3. Xác định đúng “client” để áp dụng quota

**Một Channel không đồng nghĩa một người dùng; một IP không đồng nghĩa một client.** Chọn khóa áp hạn mức theo giai đoạn:

| Giai đoạn | Khóa khả dụng | Hạn chế |
| --- | --- | --- |
| Trước TLS và xác thực | Địa chỉ peer IP/socket | Có thể là NAT, proxy, load balancer; chưa biết user thật |
| Sau TLS client certificate hợp lệ | Danh tính chứng chỉ đã xác thực | Phải kiểm chứng chuỗi tin cậy và ánh xạ principal đúng |
| Sau token/session authentication | `tenantId`/`userId`/`clientId` do server xác thực | Không được lấy nguyên giá trị từ header/body chưa xác thực |
| Trên một kết nối | `ChannelId` | Client có thể mở thêm nhiều Channel để vượt quota |
| Toàn hệ thống | Tổng Channel, tổng request, tổng byte, pool | Không bảo đảm công bằng cho từng client |

Áp dụng **nhiều lớp**: giới hạn rất sớm theo peer IP để ngăn lạm dụng trước xác thực; sau xác thực, giới hạn tiếp theo principal/tenant và cả tổng server. Kết hợp *per-client* với *global limit* để nhiều client cùng lúc không làm sập server.

Các trường hợp bắt buộc cân nhắc:

- **NAT/CGNAT:** nhiều người dùng hợp lệ chung IP. Per-IP limit quá thấp sẽ chặn nhầm; kết hợp quota theo tài khoản và chính sách burst phù hợp.
- **IPv6:** một khách có thể đổi nhiều địa chỉ trong cùng prefix; chọn chính sách theo địa chỉ hoặc prefix khi có căn cứ, tránh gom cả dải quá rộng gây chặn nhầm.
- **Reverse proxy / load balancer:** `channel.remoteAddress()` thường là proxy. Chỉ tin `X-Forwarded-For`, `Forwarded` hoặc PROXY protocol nếu kết nối đến từ proxy đáng tin, cấu hình parser/chuỗi proxy chặt chẽ. Tuyệt đối không tin header do client Internet tự khai.
- **Một user nhiều thiết bị:** nếu cần quota tổng user, hãy tính trên principal dùng chung; `Channel.attr(...)` chỉ lưu định danh của từng Channel.
- **Nhiều tenant:** quota có thể gồm mức tenant, user và global. Đừng để một tenant chiếm hết pool mà vẫn nằm dưới giới hạn của từng user.

Nếu không xác định được identity đáng tin, áp dụng chính sách cho peer kết nối và/hoặc từ chối yêu cầu chưa được xác thực. Đối với UDP, không có vòng đời Channel riêng cho mỗi client như TCP; giới hạn theo endpoint/identity của datagram với cơ chế chống giả mạo phù hợp, thay vì “đếm kết nối UDP”.

## 4. Giới hạn kết nối TCP: chặn sớm và dọn đếm chính xác

Netty thường tạo một child `Channel` cho mỗi kết nối TCP trên server. Có thể đặt một handler dùng chung đầu pipeline để kiểm tra số Channel đang hoạt động theo IP trước khi đi tiếp đến TLS và các bước tốn kém. **Giới hạn global** nên là một bộ đếm riêng trong admission layer; ví dụ dưới cố ý minh họa logic chính của **quota theo IP**.

### 4.1. Handler quản lý active connection theo IP

Handler sau dùng `ConcurrentHashMap.compute(...)` để cộng/trừ nguyên tử theo khóa IP. Mỗi channel lưu cờ dưới dạng IP trong `AttributeKey` để bảo đảm chỉ giảm đúng một lần, kể cả khi handler bị gỡ trước lúc đóng Channel.

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.AttributeKey;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

@ChannelHandler.Sharable
public final class IpConnectionQuota extends ChannelInboundHandlerAdapter {
    private static final AttributeKey<InetAddress> COUNTED_IP =
            AttributeKey.valueOf("ipConnectionQuota.countedIp");

    private final int maxPerIp;
    private final ConcurrentHashMap<InetAddress, Integer> counts =
            new ConcurrentHashMap<>();

    public IpConnectionQuota(int maxPerIp) {
        if (maxPerIp <= 0) throw new IllegalArgumentException("maxPerIp");
        this.maxPerIp = maxPerIp;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        SocketAddress address = ctx.channel().remoteAddress();
        if (!(address instanceof InetSocketAddress)) {
            ctx.close();
            return;
        }

        InetAddress ip = ((InetSocketAddress) address).getAddress();
        if (ip == null) {
            ctx.close();
            return;
        }

        AtomicBoolean admitted = new AtomicBoolean(false);
        counts.compute(ip, (key, count) -> {
            int current = count == null ? 0 : count;
            if (current >= maxPerIp) return count;
            admitted.set(true);
            return current + 1;
        });

        if (!admitted.get()) {
            ctx.close();                 // Chưa tăng count nên không cần giảm
            return;
        }

        ctx.channel().attr(COUNTED_IP).set(ip);
        ctx.fireChannelActive();          // Chỉ cho client đã được nhận đi tiếp
    }

    private void release(ChannelHandlerContext ctx) {
        InetAddress ip = ctx.channel().attr(COUNTED_IP).getAndSet(null);
        if (ip != null) {
            counts.computeIfPresent(ip,
                (key, count) -> count <= 1 ? null : count - 1);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        release(ctx);
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        release(ctx);                     // Phòng trường hợp gỡ handler sớm
    }
}
~~~

Ví dụ này có một đặc tính quan trọng: phép tăng/giảm cho cùng IP thực hiện trong `compute`/`computeIfPresent`, còn `getAndSet(null)` bảo đảm chỉ một nhánh cleanup giảm đếm. Đây là mô hình **trong một JVM**. Khi server chạy nhiều instance, mỗi instance vẫn có bộ đếm riêng, và hạn mức toàn cụm cần cơ chế bổ sung.

**Những việc cần bổ sung khi triển khai production:**

1. Kiểm soát **global channel count** và số handshake đồng thời; nếu nhiều IP khác nhau cùng flood, per-IP quota riêng không đủ.
2. Đảm bảo quota guard nằm trước handler làm việc đắt tiền; hạn chế tài nguyên được cấp phát ngay trong quá trình accept/TLS.
3. Định nghĩa hành vi khi vượt limit: đóng kết nối sớm, hoặc từ chối theo giao thức nếu đã sẵn sàng và còn đủ tài nguyên để trả lời.
4. Đặt thời hạn cho connection chưa xác thực, TLS handshake, frame chưa hoàn tất và channel idle. Không giữ slot vô hạn chỉ vì socket vẫn còn mở.
5. Thử race giữa `channelActive`, đóng nhanh, gỡ handler và shutdown; xác nhận bộ đếm trở về 0. Khi handler ở pipeline khác nhau cần dùng khóa attribute không xung đột.
6. Giám sát số lượng khóa quota; trong tình huống địa chỉ nguồn thay đổi liên tục, hạn mức trên tổng kết nối/handshake và các cơ chế network-edge cũng cần tham gia.

**`ServerBootstrap.option(ChannelOption.SO_BACKLOG, n)` không thay thế connection quota**: backlog liên quan hàng đợi chấp nhận TCP ở hệ điều hành; không giới hạn số Channel đã active. Cũng không nên chỉ dựa vào số lượng thread: Netty có thể quản lý nhiều Channel trên một EventLoop.

## 5. Giới hạn tốc độ request: token bucket theo principal

Một client đã giữ được một Channel vẫn có thể gửi hàng nghìn message trên Channel đó. Hạn mức kết nối không giới hạn **tốc độ**. Token bucket là thuật toán đơn giản:

- Bucket có sức chứa `B` token (burst capacity).
- Token nạp theo tốc độ `r` token/giây, tối đa `B`.
- Mỗi request hợp lệ tốn một token; nếu thiếu token, request bị từ chối hoặc trì hoãn có giới hạn.
- Với `B = 20`, `r = 5/s`, client có thể burst tối đa 20 request khi bucket đầy rồi duy trì trung bình khoảng 5 request/s nếu không có tải khác.

Công thức tại thời điểm `t`:

~~~text
tokens = min(B, tokens + (t - lastRefill) * r)
if tokens >= cost:
    tokens -= cost
    allow
else:
    reject_or_queue_with_deadline
~~~

Dùng thời gian đơn điệu (`System.nanoTime()`) để tính elapsed, tránh việc chỉnh đồng hồ hệ thống. Dữ liệu bucket phải đồng bộ nếu nhiều `EventLoop` cùng chạm vào quota của một principal.

### 5.1. Netty handler sau khi đã giải mã *một frame = một request*

Ví dụ dùng một `ByteBuf` đã được `LengthFieldBasedFrameDecoder` tách thành **đúng một request hoàn chỉnh**. Nếu codec của ứng dụng còn gộp nhiều request trong một frame, phải chuyển rate limit đến tầng message sau khi tách; nếu một request có nhiều frame, không được đếm từng frame là một request. Định danh client do authentication handler tin cậy đặt vào `Channel.attr`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.AttributeKey;
import io.netty.util.ReferenceCountUtil;
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

@ChannelHandler.Sharable
public final class RequestTokenBucket extends ChannelInboundHandlerAdapter {
    public static final AttributeKey<String> AUTH_CLIENT_ID =
            AttributeKey.valueOf("auth.clientId");

    private static final double BURST = 20.0;
    private static final double REFILL_PER_SECOND = 5.0;

    private static final class Bucket {
        double tokens;
        long updatedNanos;

        Bucket(long now) {
            tokens = BURST;
            updatedNanos = now;
        }
    }

    private final ConcurrentHashMap<String, Bucket> buckets =
            new ConcurrentHashMap<>();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof ByteBuf)) {
            ctx.fireChannelRead(msg);
            return;
        }

        String clientId = ctx.channel().attr(AUTH_CLIENT_ID).get();
        // Không lấy clientId từ payload/header chưa xác thực.
        if (clientId == null) {
            SocketAddress address = ctx.channel().remoteAddress();
            if (!(address instanceof InetSocketAddress)
                    || ((InetSocketAddress) address).getAddress() == null) {
                ReferenceCountUtil.release(msg);
                ctx.close();
                return;
            }
            clientId = "ip:" + ((InetSocketAddress) address).getAddress()
                    .getHostAddress();
        } else {
            clientId = "principal:" + clientId;
        }

        long now = System.nanoTime();
        AtomicBoolean allowed = new AtomicBoolean(false);
        buckets.compute(clientId, (key, bucket) -> {
            Bucket state = bucket == null ? new Bucket(now) : bucket;
            double seconds = Math.max(0L, now - state.updatedNanos) / 1e9;
            state.tokens = Math.min(
                    BURST, state.tokens + seconds * REFILL_PER_SECOND);
            state.updatedNanos = now;

            if (state.tokens >= 1.0) {
                state.tokens -= 1.0;
                allowed.set(true);
            }
            return state;
        });

        if (allowed.get()) {
            ctx.fireChannelRead(msg);      // Chuyển ownership downstream
        } else {
            ReferenceCountUtil.release(msg); // Từ chối thì phải release ByteBuf
            ctx.close();                   // Ví dụ chọn đóng kết nối
        }
    }
}
~~~

Đoạn mã chỉ là **một lớp quota minh họa**, không phải hệ thống rate limiting hoàn chỉnh:

- `ConcurrentHashMap.compute` cung cấp critical section ngắn cho từng khóa. Không thực hiện I/O, sleep, gọi DB hoặc logic tốn CPU trong callback này; EventLoop phải tiếp tục xử lý các Channel khác.
- Bucket theo principal **không tự mất đi khi Channel đóng**; production cần giới hạn số khóa và cơ chế thu hồi bucket sau thời gian không hoạt động. Việc dọn cũng phải đồng bộ với các request đến đồng thời để không làm mất state quota bất ngờ.
- Cần thêm **quota theo IP trước auth** và global rate limit để giảm brute-force hoặc account rotation. Chỉ fallback IP khi principal trống chưa đủ bảo vệ toàn bộ giai đoạn xác thực.
- Giới hạn ví dụ áp dụng theo **request count**, chưa cân nhắc trọng số endpoint. Có thể dùng `cost = 1` cho đọc đơn giản, `cost = 5` cho truy vấn tốn kém, kết hợp giới hạn concurrency.
- Ví dụ chọn **đóng Channel** khi hết token để code ngắn và chắc chắn giải phóng message. Một giao thức có phản hồi chuẩn có thể trả lỗi `RATE_LIMITED` (hoặc HTTP 429 với `Retry-After`) rồi tiếp tục/đóng theo chính sách; đừng âm thầm drop nếu caller sẽ đợi đến timeout.
- Không tạo bucket mới vô hạn theo ID do kẻ tấn công tự khai. Việc xác thực, cap bộ nhớ bảng trạng thái và chiến lược eviction là một phần của thiết kế.

### 5.2. Khác nhau giữa rate và concurrency

Một request mất 10 giây xử lý; client gửi 5 request/s. Dù đúng rate, sau 10 giây có thể có khoảng 50 request còn in-flight từ client đó. Vì vậy, cần thêm semaphore/counter:

~~~text
onRequest(client, request):
    if not rateBucket(client).tryConsume(cost(request)):
        reject(RATE_LIMITED)
        return

    if not inFlightCounter(client).tryAcquire(maxInFlight):
        reject(TOO_MANY_CONCURRENT_REQUESTS)
        return

    try:
        runBusinessAsync(request).whenComplete(result, error):
            inFlightCounter(client).releaseOnce()
            sendResultOrError(result, error)
    catch immediateFailure:
        inFlightCounter(client).releaseOnce()
        rejectOrFail(immediateFailure)
~~~

`tryAcquire` và `releaseOnce` phải an toàn khi request timeout, bị hủy, callback lỗi hoặc Channel đóng. Không giải phóng in-flight ngay sau `writeAndFlush` của **request inbound**: thao tác gửi response không nhất thiết là mốc kết thúc mọi tài nguyên xử lý, và business job có thể còn chạy. Nếu job vẫn chạy sau khi client ngắt, cần chính sách hủy/thu hồi độc lập.

Nếu một request phát sinh nhiều tác vụ con, quota còn phải tính cả mức đồng thời của DB pool, HTTP client pool và background tasks. Rate limiter không thay thế circuit breaker, bulkhead hay timeout thực thi.

## 6. Chặn payload lớn từ tầng decoder

Netty nhận dữ liệu qua TCP dưới dạng **luồng byte**: một lần `channelRead` có thể chỉ chứa một phần header, cả message hoặc nhiều message. Đừng dùng kích thước mỗi lần đọc socket để suy ra kích thước request. Phải có framing và giới hạn frame.

Ví dụ giao thức nhị phân có 4 byte đầu là độ dài của phần payload (big-endian), tiếp theo là payload:

~~~java
import io.netty.channel.ChannelPipeline;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.ssl.SslHandler;

void configure(ChannelPipeline p,
               IpConnectionQuota connectionQuota,
               RequestTokenBucket rateQuota,
               SslHandler ssl,
               io.netty.channel.ChannelHandler auth,
               io.netty.channel.ChannelHandler business) {
    // Admission trước các bước ứng dụng tốn CPU/heap.
    p.addLast("connectionQuota", connectionQuota);
    ssl.setHandshakeTimeoutMillis(10_000);
    p.addLast("tls", ssl);

    // maxFrameLength tính cả 4 byte length field.
    p.addLast("frame", new LengthFieldBasedFrameDecoder(
            64 * 1024, 0, 4, 0, 4, true));

    p.addLast("authentication", auth);
    p.addLast("requestQuota", rateQuota);
    p.addLast("business", business);
}
~~~

`LengthFieldBasedFrameDecoder` với `maxFrameLength` bảo vệ khỏi việc cố gom toàn bộ frame khổng lồ. Nếu chiều dài vượt giới hạn, decoder phát sinh `TooLongFrameException`; ứng dụng phải xử lý exception theo chính sách, thường ghi nhận và đóng Channel. Không nên log toàn bộ payload bị từ chối.

Những tầng khác vẫn cần quota:

- **TLS:** handshake timeout và giới hạn handshake đồng thời; handshake ngắt quãng tiêu hao CPU và trạng thái. Khi TLS chạy ở edge proxy, vẫn bảo vệ phần protocol sau proxy.
- **Authentication:** giới hạn tốc độ attempt thất bại theo IP/principal; không để verify mật khẩu/token tốn CPU chạy trực tiếp trong EventLoop nếu có bước blocking. Nếu offload, đặt giới hạn queue và thread pool.
- **Codec:** đặt ngưỡng độ dài chuỗi, số field, số object, nesting depth, số request trong batch và tổng byte sau giải nén. `maxFrameLength` không chống được decompression bomb.
- **Aggregation:** với HTTP/WebSocket, dùng limit của HTTP aggregator/WebSocket frame/handshake phù hợp phiên bản Netty đang dùng; không gom body vô hạn trước khi kiểm tra kích thước.
- **Slow read:** `IdleStateHandler` hỗ trợ phát hiện inactivity, nhưng client gửi đều đặn 1 byte có thể né idle timeout. Với header/frame cần **deadline tuyệt đối** cho việc hoàn thành, giới hạn byte/giây tối thiểu hoặc chính sách read timeout phù hợp.
- **UDP:** giới hạn kích thước datagram, tần suất packet và CPU parse theo nguồn; không áp dụng nguyên logic `channelActive/channelInactive` của TCP cho từng endpoint.

Bất cứ trường hợp nào đóng Channel trong khi còn thông điệp tham chiếu tới `ByteBuf`, cần biết component nào sở hữu buffer và release đúng một lần. `SimpleChannelInboundHandler` có thể auto-release message mà nó nhận và xử lý; `ChannelInboundHandlerAdapter` không tự giải phóng inbound message. Khi chuyển tiếp `ctx.fireChannelRead(msg)`, ownership chuyển xuống handler tiếp theo; khi drop trong adapter, dùng `ReferenceCountUtil.release(msg)` nếu thích hợp.

## 7. Backpressure và ngân sách bộ nhớ theo client

Server có thể bị quá tải dù request rate thấp: client đọc kết quả chậm khiến outbound ghi chưa thoát khỏi buffer. Netty cung cấp trạng thái `Channel.isWritable()` và sự kiện `channelWritabilityChanged()` dựa trên watermark của outbound buffer. Ví dụ:

~~~java
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
~~~

Ngưỡng cao 64 KiB và thấp 32 KiB chỉ là ví dụ. Khi số byte outbound đang chờ vượt ngưỡng cao, Channel thường trở thành non-writable; khi giảm xuống dưới ngưỡng thấp, trạng thái có thể chuyển lại writable. Đây là **tín hiệu backpressure**, không phải hard memory cap cho tất cả dữ liệu của client.

Một chiến lược xử lý gồm:

1. Khi `!channel.isWritable()`, dừng hoặc giảm producer tạo outbound data, không tiếp tục tạo hàng nghìn `ByteBuf`.
2. Quy định queue hạn chế theo **số message, tổng byte và độ tuổi**; quá hạn mức thì fail fast, drop có hợp đồng rõ hoặc đóng Channel.
3. Khi `channelWritabilityChanged()` báo writable trở lại, tiếp tục phát theo batch nhỏ, nhường EventLoop xử lý việc khác.
4. Dùng `ChannelConfig.setAutoRead(false)` hoặc `channel.read()` có kiểm soát nếu cần làm chậm **inbound**; phải lên cơ chế bật đọc lại, tránh deadlock/starvation. `AUTO_READ` không tự làm peer ngừng gửi dữ liệu ngay lập tức.
5. Theo dõi `pendingOutboundBytes`, số request in-flight, allocator usage và thời gian nằm queue; chỉ dựa vào `isWritable()` là chưa đủ.

**Lưu ý reference counting:** một `ByteBuf` còn giữ ref count lớn hơn 0 tiếp tục chiếm native/direct memory. Khi request bị rate-limit, timeout hoặc hủy trong queue, đường cleanup phải release đúng owner; không được release buffer đã chuyển tiếp cho handler khác và không quên release buffer giữ lại bằng `retain()`. Có thể dùng `ResourceLeakDetector` trong môi trường test để hỗ trợ phát hiện leak, nhưng không thay thế kiểm soát ownership.

## 8. Điều phối quota khi chạy nhiều node

Bộ đếm `ConcurrentHashMap` và token bucket ở các ví dụ chỉ thống kê **trong một process**. Với 4 node và quota 20 request/s/node, một client phân bố đều có thể gửi tới khoảng 80 request/s trên cả cụm. Để đạt hạn mức toàn cụm, có các lựa chọn:

| Giải pháp | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Quota tại API gateway / reverse proxy | Chặn từ edge, giảm tải Netty server | Cần tin cấu hình định danh và bảo vệ đường đi bypass gateway |
| Sticky routing theo client | Giúp quota cục bộ ổn định cho đa số request | Mất cân bằng, thay node làm reset state |
| Shared rate-limit service hoặc Redis với thao tác nguyên tử | Có thể chia sẻ bucket/counter toàn cụm | Thêm độ trễ, lỗi phụ thuộc, cần fallback và TTL |
| Local quota + global coarse guard | Ít độ trễ, giảm tải backend | Hạn mức cluster chỉ gần đúng trong một số tình huống |

Khi dùng Redis/Lua hoặc dịch vụ quota, phép “đọc bucket → kiểm tra → trừ token” phải nguyên tử nếu cần tính đúng dưới concurrency. Gọi Redis bằng client bất đồng bộ với timeout và circuit breaker; **không gọi I/O chặn trực tiếp trong Netty EventLoop**. Định nghĩa trước hành vi khi quota store lỗi: fail-open, fail-closed hoặc quota cục bộ dự phòng tùy loại endpoint và rủi ro. Mỗi chính sách có hệ quả cho an toàn lẫn tính sẵn sàng.

Phải đặt TTL cho các key, kiểm soát số lượng principal và tránh label metric riêng cho từng IP/user gây bùng nổ cardinality. Đừng coi fail-open là mặc định cho API có tác dụng phụ nhạy cảm, cũng đừng coi fail-closed là mặc định cho tất cả traffic công khai.

## 9. Phản hồi khi vượt limit và tránh tự gây retry storm

Cách từ chối phải phụ thuộc **giai đoạn** và **giao thức**:

| Giai đoạn | Hành động thường dùng |
| --- | --- |
| Trước TLS / trước authentication | Từ chối hoặc đóng Channel sớm; hạn chế phản hồi tốn tài nguyên |
| Giao thức request-response đã sẵn sàng | Trả lỗi quota có mã rõ (HTTP 429 hoặc `RATE_LIMITED` tùy protocol) |
| Server quá tải toàn cục | Shed load có kiểm soát; có thể dùng 503/`SERVER_BUSY` theo giao thức |
| Payload vượt max frame hoặc malformed | Từ chối/đóng; tránh cố parse hoặc trả lại payload lớn |
| Client nhận quá chậm | Backpressure, giới hạn queue, timeout rồi đóng nếu cần |

Nếu giao thức có `Retry-After` hoặc hint backoff, cung cấp giá trị đúng với chính sách và tránh mọi client retry đồng thời. Client Netty cũng phải dùng exponential backoff + jitter và **deadline/retry budget**; retry cùng lúc có thể làm quá tải trầm trọng hơn. Hết token không đồng nghĩa request cũ chắc chắn chưa được xử lý; nếu lỗi xảy ra sau giai đoạn gửi, ứng dụng vẫn cần correlation ID/idempotency để xác định kết quả nghiệp vụ.

Phản hồi quota không được chứa dữ liệu nhạy cảm, trạng thái nội bộ chi tiết hoặc thông tin cho phép đoán identity. Phân biệt quota người dùng, lỗi xác thực và lỗi ứng dụng giúp log và giám sát chính xác.

## 10. Kịch bản triển khai: dịch vụ nhận lệnh qua TCP/TLS

Giả sử server Netty nhận yêu cầu của thiết bị/ứng dụng, có xác thực client và một service xử lý nghiệp vụ phía sau. Chọn **tham số ví dụ**:

- Per IP: tối đa 20 Channel đang mở.
- Global: tối đa 5.000 Channel và 100 handshake TLS đồng thời.
- Sau auth: 5 request/s/client, burst 20; tối đa 8 request in-flight/client.
- Payload: frame tối đa 64 KiB, batch tối đa 10 lệnh, JSON depth tối đa 16.
- Timeout: TLS handshake tối đa 10 s; frame phải hoàn thành trong một deadline riêng.
- Queue: tối đa 50 request hoặc 2 MiB cho mỗi client, lấy điều kiện nào đạt trước.

Luồng bảo vệ:

~~~mermaid
flowchart TD
    A[TCP accept] --> B{Per-IP & global channel quota?}
    B -->|Không| X[Đóng sớm]
    B -->|Có| C{TLS handshake quota & timeout?}
    C -->|Không| X
    C -->|Có| D[Frame decoder có max length]
    D --> E{Frame hợp lệ và trong deadline?}
    E -->|Không| X
    E -->|Có| F[Authentication & per-IP pre-auth rate]
    F --> G{Principal hợp lệ?}
    G -->|Không| Y[Từ chối / giới hạn auth attempt]
    G -->|Có| H{Principal rate bucket còn token?}
    H -->|Không| Z[Trả lỗi quota hoặc đóng]
    H -->|Có| I{Còn in-flight & memory budget?}
    I -->|Không| Z
    I -->|Có| J[Xử lý async có deadline]
    J --> K[Giải phóng in-flight, buffer và state]
~~~

Giả sử một thiết bị mở 30 kết nối từ cùng IP. Hai mươi kết nối đầu có thể được nhận nếu chưa chạm global cap; mười kết nối sau bị đóng ngay khi admission. Một thiết bị khác giữ một kết nối hợp lệ nhưng gửi 30 request liên tục: token bucket cho phép tối đa burst 20 và từ chối các request tiếp theo khi chưa đủ token. Nếu 20 request đầu đều xử lý chậm, in-flight cap 8 tiếp tục bảo vệ service đằng sau; những request vượt cap phải bị từ chối hoặc đợi trong queue hữu hạn tùy hợp đồng.

**Điều đáng chú ý:** việc đóng Channel khi vượt rate không tự động giải phóng một business task đã offload. Cần liên kết cancellation/deadline, xử lý callback tới muộn và cleanup pool, buffer, quota ngay cả khi socket đã mất.

## 11. Kiểm thử và quan sát hệ thống

Đối với Netty, có thể dùng `EmbeddedChannel` để thử handler thuần và reference counting; các tình huống kernel accept queue, TLS handshake thực, nhiều TCP socket và tải đa node cần integration/load test riêng.

| Tình huống kiểm thử | Tiêu chí đạt |
| --- | --- |
| Đúng `maxPerIp` Channel cùng lúc | Được nhận đúng giới hạn, Channel vượt ngưỡng bị từ chối |
| Một Channel đóng hoặc handler được gỡ | Count giảm đúng một lần, không âm hoặc giữ quota ảo |
| Hai EventLoop cùng accept một IP | Tổng active không vượt limit do race trong phép tăng |
| Nhiều request trong một Channel | Rate limiter tính theo decoded request, không theo packet TCP |
| Burst 20 request, sau đó refill | Bucket cho phép burst trong ngưỡng và refill theo elapsed |
| Vượt rate với `ByteBuf` có ref count | Message bị drop được release; message hợp lệ chuyển ownership đúng |
| Kẻ tấn công gửi frame có length quá lớn | Decoder từ chối sớm, không gom payload vô hạn |
| Slowloris gửi ít byte liên tục | Deadline hoàn thành frame/handshake vẫn được áp dụng |
| Client ngắt khi business task chưa xong | In-flight và buffer được thu hồi đúng một lần theo lifecycle |
| Client đọc phản hồi rất chậm | Write buffer và queue không tăng vô hạn; backpressure hoạt động |
| Tài khoản đi qua nhiều node | Quota cluster theo thiết kế đã chọn, không nhân số lần mức mặc định |
| Quota store bị timeout hoặc lỗi | Áp dụng fallback đã định nghĩa, không block EventLoop |

Metric nên tách nhóm để thấy được nguyên nhân:

- `active_channels`, `rejected_connections_total{reason}`, `tls_handshake_inflight` và `tls_handshake_timeout_total`.
- `requests_total{operation}`, `rate_limited_requests_total{rule}`, `inflight_requests` và `request_duration_seconds`.
- `frame_too_large_total`, `queue_depth`, `queued_bytes`, `channel_nonwritable_total` và mức sử dụng direct/heap memory.
- `quota_backend_errors_total`, `quota_fallback_total{policy}`, tỷ lệ retry từ client và timeout ở upstream.

Tránh gắn `userId`, token, IP hoặc raw `requestId` làm nhãn metric có cardinality lớn; nếu cần truy vết, dùng log có giới hạn/tính riêng tư, trace ID và sampling. Cảnh báo nên dựa trên cả tỷ lệ từ chối, saturation thực tế và độ trễ request; nhiều request bị chặn có thể chứng minh guard hoạt động đúng nhưng cũng có thể cho thấy cấu hình quá chặt.

## 12. Checklist thiết kế trước khi đưa vào production

1. Chọn quota theo giai đoạn: **peer IP trước auth**, **principal/tenant sau auth**, và **global cap** cho tài nguyên hệ thống.
2. Phân biệt **connection count**, **request rate**, **in-flight count**, **frame size**, **queued bytes**, và **memory usage**.
3. Chỉ tin định danh client đã xác thực hoặc đến từ proxy tin cậy; xem xét NAT, IPv6 và phân phối nhiều node.
4. Kiểm tra quota **trước** khi thực hiện bước giải mã, xác thực hoặc xử lý nghiệp vụ tốn kém trong khả năng cho phép.
5. Dùng thuật toán nguyên tử giữa nhiều EventLoop; cleanup slot, token bucket không hoạt động, task và `ByteBuf` đúng vòng đời.
6. Đặt timeout cho handshake, frame chậm và công việc nghiệp vụ; hủy hoặc thu hồi tài nguyên khi kết nối chết.
7. Hạn chế mọi hàng đợi theo số phần tử, byte và deadline; phản ứng với `Channel.isWritable()` và tín hiệu backpressure.
8. Định nghĩa mã lỗi quota, backoff/retry và fallback của rate-limit backend; chạy thử kịch bản burst và sự cố.
9. Quan sát metric theo rule, kiểm tra leak/reference counting bằng test và xác minh load shedding khi tải vượt mức thiết kế.

**Câu hỏi tự kiểm tra:** một client chỉ gửi 2 request/giây nên không vượt rate limit 5 request/giây, nhưng mỗi request giữ một tác vụ xử lý 30 giây. Hệ thống có an toàn không? **Chưa chắc.** Sau một thời gian có thể có nhiều request cùng in-flight, dù rate vẫn hợp lệ. Phải đặt thêm giới hạn công việc đồng thời, deadline, queue và ngân sách tài nguyên của các tác vụ đó.
