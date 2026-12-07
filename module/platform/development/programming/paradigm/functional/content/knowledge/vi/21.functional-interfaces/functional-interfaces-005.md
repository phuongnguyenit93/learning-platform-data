# Supplier để cung cấp giá trị hoặc trì hoãn phép tính

Trong Java, đôi khi ta cần **một giá trị** ngay lập tức, nhưng cũng có trường hợp ta cần **một cách tạo ra giá trị khi thực sự cần dùng**. Ví dụ: chỉ đọc tệp cấu hình khi không có cấu hình sẵn; chỉ tính phương án dự phòng nếu giá trị chính không tồn tại; tạo một đối tượng mới cho mỗi yêu cầu; hoặc sinh lần lượt các phần tử trong một luồng dữ liệu.

Giao diện hàm `Supplier<T>` diễn đạt ý tưởng này bằng một lời gọi không có tham số: `get(): T`. Ta có thể đưa một lambda hoặc method reference vào API để **cung cấp hành vi lấy giá trị**, chứ không phải trực tiếp đưa giá trị đã tính. Tuy vậy, `Supplier` **không tự bảo đảm hàm thuần, không tự lưu kết quả và cũng không tự chạy bất đồng bộ**. Những đặc điểm ấy phụ thuộc vào hàm được cung cấp và cơ chế sử dụng nó.

Bài học thuộc chương **Giao diện hàm Java**, trong module **FUNCTIONAL_PROGRAMMING**. Nội dung kết nối lambda, hàm bậc cao, hợp thành, bất biến, lazy evaluation và ranh giới tác dụng phụ. Mục tiêu là dùng đúng `Supplier` khi cần trì hoãn phép tính hoặc cung cấp giá trị theo yêu cầu, đồng thời biết khi nào cần `Function`, `Callable`, `Optional`, `CompletableFuture` hoặc một mô hình hiệu ứng rõ ràng hơn.

## 1. Supplier là gì?

`java.util.function.Supplier<T>` là một **functional interface** có một phương thức trừu tượng:

~~~java
@FunctionalInterface
public interface Supplier<T> {
    T get();
}
~~~

Đây là hình dạng của giao diện tiêu chuẩn: `get()` **không nhận đối số** và trả một giá trị thuộc kiểu `T`. Khi sử dụng, ta import trực tiếp giao diện chuẩn:

~~~java
import java.util.function.Supplier;

Supplier<String> greeting = () -> "Xin chào";
Supplier<Integer> answer = () -> 42;

System.out.println(greeting.get()); // "Xin chào"
System.out.println(answer.get());   // 42
~~~

Ở mức khái niệm, ta có thể nhìn `Supplier<T>` như hàm:

\[
\operatorname{Supplier}(T) \simeq \mathrm{Unit}\rightarrow T.
\]

`Unit` biểu thị đầu vào không mang thông tin mới. Phép tính vẫn có thể **đọc trạng thái bên ngoài** hoặc thực hiện I/O, vì chữ ký `() -> T` không tự nói kết quả phụ thuộc vào điều gì.

| Đặc điểm | Ý nghĩa |
| --- | --- |
| Kiểu tổng quát | `Supplier<T>` |
| Phương thức trừu tượng duy nhất (SAM) | `T get()` |
| Số lượng tham số | `0` |
| Kiểu kết quả | `T` |
| Cách truyền | Lambda `() -> expression`, method reference `Type::factory` |
| Lời gọi thực thi | `supplier.get()` |
| Checked exception trong chữ ký SAM | Không khai báo |
| Tự lưu kết quả sau lần đầu | Không |
| Tự bảo đảm tính thuần | Không |

Điều khác biệt căn bản giữa `T` và `Supplier<T>`: `T` là **một giá trị**, còn `Supplier<T>` là **một lời gọi có thể được thực hiện để lấy giá trị**.

## 2. Tạo Supplier bằng lambda và method reference

Lambda phù hợp khi ta có một biểu thức cần đánh giá:

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

Supplier<String> fixed = () -> "READY";
Supplier<Instant> now = () -> Instant.now();
Supplier<List<String>> newList = () -> new ArrayList<>();

System.out.println(fixed.get());      // "READY"
System.out.println(newList.get());    // Một ArrayList mới.
~~~

Có thể dùng **method reference** khi phương thức hoặc constructor khớp với SAM:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

Supplier<List<String>> listFactory = ArrayList::new;
Supplier<Long> nanoTime = System::nanoTime;
~~~

`ArrayList::new` cung cấp một danh sách mới mỗi lần gọi `get()`. `System::nanoTime` cho giá trị phụ thuộc thời điểm gọi. Cả hai đều hợp kiểu `Supplier` dù **ngữ nghĩa rất khác nhau**.

### Cách Java biết kiểu của lambda

Java dùng **target typing**: kiểu đích `Supplier<String>` cho biết lambda phải không nhận đối số và trả `String`. Chẳng hạn:

~~~java
Supplier<String> word = () -> "hello";

// KHÔNG HỢP KIỂU: Supplier không nhận đối số.
// Supplier<String> invalid = x -> x.toString();
~~~

Vì `Supplier` là functional interface, ta còn có thể truyền lambda trực tiếp vào một tham số phương thức:

~~~java
static <T> T obtain(Supplier<T> source) {
    return source.get();
}

String value = obtain(() -> "Giá trị được cung cấp");
~~~

`obtain` là một **hàm bậc cao** vì nó nhận một hành vi dưới dạng `Supplier<T>`; bản thân `obtain` quyết định khi nào gọi hành vi đó.

## 3. Giá trị được tính sẵn và phép tính được trì hoãn

Hãy xét một phép tính tốn chi phí:

~~~java
static String expensiveReport() {
    System.out.println("Đang tính báo cáo...");
    return "Báo cáo hoàn chỉnh";
}
~~~

Nếu gọi ngay rồi lưu kết quả:

~~~java
String eager = expensiveReport();
// Dòng "Đang tính báo cáo..." được in ngay.
~~~

Biểu thức đã được đánh giá khi gán biến. Nếu thay bằng lambda:

~~~java
Supplier<String> deferred = () -> expensiveReport();

// Chưa thực thi expensiveReport tại thời điểm tạo lambda.
String report = deferred.get();
// Đến lúc gọi get() mới in "Đang tính báo cáo...".
~~~

Sơ đồ thời điểm:

~~~text
Truyền giá trị:
  expensiveReport() ----> String ----> nơi dùng
  [tính ngay]

Truyền Supplier:
  () -> expensiveReport() ----> Supplier<String>
                                   |
                                   | get()
                                   v
                            expensiveReport()
                            [tính khi yêu cầu]
~~~

Cách trì hoãn kiểu này thường gọi là **thunk**: một phép tính được gói trong hàm không đối số.

**Lưu ý về việc đánh giá trước ở bên ngoài lambda:** chỉ thân lambda mới được trì hoãn. Nếu giá trị đã được tính rồi mới đưa vào closure, chi phí đó đã phát sinh:

~~~java
String precomputed = expensiveReport(); // Chạy ngay.
Supplier<String> snapshot = () -> precomputed;

// snapshot.get() chỉ trả lại giá trị đã được tính.
// Không có chuyện expensiveReport tự động chạy lại tại get().
~~~

Vì vậy, khi muốn trì hoãn thật sự, hãy đặt chính phép tính cần trì hoãn **bên trong thân lambda**.

### Supplier không tự quyết định thời điểm được gọi

Việc tạo lambda chưa thực thi thân, nhưng **API nhận Supplier** có quyền gọi `get()` ngay, gọi nhiều lần, gọi sau hoặc thậm chí không gọi. Không được suy rằng bất cứ API nào có tham số `Supplier<T>` cũng luôn lười theo cùng một nghĩa.

## 4. Ví dụ nghiệp vụ: chỉ tính phí khi giỏ có hàng

Giả sử hệ thống chỉ phải tra phí vận chuyển nếu giỏ có sản phẩm. Cách truyền **giá trị phí đã tính** làm chi phí phát sinh cả khi giỏ rỗng:

~~~java
static int totalEager(int items, int shippingFee) {
    if (items == 0) return 0;
    return Math.addExact(
            Math.multiplyExact(items, 10_000),
            shippingFee
    );
}

// lookupShippingFee() chạy trước khi totalEager được gọi.
// int total = totalEager(0, lookupShippingFee());
~~~

Có thể truyền một `Supplier<Integer>` để hàm tự quyết định có cần tính phí không:

~~~java
import java.util.function.Supplier;

static int totalLazy(
        int items,
        Supplier<Integer> shippingFee
) {
    if (items < 0) {
        throw new IllegalArgumentException("items phải không âm");
    }

    if (items == 0) return 0;

    int price = Math.multiplyExact(items, 10_000);
    return Math.addExact(price, shippingFee.get());
}
~~~

Cách sử dụng minh họa:

~~~java
Supplier<Integer> fee = () -> {
    System.out.println("Tra biểu phí");
    return 25_000;
};

System.out.println(totalLazy(0, fee)); // 0; không tra phí.
System.out.println(totalLazy(2, fee)); // 45000; tra phí một lần.
~~~

Lợi ích ở đây không đến từ một khả năng đặc biệt của kiểu `Integer`, mà từ việc **đưa quyền quyết định lúc tính phí vào hàm `totalLazy`**.

Trong hệ thống thực, số tiền và giới hạn tràn cần có mô hình phù hợp như số nguyên nhỏ nhất của đơn vị tiền, `long` hoặc `BigDecimal`; ví dụ dùng `int` và `Math.*Exact` để làm rõ điều kiện và phát hiện tràn số. Giá trị phí từ mạng có thể phát sinh lỗi và cần chính sách xử lý riêng.

## 5. `Optional.orElse` và `Optional.orElseGet`: khác biệt về đánh giá

Một trong các tình huống `Supplier` hữu ích nhất là tính giá trị dự phòng cho `Optional<T>`.

~~~java
import java.util.Optional;

static String buildFallbackName() {
    System.out.println("Tạo tên mặc định...");
    return "Khách";
}

Optional<String> present = Optional.of("Lan");
~~~

Với `orElse`, đối số truyền vào được Java **đánh giá trước khi gọi phương thức**, bất kể `Optional` có giá trị hay không:

~~~java
String first = present.orElse(buildFallbackName());

// In "Tạo tên mặc định..." dù first vẫn là "Lan".
~~~

Với `orElseGet`, ta truyền **hành vi có thể gọi sau**:

~~~java
String second = present.orElseGet(() -> buildFallbackName());

// Không in thông báo; second là "Lan".
~~~

Nếu `Optional` rỗng:

~~~java
Optional<String> missing = Optional.empty();

String third = missing.orElseGet(() -> buildFallbackName());
// Lúc này buildFallbackName() mới chạy.
// third là "Khách".
~~~

| API | Đối số | Khi `Optional` có giá trị | Khi rỗng |
| --- | --- | --- | --- |
| `orElse(T fallback)` | Giá trị `T` | Trả giá trị chính; biểu thức đối số đã được đánh giá | Trả fallback |
| `orElseGet(Supplier<? extends T>)` | Hàm lấy `T` | Không gọi `get()` | Gọi `get()` để lấy fallback |

**Vì sao quan trọng?** Nếu fallback là lời gọi database, đọc cấu hình, sinh UUID hoặc một phép tính đắt, `orElse` có thể gây chi phí/tác dụng phụ không cần thiết. Nhưng nếu fallback là một hằng số rẻ, `orElse("Khách")` lại rõ ràng hơn.

Một cách viết sai thường gặp:

~~~java
// Phép tính đắt vẫn chạy trước, ngay cả khi present có giá trị.
// String name = present.orElse(expensiveLookup());

// Chỉ chạy khi present rỗng:
// String name = present.orElseGet(() -> expensiveLookup());
~~~

Dù tên gọi giống nhau, hai phương thức có **ngữ nghĩa đánh giá đối số** khác nhau.

### `orElseThrow` và Supplier tạo lỗi

Một API khác là `Optional.orElseThrow`, nhận Supplier để tạo exception **khi và chỉ khi giá trị vắng mặt**:

~~~java
import java.util.NoSuchElementException;

String name = present.orElseThrow(
        () -> new NoSuchElementException("Không có tên")
);
~~~

Nếu `present` có giá trị, supplier tạo exception không được gọi. Nếu rỗng, exception mới được tạo và ném ra. Ở đây `Supplier` không “cung cấp dữ liệu bình thường” mà cung cấp **đối tượng ngoại lệ** đúng lúc cần thiết.

## 6. `Objects.requireNonNullElseGet`: trì hoãn khi giá trị là null

Java còn có API `Objects.requireNonNullElseGet(value, supplier)` (Java 9 trở lên):

~~~java
import java.util.Objects;

String configured = "ACTIVE";

String status = Objects.requireNonNullElseGet(
        configured,
        () -> "DEFAULT"
);

System.out.println(status); // "ACTIVE"
~~~

Nếu `configured` khác `null`, supplier không cần chạy. Nếu `configured == null`, supplier được gọi để cung cấp giá trị dự phòng.

Khác với việc chấp nhận fallback `null` trong một số API khác, **`Objects.requireNonNullElseGet` yêu cầu kết quả cuối khác `null`**: nếu supplier trả `null`, phương thức có thể ném `NullPointerException`. Nếu tham chiếu supplier rỗng và nhánh dự phòng cần nó, cũng có lỗi.

Không nên dùng `Objects.requireNonNullElseGet` để che một lỗi nghiệp vụ bắt buộc phải báo. Nó hợp lý khi hệ thống thật sự có một **giá trị mặc định không null**.

## 7. `Supplier` trong `Stream.generate`: nguồn dữ liệu theo yêu cầu

`Stream.generate(supplier)` tạo một stream **không giới hạn về mặt tiềm năng**, trong đó phần tử được lấy từ `supplier.get()` khi pipeline yêu cầu.

~~~java
import java.util.List;
import java.util.stream.Stream;

List<String> labels = Stream
        .generate(() -> "OK")
        .limit(4)
        .toList();

System.out.println(labels); // [OK, OK, OK, OK]
~~~

Mẫu này phù hợp với một nguồn không cần đầu vào cho từng lần lấy giá trị. Nhưng cần chú ý:

- `Stream.generate` là một **nguồn stream sinh phần tử**, không phải bộ nhớ đệm tự động.
- Không đặt `limit` hoặc một phép kết thúc hữu hạn thích hợp thì pipeline tiêu thụ toàn bộ có thể **không kết thúc**.
- Stream là cơ chế **đánh giá lười**; các phần tử thường được tạo khi một terminal operation yêu cầu.
- Supplier có thể trả cùng một giá trị, tạo đối tượng mới hoặc thực hiện tác dụng phụ, tùy thân hàm.
- Với stream song song, đừng giả định một supplier có trạng thái sẽ được gọi tuần tự hoặc theo thứ tự dễ dự đoán.

Ví dụ mỗi lần tạo một đối tượng mới:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;

List<List<String>> batches = Stream.<List<String>>generate(ArrayList::new)
        .limit(3)
        .toList();

System.out.println(batches.size()); // 3
System.out.println(batches.get(0) == batches.get(1)); // false
~~~

Mỗi lần `get()` của `ArrayList::new` trả một `ArrayList` mới. Không nên thay bằng một `ArrayList` tạo sẵn nếu mục đích là mỗi phần tử có trạng thái riêng.

### Cẩn thận với nguồn có tác dụng phụ

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

AtomicInteger counter = new AtomicInteger();

var ids = Stream
        .generate(counter::incrementAndGet)
        .limit(3)
        .toList();

// Với stream tuần tự này, kết quả thường là [1, 2, 3].
~~~

Ở đây `Supplier` có tác dụng phụ: thay đổi `AtomicInteger`. Ta không còn một nguồn dữ liệu thuần. Trong các pipeline song song hoặc dùng phép kết thúc sớm, không nên viết nghiệp vụ phụ thuộc vào số lần supplier được gọi hoặc thứ tự chính xác của các side effect ngoài những gì API cam kết.

Nếu cần sinh một dãy có phụ thuộc phần tử trước (`n -> n + 1`), `Stream.iterate` có thể diễn đạt ý định tự nhiên hơn `Stream.generate` dùng biến đếm bên ngoài.

## 8. Supplier làm factory: cung cấp đối tượng mới theo yêu cầu

Ngoài lazy computation, `Supplier` còn được dùng như **factory không đối số**. Ví dụ hệ thống cần tạo bộ đệm mới cho mỗi tác vụ:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

static <T> List<T> collectTwo(
        T first,
        T second,
        Supplier<List<T>> factory
) {
    List<T> result = factory.get();
    result.add(first);
    result.add(second);
    return result;
}

List<String> names = collectTwo(
        "Lan",
        "Minh",
        ArrayList::new
);
~~~

`collectTwo` không cần biết lớp danh sách cụ thể. `factory` cung cấp một instance có thể ghi được cho mỗi lần gọi, còn hàm quyết định cách sử dụng nó.

**Điều kiện hợp đồng**: factory phải trả một danh sách không null, có thể sửa và được phép dùng riêng trong lời gọi. Nếu factory trả cùng một danh sách chia sẻ, hàm có thể làm rò trạng thái giữa những lần gọi:

~~~java
List<String> shared = new ArrayList<>();

Supplier<List<String>> unsafeFactory = () -> shared;

// Mỗi lần collectTwo(..., unsafeFactory) sẽ thêm vào
// cùng một danh sách, không còn cô lập các kết quả.
~~~

Dù `Supplier<List<String>>` hợp kiểu, nó **không bảo đảm tạo đối tượng mới**. Đó là yêu cầu **hành vi** cần được tài liệu hóa, kiểm thử hoặc được API khác đảm bảo.

### Supplier trong dependency injection

Có thể truyền factory vào một lớp cần tạo đối tượng theo yêu cầu:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

interface Session {
    String id();
}

final class SessionService {
    private final Supplier<Session> sessionFactory;

    SessionService(Supplier<Session> sessionFactory) {
        this.sessionFactory = Objects.requireNonNull(sessionFactory);
    }

    String openSession() {
        Session session = sessionFactory.get();
        return session.id();
    }
}
~~~

Lớp `SessionService` nhận một khả năng cung cấp `Session` thay vì tự quyết định cách khởi tạo. Đây là **dependency injection bằng hàm** ở quy mô nhỏ.

Trong thực tế, nếu `Session` giữ kết nối mạng hoặc tài nguyên phải đóng, chỉ có `Supplier<Session>` chưa nói ai chịu trách nhiệm giải phóng tài nguyên. Cần hợp đồng vòng đời hoặc một abstraction quản lý acquire/use/release.

## 9. Supplier không đồng nghĩa với hàm thuần

Tính thuần được đánh giá qua hành vi, không qua tên interface. Hai supplier sau có cùng kiểu nhưng ngữ nghĩa khác nhau:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

Supplier<Integer> pureValue = () -> 7;

AtomicInteger counter = new AtomicInteger();
Supplier<Integer> impureCounter = counter::incrementAndGet;

System.out.println(pureValue.get());    // 7
System.out.println(pureValue.get());    // 7

System.out.println(impureCounter.get()); // 1
System.out.println(impureCounter.get()); // 2
~~~

`pureValue` ổn định và không tạo tác dụng phụ quan sát được; `impureCounter` sửa trạng thái chia sẻ. Không có gì trong `Supplier<Integer>` giúp trình biên dịch phân biệt hai trường hợp ấy.

Một supplier khác trả thời gian hiện tại:

~~~java
import java.time.Instant;
import java.util.function.Supplier;

Supplier<Instant> currentTime = Instant::now;
~~~

Nó có thể không tự sửa đối tượng do ứng dụng quản lý, nhưng kết quả **phụ thuộc đồng hồ hệ thống**, nên không phải một phép tính thuần theo nghĩa “cùng đầu vào thì luôn cùng giá trị”.

### Mutation cục bộ không phải lúc nào cũng là tác dụng phụ rò ra ngoài

~~~java
Supplier<List<Integer>> squares = () -> {
    List<Integer> result = new java.util.ArrayList<>();
    for (int n = 1; n <= 3; n++) {
        result.add(n * n);
    }
    return List.copyOf(result);
};
~~~

Supplier này dùng một danh sách thay đổi được **chỉ trong lời gọi**, rồi trả snapshot không sửa được. Nếu không có phụ thuộc ẩn hoặc mutation chia sẻ, kết quả có thể được xem là thuần theo giá trị.

Ngược lại, một supplier trả trực tiếp tham chiếu tới một đối tượng mutable dùng chung có thể tạo ra vấn đề ngay cả khi bản thân `get()` không sửa đối tượng. Người gọi vẫn có thể thay đổi trạng thái mà các lời gọi khác quan sát.

## 10. Gọi `get()` nhiều lần: trì hoãn khác với ghi nhớ kết quả

Đây là một nhầm lẫn phổ biến: **lazy** không tự động có nghĩa **memoized**.

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

AtomicInteger calls = new AtomicInteger();

Supplier<Integer> expensive = () -> {
    int count = calls.incrementAndGet();
    System.out.println("Tính lần " + count);
    return 100;
};

int first = expensive.get();  // Tính lần 1.
int second = expensive.get(); // Tính lần 2.
~~~

Mỗi lời gọi `get()` đánh giá lại thân hàm, trừ khi **chính supplier hoặc lớp bao có quy tắc ghi nhớ riêng**.

Các khái niệm cần tách:

| Mô hình | Khi nào tính? | Tính lại khi gọi nhiều lần? |
| --- | --- | --- |
| Giá trị được tính sẵn | Trước khi truyền | Không; đã là giá trị |
| `Supplier<T>` thông thường | Khi gọi `get()` | Có thể có, thường là mỗi lần gọi |
| Supplier được memoize | Lần `get()` đầu thành công | Thường không sau khi lưu |
| Cache có TTL / invalidation | Theo chính sách cache | Có thể tính lại khi hết hạn |
| `CompletableFuture<T>` đã khởi chạy | Theo thời điểm tạo/lập lịch giai đoạn | Việc chờ lại không thường khởi chạy tác vụ gốc thêm lần nữa |

**Memoization** là một chính sách bổ sung. Nó phù hợp khi phép tính có thể tái sử dụng kết quả, nhưng có thể sai với dữ liệu cần cập nhật theo thời gian hoặc đối tượng cần tạo mới mỗi lần.

## 11. Cài đặt memoized Supplier có chủ đích

Nếu cần tính một lần và dùng lại kết quả, ta có thể tạo một wrapper đơn giản. Ví dụ Java dưới đây dùng `synchronized` để tránh hai luồng cùng khởi tạo thành công:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

final class MemoizedSupplier<T> implements Supplier<T> {
    private final Supplier<? extends T> source;
    private boolean initialized = false;
    private T cached;

    MemoizedSupplier(Supplier<? extends T> source) {
        this.source = Objects.requireNonNull(source);
    }

    @Override
    public synchronized T get() {
        if (!initialized) {
            T computed = source.get();
            cached = computed;
            initialized = true;
        }
        return cached;
    }
}
~~~

Sử dụng:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

Supplier<String> raw = () -> {
    calls.incrementAndGet();
    return "Cấu hình";
};

Supplier<String> cached = new MemoizedSupplier<>(raw);

System.out.println(cached.get()); // "Cấu hình"
System.out.println(cached.get()); // "Cấu hình"
System.out.println(calls.get());  // 1
~~~

Đặc điểm và giới hạn của cài đặt minh họa:

- Sau khi một lần `get()` thành công, kết quả được lưu. `cached` có thể là `null` vì cờ `initialized` tách riêng trạng thái “đã tính” khỏi giá trị.
- Nếu `source.get()` ném exception, `initialized` chưa được đặt thành `true`; lần gọi sau có thể **thử tính lại**. Đây là chính sách không cache lỗi.
- `synchronized` đảm bảo các lời gọi qua wrapper này không cùng thực thi phần khởi tạo; đổi lại có chi phí khóa. Cần lưu ý supplier có thể chặn lâu hoặc gọi lại chính wrapper, gây vấn đề về thiết kế/đệ quy.
- Lưu kết quả **không làm đối tượng được cache bất biến**. Nếu nó là một `ArrayList` hoặc cấu trúc mutable, những lần gọi sau nhận lại cùng tham chiếu.
- Memoization không có cơ chế làm mới, TTL, hủy I/O hoặc giải phóng tài nguyên; không nên dùng để cache dữ liệu cần tự cập nhật mà không có chính sách cụ thể.

Đừng sử dụng wrapper này cho factory có hợp đồng “mỗi lần tạo một đối tượng mới”, vì nó sẽ phá vỡ ý nghĩa của factory.

## 12. Supplier và đồng thời: thời điểm gọi vẫn là quyết định của runtime

Khi một `Supplier` được nhiều luồng sử dụng, API `get()` không tự đảm bảo thread safety. Một supplier thuần trên dữ liệu bất biến thường dễ dùng chung hơn; supplier cập nhật trạng thái mutable cần cơ chế đồng bộ phù hợp.

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

AtomicInteger nextId = new AtomicInteger();
Supplier<Integer> ids = nextId::incrementAndGet;
~~~

`AtomicInteger` bảo đảm riêng thao tác tăng là nguyên tử; nhưng điều đó không biến toàn bộ ứng dụng xung quanh thành tuyến tính hóa được hay bảo đảm các tác dụng phụ khác thực hiện đúng một lần.

Trong hệ thống có retry hoặc callback bị gọi lại, một supplier tạo mã, gửi email, ghi database hay thu tiền **không nên dựa vào giả định “get chỉ được gọi một lần”** nếu bên sử dụng không cam kết điều đó.

### `ThreadLocal.withInitial` là ví dụ factory theo luồng

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger factoryCalls = new AtomicInteger();

ThreadLocal<StringBuilder> local =
        ThreadLocal.withInitial(() -> {
            factoryCalls.incrementAndGet();
            return new StringBuilder();
        });
~~~

`Supplier` được dùng để tạo giá trị ban đầu **cho từng luồng khi cần**. Điều đó khác với một `Supplier` trả một giá trị dùng chung cho cả ứng dụng. Vì môi trường dùng thread pool có thể giữ `ThreadLocal` lâu, mã thực tế còn cần chiến lược `remove()` và quản lý vòng đời phù hợp; ví dụ chỉ nhằm minh họa cách thư viện quyết định khi nào gọi factory.

## 13. Ngoại lệ được kiểm tra: giới hạn của `Supplier.get()`

Phương thức `Supplier<T>.get()` **không khai báo checked exception**. Vì thế, lambda trực tiếp gọi API ném `IOException` thường không biên dịch khi đích là `Supplier<String>`.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;

Path path = Path.of("settings.txt");

// KHÔNG BIÊN DỊCH:
// Supplier<String> text = () -> Files.readString(path);
~~~

Một lựa chọn là bắt và bọc lỗi:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;

static Supplier<String> deferredRead(Path path) {
    return () -> {
        try {
            return Files.readString(path);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    };
}
~~~

`deferredRead(path)` **tạo mô tả lấy nội dung** nhưng chưa đọc tệp. `get()` mới bắt đầu đọc; nếu thất bại, `UncheckedIOException` chứa nguyên nhân `IOException`.

Điều này **không loại bỏ lỗi** mà chỉ đổi kênh lan truyền. Nếu ứng dụng cần xử lý lỗi như dữ liệu, có thể dùng `Supplier<Result<T,E>>` với một kiểu `Result` thích hợp, hoặc định nghĩa `ThrowingSupplier<T,E extends Exception>` có chữ ký `get() throws E`:

~~~java
@FunctionalInterface
interface ThrowingSupplier<T, E extends Exception> {
    T get() throws E;
}
~~~

Ví dụ:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

ThrowingSupplier<String, IOException> text =
        () -> Files.readString(Path.of("settings.txt"));
~~~

Giao diện `ThrowingSupplier` tùy biến không trực tiếp thay thế được `Supplier` trong các API chuẩn như `Optional.orElseGet` hoặc `CompletableFuture.supplyAsync`; cần adapter hoặc quyết định xử lý lỗi tại ranh giới.

**Không nên** bắt mọi `Exception` rồi trả `null` chỉ để “làm cho Supplier hoạt động”: điều đó dễ gộp tình trạng tệp rỗng, không tồn tại, không có quyền và lỗi hạ tầng vào cùng một trạng thái mất thông tin.

## 14. Supplier không tự chạy bất đồng bộ

Một nhầm lẫn khác: trì hoãn đánh giá **không đồng nghĩa với chạy ở luồng khác**.

~~~java
import java.util.function.Supplier;

Supplier<String> compute = () -> expensiveReport();

// get() gọi trực tiếp compute trong luồng đang gọi.
// String value = compute.get();
~~~

Nếu muốn lập lịch bất đồng bộ, API của `CompletableFuture` có thể nhận Supplier:

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> expensiveReport());

// supplyAsync lập lịch công việc khi được gọi.
// join() chờ lấy kết quả (hoặc ném lỗi hoàn tất).
String result = future.join();
~~~

Ý nghĩa của hai dòng sau khác nhau:

~~~java
Supplier<String> delayed = () -> expensiveReport();
CompletableFuture<String> started =
        CompletableFuture.supplyAsync(delayed);
~~~

`delayed` tự nó chỉ là một hàm. Khi truyền vào `supplyAsync`, cơ chế của `CompletableFuture` lập lịch thực thi supplier, chứ không chờ đến khi gọi `started.join()` mới khởi động.

Với các yêu cầu I/O, việc dùng executor phù hợp, timeout, hủy, tránh chiếm luồng và quản lý tài nguyên là quyết định bổ sung. `CompletableFuture` không tự làm một supplier có tác dụng phụ trở nên thuần; cũng không đảm bảo có thể hủy mọi tác vụ bên dưới một cách an toàn.

## 15. Hợp thành Supplier với `map` và các hàm bậc cao

`Supplier<T>` chỉ có `get()`, nhưng ta có thể viết các **combinator** để ghép hành vi. Ví dụ một phép `mapSupplier`:

~~~java
import java.util.function.Function;
import java.util.function.Supplier;

static <A, B> Supplier<B> mapSupplier(
        Supplier<A> source,
        Function<? super A, ? extends B> transform
) {
    return () -> transform.apply(source.get());
}
~~~

Sử dụng:

~~~java
Supplier<Integer> rawCount = () -> 7;
Supplier<String> label = mapSupplier(
        rawCount,
        n -> "Số lượng: " + n
);

System.out.println(label.get()); // "Số lượng: 7"
~~~

`mapSupplier` trả một supplier mới: **chưa gọi `source.get()` ngay khi tạo chuỗi**. Khi gọi `label.get()`, nó lấy giá trị và dùng `transform`.

Có thể ghép bước mà bước sau tạo ra **một Supplier khác**:

~~~java
import java.util.function.Function;
import java.util.function.Supplier;

static <A, B> Supplier<B> flatMapSupplier(
        Supplier<A> first,
        Function<? super A, ? extends Supplier<B>> next
) {
    return () -> next.apply(first.get()).get();
}
~~~

Ví dụ:

~~~java
Supplier<Integer> selectRegion = () -> 2;

Supplier<String> regionName = flatMapSupplier(
        selectRegion,
        region -> () -> region == 2 ? "Miền Nam" : "Khu vực khác"
);

System.out.println(regionName.get()); // "Miền Nam"
~~~

Đây là trực giác tương tự `map` và `flatMap`: một phép biến đổi bình thường hoặc một bước **phụ thuộc giá trị trước đó**. Tuy nhiên, chữ ký chỉ cho phép ghép; để khẳng định có một Monad hợp luật, còn cần định nghĩa `pure` và quan hệ tương đương, rồi xem xét tác dụng phụ và số lần đánh giá khi biến đổi biểu thức.

### Ghép hai nguồn độc lập

~~~java
import java.util.function.BiFunction;
import java.util.function.Supplier;

static <A, B, C> Supplier<C> lift2Supplier(
        Supplier<A> left,
        Supplier<B> right,
        BiFunction<A, B, C> combine
) {
    return () -> combine.apply(left.get(), right.get());
}

Supplier<Integer> base = () -> 100;
Supplier<Integer> fee = () -> 20;

Supplier<Integer> total = lift2Supplier(base, fee, Integer::sum);
System.out.println(total.get()); // 120
~~~

Hai nguồn được **xác định trước** và phép kết hợp `combine` không cần chọn nguồn thứ hai dựa trên kết quả nguồn thứ nhất. Dù vậy, cài đặt `lift2Supplier` ở trên đánh giá `left.get()` **trước** `right.get()` theo thứ tự biểu thức Java và **không chạy song song**. Nếu nguồn có I/O, thứ tự tác dụng phụ là điều cần xem xét.

## 16. Chọn đúng giao diện: Supplier, Function, Consumer, Callable hay Runnable?

Các functional interface này đều giúp truyền hành vi, nhưng hợp đồng khác nhau:

| Giao diện | Phương thức trừu tượng | Khi dùng |
| --- | --- | --- |
| `Supplier<T>` | `T get()` | Cung cấp `T` không cần tham số |
| `Function<A,B>` | `B apply(A)` | Biến đổi một đầu vào thành một đầu ra |
| `Predicate<A>` | `boolean test(A)` | Kiểm tra điều kiện trên đầu vào |
| `Consumer<A>` | `void accept(A)` | Tiêu thụ đầu vào, không trả giá trị |
| `Runnable` | `void run()` | Công việc không đối số, không trả giá trị |
| `Callable<T>` | `T call() throws Exception` | Công việc không đối số, trả `T` và cho checked exception thoát |
| `ThrowingSupplier<T,E>` tự định nghĩa | `T get() throws E` | Cung cấp `T` với hợp đồng lỗi checked cụ thể |

Các lựa chọn dựa vào **hành vi mà API cần**:

- Nếu hàm cần dữ liệu đầu vào để tính, dùng `Function<A,B>` rõ hơn việc đóng gói đầu vào trong một `Supplier<B>` ở mọi nơi.
- Nếu chỉ cần hành động không có kết quả, dùng `Runnable` thay vì `Supplier<Void>` trả `null` theo quy ước.
- Nếu cần trả kết quả và để checked exception được khai báo, `Callable<T>` hoặc `ThrowingSupplier` phù hợp hơn `Supplier<T>`.
- Nếu phép tính là bất đồng bộ, hãy chọn **mô hình điều phối** như `CompletableFuture`, không giả định chỉ cần Supplier là đã bất đồng bộ.

Không nhất thiết phải tạo trừu tượng mới cho tất cả các API; các giao diện tiêu chuẩn đã đủ cho nhiều trường hợp.

## 17. Thiết kế ranh giới tác dụng phụ với Supplier

Xét một nghiệp vụ tạo câu chào từ cấu hình. Cách viết khó kiểm thử có thể vừa đọc tệp vừa xử lý chuỗi:

~~~java
// Phác họa không khuyến nghị:
// String greet() throws IOException {
//     return "Xin chào " + Files.readString(Path.of("name.txt"));
// }
~~~

Có thể tách phép biến đổi thuần và nguồn cung cấp dữ liệu:

~~~java
import java.util.function.Supplier;

static String greetingFor(String name) {
    return "Xin chào " + name.trim();
}

static String greetFrom(Supplier<String> nameSource) {
    return greetingFor(nameSource.get());
}
~~~

Khi kiểm thử phần nghiệp vụ, truyền supplier thuần:

~~~java
String testGreeting = greetFrom(() -> " Lan ");
System.out.println(testGreeting); // "Xin chào Lan"
~~~

Khi chạy trong sản phẩm, lớp I/O có thể tạo supplier đọc cấu hình theo chính sách lỗi của hệ thống:

~~~java
// Supplier<String> fromConfig = deferredRead(Path.of("name.txt"));
// String greeting = greetFrom(fromConfig);
~~~

Điểm mạnh là **`greetingFor` không biết I/O**, còn `greetFrom` là lớp điều phối, nơi `get()` được gọi. Điều đó giúp kiểm thử dễ hơn và làm ranh giới hiệu ứng minh bạch.

Nhưng `greetFrom` **không phải hàm thuần chỉ vì tham số là Supplier**; nếu `nameSource` đọc mạng hoặc thời gian, việc gọi nó vẫn có tác dụng phụ hoặc không ổn định. Để có lõi thật sự thuần, hãy đưa giá trị đã đọc vào `greetingFor` và giữ `get()` ở ranh giới.

## 18. Kiểm thử Supplier: đếm số lần, xác nhận trì hoãn và chính sách lỗi

Khi viết một API nhận Supplier, những câu hỏi quan trọng hơn “lambda có chạy được không?” là **khi nào và bao nhiêu lần** nó được gọi.

Ví dụ xác nhận `Optional.orElseGet` không tính fallback khi đã có giá trị:

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger attempts = new AtomicInteger();

Supplier<String> fallback = () -> {
    attempts.incrementAndGet();
    return "Mặc định";
};

String a = Optional.of("Đã có").orElseGet(fallback);
System.out.println(a);              // "Đã có"
System.out.println(attempts.get()); // 0

String b = Optional.<String>empty().orElseGet(fallback);
System.out.println(b);              // "Mặc định"
System.out.println(attempts.get()); // 1
~~~

Khi cần kiểm thử một lớp nhận factory, hãy dùng supplier giả tạo đối tượng có định danh hoặc đếm lượt tạo. Khi dùng memoizer, kiểm tra lần gọi đầu có khởi tạo; lần hai trả cùng nội dung; lỗi ở lần đầu có được retry hay cache theo hợp đồng. Khi supplier làm I/O, phải kiểm thử cả trường hợp thất bại, timeout hoặc hủy ở tầng điều phối.

Có thể lập bảng kiểm thử:

| Trường hợp | Kết quả cần xác minh |
| --- | --- |
| Tạo Supplier nhưng chưa gọi `get()` | Thân lambda chưa chạy |
| Gọi `get()` hai lần trên Supplier thường | Có thể tính hai lần |
| `Optional` có giá trị, gọi `orElseGet` | Không gọi fallback |
| `Optional` rỗng, gọi `orElseGet` | Gọi fallback |
| Factory được dùng cho hai yêu cầu | Có tạo hai đối tượng khác nhau nếu hợp đồng yêu cầu |
| Memoized Supplier tính thành công một lần | Các lần sau dùng kết quả lưu |
| Supplier có thể ném lỗi | Lỗi được lan truyền hoặc chuyển thành dữ liệu đúng chính sách |
| Supplier được chia sẻ giữa nhiều luồng | Có cơ chế an toàn nếu đụng vào mutable state |

Mọi kiểm thử về thứ tự và số lần gọi phải dựa vào **hợp đồng của API tiêu thụ Supplier**. Với pipeline Stream song song, không tự đặt một giả định quá mạnh về thứ tự hành động khi giao diện không cam kết nó.

## 19. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Supplier là một giá trị đã có.” | Supplier là **hành vi cung cấp** giá trị khi `get()` được gọi. |
| “Tạo Supplier luôn thực hiện phép tính bên trong.” | Với lambda, thân được trì hoãn đến `get()`; nhưng các biểu thức tính trước bên ngoài lambda vẫn đã chạy. |
| “Supplier tự cache kết quả.” | Không; memoization là chính sách riêng. |
| “Supplier luôn thuần vì không có tham số.” | Nó vẫn có thể đọc đồng hồ, I/O hoặc sửa trạng thái chia sẻ. |
| “Supplier luôn trả cùng một đối tượng.” | Có thể tạo mới mỗi lần, trả object chia sẻ hoặc cho kết quả thay đổi. |
| “Supplier là cách chạy đa luồng.” | Không; nó chỉ là giao diện `get()`; executor hay Future mới quyết định lập lịch. |
| “`orElse` và `orElseGet` chỉ khác cú pháp.” | Khác **thời điểm đánh giá fallback**. |
| “Stream.generate là danh sách vô hạn đã được tạo sẵn.” | Nó là nguồn có khả năng sinh phần tử theo nhu cầu; tiêu thụ vô hạn có thể không kết thúc. |
| “`List.copyOf` hoặc Supplier làm dữ liệu bất biến sâu.” | Bất biến còn phụ thuộc phần tử và các tham chiếu chia sẻ. |
| “Không khai báo `throws` tức Supplier không thể thất bại.” | Unchecked exception vẫn có thể xuất hiện; checked exception cần xử lý hoặc dùng giao diện riêng. |
| “Một Supplier factory luôn an toàn cho nhiều luồng.” | An toàn phụ thuộc cách cài đặt, trạng thái chia sẻ và hợp đồng của người sử dụng. |
| “Memoize một factory là tối ưu luôn đúng.” | Sai nếu người gọi cần đối tượng mới mỗi lần. |

## 20. Bài tập vận dụng

**Bài 1 — xác định kiểu.** Một API cần lấy giá trị cấu hình hiện hành nhưng không nhận tham số. Hãy viết một `Supplier<String>` và gọi `get()`. Nếu API cần tên cấu hình làm đầu vào, nên chuyển sang giao diện nào?

**Bài 2 — eager hay lazy?** Với `Optional.of("Lan")`, dự đoán số lần gọi `expensiveReport()` khi dùng `orElse(expensiveReport())` và `orElseGet(() -> expensiveReport())`. Giải thích vai trò của quy tắc đánh giá đối số Java.

**Bài 3 — trì hoãn không đồng nghĩa cache.** Viết `Supplier<Integer>` tăng một `AtomicInteger` mỗi lần `get()`. Sau ba lần gọi, giá trị cuối là gì? Có thể dùng kiểu nào nếu muốn chỉ tính một lần rồi tái sử dụng?

**Bài 4 — factory.** Dùng `Supplier<List<String>> factory = ArrayList::new` để tạo hai danh sách độc lập. Thử thay bằng `() -> sharedList`. Vì sao chữ ký vẫn đúng nhưng hợp đồng “đối tượng mới mỗi lần” bị vi phạm?

**Bài 5 — Stream.generate.** Viết một Stream lấy năm chuỗi `"X"` từ Supplier. Nếu bỏ `limit(5)` rồi gọi `toList()`, điều gì có thể xảy ra? Tại sao không nên mặc định dùng counter mutable chung trong `parallelStream`?

**Bài 6 — lỗi checked.** Viết `Supplier<String>` đọc `config.txt`. Tại sao không thể để `IOException` thoát trực tiếp khỏi thân lambda? Nêu hai lựa chọn: bọc thành `UncheckedIOException` hoặc dùng `ThrowingSupplier<String, IOException>`.

**Bài 7 — bất đồng bộ.** So sánh `Supplier<String> job = () -> expensiveReport()` với `CompletableFuture.supplyAsync(job)`. Công việc được khởi tạo ở thời điểm nào? `join()` có vai trò gì?

**Bài 8 — đánh đổi memoization.** Với một Supplier đọc tỷ giá có thể thay đổi sau mỗi phút, điều gì sai nếu cache kết quả vô thời hạn? Đề xuất chính sách thời gian sống hoặc làm mới phù hợp.

**Bài 9 — hợp thành.** Viết `mapSupplier` chuyển `Supplier<Integer>` thành `Supplier<String>` bằng hàm định dạng. Hàm nguồn được gọi ở lúc tạo supplier mới hay lúc gọi `get()` của supplier mới?

**Bài 10 — ranh giới hiệu ứng.** Tách một hàm “đọc cấu hình rồi tạo câu chào” thành (a) hàm thuần `greetingFor(String)` và (b) lớp dùng `Supplier<String>` để lấy nội dung. Lớp nào có thể chứa I/O? Việc dùng Supplier có tự bảo đảm lớp điều phối thuần không?

**Bài 11 — song song và tài nguyên.** Một Supplier trả kết nối database mới trong mỗi `get()` nhưng bên nhận không bao giờ đóng kết nối. Lỗi gì có thể xảy ra? Cần bổ sung hợp đồng gì ngoài kiểu `Supplier<Connection>`?

**Gợi ý đối chiếu:** Bài 1: `Supplier<String>` khi không có tham số, `Function<String,String>` khi cần tên khóa. Bài 2: `orElse` tính fallback ngay; `orElseGet` không gọi khi có giá trị. Bài 3: số đếm tiến tới `3`; memoizer cần chính sách cache rõ. Bài 4: method reference tạo mới; supplier dùng `sharedList` trả cùng tham chiếu. Bài 5: `Stream.generate(() -> "X").limit(5).toList()`, thiếu giới hạn có thể không kết thúc/tiêu thụ tài nguyên vô hạn. Bài 6: SAM `get()` không khai báo checked exception. Bài 7: `supplyAsync` lập lịch khi gọi; `join()` chờ và lấy kết quả. Bài 8: cần TTL/invalidation hoặc đọc trực tiếp theo yêu cầu. Bài 9: nguồn chạy khi `get()` supplier mới. Bài 10: I/O ở lớp điều phối, Supplier không bảo đảm purity. Bài 11: rò tài nguyên; cần vòng đời acquire/use/release hoặc `try-with-resources` phù hợp.

---

**Ghi nhớ:** `Supplier<T>` là một **giao diện hàm không đối số trả `T`**, rất hữu ích để cung cấp giá trị, đóng gói factory hoặc trì hoãn phép tính đến khi người dùng gọi `get()`. `Optional.orElseGet` và `Stream.generate` minh họa những cách sử dụng phổ biến. Nhưng **trì hoãn không đồng nghĩa với memoization, tính thuần hay bất đồng bộ**: số lần chạy, tác dụng phụ, lỗi, chia sẻ trạng thái và quản lý tài nguyên đều phụ thuộc hợp đồng của supplier và API tiêu thụ nó. Hãy dùng `Supplier` khi việc **ai được quyết định lúc lấy giá trị** thực sự có ích cho thiết kế, đồng thời giữ lõi nghiệp vụ thuần và ranh giới thực hiện I/O rõ ràng.
