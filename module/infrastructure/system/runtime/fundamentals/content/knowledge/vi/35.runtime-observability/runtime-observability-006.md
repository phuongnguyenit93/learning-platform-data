# Thông lượng, độ trễ và độ dài hàng đợi

## 1. Ba tín hiệu cho biết runtime đang xử lý công việc ra sao

Khi một chương trình hoặc dịch vụ nhận công việc, có ba câu hỏi vận hành quan trọng:

- **Thông lượng (throughput):** trong một đơn vị thời gian, hệ thống hoàn tất được bao nhiêu công việc?
- **Độ trễ (latency):** một công việc mất bao lâu từ lúc được nhận tới lúc hoàn tất?
- **Độ dài hàng đợi (queue length):** có bao nhiêu công việc đang chờ được xử lý tại một thời điểm?

Ba tín hiệu này bổ sung cho nhau. Throughput có thể vẫn cao trong khi latency của một nhóm request đã tăng. Latency của request vừa hoàn tất có thể còn thấp trong khi queue đang tích tụ nhanh. Queue có thể dài nhưng throughput vẫn ổn định nếu worker đang xử lý backlog; ngược lại, queue ngắn không có nghĩa hệ thống khỏe nếu request bị từ chối trước khi vào queue.

Bài học thuộc chương **Quan sát runtime** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Các khái niệm áp dụng cho server, worker, job processor, event loop, database client, pipeline, runtime engine và bất kỳ thành phần nào nhận rồi xử lý công việc.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Throughput** | Số đơn vị công việc hoàn tất trong một đơn vị thời gian |
| **Latency** | Thời gian một đơn vị công việc đi qua một phạm vi xử lý xác định |
| **Queue length / depth** | Số công việc đang chờ trong hàng đợi |
| **Queue wait time** | Thời gian công việc chờ trước khi được xử lý |
| **In-flight work** | Công việc đã được nhận nhưng chưa hoàn tất |
| **Arrival rate** | Tốc độ công việc đi vào hệ thống |
| **Service rate** | Tốc độ một worker/server có thể xử lý công việc |
| **Saturation** | Trạng thái tài nguyên hoặc năng lực xử lý gần đạt giới hạn |
| **Backpressure** | Cơ chế làm chậm hoặc giới hạn nguồn phát khi hệ thống không theo kịp |
| **Tail latency** | Phần đuôi của phân phối latency, thường được xem qua p95/p99/p99.9 |
| **SLO** | Mục tiêu mức dịch vụ được định lượng trong một khoảng thời gian |

## 2. Throughput: hệ thống hoàn tất được bao nhiêu công việc?

Throughput thường được đo bằng số operation hoàn tất trên một đơn vị thời gian:

\[
\text{Throughput} = \frac{\text{Completed work}}{\text{Elapsed time}}
\]

Ví dụ:

- API hoàn tất 2.000 request mỗi giây: `2,000 requests/s`.
- Worker xử lý 600 job mỗi phút: `600 jobs/min`.
- Pipeline ghi được 80 MB dữ liệu mỗi giây: `80 MB/s`.
- Consumer xử lý 12.000 message mỗi giây: `12,000 messages/s`.

Đơn vị phải phản ánh loại công việc. Request/s không thể so sánh trực tiếp với MB/s hoặc job/s nếu mỗi job có kích thước và chi phí khác nhau.

### 2.1. Completed throughput khác offered load

Cần phân biệt:

- **Offered load / arrival rate:** tốc độ client hoặc producer gửi công việc.
- **Admitted rate:** tốc độ hệ thống chấp nhận công việc vào xử lý.
- **Completion throughput:** tốc độ công việc thực sự hoàn tất.
- **Rejected/dropped rate:** tốc độ công việc bị từ chối hoặc loại bỏ.

Nếu producer gửi 10.000 request/s nhưng service chỉ hoàn tất 7.000 request/s và từ chối 3.000 request/s, không thể nói service có throughput 10.000 request/s. Completion throughput là 7.000 request/s; phần còn lại là rejected/dropped work.

### 2.2. Throughput thành công và throughput tổng

Một hệ thống có thể tính tất cả completion, gồm thành công và thất bại. Khi quan sát vận hành, nên tách:

- Successful completions.
- Failed completions.
- Cancelled operations.
- Rejected requests.
- Retried operations.

Nếu retry được tính như request mới, throughput có thể tăng trong khi số công việc nghiệp vụ hoàn thành không tăng. Cần phân biệt logical operation với từng attempt.

### 2.3. Throughput trung bình có thể che giấu biến động

Một phút có thể xử lý rất nhanh trong phần lớn thời gian nhưng ngừng tiến triển trong một khoảng ngắn. Trung bình theo phút có thể trông bình thường dù người dùng gặp latency cao hoặc timeout trong khoảng gián đoạn. Nên kết hợp throughput theo time window với latency distribution và queue metrics.

## 3. Latency: một công việc phải chờ bao lâu?

Latency là khoảng thời gian giữa hai mốc được định nghĩa rõ. Với một request, có thể đo:

- Từ lúc client gửi tới lúc nhận response.
- Từ lúc server nhận tới lúc response được gửi.
- Từ lúc công việc vào queue tới lúc worker bắt đầu.
- Từ lúc worker bắt đầu tới lúc xử lý xong.
- Từ lúc message được publish tới lúc consumer acknowledge.

Không có một latency duy nhất cho mọi phạm vi. Dashboard phải ghi rõ điểm bắt đầu, điểm kết thúc và đơn vị.

### 3.1. Phân rã latency

Một request có thể trải qua:

~~~text
Client
  |
  | network / gateway
  v
Ingress
  |
  | queue wait
  v
Worker starts
  |
  | application processing
  v
Dependency calls
  |
  | response / serialization
  v
Client receives result
~~~

Tổng latency có thể bao gồm network, queue wait, scheduling delay, xử lý CPU, I/O và dependency. Khi tổng latency tăng, cần xác định phần nào tăng thay vì chỉ tối ưu đoạn code đang nhìn thấy.

### 3.2. Queue wait time và service time

- **Queue wait time:** từ lúc công việc được xếp hàng tới lúc worker bắt đầu.
- **Service time:** thời gian worker thực sự xử lý công việc theo phạm vi đo.
- **End-to-end latency:** từ điểm nhận đầu tiên tới điểm hoàn tất cuối cùng.

Trong mô hình đơn giản:

\[
T_{\text{end-to-end}} \approx T_{\text{queue}} + T_{\text{service}}
\]

Thực tế còn có thể gồm network, admission, scheduling, retry và các giai đoạn khác. Nếu công việc chờ trước khi vào queue, phần chờ đó cũng cần được đo nếu muốn phản ánh trải nghiệm đầy đủ.

## 4. Độ dài hàng đợi và công việc đang chờ

Queue length là số phần tử đang chờ trong một hàng đợi tại thời điểm đo. Nó cho biết backlog tích tụ nhưng không tự nói được mỗi phần tử đã chờ bao lâu hoặc sẽ mất bao lâu mới được xử lý.

Nên phân biệt:

- **Queued:** đã được nhận và đang chờ worker.
- **In-flight:** đã được worker lấy ra nhưng chưa hoàn tất.
- **Completed:** đã xử lý xong.
- **Rejected/dropped:** không được nhận hoặc đã bị loại.
- **Dead-letter/poisoned:** được chuyển sang vùng xử lý lỗi theo policy.

Một dashboard chỉ hiển thị queue depth có thể bỏ sót hàng nghìn công việc đang in-flight hoặc bị kẹt trong dependency.

### 4.1. Queue depth bằng zero không luôn có nghĩa là không có backlog

Nếu worker lấy công việc ra khỏi queue rồi bị block trên I/O, queue depth có thể bằng zero trong khi in-flight work tăng và throughput giảm. Cần theo dõi cả active workers, in-flight count, oldest age và completion rate.

### 4.2. Queue length cần đi cùng queue age

Queue có 100 phần tử có thể bình thường nếu worker xử lý rất nhanh. Queue có 5 phần tử có thể đáng lo nếu phần tử đầu tiên đã chờ 10 phút. Hai metric hữu ích:

- **Queue depth:** số công việc đang chờ.
- **Oldest item age:** tuổi của công việc đang chờ lâu nhất.

Queue wait time histogram cho biết phân phối thời gian chờ của các công việc đã được xử lý; oldest age giúp phát hiện công việc vẫn còn mắc kẹt và chưa có completion để đưa vào histogram.

## 5. Quan hệ giữa arrival rate và service rate

Giả sử công việc đến với tốc độ \(\lambda\) và một worker xử lý trung bình \(\mu\) công việc mỗi giây.

- Nếu \(\lambda < \mu\), worker có năng lực xử lý cao hơn tốc độ đến trong mô hình ổn định đơn giản.
- Nếu \(\lambda \approx \mu\), hệ thống hoạt động gần saturation; biến động nhỏ có thể làm queue và latency tăng rõ.
- Nếu \(\lambda > \mu\) kéo dài, backlog tăng nếu không có admission control, scale-out hoặc load shedding.

Với nhiều worker tương đương, tổng service capacity lý thuyết có thể gần bằng tổng năng lực của các worker. Tuy nhiên, contention, lock, dependency chung và overhead điều phối làm capacity thực tế thấp hơn phép cộng đơn giản.

### 5.1. Queue tăng khi arrival vượt completion

Trong một khoảng thời gian, biến động queue có thể mô tả:

\[
Q_{t+1} = \max(0,\ Q_t + A_t - C_t)
\]

Trong đó:

- \(Q_t\): số công việc đang chờ ở đầu khoảng.
- \(A_t\): số công việc mới được nhận vào queue.
- \(C_t\): số công việc được lấy ra khỏi queue trong khoảng đó.

Đây là mô hình đếm đơn giản, chưa mô tả retry, cancellation, priority hoặc công việc bị chuyển sang queue khác. Nó giúp thấy rằng queue tăng khi số công việc được nhận lớn hơn số công việc được phục vụ.

### 5.2. Backlog có thể tồn tại dù arrival đã giảm

Nếu producer giảm tải, queue không nhất thiết biến mất ngay. Worker cần thời gian xử lý backlog hiện tại. Khi theo dõi recovery, quan sát tốc độ queue drain và tuổi của công việc cũ nhất, không chỉ arrival rate hiện tại.

## 6. Little’s Law: liên hệ giữa số việc, tốc độ và thời gian

Little’s Law mô tả quan hệ trong một hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số công việc trung bình đang ở trong hệ thống.
- \(\lambda\): throughput/arrival rate trung bình qua hệ thống ổn định.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu service hoàn tất trung bình 200 request/s và mỗi request ở trong phạm vi hệ thống trung bình 0,25 giây:

\[
L = 200 \times 0.25 = 50
\]

Trung bình có khoảng 50 request đang ở trong hệ thống, bao gồm các request đang chờ và đang được xử lý nếu phạm vi đo bao gồm cả hai.

### 6.1. Dùng Little’s Law để kiểm tra tính nhất quán

Nếu dashboard cho biết throughput 100 job/s, thời gian trung bình 2 giây và chỉ có 10 job in-flight, ít nhất một trong ba metric có thể khác phạm vi, khác cửa sổ đo hoặc chưa ở trạng thái ổn định. Little’s Law giúp đặt câu hỏi về định nghĩa và chất lượng đo lường.

### 6.2. Không dùng công thức một cách máy móc

Little’s Law áp dụng cho hệ thống ổn định với cách đếm nhất quán. Trong lúc queue tăng nhanh, hệ thống chưa ổn định; arrival và completion có thể khác nhau lớn. Cũng cần đảm bảo \(L\), \(\lambda\) và \(W\) đo cùng một boundary, cùng loại work và cùng cách xử lý retry/drop.

### 6.3. Phân biệt số việc trong queue và số việc trong hệ thống

Nếu chỉ dùng queue depth làm \(L\), \(W\) phải là queue wait time tương ứng. Nếu \(L\) gồm queued + in-flight, \(W\) phải là thời gian từ lúc admitted tới lúc hoàn tất. Trộn queue-only với end-to-end latency sẽ tạo kết luận sai.

## 7. Utilization và saturation

Utilization biểu thị mức sử dụng một tài nguyên trong một khoảng thời gian, ví dụ CPU utilization, worker busy ratio, connection pool usage hoặc disk utilization.

Utilization cao không tự động có nghĩa hệ thống lỗi. Một worker pool dùng 90% thời gian có thể đang vận hành hiệu quả nếu latency và queue vẫn trong mục tiêu. Tuy nhiên, khi utilization tiến gần 100%, hệ thống còn ít headroom để hấp thụ burst hoặc biến động service time.

### 7.1. Vì sao latency tăng nhanh gần saturation?

Khi năng lực gần bị sử dụng hết, một công việc mới khó tìm được worker rảnh. Biến động nhỏ trong arrival hoặc service time có thể tạo queue. Queue wait cộng thêm vào service time làm latency tăng nhanh.

Với mô hình một server đơn giản, utilization có thể biểu diễn:

\[
\rho = \frac{\lambda}{\mu}
\]

Khi \(\rho\) tiến gần 1, queueing delay thường trở nên nhạy với biến động. Đây là mô hình trực giác; hệ thống thực có nhiều worker, phân phối service time và dependency phức tạp hơn.

### 7.2. Saturation không chỉ là CPU

Các bottleneck khác có thể gồm:

- Connection pool.
- Disk IOPS hoặc storage throughput.
- Network bandwidth hoặc connection tracking.
- Lock contention.
- Thread pool hoặc event loop bị block.
- Database concurrency.
- GPU queue hoặc accelerator capacity.
- Rate limit của remote API.

CPU thấp không chứng minh service còn capacity nếu mọi worker đang chờ một dependency.

## 8. Latency distribution và percentile

Latency thường không phân phối đều. Nhiều request có thể hoàn tất nhanh nhưng một nhóm nhỏ chậm hơn rất nhiều. Vì vậy average không đủ để mô tả trải nghiệm.

### 8.1. Percentile

- **p50:** 50% request hoàn tất trong thời gian này hoặc nhanh hơn; gần median.
- **p90:** 90% request hoàn tất trong thời gian này hoặc nhanh hơn.
- **p95:** 95% request hoàn tất trong thời gian này hoặc nhanh hơn.
- **p99:** 99% request hoàn tất trong thời gian này hoặc nhanh hơn.
- **p99.9:** quan sát phần đuôi rất nhỏ, cần lượng mẫu đủ lớn.

Ví dụ:

| Metric | Giá trị minh họa |
|---|---:|
| p50 | 40 ms |
| p90 | 90 ms |
| p95 | 150 ms |
| p99 | 900 ms |

Phần lớn request nhanh nhưng 1% chậm nhất có thể mất gần một giây hoặc hơn. Nếu chỉ nhìn average hoặc p50, vấn đề tail latency sẽ bị che khuất.

### 8.2. Average và percentile trả lời câu hỏi khác nhau

Average hữu ích cho tổng chi phí/tài nguyên và phân tích xu hướng. Percentile mô tả trải nghiệm của các phần khác nhau trong phân phối. Không nên thay average bằng percentile hoặc ngược lại; nên dùng chúng cùng nhau.

### 8.3. Percentile không cộng được giữa các thành phần

Không thể lấy p99 của gateway cộng p99 của database rồi khẳng định đó là p99 end-to-end. Request chậm ở từng tầng có thể không phải cùng một request. Muốn biết end-to-end percentile, cần đo trên cùng request hoặc trace có correlation.

### 8.4. Histogram phù hợp cho tổng hợp phân phối

Histogram lưu số lượng quan sát theo bucket latency. Các bucket cần đủ chi tiết quanh ngưỡng SLO và phần tail. Histogram có thể được tổng hợp giữa instance theo cách phù hợp, trong khi percentile tính riêng trên từng instance rồi lấy trung bình thường không có ý nghĩa.

## 9. Tail latency và coordinated omission

### 9.1. Tail latency

Tail latency ảnh hưởng tới request chậm nhất và thường quan trọng với hệ thống có nhiều dependency nối tiếp hoặc song song. Nếu một request cần nhiều service cùng phản hồi, xác suất ít nhất một dependency chậm có thể tăng theo số dependency.

### 9.2. Coordinated omission

Một benchmark gửi request tiếp theo chỉ sau khi request trước hoàn tất có thể ngừng tạo tải trong lúc hệ thống đang chậm. Nó không đo được những request đáng lẽ đã đến trong khoảng bị đình trệ. Kết quả latency có thể lạc quan hơn trải nghiệm dưới tải cố định.

Để giảm vấn đề này, load generator cần duy trì lịch phát tải đã định, ghi nhận thời điểm dự kiến gửi và actual send time, hoặc dùng phương pháp hiệu chỉnh phù hợp. Cần phân biệt latency từ lúc request thực sự được gửi với độ trễ so với lịch phát tải dự kiến.

### 9.3. Timeout và censoring

Request timeout có thể bị loại khỏi latency histogram nếu hệ thống chỉ ghi latency của request hoàn tất. Khi đó percentile trông tốt hơn trong lúc người dùng đang gặp lỗi. Cần ghi timeout/rejection như outcome riêng và đưa chúng vào SLI/SLO theo định nghĩa.

## 10. Queueing và thời gian chờ

Queue là nơi hấp thụ khác biệt tạm thời giữa arrival và service capacity. Nó giúp làm phẳng burst ngắn nhưng không tạo thêm năng lực xử lý dài hạn.

### 10.1. Queue hữu hạn và queue vô hạn

- **Bounded queue:** có capacity tối đa; khi đầy, producer phải chờ, bị từ chối hoặc áp dụng policy khác.
- **Unbounded queue:** có thể tiếp tục tích tụ cho tới khi resource khác, thường là memory, cạn.

Queue vô hạn dễ che giấu overload: request được nhận nhanh nhưng chờ rất lâu trước khi xử lý. Queue bounded giúp tạo điểm backpressure rõ.

### 10.2. Queue capacity nên gắn với latency budget

Một queue có thể chứa nhiều item nhưng khiến item cuối phải chờ lâu hơn deadline. Capacity nên dựa trên service rate, latency budget, burst size và memory cost của mỗi item, không chỉ dựa trên số lượng tùy ý.

### 10.3. Queue age và deadline

Nếu công việc có deadline, queue cần loại bỏ hoặc từ chối công việc đã hết hạn thay vì tiêu thụ capacity cho kết quả không còn giá trị. Công việc ưu tiên cao có thể cần queue riêng hoặc scheduler policy, nhưng phải tránh starvation của nhóm ưu tiên thấp.

### 10.4. Queue length không phản ánh kích thước công việc

10 job nhỏ và 10 job lớn có thể có workload rất khác nhau. Có thể cần theo dõi queued bytes, estimated cost, weighted queue depth hoặc số lượng theo class/priority.

## 11. Backpressure, admission control và load shedding

Khi hệ thống không theo kịp, có ba nhóm hành động:

- **Backpressure:** yêu cầu producer giảm tốc hoặc chờ.
- **Admission control:** quyết định công việc nào được nhận vào hệ thống.
- **Load shedding:** từ chối hoặc loại bỏ một phần công việc khi capacity không đủ.

### 11.1. Backpressure

Backpressure có thể truyền qua bounded queue, semaphore, credit-based flow control hoặc protocol demand. Nó giúp tốc độ producer thích ứng với tốc độ consumer.

### 11.2. Admission control

Service có thể giới hạn in-flight request hoặc concurrency theo resource budget. Khi đạt giới hạn, nó trả lỗi có thể retry hoặc yêu cầu client chờ theo policy.

### 11.3. Load shedding

Khi quá tải, giữ mọi request trong queue vô hạn thường làm latency tăng và cuối cùng timeout hàng loạt. Load shedding có thể loại request đã quá deadline, request ưu tiên thấp hoặc traffic vượt quota để bảo vệ phần công việc còn có thể hoàn thành.

### 11.4. Retry có thể làm overload nặng hơn

Nếu client retry ngay sau timeout, arrival rate tăng đúng lúc service đang thiếu capacity. Nên dùng exponential backoff, jitter, retry budget, idempotency và phân biệt lỗi tạm thời với lỗi không thể retry.

Retry cần được tính trong offered load và attempt throughput; logical operation throughput nên được đo riêng để tránh đếm một công việc nhiều lần.

## 12. Queue topology và nơi công việc bị tích tụ

Một hệ thống có thể có nhiều queue:

~~~mermaid
flowchart LR
    A["Clients"] --> B["Gateway queue"]
    B --> C["Application workers"]
    C --> D["Database connection pool"]
    C --> E["Remote API queue"]
    C --> F["Background job queue"]
    F --> G["Job workers"]
~~~

Nếu chỉ đo queue ở gateway, có thể bỏ sót backlog trong connection pool, remote API hoặc background worker. Cần xác định mọi điểm admission, buffering và scheduling.

### 12.1. Queue tại event loop

Một event loop có thể có callback queue hoặc task queue. Nếu callback block lâu, queue tăng và các event không liên quan cũng bị trễ dù CPU tổng thể không cao.

### 12.2. Queue trong connection pool

Request có thể không nằm trong message queue mà đang chờ connection. Pool waiter count và acquire latency chính là tín hiệu queueing ở tầng tài nguyên.

### 12.3. Queue ở dependency bên ngoài

Một service downstream có thể nhận request nhưng xếp hàng nội bộ. Distributed tracing và metric phía dependency giúp xác định latency tăng nằm ở caller, network hay server.

## 13. Chọn metric và định nghĩa measurement boundary

Mỗi metric cần định nghĩa rõ:

- Đơn vị công việc: request, job, message, byte, transaction hay batch.
- Điểm bắt đầu/kết thúc.
- Phạm vi: một process, một service, một queue hay end-to-end.
- Cửa sổ tổng hợp.
- Có tính retry, cancellation, rejection và failure hay không.
- Aggregation theo instance, tenant, priority hoặc operation class.

### 13.1. Metric nên có đơn vị rõ

Ví dụ:

| Metric | Đơn vị |
|---|---|
| Completed requests | requests/s |
| Processed bytes | bytes/s hoặc MiB/s |
| Queue depth | items |
| Oldest queue age | seconds |
| Queue wait | milliseconds |
| In-flight work | requests/jobs |
| Worker utilization | ratio hoặc % |
| Rejected requests | requests/s |
| Pool acquire waiters | callers |

### 13.2. Rate và counter

Counter thường tăng đơn điệu, ví dụ tổng request hoàn tất từ lúc process khởi chạy. Throughput cần tính rate của counter trong một time window, có xử lý counter reset khi process restart.

Không nên lấy giá trị counter tích lũy làm throughput tức thời.

### 13.3. Gauge

Queue depth, in-flight count và active worker count thường là gauge: giá trị có thể tăng hoặc giảm. Khi tổng hợp gauge qua nhiều instance, cần chọn sum, max, average hoặc phân phối tùy câu hỏi.

### 13.4. Histogram

Latency histogram lưu phân phối thời gian. Khi tổng hợp nhiều instance, cộng bucket counts theo cùng boundaries rồi tính percentile từ histogram tổng hợp; không lấy trung bình các p99 riêng lẻ.

## 14. Cardinality và phân đoạn dữ liệu

Phân đoạn metric giúp tìm nguồn gây vấn đề:

- Endpoint/operation class.
- Status code/outcome.
- Queue name/worker pool.
- Region/availability zone.
- Instance hoặc service version.
- Priority class hoặc tenant tier.

Nhưng label có cardinality cao như request ID, user ID, raw URL hoặc exception message có thể làm hệ thống metrics tốn bộ nhớ và chi phí lưu trữ. Dùng trace/log cho chi tiết từng request; metric nên dùng tập label có giới hạn.

Không nên gộp tất cả request vào một metric nếu workload khác nhau nhiều. Một endpoint rất chậm có thể bị endpoint nhanh có traffic lớn che khuất.

## 15. Quan sát throughput

Một bộ metric throughput hữu ích:

- Offered requests/jobs per second.
- Admitted requests/jobs per second.
- Successful completions per second.
- Failed/cancelled/rejected per second.
- Retry attempts per second.
- Bytes/messages processed per second.
- Batch size và items per batch.

### 15.1. Throughput theo operation class

Một hệ thống có thể xử lý read nhanh nhưng write chậm. Nếu chỉ có tổng throughput, sự suy giảm ở write path bị che khuất. Phân loại theo operation class giúp xác định bottleneck.

### 15.2. Throughput không phải capacity tối đa

Observed throughput là lượng công việc đang hoàn tất. Capacity là mức hệ thống có thể duy trì trong điều kiện xác định mà vẫn đáp ứng latency/error objective. Một service đang xử lý 1.000 request/s không chứng minh capacity tối đa là 1.000 request/s.

### 15.3. Saturation test

Để ước lượng capacity, tăng offered load có kiểm soát và quan sát throughput, latency, errors, queue và resource utilization. Điểm mà throughput không tăng đáng kể nhưng latency/queue tăng nhanh thường cho thấy saturation hoặc bottleneck mới.

## 16. Quan sát latency

Nên đo riêng:

- End-to-end latency.
- Server-side processing latency.
- Queue wait time.
- Dependency latency.
- Lock/acquire wait.
- Scheduling delay.
- Timeout và cancellation.

### 16.1. Dùng monotonic clock cho duration

Đo thời lượng cần dùng clock monotonic hoặc timer API phù hợp. Wall clock có thể bị chỉnh giờ, đồng bộ hoặc nhảy do timezone/NTP; nó không phải lựa chọn tốt để tính duration.

### 16.2. Tránh đo sai phạm vi

Nếu timer bắt đầu sau khi worker lấy item khỏi queue, metric không bao gồm queue wait. Nếu timer dừng trước khi response được flush hoặc gửi đi, nó không phải end-to-end latency. Tên metric phải khớp boundary thực tế.

### 16.3. Theo dõi timeout như outcome

Request timeout cần được ghi nhận riêng và liên kết với deadline. Không nên chỉ ghi latency của request hoàn tất vì các request chậm nhất có thể bị loại khỏi mẫu.

## 17. Quan sát queue và in-flight work

Metric gợi ý:

- Queue depth hiện tại và max trong window.
- Queue depth theo priority/class.
- Oldest item age.
- Queue wait histogram.
- Enqueue/dequeue rate.
- In-flight count.
- Active/idle worker count.
- Worker busy time.
- Queue full/reject count.
- Expired/cancelled/dropped item count.

### 17.1. Enqueue và dequeue phải cùng semantics

Một hệ thống có thể dequeue khi worker bắt đầu, trước khi xử lý xong. Khi đó queue depth giảm nhưng in-flight tăng. Nếu dequeue chỉ xảy ra sau acknowledgment, queue depth có semantics khác. Cần hiểu lifecycle của message/job.

### 17.2. Poison message

Một message lỗi có thể được retry nhiều lần hoặc giữ ở đầu queue, làm các message sau bị chặn. Cần theo dõi retry count, delivery attempts, dead-letter count và age theo item.

### 17.3. Queue partition

Trong hệ thống partitioned, một partition có thể bị hot trong khi tổng queue depth vẫn bình thường. Theo dõi skew theo partition/consumer giúp phát hiện một worker hoặc key đang tạo bottleneck.

## 18. SLO, alert và ngưỡng vận hành

SLO nên gắn với trải nghiệm hoặc kết quả cần bảo đảm, ví dụ:

- Tỷ lệ request hoàn tất thành công trong deadline.
- p95/p99 latency dưới ngưỡng.
- Tỷ lệ job hoàn tất trong thời hạn.
- Queue oldest age không vượt một mức.
- Tỷ lệ message được xử lý trong cửa sổ mục tiêu.

### 18.1. Alert không nên chỉ dựa trên queue depth

Queue depth cao trong vài giây có thể là burst bình thường; queue depth thấp nhưng oldest age cao có thể là một item bị kẹt. Kết hợp:

- Queue depth và oldest age.
- Arrival/completion rate.
- Latency percentile.
- Rejection/timeout rate.
- Resource saturation.

### 18.2. Error budget

Nếu SLO cho phép một tỷ lệ lỗi hoặc latency violation, error budget giúp quyết định khi nào cần ưu tiên reliability thay vì tăng tốc phát hành. Throughput cao không bù được việc vi phạm SLO nếu mục tiêu là hoàn tất đúng hạn.

### 18.3. Multi-window alert

Alert có thể yêu cầu tín hiệu vượt ngưỡng trong nhiều cửa sổ để tránh false positive do burst ngắn. Tuy nhiên, sự cố nghiêm trọng như queue age vượt deadline hoặc error rate đột ngột có thể cần cảnh báo nhanh hơn.

## 19. Ví dụ: throughput giữ nguyên nhưng latency tăng

Một worker service có:

| Metric | Trước | Sau |
|---|---:|---:|
| Arrival rate | 800 jobs/s | 1.000 jobs/s |
| Completion throughput | 800 jobs/s | 800 jobs/s |
| Queue depth | 20 | 12.000 |
| Queue wait p95 | 15 ms | 4.2 s |
| Worker utilization | 70% | 99% |

Throughput vẫn là 800 jobs/s, nhưng arrival tăng lên 1.000 jobs/s. Queue tăng khoảng 200 jobs/s trong giai đoạn quan sát, latency tăng mạnh và worker gần saturation.

Hướng xử lý:

1. Xác định worker/service bottleneck hoặc dependency bị chậm.
2. Kiểm tra capacity có thể scale-out hay không.
3. Giới hạn admission để queue không tăng vô hạn.
4. Áp dụng backpressure hoặc load shedding theo priority/deadline.
5. Kiểm tra retry có làm offered load tăng thêm không.
6. Theo dõi queue drain sau khi arrival giảm.

Chỉ tăng queue capacity sẽ giữ được nhiều công việc hơn nhưng không tăng service rate; nó có thể kéo dài thời gian chờ và làm timeout nhiều hơn.

## 20. Ví dụ: queue ngắn nhưng request vẫn chậm

Một API có queue depth gần zero nhưng p99 latency tăng. Worker count ổn định, CPU thấp. Trace cho thấy phần lớn thời gian nằm trong connection pool acquire và remote database query.

Điều này có thể xảy ra khi:

- Công việc được dequeue ngay khi worker nhận.
- Worker sau đó chờ connection.
- Connection đang bị giữ bởi transaction lâu.
- Database query có lock contention.

Queue depth của application không phản ánh queue bên trong pool hoặc database. Cần quan sát pool waiters, connection utilization, query latency và transaction age.

## 21. Các sai lầm khi đọc dashboard

| Sai lầm | Vì sao sai | Cách đọc tốt hơn |
|---|---|---|
| Chỉ nhìn throughput | Không biết latency, lỗi và queue | Ghép completion rate, latency và backlog |
| Chỉ nhìn average latency | Tail request có thể rất chậm | Xem p50/p95/p99 và timeout |
| Chỉ nhìn queue depth | Không biết tuổi item và in-flight work | Xem oldest age, wait histogram và in-flight |
| Coi offered load là throughput | Request có thể bị reject/drop | Tách offered, admitted, completed và rejected |
| Gộp retry vào logical throughput | Một operation có thể được đếm nhiều lần | Đo logical operation và attempt riêng |
| Cộng p99 của từng service | Percentile không cộng được theo cách đó | Đo end-to-end hoặc dùng trace cùng request |
| Lấy trung bình p99 các instance | Không phải percentile của tổng thể | Merge histogram buckets phù hợp |
| Kết luận CPU thấp nghĩa còn capacity | Dependency/pool/lock có thể saturation | Quan sát bottleneck theo từng tầng |
| Tăng queue size để sửa overload | Chỉ trì hoãn việc đầy queue | Tăng capacity thật hoặc backpressure |
| Bỏ timeout khỏi latency metric | Request chậm nhất biến mất khỏi phân phối | Ghi timeout/error outcome và deadline |
| Cảnh báo theo một snapshot | Không thấy xu hướng và thời gian giữ | Dùng time series, rate và multi-window |
| Dùng wall clock để đo duration | Clock có thể bị chỉnh | Dùng monotonic clock |

## 22. Quy trình điều tra khi latency hoặc queue tăng

1. Xác nhận phạm vi và đơn vị của metric.
2. So sánh offered, admitted và completed rate.
3. Xem latency distribution, timeout và error rate.
4. Kiểm tra queue depth, oldest age, wait time và in-flight count.
5. Xác định tài nguyên hoặc dependency đang saturation.
6. Phân rã latency theo ingress, queue, worker và dependency.
7. Kiểm tra retry, cancellation, deadline và duplicate work.
8. Xác định bottleneck có thể scale hay cần tối ưu.
9. Áp dụng admission control/backpressure/load shedding nếu cần.
10. Theo dõi queue drain và SLO sau khi thay đổi.

### 22.1. Xác định bottleneck trước khi scale

Scale worker không giúp nếu bottleneck là database connection pool hoặc downstream rate limit. Có thể làm tình hình xấu hơn khi tăng concurrency vào dependency đã bão hòa. Cần xác định tài nguyên giới hạn trước khi thêm worker.

### 22.2. Recovery cũng là một metric

Sau burst hoặc outage, queue cần drain. Đo thời gian quay về baseline và oldest item age giúp đánh giá khả năng phục hồi, không chỉ khả năng chịu tải ở steady state.

## 23. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Throughput cao nghĩa request nhanh.” | Throughput là tốc độ hoàn tất; latency là thời gian của từng công việc. |
| “Queue dài luôn có nghĩa worker yếu.” | Arrival burst, dependency hoặc scheduling cũng có thể làm queue tăng. |
| “Queue bằng zero nghĩa không có công việc chờ.” | Work có thể đang in-flight hoặc chờ ở pool/dependency khác. |
| “Service rate là throughput quan sát ở mọi tải.” | Service capacity phụ thuộc saturation, contention và workload mix. |
| “Little’s Law dùng được cho mọi snapshot.” | Cần hệ thống ổn định và boundary/đơn vị nhất quán. |
| “Average đại diện đủ cho latency.” | Tail latency có thể ảnh hưởng lớn dù average thấp. |
| “p99 của từng tầng cộng lại thành p99 end-to-end.” | Percentile không cộng được theo cách đó; cần đo cùng request. |
| “Timeout không phải latency.” | Timeout là outcome quan trọng và có thể che khuất tail nếu bị bỏ khỏi mẫu. |
| “Tăng queue capacity tăng throughput.” | Queue chỉ hấp thụ burst; nó không tự tăng service capacity. |
| “CPU thấp chứng minh còn capacity.” | Pool, lock, I/O hoặc downstream có thể là bottleneck. |
| “Retry luôn giúp request thành công.” | Retry có thể khuếch đại overload nếu không có budget/backoff. |
| “Một metric tổng là đủ cho hệ thống nhiều queue.” | Cần quan sát từng admission/buffering point và dependency. |

## 24. Cách tư duy về throughput, latency và queue

~~~text
              OFFERED LOAD
                   |
             ADMISSION CONTROL
                   |
             ACCEPTED WORK
                   |
                QUEUE
          depth / age / wait
                   |
             WORKER CAPACITY
                   |
             IN-FLIGHT WORK
                   |
             COMPLETIONS
                   |
        THROUGHPUT + LATENCY
                   |
       SLO / BACKPRESSURE / SCALE
~~~

Throughput cho biết lượng công việc hoàn tất; latency cho biết thời gian một công việc đi qua phạm vi đo; queue length và queue age cho biết công việc đang tích tụ và chờ ở đâu. Arrival rate vượt service capacity kéo dài sẽ tạo backlog; khi utilization gần saturation, biến động nhỏ có thể làm queue wait và tail latency tăng mạnh.

Khi quan sát runtime, hãy xác định **đang đếm loại công việc nào, throughput là offered/admitted/completed hay attempt, latency bắt đầu và kết thúc ở đâu, queue depth có bao gồm in-flight không, oldest item đã chờ bao lâu, bottleneck nằm ở worker hay dependency và hệ thống phản ứng thế nào khi capacity không đủ**. Kết hợp các metric với Little’s Law, percentile, tracing, backpressure và SLO giúp giải thích hành vi runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
