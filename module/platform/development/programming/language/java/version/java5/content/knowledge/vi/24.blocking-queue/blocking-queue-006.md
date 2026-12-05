# LinkedBlockingQueue và lựa chọn giới hạn dung lượng

`BlockingQueue` là hợp đồng hàng đợi an toàn cho nhiều thread, hỗ trợ thao tác chờ khi hàng đợi đầy hoặc rỗng. `LinkedBlockingQueue` là implementation FIFO thường dùng trong mô hình producer-consumer và trong `ThreadPoolExecutor`. Khi tạo queue, quyết định quan trọng là dùng capacity mặc định rất lớn hay đặt giới hạn rõ ràng.

Queue không giới hạn giúp producer ít bị chặn, nhưng nếu tốc độ tạo việc lâu dài cao hơn tốc độ xử lý, số phần tử chờ sẽ tăng và tiêu thụ bộ nhớ. Queue có giới hạn tạo điểm kiểm soát lượng công việc đang chờ; producer có thể bị block, nhận kết quả từ chối hoặc áp dụng backpressure.

`LinkedBlockingQueue` được giới thiệu từ Java 5 và vẫn được dùng trong Java hiện đại. Bài học tập trung vào constructor, thao tác blocking/non-blocking, chọn capacity, phối hợp producer-consumer và ảnh hưởng của queue tới `ThreadPoolExecutor`.

## 1. BlockingQueue giải quyết vấn đề gì?

Trong mô hình producer-consumer, producer tạo công việc và consumer xử lý công việc. Nếu tự quản lý một `LinkedList` hoặc `ArrayList` dùng chung, ứng dụng phải tự đồng bộ việc thêm/lấy phần tử, xử lý lúc rỗng, giới hạn dung lượng và đánh thức thread đang chờ.

`BlockingQueue` cung cấp sẵn các thao tác phối hợp:

- Producer có thể chờ khi queue đầy bằng `put()`.
- Consumer có thể chờ khi queue rỗng bằng `take()`.
- Producer/consumer có thể dùng thao tác không chờ như `offer()` và `poll()`.
- Các thao tác queue được thiết kế để nhiều thread cùng sử dụng an toàn.

```text
Producer threads                     Consumer threads
----------------                     ----------------
create work
    |
    v
put(item) -----> BlockingQueue -----> take()
                   (FIFO)                |
                                          v
                                     process(item)

Queue đầy: producer put() chờ
Queue rỗng: consumer take() chờ
```

Queue tách việc tạo dữ liệu khỏi việc xử lý dữ liệu. Producer không cần biết consumer nào sẽ lấy phần tử; consumer không cần biết producer nào đã tạo phần tử.

## 2. LinkedBlockingQueue và các constructor

`LinkedBlockingQueue<E>` là hàng đợi FIFO dựa trên cấu trúc liên kết. Nó triển khai `BlockingQueue<E>` và cho phép nhiều thread thêm/lấy phần tử đồng thời theo hợp đồng thread-safe của collection.

Hai constructor thường gặp:

```java
import java.util.concurrent.LinkedBlockingQueue;

// Capacity mặc định là Integer.MAX_VALUE.
LinkedBlockingQueue<String> unbounded =
        new LinkedBlockingQueue<String>();

// Capacity hữu hạn: tối đa 500 phần tử đang chờ.
LinkedBlockingQueue<String> bounded =
        new LinkedBlockingQueue<String>(500);
```

Constructor không tham số tạo queue có capacity bằng `Integer.MAX_VALUE`. Điều đó thường được gọi là unbounded queue, nhưng **không có nghĩa bộ nhớ là vô hạn**. Mỗi phần tử vẫn cần object và node liên kết; khi heap không còn đủ bộ nhớ, ứng dụng vẫn có thể gặp `OutOfMemoryError`.

Constructor nhận capacity tạo queue có giới hạn. Capacity phải lớn hơn 0; truyền 0 hoặc số âm sẽ bị từ chối bằng `IllegalArgumentException`.

### 2.1. Unbounded không có backpressure theo dung lượng

```java
BlockingQueue<String> queue =
        new LinkedBlockingQueue<String>();

queue.put("job-1");
queue.put("job-2");
queue.put("job-3");
```

Vì capacity mặc định rất lớn, producer hầu như không phải chờ do queue đầy trong các tình huống thông thường. Nếu consumer xử lý chậm hơn producer trong thời gian dài, số job chờ có thể tăng và chiếm heap.

Unbounded queue phù hợp khi lượng công việc chờ có giới hạn tự nhiên từ nguồn phát, tải đầu vào được kiểm soát ở tầng khác, có đủ bộ nhớ và có giám sát queue depth. Không nên chọn queue mặc định chỉ vì producer không muốn bị block. Nếu đầu vào không giới hạn, backlog có thể tăng cho đến khi độ trễ cao hoặc tiến trình cạn bộ nhớ.

### 2.2. Bounded queue tạo giới hạn rõ ràng

```java
BlockingQueue<String> queue =
        new LinkedBlockingQueue<String>(1000);
```

Queue chỉ giữ tối đa 1.000 phần tử chưa được lấy ra. Khi đạt capacity:

- `put(item)` chờ đến khi có chỗ trống hoặc thread bị interrupt.
- `offer(item)` trả `false` ngay nếu không còn chỗ.
- `offer(item, timeout, unit)` chờ tối đa thời gian chỉ định rồi trả `false` nếu vẫn đầy.

Bounded queue không tự quyết định nghiệp vụ khi quá tải. Ứng dụng cần chọn block producer, từ chối, retry, ghi bền vững hoặc giảm tốc nguồn phát.

## 3. Các nhóm thao tác của BlockingQueue

`BlockingQueue` có bốn nhóm thao tác tương ứng với cách xử lý trạng thái đầy/rỗng:

| Nhóm | Thêm phần tử | Lấy phần tử | Khi không thể thực hiện |
| --- | --- | --- | --- |
| Ném exception | `add(e)` | `remove()` | Ném `IllegalStateException` khi queue đầy; `NoSuchElementException` khi rỗng |
| Giá trị đặc biệt | `offer(e)` | `poll()` | Trả `false` hoặc `null` |
| Chờ vô hạn | `put(e)` | `take()` | Chờ đến khi có thể thực hiện; có thể bị interrupt |
| Chờ có thời hạn | `offer(e, time, unit)` | `poll(time, unit)` | Chờ đến timeout rồi trả `false` hoặc `null` |

### 3.1. put và take: chờ cho tới khi có thể

```java
final BlockingQueue<String> queue =
        new LinkedBlockingQueue<String>(2);

queue.put("A");
queue.put("B");

Thread producer = new Thread(new Runnable() {
    public void run() {
        try {
            // Queue đang đầy; producer phải chờ consumer lấy phần tử.
            queue.put("C");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
});
producer.start();

// Consumer lấy phần tử, giải phóng một vị trí cho producer.
String first = queue.take();
producer.join();
```

Trong ứng dụng thực tế, không nên gọi `put()` trên thread xử lý request nếu việc chờ có thể giữ request thread quá lâu; cân nhắc timeout hoặc từ chối để giữ độ trễ có giới hạn.

`put()` và `take()` ném `InterruptedException`. Đây là tín hiệu điều phối thread, không phải lỗi queue đầy/rỗng. Nếu tầng hiện tại không thể truyền exception lên, hãy khôi phục trạng thái interrupt và kết thúc hoặc chuyển sang trạng thái dừng phù hợp.

### 3.2. offer và poll: không chờ

```java
BlockingQueue<String> queue =
        new LinkedBlockingQueue<String>(2);

boolean acceptedA = queue.offer("A");
boolean acceptedB = queue.offer("B");
boolean acceptedC = queue.offer("C"); // false nếu queue đã đầy.

String first = queue.poll(); // null nếu queue đang rỗng.
```

`offer()` và `poll()` phù hợp khi caller cần quyết định ngay:

- Nếu `offer()` trả `false`, có thể từ chối request, trả lỗi quá tải hoặc chuyển công việc sang nơi lưu trữ khác.
- Nếu `poll()` trả `null`, hiện tại chưa có phần tử; consumer có thể thử lại theo lịch riêng hoặc kết thúc vòng xử lý.

Không dùng vòng lặp bận liên tục gọi `poll()` để chờ phần tử; cách đó tiêu tốn CPU khi queue rỗng. Nếu cần chờ dữ liệu, dùng `take()` hoặc `poll(timeout, unit)`.

### 3.3. offer/poll có timeout

```java
boolean accepted = queue.offer(
        "job-42", 2, TimeUnit.SECONDS);

String item = queue.poll(
        5, TimeUnit.SECONDS);
```

Producer chờ tối đa 2 giây để thêm; consumer chờ tối đa 5 giây để lấy. Timeout giúp giới hạn thời gian chờ và tạo cơ hội phản hồi cho tầng gọi.

Hai phương thức có thể ném `InterruptedException`. Nếu thread bị interrupt trong lúc chờ, cần dừng chờ và tuân thủ chính sách interruption của ứng dụng.

## 4. Ví dụ producer-consumer hoàn chỉnh

Ví dụ dưới đây dùng queue có giới hạn, một producer và một consumer. Producer dùng `put()` để chờ khi queue đầy; consumer dùng `take()` để chờ khi queue rỗng.

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class ProducerConsumerExample {
    private static final String STOP = "__STOP__";

    public static void main(String[] args) throws InterruptedException {
        final BlockingQueue<String> queue =
                new LinkedBlockingQueue<String>(3);

        Thread producer = new Thread(new Runnable() {
            public void run() {
                try {
                    for (int i = 1; i <= 5; i++) {
                        queue.put("job-" + i);
                        System.out.println("Produced job-" + i);
                    }
                    queue.put(STOP);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        Thread consumer = new Thread(new Runnable() {
            public void run() {
                try {
                    while (true) {
                        String item = queue.take();
                        if (STOP.equals(item)) {
                            break;
                        }
                        System.out.println("Processing " + item);
                        process(item);
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        producer.start();
        consumer.start();

        producer.join();
        consumer.join();
    }

    private static void process(String item) {
        // Thực hiện công việc.
    }
}
```

> Ví dụ minh họa luồng hoàn tất bình thường, dùng một consumer nên một tín hiệu `STOP` là đủ. Nếu có nhiều consumer, cần một tín hiệu kết thúc cho mỗi consumer hoặc một giao thức shutdown khác. Giá trị sentinel phải không thể nhầm với dữ liệu nghiệp vụ hợp lệ. `BlockingQueue` không cho phép `null`, nhưng vẫn cần chọn sentinel có ý nghĩa riêng. Trong ứng dụng thực tế, nếu producer bị interrupt trước khi gửi sentinel, consumer cần được báo dừng bằng một cơ chế khác; không để consumer chờ vô hạn.

Trong ứng dụng dùng `ExecutorService`, thường nên quản lý vòng đời worker bằng shutdown của executor. Sentinel là giao thức ứng dụng hữu ích khi consumer tự chạy vòng lặp lấy dữ liệu từ queue; nó không thay thế shutdown executor.

## 5. Chọn capacity như thế nào?

Capacity là số phần tử **đang chờ trong queue**, không phải tổng số công việc mà hệ thống có thể xử lý đồng thời. Nếu có `W` worker và mỗi worker đang xử lý tối đa một phần tử, tổng số công việc đã được nhận nhưng chưa hoàn tất có thể xấp xỉ `capacity + W` (chưa tính công việc nằm ở nguồn khác hoặc đang chờ gửi).

Một cách ước lượng ban đầu:

- `λ`: tốc độ producer tạo việc (job/giây).
- `μ`: tốc độ trung bình một worker xử lý (job/giây).
- `W`: số worker.
- `C`: capacity queue.

Năng lực xử lý tổng quát xấp xỉ `W × μ` nếu các worker độc lập và không bị nghẽn ở tài nguyên dùng chung. Nếu `λ` lớn hơn năng lực xử lý trong thời gian dài, queue sẽ tăng cho đến khi đầy; bounded queue làm quá tải trở nên quan sát được và kích hoạt backpressure/rejection.

### 5.1. Capacity lớn không làm hệ thống xử lý nhanh hơn

Tăng capacity có thể hấp thụ burst ngắn, nhưng không tăng tốc độ hoàn tất công việc. Nếu producer liên tục nhanh hơn consumer, queue lớn chỉ trì hoãn thời điểm quá tải và làm thời gian chờ dài hơn.

Ví dụ, nếu hệ thống nhận 200 job/giây nhưng chỉ xử lý 100 job/giây, số job tồn tăng trung bình 100 job mỗi giây trong giai đoạn đó. Tăng queue từ 1.000 lên 10.000 chỉ kéo dài thời gian trước khi queue đầy; nó không sửa được chênh lệch năng lực.

### 5.2. Capacity nhỏ cũng có chi phí

Capacity quá nhỏ có thể làm producer thường xuyên block hoặc bị từ chối dù hệ thống có thể xử lý burst ngắn. Điều này làm giảm throughput nếu producer nằm trên thread quan trọng hoặc nếu consumer có thể xử lý nhanh nhưng chưa được cấp CPU.

Hãy chọn capacity dựa trên kích thước trung bình và mức biến động của mỗi phần tử, mức burst đầu vào có thể chấp nhận, thời gian chờ tối đa, số worker và tốc độ xử lý, hành vi khi đầy, cùng ngân sách heap. Không có một con số capacity cố định đúng cho mọi hệ thống. Đo queue depth, tuổi phần tử lâu nhất, thời gian chờ và tỷ lệ từ chối trong tải thực tế rồi điều chỉnh.

## 6. remainingCapacity và size không phải reservation

`LinkedBlockingQueue` cung cấp `size()` và `remainingCapacity()`:

```java
int waiting = queue.size();
int available = queue.remainingCapacity();
```

Các giá trị này hữu ích cho metrics và quan sát tải, nhưng có thể trở nên cũ ngay sau khi đọc vì thread khác vẫn đang thêm/lấy phần tử.

Không viết logic kiểu:

```java
if (queue.remainingCapacity() > 0) {
    queue.put(item);
}
```

Một producer khác có thể chiếm vị trí cuối cùng sau khi kiểm tra; vì vậy `put()` vẫn có thể phải chờ. Nếu mục tiêu là thử thêm ngay và không chờ, gọi trực tiếp `offer(item)` rồi kiểm tra boolean.

Tương tự, không dựa vào `size() == 0` để kết luận consumer khác không thể thêm dữ liệu ngay sau đó. Dùng thao tác queue làm nguồn sự thật: `take()` nếu cần đợi, `poll()` nếu chỉ muốn thử lấy, `offer()` nếu muốn thử thêm, `put()` nếu chấp nhận chờ đến khi có chỗ.

## 7. LinkedBlockingQueue so với các lựa chọn phổ biến

`LinkedBlockingQueue` không phải lựa chọn duy nhất cho mọi bài toán:

| Queue | Dung lượng | Đặc điểm | Khi cân nhắc |
| --- | --- | --- | --- |
| `LinkedBlockingQueue` | Mặc định rất lớn; có constructor bounded | Dựa trên node liên kết; hỗ trợ blocking put/take | Producer-consumer tổng quát, cần capacity tùy chọn |
| `ArrayBlockingQueue` | Luôn bounded, cố định khi tạo | Dựa trên mảng; constructor có tùy chọn fairness | Cần giới hạn rõ, muốn cấu trúc lưu trữ dạng mảng |
| `PriorityBlockingQueue` | Không giới hạn theo capacity | Lấy phần tử theo thứ tự ưu tiên thay vì FIFO | Công việc có priority; phải quản lý tăng trưởng bộ nhớ |
| `SynchronousQueue` | Không lưu phần tử | Mỗi lần handoff cần producer và consumer gặp nhau | Chuyển giao trực tiếp, không muốn queue backlog |

`LinkedBlockingQueue` không có constructor fairness như `ArrayBlockingQueue`. Không nên giả định thứ tự thread đang chờ được phục vụ theo FIFO; FIFO ở đây nói về **thứ tự phần tử trong queue**, không phải bảo đảm công bằng giữa các producer/consumer đang tranh chấp.

### 7.1. Chi phí của cấu trúc liên kết

`LinkedBlockingQueue` tạo node cho từng phần tử được lưu. Vì vậy mỗi phần tử có thêm chi phí object/reference và áp lực cấp phát/GC. `ArrayBlockingQueue` lưu phần tử trong mảng có kích thước cố định, tránh node riêng cho mỗi lần enqueue; đổi lại capacity phải xác định trước.

Không kết luận implementation nào luôn nhanh hơn. Throughput phụ thuộc số producer/consumer, kích thước phần tử, tải GC, contention và workload. Nếu hiệu năng quan trọng, đo bằng workload đại diện thay vì chọn chỉ dựa trên tên class.

## 8. Backpressure trong producer-consumer

Backpressure là cách làm chậm hoặc giới hạn nguồn phát khi phía xử lý không theo kịp. Bounded `LinkedBlockingQueue` cung cấp một điểm áp dụng backpressure:

### 8.1. Block producer

```java
queue.put(job);
```

Producer chờ đến khi có chỗ. Cách này phù hợp khi producer có thể chờ và việc giữ thread trong trạng thái chờ là chấp nhận được.

Rủi ro: nếu producer là thread phục vụ request hoặc event loop có ít thread, block lâu có thể làm cạn thread xử lý request. Không dùng `put()` vô điều kiện ở đường xử lý latency-sensitive.

### 8.2. Từ chối ngay

```java
if (!queue.offer(job)) {
    rejectOrPersist(job);
}
```

Producer không bị block. Ứng dụng có thể trả lỗi quá tải, ghi công việc vào storage bền vững hoặc chuyển sang chính sách khác. Không được bỏ qua kết quả `false` nếu công việc không được phép mất.

### 8.3. Chờ có thời hạn

```java
boolean accepted = queue.offer(
        job, 500, TimeUnit.MILLISECONDS);

if (!accepted) {
    reportOverload();
}
```

Chờ có thời hạn là thỏa hiệp giữa block vô hạn và từ chối ngay. Timeout nên gắn với SLA của request và ngân sách thời gian còn lại ở tầng gọi.

### 8.4. Không retry bận khi queue đầy

Mẫu sau dễ gây quá tải thêm:

```java
while (!queue.offer(job)) {
    // Lặp liên tục không có delay hoặc backoff.
}
```

Đây là busy retry: producer tiêu thụ CPU trong lúc queue vẫn đầy và có thể làm consumer khó có CPU hơn. Dùng `put()`, timed offer hoặc backoff có giới hạn; với công việc cần bảo toàn, cân nhắc durable queue.

## 9. LinkedBlockingQueue trong ThreadPoolExecutor

`ThreadPoolExecutor` sử dụng `BlockingQueue<Runnable>` để giữ task đang chờ. Việc chọn queue ảnh hưởng trực tiếp đến cách pool mở rộng worker và thời điểm từ chối task.

Với cấu hình phổ biến:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,                       // corePoolSize
        8,                       // maximumPoolSize
        60L,
        TimeUnit.SECONDS,
        new LinkedBlockingQueue<Runnable>(200),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Quy tắc tiếp nhận task của `ThreadPoolExecutor` về cơ bản:

1. Nếu số worker đang chạy nhỏ hơn `corePoolSize`, executor ưu tiên tạo worker mới để chạy task.
2. Nếu đã đạt core size, executor thử đưa task vào queue bằng `offer()`.
3. Nếu queue không nhận được task vì đã đầy, executor có thể tạo worker mới cho đến `maximumPoolSize`.
4. Nếu đã đạt maximum pool size hoặc executor shutdown, task bị từ chối theo rejection handler.

Bounded queue cho phép pool mở rộng từ core lên maximum khi backlog đầy. Cần theo dõi cả worker count lẫn queue depth để hiểu hành vi thực tế.

### 9.1. Fixed thread pool thường dùng queue không giới hạn

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
```

Factory method này sử dụng số worker cố định và queue không giới hạn logic. Vì queue gần như luôn nhận task, `maximumPoolSize` không phải cơ chế mở rộng trong cấu hình fixed pool; backlog có thể tăng khi producer gửi nhanh hơn bốn worker xử lý.

Nếu cần giới hạn backlog, tạo `ThreadPoolExecutor` với bounded `LinkedBlockingQueue` và rejection policy phù hợp thay vì dựa vào factory method fixed pool mặc định.

### 9.2. Queue đầy trong ThreadPoolExecutor không làm execute tự block

Một điểm dễ nhầm: `LinkedBlockingQueue.put()` có thể block khi đầy, nhưng `ThreadPoolExecutor.execute()` thông thường thử queue bằng `offer()`. Nếu bounded queue đầy, executor đi theo logic tạo worker thêm hoặc rejection; nó không tự gọi `put()` để block caller.

Muốn backpressure bằng cách chạy task trên thread gọi, có thể cân nhắc `CallerRunsPolicy`:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 8, 60L, TimeUnit.SECONDS,
        new LinkedBlockingQueue<Runnable>(200),
        new ThreadPoolExecutor.CallerRunsPolicy()
);
```

Khi pool/queue không nhận thêm task và executor chưa shutdown, caller sẽ chạy task thay cho worker. Điều này tạo phản hồi ngược vì thread gửi task phải tự xử lý công việc, nhưng có thể làm request thread chậm hoặc khiến logic chạy trên một thread vốn không dự kiến thực thi task. Nếu executor đã shutdown, `CallerRunsPolicy` không chạy task. Khi dùng `submit()`, Future đã tạo có thể không bao giờ hoàn tất trong trường hợp handler âm thầm bỏ task này; vì vậy phải ngăn submit sau khi bắt đầu shutdown hoặc dùng rejection handler báo lỗi rõ ràng nếu caller cần biết task bị từ chối.

Nếu cần rejection rõ ràng để caller quyết định, dùng `AbortPolicy` và xử lý `RejectedExecutionException`.

## 10. Memory consistency: queue cũng là ranh giới công bố dữ liệu

`BlockingQueue` không chỉ an toàn về cấu trúc. Hợp đồng memory consistency của nó quy định hành động trong một thread trước khi đặt một object vào queue happens-before các hành động tiếp theo sau khi thread khác truy cập hoặc lấy object đó khỏi queue.

Ví dụ:

```java
final class Job {
    int id;
    String type;
}

Job job = new Job();
job.id = 42;
job.type = "IMPORT";

queue.put(job);
```

Consumer lấy cùng object:

```java
Job job = queue.take();
System.out.println(job.id);   // 42
System.out.println(job.type); // IMPORT
```

Các thao tác ghi trước khi đưa `job` vào queue được công bố cho consumer truy cập phần tử đó qua queue. Không cần khai báo từng trường là `volatile` chỉ để truyền trạng thái đã thiết lập trước khi enqueue.

Tuy nhiên, sau khi enqueue, producer không nên tiếp tục sửa object trong khi consumer đọc. Queue công bố các hành động trước khi đặt phần tử; nó không làm object mutable trở thành immutable và không bảo vệ các thay đổi đồng thời về sau.

### 10.1. Quyền sở hữu phần tử sau enqueue

Một quy ước đơn giản:

- Trước enqueue: producer xây dựng và kiểm tra object.
- Sau enqueue: producer không sửa object nữa.
- Sau dequeue: consumer chịu trách nhiệm xử lý object.
- Nếu nhiều consumer hoặc thành phần cùng giữ tham chiếu, dùng object immutable hoặc cơ chế đồng bộ riêng cho các thay đổi sau đó.

Quy ước chuyển quyền sử dụng giúp giảm data race và dễ suy luận hơn so với chia sẻ object mutable tự do.

## 11. Những thao tác và giới hạn cần biết

### 11.1. Queue không nhận null

`LinkedBlockingQueue` không cho phép phần tử `null`. Điều này giúp `poll()` có thể dùng `null` để biểu thị queue đang rỗng:

```java
String item = queue.poll();
if (item == null) {
    // Không có phần tử tại thời điểm poll.
}
```

Nếu cần biểu diễn “không có dữ liệu”, hãy dùng một object kết quả hoặc sentinel có kiểu rõ ràng; không enqueue `null`.

### 11.2. drainTo để lấy theo lô

```java
List<Job> batch = new ArrayList<Job>();
int moved = queue.drainTo(batch, 100);

if (moved > 0) {
    processBatch(batch);
}
```

`drainTo` chuyển tối đa số phần tử chỉ định từ queue sang collection đích. Cách này có thể giảm số lần gọi `take()` khi xử lý theo batch. Collection đích phải là collection phù hợp; không truyền chính queue làm đích.

Sau khi lấy batch, consumer chịu trách nhiệm với các phần tử đã lấy. Nếu `processBatch` thất bại giữa chừng, queue không tự đưa các phần tử trở lại; cần chính sách retry/acknowledgement riêng nếu công việc không được phép mất.

### 11.3. remove và contains không phải thao tác lấy đầu queue

`remove(Object)` và `contains(Object)` có thể phải tìm kiếm trong các node; chúng không thay thế `take()`/`poll()` cho luồng xử lý FIFO thông thường. Dùng chúng cho thao tác quản trị hoặc loại bỏ có chủ đích, không gọi liên tục trong đường xử lý nóng nếu queue lớn.

## 12. Lỗi thường gặp

| Nhầm lẫn | Điều thực sự xảy ra | Cách xử lý |
| --- | --- | --- |
| Constructor mặc định là bộ nhớ vô hạn | Capacity là `Integer.MAX_VALUE`; heap vẫn hữu hạn | Đặt bounded capacity nếu đầu vào có thể tăng không giới hạn |
| Queue lớn giúp xử lý nhanh hơn | Queue lớn chỉ giữ backlog lâu hơn | Tăng năng lực consumer hoặc áp dụng backpressure |
| `remainingCapacity() > 0` bảo đảm put không block | Thread khác có thể lấy/chèn trước thao tác put | Dùng trực tiếp `offer()` nếu cần thử không chờ |
| `size() == 0` nghĩa là không ai có thể thêm ngay sau đó | Thread khác có thể enqueue đồng thời | Dùng `take()` hoặc `poll()` theo hợp đồng |
| `offer()` luôn chờ đến khi có chỗ | `offer()` không chờ; trả false nếu đầy | Dùng `put()` hoặc timed offer nếu cần chờ |
| `poll()` chờ khi queue rỗng | `poll()` trả null ngay | Dùng `take()` hoặc timed poll |
| `ThreadPoolExecutor.execute()` gọi put | Nó thường dùng offer rồi mở rộng pool hoặc reject | Chọn bounded queue và rejection policy có chủ đích |
| `newFixedThreadPool` tự giới hạn backlog | Queue mặc định không giới hạn logic | Dùng ThreadPoolExecutor với bounded queue nếu cần |
| Bounded queue bảo đảm không mất việc | Rejection hoặc shutdownNow vẫn có thể làm task không được chạy | Xác định retry, persistence và acknowledgement |
| Queue thread-safe làm phần tử thread-safe | Queue chỉ bảo vệ thao tác queue và công bố trước enqueue | Dùng immutable object hoặc đồng bộ cho mutation sau đó |
| Dùng vòng lặp offer liên tục để chờ | Busy retry tiêu tốn CPU | Dùng put, timed offer hoặc backoff |

## 13. Bài tập thực hành

### Bài 1 — Capacity mặc định

```java
BlockingQueue<String> queue =
        new LinkedBlockingQueue<String>();
```

**Câu hỏi:** queue này có thật sự không giới hạn bộ nhớ không?

**Đáp án:** không. Capacity logic mặc định là `Integer.MAX_VALUE`, nhưng heap và bộ nhớ tiến trình vẫn hữu hạn. Nếu producer vượt consumer trong thời gian dài, queue có thể tăng đến mức gây thiếu bộ nhớ.

### Bài 2 — Chọn thao tác khi queue đầy

Một request handler chỉ được phép chờ tối đa 200 mili giây khi enqueue công việc. Nên dùng thao tác nào?

**Đáp án:** dùng `offer(item, 200, TimeUnit.MILLISECONDS)` và xử lý kết quả `false` khi timeout. Không dùng `put()` nếu không được phép chờ vô hạn.

### Bài 3 — remainingCapacity có phải reservation?

Thread A thấy `remainingCapacity() == 1`. Thread B enqueue một phần tử trước A. A gọi `put(item)`. A có chắc chắn không block không?

**Đáp án:** không. `remainingCapacity()` chỉ là quan sát tại thời điểm đọc, không đặt chỗ. B có thể chiếm capacity cuối cùng; `put()` của A vẫn phải chờ.

### Bài 4 — Fixed thread pool và backlog

Một ứng dụng dùng `Executors.newFixedThreadPool(4)` nhưng producer gửi task nhanh hơn worker xử lý. Vì sao queue có thể tăng mãi?

**Đáp án:** fixed thread pool dùng queue không giới hạn logic. Khi bốn worker đã bận, task mới tiếp tục được queue nhận thay vì kích hoạt thêm worker hoặc tạo backpressure. Dùng bounded `ThreadPoolExecutor` và rejection policy phù hợp nếu cần giới hạn backlog.

### Bài 5 — execute với bounded queue đầy

Một `ThreadPoolExecutor` có bounded `LinkedBlockingQueue` đã đầy và đạt maximum pool size. `execute(task)` có tự block caller như `queue.put(task)` không?

**Đáp án:** không. `ThreadPoolExecutor` thường thử enqueue bằng `offer()`. Khi queue đầy và pool không thể mở rộng thêm, task bị xử lý theo rejection handler. Caller chỉ block nếu rejection policy hoặc logic tùy chỉnh chủ động làm như vậy.

### Bài 6 — Phần tử mutable sau enqueue

Producer tạo object `Job`, gán `job.status = "READY"`, enqueue rồi tiếp tục sửa `job.status = "RUNNING"` trong khi consumer lấy object và đọc.

**Câu hỏi:** BlockingQueue có bảo đảm consumer đọc được thay đổi sau enqueue không?

**Đáp án:** không. Queue công bố các hành động trước enqueue cho consumer, nhưng không đồng bộ thay đổi xảy ra sau enqueue. Chuyển quyền sử dụng object sau enqueue, dùng immutable snapshot hoặc đồng bộ riêng cho mutation tiếp theo.

## Ghi nhớ

- `LinkedBlockingQueue` là FIFO BlockingQueue; constructor mặc định có capacity `Integer.MAX_VALUE`, không phải bộ nhớ vô hạn.
- Bounded capacity giúp giới hạn backlog và tạo điểm áp dụng backpressure; chọn theo tốc độ producer/consumer, thời gian chờ và ngân sách bộ nhớ.
- `put`/`take` chờ; `offer`/`poll` không chờ; overload có timeout giới hạn thời gian chờ.
- `remainingCapacity()` và `size()` là quan sát tại thời điểm đọc, không phải reservation cho thao tác kế tiếp.
- Các lần chạy của producer/consumer an toàn qua queue, và hành động trước enqueue happens-before hành động sau khi consumer truy cập phần tử lấy từ queue.
- Queue không làm object mutable trở thành thread-safe; tránh sửa phần tử sau enqueue nếu consumer có thể đọc đồng thời.
- `ThreadPoolExecutor` thường dùng `offer()` để enqueue; queue đầy có thể dẫn đến tăng worker tới maximum hoặc rejection, không tự động block caller.
- Chọn chính sách rõ ràng khi đầy: block, timeout, reject, persist hoặc coalesce. Không bỏ qua công việc nếu nghiệp vụ yêu cầu bảo toàn.
