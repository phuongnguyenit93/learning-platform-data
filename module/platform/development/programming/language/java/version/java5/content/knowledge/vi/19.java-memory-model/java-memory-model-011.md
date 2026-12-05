# Tính bắc cầu của `happens-before` trong Java Memory Model

## 1. Vì sao tính bắc cầu quan trọng?

Trong chương trình Java nhiều luồng, việc một luồng ghi dữ liệu trước một luồng khác đọc dữ liệu **theo thứ tự thời gian mà ta quan sát** chưa đủ để bảo đảm luồng đọc nhìn thấy giá trị mới. Trình biên dịch, JIT và CPU có thể tối ưu hoặc sắp xếp lại một số thao tác khi vẫn giữ hành vi đơn luồng hợp lệ. Java Memory Model (JMM) định nghĩa những quan hệ thứ tự và khả năng quan sát giữa các luồng để chương trình đồng thời có ngữ nghĩa rõ ràng.

Khái niệm trung tâm là **`happens-before` (hb)**. Nếu hành động `A` happens-before hành động `B`, thì theo mô hình bộ nhớ Java, các tác động của `A` được sắp trước `B`. Điều này cho phép lập luận về tính nhìn thấy của dữ liệu và tránh data race khi các truy cập xung đột được sắp thứ tự phù hợp.

Điểm quan trọng của bài học là **tính bắc cầu**:

```text
Nếu A happens-before B
và B happens-before C
thì A happens-before C.
```

Nhờ tính chất này, một chuỗi đồng bộ qua nhiều luồng có thể truyền bảo đảm nhìn thấy dữ liệu từ luồng đầu đến luồng cuối. Không cần mọi cặp luồng phải trực tiếp khóa cùng một monitor hoặc đọc cùng một biến volatile; chỉ cần có một chuỗi quan hệ `happens-before` nối các hành động.

Bài học thuộc chương **Mô hình bộ nhớ** của module `JAVA_VERSION_JAVA5`. Các nguyên tắc JMM được đưa vào từ Java 5 vẫn là nền tảng của Java hiện đại, bao gồm cả các API concurrency được sử dụng ngày nay.

Sau bài học, bạn có thể:

1. Phân biệt `program order`, `synchronizes-with` và `happens-before`.
2. Giải thích vì sao quan hệ `happens-before` có tính bắc cầu.
3. Ghép nhiều cạnh đồng bộ để chứng minh dữ liệu được công bố an toàn.
4. Nhận diện các thao tác **không tự tạo** quan hệ `happens-before` như `sleep` hoặc `yield`.
5. Hiểu data race, safe publication và giới hạn của `volatile`.
6. Áp dụng bảo đảm bộ nhớ của các API như `ExecutorService`, `Future`, `CountDownLatch` và `BlockingQueue`.

## 2. Ba khái niệm phải phân biệt

### 2.1. Program order: thứ tự trong một luồng

Trong cùng một luồng, các hành động được sắp theo quy tắc thực thi của chương trình. JMM gọi quan hệ này là **program order**. Nếu một hành động đứng trước hành động khác trong program order, hành động trước happens-before hành động sau.

Ví dụ:

```java
int payload = 42;       // A
int copy = payload;     // B
System.out.println(copy); // C
```

Trong cùng luồng, `A hb B` và `B hb C`, do đó `A hb C`. Trình biên dịch có thể tối ưu cách thực thi nội bộ, nhưng không được làm thay đổi những hành vi đơn luồng quan sát được theo quy tắc ngôn ngữ.

Program order **không tự nối các luồng khác nhau**. Nếu Thread A ghi một trường và Thread B đọc trường đó, chỉ việc A chạy trước B theo đồng hồ hệ thống không tạo ra program order giữa hai luồng.

### 2.2. Synchronizes-with: những cạnh đồng bộ giữa các luồng

JMM định nghĩa một số hành động đồng bộ tạo quan hệ **synchronizes-with** (sw). Những cạnh này kết nối hành động ở các luồng khác nhau hoặc các mốc vòng đời luồng.

Một số trường hợp quan trọng:

| Hành động đồng bộ | Quan hệ được tạo |
| --- | --- |
| Mở khóa monitor bằng `unlock` | Đồng bộ với lần khóa tiếp theo trên **cùng monitor** |
| Ghi một biến `volatile` | Đồng bộ với những lần đọc tiếp theo của **cùng biến volatile** theo synchronization order |
| Gọi `Thread.start()` | Đồng bộ với hành động đầu tiên trong luồng vừa được khởi chạy |
| Luồng kết thúc | Hành động cuối cùng của luồng đồng bộ với hành động ở luồng khác phát hiện việc kết thúc, ví dụ `join()` trả về thành công |
| Gọi `Thread.interrupt()` | Đồng bộ với điểm mà luồng khác xác định luồng đã bị interrupt |
| Khởi tạo mặc định các trường của object | Việc khởi tạo mặc định đồng bộ với hành động đầu tiên của mỗi luồng |

Hai điểm cần chú ý:

- Mở khóa monitor `M` không đồng bộ với việc khóa một monitor khác `N`. Hai thao tác phải liên hệ đến **cùng monitor**.
- Ghi `volatile a` không trực tiếp đồng bộ với đọc `volatile b` nếu `a` và `b` là hai biến khác nhau. Muốn truyền bảo đảm qua nhiều biến, phải có một chuỗi program order và synchronizes-with hợp lệ.

### 2.3. Happens-before: quan hệ được tạo bằng tính bắc cầu

`happens-before` bao gồm các quan hệ program order và synchronizes-with, cùng **bao đóng bắc cầu** của chúng. Vì vậy, nếu:

- `A hb B`,
- `B hb C`,

thì `A hb C`.

`synchronizes-with` là một nguồn tạo cạnh `happens-before`, còn `happens-before` là quan hệ rộng hơn, có thể nối nhiều cạnh qua các luồng và hành động khác nhau.

Sơ đồ:

```mermaid
flowchart LR
    A["A: ghi payload"] -->|"program order"| B["B: volatile write"]
    B -->|"synchronizes-with"| C["C: volatile read"]
    C -->|"program order"| D["D: đọc payload"]
    A -. "happens-before theo tính bắc cầu" .-> D
```

Sơ đồ mô tả một chuỗi có thể dùng để lập luận an toàn: ghi dữ liệu trước volatile write; luồng khác đọc volatile flag; sau lần đọc đó mới đọc dữ liệu. Cạnh bắc cầu nối thao tác ghi payload tới thao tác đọc payload.

## 3. Quy tắc chính thức: happens-before là một thứ tự bộ phận

`happens-before` có tính **bắc cầu**, nhưng không phải thứ tự toàn phần giữa mọi hành động trong mọi luồng.

Điều đó có nghĩa:

- Nếu có đường quan hệ `hb` nối `A` tới `B`, JMM biết `A` đứng trước `B`.
- Nếu không có đường quan hệ như vậy, không thể tự suy ra hành động nào đứng trước hành động kia chỉ từ mã nguồn hoặc thời điểm chạy.
- Hai hành động độc lập ở hai luồng có thể không được sắp thứ tự bởi `hb`.

Ví dụ:

```java
class Shared {
    int left;
    int right;
}

Shared shared = new Shared();

// Thread A
shared.left = 10;

// Thread B
shared.right = 20;
```

Nếu hai thao tác không có quan hệ đồng bộ hoặc program order chung, chúng không tự tạo cạnh `happens-before` cho nhau. Việc cả hai luồng đều được khởi chạy không làm cho phép ghi ở A tự động đứng trước phép ghi ở B.

### 3.1. Không đồng nghĩa với thời gian trên đồng hồ

Tên `happens-before` dễ khiến người học nghĩ rằng chỉ cần một sự kiện xảy ra sớm hơn về thời gian thực thì nó phải nhìn thấy ở luồng khác. Đây là cách hiểu sai.

JMM định nghĩa quan hệ **ngữ nghĩa** để xác định thứ tự bộ nhớ. Một log ghi timestamp nhỏ hơn, một luồng được tạo trước, hoặc một thread tình cờ chạy trước trên CPU không tự tạo cạnh `hb`.

### 3.2. Không bắt buộc mọi thao tác phải thực thi tuần tự trên CPU

Khi chương trình có quan hệ `happens-before`, JMM đặt ràng buộc về hành vi quan sát được. Nó không yêu cầu JVM phải biến toàn bộ chương trình thành một chuỗi thực thi vật lý tuần tự. JVM và CPU vẫn có thể tối ưu khi kết quả quan sát không vi phạm mô hình bộ nhớ.

Vì vậy, khi đọc code đồng thời, hãy chứng minh **quan hệ bộ nhớ**, không suy luận từ một lần chạy thử có vẻ đúng.

## 4. Ví dụ cơ bản: volatile công bố dữ liệu an toàn

Xét một object chứa dữ liệu thường và một cờ `volatile`:

```java
final class Message {
    int payload;
    volatile boolean ready;
}
```

Producer ghi payload trước, sau đó công bố cờ:

```java
message.payload = 42;
message.ready = true;
```

Consumer đợi cờ rồi đọc dữ liệu:

```java
while (!message.ready) {
    Thread.onSpinWait();
}

System.out.println(message.payload); // 42
```

Lập luận JMM:

1. Trong producer, `message.payload = 42` đứng trước `message.ready = true` theo program order.
2. Ghi volatile `ready = true` synchronizes-with lần đọc volatile `ready` tiếp theo mà consumer quan sát.
3. Trong consumer, lần đọc volatile thành công đứng trước thao tác đọc `message.payload` theo program order.
4. Theo tính bắc cầu, phép ghi payload happens-before phép đọc payload.

Do đó, nếu không có một lần ghi khác vào `payload` xen vào, consumer đọc được giá trị `42` đã được công bố.

**Điểm quan trọng:** `payload` không cần được khai báo `volatile` trong mẫu này vì volatile flag tạo cạnh đồng bộ, còn program order nối các thao tác trước và sau flag. Nhưng mọi lần ghi/đọc payload khác cũng phải tuân theo một giao thức tương thích; không thể dùng một flag để hợp thức hóa những đường truy cập không đồng bộ khác.

### 4.1. `Thread.onSpinWait()` không tạo bảo đảm bộ nhớ

`Thread.onSpinWait()` là một gợi ý cho runtime/processor trong vòng chờ bận trên Java hiện đại. Nó **không phải** thao tác volatile, monitor lock hoặc một hàng rào bộ nhớ thay thế cho đồng bộ.

Trong ví dụ, bảo đảm đến từ `ready` là volatile. Có thể bỏ `onSpinWait()` mà vẫn giữ quan hệ bộ nhớ; vòng lặp chỉ kém tối ưu hơn về mặt gợi ý CPU.

### 4.2. Nếu bỏ volatile thì sao?

Nếu `ready` là trường boolean bình thường và hai luồng truy cập không có đồng bộ khác:

```java
final class BrokenMessage {
    int payload;
    boolean ready;
}

// Producer
broken.payload = 42;
broken.ready = true;

// Consumer
while (!broken.ready) {
    // Có data race trên ready.
}
System.out.println(broken.payload);
```

Không có cạnh `synchronizes-with` giữa hai luồng. Consumer không được bảo đảm nhìn thấy cập nhật `ready` hoặc `payload`. Trình biên dịch/JIT có thể tối ưu việc đọc lặp; vòng chờ có thể không kết thúc như người viết mong muốn.

Không được dựa vào việc “máy của tôi luôn in 42” để kết luận code an toàn. Một lần chạy quan sát được không chứng minh mọi execution hợp lệ đều có cùng kết quả.

## 5. Tính bắc cầu qua ba luồng

Tính bắc cầu trở nên rõ hơn khi dữ liệu đi qua một luồng trung gian. Ví dụ dưới đây dùng hai cờ volatile để nối ba thread:

```java
final class RelayState {
    int payload;
    volatile boolean firstReady;
    volatile boolean secondReady;
}

RelayState state = new RelayState();

Thread producer = new Thread(() -> {
    state.payload = 42;
    state.firstReady = true;
});

Thread relay = new Thread(() -> {
    while (!state.firstReady) {
        Thread.onSpinWait();
    }
    state.secondReady = true;
});

Thread consumer = new Thread(() -> {
    while (!state.secondReady) {
        Thread.onSpinWait();
    }
    System.out.println(state.payload);
});

producer.start();
relay.start();
consumer.start();

consumer.join();
relay.join();
producer.join();
```

Trong điều kiện các luồng hoàn thành bình thường, consumer in `42`. Chuỗi quan hệ:

| Bước | Hành động | Quan hệ |
| --- | --- | --- |
| 1 | Producer ghi `payload = 42` | `P1` |
| 2 | Producer ghi `firstReady = true` | `P1 hb P2` theo program order |
| 3 | Relay đọc `firstReady` và thấy `true` | `P2 sw R1` |
| 4 | Relay ghi `secondReady = true` | `R1 hb R2` theo program order |
| 5 | Consumer đọc `secondReady` và thấy `true` | `R2 sw C1` |
| 6 | Consumer đọc `payload` | `C1 hb C2` theo program order |

Ghép lại:

```text
P1 hb P2
P2 sw R1  => P2 hb R1
R1 hb R2
R2 sw C1  => R2 hb C1
C1 hb C2

Suy ra: P1 hb C2.
```

Producer không khóa cùng monitor với consumer, và consumer không đọc trực tiếp `firstReady`. Tuy nhiên, relay tạo cầu nối bằng cách đọc cờ thứ nhất rồi ghi cờ thứ hai. **Tính bắc cầu nối toàn bộ chuỗi thành một bảo đảm nhìn thấy dữ liệu.**

Ví dụ dùng vòng chờ bận để làm rõ quan hệ; trong ứng dụng thật, cân nhắc `CountDownLatch`, `BlockingQueue`, `Future` hoặc các cơ chế chờ phù hợp để không đốt CPU.

## 6. Tính bắc cầu qua monitor lock

`synchronized` tạo quan hệ đồng bộ qua monitor. Một thao tác mở khóa monitor synchronizes-with những thao tác khóa tiếp theo trên cùng monitor.

Ví dụ:

```java
final class SharedConfig {
    int port;
    boolean configured;
    final Object lockA = new Object();
    final Object lockB = new Object();
}
```

Thread A ghi cấu hình rồi mở khóa `lockA`:

```java
synchronized (config.lockA) {
    config.port = 8080;
    config.configured = true;
}
```

Thread B khóa `lockA`, đọc cấu hình và sau đó công bố một cờ volatile:

```java
synchronized (config.lockA) {
    if (config.configured) {
        configReady = true; // Giả sử configReady là volatile.
    }
}
```

Thread C đợi `configReady` rồi đọc `config.port`:

```java
while (!configReady) {
    Thread.onSpinWait();
}
System.out.println(config.port);
```

Chuỗi:

1. Các phép ghi `port` và `configured` đứng trước thao tác mở khóa `lockA` theo program order.
2. Mở khóa `lockA` synchronizes-with lần khóa `lockA` tiếp theo của B.
3. B đọc dữ liệu sau khi khóa, rồi ghi `configReady` trước khi rời phương thức theo program order.
4. Ghi volatile `configReady` synchronizes-with lần đọc volatile tương ứng của C.
5. C đọc `port` sau lần đọc volatile thành công.

Vì vậy, thao tác ghi `port` của A happens-before thao tác đọc `port` của C. Cờ `configReady` ở đây phải là volatile và được công bố sau khi B đọc cấu hình.

**Không được thay `lockA` của B bằng một monitor khác `lockB` rồi vẫn khẳng định có cạnh unlock/lock.** Quan hệ monitor yêu cầu đúng cùng monitor; nếu khác monitor, cần một cạnh đồng bộ khác để nối chuỗi.

## 7. Những cạnh happens-before quan trọng trong Java

Bảng này là danh sách các cơ chế nền tảng thường dùng để lập luận. Tên phương thức và hợp đồng chi tiết được định nghĩa trong JLS/API.

| Cơ chế | Cạnh đồng bộ hoặc bảo đảm memory consistency | Phạm vi |
| --- | --- | --- |
| Program order | Hành động trước trong cùng luồng hb hành động sau | Một thread |
| Monitor | Unlock monitor sw lock tiếp theo trên cùng monitor | Các thread cùng monitor |
| Volatile | Ghi volatile sw đọc volatile tiếp theo của cùng biến | Các thread cùng biến volatile |
| Thread start | Hành động trước lời gọi `start()` hb hành động đầu tiên trong thread mới | Thread tạo và thread mới |
| Thread join | Hành động của thread kết thúc hb hành động sau khi thread khác phát hiện kết thúc, như `join()` trả về | Thread kết thúc và thread join |
| Interrupt | Lời gọi `interrupt()` sw điểm thread khác xác định trạng thái interrupted | Các thread liên quan |
| Executor | Hành động trước khi submit task hb lúc task bắt đầu chạy | Producer và worker |
| Future | Hành động trong computation hb hành động sau khi `Future.get()` trả về thành công | Worker và thread nhận kết quả |
| CountDownLatch | Hành động trước `countDown()` hb hành động sau `await()` trả về thành công | Thread phát tín hiệu và thread chờ |
| BlockingQueue | Hành động trước khi đặt phần tử vào queue hb thao tác truy cập/loại bỏ phần tử đó ở thread khác | Producer và consumer |

Các dòng liên quan API concurrency là **memory consistency effects** được tài liệu API công bố. Chúng cho phép lập luận về tính nhìn thấy dữ liệu mà không cần tự xây mọi cạnh từ monitor hoặc volatile.

### 7.1. Thread.start(): công bố dữ liệu cho thread mới

```java
final class TaskInput {
    int value;
}

TaskInput input = new TaskInput();
input.value = 7;

Thread worker = new Thread(() -> {
    System.out.println(input.value); // 7
});

worker.start();
```

Các hành động trong thread tạo trước lời gọi `start()` happens-before hành động đầu tiên của thread mới. Do đó, dữ liệu được ghi trước `start()` được công bố an toàn cho thread mới, miễn không có một đường ghi cạnh tranh khác.

Việc tạo thread không đồng bộ hóa các cập nhật xảy ra **sau** lời gọi `start()`. Nếu main tiếp tục sửa `input.value` trong khi worker đọc, cần một cơ chế đồng bộ bổ sung.

### 7.2. Thread.join(): nhận kết quả sau khi thread kết thúc

```java
final class Result {
    int value;
}

Result result = new Result();

Thread worker = new Thread(() -> {
    result.value = 99;
});

worker.start();
worker.join();

System.out.println(result.value); // 99
```

Khi `join()` trả về sau khi worker kết thúc, các hành động của worker happens-before các hành động tiếp theo trong thread gọi `join()`. Đây là cách đơn giản để nhận dữ liệu do một thread hoàn thành tạo ra.

Nếu `join(timeout)` trả về vì hết thời gian trong khi thread vẫn còn chạy, không thể suy ra cạnh kết thúc thread. Phải kiểm tra trạng thái kết thúc hoặc dùng cơ chế kết quả có hợp đồng rõ.

### 7.3. ExecutorService và Future

Các API executor cũng định nghĩa memory consistency effects:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

final class Input {
    int value;
}

Input input = new Input();
input.value = 123;

ExecutorService executor = Executors.newSingleThreadExecutor();
try {
    Future<Integer> future = executor.submit(() -> input.value * 2);

    int result = future.get();
    System.out.println(result); // 246
} finally {
    executor.shutdown();
}
```

Hai cạnh hữu ích:

1. Các hành động trong thread trước khi submit `Runnable`/`Callable` happens-before việc thực thi task bắt đầu.
2. Các hành động trong computation được đại diện bởi `Future` happens-before các hành động sau khi `Future.get()` trả về thành công ở thread khác.

Nhờ vậy, `input.value` ghi trước `submit` được worker nhìn thấy, và kết quả task được thread gọi `get()` nhận sau khi computation hoàn thành. Không cần tự đánh dấu `input.value` là volatile chỉ để truyền dữ liệu bất biến sau submit trong mẫu này.

Nếu main vẫn sửa `input.value` sau khi submit, hoặc nhiều task cùng sửa dữ liệu, các cạnh trên không tự giải quyết race mới đó.

### 7.4. CountDownLatch

`CountDownLatch` cung cấp một điểm đồng bộ rõ ràng:

```java
import java.util.concurrent.CountDownLatch;

final class SharedData {
    int value;
}

SharedData data = new SharedData();
CountDownLatch ready = new CountDownLatch(1);

Thread producer = new Thread(() -> {
    data.value = 55;
    ready.countDown();
});

Thread consumer = new Thread(() -> {
    try {
        ready.await();
        System.out.println(data.value); // 55
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

producer.start();
consumer.start();
```

Hành động ghi `data.value` trước `countDown()` happens-before hành động sau khi `await()` trả về thành công. Nếu consumer bị interrupt trước khi latch mở, nó không được phép tiếp tục đọc dữ liệu như thể đã nhận tín hiệu; ví dụ khôi phục trạng thái interrupt và kết thúc nhánh xử lý.

## 8. Dữ liệu nào được bảo đảm nhìn thấy?

Nếu một phép ghi `W` happens-before một phép đọc `R` trên cùng biến và không có một phép ghi khác nằm giữa theo các quy tắc JMM, phép đọc phải tuân thủ thứ tự đó. Cách nói “happens-before bảo đảm visibility” cần được hiểu cùng các quy tắc về execution hợp lệ và các lần ghi khác.

Ví dụ đơn giản chỉ có một lần ghi:

```java
class Box {
    int number;
}

Box box = new Box();

// Thread A
box.number = 10;
ready = true; // volatile

// Thread B
if (ready) {  // đọc volatile và thấy true
    System.out.println(box.number); // 10
}
```

Ở đây phép ghi `number = 10` happens-before phép đọc `number`. Nếu có nhiều writer, cần xác định thêm thứ tự của từng lần ghi; không nên suy ra rằng mọi lần đọc luôn nhận “giá trị mới nhất theo đồng hồ”.

### 8.1. Happens-before không làm các thao tác thành atomic

Ví dụ:

```java
volatile int count;

// Hai thread cùng thực hiện:
count++;
```

`count++` là chuỗi đọc, cộng, ghi chứ không phải một thao tác nguyên tử duy nhất. `volatile` tạo visibility/order cho các lần đọc/ghi volatile, nhưng không biến phép read-modify-write thành atomic. Hai thread có thể cùng đọc một giá trị rồi ghi đè kết quả của nhau.

Dùng `AtomicInteger.incrementAndGet()` hoặc khóa phù hợp nếu cần cập nhật nguyên tử:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger count = new AtomicInteger();
count.incrementAndGet();
```

Một API atomic có hợp đồng atomicity và memory effects riêng; cần chọn đúng operation cho yêu cầu. Không thay một phép cập nhật compound bằng volatile rồi giả định tính bắc cầu sẽ tự ngăn mất cập nhật.

## 9. Data race và cách happens-before giúp loại bỏ nó

Hai hành động được xem là **xung đột** nếu chúng truy cập cùng một biến và ít nhất một hành động là ghi. Nếu hai hành động xung đột không được sắp thứ tự bởi `happens-before`, chương trình có data race theo JMM.

Ví dụ:

```java
class Counter {
    int value;
}

// Thread A
counter.value++;

// Thread B
counter.value++;
```

Hai thao tác cùng đọc/ghi `value` nhưng không có đồng bộ. Chúng có thể bị xen kẽ, gây mất cập nhật. Đây là data race và phép tăng không atomic.

Một cách bảo vệ:

```java
class SafeCounter {
    private int value;

    public synchronized void increment() {
        value++;
    }

    public synchronized int get() {
        return value;
    }
}
```

Các lần gọi `increment()` và `get()` dùng cùng monitor của đối tượng `SafeCounter`. Unlock sau một lần vào synchronized sw lock tiếp theo trên cùng monitor, tạo thứ tự cần thiết giữa các thao tác. Phép tăng được thực hiện trong critical section nên không bị hai thread cập nhật đồng thời theo cách mất dữ liệu.

Một cách khác là dùng `AtomicInteger` nếu semantics phù hợp:

```java
final class AtomicCounter {
    private final java.util.concurrent.atomic.AtomicInteger value =
            new java.util.concurrent.atomic.AtomicInteger();

    void increment() {
        value.incrementAndGet();
    }

    int get() {
        return value.get();
    }
}
```

Điểm quan trọng là **xác định những cặp truy cập xung đột** rồi chứng minh chúng có quan hệ đồng bộ/atomic phù hợp, không chỉ tìm một vài dòng có `volatile`.

## 10. Những thao tác không tự tạo happens-before

Một số API thường bị nhầm là đồng bộ bộ nhớ chỉ vì chúng làm thay đổi lịch chạy:

| Thao tác | Có tự tạo cạnh `happens-before` không? | Giải thích |
| --- | --- | --- |
| `Thread.sleep(...)` | Không | Tạm dừng thread, không công bố dữ liệu |
| `Thread.yield()` | Không | Gợi ý scheduler, không phải memory synchronization |
| `Thread.onSpinWait()` | Không | Gợi ý vòng chờ bận, không thay volatile/lock |
| Tạo một object bình thường | Không nối các thread đang chia sẻ object | Khởi tạo object và publication là hai vấn đề khác nhau |
| In log ra console | Không phải cơ chế đồng bộ tổng quát cho dữ liệu ứng dụng | Không dựa vào side effect của logger để công bố state |
| Gọi một method bình thường | Không tạo cạnh giữa các thread | Chỉ có program order trong cùng thread |
| Chờ một khoảng thời gian cố định | Không | Thời gian trôi qua không tạo quan hệ bộ nhớ |

Ví dụ sai:

```java
// Thread A
shared.value = 10;

// Thread B
Thread.sleep(100);
System.out.println(shared.value);
```

`sleep(100)` không bảo đảm thread A đã chạy, cũng không tạo cạnh `happens-before` từ A sang B. Kể cả khi A hoàn thành trong 100 ms trên một máy cụ thể, đó vẫn không phải hợp đồng bộ nhớ.

Hãy thay bằng volatile, monitor, latch, queue, future hoặc API đồng bộ có hợp đồng rõ ràng.

## 11. Safe publication: dùng chuỗi happens-before để công bố object

**Safe publication** là cách làm cho một object được tạo ở một thread trở nên nhìn thấy đúng trạng thái đã khởi tạo ở thread khác thông qua một cơ chế có bảo đảm bộ nhớ.

Một số cách công bố an toàn thường dùng:

- Gán tham chiếu vào trường `volatile` rồi reader đọc trường volatile đó.
- Ghi tham chiếu trong vùng `synchronized` và reader đọc dưới cùng monitor.
- Công bố qua `final static` hoặc cơ chế khởi tạo class theo quy tắc Java.
- Truyền object qua `BlockingQueue` hoặc concurrent collection theo memory consistency effects.
- Tạo object trước `Thread.start()` và thread mới đọc sau khi bắt đầu.
- Truyền dữ liệu qua `ExecutorService`/`Future` theo hợp đồng submission và completion.

Ví dụ công bố tham chiếu qua volatile:

```java
final class Config {
    final int port;
    final String host;

    Config(int port, String host) {
        this.port = port;
        this.host = host;
    }
}

class ConfigHolder {
    private volatile Config current;

    void publish(Config config) {
        current = config;
    }

    Config read() {
        return current;
    }
}
```

Khi thread producer gán `current` và thread consumer đọc cùng trường volatile, volatile write/read tạo cạnh `happens-before`. Những hành động khởi tạo object trước phép ghi tham chiếu cũng được nối với các hành động sau phép đọc tham chiếu qua tính bắc cầu.

Điều này giả định object được xây dựng đúng và không tiếp tục bị sửa không đồng bộ sau publication. Một tham chiếu volatile **không biến toàn bộ object graph thành thread-safe cho các lần mutate về sau**.

### 11.1. Final fields có quy tắc đặc biệt

`final` fields có những bảo đảm khởi tạo đặc biệt của JMM nếu object được xây dựng đúng và `this` không thoát ra ngoài trước khi constructor hoàn thành. Điều này giúp các thread khác quan sát giá trị final đã được gán trong constructor ngay cả trong một số tình huống publication không được đồng bộ thông thường.

Tuy nhiên:

- Bảo đảm final-field không thay thế mọi yêu cầu safe publication cho các trường mutable.
- Không nên để `this` thoát ra trong constructor, ví dụ đăng ký listener hoặc khởi chạy thread dùng chính object trước khi khởi tạo xong.
- Nếu object chứa cấu trúc mutable, các thao tác sửa sau constructor vẫn cần đồng bộ phù hợp.

Đừng gộp final-field semantics vào một quy tắc đơn giản “final nghĩa là mọi thứ thread-safe”. Đây là một phần riêng của JMM, cần đọc JLS khi thiết kế class bất biến hoặc công bố object.

## 12. Tính bắc cầu qua API concurrent cấp cao

Không phải lúc nào ứng dụng cũng cần tự viết volatile flag hoặc synchronized block. Các API concurrent chuẩn công bố memory consistency effects để lập trình viên dùng như các cạnh trong chuỗi `happens-before`.

### 12.1. BlockingQueue: producer truyền dữ liệu cho consumer

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

final class WorkItem {
    int id;
    String description;
}

BlockingQueue<WorkItem> queue = new LinkedBlockingQueue<>();

// Producer
WorkItem item = new WorkItem();
item.id = 7;
item.description = "rebuild-index";
queue.put(item);

// Consumer
WorkItem received = queue.take();
System.out.println(received.id + ": " + received.description);
```

Các hành động trong producer trước khi đặt phần tử vào `BlockingQueue` happens-before các hành động sau khi thread khác truy cập hoặc lấy chính phần tử đó. Vì vậy consumer nhìn thấy những trường được thiết lập trước khi `put` trong ví dụ.

Sau khi consumer nhận object, nếu producer tiếp tục sửa `item.description` đồng thời, các thay đổi đó vẫn cần một giao thức đồng bộ riêng.

### 12.2. Concurrent collections

Các concurrent collection chuẩn cung cấp memory consistency effects khi truyền phần tử giữa các thread. Ví dụ, hành động trước khi đặt object vào concurrent collection happens-before hành động sau khi thread khác truy cập hoặc loại bỏ phần tử đó theo hợp đồng API.

Đây là một cách công bố object tự nhiên khi mô hình dữ liệu phù hợp với map/set/queue concurrent. Nó không có nghĩa mọi thao tác trên object được lưu trong collection đều tự atomic hoặc thread-safe.

### 12.3. CountDownLatch tạo chuỗi nhiều chặng

Có thể nối nhiều giai đoạn xử lý bằng latch:

```java
CountDownLatch loaded = new CountDownLatch(1);
CountDownLatch validated = new CountDownLatch(1);

// Thread A
loadData();
loaded.countDown();

// Thread B
loaded.await();
validateData();
validated.countDown();

// Thread C
validated.await();
publishResult();
```

Các hành động trước `countDown()` ở một giai đoạn happens-before các hành động sau `await()` tương ứng trả về thành công ở giai đoạn kế tiếp. Kết hợp với program order bên trong từng thread, ta có chuỗi bắc cầu từ `loadData()` đến `publishResult()`.

Mẫu này mô tả thứ tự bộ nhớ; trong ứng dụng thật, cần xử lý `InterruptedException`, lỗi ở từng giai đoạn và việc giải phóng latch khi pipeline thất bại để tránh thread chờ vô hạn.

## 13. Những hiểu lầm cần loại bỏ

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| A chạy xong trước B theo đồng hồ thì A hb B | Cần program order hoặc cạnh đồng bộ được JMM/API định nghĩa |
| Happens-before nghĩa là CPU phải chạy tuần tự tuyệt đối | Đây là quan hệ ngữ nghĩa về thứ tự và visibility, không phải lệnh cấm mọi tối ưu |
| A hb B và B hb C không liên quan đến A/C | Quan hệ có tính bắc cầu nên A hb C |
| Hai luồng cùng đọc một volatile bất kỳ thì đồng bộ với nhau | Cần cùng biến volatile và quan hệ đọc/ghi tương ứng |
| Unlock bất kỳ đồng bộ với lock bất kỳ | Phải là cùng monitor |
| `sleep` đủ để thread khác nhìn thấy dữ liệu | Sleep không tạo memory synchronization |
| `volatile int count; count++` là atomic | Volatile không làm phép read-modify-write thành một thao tác atomic |
| Một lần chạy in đúng kết quả chứng minh code không data race | Cần chứng minh mọi truy cập xung đột được sắp thứ tự |
| Đưa object vào collection bất kỳ cũng công bố an toàn | Cần API có memory consistency effect, không phải mọi collection đều concurrent |
| `Future.get()` chỉ đợi kết quả, không có ý nghĩa bộ nhớ | Completion của computation có memory consistency effect với các hành động sau get thành công |
| Final field làm toàn bộ object graph thread-safe | Final-field semantics có phạm vi riêng; mutable state vẫn cần đồng bộ |
| Có volatile flag là mọi field trong object luôn thread-safe | Chỉ các hành động được nối bởi giao thức publication có bảo đảm; mutation sau đó cần xử lý riêng |

## 14. Cách chứng minh một chuỗi happens-before

Khi review code nhiều luồng, hãy viết ra các hành động cụ thể rồi nối cạnh. Không nên chỉ ghi “đã dùng synchronized nên an toàn”.

Một quy trình hữu ích:

1. **Chọn phép ghi cần công bố:** ví dụ `payload = 42` ở Thread A.
2. **Chọn phép đọc cần bảo vệ:** ví dụ `int x = payload` ở Thread C.
3. **Tìm program order trước/sau:** phép ghi payload đứng trước thao tác release; phép đọc payload đứng sau thao tác acquire.
4. **Tìm cạnh synchronizes-with hoặc memory consistency effect:** cùng monitor, cùng volatile, start/join, latch, queue, future...
5. **Nối các cạnh:** nếu có chuỗi `A hb B`, `B hb C`, áp dụng tính bắc cầu.
6. **Kiểm tra có đường bypass không:** một thread khác có ghi payload ngoài giao thức hay không?
7. **Kiểm tra compound operation:** phép đọc/ghi có cần atomicity riêng hay không?
8. **Kiểm thử dưới tải và nhiều lịch chạy:** kiểm thử bổ sung hữu ích nhưng không thay chứng minh JMM.

Ví dụ lập luận dạng bảng:

| Thread | Hành động | Quan hệ kế tiếp |
| --- | --- | --- |
| Producer | `data = value` | Program order đến `queue.put(item)` |
| Producer | `queue.put(item)` | Memory consistency effect với consumer nhận phần tử |
| Consumer | `queue.take()` trả phần tử | Program order đến `read data` |

Từ đó, thao tác ghi trước `put` happens-before thao tác đọc sau `take`. Nếu consumer chuyển object sang thread khác qua một Future/latch tiếp theo, cần thêm cạnh cho chặng mới; tính bắc cầu tiếp tục nối toàn chuỗi.

## 15. Kiểm thử và công cụ

JMM quy định nhiều kết quả có thể hợp lệ khi chương trình có data race. Vì vậy, một test chạy 10.000 lần không thấy lỗi không chứng minh chương trình đúng.

Các cách hỗ trợ:

- Viết test có đồng bộ xác định để kiểm tra hợp đồng publication/visibility.
- Kiểm tra code path với nhiều thread và các tình huống shutdown/interruption.
- Dùng công cụ kiểm thử concurrency chuyên biệt như **OpenJDK jcstress** khi cần khảo sát các kết quả thực thi được phép của một mẫu bộ nhớ.
- Dùng profiler/logging để tìm vấn đề vận hành, nhưng không xem log timestamp là chứng minh happens-before.
- Review JMM và memory consistency contract của API đang dùng.

`Thread.sleep` trong test không thay thế latch/barrier; test nên dùng tín hiệu có hợp đồng rõ để xác định thời điểm các thread đi qua từng giai đoạn.

## 16. Bài tập tự đánh giá

### Bài 1: Ghép chuỗi volatile

Thread A thực hiện:

```java
data = 10;
flagA = true; // volatile
```

Thread B đợi `flagA` rồi thực hiện `flagB = true`; Thread C đợi `flagB` rồi đọc `data`. Giả sử mỗi flag chỉ có một writer và các reader quan sát giá trị `true`.

**Câu hỏi:** Vì sao C có thể đọc `data = 10` dù không đọc trực tiếp `flagA`?

**Đáp án:** Ghi `data` hb ghi `flagA` theo program order; ghi `flagA` sw lần đọc thành công của B; B đọc `flagA` hb ghi `flagB`; ghi `flagB` sw lần đọc thành công của C; lần đọc `flagB` hb đọc `data`. Tính bắc cầu nối phép ghi ban đầu tới phép đọc cuối.

### Bài 2: Sleep có đủ không?

Thread A gán `shared.value = 1`. Thread B gọi `Thread.sleep(100)` rồi đọc `shared.value`. Vì sao không thể kết luận B sẽ đọc được 1?

**Đáp án:** Sleep chỉ tạm dừng thread, không tạo cạnh synchronizes-with. Không có program order chung hoặc cơ chế đồng bộ nối A và B, nên không có bảo đảm happens-before.

### Bài 3: Hai monitor khác nhau

Thread A ghi dữ liệu trong `synchronized(lockA)`; Thread B đọc trong `synchronized(lockB)`. Cả hai monitor đều được khóa đúng cách. Có cạnh unlock/lock nối hai vùng không?

**Đáp án:** Không, vì monitor phải là cùng một object. Dùng hai lock khác nhau không tạo cạnh synchronizes-with giữa chúng.

### Bài 4: Volatile và phép tăng

Hai thread gọi `count++` trên cùng trường volatile. Vì sao vẫn có thể mất cập nhật?

**Đáp án:** `count++` là read-modify-write gồm nhiều thao tác. Volatile đảm bảo semantics đọc/ghi volatile nhưng không làm cả chuỗi trở thành một thao tác atomic. Dùng `AtomicInteger` hoặc synchronized.

### Bài 5: Start và join

Main gán `input = 5` trước `worker.start()`. Worker đọc `input` rồi ghi `result = 10` và kết thúc. Main gọi `worker.join()` thành công rồi đọc `result`. Những cạnh nào bảo đảm hai giá trị được truyền?

**Đáp án:** Ghi input trước `start()` hb hành động đầu tiên của worker; worker đọc input sau khi bắt đầu. Các hành động worker, gồm ghi result, hb hành động sau khi join trả về thành công. Tính bắc cầu nối ghi input đến đọc input và ghi result đến đọc result.

### Bài 6: Future

Thread A khởi tạo một object rồi submit task dùng object đó. Thread A gọi `future.get()` thành công và đọc kết quả task. Nêu hai memory consistency effects liên quan.

**Đáp án:** Hành động trước submit hb task bắt đầu thực thi; hành động trong computation hb các hành động sau `Future.get()` trả về thành công. Nếu có ghi đồng thời khác ngoài giao thức, vẫn cần đồng bộ riêng.

### Bài 7: Không có đường nối

Thread A ghi `x = 1`; Thread B ghi `y = 2`. Không có đồng bộ và hai trường độc lập. Có thể khẳng định A hb B hoặc B hb A không?

**Đáp án:** Không. Hai hành động ở các thread khác nhau và không có cạnh program order/synchronizes-with nối chúng; quan hệ hb là thứ tự bộ phận.

## 17. Checklist áp dụng trong dự án Java

Trước khi kết luận một biến được chia sẻ an toàn:

1. Xác định tất cả thread có thể đọc/ghi biến và object graph liên quan.
2. Đánh dấu các cặp truy cập xung đột, đặc biệt mọi lần ghi.
3. Xác định cơ chế release/acquire cụ thể: monitor, volatile, thread lifecycle hay concurrent API.
4. Kiểm tra các thao tác trước release và sau acquire nằm đúng vị trí trong program order.
5. Nối chuỗi bằng tính bắc cầu; không dựa vào thời gian thực hoặc log.
6. Xác nhận tất cả đường ghi/đọc đều tuân theo cùng giao thức, không có alias bypass.
7. Phân biệt visibility/order với atomicity của compound operation.
8. Kiểm tra publication và mutation sau publication là hai vấn đề riêng.
9. Xử lý interruption, cancellation, timeout và shutdown mà không phá hợp đồng đồng bộ.
10. Dùng API concurrent có memory consistency effects được tài liệu hóa khi phù hợp.
11. Không dùng sleep/yield để “sửa” data race.
12. Bổ sung test concurrency; với mẫu nhạy cảm, cân nhắc jcstress và review JMM.

## 18. Tài liệu tham khảo

- [Java Language Specification `17.4.5 — Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5): định nghĩa program order, synchronizes-with và tính bắc cầu của happens-before.
- [Java Language Specification `17.4.4 — Synchronization Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.4): thứ tự các hành động đồng bộ và các quan hệ synchronizes-with.
- [Java Language Specification `17.4.7 — Well-Formed Executions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.7): ràng buộc execution hợp lệ, đọc/ghi và happens-before consistency.
- [Java SE 25 API — `java.util.concurrent` package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): memory consistency effects của executor, future, concurrent collections và các API đồng thời.
- [Java SE 25 API — `CountDownLatch`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): bảo đảm bộ nhớ giữa `countDown()` và `await()`.
- [Java SE 25 API — `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): bảo đảm bộ nhớ khi truyền phần tử giữa producer và consumer.
- [OpenJDK jcstress](https://openjdk.org/projects/code-tools/jcstress/): công cụ hỗ trợ kiểm tra các hành vi concurrency và memory model.

**Ghi nhớ:** `happens-before` là quan hệ thứ tự bộ nhớ có tính bắc cầu. Hãy tìm cạnh đầu tiên từ program order hoặc synchronizes-with, nối các cạnh qua từng thread, rồi kết luận về visibility ở điểm đọc cuối. Nếu không có đường nối, đừng suy luận từ timestamp, sleep hoặc một lần chạy thử.
