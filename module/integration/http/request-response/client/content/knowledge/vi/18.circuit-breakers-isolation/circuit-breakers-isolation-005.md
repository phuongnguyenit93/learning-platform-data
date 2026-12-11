# Chọn thứ tự kết hợp các chính sách chịu lỗi

## 1. Bài toán: cùng các chính sách nhưng thứ tự khác nhau

Trong một ứng dụng tích hợp HTTP, việc gắn `Retry`, `CircuitBreaker`, `Bulkhead`, `RateLimiter`, `TimeLimiter` và `Fallback` thường được coi như bật sáu tính năng độc lập. Thực tế, **thứ tự lồng các chính sách** là một phần quan trọng của hợp đồng vận hành.

Một dịch vụ catalog trả 503 hai lần rồi 200 cho một lệnh GET. Nếu retry nằm **ngoài** circuit breaker, breaker có thể ghi **hai failure và một success**; nếu breaker nằm **ngoài** retry, nó có thể ghi **một success** của toàn logical operation. Cùng ba HTTP attempts nhưng dashboard và tốc độ mở mạch khác nhau.

Tương tự, retry bên trong bulkhead có thể **giữ permit suốt thời gian backoff**, còn bulkhead bên trong retry thường chỉ giữ permit lúc mỗi attempt đang thực hiện. Nếu rate limiter nằm ngoài retry, toàn bộ attempts có thể đi ra bằng **một quota token** dù đối tác tính quota cho từng HTTP request. Nếu timeout chỉ nằm trong retry, tổng thời gian có thể nhân với số attempts.

Bài thuộc chương **Ngắt mạch và cô lập** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, phục vụ mục tiêu thiết kế HTTP client tin cậy: URI, header, phương thức, phản hồi, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường.

### Mục tiêu

Sau bài học, bạn có thể:

1. Đọc pipeline decorator theo ký hiệu từ ngoài vào trong.
2. Phân biệt phép đo theo **logical operation** và **HTTP attempt**.
3. Phân tích tác động của thứ tự giữa Retry, CircuitBreaker, Bulkhead, RateLimiter, TimeLimiter và Fallback.
4. Chọn một chuỗi chịu lỗi cho GET, lệnh POST có side effect và streaming.
5. Lắp Resilience4j bằng Java và với Spring AOP/Reactor mà không nhầm execution order.
6. Phân loại exception đúng, quản lý deadline, idempotency và cancellation.
7. Thiết kế test khẳng định thứ tự bằng số HTTP attempts thực tế và metrics.

**Phạm vi kỹ thuật:** Java 17, Spring Framework 6.x, Spring Boot 3.x, Resilience4j 2.x và Project Reactor 3.x. Với Resilience4j 3.x, yêu cầu JDK và API có thể khác; cần kiểm tra bản thực tế. Bản thân circuit breaker không thay thế các timeout transport của JDK HttpClient, Apache HttpClient 5, Spring RestClient hoặc WebClient.

## 2. Các chính sách có nhiệm vụ riêng

| Chính sách | Mục tiêu chính | Khi giới hạn bị chạm | Không tự bảo đảm |
|---|---|---|---|
| **Retry** | Gửi lại lỗi tạm thời | Chờ backoff hoặc ngừng khi hết attempts | POST idempotent, tổng deadline |
| **CircuitBreaker** | Ngừng gọi upstream suy giảm | `OPEN` từ chối, `HALF_OPEN` thử các probes | Giới hạn concurrency khi `CLOSED` |
| **SemaphoreBulkhead** | Giới hạn lời gọi đồng thời | Đợi permit có hạn hoặc ném `BulkheadFullException` | Requests/giây và pool TCP |
| **ThreadPoolBulkhead** | Cô lập executor và hàng đợi | Executor/queue đầy thì từ chối | Cancel đồng nghĩa dừng blocking network |
| **RateLimiter** | Hạn chế tốc độ cấp permits | Chờ có hạn hoặc `RequestNotPermitted` | Max active HTTP calls |
| **TimeLimiter/deadline** | Ngừng chờ kết quả quá lâu | Timeout/cancellation theo API | Server rollback, socket được close tức thì |
| **Fallback** | Trả kết quả suy giảm chức năng | Kết quả cache/default hoặc báo lỗi miền | Sửa upstream, bảo toàn toàn vẹn dữ liệu |

**Logical operation:** một yêu cầu nghiệp vụ (ví dụ lấy chi tiết đơn hàng) có thể phát nhiều HTTP attempts. **HTTP attempt:** một lần cố gắng phát exchange đến upstream, sau khi vượt qua gate. Một attempt bị CB/BH/RL từ chối trước network **không phải request đã đến upstream**.

Để vận hành, cần phân biệt `logical_operation_total` với `outbound_http_attempt_total`. Có thể còn có retry ẩn ở transport, load balancer hoặc gateway, nên số attempts mà service code thấy chưa chắc bằng số request thực sự upstream nhận.

## 3. Cú pháp chung: Outer(Inner(HTTP))

Ta dùng biểu thức:

```text
OuterPolicy(
  MiddlePolicy(
    InnerPolicy(
      HTTP-call
    )
  )
)
```

Một lời gọi đi **từ ngoài vào trong**, kết quả/error đi **từ trong ra ngoài**. Outer kiểm tra quyền thực thi trước, đồng thời chỉ nhìn thấy những outcome mà các policy bên trong đưa ra.

Ví dụ:

```text
CircuitBreaker(
  Retry(
    RateLimiter(
      Bulkhead(
        HTTP GET
      )
    )
  )
)
```

Luồng:

1. CB kiểm tra operation được phép vào chưa.
2. Retry bắt đầu attempt số 1.
3. Rate limiter cấp permit theo attempt.
4. Bulkhead cấp permit cho HTTP exchange.
5. HTTP client lấy connection từ pool, gửi request, đọc/giải mã response.
6. Sau attempt lỗi được phân loại tạm thời, permit bulkhead được trả, Retry chờ backoff rồi lặp lại bước 3.
7. Khi thành công hoặc hết retry budget, CB nhận outcome của **toàn logical operation**.

```mermaid
flowchart TD
    A["Logical operation"] --> B["CB: gate của operation"]
    B --> C["Retry: điều phối attempt"]
    C --> D["RateLimiter: quota từng attempt"]
    D --> E["Bulkhead: concurrency từng attempt"]
    E --> F["HTTP transport"]
    F --> G{"Outcome?"}
    G -->|"Lỗi tạm thời + còn budget"| H["Release, backoff"]
    H --> C
    G -->|"Kết thúc"| I["CB ghi outcome logical"]
    I --> J["Caller hoặc fallback"]
```

Đây là mô hình đồng bộ tổng quát. Với reactive publisher, các operator chạy lúc subscribe và release tài nguyên theo completion/error/cancel; đặt decorator sai scope có thể khiến permit được cấp/trả quá sớm. Vì vậy cần test transport thật.

## 4. Retry bên ngoài CircuitBreaker: CB đếm attempts

Biểu thức:

```text
Retry( CircuitBreaker( HTTP ) )
```

Khi upstream trả 503, 503, 200:

| Attempt | HTTP | CB ghi nhận | Retry |
|---|---|---|---|
| 1 | 503 | 1 failure | Bắt đầu attempt 2 |
| 2 | 503 | 1 failure | Bắt đầu attempt 3 |
| 3 | 200 | 1 success | Trả kết quả |
| **Một operation** | 3 requests | **2 failures + 1 success** | Thành công cuối cùng |

Ưu điểm: CB nhìn được chất lượng **từng HTTP exchange** và có thể mở nhanh khi upstream lỗi nhiều. Nhược điểm: một operation thất bại nhiều lần có thể làm đầy sliding window nhanh hơn số logical operations thực. CB có thể chuyển `OPEN` giữa chuỗi retry.

Nếu retry predicate cho phép mọi exception, nó có thể lặp `CallNotPermittedException` khi CB đã OPEN. Điều này vô ích: circuit đã từ chối, gửi thêm attempt không giúp hệ thống hồi phục. Cần **loại trừ circuit rejection khỏi retry**.

Đặt CB trong Retry cũng ảnh hưởng `HALF_OPEN`: một operation retry nhiều lần có thể tiêu thụ nhiều phép thử/probe của breaker thay vì một phép thử đại diện cho operation.

## 5. CircuitBreaker bên ngoài Retry: CB đếm operation

Biểu thức:

```text
CircuitBreaker( Retry( HTTP ) )
```

Cùng chuỗi 503, 503, 200, CB nhận **một success** sau retry. Nếu cả ba attempts đều trả 503, CB ghi **một failure**, giả sử exception cuối được CB tính là failure.

Ưu điểm: CB đo tỷ lệ logical operations hoàn thành được sau các biện pháp hồi phục, gần với outcome mà caller thấy. Nhược điểm: breaker có thể vẫn CLOSED dù upstream đang xử lý rất nhiều attempts thất bại trước khi thành công; retry amplification có thể làm quá tải upstream.

| Muốn đo/điều khiển | Cân nhắc |
|---|---|
| Health từng HTTP request | `Retry(CB(HTTP))` |
| Health logical operation sau hồi phục | `CB(Retry(HTTP))` |
| Tạm thời cần fail fast khi upstream quá tải | CB theo attempts, kết hợp retry ít attempts và classification nghiêm |
| Ghi SLO của caller | CB theo operations, **nhưng** có metric attempts riêng |
| POST thiếu hợp đồng idempotency | Không tự động retry, dù CB đặt ở đâu |

Không có thứ tự “luôn tốt nhất”. Hãy viết rõ **đơn vị thất bại mà CB cần theo dõi** và điều kiện mà upstream chịu tải được. Không thay đổi ngưỡng breaker để che sự cố do sai thứ tự.

## 6. CircuitBreaker OPEN/HALF_OPEN: ý nghĩa probe thay đổi theo thứ tự

CB phổ biến có ba trạng thái:

- `CLOSED`: cho phép request và đo failure/slow-call trong sliding window.
- `OPEN`: từ chối nhanh bằng `CallNotPermittedException`.
- `HALF_OPEN`: cấp một số permits cho các phép thăm dò, rồi quyết định đóng/mở lại.

Một breaker **ngoài Retry** tính một probe là một logical operation, có thể chứa nhiều HTTP attempts. Một breaker **trong Retry** có thể tính từng attempt là probe riêng. Do đó một caller có thể tiêu thụ nhiều `permittedNumberOfCallsInHalfOpenState` hoặc khiến breaker mở lại khi chưa thử đủ số operations độc lập.

Cần quyết định:

1. Probe dùng một HTTP attempt hay cả operation?
2. Có nên **tắt hoặc giảm retries trong HALF_OPEN** để đánh giá upstream trung thực hơn?
3. Khi CB OPEN, có chặn `Retry` lặp `CallNotPermittedException` không?
4. Với lưu lượng thấp, `minimumNumberOfCalls` đã đủ mẫu để breaker kích hoạt chưa?
5. Khi probe chờ backoff, tài nguyên logical operation và deadline có bị chiếm quá lâu không?

Các tham số `failureRateThreshold`, `slidingWindowSize`, `minimumNumberOfCalls` và `permittedNumberOfCallsInHalfOpenState` cần được load test với traffic distribution thực. CB không phải bulkhead: khi CLOSED, nó không mặc nhiên giới hạn số calls đồng thời.

## 7. Bulkhead bên ngoài Retry: giữ permit suốt chuỗi

```text
Bulkhead( Retry( HTTP ) )
```

Nếu Bulkhead cấp permit ở đầu logical operation, permit có thể được giữ suốt **mọi attempts và khoảng chờ backoff** của retry đồng bộ.

Giả sử `maxConcurrentCalls=5`:

- Năm operations đã có permit.
- Cả năm vừa nhận 503, đang chờ backoff 1 giây.
- HTTP connection pool có thể rảnh nhưng Bulkhead vẫn báo FULL.
- Operations mới bị từ chối hoặc xếp hàng tùy `maxWaitDuration`.

Đây là lựa chọn có lý khi cần giới hạn **logical operations đang tồn tại**, bao gồm những operations đang đợi retry. Nhưng nếu bulkhead nhằm khống chế số **HTTP exchanges đang chạy**, việc giữ permit lúc sleep backoff làm giảm sử dụng network capacity không cần thiết.

## 8. Retry bên ngoài Bulkhead: mỗi attempt một permit

```text
Retry( Bulkhead( HTTP ) )
```

Mỗi attempt xin permit riêng. Khi attempt hoàn tất/thất bại, bulkhead trả permit rồi Retry mới chờ backoff. Caller khác có thể được phục vụ trong lúc đó.

Đây thường là lựa chọn phù hợp cho **network concurrency cap**. Song số logical operations đang pending retry có thể tăng rất lớn, nhất là reactive workloads; nên có admission limit hoặc bounded queue ngoài cùng khi cần.

**Không nên retry ngay** `BulkheadFullException`. Đây là từ chối cục bộ do hệ thống đã đầy, không phải upstream 503; retry tức thì tạo thêm pressure. Tùy sản phẩm, có thể trả 429/503 cho caller, queue có hạn hoặc chuyển vào workflow khác.

### 8.1. Có thể cần hai mức Bulkhead

```text
LogicalBulkhead(
  Retry(
    NetworkBulkhead(
      HTTP
    )
  )
)
```

- LogicalBulkhead bao gồm cả retry/backoff để giới hạn số workflows trong bộ nhớ.
- NetworkBulkhead chỉ bảo vệ số attempts đồng thời đến upstream.
- Mỗi bulkhead có tên và metrics riêng.

Không bắt buộc đặt hai tầng. Mỗi queue/bulkhead bổ sung độ trễ và cấu hình cần vận hành; nếu dùng hai tầng, **đừng** vô tình gây deadlock hoặc giữ permit ngoài deadline của caller.

## 9. RateLimiter bên ngoài Retry: chỉ tính quota operation

```text
RateLimiter( Retry( HTTP ) )
```

RateLimiter cấp permit **một lần cho operation**; những retries phía trong không lấy permit mới. Nếu đối tác giới hạn 100 HTTP requests/giây, còn mỗi operation có thể gửi ba attempts, cách đặt này có thể cho phép **tới 300 HTTP requests/giây** mặc dù quota logical chỉ là 100 operations/giây.

Nó chỉ phù hợp khi quota được định nghĩa ở **mức operations mới**, không phải số network sends. Hợp đồng upstream thường tính mỗi HTTP request đến server, kể cả retry, vào quota.

## 10. RateLimiter bên trong Retry: tính quota từng attempt

```text
Retry( RateLimiter( HTTP ) )
```

Mỗi attempt đi qua limiter. Nếu 100 operations/giây, mỗi operation trung bình 1,5 attempts, limiter áp theo sends giúp tránh 150 outbound requests/s vượt quota 100/s ở **một instance**.

Vẫn có hai vấn đề:

- RateLimiter có thể từ chối bằng `RequestNotPermitted`; Retry **không** nên lặp ngay exception này.
- Limit mỗi instance không phải quota toàn cluster. Năm pods cùng đặt 100/s có thể phát tổng 500/s. Muốn quota toàn đối tác cần gateway/distributed limiter hoặc phân bổ quota theo replicas.

Ngoài rate limit theo thời gian, đối tác có thể có **concurrency quota** riêng, nên Bulkhead vẫn cần thiết. Một permit rate limiter không phải HTTP connection.

## 11. Thứ tự giữa RateLimiter và Bulkhead

So sánh:

```text
Bulkhead( RateLimiter( HTTP ) )
```

Bulkhead đã giữ slot trong lúc chờ token RL, làm giảm network throughput nếu rate limiter cho phép chờ dài.

```text
RateLimiter( Bulkhead( HTTP ) )
```

RateLimiter cấp permit trước, rồi Bulkhead mới cấp slot để gửi. Thường tốt hơn khi muốn **không giữ network slots trong khi chờ quota**.

Tradeoff: nếu Bulkhead từ chối sau khi RL vừa cấp token, token đó có thể không tạo outbound send; đó là **underutilization** quota, không phải vượt quota. Với quota cực thấp, có thể cần admission phối hợp hoặc kiểm soát token/slot thông qua một gateway duy nhất.

Với HTTP client synchronous, `RateLimiterConfig.timeoutDuration(Duration.ZERO)` và `BulkheadConfig.maxWaitDuration(Duration.ZERO)` có thể đặt fail-fast thay vì giữ thread chờ permit; phải quyết định theo latency SLO và mức backpressure của hệ thống.

## 12. TimeLimiter và Retry: timeout mỗi attempt khác tổng deadline

Hai dạng:

```text
Retry(
  PerAttemptTimeout( HTTP )
)
```

và:

```text
OverallDeadline(
  Retry(
    PerAttemptTimeout( HTTP )
  )
)
```

Trong dạng đầu, nếu mỗi attempt được 2 giây và Retry chạy ba attempts với backoff, operation có thể kéo dài hơn 6 giây. **Per-attempt timeout không tự bảo vệ SLO toàn nghiệp vụ.**

Dạng thứ hai có overall deadline bao trùm attempts, backoff, và kết quả cuối. Ví dụ deadline 4 giây:

1. Attempt đầu chờ 2 giây rồi lỗi.
2. Backoff 400 ms.
3. Attempt thứ hai chỉ còn ~1,6 giây budget.
4. Hết 4 giây, không cho attempt thứ ba bắt đầu chỉ vì `maxAttempts=3`.

**Phân biệt TimeLimiter và HTTP transport timeout:**

| Giới hạn | Giai đoạn hoặc scope |
|---|---|
| Acquire timeout | Chờ connection từ pool |
| Connect timeout | Thiết lập TCP connection |
| TLS/response timeout | Handshake, chờ headers/read body theo backend |
| Resilience4j TimeLimiter | Chờ completion của async operation/CompletionStage/reactive pipeline |
| Overall business deadline | Từ lúc nhận logical operation qua attempts, backoff, decode và fallback nếu SLO yêu cầu |

Đặc biệt với synchronous blocking calls, một future bị TimeLimiter timeout/cancel không luôn dừng được socket read đang block. Phải cấu hình timeout của transport và kiểm tra cancellation/resource cleanup bằng test thực. **Cancel POST không đồng nghĩa server rollback giao dịch.**

### 12.1. Vị trí CircuitBreaker so với Timeout

```text
CircuitBreaker(
  OverallTimeout(
    Retry(HTTP)
  )
)
```

Khi overall timeout phát exception qua breaker, nó có thể được ghi là failure của logical operation.

```text
OverallTimeout(
  CircuitBreaker(
    Retry(HTTP)
  )
)
```

Timeout bên ngoài CB có thể không đi qua bộ ghi failure của CB theo cách mong đợi; cancellation/event propagation và adapter quyết định trạng thái thực tế. Nếu muốn breaker quan sát deadline violations, **test metrics breaker dưới timeout**, không suy đoán từ annotation names.

Một response streaming dài hạn (SSE) có thể không bao giờ complete theo thiết kế; đừng áp deadline ngắn kiểu GET JSON rồi coi sự ngắt stream là lỗi upstream. Với Flux cần phân biệt read-idle timeout, timeout giữa các events và session lifetime.

## 13. Fallback ở ngoài hay trong các policy?

### 13.1. Fallback ở trong breaker có thể che failure

```text
CircuitBreaker(
  Fallback(
    HTTP
  )
)
```

Nếu Fallback bắt mọi exception rồi trả `BookDto` từ cache, circuit breaker nằm bên ngoài sẽ nhìn thấy **success** dù upstream thật vừa lỗi. Failure rate theo breaker có thể thấp giả tạo, khiến hệ thống tiếp tục đổ tải vào dependency lỗi.

Đặt như vậy chỉ hợp lý khi **cố ý** dùng breaker đo thành công của toàn chức năng *bao gồm fallback*, và có hệ thống metric riêng để đo chất lượng upstream. Đây không phải lựa chọn mặc định tốt nếu CB dùng để bảo vệ upstream.

### 13.2. Fallback ở ngoài cho breaker thấy lỗi gốc

```text
Fallback(
  CircuitBreaker(
    Retry(
      RateLimiter(
        Bulkhead(
          HTTP
        )
      )
    )
  )
)
```

Breaker nhận error cuối cùng của chuỗi HTTP; Fallback bên ngoài mới quyết định trả kết quả thay thế cho caller. Một số ví dụ hợp lệ:

- Catalog GET lỗi: trả cache còn trong giới hạn stale TTL, **đánh dấu degraded**.
- Dịch vụ gợi ý bị 503: có thể trả danh sách rỗng khi nghiệp vụ/UX chấp nhận.
- Dịch vụ không bắt buộc: trả default an toàn đã được hợp đồng xác nhận.

Một số trường hợp **không** được trả fake success:

- Payment POST timeout: không được trả “đã thanh toán” nếu trạng thái không chắc chắn.
- Auth/permission service lỗi: không tự cho phép truy cập.
- Tính tồn kho hoặc hạn mức tín dụng lỗi: không tự giả định số dư đáp ứng.

Fallback cũng cần thời gian tối đa, memory/concurrency budget và quan sát riêng. Một fallback chuyển sang upstream B có thể lại tạo cascading failure nếu thiếu bulkhead hoặc B cũng đang suy giảm. Trạng thái caller “degraded success” phải được tách khỏi metric “upstream success”.

### 13.3. Fallback phía trong Retry có thể ngăn retry

```text
Retry( Fallback( HTTP ) )
```

Nếu Fallback bắt lỗi 503 và trả dữ liệu mặc định, Retry nhìn thấy success và **không phát thêm attempts**. Điều này có thể có chủ đích, nhưng không nên xảy ra tình cờ khi mục tiêu là thử lại lỗi tạm thời trước khi trả cache.

Vì vậy, Fallback thường cần đặt ở **ranh giới cuối của logical operation**, trừ khi có một contract ngoại lệ rõ ràng.

## 14. Chọn pipeline theo loại endpoint

### 14.1. GET JSON có dữ liệu cache

Một cấu trúc tham khảo:

```text
Fallback(read-only cache, stale TTL)(
  CircuitBreaker(logical operation)(
    OverallDeadline(4s)(
      Retry(maxAttempts=3, backoff+jitter)(
        RateLimiter(per HTTP attempt)(
          Bulkhead(per HTTP attempt)(
            HTTP GET + transport timeouts
          )
        )
      )
    )
  )
)
```

Đây là **mô hình ý định**, không phải thư viện nào cũng cho đúng biểu thức deadline ở mọi loại đồng bộ/bất đồng bộ.

- CB được thiết kế đo **logical result**, trong khi metric HTTP attempts đo lỗi của từng lần gửi.
- RateLimiter được cấp permit theo attempts để tuân thủ quota upstream.
- Bulkhead cũng theo attempts để không giữ permit khi backoff.
- Timeout transport chặn acquire/connect/response/body; overall deadline chặn toàn chuỗi retry.
- Fallback nằm ngoài để CB vẫn thấy upstream failure.
- Retry chỉ 503/429 theo hợp đồng, hoặc lỗi mạng có khả năng hồi phục. 400/401/403/404/422 không retry một cách mù quáng.
- Cache fallback phải có bảo vệ tenant, quyền truy cập, TTL và giới hạn stale phù hợp.

Đối với breaker cần đo từng attempt, có thể đổi vị trí CB **bên trong Retry**, nhưng phải test HALF_OPEN và loại trừ CallNotPermitted khỏi retry.

### 14.2. POST tạo thanh toán/đơn hàng

Một lệnh có side effect cần chính sách chặt hơn:

```text
OverallDeadline(
  LogicalBulkhead(
    CircuitBreaker(
      RateLimiter(
        HTTP POST + transport timeout
      )
    )
  )
)
→ Nếu response không chắc chắn: query status / reconciliation.
```

**Không retry tự động sau timeout không rõ trạng thái** nếu API không hỗ trợ idempotency. Nếu upstream có hợp đồng idempotency key, deduplication và body replayable, mới cân nhắc retry bounded với cùng operation ID. Policy phải bảo đảm một logical operation không tạo hai giao dịch nghiệp vụ.

Không đặt Fallback trả “SUCCESS” chỉ vì circuit breaker OPEN. Trạng thái phù hợp có thể là `PENDING`, `UNKNOWN` hoặc lỗi cần đối soát.

### 14.3. SSE/NDJSON streaming

Một stream được thiết kế tồn tại hàng giờ không thể nhận cùng cấu hình `Mono.timeout(4s)` chờ toàn response body hoàn tất. Cần tách:

- Timeout kết nối và chờ response headers ban đầu.
- Read-idle/heartbeat timeout.
- Reconnect theo cursor/event ID với backoff.
- Giới hạn số subscriptions/streams đang hoạt động.
- Cancellation khi downstream rời phiên.
- Chính sách breaker tính handshake failures, stream failures và uptime theo ngữ nghĩa rõ.

Không retry live one-shot request body hoặc đọc lại events đã phát nếu stream không có cơ chế replay/cursor.

## 15. Java Resilience4j: xếp decorator tường minh

Đoạn ví dụ sau dùng `RestClient` đồng bộ. Policy instances nên được tạo **một lần** cho upstream hoặc nhóm endpoint có cùng SLO; không tạo mới breaker/retry/bulkhead trong mỗi method vì sliding window và quota sẽ bị reset.

### 15.1. Khởi tạo policy

```java
CircuitBreakerConfig breakerConfig = CircuitBreakerConfig.custom()
    .slidingWindowType(
        CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
    .slidingWindowSize(20)
    .minimumNumberOfCalls(10)
    .failureRateThreshold(50.0f)
    .slowCallRateThreshold(70.0f)
    .slowCallDurationThreshold(Duration.ofSeconds(2))
    .waitDurationInOpenState(Duration.ofSeconds(15))
    .permittedNumberOfCallsInHalfOpenState(3)
    .ignoreExceptions(
        BulkheadFullException.class,
        RequestNotPermitted.class,
        CallNotPermittedException.class
    )
    .build();

CircuitBreaker breaker =
    CircuitBreaker.of("catalog-logical", breakerConfig);

RetryConfig retryConfig = RetryConfig.custom()
    .maxAttempts(3)
    .waitDuration(Duration.ofMillis(200))
    .retryOnException(error ->
        error instanceof ResourceAccessException
        || (error instanceof HttpServerErrorException ex
            && ex.getStatusCode().value() == 503)
    )
    .build();

Retry retry = Retry.of("catalog-attempts", retryConfig);

Bulkhead bulkhead = Bulkhead.of(
    "catalog-network",
    BulkheadConfig.custom()
        .maxConcurrentCalls(8)
        .maxWaitDuration(Duration.ZERO)
        .build()
);

RateLimiter rateLimiter = RateLimiter.of(
    "catalog-outbound",
    RateLimiterConfig.custom()
        .limitRefreshPeriod(Duration.ofSeconds(1))
        .limitForPeriod(20)
        .timeoutDuration(Duration.ZERO)
        .build()
);
```

Các classes `CircuitBreaker`, `Retry`, `Bulkhead`, `RateLimiter` và `...Config` thuộc namespace `io.github.resilience4j.*`; `ResourceAccessException`, `HttpServerErrorException` là exception Spring HTTP. Đây là code minh họa để ghép policy, không phải config tối ưu cho mọi upstream.

**Điều cần chỉnh khi chạy thật:**

- `ResourceAccessException` bao gồm nhiều lỗi I/O, có thể cả lỗi TLS/chứng chỉ không thể phục hồi; phải phân loại cause/giai đoạn mạng trước khi retry.
- CB bỏ qua exception **từ chối cục bộ**, nhưng cũng cần quyết định có bỏ qua 404, 409, 412, 422 hoặc các domain exceptions hay không. Nếu không cấu hình, exception đó có thể làm breaker coi upstream unhealthy dù API hoạt động đúng.
- `maxAttempts(3)` là **tổng số attempts**, không phải “3 lần retry sau lần đầu”.
- `timeoutDuration(Duration.ZERO)` và `maxWaitDuration(Duration.ZERO)` tạo fail-fast; nếu muốn chờ phải nằm trong deadline.

### 15.2. Ghép theo đúng thứ tự

```java
public BookDto getBook(String id) {
    Supplier<BookDto> httpAttempt = () ->
        restClient.get()
            .uri("/api/books/{id}", id)
            .retrieve()
            .body(BookDto.class);

    Supplier<BookDto> limitedByConcurrency =
        Bulkhead.decorateSupplier(bulkhead, httpAttempt);

    Supplier<BookDto> limitedByRate =
        RateLimiter.decorateSupplier(
            rateLimiter, limitedByConcurrency);

    Supplier<BookDto> retried =
        Retry.decorateSupplier(retry, limitedByRate);

    Supplier<BookDto> guarded =
        CircuitBreaker.decorateSupplier(breaker, retried);

    return guarded.get();
}
```

Tương đương:

```text
CircuitBreaker(
  Retry(
    RateLimiter(
      Bulkhead(
        HTTP GET
      )
    )
  )
)
```

- CB đếm một **logical operation** sau khi Retry hoàn tất.
- Mỗi HTTP attempt cần quota RateLimiter và permit Bulkhead.
- Khi retry backoff, permit Bulkhead của attempt trước đã được release.
- Retry predicate không bao gồm `RequestNotPermitted`, `BulkheadFullException` hoặc `CallNotPermittedException`.
- Ví dụ **chưa** có overall deadline cứng; phải bổ sung ở tầng caller/transport hoặc đổi sang async/reactive khi yêu cầu cancellation phù hợp.

### 15.3. Muốn CB đếm từng attempt, đổi vị trí

```java
Supplier<BookDto> guardedAttempt =
    CircuitBreaker.decorateSupplier(breaker, limitedByRate);

Supplier<BookDto> retriedLogical =
    Retry.decorateSupplier(retry, guardedAttempt);

return retriedLogical.get();
```

Khi này execution là `Retry(CB(RL(BH(HTTP))))`. Cần test trạng thái `OPEN`, `HALF_OPEN` và threshold để chắc chắn Retry không lặp exception từ breaker.

### 15.4. Fallback sau cùng

```java
try {
    return guarded.get();
} catch (CallNotPermittedException ex) {
    return staleCache.getIfAllowed(id);
} catch (ResourceAccessException ex) {
    return staleCache.getIfAllowed(id);
}
```

`staleCache` là adapter do ứng dụng định nghĩa, chỉ minh họa GET đọc dữ liệu. Cần phân biệt cache miss, stale TTL và authorization; không đơn giản trả object mặc định khi cache trống. Các errors không được cho phép fallback nên tiếp tục propagate.

## 16. Resilience4j Spring annotations có aspect order riêng

Một method có thể được annotate:

```java
@Retry(name = "catalog")
@CircuitBreaker(name = "catalog")
@RateLimiter(name = "catalog")
@TimeLimiter(name = "catalog")
@Bulkhead(name = "catalog")
public CompletableFuture<BookDto> getBook(String id) {
    return asyncCatalogAdapter.getBook(id);
}
```

Thứ tự annotation trong source **không quyết định thứ tự runtime**. Spring AOP aspects có precedence riêng, cấu hình Resilience4j hoặc starter có thể điều chỉnh.

Theo tài liệu Resilience4j Spring Boot integration, thứ tự mặc định thường được trình bày:

```text
Retry(
  CircuitBreaker(
    RateLimiter(
      TimeLimiter(
        Bulkhead(
          Function
        )
      )
    )
  )
)
```

Như vậy mặc định Retry nằm **ngoài** CB, có thể khiến CB nhìn thấy từng attempt. Không nên áp giả định này cho mọi version mà không kiểm tra code/config thực chạy.

### 16.1. Các property điều chỉnh aspect order

Tên thường gặp:

```properties
resilience4j.retry.retryAspectOrder=...
resilience4j.circuitbreaker.circuitBreakerAspectOrder=...
resilience4j.ratelimiter.rateLimiterAspectOrder=...
resilience4j.timelimiter.timeLimiterAspectOrder=...
resilience4j.bulkhead.bulkheadAspectOrder=...
```

Spring AOP order nhỏ hơn thường có precedence cao hơn (bọc ngoài). Với một số bản, cách binding camelCase/kebab-case hoặc thứ tự mặc định khác nhau; cần xem metadata property và test với dependency thực tế.

Chỉ đổi một aspect order có thể vô tình làm chính sách đó nhảy lên đầu/cuối toàn chuỗi. Khi hợp đồng cần một thứ tự không mơ hồ, cân nhắc **functional decorators** như mục 15 thay vì chỉ dựa vào annotations.

### 16.2. Self-invocation và proxy

AOP thường áp khi lời gọi đi qua Spring proxy. Trong cùng bean:

```java
public BookDto load(String id) {
    return this.protectedLoad(id);
}

@CircuitBreaker(name = "catalog")
public BookDto protectedLoad(String id) {
    // ...
}
```

`this.protectedLoad(...)` có thể **bỏ qua proxy** và khiến decorator không chạy. Hãy tách adapter thành bean được inject qua proxy hoặc dùng functional decorators. Đừng coi việc thêm nhiều annotation là bằng chứng tất cả chính sách đã hoạt động.

### 16.3. Return type và bulkhead type

`@TimeLimiter` trong các integration quen thuộc làm việc với `CompletionStage`/`CompletableFuture` và reactive types khi đã thêm module hỗ trợ. Một synchronous method block trên socket không tự bị ngắt chính xác chỉ vì có annotation TimeLimiter.

`ThreadPoolBulkhead` thay đổi thread pool/queue/execution model so với `SemaphoreBulkhead`, và việc cancel Future không bảo đảm blocking I/O dừng ngay. Spring Cloud CircuitBreaker và Resilience4j Spring Boot starter có thể có **defaults bulkhead khác nhau**; phải xác định đang dùng integration nào.

## 17. Reactor WebClient: vị trí operator so với retryWhen

Trong Project Reactor, `retryWhen` **resubscribe** publisher upstream khi xảy ra lỗi được lọc. Vì vậy các operator **trước retryWhen** chạy lại theo attempts; các operator **sau retryWhen** nhìn thấy logical sequence đã retry.

Ví dụ GET hữu hạn:

```java
Mono<BookDto> operation = Mono.defer(() ->
    webClient.get()
        .uri("/api/books/{id}", bookId)
        .retrieve()
        .bodyToMono(BookDto.class)
)
.transformDeferred(BulkheadOperator.of(bulkhead))
.transformDeferred(RateLimiterOperator.of(rateLimiter))
.retryWhen(
    reactor.util.retry.Retry.backoff(
        2, Duration.ofMillis(200))
        .filter(this::isRetryableHttpFailure)
)
.timeout(Duration.ofSeconds(4))
.transformDeferred(CircuitBreakerOperator.of(breaker));
```

`BulkheadOperator`, `RateLimiterOperator` và `CircuitBreakerOperator` thuộc module `resilience4j-reactor`. Predicate `isRetryableHttpFailure` do ứng dụng định nghĩa, phải phân biệt `WebClientResponseException` 503 và errors không retry như authentication, validation, rate limiter rejection, bulkhead rejection, circuit rejection.

Cấu trúc:

```text
CircuitBreaker(
  Timeout(4s)(
    ReactorRetry(
      RateLimiter(
        Bulkhead(
          WebClient HTTP GET
        )
      )
    )
  )
)
```

- `Mono.defer` tạo request spec mới cho subscription mới.
- `transformDeferred` áp decorator theo subscriber; không nhầm việc tạo publisher với thực thi HTTP.
- Bulkhead/RateLimiter nằm **trước** retry nên được áp theo attempt.
- Timeout nằm **sau** retry tạo trần cho cả chuỗi trong trường hợp `Mono` hữu hạn.
- CircuitBreaker nằm ngoài timeout để có thể thấy timeout như outcome, nếu exception được propagate/ghi nhận theo semantics operator.

Trong production, vẫn cần timeouts acquire/connect/read của Reactor Netty và **kiểm thử cancellation thật**. `timeout` làm publisher lỗi/hủy subscription, không bảo đảm upstream chưa xử lý lệnh.

### 17.1. Timeout trước hay sau retry?

```java
source.timeout(Duration.ofSeconds(2))
      .retryWhen(retrySpec);
```

Mỗi resubscription có thể đặt lại timer 2 giây. Nếu có ba attempts, tổng duration có thể vượt 2 giây.

```java
source.retryWhen(retrySpec)
      .timeout(Duration.ofSeconds(4));
```

Toàn publisher chain có 4 giây để trả outcome; phù hợp với GET có body hữu hạn. Có thể kết hợp **hai** timeout: một trước retry bảo vệ từng attempt và một sau retry bảo vệ tổng.

Đối với `Flux` NDJSON/SSE, `Flux.timeout(Duration)` giới hạn khoảng giữa các onNext, không phải deadline tổng tuyệt đối của một stream có events liên tục. Chọn chính sách streaming riêng.

### 17.2. Cold publisher không tự chứng minh body replayable

Nếu body request dùng một `InputStream` đã mở hoặc hot `Flux`, `retryWhen` không thể tự phát lại bytes cũ. Với POST upload, phải snapshot hoặc mở lại nguồn theo subscription và chỉ retry khi API có idempotency contract. `Mono.defer` giúp tạo pipeline mới, **không biến một stream đã tiêu thụ thành repeatable**.

### 17.3. Resource cleanup

Một `Mono` bị timeout có thể trigger cancellation; kiểm tra connection, response body, pooled DataBuffer và semaphore permits được release đúng. Nếu body đã upload một phần, server có thể đã commit; không đoán transaction state từ cancellation.

## 18. Tác động của HTTP backend và các retry ẩn

Một lớp decorator chỉ kiểm soát nơi nó bao quanh. Các hành vi bên dưới cần kiểm tra riêng:

| HTTP client | Phần nằm dưới resilience decorator |
|---|---|
| JDK `HttpClient` | Request timeout, connect timeout, BodyPublisher replay, redirect/cancellation |
| Spring `RestClient`/`RestTemplate` | `ClientHttpRequestFactory`, converters, error handler, pool và stream lifecycle |
| Spring `WebClient` | `ClientHttpConnector`, Reactor Netty/Jetty resources, publisher subscription/cancellation |
| Spring Cloud OpenFeign | Feign Retryer, ErrorDecoder, encoder và HTTP transport của Feign |
| OkHttp | ConnectionPool, Dispatcher, callTimeout, redirect/retryOnConnectionFailure |

Spring Cloud OpenFeign thường cấu hình `Retryer.NEVER_RETRY` theo mặc định, khác default của Feign Core thuần; nhưng một ứng dụng có thể thêm Spring Retry, Resilience4j hoặc proxy retry ở tầng khác. Do đó phải đo **HTTP requests thực upstream nhận**, không chỉ retry count của một decorator.

Một bulkhead cũng không tự thay pool connection limit. Với HTTP/2, nhiều streams có thể đi qua một socket: `maxConnections=10` không phải `maxConcurrentCalls=10`. Đặt riêng quota theo logical calls và pool-acquire timeout.

## 19. Phân loại exception/status trước khi kết hợp chính sách

| Kết quả | Retry? | CB đánh failure? | Fallback? |
|---|---|---|---|
| 200/201/204 theo contract | Không | Success | Không |
| 400/422 validation | Không | Thường ignore/domain outcome | Không giả success |
| 401/403 auth | Không; 401 có thể refresh giới hạn | Thường ignore/domain outcome | Không bypass quyền |
| 404 not found hợp lệ | Không | Thường ignore | Optional.empty nếu contract |
| 409/412 conflict/ETag | Không retry nguyên trạng | Domain outcome | Workflow xử lý xung đột |
| 429 | Có thể theo Retry-After/budget | Tùy chính sách health/quota | Degraded có kiểm soát |
| 502/503/504 | Có thể bounded backoff | Thường failure | Cache stale nếu phù hợp |
| Timeout/connect reset | Có thể nếu operation an toàn | Thường failure | Theo nghiệp vụ |
| `BulkheadFullException` | **Không retry mù** | Ignore nếu CB đo upstream health | Fast fail hoặc queue hợp lệ |
| `RequestNotPermitted` | **Không retry mù** | Ignore nếu CB đo upstream health | Quota rejection |
| `CallNotPermittedException` | **Không retry** | CB đã OPEN | Fallback nếu an toàn |
| JSON schema mismatch | Thường không | Tùy coi là upstream contract failure | Cần cảnh báo integration |

Không có một mapping đúng cho mọi API. Ví dụ 404 có thể là absence bình thường hoặc lỗi routing do deployment. Hãy thống nhất status/Problem Details contract, chọn `retryOnException`, `recordException` và `ignoreException` rõ ràng.

Đặc biệt với `RestClient.retrieve()` và `WebClient.retrieve()`, 4xx/5xx thường được biến thành exception; nếu dùng `exchange()` và tự trả response object mà không throw/report status, CB có thể tưởng 503 là success. Feign `ErrorDecoder` có thể thay exception type, nên predicate dựa trên type cũ không còn hoạt động.

## 20. Capacity planning: retries nhân tải HTTP như thế nào?

Ước lượng:

\[
\text{HTTP attempts/s} \approx \text{logical operations/s}
\times \text{average attempts/operation}
\]

Nếu có 100 operations/giây và mỗi operation trung bình 2,4 attempts, upstream có thể nhận **240 HTTP attempts/giây**, chưa kể proxy retry. Một limiter ngoài retry áp 100 logical operations/s sẽ không chặn đủ 240 attempts/s.

Little's Law:

\[
L = \lambda \times W
\]

Trong đó `L` là concurrency trung bình tại phạm vi đo, `\lambda` là throughput, `W` là thời gian giữ permit hoặc connection.

Ví dụ 80 operations/giây, 20% retry thêm một lần, mỗi HTTP attempt giữ network slot trung bình 100 ms:

- Throughput attempts = `80 × 1,2 = 96 attempts/s`.
- Concurrency network trung bình ≈ `96 × 0,1 = 9,6 attempts`.
- Nếu backoff 300 ms và bulkhead bọc toàn retry, thời gian giữ logical permit có thêm trung bình khoảng `0,2 × 0,3 = 0,06 s` cho mỗi operation (chưa kể thời gian attempt thứ hai).

Những số này chỉ là **trung bình**. Chọn hard cap theo burst, p95/p99, slow calls, queue và upstream concurrency quota. Không tăng maxConcurrentCalls chỉ vì thấy rejects nếu server đã quá tải.

### 20.1. Ngân sách retry phải nhỏ hơn deadline

Với SLO 5 giây:

1. Tính thời gian chờ admission/pool, connect, TLS, response và decode.
2. Giới hạn per-attempt timeout; không để một attempt chiếm trọn mọi ngân sách.
3. Sau lỗi, tính remaining deadline trước khi backoff hoặc retry.
4. Nếu `Retry-After` yêu cầu chờ vượt deadline, dừng/hoãn workflow thay vì block thread.
5. Không bắt đầu request mới sau khi deadline hết.
6. Với POST state UNKNOWN, tra cứu trạng thái thay vì cứ tăng attempts.

## 21. Kiểm thử thứ tự bằng metrics và fake attempts

### 21.1. CB ngoài Retry: một success

```java
AtomicInteger attempts = new AtomicInteger();

Supplier<String> http = () -> {
    int n = attempts.incrementAndGet();
    if (n < 3) {
        throw new TransientUpstreamException("attempt " + n);
    }
    return "OK";
};

Retry retry = Retry.of(
    "test",
    RetryConfig.custom()
        .maxAttempts(3)
        .waitDuration(Duration.ZERO)
        .retryExceptions(TransientUpstreamException.class)
        .build()
);

CircuitBreaker cb = CircuitBreaker.of(
    "logical",
    CircuitBreakerConfig.custom()
        .slidingWindowSize(10)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .build()
);

Supplier<String> chain = CircuitBreaker.decorateSupplier(
    cb, Retry.decorateSupplier(retry, http));

assertEquals("OK", chain.get());
assertEquals(3, attempts.get());
assertEquals(
    1, cb.getMetrics().getNumberOfSuccessfulCalls());
```

`TransientUpstreamException` là `RuntimeException` do test tự định nghĩa. Mã lược bỏ imports và JUnit setup. `minimumNumberOfCalls=10` ngăn breaker mở trong mẫu chỉ có ba attempts.

### 21.2. CB trong Retry: hai failures và một success

```java
attempts.set(0);

CircuitBreaker attemptCb = CircuitBreaker.of(
    "attempt",
    CircuitBreakerConfig.custom()
        .slidingWindowSize(10)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .build()
);

Supplier<String> chain2 = Retry.decorateSupplier(
    retry,
    CircuitBreaker.decorateSupplier(attemptCb, http)
);

assertEquals("OK", chain2.get());
assertEquals(3, attempts.get());
assertEquals(
    2, attemptCb.getMetrics().getNumberOfFailedCalls());
assertEquals(
    1, attemptCb.getMetrics().getNumberOfSuccessfulCalls());
```

Bài test trực tiếp cho thấy **cùng ba attempts nhưng CB metrics khác nhau**. Trong production, breaker có window/threshold thật có thể OPEN giữa attempts nên kết quả cần kiểm tra riêng.

### 21.3. Bulkhead permit trong backoff

Test đề xuất:

1. Bulkhead có `maxConcurrentCalls=1`, retry hai attempts, backoff được kiểm soát.
2. Client A gây lỗi ở attempt 1 và bước vào backoff.
3. Trong lúc A chờ, cho client B gọi.
4. Nếu `Retry(Bulkhead(HTTP))`, B có thể lấy permit vì attempt 1 đã release.
5. Nếu `Bulkhead(Retry(HTTP))`, B có thể bị từ chối vì A giữ permit logical.
6. Assert số available permits và HTTP attempts.

Dùng `CountDownLatch`/controlled clock hoặc scheduler thay vì `Thread.sleep` cố định. Mọi test timeout phải có **test deadline** để CI không treo.

### 21.4. RateLimiter và retry attempts

Một stub HTTP trả 503 trước, 200 sau. Cấu hình RateLimiter chỉ cấp một token trong cửa sổ test và không chờ token:

- `Retry(RateLimiter(HTTP))`: attempt sau phải lấy token mới hoặc bị `RequestNotPermitted`.
- `RateLimiter(Retry(HTTP))`: retry bên trong có thể đi ra không lấy thêm token.
- Assert request count **ở server stub**, không chỉ số callback `Supplier.get()` ở client.

### 21.5. Circuit OPEN và HALF_OPEN

- Tạo đủ failures để breaker OPEN.
- Khi OPEN, assert **không có HTTP exchange mới**.
- Retry không được lặp `CallNotPermittedException`.
- Khi chuyển HALF_OPEN, assert đúng số probes được phép và cách quy về successes/failures.
- Với TimeLimiter, test timeout có đi vào breaker metrics và network exchange có bị cancel hay không.
- Với fallback, test breaker vẫn ghi upstream error mặc dù caller nhận degraded result.

## 22. Ma trận kiểm thử chịu lỗi theo mạng và tải

| Test | Điều phải đo |
|---|---|
| 503, 503, 200 | Số HTTP attempts, CB metrics theo thứ tự |
| 503 kéo dài | CB OPEN đúng ngưỡng, retry budget hữu hạn |
| CB OPEN | HTTP requests mới bằng 0 |
| HALF_OPEN | Probe count và state transition |
| 429/Retry-After | Tuân thời gian/quota/deadline |
| Bulkhead full | Permit/rejection, không retry chính rejection |
| RateLimiter exhausted | Token theo attempts, không vượt outbound rate |
| Body read chậm | Timeout và permit release khi response body complete/cancel |
| Retry sau pool-acquire timeout | Tránh tạo thêm hàng đợi khi pool đầy |
| POST server commit rồi mất response | Idempotency/reconciliation, không tạo trùng |
| Multipart/InputStream one-shot | Không retry nếu body không replayable |
| Fallback cache stale | Đúng TTL/tenant; CB thấy upstream failure |
| Fallback cũng thất bại | Có deadline/capacity, không cascade |
| Nhiều replicas | Quota cục bộ vs tổng cluster |
| AOP self-invocation | Chính sách thật sự được proxy kích hoạt |
| Client transport auto-retry | Actual upstream attempts, không nhân retry |
| HTTP/2 streams | Bulkhead giới hạn logical calls, không nhầm connection count |
| Cancel khi download | Stream/connection/DataBuffer cleanup |
| CI timing không ổn định | Latch, clock/scheduler điều khiển, deadline có biên |

Không chỉ mock một `Mono.just(dto)` rồi kết luận retry/timeout và connection release đúng. Cần dùng HTTP stub thực (MockWebServer, WireMock hoặc server kiểm soát network timing) để xác minh body chậm, reset, retry attempts và resource cleanup.

## 23. Quan sát: metric nào nói lên chính sách đang hoạt động?

| Nhóm | Nên theo dõi |
|---|---|
| Logical operations | Rate, success/failure, degraded results, latency p95/p99 |
| HTTP attempts | Actual attempts/operation, status, network errors |
| CircuitBreaker | State, failure rate, slow-call rate, not-permitted calls |
| Retry | Retry count, delay/backoff, retry reason, exhausted attempts |
| Bulkhead | Concurrent calls, available permits, queue/rejected |
| RateLimiter | Granted/denied permissions, wait time |
| Timeout | Pool acquire, connect, headers, read-idle, total deadline |
| Connection pool | Active/leased, idle, pending, max, time-to-acquire |
| Fallback | Usage by reason, stale data age, fallback failure rate |
| Resource | Threads, event-loop blocking, sockets, heap pressure |

**Lưu ý diễn giải:** CB bên ngoài Retry có thể cho failure rate thấp dù attempts/operation=2,5; CB bên trong Retry có thể có failure rate cao dù user operations hầu hết thành công. Phải đặt metric name/description theo **đơn vị đo** và so sánh cả hai lớp.

Không dùng raw URL, token, user ID, idempotency key hoặc request body làm metric labels. Giữ upstream name, HTTP method, route template và error class có cardinality hữu hạn; trace ID có thể dùng trong logs được bảo vệ.

## 24. Những sự cố thường gặp khi đặt thứ tự sai

1. **CB mở quá nhanh:** Retry ngoài CB khiến mỗi logical operation lỗi vài attempts bị đếm nhiều lần. Quyết định có đổi đơn vị đo sang logical operation hay không.
2. **Pool còn rảnh nhưng Bulkhead full:** Bulkhead ngoài Retry giữ permit trong lúc backoff; nếu quota nhằm bảo vệ network calls, cân nhắc Bulkhead trong Retry.
3. **Partner trả 429 dù đã bật limiter:** Limiter ngoài Retry chỉ tính operations, không tính attempts; cần limiter per outbound request hoặc gateway quota.
4. **Timeout 3 giây nhưng request giữ socket 30 giây:** Future/TimeLimiter hết hạn mà blocking I/O không dừng; cấu hình timeout backend và test cancellation thật.
5. **CB không mở khi fallback liên tục:** Fallback nằm trước measurement; chuyển ra sau breaker nếu cần thấy upstream health.
6. **Auth lỗi được fallback thành success:** Không che 401/403 bằng giá trị mặc định cho phép truy cập.
7. **Một lỗi 503 tạo hàng trăm attempts:** Nhiều tầng retry (HTTP transport, application, gateway), backoff không jitter, không có retry budget.
8. **Retry POST tạo giao dịch trùng:** Body repeatable nhưng server không hỗ trợ idempotency; cần operation key và đối soát.
9. **Circuit breaker không hoạt động:** Spring AOP self-invocation hoặc chưa có integration module.
10. **CB đo “success” khi API trả 503:** Raw `exchange()` không ném lỗi và decorator không phân loại status.

## 25. Checklist production

- [ ] Viết rõ pipeline dưới dạng `Outer(Inner(HTTP))`, không dựa vào thứ tự annotation trong file.
- [ ] Chọn CB đo logical operation hay từng HTTP attempt; đo riêng cả hai khi cần.
- [ ] Retry không lặp `CallNotPermittedException`, `BulkheadFullException`, `RequestNotPermitted`.
- [ ] 400/401/403/404/409/412/422 được phân loại riêng khỏi 429/502/503/504.
- [ ] Có maximum attempts, exponential backoff + jitter, Retry-After và total deadline.
- [ ] Bulkhead cấp permit đúng scope logical hay network và release theo response body lifecycle.
- [ ] Rate limiter tính mỗi HTTP attempt nếu upstream tính quota theo requests.
- [ ] Có timeouts acquire/connect/TLS/read và overall deadline cho operation.
- [ ] TimeLimiter/cancellation được kiểm tra với backend thực, không chỉ future error.
- [ ] Fallback nằm sau measurement cần thiết, không trả fake success cho thanh toán/xác thực.
- [ ] POST/PATCH chỉ retry khi body replayable và idempotency/reconciliation được hỗ trợ.
- [ ] Không có retry ẩn vượt ngân sách giữa HTTP client, Feign, gateway và resilience wrapper.
- [ ] CB HALF_OPEN probes và thresholds được test ở lượng traffic thực.
- [ ] Spring annotations qua proxy, aspect order và return type đã xác minh.
- [ ] WebClient `retryWhen` có publisher body replayable; lifecycle cancel/release đúng.
- [ ] Streaming endpoints dùng timeout/reconnect policy riêng.
- [ ] Giới hạn quota theo pod đã được đối chiếu với replica count và quota cluster.
- [ ] Dashboard phân biệt operations, attempts, CB state, limiter/bulkhead rejection, timeouts và fallback.
- [ ] Có test 503, 429, OPEN, HALF_OPEN, bão hòa, body chậm, POST after-commit.
- [ ] Không ghi token, raw body, URL có PII hoặc idempotency key vào metric labels.

## 26. Câu hỏi tự kiểm tra

1. Với GET có kết quả 503, 503, 200, hai thứ tự `Retry(CB(HTTP))` và `CB(Retry(HTTP))` ghi metrics khác nhau thế nào?
2. Vì sao retry `CallNotPermittedException` khi CB OPEN là chống mẫu?
3. Một phép thử HALF_OPEN nên đại diện cho HTTP attempt hay logical operation?
4. Khi có backoff 500 ms, Bulkhead giữ permit bao lâu trong hai thứ tự `BH(Retry(HTTP))` và `Retry(BH(HTTP))`?
5. Với quota 20 HTTP requests/s, tại sao `RL(Retry(HTTP))` có thể vượt quota?
6. Khi `RL(BH(HTTP))`, trường hợp nào đã tiêu token nhưng không có outbound request?
7. `Retry(TimeLimiter(2s, HTTP))` có bảo đảm SLA 3 giây không?
8. CircuitBreaker phải nằm ở đâu nếu muốn ghi nhận timeout tổng?
9. Vì sao `CB(Fallback(HTTP))` dễ làm breaker đo “healthy” sai?
10. Một POST payment timeout sau khi gửi body. Vì sao body repeatable vẫn chưa đủ để retry?
11. Vì sao Bulkhead không phải TCP pool, RateLimiter không phải Bulkhead?
12. Một Spring method có ba annotations, đổi thứ tự annotation source có đổi AOP execution không?
13. `this.protectedMethod()` có nguy cơ bypass resilience annotation vì sao?
14. Trong Reactor, timeout trước retry khác timeout sau retry thế nào?
15. Vì sao retry một hot Flux upload không tự gửi lại dữ liệu từ đầu?
16. Hãy thiết kế test chứng minh bulkhead release permit giữa attempts.
17. Vì sao breaker thành công 95% nhưng attempts/operation=2,5 vẫn đáng báo động?
18. Nếu có 10 pods mỗi pod cho 20 requests/s còn quota đối tác chỉ 100/s, cần thay đổi gì?
19. Thiết kế pipeline cho Catalog GET với stale cache, 3 attempts, max 8 concurrent calls và deadline 4 giây.
20. Thiết kế flow cho Create Order có Idempotency-Key, trạng thái UNKNOWN sau timeout và reconciliation.
21. Cần theo dõi metrics nào để phân biệt 503 upstream với rejection bởi local bulkhead?
22. Với SSE sống hàng giờ, tại sao không nên chờ toàn stream complete dưới timeout vài giây?

## 27. Tài liệu tham khảo

- **Resilience4j — Decorators/Getting Started:** cách kết hợp và thứ tự decorator. https://resilience4j.readme.io/docs/getting-started
- **Resilience4j — Spring Boot annotations and Aspect Order:** thứ tự mặc định thông dụng, cấu hình aspects. https://resilience4j.readme.io/docs/getting-started-3
- **Resilience4j — CircuitBreaker:** states, sliding window, threshold, HALF_OPEN. https://resilience4j.readme.io/docs/circuitbreaker
- **Resilience4j — Retry:** attempts, exception predicates, backoff. https://resilience4j.readme.io/docs/retry
- **Resilience4j — Bulkhead:** semaphore và thread-pool isolation. https://resilience4j.readme.io/docs/bulkhead
- **Resilience4j — RateLimiter:** tokens, refresh period và waiting policy. https://resilience4j.readme.io/docs/ratelimiter
- **Resilience4j — TimeLimiter:** completion-stage timeout và cancellation. https://resilience4j.readme.io/docs/timeout
- **Resilience4j — Decorators source/Javadoc:** ví dụ `Fallback(Retry(CircuitBreaker(Function)))` mô tả order. https://github.com/resilience4j/resilience4j/blob/master/resilience4j-all/src/main/java/io/github/resilience4j/decorators/Decorators.java
- **Spring Cloud CircuitBreaker Resilience4j:** integration, bulkhead implementations và config. https://docs.spring.io/spring-cloud-circuitbreaker/docs/current/reference/html/spring-cloud-circuitbreaker-resilience4j.html
- **Spring Framework — REST Clients:** RestClient, request factory và status handling. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** reactive HTTP request/response và resource lifecycle. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Project Reactor — Core Reference:** `retryWhen`, `timeout`, `transformDeferred`, cold publishers. https://projectreactor.io/docs/core/release/reference/
- **RFC 9110 — HTTP Semantics:** idempotency, 429/503, Retry-After, method semantics. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details:** error representation cho HTTP APIs. https://www.rfc-editor.org/rfc/rfc9457

**Ghi nhớ:** Thứ tự chính sách quyết định **ai thấy mỗi attempt, ai thấy cả logical operation, ai giữ permit khi backoff và ai quan sát timeout/fallback**. `Retry(CircuitBreaker(HTTP))` và `CircuitBreaker(Retry(HTTP))` có ý nghĩa measurement khác nhau; `Retry(Bulkhead(HTTP))` giữ permit theo attempt; `Retry(RateLimiter(HTTP))` tính token theo attempt; deadline ngoài retry chặn tổng thời gian. Hãy thể hiện ý định bằng biểu thức lồng nhau, kết hợp timeout transport, idempotency và resource cleanup, rồi xác minh bằng HTTP stub/metrics thực.
