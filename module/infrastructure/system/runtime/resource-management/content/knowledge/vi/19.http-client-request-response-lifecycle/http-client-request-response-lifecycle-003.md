# Ngân sách kết nối tổng, theo host và theo đích downstream

## Vì sao HTTP client cần ngân sách kết nối?

Một service thường gọi nhiều downstream: payment, catalog, profile, identity, object storage hoặc các API nội bộ. Mỗi connection đang mở tiêu thụ file descriptor, socket state và kernel memory; HTTPS còn có TLS state và buffer; client pool giữ thêm metadata và có thể giữ connection idle để tái sử dụng. Request đang chạy cũng giữ body buffer, response stream, request context và thời gian worker.

Nếu mỗi HTTP client tự đặt giới hạn riêng mà không có ngân sách tổng, tổng số socket của process có thể vượt giới hạn file descriptor hoặc tài nguyên container. Ngược lại, chỉ đặt một giới hạn tổng có thể để một downstream chiếm hết connection, khiến các dependency quan trọng khác không còn capacity.

Ngân sách cần được đặt ở nhiều phạm vi:

- **Global/process**: tổng connection outbound mà process được phép mở, có chừa chỗ cho inbound socket, file, database và hoạt động quản trị.
- **Per host/route**: giới hạn connection tới một origin cụ thể, thường được connection pool hỗ trợ.
- **Per logical downstream**: giới hạn tổng tải tới một dịch vụ, kể cả khi dịch vụ có nhiều hostname, alias hoặc client pool.
- **Per tenant/operation**: phân chia concurrency để một tenant hoặc loại request không chiếm hết capacity.

Ngoài physical connection, phải giới hạn cả số request/stream đang in-flight. HTTP/2 có thể multiplex nhiều request trên một TCP connection; vì vậy số connection không đại diện cho số request đồng thời.

## 1. Phân biệt connection, route, downstream và request

| Khái niệm | Định nghĩa | Ví dụ |
|---|---|---|
| Physical connection | Socket TCP/TLS đang mở | Một TLS connection tới `api.example.com:443` |
| Origin/route | Đích mạng của connection theo scheme, hostname, port và routing/proxy context | `https://api.example.com:443` |
| Logical downstream | Dịch vụ nghiệp vụ mà ứng dụng gọi | `PAYMENTS` có thể có nhiều hostname |
| In-flight request | Request đang được xử lý, chưa hoàn tất body/cancel | Một lệnh tạo payment đang chờ response |
| HTTP/2 stream | Một luồng request/response multiplex trên connection HTTP/2 | Nhiều stream dùng chung một TCP connection |
| Pool idle connection | Connection đã mở nhưng hiện chưa được borrower sử dụng | Connection chờ request tiếp theo |
| Pending acquire | Request đang chờ pool cấp connection | Pool đã hết slot hoặc toàn bộ connection đang leased |

Các khái niệm này cần metric và giới hạn riêng. Pool max-per-route giới hạn physical connection của route; semaphore/bulkhead có thể giới hạn request in-flight tới logical downstream; rate limiter giới hạn số request trong một đơn vị thời gian.

### 1.1. Xác định route key ổn định

Route key thường dựa trên scheme, hostname, port và cấu hình proxy/TLS có ảnh hưởng đến việc tái sử dụng connection. Chuẩn hóa hostname (lowercase, IDN theo quy tắc client), dùng port mặc định rõ ràng và không dùng URL path làm route key.

Không lấy IP đã resolve làm key duy nhất cho quota nghiệp vụ. Một hostname có thể resolve ra nhiều IP do load balancing; ngược lại, nhiều hostname có thể trỏ tới cùng một downstream. Giới hạn theo hostname đơn thuần có thể bị vượt nếu service được gọi qua nhiều alias. Vì vậy, nên có cả route cap và logical-downstream cap.

Không dùng host do caller tự do truyền vào để tạo một semaphore/pool mới cho mỗi giá trị. Registry route/downstream nên lấy từ cấu hình tin cậy hoặc service discovery đã được kiểm soát; nếu không, map/pool có thể tăng vô hạn theo hostname tùy ý.

## 2. Ngân sách global cho process

### 2.1. Tính từ giới hạn file descriptor

Trên Linux, mỗi TCP socket thường tiêu thụ một file descriptor trong process. Process còn cần FD cho:

- HTTP inbound listener và accepted client sockets.
- Database connections.
- File input/output và file tạm.
- Log, pipe, event loop, DNS hoặc các thư viện khác.
- Metrics, tracing, health check và kết nối quản trị.

Không được dành toàn bộ `RLIMIT_NOFILE` cho outbound HTTP. Có thể bắt đầu từ ngân sách:

\[
C_{outbound}=F_{soft}-F_{inbound}-F_{database}-F_{files}-F_{internal}-F_{reserve}
\]

Trong đó `F_soft` là giới hạn FD mềm của process; các thành phần còn lại là ngân sách dành cho nhóm tài nguyên tương ứng. Đây là mô hình lập ngân sách, không phải công thức kernel bảo đảm mỗi socket luôn chiếm đúng một đơn vị trong mọi nền tảng.

Ví dụ, nếu process có soft limit 1.024 FD và dự trù:

| Nhóm | Ngân sách FD |
|---|---:|
| Inbound sockets | 180 |
| Database connections | 80 |
| File, temp và log đang mở | 100 |
| Metrics, tracing, DNS và nội bộ | 64 |
| Safety reserve | 100 |
| Còn lại cho outbound HTTP | 500 |

500 là trần sơ bộ của outbound socket trong ví dụ, không phải mục tiêu cần sử dụng hết. Hãy giữ headroom vì workload, file descriptor và sidecar có thể thay đổi theo thời điểm.

### 2.2. Giới hạn theo memory và container

Connection còn tiêu thụ kernel memory cho socket buffers và trạng thái TCP. Với TLS, HTTP client còn giữ state, header, buffer và object quản lý connection. Một số memory nằm ngoài Java heap; chỉ nhìn heap usage không đủ để đánh giá.

Có thể lập ngân sách gần đúng:

\[
M_{connections}\approx C_{open}\times M_{perConnection}
\]

`M_perConnection` phụ thuộc OS, socket buffer autotuning, TLS, client implementation và workload. Không lấy một hằng số chung làm số đo chính xác; hãy benchmark và quan sát RSS, native memory, direct buffer, socket metrics và container memory.

Giới hạn global outbound nên là giá trị nhỏ nhất phù hợp giữa FD budget, memory budget, network capacity và khả năng xử lý của các downstream. Nếu container có PID, memory hoặc ephemeral-port limits, cũng phải đưa các giới hạn đó vào capacity review.

### 2.3. Không dùng một con số cho mọi replica

Nếu mỗi replica cho phép 500 outbound connections và deployment chạy 20 replica, downstream có thể nhận tới 10.000 connection ở cấp cluster, chưa tính các client khác. Vì vậy, cần quy đổi:

\[
C_{cluster}=C_{perReplica}\times N_{replicas}+C_{otherCallers}
\]

Khi autoscaling tăng replica, tổng connection có thể tăng đột ngột dù cấu hình từng process không đổi. Giới hạn phía downstream phải được kiểm tra với số replica tối đa, rollout surge và các caller khác.

### 2.4. Ephemeral port, NAT và connection churn

Mỗi TCP connection outbound còn sử dụng một local ephemeral port trong tuple kết nối. Dải port khả dụng, số địa chỉ source, đích remote và trạng thái TCP sau khi đóng ảnh hưởng khả năng tạo connection mới. Khi ứng dụng tạo rồi đóng connection liên tục thay vì tái sử dụng pool, các tuple có thể tồn tại trong trạng thái như `TIME_WAIT`; NAT hoặc conntrack cũng phải giữ state cho flow.

Vì vậy, một process có thể gặp lỗi tạo kết nối hoặc cạn port/conntrack dù FD count chưa chạm giới hạn. Dấu hiệu thường đi cùng connection create/close rate cao, nhiều kết nối ngắn, retry hoặc không reuse keep-alive.

Thực hành:

- Tái sử dụng HTTP client và connection pool theo lifecycle.
- Đặt max connection và request concurrency hữu hạn.
- Tránh tạo client/socket cho từng request.
- Theo dõi connection churn, `TIME_WAIT`, ephemeral port range và NAT/conntrack capacity ở cấp node.
- Chỉ điều chỉnh OS port range hoặc NAT capacity sau khi đo và xác định giới hạn thực tế; không dùng thay đổi đó để che connection leak hoặc retry storm.

Không có một công thức `max connections` chỉ từ ephemeral port range áp dụng cho mọi môi trường: tuple có thể khác theo remote endpoint/source address, và NAT có giới hạn riêng. Đưa các giới hạn node/network vào capacity test cùng FD và memory budget.

## 3. Giới hạn theo host/route

Connection pool thường có hai giới hạn vật lý:

- **Max total**: số connection tối đa mà pool quản lý trên tất cả route.
- **Max per route**: số connection tối đa cho một route/origin.

Ví dụ một pool có max total 300 và max per route 60. Một route không thể chiếm hơn 60 connection; tổng tất cả route cũng không vượt 300. Nếu chỉ cấu hình max total, một downstream nóng có thể chiếm phần lớn pool. Nếu chỉ cấu hình max per route mà không có max total, số route tăng có thể làm tổng connection tăng không kiểm soát.

Một số HTTP client cung cấp cấu hình pool rõ ràng; tên option và semantics phụ thuộc thư viện. Hãy kiểm tra liệu giới hạn áp dụng cho connection mở, connection leased hay request đồng thời. Một giới hạn pool physical không nhất thiết giới hạn số stream HTTP/2.

### 3.1. Pool acquire timeout và pending queue

Khi route đã đạt max connection, request mới có thể chờ một connection được trả về pool. Thời gian chờ này cần giới hạn bằng connection-request/acquire timeout.

Pending acquire cũng là tài nguyên: mỗi waiter giữ request context, future, callback và có thể giữ payload. Không để hàng đợi chờ pool vô hạn. Nếu pool không có bounded pending queue, giới hạn số request được phép vào trước bằng admission control/bulkhead.

Khi acquire timeout:

1. Không gửi request xuống downstream.
2. Ghi metric theo route và logical downstream.
3. Trả lỗi overload hoặc retry theo budget/backoff nếu operation an toàn.
4. Không giữ permit hoặc buffer đã reserve nếu request không còn chờ.

## 4. Giới hạn theo logical downstream

Một dịch vụ có thể được truy cập qua nhiều route:

- `payments.internal` và `payments.service.local`.
- Nhiều region/zone endpoint.
- Hostname trực tiếp và hostname qua proxy.
- Nhiều client instance hoặc pool trong cùng process.

Nếu mỗi route có cap 40, bốn route cùng trỏ tới payment service có thể tạo 160 connection. Nếu payment chỉ chịu được 80 connection từ một process hoặc một deployment, cần logical-downstream cap 80 để gom các route lại.

Ngân sách downstream nên được định nghĩa theo service identity ổn định, không phụ thuộc hostname do caller truyền. Mỗi route vẫn có cap riêng để tránh một endpoint bị quá tải; logical cap bảo vệ tổng dịch vụ.

### 4.1. Nhiều HTTP client trong một process

Hai thư viện hoặc hai `HttpClient` riêng có thể quản lý pool riêng. Khi đó, max total của từng pool không phải global max của process. Ví dụ pool A max 100 và pool B max 100 có thể cùng mở 200 connection.

Hãy:

- Tái sử dụng một client/pool cho cùng cấu hình TLS/proxy/transport khi phù hợp.
- Ghi nhận tổng connection qua tất cả pool.
- Dùng budget coordinator chung nếu nhiều client gọi cùng downstream.
- Tránh tạo client/pool mới theo request.
- Đóng client/pool theo lifecycle của component khi API yêu cầu.

## 5. Physical connection budget và request concurrency budget

### 5.1. HTTP/1.1

Trong các HTTP client phổ biến, một connection HTTP/1.1 thường phục vụ một request đang hoạt động tại một thời điểm; connection được trả về pool sau khi response body được tiêu thụ hoặc đóng. HTTP pipelining ít được dùng và không nên giả định client hỗ trợ multiplex nhiều request trên cùng connection.

Vì vậy, với HTTP/1.1, số connection leased thường gần với số request đồng thời đang dùng transport tới route, nhưng vẫn phải kiểm tra semantics cụ thể của client.

### 5.2. HTTP/2

HTTP/2 multiplex nhiều stream trên một TCP connection. Một connection có thể mang nhiều request/response đồng thời; giới hạn stream phụ thuộc `SETTINGS_MAX_CONCURRENT_STREAMS` của peer, client policy và tài nguyên hai bên.

Do đó:

- Max physical connections không bằng max in-flight requests.
- Một route chỉ có vài connection vẫn có thể tạo hàng trăm stream/request.
- Nếu downstream chỉ chịu 50 request đồng thời, cần stream/request concurrency cap 50 dù chỉ có 2 TCP connections.
- Đóng một connection HTTP/2 có thể ảnh hưởng nhiều stream đang dùng connection đó; cancellation nên nhắm request/stream cụ thể khi client hỗ trợ.

### 5.3. Ba loại ngân sách riêng

| Budget | Đơn vị | Bảo vệ |
|---|---|---|
| Connection budget | Physical sockets/connections | FD, socket memory, TLS state và giới hạn connection của downstream |
| In-flight budget | Request/stream đang chạy | CPU, worker, response buffer và khả năng xử lý downstream |
| Rate budget | Request mỗi giây/phút | Throughput, quota API và giới hạn tốc độ downstream |

Một hệ thống cần cả ba. Connection cap không ngăn HTTP/2 mở quá nhiều stream; in-flight cap không ngăn pool giữ nhiều idle socket; rate limit không ngăn một request rất lâu giữ connection.

## 6. Tính ngân sách per-host và global

### 6.1. Các ràng buộc

Giả sử có `n` downstream. Gọi `C_i` là số connection tối đa dành cho downstream `i`, `C_global` là max outbound connections của process. Phải thỏa:

\[
0\le C_i\le C_{i,max}
\]

\[
\sum_{i=1}^{n}C_i\le C_{global}
\]

Trong đó `C_i,max` còn bị giới hạn bởi quota của downstream, số route, pool implementation và capacity cluster. Nếu nhiều route thuộc cùng downstream, tổng cap của các route đó không được vượt logical downstream cap.

### 6.2. Ví dụ phân bổ

Giả sử global outbound budget là 300 connection. Một cấu hình có thể phân bổ:

| Downstream | Per-host cap | Logical downstream cap | Ghi chú |
|---|---:|---:|---|
| Payments | 40 | 60 | Giao dịch quan trọng, nhiều route/region |
| Catalog | 80 | 100 | Đọc nhiều, có thể cache |
| Profile | 50 | 60 | Request ngắn |
| Identity | 30 | 40 | Dành capacity cho xác thực |
| Telemetry | 20 | 20 | Best-effort, có thể drop/buffer giới hạn |
| Tổng các logical cap | — | 280 | Còn 20 connection headroom trong global budget |

Per-host cap phải nhỏ hơn hoặc bằng logical cap của downstream. Ví dụ Payments có logical cap 60 nhưng hai route mỗi route cap 40; tổng route cap lý thuyết 80 vẫn bị coordinator giới hạn ở 60.

Các số liệu chỉ minh họa. Cần lấy dữ liệu thực về request rate, latency, connection reuse, HTTP version, downstream quota và FD/memory budget để phân bổ.

### 6.3. Dành capacity cho dependency quan trọng

Nếu telemetry hoặc một batch export chiếm hết global permits, payment/identity có thể không gọi được dù downstream còn khỏe. Có thể dành quota riêng hoặc dùng weighted/fair admission:

- Reserved minimum cho critical downstream.
- Max riêng để một dependency không vượt quota.
- Shared headroom để tận dụng capacity khi dependency khác ít tải.
- Priority class hoặc weighted fair queue cho request quan trọng.
- Bulkhead riêng cho best-effort/background workload.

Không reserve quá nhiều capacity cho từng downstream đến mức tổng reservation vượt global budget. Cần xác định quy tắc mượn phần capacity nhàn rỗi và thu hồi khi tải critical tăng.

## 7. Ví dụ admission control theo global và downstream

Connection pool chịu trách nhiệm giới hạn physical connections. Một coordinator ở tầng ứng dụng có thể giới hạn số request in-flight trên toàn process và theo logical downstream. Ví dụ sau dùng một lock/condition để kiểm tra hai quota nguyên tử, tránh giữ permit global trong lúc chờ quota route hoặc ngược lại.

```java
import java.time.Duration;
import java.util.EnumMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

enum Downstream {
    PAYMENTS, CATALOG, PROFILE, IDENTITY, TELEMETRY
}

final class RequestBudget {
    private final ReentrantLock lock = new ReentrantLock(true);
    private final Condition capacityChanged = lock.newCondition();
    private final int globalLimit;
    private final Map<Downstream, Integer> limits = new EnumMap<>(Downstream.class);
    private final Map<Downstream, Integer> inUse = new EnumMap<>(Downstream.class);
    private int globalInUse;

    RequestBudget(int globalLimit, Map<Downstream, Integer> perDownstream) {
        if (globalLimit <= 0) {
            throw new IllegalArgumentException("globalLimit must be positive");
        }
        this.globalLimit = globalLimit;
        for (Downstream target : Downstream.values()) {
            Integer limit = perDownstream.get(target);
            if (limit == null || limit <= 0) {
                throw new IllegalArgumentException("Missing/invalid limit for " + target);
            }
            limits.put(target, limit);
            inUse.put(target, 0);
        }
    }

    Lease acquire(Downstream target, Duration wait)
            throws InterruptedException, TimeoutException {
        long remaining = wait.toNanos();
        if (remaining < 0) {
            throw new IllegalArgumentException("wait must not be negative");
        }

        lock.lockInterruptibly();
        try {
            Integer targetLimit = limits.get(target);
            if (targetLimit == null) {
                throw new IllegalArgumentException("Unknown downstream: " + target);
            }

            while (globalInUse >= globalLimit
                    || inUse.get(target) >= targetLimit) {
                if (remaining <= 0) {
                    throw new TimeoutException("Downstream capacity exhausted: " + target);
                }
                remaining = capacityChanged.awaitNanos(remaining);
            }

            globalInUse++;
            inUse.put(target, inUse.get(target) + 1);
            return new Lease(this, target);
        } finally {
            lock.unlock();
        }
    }

    private void release(Downstream target) {
        lock.lock();
        try {
            int current = inUse.get(target);
            if (current <= 0 || globalInUse <= 0) {
                throw new IllegalStateException("Request budget released too many times");
            }
            inUse.put(target, current - 1);
            globalInUse--;
            capacityChanged.signalAll();
        } finally {
            lock.unlock();
        }
    }

    static final class Lease implements AutoCloseable {
        private final RequestBudget owner;
        private final Downstream target;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(RequestBudget owner, Downstream target) {
            this.owner = owner;
            this.target = target;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                owner.release(target);
            }
        }
    }
}
```

Sử dụng lease quanh toàn bộ thời gian request đang chiếm downstream capacity:

```java
try (RequestBudget.Lease ignored = budget.acquire(
        Downstream.PAYMENTS, Duration.ofMillis(250))) {
    HttpResponse<String> response = httpClient.send(
            request, HttpResponse.BodyHandlers.ofString());
    return response.body();
}
```

Với streaming response body, giữ lease cho đến khi body được tiêu thụ hoặc đóng, không release ngay sau khi nhận response headers. Nếu task bị cancel, lease chỉ được release khi thao tác và cleanup đã kết thúc theo contract của client.

Đây là request concurrency budget, không phải physical connection pool. Nếu dùng HTTP/2, một request lease có thể tương ứng với một stream trên connection dùng chung. Nếu cần giới hạn physical sockets, vẫn phải cấu hình pool/transport riêng. Trong code production, nên kiểm tra overflow khi chuyển `Duration` dài sang nanoseconds và bổ sung metric wait/rejection.

## 8. Pool lifecycle và connection reuse

### 8.1. Tái sử dụng client và pool

Tạo HTTP client/pool theo lifecycle của service hoặc component, không tạo mới cho mỗi request. Reuse connection giảm TCP/TLS handshake, FD churn và latency.

Pool cần chính sách:

- Max total và max per route.
- Connection acquisition timeout.
- Idle eviction và max lifetime.
- Validation/keepalive phù hợp với proxy/server.
- Giới hạn pending acquire.
- Đóng pool/client khi owner shutdown nếu API yêu cầu.

Không giữ response body chưa đọc hoặc chưa đóng; trong một số client, connection chỉ được trả về pool sau khi body stream kết thúc/đóng. Một response body bị bỏ quên có thể làm pool leased connection tăng và các request khác chờ acquire timeout.

### 8.2. Idle connection cũng tiêu thụ tài nguyên

Connection idle không có request đang chạy nhưng vẫn có thể giữ FD, kernel socket memory, TLS/session state và pool metadata. Vì vậy, max total nên tính cả leased và available/open connections theo semantics của pool.

Nếu pool chỉ báo leased count, không dùng nó thay cho open connection count. Theo dõi:

- Leased/active connections.
- Available/idle connections.
- Pending acquisition.
- Max total và max per route.
- Connection creation/close rate.
- Connection age và idle age.

### 8.3. JDK HttpClient và giới hạn pool

`java.net.http.HttpClient` quản lý connection reuse nội bộ, nhưng API chuẩn không cung cấp một cấu hình public tổng quát tương đương `maxTotalConnections` và `maxConnectionsPerRoute`. Không dựa vào property nội bộ không được hỗ trợ như một hợp đồng ổn định.

Nếu cần giới hạn request concurrency, dùng admission/bulkhead ở tầng ứng dụng. Nếu cần kiểm soát chính xác physical connection count, chọn HTTP client/connection manager có API pool rõ ràng hoặc kiểm soát ở tầng egress/proxy; kiểm thử hành vi theo JDK đang chạy.

## 9. HTTP/2, multiplexing và stream budget

Với HTTP/2, một route có thể dùng một hoặc vài TCP connections, nhưng mỗi connection có nhiều stream. Số stream khả dụng có thể thay đổi theo SETTINGS từ peer và client implementation.

Nên đặt hai giới hạn độc lập:

1. Max physical connection tới route/downstream.
2. Max in-flight request/stream tới logical downstream.

Nếu peer giảm `MAX_CONCURRENT_STREAMS`, client có thể xếp request chờ stream slot dù physical connection vẫn còn. Nếu peer cho phép nhiều stream, downstream vẫn có thể quá tải CPU/DB. In-flight cap của ứng dụng bảo vệ mức concurrency nghiệp vụ.

Khi cancel một request HTTP/2, client nên reset/cancel stream theo API. Đóng toàn connection có thể làm gián đoạn nhiều stream khác; không dùng close connection như cơ chế hủy một request riêng nếu transport hỗ trợ cancel stream.

## 10. Fairness, bulkhead và tenant quota

Một downstream có thể được nhiều nhóm nghiệp vụ sử dụng. Nếu mọi request cùng dùng một semaphore, batch job có thể chiếm hết permit trước khi request tương tác đến.

Các cách phân chia:

- Bulkhead riêng cho interactive, batch và background.
- Per-tenant in-flight cap.
- Weighted fair queue hoặc scheduler theo priority.
- Reserved capacity cho authentication/payment/critical path.
- Rate limit riêng cho từng tenant và downstream.
- Admission reject sớm cho best-effort khi capacity thấp.

Fairness cần cân bằng giữa utilization và latency. Strict FIFO có thể gây head-of-line blocking nếu request đầu hàng đợi cần downstream đang nghẽn; priority không giới hạn có thể làm starvation cho lớp thấp. Chọn policy theo SLO và kiểm thử tải hỗn hợp.

## 11. Retry và connection budget

Retry là request attempt mới và tiêu thụ capacity mới. Nếu giữ permit trong lúc backoff, hệ thống lãng phí concurrency; nếu release rồi retry vô hạn, có thể tạo retry storm. Thông thường:

1. Request có deadline và retry budget hữu hạn.
2. Mỗi attempt acquire capacity trước khi gọi downstream.
3. Release connection/request lease sau khi attempt kết thúc và body được đóng.
4. Backoff với jitter bên ngoài connection lease.
5. Trước attempt tiếp theo, kiểm tra deadline còn đủ và circuit breaker cho phép.
6. Chỉ retry operation an toàn hoặc có idempotency key.

Nếu transport tự retry, cần tính cả retry nội bộ vào tải downstream và metric. Tránh cấu hình retry ở nhiều tầng cùng lúc mà không có budget chung.

## 12. Quan sát và chẩn đoán ngân sách kết nối

### 12.1. Metric global

- Tổng outbound open connections qua tất cả client/pool.
- Tổng leased, idle và pending connections.
- FD count và FD limit/headroom.
- Socket memory/RSS/native memory nếu quan sát được.
- Connection create/close rate.
- Pool acquire latency và timeout.
- Request in-flight và rejection.

### 12.2. Metric theo route và downstream

| Metric | Câu hỏi |
|---|---|
| Open/leased/idle per route | Route nào đang giữ connection? |
| Pending acquire per route | Route nào thường xuyên hết slot? |
| In-flight requests per downstream | Dịch vụ nào đang nhận nhiều request đồng thời? |
| Stream count per HTTP/2 connection | Có nhiều stream trên ít connection không? |
| Acquire wait p95/p99 | Request chờ pool bao lâu? |
| Rejection/timeout by downstream | Bulkhead nào đang chạm giới hạn? |
| Connection age/idle age | Có stale hoặc idle connection quá lâu không? |
| Retry attempts per operation | Retry có khuếch đại tải không? |
| Downstream latency/error rate | Capacity có phù hợp khả năng xử lý phía server không? |

Gắn metric với logical downstream ID ổn định; không tạo label metric bằng URL đầy đủ hoặc hostname tùy ý vì cardinality có thể tăng vô hạn. Có thể log route chi tiết có sampling, nhưng metric nên dùng danh mục hữu hạn.

### 12.3. Dấu hiệu cấu hình sai

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| FD tăng đều theo thời gian | Connection/client không được đóng hoặc tạo pool mới liên tục | Pool registry, response body, FD owner |
| Pending acquire tăng, downstream latency thấp | Pool per-route quá nhỏ hoặc connection bị giữ | Leased/idle, body close, route cap |
| Một downstream chiếm gần hết global | Thiếu logical cap/fairness | Per-target budget và reserved capacity |
| HTTP/2 ít socket nhưng request latency tăng | Stream concurrency hoặc server capacity cạn | In-flight streams, peer max streams, server metrics |
| Pool idle lớn và FD cao | Max total/minimum idle quá lớn | Idle eviction, max lifetime, reuse pattern |
| Retry tăng cùng timeout | Retry storm hoặc deadline không truyền | Retry budget, backoff, idempotency |
| Acquire timeout nhưng FD còn nhiều | Per-route cap hoặc pool-specific limit chạm trước global | Route stats và client pool config |

## 13. Kiểm thử capacity và rollout

Trước khi chốt ngân sách:

1. Liệt kê mọi HTTP client/pool trong process và route mà chúng gọi.
2. Xác định downstream logical identity và các alias/region.
3. Đo HTTP/1.1 hay HTTP/2, connection reuse và stream concurrency.
4. Tính FD budget sau khi trừ inbound, DB, file, log và safety reserve.
5. Đặt global max, per-route max và per-downstream request cap.
6. Kiểm tra cluster-wide connection count ở số replica tối đa và rollout surge.
7. Chạy tải đơn downstream, tải hỗn hợp và một downstream bị chậm.
8. Xác nhận một dependency không thể chiếm hết global capacity.
9. Thử pool exhaustion, acquire timeout, response body bị bỏ quên và cancellation.
10. Thử autoscaling tăng/giảm replica và client restart.
11. Quan sát FD, RSS, socket count, pending acquire, p95/p99 và downstream error.
12. Rollout dần, có ngưỡng rollback khi connection/rejection/latency vượt SLO.

Capacity test phải bao gồm cả connection idle sau burst; nếu chỉ đo lúc tải cao, có thể bỏ sót pool giữ nhiều socket sau khi traffic giảm.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ đặt max total | Một downstream chiếm hết pool | Max per route và logical downstream cap |
| Chỉ đặt max per route | Nhiều route làm tổng connection vượt FD budget | Global max trên tất cả pool |
| Mỗi client có pool riêng không coordinator | Tổng process connections lớn hơn dự kiến | Reuse client và global budget chung |
| Dùng host làm logical service key | Alias/region bypass quota dịch vụ | Route cap cộng logical-downstream cap |
| Chỉ giới hạn physical connections | HTTP/2 vẫn có thể có quá nhiều stream | In-flight request/stream budget |
| Chỉ giới hạn request concurrency | Pool có thể giữ nhiều idle sockets | Physical connection cap và idle eviction |
| Pending acquire không giới hạn | Queue giữ request/context và tăng latency | Acquire timeout và bounded admission |
| Không tính inbound/DB/file FD | Process chạm `Too many open files` | Global FD budget có reserve |
| Tạo HttpClient theo request | Connection reuse kém, socket churn | Client lifecycle theo service/component |
| Không đóng response body | Connection không được trả pool | Consume/close body đúng contract |
| Retry giữ permit trong backoff | Capacity bị giữ dù không có request chạy | Release lease giữa attempts |
| Retry không budget | Downstream bị khuếch đại tải | Deadline, jitter, circuit breaker, idempotency |
| Cấu hình per replica mà quên cluster | Autoscaling vượt downstream quota | Tính theo replica tối đa và caller khác |

## 15. Checklist ngân sách kết nối HTTP

Trước khi triển khai, hãy xác nhận:

1. Đã kiểm kê mọi HTTP client và connection pool trong process chưa?
2. Global outbound cap có trừ inbound, DB, file và safety reserve khỏi FD limit chưa?
3. Mỗi route có max physical connections và acquire timeout chưa?
4. Các route cùng một downstream có logical cap tổng chưa?
5. HTTP/2 có in-flight stream/request cap riêng không?
6. Có rate limit riêng nếu downstream có quota theo thời gian không?
7. Pending acquire/queue có bounded và có timeout không?
8. Connection idle/max lifetime có phối hợp với server/proxy không?
9. Client/pool có được reuse theo lifecycle và response body được đóng không?
10. Retry có budget, backoff, idempotency và release lease đúng lúc không?
11. Cluster-wide cap đã tính replica tối đa và rollout surge chưa?
12. Có fairness/bulkhead để batch hoặc tenant không chiếm hết global capacity không?
13. Metric có global, per-route và per-downstream, đồng thời tránh cardinality vô hạn không?
14. Đã load test HTTP/1.1, HTTP/2, pool exhaustion, slow downstream và cancellation chưa?

## Kết luận

Ngân sách kết nối HTTP phải được kiểm soát ở cả process, route/host và logical downstream. Global cap bảo vệ FD, socket memory và tài nguyên process; per-route cap bảo vệ từng endpoint; logical cap gom nhiều alias/client pool về cùng một dịch vụ để một dependency không chiếm hết capacity. Cần chừa headroom cho inbound, database, file và hoạt động nội bộ, đồng thời tính tổng connection theo số replica tối đa.

Physical connection, in-flight request/HTTP/2 stream và request rate là ba ngân sách khác nhau. Hãy giới hạn cả ba, đặt acquire timeout và pending admission hữu hạn, tái sử dụng client/pool, đóng response body, phối hợp idle/max lifetime với server và kiểm soát retry. Theo dõi leased/idle/pending, FD, memory, stream concurrency và latency theo downstream để điều chỉnh dựa trên tải thực tế.
