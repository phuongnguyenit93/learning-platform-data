# So sánh `add`, `offer`, `put` và `offer` có thời hạn

`BlockingQueue<E>` là hàng đợi an toàn cho nhiều luồng, thường dùng để chuyển công việc hoặc thông điệp giữa producer và consumer. Bốn cách thêm phần tử quan trọng có chính sách khi queue đầy khác nhau: **`add` ném exception, `offer` trả kết quả ngay, `put` chờ vô hạn, còn `offer(timeout, unit)` chỉ chờ trong thời hạn đã chọn**.

Chọn đúng phương thức giúp ứng dụng kiểm soát backpressure, tránh producer bị chặn ngoài dự kiến và xử lý tải tăng rõ ràng. Bài này tập trung vào hợp đồng API của `BlockingQueue` vẫn áp dụng trong Java hiện đại, gồm giá trị trả về, exception, interrupt, queue có giới hạn và các tình huống producer-consumer thực tế.

## 1. Bốn cách thêm phần tử có bốn chính sách khác nhau

`BlockingQueue` kế thừa `Queue` và bổ sung các thao tác có thể chờ. Có thể nhớ nhanh:

| Phương thức | Khi còn chỗ | Khi queue đầy | Có chờ capacity không? |
| --- | --- | --- | --- |
| `add(e)` | Thêm phần tử, trả `true` | Ném `IllegalStateException` | Không |
| `offer(e)` | Thêm phần tử, trả `true` | Trả `false` | Không |
| `put(e)` | Thêm phần tử | Chờ đến khi có chỗ | Có, không giới hạn thời gian |
| `offer(e, timeout, unit)` | Thêm phần tử | Chờ tối đa thời hạn; hết hạn trả `false` | Có, nhưng có giới hạn |

Tất cả các thao tác trên đều không chấp nhận `null`; truyền `null` sẽ gây `NullPointerException`. `BlockingQueue` dùng `null` làm tín hiệu “không có phần tử” ở các thao tác lấy phần tử không chờ như `poll()`, nên không thể dùng `null` làm message.

Điểm khác biệt nằm ở cách **xử lý khi không thể thêm ngay**. Nếu queue không có giới hạn thực tế, trường hợp đầy có thể khó xảy ra, nhưng chính sách vẫn quan trọng với queue bounded hoặc queue handoff.

## 2. `add(E)`: thêm ngay hoặc ném exception

`add(E)` kế thừa từ `Queue`. Phương thức cố gắng thêm phần tử ngay:

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<String>(2);

queue.add("A");
queue.add("B");

queue.add("C"); // IllegalStateException vì queue đã đầy
```

Với queue có giới hạn, nếu không thể thêm ngay do hết capacity, `add` ném `IllegalStateException`. Nếu thêm thành công, phương thức trả `true`.

Phù hợp khi:

- Việc không thêm được phần tử là tình huống vi phạm kỳ vọng của đoạn code.
- Caller muốn thất bại rõ ràng thay vì nhận kết quả `false`.
- Queue có capacity đủ lớn theo thiết kế và việc đầy cần được xem là lỗi cần xử lý.

Không nên dùng `add` như một cách gửi task thông thường vào queue bounded nếu queue đầy là tình huống tải có thể xảy ra. Khi đó, `offer` hoặc `put` thường diễn đạt chính sách tốt hơn.

## 3. `offer(E)`: thử thêm ngay và nhận kết quả boolean

`offer(E)` cũng thử thêm phần tử mà không chờ capacity:

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<String>(2);

boolean first = queue.offer("A");  // true
boolean second = queue.offer("B"); // true
boolean third = queue.offer("C"); // false
```

Khi queue đầy, `offer` trả `false` thay vì ném `IllegalStateException`. Caller có thể chọn hành động tiếp theo:

```java
if (!queue.offer(message)) {
    recordDroppedMessage(message);
}
```

Các chiến lược có thể là:

- Bỏ message nếu nghiệp vụ cho phép.
- Ghi nhận metric/log và trả trạng thái từ chối về caller.
- Lưu vào một nơi bền vững khác.
- Thử lại theo chính sách có giới hạn.
- Chuyển sang một cơ chế backpressure khác.

`offer(E)` không chờ **capacity của queue**. Điều này không có nghĩa lời gọi chắc chắn không bao giờ chờ ở mức CPU hoặc lock nội bộ; một implementation vẫn có thể có cạnh tranh ngắn khi nhiều luồng cùng thao tác. Hợp đồng quan trọng là phương thức không đợi cho đến khi queue có chỗ trống.

## 4. `put(E)`: chờ vô hạn đến khi có chỗ

`put(E)` thuộc hợp đồng `BlockingQueue`:

```java
void put(E e) throws InterruptedException;
```

Nếu queue đầy, producer bị block cho đến khi một consumer lấy phần tử ra và capacity được giải phóng. Khi có chỗ, phần tử được thêm vào.

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<String>(1);

queue.put("A");
queue.put("B"); // Chờ nếu "A" vẫn còn trong queue.
```

`put` không trả boolean vì phương thức chỉ trở về bình thường khi phần tử đã được thêm. Nếu luồng producer bị interrupt trong lúc chờ, phương thức ném `InterruptedException`.

Phù hợp khi:

- Producer không được phép bỏ message.
- Hệ thống muốn tạo backpressure bằng cách làm chậm producer.
- Producer có thể chờ và có cơ chế dừng/interrupt rõ ràng.

Rủi ro là producer có thể chờ rất lâu hoặc vô hạn nếu consumer không còn hoạt động. Do đó, chỉ dùng `put` khi việc chờ vô hạn phù hợp với vòng đời và kiến trúc của producer.

## 5. `offer(E, timeout, unit)`: chờ có giới hạn

Overload có thời hạn:

```java
boolean offer(E e, long timeout, TimeUnit unit)
    throws InterruptedException;
```

Phương thức thử thêm ngay. Nếu queue đầy, nó chờ capacity trong tối đa khoảng thời gian được chỉ định:

- Trả `true` nếu thêm được phần tử.
- Trả `false` nếu hết thời hạn mà vẫn không có chỗ.
- Ném `InterruptedException` nếu luồng đang chờ bị interrupt.

Ví dụ:

```java
boolean accepted = queue.offer(
    message,
    500,
    TimeUnit.MILLISECONDS
);

if (!accepted) {
    handleQueueOverload(message);
}
```

Đây là lựa chọn hữu ích khi producer có thể chờ ngắn để hấp thụ dao động tải, nhưng không thể bị block vô hạn. Thời hạn là **thời gian chờ capacity để đưa message vào queue**, không phải deadline xử lý message ở consumer.

Nếu timeout bằng 0 hoặc âm, phương thức không chờ để có capacity; về thực tế nó chỉ thực hiện lần thử thêm ngay. Nên dùng `offer(E)` khi muốn diễn đạt rõ ý định không chờ.

## 6. Ví dụ so sánh cả bốn phương thức trên cùng queue

Đoạn code sau cho thấy kết quả khi queue bounded đã đầy:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class QueueInsertPolicy {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<String>(1);
        queue.add("occupied");

        try {
            queue.add("add");
        } catch (IllegalStateException e) {
            System.out.println("add: queue đầy");
        }

        System.out.println("offer: " + queue.offer("offer"));

        boolean accepted = queue.offer(
            "timed-offer", 100, TimeUnit.MILLISECONDS
        );
        System.out.println("timed offer: " + accepted);

        // put sẽ chờ cho đến khi consumer lấy "occupied" ra.
        Thread consumer = new Thread(new Runnable() {
            public void run() {
                try {
                    Thread.sleep(300);
                    System.out.println("consumer lấy: " + queue.take());
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        consumer.start();
        queue.put("put");
        System.out.println("put: đã thêm");
        consumer.join();
    }
}
```

Kết quả chính cần hiểu:

- `add` thất bại ngay bằng exception khi queue đầy.
- `offer` thất bại ngay bằng `false`.
- Timed `offer` chờ tối đa 100 ms; nếu consumer chưa lấy phần tử trong khoảng đó, trả `false`.
- `put` tiếp tục chờ cho đến khi consumer lấy phần tử và có capacity.

Thứ tự log giữa các luồng có thể khác nhau tùy lịch thực thi; điều cần quan sát là hợp đồng chờ và kết quả thêm phần tử.

## 7. Producer-consumer: chọn thao tác theo chính sách tải

Trong mô hình producer-consumer, queue là ranh giới trao đổi công việc:

```text
Producer(s)  ---- put/offer ---->  BlockingQueue  ---- take ---->  Consumer(s)
                                      |
                                      +-- capacity giới hạn
                                      +-- đồng bộ giữa các luồng
                                      +-- backpressure khi đầy
```

Ví dụ producer dùng `put` để không bỏ message:

```java
public final class Producer implements Runnable {
    private final BlockingQueue<String> queue;

    public Producer(BlockingQueue<String> queue) {
        this.queue = queue;
    }

    public void run() {
        try {
            for (int i = 1; i <= 10; i++) {
                queue.put("message-" + i);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            // Dừng producer; tầng quản lý vòng đời quyết định xử lý phần còn lại.
        }
    }
}
```

Consumer lấy message bằng `take`:

```java
public final class Consumer implements Runnable {
    private final BlockingQueue<String> queue;

    public Consumer(BlockingQueue<String> queue) {
        this.queue = queue;
    }

    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                String message = queue.take();
                process(message);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            // Thoát vòng lặp và thực hiện cleanup nếu cần.
        }
    }
}
```

Hai ví dụ dùng cú pháp anonymous/regular class tương thích với phong cách Java 5. Trong Java hiện đại có thể viết task bằng lambda, nhưng hợp đồng của `BlockingQueue` không thay đổi.

Khi producer không được phép block lâu, có thể thay `put` bằng timed `offer` và xử lý trường hợp trả `false`. Chính sách này biến queue capacity thành một phần của hợp đồng tải giữa producer và consumer.

## 8. Bounded queue tạo backpressure như thế nào?

Queue bounded giới hạn số phần tử chờ. Khi consumer xử lý chậm hơn producer:

1. Queue dần đầy.
2. Producer dùng `put` sẽ bị block, khiến tốc độ phát sinh công việc giảm theo tốc độ tiêu thụ.
3. Producer dùng `offer` sẽ nhận `false` và phải quyết định bỏ, lưu hoặc từ chối công việc.
4. Producer dùng timed `offer` sẽ chờ trong giới hạn rồi nhận kết quả thành công/thất bại.

Đây là **backpressure** ở mức queue. Nó ngăn hàng đợi tăng không kiểm soát và làm rõ cách hệ thống phản ứng khi tải vượt năng lực tiêu thụ.

Ví dụ chọn chính sách:

| Nghiệp vụ | Cách thêm phù hợp | Hành vi khi đầy |
| --- | --- | --- |
| Log phụ, metric có thể mất | `offer` | Bỏ mẫu và tăng metric dropped |
| Công việc bắt buộc phải giao, producer có thể chờ | `put` | Chặn producer đến khi có chỗ |
| API cần phản hồi nhanh và có ngân sách chờ | Timed `offer` | Chờ ngắn, sau đó trả overload |
| Queue đầy là lỗi lập trình/điều kiện bất thường | `add` | Ném exception để lộ vi phạm giả định |

Không có chính sách nào đúng cho mọi hệ thống. Hãy xác định message có được phép mất hay không, producer có thể block không, và caller có thể nhận tín hiệu overload hay không.

## 9. Chọn capacity và implementation của queue

Các implementation phổ biến có đặc điểm khác nhau:

| Implementation | Capacity | Đặc điểm |
| --- | --- | --- |
| `ArrayBlockingQueue` | Bounded, capacity cố định | Dùng mảng; có tùy chọn fairness trong constructor |
| `LinkedBlockingQueue` | Có thể chỉ định capacity; constructor mặc định dùng giới hạn rất lớn `Integer.MAX_VALUE` | Dùng node liên kết; cần đặt capacity rõ ràng nếu muốn backpressure hữu hạn |
| `SynchronousQueue` | Không lưu phần tử, capacity bằng 0 | Mỗi lần thêm cần có consumer nhận trực tiếp |
| `PriorityBlockingQueue` | Không giới hạn theo capacity nghiệp vụ | Lấy phần tử theo thứ tự ưu tiên, không phải FIFO |

Ví dụ tạo queue:

```java
BlockingQueue<Job> bounded =
    new ArrayBlockingQueue<Job>(200);

BlockingQueue<Job> linkedBounded =
    new LinkedBlockingQueue<Job>(200);

BlockingQueue<Job> handoff =
    new SynchronousQueue<Job>();
```

`LinkedBlockingQueue` mặc định có capacity rất lớn chứ không phải bộ nhớ vô hạn. Nếu dùng mặc định trong hệ thống có producer nhanh hơn consumer, số message chờ có thể tăng rất nhiều trước khi chạm giới hạn. Đặt capacity hữu hạn giúp giới hạn bộ nhớ và kích hoạt backpressure sớm hơn.

## 10. Hành vi của bốn phương thức trên `SynchronousQueue`

`SynchronousQueue` không lưu phần tử để consumer lấy sau. Mỗi thao tác thêm cần được ghép với một consumer nhận phần tử:

| Phương thức | Khi chưa có consumer nhận ngay |
| --- | --- |
| `add(e)` | Ném `IllegalStateException` |
| `offer(e)` | Trả `false` |
| `put(e)` | Chờ đến khi consumer nhận hoặc luồng bị interrupt |
| `offer(e, timeout, unit)` | Chờ consumer trong thời hạn; hết hạn trả `false` |

Queue này hữu ích cho direct handoff, nơi producer chỉ bàn giao công việc khi worker có thể nhận. Nó không phù hợp nếu cần buffer để hấp thụ burst tải.

Ví dụ:

```java
BlockingQueue<String> handoff = new SynchronousQueue<String>();

boolean acceptedImmediately = handoff.offer("job-1");
// false nếu không có consumer đang sẵn sàng nhận.
```

Không nên hiểu `offer` trả `false` ở đây là lỗi hệ thống; đó là kết quả bình thường khi không có consumer nhận ngay tại thời điểm thử.

## 11. Fairness của queue không giống thứ tự phần tử

Một số queue như `ArrayBlockingQueue` cho phép chọn chính sách fairness trong constructor:

```java
BlockingQueue<String> fairQueue =
    new ArrayBlockingQueue<String>(100, true);
```

Fairness điều khiển thứ tự các luồng producer/consumer đang chờ được tiếp cận queue theo chính sách công bằng của implementation. Nó khác với thứ tự phần tử được lấy ra:

- FIFO mô tả thứ tự phần tử trong queue.
- Fairness mô tả thứ tự các luồng đang chờ được cấp quyền truy cập.
- `PriorityBlockingQueue` lấy theo comparator/priority, không đảm bảo FIFO giữa các phần tử có cùng ưu tiên.

Fairness có thể giảm nguy cơ một luồng chờ lâu bị bỏ đói, nhưng thường làm giảm throughput hoặc tăng chi phí đồng bộ. Chỉ bật khi yêu cầu công bằng giữa các producer/consumer có ý nghĩa nghiệp vụ.

## 12. Interrupt khi đang chờ `put` hoặc timed `offer`

`put` và timed `offer` có thể ném `InterruptedException`. Khi producer bị interrupt trong lúc chờ capacity:

- Lời gọi chờ kết thúc bằng exception.
- Producer cần quyết định dừng, thử lại hoặc chuyển giao message theo chính sách.
- Nếu không truyền exception tiếp, cần khôi phục cờ interrupt trước khi thoát hoặc chuyển quyền điều khiển.

Ví dụ:

```java
try {
    queue.put(message);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

Với timed `offer`:

```java
try {
    boolean accepted =
        queue.offer(message, 250, TimeUnit.MILLISECONDS);

    if (!accepted) {
        rejectOrPersist(message);
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

Không nên bắt `InterruptedException` rồi tiếp tục vòng lặp chờ mà không kiểm tra chính sách dừng. Làm vậy có thể khiến producer không thể kết thúc khi ứng dụng shutdown.

## 13. Tránh check-then-act bằng `remainingCapacity()` hoặc `size()`

Không nên viết:

```java
if (queue.remainingCapacity() > 0) {
    queue.add(message);
}
```

Giữa lúc kiểm tra và lúc thêm, producer khác có thể chiếm chỗ cuối cùng. Đây là race condition check-then-act. Tương tự, `size()` chỉ là snapshot tại thời điểm gọi, không phải cam kết capacity vẫn còn ở thao tác kế tiếp.

Hãy gọi trực tiếp thao tác thể hiện chính sách:

```java
if (!queue.offer(message)) {
    handleFullQueue(message);
}
```

Hoặc:

```java
queue.put(message);
```

Các phương thức thêm của queue thực hiện phối hợp với các producer/consumer khác theo hợp đồng thread-safe. Không cần tự kiểm tra capacity trước khi thêm.

## 14. Memory consistency và quyền sở hữu message

`BlockingQueue` có memory consistency effect: **các hành động của một luồng trước khi đặt object vào queue happen-before các hành động của luồng khác sau khi truy cập hoặc lấy object đó khỏi queue**.

Ví dụ:

```java
final class Message {
    int value;
}

Message message = new Message();
message.value = 42;
queue.put(message);
```

Consumer lấy message:

```java
Message received = queue.take();
System.out.println(received.value); // Quan sát giá trị đã ghi trước khi enqueue.
```

Quan hệ này giúp công bố trạng thái đã thiết lập trước khi enqueue. Tuy nhiên, queue không làm object mutable trở thành thread-safe:

- Nếu producer tiếp tục sửa `message.value` sau khi enqueue, consumer và producer có thể tạo data race.
- Nếu nhiều consumer cùng giữ tham chiếu và sửa cùng object, cần đồng bộ riêng.
- Nên dùng message immutable hoặc quy ước chuyển quyền sở hữu: sau khi enqueue, producer không sửa object nữa.

## 15. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `add` trên bounded queue mà không bắt lỗi đầy | `IllegalStateException` thoát khỏi luồng producer | Dùng `offer`, timed `offer` hoặc xử lý exception rõ ràng |
| Dùng `offer` nhưng bỏ qua kết quả boolean | Message có thể bị từ chối mà ứng dụng không biết | Kiểm tra kết quả và quyết định drop/retry/persist |
| Dùng `put` cho producer không được phép block | Request hoặc worker bị treo khi queue đầy | Dùng timed `offer` hoặc từ chối sớm |
| Dùng timed `offer` rồi coi false là lỗi xử lý task | Nhầm timeout chờ capacity với timeout chạy task | Xử lý như message chưa được enqueue |
| Nuốt `InterruptedException` | Producer có thể không dừng khi shutdown | Truyền tiếp hoặc khôi phục interrupt |
| Dùng queue mặc định capacity rất lớn | Backlog có thể tăng và tiêu thụ nhiều bộ nhớ | Chỉ định capacity phù hợp |
| Kiểm tra `size` trước khi add | Race condition giữa kiểm tra và thêm | Gọi trực tiếp `offer` hoặc `put` |
| Dùng `SynchronousQueue` như buffer | Offer thường thất bại nếu không có consumer nhận ngay | Chọn queue bounded có buffer nếu cần hấp thụ burst |
| Sửa message sau khi enqueue | Có thể phát sinh data race | Dùng immutable message hoặc chuyển quyền sở hữu |
| Đặt producer và consumer phụ thuộc nhau trong pool quá nhỏ | Producer có thể block vì queue đầy trong khi consumer không có worker để chạy | Tách executor, tăng năng lực consumer hoặc dùng timed offer/backpressure |

## 16. Bài thực hành

### Bài 1: Dự đoán kết quả

```java
BlockingQueue<Integer> queue = new ArrayBlockingQueue<Integer>(1);
queue.put(10);

System.out.println(queue.offer(20));
queue.add(30);
```

**Đáp án:** `offer(20)` trả `false`. Sau đó `add(30)` ném `IllegalStateException` vì queue vẫn chứa phần tử 10 và đã đầy.

### Bài 2: Chọn phương thức cho request path

Một HTTP request gửi công việc vào queue bounded. API chỉ được phép chờ tối đa 100 ms để tránh giữ request thread quá lâu.

**Gợi ý:** dùng `offer(message, 100, TimeUnit.MILLISECONDS)`; nếu trả `false`, phản hồi overload hoặc chuyển sang cơ chế lưu bền vững. Xử lý `InterruptedException` đúng cách.

### Bài 3: Không được mất message

Một producer nền phải giao mọi message cho consumer. Việc chờ consumer xử lý chậm là chấp nhận được.

**Gợi ý:** `put` thể hiện chính sách chờ đến khi có capacity. Cần bảo đảm consumer có vòng đời ổn định và producer có thể được interrupt khi ứng dụng dừng.

### Bài 4: Direct handoff

Một pool muốn chuyển task trực tiếp cho worker mà không giữ backlog trong queue.

**Gợi ý:** `SynchronousQueue`. `offer` chỉ thành công khi có consumer nhận ngay; `put` chờ cho đến khi có consumer nhận.

### Bài 5: Phát hiện check-then-act

```java
if (queue.remainingCapacity() > 0) {
    queue.add(message);
}
```

**Câu hỏi:** Vì sao kiểm tra này không bảo đảm thêm thành công?

**Đáp án:** Luồng khác có thể thêm phần tử sau bước kiểm tra và trước bước add. Dùng trực tiếp `offer` và xử lý `false`, hoặc `put` nếu muốn chờ.

## 17. Quy tắc áp dụng trong Java hiện đại

1. Dùng `add(e)` khi queue đầy là tình huống cần exception; dùng `offer(e)` khi muốn thử thêm ngay và xử lý kết quả boolean.
2. Dùng `put(e)` khi producer được phép chờ vô hạn đến khi có capacity; dùng `offer(e, timeout, unit)` khi cần giới hạn thời gian chờ.
3. Nhớ `put` và timed `offer` có thể ném `InterruptedException`; không nuốt tín hiệu interrupt.
4. Chọn queue bounded và capacity dựa trên tốc độ producer/consumer, bộ nhớ và mức backpressure mong muốn.
5. Hiểu `SynchronousQueue` là direct handoff không lưu backlog; hiểu `PriorityBlockingQueue` không bảo đảm FIFO.
6. Không kiểm tra `size` hoặc `remainingCapacity` rồi mới thêm; gọi trực tiếp thao tác nguyên tử phù hợp.
7. Không dùng `null` làm message; dùng kiểu message hoặc sentinel không null nếu giao thức shutdown cần tín hiệu kết thúc.
8. Ưu tiên message immutable hoặc chuyển quyền sở hữu sau enqueue; thread-safe queue không bảo vệ việc sửa object sau đó.
9. Theo dõi queue depth, thời gian chờ enqueue, số lần offer thất bại và tốc độ xử lý để điều chỉnh capacity/backpressure.

`add`, `offer`, `put` và timed `offer` không chỉ khác cú pháp; chúng thể hiện bốn chính sách khi queue không thể nhận thêm phần tử. Chọn đúng chính sách giúp hệ thống kiểm soát tải, truyền tín hiệu overload rõ ràng và phối hợp producer-consumer an toàn.
