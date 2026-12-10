# Backoff, jitter và giới hạn số lần thử

## Mục tiêu

Retry giúp một thao tác vượt qua lỗi tạm thời như timeout ngắn, connection reset hoặc throttling. Tuy nhiên, khi nhiều client cùng retry ngay lập tức hoặc retry không giới hạn, chúng có thể làm dependency đang suy giảm quá tải hơn. Một đợt lỗi nhỏ vì vậy có thể biến thành retry storm, queue backlog, cạn connection pool và outage dây chuyền.

Backoff quy định khoảng chờ tăng dần giữa các lần thử. Jitter thêm độ ngẫu nhiên vào khoảng chờ để nhiều client không đồng loạt gửi lại cùng thời điểm. Giới hạn số lần thử và deadline xác định tổng lượng công việc retry mà một logical operation được phép tiêu thụ. Ba cơ chế này phải được thiết kế cùng timeout, idempotency, rate limit và circuit breaker.

Bài học này thuộc chương **Timeout và retry** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách phân loại lỗi có thể retry, chọn exponential backoff, full/equal/decorrelated jitter, đặt attempt limit và retry budget, tôn trọng Retry-After, kiểm soát retry ở nhiều tầng, bảo vệ side effect bằng idempotency, và kiểm thử hành vi khi dependency chậm hoặc không khả dụng. Mục tiêu là để retry cải thiện khả năng phục hồi trước lỗi tạm thời mà không khuếch đại tải hoặc làm sai dữ liệu.

## 1. Retry giải quyết vấn đề nào?

Một request có thể thất bại vì nguyên nhân tạm thời:
- Network packet bị mất.
- Connection bị reset.
- Một instance vừa restart.
- Dependency trả HTTP 503 trong lúc chuyển leader.
- Database từ chối transaction do deadlock hoặc serialization conflict.
- API trả 429 vì rate limit.
- Một node đang được thay thế trong quá trình failover.

Nếu lỗi chỉ tồn tại trong thời gian ngắn, thử lại có thể thành công. Nhưng retry chỉ hữu ích khi thao tác có thể được thực hiện lại an toàn và còn đủ thời gian để hoàn tất.

### Retry không sửa được lỗi vĩnh viễn

Các trường hợp thường không nên retry:
- Input không hợp lệ.
- Authentication/authorization bị từ chối.
- Resource không tồn tại theo contract.
- Business rule từ chối thao tác.
- Schema hoặc version không tương thích.
- Request vượt quota cố định mà không có tín hiệu chờ.
- Operation đã thất bại vĩnh viễn và không có thay đổi điều kiện.

Retry một lỗi permanent chỉ tăng tải và kéo dài thời gian trả lỗi. Cần phân loại lỗi trước khi áp dụng retry policy.

### Retry phải phục vụ logical operation

Một logical operation có thể tạo nhiều network attempt. Ví dụ caller gửi một yêu cầu tạo đơn, nhận timeout, rồi gửi lại. Hệ thống cần biết đây vẫn là cùng một ý định nghiệp vụ, không phải hai đơn độc lập.

Phân biệt:
- Logical operation: công việc người dùng muốn hoàn tất.
- Attempt: một lần gửi request.
- Retry: attempt tiếp theo của cùng logical operation.
- Side effect: thay đổi bền vững hoặc tác động bên ngoài được tạo ra.

Metric retry cần đếm attempt riêng, đồng thời theo dõi logical completion và duplicate effect.

## 2. Phân loại lỗi trước khi retry

Retry policy bắt đầu từ một bảng phân loại outcome. Không nên quyết định chỉ bằng việc exception có tên TimeoutException hay response là 5xx.

| Lỗi/outcome | Có thể retry? | Điều kiện |
|---|---|---|
| Connection refused khi mở kết nối | Thường có | Dependency có thể tạm thời chưa sẵn sàng |
| Connection reset | Có điều kiện | Phải xác định outcome của side effect nếu request đã được gửi |
| HTTP 429 | Có | Tuân thủ Retry-After hoặc quota reset |
| HTTP 502/503/504 | Có điều kiện | Giới hạn attempt và deadline; operation phải an toàn |
| DNS tạm thời không phân giải | Có điều kiện | Có deadline và giới hạn retry |
| Validation 400/422 | Không | Sửa input trước khi gửi lại |
| Authentication 401/403 | Thường không | Chỉ retry sau khi credential được làm mới theo policy |
| Business conflict | Có điều kiện | Đọc lại state và tính lại operation nếu contract cho phép |
| Deadlock/serialization abort | Có | Database xác nhận transaction đã rollback; retry toàn transaction |
| Commit timeout/response mất | Outcome unknown | Tra cứu trạng thái trước khi thử lại side effect |
| Rate limit cố định/quota hết | Không ngay lập tức | Chỉ thử lại sau khi quota được cấp lại và deadline còn |
| Circuit breaker open | Không gọi ngay | Chờ probe/half-open theo breaker policy |

### Ba nhóm outcome

- **Retryable failure:** có bằng chứng operation chưa tạo side effect hoặc lỗi có thể được thử lại an toàn.
- **Permanent failure:** điều kiện không thay đổi thì gửi lại không giúp ích.
- **Unknown outcome:** operation có thể đã thành công nhưng caller không nhận được kết quả.

Unknown outcome cần status lookup, idempotency hoặc reconciliation. Không biến unknown thành retryable chỉ vì caller đã timeout.

## 3. Backoff là gì?

Backoff là khoảng chờ trước khi gửi attempt tiếp theo. Mục đích là giảm tốc độ request khi dependency có dấu hiệu lỗi và tạo thời gian cho hệ thống phục hồi.

Nếu retry ngay lập tức:
- Client gửi thêm tải vào dependency đang lỗi.
- Nhiều client có thể cùng retry tại một thời điểm.
- Queue và connection pool bị chiếm lâu hơn.
- Dependency có ít cơ hội phục hồi.
- Một request có thể tạo nhiều attempt trong cùng một khoảng ngắn.

Backoff làm giảm tần suất thử lại theo thời gian. Cần kết hợp với attempt limit và deadline vì chỉ tăng khoảng chờ không giới hạn vẫn có thể giữ operation sống quá lâu.

## 4. Exponential backoff

Exponential backoff tăng thời gian chờ theo cấp số nhân hoặc theo hệ số nhân sau mỗi lần thất bại.

Một dạng đơn giản:

\[
delay_n = \min(cap,\ base \times 2^{n-1})
\]

Trong đó:
- base là thời gian chờ ban đầu.
- n là số thứ tự retry.
- cap là thời gian chờ tối đa.
- delay_n là khoảng chờ trước attempt thứ n tiếp theo theo quy ước của policy.

Ví dụ với base 200 ms và cap 5 s:

| Retry number | Delay trước jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 | 3.200 ms |
| 6 | 5.000 ms |
| 7 | 5.000 ms |

Exponential backoff giúp giảm tốc độ retry nhanh khi lỗi kéo dài. Tuy nhiên, nếu mọi client dùng cùng base và cùng công thức, chúng vẫn có thể retry đồng bộ. Jitter giải quyết hiện tượng đồng bộ đó.

### Chọn base và cap

Cần xét:
- Latency bình thường và tail latency của dependency.
- Thời gian dependency thường cần để phục hồi.
- Deadline của logical operation.
- Mức tải mà dependency có thể nhận.
- Số client/worker có thể retry cùng lúc.
- Retry-After hoặc rate limit do server công bố.
- Thời gian tối đa người dùng có thể chờ.

Cap quá thấp có thể tiếp tục tạo tải dày đặc. Cap quá cao có thể làm operation vượt deadline. Cần đo bằng fault injection và production telemetry.

## 5. Jitter giải quyết retry đồng bộ

Jitter thêm độ ngẫu nhiên vào delay. Nếu hàng nghìn client cùng lỗi tại một thời điểm và đều dùng delay 1 giây, chúng có thể gửi lại gần như đồng loạt sau 1 giây. Jitter phân tán attempt theo một khoảng thời gian.

### Full jitter

Chọn ngẫu nhiên trong khoảng từ 0 tới exponential delay đã tính:

\[
delay = random(0,\ exponentialDelay)
\]

Ưu điểm:
- Phân tán request khá mạnh.
- Giảm cụm retry đồng thời.
- Dễ triển khai và thường phù hợp với nhiều client độc lập.

Hạn chế:
- Một số attempt có thể chờ rất ngắn.
- Delay thực tế trung bình thấp hơn exponential delay tối đa.
- Cần attempt limit/deadline để tránh thử quá nhiều lần.

### Equal jitter

Chia exponential delay thành phần cố định và phần ngẫu nhiên:

\[
delay = \frac{exponentialDelay}{2}
+ random(0,\frac{exponentialDelay}{2})
\]

Ưu điểm:
- Không có delay bằng zero.
- Giữ một phần thời gian chờ tối thiểu.
- Vẫn phân tán các client.

Hạn chế:
- Mức phân tán thường thấp hơn full jitter.
- Có thể chờ lâu hơn trong một số lần thử so với full jitter.

### Decorrelated jitter

Delay mới được tính dựa trên delay trước đó và một khoảng ngẫu nhiên, sau đó giới hạn bởi cap. Một dạng thường dùng:

\[
delay_n = \min(cap,\ random(base,\ previousDelay \times 3))
\]

Ưu điểm:
- Delay thay đổi giữa các attempt.
- Tránh nhiều client bám vào cùng một chuỗi delay cố định.
- Có thể hữu ích khi retry kéo dài.

Hạn chế:
- Cần lưu previous delay.
- Hành vi phân bố khó dự đoán hơn.
- Cần kiểm tra cap, base và deadline cẩn thận.

### So sánh nhanh

| Chiến lược | Cách chọn delay | Đặc điểm |
|---|---|---|
| Không jitter | Exponential cố định | Dễ đồng bộ retry |
| Full jitter | Uniform từ 0 tới exponential delay | Phân tán mạnh |
| Equal jitter | Một nửa cố định, một nửa ngẫu nhiên | Có minimum wait |
| Decorrelated jitter | Dựa trên delay trước và random range | Delay biến thiên giữa các attempt |

Không có chiến lược nào luôn tốt nhất. Chọn theo workload, số client, deadline và khả năng của dependency; sau đó kiểm chứng qua phân bố retry arrival.

## 6. Ví dụ tính backoff và jitter

Giả sử:
- Base delay: 500 ms.
- Exponential cap: 8 s.
- Full jitter.
- Maximum retries: 5, không tính attempt đầu.
- Deadline tổng: 20 s.

Các mức exponential trước jitter là 0,5; 1; 2; 4; 8 giây. Full jitter chọn một delay trong khoảng từ 0 tới từng mức. Tổng thời gian chờ thực tế là tổng các delay được chọn cộng thời gian xử lý của từng attempt.

Không thể chỉ cộng các delay tối đa rồi kết luận deadline luôn đủ. Mỗi attempt còn tiêu thụ:
- Connection establishment.
- Request transmission.
- Server processing.
- Response wait.
- Cancellation/cleanup.
- Scheduler và queue wait.

Một policy cần kiểm tra deadline còn lại trước khi bắt đầu attempt mới. Nếu delay tiếp theo cộng với timeout tối thiểu có thể vượt deadline, không nên bắt đầu attempt đó.

### Pseudocode

~~~text
attempt = 0
delay_cap = base_delay

while operation_deadline_not_reached:
    result = execute_with_remaining_timeout()

    if result.success:
        return result

    if result.is_permanent:
        return failure

    if result.outcome_unknown:
        return lookup_or_reconcile_same_operation()

    if attempt >= max_retries:
        return retry_exhausted

    wait = random(0, delay_cap)

    if wait + minimum_attempt_budget > remaining_deadline:
        return deadline_exceeded

    sleep(wait)
    attempt = attempt + 1
    delay_cap = min(max_delay, delay_cap * 2)
~~~

Đây là logic minh họa. Production code cần xử lý cancellation, clock monotonic, server hints, retry budget, exception classification và telemetry.

## 7. Giới hạn số lần thử

Attempt limit ngăn một logical operation tiếp tục tạo tải vô hạn khi dependency không phục hồi.

Cần phân biệt:
- Maximum attempts: tổng số lần gửi, có thể bao gồm attempt đầu.
- Maximum retries: số lần gửi lại sau attempt đầu.
- Retry budget: tổng lượng retry được phép trong một khoảng thời gian hoặc so với traffic gốc.
- Deadline: thời gian tối đa của logical operation.
- Per-attempt timeout: thời gian tối đa một attempt được phép chờ.

Ví dụ policy có 4 maximum attempts nghĩa là một operation được gửi tối đa 4 lần, gồm lần đầu và 3 retry. Tên trường cấu hình cần nói rõ cách đếm để tránh nhầm giữa attempts và retries.

### Attempt limit không thay thế deadline

Nếu mỗi attempt timeout 10 giây và có 5 attempts, tổng thời gian có thể vượt 50 giây cộng backoff. Nếu caller chỉ chờ 15 giây, các retry cuối có thể không còn giá trị.

Ngược lại, deadline dài nhưng không có attempt limit có thể tạo rất nhiều request khi delay nhỏ hoặc lỗi trả về nhanh. Dùng cả hai.

## 8. Deadline propagation và timeout budget

Một request có thể đi qua nhiều service. Nếu mỗi tầng đặt timeout và retry riêng, tổng thời gian có thể vượt deadline caller.

Ví dụ:
- API gateway có deadline 5 giây.
- Service A timeout dependency sau 4 giây.
- Service A retry 3 lần.
- Service B cũng retry 2 lần.
- Một request có thể còn chạy sau khi caller đã bỏ cuộc.

### Nguyên tắc

- Truyền deadline hoặc remaining budget xuống dependency.
- Mỗi attempt dùng timeout không vượt thời gian còn lại.
- Không bắt đầu retry nếu không còn đủ thời gian hữu ích.
- Khi caller cancellation, dừng công việc có thể hủy.
- Kiểm tra request đã hết hạn ở queue/worker trước khi xử lý.
- Không để background retry sống lâu hơn business deadline nếu không có contract.

Dùng monotonic clock để đo remaining duration trong process. Timestamp UTC hữu ích cho log và correlation, nhưng không nên dựa vào wall-clock đơn thuần để đo duration nội bộ nếu đồng hồ có thể bị điều chỉnh.

## 9. Retry budget và giới hạn tải tổng thể

Attempt limit giới hạn từng operation. Retry budget giới hạn tổng lượng retry của một client, service hoặc dependency trong một cửa sổ thời gian.

Ví dụ:
- Cho phép retry tối đa 10% so với số request gốc trong một cửa sổ.
- Giới hạn 100 retry/giây tới một dependency.
- Mỗi tenant có retry quota riêng.
- Dành một phần capacity cho request mới thay vì để retry chiếm toàn bộ.

Retry budget giúp tránh tình huống mọi operation đều dùng hết attempt limit cùng lúc.

### Ví dụ

Nếu service nhận 1.000 logical request/giây và budget là 10%, service chỉ được tạo thêm tối đa 100 retry/giây theo cách tính budget đã định. Khi budget cạn:
- Request mới có thể tiếp tục theo policy.
- Retry có thể bị từ chối hoặc trì hoãn.
- Dependency không bị bơm thêm tải ngoài giới hạn.
- Metric budget exhaustion cần được ghi.

Cần định nghĩa budget theo attempt, operation, tenant và dependency. Không để mỗi instance có budget riêng mà tổng budget vượt capacity của downstream khi scale-out.

## 10. Chọn tầng sở hữu retry

Retry ở nhiều tầng có thể nhân số attempt theo cấp số nhân. Ví dụ:
- Client thử 3 lần.
- API service thử 3 lần.
- SDK database thử 3 lần.

Một logical operation có thể tạo tới 27 attempts tới dependency cuối nếu mỗi tầng retry độc lập và không chia sẻ deadline/budget.

### Nguyên tắc thiết kế

- Chọn một tầng sở hữu retry chính cho mỗi dependency call.
- Tầng khác chỉ retry khi có lý do rõ và không nhân tải ngoài budget.
- Truyền operation ID, deadline và retry context.
- Ghi attempt count xuyên service.
- Tránh retry lại một lỗi đã được tầng dưới retry hết.
- Phân biệt retry transport với retry business workflow.

Retry transport có thể xử lý connection reset; retry business workflow cần biết trạng thái commit và idempotency.

## 11. Idempotency và retry an toàn

Retry chỉ an toàn nếu operation idempotent hoặc có cơ chế nhận diện logical operation trùng.

### Idempotent operation

Thực hiện cùng một operation nhiều lần tạo cùng trạng thái cuối như thực hiện một lần, theo semantics đã định.

Ví dụ:
- Đặt trạng thái feature flag thành enabled có thể idempotent.
- Tăng số dư lên 100 không idempotent nếu mỗi lần tăng đều được áp dụng.
- Tạo payment mới thường không idempotent nếu không có idempotency key.
- PUT một resource tới cùng representation có thể idempotent theo HTTP semantics, nhưng side effect phụ vẫn cần kiểm tra.

### Idempotency key

- Tạo key ổn định cho logical operation.
- Giữ nguyên key qua mọi retry.
- Lưu request fingerprint để phát hiện key bị dùng lại với payload khác.
- Lưu kết quả và business reference bền vững.
- Có unique constraint hoặc atomic claim.
- Đặt retention theo retry/replay horizon.
- Tra cứu trạng thái trước khi lặp side effect có outcome unknown.

Nếu key mới được tạo ở mỗi attempt, server không thể nhận ra đây là cùng một operation. Retry sẽ trở thành operation mới.

## 12. Timeout sau side effect và outcome unknown

Một request có thể timeout sau khi server đã thực hiện side effect. Ví dụ payment provider đã charge nhưng response bị mất. Retry bằng request mới có thể tạo charge thứ hai.

Hành vi an toàn:
1. Gửi request với idempotency key ổn định.
2. Nếu timeout sau khi request có thể đã tới provider, đánh dấu outcome unknown.
3. Tra cứu trạng thái bằng key hoặc provider reference.
4. Nếu đã thành công, lưu và trả lại kết quả.
5. Nếu provider xác nhận chưa thực hiện, retry theo policy.
6. Nếu vẫn không xác định, giữ pending/unresolved và reconciliation.
7. Không tạo key mới cho cùng logical intent.

Unknown outcome không phải lỗi retry thông thường. Nó cần status lookup và quy trình đối soát.

## 13. Tôn trọng Retry-After và rate limiting

Một dependency có thể trả 429 hoặc 503 cùng header Retry-After để chỉ ra thời điểm client nên thử lại.

Retry policy cần:
- Parse cả dạng delay seconds và HTTP date nếu server hỗ trợ.
- Không retry sớm hơn thời điểm server yêu cầu.
- Áp dụng jitter phù hợp sau thời điểm đó nếu contract cho phép.
- Giữ deadline tổng của operation.
- Không vượt maximum delay nội bộ một cách mù quáng.
- Nếu Retry-After vượt deadline, trả trạng thái phù hợp thay vì giữ request vô ích.

Nếu server trả quota reset hoặc rate-limit metadata, dùng nó để điều tiết traffic. Không để client retry đồng loạt ngay tại thời điểm reset; có thể cần jitter hoặc token bucket phía client.

## 14. Retry và circuit breaker

Retry và circuit breaker giải quyết hai vấn đề khác nhau:
- Retry xử lý lỗi tạm thời bằng cách thử lại.
- Circuit breaker ngăn request tiếp tục tới dependency khi lỗi đang kéo dài.

Nếu breaker đang open, retry loop không nên liên tục gọi dependency. Có thể trả fallback hoặc fail-fast theo contract. Khi breaker half-open, chỉ một lượng probe giới hạn được phép thử.

### Phối hợp policy

- Không retry lỗi do breaker open.
- Retry có giới hạn trước khi breaker đánh giá kết quả theo đúng tầng.
- Không để mọi client cùng probe tại một thời điểm.
- Dùng jitter cho retry và probe schedule nếu phù hợp.
- Theo dõi breaker state, retry count và dependency health cùng nhau.
- Không đóng breaker chỉ vì một response thành công nếu dependency chưa ổn định.

## 15. Queue retry, redelivery và dead-letter

Trong hệ thống bất đồng bộ, broker có thể redeliver message khi consumer không ACK. Đây cũng là một dạng retry, nhưng lifecycle và attempt counter có thể khác retry HTTP.

Cần phân biệt:
- Producer retry publish.
- Broker redelivery.
- Consumer retry processing.
- Application retry dependency call.
- Dead-letter/replay.

### Policy cho message

- Message có ID ổn định.
- Consumer xử lý idempotent.
- Retry delay và maximum delivery count được cấu hình.
- Poison message không quay vòng vô hạn.
- Dead-letter queue có owner và retention.
- ACK chỉ sau khi business effect bền vững theo contract.
- Replay có audit và không tạo duplicate effect.
- Queue age và delivery attempt được quan sát.

Nếu consumer commit business effect nhưng crash trước ACK, broker có thể redeliver. Inbox/deduplication cần bảo vệ logical event.

## 16. Cancellation và retry sau khi caller bỏ cuộc

Caller có thể hủy request hoặc hết deadline trong khi retry đang chờ. Nếu retry loop không nhận cancellation, nó vẫn tiếp tục tiêu thụ tài nguyên.

Cần:
- Truyền cancellation token tới sleep và network call.
- Không bắt đầu attempt mới sau cancellation.
- Hủy operation có thể hủy an toàn.
- Với side effect đã gửi, tra cứu outcome thay vì giả định đã hủy.
- Ghi cancellation reason và attempt cuối.
- Không để background task retry vô hạn sau khi request hết hạn.
- Nếu công việc được chuyển sang async queue, trả trạng thái accepted/pending theo contract.

Cancellation không đảm bảo server hoặc external provider đã dừng xử lý. Fencing, idempotency và reconciliation vẫn cần thiết.

## 17. Retry storm và cascading failure

Retry storm xảy ra khi nhiều client đồng loạt tạo thêm attempt trong lúc dependency đang suy giảm. Tải retry có thể lớn hơn tải gốc.

Chuỗi sự cố điển hình:
1. Dependency latency tăng.
2. Request timeout.
3. Client retry ngay.
4. Dependency nhận thêm request trong lúc đang quá tải.
5. Queue và connection pool tăng.
6. Latency tiếp tục tăng.
7. Nhiều request timeout hơn.
8. Retry amplification làm dependency mất khả năng phục hồi.

### Dấu hiệu

- Retry/initial request ratio tăng.
- Attempt throughput tăng nhưng goodput giảm.
- 429/5xx/timeout tăng cùng lúc.
- Connection pool và thread pool saturation.
- Queue oldest age tăng.
- Circuit breaker mở liên tục.
- Dependency recovery probe không thành công.
- Một số client/tenant tạo phần lớn retry.

### Biện pháp giảm

- Exponential backoff và jitter.
- Maximum attempts và deadline.
- Retry budget theo dependency.
- Admission control và rate limiting.
- Circuit breaker và bulkhead.
- Giảm concurrency khi dependency quá tải.
- Tôn trọng Retry-After.
- Giới hạn retry ở một tầng.
- Shed load cho chức năng không thiết yếu.

Không chỉ tăng timeout để làm giảm error count. Timeout dài hơn có thể giữ tài nguyên lâu hơn và làm overload trầm trọng.

## 18. Thiết kế fault injection cho backoff và jitter

Cần thử nhiều kiểu lỗi và số lượng client khác nhau. Một bài thử chỉ có một client không thể chứng minh jitter phân tán được retry của hàng nghìn client.

| Scenario | Fault injection | Điều cần xác minh |
|---|---|---|
| Timeout ngắn | Delay response gần timeout | Retry thành công trong deadline |
| Timeout kéo dài | Dependency không phản hồi | Attempt limit/deadline dừng đúng |
| 429 | Trả Retry-After | Client không retry sớm |
| 503 burst | Lỗi theo cửa sổ | Backoff giảm request rate |
| Network reset | Reset connection sau request | Unknown outcome được xử lý an toàn |
| Dependency flapping | Up/down liên tục | Retry không tạo tải đồng bộ |
| Nhiều client đồng thời | Cùng gây lỗi tại T0 | Jitter phân tán retry arrivals |
| Retry budget exhausted | Tạo lỗi vượt budget | Retry bị giới hạn, request mới theo policy |
| Multi-layer retry | Bật retry ở nhiều tầng | Không nhân attempt vượt budget |
| Deadline gần hết | Fault kéo dài | Không bắt đầu attempt vô ích |
| Caller cancellation | Hủy trong backoff | Sleep và attempt tiếp theo dừng |
| Queue redelivery | Consumer crash trước ACK | Dedup ngăn duplicate effect |
| Ambiguous commit | Mất response sau commit | Lookup trước retry side effect |
| Recovery burst | Dependency vừa hồi phục | Ramp-up không tạo overload trở lại |

### Test case mẫu: nhiều client retry đồng bộ

**ID:** RETRY-JITTER-CLIENT-BURST-01

**Mục tiêu:** chứng minh jitter phân tán retry arrivals và không tạo retry storm khi dependency phục hồi.

**Tiền điều kiện:**
- Có N client/worker mô phỏng.
- Cùng một workload profile và thời điểm fault.
- Có thể cấu hình no-jitter và full/equal/decorrelated jitter.
- Có metric request arrival theo time bucket.
- Có dependency sandbox và stop condition.
- Operation idempotent hoặc dùng idempotency key.

**Thực hiện:**
1. Chạy baseline không fault và ghi initial request rate.
2. Đồng thời kích hoạt fault khiến dependency trả 503 hoặc timeout.
3. Cho client retry theo policy no-jitter để tạo control run.
4. Reset môi trường và chạy candidate với jitter.
5. Giữ nguyên N, workload, base, cap, attempt limit và deadline.
6. Đo retry arrival distribution theo bucket thời gian.
7. Đo dependency CPU, queue, connection, error rate và goodput.
8. Khôi phục dependency và quan sát recovery burst.
9. Đối soát logical operation, duplicate và unresolved.
10. So sánh peak retry rate, spread, completion và resource saturation.

**Tiêu chí đạt:**
- Retry arrivals được phân tán hơn theo tiêu chí đã đặt.
- Peak retry rate không vượt capacity/budget.
- Goodput phục hồi mà không tăng duplicate.
- Deadline và attempt limit được tuân thủ.
- Dependency không bị overload lại khi phục hồi.
- Evidence ghi rõ client count, policy và workload.

## 19. Chọn và kiểm thử attempt limit

Attempt limit nên dựa trên deadline, timeout mỗi attempt, delay và chi phí dependency.

Một policy phải xác định:
- Có tính initial request vào attempt count không.
- Maximum retries.
- Timeout riêng cho mỗi attempt.
- Maximum total duration.
- Backoff base/cap.
- Jitter type.
- Retryable error list.
- Unknown outcome behavior.
- Retry budget.
- Cancellation behavior.
- Server Retry-After handling.

### Ví dụ policy minh họa

~~~yaml
dependency: inventory-api
retry:
  max_attempts: 4
  per_attempt_timeout_ms: 800
  total_deadline_ms: 5000
  backoff:
    type: exponential
    base_ms: 150
    cap_ms: 1200
    jitter: full
  retryable:
    - connection_reset
    - timeout_before_processing
    - http_429
    - http_503
  retry_budget:
    ratio: 0.10
    window_seconds: 60
  unknown_outcome:
    action: status_lookup
  idempotency:
    required_for_side_effects: true
~~~

Các giá trị chỉ là ví dụ. Tổng thời gian phải được kiểm tra với thời gian xử lý thực tế và deadline caller. Cấu hình thực tế cần có owner, metric và test coverage.

## 20. Quan sát retry policy

Không chỉ đếm retry count. Cần biết retry có cải thiện logical completion hay chỉ tăng attempt traffic.

### Metrics

- Initial request rate.
- Attempt rate.
- Retry/initial ratio.
- Retry count theo dependency và error class.
- Backoff delay distribution.
- Retry budget remaining/exhausted.
- Attempt limit reached.
- Deadline exceeded.
- Retry success rate.
- Logical operation completion/goodput.
- Duplicate/idempotency hit.
- Unknown outcome count.
- 429/Retry-After handling.
- Circuit breaker state.
- Queue age và dead-letter count.

### Log/trace

Ghi:
- Logical operation ID.
- Attempt ID và attempt number.
- Dependency và operation type.
- Error class và outcome classification.
- Config/policy version.
- Chosen backoff delay và jitter type.
- Remaining deadline.
- Retry budget decision.
- Retry-After value.
- Idempotency key reference đã redact.
- Kết quả cuối cùng và reconciliation reference.

Không dùng operation ID hoặc idempotency key làm metric label có cardinality cao. Dùng log/trace để truy vấn một operation.

### Phân biệt attempt success và logical success

Một attempt có thể thành công nhưng logical operation vẫn chưa hoàn tất nếu bước downstream thất bại. Ngược lại, attempt đầu timeout nhưng operation đã commit; status lookup có thể xác nhận logical success mà không cần retry side effect.

Báo cả:
- Attempt-level success/failure.
- Logical operation success/failure/unknown.
- Side effect count.
- End-to-end latency.
- Deadline compliance.

## 21. Tiêu chí đạt/rớt

| Nhóm | Điều kiện đạt | Điều kiện không đạt |
|---|---|---|
| Error classification | Permanent/unknown/retryable được phân biệt | Retry mù mọi exception |
| Backoff | Delay tăng theo policy và cap | Retry dồn dập hoặc delay vượt deadline |
| Jitter | Arrival được phân tán trong burst | Client đồng loạt retry |
| Attempt limit | Số lần gửi không vượt cấu hình | Operation retry vô hạn |
| Deadline | Không bắt đầu attempt vô ích sau deadline | Retry tiếp khi caller đã hết thời gian |
| Retry budget | Tổng retry nằm trong budget | Retry amplification vượt capacity |
| Idempotency | Cùng logical operation không tạo duplicate | Duplicate side effect |
| Retry-After | Tôn trọng server hint | Gửi sớm hơn thời điểm yêu cầu |
| Layer ownership | Không nhân retry qua nhiều tầng | Số attempt tăng theo tích các tầng |
| Recovery | Dependency hồi phục không bị burst quá tải | Retry storm lặp lại sau recovery |
| Observability | Attempt và logical outcome truy nguyên được | Chỉ có tổng số exception |

Một request bị từ chối sau khi hết retry budget có thể là hành vi đúng nếu response rõ và không tạo side effect. Mục tiêu không phải tối đa số lần retry thành công mà là tối đa logical completion an toàn trong giới hạn tài nguyên.

## 22. Những sai lầm thường gặp

**Retry mọi lỗi.** Validation hoặc authorization không tự hết lỗi. Phân loại outcome trước khi retry.

**Dùng exponential backoff nhưng không có jitter.** Nhiều client vẫn retry cùng thời điểm. Phân tán delay.

**Không giới hạn số lần thử.** Một dependency lỗi có thể giữ request và tài nguyên vô hạn. Đặt attempts và deadline.

**Chỉ giới hạn từng operation.** Hàng triệu operation đều có thể dùng hết attempts cùng lúc. Dùng retry budget tổng.

**Retry ở mọi tầng.** Attempt bị nhân lên nhiều lần. Chọn tầng sở hữu retry và truyền deadline.

**Retry side effect sau timeout.** Lần đầu có thể đã commit. Dùng idempotency và status lookup.

**Tạo idempotency key mới mỗi lần retry.** Server không nhận ra logical operation trùng. Giữ key ổn định.

**Bỏ qua Retry-After.** Client làm tăng throttling. Tuân thủ server hint.

**Không tính thời gian backoff vào deadline.** Operation tiếp tục sau khi caller đã bỏ cuộc. Kiểm tra remaining budget.

**Dùng attempt throughput làm success metric.** Retry nhiều có thể che goodput giảm. Đo logical completion.

**Không kiểm thử nhiều client.** Một client không bộc lộ herd behavior. Thử burst đồng thời.

**Không kiểm tra recovery burst.** Dependency vừa khỏe lại có thể bị retry dồn dập. Ramp-up và budget.

**Coi unknown outcome là retryable.** Có thể tạo duplicate. Tra cứu và reconcile trước.

## 23. Checklist thiết kế và kiểm thử backoff, jitter và giới hạn số lần thử

### Policy

- [ ] Retryable, permanent và unknown outcome được phân loại.
- [ ] Initial attempt và retry count được định nghĩa rõ.
- [ ] Exponential base và cap có lý do.
- [ ] Jitter type được chọn và kiểm chứng.
- [ ] Maximum attempts và total deadline được cấu hình.
- [ ] Per-attempt timeout nằm trong remaining budget.
- [ ] Retry budget tổng theo dependency/tenant/service được định nghĩa.
- [ ] Retry ownership giữa các tầng được xác định.
- [ ] Retry-After và rate limit được tôn trọng.
- [ ] Cancellation dừng sleep và attempt mới.

### Correctness và tải

- [ ] Side effect có idempotency key ổn định.
- [ ] Ambiguous outcome được status lookup/reconciliation.
- [ ] Retry không tạo duplicate effect.
- [ ] Circuit breaker và bulkhead phối hợp với retry.
- [ ] Queue redelivery có attempt limit và DLQ.
- [ ] Goodput được đo cùng attempt rate.
- [ ] Dependency không bị retry storm khi lỗi hoặc hồi phục.
- [ ] Deadline và business completion được phân biệt.

### Kiểm thử và evidence

- [ ] Timeout, reset, 429, 503 và dependency flapping.
- [ ] Nhiều client đồng thời với no-jitter và jitter.
- [ ] Retry budget exhaustion và attempt limit.
- [ ] Multi-layer retry amplification.
- [ ] Caller cancellation trong backoff.
- [ ] Commit response loss và unknown outcome.
- [ ] Queue redelivery và duplicate handling.
- [ ] Recovery burst và ramp-up.
- [ ] Metrics/log có attempt, operation, policy version và outcome.
- [ ] Target, actual, gap và limitation được báo cáo.

Backoff, jitter và giới hạn số lần thử giúp retry trở thành cơ chế phục hồi có kiểm soát. Khi lỗi được phân loại đúng, delay tăng dần có jitter, attempt limit và retry budget nằm trong deadline, side effect được bảo vệ bằng idempotency, và nhiều client được kiểm thử cùng lúc, hệ thống có thể vượt qua lỗi tạm thời mà không tự khuếch đại sự cố hoặc tạo dữ liệu trùng.
