# Ứng dụng xử lý công việc theo mức ưu tiên với `Queue` và `PriorityQueue`

## 1. Bài toán và mục tiêu

Trong một hệ thống, không phải công việc nào cũng cần được xử lý theo đúng thứ tự tiếp nhận. Chẳng hạn:

- Cảnh báo mất kết nối thanh toán cần được kiểm tra trước một tác vụ tổng hợp số liệu thông thường.
- Công việc khôi phục dịch vụ quan trọng có thể được xếp trước tác vụ cập nhật báo cáo.
- Yêu cầu hỗ trợ khách hàng ở mức khẩn cấp có thể được ưu tiên hơn yêu cầu ít ảnh hưởng.
- Bộ xử lý batch muốn lấy tác vụ quan trọng nhất **trong số những tác vụ hiện đang chờ**, thay vì luôn lấy tác vụ vào sớm nhất.

`java.util.PriorityQueue`, có mặt từ Java 5 và còn được sử dụng rộng rãi, cung cấp một **hàng đợi ưu tiên** dựa trên heap. Không giống hàng đợi FIFO thông thường, nó lấy phần tử được xem là **nhỏ nhất theo thứ tự so sánh** trước.

Một hệ thống xử lý công việc theo ưu tiên cần giải quyết **hai tầng vấn đề khác nhau**:

1. **Tổ chức thứ tự lấy việc:** xác định tác vụ nào được `poll()` hoặc `take()` tiếp theo. `PriorityQueue` xử lý tầng này.
2. **Thực thi công việc:** chạy hành động, kiểm soát số luồng, xử lý lỗi, retry, giới hạn tải và bảo đảm hoàn thành. Bản thân `PriorityQueue` **không tự cung cấp** những năng lực này.

Sau bài học, bạn cần có khả năng:

1. Xây mô hình `Job` có mức ưu tiên, dữ liệu tác vụ và thứ tự tiếp nhận.
2. Định nghĩa `Comparator` đúng để tác vụ quan trọng được lấy trước.
3. Giữ **FIFO giữa những tác vụ cùng mức ưu tiên** bằng khóa phụ `sequence` thay vì dựa vào sự ổn định không được bảo đảm của heap.
4. Sử dụng đúng `offer`, `peek`, `poll` và nhận diện giới hạn thứ tự duyệt.
5. Thiết kế cách cập nhật ưu tiên, xử lý lỗi, tránh starvation và kiểm soát tải.
6. Phân biệt `PriorityQueue` đơn luồng với `PriorityBlockingQueue` khi có nhiều producer/consumer.
7. Chọn giải pháp phù hợp với độ bền dữ liệu, khả năng mở rộng và yêu cầu nghiệp vụ thực tế.

> **Phạm vi:** Bài tập trung vào những đặc tính của Java Collections Framework và concurrency API vẫn áp dụng trong Java hiện đại. Không sử dụng những kỹ thuật lập lịch hay API đồng thời đã lỗi thời.

## 2. Hiểu hợp đồng `Queue` trước khi chọn `PriorityQueue`

`Queue<E>` là một interface trong Java Collections Framework. Những phương thức thường gặp:

| Nhu cầu | Phương thức trả giá trị đặc biệt | Phương thức ném ngoại lệ khi không thể thực hiện |
| --- | --- | --- |
| Thêm phần tử | `offer(e)` | `add(e)` |
| Lấy và xóa phần tử đầu | `poll()` | `remove()` |
| Chỉ xem phần tử đầu | `peek()` | `element()` |

Với hàng đợi rỗng, `poll()` và `peek()` trả về `null`; `remove()` và `element()` ném `NoSuchElementException`. `Queue` dùng `null` như tín hiệu không có phần tử ở các API này, vì vậy `PriorityQueue` **không cho phép chèn phần tử `null`**.

Đối với các hàng đợi có giới hạn dung lượng, `offer(e)` có thể trả `false` khi không có chỗ, còn `add(e)` có thể ném `IllegalStateException`. `PriorityQueue` thông thường là hàng đợi **không giới hạn dung lượng bằng một con số cấu hình cố định**; việc thêm vẫn có thể thất bại vì cạn tài nguyên, chẳng hạn `OutOfMemoryError`. `initialCapacity` chỉ là kích thước bộ nhớ ban đầu, **không phải giới hạn công việc được phép nhận**.

### 2.1. FIFO và hàng đợi ưu tiên khác nhau ở đâu?

Hàng đợi FIFO thông thường, chẳng hạn `ArrayDeque` dùng như `Queue`, lấy phần tử theo thứ tự thêm:

```java
import java.util.ArrayDeque;
import java.util.Queue;

Queue<String> fifo = new ArrayDeque<>();
fifo.offer("LOW");
fifo.offer("CRITICAL");

System.out.println(fifo.poll()); // LOW
```

`PriorityQueue` lấy phần tử theo thứ tự do `Comparable` hoặc `Comparator` quy định:

```java
import java.util.PriorityQueue;
import java.util.Queue;

Queue<Integer> scores = new PriorityQueue<>();
scores.offer(30);
scores.offer(10);
scores.offer(20);

System.out.println(scores.poll()); // 10
System.out.println(scores.poll()); // 20
System.out.println(scores.poll()); // 30
```

Đối với số nguyên, “nhỏ nhất” là số nhỏ nhất về mặt tự nhiên. Nhưng trong nghiệp vụ, “ưu tiên cao nhất” thường được biểu diễn bằng **điểm thấp hơn** như `CRITICAL = 0`, `HIGH = 1`. Quan trọng là thống nhất ý nghĩa `Comparator` và cách ứng dụng đọc kết quả.

### 2.2. Không phải hàng đợi đã được sắp xếp toàn bộ để duyệt

`PriorityQueue` sử dụng một **heap**. Nó bảo đảm `peek()` và `poll()` nhìn thấy/lấy phần tử đầu có mức ưu tiên theo comparator, chứ **không** bảo đảm iterator trả toàn bộ phần tử theo thứ tự ưu tiên.

Mã sai về giả định:

```java
PriorityQueue<Integer> q = new PriorityQueue<>();
q.offer(40);
q.offer(10);
q.offer(30);
q.offer(20);

// Không nên kỳ vọng vòng lặp dưới đây in 10, 20, 30, 40.
for (Integer value : q) {
    System.out.println(value);
}
```

Nếu muốn **xem trước thứ tự lấy việc mà không thay đổi hàng đợi gốc**, hãy sao chép rồi `poll()` lần lượt; cách này chỉ phù hợp khi trạng thái gốc không bị sửa đồng thời:

```java
PriorityQueue<Integer> copy = new PriorityQueue<>(q);
while (!copy.isEmpty()) {
    System.out.println(copy.poll()); // 10, 20, 30, 40
}
```

Không dùng `toString()`, `iterator()` hay `toArray()` của `PriorityQueue` làm cam kết thứ tự hiển thị. Nếu muốn danh sách hiển thị có thứ tự, có thể tạo bản chụp rồi `sort` bằng cùng comparator hoặc sử dụng bản sao để `poll()`.

## 3. Thiết kế mô hình công việc và quy tắc ưu tiên

Trước khi viết mã, phải xác định chính sách:

- **Mức ưu tiên:** `CRITICAL`, `HIGH`, `NORMAL`, `LOW`.
- **Thứ tự giữa các mức:** `CRITICAL` trước `HIGH`, rồi `NORMAL`, cuối cùng `LOW`.
- **Tác vụ cùng mức:** lấy công việc nhận trước bằng `sequence` tăng dần.
- **Điểm ra khỏi hàng đợi:** công việc đã được lấy ra để chạy không tự quay lại chỉ vì xuất hiện công việc mới ưu tiên cao hơn.
- **Kết quả và lỗi:** xử lý bên ngoài hàng đợi, không để một ngoại lệ làm hỏng toàn bộ vòng dispatch.

Một bảng thứ tự rõ ràng:

| Mức | `rank` | Ý nghĩa |
| --- | ---: | --- |
| `CRITICAL` | 0 | Ảnh hưởng nghiêm trọng, cần xử lý trước |
| `HIGH` | 1 | Quan trọng |
| `NORMAL` | 2 | Thông thường |
| `LOW` | 3 | Có thể xử lý sau |

Dùng một thuộc tính `rank` tường minh giúp tách thứ tự nghiệp vụ khỏi `ordinal()` của enum. Khi thay đổi vị trí hằng enum trong mã nguồn, chúng ta vẫn giữ thứ tự ưu tiên theo hợp đồng mong muốn.

### 3.1. Comparator cần hai cấp sắp xếp

```java
Comparator<Job> order = Comparator
        .comparingInt((Job job) -> job.priority.rank())
        .thenComparingLong(job -> job.sequence);
```

Comparator trả thứ tự:

1. `priority.rank()` thấp hơn được lấy trước.
2. Khi cùng rank, `sequence` thấp hơn được lấy trước.

`PriorityQueue` **không cam kết ổn định** cho các phần tử mà comparator xem là bằng nhau. Thêm số thứ tự sẽ tạo khóa phụ rõ ràng cho các công việc cùng mức ưu tiên. Điều kiện là các `sequence` được cấp phát duy nhất và không bị thay đổi trong thời gian phần tử ở hàng đợi.

Không nên so sánh bằng phép trừ:

```java
// Không nên dùng nếu rank/sequence có miền giá trị lớn:
// (a, b) -> a.rank() - b.rank()
```

Phép trừ có thể tràn số và làm sai quy tắc so sánh. `Comparator.comparingInt`, `comparingLong` hoặc `Integer.compare`, `Long.compare` thể hiện ý định rõ ràng hơn và tránh lỗi tràn số của kiểu so sánh bằng hiệu.

## 4. Ví dụ Java hoàn chỉnh: Bộ xử lý công việc một luồng

Mẫu sau chủ động thực thi trong **một luồng** để minh họa rõ thứ tự lấy việc. Một job gồm mã định danh, mức ưu tiên, thứ tự nhận và hành động `Runnable`.

Lưu toàn bộ trong tệp `PriorityWorkDemo.java`:

```java
import java.util.Comparator;
import java.util.Objects;
import java.util.PriorityQueue;

public final class PriorityWorkDemo {

    enum Priority {
        CRITICAL(0),
        HIGH(1),
        NORMAL(2),
        LOW(3);

        private final int rank;

        Priority(int rank) {
            this.rank = rank;
        }

        int rank() {
            return rank;
        }
    }

    static final class Job {
        final String id;
        final Priority priority;
        final long sequence;
        final Runnable action;

        Job(String id, Priority priority, long sequence, Runnable action) {
            this.id = Objects.requireNonNull(id, "id");
            this.priority = Objects.requireNonNull(priority, "priority");
            this.sequence = sequence;
            this.action = Objects.requireNonNull(action, "action");
        }
    }

    private static final Comparator<Job> ORDER =
            Comparator.comparingInt((Job job) -> job.priority.rank())
                      .thenComparingLong(job -> job.sequence);

    private final PriorityQueue<Job> pending = new PriorityQueue<>(ORDER);
    private long nextSequence = 0;

    public void submit(String id, Priority priority, Runnable action) {
        // Demo đơn luồng: việc gán sequence và offer diễn ra tuần tự.
        Job job = new Job(id, priority, nextSequence++, action);
        pending.offer(job);
    }

    public void executeAll() {
        Job job;
        while ((job = pending.poll()) != null) {
            System.out.print(job.id + " -> ");
            try {
                job.action.run();
            } catch (RuntimeException failure) {
                System.out.println("FAILED: " + failure.getMessage());
                // Ứng dụng thật cần ghi trạng thái và áp dụng retry/DLQ.
            }
        }
    }

    public static void main(String[] args) {
        PriorityWorkDemo scheduler = new PriorityWorkDemo();

        scheduler.submit("L-1", Priority.LOW,
                () -> System.out.println("background"));
        scheduler.submit("H-1", Priority.HIGH,
                () -> System.out.println("urgent A"));
        scheduler.submit("N-1", Priority.NORMAL,
                () -> System.out.println("regular"));
        scheduler.submit("C-1", Priority.CRITICAL,
                () -> System.out.println("incident"));
        scheduler.submit("H-2", Priority.HIGH,
                () -> System.out.println("urgent B"));

        scheduler.executeAll();
    }
}
```

Biên dịch và chạy:

```text
javac PriorityWorkDemo.java
java PriorityWorkDemo
```

Kết quả:

```text
C-1 -> incident
H-1 -> urgent A
H-2 -> urgent B
N-1 -> regular
L-1 -> background
```

**Phân tích:**

- `C-1` được thêm sau nhưng được xử lý trước vì `CRITICAL` có `rank = 0`.
- `H-1` được xử lý trước `H-2` vì cả hai có `HIGH` và `H-1` nhận `sequence` nhỏ hơn.
- `L-1` được thêm đầu tiên nhưng được xử lý sau vì là `LOW`.
- Vòng lặp dùng `poll()` để **xóa hẳn** job đang xử lý khỏi hàng đợi.
- `try/catch` minh họa cách ghi nhận một lỗi nghiệp vụ để không bỏ dở toàn bộ hàng đợi. Nó chưa cung cấp retry hoặc kết quả bền vững sau khi tiến trình dừng.

Đây là một **dispatcher trong bộ nhớ**, không phải job scheduler phân tán, không có lưu trữ bền vững và không thực thi đồng thời. Nó giải quyết đúng bài toán chọn **công việc tiếp theo trong những công việc đang chờ**.

## 5. Thứ tự ưu tiên không đồng nghĩa ngắt tác vụ đang chạy

Một nhầm lẫn nghiêm trọng: “Có `CRITICAL` thì nó chắc chắn được thực hiện trước mọi công việc `LOW`”. Hợp đồng của `PriorityQueue` **không bảo đảm như vậy theo thời gian**.

Giả sử:

1. Lúc 09:00, worker lấy job `LOW-1` và bắt đầu xử lý trong 20 giây.
2. Lúc 09:01, job `CRITICAL-1` mới được thêm vào hàng đợi.
3. Worker hiện tại vẫn đang thực thi `LOW-1`. `PriorityQueue` không tự dừng, preempt hoặc hủy nó.
4. Chỉ khi worker quay lại lấy việc, job `CRITICAL-1` mới được ưu tiên.

Ngay cả khi comparator hoàn hảo, ưu tiên chỉ tác động lên **quyết định lấy việc khỏi queue**, không tác động trực tiếp lên công việc đã được giao cho worker.

Một lịch trình điển hình:

```text
Thời điểm       Worker                          Hàng đợi chờ
t0              lấy LOW-1                       []
t1              đang chạy LOW-1                 [CRITICAL-1]
t2              hoàn thành LOW-1                 [CRITICAL-1]
t3              lấy CRITICAL-1                  []
```

**Hệ quả thiết kế:** Nếu cần phản hồi sự cố trong thời hạn rất ngắn, có thể phải tách worker pool theo nhóm ưu tiên, quản lý timeout/hủy có hợp tác, hoặc thiết kế cơ chế điều phối khác. Chỉ đưa tất cả vào `PriorityQueue` không tạo ra một hệ điều hành có lập lịch preemptive.

## 6. Các thao tác nên dùng trong vòng xử lý công việc

| Thao tác | Ví dụ | Ý nghĩa đối với hệ thống job |
| --- | --- | --- |
| Gửi việc | `queue.offer(job)` | Thêm job vào tập chờ |
| Xem việc tiếp theo | `queue.peek()` | Xem job đầu mà chưa lấy ra |
| Nhận việc tiếp theo | `queue.poll()` | Lấy và xóa job đầu; trả `null` khi rỗng |
| Kiểm tra rỗng | `queue.isEmpty()` | Có việc đang chờ không |
| Đếm chờ | `queue.size()` | Đếm các entry trong queue; không tính job đang chạy |
| Xóa job cụ thể | `queue.remove(job)` | Cố xóa một job còn chờ theo `equals` |
| Tìm job | `queue.contains(job)` | Kiểm tra sự tồn tại theo `equals`, không theo comparator |

Nếu queue rỗng, `poll()` an toàn hơn `remove()` trong vòng lặp mà việc rỗng là bình thường. `peek()` không làm thay đổi queue, nhưng đừng tách `peek()` và `poll()` thành hai bước rồi mặc định sẽ cùng một job khi có nhiều luồng; `PriorityQueue` vốn không an toàn đa luồng, và ngay cả với hàng đợi concurrent, hai thao tác riêng lẻ không tạo thành một giao dịch nguyên tử.

### 6.1. Độ phức tạp thuật toán

Các đặc tính quan trọng của `PriorityQueue`:

| Phép toán | Độ phức tạp thông thường | Nhận xét |
| --- | --- | --- |
| `offer(e)` / `add(e)` | `O(log n)` | Heap điều chỉnh vị trí phần tử |
| `poll()` / `remove()` đầu hàng | `O(log n)` | Lấy phần tử ưu tiên cao nhất theo comparator |
| `peek()` / `element()` | `O(1)` | Chỉ xem head |
| `contains(e)` | `O(n)` | Không có chỉ mục tìm theo ID mặc định |
| `remove(Object)` | `O(n)` | Thường phải tìm phần tử rồi chỉnh heap |
| `size()` | `O(1)` | Chỉ cho biết số phần tử còn trong queue |

Độ phức tạp trên không bao gồm thời gian **thực thi chính job**, ví dụ gọi API bên ngoài hoặc ghi cơ sở dữ liệu. Không nên coi một queue có thao tác nhanh là hệ thống xử lý công việc chắc chắn có latency thấp.

### 6.2. `PriorityQueue` không cấm job trùng

Nếu dùng hai entry có cùng mã ID, `PriorityQueue` vẫn có thể chứa cả hai. Heap không có cơ chế duy nhất theo `job.id` và không tự loại bỏ duplicate.

```java
PriorityQueue<Integer> q = new PriorityQueue<>();
q.offer(5);
q.offer(5);

System.out.println(q.size()); // 2
```

Khi cần tránh tác vụ trùng, phải thiết kế riêng: ví dụ một `Map<String, Job>` theo ID kết hợp với queue, hoặc đảm bảo idempotency ở tầng lưu trữ. Lưu ý khi dùng thêm `Map`, việc thêm/xóa giữa map và queue cần nhất quán, đặc biệt nếu có nhiều luồng.

## 7. Tăng hoặc giảm ưu tiên công việc đang chờ

Một heap được tổ chức theo kết quả comparator **tại thời điểm phần tử được chèn hoặc cấu trúc được điều chỉnh**. Nếu âm thầm sửa các trường quyết định thứ tự của phần tử đã nằm trong `PriorityQueue`, heap **không tự sắp xếp lại** theo giá trị mới.

Ví dụ **không nên làm**:

```java
class MutableJob {
    int rank;
    MutableJob(int rank) { this.rank = rank; }
}

PriorityQueue<MutableJob> q = new PriorityQueue<>(
        Comparator.comparingInt(job -> job.rank)
);

MutableJob job = new MutableJob(3);
q.offer(job);

// job.rank = 0; // Không có thông báo cho PriorityQueue để chỉnh heap.
// Kết quả poll/peek sau đó có thể không còn tuân thủ ưu tiên dự kiến.
```

Mô hình tốt hơn:

1. Giữ thuộc tính ảnh hưởng comparator **bất biến** khi job đang trong queue.
2. Nếu thay đổi ưu tiên, **xóa entry cũ** rồi **đưa entry mới** với rank/sequence mới.
3. Nếu job đã được worker lấy ra, không thể dùng `remove` khỏi queue để thay đổi job đang thực thi.
4. Xác định chính sách giữ thứ tự cũ hay cấp sequence mới khi chuyển cấp ưu tiên.

Ví dụ khi nắm chính xác tham chiếu `Job oldJob` trong queue:

```java
boolean removed = queue.remove(oldJob); // O(n).
if (removed) {
    // Tạo đối tượng Job mới bất biến với mức ưu tiên mới.
    // queue.offer(updatedJob);
} else {
    // Job có thể đã được poll/cancel hoặc không tồn tại.
}
```

Đây là mã minh họa, với `queue` và `updatedJob` được quản lý trong thành phần điều phối. Nếu có nhiều luồng, cả quá trình **xác nhận trạng thái → xóa → tạo mới → chèn** phải được bảo vệ như một thao tác phối hợp, hoặc dùng cấu trúc dữ liệu/giao thức cập nhật thích hợp. `PriorityBlockingQueue` có thread safety cho các thao tác riêng lẻ nhưng không làm chuỗi thao tác nói trên tự trở thành nguyên tử.

Nếu cần reprioritize số lượng lớn job theo ID với hiệu năng tốt, có thể cân nhắc thiết kế bổ sung index hoặc lazy invalidation có version; không nên giả định `PriorityQueue` hỗ trợ `decreaseKey` trực tiếp như một số cấu trúc heap trong giáo trình thuật toán.

## 8. Công việc đa luồng: `PriorityQueue` không thread-safe

`PriorityQueue` **không được đồng bộ hóa**. Nếu nhiều thread thêm/xóa đồng thời mà không có cơ chế bảo vệ, có thể gặp race condition hoặc trạng thái không nhất quán. Đồng thời, số `sequence` trong ví dụ một luồng cũng chưa được đồng bộ.

Đối với mô hình nhiều producer và consumer, thư viện Java cung cấp `java.util.concurrent.PriorityBlockingQueue<E>`:

```java
import java.util.Comparator;
import java.util.concurrent.PriorityBlockingQueue;
import java.util.concurrent.atomic.AtomicLong;

PriorityBlockingQueue<PriorityWorkDemo.Job> waiting =
        new PriorityBlockingQueue<>(11, Comparator
                .comparingInt((PriorityWorkDemo.Job job) ->
                        job.priority.rank())
                .thenComparingLong(job -> job.sequence));

AtomicLong counter = new AtomicLong();

waiting.offer(new PriorityWorkDemo.Job(
        "H-3",
        PriorityWorkDemo.Priority.HIGH,
        counter.getAndIncrement(),
        () -> System.out.println("Work from another producer")
));

PriorityWorkDemo.Job next = waiting.take(); // Chờ nếu queue rỗng.
next.action.run();
```

Đoạn mã dùng lại các kiểu lồng `Job`, `Priority` của ví dụ phần 4, nên đặt cùng package hoặc điều chỉnh mức truy cập thích hợp trong dự án. Đây là **minh họa cách sử dụng API concurrent**, không phải một chương trình worker có đầy đủ khởi động/tắt/dọn dẹp.

Những khác biệt cần nhớ:

| Đặc tính | `PriorityQueue` | `PriorityBlockingQueue` |
| --- | --- | --- |
| Có thứ tự theo comparator | Có | Có |
| An toàn cho các thao tác concurrent riêng lẻ | Không | Có |
| Có `take()` chờ khi không có việc | Không | Có |
| Tự thực thi `Runnable` | Không | Không |
| Có giới hạn dung lượng cứng mặc định | Không | Không |
| Tự bảo đảm job ưu tiên cao kết thúc trước | Không | Không |
| Iterator bảo đảm đã sắp xếp | Không | Không |

`PriorityBlockingQueue.take()` có thể chờ khi queue rỗng và ném `InterruptedException`. Một vòng worker thực tế cần chính sách shutdown rõ ràng:

```java
while (!Thread.currentThread().isInterrupted()) {
    try {
        PriorityWorkDemo.Job job = waiting.take();

        try {
            job.action.run();
        } catch (RuntimeException jobFailure) {
            // Ghi trạng thái lỗi; chọn retry hoặc dead-letter.
            System.err.println("Job failed: " + job.id);
        }

    } catch (InterruptedException stop) {
        Thread.currentThread().interrupt();
        break;
    }
}
```

Khi dừng worker, việc gọi `interrupt()` để đánh thức `take()` là một phần của chính sách shutdown; code sở hữu worker phải quản lý thread/executor và trạng thái chưa xử lý. Không được nuốt `InterruptedException` rồi tiếp tục vô hạn như thể không có yêu cầu dừng.

### 8.1. Thứ tự thực tế khi có nhiều worker

Với hai worker, worker A có thể lấy `LOW-1` trước khi `CRITICAL-1` được thêm; worker B có thể lấy `CRITICAL-1` sau đó nhưng **hoàn thành sớm hơn**. Hệ thống không cam kết các job hoàn thành theo thứ tự ưu tiên.

Ngoài ra, việc sử dụng `AtomicLong.getAndIncrement()` làm tie-breaker ở nhiều producer tạo **thứ tự cấp sequence**, chưa chắc đồng nhất với thứ tự chèn thực tế nếu hai thread bị tạm dừng giữa việc lấy sequence và `offer()`. Nếu nghiệp vụ yêu cầu FIFO nghiêm ngặt theo thời điểm tiếp nhận, phải định nghĩa và bảo vệ **một điểm nhận việc** tuần tự hoặc transaction tương ứng.

`PriorityBlockingQueue` cũng không tự triển khai đúng một scheduler có preemption, fair scheduling, retry và độ bền dữ liệu.

## 9. Backpressure: không để hàng đợi vô hạn làm cạn bộ nhớ

Cả `PriorityQueue` và `PriorityBlockingQueue` đều thường được xem là **unbounded** về mặt API: tham số `initialCapacity` không tạo giới hạn tối đa.

Nếu producer thêm 50.000 job/giây nhưng consumer chỉ xử lý 5.000 job/giây, số job chờ tăng nhanh. Với job chứa payload lớn, queue có thể giữ lại nhiều đối tượng và dẫn đến tăng GC hoặc hết bộ nhớ.

### 9.1. Bài toán dung lượng là một phần của thiết kế

Một hệ thống nghiêm túc nên quyết định:

- Chấp nhận nhiều nhất bao nhiêu job **đang chờ + đang xử lý**?
- Khi đã đầy, producer chờ, trả lỗi, hạ mức ưu tiên, ghi ra hệ thống lưu trữ hay bỏ bớt công việc có thể tái tạo?
- Có timeout khi chờ slot không?
- Có quota theo tenant, loại tác vụ hoặc nhóm ưu tiên không?
- Có cần ưu tiên cho khẩn cấp mà không để nhóm thông thường bị bỏ đói?

Các quyết định trên không được giải quyết chỉ bằng cách thay `PriorityQueue` thành `PriorityBlockingQueue`.

### 9.2. Giới hạn bằng `Semaphore`

Một kỹ thuật cho xử lý trong bộ nhớ là dùng `Semaphore` giới hạn **số job đang chờ hoặc đang chạy**. Ví dụ minh họa:

```java
import java.util.concurrent.PriorityBlockingQueue;
import java.util.concurrent.Semaphore;

final class BoundedPriorityDispatcher {
    private final PriorityBlockingQueue<RunnableJob> waiting;
    private final Semaphore slots = new Semaphore(100);

    BoundedPriorityDispatcher(java.util.Comparator<RunnableJob> comparator) {
        waiting = new PriorityBlockingQueue<>(11, comparator);
    }

    void submit(RunnableJob job) throws InterruptedException {
        slots.acquire(); // Chờ đến khi còn quyền nhận một job.
        boolean submitted = false;
        try {
            waiting.put(job); // PBQ tự nó không giới hạn capacity.
            submitted = true;
        } finally {
            if (!submitted) {
                slots.release();
            }
        }
    }

    void processOne() throws InterruptedException {
        RunnableJob job = waiting.take();
        try {
            job.run();
        } finally {
            slots.release(); // Trả slot sau khi job thực sự kết thúc.
        }
    }

    interface RunnableJob extends Runnable {
    }
}
```

Khi sử dụng phải truyền comparator nhất quán cho `RunnableJob`, ví dụ comparator sử dụng priority rank và sequence. `processOne()` là một lần thực thi do worker của ứng dụng chủ động gọi, không phải một thread tự được tạo khi khởi tạo dispatcher.

**Ý nghĩa của giới hạn:** Mỗi job được nhận phải giữ một permit cho đến khi hoàn thành hoặc bị hủy theo một đường có trả permit. Nếu bỏ một job khỏi queue do hủy/timeout, cần hoàn trả permit đúng **một lần** theo chính sách ownership. Nếu worker bị dừng khi đang có job, cần giải quyết việc cleanup và xử lý công việc còn dở dang. Đoạn minh họa tập trung vào backpressure, chưa bao gồm mọi trường hợp shutdown/cancellation.

Nếu chính sách muốn giới hạn **chỉ số lượng đang chờ**, có thể trả permit ngay khi worker lấy job ra khỏi queue thay vì lúc hoàn thành. Hai cách đo dung lượng có ý nghĩa khác nhau; phải lựa chọn theo hợp đồng hệ thống.

### 9.3. Lưu ý khi dùng `ThreadPoolExecutor`

`ThreadPoolExecutor` có thể nhận `BlockingQueue<Runnable>`; tuy nhiên không nên đưa ngay một `PriorityBlockingQueue<Runnable>` vào executor rồi mặc định mọi task submit qua `submit()` sẽ được xếp đúng ưu tiên. `submit()` thường bọc nhiệm vụ trong `FutureTask`; các wrapper này không tự có comparator theo mức ưu tiên của `Job`, nên cần thiết kế tích hợp cụ thể.

Ngoài ra, với **unbounded work queue**, `maximumPoolSize` thường không phát huy tác dụng mở rộng số worker như trực giác của người đọc; executor ưu tiên đưa công việc vào queue hơn là mở thêm thread vượt `corePoolSize` trong hoàn cảnh thông thường.

Nếu yêu cầu một executor ưu tiên hoàn chỉnh, nên thiết kế lớp tác vụ và đường nạp job theo đúng contract `Runnable`/`Future`, comparator, cancellation và shutdown; hoặc dùng dispatcher riêng kết hợp worker pool. Không đánh đồng một queue thread-safe với một execution framework hoàn chỉnh.

## 10. Starvation: ưu tiên cao có thể làm công việc thấp chờ vô thời hạn

Giả sử job `LOW-1` đang chờ, nhưng hệ thống **liên tục** nhận những job `CRITICAL` hoặc `HIGH` nhanh hơn tốc độ xử lý. Nếu luôn chọn mức ưu tiên cao nhất, `LOW-1` có thể không bao giờ được chạy.

Đó là **starvation**: tác vụ vẫn hợp lệ nhưng liên tục bị hoãn vì chính sách ưu tiên. Hàng đợi ưu tiên cơ bản không cung cấp fairness hoặc SLA chờ tối đa.

Những cách khắc phục tùy yêu cầu:

1. **Aging có kiểm soát:** tăng ưu tiên hiệu dụng khi job chờ đủ lâu.
2. **Quota/weighted scheduling:** xử lý một số job mức cao rồi dành lượt cho mức khác.
3. **Tách worker hoặc hàng đợi:** bảo đảm năng lực tối thiểu cho từng nhóm.
4. **Deadline rõ ràng:** tác vụ có thời hạn xử lý có thể cần scheduling theo deadline thay vì mức ưu tiên tĩnh.
5. **Giới hạn nguồn việc ưu tiên cao:** tránh một client/tenant chiếm toàn bộ hệ thống.

### 10.1. Đừng đặt đồng hồ biến thiên trực tiếp vào comparator của heap

Ví dụ dễ gây lỗi:

```java
// Không nên dùng comparator phụ thuộc trực tiếp vào thời gian hiện tại:
// Comparator<Job> order = Comparator.comparingInt(
//     job -> job.priority.rank() - calculateAging(System.nanoTime(), job)
// );
```

Khi thời gian thay đổi, thứ tự so sánh giữa những phần tử đã ở trong heap cũng có thể thay đổi, nhưng `PriorityQueue` **không tự sắp xếp lại** theo sự thay đổi đó. Nếu comparator thay đổi ý nghĩa trong lúc queue chứa dữ liệu, lựa chọn `peek()/poll()` có thể không còn phù hợp mong đợi.

Một cách an toàn hơn cho aging là:

- Vào mốc thời gian xác định, xây lại queue với **điểm ưu tiên hiệu dụng đã được tính cố định** cho mỗi job, hoặc
- Lưu job trong nhiều queue theo cấp và dùng scheduler điều phối vòng, hoặc
- Dùng cấu trúc/scheduler hỗ trợ chính sách ưu tiên động và kiểm thử công bằng.

Các phương án cần định nghĩa rõ khi nào điểm aging thay đổi, trường hợp nào được nâng hạng và liệu thứ tự trong cùng hạng có cần giữ FIFO hay không.

### 10.2. Ưu tiên khác với deadline scheduling

Nếu yêu cầu là “chạy sau 30 giây” hoặc “không chạy trước một thời điểm”, `PriorityQueue` **không tự chờ theo đồng hồ**. `PriorityBlockingQueue.take()` lấy phần tử đầu **ngay khi hàng có phần tử**, không đợi đến thời điểm do bạn lưu trong job.

Đối với tác vụ cần thực thi theo thời điểm, cân nhắc `ScheduledExecutorService` và `ScheduledThreadPoolExecutor`; đối với queue có ngữ nghĩa độ trễ, tìm hiểu `DelayQueue`. Việc kết hợp **đến hạn** và **mức độ quan trọng** là bài toán scheduling riêng và có thể cần hai tầng điều phối.

## 11. Quản lý vòng đời job: từ nhận đến hoàn thành

Hàng đợi ưu tiên chỉ lưu các phần tử còn chờ. Một hệ thống thực tế cần trạng thái và cơ chế chuyển trạng thái rõ ràng.

Ví dụ:

```text
SUBMITTED -> QUEUED -> RUNNING -> SUCCEEDED
                    \-> CANCELLED
                         RUNNING -> FAILED
                                 -> RETRY_QUEUED
```

Sơ đồ này chỉ mô tả vài trạng thái thường gặp; quy tắc chuyển trạng thái thực tế cần được định nghĩa theo hệ thống.

| Trạng thái | Ý nghĩa | Ai chịu trách nhiệm |
| --- | --- | --- |
| `QUEUED` | Job còn trong queue | Dispatcher |
| `RUNNING` | Worker đã lấy job và đang xử lý | Worker/runtime |
| `SUCCEEDED` | Công việc hoàn thành theo hợp đồng | Logic nghiệp vụ/tracking |
| `FAILED` | Thực thi bị lỗi | Error handler |
| `RETRY_QUEUED` | Lỗi có thể thử lại; có chính sách delay/backoff | Retry scheduler |
| `CANCELLED` | Không tiếp tục xử lý theo quy tắc hủy | Cancellation manager |

### 11.1. Cần phân biệt lỗi tạm thời và lỗi vĩnh viễn

Không phải lỗi nào cũng nên đưa lại ngay vào queue ưu tiên cao. Nếu một job gọi API bên ngoài đang hỏng và cứ thất bại rồi được đưa lại lập tức với mức `CRITICAL`, nó có thể chiếm worker và làm nghẽn cả queue.

Nên xác định:

- **Có thể retry?** Network timeout có thể khác với dữ liệu sai schema.
- **Giới hạn số lần thử:** tránh lặp vô hạn.
- **Backoff:** có khoảng chờ phù hợp giữa các lần thử.
- **Idempotency:** cùng job được chạy lại có làm tạo giao dịch/ghi dữ liệu trùng không?
- **Dead-letter hoặc trạng thái lỗi cuối:** lưu nguyên nhân khi không thể phục hồi.

Nếu retry cần delay, dùng thêm scheduler theo thời điểm; không chỉ `offer()` job trở lại `PriorityQueue` ngay lập tức.

### 11.2. Kết quả và trạng thái phải được theo dõi riêng

Việc `poll()` làm queue nhỏ đi **không có nghĩa công việc thành công**. Job có thể đang chạy, thất bại hoặc bị hủy sau khi đã bị lấy khỏi hàng.

Không nên dùng `queue.size() == 0` để kết luận “mọi công việc đã hoàn tất” khi còn worker đang xử lý. Cần theo dõi `queued`, `running`, `succeeded`, `failed` và các trạng thái quan trọng khác.

Đối với tác vụ cần độ bền sau restart, `PriorityQueue` trong bộ nhớ không đủ. Xem xét cơ chế lưu job bền vững ở database hoặc hệ thống messaging/queue có hợp đồng phù hợp, cùng quy trình khôi phục, claim job và idempotency.

## 12. Ví dụ xử lý theo ưu tiên trong một hệ thống thực tế

Giả sử một dịch vụ tiếp nhận công việc kiểm tra trạng thái đơn hàng:

| Job | Công việc | Ưu tiên | Quy tắc |
| --- | --- | --- | --- |
| `job-101` | Kiểm tra sự cố thanh toán diện rộng | `CRITICAL` | Ưu tiên trước các tác vụ chờ khác |
| `job-102` | Đồng bộ một đơn hàng quan trọng | `HIGH` | Sau CRITICAL, trước NORMAL |
| `job-103` | Tổng hợp báo cáo theo ngày | `LOW` | Chạy khi có năng lực |
| `job-104` | Kiểm tra đồng bộ đơn hàng khác | `HIGH` | Sau job HIGH vào trước |
| `job-105` | Cập nhật chỉ mục tìm kiếm | `NORMAL` | Sau HIGH, trước LOW |

Nếu tất cả đã vào queue trước khi bắt đầu worker và sequence được cấp theo thứ tự bảng, thứ tự `poll()` sẽ là:

```text
job-101 (CRITICAL)
job-102 (HIGH)
job-104 (HIGH)
job-105 (NORMAL)
job-103 (LOW)
```

Nếu `job-103` đã được lấy và bắt đầu chạy **trước** khi `job-101` được gửi, hàng đợi không thể tự quay ngược thời gian để chạy `job-101` trước. Đó là khác biệt giữa **thứ tự dispatch của backlog** và **thứ tự hoàn thành trên dòng thời gian thực**.

### 12.1. Các thành phần đề xuất cho triển khai production

Một kiến trúc đơn giản có thể tách thành:

```text
Producer / API
      |
      v
Validation + Authentication + Admission Control
      |
      v
Bounded Pending Jobs (priority + sequence)
      |
      v
Dispatcher / Worker Pool
      |
      +--> Success tracking
      |
      +--> Failure / Retry / Dead-letter
      |
      +--> Metrics / Logs / Tracing
```

Nếu dùng queue in-memory, hệ thống phải chấp nhận mất những job chưa được lưu bền vững khi tiến trình dừng. Nếu không chấp nhận mất, lưu job trước hoặc dùng một dịch vụ queue bền vững có hợp đồng xử lý phù hợp.

Các chỉ số có ích:

- Số job chờ theo từng mức ưu tiên.
- Thời gian chờ (`enqueue → start`) theo mức.
- Thời gian xử lý (`start → finish`).
- Tỷ lệ thành công, thất bại, retry và job quá hạn.
- Mức sử dụng worker và tỷ lệ từ chối/đợi do backpressure.
- Tuổi chờ của job thấp nhất ưu tiên để phát hiện starvation.

Ưu tiên không chỉ là sắp xếp đúng comparator; đó còn là vấn đề kiểm soát **độ trễ, mức tải và tính công bằng** của toàn hệ thống.

## 13. Lựa chọn cấu trúc dữ liệu theo yêu cầu

| Bài toán | Cấu trúc/API có thể phù hợp | Cảnh báo |
| --- | --- | --- |
| Xử lý FIFO trong một luồng | `ArrayDeque` qua `Queue` | Không có ưu tiên |
| Chọn phần tử nhỏ nhất theo comparator | `PriorityQueue` | Không thread-safe; không tự xử lý công việc |
| Nhiều producer/consumer, cần ưu tiên và chờ khi rỗng | `PriorityBlockingQueue` | Không có giới hạn dung lượng cứng; cần backpressure |
| Chạy sau một khoảng thời gian | `ScheduledExecutorService` | Mục tiêu là thời gian, không phải tự động ưu tiên nghiệp vụ |
| Đợi đến khi một phần tử đến hạn | `DelayQueue` | Dùng `Delayed` và hợp đồng delay |
| Bộ xử lý có đúng số worker, nhận tác vụ thông thường | `ExecutorService` / `ThreadPoolExecutor` | Không mặc nhiên bảo đảm ưu tiên theo field của job |
| Công việc cần tồn tại sau restart và retry bền vững | Lưu trữ/job service/messaging có persistence | `PriorityQueue` in-memory không đủ |
| Ưu tiên có aging, quota và fairness phức tạp | Scheduler chuyên biệt hoặc nhiều queue | Tránh comparator thay đổi khi heap đã chứa phần tử |

Khi lựa chọn, trước tiên hỏi: **Bạn cần thứ tự lấy việc, thực thi đa luồng, đến hạn theo thời gian hay xử lý job bền vững?** Không cấu trúc nào ở trên tự động giải quyết tất cả các vấn đề.

## 14. Các lỗi thường gặp khi triển khai

| Ngộ nhận | Điều đúng cần nhớ |
| --- | --- |
| “Ưu tiên cao” nghĩa là số rank phải cao | `PriorityQueue` lấy phần tử **nhỏ nhất theo comparator**; định nghĩa rank rõ ràng |
| `PriorityQueue` xử lý theo FIFO với mọi phần tử | Chỉ theo comparator; cùng mức không có FIFO nếu không thêm tie-breaker |
| Duyệt `PriorityQueue` bằng `for-each` sẽ thấy thứ tự ưu tiên | Iterator/toArray không được cam kết sắp xếp |
| Chèn `null` được vì `poll()` có thể trả `null` | `PriorityQueue` không nhận `null` |
| `peek()` đã nhận job để chạy | `peek()` chỉ xem; `poll()` mới xóa |
| Comparator tự cập nhật heap khi thay đổi priority trong job | Cần xóa/chèn lại hoặc rebuild theo chính sách |
| `PriorityQueue` dùng được ngay giữa nhiều thread | Không thread-safe; cân nhắc `PriorityBlockingQueue` hoặc đồng bộ |
| `PriorityBlockingQueue(100, comparator)` giới hạn tối đa 100 job | `100` chỉ là initial capacity, queue vẫn có thể tăng |
| `take()` giúp job mới ưu tiên cao ngắt job đang chạy | `take()` chỉ lấy việc đang chờ; không preempt |
| Comparator có thể so sánh bằng `a.rank - b.rank` bất kể miền giá trị | Có thể tràn số; dùng `comparingInt` hoặc `Integer.compare` |
| `queue.size() == 0` nghĩa là mọi việc xong | Không tính các job đang chạy |
| Hàng đợi ưu tiên tự tránh starvation | Job mức thấp có thể chờ rất lâu khi job mức cao đến liên tục |
| `PriorityQueue` tự retry, lưu bền vững và tạo thread | Chỉ là cấu trúc dữ liệu |
| `PriorityBlockingQueue` gắn vào `ThreadPoolExecutor` là đủ để mọi `submit` có priority | Cần xử lý wrapper/comparator, lifecycle và hành vi executor |
| `AtomicLong` cấp sequence tạo FIFO chính xác theo thời gian chèn trong mọi trường hợp | Nó tạo thứ tự cấp số; concurrent enqueue có thể khác thứ tự ấy |

## 15. Bài tập và đáp án

### Bài 1: Dự đoán thứ tự lấy việc

Cho chính sách `CRITICAL = 0`, `HIGH = 1`, `NORMAL = 2`, `LOW = 3`; cùng mức so sánh `sequence` tăng dần.

| ID | Priority | Sequence |
| --- | --- | ---: |
| A | NORMAL | 0 |
| B | HIGH | 1 |
| C | LOW | 2 |
| D | HIGH | 3 |
| E | CRITICAL | 4 |

Nếu mọi job đều có mặt trước khi bắt đầu `poll()`, hãy viết thứ tự xử lý.

**Đáp án:** `E → B → D → A → C`. `E` đứng đầu vì cấp khẩn cấp, `B` đứng trước `D` vì cùng HIGH nhưng sequence thấp hơn. Không có yêu cầu bắt buộc gọi `sort` trên toàn queue để đạt thứ tự này; comparator của heap điều khiển từng lần `poll()`.

### Bài 2: Cùng priority mà không có sequence

Nếu comparator chỉ so sánh `priority.rank()`, liệu `B` luôn được lấy trước `D` không?

**Đáp án:** Không. `PriorityQueue` không bảo đảm thứ tự ổn định giữa các phần tử comparator xem là ngang nhau. Thêm sequence hoặc khóa phụ hợp lệ nếu cần FIFO giữa các job cùng mức.

### Bài 3: Tác vụ mức thấp đã chạy

Một worker đang xử lý `LOW-1` khi `CRITICAL-1` được chèn. `PriorityQueue` có dừng `LOW-1` không?

**Đáp án:** Không. Nó chỉ lựa chọn job tiếp theo lúc worker quay lại lấy việc. Muốn cơ chế dừng/hủy/phân chia tài nguyên cần thiết kế riêng.

### Bài 4: Thay đổi ưu tiên tại chỗ

Một job đã được `offer` vào `PriorityQueue` có `rank = 3`. Chương trình sửa trực tiếp field `rank` thành `0`. Vì sao không nên tin `peek()` phản ánh đúng ưu tiên mới?

**Đáp án:** Cấu trúc heap không được xây lại khi object bên trong thay đổi. Nên giữ các trường comparator bất biến, xóa entry cũ rồi chèn một entry mới hoặc dùng cơ chế rebuild.

### Bài 5: Hai producer và worker

Một hệ thống có hai producer và hai worker cùng cập nhật `PriorityQueue`. Hãy chỉ ra hai vấn đề tối thiểu.

**Đáp án:** (1) `PriorityQueue` không thread-safe nên cần cấu trúc concurrent hoặc đồng bộ. (2) Việc cấp sequence phải an toàn và có chính sách thứ tự rõ. Ngoài ra, nhiều worker có thể hoàn thành các job khác thứ tự dispatch dù queue vẫn chọn phần tử theo comparator.

### Bài 6: Đầy hàng đợi và retry

Hệ thống dùng `PriorityBlockingQueue` với initial capacity 32, producer tăng rất nhanh. Một job `HIGH` luôn thất bại và được đưa lại ngay vào queue. Nêu ba nguy cơ và một hướng giải quyết mỗi nguy cơ.

**Đáp án:** (1) Queue vẫn unbounded, có thể tăng đến cạn bộ nhớ → thêm admission control/backpressure. (2) Job thất bại được retry liên tục gây nghẽn → giới hạn lần thử và dùng backoff/điều phối theo thời gian. (3) Job mức LOW bị starvation → thêm quota, aging có kiểm soát hoặc worker dành riêng cho nhóm. Hệ thống cũng cần idempotency và trạng thái xử lý bền vững nếu có yêu cầu không mất việc.

### Bài 7: Iterator và thứ tự

Để xuất danh sách backlog có thứ tự ưu tiên, có nên dùng trực tiếp `for (Job job : queue)` không?

**Đáp án:** Không. Dùng bản sao của queue rồi `poll()`, hoặc tạo snapshot và `sort` bằng comparator. Khi có nhiều luồng, việc tạo snapshot cũng phải có hợp đồng nhất quán; iterator không tự trở thành bản chụp được sắp xếp.

## 16. Checklist và tài liệu tham khảo

### Checklist trước khi triển khai

1. Định nghĩa ưu tiên: rank thấp nghĩa là quan trọng hơn hay ngược lại?
2. Có quy tắc FIFO với các job cùng mức không? Sequence được cấp và lưu nhất quán chưa?
3. Các field tham gia comparator có **bất biến** khi job đang nằm trong heap không?
4. Có dùng `poll()` đúng chỗ và không nhầm với `peek()` không?
5. Có hiểu `iterator()` không bảo đảm thứ tự ưu tiên không?
6. Queue có bị nhiều thread truy cập không? Nếu có, dùng cấu trúc thread-safe và quản lý shutdown thế nào?
7. Có giới hạn job đang chờ/đang chạy, cùng chiến lược khi hết dung lượng không?
8. Có tránh starvation hoặc phân định một SLA chờ tối đa cho job mức thấp không?
9. Có tách ưu tiên khỏi **đến hạn theo thời gian** không?
10. Có theo dõi retry, idempotency, cancellation, job đang chạy và lỗi cuối không?
11. Có cần lưu job qua restart và đảm bảo xử lý lại không?
12. Có test thứ tự poll với tất cả job đã chờ, cũng như trường hợp job ưu tiên cao đến **sau** khi worker bắt đầu xử lý không?

### Nguồn tham khảo chuẩn

- [Java SE 25 — `java.util.Queue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html): hợp đồng `add/offer`, `remove/poll`, `element/peek`.
- [Java SE 25 — `java.util.PriorityQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html): heap theo thứ tự natural/comparator, không chấp nhận `null`, độ phức tạp, không bảo đảm thứ tự iterator và không thread-safe.
- [Java SE 25 — `java.util.Comparator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html): `comparingInt`, `thenComparingLong` và hợp đồng so sánh.
- [Java SE 25 — `java.util.concurrent.PriorityBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): hàng đợi ưu tiên cho truy cập đồng thời, `take`, tính unbounded và quy tắc ordering.
- [Java SE 25 — `java.util.concurrent.Semaphore`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): permit để hỗ trợ admission control.
- [Java SE 25 — `java.util.concurrent.ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) và [`ScheduledThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html): các ranh giới giữa work queue, worker pool và scheduling theo thời gian.

**Ghi nhớ:** `PriorityQueue` là công cụ hiệu quả để **lấy công việc tiếp theo theo mức ưu tiên**, không phải một hệ thống thực thi job hoàn chỉnh. Hãy đặt thứ tự comparator rõ ràng, dùng sequence nếu cần FIFO giữa những job đồng hạng, không dựa vào iterator để xuất thứ tự, và bổ sung xử lý đồng thời, backpressure, retry, fairness cùng persistence theo yêu cầu vận hành thực tế.
