# Phân biệt nguồn gốc Java 5 với API được bổ sung ở phiên bản sau

## 1. Vì sao cần phân biệt?

Java 5 (J2SE 5.0, còn được gọi là JDK 1.5, phát hành năm 2004) đặt nền móng cho nhiều cách viết Java vẫn được sử dụng hằng ngày: **generics, enum, annotation, enhanced for, autoboxing/unboxing, varargs và static import**. Cùng thời điểm, thư viện chuẩn bổ sung các thành phần quan trọng của **Collections Framework** và **`java.util.concurrent`**, gồm `Executor`, `Future`, `Lock` và các lớp atomic. Bản đặc tả **Java Memory Model** cũng được sửa đổi đáng kể trong Java 5.

Tuy nhiên, đoạn mã chạy trên JDK hiện đại có thể kết hợp thành phần của nhiều đời Java. Chẳng hạn, `List<String>` mang generics từ Java 5 nhưng `List.of(...)` chỉ xuất hiện ở Java 9. Nhầm hai nguồn gốc này dẫn tới nhận định sai về khả năng tương thích khi đọc code, phỏng vấn, nâng cấp hệ thống hoặc xác định mức Java tối thiểu của thư viện.

**Mục tiêu:** Sau bài học, bạn có thể nhận ra tính năng nào thực sự bắt đầu từ Java 5, tính năng nào được bổ sung sau đó, và chọn cách sử dụng phù hợp trên Java hiện đại. Các API cũ chỉ xuất hiện khi cần làm rõ mốc lịch sử; trọng tâm là những kiến thức vẫn có giá trị sử dụng.

### Ba lớp cần phân biệt

| Lớp | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Cú pháp và quy tắc ngôn ngữ** | `javac` bắt đầu hiểu cú pháp này từ phiên bản nào? | `enum` và `for (T x : items)`: Java 5; lambda `x -> x + 1`: Java 8 |
| **Kiểu hoặc lớp trong thư viện chuẩn** | Lớp/giao diện có mặt từ phiên bản nào? | `Future`: Java 5; `CompletableFuture`: Java 8 |
| **Phương thức bổ sung vào kiểu đã có** | Kiểu có thể rất cũ, nhưng phương thức này được thêm khi nào? | `Map` có trước Java 5; `Map.computeIfAbsent`: Java 8; `List.of`: Java 9 |

**Nguyên tắc kiểm chứng:** Tra API Javadoc chính thức, xem mục **`Since: 1.5`** ở lớp hoặc **`Since: 1.8`** ở chính phương thức. `Since: 1.5` tương ứng Java 5, `1.6` là Java 6, `1.7` là Java 7, `1.8` là Java 8. Không suy ra phiên bản của một phương thức chỉ từ tuổi đời của lớp chứa nó. Đối với cú pháp, tra lịch sử thay đổi của ngôn ngữ/JLS thay vì tra Javadoc.

## 2. Chính xác những gì thuộc ngôn ngữ Java 5?

| Tính năng từ Java 5 | Ví dụ ngắn | Giá trị trong Java hiện đại và ranh giới với phiên bản sau |
| --- | --- | --- |
| **Generics** | `List<String> names`, `class Box<T>`, `List<? extends Number>` | Kiểm tra kiểu ở thời điểm biên dịch, làm API rõ ràng; **diamond `<>`** khi tạo object chỉ có từ Java 7. |
| **Enhanced for (for-each)** | `for (String name : names) { ... }` | Duyệt mảng và `Iterable`; **`Iterable.forEach(Consumer)`**, lambda và Stream là Java 8. |
| **Autoboxing / unboxing** | `Integer n = 10; int x = n;` | Chuyển tự động `int` ↔ `Integer`...; **không** loại bỏ chi phí boxing hoặc nguy cơ `NullPointerException` khi unbox `null`. |
| **`enum`** | `enum State { NEW, DONE }` | Mô hình tập giá trị hữu hạn, dùng với `EnumSet`/`EnumMap`; `switch` trên enum có từ Java 5, còn **switch expression** dùng `->` và trả giá trị được chuẩn hóa ở Java 14. |
| **Annotation** | `@Override`, `@Deprecated`, `@interface Audit` | Metadata và công cụ xử lý; `@SafeVarargs` là Java 7, `@FunctionalInterface`/`@Repeatable` là Java 8, API `javax.annotation.processing` chuẩn là Java 6. |
| **Varargs** | `int sum(int... values)` | Lời gọi truyền số đối số linh hoạt, bên trong biểu diễn bằng mảng; không gán `@SafeVarargs` cho Java 5. |
| **Static import** | `import static java.lang.Math.max;` | Gọi `max(a, b)` trực tiếp; dùng có chọn lọc để tránh giảm khả năng đọc code. |

Generics của Java 5 sử dụng **type erasure**: phần lớn thông tin tham số kiểu bị xóa khi biên dịch để tương thích với bytecode cũ. Vì thế không thể sử dụng `List<int>` (phải dùng `List<Integer>`), và `List<String>` **không** là kiểu con của `List<Object>`. Dấu `? extends T` và `? super T` đã là một phần của mô hình generics này, không phải bổ sung từ lambda hay Stream.

### Ví dụ chỉ dùng những thành phần đã có ở Java 5

```java
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;

public class Java5Foundations {
    enum State { NEW, DONE } // enum: Java 5

    static int sum(Integer... numbers) { // varargs: Java 5
        int result = 0;
        for (Integer number : numbers) { // enhanced for: Java 5
            if (number != null) {
                result += number; // unboxing: Java 5
            }
        }
        return result;
    }

    public static void main(String[] args) {
        // Generics và EnumMap đều thuộc Java 5.
        EnumMap<State, List<String>> tasks =
                new EnumMap<State, List<String>>(State.class);

        List<String> queue = new ArrayList<String>();
        queue.add("Kiểm tra dữ liệu");
        tasks.put(State.NEW, queue);

        for (String task : tasks.get(State.NEW)) {
            System.out.println(task);
        }
        System.out.println(sum(1, 2, 3)); // 6; boxing các đối số int
    }
}
```

Mẫu khởi tạo `new ArrayList<String>()` thể hiện cú pháp Java 5. Viết `new ArrayList<>()` ngắn hơn là hoàn toàn hợp lý trong dự án hiện đại, nhưng đó là **diamond operator của Java 7**. Ví dụ trên không dùng lambda, Stream hoặc API của các phiên bản sau nên làm rõ được ranh giới lịch sử.

## 3. Thư viện chuẩn Java 5: còn hữu ích đến nay

### Collections: phân biệt bộ khung cũ với phần mở rộng Java 5

`List`, `Set`, `Map`, `ArrayList` và `HashMap` **đã có trước Java 5**; Java 5 bổ sung tham số kiểu cho các API đó. Bên cạnh việc tích hợp generics, Java 5 thực sự **bổ sung** các thành phần sau:

| Thành phần bổ sung trong Java 5 | Công dụng hiện nay |
| --- | --- |
| `Queue<E>`, `PriorityQueue<E>` | Biểu diễn hàng đợi và hàng đợi ưu tiên; không nên đánh đồng với `Deque`/`ArrayDeque` (Java 6). |
| `EnumSet<E>`, `EnumMap<K, V>` | Tập hợp và ánh xạ hiệu quả khi phần tử/khóa là enum. |
| `BlockingQueue<E>`, `ArrayBlockingQueue<E>`, `LinkedBlockingQueue<E>` | Chuyển việc giữa các thread, phối hợp producer–consumer hoặc tạo hàng đợi có giới hạn. |
| `ConcurrentMap<K, V>`, `ConcurrentHashMap<K, V>` | Truy cập map đồng thời, với các thao tác nguyên tử cơ bản; `computeIfAbsent` là phương thức được thêm ở Java 8. |
| `CopyOnWriteArrayList<E>`, `CopyOnWriteArraySet<E>` | Phù hợp tình huống đọc rất nhiều, ghi ít; mỗi lần ghi tạo bản sao nên không phù hợp cập nhật dày đặc. |

**Đừng suy từ kiểu sang phương thức:** `ConcurrentHashMap` có từ Java 5, nhưng cách viết hiện đại `map.computeIfAbsent(key, k -> new LongAdder())` đòi hỏi **Java 8** vì có cả phương thức `computeIfAbsent`, lambda và `LongAdder`.

### Concurrency: nền móng Java 5 và các mở rộng sau

| Khả năng | Có từ Java 5 | Phần bổ sung sau cần tách biệt |
| --- | --- | --- |
| Giao và quản lý tác vụ | `Executor`, `ExecutorService`, `Executors`, `Callable<V>`, `Future<V>`, `ScheduledExecutorService` | `CompletableFuture` và `CompletionStage` (Java 8); virtual threads và `Executors.newVirtualThreadPerTaskExecutor()` (Java 21). |
| Đồng bộ và điều phối | `Lock`, `ReentrantLock`, `Condition`, `ReadWriteLock`, `ReentrantReadWriteLock`, `CountDownLatch`, `Semaphore`, `CyclicBarrier` | `Phaser` và `ForkJoinPool` (Java 7); `StampedLock` (Java 8). |
| Trạng thái nguyên tử | `AtomicInteger`, `AtomicLong`, `AtomicReference` và các thao tác compare-and-set | `LongAdder`, `LongAccumulator` (Java 8); `VarHandle` (Java 9). |
| Bộ nhớ giữa các thread | **Bản Java Memory Model cập nhật** theo JSR 133 | `synchronized` và `volatile` đã có từ trước; Java 5 làm rõ và tăng cường ngữ nghĩa hiển thị/thứ tự, không tạo mới hai từ khóa này. |

`Future<V>` biểu diễn kết quả của một tác vụ có thể chưa hoàn tất; `get()` thường **chặn** thread gọi trong lúc chờ. `CompletableFuture`, được bổ sung ở Java 8, hỗ trợ kết hợp các bước không đồng bộ bằng `thenApply`, `thenCompose`, `allOf`... Đây là hai thế hệ API khác nhau, dù đều liên quan đến việc lấy kết quả tác vụ.

`AtomicInteger.incrementAndGet()` thực hiện tăng nguyên tử; ngược lại, một trường `volatile int count` **không** làm cho `count++` trở thành phép tăng nguyên tử. Java Memory Model quy định quan hệ **happens-before**: chẳng hạn, một lần ghi `volatile` happens-before lần đọc tương ứng xảy ra sau đó trong thứ tự đồng bộ. Nó là nền tảng để hiểu vì sao mã đa luồng đúng hoặc sai trên mọi JDK hiện đại.

### Ví dụ Executor/Future với API có từ Java 5

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FutureFromJava5 {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<Integer> result = pool.submit(new Callable<Integer>() {
                public Integer call() {
                    return 40 + 2;
                }
            });
            System.out.println(result.get()); // 42
        } finally {
            pool.shutdown();
        }
    }
}
```

Ở đây `ExecutorService`, `Callable`, `Future` và `Executors.newFixedThreadPool` đều có từ Java 5. Lớp vô danh đã có từ trước Java 5 và vẫn hợp lệ. Ví dụ không đặt `@Override` lên `call()` vì **Java 5 chưa cho phép dùng annotation này cho phương thức triển khai từ interface**; khả năng đó được chấp nhận từ Java 6. Trên Java 8+, biểu thức `() -> 40 + 2` có thể thay phần triển khai `Callable`; bản thân **lambda không thuộc Java 5**. Với pool có vòng đời dài, cần quản lý giới hạn tác vụ/hàng đợi và shutdown đúng cách.

## 4. Dòng thời gian: các thành phần thường bị gán nhầm cho Java 5

| Phiên bản bổ sung | Cú pháp và API còn sử dụng phổ biến | Đối chiếu với nền tảng Java 5 |
| --- | --- | --- |
| **Java 6** | `Deque`, `ArrayDeque`, `NavigableMap`, `NavigableSet`; API xử lý annotation chuẩn `javax.annotation.processing` | `Queue` và cú pháp annotation có từ Java 5; biến thể deque và API processor chuẩn có sau. |
| **Java 7** | Diamond `<>`, `try-with-resources`, multi-catch, `@SafeVarargs`, `java.nio.file.Path`/`Files`, `ForkJoinPool` | Generics và varargs là Java 5; cú pháp rút gọn và quản lý tài nguyên tự động là Java 7. |
| **Java 8** | Lambda, method reference, Stream API, `java.util.function`, default methods trong interface, `Optional`, `java.time`, `CompletableFuture`, `LongAdder`, `Map.computeIfAbsent` | For-each, `Future`, atomic cơ bản và Map dạng generic có từ Java 5; các cách xử lý hàm và bất đồng bộ mới có từ Java 8. |
| **Java 9** | `List.of`, `Set.of`, `Map.of`; `Flow`, `VarHandle`, Java Platform Module System | Không nhầm phương thức factory mới với `List`/`Set`/`Map` vốn có từ trước Java 5. |
| **Java 10** | `var` cho biến cục bộ; `List.copyOf`, `Set.copyOf`, `Map.copyOf` | `var` là suy luận kiểu biến cục bộ, không phải generics và không phải kiểu động. |
| **Java 14–17** | Switch expression (14), text blocks (15), records và pattern matching cho `instanceof` (16), `Stream.toList()` (16), sealed classes (17) | Có thể kết hợp với enum/generics từ Java 5; không được suy ra chúng đã tồn tại ở Java 5. |
| **Java 21** | Virtual threads; `SequencedCollection`; pattern matching trong `switch` và record patterns ở dạng hoàn chỉnh | `ExecutorService` đã có từ Java 5; API tạo executor cho virtual threads chỉ có từ Java 21. |

Các mốc trên là **phiên bản xuất hiện chính thức của khả năng được nêu**, không đồng nghĩa rằng mọi chi tiết liên quan đều ra đời cùng lúc. Ví dụ, `Stream` đã xuất hiện ở Java 8, nhưng phương thức tiện ích `Stream.toList()` chỉ có ở Java 16.

## 5. Đọc một đoạn Java hiện đại và gắn đúng nguồn gốc

Đoạn mã dưới đây dùng Java 9+ và cố ý trộn tính năng nhiều thế hệ:

```java
import java.util.EnumMap;
import java.util.List;

public class FeatureTimeline {
    enum State { NEW, DONE } // Java 5

    public static void main(String[] args) {
        // EnumMap + generics: Java 5; <> ở vế phải: Java 7.
        EnumMap<State, List<String>> messages = new EnumMap<>(State.class);

        // List.of: Java 9; không phải Java 5.
        messages.put(State.NEW, List.of("created", "reviewed"));

        // Enhanced for: Java 5.
        for (String message : messages.get(State.NEW)) {
            System.out.println(message);
        }

        // stream(), filter(), lambda và count(): Java 8.
        long matching = messages.get(State.NEW).stream()
                .filter(message -> message.startsWith("r"))
                .count();
        System.out.println(matching); // 1
    }
}
```

Mã này **không** thể được gọi là “ví dụ Java 5” chỉ vì có `enum`, `List<String>` và `EnumMap`. Phiên bản tối thiểu của cả đoạn là **Java 9** do `List.of`; nếu thay `List.of` bằng `Arrays.asList` thì vẫn cần ít nhất **Java 8** do Stream/lambda; nếu bỏ cả các phần bổ sung sau, ta mới có thể viết mã dùng riêng tập tính năng Java 5.

Một ví dụ phân biệt API bất đồng bộ:

```java
// Java 8: CompletableFuture + lambda, không thuộc Java 5.
CompletableFuture<Integer> answer =
        CompletableFuture.supplyAsync(() -> 40 + 2);
System.out.println(answer.join());
```

Trong khi đó, nếu chạy trên **Java 21+**, có thể sử dụng virtual threads thông qua executor:

```java
// Java 21+: virtual-thread executor; var xuất hiện từ Java 10.
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    var answer = executor.submit(() -> 40 + 2);
    System.out.println(answer.get());
}
```

Đoạn Java 21+ giả định đã import `java.util.concurrent.Executors`; ví dụ Java 8 cần import `java.util.concurrent.CompletableFuture`. `try-with-resources` xuất hiện từ Java 7, còn việc `ExecutorService` có thể dùng trong `try-with-resources` là khả năng được hỗ trợ ở JDK hiện đại. Không dùng ví dụ Java 21 để suy luận rằng API virtual threads đã có từ Java 5.

## 6. Những nhầm lẫn thường gặp khi học và review code

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Collections được tạo ra ở Java 5.” | Collections Framework đã có trước; Java 5 đưa **generics** vào các interface/lớp cũ và bổ sung `Queue`, `EnumSet`, `EnumMap`, concurrent collections... |
| “Có `List<String>` thì dùng được `List.of(...)`.” | Generics là Java 5; `List.of` là Java 9, trả về list **không cho phép sửa đổi**, không chấp nhận phần tử `null`. |
| “`forEach` và Stream là for-each của Java 5.” | Cú pháp `for (T x : iterable)` là Java 5; `Iterable.forEach`, lambda và Stream là Java 8. |
| “`Future` và `CompletableFuture` cùng xuất hiện ở Java 5.” | `Future`: Java 5; `CompletableFuture`: Java 8, hỗ trợ kết hợp và xử lý chuỗi tác vụ. |
| “`volatile` ra đời ở Java 5, nên `volatile int` tăng được an toàn bằng `++`.” | `volatile` có từ trước; Java 5 cập nhật JMM. `++` vẫn là chuỗi đọc–sửa–ghi, không nguyên tử; dùng `AtomicInteger` hoặc giải pháp đồng bộ thích hợp. |
| “Generics cho phép `List<int>` hoặc `List<String>` là `List<Object>`.” | Generics của Java 5 dùng reference types, có tính bất biến kiểu (invariance); cần `Integer` và wildcard thích hợp. |
| “Mọi annotation đều có từ Java 5.” | Cú pháp annotation có từ Java 5; `@SafeVarargs` (7), `@FunctionalInterface` và `@Repeatable` (8) có sau. |
| “`Arrays.asList` giống `List.of`.” | `Arrays.asList` trả về list có kích thước cố định, được hậu thuẫn bởi mảng; `List.of` (Java 9) trả về list không cho phép sửa đổi. Hai API có ngữ nghĩa khác nhau. |

### Cách tự xác định yêu cầu phiên bản của đoạn mã

1. **Tách cú pháp khỏi API:** Liệt kê các construct như diamond, lambda, `var`; sau đó xác định lớp **và từng phương thức** được gọi.
2. **Tra phiên bản đầu tiên:** Với API, kiểm tra Javadoc `Since` ở đúng phần tử; với syntax, kiểm tra tài liệu thay đổi ngôn ngữ. Đối với code gọi framework bên thứ ba, kiểm tra tài liệu phiên bản của chính framework.
3. **Lấy mốc cao nhất:** Đoạn mã cần tối thiểu phiên bản Java cao nhất trong các thành phần được dùng, và vẫn phải xét dependency cùng yêu cầu runtime.
4. **Kiểm tra bằng toolchain đúng mục tiêu:** Khi cần tạo mã tương thích một bản Java cũ còn được hỗ trợ, sử dụng `javac --release <phiên-bản>` (cú pháp tùy bản JDK), giúp kiểm tra cả ngôn ngữ lẫn API có sẵn của bản đích; chỉ đặt `-source`/`-target` có thể chưa đủ để bắt lỗi dùng nhầm API mới. Một JDK hiện đại có thể không còn hỗ trợ biên dịch trực tiếp cho các release rất cũ như Java 5.

Ví dụ câu hỏi review: “`Map<String, Integer> counts = new HashMap<>();` cần ít nhất Java nào?” — `Map`/`HashMap` đã cũ, generics từ **5**, nhưng `<>` ở constructor bắt đầu ở **7**, nên toàn biểu thức cần **ít nhất Java 7**.

## 7. Ghi nhớ để dùng đúng trong Java hiện đại

- **Nền tảng Java 5 vẫn nên nắm vững:** generics (gồm wildcard và type erasure), enum, annotations, for-each, boxing, varargs; `EnumSet`/`EnumMap`, `Queue`, `ExecutorService`/`Future`, `Lock`, atomic và JMM.
- **Ưu tiên API hiện đại khi phù hợp với phiên bản dự án:** `List.of`/`List.copyOf` cho tập hợp không cần sửa đổi, Stream/lambda cho thao tác tập hợp dễ đọc, `CompletableFuture` cho việc kết hợp tác vụ bất đồng bộ, virtual threads (Java 21+) cho nhiều tác vụ blocking phù hợp.
- **Chọn theo ngữ nghĩa, không theo tuổi đời:** `Future`, `AtomicInteger` hay enhanced for không lỗi thời chỉ vì có từ Java 5; trong nhiều trường hợp chúng vẫn là giải pháp đơn giản, chính xác. Ngược lại, việc một lớp đã có từ Java 5 không chứng minh mọi phương thức hiện tại của nó đều có trong Java 5.

## Tài liệu chuẩn để đối chiếu

1. [Oracle — Java Programming Language Enhancements (Java 5, 7, 8)](https://docs.oracle.com/javase/8/docs/technotes/guides/language/enhancements.html): danh sách tính năng ngôn ngữ theo phiên bản.
2. [Oracle — Collections Framework Enhancements in JDK 5](https://docs.oracle.com/javase/8/docs/technotes/guides/collections/changes5.html): các interface/lớp collections bổ sung thực sự ở Java 5.
3. [Oracle — Collections Framework Enhancements in Java SE 6](https://docs.oracle.com/javase/8/docs/technotes/guides/collections/changes6.html): `Deque`, `ArrayDeque`, `NavigableMap` và các phần mở rộng khác.
4. [Oracle — Concurrency Utilities Overview](https://docs.oracle.com/javase/8/docs/technotes/guides/concurrency/overview.html) và [Concurrency Enhancements in Java 7](https://docs.oracle.com/javase/8/docs/technotes/guides/concurrency/changes7.html): nền tảng đồng thời và mốc `ForkJoinPool`.
5. [Java Language Specification, Chương 17 — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html): quy tắc happens-before, `volatile`, đồng bộ và `final`.
6. [Oracle — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/21/core/creating-immutable-lists-sets-and-maps.html): sự khác biệt của các phương thức factory từ Java 9.
7. [Javadoc — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html), [CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html) và [Deque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html): tra `Since` ở từng API.
