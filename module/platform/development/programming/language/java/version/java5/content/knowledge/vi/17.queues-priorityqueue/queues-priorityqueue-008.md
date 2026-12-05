# Phần tử có cùng độ ưu tiên và tính ổn định

## 1. Vấn đề thực tế: hai công việc có mức ưu tiên bằng nhau thì ai đi trước?

Giả sử một dịch vụ có hàng chờ xử lý công việc. Mỗi công việc có một mức `priority`; công việc khẩn cấp phải được lấy trước công việc thông thường. Tuy nhiên, khi hai công việc cùng mức ưu tiên, sản phẩm còn có yêu cầu **công việc đến trước phải được xử lý trước**.

Người lập trình có thể chọn `java.util.PriorityQueue` vì đây là cấu trúc dữ liệu phù hợp để lấy phần tử có độ ưu tiên cao nhất theo một thứ tự so sánh. Nhưng có một điểm quan trọng: **`PriorityQueue` không cam kết giữ thứ tự thêm vào đối với các phần tử có độ ưu tiên bằng nhau**. Nếu cần FIFO giữa các phần tử đồng hạng, phải đưa quy tắc đó vào chính cách so sánh.

Bài thuộc chương **Queue và PriorityQueue** của module `JAVA_VERSION_JAVA5`. `PriorityQueue`, `Comparator`, Collections và các nguyên tắc về thứ tự vẫn là nền tảng thiết thực trong Java hiện đại, đặc biệt khi xử lý tác vụ, mô phỏng sự kiện, chọn kết quả xếp hạng và thiết kế bộ lập lịch.

Sau bài học, bạn sẽ có thể:

- Phân biệt thứ tự FIFO của queue thông thường với thứ tự ưu tiên của `PriorityQueue`.
- Giải thích thế nào là **tính ổn định** khi nhiều phần tử được comparator xếp ngang nhau.
- Viết comparator dùng **priority + sequence number** để đạt FIFO trong cùng mức ưu tiên.
- Kiểm tra các bẫy về `compare() == 0`, tràn số, đảo thứ tự, đối tượng thay đổi và thứ tự iterator.
- Phân biệt thứ tự **lấy ra khỏi queue** với thứ tự **thực thi/hoàn thành** trong hệ thống nhiều luồng.

## 2. `Queue` không đồng nghĩa mọi triển khai đều FIFO

`Queue<E>` là interface mô tả các thao tác thêm, xem phần tử đầu và lấy phần tử đầu. Thứ tự phần tử phụ thuộc **hợp đồng của triển khai**.

| Triển khai | Thứ tự lấy phần tử | Tình huống phù hợp |
| --- | --- | --- |
| `ArrayDeque` dùng như queue | FIFO: thêm cuối, lấy đầu | Hàng chờ thông thường trong một luồng hoặc có đồng bộ hóa bên ngoài |
| `LinkedBlockingQueue` | FIFO theo thứ tự queue nhận phần tử, hỗ trợ chờ có điều kiện | Producer/consumer nhiều luồng |
| `PriorityQueue` | Theo **thứ tự do comparator hoặc natural ordering quyết định** | Lấy công việc “tốt nhất” theo tiêu chí |
| `PriorityBlockingQueue` | Theo ưu tiên, có thao tác blocking, hỗ trợ nhiều luồng | Consumer nhiều luồng cần ưu tiên, nhưng không mặc nhiên ổn định khi đồng hạng |

Với `PriorityQueue`, **đầu hàng chờ (*head*) là phần tử nhỏ nhất theo thứ tự sắp xếp được áp dụng**. Vì vậy:

- Nếu số **nhỏ hơn** biểu thị ưu tiên **cao hơn** (ví dụ `0` khẩn cấp hơn `10`), có thể so sánh số theo chiều tăng dần.
- Nếu số **lớn hơn** biểu thị ưu tiên **cao hơn**, hãy đảo **riêng tiêu chí priority** để phần tử có số lớn được lấy trước.

Không được tự suy luận rằng một đối tượng `Task(priority=10)` tự động được ưu tiên hơn `Task(priority=1)`: phải đọc hợp đồng comparator để biết ý nghĩa.

## 3. Comparator quyết định thứ tự, nhưng có thể tạo các phần tử đồng hạng

Ví dụ đơn giản dùng `Integer` làm độ ưu tiên:

~~~java
import java.util.PriorityQueue;
import java.util.Queue;

public final class BasicPriorityQueueDemo {
    public static void main(String[] args) {
        Queue<Integer> queue = new PriorityQueue<>();
        queue.offer(5);
        queue.offer(1);
        queue.offer(3);

        while (!queue.isEmpty()) {
            System.out.println(queue.poll());
        }
        // 1
        // 3
        // 5
    }
}
~~~

`PriorityQueue` trong ví dụ sử dụng **natural ordering** của `Integer`, nên `poll()` trả phần tử nhỏ nhất còn lại. Với đối tượng không có natural ordering thích hợp, cần cung cấp `Comparator` tương thích.

Giờ xét công việc có **hai thông tin khác nhau**: mã công việc và độ ưu tiên.

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;

public final class SamePriorityDemo {
    private record Job(String id, int priority) {}

    public static void main(String[] args) {
        PriorityQueue<Job> queue = new PriorityQueue<>(
                Comparator.comparingInt(Job::priority));

        queue.offer(new Job("A", 5));
        queue.offer(new Job("B", 5));
        queue.offer(new Job("C", 5));
    }
}
~~~

Ví dụ trên có thể đặt trong file `SamePriorityDemo.java`; cú pháp `record` và `comparingInt` được dùng trong Java hiện đại. Comparator chỉ xem `priority`, nên cả ba cặp công việc đều có kết quả so sánh bằng `0`.

**Kết luận quan trọng:** `PriorityQueue` không cam kết `poll()` phải trả theo thứ tự `A, B, C`. Một lần chạy nào đó có thể tình cờ trùng thứ tự thêm vào, nhưng kết quả ấy **không phải hợp đồng** để dựa vào.

## 4. Tính ổn định nghĩa là gì?

Trong bài toán này, **ổn định (*stable ordering*)** nghĩa là: nếu hai phần tử có cùng mức ưu tiên, phần tử được **đưa vào hàng chờ trước** sẽ được **lấy ra trước** (giả sử chưa bị xóa, thay thế hoặc chịu quy tắc khác).

| Điều kiện | Yêu cầu của hệ thống ổn định |
| --- | --- |
| `A.priority < B.priority`, số nhỏ ưu tiên cao | Lấy `A` trước `B` bất kể ai được đưa vào trước |
| `A.priority == B.priority`, thêm `A` rồi `B` | Lấy `A` trước `B` |
| `A.priority == B.priority`, thêm `B` rồi `A` | Lấy `B` trước `A` |
| Nhiều phần tử có cùng priority và sequence trùng nhau | Không đủ dữ kiện xác định FIFO; cần sequence duy nhất trong queue |

Cần phân biệt **thứ tự ưu tiên** với **tính ổn định**:

- Ưu tiên xác định mức nào được lấy trước.
- Ổn định xác định cách phá hòa khi hai công việc có mức bằng nhau.

Nói `PriorityQueue` “không ổn định” **không có nghĩa** nó xử lý priority sai. Nó vẫn bảo đảm đầu queue là phần tử nhỏ nhất theo comparator; chỉ là khi có nhiều phần tử nhỏ nhất tương đương, **một trong số đó** có thể được chọn làm head.

Cũng không nên đồng nhất tính ổn định ở đây với `Collections.sort`. Một thuật toán sắp xếp ổn định có thể giữ thứ tự nguồn khi comparator trả `0`, còn `PriorityQueue` có hợp đồng riêng và không cam kết điều này.

## 5. Vì sao `compare(a, b) == 0` không có nghĩa “cùng một đối tượng”?

`Comparator.compare(a, b)` trả về:

- Số âm nếu `a` đứng trước `b` theo thứ tự comparator.
- `0` nếu `a` và `b` **tương đương theo tiêu chí so sánh**.
- Số dương nếu `a` đứng sau `b`.

Nếu comparator chỉ đọc priority, `Job("A", 5)` và `Job("B", 5)` sẽ tương đương theo comparator **dù mã ID và đối tượng khác nhau**.

~~~java
Comparator<Job> byPriority =
        Comparator.comparingInt(Job::priority);

Job a = new Job("A", 5);
Job b = new Job("B", 5);

System.out.println(byPriority.compare(a, b)); // 0
System.out.println(a.equals(b));               // false
~~~

`PriorityQueue` **cho phép các phần tử trùng lặp** và cho phép nhiều phần tử được comparator so sánh bằng `0`. Nó không phải `TreeSet`: việc comparator trả `0` không khiến queue tự loại bỏ công việc “trùng ưu tiên”.

Ngược lại, các thao tác như `contains(Object)` và `remove(Object)` được định nghĩa theo quan hệ `equals` của phần tử, không có nghĩa tìm/bỏ tất cả phần tử mang cùng priority. Phân biệt “bằng nhau theo comparator”, “bằng nhau theo `equals`” và “cùng tham chiếu” giúp tránh lỗi khi quản lý các công việc riêng biệt.

## 6. Giải pháp chuẩn: tiêu chí phụ là số thứ tự thêm vào

Để FIFO giữa các phần tử cùng priority, bổ sung một số `sequence` duy nhất, tăng dần khi thêm phần tử:

~~~text
Khóa xếp thứ tự của một công việc
       |
       +-- priority: nhỏ hơn đứng trước
       |
       +-- sequence: nếu priority bằng nhau,
                     nhỏ hơn (đến trước) đứng trước
~~~

Comparator là **thứ tự từ điển (lexicographic order)** trên cặp `(priority, sequence)`:

1. So sánh `priority`.
2. Chỉ khi priority bằng nhau mới so sánh `sequence`.
3. Nếu sequence là duy nhất trong các phần tử của queue, hai công việc khác nhau không còn bị so sánh hòa bởi hai tiêu chí này.

Cần gán sequence vào **thời điểm tiếp nhận/enqueue được xác định trong hợp đồng**, không lấy timestamp thiếu độ phân giải hoặc chỉ lấy ID ngẫu nhiên rồi mặc nhiên gọi đó là FIFO.

### Ví dụ chạy được: hàng chờ ổn định

Ví dụ tự chứa trong file `StablePriorityQueueDemo.java`. Nó sử dụng `PriorityQueue` của Java, `Comparator.comparingInt` và `thenComparingLong`, những API hiện vẫn được dùng trong Java hiện đại.

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;
import java.util.Objects;

public final class StablePriorityQueueDemo {
    private static final class Task {
        private final String id;
        private final int priority;
        private final long sequence;

        private Task(String id, int priority, long sequence) {
            this.id = Objects.requireNonNull(id, "id");
            this.priority = priority;
            this.sequence = sequence;
        }

        String id() {
            return id;
        }

        int priority() {
            return priority;
        }

        long sequence() {
            return sequence;
        }
    }

    private static final class StableTaskQueue {
        private final Queue<Task> tasks = new PriorityQueue<>(
                Comparator.comparingInt(Task::priority)
                          .thenComparingLong(Task::sequence));

        private long nextSequence;

        void offer(String id, int priority) {
            if (nextSequence == Long.MAX_VALUE) {
                throw new IllegalStateException("Sequence exhausted");
            }
            tasks.offer(new Task(id, priority, nextSequence++));
        }

        Task poll() {
            return tasks.poll(); // null nếu queue rỗng
        }

        boolean isEmpty() {
            return tasks.isEmpty();
        }
    }

    public static void main(String[] args) {
        StableTaskQueue queue = new StableTaskQueue();

        queue.offer("A", 5);      // sequence 0
        queue.offer("B", 5);      // sequence 1
        queue.offer("URGENT", 1); // sequence 2
        queue.offer("C", 5);      // sequence 3

        while (!queue.isEmpty()) {
            Task task = queue.poll();
            System.out.println(task.id() + " / " + task.priority());
        }
    }
}
~~~

Kết quả có thứ tự được xác định:

~~~text
URGENT / 1
A / 5
B / 5
C / 5
~~~

`URGENT` được lấy trước vì có mức priority `1`, nhỏ hơn `5`. Các công việc `A`, `B`, `C` có cùng priority `5` nên được phân xử theo sequence `0, 1, 3` — đúng thứ tự được thêm.

Những lựa chọn thiết kế quan trọng:

- `Task` là đối tượng **bất biến** về priority và sequence trong suốt thời gian nằm trong queue. Điều này giữ comparator ổn định.
- `nextSequence` được sở hữu bởi một queue; không cần dùng thời gian đồng hồ, vì hai công việc có thể nhận cùng timestamp.
- Có kiểm tra tràn `long` trước khi gán sequence. Ứng dụng thực tế có thể thiết kế lại vòng đời queue hoặc dùng ID thứ tự khác nếu phải tồn tại qua thời gian cực dài.
- `StableTaskQueue` này **chỉ dành cho truy cập một luồng hoặc được đồng bộ hóa bên ngoài**. `PriorityQueue` không thread-safe, và việc gán sequence phải gắn với trật tự nhận công việc nếu cần bảo đảm FIFO khi nhiều producer cùng thêm.

Giải pháp dùng comparator, không đòi sửa thuật toán heap bên trong `PriorityQueue`.

## 7. Số priority lớn hơn nghĩa là ưu tiên cao hơn: đảo đúng tiêu chí

Ở một số hệ thống, priority `100` có nghĩa khẩn cấp hơn `10`. Khi đó cần **đảo chiều so sánh priority**, nhưng với cùng priority vẫn muốn **sequence tăng dần**.

Đúng:

~~~java
Comparator<Task> byHighPriorityFirst =
        Comparator.comparingInt(Task::priority)
                  .reversed()
                  .thenComparingLong(Task::sequence);
~~~

Cách này so priority giảm dần, rồi sequence tăng dần.

Cần đặc biệt tránh viết:

~~~java
Comparator<Task> wrongForFifoTies =
        Comparator.comparingInt(Task::priority)
                  .thenComparingLong(Task::sequence)
                  .reversed();
~~~

Ở đây `reversed()` được áp dụng cho **toàn bộ comparator**, nghĩa là priority giảm dần **và sequence cũng giảm dần**. Kết quả các phần tử đồng hạng đến sau được lấy trước — trái yêu cầu FIFO.

Nếu cần dùng comparator này bên ngoài ví dụ `StablePriorityQueueDemo`, hãy bảo đảm `Task` là kiểu được truy cập ở đúng phạm vi, rồi tạo `new PriorityQueue<>(byHighPriorityFirst)`. Hai đoạn trên là ví dụ về **cách ghép comparator** chứ không phải hai phương thức cùng tồn tại trong cùng lớp một cách bắt buộc.

## 8. Đừng so sánh bằng phép trừ: nguy cơ tràn số và sai hợp đồng comparator

Một lỗi phổ biến:

~~~java
Comparator<Task> unsafe = (a, b) -> a.priority() - b.priority();
~~~

Nếu `a.priority() == Integer.MIN_VALUE` và `b.priority() == Integer.MAX_VALUE`, phép trừ có thể tràn `int`, tạo dấu sai. Comparator có thể vi phạm tính nhất quán cần thiết cho cấu trúc dữ liệu ưu tiên.

Với sequence kiểu `long`, cách ép kết quả hiệu sang `int` càng nguy hiểm:

~~~java
Comparator<Task> alsoUnsafe =
        (a, b) -> (int) (a.sequence() - b.sequence());
~~~

Thay vào đó:

~~~java
Comparator<Task> safe = (a, b) -> {
    int byPriority = Integer.compare(a.priority(), b.priority());
    return byPriority != 0
            ? byPriority
            : Long.compare(a.sequence(), b.sequence());
};
~~~

Hoặc dùng cách tạo comparator có kiểu rõ ràng:

~~~java
Comparator<Task> safeDeclarative =
        Comparator.comparingInt(Task::priority)
                  .thenComparingLong(Task::sequence);
~~~

Bên cạnh tránh tràn số, comparator phải tuân thủ quan hệ thứ tự nhất quán: phản xứng dấu khi đảo đối số, có tính bắc cầu và không thay đổi bất thường giữa các lần so sánh với cùng dữ liệu. Không nên dùng random, thời gian hiện tại, hoặc trạng thái ngoài dễ thay đổi **bên trong `compare`** để phá hòa.

**Sequence được gán một lần lúc nhận công việc** khác với việc gọi `System.nanoTime()` mỗi lần comparator chạy. Cách thứ hai làm thứ tự thay đổi theo thời điểm so sánh và có thể phá tính đúng đắn của heap.

## 9. Heap không phải một danh sách đã được sắp xếp

`PriorityQueue` thường được triển khai bằng **heap**. Tính chất cốt lõi của heap là dễ lấy được phần tử tốt nhất ở đầu, không phải toàn bộ phần tử bên trong đều ở thứ tự tăng dần.

| Thao tác | Đặc tính quan trọng |
| --- | --- |
| `offer(e)` | Thêm phần tử theo trật tự ưu tiên, thông thường `O(log n)` |
| `peek()` | Xem head mà không xóa, `O(1)`; trả `null` khi rỗng |
| `poll()` | Lấy và xóa head, thông thường `O(log n)`; trả `null` khi rỗng |
| `element()` | Xem head nhưng ném `NoSuchElementException` nếu rỗng |
| `remove()` | Lấy và xóa head nhưng ném `NoSuchElementException` nếu rỗng |
| `iterator()` hoặc `toArray()` | **Không bảo đảm thứ tự ưu tiên hay FIFO** |
| `remove(Object)` / `contains(Object)` | Tìm theo phần tử, thường `O(n)` |

Nếu muốn xuất danh sách công việc theo đúng thứ tự sẽ được xử lý, hãy tạo một queue **bản sao** và gọi `poll()` trên bản sao, hoặc sắp xếp một bản sao danh sách bằng comparator phù hợp. Đừng nghĩ vòng lặp `for (Task task : queue)` tương đương với việc lần lượt lấy head.

~~~java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(3);
queue.offer(1);
queue.offer(2);

// Không cam kết 1, 2, 3:
for (int number : queue) {
    System.out.println(number);
}

// Cam kết thứ tự ưu tiên vì dùng poll():
while (!queue.isEmpty()) {
    System.out.println(queue.poll()); // 1, 2, 3
}
~~~

Ngay cả `stream().sorted(comparator)` cũng không phải một biện pháp khôi phục FIFO đã mất nếu comparator chỉ xét priority: phần tử nguồn của `PriorityQueue` không có encounter order được bảo đảm, và comparator vẫn trả `0` giữa các phần tử đồng hạng. Nếu cần thứ tự chặt chẽ, **tiêu chí phá hòa phải là một phần của dữ liệu và comparator**.

## 10. Không thay đổi khóa sắp xếp khi đối tượng đang nằm trong queue

Một heap không tự biết rằng người dùng đã sửa trường mà comparator dùng. Ví dụ:

~~~java
class MutableTask {
    int priority;

    MutableTask(int priority) {
        this.priority = priority;
    }
}

PriorityQueue<MutableTask> queue = new PriorityQueue<>(
        Comparator.comparingInt(task -> task.priority));

MutableTask task = new MutableTask(10);
queue.offer(task);
task.priority = 0; // Queue không tự reheapify vì sự thay đổi này.
~~~

Đoạn trên chỉ minh họa vấn đề; khi có nhiều phần tử trong heap, thay đổi priority tại chỗ có thể khiến `peek()` hoặc `poll()` không phản ánh ngay thứ tự mong muốn. Kết quả tình cờ đúng trong một tình huống nhỏ **không chứng minh thao tác sửa là an toàn**.

Cách thiết kế đáng tin cậy:

1. Dùng đối tượng bất biến cho các trường mà comparator đọc.
2. Muốn cập nhật độ ưu tiên, **loại bỏ phần tử cũ trước**, sau đó thêm một phần tử mới với priority mới (và quy tắc sequence được xác định rõ).
3. Nếu số lần cập nhật priority rất lớn, cân nhắc một cấu trúc dữ liệu/thuật toán khác được thiết kế cho thao tác cập nhật khóa; không kỳ vọng `PriorityQueue` có phép `decreaseKey` công khai như một priority heap chuyên dụng.

`remove(Object)` trên `PriorityQueue` tìm tuyến tính và sử dụng `equals`, nên với nhu cầu cập nhật thường xuyên cần đánh giá chi phí `O(n)` và cách xác định phần tử cần xóa. Nếu muốn giữ thứ tự enqueue cũ khi cập nhật priority, chính hợp đồng phải quy định có giữ sequence ban đầu hay cấp sequence mới; không thể để chi tiết triển khai quyết định thay người dùng.

## 11. Queue ổn định có đồng nghĩa hệ thống xử lý công bằng không?

**Không.** Thứ tự lấy khỏi queue chỉ là một phần của câu chuyện:

- Với một consumer đơn luồng, nếu mỗi công việc được thực thi tuần tự ngay sau `poll()`, thứ tự bắt đầu xử lý có thể khớp thứ tự lấy.
- Với nhiều consumer, công việc được lấy trước **chưa chắc bắt đầu hoặc hoàn thành trước**. Lập lịch thread, thời gian xử lý và I/O vẫn ảnh hưởng.
- Nếu liên tục có công việc ưu tiên cao hơn được thêm vào, công việc ưu tiên thấp có thể chờ rất lâu (*starvation*) dù giữa các phần tử cùng priority vẫn FIFO.
- Quy tắc phá hòa theo sequence không thay thế cơ chế deadline, aging, quota, timeout hay chính sách fairness nếu sản phẩm cần các yêu cầu đó.

Vì vậy, hãy định nghĩa rõ **loại ổn định** mà hệ thống cam kết:

| Cam kết | Cần kỹ thuật nào? |
| --- | --- |
| Thứ tự lấy công việc khỏi queue khi cùng priority | Comparator có tie-break sequence |
| Thứ tự nhận công việc giữa nhiều producer | Xác định điểm tuần tự hóa enqueue và gán sequence phù hợp |
| Thứ tự bắt đầu thực thi | Điều phối consumer phù hợp, không chỉ heap |
| Thứ tự hoàn thành | Có cơ chế thực thi tuần tự/ghép kết quả theo thứ tự riêng |
| Tránh starvation của priority thấp | Chính sách lập lịch bổ sung như aging hoặc quota |

Tính ổn định được bàn trong bài này chủ yếu là **ổn định khi `poll()` các phần tử đồng hạng**.

## 12. `PriorityBlockingQueue` trong hệ thống đa luồng

Khi nhiều producer hoặc consumer truy cập đồng thời, `PriorityQueue` **không thread-safe**. Một lựa chọn chuẩn trong Java là `PriorityBlockingQueue`:

~~~java
import java.util.Comparator;
import java.util.concurrent.PriorityBlockingQueue;

public final class ConcurrentPriorityDemo {
    private record WorkItem(String id, int priority, long sequence) {}

    public static void main(String[] args) throws InterruptedException {
        PriorityBlockingQueue<WorkItem> queue =
                new PriorityBlockingQueue<>(
                        11,
                        Comparator.comparingInt(WorkItem::priority)
                                  .thenComparingLong(WorkItem::sequence));

        queue.offer(new WorkItem("A", 5, 0));
        System.out.println(queue.take().id()); // A
    }
}
~~~

`PriorityBlockingQueue` bảo đảm truy cập concurrent phù hợp và có phương thức `take()` để đợi khi queue đang rỗng. Nhưng **nó cũng không bảo đảm FIFO giữa các phần tử được comparator xếp ngang nhau**, nếu chưa thêm tiêu chí phụ.

Điều đặc biệt quan trọng trong đa luồng: **gán sequence và `offer` có thể bị đảo thứ tự giữa các thread** nếu không được điều phối.

~~~text
Producer A: được sequence 10 --------- tạm dừng --------> offer(A)
Producer B:             được sequence 11 -> offer(B)
Consumer :                                -> take() B
~~~

Trong ví dụ, `B` có thể được lấy trước vì `A` chưa vào queue khi consumer lấy `B`, dù `A` có sequence nhỏ hơn. Comparator chỉ sắp xếp **các phần tử đang hiện diện trong queue tại thời điểm lấy**, không thể trì hoãn để chờ phần tử có sequence thấp hơn chưa được enqueue.

Nếu hợp đồng yêu cầu FIFO theo **thứ tự thao tác enqueue đã được tuần tự hóa**, cần tạo thứ tự tiếp nhận xác định và phối hợp việc gán sequence với thao tác thêm, ví dụ qua một cổng producer được đồng bộ hóa hoặc luồng tiếp nhận duy nhất. `AtomicLong.getAndIncrement()` tạo sequence duy nhất an toàn giữa các thread nhưng **chỉ riêng nó không bảo đảm thứ tự sequence trùng với thời điểm các lời gọi `offer` thực sự hoàn tất**.

Lưu ý vận hành: `PriorityBlockingQueue` là hàng chờ **không bị giới hạn dung lượng về mặt logic** dù constructor nhận `initialCapacity`; tham số đó chỉ là kích thước khởi tạo, không phải giới hạn tối đa. Cần có backpressure hoặc giới hạn nhận việc riêng nếu tốc độ sản xuất có thể vượt tiêu thụ. Không sử dụng `PriorityBlockingQueue` để thay thế một hàng chờ bounded nếu hợp đồng yêu cầu chặn producer khi đầy.

## 13. Kiểm thử đúng: đừng biến một hành vi tình cờ thành hợp đồng

Nếu test chỉ tạo ba phần tử cùng priority rồi thấy kết quả theo thứ tự thêm vào, không nên kết luận `PriorityQueue` mặc định ổn định. Một test đáng tin cậy cần kiểm tra **giải pháp có tie-break rõ ràng**, thay vì mặc định mong chờ một kết quả không được cam kết.

### Kiểm tra queue có sequence

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;

public final class StablePriorityCheck {
    record Item(String id, int priority, long sequence) {}

    public static void main(String[] args) {
        PriorityQueue<Item> queue = new PriorityQueue<>(
                Comparator.comparingInt(Item::priority)
                          .thenComparingLong(Item::sequence));

        queue.offer(new Item("A", 5, 0));
        queue.offer(new Item("B", 5, 1));
        queue.offer(new Item("Urgent", 1, 2));
        queue.offer(new Item("C", 5, 3));

        assertEquals("Urgent", queue.poll().id());
        assertEquals("A", queue.poll().id());
        assertEquals("B", queue.poll().id());
        assertEquals("C", queue.poll().id());
        if (queue.poll() != null) {
            throw new AssertionError("Expected an empty queue");
        }
    }

    private static void assertEquals(String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    "Expected " + expected + " but got " + actual);
        }
    }
}
~~~

Đây là kiểm thử dùng Java thuần, không yêu cầu thư viện test. Trong dự án có JUnit, có thể chuyển sang `assertEquals` và tập hợp nhiều test case.

Những kiểm thử bổ sung nên có:

1. Nhiều phần tử priority giống nhau nhưng sequence khác nhau, chèn xen kẽ các priority khác.
2. Priority âm hoặc sát giới hạn `Integer.MIN_VALUE`/`Integer.MAX_VALUE` để xác nhận comparator không dùng phép trừ gây tràn.
3. Thứ tự ưu tiên đảo chiều với **sequence vẫn tăng dần**.
4. Queue rỗng: `peek()` và `poll()` trả `null`.
5. Phần tử có sequence không duy nhất do lỗi dữ liệu: kiểm tra chính sách tạo sequence, không dựa vào heap tự phân xử.
6. Truy cập nhiều luồng: kiểm thử quy tắc thứ tự tiếp nhận và nhận việc, phân biệt thứ tự `take()` và thời gian hoàn tất.

Để kiểm tra comparator độc lập, có thể xác nhận với hai công việc đồng hạng `A(seq=1)` và `B(seq=2)` rằng `compare(A,B) < 0` và `compare(B,A) > 0`, đồng thời tính nhất quán khi so sánh lại các phần tử bất biến.

## 14. Bảng sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nghĩ `PriorityQueue` giống FIFO queue | Công việc đồng hạng có thể bị lấy khác thứ tự đến | Dùng `ArrayDeque` nếu chỉ cần FIFO; nếu cần ưu tiên, thêm sequence |
| Comparator chỉ đọc priority nhưng đòi FIFO giữa đồng hạng | Comparator trả `0` với mọi công việc cùng priority | So tiếp sequence có ý nghĩa và duy nhất |
| Dùng timestamp làm sequence mà không kiểm tra trùng | Hai tác vụ có thể có cùng timestamp | Dùng bộ đếm thứ tự tiếp nhận |
| Viết `a.priority - b.priority` | Tràn số, đảo dấu so sánh | Dùng `Integer.compare`/`comparingInt` |
| Dùng `(int)(a.sequence - b.sequence)` | Tràn hoặc cắt mất bit, thứ tự sai | Dùng `Long.compare`/`thenComparingLong` |
| Gọi `reversed()` sau khi ghép cả priority và sequence | Đảo luôn thứ tự enqueue, biến FIFO đồng hạng thành LIFO | Chỉ đảo comparator priority trước khi thêm tie-break |
| Tự sửa priority của phần tử đang nằm trong heap | Heap không tự tái sắp xếp | Bỏ phần tử cũ và thêm phần tử mới có khóa bất biến |
| Duyệt `iterator()` rồi tưởng thứ tự đã ưu tiên | Iterator không phải chuỗi `poll()` | Lấy bằng `poll()` hoặc sắp xếp bản sao theo comparator |
| Dùng `PriorityQueue` nhiều producer/consumer không đồng bộ | Data race và hành vi không an toàn | Dùng `PriorityBlockingQueue` hoặc cơ chế đồng bộ phù hợp |
| Dùng `AtomicLong` rồi mặc định bảo đảm thứ tự hoàn tất enqueue | Sequence có thể được cấp trước nhưng `offer` thực hiện sau | Đồng bộ hóa quy trình tiếp nhận nếu cần cam kết nghiêm ngặt |
| Nghĩ stable priority queue bảo đảm fairness/không starvation | Priority thấp vẫn có thể chờ vô hạn | Thiết kế chính sách lập lịch và backpressure |
| Nghĩ `PriorityBlockingQueue(initialCapacity)` có giới hạn tối đa | Producer có thể tạo backlog lớn | Giới hạn nhận việc ở tầng điều phối |

## 15. Bài tập tình huống và lời giải

Một dịch vụ nhận các tác vụ theo thứ tự sau (số **nhỏ hơn** nghĩa là ưu tiên **cao hơn**):

| Thứ tự nhận | ID | Priority |
| ---: | --- | ---: |
| 1 | `A` | 3 |
| 2 | `B` | 1 |
| 3 | `C` | 3 |
| 4 | `D` | 2 |
| 5 | `E` | 1 |

**Yêu cầu:** Các tác vụ có priority khác nhau phải theo priority; các tác vụ cùng priority phải theo FIFO. Hãy xác định thứ tự `poll()`, đề xuất comparator và trả lời:

1. Vì sao comparator chỉ `comparingInt(Task::priority)` chưa đủ?
2. Thêm `sequence` có ảnh hưởng đến việc ưu tiên `B` so với `A` không?
3. Nếu dùng priority lớn đứng trước, phải đổi comparator như thế nào mà vẫn giữ FIFO trong nhóm?
4. Nếu chạy bằng hai worker thread, thứ tự kết thúc có nhất thiết giống thứ tự `poll()` không?
5. Nếu `E` được tạo sequence trước `D` nhưng `offer(E)` xảy ra sau `D` do cạnh tranh giữa producer, cần làm gì để định nghĩa “thứ tự đến” chính xác?

### Lời giải

Thứ tự `poll()` ổn định là **`B, E, D, A, C`**: priority `1` trước `2` trước `3`; trong priority `1` thì `B` trước `E`, trong priority `3` thì `A` trước `C`.

Comparator cho số nhỏ đứng trước:

~~~java
Comparator<Task> comparator =
        Comparator.comparingInt(Task::priority)
                  .thenComparingLong(Task::sequence);
~~~

Với yêu cầu số lớn đứng trước:

~~~java
Comparator<Task> comparator =
        Comparator.comparingInt(Task::priority)
                  .reversed()
                  .thenComparingLong(Task::sequence);
~~~

Giải thích: comparator chỉ xét priority không bảo đảm thứ tự giữa `A` và `C` hoặc giữa `B` và `E`. Sequence chỉ phá hòa khi priority bằng nhau; không làm `A` (priority `3`) vượt `B` (priority `1`). Hai worker có thể hoàn thành khác thứ tự lấy việc. Với producer đồng thời, phải định nghĩa điểm tiếp nhận được tuần tự hóa và gán sequence phù hợp; chỉ có sequence cấp phát trước `offer` chưa chứng minh được thứ tự enqueue thực tế.

Hai đoạn comparator trên là ví dụ thay thế nhau; `Task` cần cung cấp hai accessor tương ứng như trong `StablePriorityQueueDemo`.

## 16. Checklist áp dụng trong dự án

Trước khi chọn `PriorityQueue` hoặc `PriorityBlockingQueue`:

1. **Xác định ý nghĩa priority:** Số lớn hay nhỏ được ưu tiên; có bao nhiêu mức?
2. **Chốt hợp đồng tie-break:** Nếu cùng mức, có cần FIFO, theo deadline hay theo ID ổn định khác?
3. **Thiết kế comparator tổng quát:** So priority trước, sequence sau; tránh phép trừ có thể tràn và tránh đảo nhầm tie-break.
4. **Định nghĩa thời điểm cấp sequence:** Với một producer hay nhiều producer, cần quy tắc thứ tự nhận rõ ràng.
5. **Giữ khóa sắp xếp bất biến:** Không sửa priority/sequence trong heap rồi kỳ vọng queue tự cập nhật.
6. **Chọn cấu trúc phù hợp:** FIFO thuần thì dùng FIFO queue; ưu tiên đơn luồng thì `PriorityQueue`; ưu tiên nhiều luồng thì `PriorityBlockingQueue` và kiểm soát tải.
7. **Không nhầm các thứ tự:** Thứ tự `poll()`, bắt đầu xử lý và hoàn tất có thể khác nhau.
8. **Kiểm thử hợp đồng được cam kết:** Xác nhận tie-break, biên số nguyên, đường xử lý rỗng và tình huống concurrent.
9. **Cân nhắc fairness:** Tính ổn định trong một nhóm không giải quyết starvation giữa các nhóm.
10. **Đừng dựa vào iterator:** Nếu cần dãy đã xếp theo tiêu chí ưu tiên, dùng `poll()` trên bản sao hoặc sắp xếp bản sao theo cùng comparator.

**Thông điệp cốt lõi:** `PriorityQueue` bảo đảm lấy phần tử tốt nhất theo **thứ tự so sánh**, nhưng **không bảo đảm FIFO giữa các phần tử mà comparator coi ngang nhau**. Khi nghiệp vụ yêu cầu tính ổn định, hãy biến quy tắc đến trước thành tiêu chí so sánh thứ hai bằng một sequence rõ ràng, bất biến và được gán nhất quán. Đây là cách thiết kế còn thiết thực trong Java hiện đại với collections, task scheduling và các hệ thống xử lý bất đồng bộ.
