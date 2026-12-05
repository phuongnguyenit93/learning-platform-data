# Tổng kết tiêu chí chọn tính năng Java 5 trong ứng dụng Java hiện đại

## 1. Mục tiêu của bài tổng kết

Java 5 đưa vào nhiều nền tảng vẫn xuất hiện trong code Java ngày nay: generics, enum, annotation, enhanced for, autoboxing, varargs, static import, covariant return types và concurrency utilities. Những tính năng này đã trở thành phần bình thường của ngôn ngữ và thư viện chuẩn.

Mục tiêu của capstone là đưa ra tiêu chí lựa chọn chúng trong một ứng dụng hiện đại. Một tính năng cũ vẫn có thể hữu ích nếu nó giải quyết đúng vấn đề, có semantics rõ ràng, tương thích runtime mục tiêu và không tạo rủi ro về bảo mật, hiệu năng hoặc vận hành.

Không nên chọn một API chỉ vì nó xuất hiện từ Java 5. Hãy bắt đầu từ yêu cầu, kiểm tra vòng đời API, so sánh với khả năng mới hơn của Java và quyết định dựa trên trade-off thực tế.

## 2. "Còn áp dụng" có nghĩa gì?

Một tính năng được xem là còn áp dụng khi đáp ứng các tiêu chí:

- Vẫn thuộc ngôn ngữ hoặc Java SE API được hỗ trợ trên runtime hiện đại.
- Có semantics ổn định và tài liệu chính thức.
- Giải quyết một nhu cầu thực tế mà ứng dụng đang có.
- Có thể triển khai an toàn, kiểm thử và vận hành.
- Không phụ thuộc implementation nội bộ hoặc provider không được kiểm soát.
- Có cách tương thích rõ ràng với JDK tối thiểu mà sản phẩm hỗ trợ.

Cần phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa |
|---|---|
| Tính năng còn tồn tại | Có trong ngôn ngữ/API và vẫn được runtime hỗ trợ |
| Tính năng phù hợp | Là lựa chọn tốt cho vấn đề cụ thể của ứng dụng |
| Tính năng đủ cho runtime mục tiêu | Có sẵn ở JDK tối thiểu hoặc được cung cấp qua dependency đã quản lý |

Một API còn tồn tại không có nghĩa nó là lựa chọn tốt nhất cho mọi trường hợp. Ví dụ, Future vẫn hữu ích cho một tác vụ nền độc lập; khi cần phối hợp nhiều bước bất đồng bộ, CompletableFuture có thể diễn đạt flow rõ hơn.

## 3. Khung ra quyết định trước khi chọn API

Với mỗi tính năng, hãy trả lời sáu câu hỏi:

1. **Bài toán:** Cần biểu diễn kiểu dữ liệu, đồng bộ, xác thực, quan sát hay tích hợp hệ thống?
2. **Semantics:** Tính năng bảo đảm điều gì, và điều gì nó không bảo đảm?
3. **Phiên bản:** API có trong JDK tối thiểu không? Có khác biệt giữa Java 5 và runtime hiện đại không?
4. **Lựa chọn khác:** Có API hiện đại hơn phù hợp hơn không?
5. **Rủi ro:** Có thể gây race condition, rò rỉ dữ liệu, resource exhaustion hoặc compatibility issue không?
6. **Vận hành:** Có metric, log, timeout, giới hạn tài nguyên và cách rollback không?

Ghi lại quyết định cho các thành phần có ảnh hưởng rộng như concurrency model, XML parser, TLS provider, Java agent và management endpoint. Với cú pháp ngôn ngữ đơn giản, code review và coding convention thường đã đủ.

## 4. Bản đồ tính năng Java 5 còn hữu ích

| Nền tảng | Dùng khi | Điều cần kiểm soát |
|---|---|---|
| Generics | Cần API và collection an toàn kiểu | Type erasure, wildcard, raw type |
| Enum | Tập giá trị hữu hạn, có tên và hành vi | Không dùng enum làm kho dữ liệu thay đổi liên tục |
| Annotation | Cần metadata cho compiler, framework hoặc tooling | Retention, target, reflection cost |
| Enhanced for | Duyệt array hoặc Iterable | Không sửa collection theo cách làm iterator invalid |
| Autoboxing | Chuyển giữa primitive và wrapper thuận tiện | Null unboxing, identity, allocation |
| Varargs | API nhận số đối số linh hoạt | Mảng được tạo, overload ambiguity, heap pollution |
| Static import | Dùng một số constant hoặc static method thường xuyên | Tránh làm mất nguồn gốc tên |
| Covariant return | Override method trả subtype cụ thể hơn | Giữ contract và substitutability |
| Concurrency utilities | Executor, Future, Lock, Atomic và concurrent collection | Lifecycle, cancellation, visibility, backpressure |

Các nền tảng này không yêu cầu code phải giữ phong cách Java 5. Có thể dùng cú pháp mới hơn của runtime mục tiêu, miễn là semantics và compatibility được hiểu rõ.

## 5. Chọn generics cho API và collection

Generics giúp compiler kiểm tra quan hệ kiểu trước khi chạy. Với collection, hãy khai báo phần tử dự kiến thay vì dùng raw type:

```java
List<Order> orders = new ArrayList<Order>();

orders.add(new Order("ORD-1001"));

Order first = orders.get(0);
```

Code trên thể hiện kiểu phần tử ở cả lúc thêm và lấy. Ở Java 7+, có thể dùng diamond operator để rút gọn vế phải; diamond không thuộc Java 5 baseline.

Dùng generic type cho repository, service và converter để biểu diễn hợp đồng:

```java
interface Repository<T, ID> {
    T findById(ID id);
    void save(T entity);
}

final class OrderRepository
        implements Repository<Order, String> {

    public Order findById(String id) {
        // Đọc order từ persistence layer.
        return null;
    }

    public void save(Order entity) {
        // Lưu order.
    }
}
```

Ví dụ bỏ phần persistence để tập trung vào type contract. Ứng dụng thực tế cần định nghĩa rõ behavior khi không tìm thấy entity, lỗi I/O và transaction boundary.

## 6. Wildcard và nguyên tắc producer/consumer

Dùng wildcard khi method chỉ cần đọc hoặc ghi theo một chiều:

```java
static <T> void copy(
        List<? extends T> source,
        List<? super T> destination) {

    for (T item : source) {
        destination.add(item);
    }
}
```

`extends` phù hợp với nguồn cung cấp giá trị; `super` phù hợp với nơi nhận giá trị. Cách này giúp method làm việc với subtype mà không phải ép kiểu.

Không dùng wildcard ở mọi nơi. Nếu API cần đọc và ghi cùng một kiểu, type parameter cụ thể thường dễ hiểu hơn. Ưu tiên chữ ký diễn tả chính xác quyền đọc/ghi của method.

## 7. Hiểu type erasure và giới hạn generics

Java generics được triển khai bằng type erasure: phần lớn thông tin type parameter bị xóa trong bytecode, kèm bridge method hoặc cast do compiler tạo khi cần.

Hệ quả thực tế:

- Không dùng `new T()` hoặc `new T[]` trực tiếp.
- Không kiểm tra `value instanceof List<String>` vì type argument không còn ở runtime theo cách đó.
- Không overload hai method chỉ khác nhau ở generic type argument đã bị erase.
- Không dùng raw type trong API mới.
- Không giả định runtime có thể phân biệt mọi parameterized type.

Nếu cần runtime type token, truyền Class object hoặc thiết kế type descriptor rõ ràng. Với generic type lồng nhau, `Class<T>` đơn giản có thể không đủ; dùng metadata abstraction của framework nếu thực sự cần.

## 8. Chọn enum cho miền giá trị hữu hạn

Enum phù hợp với tập giá trị được định nghĩa trong source và thay đổi có kiểm soát, ví dụ trạng thái đơn hàng:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    FULFILLED,
    CANCELLED
}
```

Enum có thể mang field, constructor và method; constructor enum không được gọi trực tiếp từ ứng dụng. Dùng enum thay cho chuỗi tùy ý giúp compiler phát hiện giá trị sai và hỗ trợ switch rõ ràng.

Không dùng ordinal làm mã lưu trữ hoặc protocol value ổn định. Thứ tự enum có thể đổi khi thêm hoặc sắp xếp lại hằng. Nếu cần mã ngoài hệ thống, khai báo field code tường minh và viết parser có xử lý giá trị không biết.

## 9. EnumSet và EnumMap

Khi key hoặc phần tử là enum, `EnumSet` và `EnumMap` thường là lựa chọn hiệu quả, biểu đạt ý định rõ:

```java
EnumSet<OrderStatus> terminalStates =
        EnumSet.of(
                OrderStatus.FULFILLED,
                OrderStatus.CANCELLED);

EnumMap<OrderStatus, String> descriptions =
        new EnumMap<OrderStatus, String>(OrderStatus.class);

descriptions.put(OrderStatus.CREATED, "Đã tạo");
descriptions.put(OrderStatus.PAID, "Đã thanh toán");
```

EnumSet phù hợp với tập con của một enum; EnumMap phù hợp với map có key là enum. Chúng tận dụng đặc tính miền giá trị hữu hạn thay vì cần một HashSet/HashMap tổng quát.

Nếu giá trị đến từ hệ thống ngoài và có thể phát sinh trong tương lai, đừng giả định mọi chuỗi đều map được sang enum. Xử lý unknown value theo policy tương thích.

## 10. Annotation: metadata có hợp đồng rõ ràng

Annotation phù hợp khi compiler, framework hoặc tooling cần metadata gắn với class, method, field, parameter hay loại declaration khác.

Ví dụ annotation tùy chỉnh:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Audited {
    String value();
}
```

`RUNTIME` cho phép reflection đọc annotation lúc chạy; `TYPE` giới hạn vị trí dùng annotation vào type declaration. Nếu chỉ compiler cần metadata, retention khác có thể phù hợp hơn.

Annotation không tự thực hiện validation, security check hay dependency injection. Phải có processor, framework hoặc code đọc annotation và thi hành hợp đồng đó.

## 11. Chọn retention và target theo nhu cầu

| Retention | Dữ liệu tồn tại ở đâu | Dùng khi |
|---|---|---|
| SOURCE | Chỉ trong source compilation | Công cụ kiểm tra source hoặc code generation |
| CLASS | Có trong class file nhưng không bắt buộc runtime reflection đọc | Bytecode tooling |
| RUNTIME | Có thể đọc bằng reflection | Framework/runtime cần metadata |

Chọn retention thấp nhất đáp ứng nhu cầu. Annotation RUNTIME làm metadata hiện diện lúc chạy và framework có thể phải quét/đọc nhiều class; đừng bật RUNTIME chỉ vì tiện.

Target nên giới hạn đúng declaration được phép. Annotation public là một phần API; đổi target, retention hoặc thuộc tính có thể ảnh hưởng consumer.

## 12. Enhanced for cho việc duyệt dữ liệu

Enhanced for phù hợp với array và đối tượng Iterable:

```java
for (Order order : orders) {
    process(order);
}

for (int value : values) {
    total += value;
}
```

Cú pháp làm rõ ý định duyệt từng phần tử. Khi cần index, iterator remove hoặc cập nhật vị trí cụ thể, dùng vòng lặp phù hợp với thao tác đó.

Không sửa cấu trúc collection trong enhanced for theo cách làm iterator phát hiện concurrent modification. Nếu cần xóa phần tử, dùng Iterator.remove khi collection hỗ trợ hoặc tạo collection kết quả mới.

## 13. Autoboxing: tiện lợi nhưng cần hiểu chi phí

Autoboxing/unboxing cho phép chuyển tự động giữa primitive và wrapper:

```java
Integer boxed = 42;  // Boxing
int value = boxed;   // Unboxing

List<Integer> values = new ArrayList<Integer>();
values.add(10);
int first = values.get(0);
```

Collection generic không lưu primitive trực tiếp, nên wrapper là cần thiết với List<Integer>. Tuy nhiên, trong vòng lặp số lượng lớn, boxing/unboxing có thể tạo chi phí CPU và allocation.

Khi xử lý dữ liệu số lớn hoặc hot path, cân nhắc primitive array, primitive-oriented collection phù hợp hoặc thiết kế giảm chuyển đổi. Đo bằng profiler trước khi tối ưu.

## 14. Tránh null unboxing và so sánh wrapper bằng giá trị

Unboxing wrapper null ném NullPointerException:

```java
Integer optionalCount = null;

// Ném NullPointerException khi unbox.
int count = optionalCount;
```

Kiểm tra null trước khi unbox hoặc biểu diễn trường hợp vắng mặt bằng abstraction phù hợp. Trên Java 8+, Optional có thể dùng ở một số API return boundary; không cần biến mọi field thành Optional.

Không so sánh hai wrapper số bằng toán tử == để kiểm tra giá trị. == kiểm tra identity của object; dùng equals hoặc chuyển sang primitive sau khi đã xử lý null.

Không dựa vào cache wrapper để suy luận identity. Cache là chi tiết implementation/contract giới hạn, không phải cách so sánh giá trị.

## 15. Varargs cho API có số đối số linh hoạt

Varargs giúp method nhận không hoặc nhiều đối số cùng kiểu:

```java
static int sum(int... values) {
    int total = 0;

    for (int value : values) {
        total += value;
    }

    return total;
}

int a = sum();
int b = sum(2, 3, 5);
int c = sum(new int[] { 1, 2, 3 });
```

Bên trong method, tham số varargs được xử lý như một array. Đây là tiện ích cho API như logging, formatting hoặc helper có số đối số nhỏ.

Không dùng varargs khi dữ liệu vốn đã là collection hoặc stream, hoặc khi số lượng đối số có giới hạn cấu trúc rõ ràng. Overload giữa varargs và các chữ ký khác có thể gây ambiguity; cần kiểm tra lời gọi với null và array.

## 16. Varargs generic và heap pollution

Generic varargs có thể tạo heap pollution do array runtime không giữ đầy đủ generic type information. Với method an toàn, annotation `@SafeVarargs` có thể diễn đạt cam kết cho compiler; annotation này được bổ sung từ Java 7.

Không gắn @SafeVarargs chỉ để dập warning. Method phải không ghi phần tử sai kiểu vào array varargs, không để lộ array không an toàn và không tạo alias có thể bị sửa theo kiểu vi phạm type safety.

Trên Java hiện đại, phạm vi method được phép dùng @SafeVarargs phụ thuộc phiên bản ngôn ngữ; kiểm tra compiler target và JDK mục tiêu. Với API mới, cân nhắc List<T> nếu cần generic container thay cho varargs array.

## 17. Static import và covariant return

Static import hữu ích khi một nhóm constant hoặc static method được dùng thường xuyên và nguồn gốc vẫn rõ. Không import hàng loạt tên chung như MAX_VALUE hoặc valueOf từ nhiều class khiến code khó đọc.

Covariant return cho phép override method trả về subtype của kiểu trả về method cha:

```java
class AnimalFactory {
    Animal create() {
        return new Animal();
    }
}

class DogFactory extends AnimalFactory {
    @Override
    Dog create() {
        return new Dog();
    }
}
```

Người gọi DogFactory có thể nhận Dog mà không cần cast. Dùng khi subtype thực sự đáp ứng contract của kiểu cha; không thu hẹp behavior theo cách phá vỡ substitutability.

## 18. Collections Framework: chọn cấu trúc theo thao tác

Không có một collection tối ưu cho mọi workload:

| Cấu trúc | Dùng khi | Cần lưu ý |
|---|---|---|
| ArrayList | Truy cập theo index, duyệt tuần tự, append thường xuyên | Chèn/xóa giữa danh sách có thể tốn chi phí |
| HashMap | Tra cứu theo key, không cần thứ tự duyệt | hashCode/equals phải đúng |
| LinkedHashMap | Cần thứ tự insertion/access theo contract | Tốn thêm metadata |
| TreeMap | Cần thứ tự theo comparator/natural ordering | Thao tác thường O(log n) |
| EnumMap | Key là enum | Chỉ dùng miền enum |
| EnumSet | Tập con các enum | Chỉ dùng phần tử enum |
| ArrayDeque | Queue/deque trong bộ nhớ | Không phải concurrent collection |
| ConcurrentHashMap | Truy cập map đồng thời | Atomic theo operation; không biến nhiều thao tác thành transaction |
| BlockingQueue | Producer-consumer có backpressure/blocking | Chọn capacity và shutdown policy |

Chọn theo access pattern, kích thước, tính đồng thời, ordering và memory footprint. Không đổi collection chỉ dựa vào Big-O; benchmark với dữ liệu và workload đại diện.

## 19. Bất biến và collection không thay đổi

Collection không hỗ trợ mutation có thể giảm rủi ro khi chia sẻ dữ liệu. Trên JDK hiện đại, factory như `List.of`, `Set.of`, `Map.of` được bổ sung từ Java 9; `copyOf` có từ Java 10.

Cần phân biệt:

- Unmodifiable view có thể phản ánh thay đổi của collection nền.
- Immutable collection không cho phép thay đổi cấu trúc qua reference được cung cấp.
- Bất biến sâu còn phụ thuộc phần tử bên trong có mutable hay không.

Không gọi một collection là immutable chỉ vì reference được khai báo final. Final bảo vệ việc gán lại reference, không làm object graph tự động bất biến.

## 20. ExecutorService và Callable/Future vẫn là nền tảng

Java 5 đưa vào concurrency utilities, gồm `ExecutorService`, `Callable` và `Future`. Chúng vẫn phù hợp cho tác vụ nền, giới hạn số worker, quản lý lifecycle và lấy kết quả.

Ví dụ submit tác vụ có kết quả:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

Callable<OrderResult> task = new Callable<OrderResult>() {
    public OrderResult call() throws Exception {
        return processOrder(order);
    }
};

Future<OrderResult> future = executor.submit(task);
```

`Future.get()` chờ kết quả; có overload timeout. Future cũng hỗ trợ cancellation và kiểm tra trạng thái. Đừng gọi get ngay sau submit trong cùng luồng nếu mục tiêu là chạy bất đồng bộ, vì như vậy caller lại chờ ngay.

## 21. Quản lý executor và backpressure

Executor phải có lifecycle rõ ràng:

```java
executor.shutdown();

try {
    if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
        executor.shutdownNow();

        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            System.err.println("Executor did not terminate");
        }
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

Đoạn code cần import java.util.concurrent.* và phải chạy trong component sở hữu executor. Không để mỗi request tạo một thread pool mới.

`Executors.newFixedThreadPool` dùng hàng đợi không giới hạn. Với service chịu tải, cân nhắc ThreadPoolExecutor có queue bounded, rejection policy, timeout và metric rõ ràng. Backpressure phải là quyết định thiết kế, không dựa vào hy vọng queue không đầy.

## 22. Future, CompletableFuture và virtual threads

Future vẫn phù hợp khi cần submit một task và nhận kết quả hoặc cancel task. Trên Java 8+, CompletableFuture phù hợp hơn cho composition, chaining và kết hợp nhiều kết quả bất đồng bộ.

Virtual threads được chuẩn hóa từ Java 21. Với workload blocking nhiều I/O, thread-per-task bằng virtual threads có thể đơn giản hóa code mà không cần pool platform thread lớn. Với CPU-bound work, vẫn cần giới hạn concurrency theo số CPU và năng lực hệ thống.

Không coi virtual thread là lý do bỏ ExecutorService. ExecutorService vẫn là abstraction quản lý task; lựa chọn executor và thread factory phụ thuộc workload và JDK tối thiểu. Không pool virtual threads như cách pool platform threads truyền thống; giới hạn tài nguyên ở semaphore, connection pool hoặc service quota phù hợp.

## 23. synchronized, Lock và Condition

`synchronized` là lựa chọn đơn giản cho critical section gắn với monitor. `Lock` hữu ích khi cần tryLock, timed lock, interruptible acquisition hoặc nhiều condition.

Ví dụ dùng ReentrantLock:

```java
private final Lock lock = new ReentrantLock();
private int balance;

public void deposit(int amount) {
    lock.lock();
    try {
        balance += amount;
    } finally {
        lock.unlock();
    }
}
```

Luôn unlock trong finally. Nếu không có nhu cầu đặc biệt, synchronized thường dễ đọc và ít lỗi hơn. Không dùng Lock chỉ vì nó có nhiều method hơn.

## 24. Chọn tryLock, timeout và Condition

`tryLock` hữu ích khi không muốn chờ vô hạn hoặc cần phối hợp nhiều lock:

```java
if (lock.tryLock()) {
    try {
        updateState();
    } finally {
        lock.unlock();
    }
} else {
    recordContention();
}
```

Overload timed tryLock có thể ném InterruptedException. Khi xử lý interruption, không nuốt tín hiệu; nếu không thể truyền exception lên, khôi phục interrupt status theo contract.

Condition dùng để chờ một predicate trên state được bảo vệ bởi lock. Luôn kiểm tra predicate trong vòng lặp vì thread có thể thức dậy mà điều kiện vẫn chưa đúng.

## 25. Atomic variables và compare-and-set

Atomic classes phù hợp với một biến trạng thái đơn lẻ cần cập nhật thread-safe mà không dùng monitor:

```java
AtomicLong processed = new AtomicLong();

long current = processed.incrementAndGet();

boolean changed = processed.compareAndSet(
        expectedValue,
        newValue);
```

CAS chỉ cập nhật nếu giá trị hiện tại khớp expected value. Vòng lặp CAS cần tránh retry không giới hạn khi contention cao và phải hiểu memory semantics của atomic operation.

Không dùng nhiều atomic field rời rạc để bảo vệ một invariant nhiều biến. Nếu cần cập nhật nhất quán nhiều field, dùng lock hoặc immutable state được thay thế atomically.

## 26. AtomicLong hay LongAdder?

`AtomicLong` phù hợp khi cần một giá trị đơn có semantics cập nhật và đọc nhất quán theo atomic operation. `LongAdder` được bổ sung từ Java 8, phù hợp với counter cập nhật thường xuyên từ nhiều thread khi throughput quan trọng hơn việc đọc một giá trị tức thời tuyệt đối.

| Nhu cầu | Lựa chọn |
|---|---|
| Sequence number hoặc state transition đơn | AtomicLong |
| Counter telemetry có nhiều writer | LongAdder |
| Nhiều field phải thay đổi như một transaction | Lock hoặc immutable aggregate |
| Dữ liệu phức tạp cần invariant | Thiết kế đồng bộ hóa rõ ràng |

Không thay AtomicLong bằng LongAdder nếu code phụ thuộc vào compareAndSet hoặc sequence không trùng. LongAdder tối ưu contention counter, không phải primitive thay thế tổng quát cho mọi atomic state.

## 27. Java Memory Model: visibility và happens-before

Java Memory Model định nghĩa quan hệ giữa thao tác trên bộ nhớ trong các thread. Vấn đề không chỉ là hai thread cùng ghi một biến; còn là thread đọc có nhìn thấy dữ liệu và thứ tự thao tác đúng hay không.

Các quan hệ happens-before quan trọng:

- Unlock monitor happens-before lần lock tiếp theo trên cùng monitor.
- Ghi volatile happens-before lần đọc volatile tương ứng sau đó.
- Khởi chạy thread happens-before các thao tác trong thread mới.
- Hoàn tất task và lấy kết quả qua Future có memory consistency effect theo contract API.
- Nếu constructor hoàn tất mà không để `this` thoát ra ngoài, JMM cung cấp initialization safety đặc biệt cho final field; điều này không bảo vệ các mutation xảy ra sau constructor.

Không dùng sleep hoặc yield để tạo quan hệ visibility. Chúng không thay thế synchronization.

## 28. volatile không thay thế atomic compound operation

Volatile bảo đảm visibility và ordering theo JMM cho thao tác đọc/ghi biến volatile. Nó không làm một chuỗi read-modify-write trở thành atomic.

```java
private volatile boolean running = true;

public void stop() {
    running = false;
}

public void runLoop() {
    while (running) {
        doWork();
    }
}
```

Ví dụ phù hợp vì state là một flag đơn. Nếu nhiều thread cùng chạy count++ trên cùng biến, volatile không ngăn lost update; dùng AtomicInteger/AtomicLong hoặc lock.

Khi publish object qua volatile reference, thread đọc thấy reference mới cùng các thao tác ghi xảy ra trước lần publish theo quy tắc happens-before. Tuy nhiên, các mutation sau đó của object vẫn cần đồng bộ hóa riêng.

## 29. Safe publication và immutable state

Một object nên được khởi tạo hoàn chỉnh trước khi chia sẻ cho thread khác. Các cách phổ biến gồm:

- Lưu reference vào volatile field.
- Publish dưới synchronized/lock rồi đọc dưới cùng cơ chế.
- Đưa object qua concurrent collection hoặc blocking queue có memory consistency guarantee.
- Khởi tạo trong static initialization.
- Trả kết quả qua Future theo contract.

Dùng final field cho state không thay đổi sau constructor. Tránh để `this` thoát khỏi constructor trước khi object được khởi tạo xong. Final-field semantics không thay thế safe publication cho reference hoặc synchronization đối với mutable state.

Immutable object giảm nhu cầu đồng bộ sau khi publish. Nhưng immutable object phải thật sự không để lộ mutable collection/array nội bộ; defensive copy ở biên API khi cần.

## 30. Concurrent collections và BlockingQueue

ConcurrentHashMap phù hợp cho map có nhiều thread đọc/ghi. BlockingQueue phù hợp với pipeline producer-consumer:

```java
BlockingQueue<Order> queue =
        new ArrayBlockingQueue<Order>(500);

// Producer: chờ khi queue đầy hoặc dùng offer với timeout.
boolean accepted = queue.offer(
        order, 100, TimeUnit.MILLISECONDS);

// Consumer:
Order next = queue.poll(100, TimeUnit.MILLISECONDS);
if (next != null) {
    processOrder(next);
}
```

Queue bounded tạo giới hạn bộ nhớ và tín hiệu backpressure. Cần định nghĩa hành vi khi queue đầy: block, reject, retry có giới hạn hoặc trả lỗi cho caller.

Không dùng collection concurrent để giả định toàn bộ chuỗi nhiều thao tác là atomic. Nếu cần invariant qua nhiều key hoặc nhiều collection, thiết kế transaction/lock ở tầng nghiệp vụ.

## 31. Chọn API tiện ích theo ngữ cảnh

Một số API gắn với Java 5 vẫn có chỗ dùng:

| API | Dùng khi | Lưu ý |
|---|---|---|
| StringBuilder | Ghép chuỗi nhiều bước trong một thread | String immutable vẫn phù hợp cho giá trị kết quả |
| Formatter/printf | Format có kiểm soát locale và format specifier | Tránh format không tin cậy hoặc sai conversion |
| Scanner | Parse token/primitive từ input đơn giản | Tokenization và delimiter có thể gây bất ngờ; không phải lựa chọn mặc định cho high-throughput parsing |
| BigDecimal | Tiền tệ và decimal cần độ chính xác | Dùng constructor từ String; định nghĩa scale/rounding |
| UUID | Identifier phân tán | Chọn version/strategy theo nhu cầu uniqueness và privacy |
| ProcessBuilder | Chạy tiến trình ngoài | Truyền argument tách biệt, kiểm soát executable, output và timeout |
| XPath/JAXP | Truy vấn và kiểm tra XML | Cấu hình parser an toàn và kiểm soát external resource |
| SSLEngine | TLS trên transport do ứng dụng quản lý | Ứng dụng tự điều phối buffer, handshake và I/O |
| SASL | Xác thực theo protocol bằng mechanism provider | Mechanism availability và credential policy phụ thuộc provider |
| ThreadMXBean | Quan sát platform threads của JVM | Không bao gồm virtual threads |
| Instrumentation/premain | Instrument class từ startup | Bytecode transform cần kiểm soát tương thích và overhead |

Không cần dùng tất cả trong một service. Chọn API theo điểm tích hợp thực tế, tránh kéo thêm complexity nếu JDK/framework đã cung cấp abstraction phù hợp.

## 32. XML, process và TLS cần policy riêng

Các API chuẩn không tự động làm ứng dụng an toàn:

- XML parser/SchemaFactory cần secure processing, giới hạn external DTD/schema access và resolver allowlist.
- ProcessBuilder cần truyền executable và argument thành từng phần tử; tránh ghép input không tin cậy thành command string cho shell.
- TLS cần truststore, hostname verification, protocol/cipher policy và xử lý close_notify.
- SASL cần allowlist mechanism, kiểm tra QOP, callback credential an toàn và authorization riêng.
- Java agent cần xác minh nguồn JAR, dependency, capability và quyền thay đổi startup arguments.

Với các API này, security review là một phần của tiêu chí chọn lựa. Không chỉ kiểm tra "chạy được"; phải xác minh dữ liệu đầu vào, danh tính peer, giới hạn tài nguyên và behavior khi thất bại.

## 33. Quản lý phiên bản và compatibility

Khi module học nền tảng từ Java 5 nhưng ứng dụng chạy trên JDK mới, phải phân biệt API gốc và tính năng được bổ sung về sau:

| Tính năng | Mốc phiên bản |
|---|---|
| Generics, enum, annotation, enhanced for, boxing, varargs, static import, covariant returns | Java 5 |
| ExecutorService, Callable/Future, Lock, atomic variables, concurrent collections, JMM formalization | Java 5 |
| Retransform classes và monitor/synchronizer detail trong ThreadMXBean | Java 6 |
| try-with-resources, diamond operator, @SafeVarargs | Java 7 |
| Lambda, streams, CompletableFuture, java.time, LongAdder | Java 8 |
| Module system, List.of/Set.of/Map.of, ALPN API, NEED_UNWRAP_AGAIN | Java 9 |
| ThreadMXBean dumpAllThreads overload có maxDepth | Java 10 |
| TLS 1.3 trong JDK | JDK 11 |
| Virtual threads chuẩn hóa | Java 21 |

Bảng này chỉ nêu các mốc liên quan đến ví dụ trong bài, không phải lịch sử đầy đủ của Java. Kiểm tra Javadoc của đúng JDK target trước khi dùng API bổ sung sau Java 5.

## 34. Kiến trúc capstone: xử lý đơn hàng bất đồng bộ

Giả sử service nhận đơn hàng, kiểm tra dữ liệu, xử lý thanh toán và cập nhật trạng thái. Một thiết kế hợp lý có thể dùng:

- Generic repository để giữ type contract.
- Enum để biểu diễn trạng thái hữu hạn.
- Annotation cho metadata validation/audit được framework đọc.
- Collection phù hợp để lưu dữ liệu theo access pattern.
- ExecutorService và Callable/Future để xử lý task độc lập.
- Atomic counter cho metric đơn giản; lock cho invariant nhiều field.
- BlockingQueue nếu cần pipeline producer-consumer.
- JMM và safe publication để chia sẻ kết quả giữa thread.
- BigDecimal cho tiền; UUID cho identifier nếu yêu cầu phù hợp.
- TLS và SASL theo protocol nếu service cần bảo vệ kết nối/xác thực.

Mỗi thành phần có trách nhiệm riêng. Không để annotation tự quyết định authorization; không dùng AtomicLong để bảo vệ nhiều field; không dùng ThreadMXBean làm queue metric; không dùng TLS thay cho business authorization.

## 35. Mô hình dữ liệu có kiểu

Ví dụ model tối giản tương thích cú pháp Java 5. Đặt enum và class public trong hai file source riêng theo quy tắc top-level type của Java.

```java
// OrderStatus.java
public enum OrderStatus {
    RECEIVED,
    VALIDATED,
    PROCESSING,
    COMPLETED,
    REJECTED
}
```

```java
// Order.java
import java.math.BigDecimal;

public final class Order {
    private final String id;
    private final BigDecimal amount;
    private final OrderStatus status;

    public Order(String id, BigDecimal amount, OrderStatus status) {
        if (id == null || amount == null || status == null) {
            throw new IllegalArgumentException("Required value is missing");
        }

        this.id = id;
        this.amount = amount;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public OrderStatus getStatus() {
        return status;
    }
}
```

Đây là model immutable tối giản. Cần bổ sung validation về amount/scale theo domain thực tế. Nếu status thay đổi trong vòng đời xử lý, tạo object state mới hoặc quản lý transition trong aggregate/service có đồng bộ hóa phù hợp.

## 36. Generic repository và service contract

Repository generic giữ hợp đồng dữ liệu nhất quán:

```java
public interface Repository<T, ID> {
    T findById(ID id);
    void save(T value);
}

public interface OrderProcessor {
    OrderResult process(Order order) throws Exception;
}
```

Contract phải mô tả behavior khi không tìm thấy order, duplicate ID, lỗi persistence và transaction. Generic type không tự cung cấp transaction, validation hoặc authorization.

## 37. Gửi công việc vào executor có giới hạn

Ví dụ dùng ThreadPoolExecutor với queue bounded:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class OrderSubmissionService {
    private final ThreadPoolExecutor executor =
            new ThreadPoolExecutor(
                    4,
                    8,
                    60,
                    TimeUnit.SECONDS,
                    new ArrayBlockingQueue<Runnable>(200),
                    new ThreadPoolExecutor.CallerRunsPolicy());

    public Future<OrderResult> submit(
            final Order order,
            final OrderProcessor processor) {

        return executor.submit(new Callable<OrderResult>() {
            public OrderResult call() throws Exception {
                return processor.process(order);
            }
        });
    }

    public void shutdown() {
        executor.shutdown();
    }
}
```

Ví dụ thể hiện bounded queue và task có kết quả. Trong service thật, chọn rejection policy theo SLA; CallerRunsPolicy có thể tạo backpressure nhưng cũng làm thread gọi submit phải xử lý task, ảnh hưởng latency của request.

Không dùng một executor toàn cục không có shutdown owner. Component khởi tạo executor phải quản lý đóng, timeout, interruption và metric.

## 38. Xử lý Future và cancellation

Caller có thể chờ kết quả với timeout:

```java
try {
    OrderResult result = future.get(2, TimeUnit.SECONDS);
    handleResult(result);
} catch (TimeoutException e) {
    future.cancel(true);
    handleTimeout();
} catch (ExecutionException e) {
    handleFailure(e.getCause());
} catch (InterruptedException e) {
    future.cancel(true);
    Thread.currentThread().interrupt();
}
```

Cancellation với tham số true yêu cầu interrupt task đang chạy; task phải hợp tác với interruption. Không phải mọi I/O hoặc thư viện đều dừng ngay khi interrupt.

Timeout ở Future không tự hủy tài nguyên downstream. Cần truyền deadline/cancellation tới database, HTTP client hoặc dependency khác nếu chúng hỗ trợ.

## 39. Bảo vệ invariant và counter

Một counter telemetry độc lập có thể dùng AtomicLong:

```java
private final AtomicLong completedCount = new AtomicLong();

public void recordCompleted() {
    completedCount.incrementAndGet();
}
```

Nếu cần cập nhật đồng thời status, amount, timestamp và audit record như một đơn vị nghiệp vụ, hãy dùng transaction hoặc lock/aggregate phù hợp. Nhiều atomic field không tạo thành một transaction.

Với counter có contention cao và chỉ cần đọc tổng gần nhất, LongAdder trên Java 8+ có thể tăng throughput. Lựa chọn phụ thuộc semantics đọc và workload.

## 40. Đặt giới hạn và quan sát hệ thống

Capstone cần quan sát được cả business flow lẫn runtime:

- Queue depth, rejected task, active worker và completed task.
- Latency theo từng bước và timeout downstream.
- Số lỗi validation, payment failure và retry.
- Thread state/stack khi chẩn đoán platform thread.
- JFR và jcmd khi cần quan sát virtual threads trên JDK hỗ trợ.
- TLS protocol/cipher và SASL mechanism/QOP đã thương lượng, không log credential.
- Agent instrumentation nếu có lý do và đã đo overhead.

Không thu thập dữ liệu nhạy cảm chỉ vì API cho phép. Đặt quyền truy cập, retention, sampling và giới hạn output cho diagnostic data.

## 41. Quy trình chọn và review tính năng

Một quyết định tốt nên được review theo trình tự:

1. Mô tả vấn đề và yêu cầu đo được.
2. Chọn abstraction nhỏ nhất đủ đáp ứng.
3. Xác định JDK baseline và API version.
4. Nêu rõ thread safety, lifecycle và error behavior.
5. Đặt timeout, giới hạn queue/buffer và backpressure.
6. Kiểm tra bảo mật và quyền truy cập.
7. Viết test cho semantics và failure path.
8. Đo hiệu năng trên workload đại diện.
9. Ghi lại trade-off và điều kiện cần xem xét lại.

Không tối ưu sớm chỉ vì một API có vẻ hiện đại. Cũng không giữ cách làm cũ nếu nó không đáp ứng concurrency, security hoặc maintainability của hệ thống.

## 42. Những quyết định cần tránh

| Quyết định | Vấn đề | Cách lựa chọn tốt hơn |
|---|---|---|
| Dùng raw collection để giảm code | Mất type safety | Khai báo generic type |
| Dùng enum ordinal làm dữ liệu bền vững | Thay đổi thứ tự làm sai dữ liệu | Dùng code tường minh |
| Dùng annotation mà không có consumer | Metadata không tạo behavior | Xác định processor/framework đọc annotation |
| Unbox wrapper có thể null | NullPointerException | Validate null trước khi unbox |
| Dùng varargs cho payload lớn | Array allocation và API khó giới hạn | Collection hoặc streaming API |
| Dùng static import tràn lan | Khó biết nguồn symbol | Import có chọn lọc |
| Dùng fixed thread pool với queue không giới hạn cho tải không kiểm soát | Backlog và memory growth | Queue bounded, rejection/backpressure |
| Dùng synchronized/Lock không có timeout trong đường có thể deadlock | Thread chờ vô hạn | Thứ tự lock, timeout, cancellation và recovery |
| Dùng volatile cho count++ | Lost update | Atomic hoặc lock |
| Dùng nhiều atomic để bảo vệ invariant chung | Trạng thái có thể lệch nhau | Lock hoặc aggregate immutable |
| Chia sẻ mutable object không safe publication | Race và visibility bug | Happens-before và ownership rõ |
| Dùng ThreadMXBean để đếm virtual threads | Số liệu thiếu | JFR/jcmd và metric ứng dụng |
| Cho XML/process/TLS dùng cấu hình mặc định mà không review | External access, command injection hoặc xác thực yếu | Security policy theo từng API |
| Bật agent trên mọi class không đo overhead | Startup/latency tăng | Filter, sampling và benchmark |

## 43. Bộ kiểm thử cho capstone

Kiểm thử cần bao gồm cả hành vi bình thường và failure path:

### Type và model

- Generic repository từ chối kiểu không tương thích ở compile time.
- Enum parser xử lý unknown value.
- Immutable model không để lộ mutable state.
- Annotation được đọc đúng theo retention/target.

### Concurrency

- Nhiều task chạy đồng thời không làm sai invariant.
- Queue đầy tạo hành vi rejection/backpressure đúng policy.
- Future timeout và cancellation được xử lý.
- Interrupt không bị nuốt.
- Atomic counter và aggregate state có semantics khác nhau được kiểm chứng.
- Shutdown executor không làm mất tài nguyên ngoài dự kiến.

### Security và operations

- XML external access bị giới hạn.
- ProcessBuilder không ghép input không tin cậy thành command.
- TLS kiểm tra trust chain và hostname.
- SASL chỉ cho phép mechanism/QOP theo policy.
- Diagnostic endpoint yêu cầu quyền.
- Agent JAR được xác minh và rollback được.

### Performance

- Đo throughput, p95/p99 latency, allocation và queue depth.
- So sánh cấu hình concurrency với workload thực.
- Đo overhead instrumentation và diagnostic sampling.
- Kiểm tra memory growth khi downstream chậm.

Không chỉ test happy path. Các lỗi thường xuất hiện khi queue đầy, downstream chậm, credential hết hạn, thread bị interrupt hoặc JVM shutdown.

## 44. Bài tập capstone

**Bối cảnh:** Xây một dịch vụ xử lý đơn hàng nhận request đồng thời, xác thực người gọi, lưu trạng thái và phát kết quả.

### Phần A — Thiết kế type model

1. Dùng generics cho repository và processor contract.
2. Dùng enum cho trạng thái có miền giá trị hữu hạn.
3. Dùng annotation cho metadata được framework/tooling tiêu thụ.
4. Dùng immutable object hoặc ownership rõ cho dữ liệu chia sẻ.
5. Giải thích vì sao không dùng raw type và enum ordinal.

### Phần B — Chọn collection

1. Chọn Map cho lookup theo ID.
2. Chọn concurrent collection khi có nhiều thread truy cập.
3. Chọn BlockingQueue nếu tách producer-consumer.
4. Đặt queue capacity và hành vi khi đầy.
5. Nêu rõ các thao tác nào cần transaction/lock.

### Phần C — Xây concurrency model

1. Dùng ExecutorService và Callable/Future cho task độc lập.
2. Chọn queue bounded và rejection policy.
3. Dùng Lock/Condition khi cần semantics rõ.
4. Dùng AtomicLong cho counter độc lập.
5. Chứng minh visibility và safe publication theo JMM.

### Phần D — Bảo vệ kết nối

1. Chọn TLS và hostname verification.
2. Chọn SASL mechanism phù hợp identity provider.
3. Tách authentication khỏi authorization.
4. Đặt timeout, retry và giới hạn message.
5. Không log secret hoặc token.

### Phần E — Quan sát và vận hành

1. Thu metric queue, executor và business flow.
2. Dùng ThreadMXBean để điều tra platform thread.
3. Dùng JFR/jcmd khi workload có virtual thread.
4. Chỉ triển khai Java agent khi có mục tiêu instrumentation rõ.
5. Đo overhead, bảo vệ diagnostic data và chuẩn bị rollback.

**Sản phẩm cần nộp:** sơ đồ kiến trúc, bảng quyết định API, code mẫu model/repository/processor, concurrency policy, security policy, test plan và ghi chú JDK baseline.

## 45. Checklist quyết định cho code review

- [ ] Tính năng giải quyết yêu cầu cụ thể đã được mô tả.
- [ ] API còn được hỗ trợ và có trong JDK baseline.
- [ ] Phiên bản bổ sung sau Java 5 được ghi rõ.
- [ ] Generics và enum biểu diễn đúng domain.
- [ ] Annotation có consumer và retention/target phù hợp.
- [ ] Autoboxing không tạo null hazard hoặc overhead không cần thiết.
- [ ] Varargs có giới hạn và không tạo heap pollution.
- [ ] Collection phù hợp access pattern và concurrency.
- [ ] Executor có owner, shutdown, queue limit và rejection policy.
- [ ] Future cancellation/timeout/interruption được xử lý.
- [ ] Lock/atomic/JMM bảo vệ đúng invariant.
- [ ] Dữ liệu được safe-publish và immutable khi có thể.
- [ ] Security policy bao phủ XML, process, TLS, SASL và agent nếu được dùng.
- [ ] Monitoring không bị nhầm phạm vi platform/virtual threads.
- [ ] Có test failure path, performance measurement và rollback plan.

## 46. Ghi nhớ trọng tâm

- Java 5 đưa vào nhiều nền tảng vẫn là phần cốt lõi của Java hiện đại: generics, enum, annotation, enhanced for, boxing, varargs và concurrency utilities.
- Chọn tính năng theo bài toán, semantics, JDK baseline, khả năng bảo mật, hiệu năng và vận hành.
- Generics giúp type safety; enum biểu diễn miền hữu hạn; annotation chỉ có tác dụng khi compiler/tool/framework tiêu thụ.
- Autoboxing có thể tạo null hazard; varargs tạo array và cần lưu ý generic heap pollution.
- Collection phải được chọn theo access pattern, ordering và concurrency semantics.
- ExecutorService, Callable/Future, Lock, Atomic và JMM vẫn hữu ích; CompletableFuture và virtual threads bổ sung cách tổ chức task trên JDK mới.
- Volatile cung cấp visibility/ordering, không làm compound operation atomic.
- Atomic primitive phù hợp cho state độc lập; invariant nhiều field cần lock hoặc aggregate có thiết kế.
- ThreadMXBean không bao gồm virtual threads; dùng JFR/jcmd và metric tầng ứng dụng khi cần.
- Các API XML, process, TLS, SASL và instrumentation vẫn có giá trị trong trường hợp phù hợp nhưng cần policy bảo mật và provider/runtime rõ ràng.
- Phân biệt API Java 5 với các bổ sung Java 6, 7, 8, 9, 10, 11 và 21.
- Mọi lựa chọn quan trọng cần có test failure path, metric, giới hạn tài nguyên và cách rollback.

### Tài liệu tham khảo chuẩn

- [Java Language Specification — Java SE 25](https://docs.oracle.com/javase/specs/jls/se25/html/index.html)
- [Java SE API — java.util.concurrent](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html)
- [Java SE API — java.util.concurrent.atomic](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/package-summary.html)
- [Java SE API — java.util.concurrent.locks](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/package-summary.html)
- [Java SE API — Collections Framework](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/package-summary.html)
- [Java SE API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [Java SE API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE API — SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html)
- [Java SE API — SASL](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/package-summary.html)
- [Java SE API — SchemaFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/validation/SchemaFactory.html)
- [Java SE API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html)
