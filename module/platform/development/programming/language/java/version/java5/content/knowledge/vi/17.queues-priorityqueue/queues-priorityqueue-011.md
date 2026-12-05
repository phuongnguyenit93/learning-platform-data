# Giới hạn an toàn luồng của PriorityQueue trong Java

## 1. Vấn đề: nhiều luồng cùng đưa công việc vào hàng đợi ưu tiên

Giả sử ứng dụng nhận các yêu cầu với mức ưu tiên khác nhau:

- Yêu cầu **khẩn cấp** cần được xử lý trước yêu cầu thông thường.
- Hai luồng nhận dữ liệu cùng đưa công việc vào hàng đợi.
- Một hoặc nhiều luồng xử lý lấy công việc tiếp theo để thực thi.

`PriorityQueue<E>` trong `java.util` là cấu trúc phù hợp nếu cần lấy phần tử nhỏ nhất theo thứ tự tự nhiên hoặc theo `Comparator`. Tuy nhiên, **`PriorityQueue` không an toàn luồng (*not thread-safe*)**: nhiều luồng không được đồng thời truy cập nó mà thiếu phối hợp, nếu có ít nhất một luồng sửa hàng đợi.

Đây là giới hạn cần nhớ khi dùng các API collection được giới thiệu từ Java 5. Trong module **JAVA_VERSION_JAVA5**, thuộc chương **Queue và PriorityQueue**, bài tập trung vào cơ chế vẫn còn thiết thực trong Java hiện đại: giới hạn đồng thời của `PriorityQueue`, cách đồng bộ truy cập đúng, và khi nào nên chọn `PriorityBlockingQueue` của gói `java.util.concurrent`.

**Mục tiêu sau bài học:** phân biệt an toàn luồng với thứ tự ưu tiên, nhận diện race condition, chọn đúng loại hàng đợi, thiết kế thao tác nhiều bước an toàn và không nhầm `PriorityBlockingQueue` là hàng đợi có giới hạn dung lượng.

## 2. Những bảo đảm của PriorityQueue và những điều nó không bảo đảm

`PriorityQueue` duy trì một **heap** để hỗ trợ chọn phần tử có độ ưu tiên cao nhất theo `Comparator` (thông thường là phần tử **nhỏ nhất** về mặt so sánh). Ví dụ:

```java
import java.util.PriorityQueue;

PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(30);
queue.offer(10);
queue.offer(20);

System.out.println(queue.peek()); // 10
System.out.println(queue.poll()); // 10
System.out.println(queue.poll()); // 20
System.out.println(queue.poll()); // 30
```

Trong ví dụ một luồng:

- `offer(e)` thêm phần tử vào heap.
- `peek()` xem phần tử đầu mà **không lấy ra**; trả `null` khi rỗng.
- `poll()` lấy và loại bỏ phần tử đầu; trả `null` khi rỗng.
- `remove()` (không đối số) cũng lấy phần tử đầu nhưng ném `NoSuchElementException` nếu rỗng.
- `PriorityQueue` **không nhận phần tử `null`**; không có phần tử nào mang ý nghĩa “hàng đợi rỗng”.

Nhưng các đặc điểm này **không đồng nghĩa** rằng thao tác có thể thực hiện tùy ý từ nhiều luồng.

### 2.1. Bảng giới hạn an toàn luồng

| Khía cạnh | `PriorityQueue` bảo đảm gì? | Không bảo đảm gì? |
| --- | --- | --- |
| Sắp xếp ưu tiên | `peek`/`poll` chọn đầu heap theo thứ tự của comparator trong sử dụng hợp lệ | Không bảo đảm iterator duyệt theo thứ tự ưu tiên |
| Thêm, lấy, xóa | Hoạt động theo hợp đồng `Queue` khi truy cập được phối hợp đúng | Không tự đồng bộ giữa producer và consumer |
| Đọc `size()` hoặc `isEmpty()` | Phản ánh trạng thái khi không có sửa đồng thời không được phối hợp | Không tạo một ảnh chụp ổn định cho chuỗi thao tác sau |
| Iterator | Có cơ chế *fail-fast* theo nỗ lực tốt nhất | Không thể dựa vào ngoại lệ để phát hiện mọi sửa đồng thời |
| Độ ưu tiên bằng nhau | Cả hai phần tử đều có thể đứng ở đầu theo comparator | Không bảo đảm FIFO hoặc thứ tự chèn giữa các phần tử cùng ưu tiên |
| Đồng thời | Có thể dùng từ nhiều luồng **nếu bảo vệ tất cả truy cập liên quan bằng cùng một cơ chế đồng bộ** | Không phải cấu trúc concurrent collection có khóa nội bộ |
| Chờ công việc | `poll()` trả ngay (hoặc `null`) | Không hỗ trợ `take()` chờ có phần tử |

`PriorityQueue` được thiết kế như một collection không đồng bộ. Nếu nhiều luồng sửa chung một instance mà thiếu đồng bộ, kết quả không chỉ là “lấy nhầm thứ tự”: heap có thể bị thay đổi sai, mất dữ liệu, đọc trạng thái không nhất quán hoặc phát sinh lỗi runtime, tùy cách thực thi xen kẽ.

## 3. Vì sao các thao tác trông đơn giản vẫn có race condition?

Một lần `offer` không phải chỉ là “ghi một phần tử vào một ô”. Triển khai heap có thể phải kiểm tra kích thước, bảo đảm chỗ chứa và di chuyển các phần tử để duy trì quan hệ ưu tiên.

Tương tự, `poll` thường bao gồm nhiều bước cập nhật kích thước, lấy phần tử đầu và khôi phục tính chất heap.

Giả sử hai producer cùng chạy:

```text
Producer A                      Producer B
----------                      ----------
Đọc size hiện tại               Đọc size hiện tại
Tính vị trí / điều chỉnh heap    Tính vị trí / điều chỉnh heap
Ghi dữ liệu mới                  Ghi dữ liệu mới
Cập nhật trạng thái              Cập nhật trạng thái
```

Khi không có đồng bộ, các bước có thể xen kẽ. Đây chỉ là sơ đồ giải thích rủi ro, **không phải một lịch chạy cố định** hay cam kết rằng mọi JVM luôn gặp lỗi này. Điều quan trọng là API `PriorityQueue` không bảo đảm các chuỗi cập nhật trên được thực hiện như thao tác nguyên tử giữa các luồng.

Một lỗi khác có thể xảy ra ngay cả với cấu trúc an toàn luồng nếu ghép nhiều lời gọi sai cách:

```java
// KHÔNG an toàn khi có consumer khác:
// if (!queue.isEmpty()) {
//     Job job = queue.remove();
// }
```

Sau khi một luồng thấy hàng đợi chưa rỗng, luồng khác có thể lấy phần tử cuối cùng trước khi lời gọi `remove()` diễn ra. Với `PriorityQueue` không đồng bộ, vấn đề còn nghiêm trọng hơn; với hàng đợi concurrent, **chuỗi “kiểm tra rồi thực hiện” vẫn không tự biến thành một giao dịch nguyên tử**.

Đừng dùng `Thread.sleep(...)` hoặc `volatile` trên một biến tham chiếu tới `PriorityQueue` để “sửa” race condition:

```java
// volatile chỉ áp dụng cho việc đọc/ghi chính biến tham chiếu;
// nó không biến các thao tác nội bộ của PriorityQueue thành thread-safe.
// private volatile PriorityQueue<Job> shared = new PriorityQueue<>();
```

Giải pháp là tổ chức đúng **đồng bộ và giao tiếp giữa các luồng**, không phụ thuộc thời gian nghỉ hoặc sự may mắn của một lần chạy thử.

## 4. Cách 1: bảo vệ PriorityQueue bằng một khóa chung

Nếu đã có `PriorityQueue` và ứng dụng cần tiếp tục dùng nó, có thể bảo vệ toàn bộ các thao tác truy cập bằng **cùng một khóa**.

### 4.1. Một lớp bao không để lộ queue gốc

Ví dụ sau dùng `synchronized` để bảo vệ `offer`, `poll` và thao tác tạo bản sao:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

final class LockedPriorityQueue<E> {
    private final Object lock = new Object();
    private final PriorityQueue<E> delegate;

    LockedPriorityQueue(Comparator<? super E> order) {
        delegate = new PriorityQueue<>(11, order);
    }

    void offer(E item) {
        synchronized (lock) {
            delegate.offer(item);
        }
    }

    E poll() {
        synchronized (lock) {
            return delegate.poll();
        }
    }

    int size() {
        synchronized (lock) {
            return delegate.size();
        }
    }

    List<E> snapshotInPriorityOrder() {
        synchronized (lock) {
            PriorityQueue<E> copy = new PriorityQueue<>(delegate);
            List<E> ordered = new ArrayList<>(copy.size());

            while (!copy.isEmpty()) {
                ordered.add(copy.poll());
            }
            return ordered;
        }
    }
}
```

Các điểm quan trọng:

1. `delegate` là `private`, không trả tham chiếu tới queue gốc cho mã bên ngoài.
2. Mọi phương thức tương tác với queue đều đồng bộ bằng **chính đối tượng `lock`**.
3. `snapshotInPriorityOrder()` sao chép queue khi đang giữ khóa, rồi lấy dần trên bản sao theo ưu tiên; không trả iterator của queue gốc.
4. `new PriorityQueue<>(delegate)` giữ comparator khi sao chép từ `PriorityQueue`; bản sao chứa các **tham chiếu phần tử** ban đầu, không sao chép sâu từng đối tượng.
5. Các thao tác trong ví dụ là **không chờ**: `poll()` trả `null` nếu rỗng. Nếu cần consumer chờ công việc, `PriorityBlockingQueue` thường đơn giản hơn việc tự thiết kế vòng chờ bằng `wait/notify`.

Lớp bao chỉ có ý nghĩa khi **tất cả nơi truy cập** dùng qua nó. Nếu vẫn có chỗ gọi thẳng `delegate.offer(...)` hoặc giữ iterator bên ngoài khóa, điều kiện an toàn luồng bị phá vỡ.

### 4.2. Phải đồng bộ cả chuỗi thao tác cần nhất quán

Đoạn sau tuy gọi hai phương thức riêng lẻ có khóa nhưng **không** tạo một giao dịch chung:

```java
// Không nên dựa vào kết quả size() để quyết định poll()
// khi các luồng khác vẫn đang offer/poll.
if (safeQueue.size() > 0) {
    Job job = safeQueue.poll(); // Vẫn có thể trả null.
}
```

Nếu chỉ cần lấy một phần tử khi có, cách tốt hơn là gọi **một phương thức `poll()`** rồi kiểm tra chính kết quả trả về:

```java
Job job = safeQueue.poll();
if (job != null) {
    process(job);
}
```

Với quy tắc phức tạp đòi hỏi “kiểm tra một điều kiện và sửa queue trong cùng một thời điểm”, hãy định nghĩa **một phương thức của lớp bao** và thực hiện tất cả các bước dưới một khóa. Không ghép các phương thức đã đồng bộ riêng rẽ từ bên ngoài rồi tưởng cả chuỗi cũng nguyên tử.

### 4.3. Đồng bộ không đồng nghĩa với chờ đúng cách

Nếu dùng `wait()`/`notifyAll()` để tạo hàng đợi chặn thủ công, chương trình còn phải xử lý **spurious wakeup**, điều kiện chờ bằng vòng `while`, `InterruptedException`, thông báo khi thêm phần tử và vòng đời đóng queue. Đây là công việc dễ sai và thường không cần thiết.

Với producer/consumer thực sự chạy đồng thời, ưu tiên API concurrency có sẵn thay vì tự phát minh cơ chế chờ.

## 5. Cách 2: sử dụng PriorityBlockingQueue khi có nhiều luồng

`java.util.concurrent.PriorityBlockingQueue<E>` là một **`BlockingQueue` an toàn luồng** được sắp xếp theo thứ tự ưu tiên. Nó là lựa chọn tiêu chuẩn khi có nhiều producer/consumer cùng truy cập hàng đợi ưu tiên.

```java
import java.util.concurrent.PriorityBlockingQueue;

PriorityBlockingQueue<Integer> queue = new PriorityBlockingQueue<>();

queue.offer(30);
queue.offer(10);
queue.offer(20);

System.out.println(queue.take()); // 10
```

Điểm khác biệt trọng tâm:

- Các thao tác riêng lẻ như `offer`, `poll` và `take` được thiết kế để dùng an toàn giữa các luồng.
- `take()` **chờ khi queue rỗng** và có thể bị ngắt bằng `InterruptedException`.
- `poll()` trả ngay phần tử đầu hoặc `null` nếu rỗng.
- `PriorityBlockingQueue` dùng thứ tự tự nhiên của phần tử hoặc một `Comparator` được cung cấp.
- Các phần tử cùng mức ưu tiên **không được bảo đảm theo FIFO** nếu comparator không có quy tắc phụ.
- **Queue này không có giới hạn dung lượng cố định**: tham số `initialCapacity` chỉ quyết định sức chứa ban đầu của cấu trúc lưu trữ, không phải số phần tử tối đa.

### 5.1. So sánh các API quan trọng

| Tình huống | `PriorityQueue` | `PriorityBlockingQueue` |
| --- | --- | --- |
| Nhiều luồng gọi `offer/poll` | Cần đồng bộ bên ngoài | An toàn luồng cho từng thao tác |
| Chờ đến khi có phần tử | Không có `take()` | Có `take()` |
| `poll()` khi rỗng | Trả `null` | Trả `null` |
| Thứ tự ưu tiên | Theo comparator/natural order | Theo comparator/natural order |
| Đồng ưu tiên có FIFO? | Không | Không |
| Hàng đợi có giới hạn số phần tử? | Không | **Không** |
| `put(e)` chờ có chỗ trống | Không có `put` | **Không chờ vì sức chứa**; queue không bị chặn theo capacity |
| Iterator | Không an toàn khi sửa đồng thời nếu thiếu khóa ngoài | *Weakly consistent*, không bảo đảm thứ tự ưu tiên |
| Chuỗi thao tác kiểm tra rồi lấy có nguyên tử? | Không, trừ khi tự khóa cả chuỗi | **Không** chỉ vì từng thao tác an toàn |

Một lưu ý quan trọng: `PriorityBlockingQueue` có thể giúp nhiều luồng làm việc với hàng đợi an toàn, nhưng **không tự làm logic xử lý từng công việc trở nên thread-safe**. Nếu các công việc cùng sửa một tài nguyên chia sẻ, tài nguyên đó vẫn cần cơ chế bảo vệ thích hợp.

### 5.2. Capacity không phải backpressure

Constructor:

```java
PriorityBlockingQueue<Integer> queue =
    new PriorityBlockingQueue<>(100);
```

**`100` là dung lượng ban đầu, không phải giới hạn 100 phần tử.** Queue vẫn có thể tăng kích thước nếu producer thêm nhanh hơn consumer xử lý. Các thao tác `put` và `offer` không tạo **backpressure theo dung lượng** như một hàng đợi chặn có giới hạn.

Nếu hệ thống cần giới hạn bộ nhớ và tốc độ tiếp nhận công việc:

- Nếu **không cần ưu tiên**, cân nhắc `ArrayBlockingQueue` hoặc một `BlockingQueue` có giới hạn phù hợp.
- Nếu **cần cả ưu tiên và giới hạn**, phải thiết kế thêm cơ chế quota/semaphore, chính sách từ chối, kiểm soát producer hoặc một triển khai hàng đợi ưu tiên có giới hạn được kiểm chứng.
- Không dùng `size() < limit` rồi `offer(...)` như một biện pháp giới hạn an toàn khi nhiều producer chạy song song; chuỗi kiểm tra/thêm không nguyên tử và có thể vượt giới hạn.

Việc chọn cấu trúc dữ liệu cần đồng thời xét yêu cầu **ưu tiên**, **đồng thời**, **chờ khi rỗng** và **giới hạn bộ nhớ**, vì không phải một queue chuẩn nào cũng đáp ứng cả bốn yếu tố.

## 6. Chương trình Java đầy đủ: hai producer và thứ tự ưu tiên

Ví dụ dùng `ExecutorService`, `Future` và `PriorityBlockingQueue`. Hai producer thêm công việc qua các luồng của executor; sau khi cả hai hoàn tất, chương trình lấy ra theo thứ tự ưu tiên.

Để có kết quả dễ kiểm chứng, mỗi công việc mang ba thông tin: tên, mức ưu tiên và số thứ tự làm **tie-breaker**. **Số ưu tiên nhỏ hơn được xử lý trước**.

Tạo tệp `PriorityQueueConcurrencyDemo.java`:

```java
import java.util.Comparator;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.PriorityBlockingQueue;

public class PriorityQueueConcurrencyDemo {

    static final class Job {
        final String name;
        final int priority;
        final long sequence;

        Job(String name, int priority, long sequence) {
            this.name = name;
            this.priority = priority;
            this.sequence = sequence;
        }
    }

    static final Comparator<Job> ORDER =
        Comparator.comparingInt((Job j) -> j.priority)
                  .thenComparingLong(j -> j.sequence);

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {

        // 11 là initialCapacity, KHÔNG phải capacity tối đa.
        PriorityBlockingQueue<Job> tasks =
                new PriorityBlockingQueue<>(11, ORDER);

        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            Future<?> producerA = workers.submit(() -> {
                tasks.offer(new Job("report", 3, 0));
                tasks.offer(new Job("payment", 1, 2));
            });

            Future<?> producerB = workers.submit(() -> {
                tasks.offer(new Job("security", 1, 1));
            });

            // Chờ các producer hoàn tất trước khi in thứ tự duyệt.
            producerA.get();
            producerB.get();

            System.out.println("size=" + tasks.size());

            for (int i = 0; i < 3; i++) {
                Job next = tasks.take();
                System.out.println(
                    next.name + ":p" + next.priority + ":s" + next.sequence
                );
            }

            // take() có thể chờ nếu queue chưa có phần tử.
            Future<Job> consumer = workers.submit(new Callable<Job>() {
                @Override
                public Job call() throws InterruptedException {
                    return tasks.take();
                }
            });

            tasks.offer(new Job("late", 0, 3));
            System.out.println("take=" + consumer.get().name);
        } finally {
            workers.shutdown();
        }
    }
}
```

Chạy bằng JDK 8 trở lên (dùng lambda và các phương thức tạo `Comparator` của Java 8):

```bash
javac PriorityQueueConcurrencyDemo.java
java PriorityQueueConcurrencyDemo
```

Kết quả dự kiến:

```text
size=3
security:p1:s1
payment:p1:s2
report:p3:s0
take=late
```

**Giải thích kỹ hơn:**

1. Hai producer có thể thực hiện xen kẽ, nhưng `PriorityBlockingQueue` bảo vệ các thao tác thêm khỏi race condition trên cấu trúc queue.
2. Hai lời gọi `Future.get()` đóng vai trò chờ producer kết thúc; lúc bắt đầu vòng lấy kết quả, cả ba công việc đã có trong queue.
3. Comparator xét `priority` trước, nên `security` và `payment` (ưu tiên 1) đứng trước `report` (ưu tiên 3).
4. Với cùng ưu tiên 1, comparator tiếp tục xét `sequence`, nên `security` (1) đứng trước `payment` (2). Không dựa vào thứ tự thread thực tế chạy hay thứ tự các lệnh `offer` xảy ra.
5. Sau ba lần `take`, queue rỗng. Một consumer nữa được submit và cuối cùng nhận công việc `late` khi công việc đó được thêm. Tùy lịch chạy, `take()` có thể thực sự chờ một khoảng hoặc thấy công việc đã có; cả hai đều đúng hợp đồng.
6. `shutdown()` dừng nhận tác vụ mới của executor. Chương trình dùng `Future.get()` để bảo đảm các tác vụ đã thực hiện, nên không dựa vào `Thread.sleep` để đồng bộ.

**Phân biệt ý nghĩa:** ví dụ chứng minh cách sử dụng API đồng thời một cách hợp lệ và minh họa thứ tự lấy ra khi các phần tử đã có đủ; nó không chứng minh các tác vụ tùy ý chạy qua queue luôn được xử lý đúng thứ tự ưu tiên theo thời điểm phát sinh ngoài đời.

## 7. “Thread-safe” không đồng nghĩa với nguyên tử cho nhiều thao tác

Ngay cả với `PriorityBlockingQueue`, thao tác ghép bên ngoài vẫn có thể gặp race:

```java
// Không coi đoạn này là một thao tác nguyên tử khi có consumer khác.
if (!tasks.isEmpty()) {
    Job head = tasks.peek();
    Job removed = tasks.poll();
    // head có thể không phải chính removed.
}
```

Trong khoảng giữa `peek` và `poll`, một luồng khác có thể lấy phần tử đầu hoặc thêm phần tử ưu tiên cao hơn. `size()`, `isEmpty()` và `peek()` mô tả trạng thái tại thời điểm được gọi, không “giữ chỗ” phần tử cho lời gọi tiếp theo.

Nếu cần lấy một phần tử:

```java
Job next = tasks.poll();
if (next != null) {
    process(next);
}
```

Nếu cần chờ có phần tử:

```java
Job next = tasks.take();
process(next);
```

Ở đây, **một lời gọi `poll()` hoặc `take()`** thực hiện việc chọn và loại bỏ đầu queue như một thao tác an toàn luồng. Phần `process(next)` xảy ra **sau khi công việc đã rời hàng đợi**: queue không tự bảo đảm công việc sẽ được hoàn tất, ghi nhận thành công hay xử lý đúng một lần nếu tiến trình gặp lỗi giữa chừng.

Nếu nghiệp vụ yêu cầu “kiểm tra trạng thái khác rồi lấy công việc” như một giao dịch, cần thiết kế cơ chế phối hợp riêng. Không nên gọi nhiều phương thức trên một concurrent collection và mặc định rằng cả nhóm lời gọi được khóa chung.

## 8. Các giới hạn khác vẫn tồn tại khi dùng PriorityBlockingQueue

### 8.1. Ưu tiên chỉ áp dụng giữa các phần tử đang ở trong queue

Giả sử consumer lấy công việc ưu tiên 5 trước, sau đó producer mới thêm công việc ưu tiên 1. Công việc ưu tiên 1 **không thể quay ngược thời gian** để được lấy trước một công việc đã rời queue.

Do đó:

- `PriorityBlockingQueue` bảo đảm việc **chọn phần tử đầu theo comparator trong thao tác lấy**, không cam kết một thứ tự toàn cục cho mọi công việc trong hệ thống.
- Việc nhiều consumer thực thi song song có thể làm một công việc ưu tiên thấp **hoàn tất trước** công việc ưu tiên cao đã được lấy sau đó, vì thời gian xử lý khác nhau.
- Một hệ thống nhận liên tục công việc ưu tiên cao có thể khiến công việc ưu tiên thấp chờ rất lâu. Queue không tự cung cấp cơ chế *aging* hay chống starvation ở mức nghiệp vụ.

Nếu muốn SLA công bằng giữa các mức ưu tiên, cần bổ sung chính sách lập lịch riêng và đo tải thực tế.

### 8.2. Thứ tự của các phần tử bằng nhau không được xác định

Khi comparator trả `0` cho hai công việc, `PriorityQueue` và `PriorityBlockingQueue` không bảo đảm chúng được lấy theo thứ tự thêm.

Giải pháp nếu cần quy tắc ổn định:

```java
Comparator<Job> order =
    Comparator.comparingInt((Job j) -> j.priority)
              .thenComparingLong(j -> j.sequence);
```

`sequence` có thể được cấp từ `AtomicLong.getAndIncrement()` khi nhận công việc. Tuy vậy, phải phân biệt **thứ tự cấp số** với **thứ tự thêm thực sự**: trong đa luồng, một luồng có thể được cấp số trước nhưng thực hiện `offer` sau luồng khác.

Nếu cần FIFO theo một điểm nhận cụ thể, hãy thiết kế thời điểm cấp sequence tại chính điểm tiếp nhận được phối hợp; không dùng giá trị cấp từ các luồng độc lập và suy ra một thứ tự toàn cục chưa được quy định.

### 8.3. Không thay đổi trường dùng để so sánh khi phần tử đang nằm trong heap

Ví dụ không nên làm:

```java
// Ví dụ rủi ro: nếu priority là trường mutable.
Job job = new Job("mail", 5, 1);
tasks.offer(job);

// Không đổi priority của job sau khi đưa vào heap
// (ví dụ job.priority = 0 nếu trường không phải final).
```

Heap không tự tổ chức lại chỉ vì nội dung đối tượng đã thay đổi. Cùng một rủi ro tồn tại với cả hai loại queue. Nếu cần thay đổi ưu tiên, hãy thiết kế đối tượng có trường so sánh bất biến và cập nhật thông qua một luồng thao tác được phối hợp rõ ràng (chẳng hạn hủy/lấy ra rồi thêm lại theo quy tắc phù hợp).

Trong ví dụ hoàn chỉnh, các trường `priority` và `sequence` là `final`, giúp thứ tự so sánh ổn định.

Comparator cũng cần nhất quán và an toàn khi được gọi trong bối cảnh nhiều luồng. Tránh comparator phụ thuộc vào trạng thái mutable dùng chung hoặc có tác dụng phụ.

### 8.4. Không dùng iterator để lấy công việc theo ưu tiên

```java
for (Job job : tasks) {
    // KHÔNG bảo đảm job xuất hiện theo thứ tự ưu tiên.
}
```

Iterator của `PriorityBlockingQueue` là *weakly consistent*: có thể duyệt trong lúc các luồng khác thay đổi queue mà không dùng mô hình fail-fast của `PriorityQueue`, nhưng **không hứa hẹn thứ tự ưu tiên** hoặc một bản chụp bất biến của toàn bộ trạng thái theo thời gian.

Với `PriorityQueue`, iterator cũng **không** được bảo đảm duyệt theo thứ tự ưu tiên, đồng thời không được tự ý duyệt khi luồng khác sửa nếu thiếu khóa ngoài.

Nếu muốn **xử lý** công việc theo ưu tiên, dùng `poll`/`take`. Nếu muốn **chụp báo cáo theo ưu tiên** mà không làm mất công việc, cần tạo bản sao/snapshot phù hợp với cơ chế đồng bộ rồi lấy phần tử từ bản sao, như `snapshotInPriorityOrder()` ở phần 4.

### 8.5. Thêm quá nhanh có thể làm cạn bộ nhớ

Vì `PriorityBlockingQueue` không giới hạn số phần tử, producer có thể tích lũy công việc nhanh hơn consumer giải quyết. Việc này có thể làm tăng áp lực GC, độ trễ, bộ nhớ chiếm dụng hoặc dẫn đến lỗi tài nguyên.

Các biện pháp thường dùng gồm giới hạn tốc độ producer, giới hạn số yêu cầu đang chờ, quan sát độ sâu queue, cơ chế từ chối công việc và cơ chế phục hồi. **Thread safety chỉ giải quyết truy cập đồng thời vào cấu trúc dữ liệu**, không tự giải quyết quá tải.

## 9. Java Memory Model và đồng bộ trạng thái công việc

Chủ đề an toàn luồng liên quan hai lớp vấn đề khác nhau:

1. **An toàn của cấu trúc queue:** có thể thêm/lấy mà không làm hỏng heap hoặc vi phạm tính nhất quán nội bộ hay không?
2. **An toàn của dữ liệu công việc:** các trường của đối tượng `Job` và trạng thái khác được các luồng nhìn thấy, sửa và phối hợp ra sao?

Với `PriorityQueue` được bảo vệ bằng `synchronized`, các thao tác `unlock` và `lock` trên **cùng monitor** cung cấp quan hệ *happens-before* cần thiết theo Java Memory Model. Nhưng người dùng phải tuân thủ cùng cơ chế khóa đó ở mọi nơi liên quan.

Với `PriorityBlockingQueue` (một `BlockingQueue` trong `java.util.concurrent`), hợp đồng memory-consistency của concurrent collection giúp các hành động của producer **trước khi đặt một đối tượng vào queue** được nhìn thấy thích hợp bởi consumer **sau khi lấy/tiếp cận đối tượng đó**. Điều này hỗ trợ truyền công việc giữa các luồng.

Tuy nhiên, nếu sau khi `offer(job)`, producer còn sửa các trường mutable của `job` trong khi consumer đang đọc, queue không bảo vệ những truy cập mới này. Nên thiết kế đối tượng công việc bất biến khi có thể hoặc dùng đồng bộ thích hợp cho trạng thái mutable.

### Một lỗi thiết kế phổ biến

```java
// Không nên:
// 1. Producer offer(job).
// 2. Producer sửa các trường của job không có đồng bộ.
// 3. Consumer take() rồi đọc các trường ấy.
// Việc queue thread-safe không làm bước 2 và 3 tự an toàn.
```

Đừng nhầm **truyền đối tượng an toàn qua queue** với **quyền sửa vô điều kiện một đối tượng từ nhiều luồng**.

## 10. Khi nào chọn cấu trúc nào?

| Nhu cầu | Lựa chọn nên cân nhắc | Giới hạn còn lại |
| --- | --- | --- |
| Thuật toán đơn luồng cần lấy phần tử theo ưu tiên | `PriorityQueue` | Không tự an toàn luồng |
| Một queue ưu tiên đã có, ít điểm truy cập, cần đồng bộ | `PriorityQueue` được bao bằng một khóa chung | Phải khóa mọi thao tác và chuỗi thao tác liên quan; không có `take` sẵn |
| Nhiều producer/consumer, cần chờ khi rỗng và lấy theo ưu tiên | `PriorityBlockingQueue` | Không có giới hạn dung lượng; không bảo đảm FIFO khi đồng ưu tiên |
| Nhiều producer/consumer, cần giới hạn số phần tử, không yêu cầu ưu tiên | `ArrayBlockingQueue` | Không sắp xếp phần tử theo ưu tiên |
| Cần đồng thời **ưu tiên và giới hạn đang chờ** | Thiết kế queue ưu tiên cộng cơ chế admission/backpressure được kiểm chứng | Phức tạp hơn, cần xác định rõ nguyên tắc nguyên tử và vòng đời |

Không nên dùng `Collections.synchronizedCollection(new PriorityQueue<>())` rồi ép kết quả thành `Queue`. Phương thức đó trả về wrapper theo giao diện `Collection`, không phải một API tạo `Queue` đồng bộ với đầy đủ ngữ nghĩa `Queue`. Khi cần duy trì `Queue` và các thao tác như `poll`, một lớp bao riêng hoặc `PriorityBlockingQueue` sẽ rõ ràng hơn.

Nếu dùng `PriorityBlockingQueue` làm *work queue* trong `ThreadPoolExecutor`, cần bảo đảm các đối tượng `Runnable` thực sự được đặt vào queue có cách so sánh hợp lệ. Đặc biệt, `submit(...)` thường đóng gói tác vụ trong một `FutureTask`; việc `Runnable` gốc có mức ưu tiên không có nghĩa wrapper được tạo ra sẽ tự so sánh được. Không tích hợp hai API này chỉ bằng một phép ép kiểu, mà cần thiết kế chiến lược comparator/wrapper tác vụ thích hợp.

## 11. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Hai luồng cùng `offer` vào `PriorityQueue` thường | Heap và trạng thái nội bộ không được đồng bộ | Khóa toàn bộ truy cập hoặc dùng `PriorityBlockingQueue` |
| Dùng `volatile PriorityQueue` và tin rằng an toàn | `volatile` không khóa các thao tác nội bộ | Dùng monitor chung hoặc concurrent collection |
| Gọi `size`/`isEmpty` rồi `remove` từ hai consumer | Kiểm tra và lấy không nguyên tử | Dùng `poll`/`take`; nếu cần giao dịch nhiều bước, thiết kế khóa thích hợp |
| Duyệt iterator và tin rằng đã sắp xếp theo ưu tiên | Iterator không có hợp đồng duyệt theo thứ tự đầu heap | Lấy bằng `poll`/`take` hoặc sắp xếp snapshot |
| Tin rằng `PriorityBlockingQueue(100)` chỉ chứa 100 phần tử | `100` chỉ là dung lượng ban đầu | Có chiến lược backpressure riêng |
| Tin `take()` bảo đảm tác vụ hoàn tất | `take` chỉ lấy khỏi queue | Thiết kế retry, idempotency và xử lý lỗi nghiệp vụ |
| Thay đổi priority của phần tử đang nằm trong heap | Heap không tự tổ chức lại khi khóa so sánh bị sửa | Dùng khóa so sánh bất biến và thao tác cập nhật có kiểm soát |
| Cho rằng cùng priority thì vào trước ra trước | Tie-breaking không được bảo đảm | Thêm tiêu chí sequence có ngữ nghĩa rõ ràng |
| Cho rằng tất cả task ưu tiên cao đều hoàn thành trước | Có xử lý song song, thời điểm đến khác nhau | Tách thứ tự lấy công việc khỏi thứ tự hoàn tất |
| Cho rằng queue thread-safe thì Job mutable cũng thread-safe | Queue chỉ bảo vệ cấu trúc và việc truyền phần tử | Dùng dữ liệu bất biến hoặc đồng bộ trạng thái Job |

## 12. Bài tập tự kiểm tra

Xét chương trình:

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.concurrent.PriorityBlockingQueue;

class Exercise {
    static final class Item {
        final String name;
        final int priority;

        Item(String name, int priority) {
            this.name = name;
            this.priority = priority;
        }
    }

    static final Comparator<Item> ORDER =
        Comparator.comparingInt((Item item) -> item.priority);
}
```

**Câu hỏi:**

1. Nếu hai luồng gọi `offer` đồng thời trên cùng một `PriorityQueue<Item>` không có khóa ngoài, ta có thể dựa vào tính đúng đắn của heap không?
2. Nếu dùng `PriorityBlockingQueue<Item>`, mỗi lần gọi `offer` hoặc `poll` có an toàn luồng không? Vậy `if (!q.isEmpty()) q.remove()` có phải một giao dịch nguyên tử không?
3. Với `priority` càng nhỏ càng quan trọng, giữa hai item có `priority == 1`, queue có bảo đảm vào trước ra trước không?
4. `new PriorityBlockingQueue<Item>(10, Exercise.ORDER)` có từ chối item thứ 11 chỉ vì tham số `10` không?
5. Nếu muốn consumer chờ khi queue rỗng, nên dùng `poll()` hay `take()`? Cần xét ngoại lệ nào?
6. Khi duyệt `for (Item item : queue)`, kết quả có chắc theo thứ tự ưu tiên không?
7. Nếu một item có priority thấp đã được lấy và đang xử lý, sau đó một item priority cao hơn mới đến, queue có thể “lấy lại” item đã phát cho consumer không?
8. Một công việc được lấy bằng `take()` rồi ném exception trong lúc xử lý. Hàng đợi có tự đưa nó trở lại và bảo đảm xử lý đúng một lần không?

**Đáp án và giải thích:**

1. **Không.** `PriorityQueue` không thread-safe; mọi truy cập đọc/ghi cần phối hợp đúng khi có sửa đồng thời.
2. **Có** cho từng thao tác được `PriorityBlockingQueue` bảo vệ. **Không** cho cả chuỗi; luồng khác có thể làm queue rỗng giữa lần kiểm tra và `remove()`.
3. **Không.** Comparator chỉ trả về cùng mức ưu tiên, không có hợp đồng FIFO. Cần tiêu chí phụ nếu muốn thứ tự xác định.
4. **Không.** `10` là sức chứa ban đầu, queue không bị giới hạn theo tham số ấy.
5. Dùng `take()` nếu cần chờ phần tử xuất hiện; nó có thể ném `InterruptedException` khi luồng bị ngắt trong lúc chờ.
6. **Không.** Iterator không bảo đảm thứ tự ưu tiên ở cả `PriorityQueue` và `PriorityBlockingQueue`.
7. **Không.** Queue quyết định giữa những phần tử hiện diện khi lấy; nó không thể thu hồi tác vụ đã được phát ra chỉ vì có ưu tiên cao hơn đến sau.
8. **Không.** Queue không cung cấp transaction/acknowledgement hoặc exactly-once processing. Cần cơ chế xử lý lỗi, retry, idempotency và giám sát riêng.

## 13. Tài liệu tham khảo

- [Java SE API — PriorityQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html): ghi rõ cấu trúc không đồng bộ, thứ tự head, đặc điểm iterator và các thao tác cơ bản.
- [Java SE API — PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): an toàn luồng, độ ưu tiên, tie-breaking, capacity và iterator.
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): hợp đồng `take`/`put` và hiệu ứng về memory consistency.
- [Java SE API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): lựa chọn queue có giới hạn dung lượng khi không cần ưu tiên.
- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): tổ chức worker và lựa chọn work queue.
- [JLS 17.4 — Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4): quan hệ happens-before và các quy tắc phối hợp luồng.

**Ghi nhớ:** `PriorityQueue` phù hợp cho thuật toán ưu tiên đơn luồng, nhưng **không an toàn khi nhiều luồng thao tác mà không có đồng bộ**. Nếu cần nhiều producer/consumer và consumer chờ khi rỗng, ưu tiên `PriorityBlockingQueue`; nhớ rằng nó **không giới hạn dung lượng**, không bảo đảm FIFO với cùng độ ưu tiên và không làm các chuỗi thao tác hoặc dữ liệu công việc mutable trở nên nguyên tử. Thiết kế queue đồng thời phải đi cùng quản lý tải, quy tắc ưu tiên và kiểm thử đúng hợp đồng.
