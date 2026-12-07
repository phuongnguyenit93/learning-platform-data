# Áp lực ngược (backpressure) và truyền tín hiệu nhu cầu

## Mục tiêu bài học

Trong **Dataflow Programming**, dữ liệu di chuyển qua nhiều nút xử lý. Nếu nguồn phát nhanh hơn khả năng xử lý của downstream, dữ liệu sẽ tích tụ trong queue, buffer hoặc vùng nhớ trung gian. Khi backlog tăng liên tục, hệ thống có thể tăng độ trễ, cạn bộ nhớ và cuối cùng mất khả năng phục vụ.

**Backpressure (áp lực ngược)** là cơ chế để downstream thông báo khả năng tiếp nhận cho upstream, giúp điều tiết lượng dữ liệu đang được phát vào pipeline. Một cách phổ biến là **truyền tín hiệu nhu cầu (demand signaling)**: subscriber yêu cầu một số phần tử, publisher chỉ phát trong giới hạn nhu cầu chưa được đáp ứng.

Sau bài học, người học có thể:

- Giải thích vì sao tốc độ producer và consumer cần được phối hợp.
- Phân biệt backpressure, bounded queue, rate limiting và load shedding.
- Mô tả demand theo số phần tử, credit và cửa sổ truyền dữ liệu.
- Hiểu quy tắc request(n), onNext, onError, onComplete và cancel trong Reactive Streams.
- Thiết kế backpressure qua nhiều stage, buffer, fan-out và ranh giới bất đồng bộ.
- Chọn chính sách khi downstream chậm hoặc queue đầy.
- Hiện thực ví dụ Java 17 Flow/SubmissionPublisher và kiểm tra tải, backlog, cancellation.

## 1. Vì sao pipeline cần điều tiết luồng?

Một pipeline đơn giản:

~~~mermaid
flowchart LR
    S["Source<br/>1.000 event/s"] --> P["Transform"]
    P --> Q["Buffer / Queue"]
    Q --> K["Sink<br/>600 event/s"]
~~~

Nếu source phát 1.000 event/giây nhưng sink chỉ xử lý 600 event/giây, trung bình có 400 event/giây chưa được xử lý. Nếu không có cơ chế điều tiết hoặc loại bỏ dữ liệu:

\[
\text{backlog growth} = \lambda_{\text{in}} - \mu_{\text{out}}
\]

Trong ví dụ:

~~~text
λ_in  = 1.000 event/s
μ_out =   600 event/s
growth =  400 event/s

Sau 60 giây:
backlog tăng khoảng 400 × 60 = 24.000 event
~~~

Queue lớn hơn chỉ trì hoãn thời điểm đầy. Nó không sửa được tình trạng nguồn liên tục phát nhanh hơn khả năng tiêu thụ.

### Hậu quả khi không kiểm soát backlog

- **Memory pressure:** queue giữ ngày càng nhiều object và payload.
- **Latency tăng:** event chờ lâu trước khi tới bước xử lý.
- **GC overhead:** nhiều object sống lâu làm tăng áp lực garbage collection.
- **Timeout và retry:** request hết hạn, caller thử lại, tải càng tăng.
- **Failure amplification:** một sink chậm kéo theo nhiều stage phía trước bị nghẽn.
- **Mất dữ liệu:** hệ thống có thể OOM, drop hoặc từ chối event khi không còn tài nguyên.

Backpressure giúp pipeline điều chỉnh tốc độ theo khả năng nhận. Mục tiêu là giữ lượng công việc đang chờ trong giới hạn có thể quản lý, đồng thời bảo toàn dữ liệu theo contract.

## 2. Backpressure, demand và bounded queue

Ba khái niệm liên quan nhưng khác nhau:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| **Bounded queue** | Giới hạn số phần tử hoặc byte có thể chờ | FIFO chứa tối đa 500 token |
| **Backpressure** | Phối hợp tốc độ upstream và downstream | Consumer chậm khiến producer giảm phát |
| **Demand signaling** | Cách biểu diễn khả năng nhận | Subscriber gọi request(32) |

Bounded queue là một giới hạn tài nguyên. Khi queue đầy, nó có thể block producer, reject, drop hoặc ghi ra nơi lưu trữ khác. Backpressure là cơ chế phối hợp để tình trạng đầy không bất ngờ biến thành mất dữ liệu hoặc cạn bộ nhớ.

### Push và pull

**Push-based:** producer chủ động đẩy dữ liệu. Consumer phải tiếp nhận hoặc có buffer để hấp thụ tốc độ đến.

**Pull-based:** consumer chủ động yêu cầu phần tử tiếp theo. Producer chỉ tạo/phát dữ liệu khi có yêu cầu.

~~~mermaid
flowchart LR
    subgraph Push
      P1["Producer"] -->|"đẩy liên tục"| C1["Consumer"]
    end
    subgraph Pull
      C2["Consumer"] -->|"request / pull"| P2["Producer"]
      P2 -->|"phát trong giới hạn demand"| C2
    end
~~~

Reactive Streams vẫn có tín hiệu dữ liệu theo hướng publisher → subscriber (onNext), nhưng subscriber truyền nhu cầu ngược lên bằng request(n). Đây là một giao thức phối hợp push và pull.

### Backpressure không đồng nghĩa với rate limiting

| Cơ chế | Giới hạn theo | Mục đích |
|---|---|---|
| Backpressure | Nhu cầu/khả năng tiếp nhận của downstream | Tránh gửi nhiều hơn mức consumer có thể xử lý |
| Rate limiting | Tốc độ theo thời gian | Ví dụ tối đa 100 request/giây theo quota |
| Concurrency limiting | Số tác vụ đang hoạt động đồng thời | Ví dụ tối đa 20 request in-flight |
| Load shedding | Loại bỏ hoặc từ chối tải khi quá tải | Bảo vệ hệ thống khỏi vượt ngưỡng |
| Buffering | Lưu tạm dữ liệu đến sớm | Hấp thụ burst ngắn |

Các cơ chế có thể phối hợp. Backpressure không tự đảm bảo một dịch vụ tuân thủ quota API theo phút; rate limit cũng không tự đảm bảo queue có giới hạn bộ nhớ.

## 3. Demand signaling bằng số lượng phần tử

Trong Reactive Streams, subscriber gửi demand qua:

~~~java
subscription.request(n);
~~~

`n` là số phần tử subscriber sẵn sàng nhận thêm. Publisher không được phát nhiều onNext hơn tổng demand chưa được đáp ứng.

Ví dụ:

~~~text
Subscriber: request(3)
Publisher:  onNext(A)
            onNext(B)
            onNext(C)
            // Hết demand; chưa được phát D.

Subscriber: request(2)
Publisher:  onNext(D)
            onNext(E)
~~~

Demand mới được cộng vào demand còn lại. Nếu subscriber đã yêu cầu 3, nhận 1 phần tử, rồi gọi request(2), tổng demand còn lại trở thành 4.

### Những quy tắc quan trọng

- request(n) phải có n > 0. Giá trị 0 hoặc âm là vi phạm giao thức và dẫn tới onError theo contract.
- Nhu cầu tích lũy được giới hạn để tránh tràn số; Long.MAX_VALUE thường được dùng như biểu diễn demand không giới hạn.
- Publisher chỉ phát onNext trong phạm vi demand đã nhận.
- Các tín hiệu tới một subscriber trên cùng subscription phải được tuần tự hóa; không gọi đồng thời onNext trên cùng subscriber.
- onError và onComplete là tín hiệu kết thúc. Sau một terminal signal, subscription không phát thêm onNext.
- cancel() thông báo subscriber không muốn nhận thêm dữ liệu; publisher nên ngừng phát và giải phóng tài nguyên khi có thể.

Subscriber không gọi request sẽ không tạo demand ban đầu; publisher không được tự ý phát phần tử chỉ vì đã có dữ liệu.

### Demand theo phần tử khác demand theo byte

request(100) có nghĩa là yêu cầu tối đa 100 phần tử, không có nghĩa tối đa 100 KiB. Nếu một phần tử có thể chứa ảnh 20 MiB, demand theo count vẫn có thể tạo áp lực bộ nhớ lớn.

Với payload biến thiên, cần kết hợp:

- Giới hạn kích thước từng phần tử.
- Giới hạn số phần tử in-flight.
- Giới hạn tổng byte buffer hoặc dùng weighted credit.
- Truyền tham chiếu tới object lưu trữ thay vì giữ payload lớn trong RAM, nếu phù hợp.

## 4. Demand được truyền ngược qua pipeline

Một pipeline có nhiều stage:

~~~mermaid
flowchart LR
    S["Source"] --> A["Map"]
    A --> B["Async transform"]
    B --> C["Buffer"]
    C --> D["Subscriber / Sink"]
    D -.->|"request / demand"| C
    C -.->|"điều tiết upstream"| B
    B -.->|"điều tiết upstream"| A
    A -.->|"điều tiết upstream"| S
~~~

Khi sink cần thêm dữ liệu, demand được truyền qua các operator về phía source. Mỗi stage phải tôn trọng demand, số phần tử đang giữ và các buffer/prefetch nội bộ.

### Một stage đồng bộ

Với map đồng bộ một đầu vào tạo một đầu ra:

~~~text
1 input token -> 1 output token
~~~

Một demand cho một output thường tương ứng nhu cầu một input, miễn không có filter, buffer hoặc phép biến đổi thay đổi số lượng.

### Stage làm thay đổi số lượng

| Operator | Quan hệ input/output | Ảnh hưởng tới demand |
|---|---|---|
| map | Một vào, một ra | Gần như truyền demand 1:1 |
| filter | Một vào, có thể không ra | Có thể phải đọc thêm input để đáp ứng một output |
| flatMap | Một input có thể tạo nhiều output bất đồng bộ | Cần quản lý concurrency và demand của inner streams |
| buffer(n) | Gom n input thành một batch | Một output batch tương ứng nhiều input |
| window(n) | Chia luồng thành các nhóm/cửa sổ | Cần quản lý subscription và buffer của từng window |
| take(n) | Chỉ phát tối đa n phần tử | Hủy upstream khi đủ số lượng |
| reduce | Nhiều input tạo một kết quả | Thường phải tiêu thụ đủ nguồn hoặc tới điều kiện kết thúc |

Không thể luôn truyền nguyên số request(n) qua mọi operator. Stage phải chuyển đổi demand theo contract của phép biến đổi.

### Prefetch và async boundary

Một operator bất đồng bộ thường yêu cầu trước một lượng phần tử để giữ worker hoạt động, gọi là **prefetch**. Điều này tăng throughput khi có latency, nhưng tạo thêm buffer và lượng dữ liệu in-flight.

Ví dụ, downstream chỉ cần một kết quả tại thời điểm hiện tại, nhưng async stage đã prefetch 64 phần tử. Hệ thống có thể đang giữ dữ liệu trong:

- Buffer của operator.
- Các tác vụ đang chạy.
- Queue chờ worker.
- Buffer của publisher/subscriber.

Vì vậy, đánh giá backpressure phải tính **toàn bộ các ranh giới buffer**, không chỉ queue nhìn thấy ở cuối pipeline.

## 5. Bounded buffering và chính sách khi quá tải

Buffer hữu hạn hấp thụ burst ngắn. Khi đầy, hệ thống phải có chính sách được định nghĩa rõ.

| Chính sách | Hành vi | Phù hợp khi | Đánh đổi |
|---|---|---|---|
| **Block** | Producer chờ tới khi có slot | Có thể block và cần giữ mọi event | Có thể gây deadlock hoặc giữ worker |
| **Buffer bounded** | Lưu tới giới hạn rồi báo overflow | Muốn hấp thụ burst trong ngân sách | Khi vượt giới hạn phải có xử lý tiếp |
| **Reject / error** | Báo lỗi khi không nhận được | Caller có thể retry hoặc route lỗi | Cần contract rõ về event chưa được nhận |
| **Drop newest** | Bỏ phần tử vừa đến | Dữ liệu mới ít quan trọng khi quá tải | Mất cập nhật mới |
| **Drop oldest** | Loại phần tử cũ nhất | Chỉ quan tâm trạng thái mới | Mất lịch sử chưa xử lý |
| **Keep latest** | Chỉ giữ giá trị mới nhất | Telemetry/state snapshot | Không phù hợp event cần đầy đủ |
| **Spill to disk/broker** | Đưa backlog sang lưu trữ bền | Cần giữ dữ liệu qua burst dài | Tăng I/O, latency, vận hành |

**Unbounded buffer không phải backpressure.** Nó cho phép upstream tiếp tục phát trong khi downstream chậm, khiến backlog tăng cho tới khi cạn tài nguyên.

### Tính dung lượng buffer

Với queue có occupancy ban đầu q0, tốc độ vào λ, tốc độ ra μ gần như ổn định và thời gian quan sát t:

\[
q(t) \approx q_0 + \max(0,\lambda-\mu)t
\]

Nếu queue ban đầu rỗng, source phát 900 event/giây, sink xử lý 750 event/giây trong 20 giây:

~~~text
backlog ≈ (900 - 750) × 20
        = 3.000 event
~~~

Đây là ước lượng đơn giản. Burst, độ trễ theo từng event, retry và biến động consumer có thể làm peak occupancy cao hơn.

Nếu mỗi event trung bình 8 KiB, 3.000 event tương đương khoảng 23,4 MiB payload (chưa tính object overhead, queue node, metadata và bản sao trung gian). Vì vậy cần giới hạn cả count lẫn byte khi payload lớn hoặc biến động.

### Little's Law

Trong hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- L: số phần tử trung bình đang ở trong hệ thống.
- λ: throughput trung bình (phần tử/giây).
- W: thời gian lưu trung bình trong hệ thống (giây).

Nếu pipeline xử lý 500 event/giây và mỗi event ở trong pipeline trung bình 0,4 giây, số event trung bình in-flight xấp xỉ 200. Đây là **giá trị trung bình**, không phải capacity tối đa an toàn; buffer cần xét burst và mức biến động.

## 6. Reactive Streams và Flow API trong Java

Reactive Streams định nghĩa giao thức bất đồng bộ, non-blocking với backpressure. Trong JDK, java.util.concurrent.Flow cung cấp các interface tương ứng:

| Reactive Streams | Java Flow |
|---|---|
| Publisher<T> | Flow.Publisher<T> |
| Subscriber<T> | Flow.Subscriber<T> |
| Subscription | Flow.Subscription |
| Processor<T, R> | Flow.Processor<T, R> |

Một subscriber thường triển khai:

~~~java
public void onSubscribe(Flow.Subscription subscription);
public void onNext(T item);
public void onError(Throwable throwable);
public void onComplete();
~~~

### Java 17: subscriber xử lý từng phần tử rồi mới yêu cầu tiếp

Ví dụ sau dùng SubmissionPublisher với buffer giới hạn và subscriber chỉ yêu cầu một phần tử mỗi lần:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

public class DemandDemo {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch completed = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> publisher =
                 new SubmissionPublisher<>(executor, 2)) {

            publisher.subscribe(new Flow.Subscriber<>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription subscription) {
                    this.subscription = subscription;
                    subscription.request(1); // Demand ban đầu: một phần tử.
                }

                @Override
                public void onNext(Integer item) {
                    System.out.println("Processing " + item);
                    try {
                        Thread.sleep(200); // Mô phỏng consumer chậm.
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        subscription.cancel();
                        completed.countDown();
                        return;
                    }
                    subscription.request(1); // Chỉ yêu cầu tiếp sau khi xử lý.
                }

                @Override
                public void onError(Throwable error) {
                    System.err.println("Stream failed: " + error);
                    completed.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("Stream completed");
                    completed.countDown();
                }
            });

            for (int value = 1; value <= 5; value++) {
                publisher.submit(value);
                System.out.println("Submitted " + value);
            }

            publisher.close();
            completed.await();
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Chạy với Java 17:

~~~text
javac DemandDemo.java
java DemandDemo
~~~

Thứ tự các dòng Submitted và Processing có thể xen kẽ khác nhau. Subscriber không yêu cầu thêm phần tử cho tới khi xử lý xong phần tử hiện tại. Buffer của SubmissionPublisher có giới hạn theo subscriber; khi buffer đầy, submit() có thể chờ cho tới khi có chỗ. Vì thế main thread có thể bị chặn tạm thời khi producer nhanh hơn subscriber.

Ví dụ minh họa demand theo từng phần tử. Trong ứng dụng thực tế có thể yêu cầu theo batch (request(32)) để giảm overhead callback, nhưng cần cân bằng throughput với số phần tử in-flight và bộ nhớ.

### request(n) theo batch

~~~java
subscription.request(32);
~~~

Subscriber báo rằng có thể nhận tối đa 32 phần tử bổ sung. Khi đã nhận và xử lý đủ, nó có thể yêu cầu thêm 32. Batch demand thường cải thiện throughput, nhưng không có nghĩa publisher phải phát đúng 32 phần tử ngay lập tức; publisher có thể phát ít hơn nếu chưa có dữ liệu hoặc đã hoàn tất.

### Cancellation

~~~java
subscription.cancel();
~~~

Cancellation thông báo subscriber không còn quan tâm dữ liệu. Publisher nên ngừng gửi cho subscriber đó và giải phóng tài nguyên khi có thể. Hủy subscription không tự động rollback side effect đã thực hiện, cũng không nhất thiết hủy các tác vụ ngoài publisher đã khởi chạy.

## 7. Reactor: điều tiết demand và giới hạn prefetch

Project Reactor cung cấp các operator để phối hợp demand, prefetch và buffer. Ví dụ:

~~~java
Flux.range(1, 1_000)
    .limitRate(64)
    .publishOn(Schedulers.parallel(), 32)
    .map(this::transform)
    .subscribe(this::store);
~~~

Đây là ví dụ cấu trúc; transform và store là các hàm của ứng dụng. limitRate(64) chia demand thành các đợt nhỏ để giới hạn lượng yêu cầu upstream outstanding. publishOn(..., 32) tạo async boundary với prefetch được chỉ định cho operator đó.

limitRate không phải quota theo giây và không giới hạn toàn bộ memory của ứng dụng. publishOn có buffer riêng; những operator khác cũng có thể có prefetch hoặc queue nội bộ.

### Các chính sách overflow thường gặp

Với Reactor, một số operator phổ biến:

| Operator | Ý nghĩa |
|---|---|
| onBackpressureBuffer(maxSize) | Buffer phần tử khi downstream chưa tiêu thụ kịp; vượt giới hạn sẽ báo overflow |
| onBackpressureDrop() | Bỏ phần tử đến trong lúc downstream chưa thể nhận theo chính sách operator |
| onBackpressureLatest() | Giữ giá trị mới nhất trong khi downstream chậm |
| onBackpressureError() | Báo lỗi khi phát sinh tình huống vượt khả năng demand |
| limitRate(n) | Chia demand upstream thành các batch nhỏ hơn |

Chọn operator theo ý nghĩa dữ liệu. onBackpressureDrop có thể phù hợp với telemetry không cần mọi mẫu, nhưng không phù hợp với giao dịch cần đối soát. onBackpressureBuffer có giới hạn vẫn cần xử lý overflow; nếu dùng buffer không giới hạn, backlog có thể tăng tới khi cạn bộ nhớ.

## 8. Backpressure qua fan-out và nhiều subscriber

Một publisher có thể phát tới nhiều subscriber:

~~~mermaid
flowchart TD
    P["Publisher"] --> A["Subscriber A<br/>nhanh"]
    P --> B["Subscriber B<br/>chậm"]
    P --> C["Subscriber C<br/>vừa"]
~~~

Mỗi subscriber có demand và tốc độ xử lý riêng. Một publisher multicast cần quy định cách xử lý subscriber chậm:

- **Buffer riêng cho mỗi subscriber:** giữ dữ liệu cho subscriber chậm nhưng tốn bộ nhớ theo số subscriber và backlog.
- **Slowest subscriber controls:** tốc độ phát bị giới hạn theo subscriber chậm nhất.
- **Drop cho subscriber chậm:** bảo vệ các subscriber khác nhưng subscriber đó mất dữ liệu.
- **Disconnect subscriber chậm:** giải phóng tài nguyên, nhưng subscriber phải có khả năng kết nối lại/replay.
- **Durable broker:** lưu dữ liệu theo offset để subscriber tiêu thụ độc lập.

Không nên giả định một subscriber yêu cầu nhiều thì tất cả subscriber khác cũng sẵn sàng. Với nhiều nhánh, demand cần được quản lý theo từng subscription hoặc theo chính sách multicast cụ thể.

### Fan-out và bộ nhớ

Nếu có N subscriber, mỗi subscriber có backlog trung bình B_i phần tử, tổng số phần tử đang chờ có thể gần:

\[
B_{\text{total}} = \sum_{i=1}^{N} B_i
\]

Nếu publisher giữ bản sao payload cho từng subscriber, memory có thể tăng theo số nhánh. Nếu chỉ giữ một payload immutable và các queue lưu tham chiếu, payload chính có thể được chia sẻ, nhưng reference, metadata và vòng đời object vẫn tiêu thụ bộ nhớ.

### Fan-in

Khi nhiều upstream cùng cấp dữ liệu cho một downstream, downstream phải có demand/queue đủ cho tổng tốc độ đầu vào. Nếu ba upstream mỗi bên phát 500 event/giây còn sink chỉ xử lý 900 event/giây:

~~~text
λ_total = 500 + 500 + 500 = 1.500 event/s
μ_sink  = 900 event/s
backlog growth ≈ 600 event/s
~~~

Điều tiết từng upstream có thể phân bổ credit theo trọng số hoặc quota. Nếu chỉ để một nguồn chiếm hết demand, các nguồn khác có thể bị starvation.

## 9. Credit-based flow control trong hệ phân tán

Trong mạng hoặc hệ phân tán, sender và receiver không chia sẻ cùng một call stack. Có thể dùng **credit-based flow control**:

1. Receiver thông báo số slot hoặc byte có thể tiếp nhận.
2. Sender chỉ gửi trong giới hạn credit.
3. Receiver tiêu thụ dữ liệu và giải phóng tài nguyên.
4. Receiver cấp thêm credit.

~~~mermaid
sequenceDiagram
    participant R as Receiver
    participant S as Sender
    R->>S: CREDIT(100)
    S->>R: DATA 1..100
    Note over R: Xử lý và giải phóng buffer
    R->>S: CREDIT(50)
    S->>R: DATA 101..150
~~~

Credit có thể đo bằng số message, byte hoặc slot. Nếu kích thước message thay đổi nhiều, credit theo byte giúp giới hạn bộ nhớ tốt hơn credit theo số message.

### Cửa sổ truyền (sliding window)

Một giao thức có thể cho phép tối đa W message chưa được xác nhận:

~~~text
window size = 4
sent:      1 2 3 4
acknowledged: 1 2
available credits = 2
next send: 5 6
~~~

Khi receiver xác nhận hai message, sender được phép gửi thêm hai message. Cửa sổ lớn tăng throughput trên mạng có latency cao, nhưng cũng tăng số dữ liệu in-flight và bộ nhớ cần thiết.

### Credit phải gắn với đúng phạm vi

Trong môi trường phân tán, cần xác định:

- Credit thuộc connection, partition, stream hay subscriber nào?
- Credit được cấp theo byte, message hay batch?
- Khi reconnect, credit cũ có còn hiệu lực không?
- ACK xác nhận đã nhận, đã xử lý hay đã commit bền vững?
- Sender xử lý duplicate/retry thế nào?
- Nếu receiver crash, buffer đang giữ được khôi phục từ đâu?

Nếu ACK chỉ có nghĩa “đã nhận vào RAM”, sender có thể mất dữ liệu khi receiver crash. Với dữ liệu quan trọng, cần xác định commit boundary và dùng durable log/checkpoint phù hợp.

## 10. Backpressure, concurrency và thứ tự

Giới hạn demand không tự bảo đảm các phần tử được xử lý tuần tự. Một stage có thể nhận 32 phần tử và khởi chạy 32 tác vụ bất đồng bộ. Nếu tác vụ hoàn tất không theo thứ tự đầu vào, kết quả cũng có thể đến downstream không theo thứ tự.

| Điều cần kiểm soát | Cơ chế phù hợp |
|---|---|
| Số phần tử được yêu cầu | Demand request(n) |
| Số tác vụ async đang chạy | Concurrency limit |
| Số phần tử chờ xử lý | Bounded buffer |
| Thứ tự output | Ordered operator/sequence number |
| Tốc độ theo giây | Rate limiter |
| Dữ liệu trùng khi retry | Idempotency/deduplication |
| Tổng bộ nhớ payload | Byte budget/weighted credit |

Ví dụ, demand 100 cho phép publisher phát tối đa 100 phần tử theo giao thức, nhưng nếu mỗi phần tử khởi chạy 10 tác vụ phụ, tổng số lời gọi downstream có thể lớn hơn 100 nếu code không giới hạn concurrency.

### Một công thức ngân sách in-flight

~~~text
in_flight =
    source_prefetch
  + operator_buffers
  + async_tasks
  + sink_queue
  + retry_buffer
~~~

Đây là mô hình ước lượng; một số phần tử có thể được tính ở nhiều vùng nếu tham chiếu được chia sẻ. Khi sizing memory, cần tránh đếm trùng payload nhưng vẫn tính metadata và bản sao thực sự.

## 11. Quan sát và chẩn đoán backpressure

Các chỉ số nên theo dõi:

| Metric | Ý nghĩa |
|---|---|
| requested_total | Tổng demand được yêu cầu |
| emitted_total | Số phần tử publisher đã phát |
| consumed_total | Số phần tử đã xử lý xong |
| in_flight | Phần tử đã phát nhưng chưa hoàn tất xử lý |
| queue_depth | Số phần tử đang chờ |
| queue_capacity | Giới hạn buffer |
| queue_wait_seconds | Thời gian chờ trong buffer |
| processing_seconds | Thời gian xử lý |
| dropped_total | Số phần tử bị drop |
| overflow_total | Số lần buffer vượt giới hạn |
| cancelled_subscriptions | Số subscription bị hủy |
| oldest_pending_age | Tuổi phần tử đang chờ lâu nhất |

Không dùng eventId làm label metric nếu cardinality có thể tăng theo từng event. Dùng các chiều ổn định như stage, operator, subscriber, partition hoặc outcome; chi tiết event nên nằm trong log/tracing.

### Phân biệt các triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Queue luôn đầy | Consumer chậm hơn nguồn hoặc prefetch quá lớn | Đo tốc độ vào/ra, xử lý và buffer |
| Queue rỗng nhưng latency cao | Chờ I/O, scheduler hoặc dependency | Xem trace và thời gian xử lý |
| request thấp | Downstream chưa yêu cầu thêm | Kiểm tra logic subscriber và demand |
| Drop tăng | Overflow policy đang loại dữ liệu | Kiểm tra tốc độ và chính sách nghiệp vụ |
| Một subscriber chậm làm publisher dừng | Multicast bị chi phối bởi nhánh chậm | Xem buffer/demand theo subscriber |
| Memory tăng dù queue nhỏ | Payload đang nằm trong async tasks hoặc buffer khác | Đo toàn bộ in-flight và heap |
| Retry tăng khi sink chậm | Timeout tạo tải lặp | Giới hạn retry, concurrency và timeout |

### Kiểm thử áp lực ngược

1. Làm chậm consumer có kiểm soát và xác nhận source giảm tốc hoặc queue dừng ở giới hạn.
2. Đặt buffer rất nhỏ để kiểm tra hành vi overflow.
3. Tạo burst rồi khôi phục consumer, đo thời gian xả backlog.
4. Hủy subscription giữa luồng và kiểm tra publisher giải phóng tài nguyên.
5. Thêm subscriber nhanh và subscriber chậm để quan sát chính sách fan-out.
6. Tạo payload nhỏ/lớn khác nhau để kiểm tra giới hạn theo byte.
7. Mô phỏng lỗi sink và retry để xác nhận không mất hoặc nhân đôi event.
8. Kiểm tra thứ tự và correlation ID khi nhiều tác vụ xử lý đồng thời.

Không dùng Thread.sleep() làm bằng chứng cho một thứ tự concurrency cố định. Có thể dùng latch, test publisher hoặc scheduler giả lập để điều khiển thời điểm phát và tiêu thụ.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng unbounded buffer để “không mất dữ liệu” | Backlog tăng đến cạn bộ nhớ | Buffer hữu hạn, demand và durable spill |
| Không gọi request(n) | Subscriber không nhận được dữ liệu | Khởi tạo demand và bổ sung sau xử lý |
| Gọi request(Long.MAX_VALUE) ở mọi stage | Gần như bỏ qua demand control | Chọn batch/prefetch có giới hạn |
| Nhầm request count với byte budget | Payload lớn vẫn có thể làm cạn RAM | Weighted credit hoặc giới hạn kích thước |
| Dùng drop cho giao dịch cần đầy đủ | Mất event âm thầm | Reject/backpressure/durable queue |
| Chỉ giới hạn queue cuối | Buffer ở operator/async task vẫn phình | Đo và giới hạn mọi ranh giới |
| Một subscriber chậm làm nghẽn tất cả nhánh | Fan-out thiếu isolation | Buffer/quota hoặc policy riêng cho subscriber |
| Retry không giới hạn khi quá tải | Retry storm và tăng backlog | Retry budget, backoff, jitter, concurrency limit |
| Coi cancel là rollback | Side effect đã xảy ra vẫn còn | Transaction/idempotency/compensation |
| Coi backpressure là rate limit | Vẫn vi phạm quota theo thời gian | Kết hợp token bucket hoặc rate limiter |

## 13. Bài tập vận dụng

### Bài 1 — Tính backlog

Source phát 1.500 event/giây, sink xử lý 1.100 event/giây. Ban đầu queue rỗng. Hãy tính backlog tăng sau 45 giây nếu không có backpressure hoặc drop.

**Gợi ý:** chênh lệch 400 event/giây; backlog tăng khoảng 400 × 45 = 18.000 event.

### Bài 2 — Demand theo batch

Subscriber gọi request(5), nhận 2 phần tử rồi gọi tiếp request(3). Publisher còn có thể phát tối đa bao nhiêu phần tử trước khi cần thêm demand? Giải thích vì sao demand được cộng dồn.

**Gợi ý:** sau 2 phần tử, còn 3; yêu cầu thêm 3 tạo demand tổng 6. Publisher có thể phát thêm tối đa 6 phần tử nếu có dữ liệu và subscription chưa kết thúc.

### Bài 3 — Count và byte

Một subscriber yêu cầu 100 phần tử. Mỗi phần tử có thể từ 1 KiB tới 10 MiB. Vì sao request 100 chưa đủ để bảo đảm bộ nhớ? Đề xuất một contract giới hạn count và byte.

### Bài 4 — Chọn overflow policy

Đề xuất chính sách khi buffer đầy cho: (a) giao dịch thanh toán, (b) telemetry nhiệt độ chỉ cần giá trị mới nhất, (c) log audit phải giữ đủ. Giải thích vì sao drop oldest chỉ phù hợp với một số loại dữ liệu.

### Bài 5 — Fan-out có subscriber chậm

Publisher phát tới ba subscriber, trong đó một subscriber chậm hơn nhiều. So sánh buffer riêng, slowest-subscriber controls, drop và durable broker. Trường hợp nào cần bảo toàn thứ tự cho từng subscriber?

### Bài 6 — Credit-based flow control

Receiver cấp 64 credit, mỗi credit tương ứng một message. Sender gửi 48 message, receiver xử lý và xác nhận 32 message. Hãy tính credit còn lại theo mô hình cửa sổ đơn giản và số message sender có thể gửi thêm. Nếu payload có kích thước biến thiên, nên thay đổi mô hình ra sao?

**Gợi ý:** còn 16 credit chưa dùng; sau khi ACK 32 message, receiver có thể cấp lại 32 credit. Tổng khả năng gửi mới là 48 message nếu credit mới được cộng vào 16 credit còn lại. Với payload biến thiên, dùng byte credit hoặc weighted credit.

### Checklist trước khi đưa pipeline vào production

- Source có nhận được demand hoặc credit từ downstream không?
- Mỗi operator chuyển đổi demand đúng với số lượng input/output của nó không?
- Prefetch, queue và async task có giới hạn không?
- Có giới hạn cả số phần tử lẫn byte khi payload biến thiên không?
- Chính sách queue đầy là block, reject, drop, latest hay spill?
- Policy có phù hợp với ý nghĩa dữ liệu và yêu cầu đối soát không?
- Fan-out có quản lý demand riêng cho từng subscriber không?
- Retry và cancellation có thể tạo duplicate hoặc side effect dở dang không?
- Metrics có theo dõi demand, in-flight, queue depth, latency, overflow và drop không?
- Khi consumer chậm hoặc dừng, pipeline có phục hồi và xả backlog trong thời gian chấp nhận được không?

Backpressure hiệu quả khi **khả năng tiếp nhận được truyền ngược tới nơi phát dữ liệu**, các buffer có giới hạn và mọi stage tuân thủ cùng một contract. Demand signaling, bounded queue, concurrency limit và rate limit giải quyết những phần khác nhau của bài toán; kết hợp đúng giúp pipeline duy trì throughput ổn định, kiểm soát latency và bảo vệ bộ nhớ khi tải thay đổi.
