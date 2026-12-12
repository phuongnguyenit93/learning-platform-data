# Giới hạn số lần thử và tổng thời gian hoàn thành

## 1. Bài toán: retry giúp phục hồi, nhưng có thể kéo dài lỗi

Một Order Service nhận yêu cầu thanh toán. Service gọi Payment Provider qua HTTP. Provider đôi khi trả `503 Service Unavailable`, connection reset hoặc timeout. Nếu request thất bại tạm thời, gọi lại có thể thành công. Nhưng nếu service retry mãi, một request có thể giữ thread, connection, transaction hoặc hàng đợi trong nhiều phút; khi provider đang quá tải, hàng nghìn requests cùng retry có thể làm sự cố nặng hơn. Trường hợp nguy hiểm nhất: provider đã trừ tiền nhưng response bị mất. Client thấy timeout rồi gửi lại, tạo hai khoản charge nếu operation không idempotent.

Vì vậy một chính sách retry phải trả lời đồng thời hai câu hỏi:

1. **Thử tối đa bao nhiêu lần?** Lần gọi ban đầu có được tính trong số lần tối đa không?
2. **Toàn bộ operation được phép kéo dài bao lâu?** Bao gồm thời gian chờ connection, từng attempt, backoff, retry, queueing và các tầng phụ thuộc.

Bài này thuộc chương **Lỗi và khả năng phục hồi**, trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module học cách xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

Sau bài học, bạn có thể:

- Phân biệt **max attempts**, **retry count**, **per-attempt timeout**, **total deadline** và **maximum elapsed time**.
- Xây dựng retry policy với số lần thử hữu hạn, exponential backoff, cap và jitter.
- Phân loại lỗi transient, permanent và ambiguous outcome trước khi quyết định retry.
- Truyền deadline xuyên qua các service và không cấp cho attempt sau thời gian còn lại bằng 0.
- Tính ngân sách thời gian tổng thể từ timeout, backoff và overhead.
- Bảo vệ side effects bằng idempotency key, transaction và durable state khi response bị mất.
- Tránh retry amplification, retry storm và nhiều lớp retry lồng nhau.
- Kiểm thử số lần gọi, thời gian hoàn thành, cancellation, retry headers và trạng thái đã commit bằng JUnit, Spring TestContext, WireMock và Testcontainers.

**Nguyên tắc xuyên suốt:** một retry policy tốt có **giới hạn attempt**, **giới hạn thời gian**, **điều kiện lỗi được retry**, **backoff**, và **bảo đảm an toàn cho side effect**. Thiếu một trong các phần này, retry có thể biến lỗi ngắn thành sự cố kéo dài.

## 2. Ví dụ xuyên suốt: Order gọi Payment Provider

Luồng đồng bộ:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order API
    participant P as Payment Provider
    participant D as PostgreSQL
    C->>O: POST /orders/{id}/payment
    O->>P: POST /charges (attempt 1)
    P--xO: 503 / timeout
    Note over O: Backoff trong retry budget
    O->>P: POST /charges (attempt 2)
    P-->>O: 201 charge accepted
    O->>D: Commit payment status + operation result
    O-->>C: 200/201 result
```

Giả sử yêu cầu đến có deadline 2 giây, mỗi lần gọi provider có timeout tối đa 500 ms, tối đa 3 attempts (tính cả lần đầu), và backoff tăng dần 100 ms rồi 200 ms, có jitter. Các con số là **ví dụ**, phải được chọn theo latency SLO, provider contract và thời gian còn lại của caller.

### 2.1. Ba kết quả khác nhau khi gọi provider

| Kết quả | Điều có thể biết | Retry? |
| --- | --- | --- |
| Nhận HTTP 503 rõ ràng | Provider báo tạm không phục vụ theo response | Thường retry nếu operation/contract cho phép |
| Connect failure trước khi request được gửi | Request có thể chưa tới provider | Thường retry được |
| Timeout sau khi request đã gửi | Provider có thể đã commit charge, response thất lạc | Chỉ retry an toàn khi có idempotency/reconciliation |

Không gộp mọi `IOException` hoặc mọi `5xx` thành “chưa thực hiện”. **Client không biết kết quả** không có nghĩa provider chưa thực hiện.

### 2.2. Hợp đồng nghiệp vụ

- Cùng một yêu cầu thanh toán logical operation giữ nguyên `paymentOperationId`/idempotency key qua mọi attempts.
- Mỗi attempt có ID riêng để trace, nhưng không làm thay đổi identity của charge.
- Khi hết attempts hoặc hết deadline, API trả lỗi theo contract và lưu trạng thái đủ để tra cứu/reconcile.
- Nếu provider đã charge nhưng response mất, retry với cùng key phải trả lại cùng kết quả hoặc cho phép query operation.
- Không giữ DB transaction/row lock trong lúc ngủ backoff hoặc chờ remote provider nếu không có lý do rõ ràng.

## 3. Từ vựng: attempts, retries, timeout và deadline

| Thuật ngữ | Nghĩa | Ví dụ |
| --- | --- | --- |
| Initial attempt | Lần gọi đầu tiên | Attempt 1 |
| Retry | Lần gọi lại sau một attempt thất bại | Attempt 2, 3 |
| Max attempts | Tổng số lần gọi tối đa theo policy phổ biến | 3 attempts = 1 initial + 2 retries |
| Max retries | Số lần gọi lại sau lần đầu | 2 retries |
| Per-attempt timeout | Thời gian tối đa một attempt được chờ | 500 ms |
| Total deadline | Mốc cuối cùng operation phải dừng/chấm dứt | 2 s kể từ ingress |
| Max elapsed time | Ngưỡng thời gian tổng của retry mechanism | 2 s kể từ lúc retry bắt đầu |
| Backoff | Khoảng chờ trước attempt tiếp theo | 100 ms, 200 ms |
| Retry-After | Server gợi ý thời điểm được thử lại | 1 giây hoặc HTTP date |
| Retry budget | Ngân sách attempts/retries được phép tiêu thụ | 2 retries/request hoặc token budget |

### 3.1. Max attempts thường bao gồm lần gọi đầu

Nếu cấu hình `maxAttempts = 3`, cách hiểu phổ biến trong Resilience4j và Spring Retry là **tối đa 3 lần thực thi method**, bao gồm lần đầu. Khi đó có tối đa 2 retries.

```text
maxAttempts = 3
  attempt 1: initial call
  attempt 2: retry #1
  attempt 3: retry #2
  stop
```

Một API/library khác có thể dùng tên `maxRetries` để chỉ số lần gọi lại **sau** lần đầu. Luôn kiểm tra semantics của đúng framework/version đang dùng và viết test đếm actual calls. Không chỉ dựa vào tên config.

### 3.2. Max attempts không đặt ra deadline

Ba attempts có thể mất 30 ms nếu provider nhanh, nhưng cũng có thể kéo dài 30 giây nếu mỗi attempt có timeout 10 giây và backoff lớn. Ngược lại, deadline 2 giây có thể dừng operation sau 1 hoặc 2 attempts dù max attempts còn dư.

### 3.3. Timeout của một attempt khác timeout của operation

Nếu request client chờ 2 giây, nhưng mỗi downstream call có timeout 5 giây, service có thể tiếp tục làm việc sau khi client đã bỏ cuộc. Deadline phải được **propagate và kiểm tra** trước mỗi attempt, không chỉ đặt timeout độc lập cho HTTP client.

## 4. Tính ngân sách thời gian hoàn thành

Tổng thời gian của retry loop có thể ước lượng:

\[
T_{\text{total}} =
T_{\text{queue}} +
\sum_{i=1}^{N} T_{\text{attempt},i} +
\sum_{i=1}^{N-1} T_{\text{backoff},i} +
T_{\text{overhead}}
\]

Trong đó:

- \(N\) là tổng số attempts thực sự chạy, không vượt `maxAttempts`.
- \(T_{\text{attempt},i}\) bao gồm connect/request/response/processing theo client semantics.
- \(T_{\text{backoff},i}\) là thời gian chờ trước lần tiếp theo.
- \(T_{\text{queue}}\) có thể là thời gian chờ thread pool, connection pool, rate limiter hoặc bulkhead.
- \(T_{\text{overhead}}\) gồm serialization, scheduling, cleanup và các bước orchestration khác.

### 4.1. Ví dụ tính tổng thời gian

Giả sử:

| Thành phần | Giới hạn |
| --- | ---: |
| Attempts | 3 |
| Timeout mỗi attempt | 400 ms |
| Backoff trước attempt 2 | 100 ms |
| Backoff trước attempt 3 | 200 ms |
| Queueing + overhead dự phòng | 150 ms |

Worst-case ước lượng:

\[
3 \times 400 + 100 + 200 + 150 = 1650\text{ ms}
\]

Nếu caller deadline chỉ 1.2 giây, cấu hình trên không thể bảo đảm operation hoàn tất trong budget ở worst case. Cần giảm timeout/attempt/backoff, hoặc đổi workflow thành asynchronous.

### 4.2. Budget phải dành chỗ cho các tầng tiếp theo

Nếu API deadline 2 giây, không được cấp toàn bộ 2 giây cho Payment Provider rồi còn kỳ vọng serialize response, commit DB và trả kết quả trước deadline. Có thể dành 200 ms cho commit/response/cleanup; khi downstream chỉ còn 1.8 giây, attempt timeout phải được clamp theo **remaining budget**.

### 4.3. Deadline là upper bound, không phải lời hứa scheduler chính xác

Timeout thường là best-effort. Thread có thể được đánh thức muộn; socket close có thể cần thời gian; driver có thể không hủy được một operation đã gửi; process pause/GC có thể làm wall-clock completion vượt budget. Test cần xác định contract là:

- Không **bắt đầu** attempt mới sau deadline.
- Không **chờ** một attempt quá per-attempt timeout nếu client hỗ trợ.
- Gửi cancellation/interrupt khi budget hết.
- Ghi nhận `DEADLINE_EXCEEDED` và reconcile side effect chưa rõ.

Không hứa mọi remote operation bị rollback đúng nanosecond khi timer hết.

## 5. Xây retry policy từ yêu cầu thay vì chọn số ngẫu nhiên

Trước khi đặt `maxAttempts=5`, hãy xác định:

1. **SLO:** caller chấp nhận operation hoàn tất trong bao lâu?
2. **Failure rate:** lỗi nào có khả năng phục hồi trong khoảng đó?
3. **Dependency contract:** provider khuyến nghị retry, rate limit và Retry-After ra sao?
4. **Side effect:** operation có idempotent hoặc có idempotency key không?
5. **Load:** retry có làm provider đang lỗi nặng hơn không?
6. **Fallback:** sau deadline, trả lỗi, enqueue async, dùng cache hay chấp nhận trạng thái pending?
7. **Observability:** có thể biết attempt cuối, failure class và total elapsed không?

### 5.1. Ví dụ policy minh họa

```yaml
payment:
  retry:
    max-attempts: 3
    per-attempt-timeout: 400ms
    total-deadline: 1800ms
    initial-backoff: 100ms
    max-backoff: 500ms
    multiplier: 2.0
    jitter: full
    retryable-statuses: [429, 502, 503, 504]
```

Đây là **domain configuration minh họa**, không phải property tự có của Spring Boot. Cần bind vào `@ConfigurationProperties`, validate quan hệ giữa fields (positive durations, attempts >= 1, maxBackoff >= initialBackoff, total deadline hợp lý) và test effective policy. Không đưa credentials hoặc endpoint vào cùng retry config.

### 5.2. Policy khác nhau theo dependency

Payment Provider có thể yêu cầu idempotency key và Retry-After; PostgreSQL transaction retry cần rollback/fresh transaction; Kafka consumer retry dựa vào delivery/offset/DLT. Không dùng một `maxAttempts=3` chung cho mọi dependency mà không xem semantics.

## 6. Phân loại lỗi: transient, permanent và kết quả chưa rõ

Retry chỉ có ích nếu lỗi **có khả năng thay đổi khi thử lại** và operation có thể được thực hiện an toàn.

| Nhóm | Ví dụ | Hành động thường phù hợp |
| --- | --- | --- |
| Transient availability | HTTP 503/502/504, connection reset, temporary DNS/connect failure | Retry hữu hạn với backoff nếu operation an toàn |
| Rate limiting | HTTP 429, provider quota | Tôn trọng Retry-After, budget và rate limits |
| Temporary contention | DB deadlock victim, serialization failure | Rollback transaction rồi retry transaction mới |
| Permanent client error | HTTP 400/401/403/404/422 do input/quyền | Không retry mù; sửa request/credentials/authorization |
| Business conflict | Order đã PAID, version conflict theo contract | Re-read/resolve conflict hoặc trả domain result |
| Configuration error | Invalid URL, missing secret, wrong TLS trust | Fail fast/alert; retry không sửa config |
| Ambiguous outcome | Timeout sau khi gửi charge, response bị mất sau commit | Query/reconcile hoặc retry cùng idempotency key |
| Resource exhaustion | Pool/thread/connection exhaustion | Thường reject/backpressure; retry rộng có thể làm tệ hơn |

### 6.1. Không retry mọi exception

Phản mẫu:

```java
try {
    return paymentClient.charge(request);
} catch (Exception ex) {
    return retryForever(request);
}
```

Code này có thể retry lỗi validation, authentication, programming bug, serialization failure hoặc cancellation. Một retry classifier cần xét **exception type, HTTP status, operation semantics và remaining deadline**.

### 6.2. HTTP status không phải phân loại tuyệt đối

| Status | Gợi ý thường gặp | Lưu ý |
| --- | --- | --- |
| 400 | Permanent request error | Không retry cùng payload |
| 401 | Authentication | Refresh token có thể là flow riêng; không lặp vô hạn credential sai |
| 403 | Authorization/policy | Thường không retry |
| 404 | Resource absent | Có thể retry trong eventual provisioning flow, nhưng không mặc định |
| 408 | Request timeout | Outcome có thể chưa rõ với write |
| 409 | Conflict | Có thể là idempotency replay hoặc business conflict; đọc response contract |
| 422 | Validation/business rule | Không retry cùng input |
| 429 | Rate limit | Tôn trọng Retry-After và global budget |
| 500 | Server error | Có thể transient hoặc permanent bug; chỉ retry safe operation |
| 501 | Not implemented | Thường permanent |
| 502/503/504 | Gateway/unavailable/timeout | Thường retry được nếu operation an toàn và còn deadline |

Đây là heuristic, không phải quy tắc toàn Internet. Payment provider có thể định nghĩa status/body codes riêng; test classifier theo **provider contract**.

### 6.3. Transport exception cần phân biệt phase

Connect refused trước khi TCP connection thành công thường khác socket read timeout sau khi body đã gửi. HTTP client có thể không cung cấp đủ thông tin chắc chắn để biết provider đã commit hay chưa. Nếu outcome ambiguous, idempotency/reconciliation quan trọng hơn cố đoán từ exception class.

### 6.4. Cancellation không phải transient failure

Nếu caller hủy request hoặc thread bị interrupt, không tự retry operation. Giữ interrupt flag, propagate cancellation và dừng công việc có thể dừng an toàn. Nếu remote side effect đã gửi, ghi nhận trạng thái unknown/reconcile theo contract; không bắt `InterruptedException` rồi bỏ qua.

## 7. Max attempts và max elapsed time phải cùng tồn tại

Một retry policy thực tế thường có ít nhất hai giới hạn:

- `maxAttempts`: chặn số lần gọi, tránh loop vô hạn.
- `totalDeadline` hoặc `maxElapsedTime`: chặn tổng thời gian, kể cả khi từng attempt rất chậm.

### 7.1. Ví dụ deadline dừng trước khi hết attempts

```text
Total deadline: 1000 ms
Max attempts:   5

Attempt 1: 400 ms, fails
Backoff:   100 ms
Attempt 2: 400 ms, fails
Elapsed:   900 ms
Remaining: 100 ms

Attempt 3 timeout would need 400 ms
=> Do not start attempt 3.
```

Một policy không nên cấp 400 ms cho attempt 3 chỉ vì `maxAttempts` còn dư. Nếu remaining budget nhỏ hơn minimum viable timeout, dừng và báo deadline exceeded.

### 7.2. Max elapsed time bắt đầu từ đâu?

Ghi rõ deadline bắt đầu:

- Từ lúc API ingress nhận request.
- Từ lúc service bắt đầu logical operation.
- Từ lúc retry wrapper bắt đầu.
- Từ lúc job worker claim message.

Nếu deadline là caller-to-provider end-to-end, bắt đầu lại một budget mới ở mỗi service sẽ **reset thời gian**, làm tổng thời gian vượt SLO. Propagate một absolute deadline hoặc remaining timeout xuyên service.

### 7.3. Không cộng các timeout độc lập mà quên queue

Connection pool acquisition, thread-pool queue và rate limiter có thể tiêu thụ budget trước khi network request bắt đầu. Nếu timeout HTTP là 500 ms nhưng request đợi pool 1 giây, tổng operation đã trễ. Hãy cấu hình/đo timeout theo đúng tầng, không đặt một con số duy nhất rồi coi đó là total deadline.

## 8. Exponential backoff và giới hạn tối đa

Backoff giúp dependency có thời gian phục hồi và giảm tải do retry dồn dập. Một công thức cơ bản:

\[
b_n = \min(b_{\max}, b_0 \times m^{n-1})
\]

Trong đó:

- \(b_0\): initial delay.
- \(m\): multiplier, thường lớn hơn 1.
- \(n\): thứ tự retry (lần gọi lại đầu tiên dùng \(n=1\)).
- \(b_{\max}\): cap, không để delay tăng vô hạn.

### 8.1. Ví dụ

Với \(b_0=100\text{ ms}\), \(m=2\), \(b_{\max}=800\text{ ms}\):

| Retry trước attempt | Delay cơ sở |
| --- | ---: |
| Retry 1 | 100 ms |
| Retry 2 | 200 ms |
| Retry 3 | 400 ms |
| Retry 4 | 800 ms |
| Retry 5 | 800 ms |
| Retry 6 | 800 ms |

### 8.2. Backoff không được vượt deadline

Trước khi ngủ, tính remaining deadline. Nếu `delay >= remaining`, không ngủ rồi thử thêm một attempt vô ích; kết thúc operation theo deadline. Nếu còn rất ít budget, attempt tiếp theo có thể chỉ có timeout 10 ms và gần như không thể hoàn tất; policy nên có **minimum attempt budget** để tránh bắt đầu một công việc chắc chắn thất bại.

### 8.3. Backoff có thể được reset ở logical operation mới

Không giữ một bộ đếm backoff toàn cục cho mọi requests. Mỗi logical operation có retry state riêng; nếu có circuit breaker/rate limiter, đó là state dùng chung theo dependency nhưng khác với attempt counter của một request.

## 9. Jitter: tránh hàng nghìn requests retry cùng lúc

Nếu 10.000 requests cùng thất bại lúc 10:00:00 và tất cả chờ đúng 1 giây, chúng sẽ retry đồng loạt lúc 10:00:01. Đây là **thundering herd**.

Jitter thêm độ ngẫu nhiên vào delay:

| Kiểu | Công thức minh họa | Đặc điểm |
| --- | --- | --- |
| No jitter | \(d=b_n\) | Nhiều clients có thể đồng bộ |
| Full jitter | \(d \sim U(0,b_n)\) | Phân tán rộng trong khoảng 0..cap |
| Equal jitter | \(d=b_n/2+U(0,b_n/2)\) | Giữ tối thiểu nửa delay |
| Decorrelated jitter | Delay kế phụ thuộc delay trước trong giới hạn | Giảm đồng bộ, phân phối khác |

### 9.1. Randomness phải có thể điều khiển trong test

Không assert chính xác một delay ngẫu nhiên như 173 ms khi production dùng random source. Inject `RandomGenerator`/random function hoặc backoff strategy, rồi test:

- Delay không âm.
- Delay không vượt cap.
- Distribution nằm trong range.
- Cùng seed cho test deterministic nếu implementation hỗ trợ.
- Deadline vẫn thắng backoff khi hết budget.

### 9.2. Không dùng jitter để thay max delay

Full jitter \(U(0,b_n)\) vẫn có thể sinh delay gần \(b_n\); nếu \(b_n\) không cap, thời gian chờ vẫn tăng vô hạn. Cần cả **exponential growth**, **maximum backoff** và **total deadline**.

### 9.3. Retry budget cấp dependency

Jitter giảm đồng bộ thời điểm, nhưng không giảm tổng số requests. Nếu dependency đang quá tải, vẫn cần max attempts, circuit breaker, rate limit hoặc retry budget toàn service.

## 10. Retry-After và hướng dẫn từ server

HTTP 429 hoặc 503 có thể trả:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
```

Hoặc một HTTP date:

```http
Retry-After: Sat, 12 Dec 2026 10:15:00 GMT
```

Client nên parse theo HTTP semantics (delta-seconds hoặc HTTP-date), tính thời gian còn lại và **không thử trước khi server yêu cầu** nếu contract quy định tôn trọng header.

### 10.1. Kết hợp với backoff nội bộ

Đầu tiên cap local exponential backoff:


\[
d_{\text{local}} = \min(d_{\text{exponential}}, d_{\text{max-policy}})
\]

Sau đó tôn trọng server minimum và chỉ cộng jitter không âm:

\[
d_{\text{actual}} = \max(d_{\text{local}}, d_{\text{retry-after}}) + j,\quad j \geq 0
\]

Nếu `d_actual` vượt remaining caller deadline, client nên kết thúc/đẩy sang async thay vì âm thầm retry sớm hơn hướng dẫn. Nếu policy bắt buộc tôn trọng server delay, không được cap xuống thấp rồi vi phạm contract; có thể từ chối synchronous retry và trả trạng thái retryable.

### 10.2. HTTP-date phụ thuộc wall clock

Retry-After dạng date yêu cầu so sánh với thời điểm hiện tại. Đồng hồ client/server có thể lệch; nếu có `Date` response header, có thể tính khoảng cách theo server date theo policy. Kiểm thử parser với fixed `Clock`, các format hợp lệ/invalid, timezone GMT và date đã qua. Sau khi chuyển thành duration, đo elapsed bằng monotonic ticker.

### 10.3. Header không hợp lệ hoặc quá lớn

Không để `Retry-After: -10`, `999999999999999999999` hoặc chuỗi sai định dạng làm overflow/negative sleep. Chọn policy rõ: bỏ header invalid và dùng local backoff, hoặc fail theo provider contract; giới hạn parsing và không tạo unbounded delay.

## 11. Dùng monotonic time để đo deadline

`Instant`/wall clock phù hợp timestamp nghiệp vụ, audit và Retry-After HTTP-date. Để đo elapsed time và timeout trong cùng process, dùng **monotonic clock** như `System.nanoTime()` hoặc abstraction `Ticker`. Wall clock có thể nhảy do NTP, daylight saving hoặc admin clock change; monotonic time được thiết kế để đo khoảng thời gian trôi qua.

### 11.1. Phân biệt nguồn thời gian

| Việc cần làm | API phù hợp |
| --- | --- |
| Order expires at một timestamp | `Instant`/injected `Clock` |
| Cron 02:00 ở timezone | `ZonedDateTime`/scheduler clock semantics |
| Đo operation mất bao lâu | `System.nanoTime()`/Ticker |
| Tính elapsed retry budget | Monotonic ticker |
| Parse Retry-After HTTP date | Wall clock/Clock, rồi chuyển thành duration |
| Log thời điểm attempt | `Instant` UTC |

### 11.2. Tránh deadline bằng wall-clock

Phản mẫu:

```java
Instant deadline = Instant.now().plusSeconds(2);
while (Instant.now().isBefore(deadline)) {
    // retry
}
```

Nếu wall clock nhảy lùi, loop có thể kéo dài; nếu nhảy tới, operation có thể dừng sớm. Dùng monotonic ticker cho deadline. Có thể giữ một `Instant` deadline để propagate qua network, nhưng mỗi service nên chuyển thành **remaining duration** và tạo local monotonic deadline khi nhận request.

### 11.3. Propagate remaining timeout

Một service có thể nhận deadline 2 giây, đã dùng 700 ms ở gateway/authentication; phần còn lại khoảng 1.3 giây. Khi gọi Payment Provider, gửi timeout/metadata tương ứng với remaining budget (theo protocol/headers được tổ chức thống nhất). Không tạo lại full 2 giây ở mỗi downstream call.

## 12. Timeout ở từng tầng: connect, response, pool và operation

Một request HTTP có thể có nhiều timeout khác nhau:

| Timeout | Chặn điều gì | Không nhất thiết chặn |
| --- | --- | --- |
| Connection timeout | Thời gian thiết lập kết nối TCP/TLS theo client | Thời gian đọc body sau khi connect |
| Connection-pool acquisition timeout | Chờ lấy connection khả dụng | Network round trip |
| Response/read timeout | Chờ response/body progress theo client | Toàn bộ logical retries |
| Request timeout | Deadline cho một HTTP request theo API client | Retry loop bên ngoài |
| Per-attempt timeout | Một lần thử dependency | Backoff/attempt khác |
| Total operation deadline | Toàn logical operation | Remote side effect đã commit nhưng response mất |
| Queue/worker timeout | Thời gian chờ task trong executor | External provider processing sau khi gửi |

### 12.1. Một HTTP request timeout không tự cắt mọi công việc

Java `HttpRequest.timeout(Duration)` đặt timeout cho request theo API `HttpClient`; `connectTimeout` thuộc client connection setup. Các client khác (Apache HttpClient, OkHttp, WebClient/Reactor Netty) có các timeout riêng. Timeout response không tự chứng minh server đã hủy request hoặc rollback side effect.

### 12.2. Clamp attempt timeout theo remaining budget

Nếu configured per-attempt timeout là 500 ms nhưng chỉ còn 180 ms, attempt tiếp theo không được cấp 500 ms rồi vượt caller deadline. Dùng:

\[
T_{\text{attempt}} =
\min(T_{\text{configured}}, T_{\text{remaining}})
\]

Nếu \(T_{\text{remaining}}\) nhỏ hơn ngưỡng tối thiểu cần để attempt có ý nghĩa, không bắt đầu.

### 12.3. Không đặt mọi timeout cùng một con số

Ví dụ connect timeout 500 ms, response timeout 500 ms và total deadline 500 ms **không** đồng nghĩa toàn operation tối đa 500 ms nếu các timeout được áp độc lập hoặc retries có thể lặp. Cấu hình phải dựa trên nesting/semantics của HTTP client, connection pool, retry wrapper và cancellation.

## 13. Hết deadline phải dừng bắt đầu attempts mới

Một retry loop đúng cần kiểm tra deadline **trước lần gọi đầu**, **trước mỗi retry**, và **trước khi ngủ backoff**.

### 13.1. Pseudocode

```text
started = monotonicNow()

for attempt in 1..maxAttempts:
    remaining = totalBudget - elapsedSince(started)
    if remaining <= 0:
        stop with DEADLINE_EXCEEDED

    attemptTimeout = min(perAttemptTimeout, remaining)
    if attemptTimeout < minimumUsefulAttempt:
        stop with DEADLINE_EXCEEDED

    try operation(attemptTimeout)
        return success
    catch error:
        if not retryable(error):
            throw error
        if attempt == maxAttempts:
            throw attempts exhausted

        delay = backoff(attempt, error)
        remaining = totalBudget - elapsedSince(started)
        if delay >= remaining:
            stop with DEADLINE_EXCEEDED
        sleep(delay)
```

Đây là algorithm outline. Production code còn cần preserve interrupt, cancellation, retry-after, exception cause, telemetry, deadline propagation và xử lý unknown outcomes.

### 13.2. Không bắt đầu một attempt sau khi deadline đã qua

Nếu thread bị pause 2 giây trong GC hoặc executor queue, lúc thức dậy phải kiểm tra remaining budget **lại**. Đừng tính remaining trước khi enqueue rồi dùng con số cũ sau khi runnable đã đợi lâu.

### 13.3. Cancellation của future khác rollback

`Future.cancel(true)` hoặc reactive cancellation có thể interrupt/cancel local execution. Nó không đảm bảo provider đã hủy request đã gửi hoặc transaction remote rollback. Cần phân biệt local thread không tiếp tục chờ, client đóng socket/stream nếu hỗ trợ, server có thể đã commit side effect và client phải query/reconcile theo idempotency key nếu outcome chưa rõ.

## 14. Một retry loop có thể test: inject Ticker, Sleeper và Random

Ví dụ sau minh họa cấu trúc để **thời gian không phải chờ thật**. Đây là code teaching sample; cần bổ sung domain exception, metrics, logging và protocol-specific cancellation cho production.

```java
@FunctionalInterface
interface NanoTicker {
    long read();
}

@FunctionalInterface
interface Sleeper {
    void sleep(Duration duration) throws InterruptedException;
}

@FunctionalInterface
interface Attempt<T> {
    T execute(Duration timeout) throws Exception;
}

@FunctionalInterface
interface RetryClassifier {
    boolean isRetryable(Exception error);
}

record RetryPolicy(
    int maxAttempts,
    Duration totalBudget,
    Duration perAttemptTimeout,
    Duration minimumAttemptBudget,
    Duration initialBackoff,
    Duration maxBackoff
) {}
```

Một loop minh họa:

```java
final class BoundedRetry {
    private final NanoTicker ticker;
    private final Sleeper sleeper;
    private final RetryClassifier classifier;
    private final RetryPolicy policy;

    BoundedRetry(
            NanoTicker ticker,
            Sleeper sleeper,
            RetryClassifier classifier,
            RetryPolicy policy) {
        this.ticker = ticker;
        this.sleeper = sleeper;
        this.classifier = classifier;
        this.policy = policy;
    }

    <T> T execute(Attempt<T> operation) throws Exception {
        long started = ticker.read();
        Exception lastFailure = null;

        for (int attempt = 1;
             attempt <= policy.maxAttempts();
             attempt++) {
            Duration remaining = remainingSince(started);
            if (remaining.isZero() || remaining.isNegative()) {
                throw deadlineExceeded(lastFailure);
            }

            Duration timeout = min(
                policy.perAttemptTimeout(),
                remaining
            );
            if (timeout.compareTo(
                    policy.minimumAttemptBudget()) < 0) {
                throw deadlineExceeded(lastFailure);
            }

            try {
                return operation.execute(timeout);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (Exception failure) {
                lastFailure = failure;
                if (!classifier.isRetryable(failure)
                        || attempt == policy.maxAttempts()) {
                    throw failure;
                }

                Duration delay = backoffForRetry(attempt);
                remaining = remainingSince(started);
                if (delay.compareTo(remaining) >= 0) {
                    throw deadlineExceeded(failure);
                }
                try {
                    sleeper.sleep(delay);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    private Duration remainingSince(long started) {
        long elapsed = ticker.read() - started;
        return policy.totalBudget().minusNanos(elapsed);
    }

    private Duration backoffForRetry(int retryNumber) {
        long multiplier = 1L << Math.min(retryNumber - 1, 30);
        Duration raw = policy.initialBackoff().multipliedBy(multiplier);
        return min(raw, policy.maxBackoff());
    }

    private static Duration min(Duration a, Duration b) {
        return a.compareTo(b) <= 0 ? a : b;
    }

    private static RuntimeException deadlineExceeded(
            Exception cause) {
        return new RetryDeadlineExceededException(
            "Retry operation deadline exceeded", cause
        );
    }
}
```

Đoạn code là **mẫu giải thích**, không nên copy nguyên trạng vào production:

- `maxAttempts` và durations phải được validate khi tạo policy; `totalBudget` phải dương, `maxAttempts >= 1`, backoff không âm.
- `backoffForRetry` chưa có jitter/Retry-After và giới hạn shift chỉ để tránh overflow đơn giản; production nên tính arithmetic có cap an toàn.
- `remainingSince` dùng hiệu hai giá trị monotonic ticker; với budget thực tế nhỏ hơn nửa chu kỳ wrap của long, phép trừ phù hợp. Không truyền raw nanoTime timestamp qua network.
- `operation.execute(timeout)` phải **thực sự áp timeout** ở HTTP/DB client. Truyền Duration vào helper không tự hủy request.
- Nếu sleeper bị interrupt, giữ interrupt flag và dừng. Không retry interruption.
- `deadlineExceeded` cần được định nghĩa exception và preserve cause; code sample giả định constructor nhận cause.
- Nếu server Retry-After có giá trị, strategy phải cung cấp delay đó và kiểm tra remaining budget.
- Nếu operation side effect có outcome ambiguous, classifier không được tự coi mọi timeout là safe.

### 14.1. Vì sao inject Sleeper?

Production dùng `Thread.sleep` hoặc scheduler delay; test dùng `RecordingSleeper` ghi duration nhưng **không chờ**:

```java
final class RecordingSleeper implements Sleeper {
    private final List<Duration> delays = new ArrayList<>();

    @Override
    public void sleep(Duration duration) {
        delays.add(duration);
    }

    List<Duration> delays() {
        return List.copyOf(delays);
    }
}
```

Nếu thời gian attempt được giả lập bằng `NanoTicker`, fake operation có thể advance ticker. Như vậy test kiểm tra tổng budget/backoff deterministic, không kéo dài CI. Test này **không chứng minh** thread scheduler/HTTP socket timeout thật; bổ sung integration tests ở các boundary đó.

### 14.2. Deadline phải kiểm tra sau khi backoff kết thúc

Trong loop mẫu, remaining được đọc lại ở đầu attempt kế tiếp; nếu sleeper oversleeps, attempt sẽ không chạy nếu deadline đã qua. Nếu sleeper được thay bằng scheduled future, phải kiểm tra remaining **sau khi future hoàn thành** tương tự.

## 15. Exponential backoff + jitter trong thực tế

Một policy full-jitter có thể tính:

```java
Duration fullJitter(
        Duration base,
        Duration cap,
        int retryNumber,
        RandomGenerator random) {
    long multiplier = 1L << Math.min(retryNumber - 1, 30);
    Duration ceiling = base.multipliedBy(multiplier);
    ceiling = ceiling.compareTo(cap) > 0 ? cap : ceiling;

    long maxMillis = Math.max(0, ceiling.toMillis());
    long chosenMillis = random.nextLong(maxMillis + 1);
    return Duration.ofMillis(chosenMillis);
}
```

Đây là ví dụ đơn giản với độ phân giải milliseconds; production có thể dùng nanoseconds/Duration arithmetic an toàn, tránh `maxMillis + 1` overflow ở giá trị cực lớn, và test random source được inject. Jitter không được làm delay âm hoặc vượt cap.

### 15.1. Jitter khi có Retry-After

Nếu provider đưa ra **thời điểm sớm nhất** được retry, không chọn full jitter từ 0 vì có thể thử sớm hơn chỉ dẫn. Một cách là `chosenDelay = max(serverMinimum, localBackoff) + boundedJitter`, rồi so với remaining deadline. Cách kết hợp chính xác tùy contract; jitter có thể cộng sau mốc server minimum để clients không đồng bộ, nhưng không được retry trước minimum.

### 15.2. Cap jitter và Retry-After riêng

Nếu server yêu cầu retry sau 10 phút nhưng synchronous API deadline chỉ 2 giây, **không cap xuống 500 ms rồi gọi sớm**. Trả trạng thái retryable hoặc enqueue durable retry có SLA dài hơn. Giới hạn local backoff và tôn trọng server minimum là hai chính sách khác nhau.

## 16. Retry budget và ngăn retry amplification

Một request có thể retry ở nhiều tầng:

```text
API Gateway:       3 attempts
Order Service:     3 attempts
Payment Adapter:   3 attempts
HTTP Client:       2 attempts (transparent retry)
```

Worst case số lần gọi provider có thể lên đến:

\[
3 \times 3 \times 3 \times 2 = 54
\]

Không phải mọi client retry đều tạo request mới (transparent transport retries có semantics riêng), nhưng phép nhân minh họa **amplification** khi mỗi layer lặp độc lập.

### 16.1. Chỉ một tầng sở hữu retry khi có thể

Thiết kế dễ hiểu hơn khi một adapter sở hữu retry policy cho một dependency; tầng trên truyền deadline/operation ID, không bọc thêm loop tương đương; retry nội bộ HTTP driver được biết và tính vào budget; messaging redelivery có policy riêng. Có thể có nhiều tầng retry vì business requirement, nhưng cần tính **tổng số attempts worst-case** và tổng thời gian xuyên tầng.

### 16.2. Retry budget theo tỷ lệ traffic

```text
Initial requests: 1000 per minute
Retry budget:     100 extra attempts per minute
When exhausted:   fail fast / queue / circuit open
```

Retry budget có thể dùng token bucket, ratio theo successful requests hoặc quota theo dependency. Mục đích là tránh retry load vượt quá năng lực phục hồi. Policy phải rõ token được cấp/tiêu thụ/reset thế nào; test concurrency trên budget store nếu dùng distributed state.

### 16.3. Retry không phải backpressure

Khi executor queue đầy, tạo thêm retries và sleeps giữ thread sẽ làm tăng resource pressure. Backpressure giới hạn công việc đầu vào; bulkhead giới hạn concurrency; rate limiter giới hạn tốc độ; retry xử lý lỗi transient. Chúng bổ trợ nhau, không thay thế.

### 16.4. Retry storm có thể tạo vòng phản hồi

```mermaid
flowchart TD
    A["Dependency latency tăng"] --> B["Requests timeout"]
    B --> C["Clients retry"]
    C --> D["Traffic tới dependency tăng"]
    D --> E["Latency/error tăng thêm"]
    E --> B
```

Để phá vòng lặp: deadline hữu hạn, jitter, max attempts, retry budget, circuit breaker, load shedding và observability theo dependency. Không chỉ tăng số attempts khi provider đang quá tải.

## 17. Circuit breaker, bulkhead và rate limiter không phải retry

Các cơ chế resilience giải quyết các vấn đề khác nhau:

| Cơ chế | Câu hỏi | Hành vi |
| --- | --- | --- |
| Retry | Lỗi này có thể hết nếu thử lại? | Gọi lại có giới hạn |
| Circuit breaker | Dependency đang lỗi nhiều đến mức nên ngừng gọi? | Open circuit và fail fast |
| Bulkhead | Bao nhiêu operations được phép đồng thời? | Giới hạn concurrency/queue |
| Rate limiter | Bao nhiêu calls trong một khoảng thời gian? | Throttle/reject |
| Timeout/deadline | Caller chờ tối đa bao lâu? | Dừng chờ/attempt mới |
| Fallback | Khi không thể gọi dependency thì trả/ghi gì? | Cache, pending, degraded result hoặc lỗi |

### 17.1. Circuit breaker tránh retry khi dependency đang down

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure threshold reached
    OPEN --> HALF_OPEN: wait duration elapsed
    HALF_OPEN --> CLOSED: permitted probes succeed
    HALF_OPEN --> OPEN: probe fails
```

Retry có thể xử lý một lỗi đơn lẻ; circuit breaker giúp **không tiếp tục gửi traffic** khi dependency liên tục thất bại. Nếu breaker đang OPEN, retry policy không nên loop gọi lại một exception `CallNotPermittedException` như thể provider vừa trả 503.

### 17.2. Test circuit breaker riêng với retry

Test có thể:

1. Cho dependency trả lỗi đủ ngưỡng để breaker OPEN.
2. Gọi tiếp operation và assert fail fast, **không có thêm HTTP request**.
3. Advance controlled clock/wait duration theo cơ chế breaker hỗ trợ.
4. Cho một probe HALF_OPEN thành công, assert breaker CLOSED.

Nếu breaker sử dụng clock/scheduler nội bộ không inject được, test focused có thể chờ thời gian ngắn; tránh biến full integration suite thành nhiều phút. Dùng test API/metrics chính thức của library thay vì reflection vào state.

### 17.3. Bulkhead giữ retry không chiếm hết thread/connection

Nếu mỗi retry ngủ trên một thread request, nhiều failures có thể giữ hết thread pool. Bulkhead semaphore hoặc thread-pool isolation giới hạn số operations đang thực hiện. Test concurrency: lấp đầy permits, request tiếp theo phải reject/queue theo policy, retry không được vượt concurrency limit.

### 17.4. Fallback không che lỗi

Một fallback trả `PaymentStatus.PENDING` có thể đúng nếu operation đã được enqueue durable; trả `PAID` khi chưa có provider confirmation là sai. Test cần assert fallback state và durable work item, không chỉ assert API không ném exception.

## 18. Spring Retry: maxAttempts, backoff và AOP boundary

Với Spring Retry, một service method có thể được retry qua proxy:

```java
@Service
class PaymentGateway {
    private final PaymentClient client;

    PaymentGateway(PaymentClient client) {
        this.client = client;
    }

    @Retryable(
        retryFor = TransientPaymentException.class,
        maxAttempts = 3,
        backoff = @Backoff(
            delay = 100,
            multiplier = 2.0,
            maxDelay = 500
        )
    )
    public PaymentResult charge(PaymentCommand command) {
        return client.charge(command);
    }

    @Recover
    public PaymentResult recover(
            TransientPaymentException error,
            PaymentCommand command) {
        throw new PaymentTemporarilyUnavailableException(
            "Payment provider unavailable", error
        );
    }
}
```

Đây là ví dụ dùng Spring Retry với annotation API tương thích phiên bản. `maxAttempts=3` bao gồm lần gọi đầu theo Spring Retry semantics. Cần bật retry infrastructure phù hợp (ví dụ `@EnableRetry`) và khai báo dependency; annotation không tự hoạt động chỉ vì import class.

### 18.1. Self-invocation không đi qua proxy

```java
public void startPayment(PaymentCommand command) {
    this.charge(command); // Có thể bypass @Retryable proxy advice
}
```

Khi cùng bean gọi method qua `this`, Spring proxy-based AOP thường không intercept self-invocation. Đưa retryable method sang bean khác hoặc gọi qua proxy được inject theo design rõ; test cần gọi **đúng public entry point production dùng**.

### 18.2. @Recover không được hiểu là retry thành công

`@Recover` là recovery path sau khi retry exhausted theo configuration; nó có thể trả fallback, enqueue async work hoặc ném domain exception. Ghi rõ result semantics. Nếu fallback trả `PENDING`, DB/job ledger phải có trạng thái để tiếp tục; không biến lỗi thành success giả.

### 18.3. Spring Retry không tự cấp end-to-end deadline

`maxAttempts` và `@Backoff` đặt số lần/thời gian chờ retry; per-attempt client timeout và total operation deadline vẫn phải cấu hình riêng. Không mặc định một annotation `@Retryable` sẽ hủy HTTP call hoặc enforce caller deadline.

## 19. Resilience4j Retry: cấu hình có thể quan sát

Ví dụ YAML:

```yaml
resilience4j:
  retry:
    instances:
      paymentProvider:
        maxAttempts: 3
        waitDuration: 100ms
        enableExponentialBackoff: true
        exponentialBackoffMultiplier: 2
        enableRandomizedWait: true
        randomizedWaitFactor: 0.5
        retryExceptions:
          - com.example.payment.TransientPaymentException
        ignoreExceptions:
          - com.example.payment.InvalidPaymentCommandException
```

Tên property/behavior phụ thuộc Resilience4j Spring Boot starter và version; xác minh schema/config binding của dependency dự án. `maxAttempts` tính cả initial call. Retry config không thay HTTP request timeout/total deadline; tích hợp thêm deadline-aware wrapper hoặc TimeLimiter phù hợp với kiểu invocation.

### 19.1. Builder API minh họa

```java
RetryConfig config = RetryConfig.custom()
    .maxAttempts(3)
    .waitDuration(Duration.ofMillis(100))
    .retryOnException(
        error -> error instanceof TransientPaymentException
    )
    .ignoreExceptions(
        InvalidPaymentCommandException.class
    )
    .build();

Retry retry = Retry.of("paymentProvider", config);
```

Builder ở đây dùng fixed wait duration để minh họa classification và max attempts. Nếu cần exponential backoff/jitter, cấu hình interval function tương ứng trong version đang dùng. Đừng khai báo cả `retryOnException` và các exception lists theo cách conflict với API/version; test effective policy.

### 19.2. Đếm attempts bằng event listener

Resilience4j cung cấp retry event publisher cho success, error, retry và ignored events. Có thể dùng listener/test probe để quan sát attempt count và outcome. Event listener là **observability evidence**; vẫn assert actual HTTP request count/DB state để kiểm tra adapter thật.

### 19.3. Thứ tự decorators ảnh hưởng kết quả

Khi kết hợp Retry, CircuitBreaker, RateLimiter, Bulkhead và TimeLimiter, decorator order quyết định:

- Circuit breaker đo **mỗi attempt** hay **logical operation**.
- Rate limiter lấy permit cho mỗi attempt hay một lần mỗi operation.
- Bulkhead permit giữ trong thời gian backoff hay chỉ khi call thực hiện.
- TimeLimiter timeout một attempt hay toàn operation.

Không có một order đúng cho mọi hệ thống. Định nghĩa metric/failure semantics rồi test decorator composition, tránh retry một `CallNotPermittedException` hoặc giữ bulkhead permit trong lúc ngủ backoff nếu không cần.

## 20. HTTP client retry: status, request body và idempotency

Retry GET thường ít rủi ro side effect hơn POST, nhưng vẫn phải xem semantics/cache/auth. POST charge/reserve/upload cần idempotency hoặc operation query. PUT/DELETE cũng không tự an toàn nếu implementation provider không idempotent theo contract.

### 20.1. Retry theo method không đủ

| Operation | Thông thường | Cần xem |
| --- | --- | --- |
| GET order status | Retry transient | Read consistency, deadline |
| PUT resource với version | Có thể retry | ETag/If-Match, version conflict |
| DELETE attachment | Có thể idempotent | Object versioning/delete marker, authorization |
| POST payment charge | Rủi ro duplicate | Idempotency key, provider result lookup |
| POST create attachment | Có thể duplicate | Upload operation ID, stable object key |
| POST send email | Rủi ro duplicate | Provider idempotency hoặc outbox delivery ledger |

### 20.2. HTTP client test cần đếm request thực

Với WireMock hoặc một HTTP test server, thiết lập:

```text
Request 1 -> 503
Request 2 -> 503
Request 3 -> 201
```

Assert:

- Chính xác 3 requests theo maxAttempts=3.
- Cả ba mang cùng logical idempotency key.
- Request body đúng ở từng attempt.
- Delay giữa requests nằm trong policy bounds (dùng fake sleeper ở unit test; integration có thể dùng event timestamps với tolerance).
- Tổng thời gian nằm trong deadline contract.
- Kết quả cuối và DB metadata được commit một lần.

### 20.3. Connection reset và response timeout

Stub HTTP trả 503 là **application-level response**, không kiểm tra TCP reset hoặc timeout. Để test transport failures, dùng Toxiproxy hoặc server test có thể accept request rồi delay/close socket. Cần phân biệt request chưa tới provider với response mất sau provider commit.

### 20.4. Retry-After integration

Cho WireMock trả 429 với `Retry-After: 1`, quan sát attempt tiếp theo không xảy ra trước server minimum nếu policy yêu cầu. Với test nhanh, parse/decision logic kiểm tra bằng fixed clock và fake sleeper; một transport integration test có thể dùng delay nhỏ và tolerance. Không assert millisecond chính xác trên CI.

## 21. Database retry: transaction lỗi phải được tạo mới

PostgreSQL có thể trả các lỗi transient như deadlock victim (`40P01`) hoặc serialization failure (`40001`) tùy isolation/operation. Khi transaction đã bị abort, không tiếp tục dùng transaction đó để retry SQL statements.

### 21.1. Retry ngoài transaction boundary

Mẫu cấu trúc:

```java
@Service
class PaymentRecordFacade {
    private final PaymentRecordTransaction transaction;
    private final RetryExecutor retry;

    PaymentRecordFacade(
            PaymentRecordTransaction transaction,
            RetryExecutor retry) {
        this.transaction = transaction;
        this.retry = retry;
    }

    public PaymentRecord record(PaymentResult result) {
        return retry.execute(
            () -> transaction.recordInNewTransaction(result)
        );
    }
}

@Service
class PaymentRecordTransaction {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public PaymentRecord recordInNewTransaction(
            PaymentResult result) {
        // Read/update/insert trong transaction mới.
        return savePayment(result);
    }
}
```

Đây là skeleton minh họa. Retry facade và transactional bean tách riêng để call qua Spring proxy; mỗi attempt có transaction riêng. `REQUIRES_NEW` phù hợp khi contract muốn transaction độc lập, nhưng có thể không đúng nếu caller cần atomicity rộng hơn; chọn propagation theo use case. Không tự retry mọi `DataAccessException`.

### 21.2. Phân loại SQLSTATE

Ví dụ cần xem theo PostgreSQL SQLSTATE:

| SQLSTATE | Ý nghĩa phổ biến | Retry? |
| --- | --- | --- |
| `40001` | Serialization failure | Thường retry toàn transaction |
| `40P01` | Deadlock detected | Có thể retry transaction mới |
| `55P03` | Lock not available | Theo policy contention/timeout |
| `23505` | Unique violation | Thường business conflict/duplicate, không retry mù |
| `23503` | Foreign key violation | Thường data/order issue |
| `08006` | Connection failure | Outcome transaction có thể chưa rõ |
| `57014` | Query canceled | Có thể do statement timeout/cancel, không retry mù |

Driver/framework có thể wrap exception; classifier nên kiểm tra root cause/SQLSTATE đáng tin cậy. Với connection loss trong lúc COMMIT, client có thể không biết transaction đã commit chưa; query theo operation ID/idempotency key để reconcile.

### 21.3. Test deadlock/serialization thật với Testcontainers

Dùng PostgreSQL Testcontainer, hai connections/transactions khóa rows theo thứ tự đối nghịch để tạo deadlock có kiểm soát. Một transaction có thể bị chọn làm victim; test xác minh facade retry **toàn transaction mới** và kết quả cuối không duplicate. Không dựa vào timing ngẫu nhiên để hy vọng deadlock xảy ra; dùng barriers/locks và bounded timeout.

### 21.4. Không retry trong khi giữ lock của transaction cũ

Nếu code bắt exception rồi sleep trong transaction còn mở, locks/connections vẫn có thể bị giữ, làm tăng contention. Transaction thất bại phải rollback/close trước khi backoff và bắt đầu attempt mới. Test có thể kiểm tra connection pool usage/lock release trong fault scenario.
### 21.5. Idempotent database writes không thay transaction semantics

Một `INSERT ... ON CONFLICT DO NOTHING` giúp tránh duplicate row theo unique key, nhưng không tự bảo đảm mọi side effects khác trong method cũng idempotent. Test phải assert rows, versions, outbox và counters; nếu transaction đã commit nhưng client mất acknowledgement, lần retry cần tìm được logical result đã ghi.

## 22. Messaging retry: delivery attempts và total completion khác HTTP retry

Với Kafka/RabbitMQ, một message có thể được giao lại sau consumer crash hoặc acknowledgement/offset commit failure. Số delivery không nhất thiết bằng số business effects. Retry policy của broker/consumer phải có:

- Retry count hoặc delivery limit.
- Delay/backoff (retry topic/queue hoặc broker mechanism).
- Deadline/TTL/message expiry nếu nghiệp vụ có hạn.
- Dead Letter Topic/Queue sau khi exhausted.
- Stable message ID và idempotent handler.
- Cơ chế quan sát attempt, redelivery và terminal state.

### 22.1. Kafka consumer retry

Một consumer có thể xử lý record, DB commit xong nhưng offset chưa commit; record redeliver sau restart. Đó là **at-least-once** behavior có thể xảy ra. Không gọi mỗi redelivery là retry do application chủ động; nó có thể là broker delivery lại. Inbox/unique key giúp dedupe business effect.

Spring Kafka error handler có thể cấu hình retry/backoff và recoverer gửi DLT. Test phải kiểm tra:

1. Tổng handler attempts theo policy.
2. Offset chỉ tiến theo acknowledgement/recovery semantics.
3. Event được chuyển DLT sau số retries hữu hạn.
4. Event hợp lệ sau poison record tiếp tục được xử lý theo partition policy.
5. Consumer restart không reset retry count ngoài chủ ý (state có thể nằm ở header/retry topic hoặc broker delivery).

### 22.2. RabbitMQ redelivery và retry queues

RabbitMQ có thể requeue unacked delivery khi channel/connection đóng. Một retry topology dùng TTL + dead-letter exchange có thể tạo delayed retries; cần giới hạn số lần redelivery qua headers/metadata. `basicNack(requeue=true)` ngay lập tức có thể tạo hot loop không có backoff.

Test xác minh delivery count, message ID, queue/ DLQ state và business ledger; delivery tag là channel-scoped, không phải retry identity.

### 22.3. Message TTL và deadline

Message `expiresAt`/TTL có thể khiến retry hết hạn trước khi chạy. Phân biệt:

- **Processing deadline:** consumer không nên bắt đầu xử lý sau mốc business deadline.
- **Message TTL:** broker có thể loại message khỏi queue sau thời gian.
- **Retry delay:** message chờ ở retry topic/queue.
- **Retention:** broker giữ message để replay/inspection.

Không đặt TTL bằng toàn bộ retry budget rồi thêm delay từng retry mà quên tổng thời gian queue. Test cần advance/observe broker time behavior theo môi trường; không giả định fake JVM clock làm broker TTL tiến.

### 22.4. Total completion time trong async workflow

Nếu API trả `202 Accepted` sau khi enqueue, caller deadline có thể chỉ bao gồm acceptance. Workflow có thể có SLA 5 phút; retry worker có budget riêng và trạng thái `PENDING/RETRYING/COMPLETED/FAILED`. Đừng giữ HTTP request mở 5 phút chỉ vì background operation cần retry dài.

### 22.5. Retry count trong header có thể bị mất hoặc thay đổi

Khi chuyển message qua retry topic/DLT, xác định header nào mang original message ID, delivery attempt và original timestamp. Nếu broker/adapter không bảo toàn header, dùng durable retry ledger. Test round-trip headers và dedupe key, không chỉ assert body.

## 23. Deadline cho asynchronous job và scheduled retry

Một operation async cần **deadline bền vững** nếu process có thể restart. Không lưu raw `System.nanoTime()` hoặc local monotonic timestamp vào database/message; chúng chỉ có ý nghĩa trong process hiện tại.

### 23.1. Lưu absolute business deadline

Ví dụ payload:

```json
{
  "operationId": "pay-op-82",
  "createdAt": "2026-12-12T10:00:00Z",
  "deadlineAt": "2026-12-12T10:02:00Z",
  "attempt": 2,
  "idempotencyKey": "pay-op-82"
}
```

Khi worker nhận message, dùng wall clock/clock policy để tính remaining duration, sau đó dùng monotonic ticker cho **local execution budget**. Nếu đã hết `deadlineAt`, không thực hiện remote write; chuyển operation sang EXPIRED/FAILED/RECONCILIATION theo domain.

### 23.2. Đừng reset full budget mỗi lần redelivery

Nếu mỗi consumer delivery bắt đầu lại total budget 2 phút, một message có thể retry nhiều giờ. Giữ absolute deadline hoặc durable elapsed/attempt state theo contract. Có thể cấp **per-attempt timeout** mới trong phần remaining, nhưng không tạo deadline mới tùy tiện.

### 23.3. Scheduled retry không phải infinite polling

Một retry table có thể chứa `next_attempt_at`, `attempt_count`, `deadline_at`, `last_error_code`, `status`. Worker quét due records với batch/lock. Test:

- Không lấy record trước `next_attempt_at`.
- Lấy record đúng boundary theo inclusive/exclusive policy.
- Không bắt đầu nếu `deadline_at` đã qua.
- Khi attempts exhausted, terminal state/DLT đúng.
- Concurrent workers không claim cùng operation trái policy.
- Retry schedule giữ nguyên operation/idempotency key.

### 23.4. Durable backoff khác thread sleep

Với retry kéo dài phút/giờ, không giữ thread `sleep`. Ghi `next_attempt_at` hoặc publish delayed message; worker xử lý sau. Test logic tính due time bằng injected `Clock`, còn scheduler/DB poller integration test dùng controlled trigger để kích hoạt ngay.

## 24. Timeout và retry trong HTTP ingress: propagate deadline xuyên service

Ví dụ gateway → Order → Payment → Fraud:

```mermaid
flowchart LR
    G["Gateway deadline 2.0s"] --> O["Order: remaining 1.8s"]
    O --> P["Payment: remaining 1.2s"]
    P --> F["Fraud: remaining 0.5s"]
```

Các con số chỉ minh họa việc ngân sách giảm sau mỗi tầng. Nếu Payment bắt đầu budget mới 2 giây và Fraud cũng vậy, request có thể vượt SLO end-to-end.

### 24.1. Deadline propagation contract

Tổ chức có thể dùng:

- Request context nội bộ mang absolute deadline.
- gRPC deadline metadata.
- HTTP header nội bộ có quy ước thống nhất về deadline/remaining timeout.
- Framework context/observability baggage có validation.

Không dùng header tùy tiện mà không xác định trust boundary: client ngoài có thể gửi deadline quá lớn/âm. Gateway nên áp **maximum allowed budget**, clamp/validate và propagate giá trị đã chuẩn hóa.

### 24.2. Remaining budget phải trừ overhead

Trước khi gọi Payment:

```java
Duration remaining = deadline.remaining();
Duration paymentTimeout = min(
    configuredPaymentTimeout,
    remaining.minus(commitAndResponseReserve)
);
```

Đây là pseudocode; kiểm tra remaining dương trước khi trừ để không tạo negative timeout. Dành reserve hợp lý cho serialize/DB commit/response. Không để child operation sử dụng hết budget của parent nếu parent còn phải làm work sau.

### 24.3. Hết deadline ở một tầng

Nếu Fraud hết budget, trả deadline exceeded lên Payment/Order; các tầng trên không nên retry cùng operation với budget mới. Cancellation phải propagate nếu có thể. Side effects đã commit trước timeout vẫn cần reconcile bằng operation IDs.

### 24.4. Kiểm thử multi-hop

Dùng ba service test instances hoặc test HTTP servers với delay có kiểm soát. Gửi deadline 1 giây, cho tầng đầu tiêu thụ 300 ms, tầng thứ hai 400 ms; assert tầng cuối chỉ được cấp phần remaining (trừ reserve) và tổng request kết thúc theo contract. Với fake clocks trong mỗi JVM, cần đồng bộ test timeline hoặc sử dụng deadline protocol theo remaining durations; không so sánh raw nanoTime giữa processes.

## 25. Timeout của database và transaction

Database có nhiều loại timeout:

| Setting | Phạm vi | Retry implication |
| --- | --- | --- |
| Connection acquisition timeout | Chờ pool cấp connection | Không phải query timeout |
| `statement_timeout` (PostgreSQL) | Thời gian query statement | Transaction có thể bị abort |
| `lock_timeout` | Chờ lock | Có thể retry transaction mới nếu lỗi phù hợp |
| `idle_in_transaction_session_timeout` | Transaction idle quá lâu | Không giữ transaction trong backoff |
| Transaction/application deadline | Tổng use case | Cần áp cho mọi statement/commit |

### 25.1. Query timeout không tự dừng mọi transaction

Nếu một statement timeout, PostgreSQL transaction có thể ở trạng thái failed cho đến rollback. Retry statement trong cùng transaction sẽ không phục hồi. Dùng transaction mới và kiểm tra rollback đã hoàn tất.

### 25.2. Commit timeout có outcome ambiguous

Client gửi COMMIT nhưng connection mất trước khi nhận response. Server có thể đã commit hoặc rollback. Không retry toàn bộ business action với ID mới. Query theo unique operation key/ledger trên connection mới để xác định kết quả; nếu chưa xác định, dùng reconciliation strategy.

### 25.3. Test với PostgreSQL Testcontainer

Có thể đặt `statement_timeout`/`lock_timeout` ngắn trong session test, dùng transaction A giữ row lock, transaction B cố update, assert đúng SQLSTATE và rollback. Sau đó facade retry transaction mới theo policy. Dùng deadline/bounded waits, đảm bảo cleanup release locks trong `finally`.

## 26. Timeout và retry cho HTTP streaming/upload

Upload/download stream dài không thể áp một timeout response đơn giản rồi cho rằng operation chưa làm gì. Phân biệt:

- Connect timeout trước upload.
- Write timeout trong lúc gửi request body (client-dependent).
- Server idle/read timeout.
- Overall transfer deadline.
- Storage provider multipart upload timeout.
- Completion/commit acknowledgement timeout.

### 26.1. Upload retry phải có resumability/idempotency

Nếu upload 500 MB bị timeout ở 490 MB, gửi lại từ đầu có thể tốn bandwidth; retry cùng request có thể tạo duplicate object. Thiết kế có thể dùng multipart upload session ID, part numbers/checksums, completion token và cleanup abandoned uploads. Test interrupted upload ở từng part, retry đúng part, complete một lần và không public object partial.

### 26.2. Không retry POST stream nếu body không replayable

Một `InputStream` có thể chỉ đọc một lần. Retry wrapper gọi lại cùng stream đã EOF sẽ gửi body rỗng hoặc truncated. Cần nguồn replayable (file/byte source có giới hạn), reopen stream mỗi attempt, hoặc resumable protocol. Với file lớn, không buffer toàn bộ vào heap chỉ để retry.

### 26.3. Test upload timeout với storage state

Dùng HTTP test server/Toxiproxy để delay/close response sau khi server đã lưu object. Sau timeout, query storage/metadata bằng independent client; assert operation key ổn định và recovery không tạo duplicate object. Mock exception đơn thuần không chứng minh remote commit đã xảy ra.

## 27. Timeout và retry cho messaging producer/consumer

Kafka producer `delivery.timeout.ms`, `request.timeout.ms`, `max.block.ms` và retry config kiểm soát các phần khác nhau của send path. Future `get(timeout)` chỉ giới hạn thời gian **caller chờ future**; nó không tự hủy record đã append hoặc rollback broker write.

RabbitMQ publisher confirms và consumer acknowledgements cũng là các boundaries khác nhau. Publisher confirm bị mất sau broker accept có thể khiến producer publish lại; consumer ack bị mất sau DB commit có thể khiến broker redeliver.

### 27.1. Producer retries và application retries

Kafka producer có retry protocol nội bộ; `enable.idempotence` giúp dedupe producer retries trong scope/protocol hỗ trợ. Nếu application gọi `send()` lại bằng một logical event mới, đó là một lần publish khác. Stable event ID/outbox state vẫn quan trọng.

### 27.2. Consumer retry count và total delivery budget

Một consumer có thể retry inline 3 lần, sau đó DLT; broker redelivery sau restart có thể tạo thêm attempts nếu retry count không durable. Định nghĩa max delivery/attempt trên **logical message**, không chỉ trên một JVM invocation. Lưu attempt metadata trong headers/retry topic/DB ledger nếu cần qua restart.

### 27.3. Không giữ partition/consumer thread ngủ quá lâu

Retry delay dài trong listener thread có thể làm chậm poll, ảnh hưởng `max.poll.interval.ms`, group rebalance và throughput. Retry topic/delayed queue hoặc pause/resume có kiểm soát thường phù hợp hơn. Test rebalance và duplicate delivery khi worker bị chậm.

### 27.4. DLT sau exhausted không phải success

Nếu message chuyển DLT, workflow có thể là `FAILED` hoặc `NEEDS_REVIEW`, không phải business COMPLETED. Test đếm attempts, xác minh DLT record và trạng thái durable; sau đó test manual replay có operation key ổn định.

## 28. Kiểm thử retry deterministic với JUnit 5

Một retry test nên kiểm tra **số lần gọi**, **lỗi được phân loại**, **delay được tính**, **deadline có dừng đúng lúc** và **side effect cuối**. Không cần đợi backoff thật cho mọi trường hợp.

### 28.1. Test maxAttempts và số retries

```java
@Test
void retriesTransientFailureUpToThreeTotalAttempts()
        throws Exception {
    AtomicInteger calls = new AtomicInteger();
    RecordingSleeper sleeper = new RecordingSleeper();
    FakeTicker ticker = new FakeTicker();

    Attempt<String> operation = timeout -> {
        int call = calls.incrementAndGet();
        if (call < 3) {
            throw new TransientPaymentException("temporary");
        }
        return "charged";
    };

    String result = retryExecutor(sleeper, ticker)
        .execute(operation);

    assertThat(result).isEqualTo("charged");
    assertThat(calls).hasValue(3);
    assertThat(sleeper.delays())
        .containsExactly(
            Duration.ofMillis(100),
            Duration.ofMillis(200)
        );
}
```

`FakeTicker`, `retryExecutor`, `TransientPaymentException` là test helpers phải hiện thực theo sample trước. Test xác minh 3 **total attempts**, tức 2 retries. Vì `RecordingSleeper` không chờ, cần advance fake ticker nếu test muốn đo elapsed time.

### 28.2. Permanent error chỉ gọi một lần

```java
@Test
void doesNotRetryInvalidPaymentCommand() {
    AtomicInteger calls = new AtomicInteger();

    assertThatThrownBy(() ->
        retryExecutor().execute(timeout -> {
            calls.incrementAndGet();
            throw new InvalidPaymentCommandException();
        })
    ).isInstanceOf(InvalidPaymentCommandException.class);

    assertThat(calls).hasValue(1);
}
```

Test này xác minh classifier **ignore** permanent error. Nếu classifier sai và retry mọi exception, số calls sẽ lớn hơn 1.

### 28.3. Deadline dừng trước khi hết attempts

Một fake operation có thể advance ticker 450 ms mỗi attempt trong budget 1 giây:

```java
@Test
void doesNotStartAttemptWhenRemainingBudgetIsTooSmall() {
    FakeTicker ticker = new FakeTicker();
    AtomicInteger calls = new AtomicInteger();

    assertThatThrownBy(() ->
        retryExecutor(ticker).execute(timeout -> {
            calls.incrementAndGet();
            ticker.advance(Duration.ofMillis(450));
            throw new TransientPaymentException();
        })
    ).isInstanceOf(RetryDeadlineExceededException.class);

    assertThat(calls.get()).isEqualTo(2);
}
```

Kết quả 2 attempts chỉ đúng nếu policy cụ thể đặt minimum attempt budget/backoff như fixture của test. Khi viết test thật, tính lại timeline để assert **đúng policy**, không hardcode 2 chỉ vì sample.

### 28.4. Test jitter bằng range, không bằng một số ngẫu nhiên cố định

Với full jitter cap 400 ms:

```java
for (int i = 0; i < 100; i++) {
    Duration delay = strategy.nextDelay(3);
    assertThat(delay).isBetween(
        Duration.ZERO,
        Duration.ofMillis(400)
    );
}
```

Nếu strategy inject seeded random, có thể assert sequence deterministic cho test implementation. Không dùng statistical assertion nhạy cảm với seed/runtime để quyết định CI pass; kiểm tra invariants/range và test logic riêng.

### 28.5. Test Retry-After parsing

Dùng fixed `Clock` cho HTTP-date:

- Delta-seconds hợp lệ `Retry-After: 2` → duration 2 giây.
- HTTP-date tương lai → duration còn lại.
- Date đã qua → policy xử lý zero/invalid theo contract.
- Negative, overflow, whitespace/format sai → bounded fallback.
- Server minimum vượt remaining deadline → không thử sớm hơn header.

Assert parsed duration và decision; không cần ngủ 2 giây.

## 29. Kiểm thử thời gian và deadline mà không dùng Thread.sleep

Một test harness có thể tách:

| Thành phần | Production | Test |
| --- | --- | --- |
| Ticker | `System.nanoTime()` | Fake monotonic ticker |
| Sleeper | `Thread.sleep`/scheduled delay | Recording/advancing sleeper |
| Random | Random theo policy | Seeded random |
| Wall clock | `Clock.systemUTC()` | `Clock.fixed` |
| HTTP client | Real client | WireMock/server/Toxiproxy |
| DB | PostgreSQL | PostgreSQL Testcontainer |

### 29.1. FakeTicker minh họa

```java
final class FakeTicker implements NanoTicker {
    private final AtomicLong nanos = new AtomicLong();

    @Override
    public long read() {
        return nanos.get();
    }

    void advance(Duration duration) {
        nanos.addAndGet(duration.toNanos());
    }
}
```

Trong test deterministic, fake operation và fake sleeper có thể cùng advance ticker. Nếu sleeper chỉ ghi duration mà không advance ticker, elapsed budget không tăng trong lúc “sleep”; test deadline sẽ mô phỏng sai. Chọn một nơi duy nhất sở hữu virtual-time advancement để tránh advance hai lần.

### 29.2. Awaitility dùng cho trạng thái async thật

Awaitility polling condition với timeout hữu hạn phù hợp khi task chạy thread/external process thật. Nó không thay thế fake time cho backoff calculation. Không cấu hình `pollDelay` dài chỉ để đồng bộ theo cron; dùng completion signal hoặc durable condition.

### 29.3. Timeout test cũng cần giới hạn

JUnit `@Timeout(5)` bảo vệ suite khỏi treo, nhưng không phải deadline của operation production. Có thể test deadline 1 giây với fake ticker tức thì; sau đó có một test socket/DB nhỏ xác minh timeout client thật. Không dùng timeout test runner thay cho cấu hình retry.

## 30. WireMock: kiểm tra HTTP attempts và Retry-After qua socket

Một integration test với WireMock kiểm tra request thực đi qua HTTP client và retry interceptor:

```java
@SpringBootTest
@AutoConfigureWireMock(port = 0)
class PaymentRetryHttpIT {

    @Autowired PaymentGateway paymentGateway;

    @Test
    void retries503AndSucceedsWithinPolicy() {
        stubFor(post(urlEqualTo("/charges"))
            .inScenario("payment-retry")
            .whenScenarioStateIs(Scenario.STARTED)
            .willReturn(aResponse().withStatus(503))
            .willSetStateTo("second"));

        stubFor(post(urlEqualTo("/charges"))
            .inScenario("payment-retry")
            .whenScenarioStateIs("second")
            .willReturn(aResponse().withStatus(503))
            .willSetStateTo("third"));

        stubFor(post(urlEqualTo("/charges"))
            .inScenario("payment-retry")
            .whenScenarioStateIs("third")
            .willReturn(aResponse()
                .withStatus(201)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"providerChargeId":"ch_test_1",
                     "status":"ACCEPTED"}
                    """)));

        PaymentResult result = paymentGateway.charge(
            testCommandWithIdempotencyKey("pay-op-82")
        );

        assertThat(result.status()).isEqualTo("ACCEPTED");
        verify(3, postRequestedFor(urlEqualTo("/charges"))
            .withHeader(
                "Idempotency-Key",
                equalTo("pay-op-82")
            ));
    }
}
```

Đây là skeleton WireMock Spring Boot integration; cần dependency/starter version tương thích, cấu hình base URL động và DTO thực của app. WireMock scenario thứ tự responses; nếu code retry bất đồng bộ, test cần completion await theo API thực. Test xác minh HTTP requests tới stub, **không chứng minh provider charge thật**.

### 30.1. Test không retry 400

Stub 400 validation response, gọi gateway, assert exception/domain mapping và verify đúng một request. Nếu code retry 400, test sẽ phát hiện request amplification.

### 30.2. Test 429 Retry-After

Stub 429 với `Retry-After`, sau đó 201. Trong test policy logic, fake sleeper ghi server minimum. Trong HTTP integration, dùng delay nhỏ theo milliseconds/seconds có tolerance và request timestamps; không assert exact wall-clock delay đến từng millisecond.

### 30.3. Test timeout sau provider side effect

WireMock có thể delay response sau khi request được nhận, nhưng nếu cần chứng minh **provider đã commit charge trước khi response mất**, hãy dùng một stateful test provider/HTTP test server ghi ledger rồi close/delay response. Sau retry, assert ledger một charge theo idempotency key và có thể nhận lại result đã lưu.

## 31. PostgreSQL Testcontainers: transaction retry và unknown commit outcome

Dùng PostgreSQL thật khi test cần SQLSTATE, lock behavior, transaction rollback, unique constraints và commit visibility.

### 31.1. Integration test deadlock/serialization

Thiết lập:

1. Dựng PostgreSQL Testcontainer, apply migrations.
2. Seed hai rows A/B.
3. Transaction 1 lock A rồi chờ barrier.
4. Transaction 2 lock B rồi chờ barrier.
5. Release cả hai để mỗi transaction update row còn lại, tạo deadlock theo thứ tự đối nghịch.
6. PostgreSQL chọn một victim; bắt SQLSTATE tương ứng.
7. Facade retry transaction mới; assert invariant cuối và số committed effects.

Dùng bounded waits, không để hai threads chờ nhau vô hạn; `finally` release barriers và rollback connections.

### 31.2. Connection loss khi commit

Đây là tình huống khó kiểm soát bằng một test đơn giản: connection có thể bị cắt sau khi server nhận COMMIT nhưng trước khi client nhận response. Toxiproxy/network fault và DB logs/ledger có thể giúp, nhưng cần checkpoint đúng phase. Test phải **đọc operation key trên connection mới** để biết commit đã xảy ra hay chưa; không chỉ assert client exception.

### 31.3. Fresh transaction mỗi attempt

Ghi test probe `transactionId` hoặc transaction-bound connection identity nếu cần, rồi xác minh mỗi retry thực hiện trong transaction mới. Dựa vào PostgreSQL committed rows và lock release để kiểm chứng; không giữ transaction mở trong lúc backoff.

## 32. Kafka Testcontainers: retry delivery, offset và deadline

Một integration test consumer có thể publish event E có stable `eventId`/operation key, cho listener lỗi transient lần đầu, quan sát retry policy hoặc retry topic/DLT, restart consumer nếu cần, rồi assert inbox/business state và committed group offset theo contract.

### 32.1. Inline retry khác retry topic

Inline retry giữ partition/consumer thread trong khi backoff; retry topic/delayed retry giải phóng consumer để tiếp tục xử lý partition khác nhưng thay đổi ordering semantics. Test phải chọn đúng thiết kế thực; không dùng một `Thread.sleep` trong listener rồi kết luận retry topic semantics đã được kiểm tra.

### 32.2. Message deadline sau restart

Payload mang `deadlineAt` UTC; sau restart worker tính remaining từ wall clock policy, không dùng monotonic timestamp của process cũ. Test advance fake business clock hoặc tạo fixture `deadlineAt` trong quá khứ, assert không gọi provider và state chuyển terminal/reconciliation đúng.

### 32.3. DLT và max delivery

Cho listener luôn fail, assert số attempts hữu hạn và record đi DLT theo policy. Sau đó assert event hợp lệ tiếp theo vẫn được xử lý. Nếu error handler commit offset khi recover, inspect committed offset; nếu dùng retry topic, inspect original/retry topic và headers. Không tuyên bố “max 3 attempts” nếu broker redelivery sau restart có thể cộng thêm attempts mà test chưa đo.

## 33. Toxiproxy và transport fault: timeout có thể xảy ra sau side effect

```mermaid
sequenceDiagram
    participant O as Order service
    participant X as Toxiproxy
    participant P as Stateful test provider
    O->>X: POST charge with key K
    X->>P: Forward request
    P->>P: Persist one charge for K
    P--xX: Response delayed/lost
    X--xO: Client timeout
    Note over O: Outcome unknown
    O->>X: Retry POST with same key K
    X->>P: Forward same logical operation
    P-->>X: Return existing charge result
    X-->>O: 200/201 result
```

### 33.1. Proxy phải nằm trên data path

Test cần xác minh client thực dùng proxy endpoint, không bypass bằng direct URL. Kiểm tra proxy metrics/connection count và actual configured URL.

### 33.2. Test lost response khác test connect refused

- Connect refused trước request: provider không nhận request theo bằng chứng server.
- Request forwarded, provider commit, response lost: outcome ambiguous.
- Provider trả 503 trước side effect: transient response theo contract.

Không dùng một stub trả 503 để đại diện cả ba.

### 33.3. Fault injection phải có checkpoint

Để chứng minh provider commit trước timeout, test provider phải signal sau ledger commit và trước response; JUnit điều phối proxy cut/delay sau signal. Không dùng `Thread.sleep(300)` để đoán request đã tới provider.

### 33.4. Cleanup proxy

Toxic/connection fault phải được reset trong `finally`; client connections có thể cần close/recreate sau recovery. Proxy thuộc riêng test hoặc test namespace, không cắt shared provider của suites khác.

## 34. Kiểm tra tổng thời gian hoàn thành end-to-end

Một test cần phân biệt:

```text
API ingress                  t =   0 ms
Authentication / validation t =  80 ms
Queue wait                  t = 120 ms
Payment attempt 1           t = 500 ms
Backoff                     t = 100 ms
Payment attempt 2           t = 350 ms
DB commit + response        t = 120 ms
Total                       t = 1270 ms
```

Đây là timeline minh họa. Nếu SLO 1 giây, retry thành công vẫn là **deadline violation**. Không báo “retry succeeded” rồi bỏ qua tổng thời gian caller đã chờ.

### 34.1. Đo elapsed theo monotonic ticker

```java
long started = System.nanoTime();
try {
    return paymentGateway.charge(command);
} finally {
    long elapsedNanos = System.nanoTime() - started;
    metrics.recordOperationDuration(elapsedNanos);
}
```

Đây là cách đo elapsed trong một process. Nếu operation bất đồng bộ hoặc tiếp tục ở worker khác, dùng trace/correlation ID và timestamps UTC ở các service, nhưng clock skew giữa hosts có thể ảnh hưởng phép trừ; không so raw `nanoTime` giữa machines.

### 34.2. Queueing phải nằm trong SLO

Một request có thể chờ 800 ms trong executor rồi chạy retry loop 500 ms. Nếu deadline bắt đầu tại ingress, 500 ms retry budget không phải toàn bộ 1.3 giây. Propagate absolute deadline/remaining budget tới worker và kiểm tra trước khi bắt đầu.

### 34.3. Async acceptance và completion SLA là hai chỉ số

API trả 202 trong 50 ms nhưng background workflow hoàn tất sau 3 phút có thể đúng nếu contract async. Đo riêng:

- Request acceptance latency.
- Queue age.
- Processing duration.
- Retry/backoff duration.
- End-to-end operation completion latency.
- Age của operation chưa hoàn tất/đã quá deadline.

Không dùng HTTP response latency để báo job retry đã hoàn thành.

## 35. Retry budget trong hệ thống nhiều tầng

Giả sử API Gateway, Order, Payment và provider SDK đều có retry. Để tránh amplification:

1. Chọn **một owner** cho retry policy ở mỗi dependency boundary.
2. Tính cả retry ngầm của SDK/driver.
3. Propagate một deadline chung hoặc remaining budget.
4. Không reset max attempts ở mỗi tầng nếu đó là cùng logical operation.
5. Có retry budget toàn service/dependency để giảm tải khi lỗi diện rộng.
6. Dùng circuit breaker/load shedding khi dependency không phục hồi.

### 35.1. Ví dụ ngân sách xuyên tầng

```text
Client deadline:                 2000 ms
Gateway/authentication reserve:   200 ms
Order local work reserve:         150 ms
Payment total budget:            1400 ms
Response/cleanup reserve:         250 ms
```

Payment không được tiêu thụ 2 giây chỉ vì đó là timeout mặc định của HTTP client. Nếu Order còn gọi Fraud sau Payment, phải chia ngân sách tiếp. Những con số phải được hiệu chỉnh từ latency SLO và measurements thực tế.

### 35.2. Retry budget token bucket

Một service có thể cấp 100 retry tokens/phút cho Payment Provider. Mỗi retry tiêu thụ một token; initial calls không tiêu thụ. Khi hết tokens, policy fail fast hoặc chuyển durable queue theo business contract.

Test token bucket cần:

- Token count không âm dưới concurrent callers.
- Refill theo monotonic time.
- Hết token thì không phát HTTP request mới.
- Refill/clock advance hoạt động đúng.
- State scope đúng: per instance hay distributed.

Nếu token bucket nằm trong Redis, dùng Redis Testcontainer hoặc store thật; một in-memory unit test không chứng minh quota chia sẻ giữa replicas.

### 35.3. Budget không được reset khi HTTP client retry ngầm

Nếu adapter gọi SDK có retries nội bộ, outer retry loop không nhìn thấy từng request. Cần expose/disable/configure internal retry hoặc tính worst-case multiplier. Test WireMock request count cuối cùng là cách phát hiện số requests thực.

## 36. Phân loại retry cho Payment Provider: bảng quyết định

| Failure | Attempt lại? | Điều kiện |
| --- | --- | --- |
| DNS temporary failure trước kết nối | Có thể | Còn deadline, classifier transient |
| TCP connect refused | Có thể | Provider chưa nhận request, còn budget |
| TLS certificate invalid | Không | Configuration/security error |
| HTTP 400 invalid card payload | Không | Sửa request |
| HTTP 401 token expired | Flow refresh riêng | Refresh hữu hạn, không retry credential cũ vô hạn |
| HTTP 403 merchant disabled | Không | Operator/config action |
| HTTP 404 endpoint/resource absent | Thường không | Chỉ retry nếu provisioning contract nói eventual |
| HTTP 409 duplicate idempotency key | Query/replay result | Theo provider semantics |
| HTTP 422 declined/invalid business data | Không | Business result, không transient |
| HTTP 429 | Có thể | Tôn trọng Retry-After và provider quota |
| HTTP 500 | Có thể | Provider contract + idempotency |
| HTTP 502/503/504 | Có thể | Còn deadline, stable key |
| Read timeout sau POST | Unknown | Query/retry same idempotency key |
| Caller cancellation | Không | Dừng local work, reconcile side effect nếu cần |
| Connection pool exhausted | Thường fail/backpressure | Tìm resource leak/capacity; retry có thể làm nặng |

### 36.1. Idempotency key cần gắn với payload identity

Provider có thể reject nếu cùng idempotency key nhưng request body khác. Test:

- Same key + same logical payload → same result.
- Same key + changed amount/currency → conflict theo contract.
- Retry cùng order/payment operation giữ key.
- Hai logical payments khác nhau không vô tình dùng cùng key.
- Key có retention/expiry policy; retry sau khi provider quên key cần reconciliation.

### 36.2. Không tạo key mới trong retry callback

Phản mẫu:

```java
retry.executeSupplier(() ->
    paymentClient.charge(
        command.withIdempotencyKey(UUID.randomUUID().toString())
    )
);
```

Mỗi attempt trở thành một logical charge khác. Sinh operation key **trước** retry loop và giữ nguyên cho mọi attempt. Nếu client gửi request mới cho một logical payment mới, key mới là đúng.

## 37. Test integration với Resilience4j và Spring TestContext

Một test context cần dùng **cấu hình retry giống application**, không tạo policy khác trong test rồi tuyên bố production behavior đúng.

### 37.1. Kiểm tra effective configuration

- Load profile integration với retry config rõ ràng.
- Inject Retry instance/registry hoặc gateway bean thực.
- Xác minh max attempts, exception classifier, wait/backoff và event publisher theo version.
- Đảm bảo no auto-retry ở tầng khác ngoài policy đang kiểm.
- Cấu hình per-attempt HTTP timeout và total deadline riêng.

### 37.2. Test annotation proxy

Nếu dùng `@Retryable` hoặc Resilience4j annotation:

1. Lấy bean từ Spring context.
2. Gọi public method qua proxy giống production caller.
3. Không tạo class bằng `new PaymentGateway(...)` nếu muốn test AOP.
4. Không gọi method từ `this` trong cùng bean rồi kỳ vọng proxy intercept.
5. Dùng HTTP stub để đếm requests thực.

### 37.3. Kiểm tra retry events

Có thể subscribe event publisher để thu:

```text
attempt 1 -> error: 503
retry event -> wait: 100 ms
attempt 2 -> error: 503
retry event -> wait: 200 ms
attempt 3 -> success
```

Event payload/API tùy library version; đừng phụ thuộc text message log để đếm attempts. Dùng typed events/metrics nếu có và đối chiếu request journal.

### 37.4. Thứ tự Retry + CircuitBreaker

Tạo focused tests cho decorator order:

- CircuitBreaker bên ngoài Retry có thể ghi nhận **một logical call** thất bại sau toàn bộ retries.
- Retry bên ngoài CircuitBreaker có thể gọi breaker cho từng attempt; khi breaker OPEN, subsequent attempts có thể bị từ chối.

Exact semantics tùy decorator composition. Test actual order thay vì suy từ annotations đặt trên method.

## 38. Kiểm tra retry không giữ tài nguyên quá lâu

Retry có thể gây rò/chiếm:

- HTTP connection pool slots.
- DB connections/row locks.
- Executor threads.
- Semaphore bulkhead permits.
- Kafka consumer thread/partition ownership.
- File handles/stream buffers.

### 38.1. Backoff nên xảy ra ngoài DB transaction

Một transaction mở trong lúc chờ 1 giây giữ locks và connection. Thiết kế retry DB:

```text
attempt 1:
  begin tx -> query/update -> deadlock -> rollback -> close
backoff outside tx
attempt 2:
  begin fresh tx -> query/update -> commit -> close
```

Test kiểm tra sau failed attempt connection/locks đã được giải phóng trước backoff. Nếu code giữ transaction, một transaction khác có thể bị block và tạo thêm deadlocks.

### 38.2. Bulkhead permit trong backoff

Nếu semaphore permit được giữ suốt cả retry loop, những requests đang ngủ chiếm hết permits dù không dùng provider. Nếu permit chỉ cần bảo vệ mỗi attempt, acquire/release quanh từng call. Nhưng policy khác có thể cần giới hạn toàn logical operation. Chọn rõ và test peak active calls.

### 38.3. Thread sleep và virtual threads

Virtual threads làm blocking wait rẻ hơn về thread capacity trong nhiều trường hợp, nhưng không làm connection, DB lock hoặc provider capacity vô hạn. Retry vẫn phải bounded và không được giữ scarce resources trong backoff.

### 38.4. Cancellation và cleanup

Khi deadline/caller cancel:

- Stop scheduling attempts mới.
- Interrupt/cancel local wait nếu có thể.
- Close request/body streams và release permits.
- Rollback local transaction nếu chưa commit.
- Ghi nhận unknown external outcome và reconcile.

Test cancellation ở nhiều phase: trước connect, giữa request body, trong backoff, sau provider commit trước response và sau local DB commit.

## 39. Observability: đo attempts, elapsed và lý do dừng

Log/metric cho một logical operation có thể gồm:

```text
operationId          = pay-op-82
dependency           = payment-provider
attempt              = 2
maxAttempts          = 3
retryReason          = HTTP_503
backoffMs            = 187
attemptTimeoutMs     = 400
remainingBudgetMs    = 910
elapsedMs            = 690
deadlineOutcome      = ACTIVE
idempotencyKeyHash   = 8af2...
finalOutcome         = SUCCESS
```

Giá trị là log minh họa. Không log idempotency key raw nếu có thể liên kết với dữ liệu nhạy cảm; dùng hash/short correlation token. Không đưa `operationId` hoặc user ID cardinality cao vào metric labels nếu gây nổ series; dùng logs/traces cho per-operation detail.

### 39.1. Metrics gợi ý

| Metric | Dùng để |
| --- | --- |
| `retry_attempts_total` | Đếm calls/retries theo dependency/outcome |
| `retry_exhausted_total` | Policy hết attempts |
| `retry_deadline_exceeded_total` | Hết total budget |
| `retry_delay_seconds` | Phân phối backoff |
| `dependency_request_duration_seconds` | Latency mỗi attempt |
| `operation_total_duration_seconds` | End-to-end duration |
| `retry_budget_exhausted_total` | Hết retry tokens |
| `circuit_breaker_state` | Open/half-open/closed |
| `in_flight_requests` | Concurrency/bulkhead pressure |

### 39.2. Attempt count và retry count phải thống nhất

Nếu metric tên `retry_attempts_total` tính cả initial call trong khi dashboard hiểu là retries-only, dữ liệu sẽ bị đọc sai. Định nghĩa:

```text
attempt_count = 3
retry_count   = 2
```

Trong traces, span logical operation có child spans cho từng attempt; ghi attempt index bắt đầu từ 1 hay 0 và nhất quán.

### 39.3. Error reason cuối khác các lỗi trung gian

Một operation có thể gặp 503, 503 rồi success. Final outcome SUCCESS nhưng retry count=2. Nếu hết attempts, final error có thể là last transient error; nếu deadline dừng trước attempt tiếp theo, final reason là DEADLINE_EXCEEDED kèm last cause. Giữ cả **last dependency failure** và **policy stop reason**.
## 40. Chẩn đoán khi retry test thất bại

```mermaid
flowchart TD
    A["Operation không hoàn tất đúng budget"] --> B{"Số request thực tế?"}
    B -->|Nhiều hơn policy| C["Nested retry, proxy/AOP, SDK retry, duplicate trigger"]
    B -->|Ít hơn policy| D["Classifier, deadline, cancellation, request chưa dispatch"]
    B -->|Đúng| E{"Có success/terminal state?"}
    E -->|Không| F["Per-attempt timeout, dependency unavailable, Retry-After"]
    E -->|Có| G{"Total elapsed vượt deadline?"}
    G -->|Có| H["Queue wait, backoff, timeout layering, cancellation ineffective"]
    G -->|Không| I{"Side effect đúng một lần?"}
    I -->|Không| J["Idempotency key, unknown outcome, DB/outbox/provider"]
    I -->|Có| K["PASS trong phạm vi test"]
```

### A. Có nhiều requests hơn maxAttempts

Có thể một lần gọi nằm ngoài retry wrapper, SDK có transparent retries, gateway retry thêm hoặc test verify cả health check. Dùng request journal/correlation ID để đếm đúng operation, kiểm tra effective config ở mọi layer.

### B. Chỉ có một request dù provider trả 503

Classifier có thể không nhận đúng exception/status; retry advice chưa bật hoặc caller bypass Spring proxy; deadline hết trước backoff; request bị cancel. Kiểm tra typed retry event, bean proxy, exception mapping và remaining budget.

### C. Test gọi retry loop nhưng không advance deadline

Fake sleeper chỉ ghi delay, fake ticker không advance; elapsed luôn 0. Hoặc operation và sleeper cùng advance khiến thời gian tăng hai lần. Chỉ định một owner cho virtual time.

### D. Operation hoàn tất sau deadline

Attempt timeout không bị clamp theo remaining budget, connection-pool queue không tính vào deadline, cancellation không propagate hoặc outer retry wrapper reset deadline ở mỗi attempt. Trace từng phase và xác minh không bắt đầu attempt mới sau deadline.

### E. Retry 400/401/403 liên tục

Classifier quá rộng, auth refresh flow lặp vô hạn hoặc wrapper lồng nhau. Thêm negative tests cho permanent failures và kiểm tra max attempts ở tầng thực.

### F. Payment bị charge hai lần dù client timeout

Idempotency key được sinh trong callback mỗi attempt, provider không hỗ trợ key, retention hết hạn, payload đổi giữa retries hoặc provider stub stateless. Dùng stateful provider ledger và stable operation identity.

### G. Retry DB nhưng connection/locks vẫn bị giữ

Backoff đang chạy bên trong `@Transactional` method, self-invocation làm transaction boundary sai hoặc rollback chưa hoàn tất. Tách facade retry khỏi transactional bean và xác minh lock/connection release.

### H. 429 retry sớm hơn Retry-After

Full jitter được chọn từ zero thay vì sau server minimum, HTTP-date parse bằng clock lệch hoặc local cap giảm delay dưới minimum. Test parser/decision độc lập với fixed clock.

### I. Hết attempts nhưng job vẫn retry sau vài phút

Có thể messaging redelivery, scheduled retry table hoặc outer layer có budget riêng. Định nghĩa max attempts trên **logical operation**, lưu attempt state bền vững nếu cần qua restart.

### J. Circuit breaker OPEN nhưng vẫn có requests

Decorator order làm retry gọi breaker nhiều lần, breaker scope khác instance hoặc một client bypass breaker. Test per-instance vs distributed semantics và request journal.

### K. CI thỉnh thoảng vượt deadline

Queueing, connection pool, GC, Docker startup, thread contention hoặc backoff real time có thể dao động. Phân tách deterministic policy tests với socket integration tests có tolerance.

### L. Kafka consumer vượt max delivery sau restart

Retry counter chỉ ở memory, broker redelivery được tính riêng, error handler thay đổi flow hoặc retry topic mất header. Dùng durable delivery attempt metadata và test restart thật.

## 41. Ma trận tình huống kiểm thử giới hạn attempts và tổng thời gian

| Mã | Given | When | Then / bằng chứng |
| --- | --- | --- | --- |
| `ATT01` | Max attempts = 3 | Ba lần fail transient | Tổng 3 calls, 2 retries rồi stop |
| `ATT02` | Attempt 1 succeeds | Execute | Chỉ 1 call |
| `ATT03` | Hai lần fail, lần 3 success | Execute | Success, đúng 3 calls |
| `ATT04` | Permanent 400 | Execute | 1 call, no retry |
| `ATT05` | 401 invalid credential | Execute | No infinite refresh/retry |
| `ATT06` | 429 with Retry-After | Execute | Retry không sớm hơn minimum |
| `ATT07` | 503 transient | Execute | Retry theo policy |
| `ATT08` | 501 permanent | Execute | No retry |
| `ATT09` | Socket connect refused | Execute | Retry bounded nếu classifier cho phép |
| `ATT10` | Read timeout after POST | Retry | Stable idempotency/reconcile |
| `ATT11` | Caller interrupt | Execute | Stop, preserve interrupt |
| `ATT12` | Caller cancellation | During backoff | No next attempt |
| `TIME01` | Total budget 1 s | Attempt consumes 450 ms | Remaining tính đúng |
| `TIME02` | Remaining nhỏ hơn minimum | Next attempt | Không start |
| `TIME03` | Backoff >= remaining | Retry decision | Deadline exceeded |
| `TIME04` | Sleeper oversleeps | Wake after deadline | No new attempt |
| `TIME05` | Queue consumes 300 ms | Start operation | Remaining budget giảm |
| `TIME06` | Child called after parent spent time | Propagate deadline | Child receives remaining |
| `TIME07` | Wall clock jumps backward | Measure elapsed | Monotonic deadline unaffected |
| `TIME08` | HTTP-date Retry-After | Fixed wall Clock | Duration computed correctly |
| `BACK01` | Exponential base 100 ms | Retry sequence | 100/200/400 then cap |
| `BACK02` | Backoff reaches cap | More retries | Delay never exceeds cap |
| `BACK03` | Full jitter | Generate delays | Every delay in [0, cap] |
| `BACK04` | Seeded random | Generate sequence | Deterministic test sequence |
| `BACK05` | Retry-After > local backoff | Choose delay | Server minimum honored |
| `BACK06` | Retry-After > deadline | Choose delay | No early retry; return/enqueue |
| `BACK07` | Invalid/overflow Retry-After | Parse | Safe fallback/reject policy |
| `BUD01` | Three retry layers | Run operation | Worst-case multiplication detected |
| `BUD02` | Retry token bucket full | Concurrent requests | Budget consumed atomically |
| `BUD03` | Retry budget empty | New failure | Fail fast/queue per policy |
| `BUD04` | SDK retry enabled | WireMock counts requests | Hidden retries included |
| `BUD05` | Dependency outage | Many callers | Jitter/budget limit amplification |
| `CB01` | Breaker closed | Failures exceed threshold | Opens |
| `CB02` | Breaker open | New operation | Fail fast, no HTTP request |
| `CB03` | Half-open | Probe success/failure | Close/reopen per policy |
| `CB04` | Retry + breaker composed | Run failures | Decorator order observed |
| `HTTP01` | WireMock 503,503,201 | POST with key K | 3 requests, same key/body |
| `HTTP02` | WireMock 400 | POST | One request only |
| `HTTP03` | WireMock 429 Retry-After | POST | Delay policy honored |
| `HTTP04` | Provider commit, response lost | Retry same key | One provider ledger effect |
| `HTTP05` | Connection refused | Retry | Bounded connect attempts |
| `HTTP06` | Client deadline 1 s | Provider delay | No attempt after deadline |
| `DB01` | PostgreSQL deadlock | Transaction retry | New transaction, one final effect |
| `DB02` | Serialization failure | Retry | Transaction rerun |
| `DB03` | Unique violation | Classify | No blind retry |
| `DB04` | Connection lost at COMMIT | Reconcile | Operation key resolves outcome |
| `DB05` | Query timeout | Retry | Rollback old transaction first |
| `MSG01` | Kafka consumer transient error | Retry inline | Attempts bounded |
| `MSG02` | Crash after DB commit | Redelivery | Inbox dedupe, one business effect |
| `MSG03` | Retry topic configured | Delay then consume | Header/attempt state retained |
| `MSG04` | Max delivery exhausted | Poison event | DLT, durable FAILED/REVIEW |
| `MSG05` | Consumer restart | Event redelivered | Attempt budget not reset silently |
| `AMQP01` | RabbitMQ unacked delivery | Channel closes | Redelivery count/idempotency |
| `AMQP02` | Retry queue TTL | Message delayed | Total deadline/TTL policy |
| `ASYNC01` | Deadline persisted in message | Worker restart | Remaining time not reset |
| `ASYNC02` | next_attempt_at in future | Trigger worker | Not selected early |
| `ASYNC03` | Operation deadline passed | Scheduled retry | Terminal/reconcile, no remote call |
| `ASYNC04` | Job accepted with 202 | Poll run status | Acceptance != completion |
| `CI01` | Fake sleeper | Retry tests | No real long sleeps |
| `CI02` | Parallel tests | Shared retry config | No shared mutable ticker/random |
| `CI03` | Fault test fails mid-run | Teardown | Proxy/futures/connections cleaned |
| `CI04` | Testcontainers startup slow | Readiness | Separate from operation budget |
| `CI05` | Spring cached context | Retry beans/config | Effective config not stale |

### 41.1. Chọn suite theo chi phí

- **Unit/policy:** classifier, max attempts, backoff, jitter, Retry-After parser, deadline math.
- **Spring TestContext:** proxy/AOP, effective configuration, event listeners, decorator order.
- **WireMock HTTP IT:** status classification, request count, stable key/body, response delays.
- **PostgreSQL Testcontainers:** deadlocks, SQLSTATE, transaction boundaries, unknown commit reconciliation.
- **Kafka/RabbitMQ Testcontainers:** delivery, offset/ack, retry topic/queue, DLT, restart.
- **Toxiproxy/stateful provider:** lost response sau side effect, connection reset và recovery.
- **CI stress smoke:** retry budget/concurrency, cleanup, no hidden nested retries.

Không cần chạy toàn bộ fault matrix trong mỗi pull request nếu chi phí quá cao; chọn critical path cho PR, chạy stress/recovery suites theo cadence phù hợp. Nhưng đừng dùng unit test làm bằng chứng network retry thật.

## 42. Bài thực hành theo thứ tự

### Bài A — Max attempts và classification

**Mục tiêu:** xác minh số lần gọi và điều kiện retry.

1. Tạo một retry executor với `maxAttempts=3`.
2. Cho attempt 1 và 2 ném transient exception, attempt 3 trả success.
3. Assert đúng 3 total calls, 2 retries.
4. Thử permanent validation error và assert chỉ 1 call.
5. Thử caller interrupt/cancel và assert không có retry tiếp.
6. Ghi rõ framework đang dùng tính initial attempt hay chỉ retry count.

**Nghiệm thu:** không retry mọi exception; max attempts đúng semantics.

### Bài B — Backoff, cap và jitter

**Mục tiêu:** test timing policy deterministic.

- Cấu hình initial 100 ms, multiplier 2, cap 800 ms.
- Assert delays cơ sở 100/200/400/800/800.
- Thêm full jitter với seeded random, assert range [0, cap].
- Parse Retry-After delta seconds và HTTP date.
- Khi Retry-After lớn hơn deadline, assert không thử sớm hơn server minimum.
- Dùng fake sleeper/ticker, không chờ wall-clock.

**Nghiệm thu:** backoff không âm, không vượt cap, jitter không phá Retry-After.

### Bài C — Total deadline và per-attempt timeout

**Mục tiêu:** không bắt đầu attempt ngoài budget.

1. Set total budget 1.5 giây, per-attempt timeout 500 ms.
2. Mỗi fake attempt advance ticker 400 ms rồi fail transient.
3. Backoff lần lượt 100/200 ms.
4. Assert remaining budget sau từng attempt/backoff.
5. Khi remaining nhỏ hơn minimum useful attempt, assert stop trước lần gọi tiếp.
6. Giả lập sleeper oversleep để bảo đảm check deadline lại.
7. Kiểm tra deadline không bị reset khi wrapper gọi child service.

**Nghiệm thu:** total elapsed logic tính cả backoff/queue; không có attempt mới sau deadline.

### Bài D — HTTP provider 503 và Retry-After

**Mục tiêu:** xác minh HTTP request thật và retry classifier.

1. Dựng WireMock trên port động.
2. Stub `503, 503, 201`; gọi PaymentGateway qua Spring bean.
3. Verify đúng 3 HTTP requests.
4. Verify cùng idempotency key và body ở mọi attempts.
5. Stub 400, verify chỉ một request.
6. Stub 429 với Retry-After, kiểm tra policy không retry sớm.
7. Đặt total deadline nhỏ, stub response delay vượt budget và verify no extra attempt.

**Nghiệm thu:** Spring proxy/config có hiệu lực và request count khớp policy.

### Bài E — Timeout sau provider commit

**Mục tiêu:** chứng minh ambiguous outcome không tạo charge duplicate.

1. Dựng stateful HTTP test provider có bảng/ledger charges theo idempotency key.
2. Provider nhận request K, ghi charge và commit.
3. Test server signal checkpoint sau commit rồi delay/đóng response.
4. Client timeout, retry cùng K.
5. Provider trả kết quả đã lưu cho K.
6. Assert hai HTTP requests nhưng một charge ledger record.
7. Thử cùng key với payload amount khác, assert provider conflict theo contract.

**Nghiệm thu:** phân biệt request count với business effects; key giữ nguyên qua retry.

### Bài F — PostgreSQL deadlock và transaction retry

**Mục tiêu:** retry toàn transaction mới.

- Dựng PostgreSQL Testcontainer và schema thật.
- Tạo hai transactions khóa rows theo thứ tự đối nghịch.
- Dùng barriers để tạo deadlock xác định.
- Bắt SQLSTATE, rollback transaction victim.
- Facade retry qua bean transactional mới.
- Assert invariant DB, unique outbox event và lock release.
- Test connection loss tại commit bằng fault setup nếu có thể điều khiển đúng checkpoint.

**Nghiệm thu:** không ngủ backoff trong transaction cũ và không double-write.

### Bài G — Kafka consumer retry, offset và DLT

**Mục tiêu:** xác minh retry delivery hữu hạn và recovery sau restart.

1. Dựng Kafka Testcontainer, topic/retry topic/DLT riêng.
2. Publish event có stable ID.
3. Listener fail transient theo số lần định trước, sau đó success.
4. Assert attempts/headers, DB inbox và committed offset.
5. Tạo poison event fail mãi, assert DLT sau retry budget.
6. Restart consumer trong một scenario riêng; assert attempt state không reset ngoài policy.
7. Gửi event hợp lệ sau poison event và assert partition progress.

**Nghiệm thu:** không nhầm delivery redelivery với business effect; có durable terminal state.

### Bài H — Retry budget và circuit breaker

**Mục tiêu:** chống retry storm.

- Tạo token bucket cho dependency với quota nhỏ.
- Chạy concurrent callers và verify token consumption atomic.
- Khi budget hết, không gửi thêm HTTP request.
- Tạo đủ failures để breaker OPEN.
- Assert OPEN state fail fast.
- Advance breaker wait time/test clock theo library API, thử HALF_OPEN probe.
- Kết hợp Retry + CircuitBreaker, đo actual request count và decorator order.

**Nghiệm thu:** số calls bị chặn theo budget/breaker, không lặp một exception OPEN.

### Bài I — Deadline xuyên nhiều service

**Mục tiêu:** không reset budget ở mỗi hop.

1. Dựng Gateway, Order và Payment test HTTP servers.
2. Gửi request deadline 1.5 giây.
3. Gateway tiêu thụ một phần budget ở auth/queue.
4. Order truyền remaining budget cho Payment.
5. Payment clamp attempt timeout theo remaining.
6. Payment hết deadline và trả domain error; các tầng trên không retry với budget mới.
7. Ghi trace timestamps/correlation ID và assert total completion theo tolerance.

**Nghiệm thu:** child timeout không vượt parent deadline; cancellation được propagate theo khả năng.

### Bài J — Retry async có deadline bền vững

**Mục tiêu:** retry qua process restart.

- Lưu `operationId`, `attemptCount`, `nextAttemptAt`, `deadlineAt`, `lastError`.
- Worker chỉ claim records đã due và còn deadline.
- Trigger retry ngay trong test, không chờ scheduled tick.
- Restart worker sau một failed attempt.
- Assert deadline không reset và idempotency key giữ nguyên.
- Khi exhausted/expired, state terminal/DLT/reconciliation đúng.

**Nghiệm thu:** attempt state sống qua restart, không có infinite retry.

### Bài K — CI nested retry và request amplification

**Mục tiêu:** phát hiện retries ngầm.

1. Cấu hình gateway/service/client layers giống deployment.
2. Cho provider fail đủ để tất cả retry paths chạy.
3. Dùng WireMock request journal đếm calls thực.
4. Tính worst-case multiplication.
5. Tắt/bounded một layer và chứng minh total requests/elapsed nằm trong budget.
6. Chạy test parallel, xác minh fake clock/random/sleeper không shared mutable state.

**Nghiệm thu:** effective attempts và total elapsed đo ở boundary provider, không chỉ inner retry counter.

### Câu hỏi tự kiểm tra

1. `maxAttempts=3` thường có nghĩa bao nhiêu total calls và bao nhiêu retries?
2. Vì sao max attempts không thay thế total deadline?
3. Công thức tổng thời gian cần tính những thành phần nào?
4. Per-attempt timeout cần clamp theo remaining budget ra sao?
5. Vì sao phải kiểm tra deadline trước mỗi attempt và sau backoff?
6. Wall clock và monotonic ticker khác nhau thế nào?
7. Khi nào 503 có thể retry, còn 400 thì không?
8. Vì sao timeout sau POST có thể là ambiguous outcome?
9. Idempotency key cần ổn định ở phạm vi nào?
10. Exponential backoff cap và jitter giải quyết vấn đề nào?
11. Vì sao full jitter không được retry trước Retry-After minimum?
12. Retry amplification có thể nhân số calls qua các tầng như thế nào?
13. Retry budget khác maxAttempts mỗi request ra sao?
14. Circuit breaker OPEN có nên được retry như 503 không?
15. Vì sao backoff trong DB transaction có thể giữ locks?
16. SQLSTATE 40001 và 40P01 thường cần retry điều gì?
17. Connection loss tại COMMIT vì sao cần reconciliation?
18. Kafka redelivery khác inline retry như thế nào?
19. Message deadline cần được lưu ra sao để sống qua process restart?
20. WireMock 503 có chứng minh TCP reset hay provider commit trước response loss không?
21. Tại sao test phải đếm HTTP requests thật khi có SDK retries?
22. `Future.cancel(true)` có rollback remote side effect không?
23. Một API 202 Accepted có nghĩa background operation đã hoàn thành chưa?
24. Làm sao chứng minh retry budget shared giữa nhiều replicas?

## 43. Checklist trước khi merge retry policy

### 43.1. Attempts và classification

- [ ] Ghi rõ `maxAttempts` bao gồm initial call hay config đang dùng `maxRetries`.
- [ ] Có test đếm actual attempts, retries và request count ở dependency boundary.
- [ ] Chỉ retry lỗi transient theo provider/database/broker contract.
- [ ] Permanent validation, authorization, configuration và business errors không bị retry mù.
- [ ] Ambiguous outcome được phân biệt với lỗi chắc chắn xảy ra trước khi request gửi.
- [ ] Cancellation/interruption không bị coi là transient failure để retry.
- [ ] Retry của SDK/HTTP driver/gateway/outer service đã được tính vào effective attempt budget.

### 43.2. Backoff, jitter và Retry-After

- [ ] Backoff có initial delay, multiplier, maximum cap và arithmetic không overflow.
- [ ] Jitter có range hợp lệ và random source có thể điều khiển trong test.
- [ ] Retry-After delta-seconds và HTTP-date được parse đúng.
- [ ] Không retry sớm hơn server minimum nếu contract yêu cầu tôn trọng Retry-After.
- [ ] Retry-After vượt synchronous deadline dẫn tới fail/async queue, không cap thấp rồi retry sớm.
- [ ] Backoff không giữ DB transaction, row locks hoặc scarce connections ngoài ý muốn.

### 43.3. Timeout và deadline

- [ ] Per-attempt timeout được cấu hình riêng.
- [ ] Total deadline/max elapsed time có điểm bắt đầu rõ.
- [ ] Deadline tính queueing, backoff, attempts và overhead trong scope SLO.
- [ ] Attempt timeout được clamp theo remaining budget.
- [ ] Không bắt đầu attempt mới khi deadline hết hoặc remaining dưới minimum useful budget.
- [ ] Dùng monotonic ticker đo elapsed trong process.
- [ ] Wall clock/Clock chỉ dùng cho timestamps, business deadline và HTTP-date theo đúng semantics.
- [ ] Deadline/remaining budget được propagate xuyên service; không reset full budget ở mỗi hop.
- [ ] Cancellation/interrupt được propagate; không bỏ qua interrupt.
- [ ] Biết client timeout/future cancellation không đảm bảo remote rollback.

### 43.4. Idempotency và transaction

- [ ] Operation/idempotency key được sinh trước retry loop và giữ nguyên qua attempts.
- [ ] Payload identity không đổi bất ngờ khi dùng lại idempotency key.
- [ ] Provider có contract idempotency/reconciliation khi retry write.
- [ ] Timeout sau remote commit được xử lý như unknown outcome.
- [ ] Database retry rollback transaction cũ và chạy transaction mới.
- [ ] Retry không ngủ trong transaction/giữ row locks.
- [ ] Commit acknowledgement bị mất được reconcile theo operation key.
- [ ] Outbox/inbox và unique constraints bảo vệ business effect khỏi redelivery.
- [ ] Provider ledger/state được kiểm tra khi yêu cầu exactly-once business effect.

### 43.5. Resilience và messaging

- [ ] Retry không lặp `CallNotPermittedException` khi circuit breaker OPEN.
- [ ] Bulkhead/rate limiter/retry budget có semantics rõ và test concurrency.
- [ ] Decorator order được kiểm tra nếu kết hợp Retry/CircuitBreaker/TimeLimiter/Bulkhead.
- [ ] Kafka delivery attempts, offset commit, retry topic và DLT được phân biệt.
- [ ] RabbitMQ unacked/requeue/TTL/DLX được kiểm tra theo policy.
- [ ] Retry count/delivery state cần qua restart được lưu bền vững.
- [ ] Async workflow có absolute deadline/nextAttemptAt và không reset budget sau restart.
- [ ] DLT/terminal failure không bị báo là business success.

### 43.6. Kiểm thử và CI

- [ ] Unit tests dùng fake ticker/sleeper/random, không sleep thời gian dài.
- [ ] Spring TestContext tests gọi bean qua proxy production path.
- [ ] WireMock tests đếm HTTP requests thật, body và idempotency headers.
- [ ] PostgreSQL Testcontainers xác minh SQLSTATE/transaction/locks khi cần.
- [ ] Kafka/RabbitMQ Testcontainers xác minh delivery/ack/DLT khi thuộc scope.
- [ ] Toxiproxy/stateful provider test fault đúng data path và đúng checkpoint.
- [ ] Test total elapsed có tolerance phù hợp CI, không assert wall-clock millisecond chính xác.
- [ ] Fake clock/ticker/random không là shared mutable state giữa parallel tests.
- [ ] Retry futures, proxy toxics, connections, locks và latches được cleanup trong `finally`.
- [ ] Testcontainers startup/readiness timeout không bị nhầm với operation deadline.
- [ ] Diagnostic có operationId, attempt, maxAttempts, remaining budget, backoff, final stop reason.
- [ ] Logs không chứa token, card data, raw idempotency secrets hoặc PII.
- [ ] Kết luận test chỉ bao phủ boundary thật sự đã kiểm chứng.

## 44. Tổng kết

**Giới hạn số lần thử và tổng thời gian hoàn thành** là hai giới hạn phải được thiết kế cùng nhau. `maxAttempts` ngăn một operation lặp vô hạn; total deadline/max elapsed ngăn nhiều attempts chậm và backoff kéo dài quá SLO. Một policy đầy đủ còn cần phân loại lỗi, per-attempt timeout, exponential backoff có cap, jitter, Retry-After, cancellation và retry budget ở cấp dependency.

Retry chỉ an toàn khi hiểu **operation có thể đã được thực hiện hay chưa**. HTTP timeout sau POST, connection loss lúc DB COMMIT, Kafka acknowledgement thất lạc và RabbitMQ redelivery đều có thể tạo kết quả chưa rõ. Stable idempotency key, transaction mới cho DB retries, inbox/outbox, provider ledger và reconciliation bảo vệ business effects; số lần gọi không phải số lần charge/reserve thực tế.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, hãy phối hợp **JUnit 5, Spring TestContext, WireMock, PostgreSQL/Kafka/RabbitMQ Testcontainers, Toxiproxy, fake ticker/sleeper và stateful test provider**. Dùng fake time để kiểm tra policy deterministic, dùng network/database/broker thật để kiểm tra đúng boundary, và luôn đếm requests/effects đã commit. Tránh nested retry amplification, backoff giữ scarce resources và retry sau cancellation.

Một retry test đạt yêu cầu phải trả lời được: **tối đa bao nhiêu attempts đã chạy, lỗi nào được retry, mỗi attempt được chờ tối đa bao lâu, backoff/jitter ra sao, total deadline còn bao nhiêu, operation có side effect nào đã commit, và khi hết budget hệ thống dừng hoặc chuyển sang durable recovery như thế nào?** Khi các câu trả lời này có bằng chứng từ đúng dependency boundaries, retry trở thành cơ chế phục hồi có kiểm soát thay vì một vòng lặp làm sự cố kéo dài.
