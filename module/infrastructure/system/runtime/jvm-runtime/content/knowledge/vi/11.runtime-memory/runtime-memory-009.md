# Phân biệt vùng nhớ JVM với mô hình bộ nhớ Java (JMM)

Khi học bộ nhớ Java, hai khái niệm rất dễ bị trộn lẫn là **vùng dữ liệu runtime của JVM** và **Java Memory Model (JMM)**. Vùng dữ liệu runtime mô tả JVM tổ chức những loại trạng thái nào trong quá trình chạy: heap, JVM stack, method area, program counter và native method stack. JMM mô tả ý nghĩa của việc nhiều thread cùng đọc/ghi dữ liệu: khi nào một thread nhìn thấy thay đổi của thread khác, thứ tự thao tác nào được bảo đảm và thao tác nào là atomic.

Hai khái niệm có liên hệ nhưng trả lời hai câu hỏi khác nhau. Heap có thể là nơi chứa object và field được chia sẻ, nhưng việc một field nằm trên heap không tự bảo đảm thread khác nhìn thấy lần ghi mới nhất. Muốn có bảo đảm visibility và ordering, chương trình phải tạo quan hệ happens-before bằng những cơ chế như `synchronized`, `volatile`, `Thread.start()` hoặc `Thread.join()`.

## 1. Hai câu hỏi khác nhau về bộ nhớ

### 1.1 Vùng dữ liệu runtime trả lời câu hỏi “trạng thái được tổ chức ở đâu?”

Đặc tả JVM định nghĩa các runtime data areas để mô tả cấu trúc mà JVM cần khi thực thi chương trình. Một số vùng gắn với từng thread; một số vùng được chia sẻ giữa các thread. Đây là mô hình kiến trúc của máy ảo, không phải sơ đồ vật lý bắt buộc của RAM hay CPU cache.

Ví dụ:

- Object và array được quản lý trong heap.
- Mỗi thread có JVM stack chứa các frame của lời gọi phương thức Java.
- Mỗi thread có program counter register để theo dõi vị trí bytecode đang thực thi.
- Method area lưu cấu trúc theo lớp và runtime constant pool theo mô hình của đặc tả.

### 1.2 JMM trả lời câu hỏi “các thread quan sát thao tác của nhau như thế nào?”

JMM là tập quy tắc về tương tác giữa thread và bộ nhớ dùng chung. Nó xác định những bảo đảm về:

- **Visibility:** khi một thread ghi dữ liệu, trong điều kiện nào thread khác được bảo đảm nhìn thấy dữ liệu đó.
- **Ordering:** những thao tác nào phải được quan sát theo thứ tự nào; những phép tái sắp xếp nào không làm thay đổi ngữ nghĩa được phép xảy ra.
- **Atomicity:** thao tác nào được bảo đảm xảy ra như một đơn vị không bị quan sát ở trạng thái dở dang.
- **Happens-before:** quan hệ thứ tự và visibility giữa các hành động của những thread khác nhau.

JMM không yêu cầu JVM phải dùng một CPU cache cụ thể, một thanh ghi cụ thể hoặc một bố trí object cụ thể. Compiler và runtime được phép tối ưu, tái sắp xếp thao tác miễn là hành vi quan sát được vẫn tuân thủ JMM.

### 1.3 Bảng phân biệt nhanh

| Khía cạnh | JVM runtime data areas | Java Memory Model |
|---|---|---|
| Câu hỏi chính | JVM quản lý những vùng dữ liệu runtime nào? | Các thread được phép quan sát thao tác bộ nhớ ra sao? |
| Trọng tâm | Heap, stack, method area, PC register, native method stack. | Visibility, ordering, atomicity, happens-before, data race. |
| Phạm vi | Cấu trúc và vòng đời dữ liệu khi thực thi. | Ngữ nghĩa đồng thời của chương trình Java. |
| Ví dụ | Object được quản lý trên heap; frame nằm trong JVM stack của thread. | Ghi volatile rồi đọc volatile tạo quan hệ synchronizes-with. |
| Công cụ liên quan | Heap dump, thread dump, GC log, class metadata tools. | Phân tích race condition, kiểm tra synchronization và thiết kế concurrency. |

## 2. Các vùng dữ liệu runtime của JVM

### 2.1 Heap: vùng quản lý object và array

Heap là vùng runtime được chia sẻ giữa các thread và dùng để cấp phát object cùng array. Trong chương trình Java thông thường, biểu thức `new` tạo một object hoặc array được quản lý trên heap, dù JIT có thể tối ưu và loại bỏ một số cấp phát khi điều đó an toàn.

```java
class Account {
    int balance;
}

Account account = new Account();
account.balance = 100;
```

Biến `account` trong method là local variable chứa reference; object `Account` được quản lý trên heap. Nếu nhiều thread cùng giữ reference đến object này, chúng có thể cùng truy cập field `balance`.

Heap là vùng được garbage collector quản lý. GC xác định object còn reachable từ các GC roots và thu hồi vùng nhớ của object không còn reachable theo chính sách collector. GC quản lý vòng đời bộ nhớ object; nó không tự tạo ra bảo đảm đồng bộ giữa các thao tác đọc/ghi field.

### 2.2 JVM stack: vùng riêng của từng thread

Mỗi thread có JVM stack riêng. Mỗi lần gọi một method Java tạo một frame logic chứa:

- Local variable array: tham số và biến cục bộ.
- Operand stack: vùng làm việc của bytecode.
- Tham chiếu đến runtime constant pool của lớp định nghĩa method.

```java
void process() {
    int retries = 3;
    Account local = new Account();
    local.balance = 50;
}
```

`retries` và `local` thuộc frame của `process()`. `local` là reference đến object trên heap. Nếu method kết thúc, frame bị loại khỏi stack; object chỉ được thu hồi khi không còn reference reachable khác.

Stack riêng giúp các lần gọi có local variable độc lập, nhưng không tự làm object được tham chiếu trở thành thread-confined. Hai thread có local reference khác nhau vẫn có thể cùng trỏ đến một object trên heap.

### 2.3 Program counter register

Mỗi thread có program counter register (PC register) riêng. Khi thread thực thi method Java, PC register biểu diễn vị trí bytecode hiện tại hoặc vị trí tiếp theo theo mô hình JVM. Khi thực thi native method, giá trị PC theo đặc tả JVM không được xác định theo cách giống bytecode Java.

PC register không phải bộ đếm lệnh vật lý của CPU mà là một phần của mô hình runtime JVM.

### 2.4 Method area và runtime constant pool

Method area là vùng logic được chia sẻ giữa các thread, lưu cấu trúc theo lớp như runtime constant pool, thông tin field/method và mã của phương thức. Mỗi class hoặc interface có runtime constant pool riêng được tạo từ constant pool trong class file khi lớp được định nghĩa.

Method area là khái niệm của đặc tả JVM. Đặc tả không bắt buộc mọi JVM phải cấp phát nó thành một vùng liên tục hoặc dùng cùng một cơ chế thu hồi. Trong HotSpot, phần lớn class metadata được quản lý trong Metaspace (native memory); đối tượng `java.lang.Class` tương ứng, thường gọi là class mirror, nằm trên Java heap.

Không nên đồng nhất method area với một vùng vật lý tên “Metaspace” trong mọi JVM. Metaspace là chi tiết triển khai HotSpot.

### 2.5 Native method stack và bộ nhớ native

JVM có thể dùng native method stack để hỗ trợ thực thi native method. Ngoài các vùng logic được đặc tả, một tiến trình Java thực tế còn dùng native memory cho các cấu trúc nội bộ, thư viện JNI, direct buffer, thread stack của platform thread và các vùng khác.

Trong HotSpot, Code Cache lưu mã máy do JIT biên dịch. Code Cache và Metaspace đều dùng native memory nhưng có mục đích khác nhau. Không nên kết luận “heap còn nhiều” nghĩa là tiến trình chắc chắn còn đủ bộ nhớ: native memory hoặc giới hạn hệ điều hành vẫn có thể cạn.

### 2.6 Vùng chia sẻ và vùng riêng theo thread

| Vùng | Phạm vi theo mô hình JVM | Nội dung chính |
|---|---|---|
| PC register | Riêng từng thread | Vị trí thực thi bytecode của thread. |
| JVM stack | Riêng từng thread | Frame và trạng thái lời gọi method Java. |
| Native method stack | Gắn với thread khi cần | Trạng thái thực thi native method. |
| Heap | Chia sẻ | Object và array. |
| Method area | Chia sẻ | Cấu trúc lớp, method, field và runtime constant pool. |

```mermaid
flowchart TB
    subgraph JVM[JVM process]
        subgraph T1[Thread A]
            PC1[PC register]
            S1[JVM stack / frames]
            N1[Native method stack]
        end
        subgraph T2[Thread B]
            PC2[PC register]
            S2[JVM stack / frames]
            N2[Native method stack]
        end
        H[(Heap: objects and arrays)]
        M[(Method area: class structures and runtime constant pools)]
    end
    S1 -. references .-> H
    S2 -. references .-> H
    S1 -. method metadata .-> M
    S2 -. method metadata .-> M
```

Sơ đồ biểu diễn phạm vi logic. Cách bố trí vật lý, tối ưu JIT và chi tiết quản lý native memory phụ thuộc JVM implementation.

## 3. JMM mô tả những gì?

### 3.1 Shared variables và thread-confined state

JMM tập trung vào các biến có thể được nhiều thread truy cập, chẳng hạn:

- Instance fields của object được chia sẻ.
- Static fields.
- Các phần tử array.

Local variable và parameter của method thuộc lần gọi trên thread cụ thể, nên bản thân slot local không được chia sẻ giữa các thread. Tuy nhiên, một local variable có thể chứa reference đến object dùng chung. Khi đó, field của object vẫn là shared state và chịu các quy tắc của JMM.

```java
Account shared = new Account();

// Thread A
Account localA = shared;
localA.balance = 100;

// Thread B
Account localB = shared;
int observed = localB.balance;
```

`localA` và `localB` là biến cục bộ riêng trong hai frame. Nhưng cả hai reference trỏ đến cùng object `Account`; thao tác trên `balance` là truy cập dữ liệu dùng chung.

### 3.2 Visibility

Visibility nói về việc thread đọc có được bảo đảm nhìn thấy giá trị do thread khác ghi hay không. Nếu không có quan hệ đồng bộ phù hợp, thread đọc có thể tiếp tục quan sát giá trị cũ theo những cách được JMM cho phép.

Một field nằm trên heap không tự động có nghĩa mọi thread luôn nhìn thấy lần ghi mới nhất ngay lập tức. Cần có quan hệ happens-before hoặc một cơ chế đồng bộ khác bảo đảm visibility.

### 3.3 Ordering và reordering

Compiler và CPU có thể thay đổi thứ tự thực hiện một số thao tác để tối ưu hiệu năng, miễn không làm thay đổi hành vi được phép quan sát theo JMM. Trong một thread, quy tắc as-if-serial bảo đảm chương trình có hành vi tương đương với thứ tự chương trình theo quan sát của thread đó.

Khi nhiều thread cùng truy cập shared state, nếu không có quan hệ happens-before, thread khác có thể quan sát kết quả mà người viết code không mong đợi. Các cơ chế như volatile và monitor tạo ràng buộc thứ tự cần thiết.

### 3.4 Atomicity

Atomicity là bảo đảm thao tác được quan sát như một đơn vị, không bị nhìn thấy ở trạng thái thực hiện dở dang. JMM bảo đảm đọc/ghi reference và hầu hết kiểu nguyên thủy là atomic; ngoại lệ cần lưu ý là `long` và `double` không volatile có thể được phép xử lý như hai lần đọc/ghi 32-bit theo đặc tả. Biến `volatile long` và `volatile double` có đọc/ghi atomic.

Một thao tác gồm nhiều bước không tự động atomic chỉ vì biến là volatile. Ví dụ `count++` là chuỗi đọc, cộng và ghi; hai thread vẫn có thể ghi đè kết quả của nhau.

## 4. Happens-before: quan hệ cốt lõi của JMM

### 4.1 Ý nghĩa

Happens-before là quan hệ thứ tự giữa các hành động. Nếu hành động A happens-before hành động B, thì kết quả của A được bảo đảm có thể được B quan sát theo quy tắc JMM; compiler/runtime không được tối ưu theo cách phá vỡ bảo đảm đó.

Happens-before không nhất thiết có nghĩa A xảy ra sớm hơn theo đồng hồ thực tế trong mọi cách diễn giải vật lý. Đây là quan hệ ngữ nghĩa được tạo từ thứ tự chương trình, synchronization và tính bắc cầu.

### 4.2 Các quy tắc happens-before quan trọng

| Quy tắc | Bảo đảm |
|---|---|
| Program order | Trong cùng một thread, hành động trước theo thứ tự chương trình happens-before hành động sau. |
| Monitor unlock/lock | Một lần unlock monitor happens-before lần lock tiếp theo trên cùng monitor. |
| Volatile write/read | Ghi vào một volatile field happens-before lần đọc tiếp theo của cùng field volatile theo quy tắc synchronizes-with. |
| Thread start | Lời gọi `start()` trên một thread happens-before mọi hành động trong thread được bắt đầu. |
| Thread join | Mọi hành động trong một thread happens-before thread khác phát hiện thread đó đã kết thúc qua `join()` thành công. |
| Transitivity | Nếu A happens-before B và B happens-before C thì A happens-before C. |

Các quy tắc này cho phép tạo đường truyền visibility từ thread ghi sang thread đọc.

### 4.3 Synchronizes-with và happens-before

Synchronizes-with là một số quan hệ đồng bộ cụ thể được JMM định nghĩa. Ví dụ, unlock monitor synchronizes-with lần lock tiếp theo trên cùng monitor; ghi volatile synchronizes-with lần đọc volatile tương ứng sau đó. Các quan hệ này kết hợp với program order và tính bắc cầu để tạo happens-before.

```mermaid
flowchart LR
    A[Thread A: ghi dữ liệu] --> B[Unlock hoặc volatile write]
    B -->|synchronizes-with| C[Lock hoặc volatile read]
    C --> D[Thread B: đọc dữ liệu]
```

Khi dữ liệu được ghi trước thao tác release và thread khác thực hiện acquire tương ứng, thread đọc có thể dựa vào happens-before để quan sát dữ liệu đã công bố.

## 5. Data race và chương trình được đồng bộ đúng

### 5.1 Data race là gì?

Một data race xảy ra khi hai hành động từ các thread khác nhau truy cập cùng một biến, ít nhất một hành động là ghi, và hai hành động không được sắp thứ tự bởi happens-before. Data race làm chương trình không có các bảo đảm visibility/order mà lập trình viên thường mong đợi.

Ví dụ:

```java
class StopService {
    static boolean running = true;

    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(() -> {
            while (running) {
                // Làm việc.
            }
        });

        worker.start();
        Thread.sleep(100);
        running = false;
        worker.join();
    }
}
```

Thread main ghi `running = false`, còn worker đọc `running` trong vòng lặp. Vì không có synchronization giữa lần ghi và lần đọc, đây là data race. Worker không được bảo đảm sẽ quan sát giá trị mới; compiler/JIT cũng có thể tối ưu vòng lặp theo cách khiến code không kết thúc như mong muốn.

### 5.2 Sửa bằng volatile

```java
class StopService {
    static volatile boolean running = true;

    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(() -> {
            while (running) {
                // Làm việc.
            }
        });

        worker.start();
        Thread.sleep(100);
        running = false;
        worker.join();
    }
}
```

Ghi `running = false` là volatile write; lần đọc volatile tiếp theo của worker sẽ quan sát giá trị theo quy tắc JMM. Volatile phù hợp cho flag đơn giản khi không cần cập nhật nhiều biến như một giao dịch atomic.

### 5.3 Sửa bằng synchronized

Có thể bảo vệ cả lần đọc và ghi bằng cùng một monitor:

```java
class StopService {
    private static boolean running = true;
    private static final Object lock = new Object();

    static boolean isRunning() {
        synchronized (lock) {
            return running;
        }
    }

    static void stop() {
        synchronized (lock) {
            running = false;
        }
    }
}
```

Unlock `lock` sau lần ghi happens-before lần lock tiếp theo trên cùng monitor. Vì vậy, thread đọc qua `isRunning()` được bảo đảm nhìn thấy cập nhật đã công bố trước đó.

## 6. Volatile: visibility và ordering, không phải phép cộng atomic

### 6.1 Quy tắc volatile

Một write vào volatile field có quan hệ synchronizes-with với read tiếp theo của cùng field theo thứ tự synchronization order. Nhờ đó, volatile cung cấp visibility và ordering giữa các hành động trước write và các hành động sau read tương ứng.

```java
class Message {
    int value;
    volatile boolean ready;

    void publish() {
        value = 42;
        ready = true;
    }

    int consume() {
        if (ready) {
            return value;
        }
        return -1;
    }
}
```

Nếu một thread gọi `publish()` và thread khác đọc `ready == true` trong `consume()`, volatile write vào `ready` công bố lần ghi `value = 42`. Lần volatile read thấy `true` tạo quan hệ happens-before để thread đọc có thể thấy `value` là `42`.

### 6.2 Volatile không làm `count++` atomic

```java
class Counter {
    volatile int count;

    void increment() {
        count++;
    }
}
```

`count++` gồm đọc `count`, tính giá trị mới và ghi lại. Hai thread có thể cùng đọc `5`, cùng tính `6` và cùng ghi `6`; một lần tăng bị mất. Volatile bảo đảm visibility/order cho các lần đọc/ghi field, nhưng không biến chuỗi thao tác read-modify-write thành một hành động atomic.

Nếu cần bộ đếm đồng thời, có thể dùng:

```java
import java.util.concurrent.atomic.AtomicInteger;

class Counter {
    private final AtomicInteger count = new AtomicInteger();

    void increment() {
        count.incrementAndGet();
    }
}
```

Hoặc dùng `synchronized`/lock nếu thao tác cần bảo vệ nhiều field như một invariant chung. Với throughput cao và chỉ cần tổng số gần như độc lập theo cập nhật, `LongAdder` có thể phù hợp hơn tùy workload.

### 6.3 Double-checked locking cần volatile

Một ví dụ kết hợp volatile và ordering là double-checked locking:

```java
final class ServiceHolder {
    private static volatile Service instance;

    static Service getInstance() {
        Service current = instance;
        if (current == null) {
            synchronized (ServiceHolder.class) {
                current = instance;
                if (current == null) {
                    current = new Service();
                    instance = current;
                }
            }
        }
        return current;
    }
}
```

`volatile` bảo đảm publication của reference và thứ tự cần thiết để thread đọc không quan sát reference như thể nó được công bố trước khi constructor hoàn tất. Nếu bỏ `volatile`, double-checked locking cổ điển không bảo đảm an toàn theo JMM.

## 7. Synchronized: mutual exclusion và visibility

### 7.1 Monitor bảo vệ vùng critical section

`synchronized` trên instance method dùng monitor của `this`; static synchronized method dùng monitor của đối tượng `Class`; synchronized block dùng object được chỉ định. Chỉ một thread tại một thời điểm có thể sở hữu cùng monitor, nhưng monitor là reentrant với thread đang sở hữu.

```java
class BankAccount {
    private int balance;

    public synchronized void deposit(int amount) {
        balance += amount;
    }

    public synchronized int balance() {
        return balance;
    }
}
```

Các lần gọi method trên cùng instance dùng cùng monitor. Unlock sau `deposit` happens-before lần lock tiếp theo trên monitor đó, vì thế lần đọc `balance()` được đồng bộ với cập nhật trước đó.

### 7.2 Cùng dữ liệu nhưng khác monitor không tạo quan hệ đồng bộ

Nếu thread ghi dưới `synchronized(lockA)` còn thread đọc dưới `synchronized(lockB)`, hai thao tác không tự tạo quan hệ unlock/lock trên cùng monitor. Muốn đồng bộ, hai phía phải tuân theo cùng một giao thức khóa hoặc dùng cơ chế đồng bộ khác phù hợp.

```java
// Không bảo vệ sharedValue với nhau nếu lockA và lockB là hai object khác nhau.
synchronized (lockA) {
    sharedValue = 10;
}

synchronized (lockB) {
    int value = sharedValue;
}
```

### 7.3 Synchronized vừa bảo vệ atomicity tổ hợp vừa visibility

Nếu toàn bộ thao tác đọc/ghi một invariant được thực hiện dưới cùng monitor, synchronized vừa bảo đảm loại trừ tương hỗ cho critical section, vừa tạo happens-before cho các thread dùng đúng monitor. Đây là lựa chọn phù hợp khi một thao tác gồm nhiều field phải nhất quán với nhau.

## 8. Các quy tắc happens-before khác

### 8.1 Thread start

Mọi hành động trong một thread xảy ra trước lời gọi `start()` trên thread mới happens-before mọi hành động trong thread được start.

```java
class StartExample {
    int config;

    void run() {
        config = 7;
        Thread worker = new Thread(() -> System.out.println(config));
        worker.start();
    }
}
```

Lần ghi `config = 7` xảy ra trước `worker.start()` theo program order; `start()` tạo quan hệ happens-before đến các hành động trong worker. Worker được bảo đảm nhìn thấy giá trị đã thiết lập trước khi start.

### 8.2 Thread join

Mọi hành động trong một thread happens-before thread khác phát hiện thread đó đã kết thúc qua `join()` thành công.

```java
int[] result = new int[1];

Thread worker = new Thread(() -> result[0] = 99);
worker.start();
worker.join();

System.out.println(result[0]); // Được bảo đảm thấy 99 sau join thành công.
```

`join()` không chỉ chờ về mặt thời gian; nó còn tạo quan hệ visibility theo JMM. Nếu bỏ `join()` hoặc một cơ chế đồng bộ tương đương, thread main không có cùng bảo đảm.

### 8.3 Transitivity

Happens-before có tính bắc cầu. Nếu thread A ghi dữ liệu rồi volatile-write flag, thread B volatile-read flag rồi ghi kết quả, và thread C join thread B, ta có thể nối các quan hệ để xác định dữ liệu nào được bảo đảm nhìn thấy ở C.

Khi phân tích concurrency, hãy vẽ chuỗi quan hệ thay vì chỉ nhìn thứ tự thời gian hoặc giả định “thread A chạy trước thread B”.

## 9. Final field semantics và safe publication

### 9.1 Field final có bảo đảm đặc biệt sau constructor

JMM có quy tắc đặc biệt cho final fields. Khi constructor kết thúc bình thường, một freeze action xảy ra cho final fields của object. Nếu object được tạo đúng cách và `this` không thoát ra ngoài trước khi constructor hoàn tất, thread khác khi nhận được reference đến object có thể dựa vào bảo đảm final-field semantics để quan sát giá trị final đã được gán trong constructor, ngay cả khi reference không được công bố qua volatile hoặc synchronized.

```java
final class Endpoint {
    private final String host;
    private final int port;

    Endpoint(String host, int port) {
        this.host = host;
        this.port = port;
    }
}
```

Final-field semantics giúp object immutable dễ dùng an toàn hơn, nhưng không thay thế safe publication cho mọi dữ liệu mutable.

### 9.2 Không để `this` thoát khỏi constructor

```java
final class UnsafeEndpoint {
    static volatile UnsafeEndpoint published;
    final int port;

    UnsafeEndpoint() {
        published = this; // this thoát ra trước khi gán final field
        port = 8080;
    }
}
```

Việc công bố `this` trước khi constructor hoàn tất phá vỡ điều kiện sử dụng an toàn của final-field semantics. Không nên đăng ký listener, khởi chạy thread hoặc lưu `this` vào static registry trước khi các field được thiết lập xong.

### 9.3 Final không làm object mutable trở thành thread-safe

Một final reference chỉ bảo đảm không thể gán lại reference đó sau khi constructor hoàn tất. Nếu reference trỏ đến `ArrayList` hoặc object mutable khác, các thao tác thay đổi nội dung vẫn cần synchronization hoặc cấu trúc concurrent phù hợp.

## 10. JMM không phải sơ đồ CPU cache

Một cách giải thích đơn giản thường mô tả mỗi thread có “working memory” và dữ liệu được sao chép qua lại với “main memory”. Đây có thể là hình dung ban đầu, nhưng không nên coi đó là sơ đồ phần cứng bắt buộc. JMM là mô hình ngữ nghĩa: nó xác định kết quả nào được phép quan sát, không yêu cầu JVM phải copy field vào cache theo một quy trình vật lý cụ thể.

Trên phần cứng hiện đại, CPU cache, store buffer, memory fence, compiler optimization và register allocation có thể ảnh hưởng đến cách thao tác được thực hiện. JVM dùng các cơ chế phù hợp với kiến trúc đích để thực hiện bảo đảm JMM. Code Java nên dựa vào hợp đồng `volatile`, monitor, atomic API và các quy tắc happens-before thay vì tự suy luận từ cache line hoặc thứ tự lệnh CPU.

## 11. JMM và GC là hai cơ chế khác nhau

GC quyết định object nào còn reachable và có thể thu hồi vùng nhớ nào. JMM quyết định các thread quan sát thao tác trên biến dùng chung như thế nào. Một cơ chế không thay thế cơ chế còn lại.

- `volatile` không giữ object sống mãi và không ngăn GC thu hồi object khi không còn reference reachable.
- `synchronized` không tự giải phóng object; nó điều phối truy cập vào dữ liệu dùng chung.
- Object còn reachable vẫn có thể chứa data race nếu nhiều thread đọc/ghi field không đồng bộ.
- Một object đã không còn reachable không thể được truy cập hợp lệ bằng reference sống; việc GC thu hồi không phải công cụ đồng bộ ứng dụng.

Ví dụ, static cache có thể giữ object sống rất lâu và đồng thời có data race nếu nhiều thread cập nhật nó mà không dùng concurrent collection hoặc synchronization phù hợp.

## 12. Các tình huống thường gặp

| Hiện tượng | Khái niệm chính | Hướng phân tích |
|---|---|---|
| Thread không thấy flag dừng | Visibility / happens-before | Kiểm tra field có volatile hoặc hai phía có dùng cùng monitor không. |
| Bộ đếm bị thiếu lượt tăng | Atomicity | Xác định `count++` có được bảo vệ bằng lock hoặc atomic class không. |
| Object được công bố nhưng field đọc ra giá trị mặc định | Safe publication / ordering | Kiểm tra volatile reference, monitor, thread start hoặc final-field semantics. |
| Hai thread dùng cùng object | Heap sharing và JMM | Xác định reference có trỏ đến cùng object và thao tác field có data race không. |
| `OutOfMemoryError: Java heap space` | Heap/GC | Dùng heap dump, GC log và reference chain để tìm object retention. |
| `OutOfMemoryError: Metaspace` | Class metadata/native memory | Kiểm tra class loader, class unloading và Metaspace của HotSpot. |
| `StackOverflowError` | JVM stack | Kiểm tra đệ quy hoặc call chain quá sâu trong thread gây lỗi. |
| Tiến trình hết native memory dù heap còn chỗ | Native memory | Kiểm tra thread stack, direct buffer, JNI, Metaspace và Code Cache. |

### Ví dụ: object nằm trên heap nhưng vẫn có data race

```java
class Metrics {
    int requests;

    void record() {
        requests++;
    }
}

Metrics metrics = new Metrics();
// Nhiều worker cùng gọi metrics.record().
```

Object `metrics` được chia sẻ trên heap. Mỗi worker có frame và local reference riêng, nhưng tất cả cùng truy cập field `requests`. `requests++` không atomic và không có happens-before giữa các lần cập nhật; kết quả có thể mất lượt tăng.

Có thể sửa bằng `AtomicInteger`, `LongAdder` hoặc bảo vệ method bằng cùng một monitor, tùy yêu cầu nhất quán và workload.

## 13. Công cụ quan sát: chọn đúng bằng chứng

### 13.1 Khi cần biết heap và object retention

Dùng heap dump, histogram và GC log để trả lời:

- Loại object nào chiếm nhiều heap?
- Object nào còn reachable từ GC roots?
- Reference chain nào giữ object sống?
- Heap sau GC có tiếp tục tăng theo thời gian không?

Các công cụ này trả lời câu hỏi về vòng đời object và bộ nhớ heap, không tự chứng minh một chương trình có data race hay không.

### 13.2 Khi cần biết stack và trạng thái thread

Dùng thread dump hoặc `jcmd <pid> Thread.print` để xem:

- Thread nào đang chạy, chờ hoặc bị block?
- Call stack của thread dừng ở method nào?
- Thread nào giữ monitor và thread nào chờ monitor?
- Có deadlock hoặc chuỗi chờ bất thường không?

Thread dump là snapshot; nhiều dump cách nhau một khoảng thời gian giúp biết thread có tiến triển hay không.

### 13.3 Khi cần tìm concurrency event theo thời gian

Java Flight Recorder có thể ghi CPU sample, monitor contention, thread park, allocation, GC và nhiều sự kiện runtime khác. JFR giúp liên hệ stack trace với thời điểm contention hoặc allocation tăng. Tuy nhiên, JFR không thay thế lập luận JMM: để kết luận một biến có data race, vẫn cần xem các thao tác đọc/ghi và quan hệ happens-before trong code.

### 13.4 Khi cần xem cấu trúc bytecode

`javap -c -v -p` giúp xem bytecode, field/method descriptor, access flags và constant pool. Nó hữu ích khi xác minh `volatile`, `synchronized`, static field hoặc lời gọi method được compiler biểu diễn thế nào. Nhưng việc nhìn thấy opcode hoặc modifier không tự chứng minh toàn bộ giao thức đồng bộ giữa các thread là đúng.

## 14. Quy trình phân tích một lỗi đồng thời

1. Xác định biến hoặc object được nhiều thread truy cập.
2. Phân loại thao tác: đọc, ghi hay read-modify-write; xác định biến là field, static field hay array element.
3. Xác định vùng runtime liên quan: object trên heap, reference trong frame, class metadata hoặc native resource.
4. Liệt kê cơ chế đồng bộ: volatile, monitor, lock, atomic API, thread start/join, concurrent collection hoặc message passing.
5. Vẽ quan hệ happens-before giữa thread ghi và thread đọc.
6. Nếu không có đường happens-before cho các truy cập xung đột, kiểm tra data race.
7. Chọn công cụ phù hợp: thread dump/JFR cho trạng thái và contention; heap dump/GC log cho retention; `javap` cho bytecode.
8. Sửa giao thức chia sẻ dữ liệu, rồi kiểm tra lại các đường đọc/ghi và vòng đời object.

Không nên bắt đầu bằng việc giả định “biến nằm trên heap nên mọi thread sẽ thấy như nhau” hoặc “thêm volatile là giải quyết được mọi vấn đề”. Hãy xác định chính xác cần visibility, ordering, atomicity hay quản lý vòng đời object.

## 15. Những điểm cần ghi nhớ

- JVM runtime data areas mô tả cấu trúc runtime như heap, JVM stack, PC register, method area và native method stack.
- JMM mô tả ngữ nghĩa truy cập bộ nhớ giữa các thread: visibility, ordering, atomicity và happens-before.
- Heap là vùng chia sẻ chứa object/array; stack là vùng riêng theo thread chứa frame. Reference trong frame có thể trỏ đến object dùng chung trên heap.
- Method area là khái niệm logic của đặc tả; Metaspace và Code Cache là chi tiết triển khai HotSpot.
- Một field nằm trên heap không tự bảo đảm visibility. Cần quan hệ happens-before qua volatile, monitor, start/join hoặc cơ chế đồng bộ phù hợp.
- Volatile cung cấp visibility và ordering nhưng không làm thao tác read-modify-write như `count++` trở thành atomic.
- Synchronized cung cấp mutual exclusion và visibility khi các thread dùng đúng cùng monitor.
- Data race xảy ra khi các truy cập xung đột không được sắp thứ tự bởi happens-before.
- Final-field semantics hỗ trợ object được tạo đúng cách, nhưng không thay thế safe publication cho mọi dữ liệu mutable.
- GC quản lý reachability và thu hồi bộ nhớ; JMM quản lý cách thread quan sát dữ liệu. Hai cơ chế có liên quan nhưng không thay thế nhau.
- Heap dump, GC log, thread dump, JFR và `javap` cung cấp các loại bằng chứng khác nhau; chọn công cụ theo câu hỏi đang điều tra.

Khi phân tích bộ nhớ Java, hãy hỏi hai câu độc lập: **dữ liệu và trạng thái runtime được JVM quản lý ở vùng nào?** và **các thread có quan hệ happens-before nào để đọc/ghi trạng thái đó an toàn?** Câu hỏi thứ nhất dẫn đến heap, stack và metadata; câu hỏi thứ hai dẫn đến JMM, synchronization và thiết kế concurrent. Phân biệt hai lớp khái niệm này giúp tránh nhiều lỗi visibility, race condition và chẩn đoán sai về bộ nhớ.
