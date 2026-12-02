# Điều tiết ngược theo nhu cầu (backpressure)

## 1. Vì sao pipeline xử lý dữ liệu cần backpressure?

Trong module **DATA_PROCESSING**, pipeline có thể đọc nguồn từ collection, tệp, JDBC, API hoặc message broker; sau đó chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API, hoặc triển khai dưới dạng batch, streaming và xử lý phân tán. Các công đoạn đó không nhất thiết xử lý với tốc độ bằng nhau.

Giả sử một producer tạo **8.000 sự kiện/giây**, trong khi sink chỉ ghi bền vững **3.000 sự kiện/giây**. Nếu producer cứ đẩy dữ liệu vào bộ nhớ mà không quan tâm sức chứa, lượng sự kiện đang chờ tăng khoảng **5.000/giây**. Một hàng đợi có 50.000 chỗ trống có thể đầy sau khoảng **10 giây** nếu tải duy trì không đổi và bỏ qua các yếu tố khác. Khi đó ứng dụng có thể tăng RAM, tốn thời gian GC, tăng latency, từ chối yêu cầu, thậm chí hết bộ nhớ.

**Backpressure (điều tiết ngược theo nhu cầu)** là cơ chế để thành phần **phía sau** truyền tín hiệu giới hạn khả năng tiếp nhận về **phía trước**, nhằm tránh nhận nhiều dữ liệu hơn mức có thể xử lý hoặc lưu đệm một cách an toàn. Tín hiệu có thể ở dạng **số lượng được yêu cầu (demand/credits)**, số chỗ còn trống, giới hạn tác vụ đang thực thi, trạng thái pause/resume hoặc tốc độ mà nguồn phải tuân thủ.

Điểm cốt lõi: backpressure **không làm sức xử lý sink tăng lên**. Nó giới hạn lượng công việc được đưa vào hệ đang quá tải, phân bố áp lực về phía nguồn hoặc chuyển sang một chiến lược khác có hợp đồng rõ ràng.

### 1.1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện tình huống producer nhanh hơn consumer và dự đoán hậu quả của queue không giới hạn.
2. Phân biệt **backpressure**, **buffering**, **rate limiting**, **throttling**, **load shedding** và **retry**.
3. Mô tả cơ chế demand/credits theo chiều downstream → upstream.
4. Ước lượng giới hạn hàng đợi, số record inflight và ngân sách bộ nhớ khi nhiều worker cùng chạy.
5. Sử dụng Java 17 **`Flow.Publisher`, `Flow.Subscriber`, `Flow.Subscription.request(n)`** và `SubmissionPublisher` một cách có chủ đích.
6. Phân biệt tín hiệu đã xử lý trong RAM với sink đã commit bền vững và source đã checkpoint.
7. Thiết kế backpressure cho file/JDBC batch, API calls, Kafka/event streaming và pipeline phân tán.
8. Đo, kiểm thử và điều chỉnh backpressure khi có dữ liệu lớn, hot key, timeout, retry và sự kiện đến muộn.

### 1.2. Một tình huống cần phân biệt

~~~text
Nguồn sự kiện
  8.000 records/s
        |
        v
Parse + normalize (12.000/s)
        |
        v
Join + aggregate (7.000/s)
        |
        v
Database sink (3.000/s)    <- điểm nghẽn
~~~

Tăng số thread ở bước parse không giúp database xử lý hơn 3.000 record/s; nó có thể chỉ tạo thêm áp lực lên queue. Để hệ thống ổn định lâu dài, cần giảm dòng công việc nhận vào gần khả năng xử lý bền vững, tăng năng lực tại điểm nghẽn, hoặc có chiến lược lưu trữ/chuyển tuyến/loại tải được cho phép.

## 2. Backpressure không phải chỉ là một bộ đệm lớn

| Cơ chế | Vấn đề nó giải quyết | Giới hạn quan trọng |
| --- | --- | --- |
| **Backpressure** | Downstream thông báo mức còn có thể nhận, upstream điều chỉnh gửi | Chỉ có tác dụng nếu tín hiệu lan tới một điểm có thể giảm tốc |
| **Bounded buffering** | Hấp thụ burst ngắn trong giới hạn RAM/disk | Buffer đầy vẫn cần cách xử lý; không tạo thêm throughput |
| **Rate limiting** | Giới hạn tốc độ của producer/client theo quota | Một tốc độ cố định có thể vẫn quá cao khi sink suy yếu |
| **Throttling** | Giảm tốc khi đạt điều kiện tải/quota | Có thể dùng rate limit hoặc backpressure; cần xác định tín hiệu |
| **Load shedding** | Chủ động bỏ/từ chối việc theo độ ưu tiên | Có thể mất dữ liệu/công việc nếu không có hợp đồng |
| **Retry/backoff** | Thử lại lỗi tạm thời | Nếu thiếu hạn mức inflight có thể tạo retry storm |
| **Circuit breaker** | Ngăn gọi đích đang lỗi hoặc quá tải kéo dài | Không tự lưu giữ công việc được hoãn |
| **Spill-to-disk** | Dịch áp lực từ RAM sang lưu trữ ngoài | Cần quota, retention, tính bền vững và recovery |
| **Scale out** | Tăng năng lực bằng cách thêm worker/partition | Không giải quyết database/khóa/hot key có trần thực |

Nếu một producer có thể tạm dừng, backpressure thường là lựa chọn phù hợp hơn drop. Nếu nguồn là thiết bị vật lý không thể dừng, cần **bounded buffer cộng cơ chế overflow**: ghi bền vững, trả lỗi, điều chỉnh tốc độ thiết bị hoặc loại tải theo ưu tiên đã được phê duyệt.

### 2.1. “Push nhanh hơn” có thể làm hệ thống chậm đi

Nhiều task inflight hơn đồng nghĩa tốn bộ nhớ, nhiều context switch, lock contention và request cạnh tranh tại sink. Khi queue quá sâu, **p99 latency** tăng dù throughput trung bình chưa giảm. Trong trường hợp database timeout, việc retry tất cả task cùng lúc có thể làm database quá tải hơn nữa.

**Mục tiêu không phải queue luôn bằng 0.** Một lượng buffering hữu hạn giúp tận dụng burst và che độ trễ ngắn. Mục tiêu là **queue ổn định, latency trong SLO, bộ nhớ trong ngân sách và kết quả không mất/nhân đôi**.

## 3. Backpressure hoạt động theo chiều ngược với dữ liệu

Dữ liệu thường đi từ upstream xuống downstream. Tín hiệu nhu cầu đi ngược lại:

~~~mermaid
flowchart LR
    A["Source / Producer"] -->|"Data events"| B["Parse / Transform"]
    B -->|"Data events"| C["Join / Aggregate"]
    C -->|"Writes"| D["Sink / DB"]
    D -.->|"Capacity / ACK / credits"| C
    C -.->|"Request / pause / credits"| B
    B -.->|"Request / bounded read"| A
~~~

Cơ chế này có thể là:

- **Pull:** consumer chỉ gọi `next()` hoặc truy vấn thêm khi còn dung lượng.
- **Demand/credits:** subscriber yêu cầu `n` phần tử; publisher không gửi `onNext` quá mức demand đã cấp.
- **Queue capacity:** upstream chặn, chờ có chỗ trống hoặc gặp timeout khi queue đầy.
- **Bounded in-flight:** chỉ có tối đa `k` request chưa được phản hồi.
- **Broker coordination:** consumer giảm tốc/pause fetch; broker lưu backlog theo retention/quota.
- **Explicit flow control:** giao thức sử dụng window/credits hoặc feedback tải.

Không phải mọi hệ thống đều có tín hiệu điều tiết lan tới **nguồn vật lý**. Ví dụ Kafka consumer tạm dừng đọc có thể làm **consumer lag tăng**, còn producer Kafka vẫn tiếp tục ghi vào broker. Đó là chuyển backlog về broker thay vì bộ nhớ consumer; cần kiểm tra retention, quota và khả năng bắt kịp.

### 3.1. Chu trình credit-based

~~~text
Subscriber có khả năng nhận 4 phần tử:
    request(4) --------------------> Publisher

Publisher gửi tối đa 4 onNext theo demand:
    onNext(e1), onNext(e2), onNext(e3), onNext(e4)

Subscriber xử lý xong 2 phần tử:
    request(2) --------------------> Publisher

Publisher lại có quyền gửi thêm trong phạm vi demand.
~~~

Trong mô hình yêu cầu phần tử kiểu Reactive Streams/Java Flow, demand là **số lượng được phép phát tới subscriber**; publisher vẫn có thể có **buffer nội bộ hữu hạn**, và subscriber có thể xử lý bất đồng bộ. Đừng coi `request(n)` tự động là bảo đảm **n bản ghi đã ghi bền vững**.

### 3.2. Request không đồng nghĩa acknowledgement nghiệp vụ

- `request(1)` nói: “Tôi cho phép nhận thêm một phần tử”.
- `onNext(event)` nói: “Phần tử đã được chuyển tới subscriber”.
- `sink.commit(event)` nói: “Phần tử đã được sink ghi bền vững theo contract”.
- `checkpoint(sourcePosition)` nói: “Tiến độ nguồn tới vị trí đó đã được xác nhận theo giao thức phục hồi”.

Một subscriber có thể yêu cầu thêm sau khi **xử lý xong trong RAM**, nhưng business side effect ở database vẫn chưa commit. Nếu offset được commit quá sớm, crash có thể làm mất dữ liệu; nếu offset commit muộn và nguồn phát lại, cần idempotency để tránh xử lý trùng.

## 4. Mô hình tốc độ và sự tăng trưởng của hàng đợi

Gọi:

- \(\lambda\): tốc độ trung bình công việc đến (records/s).
- \(\mu\): tốc độ xử lý bền vững (records/s).
- \(Q(t)\): backlog đang chờ tại thời điểm t.

Trong mô hình đơn giản, khi **\(\lambda > \mu\)** và không có điều tiết, backlog tăng gần:

\[
\frac{dQ}{dt} \approx \lambda-\mu.
\]

Nếu \(\lambda=8.000/s\), \(\mu=3.000/s\) và chênh duy trì 10 giây:

\[
\Delta Q \approx (8.000-3.000)\times10=50.000\text{ records}.
\]

Đây là xấp xỉ cho tốc độ ổn định; trong thực tế arrival burst, retries, overhead serialization, GC và thay đổi độ phức tạp record khiến tốc độ không cố định.

### 4.1. Little's Law và độ trễ

Với hệ **ổn định** trong một giai đoạn quan sát, Little's Law:

\[
L = \lambda_{\mathrm{completed}}\times W,
\]

trong đó \(L\) là số công việc trung bình đang ở trong hệ, \(\lambda_{\mathrm{completed}}\) là thông lượng hoàn thành trung bình và \(W\) là thời gian lưu lại trong hệ trung bình.

Nếu thông lượng hoàn thành 1.000 records/s và thời gian end-to-end trung bình 0,4 giây:

\[
L \approx 1.000\times0,4=400\text{ records}.
\]

Đây không phải công thức dự đoán **p99 latency** từ số inflight. Đừng lấy \(W_{\mathrm{p99}}\) thay cho \(W\) trung bình rồi tuyên bố đó là Little's Law chính xác; tail latency cần đo riêng.

### 4.2. Tính ngân sách buffer theo số worker

Với:

- `M_buffers`: ngân sách còn lại cho buffer sau khi trừ state/heap nền và headroom.
- `P`: số batch đang xử lý đồng thời.
- `Q`: số batch có thể chờ trong bounded queue.
- `B`: số bản ghi mỗi batch.
- `s`: bộ nhớ dự phòng trên mỗi record, gồm object và overhead.

Ước lượng:

\[
M_{\mathrm{peakBuffer}}\approx (P+Q)\times B\times s.
\]

Ví dụ `P=4`, `Q=4`, `B=1.000`, `s=8 KiB` tạo ngân sách xấp xỉ **62,5 MiB** dành riêng cho record buffers; chưa tính heap nền, state windows, serialization, network buffer hoặc native memory. Nếu `Q` không giới hạn, tổng bộ nhớ có thể tăng vô hạn dù `B` rất nhỏ.

**Không chỉ giới hạn số bản ghi.** Payload có thể khác nhau từ vài byte tới nhiều MB. Với JSON lớn, nên kết hợp `maxRecords`, `maxSerializedBytes`, `maxWait` và `maxInflight`.

### 4.3. Tín hiệu hàng đợi tăng

Các triệu chứng sớm:

- Queue depth tăng liên tục và không giảm sau burst.
- Thời gian nằm trong queue vượt latency SLO.
- P95/p99 sink latency tăng; request timeout và retry tăng.
- GC pause, heap/RSS hoặc state bytes tăng.
- Consumer lag/watermark lag tăng, checkpoint chậm.
- Thông lượng committed không tăng dù concurrency tăng.

Backpressure nên kích hoạt **trước** khi OOM, không chỉ lúc queue đã đầy 100%.

## 5. Java 17: Flow API và demand

Java 17 có các giao diện `java.util.concurrent.Flow`:

| Thành phần | Nhiệm vụ |
| --- | --- |
| `Flow.Publisher<T>` | Đăng ký subscriber và phát các tín hiệu |
| `Flow.Subscriber<T>` | Nhận `onSubscribe`, `onNext`, `onError`, `onComplete` |
| `Flow.Subscription` | Cho phép `request(n)` hoặc `cancel()` |
| `Flow.Processor<T,R>` | Vừa là subscriber, vừa là publisher để nối stage |
| `SubmissionPublisher<T>` | Một triển khai publisher với buffer và executor |

Flow tuân theo các quy tắc về nhu cầu: `request(n)` với `n > 0` tăng demand; không được phát nhiều `onNext` hơn phần demand được cấp; `request` không hợp lệ có thể kết thúc subscription với lỗi; `cancel` chấm dứt nhu cầu trong subscription.

Lưu ý: `Flow` là giao diện cho giao tiếp bất đồng bộ, **không tự triển khai** database transaction, state snapshot, commit log hoặc exactly-once end-to-end. `Subscriber` phải xác định khi nào công việc được coi là đã xử lý đủ để yêu cầu thêm.

### 5.1. Vì sao request(Long.MAX_VALUE) không phải backpressure tinh chỉnh?

Nếu subscriber gọi `request(Long.MAX_VALUE)`, nó cho phép publisher phát một lượng phần tử cực lớn theo demand. Điều này thuận tiện khi subscriber có thể tiêu thụ không giới hạn về mặt contract, nhưng không áp đặt giới hạn **số phần tử đang xử lý** thông qua demand. Dù một publisher cụ thể vẫn có bounded internal buffer, đừng dựa vào request vô hạn để kiểm soát RAM nếu downstream chậm.

### 5.2. Gọi request(1) sau khi xử lý

Một subscriber có thể bắt đầu với `request(1)` rồi chỉ yêu cầu tiếp khi đã xử lý phần tử trước đó. Đó là một cách giữ demand nhỏ, dễ hiểu cho xử lý tuần tự. Nó **không bảo đảm tổng bộ nhớ toàn pipeline chỉ có một bản ghi**, vì publisher có thể pre-buffer và nhiều stage khác có các queue riêng.

Nếu có \(k\) tác vụ xử lý song song, có thể sử dụng demand/credits kèm semaphore/inflight tracking. Nhưng việc quản lý thứ tự, xử lý lỗi và checkpoint theo partition cần thiết kế riêng, không chỉ đặt `request(k)`.

## 6. Ví dụ Java 17 chạy được: subscriber chậm và buffer hữu hạn

Ví dụ dùng `SubmissionPublisher<Integer>` có buffer nhỏ, subscriber chỉ yêu cầu **một** phần tử sau khi xử lý xong phần trước. Producer gửi từ main thread; subscriber xử lý trên executor riêng. Khi buffer của publisher đầy, `submit` có thể **chờ** thay vì tiếp tục tích dữ liệu vô hạn.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class FlowBackpressureExample {

    public static void main(String[] args) throws Exception {
        ExecutorService delivery = Executors.newFixedThreadPool(1);
        CountDownLatch completed = new CountDownLatch(1);
        AtomicInteger consumed = new AtomicInteger();
        AtomicReference<Throwable> failure =
            new AtomicReference<>();

        try {
            try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>(delivery, 4)) {

                publisher.subscribe(new Flow.Subscriber<>() {
                    private Flow.Subscription subscription;

                    @Override
                    public void onSubscribe(
                            Flow.Subscription value) {
                        subscription = value;
                        subscription.request(1);
                    }

                    @Override
                    public void onNext(Integer value) {
                        try {
                            // Mô phỏng một downstream xử lý chậm.
                            Thread.sleep(25);
                            consumed.incrementAndGet();

                            // Chỉ xin thêm sau khi xử lý xong.
                            subscription.request(1);
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            failure.compareAndSet(null, ex);
                            subscription.cancel();
                            completed.countDown();
                        }
                    }

                    @Override
                    public void onError(Throwable throwable) {
                        failure.compareAndSet(null, throwable);
                        completed.countDown();
                    }

                    @Override
                    public void onComplete() {
                        completed.countDown();
                    }
                });

                long started = System.nanoTime();

                // submit có thể chặn main thread khi buffer
                // của subscriber không còn chỗ trống.
                for (int i = 1; i <= 20; i++) {
                    publisher.submit(i);
                }

                long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
                System.out.println(
                    "Submitting took ms=" + elapsedMs);
            }

            // Publisher đã close; chờ subscriber nhận onComplete
            // sau những phần tử đã được phát trước đó.
            if (!completed.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Subscriber did not complete");
            }

            if (failure.get() != null) {
                throw new IllegalStateException(
                    "Subscriber failed", failure.get());
            }

            System.out.println(consumed.get()); // 20
        } finally {
            delivery.shutdown();
            if (!delivery.awaitTermination(3, TimeUnit.SECONDS)) {
                delivery.shutdownNow();
            }
        }
    }
}
~~~

### 6.1. Vì sao ví dụ này thể hiện backpressure?

- Publisher có **buffer nội bộ hữu hạn**. Tham số `4` là requested maximum buffer capacity; triển khai có thể làm tròn dung lượng thực, không coi đây là giới hạn **RAM tuyệt đối**.
- Subscriber chỉ cấp **một demand** ban đầu, rồi gọi `request(1)` sau mỗi lần xử lý.
- Producer và consumer chạy độc lập; producer không tự tăng vô hạn số sự kiện chưa tiêu thụ.
- Khi subscriber chậm và buffer đã đạt ngưỡng, `SubmissionPublisher.submit` có thể block cho tới khi có chỗ.
- Thời gian `Submitting took` phụ thuộc môi trường và lịch thread, **không có một số mili-giây cố định để kiểm thử**.

Ví dụ dùng `Thread.sleep` chỉ để mô phỏng downstream chậm; đây không phải cách điều tiết trong production. Trong một hệ thật, công đoạn nhận thêm demand nên được nối với **điểm hoàn thành công việc có ý nghĩa**, như kết quả ghi dữ liệu được xác nhận, nhưng vẫn phải bảo vệ commit/checkpoint bền vững riêng.

### 6.2. Điều gì xảy ra với offer?

`SubmissionPublisher` còn có `offer` với cơ chế xử lý khi buffer không còn chỗ. Nó có thể timeout, gọi hàm xử lý drop hoặc cho phép bỏ một số phần tử tùy overload policy; cách này khác `submit` có thể chặn khi đầy.

**Không dùng offer/drop âm thầm cho dữ liệu tài chính**. Nếu được phép loại tải, cần ghi số lượng, lý do, eventId/reasonCode và xác nhận chính sách mất dữ liệu. Với dữ liệu không được mất, nguồn phải tạm dừng hoặc lưu bền vững ở nơi khác khi không thể đẩy thêm.

### 6.3. Những giới hạn của mã

Ví dụ là **in-memory flow control**, chưa có:

- Queue bền vững qua restart.
- Source offset và checkpoint.
- Transaction với database.
- Dedup/idempotency.
- Phân vùng theo key và bảo toàn thứ tự.
- Bảo đảm event không mất khi process bị kill.
- Cơ chế retry/bảo vệ poisoned record.
- Cách đo payload bytes hay state store memory.

Nếu subscriber bị hủy hoặc publisher bị đóng không đúng cách, không thể suy từ `consumed` trong RAM rằng các side effects đã ghi bền vững. Mã có thể phục vụ học tập demand nhưng không nên được dùng trực tiếp để tạo giao dịch thanh toán.

### 6.4. Những chi tiết của Flow cần lưu ý

- Publisher có thể có **nhiều subscriber**: mỗi subscription có demand và buffer riêng; subscriber chậm có thể ảnh hưởng throughput publisher tùy implementation.
- `onNext` không nên gọi một công việc blocking rất dài trên thread phải phục vụ nhiều subscriber nếu làm nghẽn executor.
- `cancel()` không phải lời cam kết đã flush toàn bộ dữ liệu còn chờ.
- `onError` là tín hiệu terminal của subscription; không tiếp tục gửi `onNext` sau khi kết thúc.
- Nếu tự viết một `Publisher`, cần xử lý concurrency, request reentrancy, demand overflow/saturation, null, cancellation, terminal signals và thứ tự tín hiệu đúng contract.
- **Java Stream API thông thường** không đồng nghĩa một reactive stream có demand. `stream().toList()` có thể materialize toàn bộ kết quả và gây áp lực bộ nhớ.

## 7. Java Collections và hàng đợi bounded

Ngoài Flow, Java có các công cụ để đặt hạn mức producer–consumer:

- `ArrayBlockingQueue<T>`: dung lượng cố định; `put` chặn khi đầy và `take` chặn khi rỗng.
- `LinkedBlockingQueue<T>(capacity)`: có thể đặt capacity rõ; **không nên** vô tình dùng constructor không giới hạn hữu ích theo logic ứng dụng.
- `Semaphore`: giới hạn số tác vụ/request inflight.
- `ThreadPoolExecutor` với bounded `BlockingQueue`: kiểm soát thread và queue depth, có rejection policy.
- `ExecutorCompletionService`: giúp thu kết quả của task, nhưng không tự áp đặt hạn mức submit.
- `Flow.Subscription.request(n)`: tín hiệu demand cho publisher tuân theo Flow.

Ví dụ dùng `ArrayBlockingQueue`:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

// Buffer tối đa 100 sự kiện trong JVM.
BlockingQueue<String> queue =
    new ArrayBlockingQueue<>(100);

// Producer: khi đầy, put chặn tới khi có chỗ.
// Đọc/chặn phải chạy ở thread có thể chờ an toàn.
queue.put("event-1");

// Consumer: lấy một sự kiện khỏi queue.
String event = queue.take();
~~~

Đây chỉ là đoạn minh họa, không phải job đầy đủ. `queue.put` chặn producer **trong JVM**, nhưng không tự truyền ngưỡng về thiết bị/broker, không durable và không giải quyết việc consumer crash sau khi `take` nhưng trước khi ghi sink.

### 7.1. Tránh queue không giới hạn trong executor

~~~java
// Thiết kế cần xem xét giới hạn queue:
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
~~~

Đoạn mã giả định import `java.util.concurrent.*`. Với `CallerRunsPolicy`, khi executor và queue đầy, task có thể chạy trên thread gửi task, **làm chậm upstream**. Nhưng nếu source thread là event loop không được phép block, chính sách này có thể gây mất heartbeat hoặc vi phạm latency. Nếu executor đã shutdown, `CallerRunsPolicy` có hành vi bỏ task thay vì chạy; cần thiết kế lifecycle và kiểm tra rõ, không coi đây là giải pháp không mất dữ liệu mặc định.

### 7.2. Khi nào nên dùng offer(timeout)?

~~~java
boolean accepted =
    queue.offer(event, 200, TimeUnit.MILLISECONDS);
if (!accepted) {
    // Không lặng lẽ bỏ event.
    // Tạm dừng nguồn, trả lỗi retryable, hoặc durable spill.
}
~~~

`offer(timeout)` không phải phép biến queue thành kho durable. Nếu `accepted=false`, caller **vẫn sở hữu trách nhiệm** xử lý record và source checkpoint; không commit offset như thể đã thành công.

## 8. Bounded concurrency với semaphore

Khi gọi một API/database bất đồng bộ, cần giới hạn số request đang chờ kết quả, không chỉ giới hạn kích thước batch. Có thể dùng `Semaphore(maxInflight)`:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

Semaphore permits = new Semaphore(8);

// Mã minh họa: phải acquire trước khi phát async request.
if (!permits.tryAcquire(500, TimeUnit.MILLISECONDS)) {
    throw new IllegalStateException(
        "No downstream capacity; retry upstream safely");
}

try {
    CompletableFuture<Void> writeFuture =
        writeToSinkAsync(event); // API giả định của ứng dụng

    // Thả permit khi kết quả async đã được xử lý,
    // kể cả hoàn thành lỗi.
    writeFuture.whenComplete((ignored, failure) -> {
        permits.release();
        // Ghi nhận success/error và checkpoint riêng
        // theo hợp đồng nguồn–sink.
    });
} catch (RuntimeException ex) {
    permits.release();
    throw ex;
}
~~~

Đây là **đoạn thiết kế minh họa**, không phải một chương trình độc lập vì `writeToSinkAsync` và `event` thuộc ứng dụng. Một lần acquire chỉ được release một lần. Phải có timeout/lifecycle cho future treo, xử lý callback lỗi và phân biệt **future complete** với **durable commit**. Nếu asynchronous API trả future đã hoàn thành nhưng sink chỉ đang xếp hàng nội bộ, release permit quá sớm có thể vượt năng lực thật.

### 8.1. Inflight ở nhiều tầng phải được tính tổng

Nếu có 4 worker, mỗi worker phát 8 requests và mỗi request chứa 500 records, có thể có **16.000 record inflight** tại tầng sink, chưa kể source buffer, retry queue và state. Chọn `8` permit không tự tạo giới hạn toàn cụm nếu có nhiều JVM; cần quota/per-node capacity và chiến lược tổng thể.

### 8.2. Little's Law để chọn concurrency ban đầu

Với một sink có latency trung bình 100 ms và throughput mục tiêu 200 request/s, số request inflight trung bình cần thiết gần:

\[
L \approx 200\times0,1=20\ \text{requests}.
\]

Đây là điểm bắt đầu **để đo tải** trong hệ ổn định, không phải bảo đảm nên đặt đúng 20. Cần thử giới hạn 8, 16, 24, 32 và xem throughput committed, p95/p99 latency, queue depth và lỗi. Tăng concurrency quá cao có thể khiến sink bị contention và chậm hơn.

## 9. Backpressure trong pipeline theo lô

Batch là dữ liệu hữu hạn, nhưng vẫn có thể quá lớn để giữ hết trong RAM. Với 10 triệu giao dịch, không nên gọi `Files.readAllLines()` rồi dùng `stream().toList()` mới bắt đầu chia lô.

Các cách thiết kế:

1. Đọc theo **cursor/iterator/fetch size** với bộ nhớ có giới hạn.
2. Chia thành batch theo `maxRecords` và `maxBytes`.
3. Giới hạn batch inflight và queue.
4. Gửi tới sink khi có capacity, không tích vô hạn trong executor.
5. Commit output và checkpoint nguồn sau khi đã xử lý bền vững.
6. Khi sink chậm, **giảm tốc đọc** hoặc pause fetch để áp lực không tiếp tục tăng trong RAM.

### 9.1. JDBC fetch size không bằng write batch size

`Statement.setFetchSize(n)` là gợi ý cho driver khi đọc; hành vi cursor/buffering phụ thuộc database và cấu hình. Nó không tự đặt giới hạn cho batch xử lý hoặc ghi. Một pipeline có thể fetch 500 rows, transform theo batch 1.000 và ghi JDBC theo batch 250 — miễn mọi buffer và concurrency đều có giới hạn.

Với database đang thay đổi, cần snapshot/range có thể tái lập; việc chậm đọc không được làm kết quả snapshot bị chuyển sang một trạng thái nguồn khác nếu hợp đồng yêu cầu tính nhất quán.

### 9.2. Không đồng nhất batch size với backpressure

Tăng batch size có thể giảm round-trip nhưng tăng RAM, thời gian transaction, chi phí retry và latency. Backpressure cần **feedback về năng lực downstream**, không chỉ cài `batchSize=1.000`. Nếu sink còn 0 capacity, batch 1.000 vẫn phải chờ hoặc được lưu bền vững ở nơi an toàn.

### 9.3. Batch retry có thể tạo áp lực thứ cấp

Nếu 100 batch cùng timeout rồi được retry ngay, số requests inflight tăng đột biến. Cần giới hạn **retry concurrency**, exponential backoff có jitter, phân biệt lỗi transient với lỗi dữ liệu vĩnh viễn, và không đưa mọi batch lỗi vào một hàng đợi không giới hạn.

**Backpressure + retry** phải dùng chung ngân sách tài nguyên, không coi retries là “công việc miễn phí” nằm ngoài hạn mức.

## 10. Backpressure với streaming và message broker

Trong streaming, nguồn thường có khả năng phát lại từ một vị trí log. Khi downstream quá tải, consumer có thể giảm tốc đọc; backlog sẽ tăng tại broker hoặc upstream storage thay vì tiếp tục phình to trong RAM của worker.

### 10.1. Ba lớp hàng đợi trong một stream

~~~text
Broker log (retention/quota)
       |
       v
Consumer fetch/poll buffer
       |
       v
Transform/window state + queue
       |
       v
Sink request inflight + DB backlog
~~~

Không có chuyện “bật backpressure ở một queue” là tất cả các lớp còn lại tự ổn định. Cần xem:

- Broker có đủ retention/quota khi consumer đọc chậm không?
- Consumer có fetch buffer hoặc prefetch vẫn tiếp tục giữ dữ liệu không?
- State operator có tích lũy keyed/window state ngoài queue record không?
- Retry queue có nằm ngoài hạn mức hay không?
- Sink có giới hạn connection pool, write batch, transaction và max inflight không?

### 10.2. Kafka consumer: pause/resume và tiến độ commit

Một kiến trúc tham khảo:

~~~text
poll records
  -> enqueue vào buffer bounded theo partition
  -> worker xử lý
  -> sink commit bền vững
  -> cập nhật vị trí liên tục đã hoàn thành
  -> commit offset theo partition
~~~

Khi buffer vượt ngưỡng cao, consumer có thể **pause các partition liên quan**; khi buffer giảm dưới ngưỡng thấp, **resume**. Hai ngưỡng giúp tránh trạng thái pause/resume liên tục.

Tuy nhiên, cần lưu ý:

- `pause` trong Kafka consumer là điều khiển **fetch tại consumer** theo partition, không nhất thiết ra lệnh broker producer dừng ghi.
- Vẫn cần duy trì vòng `poll` và heartbeat/liveness phù hợp với API và cấu hình consumer group. Đừng khóa thread consumer bằng một `put` kéo dài khiến mất khả năng rebalance.
- API consumer có yêu cầu về **thread ownership**; không gọi tùy tiện `pause`, `resume`, `commit` từ worker thread khác.
- Một batch poll có thể chứa nhiều partition; checkpoint/offset phải theo **các vị trí liên tiếp đã hoàn thành của từng partition**, không dùng `maxOffset` toàn batch.
- `max.poll.records` giới hạn số record trả về từ một lần poll, **không phải** ngân sách bộ nhớ toàn client hoặc lời hứa sink sẽ xử lý kịp.
- Sau rebalance, các task cũ cần bị hủy hoặc bị chặn ghi bằng generation/fencing nếu có nguy cơ side effect đến muộn.

### 10.3. Khi consumer chậm quá lâu

Nếu producer vẫn ghi 8.000/s, còn sink chỉ xử lý 3.000/s, backlog tăng tại broker khoảng 5.000/s. Đây có thể là cải thiện đáng kể so với OOM trong consumer, nhưng **không phải giải pháp bền vững** nếu lượng dữ liệu được giữ vượt retention/quota trước khi tăng được năng lực sink.

Hãy theo dõi `consumer_lag`, `oldest_unprocessed_age`, `retention_headroom` và **thời gian cần bắt kịp**. Nếu consumer tốc độ 10.000/s sau khi khắc phục sink, backlog 1 triệu record còn cần thời gian; capacity phải lớn hơn arrival rate một cách đủ đáng kể để đuổi kịp.

### 10.4. Watermark và dữ liệu đến muộn

Backpressure khiến thời gian record nằm chờ có thể tăng, nhưng **event time không được đổi** thành processing time. Một eventTime cũ được xử lý muộn có thể vẫn thuộc cửa sổ cũ theo ngữ nghĩa nghiệp vụ.

Tùy engine, việc truyền/giữ watermark khi có backpressure hoặc nguồn idle có cách thực thi khác nhau. Cần kiểm tra:

- Watermark có vượt quá dữ liệu đang inflight mà chưa được xử lý không?
- Window state/allowed lateness đã được đặt phù hợp chưa?
- Late events cần correction/side output hay không?
- Sau restart, snapshot state và source position có nhất quán không?

Không dùng backpressure như lý do để tự loại dữ liệu đến muộn khỏi phép tổng hợp tài chính.

## 11. HTTP API, 429, timeout và retry có điều tiết

Khi pipeline gọi HTTP/gRPC, downstream có thể thể hiện quá tải bằng:

- HTTP `429 Too Many Requests`.
- HTTP `503 Service Unavailable`.
- Timeout hoặc tăng response latency.
- Headers cung cấp quota hoặc `Retry-After` khi hợp đồng hỗ trợ.
- Trường phản hồi nghiệp vụ chỉ rõ hạn mức hoặc kích thước request.

Một phản hồi 429 thường là **tín hiệu phải giảm hoặc hoãn lưu lượng**, không phải lời mời retry ngay 100 lần song song.

### 11.1. Quy trình gửi an toàn

1. Lấy permit từ giới hạn `maxInflight`.
2. Kiểm tra `maxItems`, `maxRequestBytes` và timeout.
3. Gửi request có **idempotency key** nếu có side effect.
4. Khi thành công, xác minh trạng thái commit theo API và release permit.
5. Khi nhận retryable response, tuân thủ `Retry-After` hợp lệ nếu phù hợp, kết hợp backoff/jitter và giới hạn tổng số lần thử.
6. Khi nhận lỗi dữ liệu vĩnh viễn, đưa record vào quarantine theo contract thay vì retry mãi.
7. Khi timeout không rõ kết quả commit, **reconcile** qua key hoặc transaction ledger nếu API cho phép.
8. Chỉ checkpoint nguồn sau khi output và nhánh lỗi cần thiết được xử lý bền vững.

### 11.2. Retry storm và retry budget

Giả sử nguồn tạo 2.000 request/s, 20% request timeout. Nếu mọi request lỗi được retry vô hạn ngay lập tức, số lần thử thực tế tăng và đích có thể sụp đổ. Giới hạn retry rate/inflight, thêm jitter và giảm concurrency khi xuất hiện throttling.

Một chính sách có thể đặt:

~~~text
maxInflight = 16
maxRetries = 4
retryBackoff = bounded exponential + jitter
maxQueueAge = 30 seconds
onPermanentFailure = quarantine
onCapacityExceeded = pause upstream / retryable error
~~~

Đây là **ví dụ chính sách**, không phải giá trị mặc định tối ưu. `maxQueueAge` quá nhỏ có thể gây lỗi nghiệp vụ với event không được phép mất; cần đường durable spool thay vì drop.

### 11.3. Tách lỗi quá tải khỏi lỗi dữ liệu

HTTP 429/503 có thể cần backoff; lỗi schema, unsupported currency hoặc missing key thường không cải thiện khi retry cùng payload. Không để “một poisoned record” liên tục giữ permit và chặn mọi event tốt.

## 12. Backpressure cho phép toán có trạng thái

Một pipeline processing không chỉ có queue record. Các phép **dedup**, **grouping**, **joins**, **sorting**, **windowing** có thể giữ state lớn ngay cả khi hàng đợi đang ngắn.

### 12.1. Grouping và high-cardinality keys

Nếu dùng:

~~~java
Map<String, List<Payment>> byCustomer =
    payments.stream().collect(
        Collectors.groupingBy(Payment::customerId));
~~~

mỗi nhóm giữ toàn bộ payment của khách. Dữ liệu tăng khiến RAM tăng theo số record, và backpressure của queue không giải quyết vấn đề **state growth**.

Nếu chỉ cần count/sum, có thể duy trì partial aggregate theo key thay vì `List` đầy đủ. Với key quá nhiều, dùng state store bền vững/external aggregation, spill hoặc partitioning phù hợp. Mã trên là ví dụ giả định `Payment` và `payments` đã có trong ứng dụng.

### 12.2. Join cần dữ liệu ở cả hai phía

Với stream–stream join theo event time, một phía nhanh có thể tạo state chờ phía kia. Nếu chỉ pause phía nhanh mà không xét watermark, TTL và nhu cầu giữ state, phép join có thể vẫn thiếu dữ liệu hoặc giữ RAM quá lâu.

Cần:

- Chọn join window/state TTL dựa trên business semantics.
- Điều tiết tải riêng của từng input để tránh starvation.
- Quản lý out-of-order và late data.
- Quản lý số khóa có state và kích thước state theo key.
- Theo dõi `state_bytes`, `state_entries`, `join_wait_age`, `watermark_lag`.

### 12.3. Sorting và top-K

Sort toàn bộ một stream vô hạn bằng cách giữ tất cả record trong RAM là không khả thi, dù backpressure có chặn nguồn. Với batch lớn, dùng external sort/merge và spilling; với stream, dùng cửa sổ hoặc top-K có state và giới hạn rõ.

### 12.4. Hot key và độ công bằng

Một customer phát 50% tổng sự kiện có thể làm một partition quá tải, trong khi các partition khác nhàn. Tăng tổng số worker không tự giải quyết **một key phải được xử lý tuần tự**.

Có thể cân nhắc pre-aggregation, sharding có thể merge, tách các bước stateless trước keyed state, điều tiết per-key hoặc cải thiện partitioning. Nhưng thay key/partitioning có thể ảnh hưởng thứ tự và idempotency, cần được thiết kế theo hợp đồng.

## 13. Dòng công việc, ack, checkpoint và exactly-once

Flow control và **độ đúng khi phục hồi** là hai vấn đề liên quan nhưng không thay thế nhau.

### 13.1. Các mốc khác nhau

~~~text
RECEIVED          -> record đã vào buffer consumer
PROCESSED_IN_RAM  -> normalize/validate/aggregate tạm xong
SINK_STAGED       -> đích có thể mới nhận, chưa commit
SINK_COMMITTED    -> kết quả bền vững theo contract
SOURCE_CHECKPOINT -> vị trí nguồn đã được xác nhận an toàn
~~~

Nếu source offset được commit ngay khi event được đưa vào queue, worker crash có thể **mất** record đang chờ trong RAM. Nếu sink commit xong nhưng source checkpoint thất bại, record có thể được phát lại, cần **idempotency**.

### 13.2. Backpressure nên kết hợp với ack khi nào?

Một giao thức credit-based có thể chỉ **trả credit** sau khi phần việc xuống dưới đã hoàn thành theo hợp đồng. Nhưng đối với một số hệ, credit chỉ nói worker có thể nhận thêm trong RAM, còn ack bền vững là bước sau. Cần nêu rõ:

- Trả credit theo **dequeue**, theo **transformation completed** hay theo **sink commit**?
- Nếu trả sớm, còn bao nhiêu phần tử inflight ngoài queue?
- Nếu worker crash, record nào có thể replay và record nào đã có side effect?
- Có cần giữ state dedup/transaction ID qua restart?
- Khi task timeout, permit có được thả đúng một lần và request có thể vẫn đang chạy ở đích không?

Không viết rằng `request(1)` hoặc `queue.take()` bảo đảm end-to-end exactly-once.

### 13.3. Một crash timeline

~~~text
t0  Consumer đọc offset 100
t1  Queue còn chỗ, record được chấp nhận
t2  Worker gửi UPDATE/INSERT tới sink
t3  Sink commit thành công
t4  Consumer crash trước source commit
t5  Broker phát lại offset 100
~~~

Thiết kế đúng phải không tạo một tác động nghiệp vụ mới ở t5. Có thể dùng key idempotency, transactional sink, outbox hoặc ledger. Backpressure bảo vệ bộ nhớ khi đang chạy, **không tự giải quyết** trường hợp replay này.

### 13.4. Khi sink không hỗ trợ transaction

Có thể dùng **idempotent upsert** theo business/event key, cùng output version và conflict detection. Với bản ghi tài chính, không dùng `total = total + amount` mà không có event-level guard; replay làm double count.

Nếu một batch gồm nhiều record và sink trả partial success, cần biết record nào đã commit rồi retry phần còn lại hoặc retry toàn batch thông qua idempotency. Không đánh dấu toàn batch đã xong chỉ vì API đã trả HTTP 200 nhưng chưa xác nhận từng phần theo contract.

## 14. Chiến lược khi downstream không thể nhận thêm

Khi queue đầy hoặc permit hết, hệ thống **phải có quyết định**, không chỉ “thử lại” không giới hạn.

| Tình huống | Chiến lược | Điều kiện/rủi ro |
| --- | --- | --- |
| Nguồn có thể pause | Block/pause upstream | Đừng khóa event loop/heartbeat; cần liveness |
| Nguồn trả lỗi được | Fail fast với mã retryable | Caller phải hiểu retry/backoff |
| Nguồn có broker durable | Giảm fetch để backlog ở broker | Theo dõi retention, consumer lag |
| Nguồn không thể pause | Bounded spool-to-disk | Có quota/retention/checksum/recovery |
| Telemetry có thể mất | Drop theo ưu tiên hoặc sampling | Được business owner phê duyệt, đo dropped |
| Event ưu tiên cao | Reserve capacity/priority queue | Tránh starvation của traffic thấp |
| Sink tạm lỗi | Circuit breaker + bounded retries | Có hàng chờ bền vững nếu không thể mất |
| Nhu cầu kéo dài vượt capacity | Scale, partition hoặc sửa bottleneck | Backpressure chỉ điều tiết, không tạo capacity |

### 14.1. Fail fast có thể tốt hơn queue sâu

Đối với API đồng bộ cần trả lời trong 200 ms, xếp request vào queue 30 giây thường là **vi phạm SLA** ngay cả khi cuối cùng xử lý thành công. Trả 429/503 có retry-after hợp lý có thể tốt hơn, miễn hợp đồng caller cho phép retry mà không tạo side effect trùng.

### 14.2. Drop phải là quyết định minh bạch

Nếu có chế độ load shedding:

- Định nghĩa loại event được phép bỏ và mức ưu tiên.
- Ghi reason code, số lượng, tỷ lệ và nguồn tạo tải.
- Không nhận thành công/commit offset khi thực chất record bắt buộc còn chưa được xử lý.
- Tách telemetry best effort khỏi giao dịch tài chính.
- Có audit/repair nếu dữ liệu vẫn quan trọng cho báo cáo cuối.

“Đã giảm RAM bằng cách drop không đo” không được xem là thành công của backpressure.

## 15. Backpressure xuyên qua nhiều stage và nhiều máy

Một pipeline phân tán có thể có nhiều hàng đợi:

~~~mermaid
flowchart TD
    A["Producer"] --> B["Broker partitions"]
    B --> C["Decode + Validate"]
    C --> D["Keyed Join / Window"]
    D --> E["Batch Sink Buffer"]
    E --> F["Database"]
    F -.->|"Capacity / slow writes"| E
    E -.->|"Bounded demand"| D
    D -.->|"Credits / queue capacity"| C
    C -.->|"Pause fetch"| B
~~~

Cần xác định **điểm downstream đầu tiên có thể quá tải**, sau đó bảo đảm tín hiệu điều tiết được truyền dần về upstream tới nơi có thể chờ/lưu bền vững. Nếu stage C vẫn đọc/đẩy vô hạn dù stage D đã yêu cầu giảm tốc, backpressure **bị đứt gãy** tại C.

### 15.1. Các lỗi phổ biến khi nối stage

- Stage A bounded, nhưng stage B sử dụng `LinkedBlockingQueue` không giới hạn.
- Đã `request(1)` ở một subscriber, nhưng một callback mở hàng nghìn async writes mà không có permit.
- Đếm batch inflight nhưng không đếm bytes hoặc số records trong batch.
- Khi một partition tắc, producer vẫn đẩy vào một queue toàn cục làm starvation các partition khác.
- Retry queue nằm ngoài hạn mức khiến tổng tải vẫn tăng.
- Checkpoint thread chờ các task đang bị block, còn task cần tín hiệu từ checkpoint tạo **deadlock**.
- Gọi blocking API trên event loop dùng để cung cấp demand/heartbeat.
- Giới hạn per-instance nhưng tổng số instance tăng khiến database nhận quá quota toàn cụm.

### 15.2. Công bằng và ưu tiên

Một số dịch vụ có nhiều tenant, nguồn hoặc loại event. Dùng một FIFO toàn cục có thể để hot tenant chiếm toàn bộ capacity.

Có thể dùng:

- **Per-tenant quota** hoặc hạn mức inflight.
- **Weighted fair scheduling** cho nhóm ưu tiên.
- **Reserved capacity** cho giao dịch quan trọng.
- **Aging** để giảm starvation khi hàng ưu tiên thấp chờ lâu.
- Giới hạn hot key và metric queue depth theo partition/tenant.
- Scale riêng nhóm độc lập khi có thể.

Ưu tiên không thay thế idempotency; retry của nhóm ưu tiên cao cũng phải có ngân sách.

## 16. Điều chỉnh động tốc độ và concurrency

Khi tải thay đổi, một `maxInflight` cố định có thể quá thấp lúc sink khỏe và quá cao lúc sink yếu. Có thể thử **adaptive concurrency** với cận min/max và feedback:

- Khi sink khỏe, p95 latency thấp và backlog tăng: tăng rất chậm, có giới hạn.
- Khi 429/503/timeout tăng hoặc latency tăng mạnh: giảm concurrency/tốc độ.
- Dùng hysteresis/cooldown để tránh dao động liên tục.
- Giữ queue bounded và ngưỡng byte cố định theo khả năng sink.
- Không tự nâng concurrency vượt quota/connection pool của đích.
- Ghi cấu hình, phiên bản điều chỉnh và metric để đánh giá.

### 16.1. Ví dụ thuật toán AIMD ở mức khái niệm

Một chính sách có thể:

~~~text
initial maxInflight = 8
min = 2, max = 32

Mỗi interval ổn định không lỗi và đủ nhu cầu:
    maxInflight = min(max, maxInflight + 1)

Khi phát hiện throttling/overload:
    maxInflight = max(min, floor(maxInflight / 2))
    áp dụng cooldown trước khi tăng lại
~~~

Đây là mô hình *additive increase, multiplicative decrease* để giải thích feedback, không phải lời khuyên dùng giá trị cụ thể ở production. Cần cơ chế release permit hợp lệ khi giảm ngưỡng đang có request inflight; không thể “thu hồi tức thì” một request đã tới database. Dữ liệu không được mất chỉ vì controller giảm window.

### 16.2. Tránh dao động do đo lường nhiễu

Nếu giảm capacity ngay khi có một timeout ngẫu nhiên rồi tăng lại tức khắc, hệ có thể oscillate. Nên sử dụng quan sát theo khoảng, phân vị latency, số mẫu tối thiểu và cooldown; luôn so với mục tiêu **latency SLO, throughput committed và tài nguyên**.

### 16.3. Khi không thể sửa bằng tuning

Nếu arrival rate duy trì cao hơn khả năng sink nhiều giờ, adaptive backpressure chỉ chuyển backlog về nguồn. Cần xử lý gốc: tối ưu DB/index/transaction, tăng capacity, giảm công việc, làm partial aggregation hợp lệ hoặc phân chia workload. Không quảng cáo “đã ổn định” khi broker sắp hết retention.

## 17. Quan sát, benchmark và đo hiệu quả

Backpressure nên được đánh giá bằng **năng lực và độ đúng**, không phải chỉ nhìn queue đã giảm.

| Nhóm | Metric | Câu hỏi |
| --- | --- | --- |
| Input | `records_offered_per_sec`, `source_rate` | Bao nhiêu record đang được tạo/nhận? |
| Output | `records_committed_per_sec` | Bao nhiêu đã bền vững? |
| Queue | `queue_depth`, `queue_bytes`, `oldest_wait_age` | Tải có tích lũy không? |
| Flow | `demand_outstanding`, `available_permits`, `inflight_requests` | Có cấp quá nhiều credit? |
| Block | `producer_blocked_time`, `pause_duration` | Áp lực có truyền ngược được không? |
| Broker | `consumer_lag`, `lag_age`, `retention_headroom` | Backlog chuyển sang broker ra sao? |
| Latency | `end_to_end_p50/p95/p99`, `sink_write_p95/p99` | Người dùng chờ bao lâu? |
| Resource | `heap_used`, `rss`, `gc_pause`, `state_bytes` | Buffer/state có vượt ngân sách? |
| Failure | `429_rate`, `timeout_rate`, `retry_attempts` | Tải có gây lỗi/rút ngắn timeout? |
| Data safety | `duplicates`, `quarantined`, `dropped`, `reconciliation_mismatch` | Có mất/nhân đôi dữ liệu? |
| Recovery | `checkpoint_age`, `restore_duration`, `uncommitted_offsets` | Có phục hồi đúng khi crash? |
| Policy | `maxInflight`, `queueCapacity`, `batchMaxBytes`, `policyVersion` | Lần thử chạy với cấu hình nào? |

`processed` cần phân biệt kết quả **transform trong RAM** và **committed tại sink**. Nếu một event được retry ba lần, số attempts có thể tăng nhưng `logical_events_committed` chỉ nên tăng một lần.

### 17.1. Bài kiểm tra tải có kiểm soát

Đề xuất thử:

1. Dùng workload đại diện: record nhỏ/lớn, key skew, tỉ lệ lỗi, nhiều partition, payload bytes p95/p99.
2. Đo baseline khi source rate nhỏ hơn sink capacity.
3. Tăng source rate qua capacity theo từng nấc; xác nhận queue bounded và producer thực sự giảm tốc hoặc backlog dịch về nơi lưu trữ được phép.
4. Tạo burst ngắn 5–10 giây và so với tải duy trì vài phút.
5. Giả lập sink chậm 5 lần, trả 429, timeout hoặc đóng kết nối.
6. Kiểm tra retries có backoff, không vượt maxInflight.
7. Restart worker khi queue đầy và khi sink vừa commit nhưng chưa checkpoint.
8. Đối soát record counts và sum/count theo currency/window.
9. Lặp lại nhiều lượt, xem median, p95/p99 và công suất ổn định.
10. Chọn cấu hình đáp ứng **tính đúng, SLO, memory và recovery**, không chỉ thông lượng cao nhất.

### 17.2. Thử nghiệm số học minh họa

Giả sử sink tối đa 3.000 records/s, source tạo 8.000/s trong 30 giây:

- Không điều tiết: backlog dự kiến tăng gần **150.000 records**.
- Nếu buffer chỉ 15.000 slots, nó đầy sau khoảng **3 giây** trong mô hình đơn giản.
- Nếu upstream thực sự giảm về 3.000/s sau khi chạm ngưỡng: queue không tiếp tục tăng dài hạn, nhưng latency vẫn phải được đo.
- Nếu producer không giảm và broker chỉ giữ 100.000 events còn chỗ: hệ có nguy cơ vượt retention/quota nếu tải duy trì.

Con số minh họa bỏ qua retry, burstiness và biến động throughput. Cần đo khả năng thực tế của sink trước khi đặt ngưỡng.

## 18. Lỗi thiết kế thường gặp

**Dùng queue không giới hạn rồi gọi đó là backpressure.** Buffer chỉ dời điểm OOM.

**Subscriber request vô hạn và tự mở hàng nghìn tác vụ async.** Demand không còn ràng buộc inflight thực.

**Chặn event loop để đợi queue.** Có thể mất heartbeat, timer hoặc request deadline.

**Nhầm Flow.request với ACK đã commit.** Crash làm mất hoặc nhân đôi dữ liệu.

**Chỉ giới hạn số lượng, không giới hạn bytes.** Một số payload rất lớn có thể vượt ngân sách RAM/request.

**Tăng batch size để chữa sink chậm.** Có thể kéo dài transaction, tăng p99 và rollback.

**Retry ngay lập tức trên HTTP 429.** Tạo retry storm và tăng tải đích.

**CallerRunsPolicy mà không xem thread gọi.** Thao tác blocking trên consumer event loop gây ảnh hưởng liveness.

**Kafka pause nhưng bỏ luôn poll/heartbeat.** Consumer group có thể rebalance không mong muốn.

**Commit offset sau khi enqueue vào RAM.** Worker chết làm mất record chưa ghi sink.

**Chỉ đo source records/s.** Producer nhanh không chứng minh hệ đã ghi được dữ liệu.

**Không giới hạn retry queue.** Load có thể tăng dù primary queue đã bounded.

**Quên stateful joins/windowing.** Queue nhỏ nhưng state bytes tăng không giới hạn.

**Bỏ tải mà không audit.** Hệ trông khỏe trong khi dữ liệu nghiệp vụ thiếu.

**Không có đường phục hồi khi đích lỗi.** Backpressure không có nghĩa persistence.

**Giới hạn theo từng node mà quên quota toàn cụm.** Thêm node làm database quá tải.

## 19. Ma trận kiểm thử cho backpressure

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Producer rate < consumer capacity | Queue ổn định, throughput committed theo input |
| T02 | Producer rate > consumer capacity | Có feedback/chặn/điều tiết, buffer không tăng vô hạn |
| T03 | Burst ngắn vượt capacity | Bounded buffer hấp thụ trong hạn mức |
| T04 | Tải vượt capacity trong thời gian dài | Backlog ở nơi cho phép, có cảnh báo retention |
| T05 | Queue đầy, producer dùng put | Producer chờ, không mất phần tử trong RAM khi chưa crash |
| T06 | Queue đầy, producer dùng offer timeout | Trả false, caller xử lý record theo hợp đồng |
| T07 | Subscriber bắt đầu request(1) | Publisher không gọi onNext vượt demand |
| T08 | Subscriber xử lý chậm | Publisher bị giới hạn bởi demand/buffer |
| T09 | Request non-positive | Subscription báo lỗi theo Flow contract |
| T10 | Subscriber cancel | Không suy giả mọi event đã commit |
| T11 | Flow publisher nhiều subscribers | Slow subscriber có limit riêng và policy rõ |
| T12 | SubmissionPublisher submit khi buffer đầy | Có thể block, không tạo queue vô hạn |
| T13 | SubmissionPublisher offer với drop policy | Có số dropped và reason nếu được phép |
| T14 | Executor queue không giới hạn | Test/đánh giá phát hiện nguy cơ OOM |
| T15 | CallerRunsPolicy trên event loop | Phát hiện nguy cơ block và liveness |
| T16 | Async sink future treo | Permit không bị kẹt vô hạn; có timeout/recovery |
| T17 | Retry 429 cùng lúc nhiều requests | Backoff/jitter và giới hạn inflight hoạt động |
| T18 | Một poisoned record | Quarantine, không retry bất tận |
| T19 | Source offset commit trước sink | Fault injection phát hiện nguy cơ mất |
| T20 | Sink commit xong, offset chưa commit | Replay idempotent, không double count |
| T21 | Kafka pause per partition | Không mất heartbeat/liveness; offset đúng |
| T22 | Partition hot key | Không để một key làm mất công bằng toàn hệ |
| T23 | Stateful join tích state | Memory/state bytes có giới hạn hoặc retention |
| T24 | Watermark/event-time window gặp backpressure | Không đổi eventTime theo processing time |
| T25 | Batching 1.000 records, source có payload lớn | Max bytes bảo vệ bộ nhớ/request |
| T26 | 4 node mỗi node 8 inflight | Tổng concurrency/quota sink được tính đủ |
| T27 | Sink latency tăng gấp 5 | Concurrency/queue điều chỉnh trong SLO |
| T28 | Sink phục hồi sau 429 | Tăng công suất có kiểm soát, không oscillation mạnh |
| T29 | Shutdown khi còn dữ liệu inflight | Drain/checkpoint hoặc replay an toàn |
| T30 | Restart khi queue RAM còn record | Source replay theo checkpoint, không mất |
| T31 | Duplicate event qua retry | Idempotency key chặn xử lý hai lần |
| T32 | Load shedding telemetry theo policy | Dropped metric và coverage rõ |
| T33 | Tài chính gặp overload | Không âm thầm drop valid payments |
| T34 | Large record bất thường | Có oversized handling, không phá byte cap |
| T35 | Benchmark cải thiện throughput nhưng p99 xấu | Không chọn cấu hình vi phạm SLO |
| T36 | Overload kéo dài vượt broker retention | Cảnh báo và kế hoạch capacity/repair |

### 19.1. Bất biến cần đối soát

Với một batch hữu hạn mà mỗi record đã được phân loại đúng một nhánh logic:

\[
N_{\mathrm{inputUnique}}
=N_{\mathrm{committed}}
+N_{\mathrm{rejected}}
+N_{\mathrm{pending}},
\]

chỉ khi các tập là loại trừ nhau và định nghĩa đếm cùng một đơn vị. Nếu phép biến đổi là `flatMap` hoặc join một-nhiều, số output có thể khác số input: phải đối soát theo hợp đồng biến đổi chứ không áp đặt input=output.

Với các payment hợp lệ thuộc một loại tiền:

\[
\sum_{\mathrm{sourceUnique}}amount
=\sum_{\mathrm{sinkCommitted}}amount
+\sum_{\mathrm{unresolved}}amount,
\]

nếu không có phép biến đổi kinh tế làm thay đổi amount và tập phân loại đầy đủ. Với nhiều currency, đối soát **riêng theo currency**. Lỗi retry không được làm tổng accepted tăng.

## 20. Bài tập thiết kế: pipeline DATA_PROCESSING chịu tải

Một nền tảng thương mại có:

~~~text
Kafka + CSV batch
     -> parse / normalize
     -> filter / dedup
     -> join với dữ liệu tham chiếu
     -> aggregate theo (customerId,currency,window)
     -> ghi PostgreSQL + object storage
~~~

Các điều kiện giả định:

- Kafka có thể nhận tới 8.000 events/s.
- Sink PostgreSQL ghi ổn định khoảng 3.000 events/s ở cấu hình thử.
- Có 4 worker, dữ liệu phân phối lệch theo customer.
- Một số record JSON có payload rất lớn.
- Dữ liệu tài chính không được mất khi overload; telemetry phụ trợ có thể dùng sampling được phê duyệt.
- Job streaming dùng checkpoint; batch từ CSV cần resume theo snapshot/manifest.
- Có event đến muộn và retry sau lỗi kết nối.

**Yêu cầu:**

1. Vẽ sơ đồ dữ liệu và chiều lan truyền demand/backpressure.
2. Tính tốc độ tăng backlog trong 10 giây khi chưa điều tiết.
3. Đặt bounded queue, `maxRecords`, `maxBytes`, `maxInflight` cho từng stage; giải thích ngân sách tổng.
4. Chọn nơi pause nguồn hoặc trả 429; nêu điểm không thể pause.
5. Thiết kế semaphore hoặc Flow request theo năng lực **đã hoàn thành** của downstream.
6. Giải thích `request(1)` khác durable ACK/checkpoint.
7. Xác định cách Kafka consumer pause/resume nhưng giữ liveness và offset per partition.
8. Chọn chính sách retry/backoff/jitter và idempotency khi DB timeout không rõ commit.
9. Thiết kế đường xử lý với payload oversized, record sai schema và một event quá hạn window.
10. Đề xuất giải pháp hot key và fairness giữa các tenant/partition.
11. Mô tả fault injection khi sink commit thành công rồi worker crash trước checkpoint.
12. Xây dựng dashboard queue depth, producer blocked time, throughput committed, p95/p99 latency, retry và consumer lag.
13. Ước lượng thời gian bắt kịp backlog khi sink được nâng capacity lên 10.000 events/s.
14. Chứng minh không làm mất hoặc nhân đôi giao dịch khi đổi batch size/worker concurrency.

**Gợi ý:** bắt đầu từ sink bottleneck, đặt hạn mức tổng tài nguyên, rồi truyền tín hiệu giảm tốc về nguồn hoặc broker. Không bỏ valid financial events. Bảo vệ checkpoint/idempotency riêng với cơ chế demand; nếu cần lưu quá lâu, dùng nơi durable và theo dõi retention. Đối soát theo event identity, currency và window, không chỉ theo số lời gọi sink.

### 20.1. Bài tập Java mở rộng

Từ `FlowBackpressureExample`:

- Đổi `Thread.sleep` thành một sink giả có latency và tỉ lệ lỗi có thể cấu hình.
- Đo `submit` blocking time, số event đã xử lý và số request inflight.
- Chuyển sang `request(4)` với xử lý async có semaphore để so sánh concurrency.
- Khi sink lỗi, lưu event vào một durable-like test ledger và retry với idempotency.
- Bổ sung test `onError`, `cancel`, timeout và shutdown.
- Thử `SubmissionPublisher.offer` với overload policy có kiểm soát, đo dropped.
- Thay 20 record bằng 10.000 record và so sánh heap/throughput khi subscriber chậm.
- Đảm bảo worker khi crash có thể replay những record chưa có sink commit.

## 21. Checklist trước khi đưa backpressure vào vận hành

- [ ] Đã nhận diện đúng stage/sink bottleneck, không tối ưu nhầm upstream.
- [ ] Có tín hiệu demand/credits/queue capacity lan tới nơi upstream có thể giảm tốc.
- [ ] Không nhầm bounded buffering với throughput tăng vô hạn.
- [ ] Đã đặt giới hạn records, bytes, queue, concurrency, retries và inflight theo ngân sách.
- [ ] Flow request(n) được gắn với mức xử lý phù hợp, không coi demand là durable ACK.
- [ ] Không để executor/event loop bị block gây mất heartbeat hoặc deadline.
- [ ] Kafka/source pause/resume giữ liveness, offset và retention headroom.
- [ ] Source/state/sink/checkpoint có recovery/idempotency phù hợp khi crash.
- [ ] Không âm thầm drop dữ liệu tài chính hoặc dữ liệu quan trọng.
- [ ] Có overload policy cho nguồn không thể pause và oversized records.
- [ ] Retry có backoff/jitter, budget và xử lý commit ambiguous.
- [ ] Keyed state/window/join/dedup có giới hạn/TTL theo hợp đồng.
- [ ] Xử lý multi-partition, fairness, tenant quota và hot key.
- [ ] Có dashboard queue depth, bytes, blocked time, inflight, p95/p99, GC, committed throughput và lag.
- [ ] Đã thử burst, overload kéo dài, sink chậm, 429, crash và restart.
- [ ] Đối soát unique input với output committed cùng các nhánh pending/quarantine.
- [ ] Có kế hoạch capacity nếu arrival rate cao hơn sink lâu dài.
- [ ] Ghi policy version và khả năng rollback khi điều chỉnh động.

**Kết luận:** Backpressure là **cơ chế điều tiết tải dựa trên khả năng tiếp nhận thực tế của downstream**, không phải chỉ tăng queue hoặc chặn thread tùy tiện. Trong DATA_PROCESSING, `Flow.Subscription.request(n)`, `SubmissionPublisher`, bounded `BlockingQueue`, semaphore, Kafka pause/resume và điều chỉnh concurrency giúp giới hạn tải tại từng stage; nhưng việc **không mất và không nhân đôi dữ liệu** còn đòi source checkpoint, idempotency, state retention và sink commit có hợp đồng rõ ràng. Thiết kế đúng phải cân bằng throughput, latency, tài nguyên, tính đúng nghiệp vụ và khả năng phục hồi của cả pipeline batch, streaming và phân tán.
