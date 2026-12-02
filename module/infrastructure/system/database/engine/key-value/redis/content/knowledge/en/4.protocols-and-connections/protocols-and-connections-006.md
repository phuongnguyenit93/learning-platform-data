# Kết nối lâu dài, ghép nhiều yêu cầu và quản lý tài nguyên trong Redis

> **Chương:** Giao thức và kết nối  
> **Phạm vi:** Redis Open Source, giao thức RESP trên TCP/TLS, cách ứng dụng Java quản lý kết nối với Redis bằng Jedis hoặc Lettuce, kỹ thuật pipelining và các giới hạn tài nguyên của client/server.

Redis thường xuất hiện trong đường xử lý có tần suất rất cao: đọc cache theo key, tra cứu Hash, cập nhật Sorted Set, lấy phần tử từ List/Streams hoặc thao tác với TTL. Khi một lệnh chỉ mất rất ít thời gian xử lý ở Redis, việc **tạo kết nối mới liên tục**, **chờ từng lượt mạng**, **dồn quá nhiều lệnh vào hàng đợi**, hay **giữ connection không đúng mục đích** có thể trở thành nguyên nhân làm tăng độ trễ. Thiết kế kết nối vì thế là một phần của thiết kế hiệu năng và độ tin cậy, bên cạnh lựa chọn cấu trúc dữ liệu hoặc độ phức tạp lệnh.

Sau bài này, bạn có thể:

- Giải thích vì sao ứng dụng nên tái sử dụng kết nối TCP/TLS tới Redis và khi nào cần kết nối chuyên dụng.
- Phân biệt **persistent connection**, **pipelining**, **multiplexing**, **batch command**, **transaction** và **pooling**.
- Dùng hàng đợi yêu cầu và kích thước phản hồi để giải thích vì sao pipeline lớn có thể gây quá tải.
- Chọn cách sử dụng Jedis hoặc Lettuce phù hợp với đồng thời cao, lệnh chặn và các thao tác gắn với trạng thái phiên.
- Xác định các chỉ số Redis/client cần quan sát và cách xử lý sự cố timeout, quá nhiều connection hoặc nghẽn buffer.

## 1. Mô hình một yêu cầu Redis đi qua mạng

Với kết nối TCP thông thường, client mã hóa lệnh thành khung **RESP** (Redis Serialization Protocol), gửi tới Redis, rồi đọc khung phản hồi. Có thể hình dung một lần truy vấn:

```mermaid
sequenceDiagram
    participant App as Ứng dụng Java
    participant Net as TCP/TLS
    participant Redis as Redis server
    App->>Net: Gửi yêu cầu RESP (GET key)
    Net->>Redis: Bytes của lệnh
    Redis->>Redis: Xử lý GET
    Redis-->>Net: Phản hồi RESP
    Net-->>App: Giải mã giá trị / lỗi
```

Trong đường truyền này có ít nhất ba chi phí:

1. **Kết nối và khởi tạo phiên:** thiết lập TCP, bắt tay TLS nếu bật, khởi tạo codec và cơ chế xác thực/thiết lập client (`AUTH`, `HELLO`, `SELECT` nếu cần). Chi phí phát sinh khi mở kết nối, nên không phù hợp nếu lặp lại cho từng lệnh.
2. **Round-trip của yêu cầu:** thời gian lệnh đi đến server rồi phản hồi trở lại, gồm cả xếp hàng và xử lý trên hai phía.
3. **Khối lượng dữ liệu và công việc:** số lệnh, độ phức tạp của chúng, kích thước payload và tốc độ client đọc/giải mã phản hồi.

Một mô hình định tính:

```text
T_toàn_bộ ≈ T_kết_nối
          + T_chờ_mạng
          + T_xếp_hàng_và_thực_thi
          + T_truyền_và_giải_mã_phản_hồi
```

Đây không phải công thức dự báo chính xác, vì các giai đoạn có thể chồng lấp khi pipeline và I/O bất đồng bộ hoạt động. Tuy nhiên, nó cho thấy tối ưu `GET` từ vài chục microsecond xuống ít hơn nữa có thể không cải thiện một endpoint đang mất hàng trăm millisecond vì mở kết nối hoặc chờ hàng trăm round-trip tuần tự.

Redis xử lý logic của đa số lệnh trên luồng xử lý chính, mặc dù I/O và một số công việc nền có thể dùng các luồng khác tùy phiên bản. Do đó, **nhiều kết nối hay pipeline không biến Redis thành một bộ thực thi lệnh song song vô hạn**; chúng chủ yếu giúp sử dụng mạng hiệu quả và điều phối công việc.

## 2. Persistent connection: mở một lần, dùng cho nhiều lệnh

**Persistent connection** là kết nối được giữ lại sau khi nhận phản hồi để tái sử dụng cho các lệnh tiếp theo. Một TCP socket có thể mang hàng nghìn hay hàng triệu lệnh trong suốt vòng đời của ứng dụng nếu các bên và hạ tầng mạng vẫn duy trì kết nối.

So sánh hai cách dùng:

| Mỗi thao tác tự mở/đóng TCP | Tái sử dụng kết nối |
| --- | --- |
| `connect → AUTH → GET → close`, lặp lại mỗi lần | `connect → AUTH → GET → SET → HGET → ... → close` |
| Tốn bắt tay TCP/TLS và xác thực mỗi lần | Trả chi phí khởi tạo ít lần hơn |
| Dễ tăng số kết nối ngắn hạn, socket ở hệ điều hành | Ít churn hơn; cần giám sát trạng thái và vòng đời |
| Dễ che giấu lỗi thiết kế khi tải thử thấp | Có thể đạt thông lượng tốt hơn nếu dùng đúng cơ chế đồng thời |

Giữ kết nối không có nghĩa phải sử dụng cùng một socket cho **mọi** loại thao tác. Một số hoạt động cần connection riêng: lệnh chặn (`BLPOP`, `XREAD BLOCK`), Pub/Sub, transaction hoặc `WATCH` đang có trạng thái phiên, một số cơ chế client tracking; cách tổ chức cụ thể phụ thuộc thư viện Redis client.

### 2.1. Vì sao không tạo kết nối Redis trong mỗi request HTTP?

Giả sử một API nhận 1.000 request/giây và mỗi request tạo một Redis connection. Ngoài số lệnh Redis, bạn còn tạo 1.000 lượt thiết lập TCP/TLS, xác thực, cấp phát resource và đóng socket trong mỗi giây. Việc tăng số connection cũng đẩy gánh nặng quản lý file descriptor và bộ nhớ sang Redis và hệ điều hành.

Với Java service, nên **khởi tạo client khi ứng dụng khởi động**, sau đó tái sử dụng thread-safe connection hoặc dùng connection pool tùy driver và chức năng. Đóng tài nguyên có trật tự khi ứng dụng dừng, không đóng connection đang dùng sau từng lệnh một cách máy móc.

### 2.2. Connection sống lâu không đồng nghĩa luôn sẵn sàng

Một TCP connection có thể bị ngắt do Redis restart, failover, firewall/NAT xóa trạng thái, mạng lỗi, idle timeout, proxy hoặc load balancer. Socket cũ được giữ trong pool chưa chắc còn sử dụng được.

Các tham số và biện pháp liên quan:

| Cơ chế | Tác dụng | Điểm cần hiểu |
| --- | --- | --- |
| TCP keepalive (`tcp-keepalive`) | Dùng gói keepalive của hệ điều hành để phát hiện peer mất kết nối và hỗ trợ duy trì đường mạng | Khác thời gian chờ một lệnh Redis |
| Redis idle timeout (`timeout`) | Có thể đóng client thông thường nhàn rỗi quá thời gian cấu hình; `0` thường là tắt chính sách timeout này | Không phải timeout của một command chậm |
| Connect timeout | Giới hạn thời gian mở socket ở phía client | Không kiểm soát được thời gian thực thi lệnh sau khi kết nối |
| Command timeout | Giới hạn thời gian ứng dụng chờ phản hồi | Timeout không khẳng định lệnh chưa được Redis thực thi |
| Auto-reconnect | Thiết lập kết nối mới sau gián đoạn | Không tự giải quyết chính xác-ngữ-nghĩa của các lệnh đã gửi |
| Pool validation / idle eviction | Loại bỏ connection hỏng hoặc quá hạn trong pool | Có chi phí kiểm tra; cần cấu hình dựa vào tải thực tế |

Đối với cache có TTL, **TTL của key** (`EXPIRE`, `SET ... EX`) hoàn toàn độc lập với thời gian tồn tại của TCP connection. Một kết nối sống lâu không kéo dài TTL dữ liệu; TTL hết hạn cũng không đóng connection.

## 3. Pipelining: gửi nhiều lệnh mà không đợi từng phản hồi

Trong mô hình request–response tuần tự, client thực hiện:

```text
SET user:17:name An  ── gửi → chờ OK
GET user:17:name     ── gửi → chờ An
TTL user:17:name     ── gửi → chờ số TTL
```

Mỗi lần đợi có thể làm mất gần một round-trip mạng. Với **pipelining**, client gửi nhiều yêu cầu liền nhau trên một connection mà không phải chờ phản hồi của yêu cầu trước:

```mermaid
sequenceDiagram
    participant App as Client
    participant Redis as Redis
    Note over App,Redis: Gửi tuần tự theo phản hồi
    App->>Redis: SET a 1
    Redis-->>App: OK
    App->>Redis: GET a
    Redis-->>App: "1"
    App->>Redis: INCR count
    Redis-->>App: 1
    Note over App,Redis: Pipelining trên một connection
    App->>Redis: SET a 1
    App->>Redis: GET a
    App->>Redis: INCR count
    Redis-->>App: OK
    Redis-->>App: "1"
    Redis-->>App: 2
```

Trong pipeline ví dụ, Redis vẫn thực hiện từng lệnh và trả **một phản hồi tương ứng cho từng lệnh**. Với các lệnh yêu cầu–phản hồi bình thường, phản hồi xuất hiện theo thứ tự lệnh được gửi trên connection đó. Client phải giữ đúng phép ghép giữa lệnh và phản hồi; Redis client library thường quản lý việc này.

### 3.1. Vì sao pipeline có lợi?

Giả sử có `100` thao tác độc lập, network round-trip trung bình `2 ms`. Khi client tuần tự chờ từng phản hồi, **riêng phần chờ mạng** có thể tới khoảng `100 × 2 = 200 ms` trong một mô hình đơn giản. Nếu gửi theo `10` lô, mỗi lô `10` lệnh rồi đợi phản hồi, số lượt chờ mạng còn khoảng `10`, cho phần chờ tương ứng khoảng `20 ms`.

Đây là **ví dụ lý tưởng hóa**, không phải benchmark: thời gian xử lý 100 lệnh, tốc độ gửi/nhận, tải trên server, TCP/TLS, kích thước phản hồi, cách driver flush và concurrency đều thay đổi kết quả. Pipeline giảm chi phí round-trip của nhiều lệnh, **không đổi Big-O hay làm lệnh chậm trở nên nhanh**.

### 3.2. Pipeline không phải transaction

Các khác biệt rất quan trọng:

| Cách gọi | Mục tiêu chính | Tính chất cần nhớ |
| --- | --- | --- |
| Gửi tuần tự | Dễ lập trình, phụ thuộc kết quả từng lệnh | Có thể cần một round-trip cho mỗi lệnh |
| **Pipeline** | Giảm thời gian chờ và overhead giao thức | Không tự bảo đảm tính nguyên tử, lệnh giữa các client có thể xen vào |
| `MGET`, `MSET`, nhiều tham số cho một lệnh | Gom công việc bằng lệnh Redis chuyên biệt | Một lệnh, nhưng có giới hạn về kiểu dữ liệu và trường hợp sử dụng |
| `MULTI` / `EXEC` | Thực thi một nhóm lệnh trong transaction Redis | Các lệnh được thực thi tuần tự không có lệnh từ client khác chen giữa khi `EXEC`; Redis không cung cấp rollback tổng quát khi lỗi runtime |
| Lua script / Redis Function | Thực hiện logic server-side gắn kết | Có thể cần giữ thời gian thực thi ngắn để tránh chặn các client khác |

Ví dụ `HSET cache:17 value x` rồi `EXPIRE cache:17 60` gửi trong pipeline vẫn có khoảng rủi ro khi một lệnh thành công mà phần còn lại chưa được thực thi vì lỗi mạng hoặc tiến trình. Nếu bài toán chỉ cần set TTL cho String, lệnh đơn `SET cache:17 x EX 60` thể hiện ý định rõ ràng và tránh cặp thao tác tách rời. Với nhiều thao tác cần ràng buộc, xét transaction hoặc script và mô hình lỗi cụ thể.

### 3.3. Pipeline càng lớn càng tốt?

Không. Redis nhận và tạo các phản hồi cho lệnh đã đọc; trong lúc client chưa kịp đọc, phản hồi có thể tồn đọng ở **output buffer** của client trên server. Đồng thời ứng dụng giữ hàng đợi lệnh, callback, future và dữ liệu phản hồi chưa xử lý. Một lô chứa hàng trăm nghìn `HGETALL` hoặc `LRANGE` lấy collection lớn có thể tạo lượng dữ liệu rất cao dù giảm được số round-trip.

Hãy thiết kế **batch có giới hạn**, ví dụ vài chục đến vài trăm lệnh rồi đo; con số thích hợp phụ thuộc payload, p99, CPU, mạng và bộ nhớ. Với một lô có phản hồi lớn, cần giảm batch hoặc dùng phân trang/lệnh lấy dữ liệu có giới hạn. Nếu phải xử lý hàng triệu key, kết hợp `SCAN`/`HSCAN`/`SSCAN`/`ZSCAN` có kiểm soát và xử lý streaming theo từng lô; `COUNT` của các lệnh scan là gợi ý, không phải kích thước phản hồi được bảo đảm.

## 4. Multiplexing và đồng thời trên cùng một connection

**Multiplexing** trong ngữ cảnh Redis client bất đồng bộ thường là cách **nhiều thao tác logic đang chờ kết quả cùng chia sẻ một TCP connection**, thay vì mở một socket riêng cho mỗi thao tác. Client ghi yêu cầu vào cùng connection và ghép các phản hồi trở lại đúng `Future`/callback.

```text
Thread A: GET user:17 ─┐
Thread B: HGET cart:9 ─┼─► một connection TCP ─► Redis
Thread C: INCR hits  ─┘           │
                                 └─► Ghép response → Future A/B/C
```

Trên một connection, thứ tự các lệnh được ghi ra wire là thứ tự Redis nhìn thấy. Client thread A gọi trước ở mã nguồn **không tự đảm bảo** lệnh A đứng trước B nếu hai thread gửi đồng thời: thứ tự thực tế phụ thuộc cơ chế điều phối/ghi của thư viện.

### 4.1. RESP, thứ tự phản hồi và các ngoại lệ

- RESP2 là giao thức request–response được dùng rộng rãi; Redis client có thể gửi nhiều khung lệnh liên tiếp và ghép các phản hồi theo thứ tự.
- RESP3 mở rộng kiểu dữ liệu và có **push messages** cho một số tính năng. Các thông báo đẩy không nên bị nhầm với phản hồi thường; client RESP3 tương thích phải xử lý đúng loại frame này.
- Pub/Sub là mô hình server đẩy thông báo đến subscriber. Cách sử dụng connection ở chế độ subscribed và những lệnh được phép phụ thuộc RESP version và thư viện; **nên dùng connection dành riêng cho Pub/Sub** trừ khi đã kiểm chứng rõ cơ chế multiplex của driver.
- Khi gửi lệnh bất đồng bộ, kết quả riêng của từng request có thể được hoàn tất vào các thời điểm khác nhau ở phía ứng dụng do scheduling và callback, dù phản hồi Redis trên cùng connection vẫn được phát theo thứ tự đối với lệnh bình thường.

**Head-of-line blocking (HOL)** xảy ra khi một thao tác chậm hoặc phản hồi quá lớn đứng trước các thao tác khác trên cùng đường xử lý, buộc những thao tác sau phải chờ. Pipeline và multiplexing không xóa bỏ vấn đề này. Redis cũng có thể chặn phục vụ các kết nối khác khi thực thi một lệnh đồng bộ chạy lâu trên luồng lệnh chính. Vì vậy **độ trễ p95/p99** quan trọng hơn chỉ nhìn throughput trung bình.

### 4.2. Async connection có thay thế pool hoàn toàn không?

Không có đáp án áp dụng cho mọi Redis client:

- **Lettuce** cung cấp kết nối có thể chia sẻ để gửi lệnh thông thường một cách thread-safe trong nhiều trường hợp; thư viện xử lý I/O bất đồng bộ và cho phép nhiều request đồng thời trên cùng connection.
- **Jedis** truyền thống thường dùng một `Jedis` instance độc quyền cho một luồng xử lý tại một thời điểm; ứng dụng đa luồng thường mượn instance từ **`JedisPool`**. Không chia sẻ tùy tiện một instance `Jedis` không có cam kết thread-safe giữa nhiều thread.
- Các tính năng như blocking operation, transaction, `WATCH`, Pub/Sub và thay đổi trạng thái phiên thường cần **connection riêng hoặc cơ chế chuyên dụng do driver cung cấp**, kể cả khi driver hỗ trợ multiplexing cho lệnh thường.
- Khi dùng Redis Cluster, một thư viện cluster-aware thường phải quản lý kết nối tới **nhiều node**, định tuyến dựa trên hash slot và phản hồi `MOVED`/`ASK`.

Hãy đọc phiên bản API của driver trong dự án. Không giả định mọi đối tượng mang tên `Connection`, `Pool` hoặc `ClusterClient` đều có cùng tính chất chia sẻ hoặc hỗ trợ pipelining.

## 5. Connection pool: giới hạn và tái sử dụng tài nguyên

**Connection pool** quản lý một tập kết nối Redis có thể cho mượn và trả lại, thay vì để mỗi request tự tạo và đóng TCP. Pool hữu ích nhất khi API cần connection độc quyền trong thời gian thực hiện một tác vụ.

```mermaid
flowchart LR
    A[Request A] --> P[Pool: tối đa K connection]
    B[Request B] --> P
    C[Request C] --> Q[Chờ connection rảnh]
    Q --> P
    P --> S[(Redis)]
```

Các tham số điển hình của pool (tên chính xác tùy thư viện):

| Tham số | Ý nghĩa | Nguy cơ nếu thiết lập sai |
| --- | --- | --- |
| `maxTotal` / pool size | Số connection tối đa pool cấp phát | Quá cao: nhiều socket, CPU, memory; quá thấp: chờ pool |
| `minIdle` / `maxIdle` | Số connection rảnh duy trì | Quá nhiều connection nhàn rỗi; quá ít có thể tạo churn khi tải tăng |
| Max wait / acquire timeout | Thời gian một request được phép chờ mượn connection | Thiếu giới hạn có thể làm request treo; quá ngắn gây từ chối không cần thiết |
| Validation | Kiểm tra connection trước khi mượn / lúc trả hoặc theo lịch | Kiểm tra mọi lượt có thể thêm round-trip; không kiểm tra có thể mượn socket chết |
| Idle eviction | Dọn connection không được dùng | Tạo lại quá nhiều khi hạ tầng ngắt connection nhàn rỗi |

Giả sử service có 50 worker threads, mỗi worker chỉ giữ Redis connection trong 2–5 ms mỗi request. Không thể suy ra “phải có đúng 50 connection” chỉ từ số threads. Cần đo **thời gian giữ connection**, mức đồng thời thực tế, tốc độ mượn/trả và phần trăm yêu cầu chờ. Nếu toàn bộ request giữ kết nối trong thời gian gọi API khác hoặc chờ xử lý dữ liệu ngoài Redis, pool sẽ cạn dù Redis xử lý lệnh rất nhanh.

### 5.1. Mượn nhanh, trả sớm và đóng đúng cách

Với Jedis, một mẫu có thể viết như sau (giả sử pool đã được khởi tạo một lần tại lúc start ứng dụng):

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public class UserCacheReader {
    private final JedisPool pool;

    public UserCacheReader(JedisPool pool) {
        this.pool = pool;
    }

    public String readDisplayName(long userId) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.hget("user:" + userId, "displayName");
        } // Đóng resource ở đây là trả connection về pool.
    }
}
```

`JedisPool` thường được dùng chung giữa các request, còn `Jedis` mượn ra chỉ dùng trong phạm vi thao tác rồi được trả lại bằng `close()`. Pool cần được đóng khi application shutdown. Ví dụ tập trung vào vòng đời connection, chưa thể hiện khởi tạo ACL/TLS, timeout và cấu hình pool của bản Jedis cụ thể.

### 5.2. Một connection async chia sẻ được không phải pool vô hạn

Với Lettuce, connection dùng chung có thể giảm số socket cần thiết cho các lệnh thông thường, nhưng vẫn phải giới hạn **số command in-flight**, số request được ghi đồng thời và thời gian xử lý của Redis. Nếu 20.000 request cùng xếp vào một connection, chúng không thể hoàn tất cùng một thời điểm. Khi client async cho phép xếp hàng không giới hạn, một đợt tải tăng nhanh có thể tích tụ `Future`, callback và dữ liệu chờ, dẫn tới áp lực heap hoặc timeout hàng loạt.

Áp dụng giới hạn đồng thời ở tầng ứng dụng bằng semaphore, bounded queue hoặc khả năng backpressure của hệ reactive. Trả kết quả quá tải rõ ràng khi không còn sức chứa, thay vì âm thầm tăng hàng đợi tới mức cạn RAM.

## 6. Ví dụ Java: pipelining bằng Lettuce

Lettuce cung cấp API bất đồng bộ; một connection có thể gửi nhiều lệnh trước khi đợi phản hồi. Ví dụ dưới dùng **connection chuyên dụng** để chủ động tắt auto-flush, ghi một nhóm lệnh, flush một lần rồi chờ các `RedisFuture`.

Bạn cần dependency `io.lettuce:lettuce-core` với phiên bản được quản lý phù hợp dự án. Redis thử nghiệm lắng nghe tại `127.0.0.1:6379` và không yêu cầu ACL/TLS trong ví dụ local này.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.concurrent.TimeUnit;

public class RedisPipelineExample {
    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        StatefulRedisConnection<String, String> connection = null;

        try {
            connection = client.connect();
            RedisAsyncCommands<String, String> redis = connection.async();

            // Chỉ làm trên connection độc quyền: thay đổi auto-flush
            // khi nhiều thread dùng chung có thể gây lỗi điều phối lệnh.
            connection.setAutoFlushCommands(false);

            RedisFuture<String> write = redis.set("lab:pipeline:flag", "ready");
            RedisFuture<String> read = redis.get("lab:pipeline:flag");
            RedisFuture<Long> cleanup = redis.del("lab:pipeline:flag");

            // Gửi nhóm lệnh đã xếp hàng qua connection.
            connection.flushCommands();

            System.out.println("SET  = " + write.get(2, TimeUnit.SECONDS));
            System.out.println("GET  = " + read.get(2, TimeUnit.SECONDS));
            System.out.println("DEL  = " + cleanup.get(2, TimeUnit.SECONDS));
        } finally {
            if (connection != null) {
                connection.setAutoFlushCommands(true);
                connection.close();
            }
            client.shutdown();
        }
    }
}
```

Kết quả mong đợi trong Redis đang hoạt động bình thường:

```text
SET  = OK
GET  = ready
DEL  = 1
```

Ví dụ sử dụng **thứ tự lệnh trên cùng connection**: `SET` được Redis xử lý trước `GET`, rồi mới `DEL`. Pipeline không đảm bảo ba thao tác là transaction; một client khác vẫn có thể thay đổi key trong thời gian thích hợp. Không dùng `setAutoFlushCommands(false)` trên một connection đang chia sẻ tự do giữa nhiều luồng; việc điều khiển flush có thể ảnh hưởng đến lệnh của thread khác. Trong ứng dụng thực tế, một connection async bình thường thường để auto-flush bật, hoặc dùng cơ chế batch theo đúng tài liệu của driver.

Nếu `get()` của một future timeout, việc tăng thời gian chờ hay retry không tự đảm bảo trạng thái ở Redis: phải xét trạng thái kết nối, lệnh đã được gửi/nhận hay chưa, và tính idempotent của thao tác. Timeout có thể xảy ra sau khi Redis đã xử lý lệnh.

## 7. Chọn mô hình kết nối theo loại công việc

| Công việc | Hướng tiếp cận | Lưu ý |
| --- | --- | --- |
| Nhiều `GET`, `HGET`, `SET` nhỏ, không chặn | Persistent connection bất đồng bộ, multiplexing hoặc pipeline có giới hạn | Giám sát in-flight và độ trễ p99 |
| Java đồng bộ bằng Jedis | `JedisPool`, mượn connection theo thao tác | Trả connection trong `finally`/try-with-resources |
| `BLPOP`, `BRPOP`, `XREAD BLOCK` | Connection dành riêng cho thời gian chờ | Nếu dùng connection chia sẻ, lệnh chặn có thể giữ đường lệnh khác |
| Pub/Sub (`SUBSCRIBE`) | Connection/subscription chuyên dụng theo API client | Lifecycle, reconnect và resubscribe; chú ý RESP2/RESP3 |
| Transaction (`MULTI`, `EXEC`, `WATCH`) | Cùng connection cho toàn bộ chuỗi liên quan | Trạng thái transaction/WATCH gắn với phiên; không trộn với request khác |
| Lua script / Function chạy dài | Rà soát độ phức tạp và giới hạn tải | Pipelining không giúp giải phóng luồng server lúc script chạy |
| Redis Cluster | Client cluster-aware, connection theo node và slot | `MOVED`/`ASK`, multi-key cross-slot, topology refresh |
| Service sử dụng TLS | Persistent TLS connection với timeout phù hợp | Tránh bắt tay TLS liên tục; quản lý chứng chỉ và vòng đời secret |

### 7.1. Transaction và `WATCH`: trạng thái thuộc về connection

`WATCH key` theo dõi thay đổi của key trong **connection đang thực thi**; `MULTI` bắt đầu transaction trên connection đó, `EXEC` quyết định việc thực thi. Nếu bạn mượn connection từ pool, gửi `WATCH`, trả connection về pool rồi mượn một connection khác để gọi `EXEC`, logic có thể sai hoàn toàn. Cần giữ cùng connection từ lúc bắt đầu cho tới khi kết thúc/huỷ và giải phóng trạng thái sạch trước khi trả pool.

Ngoài ra, một request bị hủy hoặc exception giữa chừng có thể để connection ở trạng thái transaction/subscription không như dự kiến nếu thư viện hoặc ứng dụng không cleanup đúng. Pool và driver cần cơ chế tránh trả các connection bị ô nhiễm trạng thái cho request khác.

### 7.2. Blocking command và starvation

`BLPOP queue 0` có thể chờ cho đến khi có phần tử. Trong thời gian chờ, nếu driver dùng cùng connection một cách không phù hợp để gửi lệnh khác, các yêu cầu sau có thể bị đợi theo. Với stream consumer đọc bằng `XREADGROUP ... BLOCK ...`, nên thiết kế connection/lifecycle riêng cho consumer, và giới hạn số consumer đồng thời theo nhu cầu, thay vì mở một connection cho mỗi item.

Đừng suy diễn rằng mở càng nhiều connection càng làm Redis xử lý hàng đợi nhanh hơn. Tốc độ phụ thuộc cách phân phối dữ liệu, số consumer thực sự cần thiết, khối lượng xử lý downstream và loại lệnh.

## 8. Backpressure: bảo vệ client, server và đường mạng

Khi hệ thống nhận lệnh Redis nhanh hơn khả năng xử lý/đọc phản hồi, backlog tích tụ ở nhiều lớp:

```mermaid
flowchart TD
    A[HTTP / Message consumers] --> B[Hàng đợi ứng dụng]
    B --> C[Redis driver queue / futures]
    C --> D[TCP send buffer]
    D --> E[Redis xử lý lệnh]
    E --> F[Redis client output buffer]
    F --> G[TCP receive buffer]
    G --> H[Decode + callbacks]
```

Ví dụ: mỗi request sinh 50 lệnh Redis, hệ thống nhận 2.000 request/giây, nghĩa là tốc độ đưa vào có thể tới **100.000 lệnh/giây**. Nếu Redis và mạng hiện chỉ xử lý ổn định 60.000 lệnh/giây cho workload đó, số yêu cầu tồn đọng có xu hướng tăng. Dù mỗi lệnh có Big-O tốt, cấu trúc pipeline cũng không làm biến mất chênh lệch cung–cầu.

Các cách kiểm soát:

1. **Giới hạn in-flight commands** theo service/connection và từ chối hoặc chờ có deadline khi đạt ngưỡng.
2. **Giới hạn batch size và số byte phản hồi**, không chỉ giới hạn số câu lệnh: 100 `GET` giá trị 100 byte khác 100 `GET` giá trị 5 MB.
3. **Tách loại workload**: thao tác cache nhanh nên tránh chia sẻ đường xử lý với lệnh blocking hay trả payload rất lớn.
4. **Dùng request timeout, connect timeout và pool acquisition timeout riêng biệt** để biết đang tắc ở lớp nào.
5. **Quan sát hàng đợi, lỗi timeout và p95/p99** trước khi tăng số kết nối; nếu bottleneck là Redis/server, tăng concurrency có thể làm tải xấu thêm.
6. **Giảm lượng công việc**: `MGET`/`HMGET` khi hợp lý, tránh `HGETALL`/`SMEMBERS` trên collection lớn, giới hạn `LRANGE`/`ZRANGE`, cache hoặc batch theo nghiệp vụ.

### 8.1. Bộ nhớ kết nối ở Redis

Mỗi client connection cần socket, cấu trúc trạng thái, bộ nhớ cho query/input buffer, output buffer và metadata. Trên Redis, output buffer có thể tăng khi:

- Client gửi pipeline quá lớn hoặc liên tục nhưng không đọc phản hồi kịp.
- Một lệnh trả khối lượng dữ liệu quá lớn.
- Subscriber Pub/Sub nhận thông báo nhanh hơn tốc độ tiêu thụ.

Redis có cấu hình **`client-output-buffer-limit`** theo các lớp client, với giới hạn hard/soft và thời gian áp dụng soft limit. Giá trị mặc định và phân loại có thể khác theo phiên bản, hãy kiểm tra cấu hình đang dùng thay vì đoán. Nếu client quá chậm và vượt ngưỡng, Redis có thể ngắt kết nối để bảo vệ server.

Khi số lượng connection tăng, server còn chịu giới hạn **`maxclients`** cùng giới hạn file descriptor của hệ điều hành. Chạm ngưỡng có thể khiến kết nối mới bị từ chối trong khi các kết nối đang tồn tại vẫn chiếm tài nguyên. Đây là lý do không dùng connection vô hạn để giải quyết mọi dạng nghẽn.

## 9. Timeout, retry và tính đúng đắn của lệnh

Một lỗi phổ biến là thấy `command timed out` rồi tự động gửi lại mọi lệnh. Nhưng timeout phía Java chỉ nói rằng ứng dụng **chưa nhận được phản hồi trong thời gian chờ**. Có thể xảy ra những trường hợp:

| Tình huống | Điều đã xảy ra ở Redis? | Hệ quả |
| --- | --- | --- |
| Không kết nối TCP được | Thông thường lệnh chưa gửi | Có thể retry theo chính sách connect/backoff |
| Mạng lỗi trước khi lệnh tới Redis | Có thể chưa thực thi | Client thường không thể chứng minh chắc trạng thái chỉ từ timeout |
| Redis đã thực thi nhưng phản hồi bị mất | Lệnh có hiệu lực, client vẫn timeout | Retry có thể tạo tác động hai lần |
| Lệnh nằm trong pipeline, socket đứt giữa chừng | Một phần lệnh có thể đã được thực thi | Không thể coi cả pipeline thành công hoặc thất bại nguyên khối |
| Client bị giới hạn output buffer rồi ngắt | Một số lệnh có thể đã hoàn thành | Cần kiểm tra backlog và tải trước khi retry |

Ví dụ `INCR stock:reserved` không idempotent: retry cùng một thao tác có thể tăng hai lần. `SET key fixedValue` thường có hiệu ứng cuối giống nhau nếu không có thay đổi xen vào, nhưng retry vẫn có thể làm sai ngữ nghĩa khi có TTL, phiên bản dữ liệu hoặc thao tác song song. Chọn chính sách retry theo **loại lệnh và yêu cầu nghiệp vụ**, sử dụng idempotency key, phiên bản hoặc cơ chế giao dịch phù hợp khi cần.

Khi connection tự reconnect, application nên xác định có cần khôi phục `SUBSCRIBE`, trạng thái stream consumer, logic `WATCH`, lựa chọn database hay metadata khác hay không. Không giả định reconnect khôi phục mọi trạng thái gắn với socket cũ.

## 10. Quan sát và chẩn đoán tài nguyên trên Redis

Các công cụ sau hỗ trợ kiểm tra mà không cần tải toàn bộ dữ liệu nghiệp vụ:

| Chỉ số/công cụ | Quan sát | Giới hạn diễn giải |
| --- | --- | --- |
| `INFO clients` | Số client kết nối, blocked clients và chỉ số buffer | Snapshot trên một Redis node, không tự tổng hợp Cluster |
| `CLIENT LIST` | Các client đang kết nối, idle/age, lệnh gần đây và buffer (tùy phiên bản) | Có thể chứa địa chỉ hoặc thông tin vận hành; dùng với quyền phù hợp |
| `CONFIG GET maxclients` | Giới hạn connection cấu hình | Còn phụ thuộc giới hạn file descriptor thực tế |
| `CONFIG GET timeout` | Idle timeout ở server | Không phản ánh command timeout của driver |
| `CONFIG GET tcp-keepalive` | TCP keepalive | Không bảo đảm phát hiện mọi lỗi mạng ngay lập tức |
| `CONFIG GET client-output-buffer-limit` | Chính sách ngắt client khi output buffer vượt ngưỡng | Phải xét loại client và phiên bản |
| `INFO commandstats` | Số lần gọi và thời gian xử lý lệnh theo nhóm | Không gồm độ trễ mạng của từng request Java |
| `SLOWLOG GET 10` | Những lệnh thực thi lâu trên Redis | Không gồm thời gian gửi/nhận trên mạng |
| `LATENCY DOCTOR` | Phân tích các sự kiện latency được theo dõi | Phụ thuộc cấu hình latency monitor |

Ví dụ với Redis local và tài khoản có quyền vận hành:

```bash
redis-cli -h 127.0.0.1 -p 6379 INFO clients
redis-cli -h 127.0.0.1 -p 6379 CLIENT LIST
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxclients
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET client-output-buffer-limit
redis-cli -h 127.0.0.1 -p 6379 SLOWLOG GET 10
```

Các trường của `CLIENT LIST` như `addr`, `age`, `idle`, `cmd`, `qbuf`, `obl`, `oll`, `omem`, `flags` thường hữu ích khi tìm client bị chậm hoặc giữ output buffer lớn; tên và ý nghĩa của trường có thể thay đổi giữa các phiên bản. Khi lệnh quản trị bị ACL chặn, không nới quyền của tài khoản ứng dụng chỉ để đọc chỉ số: dùng một tài khoản quan sát/vận hành có phân quyền phù hợp.

### 10.1. Metric phía Java cần thu thập

- **Pool:** active/idle/waiting connections, thời gian mượn, số lần hết chỗ, lỗi validation/reconnect.
- **Command:** tỷ lệ timeout, tần suất retry, độ trễ p50/p95/p99 theo lệnh, số lệnh in-flight hoặc queue length.
- **Payload:** số byte gửi/nhận, kích thước batch, số phần tử trong kết quả lớn.
- **JVM:** heap usage, GC pause, event-loop saturation, thread-blocking, callback backlog.
- **Mạng:** RTT, số lần disconnect, TLS handshake/reconnect, packet loss hoặc giới hạn băng thông nếu có.

Đừng đồng nhất hai chỉ số: `SLOWLOG` cho biết thời gian lệnh thực thi ở Redis, còn timer ở Java thường gồm xếp hàng, round-trip và giải mã. Nếu Redis báo lệnh nhanh nhưng Java p99 cao, cần kiểm tra mạng, pool, hàng đợi driver, event loop, GC hoặc payload. Nếu cả `SLOWLOG` và Java đều cao, hãy xem lại lệnh, dữ liệu, contention và tải server.

## 11. Tình huống thực tế: cache và leaderboard trong một API

Một API xây trang chủ cần:

1. `GET cache:home:17` để lấy giao diện cache.
2. `HGET profile:17 displayName` và `HGET profile:17 avatar` khi cache miss.
3. `ZRANGE leaderboard:week 0 19 REV WITHSCORES` để hiển thị top 20.

Nếu tuần tự đợi từng lệnh, đường miss có thể tốn nhiều round-trip. Một kết nối bất đồng bộ hoặc pipeline có thể gửi `HGET` và `ZRANGE` gần nhau và xử lý kết quả khi hoàn tất; `HMGET profile:17 displayName avatar` có thể gom hai truy vấn Hash thành một lệnh phù hợp hơn trong trường hợp này.

Tuy nhiên, không nên lúc nào cũng gửi tất cả lệnh trước khi biết cache hit/miss. Khi `GET cache:home:17` hit và đã chứa dữ liệu cần thiết, các lệnh truy vấn bổ sung sẽ làm tăng công việc vô ích. Thiết kế tốt tính cả **phụ thuộc dữ liệu và xác suất cache hit**, không chỉ tìm mọi cơ hội để pipeline.

Nếu nhiều request cùng cập nhật số lượt xem bằng `INCR stats:views`, thao tác tăng trên Redis là đơn lệnh nguyên tử, nhưng retry sau timeout không bảo đảm “một request tăng đúng một lần”. Cần cơ chế dedup/idempotency nếu đó là yêu cầu nghiệp vụ, hoặc chấp nhận số đếm gần đúng nếu phù hợp.

### 11.1. Vì sao không trộn consumer blocking vào connection phục vụ GET?

API cache cần đáp ứng nhanh, trong khi consumer có thể gọi `XREADGROUP ... BLOCK 5000` để chờ sự kiện. Một blocking request chiếm connection có thể làm các lệnh phía sau trên chính connection đó phải đợi. Dành connection/đường xử lý riêng cho consumer và đo giới hạn đồng thời giúp bảo vệ p99 của API cache.

## 12. Thực hành có kiểm soát

**Điều kiện:** một Redis thử nghiệm hoặc instance riêng, cổng đúng cấu hình, không dùng máy production. Các key thực hành có prefix `lab:conn:`.

### 12.1. Tạo dữ liệu nhỏ và kiểm tra kết nối

Trong terminal với `redis-cli`:

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 SET lab:conn:user:17 An EX 120
redis-cli -h 127.0.0.1 -p 6379 GET lab:conn:user:17
redis-cli -h 127.0.0.1 -p 6379 TTL lab:conn:user:17
```

Với mỗi dòng `redis-cli` như trên, tiến trình CLI mới tạo connection riêng. Đây là **ví dụ để quan sát chi phí mở/đóng**; không phải ví dụ về kết nối lâu dài. Muốn giữ một connection để gõ nhiều lệnh, mở phiên tương tác `redis-cli -h 127.0.0.1 -p 6379`, rồi nhập từng lệnh và dùng `QUIT` khi xong.

### 12.2. Quan sát client trong lúc ứng dụng giữ kết nối

Mở hai terminal:

1. Terminal A: mở `redis-cli` tương tác và giữ cửa sổ đang kết nối.
2. Terminal B: dùng `INFO clients` và `CLIENT LIST` để xem các client và giá trị `idle`/`age`; lưu ý chính lệnh quan sát cũng tạo thêm kết nối tạm thời.

Sau đó đóng terminal A và kiểm tra lại. Quan sát số lượng client có thể thay đổi do chính thao tác quan sát, Redis process khác hoặc chương trình khác. Không kỳ vọng `connected_clients` cố định bằng một con số cứng.

### 12.3. So sánh tuần tự với pipeline trên môi trường thử nghiệm

Chạy ví dụ Java Lettuce ở mục 6 trên Redis riêng và kiểm tra ba lệnh có kết quả theo thứ tự. Sau đó thử một phiên bản gửi lệnh async với **auto-flush mặc định** và chờ kết quả theo các future; so sánh bằng số liệu khi tăng số lệnh vừa phải, chẳng hạn 10, 50, 100 lệnh trên tập key nhỏ.

Ghi lại:

| Phép đo | Tuần tự chờ kết quả | Gửi nhiều lệnh trước khi chờ |
| --- | --- | --- |
| Số round-trip phải chờ theo luồng nghiệp vụ | Nhiều | Ít hơn |
| Thời gian hoàn tất lô trên máy thử nghiệm | Đo thực tế | Đo thực tế |
| Số lệnh Redis thực thi | Như nhau nếu các lệnh tương đương | Như nhau |
| Lượng dữ liệu phản hồi | Theo loại lệnh | Theo loại lệnh, không tự giảm |
| Bộ nhớ/future đang chờ | Ít hơn khi thực thi tuần tự | Có thể tăng theo số request in-flight |

Nếu muốn đo latency mạng cơ sở mà không sinh dữ liệu, có thể dùng `redis-cli --latency -h 127.0.0.1 -p 6379` trên Redis thử nghiệm rồi ngắt bằng `Ctrl+C`. Lệnh này chủ yếu đo độ trễ round-trip của các lần kiểm tra `PING`, không phải benchmark cho một pipeline `HGETALL` hoặc một truy vấn Sorted Set lớn. Để kiểm tra throughput và p99, dùng workload đại diện, ít nhất vài lượt chạy và các kết quả có thể đối chiếu.

Kết thúc thực hành, chỉ xóa key thử nghiệm do bạn tạo:

```bash
redis-cli -h 127.0.0.1 -p 6379 DEL lab:conn:user:17
```

Không sử dụng `FLUSHALL` hoặc dọn dữ liệu không thuộc phạm vi bài thực hành.

## 13. Những lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân cần xem xét | Hướng xử lý |
| --- | --- | --- |
| CPU/TLS handshake tăng theo request | Mở connection mới cho mỗi lệnh hoặc mỗi HTTP request | Giữ client lâu dài và tái sử dụng connection |
| Redis có ít lệnh chậm nhưng Java timeout | Nhiều round-trip, pool wait, queue, event loop bị chặn, mạng | Đo riêng acquire/connect/command/response và p99 |
| Pool thường xuyên hết chỗ | Giữ connection quá lâu hoặc pool quá nhỏ so với đồng thời hữu ích | Thu hẹp phạm vi mượn và đo lại pool size |
| `maxclients` hoặc `Too many open files` | Quá nhiều socket, file descriptor không đủ | Giảm churn, kiểm soát pool và giới hạn OS |
| Memory Redis tăng khi pipeline lớn | Client chậm đọc phản hồi; output buffer lớn | Giảm lô và byte phản hồi, backpressure, kiểm tra `CLIENT LIST` |
| Redis từ chối subscriber chậm | Pub/Sub output buffer vượt giới hạn | Kiểm soát tốc độ publish, scale subscriber và thiết kế xử lý |
| Request cache bị kẹt sau lệnh blocking | Dùng chung connection không phù hợp | Tách connection blocking/consumer khỏi đường cache |
| Sau reconnect có dữ liệu ghi hai lần | Retry lệnh đã thực thi nhưng mất phản hồi | Thiết kế idempotency và xử lý kết quả mơ hồ |
| Pipeline qua Redis Cluster trả lỗi slot | Nhiều key ở slot khác hoặc client không cluster-aware | Định tuyến theo node/slot, chọn lệnh/key phù hợp |

## 14. Quy tắc quyết định khi thiết kế hệ thống

1. **Giữ client Redis theo vòng đời ứng dụng.** Tránh chi phí khởi tạo socket/TLS/ACL lặp lại ở mỗi request.
2. **Chọn abstraction đúng driver.** Dùng pool cho `Jedis` đồng bộ; tận dụng connection async thread-safe của Lettuce cho lệnh thông thường nhưng vẫn giới hạn in-flight.
3. **Gộp những lệnh không phụ thuộc kết quả nhau.** Dùng `MGET`/`HMGET` hoặc pipelining hợp lý để giảm round-trip; không pipeline các lệnh mà logic cần kết quả trước để quyết định lệnh sau.
4. **Giới hạn byte và số lệnh trong mỗi batch.** Đặc biệt cẩn thận với lệnh trả collection lớn; theo dõi bộ nhớ ở client và output buffer ở server.
5. **Tách các phiên có trạng thái hoặc lệnh chặn.** Pub/Sub, blocking reads, `WATCH`/`MULTI`/`EXEC` cần đúng một lifecycle connection rõ ràng.
6. **Đặt timeout theo lớp, backpressure và retry có ngữ nghĩa.** Timeout không có nghĩa lệnh chưa chạy; tăng số connection không sửa được server quá tải.
7. **Quan sát từ cả hai phía.** Kết hợp `INFO clients`, `CLIENT LIST`, `SLOWLOG` với metric Java pool/queue/latency để tìm đúng điểm nghẽn.
8. **Tính đến triển khai thực tế.** Redis Cluster, Sentinel, TLS, firewall, container/Kubernetes và sự cố failover đều ảnh hưởng địa chỉ kết nối, tốc độ reconnect và quản lý resource.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao tạo `RedisClient` và TCP connection trong mỗi HTTP request thường có chi phí lớn hơn việc tái sử dụng connection? Khi nào việc đóng connection là bắt buộc?

**Câu 2.** Với 200 lệnh nhỏ, mạng RTT 2 ms, điều gì xảy ra khi client chờ tuần tự 200 phản hồi? Pipelining có thay đổi độ phức tạp của lệnh `HGETALL` hoặc `ZRANGE` không?

**Câu 3.** Pipeline `HSET key f v` và `EXPIRE key 60` có đảm bảo cả hai đều thực thi hoặc đều không thực thi không? Phải dùng kỹ thuật nào nếu cần ràng buộc giữa nhiều lệnh?

**Câu 4.** Vì sao Lettuce có thể chia sẻ connection async cho các lệnh thường, còn Jedis sync thường cần mượn một instance trong pool? Đâu là giới hạn tài nguyên chung của cả hai cách?

**Câu 5.** Tại sao không nên chạy `BLPOP ... 0` trên connection đang phục vụ GET độ trễ thấp? `WATCH`/`MULTI`/`EXEC` cần được giữ trên cùng connection vì sao?

**Câu 6.** Ứng dụng timeout khi `INCR` và tự gửi lại. Có chắc giá trị chỉ tăng một lần không? Nếu yêu cầu nghiệp vụ là đúng một lần, bạn phải thiết kế gì thêm?

**Câu 7.** Redis `SLOWLOG` cho thấy các lệnh đều nhanh nhưng Java p99 cao. Những metric nào của pool, driver, JVM và network cần kiểm tra?

**Gợi ý đáp án:** (1) Tái sử dụng tránh handshake và cấp phát lặp lại, đóng khi ứng dụng dừng hoặc phiên bị lỗi/không dùng nữa. (2) Tuần tự tốn khoảng 400 ms chỉ cho RTT trong mô hình lý tưởng, pipeline giảm chờ nhưng không giảm Big-O. (3) Không, dùng transaction/script hoặc một lệnh nguyên tử chuyên biệt khi hợp lý. (4) Khác cam kết thread-safe và API đồng thời; cả hai phải giới hạn socket, in-flight, bộ nhớ và thời gian chờ. (5) Lệnh chặn có thể giữ đường yêu cầu; transaction/WATCH có trạng thái theo phiên. (6) Không, cần idempotency/dedup và chính sách retry theo ngữ nghĩa. (7) Pool wait, in-flight queue, byte phản hồi, RTT, GC, event loop, reconnect, command timeout và tải server.

## Tài liệu tham khảo

- [Redis pipelining — cơ chế gửi nhiều lệnh và giới hạn batch](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis client handling — vòng đời connection và buffer](https://redis.io/docs/latest/develop/reference/clients/)
- [Redis `CLIENT LIST` — trạng thái và bộ nhớ từng connection](https://redis.io/docs/latest/commands/client-list/)
- [Redis `INFO` — các chỉ số `clients`, `commandstats`](https://redis.io/docs/latest/commands/info/)
- [Redis transactions — `MULTI`, `EXEC`, `WATCH`](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis Pub/Sub và RESP](https://redis.io/docs/latest/develop/pubsub/)
- [Redis Streams — consumer groups và đọc block](https://redis.io/docs/latest/develop/data-types/streams/)
- [Lettuce — advanced usage, pipelining và connection sharing](https://redis.github.io/lettuce/advanced-usage/)
- [Jedis — tài liệu client Java](https://redis.io/docs/latest/develop/clients/jedis/)

**Lưu ý phiên bản:** các thuộc tính kết nối, mặc định timeout/output buffer, kiểu RESP, API Jedis/Lettuce và hành vi khi reconnect có thể thay đổi giữa các bản Redis và driver. Hãy đối chiếu tài liệu đúng phiên bản đang dùng và đo tải bằng workload đại diện trước khi chọn giới hạn pool, batch hoặc in-flight cho production.
