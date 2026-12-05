# SynchronousQueue và chuyển giao trực tiếp

## 1. SynchronousQueue là gì?

`SynchronousQueue<E>` là một implementation của `BlockingQueue<E>` trong `java.util.concurrent`, được giới thiệu từ Java 5. Nó phục vụ mô hình **chuyển giao trực tiếp (direct handoff)** giữa một luồng gửi và một luồng nhận.

Điểm đặc biệt: `SynchronousQueue` **không có sức chứa lưu trữ**, kể cả sức chứa một phần tử. Mỗi thao tác đưa phần tử vào phải được ghép với một thao tác lấy phần tử từ luồng khác. Bên gửi và bên nhận gặp nhau tại một điểm bàn giao; queue không giữ phần tử để xử lý sau.

Ví dụ:

```java
BlockingQueue<String> handoff = new SynchronousQueue<String>();

// Luồng producer
handoff.put("job-42");

// Luồng consumer
String job = handoff.take();
```

`put` chỉ hoàn tất khi có consumer nhận phần tử. Ngược lại, `take` phải chờ producer chuyển một phần tử tới. Hai phía đồng bộ trực tiếp với nhau.

Điều này khác với `ArrayBlockingQueue` hoặc `LinkedBlockingQueue`, nơi producer có thể đưa phần tử vào buffer rồi tiếp tục công việc trong khi consumer xử lý sau.

**SynchronousQueue không phải queue có capacity bằng 1.** Nó không giữ phần tử chờ; một lần chuyển giao phải có phía nhận tương ứng.

## 2. Mô hình rendezvous: hai phía phải gặp nhau

Có thể hình dung `SynchronousQueue` như một điểm hẹn:

```text
Producer thread                    Consumer thread
---------------                    ---------------
put("job-42")  ---- chờ ghép ----> take()
                  BÀN GIAO
put() hoàn tất  <----------------- nhận "job-42"
Tiếp tục làm việc                  Xử lý job-42
```

Một số hệ quả:

- Nếu producer gọi `put` trước, nó chờ cho đến khi consumer gọi thao tác lấy phù hợp.
- Nếu consumer gọi `take` trước, nó chờ cho đến khi producer chuyển phần tử.
- Sau khi ghép thành công, phần tử được chuyển cho bên nhận; queue không giữ một bản sao để đọc lại.
- Không có khái niệm “đưa vào queue thành công rồi xử lý sau” như queue có buffer.

Cơ chế này phù hợp khi hệ thống muốn buộc producer và consumer phối hợp nhịp nhàng, tránh tích lũy một backlog trong bộ nhớ.

## 3. Các phương thức đưa phần tử vào

Vì không có buffer, các phương thức chèn của `SynchronousQueue` có ý nghĩa hơi khác so với queue có dung lượng:

| Phương thức | Hành vi |
| --- | --- |
| `put(e)` | Chờ cho đến khi một consumer nhận phần tử; có thể bị interrupt |
| `offer(e)` | Thử chuyển giao ngay; trả `true` nếu có consumer nhận được, nếu không trả `false` |
| `offer(e, timeout, unit)` | Chờ tối đa thời lượng chỉ định để có consumer nhận; trả `false` nếu hết hạn |
| `add(e)` | Thử chèn ngay; nếu không thể chuyển giao tức thì thì ném `IllegalStateException` |

Ví dụ dùng `offer` không chờ:

```java
SynchronousQueue<String> queue = new SynchronousQueue<String>();

boolean accepted = queue.offer("event-1");
System.out.println(accepted); // false nếu chưa có consumer đang chờ nhận
```

Kết quả `false` không có nghĩa queue đã đầy theo nghĩa thông thường. Nó có nghĩa **không có consumer sẵn sàng ghép thao tác nhận ngay lúc thử**.

Với `offer(e, timeout, unit)`, producer có thể chờ trong một khoảng giới hạn:

```java
boolean transferred = queue.offer(
        "event-2",
        500,
        TimeUnit.MILLISECONDS
);
```

Nếu không có consumer trong thời hạn, phương thức trả `false`. Producer có thể ghi nhận tình trạng không chuyển giao được, thử lại theo chính sách hoặc trả lỗi cho tầng gọi.

## 4. Các phương thức lấy phần tử

Các thao tác lấy cũng phản ánh mô hình rendezvous:

| Phương thức | Hành vi |
| --- | --- |
| `take()` | Chờ cho đến khi producer chuyển phần tử; có thể bị interrupt |
| `poll()` | Thử nhận ngay; trả phần tử nếu có producer đang chờ, nếu không trả `null` |
| `poll(timeout, unit)` | Chờ tối đa thời lượng chỉ định để producer chuyển phần tử; hết hạn trả `null` |
| `remove()` | Thử lấy ngay; nếu không có phần tử được chuyển giao thì ném `NoSuchElementException` |

Ví dụ consumer không muốn chờ vô hạn:

```java
String item = queue.poll(2, TimeUnit.SECONDS);

if (item == null) {
    System.out.println("Không có producer chuyển dữ liệu trong 2 giây");
} else {
    process(item);
}
```

`poll(timeout, unit)` có thể trả `null` khi hết thời gian. Vì `SynchronousQueue` không cho phép phần tử null, giá trị null ở đây biểu thị không có phần tử được chuyển giao trong thời hạn.

Nếu consumer phải luôn đợi công việc tiếp theo, dùng `take()`. Nếu cần kiểm tra có dữ liệu ngay mà không chờ, dùng `poll()`.

## 5. SynchronousQueue không lưu phần tử để quan sát

Do không giữ phần tử nào sau thao tác bàn giao, các phương thức quan sát có hành vi khác queue thông thường:

| Phương thức | Kết quả của SynchronousQueue |
| --- | --- |
| `size()` | Luôn trả `0` |
| `isEmpty()` | Luôn trả `true` |
| `remainingCapacity()` | Luôn trả `0` |
| `peek()` | Luôn trả `null` |
| `iterator()` | Iterator rỗng |
| `contains(x)` | Không tìm thấy phần tử |
| `toArray()` | Mảng rỗng |

Ví dụ:

```java
SynchronousQueue<Integer> queue = new SynchronousQueue<Integer>();

System.out.println(queue.size());               // 0
System.out.println(queue.isEmpty());            // true
System.out.println(queue.remainingCapacity());  // 0
System.out.println(queue.peek());               // null
System.out.println(queue.iterator().hasNext()); // false
```

Không dùng `size()` hoặc `isEmpty()` để kiểm tra producer/consumer có đang chờ hay không. Những phương thức đó mô tả số phần tử được lưu trong queue, mà `SynchronousQueue` không lưu phần tử.

Cũng không thể dùng iterator để quan sát “các task sắp được nhận”. Nếu cần giám sát số producer đang chờ, số lần chuyển giao hoặc thời gian chờ, hãy tự ghi metric ở tầng ứng dụng.

## 6. Không được đưa null vào queue

Giống các implementation `BlockingQueue` chuẩn khác, `SynchronousQueue` không chấp nhận phần tử `null`.

```java
SynchronousQueue<String> queue = new SynchronousQueue<String>();

queue.put(null); // Ném NullPointerException
```

Quy tắc này giúp dùng `null` làm dấu hiệu “không có phần tử” trong các phương thức như `poll()` mà không nhập nhằng với một giá trị dữ liệu hợp lệ.

Nếu nghiệp vụ cần biểu diễn “không có payload”, hãy dùng một object sentinel có kiểu rõ ràng hoặc một kiểu dữ liệu kết quả biểu diễn trạng thái. Không truyền null vào queue.

Với mô hình poison pill để báo dừng consumer, cần gửi một sentinel riêng cho từng consumer cần dừng, hoặc dùng một giao thức shutdown khác. Một lần chuyển giao sentinel chỉ được một consumer nhận.

## 7. Fairness: thứ tự các luồng đang chờ

`SynchronousQueue` có hai constructor:

```java
SynchronousQueue<String> nonFair =
        new SynchronousQueue<String>();

SynchronousQueue<String> fair =
        new SynchronousQueue<String>(true);
```

- Constructor mặc định dùng chính sách không công bằng (non-fair).
- Khi truyền `true`, queue dùng chính sách công bằng (fair), cấp quyền truy cập cho các luồng đang chờ theo thứ tự FIFO.

Fairness quan trọng khi có nhiều producer hoặc consumer cùng chờ. Nó ảnh hưởng thứ tự các luồng chờ được ghép, giúp tránh một số tình huống luồng chờ lâu bị vượt qua liên tục.

Tuy nhiên:

- Fairness không bảo đảm task hoàn tất theo thứ tự toàn cục trong ứng dụng.
- Nó không bảo đảm thời gian chờ tối đa.
- Nó không thay thế việc giới hạn tải hoặc xử lý timeout.
- Chính sách fair có thể làm giảm throughput trong một số tải do phải duy trì thứ tự chờ.

Chọn non-fair mặc định nếu throughput là ưu tiên và không có yêu cầu thứ tự chờ cụ thể. Chọn fair khi thứ tự phục vụ các luồng đang chờ là một phần quan trọng của yêu cầu.

## 8. Ví dụ producer-consumer với put và take

Ví dụ sau minh họa producer chuyển từng công việc trực tiếp cho consumer:

```java
// File: SynchronousHandoffDemo.java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.SynchronousQueue;

public class SynchronousHandoffDemo {
    public static void main(String[] args) throws InterruptedException {
        final BlockingQueue<String> queue =
                new SynchronousQueue<String>();

        Thread consumer = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    String job = queue.take();
                    System.out.println("Consumer nhận: " + job);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "consumer");

        consumer.start();

        // Producer có thể phải chờ consumer đi vào take().
        queue.put("job-100");

        consumer.join();
    }
}
```

Producer không thể đưa `job-100` vào một buffer rồi thoát ngay. Nó phải chờ đến khi consumer nhận được phần tử. Sau khi chuyển giao, producer tiếp tục và consumer xử lý dữ liệu.

Trong ứng dụng thật, thường có nhiều producer/consumer và vòng lặp xử lý. Khi đó cần xác định:

- Số consumer và cách quản lý vòng đời.
- Điều kiện dừng consumer.
- Chính sách khi consumer lỗi hoặc bị interrupt.
- Producer xử lý thế nào nếu không có consumer nhận trong thời hạn.
- Cách ghi nhận task đã được bàn giao và task đã hoàn tất nghiệp vụ.

**Bàn giao thành công không đồng nghĩa xử lý nghiệp vụ đã thành công.** Consumer có thể nhận task rồi thất bại khi xử lý; nếu cần xác nhận kết quả, cần một giao thức phản hồi riêng như Future, callback hoặc trạng thái lưu trữ.

## 9. offer/poll có thời hạn: không chờ vô hạn

Trong một số hệ thống, producer không thể block mãi chỉ vì không có consumer. Khi đó, dùng timed offer:

```java
boolean accepted = queue.offer(
        event,
        200,
        TimeUnit.MILLISECONDS
);

if (!accepted) {
    recordDroppedOrRetry(event);
}
```

Consumer cũng có thể dùng timed poll:

```java
Event event = queue.poll(1, TimeUnit.SECONDS);

if (event == null) {
    checkShutdownOrIdleState();
} else {
    process(event);
}
```

Các ví dụ giả định `event`, `recordDroppedOrRetry`, `checkShutdownOrIdleState` và `process` đã được định nghĩa.

Hai timeout có ý nghĩa độc lập:

- Timed `offer` giới hạn thời gian producer chờ một consumer nhận.
- Timed `poll` giới hạn thời gian consumer chờ producer gửi.

Hết timeout không có nghĩa hệ thống đã mất kết nối hoặc queue bị lỗi. Nó chỉ cho biết không có lần chuyển giao phù hợp trong khoảng thời gian đó.

Cả hai phương thức timed đều có thể ném `InterruptedException`. Nếu tầng hiện tại không truyền ngoại lệ lên, hãy khôi phục trạng thái interrupt hoặc chuyển tín hiệu hủy theo hợp đồng của ứng dụng.

## 10. Interrupt và hủy công việc đang chờ chuyển giao

Các thao tác có thể chờ như `put`, `take`, `offer(timeout)` và `poll(timeout)` có thể bị interrupt. Đây là cơ chế quan trọng để dừng producer hoặc consumer trong lúc chờ.

Ví dụ consumer phản hồi interrupt:

```java
Runnable consumerTask = new Runnable() {
    @Override
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                String item = queue.take();
                process(item);
            }
        } catch (InterruptedException ex) {
            // take() đã nhận tín hiệu interrupt và xóa trạng thái cờ.
            Thread.currentThread().interrupt();
        }
    }
};
```

Trong ví dụ, `process` là hàm nghiệp vụ giả định. Khi `take()` bị interrupt, nó ném `InterruptedException`; task thoát khỏi vòng chờ và khôi phục cờ interrupt trước khi kết thúc.

Một số nguyên tắc:

- Không bắt `InterruptedException` rồi tiếp tục vòng lặp vô hạn như chưa có gì xảy ra.
- Nếu có thể, truyền ngoại lệ lên để tầng quản lý thread quyết định.
- Nếu bắt và không truyền tiếp, thường khôi phục cờ bằng `Thread.currentThread().interrupt()`.
- Producer bị interrupt trong `put` chưa chắc đã bàn giao phần tử; caller phải xử lý trạng thái theo hợp đồng nghiệp vụ.
- Hủy Future với `cancel(true)` chỉ gửi interrupt tới worker; task cần hợp tác để dừng.

## 11. Memory consistency: bàn giao cũng là công bố an toàn

`BlockingQueue` định nghĩa bảo đảm memory consistency: **các hành động trong một luồng trước khi đặt đối tượng vào queue happen-before các hành động sau khi luồng khác truy cập hoặc lấy đối tượng đó ra khỏi queue**.

Với `SynchronousQueue`, điều này có nghĩa producer có thể hoàn tất việc chuẩn bị dữ liệu trước thao tác bàn giao; consumer nhận đối tượng qua queue sẽ quan sát được các hành động khởi tạo đó theo quy tắc JMM.

```java
final class WorkItem {
    final String id;
    int retryCount;

    WorkItem(String id) {
        this.id = id;
        this.retryCount = 0;
    }
}

WorkItem item = new WorkItem("W-42");
item.retryCount = 1;

queue.put(item);

// Consumer:
WorkItem received = queue.take();
System.out.println(received.id);
System.out.println(received.retryCount);
```

Ví dụ minh họa quan hệ công bố đối với các thao tác trước khi `put`. Trong mã thực tế, phần consumer nằm trên luồng khác và chỉ chạy sau khi nhận item.

Bảo đảm này không làm `WorkItem` trở thành immutable. Nếu producer tiếp tục sửa `retryCount` sau khi bàn giao trong khi consumer đọc hoặc sửa trường đó, vẫn cần một giao thức đồng bộ riêng hoặc chuyển quyền sở hữu rõ ràng.

## 12. SynchronousQueue và ThreadPoolExecutor: direct handoff

Một ứng dụng quan trọng của `SynchronousQueue` là làm work queue cho `ThreadPoolExecutor`. Khi dùng queue này, executor không lưu task chờ; task phải được chuyển trực tiếp cho worker đang sẵn sàng nhận hoặc executor phải tạo worker mới trong giới hạn cấu hình.

Mô hình xử lý của `ThreadPoolExecutor.execute` có thể hiểu như sau:

1. Nếu số worker nhỏ hơn core size, tạo worker chạy task.
2. Nếu đã đạt core size, thử chuyển task cho worker đang chờ qua `SynchronousQueue.offer`.
3. Nếu không có worker nhận ngay, thử tạo worker mới đến maximum size.
4. Nếu đã đạt maximum và không thể chuyển giao, gọi rejection handler.

Ví dụ cấu hình:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,
        8,
        30,
        TimeUnit.SECONDS,
        new SynchronousQueue<Runnable>(),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Với core 2, maximum 8:

- Hai worker đầu có thể được tạo để chạy task.
- Khi cả hai đang bận, task tiếp theo không được xếp hàng; executor thử tạo worker thứ ba.
- Khi đã có tám worker bận và không có worker nhận trực tiếp, task mới bị từ chối.

Đây là direct handoff thực sự: **không có backlog nằm trong queue**. Điều này giúp áp lực tải lộ ra sớm, nhưng cần chọn maximum và rejection policy phù hợp.

## 13. Vì sao newCachedThreadPool dùng SynchronousQueue?

Factory `Executors.newCachedThreadPool()` trong JDK sử dụng mô hình thread pool với `SynchronousQueue` để chuyển task trực tiếp cho worker đang rảnh; nếu không có worker sẵn sàng, pool có thể tạo worker mới và tái sử dụng worker nhàn rỗi khi có thể.

Đặc điểm thường gặp của cached thread pool:

- Core size bằng 0.
- Maximum pool size rất lớn về mặt cấu hình.
- Worker nhàn rỗi được giữ trong một khoảng keep-alive rồi có thể kết thúc.
- `SynchronousQueue` không giữ backlog; task mới được chuyển cho worker đang chờ hoặc dẫn đến tạo worker.

Ưu điểm là phù hợp với các task ngắn, độc lập, xuất hiện không đều và cần phản hồi nhanh khi có worker rảnh.

Rủi ro là khi tải tăng đột biến hoặc task block lâu, số platform thread có thể tăng rất lớn. Điều này có thể làm tăng bộ nhớ, context switching và áp lực lên CPU hoặc dịch vụ downstream.

Không dùng `newCachedThreadPool` cho mọi workload chỉ vì nó tự mở rộng. Nếu cần giới hạn số tác vụ đồng thời, hãy cấu hình `ThreadPoolExecutor` với maximum hữu hạn, kết hợp rejection policy và admission control.

## 14. Khi nào nên chọn SynchronousQueue?

| Tình huống | Có thể phù hợp? | Lý do |
| --- | --- | --- |
| Muốn producer chỉ tiếp tục khi có consumer nhận trực tiếp | Có | Đúng mô hình rendezvous |
| Không muốn tích lũy backlog trong bộ nhớ | Có | Queue không lưu task chờ |
| Cần buffer để hấp thụ tải đột biến ngắn | Không phù hợp | Không có capacity để giữ phần tử |
| Consumer có thể chậm hơn producer và cần producer chờ | Có, nếu block là chấp nhận được | `put` chờ consumer |
| Producer không được block và cần biết không có receiver | Có | Dùng `offer` không chờ và xử lý false |
| Cần xếp hàng FIFO để xử lý sau | Không phù hợp | Chọn `ArrayBlockingQueue` hoặc bounded `LinkedBlockingQueue` |
| Muốn ThreadPoolExecutor mở worker thay vì tích lũy queue | Có | Direct handoff khiến offer thất bại nếu không có worker chờ |
| Cần durable delivery qua restart | Không phù hợp | Queue trong bộ nhớ không lưu bền vững |

SynchronousQueue là lựa chọn có chủ đích khi cần **không có buffer**. Nếu hệ thống cần hấp thụ burst, nên dùng queue có giới hạn và chính sách backpressure rõ ràng.

## 15. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ SynchronousQueue có capacity 1 | Hiểu sai việc producer có thể gửi rồi tiếp tục | Nhớ rằng queue không lưu phần tử |
| Gọi `put` khi không có consumer và mong trả về ngay | Producer block cho đến khi có receiver hoặc bị interrupt | Dùng timed `offer` nếu cần giới hạn thời gian |
| Dùng `offer` rồi coi false là queue đầy | Không phân biệt được không có consumer nhận ngay | Diễn giải false là không có lần chuyển giao tức thì |
| Dùng `size()` để kiểm tra có producer/consumer đang chờ | size luôn bằng 0, không phản ánh waiter | Dùng metric riêng ở tầng ứng dụng |
| Dùng `peek()` để xem phần tử sắp nhận | peek luôn trả null | Dùng giao thức quan sát riêng nếu cần |
| Dùng SynchronousQueue khi cần buffer | Producer/consumer phải ghép trực tiếp, không hấp thụ burst | Chọn bounded queue có capacity |
| Bỏ qua InterruptedException | Thread có thể không dừng theo yêu cầu | Truyền tiếp hoặc khôi phục interrupt |
| Dùng cached thread pool cho tải không giới hạn | Số thread có thể tăng rất lớn | Giới hạn maximum và thiết kế rejection/backpressure |
| Cho rằng put thành công nghĩa là nghiệp vụ đã hoàn tất | Chỉ xác nhận bàn giao, không xác nhận xử lý xong | Dùng Future/acknowledgement hoặc trạng thái nghiệp vụ |
| Dùng poison pill một lần cho nhiều consumer | Chỉ một consumer nhận sentinel | Gửi sentinel cho từng consumer hoặc dùng giao thức shutdown khác |
| Chọn fair mode và nghĩ có deadline công bằng | FIFO waiter không bảo đảm thời gian phục vụ tối đa | Dùng timeout và giới hạn tải riêng |

## 16. Bài tập thực hành

**Bài tập 1 — Quan sát rendezvous.** Tạo một `SynchronousQueue<String>`. Gọi `put` trên producer thread trước khi khởi chạy consumer. Quan sát producer chờ; sau đó cho consumer gọi `take` và ghi nhận thời điểm producer tiếp tục.

**Bài tập 2 — So sánh put và offer.** Thử `offer(item)` khi không có consumer chờ, rồi thử `offer(item, 1, TimeUnit.SECONDS)` với consumer được khởi động trong thời hạn. Giải thích khác biệt giữa false và chuyển giao thành công.

**Bài tập 3 — Quan sát các phương thức đọc.** In `size`, `isEmpty`, `remainingCapacity`, `peek` và duyệt iterator. Giải thích vì sao các phương thức cho thấy queue luôn rỗng dù producer/consumer có thể đang chờ nhau.

**Bài tập 4 — Fairness.** Tạo `SynchronousQueue<Integer>(true)`, khởi động nhiều producer theo thứ tự có kiểm soát rồi một consumer nhận nhiều phần tử. Quan sát thứ tự waiter được phục vụ; lặp lại với non-fair và không giả định thứ tự tuyệt đối của scheduler hệ điều hành.

**Bài tập 5 — Direct handoff trong thread pool.** Tạo `ThreadPoolExecutor` với core 1, maximum 3 và `SynchronousQueue`. Dùng latch giữ worker bận, gửi nhiều task và quan sát pool tạo worker mới hoặc từ chối khi đạt maximum.

**Bài tập 6 — Timeout và interrupt.** Cho producer gọi `offer` có timeout khi không có consumer. Kiểm tra kết quả false khi hết hạn; lặp lại bằng cách interrupt producer và xử lý `InterruptedException`.

**Bài tập 7 — Chọn queue.** Với ba hệ thống: chuyển việc trực tiếp cho worker, hấp thụ burst tối đa 100 task, và lưu công việc qua restart; chọn lần lượt `SynchronousQueue`, bounded queue và durable broker. Giải thích giới hạn của từng lựa chọn.

## 17. Ghi nhớ

- `SynchronousQueue` là `BlockingQueue` **không có capacity lưu trữ**, không phải queue có một slot.
- `put` và `take` tạo điểm rendezvous: thao tác gửi phải được ghép với thao tác nhận ở luồng khác.
- `offer`/`poll` thử ngay; overload có timeout cho phép chờ có giới hạn. Không có receiver tức thời thì `offer` trả false.
- `size()` luôn bằng 0, `remainingCapacity()` bằng 0, `peek()` trả null và iterator rỗng vì phần tử không được giữ trong queue.
- Fair mode phục vụ các luồng đang chờ theo thứ tự FIFO; nó không bảo đảm deadline hoặc thứ tự hoàn tất nghiệp vụ.
- `SynchronousQueue` cung cấp memory consistency khi bàn giao đối tượng, nhưng không làm object mutable thread-safe cho các lần sửa tiếp theo.
- Trong `ThreadPoolExecutor`, direct handoff có thể khiến pool tạo thêm worker hoặc từ chối task thay vì tích lũy backlog; cached thread pool dùng mô hình này nhưng cần chú ý giới hạn tài nguyên.
- Chọn SynchronousQueue khi muốn chuyển giao trực tiếp và không buffer; chọn bounded queue khi cần hấp thụ tải có giới hạn, hoặc durable queue khi cần lưu bền vững.

