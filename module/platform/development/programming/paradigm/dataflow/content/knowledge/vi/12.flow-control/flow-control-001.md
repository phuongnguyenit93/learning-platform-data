# Tốc độ nguồn, tốc độ xử lý và nút thắt cổ chai

> **Ý chính:** Một pipeline chỉ có thể xử lý ổn định lượng dữ liệu mà các bước bên trong đủ sức phục vụ. Nếu nguồn phát nhanh hơn một công đoạn trong thời gian kéo dài, dữ liệu sẽ tích lũy thành backlog ở phía trước công đoạn đó. Buffer chỉ hấp thụ chênh lệch tạm thời; muốn xử lý quá tải lâu dài, cần tăng năng lực tại nút thắt, điều tiết nguồn, giới hạn đầu vào hoặc xác định chính sách từ chối/loại bỏ dữ liệu.

Bài học thuộc chương **Điều tiết luồng** của module **DATAFLOW_PROGRAMMING**. Nội dung liên hệ tốc độ nguồn, tốc độ xử lý và nút thắt cổ chai với thiết kế pipeline, lập lịch, backpressure, xử lý phân tán và hiện thực bằng Java CompletableFuture hoặc Reactive Streams. Trọng tâm là biết đo đúng tốc độ, tìm công đoạn giới hạn throughput và chọn cách điều tiết phù hợp với yêu cầu dữ liệu.

## 1. Tình huống: nguồn nhanh hơn một bước trong pipeline

Giả sử hệ thống tiếp nhận sự kiện đơn hàng và thực hiện ba bước tuần tự:

~~~mermaid
flowchart LR
    S["Nguồn: 1.500 event/s"] --> V["Validate: 2.000/s"]
    V --> P["Price: 900/s"]
    P --> W["Write: 1.400/s"]
    W --> O["Kết quả"]
~~~

Nguồn gửi trung bình 1.500 sự kiện/giây. Bước validate có thể xử lý 2.000/giây, bước tính giá chỉ xử lý 900/giây, bước ghi kết quả xử lý 1.400/giây.

Dù hai bước đầu/cuối có năng lực cao hơn, pipeline tuần tự không thể duy trì throughput 1.500/giây vì bước tính giá chỉ phục vụ được 900/giây. Nếu nguồn tiếp tục gửi 1.500/giây, queue trước bước tính giá tăng trung bình khoảng 600 sự kiện/giây.

~~~text
Nguồn       → Validate       → Price          → Write
1.500/s        2.000/s          900/s            1.400/s
                                  ▲
                                  │
                           Nút thắt cổ chai
~~~

Khi queue tăng, hệ thống có thể vẫn trả lời nhanh trong vài giây đầu vì buffer còn chỗ. Sau đó latency tăng, bộ nhớ tăng và cuối cùng queue có thể đầy. Nếu không có chính sách quá tải, một vấn đề tốc độ sẽ trở thành lỗi toàn hệ thống.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt arrival rate, service rate, throughput, latency, utilization và backlog.
2. Tính tốc độ tăng queue khi nguồn và consumer có tốc độ khác nhau.
3. Xác định nút thắt cổ chai trong pipeline nhiều bước.
4. Dùng định luật Little để liên hệ throughput, thời gian lưu và số phần tử đang xử lý.
5. Chọn cách tăng năng lực, giới hạn concurrency, batch, buffer hoặc backpressure.
6. Thiết kế hành vi khi nguồn không thể giảm tốc và queue đạt giới hạn.

## 2. Các đại lượng cần đo

Đừng chỉ hỏi “hệ thống xử lý được bao nhiêu request?”. Mỗi đại lượng mô tả một khía cạnh khác nhau:

| Đại lượng | Ký hiệu | Ý nghĩa | Đơn vị thường gặp |
| --- | --- | --- | --- |
| **Arrival rate** | \(\lambda\) | Số phần tử đến trong một đơn vị thời gian | event/s, request/s |
| **Service rate** | \(\mu\) | Năng lực phục vụ của một công đoạn | event/s |
| **Throughput** | \(X\) | Số phần tử thực sự hoàn tất trong một đơn vị thời gian | event/s |
| **Latency** | \(W\) | Thời gian một phần tử đi qua hệ thống hoặc một công đoạn | ms, s |
| **Backlog / queue depth** | \(Q\) | Số phần tử đang chờ được xử lý | event |
| **Work in progress (WIP)** | \(L\) | Tổng phần tử đang chờ và đang được xử lý | event |
| **Utilization** | \(\rho\) | Tỷ lệ năng lực phục vụ đang được sử dụng | % |

Trong một hệ thống ổn định, không mất dữ liệu và không có thay đổi tồn kho kéo dài, throughput dài hạn xấp xỉ arrival rate. Nếu nguồn đưa vào nhiều hơn năng lực xử lý, throughput không thể tăng mãi theo nguồn; phần chênh lệch trở thành backlog hoặc bị từ chối/drop.

### 2.1. Arrival rate và service rate

- **Arrival rate** mô tả tốc độ dữ liệu đến. Nó có thể thay đổi theo giờ, theo tenant hoặc theo loại sự kiện.
- **Service rate** mô tả khả năng xử lý của một bước khi có đủ công việc và tài nguyên.
- **Throughput** là kết quả thực tế đã hoàn thành. Khi hệ thống thiếu đầu vào, throughput có thể thấp hơn service capacity; khi quá tải, throughput bị giới hạn trong khi queue tăng.

Ví dụ một worker mất trung bình 5 ms để xử lý một event. Nếu xử lý tuần tự và bỏ qua overhead, năng lực lý thuyết gần:

\[
\mu = \frac{1}{0.005} = 200\ \text{event/s}.
\]

Con số này là ước lượng từ thời gian phục vụ. I/O, garbage collection, lock, network và phân phối thời gian xử lý có thể làm năng lực thực tế thấp hơn.

### 2.2. Utilization không phải throughput

Với mô hình một server đơn giản, utilization có thể ước lượng:

\[
\rho = \frac{\lambda}{\mu}.
\]

Nếu \(\lambda=160\) event/s và \(\mu=200\) event/s thì \(\rho=0.8\), tức khoảng 80% năng lực đang được sử dụng theo mô hình giả định.

Khi utilization tiến gần 100%, một burst nhỏ hoặc thời gian xử lý biến động có thể khiến queue tăng nhanh. Utilization cao không tự động có nghĩa hệ thống đang lỗi, nhưng cần quan sát queue depth và latency cùng lúc.

## 3. Queue tăng như thế nào khi tốc độ không cân bằng?

Gọi:

- \(A(t,\Delta)\): số phần tử đến trong khoảng thời gian \(\Delta\).
- \(C(t,\Delta)\): số phần tử được xử lý trong cùng khoảng.
- \(Q(t)\): số phần tử đang chờ tại thời điểm \(t\).

Với queue không giới hạn và không drop, backlog được mô tả gần đúng:

\[
Q(t+\Delta) = \max(0,\ Q(t)+A(t,\Delta)-C(t,\Delta)).
\]

Nếu tốc độ ổn định, nguồn phát \(\lambda\) phần tử/giây và consumer phục vụ \(\mu\) phần tử/giây:

- Khi \(\lambda < \mu\), queue có cơ hội giảm sau burst và hệ thống có thể ổn định.
- Khi \(\lambda = \mu\), không có dư địa phục hồi nếu có burst hoặc biến động.
- Khi \(\lambda > \mu\) kéo dài, backlog tăng trung bình gần \(\lambda-\mu\) phần tử/giây.

Ví dụ nguồn phát 1.500 event/s, consumer xử lý 900 event/s:

\[
r_{\text{growth}} = 1500 - 900 = 600\ \text{event/s}.
\]

Sau 10 giây, queue tăng khoảng 6.000 event nếu không có thay đổi khác và ban đầu queue rỗng.

**Điều kiện ổn định phải xét theo thời gian dài và workload thực tế.** Một hệ thống có thể xử lý trung bình nhanh hơn nguồn nhưng vẫn tràn buffer trong burst ngắn.

### 3.1. Khi consumer phục hồi

Nếu nguồn phát 1.000 event/s, consumer sau khi phục hồi có thể xử lý 1.400 event/s, phần năng lực dư để xóa backlog là:

\[
1400 - 1000 = 400\ \text{event/s}.
\]

Nếu queue đang có 8.000 event, thời gian lý tưởng để xóa backlog là:

\[
t = \frac{8000}{400} = 20\ \text{giây}.
\]

Đây là ước lượng trong điều kiện tốc độ giữ ổn định, không có burst mới và không có giới hạn khác. Nếu consumer chỉ vừa đủ xử lý bằng arrival rate, backlog đã tích lũy sẽ không tự biến mất.

## 4. Nút thắt cổ chai trong pipeline nhiều bước

Với các bước nối tiếp, năng lực của pipeline thường bị giới hạn bởi công đoạn có service capacity thấp nhất:

\[
\mu_{\text{pipeline}} \leq \min(\mu_1,\mu_2,\ldots,\mu_n).
\]

Ví dụ:

| Công đoạn | Năng lực phục vụ |
| --- | ---: |
| Validate | 2.000 event/s |
| Enrich | 1.600 event/s |
| Price | 900 event/s |
| Persist | 1.400 event/s |

Nút thắt hiện tại là Price, nên throughput tối đa lý tưởng của pipeline không vượt 900 event/s nếu mọi event đều phải qua cả bốn bước.

Nếu tối ưu Validate từ 2.000 lên 3.000 event/s, throughput tổng thể vẫn bị giới hạn bởi Price. Nếu tăng Price lên 1.800 event/s, Persist ở 1.400 event/s có thể trở thành nút thắt mới.

**Nút thắt có thể dịch chuyển** sau mỗi lần tối ưu. Vì vậy, phải đo lại toàn pipeline sau khi thay đổi một công đoạn.

### 4.1. Queue thường xuất hiện trước nút thắt

~~~mermaid
flowchart LR
    A["Stage A<br/>2.000/s"] --> Q["Queue tăng"]
    Q --> B["Stage B<br/>900/s"]
    B --> C["Stage C<br/>1.400/s"]
~~~

Queue trước Stage B tăng vì A đưa dữ liệu nhanh hơn B tiêu thụ. Queue ở các vị trí khác có thể thấp hơn hoặc thậm chí rỗng.

Trong hệ thống phức tạp, vị trí queue tăng là dấu hiệu hữu ích nhưng chưa đủ để kết luận nguyên nhân. Có thể B chậm vì CPU, I/O, lock, connection pool, downstream hoặc do một số loại dữ liệu có chi phí cao hơn.

## 5. Nhiều nguồn cùng đi vào một công đoạn

Nếu nhiều nguồn cùng gửi tới một consumer, tổng arrival rate là tổng tốc độ của các nguồn:

\[
\lambda_{\text{total}} = \sum_{i=1}^{n}\lambda_i.
\]

Ví dụ ba tenant gửi lần lượt 300, 250 và 400 event/s:

\[
\lambda_{\text{total}} = 300+250+400=950\ \text{event/s}.
\]

Nếu consumer phục vụ 800 event/s, backlog tăng trung bình 150 event/s khi các tốc độ giữ ổn định.

Tổng rate không phải lúc nào cũng phân bố đều. Một tenant hoặc một khóa nóng có thể chiếm phần lớn năng lực, khiến các tenant khác chờ lâu dù tổng throughput có vẻ đủ.

Các biện pháp thường dùng:

- Quota hoặc rate limit riêng theo tenant.
- Partition theo khóa để phân phối tải.
- Fair scheduling giữa các nguồn.
- Giới hạn số tác vụ đồng thời của một tenant.
- Theo dõi queue depth và latency theo từng nguồn/partition.

Nếu cần bảo đảm công bằng, một queue toàn cục với worker lấy phần tử theo FIFO có thể chưa đủ khi một nguồn tạo burst lớn. Có thể cần queue riêng, weighted fair queue hoặc admission control.

## 6. Định luật Little: throughput, latency và số phần tử đang xử lý

Định luật Little liên hệ ba đại lượng trong một hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số phần tử trung bình đang ở trong hệ thống (chờ + xử lý).
- \(\lambda\): throughput/arrival rate dài hạn của hệ thống ổn định.
- \(W\): thời gian trung bình một phần tử lưu trong hệ thống.

Ví dụ pipeline hoàn tất 400 event/s và mỗi event lưu trong hệ thống trung bình 250 ms:

\[
L = 400 \times 0.25 = 100\ \text{event}.
\]

Trung bình có khoảng 100 event đang chờ hoặc được xử lý.

Nếu muốn giữ throughput 400/s nhưng latency tăng lên 1 giây, WIP trung bình sẽ tăng lên khoảng 400 event. Đây là lý do tăng queue hoặc tăng thời gian chờ có thể làm số phần tử đang giữ trong bộ nhớ tăng mạnh.

**Điều kiện áp dụng:** hệ thống cần ở trạng thái ổn định trong khoảng đo, các đại lượng được đo nhất quán và không có tồn kho tăng/giảm vô hạn. Không dùng công thức này để tuyên bố một queue đang tăng vô hạn đã ổn định.

## 7. Cách xác định nút thắt trong thực tế

Không nên chỉ nhìn CPU hoặc tổng throughput. Hãy quan sát đồng thời:

| Dấu hiệu | Nguyên nhân có thể | Cần kiểm tra |
| --- | --- | --- |
| Queue trước một stage tăng liên tục | Stage đó phục vụ chậm hơn dữ liệu đến | Service time, CPU, I/O, lock, downstream |
| Worker bận cao, queue tăng | Thiếu năng lực xử lý tại stage | Tối ưu thuật toán hoặc tăng worker có kiểm soát |
| CPU thấp nhưng latency cao | Chờ network, database, lock hoặc connection | Trace từng lần gọi, pool saturation |
| Throughput thấp dù queue có dữ liệu | Worker không được cấp lịch hoặc bị chặn | Scheduler, thread pool, deadlock, blocking call |
| Queue dao động theo burst | Nguồn phát không đều hoặc consumer có thời gian nghỉ | Burst envelope, batch, buffer, demand |
| Một partition nóng, partition khác rảnh | Phân phối khóa lệch | Key skew, partition strategy, hot-key handling |
| Retry tăng cùng queue depth | Lỗi downstream làm khuếch đại tải | Retry policy, exponential backoff, circuit breaker |

Một quy trình đo hợp lý:

1. Ghi arrival rate ở đầu vào.
2. Ghi service rate và thời gian xử lý tại từng stage.
3. Theo dõi queue depth, high-water mark và thời gian chờ.
4. Đo CPU, memory, I/O, connection pool và số worker đang hoạt động.
5. Dùng trace để xác định thời gian nằm ở stage nào.
6. Thử tải tăng dần và burst có kiểm soát.
7. Tối ưu stage nghi là bottleneck rồi đo lại toàn hệ thống.

## 8. Các cách xử lý nút thắt

Không có một cách tối ưu phù hợp cho mọi pipeline. Chọn theo nguyên nhân đã đo được.

| Biện pháp | Khi phù hợp | Đánh đổi |
| --- | --- | --- |
| Tối ưu thuật toán | CPU hoặc số thao tác mỗi event quá cao | Tốn công thay đổi, cần bảo toàn kết quả |
| Tăng concurrency | Các tác vụ độc lập, chủ yếu chờ I/O | Tăng memory, connection và contention |
| Scale out | Công việc chia được theo partition/key | Network, coordination và chi phí hạ tầng |
| Batch | Có thể gom nhiều phần tử vào một lần I/O | Tăng latency chờ đủ batch |
| Cache | Có dữ liệu lặp và quy tắc invalidation rõ | Memory, stale data, cache miss |
| Giảm dữ liệu sớm | Có thể lọc theo yêu cầu nghiệp vụ | Phải bảo đảm không bỏ dữ liệu cần thiết |
| Rate limit/admission control | Cần bảo vệ downstream | Nguồn bị trì hoãn hoặc từ chối |
| Backpressure | Nguồn có thể hợp tác giảm tốc | Có thể truyền latency ngược upstream |
| Durable queue | Cần giữ dữ liệu khi consumer gián đoạn | I/O, retention và vận hành phức tạp |

### 8.1. Tăng concurrency không phải lúc nào cũng tăng năng lực

Nếu stage bị giới hạn bởi I/O và có nhiều request độc lập, tăng số tác vụ đồng thời có thể tăng throughput. Nhưng nếu stage đã bão hòa CPU hoặc database, thêm worker có thể làm contention nặng hơn và latency tăng.

Ví dụ một dịch vụ có 10 connection database và mỗi tác vụ cần một connection. Tăng concurrency từ 10 lên 100 không làm database có 100 connection; phần còn lại chỉ chờ connection pool và chiếm bộ nhớ.

### 8.2. Tối ưu nút thắt trước

Nếu năng lực các stage lần lượt là 2.000, 900 và 1.400 event/s, tối ưu stage đầu lên 3.000 event/s không tăng throughput. Ưu tiên đo và cải thiện stage 900/s trước.

Sau khi stage đó tăng lên 1.600/s, stage cuối 1.400/s trở thành giới hạn. Khi ấy quyết định tiếp theo mới tập trung vào stage cuối.

## 9. Buffer: hấp thụ burst, không sửa được quá tải kéo dài

Buffer có ích khi tốc độ nguồn và tốc độ xử lý lệch nhau **trong thời gian ngắn**.

Giả sử queue rỗng, capacity là 10.000 event, nguồn phát 1.500/s và consumer xử lý 1.000/s. Backlog tăng 500/s. Thời gian lý tưởng để queue đầy:

\[
t_{\text{full}} = \frac{10000}{1500-1000}=20\ \text{giây}.
\]

Nếu nguồn giảm xuống 700/s sau 5 giây, consumer có thể xóa backlog còn lại. Nhưng nếu chênh lệch dương kéo dài vô hạn, queue hữu hạn cuối cùng sẽ đầy.

Khi queue đầy, phải chọn rõ một chính sách:

- Chặn upstream nếu nguồn có thể chờ.
- Từ chối yêu cầu mới.
- Drop phần tử mới hoặc cũ theo ngữ nghĩa nghiệp vụ.
- Ghi dữ liệu vào durable queue hoặc storage ngoài.
- Tăng năng lực consumer.
- Mở circuit breaker hoặc báo quá tải.

Không nên dùng buffer vô hạn để che một nút thắt. Điều đó chỉ chuyển lỗi từ queue sang bộ nhớ và làm thời gian phát hiện vấn đề dài hơn.

## 10. Backpressure: điều tiết theo khả năng tiêu thụ

Backpressure cho phép downstream thể hiện khả năng nhận thêm dữ liệu để upstream không gửi vượt quá nhu cầu đã cấp.

Trong Reactive Streams, `Subscription.request(n)` yêu cầu publisher gửi thêm tối đa n phần tử theo demand. Đây là số lượng phần tử, **không phải** giới hạn n phần tử mỗi giây.

~~~mermaid
flowchart RL
    S["Source"] --> P["Pipeline"]
    P --> C["Consumer"]
    C -. "request(n) / demand" .-> P
    P -. "điều tiết" .-> S
~~~

Khi nguồn hỗ trợ pull hoặc có thể tạm dừng, backpressure có thể lan ngược để giảm tốc độ. Nhưng với thiết bị hoặc hệ thống push-only, adapter không thể buộc nguồn dừng. Khi đó vẫn cần buffer hữu hạn, durable queue, sampling, drop hoặc reject policy.

### 10.1. Backpressure và rate limiting khác nhau

- **Backpressure:** điều phối số phần tử được phép truyền theo demand hiện tại của downstream.
- **Rate limiting:** giới hạn tốc độ theo thời gian, ví dụ tối đa 500 request/giây.
- **Buffering:** giữ phần tử đã đến nhưng chưa được xử lý.
- **Load shedding:** bỏ hoặc từ chối một phần tải khi vượt khả năng.

Một hệ thống có thể dùng cả bốn: rate limit ở biên, backpressure trong pipeline, buffer nhỏ để hấp thụ burst và load shedding khi nguồn vượt hợp đồng.

## 11. Giới hạn concurrency và thời gian phục vụ

Nếu một stage xử lý mỗi tác vụ mất trung bình \(S\) giây và có \(c\) worker độc lập, năng lực lý thuyết đơn giản có thể ước lượng:

\[
\mu \approx \frac{c}{S}.
\]

Ví dụ 8 worker, mỗi worker mất 40 ms cho một tác vụ:

\[
\mu \approx \frac{8}{0.04}=200\ \text{task/s}.
\]

Đây là mô hình gần đúng, giả định worker độc lập và không tranh chấp tài nguyên chung. Nếu các worker cùng dùng một database giới hạn 100 query/s, năng lực thực tế vẫn bị giới hạn bởi database.

Giới hạn concurrency bảo vệ:

- Bộ nhớ của các task đang chạy.
- Số connection đến dịch vụ ngoài.
- Thread pool và scheduler.
- CPU và I/O.
- Số request đang chờ kết quả.

Không mở một future hoặc task cho mọi phần tử đầu vào nếu nguồn có thể phát không giới hạn. Hãy dùng bounded executor, semaphore, concurrency limit hoặc demand-aware publisher.

## 12. Batching và partitioning

### 12.1. Batching

Batching gom nhiều phần tử thành một lần xử lý:

~~~text
Không batch:
event 1 → write
event 2 → write
event 3 → write

Batch size = 3:
[event 1, event 2, event 3] → một lần write
~~~

Batching giảm overhead cho database, network hoặc serialization khi mỗi lần gọi có chi phí cố định. Nhưng batch lớn làm tăng thời gian chờ để gom đủ dữ liệu, memory và latency. Có thể flush theo một trong hai điều kiện: đủ số phần tử hoặc hết thời gian chờ.

### 12.2. Partitioning

Partitioning chia dữ liệu theo khóa để nhiều worker xử lý song song:

~~~mermaid
flowchart LR
    I["Input stream"] --> P["Partition by orderId"]
    P --> A["Worker 1"]
    P --> B["Worker 2"]
    P --> C["Worker 3"]
    A --> O["Output"]
    B --> O
    C --> O
~~~

Partitioning có thể tăng throughput khi các partition độc lập. Nhưng nếu một khóa tạo phần lớn tải, worker chứa khóa nóng vẫn là bottleneck. Cần đo phân phối tải, xử lý hot key và giữ thứ tự theo khóa nếu nghiệp vụ yêu cầu.

## 13. Java: giới hạn công việc đang chờ bằng executor hữu hạn

**CompletableFuture** giúp biểu diễn các bước bất đồng bộ và quan hệ phụ thuộc. Nhưng tạo future cho mọi phần tử rồi đưa vào executor không giới hạn có thể làm tăng bộ nhớ và queue.

Ví dụ Java 17 dưới đây dùng thread pool có queue hữu hạn và chính sách **CallerRunsPolicy** để tạo áp lực ngược lên thread gửi task khi pool và queue đã đầy:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class BoundedWorkQueue {
    public static void main(String[] args) {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            4,                      // core threads
            4,                      // max threads
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(200),
            new ThreadPoolExecutor.CallerRunsPolicy()
        );

        try {
            for (int i = 0; i < 1_000; i++) {
                final int id = i;

                CompletableFuture
                    .supplyAsync(() -> process(id), executor)
                    .thenAccept(result -> System.out.println(result));
            }
        } finally {
            executor.shutdown();
        }
    }

    static String process(int id) {
        // Thay bằng công việc thực tế.
        return "done-" + id;
    }
}
~~~

Trong ví dụ, tối đa 4 task chạy đồng thời và queue chờ có capacity 200. Khi queue đầy, **CallerRunsPolicy** khiến thread gọi execute chạy task, làm tốc độ submit chậm lại. Đây là một dạng feedback đơn giản; cần cân nhắc nếu thread submit là event loop hoặc thread nhạy cảm với latency.

**shutdown()** không chờ mọi future hoàn tất. Ứng dụng thực tế cần giữ các future quan trọng và chờ hoàn thành bằng **allOf**, **join** hoặc cơ chế lifecycle phù hợp trước khi kết thúc process. Ví dụ tập trung vào bounded queue, không phải mẫu quản lý vòng đời đầy đủ.

## 14. Reactive Streams: điều chỉnh số inner task và prefetch

Với Project Reactor, **flatMap** có overload cho phép giới hạn concurrency và prefetch:

~~~java
import reactor.core.publisher.Flux;

Flux<Result> results = source.flatMap(
    item -> processAsync(item),
    16,  // tối đa 16 inner Publisher hoạt động đồng thời
    8    // prefetch mỗi inner theo hợp đồng Reactor
);
~~~

**source**, **Result** và **processAsync** do ứng dụng định nghĩa. Giới hạn này giúp tránh mở vô hạn inner Publisher. Tuy nhiên:

- Concurrency không trực tiếp đặt giới hạn request/giây.
- Prefetch là số phần tử lấy trước theo demand, không phải dung lượng toàn bộ pipeline.
- Nếu **processAsync** tự tạo danh sách rất lớn, giới hạn concurrency không ngăn được expansion đó.
- Nếu nguồn ngoài push-only, adapter vẫn cần chính sách overflow.
- Nếu công việc bị giới hạn bởi một dịch vụ chung, tăng concurrency quá mức có thể làm dịch vụ đó chậm hơn.

Có thể dùng **limitRate** để chia demand thành các đợt nhỏ hơn trong Reactor; nó điều chỉnh cách request theo batch, không phải bộ giới hạn tốc độ cố định theo giây. Nếu cần quota 500 request/s, phải dùng cơ chế rate limiter theo thời gian riêng.

## 15. Rate limiting và admission control

Rate limiting bảo vệ dịch vụ khỏi nguồn gửi quá nhanh. Một thuật toán phổ biến là **token bucket**:

- Bucket có dung lượng tối đa B token.
- Token được bổ sung theo tốc độ r token/giây.
- Mỗi request tiêu thụ một hoặc nhiều token.
- Nếu không đủ token, request phải chờ hoặc bị từ chối theo chính sách.

~~~mermaid
flowchart LR
    R["Incoming request"] --> C{"Có token?"}
    T["Refill r token/s"] --> B["Token bucket"]
    B --> C
    C -->|"Có"| A["Accept"]
    C -->|"Không"| D["Wait / Reject"]
~~~

Token bucket cho phép burst ngắn tối đa theo dung lượng bucket nhưng giới hạn tốc độ dài hạn. Đây là công cụ ở biên hệ thống; nó không tự giải quyết bottleneck bên trong nếu một request có chi phí xử lý rất khác request khác.

**Admission control** có thể cân nhắc thêm queue depth, số worker đang chạy, quota tenant và tình trạng downstream để quyết định nhận, trì hoãn hoặc từ chối công việc mới.

## 16. Bài thực hành: tìm nút thắt và chọn cách điều tiết

Một pipeline xử lý sự kiện có thông số:

| Thành phần | Tốc độ |
| --- | ---: |
| Nguồn | 1.200 event/s |
| Validate | 1.800 event/s |
| Enrich | 700 event/s |
| Persist | 1.000 event/s |

Queue trước mỗi stage ban đầu rỗng. Giả sử tốc độ ổn định, mọi event đều đi qua cả ba stage và chưa có drop.

**Yêu cầu:**

1. Xác định bottleneck và throughput tối đa lý tưởng của pipeline.
2. Tính tốc độ tăng queue trước Enrich.
3. Nếu buffer trước Enrich có capacity 14.000 event, khoảng bao lâu buffer đầy nếu tốc độ không đổi?
4. Nếu tăng Enrich lên 1.300 event/s, bottleneck mới là stage nào?
5. Nêu hai biện pháp để hấp thụ burst và hai biện pháp để xử lý quá tải kéo dài.
6. Vì sao chỉ tăng buffer không giải quyết được vấn đề khi nguồn tiếp tục nhanh hơn bottleneck?

<details>
<summary>Gợi ý lời giải</summary>

Bottleneck ban đầu là Enrich với 700 event/s, do đó throughput tối đa lý tưởng không vượt 700 event/s. Nguồn đưa 1.200/s, nên queue trước Enrich tăng:

\[
1200 - 700 = 500\ \text{event/s}.
\]

Thời gian đầy buffer:

\[
t = \frac{14000}{500}=28\ \text{giây}.
\]

Sau khi Enrich tăng lên 1.300/s, Persist với 1.000/s trở thành bottleneck mới. Các biện pháp hấp thụ burst gồm buffer hữu hạn và batching. Các biện pháp xử lý kéo dài gồm tăng năng lực bottleneck, backpressure/rate limit nếu nguồn hợp tác, scale out hoặc admission control. Tăng buffer chỉ trì hoãn thời điểm đầy khi arrival rate vẫn lớn hơn service rate.

</details>

### Câu hỏi tự kiểm tra

1. **Arrival rate lớn hơn service rate kéo dài thì điều gì xảy ra?** Backlog tăng hoặc hệ thống phải từ chối/drop/điều tiết dữ liệu.
2. **Throughput pipeline nối tiếp thường bị giới hạn bởi đâu?** Công đoạn có service capacity thấp nhất, theo các giả định của pipeline.
3. **Buffer có tăng năng lực xử lý không?** Không; buffer hấp thụ chênh lệch tạm thời.
4. **Backpressure khác rate limiting thế nào?** Backpressure điều phối theo demand của consumer; rate limiting đặt giới hạn tốc độ theo thời gian.
5. **Định luật Little liên hệ những đại lượng nào?** WIP trung bình, throughput và thời gian lưu trung bình.
6. **Tăng concurrency luôn tăng throughput không?** Không; tài nguyên dùng chung có thể trở thành bottleneck.
7. **limitRate có phải giới hạn request/giây không?** Không; nó điều chỉnh cách phát demand theo batch.

## 17. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Arrival rate** | Tốc độ phần tử đến hệ thống |
| **Service rate** | Năng lực xử lý của một công đoạn |
| **Throughput** | Tốc độ phần tử hoàn tất thực tế |
| **Latency** | Thời gian phần tử lưu trong một công đoạn hoặc toàn hệ thống |
| **Backlog** | Phần tử đã đến nhưng chưa được xử lý |
| **Bottleneck** | Công đoạn giới hạn throughput của pipeline |
| **Utilization** | Tỷ lệ năng lực phục vụ đang được sử dụng |
| **Little's Law** | Quan hệ \(L=\lambda W\) trong hệ thống ổn định |
| **Backpressure** | Điều tiết lượng phần tử gửi theo demand |
| **Rate limiting** | Giới hạn tốc độ theo thời gian |
| **Admission control** | Quyết định nhận, trì hoãn hoặc từ chối tải |
| **High-water mark** | Mức queue depth cao nhất được quan sát |

## 18. Kết luận

Tốc độ nguồn, tốc độ xử lý và throughput là ba khái niệm liên quan nhưng không giống nhau. Khi arrival rate vượt service rate của một công đoạn, backlog tăng ở phía trước công đoạn đó; trong pipeline nối tiếp, bottleneck thường giới hạn throughput toàn tuyến và có thể dịch chuyển sau khi tối ưu.

Buffer giúp hấp thụ burst, còn backpressure và rate limiting giúp điều tiết lượng dữ liệu đi vào. Muốn xử lý quá tải kéo dài, cần cải thiện năng lực tại bottleneck, phân phối công việc hợp lý, giới hạn concurrency và xác định chính sách khi nguồn vượt khả năng. Đo queue, latency, throughput và tài nguyên cùng lúc giúp tìm đúng nguyên nhân và tránh tối ưu nhầm vị trí.
