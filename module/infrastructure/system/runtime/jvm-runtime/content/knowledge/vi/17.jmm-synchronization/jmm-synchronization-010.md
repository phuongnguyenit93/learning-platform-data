# Phân biệt visibility theo JMM với cache CPU, GC barrier và safepoint

## 1. Bốn khái niệm thường bị nhầm lẫn

Khi một thread ghi dữ liệu và thread khác đọc dữ liệu đó, câu hỏi quan trọng là: **điều gì bảo đảm thread đọc nhìn thấy giá trị đã được ghi theo đúng thứ tự mà chương trình yêu cầu?** Java Memory Model (JMM) trả lời câu hỏi này bằng các quy tắc về hành động bộ nhớ và quan hệ *happens-before*.

Trong khi đó, CPU cache, memory ordering, GC barrier và safepoint giải quyết các vấn đề ở những tầng khác nhau:

| Khái niệm | Tầng hoạt động | Mục đích chính | Có tự tạo quan hệ happens-before cho code ứng dụng không? |
|---|---|---|---|
| JMM visibility | Ngữ nghĩa Java | Xác định một thread được phép quan sát giá trị ghi nào | Có, khi có quan hệ đồng bộ được JMM định nghĩa |
| CPU cache coherence | Phần cứng | Duy trì tính nhất quán của các bản sao cache line giữa core | Không |
| CPU/compiler memory ordering | Compiler và CPU | Kiểm soát thứ tự load/store và tối ưu thực thi | Chỉ khi JVM dùng nó để triển khai một thao tác đồng bộ Java |
| GC read/write barrier | Garbage collector/JVM runtime | Theo dõi hoặc biến đổi reference để collector quản lý object an toàn | Không, không phải cơ chế đồng bộ ứng dụng |
| Safepoint/handshake | JVM runtime | Đưa thread đến trạng thái an toàn cho thao tác runtime | Không, không thay thế volatile/lock |

Một từ dễ gây nhầm là *barrier*. Memory barrier/fence là khái niệm về thứ tự truy cập bộ nhớ. GC barrier là đoạn mã được chèn quanh thao tác đọc/ghi reference để hỗ trợ collector. Synchronization barrier như `CyclicBarrier` lại là cấu trúc phối hợp các thread. Chúng có tên gần giống nhưng semantics khác nhau.

JMM là hợp đồng mà chương trình Java phải tuân theo. Cache protocol, instruction fence, GC barrier và safepoint là những cơ chế triển khai có thể được JVM sử dụng để đáp ứng hợp đồng đó hoặc để thực hiện công việc runtime khác. Không nên suy ra một cơ chế ở tầng thấp tự động tạo ra bảo đảm ở tầng Java.

## 2. JMM định nghĩa visibility như thế nào?

### 2.1. JMM là mô hình ngữ nghĩa, không phải sơ đồ một vùng RAM vật lý

JMM mô tả những giá trị mà một thread có thể quan sát khi nhiều thread truy cập cùng dữ liệu. Nó cho phép compiler và CPU tối ưu chương trình, nhưng giới hạn các kết quả có thể quan sát để code đồng bộ đúng vẫn hoạt động đúng.

Không nên hình dung JMM như quy tắc “mọi lần ghi phải lập tức đẩy dữ liệu ra RAM chính”. Trên hệ thống hiện đại, dữ liệu có thể nằm trong register, cache, store buffer hoặc các tầng lưu trữ khác. JMM không yêu cầu ứng dụng quản lý trực tiếp các tầng này.

Thay vào đó, JMM định nghĩa quan hệ thứ tự giữa các hành động trong chương trình. Khi có quan hệ happens-before phù hợp, thread đọc phải quan sát được hiệu ứng của các hành động ghi trước đó theo quy tắc của mô hình.

### 2.2. Data race là gì?

Một data race xảy ra khi hai thread có các truy cập xung đột đến cùng biến, ít nhất một truy cập là ghi, và các truy cập đó không được sắp thứ tự bởi quan hệ happens-before.

Ví dụ:

```java
final class SharedValue {
    int value;
}

SharedValue shared = new SharedValue();

// Thread A
shared.value = 42;

// Thread B
int observed = shared.value;
```

Nếu không có synchronization nào nối hai thao tác này, thread B có thể đọc giá trị cũ. Không có bảo đảm rằng B sẽ nhìn thấy 42 chỉ vì A đã thực hiện phép gán trước đó theo thời gian thực.

Data race không có nghĩa JVM phải trả về một giá trị ngẫu nhiên ở mọi lần chạy. Nó có nghĩa chương trình không có bảo đảm visibility/order cần thiết; các tối ưu compiler và CPU có thể làm kết quả khác với trực giác đọc source tuần tự.

### 2.3. Happens-before

Happens-before là quan hệ thứ tự một phần. Nếu hành động A happens-before hành động B, hiệu ứng của A được bảo đảm nhìn thấy đối với B theo JMM.

Các quy tắc quan trọng:

- **Program order:** trong một thread, hành động trước trong thứ tự chương trình happens-before hành động sau theo quy tắc của JMM.
- **Monitor rule:** unlock một monitor happens-before mọi lần lock tiếp theo trên cùng monitor.
- **Volatile rule:** ghi vào một volatile variable happens-before mọi lần đọc volatile tiếp theo của chính variable đó theo thứ tự đồng bộ.
- **Thread start:** lời gọi `Thread.start()` happens-before mọi hành động trong thread được bắt đầu.
- **Thread join:** mọi hành động trong một thread happens-before thread khác phát hiện việc thread đó kết thúc qua `join()` thành công.
- **Transitivity:** nếu A happens-before B và B happens-before C, thì A happens-before C.

Happens-before không đồng nghĩa với thời điểm đồng hồ của một thread luôn sớm hơn thread khác. Đây là quan hệ ngữ nghĩa dùng để xác định visibility và ordering.

### 2.4. Không có happens-before thì không được tự suy ra visibility

Một thread có thể chạy sau thread khác theo quan sát của log hoặc đồng hồ nhưng vẫn không có quan hệ đồng bộ được JMM công nhận. `Thread.sleep()`, `Thread.yield()` hay tăng priority không tự tạo happens-before.

Tương tự, việc một GC vừa chạy hoặc JVM vừa đi qua safepoint không phải cách công bố dữ liệu ứng dụng. Dùng các sự kiện timing để thay cho synchronization là lỗi thiết kế.

## 3. Các cơ chế Java tạo happens-before

### 3.1. Volatile

Ghi vào volatile variable và lần đọc volatile tiếp theo của cùng variable tạo quan hệ đồng bộ. Điều này thường được dùng để công bố trạng thái hoặc reference.

Ví dụ:

```java
final class Configuration {
    int timeoutMillis;
    String endpoint;
}

final class ConfigHolder {
    private volatile Configuration current;

    public void publish(Configuration config) {
        config.timeoutMillis = 3000;
        config.endpoint = "https://service.example";
        current = config; // volatile write
    }

    public Configuration read() {
        return current; // volatile read
    }
}
```

Nếu thread reader đọc reference mới từ volatile field, các ghi cấu hình diễn ra trước volatile write được công bố theo quan hệ happens-before. Reader có thể nhìn thấy các field đã được khởi tạo trước khi reference được publish.

Volatile không làm mọi thao tác trên object trở thành atomic. Nếu nhiều thread cùng sửa `config.timeoutMillis` sau khi publish, vẫn cần synchronization phù hợp.

### 3.2. Volatile không biến phép read-modify-write thành atomic

Ví dụ:

```java
private volatile int count;

void increment() {
    count++;
}
```

`count++` gồm đọc, cộng và ghi. Hai thread có thể cùng đọc một giá trị rồi ghi đè kết quả của nhau. Volatile bảo đảm semantics visibility/order của từng lần đọc/ghi volatile, nhưng không làm cả chuỗi thành một thao tác atomic.

Dùng `AtomicInteger`, `LongAdder` hoặc lock tùy yêu cầu:

```java
private final java.util.concurrent.atomic.AtomicInteger count =
    new java.util.concurrent.atomic.AtomicInteger();

void increment() {
    count.incrementAndGet();
}
```

### 3.3. Synchronized và monitor

Một lần unlock monitor happens-before lần lock tiếp theo trên cùng monitor. Đây là nền tảng để bảo vệ state dùng chung:

```java
final class Counter {
    private int value;

    public synchronized void increment() {
        value++;
    }

    public synchronized int get() {
        return value;
    }
}
```

Hai method cùng dùng monitor của `this`. Khi thread A rời `increment()` và unlock monitor, thread B lấy được cùng monitor trong `get()` sẽ nhìn thấy các ghi đã được thực hiện trước unlock theo JMM.

### 3.4. Thread start và join

```java
int[] result = new int[1];

Thread worker = new Thread(() -> {
    result[0] = 99;
});

worker.start();
worker.join();

System.out.println(result[0]);
```

Các hành động trước `start()` được sắp thứ tự trước hành động trong thread mới. Khi `join()` trả về vì worker đã kết thúc, các hành động của worker happens-before hành động tiếp theo trong thread gọi `join()`.

Không cần thêm volatile cho `result[0]` trong ví dụ này nếu thread chính chỉ đọc sau khi `join()` hoàn tất và không có truy cập đồng thời khác.

### 3.5. Các API concurrency khác

Các abstraction trong `java.util.concurrent` thường định nghĩa memory consistency effects riêng. Ví dụ, việc submit task vào `ExecutorService`, đồng bộ qua `CountDownLatch`, `Semaphore`, `Lock`, `Future.get()` hoặc các concurrent collection có quy tắc publication/visibility được tài liệu hóa.

Khi dùng abstraction, hãy dựa vào memory consistency guarantees của API đó. Đừng suy đoán chỉ từ tên method hoặc cách implementation hiện tại hoạt động.

## 4. CPU cache coherence không đồng nghĩa với JMM visibility

### 4.1. Vì sao CPU có cache?

CPU dùng nhiều tầng cache để giảm độ trễ truy cập dữ liệu. Nhiều core có thể giữ bản sao của cùng cache line. Cache coherence protocol phối hợp các bản sao để các core không sử dụng dữ liệu mâu thuẫn theo quy tắc của kiến trúc.

Đây là điều cần thiết, nhưng nó không thay thế JMM. Cache coherence chủ yếu giải quyết tính nhất quán của cache line ở mức phần cứng; nó không tự định nghĩa thứ tự các thao tác Java hoặc ngăn compiler di chuyển phép đọc/ghi.

### 4.2. Compiler cũng có thể reorder

Trước khi CPU chạy code, javac và JIT có thể biến đổi chương trình miễn là giữ nguyên hành vi được phép quan sát theo Java semantics. Trong chương trình không đồng bộ, một phép ghi có thể được compiler giữ trong register, loại bỏ, gộp hoặc sắp xếp lại so với source nếu các thay đổi không vi phạm các bảo đảm JMM.

Ví dụ:

```java
class Holder {
    int data;
    boolean ready;
}
```

Thread writer:

```java
holder.data = 42;
holder.ready = true;
```

Thread reader:

```java
if (holder.ready) {
    System.out.println(holder.data);
}
```

Nếu `ready` không volatile và không có synchronization khác, reader có thể thấy `ready == true` nhưng vẫn không có bảo đảm thấy `data == 42`. JMM không bắt buộc thứ tự visibility giữa hai thread trong trường hợp data race này.

Sửa bằng volatile publication:

```java
class Holder {
    int data;
    volatile boolean ready;
}
```

Writer ghi `data` trước khi ghi volatile `ready`; reader đọc volatile `ready` và chỉ đọc `data` sau khi thấy `true`. Volatile write/read tạo happens-before cần thiết.

### 4.3. Store buffer và thứ tự bộ nhớ

CPU có thể dùng store buffer để trì hoãn việc làm cho store được quan sát ở các core khác. Một core có thể tiếp tục thực thi sau khi đưa store vào buffer. Các kiến trúc CPU khác nhau có memory model phần cứng khác nhau.

x86-64 thường có ordering mạnh hơn một số kiến trúc ARM, nhưng không nên viết code Java dựa trên giả định của một ISA cụ thể. JMM cho phép JVM phát sinh instruction/fence phù hợp trên từng kiến trúc để giữ semantics Java.

### 4.4. Cache line không phải biến Java

Hai field Java có thể nằm cùng cache line hoặc ở các cache line khác nhau. False sharing xảy ra khi các core cập nhật các biến độc lập nhưng chúng nằm trên cùng cache line, gây traffic coherence và giảm hiệu năng.

False sharing là vấn đề hiệu năng phần cứng; nó không tự tạo hay phá vỡ happens-before. Padding hoặc bố trí dữ liệu có thể giảm contention cache line nhưng không thay thế synchronization khi có data race.

## 5. Memory barrier/fence được JVM dùng để thực hiện JMM

### 5.1. Barrier ở tầng compiler và CPU

Memory barrier/fence là ràng buộc thứ tự truy cập bộ nhớ. Compiler barrier ngăn một số phép biến đổi ở tầng compiler; CPU fence/instruction ordering ngăn hoặc giới hạn việc CPU quan sát load/store theo thứ tự không mong muốn.

JVM có thể dùng các cơ chế này khi biên dịch volatile access, monitor enter/exit, atomic operation hoặc các API memory-ordering khác.

### 5.2. Acquire và release

Ở mức khái niệm:

- **Release:** các thao tác trước release không được phép bị quan sát như xảy ra sau release.
- **Acquire:** các thao tác sau acquire không được phép bị quan sát như xảy ra trước acquire.
- **Full fence:** áp đặt ràng buộc ordering mạnh hơn giữa các thao tác trước và sau fence.

Tên gọi này mô tả ordering, không nhất thiết là một instruction duy nhất trên mọi CPU. JVM có thể dùng instruction cụ thể, chuỗi instruction, lock prefix hoặc cơ chế khác tùy kiến trúc.

### 5.3. Không phải mỗi volatile luôn tương ứng một lệnh fence giống nhau

Chi phí triển khai volatile phụ thuộc:

- CPU architecture và memory model.
- Loại thao tác volatile read hay write.
- Compiler và JDK version.
- Tối ưu xung quanh thao tác.
- Instruction set và cách JVM hạ cấp intermediate representation.

Một volatile access có thể cần ít instruction trên một kiến trúc và cần ordering instruction mạnh hơn trên kiến trúc khác. Không nên khẳng định “volatile luôn flush cache” hoặc “volatile luôn phát sinh một full fence” như quy tắc phổ quát.

### 5.4. Java có các mức memory ordering khác nhau

Ngoài volatile field, `VarHandle` và một số atomic API cung cấp các chế độ truy cập như plain, opaque, acquire, release và volatile. Mỗi chế độ có bảo đảm ordering riêng.

Chỉ dùng chế độ yếu hơn khi đã hiểu chính xác hợp đồng và có lý do đo lường. Nếu không chắc, dùng volatile/lock hoặc API concurrency có semantics rõ ràng trước.

## 6. GC barrier là gì?

### 6.1. Mục đích của GC barrier

Garbage collector cần biết object nào đang tham chiếu object nào để xác định object còn sống, xử lý generational heap hoặc di chuyển object an toàn. Một số collector cần chèn thao tác phụ quanh việc đọc/ghi reference. Các thao tác này thường được gọi là **GC barrier**.

GC barrier phục vụ thuật toán GC. Nó không phải cách ứng dụng công bố state giữa hai thread và không tự tạo quan hệ happens-before theo JMM.

Một GC barrier có thể được sinh vào mã máy khi ứng dụng đọc/ghi field reference. Nó có thể chạy rất thường xuyên nhưng mục tiêu của nó là duy trì invariant của collector, không phải đồng bộ nghiệp vụ.

### 6.2. Write barrier trong generational GC

Trong generational collector, object thường được chia theo tuổi hoặc vùng. Khi object ở vùng old tham chiếu đến object ở vùng young, collector cần biết cạnh tham chiếu này để không bỏ sót object sống khi chỉ thu gom young generation.

Một post-write barrier có thể đánh dấu card tương ứng trong card table sau khi ghi reference. Collector dùng remembered set/card table để tìm các cạnh từ vùng không được thu gom vào vùng đang thu gom.

Ví dụ khái niệm:

```java
oldObject.child = youngObject;
```

Sau phép ghi reference, GC barrier có thể đánh dấu vùng nhớ chứa field `child` để collector biết vùng đó cần được quét khi thực hiện collection phù hợp.

Barrier cụ thể và cấu trúc remembered set tùy collector. Không phải mọi collector đều dùng cùng card table hoặc cùng chiến lược.

### 6.3. SATB pre-write barrier

Một số concurrent collector dùng thuật toán Snapshot-At-The-Beginning (SATB). Trước khi ghi đè một reference, pre-write barrier có thể ghi nhận giá trị cũ vào buffer để concurrent marking không bỏ sót object thuộc snapshot cần giữ.

Ví dụ khái niệm:

```java
node.next = replacement;
```

Trước khi thay `next`, collector có thể cần ghi nhận reference cũ. Đây là công việc bảo toàn tính đúng đắn của marking khi application thread vẫn tiếp tục thay đổi object graph.

SATB barrier không có nghĩa phép gán Java được publish cho thread khác. Nó chỉ hỗ trợ collector theo dõi graph object trong khi marking đồng thời.

### 6.4. Read/load barrier

Một số collector dùng read barrier khi ứng dụng tải reference từ field hoặc array. Barrier có thể kiểm tra trạng thái reference, remap pointer hoặc hỗ trợ quá trình relocation/concurrent compaction.

ZGC là ví dụ về collector có cơ chế load barrier và colored pointer trong các thiết kế/phiên bản tương ứng. Chi tiết thay đổi theo JDK và chế độ ZGC. Không nên suy rộng implementation của một collector thành quy tắc chung cho mọi GC.

### 6.5. GC barrier có thể có chi phí nhưng không phải synchronization barrier

GC barrier có thể cần branch, load/store bổ sung, buffer update hoặc atomic operation. Những thao tác này có thể ảnh hưởng hiệu năng và đôi khi dùng primitive phần cứng có ordering.

Tuy nhiên, mục đích của chúng là bảo đảm collector không mất dấu object, xử lý reference hoặc relocation đúng. Chúng không bảo vệ invariant nghiệp vụ như “thread B phải nhìn thấy balance sau khi thread A cập nhật”.

Không được bỏ volatile/lock vì nghĩ GC barrier đã làm reference write “visible”. GC barrier và JMM synchronization có hợp đồng khác nhau.

## 7. Safepoint và thread handshake

### 7.1. Safepoint là gì?

Safepoint là cơ chế runtime của HotSpot để đưa các Java thread đến trạng thái mà JVM có thể thực hiện một số thao tác toàn cục hoặc cần trạng thái thread nhất quán.

Ở safepoint, runtime có thể biết vị trí thực thi và reference sống của thread theo metadata cần thiết. Điều này hỗ trợ GC, deoptimization, một số thao tác runtime và công cụ chẩn đoán.

Safepoint là implementation mechanism của JVM, không phải keyword hay API đồng bộ trong Java Memory Model.

### 7.2. Stop-the-world

Một số pha GC hoặc thao tác runtime cần dừng các Java thread trong một khoảng thời gian. Đây là stop-the-world (STW). JVM yêu cầu các thread đạt safepoint, thực hiện công việc cần thiết rồi cho chúng tiếp tục.

STW không có nghĩa mọi loại GC đều dừng toàn bộ ứng dụng trong toàn bộ chu kỳ. Concurrent collector có thể có các pha ngắn STW xen kẽ với pha chạy đồng thời cùng application thread.

### 7.3. Safepoint poll

JIT có thể chèn safepoint poll vào compiled code tại những vị trí phù hợp. Khi JVM yêu cầu safepoint, thread sẽ nhận biết yêu cầu tại poll hoặc một điểm chuyển trạng thái an toàn khác.

Không phải mọi bytecode đều có poll riêng. Compiler và runtime chọn các vị trí bảo đảm thread có thể dừng mà JVM vẫn có đủ thông tin để tiếp tục đúng sau đó.

### 7.4. Thread handshake

Một số thao tác chỉ cần một thread hoặc một tập con thread thực hiện handshake, thay vì đưa toàn bộ JVM vào global safepoint. Handshake cho phép JVM yêu cầu thread thực hiện một hành động tại điểm an toàn của chính thread đó.

Cơ chế và phạm vi hỗ trợ phụ thuộc JDK/HotSpot. Cả handshake và safepoint đều là cơ chế runtime; không nên dùng chúng như tín hiệu synchronization giữa các thread ứng dụng.

### 7.5. Safepoint không tạo happens-before cho dữ liệu ứng dụng

Giả sử thread A ghi một field bình thường, rồi JVM thực hiện một safepoint, sau đó thread B chạy. Không thể dựa vào safepoint để kết luận B được JMM bảo đảm nhìn thấy giá trị A vừa ghi.

Safepoint có thể làm thay đổi timing và buộc runtime phối hợp trạng thái thread, nhưng không tạo ra quan hệ đồng bộ ứng dụng được định nghĩa như volatile write/read hoặc monitor unlock/lock.

Nếu cần công bố dữ liệu, hãy dùng volatile, synchronized, lock, atomic hoặc API concurrency có memory consistency guarantee.

## 8. So sánh qua ba tình huống

### 8.1. Reader không nhìn thấy dữ liệu mới

```java
class Message {
    int payload;
    boolean ready;
}
```

Writer:

```java
message.payload = 7;
message.ready = true;
```

Reader:

```java
if (message.ready) {
    consume(message.payload);
}
```

Nếu hai field không có synchronization và được truy cập đồng thời, reader có thể không thấy giá trị mong muốn. CPU cache coherence hoặc một lần GC không sửa được data race này.

Sửa bằng volatile publication:

```java
class Message {
    int payload;
    volatile boolean ready;
}
```

Writer ghi payload trước volatile write `ready = true`; reader đọc volatile `ready` và sau đó đọc payload. Quan hệ happens-before tạo visibility cần thiết.

### 8.2. GC cần nhớ cạnh reference

```java
oldContainer.child = youngItem;
```

GC barrier có thể đánh dấu card hoặc cập nhật remembered set để collector biết old object đang tham chiếu young object. Việc này không nói gì về thread khác có được phép đọc `child` mà không synchronization hay không.

Nếu thread khác đọc/ghi `child` đồng thời, ứng dụng vẫn cần tuân theo JMM.

### 8.3. GC hoặc runtime cần safepoint

JVM có thể yêu cầu các thread đạt safepoint để thực hiện một pha GC hoặc deoptimization. Các thread tạm dừng rồi tiếp tục từ trạng thái hợp lệ. Điều này hỗ trợ runtime, nhưng không phải giao thức công bố một biến Java giữa hai thread.

## 9. Memory visibility, GC barrier và safepoint có thể cùng xuất hiện

Một phép ghi reference có thể đồng thời liên quan đến nhiều tầng:

1. Java code ghi một field reference.
2. JMM yêu cầu ordering/visibility nếu field hoặc đường publication có synchronization.
3. JIT sinh load/store và memory ordering phù hợp với semantics.
4. GC barrier có thể đánh dấu card, ghi SATB buffer hoặc xử lý relocation.
5. Một safepoint/handshake có thể xảy ra sau đó để runtime thực hiện công việc khác.

Đây là các trách nhiệm khác nhau. JVM có thể tối ưu hoặc kết hợp instruction ở tầng máy, nhưng semantics của từng cơ chế vẫn phải được giữ.

Ví dụ, một volatile reference write có thể vừa cần ordering theo JMM vừa cần GC write barrier để duy trì remembered set. Không có nghĩa GC barrier tạo ra volatile semantics; volatile semantics đến từ thao tác volatile và cách JVM triển khai nó.

## 10. Cách chẩn đoán đúng vấn đề

### 10.1. Khi nghi ngờ lỗi visibility

- Xác định biến nào được nhiều thread truy cập.
- Liệt kê mọi read/write và thread thực hiện.
- Tìm quan hệ happens-before giữa writer và reader.
- Kiểm tra volatile, monitor, lock, atomic, thread start/join hoặc concurrency API.
- Dùng jcstress để khảo sát các outcome cạnh tranh trong test nhỏ.
- Không dùng `sleep()` để “làm cho thread kia kịp ghi”.

Ví dụ, một test có thể chạy hàng nghìn lần mà không quan sát được outcome sai nhưng vẫn có data race. Test không thay thế chứng minh theo JMM.

### 10.2. Khi nghi ngờ chi phí GC barrier

GC barrier là implementation detail; thường không thể chẩn đoán bằng cách nhìn source Java đơn thuần. Có thể:

- So sánh allocation, GC pause và throughput giữa workload đại diện.
- Xem GC log và JFR để hiểu collector đang làm việc gì.
- Dùng profiler/assembly khi cần phân tích chi phí load/store barrier trong hot path.
- So sánh đúng JDK, collector và CPU.
- Tránh đổi collector chỉ vì thấy có barrier; cần profile chứng minh đó là bottleneck.

### 10.3. Khi nghi ngờ safepoint pause

Với HotSpot unified logging, có thể bật log:

```bash
java -Xlog:safepoint=info,gc*=info:file=runtime.log:time,uptime,level,tags -jar app.jar
```

Tùy JDK, có thể tăng mức chi tiết:

```bash
java -Xlog:safepoint*=debug:file=safepoint.log:time,uptime,level,tags -jar app.jar
```

Đọc các thông tin:

- Thời điểm JVM bắt đầu và kết thúc safepoint.
- Thời gian chờ các thread đạt safepoint.
- Thời gian JVM thực hiện thao tác tại safepoint.
- Tổng thời gian pause quan sát được.
- Thread nào hoặc trạng thái nào làm chậm việc đạt safepoint nếu log cung cấp.

Tên tag và trường log thay đổi theo JDK. Không copy cú pháp của một bản JDK mà chưa kiểm tra runtime đang chạy.

### 10.4. Kết hợp JFR và thread dump

Có thể ghi JFR:

```bash
jcmd <pid> JFR.start name=runtime-sync settings=profile duration=60s filename=runtime-sync.jfr
jfr summary runtime-sync.jfr
```

JFR event có sẵn phụ thuộc JDK và recording configuration. Các event liên quan safepoint có thể bao gồm `jdk.SafepointBegin`, `jdk.SafepointEnd` hoặc event state synchronization trên một số bản. Hãy xem event metadata của recording thay vì giả định mọi tên đều tồn tại.

Lấy thread dump khi cần:

```bash
jcmd <pid> Thread.print -l
```

Thread dump giúp tìm thread bị block, lock owner hoặc stack bất thường. Nó không chứng minh một quan hệ happens-before và cũng không thay thế JMM analysis.

## 11. Các ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| CPU cache coherence bảo đảm mọi thread luôn thấy mọi write theo source order | Coherence không thay thế JMM, compiler ordering hoặc synchronization |
| Volatile chỉ “flush cache” | Volatile định nghĩa semantics ordering/visibility; JVM triển khai tùy CPU |
| Mọi memory barrier đều là GC barrier | Memory fence và GC read/write barrier có mục đích khác nhau |
| GC write barrier làm reference write an toàn giữa các thread | Nó phục vụ collector; ứng dụng vẫn cần synchronization theo JMM |
| GC chạy xong thì mọi thread thấy mọi write mới nhất | GC không tạo giao thức publication cho biến ứng dụng |
| Safepoint là global lock của Java | Safepoint là cơ chế runtime, không phải monitor hay happens-before rule |
| Thread.sleep() tạo visibility | Sleep không tự tạo quan hệ happens-before |
| volatile làm count++ atomic | Read-modify-write cần atomic API hoặc lock |
| Một test không tái hiện stale read chứng minh code thread-safe | Data race có thể hiếm xảy ra; phải phân tích JMM |
| Mọi GC đều dùng cùng một write/read barrier | Barrier phụ thuộc collector và JDK |
| Mọi GC đều dừng toàn bộ ứng dụng trong cả chu kỳ | Concurrent collector có thể xen kẽ pha STW và concurrent |
| Safepoint pause có thể dùng thay latch/lock | Safepoint không phải API phối hợp thread của ứng dụng |

## 12. Quy trình chọn đúng cơ chế

Khi thấy một vấn đề có vẻ liên quan “visibility”, hãy hỏi theo thứ tự:

1. **Đây là dữ liệu ứng dụng hay reference tracking của GC?** Nếu là dữ liệu ứng dụng, bắt đầu từ JMM. Nếu là collector, xem thuật toán và GC log.
2. **Có data race không?** Liệt kê các read/write xung đột và quan hệ happens-before.
3. **Cơ chế publication nào phù hợp?** Volatile cho trạng thái đơn giản; synchronized/Lock cho invariant nhiều thao tác; atomic cho update nguyên tử; concurrent utility khi phù hợp.
4. **Có phải chỉ là vấn đề hiệu năng phần cứng?** Nếu correctness đã đúng mà throughput thấp, xem false sharing, cache miss, memory bandwidth và profiler.
5. **Có GC barrier cost không?** So sánh collector/JDK và xem assembly hoặc profiler nếu cần.
6. **Có safepoint pause không?** Đọc safepoint log/JFR và phân biệt time-to-safepoint với thời gian thao tác tại safepoint.
7. **Xác minh bằng test và measurement:** dùng jcstress cho concurrency outcome và JMH/JFR cho hiệu năng, mỗi công cụ đúng mục đích.

Không sửa lỗi visibility bằng cách đổi collector, tăng heap, gọi `System.gc()`, thêm `sleep()` hoặc dựa vào safepoint. Những hành động đó không tạo quan hệ đồng bộ mà JMM yêu cầu.

## 13. Ghi nhớ

JMM định nghĩa visibility và ordering thông qua happens-before. Volatile, monitor, thread start/join và các concurrency API tạo những quan hệ đồng bộ được đặc tả. CPU cache coherence chỉ duy trì tính nhất quán cache line; compiler và CPU memory ordering là các cơ chế thấp hơn mà JVM dùng để triển khai semantics Java.

GC read/write barrier phục vụ thuật toán collector: remembered set/card marking, SATB hoặc relocation/load barrier tùy GC. Chúng không thay thế volatile hay lock. Safepoint và thread handshake giúp JVM thực hiện thao tác runtime an toàn; chúng cũng không phải cơ chế publication cho dữ liệu ứng dụng.

Khi chẩn đoán, trước tiên hãy xác định vấn đề thuộc JMM visibility, CPU performance, GC barrier cost hay safepoint pause. Dùng JMM analysis và jcstress cho correctness; profiler/assembly cho chi phí instruction; GC log/JFR cho collector; safepoint log cho pause. Chọn đúng tầng giúp tránh những bản sửa không giải quyết được nguyên nhân.
