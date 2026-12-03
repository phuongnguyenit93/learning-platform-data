# Deadlock, livelock và starvation trong phối hợp công việc

## Mục tiêu học tập

Trong chương **Đồng thời và song song** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt deadlock, livelock và starvation dựa trên trạng thái chờ, tiến triển và tính công bằng.
2. Giải thích bốn điều kiện kinh điển có thể dẫn đến deadlock và cách biểu diễn quan hệ chờ bằng đồ thị.
3. Nhận diện các tình huống mắc kẹt liên quan đến lock, semaphore, queue, I/O, transaction và tài nguyên dùng chung.
4. Chọn cách phòng tránh, phát hiện và phục hồi deadlock phù hợp với hệ thống.
5. Hiểu vì sao retry, backoff, priority và chính sách lập lịch có thể tạo livelock hoặc starvation.
6. Thiết kế cơ chế phối hợp có tiến triển, giới hạn thời gian chờ và bảo đảm các công việc không bị bỏ đói vô thời hạn.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Các hiện tượng có thể xảy ra giữa thread, process, task, transaction, worker, dịch vụ hoặc thiết bị. Tên API và bảo đảm về lock, timeout, cancellation hay scheduler phụ thuộc nền tảng.

## 1. Khi nhiều công việc phải phối hợp

Trong hệ thống đồng thời, nhiều công việc có thể cần cùng sử dụng một tài nguyên hoặc chờ kết quả của nhau:

- Hai thread cần lock để cập nhật cấu trúc dữ liệu.
- Nhiều request cùng cần một connection trong connection pool.
- Một transaction giữ khóa bản ghi và chờ khóa khác.
- Một worker chờ message trong khi producer chờ queue có chỗ trống.
- Hai dịch vụ gọi đồng bộ lẫn nhau và cùng chờ phản hồi.
- Một tác vụ cần CPU, bộ nhớ, thiết bị hoặc quyền truy cập do tác vụ khác đang giữ.

Phối hợp giúp bảo vệ dữ liệu và sử dụng tài nguyên có kiểm soát. Tuy nhiên, nếu các quan hệ chờ không được thiết kế cẩn thận, hệ thống có thể mất khả năng tiến triển.

Ba hiện tượng thường bị nhầm lẫn:

| Hiện tượng | Điều gì đang xảy ra? | Hệ thống có tiếp tục làm việc hữu ích không? |
| --- | --- | --- |
| **Deadlock — bế tắc** | Một nhóm công việc chờ lẫn nhau hoặc chờ tài nguyên mà không bên nào trong nhóm có thể tự giải phóng | Nhóm công việc bị mắc kẹt; phần khác của hệ thống có thể vẫn chạy |
| **Livelock — khóa sống** | Các công việc vẫn hoạt động, đổi trạng thái hoặc retry nhưng liên tục cản trở nhau | Có hoạt động nhưng không đạt tiến triển hữu ích |
| **Starvation — bỏ đói** | Một công việc liên tục bị trì hoãn hoặc không được cấp tài nguyên vì chính sách hoặc cạnh tranh | Các công việc khác vẫn tiến triển, nhưng một bên bị chờ quá lâu hoặc vô hạn |

Điểm chung là một công việc không đạt mục tiêu đúng hạn. Điểm khác nằm ở việc nó đang bị chặn, đang hoạt động vô ích hay bị các công việc khác liên tục vượt lên.

## 2. Deadlock là gì?

**Deadlock** xảy ra khi một nhóm công việc không thể tiếp tục vì mỗi công việc đang chờ một sự kiện hoặc tài nguyên chỉ có thể được cung cấp bởi một công việc khác trong cùng nhóm, và không có cơ chế nào phá vỡ vòng chờ đó.

Ví dụ đơn giản với hai lock:

~~~text
Thread A                         Thread B
--------                         --------
giữ Lock 1                       giữ Lock 2
chờ Lock 2                       chờ Lock 1
không thể nhả Lock 1             không thể nhả Lock 2
~~~

Thread A chỉ tiếp tục khi có Lock 2. Thread B chỉ tiếp tục khi có Lock 1. Nhưng mỗi thread đang giữ lock mà thread kia cần. Nếu không có timeout, hủy, thu hồi hoặc cơ chế phá vỡ vòng chờ, cả hai có thể bị mắc kẹt vô thời hạn.

~~~mermaid
flowchart LR
    A["Thread A<br/>giữ Lock 1"] -->|"chờ"| L2["Lock 2"]
    L2 -->|"đang được giữ bởi"| B["Thread B"]
    B -->|"chờ"| L1["Lock 1"]
    L1 -->|"đang được giữ bởi"| A
~~~

Deadlock không nhất thiết chỉ liên quan đến mutex. Một công việc có thể chờ:

- Semaphore hoặc slot trong pool.
- Message mà bên giữ tài nguyên không bao giờ gửi.
- Kết quả RPC từ dịch vụ đang chờ chính request của nó.
- Transaction khác đang giữ khóa.
- Thiết bị hoặc tài nguyên không thể được cấp cho đến khi một công việc khác hoàn tất.

## 3. Bốn điều kiện kinh điển của deadlock

Trong mô hình tài nguyên kinh điển, deadlock có thể xảy ra khi đồng thời tồn tại bốn điều kiện, thường được gọi là **Coffman conditions**:

| Điều kiện | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Mutual exclusion — loại trừ tương hỗ** | Ít nhất một tài nguyên chỉ có thể được một công việc sử dụng tại một thời điểm | Mutex chỉ có một owner |
| **Hold and wait — giữ và chờ** | Công việc đang giữ ít nhất một tài nguyên, đồng thời chờ thêm tài nguyên khác | Thread giữ Lock A rồi chờ Lock B |
| **No preemption — không thu hồi cưỡng bức** | Tài nguyên không thể bị lấy khỏi owner một cách an toàn; owner phải tự giải phóng | Lock được nhả khi thread unlock |
| **Circular wait — chờ vòng tròn** | Có một chuỗi công việc, mỗi công việc chờ tài nguyên do công việc kế tiếp giữ, và chuỗi quay lại điểm đầu | A chờ B, B chờ C, C chờ A |

Trong mô hình này, cả bốn điều kiện cùng tồn tại là điều kiện cần để deadlock có thể hình thành. Muốn phòng tránh lớp deadlock đó, thiết kế có thể phá vỡ ít nhất một điều kiện.

Lưu ý: đây là mô hình tài nguyên kinh điển. Deadlock trong giao thức message, distributed system hoặc chuỗi callback có thể cần mô hình quan hệ chờ rộng hơn, nhưng vẫn có thể phân tích bằng cách tìm vòng phụ thuộc không có đường tiến triển.

### Phá vỡ từng điều kiện

**Loại trừ tương hỗ:** nếu tài nguyên có thể dùng chung an toàn, hãy thiết kế nó thành immutable hoặc read-only. Không phải tài nguyên nào cũng có thể chia sẻ đồng thời; dữ liệu mutable thường vẫn cần đồng bộ.

**Giữ và chờ:** yêu cầu công việc lấy đủ tài nguyên trước khi bắt đầu, hoặc nhả tài nguyên đang giữ trước khi chờ tài nguyên khác. Cách này có thể làm giảm khả năng sử dụng tài nguyên và không phải lúc nào cũng khả thi.

**Không thu hồi cưỡng bức:** với tài nguyên có thể khôi phục an toàn, hệ thống có thể thu hồi hoặc rollback khi không lấy được tài nguyên tiếp theo. Không áp dụng tùy tiện cho lock hoặc thao tác có side effect không thể đảo ngược.

**Chờ vòng tròn:** đặt thứ tự toàn cục cho việc lấy tài nguyên, rồi yêu cầu mọi công việc lấy theo cùng thứ tự. Đây là một cách phòng tránh deadlock phổ biến.

## 4. Đồ thị cấp phát tài nguyên và đồ thị chờ

Khi hệ thống có nhiều thread và tài nguyên, đọc log riêng lẻ thường không đủ để hiểu vòng chờ. Có thể mô hình hóa quan hệ bằng đồ thị.

### Resource allocation graph

Đồ thị cấp phát tài nguyên dùng:

- Nút công việc/process/thread.
- Nút tài nguyên.
- Cạnh từ công việc tới tài nguyên: công việc đang yêu cầu tài nguyên.
- Cạnh từ tài nguyên tới công việc: tài nguyên đang được cấp cho công việc đó.

~~~mermaid
flowchart LR
    P1["Process A"] -->|"request"| R2["Resource 2"]
    R1["Resource 1"] -->|"allocated"| P1
    P2["Process B"] -->|"request"| R1
    R2 -->|"allocated"| P2
~~~

Với một instance cho mỗi loại tài nguyên, chu trình trong resource allocation graph là dấu hiệu deadlock theo mô hình cơ bản. Khi một loại tài nguyên có nhiều instance, chu trình có thể chỉ ra khả năng deadlock nhưng chưa đủ để kết luận; phải xét số instance và các yêu cầu còn lại.

### Wait-for graph

Để đơn giản hóa, có thể tạo **wait-for graph**:

- Mỗi nút là một công việc.
- Cạnh A → B nghĩa là A đang chờ một tài nguyên hoặc sự kiện mà B đang giữ hoặc phải giải phóng.

~~~mermaid
flowchart LR
    A["Task A"] --> B["Task B"]
    B --> C["Task C"]
    C --> A
~~~

Một chu trình trong wait-for graph là dấu hiệu trực tiếp của vòng chờ. Trong hệ thống thực tế, phải xác định cạnh có đúng quan hệ sở hữu/chờ hay không; cạnh có thể thay đổi khi task timeout, cancel, retry hoặc tài nguyên được chuyển giao.

## 5. Deadlock có thể xuất hiện ngoài lock

### Semaphore và giới hạn tài nguyên

Một nhóm worker có thể giữ các slot semaphore khác nhau rồi chờ slot còn lại. Nếu không có quy tắc lấy tài nguyên thống nhất, vòng chờ vẫn hình thành.

### Connection pool

Một request giữ connection A rồi gọi hàm cần connection B. Các request khác giữ connection B và chờ connection A. Nếu pool hết slot, tất cả có thể chờ nhau dù database vẫn hoạt động.

### Queue và producer-consumer

Producer có thể giữ một lock khi gửi vào queue đầy; consumer cần cùng lock để lấy phần tử ra. Producer chờ queue có chỗ, consumer chờ lock mà producer đang giữ. Đây là deadlock do phối hợp lock và queue.

### RPC hoặc callback lồng nhau

Dịch vụ A gọi đồng bộ B; B gọi lại A và chờ kết quả. Nếu A chỉ có thể xử lý callback khi request ban đầu kết thúc, hai bên có thể tạo vòng chờ.

### Transaction và khóa bản ghi

Transaction A khóa record 1 rồi chờ record 2. Transaction B khóa record 2 rồi chờ record 1. Cơ sở dữ liệu có thể phát hiện vòng chờ và hủy một transaction, nhưng ứng dụng vẫn cần xử lý retry và tính idempotent.

### Distributed deadlock

Vòng chờ có thể kéo dài qua nhiều process hoặc dịch vụ. Không một process đơn lẻ nào nhìn thấy toàn bộ quan hệ; cần trace, correlation ID, timeout và thông tin tài nguyên từ nhiều thành phần để tái dựng wait-for graph.

## 6. Phòng tránh deadlock bằng thứ tự lấy tài nguyên

Một quy tắc phổ biến là định nghĩa **global lock order**:

~~~text
Lock A < Lock B < Lock C < Lock D

Mọi thread phải lấy lock theo thứ tự tăng dần.
Không thread nào được lấy Lock C rồi quay lại lấy Lock A.
~~~

Ví dụ:

~~~text
Thread A:
    lock(Lock A)
    lock(Lock B)
    cập_nhật()
    unlock(Lock B)
    unlock(Lock A)

Thread B:
    lock(Lock A)
    lock(Lock B)
    đọc()
    unlock(Lock B)
    unlock(Lock A)
~~~

Vì mọi thread lấy Lock A trước Lock B, không thể tạo chu trình chỉ từ việc đảo thứ tự hai lock này.

Trong hệ thống có nhiều loại tài nguyên, có thể gán thứ hạng cho từng loại và yêu cầu mọi đường code tuân theo thứ hạng. Cần tính cả lock ẩn bên trong thư viện, callback và hàm gọi lồng nhau; chỉ thống nhất thứ tự ở một vài đoạn code chưa chắc đủ.

### Giảm thời gian giữ lock

- Chỉ giữ lock trong đoạn cần bảo vệ invariant.
- Không gọi RPC, đọc đĩa hoặc chờ I/O khi đang giữ lock nếu có thể tránh.
- Không gọi callback tùy ý khi đang giữ lock; callback có thể lấy lock khác hoặc gọi ngược vào thành phần hiện tại.
- Không giữ lock qua thao tác chờ user, timer hoặc task khác.
- Dùng cấu trúc immutable hoặc snapshot để giảm thời gian đọc dưới lock.

Giảm thời gian giữ lock làm giảm contention và rủi ro deadlock, nhưng không tự loại bỏ mọi vòng chờ nếu thứ tự lấy tài nguyên vẫn mâu thuẫn.

## 7. Phòng tránh, tránh né và phát hiện deadlock

Ba cách tiếp cận có mục tiêu khác nhau:

| Cách tiếp cận | Ý tưởng | Khi phù hợp |
| --- | --- | --- |
| **Prevention — phòng tránh** | Thiết kế để ít nhất một điều kiện Coffman không thể xảy ra | Ứng dụng kiểm soát được thứ tự lock, ownership và cấu trúc tài nguyên |
| **Avoidance — tránh né** | Chỉ cấp tài nguyên nếu trạng thái sau cấp phát vẫn an toàn theo mô hình nhu cầu đã biết | Hệ thống có thể biết trước nhu cầu tối đa và số instance tài nguyên |
| **Detection and recovery — phát hiện và phục hồi** | Cho phép yêu cầu tài nguyên, định kỳ phát hiện vòng chờ rồi phá vòng | Database, hệ thống có nhiều giao dịch hoặc tài nguyên khó lập lịch trước |

### Avoidance và trạng thái an toàn

Thuật toán Banker là ví dụ kinh điển: hệ thống theo dõi tài nguyên đang có, đã cấp và nhu cầu tối đa của từng process. Trước khi cấp một yêu cầu, nó kiểm tra xem có tồn tại thứ tự hoàn tất mà mọi process đều có thể nhận đủ tài nguyên còn thiếu hay không.

Nếu trạng thái sau cấp phát không an toàn, hệ thống trì hoãn yêu cầu. Trạng thái không an toàn không nhất thiết có nghĩa deadlock đã xảy ra; nó có nghĩa hệ thống không còn bảo đảm tìm được thứ tự hoàn tất theo giả định của thuật toán.

Trong ứng dụng tổng quát, nhu cầu tối đa thường khó biết trước nên avoidance kiểu Banker không phải lúc nào cũng thực tế.

### Detection và recovery

Hệ thống có thể theo dõi wait-for graph hoặc cấu trúc chờ của lock/transaction. Khi phát hiện chu trình, cần chọn cách phá vòng:

- Hủy một transaction hoặc task và rollback.
- Thu hồi một tài nguyên có thể khôi phục.
- Yêu cầu một công việc nhả tài nguyên và thử lại sau.
- Khởi động lại một thành phần nếu không có cách phục hồi nhỏ hơn.

Chọn victim cần xét chi phí rollback, mức ưu tiên, công việc đã hoàn thành, số tài nguyên đang giữ và nguy cơ lặp lại. Nếu luôn hủy cùng một task, hệ thống có thể biến deadlock thành starvation.

## 8. Timeout và cancellation: hữu ích nhưng không phải thuốc chữa mọi deadlock

Timeout giới hạn thời gian một công việc chờ tài nguyên hoặc phản hồi. Khi hết hạn, caller có thể hủy, rollback hoặc trả lỗi.

Timeout giúp:

- Tránh chờ vô hạn trong các API có thể giới hạn thời gian.
- Phát hiện dịch vụ phụ thuộc không phản hồi.
- Giải phóng worker hoặc connection nếu thao tác được hủy an toàn.
- Tạo cơ hội retry sau khi trạng thái được phục hồi.

Nhưng timeout không tự phá deadlock nếu:

- Thread không thể bị hủy hoặc không kiểm tra cancellation.
- Tài nguyên vẫn bị giữ sau khi caller bỏ chờ.
- Một thao tác đã tạo side effect nhưng caller không biết kết quả.
- Các bên timeout gần như cùng lúc rồi retry theo cùng nhịp, gây livelock.

Khi timeout, cần quy định rõ ai cleanup, ai rollback, tài nguyên nào được nhả và liệu thao tác có thể retry an toàn hay không.

## 9. Livelock là gì?

**Livelock** xảy ra khi các công việc vẫn chạy và liên tục phản ứng với nhau, nhưng hành động của chúng khiến không bên nào hoàn thành công việc hữu ích.

Ví dụ hai worker cùng tuân thủ quy tắc “nếu gặp xung đột thì nhường đường”:

~~~text
Worker A: thấy B -> nhường -> thử lại
Worker B: thấy A -> nhường -> thử lại
Worker A: thấy B -> nhường -> thử lại
Worker B: thấy A -> nhường -> thử lại
...
~~~

Hai worker không bị block; chúng liên tục thay đổi trạng thái. Nhưng nếu cả hai luôn nhường cùng lúc, không ai đi qua được.

### Livelock khác deadlock

| Dấu hiệu | Deadlock | Livelock |
| --- | --- | --- |
| Trạng thái task | Thường blocked/waiting | Thường runnable/active, liên tục retry hoặc đổi trạng thái |
| CPU activity | Có thể thấp ở nhóm bị kẹt | Có thể cao do retry và phản ứng lặp |
| Trạng thái hệ thống | Vòng chờ không thể tự tiến triển | Có hoạt động nhưng không đạt mục tiêu |
| Cách xử lý | Phá vòng chờ, đổi thứ tự tài nguyên, rollback | Phá nhịp tương tác, giảm retry đồng bộ, dùng backoff/jitter hoặc điều phối |

CPU utilization cao không tự chứng minh livelock; cần xác nhận công việc có lặp lại mà không tạo tiến triển nghiệp vụ.

## 10. Nguyên nhân và cách giảm livelock

### Retry đồng bộ

Hai bên gặp lỗi tạm thời, đợi cùng một khoảng cố định rồi retry. Nếu cả hai bắt đầu cùng lúc, chúng có thể tiếp tục va chạm theo cùng nhịp.

### Tránh va chạm bằng backoff

**Exponential backoff** tăng thời gian chờ sau mỗi lần thất bại; **jitter** thêm yếu tố ngẫu nhiên để các bên không retry cùng thời điểm.

~~~text
delay = min(max_delay, base_delay * 2^attempt)
wait = random_between(0, delay)
retry_after(wait)
~~~

Đây là mã giả. Cần giới hạn số lần retry, tổng thời gian chờ và deadline của request. Backoff không bảo đảm thành công nếu tài nguyên luôn quá tải hoặc lỗi là vĩnh viễn.

### Các cách xử lý khác

- Dùng token, lease hoặc leader để chỉ một bên thực hiện hành động tại một thời điểm.
- Đặt thứ tự ưu tiên hoặc thứ tự lấy tài nguyên nhất quán.
- Dùng queue để tuần tự hóa phần thao tác xung đột.
- Thêm ngưỡng retry và chuyển sang trạng thái lỗi có thể quan sát.
- Dùng idempotency key để retry không nhân đôi side effect.
- Tạo timeout có jitter thay vì cho mọi client cùng timeout ở một mốc.

## 11. Starvation là gì?

**Starvation** xảy ra khi một công việc có thể tiếp tục chờ hoặc liên tục bị trì hoãn vì tài nguyên luôn được cấp cho công việc khác. Hệ thống vẫn tiến triển, nhưng một task hoặc một nhóm task không nhận được phần tài nguyên cần thiết trong thời gian hợp lý.

Ví dụ:

- Scheduler luôn chọn task ưu tiên cao; task ưu tiên thấp không bao giờ được chạy khi tải cao liên tục.
- Reader liên tục vào một read-write lock; writer cứ chờ mãi không lấy được quyền ghi.
- Một request luôn đứng cuối queue vì công việc mới được ưu tiên trước.
- Một transaction liên tục bị chọn làm victim và rollback khi có xung đột.
- Một tenant chiếm phần lớn connection pool, khiến tenant khác không có slot.

Starvation không nhất thiết có vòng chờ. Một task có thể chỉ bị các task khác liên tục vượt lên.

### Starvation và deadlock

- Deadlock: một nhóm công việc bị mắc kẹt trong vòng chờ; nhóm đó không thể tự tiến triển.
- Starvation: công việc bị bỏ đói trong khi các công việc khác vẫn được xử lý.

Một hệ thống có thể có cả hai hiện tượng ở những phần khác nhau. Ví dụ, hai transaction deadlock trong khi một request khác bị starvation vì liên tục mất quyền truy cập vào pool.

## 12. Fairness và các chính sách chống starvation

**Fairness (tính công bằng)** mô tả cách hệ thống phân phối cơ hội sử dụng tài nguyên giữa các công việc. Công bằng không nhất thiết có nghĩa mọi công việc nhận đúng cùng lượng CPU hoặc cùng thời gian hoàn tất; nó cần phù hợp với mục tiêu và hợp đồng của hệ thống.

Một số chính sách:

| Chính sách | Cách hoạt động | Lợi ích | Đánh đổi |
| --- | --- | --- | --- |
| **FIFO queue** | Phục vụ theo thứ tự vào hàng đợi | Dễ hiểu, giảm việc bị vượt mặt | Một job chậm có thể làm các job sau phải chờ |
| **Aging** | Tăng dần ưu tiên khi task chờ lâu | Giảm starvation của task ưu tiên thấp | Task cũ có thể chiếm tài nguyên trước task khẩn cấp |
| **Round-robin** | Luân phiên cấp quantum hoặc lượt phục vụ | Chia cơ hội giữa các task | Có thể không tối ưu cho workload khác nhau về chi phí |
| **Weighted fair scheduling** | Phân bổ theo trọng số/nhóm | Hỗ trợ quota và nhiều tenant | Cần chọn trọng số và giám sát |
| **Bounded waiting** | Đặt giới hạn số lần task khác được vượt trước | Tạo cam kết chờ có giới hạn trong phạm vi mô hình | Có thể giảm throughput hoặc tính linh hoạt |
| **Admission control** | Giới hạn số công việc được nhận vào | Ngăn queue và tài nguyên bị chiếm vô hạn | Có thể từ chối hoặc trì hoãn tải mới |

Không phải lock hay scheduler nào cũng bảo đảm fairness. Một primitive có thể ưu tiên throughput hơn thứ tự FIFO; cần đọc hợp đồng API thay vì suy đoán từ tên gọi.

## 13. Priority inversion: khi ưu tiên cao phải chờ ưu tiên thấp

**Priority inversion** xảy ra khi một công việc ưu tiên cao bị chặn bởi tài nguyên do công việc ưu tiên thấp giữ. Nếu một công việc ưu tiên trung bình liên tục chiếm CPU, owner ưu tiên thấp không được chạy để nhả lock; công việc ưu tiên cao vì thế tiếp tục chờ.

Ví dụ:

1. Task L (ưu tiên thấp) lấy mutex.
2. Task H (ưu tiên cao) cần mutex đó và bị block.
3. Task M (ưu tiên trung bình) liên tục được scheduler chạy, làm L không có CPU để hoàn tất và nhả mutex.
4. H phải chờ L dù H có ưu tiên cao hơn M.

Một kỹ thuật là **priority inheritance**: tạm thời nâng ưu tiên của owner đang giữ lock lên mức cần thiết để nó có thể chạy và nhả lock. **Priority ceiling** là một chính sách khác đặt mức ưu tiên trần cho tài nguyên theo quy tắc hệ thống.

Các kỹ thuật này xử lý một dạng đảo ưu tiên; chúng không tự giải quyết mọi deadlock hoặc starvation. Cần xem scheduler, loại lock và quy tắc real-time của nền tảng.

## 14. Phát hiện và đo ba hiện tượng

Không nên dựa vào một metric duy nhất. Cần kết hợp trạng thái task, quan hệ tài nguyên và tiến triển nghiệp vụ.

| Dấu hiệu/metric | Deadlock | Livelock | Starvation |
| --- | --- | --- | --- |
| Thread/task state | Nhiều task blocked chờ lẫn nhau | Task active/runnable, retry liên tục | Một task chờ lâu; task khác vẫn chạy |
| Wait-for graph | Có chu trình bế tắc | Thường không có vòng chờ tài nguyên tương ứng | Có thể không có chu trình |
| CPU usage | Có thể thấp ở nhóm mắc kẹt | Có thể cao do hoạt động lặp | Phụ thuộc phần việc của task bị đói |
| Retry count | Không nhất thiết tăng | Thường tăng cao | Có thể không liên quan |
| Wait time | Một số task chờ không giới hạn | Task không chờ lâu nhưng không hoàn tất | Một task có thời gian chờ bất thường |
| Progress counter | Không tăng cho nhóm deadlock | Hoạt động tăng nhưng tiến triển hữu ích không tăng | Tổng thể tăng, một task/tenant không tiến triển |

### Quy trình điều tra

1. Xác định task, thread, process hoặc request không hoàn tất.
2. Ghi thời điểm bắt đầu, thời gian chờ, trạng thái hiện tại và deadline.
3. Thu thập lock owner, semaphore count, queue capacity, connection và resource handle.
4. Dựng wait-for graph nếu nghi deadlock; tìm chu trình và xác minh từng cạnh.
5. Nếu CPU/hoạt động cao, kiểm tra retry, rollback, collision và trạng thái lặp để tìm livelock.
6. Nếu các task khác vẫn hoàn tất nhưng một task chờ lâu, kiểm tra fairness, priority, queue order và quota để tìm starvation.
7. Đối chiếu log/tracing theo correlation ID giữa nhiều thread hoặc dịch vụ.
8. Ghi lại điều kiện tái hiện, cách phá vòng và hậu quả của việc hủy/retry.

### Watchdog và progress indicator

Watchdog có thể cảnh báo khi một task giữ lock quá lâu hoặc không cập nhật progress counter. Nhưng một task xử lý dữ liệu lớn hợp lệ cũng có thể chạy lâu; cảnh báo phải dựa vào deadline và tiến triển mong đợi, không chỉ một ngưỡng thời gian cố định.

## 15. Phục hồi khi đã xảy ra deadlock hoặc starvation

### Phục hồi deadlock

- Xác định chu trình và các tài nguyên liên quan.
- Chọn task/transaction có thể rollback an toàn.
- Giải phóng tài nguyên và thông báo cho bên bị hủy.
- Retry với backoff, giới hạn số lần và idempotency.
- Ghi lại nguyên nhân để sửa thứ tự lấy tài nguyên hoặc cấu trúc phối hợp.

Không nên tự ý kill thread đang giữ lock nếu runtime không bảo đảm trạng thái tài nguyên sau khi thread bị dừng. Việc hủy cưỡng bức giữa một cập nhật có thể làm dữ liệu ở trạng thái không nhất quán.

### Phục hồi livelock

- Phá nhịp retry đồng bộ bằng backoff/jitter.
- Chọn một bên làm coordinator hoặc dùng token.
- Giới hạn retry và chuyển sang trạng thái lỗi có thể xử lý.
- Giảm cạnh tranh bằng queue hoặc phân vùng tài nguyên.
- Bảo đảm mỗi lần retry có thay đổi điều kiện hoặc có lý do hợp lệ.

### Phục hồi starvation

- Điều chỉnh fairness hoặc aging.
- Giới hạn mức ưu tiên và tránh task ưu tiên cao chiếm tài nguyên vô hạn.
- Dành quota tối thiểu cho tenant hoặc loại công việc.
- Chia nhỏ job dài hoặc đặt quantum.
- Kiểm tra queue có cho phép một task liên tục bị vượt mặt không.

Sau khi phục hồi, cần xác minh công việc không bị xử lý trùng, tài nguyên được đóng đúng và trạng thái dữ liệu vẫn nhất quán.

## 16. Các mẫu thiết kế phối hợp an toàn

### Lấy lock theo thứ tự cố định

Quy định thứ tự lock thống nhất trong toàn bộ codebase và thư viện liên quan. Khi cần nhiều lock, lấy theo thứ tự tăng dần; nhả theo thứ tự ngược hoặc theo hợp đồng lock.

### Giữ lock trong phạm vi nhỏ

Không giữ lock qua I/O, RPC, callback hoặc chờ task khác nếu có thể. Tách phần chuẩn bị dữ liệu ra ngoài lock; chỉ bảo vệ đoạn đọc/ghi cần thiết.

### Dùng queue và ownership rõ ràng

Thay vì chia sẻ mutable state, chuyển message hoặc ownership qua queue. Đặt giới hạn queue và quy tắc xử lý khi queue đầy.

### Dùng timeout có cleanup

Mọi thao tác chờ có thể bị treo nên có deadline phù hợp. Khi timeout, giải phóng tài nguyên, rollback hoặc đánh dấu trạng thái để bên khác không tiếp tục chờ một kết quả không còn được tạo ra.

### Giới hạn retry và thêm jitter

Retry phải có ngân sách, deadline và backoff. Nếu tất cả bên cùng retry, thêm jitter hoặc cơ chế phân quyền để tránh livelock.

### Bảo đảm fairness theo nhu cầu

Nếu hệ thống yêu cầu bounded waiting, chọn queue/scheduler/lock có chính sách tương ứng hoặc tự xây dựng cơ chế công bằng có thể đo lường.

## 17. Ví dụ tổng hợp

### Ví dụ A — Deadlock do lấy lock ngược thứ tự

Hai thread cập nhật hai cấu trúc A và B. Thread 1 lấy A rồi B; Thread 2 lấy B rồi A. Khi chạy đồng thời, mỗi thread có thể giữ một lock và chờ lock còn lại.

**Cách sửa:** định nghĩa thứ tự A trước B cho mọi đường code, hoặc gom thao tác vào một owner thread/transaction có thứ tự rõ.

### Ví dụ B — Livelock do retry cùng nhịp

Hai client tranh một tài nguyên độc quyền. Khi nhận lỗi conflict, cả hai chờ đúng 100 ms rồi retry. Nếu đồng bộ thời điểm, chúng có thể liên tục gặp nhau và cùng thất bại.

**Cách sửa:** exponential backoff có jitter, giới hạn retry, dùng idempotency key và có thể thêm hàng đợi/coordinator.

### Ví dụ C — Starvation trong read-write lock

Một luồng writer cần lock để cập nhật cấu trúc. Hệ thống liên tục có reader mới; lock cho phép reader mới vào trước writer đang chờ. Writer có thể bị trì hoãn rất lâu.

**Cách sửa:** dùng chính sách writer preference hoặc FIFO nếu phù hợp; kiểm tra tác động lên reader latency và fairness tổng thể.

### Ví dụ D — Starvation do ưu tiên scheduler

Một task ưu tiên thấp luôn runnable nhưng CPU liên tục được cấp cho task ưu tiên cao mới đến. Task thấp không bị block và không có vòng chờ, nhưng không nhận được CPU đủ để hoàn tất.

**Cách sửa:** dùng aging, quota, round-robin hoặc giới hạn lượng công việc ưu tiên cao.

## 18. Bài tập tự kiểm tra

**Câu 1.** Bốn điều kiện Coffman của deadlock là gì?

**Gợi ý trả lời:** Mutual exclusion, hold and wait, no preemption và circular wait.

**Câu 2.** Hai thread giữ hai lock rồi chờ lock của nhau là hiện tượng gì?

**Gợi ý trả lời:** Deadlock nếu vòng chờ không có cơ chế timeout, thu hồi hoặc phục hồi phá vỡ nó.

**Câu 3.** Vì sao quy định thứ tự lấy lock có thể phòng tránh deadlock?

**Gợi ý trả lời:** Nếu mọi công việc chỉ lấy tài nguyên theo một thứ tự toàn cục, không thể hình thành chuỗi chờ quay ngược về tài nguyên ban đầu theo thứ tự đó.

**Câu 4.** Hai worker liên tục nhường nhau rồi thử lại nhưng không ai hoàn tất là hiện tượng gì?

**Gợi ý trả lời:** Livelock; các worker vẫn hoạt động nhưng hành động của chúng ngăn cản tiến triển hữu ích.

**Câu 5.** Nếu một task liên tục bị các task khác vượt lên trong khi hệ thống vẫn xử lý công việc, đó có thể là gì?

**Gợi ý trả lời:** Starvation; cần xem fairness, priority, queue policy và quota.

**Câu 6.** Timeout có tự động bảo đảm deadlock được giải quyết không?

**Gợi ý trả lời:** Không. Phải có cleanup/cancellation/rollback an toàn và giải phóng tài nguyên; nếu chỉ bỏ chờ mà tài nguyên vẫn bị giữ, vòng chờ có thể còn tồn tại.

**Câu 7.** Vì sao retry với một khoảng chờ cố định có thể tạo livelock?

**Gợi ý trả lời:** Các bên có thể retry đồng bộ, tiếp tục va chạm cùng thời điểm. Backoff có jitter giúp phá nhịp đồng bộ.

**Câu 8.** Priority inversion khác starvation như thế nào?

**Gợi ý trả lời:** Priority inversion là tình huống task ưu tiên cao bị chặn bởi tài nguyên do task ưu tiên thấp giữ; starvation là một task không được cấp tài nguyên đủ lâu do cạnh tranh hoặc chính sách. Priority inversion có thể dẫn tới chờ kéo dài nhưng hai khái niệm không đồng nhất.

**Câu 9.** Một chu trình trong resource allocation graph có luôn chứng minh deadlock khi tài nguyên có nhiều instance không?

**Gợi ý trả lời:** Không. Với nhiều instance, chu trình có thể chỉ biểu thị khả năng deadlock; cần xét số instance, tài nguyên đã cấp và yêu cầu còn lại.

## 19. Ghi nhớ

**Deadlock** là vòng chờ khiến một nhóm công việc không thể tự tiến triển; **livelock** là các công việc vẫn hoạt động nhưng liên tục cản trở nhau; **starvation** là một công việc bị bỏ đói trong khi công việc khác vẫn tiến triển. Ba hiện tượng cần cách chẩn đoán và xử lý khác nhau.

Để phối hợp an toàn, hãy kiểm soát thứ tự lấy tài nguyên, rút ngắn thời gian giữ lock, tránh chờ I/O hoặc callback khi đang giữ tài nguyên, dùng timeout đi kèm cleanup, giới hạn retry và chọn chính sách fairness phù hợp. Khi có sự cố, hãy dựng quan hệ chờ, đo tiến triển thực tế và xác minh trạng thái tài nguyên trước khi rollback hoặc retry.
