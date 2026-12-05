# Quy tắc null và tín hiệu kết thúc xử lý

## 1. Vì sao BlockingQueue cấm null?

`BlockingQueue<E>` là giao diện trao đổi dữ liệu giữa các luồng trong Java Collections Framework. Một producer đưa phần tử vào queue; một consumer lấy phần tử ra. Queue có thể rỗng trong lúc consumer kiểm tra hoặc chờ, vì vậy API cần một cách biểu diễn rõ ràng cho trường hợp không có phần tử.

Hợp đồng của `BlockingQueue` **không cho phép phần tử null**. Các thao tác chèn `null` như `add(null)`, `offer(null)` và `put(null)` đều ném `NullPointerException`. Quy tắc này giúp `poll()` và `poll(timeout, unit)` dùng `null` làm giá trị báo rằng lần lấy đó không lấy được phần tử.

Vì vậy, `null` không thể được dùng làm tín hiệu kết thúc (poison pill) trong một `BlockingQueue`. Muốn báo consumer dừng, ứng dụng cần một phần tử điều khiển hợp lệ hoặc một cơ chế dừng khác như interrupt và lifecycle của executor.

Đây là hợp đồng có từ Java 5 và vẫn áp dụng trong Java hiện đại. Bài học tập trung vào cách biểu diễn dữ liệu và tín hiệu dừng rõ ràng trong mô hình producer–consumer.

Sau bài học, bạn có thể:

- Giải thích vì sao `BlockingQueue` cấm `null` và `poll()` vẫn có thể trả `null`.
- Phân biệt queue rỗng, payload không hợp lệ và thông điệp kết thúc.
- Thiết kế sentinel/poison pill có kiểu dữ liệu rõ ràng.
- Gửi tín hiệu dừng đúng số lượng cho nhiều consumer.
- Phối hợp nhiều producer để không gửi tín hiệu dừng quá sớm.
- Chọn giữa poison pill, interrupt và shutdown của executor theo chính sách xử lý công việc.

## 2. Hợp đồng null của BlockingQueue

`BlockingQueue` cấm `null` vì các phương thức lấy phần tử cần phân biệt được hai tình huống: lấy thành công một phần tử và không lấy được phần tử.

| Phương thức | Khi truyền/chèn null | Khi queue không có phần tử |
| --- | --- | --- |
| `add(e)` | Ném `NullPointerException` nếu `e == null` | Nếu đầy thì ném `IllegalStateException` |
| `offer(e)` | Ném `NullPointerException` nếu `e == null` | Trả `false` nếu không thể nhận vì đầy |
| `put(e)` | Ném `NullPointerException` nếu `e == null` | Chờ nếu queue đầy |
| `remove()` | Không nhận tham số | Ném `NoSuchElementException` |
| `poll()` | Không nhận tham số | Trả `null` ngay |
| `take()` | Không nhận tham số | Chờ tới khi có phần tử hoặc bị interrupt |
| `poll(timeout, unit)` | Không nhận tham số phần tử | Chờ tối đa thời hạn rồi trả `null` nếu vẫn rỗng |

Điểm cần nhớ:

- `null` là giá trị không hợp lệ để lưu trong `BlockingQueue`.
- `poll() == null` có nghĩa lần gọi không lấy được phần tử.
- `take()` không dùng `null` để báo queue rỗng; nó chờ.
- `null` không có nghĩa producer đã kết thúc hoặc sẽ không gửi thêm dữ liệu.

Ví dụ:

```java
BlockingQueue<String> queue = new LinkedBlockingQueue<>();

queue.offer(null); // Ném NullPointerException
queue.put(null);   // Cũng ném NullPointerException
```

Không dựa vào một triển khai cụ thể để cho phép `null`: đây là điều kiện của chính hợp đồng `BlockingQueue`.

## 3. Phân biệt ba ý nghĩa thường bị nhầm

Trong hệ thống xử lý hàng đợi, cần tách ba trạng thái:

1. **Queue đang rỗng:** hiện tại chưa có phần tử để lấy. Consumer có thể chờ hoặc thử lại sau.
2. **Dữ liệu đầu vào không hợp lệ:** producer nhận một giá trị `null` từ nguồn bên ngoài. Đây là lỗi dữ liệu hoặc trường hợp nghiệp vụ cần xử lý rõ ràng.
3. **Producer đã kết thúc và consumer cần dừng:** đây là một sự kiện điều khiển vòng đời, cần tín hiệu riêng.

Không nên gộp cả ba thành một giá trị `null`. Ví dụ:

```java
String item = queue.poll();
if (item == null) {
    // Chỉ biết lần poll này không lấy được phần tử.
    // Không thể kết luận producer đã kết thúc.
}
```

Producer có thể đưa phần tử mới vào ngay sau khi `poll()` trả `null`. Nếu consumer kết thúc chỉ vì thấy `null`, công việc mới có thể bị bỏ lại.

Nếu nguồn dữ liệu cho phép payload null, hãy xác định chính sách ngay tại biên nhận dữ liệu: từ chối, chuyển thành lỗi nghiệp vụ hoặc bọc payload trong một kiểu thông điệp có trạng thái riêng. Không đưa null trực tiếp vào queue.

## 4. Sentinel hoặc poison pill là gì?

**Sentinel** (còn gọi là **poison pill**) là một phần tử đặc biệt nhưng hợp lệ được đặt vào queue để báo cho consumer rằng không còn công việc cần nhận theo giao thức hiện tại. Consumer nhận diện sentinel và thoát khỏi vòng lặp.

Một sentinel tốt cần:

- Có kiểu dữ liệu hợp lệ, khác `null`.
- Phân biệt rõ với dữ liệu công việc bình thường.
- Không thể bị nhầm với một payload hợp lệ.
- Được đưa vào queue đúng thời điểm, sau khi producer đã ngừng gửi công việc.
- Được gửi đủ số lượng nếu có nhiều consumer cùng chờ.

Java không định nghĩa sẵn một giá trị sentinel cho mọi `BlockingQueue`. Ứng dụng phải chọn biểu diễn phù hợp với kiểu phần tử của mình.

## 5. Thiết kế thông điệp có kiểu dữ liệu rõ ràng

Một cách dễ bảo trì là bọc dữ liệu và tín hiệu điều khiển trong cùng một kiểu message. Dùng `enum` để phân biệt loại thông điệp; `enum` là tính năng Java 5 và vẫn phù hợp:

```java
public final class QueueMessage {
    public enum Kind {
        DATA,
        STOP
    }

    private final Kind kind;
    private final String payload;

    private QueueMessage(Kind kind, String payload) {
        this.kind = kind;
        this.payload = payload;
    }

    public static QueueMessage data(String payload) {
        if (payload == null) {
            throw new NullPointerException("payload");
        }
        return new QueueMessage(Kind.DATA, payload);
    }

    public static QueueMessage stop() {
        return new QueueMessage(Kind.STOP, "");
    }

    public boolean isStop() {
        return kind == Kind.STOP;
    }

    public String payload() {
        if (isStop()) {
            throw new IllegalStateException("STOP message has no payload");
        }
        return payload;
    }
}
```

`QueueMessage.stop()` tạo một đối tượng khác `null`, vì vậy có thể đưa vào `BlockingQueue<QueueMessage>`. Payload của thông điệp STOP được đặt thành chuỗi rỗng để trạng thái điều khiển không cần lưu null trong field.

Có thể tạo một sentinel dùng chung:

```java
private static final QueueMessage STOP = QueueMessage.stop();
```

Vì `QueueMessage` bất biến (các field `final`, không có setter), nhiều consumer có thể nhận cùng sentinel mà không phải lo một consumer sửa trạng thái của sentinel.

Nếu dùng một lớp message khác, hãy đảm bảo dữ liệu và loại thông điệp được phân biệt tường minh. Tránh dùng một chuỗi ma thuật như `"STOP"` nếu chuỗi đó cũng có thể là payload hợp lệ.

## 6. Một consumer: gửi một tín hiệu kết thúc

Với một consumer và một FIFO queue, producer gửi tất cả công việc trước rồi gửi một sentinel:

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class SingleConsumerStopDemo {
    private static final QueueMessage STOP = QueueMessage.stop();

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<QueueMessage> queue = new LinkedBlockingQueue<>();

        Thread consumer = new Thread(() -> consume(queue));
        consumer.start();

        queue.put(QueueMessage.data("order-101"));
        queue.put(QueueMessage.data("order-102"));

        // Producer đã gửi xong công việc.
        queue.put(STOP);

        consumer.join();
    }

    private static void consume(BlockingQueue<QueueMessage> queue) {
        try {
            while (true) {
                QueueMessage message = queue.take();
                if (message.isStop()) {
                    return;
                }
                process(message.payload());
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }

    private static void process(String payload) {
        System.out.println("Processing " + payload);
    }
}
```

Consumer gọi `take()` và chờ khi queue rỗng. Khi nhận thông điệp STOP, nó thoát khỏi vòng lặp. `join()` giúp luồng chính chờ consumer kết thúc trước khi hoàn tất ví dụ.

Trong ví dụ này, producer và luồng chính là cùng một luồng nên thứ tự gửi được xác định. Nếu producer chạy ở luồng riêng, chỉ gửi STOP sau khi đã biết producer hoàn tất.

## 7. Nhiều consumer: cần một tín hiệu cho mỗi consumer

Giả sử có ba consumer cùng gọi `take()` trên một queue. Nếu producer chỉ gửi một sentinel:

- Một consumer lấy sentinel và thoát.
- Hai consumer còn lại không nhận được tín hiệu đó; chúng tiếp tục chờ trong `take()`.

Vì vậy, với mô hình mỗi consumer nhận một STOP rồi thoát, cần gửi **một sentinel cho mỗi consumer đang hoạt động**.

Ví dụ với executor:

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

public class MultipleConsumerStopDemo {
    private static final QueueMessage STOP = QueueMessage.stop();

    public static void main(String[] args) throws InterruptedException {
        int consumerCount = 3;
        BlockingQueue<QueueMessage> queue = new LinkedBlockingQueue<>();
        ExecutorService workers = Executors.newFixedThreadPool(consumerCount);

        for (int i = 0; i < consumerCount; i++) {
            workers.submit(() -> consume(queue));
        }

        // Producer gửi dữ liệu.
        queue.put(QueueMessage.data("job-A"));
        queue.put(QueueMessage.data("job-B"));
        queue.put(QueueMessage.data("job-C"));
        queue.put(QueueMessage.data("job-D"));

        // Sau khi producer hoàn tất, gửi một STOP cho mỗi consumer.
        for (int i = 0; i < consumerCount; i++) {
            queue.put(STOP);
        }

        workers.shutdown();
        if (!workers.awaitTermination(10, TimeUnit.SECONDS)) {
            workers.shutdownNow();
            if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Workers did not terminate");
            }
        }
    }

    private static void consume(BlockingQueue<QueueMessage> queue) {
        try {
            while (true) {
                QueueMessage message = queue.take();
                if (message.isStop()) {
                    return;
                }
                process(message.payload());
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }

    private static void process(String payload) {
        System.out.println(Thread.currentThread().getName()
                + " processes " + payload);
    }
}
```

Các worker có thể xử lý dữ liệu song song; không bảo đảm thứ tự hoàn tất theo thứ tự queue. Vì queue là FIFO, các phần tử dữ liệu được lấy trước các sentinel đã được thêm sau chúng. Khi tất cả sentinel được tiêu thụ và các worker thoát, `awaitTermination()` chờ các task worker hoàn tất.

Ví dụ giả định các consumer còn hoạt động và `process()` không kết thúc bất thường. Trong hệ thống thật, nếu worker có thể chết do exception, coordinator cần giám sát worker và điều chỉnh số tín hiệu dừng theo số consumer còn hoạt động.

## 8. Nhiều producer: chỉ gửi STOP sau khi tất cả producer hoàn tất

Một lỗi nghiêm trọng là gửi sentinel trong khi vẫn còn producer có thể đưa dữ liệu vào queue. Consumer có thể nhận STOP, thoát, rồi một producer khác mới đưa công việc vào. Công việc đó sẽ nằm lại trong queue mà không còn consumer.

Với nhiều producer, thứ tự đúng là:

1. Khởi động các producer.
2. Chờ tất cả producer hoàn tất việc gửi dữ liệu.
3. Sau đó mới gửi số sentinel tương ứng với số consumer.
4. Chờ consumer kết thúc.

Có thể dùng `CountDownLatch`, `Future.get()` hoặc cơ chế điều phối tương đương để biết producer đã hoàn tất.

Ví dụ dùng latch:

```java
import java.util.concurrent.CountDownLatch;

int producerCount = 2;
CountDownLatch producersDone = new CountDownLatch(producerCount);

for (int i = 0; i < producerCount; i++) {
    producerExecutor.execute(() -> {
        try {
            produceAndEnqueue(queue);
        } finally {
            producersDone.countDown();
        }
    });
}

// Coordinator chờ toàn bộ producer dừng gửi dữ liệu.
producersDone.await();

// Chỉ sau điểm này mới gửi STOP cho các consumer.
for (int i = 0; i < consumerCount; i++) {
    queue.put(STOP);
}
```

Đoạn code là phần điều phối minh họa, giả định `producerExecutor`, `queue`, `consumerCount`, `STOP` và `produceAndEnqueue` đã được định nghĩa. `countDown()` nằm trong `finally` để coordinator không chờ vô hạn chỉ vì một producer kết thúc bằng exception. Tuy nhiên, coordinator vẫn cần thu thập và xử lý lỗi producer; việc latch về 0 chỉ chứng minh các producer đã kết thúc, không chứng minh tất cả đều thành công.

Nếu producer được quản lý bằng `Future`, coordinator có thể gọi `get()` từng Future để quan sát kết quả và exception trước khi phát tín hiệu STOP.

## 9. FIFO và thứ tự của sentinel

Chiến lược “đưa mọi công việc vào trước, sentinel vào sau” dựa trên thứ tự của queue. Với các FIFO queue như `ArrayBlockingQueue` và `LinkedBlockingQueue`, phần tử được đưa vào trước sẽ đứng trước sentinel được thêm sau.

Không suy rộng giả định này cho mọi triển khai `BlockingQueue`:

- `PriorityBlockingQueue` sắp xếp theo comparator hoặc thứ tự ưu tiên, không bảo đảm sentinel nằm sau mọi công việc.
- `DelayQueue` chỉ cho phép lấy phần tử khi thời điểm delay đã tới; sentinel có thể không có cùng semantics với công việc.
- Với queue có chính sách thứ tự khác FIFO, tín hiệu dừng có thể được lấy trước một số công việc.

Nếu cần xử lý hết backlog theo đúng thứ tự rồi mới dừng, chọn một FIFO queue hoặc thiết kế giao thức điều khiển phù hợp với chính sách sắp xếp. Không dùng một sentinel có priority cao trong `PriorityBlockingQueue` nếu điều đó khiến nó vượt lên trước dữ liệu cần xử lý.

## 10. Queue có giới hạn và nguy cơ chờ khi gửi sentinel

Với bounded queue như `ArrayBlockingQueue`, `put(STOP)` có thể chặn nếu queue đang đầy. Đây là hành vi bình thường: consumer phải lấy bớt phần tử thì producer/coordinator mới đưa sentinel vào được.

Điều này chỉ tiến triển nếu consumer vẫn hoạt động. Một số tình huống có thể gây deadlock hoặc chờ vô hạn:

- Coordinator gửi sentinel sau khi đã dừng toàn bộ consumer.
- Consumer bị treo trong xử lý một công việc và không quay lại `take()`.
- Consumer đã chết do exception nhưng coordinator vẫn gửi sentinel theo số worker ban đầu.
- Coordinator đang giữ một khóa mà consumer cần để xử lý hoặc lấy phần tử.

Với bounded queue, hãy:

- Đảm bảo consumer tiếp tục chạy trong lúc coordinator đưa sentinel vào.
- Không giữ lock nghiệp vụ khi gọi `put()` nếu consumer cần lock đó.
- Có giám sát worker và timeout ở tầng điều phối nếu cần giới hạn thời gian dừng.
- Xác định cách xử lý backlog nếu consumer không còn hoạt động.

`offer(STOP, timeout, unit)` có thể dùng khi coordinator cần giới hạn thời gian chờ đưa tín hiệu vào queue. Nếu trả `false`, tín hiệu chưa được gửi; coordinator phải có chính sách tiếp theo như retry, interrupt consumer hoặc báo shutdown chưa hoàn tất.

## 11. Sentinel và interrupt là hai cơ chế khác nhau

Sentinel là **tín hiệu trong queue**: nó đi theo luồng dữ liệu, được consumer lấy như một phần tử và thường cho phép xử lý hết các phần tử đứng trước nó trong FIFO queue.

Interrupt là **tín hiệu điều khiển luồng**: nó yêu cầu thread đang chờ hoặc đang chạy dừng/hủy công việc theo cách hợp tác.

| Tiêu chí | Sentinel / poison pill | Interrupt |
| --- | --- | --- |
| Truyền qua đâu? | Qua queue như một phần tử | Qua trạng thái interrupt của thread |
| Mục tiêu thường gặp | Kết thúc vòng lặp consumer sau khi xử lý backlog | Yêu cầu worker dừng hoặc hủy sớm |
| Có thể giữ thứ tự sau công việc? | Có với FIFO queue và giao thức gửi đúng thời điểm | Không đại diện cho vị trí trong queue |
| Số lượng cần thiết | Thường một marker cho mỗi consumer | Interrupt từng thread cần dừng |
| Tác động tới công việc đang xử lý | Consumer thường chỉ dừng khi lấy sentinel sau các phần tử trước nó | Task phải phản hồi interrupt; có thể dừng giữa công việc |
| Phù hợp | Graceful drain | Cancellation hoặc shutdown khẩn cấp |

Nếu consumer đang chờ trong `take()`, interrupt làm `take()` ném `InterruptedException`. Consumer cần khôi phục cờ interrupt hoặc truyền exception lên theo hợp đồng của phương thức.

Không nên gửi sentinel rồi đồng thời interrupt tất cả consumer nếu mục tiêu là xử lý hết backlog; interrupt có thể khiến worker thoát trước khi lấy các phần tử còn lại.

## 12. Kết hợp sentinel với ExecutorService

`ExecutorService.shutdown()` ngừng nhận task mới và cho task đã submit tiếp tục. Nhưng nếu một task worker đang chạy vòng lặp `queue.take()`, lời gọi `shutdown()` không tự gửi sentinel vào queue và cũng không tự làm vòng lặp đó kết thúc.

Một trình tự graceful shutdown phổ biến cho worker loop:

1. Ngừng nhận công việc mới ở tầng producer.
2. Chờ tất cả producer kết thúc gửi dữ liệu.
3. Đưa một sentinel cho mỗi consumer vào queue.
4. Gọi `shutdown()` trên executor chứa các worker loop.
5. Chờ `awaitTermination()` để xác nhận worker đã thoát.

Nếu cần dừng khẩn cấp, có thể dùng `shutdownNow()` để yêu cầu interrupt worker. Khi đó phải chấp nhận rằng backlog có thể chưa được xử lý và thiết kế cách lưu lại hoặc retry công việc chưa hoàn tất.

Không gọi `shutdown()` trên executor do thành phần khác sở hữu. Thành phần tạo và quản lý executor chịu trách nhiệm quyết định vòng đời.

## 13. Memory visibility khi chuyển thông điệp

`BlockingQueue` có memory consistency effect: các hành động trong một luồng trước khi đưa một đối tượng vào queue xảy ra trước các hành động sau khi một luồng khác truy cập hoặc lấy chính đối tượng đó ra khỏi queue.

Điều này có nghĩa nếu producer thiết lập payload trước `put(message)`, consumer lấy message qua `take()` được bảo đảm nhìn thấy các thao tác trước khi đưa vào queue theo hợp đồng bộ nhớ.

Tuy nhiên, queue không tự làm mọi thay đổi sau khi công bố trở nên an toàn. Nếu producer tiếp tục sửa một đối tượng mutable sau `put()` trong lúc consumer đọc hoặc sửa cùng đối tượng, cần đồng bộ riêng. Một cách tốt là dùng message bất biến và coi mỗi lần gửi là một snapshot.

Ví dụ `QueueMessage` ở trên dùng các field `final` và không có setter, nên trạng thái của message không đổi sau khi được tạo. Điều đó làm giao thức truyền dữ liệu dễ suy luận hơn.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Gọi `queue.put(null)` để báo dừng | Ném `NullPointerException` | Dùng sentinel khác null hoặc interrupt |
| Dùng `poll() == null` làm tín hiệu kết thúc | Consumer có thể thoát dù producer còn gửi dữ liệu | Dùng một thông điệp điều khiển riêng |
| Chỉ gửi một sentinel cho nhiều consumer | Chỉ một consumer nhận marker; consumer khác có thể chờ mãi | Gửi một marker cho mỗi consumer đang hoạt động |
| Gửi sentinel khi producer khác còn chạy | Dữ liệu có thể được đưa vào sau marker và không được xử lý | Chờ tất cả producer hoàn tất rồi mới gửi marker |
| Dùng sentinel với queue ưu tiên mà không xét comparator | Marker có thể được lấy trước công việc | Chọn FIFO hoặc thiết kế thứ tự điều khiển rõ ràng |
| Dừng consumer trước khi gửi sentinel vào bounded queue | `put(STOP)` có thể chặn mãi vì queue không được lấy bớt | Giữ consumer hoạt động trong lúc drain và gửi marker |
| Nhầm `shutdown()` sẽ đánh thức `take()` | Worker loop vẫn chờ trong queue | Gửi sentinel hoặc interrupt theo chính sách |
| Interrupt worker trong graceful drain | Công việc đang xử lý có thể bị bỏ dở | Dùng sentinel nếu cần xử lý backlog |
| Sửa message mutable sau khi đưa vào queue | Có thể tạo data race | Dùng message bất biến hoặc đồng bộ riêng |

## 15. Bài tập tự kiểm tra

1. Gọi `offer(null)` và `put(null)` trên `ArrayBlockingQueue`. Giải thích vì sao cả hai đều bị từ chối.
2. So sánh `poll()` trả `null` với một thông điệp STOP. Vì sao hai kết quả biểu diễn hai trạng thái khác nhau?
3. Viết `QueueMessage` có `enum Kind` gồm DATA và STOP. Bảo đảm payload DATA không null.
4. Có bốn consumer cùng chờ trên một queue. Nếu chỉ gửi một sentinel, điều gì xảy ra với ba consumer còn lại?
5. Có ba producer. Thiết kế một `CountDownLatch` để coordinator chỉ gửi STOP sau khi cả ba producer hoàn tất.
6. Queue có giới hạn đang đầy. Điều gì xảy ra khi coordinator gọi `put(STOP)`? Những điều kiện nào giúp thao tác tiếp tục?
7. Vì sao chiến lược sentinel FIFO không thể được áp dụng nguyên xi cho `PriorityBlockingQueue`?
8. So sánh graceful drain bằng sentinel với dừng khẩn cấp bằng interrupt. Trường hợp nào chấp nhận bỏ backlog?
9. Một worker loop đang chạy trong executor và chờ ở `take()`. Vì sao `executor.shutdown()` không tự kết thúc worker?
10. Producer sửa payload sau khi `put(message)`. Phân tích vì sao memory consistency effect của queue không bao phủ lần sửa diễn ra sau đó.

## 16. Nguyên tắc áp dụng trong Java hiện đại

- Không đưa `null` vào bất kỳ `BlockingQueue` nào.
- Dùng `null` từ `poll()` chỉ để biểu diễn lần lấy không có phần tử, không dùng làm trạng thái kết thúc producer.
- Dùng kiểu message có loại dữ liệu/điều khiển rõ ràng hoặc sentinel singleton không null.
- Với nhiều consumer, gửi đủ sentinel cho các consumer còn hoạt động.
- Với nhiều producer, chờ tất cả producer hoàn tất gửi dữ liệu trước khi phát tín hiệu dừng.
- Chỉ dựa vào thứ tự sentinel khi queue có semantics FIFO phù hợp.
- Giữ consumer hoạt động khi đưa sentinel vào bounded queue; tránh giữ khóa mà consumer cần.
- Dùng sentinel cho graceful drain; dùng interrupt cho cancellation hoặc dừng khẩn cấp.
- Quản lý riêng vòng đời queue worker và executor; `shutdown()` không tự tạo tín hiệu kết thúc cho vòng lặp `take()`.
- Ưu tiên message bất biến để dữ liệu đã công bố không bị sửa cạnh tranh sau khi enqueue.

## Tài liệu tham khảo

- [Java SE 25 API – BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html) — cấm null, thao tác chèn/lấy và memory consistency effect.
- [Java SE 25 API – ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html) — FIFO bounded blocking queue.
- [Java SE 25 API – LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html) — FIFO blocking queue dạng liên kết.
- [Java SE 25 API – PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html) — hàng đợi đồng thời có thứ tự ưu tiên.
- [Java SE 25 API – CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html) — phối hợp chờ nhiều producer hoàn tất.
- [Java SE 25 API – ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html) — shutdown, shutdownNow và quản lý vòng đời executor.
- [Java Language Specification, Java SE 25 – §17.4 Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4) — happens-before và quy tắc bộ nhớ nền tảng.
