# Phân biệt `add`, `offer` và cách biểu diễn thất bại

Trong Java, `Queue<E>` mô tả một hàng đợi dùng để đưa phần tử vào và lấy phần tử ra theo một chính sách nhất định. Từ Java 5, giao diện `Queue` và các triển khai như `PriorityQueue` đã cung cấp hai thao tác rất giống nhau về mục đích: **`add(e)` và `offer(e)` đều cố gắng chèn phần tử vào hàng đợi**. Điểm khác biệt quan trọng là **cách báo thất bại khi không thể thêm phần tử ngay vì giới hạn sức chứa**.

Điều này ảnh hưởng đến cách viết mã xử lý công việc, thông điệp và các hàng đợi có sức chứa giới hạn. Nếu ứng dụng muốn từ chối một yêu cầu khi hàng đợi đầy, giá trị `false` từ `offer` thường phù hợp hơn; nếu việc không thêm được phần tử phải được xem là lỗi của thao tác, `add` có thể phù hợp. Tuy nhiên, **`offer` không hứa rằng mọi nguyên nhân thất bại đều được biến thành `false`**.

**Mục tiêu bài học:** giải thích hợp đồng `add` và `offer`; phân biệt thất bại do đầy hàng đợi với lỗi do dữ liệu không hợp lệ; quan sát hành vi của `ArrayBlockingQueue` và `PriorityQueue`; chọn cách xử lý phù hợp; và tránh nhầm `offer` với các thao tác chờ của `BlockingQueue`.

> Phạm vi: tập trung vào `Queue`, `PriorityQueue` và những API Java còn sử dụng thực tế hiện nay. `Queue` và `PriorityQueue` xuất hiện từ Java 5; `BlockingQueue` cũng có từ Java 5 và được đề cập để giải thích hàng đợi hữu hạn trong ứng dụng đa luồng.

## 1. Hợp đồng của `Queue.add(e)` và `Queue.offer(e)`

Giả sử `Queue<String> queue` là một hàng đợi hợp lệ:

```java
boolean added = queue.add("job-A");
boolean offered = queue.offer("job-B");
```

Cả hai thao tác đều muốn đưa một phần tử vào hàng đợi. Theo hợp đồng `Queue`:

| Tình huống | `add(e)` | `offer(e)` |
| --- | --- | --- |
| Phần tử được chèn thành công | Trả `true` | Trả `true` |
| Không thể chèn **ngay lúc này** do giới hạn sức chứa | Ném `IllegalStateException` | Trả `false` |
| Phần tử `null` không được triển khai cho phép | Có thể ném `NullPointerException` | Có thể ném `NullPointerException` |
| Kiểu phần tử không được triển khai chấp nhận | Có thể ném `ClassCastException` | Có thể ném `ClassCastException` |
| Thuộc tính phần tử vi phạm quy định của hàng đợi | Có thể ném `IllegalArgumentException` | Có thể ném `IllegalArgumentException` |
| Hết bộ nhớ khi cần tăng cấu trúc lưu trữ | Có thể gặp `OutOfMemoryError` | Có thể gặp `OutOfMemoryError` |

Đặc điểm cốt lõi:

- `add` là phương thức của `Collection`, được `Queue` quy định thêm về hành vi khi đầy.
- `offer` được thiết kế cho tình huống **sức chứa bị giới hạn**: thất bại do không đủ chỗ có thể là kết quả bình thường của luồng xử lý.
- **`add` không dùng `false` để báo đầy** theo hợp đồng của `Queue`: khi không thể thêm vì giới hạn dung lượng, nó ném `IllegalStateException`.
- **`offer` không đồng nghĩa với “không bao giờ ném exception”**. Ví dụ, đưa `null` vào `PriorityQueue` hoặc `ArrayBlockingQueue` vẫn ném `NullPointerException`.

Đặc biệt, việc một hàng đợi có kiểu `Queue<E>` không cho biết nó có giới hạn sức chứa hay không. Hành vi cụ thể còn phụ thuộc **implementation** mà đối tượng thực sự sử dụng.

## 2. Thử với hàng đợi có sức chứa cố định

`ArrayBlockingQueue<E>` là triển khai `BlockingQueue` dùng mảng với sức chứa cố định. Nó phù hợp để quan sát rõ hai cách biểu diễn thất bại do **hàng đợi đầy**.

Ví dụ hoàn chỉnh, lưu thành `QueueInsertionDemo.java`:

```java
import java.util.concurrent.ArrayBlockingQueue;

public class QueueInsertionDemo {
    public static void main(String[] args) {
        ArrayBlockingQueue<String> queue = new ArrayBlockingQueue<>(2);

        System.out.println(queue.add("A"));   // true
        System.out.println(queue.offer("B")); // true
        System.out.println(queue.size());     // 2

        System.out.println(queue.offer("C")); // false: không còn chỗ

        try {
            queue.add("C");
        } catch (IllegalStateException ex) {
            System.out.println("add failed: queue is full");
        }

        System.out.println(queue.poll());     // A
        System.out.println(queue.offer("C")); // true: đã có chỗ
        System.out.println(queue);            // [B, C]
    }
}
```

Diễn biến:

```text
Sức chứa tối đa: 2

Ban đầu:               [   ,   ]
add("A")    -> true     [ A ,   ]
offer("B")  -> true     [ A , B ]
offer("C")  -> false    [ A , B ]    không đổi
add("C")    -> exception [ A , B ]   không đổi
poll()      -> "A"      [ B ,   ]
offer("C")  -> true     [ B , C ]
```

**Kết luận kỹ thuật:** hai lời gọi chèn thất bại trong ví dụ đều không chèn `"C"` khi hàng đợi đầy. Khác biệt nằm ở cách caller nhận thông tin: **`false`** với `offer`, **exception** với `add`. Lời gọi `offer` ở đây không chờ một thread khác lấy phần tử ra.

`ArrayBlockingQueue` có các phương thức thread-safe để thao tác đồng thời; tuy vậy, việc một lần `offer` trả `false` chỉ cho biết không thể chèn ngay tại thời điểm thao tác đó. Sau đó, dung lượng có thể thay đổi do thread khác lấy phần tử ra.

## 3. `PriorityQueue`: `add` và `offer` thường cho cùng kết quả

`PriorityQueue<E>` là hàng đợi ưu tiên, mặc định lấy phần tử **nhỏ nhất theo thứ tự tự nhiên** ra trước; cũng có thể truyền `Comparator` để xác định ưu tiên khác. Cấu trúc này **không có giới hạn sức chứa cố định được khai báo trong API** và sẽ mở rộng bộ nhớ khi cần.

```java
import java.util.PriorityQueue;

class PriorityQueueExample {
    public static void main(String[] args) {
        PriorityQueue<Integer> priorities = new PriorityQueue<>(2);

        System.out.println(priorities.add(30));   // true
        System.out.println(priorities.offer(10)); // true
        System.out.println(priorities.offer(20)); // true

        System.out.println(priorities.size()); // 3
        System.out.println(priorities.peek()); // 10
        System.out.println(priorities.poll()); // 10
        System.out.println(priorities.poll()); // 20
        System.out.println(priorities.poll()); // 30
    }
}
```

Điểm cần chú ý: giá trị `2` trong `new PriorityQueue<>(2)` là **initial capacity**, không phải dung lượng tối đa. Vì vậy, việc chèn phần tử thứ ba **không** khiến `offer(20)` trả `false`.

Đối với `PriorityQueue` chuẩn:

- `add(e)` thực hiện thao tác chèn bằng cơ chế của `offer(e)`; khi chèn thành công, cả hai trả `true`.
- Hàng đợi không có cơ chế từ chối vì đạt một giới hạn số phần tử cố định; nhưng nó vẫn bị giới hạn bởi bộ nhớ khả dụng.
- `offer(e)` có thể ném exception hoặc error, chẳng hạn `NullPointerException` với `null`, `ClassCastException` khi phần tử không so sánh được theo chính sách, hoặc `OutOfMemoryError` khi tài nguyên cạn.
- Phương thức `peek()` hoặc `poll()` làm việc với **phần tử đứng đầu theo ưu tiên**; thứ tự duyệt iterator **không được bảo đảm là thứ tự ưu tiên đã sắp xếp**.

Do đó, **`offer` không phải công cụ kiểm soát áp lực tải bằng dung lượng** nếu dùng `PriorityQueue` thông thường. Nếu cần hàng đợi hữu hạn, hãy chọn cấu trúc có giới hạn hoặc bổ sung một cơ chế điều tiết riêng có bảo đảm đồng thời phù hợp.

### Ưu tiên không đồng nghĩa với thứ tự đến trước

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(100);
queue.offer(5);
queue.offer(50);

System.out.println(queue.poll()); // 5
```

Giá trị `5` được lấy ra trước dù được chèn sau `100`. Khi các phần tử **có cùng độ ưu tiên**, `PriorityQueue` không bảo đảm thứ tự đến trước sẽ được giữ. Nếu yêu cầu ổn định, đưa một số thứ tự tăng dần vào `Comparator` làm tiêu chí phụ.

## 4. Phân loại nguyên nhân thất bại khi thêm phần tử

Việc xử lý đúng kết quả `offer` đòi hỏi tách biệt **tình huống bình thường nhưng không có chỗ** với **lỗi dữ liệu hoặc lỗi hệ thống**.

### 4.1. Hết chỗ: `false` hoặc `IllegalStateException`

```java
ArrayBlockingQueue<String> queue = new ArrayBlockingQueue<>(1);
queue.offer("first");

boolean accepted = queue.offer("second"); // false
```

`false` có thể là một nhánh nghiệp vụ hợp lệ: từ chối xử lý ngay, trả trạng thái quá tải, chuyển sang phương án dự phòng hoặc đưa phần tử sang nơi lưu trữ khác. Việc xử lý phải làm rõ **phần tử đã được tiếp nhận hay chưa**.

Trong cùng điều kiện:

```java
try {
    queue.add("second");
} catch (IllegalStateException ex) {
    // Không có chỗ trống ngay lúc này.
}
```

`IllegalStateException` là tín hiệu thất bại khi không đủ sức chứa cho `add`. Nếu đầy hàng đợi là tình huống được dự kiến thường xuyên, dùng `offer` và kiểm tra boolean thường rõ nghĩa hơn việc liên tục sử dụng exception như nhánh thông thường.

### 4.2. Dữ liệu không hợp lệ: exception

`PriorityQueue` và `ArrayBlockingQueue` **không chấp nhận phần tử `null`**:

```java
import java.util.PriorityQueue;
import java.util.concurrent.ArrayBlockingQueue;

PriorityQueue<String> priority = new PriorityQueue<>();
ArrayBlockingQueue<String> bounded = new ArrayBlockingQueue<>(2);

// Hai dòng sau đều ném NullPointerException:
// priority.offer(null);
// bounded.add(null);
```

Tương tự, nếu một `PriorityQueue` sử dụng natural ordering nhưng nhận các đối tượng không có quan hệ so sánh hợp lệ, thao tác chèn có thể ném `ClassCastException`. Comparator tự viết cũng có thể ném exception khi xử lý phần tử không phù hợp.

Vì thế đoạn mã sau **không đủ** để khẳng định mọi đầu vào đều hợp lệ:

```java
if (!priority.offer(value)) {
    // Không chạy khi offer ném exception vì đầu vào không hợp lệ.
}
```

Không nên gộp mọi exception thành “queue full”, vì như vậy che khuất lỗi dữ liệu, lỗi so sánh hoặc những lỗi lập trình khác.

### 4.3. Cạn tài nguyên không phải tín hiệu hàng đợi đầy theo hợp đồng

Một hàng đợi không giới hạn logic như `PriorityQueue` vẫn cần bộ nhớ để lưu phần tử. Trong điều kiện thiếu tài nguyên, việc cấp phát có thể thất bại với `OutOfMemoryError`. `offer` không biến sự cố đó thành `false` theo hợp đồng.

Ứng dụng nên kiểm soát tốc độ tạo và giữ công việc, kích thước hàng đợi và khả năng tiêu thụ của consumer. Không nên dựa vào việc bắt `OutOfMemoryError` như một chiến lược backpressure bình thường.

## 5. Chọn `add` hay `offer` theo hợp đồng xử lý

| Yêu cầu | Cách viết nên cân nhắc | Lý do |
| --- | --- | --- |
| Từ chối yêu cầu nếu hàng đợi hữu hạn đang đầy | `if (!queue.offer(job)) { ... }` | Biểu diễn nhánh từ chối bình thường bằng boolean |
| Việc không đưa được phần tử vào là lỗi của thao tác | `queue.add(job)` | Ném exception khi giới hạn sức chứa khiến thao tác không thực hiện được |
| Cần chờ đến khi có chỗ trong môi trường đa luồng | `BlockingQueue.put(job)` | Chờ được chỗ trống thay vì thất bại ngay |
| Chỉ được chờ trong một khoảng thời gian xác định | `BlockingQueue.offer(job, timeout, unit)` | Trả `false` nếu hết thời gian mà vẫn chưa thêm được |
| Cần xử lý phần tử có ưu tiên trên hàng đợi không giới hạn logic | `PriorityQueue.offer(job)` | Chèn theo chính sách ưu tiên, không cung cấp backpressure do đầy |
| Caller không quan tâm giá trị boolean nhưng vẫn cần xử lý từ chối | Không bỏ qua kết quả `offer` của queue hữu hạn | Nếu trả `false`, phần tử chưa được chèn |

### Ví dụ 1: từ chối yêu cầu nếu đã hết chỗ

```java
import java.util.Queue;
import java.util.concurrent.ArrayBlockingQueue;

class JobInbox {
    private final Queue<String> jobs = new ArrayBlockingQueue<>(100);

    boolean submit(String jobId) {
        if (jobId == null || jobId.isBlank()) {
            throw new IllegalArgumentException("jobId must not be blank");
        }
        return jobs.offer(jobId);
    }
}
```

`JobInbox.submit` trả `true` khi công việc được chèn vào hàng đợi nội bộ; `false` khi hàng đợi đã đầy ngay tại lần gọi. Mã phía trên dùng `String.isBlank()` từ Java 11 để minh họa kiểm tra đầu vào trong Java hiện đại. Nếu đang biên dịch trên JDK cũ hơn, có thể thay bằng cách kiểm tra chuỗi phù hợp với yêu cầu nghiệp vụ.

Caller cần **xử lý giá trị trả về**:

```java
JobInbox inbox = new JobInbox();
boolean accepted = inbox.submit("order-123");

if (!accepted) {
    System.out.println("Busy: the job was not queued");
}
```

Đây là ví dụ trong bộ nhớ, không phải hệ thống giao việc bền vững. Nếu mất tiến trình, các công việc trong hàng đợi có thể mất; nếu cần cam kết giao việc, phải có cơ chế lưu trữ bền vững và xác nhận xử lý riêng.

### Ví dụ 2: thất bại phải ném exception

```java
static void requireEnqueued(Queue<String> queue, String jobId) {
    queue.add(jobId);
    // Nếu phương thức trả về bình thường thì thao tác add đã thành công.
}
```

Cách viết này phù hợp nếu hợp đồng phương thức yêu cầu **không tiếp tục khi không thể chèn phần tử** và tầng gọi sẽ có chính sách xử lý exception rõ ràng. Tránh bắt `IllegalStateException` rồi lặng lẽ bỏ qua, vì caller có thể nhầm rằng công việc đã được nhận.

## 6. `offer` thường không chờ; đừng nhầm với `put` và timed `offer`

`BlockingQueue<E>` mở rộng `Queue<E>` và cung cấp các thao tác dành cho producer/consumer. Chúng khác nhau về **thời gian chờ** và **cách thông báo khi không thể thêm**:

| Phương thức | Khi queue hữu hạn đầy | Cách trả kết quả |
| --- | --- | --- |
| `add(e)` | Thất bại ngay | Ném `IllegalStateException` |
| `offer(e)` | Thất bại ngay | Trả `false` |
| `put(e)` | Chờ đến khi có chỗ | Trả về `void` sau khi thêm; có thể ném `InterruptedException` |
| `offer(e, timeout, unit)` | Chờ tối đa thời gian đã chỉ định | `true` nếu thêm được, `false` nếu hết thời gian, hoặc `InterruptedException` khi bị ngắt |

Ví dụ chọn chờ tối đa 100 mili giây:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;

class TimedSubmission {
    static boolean submit(
            ArrayBlockingQueue<String> jobs,
            String jobId) throws InterruptedException {
        return jobs.offer(jobId, 100, TimeUnit.MILLISECONDS);
    }
}
```

Hợp đồng này có ý nghĩa khác với `offer(e)` thông thường: producer có thể chờ tạm thời để một consumer giải phóng chỗ. Ở đây, `InterruptedException` được **truyền lên caller** để caller quyết định cách dừng hoặc xử lý ngắt, thay vì bị nuốt bỏ.

Điểm quan trọng: `PriorityQueue` thông thường **không phải `BlockingQueue`** và không hỗ trợ `put` hay timed `offer`. `PriorityBlockingQueue` là một lớp khác, có ưu tiên và thao tác đồng thời, nhưng là hàng đợi **không giới hạn logic**, nên timed `offer` của nó không mang ý nghĩa backpressure do một giới hạn dung lượng cố định.

### Không dùng vòng lặp bận để chờ chỗ

Mẫu dưới đây **không phù hợp**:

```java
// Tránh:
// while (!queue.offer(job)) {
//     // lặp liên tục, tiêu tốn CPU
// }
```

Nếu cần chờ trong ứng dụng producer/consumer, hãy cân nhắc `put` hoặc timed `offer` trên một `BlockingQueue` thích hợp, cùng chính sách timeout và hủy tác vụ. Nếu cần từ chối ngay, xử lý một lần `offer` trả `false` và phản hồi theo nghiệp vụ.

## 7. So sánh với thao tác lấy phần tử: `remove` và `poll`

Các phương thức chèn vào và lấy ra của `Queue` được thiết kế theo hai nhóm phản hồi nhất quán:

| Hành động | Dạng báo bằng exception | Dạng báo bằng giá trị đặc biệt |
| --- | --- | --- |
| Chèn phần tử | `add(e)`: ném exception nếu không thể thêm do đầy | `offer(e)`: trả `false` khi đầy |
| Lấy và loại bỏ phần tử đầu | `remove()`: ném `NoSuchElementException` nếu rỗng | `poll()`: trả `null` nếu rỗng |
| Xem phần tử đầu, không loại bỏ | `element()`: ném `NoSuchElementException` nếu rỗng | `peek()`: trả `null` nếu rỗng |

Ví dụ:

```java
import java.util.ArrayDeque;
import java.util.Queue;

Queue<String> queue = new ArrayDeque<>();

System.out.println(queue.poll()); // null
System.out.println(queue.peek()); // null

// queue.remove();  // NoSuchElementException nếu rỗng
// queue.element(); // NoSuchElementException nếu rỗng

queue.offer("A");
System.out.println(queue.peek()); // A
System.out.println(queue.poll()); // A
```

Đừng nhầm `remove()` với `remove(Object)`: chúng là hai thao tác khác nhau. `remove()` lấy đầu hàng đợi; `remove(Object)` cố xóa một phần tử khớp với đối số, có hợp đồng và giá trị trả về riêng.

Thông thường, các triển khai queue dùng `null` để biểu diễn **không có phần tử khi `poll`/`peek`**, nên `null` không nên được dùng như dữ liệu thông điệp. `PriorityQueue` và `ArrayBlockingQueue` cấm phần tử null. Cách này giúp phân biệt “queue rỗng” và “phần tử thực tế”.

## 8. Priority queue không dùng `offer` để báo ưu tiên không hợp lệ

Một phần tử có độ ưu tiên thấp **không bị từ chối chỉ vì ưu tiên thấp**. Trong `PriorityQueue`, `offer` thêm phần tử hợp lệ vào heap, rồi hàng đợi tự tổ chức để `peek` và `poll` trả về phần tử đứng đầu theo comparator.

Ví dụ công việc có mức ưu tiên; số nhỏ hơn nghĩa là khẩn cấp hơn:

```java
import java.util.Comparator;
import java.util.PriorityQueue;

class PrioritizedJobs {
    static final class Job {
        final String id;
        final int priority;
        final long sequence;

        Job(String id, int priority, long sequence) {
            this.id = id;
            this.priority = priority;
            this.sequence = sequence;
        }
    }

    public static void main(String[] args) {
        Comparator<Job> ordering =
                Comparator.comparingInt((Job job) -> job.priority)
                        .thenComparingLong(job -> job.sequence);

        PriorityQueue<Job> jobs = new PriorityQueue<>(ordering);
        System.out.println(jobs.offer(new Job("A", 3, 0))); // true
        System.out.println(jobs.offer(new Job("B", 1, 1))); // true
        System.out.println(jobs.offer(new Job("C", 1, 2))); // true

        System.out.println(jobs.poll().id); // B
        System.out.println(jobs.poll().id); // C
        System.out.println(jobs.poll().id); // A
    }
}
```

`Comparator.comparingInt` và `thenComparingLong` có từ Java 8, được sử dụng ở đây như công cụ hiện đại để thực hiện chính sách ưu tiên. Trường `sequence` đóng vai trò tiêu chí phụ để hai công việc có cùng mức ưu tiên được lấy ra theo số thứ tự. Nếu không có tiêu chí phụ, `PriorityQueue` không cam kết giữ thứ tự chèn giữa các phần tử bằng ưu tiên.

**Lưu ý về đồng thời:** `PriorityQueue` không thread-safe. Nếu nhiều thread cùng thêm/lấy phần tử, cần chọn một cấu trúc đồng thời phù hợp hoặc đồng bộ hóa thao tác. Không sử dụng trực tiếp `PriorityQueue` không đồng bộ làm hàng đợi chia sẻ giữa nhiều producer/consumer.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều đúng | Cách phòng tránh |
| --- | --- | --- |
| `offer` không bao giờ ném exception | Nó vẫn có thể ném exception với phần tử không hợp lệ | Xác thực dữ liệu và phân biệt lỗi với hết chỗ |
| `add` trả `false` nếu queue đầy | Theo hợp đồng `Queue`, nó ném `IllegalStateException` khi không đủ sức chứa | Dùng `offer` nếu đầy là nhánh bình thường |
| `PriorityQueue<>(n)` chỉ chứa tối đa `n` phần tử | `n` là sức chứa ban đầu, không phải giới hạn tối đa | Dùng queue hữu hạn nếu cần giới hạn |
| `offer` tự chờ đến khi có chỗ | `offer(e)` thông thường thử chèn ngay | Dùng `put` hoặc timed `offer` nếu cần chờ |
| Phần tử ưu tiên thấp khiến `offer` trả `false` | Ưu tiên quyết định thứ tự lấy ra, không phải quyền được chèn | Tách chính sách lọc đầu vào khỏi comparator |
| Không kiểm tra kết quả `offer` | Phần tử có thể bị bỏ qua khi queue hữu hạn đầy | Xử lý `false` và xác nhận rõ thao tác được nhận |
| Mọi `Queue` đều là FIFO | `PriorityQueue` lấy theo ưu tiên | Xác định implementation và chính sách thứ tự |
| `PriorityQueue` sắp xếp iterator | Chỉ đầu queue và các lần lấy ra tuân theo ưu tiên | Dùng `poll` để lấy theo ưu tiên; không suy từ iterator |
| Queue rỗng làm `poll` ném exception | `poll` trả `null`; `remove()` mới ném exception | Chọn phương thức theo cách muốn xử lý trạng thái rỗng |
| `PriorityQueue` hỗ trợ đa luồng an toàn | Không có bảo đảm thread safety | Dùng queue đồng thời thích hợp |

## 10. Bài tập thực hành

### Bài 1 — Khi queue đầy, phương thức nào trả `false`?

```java
import java.util.concurrent.ArrayBlockingQueue;

ArrayBlockingQueue<Integer> queue = new ArrayBlockingQueue<>(1);
queue.add(10);

boolean result = queue.offer(20);
// boolean second = queue.add(30);
```

Hỏi `result` bằng gì? Nếu bỏ comment dòng `queue.add(30)`, điều gì xảy ra?

**Đáp án:** `result == false` vì sức chứa tối đa đã được dùng hết. Lời gọi `add(30)` ném `IllegalStateException`, không trả `false`.

### Bài 2 — Initial capacity có phải giới hạn?

```java
PriorityQueue<Integer> queue = new PriorityQueue<>(1);
queue.offer(9);
queue.offer(1);
queue.offer(5);
```

Hỏi `size()` và `poll()` đầu tiên là gì?

**Đáp án:** `size() == 3` và lần `poll()` đầu trả `1`. Giá trị `1` trong constructor chỉ là initial capacity, không phải giới hạn cố định.

### Bài 3 — Thao tác nào trả giá trị đặc biệt khi rỗng?

```java
Queue<String> queue = new ArrayDeque<>();
// (A) queue.poll()
// (B) queue.remove()
// (C) queue.peek()
// (D) queue.element()
```

**Đáp án:** (A) và (C) trả `null`; (B) và (D) ném `NoSuchElementException`. `poll`/`remove()` loại bỏ phần tử, còn `peek`/`element` chỉ đọc phần tử đầu.

### Bài 4 — Chọn cách xử lý cho hàng đợi công việc

Một service chỉ chấp nhận tối đa 50 công việc đang đợi. Khi đầy, API cần báo cho caller rằng công việc **chưa được nhận**, không nên tự động chờ lâu.

**Đề xuất:** dùng một hàng đợi có sức chứa giới hạn, ví dụ `ArrayBlockingQueue<Job>(50)`, gọi `offer(job)` và xử lý `false` ở tầng ứng dụng. Tránh dùng `PriorityQueue` không giới hạn logic với kỳ vọng `offer` sẽ từ chối khi đạt 50 phần tử. Nếu hệ thống cần lưu giữ công việc qua sự cố, cần thêm cơ chế lưu bền vững.

### Bài 5 — Vì sao `offer(null)` không trả `false`?

```java
PriorityQueue<String> queue = new PriorityQueue<>();
// queue.offer(null);
```

**Đáp án:** `null` vi phạm ràng buộc phần tử của `PriorityQueue`, nên phát sinh `NullPointerException`. `false` dành cho trường hợp không chèn được ngay do giới hạn sức chứa của một hàng đợi hỗ trợ hành vi đó, không phải đại diện chung cho mọi lỗi.

## Ghi nhớ

- `Queue.add(e)` và `Queue.offer(e)` đều chèn phần tử; khác biệt chủ yếu là **`add` ném `IllegalStateException` khi đầy**, còn **`offer` trả `false`**.
- `offer` vẫn có thể ném exception/error vì dữ liệu không hợp lệ hoặc sự cố hệ thống; **`false` không đại diện cho mọi thất bại**.
- `PriorityQueue` là hàng đợi ưu tiên không giới hạn dung lượng logic; `initialCapacity` không phải số phần tử tối đa. Cả `add` và `offer` thường trả `true` nếu thêm thành công.
- `BlockingQueue.offer(e)` thử chèn ngay; `put(e)` chờ có chỗ và `offer(e, timeout, unit)` chờ có giới hạn thời gian. Chọn theo yêu cầu chịu tải và dừng xử lý.
- Nhóm thao tác lấy phần tử có cấu trúc tương tự: `remove()/element()` ném exception khi rỗng, còn `poll()/peek()` trả `null`.
- Khi xây dựng API nhận công việc, phải **xử lý kết quả chèn** và phân biệt rõ “đã được nhận”, “queue đầy” và “lỗi đầu vào”.
