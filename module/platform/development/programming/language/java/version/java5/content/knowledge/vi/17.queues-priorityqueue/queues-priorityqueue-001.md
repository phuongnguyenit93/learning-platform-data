# Hợp đồng `Queue` và các cách tổ chức thứ tự phần tử trong Java

`Queue<E>` là giao diện của Java Collections dành cho cấu trúc có thao tác **đưa phần tử vào hàng đợi, xem phần tử đầu và lấy phần tử đầu ra**. Điểm quan trọng là hợp đồng `Queue` **không mặc định bắt mọi triển khai tuân theo FIFO** (vào trước, ra trước). Cách xác định phần tử đầu phụ thuộc vào triển khai: có hàng đợi FIFO, hàng đợi ưu tiên và các hàng đợi dùng trong môi trường đồng thời.

Bài thuộc chương **Queue và PriorityQueue** của module `JAVA_VERSION_JAVA5`. Giao diện `Queue` và `PriorityQueue` xuất hiện từ Java 5 và vẫn thiết thực trong Java hiện đại. Nội dung tập trung vào hợp đồng API, các quy tắc thứ tự còn được sử dụng hiện nay, cách chọn triển khai phù hợp và những lỗi dễ gặp trong mã thực tế.

## 1. Tư duy đúng về hàng đợi

Hãy hình dung ba công việc được đưa vào hệ thống lần lượt là A, B, C:

```text
Thứ tự gửi đến:       A -> B -> C

FIFO:                A -> B -> C
Ưu tiên theo độ gấp:  B -> C -> A    (nếu B gấp nhất, rồi đến C)
```

Với FIFO, **phần tử được thêm trước sẽ được lấy ra trước**. Với hàng đợi ưu tiên, **phần tử đứng đầu là phần tử được đánh giá có mức ưu tiên cao nhất theo quy tắc so sánh của hệ thống**, bất kể nó được thêm khi nào. Trong `PriorityQueue` của Java, “đứng đầu” có nghĩa là **phần tử nhỏ nhất theo comparator**; để coi số lớn là ưu tiên cao, phải cấu hình comparator thích hợp.

Phân biệt các khái niệm:

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Head (đầu hàng đợi)** | Phần tử mà lệnh xem hoặc lấy ra tiếp theo sẽ tác động đến |
| **Tail (cuối hàng đợi)** | Vị trí khái niệm nơi phần tử mới được thêm vào trong FIFO |
| **FIFO** | Vào trước, ra trước; thường dùng cho công việc theo thứ tự nhận |
| **Priority order** | Lấy phần tử theo mức ưu tiên do `Comparable` hoặc `Comparator` xác định |
| **Iteration order** | Thứ tự khi dùng `for-each` hoặc `iterator()`, có thể **khác** thứ tự lấy bằng `poll()` |

API `Queue` quan tâm đến phần tử đầu. Cách lưu trữ bên trong, cũng như việc phần tử đầu được xác định ra sao, do lớp triển khai quyết định.

## 2. Hợp đồng sáu thao tác cơ bản của `Queue<E>`

`Queue<E>` mở rộng `Collection<E>` và quy định ba nhóm thao tác. Mỗi nhóm có hai phiên bản: một phiên bản **ném ngoại lệ khi thao tác không thành công theo điều kiện hàng đợi**, phiên bản còn lại **trả giá trị đặc biệt**.

| Nhóm | Ném ngoại lệ khi không thành công | Trả kết quả đặc biệt khi không thành công |
| --- | --- | --- |
| Thêm vào hàng đợi | `add(e)` | `offer(e)` |
| Lấy và loại bỏ phần tử đầu | `remove()` | `poll()` |
| Chỉ xem phần tử đầu | `element()` | `peek()` |

### 2.1. Thêm phần tử: `add` và `offer`

```java
Queue<String> queue = new ArrayDeque<>();

boolean addedA = queue.add("A");   // true nếu thành công
boolean addedB = queue.offer("B"); // true nếu thành công
```

- `add(e)` thêm phần tử và trả về `true` nếu thành công; với hàng đợi có giới hạn sức chứa, nếu hết chỗ, nó thường ném `IllegalStateException`.
- `offer(e)` thử thêm và trả về `false` khi hàng đợi không còn chỗ theo cơ chế thông thường của một triển khai có giới hạn; các lỗi khác như phần tử không hợp lệ vẫn có thể ném ngoại lệ.
- Với `ArrayDeque` và `PriorityQueue`, sức chứa mở rộng khi cần, nên `offer` thường trả `true` khi thêm hợp lệ, trừ các tình huống hết tài nguyên.

**Lưu ý:** `offer` không có nghĩa là “đợi đến lúc có chỗ”. Nếu cần thao tác chờ hoặc có thời hạn, đó là trách nhiệm của `BlockingQueue` với `put` hoặc `offer(e, timeout, unit)`.

### 2.2. Lấy phần tử: `remove` và `poll`

```java
Queue<String> queue = new ArrayDeque<>();

System.out.println(queue.poll()); // null: đang rỗng
queue.offer("A");
System.out.println(queue.remove()); // A

// queue.remove(); // NoSuchElementException: đang rỗng
```

Cả hai đều **xóa phần tử đầu** nếu tồn tại. Khi rỗng:

- `remove()` ném `NoSuchElementException`.
- `poll()` trả `null`.

Đây là phiên bản **không có đối số**. Nó khác với `remove(Object o)` được kế thừa từ `Collection`, vốn tìm và xóa một phần tử khớp giá trị. Nhầm hai overload này có thể khiến code xóa sai phần tử.

### 2.3. Chỉ xem phần tử: `element` và `peek`

```java
Queue<String> queue = new ArrayDeque<>();
queue.offer("A");

System.out.println(queue.peek());    // A
System.out.println(queue.element()); // A
System.out.println(queue.size());    // 1: chưa lấy phần tử ra
```

Hai phương thức **không loại bỏ phần tử đầu**. Khi rỗng, `element()` ném `NoSuchElementException` còn `peek()` trả `null`.

Quy tắc thực dụng: nếu hàng đợi rỗng là **tình huống hợp lệ**, `poll` và `peek` thường tự nhiên hơn; nếu hàng đợi **bắt buộc phải có dữ liệu** theo bất biến nghiệp vụ, `remove` và `element` giúp phát hiện giả định bị vi phạm.

## 3. Ví dụ FIFO bằng `ArrayDeque`

`ArrayDeque` là lựa chọn thường dùng cho hàng đợi **trong một luồng hoặc được quản lý đồng bộ từ bên ngoài**. Nó triển khai `Deque`, một giao diện mở rộng `Queue` và hỗ trợ thao tác ở cả hai đầu.

**Ví dụ chạy độc lập:**

```java
import java.util.ArrayDeque;
import java.util.Queue;

public class FifoDemo {
    public static void main(String[] args) {
        Queue<String> jobs = new ArrayDeque<>();

        jobs.offer("A");
        jobs.offer("B");
        jobs.offer("C");

        System.out.println(jobs.peek()); // A

        while (!jobs.isEmpty()) {
            System.out.println(jobs.poll());
        }
        // A
        // B
        // C

        System.out.println(jobs.poll()); // null
    }
}
```

Ở đây, lời gọi `offer` thêm lần lượt A, B, C, còn `poll` trả chúng theo thứ tự đã thêm. Chương trình dùng kiểu biến `Queue<String>`, nhờ đó mã tiêu thụ thể hiện **hợp đồng cần thiết** thay vì phụ thuộc trực tiếp vào toàn bộ API `ArrayDeque`.

`ArrayDeque` **không được đồng bộ hóa**, không nhận phần tử `null`, và có chi phí thêm/lấy tại hai đầu trung bình rất thấp. Nó được bổ sung sau Java 5 nhưng vẫn là một lựa chọn phù hợp trong Java hiện đại cho FIFO hoặc cấu trúc `Deque`.

## 4. `PriorityQueue`: phần tử đầu do quan hệ so sánh quyết định

`PriorityQueue<E>` thực hiện hàng đợi ưu tiên, được tổ chức bên trong bằng **heap**. Theo thứ tự tự nhiên, phần tử đầu là phần tử **nhỏ nhất**. Điều này khác với trực giác “số càng lớn càng ưu tiên”.

**Ví dụ đơn giản:**

```java
import java.util.PriorityQueue;
import java.util.Queue;

public class PriorityQueueDemo {
    public static void main(String[] args) {
        Queue<Integer> priorities = new PriorityQueue<>();

        priorities.offer(30);
        priorities.offer(10);
        priorities.offer(20);

        System.out.println(priorities.peek()); // 10
        System.out.println(priorities.poll()); // 10
        System.out.println(priorities.poll()); // 20
        System.out.println(priorities.poll()); // 30
    }
}
```

Kết quả `10, 20, 30` đến từ **natural ordering** của `Integer`, không phụ thuộc thứ tự thêm `30, 10, 20`.

Nếu muốn **giá trị lớn nhất được lấy trước**, cung cấp comparator đảo chiều:

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

Queue<Integer> highestFirst =
    new PriorityQueue<>(Comparator.reverseOrder());

highestFirst.offer(30);
highestFirst.offer(10);
highestFirst.offer(20);

System.out.println(highestFirst.poll()); // 30
System.out.println(highestFirst.poll()); // 20
System.out.println(highestFirst.poll()); // 10
```

Nhớ rằng `PriorityQueue` không được đồng bộ hóa và **không có cam kết FIFO giữa các phần tử có cùng độ ưu tiên**.

## 5. Natural ordering và `Comparator`

`PriorityQueue` phải biết cách so sánh phần tử để chọn head. Có hai lựa chọn:

1. **Natural ordering:** phần tử triển khai `Comparable`, như `Integer` và `String`; nếu không truyền comparator, các phần tử cần có khả năng so sánh tương thích với nhau.
2. **Custom ordering:** truyền một `Comparator<E>` để diễn đạt ưu tiên nghiệp vụ, không cần ép đối tượng nghiệp vụ triển khai `Comparable`.

Một bảng so sánh:

| Thiết lập | Phần tử được lấy trước |
| --- | --- |
| `new PriorityQueue<Integer>()` | Số nhỏ hơn |
| `new PriorityQueue<>(Comparator.reverseOrder())` | Số lớn hơn |
| `Comparator.comparingInt(Task::priority)` | Task có `priority` nhỏ hơn |
| `Comparator.comparingInt(Task::priority).reversed()` | Task có `priority` lớn hơn |

Với comparator, **“ưu tiên cao” là quy tắc do ứng dụng định nghĩa**. Java chỉ yêu cầu quan hệ so sánh để xác định phần tử đứng đầu.

### Ví dụ nghiệp vụ: xử lý yêu cầu theo mức ưu tiên

Ví dụ sau quy ước `priority` càng nhỏ càng cần xử lý sớm:

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class TicketScheduler {
    static final class Ticket {
        final String id;
        final int priority;

        Ticket(String id, int priority) {
            this.id = id;
            this.priority = priority;
        }
    }

    public static void main(String[] args) {
        Queue<Ticket> pending = new PriorityQueue<>(
            Comparator.comparingInt(ticket -> ticket.priority)
        );

        pending.offer(new Ticket("normal", 3));
        pending.offer(new Ticket("urgent", 1));
        pending.offer(new Ticket("high", 2));

        while (!pending.isEmpty()) {
            System.out.println(pending.poll().id);
        }
        // urgent
        // high
        // normal
    }
}
```

Nên dùng `Comparator.comparingInt(...)` hoặc `Integer.compare(a, b)` thay vì phép trừ `a.priority - b.priority`: phép trừ có thể **tràn số nguyên** và làm sai thứ tự khi hai giá trị gần hai đầu miền `int`.

Nếu không có comparator và các phần tử không triển khai `Comparable` phù hợp, thao tác thêm phần tử có thể phát sinh `ClassCastException`. Trộn những kiểu không thể so sánh với nhau cũng có thể dẫn đến lỗi.

## 6. Thứ tự lấy ra không phải thứ tự duyệt

Một nhầm lẫn thường gặp là cho rằng `PriorityQueue` lưu các phần tử thành **danh sách đã sắp xếp hoàn toàn**. Bên trong nó là heap, nên chỉ bảo đảm **head** là phần tử cực tiểu theo comparator. Do đó:

- `peek()` cho biết phần tử có mức ưu tiên đứng đầu.
- Các lần `poll()` liên tiếp trả phần tử theo thứ tự ưu tiên.
- `iterator()`, `for-each`, `toString()` và `toArray()` **không được bảo đảm trả ra thứ tự ưu tiên đã sắp xếp**.

**Ví dụ đúng để lấy bản danh sách theo thứ tự ưu tiên:**

```java
import java.util.ArrayList;
import java.util.List;
import java.util.PriorityQueue;

PriorityQueue<Integer> original = new PriorityQueue<>();
original.offer(40);
original.offer(10);
original.offer(30);
original.offer(20);

PriorityQueue<Integer> copy = new PriorityQueue<>(original);
List<Integer> sortedByPriority = new ArrayList<>();

while (!copy.isEmpty()) {
    sortedByPriority.add(copy.poll());
}

System.out.println(sortedByPriority); // [10, 20, 30, 40]
System.out.println(original.size());  // 4: dữ liệu gốc còn nguyên
```

Vì chỉ đọc từ bản sao, `original` vẫn giữ nguyên. Nếu chỉ muốn sắp xếp một lần và không cần thao tác hàng đợi, đôi khi **sắp xếp một `List`** bằng `sort` phù hợp hơn. Chọn `PriorityQueue` khi cần **liên tục thêm công việc mới và lấy công việc ưu tiên kế tiếp**.

## 7. Khi độ ưu tiên bằng nhau: không có FIFO mặc định

Giả sử hai công việc đều có `priority = 1`. Nếu comparator trả về `0` khi so sánh chúng, `PriorityQueue` **không cam kết giữ thứ tự chúng được thêm**. Điều này có thể gây lỗi nghiệp vụ khi yêu cầu: "cùng độ ưu tiên thì công việc đến trước được thực hiện trước".

Để có thứ tự xác định, dùng một tiêu chí phụ được giữ cố định, ví dụ **số thứ tự nhận công việc**.

**Ví dụ với tie-breaker:**

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class StablePriorityDemo {
    static final class Task {
        final String name;
        final int priority;
        final long sequence;

        Task(String name, int priority, long sequence) {
            this.name = name;
            this.priority = priority;
            this.sequence = sequence;
        }
    }

    public static void main(String[] args) {
        Queue<Task> tasks = new PriorityQueue<>(
            Comparator.comparingInt((Task t) -> t.priority)
                .thenComparingLong(t -> t.sequence)
        );

        tasks.offer(new Task("A", 2, 0));
        tasks.offer(new Task("B", 1, 1));
        tasks.offer(new Task("C", 1, 2));
        tasks.offer(new Task("D", 2, 3));

        while (!tasks.isEmpty()) {
            System.out.println(tasks.poll().name);
        }
        // B
        // C
        // A
        // D
    }
}
```

Comparator trên tạo thứ tự **độ ưu tiên tăng dần, sau đó sequence tăng dần**. Miễn là mỗi công việc được cấp `sequence` duy nhất, cố định và phản ánh đúng thứ tự nhận, cách lấy ra được xác định rõ. Trong hệ thống đa luồng, việc cấp sequence phải được phối hợp, chẳng hạn dùng `AtomicLong.getAndIncrement()`; việc gán sequence cần thống nhất với thời điểm hệ thống coi là “đã nhận công việc”.

**Không sửa khóa sắp xếp khi phần tử còn nằm trong `PriorityQueue`.** Nếu thay đổi `priority` sau khi đã thêm, heap không tự động sắp xếp lại phần tử theo giá trị mới. Nên thiết kế các thuộc tính dùng để so sánh là bất biến; nếu cần đổi mức ưu tiên, hãy xóa phần tử cũ rồi thêm lại bản cập nhật, có cân nhắc chi phí và tính nhất quán.

## 8. Chọn triển khai phù hợp với quy tắc thứ tự và môi trường chạy

Các lớp dưới đây còn được sử dụng trong Java hiện đại:

| Triển khai | Thứ tự lấy phần tử | An toàn cho truy cập đồng thời? | Tình huống phù hợp |
| --- | --- | --- | --- |
| `ArrayDeque` | FIFO khi dùng `offer`/`poll` qua `Queue` | Không | Hàng đợi đơn giản trong một luồng |
| `PriorityQueue` | Theo natural ordering hoặc comparator | Không | Bộ lập lịch ưu tiên trong một luồng |
| `ConcurrentLinkedQueue` | FIFO | Có | Nhiều luồng thêm/lấy, không cần chờ phần tử mới |
| `ArrayBlockingQueue` | FIFO | Có | Producer–consumer với **sức chứa cố định** và cơ chế chờ |
| `LinkedBlockingQueue` | FIFO | Có | Producer–consumer; nên cân nhắc giới hạn sức chứa rõ ràng |
| `PriorityBlockingQueue` | Theo natural ordering hoặc comparator | Có | Nhiều luồng lấy công việc theo ưu tiên, có thể chờ khi rỗng |

`ArrayDeque` được bổ sung ở Java 6, còn các API concurrent trên nằm trong `java.util.concurrent`. Chúng đều còn hữu dụng hiện nay, nhưng không có một triển khai “tốt nhất” cho mọi trường hợp.

**Lưu ý:** `PriorityBlockingQueue` là hàng đợi ưu tiên **không giới hạn dung lượng theo một capacity cố định**; mức `initialCapacity` chỉ là sức chứa ban đầu, không phải giới hạn cứng. `put` không chờ vì hàng đợi đầy theo nghĩa của bounded queue, nhưng `take` có thể chờ khi hàng đợi rỗng. Nếu cần **giới hạn số công việc đang chờ** để tránh dùng quá nhiều bộ nhớ, hãy thiết kế cơ chế backpressure riêng hoặc chọn một `BlockingQueue` có sức chứa giới hạn thích hợp.

## 9. `Queue` và `Deque`: hai đầu không đồng nghĩa hai thứ tự ưu tiên

`Deque<E>` là giao diện **hàng đợi hai đầu**, hỗ trợ thêm, xem và xóa ở đầu hoặc cuối. Nó có thể dùng làm:

- FIFO bằng `offerLast(e)` và `pollFirst()`.
- LIFO (stack) bằng `push(e)` và `pop()` hoặc `offerFirst(e)` và `pollFirst()`.

Ví dụ:

```java
import java.util.ArrayDeque;
import java.util.Deque;

Deque<String> steps = new ArrayDeque<>();
steps.push("first");
steps.push("second");

System.out.println(steps.pop()); // second
System.out.println(steps.pop()); // first
```

Đó là **LIFO**, không phải thứ tự ưu tiên do comparator. Khi thiết kế API, dùng `Queue` nếu chỉ cần thao tác với head; dùng `Deque` nếu có nhu cầu chủ đích thao tác cả hai đầu.

## 10. Queue trong lập trình đồng thời: `poll` không phải `take`

Một hàng đợi thường được dùng để trao đổi công việc giữa luồng sản xuất (*producer*) và luồng xử lý (*consumer*). Khi một luồng gọi `poll()` và hàng đợi đang rỗng, nó **trả về ngay `null`**, không đợi công việc mới.

Với `BlockingQueue`, các phương thức mở rộng giúp diễn đạt hành vi chờ:

| Nhu cầu | API | Khi chưa thực hiện được |
| --- | --- | --- |
| Thử thêm ngay | `offer(e)` | Trả `false` nếu bounded queue đầy |
| Thêm và đợi có chỗ | `put(e)` | Chờ đến khi có chỗ hoặc bị interrupt |
| Thử lấy ngay | `poll()` | Trả `null` nếu rỗng |
| Lấy và đợi có phần tử | `take()` | Chờ đến khi có phần tử hoặc bị interrupt |
| Thử thêm/lấy trong thời hạn | `offer(e, timeout, unit)` / `poll(timeout, unit)` | Chờ có giới hạn rồi trả kết quả đặc biệt nếu hết thời gian |

**Ví dụ producer–consumer tối giản, có giới hạn:**

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class ProducerConsumerDemo {
    public static void main(String[] args)
            throws InterruptedException {
        BlockingQueue<String> jobs = new ArrayBlockingQueue<>(2);

        Thread producer = new Thread(() -> {
            try {
                jobs.put("one");
                jobs.put("two");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        producer.start();
        System.out.println(jobs.take()); // one
        System.out.println(jobs.take()); // two
        producer.join();
    }
}
```

Trong đoạn này, `put` và `take` phối hợp an toàn giữa hai luồng, còn `ArrayBlockingQueue<>(2)` giới hạn số phần tử có thể nằm trong hàng đợi. Đó là **FIFO có chờ**, không phải hàng đợi ưu tiên. Khi chương trình thật cần dừng worker, phải có cơ chế hoàn thành hoặc hủy công việc rõ ràng thay vì để `take()` chờ vô hạn.

**Đừng chia sẻ một `PriorityQueue` thông thường rồi gọi `offer`/`poll` đồng thời từ nhiều luồng** mà không có đồng bộ hóa; nó không phải cấu trúc thread-safe. Nếu cần thứ tự ưu tiên trong producer–consumer, xem xét `PriorityBlockingQueue` và chính sách giới hạn tải, tie-breaker, dừng xử lý tương ứng.

## 11. Hiệu năng và chi phí cần biết

Đối với `PriorityQueue` dựa trên heap:

| Thao tác | Độ phức tạp thường được bảo đảm |
| --- | --- |
| `offer(e)` / `add(e)` | `O(log n)` |
| `poll()` / `remove()` (không đối số) | `O(log n)` |
| `peek()` / `element()` | `O(1)` |
| `contains(o)` | `O(n)` |
| `remove(Object o)` | `O(n)` |

Với `ArrayDeque`, các thao tác thêm và loại bỏ ở hai đầu có chi phí `O(1)` trung bình hoặc khấu hao. Bởi vậy, nếu nghiệp vụ cần FIFO và không có quy tắc ưu tiên, `ArrayDeque` thường đơn giản và ít tốn thao tác sắp xếp hơn.

Các độ phức tạp trên phản ánh hành vi cấu trúc dữ liệu; thời gian thực tế còn phụ thuộc vào comparator, cấp phát bộ nhớ và kích thước dữ liệu. Nếu comparator đắt đỏ hoặc đọc trạng thái bên ngoài có thể thay đổi, chi phí và tính đúng đắn đều bị ảnh hưởng.

## 12. Các lỗi thường gặp và cách tránh

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Cho rằng mọi `Queue` đều FIFO | `PriorityQueue` chọn theo comparator | Đọc hợp đồng triển khai, xác định head |
| Cho rằng `PriorityQueue` lấy số lớn trước | Natural ordering thường lấy số nhỏ nhất | Dùng `Comparator.reverseOrder()` nếu cần |
| Duyệt `PriorityQueue` rồi kỳ vọng kết quả đã sắp xếp | Iterator không cam kết thứ tự ưu tiên | Sao chép rồi `poll`, hoặc sắp xếp một list |
| Cho rằng các phần tử có cùng ưu tiên được xử lý FIFO | Không có cam kết ổn định | Thêm tie-breaker theo sequence |
| Thay đổi `priority` của đối tượng đang trong heap | Heap không tự điều chỉnh sau khi trường thay đổi | Dùng trường bất biến hoặc xóa rồi thêm lại |
| Dùng `peek` để nhận công việc rồi quên `poll` | `peek` không xóa phần tử | Dùng `poll` nếu muốn lấy ra |
| Gọi `remove()` trên queue rỗng | Ném `NoSuchElementException` | Dùng `poll` nếu rỗng là bình thường |
| Thêm `null` vào `ArrayDeque`/`PriorityQueue` | Các triển khai này không nhận `null` | Dùng dữ liệu hợp lệ; biểu diễn “không có việc” bằng queue rỗng |
| Coi `offer` là thao tác chờ | `offer` thường trả ngay | Dùng `BlockingQueue.put` khi cần chờ có chỗ |
| Dùng `PriorityQueue` chung giữa nhiều luồng không khóa | Không thread-safe | Dùng `PriorityBlockingQueue` hoặc đồng bộ phù hợp |
| So sánh bằng `a.priority - b.priority` | Có thể tràn số nguyên | Dùng `Integer.compare` hoặc `Comparator.comparingInt` |
| Tưởng `PriorityBlockingQueue` là hàng đợi có giới hạn | Nó không có giới hạn capacity cứng | Thiết kế backpressure/cơ chế giới hạn công việc |

### Vì sao `null` thường không phù hợp?

`poll()` và `peek()` dùng `null` để báo hàng đợi rỗng. Vì vậy, nhiều triển khai Queue được dùng phổ biến (trong đó có `ArrayDeque`, `PriorityQueue`, các concurrent queue thông dụng) **không cho thêm null**. Hợp đồng của `Queue` có thể có những triển khai cho phép null, nhưng sử dụng null làm phần tử khiến khó phân biệt “rỗng” với “phần tử null”. Nên biểu diễn kết quả không có công việc bằng hàng đợi rỗng hoặc một kiểu giá trị nghiệp vụ rõ ràng.

## 13. Bài thực hành: dự đoán thứ tự và chọn API

### Bài 1: FIFO hay ưu tiên?

```java
Queue<Integer> fifo = new ArrayDeque<>();
Queue<Integer> priority = new PriorityQueue<>();

for (int value : new int[]{8, 3, 5}) {
    fifo.offer(value);
    priority.offer(value);
}

System.out.println(fifo.poll());
System.out.println(priority.poll());
```

**Đáp án:** dòng đầu in `8` vì FIFO lấy phần tử thêm đầu tiên; dòng sau in `3` vì `PriorityQueue<Integer>` dùng thứ tự tự nhiên tăng dần.

### Bài 2: Khi rỗng

Cho `Queue<String> q = new ArrayDeque<>();`. Dự đoán `q.peek()`, `q.element()`, `q.poll()` và `q.remove()`.

**Đáp án:** `peek()` và `poll()` trả `null`; `element()` và `remove()` ném `NoSuchElementException`.

### Bài 3: Hai công việc cùng ưu tiên

```java
Comparator<Ticket> byPriority =
    Comparator.comparingInt(ticket -> ticket.priority);
```

Giả sử thêm `A(priority=1)`, `B(priority=1)`, `C(priority=2)`. Có thể khẳng định A luôn ra trước B hay không?

**Đáp án:** không. Comparator trên coi A và B có cùng mức ưu tiên và `PriorityQueue` không cam kết FIFO trong trường hợp hòa. Muốn bảo đảm thứ tự, bổ sung `sequence` theo thứ tự nhận và dùng `thenComparingLong` như ví dụ mục 7.

### Bài 4: Chọn cấu trúc

Ứng dụng có ba nhu cầu:

1. Xử lý file theo thứ tự nhận trong một luồng.
2. Lấy lỗi có mức nghiêm trọng cao nhất để xử lý trong một luồng.
3. Một luồng đọc công việc và nhiều luồng khác liên tục gửi việc, giới hạn tối đa 100 công việc đang đợi.

**Gợi ý:** `ArrayDeque` cho yêu cầu 1; `PriorityQueue` với comparator đúng chiều cho yêu cầu 2; `ArrayBlockingQueue<>(100)` cho yêu cầu 3. Nếu yêu cầu 3 đồng thời cần ưu tiên, phải thiết kế thêm cách phối hợp **giới hạn dung lượng và thứ tự ưu tiên**; `PriorityBlockingQueue` một mình không tạo giới hạn dung lượng cứng.

## 14. Quy tắc áp dụng trong Java hiện đại

1. Xem `Queue` là **hợp đồng thao tác với head**, không tự suy ra FIFO nếu chưa biết triển khai.
2. Nắm rõ ba cặp thao tác: `add/offer`, `remove/poll` và `element/peek`; lựa chọn theo cách hệ thống xử lý thất bại hoặc queue rỗng.
3. Dùng `ArrayDeque` cho FIFO đơn giản trong một luồng; dùng `PriorityQueue` khi muốn **liên tục thêm dữ liệu và lấy phần tử có ưu tiên cao nhất** theo quy tắc so sánh.
4. Với `PriorityQueue`, thứ tự tự nhiên đưa phần tử **nhỏ nhất** lên đầu; dùng comparator rõ ràng nếu độ ưu tiên nghiệp vụ khác.
5. Không dựa vào thứ tự `iterator()` hoặc `toString()` của `PriorityQueue`. Muốn dữ liệu theo thứ tự ưu tiên, hãy lấy bằng `poll()`, tốt nhất trên một bản sao nếu cần giữ queue gốc.
6. Nếu cần ổn định giữa các phần tử cùng ưu tiên, thêm khóa phụ cố định như `sequence`. Tránh sửa trường dùng để so sánh khi phần tử đã được thêm.
7. Chọn `ConcurrentLinkedQueue`, `BlockingQueue` hoặc `PriorityBlockingQueue` khi cần chia sẻ giữa các luồng. Cân nhắc giới hạn tải, thời gian chờ và việc kết thúc worker theo yêu cầu hệ thống.

Hiểu đúng **hợp đồng `Queue`** và **quy tắc sắp thứ tự của từng triển khai** giúp tránh các lỗi xử lý sai công việc, hiểu sai phần tử đầu và thiết kế hàng đợi không phù hợp với môi trường đồng thời. Những nguyên tắc này vẫn là nền tảng thực tế của Java Collections ngày nay.
