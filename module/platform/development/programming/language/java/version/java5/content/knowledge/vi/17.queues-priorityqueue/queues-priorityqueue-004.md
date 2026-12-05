# Quy tắc `null` trong các triển khai `Queue`

## 1. Vì sao `null` là vấn đề quan trọng với hàng đợi?

`Queue<E>` thuộc Java Collections Framework từ Java 5 và vẫn là giao diện quan trọng trong Java hiện đại: hàng đợi FIFO, hàng đợi ưu tiên, xử lý tác vụ bất đồng bộ và mô hình producer–consumer. Một điểm khác biệt dễ gây lỗi so với nhiều cấu trúc dữ liệu khác là **`null` được dùng làm tín hiệu đặc biệt bởi các phương thức đọc hàng đợi**.

Cụ thể, `poll()` và `peek()` trả về `null` khi hàng đợi rỗng. Nếu một triển khai lại cho phép **lưu phần tử `null`**, giá trị trả về `null` có thể mang hai ý nghĩa: “không có phần tử” hoặc “phần tử ở đầu chính là `null`”.

Tài liệu API `Queue` nêu rõ: phần lớn triển khai không chấp nhận `null`, nhưng một số triển khai như `LinkedList` cho phép; ngay cả khi được phép, người dùng **không nên chèn `null` vào `Queue`**. Quy tắc này vẫn có ý nghĩa đầy đủ với Java mới, không phải kiến thức chỉ dành cho phiên bản Java 5.

Sau bài này, bạn sẽ:

1. Hiểu quy ước `null` của `poll()`, `peek()`, `remove()` và `element()`.
2. Phân biệt các triển khai cho phép và từ chối phần tử `null`.
3. Giải thích tại sao `PriorityQueue`, `ArrayDeque`, `BlockingQueue` và hàng đợi đồng thời không nhận `null`.
4. Nhận diện cách xử lý sai với `LinkedList` và rủi ro của việc kiểm tra `isEmpty()` trong nhiều luồng.
5. Thiết kế API và thông điệp kết thúc xử lý sao cho không phải dùng `null` như một phần tử.

## 2. Quy ước của giao diện `Queue<E>`

Giao diện `Queue` không buộc **mọi** lớp triển khai phải cấm `null`. Tuy nhiên, giao diện quy định rõ những phương thức dùng giá trị đặc biệt khi hàng đợi trống.

| Nhóm thao tác | Phương thức trả giá trị đặc biệt | Phương thức báo lỗi bằng exception | Khi hàng đợi rỗng |
| --- | --- | --- | --- |
| Lấy và xóa phần tử đầu | `poll()` | `remove()` | `poll() == null`; `remove()` ném `NoSuchElementException` |
| Xem phần tử đầu, không xóa | `peek()` | `element()` | `peek() == null`; `element()` ném `NoSuchElementException` |
| Chèn phần tử | `offer(e)` | `add(e)` | Việc chèn phụ thuộc sức chứa và quy tắc của triển khai |

Với thao tác chèn, `offer(e)` có thể trả về `false` khi bị từ chối do giới hạn dung lượng; `add(e)` có thể ném `IllegalStateException` nếu không thể chèn ngay vì hàng đợi đầy. **Điều này không có nghĩa `offer(null)` phải trả về `false`**: trong các triển khai cấm `null`, lời gọi này thường ném `NullPointerException`.

Ví dụ với hàng đợi không nhận `null`:

```java
import java.util.ArrayDeque;
import java.util.Queue;

public class QueueEmptyDemo {
    public static void main(String[] args) {
        Queue<String> queue = new ArrayDeque<>();

        System.out.println(queue.poll()); // null: queue rỗng
        System.out.println(queue.peek()); // null: queue rỗng

        queue.offer("A");
        queue.offer("B");

        System.out.println(queue.peek()); // A: không xóa
        System.out.println(queue.poll()); // A: xóa A
        System.out.println(queue.poll()); // B: xóa B
        System.out.println(queue.poll()); // null: đã rỗng
    }
}
```

Ở ví dụ này, `null` từ `poll()` thực sự có nghĩa **không còn phần tử tại thời điểm gọi**, vì `ArrayDeque` không chứa phần tử `null`.

### 2.1. Hai cặp phương thức không hoàn toàn hoán đổi được

```java
import java.util.ArrayDeque;
import java.util.NoSuchElementException;
import java.util.Queue;

Queue<String> queue = new ArrayDeque<>();

System.out.println(queue.peek() == null); // true
System.out.println(queue.poll() == null); // true

try {
    queue.element();
} catch (NoSuchElementException ex) {
    System.out.println("Không có phần tử đầu");
}

try {
    queue.remove();
} catch (NoSuchElementException ex) {
    System.out.println("Không thể lấy phần tử từ queue rỗng");
}
```

Đây là các câu lệnh minh họa **đặt trong một phương thức**. `element()` và `remove()` báo lỗi khi rỗng, nhưng việc chúng có thể trả về `null` khi **thật sự có phần tử `null`** phụ thuộc triển khai. Không diễn giải `remove()` hoặc `element()` là những phương thức “luôn trả giá trị khác `null`”.

## 3. Quy tắc `null` của những triển khai phổ biến

| Triển khai | Có cho phép chèn phần tử `null`? | Đặc điểm liên quan |
| --- | --- | --- |
| `LinkedList<E>` | **Có** | Có thể đóng vai trò `List` và `Deque`/`Queue`; `poll()`/`peek()` trở nên mơ hồ nếu đầu hàng đợi là `null` |
| `ArrayDeque<E>` | **Không** | Hàng đợi hai đầu dựa trên mảng; `offer(null)`/`add(null)` ném `NullPointerException` |
| `PriorityQueue<E>` | **Không** | Hàng đợi theo thứ tự ưu tiên; từ chối `null` ngay cả khi có `Comparator` xử lý `null` |
| `ConcurrentLinkedQueue<E>` | **Không** | Hàng đợi FIFO không khóa, hỗ trợ nhiều luồng; dùng `null` làm tín hiệu rỗng |
| `ArrayBlockingQueue<E>` | **Không** | Hàng đợi chặn có dung lượng cố định; `null` không phải thông điệp hợp lệ |
| `LinkedBlockingQueue<E>` | **Không** | Hàng đợi chặn dạng nút liên kết; `put(null)` và `offer(null)` bị từ chối |
| `PriorityBlockingQueue<E>` | **Không** | Hàng đợi ưu tiên có thao tác chặn khi lấy phần tử; `null` bị cấm |
| `SynchronousQueue<E>` | **Không** | Chuyển giao trực tiếp giữa các luồng, không giữ phần tử trong một vùng đệm |
| `LinkedTransferQueue<E>` / `LinkedBlockingDeque<E>` | **Không** | Các cấu trúc đồng thời cũng duy trì quy ước không dùng phần tử `null` |

Điều cần nhớ là **khai báo biến kiểu `Queue<T>` chưa đủ để biết có chấp nhận `null` hay không**:

```java
Queue<String> first = new java.util.LinkedList<>();
Queue<String> second = new java.util.ArrayDeque<>();

first.offer(null);  // Hợp lệ với LinkedList
// second.offer(null); // Ném NullPointerException
```

Khi thiết kế phương thức nhận `Queue<E>`, không nên phụ thuộc vào một đặc điểm chỉ đúng với `LinkedList`. Một hợp đồng **“không chứa `null`”** cho các phần tử của queue giúp mã làm việc ổn định với nhiều triển khai khác nhau.

## 4. `LinkedList`: cho phép `null` nhưng dễ nhầm hàng đợi rỗng

`LinkedList` triển khai cả `List` và `Deque`. Trong vai trò danh sách, việc chứa `null` có thể là điều người dùng mong muốn. Nhưng khi coi nó là `Queue`, chính điều này tạo ra khác biệt với phần lớn triển khai hàng đợi.

```java
import java.util.LinkedList;
import java.util.Queue;

public class LinkedListNullDemo {
    public static void main(String[] args) {
        Queue<String> queue = new LinkedList<>();

        queue.offer(null);
        queue.offer("ready");

        System.out.println(queue.size());   // 2
        System.out.println(queue.isEmpty()); // false
        System.out.println(queue.peek());    // null: phần tử đầu là null
        System.out.println(queue.size());    // 2: peek không xóa

        System.out.println(queue.poll());    // null: ĐÃ xóa phần tử đầu
        System.out.println(queue.isEmpty()); // false: vẫn còn "ready"
        System.out.println(queue.poll());    // ready
        System.out.println(queue.poll());    // null: LẦN NÀY queue rỗng
    }
}
```

Hai lời gọi `poll()` đều trả `null` nhưng mang ý nghĩa khác nhau:

1. Lần đầu: queue **không rỗng**, đầu hàng đợi là một phần tử `null`; `poll()` xóa phần tử đó.
2. Lần cuối: queue **đã rỗng**, nên `poll()` trả `null` theo giao diện.

Tương tự, `peek() == null` không đủ để kết luận một `LinkedList` được phép chứa `null` đang rỗng.

### 4.1. `element()` và `remove()` có giải quyết được việc phân biệt?

Với `LinkedList`:

```java
Queue<String> queue = new LinkedList<>();
queue.offer(null);

System.out.println(queue.element()); // null: có phần tử ở đầu
System.out.println(queue.remove());  // null: lấy và xóa phần tử đầu

// queue.element(); // NoSuchElementException: hiện đã rỗng
// queue.remove();  // NoSuchElementException: hiện đã rỗng
```

Hai phương thức này **phân biệt được hàng đợi rỗng bằng exception**, chứ không bảo đảm phần tử lấy ra khác `null`. Có thể dùng `remove()` trong mã biết chắc một queue có phần tử, nhưng cách tốt nhất vẫn là **không đưa `null` vào hàng đợi ngay từ đầu**.

Lưu ý thêm về tên phương thức: `queue.remove()` (không có đối số) xóa **đầu queue**; `queue.remove(null)` gọi overload `remove(Object)` để tìm và xóa một phần tử có giá trị `null` nếu có. Hai thao tác không có cùng hợp đồng.

### 4.2. Không dùng kiểm tra `isEmpty()` rồi `remove()` làm cách đồng bộ

Đối với queue được dùng trong **một luồng**, kiểm tra `isEmpty()` có thể cho biết tại thời điểm quan sát nó đang rỗng hay không. Nhưng trong ứng dụng nhiều luồng, chuỗi thao tác sau không tự trở thành nguyên tử:

```java
if (!queue.isEmpty()) {
    String item = queue.remove(); // trạng thái có thể đã thay đổi
}
```

Một luồng khác có thể lấy phần tử giữa lúc kiểm tra và lúc gọi `remove()`, dẫn đến `NoSuchElementException` hoặc một kết quả khác mong đợi. Bản thân `LinkedList` cũng **không thread-safe** cho thao tác sửa đồng thời không được đồng bộ hóa.

Với hàng đợi đa luồng, hãy dùng cấu trúc đồng thời phù hợp và quy ước **không lưu `null`**; khi đó `poll() == null` có ý nghĩa ổn định về kết quả của *lần lấy hiện tại*. Tuy nhiên, điều đó **không có nghĩa sẽ không có phần tử nào xuất hiện trong tương lai**.

## 5. `PriorityQueue`: luôn từ chối `null`

`PriorityQueue` sử dụng heap và trả về phần tử nhỏ nhất theo thứ tự tự nhiên hoặc theo `Comparator` đã cấu hình. Mọi phần tử tham gia vào thứ tự ưu tiên phải tuân theo hợp đồng của queue, trong đó **`null` không phải phần tử hợp lệ**.

```java
import java.util.PriorityQueue;
import java.util.Queue;

public class PriorityQueueNullDemo {
    public static void main(String[] args) {
        Queue<Integer> priority = new PriorityQueue<>();
        priority.offer(30);
        priority.offer(10);
        priority.offer(20);

        System.out.println(priority.peek()); // 10
        System.out.println(priority.poll()); // 10
        System.out.println(priority.poll()); // 20
        System.out.println(priority.poll()); // 30
        System.out.println(priority.poll()); // null: rỗng

        try {
            priority.offer(null);
        } catch (NullPointerException expected) {
            System.out.println("PriorityQueue không nhận null");
        }
    }
}
```

`PriorityQueue.offer(null)` và `PriorityQueue.add(null)` ném `NullPointerException`. Khi queue rỗng, `peek()` và `poll()` vẫn trả `null`; điều đó **không mâu thuẫn** với quy tắc không nhận phần tử `null`.

### 5.1. `Comparator.nullsFirst` không làm `PriorityQueue` chấp nhận `null`

`Comparator.nullsFirst(...)` và `Comparator.nullsLast(...)` là những API hiện đại, hữu ích khi **so sánh dữ liệu có thể `null`** trong bối cảnh khác. Nhưng chúng **không thể ghi đè hợp đồng cấm phần tử `null` của `PriorityQueue`**.

```java
import java.util.Comparator;
import java.util.PriorityQueue;

PriorityQueue<String> queue = new PriorityQueue<>(
        Comparator.nullsFirst(Comparator.naturalOrder()));

queue.offer("A");  // Hợp lệ
// queue.offer(null); // Vẫn ném NullPointerException
```

Đoạn code trên là các câu lệnh minh họa trong một phương thức. Quy tắc không cho phép phần tử `null` thuộc **bản thân cấu trúc hàng đợi**; không phụ thuộc việc `Comparator` có thể so sánh `null` hay không.

Ngoài ra, `PriorityQueue` không bảo đảm iterator duyệt theo thứ tự ưu tiên. Điều đó là một đặc tính riêng của cách triển khai, không liên quan đến quy tắc `null`; nếu cần xử lý theo mức ưu tiên, hãy lấy phần tử bằng `poll()` thay vì mặc định vòng `for-each` là có thứ tự.

## 6. `ArrayDeque`: lựa chọn hàng đợi hai đầu không nhận `null`

`ArrayDeque` triển khai `Deque`, đồng thời có thể được dùng như `Queue` FIFO hoặc stack LIFO. Nó **không chấp nhận phần tử `null`**, nên các phương thức trả `null` khi rỗng có ý nghĩa rõ ràng.

```java
import java.util.ArrayDeque;
import java.util.Deque;

Deque<String> deque = new ArrayDeque<>();
deque.offerLast("A");
deque.offerLast("B");

System.out.println(deque.pollFirst()); // A
System.out.println(deque.pollFirst()); // B
System.out.println(deque.pollFirst()); // null: rỗng

// deque.offerFirst(null); // NullPointerException
// deque.offerLast(null);  // NullPointerException
```

Các cặp `offerFirst`/`pollFirst`, `offerLast`/`pollLast` đều tuân theo quy tắc này. Với `LinkedList` được dùng như `Deque`, thao tác tương tự có thể chứa `null`, nên **giao diện `Deque` tự nó cũng không đảm bảo cấm `null`**. Cần kiểm tra hợp đồng cụ thể của triển khai.

Trong xử lý đơn luồng, khi không cần tìm phần tử theo mức ưu tiên mà chỉ cần thêm/lấy ở hai đầu hoặc FIFO, `ArrayDeque` thường là một lựa chọn phù hợp. Nếu có nhiều luồng sửa đồng thời, cần chọn cấu trúc đồng thời hoặc cơ chế đồng bộ khác.

## 7. Hàng đợi đồng thời và `BlockingQueue`: `null` là tín hiệu điều khiển, không phải dữ liệu

Các hàng đợi trong `java.util.concurrent` thường chủ động **cấm phần tử `null`**, nhờ vậy có thể dùng `null` làm tín hiệu kết quả cho phương thức không chặn và các trường hợp hết thời gian chờ.

### 7.1. `ConcurrentLinkedQueue`

```java
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

Queue<String> events = new ConcurrentLinkedQueue<>();
events.offer("event-1");

System.out.println(events.poll()); // event-1
System.out.println(events.poll()); // null: hiện không có phần tử

// events.offer(null); // Ném NullPointerException
```

`ConcurrentLinkedQueue` là hàng đợi FIFO thread-safe, không chặn. `poll()` trả `null` nếu tại thời điểm đó không lấy được phần tử; một producer có thể chèn sự kiện mới ngay sau đó.

**Không dùng** `poll() == null` như bằng chứng rằng producer đã hoàn tất. Kết thúc xử lý cần được truyền qua giao thức rõ ràng như một thông điệp dừng, trạng thái đóng được đồng bộ hóa hoặc cơ chế lifecycle khác.

### 7.2. `BlockingQueue` và các phương thức chờ

`BlockingQueue` cung cấp thao tác chặn khi cần chờ phần tử hoặc chờ chỗ trống. Giao diện này quy định rõ rằng các triển khai **không nhận phần tử `null`**; `add(null)`, `offer(null)` và `put(null)` bị từ chối bằng `NullPointerException`.

| Phương thức | Hành vi khi chưa lấy được phần tử | Có trả phần tử `null` hợp lệ không? |
| --- | --- | --- |
| `poll()` | Trả `null` ngay khi rỗng | Không |
| `poll(timeout, unit)` | Đợi tối đa khoảng thời gian cho phép, trả `null` nếu hết thời gian chờ mà chưa lấy được phần tử | Không |
| `take()` | Chờ tới khi nhận được phần tử hoặc bị ngắt | Không; không dùng `null` để báo queue rỗng |
| `peek()` | Trả `null` nếu hiện không có phần tử | Không |
| `offer(e)` | Có thể trả `false` nếu bị giới hạn dung lượng | `null` bị từ chối, không phải `false` |
| `put(e)` | Chờ nếu chưa có chỗ trống | `null` bị từ chối |

Ví dụ:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class BlockingQueueNullDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(2);

        System.out.println(queue.poll()); // null: hiện rỗng
        queue.put("ready");
        System.out.println(queue.take()); // ready

        String result = queue.poll(10, TimeUnit.MILLISECONDS);
        System.out.println(result);       // null: hết thời gian chờ

        try {
            queue.put(null);
        } catch (NullPointerException expected) {
            System.out.println("BlockingQueue không nhận null");
        }
    }
}
```

Ví dụ không tạo producer khác trong lúc chờ nên `poll(10, TimeUnit.MILLISECONDS)` hết hạn và trả `null`. Trong hệ thống thật, có producer hoạt động đồng thời nên không thể dự đoán chắc kết quả như vậy.

Lưu ý: `take()` có thể ném `InterruptedException`. Nếu cần dừng worker khi không còn công việc, hãy dùng giao thức kết thúc rõ ràng; **đừng chèn `null` như một “poison pill”**.

## 8. Thiết kế thông điệp dừng thay vì dùng `null`

Khi một consumer cần nhận tín hiệu “không còn công việc”, dùng một đối tượng thông điệp **khác `null`** sẽ tương thích với cả hàng đợi thường và hàng đợi đồng thời.

Ví dụ dưới đây dùng `BlockingQueue` và `enum` để phân biệt thông điệp dữ liệu với thông điệp kết thúc:

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class QueueStopSignalDemo {
    enum Kind {
        DATA, STOP
    }

    static final class Message {
        final Kind kind;
        final String payload;

        private Message(Kind kind, String payload) {
            this.kind = kind;
            this.payload = payload;
        }

        static Message data(String payload) {
            if (payload == null) {
                throw new IllegalArgumentException("payload must not be null");
            }
            return new Message(Kind.DATA, payload);
        }

        static Message stop() {
            return new Message(Kind.STOP, null);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Message> queue = new LinkedBlockingQueue<>();

        queue.put(Message.data("task-1"));
        queue.put(Message.data("task-2"));
        queue.put(Message.stop());

        while (true) {
            Message message = queue.take(); // Không trả về phần tử null
            if (message.kind == Kind.STOP) {
                break;
            }
            System.out.println("Processing " + message.payload);
        }
    }
}
```

Kết quả:

```text
Processing task-1
Processing task-2
```

Ở đây `Message.stop()` trả về một đối tượng `Message` thực sự; chính **đối tượng queue chứa** không phải `null`. Trường `payload == null` bên trong thông điệp `STOP` là một lựa chọn nội bộ đã được phân biệt bằng `kind`. Do đó queue không vi phạm hợp đồng cấm `null`.

Với nhiều consumer, **một** thông điệp dừng không đương nhiên khiến tất cả consumer dừng; cần lập giao thức đóng phù hợp (ví dụ một thông điệp dừng cho mỗi consumer, hoặc cơ chế quản lý trạng thái/vòng đời có đồng bộ). Ngoài ra, nếu dùng hàng đợi ưu tiên, thông điệp dừng cũng cần có quy tắc ưu tiên phù hợp để không kết thúc xử lý trước các tác vụ cần thực hiện.

### 8.1. Khi dữ liệu nghiệp vụ có thể vắng mặt một cách hợp lệ

Nếu dữ liệu của một sự kiện có thể “không có giá trị” mà đây là trạng thái hợp lệ, hãy **mô hình hóa sự vắng mặt ở bên trong phần tử** thay vì chèn `null` vào queue. Ví dụ, trong Java hiện đại có thể dùng:

```java
import java.util.ArrayDeque;
import java.util.Optional;
import java.util.Queue;

Queue<Optional<String>> updates = new ArrayDeque<>();
updates.offer(Optional.of("new-value"));
updates.offer(Optional.empty()); // Phần tử Optional không phải null

System.out.println(updates.poll()); // Optional[new-value]
System.out.println(updates.poll()); // Optional.empty
System.out.println(updates.poll()); // null: queue rỗng
```

Hãy áp dụng `Optional` khi nó thực sự làm hợp đồng dữ liệu rõ ràng; trong nhiều ứng dụng, một lớp thông điệp có trường `kind` như ví dụ trước dễ diễn đạt hơn. Quan trọng nhất là **giữ phần tử queue luôn khác `null`**.

## 9. Kiểm tra dữ liệu đầu vào: từ chối `null` trước khi enqueue

Để không phụ thuộc vào khả năng chấp nhận `null` của từng triển khai, một phương thức cung cấp API enqueue có thể chủ động từ chối:

```java
import java.util.Objects;
import java.util.Queue;

public final class SafeEnqueue {
    private SafeEnqueue() {
    }

    public static <E> boolean enqueue(Queue<E> queue, E item) {
        Objects.requireNonNull(queue, "queue");
        Objects.requireNonNull(item, "queue item");
        return queue.offer(item);
    }
}
```

Hợp đồng này có ba ưu điểm:

1. Tham số `queue` và phần tử `item` được kiểm tra rõ ràng ngay tại ranh giới API.
2. Cùng một phương thức hoạt động với `LinkedList`, `ArrayDeque`, `PriorityQueue` và các queue khác mà không dựa vào việc chấp nhận `null`.
3. Người đọc có thể hiểu `poll() == null` là kết quả **không lấy được phần tử** theo hợp đồng không lưu `null`; tuy nhiên với các hệ thống đồng thời, điều đó chỉ nói về trạng thái tại thao tác hiện tại.

`Objects.requireNonNull` là API chuẩn được giới thiệu sau Java 5 và vẫn là lựa chọn hiện đại. Với mã cần biên dịch trên Java 5 nguyên bản, có thể dùng một phép kiểm tra `if (item == null) throw new NullPointerException(...)`; nguyên tắc thiết kế không thay đổi.

### 9.1. Duyệt và xử lý queue an toàn

Với queue **bảo đảm không có phần tử `null`**:

```java
Queue<String> tasks = new java.util.ArrayDeque<>();
tasks.offer("compile");
tasks.offer("package");

String task;
while ((task = tasks.poll()) != null) {
    System.out.println("Running " + task);
}
```

Đây là vòng xử lý thích hợp khi queue chỉ có các công việc hiện đang được lưu và được quản lý theo hợp đồng không chứa `null`. Trong hệ thống producer–consumer đang hoạt động, vòng lặp sẽ thoát khi queue **tạm thời rỗng**, nên không được xem là một cơ chế chờ công việc mới hoặc nhận biết producer đã kết thúc.

Nếu cần chờ công việc, dùng `BlockingQueue.take()` hoặc cơ chế thích hợp khác. Nếu cần thời gian chờ hữu hạn, dùng `poll(timeout, unit)` và xử lý kết quả `null` theo nghĩa **timeout**, không phải “công việc `null`”.

## 10. Những sai lầm thường gặp

| Sai lầm | Rủi ro hoặc kết quả thực tế | Cách xử lý |
| --- | --- | --- |
| Nghĩ mọi `Queue` đều cấm `null` | `LinkedList` có thể chứa `null` và làm mơ hồ kết quả `poll()` | Thiết lập hợp đồng không lưu `null`, không dựa riêng vào interface |
| Nghĩ mọi `Queue` đều nhận `null` vì `LinkedList` nhận | `ArrayDeque`, `PriorityQueue` và nhiều queue đồng thời ném `NullPointerException` | Kiểm tra đặc tả của từng triển khai |
| Coi `offer(null) == false` là cách báo chèn thất bại | Queue cấm `null` thường ném exception thay vì trả `false` | Phân biệt giá trị phần tử không hợp lệ với hàng đợi đầy |
| `poll() == null` nghĩa là queue sẽ không có việc nữa | Producer có thể thêm phần tử ngay sau đó | Dùng giao thức kết thúc hoặc cơ chế chờ |
| `peek() == null` luôn đồng nghĩa rỗng | Với `LinkedList` có `null` ở đầu, queue vẫn có phần tử | Tránh chèn `null` |
| Dùng `Comparator.nullsFirst` để cho `PriorityQueue` nhận `null` | `PriorityQueue` vẫn từ chối `null` | Dùng kiểu phần tử có thứ tự và khác `null` |
| Dùng `null` làm thông điệp dừng trong `BlockingQueue` | `put(null)` ném `NullPointerException` | Dùng đối tượng STOP hoặc cơ chế đóng rõ ràng |
| Kiểm tra `isEmpty()` rồi `remove()` và tin là an toàn đa luồng | Race condition giữa kiểm tra và xóa | Dùng thao tác đồng thời thích hợp, không ghép hai bước thiếu đồng bộ |
| Nghĩ `remove()` luôn trả khác `null` | Với `LinkedList` có đầu là `null`, nó trả đúng phần tử `null` | Phân biệt exception lúc rỗng với kiểu giá trị khi có phần tử |

## 11. Bài tập tự kiểm tra

1. Tạo `Queue<String> q = new LinkedList<>();`, chèn `null` rồi `"A"`. Gọi `peek()`, `poll()` và `isEmpty()`; giải thích vì sao `null` có thể xuất hiện dù queue chưa rỗng.
2. Chuyển queue ở bài 1 sang `ArrayDeque`. Dự đoán kết quả khi gọi `offer(null)`; vì sao chương trình không thể dùng cùng dữ liệu đầu vào?
3. Dùng `PriorityQueue<Integer>` có các phần tử `7`, `2`, `5`. Dự đoán thứ tự từ `poll()`, sau đó thử `offer(null)`. Giải thích vì sao `Comparator.nullsLast` không thay đổi quy tắc chèn.
4. Dùng `BlockingQueue<String>` và `poll(10, TimeUnit.MILLISECONDS)` khi không có producer. Giải thích ý nghĩa của `null` trả về và phân biệt với `take()`.
5. Thiết kế enum `Kind { DATA, STOP }` và một lớp `Message`. Dùng `BlockingQueue<Message>` để gửi hai việc và một tín hiệu dừng mà không cần phần tử queue là `null`.
6. Đọc API `Queue` rồi giải thích khác biệt `add`/`offer` và `remove`/`poll` đối với queue có giới hạn dung lượng hoặc rỗng.

## 12. Tóm tắt các quy tắc cần nhớ

`Queue` là một abstraction quan trọng trong Java từ Java 5 đến hiện nay. **`null` không phải một phần tử phù hợp để đưa vào hàng đợi**, ngay cả khi một triển khai như `LinkedList` cho phép, vì `poll()` và `peek()` đã dùng `null` để mô tả trường hợp rỗng.

- `PriorityQueue`, `ArrayDeque` và các queue đồng thời thông dụng **không nhận `null`**.
- `LinkedList` **có thể nhận `null`**, nhưng nên tránh khi nó được sử dụng qua vai trò `Queue`/`Deque`.
- `poll() == null` chỉ là cách kiểm tra **không lấy được phần tử ở lời gọi hiện tại** khi có hợp đồng không chứa phần tử `null`; trong ứng dụng đồng thời, nó không chứng minh producer đã ngừng.
- `remove()` và `element()` ném exception nếu rỗng, nhưng trên triển khai cho phép lưu `null`, chúng vẫn có thể trả về một phần tử `null` hợp lệ.
- Với worker, dùng `BlockingQueue.take()` để chờ phần tử và một **thông điệp kết thúc khác `null`** để điều khiển vòng đời.

Khi thiết kế API mới, hãy kiểm tra đầu vào, quy định rõ `null` không hợp lệ đối với **phần tử** của queue và sử dụng kiểu thông điệp phù hợp nếu nghiệp vụ cần biểu diễn dữ liệu vắng mặt hoặc tín hiệu kết thúc.

## Tài liệu tham khảo

- [Java SE 25 API – `Queue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html) — quy ước `null`, sự khác nhau của `offer`/`add`, `poll`/`remove`, `peek`/`element`.
- [Java SE 25 API – `PriorityQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html) — hàng đợi ưu tiên không cho phép `null`, thứ tự heap và các phương thức lấy phần tử.
- [Java SE 25 API – `LinkedList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedList.html) — phần tử `null` được phép và ngữ nghĩa của các thao tác `Queue`/`Deque`.
- [Java SE 25 API – `ArrayDeque`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html) — cấm phần tử `null` ở hàng đợi hai đầu.
- [Java SE 25 API – `ConcurrentLinkedQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html) — queue đồng thời không chặn, không nhận `null`.
- [Java SE 25 API – `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html) — không nhận `null`, các thao tác chặn và timeout.
