# Tránh tối ưu cục bộ làm quá tải hệ thống phía sau

## 1. Vấn đề: một thành phần nhanh hơn có thể làm cả hệ thống chậm hơn

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, ta xây dựng client/server bất đồng bộ bằng Netty, sử dụng `EventLoop`, `Channel`, `ChannelPipeline`, codec và các transport TCP/UDP. Ta còn phải quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn EventLoop. Những kỹ thuật tối ưu ở một tầng có thể làm tăng áp lực ở tầng kế tiếp nếu không xét năng lực toàn hệ thống.

Ví dụ, một gateway Netty được tối ưu để nhận 10.000 request/giây. Đội phát triển tăng số worker, gom request thành batch lớn và bật retry nhanh để giảm lỗi tạm thời. Gateway có throughput cao hơn, nhưng database chỉ xử lý ổn định 2.000 request/giây. Hàng đợi truy vấn tăng liên tục, connection pool cạn, thời gian chờ vượt timeout. Client retry, khiến database nhận thêm request. Kết quả là **gateway có vẻ nhanh hơn trong khi toàn dịch vụ chậm và dễ sụp đổ hơn**.

Đó là hiện tượng tối ưu cục bộ: cải thiện một thành phần bằng cách đẩy thêm công việc, độ trễ hoặc chi phí sang thành phần khác.

Bài học này tập trung vào cách tối ưu Netty mà vẫn tôn trọng năng lực của downstream:

- Đo throughput và capacity ở từng tầng thay vì chỉ đo số request gateway nhận.
- Giới hạn concurrency và hàng đợi trước khi gửi công việc tới dịch vụ phía sau.
- Dùng backpressure, admission control, rate limit và load shedding để giữ tải trong ngân sách.
- Điều chỉnh batch, cache, retry và connection pool theo tác động end-to-end.
- Truyền deadline, phân loại lỗi và chỉ retry khi có thể bảo đảm ngữ nghĩa nghiệp vụ.
- Kiểm thử khi downstream chậm, lỗi hoặc phục hồi; chứng minh hệ thống không tạo backlog vô hạn.

## 2. Nhìn hệ thống theo chuỗi năng lực

Một request thường đi qua nhiều thành phần:

```text
Client
  │
  ▼
Netty accept / TLS / decode
  │
  ▼
Authentication / routing / admission control
  │
  ▼
Business worker / application queue
  │
  ▼
Database / cache / RPC / message broker
  │
  ▼
Response encode / TLS / ChannelOutboundBuffer
  │
  ▼
TCP socket / network / client
```

Mỗi tầng có năng lực xử lý, giới hạn kết nối, ngân sách bộ nhớ và thời gian chờ riêng. Nếu tầng A tạo công việc nhanh hơn tầng B xử lý, phần chênh lệch phải nằm ở đâu đó: queue, pending future, connection pool, socket buffer hoặc bộ nhớ ứng dụng.

**Queue không làm tăng capacity của downstream.** Queue chỉ hấp thụ burst trong một khoảng thời gian hữu hạn và đổi bộ nhớ lấy thời gian chờ. Nếu tốc độ đến trung bình lớn hơn tốc độ phục vụ trong thời gian dài, queue sẽ tăng cho đến khi chạm giới hạn hoặc hệ thống hết tài nguyên.

### 2.1. Định nghĩa capacity và offered load

- **Offered load:** tốc độ công việc được gửi tới một thành phần, ví dụ request/giây hoặc byte/giây.
- **Service capacity:** tốc độ thành phần có thể xử lý ổn định trong điều kiện tải và SLA cụ thể.
- **Concurrency:** số công việc đang được thực hiện hoặc đang chiếm một tài nguyên tại cùng thời điểm.
- **Queue depth:** số công việc đã được nhận nhưng chưa bắt đầu hoặc chưa hoàn tất ở một ranh giới được xác định.
- **Latency:** thời gian từ một mốc bắt đầu đến một mốc kết thúc cụ thể; phải nêu rõ đo queue wait, service time hay end-to-end.

Không so sánh hai con số nếu đơn vị hoặc điểm đo khác nhau. Ví dụ 5.000 message/giây ở gateway không thể so trực tiếp với 1.000 transaction/giây ở database nếu mỗi message có thể tạo nhiều truy vấn.

### 2.2. Nút nghẽn quyết định thông lượng end-to-end

Giả sử một request cần gọi database, cache và một dịch vụ RPC. Nếu mỗi thành phần có capacity hữu hạn, throughput toàn tuyến bị giới hạn bởi nút nghẽn và các tài nguyên dùng chung. Tăng worker ở gateway không làm database xử lý nhanh hơn; nó có thể chỉ tăng số request chờ ở database.

Một cách đánh giá hữu ích là vẽ luồng phụ thuộc và ghi rõ:

| Tầng | Đơn vị công việc | Giới hạn cần đo |
|---|---|---|
| Netty ingress | connection, frame, request | accept rate, EventLoop lag, decode CPU |
| Admission | request được nhận | in-flight quota, reject rate |
| Worker | business task | active worker, queue wait, execution time |
| Database | query/transaction | pool active/pending, query latency, lock wait |
| RPC downstream | call | concurrent calls, rate limit, timeout, error rate |
| Netty egress | byte/message | outbound pending, writability, write failure |

## 3. Dùng Little's Law để hiểu hàng đợi

**Little's Law** mô tả quan hệ trong một hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số công việc trung bình đang ở trong hệ thống (đang xử lý và/hoặc chờ, tùy ranh giới đo).
- \(\lambda\): throughput trung bình qua hệ thống.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Ví dụ: downstream xử lý 800 request/giây với thời gian ở trong tầng đó trung bình 40 ms:

\[
L = 800 \times 0.040 = 32
\]

Tức trung bình khoảng 32 request đang ở trong tầng đó. Đây là quan hệ đo đạc, không phải khuyến nghị rằng nên đặt concurrency đúng 32 cho mọi thời điểm.

### 3.1. Khi tốc độ đến vượt capacity

Giả sử database xử lý bền vững 800 request/giây, nhưng gateway gửi 1.200 request/giây. Nếu không reject, giảm tốc hoặc giới hạn queue, lượng backlog tăng xấp xỉ 400 request mỗi giây trong giai đoạn đơn giản hóa này.

```text
Thời điểm     Đến mỗi giây     Xử lý mỗi giây     Backlog tăng
t0                1.200             800                 400
t1                1.200             800                 800
t2                1.200             800               1.200
t3                1.200             800               1.600
...                 ...             ...                 ...
```

Khi backlog tăng, thời gian chờ cũng tăng. Request có thể hết deadline trước khi tới lượt chạy; client timeout rồi retry, khiến offered load tăng thêm. Đây là cách một hệ thống quá tải tự khuếch đại sự cố.

### 3.2. Queue hữu hạn là một phần của thiết kế

Một queue nên có ít nhất:

- Giới hạn số phần tử.
- Giới hạn tổng byte nếu phần tử có kích thước thay đổi.
- Chính sách khi đầy: reject, drop, coalesce, pause producer hoặc chuyển sang durable queue.
- Thời gian chờ tối đa hoặc deadline cho từng công việc.
- Metric queue depth, queue bytes, queue wait và số lần từ chối.

Không đặt queue chỉ theo số message nếu một message có thể lớn hàng megabyte. Không đặt queue theo byte mà bỏ qua số lượng object nhỏ có thể tạo overhead lớn.

## 4. Các tối ưu cục bộ thường gây quá tải downstream

| Tối ưu ở gateway/Netty | Hệ quả có thể xảy ra ở tầng sau | Kiểm soát cần có |
|---|---|---|
| Tăng số worker/thread | Tăng concurrent DB/RPC, cạn pool hoặc quota | Bulkhead, concurrency limit |
| Dùng virtual thread cho mọi request mà không admission | Tạo rất nhiều task chờ downstream | Bounded admission, semaphore, rate limit |
| Gom batch quá lớn | DB transaction/lock lâu, burst tải, tăng latency | Giới hạn count/bytes/time, batch concurrency |
| Tăng queue để giảm reject | Queue wait và memory tăng, request hết hạn | Queue budget, deadline, load shedding |
| Retry nhanh khi lỗi | Request storm, nhân tải đúng lúc downstream yếu | Backoff, jitter, retry budget |
| Tăng connection pool | DB chịu nhiều query đồng thời hơn, contention tăng | Giới hạn theo capacity DB và workload |
| Cache miss đồng loạt | Cache stampede làm nguồn gốc bị gọi dồn dập | Single-flight, TTL jitter, stale-while-revalidate |
| Prefetch quá nhiều | Tạo backlog và chiếm bộ nhớ trước khi consumer cần | Bounded prefetch/credit |
| Nén/mã hóa song song không giới hạn | CPU downstream hoặc EventLoop bị bão hòa | CPU pool, quota, profiling |
| Flush/write nhanh hơn | Client/network chậm, outbound buffer tăng | Watermark, bounded output queue |

Một tối ưu chỉ được coi là tốt khi cải thiện mục tiêu đã định mà vẫn giữ các ràng buộc của hệ thống: latency, error rate, memory, downstream saturation và công bằng giữa tenant/client.

## 5. Đặt ngân sách end-to-end cho request

Mỗi request quan trọng nên có **deadline** hoặc ngân sách thời gian tổng thể. Nếu SLA end-to-end là 500 ms, không thể để mỗi tầng tự chờ 500 ms độc lập.

Ví dụ một request có ngân sách minh họa:

| Giai đoạn | Ngân sách |
|---|---:|
| Nhận frame, decode, validate | 10 ms |
| Chờ admission/worker | 20 ms |
| Business logic + database | 300 ms |
| Gọi dịch vụ RPC | 100 ms |
| Encode và gửi response | 30 ms |
| Dự phòng scheduling/network | 40 ms |
| **Tổng** | **500 ms** |

Các con số cần đo theo phân phối thực tế; bảng không phải cấu hình mặc định. Khi request đã chờ 250 ms ở queue, downstream không nên được cấp lại toàn bộ 500 ms.

### 5.1. Truyền deadline thay vì timeout độc lập

Một request context có thể mang:

```java
record RequestContext(
        String requestId,
        long deadlineNanos,
        String tenantId) {

    long remainingNanos() {
        return Math.max(0L, deadlineNanos - System.nanoTime());
    }

    boolean expired() {
        return remainingNanos() == 0L;
    }
}
```

`System.nanoTime()` phù hợp để tính khoảng thời gian trôi qua trong cùng tiến trình; không gửi giá trị nanoTime giữa các máy như timestamp. Khi truyền qua RPC, dùng deadline tương đối còn lại hoặc định dạng deadline chuẩn có đồng bộ đồng hồ và xử lý clock skew.

Trước khi đưa công việc vào queue, trước khi gọi downstream và trước khi gửi response, kiểm tra ngân sách còn lại. Nếu deadline đã hết, reject hoặc hủy theo policy thay vì tiếp tục tiêu tốn tài nguyên cho kết quả không còn giá trị.

### 5.2. Queue wait cũng tiêu thụ deadline

Đừng chỉ đo thời gian service method. Một request có thể chờ 200 ms trong executor queue rồi chạy query 20 ms. Nếu dashboard chỉ báo query nhanh, hệ thống có thể tưởng đang khỏe dù người dùng phải chờ 220 ms.

Hãy tách ít nhất:

- Admission wait/rejection.
- Worker queue wait.
- Downstream execution time.
- Response scheduling delay.
- Outbound write completion.
- End-to-end latency hoặc application ACK latency.

## 6. Giới hạn concurrency tại ranh giới downstream

### 6.1. Semaphore và bulkhead

Một **bulkhead** tách tài nguyên để một loại tải không chiếm hết khả năng của loại khác. Ví dụ database query, gửi email và gọi API đối tác có thể có quota riêng.

```java
import java.util.concurrent.Semaphore;

final class DownstreamLimits {
    // Các con số chỉ minh họa; phải đo theo capacity thực.
    final Semaphore databaseSlots = new Semaphore(24, true);
    final Semaphore partnerApiSlots = new Semaphore(40, true);
    final Semaphore reportSlots = new Semaphore(4, true);
}
```

Không dùng một semaphore chung cho mọi loại công việc nếu chúng có đặc tính và capacity khác nhau. Query DB ngắn không nên bị một số report export kéo dài chiếm hết slot.

### 6.2. Acquire không được block EventLoop

Trong Netty handler, không gọi `semaphore.acquire()` trên EventLoop. Dùng `tryAcquire()` để quyết định nhận hay từ chối ngay:

```java
if (!limits.databaseSlots.tryAcquire()) {
    ctx.writeAndFlush("BUSY\n");
    return;
}

try {
    workers.execute(() -> {
        try {
            callDatabase();
        } finally {
            limits.databaseSlots.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    limits.databaseSlots.release();
    ctx.writeAndFlush("BUSY\n");
}
```

Đây là pseudocode minh họa admission; code thật cần bảo đảm response đi qua encoder, có request ID, deadline và policy cho client gửi nhiều request. Khi task được nhận, đúng một nhánh phải trả permit; không release hai lần hoặc quên release khi executor từ chối.

### 6.3. Giới hạn cả queue và concurrency

Semaphore giới hạn số task được nhận nếu permit được lấy **trước submit** và trả ở đúng lifecycle. Executor vẫn cần queue hữu hạn. Một pool với 32 worker và queue 64 có giới hạn tổng số công việc được nhận ở tầng đó; nếu queue đầy, reject theo policy.

Không dùng `CallerRunsPolicy` một cách tùy tiện trong Netty. Khi executor từ chối, caller có thể là EventLoop; policy này có thể chạy tác vụ blocking ngay trên EventLoop và phá vỡ toàn bộ thiết kế.

## 7. Ví dụ Netty: admission bounded trước khi gọi database

Ví dụ server TCP nhận một dòng lệnh `LOOKUP item-42\n`. Mỗi Channel chỉ có một request đang xử lý; toàn service giới hạn số tác vụ database được nhận. Dữ liệu được decode thành `String` bất biến trước khi offload, và kết quả quay lại EventLoop để ghi đúng Channel.

### 7.1. Executor và quota ở cấp service

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class BusinessExecutors {
    // 32 task chạy đồng thời, tối đa 32 task chờ.
    final ThreadPoolExecutor databaseWorkers = new ThreadPoolExecutor(
            32, 32, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(32),
            new ThreadPoolExecutor.AbortPolicy());

    // Tối đa 64 task được nhận (running + queued).
    final Semaphore databaseAdmission = new Semaphore(64, true);
}
```

Quota 64 khớp với 32 worker đang chạy và 32 vị trí queue trong ví dụ. Nếu semaphore lớn hơn sức chứa executor, submit có thể bị reject; nếu semaphore nhỏ hơn, một phần queue không được tận dụng. Dù chọn thế nào, **executor vẫn phải có giới hạn độc lập** để bảo vệ chính nó.

### 7.2. Pipeline có framing và encoder

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

final class LookupInitializer extends ChannelInitializer<SocketChannel> {
    private final BusinessExecutors executors;
    private final LookupService service;

    LookupInitializer(BusinessExecutors executors, LookupService service) {
        this.executors = executors;
        this.service = service;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();
        p.addLast("lineFrame", new LineBasedFrameDecoder(4096));
        p.addLast("stringIn", new StringDecoder(StandardCharsets.UTF_8));
        p.addLast("stringOut", new StringEncoder(StandardCharsets.UTF_8));
        p.addLast("lookup", new LookupHandler(executors, service));
    }
}
```

Nếu dùng TLS, thêm `SslHandler` trước decoder plaintext. `StringEncoder` nằm trước handler nghiệp vụ trong pipeline để `ctx.writeAndFlush(String)` từ handler phía sau đi qua encoder theo chiều outbound.

### 7.3. Handler có single-flight và admission control

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.RejectedExecutionException;

interface LookupService {
    String find(String key) throws Exception; // Có thể blocking.
}

final class LookupHandler extends SimpleChannelInboundHandler<String> {
    private final BusinessExecutors executors;
    private final LookupService service;

    // Chỉ truy cập trên EventLoop của Channel này.
    private boolean requestInFlight;

    LookupHandler(BusinessExecutors executors, LookupService service) {
        this.executors = executors;
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        Channel ch = ctx.channel();

        // Protocol ví dụ chỉ cho phép một request đang chờ mỗi Channel.
        if (requestInFlight) {
            ch.close();
            return;
        }

        String prefix = "LOOKUP ";
        if (!line.startsWith(prefix) || line.length() <= prefix.length()) {
            ctx.writeAndFlush("BAD_REQUEST\n");
            return;
        }

        String key = line.substring(prefix.length()).trim();
        if (key.isEmpty() || key.length() > 128) {
            ctx.writeAndFlush("BAD_REQUEST\n");
            return;
        }

        // Protocol single-flight: khóa request tiếp theo cho tới khi
        // response (kể cả BUSY) được ghi xong.
        requestInFlight = true;

        // Admission diễn ra trước submit và không block EventLoop.
        if (!executors.databaseAdmission.tryAcquire()) {
            ctx.writeAndFlush("BUSY\n").addListener(future -> {
                if (!future.isSuccess()) {
                    ch.close();
                } else {
                    requestInFlight = false;
                }
            });
            return;
        }

        final String immutableKey = key;

        try {
            executors.databaseWorkers.execute(() -> {
                final String response;
                try {
                    String value = service.find(immutableKey);
                    response = value == null
                            ? "NOT_FOUND\n"
                            : "OK " + sanitize(value) + "\n";
                } catch (Exception failure) {
                    response = "ERROR\n";
                } finally {
                    // Permit bảo vệ số tác vụ database đang chạy/được nhận.
                    executors.databaseAdmission.release();
                }

                try {
                    ch.eventLoop().execute(() -> {
                        if (!ch.isActive()) {
                            return; // Client đã ngắt; bỏ kết quả.
                        }

                        if (!ch.isWritable()) {
                            // Chính sách minh họa cho client đọc chậm.
                            ch.close();
                            return;
                        }

                        ctx.writeAndFlush(response).addListener(future -> {
                            if (!future.isSuccess()) {
                                ch.close();
                            } else {
                                requestInFlight = false;
                            }
                        });
                    });
                } catch (RejectedExecutionException eventLoopStopped) {
                    // EventLoop shutdown; response là String, không có ByteBuf riêng.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            executors.databaseAdmission.release();
            ctx.writeAndFlush("BUSY\n").addListener(future -> {
                if (!future.isSuccess()) {
                    ch.close();
                } else {
                    requestInFlight = false;
                }
            });
        }
    }

    private static String sanitize(String value) {
        // Không cho dữ liệu service chèn newline vào protocol dòng.
        return value.replace('\r', ' ').replace('\n', ' ');
    }
}
```

**Cách đọc ví dụ:**

1. Request được parse và kiểm tra kích thước trên EventLoop; chưa có lời gọi database.
2. `tryAcquire()` quyết định admission không blocking. Hết slot thì trả `BUSY`.
3. Worker pool có 32 thread và queue 32 phần tử; `AbortPolicy` không chạy task blocking trên EventLoop khi queue đầy.
4. `String` được chuyển sang worker là immutable, không cần giữ `ByteBuf` inbound sau khi `SimpleChannelInboundHandler` kết thúc.
5. Worker gọi database, rồi schedule kết quả về `ch.eventLoop()`. Worker không trực tiếp thay đổi `requestInFlight` hoặc Channel state.
6. Callback kiểm tra Channel còn active và writable trước khi ghi. Write future được quan sát để đóng khi lỗi.
7. Protocol ví dụ chỉ cho một request outstanding mỗi Channel. Với pipelining hoặc HTTP/2, cần request ID/stream state và quota riêng.

Trong production, cần thêm deadline truyền tới database, giới hạn kích thước response, metrics cho queue wait/query time, rate limit theo tenant, audit, cancellation nếu driver hỗ trợ và graceful shutdown. `sanitize` chỉ minh họa bảo vệ framing; không thay thế escaping/encoding theo protocol thực tế.

## 8. Backpressure phải truyền về nguồn tạo tải

Netty cung cấp tín hiệu `Channel.isWritable()` và `channelWritabilityChanged(...)` dựa trên trạng thái outbound của Channel. Khi vượt high watermark, Channel có thể trở thành unwritable; khi pending giảm xuống dưới low watermark, nó có thể writable trở lại nếu không có cờ khác giữ trạng thái.

Nhưng đây là backpressure **ở đường outbound của Channel**. Nó không tự giới hạn request đang được gửi sang database hoặc RPC. Cần nối tín hiệu với đúng nguồn:

```text
Client input → Netty handler → business queue → database
                                  ▲
                                  │
                    admission / quota / pause
                                  │
                                  └── downstream capacity

Business response → ChannelOutboundBuffer → TCP
                          │
                          └── isWritable / watermark
                                   │
                                   └── pause output producer
```

### 8.1. Không nhầm hai chiều backpressure

- **Input/business backpressure:** hạn chế request được nhận và gửi tới downstream khi worker/database không còn capacity.
- **Output backpressure:** hạn chế response/message được đưa vào Channel khi peer đọc chậm.

Một Channel có thể writable nhưng database đã quá tải. Ngược lại, database khỏe nhưng một client cụ thể không đọc response, làm outbound Channel unwritable. Cần metric và quota riêng cho hai chiều.

### 8.2. Dùng channelWritabilityChanged đúng cách

Handler có thể dừng producer khi Channel unwritable và tiếp tục khi writable trở lại. Không gọi `Thread.sleep()` hoặc vòng lặp đợi trong EventLoop. Nếu ứng dụng có queue response riêng, queue phải giới hạn theo số message và byte; khi đầy, áp dụng drop/coalesce/reject/disconnect tùy semantics.

### 8.3. AUTO_READ và giới hạn upstream

`channel.config().setAutoRead(false)` có thể tạm ngừng yêu cầu đọc tự động từ socket. Đây là một công cụ, không phải backpressure tức thời tới ứng dụng client:

- Dữ liệu đã đọc hoặc đã decode vẫn có thể đang nằm trong pipeline.
- TCP cần thời gian để receive window phản ánh việc server không đọc.
- Tầng TLS/protocol có thể cần đọc control messages để tiến triển.
- WebSocket Ping/Pong/Close và HTTP/2 control/flow-control không nên bị bỏ qua tùy tiện.

Với TCP request/response đơn giản, có thể pause read khi đã nhận đủ số request in-flight. Với HTTP/2, thường cần điều khiển theo stream/connection flow control. Với UDP, không có cơ chế TCP receive-window để buộc sender giảm tốc; phải dùng rate limit, drop và protocol-level feedback nếu cần.

## 9. Tối ưu batch mà không tạo burst cho downstream

Batching có thể giảm overhead round trip và transaction, nhưng batch lớn thường tạo burst và giữ lock lâu hơn.

Ví dụ một service nhận 1.000 event/giây:

- Batch 10: nhiều transaction nhỏ, overhead cao hơn nhưng thời gian chờ và lock scope có thể thấp.
- Batch 1.000: ít transaction hơn, nhưng một transaction lớn có thể tăng lock contention, log/redo pressure, memory và tail latency.
- Nhiều batch lớn chạy song song: có thể làm database nhận burst lớn hơn capacity.

### 9.1. Giới hạn batch theo ba chiều

Một batcher nên có:

1. **Max count:** số phần tử tối đa.
2. **Max bytes:** tổng payload tối đa.
3. **Max delay:** thời gian chờ tối đa trước khi flush/submit batch.

Ngoài ra, giới hạn **số batch đang chạy song song**. Nếu một batch đang chạy lâu, không tiếp tục mở thêm batch vô hạn chỉ vì timer mới hết hạn.

### 9.2. Batch phải có deadline và chính sách lỗi

Nếu một phần tử trong batch lỗi, cần xác định:

- Toàn batch rollback hay xử lý từng phần?
- Có thể retry riêng phần tử lỗi không?
- Thao tác có idempotent không?
- Kết quả một phần có thể được báo lại không?
- Batch đã quá deadline thì còn đáng thực hiện không?

Không retry cả batch nếu đã commit một phần mà không có idempotency hoặc transaction boundary rõ ràng. Không gom thao tác có semantics khác nhau chỉ vì chúng cùng loại message.

## 10. Retry có thể khuếch đại sự cố

Retry hữu ích khi lỗi thực sự tạm thời và request còn thời gian hoàn thành. Nhưng retry nhanh từ nhiều client có thể tạo **retry storm**.

Giả sử một downstream capacity 1.000 request/giây đang nhận 1.200 request/giây. Nếu 20% request timeout và client lập tức retry, offered load có thể tăng thêm 240 request/giây, làm downstream càng quá tải. Nhiều retry chồng lặp có thể tạo thêm nhiều request thực tế hơn số thao tác người dùng yêu cầu.

### 10.1. Exponential backoff và jitter

Một policy tham khảo:

```text
delay(attempt) = min(maxDelay, baseDelay × 2^attempt)
actualDelay    = random(0, delay(attempt))  // full jitter
```

Jitter giúp các client không đồng loạt retry đúng một thời điểm. Cần có số lần retry tối đa, tổng retry budget và deadline. Không retry lỗi validation, permission denied hoặc các lỗi nghiệp vụ không thể tự phục hồi.

### 10.2. Retry chỉ khi ngữ nghĩa cho phép

| Tình huống | Quyết định cần cân nhắc |
|---|---|
| Connect thất bại trước khi gửi request | Có thể retry theo deadline/backoff |
| Read timeout sau khi gửi lệnh ghi | Kết quả có thể đã commit; cần idempotency/status lookup |
| HTTP 429 / rate limit | Tôn trọng retry-after nếu có, áp dụng jitter và budget |
| HTTP 5xx tạm thời | Retry có điều kiện, giới hạn số lần và deadline |
| Authentication/authorization failure | Không retry tự động như lỗi mạng |
| Validation/business conflict | Thường trả lỗi; không retry mù quáng |
| Database connection reset khi commit | Kết quả có thể không rõ; cần transaction/idempotency strategy |

**Timeout không chứng minh thao tác chưa xảy ra.** Với thanh toán, đặt vé hoặc cập nhật cấu hình, dùng idempotency key và khả năng tra cứu trạng thái thay vì retry mù.

## 11. Cache có thể làm tăng tải khi miss hoặc hết hạn đồng loạt

Cache giảm tải cho database khi hit, nhưng cũng có thể tạo stampede:

1. Một key phổ biến hết TTL.
2. Hàng nghìn request cùng miss.
3. Tất cả đồng thời gọi database để lấy cùng một dữ liệu.
4. Database bị burst dù tỷ lệ cache hit bình thường rất cao.

Biện pháp:

- **Single-flight per key:** chỉ một tác vụ làm mới key; request khác dùng kết quả đang chờ hoặc stale value theo policy.
- **TTL jitter:** phân tán thời điểm hết hạn, tránh nhiều key cùng expire.
- **Stale-while-revalidate:** nếu dữ liệu cho phép, trả dữ liệu cũ trong một khoảng ngắn trong lúc refresh.
- **Bounded refresh concurrency:** giới hạn số key được làm mới cùng lúc.
- **Negative caching có thời hạn:** tránh lặp truy vấn cho key không tồn tại, nếu semantics cho phép.
- **Cache size/eviction:** giới hạn bộ nhớ và tránh giữ dữ liệu nhạy cảm quá thời hạn.

Không cache quyết định quyền truy cập quá lâu nếu quyền có thể bị thu hồi. Cache phải có key theo tenant/principal/resource đúng cách để tránh rò dữ liệu giữa người dùng.

## 12. Connection pool lớn hơn không đồng nghĩa downstream nhanh hơn

Tăng connection pool có thể giảm thời gian chờ lấy connection khi pool đang quá nhỏ, nhưng cũng có thể tăng số query đồng thời tới database. Nếu database đã bão hòa CPU, disk hoặc lock, thêm connection làm contention lớn hơn.

Khi điều chỉnh pool, đo:

- Pool active/idle/pending.
- Thời gian chờ lấy connection.
- Query latency và lock wait.
- Database CPU, I/O, replication lag.
- Số request đang chạy và timeout.
- Số connection thực tế ở tất cả instance, không chỉ một process.

Nếu có 10 instance, mỗi instance pool 50 connection, database có thể nhận tối đa 500 connection từ dịch vụ này. Cần tính **tổng theo toàn cluster** và cộng các client/worker khác.

Không giữ connection trong khi chờ tác vụ không liên quan như gọi API ngoài hoặc ghi file. Giữ connection lâu làm giảm capacity pool và tăng queue wait của request khác.

## 13. Bulkhead, circuit breaker và load shedding

Ba kỹ thuật này bổ sung nhau nhưng giải quyết vấn đề khác nhau:

| Kỹ thuật | Mục tiêu | Hành vi |
|---|---|---|
| **Bulkhead** | Cô lập tài nguyên | Giới hạn concurrency/queue theo downstream hoặc loại tác vụ |
| **Circuit breaker** | Ngừng gọi dependency đang lỗi kéo dài | Chuyển open, từ chối nhanh; sau thời gian thử half-open |
| **Load shedding** | Bảo vệ hệ thống khi tải vượt khả năng | Từ chối công việc ít ưu tiên hoặc không còn deadline |
| **Rate limit** | Giới hạn tốc độ request | Token bucket/sliding window theo client/tenant/route |
| **Admission control** | Chỉ nhận công việc còn ngân sách | Kiểm tra quota trước khi xếp hàng hoặc gọi downstream |

Circuit breaker không thay thế timeout hay bulkhead. Nếu không có giới hạn concurrency, trước khi breaker mở vẫn có thể có rất nhiều request đang chờ. Nếu breaker mở, response lỗi nhanh cũng cần rate/queue policy để không tạo thêm tải cho các tầng khác.

### 13.1. Load shedding theo mức ưu tiên

Ví dụ API dashboard có các loại công việc:

- P0: xác nhận giao dịch đã commit.
- P1: cập nhật trạng thái thiết bị quan trọng.
- P2: truy vấn báo cáo tương tác.
- P3: thống kê nền có thể chạy lại.

Khi tải cao, có thể từ chối P3 trước, giảm tần suất P2, giữ capacity cho P0/P1. Việc phân loại phải rõ ràng, tránh để mọi request tự khai priority cao. Không drop công việc đã commit hoặc message cần bảo đảm giao hàng mà không có durable state/ACK.

### 13.2. Fairness giữa tenant

Một tenant gửi burst lớn không nên chiếm hết slot của tenant khác. Có thể kết hợp global quota với quota per-tenant, weighted fair queue hoặc rate limit theo danh tính đã xác thực. Cẩn trọng với label/metric cardinality khi tenant rất nhiều; không tạo time series vô hạn.

## 14. Điều chỉnh parallelism theo loại công việc

### 14.1. I/O-bound và CPU-bound khác nhau

- **I/O-bound:** phần lớn thời gian chờ database/RPC; concurrency bị giới hạn bởi downstream và connection pool.
- **CPU-bound:** phần lớn thời gian dùng CPU để encode, compress, encrypt hoặc tính toán; tăng thread có thể gây context switching và tranh chấp CPU.
- **Mixed:** cần tách phần CPU khỏi phần chờ I/O hoặc đặt pool/quota khác nhau.

Virtual thread giúp triển khai nhiều tác vụ chờ blocking với ít platform thread hơn, nhưng không tạo thêm capacity cho database. Netty EventLoop vẫn phải xử lý I/O; không đưa CPU-bound/blocking job dài vào callback của nó.

### 14.2. Không để một pool dùng chung cho mọi việc

Nếu report export chiếm toàn bộ worker, các truy vấn nhỏ cũng phải chờ. Có thể tách pool theo downstream hoặc loại công việc, nhưng không tạo pool vô hạn. Mỗi pool cần capacity, queue, timeout, rejection và metrics riêng.

## 15. Đo hiệu quả end-to-end thay vì chỉ đo throughput gateway

Một thử nghiệm tối ưu nên thu thập các số liệu sau:

| Nhóm | Metric |
|---|---|
| Ingress | request rate, accepted/rejected, frame decode latency |
| Admission | in-flight, permit usage, rejection rate |
| Worker | active threads, queue depth/bytes, queue wait, task duration |
| Downstream | connection pool pending, query/RPC latency, error/timeout, CPU |
| Egress | Channel writable ratio, outbound pending, write failure, response queue |
| User impact | p50/p95/p99 end-to-end latency, timeout, success rate |
| Stability | heap/direct memory, GC, EventLoop lag, retry rate, recovery time |

Không kết luận tối ưu thành công chỉ vì throughput gateway tăng. So sánh trong cùng điều kiện tải và kiểm tra downstream saturation, p99, error rate và thời gian phục hồi.

### 15.1. Thử tải mở và tải đóng

- **Closed-loop load test:** client gửi request mới sau khi request trước hoàn tất; khi server chậm, tốc độ tạo request tự giảm. Có thể che giấu queue growth.
- **Open-loop load test:** client phát request theo tốc độ mục tiêu độc lập với latency phản hồi; hữu ích để thấy điều gì xảy ra khi offered load vượt capacity.

Nên dùng cả hai. Open-loop giúp phát hiện overload và queue tăng; closed-loop giúp đo trải nghiệm client dưới mô hình chờ response. Đảm bảo load generator không trở thành bottleneck.

### 15.2. Thử nghiệm capacity có kiểm soát

1. Xác định baseline với downstream khỏe.
2. Tăng offered load theo từng bước, giữ đủ lâu để queue/latency phản ánh trạng thái ổn định.
3. Ghi throughput thành công, reject, queue wait, downstream saturation và p99.
4. Làm chậm hoặc giới hạn downstream để mô phỏng bottleneck.
5. Xác minh admission control giữ backlog trong giới hạn.
6. Dừng tải, quan sát hệ thống drain queue và phục hồi.
7. Chạy lại với retry/cache/batch policy mới và so sánh cùng workload.

Không tạo tải phá hoại lên database production. Dùng môi trường thử nghiệm có quota và dừng khi chạm giới hạn đã thống nhất.

## 16. Các dấu hiệu cho thấy đang tối ưu cục bộ

| Dấu hiệu | Cách diễn giải cần kiểm tra |
|---|---|
| Gateway throughput tăng nhưng downstream latency tăng nhanh | Có thể đang đẩy quá nhiều concurrency xuống dependency |
| Thread/virtual thread tăng nhưng throughput không tăng | Nút nghẽn ở DB, lock, CPU hoặc network |
| Queue depth tăng đều dù worker hoạt động tối đa | Offered load vượt service capacity |
| Retry rate tăng cùng lúc với 5xx/timeout | Retry storm có thể khuếch đại overload |
| Pool active luôn max và pending tăng | Pool/downstream là bottleneck; tăng pool cần đánh giá DB |
| Cache hit cao nhưng DB vẫn có burst | Stampede, key skew hoặc miss refresh đồng thời |
| Batch lớn giảm CPU nhưng p99 tăng | Queue/batch wait hoặc transaction duration tăng |
| Outbound Channel writable nhưng request DB bị reject | Hai hướng backpressure khác nhau |
| Client nhanh cũng chậm khi một tenant burst | Thiếu fairness/bulkhead |
| Sau khi giảm tải, hệ thống phục hồi rất chậm | Backlog lớn, retry đang tiếp diễn hoặc resource leak |

## 17. Kiểm thử với Netty và EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra handler admission và outbound response mà không cần socket thật. Nó không mô phỏng database capacity hoặc TCP congestion; các tình huống đó cần fake service có điều khiển và integration/load test.

### 17.1. Kiểm thử từ chối khi hết permit

Có thể dùng một `Semaphore` có 0 permit trong test và gửi request hợp lệ:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.Semaphore;

import static org.junit.jupiter.api.Assertions.*;

@Test
void rejectsWhenDownstreamCapacityIsExhausted() {
    Semaphore noCapacity = new Semaphore(0);
    EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new AdmissionProbeHandler(noCapacity));

    try {
        channel.writeInbound("LOOKUP item-42");

        ByteBuf response = channel.readOutbound();
        assertNotNull(response);
        try {
            assertEquals("BUSY\n",
                    response.toString(StandardCharsets.UTF_8));
        } finally {
            response.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
```

`AdmissionProbeHandler` ở đây là handler test nhỏ được xây dựng để cô lập hành vi admission; không phải `LookupHandler` đầy đủ ở mục 7. Khi test handler thật, inject executor/service có thể điều khiển để xác minh không gọi downstream nếu `tryAcquire()` thất bại.

### 17.2. Ma trận test cần có

| Kịch bản | Điều cần chứng minh |
|---|---|
| Downstream còn quota | Request được nhận, gọi service đúng một lần |
| Hết permit | Reject nhanh, không submit task |
| Worker queue đầy | Rejection được xử lý, permit trả đúng |
| Service chậm | In-flight không vượt quota |
| Channel đóng trước completion | Không ghi response vào Channel đóng |
| Client gửi pipelining vượt policy | Được reject/đóng theo protocol |
| Response lớn | Bị giới hạn trước khi làm outbound queue tăng |
| Channel unwritable | Producer bị pause hoặc output queue bounded |
| Downstream timeout | Không retry vô hạn, deadline được giữ |
| Retry nhiều client | Backoff/jitter và retry budget giới hạn tải |
| Cache miss đồng loạt | Single-flight/refresh quota ngăn stampede |
| Tenant burst | Tenant khác vẫn có capacity theo fairness policy |
| Hệ thống phục hồi | Queue drain trong thời hạn, không gửi trùng |

### 17.3. Integration/load test cho downstream chậm

Dùng một downstream giả lập có giới hạn concurrency và độ trễ điều khiển được. Tăng request rate qua Netty server, rồi làm downstream chậm hơn. Kiểm tra:

- Số request admitted không vượt quota.
- Queue depth/bytes không tăng vô hạn.
- Reject rate tăng rõ khi capacity đã cạn.
- EventLoop lag vẫn nằm trong ngân sách vì không có blocking wait.
- Client nhanh/tenant khác không bị ảnh hưởng quá mức.
- Khi downstream phục hồi, backlog giảm và retry không tạo đợt tải mới.

## 18. Ghi nhớ

- **Tối ưu một tầng có thể làm quá tải tầng sau.** Đánh giá hiệu quả theo throughput, latency, error rate và tài nguyên end-to-end.
- Dùng **Little's Law** để hiểu quan hệ giữa throughput, latency và số request đang ở trong hệ thống; queue không làm tăng capacity.
- Giới hạn concurrency và queue **trước khi submit** công việc tới database/RPC; không block Netty EventLoop để chờ permit.
- Tách bulkhead theo downstream, tenant hoặc loại công việc; dùng admission control và load shedding có ưu tiên.
- Batch phải giới hạn count, byte, delay và số batch chạy song song; batch lớn có thể tăng lock time và tail latency.
- Retry cần exponential backoff, jitter, retry budget, deadline và idempotency phù hợp; timeout không chứng minh thao tác chưa commit.
- Cache cần chống stampede; connection pool phải được tính trên tổng số instance và capacity database.
- `Channel.isWritable()` bảo vệ đường outbound của Channel, không tự giới hạn request đi tới database.
- Kiểm thử với downstream chậm, lỗi và phục hồi; đo cả queue wait, p99, rejection, retry, EventLoop lag và thời gian drain.

### Tài liệu tham khảo

- [Little's Law — John D. C. Little, A Proof for the Queuing Formula L = λW](https://doi.org/10.1287/opre.9.3.383)
- [Google SRE Book — Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/)
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/)
- [Netty 4.1 — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html)
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
