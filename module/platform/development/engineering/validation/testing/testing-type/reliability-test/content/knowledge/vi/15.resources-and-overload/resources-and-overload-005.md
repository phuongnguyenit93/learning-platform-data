# Cạn thread pool, connection pool và hàng đợi

Một dịch vụ có thể còn sống nhưng không thể xử lý thêm công việc vì các tài nguyên thực thi đã bị chiếm hết. Thread pool có thể đầy các thread đang chờ dependency; connection pool có thể hết connection khả dụng vì truy vấn hoặc transaction giữ connection quá lâu; hàng đợi có thể tích tụ vì tốc độ công việc đến vượt quá tốc độ xử lý. Khi timeout bắt đầu xảy ra, client và service trung gian có thể retry đồng loạt, tạo thêm request trên chính hệ thống đang thiếu tài nguyên. Vòng lặp này có thể biến một dependency chậm thành sự cố lan rộng.

Kiểm thử độ tin cậy cần phân biệt ba loại giới hạn này, tìm nguyên nhân giữ tài nguyên, đo thời gian chờ và xác minh cách hệ thống tự bảo vệ. Mục tiêu không chỉ là tăng kích thước pool. Một pool lớn hơn có thể chuyển quá tải sang database hoặc dependency, còn một queue dài hơn có thể chỉ giữ request chờ lâu hơn trước khi timeout.

Bài học này thuộc chương **Tài nguyên và quá tải** của module **kiểm thử độ tin cậy**. Nội dung tập trung vào cạn thread pool, connection pool và hàng đợi, đồng thời xem retry storm và khuếch đại tải như những yếu tố có thể làm tình trạng quá tải nghiêm trọng hơn. Mục tiêu là thiết kế kịch bản fault injection, đo SLI/SLO và chứng minh dịch vụ phục hồi an toàn sau khi dependency hoạt động trở lại.

## 1. Ba loại tài nguyên và cách chúng cạn

### 1.1. Thread pool

Thread pool là tập hợp thread được quản lý để thực thi công việc. Thay vì tạo thread mới cho từng request, ứng dụng dùng một số thread hữu hạn và phân phối task cho chúng.

Thread pool có thể cạn khi:
- Tất cả worker đang xử lý công việc dài.
- Nhiều thread bị block khi chờ database, HTTP dependency hoặc lock.
- Một task không có timeout nên giữ thread vô hạn.
- Retry tạo thêm task trong khi task cũ vẫn đang chờ.
- Queue task đầy và executor từ chối công việc mới.
- Thread bị giữ bởi deadlock, lock contention hoặc callback không kết thúc.

Một thread đang chờ I/O vẫn chiếm một slot của pool nếu runtime dùng mô hình blocking. Vì vậy CPU có thể thấp nhưng thread pool vẫn bão hòa. Số thread active cao không nhất thiết có nghĩa CPU đang làm việc; cần xem thread state, stack trace, thời gian chờ và loại công việc.

### 1.2. Connection pool

Connection pool giữ một số kết nối đã mở để ứng dụng mượn dùng rồi trả lại. Với database, connection thường có chi phí thiết lập và xác thực; tái sử dụng connection giúp giảm overhead và kiểm soát số kết nối đồng thời.

Connection pool cạn khi:
- Query hoặc transaction chạy quá lâu.
- Connection bị giữ trong lúc ứng dụng chờ một dependency khác.
- Connection không được trả về do thiếu thao tác đóng hoặc lỗi ở đường xử lý.
- Transaction mở nhưng không commit/rollback.
- Lock contention làm query giữ connection lâu.
- Traffic hoặc retry tăng vượt năng lực pool.
- Một instance tạo pool lớn khiến tổng connection của nhiều instance vượt giới hạn database.

Connection pool cạn thường biểu hiện qua số connection active chạm giới hạn, số thread chờ mượn connection tăng, acquisition latency tăng và timeout lấy connection xuất hiện. Cần phân biệt connection đang được dùng hợp lệ với connection bị leak hoặc bị giữ lâu bất thường.

### 1.3. Hàng đợi

Hàng đợi lưu công việc đang chờ được xử lý. Nó có thể là queue trong executor, message broker, request queue ở ingress hoặc hàng đợi chờ lấy connection.

Queue cạn năng lực theo hai cách:
- **Queue đầy:** đạt giới hạn số phần tử hoặc bộ nhớ, công việc mới bị từ chối, drop hoặc block producer.
- **Queue tăng không giới hạn:** hệ thống vẫn nhận việc nhưng backlog và tuổi công việc tăng, tiêu thụ memory và làm latency vượt deadline.

Một queue dài không tạo thêm năng lực xử lý. Nó chỉ trì hoãn thời điểm phải từ chối hoặc timeout, đồng thời có thể khiến công việc đã hết hạn vẫn chiếm tài nguyên.

## 2. Phân biệt pool saturation, leak và slow dependency

Các triệu chứng có thể giống nhau nhưng nguyên nhân và cách xử lý khác nhau.

| Hiện tượng | Dấu hiệu thường gặp | Nguyên nhân cần kiểm tra |
|---|---|---|
| Thread pool saturation | Active threads chạm max, task queue tăng, rejection xuất hiện | Blocking I/O, task dài, lock contention, retry |
| Connection pool saturation | Active connections chạm max, pending borrowers và acquire wait tăng | Query chậm, transaction dài, connection leak, traffic tăng |
| Queue saturation | Queue depth chạm capacity, enqueue bị block/reject hoặc drop | Consumer chậm, worker thiếu, downstream bị nghẽn |
| Resource leak | Số tài nguyên đang giữ tăng dần dù tải ổn định | Không release connection/permit/thread/file handle |
| Slow dependency | Thời gian gọi downstream tăng, tài nguyên bị giữ lâu hơn | Dependency latency, network, quota hoặc server overload |
| Retry amplification | Attempts tăng nhanh hơn logical requests | Retry nhiều tầng, timeout ngắn, backoff thiếu jitter |

Một pool có thể bão hòa mà không có leak. Ví dụ, connection được trả đúng cách nhưng mỗi query mất 2 giây thay vì 100 ms; số connection đồng thời cần thiết tăng mạnh. Ngược lại, một leak có thể chỉ biểu hiện sau nhiều giờ khi tài nguyên bị giữ dần đến khi pool đầy.

### 2.1. Connection bị giữ lâu không đồng nghĩa connection leak

Hãy ghi nhận thời gian mượn connection (borrow duration) và nơi connection được mượn. Nếu connection được trả lại sau khi query kết thúc nhưng query kéo dài do lock hoặc dependency, đó là vấn đề thời gian sử dụng. Nếu connection không được trả lại sau khi request kết thúc, có thể là leak hoặc lifecycle bug.

Các tín hiệu hữu ích:
- Thời gian mượn connection p50/p95/p99.
- Stack trace tại thời điểm connection được mượn.
- Số connection active, idle và pending acquire.
- Transaction age và trạng thái commit/rollback.
- Query duration, lock wait và database wait event.
- Leak detection log nếu pool hỗ trợ.

Không kết luận leak chỉ từ active connection luôn cao; cần đối chiếu với tải và thời gian giữ connection.

## 3. Dùng định luật Little để hiểu sự tích tụ

Định luật Little mô tả quan hệ trung bình giữa số công việc trong hệ thống, tốc độ đến và thời gian lưu lại:

\[
L = \lambda W
\]

Trong đó:
- \(L\): số công việc trung bình đang ở trong hệ thống.
- \(\lambda\): arrival rate trung bình.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Với tài nguyên được giữ trong suốt một thao tác, có thể dùng quan hệ tương tự để ước lượng số slot đồng thời cần thiết.

Ví dụ, một service nhận 400 thao tác mỗi giây. Mỗi thao tác giữ connection trung bình 50 ms:

\[
400 \times 0.05 = 20
\]

Trung bình khoảng 20 connection được sử dụng đồng thời. Nếu dependency chậm làm thời gian giữ connection tăng lên 500 ms:

\[
400 \times 0.5 = 200
\]

Nhu cầu connection đồng thời tăng lên khoảng 200 dù arrival rate không đổi. Nếu pool chỉ có 100 connection, request sẽ phải chờ hoặc timeout.

Đây là ước lượng trung bình trong điều kiện ổn định. Thiết kế pool còn phải xét peak, phân phối thời gian giữ, burst, transaction mix và headroom. Khi arrival rate vượt service rate trong thời gian dài, hệ thống không còn trạng thái ổn định và queue tiếp tục tăng.

### 3.1. Tốc độ đến và tốc độ hoàn tất

Gọi \(\lambda\) là tốc độ công việc đến và \(\mu\) là tốc độ công việc hoàn tất:

- Nếu \(\lambda < \mu\), hệ thống có khả năng xử lý backlog và duy trì ổn định trong điều kiện phù hợp.
- Nếu \(\lambda \approx \mu\), headroom thấp; biến động nhỏ có thể làm queue tăng.
- Nếu \(\lambda > \mu\) kéo dài, backlog tăng cho đến khi queue đầy, request hết hạn hoặc tài nguyên khác cạn.

Khi dependency chậm, \(\mu\) có thể giảm đột ngột trong khi \(\lambda\) không đổi. Retry lại làm \(\lambda\) hiệu dụng tăng, khiến khoảng cách giữa tốc độ đến và tốc độ hoàn tất lớn hơn.

## 4. Retry storm và khuếch đại tải

Retry là cần thiết để xử lý một số lỗi tạm thời, nhưng retry không có giới hạn hoặc không có backoff có thể làm quá tải trầm trọng hơn.

Một retry storm thường hình thành theo chuỗi:

1. Dependency chậm hoặc từ chối request.
2. Caller giữ thread và connection lâu hơn, hoặc timeout trước khi biết kết quả.
3. Client/service retry gần như đồng thời.
4. Retry tạo thêm request đến dependency đang suy giảm.
5. Dependency càng chậm, queue và pool càng đầy.
6. Nhiều tầng tiếp tục retry, làm số attempt tăng mạnh.
7. Các request mới cũng timeout, tạo thêm retry và kéo dài sự cố.

Khi nhiều client có cùng timeout và cùng lịch retry, chúng có thể đồng bộ retry (thundering herd). Ngay cả khi dependency đã hồi phục, một burst retry lớn vẫn có thể làm nó quá tải trở lại.

### 4.1. Logical request và attempt

Cần phân biệt:
- **Logical request:** một ý định nghiệp vụ của client, ví dụ tạo một đơn hàng.
- **Attempt:** một lần thực sự gửi request để thực hiện logical request đó.
- **Retry:** attempt bổ sung sau một kết quả được xem là có thể thử lại.

Nếu 1.000 logical requests tạo ra 4.000 attempts, hệ số khuếch đại là:

\[
A = \frac{\text{Total attempts}}{\text{Logical requests}} = 4
\]

Hệ số này cho biết mỗi logical request tạo trung bình bao nhiêu attempt trong cửa sổ đo. Cần đo riêng attempt success, logical-operation success và duplicate side effects. Một logical request cuối cùng thành công vẫn có thể đã tạo nhiều lần tải nội bộ.

### 4.2. Nhiều tầng retry có thể nhân tải

Giả sử client, API service và downstream adapter đều retry. Nếu mỗi tầng có thể tạo tối đa 3 attempt cho một lần gọi con và các lần thử lồng nhau, số lời gọi đến dependency có thể tăng theo tích số trong trường hợp xấu nhất. Với ba tầng, mỗi tầng tối đa 3 lần, giới hạn lý thuyết có thể lên đến \(3^3 = 27\) lời gọi cho một logical request, tùy cách triển khai và việc các tầng có chia sẻ attempt budget hay không.

Không phải mọi hệ thống đều đạt đúng hệ số này; mục đích là cho thấy retry policy độc lập ở nhiều tầng có thể khuếch đại mạnh. Nên có một retry budget đầu cuối, giới hạn attempt tổng và chỉ một tầng chịu trách nhiệm retry khi có thể.

### 4.3. Backoff, jitter và retry budget

Một retry policy an toàn thường có:
- Giới hạn số lần retry.
- Exponential backoff hoặc một lịch chờ có giới hạn.
- Jitter để phân tán thời điểm retry.
- Deadline đầu cuối để tổng thời gian không vượt ngân sách.
- Retry chỉ với lỗi tạm thời và thao tác có thể lặp an toàn.
- Retry budget để giới hạn phần tải phát sinh.
- Circuit breaker hoặc load shedding khi dependency suy giảm.

Ví dụ lịch backoff có thể tăng 100 ms, 200 ms, 400 ms, nhưng thêm jitter và giới hạn tổng thời gian. Không dùng một cấu hình mặc định cho mọi dependency; timeout và backoff phải dựa trên latency, SLO và semantics của thao tác.

### 4.4. Idempotency và kết quả chưa rõ

Timeout không chứng minh dependency chưa thực hiện thao tác. Ví dụ, payment service có thể đã ghi nhận thanh toán nhưng response bị mất. Retry một lệnh không idempotent có thể tạo giao dịch trùng.

Với thao tác có side effect:
- Dùng idempotency key ổn định cho cùng logical request.
- Ghi attempt ID và logical operation ID riêng.
- Tra cứu trạng thái trước khi thử lại khi kết quả chưa rõ.
- Đảm bảo deduplication được thực hiện tại nơi commit side effect.
- Đối soát giao dịch sau fault injection.

Không retry tự động mọi lỗi timeout nếu chưa xác định thao tác có an toàn khi lặp hay không.

## 5. Thread pool cạn khi dependency chậm

Trong mô hình blocking I/O, mỗi request có thể giữ một thread trong khi chờ dependency. Khi latency downstream tăng, thời gian giữ thread tăng và số thread cần thiết cũng tăng theo định luật Little.

Ví dụ:
- Thread pool có 80 worker.
- Bình thường mỗi request giữ thread 100 ms.
- Dependency chậm làm thời gian chờ tăng lên 2 giây.
- Nhiều request đang chờ đồng thời chiếm toàn bộ worker.
- Request mới xếp vào task queue hoặc bị reject.
- Health endpoint nếu dùng chung pool cũng có thể không được xử lý kịp.

CPU có thể chỉ ở mức 25% vì phần lớn thread đang chờ I/O. Tăng thread pool có thể tạm thời tăng số request chờ dependency, nhưng nếu downstream không có thêm capacity, điều đó có thể làm connection và memory tăng, rồi chuyển sự cố sang tầng sau.

### 5.1. Blocking pool và non-blocking I/O

Với blocking I/O, thread thường bị giữ trong thời gian chờ. Với non-blocking I/O hoặc async runtime, một thread có thể quản lý nhiều thao tác đang chờ mà không bị block tương ứng. Tuy nhiên, non-blocking không loại bỏ giới hạn connection, queue, memory, downstream concurrency hoặc CPU.

Một ứng dụng async vẫn có thể quá tải nếu:
- Tạo quá nhiều task pending.
- Queue không giới hạn.
- Giữ connection trong thời gian dài.
- Không áp dụng backpressure.
- Callback thực hiện công việc CPU nặng trên event loop.
- Retry tạo vô số task mới.

Vì vậy, cần đo cả thread pool và số thao tác pending, không kết luận async runtime là không thể cạn tài nguyên.

### 5.2. Bulkhead và pool tách biệt

Bulkhead chia tài nguyên theo dependency hoặc loại công việc để một dependency chậm không chiếm hết worker của toàn service. Ví dụ, payment, search và reporting có thể dùng semaphore hoặc executor riêng với giới hạn concurrency khác nhau.

Cần xác định:
- Pool nào được chia sẻ và pool nào tách riêng.
- Mỗi pool có giới hạn active và queue riêng không.
- Health/control path có bị dùng chung pool với request nghiệp vụ không.
- Một dependency lỗi có thể chiếm hết thread của service không.
- Tổng giới hạn thread và connection có phù hợp với tài nguyên host không.

Bulkhead không làm dependency nhanh hơn. Nó giới hạn phạm vi ảnh hưởng và bảo vệ tài nguyên dành cho chức năng khác.

## 6. Connection pool cạn khi dependency giữ kết nối quá lâu

Một connection được mượn khỏi pool thường được giữ cho đến khi thao tác sử dụng hoàn tất và connection được trả lại. Nếu thao tác phụ thuộc vào một dependency chậm, connection có thể bị giữ lâu hơn dự kiến.

Một anti-pattern phổ biến là mở transaction hoặc mượn database connection, sau đó gọi API bên ngoài trong khi vẫn giữ transaction mở. Nếu API bên ngoài mất 3 giây, database connection và có thể cả lock bị giữ suốt 3 giây dù database không làm việc trong phần lớn thời gian đó.

Nên thiết kế vùng giữ connection ngắn:
1. Đọc hoặc ghi dữ liệu cần thiết trong transaction ngắn.
2. Commit/close transaction trước khi gọi dependency bên ngoài nếu semantics cho phép.
3. Gọi dependency với timeout/deadline rõ ràng.
4. Mở transaction mới để cập nhật kết quả hoặc trạng thái tiếp theo.
5. Dùng outbox, saga hoặc trạng thái pending khi nghiệp vụ cần bảo đảm giữa nhiều hệ thống.

Không phải mọi nghiệp vụ có thể tách transaction như vậy. Cần giữ đúng invariant và thiết kế recovery rõ ràng thay vì kéo dài transaction xuyên qua network call.

### 6.1. Connection acquisition timeout

Connection acquisition timeout là thời gian tối đa caller chờ để mượn được connection từ pool. Nó khác với:
- Connection establishment timeout: thời gian mở kết nối mới.
- Query/statement timeout: thời gian thực thi câu lệnh.
- Socket/read timeout: thời gian chờ dữ liệu trên kết nối.
- Transaction timeout: giới hạn thời gian toàn transaction.
- Request deadline: ngân sách thời gian tổng của logical request.

Các timeout cần phối hợp. Nếu request deadline còn 300 ms nhưng acquisition timeout là 2 giây, caller có thể chờ lâu hơn deadline. Nếu query timeout dài hơn request deadline và cancellation không truyền xuống, query có thể tiếp tục giữ connection sau khi client đã bỏ cuộc.

### 6.2. Connection leak và connection hold time

Connection leak xảy ra khi connection được mượn nhưng không được trả lại đúng cách. Connection hold time dài có thể do query chậm, transaction dài, lock wait hoặc code giữ connection trong lúc chờ network.

Phân tích nên gồm:
- Active/idle/pending connection theo thời gian.
- Acquisition wait p50/p95/p99.
- Hold duration p50/p95/p99.
- Transaction age và open transaction count.
- Query latency và lock wait.
- Leak detection event và stack trace.
- Connection reset, validation failure và churn.

Nếu active connection luôn chạm max nhưng hold duration bình thường, có thể pool quá nhỏ so với concurrency hợp lệ hoặc traffic vượt capacity. Nếu hold duration tăng mạnh sau fault injection, cần tìm đoạn code hoặc dependency khiến connection bị giữ.

## 7. Hàng đợi đầy hoặc tăng không kiểm soát

Queue hấp thụ biến động ngắn giữa tốc độ đến và tốc độ xử lý. Nhưng queue không thể giải quyết thiếu capacity kéo dài.

Các rủi ro:
- Queue không giới hạn tiêu thụ memory.
- Queue quá dài khiến latency vượt deadline trước khi worker xử lý.
- Công việc hết hạn vẫn được xử lý, gây tải vô ích.
- Retry thêm task trong khi task gốc vẫn đang chờ.
- Consumer chậm khiến message age tăng.
- Queue đầy làm producer block và giữ thread/connection.
- Khi dependency hồi phục, backlog được xử lý quá nhanh và tạo recovery storm.

Nên giới hạn queue theo cả số lượng và tuổi công việc nếu phù hợp. Khi quá tải, chọn hành vi rõ ràng: reject sớm, drop loại công việc có thể bỏ, backpressure producer, ưu tiên công việc quan trọng hoặc ghi vào durable queue có capacity được quản lý.

### 7.1. Queue depth và queue age

Queue depth là số phần tử đang chờ; queue age là thời gian công việc cũ nhất đã chờ. Hai metric bổ sung cho nhau.

Queue depth có thể thấp nhưng một message bị kẹt lâu. Queue depth có thể cao nhưng worker xử lý rất nhanh và message age vẫn thấp. Cần theo dõi:
- Depth và capacity utilization.
- Oldest message age.
- Enqueue/dequeue rate.
- Consumer lag.
- Rejected/dropped/expired work.
- Redelivery và dead-letter count.
- Thời gian drain sau khi tải giảm.

### 7.2. Backpressure và load shedding

Backpressure điều tiết tốc độ công việc đi vào hệ thống dựa trên khả năng xử lý downstream. Load shedding chủ động từ chối một phần request khi hệ thống gần hoặc vượt ngưỡng an toàn.

Cần xác định hành vi:
- Producer có bị block quá lâu không?
- Client nhận status/reason rõ khi request bị từ chối không?
- Có retry tức thì sau rejection không?
- Công việc quan trọng có được ưu tiên không?
- Queue có giới hạn memory và thời gian chờ không?
- Khi dependency hồi phục, admission rate tăng dần hay tăng đột ngột?

Từ chối sớm có kiểm soát thường tốt hơn nhận mọi request rồi để chúng chiếm thread, connection và memory đến khi timeout.

## 8. Timeout, deadline và cancellation phải phối hợp

Một request thường đi qua nhiều tầng: ingress, service, connection pool, database, dependency và queue. Mỗi tầng có timeout riêng nhưng cần tuân theo deadline đầu cuối.

Ví dụ, request có ngân sách 2 giây:
- Chờ connection tối đa 200 ms.
- Gọi dependency tối đa 800 ms.
- Xử lý nội bộ và ghi kết quả dùng phần còn lại.
- Retry chỉ khi còn đủ ngân sách và thao tác an toàn.

Không nên đặt mỗi tầng timeout 2 giây rồi cộng lại thành nhiều lần ngân sách. Truyền remaining deadline qua các tầng hoặc sử dụng cơ chế deadline propagation. Khi deadline hết, cancellation cần được truyền đến query, HTTP call hoặc task nếu thư viện hỗ trợ.

Nếu cancellation không giải phóng connection hoặc worker, hệ thống có thể tiếp tục làm công việc vô ích sau khi caller đã timeout. Hãy kiểm thử cancellation và xác minh tài nguyên được trả lại.

## 9. Pool sizing: tăng giới hạn không phải luôn là giải pháp

Pool size cần cân bằng giữa concurrency của ứng dụng và capacity của downstream.

Với database:
- Tổng connection có thể là pool size mỗi instance nhân số instance.
- Cần dành connection cho admin, migration, monitoring và tác vụ nền.
- Database có giới hạn connection và chi phí bộ nhớ cho mỗi connection.
- Nhiều connection đồng thời có thể tăng contention và làm query chậm hơn.

Ví dụ, 10 instance, mỗi instance có pool 50, có thể tạo tối đa 500 database connections. Nếu database chỉ có capacity an toàn cho 300 connection của ứng dụng, cấu hình pool riêng lẻ có vẻ hợp lý nhưng tổng thể đã vượt giới hạn.

Với thread pool:
- Quá ít worker làm queue tăng và throughput thấp.
- Quá nhiều worker làm context switching, memory và contention tăng.
- Thread pool cho CPU-bound và I/O-bound cần sizing khác nhau.
- Blocking dependency cần concurrency limit riêng hoặc bulkhead.

Với queue:
- Queue quá nhỏ có thể reject burst hợp lệ.
- Queue quá lớn che giấu thiếu capacity và làm latency vượt deadline.
- Queue capacity cần xét payload size, memory budget, expiry và recovery rate.

Hãy xác định pool/queue size từ workload đo được, resource budget và SLO; sau đó thử ở peak và failure condition.

## 10. Retry policy an toàn để tránh khuếch đại quá tải

Một retry policy nên trả lời:

1. Lỗi nào có thể retry?
2. Thao tác có idempotent không?
3. Tối đa bao nhiêu attempt cho một logical request?
4. Backoff và jitter được tính thế nào?
5. Deadline tổng còn bao nhiêu?
6. Có retry budget theo service hoặc dependency không?
7. Circuit breaker mở khi nào và phục hồi ra sao?
8. Retry có được thực hiện ở nhiều tầng không?
9. Retry queue có giới hạn không?
10. Kết quả chưa rõ được reconciliation thế nào?

Pseudocode minh họa:

~~~python
def call_with_retry(operation, deadline, max_attempts):
    for attempt in range(max_attempts):
        remaining = deadline.monotonic_remaining()
        if remaining <= 0:
            raise TimeoutError("request deadline exhausted")

        try:
            return operation(timeout=remaining)
        except TransientDependencyError:
            if attempt + 1 >= max_attempts:
                raise

            delay = backoff_with_jitter(attempt)
            if delay >= deadline.monotonic_remaining():
                raise TimeoutError("no budget for another attempt")

            sleep_monotonic(delay)
~~~

Đây là pseudocode. Trong ứng dụng thực tế, cần phân biệt lỗi có thể retry, cancellation, kết quả chưa rõ và thao tác không idempotent. sleep_monotonic là timer dựa trên elapsed time; không dùng wall-clock subtraction để tính backoff.

### 10.1. Circuit breaker

Circuit breaker có thể chuyển qua các trạng thái:
- **Closed:** cho phép request đi qua và theo dõi lỗi.
- **Open:** từ chối nhanh hoặc dùng fallback khi dependency đang suy giảm.
- **Half-open:** cho một số probe giới hạn để kiểm tra dependency đã phục hồi chưa.

Circuit breaker cần giới hạn probe để nhiều caller không cùng tạo burst khi chuyển half-open. Cũng cần tránh mở breaker do lỗi không liên quan dependency hoặc đặt threshold quá nhạy khiến trạng thái flapping.

## 11. Thiết kế kịch bản fault injection

Kịch bản nên tạo đúng điều kiện khiến tài nguyên bị giữ hoặc công việc tích tụ, đồng thời có guardrail để không làm ảnh hưởng ngoài phạm vi.

| Kịch bản | Fault injection | Điều cần quan sát |
|---|---|---|
| Dependency latency tăng | Thêm delay có kiểm soát | Thread/connection hold time, pool wait, p95/p99 |
| Dependency không trả response | Blackhole hoặc delay vượt timeout | Cancellation, timeout, tài nguyên có được release |
| Connection reset | Đóng kết nối đang dùng | Connection churn, retry, pool refill |
| Database query chậm | Query delay hoặc lock contention trong dữ liệu thử | Active connections, transaction age, lock wait |
| Dependency trả 503/429 | Inject lỗi tạm thời/rate limit | Retry policy, retry budget, circuit breaker |
| Burst traffic | Tăng arrival rate theo profile | Queue depth, rejection, headroom |
| Consumer giảm tốc | Giới hạn worker hoặc xử lý chậm | Backlog, oldest message age, drain time |
| Pool leak giả lập | Giữ một phần connection trong thời gian kiểm soát | Leak detection, pool utilization và cảnh báo |
| Partial failure | Một endpoint/zone chậm, endpoint khác bình thường | Bulkhead, isolation và blast radius |

Không dùng thao tác kill hoặc làm cạn tài nguyên trên môi trường dùng chung nếu chưa cô lập và có giới hạn. Fault controller cần có target, duration, Run ID và cơ chế gỡ fault xác định.

## 12. Quy trình thực hiện bài kiểm thử

### Bước 1: Xác định giả thuyết

Ví dụ: “Khi dependency chậm từ 100 ms lên 1.500 ms, service không để thread pool, connection pool hoặc queue vượt guardrail; retry có giới hạn; request hết deadline được từ chối có kiểm soát; sau khi dependency hồi phục, tài nguyên và SLI trở lại baseline.”

### Bước 2: Ghi baseline

- Arrival rate, concurrency và operation mix.
- Thread pool active/idle/queue/rejection.
- Connection pool active/idle/pending/acquire wait/hold time.
- Queue depth/oldest age/consumer lag.
- Dependency latency và error rate.
- Retry attempts và amplification factor.
- SLI/SLO của hành trình nghiệp vụ.
- CPU, memory, GC và database capacity.

### Bước 3: Tạo tải ổn định

Chạy workload đại diện ở normal hoặc peak. Xác minh load generator không phải bottleneck và metric baseline ổn định. Ghi cấu hình pool, queue, timeout, retry và số instance.

### Bước 4: Tiêm fault từng bước

Tăng dependency latency theo mức, hoặc inject timeout/503/connection reset. Bắt đầu với một failure mode để xác định quan hệ nhân quả. Sau đó mới thử burst hoặc retry interaction.

### Bước 5: Quan sát thời điểm tài nguyên bão hòa

Ghi:
- Thread active và thời gian thread chờ.
- Connection active, pending acquire và hold duration.
- Queue depth và oldest age.
- Retry amplification và request attempts.
- Latency/error theo endpoint và dependency.
- Thời điểm circuit breaker mở, load shedding và rejection.

### Bước 6: Xác minh phục hồi

Gỡ fault và quan sát:
- Dependency latency trở lại bình thường.
- Pool wait và resource utilization giảm.
- Queue backlog được drain trong mục tiêu.
- Retry rate không tiếp tục tạo storm.
- Circuit breaker half-open/closed đúng quy tắc.
- Transaction/message được đối soát.
- Hành trình nghiệp vụ phục hồi và duy trì SLI trong cửa sổ ổn định.

### Bước 7: Lặp lại với failure scope khác

Sau khi hiểu hành vi ở một dependency, có thể kiểm tra dependency khác, peak load hoặc một replica/zone mất. Giữ nguyên profile và điều kiện so sánh nếu muốn đánh giá thay đổi cấu hình.

## 13. Metric và bằng chứng cần thu thập

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Thread pool | active, idle, max, queue depth, rejected tasks | Pool có hết worker hoặc queue không? |
| Thread state | blocked, waiting, runnable, stack trace | Worker đang CPU, chờ lock hay chờ I/O? |
| Connection pool | active, idle, max, pending borrowers | Có hết connection khả dụng không? |
| Acquisition | acquire wait p50/p95/p99, timeout count | Caller chờ pool bao lâu? |
| Hold duration | borrow-to-return duration, transaction age | Connection bị giữ lâu hay leak? |
| Queue | depth, capacity, oldest age, enqueue/dequeue rate | Backlog có tăng và có thể drain không? |
| Retry | attempts/logical request, retry reason, retry rate | Tải có bị khuếch đại không? |
| Dependency | latency, timeout, 429/5xx, connection reset | Dependency gây ra áp lực nào? |
| Protection | breaker state, rejected request, load shedding | Cơ chế bảo vệ có hoạt động không? |
| User SLI | success rate, p95/p99, availability | Người dùng bị ảnh hưởng ra sao? |
| Recovery | pool recovery, queue drain, first success, stable window | Dịch vụ phục hồi trong bao lâu? |
| Data | duplicate, missing, pending transaction, DLQ | Công việc có được xử lý đúng không? |

Mỗi metric cần gắn với timestamp, service, instance, dependency, Run ID và version. Nên giữ dữ liệu ở cả cấp instance lẫn tổng thể; trung bình toàn cụm có thể che giấu một pool riêng bị cạn.

## 14. Ví dụ: dependency chậm làm connection pool cạn

Giả sử một API xử lý 300 logical requests/giây. Mỗi request gọi database và giữ connection trung bình 80 ms. Nhu cầu connection đồng thời ước tính:

\[
300 \times 0.08 = 24
\]

Pool có 40 connection, nên ở baseline còn headroom.

Sau khi inject latency vào một dependency nằm trong transaction boundary, thời gian giữ connection tăng lên 600 ms:

\[
300 \times 0.6 = 180
\]

Nhu cầu ước tính tăng lên 180 connection, vượt pool size 40. Caller bắt đầu chờ connection, request latency tăng, deadline hết và client retry. Nếu retry làm số attempts tăng 1,8 lần, arrival rate hiệu dụng có thể tăng gần 540 attempts/giây. Pool càng bị tranh chấp và queue càng tăng.

Điều tra cần xác minh:
1. Connection hold time có tăng đúng lúc dependency chậm không?
2. Transaction có mở trong lúc chờ network không?
3. Connection có được trả sau timeout/cancellation không?
4. Retry có dùng chung deadline và có idempotent không?
5. Queue và pending borrower có giới hạn không?
6. Sau khi dependency hồi phục, pool có trở về baseline không?

Cải thiện có thể là rút ngắn transaction, tách lời gọi network khỏi vùng giữ connection, giới hạn concurrency, giảm retry, thêm backpressure hoặc sửa connection lifecycle. Chỉ tăng pool lên 180 không chắc giải quyết được vấn đề vì database có thể không chịu được số connection đó.

## 15. Ví dụ: thread pool và queue bị chiếm bởi retry

Giả sử service có 100 worker thread và queue capacity 500. Dependency thường trả lời trong 100 ms. Khi dependency chậm đến 5 giây, 100 worker có thể bị giữ chờ. Task mới đi vào queue. Nếu caller timeout sau 2 giây rồi retry, attempt mới lại vào queue trong khi attempt cũ có thể vẫn chạy.

Kết quả có thể là:
- Queue tăng nhanh đến 500.
- Task mới bị reject hoặc caller block.
- Retry làm số attempt tăng.
- CPU vẫn thấp vì worker đang chờ.
- Dependency nhận nhiều request hơn khi bắt đầu hồi phục.
- Request cũ hết deadline nhưng vẫn chiếm worker nếu cancellation không truyền xuống.

Cần kiểm tra thread dump, task age, queue wait, cancellation propagation, retry count và dependency concurrency. Cơ chế bảo vệ có thể gồm timeout ngắn hơn deadline tổng, cancellation, bulkhead, bounded queue, rejection nhanh và retry budget.

## 16. Tiêu chí đạt và điều kiện dừng

Tiêu chí đạt cần phản ánh cả tài nguyên và trải nghiệm người dùng.

Ví dụ:
- Thread pool không giữ toàn bộ worker vô thời hạn; queue và rejection nằm trong giới hạn đã định.
- Connection pool có acquisition wait và hold duration trong ngưỡng; không có leak sau khi workload kết thúc.
- Queue có capacity hữu hạn hoặc chính sách admission rõ; oldest message age không vượt mục tiêu.
- Retry amplification nằm trong budget; không có retry storm kéo dài sau khi dependency hồi phục.
- Circuit breaker, bulkhead, backpressure và load shedding hoạt động theo policy.
- Critical SLI/SLO đáp ứng trong degraded mode đã phê duyệt.
- Không có duplicate hoặc missing business side effect.
- Sau khi gỡ fault, backlog drain và tài nguyên trở về vùng ổn định trong thời gian mục tiêu.

Điều kiện dừng có thể gồm:
- Error rate hoặc p99 vượt safety threshold.
- Pool/queue đạt ngưỡng có thể làm mất khả năng quản trị hoặc cleanup.
- Database connection vượt quota an toàn.
- Retry amplification tăng vượt giới hạn.
- Data invariant bị vi phạm.
- Fault lan ra ngoài dependency/tenant được chỉ định.
- Không còn khả năng quan sát hoặc gỡ fault an toàn.

Không chờ đến khi toàn bộ pool cạn mới dừng. Mục tiêu là xác minh guardrail và hành vi suy giảm có kiểm soát.

## 17. Mẫu đặc tả thí nghiệm

~~~yaml
experiment_id: REL-RESOURCE-POOL-005
scenario: slow-dependency-pool-exhaustion-and-retry
objective: Verify bounded resource usage and recovery under dependency latency

workload:
  logical_arrival_rate_rps: 300
  operation_mix: checkout-api-v2
  duration_minutes: 20
  retry_budget_per_operation: 2
  request_deadline_ms: 2000

resources:
  thread_pool:
    max_workers: 100
    queue_capacity: 500
  connection_pool:
    max_connections: 40
    acquisition_timeout_ms: 200
  work_queue:
    max_depth: 1000
    max_message_age_seconds: 30

fault:
  dependency: inventory-api
  type: latency-injection
  baseline_latency_ms: 100
  injected_latency_ms: 1500
  duration_seconds: 120

observations:
  - thread_pool_active
  - thread_queue_depth
  - rejected_task_count
  - connection_active
  - connection_pending_acquire
  - connection_acquire_wait_p95
  - connection_hold_duration_p95
  - work_queue_depth
  - oldest_message_age
  - retry_attempts_per_logical_request
  - dependency_timeout_rate
  - request_latency_p95
  - critical_journey_success_rate

acceptance:
  - Resource and queue guardrails remain within approved limits
  - Retry amplification stays within the configured budget
  - Dependency recovery does not trigger a second overload
  - No connection leak remains after the run
  - No duplicate or missing business operation is found
  - Critical journey returns to its SLO within the recovery target

stop_conditions:
  - Database connection safety limit reached
  - Queue memory or age safety threshold exceeded
  - Critical data invariant violated
  - Fault escapes the isolated test scope

recovery:
  - Remove injected dependency latency
  - Observe breaker and retry recovery
  - Drain bounded queues
  - Reconcile transactions and messages
  - Verify stable resource and SLI window

evidence:
  - Pool metrics and thread dumps
  - Dependency fault timeline
  - Retry and circuit-breaker events
  - Application logs and traces
  - Database and queue audit
  - UTC timeline and run manifest
~~~

Các giá trị là ví dụ để minh họa cấu trúc. Pool size, queue capacity, timeout, retry budget và ngưỡng dừng phải dựa trên capacity đã đo, giới hạn dependency và SLO của môi trường.

## 18. Những sai lầm thường gặp

- **Chỉ tăng thread pool:** làm nhiều request chờ dependency hơn và có thể tăng memory/context switching.
- **Chỉ tăng connection pool:** có thể vượt giới hạn database hoặc tăng contention.
- **Tăng queue để tránh reject:** che giấu thiếu capacity và làm latency/queue age tăng.
- **Không phân biệt leak với hold time dài:** chọn sai biện pháp khắc phục.
- **Đặt timeout ở từng tầng độc lập:** tổng thời gian vượt deadline đầu cuối.
- **Retry mọi lỗi timeout:** có thể lặp side effect hoặc tạo tải khi dependency đang lỗi.
- **Không có jitter:** nhiều client retry cùng thời điểm.
- **Retry ở nhiều tầng:** attempts bị nhân lên ngoài dự kiến.
- **Không truyền cancellation:** công việc đã hết hạn vẫn giữ thread/connection.
- **Giữ database transaction trong lúc gọi API ngoài:** connection và lock bị giữ trong thời gian network wait.
- **Không giới hạn queue:** backlog tiêu thụ memory và giữ công việc hết hạn.
- **Chỉ theo dõi CPU:** thread/connection/queue có thể cạn trong khi CPU thấp.
- **Chỉ xem metric tổng thể:** một instance hoặc dependency pool riêng có thể đã bão hòa.
- **Kết thúc test ngay khi dependency hồi phục:** bỏ qua backlog drain và retry recovery storm.
- **Không đối soát nghiệp vụ:** request timeout hoặc retry có thể tạo giao dịch trùng.

## 19. Checklist kiểm thử thread pool, connection pool và queue

- [ ] Đã xác định pool và queue nào nằm trên đường xử lý của hành trình quan trọng.
- [ ] Đã phân biệt saturation, leak và resource hold time dài.
- [ ] Có baseline arrival rate, throughput, operation mix và latency.
- [ ] Thread pool có metric active, queue, rejection và thread state.
- [ ] Connection pool có active/idle/pending, acquire wait và hold duration.
- [ ] Queue có depth, capacity, oldest age, enqueue/dequeue và rejection.
- [ ] Timeout, deadline và cancellation được phối hợp giữa các tầng.
- [ ] Retry có giới hạn, backoff, jitter, budget và idempotency.
- [ ] Không có retry amplification ngoài dự kiến giữa các tầng.
- [ ] Bulkhead, circuit breaker, backpressure và load shedding có policy rõ.
- [ ] Pool size và tổng connection được đối chiếu với capacity downstream.
- [ ] Fault injection kiểm tra latency, timeout, reset, burst và consumer slowdown.
- [ ] Đã xác minh tài nguyên được release sau timeout/cancellation.
- [ ] Sau khi gỡ fault, queue drain và pool trở lại baseline.
- [ ] SLI/SLO, transaction, duplicate và missing work được đối soát.
- [ ] Có stop conditions, Run ID và bằng chứng có thể truy vết.

## 20. Ghi nhớ

Thread pool cạn khi worker bị chiếm hết; connection pool cạn khi connection không được trả đủ nhanh; hàng đợi quá tải khi công việc đến nhanh hơn tốc độ xử lý hoặc backlog vượt giới hạn. Dependency chậm làm tăng thời gian giữ tài nguyên, còn retry storm có thể khuếch đại arrival rate và biến một sự cố cục bộ thành quá tải dây chuyền.

Hãy đo thời gian chờ và thời gian giữ tài nguyên, phân biệt leak với thao tác chậm, dùng timeout/deadline nhất quán, retry có backoff/jitter/budget, idempotency và giới hạn queue. Kiểm thử bằng fault injection ở normal và peak load, theo dõi SLI/SLO cùng metric pool/queue, rồi xác minh tài nguyên được giải phóng, backlog được drain và dữ liệu vẫn đúng sau khi dependency phục hồi.
