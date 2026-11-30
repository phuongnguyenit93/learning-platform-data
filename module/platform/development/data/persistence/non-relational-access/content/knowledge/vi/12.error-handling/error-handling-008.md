# Giới hạn số thao tác đồng thời và ngắt tạm lời gọi khi nguồn đang lỗi

Một cơ sở dữ liệu có thể phục vụ hàng trăm truy vấn trong điều kiện bình thường nhưng bắt đầu mất phản hồi khi mạng chập chờn, một node chuyển vai trò hoặc lượng yêu cầu tăng đột biến. Nếu mỗi request Java tiếp tục mở thêm thao tác, chờ kết nối rồi tự retry, hệ thống có thể **tự nhân số lời gọi tới nguồn đang quá tải**: hàng đợi dài hơn, thời gian chờ lớn hơn, thread bị giữ lâu hơn và cuối cùng API không còn đáp ứng cả những chức năng vốn vẫn khỏe.

Trong chương **Xử lý lỗi** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, bài này trình bày hai biện pháp bổ trợ:

- **Giới hạn số thao tác đồng thời (concurrency limiting/bulkhead):** chỉ cho tối đa một số lời gọi đang chạy hoặc đang chờ trong một vùng tài nguyên; từ chối sớm thay vì để chúng tích tụ vô hạn.
- **Ngắt tạm lời gọi khi nguồn đang lỗi (circuit breaker):** theo dõi lỗi/độ chậm của một nhóm thao tác và tạm **không gửi** thêm lời gọi vào nguồn có khả năng đang bất ổn; sau khoảng chờ sẽ cho một số lời gọi thăm dò để kiểm tra khả năng phục hồi.

Bài sử dụng các ví dụ Java cho MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph). Mục tiêu là thiết kế thao tác đọc/ghi có ngân sách tài nguyên và thời gian rõ ràng, phân loại lỗi đúng, bảo vệ tính nhất quán/giao dịch và phục hồi có kiểm soát. Những ngưỡng số học trong ví dụ chỉ để minh họa; cần đo và điều chỉnh theo workload thật.

## 1. Tại sao nguồn chậm có thể làm hỏng cả ứng dụng?

Giả sử API `GET /users/u42/progress` bình thường tốn 150 ms để đọc MongoDB. Khi một replica set đang failover, mỗi lần gọi có thể chờ gần 2 giây mới nhận timeout. Nếu lượng request không giảm, **số lời gọi đang chờ tăng mạnh**, dù số request mỗi giây không đổi.

Theo quan hệ xấp xỉ của Little trong trạng thái tương đối ổn định:

\[
L \approx \lambda W
\]

Trong đó `L` là số công việc đồng thời trung bình trong hệ, `λ` là tốc độ đến và `W` là thời gian xử lý/chờ trung bình. Với ví dụ 200 request/giây:

| Tình huống | Độ trễ trung bình | Số thao tác đang chờ/xử lý xấp xỉ |
| --- | ---: | ---: |
| Bình thường | 0,15 giây | 30 |
| Nguồn bị chậm | 2 giây | 400 |
| Nguồn bị chậm và client retry 3 lượt | Tải phát sinh phụ thuộc chính sách retry | Có thể lớn hơn nhiều, không suy trực tiếp bằng một phép nhân cố định |

Con số 400 là **ước tính minh họa**, không phải benchmark của MongoDB hay mức an toàn cho bất kỳ hệ nào. Nó cho thấy vì sao một nhóm kết nối/thread thường đủ lúc khỏe có thể bị lấp đầy khi độ trễ tăng.

```mermaid
flowchart TD
    A[Datastore chậm hoặc mất node] --> B[Lời gọi Java chờ lâu]
    B --> C[Số request/command in-flight tăng]
    C --> D[Pool, thread hoặc queue cạn]
    D --> E[Timeout và retry tăng]
    E --> F[Tải gửi vào datastore tăng]
    F --> A
    D --> G[API khác cũng bị ảnh hưởng]
```

Nếu không chặn vòng lặp này, một Redis cache đang mất kết nối có thể khiến toàn bộ servlet thread bị giữ bởi lời gọi cache; một truy vấn Neo4j gợi ý chậm có thể chiếm tài nguyên của API lưu tiến độ; hoặc nhiều Cassandra LWT cùng tranh một partition có thể tạo sóng timeout và retry.

**Hai câu hỏi khác nhau:** “Có bao nhiêu lời gọi được phép vào cùng lúc?” được trả lời bằng giới hạn đồng thời. “Có nên tiếp tục thử lời gọi với nguồn hiện đang thất bại không?” được trả lời bằng circuit breaker.

## 2. So sánh bulkhead, circuit breaker, timeout, retry và rate limit

| Cơ chế | Quyết định chính | Khi nào có ích | Điều không tự làm được |
| --- | --- | --- | --- |
| **Concurrency limiter / bulkhead** | Có còn slot cho thao tác này không? | Cạn pool, request dồn lúc phụ thuộc chậm, cách ly các nhóm chức năng | Không kết luận datastore khỏe hay lỗi; không tự ngừng gọi nếu slot vẫn trống |
| **Circuit breaker** | Trong một cửa sổ quan sát, có nên cho gọi nguồn này không? | Nguồn liên tục timeout/lỗi hoặc chậm quá ngưỡng | Không thay giới hạn đồng thời; không bảo vệ khỏi tải cao khi nguồn vẫn trả nhanh |
| **Timeout/deadline** | Một lượt hoặc toàn bộ request được phép chiếm bao lâu? | Không để thread/queue chờ vô hạn | Không chắc hủy được công việc đã chạy phía server |
| **Retry có giới hạn** | Có nên thử lại một lỗi tạm thời không? | Lỗi ngắn, thao tác an toàn để gửi lại | Có thể làm lỗi nặng hơn nếu retry dồn dập hoặc thao tác không idempotent |
| **Rate limit** | Trong một khoảng thời gian được phép nhận bao nhiêu request? | Chặn nguồn tải đột biến/abuse, phân bổ quota tenant/client | Không giữ chắc số in-flight khi thời gian xử lý tăng |
| **Connection pool limit** | Số kết nối vật lý/luồng theo driver là bao nhiêu? | Không mở vô hạn kết nối tới database | Không nhất thiết giới hạn số command đồng thời hoặc công việc đang đợi trong ứng dụng |
| **Load shedding** | Có từ chối sớm yêu cầu không thiết yếu khi quá tải? | Bảo vệ latency của luồng quan trọng | Không tự tạo dữ liệu fallback hoặc giải quyết nhất quán |

**Rate limit 100 request/giây không đồng nghĩa tối đa 100 thao tác đang chạy.** Nếu mỗi thao tác mất 5 giây, số đang chờ có thể vượt xa 100. Ngược lại, bulkhead 20 slot không hạn chế số request đã hoàn thành mỗi giây khi mỗi thao tác chạy rất nhanh.

Bulkhead cũng không nhất thiết là “mở 20 TCP connection”. Redis Lettuce có thể multiplex nhiều command trên một kết nối; Cassandra driver có nhiều request đang bay trên các kết nối tới các node; MongoDB Sync Driver có pool và thời gian chờ chọn server; Neo4j Driver quản lý connection pool còn `Session` có vòng đời riêng.

## 3. Giới hạn đồng thời: từ chối sớm thay vì tích tụ

### 3.1. Semaphore bulkhead

Một semaphore với `N` permit chỉ cho phép tối đa `N` tác vụ đi qua cùng lúc. Nếu không còn permit, ứng dụng có thể:

1. **Từ chối ngay:** phù hợp API đồng bộ cần latency thấp và nguồn đang nghẽn.
2. **Chờ tối đa một khoảng rất ngắn:** phù hợp khi jitter nhỏ nhưng có deadline rõ.
3. **Đưa vào hàng đợi hữu hạn:** phù hợp tác vụ nền khi có cơ chế backpressure, thời hạn, chính sách hủy và chống mất việc.

Không nên chờ vô hạn trong request. Chờ để lấy permit cũng tiêu tốn thời gian trong **deadline tổng**; nếu slot được cấp nhưng chỉ còn vài mili-giây, thao tác có thể không còn đáng thực hiện.

Ví dụ Java thuần, dễ kiểm tra và không phụ thuộc framework:

```java
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

public final class ConcurrentCallLimiter {
    private final Semaphore permits;

    public ConcurrentCallLimiter(int maxConcurrentCalls) {
        if (maxConcurrentCalls <= 0) {
            throw new IllegalArgumentException("maxConcurrentCalls must be > 0");
        }
        this.permits = new Semaphore(maxConcurrentCalls);
    }

    public <T> T execute(Supplier<T> operation) {
        if (!permits.tryAcquire()) {
            throw new TooManyConcurrentCallsException(
                "Dependency concurrency budget exhausted");
        }
        try {
            return operation.get();
        } finally {
            permits.release();
        }
    }

    public static final class TooManyConcurrentCallsException
            extends RuntimeException {
        public TooManyConcurrentCallsException(String message) {
            super(message);
        }
    }
}
```

Cách dùng:

```java
ConcurrentCallLimiter mongoProgressLimiter =
    new ConcurrentCallLimiter(32); // số minh họa

ProgressView view = mongoProgressLimiter.execute(
    () -> progressRepository.readProgress("u42", "lesson17")
);
```

`finally` bảo đảm trả permit cả khi lời gọi ném exception. Vì dùng `tryAcquire()` không chờ, request bị từ chối sớm nếu đã có 32 lời gọi đồng thời đang sử dụng limiter **trong một instance Java**. Nếu chạy 10 instance cùng cấu hình, tổng tối đa có thể khoảng 320 lời gọi theo limiter này — **không phải 32 trên toàn cluster**. Cần tính ngân sách dựa trên số instance tối đa và dự phòng cho failover/autoscaling.

**Không tạo limiter mới trong mỗi request**: nếu mỗi lần gọi lại `new ConcurrentCallLimiter(32)`, mỗi request có riêng 32 permit, gần như không giới hạn được gì. Limiter phải được chia sẻ đúng phạm vi dependency/nhóm thao tác trong vòng đời ứng dụng.

### 3.2. Chọn phạm vi bulkhead phù hợp

Không nên gom toàn bộ NoSQL vào một semaphore duy nhất:

| Vùng tài nguyên | Ví dụ | Vì sao nên tách? |
| --- | --- | --- |
| MongoDB – đọc tiến độ thiết yếu | `progress.read` | Không để gợi ý hoặc batch quét lấy hết slot của đường đọc chính |
| MongoDB – batch báo cáo | `reports.export` | Đọc nhiều/stream dài cần ngân sách riêng |
| Redis – cache lookup | `cache.profile` | Cache trễ không được giữ hết thread và kéo sập nguồn chuẩn |
| Cassandra – ghi hoạt động | `activity.append` | Không cho batch ghi lấn nguồn đọc theo partition |
| Neo4j – truy vấn gợi ý | `recommendation.graph` | Truy vấn traversal fan-out lớn được giới hạn độc lập |

Có thể thêm một hạn mức **tổng theo dependency** và các hạn mức **theo loại thao tác** để bảo đảm không nhóm nào chiếm hết pool vật lý. Nhưng tách thành quá nhiều bulkhead nhỏ có thể làm tài nguyên bị bỏ phí và phức tạp cấu hình; hãy bắt đầu bằng ranh giới có workload/SLO và hậu quả lỗi khác nhau.

Một lệnh gửi tới nhiều shard hoặc replica có thể tạo nhiều công việc phía server; một permit phía ứng dụng **không nhất thiết** tương ứng một slot trên mỗi node. Đặc biệt với scan MongoDB phân tán hoặc Cassandra query fan-out, cần giới hạn kích thước truy vấn, độ sâu graph, page size và deadline cùng với số lời gọi.

### 3.3. Queue phải có sức chứa và thời hạn

Với các tác vụ nền, `Semaphore` chỉ giới hạn phần đang chạy; queue ở phía trước có thể vẫn lớn vô hạn. Một mô hình an toàn cần:

- Kích thước queue tối đa và hành vi khi đầy, ví dụ từ chối hoặc trả trạng thái cho producer thử lại.
- Thời gian tối đa một yêu cầu được nằm trong queue, hủy khi đã quá deadline.
- Ưu tiên hoặc hàng riêng cho luồng nghiệp vụ quan trọng.
- Trạng thái bền vững/checkpoint cho tác vụ không được phép mất, **không xem queue RAM là nơi lưu sự kiện tin cậy**.
- Chỉ số `queued`, `running`, `rejected`, `queueAge`.

Nếu một request bị giữ 4 giây trong queue rồi mới bắt đầu truy vấn có timeout 3 giây, deadline tổng 5 giây đã bị vi phạm. Thời gian **xếp hàng và lấy pool connection** cũng phải nằm trong ngân sách toàn request.

## 4. Circuit breaker: tạm dừng lệnh, không phải đóng database

Circuit breaker là một **cơ chế quyết định tại client**, không phải công tắc tắt MongoDB/Redis/Cassandra/Neo4j. Nó quan sát kết quả của nhóm lời gọi và chuyển qua ba trạng thái chính:

| Trạng thái | Lời gọi mới | Hành động |
| --- | --- | --- |
| **CLOSED** | Được phép vào theo cơ chế khác | Thu số liệu lỗi, timeout, slow call trong cửa sổ |
| **OPEN** | Bị từ chối ngay, không gửi xuống nguồn qua đường được bảo vệ | Để nguồn có cơ hội hồi phục và bảo vệ thread/pool |
| **HALF_OPEN** | Chỉ một số lượt thử được phép | Thăm dò; nếu đạt tiêu chí thì đóng, nếu vẫn xấu thì mở lại |

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Đủ mẫu và vượt ngưỡng lỗi/chậm
    OPEN --> HALF_OPEN: Hết thời gian chờ hoặc được phép probe
    HALF_OPEN --> CLOSED: Probe đủ tốt
    HALF_OPEN --> OPEN: Probe thất bại hoặc quá chậm
```

Ngoài các trạng thái này, một số thư viện có chế độ đặc biệt `DISABLED`, `FORCED_OPEN` hoặc `METRICS_ONLY` phục vụ vận hành. **Cấu hình trạng thái đặc biệt không thay thế hành vi kiểm chứng trong thực tế**.

### 4.1. Một lỗi không nên lập tức làm mở breaker

Giả sử cấu hình minh họa:

```text
Sliding window:              40 lời gọi gần nhất
Minimum number of calls:     20
Failure-rate threshold:      50%
Slow-call threshold:         70%
Slow-call duration:          500 ms
Open wait:                   10 giây
Half-open permitted calls:   3
```

Khi chưa có tối thiểu 20 mẫu, không nên kết luận từ chỉ vài lỗi ngẫu nhiên (trừ các cơ chế khác được cấu hình). Khi đủ mẫu, breaker có thể mở nếu tỷ lệ lỗi hoặc tỷ lệ lời gọi chậm vượt ngưỡng theo thuật toán thư viện. Trong trạng thái OPEN, các lời gọi thông thường bị chặn trước khi đến driver.

**Các số trên không phải cấu hình chuẩn cho mọi datastore.** Nguồn nhận 20 request/phút cần cửa sổ khác nguồn nhận 2.000 request/giây. Một truy vấn graph nặng hợp lệ có latency cao hơn cache GET, nên không gán cùng `slowCallDurationThreshold` cho tất cả.

### 4.2. Breaker theo dependency và operation, không theo mọi loại lỗi

Cần phân biệt “nguồn không phục vụ được” với “nghiệp vụ từ chối yêu cầu”:

| Kết quả | Có nên tính là lỗi của datastore cho circuit breaker? | Lý do |
| --- | --- | --- |
| TCP reset, connection refused, topology không có node phù hợp | **Có, theo phân loại lỗi hạ tầng** | Nguồn/đường kết nối có thể tạm không phục vụ |
| Timeout do nguồn xử lý chậm | **Thường có**, nhưng xét deadline và nguyên nhân | Lỗi độ trễ cần giới hạn tải |
| MongoDB duplicate key | **Không tự động** | Có thể là xung đột tạo bản ghi hợp lệ |
| Cassandra LWT `[applied]=false` | **Không** | Điều kiện nghiệp vụ không thỏa, không phải datastore lỗi |
| Redis `SET NX` không đặt vì key tồn tại | **Không** | Kết quả điều kiện đã biết |
| Neo4j không tìm thấy node hoặc truy vấn trả 0 dòng | **Không** | Kết quả dữ liệu, không phải outage |
| `BulkheadFullException` – limiter hết permit | **Tách metric**, không mặc định coi là lỗi của nguồn | Có thể do quá tải cục bộ, không phải datastore chết |
| Sai URI/credential/TLS hoặc truy vấn sai schema | **Lỗi cấu hình/hành vi cần sửa**, không retry vô hạn | Mở breaker có thể giảm tải nhưng không chữa nguyên nhân; phải cảnh báo |

Nếu cấu hình breaker **đếm mọi exception**, một đợt đăng ký trùng email có thể làm breaker mở dù MongoDB vẫn khỏe, hoặc một đợt xung đột LWT hợp lệ có thể khiến ứng dụng chặn mọi ghi Cassandra. Đặc biệt, việc **mở** circuit không chứng minh lỗi nằm ở database: có thể là network, client pool, auth, thậm chí câu truy vấn gây tải bất hợp lý.

### 4.3. Half-open không phải readiness và không tự chạy nền

Một breaker ở OPEN có thể chuyển qua HALF_OPEN khi thời gian chờ kết thúc, nhưng **không phải thư viện nào cũng tự thực hiện probe theo lịch**. Nhiều cơ chế cho phép các lời gọi mới làm mẫu thử; nếu không có request, nó có thể chưa có dữ liệu để kết luận phục hồi. Khi có nhiều instance, các breaker độc lập có thể cùng thử lại sau một thời điểm tương tự, tạo một sóng truy vấn.

Cần giới hạn số probe, thêm jitter khi phù hợp và tránh dùng truy vấn ghi không idempotent làm “thử sức khỏe”. Một số đường ghi quan trọng có thể cần tách **health probe nhẹ** khỏi **đường nghiệp vụ thực**, nhưng readiness và circuit breaker vẫn phải phản ánh đúng hợp đồng: ping thành công không chứng minh mọi lệnh ghi với consistency/transaction mong muốn đều thành công.

**Breaker không thay thế reconnect của driver.** MongoDB Java Driver, Lettuce, Cassandra Driver và Neo4j Driver có cơ chế quản lý kết nối/topology riêng. Khi breaker mở, driver có thể vẫn tiếp tục phát hiện topology/khôi phục pool theo cơ chế của nó; không tạo mới toàn bộ client mỗi khi OPEN/HALF_OPEN.

## 5. Kết hợp bulkhead và circuit breaker trong Java

Trong Java có thể dùng thư viện như **Resilience4j** để áp dụng `Bulkhead` và `CircuitBreaker` ở tầng adapter. Ví dụ dưới minh họa API chung của Resilience4j và một repository do ứng dụng định nghĩa; cần thêm dependency thư viện phù hợp với phiên bản đang dùng.

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.bulkhead.BulkheadFullException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import java.time.Duration;
import java.util.function.Supplier;

BulkheadConfig bulkheadConfig = BulkheadConfig.custom()
    .maxConcurrentCalls(32)
    .maxWaitDuration(Duration.ZERO) // từ chối ngay khi hết slot
    .build();

CircuitBreakerConfig circuitConfig = CircuitBreakerConfig.custom()
    .slidingWindowSize(40)
    .minimumNumberOfCalls(20)
    .failureRateThreshold(50.0f)
    .slowCallRateThreshold(70.0f)
    .slowCallDurationThreshold(Duration.ofMillis(500))
    .waitDurationInOpenState(Duration.ofSeconds(10))
    .permittedNumberOfCallsInHalfOpenState(3)
    // Lỗi bị từ chối bởi bulkhead là tín hiệu overload riêng,
    // không phải một lời gọi đã thất bại tại datastore.
    .ignoreException(e -> e instanceof BulkheadFullException)
    .build();

Bulkhead bulkhead = Bulkhead.of("mongo-progress-read", bulkheadConfig);
CircuitBreaker breaker =
    CircuitBreaker.of("mongo-progress-read", circuitConfig);

// progressRepository.read(userId, lessonId) do ứng dụng định nghĩa.
// CircuitBreaker nằm ngoài: khi OPEN, không chiếm permit của bulkhead.
Supplier<ProgressView> protectedRead = CircuitBreaker.decorateSupplier(
    breaker,
    Bulkhead.decorateSupplier(
        bulkhead,
        () -> progressRepository.read("u42", "lesson17")
    )
);

try {
    ProgressView progress = protectedRead.get();
} catch (CallNotPermittedException e) {
    // Circuit đang OPEN hoặc HALF_OPEN không còn slot probe.
    // Trả lỗi tạm thời/fallback hợp đồng, không gọi MongoDB qua đường này.
} catch (BulkheadFullException e) {
    // Đã chạm trần in-flight cục bộ, từ chối sớm.
}
```

**Đây là ví dụ cấu hình, không phải mã hoàn chỉnh của một controller.** Cần khởi tạo `Bulkhead` và `CircuitBreaker` một lần cho một phạm vi chia sẻ, không tạo mới trên mỗi request. Phải định nghĩa `ProgressView`/`progressRepository` và chuyển exception theo hợp đồng ứng dụng. Nếu dùng Spring Boot cùng starter/annotation, vị trí và thứ tự các interceptor cần được kiểm tra bằng test; không dựa trên giả định rằng thứ tự annotation luôn đúng theo trực giác.

Ở cấu hình thực, **phải phân loại thêm lỗi được ghi nhận**: timeout/network/driver unavailable nên được xem xét ghi thất bại; duplicate key, not-found, CAS not-applied là kết quả nghiệp vụ; từ chối cục bộ do bulkhead nên có metric riêng. Có thể sử dụng `recordException`/`ignoreException` theo API thư viện và kiểm thử predicate. Đừng mặc định mọi exception của driver có thể retry hoặc đều phản ánh trạng thái phụ thuộc.

### 5.1. Vì sao thứ tự decorator ảnh hưởng hành vi?

Trong ví dụ trên, circuit breaker được đặt ngoài bulkhead:

```text
Request
  -> CircuitBreaker: OPEN? => từ chối sớm
      -> Bulkhead: còn permit? => cho chạy
          -> Repository / Java driver
```

Điểm lợi là circuit OPEN không chiếm slot bulkhead. Nếu đặt bulkhead ngoài breaker, lời gọi khi circuit OPEN có thể chiếm permit thoáng qua trước khi bị từ chối. Với các cơ chế retry/time limiter được lồng thêm, thứ tự càng quan trọng: retry có thể tạo nhiều lần lấy permit hoặc một lần lấy permit bao trùm các lần thử. Cần quyết định **giới hạn trên mỗi attempt hay toàn logical request**.

Mẫu phổ biến cho đường đọc có thể có logic:

```text
HTTP deadline + admission control tổng
    -> retry policy có giới hạn số lượt / thời gian / concurrency
        -> circuit breaker + bulkhead theo từng attempt
            -> driver operation với timeout và pool limit
```

Sơ đồ này là **một phương án để phân tích**, không phải thứ tự decorator bắt buộc của mọi thư viện. Nếu breaker thấy từng attempt thất bại, tỷ lệ lỗi đo được khác với breaker chỉ thấy kết quả cuối cùng của một logical request sau retry. Hãy xác định metric mong muốn, tránh retry storm và không để việc retry vượt tổng deadline.

## 6. Kết hợp timeout và retry budget

Một bulkhead có 32 permit không giúp được nhiều nếu mỗi lời gọi giữ permit 30 giây vì timeout driver quá dài. Ngược lại, timeout 100 ms có thể tạo rất nhiều lỗi giả nếu workload thường hoàn thành trong 150 ms.

Ba loại thời gian cần tách:

| Mốc thời gian | Nội dung | Ví dụ vấn đề |
| --- | --- | --- |
| **Queue/acquire wait** | Đợi admission, semaphore hoặc connection pool | Có slot ứng dụng nhưng hết connection driver, request tiếp tục chờ |
| **Driver attempt timeout** | Chờ chọn node, thiết lập/kết nối và thực hiện một lượt thao tác | Server selection timeout hoặc read timeout kéo dài hơn ngân sách API |
| **Overall deadline** | Toàn bộ yêu cầu gồm chờ, retry, xử lý và chuẩn bị response | Ba lượt mỗi lượt 700 ms không thể nằm trong HTTP deadline 1.000 ms |

Ví dụ chính sách minh họa cho API có deadline 1 giây:

```text
HTTP overall budget:                1.000 ms
  validation + mapping:               100 ms
  datastore total attempt budget:     750 ms
  response reserve:                   150 ms

Attempt #1 deadline:                <= 400 ms
Backoff trước attempt #2:            50..150 ms (jitter)
Attempt #2:                          chỉ nếu còn đủ thời gian
Attempts tối đa:                     2
```

Nếu một lần gọi đang giữ permit và Java bị timeout, **không chắc server đã hủy lệnh**. Một update MongoDB có thể đã commit dù client không nhận phản hồi; Redis `INCR` có thể đã tăng; Cassandra `IF NOT EXISTS` có thể đã áp dụng; Neo4j transaction có thể đã commit trước khi lỗi mạng. Vì vậy có hai loại bài toán độc lập:

1. **Giới hạn tải:** có cho thực hiện thêm lời gọi không?
2. **Đảm bảo chính xác:** nếu lệnh trước có thể đã chạy, có được gửi lại không?

Đối với **đọc thuần** không có side effect, retry giới hạn thường dễ chấp nhận hơn. Đối với **ghi không idempotent** hoặc giao dịch có kết quả không chắc chắn, phải dùng operation ID, điều kiện phiên bản, đọc đối soát hoặc primitive thích hợp, không retry chỉ vì breaker đang CLOSED.

### 6.1. Backoff và jitter

Nếu 20 instance Java đều retry sau đúng 500 ms, chúng có thể tạo **đỉnh tải đồng bộ** lên datastore đang hồi phục. Backoff tăng dần với jitter làm giảm khả năng thăm dò cùng lúc. Đồng thời, áp **retry budget** trên instance/tenant để ngăn mọi request đều nhân gấp số attempt:

```text
attempt 1: gọi ngay nếu còn permit và circuit cho phép
attempt 2: chỉ khi lỗi tạm thời, thao tác retry-safe, còn deadline
attempt 3: chỉ nếu chính sách cho phép và còn retry budget
stop: conflict/permission error/không còn deadline/circuit OPEN
```

Cần tránh retry ở **nhiều tầng độc lập** (driver + repository + service + gateway) mà không biết tổng số lượt gửi. Nếu mỗi tầng retry ba lần, số lần thử thực tế có thể tăng theo tích các tầng.

## 7. Theo từng datastore, limiter và breaker phải bảo vệ điều gì?

### 7.1. MongoDB: pool, server selection và failover

**MongoDB Java Sync Driver** quản lý `MongoClient` dùng dài hạn, connection pool và topology. Một lời gọi có thể chờ chọn primary thích hợp hoặc đợi kết nối từ pool trong lúc replica set failover. Nếu mọi servlet thread cùng chờ, ứng dụng có thể hết khả năng xử lý request mới.

Nên bảo vệ theo nhóm:

- **Đọc tiến độ thiết yếu:** bulkhead riêng, driver timeout phù hợp; lỗi chọn server/socket timeout có thể đưa vào circuit-breaker failure.
- **Báo cáo/aggregation dài:** hạn mức đồng thời nhỏ hơn, giới hạn `maxTimeMS`/độ lớn dữ liệu khi thích hợp; không chiếm hết pool của API chính.
- **Ghi có điều kiện:** giới hạn đồng thời nhưng phân loại `duplicate key`, `matchedCount=0` là kết quả nghiệp vụ; timeout sau ghi cần đối soát chứ không retry mù.

Ví dụ lệnh đọc bằng Java Sync Driver, `mongoClient` khởi tạo duy nhất từ tầng cấu hình:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;
import java.util.concurrent.TimeUnit;

MongoCollection<Document> progress = mongoClient
    .getDatabase("learning")
    .getCollection("progress");

Document view = progress.find(
        Filters.eq("_id", "u42:lesson17"))
    .maxTime(400, TimeUnit.MILLISECONDS)
    .first();
```

`maxTime`/`maxTimeMS` giới hạn thời gian thực thi phía server cho các thao tác được hỗ trợ; **không thay thế** toàn bộ client-side deadline hoặc server-selection/pool-acquisition timeout. Tên option chính xác và khả năng áp dụng cần kiểm tra theo phiên bản driver.

Breaker của MongoDB không nên mở chỉ vì một query filter sai hoặc có nhiều phiên bản xung đột; cấu hình ngưỡng và phân loại exception phải phù hợp. Khi breaker HALF_OPEN, tránh dùng lệnh ghi không idempotent chỉ để probe.

### 7.2. Redis: tránh hàng đợi command trong lúc mất kết nối

Với **Lettuce**, một kết nối có thể phục vụ nhiều command bất đồng bộ/pipelined. Vì vậy số TCP connection thấp không chứng minh số command `in-flight` thấp. Khi Redis ngắt, tùy cấu hình client, một số command có thể bị giữ trong hàng đợi để gửi lại khi kết nối hồi phục.

Các quy tắc hữu ích:

- Giới hạn **command in-flight** và **queue** ở ứng dụng; thiết lập các option client liên quan đến `autoReconnect`, disconnected behavior và request queue theo phiên bản Lettuce.
- Đối với cache GET, nếu circuit OPEN hoặc bulkhead đầy, có thể bỏ qua cache để đọc từ MongoDB nguồn chuẩn **chỉ khi nguồn chuẩn có limiter riêng** và còn năng lực. Nếu không, fallback sẽ tạo “cache stampede”.
- Không dùng một lỗi Redis làm cho toàn bộ API `NOT_READY` nếu cache là phụ thuộc tùy chọn và có chiến lược degraded được phép.
- Đối với `INCR`, `LPUSH`, script hoặc transaction có tác dụng ghi, timeout không chứng minh command chưa chạy. Cần key idempotency hoặc xử lý theo event ID/version.

Ví dụ Java Lettuce cache lookup:

```java
import io.lettuce.core.api.sync.RedisCommands;

RedisCommands<String, String> redis = redisConnection.sync();
String cached = redis.get("profile:u42");
if (cached == null) {
    // Cache miss: chỉ gọi source of truth qua bulkhead riêng.
}
```

Nếu Redis là nguồn chuẩn cho session/lock, **bỏ qua cache** không phải fallback hợp lệ; phải bảo đảm tính đúng đắn của luồng hoặc trả lỗi tạm thời. Không mặc định vì Redis nhanh trong điều kiện khỏe nên không cần timeout và giới hạn tải.

### 7.3. Cassandra: consistency, request-per-connection và hot partition

**Apache Cassandra Java Driver 4.x** giữ `CqlSession` dài hạn, route request dựa trên partition key/topology và quản lý số request đang bay theo kết nối/node. Một truy vấn thiếu partition key hoặc một LWT bị contention có thể tạo latency cao; thêm connection hoặc tăng concurrent calls chưa chắc giải quyết được.

Nên có ít nhất:

- Hạn mức cho **truy vấn theo partition key**, tách khỏi **batch/scan hoặc LWT** nhiều chi phí.
- Deadline và CL theo nghiệp vụ; một `LOCAL_QUORUM` timeout không nên tự chuyển thành `LOCAL_ONE` khi yêu cầu tính đúng đắn bắt buộc cao hơn.
- Breaker có phạm vi vừa đủ để không chặn mọi partition khi lỗi chỉ tập trung ở một token range/hot partition, nhưng cũng không tạo hàng triệu breaker theo từng user ID.
- Phân loại `Unavailable`/read timeout/write timeout thành tín hiệu thiếu khả năng phục vụ; `[applied] = false` trong LWT là **kết quả điều kiện**, không phải outage.

Ví dụ Java Driver 4.x với một thao tác đọc có timeout và consistency định nghĩa rõ:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Duration;

PreparedStatement find = cqlSession.prepare("""
    SELECT state FROM progress_by_user
    WHERE tenant_id = ? AND user_id = ? AND lesson_id = ?
    """);

Row row = cqlSession.execute(
    find.bind("t1", "u42", "lesson17")
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setTimeout(Duration.ofMillis(400))
).one();
```

`setTimeout` giới hạn một driver request theo API hỗ trợ; toàn bộ HTTP deadline vẫn cần được quản lý độc lập. Một timeout có thể phát sinh vì thiếu quorum hoặc một replica đang chậm; retry vô hạn sẽ làm tải tăng. Với LWT, kết quả ghi chưa rõ phải đối soát trước khi thử lại thao tác làm thay đổi nghiệp vụ.

### 7.4. Neo4j: traversal nặng, session và transaction retries

**Neo4j Java Driver** dùng `Driver` dài hạn và `Session` ngắn hạn theo tác vụ. Truy vấn graph có thể mở rộng nhiều relationship; một node có fan-out rất lớn làm chi phí tăng mạnh, cho dù lookup node đầu tiên dùng index.

Nên giới hạn đồng thời riêng:

- **Graph recommendation/read:** giới hạn fan-out, số bước, `LIMIT`, thời gian truy vấn, và bulkhead nhỏ nếu truy vấn tốn kém.
- **Write transaction thiết yếu:** giới hạn khác với gợi ý, giảm tranh chấp khóa/transaction.
- **Managed transaction retry:** driver có thể chạy lại callback khi gặp lỗi tạm thời; không đặt HTTP side effect, email hoặc phát sự kiện ngoài DB trong callback.

Ví dụ đọc graph theo hướng có giới hạn, không xem `LIMIT` là giải pháp cho mọi traversal:

```java
import org.neo4j.driver.Session;
import java.util.List;
import java.util.Map;

try (Session session = neo4jDriver.session()) {
    List<String> following = session.executeRead(tx ->
        tx.run("""
            MATCH (u:User {id: $userId})-[:FOLLOWS]->(v:User)
            RETURN v.id AS id
            LIMIT $limit
            """, Map.of("userId", "u42", "limit", 20))
        .list(record -> record.get("id").asString())
    );
}
```

Nếu breaker OPEN cho dịch vụ gợi ý, ứng dụng có thể trả response đã được định nghĩa là **“tạm không có gợi ý”** kèm trạng thái degraded, nhưng không dùng kết quả đó để quyết định quyền truy cập hoặc các bất biến tài chính.

## 8. Thiết kế fallback không được đánh đổi tính đúng đắn

Fallback không phải luôn là “trả cache cũ”. Phải hỏi dữ liệu nào có thể cũ, và kết quả nào có thể bỏ qua:

| Tình huống | Fallback có thể chấp nhận | Fallback cần tránh |
| --- | --- | --- |
| Redis cache hồ sơ không khả dụng | Đọc nguồn chuẩn có bulkhead/deadline; hoặc trả cache hợp lệ từ nơi khác nếu yêu cầu độ mới cho phép | Gửi hàng nghìn truy vấn cùng khóa vào MongoDB không giới hạn |
| Neo4j gợi ý đang OPEN | Trả danh sách gợi ý rỗng/đã tính trước với nhãn degraded | Diễn giải “không có gợi ý” thành “người dùng không tồn tại” |
| Cassandra activity feed trễ | Thông báo feed đang trễ, phân trang theo mốc đã biết | Tuyên bố event quan trọng đã được ghi khi nguồn không xác nhận |
| MongoDB ghi tiến độ không thể thực hiện | Trả lỗi tạm thời và cho đối soát bằng operation ID | Trả `200 OK` dù không biết state đã commit |
| Nguồn phân quyền không sẵn sàng | Từ chối hoặc báo lỗi phù hợp với chính sách an toàn | Cho phép truy cập dựa vào quyền cache cũ đã có thể bị thu hồi |

Một fallback có thể chuyển tải sang **nguồn khác còn yếu hơn**. Ví dụ Redis hỏng làm tất cả request đổ vào MongoDB; nếu MongoDB không có limiter riêng, một cơ chế degraded tưởng là hữu ích có thể khiến nguồn chuẩn gục theo. Nên có cache miss coalescing/single-flight theo khóa, concurrency limit và backpressure cho fallback.

Circuit breaker là công cụ **bảo vệ nguồn**, không phải cách để che đi lỗi bằng thông điệp thành công giả. Khi nguồn thiết yếu không thể phục vụ mà không phá bất biến, trả lỗi rõ ràng thường tốt hơn xử lý sai.

## 9. Từ chối lời gọi nên phản ánh đúng nguyên nhân

Thư viện có thể ném exception khi bulkhead đầy hoặc circuit OPEN. Tầng API cần chuyển thành kết quả có thể hiểu và có khả năng retry **khi phù hợp**, không phơi nội dung exception driver, URI, credential hoặc cấu trúc cluster ra ngoài.

| Nguyên nhân | Kết quả ứng dụng | Gợi ý HTTP |
| --- | --- | --- |
| Quota theo client/tenant bị vượt | `RATE_LIMITED` | `429 Too Many Requests`; có thể bổ sung `Retry-After` theo chính sách quota |
| Bulkhead instance hết slot | `LOCAL_OVERLOADED` | Thường `503 Service Unavailable`; không giả là lỗi quyền hoặc không có dữ liệu |
| Circuit OPEN do dependency không sẵn sàng | `DEPENDENCY_UNAVAILABLE` | `503 Service Unavailable` hoặc degraded response nếu tính năng tùy chọn |
| Deadline kết thúc trước khi có kết quả đọc | `TIMED_OUT` | Phụ thuộc API/gateway; thường thể hiện timeout hoặc 503, không trả 404 |
| Ghi có điều kiện trả kết quả không áp dụng | `CONFLICT`/`NOT_APPLIED` | `409 Conflict` hoặc mã nghiệp vụ tương ứng |
| Timeout sau ghi không biết kết quả | `UNKNOWN_OUTCOME` | Cung cấp đường tra cứu theo operation ID, không bắt client tự tạo yêu cầu mới |

Mã HTTP phụ thuộc tầng nào sở hữu timeout và hợp đồng đã công bố; ví dụ gateway có thể trả `504` khi nó chờ một upstream, nhưng ứng dụng nội bộ không nhất thiết phải dùng `504` cho mọi exception database. Chỉ đưa `Retry-After` nếu ứng dụng có cơ sở cho thời điểm hoặc khoảng chờ hợp lý; không hứa rằng circuit chắc chắn đóng lại sau một thời gian cố định.

Nên sử dụng `requestId`, `operationId` và mã lỗi ổn định cho client; không cho phép client retry vô hạn chỉ vì nhận `503`. Với ghi không idempotent, hướng dẫn client dùng **cùng operation ID** và kiểm tra trạng thái trước khi gửi thêm.

## 10. Quan sát, cảnh báo và điều chỉnh ngưỡng

Không thể định cấu hình tốt nếu chỉ biết `5xx` tăng. Cần có metric theo **dependency**, **operation** và **instance**, tránh thêm nhãn `userId` hoặc `requestId` có cardinality rất cao vào metric.

| Nhóm metric | Câu hỏi được trả lời |
| --- | --- |
| `bulkhead.availablePermits`, `inFlight`, `rejected` | Có hết slot không? Request nào đang bị từ chối sớm? |
| `queueDepth`, `queueAge`, `poolAcquireWait` | Hàng đợi nào đang dài lên? Có giữ thread chờ connection không? |
| `circuitBreaker.state` và transition | Circuit OPEN/HALF_OPEN khi nào và bao lâu? |
| `failureRate`, `slowCallRate`, số mẫu trong cửa sổ | Breaker mở dựa trên đủ dữ liệu hay vì tín hiệu bị phân loại sai? |
| `dependencyLatency p50/p95/p99` | Datastore chậm ở mức nào và từ khi nào? |
| `retryAttempts`, `retryBudgetExhausted` | Tải phát sinh do retry có đang quá lớn không? |
| `timeoutRate`, `unknownWriteOutcomes` | Bao nhiêu ghi cần đối soát vì không rõ kết quả? |
| `driverPoolInUse`, `poolWait`, reconnect/topology | Giới hạn driver hay network đang là điểm nghẽn? |
| `fallbackCount` và latency của nguồn fallback | Degraded mode có đang kéo sập nguồn chuẩn không? |

Một trang vận hành tốt nên phân biệt **circuit open vì lỗi dependency** với **bulkhead reject vì giới hạn cục bộ**. Nếu chỉ thấy “request thất bại”, người vận hành có thể tăng pool sai chỗ hoặc giảm threshold cho một hệ vốn đang bị hot partition.

### 10.1. Cách ước lượng giới hạn đồng thời ban đầu

Đừng bắt đầu bằng một con số theo cảm giác. Hãy đo:

1. Latency `p50/p95/p99` của thao tác và độ chênh theo loại truy vấn.
2. Throughput bền vững mà datastore đạt được trước khi latency tăng bất thường.
3. Tổng số Java instance có thể chạy khi autoscale và có bao nhiêu nhóm share cùng pool.
4. Deadline/SLO của API và tỷ lệ request có thể từ chối khi quá tải.
5. Khả năng phục vụ của fallback và tải nền như batch, compaction, repair, failover.

Ước tính `inFlight ≈ throughput × latency` chỉ là **điểm khởi đầu**. Chọn ngưỡng thấp hơn điểm mà latency bắt đầu suy thoái nặng, có dự phòng cho failover. Kiểm tra bằng load test: tăng tải đến khi bulkhead reject, xác nhận p99 của request được chấp nhận vẫn nằm trong mục tiêu và ứng dụng hồi phục sau khi tải giảm.

### 10.2. Không để circuit breaker che lỗi lâu dài

Breaker OPEN trong vài phút liên tiếp là tín hiệu cần điều tra, không phải thành công vì đã giảm số kết nối lỗi. Theo dõi số request bị chặn, hoạt động của half-open probes và khả năng recovery. Một query gây scan khối dữ liệu lớn nên được sửa **access pattern/index** thay vì chỉ đặt circuit để từ chối nó.

## 11. Kiểm thử lỗi và tranh chấp theo kịch bản

Một mock trả exception chỉ kiểm tra được nhánh `catch`, không mô phỏng đầy đủ backlog, pool exhaustion, failover hoặc kết quả ghi chưa biết. Cần phối hợp **unit test** của policy với **integration test** có datastore/topology thật và điều khiển lỗi có kiểm soát.

| Kịch bản | Kỳ vọng |
| --- | --- |
| 40 request đồng thời vào bulkhead 8 slot, operation cố ý chậm | Tối đa 8 operation thực sự chạy cùng lúc trong instance; các request còn lại bị từ chối/chờ theo cấu hình |
| Lỗi kết nối liên tiếp trên nguồn | Breaker chuyển CLOSED → OPEN sau đủ mẫu và ngưỡng; lời gọi tiếp theo không vào driver |
| Hết thời gian open, nguồn vẫn lỗi | Chỉ số probe half-open giới hạn; breaker lại OPEN, không retry ồ ạt |
| Nguồn phục hồi | Half-open đạt tiêu chí rồi CLOSED; không có đỉnh tải bất thường |
| MongoDB nhiều lỗi duplicate key hợp lệ | Breaker không mở vì lỗi nghiệp vụ |
| Cassandra LWT `[applied]=false` nhiều lần | Không tính xung đột điều kiện thành lỗi cluster |
| Redis `INCR` timeout sau khi server đã thực hiện | Không tăng hai lần do retry mù; dùng operation ID/đối soát |
| Neo4j managed transaction retry | Không thực hiện side effect ngoài database nhiều lần |
| Redis cache hỏng rồi fallback sang MongoDB | Limiter nguồn chuẩn vẫn bảo vệ được request thiết yếu, không tạo cache stampede |
| Queue đạt trần, một request quá deadline | Không cho request hết hạn đi xuống driver sau khi chờ |
| Một node Cassandra lỗi, nhiều partition khác vẫn khỏe | Scope breaker không chặn vô cớ toàn bộ workload hợp lệ |
| 10 instance cùng phục hồi | Có jitter/giới hạn probe để tránh dồn tải cùng một thời điểm |

Với Java thuần, có thể dùng `CountDownLatch`/`CyclicBarrier` để ép các luồng cùng đi vào một vùng bảo vệ và đo `maxInFlight` bằng `AtomicInteger`. Với Resilience4j, có thể dùng đồng hồ điều khiển được hoặc cấu hình khoảng open ngắn trong test để kiểm tra chuyển trạng thái, nhưng **không phụ thuộc vào sleep timing mong manh** để khẳng định chính xác mọi lần chuyển.

### 11.1. Unit test giản lược cho semaphore bulkhead

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

ConcurrentCallLimiter limiter = new ConcurrentCallLimiter(1);
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);
AtomicInteger executed = new AtomicInteger();

Thread first = new Thread(() -> limiter.execute(() -> {
    executed.incrementAndGet();
    entered.countDown();
    try {
        release.await();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new RuntimeException(e);
    }
    return "ok";
}));
first.start();
entered.await();

// Lượt đầu đang giữ permit, lượt thứ hai phải bị từ chối.
try {
    limiter.execute(() -> {
        executed.incrementAndGet();
        return "unexpected";
    });
    throw new AssertionError("Expected overload rejection");
} catch (ConcurrentCallLimiter.TooManyConcurrentCallsException expected) {
    // Đúng: không thực thi lời gọi thứ hai.
} finally {
    release.countDown();
    first.join();
}

assert executed.get() == 1;
```

Đây là code test **minh họa**; trong test production cần timeout cho `await`/`join` để tránh treo khi có lỗi trước đó, và không sử dụng `assert` Java nếu môi trường không bật assertions. Bài test này chứng minh **limiter** từ chối khi hết permit, chưa chứng minh breaker, reconnect hay độ trễ driver trong failover.

## 12. Bài toán thực hành: Redis chậm làm lan lỗi sang MongoDB

Ứng dụng học tập có hai API:

- `GET /users/u42/dashboard` đọc Redis cache, nếu miss sẽ đọc tiến độ MongoDB, và có thể gọi Neo4j để bổ sung gợi ý.
- `POST /users/u42/lessons/l17/complete` ghi MongoDB với điều kiện `version`; sau đó cập nhật read model qua sự kiện.

Một sự cố xảy ra: Redis bị nghẽn, `GET` mất 2 giây thay vì 5 ms; các API đồng thời tăng từ 100 lên 500 request/giây. MongoDB vẫn khỏe nhưng đã gần giới hạn kết nối. Neo4j có một truy vấn gợi ý cho user có nhiều quan hệ, tốn 1 giây.

**Yêu cầu thiết kế:**

1. Chọn **bulkhead** cho cache GET, MongoDB critical read, MongoDB conditional write và Neo4j recommendation. Vì sao không dùng một semaphore cho cả bốn?
2. Chọn **circuit breaker** cho Redis cache GET và Neo4j recommendation. Lỗi nào được tính là dependency failure? Lỗi business `version conflict` có nên mở breaker MongoDB không?
3. Đặt timeout/queue budget để một request dashboard có deadline 1 giây không bị giữ trong Redis 2 giây.
4. Khi Redis breaker OPEN, có nên cho 500 request/giây cùng fallback sang MongoDB? Cần single-flight, limit và cache policy nào?
5. Khi circuit HALF_OPEN, làm sao không để tất cả instance Java cùng tạo đỉnh tải thăm dò?
6. Với POST hoàn thành bài, nếu Java mất phản hồi sau khi MongoDB có thể đã ghi, tại sao **retry chỉ dựa vào exception** là nguy hiểm?
7. Khi Redis hồi phục, metric nào chứng minh API không còn bị backpressure và worker đã đồng bộ cache tới version mới?
8. Trong Cassandra/Neo4j nếu được dùng ở read model, có thể giảm mức consistency hoặc bỏ kiểm tra quyền chỉ để “fallback nhanh” không?

**Gợi ý đối chiếu:** Tách bulkhead của request thiết yếu và tùy chọn, giới hạn cache GET với thời gian ngắn, circuit Redis OPEN khi lỗi/slow rate vượt ngưỡng và không tự đưa mọi fallback vào MongoDB. Mọi fallback xuống MongoDB phải qua limiter riêng; có thể coalesce request cùng key và trả trạng thái degraded khi vượt ngân sách. Trên Neo4j, giới hạn traversal và concurrency, trả gợi ý rỗng chỉ khi sản phẩm cho phép. POST MongoDB dùng `operationId` và conditional version/state; khi timeout phải tra cứu/đối soát trước khi báo kết quả hoặc retry theo cách có thể nhân đôi tác dụng. Kiểm tra circuit transitions, in-flight, rejected, retry attempts, p95/p99, backlog và tỷ lệ dữ liệu cũ khi phục hồi.

## 13. Checklist triển khai trong Java

1. **Phạm vi:** Mỗi dependency/operation nào có SLO hoặc chi phí tài nguyên riêng? Có nên tách bulkhead hay breaker?
2. **Giới hạn:** Chọn số in-flight, số queue, acquire wait dựa trên load test và số instance tối đa như thế nào?
3. **Thời gian:** Timeout driver, pool acquisition, retry/backoff và overall deadline có cộng vượt ngân sách không?
4. **Phân loại:** Timeout/network khác conflict, not-found, duplicate key và bulkhead rejection ở đâu?
5. **Mở breaker:** Cửa sổ, minimum calls, failure/slow thresholds và thời gian open có đủ mẫu không?
6. **Phục hồi:** Half-open cho bao nhiêu probe, có tránh đồng loạt nhiều instance không, có recheck đường thao tác thiết yếu không?
7. **Retry an toàn:** Với ghi, có idempotency/operation ID/conditional update và cách xử lý `UNKNOWN_OUTCOME` không?
8. **Fallback:** Dữ liệu cũ có được phép sử dụng; nguồn fallback có limiter riêng và tránh dồn tải không?
9. **Driver:** Client/pool được tái sử dụng; reconnect/topology, request queue và timeout được cấu hình đúng phiên bản không?
10. **Vận hành:** Có metric và cảnh báo cho rejected, open duration, latency, pool wait, backlog, failure classification, stale read không?
11. **Kiểm thử:** Đã thử overload, timeout sau ghi, half-open và failover với topology thật chưa?
12. **Bảo mật và nhất quán:** Có bao giờ fallback cho phép bỏ qua kiểm tra quyền, yếu hóa consistency hoặc trả thành công giả không?

## 14. Kết luận

**Giới hạn đồng thời** bảo vệ tài nguyên bằng cách kiểm soát số lời gọi đang chạy; **circuit breaker** bảo vệ hệ thống bằng cách tạm ngừng gửi lời gọi khi tín hiệu lỗi/độ chậm cho thấy nguồn đang không phục vụ tốt. Chúng giải quyết hai bài toán khác nhau và phát huy hiệu quả khi phối hợp với **deadline, queue hữu hạn, retry có ngân sách, phân loại lỗi đúng và fallback an toàn**.

Với Java và NoSQL, không có một cấu hình bảo vệ phù hợp cho mọi kho: MongoDB có pool/topology và conditional write; Redis có command queue, cache miss và nguy cơ stampede; Cassandra có consistency level, hot partition và LWT; Neo4j có graph traversal/transaction retry. Một cơ chế chịu lỗi tốt không chỉ làm giảm số exception. Nó phải **giữ được tính đúng đắn nghiệp vụ**, tránh làm nguồn vừa phục hồi bị quá tải trở lại và cho phép người vận hành quan sát rõ khi nào hệ thống đang chậm, bị từ chối có chủ đích, và thật sự phục hồi.
