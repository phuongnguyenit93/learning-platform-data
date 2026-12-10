# Rate limiting và giới hạn đồng thời

## Mục tiêu

Khi lưu lượng tăng đột ngột hoặc một dependency suy giảm, số request và tác vụ đang chờ có thể tăng nhanh hơn năng lực xử lý. Hệ thống khi đó tiêu thụ connection, thread, bộ nhớ và quota của dịch vụ phía sau; latency tăng, timeout kéo theo retry, queue backlog phình to và sự cố cục bộ có thể lan rộng. Rate limiting và giới hạn đồng thời là hai cơ chế kiểm soát đầu vào quan trọng để giữ tải trong phạm vi mà hệ thống có thể phục vụ an toàn.

**Rate limiting** giới hạn tốc độ request hoặc thao tác trong một khoảng thời gian. **Concurrency limiting** giới hạn số công việc đang được xử lý cùng lúc. Hai cơ chế giải quyết hai khía cạnh khác nhau: hệ thống có thể nhận request với tốc độ vừa phải nhưng mỗi request mất lâu, khiến số thao tác đang chạy tích lũy; ngược lại, request có thể hoàn tất nhanh nhưng một đợt burst lớn vẫn vượt khả năng tiếp nhận trong thời gian ngắn.

Bài học này thuộc chương **Cô lập và ngắt mạch** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách chọn chính sách rate limit và concurrency limit, áp dụng theo tenant hoặc dependency, kết hợp queue và backpressure, xử lý retry, kiểm thử phân tán và xác minh tác động bằng SLI/SLO. Mục tiêu là bảo vệ dịch vụ và các dependency khi tải tăng, đồng thời duy trì công bằng và hành vi có thể dự đoán cho caller.

## 1. Phân biệt rate limiting, concurrency limiting và backpressure

Ba khái niệm có liên quan nhưng không thay thế nhau.

- **Rate limiting:** giới hạn số lần một hành động được chấp nhận trong một đơn vị thời gian, ví dụ 100 request mỗi giây cho một tenant.
- **Concurrency limiting:** giới hạn số thao tác đang hoạt động tại cùng một thời điểm, ví dụ tối đa 40 truy vấn đồng thời tới database.
- **Backpressure:** truyền tín hiệu hoặc áp dụng hành vi để nguồn tạo việc giảm tốc độ khi hệ thống phía sau không theo kịp, ví dụ tạm ngừng đọc message, giảm tốc producer hoặc từ chối sớm.

| Cơ chế | Giới hạn điều gì? | Bảo vệ khỏi | Tín hiệu thường dùng |
|---|---|---|---|
| Rate limit | Số request/operation theo thời gian | Burst, quota abuse, tốc độ đầu vào quá cao | Request rate, token, quota usage |
| Concurrency limit | Số request/task đang chạy | Cạn thread, connection, memory và tài nguyên giữ lâu | In-flight count, active permit |
| Queue limit | Số công việc đang chờ | Backlog không giới hạn và tăng memory | Queue depth, oldest age |
| Backpressure | Tốc độ tạo hoặc nhận việc | Producer nhanh hơn consumer | Pause/resume, demand, retry-after |
| Circuit breaker | Việc gọi tới dependency đang lỗi | Tiếp tục dồn request vào dependency suy giảm | Failure ratio, timeout, state |
| Bulkhead | Phạm vi tài nguyên dành riêng | Một nhóm request chiếm hết tài nguyên nhóm khác | Pool, semaphore, worker partition |

Ví dụ, API có thể giới hạn mỗi tenant ở 100 request/giây, đồng thời giới hạn tối đa 20 request đang xử lý cho tenant đó. Toàn dịch vụ có thể có giới hạn 500 request/giây và 100 request đồng thời. Khi dependency database chỉ chịu được 40 query đồng thời, một semaphore riêng cho database có thể giữ số query đang chạy dưới giới hạn đó.

Chỉ đặt rate limit ở gateway chưa chắc bảo vệ được database nếu mỗi request tạo nhiều truy vấn nội bộ hoặc mỗi request giữ connection lâu. Cần đặt giới hạn tại đúng lớp tài nguyên có nguy cơ bão hòa.

## 2. Vì sao giới hạn tải quan trọng trong kiểm thử độ tin cậy

Quá tải thường tạo ra chuỗi phản ứng khuếch đại:

~~~text
Traffic tăng hoặc dependency chậm
              |
              v
Request/task ở trạng thái in-flight lâu hơn
              |
              v
Concurrency và queue backlog tăng
              |
              v
Connection/thread/memory bị chiếm giữ
              |
              v
Latency và timeout tăng
              |
              v
Client retry hoặc gửi lại
              |
              v
Tải mới tăng thêm và dependency suy giảm mạnh hơn
~~~

Rate limiting và concurrency limiting giúp ngăn đầu vào vượt quá năng lực có thể phục vụ, trong khi backpressure giúp các lớp phối hợp giảm tốc. Chúng cũng tạo điều kiện để hệ thống ưu tiên giao dịch quan trọng và giữ một phần capacity cho health check, thao tác quản trị hoặc phục hồi.

### Mục tiêu độ tin cậy

Một chính sách giới hạn tốt cần đạt các mục tiêu:

- Giữ latency và error ratio trong phạm vi SLO khi tải nằm trong mức được cam kết.
- Giới hạn tài nguyên tối đa mà một caller, tenant hoặc loại công việc có thể chiếm.
- Bảo vệ dependency dùng chung khỏi một caller gây quá tải.
- Trả phản hồi từ chối sớm, rõ ràng và có thể retry an toàn.
- Duy trì fairness giữa các tenant hoặc nhóm ưu tiên.
- Không tạo backlog không giới hạn hoặc làm mất công việc đã được chấp nhận.
- Cho phép traffic phục hồi dần sau khi dependency khỏe trở lại.
- Có metric và log đủ để giải thích request nào bị giới hạn và vì sao.

Giới hạn tải không nên được xem là một con số cấu hình tách rời. Nó cần gắn với năng lực thực tế, dependency, kích thước request, thời gian xử lý và mức độ ưu tiên nghiệp vụ.

## 3. Xác định giới hạn từ năng lực và thời gian xử lý

Trước khi đặt limit, cần hiểu hệ thống có thể xử lý bao nhiêu công việc trong điều kiện đạt SLO. Một cách ước lượng cơ bản là định luật Little:

\[
L = \lambda \times W
\]

Trong đó:
- \(L\) là số công việc trung bình đang ở trong hệ thống.
- \(\lambda\) là tốc độ hoàn tất trung bình, ví dụ request/giây.
- \(W\) là thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu dịch vụ hoàn tất trung bình 200 request/giây và thời gian xử lý trung bình là 0,25 giây, số request đang xử lý trung bình xấp xỉ 50. Đây là quan hệ trung bình trong điều kiện ổn định, không phải giới hạn an toàn tự động. Nếu latency tăng gấp đôi, concurrency có thể tăng dù arrival rate không đổi.

### Không đặt concurrency bằng phép nhân tùy ý

Giới hạn cần xét:
- Số thread/worker và cách scheduler hoạt động.
- Connection pool của database và các dependency.
- Mức CPU, memory, file descriptor và network.
- Số lời gọi downstream do mỗi request tạo ra.
- Thời gian giữ tài nguyên và phân phối tail latency.
- Tỷ lệ request có payload lớn hoặc truy vấn đắt.
- Headroom cần dành cho traffic nền và phục hồi.

Nếu mỗi request có thể mở 3 truy vấn database đồng thời, giới hạn 100 request đồng thời có thể tạo tới 300 query in-flight. Nếu database chỉ chịu được 60 query đồng thời trong ngân sách latency, cần concurrency limit riêng cho database hoặc giới hạn caller thấp hơn.

### Chừa headroom

Không nên đặt giới hạn đúng bằng mức tối đa đo được trong một lần benchmark. Production cần headroom cho burst, biến động workload, tác vụ nền, node mất và sai số đo. Có thể dùng benchmark để tìm vùng mà throughput còn tăng nhưng latency và saturation chưa tăng đột biến, sau đó chọn giới hạn vận hành thấp hơn vùng mất ổn định.

Ghi rõ:
- Mức tải đã thử.
- Mức tải đạt SLO.
- Mức bắt đầu có saturation hoặc tail latency tăng mạnh.
- Limit được chọn.
- Headroom còn lại và giả định về tải nền.
- Điều kiện cần đánh giá lại khi topology hoặc workload thay đổi.

## 4. Các thuật toán rate limiting phổ biến

Mỗi thuật toán có cách xử lý burst, độ chính xác và chi phí khác nhau.

### Fixed window counter

Chia thời gian thành các cửa sổ cố định, đếm số request trong mỗi cửa sổ. Ví dụ tối đa 100 request trong mỗi phút.

Ưu điểm:
- Dễ hiểu và dễ triển khai.
- Chi phí lưu trạng thái thấp.
- Dễ giải thích quota theo phút/giờ.

Hạn chế:
- Có thể tạo burst ở ranh giới hai cửa sổ.
- Caller có thể gửi gần hết quota ở cuối cửa sổ và tiếp tục gửi ngay đầu cửa sổ mới.

Ví dụ, giới hạn 100 request/phút có thể cho phép gần 200 request trong vài giây nếu 100 request đến ngay trước khi cửa sổ kết thúc và 100 request đến ngay sau khi cửa sổ mới bắt đầu.

### Sliding window log

Lưu timestamp của các request gần nhất và đếm số request trong khoảng thời gian trượt.

Ưu điểm:
- Đếm chính xác theo cửa sổ trượt.
- Không có hiệu ứng burst ở ranh giới cửa sổ như fixed window.

Hạn chế:
- Cần lưu nhiều timestamp.
- Chi phí bộ nhớ và thao tác tăng theo số request.
- Cần xử lý cạnh tranh cập nhật khi có nhiều request đồng thời.

### Sliding window counter

Kết hợp bộ đếm cửa sổ hiện tại và cửa sổ trước, ước lượng số request trong khoảng thời gian trượt dựa trên tỷ lệ thời gian còn lại của cửa sổ trước.

Ưu điểm:
- Nhẹ hơn sliding log.
- Giảm burst ở ranh giới cửa sổ.
- Phù hợp với nhiều quota thông thường.

Hạn chế:
- Là phép xấp xỉ, không đếm chính xác từng timestamp.
- Cần hiểu cách làm tròn và xử lý đồng hồ.

### Token bucket

Một bucket có dung lượng tối đa \(B\) token. Token được bổ sung với tốc độ \(r\) token/giây. Mỗi request cần tiêu thụ một hoặc nhiều token; nếu không đủ token, request bị từ chối hoặc trì hoãn.

\[
T(t) = \min(B,\; T(t_0) + r(t-t_0)) - C
\]

Trong đó \(T\) là số token còn lại, \(B\) là dung lượng bucket, \(r\) là tốc độ bổ sung và \(C\) là số token tiêu thụ bởi request. Công thức minh họa trạng thái sau khi bổ sung token và xử lý request; implementation cần bảo đảm cập nhật nguyên tử.

Token bucket cho phép burst tối đa theo dung lượng bucket trong khi giữ tốc độ trung bình gần \(r\). Đây là lựa chọn phổ biến khi cần vừa cho phép burst ngắn vừa giới hạn tốc độ dài hạn.

### Leaky bucket

Request được đưa vào một hàng đợi và được xử lý hoặc phát ra với tốc độ gần cố định. Nếu queue đầy, request mới bị từ chối.

Ưu điểm:
- Làm phẳng burst và giữ tốc độ đầu ra đều hơn.
- Hữu ích khi dependency cần tải ổn định.

Hạn chế:
- Có thể tăng queue wait và latency.
- Cần giới hạn queue và thời gian chờ.
- Nếu request hết deadline trong queue, cần hủy hoặc loại bỏ an toàn.

### So sánh nhanh

| Thuật toán | Burst | Độ chính xác theo cửa sổ | Trạng thái cần lưu | Phù hợp khi |
|---|---|---|---|---|
| Fixed window | Có thể lớn ở ranh giới | Theo cửa sổ cố định | Counter và window key | Quota đơn giản |
| Sliding log | Kiểm soát tốt | Cao | Timestamp của request | Cần độ chính xác cao, volume vừa phải |
| Sliding counter | Hạn chế burst ranh giới | Xấp xỉ | Counter hai cửa sổ | Cần cân bằng chi phí và độ chính xác |
| Token bucket | Cho phép burst có giới hạn | Tốc độ trung bình | Token và thời điểm cập nhật | API cần burst ngắn có kiểm soát |
| Leaky bucket | Làm phẳng đầu ra | Tốc độ xử lý ổn định | Queue và lịch xử lý | Downstream cần tốc độ đều |

Không có thuật toán tốt nhất cho mọi tình huống. Chọn theo semantics quota, burst được phép, yêu cầu latency, volume, cách phân tán state và khả năng xử lý khi bộ lưu trạng thái gặp lỗi.

## 5. Thiết kế concurrency limit và semaphore

Concurrency limit kiểm soát số công việc đang giữ tài nguyên cùng lúc. Một cách triển khai phổ biến là semaphore: mỗi công việc phải lấy một permit trước khi bắt đầu phần xử lý được bảo vệ và trả permit khi hoàn tất.

~~~text
Request đến
    |
    v
Còn permit?
  /     \
Có       Không
|          |
v          v
Acquire   Reject / Queue có giới hạn
|          |
v          v
Xử lý     Retry-After / Backpressure
|
v
Release permit trong mọi đường kết thúc
~~~

### Vòng đời permit

Một permit phải được release trong mọi trường hợp:
- Thành công.
- Exception.
- Timeout.
- Client cancellation.
- Dependency failure.
- Worker shutdown.
- Retry hoặc chuyển giao công việc.

Nếu permit chỉ được trả ở nhánh thành công, lỗi có thể làm số permit khả dụng giảm dần và hệ thống tự khóa dù dependency đã khỏe.

Pseudocode minh họa:

~~~text
if not semaphore.try_acquire(timeout):
    return overloaded_response()

try:
    return execute_operation()
finally:
    semaphore.release()
~~~

Đây là cấu trúc khái niệm; API cụ thể tùy ngôn ngữ và thư viện. Nếu request đã bị hủy nhưng công việc phía server vẫn tiếp tục, không được release permit quá sớm trong khi tài nguyên vẫn đang được sử dụng. Permit phải gắn với vòng đời công việc thực tế, không chỉ vòng đời kết nối HTTP của caller.

### Global và per-dependency concurrency

Có thể cần nhiều tầng giới hạn:
- Global limit cho toàn service.
- Per-tenant limit để một tenant không chiếm hết capacity.
- Per-route limit cho endpoint đắt.
- Per-dependency limit cho database, payment hoặc broker.
- Per-worker limit cho tác vụ nền.
- Reserved capacity cho health check hoặc thao tác phục hồi.

Cần tránh xếp quá nhiều semaphore theo thứ tự không nhất quán, vì có thể tạo deadlock hoặc giữ permit lâu trong khi chờ permit khác. Thiết kế thứ tự acquire rõ ràng, timeout khi chờ và release đúng thứ tự.

### Weighted concurrency

Không phải request nào cũng tiêu tốn tài nguyên như nhau. Một truy vấn nhỏ và một truy vấn báo cáo lớn không nên luôn tiêu thụ cùng một permit nếu chi phí khác biệt đáng kể. Có thể dùng weighted semaphore hoặc class-based limits, trong đó request nặng tiêu thụ nhiều đơn vị capacity hơn.

Trọng số cần dựa trên số đo và được giới hạn để tránh caller tự khai báo request nhẹ. Phân loại nên dựa trên route, operation hoặc metadata đáng tin cậy từ server.

## 6. Kết hợp rate limit với queue có giới hạn và backpressure

Nếu rate limiter từ chối mọi request vượt ngưỡng, caller nhận phản hồi ngay. Trong một số hệ thống, có thể xếp một phần công việc vào queue để xử lý sau. Queue cần có giới hạn rõ ràng.

Một queue không giới hạn chỉ chuyển quá tải từ tầng xử lý sang bộ nhớ và thời gian chờ. Nó không loại bỏ quá tải.

### Queue policy

Xác định:
- Maximum depth hoặc byte size.
- Maximum queue wait.
- TTL/deadline của task.
- Chính sách ưu tiên.
- Hành vi khi queue đầy.
- Cách xử lý task hết hạn.
- Cách drain backlog sau khi dependency phục hồi.
- Cơ chế chống xử lý trùng khi redelivery.

Khi queue đầy, có thể từ chối sớm, trả trạng thái quá tải hoặc yêu cầu producer giảm tốc. Không nhận task rồi để nó chờ vô thời hạn nếu deadline nghiệp vụ đã hết.

### Backpressure trong hệ thống bất đồng bộ

Với message broker hoặc stream, consumer có thể giảm số message được nhận trước, tạm dừng partition hoặc điều chỉnh demand. Producer có thể bị giới hạn tốc độ hoặc nhận tín hiệu từ chối.

Cần theo dõi:
- Enqueue rate và completion rate.
- Queue depth và oldest message age.
- In-flight message.
- Consumer lag và partition skew.
- Retry và dead-letter.
- Thời gian drain backlog.

Queue depth ổn định nhưng oldest message age tăng vẫn là dấu hiệu xấu. SLI của tác vụ nên đo thời gian từ lúc nhận tới lúc hoàn tất, không chỉ số message trong queue.

## 7. Phạm vi giới hạn: toàn cục, theo tenant và theo dependency

Rate limit có thể được áp dụng ở nhiều phạm vi. Chọn sai phạm vi có thể khiến một caller ảnh hưởng toàn hệ thống hoặc khiến quota không có tác dụng khi request đi qua nhiều instance.

### Global limit

Giới hạn tổng traffic mà một service hoặc dependency nhận. Hữu ích để bảo vệ capacity chung, nhưng một tenant lớn có thể tiêu thụ phần lớn quota và làm tenant khác bị từ chối.

### Per-tenant hoặc per-client limit

Mỗi tenant/client có quota riêng. Điều này hỗ trợ fairness và ngăn một caller chiếm toàn bộ capacity. Cần xác thực danh tính trước khi áp quota; không dùng IP đơn lẻ làm danh tính nếu nhiều người dùng chung NAT hoặc client có thể thay đổi IP.

### Per-route hoặc operation limit

Các endpoint có chi phí khác nhau cần quota riêng. Ví dụ, API đọc cache có thể chịu rate cao hơn API tạo báo cáo hoặc thực hiện thao tác ghi.

### Per-dependency limit

Giới hạn số request hoặc concurrency đi tới một dependency. Đây là lớp quan trọng khi một service gọi nhiều downstream có capacity khác nhau.

### Multi-dimensional quota

Một request có thể chịu đồng thời nhiều giới hạn:
- Global service rate.
- Per-tenant rate.
- Per-route rate.
- Per-dependency concurrency.
- Per-tenant in-flight.
- Queue capacity.

Request chỉ được tiếp tục nếu mọi giới hạn bắt buộc đều cho phép. Cần thiết kế việc acquire nhiều limit sao cho không giữ một quota lâu trong khi chờ quota khác. Có thể dùng bước kiểm tra nguyên tử, reservation có timeout hoặc rollback permit nếu một bước sau thất bại.

## 8. Fairness, priority và bảo vệ tác vụ quan trọng

Nếu tất cả caller dùng chung một bucket, một tenant có traffic lớn có thể chiếm hết quota. Fairness giúp phân bổ capacity hợp lý giữa tenant hoặc nhóm công việc.

### Các chính sách thường gặp

- **Equal share:** mỗi tenant có quota hoặc concurrency tương đương.
- **Weighted share:** tenant hoặc nhóm có trọng số khác nhau theo hợp đồng.
- **Priority class:** tác vụ trọng yếu được ưu tiên hơn tác vụ nền hoặc best-effort.
- **Reserved capacity:** giữ một phần capacity cho health check, control plane hoặc phục hồi.
- **Fair queueing:** phục vụ luân phiên giữa các tenant hoặc nhóm thay vì để một queue lớn chặn các queue nhỏ.

Ưu tiên không nên trở thành đường bỏ qua mọi limit. Nếu traffic ưu tiên không bị giới hạn, nó vẫn có thể làm cạn dependency. Nên có ngân sách riêng và giới hạn tối đa cho từng class.

### Kiểm tra starvation

Một tenant hoặc loại task có thể bị đói nếu tenant khác liên tục chiếm permit hoặc queue. Kiểm thử cần xác minh:
- Mỗi nhóm có cơ hội được phục vụ theo chính sách.
- Request ưu tiên thấp không bị chặn vô thời hạn.
- Priority không đảo ngược bất ngờ.
- Quota không bị reset hoặc chia sai giữa instance.
- Tenant mới không được hưởng quota mặc định quá lớn.

## 9. Rate limiting trong môi trường phân tán

Khi service chạy nhiều instance, limiter cần quyết định state được lưu cục bộ hay chia sẻ.

### Limiter cục bộ trên từng instance

Ưu điểm:
- Độ trễ thấp.
- Không phụ thuộc kho state bên ngoài.
- Dễ triển khai và cô lập lỗi.

Hạn chế:
- Tổng quota có thể nhân lên theo số instance.
- Load balancing không đều có thể làm quota thực tế khác nhau.
- Autoscaling thay đổi tổng mức cho phép.
- Một caller có thể nhận quota khác nhau tùy instance được route tới.

Ví dụ, mỗi instance cho phép 100 request/giây. Với 5 instance, tổng quota có thể lên tới khoảng 500 request/giây nếu traffic phân bố đều và mỗi instance có state riêng. Nếu yêu cầu quota toàn service là 100 request/giây, cách triển khai này không đáp ứng nếu không chia quota hoặc đồng bộ state.

### Limiter dùng state chia sẻ

State có thể được lưu trong datastore hoặc dịch vụ điều phối chung. Điều này giúp quota nhất quán hơn giữa instance nhưng thêm dependency và latency.

Cần xem xét:
- Atomic increment hoặc cập nhật token.
- Race condition khi nhiều request cùng tiêu thụ quota.
- Network partition và timeout.
- Độ trễ đồng bộ.
- Hot key khi một tenant có traffic rất lớn.
- TTL và cleanup key.
- Đồng hồ giữa các node.
- Khả năng chịu lỗi của kho state.

Nếu cập nhật counter không nguyên tử, nhiều request đồng thời có thể cùng đọc quota còn lại và vượt giới hạn. Test concurrency phải xác minh tổng lượng request được chấp nhận trong giới hạn sai số đã định.

### Approximate quota và quota nghiêm ngặt

Một số hệ thống chấp nhận quota xấp xỉ để giảm độ trễ và tránh dependency tập trung. Hệ thống khác cần quota nghiêm ngặt, ví dụ giới hạn giao dịch hoặc chi phí có kiểm soát.

Báo cáo cần ghi:
- Quota là hard limit hay approximate limit.
- Mức vượt tối đa có thể xảy ra.
- Cửa sổ và độ trễ đồng bộ.
- Hành vi khi state store không khả dụng.
- Tác động của scale-out/scale-in.
- Cách phân bổ quota giữa instance.

Không tuyên bố quota toàn cục chính xác nếu implementation chỉ dùng counter cục bộ hoặc đồng bộ eventual.

## 10. Xử lý khi rate limiter hoặc kho state gặp lỗi

Limiter có thể phụ thuộc vào Redis, database, gateway hoặc control plane. Nếu chính limiter lỗi, hệ thống cần chính sách rõ.

### Fail-open và fail-closed

- **Fail-open:** khi không kiểm tra được quota, request vẫn được phép đi tiếp. Điều này ưu tiên availability nhưng có nguy cơ làm dependency quá tải.
- **Fail-closed:** khi không kiểm tra được quota, request bị từ chối. Điều này bảo vệ dependency nhưng có thể làm gián đoạn cả traffic hợp lệ.
- **Degraded/local fallback:** dùng quota cục bộ tạm thời hoặc limit bảo thủ khi state store lỗi. Cách này giảm phụ thuộc nhưng quota tổng có thể xấp xỉ.

Không có lựa chọn đúng cho mọi API. Quyết định dựa trên tác động nghiệp vụ, rủi ro quá tải và khả năng chịu lỗi của dependency được bảo vệ. Ví dụ, một API tra cứu không trọng yếu có thể chấp nhận local fallback; thao tác ghi có chi phí hoặc quota bắt buộc có thể cần fail-closed.

### Kiểm thử lỗi limiter

- Dừng hoặc làm chậm state store.
- Tạo network partition giữa một số instance và store.
- Làm đầy connection pool tới limiter.
- Làm trễ phản hồi hoặc trả lỗi không xác định.
- Khởi động lại instance khi bucket đang có token.
- Scale-out/scale-in trong lúc có traffic.
- Kiểm tra quota có bị reset ngoài dự kiến không.
- Xác minh hệ thống vẫn bảo vệ dependency theo policy dự phòng.

Cần có timeout cho limiter. Nếu mỗi request phải chờ một state store không phản hồi, chính limiter có thể trở thành bottleneck. Timeout phải nằm trong deadline tổng và có hành vi fallback đã định nghĩa.

## 11. Retry, Retry-After và tránh khuếch đại tải

Khi request bị giới hạn, caller có thể thử lại. Nếu tất cả client retry ngay lập tức, limiter sẽ tiếp tục nhận burst và dependency vẫn chịu tải lớn.

### Phản hồi từ chối

Với HTTP API, có thể dùng status phù hợp như **429 Too Many Requests** cho quota caller hoặc **503 Service Unavailable** khi service tạm không thể nhận thêm tải, tùy semantics. Header **Retry-After** có thể hướng dẫn thời điểm thử lại. Phản hồi nên giúp caller phân biệt:
- Vượt quota của client/tenant.
- Quá tải toàn service.
- Concurrency limit đã đầy.
- Dependency đang bị circuit breaker chặn.
- Request không thể được xếp hàng vì queue đầy.

Không trả cùng một thông báo chung nếu caller cần hành vi retry khác nhau.

### Retry policy

Một retry an toàn thường cần:
- Backoff tăng dần.
- Jitter để tránh đồng bộ.
- Giới hạn số lần retry.
- Deadline tổng và timeout cho mỗi attempt.
- Idempotency cho thao tác có side effect.
- Tôn trọng Retry-After nếu có.
- Không retry lỗi vĩnh viễn hoặc request không hợp lệ.

Retry không được làm tổng tải tăng vượt quá capacity. Nếu một request đã giữ permit hoặc connection, retry không nên mở thêm attempt song song mà không có chính sách rõ. Hedged request hoặc speculative retry cần được tính vào concurrency budget.

### Retry amplification

Ví dụ, 100 request ban đầu đều timeout; mỗi request retry 3 lần. Dependency có thể nhận tới 400 attempt nếu retry không được giới hạn ở nhiều lớp. Nếu client, gateway và service đều tự retry, số lần gọi có thể nhân lên. Cần xác định một nơi chịu trách nhiệm retry hoặc phối hợp budget xuyên lớp.

## 12. Kết hợp rate/concurrency limit với circuit breaker và bulkhead

Các cơ chế này bổ sung cho nhau:

- Rate limit kiểm soát tốc độ đầu vào.
- Concurrency limit kiểm soát số công việc đang hoạt động.
- Bulkhead tách biệt tài nguyên giữa nhóm request hoặc dependency.
- Circuit breaker ngừng gọi dependency khi lỗi vượt ngưỡng.
- Backpressure giảm tốc hoặc ngừng nhận việc khi downstream không theo kịp.

Ví dụ một API tổng hợp có ba dependency:
- Database phục vụ dữ liệu đơn.
- Payment provider xử lý giao dịch.
- Recommendation service cung cấp gợi ý.

Có thể đặt:
- Global request rate limit cho API.
- Per-tenant quota.
- Concurrency limit riêng cho database query.
- Bulkhead riêng cho payment và recommendation.
- Circuit breaker riêng theo dependency.
- Recommendation queue hoặc fallback có giới hạn.
- Reserved capacity cho thao tác truy vấn trạng thái giao dịch.

Nếu recommendation lỗi, không nên để các request gợi ý chiếm hết thread hoặc connection của payment. Nếu payment timeout, circuit breaker ngăn tiếp tục gọi trong khi concurrency limiter giữ số giao dịch in-flight trong giới hạn.

### Thứ tự kiểm tra

Thứ tự áp dụng phụ thuộc kiến trúc, nhưng nên tránh giữ tài nguyên đắt trong khi chờ một limiter khác. Một thiết kế thường cân nhắc:
1. Xác thực caller và xác định quota key.
2. Kiểm tra rate quota.
3. Kiểm tra concurrency/permit ở lớp cần bảo vệ.
4. Kiểm tra breaker state trước lời gọi dependency.
5. Thực hiện operation trong deadline.
6. Release permit và cập nhật kết quả trong mọi đường kết thúc.

Nếu limiter hoặc breaker ở lớp khác, cần mô tả thứ tự thực tế và xác minh không tạo race hoặc giữ permit vô ích.

## 13. Thiết kế kịch bản kiểm thử rate limiting và concurrency

Mỗi kịch bản cần có workload, phạm vi limit, trạng thái dependency, metric dự kiến và tiêu chí đạt/rớt.

### Ma trận kiểm thử

| Kịch bản | Cách tạo điều kiện | Hành vi cần xác minh |
|---|---|---|
| Tải dưới quota | Phát request thấp hơn limit | Request hợp lệ được chấp nhận |
| Chạm đúng quota | Phát gần ngưỡng trong cửa sổ | Counter/token được cập nhật đúng |
| Vượt quota | Tăng rate cao hơn limit | Request vượt ngưỡng bị xử lý theo policy |
| Burst | Gửi burst ngắn rồi giảm tải | Burst không vượt bucket/queue budget |
| Ranh giới cửa sổ | Gửi request quanh thời điểm reset | Không có mức vượt ngoài semantics đã công bố |
| Concurrent race | Nhiều client cùng tiêu thụ quota | Cập nhật nguyên tử hoặc sai số nằm trong giới hạn |
| Slow dependency | Tăng thời gian xử lý downstream | Concurrency không tăng vô hạn |
| Permit leak | Tạo exception/timeout/cancel | Permit được release đúng vòng đời |
| Queue full | Tạo đầu vào nhanh hơn consumer | Queue bị giới hạn và caller nhận phản hồi đúng |
| Tenant noisy neighbor | Một tenant tạo burst lớn | Tenant khác vẫn có fairness/capacity |
| Limiter store failure | Làm store timeout hoặc mất kết nối | Fail-open/closed/fallback đúng policy |
| Scale-out | Thêm instance khi đang có tải | Quota tổng không tăng ngoài dự kiến |
| Retry storm | Client retry đồng bộ | Backoff/jitter và retry budget hạn chế khuếch đại |
| Dependency recovery | Downstream phục hồi sau overload | Traffic tăng lại có kiểm soát |

### Ví dụ test case

**ID:** LIMIT-OVERLOAD-01

**Mục tiêu:** xác minh API không chuyển quá tải của một tenant sang database dùng chung.

**Tiền điều kiện:**
- Có hai tenant thử với quota riêng.
- Database có concurrency budget đã xác định.
- Metrics về request rate, in-flight, pool wait, queue và SLI được thu thập.
- Retry policy và response contract đã ghi.

**Thực hiện:**
1. Chạy workload baseline cho cả hai tenant.
2. Tăng request rate của tenant A vượt quota.
3. Giữ tenant B ở mức tải hợp lệ.
4. Tăng latency database trong một kịch bản riêng để kiểm tra concurrency cap.
5. Gửi thêm burst và một số request bị timeout để kiểm tra retry.
6. Quan sát request được chấp nhận/từ chối, permit, queue và downstream calls.
7. Giảm tải, gỡ fault và chờ hệ thống ổn định.

**Tiêu chí đạt:**
- Tenant A bị giới hạn theo quota đã định.
- Tenant B vẫn được phục vụ trong phạm vi cam kết.
- Database in-flight không vượt concurrency budget đã cấu hình ngoài sai số được chấp nhận.
- Queue không vượt maximum depth/age.
- Permit được trả sau success, exception, timeout và cancellation.
- Retry không khuếch đại tải vượt ngân sách.
- SLI của traffic hợp lệ đáp ứng mục tiêu.
- Không có giao dịch trùng hoặc chưa rõ kết quả.

## 14. Chỉ số cần quan sát

Đo cả lượng traffic, quyết định limiter, trạng thái tài nguyên và kết quả caller.

### Rate limiter metrics

- Requests allowed và rejected.
- Rejection ratio theo tenant, route và dependency.
- Token balance hoặc quota usage.
- Window counter và reset time.
- Limiter evaluation latency.
- State store error/timeout.
- Local fallback/fail-open/fail-closed count.
- Số lần quota được thay đổi và config version.

### Concurrency metrics

- Current in-flight và maximum observed.
- Permit available, acquired, released và wait time.
- Acquisition timeout.
- Active request/task duration.
- Semaphore saturation.
- Pool active/idle/pending.
- Số request bị từ chối do concurrency cap.
- Số permit còn giữ sau khi request/task đã kết thúc.

### Queue và downstream metrics

- Queue depth và oldest age.
- Enqueue/completion rate.
- Consumer lag, retry và dead-letter.
- Dependency request rate, latency, error và timeout.
- Circuit breaker state.
- Database connection wait, lock wait và replication lag.
- CPU, memory, thread và network saturation.

### SLI của caller

- Success ratio của request và journey.
- p95/p99 latency.
- Tỷ lệ bị từ chối theo quota so với tỷ lệ lỗi thật.
- Task completion trong deadline.
- Fairness giữa tenant.
- Tỷ lệ retry thành công và số attempt trung bình.

Không coi tỷ lệ từ chối cao tự động là thành công. Limiter có thể đang từ chối quá nhiều traffic hợp lệ vì cấu hình sai. Cần đánh giá cả bảo vệ dependency lẫn trải nghiệm của caller.

## 15. Tiêu chí đạt/rớt và điều kiện phục hồi

Một chính sách limit có thể được xem là đạt khi:
- Traffic trong quota được phục vụ theo SLO.
- Traffic vượt quota bị từ chối hoặc trì hoãn theo hợp đồng.
- Concurrency tới dependency nằm trong ngân sách.
- Queue có giới hạn và task không chờ quá deadline.
- Tenant hoặc class được bảo vệ theo fairness policy.
- Lỗi limiter có hành vi dự phòng đúng thiết kế.
- Retry không tạo tải khuếch đại không kiểm soát.
- Permit được giải phóng trong mọi đường kết thúc.
- Khi tải giảm, quota và capacity trở lại bình thường mà không cần reset thủ công ngoài thiết kế.
- Dependency phục hồi không bị nhận lại toàn bộ burst cùng lúc.

### Hành vi khi limit được nới lại

Sau overload, không nên mặc định nâng limit về tối đa ngay lập tức. Nếu dependency vừa phục hồi, tăng tải theo từng bước có thể an toàn hơn. Theo dõi latency, error ratio, saturation và queue trong từng giai đoạn.

Một số hệ thống dùng adaptive concurrency limit dựa trên latency hoặc tín hiệu queue. Khi đó, test cần xác minh:
- Limit giảm khi latency hoặc saturation xấu đi.
- Limit tăng dần khi hệ thống ổn định.
- Không dao động liên tục do tín hiệu nhiễu.
- Có giới hạn min/max rõ.
- Một tenant hoặc request nặng không làm thuật toán học sai cho toàn hệ thống.
- Hành vi khi telemetry mất được xác định.

Adaptive limit cần được đánh giá với nhiều profile tải và fault, không chỉ một lần chạy thành công.

## 16. Những sai lầm thường gặp

**Chỉ đặt rate limit mà không đặt concurrency limit.** Request rate thấp vẫn có thể giữ tài nguyên lâu nếu dependency chậm. Theo dõi in-flight và hold time.

**Chỉ giới hạn ở gateway.** Một request có thể tạo nhiều lời gọi downstream. Đặt giới hạn tại resource thực sự có nguy cơ bão hòa.

**Dùng queue không giới hạn.** Quá tải được chuyển thành memory growth và task hết hạn. Đặt max depth, max age và chính sách khi đầy.

**Dùng limiter cục bộ nhưng công bố quota toàn cục.** Tổng quota có thể nhân theo số instance. Ghi rõ semantics và kiểm thử scale-out.

**Cập nhật quota không nguyên tử.** Nhiều request đồng thời có thể cùng vượt limit. Kiểm thử race và atomicity.

**Không trả permit khi exception.** Semaphore dần cạn dù công việc đã kết thúc. Dùng cleanup bảo đảm trong mọi đường thoát.

**Release permit khi caller timeout dù server vẫn chạy.** Concurrency thực tế bị vượt vì công việc cũ còn chiếm tài nguyên. Gắn permit với vòng đời xử lý phía server.

**Retry ngay khi bị từ chối.** Retry đồng bộ tạo burst mới. Tôn trọng Retry-After, backoff và jitter.

**Fail-open không giới hạn khi limiter store lỗi.** Dependency có thể bị quá tải. Chọn policy theo rủi ro và có local fallback bảo thủ khi phù hợp.

**Một quota cho mọi loại request.** Request nhẹ và request nặng có chi phí khác nhau. Cân nhắc quota theo route, tenant hoặc trọng số.

**Đánh giá limiter chỉ bằng số request bị từ chối.** Cần xác minh SLI, fairness, downstream capacity và tác vụ bị ảnh hưởng.

## 17. Checklist thiết kế và kiểm thử

- [ ] Phân biệt rõ rate limit, concurrency limit, queue limit và backpressure.
- [ ] Xác định dependency và tài nguyên cần bảo vệ.
- [ ] Baseline workload, latency, throughput và saturation đã được đo.
- [ ] Limit được chọn dựa trên benchmark, SLO và headroom.
- [ ] Thuật toán rate limiting phù hợp semantics quota và burst.
- [ ] Có giới hạn global, tenant, route hoặc dependency theo yêu cầu.
- [ ] Concurrency permit có vòng đời và cleanup trong mọi đường kết thúc.
- [ ] Queue có max depth, max age và chính sách khi đầy.
- [ ] Fairness, priority và reserved capacity được xác định.
- [ ] Distributed quota có semantics atomicity và sai số được công bố.
- [ ] Hành vi khi limiter store lỗi được định nghĩa và kiểm thử.
- [ ] Retry có deadline, budget, backoff, jitter và idempotency.
- [ ] Circuit breaker và bulkhead phối hợp với limit theo đúng thứ tự.
- [ ] Có kịch bản burst, race, slow dependency, tenant overload và retry storm.
- [ ] Đo allowed/rejected, in-flight, permit, queue, downstream và caller SLI.
- [ ] Scale-out/scale-in không làm quota thay đổi ngoài dự kiến.
- [ ] Traffic được khôi phục dần sau overload và dependency recovery.
- [ ] Bằng chứng gắn với Experiment ID, config version và workload profile.

Rate limiting và giới hạn đồng thời giúp hệ thống kiểm soát cả tốc độ đầu vào lẫn số công việc đang giữ tài nguyên. Khi các giới hạn được đặt theo năng lực đo được, áp dụng đúng phạm vi, kết hợp queue/backpressure và kiểm thử cả đường lỗi, dịch vụ có thể từ chối quá tải một cách có kiểm soát, bảo vệ dependency và giữ chất lượng cho traffic hợp lệ trong các tình huống tải tăng hoặc phục hồi sau sự cố.
