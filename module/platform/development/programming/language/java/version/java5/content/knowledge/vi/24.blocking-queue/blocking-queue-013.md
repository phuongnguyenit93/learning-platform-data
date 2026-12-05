# Quan hệ bộ nhớ khi chuyển dữ liệu qua hàng đợi

## 1. Vì sao đưa object vào BlockingQueue có thể công bố dữ liệu an toàn?

Trong chương trình nhiều luồng, producer thường tạo một object, điền dữ liệu vào object đó rồi đưa vào hàng đợi. Consumer lấy object ra và xử lý. Câu hỏi quan trọng là: consumer có nhìn thấy những giá trị mà producer đã ghi trước khi đưa object vào queue không?

Java Memory Model (JMM) định nghĩa một bảo đảm bộ nhớ rõ ràng cho `BlockingQueue`:

> Các hành động trong một thread xảy ra trước khi đặt một object vào `BlockingQueue` happens-before các hành động tiếp theo của thread khác khi truy cập hoặc lấy chính object đó ra khỏi queue.

Nói cách khác, queue không chỉ là nơi chuyển một tham chiếu giữa producer và consumer. Hợp đồng của API còn cung cấp một cạnh **happens-before** để công bố những thay đổi đã thực hiện trước thao tác đưa phần tử vào queue.

Điều này rất hữu ích khi truyền object có các trường thông thường, không cần đánh dấu từng trường là `volatile` chỉ để consumer nhìn thấy trạng thái đã được thiết lập trước khi enqueue.

Tuy nhiên, bảo đảm này có ranh giới rõ ràng: nó công bố trạng thái được thiết lập **trước khi đưa object vào queue**. Nếu producer tiếp tục sửa object sau khi enqueue trong khi consumer đang đọc, queue không tự đồng bộ những lần sửa sau đó.

Bài học thuộc chương **BlockingQueue** của module `JAVA_VERSION_JAVA5`. Các quy tắc memory consistency này vẫn áp dụng trong Java hiện đại, bất kể ứng dụng sử dụng `ArrayBlockingQueue`, `LinkedBlockingQueue`, `PriorityBlockingQueue` hay `SynchronousQueue`.

Sau bài học, bạn có thể:

1. Phát biểu chính xác memory consistency effect của `BlockingQueue`.
2. Dùng quan hệ `happens-before` để giải thích safe publication qua queue.
3. Hiểu vì sao consumer đọc được các trường đã ghi trước `put()` hoặc `offer()`.
4. Nhận diện giới hạn khi producer tiếp tục sửa object sau khi enqueue.
5. Thiết kế ownership và immutable message để tránh data race.
6. Nối nhiều chặng producer–consumer bằng tính bắc cầu của `happens-before`.
7. Phân biệt visibility, atomicity, FIFO ordering và backpressure.

## 2. Memory consistency effect của BlockingQueue

Tài liệu API của `BlockingQueue` công bố memory consistency effect:

- Các hành động trong một thread **trước khi đặt một object** vào `BlockingQueue`.
- Happens-before các hành động **sau khi một thread khác truy cập hoặc lấy object đó** khỏi `BlockingQueue`.

Chuỗi cơ bản:

```text
Producer thread                         Consumer thread

ghi các trường của message
        |
        v
queue.put(message)  ------------------> queue.take()
        |                                  |
        |        happens-before            v
        +--------------------------------> đọc các trường message
```

Có thể biểu diễn bằng ký hiệu:

```text
Producer:
    W1: message.id = 42
    W2: message.description = "created"
    P : queue.put(message)

Consumer:
    T : message = queue.take()
    R1: đọc message.id
    R2: đọc message.description

W1 hb P
W2 hb P
P hb T
T hb R1
T hb R2

Suy ra:
W1 hb R1
W2 hb R2
```

Trong đó:

- `W1` và `W2` là các thao tác ghi dữ liệu.
- `P` là thao tác đưa phần tử vào queue.
- `T` là thao tác lấy phần tử ra.
- `R1` và `R2` là thao tác đọc ở consumer.

Các cạnh trong cùng thread đến từ program order; cạnh nối producer với consumer đến từ memory consistency effect của `BlockingQueue`. Tính bắc cầu của `happens-before` nối thao tác ghi ban đầu tới thao tác đọc cuối.

### 2.1. Không cần volatile cho mọi trường được công bố qua queue

Ví dụ:

```java
final class Message {
    int id;
    String text;
}

// Producer:
Message message = new Message();
message.id = 42;
message.text = "created";
queue.put(message);

// Consumer:
Message received = queue.take();
System.out.println(received.id);
System.out.println(received.text);
```

Nếu consumer lấy đúng object mà producer đã đặt vào queue, nó được bảo đảm nhìn thấy các giá trị đã được ghi trước thao tác enqueue. Các trường `id` và `text` không cần khai báo volatile chỉ để phục vụ việc công bố này.

Điều đó không có nghĩa mọi truy cập tới các trường ấy trong toàn bộ vòng đời object đều tự an toàn. Bất kỳ lần ghi nào xảy ra sau enqueue hoặc từ một thread khác vẫn cần được sắp thứ tự bằng một cơ chế phù hợp.

### 2.2. Hợp đồng áp dụng cho thao tác queue, không phụ thuộc một implementation cụ thể

`BlockingQueue` là interface. Memory consistency effect là một phần hợp đồng API mà các implementation tuân theo.

Các implementation phổ biến:

| Implementation | Đặc điểm chính | Memory consistency khi chuyển phần tử |
| --- | --- | --- |
| `ArrayBlockingQueue` | FIFO, bounded, dựa trên mảng | Có |
| `LinkedBlockingQueue` | FIFO, có thể bounded hoặc capacity mặc định rất lớn | Có |
| `PriorityBlockingQueue` | Lấy phần tử theo comparator/natural order | Có |
| `DelayQueue` | Chỉ lấy phần tử khi delay đã đến hạn | Có |
| `SynchronousQueue` | Chuyển giao trực tiếp, không lưu phần tử chờ | Có |
| `LinkedTransferQueue` | Hỗ trợ transfer và các thao tác queue đồng thời | Có |

Thứ tự lấy phần tử khác nhau tùy implementation, nhưng bảo đảm công bố dữ liệu của queue vẫn tồn tại. Với `PriorityBlockingQueue`, ví dụ, consumer lấy phần tử theo thứ tự ưu tiên; điều đó không làm mất quan hệ bộ nhớ khi phần tử được chuyển giao.

## 3. Ví dụ hoàn chỉnh: producer tạo message, consumer đọc dữ liệu

Ví dụ sau dùng các trường thông thường. Producer tạo message, điền dữ liệu rồi gọi `put()`. Consumer gọi `take()` và đọc các trường.

Lưu trong `BlockingQueuePublicationDemo.java`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public final class BlockingQueuePublicationDemo {

    static final class Message {
        int id;
        String description;
        boolean validated;
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Message> queue = new ArrayBlockingQueue<>(4);

        Thread producer = new Thread(() -> {
            Message message = new Message();
            message.id = 42;
            message.description = "order-created";
            message.validated = true;

            try {
                queue.put(message);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        }, "producer");

        Thread consumer = new Thread(() -> {
            try {
                Message message = queue.take();

                System.out.println("id=" + message.id);
                System.out.println("description=" + message.description);
                System.out.println("validated=" + message.validated);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        }, "consumer");

        producer.start();
        consumer.start();

        producer.join();
        consumer.join();
    }
}
```

Kết quả khi producer enqueue thành công và consumer lấy message:

```text
id=42
description=order-created
validated=true
```

Các trường không được khai báo volatile. Consumer vẫn nhìn thấy dữ liệu vì mọi phép ghi xảy ra trước `queue.put(message)` và consumer đọc sau khi `queue.take()` trả về.

### 3.1. Vì sao ví dụ này không chỉ dựa vào thread start?

Queue được tạo trước khi hai thread được start. Nhưng message được tạo và điền dữ liệu **bên trong producer**, sau khi producer đã được khởi chạy. Consumer không thể dựa vào program order của main để nhìn thấy các phép ghi đó.

Cạnh nối hai thread là memory consistency effect của queue: thao tác ghi trước khi enqueue happens-before thao tác đọc sau khi consumer lấy phần tử.

Điều này làm cho ví dụ thể hiện đúng mục tiêu: queue là phương tiện công bố dữ liệu giữa các thread.

### 3.2. put, offer và add

Các thao tác thêm phần tử có hành vi chờ khác nhau:

| Phương thức | Hành vi khi queue đầy | Dùng khi |
| --- | --- | --- |
| `put(e)` | Chờ cho tới khi có chỗ hoặc thread bị interrupt | Producer chấp nhận chờ |
| `offer(e)` | Trả `false` ngay nếu không có chỗ | Muốn quyết định nhanh khi đầy |
| `offer(e, timeout, unit)` | Chờ tối đa thời gian chỉ định rồi trả `false` | Cần giới hạn thời gian chờ |
| `add(e)` | Thêm hoặc ném `IllegalStateException` nếu không thể thêm | Muốn biểu diễn thất bại bằng exception |

Khi thao tác thêm thành công, memory consistency effect của queue áp dụng cho phần tử được đặt vào queue. Nếu `offer` trả false hoặc thao tác thêm thất bại, không có lần enqueue thành công để công bố object qua queue.

Tương ứng, consumer thường dùng `take()` để chờ phần tử hoặc `poll()` để lấy ngay khi có phần tử. Quan hệ bộ nhớ gắn với việc consumer truy cập/lấy đúng phần tử đã được producer đưa vào.

## 4. Safe publication qua queue

**Safe publication** là việc công bố một object tới thread khác bằng một cơ chế có bảo đảm bộ nhớ, để thread nhận nhìn thấy trạng thái đã khởi tạo trước publication.

`BlockingQueue` là một cách công bố an toàn tự nhiên:

1. Producer tạo object.
2. Producer thiết lập các trường và cấu trúc dữ liệu cần thiết.
3. Producer đặt object vào queue.
4. Consumer lấy object ra.
5. Consumer sử dụng trạng thái được công bố.

Ví dụ object có một collection con:

```java
final class Batch {
    int batchId;
    List<String> recordIds;
}

Batch batch = new Batch();
batch.batchId = 7;
batch.recordIds = new ArrayList<>();
batch.recordIds.add("r-1");
batch.recordIds.add("r-2");

queue.put(batch);
```

Nếu consumer lấy batch sau đó, nó nhìn thấy trạng thái của batch và các phần tử đã được thêm vào list trước khi enqueue. Memory consistency effect áp dụng tới những hành động trước thao tác đặt object vào queue, không chỉ riêng các trường primitive của object ngoài cùng.

Tuy nhiên, producer không được tiếp tục sửa list trong khi consumer đang duyệt nếu không có đồng bộ bổ sung. Publication ban đầu không tự làm collection mutable trở thành thread-safe.

### 4.1. Object graph cũng cần ownership rõ ràng

Một message có thể tham chiếu tới nhiều object con: list, map, mảng, buffer hoặc object domain khác. Queue chuyển tham chiếu message, không sao chép toàn bộ object graph.

Nếu producer đã thiết lập các object con trước enqueue và sau đó không sửa chúng, consumer có thể đọc trạng thái đã công bố theo quan hệ happens-before. Nếu producer giữ alias và tiếp tục mutate các object con sau enqueue, các lần mutate đó không nằm trong chuỗi công bố ban đầu.

Thiết kế tốt thường dùng:

- Immutable message hoặc record.
- Defensive copy cho collection/mảng đầu vào.
- Quy ước chuyển quyền sở hữu: sau enqueue, producer không sửa object nữa.
- Consumer tạo object mới cho kết quả thay vì sửa object đang được nhiều bên chia sẻ.

## 5. Giới hạn quan trọng: queue không đồng bộ các lần sửa sau enqueue

Xét ví dụ:

```java
final class MutableMessage {
    int status;
}

MutableMessage message = new MutableMessage();
message.status = 1;

queue.put(message);

// Producer tiếp tục sửa sau khi enqueue:
message.status = 2;
```

Consumer lấy message và đọc `status`. Bảo đảm queue công bố `status = 1` vì đó là giá trị được ghi trước enqueue. Nhưng phép ghi `status = 2` xảy ra sau enqueue, nên không được bảo đảm bởi cạnh publication đó.

Nếu producer và consumer truy cập đồng thời, có thể hình thành data race. Consumer có thể đọc giá trị khác nhau tùy lịch chạy và các quan hệ đồng bộ khác trong chương trình.

**Không được hiểu rằng “đã đưa object vào BlockingQueue thì mọi lần sửa về sau đều an toàn”.**

### 5.1. Một ví dụ có data race

```java
final class MutableMessage {
    int status;
}

// Producer:
MutableMessage message = new MutableMessage();
message.status = 1;
queue.put(message);
message.status = 2; // Ghi sau enqueue.

// Consumer:
MutableMessage received = queue.take();
System.out.println(received.status);
```

Quan hệ queue bảo đảm phép ghi `status = 1` trước enqueue được công bố. Nó không tự tạo cạnh happens-before từ phép ghi `status = 2` tới phép đọc của consumer.

Nếu cần consumer thấy cập nhật sau enqueue, hãy chọn một giao thức bổ sung:

- Producer chỉ enqueue sau khi object hoàn tất và không sửa tiếp.
- Gửi một message mới thể hiện trạng thái cập nhật.
- Dùng field volatile/atomic khi cần công bố một trạng thái đơn giản.
- Dùng lock hoặc một concurrent abstraction phù hợp cho nhiều trường có invariant chung.
- Chuyển quyền sở hữu rõ ràng để chỉ một thread mutate tại một thời điểm.

### 5.2. Volatile không tự bảo vệ object graph

Có thể khai báo một field volatile, nhưng volatile chỉ tạo semantics cho chính biến đó và quan hệ thứ tự liên quan. Nó không tự làm mọi collection hoặc object con mutable trở thành thread-safe.

Ví dụ `volatile boolean ready` có thể dùng làm cờ công bố một trạng thái đã hoàn tất nếu producer ghi dữ liệu trước volatile write và consumer đọc volatile flag trước khi đọc dữ liệu. Nhưng nếu nhiều thread tiếp tục cập nhật list đồng thời, cần đồng bộ riêng cho các thao tác đó.

## 6. Ownership transfer: quy ước producer ngừng sửa sau enqueue

Một mô hình đơn giản và dễ kiểm chứng là **chuyển quyền sở hữu**:

```text
Producer owns message
       |
       v
Producer builds complete state
       |
       v
queue.put(message)
       |
       v
Consumer receives message
       |
       v
Consumer owns message for processing
```

Sau khi enqueue, producer không sửa message nữa. Consumer là bên chịu trách nhiệm xử lý và có thể thay đổi nội bộ nếu không còn alias khác cùng truy cập.

Java không tự áp đặt ownership transfer ở mức ngôn ngữ; đây là quy ước kiến trúc. Queue chuyển tham chiếu, không vô hiệu hóa tham chiếu producer. Vì vậy, code review và API cần làm rõ ai được quyền mutate object ở từng giai đoạn.

### 6.1. Immutable message giúp giảm rủi ro

Ví dụ:

```java
import java.util.List;

final class OrderCreated {
    private final String orderId;
    private final List<String> itemIds;

    OrderCreated(String orderId, List<String> itemIds) {
        this.orderId = orderId;
        this.itemIds = List.copyOf(itemIds);
    }

    String orderId() {
        return orderId;
    }

    List<String> itemIds() {
        return itemIds;
    }
}
```

`List.copyOf` tạo snapshot không sửa được của danh sách đầu vào. Khi message được enqueue, consumer nhận một object có trạng thái ổn định hơn; producer sửa list đầu vào ban đầu không làm thay đổi list bên trong message.

Immutable message kết hợp với queue giúp giảm nhu cầu đồng bộ cho dữ liệu được truyền. Với object con cũng mutable, cần copy sâu hoặc áp dụng ownership rõ; `List.copyOf` chỉ sao chép cấu trúc list, không clone các object nằm trong list.

## 7. Tính bắc cầu qua nhiều queue và nhiều consumer

Memory consistency effect của queue có thể được nối với các quan hệ program order và các cơ chế đồng bộ khác.

Ví dụ pipeline có hai queue:

```text
Producer A             Worker B                Worker C

tạo Message
     |
queue1.put(message)
     |
     +---------------> queue1.take()
                              |
                         xử lý dữ liệu
                              |
                       queue2.put(result)
                              |
                              +---------------> queue2.take()
                                                     |
                                                đọc result
```

Nếu Worker B đọc message, xử lý rồi đặt kết quả vào queue thứ hai, các thao tác ở B trước khi enqueue kết quả happens-before thao tác C truy cập/lấy kết quả. Kết hợp với cạnh từ queue thứ nhất và program order trong B, dữ liệu từ A có thể được công bố xuyên suốt pipeline.

### 7.1. Ví dụ chuỗi hai chặng

```java
BlockingQueue<Input> inputQueue = new ArrayBlockingQueue<>(10);
BlockingQueue<Result> resultQueue = new ArrayBlockingQueue<>(10);

// Producer A
Input input = new Input();
input.value = 21;
inputQueue.put(input);

// Worker B
Input received = inputQueue.take();
Result result = new Result();
result.value = received.value * 2;
resultQueue.put(result);

// Worker C
Result completed = resultQueue.take();
System.out.println(completed.value); // 42
```

Lập luận:

1. A ghi `input.value` trước `inputQueue.put`.
2. Thao tác put của A happens-before B lấy/truy cập phần tử đó.
3. B đọc input và tính kết quả trước `resultQueue.put`.
4. Thao tác put kết quả của B happens-before C lấy/truy cập kết quả.
5. Program order trong B nối thao tác nhận input với thao tác tạo và enqueue result.
6. Tính bắc cầu nối thao tác ghi đầu vào của A tới thao tác đọc kết quả của C.

Không cần C biết producer A hoặc chia sẻ cùng monitor với A. Hai queue tạo các chặng công bố riêng, còn happens-before nối toàn bộ chuỗi.

### 7.2. Nhiều producer và consumer

Với nhiều producer, mỗi object được công bố qua lần enqueue tương ứng. Consumer lấy phần tử nào thì nhận bảo đảm cho các hành động trước lần đặt chính phần tử đó.

Không được suy ra rằng mọi thao tác của producer A luôn happens-before mọi thao tác của producer B. Nếu hai producer không có quan hệ đồng bộ khác, thứ tự giữa các thao tác độc lập của chúng có thể không được xác định.

Với nhiều consumer, chỉ consumer thực sự truy cập/lấy phần tử mới nhận cạnh công bố của phần tử đó. Nếu một consumer lấy object rồi chuyển tiếp cho consumer khác qua queue thứ hai, cần cạnh publication thứ hai.

## 8. BlockingQueue và các cơ chế đồng bộ khác

`BlockingQueue` cung cấp thread safety cho các thao tác queue và memory consistency khi truyền phần tử. Không nên thêm `synchronized(queue)` chỉ để consumer nhìn thấy dữ liệu đã enqueue; hợp đồng queue đã cung cấp bảo đảm publication đó.

Tuy nhiên, queue không thay thế mọi cơ chế đồng bộ.

| Nhu cầu | Cơ chế phù hợp |
| --- | --- |
| Chuyển message giữa producer và consumer | `BlockingQueue` |
| Công bố object đã khởi tạo | Queue insertion/removal theo memory consistency effect |
| Bảo vệ nhiều thao tác trên shared mutable state | `synchronized` hoặc `Lock` |
| Cập nhật một biến nguyên tử | `AtomicInteger`, `AtomicReference` hoặc kiểu atomic phù hợp |
| Chờ một nhóm thread hoàn tất | `CountDownLatch`, `Phaser` hoặc `Future` |
| Giới hạn số truy cập đồng thời | `Semaphore` |
| Truyền một trạng thái immutable | Immutable object + cơ chế publication phù hợp |

### 8.1. Queue không làm compound operation trở thành atomic

Ví dụ:

```java
if (!queue.isEmpty()) {
    Message message = queue.peek();
    process(message);
    queue.poll();
}
```

Chuỗi `isEmpty()`, `peek()`, `poll()` là nhiều thao tác riêng. Consumer khác có thể lấy phần tử giữa các lời gọi; producer cũng có thể thay đổi queue. Không dùng check-then-act như thể cả chuỗi là một transaction.

Nếu cần nhận một phần tử, dùng trực tiếp `take()` hoặc `poll()`. Nếu cần xử lý và xác nhận hoàn tất, hãy xây giao thức acknowledgement riêng; queue removal không có nghĩa xử lý nghiệp vụ đã thành công.

### 8.2. Queue không tự tạo transaction nghiệp vụ

Khi producer enqueue thành công, queue bảo đảm việc chuyển phần tử và visibility theo hợp đồng. Nó không bảo đảm:

- Consumer sẽ xử lý thành công.
- Message được lưu bền vững khi JVM dừng.
- Side effect của consumer được commit đúng một lần.
- Retry không tạo xử lý trùng.
- Một chuỗi nhiều queue và database update là transaction nguyên tử.

Nếu cần durability hoặc exactly-once effect, cần lưu trữ bền vững, idempotency, acknowledgement và transaction/outbox theo kiến trúc hệ thống.

## 9. Bounded queue, backpressure và visibility là hai vấn đề khác nhau

`BlockingQueue` có thể bounded hoặc unbounded. Capacity điều khiển việc producer phải chờ hay bị từ chối khi queue đầy; nó không thay đổi nguyên tắc memory consistency khi phần tử được enqueue thành công.

| Thao tác | Ý nghĩa về admission | Memory publication |
| --- | --- | --- |
| `put(e)` | Chờ đến khi có chỗ | Khi đặt thành công, công bố các hành động trước enqueue |
| `offer(e)` trả true | Đặt được ngay | Có publication effect |
| `offer(e)` trả false | Không đặt được | Không có lần enqueue thành công |
| `offer(e, timeout, unit)` trả true | Đặt được trong thời hạn | Có publication effect |
| `offer(e, timeout, unit)` trả false | Hết thời gian mà không đặt được | Không có lần enqueue thành công |

Backpressure bảo vệ hệ thống khỏi nhận nhiều việc hơn khả năng xử lý. Visibility bảo đảm consumer nhìn thấy trạng thái được công bố của phần tử đã chuyển. Đây là hai hợp đồng khác nhau.

### 9.1. Null không phải message hợp lệ

`BlockingQueue` không cho phép `null`. `null` thường được dùng làm giá trị đặc biệt của `poll()` để biểu thị queue rỗng, vì vậy không thể dùng `null` làm poison pill hoặc payload.

Nếu cần một tín hiệu dừng, hãy định nghĩa một object message riêng, enum sentinel hoặc loại message có trường type rõ ràng.

## 10. Ví dụ nhiều consumer và poison pill

Một mẫu producer–consumer phổ biến dùng một sentinel để báo dừng. Với nhiều consumer, cần gửi đủ số sentinel theo quy ước để mỗi consumer có thể nhận tín hiệu dừng.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public final class WorkerQueueDemo {

    static final class Message {
        final int id;
        final String text;
        final boolean stop;

        Message(int id, String text, boolean stop) {
            this.id = id;
            this.text = text;
            this.stop = stop;
        }

        static Message data(int id, String text) {
            return new Message(id, text, false);
        }

        static Message poison() {
            return new Message(-1, "stop", true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Message> queue = new ArrayBlockingQueue<>(16);

        Runnable consumer = () -> {
            try {
                while (true) {
                    Message message = queue.take();

                    if (message.stop) {
                        break;
                    }

                    System.out.printf(
                            "%s processed %d: %s%n",
                            Thread.currentThread().getName(),
                            message.id,
                            message.text);
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        };

        Thread c1 = new Thread(consumer, "consumer-1");
        Thread c2 = new Thread(consumer, "consumer-2");
        c1.start();
        c2.start();

        for (int i = 1; i <= 5; i++) {
            queue.put(Message.data(i, "event-" + i));
        }

        // Mỗi consumer cần nhận một sentinel.
        queue.put(Message.poison());
        queue.put(Message.poison());

        c1.join();
        c2.join();
    }
}
```

Các message dữ liệu được tạo hoàn chỉnh trước khi enqueue. Consumer lấy message và đọc các trường final đã công bố. Sentinel cũng là một message bình thường theo kiểu dữ liệu, không dùng `null`.

Trong ứng dụng thực tế, việc gửi sentinel phải phối hợp với producer lifecycle: ngừng producer trước, bảo đảm không còn message mới được gửi sau sentinel, và chọn thứ tự sentinel phù hợp với queue semantics. Với queue ưu tiên, không giả định sentinel sẽ được lấy cuối nếu comparator không quy định điều đó.

## 11. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| Queue chỉ chuyển tham chiếu, không có bảo đảm visibility | BlockingQueue có memory consistency effect được quy định trong API |
| Mọi trường của message phải là volatile | Không cần volatile chỉ để công bố các ghi trước enqueue |
| Consumer lấy object thì mọi lần sửa sau enqueue cũng visible | Chỉ các hành động trước lần enqueue được nối bởi cạnh publication đó |
| Queue sao chép object | Queue chuyển tham chiếu, không clone object graph |
| Object mutable trở thành thread-safe sau put | Mutation đồng thời sau publication vẫn cần đồng bộ |
| Mọi producer đều có thứ tự toàn cục | Các producer độc lập không tự có thứ tự happens-before với nhau |
| Bounded queue tạo visibility tốt hơn unbounded queue | Capacity ảnh hưởng admission/backpressure, không thay memory consistency contract |
| Queue thread-safe nghĩa là check-then-act an toàn | Nhiều lời gọi riêng lẻ không tự thành một transaction |
| Lấy phần tử ra nghĩa là xử lý nghiệp vụ đã thành công | Removal chỉ là nhận message; cần acknowledgement nếu nghiệp vụ yêu cầu |
| Queue trong bộ nhớ bảo đảm message tồn tại sau restart | BlockingQueue không phải persistent message broker |
| Dùng synchronized(queue) là bắt buộc để consumer thấy dữ liệu | Queue đã có publication semantics; khóa ngoài không cần thiết cho mục đích đó |
| Một poison pill có thể dừng mọi consumer | Thường cần một sentinel cho mỗi consumer hoặc giao thức dừng khác |

## 12. Cách review một luồng dữ liệu qua BlockingQueue

Khi kiểm tra code producer–consumer, hãy lập luận theo các bước:

1. Xác định object được tạo ở thread nào.
2. Liệt kê các trường và object con được ghi trước thao tác enqueue.
3. Xác định thao tác đặt phần tử thành công: `put`, `offer` hoặc `add`.
4. Xác định thread nào truy cập hoặc lấy chính phần tử đó.
5. Nối cạnh memory consistency của queue với program order trong hai thread.
6. Tìm các lần mutate sau enqueue và kiểm tra chúng có được đồng bộ không.
7. Kiểm tra alias: producer có giữ tham chiếu và tiếp tục sửa object không?
8. Kiểm tra consumer có chuyển tiếp object qua queue khác không; nếu có, thêm cạnh publication cho chặng tiếp theo.
9. Phân biệt visibility với atomicity của các thao tác cập nhật.
10. Kiểm tra retry, acknowledgement và durability nếu queue tham gia xử lý nghiệp vụ quan trọng.

Ví dụ bảng review:

| Hành động | Thread | Quan hệ cần chứng minh |
| --- | --- | --- |
| Thiết lập message fields | Producer | Program order trước enqueue |
| Đặt message vào queue | Producer | Cạnh publication tới consumer truy cập/lấy message |
| Lấy message | Consumer | Program order trước các lần đọc |
| Sửa message sau khi lấy | Consumer | Ownership hoặc đồng bộ với mọi thread khác |
| Đặt kết quả vào queue tiếp theo | Consumer/worker | Cạnh publication cho chặng kế tiếp |

Nếu có một lần ghi sau enqueue nhưng trước khi consumer đọc, đừng tự động đưa nó vào chuỗi happens-before. Hãy tìm một cạnh đồng bộ khác hoặc thay đổi ownership.

## 13. Bài tập tự đánh giá

### Bài 1. Trường thường được công bố

Producer gán `message.id = 10` rồi gọi `queue.put(message)`. Consumer lấy message bằng `take()` và đọc id. Có cần khai báo id là volatile không?

**Đáp án:** Không chỉ để công bố lần ghi trước enqueue. Memory consistency effect của BlockingQueue nối thao tác ghi trước put với thao tác đọc sau khi consumer lấy phần tử.

### Bài 2. Mutation sau enqueue

Producer đặt `message.status = 1`, enqueue, rồi gán `message.status = 2`. Consumer lấy message và đọc status. Queue bảo đảm consumer thấy 2 không?

**Đáp án:** Không. Cạnh publication bảo đảm các hành động trước enqueue; phép ghi 2 xảy ra sau enqueue nên cần một cơ chế đồng bộ bổ sung nếu consumer phải thấy nó.

### Bài 3. Object graph

Message có một list chứa hai phần tử được thêm trước enqueue. Consumer lấy message rồi đọc list. Nó có nhìn thấy hai phần tử đó không?

**Đáp án:** Có, nếu các phép thêm xảy ra trước enqueue và consumer đọc sau khi lấy message. Các hành động trước publication được nối qua happens-before. Nếu producer tiếp tục sửa list đồng thời sau enqueue, cần đồng bộ riêng.

### Bài 4. Hai queue

Producer A enqueue input vào queue 1; Worker B lấy input, tạo result và enqueue vào queue 2; Worker C lấy result. Vì sao C nhìn thấy dữ liệu được A khởi tạo?

**Đáp án:** Queue 1 công bố dữ liệu từ A tới B; program order nối việc B đọc input với việc tạo result; queue 2 công bố result từ B tới C. Tính bắc cầu nối hai chặng.

### Bài 5. offer trả false

Producer gọi `queue.offer(message)` nhưng nhận false. Consumer có nhận được publication effect từ lần gọi đó không?

**Đáp án:** Không có phần tử nào được đặt vào queue trong lần gọi đó, nên không có cạnh publication qua lần enqueue này. Producer cần retry, chờ hoặc xử lý từ chối theo chính sách.

### Bài 6. Nhiều producer

Hai producer độc lập cùng enqueue hai message. Có thể khẳng định mọi thao tác ghi của producer A happens-before mọi thao tác đọc message do producer B tạo không?

**Đáp án:** Không. Mỗi message có cạnh publication riêng từ producer tương ứng tới consumer truy cập/lấy message đó. Không có quan hệ toàn cục giữa hai producer nếu không có cơ chế đồng bộ khác.

### Bài 7. Queue thread-safe

Một consumer gọi `isEmpty()`, sau đó `peek()`, xử lý phần tử rồi `poll()`. Vì sao chuỗi này không phải một thao tác nguyên tử?

**Đáp án:** Mỗi lời gọi là thao tác riêng; consumer khác có thể lấy phần tử giữa các bước. Dùng `take()` hoặc `poll()` để nhận phần tử trong một thao tác queue, rồi xử lý object đã nhận.

## 14. Checklist áp dụng trong ứng dụng Java hiện đại

Trước khi dùng BlockingQueue làm kênh truyền dữ liệu:

1. Message có được khởi tạo đầy đủ trước khi enqueue không?
2. Thao tác enqueue có thành công không?
3. Consumer có lấy/truy cập đúng phần tử đã được công bố không?
4. Có trường nào bị producer sửa sau enqueue không?
5. Có object con mutable hoặc alias bên ngoài tiếp tục thay đổi không?
6. Có thể dùng immutable message hoặc defensive copy không?
7. Nếu chuyển qua nhiều queue, đã xác định từng cạnh publication chưa?
8. Có nhầm memory visibility với atomicity hoặc transaction không?
9. Có hiểu queue capacity và backpressure là vấn đề khác visibility không?
10. Có chính sách rõ khi offer thất bại, timeout hoặc thread bị interrupt không?
11. Nếu có nhiều consumer, shutdown/poison pill có phù hợp queue ordering không?
12. Có cần persistence, acknowledgement, retry hoặc idempotency ngoài BlockingQueue không?

## 15. Tài liệu tham khảo

- [Java SE 25 API — `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): memory consistency effects, hợp đồng put/offer/take/poll và giới hạn null.
- [Java SE 25 API — `ArrayBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded FIFO queue.
- [Java SE 25 API — `LinkedBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): linked blocking queue và capacity.
- [Java SE 25 API — `PriorityBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): hàng đợi ưu tiên đồng thời.
- [Java SE 25 API — `SynchronousQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/SynchronousQueue.html): chuyển giao trực tiếp không lưu phần tử.
- [Java Language Specification `17.4.5 — Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5): quan hệ happens-before và tính bắc cầu.
- [Java SE 25 API — `java.util.concurrent` package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): memory consistency effects của các API đồng thời.

**Ghi nhớ:** Khi producer đặt một object thành công vào BlockingQueue, các hành động trước thao tác đó happens-before những hành động tiếp theo của consumer khi truy cập hoặc lấy object. Đây là cơ chế safe publication hữu ích cho message và pipeline nhiều chặng. Queue không sao chép object, không làm các lần mutate sau enqueue tự an toàn và không biến việc chuyển message thành transaction nghiệp vụ. Hãy công bố trạng thái hoàn chỉnh, quản lý ownership và đồng bộ riêng cho mọi cập nhật tiếp theo.
