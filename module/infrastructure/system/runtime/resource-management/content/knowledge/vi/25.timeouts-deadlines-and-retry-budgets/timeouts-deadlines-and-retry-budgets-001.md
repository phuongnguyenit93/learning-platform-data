# Timeout theo thao tác và deadline cho toàn bộ request

Timeout giới hạn thời gian một thao tác được phép chờ hoặc chạy. Deadline giới hạn tổng thời gian từ khi request bắt đầu đến khi kết quả cuối cùng phải sẵn sàng. Hai khái niệm liên quan nhưng không thay thế nhau: nếu mỗi tầng tự đặt timeout mới, một request có thể sống lâu hơn nhiều so với SLA; nếu chỉ đặt deadline tổng mà không đặt timeout cho từng thao tác, một socket read, pool acquisition hoặc task nền có thể giữ tài nguyên quá lâu trước khi deadline được kiểm tra.

Một request thực tế có thể đi qua queue, executor, connection pool, DNS, TCP connect, TLS handshake, database query, HTTP call, đọc response body và serialize kết quả. Mỗi bước cần một giới hạn phù hợp, đồng thời phải tiêu thụ chung một ngân sách thời gian. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, timeout và deadline còn là cơ chế bảo vệ thread, socket, connection, buffer, heap và tài nguyên downstream khi hệ thống chậm hoặc mất kết nối.

## 1. Timeout và deadline khác nhau thế nào?

**Timeout theo thao tác** giới hạn một bước cụ thể, ví dụ chờ connection pool, thiết lập TCP connection hoặc chờ một lần đọc dữ liệu.

**Deadline** là thời điểm cuối cùng mà toàn bộ request được phép hoàn tất. Thời gian đã dùng ở các bước trước làm giảm ngân sách còn lại cho các bước sau.

Ví dụ request có deadline 2 giây:

- Chờ queue: 150 ms.
- Lấy connection: 100 ms.
- Connect/TLS: 250 ms.
- Gọi service: 900 ms.
- Đọc body và xử lý: 300 ms.
- Tổng: 1.700 ms.

Request còn 300 ms dự phòng cho xử lý kết quả và cleanup. Nếu mỗi bước tự bắt đầu một timeout 2 giây, tổng thời gian có thể vượt 2 giây nhiều lần.

## 2. Vì sao cần cả hai lớp giới hạn?

Timeout riêng bảo vệ một thao tác khỏi bị treo quá lâu. Deadline bảo vệ mục tiêu end-to-end của request.

Chỉ có timeout riêng có thể tạo ra tổng thời gian quá dài. Chỉ có deadline tổng có thể chưa đủ nếu một thao tác không kiểm tra deadline hoặc không có timeout nội bộ; request có thể giữ tài nguyên cho đến khi code quay lại điểm kiểm tra.

Một thiết kế tốt dùng deadline làm ngân sách tổng và đặt timeout từng thao tác không vượt phần thời gian còn lại.

## 3. Các giai đoạn thường cần timeout

| Giai đoạn | Tài nguyên có thể bị giữ | Timeout cần xem |
|---|---|---|
| Queue admission | Request context, thread hoặc task metadata | Admission/enqueue timeout |
| Queue wait | Pending task, payload, future | Queue wait deadline |
| Executor scheduling | Worker capacity, task reference | Scheduling/admission timeout |
| Pool acquisition | Caller thread, waiter slot | Connection/client acquire timeout |
| DNS resolution | Request và resolver resources | DNS timeout nếu API hỗ trợ |
| TCP connect | Socket attempt và connect state | Connect timeout |
| TLS handshake | Socket, crypto buffers, CPU | Handshake timeout nếu API hỗ trợ |
| Request write | Connection và outbound buffers | Write timeout hoặc operation deadline |
| Wait for headers | Connection/stream | Response/header timeout |
| Body read | Socket/stream, direct buffer | Read idle timeout và body deadline |
| Database query | Connection, statement, transaction | Query/network/transaction timeout |
| Application processing | Heap, CPU, buffer, thread | Processing deadline |
| Shutdown | Worker, connection, resource lease | Grace period |

Không phải thư viện nào cũng cho cấu hình timeout riêng ở mọi giai đoạn. Hãy hiểu chính xác API đang giới hạn điều gì.

## 4. Connect timeout không phải request timeout

Connect timeout giới hạn thời gian thiết lập transport connection. Nó thường bao gồm một phần của quá trình TCP connect và có thể có cách tính riêng cho DNS hoặc proxy tùy thư viện.

Request timeout có phạm vi rộng hơn, thường bao gồm thời gian gửi request và nhận response theo contract của client. Nhưng một số API định nghĩa timeout chỉ cho một phần operation hoặc không bao trùm việc ứng dụng xử lý body sau khi response đã được giao.

Không giả định tên thuộc tính phản ánh đầy đủ phạm vi. Đọc tài liệu của client và kiểm thử với server cố tình chậm ở từng giai đoạn.

## 5. Read timeout có thể là timeout giữa các lần nhận dữ liệu

Một số socket/client API dùng read timeout để giới hạn khoảng thời gian chờ dữ liệu tiếp theo. Nếu server gửi một phần dữ liệu đều đặn, mỗi lần read có thể hoàn tất trước timeout dù tổng thời gian truyền body kéo dài rất lâu.

Ví dụ read timeout 1 giây không nhất thiết có nghĩa toàn bộ response phải hoàn tất trong 1 giây. Một server gửi chunk mỗi 900 ms có thể giữ operation lâu hơn nhiều.

Vì vậy, phân biệt:

- **Read idle timeout:** thời gian tối đa không nhận được dữ liệu.
- **Body deadline:** thời gian tối đa để đọc toàn bộ body.
- **Request deadline:** thời gian tối đa cho toàn bộ request.

Dùng cả idle timeout và deadline tổng khi workload cần giới hạn cả khoảng im lặng lẫn tổng lifetime.

## 6. Pool acquisition timeout bảo vệ người chờ

Khi connection pool đã hết slot, caller phải chờ borrower khác trả connection. Acquisition timeout giới hạn thời gian chờ này.

Nếu timeout quá dài:

- Request thread bị giữ.
- Request context và object liên quan tiếp tục sống.
- Pending waiter tăng.
- Deadline còn ít thời gian hơn cho query thực tế.
- Khi pool phục hồi, một đợt caller chờ có thể cùng thức dậy và tạo tải đột biến.

Pool timeout nên ngắn hơn hoặc bằng phần deadline còn lại. Nếu request đã hết deadline, không bắt đầu chờ pool.

## 7. Query timeout không phải transaction deadline

JDBC Statement.setQueryTimeout() giới hạn thời gian thực thi một câu lệnh theo khả năng driver/database. API JDBC nhận đơn vị giây; hành vi hủy câu lệnh và độ chính xác phụ thuộc driver.

Một transaction có thể chạy nhiều câu SQL. Nếu mỗi câu có query timeout 2 giây, transaction gồm 5 câu vẫn có thể chạy lâu hơn 2 giây.

Transaction timeout cần giới hạn toàn bộ transaction theo framework hoặc database. Khi timeout, ứng dụng phải xác định transaction đã rollback chưa, connection còn hợp lệ không và có cần loại connection khỏi pool hay không.

## 8. Timeout cần gắn với request deadline

Giả sử request còn 400 ms nhưng pool acquisition timeout cấu hình cố định là 2 giây. Request có thể chờ thêm 2 giây dù đã hết ngân sách end-to-end.

Ở mỗi ranh giới, hãy tính thời gian còn lại rồi áp dụng giới hạn nhỏ hơn giữa:

- Timeout tối đa được cấu hình cho thao tác.
- Thời gian còn lại của deadline.
- Ngân sách được phân bổ cho phase đó.

Một thao tác không được tự cấp lại toàn bộ timeout request.

## 9. Dùng monotonic clock để đo deadline trong process

Trong Java, System.nanoTime() phù hợp để đo duration và deadline nội bộ vì nó không phụ thuộc đồng hồ lịch. System.currentTimeMillis() có thể thay đổi khi hệ thống đồng bộ hoặc điều chỉnh giờ.

Một helper đơn giản:

~~~java
final class Deadline {
    private final long deadlineNanos;

    private Deadline(long deadlineNanos) {
        this.deadlineNanos = deadlineNanos;
    }

    static Deadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        return new Deadline(System.nanoTime() + budget.toNanos());
    }

    long remainingNanos() {
        return deadlineNanos - System.nanoTime();
    }

    Duration remaining() {
        long nanos = remainingNanos();
        return nanos <= 0 ? Duration.ZERO : Duration.ofNanos(nanos);
    }

    Duration cap(Duration phaseMaximum) throws TimeoutException {
        if (phaseMaximum.isNegative() || phaseMaximum.isZero()) {
            throw new IllegalArgumentException("phaseMaximum must be positive");
        }
        long remaining = remainingNanos();
        if (remaining <= 0) {
            throw new TimeoutException("Request deadline exceeded");
        }

        return Duration.ofNanos(
                Math.min(remaining, phaseMaximum.toNanos())
        );
    }
}
~~~

Ví dụ lược bỏ kiểm tra duration quá lớn và các import. Khi triển khai thực tế, xác thực timeout dương, tránh duration vượt phạm vi biểu diễn của toNanos(), và chỉ dùng deadline này trong cùng process/JVM. Phép trừ giữa các mốc nanoTime là cách so sánh phù hợp cho duration thực tế.

## 10. Không truyền trực tiếp giá trị nanoTime sang service khác

Giá trị System.nanoTime() chỉ có ý nghĩa trong clock domain của process hiện tại. Không gửi con số đó sang service khác rồi so sánh với nanoTime() của máy nhận.

Khi truyền deadline qua network, có thể:

- Gửi **remaining timeout** dưới dạng duration theo contract đã thống nhất.
- Gửi absolute wall-clock deadline nếu các hệ thống có đồng bộ clock và chấp nhận xử lý clock skew.
- Dùng deadline propagation tích hợp sẵn của RPC framework.

Remaining timeout thường dễ áp dụng hơn nếu mỗi hop trừ phần thời gian đã tiêu thụ. Tuy nhiên, network transit và scheduling delay vẫn phải được tính; không reset lại full budget tại mỗi service.

## 11. Deadline propagation qua nhiều service

Ví dụ request đi qua API Gateway, Order Service, Inventory Service và Database. Nếu mỗi service đặt timeout 2 giây độc lập, request có thể mất nhiều giây hơn mục tiêu ban đầu.

Một mô hình propagation:

1. Gateway nhận request và tạo deadline 2 giây.
2. Trước khi gọi Order Service, gateway gửi phần thời gian còn lại.
3. Order Service trừ thời gian nhận request, queue wait và xử lý nội bộ.
4. Trước khi gọi Inventory, Order Service truyền phần còn lại.
5. Database operation nhận phần budget phù hợp với phase query.
6. Mọi tầng dừng nhận việc mới khi deadline hết.

Protocol cụ thể có thể dùng gRPC deadline, timeout header nội bộ hoặc metadata riêng. Hai bên phải thống nhất đơn vị, semantics và giới hạn tối đa để tránh nhận timeout vô hạn hoặc giá trị bất hợp lệ.

## 12. Phân bổ ngân sách thời gian theo phase

Có thể chia request budget thành các phase để dành đủ thời gian cho bước quan trọng:

| Phase | Ví dụ ngân sách | Ghi chú |
|---|---:|---|
| Queue/admission | 100 ms | Không để request chờ quá lâu |
| Pool acquisition | 150 ms | Giới hạn waiter |
| Connect/TLS | 300 ms | Chỉ áp dụng khi cần tạo connection |
| Remote operation | 900 ms | Gọi dependency |
| Body/process | 350 ms | Đọc và xử lý kết quả |
| Cleanup/response reserve | 200 ms | Trả lease, ghi response, cleanup |

Các con số chỉ minh họa. Không cộng các timeout cố định một cách máy móc nếu phase không phải lúc nào cũng xảy ra; ví dụ connection đã được reuse thì không cần connect/TLS. Deadline tổng vẫn là giới hạn cuối cùng, còn phase cap là giới hạn cục bộ.

## 13. Giữ lại thời gian cho cleanup và trả response

Nếu tiêu thụ hết deadline vào query hoặc remote call, ứng dụng có thể không còn thời gian để rollback, đóng stream, trả connection hoặc ghi response lỗi.

Có thể dành một phần ngân sách cho:

- Cancel operation và chờ xác nhận dừng.
- Rollback transaction.
- Close response body và release buffer.
- Trả connection lease.
- Ghi log/trace tối thiểu.
- Serialize response hoặc trả status lỗi.

Cleanup không phải lúc nào cũng có thể bị cắt ngay tại deadline. Resource cleanup cần được thiết kế bounded và có policy riêng; không để cleanup block vô hạn.

## 14. Timeout khi chờ Future

Future.get(timeout, unit) giới hạn thời gian caller chờ kết quả:

~~~java
try {
    long remaining = deadline.remainingNanos();
    if (remaining <= 0) {
        throw new TimeoutException("Request deadline exceeded");
    }
    return future.get(remaining, TimeUnit.NANOSECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true);
    throw timeout;
}
~~~

get() timeout chỉ có nghĩa caller ngừng chờ kết quả trong khoảng thời gian đó. cancel(true) yêu cầu hủy computation theo contract của Future, nhưng không bảo đảm mọi tác vụ nền, I/O native hoặc remote server dừng tức thì.

Task cần hỗ trợ cancellation, kiểm tra interrupt hoặc token hủy, và cleanup resource trong finally. Nếu task đang giữ connection hoặc buffer, không release từ timeout callback khi worker vẫn còn truy cập.

## 15. CompletableFuture timeout không thay thế cancellation

Các tiện ích như orTimeout() có thể hoàn tất CompletableFuture bằng TimeoutException sau một khoảng thời gian. Điều đó không tự chứng minh operation nền đã dừng.

Với client bất đồng bộ, cần hiểu:

- Future nào đại diện cho operation transport thực tế?
- Timeout wrapper chỉ kết thúc việc chờ hay gửi cancel xuống client?
- Response body đã được giao cho application chưa?
- Nếu body stream đã mở, ai đóng stream?
- Callback nào chịu trách nhiệm release permit và buffer?
- Khi service shutdown, operation còn pending được xử lý thế nào?

Đặt timeout và cancellation ở đúng operation. Nếu chỉ timeout một future bọc ngoài, request có thể báo lỗi nhưng task vẫn chạy, giữ thread, socket và connection pool slot.

## 16. Timeout không phải cơ chế kill thread

Java không có cách an toàn để cưỡng bức dừng tùy ý một thread đang chạy. Thread.interrupt() chỉ đặt interrupt status và có tác dụng khi code hoặc blocking API phản ứng với interrupt.

Một task CPU-bound cần kiểm tra Thread.currentThread().isInterrupted() hoặc token cancellation tại các điểm an toàn. Một task đang gọi thư viện native có thể không phản ứng ngay. Không dùng Thread.stop() để cưỡng bức hủy.

Vì vậy, thiết kế timeout phải đi cùng cooperative cancellation, API có timeout riêng và ownership cleanup. Nếu operation không thể dừng, cần giới hạn concurrency và cô lập nó để tránh chiếm hết tài nguyên.

## 17. Hủy HTTP request và response body

Khi HTTP request timeout:

- Client có thể cancel exchange hoặc đóng stream theo protocol.
- Server có thể vẫn tiếp tục xử lý nếu chưa nhận được cancellation.
- Với HTTP/2 hoặc HTTP/3, stream có thể được reset trong khi connection tiếp tục phục vụ stream khác.
- Nếu response body đã được trả dưới dạng InputStream, caller vẫn phải đóng stream khi dừng đọc.
- Nếu body đã được buffer thành byte[] hoặc String, không còn stream mở nhưng object vẫn tiêu thụ heap khi còn reference.

Timeout request và cleanup body là hai việc cần phối hợp. Không giữ response body mở sau khi caller đã bỏ kết quả.

## 18. Timeout với JDBC và connection pool

Một database operation có nhiều timeout độc lập:

| Timeout | Giới hạn |
|---|---|
| Pool acquisition | Chờ lấy connection từ pool |
| Driver connect | Thiết lập kết nối vật lý |
| Validation | Kiểm tra connection |
| Statement query | Thực thi câu lệnh SQL |
| Network timeout | Chờ thao tác database network theo driver |
| Transaction timeout | Tổng thời gian transaction |
| Request deadline | Tổng request end-to-end |

JDBC Statement.setQueryTimeout() dùng đơn vị giây và driver có thể triển khai mức chính xác khác nhau. Connection.setNetworkTimeout() dùng millisecond và cần executor; driver phải hỗ trợ đúng contract.

Nếu query timeout xảy ra, không giả định connection luôn sạch và sẵn sàng reuse. Kiểm tra trạng thái transaction, rollback và khả năng driver đánh dấu connection hỏng. Trả connection về pool chỉ sau khi cleanup theo đúng contract.

## 19. Timeout queue và executor

Một task có thể chờ queue lâu hơn phần deadline còn lại. Khi worker lấy task, kiểm tra deadline trước khi bắt đầu công việc tốn tài nguyên.

Nếu task đã hết hạn:

- Không mở connection mới.
- Không gọi dependency.
- Release buffer/permit/lease mà task sở hữu.
- Ghi metric task_expired_before_start.
- Hoàn tất kết quả bằng timeout/cancellation theo contract.

Nếu queue admission đã chờ timeout trước khi task được nhận, không để task vẫn được enqueue sau đó. Cần đồng bộ việc submit và cancellation để tránh task “mồ côi” tiếp tục chạy.

## 20. Retry là một lần tiêu thụ thêm tài nguyên

Retry không phải thao tác miễn phí. Mỗi attempt có thể giữ hoặc tạo:

- Connection và socket.
- Thread hoặc executor slot.
- Request/response buffer.
- Database session và transaction.
- CPU cho serialization, TLS hoặc query.
- Queue slot và trace span.

Khi dependency chậm, retry làm số operation đồng thời tăng và có thể khiến hệ thống quá tải hơn. Retry phải được tính trong deadline tổng và retry budget.

## 21. Chỉ retry lỗi có khả năng tạm thời

Các lỗi thường có thể cân nhắc retry tùy operation:

- Kết nối bị reset hoặc lỗi network tạm thời.
- HTTP 429 hoặc một số 5xx theo contract của service.
- Database failover hoặc lỗi connection transient.
- Queue/broker tạm thời từ chối do overload nếu có backoff.

Các lỗi thường không nên retry mù quáng:

- Validation error hoặc request không hợp lệ.
- Authentication/authorization failure.
- Business rule rejection.
- Serialization/schema error.
- Operation không idempotent mà không có idempotency key.
- Caller đã cancel hoặc deadline đã hết.

Phân loại lỗi phải dựa trên semantics của dependency, không chỉ dựa vào exception class chung.

## 22. Idempotency trước khi retry

Một request có thể đã được server thực hiện side effect nhưng response bị mất trên đường về. Client thấy timeout và retry, khiến thao tác được thực hiện hai lần.

Với operation tạo đơn, trừ tiền hoặc ghi dữ liệu, cần cơ chế idempotency phù hợp:

- Idempotency key ổn định cho cùng một logical request.
- Unique constraint hoặc deduplication record ở server.
- Ghi nhận kết quả để retry có thể nhận lại kết quả cũ.
- Phân biệt retry cùng operation với request nghiệp vụ mới.

Không tạo idempotency key mới cho mỗi attempt; key phải đại diện cho cùng một logical operation.

## 23. Retry budget gồm những giới hạn nào?

Retry budget có thể gồm nhiều lớp:

- **Max attempts:** tổng số lần thử tối đa cho một logical request.
- **Per-attempt timeout:** giới hạn thời gian của mỗi lần thử.
- **Total deadline:** giới hạn tổng thời gian, gồm cả queue, attempts và backoff.
- **Backoff budget:** tổng thời gian được phép chờ giữa attempts.
- **Global retry budget:** giới hạn số retry toàn service trong một cửa sổ thời gian hoặc tỷ lệ so với request thành công.
- **Concurrency budget:** giới hạn số retry đang chạy đồng thời.

Một cấu hình chỉ có maxAttempts mà không có deadline vẫn có thể chạy quá lâu. Một deadline mà không có global retry budget vẫn có thể tạo retry storm khi lượng request đầu vào lớn.

## 24. Exponential backoff và jitter

Exponential backoff tăng khoảng chờ giữa các lần thử:

~~~text
delay cap = min(maxDelay, baseDelay x 2^(attempt - 1))
~~~

Jitter thêm ngẫu nhiên để nhiều client không retry cùng thời điểm:

~~~text
actual delay = random value between 0 and delay cap
~~~

Ví dụ base delay 100 ms, max delay 2 giây:

| Attempt tiếp theo | Delay cap |
|---|---:|
| 2 | 100 ms |
| 3 | 200 ms |
| 4 | 400 ms |
| 5 | 800 ms |
| 6 | 1.600 ms |
| 7 trở đi | 2.000 ms |

Các giá trị là minh họa. Dùng full jitter hoặc chiến lược jitter được thư viện khuyến nghị. Không sleep quá phần deadline còn lại; nếu delay dự kiến cộng với thời gian tối thiểu cho một attempt mới vượt deadline, dừng retry.

## 25. Retry-After và server-directed delay

Một số service trả Retry-After khi rate limit hoặc overload. Client nên tôn trọng hướng dẫn này nếu contract cho phép, nhưng vẫn phải:

- Giới hạn delay tối đa theo policy.
- Kiểm tra deadline còn đủ không.
- Không retry sớm hơn thời điểm được yêu cầu nếu muốn tuân thủ rate limit.
- Thêm jitter khi nhiều client có thể nhận cùng thời điểm.
- Không retry vô hạn chỉ vì server liên tục yêu cầu chờ.

Retry-After có thể biểu diễn số giây hoặc HTTP date. Khi dùng HTTP date, xử lý clock skew và giá trị sai định dạng.

## 26. Global retry budget bằng token bucket

Một retry budget toàn service có thể dùng token bucket. Request đầu tiên không cần token retry; mỗi lần retry tiêu thụ một token. Token được bổ sung theo tốc độ cấu hình.

~~~java
if (!retryTokens.tryAcquire()) {
    throw new RetryBudgetExceededException(
            "Service retry budget exhausted");
}

return performNextAttempt();
~~~

retryTokens là semaphore/token bucket dùng chung cho dependency hoặc service, không tạo mới theo request. Cần định nghĩa tốc độ refill, burst capacity, cách chia budget giữa dependency và cách quan sát số token còn lại.

Global budget giúp giới hạn lượng tải bổ sung khi dependency đang suy giảm. Khi budget cạn, fail fast hoặc trả lỗi gốc theo contract thay vì tiếp tục retry.

## 27. Tránh retry ở nhiều tầng cùng lúc

Nếu API gateway retry 3 lần, service A retry 3 lần và service B retry 3 lần, một logical request có thể tạo tới 27 lần gọi ở tầng sâu trong trường hợp mọi tầng đều retry độc lập.

Nhiều tầng retry làm tải nhân lên và khiến việc xác định attempt khó hơn. Chọn một tầng sở hữu retry policy chính hoặc phối hợp attempt budget xuyên suốt chuỗi service.

Các tầng khác có thể retry các thao tác nội bộ rất hẹp nếu chúng có semantics rõ, nhưng phải tính vào tổng deadline và retry budget của request.

## 28. Không retry khi deadline không còn đủ

Trước mỗi lần retry, cần kiểm tra:

1. Lỗi hiện tại có transient và retryable không?
2. Logical operation có idempotent hoặc được bảo vệ bằng idempotency key không?
3. Global retry budget còn token không?
4. Deadline còn đủ cho backoff và một attempt có cơ hội hoàn tất không?
5. Attempt mới có làm dependency đang quá tải nặng hơn không?

Nếu deadline chỉ còn 20 ms nhưng connect timeout tối thiểu là 100 ms, retry không có ý nghĩa. Dừng sớm và trả lỗi có thể giúp giải phóng thread, queue và connection capacity.

Ngân sách cho một attempt có thể được tính bằng phần nhỏ hơn giữa timeout tối đa của attempt và thời gian còn lại sau khi dành cleanup reserve:

~~~java
long remaining = deadline.remainingNanos();
long cleanupReserve = cleanupBudget.toNanos();
long usableForAttempt = remaining - cleanupReserve;

if (usableForAttempt <= 0) {
    throw new TimeoutException("Insufficient budget for another attempt");
}

long attemptNanos = Math.min(
        perAttemptMaximum.toNanos(),
        usableForAttempt
);
Duration attemptBudget = Duration.ofNanos(attemptNanos);
~~~

Ví dụ lược bỏ kiểm tra overflow và cách truyền attemptBudget vào client cụ thể. Nếu cần backoff trước attempt, trừ cả delay dự kiến khỏi remaining budget trước khi tính attemptNanos.

## 29. Hedged request cũng tiêu thụ retry budget

Hedging gửi một bản sao request tới replica khác khi attempt đầu chậm hơn ngưỡng, nhằm giảm tail latency. Đây là một dạng speculative duplicate và làm tăng concurrency/tải.

Chỉ dùng khi:

- Operation idempotent hoặc có deduplication.
- Có nhiều replica độc lập đủ capacity.
- Ngưỡng hedge dựa trên latency distribution.
- Có giới hạn số hedge và global budget.
- Khi một kết quả thắng, các attempt còn lại được cancel và cleanup.
- Đo được tỷ lệ hedge, kết quả thắng và tải phát sinh.

Hedging có thể làm service đang chậm càng quá tải nếu kích hoạt hàng loạt. Không bật như giải pháp mặc định cho mọi timeout.

## 30. Circuit breaker, bulkhead và retry phối hợp với nhau

Ba cơ chế có mục tiêu khác nhau:

| Cơ chế | Vai trò |
|---|---|
| Timeout/deadline | Giới hạn thời gian giữ operation |
| Retry budget | Giới hạn số lần và lượng tải thử lại |
| Circuit breaker | Ngừng gọi dependency đang thất bại kéo dài |
| Bulkhead | Giới hạn concurrency và cô lập tài nguyên |
| Rate limiter | Giới hạn tốc độ request |
| Load shedding | Từ chối công việc khi không còn capacity |

Khi dependency hỏng, circuit breaker có thể mở để request mới fail fast. Bulkhead giới hạn số request đang chờ hoặc chạy. Retry budget kiểm soát lượng attempt bổ sung khi lỗi tạm thời. Các cơ chế cần chia sẻ metrics và deadline semantics.

## 31. Timeout và retry ảnh hưởng đến concurrency

Theo Little’s Law, concurrency trung bình gần bằng arrival rate nhân với latency trung bình:

~~~text
in-flight requests ~= requests per second x average request duration
~~~

Ví dụ 500 request/giây với latency trung bình 2 giây có khoảng 1.000 request đang in-flight. Nếu timeout bị tăng từ 2 lên 10 giây trong khi dependency không phản hồi, số request đang giữ context/connection/queue slot có thể tăng đáng kể.

Retry làm tăng số attempt trên mỗi logical request. Vì vậy, timeout dài và retry nhiều có thể làm thread, buffer, socket và connection pool cạn nhanh hơn.

## 32. Metrics cần theo dõi

Một dashboard timeout/retry nên có:

| Metric | Ý nghĩa |
|---|---|
| request_deadline_exceeded_total | Request vượt deadline tổng |
| operation_timeout_total | Timeout theo phase |
| pool_acquire_timeout_total | Timeout chờ pool |
| connect_timeout_total | Timeout kết nối |
| response_header_timeout_total | Timeout chờ headers |
| body_read_idle_timeout_total | Timeout do không có dữ liệu |
| task_queue_wait_seconds | Thời gian task chờ |
| request_duration_seconds | Latency end-to-end |
| request_remaining_budget_ms | Ngân sách còn lại ở các phase |
| retry_attempt_total | Số attempt bổ sung |
| retry_budget_exhausted_total | Retry bị chặn do hết budget |
| retry_backoff_seconds | Thời gian chờ giữa attempts |
| retry_success_total | Retry cuối cùng thành công |
| retry_exhausted_total | Hết attempt/deadline mà chưa thành công |
| hedged_request_total | Số request hedge |
| cancellation_total | Operation được yêu cầu hủy |
| cancellation_lag_seconds | Thời gian từ yêu cầu hủy đến khi operation thực sự kết thúc |

Tên metric là gợi ý. Dùng label cardinality thấp như dependency, phase, error class và outcome. Không dùng request ID, full URL hoặc user ID làm metric label.

## 33. Log và trace để tìm phase chậm

Một timeout log hữu ích nên cho biết:

- Logical request hoặc trace ID trong log/trace, không dùng làm metric label.
- Dependency và operation.
- Phase timeout xảy ra.
- Configured phase timeout.
- Deadline còn lại tại lúc bắt đầu phase.
- Elapsed time.
- Attempt number và retry budget state.
- Operation có được cancel hay không.
- Resource có được release/close thành công không.

Distributed trace nên thể hiện queue wait, pool acquire, connect, remote call, body read và retry attempt riêng. Một span tổng dài không cho biết resource bị giữ ở giai đoạn nào.

Không log secret, credential, full payload hoặc thông tin nhạy cảm chỉ để chẩn đoán timeout.

## 34. Quy trình thiết kế timeout và retry

1. **Định nghĩa SLA/deadline:** thời gian tối đa logical request được phép tồn tại.
2. **Liệt kê phases:** queue, pool, connect, TLS, remote call, body, processing và cleanup.
3. **Đặt phase caps:** timeout riêng không vượt deadline còn lại.
4. **Truyền deadline:** qua executor và các service; không reset budget.
5. **Thiết kế cancellation:** xác định API thực sự dừng operation và owner cleanup.
6. **Chọn retryable errors:** dựa trên semantics dependency.
7. **Bảo đảm idempotency:** trước khi retry side effect.
8. **Đặt retry budget:** attempts, backoff, global tokens và concurrency.
9. **Phối hợp resilience:** circuit breaker, bulkhead, rate limit và load shedding.
10. **Đo và kiểm thử:** phase latency, timeout, cancellation lag, retry amplification và resource release.

## 35. Checklist review

- [ ] Request có deadline tổng hữu hạn.
- [ ] Timeout từng phase được định nghĩa rõ và không vượt remaining budget.
- [ ] Deadline nội bộ dùng monotonic clock.
- [ ] Không truyền trực tiếp System.nanoTime() sang process khác.
- [ ] Cross-service propagation dùng remaining budget hoặc protocol deadline có contract.
- [ ] Phân biệt connect, read idle, body, pool acquire, query và transaction timeout.
- [ ] Queue wait và pool wait tiêu thụ cùng deadline.
- [ ] Có thời gian dự phòng cho cancellation, cleanup và response.
- [ ] Timeout không bị coi là bằng chứng task đã dừng.
- [ ] Cancellation được truyền tới operation thực tế.
- [ ] Resource chỉ được release sau khi owner không còn truy cập.
- [ ] Retry chỉ áp dụng cho lỗi transient và operation an toàn.
- [ ] Side effect có idempotency/deduplication khi cần.
- [ ] Có exponential backoff, jitter và respect Retry-After theo policy.
- [ ] Có max attempts, total deadline và global retry budget.
- [ ] Không retry ở nhiều tầng gây khuếch đại tải.
- [ ] Circuit breaker/bulkhead/load shedding phối hợp với retry.
- [ ] Metrics phân biệt timeout theo phase, retry, budget exhaustion và cancellation lag.
- [ ] Đã test slow DNS/connect, slow headers/body, pool saturation, query timeout, cancel và shutdown.

Timeout theo thao tác giúp giới hạn một bước có thể giữ tài nguyên; deadline giúp toàn bộ request kết thúc trong ngân sách thời gian; retry budget giới hạn tải phát sinh khi thử lại. Hãy tạo deadline một lần, truyền phần thời gian còn lại qua mọi tầng, đặt timeout phase không vượt ngân sách đó và chỉ retry khi operation an toàn, còn đủ thời gian cùng retry capacity. Quan trọng nhất, timeout phải dẫn tới cancellation và cleanup có ownership rõ ràng để task đã hết hạn không tiếp tục giữ thread, socket, connection hoặc buffer.

