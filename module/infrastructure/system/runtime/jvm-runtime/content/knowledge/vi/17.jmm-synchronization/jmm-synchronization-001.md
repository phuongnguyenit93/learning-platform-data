# Tính nguyên tử, khả năng nhìn thấy và thứ tự thao tác

Khi nhiều thread cùng truy cập dữ liệu, kết quả chương trình không chỉ phụ thuộc vào thứ tự các dòng code trong từng method. Compiler và CPU có thể thay đổi cách thực hiện lệnh để tối ưu, còn mỗi thread có thể quan sát bộ nhớ tại những thời điểm khác nhau. Java Memory Model (JMM) xác định những quan hệ nào phải được bảo đảm để chương trình đa luồng vẫn có hành vi đúng.

Ba thuộc tính cần phân biệt là **tính nguyên tử (atomicity)**, **khả năng nhìn thấy (visibility)** và **thứ tự thao tác (ordering)**. Một thao tác có thể nguyên tử nhưng không bảo đảm thread khác nhìn thấy ngay; một giá trị có thể được công bố an toàn nhưng phép cập nhật nhiều bước vẫn bị mất; và một chuỗi lệnh có thể đúng trong từng thread nhưng không có thứ tự liên thread như lập trình viên mong đợi.

JMM cung cấp các quy tắc như program order, synchronizes-with và happens-before. Các cơ chế Java như `volatile`, `synchronized`, `Thread.start()`, `Thread.join()`, atomic classes và `VarHandle` tạo ra những bảo đảm cụ thể. Khi dùng đúng, chúng giúp tránh data race và cho phép reasoning về chương trình theo một thứ tự nhất quán.

Bài học đi từ mô hình bộ nhớ tới ví dụ thực tế, chỉ ra giới hạn của từng cơ chế, rồi hướng dẫn chẩn đoán lỗi visibility, lost update và reorder bằng JFR, thread dump, stress testing và các công cụ JVM.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích JMM quy định hành vi quan sát được giữa các thread như thế nào.
2. Phân biệt atomicity, visibility và ordering bằng ví dụ.
3. Mô tả program order, synchronizes-with và happens-before.
4. Nhận diện data race và hiểu bảo đảm data-race-free sequential consistency.
5. Giải thích vì sao `count++` không nguyên tử, kể cả khi `count` là `volatile`.
6. Dùng `volatile` để công bố trạng thái và dữ liệu theo quan hệ release/acquire.
7. Dùng monitor lock để bảo đảm mutual exclusion, visibility và ordering.
8. Giải thích các bảo đảm từ `Thread.start()`, `join()`, interrupt và concurrency utilities.
9. Công bố object an toàn và hiểu vai trò đặc biệt của `final` field.
10. Chọn giữa `synchronized`, atomic classes, `LongAdder` và `VarHandle`.
11. Nhận biết các lỗi như stale read, lost update, reordering và publication không an toàn.
12. Xây dựng phép thử concurrency và điều tra lỗi bằng JFR, thread dump và jcstress.

## 1. Java Memory Model giải quyết vấn đề gì?

### 1.1. Mỗi thread có thể quan sát bộ nhớ theo cách khác nhau

Một chương trình Java có thể có nhiều thread cùng đọc và ghi một field:

~~~java
class SharedState {
    int value;
    boolean ready;
}
~~~

Thread A ghi:

~~~java
state.value = 42;
state.ready = true;
~~~

Thread B đọc:

~~~java
if (state.ready) {
    System.out.println(state.value);
}
~~~

Lập trình viên thường mong đợi rằng nếu thread B nhìn thấy `ready == true`, nó cũng phải nhìn thấy `value == 42`. Nhưng nếu hai field được truy cập không có quan hệ đồng bộ thích hợp, JMM không bảo đảm điều đó.

Vấn đề không chỉ là CPU có cache riêng. Compiler có thể giữ giá trị trong register, loại bỏ lần đọc lặp, hoán đổi các thao tác độc lập hoặc tối ưu code dựa trên giả định không có data race. CPU cũng có thể thực hiện hoặc công bố các thao tác bộ nhớ theo thứ tự khác với thứ tự source code.

### 1.2. JMM là hợp đồng về hành vi, không phải sơ đồ RAM

JMM quy định những kết quả mà một chương trình đa luồng được phép quan sát. Nó không yêu cầu mọi JVM phải dùng cùng cache coherence protocol, cùng memory barrier hoặc cùng cách lưu field.

Một JVM có thể chạy trên CPU x86-64, ARM64 hoặc kiến trúc khác. Compiler và runtime được phép tối ưu nếu vẫn tuân thủ các bảo đảm của JMM.

Vì vậy, không nên viết code dựa trên giả định như:

- CPU luôn thực hiện lệnh đúng theo thứ tự source code.
- Ghi field xong thì thread khác lập tức nhìn thấy.
- Một lần đọc field sẽ luôn tải lại từ RAM.
- `sleep()` làm thread khác nhìn thấy dữ liệu.
- Chương trình chạy đúng trên máy phát triển thì chắc chắn đúng trên mọi CPU.

Cách viết đúng là tạo quan hệ đồng bộ rõ ràng bằng các cơ chế được Java quy định.

### 1.3. Intra-thread semantics và inter-thread semantics

Trong một thread, Java giữ ngữ nghĩa của chương trình theo quy tắc của ngôn ngữ. Compiler có thể thay đổi thứ tự hoặc loại bỏ thao tác nếu hành vi quan sát được trong thread đó vẫn đúng.

Giữa nhiều thread, thứ tự source code của một thread không tự động tạo ra thứ tự quan sát được ở thread khác. JMM dùng các quan hệ đồng bộ để xác định điều gì phải xảy ra trước điều gì.

Đây là khác biệt quan trọng: một phép tối ưu có thể giữ nguyên kết quả khi chạy một thread nhưng tạo ra kết quả khác nếu chương trình có data race. Cơ chế đồng bộ giúp thiết lập các ràng buộc cần thiết giữa các thread.

## 2. Ba thuộc tính: atomicity, visibility và ordering

### 2.1. Atomicity — tính nguyên tử

Một thao tác nguyên tử được quan sát như một hành động không thể bị xen vào giữa theo cách làm lộ trạng thái một phần của chính thao tác đó.

Ví dụ, ghi một giá trị `int` là atomic theo JMM. Một thread đọc field `int` không thấy một nửa byte mới và một nửa byte cũ của cùng lần ghi.

Nhưng tính nguyên tử của một lần đọc hoặc ghi không có nghĩa một chuỗi thao tác đọc-sửa-ghi cũng nguyên tử.

~~~java
count++;
~~~

Câu lệnh trên tương đương về ý tưởng với:

~~~java
int oldValue = count;
int newValue = oldValue + 1;
count = newValue;
~~~

Hai thread có thể cùng đọc giá trị 10, cùng tính 11 rồi cùng ghi 11. Kết quả cuối là 11 dù có hai lần tăng. Đây là lost update.

### 2.2. Visibility — khả năng nhìn thấy

Visibility là bảo đảm một thread có thể quan sát các ghi dữ liệu được thực hiện bởi thread khác.

Nếu thread A ghi `value = 42` và thread B đọc `value`, nhưng giữa hai thao tác không có quan hệ happens-before phù hợp, JMM không bảo đảm B sẽ quan sát được giá trị mới trong thời điểm mong đợi.

Các cơ chế như `volatile`, monitor lock, thread start/join và concurrency utilities có thể tạo ra quan hệ đồng bộ để công bố dữ liệu.

### 2.3. Ordering — thứ tự thao tác

Ordering xác định các thao tác nào phải được quan sát theo thứ tự nào giữa các thread.

Ví dụ:

~~~java
data = 42;
ready = true;
~~~

Trong source code, ghi `data` đứng trước ghi `ready`. Nhưng nếu không có đồng bộ, thread khác không được bảo đảm quan sát hai lần ghi theo đúng thứ tự đó.

Một volatile write/read hoặc monitor unlock/lock có thể tạo quan hệ ordering để các thao tác trước điểm công bố được nhìn thấy sau điểm nhận.

### 2.4. Ba thuộc tính liên quan nhưng không thay thế nhau

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ cơ chế |
|---|---|---|
| Atomicity | Một thao tác có bị quan sát ở trạng thái dở dang hoặc bị mất cập nhật do xen kẽ không? | `AtomicInteger.incrementAndGet()`, `synchronized` |
| Visibility | Thread đọc có nhìn thấy dữ liệu đã công bố bởi thread ghi không? | `volatile`, unlock/lock, `Future.get()` |
| Ordering | Các thao tác có quan hệ trước-sau được bảo đảm không? | happens-before qua volatile hoặc monitor |

Một giải pháp có thể bảo đảm nhiều thuộc tính cùng lúc. Ví dụ, `synchronized` trên cùng monitor vừa bảo đảm mutual exclusion cho critical section, vừa tạo visibility và ordering giữa unlock với lock tiếp theo.

## 3. Program order, synchronizes-with và happens-before

### 3.1. Program order

Trong một thread, các hành động được sắp xếp theo program order. JMM bảo đảm hành vi của thread phù hợp với ngữ nghĩa đơn luồng, nhưng không yêu cầu mọi thao tác vật lý phải chạy đúng thứ tự source code.

Ví dụ:

~~~java
int a = 1;
int b = 2;
int c = a + b;
~~~

Compiler có thể sắp xếp hoặc tối ưu các thao tác nếu không làm thay đổi hành vi đơn luồng được quy định.

Program order chỉ mô tả thứ tự trong một thread. Nó không tự tạo visibility giữa hai thread.

### 3.2. Synchronizes-with

Một số hành động đồng bộ tạo quan hệ synchronizes-with. Những quan hệ quan trọng gồm:

| Hành động trước | Hành động sau | Quan hệ |
|---|---|---|
| Ghi một biến `volatile` | Đọc tiếp theo cùng biến `volatile` trong synchronization order | Write synchronizes-with read |
| Unlock monitor M | Lock tiếp theo trên cùng monitor M | Unlock synchronizes-with lock |
| Gọi `Thread.start()` | Các hành động trong thread mới | Start synchronizes-with các hành động của thread được khởi chạy |
| Các hành động của thread kết thúc | Thread khác phát hiện thread đó đã kết thúc, ví dụ `join()` trả về | Termination synchronizes-with detection |
| Gọi `interrupt()` | Thread đích phát hiện interrupt | Interrupt synchronizes-with detection |

Các quan hệ này được định nghĩa trong Java Memory Model. Cần chú ý rằng monitor phải là cùng một object lock và volatile read phải đọc cùng biến volatile liên quan.

### 3.3. Happens-before

Happens-before (HB) là quan hệ thứ tự bộ nhớ được tạo từ program order và synchronizes-with, sau đó mở rộng theo tính bắc cầu.

Ba quy tắc cốt lõi:

1. Nếu hành động A đứng trước B trong program order của cùng thread, A happens-before B.
2. Nếu A synchronizes-with B, A happens-before B.
3. Nếu A happens-before B và B happens-before C, A happens-before C.

~~~mermaid
flowchart LR
    A["Ghi dữ liệu: data = 42"] -->|"Program order"| B["Volatile write: ready = true"]
    B -->|"Synchronizes-with"| C["Volatile read: ready"]
    C -->|"Program order"| D["Đọc dữ liệu: data"]
~~~

Trong sơ đồ, ghi `data` happens-before đọc `data` thông qua chuỗi quan hệ. Thread đọc thấy thông báo `ready` được công bố bằng volatile sẽ nhìn thấy các ghi xảy ra trước volatile write, nếu không có ghi khác xen vào theo quan hệ hợp lệ.

### 3.4. Happens-before không phải thời gian đồng hồ

Happens-before không nói rằng một thread đã chạy trước theo thời gian thực thì mọi ghi của nó tự động được thread khác nhìn thấy.

Một hành động có timestamp nhỏ hơn không tự tạo quan hệ HB. Cần có program order kết hợp với một cạnh đồng bộ được JMM công nhận.

Tương tự, việc thread A gọi `sleep(100)` trước thread B không tạo quan hệ happens-before. `sleep()` và `yield()` không phải cơ chế công bố dữ liệu.

### 3.5. Các quy tắc đồng bộ bổ sung cần nhớ

Ngoài volatile và monitor, JMM còn định nghĩa những quan hệ hữu ích:

- Giá trị mặc định của field (`0`, `false`, `null`) được thiết lập trước các hành động khác của chương trình.
- Các hành động trước khi gọi `Thread.start()` happens-before các hành động trong thread mới.
- Các hành động của thread happens-before thread khác phát hiện thread đó kết thúc, ví dụ khi `join()` trả về.
- Hành động gọi `interrupt()` happens-before thread đích phát hiện trạng thái interrupt.
- Các API concurrency có memory consistency effects được ghi rõ trong hợp đồng của chúng.

Đây là nền tảng để công bố cấu hình cho worker thread, thu kết quả từ task hoặc phối hợp nhiều thread mà không phải tự xây dựng một cơ chế memory ordering sai.

## 4. Data race và bảo đảm sequential consistency

### 4.1. Data race là gì?

Một data race xảy ra khi hai hành động truy cập cùng một biến từ các thread khác nhau, ít nhất một hành động là ghi, và hai hành động không được sắp xếp với nhau bằng happens-before.

Ví dụ:

~~~java
class Counter {
    int value;

    void increment() {
        value++;
    }

    int get() {
        return value;
    }
}
~~~

Nếu nhiều thread gọi `increment()` và `get()` mà không có đồng bộ, các truy cập có thể tạo data race. Kết quả có thể gồm lost update hoặc đọc giá trị cũ.

Data race không chỉ là hai thread cùng ghi. Một thread ghi và thread khác đọc không đồng bộ cũng có thể là data race.

### 4.2. Chương trình có data race vẫn có quy tắc JMM

Java không xem data race là lý do để mọi hành vi trở nên hoàn toàn tùy ý như một số cách diễn giải về undefined behavior trong ngôn ngữ khác. JMM vẫn giới hạn các kết quả hợp lệ, nhưng các kết quả đó có thể rất khó trực giác và phụ thuộc tối ưu của JVM.

Không nên dựa vào một kết quả tình cờ quan sát được trên một máy. Một race có thể biến mất trong debug mode rồi xuất hiện dưới tải production hoặc trên CPU khác.

### 4.3. Data-race-free guarantee

Một chương trình được đồng bộ đúng cách có thể được reasoning như một chuỗi thực thi tuần tự phù hợp với program order của từng thread. Đây thường được gọi là bảo đảm data-race-free sequential consistency (DRF-SC).

Nói cách khác, nếu tất cả các truy cập xung đột đều được sắp xếp bằng happens-before, chương trình có thể được hiểu như một interleaving tuần tự hợp lệ, thay vì phải suy luận các kết quả kỳ lạ do data race.

Đây là lý do thiết kế đồng bộ rõ ràng thường quan trọng hơn việc cố đoán CPU hoặc compiler sẽ reorder như thế nào.

## 5. Atomicity của phép đọc, ghi và cập nhật

### 5.1. Read/write của primitive và reference

JMM bảo đảm các lần đọc và ghi biến reference, cùng hầu hết primitive field, là atomic. Riêng `long` và `double` không volatile có ngoại lệ trong đặc tả: một lần đọc/ghi có thể được xem như hai thao tác 32-bit riêng. `volatile long` và `volatile double` được bảo đảm atomic.

Các HotSpot hiện đại trên nền tảng 64-bit thường thực hiện truy cập aligned `long`/`double` bằng thao tác 64-bit, nhưng không nên lấy quan sát triển khai làm bảo đảm portable của JMM.

### 5.2. Read-modify-write không tự động atomic

Các biểu thức sau thường gồm nhiều bước:

~~~java
count++;
count += delta;
balance = balance - amount;
if (state == READY) {
    state = RUNNING;
}
~~~

Ngay cả khi `count`, `balance` hoặc `state` là volatile, chuỗi đọc-sửa-ghi vẫn có thể bị thread khác xen vào.

Ví dụ hai thread cùng tăng:

~~~java
volatile int count = 0;

// Thread A                 // Thread B
int a = count;              int b = count;
count = a + 1;              count = b + 1;
~~~

Cả hai lần đọc và ghi riêng lẻ đều atomic, nhưng kết quả cuối có thể là 1 thay vì 2.

### 5.3. Khi cần cập nhật nguyên tử

Nếu thao tác chỉ bảo vệ một biến số, có thể dùng atomic class:

~~~java
AtomicInteger count = new AtomicInteger();

count.incrementAndGet();
~~~

Nếu thao tác cập nhật nhiều field phải giữ một invariant, thường cần lock hoặc thiết kế state immutable rồi thay thế nguyên tử một reference tới state mới.

Ví dụ, hai field `available` và `reserved` phải luôn có tổng bằng `capacity`. Dùng hai AtomicInteger riêng lẻ không bảo đảm cập nhật cả cặp như một transaction nguyên tử.

## 6. Visibility và ordering với volatile

### 6.1. Volatile cung cấp gì?

Một lần ghi volatile có quan hệ synchronizes-with với các lần đọc tiếp theo của cùng biến trong synchronization order. Điều này tạo visibility và ordering giữa thread ghi và thread đọc.

Có thể hiểu theo mô hình release/acquire:

- **Volatile write** có hiệu ứng release: các thao tác trước nó trong thread không được phép bị công bố sau điểm release theo cách vi phạm JMM.
- **Volatile read** có hiệu ứng acquire: các thao tác sau nó không được phép được quan sát như thể xảy ra trước điểm acquire.
- Cặp write/read phù hợp tạo quan hệ happens-before.

### 6.2. Ví dụ công bố dữ liệu bằng volatile flag

~~~java
class MessageBox {
    private int payload;
    private volatile boolean ready;

    void publish() {
        payload = 42;
        ready = true;
    }

    int consume() {
        if (ready) {
            return payload;
        }
        return -1;
    }
}
~~~

Khi thread đọc thấy `ready == true` từ volatile write tương ứng, nó cũng nhìn thấy `payload = 42` được thực hiện trước volatile write đó.

Thứ tự:

1. Thread ghi cập nhật `payload`.
2. Thread ghi volatile `ready = true`.
3. Thread đọc volatile `ready`.
4. Nếu đọc thấy `true`, thread đọc `payload`.

Quan hệ HB đi từ bước 1 qua bước 2 và 3 tới bước 4.

### 6.3. Volatile không tạo mutual exclusion

Nhiều thread có thể cùng đọc và ghi volatile field. Volatile không giữ một vùng critical section và không ngăn hai thread cùng thực hiện phép tính dựa trên một giá trị cũ.

~~~java
volatile int requests = 0;

void record() {
    requests++; // vẫn có thể mất cập nhật
}
~~~

Nếu cần tăng counter chính xác, dùng `AtomicInteger`, `LongAdder` theo yêu cầu hoặc `synchronized`.

### 6.4. Volatile phù hợp cho trạng thái đơn giản

Ví dụ một cờ dừng:

~~~java
class Worker implements Runnable {
    private volatile boolean stopped;

    void stop() {
        stopped = true;
    }

    @Override
    public void run() {
        while (!stopped) {
            doWork();
        }
    }
}
~~~

Thread chạy vòng lặp sẽ đọc lại volatile `stopped` theo ngữ nghĩa volatile. Khi thread khác ghi `true`, worker có thể quan sát thay đổi theo quan hệ đồng bộ.

Nếu dùng field thường, compiler có thể tối ưu vòng lặp theo giả định không có ghi liên thread được đồng bộ, khiến worker không quan sát thay đổi như mong đợi.

### 6.5. Volatile reference công bố object

~~~java
class Configuration {
    final String endpoint;
    final int timeoutMillis;

    Configuration(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

class ConfigHolder {
    private volatile Configuration current;

    void reload() {
        Configuration next =
                new Configuration("https://service.example", 2_000);
        current = next;
    }

    Configuration get() {
        return current;
    }
}
~~~

Thread xây dựng object trước khi ghi reference volatile. Thread đọc reference volatile sau đó có thể nhìn thấy các giá trị đã được khởi tạo trước khi công bố.

Sau khi công bố, nếu object tiếp tục bị sửa đổi, các mutation đó vẫn cần một cơ chế đồng bộ phù hợp. Volatile reference không biến toàn bộ object graph thành immutable hoặc tự đồng bộ các field mutable bên trong.

### 6.6. Khi nào volatile không đủ?

Không dùng volatile đơn lẻ nếu cần:

- Cập nhật một biến theo kiểu read-modify-write mà không mất update.
- Giữ invariant giữa nhiều field.
- Thực hiện nhiều thao tác như một critical section.
- Bảo vệ collection mutable khỏi cập nhật đồng thời.
- Đảm bảo một chuỗi kiểm tra rồi hành động là nguyên tử.

Trong các trường hợp đó, cân nhắc lock, atomic operation phù hợp hoặc immutable state.

## 7. Mutual exclusion, visibility và ordering với synchronized

### 7.1. Monitor lock

Mỗi object Java có thể được dùng làm monitor:

~~~java
synchronized (lock) {
    // critical section
}
~~~

Tại một thời điểm, chỉ một thread có thể sở hữu cùng monitor. Khi thread thoát khỏi synchronized block, nó release monitor. Một thread sau đó acquire cùng monitor sẽ nhìn thấy các ghi được thực hiện trước lần unlock tương ứng.

### 7.2. Unlock và lock tạo happens-before

Quy tắc JMM:

**Một thao tác unlock trên monitor M synchronizes-with mọi thao tác lock tiếp theo trên cùng monitor M trong synchronization order.**

Điều đó có nghĩa:

- Các ghi trong critical section trước unlock được công bố.
- Thread acquire cùng lock có thể nhìn thấy các ghi đó.
- Các critical section dùng cùng monitor được sắp xếp với nhau.
- Hai thread dùng hai lock object khác nhau không tự tạo quan hệ đồng bộ này.

### 7.3. Ví dụ bảo vệ counter

~~~java
class SafeCounter {
    private int value;

    public synchronized void increment() {
        value++;
    }

    public synchronized int get() {
        return value;
    }
}
~~~

Cả `increment()` và `get()` đồng bộ trên cùng `this`. Phép tăng nằm trong critical section nên không bị hai thread cùng thực hiện read-modify-write đồng thời. Lock release/acquire cũng công bố giá trị mới cho thread đọc sau đó.

Một phương án khác dùng private lock:

~~~java
class SafeCounter {
    private final Object lock = new Object();
    private int value;

    public void increment() {
        synchronized (lock) {
            value++;
        }
    }

    public int get() {
        synchronized (lock) {
            return value;
        }
    }
}
~~~

Private lock giúp tránh code bên ngoài vô tình đồng bộ trên cùng object và làm thay đổi hành vi khóa của lớp.

### 7.4. Tất cả truy cập liên quan phải theo cùng protocol

Nếu một method ghi field trong synchronized nhưng method khác đọc field ngoài lock, reader không tự động nhận được bảo đảm visibility chỉ vì writer có synchronized.

~~~java
class State {
    private int value;

    synchronized void update(int next) {
        value = next;
    }

    int read() {
        return value; // không acquire cùng lock
    }
}
~~~

`read()` không tạo cạnh unlock/lock tương ứng. Nếu muốn dùng lock để bảo vệ field, mọi đường đọc/ghi liên quan phải tuân thủ cùng protocol. Có thể dùng synchronized cho read hoặc chọn volatile nếu semantics của field phù hợp.

### 7.5. synchronized method và synchronized block

Method instance:

~~~java
synchronized void update() {
    // lock trên this
}
~~~

Method static:

~~~java
static synchronized void updateGlobal() {
    // lock trên Class object của lớp
}
~~~

Block:

~~~java
synchronized (privateLock) {
    // lock trên privateLock
}
~~~

`synchronized` instance method dùng monitor của instance; static synchronized method dùng monitor của `Class` object. Chúng không tự đồng bộ với nhau trừ khi code chủ động dùng cùng monitor.

## 8. Các cơ chế tạo happens-before khác

### 8.1. Thread.start()

Các thao tác xảy ra trước lời gọi `start()` happens-before mọi hành động trong thread mới.

~~~java
int[] input = {1, 2, 3};

Thread worker = new Thread(() -> {
    System.out.println(input[0]);
});

worker.start();
~~~

Các giá trị được ghi vào `input` trước `start()` được công bố cho thread mới. Tuy nhiên, nếu thread khởi tạo tiếp tục sửa `input` đồng thời sau `start()`, các sửa đổi đó cần cơ chế đồng bộ riêng.

### 8.2. Thread.join()

Khi thread A kết thúc, các hành động của A happens-before thread B phát hiện A đã kết thúc, ví dụ `join()` trả về thành công.

~~~java
int[] result = new int[1];

Thread worker = new Thread(() -> {
    result[0] = 42;
});

worker.start();
worker.join();

System.out.println(result[0]); // nhìn thấy 42
~~~

`join()` vừa chờ thread kết thúc, vừa tạo quan hệ visibility theo JMM. Nếu chỉ kiểm tra một biến cờ thường mà không có cơ chế đồng bộ, không thể thay thế join bằng một vòng lặp polling tùy ý.

### 8.3. Interrupt

Lời gọi `interrupt()` synchronizes-with hành động mà thread đích dùng để phát hiện trạng thái interrupt.

~~~java
Thread worker = new Thread(() -> {
    try {
        blockingOperation();
    } catch (InterruptedException e) {
        cleanup();
    }
});

worker.start();
worker.interrupt();
~~~

Interrupt là cơ chế báo hiệu/hủy hợp tác. Nó không tự động dừng thread ngay lập tức và không thay thế việc thiết kế trạng thái chia sẻ an toàn.

### 8.4. ExecutorService và Future

Các concurrency API chuẩn có quy định memory consistency effects. Ví dụ, các thao tác trước khi submit task vào `ExecutorService` happens-before các hành động trong task đó; các hành động trong task happens-before thao tác lấy kết quả qua `Future.get()`.

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();

int[] input = {7};
Future<Integer> future = executor.submit(() -> input[0] * 2);

int result = future.get();
executor.shutdown();
~~~

Kết quả được lấy qua `Future.get()` theo hợp đồng memory consistency của API. Nếu dữ liệu được sửa đồng thời sau khi submit, vẫn cần đồng bộ phù hợp cho các lần cập nhật đó.

### 8.5. BlockingQueue và các primitive đồng bộ

Các API như `BlockingQueue`, `CountDownLatch`, `Semaphore`, `CyclicBarrier`, `Phaser` và concurrent collections cung cấp các bảo đảm đồng bộ được ghi trong API contract.

Ví dụ với latch:

~~~java
CountDownLatch ready = new CountDownLatch(1);
int[] config = new int[1];

Thread producer = new Thread(() -> {
    config[0] = 99;
    ready.countDown();
});

producer.start();
ready.await();

System.out.println(config[0]);
~~~

Các thao tác trước `countDown()` được công bố cho thread sau khi `await()` trả về theo memory consistency guarantee của `CountDownLatch`.

Ưu tiên dùng primitive đồng bộ chuẩn khi chúng phù hợp với bài toán. Chúng giúp protocol dễ đọc và giảm nguy cơ tự xây dựng một cơ chế memory ordering sai.

## 9. Safe publication và final field

### 9.1. Publication là gì?

Publication là hành động làm cho một object/reference có thể được thread khác truy cập. Object có thể được publish qua:

- Gán vào volatile field.
- Gán vào field dưới một monitor rồi reader acquire cùng monitor.
- Gán vào static field trong class initialization.
- Truyền qua thread trước `start()`.
- Đưa vào concurrent collection hoặc blocking queue.
- Trả về qua một API có memory consistency guarantee.

Nếu reference được publish mà không có cơ chế phù hợp, thread đọc có thể quan sát object ở trạng thái không được bảo đảm.

### 9.2. Publish an toàn bằng volatile

~~~java
class Holder {
    private volatile Config config;

    void initialize() {
        Config next = new Config();
        next.setEndpoint("https://api.example");
        config = next;
    }

    Config current() {
        return config;
    }
}
~~~

Các thao tác khởi tạo trước volatile write được công bố cho thread đọc sau volatile read. Nếu `Config` tiếp tục bị mutate sau khi publish, cần lock/volatile/atomic protocol phù hợp cho những mutation đó.

### 9.3. Publish an toàn bằng synchronized

~~~java
class Holder {
    private Config config;

    synchronized void initialize() {
        config = new Config();
    }

    synchronized Config current() {
        return config;
    }
}
~~~

Writer unlock monitor khi method kết thúc. Reader acquire cùng monitor trước khi đọc. Quan hệ happens-before đảm bảo reader thấy trạng thái được publish trước đó.

### 9.4. Final field semantics

JMM cung cấp bảo đảm đặc biệt cho `final` field khi object được khởi tạo đúng cách. Khi constructor hoàn tất mà `this` không bị rò rỉ trong quá trình xây dựng, các thread nhìn thấy object có thể nhận được giá trị final đã được thiết lập trong constructor theo quy tắc final-field semantics.

~~~java
final class Endpoint {
    private final String host;
    private final int port;

    Endpoint(String host, int port) {
        this.host = host;
        this.port = port;
    }

    String host() {
        return host;
    }

    int port() {
        return port;
    }
}
~~~

Final field giúp object immutable dễ reasoning hơn. Nhưng `final` không phải thay thế tổng quát cho safe publication của toàn bộ trạng thái mutable.

### 9.5. Không để this thoát khỏi constructor

Ví dụ không an toàn:

~~~java
class BrokenConfig {
    static volatile BrokenConfig shared;
    final int limit;

    BrokenConfig() {
        shared = this; // publish trước khi khởi tạo xong
        limit = 100;
    }
}
~~~

Thread khác có thể đọc `shared` trước khi constructor hoàn tất. Việc publish `this` sớm phá vỡ giả định khởi tạo an toàn dành cho final field.

Nên khởi tạo đầy đủ object trước, sau đó mới publish bằng cơ chế đồng bộ phù hợp.

### 9.6. Static initialization và initialization-on-demand holder

Class initialization được JVM đồng bộ. Điều này làm cho holder idiom trở thành cách lazy initialization đơn giản và an toàn:

~~~java
final class ServiceRegistry {
    private ServiceRegistry() {}

    private static class Holder {
        static final ServiceRegistry INSTANCE =
                new ServiceRegistry();
    }

    static ServiceRegistry instance() {
        return Holder.INSTANCE;
    }
}
~~~

Class `Holder` được initialize khi được dùng lần đầu. Cơ chế class initialization bảo đảm các thread quan sát kết quả khởi tạo sau khi initialization hoàn tất.

Đây là lựa chọn phù hợp cho singleton lazy nếu không cần lifecycle phức tạp hoặc dependency injection.

## 10. Atomic classes và compare-and-set

### 10.1. AtomicInteger và AtomicLong

Các atomic classes cung cấp thao tác nguyên tử trên một biến:

~~~java
AtomicInteger count = new AtomicInteger();

int current = count.incrementAndGet();
boolean changed = count.compareAndSet(0, 1);
~~~

`incrementAndGet()` thực hiện cập nhật tăng như một thao tác nguyên tử. `compareAndSet(expected, update)` chỉ cập nhật khi giá trị hiện tại khớp expected.

Atomic classes không chỉ bảo đảm atomicity; các method của chúng còn có memory effects được quy định để phối hợp với thread khác.

### 10.2. Compare-and-set (CAS)

CAS có thể hiểu theo mô hình:

1. Đọc giá trị hiện tại.
2. So sánh với expected.
3. Nếu bằng nhau, cập nhật thành update như một thao tác nguyên tử.
4. Nếu không bằng nhau, không cập nhật và trả về thất bại.

~~~mermaid
flowchart TD
    A["Đọc giá trị hiện tại"] --> B{"current == expected?"}
    B -->|Có| C["CAS ghi update nguyên tử"]
    B -->|Không| D["Trả về thất bại"]
    C --> E["Thành công"]
    D --> F["Đọc lại / thử lại nếu cần"]
~~~

CAS thường là nền tảng của các thuật toán lock-free và atomic update. Tuy nhiên, code dùng CAS vẫn cần xử lý retry, contention và memory ordering đúng cách.

### 10.3. Atomic update function có thể được gọi nhiều lần

Các method như `updateAndGet()` hoặc `getAndUpdate()` có thể đánh giá lại hàm cập nhật nếu CAS thất bại do contention.

~~~java
atomic.updateAndGet(value -> value + 1);
~~~

Hàm cập nhật nên thuần (pure) và không tạo side effect bên ngoài. Nếu hàm gửi email, tăng một counter khác hoặc ghi log nghiệp vụ, side effect có thể xảy ra nhiều lần dù chỉ một cập nhật atomic thành công.

### 10.4. Vấn đề ABA

CAS so sánh giá trị hiện tại với expected. Nếu một biến đổi từ A sang B rồi quay lại A, CAS có thể thấy A và thành công dù trạng thái đã thay đổi ở giữa. Đây là ABA problem.

Với thuật toán mà lịch sử thay đổi quan trọng, có thể dùng `AtomicStampedReference` hoặc `AtomicMarkableReference` để gắn version/marker cùng reference.

Không phải mọi atomic update đều gặp ABA gây lỗi. Chỉ cần quan tâm khi tính đúng đắn phụ thuộc việc phát hiện mọi thay đổi trung gian.

### 10.5. LongAdder cho counter contention cao

`LongAdder` phân tán cập nhật qua nhiều cell khi contention cao, rồi tổng hợp khi gọi `sum()`:

~~~java
LongAdder requests = new LongAdder();

void recordRequest() {
    requests.increment();
}

long totalRequests() {
    return requests.sum();
}
~~~

Nó phù hợp với thống kê throughput hoặc metrics nơi cần cập nhật thường xuyên. `sum()` không phải snapshot nguyên tử tuyệt đối trong lúc các thread vẫn đang cập nhật. Nếu cần giá trị tuyến tính hóa chính xác cho điều khiển logic, dùng `AtomicLong` hoặc lock phù hợp hơn.

## 11. VarHandle và các mức memory access

### 11.1. VarHandle là gì?

`VarHandle` được giới thiệu trong Java 9, cung cấp cách truy cập field, array element hoặc biến theo nhiều chế độ memory ordering. Nó hỗ trợ thao tác atomic như compare-and-set mà không cần luôn dùng một wrapper atomic object.

Ví dụ:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

class State {
    int value;

    static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup()
                    .findVarHandle(State.class, "value", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }
}
~~~

### 11.2. Các access mode chính

| Access mode | Ý nghĩa khái quát |
|---|---|
| Plain (`get`, `set`) | Truy cập theo ngữ nghĩa thông thường, không thêm ordering giữa thread |
| Opaque (`getOpaque`, `setOpaque`) | Bảo đảm tính nhất quán/coherence cho cùng biến nhưng ordering với biến khác rất yếu |
| Acquire (`getAcquire`) | Các thao tác sau acquire không được quan sát trước điểm acquire |
| Release (`setRelease`) | Các thao tác trước release được sắp xếp trước điểm release |
| Volatile (`getVolatile`, `setVolatile`) | Ordering và visibility theo semantics volatile |

VarHandle còn có các thao tác nguyên tử như `compareAndSet`, `getAndAdd` và các biến thể có memory ordering khác nhau. Hãy chọn mode dựa trên protocol đồng bộ, không chọn chỉ vì tên có vẻ nhanh hơn.

### 11.3. Release/acquire publication

Một producer có thể ghi biến được chia sẻ bằng release:

~~~java
VALUE.setRelease(state, 42);
~~~

Consumer đọc cùng biến bằng acquire:

~~~java
int value = (int) VALUE.getAcquire(state);
~~~

Ví dụ trên minh họa release/acquire trên cùng biến value. Nếu dùng một flag để công bố payload ở field khác, producer phải ghi payload trước setRelease(flag, ...); consumer phải đọc trạng thái đã publish bằng getAcquire(flag) rồi mới đọc payload. Consumer chỉ nhận được bảo đảm đó khi acquire quan sát giá trị được producer công bố. Một lần acquire đọc giá trị cũ không tự làm cho dữ liệu mới xuất hiện.

### 11.4. Memory fences

VarHandle cung cấp các fence như `acquireFence()`, `releaseFence()` và `fullFence()` cho các tình huống nâng cao.

Fence đặt ràng buộc ordering cho các thao tác bộ nhớ theo semantics của nó. Tuy nhiên, chỉ chèn fence vào hai thread không tự động tạo quan hệ đồng bộ giữa chúng. Cần có một cơ chế giao tiếp hoặc biến đồng bộ phù hợp để thread nhận biết dữ liệu đã được publish.

Nếu không thực sự cần memory ordering tùy chỉnh, ưu tiên `volatile`, `synchronized`, atomic classes và concurrency utilities. Chúng dễ kiểm tra và bảo trì hơn.

## 12. Reordering: vì sao thứ tự source code chưa đủ?

### 12.1. Compiler và CPU có thể reorder

Compiler có thể reorder thao tác nếu không làm thay đổi ngữ nghĩa đơn luồng và vẫn tuân thủ JMM. CPU cũng có thể thực hiện các thao tác độc lập theo thứ tự khác với thứ tự chương trình.

Ví dụ, hai ghi độc lập:

~~~java
x = 1;
y = 1;
~~~

Nếu không có quan hệ đồng bộ, thread khác không được bảo đảm quan sát x trước y. Compiler hoặc CPU có thể khiến thứ tự quan sát khác đi.

### 12.2. Message passing không có volatile

~~~java
class Message {
    int data;
    boolean ready;
}

// Writer
message.data = 42;
message.ready = true;

// Reader
if (message.ready) {
    use(message.data);
}
~~~

Không có đồng bộ, reader có thể thấy `ready == true` nhưng chưa thấy giá trị mới của `data`. Reader cũng có thể không quan sát được thay đổi `ready` đúng lúc mong muốn.

Sửa bằng volatile flag:

~~~java
class Message {
    int data;
    volatile boolean ready;
}
~~~

Writer ghi data trước volatile write; reader đọc volatile flag rồi mới đọc data. Cặp volatile write/read tạo happens-before.

### 12.3. Store buffering litmus test

Một ví dụ kinh điển dùng hai biến ban đầu bằng 0:

~~~java
int x = 0;
int y = 0;

// Thread 1
x = 1;
int r1 = y;

// Thread 2
y = 1;
int r2 = x;
~~~

Khi không có đồng bộ, kết quả `r1 == 0` và `r2 == 0` là một kết quả JMM cho phép. Mỗi thread có thể đọc giá trị cũ của biến mà thread kia ghi.

Nếu `x` và `y` đều là volatile, synchronization order phải phù hợp program order của mỗi thread. Tổ hợp hai lần đọc đều thấy 0 không còn là kết quả hợp lệ trong mô hình này.

Ví dụ cho thấy visibility và ordering cần được thiết kế rõ ràng, không thể suy ra chỉ từ thứ tự các câu lệnh trong source.

### 12.4. sleep() không sửa được reordering

Ví dụ:

~~~java
while (!ready) {
    Thread.sleep(10);
}
~~~

Nếu `ready` là field thường và không có đồng bộ, `sleep()` không tạo happens-before. Thread vẫn có thể không quan sát được cập nhật như mong đợi.

Dùng `volatile`, lock, latch hoặc một primitive đồng bộ phù hợp. Không dùng delay để "chờ bộ nhớ cập nhật".

## 13. Chọn cơ chế phù hợp với yêu cầu

| Nhu cầu | Cơ chế thường phù hợp | Lý do |
|---|---|---|
| Cờ trạng thái đơn giản, một thread ghi và nhiều thread đọc | `volatile` | Visibility và ordering cho thao tác đọc/ghi |
| Critical section cập nhật nhiều field | `synchronized` hoặc `Lock` | Mutual exclusion và visibility |
| Counter tăng/giảm nguyên tử | `AtomicInteger` / `AtomicLong` | Read-modify-write atomic |
| Counter thống kê có contention cao | `LongAdder` | Tăng khả năng scale, chấp nhận sum không phải snapshot atomic |
| Công bố snapshot immutable | `volatile` reference hoặc lock | Publish object đã xây dựng |
| Chạy task và thu kết quả | `ExecutorService` + `Future` | Có memory consistency guarantee |
| Producer-consumer | `BlockingQueue` | Kết hợp truyền dữ liệu và đồng bộ |
| Lazy singleton đơn giản | Initialization-on-demand holder | Class initialization an toàn |
| Memory ordering tùy chỉnh, API cấp thấp | `VarHandle` | Chọn plain/opaque/acquire/release/volatile/CAS |

Không chọn primitive chỉ dựa trên hiệu năng lý thuyết. Hãy bắt đầu bằng semantics rõ ràng, sau đó đo contention và latency trước khi chuyển sang cơ chế thấp hơn.

## 14. Các lỗi concurrency thường gặp

### 14.1. Stale read

Một thread ghi field thường; thread khác đọc field nhưng không có HB. Reader có thể quan sát giá trị cũ hoặc không quan sát được cập nhật trong thời gian mong muốn.

Cách sửa: volatile, lock hoặc primitive đồng bộ có hợp đồng phù hợp.

### 14.2. Lost update

Hai thread cùng thực hiện `count++`, mỗi thread ghi đè kết quả của thread kia.

Cách sửa: synchronized, `AtomicInteger.incrementAndGet()` hoặc `LongAdder` nếu chỉ cần thống kê.

### 14.3. Check-then-act không nguyên tử

~~~java
if (cache.get(key) == null) {
    cache.put(key, load(key));
}
~~~

Hai thread có thể cùng thấy cache trống và cùng load. Nếu yêu cầu chỉ một lần khởi tạo, cần `computeIfAbsent`, lock hoặc cơ chế đồng bộ phù hợp. `ConcurrentHashMap` cung cấp các operation nguyên tử theo hợp đồng của nó, nhưng mapping function cũng cần được thiết kế đúng.

### 14.4. Double-checked locking thiếu volatile

Mẫu sau không an toàn trong Java nếu `instance` không volatile:

~~~java
if (instance == null) {
    synchronized (Lock.class) {
        if (instance == null) {
            instance = new Service();
        }
    }
}
~~~

Reader bên ngoài lock có thể quan sát reference được publish mà không có visibility/order bảo đảm cần thiết cho trạng thái khởi tạo.

Nếu dùng double-checked locking, khai báo:

~~~java
private static volatile Service instance;
~~~

Hoặc dùng holder idiom nếu phù hợp.

### 14.5. Dùng nhiều lock khác nhau cho cùng state

Nếu writer đồng bộ trên `lockA` nhưng reader đồng bộ trên `lockB`, hai bên không tạo unlock/lock synchronizes-with trên cùng monitor.

Cách sửa: thống nhất lock protocol và giữ lock private nếu có thể.

### 14.6. Publish object trước khi khởi tạo xong

Không đưa `this` vào static field, callback, thread hoặc listener trong constructor trước khi thiết lập xong invariant. Hãy hoàn tất construction rồi publish bằng cơ chế an toàn.

### 14.7. Cho rằng collection thread-safe làm object bên trong tự thread-safe

Concurrent collection bảo vệ các thao tác collection theo hợp đồng của nó. Nó không tự biến object mutable được lưu bên trong thành thread-safe. Nếu nhiều thread cùng sửa object value, object đó vẫn cần synchronization riêng.

## 15. Thực hành: nhận diện atomicity, visibility và ordering

### 15.1. Thí nghiệm lost update

~~~java
import java.util.concurrent.CountDownLatch;

public class LostUpdateDemo {
    private static int count;

    public static void main(String[] args) throws Exception {
        int workers = 4;
        int increments = 100_000;

        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        Thread[] threads = new Thread[workers];

        for (int t = 0; t < workers; t++) {
            threads[t] = new Thread(() -> {
                ready.countDown();
                try {
                    start.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }

                for (int i = 0; i < increments; i++) {
                    count++;
                }
            });
            threads[t].start();
        }

        ready.await();
        start.countDown();

        for (Thread thread : threads) {
            thread.join();
        }

        System.out.println("expected = " + (workers * increments));
        System.out.println("actual   = " + count);
    }
}
~~~

Kết quả thực tế thường thấp hơn giá trị mong đợi vì nhiều lần tăng bị mất. `join()` bảo đảm main thread quan sát các hành động hoàn tất của worker, nhưng không sửa lost update đã xảy ra bên trong vòng lặp.

Thử thay `count++` bằng `synchronized` hoặc `AtomicInteger.incrementAndGet()` rồi so sánh.

### 15.2. Thí nghiệm visibility với volatile flag

~~~java
class StopDemo {
    private volatile boolean stopped;

    void requestStop() {
        stopped = true;
    }

    void runLoop() {
        while (!stopped) {
            doSmallWork();
        }
    }

    private void doSmallWork() {
        // Công việc minh họa
    }
}
~~~

So sánh với phiên bản bỏ `volatile`. Không dùng `sleep()` làm cách sửa. Khi thử nghiệm, cần giới hạn thời gian và có cách dừng tiến trình để tránh một thread chạy vô hạn.

### 15.3. Thí nghiệm publication

Tạo một object có nhiều field được khởi tạo trong constructor. Publish object qua:

- Field thường.
- Volatile reference.
- Cùng monitor lock.
- `BlockingQueue`.

Quan sát và giải thích cơ chế nào tạo happens-before. Không kết luận một lần chạy không thấy lỗi nghĩa là publication không đồng bộ đã an toàn; race có thể khó tái hiện.

### 15.4. Dùng jcstress cho litmus test

jcstress là công cụ kiểm thử concurrency của OpenJDK, được thiết kế để khảo sát các kết quả thực thi có thể xảy ra trong chương trình đa luồng nhỏ.

Một bài kiểm thử thường xác định:

- State dùng chung.
- Các actor chạy đồng thời.
- Các kết quả mong đợi, chấp nhận hoặc bị cấm.
- Nhiều lần chạy trên runtime và kiến trúc khác nhau.

jcstress hữu ích cho các giả định memory model như store buffering, publication, CAS và VarHandle ordering. Nó không thay thế thiết kế đúng theo JMM và không chứng minh mọi workload production đều an toàn.

## 16. Chẩn đoán lỗi visibility và ordering trong ứng dụng

### 16.1. Bắt đầu từ biến chia sẻ và protocol

Khi gặp lỗi chỉ xuất hiện dưới tải:

1. Xác định field hoặc object được nhiều thread truy cập.
2. Liệt kê tất cả nơi đọc và ghi.
3. Xác định lock, volatile, atomic hoặc concurrent API nào bảo vệ từng access.
4. Kiểm tra writer và reader có dùng cùng synchronization protocol không.
5. Tìm read-modify-write hoặc check-then-act không nguyên tử.
6. Kiểm tra object có bị publish trước khi construction hoàn tất không.

Không bắt đầu bằng cách thêm `volatile` vào mọi field. Cần xác định chính xác thuộc tính đang thiếu.

### 16.2. Thread dump

Có thể lấy thread dump bằng:

~~~bash
jcmd PID Thread.print
~~~

Thread dump hữu ích để xem:

- Thread đang chạy hoặc chờ ở đâu.
- Thread có đang BLOCKED trên monitor không.
- Có deadlock hay lock contention không.
- Worker pool có bị nghẽn không.
- Các thread có đang chờ latch, queue hoặc future không.

Thread dump không chứng minh một field có visibility đúng hay không. Nó là ảnh chụp trạng thái thread và stack, không phải công cụ trực tiếp phát hiện mọi data race.

### 16.3. JFR

JFR có thể ghi các event như monitor contention, thread park, thread scheduling, execution sample và một số event đồng bộ tùy cấu hình/JDK.

Bắt đầu recording:

~~~bash
jcmd PID JFR.start name=concurrency settings=profile duration=60s filename=concurrency.jfr
~~~

Xem summary:

~~~bash
jfr summary concurrency.jfr
~~~

JFR hỗ trợ tìm contention và hiểu hành vi thread theo thời gian. Nó không phải data race detector tổng quát và không chứng minh quan hệ happens-before của mọi access.

### 16.4. Log và timing có thể che lỗi

Thêm logging, breakpoint hoặc sleep có thể thay đổi timing và làm race biến mất. Một số API log cũng có đồng bộ nội bộ, vô tình làm thay đổi hành vi quan sát.

Khi lỗi biến mất sau khi thêm log, đừng kết luận lỗi đã được sửa. Hãy tìm protocol đồng bộ thực sự và kiểm thử lại bằng workload có kiểm soát.

### 16.5. Phân biệt visibility bug với deadlock

| Triệu chứng | Khả năng | Công cụ/kiểm tra |
|---|---|---|
| Thread đọc mãi cờ cũ | Visibility hoặc protocol sai | Kiểm tra volatile/lock/HB |
| Counter thấp hơn dự kiến | Lost update | Kiểm tra read-modify-write, dùng atomic/lock |
| Request bị treo, thread BLOCKED | Lock contention hoặc deadlock | Thread dump, JFR monitor events |
| Object có field mặc định dù reference đã thấy | Publication không an toàn hoặc constructor escape | Kiểm tra safe publication/final field |
| Hành vi thay đổi theo CPU/JDK | Race hoặc giả định ordering không hợp lệ | jcstress, JMM reasoning, kiểm tra protocol |
| Chỉ chậm dưới tải | Contention hoặc oversynchronization | JFR, lock profiling, throughput/latency |

## 17. Quy trình thiết kế và review code đa luồng

Trước khi đưa code chia sẻ state vào production, hãy trả lời:

1. Biến nào được truy cập từ nhiều thread?
2. Có ít nhất một thread ghi biến đó không?
3. Tất cả access xung đột có được sắp xếp bằng happens-before không?
4. Một thao tác có gồm nhiều bước read-modify-write không?
5. Nhiều field có tạo thành một invariant cần cập nhật cùng lúc không?
6. Object có được publish sau khi construction hoàn tất không?
7. Có thread nào đọc field ngoài lock trong khi writer dùng lock không?
8. `volatile` có đủ cho semantics hay cần mutual exclusion?
9. Atomic update function có side effect và có thể được gọi lại không?
10. Có thể dùng concurrent collection, latch, queue hoặc Future thay cho protocol tự xây dựng không?
11. Có cần snapshot nhất quán hay chỉ cần counter thống kê gần thời gian thực?
12. Đã có test concurrency hoặc jcstress cho các giả định quan trọng chưa?

Ưu tiên state immutable và protocol đơn giản. Nếu cần chia sẻ mutable state, gom quyền truy cập vào một abstraction có lock hoặc atomic operation rõ ràng. Tránh để nhiều lớp cùng tự quản lý một protocol memory ordering khó hiểu.

## 18. Những nhầm lẫn cần tránh

1. **Cho rằng thứ tự source code là thứ tự mọi thread sẽ quan sát.** Reordering được phép nếu vẫn tuân thủ JMM.
2. **Cho rằng một lần ghi `int` atomic nghĩa `count++` atomic.** Read-modify-write gồm nhiều thao tác.
3. **Cho rằng volatile vừa visibility vừa mutual exclusion.** Volatile không khóa critical section.
4. **Cho rằng volatile counter không mất update.** Hai thread vẫn có thể cùng đọc một giá trị rồi ghi đè.
5. **Cho rằng `sleep()` hoặc `yield()` tạo happens-before.** Chúng không phải cơ chế đồng bộ bộ nhớ.
6. **Cho rằng unlock bất kỳ đồng bộ với lock bất kỳ.** Hai thao tác phải liên quan cùng monitor.
7. **Cho rằng writer synchronized thì mọi reader đều thấy dữ liệu.** Reader phải acquire cùng lock hoặc dùng cơ chế visibility khác.
8. **Cho rằng mọi hành động xảy ra trước theo thời gian thực đều happens-before.** HB cần program order và các cạnh đồng bộ được JMM công nhận.
9. **Cho rằng final field thay thế volatile cho mọi trạng thái.** Final-field semantics không làm object mutable trở thành thread-safe.
10. **Cho rằng object reference được ghi atomic nghĩa object đã được publish an toàn.** Atomic reference write không tự công bố mọi field nếu thiếu quan hệ đồng bộ.
11. **Cho rằng concurrent collection làm object bên trong thread-safe.** Nó chỉ bảo đảm semantics của các operation collection.
12. **Cho rằng CAS luôn giải quyết mọi race.** CAS trên một biến không tự bảo vệ invariant nhiều field và có thể gặp ABA.
13. **Cho rằng `LongAdder.sum()` là snapshot atomic khi có update đồng thời.** Nó phù hợp cho thống kê, không phải mọi logic điều khiển.
14. **Cho rằng fence đứng riêng tạo đồng bộ giữa hai thread.** Cần một protocol giao tiếp để kết nối các thao tác.
15. **Cho rằng JFR hoặc thread dump có thể chứng minh không có data race.** Chúng hỗ trợ chẩn đoán nhưng không thay thế reasoning theo JMM.
16. **Cho rằng một test chạy nhiều lần không tái hiện lỗi chứng minh code đúng.** Race có thể phụ thuộc timing, CPU và JIT.
17. **Cho rằng thêm logging đã sửa race nếu lỗi biến mất.** Logging có thể làm thay đổi timing và che triệu chứng.
18. **Cho rằng mọi field đều nên volatile để an toàn.** Cần chọn cơ chế theo invariant và semantics cần bảo đảm.

## Kết luận

Atomicity, visibility và ordering là ba khía cạnh khác nhau của tính đúng đắn đa luồng. Atomicity bảo vệ thao tác khỏi bị quan sát dở dang hoặc mất cập nhật; visibility bảo đảm thread đọc thấy dữ liệu đã công bố; ordering thiết lập thứ tự cần thiết giữa các thao tác. Một primitive có thể cung cấp một hoặc nhiều thuộc tính, nhưng không nên suy ra thuộc tính còn lại nếu API không bảo đảm.

JMM dùng program order, synchronizes-with và happens-before để định nghĩa quan hệ giữa các thread. `volatile` phù hợp cho công bố trạng thái và dữ liệu theo release/acquire; `synchronized` phù hợp cho critical section cần mutual exclusion; atomic classes và CAS phù hợp cho cập nhật nguyên tử; các concurrency utilities cung cấp protocol có sẵn; `VarHandle` dành cho trường hợp cần điều khiển memory ordering ở mức thấp hơn.

Khi review code, hãy xác định mọi biến chia sẻ, access xung đột và invariant cần giữ. Tạo happens-before rõ ràng, tránh read-modify-write không nguyên tử và publish object sau khi khởi tạo xong. Dùng jcstress để khảo sát các giả định memory model, JFR và thread dump để điều tra contention hoặc trạng thái thread, rồi xác minh bằng workload đại diện.
