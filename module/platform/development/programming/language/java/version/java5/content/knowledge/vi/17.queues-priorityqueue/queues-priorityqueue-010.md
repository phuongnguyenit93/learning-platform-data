# Rủi ro thay đổi khóa so sánh sau khi thêm phần tử vào `PriorityQueue`

`PriorityQueue<E>` tổ chức phần tử bằng **heap**, dựa trên thứ tự tự nhiên (`Comparable`) hoặc `Comparator` được cung cấp. Heap bảo đảm phần tử ở đầu hàng đợi là phần tử nhỏ nhất theo quy tắc so sánh. Nhưng cấu trúc này chỉ duy trì đúng thứ tự khi **khóa dùng để so sánh không thay đổi trong lúc phần tử còn nằm trong hàng đợi**.

Nếu một đối tượng được thêm vào `PriorityQueue` rồi trường ảnh hưởng đến `compareTo()` hoặc `Comparator` bị sửa, heap **không tự sắp xếp lại**. Kết quả `peek()` hoặc các lần `poll()` tiếp theo có thể không còn là phần tử ưu tiên đúng theo giá trị mới. Đây là rủi ro quan trọng khi dùng `PriorityQueue` để lập lịch công việc, quản lý ticket hoặc xử lý tác vụ có độ ưu tiên thay đổi.

Bài thuộc chương **Queue và PriorityQueue** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào nguyên nhân, cách phòng tránh và chiến lược cập nhật vẫn phù hợp với Java hiện đại.

## 1. Heap dựa vào một bất biến về thứ tự

Với `PriorityQueue`, phần tử đầu (head) là phần tử nhỏ nhất theo natural ordering hoặc comparator. Cấu trúc heap chỉ cần bảo đảm quan hệ giữa một nút và các nút con của nó; **toàn bộ mảng bên trong không nhất thiết được sắp xếp hoàn toàn**.

Ví dụ, nếu quy ước số `priority` nhỏ hơn có nghĩa là công việc cần xử lý sớm hơn:

```java
PriorityQueue<Task> queue =
    new PriorityQueue<>(Comparator.comparingInt(t -> t.priority));
```

Khi thêm một `Task`, hàng đợi dùng giá trị `priority` tại thời điểm thêm để đặt phần tử vào vị trí phù hợp. Nếu sau đó `priority` thay đổi, vị trí đang lưu không được tự điều chỉnh.

Minh họa trạng thái heap:

```text
Trước khi thay đổi khóa:

          A(1)
         /    \
      B(4)    C(3)

Head = A(1), đúng vì 1 là giá trị nhỏ nhất.

Sau khi sửa A.priority = 9 mà không remove/add lại:

          A(9)
         /    \
      B(4)    C(3)

Head vẫn có thể là A(9), dù C(3) mới là phần tử cần đứng đầu.
```

Hình trên minh họa vi phạm bất biến heap. Cấu trúc thực tế có thể có nhiều phần tử hơn và hình dạng khác, nhưng nguyên nhân vẫn như nhau: **thay đổi dữ liệu so sánh không kích hoạt thao tác điều chỉnh heap**.

## 2. Ví dụ lỗi: sửa priority khi đối tượng đang ở trong hàng đợi

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class MutablePriorityDemo {
    static final class Task {
        final String id;
        int priority;

        Task(String id, int priority) {
            this.id = id;
            this.priority = priority;
        }
    }

    public static void main(String[] args) {
        Queue<Task> tasks = new PriorityQueue<>(
            Comparator.comparingInt(task -> task.priority)
        );

        Task report = new Task("report", 1);
        Task backup = new Task("backup", 4);
        Task cleanup = new Task("cleanup", 3);

        tasks.offer(report);
        tasks.offer(backup);
        tasks.offer(cleanup);

        report.priority = 9; // Lỗi: khóa so sánh đổi khi report còn trong heap

        System.out.println(tasks.peek().id);
        // Có thể vẫn là "report", dù priority hiện tại là 9.
    }
}
```

`PriorityQueue` không theo dõi mọi thay đổi trường của đối tượng. Comparator chỉ được gọi trong những thao tác hàng đợi cần so sánh, chẳng hạn khi thêm hoặc lấy phần tử. Nó không được gọi lại tự động khi chương trình gán `report.priority = 9`.

**Hệ quả:** không thể dựa vào `peek()` hoặc `poll()` để khẳng định phần tử hiện có khóa nhỏ nhất theo các giá trị đã bị thay đổi. Tài liệu API của `PriorityQueue` cũng cảnh báo rằng hành vi không được xác định nếu phần tử được sửa theo cách ảnh hưởng đến phép so sánh trong khi vẫn nằm trong hàng đợi.

## 3. Comparator phải dựa trên khóa ổn định khi phần tử đang được lưu

Vấn đề không chỉ xuất hiện khi trường của đối tượng bị sửa. Comparator còn có thể phụ thuộc vào **trạng thái bên ngoài**:

```java
// Không nên: thứ tự phụ thuộc vào biến cấu hình có thể thay đổi.
Comparator<Task> comparator =
    Comparator.comparingInt(task ->
        task.priority + currentPenalty(task));
```

Nếu `currentPenalty(task)` thay đổi theo cấu hình, thời gian, trạng thái hệ thống hoặc dữ liệu bên ngoài, kết quả so sánh của cùng một cặp phần tử cũng có thể đổi dù các đối tượng không bị sửa.

Một comparator phù hợp với `PriorityQueue` nên có các đặc tính:

1. **Ổn định trong thời gian phần tử nằm trong heap:** các thuộc tính dùng so sánh không đổi trong khoảng thời gian đó.
2. **Có tính nhất quán:** kết quả so sánh phải tuân theo hợp đồng của `Comparable`/`Comparator`, gồm tính phản đối xứng và bắc cầu.
3. **Không có tác dụng phụ:** không thay đổi phần tử, không ghi dữ liệu nghiệp vụ và không dựa vào việc comparator được gọi bao nhiêu lần.
4. **Không phụ thuộc trạng thái biến động ngoài hàng đợi:** nếu chính sách ưu tiên thay đổi, cần cập nhật các entry bằng một chiến lược có chủ đích.

### Tránh phép trừ trong comparator

Không nên viết:

```java
Comparator<Task> byPriority =
    (left, right) -> left.priority - right.priority;
```

Phép trừ số nguyên có thể tràn khi hai giá trị nằm ở hai đầu miền `int`, làm đảo kết quả so sánh. Dùng:

```java
Comparator<Task> byPriority =
    Comparator.comparingInt(task -> task.priority);
```

Hoặc:

```java
Comparator<Task> byPriority =
    (left, right) -> Integer.compare(left.priority, right.priority);
```

Các cách này tránh lỗi tràn số do phép trừ. Tuy nhiên, chúng **không giải quyết tính biến động của khóa**; `priority` vẫn cần ổn định khi phần tử ở trong heap.

## 4. Cách tốt nhất khi có thể: dùng đối tượng và khóa bất biến

Nếu nghiệp vụ không bắt buộc thay đổi độ ưu tiên của một công việc đã xếp hàng, hãy thiết kế khóa so sánh là `final`. Khi cần mức ưu tiên mới, tạo một entry mới.

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class ImmutableTaskDemo {
    static final class Task {
        final String id;
        final int priority;
        final long sequence;

        Task(String id, int priority, long sequence) {
            this.id = id;
            this.priority = priority;
            this.sequence = sequence;
        }
    }

    public static void main(String[] args) {
        Queue<Task> tasks = new PriorityQueue<>(
            Comparator.comparingInt((Task t) -> t.priority)
                .thenComparingLong(t -> t.sequence)
        );

        tasks.offer(new Task("backup", 4, 1));
        tasks.offer(new Task("report", 1, 2));
        tasks.offer(new Task("cleanup", 3, 3));

        while (!tasks.isEmpty()) {
            Task task = tasks.poll();
            System.out.println(task.id + ": " + task.priority);
        }
    }
}
```

Trong ví dụ:

- `priority` và `sequence` là `final`, không thể thay đổi sau khi tạo `Task`.
- Comparator luôn đọc cùng một khóa trong suốt vòng đời của entry.
- `sequence` là tiêu chí phụ để xác định thứ tự khi hai task có cùng priority.
- Muốn đổi độ ưu tiên, tạo một entry mới với khóa mới và thay thế entry cũ theo quy trình cập nhật của ứng dụng.

Thiết kế bất biến làm đơn giản hóa cả kiểm thử lẫn đồng bộ hóa. Nếu đối tượng nghiệp vụ cần thay đổi nhiều thuộc tính, có thể tách nó khỏi **entry lập lịch bất biến**: entry giữ `id`, `priority`, `sequence` và tham chiếu đến định danh công việc, còn trạng thái nghiệp vụ được quản lý ở nơi khác.

## 5. Nếu bắt buộc thay đổi priority: remove, mutate, rồi add lại

Với `PriorityQueue` dùng trong một luồng, hoặc khi mọi thao tác đều được bảo vệ bằng cùng một khóa, có thể cập nhật theo ba bước:

1. Xóa phần tử khỏi hàng đợi khi nó vẫn còn khóa cũ.
2. Thay đổi trường ảnh hưởng đến comparator.
3. Thêm lại phần tử để heap sắp xếp theo khóa mới.

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class UpdatePriorityDemo {
    static final class Task {
        final String id;
        int priority;

        Task(String id, int priority) {
            this.id = id;
            this.priority = priority;
        }
    }

    static void updatePriority(
            Queue<Task> queue, Task task, int newPriority) {
        if (!queue.remove(task)) {
            throw new IllegalArgumentException(
                "Task không còn trong hàng đợi: " + task.id
            );
        }

        task.priority = newPriority;
        queue.offer(task);
    }

    public static void main(String[] args) {
        Queue<Task> tasks = new PriorityQueue<>(
            Comparator.comparingInt(task -> task.priority)
        );

        Task report = new Task("report", 1);
        Task backup = new Task("backup", 4);
        Task cleanup = new Task("cleanup", 3);

        tasks.offer(report);
        tasks.offer(backup);
        tasks.offer(cleanup);

        updatePriority(tasks, report, 9);

        while (!tasks.isEmpty()) {
            Task task = tasks.poll();
            System.out.println(task.id + ": " + task.priority);
        }
        // cleanup: 3
        // backup: 4
        // report: 9
    }
}
```

`remove(Object)` của `PriorityQueue` tìm phần tử theo `equals`, có chi phí tuyến tính `O(n)`. Sau đó `offer` đưa entry vào heap theo khóa mới, thường có chi phí `O(log n)`. Tổng chi phí cập nhật theo cách này thường là `O(n)`.

### Điều kiện để cách cập nhật đúng

- Phải xóa **trước khi sửa khóa**. Sửa trước rồi mới gọi `remove` vẫn có thể để lại cấu trúc heap đã mất bất biến trong khoảng thời gian đó, và việc tìm phần tử có thể phức tạp nếu `equals` cũng phụ thuộc khóa thay đổi.
- `equals` nên dựa trên định danh ổn định (ví dụ `id` bất biến), không dựa trên trường priority có thể thay đổi.
- Nếu có thể có nhiều entry bằng nhau theo `equals`, `remove(task)` chỉ xóa một phần tử phù hợp; cần định danh duy nhất cho entry để cập nhật đúng phần tử.
- Không để luồng khác gọi `peek`, `poll`, `offer` hoặc cập nhật cùng queue xen giữa ba bước.

Ví dụ trên dùng đối tượng `Task` không override `equals`, do đó so sánh định danh theo tham chiếu. Trong ứng dụng thật, nếu override `equals`/`hashCode`, hãy giữ chúng ổn định và dựa trên ID bất biến.

## 6. Cập nhật đồng thời: khóa phải bao phủ toàn bộ quy trình

`PriorityQueue` **không thread-safe**. Chỉ đồng bộ riêng lời gọi `remove` và `offer` là chưa đủ nếu giữa chúng có một luồng khác đọc hoặc lấy phần tử. Toàn bộ chuỗi remove–mutate–add phải được thực hiện dưới **cùng một khóa**, và mọi thao tác khác trên queue cũng phải tuân thủ cùng quy ước.

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public final class SynchronizedScheduler {
    static final class Task {
        final String id;
        int priority;

        Task(String id, int priority) {
            this.id = id;
            this.priority = priority;
        }
    }

    private final Object lock = new Object();
    private final Queue<Task> queue = new PriorityQueue<>(
        Comparator.comparingInt(task -> task.priority)
    );

    public void submit(Task task) {
        synchronized (lock) {
            queue.offer(task);
        }
    }

    public Task takeNext() {
        synchronized (lock) {
            return queue.poll();
        }
    }

    public void changePriority(Task task, int newPriority) {
        synchronized (lock) {
            if (!queue.remove(task)) {
                throw new IllegalArgumentException("Task không có trong queue");
            }
            task.priority = newPriority;
            queue.offer(task);
        }
    }
}
```

Khóa `lock` bảo vệ cả cấu trúc hàng đợi và trường `priority` trong lúc cập nhật. Tuy nhiên, điều này chỉ đúng nếu **không có mã nào giữ tham chiếu tới `Task` rồi tự sửa `priority` ngoài khóa**. Nên đóng gói trường mutable và cung cấp phương thức cập nhật duy nhất trong lớp sở hữu queue.

Nếu nhiều luồng cần chờ công việc, có thể chọn `PriorityBlockingQueue`, nhưng cần hiểu giới hạn ở mục tiếp theo. Tính thread-safe của các phương thức queue không tự biến thao tác thay đổi trường của phần tử thành một thao tác nguyên tử.

## 7. `PriorityBlockingQueue` cũng không tự phát hiện khóa thay đổi

`PriorityBlockingQueue` hỗ trợ nhiều luồng thêm và lấy phần tử an toàn theo các phương thức của queue. Tuy nhiên, nó vẫn dựa trên heap và **không theo dõi việc ứng dụng sửa các trường của phần tử** sau khi thêm.

Vì vậy, đoạn sau vẫn có rủi ro:

```java
PriorityBlockingQueue<Task> queue = new PriorityBlockingQueue<>(
    11, Comparator.comparingInt(task -> task.priority)
);

Task task = new Task("job-1", 1);
queue.offer(task);
task.priority = 100; // Queue không tự sắp xếp lại.
```

Khóa nội bộ của `PriorityBlockingQueue` bảo vệ các thao tác của chính queue, không bảo vệ việc thay đổi object do ứng dụng nắm giữ. Đặc biệt, không nên giả định có thể khóa nội bộ của queue từ bên ngoài để làm chuỗi remove–mutate–offer trở thành nguyên tử.

Các hướng xử lý:

- Dùng entry bất biến và thay thế entry cũ bằng entry mới.
- Dùng một khóa ngoài bao quanh mọi thao tác đọc/ghi nghiệp vụ nếu có thể kiểm soát tất cả consumer và producer.
- Dùng cơ chế version/lazy invalidation để bỏ qua entry cũ đã lỗi thời.
- Nếu cập nhật khóa rất thường xuyên và cần thao tác decrease-key/increase-key hiệu quả, cân nhắc cấu trúc heap có chỉ mục do ứng dụng quản lý hoặc một bộ lập lịch chuyên dụng.

## 8. Mẫu lazy invalidation: đưa phiên bản mới vào queue và bỏ qua entry cũ

Khi không muốn tìm và xóa entry cũ khỏi heap mỗi lần cập nhật, một chiến lược phổ biến là **không sửa entry đã xếp hàng**. Thay vào đó:

1. Mỗi lần cập nhật tạo một entry mới, bất biến, mang `id`, `priority` và `version`.
2. Một registry lưu version hiện hành cho từng `id`.
3. Khi consumer lấy entry ra, chỉ xử lý entry có version khớp với registry.
4. Entry cũ có version thấp hơn được xem là stale và bỏ qua.

Minh họa luồng dữ liệu:

```text
Task X, priority 8, version 1  -----> PriorityQueue
          |
          | cập nhật priority
          v
Task X, priority 2, version 2  -----> PriorityQueue

Registry:
X -> version 2

Khi poll:
  entry X/version 1 -> stale, bỏ qua
  entry X/version 2 -> current, xử lý
```

Mẫu này hữu ích khi việc xóa một entry cũ khỏi heap tốn kém hoặc không thuận tiện. Đổi lại, queue có thể chứa nhiều entry stale; cần chính sách dọn dẹp hoặc giới hạn số phiên bản tồn đọng khi cập nhật liên tục.

### Ví dụ minh họa với `PriorityBlockingQueue`

Đoạn dưới đây dùng một khóa cho cập nhật registry và thêm entry, còn consumer dùng `take()` để chờ. Entry trong heap là bất biến:

```java
import java.util.Comparator;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.PriorityBlockingQueue;
import java.util.concurrent.atomic.AtomicLong;

public class VersionedScheduler {
    static final class Entry {
        final String id;
        final int priority;
        final long version;

        Entry(String id, int priority, long version) {
            this.id = id;
            this.priority = priority;
            this.version = version;
        }
    }

    private final PriorityBlockingQueue<Entry> queue =
        new PriorityBlockingQueue<>(
            11, Comparator.comparingInt(entry -> entry.priority)
                .thenComparingLong(entry -> entry.version)
        );

    private final ConcurrentHashMap<String, Long> currentVersions =
        new ConcurrentHashMap<>();

    private final AtomicLong sequence = new AtomicLong();
    private final Object updateLock = new Object();

    public void update(String id, int priority) {
        synchronized (updateLock) {
            long version = sequence.incrementAndGet();
            currentVersions.put(id, version);
            queue.offer(new Entry(id, priority, version));
        }
    }

    public Entry takeCurrent() throws InterruptedException {
        while (true) {
            Entry entry = queue.take();
            Long current = currentVersions.get(entry.id);
            if (current != null && current.longValue() == entry.version) {
                return entry;
            }
            // Entry cũ hoặc đã bị hủy: bỏ qua và tiếp tục chờ.
        }
    }
}
```

Đây là mẫu minh họa cho một scheduler đơn giản; hệ thống thực tế cần bổ sung thao tác hủy, xử lý lỗi, dọn registry, giới hạn tải và chính sách xử lý khi consumer bị interrupt. `updateLock` bảo đảm hai thao tác cập nhật cùng ID không ghi registry theo thứ tự ngược nhau. Việc kiểm tra version giúp consumer không xử lý entry cũ đã bị thay thế.

Nếu consumer lấy entry hiện hành đúng lúc một cập nhật mới đang diễn ra, ứng dụng cần định nghĩa rõ **điểm chốt**: entry đã được giao cho consumer có được xem là đang chạy và không còn thay đổi ưu tiên hay không. Version chỉ lọc entry stale còn nằm trong queue; nó không tự thu hồi công việc đã được consumer lấy ra.

## 9. Khi nào nên xây dựng heap có chỉ mục?

Chiến lược remove–mutate–add đơn giản nhưng `remove(Object)` của `PriorityQueue` cần tìm tuyến tính. Nếu hệ thống có rất nhiều phần tử và cập nhật priority liên tục, chi phí `O(n)` mỗi lần có thể trở thành nút thắt.

Một **indexed priority queue** duy trì thêm ánh xạ từ ID/handle sang vị trí của phần tử trong heap. Khi khóa thay đổi:

1. Tìm vị trí phần tử qua bảng chỉ mục.
2. Cập nhật khóa.
3. Sift-up hoặc sift-down từ vị trí đó.
4. Cập nhật chỉ mục của các phần tử bị hoán đổi.

Nếu cài đặt đúng, thao tác cập nhật có thể đạt `O(log n)` thay vì phải quét `O(n)`. Tuy nhiên, Java `PriorityQueue` tiêu chuẩn **không cung cấp handle hoặc API decrease-key/increase-key**. Muốn có đặc tính này, phải dùng một cấu trúc dữ liệu khác hoặc tự triển khai và kiểm thử đầy đủ các bất biến heap/index.

Không nên tự viết indexed heap chỉ vì một vài lần cập nhật priority. Hãy đo tải thực tế trước; với nhiều ứng dụng, entry bất biến và remove/reinsert đã đủ đơn giản và an toàn.

## 10. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Sửa trường dùng trong comparator khi phần tử còn trong queue | Heap không được sắp xếp lại; head có thể sai | Dùng khóa bất biến hoặc remove trước khi sửa rồi add lại |
| Comparator đọc cấu hình hoặc thời gian có thể thay đổi | Thứ tự thay đổi dù object không bị sửa | Chụp khóa vào entry tại thời điểm enqueue |
| Gọi `remove(task)` sau khi đã đổi khóa | Vi phạm bất biến trong lúc tìm và có thể gặp vấn đề nếu `equals` phụ thuộc khóa | Xóa khi khóa còn cũ, rồi mới sửa |
| `equals`/`hashCode` phụ thuộc priority mutable | Định danh entry thay đổi theo khóa, khó xóa đúng phần tử | Dùng ID bất biến |
| Comparator dùng phép trừ hai số nguyên | Tràn số có thể làm sai thứ tự | `Integer.compare` hoặc `Comparator.comparingInt` |
| Giả định phần tử cùng priority sẽ FIFO | `PriorityQueue` không bảo đảm ổn định khi hòa | Thêm `sequence` làm tie-breaker |
| Dùng `PriorityBlockingQueue` nhưng sửa object bên ngoài | Queue thread-safe nhưng khóa phần tử vẫn thay đổi không được heap xử lý | Entry bất biến, version hoặc khóa ngoài |
| Chỉ khóa `remove` và `offer`, không khóa toàn chuỗi | Consumer có thể xen vào giữa lúc cập nhật | Dùng cùng một khóa cho mọi thao tác liên quan |
| Dùng `poll()` để mong heap tự khôi phục sau khi đã sửa khóa | Những phần tử khác vẫn có thể nằm sai vị trí | Dựng lại heap từ các entry hiện có hoặc thay thế queue |

## 11. Checklist thiết kế và review

- **Xác định khóa:** comparator dựa trên trường nào, dữ liệu nào và có thể thay đổi trong vòng đời entry hay không?
- **Ưu tiên bất biến:** nếu có thể, lưu khóa so sánh trong trường `final` của entry.
- **Cập nhật có quy trình:** nếu buộc dùng object mutable, xóa trước khi sửa và thêm lại sau khi sửa.
- **Định danh ổn định:** `equals`/`hashCode` không nên phụ thuộc trường priority có thể thay đổi.
- **Comparator đúng hợp đồng:** không tràn số, không có tác dụng phụ, có tính nhất quán và không đọc trạng thái biến động.
- **Tie-breaker rõ ràng:** thêm sequence hoặc ID ổn định nếu nghiệp vụ yêu cầu thứ tự giữa các phần tử cùng ưu tiên.
- **Đồng bộ đầy đủ:** mọi producer, consumer và thao tác cập nhật phải tuân theo cùng quy tắc khóa khi dùng queue không thread-safe.
- **Đánh giá chi phí:** `remove(Object)` là `O(n)`; nếu cập nhật liên tục, cân nhắc lazy invalidation hoặc indexed heap.
- **Không nhầm thread-safe với mutable-safe:** `PriorityBlockingQueue` bảo vệ thao tác queue nhưng không tự phát hiện thay đổi trường của phần tử.

## 12. Bài thực hành

### Bài 1: Dự đoán lỗi

```java
class Job {
    final String id;
    int priority;

    Job(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }
}

PriorityQueue<Job> jobs = new PriorityQueue<>(
    Comparator.comparingInt(job -> job.priority)
);

Job a = new Job("A", 1);
Job b = new Job("B", 5);
jobs.offer(a);
jobs.offer(b);
a.priority = 10;
System.out.println(jobs.peek().id);
```

**Câu hỏi:** Có thể khẳng định `peek()` trả về `"B"` không?

**Đáp án:** Không. `PriorityQueue` không tự điều chỉnh heap khi `a.priority` thay đổi. Head có thể vẫn là A dù B hiện có khóa nhỏ hơn. Hãy xóa A khi priority còn là 1, cập nhật thành 10, rồi thêm lại.

### Bài 2: Chọn comparator an toàn

Cho hai số nguyên `left.priority` và `right.priority`. Cách nào tránh tràn số?

```java
// A
(left, right) -> left.priority - right.priority

// B
Comparator.comparingInt(task -> task.priority)

// C
(left, right) -> Integer.compare(left.priority, right.priority)
```

**Đáp án:** B và C. Cả hai đều so sánh theo thứ tự tăng mà không dùng phép trừ có thể tràn số. Khóa vẫn phải ổn định trong lúc entry nằm trong queue.

### Bài 3: Chọn chiến lược cập nhật

Một scheduler có 20.000 công việc, priority hiếm khi thay đổi. Chiến lược nào dễ bảo trì?

**Gợi ý:** dùng entry bất biến; khi cập nhật hiếm, xóa entry cũ và thêm entry mới. Không cần tự xây dựng indexed heap nếu chưa có bằng chứng hiệu năng yêu cầu.

### Bài 4: Cập nhật thường xuyên

Một hệ thống cập nhật priority hàng nghìn lần mỗi giây và cần tránh chi phí tìm tuyến tính.

**Gợi ý:** đo tải và cân nhắc versioned entry/lazy invalidation hoặc indexed priority queue có handle. Nếu dùng lazy invalidation, cần theo dõi số entry stale và có chiến lược dọn dẹp.

## 13. Quy tắc áp dụng trong Java hiện đại

1. Xem `PriorityQueue` là heap có thứ tự theo comparator, không phải danh sách tự động theo dõi thay đổi của đối tượng.
2. **Không sửa khóa so sánh khi phần tử đang nằm trong heap.** Ưu tiên entry bất biến.
3. Nếu cần thay đổi khóa, remove khi khóa còn cũ, mutate rồi offer lại; bảo đảm `equals` dùng định danh ổn định.
4. Khi có nhiều luồng, đồng bộ toàn bộ quy trình cập nhật và mọi thao tác liên quan, hoặc chọn mô hình entry bất biến cho queue concurrent.
5. Với cập nhật liên tục, cân nhắc version/lazy invalidation hoặc indexed heap; đánh giá chi phí và độ phức tạp trước khi triển khai.
6. Comparator phải nhất quán, không có tác dụng phụ, tránh phép trừ số nguyên và có tie-breaker khi nghiệp vụ yêu cầu thứ tự xác định.

Rủi ro cốt lõi không nằm ở bản thân `PriorityQueue`, mà ở việc **khóa so sánh thay đổi sau khi heap đã sắp xếp vị trí phần tử**. Giữ khóa bất biến hoặc cập nhật theo một quy trình rõ ràng giúp bảo toàn thứ tự ưu tiên, tránh lỗi khó tái hiện và làm scheduler dễ kiểm thử hơn.
