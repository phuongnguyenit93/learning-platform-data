# Ghi nhận thời gian kết nối, chờ tài nguyên và thực thi thao tác

Một yêu cầu đọc dữ liệu bị chậm không nhất thiết do cơ sở dữ liệu xử lý câu truy vấn chậm. Ứng dụng Java có thể đang chờ lấy kết nối từ pool, chờ thread xử lý, tạo kết nối mới qua mạng, thực hiện xác thực, chờ trả lời từ database hoặc giải mã kết quả. Nếu chỉ đo tổng thời gian gọi repository, đội vận hành biết thao tác chậm nhưng khó xác định cần sửa ở đâu.

Trong chương **Quan sát vận hành**, bài học này tập trung vào cách **ghi nhận thời gian kết nối, chờ tài nguyên và thực thi thao tác** cho module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Các kỹ thuật được áp dụng khi ứng dụng Java làm việc với **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column) và **Neo4j** (graph). Ngoài phép đo, bài học giải thích mốc đo chính xác, cách liên kết metric với trace/log và cách tránh kết luận sai từ dữ liệu quan sát.

## 1. Chia một thao tác thành các mốc thời gian

Xét API đọc hồ sơ sản phẩm từ MongoDB, hoặc đọc một key từ Redis. Trong thực tế, mỗi yêu cầu có thể đi qua nhiều giai đoạn:

~~~text
  Người dùng          Ứng dụng Java                Driver / Pool           Database
       │                     │                            │                    │
  t0 ──┼──► HTTP request ────►│                            │                    │
       │                     ├─ nhận request, kiểm tra ───┐ │                    │
  t1   │                     ├─ bắt đầu gọi repository   │ │                    │
       │                     ├─ có thể chờ executor      │ │                    │
  t2   │                     ├─ checkout connection ─────┼►│                    │
       │                     │                            ├─ chờ pool / tạo mới │
  t3   │                     │                            ├─ connection sẵn sàng
  t4   │                     │                            ├─ gửi command ──────►│
  t5   │                     │                            │       server nhận   │
  t6   │                     │                            │       server xong   │
  t7   │                     │                            │◄──── phản hồi ─────┤
  t8   │                     │◄─ decode / xử lý kết quả ──┤                    │
  t9 ◄─┼── HTTP response ────┤                            │                    │
~~~

Các mốc trên là **mô hình lý tưởng để phân tích**, không phải mọi driver đều phát sự kiện tương ứng. Ví dụ, driver có thể ghép nhiều request trên một kết nối, tạo kết nối trước khi có yêu cầu mới hoặc tự gửi thêm lệnh nội bộ để duy trì topology. Cần chỉ rõ mỗi metric được lấy từ **đâu**, cho **đối tượng nào** và bắt đầu/kết thúc ở **sự kiện nào**.

| Đại lượng | Mốc bắt đầu → kết thúc | Phản ánh điều gì? |
| --- | --- | --- |
| **API end-to-end** | t0 → t9 | Trải nghiệm của client, gồm network, middleware, business logic và NoSQL |
| **Repository/driver call** | t1 → t8 | Thời gian chờ và thực thi mà lời gọi Java quan sát được |
| **Chờ lấy connection (pool acquisition)** | t2 → t3 | Thời gian xin một connection đủ điều kiện để dùng, có thể gồm chờ và tạo mới |
| **Command round-trip phía client** | t4 → t7 | Gửi lệnh, network, xử lý server và nhận phản hồi |
| **Server execution** | t5 → t6 | Phần thực thi mà server thực sự ghi nhận, nếu engine hỗ trợ |
| **Tạo kết nối vật lý** | bắt đầu connect → connection sẵn sàng | DNS, TCP, TLS, xác thực/handshake... tùy driver và cách đặt mốc |

**Không cộng trực tiếp các giá trị trên để tính tổng:** repository call có thể bao gồm pool acquisition và command round-trip; quá trình tạo connection vật lý có thể nằm trong pool acquisition; một request có thể phát nhiều command. Các khoảng có thể chồng lấn, và percentile như p95 của từng khoảng cũng không cộng được thành p95 của thao tác tổng.

Để biết **tổng thời gian** của một request, đo từ đầu đến cuối request. Để biết **chậm ở đâu**, bổ sung các mốc phía trong và đối chiếu trên cùng trace hoặc cùng cửa sổ thời gian.

## 2. Ghi nhận thời gian kết nối: phân biệt tạo mới và tái sử dụng

Một kết nối mạng mới thường phải qua một số bước, tùy giao thức:

1. Phân giải tên miền hoặc chọn địa chỉ máy chủ (DNS, service discovery, topology discovery).
2. Thiết lập TCP hoặc transport tương đương.
3. Thỏa thuận TLS nếu bật mã hóa.
4. Xác thực, handshake và thương lượng phiên bản giao thức.
5. Đưa connection vào trạng thái có thể xử lý lệnh; một số driver kiểm tra trạng thái máy chủ hoặc chọn node trước đó.

Thời gian **connect** cần được định nghĩa rõ: bắt đầu từ lúc ứng dụng yêu cầu tạo connection, hay chỉ tính TCP handshake? Nếu chỉ ghi vòng quanh constructor của client, kết quả thường sai vì nhiều Java driver **khởi tạo kết nối lười (lazy)** hoặc tự mở kết nối nền sau khi object client được tạo.

Những metric nên theo dõi:

| Metric gợi ý | Loại | Cách giải thích |
| --- | --- | --- |
| **connection.establish.duration** | Histogram/Timer | Phân bố thời gian tạo kết nối mới đến khi có thể dùng |
| **connection.establish.attempts** | Counter | Số lần thử tạo mới, phân loại thành công/thất bại |
| **connection.active / idle / in_use** | Gauge | Kết nối đang hoạt động, nhàn rỗi, đang được giữ |
| **connection.reconnects** | Counter | Số lần phải nối lại sau gián đoạn |
| **connection.failures** | Counter | Kết nối bị từ chối, hết thời gian chờ, lỗi TLS/authentication |
| **pool.acquire.duration** | Histogram/Timer | Thời gian một operation chờ lấy kết nối phù hợp để dùng |

**Điểm cần chú ý:** thời gian **lấy connection từ pool** không đồng nhất với thời gian **tạo kết nối mạng mới**. Pool có sẵn kết nối nhàn rỗi thường cho thời gian acquisition rất ngắn; khi pool cạn, acquisition tăng dù không có kết nối mới nào được tạo. Ngược lại, một connection được tạo lại sau network failure có thể tốn nhiều thời gian ngay cả khi không có nhiều yêu cầu đồng thời.

Với Redis, nhiều ứng dụng dùng Lettuce thông qua một kết nối được chia sẻ và có thể multiplex nhiều command, không có bước checkout cho mỗi lệnh. Khi đó, chỉ gắn nhãn **pool wait** nếu ứng dụng thực sự cấu hình pool và driver/ứng dụng phát sự kiện chờ pool. Với Cassandra, các kết nối driver thường phục vụ nhiều request đồng thời; cần quan sát in-flight requests và giới hạn kênh thay vì giả định mỗi request phải mượn riêng một connection. Neo4j và MongoDB có cơ chế quản lý kết nối riêng, nhưng tên metric/sự kiện cụ thể còn phụ thuộc phiên bản driver.

### Ví dụ đo lần tạo kết nối Redis với Lettuce

Đo trực tiếp lời gọi thiết lập kết nối thực tế, thay vì đo thời gian tạo object client:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.TimeUnit;

public final class RedisConnectionExample {
    public static StatefulRedisConnection<String, String> connect(
            RedisClient client, MeterRegistry registry) {
        long started = System.nanoTime();
        String outcome = "success";
        try {
            return client.connect();
        } catch (RuntimeException ex) {
            outcome = "failure";
            throw ex;
        } finally {
            Timer.builder("nosql.connection.establish.duration")
                    .tags("engine", "redis", "outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry)
                    .record(System.nanoTime() - started, TimeUnit.NANOSECONDS);
        }
    }
}
~~~

Hàm này đo **thời gian trả về của lời gọi connect đồng bộ**, bao gồm các bước mà Lettuce thực hiện trong lời gọi đó. Nó không tách riêng DNS, TCP và TLS; nếu cần phân rã, dùng sự kiện kết nối, tracing mạng hoặc metric do thư viện cung cấp. Sau khi tạo, nên **tái sử dụng và đóng connection theo vòng đời ứng dụng**, tránh mở một connection cho mỗi request chỉ để lấy số liệu. Code minh họa không thể hiện cấu hình retry, timeout, TLS hoặc cách quản lý vòng đời toàn bộ client.

## 3. Đo thời gian chờ tài nguyên

Thời gian chờ không chỉ nằm ở connection pool. Một operation có thể bị xếp hàng tại nhiều điểm:

- **HTTP worker / event loop:** request đã vào ứng dụng nhưng chưa được xử lý hoặc bị block event loop.
- **Executor/task queue:** một tác vụ đọc/ghi chờ thread Java hoặc giới hạn concurrency.
- **Connection pool:** driver đang đợi một connection khả dụng, hoặc đợi tạo kết nối mới.
- **In-flight limit / request throttler:** driver giới hạn số command đồng thời theo node/kênh.
- **Rate limiter và backpressure:** ứng dụng chủ động chờ để tránh quá tải.
- **Server side:** lệnh có thể đợi CPU, disk I/O, lock, scheduler, memory hoặc quorum/replica.

Mỗi điểm đợi cần có **hai mốc sự kiện**, chẳng hạn “checkout started” và “checkout completed/failed”. Lấy chênh lệch bằng đồng hồ monotonic như **System.nanoTime()** trong cùng tiến trình. Thời gian lấy resource phải ghi cả trường hợp timeout/thất bại; nếu chỉ ghi lần lấy thành công, biểu đồ p95 có thể trông tốt hơn thực tế đúng lúc pool bị nghẽn.

| Chỉ số nên có | Ý nghĩa khi đọc cùng nhau |
| --- | --- |
| **wait.duration** theo resource | p50/p95/p99 của thời gian chờ, tách kết quả |
| **waiters** | Số operation hiện đang chờ ở thời điểm lấy mẫu |
| **active/in_use và idle** | Mức sử dụng pool; pool hết idle cùng số waiters tăng là tín hiệu đáng chú ý |
| **configured.max / queue.capacity** | Giới hạn đặt ra, cần gắn cùng dashboard để biết đã chạm ngưỡng chưa |
| **timeout / reject / throttled rate** | Bao nhiêu yêu cầu không lấy được tài nguyên kịp thời |
| **in_flight** | Số command đang thực thi hoặc chờ phản hồi phía driver |

Ví dụ: active connections đạt tối đa, idle = 0, pool acquisition p95 tăng từ 2 ms lên 180 ms nhưng command round-trip vẫn ở mức 20 ms. Dữ liệu chỉ ra nghẽn chủ yếu ở **phía chờ connection**. Khi đó, phải kiểm tra số thao tác đồng thời, thời gian giữ connection, giới hạn pool và rò rỉ tài nguyên; thêm index vào database khó xử lý trực tiếp điểm nghẽn này.

Không nên mặc định tăng pool size. Nếu server đã bão hòa, nhiều connection hơn có thể làm tăng contention và p99. Cần kiểm chứng bottleneck bằng biểu đồ concurrency, queue, thời gian command và tài nguyên database.

### Với API bất đồng bộ (async/reactive)

Vòng đời đo phải bám theo **kết quả hoàn tất**, không chỉ đo thời gian tạo Future/Publisher:

~~~text
Sai:   start → gọi repository.findAsync() → nhận Future → stop
Đúng:  start → gọi repository.findAsync() → Future hoàn tất/lỗi → stop

Sai:   start → tạo Publisher → stop
Đúng:  start khi subscribe → stream nhận kết quả cuối/error/cancel → stop
~~~

Hãy thống nhất quy ước: với dữ liệu streaming, đo **time to first item** và **time to completion** riêng. Việc hủy subscribe cần phân loại riêng với lỗi. Ngoài ra, một request có thể hoàn tất sau nhiều lần retry; cần đo tổng thời gian **logical request** và số lần **attempt** để phát hiện tải khuếch đại.

## 4. Ghi nhận thời gian thực thi thao tác: client nhìn thấy gì, server nhìn thấy gì?

Trong mọi hệ quản trị NoSQL, độ trễ phía client thường dài hơn hoặc khác độ trễ server vì còn network, serialization, queue, backpressure, xử lý kết quả và retry. Cần chỉ rõ metric nào là **command RTT**, metric nào là **server execution**.

| Nguồn tín hiệu | Phạm vi quan sát | Cách dùng đúng |
| --- | --- | --- |
| **Timer quanh lời gọi Java** | Tổng thời gian lời gọi driver đã bọc, thường gồm acquisition, network, decode | Đo trải nghiệm từ repository; tách từng thao tác nghiệp vụ |
| **Driver command/request listener hoặc metric** | Thời gian một command/attempt hoặc chờ pool, tùy API driver | Xem chi tiết driver; kiểm tra mốc bắt đầu/kết thúc của thư viện |
| **Server metric/profiler/log** | Thực thi trong engine, CPU/I/O/lock/index/replication | Phân biệt chậm do database với chờ bên client |
| **Distributed tracing** | Quan hệ nhân quả giữa HTTP, repository, cache, DB và retry | Truy vết request chậm, với chú ý clock và sampling |

Một số điểm riêng cho từng engine:

**MongoDB**

- Driver Java có **command monitoring** và **connection pool monitoring** để theo dõi lệnh và sự kiện checkout. Chú ý event command có thể không bao quát thời gian chờ trong pool.
- Metric server như số connection, số operation, ticket/queue, I/O; profiler và explain giúp điều tra truy vấn chậm, nhưng profiler có chi phí nên phải chọn lọc khi dùng ở production.
- Độ trễ với read preference, read/write concern, retry và việc chọn node trong replica set cần phân tích theo cấu hình thực tế. Không đánh đồng thời gian thực thi trên primary với tổng thời gian client chờ đủ điều kiện write concern.

**Redis**

- Quan sát thời gian trả lời command từ Lettuce/Jedis (nếu driver phát metric), event loop, reconnect, pool (nếu bật) và độ trễ network.
- Đọc thêm CPU, memory, eviction, expired keys, blocked clients, slow commands và latency events phía Redis. Redis server báo command nhanh không có nghĩa Java không chờ event loop hoặc network.
- Với pipeline/batch, phân biệt thời gian **cả batch** và thời gian từng command; tổng latency batch không bằng tổng RTT của từng lệnh do các lệnh có thể gửi nối tiếp mà không chờ từng phản hồi.

**Cassandra**

- Driver Java thường có metric theo request/node, in-flight requests, connection và lỗi; kiểm tra request throttler, timeout, speculative execution và số lần retry.
- Kết quả còn chịu ảnh hưởng consistency level, coordinator, phân bố partition, compaction, tombstone và repair. Không quy thời gian chờ nhiều replica thành chi phí của riêng một node.
- Khi có speculative execution, một logical read có thể tạo nhiều attempt; phải liên hệ attempt với cùng request logic để tính đúng tỷ lệ lỗi và thời gian quan sát được.

**Neo4j**

- Đo acquisition của connection trong Bolt driver, thời gian bắt đầu session/transaction và thời gian query đến khi tiêu thụ kết quả.
- Với kết quả dạng stream, **thời gian lấy record đầu tiên** khác **thời gian consume hết records**. Chỉ gọi run() nhưng chưa consume result có thể bỏ sót phần lớn thời gian truy xuất.
- Dùng query log, execution plan hoặc PROFILE trong môi trường thích hợp để xem scan, traversal, index và db hits. Kế hoạch truy vấn phải được xem cùng kích thước graph và độ phân nhánh.

Không coi tên metric ở bảng này là một API chung cho cả bốn driver: từng thư viện và phiên bản có callback, tên và phạm vi timing riêng. Khi thiết kế adapter quan sát, ghi kèm **nguồn và định nghĩa của từng metric** để đội vận hành biết chính xác nó chứa những pha nào.

## 5. Thiết kế metric theo nguyên tắc đo có thể đối chiếu

Một bộ metric tối thiểu có thể chuẩn hóa tại lớp quan sát của ứng dụng:

| Metric nội bộ gợi ý | Type | Tag nên dùng (giá trị hữu hạn) |
| --- | --- | --- |
| **nosql.phase.duration** | Histogram/Timer | engine, operation, phase, outcome |
| **nosql.operations.total** | Counter | engine, operation, outcome |
| **nosql.attempts.total** | Counter | engine, operation, result |
| **nosql.pool.in_use** | Gauge | engine, pool |
| **nosql.pool.waiters** | Gauge | engine, pool |
| **nosql.pool.acquire.failures** | Counter | engine, reason |
| **nosql.connection.reconnects** | Counter | engine, reason |
| **nosql.operation.in_flight** | Gauge | engine, operation |

Ví dụ danh sách phase ổn định: **connection_establish**, **pool_acquire**, **driver_call**, **command_roundtrip**, **server_execution**. Chỉ phát phase có ranh giới quan sát được; **server_execution** không được suy ra bằng cách lấy driver_call trừ pool_acquire vì còn nhiều thành phần và khả năng chồng lấn.

Nên giữ tối thiểu các quy ước sau:

1. **Đơn vị:** Timer đo bằng nano/giây và exporter quy đổi nhất quán; dashboard hiển thị ms, không cộng lẫn đơn vị.
2. **Outcome:** success, failure, timeout, cancel nếu API phân biệt được; xem timeout là một kết quả đo, không âm thầm bỏ khỏi histogram.
3. **Phân loại operation:** chọn các nhãn có hạn như find_by_id, upsert_item, get_cache, traverse_2_hops thay vì dùng text query đầy đủ.
4. **Histogram:** bật bucket phù hợp với mục tiêu p95/p99/SLO để tổng hợp theo instance. Muốn p99 chung, gộp histogram cùng loại trước khi tính; không lấy trung bình p99 riêng lẻ.
5. **Cardinality và bảo mật:** không đưa user ID, khóa Redis, product ID, token, raw SQL/Cypher/JSON payload hay chi tiết dữ liệu nhạy cảm vào nhãn metric. Trace/log chỉ giữ dữ liệu cần thiết và áp dụng redaction.
6. **Đo đối xứng:** cùng định nghĩa mốc thời gian trên các môi trường; theo dõi phiên bản driver, cấu hình pool, retry và concurrency khi so sánh giữa các lần triển khai.

### Ví dụ đo lời gọi driver bằng Micrometer

Lớp hỗ trợ sau ghi thời gian **lời gọi driver đồng bộ** (driver_call); nó không tự khẳng định đây là thời gian thực thi database:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class NoSqlPhaseProbe {
    private final MeterRegistry registry;

    public NoSqlPhaseProbe(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T timeDriverCall(
            String engine, String operation, Supplier<T> work) {
        long started = System.nanoTime();
        String outcome = "success";
        try {
            return work.get();
        } catch (RuntimeException ex) {
            outcome = "failure";
            throw ex;
        } finally {
            Timer.builder("nosql.phase.duration")
                    .description("Duration of an observed NoSQL phase")
                    .tags("engine", engine,
                          "operation", operation,
                          "phase", "driver_call",
                          "outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry)
                    .record(System.nanoTime() - started,
                            TimeUnit.NANOSECONDS);
        }
    }
}
~~~

Gọi tại repository MongoDB:

~~~java
Document doc = probe.timeDriverCall(
    "mongodb",
    "find_by_id",
    () -> collection.find(Filters.eq("_id", productId)).first()
);
~~~

Chú ý việc **truy cập first()** mới khiến lệnh tìm kiếm đồng bộ thực thi. Với thao tác trả về nhiều bản ghi qua cursor, nếu muốn đo **thời gian đọc hết**, phải đặt mốc kết thúc sau khi đã consume cursor và đóng tài nguyên. Với CompletableFuture hoặc reactive publisher, cần ghi khi terminal signal/future hoàn tất; chỉ dùng Supplier như trên cho lời gọi đồng bộ.

Để đo riêng pool_acquire, hãy bổ sung listener/hook đúng API của driver tại sự kiện **checkout bắt đầu** và **checkout hoàn thành/thất bại**, lưu mốc bằng nanoTime và ghi histogram khi kết thúc. Không suy ra pool wait bằng cách đo hết lời gọi repository. Nếu driver không cung cấp hook cần thiết, ghi rõ **chưa đo trực tiếp được** và dùng các tín hiệu gián tiếp (waiters, số connection, timeout) thay vì đặt nhãn sai.

### Query Prometheus tham khảo

Giả sử metric **nosql.phase.duration** được Micrometer export thành histogram Prometheus **nosql_phase_duration_seconds_bucket** cùng các tag trên:

~~~promql
# p95 thời gian lời gọi driver theo engine/operation (đơn vị giây).
histogram_quantile(
  0.95,
  sum by (le, engine, operation) (
    rate(nosql_phase_duration_seconds_bucket{
      phase="driver_call",outcome="success"
    }[5m])
  )
)

# p99 thời gian chờ lấy kết nối, chỉ khi có instrumentation phase này.
histogram_quantile(
  0.99,
  sum by (le, engine, operation) (
    rate(nosql_phase_duration_seconds_bucket{
      phase="pool_acquire"
    }[5m])
  )
)

# Tần suất lỗi của driver_call mỗi giây.
sum by (engine, operation) (
  rate(nosql_phase_duration_seconds_count{
    phase="driver_call",outcome="failure"
  }[5m])
)
~~~

Khi muốn theo dõi tỷ lệ lỗi, lấy số lần lỗi chia tổng số lần có kết quả trong cùng loại operation và cùng cửa sổ. Nếu timeout/cancel được tách thành outcome riêng thì đưa chúng vào tử số theo định nghĩa SLO. Tránh dùng số lượng lệnh retry phía database làm mẫu số cho tỷ lệ lỗi của một HTTP request.

## 6. Kết hợp metric, trace và log để tìm đúng điểm chờ

Metric cho biết **xu hướng và phân bố**; trace trả lời **request cụ thể đã đi qua bước nào**; log giải thích lỗi hoặc thay đổi cấu hình. Một trace minh họa:

~~~text
trace_id=abc...   HTTP GET /products/{id}         410 ms
                  ├─ auth/business logic           15 ms
                  └─ product_repository            374 ms
                     ├─ pool_acquire              230 ms
                     └─ mongo command RTT         128 ms
                  serialize/response                21 ms
~~~

Đây là những span minh họa có thứ tự tuần tự; tổng thời gian của span cha có thể khác tổng span con vì còn công việc không được gắn span. Trong ứng dụng async, các span có thể chạy song song hoặc chồng lấn. Trace ID giúp liên kết thay vì lấy các p95 trên dashboard cộng lại.

Một quy trình điều tra khả thi:

1. Bắt đầu từ API SLO và tỷ lệ lỗi: request nào bị ảnh hưởng, trong khoảng thời gian nào?
2. Tách operation (GET cache, find MongoDB, update Cassandra, traversal Neo4j...), node và kết quả; so p50/p95/p99 qua cùng cửa sổ.
3. Kiểm tra pool_acquire, queue depth, active/idle/in-flight, retry và timeout cùng thời điểm. Sử dụng trace chậm để xác định giai đoạn nào kéo dài.
4. Đối chiếu command RTT với server-side execution, CPU/IOPS, cache hit, GC, network và tác vụ nền (compaction, snapshot, checkpoint...).
5. Đặt giả thuyết, thay **một yếu tố**, đo lại bằng workload tương đương rồi xác nhận hoặc bác bỏ giả thuyết.

**Không dùng timestamp tuyệt đối giữa hai máy làm phép đo latency chính xác** nếu chưa kiểm soát đồng bộ đồng hồ. Tốt nhất đo duration bằng đồng hồ monotonic trong cùng tiến trình; khi so trace trên nhiều host, sử dụng đồng bộ thời gian và hiểu khả năng sai lệch clock.

### Quy định log để có bằng chứng điều tra

Một bản ghi sự kiện nên chứa: timestamp, service, environment, trace_id/span_id, engine, operation, outcome/error category, duration_ms và một ID cấu hình phiên bản nếu phù hợp. Ghi ngắn gọn lý do failure như pool_timeout, query_timeout, network_reset, authentication_failed; ưu tiên mã lỗi ổn định để có thể thống kê.

Chỉ nên log chi tiết ở các request chậm hoặc khi có lỗi theo ngưỡng/sampling, bởi log mỗi command ở tải lớn tạo thêm I/O và có thể khiến số đo bị chính hệ thống quan sát ảnh hưởng. Không log credential, token, giá trị dữ liệu nhạy cảm, raw document hoặc toàn bộ nội dung query không được kiểm soát.

## 7. Phân tích các tình huống vận hành

| Triệu chứng | Cách kiểm tra | Hướng xử lý có cơ sở |
| --- | --- | --- |
| pool_acquire p95 tăng, command RTT ổn định | Pool in_use gần max, waiters/timeout tăng | Kiểm tra khả năng trả connection, concurrency, timeout và số connection phù hợp |
| connection_establish p99 tăng đột biến | Reconnect, DNS, TLS, handshake/auth failures, network loss | So event kết nối với thay đổi DNS, chứng chỉ, firewall, node restart |
| driver_call chậm nhưng server execution thấp | Pool wait, request queue, client GC/event loop, network, decode | So trace và metric tại client; kiểm tra saturation ở app |
| server execution và command RTT cùng tăng | CPU, cache miss, disk I/O, lock, index, query plan, compaction | Phân tích metric/truy vấn của engine và dữ liệu đang truy cập |
| logical request chậm, attempt count tăng | Retry, failover, speculative execution | Xem retry budget, idempotency, topology và phân biệt attempt với logical operation |
| p99 tăng nhưng p50 gần như không đổi | Chỉ một phần key/partition/traversal bị nóng; GC/tác vụ nền | Phân nhóm workload, xem hot key, phân bố partition và đồ thị thời gian |
| throughput giảm dù pool còn rảnh | Server hoặc network giới hạn; client throttler, event loop nghẽn | So offered rate, completed rate, in-flight, reject, CPU/I/O, network |

Ví dụ vận hành: sau khi triển khai bản Java mới, API GET có p95 tăng từ 90 ms lên 360 ms. Dashboard cho thấy pool_acquire p95 tăng từ 4 ms lên 210 ms, trong khi MongoDB command RTT p95 chỉ tăng từ 30 ms lên 35 ms. Nhóm có thể khoanh vùng việc dùng pool hoặc cách giữ connection/cursor; kiểm tra thay đổi mã truy cập và số request đồng thời. Nếu chỉ nhìn thời gian query server 35 ms, nhóm sẽ bỏ sót nguyên nhân quan trọng.

Một ví dụ khác: Redis báo xử lý lệnh nhanh nhưng client command latency tăng sau khi event loop bị chặn bởi tác vụ CPU. Cần quan sát độ trễ event loop, saturation ở ứng dụng và network trước khi kết luận Redis thiếu tài nguyên.

## 8. Thiết lập dashboard và cảnh báo khả dụng

Để vận hành được, không nên hiển thị mỗi một biểu đồ latency tổng. Một dashboard gọn có thể chia làm bốn nhóm tín hiệu:

1. **Kết quả người dùng:** API requests/s, latency p50/p95/p99, error/timeout rate, lượng request đang xử lý.
2. **Chờ trong ứng dụng:** executor queue wait, số task chờ, pool acquisition p95/p99, in_use/idle/waiters, throttling/rejection.
3. **Lệnh tới NoSQL:** driver_call và command RTT theo engine/operation, success/failure, attempts per logical operation.
4. **Tài nguyên và độ khỏe engine:** CPU/RAM, GC, network, disk I/O, hit/miss, connection count, topology/replica status và các chỉ số chuyên biệt từng engine.

Đặt cùng trục thời gian và cùng cửa sổ tính (ví dụ rolling 5 phút) để so sánh. Cảnh báo tốt nên gắn với **ngưỡng có ý nghĩa vận hành**, không chọn một con số chung cho tất cả kho dữ liệu:

- **Ảnh hưởng người dùng:** p95/p99 vượt SLO, error budget bị tiêu hao nhanh hoặc timeout rate tăng.
- **Nguy cơ nghẽn:** pool waiters tăng bền vững cùng pool acquisition p95 tăng; timeout/rejection xảy ra.
- **Rủi ro mất kết nối:** reconnect/failures vượt baseline, tỷ lệ tạo connection mới tăng bất thường.
- **Nguy cơ khuếch đại tải:** attempts/logical request tăng và throughput thành công giảm.

Ví dụ minh họa: cảnh báo khi p95 pool_acquire lớn hơn 80 ms liên tục 5 phút **và** waiters lớn hơn 0 trong cùng thời gian. Ngưỡng 80 ms chỉ phù hợp nếu ngân sách latency thực sự dành cho pool cho phép; cần hiệu chỉnh theo SLO và số liệu baseline của từng hệ thống. Đối với retry, cần theo dõi cả tốc độ thành công và lỗi để tránh việc retry che lấp sự cố.

## 9. Bài thực hành: xác định giai đoạn gây chậm cho ứng dụng Java

**Bối cảnh:** dịch vụ Java truy cập Redis để đọc cache, truy vấn MongoDB khi cache miss và cập nhật một document khi ghi. Mục tiêu là phân biệt **chờ lấy tài nguyên**, **tạo connection mới** và **thời gian thực hiện lệnh** khi tải tăng.

**Chuẩn bị:** một bộ dữ liệu mẫu có phân bố hot/cold, số key và kích cỡ document rõ ràng; pool/timeout cố định; dashboard Micrometer–Prometheus hoặc hệ thống metric tương đương; tracing có lấy mẫu; công cụ tạo tải đặt riêng. Không đưa dữ liệu sản xuất nhạy cảm vào phép thử.

**Tiến hành:**

1. Vẽ đường đi của một request GET và một request UPDATE. Định nghĩa rõ mốc bắt đầu/kết thúc của HTTP, driver_call, pool_acquire, command RTT và connection_establish. Đánh dấu metric nào **chưa có hook đo trực tiếp**.
2. Gắn Timer quanh lời gọi đồng bộ và listener của driver cho các sự kiện connection/pool/command mà thư viện hỗ trợ. Với Redis dùng connection chia sẻ, không tự gán một bước pool checkout cho mỗi GET.
3. Tạo tải theo từng nấc, mỗi nấc đủ thời gian quan sát; thu offered/completed rate, p50/p95/p99, timeout, pool in_use/waiters, CPU, I/O và reconnect. Lưu cùng mã phiên bản ứng dụng và cấu hình.
4. Tăng concurrency hoặc giới hạn pool **trong môi trường thử nghiệm** để tạo tình huống acquisition chậm. Sau đó kiểm tra một tình huống network hoặc DB xử lý chậm bằng kịch bản phù hợp. Quan sát xem metric nào biến đổi.
5. Lấy ít nhất một trace chậm và phân tích: thời gian nằm ở giai đoạn nào, sự kiện client/server có khớp nhau không, retry có xảy ra không? Đưa ra thay đổi kỹ thuật và đo lại dưới cùng workload.

Ví dụ bảng ghi kết quả cho một lượt thực hành:

| Điều kiện | API p95 | Pool acquire p95 | Command RTT p95 | Tỷ lệ timeout | Kết luận |
| --- | ---: | ---: | ---: | ---: | --- |
| Tải nền | 85 ms | 3 ms | 28 ms | 0,0% | Chưa có dấu hiệu nghẽn |
| Tải cao, pool thiếu | 310 ms | 190 ms | 31 ms | 0,8% | Chờ connection là nghi vấn chính |
| Query chậm theo dữ liệu | 420 ms | 4 ms | 340 ms | 0,6% | Điều tra index/engine/network |

**Các số trên hoàn toàn minh họa.** Không cộng ba cột p95 để suy ra p95 API. Kết quả thật phải có biểu đồ theo thời gian, định nghĩa từng mốc và bằng chứng chỉ ra vì sao một giả thuyết có thể được chấp nhận.

**Sản phẩm đầu ra:** một sơ đồ các mốc timing, bảng metric có tên/đơn vị/tags/nguồn, dashboard đo được cả success lẫn timeout, một trace minh họa và biên bản phân tích điểm nghẽn với kết quả trước/sau.

### Câu hỏi tự kiểm tra

1. Vì sao đo thời gian constructor của MongoClient/RedisClient không đủ để kết luận thời gian TCP connect?
2. Khi pool acquisition p95 tăng mạnh mà command RTT không đổi, bạn kiểm tra thêm những metric nào?
3. Trên một kết nối Lettuce multiplexed, tại sao không nên gắn nhãn pool wait cho mỗi Redis GET?
4. Vì sao một câu query server thực thi 10 ms vẫn có thể khiến HTTP request mất 400 ms?
5. Khi xử lý Neo4j Result hoặc Cassandra/Reactive stream, cần đặt mốc hoàn tất ở đâu?
6. Vì sao không thể cộng p99 pool_acquire và p99 command RTT để suy ra p99 của lời gọi repository?

Khả năng quan sát vận hành có giá trị khi mỗi số đo trả lời được câu hỏi **thời gian bắt đầu ở đâu, kết thúc ở đâu, thuộc request/attempt nào và ghi nhận tại lớp nào**. Giữ những ranh giới này rõ ràng giúp kỹ sư Java phân biệt nghẽn ở ứng dụng, connection pool, network hay chính MongoDB, Redis, Cassandra và Neo4j, từ đó sửa đúng thành phần và xác minh hiệu quả bằng phép đo lặp lại.
