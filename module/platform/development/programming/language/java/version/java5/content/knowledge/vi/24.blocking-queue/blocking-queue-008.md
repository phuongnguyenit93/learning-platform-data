# DelayQueue, Delayed và thời điểm phần tử được lấy

## 1. Bài toán: thêm ngay, lấy khi đến hạn

Một hệ thống có thể cần lưu các phần tử chỉ được xử lý sau một thời điểm: session hết hạn, thông báo đến giờ gửi, cache cần làm mới, retry đã đến hạn hoặc bản ghi cần dọn sau một khoảng thời gian.

`DelayQueue<E extends Delayed>` là một hàng đợi chặn trong Java Collections Framework dành cho kiểu dữ liệu có thời gian trễ. Phần tử có thời điểm hết hạn sớm nhất nằm ở đầu hàng đợi. Consumer chỉ lấy được phần tử khi thời gian trễ của nó đã hết.

Điểm quan trọng:

- Producer có thể **thêm phần tử vào queue ngay lập tức**, dù thời điểm xử lý còn ở tương lai.
- `poll()` chỉ lấy phần tử đã đến hạn; nếu chưa có phần tử nào đến hạn, nó trả `null`.
- `take()` chờ cho tới khi phần tử ở đầu đến hạn.
- `peek()` có thể nhìn thấy phần tử đầu ngay cả khi phần tử đó chưa đến hạn.
- `DelayQueue` không tự chạy công việc; một consumer phải lấy phần tử và thực hiện hành động tương ứng.

Ví dụ khái niệm:

```text
Thời điểm hiện tại: 10:00:00

Queue:
  session-A hết hạn 10:00:10
  session-B hết hạn 10:00:05
  session-C hết hạn 10:00:30

Thứ tự ưu tiên:
  session-B -> session-A -> session-C

10:00:00: producer thêm cả ba phần tử
10:00:05: consumer lấy session-B
10:00:10: consumer lấy session-A
10:00:30: consumer lấy session-C
```

`DelayQueue` và `Delayed` có từ Java 5, vẫn là API chuẩn trong Java hiện đại. Chúng hữu ích khi cần một hàng đợi các sự kiện có thời điểm đủ điều kiện xử lý; với lịch chạy tác vụ tổng quát, `ScheduledExecutorService` thường là abstraction phù hợp hơn.

## 2. DelayQueue và Delayed là gì?

`Delayed` là interface mở rộng `Comparable<Delayed>`. Một phần tử triển khai interface này phải cung cấp thời gian trễ còn lại và thứ tự so sánh:

```java
public interface Delayed extends Comparable<Delayed> {
    long getDelay(TimeUnit unit);
}
```

`DelayQueue<E extends Delayed>` là `BlockingQueue<E>` chỉ cho phép phần tử triển khai `Delayed`:

```java
import java.util.concurrent.DelayQueue;
import java.util.concurrent.Delayed;

DelayQueue<Delayed> queue = new DelayQueue<Delayed>();
```

Mô hình trách nhiệm:

| Thành phần | Trách nhiệm |
|---|---|
| `Delayed` implementation | Giữ deadline hoặc thời điểm hết hạn, trả thời gian còn lại và so sánh thứ tự |
| `DelayQueue` | Sắp phần tử theo thời gian trễ, hỗ trợ producer/consumer đồng thời |
| Producer | Tạo và đưa phần tử vào queue |
| Consumer | Chờ, lấy phần tử đã đến hạn rồi thực hiện công việc |
| Ứng dụng | Xử lý retry, expiration, cleanup hoặc hành động nghiệp vụ |

Queue không biết “session hết hạn” hay “gửi email”. Nó chỉ biết phần tử nào đang có thời gian trễ nhỏ nhất và phần tử nào đã đủ điều kiện được lấy.

## 3. getDelay(TimeUnit): thời gian còn lại đến deadline

`getDelay(unit)` trả về thời gian còn lại trước khi phần tử hết delay, được biểu diễn theo đơn vị yêu cầu:

```java
long remainingMillis = delayed.getDelay(TimeUnit.MILLISECONDS);
long remainingNanos = delayed.getDelay(TimeUnit.NANOSECONDS);
```

Quy ước:

- Giá trị dương: phần tử chưa đến hạn.
- Giá trị bằng 0: đã đến hạn hoặc thời gian còn lại nhỏ hơn độ phân giải của đơn vị được yêu cầu.
- Giá trị âm: deadline đã qua.

`DelayQueue` dùng thời gian trễ để quyết định phần tử nào được lấy. Vì vậy, `getDelay` phải phản ánh deadline thực tế và giảm dần theo thời gian.

Không trả về một con số cố định lúc tạo phần tử. Nếu chỉ lưu `delayMillis = 5000` rồi luôn trả về 5000, queue sẽ nghĩ phần tử không bao giờ đến hạn.

Ví dụ đúng phải tính thời gian còn lại từ deadline:

```java
public long getDelay(TimeUnit unit) {
    long remaining = deadlineNanos - System.nanoTime();
    return unit.convert(remaining, TimeUnit.NANOSECONDS);
}
```

## 4. compareTo(Delayed): xác định phần tử đứng đầu

`Delayed` kế thừa `Comparable<Delayed>` nên implementation phải cung cấp `compareTo`. Thứ tự này cần nhất quán với `getDelay`: phần tử có thời gian còn lại ngắn hơn phải được xếp trước.

Ví dụ:

```java
public int compareTo(Delayed other) {
    long thisDelay = getDelay(TimeUnit.NANOSECONDS);
    long otherDelay = other.getDelay(TimeUnit.NANOSECONDS);

    if (thisDelay < otherDelay) {
        return -1;
    }
    if (thisDelay > otherDelay) {
        return 1;
    }
    return 0;
}
```

Nếu `thisDelay` nhỏ hơn, đối tượng hiện tại đến hạn sớm hơn nên đứng trước.

Trong ứng dụng thực tế, nên có quy tắc tie-breaker nếu hai phần tử có cùng deadline và cần thứ tự xác định. Nếu không, nhiều phần tử có cùng độ trễ có thể được xem là ngang thứ tự; `DelayQueue` không hứa FIFO theo thứ tự thêm vào cho mọi phần tử bằng nhau.

Một comparator sai có thể khiến queue lấy phần tử chưa đến hạn trong khi một phần tử khác đã đến hạn. Do đó, `getDelay` và `compareTo` là hai phần của cùng một hợp đồng, cần được thiết kế và kiểm thử cùng nhau.

## 5. Vì sao nên dùng System.nanoTime() cho deadline?

Để đo thời gian trôi qua, nên dùng `System.nanoTime()` thay vì đồng hồ lịch `System.currentTimeMillis()`.

`currentTimeMillis()` biểu diễn thời gian lịch và có thể bị thay đổi bởi đồng bộ NTP, chỉnh giờ thủ công hoặc thay đổi đồng hồ hệ thống. Nếu deadline được tính bằng đồng hồ lịch, một lần chỉnh đồng hồ có thể khiến phần tử đến hạn sớm hoặc muộn ngoài dự kiến.

`nanoTime()` cung cấp nguồn thời gian đơn điệu phù hợp để tính elapsed time và deadline tương đối. Giá trị trả về không phải timestamp lịch và không có ý nghĩa để hiển thị ngày giờ.

Mẫu:

```java
long delayNanos = TimeUnit.SECONDS.toNanos(30);
long deadlineNanos = System.nanoTime() + delayNanos;

long remainingNanos = deadlineNanos - System.nanoTime();
```

Phép trừ giữa hai giá trị `nanoTime` là cách chuẩn để đo thời gian. Với khoảng thời gian thực tế nhỏ hơn khoảng nửa miền long (xấp xỉ 292 năm), phép tính chênh lệch vẫn hoạt động đúng kể cả khi bộ đếm nano có wrap-around.

Không lưu `System.nanoTime()` vào database như một thời điểm lịch có thể dùng lại sau khi process khởi động lại. Nếu deadline cần tồn tại qua restart hoặc trao đổi giữa máy, lưu timestamp lịch/Instant phù hợp rồi chuyển thành thời lượng tương đối bằng đồng hồ đơn điệu tại runtime.

## 6. Một lớp Delayed bất biến

Ví dụ sau tạo một phần tử có mã và deadline. Các trường quyết định thứ tự là `final`, vì thay đổi deadline khi object đang ở trong heap có thể làm hỏng thứ tự nội bộ.

```java
import java.util.concurrent.Delayed;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public final class ExpiringTask implements Delayed {
    private static final AtomicLong SEQUENCE = new AtomicLong();

    private final String id;
    private final long deadlineNanos;
    private final long sequence;

    public ExpiringTask(String id, long delay, TimeUnit unit) {
        if (id == null || unit == null) {
            throw new NullPointerException();
        }

        long delayNanos = unit.toNanos(delay);
        if (delayNanos < 0) {
            delayNanos = 0;
        }

        this.id = id;
        this.deadlineNanos = System.nanoTime() + delayNanos;
        this.sequence = SEQUENCE.getAndIncrement();
    }

    public String getId() {
        return id;
    }

    @Override
    public long getDelay(TimeUnit unit) {
        long remaining = deadlineNanos - System.nanoTime();
        return unit.convert(remaining, TimeUnit.NANOSECONDS);
    }

    @Override
    public int compareTo(Delayed other) {
        if (other == this) {
            return 0;
        }

        if (other instanceof ExpiringTask) {
            ExpiringTask that = (ExpiringTask) other;
            long difference = deadlineNanos - that.deadlineNanos;

            if (difference < 0) {
                return -1;
            }
            if (difference > 0) {
                return 1;
            }

            if (sequence < that.sequence) {
                return -1;
            }
            if (sequence > that.sequence) {
                return 1;
            }
            return 0;
        }

        long thisDelay = getDelay(TimeUnit.NANOSECONDS);
        long otherDelay = other.getDelay(TimeUnit.NANOSECONDS);

        if (thisDelay < otherDelay) {
            return -1;
        }
        if (thisDelay > otherDelay) {
            return 1;
        }
        return 0;
    }
}
```

Các điểm cần chú ý:

- `deadlineNanos` được tính một lần lúc tạo object.
- `getDelay` trả về chênh lệch giữa deadline và thời gian đơn điệu hiện tại.
- `compareTo` sắp theo deadline; nếu cùng deadline, dùng sequence để tạo thứ tự ổn định trong nhóm task cùng loại.
- Với khoảng delay nhỏ hơn miền chênh lệch an toàn của `nanoTime`, phép trừ deadline hoạt động qua wrap-around.
- Không thay đổi deadline hoặc sequence khi object còn nằm trong queue.

Ví dụ dùng `AtomicLong` để tạo sequence có từ Java 5. Nếu sequence được dùng trong một hệ thống chạy liên tục cực lâu, cần hiểu bộ đếm long có thể wrap-around; trong thực tế số lần thêm cần để xảy ra điều này rất lớn.

## 7. Thêm phần tử: offer, put và add không chờ deadline

Một hiểu lầm thường gặp là `DelayQueue.offer(task)` sẽ chờ đến khi task hết delay mới nhận. Thực tế, producer đưa phần tử vào queue **ngay lập tức**, dù deadline còn xa.

```java
DelayQueue<ExpiringTask> queue =
        new DelayQueue<ExpiringTask>();

queue.offer(new ExpiringTask("session-A", 30, TimeUnit.SECONDS));
queue.put(new ExpiringTask("session-B", 2, TimeUnit.MINUTES));
queue.add(new ExpiringTask("session-C", 5, TimeUnit.SECONDS));

System.out.println(queue.size()); // 3
```

`DelayQueue` không có capacity hữu hạn theo cấu hình thông thường, vì thế:

- `offer(e)` thêm ngay nếu phần tử hợp lệ.
- `put(e)` cũng thêm ngay, không chờ consumer lấy chỗ.
- `offer(e, timeout, unit)` không cần chờ capacity như queue bounded.
- Queue không chấp nhận `null`.
- `remainingCapacity()` trả `Integer.MAX_VALUE` theo hợp đồng của queue không giới hạn.

`put` vẫn khai báo `InterruptedException` do nó triển khai `BlockingQueue`, nhưng thao tác thêm vào DelayQueue không chờ phần tử hết hạn và không chặn vì queue đầy.

**DelayQueue không tạo backpressure bằng capacity.** Nếu producer thêm nhanh hơn consumer xử lý, số phần tử chờ có thể tăng và tiêu tốn bộ nhớ. Ứng dụng cần admission control, giới hạn đầu vào hoặc chính sách dọn dẹp riêng nếu backlog phải bị giới hạn.

## 8. poll(): chỉ lấy phần tử đã đến hạn

`poll()` là thao tác không chờ. Nó trả về và xóa phần tử đầu nếu phần tử đó đã hết delay; nếu queue rỗng hoặc phần tử đầu chưa đến hạn, nó trả `null`.

```java
ExpiringTask task = queue.poll();

if (task == null) {
    System.out.println("Chưa có task nào đến hạn");
} else {
    processExpired(task);
}
```

Điều quan trọng là `poll()` không trả phần tử đầu chỉ vì nó đang đứng đầu heap. Phần tử đầu vẫn có thể còn thời gian chờ.

Nếu muốn kiểm tra phần tử nào đang ở đầu, dù chưa đến hạn, dùng `peek()`. Nếu muốn đợi cho đến khi một phần tử đủ điều kiện, dùng `take()` hoặc `poll(timeout, unit)`.

## 9. peek(): xem đầu queue kể cả khi chưa hết delay

`peek()` trả về phần tử đầu theo thứ tự ưu tiên hiện tại mà không xóa nó. Khác với `poll()`, `peek()` không yêu cầu delay đã hết.

```java
ExpiringTask head = queue.peek();

if (head != null) {
    long remainingMs = head.getDelay(TimeUnit.MILLISECONDS);
    System.out.println("Task đầu còn " + remainingMs + " ms");
}
```

Ví dụ queue có task đến hạn sau 30 giây:

- `peek()` có thể trả task ngay bây giờ.
- `poll()` trả `null` cho tới khi task hết delay.
- `take()` chờ tới khi task đủ điều kiện.

Do đó, `peek()` thích hợp để quan sát deadline sắp tới hoặc hiển thị thời gian còn lại, nhưng không có nghĩa task đã sẵn sàng xử lý.

## 10. take(): chờ cho đến khi phần tử đầu đến hạn

`take()` là thao tác chặn chính của DelayQueue. Nếu queue rỗng, consumer chờ phần tử được thêm. Nếu phần tử đầu chưa đến hạn, consumer chờ khoảng thời gian còn lại. Khi phần tử đến hạn, nó được lấy ra.

```java
try {
    ExpiringTask expired = queue.take();
    processExpired(expired);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
}
```

Một vòng consumer đơn giản:

```java
public final class ExpirationWorker implements Runnable {
    private final DelayQueue<ExpiringTask> queue;

    public ExpirationWorker(DelayQueue<ExpiringTask> queue) {
        this.queue = queue;
    }

    @Override
    public void run() {
        while (!Thread.currentThread().isInterrupted()) {
            try {
                ExpiringTask task = queue.take();
                expire(task);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }
    }

    private void expire(ExpiringTask task) {
        System.out.println("Expire " + task.getId());
    }
}
```

Khi thread bị interrupt trong lúc `take` đang chờ, `take` ném `InterruptedException`. Vòng lặp khôi phục interrupt status; điều kiện vòng lặp sau đó kết thúc. Nếu có tài nguyên cần giải phóng, đặt logic cleanup trong `finally` hoặc lifecycle của worker.

Không nuốt `InterruptedException` rồi tiếp tục chờ vô hạn, vì điều đó làm mất tín hiệu dừng từ ứng dụng.

## 11. poll(timeout, unit): chờ có giới hạn

`poll(timeout, unit)` chờ tối đa thời lượng chỉ định để lấy một phần tử đã hết delay:

```java
try {
    ExpiringTask task =
            queue.poll(2, TimeUnit.SECONDS);

    if (task == null) {
        System.out.println("Không có task đến hạn trong thời gian chờ");
    } else {
        processExpired(task);
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
}
```

Phương thức có thể trở về `null` trong hai tình huống:

- Queue không có phần tử nào đến hạn trong thời gian chờ.
- Thời gian chờ đã hết trước khi phần tử đầu đến hạn.

Đây là timeout của **thao tác lấy phần tử**, không hủy hoặc xóa các phần tử đang nằm trong queue. Sau khi caller nhận `null`, các phần tử đó vẫn có thể đến hạn về sau.

## 12. Bảng so sánh các thao tác

| Thao tác | Có chờ không? | Có yêu cầu delay hết không? | Xóa phần tử? |
|---|---|---|---|
| `offer(e)` | Không | Không | Thêm |
| `put(e)` | Không chờ capacity | Không | Thêm |
| `poll()` | Không | Có | Có nếu đã đến hạn |
| `peek()` | Không | Không | Không |
| `take()` | Có | Có | Có |
| `poll(timeout, unit)` | Có giới hạn | Có | Có nếu đến hạn trong thời gian chờ |
| `remove(Object)` | Không | Không | Có nếu tìm thấy phần tử |

Phân biệt `remove(Object)` với `poll()`:

- `poll()` chỉ lấy phần tử đầu đã đến hạn.
- `remove(object)` có thể xóa phần tử được chỉ định ngay cả khi delay của nó chưa hết.
- `peek()` chỉ quan sát phần tử đầu, không phải phép xác nhận đã đến hạn.

Với `drainTo`, queue chuyển các phần tử **đang khả dụng**, tức các phần tử đã hết delay; nó không lấy các phần tử còn đang chờ hạn.

## 13. Queue được sắp xếp theo deadline, không phải thứ tự thêm

`DelayQueue` dùng thứ tự do `compareTo` của phần tử `Delayed` cung cấp. Phần tử có thời gian còn lại ngắn nhất đứng đầu.

Ví dụ producer thêm theo thứ tự C, A, B:

```java
queue.offer(new ExpiringTask("C", 30, TimeUnit.SECONDS));
queue.offer(new ExpiringTask("A", 5, TimeUnit.SECONDS));
queue.offer(new ExpiringTask("B", 15, TimeUnit.SECONDS));
```

Thứ tự đủ điều kiện lấy sẽ là A, B, C, không phải C, A, B.

Sơ đồ:

```text
Producer thêm: C(30s), A(5s), B(15s)

Heap ưu tiên:
       A(5s)
       /   \
   C(30s)  B(15s)

Khi hết hạn:
  A -> B -> C
```

Đây là thứ tự theo deadline. Nếu hai task có deadline giống nhau, muốn FIFO thì cần sequence tie-breaker trong `compareTo`. Không nên giả định DelayQueue tự đảm bảo thứ tự thêm giữa mọi phần tử có cùng thời gian.

## 14. Iterator và size không phản ánh danh sách đã đến hạn

`size()` đếm **tất cả phần tử đang lưu trong queue**, bao gồm cả phần tử chưa hết delay.

```java
int allTasks = queue.size();
ExpiringTask head = queue.peek();

System.out.println("Tổng task đang lưu: " + allTasks);
System.out.println("Task đầu còn: " +
        (head == null ? "none" :
         head.getDelay(TimeUnit.MILLISECONDS) + " ms"));
```

Iterator của `DelayQueue` không bảo đảm duyệt theo thứ tự ưu tiên. Không dùng vòng `for-each` để giả định các task xuất hiện theo deadline tăng dần.

```java
for (ExpiringTask task : queue) {
    // Không được giả định vòng lặp theo thứ tự deadline.
    inspect(task);
}
```

Nếu cần xử lý theo deadline, dùng `take()` hoặc `poll()` lặp lại. Nếu cần một snapshot được sắp xếp để hiển thị, sao chép phần tử sang list rồi sắp xếp bằng comparator nhất quán với deadline.

`remainingCapacity()` trả `Integer.MAX_VALUE`; vì queue không giới hạn, tỷ lệ sử dụng capacity không có ý nghĩa như ở `ArrayBlockingQueue`.

## 15. Cập nhật deadline: không sửa khóa khi object còn trong queue

Một lỗi nguy hiểm là thay đổi trường deadline của phần tử sau khi đã thêm vào DelayQueue:

```java
// Thiết kế không an toàn:
task.setDeadlineNanos(newDeadline);
```

Queue đã sắp xếp object theo deadline cũ. Nếu deadline thay đổi mà heap không được sắp xếp lại, phần tử có thể nằm sai vị trí:

- Task mới đến hạn sớm hơn nhưng vẫn nằm phía dưới.
- Consumer chờ theo deadline cũ ở đầu queue.
- Task đến hạn có thể bị xử lý muộn.
- Kết quả của `compareTo` có thể không còn phù hợp với cấu trúc hiện tại.

Cách đơn giản, an toàn hơn:

1. Tạo phần tử mới bất biến với deadline mới.
2. Xóa phần tử cũ khỏi queue bằng `remove(old)` nếu nó vẫn còn đó.
3. Thêm phần tử mới bằng `offer(new)`.
4. Dùng ID/version để bỏ qua bản ghi cũ nếu consumer đã lấy nó trước lúc xóa.

Ví dụ:

```java
ExpiringTask oldTask = currentById.get("session-A");

if (oldTask != null) {
    queue.remove(oldTask);
}

ExpiringTask replacement =
        new ExpiringTask("session-A", 60, TimeUnit.SECONDS);

currentById.put("session-A", replacement);
queue.offer(replacement);
```

Đoạn code khái niệm cần được bảo vệ bằng một giao thức đồng bộ nếu nhiều thread cùng gia hạn hoặc consumer cùng xử lý session. `remove` và `offer` không tạo thành một transaction nguyên tử.

## 16. Hủy hoặc thay lịch an toàn bằng version

Trong hệ thống có nhiều yêu cầu gia hạn session, một consumer có thể lấy task cũ đúng lúc producer thay deadline. Chỉ dựa vào `remove` là chưa đủ để loại bỏ race giữa thao tác lấy và thao tác cập nhật.

Một chiến lược phổ biến là gắn version:

```java
final class SessionExpiry implements Delayed {
    private final String sessionId;
    private final long version;
    private final long deadlineNanos;

    SessionExpiry(String sessionId, long version, long delay, TimeUnit unit) {
        this.sessionId = sessionId;
        this.version = version;
        this.deadlineNanos =
                System.nanoTime() + unit.toNanos(delay);
    }

    public String getSessionId() {
        return sessionId;
    }

    public long getVersion() {
        return version;
    }

    @Override
    public long getDelay(TimeUnit unit) {
        return unit.convert(
                deadlineNanos - System.nanoTime(),
                TimeUnit.NANOSECONDS);
    }

    @Override
    public int compareTo(Delayed other) {
        long a = getDelay(TimeUnit.NANOSECONDS);
        long b = other.getDelay(TimeUnit.NANOSECONDS);
        if (a < b) return -1;
        if (a > b) return 1;

        if (other instanceof SessionExpiry) {
            SessionExpiry that = (SessionExpiry) other;
            int byId = sessionId.compareTo(that.sessionId);
            if (byId != 0) return byId;
            return version < that.version ? -1 :
                    (version > that.version ? 1 : 0);
        }
        return 0;
    }
}
```

Khi consumer lấy task:

```java
SessionExpiry expiry = queue.take();

Long currentVersion = versions.get(expiry.getSessionId());

if (currentVersion != null
        && currentVersion.longValue() == expiry.getVersion()) {
    expireSession(expiry.getSessionId());
} else {
    // Task cũ đã được thay bằng version mới; bỏ qua.
}
```

Version ngăn task cũ hết hạn làm ảnh hưởng trạng thái mới. Trong ứng dụng thật, cập nhật version và trạng thái session phải được đồng bộ hoặc thực hiện qua một kho dữ liệu có atomic operation phù hợp. `DelayQueue` chỉ sắp lịch, không cung cấp transaction giữa queue và map.

## 17. DelayQueue không phải ScheduledExecutorService

Hai API đều có khái niệm thời gian, nhưng mục tiêu khác nhau:

| Tiêu chí | `DelayQueue` | `ScheduledExecutorService` |
|---|---|---|
| Vai trò | Hàng đợi phần tử có delay | Thực thi task theo lịch |
| Phần tử | Phải implement `Delayed` | `Runnable` hoặc `Callable<V>` |
| Consumer | Ứng dụng tự viết bằng `take/poll` | Executor quản lý worker |
| Lịch lặp | Tự xây logic reschedule | Có `scheduleAtFixedRate` và `scheduleWithFixedDelay` |
| Hủy | Xóa phần tử hoặc quản lý trạng thái/version | `ScheduledFuture.cancel` |
| Xử lý exception | Consumer/ứng dụng tự xử lý | Future của scheduled task lưu trạng thái hoàn tất bất thường |
| Phù hợp | Expiration queue, retry queue, deadline event | Timer tác vụ và công việc định kỳ |

Nếu chỉ cần chạy một tác vụ sau 30 giây, `ScheduledExecutorService.schedule` thường đơn giản và an toàn hơn tự tạo DelayQueue cùng consumer.

`DelayQueue` phù hợp hơn khi queue là một phần của mô hình dữ liệu: ứng dụng cần quản lý nhiều đối tượng hết hạn, phối hợp consumer riêng, hủy/thay deadline theo ID hoặc tích hợp một expiration pipeline.

## 18. DelayQueue không cung cấp backpressure

`DelayQueue` không giới hạn số phần tử bằng capacity hữu hạn. Producer có thể tiếp tục thêm task ngay cả khi consumer xử lý chậm.

Điều đó có nghĩa:

- `offer` không phải điểm kiểm soát tải.
- `put` không chờ consumer lấy phần tử.
- `remainingCapacity` không phản ánh một giới hạn thực tế của heap.
- Queue có thể giữ nhiều object và tham chiếu tới dữ liệu liên quan.
- Nếu task có deadline xa, chúng có thể nằm trong queue lâu và chiếm bộ nhớ.

Nếu hệ thống cần giới hạn backlog, hãy đặt admission control trước khi thêm:

- Giới hạn số session/lịch đang hoạt động.
- Dùng semaphore để giới hạn số đăng ký.
- Từ chối hoặc gộp lịch trùng theo key.
- Xóa lịch cũ khi gia hạn hoặc khi entity kết thúc.
- Đo queue size và đặt ngưỡng vận hành ở tầng ứng dụng.

Không nên dùng `remainingCapacity()` của DelayQueue như một quota. Nó trả giá trị lớn theo hợp đồng queue không giới hạn.

## 19. Consumer nhiều thread và tính an toàn đồng thời

`DelayQueue` là một concurrent blocking queue: nhiều producer có thể thêm phần tử và nhiều consumer có thể chờ lấy phần tử. Các thao tác queue được đồng bộ theo hợp đồng thread-safe.

Tuy nhiên, thread-safe của queue không đồng nghĩa mọi trạng thái liên quan cũng thread-safe:

- Map tra cứu theo ID cần cấu trúc concurrent hoặc khóa riêng.
- Trạng thái session cần atomic update hoặc đồng bộ.
- Đối tượng `Delayed` nên bất biến trong khi ở queue.
- Consumer cần idempotency nếu xử lý expiration có thể được retry.
- Nếu nhiều consumer cùng nhận task, mỗi phần tử chỉ được lấy khỏi queue bởi một consumer, nhưng nghiệp vụ phía sau vẫn cần xử lý lỗi và tính lặp an toàn.

Ví dụ consumer loop nhiều worker:

```java
public final class ExpiryConsumer implements Runnable {
    private final DelayQueue<ExpiringTask> queue;

    public ExpiryConsumer(DelayQueue<ExpiringTask> queue) {
        this.queue = queue;
    }

    @Override
    public void run() {
        while (!Thread.currentThread().isInterrupted()) {
            try {
                ExpiringTask task = queue.take();
                process(task);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }
    }

    private void process(ExpiringTask task) {
        // Xử lý idempotent; kiểm tra version/trạng thái nghiệp vụ.
    }
}
```

Có thể submit nhiều instance `ExpiryConsumer` vào executor. Nếu task xử lý nặng, nhiều consumer có thể tăng throughput; nhưng cần tránh làm quá tải database hoặc dịch vụ phụ thuộc.

## 20. Độ phức tạp và hiệu năng

`DelayQueue` trong JDK được triển khai dựa trên cấu trúc heap ưu tiên. Có thể dùng các ước lượng thực tế sau để dự đoán chi phí, nhưng đây không phải cam kết Big-O bắt buộc cho mọi implementation của interface:

| Thao tác | Độ phức tạp thường gặp | Lý do |
|---|---|---|
| `offer/add` | `O(log n)` | Chèn vào heap và điều chỉnh vị trí |
| `peek` | `O(1)` | Đọc phần tử đầu heap |
| `poll` lấy phần tử đến hạn | `O(log n)` | Lấy gốc và khôi phục heap |
| `take` | `O(log n)` cho phần lấy, cộng thời gian chờ | Chờ deadline rồi loại gốc |
| `remove(Object)` | `O(n)` thường gặp | Tìm phần tử tùy ý trong heap rồi sửa cấu trúc |
| `size` | `O(1)` thường gặp | Đọc số lượng phần tử |

Các yếu tố khác:

- `compareTo` được gọi nhiều lần khi thêm/lấy; nên rẻ và ổn định.
- Queue có thể giữ nhiều phần tử chưa đến hạn; bộ nhớ tăng theo tổng số phần tử, không chỉ số phần tử đã đến hạn.
- Nhiều task có cùng deadline cần tie-breaker nếu nghiệp vụ yêu cầu thứ tự xác định.
- Consumer xử lý lâu sau khi `take` làm giảm tốc độ lấy phần tử, dù queue vẫn thread-safe.
- Việc gọi `remove(Object)` thường xuyên để gia hạn/hủy có thể tốn kém; version/lazy invalidation có thể phù hợp hơn khi được thiết kế cẩn thận.

## 21. Ví dụ hoàn chỉnh: expiration worker

Ví dụ sau kết hợp DelayQueue với consumer. Task hết hạn được lấy ra rồi xử lý; producer có thể thêm deadline mới bất kỳ lúc nào.

```java
import java.util.concurrent.DelayQueue;
import java.util.concurrent.Delayed;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

final class SessionExpiry implements Delayed {
    private static final AtomicLong SEQUENCE = new AtomicLong();

    private final String sessionId;
    private final long deadlineNanos;
    private final long sequence;

    SessionExpiry(String sessionId, long delay, TimeUnit unit) {
        this.sessionId = sessionId;
        long nanos = unit.toNanos(delay);
        if (nanos < 0) {
            nanos = 0;
        }
        this.deadlineNanos = System.nanoTime() + nanos;
        this.sequence = SEQUENCE.getAndIncrement();
    }

    String getSessionId() {
        return sessionId;
    }

    @Override
    public long getDelay(TimeUnit unit) {
        return unit.convert(
                deadlineNanos - System.nanoTime(),
                TimeUnit.NANOSECONDS);
    }

    @Override
    public int compareTo(Delayed other) {
        if (other == this) {
            return 0;
        }

        if (other instanceof SessionExpiry) {
            SessionExpiry that = (SessionExpiry) other;
            long diff = deadlineNanos - that.deadlineNanos;

            if (diff < 0) return -1;
            if (diff > 0) return 1;

            if (sequence < that.sequence) return -1;
            if (sequence > that.sequence) return 1;
            return 0;
        }

        long a = getDelay(TimeUnit.NANOSECONDS);
        long b = other.getDelay(TimeUnit.NANOSECONDS);
        return a < b ? -1 : (a > b ? 1 : 0);
    }
}

public final class SessionExpiryDemo {
    public static void main(String[] args) {
        final DelayQueue<SessionExpiry> queue =
                new DelayQueue<SessionExpiry>();

        Thread consumer = new Thread(new Runnable() {
            @Override
            public void run() {
                while (!Thread.currentThread().isInterrupted()) {
                    try {
                        SessionExpiry expiry = queue.take();
                        System.out.println(
                                "Expire session " + expiry.getSessionId());
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    }
                }
            }
        }, "session-expiry-worker");

        consumer.start();

        boolean interrupted = false;
        try {
            queue.offer(new SessionExpiry(
                    "session-A", 10, TimeUnit.SECONDS));
            queue.offer(new SessionExpiry(
                    "session-B", 3, TimeUnit.SECONDS));
            queue.offer(new SessionExpiry(
                    "session-C", 7, TimeUnit.SECONDS));

            // Chờ ví dụ chạy qua các deadline.
            Thread.sleep(12000);
        } catch (InterruptedException ex) {
            interrupted = true;
        } finally {
            consumer.interrupt();
            try {
                consumer.join();
            } catch (InterruptedException ex) {
                interrupted = true;
            }
            if (interrupted) {
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Kết quả xử lý dự kiến theo deadline: session-B, session-C, session-A. Thời điểm thực tế có thể muộn hơn deadline do lịch thread và thời gian xử lý; DelayQueue chỉ bảo đảm không lấy phần tử trước khi delay hết theo hợp đồng.

Ví dụ minh họa cần thêm lifecycle thật trong ứng dụng: giữ tham chiếu tới consumer thread, interrupt và join khi đóng service; nếu consumer gọi tài nguyên bên ngoài, xử lý cleanup và lỗi riêng.

## 22. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ `offer` đợi tới deadline | Producer bị hiểu sai về semantics | Offer thêm ngay; consumer mới chờ |
| Dùng `poll()` để chờ phần tử đến hạn | Nhận null khi chưa đến hạn | Dùng `take()` hoặc `poll(timeout)` |
| Nghĩ `peek()` chỉ trả phần tử đã hết hạn | Hiểu sai thời điểm xử lý | Peek trả head kể cả khi chưa đến hạn |
| Trả delay cố định | Task không bao giờ hoặc đến hạn sai | Tính remaining từ deadline |
| Dùng currentTimeMillis cho thời lượng | Bị ảnh hưởng bởi thay đổi clock | Dùng nanoTime cho deadline tương đối |
| Thay deadline khi object còn trong heap | Heap order bị hỏng | Remove/reinsert hoặc dùng version |
| Nghĩ iterator theo deadline | Xử lý sai thứ tự | Dùng take/poll; iterator không đảm bảo thứ tự |
| Nghĩ size chỉ đếm task đến hạn | Đánh giá sai backlog | Size đếm cả task chưa đến hạn |
| Nghĩ DelayQueue có capacity giới hạn | Backlog có thể tăng vô hạn | Admission control ở tầng ứng dụng |
| Nghĩ DelayQueue tự thực thi task | Không có consumer nên task nằm mãi | Viết consumer hoặc dùng ScheduledExecutorService |
| Bỏ qua interrupt trong take | Worker khó dừng khi shutdown | Khôi phục interrupt và thoát vòng lặp |
| Comparator không nhất quán với getDelay | Phần tử có thể được lấy sai thứ tự | Kiểm thử cả deadline và compareTo |

## 23. Bài thực hành

**Bối cảnh:** Một dịch vụ quản lý session cần tự động xử lý session hết hạn. Session có thể được gia hạn trước deadline, và nhiều consumer cùng xử lý expiration.

### Bài A — Xây dựng Delayed implementation

1. Tạo class `SessionExpiry implements Delayed`.
2. Lưu session ID và deadline được tính bằng `System.nanoTime()`.
3. Cài `getDelay(TimeUnit)` và `compareTo(Delayed)`.
4. Thêm ba phần tử với delay 2, 5 và 1 giây.
5. Xác minh thứ tự `take` theo deadline.

### Bài B — So sánh poll, peek và take

1. Thêm một task có delay 3 giây.
2. Gọi `peek` ngay sau khi thêm và ghi nhận phần tử vẫn quan sát được.
3. Gọi `poll` ngay và kiểm tra có thể nhận `null`.
4. Gọi `take` và đo thời gian chờ.
5. Gọi `poll(1, SECONDS)` với task có delay dài hơn và giải thích kết quả null.

### Bài C — Gia hạn session

1. Thêm task hết hạn sau 5 giây.
2. Sau 2 giây, thay deadline thành 10 giây tính từ lúc gia hạn.
3. Dùng remove/reinsert hoặc version để task cũ không xóa session mới.
4. Tạo tình huống consumer lấy task cũ đồng thời với producer gia hạn.
5. Đề xuất đồng bộ trạng thái session để xử lý race.

### Bài D — Nhiều consumer

1. Tạo hai hoặc nhiều consumer gọi `take` trên cùng DelayQueue.
2. Thêm nhiều task có deadline khác nhau.
3. Xác minh một phần tử chỉ được lấy khỏi queue một lần.
4. Thử interrupt consumer khi queue rỗng và khi đang chờ deadline.
5. Thiết kế cleanup và shutdown của worker.

### Bài E — So sánh với ScheduledExecutorService

Viết cùng một yêu cầu “xóa session sau 30 giây” bằng `DelayQueue` và `ScheduledExecutorService.schedule`. So sánh:

- Phần nào phải tự quản lý với DelayQueue?
- API nào phù hợp khi chỉ cần thực thi một lần?
- Cách nào phù hợp khi cần tra cứu/hủy/thay deadline theo ID?
- Cả hai xử lý cancellation và lifecycle ra sao?

**Tiêu chí hoàn thành:** giải thích đúng semantics của `offer`/`poll`/`peek`/`take`, cài được Delayed theo deadline đơn điệu, giữ compareTo nhất quán, xử lý gia hạn/hủy an toàn và biết khi nào nên dùng scheduler cấp cao hơn.

## 24. Ghi nhớ trọng tâm

- `Delayed` mở rộng `Comparable<Delayed>`; `getDelay(unit)` trả thời gian còn lại và `compareTo` xác định deadline ưu tiên.
- `DelayQueue` là `BlockingQueue` không giới hạn chứa các phần tử `Delayed`; producer thêm phần tử ngay cả khi deadline còn ở tương lai.
- `poll()` chỉ lấy phần tử đã đến hạn; `take()` chờ đến khi có phần tử hết hạn; `poll(timeout)` chờ có giới hạn.
- `peek()` có thể trả phần tử đầu dù nó chưa hết delay; `size()` đếm tất cả phần tử, không chỉ phần tử đến hạn.
- Thứ tự dựa trên deadline, không phải thứ tự thêm; iterator không bảo đảm duyệt theo deadline.
- Dùng `System.nanoTime()` để tính deadline tương đối; không dùng timestamp đơn điệu làm thời gian lịch lưu qua restart.
- Giữ deadline và khóa so sánh bất biến khi object nằm trong queue; cập nhật bằng remove/reinsert hoặc versioning.
- `cancel` hoặc gia hạn không tự tạo transaction với map trạng thái nghiệp vụ; cần đồng bộ và idempotency riêng.
- DelayQueue không giới hạn backlog và không cung cấp backpressure; cần admission control ở tầng ứng dụng.
- DelayQueue chỉ lưu và phát hành phần tử đến hạn; consumer phải tự thực thi công việc.
- Với lịch tác vụ thông thường, ưu tiên đánh giá `ScheduledExecutorService`; dùng DelayQueue khi cần mô hình hàng đợi expiration/deadline riêng.

### Tài liệu tham khảo chuẩn

- [Java SE API — DelayQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/DelayQueue.html)
- [Java SE API — Delayed](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Delayed.html)
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [Java SE API — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html)
- [Java SE API — System.nanoTime()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#nanoTime())
- [Java SE API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html)
