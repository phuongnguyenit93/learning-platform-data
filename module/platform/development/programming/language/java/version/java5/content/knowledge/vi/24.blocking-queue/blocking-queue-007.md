# PriorityBlockingQueue và thứ tự ưu tiên

## 1. Vì sao cần PriorityBlockingQueue?

Trong mô hình producer-consumer, hàng đợi FIFO xử lý phần tử theo thứ tự đưa vào. Nhưng có những hệ thống cần xử lý công việc quan trọng trước: yêu cầu khẩn cấp trước yêu cầu thông thường, cảnh báo nghiêm trọng trước thông báo thông tin, hoặc tác vụ có mức ưu tiên cao trước tác vụ nền.

Java 5 cung cấp **`PriorityBlockingQueue`** trong `java.util.concurrent`. Đây là một triển khai của `BlockingQueue`, lưu phần tử theo thứ tự ưu tiên được xác định bởi thứ tự tự nhiên (`Comparable`) hoặc một `Comparator`. Phần tử ở đầu hàng đợi là phần tử đứng trước theo quy tắc so sánh đã chọn.

`PriorityBlockingQueue` vẫn là API chuẩn trong Java hiện đại. Nó hữu ích khi nhiều luồng cùng thêm và lấy công việc, đồng thời consumer cần chọn phần tử theo mức ưu tiên thay vì FIFO.

Bài thuộc chương **BlockingQueue** của module **JAVA_VERSION_JAVA5**. Trọng tâm là cách định nghĩa thứ tự, hành vi lấy phần tử, giới hạn của queue, xử lý các phần tử cùng ưu tiên và những rủi ro như starvation, thay đổi priority khi phần tử đang nằm trong queue. Bài cũng phân biệt priority queue với lập lịch theo thời điểm và lưu ý khi tích hợp với thread pool.

## 2. PriorityBlockingQueue là hàng đợi ưu tiên có đồng bộ

Khai báo cơ bản:

~~~java
import java.util.concurrent.PriorityBlockingQueue;

PriorityBlockingQueue<Integer> queue =
    new PriorityBlockingQueue<Integer>();
~~~

Nếu không truyền comparator, phần tử phải có thứ tự tự nhiên bằng cách triển khai `Comparable`. Với `Integer`, giá trị nhỏ hơn được lấy trước:

~~~java
queue.offer(Integer.valueOf(30));
queue.offer(Integer.valueOf(10));
queue.offer(Integer.valueOf(20));

System.out.println(queue.poll()); // 10
System.out.println(queue.poll()); // 20
System.out.println(queue.poll()); // 30
~~~

Điểm cần nhớ:

- Queue giữ phần tử theo thứ tự ưu tiên, không theo thứ tự đưa vào.
- Queue an toàn khi nhiều luồng cùng thao tác.
- `take()` chờ khi queue rỗng.
- Queue **không giới hạn dung lượng theo hợp đồng API**.
- Các phần tử có cùng mức ưu tiên không được bảo đảm giữ thứ tự FIFO.
- Iterator không bảo đảm duyệt theo thứ tự ưu tiên.

`PriorityBlockingQueue` thường được triển khai bằng cấu trúc heap. Phần tử ở đầu heap là phần tử được lấy tiếp theo. Không nên phụ thuộc vào cấu trúc nội bộ; hãy dựa vào hợp đồng API và dùng `poll()` hoặc `take()` khi cần lấy theo thứ tự.

## 3. Thứ tự tự nhiên bằng Comparable

Nếu kiểu phần tử có một quy tắc sắp xếp mặc định phù hợp, hãy triển khai `Comparable<T>`:

~~~java
final class Job implements Comparable<Job> {
    private final int priority;
    private final String name;

    Job(int priority, String name) {
        this.priority = priority;
        this.name = name;
    }

    public int compareTo(Job other) {
        if (this.priority < other.priority) {
            return -1;
        }
        if (this.priority > other.priority) {
            return 1;
        }
        return 0;
    }

    public String toString() {
        return name + "(priority=" + priority + ")";
    }
}
~~~

Đưa các job vào queue:

~~~java
PriorityBlockingQueue<Job> jobs =
    new PriorityBlockingQueue<Job>();

jobs.offer(new Job(5, "background"));
jobs.offer(new Job(1, "urgent"));
jobs.offer(new Job(3, "normal"));

while (!jobs.isEmpty()) {
    System.out.println(jobs.poll());
}
~~~

Kết quả theo thứ tự:

~~~text
urgent(priority=1)
normal(priority=3)
background(priority=5)
~~~

Trong ví dụ, số nhỏ hơn biểu thị ưu tiên cao hơn. Đây là quy ước của lớp Job, không phải quy tắc cố định của `PriorityBlockingQueue`. Nếu nghiệp vụ muốn số lớn hơn là ưu tiên cao hơn, hãy định nghĩa comparator hoặc `compareTo` theo chiều ngược lại.

### Hợp đồng của compareTo

`compareTo` cần tạo ra thứ tự nhất quán, có tính bắc cầu và không thay đổi tùy tiện trong khi phần tử nằm trong queue. Không nên viết:

~~~java
// Tránh cách này: phép trừ có thể overflow.
public int compareTo(Job other) {
    return this.priority - other.priority;
}
~~~

Nếu hai priority ở hai đầu miền `int`, phép trừ có thể tràn và làm thứ tự sai. Hãy so sánh bằng các nhánh `<`, `>` như ví dụ trên, hoặc dùng một comparator đã kiểm tra tràn phù hợp với phiên bản Java mục tiêu.

`compareTo` trả về số âm nếu đối tượng hiện tại đứng trước, số dương nếu đứng sau và 0 nếu hai đối tượng ngang nhau theo thứ tự đang định nghĩa. Với queue ưu tiên, phần tử được so sánh nhỏ hơn sẽ được lấy trước.

## 4. Dùng Comparator khi cần nhiều quy tắc ưu tiên

Không phải lúc nào lớp nghiệp vụ cũng nên có một thứ tự tự nhiên duy nhất. Ví dụ `Job` có thể được sắp theo mức ưu tiên trong một luồng xử lý, nhưng ở nơi khác lại cần sắp theo thời gian tạo. Khi đó, dùng `Comparator`:

~~~java
import java.util.Comparator;
import java.util.concurrent.PriorityBlockingQueue;

final class Job {
    final int priority;
    final String name;

    Job(int priority, String name) {
        this.priority = priority;
        this.name = name;
    }
}

Comparator<Job> byPriority = new Comparator<Job>() {
    public int compare(Job left, Job right) {
        if (left.priority < right.priority) {
            return -1;
        }
        if (left.priority > right.priority) {
            return 1;
        }
        return 0;
    }
};

PriorityBlockingQueue<Job> jobs =
    new PriorityBlockingQueue<Job>(11, byPriority);
~~~

Constructor nhận capacity ban đầu và comparator. Giá trị `11` chỉ là dung lượng ban đầu được cấp cho cấu trúc lưu trữ; nó **không phải giới hạn số phần tử tối đa**.

Nếu cần ưu tiên số lớn trước, có thể đảo chiều so sánh:

~~~java
Comparator<Job> highestNumberFirst = new Comparator<Job>() {
    public int compare(Job left, Job right) {
        if (left.priority > right.priority) {
            return -1;
        }
        if (left.priority < right.priority) {
            return 1;
        }
        return 0;
    }
};
~~~

Hãy đặt tên comparator theo chiều ưu tiên để người đọc không phải suy luận. Ví dụ `highestNumberFirst` nói rõ số lớn đứng trước.

### Chọn Comparable hay Comparator?

| Tiêu chí | Comparable | Comparator |
|---|---|---|
| Quy tắc nằm ở đâu? | Trong chính lớp phần tử | Ở đối tượng so sánh bên ngoài |
| Số quy tắc sắp xếp | Thường một thứ tự tự nhiên | Có thể có nhiều quy tắc |
| Khi dùng | Thứ tự mặc định có ý nghĩa ổn định của kiểu | Thứ tự phụ thuộc use case |
| Thay đổi lớp phần tử | Cần sửa lớp để đổi natural order | Có thể thêm comparator mà không sửa lớp |

Không nên nhồi một quy tắc nghiệp vụ tạm thời vào `compareTo` nếu cùng kiểu dữ liệu được sử dụng trong nhiều ngữ cảnh khác nhau.

## 5. Xử lý phần tử cùng mức ưu tiên

Nếu comparator trả về `0` cho hai phần tử, queue coi chúng ngang nhau theo thứ tự ưu tiên. **PriorityBlockingQueue không bảo đảm FIFO giữa các phần tử cùng mức ưu tiên.**

Ví dụ:

~~~java
PriorityBlockingQueue<Job> jobs =
    new PriorityBlockingQueue<Job>(11, byPriority);

jobs.offer(new Job(1, "urgent-A"));
jobs.offer(new Job(1, "urgent-B"));
jobs.offer(new Job(1, "urgent-C"));
~~~

Cả ba job có priority bằng nhau. Thứ tự lấy ra không được đảm bảo là A, B, C. Không dựa vào thứ tự tình cờ quan sát được trong một lần chạy.

Nếu nghiệp vụ yêu cầu FIFO trong cùng mức ưu tiên, hãy thêm một số thứ tự tăng dần làm tie-breaker:

~~~java
import java.util.concurrent.atomic.AtomicLong;

final class OrderedJob {
    private static final AtomicLong NEXT_SEQUENCE =
        new AtomicLong(0);

    final int priority;
    final long sequence;
    final String name;

    OrderedJob(int priority, String name) {
        this.priority = priority;
        this.name = name;
        this.sequence = NEXT_SEQUENCE.getAndIncrement();
    }
}

Comparator<OrderedJob> byPriorityThenSequence =
    new Comparator<OrderedJob>() {
        public int compare(OrderedJob left, OrderedJob right) {
            if (left.priority < right.priority) {
                return -1;
            }
            if (left.priority > right.priority) {
                return 1;
            }
            if (left.sequence < right.sequence) {
                return -1;
            }
            if (left.sequence > right.sequence) {
                return 1;
            }
            return 0;
        }
    };
~~~

Khi priority bằng nhau, sequence nhỏ hơn được lấy trước. Thứ tự này phản ánh thời điểm cấp sequence; nếu nhiều producer cạnh tranh, nó không nhất thiết trùng tuyệt đối với thời điểm phần tử được đưa vào queue.

Không dùng phép trừ sequence để so sánh vì số thứ tự `long` cũng có thể tràn sau một thời gian đủ dài. Các nhánh `<` và `>` tránh lỗi tràn trong phép so sánh.

## 6. Các thao tác BlockingQueue quan trọng

`PriorityBlockingQueue` triển khai `BlockingQueue`, vì vậy cung cấp các nhóm thao tác quen thuộc:

| Phương thức | Hành vi |
|---|---|
| `offer(e)` | Thêm phần tử; trả về `true` nếu được nhận |
| `put(e)` | Thêm phần tử; không chờ dung lượng vì queue không bị giới hạn |
| `offer(e, timeout, unit)` | Thêm phần tử; không cần chờ chỗ trống do queue không bị giới hạn |
| `add(e)` | Thêm phần tử; trả về `true` nếu thành công |
| `take()` | Lấy phần tử ưu tiên đầu tiên; chờ nếu queue rỗng |
| `poll()` | Lấy phần tử đầu tiên hoặc trả `null` nếu rỗng |
| `poll(timeout, unit)` | Chờ phần tử tối đa thời gian chỉ định |
| `peek()` | Xem phần tử đầu tiên mà không xóa |
| `remove()` | Lấy và xóa phần tử đầu; ném `NoSuchElementException` nếu rỗng |
| `remainingCapacity()` | Trả `Integer.MAX_VALUE` theo hợp đồng queue không giới hạn |

Ví dụ consumer chờ phần tử:

~~~java
Job next = jobs.take();
process(next);
~~~

Nếu queue đang rỗng, `take()` chờ cho đến khi có phần tử hoặc luồng bị interrupt. Phương thức có thể ném `InterruptedException`, vì vậy consumer cần truyền tiếp hoặc xử lý interruption đúng cách.

Ví dụ chờ có thời hạn:

~~~java
Job next = jobs.poll(2, TimeUnit.SECONDS);

if (next == null) {
    handleNoJobAvailable();
} else {
    process(next);
}
~~~

`poll(timeout, unit)` hữu ích khi consumer chỉ muốn chờ trong một khoảng thời gian. Nó không làm queue trở thành bounded queue; timeout ở đây là thời gian chờ **phần tử xuất hiện**, không phải thời gian chờ có chỗ trống.

### put và timed offer không tạo backpressure theo capacity

Vì queue không giới hạn, `put(e)` không phải chờ consumer lấy phần tử để có chỗ trống. Tương tự, `offer(e, timeout, unit)` không đợi hết timeout chỉ vì queue đang có nhiều phần tử. Không dùng các phương thức này với giả định chúng sẽ làm chậm producer khi backlog tăng.

Nếu cần giới hạn số phần tử chờ, hãy chọn một queue bounded khác hoặc thêm cơ chế admission control bên ngoài.

## 7. Queue không giới hạn: capacity ban đầu không phải capacity tối đa

Đây là đặc điểm quan trọng nhất khi vận hành `PriorityBlockingQueue`:

**Queue có khả năng tăng dung lượng khi cần và không có giới hạn số phần tử theo hợp đồng API.**

Ví dụ:

~~~java
PriorityBlockingQueue<Job> jobs =
    new PriorityBlockingQueue<Job>(100);
~~~

Số `100` là capacity ban đầu của cấu trúc lưu trữ, không có nghĩa queue chỉ nhận tối đa 100 job. Khi cần, cấu trúc có thể mở rộng để nhận thêm phần tử.

Hệ quả:

- `remainingCapacity()` không phải số chỗ còn trống thực tế; nó trả `Integer.MAX_VALUE`.
- `offer()` không từ chối vì queue đã đạt một capacity hữu hạn.
- Producer có thể tiếp tục đưa việc vào khi consumer không theo kịp.
- Backlog có thể giữ nhiều object và payload trong heap.
- Khi bộ nhớ cạn, ứng dụng có thể gặp `OutOfMemoryError`.

Đừng dùng `PriorityBlockingQueue` như một giải pháp tự động giới hạn tải. Nó cung cấp đồng bộ giữa producer-consumer và lấy theo ưu tiên, nhưng không cung cấp bounded admission.

### Khi nào cần bounded admission?

Nếu hệ thống chỉ được phép có tối đa 500 công việc đang chờ hoặc đang xử lý, hãy thực hiện giới hạn ở tầng tiếp nhận. Có thể dùng `Semaphore` để cấp permit trước khi nhận task và trả permit khi task hoàn tất. Nếu chỉ muốn giới hạn số phần tử đang chờ, permit phải được trả khi consumer lấy phần tử; nếu muốn giới hạn toàn bộ task outstanding, trả permit sau khi xử lý xong.

Cũng có thể dùng queue bounded như `ArrayBlockingQueue` hoặc `LinkedBlockingQueue(capacity)` nếu FIFO phù hợp với nghiệp vụ. Không thể chỉ truyền một capacity nhỏ vào constructor `PriorityBlockingQueue` để biến nó thành bounded queue.

## 8. Iterator không duyệt theo thứ tự ưu tiên

Một hiểu lầm phổ biến là nghĩ rằng duyệt `PriorityBlockingQueue` bằng vòng `for-each` sẽ nhận các phần tử từ ưu tiên cao xuống thấp.

~~~java
for (Job job : jobs) {
    System.out.println(job);
}
~~~

Iterator của `PriorityBlockingQueue` **không bảo đảm thứ tự duyệt theo priority**. Nó phản ánh cách phần tử đang được lưu trong cấu trúc nội bộ, không phải một chuỗi đã sắp xếp.

Nếu cần lấy các phần tử theo thứ tự ưu tiên, hãy lặp bằng `poll()`:

~~~java
Job job;
while ((job = jobs.poll()) != null) {
    process(job);
}
~~~

Cách này lấy và xóa từng phần tử theo thứ tự ưu tiên. Nếu chỉ muốn tạo một bản sao đã sắp xếp mà không làm thay đổi queue gốc, hãy sao chép các phần tử vào một collection/list rồi sắp xếp bản sao bằng comparator phù hợp; đừng dựa vào thứ tự iterator.

### toArray cũng không phải API xuất dữ liệu đã sắp xếp

Không suy luận rằng `toArray()` trả mảng theo priority. Nếu cần snapshot theo thứ tự ưu tiên, hãy tạo bản sao rồi sắp xếp bản sao, hoặc poll từ một queue tạm được khởi tạo bằng cùng comparator. Chỉ dùng `poll()` trên queue gốc khi thật sự muốn tiêu thụ các phần tử.

## 9. Thứ tự ưu tiên không đồng nghĩa thứ tự thực thi

`PriorityBlockingQueue` xác định phần tử nào được lấy tiếp theo khi consumer gọi `take()` hoặc `poll()`. Nó không thể:

- Dừng một tác vụ đang chạy để nhường chỗ cho tác vụ ưu tiên cao mới đến.
- Bảo đảm một task ưu tiên cao được xử lý ngay khi có worker đang bận.
- Bảo đảm thứ tự hoàn tất giống thứ tự lấy phần tử.
- Bảo đảm thread nào đang chờ sẽ được đánh thức theo thứ tự FIFO.

Ví dụ, consumer đã lấy task ưu tiên thấp và bắt đầu xử lý. Sau đó một task ưu tiên cao được thêm vào queue. Task đang chạy không tự bị preempt; task ưu tiên cao chỉ đứng trước các phần tử còn chờ.

Nếu có nhiều consumer, một task được lấy trước có thể mất nhiều thời gian xử lý hơn task lấy sau. Do đó thứ tự bắt đầu xử lý và thứ tự hoàn tất là hai khái niệm khác nhau.

Nếu nghiệp vụ yêu cầu ưu tiên có quyền ngắt công việc đang chạy, cần thiết kế cancellation/preemption ở tầng tác vụ và một giao thức an toàn riêng. Queue ưu tiên không tự cung cấp cơ chế đó.

## 10. Starvation: tác vụ ưu tiên thấp có thể chờ mãi

Nếu hệ thống liên tục thêm task ưu tiên cao, task ưu tiên thấp có thể luôn bị đẩy xuống phía sau. Đây là **starvation**.

Ví dụ:

~~~text
Queue ban đầu:
  P1: ưu tiên thấp

Producer tiếp tục thêm:
  P0, P0, P0, P0, ...

Consumer luôn lấy P0 trước.
P1 có thể chờ rất lâu.
~~~

Priority queue đảm bảo thứ tự theo comparator, không đảm bảo mọi phần tử đều được phục vụ trong một thời hạn.

Các hướng giảm starvation:

- **Priority aging:** tăng dần độ ưu tiên theo thời gian chờ, nhưng phải cập nhật cấu trúc heap đúng cách.
- **Nhiều queue theo mức ưu tiên:** mỗi queue giữ một nhóm ưu tiên; scheduler chọn theo weighted round-robin hoặc quota.
- **Giới hạn tỷ lệ:** dành một phần năng lực xử lý cho task ưu tiên thấp.
- **Deadline:** từ chối hoặc xử lý riêng các task đã quá hạn theo chính sách nghiệp vụ.

Không nên viết comparator phụ thuộc trực tiếp vào `System.currentTimeMillis()` hoặc thời gian hiện tại để priority của phần tử tự thay đổi khi nó nằm trong queue. Khi khóa so sánh thay đổi mà không remove/reinsert, cấu trúc heap có thể không còn duy trì thứ tự đúng. Nếu triển khai aging, hãy tái phân loại và đưa phần tử vào lại queue theo một quy trình đồng bộ, hoặc dùng nhiều queue với scheduler riêng.

## 11. Không thay đổi trường priority khi phần tử đang ở trong queue

Queue dựa vào kết quả so sánh tại thời điểm thêm và sắp xếp phần tử. Nếu trường được dùng làm priority thay đổi trong khi phần tử vẫn nằm trong queue, vị trí của phần tử có thể không còn đúng.

Ví dụ lỗi thiết kế:

~~~java
final class MutableJob {
    private int priority;

    MutableJob(int priority) {
        this.priority = priority;
    }

    int getPriority() {
        return priority;
    }

    void setPriority(int priority) {
        this.priority = priority;
    }
}

Comparator<MutableJob> comparator = new Comparator<MutableJob>() {
    public int compare(MutableJob left, MutableJob right) {
        if (left.getPriority() < right.getPriority()) return -1;
        if (left.getPriority() > right.getPriority()) return 1;
        return 0;
    }
};

PriorityBlockingQueue<MutableJob> mutableJobs =
    new PriorityBlockingQueue<MutableJob>(11, comparator);

MutableJob job = new MutableJob(5);
mutableJobs.offer(job);
job.setPriority(1); // Queue không tự sắp xếp lại phần tử.
~~~

Sau thay đổi, queue không tự biết phải sắp xếp lại phần tử. Lời gọi `peek()` hoặc `poll()` có thể không phản ánh thứ tự mà comparator sẽ tạo ra nếu toàn bộ phần tử được xây dựng lại từ đầu.

Cách xử lý an toàn:

1. Dùng trường priority bất biến (`final`) trong đối tượng đã đưa vào queue.
2. Nếu cần đổi priority, phối hợp với consumer để remove phần tử cũ.
3. Cập nhật priority sau khi đã remove thành công.
4. Đưa phần tử trở lại queue để heap sắp xếp theo khóa mới.

Ví dụ ý tưởng:

~~~java
if (jobs.remove(job)) {
    job = job.withPriority(1);
    jobs.offer(job);
}
~~~

Ví dụ giả định `withPriority` tạo đối tượng mới bất biến. Trong môi trường nhiều producer-consumer, cần xử lý trường hợp consumer đã lấy task trước khi `remove` thành công; việc đổi priority phải tuân theo giao thức đồng bộ của ứng dụng.

`remove(Object)` tìm phần tử theo `equals`, không tìm theo comparator. Nếu lớp không override `equals`, việc remove thường dựa trên cùng tham chiếu đối tượng.

## 12. PriorityBlockingQueue và các queue khác

| Queue | Thứ tự lấy phần tử | Có chờ khi rỗng? | Giới hạn dung lượng |
|---|---|---|---|
| `ArrayBlockingQueue` | FIFO | Có, với `take()` | Có giới hạn cố định |
| `LinkedBlockingQueue` | FIFO | Có, với `take()` | Có thể giới hạn; constructor mặc định có dung lượng rất lớn |
| `PriorityBlockingQueue` | Theo natural order/comparator | Có, với `take()` | Không giới hạn theo hợp đồng |
| `SynchronousQueue` | Handoff trực tiếp, không lưu backlog | Có | Không lưu phần tử chờ |
| `DelayQueue` | Phần tử hết delay sớm nhất có thể lấy trước | Có, chờ phần tử đến hạn | Không giới hạn theo hợp đồng |

Chọn `PriorityBlockingQueue` khi thứ tự ưu tiên là yêu cầu thực sự. Nếu chỉ cần FIFO và muốn bounded capacity, `ArrayBlockingQueue` hoặc `LinkedBlockingQueue(capacity)` thường phù hợp hơn.

Nếu yêu cầu là chỉ lấy công việc khi thời điểm kích hoạt đã đến, hãy xem `DelayQueue` hoặc `ScheduledExecutorService`. Priority dựa trên một con số nghiệp vụ không tự biến thành bộ lập lịch thời gian.

## 13. Tích hợp PriorityBlockingQueue với ThreadPoolExecutor

`ThreadPoolExecutor` nhận một `BlockingQueue<Runnable>`. Có thể truyền `PriorityBlockingQueue<Runnable>` để worker lấy các task đang chờ theo comparator. Tuy nhiên cần lưu ý hai vấn đề.

### Task phải so sánh được

Nếu không truyền comparator, các phần tử `Runnable` được đưa vào queue phải triển khai `Comparable` với kiểu tương thích. Nếu queue cần comparator, comparator phải hiểu kiểu phần tử thực tế được đưa vào.

### submit thường bọc task trong FutureTask

`ExecutorService.submit(...)` thường tạo một đối tượng `RunnableFuture` (thường là `FutureTask`) rồi gửi đối tượng wrapper đó vào executor. `FutureTask` không triển khai `Comparable` mặc định. Vì vậy, chỉ tạo một `PriorityBlockingQueue<Runnable>` rồi gọi `submit` với các tác vụ tùy ý có thể dẫn đến `ClassCastException` khi queue cần so sánh các wrapper.

Nếu muốn dùng priority cùng `submit`, cần thiết kế `ThreadPoolExecutor`/`AbstractExecutorService` phù hợp, chẳng hạn override `newTaskFor` để tạo một `RunnableFuture` có thể so sánh và giữ metadata ưu tiên. Đây là phần tích hợp chuyên biệt, cần kiểm tra cả cancellation, remove và tie-breaking.

Ngoài ra, các task được dùng để khởi động worker lõi có thể được giao trực tiếp cho worker thay vì đi qua queue. Vì vậy priority chỉ sắp xếp những task thực sự đang chờ trong queue; nó không sắp xếp lại task đã chạy hoặc preempt task đang chạy.

Do `PriorityBlockingQueue` không giới hạn dung lượng và luôn có thể nhận thêm phần tử khi còn bộ nhớ, `ThreadPoolExecutor` thường đưa task vào queue sau khi đạt `corePoolSize`. Queue tiếp tục nhận task nên điều kiện mở rộng worker đến `maximumPoolSize` thường không xảy ra. Vì thế, cấu hình `maximumPoolSize` lớn không tự làm pool tăng worker khi dùng queue này.

Không xem `PriorityBlockingQueue` như một tùy chọn cấu hình đơn giản để biến mọi `ExecutorService` thành scheduler ưu tiên. Nếu chỉ cần một queue ưu tiên độc lập giữa producer và consumer, dùng trực tiếp `PriorityBlockingQueue` thường dễ hiểu hơn. Nếu cần pool ưu tiên, phải thiết kế wrapper và vòng đời task có chủ đích.

## 14. Ví dụ thực hành: consumer lấy job theo ưu tiên

Ví dụ sau dùng thứ tự tự nhiên của `Job`. Số priority nhỏ hơn được lấy trước; nếu bằng nhau, sequence nhỏ hơn được lấy trước:

~~~java
import java.util.concurrent.PriorityBlockingQueue;
import java.util.concurrent.atomic.AtomicLong;

public class PriorityQueueDemo {

    static final class Job implements Comparable<Job> {
        private static final AtomicLong NEXT =
            new AtomicLong(0);

        private final int priority;
        private final long sequence;
        private final String name;

        Job(int priority, String name) {
            this.priority = priority;
            this.name = name;
            this.sequence = NEXT.getAndIncrement();
        }

        public int compareTo(Job other) {
            if (priority < other.priority) {
                return -1;
            }
            if (priority > other.priority) {
                return 1;
            }
            if (sequence < other.sequence) {
                return -1;
            }
            if (sequence > other.sequence) {
                return 1;
            }
            return 0;
        }

        public String toString() {
            return name + "[priority=" + priority + "]";
        }
    }

    public static void main(String[] args) {
        PriorityBlockingQueue<Job> queue =
            new PriorityBlockingQueue<Job>();

        queue.offer(new Job(5, "background"));
        queue.offer(new Job(1, "urgent-A"));
        queue.offer(new Job(3, "normal"));
        queue.offer(new Job(1, "urgent-B"));

        Job job;
        while ((job = queue.poll()) != null) {
            System.out.println(job);
        }
    }
}
~~~

Kết quả theo thứ tự:

~~~text
urgent-A[priority=1]
urgent-B[priority=1]
normal[priority=3]
background[priority=5]
~~~

Trong ví dụ đơn luồng, sequence làm thứ tự của hai job cùng priority trở nên xác định. Nếu nhiều producer đồng thời tạo job, sequence là thứ tự cấp số nguyên tử; đó là tie-breaker được định nghĩa rõ ràng của ứng dụng.

### Ví dụ consumer chờ bằng take

Khi muốn consumer chờ cho đến khi có job, có thể dùng:

~~~java
Runnable consumer = new Runnable() {
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                Job job = queue.take();
                process(job);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
};
~~~

Nếu queue rỗng, consumer chờ trong `take()`. Khi nhận interrupt, `take()` ném `InterruptedException`; consumer khôi phục cờ rồi kết thúc vòng đời tác vụ. Cần có giao thức shutdown riêng để điều phối tất cả consumer và xử lý những job còn lại trong queue.

## 15. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Nghĩ phần tử thêm trước sẽ được lấy trước | Queue sắp theo priority | Định nghĩa rõ `Comparable` hoặc `Comparator` |
| Nghĩ priority lớn luôn được lấy trước | Chiều sắp xếp phụ thuộc comparator | Ghi rõ quy ước số nhỏ/lớn trong code |
| Dùng iterator để xử lý theo ưu tiên | Iterator không bảo đảm thứ tự | Dùng `poll()`/`take()` |
| Nghĩ capacity constructor là giới hạn tối đa | Đây chỉ là capacity ban đầu | Thêm admission control nếu cần giới hạn |
| Dùng `put()` để tạo backpressure | Queue không chờ chỗ trống | Dùng bounded queue hoặc semaphore |
| Nghĩ phần tử cùng priority là FIFO | Không có bảo đảm ổn định | Thêm sequence làm tie-breaker |
| Thay priority khi task đang nằm trong queue | Heap không tự sắp xếp lại | Remove rồi reinsert theo giao thức an toàn |
| Comparator dùng phép trừ | Có thể overflow | So sánh bằng `<` và `>` |
| Dùng priority động theo thời gian hiện tại | Kết quả comparator thay đổi khi phần tử nằm trong heap | Tái phân loại/reinsert hoặc thiết kế scheduler riêng |
| Để task ưu tiên thấp chờ mãi | Dòng task ưu tiên cao liên tục | Aging có kiểm soát, quota hoặc nhiều queue |
| Dùng PBQ cho tác vụ có deadline | Priority không biểu diễn thời điểm được phép chạy | Dùng DelayQueue hoặc ScheduledExecutorService |
| Gọi submit vào pool có PBQ mà không xử lý FutureTask | Wrapper không nhất thiết Comparable | Tạo RunnableFuture có thứ tự hoặc dùng cách tích hợp chuyên biệt |

## 16. Bài tập tự kiểm tra

### Bài 1 — Natural order

~~~java
PriorityBlockingQueue<Integer> queue =
    new PriorityBlockingQueue<Integer>();

queue.offer(8);
queue.offer(2);
queue.offer(5);

System.out.println(queue.poll());
~~~

**Đáp án:** `2`. `Integer` dùng natural order tăng dần nên phần tử nhỏ nhất được lấy trước.

### Bài 2 — Priority bằng nhau

Ba phần tử có cùng priority được thêm lần lượt A, B, C. Queue có bảo đảm trả về A, B, C không?

**Đáp án:** Không. `PriorityBlockingQueue` không bảo đảm FIFO giữa các phần tử cùng thứ tự ưu tiên. Thêm sequence vào comparator nếu nghiệp vụ cần tie-breaker ổn định.

### Bài 3 — Iterator

Duyệt queue bằng vòng for-each có bảo đảm phần tử ưu tiên cao nhất xuất hiện đầu tiên không?

**Đáp án:** Không. Iterator không bảo đảm thứ tự priority. Dùng `poll()` hoặc `take()` để tiêu thụ theo thứ tự.

### Bài 4 — Capacity

Khởi tạo `new PriorityBlockingQueue<Job>(20)`. Khi thêm phần tử thứ 21, queue có từ chối vì đầy không?

**Đáp án:** Không phải vì capacity 20. Đây là capacity ban đầu, queue không giới hạn dung lượng theo hợp đồng. Bộ nhớ vẫn là giới hạn thực tế.

### Bài 5 — Blocking behavior

Queue đang rỗng. `poll()` và `take()` khác nhau thế nào?

**Đáp án:** `poll()` trả `null` ngay; `take()` chờ cho đến khi có phần tử hoặc luồng bị interrupt.

### Bài 6 — Backpressure

Một producer thêm task nhanh hơn consumer xử lý. `put()` có tự chờ khi queue tăng lớn không?

**Đáp án:** Không. Queue không giới hạn nên `put()` không chờ dung lượng. Cần bounded admission bằng semaphore hoặc một queue bounded khác nếu nghiệp vụ yêu cầu giới hạn.

### Bài 7 — Thay đổi priority

Một task đã được đưa vào queue rồi priority của nó thay đổi. Queue có tự sắp xếp lại không?

**Đáp án:** Không. Kết quả so sánh thay đổi nhưng heap không tự biết để di chuyển phần tử. Hãy remove thành công, cập nhật và reinsert theo giao thức đồng bộ.

### Bài 8 — Chọn API lập lịch

Cần chạy một tác vụ sau 30 giây và lặp lại mỗi phút. Có nên dùng `PriorityBlockingQueue` trực tiếp không?

**Đáp án:** Không phải lựa chọn phù hợp nhất. `PriorityBlockingQueue` chỉ sắp thứ tự phần tử theo comparator; nó không tự quản lý thời điểm đến hạn. Dùng `ScheduledExecutorService` với `schedule` hoặc `scheduleAtFixedRate`/`scheduleWithFixedDelay`.

## 17. Ghi nhớ khi áp dụng trong Java hiện đại

**`PriorityBlockingQueue` là một BlockingQueue an toàn luồng, lấy phần tử theo natural order hoặc Comparator.** Dùng `Comparable` khi kiểu phần tử có thứ tự tự nhiên phù hợp; dùng `Comparator` khi quy tắc ưu tiên phụ thuộc use case. Nếu các phần tử cùng priority cần FIFO, hãy thêm sequence làm tie-breaker vì queue không bảo đảm thứ tự ổn định cho các phần tử bằng nhau.

`take()` chờ khi queue rỗng, còn `poll()` lấy ngay và trả `null` nếu không có phần tử. Iterator và `toArray()` không phải cách lấy dữ liệu đã sắp xếp; hãy dùng `poll()`/`take()` khi cần thứ tự ưu tiên. Capacity constructor chỉ là dung lượng ban đầu: queue không giới hạn và không tự tạo backpressure. Khi cần giới hạn backlog, hãy bổ sung admission control hoặc chọn queue bounded phù hợp.

Giữ priority bất biến khi phần tử nằm trong queue, tránh comparator thay đổi theo thời gian, theo dõi starvation của task ưu tiên thấp và phân biệt priority với deadline. Nếu tích hợp với `ThreadPoolExecutor`, phải xử lý wrapper `FutureTask` của `submit` và nhớ rằng queue không preempt tác vụ đang chạy. Đây là những nguyên tắc giúp dùng `PriorityBlockingQueue` đúng mục đích trong Java hiện đại.
