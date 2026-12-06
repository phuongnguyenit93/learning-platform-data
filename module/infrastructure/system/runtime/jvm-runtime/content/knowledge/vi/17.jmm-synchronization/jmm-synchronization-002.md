# Happens-before và cách suy luận việc truyền dữ liệu giữa các luồng

Trong Java, việc một thread ghi dữ liệu trước một thread khác theo thời gian đồng hồ chưa đủ để bảo đảm thread đọc nhìn thấy dữ liệu mới. Muốn suy luận chính xác về việc truyền dữ liệu, cần xác định quan hệ **happens-before (HB)** giữa các hành động. Quan hệ này là nền tảng của Java Memory Model (JMM): nó cho biết những ghi nào được công bố cho những lần đọc nào, và những thao tác nào phải được quan sát theo thứ tự.

Happens-before được xây dựng từ thứ tự chương trình trong từng thread và các cạnh đồng bộ như volatile write/read, monitor unlock/lock, thread start/join cùng những API concurrency có memory consistency guarantee. Khi kết hợp các cạnh bằng tính bắc cầu, ta có thể chứng minh một lần ghi ở thread sản xuất dữ liệu được nhìn thấy tại thread tiêu thụ dữ liệu.

Bài học tập trung vào cách đọc và dựng đồ thị happens-before. Bạn sẽ học cách nhận diện cạnh đồng bộ, lần theo chuỗi truyền dữ liệu, phân biệt thứ tự bộ nhớ với thời gian thực, kiểm tra các lần ghi xen giữa, rồi áp dụng vào các mô hình handoff thường gặp như volatile flag, lock, queue, latch và Future.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa happens-before và giải thích vì sao đây là quan hệ thứ tự bộ nhớ có tính bắc cầu.
2. Phân biệt program order, synchronizes-with và happens-before.
3. Nhận diện các cạnh HB do volatile, monitor, thread lifecycle và concurrency utilities tạo ra.
4. Dựng đồ thị HB từ code có nhiều thread.
5. Suy luận khi nào một lần ghi được công bố cho một lần đọc field thường.
6. Phát hiện trường hợp có HB nhưng một lần ghi cũ không còn là giá trị được đọc do có lần ghi khác xen giữa.
7. Chọn cơ chế handoff phù hợp cho producer-consumer, worker task và trạng thái chia sẻ.
8. Phân tích stale read, lost update, unsafe publication và data race.
9. Hiểu giới hạn của sleep, logging, timestamp và thread dump khi điều tra memory visibility.
10. Viết và review code đa luồng dựa trên quan hệ HB thay vì phỏng đoán hành vi CPU.

## 1. Happens-before là gì?

### 1.1. Quan hệ thứ tự bộ nhớ giữa các hành động

Happens-before là quan hệ thứ tự bộ nhớ được định nghĩa bởi JMM. Nếu hành động A happens-before hành động B, các bảo đảm bộ nhớ của Java yêu cầu B phải được xử lý như một hành động xảy ra sau A trong mô hình bộ nhớ.

Ví dụ, trong cùng một thread:

~~~java
int payload = 42;
boolean ready = true;
~~~

Ghi payload đứng trước ghi ready trong program order. Vì vậy, ghi payload happens-before ghi ready.

Nhưng điều đó chỉ tạo quan hệ trong thread ghi. Nếu một thread khác đọc ready và payload, ta vẫn cần một cạnh đồng bộ nối thread ghi với thread đọc.

### 1.2. Ba thành phần để xây dựng quan hệ HB

Có thể suy luận HB bằng ba quy tắc:

1. **Program order:** trong cùng một thread, hành động trước theo thứ tự chương trình happens-before hành động sau.
2. **Synchronizes-with:** một số cặp hành động đồng bộ tạo cạnh từ hành động phát hành tới hành động nhận.
3. **Transitivity:** nếu A happens-before B và B happens-before C, thì A happens-before C.

~~~mermaid
flowchart LR
    A["A: ghi payload"] -->|"Program order"| B["B: công bố trạng thái"]
    B -->|"Synchronizes-with"| C["C: nhận trạng thái"]
    C -->|"Program order"| D["D: đọc payload"]
    A -. "Happens-before qua tính bắc cầu" .-> D
~~~

Nếu A là lần ghi payload, B là volatile write của flag, C là volatile read thấy lần ghi đó, và D là lần đọc payload, thì A happens-before D.

### 1.3. Happens-before là quan hệ một phần

HB không phải một timeline toàn cục buộc mọi hành động của mọi thread phải có một thứ tự duy nhất.

Nếu hai hành động không được nối với nhau bằng program order hoặc các cạnh đồng bộ theo một chuỗi hợp lệ, chúng có thể không được sắp xếp bởi HB. Ta gọi chúng là unordered hoặc concurrent theo quan hệ bộ nhớ, dù trên thực tế một hành động có thể xảy ra sớm hơn theo đồng hồ.

Ví dụ:

~~~java
// Thread A
x = 1;

// Thread B
y = 1;
~~~

Nếu không có giao tiếp hoặc đồng bộ giữa hai thread, hai lần ghi không có quan hệ HB với nhau. JMM không yêu cầu thread A phải được xem là chạy trước thread B.

### 1.4. Happens-before không đồng nghĩa với thời gian thực

Giả sử log ghi:

~~~text
10:00:00.001 Thread A: write value
10:00:00.003 Thread B: read value
~~~

Timestamp cho thấy lần ghi được log trước lần đọc. Nhưng timestamp không tự tạo cạnh happens-before. Đồng hồ có thể có độ phân giải thấp, log có buffering, và thao tác ghi log có thể xảy ra ở thời điểm khác với access bộ nhớ.

Muốn kết luận visibility, cần tìm cơ chế đồng bộ trong code và API contract.

### 1.5. Happens-before không phải lệnh flush RAM

HB là hợp đồng ngữ nghĩa. JVM có thể triển khai bằng memory barrier, cache-coherence operation, compiler constraint hoặc cơ chế khác tùy kiến trúc.

Không cần lập trình viên tự flush cache. Nhiệm vụ của code là dùng đúng cơ chế Java tạo ra quan hệ HB.

## 2. Program order: cạnh đầu tiên trong đồ thị

### 2.1. Thứ tự trong một thread

Các hành động của một thread có program order theo ngữ nghĩa Java. Ví dụ:

~~~java
void publish() {
    int a = 10;        // A
    int b = a + 5;     // B
    state = b;         // C
}
~~~

Ta có A HB B và B HB C; do tính bắc cầu, A HB C.

Compiler có thể tối ưu hoặc reorder lệnh máy nếu vẫn giữ hành vi được JMM cho phép. Program order nói về thứ tự ngữ nghĩa của hành động, không bắt buộc CPU phải phát lệnh vật lý theo đúng thứ tự source code.

### 2.2. Program order không tự nối hai thread

~~~java
// Thread A
payload = 42;

// Thread B
int value = payload;
~~~

Mỗi thread có program order riêng, nhưng giữa hai hành động trên chưa có cạnh đồng bộ. Chỉ vì thread A chạy xong trước thread B theo quan sát của một lần debug không đủ để chứng minh B phải thấy 42.

### 2.3. Dựng đồ thị theo từng thread trước

Khi đọc code đa luồng, trước tiên hãy tách các hành động theo thread:

~~~text
Thread A:  A1 -> A2 -> A3
Thread B:  B1 -> B2 -> B3
Thread C:  C1 -> C2
~~~

Mũi tên trong từng hàng là program order. Sau đó mới thêm các cạnh synchronizes-with giữa các thread. Khi đồ thị đã đủ cạnh, dùng tính bắc cầu để suy ra quan hệ HB còn lại.

Cách làm này giúp tránh việc nhìn thấy hai dòng code gần nhau rồi mặc định chúng có quan hệ bộ nhớ.

## 3. Các cạnh synchronizes-with quan trọng

### 3.1. Volatile write và volatile read

Một lần ghi vào biến volatile synchronizes-with các lần đọc tiếp theo của cùng biến theo synchronization order.

~~~java
class Mailbox {
    int payload;
    volatile boolean ready;

    void send() {
        payload = 42;   // A
        ready = true;   // B: volatile write
    }

    int receive() {
        if (ready) {    // C: volatile read
            return payload; // D
        }
        return -1;
    }
}
~~~

Nếu C đọc giá trị true được công bố bởi B, ta có:

- A HB B do program order.
- B synchronizes-with C vì B là volatile write và C là volatile read phù hợp.
- C HB D do program order.
- Suy ra A HB D.

Vì thế, reader nhìn thấy payload được ghi trước lần công bố đó.

Một lần đọc volatile trả về false chưa chứng minh producer chưa chạy; reader có thể đã đọc giá trị cũ trước khi producer công bố. Code cần xử lý trạng thái chưa sẵn sàng.

### 3.2. Mỗi biến volatile tạo protocol riêng

Nếu producer ghi ready nhưng consumer đọc một biến volatile khác, không thể tự động nối hai thao tác:

~~~java
volatile boolean ready;
volatile boolean started;

// Writer
payload = 42;
ready = true;

// Reader
if (started) {
    use(payload);
}
~~~

Việc đọc started không nhận dữ liệu được công bố qua ready. Hai biến volatile khác nhau không tạo ra cạnh đồng bộ chỉ vì cả hai đều volatile.

Hãy dùng cùng một biến làm điểm handoff hoặc một primitive đồng bộ có hợp đồng phù hợp.

### 3.3. Monitor unlock và lock

Một thao tác unlock trên monitor M synchronizes-with các thao tác lock tiếp theo trên cùng monitor M trong synchronization order.

~~~java
class SharedBox {
    private final Object lock = new Object();
    private int payload;

    void write(int value) {
        synchronized (lock) {
            payload = value; // A
        } // B: unlock lock
    }

    int read() {
        synchronized (lock) { // C: lock cùng object
            return payload;   // D
        }
    }
}
~~~

Ta có A HB B, B synchronizes-with C, C HB D. Do đó A HB D.

Reader phải dùng đúng monitor object. Nếu writer khóa lockA còn reader khóa lockB, không có cạnh unlock/lock này.

### 3.4. Synchronized method

Instance synchronized method khóa monitor của this:

~~~java
synchronized void update() {
    state = READY;
}
~~~

Static synchronized method khóa object Class tương ứng:

~~~java
static synchronized void updateGlobal() {
    globalState = READY;
}
~~~

Một instance method và một static method không tự đồng bộ với nhau vì chúng dùng monitor khác nhau.

### 3.5. ReentrantLock

ReentrantLock cung cấp lock/unlock với memory synchronization effects tương ứng. Một lần unlock lock và lần lock thành công tiếp theo trên cùng lock tạo quan hệ visibility theo hợp đồng của Lock.

~~~java
private final Lock lock = new ReentrantLock();
private int value;

void write(int next) {
    lock.lock();
    try {
        value = next;
    } finally {
        lock.unlock();
    }
}

int read() {
    lock.lock();
    try {
        return value;
    } finally {
        lock.unlock();
    }
}
~~~

Luôn đặt unlock trong finally để tránh giữ lock khi có exception. Reader và writer phải dùng cùng lock instance.

### 3.6. Thread.start()

Mọi hành động xảy ra trước khi gọi Thread.start() happens-before mọi hành động trong thread mới.

~~~java
int[] input = {10, 20};

Thread worker = new Thread(() -> {
    System.out.println(input[0]);
});

input[0] = 42;  // A
worker.start(); // B
~~~

A happens-before các hành động trong worker. Vì vậy worker nhìn thấy dữ liệu được ghi trước start.

Nếu main tiếp tục sửa input[0] sau start trong khi worker đọc, lần sửa mới không được bảo vệ bởi cạnh start ban đầu; cần thêm đồng bộ.

### 3.7. Thread termination và join()

Các hành động của thread happens-before thread khác phát hiện thread đó đã kết thúc, ví dụ khi join() trả về thành công.

~~~java
int[] result = new int[1];

Thread worker = new Thread(() -> {
    result[0] = 99; // A
});

worker.start();
worker.join();      // B
System.out.println(result[0]); // C
~~~

A happens-before B và B đứng trước C trong program order của thread main. Vì vậy A happens-before C.

join() vừa chờ thread kết thúc vừa cung cấp quan hệ visibility. Một vòng lặp polling trên field thường không có cùng bảo đảm.

### 3.8. Interrupt và phát hiện interrupt

Lời gọi interrupt() synchronizes-with hành động mà thread đích dùng để phát hiện trạng thái interrupt.

Có thể phát hiện qua Thread.interrupted(), isInterrupted() hoặc exception InterruptedException trong API blocking tương ứng.

Interrupt là tín hiệu hợp tác để dừng hoặc hủy công việc. Nó không tự động dừng thread, không bảo đảm thread đã hoàn tất cleanup và không thay thế protocol bảo vệ dữ liệu mutable.

### 3.9. Class initialization

Việc khởi tạo class/interface được JVM đồng bộ. Các hành động trong static initializer xảy ra trước khi một thread khác sử dụng class sau khi initialization hoàn tất.

~~~java
final class Defaults {
    static final Map<String, String> VALUES = loadDefaults();

    private static Map<String, String> loadDefaults() {
        Map<String, String> values = new HashMap<>();
        values.put("mode", "safe");
        return Collections.unmodifiableMap(values);
    }
}
~~~

Các thread sử dụng Defaults.VALUES sau khi class initialization hoàn tất sẽ quan sát kết quả khởi tạo. Đây là nền tảng của initialization-on-demand holder idiom.

### 3.10. Default initialization

Các giá trị mặc định của field (0, false, null) được thiết lập trước các hành động khác của chương trình. Điều này không có nghĩa mọi lần ghi sau đó tự động được công bố cho mọi thread; publication của các thay đổi tiếp theo vẫn cần HB.

## 4. Các API concurrency cũng tạo quan hệ HB

Không phải mọi protocol truyền dữ liệu đều cần tự viết bằng volatile hoặc monitor. Các API trong java.util.concurrent có memory consistency effects được mô tả trong hợp đồng của chúng.

### 4.1. ExecutorService và Future

Các hành động trước khi submit một task vào ExecutorService happens-before các hành động trong task đó. Các hành động trong task happens-before thao tác lấy kết quả thành công qua Future.get().

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();

int input = 21; // A
Future<Integer> future = pool.submit(() -> input * 2); // B
int result = future.get(); // C

pool.shutdown();
~~~

A happens-before hành động trong task. Các hành động trong task happens-before C khi get() lấy kết quả hoàn tất. Do đó kết quả task được công bố cho caller.

Nếu biến được sửa đồng thời sau khi submit, những lần sửa đó cần protocol riêng.

### 4.2. CountDownLatch

Các hành động trước countDown() happens-before các hành động sau khi một await() tương ứng trả về thành công.

~~~java
CountDownLatch ready = new CountDownLatch(1);
int[] config = new int[1];

Thread producer = new Thread(() -> {
    config[0] = 8080; // A
    ready.countDown(); // B
});

producer.start();
ready.await();         // C
System.out.println(config[0]); // D
~~~

A HB B, B được công bố qua latch tới C, rồi C HB D. Main thread nhìn thấy giá trị 8080.

Nếu latch có count lớn hơn 1, mỗi countDown() làm giảm count. await() chỉ trả về khi count về 0; protocol cần bảo đảm mọi producer hoàn tất ghi dữ liệu trước countDown() tương ứng.

### 4.3. BlockingQueue

Các hành động trước khi đưa một object vào BlockingQueue happens-before các hành động sau khi thread khác lấy hoặc truy cập object đó theo memory consistency guarantee của queue.

~~~java
BlockingQueue<Message> queue = new ArrayBlockingQueue<>(10);

Thread producer = new Thread(() -> {
    Message message = new Message();
    message.setPayload("hello");
    queue.put(message);
});

Thread consumer = new Thread(() -> {
    try {
        Message message = queue.take();
        System.out.println(message.getPayload());
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

producer.start();
consumer.start();
~~~

Producer hoàn tất việc thiết lập message trước put(). Consumer lấy message bằng take() rồi đọc payload. Queue là điểm handoff và cung cấp đồng bộ cần thiết cho dữ liệu đã được đưa vào.

Sau khi đưa vào queue, nếu producer vẫn tiếp tục mutate cùng object trong khi consumer đọc, đó là một giao thức chia sẻ mutable state mới và cần đồng bộ riêng. Queue không khóa object payload vĩnh viễn.

### 4.4. Semaphore

Một lần release() trên Semaphore có quan hệ memory consistency với một lần acquire() thành công tiếp theo trên cùng semaphore.

~~~java
Semaphore gate = new Semaphore(0);
int[] result = new int[1];

Thread producer = new Thread(() -> {
    result[0] = 7;
    gate.release();
});

producer.start();
gate.acquire();
System.out.println(result[0]);
~~~

release() phát hành permit và đồng bộ dữ liệu đã ghi trước đó; acquire() nhận permit. Semaphore thường được dùng để giới hạn số hoạt động đồng thời, nhưng cũng có memory consistency effect.

Cần phân biệt acquire() thành công với các thao tác kiểm tra permit không chờ như availablePermits(). Chỉ dựa vào một giá trị quan sát được mà không có acquire không tạo cùng protocol handoff.

### 4.5. CyclicBarrier và Phaser

Các hành động trước khi một thread gọi await() tại CyclicBarrier happens-before hành động của barrier action, nếu có, và các hành động sau khi barrier action happens-before các hành động sau khi await() trả về ở các thread khác.

Phaser cung cấp bảo đảm đồng bộ tương tự theo phase. Chúng phù hợp khi nhiều worker cần hoàn tất một giai đoạn rồi cùng chuyển sang giai đoạn kế tiếp.

### 4.6. Exchanger

Với Exchanger, các hành động trước khi một thread gọi exchange() happens-before các hành động sau khi thread kia nhận object được trao đổi tương ứng.

Đây là cơ chế handoff hai chiều hữu ích khi hai thread trao đổi buffer hoặc state theo lượt.

### 4.7. Concurrent collections

Các concurrent collections cung cấp memory consistency guarantee cho việc đặt và truy cập phần tử theo API contract. Ví dụ, hành động trước khi đặt một object vào concurrent collection happens-before hành động truy cập hoặc gỡ object đó ở thread khác.

Tuy nhiên, collection thread-safe không tự biến object mutable được lưu bên trong thành thread-safe. Nếu object tiếp tục bị sửa sau khi publish, cần thêm protocol cho các mutation đó.

## 5. Quy trình suy luận happens-before

Khi phân tích một đoạn code, hãy làm theo các bước sau.

### Bước 1: Xác định state được chia sẻ

Liệt kê field, array, object và collection được nhiều thread truy cập. Với mỗi state, ghi rõ:

- Thread nào ghi?
- Thread nào đọc?
- Có read-modify-write không?
- Có nhiều field cần giữ chung một invariant không?
- Object có bị mutate sau khi publish không?

### Bước 2: Đánh dấu các hành động

Đặt tên cho hành động quan trọng: W là write, R là read, S là start, U là unlock, L là lock, VW là volatile write, VR là volatile read.

Ví dụ:

~~~text
Producer:
  P1: payload = 42
  P2: ready = true (volatile write)

Consumer:
  C1: read ready (volatile read)
  C2: read payload
~~~

### Bước 3: Thêm cạnh program order

Trong producer: P1 -> P2.

Trong consumer: C1 -> C2.

### Bước 4: Thêm cạnh synchronizes-with

Nếu C1 đọc giá trị được công bố bởi P2 trên cùng volatile variable, thêm P2 -> C1.

Nếu không thể chứng minh C1 đọc giá trị đó, không được tự thêm cạnh này.

### Bước 5: Dùng tính bắc cầu

Từ P1 -> P2 -> C1 -> C2, suy ra P1 HB C2.

### Bước 6: Kiểm tra lần ghi xen giữa

Nếu có một lần ghi khác W2 vào cùng field và W1 HB W2 HB R, lần đọc R có thể thấy W2 thay vì W1. HB bảo đảm ordering và visibility theo quan hệ, không buộc reader luôn thấy một giá trị lịch sử cụ thể khi có lần ghi mới hơn.

### Bước 7: Kiểm tra mọi cặp truy cập xung đột

Với mỗi field, nếu có hai thread truy cập và ít nhất một access là write, xác định chúng có được sắp xếp bởi HB không. Nếu không, có thể tồn tại data race.

### Bước 8: Đánh giá invariant và atomicity

Ngay cả khi mọi lần đọc/ghi đơn lẻ có visibility, một thao tác gồm nhiều bước có thể vẫn bị xen kẽ. Ví dụ balance -= amount và balance += amount không tự động atomic chỉ vì field là volatile.

### Bước 9: Chọn protocol đơn giản nhất

Ưu tiên:

- Immutable object được publish an toàn.
- Queue hoặc Future cho handoff dữ liệu.
- Latch/barrier cho phối hợp theo giai đoạn.
- Volatile cho trạng thái đơn giản.
- Lock cho invariant nhiều field hoặc critical section.
- Atomic/VarHandle cho thao tác nguyên tử có phạm vi rõ ràng.

## 6. Ví dụ dựng đồ thị HB chi tiết

### 6.1. Handoff bằng volatile flag

~~~java
class Packet {
    int code;
    String text;
    volatile boolean ready;

    void produce() {
        code = 200;           // P1
        text = "OK";          // P2
        ready = true;         // P3
    }

    String consume() {
        if (!ready) {         // C1
            return "WAIT";
        }
        return code + ":" + text; // C2
    }
}
~~~

Nếu C1 đọc thấy true từ P3, ta có:

| Cạnh | Lý do |
|---|---|
| P1 -> P2 | Program order |
| P2 -> P3 | Program order |
| P3 -> C1 | Volatile synchronizes-with |
| C1 -> C2 | Program order |

Từ đó P1 HB C2 và P2 HB C2. Consumer nhìn thấy cả code và text đã được ghi trước lần công bố.

Ví dụ này giả định producer publish một packet rồi không tiếp tục ghi đè các field trong khi consumer đọc. Nếu tái sử dụng cùng object cho nhiều packet, cần thiết kế protocol nhiều trạng thái hoặc dùng queue.

### 6.2. Handoff bằng monitor

~~~java
class PacketBox {
    private final Object lock = new Object();
    private Packet packet;

    void put(Packet next) {
        synchronized (lock) {
            packet = next;
        }
    }

    Packet get() {
        synchronized (lock) {
            return packet;
        }
    }
}
~~~

Ghi packet trong critical section happens-before lần đọc trong critical section sau khi acquire cùng lock. Nếu producer xây dựng đầy đủ next trước khi gọi put, các thao tác construction cũng nằm trước unlock và được công bố qua lock.

### 6.3. Handoff bằng queue

~~~java
BlockingQueue<Packet> queue = new LinkedBlockingQueue<>();

void producer() throws InterruptedException {
    Packet packet = new Packet();
    packet.setCode(200);
    packet.setText("OK");
    queue.put(packet);
}

Packet consumer() throws InterruptedException {
    return queue.take();
}
~~~

Queue chuyển quyền sở hữu theo quy ước ứng dụng: producer hoàn tất ghi trước khi put; consumer đọc sau take. Không nên tiếp tục sửa payload đồng thời từ producer sau put trừ khi có protocol bổ sung.

### 6.4. Handoff qua Future

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);

Future<Report> future = executor.submit(() -> {
    Report report = buildReport();
    return report;
});

Report report = future.get();
~~~

Các hành động tạo report trong task happens-before caller nhận kết quả qua get(). Nếu Report mutable và được chia sẻ cho nhiều thread sau khi nhận, cần đảm bảo những lần mutation tiếp theo.

## 7. Khi nào một lần ghi được nhìn thấy?

### 7.1. Quy tắc suy luận thực tế

Với một field thường, quy tắc đọc của JMM xét toàn bộ quan hệ HB giữa các lần ghi và lần đọc. Một lần ghi W không thể bị bỏ qua để đọc một lần ghi cũ hơn nếu W happens-before lần đọc R. Tuy nhiên, nếu có một lần ghi khác không được sắp xếp với R, chỉ biết W HB R vẫn chưa đủ để kết luận R chắc chắn trả về W. Để kết luận một giá trị cụ thể, cần xét mọi lần ghi cạnh tranh và chứng minh lần ghi đó là giá trị hợp lệ cuối cùng mà R có thể quan sát theo JMM.

Có thể tóm tắt:

~~~text
W: write value = 42
       |
       | happens-before
       v
R: read value
~~~

Nếu W là lần ghi duy nhất có thể được quan sát tại R theo quan hệ HB của chương trình, reader nhìn thấy 42. Khi có các lần ghi không được sắp xếp với R, phải phân tích chúng riêng; không nên rút gọn bài toán chỉ còn một đường HB.

### 7.2. Có write xen giữa

~~~text
W1: value = 42
       |
       v
W2: value = 99
       |
       v
R: read value
~~~

Nếu W1 HB W2 và W2 HB R, lần đọc R có thể thấy 99. Không nên nói "HB buộc reader thấy W1"; HB bảo đảm các hành động được sắp xếp, còn giá trị được đọc phụ thuộc các lần ghi liên quan và quy tắc JMM.

### 7.3. Hai lần ghi không có thứ tự HB

Nếu hai thread ghi cùng một field mà không có quan hệ HB, code có data race. Không thể suy ra một thứ tự ổn định giữa hai giá trị chỉ từ timestamp hoặc thứ tự log.

Cách sửa thường là dùng cùng lock, atomic update hoặc một protocol publish/consume có thứ tự rõ ràng.

### 7.4. Read không đồng bộ có thể stale

~~~java
class Shared {
    int value;
}

Shared shared = new Shared();

// Thread A
shared.value = 42;

// Thread B
int seen = shared.value;
~~~

Nếu không có cạnh HB nối write với read, reader có thể quan sát giá trị cũ. Một lần chạy cho thấy 42 không chứng minh code an toàn; một lần chạy cho thấy 0 cũng không chứng minh lỗi chắc chắn sẽ tái hiện mọi lúc.

## 8. Happens-before và data race

### 8.1. Data race

Một data race tồn tại khi hai hành động truy cập cùng biến từ các thread khác nhau, ít nhất một hành động là ghi, và hai hành động không được sắp xếp bằng happens-before.

Ví dụ:

~~~java
class UnsafeCounter {
    int count;

    void increment() {
        count++;
    }

    int get() {
        return count;
    }
}
~~~

Nếu nhiều thread gọi các method mà không có đồng bộ, có race trên count.

### 8.2. Data-race-free sequential consistency

Chương trình không có data race được đồng bộ đúng có thể được reasoning như một thứ tự thực thi tuần tự hợp lệ, giữ program order của từng thread. Đây là data-race-free guarantee thường được gọi là DRF-SC.

Điều này không có nghĩa mọi chương trình đồng bộ đều cho kết quả nghiệp vụ mong muốn. Nó chỉ giúp suy luận thứ tự thực thi nhất quán; thuật toán vẫn có thể sai logic, deadlock hoặc starvation.

### 8.3. Happens-before không tự bảo vệ thao tác nhiều bước

Giả sử một thread đọc balance, tính số dư mới rồi ghi lại. Một thread khác cũng thực hiện tương tự. Dù từng read/write có thể nhìn thấy nhau, nếu không có critical section hoặc atomic update thích hợp, hai cập nhật vẫn có thể mất.

Visibility và ordering không thay thế atomicity.

### 8.4. Không cần mọi access đều volatile nếu có lock nhất quán

Nếu mọi access tới một field đều nằm trong critical section được bảo vệ bởi cùng monitor, lock đã cung cấp mutual exclusion và visibility. Không cần thêm volatile cho field đó chỉ để ép đọc từ RAM.

Ngược lại, nếu một access đi ngoài lock, protocol bị phá vỡ. Cần kiểm tra toàn bộ đường truy cập, không chỉ writer.

## 9. Những trường hợp dễ suy luận sai

### 9.1. Sleep không tạo cạnh HB

~~~java
// Thread A
payload = 42;

// Thread B
Thread.sleep(100);
System.out.println(payload);
~~~

Sleep chỉ ảnh hưởng lịch chạy. Nó không tạo synchronizes-with với thread A.

### 9.2. Yield không tạo cạnh HB

Thread.yield() chỉ là gợi ý scheduler. Không dùng nó để công bố dữ liệu hoặc chờ thread khác hoàn tất.

### 9.3. Logging không phải memory protocol

Logging có thể dùng lock nội bộ hoặc queue, khiến timing thay đổi. Nếu thêm log làm lỗi biến mất, điều đó không chứng minh code đã có HB đúng.

### 9.4. Timestamp không thay thế synchronizes-with

Một log ở thread A xuất hiện trước log ở thread B không tạo quan hệ HB. Cần tìm điểm đồng bộ thực sự trong code hoặc API.

### 9.5. Volatile khác nhau không đồng bộ với nhau

Ghi volatile a rồi đọc volatile b không tạo cạnh volatile write/read trên cùng biến. Muốn truyền dữ liệu, hai bên phải phối hợp qua cùng điểm handoff.

### 9.6. Ghi reference atomic không đồng nghĩa publication an toàn

Một lần ghi reference không bị xé rách không bảo đảm các field của object đã được công bố. Dùng volatile reference, monitor, thread start hoặc một cơ chế handoff được định nghĩa để publish object an toàn.

### 9.7. Reader acquire nhầm lock

Writer khóa this, reader khóa một object khác. Hai monitor khác nhau không tạo quan hệ unlock/lock. Dùng một lock private chung cho tất cả access liên quan.

### 9.8. Dùng volatile cho check-then-act

~~~java
if (!initialized) {
    initialized = true;
    initializeResource();
}
~~~

Ngay cả khi initialized là volatile, hai thread có thể cùng thấy false rồi cùng đi vào initialize. Nếu chỉ được phép initialize một lần, cần synchronized, CAS đúng cách hoặc cơ chế initialization chuyên dụng.

### 9.9. Object mutable sau khi được đưa vào queue

Queue công bố các thao tác trước khi put. Nếu producer sửa object sau put trong lúc consumer đang đọc, đó là truy cập mutable state mới. Handoff an toàn không có nghĩa object được khóa mãi mãi.

### 9.10. Final field có semantics riêng nhưng không giải quyết mọi mutation

Final field được bảo đảm đặc biệt khi constructor hoàn tất đúng cách và this không escape. Những field mutable khác trong object vẫn cần publication và synchronization phù hợp.

## 10. Safe publication và truyền object

### 10.1. Publish sau khi khởi tạo hoàn tất

~~~java
final class Config {
    final String host;
    final int port;

    Config(String host, int port) {
        this.host = host;
        this.port = port;
    }
}
~~~

Tạo object trước, sau đó công bố reference qua volatile field:

~~~java
class ConfigHolder {
    private volatile Config current;

    void reload() {
        Config next = new Config("api.example", 8443);
        current = next;
    }

    Config get() {
        return current;
    }
}
~~~

Volatile write/read tạo HB cho việc publish. Final field còn có semantics khởi tạo riêng. Kết hợp immutable object với safe publication giúp việc reasoning đơn giản hơn.

### 10.2. Không để this escape

Không đăng ký listener, submit task dùng this, gọi callback có thể publish this, hoặc gán this vào static field trước khi constructor hoàn tất.

~~~java
class Dangerous {
    final int limit;

    Dangerous(Registry registry) {
        registry.register(this); // this escape
        limit = 100;
    }
}
~~~

Registry có thể làm object khả dụng cho thread khác trước khi constructor kết thúc. Hãy hoàn tất khởi tạo rồi đăng ký object.

### 10.3. Immutable snapshot

Nếu một cấu hình có nhiều field liên quan, tạo một snapshot immutable rồi thay thế một reference volatile:

~~~java
record Settings(String host, int port, boolean tls) {}

class SettingsStore {
    private volatile Settings current =
            new Settings("localhost", 8080, false);

    Settings get() {
        return current;
    }

    void update(Settings next) {
        current = next;
    }
}
~~~

Reader lấy một reference snapshot. Các field trong record là final, còn volatile reference công bố snapshot mới. Mỗi reader dùng snapshot đã lấy; các lần update thay thế object khác. Cú pháp record yêu cầu Java 16 trở lên.

## 11. Handoff và ownership giữa producer-consumer

### 11.1. Một handoff nên có điểm chuyển quyền rõ ràng

Producer-consumer dễ reasoning khi có một điểm duy nhất đánh dấu dữ liệu đã sẵn sàng:

- Volatile flag: producer publish, consumer observe.
- Monitor/lock: producer unlock, consumer lock.
- BlockingQueue: producer put, consumer take.
- Future: task hoàn tất, caller get.
- CountDownLatch: producer countDown, consumer await.

Tránh nhiều cờ hoặc nhiều lock không cần thiết cho cùng một protocol.

### 11.2. Chuyển ownership theo quy ước

Một cách thiết kế an toàn là producer ngừng mutate object sau khi handoff, consumer trở thành thread duy nhất xử lý object đó. Khi ownership rõ ràng, giảm số access đồng thời và giảm nhu cầu lock.

Nếu cần trả object về producer để tái sử dụng, hãy tạo một handoff ngược có đồng bộ riêng.

### 11.3. Buffer reuse cần protocol hai chiều

Ví dụ một buffer được producer ghi rồi consumer đọc. Producer không được ghi đè buffer trước khi consumer hoàn tất. Có thể dùng hai queue: queue chứa buffer rỗng và queue chứa buffer đã đầy.

~~~text
Producer:
  take empty buffer
  fill buffer
  put into full queue

Consumer:
  take full buffer
  process buffer
  put back into empty queue
~~~

Mỗi lần put/take là điểm handoff. Không chỉ có cạnh producer -> consumer; còn có cạnh consumer -> producer khi buffer được trả lại.

### 11.4. Không giữ lock khi gọi code bên ngoài nếu không cần

Nếu critical section gọi callback, I/O hoặc code không kiểm soát, lock có thể bị giữ lâu và gây deadlock hoặc contention. Hãy sao chép snapshot dưới lock, sau đó xử lý bên ngoài nếu semantics cho phép.

## 12. Thực hành: dựng đồ thị HB

### 12.1. Bài tập 1 — volatile flag

Cho code:

~~~java
int data = 0;
volatile boolean ready = false;

// Producer
data = 7;
ready = true;

// Consumer
if (ready) {
    print(data);
}
~~~

Hãy trả lời:

1. Cạnh program order nào tồn tại ở producer?
2. Cạnh program order nào tồn tại ở consumer?
3. Điều kiện nào để có synchronizes-with?
4. Khi consumer đọc true từ lần ghi tương ứng, data có được công bố không?
5. Nếu producer ghi data = 8 sau khi đặt ready, consumer có được bảo đảm nhìn thấy 8 không?

Đáp án: producer có data = 7 HB ready = true; nếu consumer volatile-read thấy giá trị true được publish, volatile write synchronizes-with read; read ready HB read data. Vì vậy data = 7 được công bố. Lần ghi data = 8 xảy ra sau volatile write không nằm trước điểm publish đó, nên không được bảo đảm bởi cạnh này.

### 12.2. Bài tập 2 — hai monitor khác nhau

~~~java
Object lockA = new Object();
Object lockB = new Object();
int value;

// Writer
synchronized (lockA) {
    value = 10;
}

// Reader
synchronized (lockB) {
    System.out.println(value);
}
~~~

Writer unlock lockA; reader lock lockB. Không có cạnh unlock/lock vì monitor khác nhau. value có data race.

Sửa bằng cách dùng cùng một lock object cho cả read và write.

### 12.3. Bài tập 3 — start và join

~~~java
int[] result = new int[1];

Thread t = new Thread(() -> result[0] = 123);
t.start();
t.join();
System.out.println(result[0]);
~~~

Ghi vào result xảy ra trong thread t. Thread kết thúc; main phát hiện termination qua join. Ghi happens-before thao tác sau join, nên main thấy 123.

### 12.4. Bài tập 4 — CountDownLatch

~~~java
int[] values = new int[2];
CountDownLatch done = new CountDownLatch(2);

// Worker 1
values[0] = 10;
done.countDown();

// Worker 2
values[1] = 20;
done.countDown();

// Main
done.await();
consume(values);
~~~

Mỗi worker ghi phần tử của mình trước countDown. Main chỉ tiếp tục sau khi count về 0. Các hành động trước các countDown tương ứng được công bố cho main sau await. Main có thể đọc cả hai phần tử.

### 12.5. Bài tập 5 — có ghi xen giữa

~~~java
int value = 0;
volatile boolean ready = false;

// Thread A
value = 1;
ready = true;

// Thread B
if (ready) {
    value = 2;
}

// Thread C
if (ready) {
    print(value);
}
~~~

Giả sử ready là volatile. Việc Thread C thấy true từ Thread A tạo HB từ các ghi trước volatile write của A tới thao tác sau volatile read của C. Nhưng Thread B có thể ghi value = 2 theo một đường khác. Muốn xác định C thấy giá trị nào, cần biết quan hệ HB của lần ghi từ B và cách B được kích hoạt. Không thể chỉ nói "ready true nên value luôn bằng 1".

### 12.6. Bài tập 6 — Future

~~~java
int[] state = new int[1];

Future<?> future = executor.submit(() -> {
    state[0] = 55;
});

future.get();
System.out.println(state[0]);
~~~

Task ghi state trước khi hoàn tất. Future.get() trả về sau khi task hoàn thành và tạo memory consistency effect, nên main thấy 55.

## 13. Chẩn đoán vấn đề truyền dữ liệu trong runtime

### 13.1. Bắt đầu bằng code path

Khi một thread đọc giá trị cũ hoặc thấy object chưa khởi tạo đầy đủ:

1. Xác định biến và object đang được chia sẻ.
2. Tìm mọi writer và reader.
3. Xác định điểm publish/handoff.
4. Dựng program order trong từng thread.
5. Tìm synchronizes-with phù hợp.
6. Kiểm tra chuỗi bắc cầu tới lần đọc.
7. Tìm các lần ghi khác có thể xen vào.
8. Kiểm tra mọi access xung đột có được HB sắp xếp không.

Đây là phân tích ở mức code và JMM. Một công cụ runtime không thể thay thế bước lập luận này.

### 13.2. Thread dump

Lấy thread dump:

~~~bash
jcmd PID Thread.print
~~~

Thread dump giúp phát hiện thread BLOCKED trên monitor, deadlock, thread chờ condition, queue hoặc Future. Nó cho biết trạng thái thread và stack tại thời điểm lấy dump.

Thread dump không liệt kê đầy đủ mọi quan hệ happens-before và không chứng minh một field có visibility đúng.

### 13.3. JFR

Có thể thu recording ngắn:

~~~bash
jcmd PID JFR.start name=handoff settings=profile duration=60s filename=handoff.jfr
jfr summary handoff.jfr
~~~

JFR giúp xem monitor contention, thread park, scheduling và execution sample tùy JDK/configuration. Nó hữu ích để phát hiện chi phí đồng bộ hoặc thread bị chặn.

JFR không phải data race detector tổng quát. Không có event contention không có nghĩa protocol HB đúng.

### 13.4. Stress test và jcstress

Một lỗi memory ordering có thể rất khó tái hiện. Stress test làm tăng xác suất xuất hiện race, nhưng kết quả không tái hiện lỗi không chứng minh code an toàn.

jcstress được thiết kế để khảo sát các kết quả thực thi của những litmus test concurrency nhỏ. Dùng nó để kiểm tra giả định về volatile, final field, CAS, publication và memory ordering trên nhiều runtime/kiến trúc.

### 13.5. Logging có thể làm thay đổi timing

Khi thêm log, breakpoint hoặc sleep, race có thể biến mất vì lịch chạy thay đổi. Đừng dùng việc lỗi không tái hiện sau khi thêm log làm bằng chứng sửa lỗi. Hãy kiểm tra protocol đồng bộ trong code.

## 14. Quy trình review một giao thức truyền dữ liệu

Dùng danh sách câu hỏi sau khi review code:

1. State nào được chia sẻ giữa các thread?
2. Ai là producer và ai là consumer?
3. Điểm publish/handoff chính xác là hành động nào?
4. Điểm nhận dữ liệu chính xác là hành động nào?
5. Cạnh synchronizes-with nào nối hai điểm đó?
6. Các thao tác tạo dữ liệu có đứng trước publish trong program order không?
7. Các thao tác đọc dữ liệu có đứng sau acquire/receive trong program order không?
8. Có thể suy ra write HB read bằng tính bắc cầu không?
9. Có write khác vào cùng field nằm giữa write và read không?
10. Object có tiếp tục mutable sau handoff không?
11. Có invariant nhiều field cần bảo vệ bằng cùng lock hoặc snapshot không?
12. Mọi đường truy cập có tuân thủ cùng protocol không?
13. Có trường hợp timeout, cancellation hoặc interruption làm bỏ qua điểm handoff không?
14. Có stress test hoặc jcstress cho giả định quan trọng không?

Nếu không thể vẽ được đường HB từ producer tới consumer, hãy xem protocol đang thiếu một cạnh đồng bộ.

## 15. Những nhầm lẫn cần tránh

1. **Cho rằng thread chạy trước theo đồng hồ thì thread khác tự thấy dữ liệu.** Thời gian thực không tạo HB.
2. **Cho rằng program order của một thread nối sang thread khác.** Cần synchronizes-with hoặc API memory consistency effect.
3. **Cho rằng mọi biến volatile đều đồng bộ với nhau.** Cạnh volatile write/read liên quan cùng biến.
4. **Cho rằng lock bất kỳ có thể nhận dữ liệu từ unlock bất kỳ.** Phải dùng cùng monitor hoặc cùng lock theo hợp đồng.
5. **Cho rằng sleep() hoặc yield() tạo visibility.** Chúng chỉ ảnh hưởng lịch chạy.
6. **Cho rằng log xuất hiện trước chứng minh write happens-before read.** Timestamp và thứ tự log không phải cạnh JMM.
7. **Cho rằng HB luôn buộc reader thấy một lần ghi cụ thể.** Một lần ghi khác có thể nằm giữa write và read theo HB.
8. **Cho rằng volatile giải quyết lost update.** Volatile không biến read-modify-write thành atomic.
9. **Cho rằng object đã vào queue thì có thể mutate tùy ý.** Các mutation sau handoff cần protocol riêng.
10. **Cho rằng concurrent collection bảo vệ mọi field của object chứa bên trong.** Nó chỉ bảo đảm operation collection và handoff theo API.
11. **Cho rằng join() chỉ chờ thời gian.** Nó còn tạo memory consistency guarantee khi phát hiện thread kết thúc.
12. **Cho rằng interrupt đồng nghĩa thread đã dừng.** Interrupt là tín hiệu hợp tác; cần chờ hoàn tất nếu cần kết quả cuối.
13. **Cho rằng final field thay thế mọi safe publication.** Final semantics có phạm vi riêng và yêu cầu constructor không escape.
14. **Cho rằng một lần chạy không thấy stale read chứng minh không có data race.** Race có thể hiếm và phụ thuộc runtime/CPU.
15. **Cho rằng thread dump hoặc JFR chứng minh không có lỗi HB.** Chúng hỗ trợ quan sát trạng thái và contention, không thay thế phân tích JMM.
16. **Cho rằng mọi API concurrency có cùng memory effects.** Phải đọc contract của đúng API và đúng thao tác.

## Kết luận

Happens-before là công cụ để chứng minh dữ liệu được truyền an toàn giữa các thread. Bắt đầu bằng program order trong từng thread, thêm các cạnh synchronizes-with do volatile, monitor, thread lifecycle hoặc concurrency API tạo ra, rồi dùng tính bắc cầu để nối lần ghi với lần đọc. Nếu không có đường HB, không thể dựa vào timestamp, sleep hay một lần chạy thành công để khẳng định visibility.

Khi phân tích giá trị được đọc, hãy kiểm tra cả những lần ghi xen giữa trên cùng biến. HB thiết lập thứ tự và khả năng công bố; nó không làm cho một giá trị cũ luôn thắng mọi lần ghi mới hơn. Đồng thời, HB không tự làm một chuỗi read-modify-write trở thành atomic.

Trong thiết kế ứng dụng, ưu tiên protocol handoff rõ ràng: volatile flag cho trạng thái đơn giản, cùng lock cho critical section, BlockingQueue cho producer-consumer, Future cho kết quả task và latch/barrier cho phối hợp theo giai đoạn. Dựng đồ thị HB trong code review, kiểm tra object có tiếp tục mutable sau khi handoff hay không, rồi dùng jcstress, JFR và thread dump đúng với vai trò của từng công cụ.
