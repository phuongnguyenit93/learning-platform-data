# Quan sát độ dài hàng đợi và thời gian chờ thực tế

> **Chương:** Điều tiết tải  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Đo đúng số bản ghi đang chờ và thời gian thực sự bị giữ ở mỗi giai đoạn của pipeline; dùng kết quả đo để phân biệt tắc nghẽn, backpressure, thiếu tài nguyên và lỗi nghiệp vụ trước khi thay đổi khả năng xử lý.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **queue depth**, **in-flight**, **producer admission wait**, **queue wait**, **processing/service time**, **end-to-end latency**, **consumer lag** và **event-time lag**.
2. Đặt các mốc đo chính xác ở **trước enqueue, sau enqueue thành công, trước xử lý, sau xử lý và sau sink commit**, không cộng nhầm các khoảng thời gian.
3. Tính **độ dài hàng đợi trung bình theo thời gian**, tốc độ đến/rời hàng đợi, thời gian chờ trung bình, phân vị p95/p99 và kiểm tra quan hệ của **Little's Law** trong các điều kiện áp dụng.
4. Giải thích vì sao một mẫu `queue.size()` thấp, một histogram thời gian chờ thấp hoặc CPU còn nhàn rỗi **không đủ** chứng minh pipeline không bị nghẽn.
5. Thiết kế metric cho **bounded queue, backpressure, rejection, retry, window/state, per-key routing** và hệ thống nhiều worker, có giới hạn số nhãn và quyền truy cập dữ liệu.
6. Viết ví dụ **Java 17 sử dụng Collections và Stream API** mô phỏng 1/2 worker và một ví dụ đo thời gian thực bằng `System.nanoTime()` với hàng đợi hữu hạn; đối soát lượng dữ liệu đã nhận và hoàn tất.
7. Thiết kế phương pháp thử tải và quy tắc phản ứng khi **queue length, age hoặc p99 wait** vượt ngưỡng mà không đánh đổi tính đúng dữ liệu.

## 1. Vì sao phải quan sát cả độ dài lẫn thời gian chờ?

Giả sử hai hệ thống có cùng hàng đợi ở thời điểm quan sát:

~~~text
Hệ A: queueDepth = 20, consumer xử lý 5.000 bản ghi/giây
Hệ B: queueDepth = 20, consumer xử lý    10 bản ghi/giây
~~~

Ở điều kiện đơn giản, 20 bản ghi chờ có thể được giải quyết rất nhanh trong A nhưng kéo dài hàng giây trong B. Một **độ dài tức thời** không trực tiếp cho biết mỗi bản ghi chờ bao lâu.

Ngược lại, cùng **thời gian chờ p99 = 2 giây** có thể xuất hiện từ nhiều nguyên nhân:

- Consumer tạm ngừng vì GC hoặc sink chậm.
- Một khóa nóng khiến chỉ một partition bị dồn hàng.
- Producer bị chặn **trước khi được enqueue**, nên phép đo queue wait không thấy toàn bộ độ trễ.
- Các retry hoặc bản ghi quá lớn chiếm một phần khả năng xử lý.
- Bộ đếm đo sai mốc: lấy thời gian tạo sự kiện ở upstream làm thời điểm vào queue, khiến các bước decode/network bị tính nhầm.

Vì thế, điều tiết tải cần **ít nhất hai góc nhìn phối hợp**:

1. **Bao nhiêu công việc đang chờ và nằm ở đâu?** Queue length, bytes, age, backlog và in-flight.
2. **Một đơn vị công việc mất bao lâu để đi qua mỗi chặng?** Admission wait, queue wait, service, output commit và end-to-end.

**Chủ đề trọng tâm của bài là tính đúng của phép đo**, không phải chỉ tăng `threadCount` hoặc dung lượng queue để một biểu đồ trông đẹp hơn.

### 1.1. Vị trí trong DATA_PROCESSING

Một pipeline có thể gồm:

~~~mermaid
flowchart LR
    S["Nguồn / broker"] --> Q1["Queue giải mã"]
    Q1 --> D["Decode, normalize, validate"]
    D --> Q2["Queue xử lý"]
    Q2 --> K["Dedup, filter, keyed state"]
    K --> Q3["Queue ghi đầu ra"]
    Q3 --> O["Group, aggregate, sink"]
    D -->|Invalid| X["Quarantine"]
    K -->|Replay / outside| Y["Đếm + reason"]
~~~

Trong sơ đồ này, **Q1, Q2, Q3 là ba hàng đợi khác nhau**. Một độ trễ quan sát tại Q3 không thể tự giải thích bằng `Q1.size()`. Khi gắn metric, phải ghi **stage** và định nghĩa ranh giới của từng hàng đợi.

## 2. Từ một sự kiện đến sáu khoảng thời gian

Một sự kiện có những thời điểm minh họa:

~~~text
t0  nguồn tạo event
t1  producer bắt đầu thử đưa vào queue
t2  queue CHẤP NHẬN event thành công
t3  consumer lấy event, bắt đầu làm việc
t4  consumer xử lý xong logic
t5  sink xác nhận commit (theo hợp đồng cụ thể)
~~~

Các khoảng đo:

| Khoảng | Công thức | Diễn giải |
| --- | --- | --- |
| **Upstream/ingress** | \(t_1-t_0\) | Phát nguồn, mạng, decode trước admission; cần đồng hồ/trace thích hợp |
| **Producer admission wait** | \(t_2-t_1\) | Thời gian producer chờ vì queue đầy, quota, semaphore, giới hạn tốc độ |
| **Queue wait** \(W_q\) | \(t_3-t_2\) | Thời gian event **đã vào queue** nhưng chưa được worker bắt đầu xử lý |
| **Service/processing** \(S\) | \(t_4-t_3\) | Thời gian xử lý của stage; nếu bao gồm block I/O thì cần tách thêm |
| **Sink completion wait** | \(t_5-t_4\) | Chờ xác nhận ghi đầu ra; nếu worker đã bao gồm sink trong `service`, tránh tính hai lần |
| **Stage/application latency** | \(t_5-t_1\) | Tổng thời gian từ lần thử admission đến sink commit của chặng được định nghĩa |

### 2.1. Đặt mốc đo chính xác

Một phép đo sai rất phổ biến:

~~~java
long started = System.nanoTime();
queue.put(item); // put() co the BLOCK khi queue day
// ... worker lay item
long queueWait = System.nanoTime() - started;
~~~

Nếu lấy `started` làm thời điểm vào queue, phần **producer bị chặn trong `put()`** sẽ bị cộng vào queue wait. Kết quả không còn là thời gian bản ghi nằm **bên trong queue**.

Với `BlockingQueue.put`, cần tách **admission wait** khỏi thời điểm **enqueue thành công**. Cách làm tối giản có thể dùng `offer` không chặn: lấy `System.nanoTime()` ngay trước **lần offer thành công** và chỉ lưu timestamp của lần thành công; thời gian chờ trước các lần thử được đo riêng.

Lưu ý: mốc lấy ngay trước `offer` vẫn bao gồm một lượng overhead nhỏ của thao tác offer. Nếu cần độ chính xác mức microsecond/nanosecond cho chính ranh giới enqueue, có thể phải **instrument trong cấu trúc queue hoặc executor** thay vì gắn nhãn độ chính xác vượt quá khả năng quan sát của API.

### 2.2. Đừng dùng `System.currentTimeMillis()` cho duration cục bộ

Trong một tiến trình JVM, nên dùng:

~~~java
long start = System.nanoTime();
// thao tac can do
long durationNanos = System.nanoTime() - start;
~~~

`System.nanoTime()` cung cấp nguồn thời gian dành cho đo **elapsed time** trong JVM, không phải UTC timestamp. Chỉ lấy **hiệu** giữa các phép gọi có cùng time source, không biến giá trị tuyệt đối của nó thành thời gian lịch.

`Instant.now()` và wall clock phù hợp hơn để gắn mốc UTC cho trace/log và event-time processing; wall clock có thể được điều chỉnh, nên không lý tưởng để đo duration của một task rất ngắn.

### 2.3. Một sự kiện có thể đi qua nhiều queue

Với pipeline nhiều giai đoạn:

\[
T_{\mathrm{endToEnd}}=
T_{\mathrm{ingress}}+
\sum_i(W_{\mathrm{admission},i}+W_{q,i}+S_i)+
T_{\mathrm{other}}
\]

Đẳng thức chỉ đúng khi các khoảng là **những chặng không chồng lấn và đã định nghĩa đầy đủ**. Nếu một stage xử lý bất đồng bộ, fan-out nhiều nhánh hoặc tạo công việc song song, tổng các duration từng nhánh có thể **lớn hơn latency của một bản ghi**, vì các nhánh chạy đồng thời.

Với join/fan-in, nên đo **critical path** và điểm kết thúc thực tế, không mù quáng cộng duration của mọi worker.

## 3. Queue depth, in-flight, backlog và queue age

### 3.1. Queue depth tức thời

\[
L_q(t)=\text{số event đã enqueue nhưng chưa bắt đầu service tại }t
\]

Nếu worker lấy item khỏi `BlockingQueue` ngay trước khi xử lý, `queue.size()` gần với định nghĩa này. Nhưng queue do broker quản lý có thể khác:

- **Ready messages** đang chờ delivery.
- **Unacked/in-flight messages** đã giao cho consumer nhưng chưa xác nhận.
- **Delayed/retry messages** bị giữ ở vùng khác.
- **Prefetched messages** nằm ở buffer consumer không còn trong queue nhìn từ broker.

Do đó **tên metric không tự xác định semantics**. Phải biết provider/connector tính phần nào.

### 3.2. In-flight không phải queue depth

Nếu có 2 worker đang xử lý và 5 sự kiện còn trong queue:

~~~text
queueDepth=5
inFlight=2
workInSystem=7    (trong phạm vi stage này)
~~~

Nếu chỉ giám sát `queueDepth`, một hệ có hàng đợi luôn trống nhưng **10.000 request đang bị giữ ở service hoặc downstream** vẫn có thể nghẽn. Đó là lý do cần theo dõi cả `in_flight` và `service_time`.

### 3.3. Backlog của broker

Một broker có thể cung cấp `consumer_lag` theo offset hoặc số message còn cần đọc. Nó **không đồng nghĩa** `queue.size()` của một `ArrayBlockingQueue` trong JVM. Số offset cách nhau cũng không nhất thiết là số message hợp lệ còn phải xử lý nếu có compaction, transaction/control records hoặc phạm vi nguồn đặc biệt.

Muốn ước lượng tuổi tồn đọng, cần biết **timestamp hợp lệ của bản ghi lâu nhất chưa xử lý** hoặc dữ liệu quan sát tương đương. Không biến một số offset thành giây nếu không có thông tin tốc độ và đặc tính dữ liệu.

### 3.4. Queue age và head-of-line blocking

Một hàng đợi có `depth=3` có thể chứa một item **đã chờ 90 giây** vì một khóa bị block, dù hai item mới đến chỉ chờ 1 ms.

Hai chỉ số khác nhau:

- **Oldest queued age**: tuổi hiện tại của item cũ nhất **đang còn chờ**.
- **Queue wait distribution**: thời gian chờ của các item **đã bắt đầu xử lý** trong cửa sổ quan sát.

Nếu không có item nào được dequeue trong 60 giây, histogram queue wait có thể **không có mẫu mới** và trông “ổn”, trong khi oldest age tiếp tục tăng. Đây là một dạng **thiên lệch do chỉ đo item đã rời queue**.

Một metric tốt về tồn đọng nên quan sát cả **đang chờ** lẫn **đã hoàn tất chờ**.

## 4. Trung bình queue depth phải có trọng số thời gian

Giả sử theo dõi queue trong khoảng \([0,T]\). Độ dài trung bình theo thời gian:

\[
\bar L_q=\frac{1}{T}\int_0^T L_q(t)\,dt
\]

Nếu queue length thay đổi tại các mốc \(t_0,t_1,\ldots,t_n\), tính bằng:

\[
\bar L_q=
\frac{\sum_i L_q(t_i)\,(t_{i+1}-t_i)}{T}
\]

**Không nhất thiết bằng trung bình cộng của vài lần gọi `queue.size()`.**

### 4.1. Ví dụ quan sát không đều

~~~text
t= 0 giây: queueDepth=0
t= 1 giây: queueDepth=10
t= 9 giây: queueDepth=10
t=10 giây: queueDepth=0
~~~

Giả sử queue giữ 10 phần tử suốt 9 giây từ t=1 đến t=10, còn t=0..1 thì rỗng:

\[
\bar L_q=\frac{0\times1+10\times9}{10}=9
\]

Nếu lấy trung bình của ba mẫu tại t=0, t=1, t=10:

\[
\frac{0+10+0}{3}\approx3{,}33
\]

thì lệch xa so với **độ dài trung bình theo thời gian**. Vì vậy:

- Sample gauge theo chu kỳ cố định giúp theo dõi xu hướng, nhưng **đỉnh ngắn vẫn có thể bị bỏ lỡ**.
- Với mô phỏng hoặc instrumentation có các thời điểm thay đổi state, có thể tích phân chính xác trong phạm vi mô hình.
- Với hệ phân tán, lấy trung bình các gauge cần biết **thời gian đo và số instance/partition**, tránh trung bình không trọng số tùy tiện.

### 4.2. Peak depth khác mean depth

Hai queue có thể cùng mean depth=5 nhưng:

~~~text
Queue A: ổn định quanh 5
Queue B: 0 phần lớn thời gian, thỉnh thoảng tăng lên 100
~~~

Queue B có thể gây rejection và độ trễ cao cho một nhóm người dùng dù mean nhìn bình thường. Vì vậy nên đo:

- `queue_depth`: gauge hiện tại.
- `queue_depth_peak_observed`: đỉnh đã quan sát trong khoảng, ghi rõ phương pháp sampling.
- `queue_depth_time_weighted_mean`: khi có cơ chế tích phân đáng tin.
- `queue_capacity`: số slot tối đa được cấu hình.
- `queue_utilization`: depth/capacity, nếu capacity hữu hạn.

**Capacity theo số item không đồng nghĩa giới hạn theo byte.** Một event JSON 1 KB và một event 20 MB cùng chiếm một slot nếu queue chỉ đếm số phần tử; cần budget theo bytes khi payload biến thiên mạnh.

## 5. Đo queue wait và phân vị p95/p99 đúng ngữ nghĩa

Với sự kiện \(e\):

\[
W_q(e)=t_{\mathrm{startService}}(e)-
t_{\mathrm{enqueueSuccess}}(e)
\]

Một pipeline nên ghi thời gian chờ **cho từng stage**, rồi tổng hợp:

| Chỉ số | Diễn giải |
| --- | --- |
| `queue_wait_seconds_count` | Có bao nhiêu item được lấy ra và bắt đầu xử lý |
| `queue_wait_seconds_sum` | Tổng queue wait của những item có mẫu |
| Mean queue wait | `sum / count` trên cùng tập item và interval |
| p50/p95/p99 queue wait | Các ngưỡng phân bố, cần histogram/summary phù hợp |
| `oldest_queued_age_seconds` | Tuổi item chờ lâu nhất hiện có |
| `producer_admission_seconds` | Mức chặn ở producer, **không** tính vào queue wait |
| `service_seconds` | Thời gian worker thực thi stage |

### 5.1. p95 không phải “95% nhanh hơn trung bình”

Với \(N=8\) mẫu queue wait đã sắp:

~~~text
0, 3, 6, 9, 12, 15, 18, 21 (ms)
~~~

Theo quy ước **nearest rank**:

\[
p95=x_{\lceil0.95\times8\rceil}=x_8=21\text{ ms}
\]

Với cùng tám mẫu, **mean=10,5 ms**. Các thư viện có **nhiều quy tắc nội suy phân vị**; phải ghi rõ phương pháp. Với 8 mẫu, p99/p95 quá thô để dùng làm SLO sản xuất; ví dụ này chỉ để học.

### 5.2. Không cộng hoặc trung bình p95 của các worker

Sai:

~~~text
worker A p95=10 ms
worker B p95=90 ms
p95 toàn hệ=(10+90)/2=50 ms  ← không có cơ sở
~~~

Để có p95 của tất cả event, cần **gộp phân bố/histogram tương thích hoặc thu thập các mẫu hợp lệ**. Nếu dùng histogram buckets, mọi instance cần cùng bucket boundaries, unit và cùng loại đo. `mean` có thể gộp từ **sum/count**, còn quantile không có phép cộng đơn giản như vậy.

### 5.3. Không trộn mẫu thành công với dữ liệu đã bị bỏ

Nếu queue đầy và producer **reject 40% sự kiện**, histogram chỉ tính queue wait của 60% đã được nhận có thể rất thấp. Điều đó không có nghĩa hệ thống xử lý tốt.

Phải quan sát thêm:

~~~text
offered_total
admitted_total
rejected_total
dropped_total (nếu có)
started_total
completed_total
failed_total
retried_total
~~~

Một “độ trễ thấp” đạt được bằng **âm thầm bỏ dữ liệu** không phải tối ưu hợp lệ cho nghiệp vụ yêu cầu xử lý đầy đủ.

## 6. Little's Law: nối độ dài queue và thời gian chờ

Little's Law phát biểu cho một hệ ổn định với phạm vi đo nhất quán:

\[
L=\lambda W
\]

Trong đó:

- \(L\): số đơn vị công việc trung bình **đang ở trong hệ**.
- \(\lambda\): tốc độ công việc đi qua hệ, theo đơn vị **công việc/giây**.
- \(W\): thời gian trung bình mỗi công việc nằm trong cùng hệ, tính bằng giây.

Đối với **riêng vùng chờ queue**:

\[
L_q=\lambda W_q
\]

Các giả định và cách xác định phạm vi là rất quan trọng. Không dùng \(\lambda\) là tốc độ **producer cố phát** nếu một phần đã bị **reject/drop** trước khi vào queue.

### 6.1. Điều kiện dùng thực tế

Little's Law giúp đối soát hoặc ước lượng khi:

1. Hệ gần trạng thái ổn định trong khoảng quan sát.
2. Dùng cùng loại đơn vị công việc ở cả ba đại lượng.
3. Không bỏ sót việc đến/rời do đổi boundary giữa các giai đoạn.
4. Không có backlog tăng mãi khiến steady-state không tồn tại.
5. Có xét các item tồn đọng ở đầu/cuối khoảng quan sát khi làm ước lượng hữu hạn.

Khi queue **liên tục tăng** vì \(\lambda_{\mathrm{arrival}}>\mu_{\mathrm{service}}\), một ước lượng cố định kiểu \(W_q=L_q/\lambda\) có thể không còn đại diện tốt cho item sắp đến. Khi có drop, retry hoặc backpressure, phải tách rõ admitted/completed/attempted rate.

### 6.2. Đẳng thức hữu hạn trong mô phỏng

Với một batch mô phỏng **queue rỗng lúc bắt đầu và lúc kết thúc**, mọi item đã vào queue và bắt đầu service, ta có:

\[
\int_0^T L_q(t)\,dt=\sum_e W_q(e)
\]

Đây là đẳng thức diện tích-hàng đợi trong phạm vi mô hình: mỗi item đóng góp **một đơn vị depth trong đúng thời gian nó chờ**.

Đặt:

\[
\lambda=\frac{N}{T},\qquad
\bar W_q=\frac{\sum_e W_q(e)}{N}
\]

thì:

\[
\bar L_q=
\frac{\sum_e W_q(e)}{T}
=\lambda\bar W_q
\]

Lập luận trên không yêu cầu giả định hệ đã đạt phân bố steady-state, vì ta quan sát **toàn bộ batch với biên rỗng**. Nếu khoảng đo bắt đầu hoặc kết thúc giữa một backlog, cần các phần diện tích bị cắt và cách xử lý item chưa ra khỏi queue.

### 6.3. Đừng áp dụng công thức cho các miền khác nhau

Ví dụ sai:

~~~text
Lq = số message chưa ack ở broker (bao gồm đang xử lý)
Wq = thời gian trong ArrayBlockingQueue ở JVM
λ  = request do client gửi trước khi rate limiter reject
~~~

Ba giá trị này không có **cùng ranh giới hệ**, nên tích \(\lambda W_q\) không cần bằng \(L_q\). Trước khi dùng Little's Law như kiểm tra sanity, viết rõ **cái gì được tính là item đi vào và rời vùng đo**.

## 7. Ví dụ tính tay: một worker và hai worker

Giả sử 8 sự kiện đi vào hàng đợi theo mốc thời gian ảo:

~~~text
E1 đến t=0 ms
E2 đến t=1 ms
...
E8 đến t=7 ms
~~~

Mỗi event cần **4 ms service CPU**. Các worker xử lý theo FIFO, không có retry/drop, và queue không có giới hạn capacity trong ví dụ tính tay này.

### 7.1. Một worker

| Event | Arrival (ms) | Start service (ms) | Finish (ms) | Queue wait (ms) |
| --- | ---: | ---: | ---: | ---: |
| E1 | 0 | 0 | 4 | 0 |
| E2 | 1 | 4 | 8 | 3 |
| E3 | 2 | 8 | 12 | 6 |
| E4 | 3 | 12 | 16 | 9 |
| E5 | 4 | 16 | 20 | 12 |
| E6 | 5 | 20 | 24 | 15 |
| E7 | 6 | 24 | 28 | 18 |
| E8 | 7 | 28 | 32 | 21 |

\[
\sum W_q=84\text{ ms},\quad
\bar W_q=84/8=10.5\text{ ms}
\]

Khoảng đo từ **t=0 đến t=32 ms**. Vì toàn bộ item đã vào queue và bắt đầu service:

\[
\bar L_q=\frac{84}{32}=2.625
\]

Tốc độ hoàn tất trên toàn khoảng:

\[
\lambda=\frac{8}{32}=0.25\text{ event/ms}
\]

Kiểm tra:

\[
\lambda\bar W_q=0.25\times10.5=2.625=\bar L_q
\]

Queue depth sau khi xử lý tất cả biến động tại mỗi mốc thời gian nguyên có đỉnh **6 event**, tại t=7 ms.

### 7.2. Hai worker

Vẫn cùng nguồn và service 4 ms/event, nhưng có hai worker:

| Event | Arrival (ms) | Start (ms) | Finish (ms) | Queue wait (ms) |
| --- | ---: | ---: | ---: | ---: |
| E1 | 0 | 0 | 4 | 0 |
| E2 | 1 | 1 | 5 | 0 |
| E3 | 2 | 4 | 8 | 2 |
| E4 | 3 | 5 | 9 | 2 |
| E5 | 4 | 8 | 12 | 4 |
| E6 | 5 | 9 | 13 | 4 |
| E7 | 6 | 12 | 16 | 6 |
| E8 | 7 | 13 | 17 | 6 |

Kết quả:

\[
\sum W_q=24\text{ ms},\quad
\bar W_q=3\text{ ms}
\]

\[
\bar L_q=24/17\approx1.412,\qquad
\lambda=8/17\approx0.471\text{ event/ms}
\]

Theo nearest rank, p95 queue wait là **6 ms**; queue depth đỉnh (theo cách nhóm các thay đổi cùng timestamp) là **4 event**.

**Đây là mô hình lý tưởng**, không phải benchmark thực: bỏ qua CPU scheduling, contention, GC, network, data skew, I/O và chi phí tạo task. Tăng từ 1 lên 2 worker trong hệ thật **không được mặc định** sẽ đạt chính xác các con số trên.

## 8. Đo thực tế khác mô phỏng ở điểm nào?

Một mô phỏng rời rạc cho thấy công thức và giúp đặt **expected result** có thể kiểm tra bằng tay. Nhưng trong ứng dụng Java thật:

- Thread nhận CPU không theo lịch lý tưởng.
- `offer/take` có overhead và lock contention.
- Consumer có thể đợi nguồn hoặc bị block ở sink.
- `System.nanoTime()` có chi phí đo và không cho biết timestamp UTC.
- GC/safepoint có thể làm cả producer và consumer tạm ngưng.
- Payload lớn có thể khiến service time phân tán nhiều cấp độ.
- Một worker chậm, một worker nhanh sẽ tạo **đuôi độ trễ** khác trung bình.
- Một key nóng có thể chờ lâu dù worker khác rảnh nếu state chỉ được một owner xử lý.

Điều đó dẫn tới hai yêu cầu song song:

1. **Mô hình/kiểm thử xác minh phép tính:** biết các giá trị đáng lẽ phải xuất hiện với input xác định.
2. **Instrumentation trong ứng dụng thực:** đặt đúng mốc, phân biệt producer wait và queue wait, đo histogram/age/capacity theo thời gian, có đối soát dữ liệu.

Phần tiếp theo dùng **Java 17** cho cả hai góc nhìn. Các số thời gian trong mô phỏng là **thời gian ảo**; các giá trị của `nanoTime()` trong ví dụ instrument là **đo thật nhưng biến thiên theo máy**.

## 9. Java 17: mô phỏng queue wait, depth và Little's Law

Trong chương trình đầu, mỗi event có thời điểm đến **ảo** tính bằng milli giây. Worker có thời gian phục vụ **cố định 4 ms**. Lịch cho từng event được tính trên một hoặc hai worker có thời điểm rảnh sớm nhất.

Mục đích:

- Có **expected output chính xác** để so với bảng tính tay.
- Tính queue wait của từng item **chưa bao gồm service**.
- Tính **diện tích dưới đường queue depth** bằng các thay đổi `+1 tại arrival` và `-1 tại start service`.
- Xác minh \(\text{area}=\sum W_q\) và \(\bar L_q=\lambda\bar W_q\) trên toàn bộ batch.
- Dùng Stream API để kiểm tra tổng giá trị theo SKU **không đổi** khi tăng worker.

### 9.1. Mã hoàn chỉnh: `QueueWaitSimulationDemo.java`

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class QueueWaitSimulationDemo {
    record Event(
        String id, String sku, long amount,
        long arrivalMs
    ) {}

    record Sample(
        String eventId, long startMs, long finishMs,
        long queueWaitMs
    ) {}

    record Stats(
        int workers, int events,
        long durationMs, long sumWaitMs,
        long p95WaitMs, long maxQueueDepth,
        long queueAreaMs
    ) {
        double meanWaitMs() {
            return (double) sumWaitMs / events;
        }
        double avgQueueDepth() {
            return (double) queueAreaMs / durationMs;
        }
        double completionRatePerMs() {
            return (double) events / durationMs;
        }
    }

    static Stats simulate(
        List<Event> arrivals, int workers, long serviceMs
    ) {
        if (arrivals.isEmpty()
            || workers <= 0 || serviceMs <= 0) {
            throw new IllegalArgumentException(
                "INVALID_SIMULATION");
        }

        long firstArrival = arrivals.get(0).arrivalMs();
        long previousArrival = firstArrival;
        long[] freeAt = new long[workers];
        Arrays.fill(freeAt, firstArrival);

        List<Sample> samples = new ArrayList<>();

        // Delta theo timestamp: +1 khi vao queue,
        // -1 khi bat dau service. Cung timestamp cong gop.
        NavigableMap<Long, Long> depthChanges =
            new TreeMap<>();

        long lastFinish = firstArrival;
        for (Event e : arrivals) {
            if (e.arrivalMs() < previousArrival) {
                throw new IllegalArgumentException(
                    "ARRIVALS_NOT_SORTED");
            }
            previousArrival = e.arrivalMs();

            // Chon worker ranh som nhat. Tie break theo index.
            int choice = 0;
            for (int i = 1; i < workers; i++) {
                if (freeAt[i] < freeAt[choice]) {
                    choice = i;
                }
            }

            long start = Math.max(
                e.arrivalMs(), freeAt[choice]);
            long finish = Math.addExact(start, serviceMs);
            long wait = Math.subtractExact(
                start, e.arrivalMs());
            freeAt[choice] = finish;
            lastFinish = Math.max(lastFinish, finish);
            samples.add(new Sample(
                e.id(), start, finish, wait));

            depthChanges.merge(
                e.arrivalMs(), 1L, Math::addExact);
            depthChanges.merge(
                start, -1L, Math::addExact);
        }

        long sumWait = samples.stream()
            .mapToLong(Sample::queueWaitMs)
            .reduce(0L, Math::addExact);

        // Tich phan depth theo thoi gian.
        long queueArea = 0L;
        long depth = 0L;
        long maxDepth = 0L;
        long previousTime = firstArrival;

        for (Map.Entry<Long, Long> change :
                depthChanges.entrySet()) {
            long span = Math.subtractExact(
                change.getKey(), previousTime);
            queueArea = Math.addExact(
                queueArea,
                Math.multiplyExact(depth, span));
            depth = Math.addExact(
                depth, change.getValue());
            if (depth < 0L) {
                throw new IllegalStateException(
                    "NEGATIVE_QUEUE_DEPTH");
            }
            maxDepth = Math.max(maxDepth, depth);
            previousTime = change.getKey();
        }

        long duration = Math.subtractExact(
            lastFinish, firstArrival);
        queueArea = Math.addExact(
            queueArea,
            Math.multiplyExact(
                depth, lastFinish - previousTime));
        if (duration <= 0L
            || depth != 0L
            || queueArea != sumWait) {
            throw new IllegalStateException(
                "QUEUE_AREA_RECONCILIATION_FAILED");
        }

        List<Long> sortedWaits = samples.stream()
            .map(Sample::queueWaitMs)
            .sorted()
            .toList();

        // Nearest-rank percentile, N>0.
        int p95Index = (int) Math.ceil(
            0.95 * sortedWaits.size()) - 1;
        long p95 = sortedWaits.get(p95Index);

        Stats result = new Stats(
            workers, arrivals.size(), duration,
            sumWait, p95, maxDepth, queueArea);
        double predictedDepth =
            result.completionRatePerMs()
                * result.meanWaitMs();
        if (Math.abs(predictedDepth
                - result.avgQueueDepth()) > 1e-9) {
            throw new IllegalStateException(
                "LITTLE_LAW_CHECK_FAILED");
        }
        return result;
    }

    static void print(Stats s) {
        System.out.printf(Locale.ROOT,
            "workers=%d events=%d durationMs=%d"
              + " sumWaitMs=%d meanWaitMs=%.3f"
              + " p95WaitMs=%d maxQueueDepth=%d"
              + " avgQueueDepth=%.3f littleLaw=PASS%n",
            s.workers(), s.events(), s.durationMs(),
            s.sumWaitMs(), s.meanWaitMs(),
            s.p95WaitMs(), s.maxQueueDepth(),
            s.avgQueueDepth());
    }

    public static void main(String[] args) {
        List<Event> input = List.of(
            new Event("E1", "PEN", 100L, 0L),
            new Event("E2", "BOOK", 200L, 1L),
            new Event("E3", "PEN", 300L, 2L),
            new Event("E4", "BOOK", 50L, 3L),
            new Event("E5", "PEN", 400L, 4L),
            new Event("E6", "BOOK", 125L, 5L),
            new Event("E7", "PEN", 75L, 6L),
            new Event("E8", "BOOK", 250L, 7L)
        );

        Stats one = simulate(input, 1, 4L);
        Stats two = simulate(input, 2, 4L);

        // Kiem tra doi chieu tinh tay.
        if (one.events() != 8
            || one.durationMs() != 32L
            || one.sumWaitMs() != 84L
            || one.p95WaitMs() != 21L
            || one.maxQueueDepth() != 6L
            || one.queueAreaMs() != 84L
            || two.durationMs() != 17L
            || two.sumWaitMs() != 24L
            || two.p95WaitMs() != 6L
            || two.maxQueueDepth() != 4L
            || two.queueAreaMs() != 24L) {
            throw new IllegalStateException(
                "EXPECTED_SCHEDULE_MISMATCH");
        }

        // Business values KHONG duoc mat khi doi so worker.
        Map<String, Long> amountBySku = input.stream()
            .collect(Collectors.groupingBy(
                Event::sku,
                TreeMap::new,
                Collectors.reducing(
                    0L, Event::amount, Math::addExact)));

        long total = amountBySku.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);
        if (input.size() != one.events()
            || input.size() != two.events()
            || !amountBySku.equals(
                Map.of("BOOK", 625L, "PEN", 875L))
            || total != 1_500L) {
            throw new IllegalStateException(
                "BUSINESS_RECONCILIATION_FAILED");
        }

        print(one);
        print(two);
        System.out.println("amountBySku=" + amountBySku);
        System.out.println("businessTotal=" + total);
        System.out.println("reconciliation=PASS");
    }
}
~~~

Chạy khi có JDK 17:

~~~bash
javac QueueWaitSimulationDemo.java
java QueueWaitSimulationDemo
~~~

Đầu ra kỳ vọng:

~~~text
workers=1 events=8 durationMs=32 sumWaitMs=84 meanWaitMs=10.500 p95WaitMs=21 maxQueueDepth=6 avgQueueDepth=2.625 littleLaw=PASS
workers=2 events=8 durationMs=17 sumWaitMs=24 meanWaitMs=3.000 p95WaitMs=6 maxQueueDepth=4 avgQueueDepth=1.412 littleLaw=PASS
amountBySku={BOOK=625, PEN=875}
businessTotal=1500
reconciliation=PASS
~~~

### 9.2. Vì sao kết quả được xem là chính xác trong mô hình?

| Thành phần | Đã kiểm chứng | Chưa kiểm chứng |
| --- | --- | --- |
| `arrivalMs` | Tám thời điểm đến đã chốt | Độ trễ nguồn/network thật |
| `serviceMs` | Mỗi job đúng 4 ms trong mô hình | Phân bố service của production |
| `freeAt[worker]` | Worker bắt đầu khi rảnh và có item | CPU/GC/scheduling trên JVM |
| `depthChanges` | Mỗi item +1 khi đến, −1 khi bắt đầu | Quan sát tức thời của queue concurrent |
| `queueArea == sumWait` | Bất biến đếm đúng vùng chờ | Steady-state của dòng đến vô hạn |
| `p95Index` | Phân vị nearest-rank với 8 item | SLO p99 có ý nghĩa thống kê |
| `amountBySku` | Business sum không đổi | Dedup, validation, streaming sink thật |

**Lưu ý quan trọng:** `maxQueueDepth` trong mô phỏng tính **sau khi gộp mọi thay đổi có cùng timestamp**. Nếu muốn biết peak trong một phần rất nhỏ bên trong cùng tick, phải thêm quy ước thứ tự đến/bắt đầu service chi tiết hơn.

### 9.3. Vì sao không dùng code mô phỏng để tự công bố speedup?

Hai worker trong code được giả định **mỗi người đều luôn có 4 ms service cố định**. Chương trình không dùng thread để thực thi service nên không đo:

- Scheduling overhead, contention, GC, CPU cache.
- Pipeline downstream, serializer, network hoặc database.
- Hot key buộc chạy tuần tự.
- Rejection/admission wait khi queue hữu hạn.
- Retry, lỗi, late window hoặc checkpoint.

Nó là **oracle của cách tính queue metrics**. Để biết thực tế, phải đo trên workload ứng dụng hoặc một thử nghiệm instrument sát hệ thống.

## 10. Java 17: instrument queue hữu hạn với thời gian thực

Ví dụ thứ hai có **hai worker** và `ArrayBlockingQueue` sức chứa **3 phần tử**. Producer dùng `offer()` không chặn, retry có backoff rất nhỏ khi đầy. Mỗi event mang timestamp lấy **ngay trước lần offer thành công**.

Tách hai nhóm đo:

- **Admission elapsed**: từ khi producer muốn gửi cho đến khi offer thành công, kể cả retry/backoff; **không gọi đó là queue wait**.
- **Queue wait**: `System.nanoTime()` khi worker vừa lấy item trừ timestamp ngay trước offer thành công; đây là **ước lượng sát ranh giới enqueue** bằng API công khai.

Worker ghi kết quả vào concurrent collection, **không cập nhật chung một `HashMap` mutable** trong lúc xử lý. Sau khi tất cả worker kết thúc, coordinator dùng Stream API đếm các nhánh và tính tổng.

### 10.1. Chương trình hoàn chỉnh: `BoundedQueueTimingDemo.java`

~~~java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.stream.Collectors;

public class BoundedQueueTimingDemo {
    private static final int WORKERS = 2;
    private static final int QUEUE_CAPACITY = 3;

    enum Outcome { ACCEPTED, FILTERED, INVALID }

    record Event(int id, String sku, long amount) {}
    record Ticket(Event event, long offeredAtNanos) {}
    record Done(
        Event event, Outcome outcome,
        long queueWaitNanos, long serviceNanos
    ) {}

    static Outcome classify(Event e) {
        if (e.sku() == null || e.amount() <= 0L) {
            return Outcome.INVALID;
        }
        if ("SKIP".equals(e.sku())) {
            return Outcome.FILTERED;
        }
        return Set.of("A", "B", "C").contains(e.sku())
            ? Outcome.ACCEPTED : Outcome.INVALID;
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        List<Event> source = List.of(
            new Event(1, "A", 100),
            new Event(2, "B", 200),
            new Event(3, "A", 300),
            new Event(4, "SKIP", 400),
            new Event(5, "A", -50),
            new Event(6, "B", 150),
            new Event(7, "B", 50),
            new Event(8, "SKIP", 10),
            new Event(9, "C", 500),
            new Event(10, "A", 75),
            new Event(11, "C", 0),
            new Event(12, "C", 25)
        );

        BlockingQueue<Ticket> queue =
            new ArrayBlockingQueue<>(QUEUE_CAPACITY);
        ConcurrentLinkedQueue<Done> done =
            new ConcurrentLinkedQueue<>();
        ConcurrentLinkedQueue<Long> admissionElapsed =
            new ConcurrentLinkedQueue<>();
        AtomicInteger offerRetries = new AtomicInteger();
        AtomicInteger started = new AtomicInteger();
        AtomicInteger maxObservedDepth = new AtomicInteger();

        ExecutorService pool =
            Executors.newFixedThreadPool(WORKERS);
        List<Future<?>> workerFutures = new ArrayList<>();
        try {
            for (int worker = 0; worker < WORKERS; worker++) {
                workerFutures.add(pool.submit(() -> {
                    try {
                        while (true) {
                            Ticket ticket = queue.take();
                            if (ticket.event() == null) {
                                return; // Mot poison pill moi worker.
                            }

                            long serviceStart =
                                System.nanoTime();
                            long queueWait = Math.max(
                                0L, serviceStart
                                    - ticket.offeredAtNanos());
                            started.incrementAndGet();

                            Outcome outcome =
                                classify(ticket.event());

                            // Chi de minh hoa tai: KHONG benchmark.
                            Thread.sleep(12L);

                            long serviceTime = Math.max(
                                0L, System.nanoTime()
                                    - serviceStart);
                            done.add(new Done(
                                ticket.event(), outcome,
                                queueWait, serviceTime));
                        }
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    }
                }));
            }

            for (Event event : source) {
                long admissionStart = System.nanoTime();
                while (true) {
                    long nearEnqueue = System.nanoTime();
                    Ticket ticket =
                        new Ticket(event, nearEnqueue);
                    if (queue.offer(ticket)) {
                        admissionElapsed.add(Math.max(
                            0L, System.nanoTime()
                                - admissionStart));
                        // size() chi la mot mau trong he concurrent.
                        int observed = queue.size();
                        maxObservedDepth.updateAndGet(
                            old -> Math.max(old, observed));
                        break;
                    }
                    offerRetries.incrementAndGet();
                    Thread.sleep(1L); // Demo backoff.
                }
            }

            // Poison duoc enqueue SAU tat ca event that:
            // FIFO queue se cho worker lay het event truoc.
            for (int i = 0; i < WORKERS; i++) {
                queue.put(new Ticket(null, 0L));
            }

            pool.shutdown();
            if (!pool.awaitTermination(
                    10L, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "WORKER_TIMEOUT");
            }
            // Khong duoc nuot exception tu submit().
            for (Future<?> future : workerFutures) {
                future.get();
            }
        } finally {
            // Neu mot thao tac loi, bao dam worker duoc ngat.
            pool.shutdownNow();
        }

        List<Done> completed = List.copyOf(done);
        long accepted = completed.stream()
            .filter(d -> d.outcome() == Outcome.ACCEPTED)
            .count();
        long filtered = completed.stream()
            .filter(d -> d.outcome() == Outcome.FILTERED)
            .count();
        long invalid = completed.stream()
            .filter(d -> d.outcome() == Outcome.INVALID)
            .count();

        long amountTotal = completed.stream()
            .filter(d -> d.outcome() == Outcome.ACCEPTED)
            .mapToLong(d -> d.event().amount())
            .reduce(0L, Math::addExact);

        Set<Integer> ids = completed.stream()
            .map(d -> d.event().id())
            .collect(Collectors.toSet());

        long[] sortedQueueWaits = completed.stream()
            .mapToLong(Done::queueWaitNanos)
            .sorted()
            .toArray();
        if (sortedQueueWaits.length == 0) {
            throw new IllegalStateException(
                "NO_QUEUE_WAIT_SAMPLES");
        }
        long p95QueueWait = sortedQueueWaits[
            (int) Math.ceil(
                0.95 * sortedQueueWaits.length) - 1];
        double meanQueueWait = completed.stream()
            .mapToLong(Done::queueWaitNanos)
            .average().orElse(0.0);
        double meanService = completed.stream()
            .mapToLong(Done::serviceNanos)
            .average().orElse(0.0);
        long maxAdmissionElapsed =
            admissionElapsed.stream()
                .mapToLong(Long::longValue)
                .max().orElse(0L);

        if (admissionElapsed.size() != source.size()
            || started.get() != source.size()
            || completed.size() != source.size()
            || ids.size() != source.size()
            || accepted != 8L || filtered != 2L
            || invalid != 2L || amountTotal != 1_400L
            || accepted + filtered + invalid != source.size()
            || queue.size() != 0
            || maxObservedDepth.get() > QUEUE_CAPACITY) {
            throw new IllegalStateException(
                "RECONCILIATION_FAILED");
        }

        System.out.printf(Locale.ROOT,
            "admitted=%d started=%d completed=%d"
                + " accepted=%d filtered=%d invalid=%d"
                + " amountTotal=%d queueDepthAtEnd=%d%n",
            admissionElapsed.size(), started.get(),
            completed.size(), accepted, filtered, invalid,
            amountTotal, queue.size());

        System.out.printf(Locale.ROOT,
            "meanQueueWaitMs=%.3f p95QueueWaitMs=%.3f"
                + " meanServiceMs=%.3f"
                + " maxAdmissionElapsedMs=%.3f"
                + " failedOfferAttempts=%d"
                + " maxObservedDepth=%d%n",
            meanQueueWait / 1_000_000.0,
            p95QueueWait / 1_000_000.0,
            meanService / 1_000_000.0,
            maxAdmissionElapsed / 1_000_000.0,
            offerRetries.get(), maxObservedDepth.get());
        System.out.println("reconciliation=PASS");
    }
}
~~~

Chạy:

~~~bash
javac BoundedQueueTimingDemo.java
java BoundedQueueTimingDemo
~~~

Đầu ra **ổn định về số liệu nghiệp vụ**:

~~~text
admitted=12 started=12 completed=12 accepted=8 filtered=2 invalid=2 amountTotal=1400 queueDepthAtEnd=0
meanQueueWaitMs=<thay đổi theo máy> p95QueueWaitMs=<thay đổi theo máy> meanServiceMs=<thay đổi theo máy> maxAdmissionElapsedMs=<thay đổi theo máy> failedOfferAttempts=<thay đổi theo máy> maxObservedDepth=<0..3>
reconciliation=PASS
~~~

Các giá trị trong dấu `<...>` là **placeholder minh họa**, không phải chuỗi thật chương trình in ra. Chương trình sẽ in số thập phân/ nguyên tương ứng; **không thể dự đoán chính xác p95, số lần `offer` thất bại hay peak depth trong một lần chạy concurrent**.

### 10.2. Tại sao ví dụ dùng `offer()` thay vì `put()`?

Vì `offer()` không chặn cho phép producer:

1. Lấy mốc thời gian ngay trước lần thử.
2. Nếu không có slot, **không enqueue**, ghi số lần phải thử lại và chờ backoff.
3. Nếu được nhận, lưu timestamp trên `Ticket` **chỉ của lần thành công**.
4. Worker đo duration từ mốc gần enqueue thành công đến lúc bắt đầu service.

Thiết kế này tách rõ **admission elapsed** và **queue wait** nhưng có chi phí polling/backoff. Trong production, có thể dùng timed `offer`, semaphore, admission controller hoặc instrumentation tích hợp trong executor; **không khuyến nghị dùng vòng `sleep(1)` làm giải pháp phổ quát**.

### 10.3. Tại sao vẫn cần nhìn `queue.size()` thận trọng?

Đây là một `BlockingQueue` thực sự concurrent. `size()` được gọi **sau** `offer` có thể thấy item đã được worker lấy ra. `maxObservedDepth` chỉ là **đỉnh trong những mẫu quan sát**, có thể thấp hơn đỉnh thực tế giữa các lần sample.

Nếu cần biết độ dài queue được duy trì chính xác theo timeline, phải đo event `enqueue/dequeue` cùng một cơ chế state/counter được đồng bộ và giải thích được thời điểm đo. Một metric counter tự xây cũng dễ sai nếu:

- Tăng counter trước khi enqueue thành công.
- Quên giảm khi cancel/reject/drop.
- Consumer lấy item rồi exception trước khi giảm.
- Retry cùng item nhưng không có identity/dedup rõ ràng.

**Đừng thay một hàng đợi thread-safe bằng một counter đo sai rồi coi counter là sự thật.**

### 10.4. Vì sao dùng `done` thay vì một `Map` kết quả dùng chung?

`ConcurrentLinkedQueue<Done>` được dùng để thu **mỗi kết quả riêng biệt**, rồi tính tổng **sau** khi mọi worker kết thúc. Điều đó giúp tránh shared mutable accumulator trong ví dụ. Tuy vậy, giữ mọi kết quả trong RAM không phù hợp với luồng vô hạn: production thường ghi metric vào **histogram/aggregator giới hạn tài nguyên** và output theo giao thức sink bền vững.

`Thread.sleep(12)` chỉ tạo tải giả để dễ quan sát queue; nó **không đo năng lực CPU** hoặc đánh giá throughput thực của một phép biến đổi Collections/Stream API.

### 10.5. Tại sao kiểm tra ID của 12 event?

Trong ví dụ, mỗi event có ID riêng. Đối soát:

~~~text
admitted = started = completed = 12
accepted + filtered + invalid = 12
uniqueCompletedIds = 12
~~~

giúp phát hiện mất phần tử do lỗi điều phối trong demo. Nhưng **không tự chứng minh exactly-once sau restart**. Khi nguồn có replay, ID namespace/retention và sink idempotency vẫn phải được thiết kế theo hợp đồng nghiệp vụ.

## 11. Dữ liệu nào nên được đo, tại lớp nào?

| Lớp | Ví dụ metric | Câu hỏi trả lời được |
| --- | --- | --- |
| Nguồn/broker | Publish rate, consumer lag, oldest unacked age | Consumer có theo kịp nguồn không? |
| Rate limiter/admission | Offered, admitted, rejected, blocked duration | Tải bị chặn **trước queue** bao nhiêu? |
| Queue trong JVM | Depth, capacity, time-weighted mean, oldest waiting | Công việc đã vào queue đang tồn bao lâu? |
| Worker | Busy/idle threads, service histogram, timeouts | Worker đang bận vì xử lý gì? |
| Keyed state/window | Key count, state bytes, pending gaps, watermark lag | Nghẽn do thứ tự/late event hay tài nguyên? |
| Fan-in/aggregation | Missing partitions, merge duration, partial queue | Kết quả cuối đang chờ task nào? |
| Sink | Commit latency, failures, in-flight writes, throttling | Downstream có tạo backpressure không? |
| End-to-end | Source-to-commit latency, output freshness, reconciliation | Người dùng nhận kết quả đúng, đủ và đúng hạn chưa? |

### 11.1. Định nghĩa nhãn metric trước khi thu thập

Một cấu trúc metric dễ sử dụng:

~~~text
data_processing_queue_depth{stage="decode",partition="p0"}
data_processing_queue_capacity{stage="decode",partition="p0"}
data_processing_queue_wait_seconds_bucket{stage="decode",le="0.1"}
data_processing_queue_oldest_age_seconds{stage="decode"}
data_processing_admission_retries_total{stage="decode"}
data_processing_worker_busy{stage="decode"}
data_processing_pipeline_completed_total{result="accepted"}
~~~

Đây là **tên metric gợi ý**, không phải API bắt buộc hay bộ metric mặc định của một framework. Cần thống nhất **đơn vị**, quan hệ với source/sink và ý nghĩa nhãn trước khi đưa lên dashboard.

Không nên gắn `eventId`, `userId`, đường dẫn file cụ thể hay ID khách hàng làm nhãn metric: cardinality cao có thể làm chính **hệ thống quan sát** quá tải và bộc lộ thông tin không cần thiết.

### 11.2. Metric cần có đơn vị và kiểu dữ liệu rõ

Ví dụ:

- `queue_depth`: **gauge**, đơn vị items.
- `queue_bytes`: **gauge**, đơn vị bytes nếu đo được.
- `admitted_total`: **counter**, đơn vị event.
- `queue_wait_seconds`: **histogram/summary** theo giây.
- `oldest_queued_age_seconds`: **gauge** theo giây.
- `service_seconds`: histogram; không gộp trực tiếp vào queue wait.
- `watermark_lag_seconds`: theo ngữ nghĩa event time của nguồn/engine.

Với histogram, bucket boundaries phải hợp với SLO. Nếu SLO hàng đợi là 200 ms nhưng buckets chỉ có 1s, 10s, 60s, sẽ khó phân tích ngưỡng 200 ms chính xác.

### 11.3. Thu thập trace một số event

Một trace nên cho phép xem:

~~~text
event E-032
  queue(decode)  : enqueue → start: 12 ms
  parse+validate:                   4 ms
  queue(state)  : enqueue → start: 81 ms
  state update  :                   3 ms
  queue(sink)   : enqueue → start:  2 ms
  sink commit   :                  37 ms
~~~

Trace sampling có thể giúp tìm stage chậm, nhưng phải tôn trọng dữ liệu nhạy cảm và giới hạn tác động của instrumentation lên workload. **Trace từng event không thay thế histogram toàn bộ phân bố**, đặc biệt nếu sampling không đại diện cho các sự kiện có độ trễ cao.

## 12. Từ quan sát sang điều tiết tải và backpressure

Độ dài hàng đợi và queue wait là **tín hiệu điều khiển**, không chỉ số để trình bày trên dashboard. Nhưng hành động điều khiển phải xuất phát từ **nguyên nhân**.

### 12.1. Ba chế độ vận hành điển hình

| Trạng thái quan sát | Diễn giải khả dĩ | Hành động cần đánh giá |
| --- | --- | --- |
| Depth và wait thấp, throughput ổn định | Consumer theo kịp nguồn | Duy trì, kiểm tra xu hướng |
| Depth tăng liên tục, wait/oldest age tăng | Tốc độ nhập vượt tốc độ lấy việc hoặc một chặng bị nghẽn | Backpressure, tăng năng lực đúng chỗ, giảm tải được phép |
| Depth thấp nhưng admission wait cao | Producer bị chặn trước queue hoặc có giới hạn permit | Xem rate limiter, semaphore, capacity, policy admission |
| Depth thấp nhưng service p99 cao | Nhiều item đang xử lý/in-flight lâu | Xem I/O, khóa, GC, sink, hot key |
| Depth gần capacity, rejection tăng | Bounded queue đang bảo vệ bộ nhớ | Điều tiết nguồn, retry có backoff, chính sách reject minh bạch |
| Depth cao nhưng oldest age thấp | Có burst lớn mới đến, consumer có thể theo kịp | Quan sát xu hướng trước khi tăng tài nguyên |
| Depth ít nhưng oldest age rất cao | Item bị kẹt, starvation hoặc head-of-line | Kiểm tra key/priority, stuck task, fairness |
| Queue wait không có mẫu mới, oldest age tăng | Consumer có thể ngừng dequeue hoàn toàn | Alert riêng về tiến độ/age |

**Không tăng số worker theo phản xạ**. Nếu nguyên nhân là database sink đã đạt giới hạn kết nối hoặc quota, thêm worker có thể làm sink nghẽn nặng hơn và tăng retry.

### 12.2. Một mô hình cân bằng lưu lượng

Với một queue, bỏ qua cancel/drop và cùng phạm vi identity:

\[
Q(t_2)-Q(t_1)=
N_{\mathrm{enqueued}}[t_1,t_2]-
N_{\mathrm{dequeued}}[t_1,t_2]
\]

Khi tính cả vùng worker đang xử lý:

\[
\Delta InFlight=
N_{\mathrm{started}}-N_{\mathrm{completed}}
\]

Tốc độ đến trung bình \(\lambda\) lớn hơn năng lực rời queue \(\mu\) trong thời gian dài sẽ làm backlog tăng khi không có giới hạn:

\[
\frac{\Delta Q}{\Delta t}\approx \lambda-\mu
\]

Các biểu thức là **mô hình đơn giản**. Trong ứng dụng có retry, priority, broadcast, fan-out, join, batch và drop, một input có thể tạo 0, 1 hoặc nhiều đơn vị công việc downstream. Khi ấy cần đo **identity/volume tại từng ranh giới** thay vì lấy phép trừ một cách máy móc.

### 12.3. Hàng đợi hữu hạn bảo vệ bộ nhớ

Một queue không giới hạn capacity có thể khiến producer tiếp tục đẩy dữ liệu khi consumer chậm, làm:

- Bộ nhớ sống tăng.
- GC pause tăng.
- Thời gian chờ đuôi dài.
- Crash vì OOM khi downstream đang gặp lỗi tạm thời.

Với queue hữu hạn:

~~~text
capacity = 1000 event
producer offer()
  success: event được nhận, bắt đầu tính queue wait
  failure: event CHƯA được nhận, phải backpressure/retry/reject
~~~

**Capacity là chính sách an toàn tài nguyên, không phải bảo đảm throughput.** Nếu tăng capacity từ 1.000 lên 100.000 event trong khi service rate không đổi, backlog có thể tồn tại lâu hơn nhưng lỗi queue đầy được trì hoãn; latency của event mới có thể trở nên xấu hơn.

Nếu payload kích thước không đều, cần thêm **byte budget** hoặc quota theo nguồn/tenant; `ArrayBlockingQueue<>(1000)` chỉ giới hạn **số item**, không tự giới hạn tổng bytes của các object được tham chiếu.

### 12.4. Backpressure end-to-end

~~~mermaid
flowchart TD
    S["Nguồn tạo dữ liệu"] --> R["Admission / rate limit"]
    R --> Q["Bounded queue"]
    Q --> W["Worker"]
    W --> K["State / join / aggregate"]
    K --> O["Sink"]
    O -->|Chậm| K
    K -->|Giảm nhu cầu nhận| W
    W -->|Giảm dequeue| Q
    Q -->|Đầy: chặn / NACK / quota| R
    R -->|Pause / giảm tốc| S
~~~

Hệ thống phải quy định rõ **nguồn có thể bị tạm dừng hay không**:

- Nếu broker giữ dữ liệu bền vững, consumer có thể pause để backlog nằm tại broker, nhưng cần theo dõi retention và consumer lag.
- Nếu HTTP client gửi trực tiếp, có thể trả mã quá tải có chủ đích và quy tắc retry/backoff.
- Nếu thiết bị không thể gửi lại, reject/drop có thể đồng nghĩa **mất dữ liệu**; cần buffer bền vững hoặc giao thức nhận phù hợp.
- Nếu một phép tính giữ state theo khóa, chuyển việc sang worker khác không được phá ordering hoặc state ownership.

## 13. Phân tích ngưỡng và SLO mà không đánh tráo kết quả

Một nhóm có thể đặt **SLO minh họa** cho stage xử lý đơn hàng:

~~~text
SLO: 99% event được admit bắt đầu xử lý trong 200 ms
SLO: 99.9% event accepted có sink commit dưới 3 giây
Alert: oldestQueuedAge > 5 giây trong 2 phút
Alert: admission rejection > 0 đối với luồng không được mất
~~~

**Các ngưỡng trên chỉ là ví dụ**, không phải khuyến nghị áp dụng mặc định cho DATA_PROCESSING. Ngưỡng phải được chọn từ nhu cầu nghiệp vụ, mức biến thiên tải và khả năng phục hồi của nguồn.

### 13.1. Khi SLO là p99 queue wait

Phải trả lời:

1. **Quần thể đo** là item admitted hay tất cả attempt?
2. Đo từ **enqueue thành công** đến **start service** hay từ source arrival?
3. Có tính retry/redelivery thành **mẫu riêng** không?
4. Trong khoảng nào tính p99, với bao nhiêu mẫu?
5. Mọi partition có trọng số đúng theo traffic không?
6. Khi consumer đứng yên không có mẫu mới, alert nào bắt được?
7. Có báo riêng **reject/drop/timeout** để không che giấu workload đã mất không?

### 13.2. Khi nào dùng tuổi item lâu nhất?

`oldestQueuedAge` đặc biệt hữu ích cho:

- Phát hiện sự kiện kẹt lâu nhưng số lượng backlog nhỏ.
- Batch có ít công việc lớn xen nhiều công việc ngắn.
- Partition/key bị starvation.
- Hệ thống consumer không còn dequeue nhưng latency histogram dừng có mẫu.

Tuổi item chờ không nên được tính từ **event time** nếu mục tiêu là thời gian nằm trong queue: một sự kiện xảy ra hôm qua nhưng **vừa được enqueue** có queue age gần 0 dù event-time lag rất cao.

### 13.3. Tránh alert dao động theo từng mẫu

Nếu `queueDepth` nhảy từ 5 lên 100 trong 10 ms rồi tự giảm, alert theo **một sample** có thể gây nhiễu. Ngược lại, chờ đến khi `depth` duy trì 100 trong 10 phút có thể quá chậm cho SLO 200 ms.

Một chiến lược có thể kết hợp:

- **Rate of backlog growth** trong khoảng ngắn.
- **Oldest age** để bắt sự kiện bị kẹt.
- **p95/p99 wait** từ histogram đủ số mẫu.
- **Sustained capacity utilization** và admission blocking.
- **Rejection/timeout/error rate** như chỉ số bảo vệ tính đầy đủ.

Không kết luận “không cần alert” khi source không có dữ liệu; thiếu tín hiệu phải phân biệt với trạng thái lành mạnh.

## 14. Những nguyên nhân làm queue depth cao nhưng cách xử lý khác nhau

### 14.1. Consumer CPU-bound

Dấu hiệu có thể là:

- CPU busy gần năng lực cấp phát.
- Service time tương đối ổn định, queue wait tăng.
- Queue nhiều, in-flight bằng số worker khả dụng.
- Không có tỷ lệ I/O wait vượt trội.

Có thể đánh giá tối ưu parse/validate/aggregate, giảm cấp phát không cần thiết, tăng worker/partition **khi có CPU và memory bandwidth**. Nhưng kiểm chứng tính đúng của concurrency trước khi tăng song song, nhất là shared state và dedup.

### 14.2. Consumer I/O-bound hoặc sink chậm

Dấu hiệu:

- Worker dành nhiều thời gian chờ DB, object storage hoặc API.
- Sink commit latency tăng cùng queue depth phía trước.
- Thêm worker làm tăng error/timeout tại sink.

Biện pháp có thể là batching writes, giới hạn kết nối, thay đổi mức song song cho sink, dùng async I/O có giới hạn in-flight hoặc cải thiện phía downstream. **Không tăng worker vô hạn** khi sink không có khả năng nhận thêm.

### 14.3. Hot key và thứ tự theo khóa

Giả sử 90% event có cùng `customerId`, trong khi 10% còn lại phân đều nhiều khóa. Nếu event của một key phải được áp dụng theo sequence, một owner có thể thành nút nghẽn.

~~~text
Worker P0: key HOT  → queueAge cao
Worker P1: key A,B  → rảnh
Worker P2: key C,D  → rảnh
~~~

Tăng tổng số worker nhưng giữ toàn bộ HOT key trên một worker **không làm biến mất ràng buộc thứ tự**. Có thể:

- Song song hóa các phần stateless trước keyed state.
- Dùng partial aggregation nếu phép toán và dedup cho phép.
- Tối ưu state store hoặc chiến lược batch theo khóa.
- Đổi mô hình nghiệp vụ chỉ khi chứng minh kết quả tương đương.

Không tự chia `SET/UPDATE/DELETE` cùng entity qua nhiều worker rồi gộp bằng phép cộng.

### 14.4. Retry storm và dữ liệu lỗi

Nếu một sink luôn trả lỗi tạm thời và producer retry không backoff, queue có thể được lấp bằng **cùng tác vụ được gửi nhiều lần**. Lúc đó:

- `offered_total` tăng nhanh nhưng **unique logical events** không tăng tương ứng.
- `queueDepth` và wait tăng.
- CPU/DB có thể tiêu phí cho replay thay vì công việc mới.
- Khi lỗi phục hồi, sink dễ bị **double counting** nếu thiếu idempotency.

Cần dùng retry budget, exponential backoff với jitter khi phù hợp, DLQ/quarantine cho lỗi không thể retry, và identity/version rõ.

## 15. Batch, streaming và xử lý phân tán: cách quan sát khác nhau

| Vấn đề | Batch hữu hạn | Streaming liên tục | Nhiều worker/cluster |
| --- | --- | --- | --- |
| Phạm vi input | Manifest/file/range đóng | Dòng vô hạn, offset/LSN | Các partition có tiến độ khác nhau |
| Queue depth | Số chunk/task đang chờ | Backlog thay đổi liên tục | Tổng và phân bố theo worker |
| Queue wait | Thời gian từ lúc task vào scheduler đến lúc chạy | Thời gian từ broker/local queue đến start | Cần cùng unit và ranh giới |
| Completion | Đủ task, merge, publish | Theo window/checkpoint/epoch | Barrier/fan-in các partition |
| Độ trễ | Có thể tăng do job straggler | Event lag, watermark lag, output freshness | Network shuffle, hot key, retries |
| Backpressure | Giới hạn chunk/staging | Pause source, bounded state/queue | Quota nguồn, điều tiết remote workers |
| Correctness | Đối soát số input và output | Dedup, replay, late events | Idempotent fan-in, ownership/epoch |

### 15.1. Batch: chờ task lớn khác queue wait của từng event

Trong batch, scheduler có thể giữ **một task đại diện 100.000 event** chờ 30 giây trước khi worker chạy. Nếu báo `queueWait=30s` cho từng event là sai phạm vi khi thực tế chúng chưa được tách thành từng đơn vị xử lý tại ranh giới đó.

Nên phân biệt:

- `task_queue_wait`: thời gian task nằm ở scheduler.
- `event_queue_wait`: nếu event được enqueue riêng và có timestamp tương ứng.
- `batch_processing_duration`: thời gian xử lý batch.
- `job_completion_latency`: từ lúc manifest được chốt đến khi kết quả commit.

Một task backlog=10 có thể đại diện 1.000 hoặc 100 triệu event tùy phân hoạch; cần thêm **estimated records/bytes queued**.

### 15.2. Streaming: thời gian chờ trong queue khác event-time lag

Ví dụ:

~~~text
eventTime=10:00
broker append=10:02
local enqueue=10:07
start processing=10:07:01
~~~

Local queue wait chỉ **1 giây**, nhưng dữ liệu đã **7 phút 1 giây** kể từ event time, do trễ ingest hoặc upstream. Nếu dashboard chỉ hiển thị local wait, người dùng có thể nhầm output là tươi.

Để theo dõi cửa sổ:

- `event_time_lag` và `watermark_lag` cho biết tiến độ dữ liệu theo thời gian nghiệp vụ.
- `queue_wait` cho biết stage cục bộ bị chặn ở đâu.
- `allowed_lateness` quyết định event còn được cập nhật window hay bị loại trễ.
- `state_size` và pending windows cho biết memory impact.

**Không được nâng watermark để “giảm queue”** khi chưa có bảo đảm nguồn; điều đó có thể làm event được chấp nhận trước đây thành `TOO_LATE`, thay đổi kết quả.

### 15.3. Phân tán: aggregate metric phải giữ phân bố

Một cluster có 10 worker:

~~~text
9 worker queueDepth=0
1 worker queueDepth=1000
~~~

Tổng depth=1000, trung bình/worker=100, nhưng **nguyên nhân có thể là hot partition**. Tăng toàn bộ cluster không nhất thiết giúp worker nghẽn.

Dashboard nên có:

- Tổng backlog toàn cụm và tỷ lệ tăng.
- p95/p99 queue wait **gộp từ histogram theo đúng số event**.
- Top partition về `oldest_queued_age`/lag.
- Worker busy/idle, checkpoint state, retries.
- Định danh stage và phiên bản phân hoạch đủ để biết backlog di chuyển sau rebalance.

Không lưu mọi `customerId` vào metric label để tìm hot key; hãy sử dụng **báo cáo top-k được kiểm soát quyền** hoặc sampling an toàn.

## 16. Quan sát mà không phá tính đúng của pipeline

Instrumentation cũng là code chạy trong luồng nghiệp vụ. Nếu đo sai hoặc làm quá nhiều việc ở hot path, nó có thể trở thành nguyên nhân nghẽn.

### 16.1. Không chặn worker để ghi metric chi tiết

Một trường hợp dễ sai:

~~~java
for (Event event : events) {
    process(event);
    remoteMetricsServer.writeFullEventPayload(event);
}
~~~

Việc gửi toàn bộ payload đồng bộ qua mạng sau mỗi event có thể:

- Tăng service time và queue wait của những event phía sau.
- Thêm điểm lỗi mới vào pipeline.
- Lộ dữ liệu nhạy cảm.
- Làm metric phản ánh **chi phí quan sát** thay vì năng lực xử lý nghiệp vụ.

Nên dùng counter/histogram/aggregation **giới hạn chi phí**, xuất định kỳ, lấy mẫu trace có kiểm soát và theo dõi overhead của chính hệ quan sát.

### 16.2. Không đổi phân loại nghiệp vụ vì metric

Nếu tăng concurrency hoặc queue capacity làm được `processed/s` cao hơn, vẫn cần đối soát:

\[
N_{\mathrm{received}}=
N_{\mathrm{accepted}}+
N_{\mathrm{filtered}}+
N_{\mathrm{invalid}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{conflict}}+
N_{\mathrm{pending}}
\]

Tập nhánh phải theo **hợp đồng pipeline thực tế**. Nếu có `rejectedBeforeAdmission` hoặc `sourceDropped`, đừng đưa chúng vào `received/admitted` rồi quên báo; cần một phương trình riêng tại **ranh giới admission**.

Tương tự, `completed=1000` không có nghĩa `committed=1000` nếu còn bản ghi đang chờ sink ACK.

### 16.3. Số thứ tự, retry và checkpoint

Đối với processing state:

- `queueDepth` có thể trở về 0 nhưng vẫn có **pending version gap** đang giữ trong state store.
- Source offset có thể tiến nhưng output sink chưa commit.
- Worker hoàn tất event có thể bị replay sau crash.
- Một sự kiện có thể bị dequeue nhiều lần theo retry semantics nhưng chỉ được phép đóng góp **một lần** vào aggregate.

Metric nên phân biệt **attempt count** và **logical event count**, và hệ thống phải có idempotency/transaction phù hợp.

## 17. Kế hoạch thử tải và kiểm chứng

### 17.1. Xác minh instrumentation trước khi đo năng lực

| Bài kiểm thử | Input/điều kiện | Kết quả phải thấy |
| --- | --- | --- |
| Queue rỗng | Không có event | Depth 0, không tự có wait sample |
| Một event, worker rảnh | Enqueue rồi xử lý ngay | Queue wait nhỏ nhưng không cần đúng 0 ns |
| Producer bị chặn | Bounded queue đầy | Admission elapsed/retries tăng; không tính toàn bộ vào queue wait |
| Worker bị tạm dừng | Event tiếp tục vào queue đến capacity | Depth/oldest age tăng |
| Không có dequeue | Consumer bị kẹt | Histogram queue wait có thể không có mẫu, oldest age vẫn tăng |
| Hai worker với dữ liệu mô phỏng | 8 event, service 4 ms | SumWait=24 ms, avgDepth≈1,412 |
| Một worker với dữ liệu mô phỏng | 8 event, service 4 ms | SumWait=84 ms, avgDepth=2,625 |
| Retry cùng event | Hai lần nhận cùng id | Đếm attempt riêng; kết quả business không bị nhân đôi |
| Tác vụ invalid/filter | Nhiều nhánh | Tổng phân loại khớp input |
| Thay tải burst | Producer gửi nhanh hơn service | Depth và wait thay đổi theo nguyên nhân |
| Giảm tải | Đủ capacity để drain | Depth/oldest age giảm, không bỏ dữ liệu |
| Sink lỗi | Commit chậm/timeout | Queue/in-flight tăng, có backpressure và retry hợp đồng |
| Restart sau dequeue | Chưa commit output | Replay/ack nhất quán, không mất logical event |
| Thay partition/worker | Rebalance keyed state | Không phá ordering, queue instrumentation gắn owner/epoch đúng |

### 17.2. Thử tải bằng nhiều kiểu phân bố

Đừng chỉ dùng một dòng dữ liệu đều:

1. **Steady load:** \(\lambda < \mu\), kiểm tra queue không tăng mãi.
2. **Burst:** tải ngắn vượt \(\mu\), kiểm tra peak depth và recovery.
3. **Sustained overload:** tải duy trì vượt \(\mu\), kiểm tra backpressure/rejection minh bạch.
4. **Heavy-tailed service:** một số event xử lý rất lâu, kiểm tra p99 và oldest age.
5. **Hot key:** phần lớn event cùng khóa cần state order, kiểm tra skew.
6. **Large payload:** số item nhỏ nhưng tổng bytes lớn.
7. **Retry storm:** downstream lỗi, kiểm tra bounded retry/queue.
8. **Idle partition:** watermark/metrics không bị báo sai là khỏe khi không có dữ liệu.

Thu kết quả theo cùng cấu hình JDK, JVM, CPU, GC, queue capacity, worker count và sink. Thử nghiệm nên chạy nhiều lần, đủ thời gian warmup và có giải thích về tác động của load generator.

### 17.3. Điều kiện hoàn thành một phép đo

Một báo cáo benchmark có giá trị phải nêu:

- Workload: số event, payload sizes, tỷ lệ invalid/replay, số key.
- Ranh giới: tính latency từ đâu đến đâu.
- Admission: offered, admitted, rejected và queue retries.
- Throughput: cả admitted, started, completed, committed.
- Distribution: mean, p50, p95, p99, max, oldest age; số mẫu và khoảng đo.
- Resource: queue items/bytes, CPU, memory, GC, contention và network.
- Correctness: source coverage, per-key/window reconciliation, duplicate/failed/pending counts.
- Failure: cách xử lý timeout, retry, crash và liệu sink đã commit.

**Không báo “p99 đạt 100 ms” nếu đã bỏ những yêu cầu không được enqueue**, hoặc nếu mẫu chỉ gồm các yêu cầu đã hoàn thành còn hàng nghìn yêu cầu đang kẹt.

## 18. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ vẽ `queue.size()` hiện tại | Bỏ mất độ dài theo thời gian và đỉnh ngắn | Kết hợp mean/peak/oldest age |
| Lấy trung bình vài gauge không đều | Sai so với time-weighted mean | Tích phân hoặc sample có định nghĩa rõ |
| Đo từ trước `put()` rồi gọi là queue wait | Tính lẫn producer blocking | Tách admission wait và thời gian đã nằm trong queue |
| Dùng `currentTimeMillis()` để đo vài micro giây | Bị ảnh hưởng wall clock và độ phân giải | Dùng `nanoTime` cho elapsed time |
| Dùng event time làm thời điểm enqueue | Nhầm upstream lag với local queue wait | Ghi rõ mốc tạo, nhận, enqueue, start |
| Tin rằng `queueDepth=0` nghĩa hệ rảnh | Có thể tất cả worker đang blocked in-flight | Đo in-flight/service/sink |
| Tin histogram queue wait thấp khi không có dequeue | Không có mẫu mới vì consumer đang kẹt | Theo dõi oldest queued age |
| Trung bình p95 giữa các instance | Sai quantile của toàn bộ event | Gộp histogram/phân bố tương thích |
| Dùng offered rate với Little's Law dù có reject | Sai ranh giới hệ | Dùng admitted/completed và điều kiện ổn định phù hợp |
| Dùng luật Little cho backlog tăng không giới hạn | Kết quả dự báo sai đuôi độ trễ | Nhận diện overload, chặn nguồn và đo xu hướng |
| Tăng queue capacity để ẩn full queue | Kéo dài thời gian chờ và memory retention | Giải quyết service bottleneck/admission |
| Tăng worker khi sink đã quá tải | Timeout/retry bùng lên | Rate limit/batching và giới hạn in-flight |
| Chia hot key ra nhiều worker để giảm wait | Có thể đảo thứ tự state | Giữ per-key order và tối ưu phần stateless |
| Giảm số bản ghi bằng cách drop âm thầm | Báo throughput đẹp nhưng dữ liệu sai | Phân loại, reject có hợp đồng hoặc durable buffer |
| Chỉ đo số event, không đo bytes | Payload lớn gây OOM dù depth nhỏ | Byte budget và payload-size histogram |
| Đặt metric label theo event ID | Bùng cardinality, rò rỉ dữ liệu | Nhãn bounded theo stage/worker/partition |
| Đếm retry attempt như logical unique event | Phóng đại số input hoặc doanh thu | Tách logical ID, dedup và attempt metrics |
| Đo latency mà bỏ tác động của instrumentation | Metric tự gây nghẽn | Sampling/aggregation và đo overhead |
| Chỉ đối soát tổng final | Có thể sai bù trừ theo key/window | Đối soát từng nhánh, key, kỳ và source manifest |

## 19. Tự kiểm tra

### Câu hỏi

1. Phân biệt `queueDepth`, `inFlight` và `broker lag` trong một hệ có worker đã nhận message nhưng chưa commit.
2. Nếu producer bị chặn trong `put()` 100 ms rồi item nằm trong queue 20 ms, thời gian nào là admission wait và thời gian nào là queue wait?
3. Vì sao `System.nanoTime()` phù hợp đo duration trong một JVM hơn `System.currentTimeMillis()`?
4. Với tám giá trị wait `0,3,6,9,12,15,18,21` ms, tính mean và p95 theo nearest rank.
5. Với 8 event trong 32 ms, tổng queue wait 84 ms, hãy tính \(\lambda\), \(\bar W_q\) và \(\bar L_q\).
6. Nếu tăng worker lên hai, tổng wait là 24 ms trong thời gian 17 ms. Mean wait và time-weighted mean depth là bao nhiêu?
7. Vì sao một queue có độ dài hiện tại 0 vẫn có thể có end-to-end latency rất cao?
8. Một consumer không dequeue trong 1 phút. Điều gì xảy ra với histogram wait của item đã dequeue và với oldest queued age?
9. Tại sao không thể lấy trung bình p95 của hai worker làm p95 toàn hệ?
10. Nếu 40% request bị reject, p99 wait của 60% admitted rất nhỏ. Có thể kết luận hệ thống đạt SLO cho mọi request không?
11. Little's Law cần ba đại lượng thuộc cùng phạm vi như thế nào?
12. Khi queue depth liên tục tăng, nên kiểm tra thêm tốc độ nào và có thể kết luận gì về steady state?
13. Vì sao một queue bounded theo số item không đủ bảo vệ heap khi payload có kích thước rất khác nhau?
14. Một hot key tạo backlog ở một worker trong khi các worker khác rảnh. Tại sao chỉ tăng số worker có thể không giúp?
15. Khi sink chậm, vì sao queue wait ở giai đoạn trước cũng có thể tăng theo?
16. Khi `queue.size()` được gọi ngay sau `offer` thành công, vì sao vẫn có thể đọc được 0?
17. Trong ví dụ đo thật, vì sao không assert `meanQueueWaitMs == 10.5` hay `maxObservedDepth == 3`?
18. Phân biệt `event-time lag`, `queue wait` và `output freshness`.
19. Một batch scheduler có 10 task đang chờ, mỗi task chứa 100.000 event. Vì sao không nên mô tả đơn giản là “queue depth 10 event”?
20. Nếu worker crash sau dequeue nhưng trước sink commit, metric completion và chiến lược replay cần điều gì để không mất dữ liệu?

### Gợi ý trả lời

1. `queueDepth` đếm item chưa bắt đầu service tại queue được định nghĩa; `inFlight` là item đã giao cho worker nhưng chưa hoàn tất; broker lag thuộc miền log/broker và có thể khác cả hai.
2. **Admission wait=100 ms**, **queue wait=20 ms**; hai khoảng không được nhập thành một metric tên queue wait.
3. `nanoTime()` dành cho thời lượng đã trôi qua, ít chịu vấn đề điều chỉnh wall clock; chỉ so **hiệu** những mốc có cùng time source.
4. **Mean=10,5 ms**, **p95=21 ms** theo nearest rank với N=8.
5. \(\lambda=8/32=0,25\) event/ms; \(\bar W_q=84/8=10,5\) ms; \(\bar L_q=84/32=2,625\) event.
6. Mean wait=**3 ms**; mean depth=\(24/17\approx1,412\) event.
7. Worker có thể bị block ở service/sink, còn producer bị chặn trước admission, hoặc bottleneck nằm ở queue khác.
8. Histogram của item **đã rời queue** có thể không thêm mẫu, trong khi tuổi item cũ nhất vẫn tăng.
9. Quantile không kết hợp bằng phép trung bình; phải gộp dữ liệu phân bố/histogram hợp lệ với cùng unit/buckets.
10. **Không**. Rejection là một kết quả riêng của offered load, phải đo và đưa vào SLO theo hợp đồng.
11. \(L,\lambda,W\) phải mô tả **cùng vùng hệ**, cùng quần thể công việc, với điều kiện ổn định hoặc cách xử lý biên hữu hạn.
12. Đo admitted arrival rate, dequeue/completion rate và xu hướng \(\Delta Q/\Delta t\). Nếu tải duy trì vượt khả năng service mà không điều tiết, queue không đạt trạng thái ổn định.
13. Một slot có thể giữ object lớn hàng chục MB; cần đo/giới hạn bytes ngoài số item.
14. Khóa có ràng buộc ordering/state ownership; chia tùy ý có thể sai nghiệp vụ. Cần xử lý bottleneck theo key/thiết kế toán tử.
15. Worker trước có thể phải chờ downstream, giảm dequeue rate, tạo backpressure ngược về các queue upstream.
16. Consumer có thể lấy item giữa lúc `offer` thành công và lúc gọi `size()`. Giá trị đó chỉ là mẫu tại thời điểm quan sát.
17. Vì lịch thread, CPU/GC, backoff và thời gian thực thay đổi; chỉ assert những bất biến nghiệp vụ/giới hạn đã được cam kết.
18. Event-time lag đo độ trễ so với thời điểm nghiệp vụ; queue wait đo lúc chờ trong queue cụ thể; output freshness xét mốc dữ liệu đã được công bố đến đâu.
19. Vì đơn vị queue là **task**, không phải event; cần báo cả số task, tổng event/bytes ước lượng và thời gian chờ của mỗi cấp.
20. Cần state/offset/ack và sink commit nhất quán hoặc có replay/idempotency; `completed` không được nhầm với `committed`.

## Ghi nhớ

- **Queue depth cho biết số item đang chờ; queue wait cho biết mỗi item đã được nhận phải chờ bao lâu.** Cần đo cả hai để hiểu nghẽn.
- **Producer admission wait, queue wait, service time và end-to-end latency là những khoảng khác nhau.** Đặt mốc sai có thể làm cả quyết định điều tiết tải sai.
- **Độ dài trung bình theo thời gian** không mặc nhiên bằng trung bình vài mẫu `size()`; p95/p99 cần gộp phân bố đúng, không cộng các phân vị.
- **Little's Law** giúp nối \(\bar L_q,\lambda,\bar W_q\) khi phạm vi và điều kiện phù hợp; trong batch rỗng ở hai đầu có thể đối soát bằng diện tích queue và tổng thời gian chờ.
- **Độ dài nhỏ chưa chắc khỏe**: có thể producer đang bị chặn, worker đang in-flight, oldest event bị kẹt hoặc upstream lag rất lớn.
- **Bounded queue và backpressure bảo vệ tài nguyên**, nhưng phải có chính sách reject/retry/pause phù hợp để không âm thầm làm mất dữ liệu.
- **Batch, streaming và phân tán** có nhiều lớp queue, state và offset; cần giám sát theo stage, key/partition và theo mốc đã commit.
- **Không hy sinh correctness để giảm queue wait**. Hãy đối soát số input, phân loại lỗi, replay, window state, kết quả theo khóa và sink commit trước/sau mọi thay đổi về worker, queue capacity hoặc tốc độ nguồn.

Trong **DATA_PROCESSING**, quan sát đúng hàng đợi là bước nền để điều tiết một pipeline **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** an toàn. Một dashboard hữu ích phải trả lời được: **“Công việc đang chờ ở đâu, đã chờ bao lâu, vì sao chưa được xử lý, và khi điều tiết tải thì dữ liệu lẫn kết quả cuối có còn đúng không?”**
