# ConcurrentLinkedQueue và hàng đợi không chặn

## 1. Khi nào cần hàng đợi không chặn?

Trong hệ thống nhiều luồng, nhiều producer có thể tạo công việc và nhiều consumer cùng lấy công việc để xử lý. Hàng đợi là điểm trao đổi dữ liệu giữa các luồng. Với một số workload, producer và consumer không muốn chờ khóa hoặc chờ hàng đợi có chỗ/phần tử; họ cần thao tác thêm và lấy phần tử trả về ngay để tự quyết định bước tiếp theo.

`ConcurrentLinkedQueue<E>` là hàng đợi FIFO đồng thời, không giới hạn dung lượng và sử dụng thuật toán không chặn dựa trên CAS. Nó được đưa vào từ Java 5 và vẫn là API chuẩn có giá trị trong Java hiện đại.

Đặc điểm chính:

- Nhiều luồng có thể đồng thời thêm và lấy phần tử.
- `offer()` và `poll()` không chờ queue có chỗ hoặc có phần tử.
- Queue duy trì thứ tự FIFO theo thứ tự enqueue được xác lập bởi các thao tác đồng thời.
- Iterator là weakly consistent, có thể duyệt đồng thời với thao tác thêm/xóa.
- Queue không lưu `null`.
- Không có capacity giới hạn, không có `put()` hoặc `take()` để chặn producer/consumer.

**Không chặn không có nghĩa là không bao giờ tốn thời gian.** Khi nhiều luồng tranh chấp, thao tác CAS có thể phải thử lại. Thuật toán lock-free bảo đảm tiến triển của hệ thống, nhưng không bảo đảm mọi thread riêng lẻ luôn thắng tranh chấp hoặc hoàn thành trong một số bước cố định.

Bài học thuộc chương **Collection đồng thời** của module `JAVA_VERSION_JAVA5`. Trọng tâm là cách dùng đúng `ConcurrentLinkedQueue`, hiểu bảo đảm bộ nhớ và chọn nó khi workload thật sự cần thao tác không chặn.

Sau bài học, bạn có thể:

1. Phân biệt `ConcurrentLinkedQueue` với `BlockingQueue`.
2. Dùng `offer()`, `poll()` và `peek()` để trao đổi dữ liệu không chặn.
3. Giải thích FIFO trong môi trường nhiều producer.
4. Hiểu khái niệm CAS, lock-free progress và giới hạn fairness.
5. Sử dụng iterator weakly consistent và tránh phụ thuộc vào `size()` khi có cập nhật đồng thời.
6. Hiểu memory consistency effect khi công bố object qua queue.
7. Nhận diện rủi ro unbounded growth, busy spinning và chọn API phù hợp.

## 2. ConcurrentLinkedQueue là gì?

`ConcurrentLinkedQueue<E>` triển khai interface `Queue<E>` bằng cấu trúc liên kết. Các thao tác thêm và lấy phần tử được thiết kế để nhiều thread cùng thực hiện mà không cần khóa độc quyền ở cấp ứng dụng.

Ví dụ khai báo:

```java
import java.util.concurrent.ConcurrentLinkedQueue;

ConcurrentLinkedQueue<String> queue =
        new ConcurrentLinkedQueue<>();

queue.offer("event-A");
queue.offer("event-B");

String first = queue.poll(); // event-A
String next = queue.peek();  // event-B, không lấy khỏi queue
```

Queue hoạt động theo FIFO: phần tử được enqueue trước theo thứ tự queue xác lập sẽ được lấy trước. Khi nhiều producer enqueue đồng thời, thứ tự tổng thể của các thao tác cạnh tranh được xác định bởi thứ tự chúng được ghi nhận trong queue; không nên suy ra thứ tự từ timestamp tạo object hoặc thứ tự bắt đầu gọi phương thức ở các thread.

### 2.1. Các thao tác cơ bản

| Phương thức | Hành vi | Khi queue rỗng |
| --- | --- | --- |
| `offer(e)` | Thêm phần tử, không chờ | Không áp dụng cho queue unbounded; trả true nếu thêm thành công |
| `add(e)` | Thêm phần tử theo hợp đồng Queue | Không có lỗi do queue đầy |
| `poll()` | Lấy và xóa phần tử đầu | Trả `null` ngay |
| `peek()` | Xem phần tử đầu, không xóa | Trả `null` ngay |
| `remove()` | Lấy và xóa phần tử đầu | Ném `NoSuchElementException` |
| `element()` | Xem phần tử đầu, không xóa | Ném `NoSuchElementException` |

`ConcurrentLinkedQueue` không nhận `null`. Vì vậy, `poll()` và `peek()` có thể dùng `null` để biểu thị queue không có phần tử tại thời điểm thao tác.

Với queue unbounded, `offer(e)` không trả `false` vì hết capacity. Tuy nhiên, queue vẫn tiêu thụ heap theo số phần tử đang giữ; áp lực bộ nhớ hoặc lỗi cấp phát vẫn có thể xảy ra. Không nên hiểu “unbounded” là dung lượng vô hạn về mặt vật lý.

### 2.2. offer không đợi, poll không đợi

Đây là điểm phân biệt quan trọng với `BlockingQueue`:

```java
ConcurrentLinkedQueue<String> queue = new ConcurrentLinkedQueue<>();

boolean accepted = queue.offer("job"); // Thêm ngay.
String job = queue.poll();             // Lấy ngay hoặc null.
String absent = queue.poll();          // null ngay khi rỗng.
```

Không có các phương thức `put()` và `take()` trên `ConcurrentLinkedQueue`. Nếu consumer gọi `poll()` khi queue rỗng, nó nhận `null` và tự quyết định tiếp tục, trả về hoặc dùng một cơ chế chờ khác.

## 3. Non-blocking, CAS và lock-free progress

ConcurrentLinkedQueue sử dụng thuật toán không chặn dựa trên **compare-and-set (CAS)**. CAS là thao tác nguyên tử có ý nghĩa:

```text
Nếu giá trị hiện tại vẫn bằng expected:
    cập nhật thành newValue và báo thành công.
Nếu giá trị đã đổi:
    không ghi đè, báo thất bại.
```

Ở mức khái niệm, nhiều thread có thể cùng thử cập nhật trạng thái liên kết của queue. Một thread thắng CAS sẽ hoàn thành bước cập nhật; thread khác thấy trạng thái đã đổi và thử lại dựa trên trạng thái mới.

Điều này khác với cơ chế khóa độc quyền:

- Với khóa, một thread có thể phải chờ thread đang giữ lock nhả khóa.
- Với thuật toán lock-free, thread không chờ một lock độc quyền do thread khác giữ; khi có tranh chấp, nó có thể retry.
- Retry vẫn tiêu tốn CPU và có thể khiến một thread cụ thể bị trì hoãn lâu hơn thread khác.

Không nên dựa vào chi tiết node/head/tail hoặc số lần CAS retry như một phần hợp đồng ứng dụng. Đó là chi tiết triển khai của JDK và có thể thay đổi giữa các phiên bản.

### 3.1. Lock-free không đồng nghĩa wait-free

Hai thuật ngữ này có ý nghĩa khác nhau:

| Thuật ngữ | Bảo đảm tiến triển |
| --- | --- |
| Blocking algorithm | Một thread có thể phải chờ lock, condition hoặc tài nguyên do thread khác giữ |
| Lock-free | Trong hệ thống có các thread tiếp tục chạy, ít nhất một thao tác của một thread sẽ tiến triển; một thread riêng lẻ vẫn có thể phải retry nhiều lần |
| Wait-free | Mỗi thao tác của từng thread hoàn tất trong số bước hữu hạn được giới hạn trước |

`ConcurrentLinkedQueue` dùng thuật toán không chặn/lock-free; không nên mô tả nó là wait-free. Cũng không nên hứa hẹn latency cố định hoặc fairness giữa các producer/consumer.

### 3.2. Không chặn vẫn có thể gây CPU usage cao

Consumer viết vòng lặp:

```java
while (queue.poll() == null) {
    // Tiếp tục thử.
}
```

sẽ liên tục kiểm tra queue khi rỗng. Đây là busy spin và có thể tiêu thụ CPU đáng kể nếu thời gian chờ dài.

`Thread.onSpinWait()` có thể cung cấp gợi ý cho processor/runtime trong vòng chờ bận trên Java hiện đại, nhưng không làm thread ngủ, không tạo bảo đảm đồng bộ và không thay thế cơ chế chờ có tín hiệu.

Nếu consumer cần đợi phần tử trong thời gian dài, thường nên chọn `BlockingQueue.take()` hoặc một cơ chế event/wakeup phù hợp thay vì quay vòng liên tục.

## 4. Ví dụ producer-consumer không chặn

Ví dụ sau có một producer và một consumer. Producer tạo message hoàn chỉnh rồi enqueue. Consumer dùng `poll()` để lấy ngay; khi queue tạm thời rỗng, nó spin bằng `Thread.onSpinWait()`.

Một sentinel riêng báo kết thúc. `ConcurrentLinkedQueue` không cho phép `null` nên sentinel phải là một object hợp lệ.

Lưu trong `ConcurrentLinkedQueueDemo.java`:

```java
import java.util.concurrent.ConcurrentLinkedQueue;

public final class ConcurrentLinkedQueueDemo {

    static final class Event {
        final int id;
        final String payload;
        final boolean stop;

        Event(int id, String payload, boolean stop) {
            this.id = id;
            this.payload = payload;
            this.stop = stop;
        }

        static Event data(int id, String payload) {
            return new Event(id, payload, false);
        }

        static Event stopSignal() {
            return new Event(-1, "stop", true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ConcurrentLinkedQueue<Event> queue =
                new ConcurrentLinkedQueue<>();

        Thread consumer = new Thread(() -> {
            for (;;) {
                Event event = queue.poll();

                if (event == null) {
                    Thread.onSpinWait();
                    continue;
                }

                if (event.stop) {
                    break;
                }

                System.out.printf(
                        "Consumed %d: %s%n",
                        event.id,
                        event.payload);
            }
        }, "consumer");

        Thread producer = new Thread(() -> {
            for (int i = 1; i <= 5; i++) {
                Event event = Event.data(i, "event-" + i);
                queue.offer(event);
            }

            // Gửi tín hiệu sau cùng trong cùng producer.
            queue.offer(Event.stopSignal());
        }, "producer");

        consumer.start();
        producer.start();

        producer.join();
        consumer.join();
    }
}
```

Kết quả:

```text
Consumed 1: event-1
Consumed 2: event-2
Consumed 3: event-3
Consumed 4: event-4
Consumed 5: event-5
```

Thứ tự trên ổn định trong ví dụ vì chỉ có một producer và producer enqueue tuần tự. Consumer có thể spin trong thời gian queue rỗng trước khi producer thêm phần tử.

Ví dụ minh họa thao tác không chặn, nhưng không nên dùng busy spin làm cách chờ mặc định cho ứng dụng có thời gian chờ dài. Nếu cần consumer ngủ khi không có việc và được đánh thức khi có việc, hãy cân nhắc `BlockingQueue`.

### 4.1. Sentinel với nhiều producer

Trong ví dụ một producer, sentinel được enqueue sau tất cả event dữ liệu của producer đó. Nếu có nhiều producer, một producer gửi sentinel có thể khiến consumer dừng trong khi producer khác vẫn còn event chưa enqueue.

Với nhiều producer, chỉ gửi sentinel sau khi **tất cả producer đã hoàn tất**. Có thể dùng `CountDownLatch` hoặc một bộ đếm producer còn hoạt động; coordinator chờ producer hoàn tất rồi mới enqueue đủ sentinel cho số consumer cần dừng.

Sentinel cũng phải phù hợp với queue ordering. Với FIFO queue, sentinel đặt sau tất cả dữ liệu đã enqueue sẽ được lấy sau những phần tử đó. Với queue ưu tiên, không thể giả định sentinel tự nhiên nằm cuối.

## 5. FIFO trong môi trường nhiều producer và consumer

FIFO có nghĩa queue lấy phần tử theo thứ tự enqueue được xác lập trong cấu trúc queue. Khi một producer duy nhất thêm tuần tự, thứ tự lấy dễ dự đoán.

Khi nhiều producer cùng gọi `offer()`:

- Hai lời gọi có thể chồng lấn về thời gian.
- Queue xác lập một thứ tự hợp lệ giữa các thao tác enqueue cạnh tranh.
- Consumer lấy phần tử theo thứ tự đó.
- Không có bảo đảm producer có timestamp sớm hơn luôn được lấy trước nếu thao tác enqueue của nó hoàn tất sau producer khác.
- FIFO của queue không bảo đảm thứ tự **hoàn tất xử lý** nếu có nhiều consumer chạy song song.

Ví dụ:

```java
ConcurrentLinkedQueue<String> queue = new ConcurrentLinkedQueue<>();

// Producer A
queue.offer("A-1");
queue.offer("A-2");

// Producer B
queue.offer("B-1");
queue.offer("B-2");
```

Queue giữ thứ tự FIFO theo thứ tự các thao tác thêm thực tế được tuyến tính hóa. Một thứ tự hợp lệ có thể là `A-1, B-1, A-2, B-2` hoặc `B-1, A-1, B-2, A-2` tùy lịch chạy, miễn quan hệ thứ tự giữa các thao tác không chồng lấn được tôn trọng.

Nếu nhiều consumer cùng lấy phần tử, consumer nhận phần tử đầu có thể xử lý lâu hơn consumer nhận phần tử tiếp theo. Do đó, thứ tự dequeue không đồng nghĩa thứ tự side effect hoặc thứ tự kết quả hoàn tất.

### 5.1. Không có fairness guarantee theo thread

FIFO áp dụng cho phần tử, không phải chính sách công bằng giữa thread. Queue không hứa mỗi producer được phục vụ luân phiên hoặc mỗi consumer nhận số lượng bằng nhau.

Một producer có thể enqueue nhanh hơn và chiếm tỷ trọng lớn trong queue. Một consumer có thể xử lý nhanh hơn và lấy nhiều phần tử hơn. Nếu nghiệp vụ cần quota hoặc fairness theo tenant, cần thiết kế admission/scheduling riêng.

## 6. Iterator weakly consistent

Iterator của `ConcurrentLinkedQueue` là **weakly consistent**. Nó có thể duyệt đồng thời với thao tác thêm/xóa mà không ném `ConcurrentModificationException` do sửa đổi đồng thời.

Iterator phản ánh trạng thái queue tại một thời điểm trong hoặc kể từ lúc iterator được tạo; nó không phải snapshot bất biến của toàn bộ queue.

Ví dụ:

```java
ConcurrentLinkedQueue<String> queue = new ConcurrentLinkedQueue<>();
queue.offer("A");
queue.offer("B");

for (String value : queue) {
    System.out.println(value);
}
```

Trong lúc duyệt, thread khác có thể thêm hoặc lấy phần tử. Vòng lặp có thể quan sát một số thay đổi tùy thời điểm; không dùng iterator để khẳng định một snapshot chính xác của queue.

### 6.1. Không dùng iterator để drain queue

Mẫu dễ sai:

```java
for (Event event : queue) {
    process(event);
    queue.remove(event);
}
```

Iterator weakly consistent không phải giao thức lấy phần tử nguyên tử cho consumer. Một consumer khác có thể lấy phần tử trong lúc vòng lặp đang duyệt; việc duyệt và remove tách rời nhau, có thể gây xử lý trùng hoặc bỏ sót theo logic ứng dụng.

Nếu mục tiêu là nhận quyền xử lý một phần tử, dùng `poll()`:

```java
Event event;
while ((event = queue.poll()) != null) {
    process(event);
}
```

`poll()` lấy và xóa phần tử trong một thao tác queue. Nó không bảo đảm xử lý nghiệp vụ đúng một lần nếu consumer lỗi sau khi poll; queue trong bộ nhớ không có acknowledgement/durability.

### 6.2. Bulk operations không phải transaction

Các thao tác như `addAll`, `removeAll`, `retainAll`, `removeIf` hoặc duyệt toàn bộ queue không nên được xem là một transaction nguyên tử trên cả collection. Thread khác có thể quan sát hoặc thay đổi queue trong lúc thao tác bulk đang diễn ra.

Nếu cần một thay đổi nhiều phần tử nguyên tử theo nghiệp vụ, phải dùng một abstraction có giao thức đồng bộ/transaction riêng; không suy ra atomicity toàn queue từ việc từng thao tác riêng lẻ là thread-safe.

## 7. Vì sao size() không phù hợp để điều khiển luồng?

`ConcurrentLinkedQueue.size()` cần duyệt các node để đếm phần tử, nên có độ phức tạp tuyến tính theo số phần tử. Trong khi queue bị thay đổi đồng thời, kết quả có thể không phản ánh một con số ổn định hoặc chính xác tại thời điểm ứng dụng dùng nó.

Tránh mẫu:

```java
while (queue.size() > 0) {
    Event event = queue.poll();
    process(event);
}
```

Giữa lần gọi `size()` và `poll()`, thread khác có thể lấy phần tử. Ngoài ra, mỗi lần gọi size có thể duyệt queue, làm tăng chi phí.

Dùng trực tiếp kết quả `poll()`:

```java
Event event;
while ((event = queue.poll()) != null) {
    process(event);
}
```

Nếu cần thống kê số lượng đang chờ, có thể duy trì counter riêng bằng `AtomicInteger`, nhưng counter đó cũng cần được cập nhật đúng cho mọi đường thêm/lấy/xóa và phải xử lý lỗi/rollback. Không nên biến một metric phụ thành nguồn chân lý nếu có nhiều thao tác mutation khác nhau.

### 7.1. contains và remove(Object) cũng có chi phí duyệt

`contains(Object)` và `remove(Object)` cần tìm phần tử theo equality, vì vậy có thể tốn thời gian tuyến tính. Không nên gọi liên tục trong đường nóng để kiểm tra trạng thái hoặc loại bỏ hàng loạt phần tử.

Nếu nghiệp vụ cần truy cập theo key, map đồng thời như `ConcurrentHashMap` có thể phù hợp hơn. Queue phù hợp cho mô hình xử lý tuần tự phần tử, không phải chỉ mục tra cứu.

## 8. Memory consistency: queue công bố dữ liệu cho consumer

`ConcurrentLinkedQueue` có memory consistency effect giống các concurrent collection chuẩn:

> Các hành động trong một thread trước khi đặt một object vào queue happens-before các hành động tiếp theo của thread khác khi truy cập hoặc lấy object đó khỏi queue.

Ví dụ:

```java
final class Message {
    int id;
    String text;
}

// Producer
Message message = new Message();
message.id = 42;
message.text = "created";
queue.offer(message);

// Consumer
Message received = queue.poll();
if (received != null) {
    System.out.println(received.id);
    System.out.println(received.text);
}
```

Khi consumer lấy đúng message mà producer đã enqueue, nó nhìn thấy các trường được thiết lập trước `offer()`. Không cần khai báo từng trường là volatile chỉ để công bố trạng thái đã hoàn tất trước enqueue.

### 8.1. Quan hệ happens-before

Có thể biểu diễn:

```text
Producer:
    W1: message.id = 42
    W2: message.text = "created"
    Q : queue.offer(message)

Consumer:
    P : queue.poll() trả message
    R1: đọc message.id
    R2: đọc message.text

W1 hb Q
W2 hb Q
Q hb P
P hb R1
P hb R2

Suy ra:
W1 hb R1
W2 hb R2
```

Cạnh từ producer sang consumer đến từ memory consistency effect của concurrent queue; các cạnh trong cùng thread đến từ program order; tính bắc cầu nối toàn chuỗi.

### 8.2. Mutation sau offer vẫn cần đồng bộ

Queue công bố các hành động trước enqueue. Nếu producer tiếp tục sửa message sau khi gọi `offer()` trong lúc consumer đọc, những lần ghi sau đó không tự nằm trong cạnh publication ban đầu.

```java
Message message = new Message();
message.id = 1;

queue.offer(message);

// Không an toàn nếu consumer có thể đọc đồng thời:
message.id = 2;
```

Để tránh data race:

- Hoàn tất message trước khi enqueue và không sửa sau khi chuyển quyền sở hữu.
- Dùng immutable message hoặc defensive copy.
- Nếu trạng thái cần thay đổi sau enqueue, gửi message cập nhật mới.
- Nếu bắt buộc chia sẻ mutable state, dùng volatile/atomic/lock phù hợp với invariant.

Thread-safe queue không làm object payload tự trở thành thread-safe.

## 9. Không có backpressure hoặc capacity giới hạn

`ConcurrentLinkedQueue` là unbounded queue. Nó không từ chối task vì queue đầy theo một capacity cấu hình, cũng không làm producer chờ để queue có chỗ.

Nếu producer liên tục nhanh hơn consumer, số node và payload được giữ trong heap có thể tăng. Hệ quả:

- Heap usage và GC pressure tăng.
- Thời gian chờ của phần tử cũ tăng.
- Latency end-to-end xấu đi.
- Cuối cùng có thể gặp `OutOfMemoryError`.
- Queue trở thành nơi tích tụ backlog thay vì kiểm soát tải.

`offer()` trả true khi thêm phần tử thành công; điều này không chứng minh hệ thống còn đủ tài nguyên để nhận tải vô hạn.

### 9.1. Chọn BlockingQueue khi cần backpressure

Nếu producer cần chờ khi queue đầy hoặc consumer cần chờ khi queue rỗng, dùng `BlockingQueue`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<Event> queue = new ArrayBlockingQueue<>(500);

// Producer có thể chờ khi đầy.
queue.put(event);

// Consumer có thể chờ khi rỗng.
Event received = queue.take();
```

Nếu không muốn block producer, dùng `offer(event)` để nhận `false` khi bounded queue đầy và xử lý rejection ở tầng gọi. Nếu cần timeout, dùng `offer(event, timeout, unit)`.

| Yêu cầu | Lựa chọn phù hợp |
| --- | --- |
| Nhiều thread thêm/lấy không chờ queue | `ConcurrentLinkedQueue` |
| Giới hạn số phần tử chờ | Bounded `BlockingQueue` |
| Producer chờ khi đầy | `BlockingQueue.put()` |
| Consumer chờ khi rỗng | `BlockingQueue.take()` |
| Producer muốn thử nhanh và tự xử lý quá tải | `BlockingQueue.offer()` |
| Ưu tiên phần tử theo comparator và có thao tác chờ | `PriorityBlockingQueue` |
| Chuyển giao trực tiếp giữa producer/consumer | `SynchronousQueue` |

### 9.2. Không tự thêm busy spin để giả lập take()

Có thể tự viết vòng lặp gọi `poll()` cho đến khi có phần tử, nhưng cách đó không tương đương `take()`:

- Tiêu thụ CPU khi queue rỗng.
- Cần thêm cơ chế dừng và interruption.
- Không có backpressure cho producer.
- Phải tự quản lý timeout và fairness nếu nghiệp vụ cần.

Chỉ dùng busy spin khi thời gian chờ rất ngắn, workload đã đo và môi trường thực thi được thiết kế cho polling. Với worker thông thường, BlockingQueue thường đơn giản và tiết kiệm tài nguyên hơn.

## 10. ConcurrentLinkedQueue và các lựa chọn đồng thời khác

| Kiểu | Không chặn? | Có chờ khi rỗng/đầy? | Capacity | Thứ tự |
| --- | --- | --- | --- | --- |
| `ConcurrentLinkedQueue` | Có, lock-free | Không | Không giới hạn | FIFO |
| `ConcurrentLinkedDeque` | Có, lock-free | Không | Không giới hạn | Hai đầu deque |
| `ArrayBlockingQueue` | Các thao tác take/put có thể block; offer/poll không block | Có | Bounded | FIFO |
| `LinkedBlockingQueue` | Các thao tác take/put có thể block; offer/poll không block | Có | Bounded hoặc capacity mặc định rất lớn | FIFO |
| `PriorityBlockingQueue` | `take()` có thể block khi rỗng; `put()`/`offer()` không chờ capacity | Có | Không giới hạn | Priority |
| `SynchronousQueue` | Handoff có thể chờ ở put/take; offer/poll thử trực tiếp | Có | 0 phần tử lưu trữ | Direct handoff |
| `LinkedTransferQueue` | Có cả thao tác không chặn và transfer có thể chờ | Có | Không giới hạn | FIFO |

### 10.1. ConcurrentLinkedDeque

Nếu cần thêm/lấy ở cả đầu và cuối, `ConcurrentLinkedDeque<E>` là lựa chọn đồng thời không chặn phù hợp hơn queue một đầu. Nó hỗ trợ các thao tác deque như `offerFirst`, `offerLast`, `pollFirst` và `pollLast`.

Không dùng deque chỉ vì có nhiều method hơn; chọn cấu trúc theo semantics FIFO/LIFO và quyền truy cập hai đầu của nghiệp vụ.

### 10.2. LinkedTransferQueue

`LinkedTransferQueue` hỗ trợ cả các thao tác queue thông thường và giao thức transfer. Nó có thể chuyển phần tử trực tiếp cho consumer đang chờ hoặc giữ phần tử trong queue; `transfer()` có thể chờ đến khi consumer nhận.

Vì có cả thao tác chờ, không nên xem nó là thay thế drop-in cho `ConcurrentLinkedQueue` khi yêu cầu là mọi đường gọi đều không chặn.

## 11. Use case phù hợp và không phù hợp

### 11.1. Phù hợp

`ConcurrentLinkedQueue` có thể phù hợp khi:

- Nhiều producer/consumer chia sẻ một FIFO queue.
- Producer không nên block chỉ vì queue tạm thời không có consumer.
- Consumer tự điều phối polling hoặc có vòng event loop phù hợp.
- Backlog được giới hạn/kiểm soát ở tầng khác.
- Thao tác thêm/lấy cần thuật toán không chặn và workload có tranh chấp đồng thời.

Ví dụ: một hàng đợi event nội bộ có tải được kiểm soát, nơi event loop liên tục poll và xử lý theo batch.

### 11.2. Không phù hợp

Tránh dùng khi:

- Producer phải bị chặn hoặc giảm tốc khi backlog đạt giới hạn.
- Consumer cần ngủ chờ phần tử thay vì polling.
- Số task có thể tăng không kiểm soát.
- Cần priority, delay hoặc lịch thực thi.
- Cần acknowledgement, durability hoặc retry bền vững.
- Cần transaction nguyên tử trên nhiều phần tử.
- Cần fairness/quota theo tenant hoặc producer.

Trong các trường hợp đó, chọn BlockingQueue, scheduler, message broker hoặc cấu trúc dữ liệu chuyên biệt theo hợp đồng cần thiết.

## 12. Những lỗi thường gặp

| Lỗi/ngộ nhận | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Dùng `poll()` rồi spin vô hạn cho worker thông thường | CPU usage cao khi queue rỗng | Dùng BlockingQueue.take() hoặc cơ chế wakeup |
| Dùng `size()` để quyết định số lần poll | O(n), kết quả không ổn định khi concurrent | Gọi poll và kiểm tra null |
| Nghĩ unbounded nghĩa là không thể đầy | Heap vẫn hữu hạn, backlog có thể gây OOM | Admission control và giám sát |
| Dùng iterator rồi remove để nhận task | Duyệt và xóa không phải thao tác nhận nguyên tử | Dùng poll() |
| Dựa vào thứ tự timestamp của nhiều producer | Thứ tự enqueue cạnh tranh không theo timestamp | Dùng sequence/serialization nếu nghiệp vụ yêu cầu |
| Cho rằng FIFO đảm bảo thứ tự hoàn tất với nhiều consumer | Task xử lý lâu có thể hoàn tất sau task lấy sau | Dùng một consumer hoặc bước reorder riêng |
| Sửa payload sau offer mà không đồng bộ | Data race với consumer | Immutable message hoặc ownership transfer |
| Cho rằng lock-free là wait-free | Kỳ vọng mỗi thread có latency cố định | Hiểu retry và khả năng starvation |
| Dùng `contains`/`remove(Object)` trong hot path | Có thể duyệt tuyến tính | Dùng cấu trúc tra cứu theo key nếu phù hợp |
| Xem addAll/removeIf là transaction | Thread khác có thể quan sát trạng thái trung gian | Đồng bộ/giao thức nghiệp vụ riêng |
| Dùng CLQ cho công việc cần durability | Mất phần tử khi tiến trình dừng/crash | Persistent queue/message broker |
| Dùng sentinel khi nhiều producer chưa hoàn tất | Consumer có thể dừng quá sớm | Coordinator đợi tất cả producer rồi mới phát sentinel |

## 13. Giám sát và vận hành

Vì `size()` không phải metric đáng tin trong lúc queue đang thay đổi, hãy cân nhắc các chỉ số do ứng dụng duy trì:

- Số phần tử enqueue thành công.
- Số phần tử dequeue thành công.
- Số phần tử đang chờ ước lượng từ chênh lệch hai counter.
- Thời gian từ enqueue đến khi consumer bắt đầu xử lý.
- Thời gian xử lý mỗi event.
- Số lần queue rỗng khi consumer poll.
- Tỷ lệ producer/consumer và số event bị loại ở admission layer.
- Heap usage, GC pause và queue age.

Nếu duy trì counter bằng `AtomicLong`, cần xác định mọi đường enqueue/dequeue/remove/clear đều cập nhật counter đúng. Nếu có thao tác bulk hoặc task bị loại theo nhiều đường, counter có thể lệch. Hãy coi metric tự duy trì là số liệu quan sát, không phải trạng thái queue chính xác dùng để đồng bộ.

### 13.1. Đo trước khi tối ưu lock-free

Không nên chọn ConcurrentLinkedQueue chỉ vì tên có chữ concurrent hoặc vì giả định lock-free luôn nhanh hơn. Hiệu năng phụ thuộc:

- Số producer và consumer.
- Tỷ lệ enqueue/dequeue.
- Kích thước payload và chi phí xử lý.
- Mức tranh chấp.
- Garbage collection và vòng đời node.
- Chi phí polling khi queue rỗng.

Benchmark nên dùng workload đại diện, đo throughput, tail latency, CPU và allocation; không kết luận từ một vòng lặp vi mô đơn lẻ.

## 14. Bài tập tự đánh giá

### Bài 1. Queue rỗng

`ConcurrentLinkedQueue.poll()` trả gì khi queue rỗng? Vì sao không thể dùng `null` làm message hợp lệ?

**Đáp án:** poll trả null ngay. Queue cấm null để null có thể biểu thị không có phần tử.

### Bài 2. Lock-free và wait-free

Một thread gọi offer liên tục nhưng nhiều thread khác thường xuyên thắng CAS trước. Có thể bảo đảm thread đó hoàn tất trong một số bước cố định không?

**Đáp án:** Không. Lock-free bảo đảm tiến triển hệ thống, không bảo đảm từng thread hoàn tất trong số bước hữu hạn cố định như wait-free.

### Bài 3. Nhiều producer

Producer A tạo event có timestamp sớm hơn producer B nhưng bị tạm dừng trước khi offer. B offer trước. Queue có phải lấy A trước vì timestamp sớm không?

**Đáp án:** Không. FIFO dựa trên thứ tự enqueue được xác lập bởi queue, không dựa trên timestamp tạo object hoặc thời điểm bắt đầu gọi.

### Bài 4. Iterator

Một thread đang iterate queue trong khi thread khác offer và poll. Iterator có ném ConcurrentModificationException không? Có phải snapshot chính xác không?

**Đáp án:** Iterator weakly consistent, không fail-fast vì concurrent modification và không phải snapshot bất biến chính xác.

### Bài 5. size()

Vì sao `while (!queue.isEmpty())` hoặc `queue.size()` không nên được dùng để phối hợp consumer nhiều luồng?

**Đáp án:** Trạng thái queue có thể đổi ngay sau khi kiểm tra; size còn cần duyệt O(n) và có thể không chính xác khi concurrent updates. Dùng poll để nhận phần tử, và dùng cơ chế chờ/tín hiệu riêng nếu cần đợi.

### Bài 6. Publication

Producer gán các trường message rồi offer; consumer poll và đọc các trường. Có cần volatile cho từng trường không?

**Đáp án:** Không chỉ để công bố các ghi trước offer. Memory consistency effect của concurrent queue tạo happens-before tới thao tác truy cập/lấy phần tử của consumer. Mutation sau offer vẫn cần đồng bộ.

### Bài 7. Chọn queue

Một hệ thống cần giới hạn backlog ở 500 phần tử, producer chờ khi đầy và consumer chờ khi rỗng. Chọn ConcurrentLinkedQueue hay ArrayBlockingQueue?

**Đáp án:** ArrayBlockingQueue với capacity 500. ConcurrentLinkedQueue không có capacity hoặc put/take.

### Bài 8. Poison pill

Có ba producer và hai consumer. Khi nào nên gửi hai sentinel để dừng consumer?

**Đáp án:** Sau khi cả ba producer đã hoàn tất enqueue dữ liệu, coordinator mới gửi đủ hai sentinel. Nếu gửi khi một producer còn hoạt động, consumer có thể dừng trước khi dữ liệu cuối cùng được đưa vào queue.

## 15. Checklist lựa chọn ConcurrentLinkedQueue

Trước khi dùng trong ứng dụng:

1. Có thực sự cần thao tác thêm/lấy không chặn không?
2. Producer có thể enqueue nhanh hơn consumer trong thời gian dài không?
3. Backlog được giới hạn hoặc kiểm soát ở đâu?
4. Consumer có chấp nhận polling/busy spin hay cần cơ chế chờ?
5. Có dùng poll thay cho iterator khi nhận task không?
6. Có tránh gọi size() trong hot path không?
7. FIFO dequeue có đủ hay cần bảo đảm thứ tự hoàn tất xử lý?
8. Có nhiều producer và sentinel được gửi sau khi tất cả producer hoàn tất không?
9. Message có hoàn chỉnh trước enqueue và không bị mutate đồng thời sau đó không?
10. Có cần durability, acknowledgement hoặc retry bền vững không?
11. Có cần priority, delay hoặc capacity giới hạn không?
12. Đã benchmark với số producer/consumer và tải thực tế chưa?

## 16. Tài liệu tham khảo

- [Java SE 25 API — `ConcurrentLinkedQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): FIFO queue, non-blocking algorithm, iterator, size và memory consistency.
- [Java SE 25 API — `ConcurrentLinkedDeque`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedDeque.html): deque đồng thời không chặn.
- [Java SE 25 API — `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): blocking operations và memory consistency effect.
- [Java SE 25 API — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): lựa chọn map đồng thời khi cần truy cập theo key.
- [Java SE 25 API — `AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): thao tác nguyên tử cho counter phối hợp.
- [Java SE 25 API — `Thread.onSpinWait()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html#onSpinWait()): gợi ý cho vòng chờ bận trên Java hiện đại.
- [Java SE 25 API — `java.util.concurrent` package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): memory consistency effects và các abstraction đồng thời.

**Ghi nhớ:** `ConcurrentLinkedQueue` là FIFO queue không chặn, phù hợp khi nhiều thread cần enqueue/dequeue mà không chờ lock hoặc chờ phần tử. Nó dùng thuật toán lock-free dựa trên CAS, có iterator weakly consistent và công bố dữ liệu trước enqueue qua happens-before. Đổi lại, queue không có capacity, không có backpressure và không đánh thức consumer đang chờ. Nếu cần giới hạn backlog hoặc chờ khi rỗng/đầy, hãy chọn BlockingQueue; nếu dùng ConcurrentLinkedQueue, phải thiết kế polling, admission control và ownership của payload một cách rõ ràng.
