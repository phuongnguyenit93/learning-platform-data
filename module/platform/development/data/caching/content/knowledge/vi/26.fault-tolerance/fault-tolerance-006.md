# Thử lại có giới hạn và kiểm tra tính lũy đẳng

Giả sử một yêu cầu xem giỏ hàng gọi Redis `GET` và gặp timeout. Một lần thử lại có thể giúp vượt qua gián đoạn mạng ngắn. Nhưng nếu ứng dụng đang thực hiện `INCRBY` để tăng số lượng bán hoặc chạy một script cập nhật cache thì timeout có thể xảy ra **sau khi Redis đã thực thi lệnh**: gửi lại lệnh có nguy cơ cập nhật **hai lần**. Ngược lại, nếu mỗi tầng trong ứng dụng tự retry ba lần, một yêu cầu đơn lẻ có thể tạo hàng chục lượt gọi nguồn, khiến Redis hoặc PostgreSQL vốn đang quá tải càng suy sụp nhanh.

Vì vậy, thiết kế retry cho cache cần trả lời hai câu hỏi độc lập: **Có nên thử lại thao tác này không?** và **Nếu thử lại, tối đa bao nhiêu lần, trong bao lâu và với ngân sách tải nào?** Câu hỏi thứ nhất liên quan **tính lũy đẳng (idempotency)**, trạng thái kết quả chưa xác định và phiên bản dữ liệu. Câu hỏi thứ hai liên quan **deadline, backoff, jitter, circuit breaker, bulkhead, single-flight, overload và trải nghiệm người dùng**. Một retry chỉ có ích nếu giữ được ý nghĩa nghiệp vụ và không làm mất tính ổn định toàn hệ thống.

Bài **“Thử lại có giới hạn và kiểm tra tính lũy đẳng”** thuộc chương **Khả năng chịu lỗi** trong module **DATA_CACHING**. Mục tiêu của module là thiết kế cache để **giảm độ trễ và tải nguồn**, đồng thời kiểm soát **tính đúng đắn, độ mới và dung lượng**, với cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, **Caffeine, Redis và Spring Cache**. Ta sẽ xem các tình huống GET/SET/DEL/INCR/Lua/CAS, HTTP và event consumption, cách giới hạn retry toàn chuỗi, ví dụ Java/Redis, kiểm thử lỗi và tiêu chí vận hành.

## 1. Retry và idempotency là hai thuộc tính khác nhau

**Retry** là thực hiện lại một thao tác sau kết quả lỗi hoặc kết quả chưa xác định, với hy vọng lần sau thành công.

**Tính lũy đẳng** của một thao tác được hiểu là thực hiện cùng một thao tác nhiều lần có **tác động cuối cùng theo hợp đồng không khác với thực hiện một lần**. Định nghĩa toán học quen thuộc:

\[
f(f(x)) = f(x)
\]

Ví dụ gán `status = PAID` có thể lũy đẳng nếu không kèm side effect bổ sung. Tăng `counter = counter + 1` không lũy đẳng vì thực hiện hai lần tạo kết quả khác một lần.

**Một thao tác lũy đẳng chưa chắc nên retry vô hạn.** Mỗi lần thử lại vẫn tiêu CPU, connection, băng thông, lock và thời gian của người dùng. Ngược lại, một thao tác không lũy đẳng **vẫn có thể retry an toàn** nếu ứng dụng dùng **idempotency key, deduplication, version check hoặc state machine** để chặn tác dụng phụ trùng.

### Ví dụ trực quan

```text
SET currentStatus = "PAID"
Lặp lại cùng giá trị, cùng điều kiện:
    thường không thay đổi trạng thái cuối.

INCRBY paidOrderCount 1
Lặp lại hai lần:
    paidOrderCount tăng 2 thay vì 1.

GET product
Lặp lại:
    không chủ động ghi thay đổi theo semantics Redis GET,
    nhưng có thể trả snapshot khác nếu có writer xen giữa.

DEL cacheKey
Lặp khi không có writer khác:
    cùng trạng thái absent.
Nhưng nếu có SET mới giữa hai DEL:
    DEL lần hai có thể xóa entry mới!
```

**Không kiểm lũy đẳng chỉ bằng tên Redis command**; phải xét cả TTL, version, concurrent writer, thời gian và business side effects.

## 2. Cache miss không phải lỗi cần retry

Khi Redis xử lý `GET key` thành công rồi trả nil/null, đó là **cache miss hợp lệ**. Gửi ngay thêm ba `GET` cho cùng key thường không tạo thêm thông tin: key vẫn vắng mặt, trong khi nguồn dữ liệu mới biết product có tồn tại hay không.

Phân loại trước khi xây policy:

| Kết quả | Bản chất | Hành vi cơ bản |
| --- | --- | --- |
| `HIT_VALID` | Có value hợp lệ, đủ mới và đúng scope | Trả value |
| `MISS` | Cache xác nhận không có entry | Chuyển source loader có giới hạn |
| `HIT_STALE` | Có entry nhưng freshness chưa đủ | Theo soft/hard deadline và stale policy |
| `CACHE_UNAVAILABLE` | Redis timeout, mất kết nối hoặc không route được | Có thể retry đọc ngắn nếu còn budget; nếu không degrade/fallback |
| `CACHE_DECODE_ERROR` | Nhận payload không đọc được | Không retry mạng để “chữa” schema |
| `SOURCE_NOT_FOUND` | Nguồn xác minh không tồn tại | Domain NOT_FOUND; negative caching nếu được phép |
| `SOURCE_TIMEOUT` | Nguồn không phản hồi | Retry read khi thật sự an toàn và còn budget |
| `WRITE_OUTCOME_UNKNOWN` | Lệnh ghi có thể đã chạy trước timeout | **Không gửi lại mù quáng** nếu không idempotent |

Điểm quyết định: `MISS`, `CACHE_UNAVAILABLE` và `SOURCE_NOT_FOUND` phải đi theo **ba nhánh logic khác nhau** ngay cả khi giao diện cuối đôi khi cùng hiển thị không có dữ liệu.

## 3. Tình huống outcome chưa xác định sau timeout

Một timeout phía client không nhất thiết nghĩa là Redis chưa thực hiện lệnh.

```mermaid
sequenceDiagram
    participant App as Application
    participant Net as Network
    participant Redis as Redis node
    App->>Net: INCRBY counter 1
    Net->>Redis: INCRBY counter 1
    Redis->>Redis: counter: 40 -> 41
    Redis--xNet: Reply không tới nơi
    Net--xApp: Timeout
    Note over App: Không biết counter đã tăng hay chưa
    App->>Redis: Retry INCRBY counter 1
    Redis->>Redis: counter: 41 -> 42
    Redis-->>App: 42
```

Người gọi chỉ nhận `42` nhưng event nghiệp vụ cần tăng đúng một lần từ 40 lên 41. **Lỗi nằm ở việc retry khi không biết kết quả lần đầu**, không phải Redis thiếu atomicity: từng `INCRBY` vẫn atomic.

Tình huống tương tự xảy ra với:

- Redis `ZINCRBY` tăng điểm ranking.
- `LPUSH`/`RPUSH` thêm sự kiện vào danh sách.
- `SADD` thường lũy đẳng về membership một phần tử, nhưng tác động phụ khác có thể không.
- Một Lua script vừa ghi dữ liệu vừa báo lỗi/timeout.
- Lệnh tạo một lease/lock với TTL và token.
- Gửi message hoặc webhook để invalidate/materialize dữ liệu.
- Ghi DB transaction, client timeout trong lúc COMMIT.

**Timeout là kết quả quan sát của caller, không phải chứng nhận rằng side effect chưa xảy ra.**

## 4. Ba câu hỏi phải trả lời trước mỗi lần retry

Trước khi viết `retry(3)`, xác định:

1. **Operation:** đọc thuần, ghi đè giá trị, tăng dần, chuyển trạng thái hay thao tác có side effect?
2. **Failure stage:** chắc chắn chưa gửi, đã gửi nhưng chưa nhận response, hay đã có mã lỗi khẳng định không thực thi?
3. **Retry contract:** cùng request ID và input khi gửi lại có cho **một kết quả nghiệp vụ duy nhất** không?

Ví dụ:

```text
GET Redis timeout:
    read-only -> có thể retry trong budget.

SET cache payload rev42 timeout:
    cùng value có thể ghi lại, nhưng phải xét TTL,
    phiên bản hiện hành và writer rev43 xen giữa.

INCRBY counter 1 timeout:
    không an toàn nếu không có deduplication.

DEL cacheKey timeout:
    xét liệu key có thể được refill bằng rev mới giữa hai lần DEL.

DB write/create order timeout:
    cần idempotency key và nguồn lưu outcome durable;
    không retry POST/INSERT vô điều kiện.
```

**Mức lũy đẳng phải được định nghĩa theo tác động quan sát được của nghiệp vụ**, không chỉ theo tính đơn giản của cú pháp.

## 5. Phân loại lỗi theo khả năng phục hồi

Không phải mọi exception là lý do retry.

| Lỗi | Thường retry? | Lý do/cảnh báo |
| --- | --- | --- |
| Redis GET network timeout ngắn | Có thể một lần trong deadline | Read có thể phục hồi |
| Redis connection reset/failover | Có thể khi client route lại được | Phải giới hạn tải và thời gian |
| Redis `MOVED`/`ASK` | Để cluster-aware client xử lý | Là routing, không phải business miss |
| Redis `TRYAGAIN` | Có thể backoff ngắn | Temporary cluster state |
| Redis `CLUSTERDOWN` | Hạn chế, breaker/fallback | Không loop tới khi cluster hồi |
| Pool acquisition timeout | Thường giảm tải, không nhân thêm retry | Pool bị nghẽn do overload |
| Invalid JSON/schema version | Không retry cùng bytes | Lỗi cố định đến khi sửa/invalidate |
| Redis `NOAUTH`/`NOPERM` | Không retry nóng | Sai quyền/cấu hình |
| Cache MISS | Không retry cache GET vô nghĩa | Đọc nguồn qua loader |
| Source DB `NOT_FOUND` | Không retry như transient error | Domain result |
| DB transient read timeout | Có thể nếu read an toàn và còn budget | Tránh nhân load DB |
| Duplicate event ID | Không xử lý lại delta | Outcome đã được áp dụng hoặc xác nhận |
| Serialization bug/NPE | Không retry tự động | Có thể lặp lỗi và gây bão |
| Memory/CPU overload | Thường shed load/breaker | Retry tăng thêm áp lực |

Cần kiểm tra error translation của Redis client/Spring Data Redis, timeout settings và version driver thật. Không xây policy bằng `catch(Exception e)` rồi retry tất cả.

## 6. Các lớp retry và nguy cơ nhân số lần gọi

Một yêu cầu có thể đi qua:

```text
Mobile client
  -> Gateway
      -> Spring API
          -> Redis client
              -> Redis Cluster / source
```

Nếu **bốn tầng** đều cho phép tối đa ba lượt thử cho cùng một thao tác downstream, số lần gọi ở lớp cuối trong trường hợp xấu có thể lên đến:

\[
3^4=81\text{ attempts}
\]

Đây là **upper bound minh họa** cho cấu trúc retry lồng nhau, không phải mọi hệ thống đều tạo đúng 81 lượt. Nhưng nó cho thấy mỗi tầng không thể tự coi `maxAttempts=3` là “ít” nếu không biết những retry bên dưới.

### Một nguyên tắc thực dụng

- Chọn **một ranh giới chịu trách nhiệm retry ứng dụng** cho một operation.
- Biết driver đã retry/redirect bao nhiêu lần bên trong.
- Truyền request deadline xuống các tầng.
- Mỗi layer không tự reset deadline và attempt budget.
- Dùng circuit breaker, bulkhead khi lỗi nhiều.
- Client/gateway chỉ retry những request an toàn theo semantics, tránh thổi bùng traffic.

**“At most three attempts” phải được hiểu trên toàn đường thao tác**, không chỉ ở một annotation.

## 7. Retry budget gồm thời gian và tài nguyên

Một cấu hình retry tốt tối thiểu xác định:

- **max attempts**: số lượt, *bao gồm lần đầu*.
- **per-attempt timeout**: thời gian tối đa cho một lần network call.
- **overall deadline**: thời hạn cuối của toàn operation.
- **backoff**: khoảng nghỉ trước attempt tiếp theo.
- **jitter**: độ ngẫu nhiên để phân tán retry.
- **retryable error classifier**: loại lỗi được phép.
- **concurrency/QPS budget**: nguồn/cache chịu được bao nhiêu attempts.
- **idempotency precondition**: có được phép thực hiện lại không.
- **cancel/interrupt policy**: request hết hạn phải ngừng chờ ra sao.
- **metrics**: attempted/recovered/exhausted/rejected.

Ví dụ request có **250ms** để hoàn thành; business logic khác dự kiến cần 100ms. Cache path chỉ có khoảng 150ms để đọc/cache retry:

```text
T=0..30ms   Redis GET attempt 1
T=30..45ms  jittered wait
T=45..75ms  Redis GET attempt 2
T=75ms      Stop retry; dùng remaining budget cho source
```

Các con số chỉ là ví dụ; không có một cấu hình áp dụng cho mọi hệ thống.

### Bất đẳng thức quyết định

\[
\sum_{i=1}^{N} t_{\text{attempt},i}
+\sum_{i=1}^{N-1} t_{\text{backoff},i}
\le D_{\text{operation}}
\]

Nếu mỗi attempt timeout 200ms và deadline chỉ 100ms, cấu hình có mâu thuẫn. **Không nên bắt đầu attempt mới khi thời gian còn lại không đủ cho thao tác có ý nghĩa.**

## 8. Exponential backoff: cách tính và giới hạn

Một chiến lược phổ biến:

\[
d_i = \min(d_{\max},d_0\cdot2^{i-1})
\]

với:

- `d_0`: độ trễ cơ sở trước retry đầu tiên.
- `i`: chỉ số retry, bắt đầu từ 1.
- `d_max`: trần delay.
- Số retry phải **có giới hạn**.

Ví dụ `d0=20ms`, `dmax=160ms`:

| Retry thứ | Delay chưa jitter |
| --- | ---: |
| 1 | 20 ms |
| 2 | 40 ms |
| 3 | 80 ms |
| 4 | 160 ms |
| 5 | 160 ms |

Nếu có 5 retry, tổng delay là 460ms, **chưa tính thời gian chạy command**. Với request deadline 200ms, cấu hình này không phù hợp.

### Vì sao cần jitter?

Hàng nghìn JVM cùng thấy Redis timeout tại T0. Nếu tất cả nghỉ đúng 20ms rồi retry đồng thời, chúng tạo **sóng retry tập trung**.

Ví dụ full jitter:

\[
d_i^{\text{jitter}}
\sim U(0,\min(d_{\max},d_0\cdot2^{i-1}))
\]

Như vậy retries phân tán về thời gian. **Jitter không thay giới hạn tổng attempts hoặc overall deadline.** Khi quá tải nghiêm trọng, hành động tốt hơn có thể là **không retry** mà mở breaker hoặc trả degraded.

## 9. Có nên dùng `Retry-After`?

Với HTTP 429 hoặc 503, server có thể gửi header `Retry-After` để hướng dẫn thời điểm retry nếu phù hợp.

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Cache-Control: no-store
```

Ý nghĩa ở ví dụ: client có thể chờ khoảng 5 giây trước khi gửi lại, **không phải cam kết backend hồi phục sau 5 giây**.

Với Redis protocol, không có một header `Retry-After` HTTP tương ứng cho mỗi lỗi GET. Một driver/client phải áp chính sách retry được cấu hình theo loại lỗi Redis và deadline.

**Không đưa Retry-After vào response cho mọi lỗi**; chỉ phù hợp khi yêu cầu tiếp theo có khả năng được phục vụ và không tạo thêm tác hại. Client cũng phải cân nhắc request có idempotency key hay không nếu đó là thao tác ghi.

## 10. Bảng đánh giá idempotency các lệnh Redis phổ biến

| Thao tác | Lặp cùng lệnh có lũy đẳng? | Điểm cần kiểm tra khi retry |
| --- | --- | --- |
| `GET K` | Read-only về dữ liệu Redis | Có thể trả value khác do writer xen giữa; deadline và rate |
| `MGET K1 K2` | Read-only | Nhiều key không tạo snapshot DB transaction |
| `EXISTS K` | Read-only | Không xác minh nguồn nghiệp vụ |
| `TTL/PTTL K` | Read-only | Value/TTL có thể thay theo thời gian |
| `SET K V` | Cùng value cuối khi không có writer khác | Có thể ghi đè revision mới |
| `SET K V EX 30` | **Không hoàn toàn** nếu xét expiry | Lặp lại reset TTL, có thể vượt hard freshness |
| `SET K V NX` | Điều kiện chỉ ghi nếu chưa tồn tại | Retry có thể nhận “không set” dù lần đầu đã set |
| `DEL K` | Vắng key cuối khi không có writer xen giữa | DEL muộn có thể xóa entry mới |
| `UNLINK K` | Tương tự DEL về logical removal | Vẫn có race với writer mới |
| `EXPIRE K 30` | Không lũy đẳng theo expiry thời gian | Reset remaining TTL |
| `EXPIREAT K timestamp` | Cùng expiry tuyệt đối nếu giữ cùng timestamp | Concurrent newer version vẫn cần guard |
| `GETEX K EX 30` | GET đồng thời sửa TTL | Không phải pure read |
| `INCR / INCRBY` | **Không** | Retry có thể cộng hai lần |
| `DECR / DECRBY` | **Không** | Retry có thể trừ hai lần |
| `ZINCRBY` | **Không** | Score có thể tăng trùng |
| `LPUSH / RPUSH` | **Không** | Có thể thêm duplicate element |
| `SADD K member` | Membership có tính lũy đẳng | Return count khác; side effects ngoài Redis phải xét |
| `HSET K field value` | Cùng field/value trong isolation có tác động cuối giống nhau | Concurrent write/revision, TTL và external effects |
| `EVAL / FUNCTION` | **Phụ thuộc script/function** | Phải review mọi ghi và retry token |
| `PUBLISH` | Không bảo đảm idempotent delivery | Duplicate/lost messages và consumer contract |

Bảng này nói về **tác động trạng thái**, không tuyên bố retry mọi lệnh read-only luôn tốt. Ngay cả `GET` cũng có thể gây overload khi retry hàng loạt.

## 11. Phân biệt “kết quả giống nhau” với “tác động giống nhau”

Một thao tác có thể trả response khác nhau giữa các lần thực thi mà vẫn giữ **tác động nghiệp vụ không đổi**.

Ví dụ `SET K V NX`:

```text
Attempt 1:
    key absent -> SET succeeds
    reply bị mất

Attempt 2:
    key already exists -> SET NX does not write
    caller sees false
```

Nếu caller suy từ `false` rằng “request của mình đã thất bại”, nó có thể phát sinh sự cố dù **giá trị key do attempt đầu tạo ra đúng**. Để xác định kết quả business, cần **ownership token/idempotency key** hoặc đọc và kiểm tra value đã lưu có thuộc cùng yêu cầu hay không.

Ngược lại, cùng một `200 OK` ở hai lần thử không chứng minh side effect chỉ xảy ra một lần nếu request đã tạo hai event hoặc hai đơn hàng.

**Idempotency là thuộc tính end-to-end**, không chỉ của status code hay return value.

## 12. `GET` Redis: retry có thể an toàn nhưng phải có giới hạn

Một Redis GET thuần không ghi thay đổi, vì thế một retry ngắn sau transient network failure thường phù hợp nếu request deadline cho phép.

```text
GET K -> TIMEOUT
  if retryable AND remainingBudget >= threshold:
      wait with jitter
      GET K again
  else:
      mark CACHE_UNAVAILABLE
      fallback via bounded source loader or degrade
```

Không làm:

```java
while (true) {
    try {
        return redis.opsForValue().get(key);
    } catch (Exception ignored) {
        // Vòng lặp vô hạn có thể chiếm CPU và làm Redis tệ hơn.
    }
}
```

### Những điểm phải xác minh

- Driver có retry/redirect riêng cho Redis Cluster không?
- `GET` có bị wrapper đổi thành `GETEX` khiến TTL thay đổi không?
- Timeout có tách connect, pool-acquire và command không?
- Redis error được phân loại trước khi quyết định retry không?
- Khi hết attempts, hệ thống trả **CACHE_UNAVAILABLE** hay giả MISS?
- Nếu fallback DB, có global source budget không?
- Nếu request đã hủy, có dừng attempts mới không?

**Một lỗi được retry thành công vẫn cần metric**: nếu chỉ đếm final success, hạ tầng có thể suy giảm lâu trước khi người dùng nhìn thấy lỗi.

## 13. `SET`, TTL và nguy cơ gia hạn tuổi dữ liệu nguồn

Giả sử cache snapshot được xác minh tại `T=0` và nghiệp vụ cho phép dùng tới `T=60`.

```text
T=0  SET K valueRev42 EX 60
T=55 Retry lại SET K valueRev42 EX 60
T=60 Hard freshness kết thúc
T=80 Redis vẫn giữ K vì lần retry gia hạn TTL tới T=115
```

Cùng payload và cùng key **không đủ** để gọi thao tác retry an toàn theo hợp đồng **freshness**.

Một lựa chọn tốt hơn:

- Lưu `hardExpiresAt=T60` trong envelope.
- Dùng expire theo **absolute deadline** nếu phù hợp.
- Trước put, tính remaining TTL dựa trên hard deadline gốc, không dựa trên thời gian retry.
- Có guard nếu source revision mới hơn đã thay thế.
- Không put snapshot đã quá hard deadline.

```text
remaining = hardExpiresAt - now

if remaining <= 0:
    do not cache
else:
    put with TTL <= remaining (có tính clock skew)
```

Nếu nhiều JVM có clock skew, cần chính sách nguồn thời gian đáng tin; không chỉ dựa vào đồng hồ không đồng bộ để cam kết freshness nghiêm ngặt.

## 14. `DEL`/invalidation có idempotent khi có concurrent writer không?

Về mặt state một key vắng mặt, `DEL K` gọi hai lần liên tiếp có tác động cuối như một lần nếu **không có thao tác xen giữa**.

Nhưng:

```mermaid
sequenceDiagram
    participant W as Writer event handler
    participant R as Reader
    participant C as Redis cache
    W->>C: DEL K (invalidation rev43)
    C-->>W: Reply timeout sau khi DEL thành công
    R->>C: SET K = rev43 (fresh load)
    W->>C: Retry DEL K mù quáng
    Note over C: Xóa cả rev43 mới
```

Ở ví dụ này, retry DEL có thể làm giảm hit rate và tạo miss storm, dù chưa nhất thiết khiến data stale. Nếu key còn mang **version floor/tombstone** hoặc cache region có protocol đặc biệt, xóa mù còn có thể làm mất trạng thái consistency.

### Định hướng xử lý

- Event invalidation có **event ID/source revision**.
- Có **generation-based cache keys**: tăng generation thay vì phải DEL mọi biến thể.
- Chỉ xóa/cập nhật nếu current revision không vượt event revision, khi cần.
- Duy trì version floor để loader cũ không refill entry thấp hơn.
- Retry trong queue bền vững có ordering/coalescing thay vì mỗi request xóa lại.
- Tùy contract, một DEL trùng có thể được chấp nhận nếu chi phí chỉ là miss thêm; nhưng **phải hiểu hậu quả**.

**Không nói DEL là “an toàn tuyệt đối” chỉ vì nó là thao tác lũy đẳng theo mô hình key không có concurrency.**

## 15. `INCRBY` và số đếm không thể retry mù

Trường hợp `OrderPaid` cập nhật `paidOrderCount`:

```redis
INCRBY "paid-count:{tenant-A:2026-12-05}" 1
```

Sau timeout không thể biết counter đã tăng chưa. Nếu retry:

```text
Business fact: một order chuyển PENDING -> PAID
Attempt 1 tăng count 1250 -> 1251, reply mất
Attempt 2 tăng count 1251 -> 1252
DB chỉ có một thay đổi
Redis count sai một đơn
```

Một event broker giao lại message sau crash cũng gây cùng vấn đề, ngay cả khi Redis không timeout.

### Cách giải đúng ở tầng nghiệp vụ

1. Gắn **event ID ổn định** hoặc transition identity.
2. Kiểm event đã được áp dụng chưa.
3. Chỉ áp delta **tối đa một lần** theo event/transition.
4. Đảm bảo kiểm và ghi nằm trong một scope atomic phù hợp.
5. Có **reconciliation với nguồn authoritative** vì Redis vẫn có thể mất state.
6. Có chính sách khi dedup marker hết hạn và event replay trở lại.

**Chỉ thêm exponential backoff không thể sửa double count**. Nó chỉ thay đổi thời gian xảy ra lỗi.

## 16. Ví dụ idempotency key và deduplication

Một event:

```json
{
  "eventId": "evt-payment-943",
  "aggregateId": "order-42",
  "aggregateRevision": 18,
  "eventType": "ORDER_PAID",
  "tenantId": "tenant-A",
  "amountMinor": 250000,
  "currency": "VND"
}
```

Có thể dùng `eventId` để nhận diện duplicate:

```text
If eventId already processed:
    do not apply count/sum delta again

Else:
    validate event transition/revision
    apply delta
    mark eventId processed
```

**Bẫy:** nếu `mark processed` và `apply delta` là hai lệnh Redis riêng:

```text
SET dedup:E1 1 NX
(process crash)
INCRBY count 1 never happens
```

thì event được đánh dấu đã xử lý nhưng counter **chưa tăng**. Nếu đổi thứ tự:

```text
INCRBY count 1
(process crash)
SET dedup:E1 1 NX never happens
```

thì lần redelivery sẽ **tăng lại lần nữa**.

Vì thế, cần **atomic composition** trong một Redis slot hoặc transaction tại nguồn/read model bền vững.

## 17. Redis Lua: atomic check + apply + dedup trong một slot

Một mẫu rút gọn dùng hai key cùng hash tag:

```text
counter key = sales:{t-A:2026-12-05}:paid-count
dedup key   = sales:{t-A:2026-12-05}:processed-events
```

Pseudocode Redis Lua:

```lua
-- KEYS[1] = counter String được khởi tạo từ baseline nguồn
-- KEYS[2] = Set chứa các eventId đã áp dụng
-- ARGV[1] = eventId đã xác minh, không rỗng
-- ARGV[2] = signed delta nguyên dạng chuỗi
--
-- Hai key PHẢI cùng hash slot khi chạy Redis Cluster.
-- Ví dụ chỉ mô tả cơ chế; cần chuẩn hóa retention/recovery.

if redis.call('EXISTS', KEYS[1]) == 0 then
    return { -2, 0 }  -- missing baseline: không INCR từ 0 giả
end

if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then
    return { 0, redis.call('GET', KEYS[1]) }  -- duplicate
end

-- INCRBY atomic cho counter nhưng phải xét lỗi overflow,
-- validation, memory, TTL của dedup và Redis failover.
local after = redis.call('INCRBY', KEYS[1], ARGV[2])
redis.call('SADD', KEYS[2], ARGV[1])
return { 1, after }
```

Một lời gọi script Redis chạy **atomic về interleaving của Redis commands** trên một node phù hợp; hai request script không chen lệnh vào giữa. Nhưng cần phân biệt:

- Redis Lua **không rollback những write đã thực hiện khi script gặp runtime error** ở bước sau.
- Cần kiểm tham số/loại key và những điều kiện có thể lỗi **trước** khi thay đổi state; script trên chưa đầy đủ validation production.
- Nếu `INCRBY` thành công rồi `SADD` lỗi, có thể còn trạng thái partial; cần recovery.
- Dedup set có thể tăng memory lớn, cần retention và event replay horizon.
- Redis crash/failover có thể làm mất counter và dedup marker theo durability mode.
- Marker chỉ chứng minh “event ID từng xử lý trong trạng thái này”, không giải quyết **event đến sai thứ tự**.
- Khi script timeout, caller có thể gửi lại **cùng eventId**; nếu script đầu đã thành công và marker còn, script sau không cộng nữa. Đây là giá trị của idempotency.

**Với báo cáo exact/audit**, ưu tiên duy trì aggregate trong DB transaction có dedup table, rồi Redis chỉ cache snapshot. Lua mẫu chỉ phù hợp trong một hợp đồng về durability/reconciliation rõ ràng.

## 18. Dedupe không thay ordering và nguồn version

Giả sử order chuyển:

```text
rev5 = PENDING
rev6 = PAID
rev7 = REFUNDED
```

Consumer nhận `rev7` trước `rev6`:

```text
Apply rev7: paidCount -1
Apply rev6: paidCount +1
Final count có thể sai trạng thái REFUNDED
```

Dù mỗi event ID được áp một lần, **thứ tự** vẫn sai.

Những chiến lược:

- Broker partition theo aggregate ID, preserving ordering trong phạm vi được bảo đảm.
- Per-aggregate `lastAppliedRevision` và phát hiện gap.
- Reject/buffer/replay event đến muộn theo cơ chế hữu hạn.
- Recompute từ nguồn thay vì áp delta khi không thể xác minh old/new transition.
- Tạo projection snapshot với watermark, idempotency và reconciliation.
- Khi update cache, dùng monotonic revision/floor theo scope.

**Idempotent delivery** không đồng nghĩa **correct business state**. Cần cả version, ordering và nguồn xác minh.

## 19. Dedupe marker cần sống bao lâu?

Nếu event có thể được replay sau 7 ngày nhưng Redis marker chỉ sống 60 giây:

```text
Ngày 1: E1 được xử lý, marker TTL=60s
Ngày 2: marker đã expire
Ngày 7: replay E1 -> được coi là event mới -> double count
```

Vì thế **retention dedup phải bao phủ khoảng thời gian duplicate/replay** theo contract. Nếu không thể giữ marker vô hạn trong Redis, cần:

- Lưu marker bền vững ở DB cùng transaction projection.
- Dùng monotonic per-aggregate revision khi event có thứ tự/gap semantics.
- Snapshot+watermark để định vị phần stream đã được áp.
- Rebuild projection định kỳ từ nguồn.
- Quy định rõ replay/backfill/reset generation.

**TTL của một cached value không nhất thiết là TTL đúng cho marker chống trùng.** Một counter daily có TTL 1 ngày không có nghĩa event của ngày đó không thể được replay sau ngày tiếp theo.

## 20. Trạng thái “đã xử lý” phải gắn với scope nghiệp vụ

`eventId=E1` có thể được dùng ở nhiều pipeline:

```text
E1 -> update paidCount
E1 -> update paidSum
E1 -> invalidate categorySummary
E1 -> audit publication
```

Nếu tất cả consumer dùng chung một marker `processed:E1` nhưng mỗi consumer làm một side effect khác nhau, consumer thứ hai có thể thấy marker và **bỏ qua việc nó chưa làm**.

Thiết kế identity rõ:

```text
dedup:<pipeline-name>:<projection-version>:<event-id>
```

Hoặc transaction/processed offset theo projection. Marker phải xác định **operation/subscriber scope** chứ không chỉ event ID toàn hệ thống.

Nếu một event đổi metric definition v4→v5 cần backfill, marker v4 không nên chặn việc projection v5 tính lại hợp lệ. Ngược lại, nếu retry đúng operation v5, marker cần giữ v5 idempotency.

## 21. Cache-aside PUT: chống stale overwrite quan trọng hơn retry

Hai source loads:

```mermaid
sequenceDiagram
    participant A as Reader A
    participant B as Reader B
    participant DB as PostgreSQL
    participant C as Redis cache
    A->>DB: Read Product rev42
    DB-->>A: rev42
    B->>DB: Read Product rev43
    DB-->>B: rev43
    B->>C: SET key=rev43
    A->>C: Retry SET key=rev42 (đến muộn)
    Note over C: rev43 bị ghi lùi về rev42!
```

Thao tác `SET key value` được lặp với cùng value có thể xem là idempotent **trong isolation**. Nhưng trong môi trường có nhiều writer/loader, một retry cũ **không được ghi đè value mới** nếu freshness contract yêu cầu monotonic revision.

### Các biện pháp

1. Payload có `sourceRevision` hoặc generation đủ nghĩa.
2. Cache put **chỉ nếu candidate không thấp hơn current revision/floor**.
3. Compare-and-set trong một atomic scope của cache khi cần.
4. Giữ tombstone/floor qua invalidation, vì `DEL` mất value hiện tại.
5. Không reset hard deadline khi retry.
6. Với request yêu cầu `minRevision`, không trả cached value thấp hơn.
7. Nếu nguồn có version per-tenant aggregate, dùng đúng revision cho scope ấy.

**Retry-safe là một bài toán theo dữ liệu/concurrency, không chỉ theo cú pháp SET.**

## 22. Version guard bằng Redis script: nguyên tắc

Một cached envelope:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 43,
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "productId": "p-42",
    "priceMinor": 250000
  }
}
```

Adapter có thể giữ:

```text
value key: product:{tenant-A:p-42}:value
floor key: product:{tenant-A:p-42}:revision-floor
```

Với Redis Cluster, hai key cần **cùng hash slot** nếu script truy cập cả hai. Pseudocode:

```text
if candidate.revision < max(currentValue.revision, revisionFloor):
    reject stale put
else:
    put value preserving source hard deadline
    update floor when justified
```

Nếu floor key hết hạn hoặc bị eviction trước khi loader cũ hoàn tất, stale fill vẫn có thể xảy ra. Phải tính retention floor theo maximum stale in-flight window và consistency SLO, hoặc xác minh revision tại nguồn.

**Redis script atomic không thể tạo transaction nguyên tử với PostgreSQL**. Khi cần quyết định giá/tồn kho, nguồn transaction vẫn là thẩm quyền.

## 23. Retry và distributed lock: không xóa lock của người khác

Một cách chống stampede có thể dùng Redis lease:

```redis
SET "lock:{tenant-A:p-42}" "owner-token-abc" NX PX 3000
```

Nếu response bị timeout, caller có thể không biết có giữ lock không. **Không tự tạo token mới rồi retry SET NX như một operation mới và coi đó là cùng acquisition**.

Đúng hơn:

- Một attempt sequence dùng **owner token ổn định**.
- Nếu timeout, xác minh ownership khi có thể theo contract.
- Lock có **lease TTL hữu hạn**.
- Khi release, chỉ DEL nếu stored token trùng owner token.
- Không dùng `DEL lockKey` trần vì lease cũ có thể hết và worker khác đã lấy lock.
- Có fencing token/nguồn kiểm version nếu old worker có thể tiếp tục ghi sau lease expiry.
- Nguồn load có deadline và tránh giữ lock vô hạn.

### Unlock qua token check

```lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token của cùng attempt sequence

if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end

return 0
```

Mẫu này ngăn một caller release lock của owner mới khi token khác. Nhưng nó **không bảo đảm công việc nguồn không chạy quá lease**; nếu cần chống stale writes, phải có fencing ở nguồn.

## 24. Caffeine single-flight và retry của loader

`Caffeine Cache.get(key, loader)` có thể gộp nhiều lời gọi cùng key **trong một cache/JVM**. Đây là cách giảm hàng trăm lượt source loads khi cache cold, nhưng không biến loader thành idempotent.

Một loader đọc thuần từ DB:

```java
ProductCard card = caffeineCache.get(
    key,
    k -> repository.readCard(k)
);
```

Nếu loader timeout, nhóm caller có thể cùng nhận lỗi; khi đồng loạt retry toàn request, có thể xảy ra **retry storm**.

Hướng xử lý:

- Retry source read **bên trong một loader được gộp**, nếu read đủ an toàn.
- Giới hạn attempts/deadline của leader.
- Follower không tự mở một retry loop không giới hạn.
- Bounded waiter count và follower deadline.
- Có circuit breaker/source bulkhead cho **nhiều key khác nhau**.
- Khi loader thành công, kiểm revision/hard deadline trước cache put/return.

**Single-flight per JVM không thay distributed coordination.** Nếu có 20 JVM cùng cold, cùng key vẫn có thể tạo khoảng 20 source loads lý tưởng, không phải một.

## 25. Spring Cache `@Cacheable(sync=true)` không đồng nghĩa retry

Một method:

```java
@Cacheable(
    cacheNames = "productCard",
    key = "#p0.tenantId().toString() + ':' + #p0.productId().toString()",
    sync = true
)
public ProductCard read(ProductKey key) {
    return repository.readCard(key);
}
```

`sync=true` yêu cầu cache provider phối hợp load cùng key theo contract, thường sử dụng `Cache.get(key, Callable)`. Nó **không tự thêm retry**, không bảo đảm distributed single-flight và không bảo đảm source operation lũy đẳng.

Thực tế cần kiểm:

- Provider Spring Cache thực sự được dùng (Caffeine, Redis, custom?).
- `sync=true` có được provider hỗ trợ đúng không.
- Một cache name, không kết hợp với `unless` theo giới hạn operation.
- Loader source timeout tạo exception gì?
- Cache error đi qua `CacheErrorHandler` thế nào?
- Nếu có `@Retryable` hoặc Resilience4j, thứ tự advice có đúng không?
- Lời gọi có đi qua Spring proxy không, hay self-invocation bỏ qua interceptor?

**Không dùng annotation như bằng chứng resilience.** Cần integration test đếm actual source calls dưới concurrency, fault injection và retry.

## 26. Lỗi cache GET và lỗi source loader không cùng retry policy

Một call qua Spring Cache có thể:

```text
Cache.get(key) fails:
    -> Redis timeout, cache unavailable.

Cache.get(key) succeeds with MISS:
    -> source loader starts.

Source loader fails:
    -> PostgreSQL timeout, source unavailable.

Source loader succeeds but cache.put fails:
    -> Cache write error, source value đã có.
```

Nếu retry **toàn bộ service method** mỗi lần lỗi, một source loader đã thành công nhưng cache put thất bại có thể bị gọi lại, dù business không cần. Nếu loader có side effect, có thể tạo duplicate.

### Chọn ranh giới retry

- **GET cache:** retry ngắn cho lỗi transient network/cluster, hoặc bỏ qua cache tới fallback có budget.
- **SOURCE READ:** retry riêng nếu safe, với rate/concurrency budget.
- **CACHE PUT:** tùy best-effort cache; thường không nên fail response đọc thành công chỉ vì PUT lỗi, nhưng cần monitor.
- **EVICT/INVALIDATION:** có consistency contract và durable retry/event pipeline.
- **SOURCE WRITE:** dùng transaction/idempotency key/CAS, không retry mù.

Một `catch(Exception) -> retryServiceCall()` không phân biệt nguồn lỗi sẽ tạo hành vi khó dự đoán.

## 27. Circuit breaker và bulkhead không phải đối thủ của retry

Retry là giải pháp cho **lỗi tạm thời thưa**. Circuit breaker và bulkhead giải quyết **lỗi lan rộng/quá tải**:

```mermaid
flowchart TD
    A[Request] --> B{Circuit cho cache đang OPEN?}
    B -->|Có| F[Đường fallback với source budget]
    B -->|Không| C[GET với retry limit/deadline]
    C -->|HIT| H[Return value]
    C -->|MISS| F
    C -->|ERROR hết budget| F
    F --> G{Source bulkhead còn permit?}
    G -->|Có| S[Coalesced bounded source read]
    G -->|Không| R[Degraded/503 theo nghiệp vụ]
```

- **Circuit breaker:** ngăn liên tục thử backend đang lỗi.
- **Bulkhead:** giới hạn concurrent loads/tài nguyên nguồn.
- **Single-flight:** gộp nhiều request cùng key.
- **Retry:** chỉ lặp trong số lần và deadline cho phép.
- **Fallback:** trả từ nguồn/stale/error theo use case.
- **Idempotency:** ngăn retry tạo tác dụng phụ trùng.

**Một policy retry mà không có source protection có thể biến cache outage thành DB outage.**

## 28. Retry policy theo loại thao tác, không phải theo một annotation chung

Một hệ thống có thể có bốn policy khác nhau:

| Đường thực thi | Attempts minh họa | Retryable condition | Khi hết budget |
| --- | --- | --- | --- |
| `Redis GET` cho cache-aside | Tối đa 2 lượt (gồm lần đầu) | Temporary connect/command timeout | Fallback source có giới hạn |
| `PostgreSQL read` sau cache miss | Tối đa 2 lượt nếu idempotent | Transient read error, còn request deadline | Explicit SOURCE_UNAVAILABLE |
| `Redis SET` cached snapshot | Thường 1 lượt, hoặc retry có guard | Cùng revision, không vượt hard deadline | Trả source value nếu best-effort; ghi metric |
| `Redis EVICT` sau commit | Retry qua job/outbox có idempotent contract | Transport/cluster transient | Keep pending + reconciliation |
| `Redis INCRBY` từ event | Không retry trần; dùng dedup pipeline | Cùng eventId sau check+apply atomic | Đưa vào retry/reconciliation queue |
| `Distributed lease` | Token cố định, deadline ngắn | Retry acquisition chỉ theo token protocol | Giới hạn wait hoặc bỏ qua cache fill |
| `Checkout/payment action` | Chỉ khi có idempotency transaction protocol | Status ambiguous → query outcome trước | Không tạo hai charge/order |

Những giá trị attempts trên là **ví dụ chính sách**, không phải ngưỡng tiêu chuẩn. Thực tế phải lấy từ đo latency p95/p99, source capacity, Redis SLO và business deadline.

### Thêm một chi tiết thường bị bỏ qua

Một lỗi `GET` cache có thể được xử lý bằng **fallback source** thay vì retry cache. Trong điều kiện Redis outage diện rộng, policy “0 retry Redis, đi vào fallback bulkhead” có thể tốt hơn “retry hai lần rồi fallback”, vì giảm tải một backend đang chết và tiết kiệm thời gian cho nguồn.

**Retry là lựa chọn, không phải hành động bắt buộc mỗi khi thấy exception.**

## 29. Mẫu Java synchronous retry có giới hạn

Một helper cho **đường blocking I/O** có thể biểu diễn rõ attempt count và overall retry wait budget:

```java
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Predicate;

final class BoundedRetry {
    private BoundedRetry() {}

    static <T> T call(
            Callable<T> operation,
            Predicate<Exception> retryable,
            int maxAttempts,
            Duration overallBudget,
            Duration maxBackoff) throws Exception {

        if (maxAttempts < 1 || overallBudget.isNegative()
                || overallBudget.isZero()) {
            throw new IllegalArgumentException("Invalid retry budget");
        }

        long deadline = System.nanoTime() + overallBudget.toNanos();
        Exception lastError = null;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            if (System.nanoTime() >= deadline) {
                break;
            }

            try {
                // Operation itself MUST have a bounded I/O timeout.
                return operation.call();
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (Exception error) {
                lastError = error;

                if (attempt == maxAttempts || !retryable.test(error)) {
                    throw error;
                }

                long remaining = deadline - System.nanoTime();
                if (remaining <= 0) {
                    break;
                }

                long cap = Math.min(
                    remaining,
                    maxBackoff.toNanos()
                );
                if (cap <= 0) {
                    break;
                }

                // Full jitter trong [0, cap), để phân tán retry.
                long delay = ThreadLocalRandom.current().nextLong(cap);

                if (delay > 0) {
                    TimeUnit.NANOSECONDS.sleep(delay);
                }
            }
        }

        if (lastError != null) {
            throw lastError;
        }
        throw new IllegalStateException("Retry deadline exceeded");
    }
}
```

Đây là một **mẫu giáo dục**, không phải policy production đầy đủ: nó không tự áp timeout cho `operation.call()`. Nếu Redis call block 10 giây, `overallBudget=100ms` không thể cưỡng chế kết thúc nó. Phải cấu hình connect/command timeout của driver, deadline/cancellation và concurrency budget ngoài helper này.

### Cách gọi có classifier

```java
String payload = BoundedRetry.call(
    () -> redis.opsForValue().get(key),
    error -> isTransientRedisReadError(error),
    2,                                  // 2 attempts including first
    Duration.ofMillis(100),
    Duration.ofMillis(20)
);
```

`isTransientRedisReadError` phải do ứng dụng triển khai theo driver/Spring Data Redis version thật. Không dùng `error -> true`, vì schema bug, lỗi ACL hoặc `IllegalArgumentException` không trở nên khả phục hồi chỉ nhờ thử thêm.

**Không dùng helper blocking trên WebFlux event loop**. Với Reactor, cần retry không chặn và cancellation phù hợp.

## 30. Reactor `retryWhen`: scope đúng đường lỗi

Một ví dụ pipeline Redis reactive:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<String> cacheGetReactive(String key) {
    return Mono.defer(() ->
        reactiveRedis.opsForValue().get(key))
        .retryWhen(
            Retry.backoff(1, Duration.ofMillis(15))
                .maxBackoff(Duration.ofMillis(40))
                .jitter(0.5)
                .filter(this::isTransientRedisReadError)
        )
        .timeout(Duration.ofMillis(100));
}
```

Trong Reactor, `Retry.backoff(1, ...)` biểu diễn **tối đa một retry sau lần subscribe đầu**, tức tối đa hai attempts cho lỗi được phép. `timeout(100ms)` ở ngoài đặt deadline cho **toàn publisher đang được subscription**, với điều kiện driver I/O/cancellation có cấu hình phù hợp.

### Vì sao phải đặt retry ở đúng vị trí?

```java
// CẢNH BÁO: retry toàn pipeline có thể lặp cả fallback source.
cacheGetReactive(key)
    .switchIfEmpty(loadFromDatabase(key))
    .retryWhen(retryPolicy);
```

Nếu cả Redis GET và DB fallback đều nằm trước `retryWhen`, **một lỗi DB có thể làm retry cả Redis + DB**, dù mục đích policy ban đầu chỉ là thử Redis GET. Cần scope operation:

```text
Redis GET + bounded retry
  -> classify HIT / MISS / CACHE_UNAVAILABLE
  -> source loader with separate bounded policy
  -> optional cache put policy
```

**`Mono.empty()` từ Redis lookup và `onError` là hai tín hiệu khác nhau**. Không dùng `onErrorResume(error -> Mono.empty())` mà không gắn nhãn/cache error metrics, vì nó biến unavailable thành miss giả.

## 31. `CompletableFuture` và cancellation khi retry

Một async method có thể trả `CompletableFuture<ProductCard>` trong khi source load chưa hoàn tất. Nếu gọi lại mỗi khi một future fail, cần xác định:

- Future nào thuộc **cùng logical operation**?
- Các attempts có dùng cùng key/idempotency token không?
- Caller timeout có cancel cả leader đang được nhiều caller chia sẻ không?
- Những attempts cũ có tiếp tục ghi cache sau khi attempt mới đã thành công không?
- Có giới hạn số future in-flight và executor queue không?

### Race giữa attempt cũ và mới

```text
T0  Attempt A bắt đầu DB read rev42
T1  A bị caller timeout, nhưng JDBC call chưa bị cancel
T2  Attempt B bắt đầu, đọc rev43 -> cache put rev43
T3  A hoàn tất muộn -> cache put rev42
```

Dù cả A và B đều là **read-only source queries**, cache fill của A có thể ghi stale. Vì thế, retry-safe read path cũng cần **version-aware cache put hoặc generation guard** khi freshness contract yêu cầu.

### Cảnh báo về executor

`CompletableFuture.supplyAsync` dùng common pool nếu không truyền executor. Với JDBC blocking:

- Dùng executor riêng có bound queue và permits phù hợp.
- Không tự nhân nhiều attempts khi queue đã đầy.
- Timeout ở future không đồng nghĩa JDBC operation chắc đã dừng.
- Kiểm interruption/cancellation support của JDBC/driver.
- Không giữ stale loader chạy vô hạn sau khi mọi caller đã bỏ cuộc.

**Lũy đẳng của câu lệnh SELECT không đảm bảo kết quả cache luôn monotonic dưới các retry xen kẽ.**

## 32. Spring `@Retryable`, Resilience4j và thứ tự interceptor

Trong Spring có thể dùng Spring Retry, Resilience4j hoặc một adapter tường minh. Ví dụ một annotation retry về mặt ý tưởng:

```java
// Pseudocode hướng policy, phải dùng API/annotation
// phù hợp phiên bản Spring Retry đang cài đặt.
@Retryable(
    retryFor = TransientSourceReadException.class,
    maxAttempts = 2
)
public ProductCard loadSource(ProductKey key) {
    return repository.readCard(key);
}
```

Không mặc định copy đoạn này là đã đủ. Phải xác minh:

1. Có dependency/config kích hoạt Spring Retry phù hợp.
2. Kiểu exception `TransientSourceReadException` đã được định nghĩa và mapping đúng.
3. `@Cacheable` và `@Retryable` trên cùng method có **advice order** nào?
4. Có self-invocation làm mất interceptor không?
5. Có tự retry cả cache GET/PUT hay chỉ loader?
6. Timeout và backoff tổng có nằm trong request deadline không?
7. Có circuit breaker/bulkhead ở nguồn không?
8. Có idempotency guard nếu source method không chỉ là read không?

**Một cách rõ nghĩa hơn** là tách bean:

```text
AuthorizedProductFacade
    -> CachedProductReader
        -> BoundedSourceLoader
            -> ProductRepository
```

Ở đó loader xử lý retry nguồn, cache adapter xử lý retry cache, và façade quyết định fallback theo domain. Test thực tế dễ quan sát số Redis GETs/source queries hơn là chồng nhiều annotation lên một method.

## 33. Spring `CacheErrorHandler` và retry không được che lỗi

Khi `CacheErrorHandler` suppress một cache GET exception, Spring Cache có thể tiếp tục gọi method như cache miss. Điều đó có thể hữu ích cho availability, nhưng:

- **Không phải Redis đã trả MISS**.
- Không tự có source retry limit/bulkhead.
- Cache backend có thể đang unavailable hàng loạt.
- GET error bị che có thể làm hit-rate dashboard hiểu sai.
- Một source loader có thể bị thử lại bởi annotation/retry bên ngoài.
- Cache PUT/EVICT error sau đó có ngữ nghĩa khác.

### Policy phân biệt theo operation

```text
GET cache error:
    record CACHE_UNAVAILABLE
    fallback only with source budget

PUT after successful source read:
    record cache_write_error
    return source value if cache is best-effort
    guard revision and hard deadline if retrying put

EVICT after DB commit:
    never silently claim coherence if failed
    queue durable invalidation / version check
    reconcile and alert

CLEAR region error:
    do not assume region is empty
    avoid unsafe blind retries when refill races exist
```

**Đừng “bỏ qua lỗi để chịu lỗi” đối với invalidation và correctness-critical operations** nếu một bản cached cũ có thể gây quyết định sai.

## 34. Redis Cluster và retry trong thời điểm failover

Khi Redis Cluster reshard hoặc failover, client có thể gặp:

```text
MOVED
ASK
TRYAGAIN
CLUSTERDOWN
READONLY
Connection reset
Timeout
```

Các phản hồi có semantics khác nhau:

- `MOVED`/`ASK`: client cluster-aware điều hướng theo protocol.
- `TRYAGAIN`: một trạng thái tạm thời có thể cần backoff.
- `CLUSTERDOWN`: cluster không phục vụ, nên tránh retry dồn dập.
- `READONLY`: thao tác write đang tới node không nhận ghi.
- Connection reset/timeout: outcome chưa rõ, đặc biệt với write có side effect.
- Pool saturation: retry cùng pool có thể làm nghẽn trầm trọng hơn.

**Một retry redirect nội bộ của driver cũng được tính vào chi phí**, dù tầng ứng dụng chỉ thực hiện một lời gọi.

### Command read và write vẫn khác nhau

Sau `GET` timeout, retry có thể chấp nhận nếu budget đủ. Sau một Lua script increment hoặc lock acquire timeout, phải dùng **same operation token + idempotency check** hoặc tra cứu trạng thái, không giả định lệnh chưa chạy.

Với Redis Cluster scripts truy cập nhiều keys, chúng phải ở cùng hash slot khi cần atomic multi-key. Đặt hash tag quá rộng như `{tenant-A}` cho mọi hoạt động có thể tạo **hot slot**; chọn cùng-slot scope đủ hẹp theo business aggregate.

## 35. Một lỗi cache có thể làm hàng nghìn attempts

Giả sử traffic:

```text
API QPS = 40.000
Caffeine L1 hit = 85%
Redis L2 hit = 90% trên L1 misses
Source safe capacity = 800 loads/s
```

Trạng thái bình thường:

\[
Q_{L2}=40.000(1-0{,}85)=6.000\text{ GET/s}
\]

\[
Q_{source}=6.000(1-0{,}90)=600\text{ loads/s}
\]

Nguồn còn khoảng 200 loads/s headroom so với ngân sách 800/s.

Nếu Redis outage:

\[
Q_{\text{source candidates}}=6.000\text{ loads/s}
\]

Cao gấp 10 lần baseline 600/s và **7,5 lần safe capacity**. Nếu mỗi cache miss/error còn retry Redis hai lần:

\[
Q_{\text{Redis GET attempts}}\le6.000\times2=12.000/s
\]

Chưa tính retries của driver. Redis đang lỗi nhận **nhiều attempts hơn traffic gốc**, trong khi nguồn vẫn chịu hàng nghìn fallback candidates nếu thiếu bulkhead.

**Retry cache không được biến thành phép nhân vô hạn của tải hệ thống**. Khi lỗi diện rộng, circuit breaker và fallback gating thường có giá trị hơn thêm attempts.

## 36. Rate budget khác concurrency budget

Một DB chịu:

- `800 reads/s` trong steady state.
- `120 concurrent queries` tại một thời điểm.

Hai điều kiện không thay thế nhau. Nếu mỗi query mất 300ms, ở tải 800/s có thể có trung bình:

\[
L \approx \lambda W=800\times0{,}3=240
\]

concurrent queries theo **Little's Law** trong mô hình ổn định. Đó là **240**, vượt trần 120. Nghĩa là bộ số giả định này **không nhất quán** nếu 300ms là thời gian service giữ concurrency slot cho mọi query ở tải 800/s; có thể 300ms bao gồm queue wait hoặc capacity thực phải thấp hơn.

Một thiết kế đúng cần đo:

- QPS nguồn.
- Active DB queries.
- Query service time vs end-to-end latency.
- Connection pool wait.
- Retry queue wait.
- Source bulkhead rejections.
- P95/p99 thay vì chỉ mean.

**Không chọn permit count chỉ từ target QPS rồi giả concurrency phù hợp.**

### Nhiều JVM

Nếu có 20 JVM × 10 source permits/JVM:

\[
C_{\max,\text{cluster}}\approx200
\]

Đây chỉ là trần từ local semaphores, vẫn vượt 120 nếu DB chịu an toàn 120 concurrent. Khi autoscale số JVM tăng, cluster-wide load ceiling cũng tăng. Cần quota tính theo số replicas hoặc giới hạn từ nguồn/coordinator.

## 37. Follower retries sau single-flight leader lỗi

Một leader có thể tập hợp nhiều follower:

```text
1 loader for hot key K
300 follower requests wait
Leader gets DB timeout
All 301 callers receive failure
Each caller retries immediately
=> up to 301 new source attempts
```

Đây là **retry amplification sau single-flight failure**.

### Các cách bảo vệ

- Leader retry read trong budget, followers không tự chạy lại loader ngay.
- Bounded follower waiting và request deadline.
- Một khoảng **failure cooldown** theo key, không giả negative result.
- Jitter trong retry toàn request nếu thực sự cần.
- Bulkhead giới hạn total in-flight distinct keys.
- Fallback stale chỉ khi nghiệp vụ cho phép và hard deadline còn hợp lệ.
- Với cache outage diện rộng, circuit breaker để tránh mọi follower cùng gọi Redis.

**Failure cooldown không được biến SOURCE_UNAVAILABLE thành NOT_FOUND**. Có thể trả lỗi tạm thời có thời hạn ngắn trong một adapter được kiểm soát, nhưng cần đặt tên rõ và không cache như business negative.

## 38. Negative cache: không retry nguồn vì đã có NOT_FOUND hợp lệ

Một nguồn trả:

```text
DB query succeeded:
    product p-42 not found in tenant-A
```

Có thể lưu outcome:

```json
{
  "kind": "NOT_FOUND",
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:05Z"
}
```

Lượt sau trong 5 giây có thể trả NOT_FOUND từ negative cache, nếu hợp đồng cho phép. Đây là **HIT của domain NOT_FOUND**, không phải cache MISS.

Không làm:

```text
Redis timeout -> treat as NOT_FOUND
DB timeout -> treat as NOT_FOUND
retry NOT_FOUND 3 times -> if still none, cache forever
```

Đối với một product mới được tạo, negative cache có thể làm client thấy 404 trong cửa sổ TTL; cần ngắn, invalidate sau CREATE hoặc read-your-writes minRevision/bypass khi yêu cầu.

**Không lấy lỗi nguồn để lấp đầy cache bằng một đáp án nghiệp vụ giả.**

## 39. Retry source write cần idempotency key bền vững

Dù trọng tâm là cache, các source writes thường tạo invalidation events. Nếu API nhận POST tạo đơn rồi timeout lúc commit, client retry phải tránh tạo hai order.

Mẫu logical operation:

```http
POST /api/orders HTTP/1.1
Idempotency-Key: req-9a7f
Content-Type: application/json

{"productId":"p-42","quantity":1}
```

Một implementation cần lưu **identity và outcome** trong nguồn bền vững/transaction theo contract, gắn với actor/tenant và request fingerprint. Khi nhận lại cùng key:

- Cùng request body/actor → trả hoặc tra cứu outcome đã hoàn tất.
- Khác payload nhưng cùng key → từ chối conflict.
- Request đang xử lý → áp policy pending/wait/query outcome.
- Không tồn tại outcome và lần trước chắc chắn chưa commit → có thể thực hiện.
- Không khẳng định “đã thất bại” chỉ vì client timeout.
- Key retention đủ cho cửa sổ retry của client.

### Không dựa duy nhất vào Redis `SET NX` cho nghiệp vụ cần durability

Một Redis marker mất sau failover/eviction/TTL có thể cho duplicate creation. Nếu order/payment phải exactly-once ở business level, cần **unique constraint/transactional idempotency record tại nguồn có thẩm quyền** và xử lý outcome chưa rõ.

Redis có thể hỗ trợ throttle/short-term dedupe, nhưng không tự biến source write thành an toàn trước mọi crash.

## 40. Transactional outbox và idempotent consumer

Với thay đổi nguồn cần cập nhật cache sau commit:

```mermaid
flowchart LR
    API[Write API] --> TX[DB transaction: business row + outbox event]
    TX --> DB[(Authoritative DB)]
    DB --> PUB[Outbox publisher / CDC]
    PUB --> BROKER[Durable event transport]
    BROKER --> CON[Idempotent consumer]
    CON --> PROJ[(Reporting projection)]
    CON --> INV[Invalidate/bump cache generation]
    PROJ --> CACHE[Redis/Caffeine cache reads]
    INV --> CACHE
```

Ưu điểm:

- Mutation và outbox record cùng DB transaction khi thiết kế đúng.
- Consumer có thể retry sau network fail.
- Event ID/revision giúp ngăn duplicate effect.
- Có thể replay và reconciliation nếu cache miss hoặc Redis outage.

Nhưng:

- Outbox publisher có thể gửi trùng; **consumer phải idempotent**.
- Consumer có thể xử lý projection thành công nhưng fail invalidation; cần recovery.
- Redis không cùng DB transaction.
- Cache invalidation có thể đến trước projection update nếu thứ tự sai.
- Source watermark và generation phải gắn đúng scope.
- Cache L1 ở JVM khác không tự invalidated chỉ vì Redis L2 `DEL`.

**Durable retry tốt hơn loop vô hạn trong request thread** cho những tác vụ invalidation cần bảo đảm eventually delivered.

## 41. Tính lũy đẳng của invalidation theo revision

Một event:

```json
{
  "eventId": "evt-943",
  "tenantId": "tenant-A",
  "productId": "p-42",
  "sourceRevision": 43,
  "kind": "PRODUCT_UPDATED"
}
```

Nếu cùng event được replay:

```text
First delivery:
    cache generation floor becomes 43

Second delivery:
    floor remains max(43,43) = 43
```

Một phép cập nhật dạng:

\[
floor_{\text{new}}=\max(floor_{\text{old}},eventRevision)
\]

là **lũy đẳng theo cùng event revision** nếu revision monotonic/đúng scope và thao tác max thực hiện nguyên tử. Nó thích hợp hơn `INCR generation 1` cho mỗi delivery, vì retry event trùng không làm generation nhảy thêm.

Nhưng cần thận trọng:

- Revision 43 của product p-42 chỉ so được với revision 43 của **cùng aggregate/scope**.
- Revision ở hai tenants không nhất thiết cùng không gian thứ tự.
- `max` không thay kiểm sự kiện đã thực hiện **đầy đủ các side effects khác**.
- Nếu value floor mất do eviction/failover, cần phục hồi từ nguồn.
- Nếu một mutation ảnh hưởng nhiều cache keys, phải xét coherence nhóm.
- Version floor quá mới so với projection có thể làm read miss lặp, cần đồng bộ event ordering.

**Monotonic set-to-max** giảm rủi ro duplicate retries so với counter bump, nhưng không tự sửa tất cả consistency races.

## 42. Ma trận kiểm thử theo thao tác và fault stage

| Case | Thao tác | Fault injection | Kỳ vọng |
| --- | --- | --- | --- |
| 1 | Redis GET | Nil reply hợp lệ | MISS, không retry cache vô nghĩa |
| 2 | Redis GET | Timeout trước reply | Retry tối đa N/overall deadline |
| 3 | Redis GET | NOAUTH | Không retry nóng |
| 4 | Redis GET | MOVED/ASK | Cluster-aware redirect trong budget |
| 5 | Redis GET | CLUSTERDOWN | Breaker/bounded fallback, không fake miss |
| 6 | Redis GET | Codec JSON sai | CACHE_DECODE_ERROR, không retry network |
| 7 | Redis SET | Reply mất sau write | Không reset hard deadline |
| 8 | Redis SET | New revision put xen giữa retry cũ | Stale candidate bị chặn |
| 9 | Redis SET NX | Lần đầu thành công, reply mất | Retry dùng same owner token và kiểm outcome |
| 10 | Redis DEL | New value put xen giữa DEL và retry | Không xóa mù nếu consistency/efficiency yêu cầu guard |
| 11 | Redis INCRBY | Reply mất sau increment | Cùng eventId không tăng hai lần |
| 12 | Lua dedup | Same event ID hai lần | Second attempt không apply delta |
| 13 | Lua dedup | Marker TTL hết trước replay | Phát hiện giới hạn retention/rebuild |
| 14 | Lua script | Error sau partial write | Không giả rollback; recovery có test |
| 15 | Redis Cluster | Script keys khác slot | Fail/policy rõ, không giả atomic |
| 16 | Distributed lock | Owner A lease hết, B acquire | A unlock không xóa B lock |
| 17 | Cache put | Redis unavailable sau DB load | Source result được trả nếu best-effort |
| 18 | Cache evict | Lỗi sau DB commit | Durable retry/version floor |
| 19 | Source read | Timeout transient | Retry đúng source policy, không nhân cả pipeline |
| 20 | Source write | Client timeout sau COMMIT | Idempotency key chặn duplicate |
| 21 | Event consumer | Message redelivery | Không double count |
| 22 | Event consumer | rev7 đến trước rev6 | Gap/version handling đúng |
| 23 | Spring Cache | `@Cacheable(sync=true)` với same key | Đếm actual loaders/provider semantics |
| 24 | Spring Retry | Self-invocation | Phát hiện proxy bypass |
| 25 | WebFlux | `retryWhen` scope sai | Test không retry DB fallback ngoài dự kiến |
| 26 | Cache outage | 40k requests/s | Source bulkhead không vượt budget |
| 27 | Breaker OPEN | Incoming traffic liên tục | Không liên tục retry Redis |
| 28 | Request deadline | Retry backoff sắp hết hạn | Không khởi tạo attempt vượt deadline |
| 29 | Caller cancelled | In-flight shared future | Không làm hủy nhầm các follower khác |
| 30 | Cache HIT stale | Request `minRevision` cao hơn | Không trả value thấp revision |
| 31 | Negative cache | DB NOT_FOUND hợp lệ | HIT NOT_FOUND có TTL/invalidation |
| 32 | Domain 0 | COUNT=0 từ nguồn | Không coi là cache miss |
| 33 | Fallback | Cache và nguồn cùng timeout | Degraded/5xx, không tạo kết quả giả |
| 34 | Replica failover | Một write Redis chưa durable | Có reconciliation/source recovery |
| 35 | Autoscale | JVM replicas tăng gấp đôi | Source permits cluster không vượt trần |

Một unit test chỉ gọi mock với exception **không chứng minh unknown-outcome write**. Với những case này cần Redis thật, proxy/fault injection hoặc test rig kiểm soát điểm mất reply.

## 43. Test số attempts và deadline bằng fixture kiểm soát

Một test mục tiêu:

```java
@Test
void transientCacheReadFailureRetriesAtMostOnce() throws Exception {
    AtomicInteger attempts = new AtomicInteger();

    String result = BoundedRetry.call(
        () -> {
            int n = attempts.incrementAndGet();

            if (n == 1) {
                throw new TemporaryCacheReadException("timeout");
            }
            return "cached-value";
        },
        error -> error instanceof TemporaryCacheReadException,
        2,
        Duration.ofSeconds(1),
        Duration.ofMillis(10)
    );

    assertEquals("cached-value", result);
    assertEquals(2, attempts.get());
}
```

`TemporaryCacheReadException` và JUnit imports là thành phần test fixture cần khai báo. Test này chỉ minh họa **attempt ceiling**; cần thêm:

- Không retry lỗi codec/non-retryable.
- Không retry sau khi request hết deadline.
- Không gọi operation thêm khi interrupt/cancel.
- Theo dõi thực tế driver có retry nội bộ không.
- Backoff/jitter có phân bố chấp nhận được.
- Retry budget được chia sẻ giữa layers hay không.
- Test 1000 request đồng thời để đo amplification thay vì chỉ một fixture.

### Test wrong behavior

```text
Given cache GET timed out
When retry budget exhausted
Then cache outcome = CACHE_UNAVAILABLE
And NOT cache outcome = MISS
And source fallback is called only if source permit granted
And a SOURCE_TIMEOUT does NOT become NOT_FOUND
```

**Assertion về phân loại outcome và source load quan trọng không kém số attempts.**

## 44. Test fault stage: “đã thực thi nhưng mất reply”

Một kỹ thuật test quan trọng cho idempotency:

```text
1. Gửi event E1 đến Redis script/counter.
2. Cho Redis thực thi side effect thành công.
3. Chặn hoặc làm mất reply trước khi caller thấy kết quả.
4. Buộc caller retry cùng eventId.
5. Xác minh final state chỉ phản ánh E1 một lần.
6. Lặp khi Redis failover/marker expiry trong các giới hạn hỗ trợ.
```

Nếu test chỉ mô phỏng “Redis chưa nhận lệnh đã timeout”, nó bỏ qua **trường hợp nguy hiểm nhất của non-idempotent write**. Cần phân biệt:

- **Failure before send:** có thể biết lệnh chưa chạy nếu client cung cấp trạng thái đáng tin.
- **Failure after send, before reply:** outcome unknown.
- **Failure after success reply:** caller biết lệnh thành công; retry không cần thiết.
- **Partial multi-system workflow:** Redis/DB/broker có thể đã hoàn thành các bước khác nhau.

Không phải mọi fault injection tool đều cho điều khiển chính xác từng điểm; ghi rõ điều test có thể và không thể chứng minh.

## 45. Observability cho retry và idempotency

| Metric | Điều cần hiểu |
| --- | --- |
| `cache_operation_total{op,outcome}` | GET HIT/MISS/ERROR, PUT/EVICT success/fail |
| `cache_retry_attempt_total{op,error_family}` | Số attempts tăng vì lỗi gì |
| `cache_retry_exhausted_total` | Bao nhiêu operation hết budget |
| `cache_retry_recovered_total` | Bao nhiêu operation thành công sau retry |
| `cache_retry_delay_seconds` | Backoff tổng đang kéo p99 tới đâu |
| `cache_get_latency_seconds` p95/p99 | Redis chậm hơn hoặc mất timeout budget? |
| `redis_command_timeouts_total` | Redis lỗi theo region/node/classifier |
| `redis_cluster_redirect_total` | Đang reshard/failover hoặc route lỗi? |
| `idempotency_duplicate_suppressed_total` | Bao nhiêu event trùng bị chặn |
| `idempotency_marker_missing_total` | Dedup retention/baseline có vấn đề? |
| `event_out_of_order_total` | Revision gaps/ordering cần xử lý |
| `cache_stale_write_rejected_total` | Version guard đã ngăn ghi lùi |
| `cache_invalidation_retry_pending` | Có event consistency chưa xử lý |
| `source_load_total{reason,outcome}` | Source tải do miss hay cache error? |
| `source_bulkhead_rejected_total` | Fallback đã vượt budget? |
| `source_load_inflight` / DB pool wait | Nguồn có đang bị quá tải không |
| `http_429_total` / `http_503_total` | Người dùng thấy overload/degraded ra sao |
| `cache_revision_gap` / `commit_to_visible_lag` | Retry/invalidation có giữ freshness không |

### Đo retry amplification

\[
A_{\text{retry}} =
\frac{N_{\text{physical attempts}}}
{N_{\text{logical operations}}}
\]

Nếu 1.000 logical Redis GET tạo 1.700 attempts:

\[
A_{\text{retry}}=1{,}7
\]

Tăng amplification có thể xảy ra **trước** khi lỗi cuối cùng tới user. Đây là chỉ số hữu ích cùng với cache availability và source QPS.

Không đưa raw event ID, cache key, user ID hoặc tenant ID vào metric labels cardinality vô hạn. Dùng `cacheRegion`, `operation`, `errorFamily` và sampling/log correlation có kiểm soát.

## 46. Runbook khi retry storm xảy ra

1. Xác nhận **điểm lỗi**: Redis GET, source DB, serializer, cluster route hay external API?
2. Kiểm số physical attempts trên một logical request và các layers đang retry.
3. Kiểm Redis timeout, pool wait, `MOVED/ASK`, failover và network.
4. Bật/điều chỉnh circuit breaker theo policy để giảm attempts tới backend đang lỗi.
5. Giới hạn source bulkhead và queue; không thả toàn bộ cache errors xuống DB.
6. Kiểm retry classifier: có retry nhầm `NOAUTH`, decode error, MISS, NOT_FOUND không?
7. Tạm giảm attempts/cắt nested retry ở điểm phù hợp, giữ deadline.
8. Kiểm các **non-idempotent writes** đã được retry mù và có double count không.
9. Xác minh dedup marker, event outbox lag và reconciliation status.
10. Kiểm stale fill/invalidation sau source commit.
11. Khi backend hồi phục, half-open probes và controlled warmup có giới hạn.
12. Đo lại retry amplification, Redis p99, DB QPS, freshness và user error rate.

**Không xử lý retry storm chỉ bằng tăng timeout**. Nếu hệ thống đang quá tải, timeout dài hơn có thể làm queue giữ tài nguyên lâu và p99 tệ hơn.

## 47. Runbook khi nghi ngờ xử lý trùng event

Một dashboard báo doanh thu tăng gấp đôi sau Redis timeout:

1. Tìm source facts và authoritative transaction IDs liên quan.
2. So event IDs được publish/consumer nhận với outbox/CDC.
3. Xác định side effect `INCRBY` hoặc script đã thực thi bao nhiêu lần.
4. Kiểm marker dedup có sống đủ replay window và cùng namespace không.
5. Kiểm có write partial khi script lỗi hay Redis failover không.
6. Kiểm event revision gap/out-of-order.
7. So aggregate materialized/Redis với truy vấn nguồn chính xác.
8. **Không tự trừ một delta trong Redis** trước khi xác định nguyên nhân, vì có thể đang có correction khác.
9. Rebuild/reconcile projection từ facts, bump cache generation và invalidate phù hợp.
10. Tạo test “write succeeded, reply lost” từ chuỗi lỗi đã phát hiện.

Nếu số liệu liên quan thanh toán/tồn kho, ưu tiên nguồn transaction và khả năng audit; không dùng “Redis count hiện tại” để quyết định nghiệp vụ mạnh khi pipeline chưa xác minh.

## 48. Bài tập tình huống: Redis Cluster timeout và order events trùng

Hệ thống giả định:

```text
20 Spring Boot JVM
Caffeine L1 per JVM, Redis Cluster L2 shared
PostgreSQL authoritative orders/payments

Traffic:
    40.000 GET/s
    Caffeine L1 hit = 85%
    Redis L2 conditional hit = 90% (trên L1 misses)
    Source safe steady QPS = 800 reads/s
    Source safe concurrency = 120 queries
    Source query duration (giả định) = 300ms

Retry hiện tại:
    Gateway retry 3 times
    Spring API retry 3 times
    Redis client retry 3 times
    Consumer retries E1 until ACK

Fault:
    Redis Cluster failover tạo GET/INCRBY timeouts trong 30s
    Một lệnh INCRBY của E1 thực sự thành công nhưng reply mất
    Reader rev42 bị chậm và retry SET sau rev43
    Một số writer COMMIT rồi EVICT cache thất bại

Business:
    ProductCard được stale <= 30s nếu có asOf
    Order/payment creation phải idempotent
    Inventory/checkout quyết định tại DB transaction
    Event OrderPaid có thể redeliver 7 ngày
```

### Câu hỏi

1. Redis GET nil khác Redis GET timeout như thế nào?
2. Có nên retry một cache miss không? Vì sao?
3. Nếu `GET` chỉ là read, vì sao vẫn phải giới hạn retry?
4. `INCRBY` có tính lũy đẳng khi lặp cùng event không?
5. Khi response `INCRBY` timeout, caller có biết side effect chưa thực thi không?
6. `SET key value EX 30` lặp lại sau 25s có giữ nguyên hard freshness không?
7. `DEL` của event rev43 có luôn an toàn nếu giữa hai attempts có SET rev43 mới không?
8. `SET NX` attempt 1 thành công nhưng reply mất, attempt 2 trả false có nghĩa gì?
9. Idempotency key cần sống bao lâu nếu message có thể replay trong 7 ngày?
10. Tại sao dedup event ID không tự giải quyết rev7 đến trước rev6?
11. Vì sao source revision của product p-42 khác revision của dashboard theo tenant?
12. Một Lua script thực thi atomic có rollback mọi write nếu lỗi runtime không?
13. Multi-key Lua Redis Cluster cần thỏa điều kiện hash slot nào?
14. Nếu retry source SELECT, một loader rev42 đến muộn có thể gây stale fill không?
15. `@Cacheable(sync=true)` có đảm bảo một loader trên 20 JVM không?
16. Khi dùng Spring Retry cùng Spring Cache, phải test những interceptor boundaries nào?
17. Nếu Redis unavailable, bao nhiêu request/s có thể muốn fallback DB?
18. Nếu mọi layer retry tối đa ba lần, có khả năng amplification nào?
19. Khi nguồn đã ở 600 reads/s, còn bao nhiêu QPS headroom trước budget 800/s?
20. Với 300ms service time và DB concurrent ceiling=120, giả định nguồn 800/s có mâu thuẫn gì?
21. Retry policy nào hợp lý cho GET cache, PUT snapshot, EVICT sau commit và INCRBY event?
22. Khi circuit breaker OPEN, request phải đi qua những rào bảo vệ nào?
23. Nếu owner lock cũ release muộn, cần token/fencing gì?
24. Nếu Redis phục hồi nhưng invalidation events bị mất, chỉ ping Redis có đủ không?
25. Các metric nào chứng minh retry không làm quá tải nguồn và không gây dữ liệu trùng?

### Gợi ý định lượng

Lượng Redis requests trước retry:

\[
Q_{L2}=40.000\times(1-0{,}85)=6.000/s
\]

Lượng source reads lúc bình thường:

\[
Q_{source}=6.000\times(1-0{,}90)=600/s
\]

Nguồn còn:

\[
800-600=200\text{ reads/s headroom}
\]

Khi Redis outage, có thể xuất hiện **6.000 fallback candidates/s**. Nếu Redis client retry 3 attempts trên mỗi GET:

\[
Q_{\text{Redis attempts}}\le6.000\times3=18.000/s
\]

Với gateway + API + Redis driver cùng 3 attempts, worst-case amplification qua ba tầng là:

\[
3^3=27
\]

Đây chỉ là upper bound mô hình cho một logical operation, không thể nhân tất cả tầng một cách máy móc nếu các lớp không lặp lại cùng call; cần trace thực tế từng attempt.

Với source query service time 300ms và 600 queries/s:

\[
L\approx600\times0{,}3=180
\]

Tức tải bình thường cũng ngụ ý trung bình **180 queries đang phục vụ** theo giả định đơn giản, vượt safe concurrency **120**. Vì vậy cần kiểm lại số đo latency/queue/capacity và giảm concurrency/chi phí query **ngay cả trước khi cache outage**, không chỉ điều chỉnh retry.

### Hướng giải thích

- Phân loại cache MISS, ERROR, stale và domain NOT_FOUND.
- Tách retry Redis GET khỏi retry source read.
- Với INCRBY, dùng event ID ổn định + atomic dedup hoặc DB projection có transaction và reconciliation.
- Với SET/DEL, dùng version/floor và hard deadline để chặn replay cũ.
- Với source write, idempotency key được giữ đủ lâu trong nguồn bền vững.
- Tránh nested retry; budget tổng theo deadline và capacity.
- Khi Redis outage, circuit breaker và source bulkhead hạn chế fallback.
- Dùng outbox/CDC, generation/invalidation retry và consistency checks.
- Khi Redis hồi phục, kiểm data version/freshness, không chỉ connectivity.

## 49. Checklist triển khai trước production

- [ ] Mỗi cache operation có phân loại HIT/MISS/ERROR/INVALID/STALE rõ.
- [ ] Không retry cache MISS hợp lệ.
- [ ] Retry classifier phân biệt transient network, ACL, codec và overload.
- [ ] `maxAttempts` tính cả lần đầu; tổng deadline có tính backoff.
- [ ] Per-attempt command/driver timeout được đặt, không chỉ timeout wrapper.
- [ ] Không để gateway/API/driver lặp cùng operation mà không chia budget.
- [ ] Exponential backoff có trần và jitter.
- [ ] Circuit breaker không đếm MISS như backend failure.
- [ ] Source rate/concurrency budget được kiểm khi cache error và cache miss.
- [ ] Cache GET timeout không biến thành domain NOT_FOUND hoặc COUNT=0.
- [ ] Redis SET retry không reset hard freshness deadline.
- [ ] Cache put cũ không ghi đè source revision mới.
- [ ] Redis DEL/evict retry đã được xét under concurrent refill.
- [ ] Redis INCRBY/ZINCRBY/LPUSH không retry mù sau unknown outcome.
- [ ] Event ID/idempotency token ổn định xuyên attempts.
- [ ] Dedupe marker đủ retention theo replay horizon hoặc đặt ở nguồn bền vững.
- [ ] Consumer kiểm ordering/revision gap, không chỉ duplicate ID.
- [ ] Lua/script được kiểm partial-error và Redis Cluster hash slot.
- [ ] Redis failover/eviction không được coi là durable ledger.
- [ ] Lock acquisition/release dùng owner token và TTL phù hợp.
- [ ] Lease-based work có fencing/version guard khi cần.
- [ ] Spring Cache `sync=true` được test với provider thật và nhiều JVM.
- [ ] Spring Retry/Resilience4j interceptor order và self-invocation được kiểm.
- [ ] Async/Reactive retry không chặn event loop và không retry cả fallback vô ý.
- [ ] Cancellation không làm hủy sai shared loader của caller khác.
- [ ] Negative caching chỉ dành cho source NOT_FOUND đã được xác minh.
- [ ] After-commit invalidation có durable retry khi freshness yêu cầu.
- [ ] Outbox/CDC, version floor và reconciliation có đường phục hồi.
- [ ] Đã thử “side effect success nhưng reply timeout”.
- [ ] Đã thử duplicate event, out-of-order event và stale fill.
- [ ] Đã thử Redis outage + DB overload cùng lúc.
- [ ] Có metric physical attempts/logical operation và retry exhaustion.
- [ ] Đo source QPS, p99, breaker OPEN, bulkhead reject và freshness lag.
- [ ] Có runbook giảm retry và controlled warmup khi phục hồi.
- [ ] Authorization/tenant scope không bị bypass vì cache hit hay retry.
- [ ] Giao dịch quan trọng vẫn kiểm invariant tại nguồn có thẩm quyền.

## 50. Tổng kết: một quyết định retry phải chứng minh hai điều

Có thể dùng bảng ngắn:

| Câu hỏi | Trả lời đủ mới cho phép retry |
| --- | --- |
| **Lần đầu đã thực thi chưa?** | Nếu unknown, có idempotency protocol hoặc operation an toàn khi lặp |
| **Retry có làm đổi nghĩa nghiệp vụ không?** | Có version/tenant/key/side-effect guard tương ứng |
| **Lỗi có tạm thời không?** | Classifier dựa trên driver/provider, không retry mọi exception |
| **Còn thời gian không?** | Overall deadline và per-attempt timeout còn đủ |
| **Backend còn chịu được không?** | Source/cache bulkhead, breaker và retry rate budget |
| **Thành công trễ có gây ghi lùi không?** | Version-aware put, generation và hard freshness bảo vệ |
| **Có phát hiện sự cố không?** | Attempts, duplicates, stale writes, source load, p99 được đo |

**Retry có giới hạn** là thử lại những lỗi có khả năng phục hồi trong **số lượt, thời gian và ngân sách tài nguyên rõ ràng**. **Tính lũy đẳng** là bảo đảm gửi lại cùng một logical operation không tạo tác dụng phụ nghiệp vụ trùng hoặc ghi đè bản mới. Hai điều kiện phải được thỏa **đồng thời** trước khi retry các thao tác có side effect.

## Kết luận

Trong hệ thống **DATA_CACHING**, cache miss hợp lệ thường dẫn tới loader; còn Redis timeout, failover, lỗi serializer hay source timeout cần **phân loại** để quyết định retry, fallback hoặc degraded. Một `GET` có thể thử lại ngắn trong deadline, nhưng `INCRBY`, `ZINCRBY`, lock operation, source write và các Lua scripts **không thể được retry mù** khi kết quả attempt đầu chưa rõ. Ngay cả `SET`/`DEL` tưởng lũy đẳng cũng phải xét **TTL, hard deadline, concurrent refill và source revision**.

Thiết kế đủ an toàn cần **bounded attempts, overall deadline, backoff+jitter, classifier, circuit breaker, source bulkhead, single-flight** và **idempotency key/event dedup/version guard** tương ứng; nguồn có thẩm quyền, outbox/CDC và reconciliation bảo vệ correctness khi Redis mất state. Hãy kiểm chứng bằng fault injection, nhất là tình huống **lệnh đã thực thi nhưng reply bị mất**, và đo **retry amplification, nguồn QPS, p95/p99, duplicate suppression, stale-write rejection và commit-to-visible lag**. Một chính sách retry tốt **không chỉ tăng xác suất thành công của một request**, mà còn giữ toàn hệ thống ổn định và không lặp lại tác dụng phụ khi hạ tầng có lỗi.
