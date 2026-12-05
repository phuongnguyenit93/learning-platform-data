# Pool warm-up, reconnect đồng loạt và kiểm soát tốc độ tạo mới

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Pool tài nguyên ngoài JDBC thường quản lý HTTP connection, Redis connection, gRPC channel, socket, client tới message broker, TLS session hoặc resource đắt tiền khác. Việc tạo mới có thể cần DNS, TCP, TLS, authentication, handshake giao thức, cấp phát buffer và trao đổi metadata.

Warm-up giúp chuẩn bị một phần capacity trước khi nhận tải thật. Nhưng nếu mọi instance cùng warm-up hoặc reconnect sau deploy, node restart hay network outage, chính quá trình chuẩn bị có thể tạo một đợt tải đột biến lên DNS, TLS, broker và downstream. Cần giới hạn số resource tạo đồng thời, tốc độ tạo mới, số lần retry và tổng ngân sách theo destination; đồng thời phân tán thời điểm warm-up/reconnect giữa các instance.

## 1. Pool tài nguyên ngoài JDBC là gì?

Pool là component quản lý một tập resource có chi phí tạo/khởi tạo đáng kể để nhiều operation có thể dùng lại. Pool thường cấp một lease/handle cho caller, thu hồi lease khi caller hoàn tất và quyết định khi nào tạo, giữ idle, validate, evict hoặc đóng resource vật lý.

Ví dụ thường gặp:

| Resource/client | Tài nguyên được tái sử dụng | Công việc tạo mới có thể bao gồm |
|---|---|---|
| HTTP client/connection pool | TCP/TLS connection, HTTP/2 stream capacity | DNS, TCP connect, TLS handshake, proxy negotiation |
| Redis client/pool | TCP connection, protocol session | Connect, AUTH, SELECT, HELLO, TLS và cấu hình connection |
| gRPC client | Channel, HTTP/2 connection, subchannel | DNS/service discovery, TCP/TLS, HTTP/2 settings, health check |
| Message broker client | Producer/consumer network connections | DNS, TLS/SASL, metadata fetch, coordinator discovery |
| WebSocket client | Persistent socket/session | TCP/TLS handshake, HTTP upgrade, authentication |
| LDAP/SMTP client | Session/socket | Connect, TLS, bind/authentication và capability negotiation |
| Object/buffer pool | Buffer hoặc object có thể tái sử dụng | Cấp phát heap/direct memory, khởi tạo hoặc zero-fill |

Không phải mọi client đều cần một pool connection do ứng dụng tự quản lý. Một số client như Kafka producer hoặc gRPC `Channel` được thiết kế để dùng chung lâu dài; tạo một instance cho mỗi request là sai lifecycle. Hãy đọc contract của thư viện: pool có thể quản lý physical connection, logical lease, channel, stream hoặc object buffer khác nhau.

## 2. Tạo resource mới tốn những gì?

Một lần tạo kết nối mạng có thể sử dụng nhiều tài nguyên:

- CPU cho DNS parsing, TLS cryptography, certificate validation và protocol negotiation.
- Heap cho client object, future, metadata, request/response state và decoded configuration.
- Native/kernel memory cho socket buffer, TLS/native buffer và direct memory.
- File descriptor/handle và ephemeral port.
- Thread hoặc executor task chờ connect, handshake, authentication hoặc health check.
- Capacity của DNS resolver, proxy, load balancer, broker và dịch vụ đích.

Vì thế, `maxPoolSize` không đủ để bảo vệ hệ thống. Một pool có thể giữ tối đa 100 resource nhưng nếu 100 resource được tạo trong cùng một mili giây, downstream vẫn có thể bị handshake storm. Cần cả **giới hạn số resource đang tồn tại** và **giới hạn tốc độ resource được tạo mới**.

## 3. Warm-up: mục tiêu và các mức độ

Warm-up là quá trình chuẩn bị resource hoặc đường đi xử lý trước khi workload đầy đủ đến. Tùy hệ thống, warm-up có thể gồm:

1. Tạo client object và load cấu hình.
2. Khởi tạo resolver, TLS context, credential provider hoặc metadata cache.
3. Tạo một số connection idle ban đầu.
4. Thực hiện handshake/authentication và protocol negotiation.
5. Gửi health check hoặc request synthetic an toàn.
6. Đo latency/error và xác nhận resource có thể phục vụ.

Phân biệt các mức:

- **Process warm-up:** class loading, JIT compilation, dependency injection và client object initialization.
- **Pool warm-up:** tạo sẵn một số resource vật lý đến mức min-idle hoặc warm target.
- **Protocol warm-up:** thực hiện TLS/auth/metadata handshake để connection sẵn sàng.
- **Traffic warm-up:** tăng dần request thật hoặc synthetic traffic để cache và downstream đạt trạng thái ổn định.

Không phải service nào cũng cần warm-up tất cả các mức. Một client HTTP/2 có thể dùng một connection để multiplex nhiều request; tạo 50 connection không nhất thiết làm throughput tốt hơn. Một Kafka producer có thể cần metadata fetch và broker connection, không cần tạo hàng trăm producer instance.

## 4. Lazy initialization và eager warm-up

Hai cách khởi tạo phổ biến:

| Cách | Ưu điểm | Rủi ro/chi phí |
|---|---|---|
| Lazy/on-demand | Chỉ tạo resource khi có nhu cầu; startup nhanh; ít resource idle | Request đầu tiên chịu cold-start latency; nhiều request đầu có thể cùng kích hoạt tạo mới |
| Eager warm-up | Một phần capacity sẵn sàng trước traffic; giảm latency cold-start | Startup chậm hơn; tốn resource idle; có thể tạo burst nếu nhiều instance khởi động cùng lúc |
| Hybrid | Tạo một baseline nhỏ rồi tăng dần theo demand | Cần controller và metric để tránh tăng quá nhanh |

Hybrid thường phù hợp với service có tải dao động: khởi tạo client/context trước, mở một lượng connection nhỏ, sau đó scale pool theo demand với tốc độ có giới hạn.

## 5. Warm-up không đồng nghĩa pool phải đạt max size

`minIdle`, `initialSize`, `warmTarget` và `maxPoolSize` là các khái niệm khác nhau:

- `minIdle`: số resource idle mà pool cố gắng duy trì.
- `initialSize`: số resource tạo trong quá trình khởi tạo, nếu thư viện hỗ trợ.
- `warmTarget`: mục tiêu resource sẵn sàng trước khi nhận traffic đầy đủ.
- `maxPoolSize`: giới hạn tổng resource đồng thời.
- `maxConnecting`: giới hạn số thao tác tạo kết nối đang diễn ra đồng thời, nếu pool hỗ trợ.

Warm-up lên 100% `maxPoolSize` thường lãng phí nếu tải ban đầu thấp. Chọn baseline theo traffic dự kiến và khả năng downstream. Pool có thể bắt đầu ở 5–10% capacity, rồi tăng dần khi có demand và latency phù hợp; tỷ lệ cụ thể phải đo theo workload, không áp dụng như default phổ quát.

### Resource idle vẫn có chi phí

Connection idle vẫn có thể giữ FD, socket buffer, TLS state, server-side session và slot ở phía dependency. Giữ quá nhiều idle resource làm tăng memory và connection count dù request rate thấp. Cần đặt idle timeout, max lifetime và minimum idle hợp lý.

## 6. Readiness: khi nào instance được nhận traffic?

Một process đang chạy không có nghĩa dependency đã sẵn sàng. Readiness nên phản ánh khả năng phục vụ theo contract:

- Client object/configuration đã khởi tạo.
- Credential/trust material hợp lệ và có thể được load.
- Pool đạt baseline cần thiết hoặc có khả năng mở resource trong giới hạn thời gian.
- Dependency health check thành công nếu dependency là bắt buộc.
- Warm-up không vượt quá resource budget và error threshold.

Không nhất thiết phải đợi pool đạt `maxPoolSize` mới readiness thành công. Readiness gate quá chặt có thể khiến toàn bộ replica cùng unavailable trong khi một baseline nhỏ đã đủ phục vụ.

### Liveness và readiness khác nhau

- **Liveness** trả lời process có còn hoạt động và có thể tiếp tục không.
- **Readiness** trả lời instance có nên nhận request mới không.
- **Startup probe** cho phép ứng dụng có thời gian khởi tạo trước khi health policy thông thường bắt đầu.

Dependency tạm thời unavailable không phải lúc nào cũng nên làm liveness fail và khiến orchestrator restart process liên tục. Restart lặp lại có thể tạo reconnect storm lớn hơn sự cố ban đầu.

## 7. Warm-up theo batch và giới hạn concurrency

Thay vì tạo toàn bộ resource trong một vòng lặp không giới hạn, chia warm-up thành batch:

1. Chọn target ban đầu.
2. Mỗi batch chỉ mở tối đa `K` resource đồng thời.
3. Giới hạn tốc độ bắt đầu tạo mới, ví dụ `R` lần/giây.
4. Chờ kết quả batch hoặc chờ khoảng nghỉ có jitter.
5. Kiểm tra lỗi, latency, downstream health và budget.
6. Tiếp tục batch kế tiếp nếu hệ thống còn capacity.
7. Dừng hoặc giảm tốc khi error/latency vượt ngưỡng.

`K` giới hạn số thao tác connect/handshake đang in-flight; `R` giới hạn tốc độ tạo mới. Hai giới hạn bổ sung cho nhau: handshake có thể mất vài giây, nên chỉ giới hạn rate vẫn có thể tạo quá nhiều thao tác đồng thời khi latency tăng.

### Ví dụ tính tải warm-up

Giả sử mỗi instance cần tạo thêm 20 connection, warm-up rate là 2 connection/giây/instance và có 30 instance. Nếu tất cả bắt đầu cùng lúc, aggregate rate có thể đạt 60 connection/giây. Nếu thêm startup jitter và global budget cho destination, tốc độ được phân tán và kiểm soát tốt hơn.

Luôn tính **aggregate rate toàn fleet**, không chỉ rate của một process.

## 8. Phân tán warm-up giữa các instance

Khi deploy 50 replica cùng lúc, cấu hình “mỗi replica mở 10 connection ngay khi start” có thể tạo 500 connection gần như đồng thời. Để giảm đồng bộ:

- Thêm random startup delay (jitter) trong một cửa sổ được kiểm soát.
- Tăng warm-up target theo từng đợt rollout/canary.
- Dùng `maxSurge`/deployment pacing phù hợp với capacity dependency.
- Giới hạn số instance mới được warm-up cùng lúc.
- Dùng shared rate limit hoặc cấp quota theo replica khi cần bảo đảm fleet-wide cap.
- Không để mọi instance refresh token, DNS cache hoặc connection lifetime cùng thời điểm.

Jitter phân tán thời điểm nhưng không tự tạo global limit. Nếu mỗi instance có rate 5/giây và số instance tăng từ 10 lên 100, aggregate rate vẫn tăng mười lần. Với dependency có capacity giới hạn, cần tính quota theo fleet hoặc theo destination.

## 9. Reconnect storm là gì?

Reconnect storm là tình trạng nhiều client đồng loạt tạo lại connection sau khi một lượng lớn connection bị đóng hoặc mất khả năng sử dụng. Nguyên nhân thường gặp:

- Database/cache/broker restart hoặc failover.
- Network flap, firewall/NAT timeout hoặc load balancer reset.
- Deploy/rolling restart khiến nhiều instance khởi động cùng lúc.
- DNS record thay đổi hoặc service discovery trả endpoint mới.
- Certificate rotation hoặc credential rotation làm nhiều connection cần tạo lại.
- Pool max lifetime giống nhau khiến connection hết hạn đồng loạt.
- Idle eviction đóng nhiều connection trong một chu kỳ.
- Một health check thất bại làm controller invalidate toàn bộ pool.

Mỗi client reconnect có thể cần DNS, TCP, TLS, authentication và metadata request. Dependency đang hồi phục phải xử lý cả tải nghiệp vụ lẫn tải reconnect; nếu reconnect không giới hạn, nó có thể tiếp tục bị quá tải và không bao giờ phục hồi ổn định.

## 10. Retry ngay lập tức làm sự cố nặng hơn

Nếu 10.000 client nhận `Connection reset` và tất cả retry ngay, chúng tạo một đợt SYN/handshake/authentication mới cùng lúc. Nếu thất bại, chúng lại retry ngay, tạo vòng lặp tải.

Hệ quả:

- CPU tăng do TLS handshake và authentication.
- DNS resolver và service discovery bị query burst.
- FD, ephemeral port và kernel socket memory tăng.
- Executor/thread pool bị chiếm bởi thao tác connect đang chờ.
- Broker/proxy nhận nhiều session setup hơn khả năng xử lý.
- Request nghiệp vụ bị chậm do connection pool chưa sẵn sàng.
- Recovery kéo dài vì dependency liên tục bị reconnect traffic làm quá tải.

Retry policy phải có backoff, jitter, attempt cap và concurrency/rate limit. Khi dependency rõ ràng đang unavailable, circuit breaker hoặc cooldown có thể ngăn việc gửi request mới cho đến khi probe có kiểm soát.

## 11. Exponential backoff và full jitter

Exponential backoff tăng cửa sổ chờ theo số lần thất bại:

\[
capDelay_n = \min(maxDelay, baseDelay \times 2^n)
\]

Full jitter chọn thời gian chờ ngẫu nhiên trong cửa sổ:

\[
delay_n \sim Uniform(0, capDelay_n)
\]

Ví dụ `baseDelay = 200 ms`, `maxDelay = 10 s`:

| Lần thất bại | Cửa sổ full-jitter tối đa |
|---:|---:|
| 0 | 200 ms |
| 1 | 400 ms |
| 2 | 800 ms |
| 3 | 1.6 s |
| 4 | 3.2 s |
| 5 trở đi | Tối đa 10 s |

Mỗi client nhận delay khác nhau, giảm khả năng tất cả reconnect cùng nhịp. Cần thêm giới hạn tổng số lần thử hoặc retry budget theo thời gian; backoff không được trở thành vòng lặp vô hạn.

Ví dụ helper Java tính full jitter với giới hạn trên, tránh phép nhân lũy thừa có thể overflow:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

Duration fullJitterDelay(int retryIndex, Duration base, Duration cap) {
    if (retryIndex < 0 || base.isNegative() || base.isZero()
            || cap.compareTo(base) < 0) {
        throw new IllegalArgumentException("Invalid backoff configuration");
    }

    long upper = base.toMillis();
    long maximum = cap.toMillis();
    if (upper <= 0 || maximum < upper || maximum == Long.MAX_VALUE) {
        throw new IllegalArgumentException("Use millisecond precision and a finite cap");
    }

    for (int i = 0; i < retryIndex && upper < maximum; i++) {
        upper = upper > maximum / 2 ? maximum : upper * 2;
    }
    return Duration.ofMillis(ThreadLocalRandom.current().nextLong(upper + 1));
}
```

`retryIndex = 0` tạo cửa sổ đầu tiên từ 0 đến `base`; mỗi lần thất bại tiếp theo tăng cửa sổ gấp đôi cho tới `cap`. Caller vẫn phải áp attempt cap, kiểm tra deadline, cancellation và token bucket trước khi bắt đầu reconnect. Không giữ một thread ngủ lâu cho từng connection nếu có thể schedule retry bằng timer/executor bounded.

### Capped backoff và jitter không thay thế rate limit

Backoff phân tán retry theo thời gian. Nếu hàng triệu client đều retry trong một cửa sổ 10 giây, aggregate rate vẫn có thể quá cao. Kết hợp backoff với token bucket, semaphore, per-destination cap và fleet-wide quota.

## 12. Token bucket để giới hạn tốc độ tạo mới

Token bucket kiểm soát số thao tác được bắt đầu trong một khoảng thời gian:

- Bucket có capacity `B` token.
- Token được nạp lại với rate `R` token/giây.
- Mỗi lần bắt đầu tạo connection/handshake tiêu thụ một token.
- Nếu hết token, thao tác phải chờ, được schedule lại hoặc bị từ chối.

Bucket cho phép burst ngắn tối đa `B` nhưng giới hạn tốc độ trung bình về `R`. Chọn `B` nhỏ nếu dependency không chịu được burst; chọn `R` theo capacity đã kiểm chứng.

### Per-process và fleet-wide bucket

Token bucket trong JVM chỉ giới hạn một process. Với `N` replica, aggregate rate có thể gần `N × R`. Muốn giới hạn fleet-wide cần:

- Chia quota global thành quota per-instance theo số replica dự kiến.
- Dùng coordinator/distributed limiter nếu yêu cầu chính xác và độ trễ cho phép.
- Dùng deployment pacing và autoscaling policy để giới hạn số instance warm-up cùng lúc.
- Dùng rate limit ở proxy/gateway hoặc dependency nếu hỗ trợ.

Distributed limiter cũng là dependency và có failure mode riêng. Nếu limiter unavailable, phải chọn fail-open hay fail-closed có chủ đích, tránh tất cả instance tự bỏ limiter cùng lúc.

## 13. Semaphore giới hạn số kết nối đang tạo

Rate limit kiểm soát số lần bắt đầu theo thời gian; semaphore kiểm soát số thao tác đang chạy đồng thời. Ví dụ chỉ cho phép tối đa 4 TLS handshake/connection attempt in-flight trong một process.

```java
import java.util.concurrent.Semaphore;

final class ConnectionCreationGate {
    private final Semaphore inFlight;

    ConnectionCreationGate(int maxConcurrentCreates) {
        if (maxConcurrentCreates <= 0) {
            throw new IllegalArgumentException("limit must be positive");
        }
        this.inFlight = new Semaphore(maxConcurrentCreates);
    }

    boolean tryAcquire() {
        return inFlight.tryAcquire();
    }

    void release() {
        inFlight.release();
    }
}
```

Caller chỉ được gọi `release()` đúng một lần cho mỗi permit đã acquire, kể cả khi connect thất bại. Với asynchronous connect, giữ permit đến khi operation hoàn tất/cancel thực sự; không release chỉ vì caller timeout trong khi native/network operation vẫn chạy.

### Đặt gate ở đúng phạm vi

Nên giới hạn theo destination hoặc resource class nếu các dependency có capacity khác nhau. Một gate global có thể khiến một endpoint chậm giữ hết permit và chặn endpoint khỏe. Có thể kết hợp global cap, per-destination cap và per-tenant fairness.

## 14. Controller warm-up có thể tăng hoặc giảm tốc

Warm-up nên là một controller có feedback, không chỉ một vòng lặp cố định. Các tín hiệu để quyết định tăng/giảm:

- Connection creation success rate.
- Connect/TLS/auth latency p95/p99.
- Số connection active/idle và pool pending.
- CPU, memory, FD và executor queue.
- Error rate/429/503 từ dependency.
- Request queue và service readiness.
- Quota/rate-limit response từ broker/proxy.

Một policy đơn giản:

- Tăng batch khi success rate cao, latency ổn định và dependency còn capacity.
- Giữ nguyên khi pool đạt baseline hoặc demand thấp.
- Giảm rate khi latency/error tăng.
- Dừng tạo mới khi circuit breaker mở hoặc dependency unavailable.
- Chỉ probe lại sau cooldown và giới hạn số probe đồng thời.

Không để controller phản ứng quá nhanh với một metric nhiễu. Dùng cửa sổ quan sát, hysteresis và min/max bound để tránh dao động tạo/hủy liên tục.

## 15. Circuit breaker và reconnect cooldown

Circuit breaker có thể có ba trạng thái:

- **Closed:** cho phép request và theo dõi lỗi.
- **Open:** từ chối sớm request mới trong cooldown, không tạo thêm connection attempt.
- **Half-open:** cho một số probe giới hạn kiểm tra dependency đã phục hồi chưa.

Khi probe thành công ổn định, breaker đóng lại; nếu thất bại, mở lại và áp cooldown/backoff. Chỉ cho một số ít probe tránh mọi replica cùng chuyển sang half-open cùng lúc.

### Probe phải nhỏ và an toàn

Health check nên nhẹ, không tạo side effect, không scan dữ liệu lớn hoặc tiêu thụ capacity tương đương request nghiệp vụ. Nếu dependency có health endpoint riêng, dùng endpoint đó theo contract. Với broker/cache, một ping/auth/metadata request nhỏ thường phù hợp hơn một workload thực.

## 16. Jitter cho max lifetime và idle eviction

Nếu mọi connection được tạo cùng thời điểm và có `maxLifetime = 30 phút`, chúng có thể hết hạn gần như cùng lúc. Pool sẽ phải tạo lại một lượng lớn connection trong một khoảng ngắn.

Thêm lifetime jitter:

\[
effectiveLifetime = baseLifetime - Uniform(0, jitterWindow)
\]

Ví dụ base lifetime 30 phút và jitter window 5 phút khiến connection được refresh rải trong khoảng 25–30 phút. Công thức cụ thể phụ thuộc pool; có thể dùng random lifetime khi tạo connection hoặc eviction scheduling có jitter.

Tương tự, idle timeout và scheduled health check nên được phân tán. Tránh đặt cùng một cron second cho mọi replica. Không giảm lifetime quá ngắn đến mức gây connection churn liên tục.

## 17. Warm-up sau deploy và autoscaling

Rolling deployment có thể tạo ra hai nhóm tải cùng lúc:

- Instance cũ vẫn phục vụ traffic và giữ connection.
- Instance mới khởi động, warm-up và tạo connection mới.

Nếu `maxSurge` cao, số instance mới cùng warm-up có thể vượt capacity dependency. Cần phối hợp:

1. Giới hạn số replica mới khởi động cùng lúc.
2. Phân tán startup warm-up bằng jitter.
3. Đặt warm target nhỏ và tăng dần theo demand.
4. Chỉ mark readiness khi baseline đạt yêu cầu, không đợi full pool.
5. Drain instance cũ trước khi terminate để request đang chạy hoàn tất.
6. Tránh scale-out hàng loạt làm pool connection count vượt server limit.

Autoscaling theo CPU có thể tạo vòng phản hồi: CPU tăng do handshake storm, autoscaler tạo thêm replica, replica mới lại warm-up và làm CPU/dependency load tăng thêm. Cần phân biệt CPU do request nghiệp vụ với CPU do connection creation/TLS/auth.

## 18. Reconnect khi DNS, endpoint hoặc credential thay đổi

Khi DNS đổi, connection hiện tại vẫn gắn với peer IP cũ. Pool cần refresh endpoint bằng cách:

- Cho connection cũ tiếp tục phục vụ nếu còn healthy và policy cho phép.
- Ngừng cấp connection cũ cho request mới khi đã đánh dấu draining.
- Tạo connection mới tới endpoint mới theo rate limit.
- Đóng connection cũ sau khi lease/stream đang dùng hoàn tất.

Credential/certificate rotation cũng cần lifecycle tương tự. Không invalidate toàn bộ pool trong một thao tác nếu có thể tạo đợt reconnect quá lớn. Cập nhật secret/config trước, warm-up một phần connection mới, chuyển traffic dần rồi drain connection cũ.

### Endpoint identity và pool key

Pool key cần phản ánh những thuộc tính ảnh hưởng tính tương thích của resource: scheme/host/port, TLS policy, credential identity, proxy, protocol version, tenant/security boundary hoặc region. Không reuse connection giữa các principal/trust domain khác nhau chỉ để tiết kiệm resource.

## 19. Phân biệt reconnect với tạo client mới

Một số thư viện khuyến nghị tạo một client/channel/producer dùng chung trong suốt vòng đời service, bên trong client có thể tự quản lý connection pool và reconnect. Tạo lại toàn bộ client object sau mỗi lỗi có thể:

- Làm mất cache/session/metadata và tạo thêm handshake.
- Để client cũ chưa đóng nhưng client mới đã tạo.
- Tạo nhiều event loop, executor hoặc timer thread.
- Làm leak FD/native memory.
- Tạo reconnect storm ở nhiều instance.

Ưu tiên API reconnect/recovery chính thức của thư viện. Chỉ recreate client khi contract yêu cầu hoặc state không thể phục hồi; khi recreate, đóng instance cũ và rate-limit creation.

## 20. Resource creation budget và capacity planning

Một mô hình budget đơn giản:

\[
R_{fleet} = N_{instances} \times R_{instance}
\]

Trong đó `R_instance` là tổng số resource creation/giây của một instance. Khi cần tách traffic bình thường khỏi warm-up/reconnect, tính riêng `R_warmup+reconnect,fleet = N_instances × R_warmup+reconnect,instance`. Nếu dependency chỉ chịu được `R_dependency`, cần:

\[
R_{warmup+reconnect,fleet} \leq R_{dependency} - R_{business}
\]

Trong đó `R_business` là tốc độ tạo resource cần dành cho traffic bình thường. Ví dụ dependency chịu 100 TLS handshake/giây, traffic bình thường đã dùng 60 handshake/giây cho connection churn, còn tối đa 40 handshake/giây cho warm-up/reconnect. Nếu có 20 instance, quota 2 handshake/giây/instance đã dùng hết 40/giây; cần giảm quota hoặc dùng fleet coordinator nếu số instance tăng.

### Giới hạn đồng thời theo latency

Nếu rate tạo mới là `R` và thời gian tạo trung bình là `L`, số operation in-flight gần đúng theo Little's Law:

\[
C \approx R \times L
\]

Nếu 5 connection/giây và mỗi connect+TLS mất 2 giây, có thể có khoảng 10 operation đang in-flight trung bình. Khi latency tăng lên 10 giây, cùng rate có thể tạo 50 operation in-flight. Vì vậy cần cả rate cap lẫn concurrency cap.

## 21. Backpressure và hàng đợi warm-up

Nếu warm-up demand lớn hơn tốc độ dependency xử lý, không đưa toàn bộ task vào unbounded executor queue. Queue lớn giữ task, future, context và có thể giữ resource tạm; khi dependency hồi phục, queue xả burst.

Sử dụng:

- Bounded queue với capacity rõ.
- Admission control trước khi enqueue.
- Bỏ qua hoặc hoãn warm-up không bắt buộc khi queue đầy.
- Per-destination queue hoặc scheduler.
- Deadline cho task warm-up; bỏ task đã hết hạn.
- Coalesce nhiều yêu cầu tạo cùng một resource để tránh duplicate connection.

Warm-up là công việc nền có thể trì hoãn; không để nó chiếm toàn bộ executor dùng cho request production. Dùng executor/bulkhead riêng với thread/queue giới hạn.

## 22. Shutdown và drain pool

Shutdown đúng trình tự giúp tránh reconnect và resource leak:

1. Đánh dấu instance unready để ngừng nhận request mới.
2. Ngừng warm-up và ngừng tạo resource mới.
3. Ngừng nhận lease mới từ pool.
4. Cho operation đang chạy hoàn tất trong grace period.
5. Cancel operation còn lại theo policy và xác nhận không còn consumer.
6. Đóng connection/channel/client theo thứ tự dependency.
7. Dừng scheduler, executor và timer do service sở hữu.
8. Ghi nhận resource còn mở hoặc cleanup failure trước khi process exit.

Không đóng client/pool trước khi request đang dùng nó hoàn tất. Với shared client, chỉ một lifecycle owner được phép close. Shutdown hook không thay thế graceful lifecycle của framework/orchestrator; cần xử lý SIGTERM và grace period.

## 23. Metrics cho warm-up và reconnect

Theo dõi theo resource type, destination và instance:

| Metric | Ý nghĩa |
|---|---|
| Pool total/active/idle | Số resource hiện có và đang được dùng |
| Warm target/readiness | Mức warm-up và khả năng nhận traffic |
| Resource creation rate | Số connection/client resource tạo mới mỗi giây |
| In-flight creation | Số connect/handshake/auth đang chạy |
| Creation success/failure | Tỷ lệ tạo resource thành công |
| Connect/TLS/auth duration | Độ trễ từng pha tạo resource |
| Reconnect attempts | Số lần reconnect theo destination/reason |
| Backoff delay | Phân bố thời gian chờ retry |
| Rate-limit wait/rejection | Số task bị delay hoặc từ chối bởi gate |
| Pool acquire wait/pending | Nhu cầu mượn resource chưa được đáp ứng |
| Eviction/close reason | Resource bị đóng do idle, lifetime, stale hoặc lỗi |
| Open FD/RSS/native memory | Tác động tài nguyên hệ điều hành/JVM |
| Dependency 429/503/error rate | Capacity và tình trạng phía đích |
| Warm-up duration/readiness delay | Thời gian startup trước khi phục vụ |

Không gắn metric label có cardinality vô hạn như connection ID hoặc full URL. Dùng destination/service class và reason đã chuẩn hóa.

### Cảnh báo nên có

- Connection creation rate vượt fleet budget.
- In-flight handshake cao cùng p95/p99 tăng.
- Reconnect failure liên tiếp hoặc retry count tăng.
- Pool idle thấp, pending borrow cao và acquire timeout tăng.
- Warm-up kéo dài khiến replica chưa ready.
- FD/RSS tăng nhưng pool total không giảm.
- Nhiều instance cùng mở circuit hoặc reconnect tại cùng thời điểm.
- Dependency trả 429/503 trong lúc warm-up.

## 24. Quy trình điều tra reconnect storm

1. Xác định thời điểm bắt đầu và sự kiện kích hoạt: deploy, failover, DNS, certificate, network hay pool lifetime.
2. Đo số instance đồng thời reconnect và aggregate creation rate.
3. Tách DNS, TCP connect, TLS, authentication và protocol handshake duration.
4. Kiểm tra pool total/idle/active/pending và số operation in-flight.
5. Kiểm tra retry policy: backoff, jitter, attempt cap và circuit breaker.
6. Kiểm tra rate limit per-instance có nhân theo replica count không.
7. Kiểm tra maxLifetime/idle eviction có đồng bộ theo thời điểm tạo pool không.
8. Xem CPU, heap, RSS, FD, ephemeral port và executor queue.
9. Giảm warm-up target/rate, áp global/per-destination cap và cooldown.
10. Phục hồi theo batch nhỏ, theo dõi dependency health và tăng dần khi ổn định.
11. Sau sự cố, chỉnh deployment pacing, jitter, quota và pool lifecycle để tránh tái diễn.

Không restart đồng loạt toàn bộ instance để chữa reconnect storm nếu chưa có kế hoạch pacing; restart có thể làm mất các connection còn healthy và tạo thêm đợt reconnect mới.

## 25. Ví dụ tổng hợp: warm-up HTTP pool sau rollout

Một service có 40 replica gọi một API nội bộ qua HTTPS. Mỗi replica cần tối đa 25 connection nhưng traffic ban đầu chỉ cần khoảng 4 connection. Nếu mọi replica eager-open 25 connection ngay khi start, có thể tạo 1.000 TCP/TLS handshakes trong một khoảng ngắn.

Thiết kế có kiểm soát:

1. Tạo một `HttpClient` dùng chung theo lifecycle service; không tạo client mới cho mỗi request.
2. Bắt đầu với warm target 2–4 connection hoặc mức phù hợp với protocol/pool implementation.
3. Thêm random startup delay để phân tán 40 replica.
4. Giới hạn connection creation đồng thời và rate per destination.
5. Chỉ tăng pool theo demand, idle ratio và acquire wait; không warm đến max size vô điều kiện.
6. Nếu API trả 503 hoặc connect timeout, dùng capped exponential backoff + full jitter.
7. Mở circuit breaker khi dependency unavailable và chỉ cho một số probe half-open.
8. Readiness dựa trên client/pool baseline và health check nhẹ; không đợi mọi connection tối đa.
9. Khi DNS/certificate rotation, drain connection cũ theo batch và tạo mới có giới hạn.
10. Theo dõi fleet creation rate, TLS duration, pool wait, FD, RSS và downstream error rate.

Nếu dependency có ngân sách 30 handshake/giây cho warm-up, không thể chỉ đặt 1 handshake/giây trên mỗi replica vì 40 replica vẫn có thể tạo 40/giây. Cần chia quota nhỏ hơn, giới hạn số replica warm-up đồng thời hoặc một fleet-wide coordinator. Khi dependency ổn định, tăng dần rate theo feedback thay vì mở hết capacity ngay lập tức.

## 26. Checklist review

Khi review warm-up và reconnect policy, hãy kiểm tra:

1. Resource nào thực sự cần pool; client/channel nào nên dùng chung theo lifecycle?
2. Warm-up làm gì: object init, connection, TLS/auth, metadata hay traffic?
3. Có warm target/min idle riêng với max pool size không?
4. Có giới hạn đồng thời `maxConnecting`/semaphore không?
5. Có giới hạn tốc độ tạo mới bằng token bucket/rate limiter không?
6. Rate limit là per-process hay fleet-wide; có tính replica/autoscaling không?
7. Startup delay, batch size và jitter có phân tán warm-up không?
8. Reconnect dùng exponential backoff, full jitter, cooldown và attempt cap không?
9. Circuit breaker có giới hạn half-open probe không?
10. Pool max lifetime/idle eviction/health check có jitter để tránh đồng loạt không?
11. Readiness có phản ánh baseline thực sự cần thiết mà không đợi full pool không?
12. DNS/credential/certificate rotation có drain và refresh theo batch không?
13. Có bounded queue, deadline và backpressure cho warm-up task không?
14. Shutdown có ngừng borrow/create, drain borrower và close đúng owner không?
15. Có metric aggregate creation rate, in-flight, failure, pool wait, FD/RSS và dependency health không?

## 27. Những điểm cần ghi nhớ

- Warm-up chuẩn bị resource trước traffic nhưng cũng tạo DNS, TCP, TLS, authentication và memory load.
- Warm-up target/min-idle khác max pool size; không cần mở full pool ngay khi startup.
- Readiness nên chờ baseline cần thiết, còn liveness không nên restart process chỉ vì dependency tạm thời unavailable.
- Reconnect storm xảy ra khi nhiều client tạo lại connection cùng lúc sau outage, deploy, DNS hoặc credential rotation.
- Exponential backoff + full jitter phân tán retry theo thời gian; attempt cap ngăn vòng lặp vô hạn.
- Token bucket giới hạn tốc độ tạo mới; semaphore giới hạn số thao tác đang in-flight. Cần cả hai.
- Per-process rate limit nhân theo số replica; dependency có capacity fleet-wide cần quota toàn fleet hoặc pacing theo deployment.
- Jitter cho startup, max lifetime, idle eviction và health check giúp tránh các sự kiện đồng bộ.
- Circuit breaker/cooldown và half-open probe nhỏ giúp dependency có thời gian phục hồi.
- Bounded queue, admission control và backpressure ngăn warm-up task tích tụ trong heap.
- Tái sử dụng client theo lifecycle thư viện; không recreate toàn bộ client khi một connection riêng lẻ lỗi.
- Drain connection cũ theo batch khi DNS/certificate/credential thay đổi; không đóng toàn bộ pool đang phục vụ request.
- Theo dõi creation rate, in-flight handshake, retry, pool wait, FD/RSS và downstream health để phát hiện sớm.

Warm-up và reconnect cần được vận hành như một workload có ngân sách riêng. Khi phân tán thời điểm, giới hạn concurrency lẫn tốc độ tạo mới, dùng backoff có jitter và chỉ tăng capacity theo tín hiệu sức khỏe, ứng dụng có thể khởi động nhanh hơn mà không đẩy dependency vào một đợt quá tải mới.
