# Ngắt luồng đang chờ và quản lý thời hạn

## 1. Vì sao BlockingQueue cần được hiểu cùng interruption và timeout?

Trong mô hình producer/consumer, một luồng có thể phải chờ vì hàng đợi đang rỗng hoặc đã đầy:

- Consumer gọi `take()` khi chưa có phần tử và cần chờ producer đưa công việc vào.
- Producer gọi `put()` khi hàng đợi có giới hạn đã đầy và cần chờ consumer lấy bớt phần tử.
- Một request chỉ được phép chờ tối đa một khoảng thời gian, sau đó phải trả trạng thái timeout.
- Ứng dụng cần dừng worker khi shutdown hoặc khi tác vụ bị hủy.

`BlockingQueue<E>` cung cấp các thao tác chờ có thể bị ngắt và các overload chờ có giới hạn thời gian. Đây là phần quan trọng của API `java.util.concurrent` được giới thiệu từ Java 5 và vẫn được sử dụng trong Java hiện đại.

Bài thuộc chương **BlockingQueue** của module `JAVA_VERSION_JAVA5`. Trọng tâm là hiểu `InterruptedException`, cờ interrupt, các phương thức `put`/`take`/`offer(timeout)`/`poll(timeout)`, phân biệt timeout với interruption và xây dựng deadline có tổng thời gian chờ được kiểm soát.

Điểm cốt lõi: **interrupt là tín hiệu yêu cầu luồng hợp tác dừng hoặc đổi hướng; timeout là giới hạn thời gian chờ của một thao tác.** Hai cơ chế có liên quan nhưng không thay thế nhau.

## 2. Các thao tác BlockingQueue có thể chờ và bị ngắt

`BlockingQueue` cung cấp bốn phương thức thường dùng khi cần chờ:

| Phương thức | Khi nào chờ? | Khi nào kết thúc? | Ngoại lệ |
| --- | --- | --- | --- |
| `put(e)` | Queue đầy | Có chỗ để thêm phần tử | `InterruptedException` |
| `take()` | Queue rỗng | Có phần tử để lấy | `InterruptedException` |
| `offer(e, timeout, unit)` | Queue đầy | Thêm được phần tử hoặc hết thời gian | `InterruptedException` |
| `poll(timeout, unit)` | Queue rỗng | Lấy được phần tử hoặc hết thời gian | `InterruptedException` |

Các phương thức không chờ có hành vi khác:

| Phương thức | Hành vi khi không thể thực hiện ngay |
| --- | --- |
| `offer(e)` | Trả `false` nếu không có chỗ |
| `poll()` | Trả `null` nếu queue rỗng |
| `peek()` | Trả `null` nếu queue rỗng |
| `add(e)` | Ném `IllegalStateException` nếu không thể thêm do giới hạn dung lượng |

Ví dụ với queue có giới hạn:

```java
BlockingQueue<String> queue =
        new ArrayBlockingQueue<String>(10);

queue.put("job-1");                  // Có thể chờ nếu queue đầy.
String job = queue.take();           // Có thể chờ nếu queue rỗng.

boolean accepted =
        queue.offer("job-2", 500, TimeUnit.MILLISECONDS);

String next =
        queue.poll(500, TimeUnit.MILLISECONDS);
```

`put` và `take` chờ cho tới khi điều kiện được đáp ứng hoặc luồng bị ngắt. Hai overload có timeout chờ trong khoảng thời gian tối đa được chỉ định rồi trả kết quả không thành công nếu hết thời gian.

### 2.1. Timeout không áp dụng giống nhau cho queue có giới hạn và không giới hạn

`ArrayBlockingQueue` có dung lượng cố định. Khi đầy, `put` hoặc `offer(timeout)` có thể phải chờ consumer lấy phần tử.

`LinkedBlockingQueue` có thể được tạo với capacity tường minh:

```java
BlockingQueue<Job> bounded =
        new LinkedBlockingQueue<Job>(500);
```

Nếu tạo `new LinkedBlockingQueue<Job>()`, capacity mặc định rất lớn (giới hạn bởi `Integer.MAX_VALUE`). Trong điều kiện bình thường, `put` thường không phải chờ vì queue đầy; tuy nhiên queue vẫn tiêu thụ bộ nhớ theo số phần tử được tích lũy và ứng dụng vẫn có nguy cơ cạn heap.

Do đó, muốn dùng timeout để điều tiết producer, hãy chọn queue có giới hạn phù hợp. Queue gần như không giới hạn không tự tạo backpressure hữu ích chỉ vì producer gọi `put`.

## 3. Interruption là tín hiệu hợp tác

Trong Java, mỗi thread có trạng thái interrupt. Thread khác có thể gọi:

```java
worker.interrupt();
```

Lời gọi này **không cưỡng bức dừng thread**. Nó đặt tín hiệu interrupt để thread đích có cơ hội nhận biết và kết thúc công việc theo cách an toàn.

Nếu thread đang chờ trong `BlockingQueue.take()`, `put()`, `poll(timeout)` hoặc `offer(timeout)`, thao tác chờ có thể kết thúc bằng `InterruptedException`. Khi ngoại lệ này được ném, trạng thái interrupt của thread bị xóa (cleared).

Ví dụ:

```java
try {
    Job job = queue.take();
    process(job);
} catch (InterruptedException ex) {
    // Thread đã nhận yêu cầu interrupt trong lúc chờ.
    Thread.currentThread().interrupt();
    return;
}
```

Trong ví dụ, khôi phục cờ interrupt trước khi thoát giúp tầng gọi cao hơn còn nhận biết yêu cầu dừng. Nếu phương thức hiện tại có thể khai báo `throws InterruptedException`, thường nên truyền ngoại lệ lên để caller quyết định chính sách dừng.

### 3.1. Phân biệt isInterrupted() và Thread.interrupted()

Hai cách kiểm tra trạng thái interrupt có hành vi khác nhau:

| API | Kiểm tra thread nào? | Có xóa cờ interrupt? |
| --- | --- | --- |
| `Thread.currentThread().isInterrupted()` | Thread hiện tại | Không |
| `Thread.interrupted()` | Thread hiện tại | Có |
| `someThread.isInterrupted()` | Thread được tham chiếu | Không |

Ví dụ:

```java
if (Thread.currentThread().isInterrupted()) {
    // Cờ vẫn được giữ nguyên.
}

if (Thread.interrupted()) {
    // Phát hiện interrupt và đồng thời xóa cờ của thread hiện tại.
}
```

`Thread.interrupted()` là phương thức static và kiểm tra thread hiện tại, không phải thread bất kỳ. Vì nó xóa trạng thái interrupt, không gọi tùy tiện nếu code phía sau còn cần tín hiệu đó.

### 3.2. Vì sao InterruptedException thường làm cờ interrupt bị xóa?

Các phương thức chờ có thể ném `InterruptedException` để báo rằng luồng bị ngắt trong khi chờ. Theo hợp đồng của ngoại lệ này, trạng thái interrupt được xóa khi ngoại lệ được ném.

Điều đó cho phép code bắt ngoại lệ quyết định:

- Truyền ngoại lệ lên tầng gọi.
- Khôi phục cờ bằng `Thread.currentThread().interrupt()` rồi kết thúc.
- Chuyển yêu cầu ngắt thành trạng thái hủy nghiệp vụ phù hợp.

Nếu bắt ngoại lệ rồi tiếp tục vòng lặp mà không truyền hoặc khôi phục interrupt, ứng dụng đã làm mất tín hiệu dừng ban đầu.

### 3.3. Không nuốt interruption và không tạo vòng lặp lỗi

Cách sai:

```java
while (true) {
    try {
        Job job = queue.take();
        process(job);
    } catch (InterruptedException ex) {
        // Sai: bỏ qua tín hiệu interrupt rồi tiếp tục chờ.
    }
}
```

Khi thread bị interrupt, `take()` ném ngoại lệ và xóa cờ. Vòng lặp quay lại gọi `take()`, tiếp tục chờ như chưa có yêu cầu dừng. Worker có thể không kết thúc khi executor đang shutdown.

Một biến thể còn tệ hơn là khôi phục cờ nhưng không thoát vòng lặp:

```java
while (true) {
    try {
        Job job = queue.take();
        process(job);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        // Sai nếu tiếp tục vòng lặp mà không có điều kiện thoát.
    }
}
```

Vì cờ vẫn được đặt, lần gọi interruptible tiếp theo có thể ném `InterruptedException` ngay lập tức; vòng lặp có nguy cơ quay nhanh và tiêu thụ CPU.

Cách xử lý đúng thường là kết thúc vòng lặp:

```java
while (!Thread.currentThread().isInterrupted()) {
    try {
        Job job = queue.take();
        process(job);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        break;
    }
}
```

Nếu tác vụ cần dọn dẹp tài nguyên, dùng `finally` hoặc cấu trúc quản lý tài nguyên thích hợp trước khi thread kết thúc.

## 4. Ba kết quả khác nhau: có phần tử, timeout và interruption

Với `poll(timeout, unit)`, caller cần phân biệt ba tình huống:

1. **Có phần tử:** phương thức trả về phần tử khác `null`.
2. **Timeout:** hết thời gian chờ mà không có phần tử; phương thức trả `null`.
3. **Interruption:** thread bị ngắt trong lúc chờ; phương thức ném `InterruptedException`.

Ví dụ:

```java
try {
    Job job = queue.poll(2, TimeUnit.SECONDS);

    if (job == null) {
        System.out.println("Hết thời gian chờ, chưa có job");
    } else {
        process(job);
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Không dùng `null` để biểu diễn interruption. `BlockingQueue` không cho phép thêm phần tử `null`, nên `null` từ timed `poll` có thể biểu diễn rõ trường hợp không có phần tử trong thời gian chờ.

Tương tự, với `offer(e, timeout, unit)`:

- `true`: phần tử đã được thêm vào queue.
- `false`: hết thời gian mà không có chỗ để thêm.
- `InterruptedException`: thread bị ngắt trong lúc chờ chỗ trống.

### 4.1. Phân biệt timeout của thao tác với deadline nghiệp vụ

Một timeout cho một lời gọi chỉ giới hạn thời gian chờ của lời gọi đó. Nếu ứng dụng thực hiện nhiều bước nối tiếp, đặt timeout đầy đủ cho từng bước có thể khiến tổng thời gian vượt xa deadline nghiệp vụ.

Ví dụ, hai lần chờ đều có timeout 2 giây có thể tiêu tốn gần 4 giây nếu mỗi lần đều chờ hết hạn. Nếu toàn bộ quy trình chỉ được phép mất tối đa 2 giây, cần một deadline chung rồi tính thời gian còn lại trước mỗi bước chờ.

## 5. Dùng timeout đúng cách với offer và poll

### 5.1. Producer chờ có giới hạn khi queue đầy

`offer(e, timeout, unit)` cho phép producer đợi chỗ trống trong một khoảng thời gian:

```java
boolean accepted = queue.offer(
        job,
        300,
        TimeUnit.MILLISECONDS
);

if (!accepted) {
    recordQueueFull();
}
```

Cách này hữu ích khi producer có thể chờ ngắn để hấp thụ biến động tải, nhưng cần từ chối hoặc fallback khi queue vẫn đầy.

Không nên tự viết vòng lặp gọi `offer(e)` liên tục:

```java
// Không nên: busy spin khi queue đầy.
while (!queue.offer(job)) {
    // quay liên tục
}
```

Dùng timed `offer` hoặc `put` để thread chờ theo cơ chế đồng bộ của queue thay vì đốt CPU.

### 5.2. Consumer chờ có giới hạn khi queue rỗng

`poll(timeout, unit)` cho phép consumer chờ có giới hạn:

```java
Job job = queue.poll(1, TimeUnit.SECONDS);

if (job == null) {
    checkWorkerIdlePolicy();
} else {
    process(job);
}
```

Điều này hữu ích khi worker cần định kỳ kiểm tra trạng thái khác sau một khoảng không có công việc. Tuy nhiên, nếu chỉ cần chờ công việc và không có hành động định kỳ nào, `take()` đơn giản và tiết kiệm hơn việc thức dậy theo chu kỳ.

### 5.3. Đừng dùng sleep để thay cho timed queue operation

Mẫu kém hiệu quả:

```java
while (queue.isEmpty()) {
    Thread.sleep(100);
}

Job job = queue.poll();
```

Giữa `isEmpty()` và `poll()`, trạng thái queue có thể đổi do thread khác. Mã này còn tạo độ trễ polling và quản lý interrupt riêng.

Nếu cần đợi phần tử, dùng `take()` hoặc `poll(timeout, unit)`. Các thao tác này kết hợp điều kiện queue với cơ chế chờ một cách đúng đắn.

## 6. Quản lý deadline tổng bằng System.nanoTime()

`System.currentTimeMillis()` biểu diễn thời gian lịch (wall-clock time), có thể thay đổi do đồng bộ đồng hồ, cấu hình hệ thống hoặc điều chỉnh thủ công. Để đo khoảng thời gian trôi qua và tính thời gian còn lại của một timeout, nên dùng `System.nanoTime()`.

Mẫu tính deadline:

```java
long timeoutNanos = unit.toNanos(timeout);
long deadline = System.nanoTime() + timeoutNanos;

long remaining = deadline - System.nanoTime();
if (remaining <= 0L) {
    // Deadline đã hết.
}
```

Dùng phép trừ `deadline - System.nanoTime()` để tính thời gian còn lại. Đây là mẫu phổ biến cho deadline tương đối; không so sánh trực tiếp `nanoTime()` với `currentTimeMillis()` và không diễn giải giá trị nanoTime như ngày giờ trên lịch.

### 6.1. Ví dụ: lấy message phù hợp trong một deadline chung

Giả sử một consumer nhận nhiều loại message nhưng chỉ chờ một message thuộc loại cần xử lý. Các message không phù hợp vẫn được lấy khỏi queue và chuyển sang nhánh xử lý khác. Mỗi lần chờ phải dùng **thời gian còn lại của cùng deadline**, không đặt lại toàn bộ timeout.

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

interface MessageMatcher<E> {
    boolean matches(E message);
}

static <E> E pollUntilMatch(
        BlockingQueue<E> queue,
        MessageMatcher<E> matcher,
        long timeout,
        TimeUnit unit) throws InterruptedException {

    long timeoutNanos = unit.toNanos(timeout);
    if (timeoutNanos <= 0L) {
        return null;
    }

    long deadline = System.nanoTime() + timeoutNanos;

    while (true) {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0L) {
            return null;
        }

        E message = queue.poll(remaining, TimeUnit.NANOSECONDS);
        if (message == null) {
            return null;
        }

        if (matcher.matches(message)) {
            return message;
        }

        handleUnmatchedMessage(message);
        // Vòng kế tiếp dùng remaining mới, không reset timeout.
    }
}
```

Phương thức trên minh họa cách chia sẻ một ngân sách thời gian giữa nhiều lần chờ. Nó có một quyết định nghiệp vụ quan trọng: message không phù hợp đã bị lấy khỏi queue và được chuyển cho `handleUnmatchedMessage`. Nếu ứng dụng không thể tiêu thụ message khác loại, cần một thiết kế định tuyến hoặc queue riêng thay vì lấy rồi bỏ tùy tiện.

Các lưu ý:

- `timeoutNanos <= 0` được xử lý như không chờ.
- `poll(remaining, NANOSECONDS)` có thể trả `null` khi hết thời gian.
- `InterruptedException` được truyền lên; caller chịu trách nhiệm chính sách interrupt.
- Deadline là thời gian tương đối, không phải giờ lịch.
- Mẫu này phù hợp với khoảng thời gian hữu hạn thực tế; không dùng một timeout cực đại để biểu diễn lịch vô hạn.

### 6.2. Vì sao không đặt lại timeout trong mỗi vòng lặp?

Sai:

```java
while (true) {
    Job job = queue.poll(5, TimeUnit.SECONDS);
    if (job == null) {
        return null;
    }
    if (isTarget(job)) {
        return job;
    }
}
```

Nếu mỗi lần lấy được một phần tử không phù hợp, vòng lặp lại chờ thêm 5 giây. Tổng thời gian có thể vượt xa giới hạn 5 giây ban đầu.

Đúng: tính deadline một lần trước vòng lặp, rồi tính `remaining` trước mỗi lần chờ. Như vậy, mọi lần chờ đều tiêu thụ cùng một ngân sách thời gian.

## 7. Kết hợp BlockingQueue với Future cancellation

Khi task chạy trong executor và đang chờ queue, caller có thể yêu cầu hủy qua `Future.cancel(true)`. Nếu worker đang ở trong `take()` hoặc `put()`, tín hiệu interrupt có thể làm thao tác chờ ném `InterruptedException`.

Ví dụ worker consumer:

```java
Callable<Void> consumer = new Callable<Void>() {
    @Override
    public Void call() throws Exception {
        while (!Thread.currentThread().isInterrupted()) {
            Job job = queue.take();
            process(job);
        }
        return null;
    }
};

Future<Void> future = executor.submit(consumer);

// Khi ứng dụng cần dừng consumer:
future.cancel(true);
```

Trong ví dụ thực tế, cần bảo đảm các kiểu `Job` và `queue` đã được khai báo, và xử lý ngoại lệ nghiệp vụ của `process` theo hợp đồng riêng.

`cancel(true)` yêu cầu interrupt thread thực thi nếu task đang chạy. Nếu consumer đang chờ `take()`, nó có thể nhận `InterruptedException`; nếu đang chạy `process(job)`, khả năng dừng phụ thuộc vào việc phần xử lý có hợp tác với interrupt hay không.

`cancel(false)` không yêu cầu interrupt worker đang chạy. Vì vậy, nếu worker đang chờ vô hạn trong `take()`, cancel(false)` không phải cơ chế đánh thức worker đáng tin cậy.

### 7.1. Mẫu worker dừng đúng cách

Với `Runnable`, không thể khai báo `throws InterruptedException` ở `run()`. Một mẫu thường dùng:

```java
final class QueueConsumer implements Runnable {
    private final BlockingQueue<Job> queue;

    QueueConsumer(BlockingQueue<Job> queue) {
        this.queue = queue;
    }

    @Override
    public void run() {
        while (!Thread.currentThread().isInterrupted()) {
            try {
                Job job = queue.take();
                process(job);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                break;
            }
        }

        cleanup();
    }
}
```

Nếu `process(job)` cũng có thể bị ngắt, nó cần xử lý interruption theo hợp đồng của chính nó. Nếu `process` ném checked exception khác, worker phải bắt hoặc chuyển đổi theo thiết kế.

Không bắt `InterruptedException` rồi tiếp tục lấy phần tử như không có chuyện gì. Hãy coi đó là một tín hiệu vòng đời của worker.

## 8. Interruption trong producer/consumer và shutdown

Có hai cách phổ biến để kết thúc consumer:

1. **Interrupt worker:** hữu ích khi quản lý trực tiếp thread hoặc dùng `Future.cancel(true)` để yêu cầu dừng.
2. **Poison pill/sentinel:** producer đưa một phần tử đặc biệt vào queue để báo consumer kết thúc sau khi xử lý các phần tử trước đó.

Poison pill là quy ước ở tầng ứng dụng, không phải tính năng riêng của `BlockingQueue`. Cần bảo đảm sentinel có thể được đưa vào queue, không trùng với dữ liệu hợp lệ và có đủ số sentinel cho số consumer cần dừng.

### 8.1. Ví dụ sentinel

```java
final class Job {
    final String name;
    final boolean stop;

    Job(String name, boolean stop) {
        this.name = name;
        this.stop = stop;
    }

    static Job stopSignal() {
        return new Job("STOP", true);
    }
}

while (true) {
    Job job = queue.take();

    if (job.stop) {
        break;
    }

    process(job);
}
```

Với nhiều consumer, thường cần một sentinel cho mỗi consumer hoặc một cơ chế phân phối shutdown tương đương. Nếu queue đầy, việc gửi sentinel bằng `put` có thể chờ; nếu producer đã bị interrupt, quá trình shutdown cũng cần xử lý interruption đúng cách.

Poison pill giúp kết thúc theo thứ tự queue: các phần tử đứng trước sentinel được lấy trước. Nhưng nó không thay thế interruption khi worker đang mắc trong thao tác khác ngoài queue, cũng không tự bảo đảm worker dừng nếu sentinel không bao giờ được gửi.

### 8.2. Chọn interrupt hay sentinel

| Nhu cầu | Cách thường phù hợp |
| --- | --- |
| Hủy một worker đang chờ queue ngay | Interrupt hoặc `Future.cancel(true)` |
| Dừng có trật tự sau khi xử lý hết công việc đã xếp hàng | Sentinel/poison pill |
| Executor shutdown và worker phải phản ứng với yêu cầu dừng | Thiết kế task hợp tác interruption |
| Nhiều consumer và cần kết thúc tất cả | Quản lý số sentinel hoặc interrupt từng worker |
| Cần dừng theo deadline | Dùng timed wait, deadline chung và chính sách cancel/shutdown |

Không có một lựa chọn đúng cho mọi ứng dụng. Hãy xác định liệu cần **drain công việc đã nhận** hay **dừng sớm**, rồi chọn giao thức shutdown phù hợp.

## 9. Memory consistency khi truyền phần tử qua BlockingQueue

`BlockingQueue` có memory-consistency guarantee: các hành động trong một thread trước khi đặt đối tượng vào queue xảy ra trước các hành động sau khi một thread khác truy cập hoặc lấy đối tượng đó ra khỏi queue.

Ví dụ:

```java
Job job = new Job();
job.setName("billing");
job.setPriority(3);

queue.put(job);

// Consumer:
Job received = queue.take();
process(received);
```

Các phép ghi trước `put` được công bố tới consumer theo hợp đồng của `BlockingQueue` khi consumer lấy phần tử.

Nhưng queue không bảo vệ mọi thay đổi xảy ra sau khi đã đưa đối tượng vào:

```java
queue.put(job);

// Rủi ro nếu producer tiếp tục sửa trong khi consumer đọc:
job.setPriority(1);
```

Nếu producer và consumer cùng truy cập các trường mutable sau khi công bố, cần đồng bộ riêng hoặc thiết kế message bất biến. An toàn luồng của queue bảo vệ việc phối hợp cấu trúc hàng đợi và truyền phần tử, không biến mọi đối tượng được chứa thành thread-safe.

Interruption và timeout cũng không thay đổi quy tắc này. Chúng điều khiển thời gian chờ và vòng đời thread; chúng không tự bảo vệ trạng thái mutable của message.

## 10. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Bắt `InterruptedException` rồi bỏ qua | Worker không dừng khi được yêu cầu | Truyền lên hoặc khôi phục interrupt rồi thoát |
| Khôi phục interrupt nhưng tiếp tục gọi `take()` trong vòng lặp vô điều kiện | Có thể lặp nhanh vì thao tác chờ tiếp tục ném exception | Thoát vòng lặp hoặc kiểm tra cờ interrupt |
| Dùng `Thread.interrupted()` như một phép đọc không tác dụng phụ | Cờ interrupt bị xóa | Dùng `isInterrupted()` nếu chỉ muốn kiểm tra |
| Dùng `isEmpty()` rồi `take/remove` | Race giữa kiểm tra và lấy | Dùng trực tiếp `take()` hoặc `poll(timeout)` |
| Dùng `poll(timeout)` rồi coi `null` là interruption | Nhầm hai kết quả khác nhau | `null` là hết thời gian; interruption là exception |
| Đặt lại timeout đầy đủ trong mỗi vòng lặp | Tổng thời gian vượt deadline | Tính deadline một lần bằng `nanoTime` và dùng remaining |
| Dùng `currentTimeMillis()` để đo elapsed timeout | Đồng hồ lịch có thể bị điều chỉnh | Dùng `System.nanoTime()` |
| Nghĩ timeout tự hủy worker | Task có thể tiếp tục chạy | Gọi cancel nếu cần và xử lý interruption |
| Dùng `cancel(false)` để đánh thức worker đang `take()` | Worker có thể tiếp tục chờ | Dùng interrupt/cancel(true) hoặc giao thức sentinel |
| Dùng queue không giới hạn và nghĩ `put` tạo backpressure | Producer có thể tích lũy dữ liệu đến cạn bộ nhớ | Chọn bounded queue và chính sách timeout/rejection |
| Gửi một poison pill cho nhiều consumer | Chỉ một consumer nhận sentinel | Gửi đủ sentinel hoặc có giao thức dừng khác |
| Coi queue thread-safe đồng nghĩa message mutable thread-safe | Race trên trường của message sau khi enqueue | Dùng message bất biến hoặc đồng bộ riêng |

## 11. Ví dụ tổng hợp: producer có timeout và consumer có interruption

Tạo tệp `QueueInterruptTimeoutDemo.java`. Ví dụ dùng API tương thích Java 5, một queue có giới hạn và hai thread:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class QueueInterruptTimeoutDemo {

    static final class Job {
        final String id;

        Job(String id) {
            this.id = id;
        }
    }

    static final class Consumer implements Runnable {
        private final BlockingQueue<Job> queue;
        private final AtomicBoolean stopped;

        Consumer(BlockingQueue<Job> queue, AtomicBoolean stopped) {
            this.queue = queue;
            this.stopped = stopped;
        }

        @Override
        public void run() {
            try {
                while (!Thread.currentThread().isInterrupted()) {
                    Job job = queue.take();
                    System.out.println("processing=" + job.id);
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                System.out.println("consumer interrupted");
            } finally {
                stopped.set(true);
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Job> queue =
                new ArrayBlockingQueue<Job>(1);
        AtomicBoolean stopped = new AtomicBoolean(false);

        Thread consumer = new Thread(
                new Consumer(queue, stopped),
                "queue-consumer"
        );

        consumer.start();

        boolean accepted = queue.offer(
                new Job("job-1"),
                500,
                TimeUnit.MILLISECONDS
        );

        System.out.println("accepted=" + accepted);

        // Yêu cầu consumer dừng; nếu đang chờ take(), nó nhận interrupt.
        consumer.interrupt();
        consumer.join(2000);

        System.out.println("consumerAlive=" + consumer.isAlive());
        System.out.println("stopped=" + stopped.get());
    }
}
```

Biên dịch và chạy:

```bash
javac QueueInterruptTimeoutDemo.java
java QueueInterruptTimeoutDemo
```

Kết quả có thể khác thứ tự giữa các dòng `processing` và `accepted` vì consumer chạy đồng thời. Các kết quả cần quan sát:

- `accepted=true` nếu producer thêm được phần tử trong khoảng chờ.
- Consumer có thể xử lý `job-1` trước khi nhận interrupt.
- Nếu consumer đang chờ `take()` khi interrupt đến, thao tác chờ kết thúc bằng `InterruptedException`.
- `consumerAlive=false` sau `join` nếu consumer đã kết thúc trong thời hạn.
- `stopped=true` khi consumer đi qua nhánh xử lý interruption.

Ví dụ này minh họa interrupt là yêu cầu hợp tác. Nếu `process` không phản ứng với interruption và chạy quá lâu, thread có thể vẫn sống sau `join(2000)`; chương trình không nên giả định lời gọi `interrupt()` tự chấm dứt mọi công việc.

## 12. Bài tập tự kiểm tra

Hãy trả lời các câu hỏi sau:

1. Khi queue rỗng, `take()` chờ hay trả `null`?
2. Khi queue rỗng, `poll(500, MILLISECONDS)` hết thời gian mà không có phần tử thì trả gì?
3. Nếu thread đang chờ `take()` bị interrupt, phương thức kết thúc theo cách nào?
4. Khi `InterruptedException` được ném, cờ interrupt của thread có còn được đặt không?
5. Khác biệt giữa `Thread.currentThread().isInterrupted()` và `Thread.interrupted()` là gì?
6. Vì sao bắt `InterruptedException` rồi tiếp tục vòng lặp vô điều kiện có thể làm worker không shutdown?
7. `offer(e, timeout, unit)` trả `false` trong trường hợp nào?
8. Timeout của một lần `poll` có đủ để giới hạn tổng thời gian của quy trình nhiều bước không?
9. Vì sao nên dùng `System.nanoTime()` để tính deadline tương đối?
10. Nếu timeout hết hạn, task đã được đưa vào queue trước đó có tự động bị rút ra không?
11. `Future.cancel(true)` ảnh hưởng thế nào tới worker đang chờ `queue.take()`?
12. Vì sao queue thread-safe không làm một message mutable trở nên thread-safe sau khi enqueue?
13. Khi cần dừng ba consumer sau khi xử lý hết công việc trong queue, cần chú ý gì với poison pill?
14. Khi nào dùng `take()` tốt hơn `poll(timeout)`?

**Đáp án:**

1. `take()` chờ cho tới khi có phần tử hoặc thread bị interrupt.
2. Trả `null`.
3. Ném `InterruptedException`.
4. Không. Khi exception được ném, trạng thái interrupt bị xóa; code có thể khôi phục bằng `Thread.currentThread().interrupt()`.
5. `isInterrupted()` kiểm tra mà không xóa; `Thread.interrupted()` kiểm tra thread hiện tại và xóa cờ.
6. Vì tín hiệu dừng bị bỏ qua; nếu khôi phục cờ nhưng không thoát, lần chờ tiếp theo có thể ném exception ngay và tạo vòng lặp bận.
7. Hết thời gian chờ mà queue vẫn không có chỗ để thêm phần tử.
8. Không. Mỗi bước có thể tiêu thụ một timeout riêng; cần deadline chung và thời gian remaining.
9. Vì `nanoTime()` đo thời gian trôi qua, không phụ thuộc việc đồng hồ lịch bị điều chỉnh.
10. Không. Timeout chỉ kết thúc lần chờ; phần tử đã enqueue vẫn ở queue hoặc có thể đã được consumer lấy.
11. `cancel(true)` yêu cầu interrupt worker; `take()` có thể ném `InterruptedException` và worker cần thoát theo chính sách.
12. Queue chỉ bảo vệ cấu trúc và cung cấp memory-consistency khi truyền phần tử; các thay đổi mutable sau enqueue cần đồng bộ riêng.
13. Cần đủ sentinel cho ba consumer hoặc một giao thức phân phối dừng tương đương; bảo đảm queue có thể nhận sentinel.
14. Khi consumer chỉ cần chờ công việc và không cần thức dậy định kỳ để làm việc khác, `take()` đơn giản hơn và tránh polling.

## 13. Tài liệu tham khảo

- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): hợp đồng put, take, offer/poll có timeout và memory consistency.
- [Java SE API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): queue có giới hạn dung lượng và các thao tác chờ.
- [Java SE API — LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): queue liên kết có capacity cấu hình được.
- [Java SE API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): interrupt, isInterrupted và Thread.interrupted.
- [Java SE API — InterruptedException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/InterruptedException.html): hợp đồng ngoại lệ khi thread bị ngắt.
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): cancellation và yêu cầu interrupt khi hủy Future.

**Ghi nhớ:** `put`/`take` chờ vô thời hạn nhưng có thể bị interrupt; `offer(timeout)`/`poll(timeout)` chờ có giới hạn, trả `false`/`null` khi hết thời gian và cũng có thể ném `InterruptedException`. Ngoại lệ này xóa cờ interrupt, vì vậy hãy truyền lên hoặc khôi phục cờ rồi kết thúc đúng cách. Dùng `System.nanoTime()` để duy trì deadline tổng, phân biệt timeout với cancellation và không giả định interrupt tự dừng mã đang chạy.
