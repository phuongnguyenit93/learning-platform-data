# Phân biệt remove, poll, element và peek

## 1. Bốn thao tác giống nhau ở đâu, khác nhau ở đâu?

`Queue<E>` là interface trong `java.util` dùng để mô hình hóa **hàng đợi các phần tử**. Java 5 bổ sung interface `Queue` và lớp `PriorityQueue`; cả hai vẫn được sử dụng rộng rãi trong Java hiện đại để xử lý công việc theo thứ tự đến, theo mức ưu tiên hoặc để xây dựng thuật toán.

Một hàng đợi có khái niệm **head** (phần tử đầu hàng đợi). Bốn phương thức của `Queue` tác động hoặc quan sát head:

- `remove()`: **lấy ra và xóa** head; báo lỗi nếu hàng đợi rỗng.
- `poll()`: **lấy ra và xóa** head; trả `null` nếu hàng đợi rỗng.
- `element()`: **xem nhưng không xóa** head; báo lỗi nếu hàng đợi rỗng.
- `peek()`: **xem nhưng không xóa** head; trả `null` nếu hàng đợi rỗng.

Điểm khác biệt chính không phải là **phần tử nào** được truy cập, mà là **có xóa phần tử không** và **ứng xử thế nào khi rỗng**.

Bài này tập trung vào hành vi do interface `Queue` quy định và cách thể hiện nó với `PriorityQueue`. Kiến thức này còn hữu ích khi làm việc với các triển khai `Queue` khác như `ArrayDeque` và các hàng đợi đồng thời.

## 2. Bảng so sánh cần ghi nhớ

| Phương thức | Đọc head? | Xóa head? | Khi có phần tử | Khi hàng đợi rỗng |
| --- | --- | --- | --- | --- |
| `E remove()` | Có | **Có** | Trả về và xóa head | Ném `NoSuchElementException` |
| `E poll()` | Có | **Có** | Trả về và xóa head | Trả về `null` |
| `E element()` | Có | **Không** | Trả về head | Ném `NoSuchElementException` |
| `E peek()` | Có | **Không** | Trả về head | Trả về `null` |

Có thể hình dung thành hai trục lựa chọn:

```text
                         Khi hàng đợi rỗng
                         Ném ngoại lệ      Trả null
                         ---------------------------
LẤY RA và XÓA head      remove()          poll()
CHỈ XEM head            element()         peek()
```

Trong bảng, `E` là kiểu phần tử của `Queue<E>`. `NoSuchElementException` là ngoại lệ không kiểm tra (*unchecked exception*) thuộc `java.util`.

**Quy tắc lựa chọn nhanh:**

1. Cần **tiêu thụ một công việc** và hàng đợi có thể tạm thời rỗng? Ưu tiên `poll()`.
2. Cần **tiêu thụ một phần tử** và hàng đợi rỗng phải được xem là lỗi logic? `remove()` thể hiện yêu cầu đó.
3. Chỉ muốn **kiểm tra phần tử sắp được xử lý** mà không xóa? Dùng `peek()`.
4. Cần **đọc head bắt buộc phải tồn tại**, nếu không phải báo lỗi? Dùng `element()`.

`remove()` và `element()` không tự khôi phục hàng đợi khi thất bại; chúng phát tín hiệu rằng giả định “có head” không được thỏa mãn.

## 3. Ví dụ cơ bản với hàng đợi FIFO

Để nhìn rõ việc **xóa** và **không xóa**, trước hết dùng `ArrayDeque` như một hàng đợi FIFO: thêm vào cuối, lấy ra ở đầu.

```java
// File: QueueOperationsDemo.java
import java.util.ArrayDeque;
import java.util.Queue;

public class QueueOperationsDemo {
    public static void main(String[] args) {
        Queue<String> tasks = new ArrayDeque<>();
        tasks.offer("T01");
        tasks.offer("T02");
        tasks.offer("T03");

        System.out.println(tasks.peek());    // T01: chỉ xem
        System.out.println(tasks.element()); // T01: chỉ xem
        System.out.println(tasks.size());    // 3: chưa xóa gì

        System.out.println(tasks.poll());    // T01: lấy và xóa
        System.out.println(tasks.remove());  // T02: lấy và xóa
        System.out.println(tasks.peek());    // T03: phần tử còn lại

        System.out.println(tasks.poll());    // T03
        System.out.println(tasks.poll());    // null: hiện đã rỗng
        System.out.println(tasks.peek());    // null: hiện đã rỗng
    }
}
```

Diễn tiến:

| Thời điểm | Head | Số phần tử | Giải thích |
| --- | --- | ---: | --- |
| Sau ba lần `offer` | `T01` | 3 | Các phần tử theo thứ tự được thêm |
| Sau `peek()` và `element()` | `T01` | 3 | Cả hai chỉ đọc |
| Sau `poll()` | `T02` | 2 | `T01` đã bị xóa |
| Sau `remove()` | `T03` | 1 | `T02` đã bị xóa |
| Sau `poll()` cuối cùng | Không có | 0 | `T03` đã bị xóa |

Các giá trị nhận được từ `poll()` và `remove()` vẫn có thể được giữ trong biến để xử lý; **việc xóa khỏi hàng đợi không có nghĩa đối tượng bị hủy ngay lập tức**.

## 4. Quan sát riêng trường hợp hàng đợi rỗng

Với một `Queue` rỗng:

```java
// File: EmptyQueueDemo.java
import java.util.ArrayDeque;
import java.util.NoSuchElementException;
import java.util.Queue;

public class EmptyQueueDemo {
    public static void main(String[] args) {
        Queue<String> queue = new ArrayDeque<>();

        System.out.println(queue.poll()); // null
        System.out.println(queue.peek()); // null

        try {
            queue.remove();
        } catch (NoSuchElementException ex) {
            System.out.println("remove(): hàng đợi rỗng");
        }

        try {
            queue.element();
        } catch (NoSuchElementException ex) {
            System.out.println("element(): hàng đợi rỗng");
        }

        System.out.println(queue.isEmpty()); // true
    }
}
```

Điểm dễ nhầm: `remove()` **không trả `null`** khi không có phần tử, còn `element()` **không xóa phần tử** khi hàng đợi không rỗng.

### Dùng `poll()` để xử lý đến khi hết việc

```java
Queue<String> queue = new ArrayDeque<>();
queue.offer("job-A");
queue.offer("job-B");

String job;
while ((job = queue.poll()) != null) {
    System.out.println("Xử lý " + job);
}
```

Vòng lặp này tiện lợi khi hàng đợi **không chứa `null`**. `ArrayDeque` và `PriorityQueue` đều không cho thêm phần tử `null`, nên `null` từ `poll()` là dấu hiệu hàng đợi đã rỗng đối với hai lớp đó.

Tuy nhiên, hợp đồng `Queue` có một số triển khai có thể cho phép `null` (ví dụ `LinkedList`). Nếu phần tử `null` được phép tồn tại, kết quả `poll() == null` có thể bị hiểu nhầm là hết dữ liệu. Tốt nhất **tránh lưu `null` vào queue**, hoặc chọn cấu trúc/hợp đồng biểu diễn sự vắng mặt tường minh.

Không cần viết `while (!queue.isEmpty()) { queue.remove(); }` chỉ để tránh ngoại lệ khi hết việc. Khi hàng đợi có thể được nhiều luồng truy cập, thao tác “kiểm tra rồi lấy” còn có thể không nhất quán giữa hai bước; nên chọn API phù hợp với ngữ nghĩa xử lý.

## 5. Phân biệt `remove()` và `remove(Object)`

Java có **hai phương thức khác tên chữ ký nhưng cùng tên `remove`** rất dễ nhầm:

| Lời gọi | Nguồn API | Tác dụng | Kết quả |
| --- | --- | --- | --- |
| `queue.remove()` | `Queue<E>` | Lấy và xóa **head** | Phần tử `E`; lỗi nếu rỗng |
| `queue.remove(value)` | Kế thừa từ `Collection<E>` | Xóa **một phần tử bằng với `value`** nếu tìm thấy | `boolean`: `true` nếu đã xóa |

Ví dụ:

```java
import java.util.ArrayDeque;
import java.util.Queue;

public class RemoveOverloadDemo {
    public static void main(String[] args) {
        Queue<String> queue = new ArrayDeque<>();
        queue.offer("A");
        queue.offer("B");
        queue.offer("C");

        System.out.println(queue.remove("B")); // true: xóa B dù B không là head
        System.out.println(queue.peek());      // A
        System.out.println(queue.remove());    // A: xóa head
        System.out.println(queue.remove("Z")); // false: không tìm thấy Z
        System.out.println(queue.poll());      // C
    }
}
```

`remove("B")` không phải phiên bản “xóa head với tham số” mà là thao tác **tìm phần tử phù hợp để xóa**. Trường hợp có nhiều phần tử bằng nhau, `remove(Object)` xóa một lần xuất hiện phù hợp.

Trong `PriorityQueue`, `remove(Object)` có thể cần tìm kiếm phần tử trong cấu trúc heap, nên không có cùng chi phí với thao tác xóa head; phần hiệu năng bên dưới sẽ làm rõ.

Đặc biệt khi `E` là `Integer`, `queue.remove(5)` trên `Queue<Integer>` là lời gọi `remove(Object)` sau autoboxing, **không phải xóa phần tử ở chỉ số 5**. `Queue` không phải `List`, nên không có khái niệm chỉ số phần tử cho `remove(int index)`.

## 6. Head của `PriorityQueue` được xác định thế nào?

`PriorityQueue<E>` là một triển khai `Queue` dựa trên **priority heap**. Nó không mặc định là FIFO: head là phần tử có **giá trị nhỏ nhất theo thứ tự tự nhiên** hoặc đứng **đầu theo `Comparator`** được cung cấp.

Ví dụ với số nguyên:

```java
// File: PriorityQueueHeadDemo.java
import java.util.PriorityQueue;
import java.util.Queue;

public class PriorityQueueHeadDemo {
    public static void main(String[] args) {
        Queue<Integer> priorities = new PriorityQueue<>();

        priorities.offer(40);
        priorities.offer(10);
        priorities.offer(30);
        priorities.offer(20);

        System.out.println(priorities.peek());    // 10
        System.out.println(priorities.element()); // 10
        System.out.println(priorities.poll());    // 10
        System.out.println(priorities.remove());  // 20
        System.out.println(priorities.peek());    // 30
    }
}
```

Dù `40` được thêm vào trước, phần tử đầu tiên lấy ra là `10`. **Bốn phương thức vẫn giữ nguyên hợp đồng về xóa và xử lý rỗng**, nhưng “head” bây giờ được xác định theo **độ ưu tiên**, không theo thời điểm thêm.

Trong `PriorityQueue` mặc định:

- Với `Integer`, giá trị nhỏ hơn được lấy trước (min-priority queue).
- Với `String`, thứ tự tự nhiên của chuỗi quyết định head, không phải thứ tự chèn.
- Với đối tượng nghiệp vụ, cần cung cấp `Comparator` hoặc phần tử phải có thứ tự tự nhiên hợp lệ (`Comparable`). Nếu không thể so sánh phần tử, việc thêm vào có thể gây `ClassCastException`.

### Thay đổi thứ tự bằng `Comparator`

```java
import java.util.Collections;
import java.util.PriorityQueue;
import java.util.Queue;

Queue<Integer> highestFirst =
        new PriorityQueue<>(Collections.reverseOrder());

highestFirst.offer(10);
highestFirst.offer(30);
highestFirst.offer(20);

System.out.println(highestFirst.peek());   // 30
System.out.println(highestFirst.poll());   // 30
System.out.println(highestFirst.remove()); // 20
```

`Collections.reverseOrder()` đảo thứ tự tự nhiên, giúp số lớn được xử lý trước. Với nghiệp vụ, hãy xác định rõ “ưu tiên cao” có tương ứng số lớn hay số nhỏ và thiết kế comparator nhất quán.

## 7. `peek` không giống “đọc phần tử đầu theo thứ tự chèn”

Điểm này đặc biệt quan trọng với `PriorityQueue`:

```java
Queue<String> fifo = new ArrayDeque<>();
fifo.offer("B");
fifo.offer("A");
System.out.println(fifo.peek()); // B: phần tử đến trước

Queue<String> priority = new PriorityQueue<>();
priority.offer("B");
priority.offer("A");
System.out.println(priority.peek()); // A: phần tử nhỏ hơn theo thứ tự tự nhiên
```

Cả hai đều triển khai `Queue`, cả hai đều hỗ trợ bốn phương thức của bài, nhưng **chiến lược chọn head khác nhau**.

Ngoài ra:

- `PriorityQueue` **không bảo đảm thứ tự duyệt bằng iterator là thứ tự ưu tiên**.
- In trực tiếp đối tượng `PriorityQueue` không phải cách đáng tin để xác minh “nếu xử lý liên tục thì thứ tự sẽ là gì”.
- Muốn quan sát thứ tự xử lý, hãy `poll()` liên tiếp trên **một bản sao** nếu cần giữ nguyên queue gốc.

```java
PriorityQueue<Integer> original = new PriorityQueue<>();
original.offer(30);
original.offer(10);
original.offer(20);

PriorityQueue<Integer> snapshot = new PriorityQueue<>(original);

Integer value;
while ((value = snapshot.poll()) != null) {
    System.out.println(value);
}
// 10
// 20
// 30
// original vẫn còn 3 phần tử
```

Đoạn trên mô tả thứ tự `poll` theo comparator, không phải thứ tự `Iterator`. Khi nhiều phần tử có **cùng độ ưu tiên**, `PriorityQueue` không đảm bảo phần tử nào trong nhóm đồng hạng được chọn trước.

## 8. Minh họa bốn thao tác trên cùng một `PriorityQueue`

Giả sử hàng đợi ưu tiên đang chứa các giá trị `[50, 20, 40]`. Không cần biết heap nằm trong mảng nội bộ ra sao; chỉ cần quan sát head theo thứ tự tự nhiên.

| Thao tác | Kết quả trả về | Head sau thao tác | Tập phần tử còn lại |
| --- | --- | --- | --- |
| Ban đầu | — | `20` | `{20, 40, 50}` |
| `peek()` | `20` | `20` | `{20, 40, 50}` |
| `element()` | `20` | `20` | `{20, 40, 50}` |
| `remove()` | `20` | `40` | `{40, 50}` |
| `poll()` | `40` | `50` | `{50}` |
| `poll()` | `50` | Không có | `{}` |
| `poll()` | `null` | Không có | `{}` |
| `peek()` | `null` | Không có | `{}` |
| `remove()` | Ném `NoSuchElementException` | Không có | `{}` |
| `element()` | Ném `NoSuchElementException` | Không có | `{}` |

Dấu ngoặc nhọn trong bảng biểu diễn **tập các phần tử còn lại** để dễ theo dõi, **không phải thứ tự nội bộ của heap**. Trên các phần tử đồng hạng, thứ tự chọn có thể không được cam kết.

## 9. Độ phức tạp của các thao tác trong `PriorityQueue`

`PriorityQueue` thường được triển khai bằng **binary heap**. Trong thư viện chuẩn Java, các chi phí thao tác đáng nhớ:

| Phương thức | Chi phí thời gian điển hình trong `PriorityQueue` | Vì sao |
| --- | --- | --- |
| `peek()` | `O(1)` | Quan sát phần tử đầu heap |
| `element()` | `O(1)` | Quan sát head, chỉ khác xử lý rỗng |
| `poll()` | `O(log n)` | Bỏ head và khôi phục tính chất heap |
| `remove()` | `O(log n)` | Bỏ head và khôi phục tính chất heap |
| `remove(Object)` | `O(n)` | Cần tìm phần tử tương ứng trong heap |
| `offer(value)` | `O(log n)` | Chèn phần tử và điều chỉnh heap |
| `contains(value)` | `O(n)` | Phải tìm phần tử trong cấu trúc không tối ưu cho tìm kiếm bất kỳ |

Ở đây `n` là số phần tử của queue. Những độ phức tạp này giúp hiểu **lý do lựa chọn thao tác**, không phải cam kết về thời gian chạy thực tế theo đơn vị mili giây.

Ví dụ, nếu liên tục xử lý phần tử ưu tiên cao nhất, `poll()` là thao tác phù hợp. Nếu thường xuyên cần xóa một công việc bất kỳ theo ID, `remove(Object)` có thể tốn công tìm kiếm; cần đánh giá xem có nên kết hợp thêm cấu trúc tra cứu theo ID hoặc dùng kiến trúc quản lý công việc khác.

Độ phức tạp trên áp dụng cho **`PriorityQueue`**, không mặc nhiên áp dụng cho tất cả triển khai `Queue`. Với `ArrayDeque`, các thao tác ở hai đầu có đặc tính chi phí khác.

## 10. Ví dụ ứng dụng: xử lý công việc theo độ ưu tiên

Ví dụ sau gói bốn thao tác vào một quy trình nhỏ, có **quy tắc xử lý khi rỗng** và có thứ tự ổn định giữa những công việc cùng mức ưu tiên bằng một số thứ tự riêng.

```java
// File: PriorityTaskDemo.java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class PriorityTaskDemo {
    private static final class Task {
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
        // Số priority nhỏ hơn được xử lý trước;
        // nếu bằng nhau thì sequence nhỏ hơn được xử lý trước.
        Comparator<Task> ordering =
                Comparator.comparingInt((Task task) -> task.priority)
                          .thenComparingLong(task -> task.sequence);

        Queue<Task> tasks = new PriorityQueue<>(ordering);
        tasks.offer(new Task("normal-A", 5, 1));
        tasks.offer(new Task("urgent-A", 1, 2));
        tasks.offer(new Task("urgent-B", 1, 3));

        Task next = tasks.peek(); // Xem trước, không xóa
        System.out.println("Sắp xử lý: " + next.id); // urgent-A

        Task required = tasks.element(); // Bắt buộc phải có head
        System.out.println("Đang chờ: " + required.id); // urgent-A

        Task task;
        while ((task = tasks.poll()) != null) {
            System.out.println("Xử lý: " + task.id);
        }
        // Xử lý: urgent-A
        // Xử lý: urgent-B
        // Xử lý: normal-A

        System.out.println(tasks.peek()); // null
        // tasks.remove(); // NoSuchElementException
    }
}
```

Ví dụ sử dụng `Comparator.comparingInt` và `thenComparingLong` của **Java 8+**, kết hợp với `Queue` và `PriorityQueue` đã có từ Java 5. Đây là cách diễn đạt comparator gọn, vẫn phù hợp trong Java hiện đại.

Những điểm thiết kế đáng chú ý:

1. **`peek()`** dành cho nhu cầu xem trước công việc mà không lấy nó ra.
2. **`element()`** cho biết có ít nhất một công việc phải tồn tại ở thời điểm truy vấn; không xóa nó.
3. **`poll()`** dành cho vòng lặp tiêu thụ công việc và tự dừng khi rỗng.
4. **`remove()`** sẽ phù hợp nếu xử lý hàng đợi rỗng được coi là lỗi cần báo ngay.
5. Thêm `sequence` làm tiêu chí phụ giúp các công việc đồng hạng có **thứ tự xác định**. Bản thân `PriorityQueue` không cam kết FIFO giữa các công việc cùng ưu tiên.

Mã minh họa chạy trong **một luồng**. Nếu nhiều luồng có thể thêm hoặc lấy công việc cùng lúc, hãy chọn một cấu trúc đồng thời thích hợp thay vì chia sẻ trực tiếp `PriorityQueue` mutable mà không đồng bộ.

## 11. Các lưu ý về `null`, comparator và truy cập đồng thời

### 11.1. `null` và dấu hiệu hàng đợi rỗng

`PriorityQueue` **không chứa được phần tử `null`**. Vì vậy:

```java
Queue<Integer> queue = new PriorityQueue<>();
System.out.println(queue.poll()); // null: rỗng
System.out.println(queue.peek()); // null: rỗng

// queue.offer(null); // Ném NullPointerException
```

Không dùng `null` như một “công việc chờ xử lý” trong `PriorityQueue`. Nếu `null` có ý nghĩa nghiệp vụ, hãy mô hình hóa nó thành một trạng thái hoặc loại đối tượng có tên rõ ràng thay vì cố nhét vào hàng đợi.

### 11.2. Comparator phải nhất quán trong thời gian phần tử nằm trong queue

Nếu comparator dùng thuộc tính **có thể thay đổi** như `priority` của `Task`, sửa `priority` sau khi chèn sẽ không làm heap tự tổ chức lại. Kết quả `peek()` hoặc `poll()` có thể không còn tương ứng với ưu tiên mới mà ứng dụng mong đợi.

Cách an toàn thường là:

- Để thuộc tính quyết định thứ tự **bất biến** trong thời gian phần tử nằm trong queue.
- Khi cần đổi ưu tiên, áp dụng chính sách **xóa rồi thêm lại** phù hợp hoặc dùng một thiết kế hàng đợi có quản lý cập nhật riêng.
- Đừng quên `remove(Object)` có thể mất `O(n)` khi tìm phần tử cần cập nhật.

Ngoài ra, comparator phải tuân thủ các quy tắc so sánh nhất quán; nếu không, ý nghĩa “head ưu tiên cao nhất” trở nên khó dự đoán.

### 11.3. `PriorityQueue` không phải hàng đợi đồng thời

`PriorityQueue` **không thread-safe**. Không nên coi `if (!queue.isEmpty()) queue.remove()` là thao tác nguyên tử để tránh lỗi rỗng; giữa bước kiểm tra và bước xóa, một luồng khác có thể đã làm thay đổi queue.

Khi có nhiều luồng sản xuất/tiêu thụ công việc, `PriorityBlockingQueue` trong `java.util.concurrent` là một lựa chọn cho hàng đợi ưu tiên đồng thời:

- `poll()` vẫn là thao tác **không chờ** và trả `null` nếu hiện rỗng.
- `take()` chờ cho đến khi có phần tử; đây là phương thức của `BlockingQueue`, không phải một trong bốn phương thức đang so sánh.
- Cần lưu ý giới hạn tài nguyên: `PriorityBlockingQueue` là hàng đợi có khả năng mở rộng, không cung cấp giới hạn dung lượng cưỡng chế kiểu bounded queue.

Không chuyển sang `PriorityBlockingQueue` chỉ để “giải quyết” việc xác định thứ tự giữa các tác vụ đồng hạng: vẫn cần comparator có tiêu chí phụ nếu thứ tự đồng hạng quan trọng.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Cho rằng `remove()` trả `null` khi rỗng | `NoSuchElementException` không được dự tính | Dùng `poll()` khi rỗng là tình huống bình thường |
| Cho rằng `element()` lấy và xóa head | Hàng đợi không được tiêu thụ, có thể xử lý lặp | Dùng `poll()` hoặc `remove()` để xóa |
| Cho rằng `peek()` luôn trả phần tử đầu tiên được thêm | Sai với `PriorityQueue` | Hiểu head theo comparator |
| Nhầm `remove(Object)` với `remove()` | Xóa phần tử theo giá trị thay vì head | Kiểm tra danh sách đối số và kiểu trả về |
| Gọi `poll()` rồi tiếp tục làm việc với kết quả mà không kiểm tra | `NullPointerException` khi queue rỗng | Kiểm tra kết quả `null` hoặc dùng hợp đồng fail-fast |
| Coi iterator của `PriorityQueue` là danh sách đã sắp xếp | Xuất kết quả sai thứ tự ưu tiên | `poll()` trên bản sao hoặc sắp xếp snapshot theo comparator |
| Trông chờ thứ tự FIFO giữa phần tử đồng hạng | Kết quả không xác định theo thời điểm đến | Bổ sung tiêu chí `sequence` trong comparator |
| Sửa trường tham gia comparator sau khi thêm phần tử | Heap không tự cập nhật theo ưu tiên mới | Giữ khóa ưu tiên bất biến hoặc quản lý việc cập nhật |
| Gọi `offer(null)` với `PriorityQueue` | `NullPointerException` | Biểu diễn tình trạng thiếu dữ liệu ngoài queue |
| Chia sẻ `PriorityQueue` giữa nhiều luồng không đồng bộ | Tranh chấp dữ liệu, trạng thái không nhất quán | Dùng đồng bộ phù hợp hoặc `PriorityBlockingQueue` |

## 13. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập 1 — Điền kết quả:** Một `PriorityQueue<Integer>` lần lượt `offer(8)`, `offer(2)`, `offer(5)`. Dự đoán kết quả của `peek()`, `element()`, `poll()`, `remove()`, `peek()`, rồi `poll()` và `poll()` thêm lần nữa. Hãy ghi số phần tử còn lại sau mỗi thao tác.

**Đáp án gợi ý:** Hai phép xem đầu tiên trả `2` nhưng không xóa; `poll()` trả `2`; `remove()` trả `5`; `peek()` trả `8`; `poll()` trả `8`; lần `poll()` cuối trả `null`.

**Bài tập 2 — Thao tác trên queue rỗng:** Tạo một `PriorityQueue<String>` rỗng. Lần lượt gọi `poll()`, `peek()`, `remove()`, `element()` trong các khối `try/catch` thích hợp. Giải thích rõ phương thức nào trả giá trị, phương thức nào ném `NoSuchElementException`.

**Bài tập 3 — Phân biệt overload:** Tạo `Queue<Integer>` chứa `10`, `20`, `30`. So sánh `remove()` và `remove(Integer.valueOf(20))`. Phương thức nào xóa head, phương thức nào tìm theo giá trị, kiểu trả về của mỗi phương thức là gì?

**Bài tập 4 — Ưu tiên và thứ tự đồng hạng:** Xây dựng lớp `Job` có `id`, `priority`, `sequence`; tạo comparator ưu tiên `priority` nhỏ trước rồi `sequence` nhỏ trước. Chứng minh `poll()` trả các `Job` đồng hạng theo thứ tự đã quy định.

**Bài tập 5 — Đọc mã lỗi:** Một ứng dụng dùng `peek()` để đọc công việc rồi gọi lại `peek()` trong vòng lặp mà không bao giờ `poll()`. Điều gì có thể xảy ra? Sửa thành một vòng lặp xử lý đến khi queue rỗng.

### Câu hỏi ôn tập nhanh

1. Trong bốn phương thức, hai phương thức nào **không làm thay đổi** queue?
2. Phương thức nào nên dùng nếu **queue có thể rỗng và đó không phải lỗi**?
3. `remove()` khác `remove(Object)` ở tham số, ý nghĩa và kiểu trả về thế nào?
4. Vì sao `peek()` của `PriorityQueue` không đồng nghĩa “phần tử được thêm đầu tiên”?
5. Có thể kiểm tra thứ tự ưu tiên bằng cách duyệt iterator của `PriorityQueue` không? Nếu không, nên làm gì?

## 14. Ghi nhớ

- `remove()` và `poll()` đều **lấy ra rồi xóa head**; `element()` và `peek()` đều **chỉ xem head**.
- Khi rỗng: **`remove()`/`element()` ném `NoSuchElementException`**, còn **`poll()`/`peek()` trả `null`**.
- `remove(Object)` là một overload khác: tìm và xóa một phần tử bằng giá trị truyền vào, trả `boolean`; **không phải** thao tác xóa head.
- Với `PriorityQueue`, head là phần tử đứng đầu theo thứ tự tự nhiên hoặc comparator, **không nhất thiết là phần tử được chèn trước**.
- `PriorityQueue` không bảo đảm iterator duyệt theo thứ tự ưu tiên, không chứa `null`, không tự đồng bộ; các phần tử đồng hạng không có FIFO mặc định.
- Chọn `poll()` cho vòng lặp tiêu thụ có thể hết việc, `peek()` để xem trước, và hai phương thức ném ngoại lệ khi **sự vắng mặt của head thực sự là lỗi**.

