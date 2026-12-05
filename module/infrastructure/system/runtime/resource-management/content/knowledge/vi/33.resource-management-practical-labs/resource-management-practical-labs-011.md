# Thiết kế deadline và retry budget cho chuỗi lời gọi dịch vụ

## 1. Mục tiêu của bài thực hành

Một request thường đi qua nhiều thành phần trước khi trả kết quả: gateway, service xử lý nghiệp vụ, cache, database và một hoặc nhiều API downstream. Mỗi bước có thể có queue, pool acquisition, DNS, kết nối, xử lý và truyền dữ liệu. Nếu mỗi bước tự đặt timeout độc lập mà không chia sẻ ngân sách chung, tổng thời gian có thể vượt xa deadline mà client chấp nhận.

Retry làm tình hình phức tạp hơn. Một lời gọi thất bại có thể được gửi lại, nhưng attempt mới vẫn tiêu thụ connection, thread, CPU và capacity của downstream. Khi nhiều tầng cùng retry, một request ban đầu có thể tạo ra nhiều request phụ và khuếch đại tải đúng lúc hệ thống đang suy giảm.

Bài thực hành này thiết kế hai giới hạn phối hợp:

- **Deadline** giới hạn thời gian tối đa từ lúc nhận request tới lúc hoàn tất hoặc hủy công việc.
- **Retry budget** giới hạn số lần hoặc tỷ lệ attempt bổ sung được phép tạo ra khi lỗi tạm thời.

Sau bài thực hành, người học có thể lập ngân sách thời gian cho một chuỗi gọi tuần tự/song song, truyền deadline qua ranh giới service, đặt timeout cho từng giai đoạn, quyết định lỗi nào được retry, bảo vệ thao tác không idempotent và xác nhận retry không làm cạn connection pool, thread hoặc queue.

## 2. Deadline khác timeout như thế nào?

Timeout thường giới hạn một thao tác hoặc một lần chờ. Ví dụ: chờ lấy connection tối đa 100 ms, connect tối đa 200 ms hoặc chờ response tối đa 300 ms.

Deadline là thời điểm cuối cùng mà toàn bộ công việc còn giá trị. Khi deadline hết, các bước còn lại phải dừng hoặc trả kết quả timeout. Một deadline có thể bao gồm nhiều timeout con và thời gian backoff giữa các attempt.

Ví dụ, một request có deadline 900 ms. Nó dùng 80 ms để xử lý đầu vào, 120 ms để chờ pool, 250 ms gọi service B và 200 ms gọi service C. Nếu B retry sau một lỗi, thời gian retry và backoff vẫn nằm trong 900 ms. Không được bắt đầu lại một timeout 900 ms cho mỗi hop.

| Khái niệm | Phạm vi | Câu hỏi cần trả lời |
|---|---|---|
| Connect timeout | Một lần thiết lập kết nối | Bao lâu thì bỏ kết nối chưa thiết lập được? |
| Pool acquisition timeout | Một lần chờ resource trong pool | Bao lâu thì bỏ việc chờ connection/permit? |
| Read/response timeout | Một lần chờ dữ liệu phản hồi | Bao lâu không có response thì dừng? |
| Per-attempt timeout | Một lần gọi downstream | Một attempt được phép chiếm bao lâu? |
| Overall deadline | Toàn request hoặc workflow | Kết quả còn giá trị tới thời điểm nào? |
| Retry budget | Các attempt bổ sung | Hệ thống được phép tạo thêm bao nhiêu tải do retry? |

Một socket read timeout có thể chỉ giới hạn khoảng chờ giữa hai lần đọc, tùy client. Nếu response truyền từng phần, tổng thời gian vẫn có thể vượt deadline. Vì vậy, cần timeout ở cấp request/call và cơ chế cancellation, ngoài timeout ở từng thao tác I/O.

## 3. Vẽ call chain và xác định điểm tiêu thụ thời gian

Trước khi chọn số timeout, vẽ đường đi thực tế của request. Ví dụ:

    Client
      |
      v
    API Gateway
      |
      v
    Order Service
      |----> Cache
      |
      |----> Inventory Service
      |          |
      |          +----> Inventory Database
      |
      +----> Payment Service

Với từng hop, ghi:

- Queue hoặc executor wait trước khi bắt đầu xử lý.
- Semaphore/bulkhead permit acquisition.
- Connection pool acquisition.
- DNS, TCP connect và TLS handshake nếu có.
- Thời gian xử lý phía server.
- Response transfer và deserialize.
- Retry/backoff có thể xảy ra.
- Cleanup và serialization trước khi trả response.

Một distributed trace nên thể hiện span của pool wait, downstream call và retry attempt riêng biệt. Nếu chỉ có một span lớn cho toàn bộ client call, khó biết thời gian đã mất ở queue, connect hay xử lý remote.

Không cộng thời gian của các hop song song như thể chúng chạy tuần tự. Với fan-out song song, thời gian chờ thường bị chi phối bởi nhánh chậm nhất cộng phần phối hợp; tuy nhiên mỗi nhánh vẫn tiêu thụ resource và phải được hủy khi kết quả không còn cần thiết.

## 4. Chọn deadline tổng theo SLO

Deadline của request nên xuất phát từ hợp đồng latency với caller và SLO của endpoint. Không chọn một timeout tùy ý cho từng thư viện rồi cộng lại.

Giả sử endpoint có latency objective 1 giây. Có thể chia ngân sách minh họa:

| Công đoạn | Budget |
|---|---:|
| Gateway, auth và queue admission | 80 ms |
| Xử lý local tại service A | 70 ms |
| A gọi service B, gồm pool/connect/response | 330 ms |
| B xử lý local và gọi service C | 300 ms |
| Serialize response và network return | 100 ms |
| Reserve cho cleanup/scheduling variance | 120 ms |
| **Tổng** | **1.000 ms** |

Đây là một cách phân bổ ban đầu, không phải cấu hình mặc định. Cần dùng trace percentile, latency budget và dependency SLO để hiệu chỉnh. Không nên phân bổ mỗi dependency theo p99 độc lập rồi cộng tất cả p99; tổng phân bố của chuỗi có thể khác đáng kể. Kiểm thử end-to-end mới xác nhận được xác suất toàn request vượt deadline.

Dành một phần thời gian cho cleanup, trả connection về pool, ghi kết quả và gửi response. Nếu dùng hết deadline cho remote call, ứng dụng có thể biết kết quả quá muộn để trả response đúng hạn.

### 4.1. Deadline phải ngắn hơn hoặc bằng deadline của caller

Một service không nên tiếp tục làm việc lâu hơn thời gian caller còn chờ kết quả. Nếu gateway còn 500 ms, service không được tự cấp cho downstream một timeout mới 2 giây.

Có thể đặt deadline nội bộ ngắn hơn deadline caller một khoảng nhỏ để service có thời gian cleanup và trả lỗi có cấu trúc. Khoảng reserve phụ thuộc framework và network, cần đo trong môi trường thực tế.

### 4.2. Không kéo dài deadline khi retry

Retry không được reset overall deadline. Mọi attempt và backoff đều dùng chung thời điểm kết thúc. Nếu request đã hết deadline, không bắt đầu attempt mới dù retry counter vẫn còn.

## 5. Phân bổ ngân sách cho từng hop

### 5.1. Ngân sách theo phần còn lại

Tại thời điểm bắt đầu một hop:

\[
B_{\text{remaining}} =
D_{\text{request}} - T_{\text{now}}
\]

Trong đó D_request là deadline và T_now là thời điểm hiện tại theo monotonic clock của process.

Timeout cho một attempt nên là giá trị nhỏ hơn giữa timeout cap của dependency và ngân sách còn lại sau khi trừ reserve cần thiết:

\[
T_{\text{attempt}} =
\min(T_{\text{cap}}, B_{\text{remaining}} - T_{\text{reserve}})
\]

Nếu kết quả bằng hoặc nhỏ hơn zero, không bắt đầu lời gọi. Trả deadline exceeded hoặc áp dụng fallback đã định.

Khi tạo deadline dành cho downstream, có thể dùng giá trị nhỏ hơn giữa inbound deadline và local dependency cap, sau đó trừ response/cleanup reserve của service hiện tại. Helper retry chỉ nhận effective deadline đã tính phần reserve này; nếu truyền thẳng deadline ngoài cùng, service có thể tiêu thụ hết thời gian trước khi serialize và trả lỗi cho caller.

### 5.2. Timeout cho các giai đoạn bên trong một hop

Một HTTP/database call có thể tiêu thụ thời gian ở nhiều giai đoạn:

| Giai đoạn | Giới hạn nên có |
|---|---|
| Chờ bulkhead/semaphore | Admission wait timeout |
| Chờ connection pool | Pool acquisition timeout |
| DNS | Resolver timeout/deadline nếu hỗ trợ |
| TCP connect | Connect timeout |
| TLS | Handshake timeout hoặc call deadline |
| Gửi request | Write timeout/call deadline |
| Chờ response | Response/header timeout |
| Đọc body | Read timeout và overall call deadline |
| Parse/deserialize | Cùng request deadline hoặc CPU budget |
| Retry backoff | Không vượt phần deadline còn lại |

Không phải client library nào cũng expose mọi timeout riêng. Khi thiếu timeout cho một pha, overall call deadline và cancellation phải bao phủ pha đó. Ghi rõ timeout nào là per-operation và timeout nào là tổng.

### 5.3. Không để queue wait nằm ngoài deadline

Nếu request đợi executor hoặc connection pool trước khi bắt đầu call, khoảng chờ đó vẫn tiêu thụ deadline. Không bắt đầu lại đồng hồ khi task được worker nhận.

Nếu queue wait đã dùng hết ngân sách, reject sớm thay vì thực hiện một công việc gần như chắc chắn không thể hoàn thành đúng hạn.

## 6. Dùng monotonic clock trong process

Wall clock có thể thay đổi do NTP correction, chỉnh giờ hoặc clock skew. Đo elapsed time trong một process nên dùng monotonic clock, ví dụ System.nanoTime() trên Java.

Không so sánh hai timestamp nanoTime từ hai process khác nhau. Giá trị này chỉ có ý nghĩa tương đối trong cùng một JVM/process.

Một helper Java tối giản:

    import java.time.Duration;

    final class Deadline {
        private final long deadlineNanos;

        private Deadline(long deadlineNanos) {
            this.deadlineNanos = deadlineNanos;
        }

        static Deadline after(Duration budget) {
            if (budget.isZero() || budget.isNegative()) {
                throw new IllegalArgumentException("budget must be positive");
            }
            long nanos;
            try {
                nanos = budget.toNanos();
            } catch (ArithmeticException overflow) {
                throw new IllegalArgumentException("budget is too large", overflow);
            }
            return new Deadline(System.nanoTime() + nanos);
        }

        long remainingNanos() {
            return Math.max(0L, deadlineNanos - System.nanoTime());
        }

        Duration remaining() {
            return Duration.ofNanos(remainingNanos());
        }

        boolean expired() {
            return remainingNanos() == 0L;
        }
    }

Đoạn code minh họa giả định budget có độ dài thực tế và không vượt giới hạn biểu diễn nanosecond của Duration. Trong thư viện dùng chung, cần validate overflow và chuẩn hóa đơn vị.

Mỗi service tạo deadline local khi nhận request. Khi gọi downstream, nó truyền deadline/remaining budget theo giao thức; service nhận tạo monotonic deadline mới từ thông tin đã nhận.

## 7. Truyền deadline qua ranh giới service

### 7.1. Không truyền System.nanoTime()

Không gửi giá trị System.nanoTime() qua HTTP/gRPC như một timestamp toàn cục. Hai process có origin monotonic clock khác nhau, nên phép trừ ở process nhận không có ý nghĩa.

Ưu tiên cơ chế deadline native của RPC framework. Ví dụ, gRPC hỗ trợ deadline và propagation theo ngữ nghĩa framework; dùng API chính thức để deadline của caller được truyền xuống và phần thời gian đã trôi được tính đúng.

### 7.2. Giao thức HTTP tự định nghĩa

Nếu dùng HTTP và header nội bộ, chọn một định dạng có hợp đồng rõ ràng:

- Absolute deadline theo epoch/UTC, kèm yêu cầu đồng bộ clock và giới hạn clock skew; hoặc
- Remaining timeout theo đơn vị rõ ràng, đồng thời thiết kế để transport/queue delay không làm ngân sách bị cộng lại ở mỗi hop.

Với absolute deadline, service nhận chuyển sang monotonic deadline local sau khi kiểm tra timestamp, clock skew và maximum allowed horizon. Không tin một client bên ngoài có thể yêu cầu deadline hàng phút hoặc hàng giờ nếu endpoint chỉ hỗ trợ vài giây.

Với remaining timeout, cần trừ thời gian đã trôi trong transport/queue bằng cơ chế propagation được framework hỗ trợ hoặc bằng thông tin thời gian gửi/nhận đáng tin cậy. Nếu chỉ nhận một con số 500 ms rồi bắt đầu đồng hồ mới 500 ms, mỗi hop có thể vô tình kéo dài deadline.

Không để client tự chọn timeout vô hạn. Server phải clamp vào policy tối đa của endpoint.

### 7.3. Giữ nguyên deadline qua async boundary

Khi chuyển request sang executor, callback hoặc message handler, mang theo deadline context. Không tạo deadline mới khi task bắt đầu chạy.

Nếu message broker hỗ trợ message expiry/deadline, cấu hình TTL hoặc expiration phù hợp và vẫn kiểm tra deadline ở consumer. Message có thể nằm trong queue lâu hơn thời gian caller còn chờ.

## 8. Phân bổ deadline cho lời gọi tuần tự và song song

### 8.1. Chuỗi tuần tự

Với A gọi B rồi B gọi C, B nhận phần ngân sách còn lại từ A. B dành một phần cho local processing và chỉ cấp phần còn lại cho C.

Ví dụ:

- Request deadline tổng: 900 ms.
- A đã dùng 180 ms trước khi gọi B.
- B nhận khoảng 720 ms còn lại.
- B reserve 80 ms cho local processing/response.
- B cấp tối đa 640 ms cho C.

Nếu B retry C, các attempt và backoff đều nằm trong 640 ms. B không được tạo thêm 640 ms cho mỗi attempt.

### 8.2. Fan-out song song

Nếu A gọi B, C và D song song, cả ba nhánh dùng chung deadline của request. Không cấp 700 ms riêng cho từng nhánh nếu request chỉ còn 700 ms tổng.

Khi một nhánh thất bại và kết quả không thể hoàn thành, quyết định rõ có cần các nhánh còn lại không. Nếu không, cancel các nhánh đang chạy để trả connection, worker và memory sớm.

Với kết quả kiểu quorum hoặc partial response, định nghĩa rõ số nhánh tối thiểu, thời gian chờ và dữ liệu fallback. Không chờ vô hạn nhánh chậm chỉ vì một nhánh khác đã thành công.

### 8.3. Hủy công việc con

Khi caller cancel hoặc deadline hết:

- Hủy future/task đang chờ.
- Gửi cancellation tới HTTP/RPC client nếu hỗ trợ.
- Cancel query hoặc statement theo API driver.
- Ngừng retry/backoff.
- Không đưa kết quả muộn vào cache nếu nó đã lỗi thời.
- Đóng response body và trả connection về pool.
- Release semaphore/permit trong finally hoặc callback completion thực tế.

Interrupt không bảo đảm mọi I/O driver dừng ngay. Cần timeout ở client/driver và theo dõi resource được giải phóng sau cancellation.

## 9. Thiết kế retry budget

### 9.1. Giới hạn attempt trên mỗi request

Retry budget có thể bắt đầu bằng số attempt tối đa, bao gồm attempt đầu hay chỉ attempt bổ sung phải được ghi rõ.

Ví dụ policy: tối đa 3 attempt tổng cộng, nghĩa là 1 attempt ban đầu và tối đa 2 retry. Không gọi cấu hình này là "3 retries" vì cách hiểu khác nhau.

Attempt limit là lớp bảo vệ đơn giản, nhưng chưa đủ khi traffic rất lớn. Nếu một triệu request đều được retry hai lần, downstream có thể nhận thêm hai triệu call.

### 9.2. Budget toàn service/dependency

Bổ sung retry budget ở phạm vi service hoặc dependency. Có thể dùng token bucket:

- Mỗi dependency có bucket riêng với capacity tối đa và refill rate xác định.
- Mỗi retry attempt tiêu thụ một token; attempt đầu không tiêu thụ retry token.
- Khi bucket hết token, trả lỗi/fallback thay vì tạo attempt bổ sung.
- Có thể refill theo thời gian hoặc cấp lại một lượng nhỏ khi request thành công; phải giới hạn bucket capacity để không tích lũy burst vô hạn.

Một chỉ số để theo dõi là:

\[
RetryRatio = \frac{RetryAttempts}{InitialAttempts}
\]

Định nghĩa cửa sổ, phạm vi dependency và cách đếm initial attempt nhất quán. Retry ratio thấp ở fleet-wide vẫn có thể che giấu một dependency hoặc một pod đang retry quá nhiều, vì vậy cần drill-down theo dependency/instance.

Một policy minh họa là cho phép retry không vượt quá 5% số request ban đầu trong một cửa sổ, hoặc giới hạn tối đa 30 retry/giây tới một dependency với bucket capacity 10 token. Con số thực tế phải dựa trên capacity và failure mode. Ratio limit và token bucket có thể dùng cùng nhau: ratio bảo vệ theo lượng traffic gốc, bucket giới hạn burst tức thời.

Theo dõi retry ratio và retry QPS theo dependency. Nếu lỗi downstream tăng, retry budget cần cạn dần và giảm tải thay vì tăng số attempt.

### 9.3. Chỉ một tầng sở hữu retry

Nếu client, service A, service B và SDK đều retry, số request có thể nhân lên theo từng tầng. Với 3 tầng, mỗi tầng cho phép 3 attempt tổng cộng, một request có thể tạo tới 27 attempt ở downstream trong trường hợp xấu.

Chọn một tầng chịu trách nhiệm retry cho từng operation. Các tầng khác truyền deadline/cancellation và trả lỗi có cấu trúc. Nếu SDK bắt buộc có retry, tính attempt của SDK vào retry budget tổng.

## 10. Chọn lỗi nào được retry

Retry chỉ hợp lý khi lỗi có khả năng tạm thời và operation có thể được thực hiện lại an toàn.

| Kết quả/lỗi | Hành vi thường phù hợp |
|---|---|
| Connection reset hoặc lỗi mạng tạm thời | Có thể retry nếu operation an toàn và còn deadline |
| HTTP 502/503/504 | Có thể retry có giới hạn; tôn trọng policy của dependency |
| HTTP 429 | Chỉ retry theo Retry-After/quota và còn deadline |
| Connect timeout | Có thể retry nếu không vượt retry budget |
| Read timeout sau khi gửi request | Kết quả có thể không rõ; chỉ retry khi idempotent/deduplicated |
| Validation/business rejection | Không retry |
| 400/401/403 | Thường không retry; sửa request/credentials |
| Caller cancellation/deadline exceeded | Không retry |
| Circuit breaker open | Không retry ngay; fail fast hoặc fallback |
| Pool acquisition timeout do local overload | Thường reject/backpressure, không retry cùng pool |
| 500 không phân loại | Không mặc định retry mọi lỗi; cần error contract |

Một timeout sau khi gửi lệnh ghi không chứng minh server chưa thực hiện lệnh. Server có thể đã commit rồi nhưng response bị mất. Retry thao tác đó có thể tạo duplicate.

## 11. Idempotency và bảo vệ thao tác ghi

### 11.1. Idempotent operation

Một operation idempotent có thể được thực hiện lặp lại mà kết quả nghiệp vụ tương đương với một lần thực hiện, theo hợp đồng của API.

GET thường được thiết kế an toàn để retry, nhưng vẫn cần xem side effect thực tế. POST tạo order/payment không tự động idempotent.

### 11.2. Idempotency key

Với thao tác ghi có thể retry, caller gửi một idempotency key ổn định cho cùng một logical operation. Server lưu key cùng trạng thái/kết quả trong một phạm vi phù hợp và trả lại kết quả trước đó khi nhận duplicate.

Yêu cầu:

- Key không đổi giữa các attempt của cùng operation.
- Có unique constraint hoặc atomic reservation.
- Gắn với tenant/user/operation scope phù hợp.
- Lưu kết quả đủ lâu so với retry horizon.
- Phân biệt request cùng key nhưng payload khác.
- Không tạo key mới ở mỗi retry.

Idempotency key không thay thế transaction design. Nếu side effect ở database và downstream không cùng transaction, cần outbox, deduplication hoặc workflow/state machine phù hợp.

### 11.3. Retry khi kết quả không rõ

Nếu timeout xảy ra sau khi request đã được gửi, trạng thái có thể là unknown. Trước khi gửi lại lệnh ghi, dùng idempotency key hoặc truy vấn operation status. Không giả định timeout đồng nghĩa thao tác thất bại.

## 12. Backoff và jitter

### 12.1. Exponential backoff

Backoff tăng dần khoảng chờ giữa các attempt:

\[
C_n = \min(C_{\max}, C_0 \times 2^{n-1})
\]

Trong đó C0 là base delay, Cmax là mức trần và n là số thứ tự retry.

Không dùng một delay cố định cho mọi client. Nếu hàng nghìn instance retry đúng 100 ms sau lỗi, chúng có thể tạo một burst đồng bộ.

### 12.2. Full jitter

Full jitter chọn delay ngẫu nhiên trong khoảng từ 0 tới cap:

\[
D_n \sim U(0, C_n)
\]

Ví dụ base 50 ms, max 400 ms: retry thứ nhất chọn ngẫu nhiên 0–50 ms, retry thứ hai 0–100 ms, retry thứ ba 0–200 ms và các lần sau tối đa 0–400 ms.

Jitter giúp phân tán retry nhưng không thay thế retry budget hoặc deadline. Nếu deadline còn 30 ms, không chờ backoff 100 ms rồi retry.

### 12.3. Retry-After

Khi dependency trả Retry-After, tuân thủ giá trị đó nếu operation được phép retry và deadline còn đủ. Clamp theo policy tối đa; nếu thời gian chờ vượt deadline, trả lỗi thay vì chờ.

Không diễn giải Retry-After như lệnh phải retry bất kể trạng thái caller hoặc retry budget.

## 13. Tính toán ví dụ cho chuỗi lời gọi

Giả sử một request có overall deadline 900 ms. Từ trace của workload đại diện, nhóm chọn ngân sách:

| Hạng mục | Budget |
|---|---:|
| Gateway/auth/admission | 60 ms |
| Service A local work | 70 ms |
| A gọi B | 330 ms |
| B local work | 50 ms |
| B gọi C | 240 ms |
| Response/serialization | 70 ms |
| Cleanup và variance reserve | 80 ms |
| **Tổng** | **900 ms** |

Trong 330 ms A gọi B, policy cho phép tối đa 2 attempt tổng cộng. Mỗi attempt có cap 120 ms và backoff full jitter tối đa 30 ms. Tổng worst-case theo cap là:

\[
T_B = 120 + 30 + 120 = 270\text{ ms}
\]

Per-attempt cap 120 ms phải bao gồm admission wait, pool acquisition, connect/TLS, request/response và decode nằm trong client call. Hai attempt tối đa 120 ms cộng backoff 30 ms tiêu thụ 270 ms; 60 ms còn lại là reserve cho scheduling/cleanup trong budget 330 ms. Nếu attempt đầu vượt 120 ms, client chưa thực thi đúng per-attempt timeout; không được tiếp tục retry như thể attempt vẫn nằm trong budget.

Trong 240 ms B gọi C, nếu C có một lần retry thì phải tính cả attempt, backoff và pool wait trong 240 ms. Nếu B đã nhận request với 240 ms còn lại nhưng local work thực tế mất 80 ms, ngân sách C chỉ còn 160 ms, không phải 240 ms.

Con số trong bảng là cap để minh họa. Khi kiểm thử, đo latency distribution và kiểm tra deadline propagation ở từng hop; không coi phép cộng các timeout cấu hình là bằng chứng request luôn kết thúc đúng 900 ms.

## 14. Ví dụ Java: retry có deadline và backoff bounded

Đoạn dưới đây là pseudo-code Java để thể hiện thứ tự kiểm tra. Hàm call phải cấu hình HTTP/RPC client để thực thi timeout truyền vào, bao gồm pool acquisition và response deadline. isRetryable phải dựa trên error contract; không retry mọi Exception.

    import java.time.Duration;
    import java.util.concurrent.ThreadLocalRandom;
    import java.util.concurrent.TimeUnit;

    interface TimedCall<T> {
        T execute(Duration timeout) throws Exception;
    }

    static long cappedBackoffNanos(
            Duration baseBackoff,
            Duration maxBackoff,
            int retryNumber) {
        long cap = maxBackoff.toNanos();
        long delay = baseBackoff.toNanos();
        if (cap <= 0L || delay <= 0L || delay > cap || retryNumber < 1) {
            throw new IllegalArgumentException("invalid backoff policy");
        }
        for (int i = 1; i < retryNumber && delay < cap; i++) {
            if (delay > cap / 2L) {
                return cap;
            }
            delay *= 2L;
        }
        return Math.min(delay, cap);
    }

    static <T> T invokeWithBudget(
            Deadline deadline,
            TimedCall<T> call,
            int maxAttempts,
            Duration attemptCap,
            Duration baseBackoff,
            Duration maxBackoff) throws Exception {

        if (maxAttempts < 1 || attemptCap.isZero() || attemptCap.isNegative()) {
            throw new IllegalArgumentException("invalid attempt policy");
        }

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = deadline.remainingNanos();
            if (remaining <= 0L) {
                throw new java.util.concurrent.TimeoutException(
                    "request deadline exceeded"
                );
            }

            long attemptNanos = Math.min(
                remaining,
                attemptCap.toNanos()
            );
            if (attemptNanos <= 0L) {
                throw new java.util.concurrent.TimeoutException(
                    "no budget for another attempt"
                );
            }

            try {
                long attemptStarted = System.nanoTime();
                T result = call.execute(Duration.ofNanos(attemptNanos));
                long elapsed = System.nanoTime() - attemptStarted;
                if (deadline.expired() || elapsed > attemptNanos) {
                    throw new java.util.concurrent.TimeoutException(
                        "attempt completed after its budget"
                    );
                }
                return result;
            } catch (Exception error) {
                if (error instanceof InterruptedException) {
                    Thread.currentThread().interrupt();
                    throw error;
                }
                if (error instanceof java.util.concurrent.CancellationException) {
                    throw error;
                }
                if (!isRetryable(error) || attempt == maxAttempts) {
                    throw error;
                }

                long cap = cappedBackoffNanos(
                    baseBackoff, maxBackoff, attempt
                );

                long delay = ThreadLocalRandom.current()
                    .nextLong(cap);

                long reserveForNextAttempt = TimeUnit.MILLISECONDS.toNanos(20);
                long left = deadline.remainingNanos();

                if (left <= delay || left - delay <= reserveForNextAttempt) {
                    throw error;
                }

                try {
                    TimeUnit.NANOSECONDS.sleep(delay);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }

        throw new IllegalStateException("unreachable");
    }

Đây là khung minh họa, không phải retry utility production hoàn chỉnh. Cần validate maxAttempts và duration đầu vào, xử lý overflow khi chuyển Duration sang nanosecond, gắn cancellation với HTTP/RPC call, áp dụng retry token bucket toàn service và bảo đảm operation idempotent. cappedBackoffNanos dùng phép nhân có kiểm tra trước khi nhân đôi để không vượt maxBackoff. TimedCall phải thực thi timeout tổng ở cấp request/call; chỉ đặt socket read timeout là chưa đủ.

Nếu thread bị interrupt trong sleep, ví dụ đã khôi phục interrupt flag và ném lỗi ra caller; retry dừng tại đó. Không bắt InterruptedException rồi tiếp tục vòng lặp như thể không có cancellation.

## 15. Kết hợp retry với bulkhead, circuit breaker và backpressure

Retry budget kiểm soát attempt bổ sung nhưng không giới hạn mọi resource. Kết hợp thêm:

- **Bulkhead**: giới hạn số call đồng thời tới từng dependency.
- **Circuit breaker**: tạm ngừng call khi dependency có tỷ lệ lỗi/latency bất thường.
- **Rate limiter**: giới hạn request rate tới dependency.
- **Bounded queue**: giới hạn công việc chờ; reject khi queue đầy hoặc deadline không đủ.
- **Load shedding**: từ chối công việc optional/low-priority khi service thiếu headroom.
- **Connection pool cap**: giới hạn số connection và thời gian chờ acquisition.

Khi circuit breaker open hoặc bulkhead không cấp permit trong thời gian cho phép, không retry ngay cùng thao tác. Retry liên tục trong lúc breaker mở chỉ làm tăng local queue và CPU.

Với virtual threads, chi phí tạo thread thấp hơn platform thread nhưng connection, file descriptor, CPU và downstream capacity vẫn hữu hạn. Không để mỗi virtual thread tự retry vô hạn hoặc chờ connection không giới hạn.

## 16. Quan sát deadline và retry trong production

Theo dõi riêng các metric sau:

| Metric | Ý nghĩa |
|---|---|
| request_deadline_exceeded_total | Số request hết deadline |
| request_remaining_budget_seconds | Ngân sách còn lại tại các boundary |
| downstream_attempts_total | Số attempt theo dependency |
| downstream_retries_total | Số attempt bổ sung |
| retry_budget_tokens | Token retry còn lại |
| retry_budget_exhausted_total | Số lần không retry vì hết budget |
| downstream_timeout_total | Timeout theo dependency và phase |
| pool_acquire_timeout_total | Hết thời gian chờ connection pool |
| bulkhead_rejected_total | Bị từ chối vì hết permit |
| circuit_breaker_open_total | Số lần breaker mở |
| cancelled_calls_total | Call bị hủy do caller/deadline |
| late_response_total | Response tới sau khi caller đã hết deadline |
| duplicate_suppressed_total | Request duplicate được idempotency xử lý |

Các metric cần label cardinality hữu hạn như service, dependency, operation class và error class. Không đưa request ID, idempotency key hoặc user ID vào label; dùng trace/log để truy vết một request.

Trong trace, mỗi attempt nên có attempt number, timeout được cấp, remaining deadline, backoff duration, retry reason và trạng thái cancellation. Không ghi secret hoặc payload nhạy cảm.

Alert nên chú ý retry ratio tăng, retry budget cạn nhanh, deadline exceeded tăng, pool acquisition timeout tăng hoặc downstream latency vượt SLO. Retry count cao mà request vẫn thành công có thể che giấu dependency đang suy giảm.

## 17. Quy trình thực hành và kiểm thử

### 17.1. Bài lab cơ bản

1. Chọn một endpoint có ít nhất hai downstream call.
2. Đo latency baseline và xác định SLO/deadline tổng.
3. Vẽ call graph và đánh dấu queue, pool, connect, processing, response.
4. Chia budget cho local work, từng hop và cleanup reserve.
5. Truyền deadline qua tất cả async/RPC boundary.
6. Đặt timeout cho pool acquisition, connect và response trong phạm vi deadline.
7. Chỉ bật retry cho lỗi tạm thời và operation an toàn.
8. Đặt max attempts, full jitter và token bucket budget.
9. Chạy test khi downstream chậm, reset connection, trả 429/503 và caller cancel.
10. Kiểm tra deadline hết thì các child call dừng, connection/permit được trả và retry không tiếp tục.

### 17.2. Kịch bản kiểm thử cụ thể

| Kịch bản | Injection | Kết quả cần xác nhận |
|---|---|---|
| Downstream chậm | Delay response có giới hạn | Timeout theo phần ngân sách còn lại |
| Connection pool đầy | Giảm pool size hoặc giữ connection trong lab | Pool wait nằm trong deadline; reject khi hết budget |
| Lỗi mạng tạm thời | Reset connection ở môi trường test | Retry có giới hạn, jitter và idempotency |
| HTTP 429 | Trả Retry-After | Chỉ retry nếu còn deadline và budget |
| Caller cancel | Hủy request giữa call | Child call và retry dừng, resource được release |
| Fan-out một nhánh chậm | Delay một dependency | Nhánh không cần thiết được cancel theo policy |
| Retry storm | Nhiều request cùng nhận lỗi transient | Token bucket giới hạn retry QPS |
| Non-idempotent write | Mất response sau khi server commit | Idempotency key ngăn duplicate side effect |

### 17.3. Tiêu chí pass/fail

Pass khi:

- Tổng thời gian xử lý không vượt deadline ngoài sai số đo đã định.
- Không hop nào tự reset deadline.
- Pool/queue wait được tính vào ngân sách.
- Retry chỉ xảy ra với lỗi cho phép và operation an toàn.
- Retry budget toàn service giới hạn được retry QPS.
- Caller cancellation dừng attempt và giải phóng resource.
- Không có duplicate side effect trong test write.
- Khi downstream suy giảm, hệ thống giảm tải thay vì khuếch đại request.

Fail nếu một request tiếp tục chạy sau deadline, retry làm tăng tải vượt budget, mỗi tầng retry độc lập, connection bị giữ sau cancellation hoặc thao tác ghi bị thực hiện lặp.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Mỗi hop có timeout riêng không chia sẻ deadline | Tổng latency vượt SLO | Truyền deadline end-to-end |
| Reset timeout khi task bắt đầu chạy | Queue wait nằm ngoài ngân sách | Tạo deadline khi nhận request |
| Retry reset toàn bộ timeout | Request kéo dài nhiều lần deadline | Dùng cùng deadline cho mọi attempt |
| Chỉ đặt socket read timeout | Tổng response có thể kéo dài | Thêm overall call deadline/cancellation |
| Truyền nanoTime qua network | Giá trị không có chung clock origin | Dùng deadline native hoặc timestamp/budget có hợp đồng |
| Retry mọi exception | Retry lỗi vĩnh viễn và caller cancel | Phân loại retryable errors |
| Retry POST không idempotency | Duplicate write/payment/order | Idempotency key và deduplication |
| Nhiều tầng cùng retry | Khuếch đại attempt theo cấp số nhân | Chọn một retry owner |
| Backoff cố định không jitter | Các client retry đồng bộ | Exponential backoff với jitter |
| Không giới hạn retry toàn service | Retry QPS tăng khi outage | Token bucket/retry ratio budget |
| Retry khi pool local đã đầy | Tăng queue và connection pressure | Reject/backpressure, không retry pool wait |
| Không cancel nhánh còn lại | Giữ thread/connection sau khi kết quả vô ích | Propagate cancellation |
| Dùng average latency để đặt timeout | Tail request timeout hàng loạt | Dựa trên percentile, SLO và kiểm thử end-to-end |
| Tin Retry-After vô điều kiện | Chờ quá deadline hoặc retry ngoài budget | Clamp theo deadline và policy |

## 19. Checklist thiết kế trước khi release

- [ ] Có overall deadline xuất phát từ endpoint SLO.
- [ ] Deadline được tạo tại ingress và giữ qua async boundary.
- [ ] Không truyền monotonic timestamp trực tiếp qua network.
- [ ] Deadline được clamp theo policy server.
- [ ] Queue, bulkhead và pool acquisition nằm trong deadline.
- [ ] Có connect, TLS, response/read và overall call timeout phù hợp.
- [ ] Mỗi hop chỉ nhận phần budget còn lại.
- [ ] Có reserve cho cleanup và response.
- [ ] Fan-out dùng chung deadline và có cancellation.
- [ ] Retry chỉ áp dụng cho lỗi tạm thời được phân loại.
- [ ] Operation ghi có idempotency/deduplication.
- [ ] Max attempts được định nghĩa rõ là tổng attempts hay retries.
- [ ] Có backoff, jitter và tôn trọng Retry-After.
- [ ] Có retry budget toàn service/dependency.
- [ ] Chỉ một tầng sở hữu retry cho mỗi operation.
- [ ] Circuit breaker, bulkhead, rate limit và bounded queue phối hợp với retry.
- [ ] Có metrics cho deadline, attempt, retry budget và cancellation.
- [ ] Đã test downstream chậm, pool đầy, caller cancel và retry storm.
- [ ] Đã xác nhận không còn call/connection/task sau deadline.

## 20. Kết luận

Deadline và retry budget phải được thiết kế cùng nhau. Deadline giới hạn thời gian mà một logical request còn giá trị; retry budget giới hạn tải bổ sung do attempt thất bại. Nếu thiếu một trong hai, service có thể tiếp tục xử lý công việc đã hết hạn hoặc tự khuếch đại tải khi downstream suy giảm.

Một thiết kế vững chắc tạo deadline ở ingress, truyền nó qua mọi hop, tính queue/pool wait và backoff vào cùng ngân sách, chỉ retry lỗi tạm thời trên operation an toàn, giới hạn retry toàn service và cancel công việc không còn cần thiết.

Khi kiểm thử, hãy đo thời gian thực của cả chuỗi, xác nhận từng attempt dùng phần ngân sách còn lại, theo dõi retry QPS và chứng minh resource được giải phóng khi deadline/cancellation xảy ra. Kết quả mong muốn là request kết thúc đúng hạn, retry không vượt capacity và dependency suy giảm không biến thành retry storm.

