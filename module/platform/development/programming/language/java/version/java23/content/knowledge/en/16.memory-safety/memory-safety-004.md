# Truy cập thông thường, volatile, acquire và release

Java Memory Model (JMM) quy định khi nào một thread được phép nhìn thấy dữ liệu do thread khác ghi và những thao tác nào phải được quan sát theo một thứ tự nhất định. Khi nhiều thread cùng truy cập một biến, kết quả phụ thuộc vào loại truy cập và quan hệ đồng bộ giữa chúng.

Java cung cấp nhiều mức memory ordering. Truy cập thông thường (*plain*) có ràng buộc yếu nhất; truy cập volatile cung cấp thứ tự và khả năng hiển thị mạnh hơn; acquire và release cho phép thiết lập quan hệ công bố dữ liệu theo một chiều. Các chế độ này được thể hiện rõ qua **VarHandle**, API ổn định từ Java 9 và vẫn được hỗ trợ trong JDK 27. Bài này đối chiếu Java Language Specification (JLS) và VarHandle API Java SE 27.

## 1. Vì sao cần quan tâm đến memory ordering?

Trong một thread, các câu lệnh Java được viết theo một thứ tự. Tuy nhiên, compiler JIT và CPU có thể tối ưu hóa, lưu giá trị tạm trong register hoặc thay đổi cách thực thi các thao tác bộ nhớ, miễn kết quả vẫn tuân thủ Java Memory Model.

Nếu hai thread cùng truy cập một biến và ít nhất một truy cập là ghi, các truy cập đó xung đột. Khi không có quan hệ happens-before giữa chúng, chương trình có data race. Khi đó, thread đọc có thể quan sát giá trị cũ hoặc một thứ tự cập nhật khác với điều người viết mã mong đợi.

Ví dụ không an toàn:

~~~java
final class UnsafeSignal {
    int data;
    boolean ready;

    void publish() {
        data = 42;
        ready = true;
    }

    int read() {
        while (!ready) {
            // Đợi thread khác công bố dữ liệu
        }
        return data;
    }
}
~~~

Nếu một thread gọi publish() và thread khác gọi read(), cả ready và data đều được truy cập từ nhiều thread mà không có đồng bộ. JIT có thể tối ưu vòng lặp theo cách khiến thread đọc không nhận ra thay đổi của ready; việc đọc data cũng không có bảo đảm nhìn thấy giá trị mới.

Thêm Thread.sleep(), Thread.yield() hoặc một vòng lặp chờ không tạo quan hệ đồng bộ. Muốn công bố dữ liệu giữa các thread, cần một cơ chế được JMM công nhận như monitor, volatile, các thao tác VarHandle phù hợp hoặc các API concurrency có hợp đồng memory consistency rõ ràng.

### Happens-before

Một thao tác x happens-before một thao tác y nếu JMM bảo đảm x được nhìn thấy và được sắp thứ tự trước y. Quan hệ này được tạo từ:

- **Program order:** các thao tác trước trong cùng thread happens-before các thao tác sau.
- **Synchronizes-with:** ví dụ unlock monitor happens-before lock tiếp theo trên cùng monitor; ghi volatile happens-before lần đọc volatile tiếp theo của cùng biến; gọi Thread.start() happens-before các thao tác trong thread mới.
- **Transitivity:** nếu x happens-before y, và y happens-before z, thì x happens-before z.

~~~mermaid
flowchart LR
    A["Thread ghi: data = 42"] --> B["Ghi cờ công bố"]
    B --> C["Thread đọc: đọc cờ"]
    C --> D["Đọc data"]
    B -. "Release / volatile" .-> C
~~~

Hình dung đơn giản: thread ghi chuẩn bị dữ liệu trước, sau đó phát tín hiệu công bố; thread đọc nhận tín hiệu bằng một thao tác tương ứng, rồi mới đọc dữ liệu. Chất lượng của tín hiệu đồng bộ quyết định liệu các thao tác dữ liệu trước đó có được bảo đảm hiển thị hay không.

## 2. Truy cập thông thường (plain access)

Truy cập plain là cách đọc/ghi field hoặc array element thông thường, không dùng volatile, khóa hay memory ordering đặc biệt.

Với VarHandle, hai access mode tương ứng là:

- get(...): đọc theo semantics như biến được khai báo non-volatile.
- set(...): ghi theo semantics như biến được khai báo non-volatile và non-final.

Plain access vẫn tuân thủ program order trong cùng thread, nhưng không tạo ordering hoặc visibility guarantee giữa các thread. Việc thread A ghi một biến plain không tự động bảo đảm thread B nhìn thấy giá trị mới.

~~~java
final class PlainCounter {
    int value;

    void increment() {
        value++;
    }

    int get() {
        return value;
    }
}
~~~

Nếu nhiều thread gọi increment() cùng lúc, có thể mất cập nhật. Phép value++ gồm đọc, cộng và ghi; nó không phải một thao tác nguyên tử. Ngay cả khi một lần đọc hoặc ghi đơn lẻ là atomic, toàn bộ chuỗi read-modify-write vẫn có thể bị xen kẽ với thread khác.

### Tính nguyên tử của plain access

Theo VarHandle API, plain get và set chỉ được bảo đảm bitwise atomic đối với reference và primitive có kích thước tối đa 32 bit. Với long và double trên nền tảng 32-bit, không nên dựa vào atomicity của plain access.

Các access mode đọc/ghi mạnh hơn của VarHandle (ngoại trừ get và set) cung cấp atomic access cho reference và các primitive type khi access mode đó được hỗ trợ. Dù vậy, atomicity của một lần đọc/ghi không tự biến một chuỗi nhiều thao tác thành một transaction.

Plain access phù hợp khi:

- Biến chỉ được một thread sử dụng.
- Có một cơ chế đồng bộ khác bao quanh mọi truy cập xung đột.
- Chỉ cần thao tác dữ liệu nội bộ và không dùng biến đó làm tín hiệu truyền trạng thái giữa các thread.

Không dùng plain access làm cờ báo hoàn tất, cờ dừng thread hoặc tín hiệu công bố object nếu không có một quan hệ đồng bộ khác bảo vệ.

## 3. Truy cập volatile

Một field khai báo volatile có semantics đồng bộ do JMM quy định. Ghi vào một volatile field synchronizes-with các lần đọc volatile tiếp theo của chính field đó theo synchronization order. Vì thế, các thao tác trước lần ghi volatile có thể được công bố cho thread thực hiện lần đọc volatile tương ứng.

~~~java
final class VolatileSignal {
    private int data;
    private volatile boolean ready;

    void publish() {
        data = 42;
        ready = true;
    }

    int read() {
        while (!ready) {
            Thread.onSpinWait();
        }
        return data;
    }
}
~~~

Trong ví dụ:

1. Thread ghi cập nhật data.
2. Thread ghi đặt ready = true.
3. Thread đọc quan sát ready == true.
4. Lần ghi volatile vào ready happens-before các thao tác sau lần đọc volatile tương ứng, do đó thread đọc nhìn thấy data = 42.

Đây là mẫu công bố một lần (*one-shot publication*). Nếu cần reset và tái sử dụng tín hiệu nhiều vòng, phải thiết kế giao thức trạng thái rõ ràng để tránh thread đọc nhầm tín hiệu của vòng trước hoặc vòng sau.

### volatile bảo đảm điều gì?

- **Visibility:** ghi volatile được công bố cho các lần đọc volatile tương ứng.
- **Ordering:** các thao tác trước volatile write không bị quan sát như thể diễn ra sau điểm công bố; các thao tác sau volatile read không bị quan sát như thể diễn ra trước điểm nhận tín hiệu.
- **Atomicity của access:** đọc và ghi volatile là thao tác nguyên tử, bao gồm cả long và double.
- **Total order:** các volatile actions có một synchronization order toàn cục nhất quán với program order của từng thread.

### volatile không bảo đảm điều gì?

volatile không cung cấp mutual exclusion và không làm các biểu thức gồm nhiều thao tác trở thành nguyên tử.

~~~java
final class VolatileCounter {
    private volatile int count;

    void increment() {
        count++; // Không nguyên tử
    }

    int get() {
        return count;
    }
}
~~~

Hai thread có thể cùng đọc một giá trị count, cùng tăng lên một đơn vị và cùng ghi lại kết quả, khiến một lần tăng bị mất. Nếu cần bộ đếm đồng thời, hãy dùng AtomicInteger, LongAdder hoặc VarHandle atomic update như getAndAdd/compareAndSet tùy yêu cầu.

## 4. VarHandle: chọn memory semantics cho từng lần truy cập

VarHandle là một tham chiếu có kiểu mạnh tới một biến hoặc nhóm biến được xác định theo coordinate, chẳng hạn instance field, static field, array element hoặc một số vùng dữ liệu ngoài heap. API được chuẩn hóa từ Java 9 theo JEP 193.

VarHandle cung cấp các access mode khác nhau cho cùng một biến:

| Mức truy cập | Đọc | Ghi | Đặc tính chính |
|---|---|---|---|
| Plain | get | set | Không có ordering guarantee giữa các thread |
| Opaque | getOpaque | setOpaque | Có tính coherent theo cùng biến, nhưng không tạo ordering cho dữ liệu khác |
| Acquire / Release | getAcquire | setRelease | Đọc acquire và ghi release tạo ordering theo một chiều khi ghép đúng cặp |
| Volatile | getVolatile | setVolatile | Semantics như truy cập volatile; volatile actions có total order |

opaque là mức trung gian hữu ích trong một số giao thức trạng thái, nhưng không thay thế acquire/release khi cần công bố dữ liệu liên quan.

### Tạo VarHandle cho một field

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class SharedState {
    int payload;
    int ready;

    static final VarHandle READY;

    static {
        try {
            READY = MethodHandles.lookup()
                    .findVarHandle(SharedState.class, "ready", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }
}
~~~

findVarHandle(...) tạo handle cho instance field; coordinate đầu tiên khi gọi access mode sẽ là object chứa field. Với static field, dùng findStaticVarHandle(...). Các access mode được gọi theo kiểu signature-polymorphic, nên kiểu tham số và kiểu trả về tại call site phải khớp với kiểu mà handle mô tả.

VarHandle kiểm tra quyền truy cập khi được tạo. Nếu handle trỏ tới field không public, không nên chuyển nó cho code không tin cậy nếu khả năng truy cập field đó không được phép.

## 5. Acquire và release: công bố dữ liệu theo một chiều

Acquire và release cho phép đồng bộ hóa mà không cần tạo total order mạnh như volatile trên mọi thao tác.

- **Release write (setRelease):** bảo đảm các load và store xảy ra trước nó không bị sắp lại sau lần ghi này.
- **Acquire read (getAcquire):** bảo đảm các load và store xảy ra sau nó không bị sắp lại trước lần đọc này.
- Khi acquire read đọc giá trị được ghi bởi release write tương ứng trên cùng biến, các thao tác trước release được công bố cho các thao tác sau acquire.

Có thể hình dung release là điểm công bố dữ liệu và acquire là điểm tiếp nhận dữ liệu. Release chỉ đặt ranh giới ở phía trước lần ghi; acquire đặt ranh giới ở phía sau lần đọc.

### Ví dụ: producer công bố payload cho consumer

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Message {
    int payload;
    int ready;

    static final VarHandle READY;

    static {
        try {
            READY = MethodHandles.lookup()
                    .findVarHandle(Message.class, "ready", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    void publish(int value) {
        payload = value;
        READY.setRelease(this, 1);
    }

    int consume() {
        while ((int) READY.getAcquire(this) == 0) {
            Thread.onSpinWait();
        }
        return payload;
    }
}
~~~

Đây là giao thức công bố một lần:

1. Producer ghi payload.
2. Producer gọi setRelease trên field ready.
3. Consumer lặp lại getAcquire cho tới khi quan sát được trạng thái đã công bố.
4. Sau khi acquire đọc được giá trị 1 từ release write, consumer đọc payload và nhận được giá trị producer đã ghi trước release.

Trong giao thức này, payload là plain field vì việc công bố nó được bảo vệ bởi cặp release/acquire trên ready. Điều kiện quan trọng là producer phải ghi payload trước release, consumer chỉ đọc payload sau acquire thành công, và không có writer khác thay đổi payload trong lúc consumer đọc.

Thread.onSpinWait() chỉ là hint cho runtime/CPU trong vòng lặp chờ; nó không tạo memory ordering. Bảo đảm hiển thị dữ liệu đến từ cặp setRelease/getAcquire.

### So sánh với volatile

Có thể thay ready bằng volatile int rồi dùng phép gán và đọc field thông thường. Cách đó dễ hiểu và có semantics mạnh hơn. Dùng release/acquire khi giao thức chỉ cần công bố theo một chiều và người viết mã hiểu rõ các giới hạn của nó.

Acquire/release không tạo total order giữa mọi volatile-like operation trên toàn bộ chương trình. Chúng cũng không cung cấp mutual exclusion. Nếu nhiều thread cần cập nhật đồng thời một giá trị, cần một thao tác read-modify-write nguyên tử như compare-and-set hoặc một lock.

## 6. Trộn các access mode cần đặc biệt cẩn trọng

Một điểm dễ gây lỗi: **VarHandle access mode quyết định memory semantics của lần truy cập và ghi đè semantics được khai báo ở field**.

Ví dụ, nếu field được khai báo volatile, nhưng một VarHandle đọc nó bằng get(), lần đọc đó vẫn dùng plain semantics. Ngược lại, một field bình thường có thể được truy cập bằng getVolatile() để dùng volatile semantics.

~~~java
final class MixedAccess {
    volatile int state;

    static final VarHandle STATE;

    static {
        try {
            STATE = MethodHandles.lookup()
                    .findVarHandle(MixedAccess.class, "state", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    int plainRead() {
        return (int) STATE.get(this);          // Plain read
    }

    int volatileRead() {
        return (int) STATE.getVolatile(this);  // Volatile read
    }
}
~~~

Trong ví dụ này, plainRead() không được hưởng volatile ordering chỉ vì field khai báo volatile. Nếu cùng một biến được truy cập bằng nhiều mode khác nhau, phải phân tích toàn bộ giao thức theo từng access mode và JMM; không suy luận rằng modifier volatile tự động làm mọi lời gọi VarHandle trở thành volatile.

Quy tắc thực hành tốt là chọn một giao thức nhất quán cho mỗi biến chia sẻ. Nếu cần chuyển đổi giữa plain, acquire/release và volatile, hãy ghi rõ bên ghi, bên đọc, biến đồng bộ và quan hệ happens-before cần có.

## 7. Khi nào chọn từng mức?

| Nhu cầu | Lựa chọn phù hợp |
|---|---|
| Truy cập nội bộ một thread hoặc đã được lock bảo vệ | Plain access |
| Công bố trạng thái đơn giản giữa thread, cần semantics dễ hiểu | volatile hoặc getVolatile/setVolatile |
| Công bố payload một chiều, producer ghi rồi consumer đọc | setRelease + getAcquire |
| Theo dõi cùng một biến theo thứ tự coherent nhưng không cần ordering với dữ liệu khác | Opaque access, nếu giao thức chứng minh được tính đúng |
| Cập nhật bộ đếm hoặc trạng thái theo kiểu read-modify-write | AtomicInteger, AtomicLong, LongAdder hoặc VarHandle atomic update |
| Bảo vệ invariant gồm nhiều biến hoặc nhiều bước | synchronized, Lock hoặc cấu trúc concurrency cấp cao |

Đừng chọn acquire/release chỉ vì nghĩ nó nhanh hơn volatile. Mức đồng bộ yếu hơn làm tăng trách nhiệm chứng minh tính đúng của giao thức. Nếu không có lý do rõ ràng để giảm ordering, volatile hoặc lock thường dễ bảo trì hơn.

## 8. Các access mode nguyên tử không giống plain read/write

VarHandle còn có các thao tác nguyên tử cập nhật giá trị:

- compareAndSet(expected, newValue): cập nhật nếu giá trị hiện tại bằng giá trị mong đợi.
- compareAndExchange(...): tương tự CAS nhưng trả về giá trị quan sát được.
- getAndSet(...): thay thế giá trị và trả về giá trị cũ.
- getAndAdd(...): cộng vào giá trị một cách nguyên tử.
- Các biến thể Acquire, Release và Plain áp dụng memory semantics tương ứng cho thao tác cập nhật.

Ví dụ CAS dưới đây là một method của lớp `MixedAccess`, sử dụng handle `STATE` đã khai báo ở phần trên:

~~~java
int incrementAtomically() {
    while (true) {
        int current = (int) STATE.getVolatile(this);
        int next = current + 1;

        if (STATE.compareAndSet(this, current, next)) {
            return next;
        }
    }
}
~~~

Đây là một vòng lặp cập nhật nguyên tử. Nếu có thread khác thay đổi state trước khi CAS thành công, vòng lặp đọc lại giá trị mới và thử lại. Với kiểu dữ liệu số, nếu chỉ cần cộng nguyên tử, getAndAdd thường ngắn gọn hơn.

Không nhầm getAcquire với compareAndSet: acquire chỉ là một lần đọc có ordering; nó không tự cập nhật hoặc khóa biến. Tương tự, setRelease là một lần ghi có ordering; nó không bảo đảm không có writer khác ghi đè giá trị.

## 9. Các lỗi thường gặp

- **Dùng plain field làm cờ giữa hai thread:** không có visibility hoặc ordering guarantee. Dùng volatile, acquire/release hoặc cơ chế đồng bộ khác.
- **Nghĩ rằng volatile làm count++ nguyên tử:** volatile chỉ đồng bộ từng access, không làm toàn bộ read-modify-write trở thành một thao tác.
- **Dùng acquire mà không có release tương ứng:** acquire một mình không công bố dữ liệu từ thread khác.
- **Dùng release nhưng reader chỉ đọc plain:** plain read không tạo cặp acquire để nhận ordering từ release.
- **Dùng acquire/release trên hai biến khác nhau:** cặp đồng bộ cần cùng biến giao tiếp và đúng quan hệ đọc giá trị được công bố.
- **Cho rằng sleep() hoặc yield() tạo visibility:** các method này không có synchronization semantics.
- **Trộn VarHandle plain với volatile trên cùng field:** access mode ghi đè modifier của field; mixed access có thể tạo kết quả bất ngờ.
- **Cho rằng atomic read/write làm phép toán ghép trở nên atomic:** x = x + 1 vẫn gồm nhiều bước; dùng atomic update hoặc lock.
- **Dùng release/acquire để bảo vệ invariant nhiều field:** cặp này không cung cấp mutual exclusion. Cần một giao thức đồng bộ phù hợp hoặc lock.
- **Tự suy diễn hiệu năng từ tên mode:** chi phí thực tế phụ thuộc JVM, CPU và workload; đo bằng benchmark đúng cách nếu hiệu năng là yêu cầu.

## 10. Checklist thiết kế memory ordering

- [ ] Xác định biến nào được chia sẻ và thread nào đọc/ghi.
- [ ] Xác định thao tác nào là tín hiệu công bố dữ liệu.
- [ ] Vẽ quan hệ happens-before cần có giữa producer và consumer.
- [ ] Dùng plain access khi có lý do rõ ràng và không cần đồng bộ liên thread.
- [ ] Dùng volatile khi cần visibility và ordering đơn giản trên cùng biến.
- [ ] Dùng release/acquire khi giao thức một chiều đã được chứng minh và cùng biến đồng bộ được dùng ở hai phía.
- [ ] Dùng CAS hoặc atomic update cho thao tác read-modify-write.
- [ ] Không giả định volatile bảo vệ nhiều biến hoặc nhiều thao tác như một transaction.
- [ ] Không trộn access mode nếu chưa phân tích semantics của từng lần truy cập.
- [ ] Kiểm thử giao thức với nhiều thread; không dùng test chạy ổn định trên một máy làm bằng chứng duy nhất về tính đúng.

## Tài liệu tham khảo

- [Java Language Specification, Java SE 27 — Chapter 17: Threads and Locks](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html)
- [VarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html)
- [MethodHandles.Lookup — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [JEP 193 — Variable Handles](https://openjdk.org/jeps/193)
- [java.util.concurrent package — Java SE 27 API, Memory Consistency Properties](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/package-summary.html)

