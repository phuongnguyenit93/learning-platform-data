# So sánh remove, poll, take và poll có thời hạn

## 1. Bốn cách lấy phần tử đầu của BlockingQueue

`BlockingQueue<E>` là giao diện trong Java Collections Framework, được giới thiệu từ Java 5 và vẫn là nền tảng phổ biến cho mô hình producer–consumer. Khi consumer cần lấy phần tử đầu hàng đợi, API cung cấp nhiều cách xử lý trường hợp queue đang rỗng:

- `remove()`: thử lấy ngay; nếu rỗng thì ném exception.
- `poll()`: thử lấy ngay; nếu rỗng thì trả về `null`.
- `take()`: chờ cho tới khi có phần tử rồi mới lấy.
- `poll(timeout, unit)`: chờ tối đa một khoảng thời gian; nếu vẫn không có phần tử thì trả về `null`.

Khác biệt giữa bốn phương thức nằm ở **cách xử lý khi queue rỗng**, không nằm ở việc chúng lấy phần tử nào: khi lấy thành công, cả bốn đều lấy và xóa phần tử ở đầu queue theo thứ tự của triển khai cụ thể.

Trong `BlockingQueue`, phần tử `null` bị cấm. Quy tắc này giúp `null` mang ý nghĩa rõ ràng đối với `poll()` và `poll(timeout, unit)`: kết quả `null` biểu thị không lấy được phần tử ở lần gọi đó.

Sau bài học, bạn có thể:

1. Chọn đúng phương thức theo nhu cầu chờ hoặc không chờ.
2. Phân biệt exception, `null`, chờ vô hạn và timeout.
3. Xử lý `InterruptedException` đúng cách.
4. Tránh lỗi race condition khi kiểm tra `isEmpty()` trước khi lấy.
5. Thiết kế vòng lặp consumer, timeout và tín hiệu kết thúc xử lý an toàn.

## 2. Bảng so sánh nhanh

| Phương thức | Khi queue có phần tử | Khi queue rỗng | Có chờ không? | Có thể ném `InterruptedException`? |
| --- | --- | --- | --- | --- |
| `remove()` | Lấy và xóa phần tử đầu | Ném `NoSuchElementException` | Không | Không |
| `poll()` | Lấy và xóa phần tử đầu | Trả về `null` | Không | Không |
| `take()` | Lấy và xóa phần tử đầu | Chờ đến khi có phần tử | Có, chờ không giới hạn thời gian | Có |
| `poll(timeout, unit)` | Lấy và xóa phần tử đầu | Chờ tối đa thời hạn; hết thời hạn thì trả `null` | Có giới hạn | Có |

Quy tắc lựa chọn:

- **Phải có phần tử ngay tại thời điểm gọi, nếu không thì đó là lỗi:** dùng `remove()`.
- **Chỉ muốn kiểm tra/lấy ngay, queue rỗng thì xử lý nhánh không có dữ liệu:** dùng `poll()`.
- **Consumer phải chờ công việc tiếp theo:** dùng `take()`.
- **Consumer chờ có giới hạn để còn làm việc khác hoặc kiểm tra trạng thái:** dùng `poll(timeout, unit)`.

## 3. remove(): lấy ngay hoặc báo queue rỗng bằng exception

`remove()` được kế thừa từ `Queue`. Phương thức lấy và xóa phần tử đầu ngay lập tức. Nếu queue rỗng, nó ném `NoSuchElementException`.

Ví dụ:

```java
import java.util.NoSuchElementException;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class RemoveDemo {
    public static void main(String[] args) {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(10);

        try {
            queue.remove();
        } catch (NoSuchElementException ex) {
            System.out.println("Queue đang rỗng");
        }

        queue.offer("job-1");
        String job = queue.remove();
        System.out.println(job); // job-1
    }
}
```

`remove()` phù hợp khi hợp đồng của đoạn code yêu cầu chắc chắn đã có phần tử, hoặc queue rỗng thể hiện một tình huống cần xử lý như lỗi logic. Trong consumer chạy liên tục, việc dùng exception làm tín hiệu “chưa có việc” thường không phù hợp vì queue rỗng là trạng thái bình thường.

### 3.1. Phân biệt remove() và remove(Object)

`Queue` có overload `remove()` để lấy phần tử đầu, nhưng `Collection` cũng có `remove(Object)` để tìm và xóa một phần tử bằng giá trị:

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<>(10);
queue.offer("A");
queue.offer("B");

String head = queue.remove();        // Lấy "A" ở đầu queue
boolean removed = queue.remove("B"); // Tìm và xóa phần tử có giá trị "B"
```

Hai lời gọi có kiểu trả về và ý nghĩa khác nhau:

- `remove()` trả về phần tử đầu; ném `NoSuchElementException` nếu rỗng.
- `remove(Object)` trả về `boolean`; `true` nếu tìm thấy và xóa được phần tử, `false` nếu không có phần tử phù hợp.

`remove(Object)` không phải phương thức chờ và không thay thế `take()`.

## 4. poll(): lấy ngay, queue rỗng thì trả về null

`poll()` cũng lấy và xóa phần tử đầu ngay lập tức, nhưng không ném exception khi queue rỗng. Nó trả về `null`.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class PollDemo {
    public static void main(String[] args) {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(10);

        String absent = queue.poll();
        System.out.println(absent == null); // true: queue đang rỗng

        queue.offer("job-1");
        String job = queue.poll();
        System.out.println(job); // job-1

        String next = queue.poll();
        System.out.println(next); // null: không còn phần tử
    }
}
```

`poll()` phù hợp với vòng lặp không muốn chờ:

```java
String item = queue.poll();
if (item == null) {
    // Hiện chưa lấy được công việc; thực hiện nhánh rỗng.
} else {
    process(item);
}
```

Đối với `BlockingQueue`, không có trường hợp một phần tử hợp lệ lại là `null`, nên không cần thêm một phép kiểm tra khác để phân biệt “phần tử null” với “queue rỗng”.

### 4.1. poll() == null không có nghĩa queue sẽ tiếp tục rỗng

`poll()` chỉ mô tả kết quả của **lần lấy tại thời điểm gọi**. Producer có thể đưa phần tử mới vào ngay sau khi `poll()` trả `null`.

Không dùng kết quả `null` để kết luận rằng:

- Producer đã kết thúc.
- Không còn công việc nào sẽ xuất hiện.
- Hệ thống có thể đóng tài nguyên mà không cần phối hợp với producer.

Nếu cần nhận biết kết thúc luồng công việc, hãy dùng tín hiệu dừng hoặc giao thức lifecycle riêng.

## 5. take(): chờ cho tới khi có phần tử

`take()` lấy và xóa phần tử đầu. Nếu queue rỗng, consumer **bị chặn** cho tới khi:

- Một producer đưa phần tử vào queue; hoặc
- Luồng consumer bị interrupt.

Phương thức khai báo `throws InterruptedException`, do đó caller phải truyền hoặc xử lý exception.

Ví dụ consumer:

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class TakeDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<String> queue = new LinkedBlockingQueue<>();

        Thread consumer = new Thread(() -> {
            try {
                String item = queue.take();
                System.out.println("Received: " + item);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        consumer.start();

        // Consumer có thể đang chờ ở take().
        queue.put("order-42");
        consumer.join();
    }
}
```

Nếu consumer tới `take()` trước khi producer gọi `put()`, consumer chờ. Khi phần tử được đưa vào queue, thao tác lấy có thể tiếp tục. Nếu producer đã đưa phần tử vào trước, `take()` lấy ngay mà không phải chờ.

### 5.1. Xử lý interrupt

Khi luồng đang chờ trong `take()` bị interrupt, phương thức ném `InterruptedException` và xóa trạng thái interrupt của luồng theo hợp đồng của thao tác interruptible. Caller thường chọn một trong hai cách:

**Truyền exception lên** nếu phương thức hiện tại có thể khai báo `throws InterruptedException`:

```java
static String receive(BlockingQueue<String> queue)
        throws InterruptedException {
    return queue.take();
}
```

**Khôi phục cờ interrupt rồi kết thúc** nếu đang ở một callback như `Runnable` không thể truyền checked exception:

```java
try {
    String item = queue.take();
    process(item);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Không nên bắt `InterruptedException` rồi bỏ qua và tiếp tục chờ vô hạn như chưa có gì xảy ra. Làm vậy có thể khiến worker không phản hồi yêu cầu dừng của executor.

## 6. poll(timeout, unit): chờ có giới hạn

`poll(long timeout, TimeUnit unit)` kết hợp ưu điểm của `poll()` và `take()`:

- Nếu queue có phần tử, lấy phần tử đầu ngay.
- Nếu queue rỗng, chờ phần tử mới trong tối đa thời gian đã chỉ định.
- Nếu hết thời gian mà không lấy được phần tử, trả về `null`.
- Nếu luồng bị interrupt trong khi chờ, ném `InterruptedException`.

Ví dụ:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class TimedPollDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(10);

        String first = queue.poll(500, TimeUnit.MILLISECONDS);
        if (first == null) {
            System.out.println("Không có dữ liệu trong 500 ms");
        }

        queue.offer("event-1");
        String second = queue.poll(500, TimeUnit.MILLISECONDS);
        System.out.println(second); // event-1
    }
}
```

Trong ví dụ, lần gọi đầu chờ tối đa 500 mili giây rồi trả `null` nếu không có producer đưa phần tử vào. Lần gọi sau lấy ngay `event-1` vì queue đã có dữ liệu.

### 6.1. Timeout là giới hạn chờ, không phải thời điểm chạy chính xác

Nếu truyền `500, TimeUnit.MILLISECONDS`, API chờ tối đa khoảng thời gian đó theo hợp đồng. Thời điểm phương thức thực sự trả về có thể chịu ảnh hưởng của lịch CPU, thời gian đánh thức thread và tải hệ thống. Không dùng timed poll làm đồng hồ chính xác hoặc bộ lập lịch thời gian thực.

Nếu timeout bằng 0 hoặc âm, phương thức không chờ thêm; nó hoạt động như một lần thử lấy ngay. Đơn vị thời gian được chuyển qua `TimeUnit`, tránh tự đổi mili giây/giây bằng phép nhân dễ tràn số.

### 6.2. Dùng timeout để kiểm tra trạng thái định kỳ

Timed poll hữu ích khi consumer cần chờ công việc nhưng vẫn phải định kỳ kiểm tra một trạng thái hoặc thực hiện bảo trì:

```java
while (!Thread.currentThread().isInterrupted()) {
    String item = queue.poll(1, TimeUnit.SECONDS);

    if (item != null) {
        process(item);
    } else {
        reportIdleOrCheckApplicationState();
    }
}
```

Đoạn code là khung minh họa; `reportIdleOrCheckApplicationState()` cần có thời gian thực thi ngắn. Nếu trạng thái ứng dụng được chia sẻ giữa các luồng, việc đọc trạng thái đó vẫn cần volatile, atomic, lock hoặc cơ chế công bố an toàn. Timeout không tự đồng bộ các biến trạng thái khác.

## 7. Vì sao BlockingQueue cấm null?

`BlockingQueue` không cho phép chèn `null`. Các thao tác chèn như `add(null)`, `offer(null)` và `put(null)` ném `NullPointerException`.

Quy tắc này giúp các phương thức lấy phần tử có kết quả rõ ràng:

| Phương thức | `null` có thể là phần tử hợp lệ? | Khi không lấy được phần tử |
| --- | --- | --- |
| `remove()` | Không | Ném `NoSuchElementException` |
| `poll()` | Không | Trả `null` nếu queue rỗng tại thời điểm gọi |
| `take()` | Không | Không trả `null` do queue rỗng; tiếp tục chờ hoặc bị interrupt |
| `poll(timeout, unit)` | Không | Trả `null` khi hết thời hạn mà chưa lấy được phần tử |

Điều này khác với một số triển khai `Queue` không chặn như `LinkedList`, vốn cho phép lưu `null`. Không suy rộng khả năng của một triển khai `Queue` sang `BlockingQueue`.

## 8. Không kiểm tra isEmpty() rồi mới lấy phần tử

Trong ứng dụng nhiều luồng, chuỗi kiểm tra rồi lấy phần tử không phải một thao tác nguyên tử:

```java
if (!queue.isEmpty()) {
    String item = queue.remove();
    process(item);
}
```

Một consumer khác có thể lấy phần tử sau khi `isEmpty()` trả `false` nhưng trước khi luồng hiện tại gọi `remove()`. Khi đó `remove()` có thể ném `NoSuchElementException`.

Hãy gọi trực tiếp phương thức lấy và xử lý kết quả của chính lần gọi đó:

```java
String item = queue.poll();
if (item != null) {
    process(item);
}
```

Hoặc dùng `take()`/`poll(timeout, unit)` nếu chính sách cần chờ. Các thao tác lấy phần tử của `BlockingQueue` đã được thiết kế an toàn cho truy cập đồng thời; không cần ghép thêm một lần `isEmpty()` để bảo vệ chúng.

## 9. Chọn phương thức theo tình huống producer–consumer

| Tình huống | Phương thức nên cân nhắc | Lý do |
| --- | --- | --- |
| Lấy một phần tử và queue rỗng là điều kiện bất thường | `remove()` | Exception làm lộ điều kiện không mong đợi |
| Thử lấy một lần, không muốn chờ | `poll()` | Trả `null` khi hiện chưa có phần tử |
| Worker cần ngủ chờ công việc mới | `take()` | Không phải tự polling liên tục |
| Worker cần chờ nhưng vẫn kiểm tra trạng thái theo chu kỳ | `poll(timeout, unit)` | Có giới hạn chờ và có điểm quay lại vòng lặp |
| Cần dừng worker | `take()` hoặc timed poll kết hợp interrupt/tín hiệu dừng | Phải có giao thức kết thúc rõ ràng |
| Cần kiểm tra queue có dữ liệu để quyết định lấy | Gọi trực tiếp `poll()`/`take()` | Tránh race giữa `isEmpty()` và thao tác lấy |

Với consumer luôn sẵn sàng xử lý và không cần làm việc khác trong lúc rảnh, `take()` thường đơn giản và tiết kiệm CPU hơn vòng lặp `poll()` liên tục. Nếu cần timeout hoặc kiểm tra trạng thái định kỳ, dùng timed poll.

## 10. Thiết kế tín hiệu kết thúc thay cho null

Vì `BlockingQueue` không chấp nhận `null`, không thể dùng `put(null)` để báo cho consumer dừng. Một cách phổ biến là dùng một đối tượng sentinel có kiểu dữ liệu hợp lệ.

Ví dụ một consumer:

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class StopMessageDemo {
    static final class Message {
        private final String value;
        private final boolean stop;

        private Message(String value, boolean stop) {
            this.value = value;
            this.stop = stop;
        }

        static Message data(String value) {
            if (value == null) {
                throw new NullPointerException("value");
            }
            return new Message(value, false);
        }

        static Message stopSignal() {
            return new Message("STOP", true);
        }
    }

    private static final Message STOP = Message.stopSignal();

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Message> queue = new LinkedBlockingQueue<>();

        Thread consumer = new Thread(() -> {
            try {
                while (true) {
                    Message message = queue.take();
                    if (message.stop) {
                        break;
                    }
                    System.out.println("Processing " + message.value);
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        consumer.start();
        queue.put(Message.data("task-1"));
        queue.put(Message.data("task-2"));
        queue.put(STOP);
        consumer.join();
    }
}
```

Sentinel là một đối tượng `Message` hợp lệ; queue không chứa `null`. Với nhiều consumer, một sentinel không tự dừng tất cả worker. Cần gửi đủ tín hiệu cho từng consumer hoặc dùng một giao thức lifecycle khác được đồng bộ hóa.

Sentinel cũng cần được đưa vào queue sau các công việc cần xử lý nếu yêu cầu là xử lý hết backlog trước khi dừng. Nếu queue có thứ tự ưu tiên thay vì FIFO, phải thiết kế mức ưu tiên để tín hiệu dừng không vượt lên trước công việc còn lại ngoài ý muốn.

## 11. Ví dụ tổng hợp: consumer chờ có timeout và phản hồi interrupt

Ví dụ dưới đây minh họa worker dùng timed poll để xử lý dữ liệu khi có, kiểm tra trạng thái dừng khi hết thời gian chờ và thoát khi bị interrupt:

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class TimedConsumer {
    private final BlockingQueue<String> queue = new LinkedBlockingQueue<>();
    private final AtomicBoolean running = new AtomicBoolean(true);

    public void submit(String item) {
        if (item == null) {
            throw new NullPointerException("item");
        }
        queue.offer(item);
    }

    public void stop() {
        running.set(false);
    }

    public void run() {
        try {
            while (running.get()) {
                String item = queue.poll(1, TimeUnit.SECONDS);
                if (item != null) {
                    process(item);
                }
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }

    private void process(String item) {
        System.out.println("Processing " + item);
    }
}
```

Trong ví dụ này, `stop()` cập nhật `running`, nhưng worker có thể mất tối đa khoảng một lần timeout mới quay lại kiểm tra cờ nếu không bị interrupt. Nếu cần dừng nhanh, tầng quản lý thread có thể gọi `interrupt()` lên worker; timed poll sẽ ném `InterruptedException`.

`AtomicBoolean` bảo đảm việc đọc/ghi cờ dừng an toàn giữa các luồng. Queue chịu trách nhiệm đồng bộ việc chuyển phần tử. Hai cơ chế bảo vệ hai loại trạng thái khác nhau.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `remove()` trong vòng lặp khi queue có thể rỗng | Exception xuất hiện như luồng điều khiển bình thường | Dùng `poll()` hoặc `take()` theo nhu cầu |
| Dùng `poll()` rồi coi `null` là producer đã dừng | Bỏ lỡ phần tử có thể được thêm ngay sau đó | Dùng sentinel hoặc giao thức đóng |
| Dùng `take()` nhưng không xử lý interrupt | Worker có thể không phản hồi yêu cầu dừng | Truyền exception hoặc khôi phục cờ interrupt rồi thoát |
| Dùng timed poll nhưng quên xử lý kết quả `null` | Nhầm timeout với dữ liệu | Xử lý nhánh timeout riêng |
| Gọi `isEmpty()` rồi `remove()` | Race condition giữa kiểm tra và lấy | Gọi trực tiếp `poll()`/`take()` |
| Dùng `put(null)` làm tín hiệu dừng | `NullPointerException` | Dùng sentinel khác `null` |
| Nghĩ `poll(timeout)` luôn chờ đủ timeout | Nếu có phần tử, phương thức trả về ngay | Timeout là thời hạn chờ tối đa |
| Nghĩ `remove(Object)` là thao tác lấy đầu queue | Có thể xóa phần tử khớp ở vị trí khác | Phân biệt overload `remove()` và `remove(Object)` |
| Nghĩ một sentinel dừng tất cả consumer | Consumer khác vẫn có thể đang chờ | Gửi tín hiệu theo số consumer hoặc quản lý lifecycle |

## 13. Bài tập tự kiểm tra

1. Tạo một `ArrayBlockingQueue<String>` rỗng. Gọi lần lượt `remove()`, `poll()`, `take()` và `poll(200, TimeUnit.MILLISECONDS)`. Mô tả phương thức nào trả ngay, phương thức nào chờ và phương thức nào ném exception.
2. Thêm một phần tử rồi gọi từng phương thức lấy. Vì sao cả bốn có thể lấy cùng phần tử đầu khi queue chỉ có một phần tử?
3. Viết producer đưa một message vào queue sau 300 mili giây. So sánh kết quả của `poll()` và `poll(1, TimeUnit.SECONDS)`.
4. Viết consumer dùng `take()`. Gọi `interrupt()` trong lúc consumer đang chờ và giải thích exception cùng trạng thái interrupt.
5. Viết một đoạn code dùng `isEmpty()` rồi `remove()`. Mô tả lịch chạy hai consumer có thể làm đoạn code lỗi.
6. Tạo sentinel `STOP` cho một consumer. Mở rộng thành ba consumer và thiết kế cách gửi tín hiệu kết thúc phù hợp.
7. So sánh `remove()` với `remove("job-1")`. Ghi rõ kiểu trả về và phần tử bị xóa trong từng trường hợp.
8. Dùng timed poll để consumer định kỳ kiểm tra trạng thái. Giải thích vì sao timeout không tự bảo đảm thread-safe cho biến trạng thái bên ngoài queue.

## 14. Nguyên tắc áp dụng trong Java hiện đại

- Dùng `remove()` khi queue rỗng là điều kiện bất thường cần báo lỗi ngay.
- Dùng `poll()` khi muốn thử lấy ngay và tự xử lý trường hợp chưa có phần tử.
- Dùng `take()` cho consumer chờ công việc mà không cần polling.
- Dùng `poll(timeout, unit)` khi cần thời gian chờ hữu hạn hoặc điểm kiểm tra định kỳ.
- Luôn xử lý `InterruptedException` theo giao thức dừng của worker.
- Không chèn `null` vào `BlockingQueue`; dùng sentinel hoặc trạng thái kết thúc riêng.
- Không ghép `isEmpty()` với `remove()` như một thao tác nguyên tử.
- Phân biệt queue thread-safe với trạng thái mutable bên trong phần tử; đồng bộ phần tử riêng nếu nhiều luồng cùng sửa nó.

## Tài liệu tham khảo

- [Java SE 25 API – BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html) — hợp đồng các thao tác chèn/lấy, cấm null và thao tác chờ.
- [Java SE 25 API – Queue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html) — ngữ nghĩa remove(), poll(), element() và peek().
- [Java SE 25 API – ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html) — hàng đợi chặn có dung lượng cố định.
- [Java SE 25 API – LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html) — hàng đợi chặn dạng liên kết.
- [Java SE 25 API – Package java.util.concurrent](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html) — memory consistency effects của các tiện ích đồng thời.
