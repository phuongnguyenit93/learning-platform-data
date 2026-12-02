# Đo tải khi có timeout, retry hoặc một phần nút không sẵn sàng

## 1. Vì sao phép đo tải bình thường chưa đủ?

Một ứng dụng Java có thể phục vụ 1.000 request/giây khi tất cả nút NoSQL hoạt động, nhưng sụt hiệu năng đột ngột khi chỉ một nút bị chậm hoặc mất kết nối. Khi đó, thời gian chờ của driver, bộ kết nối, cơ chế chọn nút và các lần thử lại (retry) cùng tác động lên hệ thống. Request đang chờ lâu có thể giữ thread, kết nối hoặc bộ nhớ; request được thử lại lại tạo thêm tải cho các nút còn hoạt động.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, cần hiểu cách ứng dụng Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph) khi hệ thống vận hành ở trạng thái suy giảm. Mục tiêu của bài là **đo được hiệu năng, mức sẵn sàng và độ đúng dữ liệu dưới lỗi có kiểm soát**, từ đó chọn timeout, retry và cơ chế phân tải phù hợp.

Ba tình huống trung tâm:

- **Timeout**: một công đoạn vượt ngưỡng chờ, ứng dụng không nhận được kết quả đúng hạn. Timeout tại client không chứng minh rằng database chưa thực hiện thao tác.
- **Retry**: ứng dụng hoặc driver gửi thêm lần thử sau lỗi được xem là tạm thời. Retry có thể cứu request nhưng cũng làm khuếch đại lưu lượng và lặp tác dụng phụ.
- **Một phần nút không sẵn sàng (partial unavailability)**: một hoặc một số replica, shard, coordinator hay nút định tuyến không đáp ứng, trong khi phần còn lại vẫn có khả năng phục vụ một số truy vấn.

Một bài đo tải có giá trị phải trả lời đồng thời: **người dùng còn nhận kết quả đúng hạn không, hệ thống còn xử lý được bao nhiêu công việc hữu ích, dữ liệu có đúng không, và thời gian phục hồi sau lỗi là bao lâu?**

## 2. Xác định chính xác lỗi được thử nghiệm

Không gộp mọi dạng suy giảm vào nhãn "node down". Các kiểu lỗi có hành vi khác nhau.

| Loại lỗi | Dấu hiệu quan sát | Điều cần xác minh |
|---|---|---|
| Node dừng hẳn (*fail-stop*) | Mất kết nối hoặc topology thay đổi | Driver phát hiện lỗi và chọn nút thay thế trong bao lâu? |
| Node vẫn sống nhưng rất chậm | Request treo đến timeout, hàng đợi tăng | Deadline và pool có ngăn giữ tài nguyên quá lâu không? |
| Tăng độ trễ mạng | p95/p99 tăng, RTT dao động | Retry có bị kích hoạt quá sớm, gây tải phụ không? |
| Mất gói/kết nối chập chờn | Timeout xen kẽ kết quả thành công | Retry có phân loại đúng lỗi tạm thời không? |
| Mất kết nối giữa một phần các nút | Một số replica/shard không liên lạc | Read/write consistency và khả năng quorum thay đổi thế nào? |
| Primary/leader thay đổi | Ghi bị gián đoạn ngắn, định tuyến lại | Client có cập nhật topology và giới hạn retry hợp lý không? |
| Quá tải thay vì lỗi mạng | Pool cạn, hàng đợi dài, timeout | Retry có biến nghẽn tạm thời thành nghẽn kéo dài không? |

**Phân biệt lỗi chậm với lỗi ngắt kết nối.** Lỗi ngắt ngay có thể trả lỗi nhanh; node chậm thường nguy hiểm hơn vì request giữ tài nguyên đến khi timeout. Một phép thử chỉ dùng lệnh dừng node có thể bỏ sót vấn đề này.

Cần mô tả sự cố bằng thông số tái lập được: nút hoặc vùng lỗi, dịch vụ bị ảnh hưởng, xác suất lỗi, độ trễ thêm, tỷ lệ mất gói, thời điểm bắt đầu/kết thúc, cơ chế khôi phục. Phân biệt lỗi ở đường **client → database** với lỗi **database node → node** vì hậu quả về nhất quán và bầu chọn có thể khác nhau.

## 3. Phân biệt request logic và lần thử vật lý

Một API request từ người dùng là **một logical operation**. Tầng HTTP client, Java service, thư viện resilience và driver database có thể sinh ra nhiều **physical attempts**.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Java API
    participant D as NoSQL driver
    participant N1 as Node 1
    participant N2 as Node 2
    U->>A: GET /orders (1 logical request)
    A->>D: Read
    D->>N1: Attempt 1
    N1--xD: Timeout
    D->>N2: Attempt 2
    N2-->>D: Success
    D-->>A: Result
    A-->>U: 200 OK
```

Ví dụ, hệ thống nhận **200 logical request/giây**. Giả sử 25% request gặp lỗi ở lần đầu và được thử lại đúng một lần, không có thử lại thêm:

- Lần thử ban đầu: 200 attempts/giây.
- Lần thử bổ sung: 50 attempts/giây.
- Tổng: **250 attempts/giây**, tức tăng 25% tải lên đường database.
- **Retry amplification = 250 / 200 = 1,25**.

Nếu driver tự retry, service lại retry và upstream gateway cũng retry, tổng số lần thử tối đa có thể nhân lên. Ví dụ ba tầng đều cho phép tối đa ba lần thử (bao gồm lần đầu) có thể dẫn tới tới **27 lần thử ở tầng trong cùng** cho một thao tác logic trong trường hợp xấu nhất, tùy cách lồng nhau. Không lấy số lần thử từ một tầng để suy rằng đó là tổng thử lại của toàn hệ thống.

### Các chỉ số bắt buộc tách riêng

| Chỉ số | Cách hiểu |
|---|---|
| `logical_requests_total` | Tổng số thao tác người dùng yêu cầu |
| `logical_success_total` | Số thao tác hoàn tất đúng, đúng hạn, theo hợp đồng API |
| `logical_failure_total` | Số thao tác trả lỗi, timeout hoặc vượt deadline |
| `db_attempts_total` | Tổng số lần gửi thao tác thực tế tới database |
| `db_retry_total` | Số lần thử lại; phân tách theo lý do |
| `db_attempt_duration` | Độ trễ từng attempt, gồm các attempt thất bại |
| `api_request_duration` | Độ trễ đầu-cuối của một logical request |
| `inflight_requests` / `pool_pending` | Request đang chờ và hàng đợi kết nối |
| `duplicate_effect_total` | Các tác dụng phụ trùng được phát hiện trong phép thử ghi |

Từ đó tính:

```text
Logical success rate = logical_success_total / logical_requests_total
Goodput              = logical_success_total / thời gian đo (giây)
Retry amplification  = db_attempts_total / logical_requests_total
Error rate           = logical_failure_total / logical_requests_total
```

**Throughput vật lý cao không đồng nghĩa hiệu năng tốt.** Nếu database đang thực hiện 500 attempts/giây nhưng chỉ hoàn tất 100 thao tác logic hữu ích, hệ thống đang dành phần lớn năng lực cho retry.

## 4. Đặt mục tiêu đo và tiêu chí thành công trước khi chạy

Chọn **SLO của nghiệp vụ** làm tiêu chuẩn rồi biến thành ngưỡng quan sát. Ví dụ minh họa cho API đọc đơn hàng (ngưỡng thực tế phải được chủ sản phẩm chấp thuận):

| Thuộc tính | Mục tiêu thử nghiệm ví dụ |
|---|---|
| Tải đưa vào | 120 logical requests/giây, giữ ổn định khi tiêm lỗi |
| Latency | p95 đầu-cuối dưới 800 ms khi hệ thống suy giảm cho phép |
| Deadline | Mỗi request phải kết thúc trong 1.500 ms |
| Tỷ lệ thành công | Ít nhất 99% trong cửa sổ đo định nghĩa trước |
| Retry amplification | Không quá 1,30 ở kịch bản lỗi cho phép |
| Recovery | Sau khi lỗi được gỡ, p95 và goodput trở về vùng baseline trong 2 phút |
| Độ đúng | Không có kết quả sai tenant, sai điều kiện lọc hoặc ghi trùng |

Các giá trị trên chỉ là **tiêu chí minh họa để thiết kế thí nghiệm**, không phải SLO chung cho mọi hệ NoSQL. Ví dụ, một trường hợp mất quorum có thể không thể đáp ứng mục tiêu ghi; khi đó phải ghi nhận chính xác giới hạn kiến trúc, thay vì xem phép thử thất bại đơn thuần do cấu hình timeout.

Xác định rõ cửa sổ tính SLO: baseline, thời gian phát hiện lỗi, giai đoạn lỗi ổn định và giai đoạn phục hồi. Việc trộn tất cả vào một giá trị trung bình làm che mất khoảng thời gian người dùng bị ảnh hưởng.

## 5. Thiết kế phép thử tải có lỗi theo từng giai đoạn

Giữ **cùng loại truy vấn, dữ liệu, phân phối key/partition, độ đồng thời và tốc độ yêu cầu đưa vào** để so sánh nguyên nhân.

| Giai đoạn | Ví dụ thời lượng | Thao tác | Dữ liệu cần thu |
|---|---:|---|---|
| Warm-up | 3 phút | Làm nóng pool/JIT/cache | Không dùng để kết luận SLO |
| Baseline | 2 phút | Mọi nút bình thường | p50/p95/p99, goodput, CPU, bytes, pool |
| Fault onset | 30–60 giây đầu | Bắt đầu gây lỗi một nút/đường mạng | Time to detect, lỗi đột biến, queue growth |
| Degraded steady state | 3 phút | Giữ tình trạng lỗi | Throughput hữu ích, retry, timeout, consistency |
| Recovery | 5 phút | Gỡ lỗi/khởi động lại nút | Time to recover, backlog, topology, trễ sau sự cố |

Thời lượng là ví dụ. Với hệ thống có election hoặc rebalance kéo dài, cần mở rộng cửa sổ để quan sát đầy đủ; không cắt phép thử ngay khi nút vừa trở lại trạng thái *healthy*.

Một ma trận thử nghiệm cơ bản:

1. **T0 – Không lỗi:** xác định baseline tại nhiều mức tải, gồm tải dưới ngưỡng và gần ngưỡng vận hành.
2. **T1 – Node trả lời chậm:** cộng thêm 100–500 ms trên một đường kết nối; đo p95/p99 và mức giữ pool.
3. **T2 – Timeout xen kẽ:** một tỷ lệ request bị trễ quá ngưỡng timeout; xem retry và jitter có làm dồn tải không.
4. **T3 – Dừng một node:** đo driver phát hiện topology, cơ chế routing và suy giảm năng lực.
5. **T4 – Mất liên lạc một phần:** đo ảnh hưởng theo quorum/replica/partition/shard; cần nhận biết các phần dữ liệu vẫn truy cập được.
6. **T5 – Phục hồi:** theo dõi khả năng nhận tải, backfill/rebalance, độ trễ và lỗi sau khi node trở lại.
7. **T6 – Tải lớn hơn khi đang lỗi:** xác định ngưỡng suy sụp và mức chặn request cần thiết, không chỉ thử tải thông thường.

Chỉ chạy fault injection trong môi trường thử nghiệm được phép, có khả năng cô lập và khôi phục. Ghi dấu mốc tiêm/gỡ lỗi vào log và biểu đồ để đối chiếu với các chỉ số.

### 5.1. Tải đưa vào khác tải xử lý được

Với mô hình **closed-loop**, một nhóm người dùng ảo gửi request tiếp theo sau khi request trước hoàn tất. Khi latency tăng, tốc độ request thực tế thường giảm; biểu đồ có thể trông ổn chỉ vì hệ thống nhận ít việc hơn.

Với mô hình **open-loop** hoặc *constant arrival rate*, công cụ tạo tải theo tốc độ đã đặt ngay cả khi request chậm. Cách này bộc lộ rõ queueing và điểm nghẽn hơn, nhưng phải xác minh **load generator thật sự phát đủ tải**. Nếu generator thiếu CPU/VU, số iteration rơi rớt khiến phép thử không còn giữ được tải yêu cầu.

Nên đo cả **offered load** (request đã dự kiến/gửi đến) và **achieved goodput** (request thành công theo đúng SLO). Không chỉ đếm RPS từ server.

### 5.2. Tránh sai lệch do coordinated omission

Nếu công cụ tạo tải chờ request chậm hoàn tất rồi mới gửi request tiếp theo, các khoảng hệ thống bị đứng có thể thiếu mẫu. Vì vậy cần mô hình arrival rate phù hợp, ghi nhận request chưa gửi được, các request timeout và thời gian chờ trong hàng đợi. p95/p99 chỉ tính trên request thành công có thể trông rất đẹp trong khi phần lớn người dùng bị lỗi; luôn công bố **latency cùng success/error rate**.

## 6. Timeout phải được đặt theo ngân sách đầu-cuối

Một API Java thường có nhiều ngưỡng chờ khác nhau:

```text
Client/Gateway deadline
  └── Java API request budget
        ├── chờ thread / connection pool
        ├── driver chọn server / lấy connection
        ├── attempt database 1
        ├── backoff nếu retry
        └── attempt database 2...
```

Không được cộng các timeout độc lập đến mức vượt deadline của người dùng. Ví dụ, API có ngân sách 1,5 giây nhưng ba lần thử database mỗi lần tối đa 1 giây, cộng chờ pool và backoff, sẽ dễ trả lời quá muộn dù từng thành phần đều "đúng cấu hình".

Cách tính có thể bắt đầu từ:

```text
D_remaining = D_end_to_end - elapsed
T_attempt <= D_remaining - reserved_response_time
Σ(attempt_wait + backoff + queue_wait) <= total_request_budget
```

Trong Java, sử dụng đồng hồ đơn điệu như `System.nanoTime()` để theo dõi thời gian đã trôi; dùng timestamp tường minh cho log và phân tích sự cố. Driver cần được cấu hình timeout tương ứng với thời gian còn lại; phép kiểm tra deadline ở service không tự động ngắt một lệnh I/O đang treo.

Các loại timeout cần phân biệt:

- **Connect timeout**: chờ thiết lập kết nối mạng.
- **Server selection/routing timeout**: chờ chọn node có thể phục vụ thao tác.
- **Pool acquisition timeout**: chờ lấy connection khi pool đầy.
- **Socket/read/request timeout**: chờ dữ liệu phản hồi/hoàn tất thao tác từ server, tùy driver.
- **Database-side execution limit**: giới hạn thời gian xử lý ở server nếu hệ quản trị hỗ trợ.
- **End-to-end deadline**: toàn bộ thời gian user sẵn sàng chờ.

Các timeout trên không thay thế nhau. Ví dụ giảm connect timeout sẽ không xử lý một query chạy rất chậm trên connection đã được thiết lập.

## 7. Retry: chọn đúng thao tác, giới hạn đúng phạm vi

### 7.1. Phân loại kết quả trước khi thử lại

| Trường hợp | Retry? | Lý do |
|---|---|---|
| Đọc idempotent bị lỗi mạng tạm thời | Có thể | Thường an toàn về tác dụng phụ, nếu còn ngân sách thời gian |
| Thất bại khi chọn node trong failover | Có thể | Node mới có thể sẵn sàng sau cập nhật topology |
| Server báo đang quá tải/throttling | Có điều kiện | Phải tôn trọng backoff, Retry-After nếu giao thức có, và giới hạn tải |
| Sai cú pháp truy vấn/validation | Không | Gửi lại cùng request không tự sửa lỗi |
| Lỗi xác thực/phân quyền | Không | Không phải lỗi tạm thời cần retry |
| Ghi tăng số dư/đếm lượt không có idempotency | Không tự động | Có thể áp dụng tác dụng phụ hai lần |
| Client timeout sau khi gửi ghi nhưng chưa nhận ACK | Chỉ khi có cơ chế an toàn | Kết quả thực thi **không xác định**, có thể ghi đã thành công |

**Idempotent** nghĩa là thực hiện cùng thao tác nhiều lần có cùng kết quả dự kiến về trạng thái quan sát được. Thao tác `SET key value` thường phù hợp hơn `INCR key` hoặc "tạo thanh toán mới" khi retry; tuy nhiên cần xét thêm side effect, phiên bản dữ liệu và sự kiện phát sinh.

Với ghi quan trọng, cân nhắc **idempotency key**, khóa duy nhất, conditional write/CAS hoặc cơ chế giao dịch phù hợp. Nếu không xác định được kết quả ghi, phải đối soát bằng định danh nghiệp vụ thay vì gửi lại mù quáng.

### 7.2. Giới hạn retry budget và dùng backoff có jitter

Một chính sách hợp lý thường có:

- **Max attempts**: tổng số lượt gồm lần đầu; ví dụ 3 attempts nghĩa là tối đa 2 retries.
- **Deadline**: không thử lại khi thời gian còn lại không đủ cho một attempt hữu ích.
- **Exponential backoff có jitter**: tránh tất cả client cùng retry sau 100 ms.
- **Retry budget** theo tỷ lệ hoặc số lượng toàn hệ thống: ngăn retry ăn hết khả năng xử lý.
- **Circuit breaker/load shedding** nếu downstream hỏng kéo dài; bảo vệ pool và giới hạn lượng công việc vô ích.
- **Một nơi điều phối retry chính**, hoặc phân bổ rõ ngân sách giữa gateway, service và driver.

Circuit breaker không tự chữa lỗi; khi open nó chủ động từ chối để tránh tiếp tục dồn tải lên dependency. Trong giai đoạn hồi phục, cho phép một lượng probe kiểm soát trước khi mở tải dần. Thực tế phải đo số request bị từ chối và mức phục hồi, không chỉ giảm số timeout.

### 7.3. Ví dụ Java: đọc idempotent với deadline chung

Ví dụ dưới đây minh họa **chính sách ở tầng service**. Nó chỉ retry lỗi được caller phân loại là `TransientReadFailure`, dùng chung deadline và backoff có jitter. Hàm `readOnce` phải chuyển `remaining` thành timeout thật của driver; đây là điều kiện để deadline có hiệu lực.

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

@FunctionalInterface
interface TimedRead<T> {
    T readOnce(Duration remaining) throws Exception;
}

class TransientReadFailure extends Exception {
    TransientReadFailure(String message, Throwable cause) {
        super(message, cause);
    }
}

final class ReadRetry {
    static <T> T execute(
            TimedRead<T> read,
            Duration totalBudget,
            int maxAttempts) throws Exception {

        if (totalBudget.isZero() || totalBudget.isNegative()
                || maxAttempts < 1) {
            throw new IllegalArgumentException("Invalid retry policy");
        }

        long deadline = System.nanoTime() + totalBudget.toNanos();

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new TimeoutException("Request deadline exceeded");
            }

            try {
                // Driver phải dùng remaining để giới hạn I/O thực tế.
                return read.readOnce(Duration.ofNanos(remaining));
            } catch (TransientReadFailure transientError) {
                if (attempt == maxAttempts) {
                    throw transientError;
                }

                long timeLeft = deadline - System.nanoTime();
                if (timeLeft <= 0) {
                    throw new TimeoutException("Retry budget exhausted");
                }

                // Backoff tăng dần, trần 200 ms, full jitter.
                long capMs = Math.min(200L, 40L << Math.min(attempt - 1, 2));
                long capNs = Math.min(
                    TimeUnit.MILLISECONDS.toNanos(capMs), timeLeft);
                if (capNs <= 0) {
                    throw new TimeoutException("No time for retry");
                }
                long delayNs = ThreadLocalRandom.current()
                    .nextLong(capNs + 1);
                try {
                    TimeUnit.NANOSECONDS.sleep(delayNs);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }
        throw new IllegalStateException("Unreachable");
    }
}
```

Đây là mẫu giảng giải cơ chế, không phải thư viện resilience hoàn chỉnh. Cần thêm metrics, retry classification theo exception thật của driver, logging có correlation ID, giới hạn đồng thời và xử lý deadline ở tầng I/O. Nếu driver đã có retry policy, phải tính cả các attempt ẩn của driver vào ngân sách; không mặc nhiên bật retry ở cả hai tầng.

## 8. Đặc điểm của từng hệ NoSQL

### 8.1. MongoDB: server selection, failover và retryable writes

MongoDB replica set có **primary** và các secondary. Khi primary mất kết nối, thao tác ghi có thể gián đoạn trong thời gian phát hiện sự cố và bầu primary mới; truy vấn đọc phụ thuộc **read preference** đã chọn. Ở cấu hình sharded, một shard gặp sự cố có thể ảnh hưởng riêng những truy vấn chạm vào shard đó, dù các shard khác vẫn hoạt động.

Những điều cần đo:

- Thời gian driver tìm primary/nút phù hợp; số lỗi trong thời gian election.
- Ảnh hưởng của `serverSelectionTimeoutMS`, timeout kết nối và socket/request timeout.
- Số truy vấn đọc/ghi bị retry, số trả về sau deadline và độ trễ phục hồi sau khi primary mới sẵn sàng.
- Kết quả đọc khi thay đổi read preference/read concern; tránh mặc định coi đọc từ secondary là dữ liệu mới nhất.
- Chi phí của `writeConcern` khi số thành viên có thể xác nhận giảm; xét trường hợp không đạt yêu cầu ghi.

MongoDB hỗ trợ **retryable reads/writes** trong những điều kiện và kiểu thao tác nhất định, và driver có thể thực hiện retry. Không suy rằng mọi loại ghi hoặc toàn bộ workflow nhiều bước đều tự động idempotent. Với transaction nhiều thao tác, cần theo dõi nhãn lỗi và quy tắc retry của driver; callback bị chạy lại phải an toàn về side effect ngoài database.

Dùng các chỉ số từ driver pool, server selection, command events và metrics replica set. Với phép đo, phân biệt lỗi *không tìm được primary* với query chậm trên primary đã chọn.

### 8.2. Redis: timeout, promotion và vùng key bị ảnh hưởng

Redis thường xử lý thao tác nhanh, nhưng **một Redis node chậm**, pool bị nghẽn hoặc mạng rớt có thể tạo rất nhiều timeout ở ứng dụng. Cách failover phụ thuộc cấu hình Sentinel, Cluster, replication và client; không thể giả định bất kỳ bản sao nào cũng tự động thay thế node đã mất.

Trong Redis Cluster, từng key được ánh xạ tới **hash slot**. Khi node quản lý slot không sẵn sàng hoặc đang chuyển slot, chỉ một phần key có thể bị ảnh hưởng; client có thể phải xử lý định tuyến/redirect (ví dụ `MOVED` hoặc `ASK`) theo giao thức.

Cần đo:

- Tỷ lệ thao tác thành công theo nhóm key/hash slot; không chỉ tỷ lệ thành công chung.
- Thời gian client cập nhật topology/failover và số lần reconnect.
- Mức tăng độ trễ khi retry nhiều lần vào cùng node/slot.
- Tình huống kết quả ghi không rõ sau timeout: `INCR`, `LPUSH` hoặc lệnh có side effect có thể bị thực thi lặp.
- Ảnh hưởng của độ trễ replication và khả năng mất dữ liệu trong failover theo cấu hình thực tế.

Không dùng benchmark chỉ với `GET` trên một key để kết luận toàn bộ Redis Cluster còn hoạt động tốt khi một node lỗi. Nên phân phối key đều và kiểm tra thêm các hot key.

### 8.3. Cassandra: consistency level, coordinator và replica

Cassandra có nhiều bản sao của mỗi partition; một nút có thể là coordinator cho request. Khi replica chậm hoặc down, kết quả phụ thuộc **replication factor**, **consistency level**, trạng thái replica và cách driver chọn coordinator.

Ví dụ với RF=3:

- Với `LOCAL_ONE`, đọc/ghi có thể vẫn phục vụ khi ít nhất một replica phù hợp có thể xử lý, nhưng độ mới và tính nhất quán được đảm bảo khác với `LOCAL_QUORUM`.
- Với `LOCAL_QUORUM`, trong mô hình một data center với RF=3, cần phản hồi từ **2 replica** cho mức nhất quán đã yêu cầu. Nếu chỉ còn một replica phù hợp, truy vấn không thể đạt quorum.
- `LOCAL_QUORUM` trong hệ nhiều data center được đánh giá theo **local data center**; không suy diễn toàn bộ cluster là một nhóm replica duy nhất.

Cần phân biệt **read timeout**, **write timeout**, **unavailable** và **overloaded**, vì các lỗi mang ý nghĩa khác nhau. Retry policy và *speculative execution* có thể gửi thêm request cho coordinator khác, làm tăng tải. Chỉ áp dụng speculative execution cho thao tác mà driver xác định **idempotent** và khi phù hợp với mức tải/chi phí thực tế.

Theo dõi metrics driver (request latency, retry, pool), trạng thái node, tombstone, compaction, hinted handoff và các phân phối partition. Không suy rằng cấu hình page size lớn nhỏ là giải pháp cho lỗi quorum.

### 8.4. Neo4j: routing, leader switch và transaction retry

Với Neo4j cluster, route đến writer hoặc reader phù hợp ảnh hưởng đến khả năng phục vụ; khi writer/leader thay đổi, một số transaction đang chạy có thể thất bại tạm thời. Driver có thể cập nhật routing table và **managed transactions** có thể thử lại theo chính sách khi gặp lỗi transient.

Cần đo:

- Thời gian cập nhật routing và khôi phục ghi sau chuyển leader.
- Tỷ lệ read/write transaction lỗi theo từng loại truy vấn.
- Độ trễ của truy vấn đồ thị lớn khi một node thiếu hoặc các node còn lại phải gánh thêm tải.
- Số lần callback transaction được thực thi lại và các side effect bên ngoài callback.
- Tác động của bookmark/causal consistency hoặc cấu hình routing đọc tới độ mới kết quả.

Không đặt thao tác ngoài database có side effect không idempotent (gửi email, trừ tiền ở hệ khác) trực tiếp trong callback transaction có thể được driver chạy lại mà thiếu biện pháp chống lặp.

### 8.5. Bảng so sánh điều cần kiểm chứng

| Hệ | Đường ảnh hưởng chính khi một nút lỗi | Chỉ số/kiểm tra ưu tiên |
|---|---|---|
| MongoDB | Replica set election, primary selection, shard availability | Time to primary, selection errors, write concern, retry |
| Redis | Cluster slot ownership, reconnect, replica promotion | Lỗi theo slot, failover time, duplicate commands, replication lag |
| Cassandra | Coordinator/replica, consistency level, speculative attempt | Timeout/unavailable theo CL, retries, read/write p99 |
| Neo4j | Routing table, writer switch, transaction retry | Routing refresh, transient failures, transaction attempts |

## 9. Thử tải bằng k6 và phối hợp fault injection

Ví dụ sau tạo **120 GET request/giây theo lịch gửi**, trong 12 phút. Đây là kịch bản **read-only** cho API Java; công cụ fault injection chạy độc lập để tác động lên một node trong khoảng thời gian ghi rõ.

```javascript
import http from 'k6/http';
import { check } from 'k6';
import { Counter } from 'k6/metrics';

const logicalFailures = new Counter('logical_failures');

export const options = {
  scenarios: {
    orders_read: {
      executor: 'constant-arrival-rate',
      rate: 120,
      timeUnit: '1s',
      duration: '12m',
      preAllocatedVUs: 300,
      maxVUs: 600,
    },
  },
};

export default function () {
  const res = http.get(
    __ENV.API_URL + '/orders?limit=20',
    {
      timeout: '2s',
      tags: { operation: 'orders_read' },
    }
  );

  const ok = check(res, {
    'HTTP 200': (response) => response.status === 200,
  });

  if (!ok) logicalFailures.add(1);
}
```

Chạy ví dụ:

```bash
k6 run -e API_URL=http://localhost:8080 load-orders.js
```

K6 đo kết quả phía client của từng HTTP request. Nếu Java service tự retry database, **k6 không tự biết số database attempts**. Phải lấy `db_attempts_total` và `db_retry_total` từ service/driver để ghép với số logical request tại k6. Đối chiếu `dropped_iterations`; nếu chỉ số này tăng, công cụ tạo tải không duy trì đủ tốc độ yêu cầu.

Trong 12 phút thử nghiệm, ví dụ:

1. Phút 0–2: baseline.
2. Phút 2–6: một node có thêm latency hoặc bị cô lập có kiểm soát.
3. Phút 6–12: gỡ lỗi, ghi nhận phục hồi và backlog.

Đây chỉ là khung thời gian; phép đo nghiêm túc cần warm-up riêng và nhiều lần chạy lặp. Đánh dấu chính xác thời điểm gây lỗi/gỡ lỗi bằng annotation để nhóm metrics theo pha. Nếu yêu cầu latency đầu-cuối là 1,5 giây, timeout k6 2 giây giúp phân biệt **vượt SLO** với **client timeout**; code kiểm tra riêng thời gian của response để đánh giá SLO. Bài kiểm thử này dùng HTTP 200 làm chỉ báo thành công kỹ thuật và cần bổ sung kiểm tra tính đúng nội dung response.

Nếu cần đo ghi, tạo kịch bản riêng với dữ liệu kiểm soát, định danh idempotency và bước đối soát bản ghi sau thử nghiệm; không dùng retry ghi trực tiếp trên dữ liệu nghiệp vụ thật.

## 10. Thu thập dữ liệu quan sát ở cả ba tầng

Chỉ dựa vào log API sẽ thiếu nguyên nhân. Nên đồng bộ đồng hồ các máy, đặt correlation ID cho request logic và dùng trace/span để liên kết các attempt.

| Tầng | Phải có |
|---|---|
| Load generator | Offered rate, executed iterations, dropped iterations, latency mọi request, timeout/error |
| Java service | HTTP p50/p95/p99, goodput, retries, deadline exhausted, thread/heap/GC, connection pool wait/usage |
| NoSQL driver | Attempt latency, node được chọn, reconnect, error reason, topology change, retry count |
| Database nodes | CPU, memory, I/O, connection count, queue, replication/rebalance/compaction, lỗi từng node |
| Dữ liệu | Kiểm tra giá trị đọc, số ghi trùng, consistency constraint, số record thực sự tạo |

Các tag metrics có thể dùng: `db.system`, `operation`, `outcome`, `failure.type`, `attempt.kind` và `phase`. **Không gắn raw query, user ID hoặc key tùy ý vào nhãn metrics** vì tạo cardinality lớn. Chi tiết theo request nên vào trace/log có kiểm soát và bảo vệ dữ liệu nhạy cảm.

Ở biểu đồ, đặt cạnh nhau:

- Offered RPS, successful logical RPS và physical database attempts/s.
- p50/p95/p99 đầu-cuối **cùng error/timeout rate**.
- In-flight requests, queue depth, pool wait và circuit breaker state.
- CPU/GC/heap của Java và resource sử dụng trên các node database còn sống.
- Mốc election, routing refresh, số node healthy, thời gian phục hồi.

Lưu dữ liệu đo với phiên bản Java/driver, cấu hình timeout/retry/consistency, sơ đồ topology, seed dữ liệu, cấu hình pool, tỉ lệ đọc/ghi và thời điểm injection. Thiếu thông tin này thì khó tái lập kết quả.

## 11. Những bẫy kết luận thường gặp

| Nhận định sai | Vì sao sai | Cách kiểm chứng |
|---|---|---|
| "p95 tốt vì chỉ đo response 200" | Request timeout bị loại khỏi tập mẫu | Báo latency và failure rate trên cùng cửa sổ |
| "Driver retry thành công nên không có sự cố" | Retry tăng latency, attempts và có thể lặp ghi | Đo attempts/logical operation, p99 và độ đúng |
| "Một node down mà RPS vẫn giữ" | Có thể workload chỉ chạm partition/slot khỏe | Chia kết quả theo shard/slot/partition và key distribution |
| "Timeout nghĩa là write không xảy ra" | ACK có thể mất sau khi ghi hoàn tất | Kiểm tra trạng thái bằng idempotency key |
| "Tăng số lần retry sẽ tăng availability" | Khi đang quá tải, retries tạo vòng xoáy nghẽn | So sánh retry off/low/high dưới cùng offered load |
| "Bật LOCAL_ONE sẽ thay thế được quorum" | Thay đổi bảo đảm consistency, không chỉ tốc độ | Kiểm tra yêu cầu nghiệp vụ và read/write consistency |
| "Node healthy lại là đã phục hồi" | Rebalance, cache, replication và backlog còn tiêu thụ tài nguyên | Đợi goodput, p95, lag và backlog ổn định |
| "Chạy 1 lần đạt SLO là đủ" | Biến thiên mạng, cache và failover lớn | Chạy lặp, lưu phân phối và điều kiện thí nghiệm |
| "Tăng timeout xử lý hết lỗi" | Giữ nhiều request lâu hơn, cạn pool | Quan sát queueing, concurrency, total deadline |
| "Tất cả timeout cùng bản chất" | Timeout connect, select server, pool hay query có cơ chế khác nhau | Phân loại lỗi theo pha và nguồn exception |

Khi diễn giải, tránh kết luận "hệ thống chịu được mất một nút" nếu thực chất chỉ chứng minh được một loại yêu cầu đọc, một tập key và một thời điểm failover cụ thể.

## 12. Thực hành: API đọc/ghi đơn hàng khi NoSQL suy giảm

**Bối cảnh:** Dịch vụ Java có hai endpoint: `GET /orders/{id}` và `POST /orders`. Mục tiêu baseline 200 logical request/giây, gồm 80% đọc và 20% ghi. Dữ liệu phân bổ trên topology có replication; các cấu hình cụ thể phụ thuộc hệ NoSQL được chọn.

### Phần A – Thiết lập và thử nghiệm

1. Định nghĩa SLO: latency p95, tỷ lệ thành công, giới hạn deadline, mục tiêu phục hồi và ràng buộc dữ liệu đúng.
2. Gắn metrics cho logical request, database attempts, retries, lỗi theo loại, pool và CPU/heap.
3. Đo baseline ở 200 request/giây rồi tạo lỗi **một node bị trễ**, đo latency tail và retry amplification.
4. Tạo lỗi **một node không sẵn sàng**, ghi thời gian phát hiện và kết quả theo loại truy vấn/key.
5. Gỡ lỗi, đợi topology và các chỉ số phục hồi ổn định.
6. So sánh ba chính sách dưới cùng tải: không retry ở service, retry tối đa một lần, retry tối đa hai lần. Tính cả retry do driver thực hiện.
7. Với phần ghi, sử dụng idempotency key; đối chiếu số nghiệp vụ được tạo với số thao tác logic thành công, timeout và không xác định kết quả.

### Phần B – Phân tích số liệu giả định

Giả sử trong một phút thử nghiệm có:

- 12.000 logical requests được gửi.
- 11.400 request thành công đúng hạn.
- 15.000 physical database attempts.
- 400 request trong nhóm thất bại là timeout và 200 là lỗi khác.
- 9.000 trong số 11.400 request thành công có latency dưới 400 ms.

Tính:

```text
Logical success rate = 11.400 / 12.000 = 95%
Goodput              = 11.400 / 60 = 190 request/giây
Retry amplification  = 15.000 / 12.000 = 1,25
Error rate           = 600 / 12.000 = 5%
```

**Không thể kết luận p95 dưới 400 ms** chỉ từ thông tin "9.000 request thành công dưới 400 ms"; đây mới là khoảng 78,9% số request thành công. Cần phân phối thời gian đầy đủ và phải nêu rõ cách xử lý những request timeout khi đánh giá latency.

Hãy trả lời thêm: Nếu 400 timeout xảy ra sau khi `POST` đã được database thực hiện, có bao nhiêu đơn hàng thực sự được tạo? Mọi retry ghi đều an toàn chưa? Nếu tăng `maxAttempts` từ 2 lên 3, database còn đủ năng lực không? Câu trả lời yêu cầu số đo và cơ chế chống lặp, không thể chỉ dựa vào HTTP status.

### Phần C – Bàn giao kết quả

Báo cáo tối thiểu có:

- Kiểu lỗi, node/vùng lỗi, thời điểm fault onset và recovery, topology, driver/version, chính sách timeout/retry/consistency.
- Biểu đồ so sánh baseline, degraded và recovery cho latency, goodput, error rate và retry amplification.
- Số liệu đúng dữ liệu đọc/ghi, gồm trường hợp kết quả ghi không xác định.
- Phân tích điểm nghẽn từ pool, queue, JVM và từng node database.
- Quyết định giữ hay đổi chính sách retry/timeout với số liệu chứng minh và giới hạn của phép thử.

## 13. Checklist trước khi chấp nhận cấu hình

- [ ] Workload đọc/ghi, key distribution và topology thể hiện đúng lưu lượng dự kiến.
- [ ] Có baseline, lúc phát sinh lỗi, trạng thái suy giảm ổn định và phục hồi.
- [ ] Công cụ tạo tải duy trì offered rate; `dropped_iterations` đã được kiểm tra.
- [ ] Đã đo logical success, goodput, latency tail, attempt count và retry amplification.
- [ ] Deadline đầu-cuối bao gồm thời gian chờ pool, attempt, backoff và trả response.
- [ ] Retry chỉ áp dụng lỗi tạm thời, với max attempts, backoff, jitter và budget rõ ràng.
- [ ] Retry ghi có tính an toàn hoặc có idempotency/đối soát kết quả.
- [ ] Đã kiểm tra khả năng phục vụ theo consistency level, routing, shard hoặc slot thực tế.
- [ ] Thời gian phục hồi dựa trên p95, goodput và backlog, không chỉ node health.
- [ ] Có tài liệu cấu hình, dữ liệu đo và giới hạn của kết luận.

## 14. Kết luận thực hành

Để đo hiệu năng NoSQL khi xảy ra lỗi, phải quan sát **từ một request logic đến mọi attempt vật lý**, kể cả timeout và retry không thành công. Một hệ thống được xem là chịu lỗi tốt khi nó duy trì được lượng kết quả **đúng, đúng hạn**, giới hạn được tải phát sinh do retry và phục hồi đo được sau khi thành phần lỗi hoạt động trở lại.

Các lựa chọn timeout, retry, consistency và routing đều phụ thuộc yêu cầu nghiệp vụ và cơ chế của từng hệ MongoDB, Redis, Cassandra, Neo4j. Hãy dùng thử nghiệm có kiểm soát, số liệu đầu-cuối và kiểm chứng độ đúng dữ liệu để lựa chọn, thay vì tối ưu dựa vào riêng throughput hoặc latency trung bình.
