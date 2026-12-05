# ArrayBlockingQueue và dung lượng cố định

## 1. Bối cảnh và mục tiêu

`BlockingQueue` là một hàng đợi an toàn luồng trong `java.util.concurrent`, hỗ trợ các thao tác chờ khi hàng đợi rỗng hoặc đầy. `ArrayBlockingQueue` là implementation có **dung lượng cố định**, lưu phần tử trong một mảng và xử lý theo nguyên tắc FIFO (vào trước, ra trước).

Đây là API được đưa vào từ Java 5 và vẫn hữu ích trong Java hiện đại cho mô hình producer-consumer, giới hạn lượng công việc chờ, điều tiết tải và xây dựng hàng đợi hữu hạn cho `ThreadPoolExecutor`.

Điểm quan trọng của dung lượng cố định là ứng dụng biết trước số phần tử tối đa có thể nằm trong queue. Khi queue đầy, producer có thể chờ, thử lại sau một khoảng thời gian hoặc nhận tín hiệu từ chối tùy thao tác được chọn.

Sau bài học, bạn có thể:

- Tạo `ArrayBlockingQueue` với dung lượng và chính sách fairness phù hợp.
- Phân biệt `add`, `offer`, `put` và các overload có timeout.
- Phân biệt `remove`, `poll`, `take` và cách xử lý queue rỗng.
- Xây dựng producer-consumer có giới hạn bộ đệm.
- Hiểu backpressure, interruption và giới hạn bộ nhớ của queue.
- Dùng `ArrayBlockingQueue` làm work queue cho `ThreadPoolExecutor`.

## 2. Đặc điểm của ArrayBlockingQueue

`ArrayBlockingQueue<E>` có các đặc điểm chính:

| Đặc điểm | Ý nghĩa |
| --- | --- |
| Dung lượng hữu hạn | Số phần tử không thể vượt quá capacity được truyền khi tạo queue. |
| FIFO | Phần tử được lấy ra theo thứ tự thêm vào. |
| An toàn luồng | Nhiều producer và consumer có thể dùng chung queue. |
| Hỗ trợ blocking | Producer có thể chờ khi queue đầy; consumer có thể chờ khi queue rỗng. |
| Không nhận `null` | Không thể thêm phần tử `null`. |
| Dung lượng không đổi | Không tự tăng hoặc giảm capacity trong vòng đời queue. |
| Có tùy chọn fairness | Có thể chọn thứ tự phục vụ các luồng producer/consumer đang chờ. |

Queue được tạo với một mảng có kích thước cố định. Khi một consumer lấy phần tử, vị trí đó có thể được dùng lại cho phần tử mới; queue không cần dịch chuyển toàn bộ phần tử còn lại như một số cách cài đặt danh sách đơn giản.

Ví dụ tạo queue chứa tối đa ba phần tử:

~~~java
BlockingQueue<String> queue =
        new ArrayBlockingQueue<String>(3);

queue.add("A");
queue.add("B");
queue.add("C");

System.out.println(queue.size()); // 3
~~~

Capacity phải lớn hơn 0. Truyền capacity bằng 0 hoặc số âm làm constructor ném `IllegalArgumentException`:

~~~java
// Không hợp lệ:
// BlockingQueue<String> queue = new ArrayBlockingQueue<String>(0);
~~~

Không thể gọi một phương thức resize để tăng capacity sau khi tạo. Nếu yêu cầu dung lượng thay đổi theo thời gian, cần chọn một implementation khác hoặc tạo queue mới và chuyển dữ liệu theo một quy trình đồng bộ phù hợp.

## 3. Thêm phần tử: add, offer và put

`BlockingQueue` cung cấp nhiều cách thêm phần tử. Chúng khác nhau ở hành vi khi queue đã đầy:

| Phương thức | Khi queue còn chỗ | Khi queue đầy |
| --- | --- | --- |
| `add(e)` | Thêm phần tử và trả `true`. | Ném `IllegalStateException`. |
| `offer(e)` | Thêm phần tử và trả `true`. | Trả `false` ngay, không chờ. |
| `put(e)` | Thêm phần tử. | Chờ đến khi có chỗ; có thể bị interrupt. |
| `offer(e, timeout, unit)` | Thêm phần tử nếu còn chỗ. | Chờ tối đa thời gian chỉ định; trả `false` nếu hết thời gian mà vẫn đầy. |

### 3.1. Dùng add khi queue phải còn chỗ

~~~java
BlockingQueue<Integer> queue = new ArrayBlockingQueue<Integer>(2);

queue.add(10);
queue.add(20);

// Ném IllegalStateException vì queue đã đầy.
// queue.add(30);
~~~

`add` phù hợp khi queue đầy là một điều kiện bất thường mà caller muốn nhận ngay bằng exception.

### 3.2. Dùng offer để thử thêm không chờ

~~~java
BlockingQueue<Integer> queue = new ArrayBlockingQueue<Integer>(2);

boolean first = queue.offer(10);
boolean second = queue.offer(20);
boolean third = queue.offer(30);

System.out.println(first);  // true
System.out.println(second); // true
System.out.println(third);  // false
~~~

`offer` hữu ích khi luồng gửi không được phép bị chặn, ví dụ luồng xử lý request cần quyết định nhanh có nhận thêm công việc hay trả trạng thái quá tải.

### 3.3. Dùng put để tạo backpressure

~~~java
BlockingQueue<Integer> queue = new ArrayBlockingQueue<Integer>(2);

queue.put(10);
queue.put(20);

// Luồng gọi sẽ chờ tại đây cho tới khi consumer lấy bớt phần tử.
queue.put(30);
~~~

`put` tạo cơ chế backpressure tự nhiên: khi consumer không theo kịp, producer bị chặn và tốc độ tạo công việc giảm theo. Đây là cách hữu ích trong pipeline nội bộ, nhưng không nên chặn một luồng nhạy cảm về độ trễ nếu ứng dụng cần phản hồi nhanh.

### 3.4. Dùng offer có timeout

~~~java
boolean accepted = queue.offer(
        30,
        500,
        TimeUnit.MILLISECONDS);

if (!accepted) {
    System.out.println("Queue vẫn đầy sau 500 ms");
}
~~~

Overload có timeout cho producer một khoảng chờ hữu hạn. Nó tránh cả hai thái cực: chờ vô thời hạn như `put` hoặc từ chối tức thì như `offer(e)`.

Các phương thức chờ như `put` và `offer(e, timeout, unit)` có thể ném `InterruptedException`. Nếu không thể xử lý interrupt tại chỗ, khôi phục cờ interrupt trước khi kết thúc hoặc truyền tín hiệu lên tầng gọi:

~~~java
try {
    queue.put(item);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

## 4. Lấy phần tử: remove, poll và take

Các phương thức lấy phần tử cũng có chính sách khác nhau khi queue rỗng:

| Phương thức | Khi queue có phần tử | Khi queue rỗng |
| --- | --- | --- |
| `remove()` | Lấy và xóa phần tử đầu queue. | Ném `NoSuchElementException`. |
| `poll()` | Lấy và xóa phần tử đầu queue. | Trả `null` ngay. |
| `take()` | Lấy và xóa phần tử đầu queue. | Chờ đến khi có phần tử; có thể bị interrupt. |
| `poll(timeout, unit)` | Lấy phần tử nếu có. | Chờ tối đa thời gian; trả `null` nếu hết thời gian. |

Ví dụ:

~~~java
BlockingQueue<String> queue =
        new ArrayBlockingQueue<String>(3);

queue.put("first");
queue.put("second");

System.out.println(queue.take()); // first
System.out.println(queue.poll()); // second
System.out.println(queue.poll()); // null
~~~

`take` phù hợp với consumer cần chờ công việc. `poll` phù hợp khi consumer muốn kiểm tra ngay và tiếp tục công việc khác nếu queue đang rỗng. Overload có timeout hữu ích khi consumer muốn chờ một khoảng hữu hạn rồi thực hiện xử lý dự phòng.

Không dùng `null` làm phần tử báo kết thúc trong `BlockingQueue` vì queue không cho phép `null`. Hãy dùng một sentinel có kiểu hợp lệ, hoặc cơ chế shutdown riêng của ứng dụng.

## 5. Xem phần tử mà không lấy ra

Hai phương thức kiểm tra phần tử đầu queue:

| Phương thức | Queue có phần tử | Queue rỗng |
| --- | --- | --- |
| `element()` | Trả phần tử đầu nhưng không xóa. | Ném `NoSuchElementException`. |
| `peek()` | Trả phần tử đầu nhưng không xóa. | Trả `null`. |

Ví dụ:

~~~java
BlockingQueue<String> queue =
        new ArrayBlockingQueue<String>(2);

queue.offer("A");
System.out.println(queue.peek()); // A
System.out.println(queue.size()); // 1
System.out.println(queue.poll()); // A
~~~

Kết quả `peek` chỉ là quan sát tại một thời điểm. Trong môi trường nhiều luồng, một consumer khác có thể lấy phần tử ngay sau khi `peek` trả về. Vì vậy, không dùng cặp thao tác `peek` rồi `poll` như một giao dịch; nếu cần lấy phần tử, hãy gọi trực tiếp `take` hoặc `poll`.

## 6. Dung lượng cố định và backpressure

Giả sử queue có capacity là 100:

- Tối đa 100 phần tử chờ trong queue.
- Khi queue có 100 phần tử, thao tác `offer` trả `false`.
- Thao tác `put` chờ cho tới khi consumer lấy bớt phần tử.
- Thao tác `offer` có timeout chờ trong giới hạn đã đặt.

Đây là cơ chế điều tiết tải giữa producer và consumer:

~~~text
Producer(s)
    |
    | put(item)
    v
+---------------------------+
| ArrayBlockingQueue        |
| capacity = 3              |
| [A] [B] [C]               |
+---------------------------+
    |
    | take()
    v
Consumer(s)

Queue đầy -> producer chờ
Consumer lấy phần tử -> producer có thể thêm tiếp
~~~

Bounded queue ngăn số lượng phần tử chờ tăng không giới hạn. Tuy nhiên, capacity giới hạn **số phần tử**, không trực tiếp giới hạn số byte. Nếu mỗi phần tử giữ một payload rất lớn, queue chỉ chứa vài phần tử vẫn có thể tiêu thụ nhiều heap. Hãy cân nhắc cả kích thước dữ liệu, số producer, số consumer và thời gian xử lý.

### 6.1. Chọn capacity

Không có một capacity tối ưu cho mọi hệ thống. Khi chọn, hãy xét:

1. **Tốc độ đầu vào:** số công việc producer tạo trong một đơn vị thời gian.
2. **Tốc độ xử lý:** số công việc consumer hoàn tất trong cùng đơn vị thời gian.
3. **Burst:** lượng công việc có thể đến dồn dập trong một khoảng ngắn.
4. **Bộ nhớ mỗi phần tử:** dữ liệu queue giữ trực tiếp hoặc gián tiếp.
5. **Độ trễ cho phép:** queue càng dài, thời gian chờ trước khi xử lý có thể càng lớn.
6. **Chính sách quá tải:** chờ, từ chối, thử lại hay giảm tốc độ nhận.

Capacity lớn hấp thụ burst tốt hơn nhưng có thể giữ nhiều công việc và tăng độ trễ. Capacity nhỏ phát hiện quá tải sớm nhưng producer có thể bị chặn hoặc từ chối thường xuyên hơn.

### 6.2. remainingCapacity không phải chỗ đặt trước

`remainingCapacity()` trả số phần tử có thể thêm vào mà không phải chờ tại thời điểm gọi:

~~~java
int available = queue.remainingCapacity();
System.out.println("Còn chỗ: " + available);
~~~

Trong hệ thống nhiều luồng, kết quả chỉ là ảnh chụp tại thời điểm quan sát. Producer khác có thể thêm phần tử ngay sau đó; consumer cũng có thể lấy phần tử đồng thời. Không viết logic kiểu “kiểm tra còn chỗ rồi chắc chắn add thành công” mà không xử lý cạnh tranh. Hãy gọi trực tiếp `offer` hoặc `put` và xử lý kết quả/interrupt.

## 7. Producer-consumer với ArrayBlockingQueue

Ví dụ sau có một producer tạo mười số và một consumer xử lý tuần tự. Queue chỉ chứa tối đa ba phần tử, nên producer sẽ phải chờ khi consumer chưa lấy kịp.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class ProducerConsumerDemo {
    private static final int STOP = -1;

    public static void main(String[] args) {
        final BlockingQueue<Integer> queue =
                new ArrayBlockingQueue<Integer>(3);

        Thread producer = new Thread(new Runnable() {
            public void run() {
                try {
                    for (int i = 1; i <= 10; i++) {
                        queue.put(Integer.valueOf(i));
                        System.out.println("Produced " + i);
                    }
                    queue.put(Integer.valueOf(STOP));
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "producer");

        Thread consumer = new Thread(new Runnable() {
            public void run() {
                try {
                    while (true) {
                        int value = queue.take().intValue();
                        if (value == STOP) {
                            break;
                        }
                        System.out.println("Consumed " + value);
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "consumer");

        producer.start();
        consumer.start();

        try {
            producer.join();
            consumer.join();
        } catch (InterruptedException e) {
            producer.interrupt();
            consumer.interrupt();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

`STOP` là sentinel có kiểu `Integer` hợp lệ, được thêm sau khi producer đã gửi hết dữ liệu. Consumer kết thúc khi lấy được sentinel. Trong ứng dụng thực tế có nhiều consumer, cần gửi đủ tín hiệu kết thúc cho từng consumer hoặc dùng một giao thức shutdown khác; một sentinel chỉ đánh thức và kết thúc một consumer.

Ví dụ tập trung vào luồng chạy bình thường. Nếu producer có thể bị hủy hoặc thất bại giữa chừng, ứng dụng cần một giao thức báo lỗi/kết thúc riêng để consumer không chờ mãi trong `take()`.

## 8. Fairness: công bằng giữa các luồng đang chờ

Constructor cơ bản:

~~~java
BlockingQueue<String> queue =
        new ArrayBlockingQueue<String>(10);
~~~

Mặc định, fairness là `false`. Có thể bật fairness:

~~~java
BlockingQueue<String> fairQueue =
        new ArrayBlockingQueue<String>(10, true);
~~~

Tham số `fair` điều khiển thứ tự phục vụ các luồng producer/consumer đang chờ khóa của queue:

- `false`: không cam kết thứ tự FIFO giữa các luồng đang chờ; thường có thông lượng cao hơn.
- `true`: các luồng đang chờ được phục vụ theo thứ tự FIFO, giúp giảm biến động thời gian chờ và nguy cơ một luồng bị bỏ đói.

**Fairness giữa các luồng khác với FIFO của phần tử.** `ArrayBlockingQueue` luôn giữ thứ tự phần tử FIFO. Tham số fairness quyết định cách các luồng đang tranh quyền thao tác được phục vụ, không thay đổi thứ tự dữ liệu trong queue.

Fairness có thể làm giảm thông lượng do việc điều phối chặt chẽ hơn. Chỉ bật khi tính công bằng hoặc độ ổn định thời gian chờ quan trọng với workload; nếu ưu tiên thông lượng và không có dấu hiệu starvation, mặc định thường phù hợp hơn.

## 9. Thao tác bổ sung: drainTo và iterator

### 9.1. Lấy nhiều phần tử bằng drainTo

`drainTo` chuyển các phần tử hiện có từ queue sang một collection đích:

~~~java
BlockingQueue<Integer> queue =
        new ArrayBlockingQueue<Integer>(10);
queue.add(1);
queue.add(2);
queue.add(3);

List<Integer> batch = new ArrayList<Integer>();
int moved = queue.drainTo(batch, 2);

System.out.println(moved); // 2
System.out.println(batch); // [1, 2]
System.out.println(queue); // [3]
~~~

`drainTo(target, maxElements)` hữu ích khi consumer muốn xử lý theo lô để giảm chi phí gọi API hoặc I/O. Collection đích không được là chính queue nguồn. Nếu thao tác thêm vào collection đích ném exception, việc chuyển có thể chỉ hoàn tất một phần; không xem đây là transaction hai collection.

### 9.2. Iterator không phải snapshot đồng bộ

Iterator của `ArrayBlockingQueue` là weakly consistent:

- Không ném `ConcurrentModificationException` chỉ vì queue bị thay đổi đồng thời.
- Có thể phản ánh một số thay đổi xảy ra sau khi iterator được tạo.
- Không đại diện cho một snapshot bất biến của toàn bộ queue tại một thời điểm.

Vì vậy, không dùng iterator để quyết định chính xác queue còn bao nhiêu phần tử hoặc để thực hiện một chuỗi thao tác cần tính nguyên tử. Dùng các thao tác queue chuyên biệt như `take`, `poll`, `drainTo` và xử lý kết quả của chúng.

## 10. Dùng ArrayBlockingQueue trong ThreadPoolExecutor

`ThreadPoolExecutor` có thể dùng `ArrayBlockingQueue<Runnable>` làm work queue hữu hạn:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,  // corePoolSize
        8,  // maximumPoolSize
        60L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<Runnable>(200),
        new ThreadPoolExecutor.AbortPolicy());
~~~

Khi submit tác vụ, quy trình khái quát của `ThreadPoolExecutor` là:

1. Nếu số worker đang chạy ít hơn `corePoolSize`, executor ưu tiên tạo worker để chạy tác vụ.
2. Khi đã đạt core size, executor thử đưa tác vụ vào queue.
3. Nếu queue đầy, executor thử tạo worker mới cho tới `maximumPoolSize`.
4. Nếu đã đạt maximum size và queue vẫn đầy, tác vụ bị từ chối theo `RejectedExecutionHandler`.

Trong ví dụ, queue giữ tối đa 200 tác vụ chờ. Khi bốn worker lõi bận và queue đầy, executor có thể tăng số worker lên tối đa tám. Nếu vẫn không nhận được tác vụ, `AbortPolicy` ném `RejectedExecutionException`.

Lưu ý: `ThreadPoolExecutor.execute()` không tự gọi `BlockingQueue.put()` để chặn luồng gửi cho tới khi có chỗ. Queue hữu hạn trong executor thường dẫn tới hành vi từ chối theo chính sách khi pool và queue đều đạt giới hạn. Nếu cần điều tiết luồng gửi, hãy thiết kế admission control hoặc chính sách từ chối phù hợp; không mặc định rằng dùng `ArrayBlockingQueue` sẽ khiến `submit` tự block.

## 11. Thread-safety và memory consistency

`ArrayBlockingQueue` tự đồng bộ các thao tác queue. Nhiều producer có thể thêm và nhiều consumer có thể lấy mà không cần tự bọc queue bằng `synchronized`:

~~~java
BlockingQueue<Job> jobs = new ArrayBlockingQueue<Job>(50);
~~~

Ngoài tính an toàn luồng, `BlockingQueue` định nghĩa memory consistency effect: hành động của một luồng trước khi đưa một đối tượng vào queue xảy ra-before các hành động tiếp theo của luồng khác sau khi truy cập hoặc lấy đối tượng đó khỏi queue.

Ví dụ:

~~~java
final class Job {
    String payload;
}

Job job = new Job();
job.payload = "ready";
queue.put(job);

// Trong consumer:
Job received = queue.take();
System.out.println(received.payload); // ready
~~~

Consumer nhìn thấy dữ liệu được thiết lập trước khi producer đưa `job` vào queue. Bảo đảm này không biến đối tượng `Job` thành immutable và không tự bảo vệ những thay đổi sau khi đưa vào queue. Nếu producer tiếp tục sửa `job.payload` đồng thời với consumer, ứng dụng vẫn cần quy tắc sở hữu dữ liệu hoặc đồng bộ riêng.

## 12. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| `ArrayBlockingQueue` tự tăng capacity khi đầy. | Capacity cố định; queue đầy thì `add` ném lỗi, `offer` trả `false`, `put` chờ. |
| `offer` chờ tới khi có chỗ. | `offer(e)` trả `false` ngay; chỉ overload có timeout mới chờ có giới hạn. |
| `poll` chờ tới khi có phần tử. | `poll()` trả `null` ngay khi rỗng; dùng `take()` hoặc `poll(timeout, unit)` để chờ. |
| Có thể thêm `null` làm sentinel. | `BlockingQueue` không nhận `null`; dùng sentinel có kiểu hợp lệ hoặc giao thức shutdown khác. |
| Fairness làm thay đổi thứ tự phần tử. | FIFO của phần tử luôn được giữ; fairness điều khiển thứ tự phục vụ các luồng đang chờ. |
| `remainingCapacity()` đặt trước chỗ cho producer. | Chỉ là quan sát tức thời; luồng khác có thể thay đổi queue ngay sau đó. |
| Queue an toàn luồng nên phần tử trong queue cũng thread-safe. | Queue bảo vệ thao tác thêm/lấy; trạng thái mutable bên trong phần tử vẫn cần thiết kế riêng. |
| Queue hữu hạn trong ThreadPoolExecutor khiến submit tự chờ. | Executor thường từ chối theo rejection handler khi worker và queue đều đạt giới hạn. |

## 13. Bài tập tự kiểm tra

**Câu 1.** Tạo `ArrayBlockingQueue<Integer>(3)` rồi thêm bốn phần tử bằng `add`. Điều gì xảy ra?

**Đáp án:** Ba phần tử đầu được thêm; lần `add` thứ tư ném `IllegalStateException` vì queue đầy.

**Câu 2.** Với queue đầy, `offer(item)` trả về gì?

**Đáp án:** `false`, không chờ.

**Câu 3.** Consumer cần chờ cho đến khi có phần tử nên dùng phương thức nào?

**Đáp án:** `take()`. Nếu chỉ muốn chờ có thời hạn, dùng `poll(timeout, unit)`.

**Câu 4.** Vì sao `null` không thể dùng làm sentinel trong `BlockingQueue`?

**Đáp án:** Hợp đồng `BlockingQueue` cấm phần tử `null`; `poll()` dùng `null` để biểu thị queue rỗng.

**Câu 5.** Tham số fairness `true` có thay đổi thứ tự FIFO của phần tử không?

**Đáp án:** Không. Nó điều chỉnh thứ tự phục vụ các luồng đang chờ, còn thứ tự phần tử vẫn FIFO.

**Câu 6.** `remainingCapacity()` trả 2. Có thể chắc chắn hai lần `offer` tiếp theo đều thành công không?

**Đáp án:** Không nếu có luồng khác cùng thao tác; kết quả chỉ phản ánh thời điểm truy vấn.

**Câu 7.** Một `ThreadPoolExecutor` có queue `ArrayBlockingQueue` đầy và đã đạt maximum pool size. Điều gì xảy ra với tác vụ mới?

**Đáp án:** Tác vụ bị từ chối theo `RejectedExecutionHandler`, ví dụ `AbortPolicy` ném `RejectedExecutionException`.

## Ghi nhớ

`ArrayBlockingQueue` là hàng đợi FIFO an toàn luồng với capacity cố định và không nhận `null`. Dùng `add` để nhận exception khi đầy, `offer` để thử không chờ, `put` để tạo backpressure và overload có timeout để chờ hữu hạn. Consumer có thể chọn `remove`, `poll`, `take` hoặc `poll(timeout, unit)` theo chính sách khi queue rỗng. Fairness điều khiển thứ tự phục vụ các luồng đang chờ, không thay đổi thứ tự FIFO của phần tử. Khi tích hợp với `ThreadPoolExecutor`, queue hữu hạn giúp giới hạn backlog nhưng pool sẽ dùng rejection handler khi không thể nhận thêm tác vụ.

### Tài liệu tham khảo

- [Java SE API — `ArrayBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): constructor, capacity, fairness, FIFO, iterator và các thao tác queue.
- [Java SE API — `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): hợp đồng thêm/lấy có blocking, timeout và memory consistency effects.
- [Java SE API — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): chính sách sử dụng work queue và từ chối tác vụ.
- [Java SE API — `TimeUnit`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): đơn vị thời gian cho thao tác chờ có timeout.
