# Hedged request, bản sao công việc và ngân sách hủy tác vụ dư

Hedged request là kỹ thuật gửi một bản sao của request tới replica hoặc worker khác khi lần thực thi ban đầu chậm hơn một ngưỡng đã định. Hệ thống chấp nhận kết quả hợp lệ đầu tiên, sau đó yêu cầu các bản sao còn lại dừng và giải phóng tài nguyên. Mục tiêu là giảm tail latency do một số request bị chậm bất thường, ví dụ replica bị pause GC, noisy neighbor, network jitter hoặc một partition tạm thời mất capacity.

Hedging có thể giảm thời gian chờ của caller, nhưng nó tạo thêm công việc. Trong khoảng từ lúc bản sao được gửi đến lúc cancellation thực sự có hiệu lực, nhiều replica có thể cùng thực hiện một nghiệp vụ. Request có thể đã tới server, query có thể đã chạy, connection và buffer có thể vẫn được giữ dù caller đã nhận kết quả từ bản sao khác. Vì vậy, hedging phải được thiết kế cùng deadline, idempotency, admission control, concurrency limit và cơ chế hủy có kiểm soát.

Bài học này phân biệt retry với hedging, chỉ ra khi nào có thể nhân bản công việc, cách chọn hedge delay, cách cấp budget cho bản sao và cancellation, cách xử lý kết quả đến muộn, và cách kiểm chứng rằng việc giảm latency không làm hệ thống quá tải hoặc tạo side effect trùng lặp.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích tail latency và hiện tượng straggler.
- Phân biệt retry tuần tự, hedged request, broadcast và speculative execution.
- Xác định operation nào an toàn để chạy đồng thời nhiều bản sao.
- Thiết kế idempotency và deduplication cho operation có side effect.
- Chọn hedge delay dựa trên phân bố latency và deadline.
- Giới hạn số hedge trên một operation và trên toàn service.
- Phân bổ concurrency, token, queue và byte budget cho công việc dư.
- Xác định thời điểm chọn winner và cách xử lý response lỗi đến trước.
- Hủy loser theo cách cooperative và có timeout.
- Phân biệt cancellation requested, cancellation acknowledged và task actually stopped.
- Giải phóng response body, connection, transaction, buffer và permit.
- Thiết kế cancellation grace budget và quan sát cancellation debt.
- Tránh retry/hedge amplification qua nhiều tầng.
- Kiểm thử race condition, ambiguous outcome, overload và cancellation failure.

## 1. Tail latency và straggler

Thời gian phản hồi của hệ thống phân tán thường có phân bố lệch. Phần lớn request có thể hoàn tất nhanh, nhưng một phần nhỏ mất lâu hơn nhiều do GC pause, CPU throttling, queue wait, lock contention, disk stall, network retransmission hoặc một replica đang quá tải.

Nếu caller phải chờ tất cả replica hoặc chờ một replica cụ thể, một request chậm có thể chi phối latency cuối cùng. Request hoặc task chậm bất thường này thường được gọi là straggler.

Ví dụ một service đọc dữ liệu từ một trong các replica:

| Phân vị | Latency |
|---|---:|
| p50 | 25 ms |
| p90 | 55 ms |
| p95 | 90 ms |
| p99 | 600 ms |
| p99.9 | 1.8 s |

Nếu SLO yêu cầu phần lớn request hoàn tất dưới 150 ms, nhóm request ở tail có thể làm p99 vượt SLO dù median vẫn tốt.

### Nguồn gây straggler

- GC pause hoặc allocation pressure.
- CPU throttling ở container.
- Một node chia sẻ CPU/disk với workload khác.
- Queue dài hoặc executor starvation.
- Lock contention và thread bị block.
- Network jitter, packet loss hoặc connection reset.
- Replica có cache miss hoặc cold page.
- Storage partition chậm.
- Dependency có latency không đồng đều.
- Một request đặc biệt tốn CPU, memory hoặc I/O.

Không phải mọi tail latency đều có thể giải quyết bằng hedging. Nếu mọi replica cùng chậm do dependency chung hoặc traffic vượt capacity, nhân bản request chỉ làm overload tăng lên.

## 2. Hedged request là gì?

Hedged request gửi lần gọi đầu tiên ngay lập tức. Nếu nó chưa hoàn tất sau một khoảng delay, coordinator có thể gửi một bản sao đến replica hoặc execution path khác. Khi có kết quả hợp lệ đầu tiên, coordinator chọn kết quả đó và yêu cầu các bản sao còn lại hủy.

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant H as Hedge coordinator
    participant A as Replica A
    participant B as Replica B
    C->>H: Operation + deadline
    H->>A: Initial attempt
    Note over H: Wait hedge delay
    alt A completes before delay
        A-->>H: Valid result
        H-->>C: Return result
    else A is still pending
        H->>B: Hedged copy
        B-->>H: First valid result
        H-->>C: Return winner
        H->>A: Request cancellation
        Note over A: May need time to stop and clean up
    end
~~~

Điểm quan trọng:

- Bản sao không được gửi ngay cùng thời điểm theo mặc định; nó được kích hoạt khi initial attempt vượt hedge delay.
- Hedge chỉ được dispatch nếu operation còn đủ deadline và còn budget.
- Winner là kết quả hợp lệ theo contract, không nhất thiết là response đầu tiên về nếu response đó là lỗi.
- Sau khi có winner, loser phải được yêu cầu dừng.
- Cancellation không bảo đảm server đã dừng công việc.
- Resource của loser chỉ được coi là đã giải phóng khi owner thực sự kết thúc và cleanup hoàn tất.

### Ví dụ

Caller đọc profile từ replica A. Nếu A trả lời trong 40 ms, chỉ có một request được gửi. Nếu A chưa trả lời sau 100 ms, coordinator gửi bản sao đến replica B. B trả lời sau 35 ms, caller nhận kết quả sau khoảng 135 ms tính từ lúc bắt đầu. A được yêu cầu hủy; nếu A đã hoàn thành query, nó vẫn có thể tiêu thụ CPU/DB trong một khoảng thời gian.

Hedging không làm request A nhanh hơn. Nó tạo một cơ hội độc lập để có kết quả nhanh hơn từ B.

## 3. Retry, hedging và speculative execution khác nhau

| Kỹ thuật | Thời điểm gọi thêm | Mức đồng thời | Mục đích chính |
|---|---|---|---|
| Retry tuần tự | Sau khi attempt trước lỗi hoặc timeout | Thường không đồng thời | Phục hồi lỗi tạm thời |
| Hedged request | Khi attempt trước chậm quá hedge delay | Có đồng thời | Giảm tail latency |
| Speculative execution | Khi task có dấu hiệu chậm, chạy bản sao ở worker khác | Có đồng thời | Hoàn tất task phân tán sớm hơn |
| Broadcast/fan-out | Gửi tới nhiều replica ngay từ đầu | Có đồng thời | Thu thập nhiều kết quả hoặc phục vụ quorum |
| Quorum read/write | Gửi tới nhiều node, chờ số lượng kết quả cần thiết | Có đồng thời | Đạt consistency/availability contract |

Hedging thường là một dạng speculative execution cho request. Nhưng không phải mọi speculative execution đều là hedge: hệ thống có thể chạy bản sao task ở worker khác, chạy map task dư hoặc tính trước một nhánh có xác suất được chọn.

### Hedging không phải retry nhanh

Retry tuần tự chờ attempt trước kết thúc hoặc bị xác định thất bại rồi mới gọi lại. Hedging cố ý cho phép hai attempt cùng chạy trong một khoảng thời gian để giảm tail latency. Do đó, rủi ro tài nguyên và duplicate side effect cao hơn.

### Hedging không phải quorum

Quorum cần nhiều response để thỏa điều kiện consistency. Hedging thường chỉ cần một response hợp lệ đầu tiên. Nếu nghiệp vụ cần majority, read repair hoặc version comparison, không được trả kết quả đầu tiên một cách mù quáng.

## 4. Khi nào hedging có ích?

Hedging phù hợp khi:

- Có nhiều replica hoặc worker độc lập có thể xử lý cùng operation.
- Latency có tail dài nhưng phần lớn replica vẫn khỏe.
- Request là read-only hoặc có semantics idempotent/deduplicated.
- Một replica chậm không đồng nghĩa toàn bộ dependency chậm.
- Caller còn deadline đủ cho một bản sao hữu ích.
- Hệ thống có capacity headroom để xử lý một tỷ lệ hedge nhỏ.
- Cancellation có khả năng truyền tới server/worker và giải phóng resource.
- Có thể chọn bản sao ở failure domain khác để giảm tương quan.

Ví dụ phù hợp:

- Read-only lookup trên các replica có dữ liệu nhất quán theo contract.
- Đọc object từ một trong nhiều storage replica.
- Tính toán thuần túy, deterministic trên worker khác.
- Truy vấn cache hoặc search replica có semantics chấp nhận được.
- Map task dài có thể chạy lại độc lập, với output được commit một lần.

### Khi nào không nên hedge?

- Dependency chung đang overload.
- Tất cả replica cùng phụ thuộc một database hoặc một partition đang chậm.
- Operation tạo side effect và không có deduplication.
- Caller gần hết deadline.
- Bản sao sẽ cạnh tranh cùng lock, hot key hoặc pool.
- Không thể hủy hoặc giới hạn work sau khi caller đã nhận kết quả.
- Chi phí mỗi request rất cao so với lợi ích tail latency.
- Traffic đã vượt capacity hoặc circuit breaker đang Open.
- Replica có consistency khác nhau mà không có version validation.

Hedging là một biện pháp tối ưu tail latency khi hệ thống còn headroom. Nó không phải công cụ chữa overload.

## 5. Chọn operation có thể chạy bản sao

Trước khi triển khai, phân loại operation:

| Operation | Khả năng hedge | Điều kiện |
|---|---|---|
| GET/read-only | Thường phù hợp | Replica semantics và freshness rõ |
| Pure computation | Phù hợp | Deterministic hoặc output có thể chọn một |
| Search query | Có thể phù hợp | Query không tạo side effect, bounded cost |
| Cache lookup | Có thể phù hợp | Không tạo stampede hoặc unbounded refresh |
| PUT trạng thái xác định | Có điều kiện | Idempotency/deduplication và concurrency semantics |
| POST tạo resource | Rủi ro cao | Idempotency key và server-side deduplication |
| Payment/transfer | Không hedge mù quáng | Một side effect owner, durable deduplication |
| Consume message | Có điều kiện | Idempotent consumer, lease/fencing và commit một lần |
| Transaction nhiều bước | Thường không phù hợp | Cần orchestration và deduplication end-to-end |

### Read-only không có nghĩa không có side effect

Một GET có thể cập nhật last-access timestamp, analytics, cache hoặc billing. Một query đọc có thể kích hoạt cache fill và làm nhiều replica cùng tải backend. Kiểm tra side effect thực tế của toàn bộ call path.

### Replica phải độc lập đủ mức

Nếu A và B đều gửi query tới cùng database primary, hedging có thể làm primary nhận hai query thay vì một. Nếu mục tiêu là giảm tail do database primary, bản sao trên replica khác hoặc read path khác mới có cơ hội độc lập. Vẽ dependency graph trước khi chọn hedge target.

## 6. Idempotency và deduplication

Với operation có side effect, các bản sao có thể cùng chạy. Nếu không có deduplication, hai request có thể tạo hai order, gửi hai email hoặc trừ tiền hai lần.

### Idempotency key

Caller tạo một key ổn định cho một business operation và dùng cùng key cho initial attempt, mọi hedge và mọi retry. Server lưu key với trạng thái/kết quả trong storage có unique constraint hoặc cơ chế atomic tương đương.

- Key phải được tạo một lần ở operation boundary.
- Mọi bản sao phải mang cùng key.
- Payload khác nhau với cùng key phải bị từ chối conflict.
- Server phải xử lý hai request đến đồng thời với cùng key.
- Request trùng phải nhận lại kết quả hoặc trạng thái operation đã có.
- Record phải sống đủ lâu bao phủ cửa sổ retry/hedge và redelivery.

Không tạo key riêng cho mỗi hedge. Làm vậy biến các bản sao thành những operation độc lập.

### Atomic claim

Một pattern phổ biến là tạo record với unique key trước khi thực hiện side effect. Một attempt giành quyền xử lý; attempt khác đọc trạng thái đang chạy hoặc kết quả đã hoàn tất.

Không chỉ kiểm tra key rồi mới insert theo hai bước rời rạc. Hai request đồng thời có thể cùng thấy key chưa tồn tại và cùng thực hiện side effect. Claim phải atomic hoặc được bảo vệ bằng unique constraint/transaction.

### Fencing và lease

Với task dài có lease, một worker cũ có thể tiếp tục chạy sau khi lease hết và worker mới đã nhận task. Dùng fencing token hoặc version tăng đơn điệu để chỉ owner mới nhất được commit. Cancellation cũ không thay thế fencing vì worker cũ có thể bỏ qua cancellation.

## 7. Kết quả đầu tiên hay kết quả đầu tiên hợp lệ?

Coordinator cần một quy tắc winner rõ ràng.

Các lựa chọn:

- First successful response: chọn response thành công đầu tiên.
- First response meeting validation: chọn kết quả đầu tiên vượt kiểm tra schema/version/authorization.
- Quorum/consistency rule: chờ số response hoặc version condition theo contract.
- Highest version: có thể phải chờ hoặc so sánh nhiều response, do đó không còn là first-wins đơn giản.

Không chọn response lỗi đầu tiên rồi hủy các bản sao có thể thành công. Nếu attempt A trả 503 sau 30 ms trong khi B đang chạy, coordinator thường nên tiếp tục chờ B trong deadline, nếu lỗi A không phải lỗi terminal của toàn operation.

### Validate trước khi công bố winner

Kiểm tra:

- Response status theo API contract.
- Schema và required fields.
- Version/epoch hoặc freshness.
- Tenant và authorization context.
- Operation key/correlation.
- Payload size limit.
- Integrity/checksum nếu cần.

Không để replica cũ thắng chỉ vì nó phản hồi nhanh hơn. Với dữ liệu có version, có thể yêu cầu version tối thiểu hoặc consistency token từ caller.

### Lỗi terminal và lỗi retryable

Một lỗi validation, permission hoặc malformed request thường terminal. Lỗi transport/temporary unavailable có thể cho phép tiếp tục chờ bản sao khác. Phân loại phải theo contract, không chỉ theo exception class chung.

## 8. Hedge delay: khi nào gửi bản sao?

Hedge delay quyết định thời điểm initial attempt được coi là chậm đủ để gửi bản sao.

Nếu delay quá thấp:

- Nhiều request bình thường cũng tạo hedge.
- Backend nhận tải gần gấp đôi.
- Cancellation tăng.
- Connection pool và queue có thể bão hòa.

Nếu delay quá cao:

- Hedge được gửi khi deadline gần hết.
- Bản sao không đủ thời gian hoàn tất.
- Latency benefit thấp.
- Resource vẫn bị tiêu thụ nhưng caller không được lợi.

### Dựa trên latency distribution

Một điểm bắt đầu là chọn delay quanh một percentile cao của latency khỏe mạnh, ví dụ p95 hoặc một ngưỡng được suy ra từ SLO. Không dùng một giá trị cố định mãi mãi nếu workload thay đổi đáng kể.

Quy trình:

1. Đo latency end-to-end và latency theo replica.
2. Tách thời gian queue wait, connection acquire, network và execution.
3. Xác định tail do straggler chứ không phải overload chung.
4. Chọn delay sao cho chỉ một tỷ lệ nhỏ initial attempts được hedge.
5. Chạy thử ở traffic thấp và quan sát hedge rate/cancel rate.
6. Điều chỉnh theo deadline và resource budget.
7. Giữ giới hạn tối đa để adaptive delay không dao động.

### Ví dụ

Giả sử latency khỏe mạnh:

- p50 = 25 ms.
- p90 = 55 ms.
- p95 = 90 ms.
- p99 = 600 ms.

Hedge delay ban đầu có thể thử quanh 90–120 ms, sau đó đánh giá p99 và hedge rate. Đây chỉ là ví dụ. Nếu operation có deadline 150 ms, delay 120 ms có thể quá muộn vì bản sao còn quá ít thời gian để hoàn tất.

### Điều kiện deadline

\[
remainingDeadline > hedgeDelay + minAttemptBudget + cleanupReserve
\]

Trong đó minAttemptBudget là thời gian tối thiểu hợp lý để bản sao có cơ hội trả kết quả. Nếu không còn đủ, dừng operation hoặc trả kết quả/error theo contract.

### Adaptive delay

Có thể điều chỉnh delay theo rolling latency percentile hoặc service class. Nhưng:

- Dùng cửa sổ đủ ổn định.
- Giới hạn min/max delay.
- Không để một burst lỗi làm delay nhảy loạn.
- Dùng cùng policy theo dependency/workload class.
- Không giảm delay khi backend đang overload.
- Đo tác động của policy version trước khi rollout rộng.

Adaptive delay không thay thế hedge budget.

## 9. Hedge budget theo operation và toàn service

Mỗi request cần giới hạn số bản sao. Toàn service cần budget chung để không cho mọi request cùng hedge khi tail tăng.

Một policy có thể gồm:

| Budget | Ý nghĩa |
|---|---|
| maxAttempts | Tổng attempt, gồm initial attempt |
| maxHedgesPerOperation | Số bản sao phụ tối đa cho một operation |
| hedgeDelay | Thời gian chờ trước khi gửi bản sao |
| maxInFlightHedges | Số hedge đang chạy cùng lúc |
| hedgeRateBudget | Tỷ lệ hoặc tốc độ hedge trên toàn service |
| perDependencyBudget | Budget riêng cho dependency |
| perTenantBudget | Hạn mức theo tenant/workload |
| maxHedgeBytes | Giới hạn payload/response được nhân bản |
| deadline | Thời điểm cuối operation |
| cancellationGrace | Thời gian dành cho loser dừng và cleanup |

Initial attempt không tiêu thụ hedge token. Mỗi hedge được admission phải tiêu thụ token trước khi dispatch hoặc reserve token atomically để tránh hai scheduler cùng dùng một token.

### Token bucket cho hedge

Ví dụ một service có 10.000 initial requests/giây và hedge budget tối đa 1% traffic:

\[
HedgeRateLimit = 10{,}000 \times 0.01 = 100\ hedges/second
\]

Nếu 500 request cùng vượt hedge delay, chỉ những hedge được admission theo token budget mới được dispatch; phần còn lại tiếp tục chờ initial attempt, trả lỗi theo deadline hoặc dùng policy khác. Không tự động đẩy tất cả vào một queue chờ token refill.

Ví dụ 1% chỉ là điểm khởi đầu. Tỷ lệ thực tế phụ thuộc headroom, cost per attempt, dependency capacity và lợi ích p99.

### Per-dependency budget

Một dependency có thể chậm trong khi dependency khác khỏe. Budget riêng ngăn một nhóm hedge tiêu thụ hết quota toàn service. Với nhiều replica ứng dụng, bucket local có thể cộng dồn theo số instance; cluster-level limit cần quota phân phối hoặc chia quota theo replica.

### Per-tenant fairness

Không để một tenant có request chậm tiêu thụ hết hedge budget. Áp dụng quota/fair scheduling theo tenant hoặc workload class với cardinality được kiểm soát.

## 10. Cancellation budget là gì?

Cancellation budget là policy ứng dụng định nghĩa để giới hạn công sức và thời gian dành cho việc dừng các bản sao không còn cần thiết. Đây không phải một API chuẩn thống nhất của JVM hay Java concurrency library. Hệ thống cần quy định rõ các thành phần của nó.

Một cancellation budget thực tế có thể bao gồm:

- **Fan-out limit:** tối đa bao nhiêu loser được yêu cầu hủy cho một operation.
- **In-flight cancellation limit:** số cancellation đang được xử lý đồng thời.
- **Grace period:** thời gian chờ task dừng hợp tác sau khi nhận tín hiệu.
- **Cleanup reserve:** thời gian còn lại để đóng response, rollback và trả permit.
- **Cancellation propagation budget:** số hop/child operation được yêu cầu dừng.
- **Outstanding loser cap:** số task dư vẫn còn chạy sau khi caller đã nhận winner.

Với một hedge bổ sung, thường có tối đa một loser cần hủy. Với nhiều speculative copy hoặc fan-out, có thể có nhiều loser. Budget giúp tránh tạo hàng loạt cancellation task làm scheduler/executor quá tải.

### Không coi cancellation request là cancellation hoàn tất

Phân biệt ba mốc:

1. **Cancellation requested:** coordinator đã gửi tín hiệu hủy.
2. **Cancellation acknowledged:** API hoặc remote peer xác nhận đã nhận yêu cầu.
3. **Task terminated and cleaned:** worker thực sự ngừng sử dụng resource và cleanup hoàn tất.

Một future chuyển sang trạng thái cancelled không chứng minh remote query đã dừng. Một HTTP request bị client cancel không bảo đảm server đã ngừng xử lý. Theo dõi task termination và resource release riêng.

### Budget không thể ép một hệ thống không hợp tác dừng ngay

Nếu driver, native call hoặc remote server không hỗ trợ cancellation, caller không thể bảo đảm work dừng đúng hạn. Khi đó cần timeout phía server, database statement timeout, query kill/lease/fencing hoặc giới hạn concurrency để bảo vệ capacity. Không giải phóng permit giả khi task vẫn chạy.

## 11. Vòng đời của winner và loser

~~~mermaid
flowchart TD
    A[Start primary attempt] --> B{Primary finished before delay?}
    B -- Yes, valid --> W[Publish winner]
    B -- No --> C{Hedge budget and deadline available?}
    C -- No --> D[Continue primary]
    C -- Yes --> E[Dispatch hedge]
    E --> F{A valid result arrives?}
    F -- Yes --> W
    F -- No, retryable failure --> G[Wait for other attempt]
    G --> F
    W --> H[Request cancellation of losers]
    H --> I[Wait within cancellation grace]
    I --> J[Close bodies and release resources]
    J --> K[Record cancellation outcome]
    D --> F
~~~

Coordinator cần xử lý các race:

- Primary hoàn tất đúng lúc scheduler chuẩn bị dispatch hedge.
- Hai response thành công đến gần như đồng thời.
- Response lỗi đến trước response thành công.
- Caller cancel đúng lúc có winner.
- Deadline hết trong khi cancellation đang chạy.
- Loser không phản hồi cancellation.
- Cleanup ném exception.
- Hedge executor từ chối task vì queue đầy.

Dùng một state machine/atomic completion gate để chỉ publish một winner. Mọi attempt vẫn phải tự cleanup trong finally/close scope của chính nó.

### Caller hủy hoặc deadline hết trước khi có winner

Nếu caller hủy operation hoặc deadline hết trước khi có kết quả hợp lệ:

1. Chuyển operation sang trạng thái terminal bằng một atomic state transition.
2. Hủy hedge timer để không dispatch thêm bản sao.
3. Gửi cancellation tới mọi attempt đã được dispatch.
4. Propagate cancellation tới HTTP call, statement, worker và child task.
5. Mỗi attempt tự đóng resource và release permit khi thực sự kết thúc.
6. Ghi nhận attempt nào đã dừng, attempt nào còn chạy sau grace period.

Race giữa caller cancellation và winner phải có một quy tắc duy nhất. Nếu cancellation thắng atomic transition trước, response đến muộn không được publish. Nếu winner đã được chốt trước, caller result có thể đã hoàn tất; các attempt còn lại vẫn phải được cleanup. Không cho callback đến muộn đổi operation từ terminal trở lại active.

### Không hủy attempt trước khi winner được chốt

Nếu coordinator thấy một response tạm thời lỗi, không được coi nó là winner terminal rồi hủy các attempt còn lại nếu policy cho phép tiếp tục. Chỉ sau khi có kết quả hợp lệ hoặc operation terminal mới hủy loser.

### Response đến muộn

Response loser đến sau winner phải bị bỏ qua ở tầng kết quả, nhưng body/stream vẫn phải được đóng. Không deserialize hoặc giữ payload lớn nếu operation đã hoàn tất và không cần kết quả đó.

## 12. Cancellation phải truyền tới nơi tiêu thụ resource

Một operation thường có nhiều child work:

- HTTP request tới downstream.
- JDBC query/transaction.
- Executor task.
- Stream hoặc response body.
- Native computation.
- Message delivery.
- Cache refresh.

Khi coordinator hủy loser, tín hiệu phải được truyền tới child operation theo đúng API. Chỉ cancel wrapper Future có thể không dừng query hoặc socket.

### Cooperative cancellation

Task kiểm tra cancellation token ở các điểm an toàn:

- Trước khi bắt đầu phase mới.
- Trước khi acquire connection hoặc semaphore.
- Trong vòng lặp tính toán theo chunk.
- Trước khi ghi side effect.
- Trước khi enqueue child task.
- Sau khi I/O hoàn tất và trước khi tiếp tục xử lý.

Không kiểm tra token ở mọi instruction nếu overhead cao; chọn checkpoint phù hợp với thời gian và semantics.

### Interruption trong Java

Thread interrupt là tín hiệu hợp tác. Một số blocking method ném InterruptedException; một số I/O/driver không phản ứng như mong đợi. Không nuốt InterruptedException rồi tiếp tục chạy.

Nếu method không thể propagate interruption, khôi phục interrupt status bằng Thread.currentThread().interrupt() và dừng theo contract. Không coi interruption là lỗi retryable thông thường.

### Remote cancellation

Dùng deadline/cancellation metadata trong RPC nếu framework hỗ trợ. Server cần:

- Nhận cancellation/deadline.
- Dừng child task có thể dừng.
- Hủy query/statement theo driver.
- Đóng stream/response.
- Không commit side effect sau khi operation đã mất quyền sở hữu.
- Ghi nhận cancellation latency.

Không dựa vào việc client đóng TCP connection để suy ra server chắc chắn dừng công việc.

## 13. Hủy task trong Java concurrency

### Future.cancel

Future.cancel(true) yêu cầu hủy task và có thể interrupt thread đang chạy. Nó không bảo đảm code dừng nếu task không kiểm tra interrupt hoặc đang ở native call không interruptible.

Future.cancel(false) không interrupt task đang chạy; nó có thể ngăn task chưa bắt đầu chạy tùy trạng thái future.

### CompletableFuture.cancel

CompletableFuture.cancel() làm future chuyển sang trạng thái cancelled theo semantics của CompletableFuture. Nó không tự động bảo đảm underlying computation hoặc remote operation đã dừng. Cần giữ handle tới HTTP call, database statement hoặc child task để gửi cancellation thực sự.

### Structured concurrency

Structured concurrency giúp nhóm child task vào một scope có lifecycle rõ, propagate cancellation và đợi child hoàn tất theo contract của API/version. API cụ thể phụ thuộc JDK preview/final version và framework; kiểm tra version trước khi dùng. Dù có task scope, remote service vẫn phải hỗ trợ cancellation để dừng work ở server.

## 14. Java: coordinator dạng pseudocode

Ví dụ dưới đây mô tả thuật toán, không phải một implementation drop-in. Mỗi AttemptHandle sở hữu future, cancellation hook và cleanup; coordinator chọn một kết quả hợp lệ và cancel các loser.

~~~java
final class HedgeCoordinator<T> {
    private final AtomicBoolean winnerChosen = new AtomicBoolean();

    void onAttemptResult(
            AttemptHandle<T> completed,
            List<AttemptHandle<T>> allAttempts,
            CompletableFuture<T> callerResult) {

        completed.result().whenComplete((value, error) -> {
            if (error == null && isValid(value)) {
                if (winnerChosen.compareAndSet(false, true)) {
                    callerResult.complete(value);
                    cancelLosers(completed, allAttempts);
                } else {
                    completed.closeLateResult();
                }
            } else {
                completed.recordFailure(error);
                completeFailureIfAllAttemptsEnded(allAttempts, callerResult);
            }
        });
    }
}
~~~

Các helper như cancelLosers, closeLateResult và completeFailureIfAllAttemptsEnded phải được triển khai theo resource ownership thật. Không gọi completeFailureIfAllAttemptsEnded chỉ dựa trên số callback nếu attempt đang ở trạng thái scheduled hoặc cancellation chưa hoàn tất.

### Trình tự dispatch

1. Tạo operation context với deadline, idempotency key và cancellation token.
2. Acquire initial-attempt capacity.
3. Dispatch primary.
4. Schedule hedge timer không giữ worker thread.
5. Khi timer chạy, kiểm tra primary còn pending, caller chưa cancel và deadline còn đủ.
6. Reserve hedge token và in-flight permit atomically.
7. Chọn replica khác failure domain nếu có.
8. Dispatch hedge.
9. Chọn winner theo validation rule.
10. Gửi cancellation tới loser và chờ grace period.
11. Mỗi attempt cleanup và release permit khi thực sự kết thúc.
12. Ghi metrics về hedge/cancel outcome.

## 15. Java: dùng CompletableFuture và scheduler

Một cấu trúc khái niệm:

~~~java
CompletableFuture<Response> primary = callAsync(replicaA, request);

ScheduledFuture<?> hedgeTimer = scheduler.schedule(() -> {
    if (!primary.isDone()
            && !operationContext.isCancelled()
            && operationContext.hasRemainingForHedge()) {
        tryDispatchHedge(replicaB, request, operationContext);
    }
}, hedgeDelay.toNanos(), TimeUnit.NANOSECONDS);

primary.whenComplete((value, error) -> {
    if (isValid(value)) {
        hedgeTimer.cancel(false);
        publishWinner(value);
        cancelOtherAttempts();
    }
});
~~~

Đoạn này chỉ minh họa điều kiện dispatch. Cần xử lý các trường hợp:

- Primary lỗi nhưng hedge vẫn có thể thành công.
- Primary hoàn tất giữa kiểm tra isDone() và dispatch hedge.
- Caller cancellation và deadline.
- Hedge executor rejection.
- Response body/stream cleanup.
- Nhiều attempt thành công đồng thời.
- Permit release chỉ khi attempt đã kết thúc thật.

Dùng atomic state hoặc synchronized coordinator để chống race. Không dùng CompletableFuture.anyOf() như quy tắc first-success nếu future lỗi có thể hoàn tất trước future thành công; anyOf chỉ chọn completion đầu tiên, không hiểu success semantics.

## 16. HTTP client và response body

Với HTTP client, cancellation và resource cleanup phụ thuộc body handler và client implementation.

### Body đã được đọc hoàn toàn

Nếu dùng body handler trả byte array hoặc object đã decode, client thường đã đọc response body trước khi future hoàn tất. Tuy nhiên, payload có thể lớn và hai hedge cùng tải payload gây memory/network amplification.

Giới hạn response bytes và tránh decode bản sao dư nếu đã có winner.

### Streaming body

Nếu body là InputStream hoặc stream publisher:

- Đóng stream khi attempt thua.
- Cancel subscription khi không cần nhận thêm data.
- Không giữ stream trong coordinator sau khi caller nhận winner.
- Đảm bảo body close trả connection về pool theo contract client.
- Không giả định future cancellation tự đóng mọi body trong mọi client.

### HTTP/2

HTTP/2 multiplex nhiều stream trên một connection, nhưng cancel một stream không có nghĩa server đã dừng computation ngay. Connection có thể tiếp tục phục vụ các stream khác. Server phải nhận reset/cancellation và propagate tới backend work.

## 17. Hedging và database query

Database hedge thường khó hơn HTTP read vì hai query có thể cạnh tranh cùng database capacity.

Có thể cân nhắc khi:

- Có read replica độc lập.
- Query read-only và deterministic theo consistency token.
- Replica có capacity riêng.
- Có statement timeout và query cancellation.
- Kết quả có version/freshness validation.

Tránh hedge khi cả hai query cùng chạy trên một primary đang overloaded. Hai query giống nhau có thể làm CPU, buffer pool, I/O và connection usage tăng gấp đôi.

### JDBC cancellation

Statement.cancel() là yêu cầu hủy tới driver/database; mức độ hỗ trợ và thời gian phản hồi phụ thuộc driver và server. Kết hợp query timeout, transaction rollback và close Statement/ResultSet/Connection. Không trả connection về pool khi query vẫn đang sử dụng connection theo contract của driver.

### Đừng giữ transaction qua hedge wait

Nếu attempt mở transaction rồi chờ hedge delay hoặc chờ replica khác, nó có thể giữ connection và lock. Mỗi attempt cần scope transaction riêng, ngắn, và không giữ connection chỉ để chờ kết quả từ attempt khác.

## 18. Speculative execution cho task queue và worker

Với task queue, speculative execution có thể chạy bản sao task trên worker khác khi task gốc vượt thời gian dự kiến.

Cần quản lý:

- Task ID ổn định.
- Attempt ID riêng cho mỗi worker.
- Lease/visibility timeout.
- Fencing token hoặc owner version.
- Output staging.
- Atomic winner commit.
- Cancellation và cleanup.
- Retry/delivery count.
- Maximum task age.

### Không để hai worker commit cùng output

Mỗi worker có thể ghi kết quả vào staging riêng. Coordinator hoặc storage layer chỉ chấp nhận một commit có fencing token hợp lệ. Worker thua phải dừng và xóa staging resource của nó.

Nếu task gửi email hoặc gọi payment, output staging không đủ để ngăn side effect. Cần idempotency key/deduplication ở service thực hiện side effect.

### Lease expiry không chứng minh worker cũ đã chết

Worker cũ có thể bị pause GC hoặc network partition rồi tiếp tục sau khi lease hết. Worker mới nhận task trong khi worker cũ vẫn chạy. Fencing token ở nơi commit là cách bảo vệ ownership; cancellation chỉ là tối ưu resource.

## 19. Hedging có thể gây overload cascade

Một request có thể tạo thêm một request, nhưng nếu tail latency tăng do overload, hedge rate có thể tăng đúng lúc backend đang yếu nhất.

~~~mermaid
flowchart TD
    A[Replica latency rises] --> B[More requests exceed hedge delay]
    B --> C[More hedge copies admitted]
    C --> D[Backend concurrency and queue rise]
    D --> E[Latency rises further]
    E --> B
~~~

### Tín hiệu cần dừng hedging

- Dependency CPU/queue/pool pending vượt threshold.
- Error rate hoặc 429/503 tăng.
- Circuit breaker mở.
- Shared hedge budget cạn.
- In-flight hedge vượt limit.
- Caller deadline không còn đủ.
- Cancellation debt tăng.
- Replica health không còn khác biệt.

Khi backend overload, giảm hoặc tắt hedging. Có thể tiếp tục phục vụ initial attempts theo admission policy, nhưng không nhân bản thêm công việc.

### Hedge chỉ giúp khi latency có tính độc lập

Nếu A chậm vì node riêng, B khỏe thì hedge hữu ích. Nếu A và B cùng chậm vì database chung, hedge chỉ nhân query vào database đó. Phân tích failure domain và dependency graph trước khi bật.

## 20. Giới hạn concurrency và resource cho bản sao

Hedge phải đi qua admission control riêng hoặc shared capacity controller.

Các giới hạn nên có:

- Max in-flight hedge theo service.
- Max in-flight hedge theo dependency.
- Max hedge per tenant.
- Max hedge per operation.
- Max response/request bytes.
- Max queue depth cho hedge dispatch.
- Max cancellation work đồng thời.
- Max age của speculative task.

### Không dùng toàn bộ core capacity cho hedge

Có thể dùng bulkhead riêng cho hedge hoặc dành một tỷ lệ nhỏ capacity cho speculative work. Tuy nhiên, pool riêng vẫn phải tính vào tổng backend capacity. Một hedge pool có 20 slot không có nghĩa database chịu thêm 20 connection.

### Permit lifecycle

- Acquire hedge permit trước dispatch.
- Nếu dispatch bị reject, trả permit ngay.
- Nếu task chạy, giữ permit đến khi task thực sự kết thúc.
- Khi cancellation được yêu cầu nhưng task vẫn chạy, chưa release permit.
- Cleanup phải release đúng một lần.
- Không giữ permit trong lúc chờ hedge delay.

Dùng tryAcquire hoặc admission không blocking nếu deadline ngắn. Chờ permit quá lâu có thể làm hedge vô ích.

## 21. Deadline và timeout cho mọi bản sao

Mọi attempt dùng chung deadline của operation. Không reset timeout cho từng bản sao.

Nếu caller có deadline 500 ms, primary đã dùng 300 ms và hedge delay là 100 ms, hedge chỉ còn tối đa 100 ms trừ cleanup reserve. Nếu không đủ cho một attempt hữu ích, không dispatch.

Mỗi attempt có thể có timeout riêng:

\[
attemptTimeout = \min(configuredAttemptTimeout,\ remainingDeadline - cleanupReserve)
\]

Hedge delay cũng tiêu thụ deadline. Cancellation grace period phải được tính trong lifecycle; nếu caller đã nhận winner, cleanup có thể tiếp tục sau response theo policy, nhưng service phải giới hạn outstanding loser và không bỏ mặc resource.

### Deadline truyền tới downstream

Gửi remaining deadline hoặc timeout budget xuống service/DB/client theo protocol. Không gửi System.nanoTime() giữa process. Mỗi process dựng monotonic deadline local từ remaining duration hoặc protocol deadline.

Nếu downstream không hỗ trợ deadline/cancellation, coi attempt có thể tiếp tục chạy sau khi caller timeout và giới hạn concurrency accordingly.

## 22. Cancellation grace period và cleanup reserve

Cancellation cần thời gian. Sau khi winner được chọn:

1. Gửi cancellation tới loser.
2. Chờ acknowledgment hoặc task termination trong grace period.
3. Cho phép cleanup hoàn tất trong cleanup reserve.
4. Nếu quá grace, đánh dấu cancellation timeout/debt.
5. Giữ permit/resource accounting cho task còn chạy.
6. Kích hoạt circuit breaker/disable hedging nếu loser không dừng lặp lại.

Không chờ vô hạn vì caller đã có kết quả. Nhưng cũng không giả vờ resource đã được giải phóng.

### Cancellation grace khác với operation deadline

Caller deadline quyết định khi nào operation không còn hữu ích với caller. Cancellation grace quyết định hệ thống dành bao lâu để loser dừng hợp tác và cleanup. Có thể caller đã nhận winner trong khi cleanup vẫn chạy, nhưng số loser và thời gian tồn tại phải có giới hạn.

### Cleanup reserve

Dành thời gian/CPU cho:

- Close response body.
- Cancel HTTP request/subscription.
- Cancel database statement.
- Rollback transaction nếu cần.
- Close stream/file.
- Release semaphore/connection lease.
- Xóa temporary output.
- Emit final metrics/trace.

Không dùng cùng thread đang bị block ở loser để thực hiện mọi cleanup nếu điều đó có thể gây starvation. Dùng cancellation executor nhỏ, bounded và có rejection policy rõ.

## 23. Cancellation debt và resource accounting

Cancellation debt là công việc dư vẫn đang chạy hoặc chưa cleanup xong sau khi coordinator đã yêu cầu hủy. Đây là khái niệm vận hành hữu ích, không phải API chuẩn của Java.

Theo dõi:

- Number of losers still running after winner.
- Age của loser lâu nhất.
- Cancellation requested/acknowledged/terminated count.
- Cancellation latency p50/p95/p99.
- Bytes/connection/permit còn giữ bởi loser.
- Cancellation timeout/rejection.
- Remote cancellation propagation failure.

### Debt phải được phản ánh trong capacity

Nếu service cho phép tối đa 100 hedge đồng thời và mỗi loser vẫn giữ DB connection 1 giây sau cancellation, resource demand vẫn có thể cao dù caller đã nhận kết quả.

Không tính loser đã cancel vào capacity-free ngay khi future chuyển cancelled. Capacity được trả khi owner thực tế hoàn tất.

### Debt vượt ngưỡng

- Giảm hedge rate hoặc tắt hedging.
- Giảm max in-flight hedge.
- Kiểm tra client/server cancellation support.
- Rút ngắn downstream query timeout nếu an toàn.
- Tăng observability cho cancellation path.
- Cách ly workload không phản hồi cancellation.
- Sửa leak hoặc blocking operation trước khi bật lại.

## 24. Retry và hedging ở nhiều tầng

Nếu gateway, service A và service B đều hedge cùng một request, số bản sao có thể nhân lên theo tích số attempt tối đa.

\[
MaxCalls = \prod_{i=1}^{k} MaxAttempts_i
\]

Nếu ba tầng đều cho phép tối đa hai attempts, một request đầu vào có thể tạo tới tám downstream calls trong trường hợp tất cả tầng nhân bản độc lập.

### Chọn hedge owner

- Chọn một tầng có đủ thông tin về deadline và replica để điều phối.
- Tắt hedge ở tầng trung gian nếu outer layer đã quản lý duplicate work.
- Nếu nhiều tầng cần hedging, chia shared budget và giới hạn tổng fan-out.
- Propagate operation ID, attempt metadata và deadline.
- Tránh mỗi service reset maxAttempts hoặc hedge delay độc lập.

Không tin metadata attempt do client tùy ý gửi để quyết định quota hoặc quyền truy cập. Xác thực/giới hạn metadata và dùng internal context.

## 25. Kết hợp với circuit breaker và retry budget

| Cơ chế | Vai trò trong hedging |
|---|---|
| Deadline | Giới hạn tổng thời gian operation |
| Retry budget | Giới hạn call tuần tự phát sinh thêm |
| Hedge budget | Giới hạn bản sao chạy đồng thời |
| Cancellation budget | Giới hạn công sức/thời gian dừng loser |
| Bulkhead | Giới hạn concurrency/resource theo dependency |
| Circuit breaker | Ngừng gửi tới dependency unhealthy |
| Rate limiter | Giới hạn request rate |
| Load shedding | Từ chối công việc không còn capacity |

Circuit breaker đang Open thì không dispatch hedge tới dependency đó. Half-Open chỉ cho probe có giới hạn; không để mọi request đồng loạt hedge vào probe. Retry token và hedge token nên có accounting riêng để phân biệt loại traffic phát sinh.

## 26. Ví dụ cấu hình policy

~~~yaml
hedging:
  enabled: true
  maxHedgesPerOperation: 1
  hedgeDelay: 120ms
  minAttemptBudget: 100ms
  cleanupReserve: 50ms
  cancellationGrace: 200ms
  maxInFlightHedges: 40
  hedgeBudget:
    ratio: 0.01
    burst: 10
  cancellation:
    maxInFlight: 20
    maxOutstandingLosers: 10
  dependencies:
    profile-read:
      enabled: true
      maxHedgesPerOperation: 1
      targets: [replica-a, replica-b]
    payment-write:
      enabled: false
~~~

Đây là cấu hình minh họa, không phải schema chuẩn. Cần validate:

- maxHedgesPerOperation >= 0.
- hedgeDelay và grace period không âm.
- minAttemptBudget và cleanupReserve hợp lệ.
- maxInFlightHedges và cancellation limits hữu hạn.
- Ratio nằm trong miền cấu hình được phép.
- Target replicas thuộc cùng consistency contract.
- Operation có idempotency/deduplication nếu có side effect.
- Payment/write path không được bật hedge chỉ vì cấu hình chung.

Cấu hình cần có kill switch để tắt hedging nhanh khi overload.

## 27. Ví dụ tính tải phát sinh

Giả sử service nhận 5.000 initial requests/giây. Có 2% request vượt hedge delay và shared budget cho phép tối đa 1% hedge traffic.

- Số request vượt delay: 100/giây.
- Hedge budget tối đa: 50/giây.
- Số hedge được admission tối đa: 50/giây.
- Initial traffic vẫn là 5.000/giây.
- Total dispatched attempts tối đa trong cửa sổ đó xấp xỉ 5.050/giây, chưa tính retries khác.

Nếu mỗi hedge giữ một connection thêm 300 ms sau cancellation, trung bình có thể có khoảng 15 loser connection-equivalents còn tồn tại đồng thời theo Little's Law, giả sử tỷ lệ và thời gian ổn định. Đây là ước lượng tải, không phải bảo đảm; tail cancellation có thể làm số đồng thời cao hơn nhiều.

Hãy đo thời gian từ cancel request tới actual termination thay vì chỉ dùng thời gian caller nhận winner.

## 28. Observability cho hedged execution

Theo dõi theo dependency và operation class:

### Request/attempt

- Initial attempts.
- Hedge attempts launched.
- Hedge attempts admitted/rejected.
- Attempts per operation.
- Winner source (primary/hedge).
- First valid response latency.
- Primary latency khi hedge được kích hoạt.
- Operation end-to-end latency.
- Hedge delay distribution.

### Cancellation

- Cancellation requested.
- Cancellation acknowledged.
- Loser terminated.
- Cancellation timeout.
- Cleanup failure.
- Outstanding loser count/age.
- Cancellation grace consumed.
- Resource held after winner.

### Resource

- In-flight initial and hedge attempts.
- Hedge executor active/queue/rejection.
- DB/HTTP pool active/pending.
- Bytes sent/received by duplicate attempts.
- CPU and allocation per operation.
- Socket and stream count.
- Retry/hedge token balance.

### Outcome

- p50/p95/p99 before and after hedging.
- Success/error rate.
- Duplicate side effect prevented count.
- Stale/version-rejected response count.
- Dependency saturation and circuit state.
- Caller deadline exhaustion.

### Metric ratio

\[
HedgeRatio = \frac{HedgeAttempts}{InitialAttempts}
\]

\[
WinnerFromHedgeRatio =
\frac{OperationsWonByHedge}{OperationsWithHedge}
\]

Hedge ratio cho biết overhead traffic. Winner-from-hedge ratio cho biết hedge có thực sự đem lại lợi ích. Nếu hedge ratio cao nhưng rất ít operation được hedge thắng, delay có thể quá thấp hoặc replica correlation cao.

Không dùng request ID, user ID hoặc idempotency key làm metric label. Dùng trace/span attributes có sampling và metric labels hữu hạn.

## 29. Tracing và log

Một operation nên có parent span và span riêng cho từng attempt:

- attempt number/type: primary hoặc hedge.
- target replica/zone đã chuẩn hóa.
- dispatch time.
- hedge delay trigger.
- response status/outcome.
- cancellation requested/acknowledged.
- cleanup complete.
- deadline remaining.
- winner flag.

Không ghi raw payload, credential hoặc idempotency key nhạy cảm vào log. Có thể dùng hash/short correlation token nếu cần liên kết điều tra, với cardinality và privacy policy phù hợp.

Trace phải cho thấy attempt nào thắng, attempt nào bị cancel và loser dừng sau bao lâu. Nếu chỉ ghi span của winner, chi phí duplicate work sẽ bị che khuất.

## 30. Kiểm thử race condition và cancellation

Một bộ test cần bao gồm:

- Primary thành công trước hedge delay; không dispatch bản sao.
- Primary chậm; hedge thành công trước.
- Primary lỗi retryable; hedge thành công.
- Primary lỗi terminal; operation dừng theo policy.
- Cả hai thành công gần như đồng thời; chỉ một winner được publish.
- Response lỗi đến trước response thành công.
- Caller cancellation trước hedge timer.
- Deadline hết trước dispatch hedge.
- Hedge token hết.
- Hedge semaphore/queue đầy.
- Executor reject hedge task.
- Loser nhận cancellation và dừng nhanh.
- Loser bỏ qua interrupt.
- Remote server nhận cancel nhưng query không dừng.
- Response body đến muộn phải được close.
- Cleanup ném exception.
- Permit release đúng một lần.
- Idempotency key chặn side effect trùng.
- Replica trả version cũ.
- Circuit breaker Open/half-open.
- Cancellation debt vượt threshold.
- Nhiều tầng cùng có retry/hedge.
- Process shutdown khi hedge đang pending.

### Assertions

- Số attempt không vượt maxHedgesPerOperation + initial attempt.
- Không dispatch sau deadline hoặc khi caller đã cancel.
- Hedge budget và concurrency không vượt giới hạn.
- Chỉ một kết quả hợp lệ được publish.
- Response lỗi không thắng nếu policy cần first-success.
- Mọi loser được yêu cầu cancellation sau winner.
- Resource chỉ được release khi attempt thực sự kết thúc.
- Queue/body/connection không bị giữ vô hạn.
- Side effect chỉ xảy ra một lần theo idempotency contract.
- Metrics phân biệt requested, acknowledged và terminated.

## 31. Load test và fault injection

Dùng môi trường test để mô phỏng:

- Một replica chậm hơn các replica khác.
- GC pause hoặc CPU throttling ở một instance.
- Network delay/loss trên một route.
- Một read replica chậm nhưng primary khỏe.
- Shared database chậm khiến mọi replica cùng chậm.
- Cancellation bị trì hoãn hoặc bị bỏ qua.
- Response body lớn đến sau khi winner đã trả.
- Retry/hedge cùng bật ở nhiều tầng.
- Autoscaling làm tăng số instance và tổng hedge budget.

Đo ít nhất:

- p50/p95/p99 latency.
- Initial QPS và total attempt QPS.
- Hedge rate và winner-from-hedge ratio.
- CPU/heap/network/connection pool.
- Outstanding loser count và cancellation latency.
- Error/deadline rate.
- Backend throughput và saturation.

Một thử nghiệm thành công cần cải thiện tail latency trong khi total resource cost và backend SLO vẫn nằm trong budget. Nếu p99 tốt hơn nhưng DB saturation, CPU hoặc error rate xấu đi, policy chưa an toàn.

## 32. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Hedge ngay lập tức mọi request | Gần nhân đôi tải | Chờ delay và dùng budget |
| Chọn delay quá thấp | Hedge rate cao, ít lợi ích | Dựa trên latency distribution |
| Hedge khi dependency overload | Khuếch đại sự cố | Disable theo saturation/breaker |
| Gửi bản sao tới cùng bottleneck | Hai attempt cùng chậm | Chọn failure domain độc lập |
| Dùng first completion thay first valid success | Lỗi nhanh thắng response tốt | Coordinator có outcome classifier |
| Hedge write không idempotent | Duplicate side effect | Deduplication/atomic claim |
| Tạo idempotency key mới mỗi bản sao | Mỗi bản sao thành operation riêng | Một key ở operation boundary |
| Cancel future và nghĩ server đã dừng | Remote work tiếp tục chạy | Propagate cancellation và đo termination |
| Release permit ngay khi cancel requested | Capacity bị tính thiếu | Release khi task thật sự kết thúc |
| Không close response body loser | Connection/buffer leak | Close/cancel body owner |
| Chờ cancellation vô hạn | Giữ request/cleanup thread | Grace period và bounded cancellation executor |
| Không tính loser còn chạy | Hidden resource debt | Outstanding loser metrics |
| Reset deadline cho từng hedge | Operation kéo dài quá SLO | Một deadline chung |
| Mọi layer tự hedge | Fan-out tăng theo tích | Chọn hedge owner và chia budget |
| Không kiểm tra replica version | Trả dữ liệu stale | Version/freshness validation |
| Dùng virtual thread thay capacity limit | Nhiều attempt cùng chờ pool | Giới hạn dependency concurrency |
| Không có kill switch | Không dừng hedge khi incident | Dynamic policy/feature flag |
| Chỉ đo latency winner | Không thấy overhead | Đo mọi attempt và cancellation |

## 33. Checklist thiết kế và review

- [ ] Operation có tail latency do straggler được xác định.
- [ ] Có nhiều target độc lập đủ mức.
- [ ] Đã vẽ dependency graph và failure domain.
- [ ] Operation read-only/pure hoặc có idempotency/deduplication.
- [ ] Một operation ID và idempotency key dùng chung cho mọi bản sao.
- [ ] Có first-valid-success/consistency rule rõ.
- [ ] Hedge delay dựa trên latency distribution và SLO.
- [ ] Mọi bản sao dùng chung deadline.
- [ ] Có maxHedgesPerOperation.
- [ ] Có shared hedge token budget và per-dependency budget.
- [ ] Có max in-flight hedge và bounded dispatch queue.
- [ ] Có per-tenant/workload fairness.
- [ ] Không hedge khi dependency overload hoặc breaker Open.
- [ ] Cancellation propagate tới HTTP/DB/worker child task.
- [ ] Phân biệt cancel requested, acknowledged và terminated.
- [ ] Có cancellation grace period và cleanup reserve.
- [ ] Loser cleanup response/body/transaction/buffer.
- [ ] Permit chỉ release khi attempt thật sự kết thúc.
- [ ] Có outstanding loser/cancellation debt metrics.
- [ ] Có kill switch và staged rollout.
- [ ] Tránh retry/hedge amplification qua nhiều tầng.
- [ ] Test race, timeout, duplicate side effect và cancellation failure.
- [ ] Load test chứng minh p99 cải thiện mà backend vẫn trong capacity.

## Kết luận

Hedged request tạo bản sao của một operation chậm để tăng cơ hội nhận kết quả hợp lệ sớm từ replica hoặc worker khác. Nó hữu ích khi tail latency đến từ straggler độc lập và hệ thống còn capacity headroom. Nếu dependency chung đang quá tải, hedging làm tăng số công việc đúng lúc backend ít khả năng xử lý nhất.

Một thiết kế an toàn cần hedge delay dựa trên latency distribution, deadline chung, idempotency/deduplication, first-valid-result rule, shared hedge budget và giới hạn concurrency. Sau khi có winner, coordinator phải yêu cầu loser dừng, nhưng chỉ tính resource đã giải phóng khi attempt thực sự kết thúc và cleanup hoàn tất.

Cancellation budget cần quy định fan-out, grace period, cleanup reserve và số loser còn tồn tại. Theo dõi cancellation debt, hedge ratio và tỷ lệ operation thắng nhờ hedge để biết lợi ích có xứng đáng với chi phí. Khi latency tăng do overload, cancellation không hiệu quả hoặc budget cạn, hãy giảm/tắt hedging và bảo vệ capacity cho request ban đầu.

Hedging chỉ thành công khi giảm tail latency mà vẫn giữ correctness, resource usage và downstream SLO trong giới hạn đã đặt.

