# Theo dõi tác dụng phụ, truy vấn dữ liệu và số lần thử lại

Một specification khai báo có thể trông rất ngắn: lọc đơn hàng đã thanh toán, tính tổng theo khách hàng, hoặc yêu cầu một controller đưa số replica về ba. Nhưng khi chạy thật, engine có thể gửi nhiều truy vấn, gọi service bên ngoài, ghi event, mở transaction và thử lại thao tác sau lỗi tạm thời. Nếu chỉ quan sát kết quả cuối cùng, ta không biết hệ thống đã làm bao nhiêu việc, việc nào đã commit, thao tác nào bị lặp và vì sao truy vấn chậm.

Theo dõi tác dụng phụ, truy vấn dữ liệu và số lần thử lại cần một góc nhìn xuyên suốt từ specification tới runtime. Trace cho biết một logical operation đi qua những thành phần nào; log ghi sự kiện và ngữ cảnh cần điều tra; metric cho biết xu hướng và mức tải; audit ghi lại hành động có ý nghĩa nghiệp vụ. Query telemetry giải thích database đã làm gì, còn retry telemetry phân biệt một thao tác logic với các lần thực hiện vật lý.

Điểm quan trọng là phải phân biệt **một yêu cầu nghiệp vụ**, **một lần thực thi**, **một lần thử lại** và **một side effect đã được xác nhận**. Một lệnh thanh toán có thể chỉ là một logical operation nhưng tạo ba network attempts; hai attempt đầu có thể timeout sau khi provider đã xử lý; attempt thứ ba có thể nhận lại kết quả đã lưu theo idempotency key. Nếu chỉ đếm HTTP request hoặc chỉ nhìn trạng thái cuối, ta dễ kết luận sai về số lần thanh toán.

## 1. Vì sao cần quan sát một hệ thống khai báo?

Trong lập trình khai báo, người viết mô tả điều kiện hoặc kết quả mong muốn, còn engine quyết định cách thực hiện. Điều này tạo ra một khoảng cách giữa source và công việc vật lý:

- Một câu SQL ngắn có thể tạo plan gồm scan, join, sort và aggregate.
- Một query builder có thể sinh nhiều truy vấn do lazy loading hoặc N+1.
- Một rule có thể kích hoạt action trong nhiều event consumer.
- Một reactive pipeline có thể chạy lại khi có subscription mới.
- Một controller có thể reconcile cùng desired state nhiều lần.
- Một operation có thể được retry ở HTTP client, service client và message consumer.

Vì vậy, đọc source hoặc DSL không đủ để hiểu hành vi runtime. Cần quan sát execution plan, query, transaction, event, side effect và retry attempt trong cùng một ngữ cảnh.

## 2. Phân biệt logical operation, attempt và side effect

Ba đơn hàng khái niệm cần được tách:

- **Logical operation:** yêu cầu nghiệp vụ mà caller muốn hoàn thành, ví dụ ConfirmOrder hoặc CapturePayment.
- **Attempt:** một lần thử thực hiện toàn bộ hoặc một phần operation, có thể thất bại và được thử lại.
- **Side effect:** thay đổi có thể quan sát bên ngoài, ví dụ ghi database, publish event, gửi email hoặc capture tiền.

Một logical operation có thể có nhiều attempt. Một attempt có thể gọi nhiều dependency và tạo nhiều side effect. Một side effect có thể được thử nhiều lần nhưng chỉ commit một lần nếu có idempotency/deduplication đúng.

~~~text
Logical operation: CapturePayment
             |
             +---- Attempt 1 ----> timeout (outcome unknown)
             |
             +---- Attempt 2 ----> provider returns stored result
             |
             +---- Final outcome -> captured

Idempotency key: same for all attempts of this logical operation
~~~

Khi thiết kế telemetry, đừng dùng một counter chung để đếm lẫn cả ba. Hãy đo riêng logical operations, attempts, side effects attempted, side effects committed và duplicate requests suppressed.

## 3. Xây dựng trace xuyên suốt một operation

Distributed trace nối các span thành một cây công việc. Một trace có thể biểu diễn:

~~~text
HTTP request
  |
  +-- application.confirm-order
        |
        +-- dsl.compile
        |
        +-- dsl.evaluate
        |
        +-- db.query-orders
        |
        +-- db.update-order
        |
        +-- outbox.insert-event
        |
        +-- transaction.commit
              |
              +-- message.publish
                    |
                    +-- notification.send
~~~

Mỗi span nên thể hiện một đơn vị công việc có ý nghĩa: thời gian bắt đầu/kết thúc, kết quả, dependency, error và các thuộc tính an toàn để chẩn đoán. Span cha biểu diễn logical operation; span con biểu diễn query, RPC, transaction hoặc side effect.

Không nên tạo span cho mọi dòng code. Trace quá chi tiết sẽ tăng overhead và làm người đọc khó thấy luồng chính. Chọn ranh giới theo công việc có latency, lỗi, tài nguyên hoặc side effect đáng quan tâm.

## 4. Propagate trace context qua các ranh giới

Trace chỉ hữu ích nếu context đi cùng công việc khi nó chuyển qua:

- HTTP/gRPC request.
- Message broker headers.
- Async executor hoặc task queue.
- Reactive subscription.
- Database instrumentation.
- Scheduled job và controller reconcile.
- Outbox publisher và downstream consumer.

Ví dụ:

~~~text
API request
  trace_id = T1
      |
      v
Application service
      |
      +--> Database query (T1)
      |
      +--> Outbox event (trace context stored)
                 |
                 v
           Message broker
                 |
                 v
           Consumer span (linked to T1)
~~~

Khi công việc bất đồng bộ kéo dài hoặc consumer chạy sau thời điểm request kết thúc, có thể dùng span link thay vì giả định toàn bộ công việc vẫn là một call stack đồng bộ. Cần phân biệt parent-child relationship với causal link giữa các message hoặc batch.

Không tự tạo trace ID mới ở mỗi tầng rồi mất quan hệ với operation ban đầu. Cũng không tin trace context từ nguồn không đáng tin nếu nó có thể làm giả danh tính hoặc gây sampling/telemetry abuse; boundary nên validate và áp dụng policy phù hợp.

## 5. Trace ID, operation ID, event ID và idempotency key khác nhau

Các ID có mục đích khác nhau:

| Identifier | Mục đích |
|---|---|
| Trace ID | Gom các span thuộc một distributed trace |
| Span ID | Nhận diện một đơn vị công việc trong trace |
| Operation ID | Nhận diện một logical business operation |
| Attempt number/ID | Phân biệt các lần thử của operation |
| Event ID | Nhận diện một event để deduplicate hoặc audit |
| Idempotency key | Bảo đảm cùng một logical command không tạo side effect trùng |
| Entity ID | Nhận diện order, customer hoặc resource nghiệp vụ |

Không dùng trace ID làm idempotency key. Một logical operation có thể được gọi lại qua nhiều trace khác nhau, ví dụ caller retry request sau khi mất response. Idempotency key cần ổn định theo operation; trace ID phục vụ điều tra một lần luồng thực thi.

## 6. Quan sát tác dụng phụ theo lifecycle

Một side effect nên có trạng thái quan sát được:

~~~text
created
  |
  v
attempted
  |
  +----> rejected
  |
  +----> outcome unknown
  |
  v
accepted
  |
  v
committed / confirmed
~~~

Không phải mọi hệ thống đều có đủ trạng thái này, nhưng phải phân biệt ít nhất:

- Đã thử gọi.
- Đã được dependency chấp nhận.
- Đã commit trong transaction cục bộ.
- Đã xác nhận hoàn tất ở hệ thống bên ngoài.
- Kết quả chưa rõ do timeout hoặc mất kết nối.

Ví dụ, HTTP 200 từ một API có thể xác nhận provider đã nhận yêu cầu, nhưng chưa chắc một quy trình settlement đã hoàn tất. Telemetry phải dùng trạng thái đúng với contract của dependency.

## 7. Tách pure computation khỏi effect boundary

Predicate, mapper, projection và derived value nên thuần khi có thể. Nếu một function vừa tính điều kiện vừa gửi email, optimizer hoặc runtime có thể gọi lại function đó khi đánh giá lại expression.

Một luồng dễ quan sát hơn:

1. Đọc input và đánh giá specification thuần.
2. Tạo quyết định hoặc command có cấu trúc.
3. Thực hiện side effect ở application/effect boundary.
4. Ghi nhận kết quả, event hoặc outbox.
5. Phát telemetry về attempt và outcome.

~~~text
Input data
   |
   v
Pure specification evaluation
   |
   v
Decision / command
   |
   v
Effect boundary
   |
   +--> database mutation
   +--> external API
   +--> event publication
   |
   v
Outcome + audit + telemetry
~~~

Nếu engine có thể reorder, cache hoặc evaluate lại expression, side effect trong predicate làm cho số lần chạy trở nên khó dự đoán. Tách effect giúp telemetry ghi nhận chính xác lúc nào một hành động được yêu cầu và lúc nào nó thực sự được xác nhận.

## 8. Audit log khác với application log

Application log giúp kỹ sư chẩn đoán hoạt động kỹ thuật. Audit log ghi lại hành động có ý nghĩa nghiệp vụ hoặc bảo mật:

- Ai yêu cầu thay đổi?
- Resource nào bị tác động?
- Trạng thái trước và sau là gì?
- Quy tắc/policy version nào cho phép hành động?
- Hành động được chấp nhận hay từ chối?
- Thời điểm và correlation/operation ID nào liên quan?

Audit record cần bền vững, có quyền truy cập và retention policy rõ. Không nên dựa vào log debug có thể bị sampling hoặc rotate để đáp ứng yêu cầu audit.

Ngược lại, không nên biến audit log thành nơi ghi mọi query hoặc payload. Chỉ ghi các field cần thiết cho mục đích kiểm toán; tránh lưu secret, payment data hoặc dữ liệu cá nhân vượt nhu cầu.

## 9. Theo dõi query dữ liệu: specification không cho biết physical cost

Một query khai báo có thể trông đơn giản:

~~~sql
SELECT customer_id, SUM(total)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Nhưng runtime có thể:

- Scan toàn bảng hoặc dùng index.
- Đọc nhiều hàng rồi mới lọc.
- Join với bảng khác.
- Sort hoặc aggregate trong memory/disk.
- Chờ lock hoặc connection.
- Spill dữ liệu tạm ra disk.
- Trả kết quả ít hàng nhưng đọc rất nhiều hàng nguồn.

Query observability phải ghi nhận cả thời gian, lượng dữ liệu, plan và wait. Chỉ đo latency cuối không cho biết bottleneck nằm ở application, pool, network hay database.

## 10. Query fingerprint và normalized SQL

Để gom các truy vấn cùng cấu trúc, có thể tạo query fingerprint từ SQL đã chuẩn hóa:

~~~sql
SELECT id, total
FROM orders
WHERE status = ?
  AND customer_id = ?;
~~~

Các literal được thay bằng placeholder để query shape giống nhau có cùng fingerprint. Telemetry có thể nhóm theo:

- Fingerprint/hash.
- Database system và operation.
- Table/collection logic nếu được phép.
- Application component.
- Duration, rows và error category.

Không nên dùng raw SQL có literal làm metric label hoặc log mặc định. Literal có thể chứa email, tên, token hoặc dữ liệu nhạy cảm; đồng thời tạo cardinality rất cao.

Fingerprint có thể va chạm nếu dùng hash ngắn hoặc chuẩn hóa quá mạnh. Khi cần điều tra, lưu SQL template đã sanitize trong nơi kiểm soát truy cập; không dùng fingerprint làm bằng chứng duy nhất về câu lệnh thực tế.

## 11. Những metric quan trọng của database query

Các metric thường hữu ích:

| Metric | Ý nghĩa |
|---|---|
| Query count | Số lần gọi query theo fingerprint |
| Query duration | Thời gian thực thi |
| Rows returned | Số hàng trả về |
| Rows affected | Số hàng bị thay đổi |
| Rows scanned/read | Lượng hàng database phải đọc nếu có thể đo |
| Connection acquire time | Thời gian chờ connection |
| Lock wait time | Thời gian chờ lock |
| Transaction duration | Tuổi transaction |
| Timeout/error count | Số query thất bại |
| Retry count | Số lần query/transaction được thử lại |
| Pool utilization | Mức sử dụng connection pool |

Không phải database nào cũng cung cấp mọi metric với cùng định nghĩa. Ghi rõ nguồn đo và đơn vị. rows returned không đồng nghĩa rows scanned; duration ở client có thể bao gồm network và pool wait, trong khi server execution time chỉ đo phần database.

## 12. Phân biệt application latency và database execution time

Một request có thể mất 800 ms dù query chỉ chạy 80 ms:

~~~text
Total request: 800 ms
  connection pool wait: 300 ms
  network/driver overhead: 40 ms
  database execution: 80 ms
  object mapping: 120 ms
  application logic: 160 ms
  response serialization: 100 ms
~~~

Nếu chỉ xem slow query log, ta sẽ không thấy 300 ms chờ connection và phần mapping/serialization. Trace nên có span riêng cho connection acquisition, database call và xử lý kết quả nếu các phần này đáng kể.

Đo ở nhiều tầng giúp xác định đúng nơi tối ưu. Tăng index không giải quyết pool exhaustion; tăng connection pool có thể làm database quá tải nếu bottleneck thật sự là CPU.

## 13. N+1 query và số lượng truy vấn

Một query lấy 100 đơn hàng rồi lazy-load customer cho từng đơn có thể tạo:

~~~text
1 query: load 100 orders
100 queries: load customer for each order
Total: 101 queries
~~~

Mỗi query riêng lẻ có thể rất nhanh, nhưng tổng latency và tải database lớn. Cần quan sát query count theo logical operation, không chỉ slow query từng câu.

Các dấu hiệu:

- Query fingerprint lặp lại nhiều lần trong một trace.
- Query count tăng theo số entity trả về.
- Nhiều round trip nhỏ trong một span service.
- Số query trên một request vượt ngưỡng dự kiến.

Giải pháp có thể là join/fetch phù hợp, batch loading, projection chỉ lấy field cần dùng hoặc DataLoader-style batching. Cần kiểm tra duplicate rows, pagination và memory trước khi áp dụng fetch join.

## 14. Query plan và EXPLAIN

Execution plan giúp hiểu database dự định hoặc đã thực hiện query như thế nào:

- Table/index scan.
- Join algorithm.
- Sort/aggregate.
- Estimated rows và actual rows.
- Filter selectivity.
- Buffer/cache hit.
- Spill hoặc temporary work.

EXPLAIN thường cho plan ước lượng; EXPLAIN ANALYZE trên nhiều database thực sự chạy statement để đo actual rows và timing. Không chạy ANALYZE tùy tiện trên câu lệnh ghi dữ liệu hoặc môi trường production: statement có thể tạo mutation, trigger hoặc side effect. Transaction rollback không nhất thiết đảo ngược được external side effect do trigger/function gọi ra ngoài.

Hãy lấy plan trong môi trường an toàn hoặc dùng cơ chế quan sát được database cung cấp. Ghi lại database version, statistics freshness và parameter shape vì plan phụ thuộc dữ liệu và cấu hình.

## 15. Theo dõi parameter mà không lộ dữ liệu

Để điều tra query, đôi khi cần biết kiểu và phân bố parameter. Có thể ghi:

- Parameter position/name.
- Data type.
- Null/non-null.
- Length bucket hoặc numeric range bucket nếu an toàn.
- Giá trị đã redacted hoặc synthetic.

Tránh log raw parameter values mặc định. Ví dụ email, access token, địa chỉ hoặc payment reference có thể xuất hiện trong WHERE. Nếu cần sampling giá trị để debug, phải có policy, access control, retention và redaction rõ ràng.

## 16. Transaction và query telemetry

Một transaction có thể chứa nhiều query và side effect cục bộ:

~~~text
transaction.begin
  SELECT order
  UPDATE order
  INSERT outbox_event
transaction.commit
~~~

Nên đo:

- Transaction duration.
- Số query bên trong.
- Commit/rollback.
- Deadlock/serialization failure.
- Lock wait và connection hold time.
- Số hàng bị thay đổi.

Transaction dài có thể giữ lock và connection quá lâu. Query telemetry nên gắn với transaction/operation ID để thấy query nào làm transaction kéo dài.

Không ghi transaction commit như một side effect thành công nếu commit chưa được xác nhận. Nếu connection mất ngay lúc commit, outcome có thể chưa rõ; cần kiểm tra trạng thái hoặc dùng operation key để tránh lặp mutation.

## 17. Theo dõi số lần thử lại: đếm cả logical operation và attempt

Một retry policy cần ghi nhận:

- Logical operation ID.
- Attempt number (thường bắt đầu từ 1).
- Maximum attempts.
- Retry reason/category.
- Delay trước attempt tiếp theo.
- Deadline còn lại.
- Kết quả attempt: success, failure, timeout, cancelled hoặc unknown.
- Kết quả cuối cùng của logical operation.

Ví dụ:

~~~text
operation_id = OP-42
attempt 1 -> connection reset -> retry
attempt 2 -> timeout -> retry
attempt 3 -> success
final outcome -> completed
~~~

Metrics nên phân biệt operation_started, attempt_started, attempt_failed, retry_scheduled, attempt_succeeded và operation_completed. Nếu chỉ đếm request thành công, tỷ lệ retry cao có thể bị che khuất.

## 18. Retry không phải một lần gọi mới về mặt nghiệp vụ

Retry là một lần thực hiện khác của cùng logical operation nếu nó tiếp tục cùng một ý định. Do đó:

- Giữ operation ID ổn định qua các attempt.
- Giữ idempotency key ổn định cho cùng command.
- Tạo attempt ID/number mới cho từng lần gọi.
- Không tạo event nghiệp vụ mới chỉ vì client retry transport.
- Ghi rõ outcome cuối cùng của logical operation.

Nếu người dùng chủ động tạo một giao dịch mới, đó là logical operation mới và cần key mới. Không tái sử dụng idempotency key qua hai hành động nghiệp vụ độc lập.

## 19. Những lỗi có thể retry và lỗi không nên retry

| Lỗi | Chính sách thường gặp |
|---|---|
| Connection reset trước khi request được gửi | Có thể retry |
| HTTP 429 / rate limit | Retry theo Retry-After hoặc policy |
| HTTP 503 tạm thời | Có thể retry với backoff |
| Database deadlock | Có thể retry transaction toàn bộ |
| Serialization failure | Có thể retry transaction theo giới hạn |
| Validation error | Không retry |
| Authorization denied | Không retry |
| SQL syntax/type error | Không retry |
| Resource budget exceeded | Thường không retry ngay |
| Timeout sau khi gửi command | Outcome có thể unknown; cần idempotency/reconciliation |

Không nên phân loại chỉ dựa vào exception class chung như IOException. Cần biết request đã được gửi chưa, dependency có thể đã xử lý chưa và operation có idempotent không.

## 20. Exponential backoff, jitter và deadline

Retry liên tục có thể làm dependency đang lỗi càng quá tải. Exponential backoff tăng thời gian chờ giữa các attempt:

~~~text
delay(n) = min(maxDelay, baseDelay * 2^(n - 1))
~~~

Jitter thêm độ ngẫu nhiên để nhiều client không retry đồng loạt:

~~~text
actualDelay = random(0, delay(n))
~~~

Đây là một biến thể full jitter; hệ thống có thể dùng policy khác. Cần giới hạn max attempts, max delay và deadline tổng. Nếu deadline còn 100 ms mà backoff dự kiến 2 giây, không nên lên lịch attempt vô ích.

Telemetry cần ghi delay được chọn và thời gian thực chờ. Không đưa mỗi giá trị delay ngẫu nhiên vào metric label; dùng histogram hoặc log có sampling.

## 21. Retry lồng nhau có thể khuếch đại số request

Giả sử HTTP client thử tối đa 3 lần, service B thử database 3 lần, còn message consumer retry message 3 lần. Nếu mỗi lớp lặp lại toàn bộ công việc, một logical operation có thể gây tối đa 27 lần gọi ở tầng sâu trong trường hợp xấu.

~~~text
Consumer: 3 attempts
  Service: 3 attempts per consumer attempt
    Database: 3 attempts per service attempt

Worst-case downstream calls = 3 x 3 x 3 = 27
~~~

Hãy quyết định retry ownership cho từng loại lỗi. Có thể chỉ một lớp chịu trách nhiệm retry; các lớp dưới trả lỗi phân loại rõ. Nếu nhiều lớp bắt buộc retry, truyền deadline và retry budget chung để tránh amplification.

## 22. Database retry phải xét transaction boundary

Với deadlock hoặc serialization failure, thường phải retry toàn bộ transaction vì các quyết định đọc trước đó có thể không còn hợp lệ:

~~~text
begin transaction
  read account balance
  validate transfer
  debit source
  credit destination
commit
~~~

Nếu transaction thất bại do serialization, không chỉ retry câu UPDATE cuối. Cần chạy lại logic đọc/kiểm tra/ghi trong transaction mới để đảm bảo invariants.

Không đặt external API call hoặc gửi email ở giữa transaction rồi retry transaction toàn bộ, nếu không side effect bên ngoài có thể lặp. Ghi outbox trong transaction và publish sau commit là một cách tách ranh giới.

## 23. Idempotency key bảo vệ side effect khi outcome chưa rõ

Timeout không chứng minh provider chưa xử lý command. Một request capture payment có thể đã thành công ở provider nhưng response bị mất.

Idempotency key giúp provider nhận ra các lần gửi lại cùng logical command:

~~~text
CapturePayment
  operation_id = OP-42
  idempotency_key = PAY-ORDER-9001

Attempt 1 -> provider captures -> response lost
Attempt 2 -> same key -> provider returns stored result
~~~

Key cần ổn định, được scope đúng theo merchant/resource và được lưu đủ lâu theo retry/reconciliation policy. Cùng key với payload khác nhau phải bị từ chối hoặc xử lý theo contract; không nên âm thầm trả kết quả cũ cho một command khác.

## 24. Outbox/inbox và theo dõi event publication

Transactional outbox ghi business change và event cần publish trong cùng transaction database:

~~~text
Database transaction
  UPDATE orders
  INSERT outbox(event_id, payload, status)
COMMIT
      |
      v
Outbox publisher
      |
      v
Message broker
      |
      v
Consumer inbox/deduplication
~~~

Publisher có thể gửi event nhiều lần nếu crash sau publish nhưng trước khi đánh dấu outbox row đã gửi. Consumer dùng event ID/inbox để deduplicate side effect.

Telemetry nên đo:

- Outbox pending count và oldest age.
- Publish attempts và publish latency.
- Broker acknowledgement.
- Consumer delivery count.
- Duplicate events suppressed.
- Inbox processing status.
- Dead-letter count.

Đừng xem outbox row inserted là event delivered. Đó là các mốc lifecycle khác nhau.

## 25. Reactive resubscription có thể chạy lại side effect

Trong reactive pipeline, retry operator thường resubscribe upstream. Nếu upstream chứa side effect, side effect đó có thể chạy lại:

~~~java
Mono<Receipt> flow =
    createPaymentRequest()
        .flatMap(paymentClient::capture)
        .retryWhen(retryPolicy);
~~~

Đây là ví dụ minh họa Reactor-style API. Khi retry, publisher upstream có thể được subscribe lại; paymentClient.capture có thể được gọi lần nữa. Cần bảo đảm command dùng cùng idempotency key hoặc tách side effect khỏi phần có thể replay.

Không nên giả định một pipeline chỉ chạy một lần vì source code chỉ khai báo một lần. Subscription count và retry/resubscription là một phần lifecycle cần quan sát.

## 26. Ghi nhận query count theo logical operation

Một request có thể gọi nhiều query. Ghi query count theo trace/operation giúp phát hiện:

- N+1 loading.
- Query lặp không cần thiết.
- ORM flush bất ngờ.
- Retry query/transaction.
- Lazy load sau khi service tưởng đã hoàn tất.

Có thể đặt budget như “không quá 5 query cho use case này” trong test hoặc dashboard, nhưng tránh áp dụng một con số chung cho mọi dữ liệu. Query count cần được đọc cùng query fingerprint, rows và latency.

Một query nhiều join có thể tốt hơn 50 query nhỏ; cũng có thể tạo row explosion và memory lớn. Không tối ưu chỉ dựa vào số lượng query.

## 27. Slow query, query plan và wait events

Khi query chậm, kiểm tra theo thứ tự:

1. Client latency có bao gồm pool wait/network không?
2. Database execution time thực tế là bao nhiêu?
3. Query fingerprint có tăng latency hoặc call count không?
4. Plan có đổi sau deploy/statistics/schema change không?
5. Estimated rows có lệch actual rows lớn không?
6. Có lock wait, I/O wait, CPU saturation hoặc temp spill không?
7. Query có trả ít rows nhưng scan nhiều rows không?

Không phải mọi query chậm đều cần index. Bottleneck có thể là lock, parameter-sensitive plan, stale statistics, pool exhaustion hoặc application mapping.

## 28. Log có cấu trúc cho query và retry

Một log event nên là record có field ổn định:

~~~json
{
  "event": "dependency.attempt.failed",
  "operation_id": "OP-42",
  "attempt": 2,
  "dependency": "payment-provider",
  "error_category": "timeout",
  "retry_scheduled": true,
  "delay_ms": 400,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

Đây là ví dụ minh họa. Không log raw payment payload hoặc secret. Dùng enum/category ổn định thay vì parse message text trong dashboard.

Query log có thể ghi fingerprint, duration, rows, database system, operation và transaction ID. Parameter values cần redaction; nếu ghi SQL template, phải sanitize literal và giới hạn quyền truy cập.

## 29. Metrics: đo số lượng, latency và tỷ lệ thành công

Các metric có thể chia theo nhóm:

| Nhóm | Metric gợi ý |
|---|---|
| Logical operation | started, completed, failed, duration |
| Retry | attempts, retries, exhausted, delay |
| Side effect | attempted, accepted, committed, duplicate-suppressed |
| Query | count, duration, rows returned/affected, timeout |
| Transaction | commit, rollback, deadlock, duration |
| Outbox/inbox | pending, oldest age, publish attempts, duplicates |
| Resource | pool wait, active connections, queue depth |

Dùng counter cho tổng số sự kiện, histogram cho latency/size/delay và gauge cho trạng thái hiện tại như queue depth. Tỷ lệ retry có thể tính từ attempt count và logical operation count, nhưng cần định nghĩa rõ mẫu số.

Không đưa operation ID, trace ID, user ID, order ID hoặc raw query vào metric label. Những giá trị này có cardinality cao; dùng trace/log để điều tra từng operation.

## 30. Theo dõi retry rate và retry amplification

Một dashboard nên hiển thị:

- Logical operations per second.
- Attempts per operation (histogram).
- Retry rate theo dependency và error category.
- Retry exhaustion.
- Time spent waiting between attempts.
- Downstream request amplification.
- Success-after-retry ratio.
- Unknown outcome count.

Retry rate tăng có thể là tín hiệu dependency suy giảm trước khi error rate cuối cùng tăng. Nếu mọi retry thành công ở attempt thứ ba, người dùng có thể chưa thấy lỗi nhưng latency và chi phí hệ thống đã tăng.

Alert nên dựa trên tỷ lệ, độ kéo dài và impact, không chỉ một retry đơn lẻ. Một retry rate cao ở dependency quan trọng có thể cần cảnh báo dù final success vẫn cao.

## 31. Correlation giữa query, side effect và retry

Khi điều tra một đơn hàng, cần tìm được:

~~~text
operation_id = OP-42
  trace_id = T1
    db.select-order
    db.update-order
    transaction.commit
    outbox.insert
  event_id = E9
    publish attempt 1 -> timeout
    publish attempt 2 -> acknowledged
  consumer operation
    inbox duplicate check
    notification attempt 1 -> success
~~~

Operation ID nối các lần thực thi logic; trace ID nối một luồng xử lý; event ID nối publication/delivery; attempt number phân biệt retry. Một operation có thể đi qua nhiều trace khi được replay hoặc consumer xử lý bất đồng bộ, vì vậy không dựa vào một ID duy nhất cho mọi mục đích.

## 32. OpenTelemetry và semantic attributes

OpenTelemetry cung cấp API và convention để tạo trace, metric và log. Khi instrument:

- Dùng span kind phù hợp: server, client, producer, consumer hoặc internal.
- Đặt service name/version và dependency attributes.
- Ghi error category, status và exception an toàn.
- Propagate context qua protocol hỗ trợ.
- Dùng semantic conventions của phiên bản đang áp dụng.
- Tránh đặt dữ liệu cá nhân hoặc ID có cardinality cao vào metric labels.

Tên attribute của database, messaging và RPC có thể thay đổi theo phiên bản semantic conventions. Nên pin phiên bản convention trong instrumentation và nâng cấp có kiểm soát thay vì tự đặt nhiều tên gần giống nhau.

## 33. Ví dụ Java tạo span cho logical operation và attempt

Ví dụ dưới đây minh họa OpenTelemetry Java API. paymentClient, operationId, attemptNumber và capture thuộc ứng dụng:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

Span operation = tracer.spanBuilder("payment.capture")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope ignored = operation.makeCurrent()) {
    operation.setAttribute("operation.id", operationId);

    Span attempt = tracer.spanBuilder("payment.provider.attempt")
        .setSpanKind(SpanKind.CLIENT)
        .startSpan();

    try (Scope attemptScope = attempt.makeCurrent()) {
        attempt.setAttribute("retry.attempt", attemptNumber);
        paymentClient.capture(command);
    } catch (RuntimeException error) {
        attempt.recordException(error);
        attempt.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        attempt.end();
    }
} catch (RuntimeException error) {
    operation.recordException(error);
    operation.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    operation.end();
}
~~~

Trong implementation thực tế, mỗi attempt cần được tạo bên trong vòng retry với attempt number riêng; logical operation span bao quanh toàn bộ vòng retry. Cần dùng tên span và attributes phù hợp semantic conventions, tránh đưa payload nhạy cảm vào span.

## 34. Ví dụ retry có telemetry và idempotency

Pseudocode:

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    recordAttemptStarted(operationId, attempt);

    try {
        Receipt receipt = provider.capture(
            command,
            idempotencyKey
        );
        recordAttemptSucceeded(operationId, attempt);
        recordOperationCompleted(operationId);
        return receipt;
    } catch (TransientFailure error) {
        recordAttemptFailed(operationId, attempt, category(error));

        if (attempt == maxAttempts || deadlineExpired()) {
            recordOperationFailed(operationId);
            throw error;
        }

        sleep(backoffWithJitter(attempt));
    }
}
~~~

Đây là pseudocode, không phải retry library hoàn chỉnh. Trong code production, không dùng sleep chặn thread cho reactive/non-blocking flow; dùng scheduler phù hợp, kiểm tra cancellation và deadline trước/sau delay. Idempotency key phải được tạo một lần cho logical operation và giữ nguyên ở mọi attempt.

## 35. Sampling và chi phí telemetry

Trace đầy đủ cho mọi request có thể tốn storage và CPU. Sampling giúp kiểm soát chi phí:

- Head sampling quyết định giữ trace từ đầu dựa trên sampling policy.
- Tail sampling quyết định sau khi thấy trace, ví dụ giữ trace có lỗi hoặc latency cao.
- Error/slow trace có thể được ưu tiên giữ.
- Metrics thường được thu thập với tỷ lệ đầy đủ hơn trace chi tiết.

Không nên chỉ sample thành công và bỏ lỗi; cũng không nên giữ toàn bộ payload để bù cho thiếu span. Cần bảo đảm trace context vẫn được propagate dù một số span không được export.

Sampling không thay thế audit. Audit event quan trọng phải được lưu theo yêu cầu nghiệp vụ/bảo mật, không phụ thuộc trace sampling.

## 36. Cardinality và bảo vệ dữ liệu

Những field sau thường không phù hợp làm metric label:

- Trace ID, span ID.
- User/customer/order ID.
- Raw SQL hoặc query parameter.
- URL có path ID động.
- Exception message tùy ý.
- Idempotency key.

Chúng có thể được ghi trong trace/log có kiểm soát nếu cần, nhưng phải có redaction, retention và access policy. Metrics nên dùng giá trị có cardinality thấp như service, operation name, dependency, status category và error type.

Telemetry cũng là dữ liệu nhạy cảm. Cần:

- Mã hóa khi truyền và lưu nếu phù hợp.
- Giới hạn quyền đọc trace/log/audit.
- Redact secret và personal data.
- Giới hạn retention theo mục đích.
- Không log request body mặc định.
- Kiểm soát exporter và endpoint nhận telemetry.

## 37. Debug một operation chậm hoặc có side effect trùng

Một quy trình điều tra:

1. Tìm operation ID hoặc trace ID.
2. Xác định logical operation hoàn tất, thất bại hay outcome unknown.
3. Đếm attempt và phân loại lỗi từng attempt.
4. Kiểm tra cùng idempotency key có được dùng xuyên retry không.
5. Xem span database: query count, fingerprint, duration, pool wait và rows.
6. Kiểm tra transaction commit/rollback.
7. Theo dõi outbox publish, broker acknowledgement và consumer delivery.
8. Kiểm tra event ID/inbox deduplication.
9. So sánh side effect attempted với side effect committed/confirmed.
10. Đối chiếu audit record và trạng thái nghiệp vụ cuối.

Nếu thấy hai email được gửi, cần xác định hai lần gửi có cùng operation ID, event ID hay do hai logical operation khác nhau. Nếu chỉ nhìn email provider log, ta không biết nguyên nhân là retry, duplicate event hay user gửi hai command.

## 38. Alerting nên dựa trên symptom và saturation

Các tín hiệu đáng theo dõi:

- Query latency tăng đồng thời với pool wait.
- Query count/request tăng bất thường.
- Retry rate hoặc attempts/operation tăng.
- Retry budget exhausted.
- Unknown side-effect outcome tăng.
- Outbox oldest age hoặc pending count tăng.
- Duplicate suppression tăng đột biến.
- Transaction rollback/deadlock tăng.
- Consumer lag và queue depth tăng.
- Error rate và p95/p99 latency tăng.

Alert cần gắn với impact: request thất bại, thời gian hoàn tất tăng, dữ liệu projection stale hoặc dependency quá tải. Tránh alert trên một metric đơn lẻ không có ngưỡng theo baseline và không có hành động xử lý rõ.

## 39. Kiểm thử observability

Telemetry cũng cần test:

- Một logical operation tạo đúng trace/span hierarchy.
- Trace context được truyền qua async/message boundary.
- Mỗi attempt có số thứ tự và error category.
- Retry giữ idempotency key.
- Query span có fingerprint và duration.
- Parameter nhạy cảm bị redacted.
- Transaction rollback không bị ghi nhầm là commit.
- Outbox insert khác với broker delivery.
- Duplicate event được nhận diện.
- Side effect success/unknown/failure được phân biệt.
- Cancellation kết thúc span và giải phóng resource.
- Sampling không làm mất audit record.

Có thể dùng in-memory exporter hoặc test exporter để assert span/attribute, fake clock cho backoff và fault injection để tạo timeout/retry. Không chỉ test rằng “có log”; hãy test nội dung, quan hệ và trạng thái mà log/trace thể hiện.

## 40. Kiểm thử retry và failure boundary

Các tình huống quan trọng:

| Tình huống | Assertion |
|---|---|
| Lỗi trước khi gửi request | Attempt thất bại; retry theo policy |
| Timeout sau khi provider nhận command | Outcome unknown; retry dùng cùng key |
| Provider xử lý thành công, response mất | Retry không tạo side effect thứ hai |
| Hết max attempts | Operation failed/exhausted rõ ràng |
| Deadline hết trong backoff | Không bắt đầu attempt mới |
| Caller cancel | Dừng công việc có thể hủy; không báo success giả |
| Database deadlock | Retry transaction theo đúng boundary |
| Outbox publish thành công rồi process crash | Event có thể gửi lại; consumer deduplicate |
| Duplicate message | Handler idempotent và ghi nhận duplicate |
| Retry lồng nhiều tầng | Tổng downstream attempts không vượt budget |

Fault injection nên đặt ở các điểm trước/sau commit, trước/sau external call và trước/sau acknowledgement. Đây là nơi dễ xuất hiện unknown outcome và side effect trùng.

## 41. Những lỗi thiết kế thường gặp

- Chỉ ghi log kết quả cuối mà không ghi attempt.
- Dùng một ID cho trace, operation, event và idempotency.
- Đếm retry request như logical operation mới.
- Đặt side effect bên trong predicate hoặc reactive pipeline có thể replay.
- Retry timeout không rõ outcome mà không có idempotency.
- Retry transaction nhưng external side effect đã xảy ra ở giữa.
- Không truyền trace context qua message/async boundary.
- Log raw SQL parameters hoặc payload nhạy cảm.
- Dùng trace ID hoặc entity ID làm metric label.
- Chỉ đo query duration mà bỏ pool wait và query count.
- Dùng EXPLAIN ANALYZE trên statement có mutation mà không đánh giá side effect.
- Coi outbox insert là broker delivery.
- Coi HTTP acknowledgement là business completion.
- Không phân biệt partial success, unknown outcome và failure.
- Retry ở nhiều tầng mà không có tổng retry budget.
- Sampling trace rồi dùng trace làm audit.

## 42. Checklist theo dõi side effect, query và retry

Trước khi đưa một use case vào production, hãy xác nhận:

1. Logical operation có ID ổn định để nối các attempt không?
2. Trace/span có thể đi qua database, async task, broker và consumer không?
3. Side effect có trạng thái attempted/accepted/committed/confirmed rõ không?
4. Pure computation đã tách khỏi effect boundary chưa?
5. Audit record có mục đích, retention và access policy riêng không?
6. Query có fingerprint, latency, row count và error category không?
7. Pool wait, lock wait và transaction duration có được đo không?
8. N+1 và query count/request có thể phát hiện không?
9. Query plan được lấy trong môi trường an toàn không?
10. Parameter và payload nhạy cảm được redacted không?
11. Attempt number, retry reason, delay và deadline có được ghi không?
12. Retry có max attempts, backoff, jitter và tổng budget không?
13. Idempotency key có ổn định qua mọi attempt của cùng command không?
14. Retry boundary có đúng transaction và external side effect không?
15. Outbox/inbox và duplicate suppression có telemetry không?
16. Unknown outcome được phân biệt với failure và success không?
17. Metrics có cardinality thấp và trace có sampling policy không?
18. Fault-injection tests bao phủ crash/timeout quanh commit và acknowledgement không?

Theo dõi tác dụng phụ, truy vấn dữ liệu và số lần thử lại giúp nhìn thấy công việc thật mà một đặc tả khai báo tạo ra. Trace nối logical operation với query và dependency; metric cho biết latency, tải và retry amplification; log hỗ trợ điều tra; audit ghi lại hành động nghiệp vụ; idempotency và outbox/inbox giúp xử lý duplicate và outcome chưa rõ. Khi phân biệt operation, attempt và side effect đã commit, hệ thống có thể chẩn đoán query chậm, retry quá mức và mutation trùng mà không đánh đồng một lần gọi kỹ thuật với một hành động nghiệp vụ.
