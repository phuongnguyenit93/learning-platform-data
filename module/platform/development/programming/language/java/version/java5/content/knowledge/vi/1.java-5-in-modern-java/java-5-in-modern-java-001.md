# Vai trò của Java 5 trong nền tảng ngôn ngữ và thư viện Java

> **Phạm vi:** Java 5 (J2SE 5.0) đã đặt nền móng cho cách viết Java có kiểu dữ liệu rõ ràng, dễ bảo trì và an toàn hơn khi lập trình đồng thời. Bài này tập trung vào **những cơ chế còn thiết thực trong Java hiện đại**: generics, enum, annotation, vòng lặp for-each, boxing/unboxing, varargs, Collections Framework, Executor/Future, khóa, atomic và Java Memory Model (JMM). Những ví dụ sử dụng cú pháp Java hiện đại khi phù hợp; phần nào ra đời sau Java 5 sẽ được chỉ rõ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao Java 5 là bước ngoặt về hệ thống kiểu, API thư viện và lập trình đồng thời.
2. Dùng generics, wildcard, enum, annotation, for-each, boxing và varargs đúng ngữ cảnh.
3. Chọn các cấu trúc dữ liệu và tiện ích từ thư viện Java phù hợp với nhu cầu thực tế.
4. Tổ chức công việc đồng thời bằng `ExecutorService`, `Callable`, `Future` và hiểu giới hạn của chúng.
5. Phân biệt `synchronized`, `Lock`, kiểu atomic và các quan hệ *happens-before* trong Java Memory Model.
6. Nhận ra ranh giới giữa **nền tảng xuất hiện ở Java 5** và **cách sử dụng đã được cải tiến ở các phiên bản sau**.

## 2. Java 5 thay đổi điều gì?

Java 5 được phát hành năm 2004 với tên J2SE 5.0. Trước và sau mốc này, Java vẫn có lớp, giao diện, đa hình, ngoại lệ và collections. Điểm khác biệt lớn là Java 5 bổ sung một số công cụ giúp trình biên dịch kiểm tra lỗi sớm hơn, làm API biểu đạt ý định rõ hơn và chuẩn hóa việc quản lý nhiều luồng.

| Nền tảng | Được đưa vào hoặc thay đổi quan trọng từ Java 5 | Vì sao vẫn cần trong Java hiện đại |
|---|---|---|
| **Generics** | Kiểu tham số hóa, phương thức generic, wildcard | Kiểm tra kiểu lúc biên dịch; là cơ sở của collections và vô số API |
| **Enhanced for** | Cú pháp `for (T x : source)`, giao diện `Iterable` | Duyệt mảng, collection dễ đọc và giảm lỗi chỉ số |
| **Enum** | Kiểu liệt kê có ngữ nghĩa và hành vi | Biểu diễn tập giá trị hữu hạn an toàn hơn chuỗi/hằng số rời |
| **Annotation** | Metadata gắn với mã nguồn, khai báo và xử lý annotation | Hỗ trợ trình biên dịch, kiểm thử, thư viện/framework và xử lý lúc build/runtime |
| **Autoboxing / unboxing** | Chuyển đổi tự động giữa primitive và wrapper | Giúp dùng giá trị số/boolean trong generics, nhưng cần hiểu `null` và chi phí |
| **Varargs** | Tham số có độ dài biến đổi `T...` | Thiết kế API gọn cho số lượng đối số thay đổi |
| **Collections Framework** | Bổ sung generics, `Queue`, `PriorityQueue`, `EnumSet`, `EnumMap` | Dùng cấu trúc dữ liệu có kiểu rõ ràng và đúng mục đích |
| **`java.util.concurrent`** | Executor, Future, concurrent collections, lock, atomic, đồng bộ hóa cấp cao | Nền tảng của xử lý tác vụ, chia sẻ dữ liệu và phối hợp luồng |
| **Java Memory Model** | Cập nhật quy tắc bộ nhớ theo JSR 133 | Giải thích *visibility*, *ordering*, *synchronization* và tính đúng đắn khi đồng thời |
| **API tiện ích** | `StringBuilder`, `Formatter`, `String.format`, `Scanner` | Vẫn hữu ích khi xây dựng chuỗi, định dạng hoặc đọc dữ liệu đầu vào |

**Phân biệt lịch sử với cách dùng hiện nay:** cú pháp diamond `new ArrayList<>()` đến từ Java 7; lambda, Stream, `CompletableFuture`, `removeIf` đến từ Java 8; `List.of` đến từ Java 9; `var` cho biến cục bộ đến từ Java 10; virtual threads được chuẩn hóa ở Java 21. Chúng có thể kết hợp với nền tảng Java 5, nhưng không phải tính năng do Java 5 giới thiệu.

## 3. Generics: làm cho kiểu dữ liệu trở thành một phần của hợp đồng API

### 3.1. Kiểu tham số hóa và kiểm tra lúc biên dịch

Generics cho phép biểu đạt “danh sách chứa `String`”, “map từ mã tới số lượng”, hoặc “tác vụ trả về `Integer`” ngay trong chữ ký kiểu:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.HashMap;

List<String> emails = new ArrayList<>();
emails.add("dev@example.com");
// emails.add(123); // Lỗi biên dịch: phần tử phải là String

Map<String, Integer> inventory = new HashMap<>();
inventory.put("book", 12);
Integer quantity = inventory.get("book");
~~~

Lợi ích chính là **phát hiện lỗi kiểu sớm**, tự ghi lại hợp đồng dữ liệu trong API và giảm việc ép kiểu thủ công. `List<String>` không có nghĩa là JVM tạo một lớp riêng cho danh sách chuỗi.

### 3.2. Type erasure và những điều cần nhớ

Java triển khai generics chủ yếu bằng *type erasure*: thông tin kiểu được kiểm tra khi biên dịch, còn nhiều kiểu tham số được xóa/chuyển về kiểu giới hạn tương ứng trong mã thực thi. Vì vậy:

- Không thể viết `new T()` chỉ dựa trên tham số kiểu `T`; hãy truyền nhà máy tạo đối tượng hoặc `Supplier<T>` khi cần.
- Không thể viết `new List<String>[10]` vì mảng và generics có quy tắc kiểu khác nhau; thông thường dùng `List<List<String>>`.
- Không thể kiểm tra `value instanceof List<String>`; có thể kiểm tra `value instanceof List<?>` rồi kiểm tra phần tử nếu cần.
- Tránh sử dụng **raw type** như `List` không có tham số kiểu trong mã mới: nó bỏ qua một phần kiểm tra kiểu và có thể dẫn tới `ClassCastException`.
- Generics không nhận primitive làm tham số: dùng `List<Integer>`, không phải `List<int>`.

*Type erasure* không đồng nghĩa mọi thông tin generics biến mất khỏi mọi loại metadata: một số chữ ký generic vẫn có thể được đọc qua reflection. Điều không có là việc JVM phân biệt `List<String>` và `List<Integer>` như hai lớp runtime riêng biệt.

### 3.3. Wildcard, bất biến kiểu và nguyên tắc PECS

`List<Integer>` **không phải** là kiểu con của `List<Number>`. Nếu điều đó được cho phép, mã có thể thêm `Double` vào danh sách vốn chỉ nhận `Integer`.

Hai wildcard thường gặp:

| Kiểu | Có thể làm gì an toàn? | Mục đích |
|---|---|---|
| `List<? extends Number>` | Đọc phần tử dưới dạng `Number`; không thêm `Integer`/`Double` mới | **Producer**: nguồn cung cấp dữ liệu |
| `List<? super Integer>` | Thêm `Integer`; đọc ra dưới dạng `Object` nếu chưa biết kiểu chính xác | **Consumer**: nơi nhận dữ liệu |

Đó là nguyên tắc **PECS — Producer Extends, Consumer Super**. Ví dụ phương thức sao chép bằng cách *thêm* vào danh sách đích:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class GenericCopyExample {
    static <T> void appendAll(
            List<? super T> destination,
            Iterable<? extends T> source) {
        for (T item : source) {
            destination.add(item);
        }
    }

    public static void main(String[] args) {
        List<Integer> inputs = Arrays.asList(1, 2, 3);
        List<Number> numbers = new ArrayList<>();
        appendAll(numbers, inputs);
        System.out.println(numbers); // [1, 2, 3]
    }
}
~~~

**Khi nào dùng?** Dùng `T` khi cần liên hệ kiểu dữ liệu giữa tham số, đầu vào và kết quả. Dùng `? extends T` cho nguồn chỉ đọc theo hướng API; `? super T` cho đích nhận giá trị. Tránh thêm wildcard vào mọi chữ ký nếu nó không giúp biểu đạt hợp đồng.

## 4. Enhanced for và `Iterable`: duyệt dữ liệu theo ý nghĩa

Vòng lặp for-each hoạt động với **mảng** và các đối tượng triển khai `Iterable`. Nó diễn đạt “xử lý từng phần tử” mà không buộc người đọc tập trung vào chỉ số:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Map;

List<String> names = Arrays.asList("An", "Bình", "Chi");
for (String name : names) {
    System.out.println(name);
}

int[] scores = {8, 9, 10};
for (int score : scores) {
    System.out.println(score);
}

// Duyệt map qua tập các entry:
for (Map.Entry<String, Integer> entry : Map.of("a", 1, "b", 2).entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
~~~

`Map.of` trong ví dụ là API Java 9; cấu trúc `for-each` và `Map.Entry` được dùng độc lập với API tạo map.

**Giới hạn cần nhớ:** for-each không trực tiếp cung cấp chỉ số. Tránh thay đổi cấu trúc collection (như xóa phần tử khỏi `ArrayList`) bằng `list.remove(...)` trong lúc đang for-each vì thường gây `ConcurrentModificationException`. Nếu mục đích là lọc, `list.removeIf(predicate)` (Java 8+) thường rõ ràng hơn; nếu cần kiểm soát từng bước, dùng `Iterator` và `Iterator.remove()`. For-each không tự biến thao tác trên collection thành thread-safe.

## 5. Enum: mô hình hóa tập trạng thái hữu hạn

`enum` là một kiểu có các hằng số được định nghĩa trước. Khác với chuỗi ký tự dùng làm mã trạng thái, compiler biết đâu là giá trị hợp lệ; một enum còn có trường, constructor, phương thức và có thể thực thi giao diện.

~~~java
public enum OrderStatus {
    NEW("Mới tạo"),
    PAID("Đã thanh toán"),
    SHIPPED("Đã giao vận");

    private final String displayName;

    OrderStatus(String displayName) {
        this.displayName = displayName;
    }

    public String displayName() {
        return displayName;
    }
}

// Dùng:
OrderStatus status = OrderStatus.PAID;
System.out.println(status.displayName());
~~~

Khi lưu tập các enum, hai cấu trúc chuyên dụng vẫn rất hữu ích:

~~~java
import java.util.EnumMap;
import java.util.EnumSet;

enum Permission { READ, WRITE, DELETE }

EnumSet<Permission> allowed = EnumSet.of(Permission.READ, Permission.WRITE);
boolean canWrite = allowed.contains(Permission.WRITE);

EnumMap<Permission, String> descriptions = new EnumMap<>(Permission.class);
descriptions.put(Permission.READ, "Được xem");
descriptions.put(Permission.WRITE, "Được sửa");
~~~

`EnumSet` biểu diễn tập giá trị enum, `EnumMap` ánh xạ từ khóa enum tới giá trị. Chúng cho hợp đồng kiểu rõ ràng và thường hiệu quả hơn khi sử dụng cấu trúc tổng quát với khóa enum.

**Ứng dụng:** trạng thái nghiệp vụ, quyền, loại sự kiện, cấp độ ưu tiên hoặc tập lựa chọn đóng. Không dùng enum cho danh mục thay đổi liên tục theo dữ liệu trong cơ sở dữ liệu hoặc cấu hình.

## 6. Annotation: metadata có cấu trúc

Annotation mô tả thêm thông tin gắn với lớp, phương thức, trường, tham số... Các annotation phổ biến như `@Override`, `@Deprecated` và `@SuppressWarnings` phục vụ mục đích khác nhau:

- `@Override` yêu cầu compiler kiểm tra phương thức thực sự ghi đè/triển khai theo quy tắc ngôn ngữ hiện hành.
- `@Deprecated` đánh dấu API không còn được khuyến khích cho mã mới; cần xem tài liệu để chọn API thay thế.
- `@SuppressWarnings` tắt cảnh báo cụ thể trong phạm vi nhỏ có lý do; không nên dùng để che lỗi kiểu.

Có thể khai báo annotation riêng bằng `@interface`, điều chỉnh nơi được gắn bằng `@Target` và độ lưu giữ bằng `@Retention`:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Audited {
    String action();
}

final class PaymentService {
    @Audited(action = "complete-payment")
    void complete() {
        // Thực thi nghiệp vụ.
    }
}
~~~

**Điểm then chốt:** việc gắn `@Audited` **không tự động ghi audit log**. Cần một thành phần đọc annotation (ví dụ qua reflection, annotation processor hoặc cơ chế của framework) rồi thực thi hành vi tương ứng. `RetentionPolicy.SOURCE` chỉ tồn tại trong nguồn; `CLASS` có trong class file nhưng mặc định không sẵn cho reflection runtime; `RUNTIME` cho phép đọc bằng reflection. Chọn thời điểm xử lý phù hợp với mục tiêu của annotation.

## 7. Autoboxing, unboxing và varargs: cú pháp gọn nhưng có chi phí

### 7.1. Primitive và wrapper

Java 5 cho phép chuyển đổi tự động giữa kiểu primitive và lớp wrapper tương ứng, chẳng hạn `int` ↔ `Integer`, `long` ↔ `Long`, `boolean` ↔ `Boolean`:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> scores = new ArrayList<>();
scores.add(10);              // Boxing: int -> Integer
int first = scores.get(0);   // Unboxing: Integer -> int

Integer optionalCount = null;
// int count = optionalCount; // Ném NullPointerException khi unboxing.
~~~

Các quy tắc thực tế:

1. **Primitive** phù hợp cho dữ liệu luôn có giá trị và tính toán số học thường xuyên. **Wrapper** dùng khi API cần object, generics hoặc cần đại diện cho giá trị không có bằng `null`.
2. So sánh giá trị wrapper bằng `equals` (sau khi xử lý `null` thích hợp), tránh dùng `==` để suy ra hai giá trị số có bằng nhau hay không vì `==` trên hai object kiểm tra đồng nhất tham chiếu.
3. Trong vòng lặp lớn, boxing/unboxing có thể sinh object, tăng cấp phát hoặc ảnh hưởng hiệu năng; chọn kiểu dựa trên đặc điểm dữ liệu và đo đạc khi cần.
4. Unboxing một wrapper bằng `null` gây `NullPointerException` kể cả khi cú pháp không thể hiện lời gọi phương thức nào.

### 7.2. Varargs: tham số số lượng biến đổi

Varargs giúp khai báo phương thức nhận số lượng đối số thay đổi. Tham số varargs phải đứng **cuối danh sách tham số**, và bên trong phương thức nó là một mảng:

~~~java
public class TotalExample {
    static long total(int... amounts) {
        long sum = 0;
        for (int amount : amounts) {
            sum += amount;
        }
        return sum;
    }

    public static void main(String[] args) {
        System.out.println(total());          // 0
        System.out.println(total(10, 20, 30)); // 60
        int[] batch = {7, 8};
        System.out.println(total(batch));      // 15
    }
}
~~~

Varargs hữu ích cho API tiện ích, định dạng, logging và thao tác có số đối số ít/biến thiên. Tránh lạm dụng nếu số lượng và cấu trúc dữ liệu đã là một `Collection` rõ ràng. Đặc biệt, varargs mang kiểu generic có thể tạo rủi ro *heap pollution*; nên tránh thao tác không an toàn với mảng varargs kiểu tham số hóa.

### 7.3. Static import

`import static` cũng xuất hiện trong Java 5. Nó giúp gọi hằng số hoặc phương thức static thường dùng mà không lặp tên lớp, ví dụ `import static java.lang.Math.max;` rồi gọi `max(a, b)`. Chỉ dùng khi tên vẫn rõ nguồn gốc; việc nhập quá nhiều tên static có thể làm code khó đọc.

## 8. Collections Framework: một hợp đồng kiểu xuyên suốt

Java 5 đã **bổ sung generics cho các API collection sẵn có** và giới thiệu thêm một số cấu trúc. Quan trọng là hiểu chọn cấu trúc theo ngữ nghĩa, không chỉ chọn theo thói quen:

| Nhu cầu | API phù hợp | Lưu ý |
|---|---|---|
| Danh sách theo thứ tự, truy cập bằng chỉ số | `List<E>`, thường là `ArrayList<E>` | Giữ thứ tự, cho phép phần tử trùng |
| Tập giá trị không trùng | `Set<E>`, thường là `HashSet<E>` | Không dựa vào thứ tự duyệt của `HashSet` |
| Tra cứu theo khóa | `Map<K,V>`, thường là `HashMap<K,V>` | `Map` không kế thừa `Collection` |
| Hàng đợi xử lý theo thứ tự ưu tiên | `Queue<E>`, `PriorityQueue<E>` | `PriorityQueue` dựa trên ưu tiên, không đảm bảo thứ tự FIFO thường |
| Tập phần tử là enum | `EnumSet<E>` | Tối ưu cho miền giá trị enum |
| Bảng tra có khóa là enum | `EnumMap<K,V>` | Khóa phải thuộc cùng một kiểu enum |
| Luồng công việc có nhu cầu chờ/phối hợp | `BlockingQueue<E>` | Thuộc `java.util.concurrent`; có các thao tác chờ hoặc giới hạn dung lượng |
| Map được truy cập từ nhiều luồng | `ConcurrentHashMap<K,V>` | Hỗ trợ thao tác đồng thời; không chấp nhận khóa/giá trị `null` |

Các interface như `List`, `Set`, `Map` vẫn là nền tảng thiết kế API. Khi khai báo biến, tham số hoặc kiểu trả về, ưu tiên **interface thích hợp** nếu không cần đặc tính của implementation:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> tasks = new ArrayList<>();
tasks.add("review");
tasks.add("build");
~~~

Tính bất biến của dữ liệu là một quyết định riêng: khai báo biến `final` không khiến đối tượng `List` trở thành immutable. Các API như `List.of` (Java 9+) tạo collection không cho phép sửa; `Collections.unmodifiableList` cung cấp **view không cho sửa qua view**, nhưng dữ liệu nền vẫn có thể thay đổi nếu bên khác giữ tham chiếu tới collection gốc.

Ngoài collections, `StringBuilder` vẫn là lựa chọn cơ bản khi nối nhiều chuỗi trong cùng một luồng; `String.format`/`Formatter` hữu dụng để định dạng; `Scanner` phù hợp cho đầu vào dạng token đơn giản. Chọn chúng theo mục đích hiện tại, không cần học các mẫu lập trình đã lỗi thời chỉ vì chúng tồn tại cùng thời Java 5.

## 9. `ExecutorService`, `Callable`, `Future`: tổ chức công việc đồng thời

### 9.1. Tách “tác vụ” khỏi “luồng thực thi”

`Executor` biểu đạt nơi nhận công việc; `ExecutorService` bổ sung quản lý vòng đời, nộp tác vụ và nhận kết quả:

- `Runnable` biểu diễn tác vụ không trả về giá trị.
- `Callable<V>` biểu diễn tác vụ trả về `V` và có thể ném ngoại lệ.
- `submit` gửi tác vụ và thường trả về `Future<V>`.
- `Future.get()` đợi kết quả; bản có timeout giới hạn thời gian đợi.
- `cancel(true)` yêu cầu hủy và cho phép ngắt luồng thực thi nếu phù hợp; **không bảo đảm** tác vụ sẽ dừng ngay.
- `shutdown()` ngừng nhận việc mới và cho phép việc đã nhận tiếp tục; **không tự đợi** tất cả tác vụ kết thúc.

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class FutureExample {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        Future<Integer> result = pool.submit(() -> 21 * 2);
        // Lambda ở trên có từ Java 8; ExecutorService/Future có từ Java 5.

        try {
            int answer = result.get(2, TimeUnit.SECONDS);
            System.out.println(answer); // 42
        } catch (TimeoutException e) {
            result.cancel(true);
            System.err.println("Tác vụ vượt thời gian chờ");
        } catch (InterruptedException e) {
            result.cancel(true);
            Thread.currentThread().interrupt(); // Khôi phục cờ interrupt.
        } catch (ExecutionException e) {
            throw new IllegalStateException("Tác vụ thất bại", e.getCause());
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Trong mã thực tế, cần chọn chính sách chờ kết thúc, dừng tác vụ và ghi nhận lỗi phù hợp. `Future.get` là lời gọi blocking; không nên đợi vô hạn một tác vụ có thể treo. `Executors.newFixedThreadPool` tiện để minh họa nhưng dùng hàng đợi tác vụ không giới hạn theo mặc định; hệ thống nhận tải không kiểm soát nên cân nhắc `ThreadPoolExecutor` với hàng đợi có giới hạn và chính sách từ chối phù hợp.

### 9.2. Từ Java 5 đến mô hình đồng thời hiện đại

Java 5 cung cấp **hợp đồng nền tảng** về tác vụ, kết quả, hủy và quản lý vòng đời. Các phiên bản sau đưa ra cách tổ chức khác:

| Tình huống | Công cụ có thể chọn hôm nay | Mối liên hệ với Java 5 |
|---|---|---|
| Vài tác vụ nền, cần kết quả blocking | `ExecutorService` + `Future` | Mô hình cơ bản từ Java 5 |
| Cần ghép chuỗi kết quả bất đồng bộ | `CompletableFuture` (Java 8+) | Mở rộng tư duy nhận kết quả từ tác vụ |
| Nhiều tác vụ I/O blocking độc lập | Virtual threads (Java 21+) khi phù hợp | Vẫn dựa trên nền tảng tác vụ và đồng bộ hóa của Java |
| Cần bảo vệ dữ liệu chung | `synchronized`, `Lock`, atomic, concurrent collections | JMM và thư viện đồng thời vẫn quyết định tính đúng đắn |

Không có một API tối ưu cho mọi trường hợp. Chọn theo mức độ blocking, giới hạn tài nguyên, cơ chế hủy, nhu cầu phối hợp kết quả và khả năng vận hành.

## 10. Các công cụ đồng thời vẫn quan trọng

### 10.1. `ReentrantLock`: khóa tường minh

`ReentrantLock` cung cấp các khả năng như `tryLock`, khóa có timeout hoặc khóa có thể chờ theo hướng ngắt được. Khi dùng `lock()`, luôn giải phóng trong `finally`:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class Balance {
    private final Lock lock = new ReentrantLock();
    private long amount;

    void deposit(long value) {
        if (value < 0) {
            throw new IllegalArgumentException("value phải không âm");
        }
        lock.lock();
        try {
            amount += value;
        } finally {
            lock.unlock();
        }
    }

    long current() {
        lock.lock();
        try {
            return amount;
        } finally {
            lock.unlock();
        }
    }
}
~~~

`synchronized` vẫn là lựa chọn tốt khi cần bảo vệ một đoạn mã ngắn, đơn giản; `Lock` phù hợp khi cần khả năng kiểm soát bổ sung. Cả hai chỉ có tác dụng nếu **mọi đường truy cập tới trạng thái chung** đều tuân thủ cùng quy ước đồng bộ hóa.

### 10.2. Atomic: cập nhật một biến mà không cần khóa tường minh

Các kiểu trong `java.util.concurrent.atomic` (ví dụ `AtomicInteger`, `AtomicLong`, `AtomicReference`) cung cấp thao tác atomic và các phương thức như `compareAndSet`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

final class Counter {
    private final AtomicInteger completed = new AtomicInteger();

    void markCompleted() {
        completed.incrementAndGet();
    }

    int completedCount() {
        return completed.get();
    }
}
~~~

`AtomicInteger.incrementAndGet()` là một thao tác cập nhật atomic, khác với phép `count++` trên biến `volatile`. Tuy nhiên, **nhiều thao tác atomic riêng lẻ không tự động tạo thành một giao dịch atomic**. Nếu cần giữ bất biến giữa nhiều trường, hãy thiết kế khóa, đối tượng bất biến, hoặc cơ chế đồng bộ hóa thích hợp.

### 10.3. Concurrent collections và tiện ích phối hợp

- `ConcurrentHashMap` phù hợp cho nhiều luồng cập nhật/đọc map; các phương thức kết hợp như `compute` hoặc `computeIfAbsent` (API được bổ sung về sau) hỗ trợ các thao tác theo khóa. Không giả định chuỗi `containsKey` rồi `put` riêng rẽ là một thao tác atomic.
- `BlockingQueue` hỗ trợ hàng đợi producer–consumer. Loại có giới hạn dung lượng như `ArrayBlockingQueue` giúp thể hiện *backpressure*: producer có thể phải đợi khi hàng đợi đầy.
- `CountDownLatch` cho một hoặc nhiều luồng đợi một tập sự kiện hoàn tất; latch dùng một lần.
- `Semaphore` giới hạn số lượt truy cập đồng thời vào tài nguyên.
- `CyclicBarrier` phối hợp một nhóm luồng gặp nhau ở một mốc; chỉ nên dùng khi bài toán thực sự cần đồng bộ theo vòng.
- `CopyOnWriteArrayList` phù hợp với tập dữ liệu ít ghi, đọc nhiều; mỗi lần ghi có chi phí sao chép cấu trúc nền.

Đừng dùng concurrent collection như một cách thay thế toàn bộ thiết kế đồng thời: tính an toàn của **một lời gọi** không mặc nhiên đảm bảo tính atomic của **cả quy trình nghiệp vụ**.

## 11. Java Memory Model (JMM): lý do các thao tác đồng thời đúng hoặc sai

JMM định nghĩa cách các luồng quan sát đọc/ghi dữ liệu chung, bao gồm tính **hiển thị (visibility)**, **thứ tự (ordering)** và các bảo đảm khi đồng bộ hóa. Bản sửa đổi từ Java 5 (JSR 133) là nền tảng để hiểu hành vi đồng thời của Java hiện đại.

### 11.1. *Happens-before* là gì?

Khi một hành động A *happens-before* B, các hiệu ứng bộ nhớ của A được bảo đảm hiển thị cho B theo quy tắc JMM. Đây là **quan hệ bảo đảm về thứ tự và hiển thị**, không đơn thuần là nhận xét “A có vẻ chạy trước B theo thời gian”.

Các quan hệ quan trọng:

| Cơ chế | Bảo đảm cần ghi nhớ |
|---|---|
| Thứ tự trong cùng luồng | Các hành động theo thứ tự chương trình tạo quan hệ happens-before |
| `synchronized` | Mở khóa monitor happens-before lần khóa tiếp theo trên cùng monitor |
| `Lock` | Cơ chế lock/unlock có hiệu ứng bộ nhớ tương đương quy tắc khóa |
| `volatile` | Ghi volatile happens-before lần đọc volatile kế tiếp trên cùng biến theo thứ tự đồng bộ hóa |
| `Thread.start()` | Hành động trước việc start được nhìn thấy theo bảo đảm của luồng được khởi động |
| `Thread.join()` thành công | Hành động trong luồng đã kết thúc happens-before phần tiếp tục sau join |
| `ExecutorService` và `Future` | Hành động trước khi nộp tác vụ happens-before tác vụ; hành động của tác vụ happens-before phần xử lý sau khi nhận kết quả qua `Future.get()` |
| Trường `final` | Có quy tắc khởi tạo/hiển thị đặc biệt khi đối tượng được xây dựng đúng, không để `this` thoát trong constructor |

Quan hệ *happens-before* có tính bắc cầu: nếu A happens-before B và B happens-before C thì A happens-before C.

### 11.2. `volatile` giải quyết visibility, không thay thế mọi dạng atomicity

~~~java
final class WorkerFlag {
    private volatile boolean running = true;

    void stop() {
        running = false;
    }

    void doWork() {
        while (running) {
            performOneUnit();
        }
    }

    private void performOneUnit() {
        // Một đơn vị công việc không chặn vô hạn.
    }
}
~~~

Trong ví dụ này, `volatile` giúp luồng chạy `doWork()` thấy thay đổi của cờ `running`. Nếu công việc có thể block lâu, cần thêm cơ chế ngắt/hủy phù hợp; kiểm tra cờ không tự đánh thức một lời gọi đang chờ I/O hoặc khóa.

So sánh:

~~~java
private volatile int count;

void increment() {
    count++; // KHÔNG atomic: gồm đọc, cộng và ghi.
}
~~~

Muốn nhiều luồng tăng biến đếm an toàn, dùng `AtomicInteger.incrementAndGet()` hoặc bảo vệ toàn bộ thao tác bằng `synchronized`/`Lock`. Dùng `volatile` cho một tham chiếu cũng **không** tự làm tất cả trường có thể thay đổi bên trong đối tượng được tham chiếu trở nên thread-safe.

### 11.3. Tại sao race condition nguy hiểm?

Hai luồng cùng sửa một biến không được bảo vệ có thể ghi đè cập nhật của nhau hoặc nhìn thấy trạng thái không nhất quán. Một bài toán đúng trong thử nghiệm ít luồng vẫn có thể sai khi chạy thật vì thứ tự thực thi và tối ưu hóa có thể khác.

Để xử lý dữ liệu chung, hãy chọn một chiến lược rõ ràng:

1. **Không chia sẻ trạng thái mutable** nếu không cần: truyền dữ liệu bất biến hoặc kết quả qua lời gọi/tác vụ.
2. **Một biến độc lập:** cân nhắc kiểu atomic.
3. **Nhiều trường có bất biến chung:** sử dụng cùng một khóa hoặc cấu trúc dữ liệu có thao tác phù hợp.
4. **Trao đổi giữa producer/consumer:** dùng `BlockingQueue` hoặc cơ chế trao đổi đã được đồng bộ hóa.
5. **Kết quả của một tác vụ:** dùng `Future.get` và xử lý timeout, hủy, ngoại lệ, ngắt.

## 12. Ví dụ tổng hợp: thống kê tác vụ bằng các nền tảng Java 5

Ví dụ sau kết hợp **generic collection**, **enum**, **for-each**, **`EnumMap`**, **`ExecutorService`**, **`Future`** và **`AtomicInteger`. Nó dùng lambda và diamond để có cú pháp gọn trên Java hiện đại (lambda thuộc Java 8; diamond thuộc Java 7).

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class Java5FoundationsDemo {
    enum Priority { NORMAL, HIGH }

    static final class Job {
        final String id;
        final Priority priority;

        Job(String id, Priority priority) {
            this.id = id;
            this.priority = priority;
        }
    }

    public static void main(String[] args) {
        List<Job> jobs = Arrays.asList(
                new Job("J01", Priority.NORMAL),
                new Job("J02", Priority.HIGH),
                new Job("J03", Priority.HIGH)
        );

        Map<Priority, Integer> byPriority = new EnumMap<>(Priority.class);
        for (Job job : jobs) {
            Integer previous = byPriority.get(job.priority);
            byPriority.put(job.priority, previous == null ? 1 : previous + 1);
        }

        AtomicInteger completed = new AtomicInteger();
        ExecutorService pool = Executors.newFixedThreadPool(2);
        List<Future<String>> outcomes = new ArrayList<>();

        try {
            for (Job job : jobs) {
                outcomes.add(pool.submit(() -> {
                    // Trong thực tế: thực hiện công việc của job.
                    completed.incrementAndGet();
                    return job.id + " (" + job.priority + ")";
                }));
            }

            for (Future<String> outcome : outcomes) {
                System.out.println("Done: " + outcome.get());
            }
            System.out.println("Counts: " + byPriority);
            System.out.println("Completed: " + completed.get());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            for (Future<String> outcome : outcomes) {
                outcome.cancel(true);
            }
        } catch (ExecutionException e) {
            for (Future<String> outcome : outcomes) {
                outcome.cancel(true);
            }
            throw new IllegalStateException("Job failed", e.getCause());
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Đọc ví dụ theo các tầng:

- `List<Job>` cho phép compiler kiểm tra kiểu tác vụ; không cần ép kiểu khi duyệt.
- `Priority` đảm bảo chỉ có các mức ưu tiên đã định nghĩa; `EnumMap` diễn đạt rõ loại khóa.
- `for-each` áp dụng cho danh sách đầu vào và danh sách `Future`.
- `ExecutorService` nhận việc; `Future<String>` mô tả kết quả có kiểu.
- `AtomicInteger` đảm bảo các lần tăng bộ đếm từ các luồng khác nhau không làm mất cập nhật.
- `Future.get()` chờ đến khi từng tác vụ tương ứng xong; thứ tự in kết quả đi theo danh sách `Future` chứ không nhất thiết là thứ tự hoàn thành thực tế của các tác vụ.

Ở đây, `byPriority` được xây dựng trên **một luồng** trước khi nộp công việc nên không cần cơ chế đồng bộ hóa riêng. Nếu nhiều luồng cùng cập nhật map, phải thiết kế lại quyền sở hữu dữ liệu hoặc chọn cấu trúc và thao tác đồng thời thích hợp. Ví dụ có tập tác vụ hữu hạn; đối với hệ thống phục vụ yêu cầu liên tục, cần bổ sung giới hạn tải, xử lý timeout, giám sát và chính sách đóng tài nguyên.

## 13. Chọn gì trong Java hiện đại?

| Khi bạn cần | Lựa chọn thường hợp lý | Sai lầm cần tránh |
|---|---|---|
| API nhận/trả về collection có kiểu | Generics với `List<T>`, `Map<K,V>`, wildcard khi cần | Raw type, ép kiểu không kiểm soát |
| Tập trạng thái đóng | `enum`, `EnumSet`, `EnumMap` | Chuỗi tùy ý làm trạng thái ở mọi nơi |
| Metadata cho công cụ/framework | Annotation với retention/target đúng | Nghĩ rằng gắn annotation tự sinh hành vi |
| Duyệt từng phần tử | For-each | Sửa cấu trúc list trực tiếp khi đang duyệt |
| Dữ liệu số trong generic collection | Wrapper với xử lý `null` rõ ràng | Unboxing `null` hoặc so sánh object bằng `==` |
| API số lượng đối số linh hoạt | Varargs ở vị trí hợp lý | Lạm dụng varargs generic thiếu an toàn |
| Chạy tác vụ hữu hạn, cần kết quả | `ExecutorService` + `Callable`/`Future` | Không giới hạn hàng đợi, không xử lý hủy/ngắt |
| Chia sẻ một biến đếm | `AtomicInteger`/`AtomicLong` | Dùng `volatile count++` |
| Bảo toàn nhiều thao tác liên quan | `synchronized` hoặc `Lock` | Giả định các thao tác atomic riêng lẻ tạo giao dịch |
| Trao đổi việc giữa nhiều luồng | `BlockingQueue` hoặc abstraction cấp cao hơn | Tự xây hàng đợi bằng thao tác đọc/ghi thiếu đồng bộ |
| Cần xác minh dữ liệu đã được công bố an toàn | Lập luận theo JMM và *happens-before* | Dựa vào “chạy thử thấy đúng” |

Đừng nhầm “tính năng cũ” với “kiến thức không còn phù hợp”. Generics, enum, annotation và JMM vẫn là một phần của ngôn ngữ và nền tảng thư viện Java đang được sử dụng. Những API mới hơn thường **xây trên** các hợp đồng này hoặc giúp biểu đạt cùng ý tưởng ở mức trừu tượng cao hơn.

## 14. Bài tập vận dụng

**Bài tập 1 — Thiết kế dữ liệu có kiểu.** Tạo enum `TicketStatus` gồm `OPEN`, `IN_PROGRESS`, `DONE`. Dùng `List<Ticket>` để lưu yêu cầu, `EnumMap<TicketStatus, Integer>` để đếm theo trạng thái và for-each để duyệt. Giải thích vì sao `Map<String, Object>` làm giảm khả năng kiểm tra kiểu của compiler.

**Bài tập 2 — PECS.** Viết phương thức generic thêm các giá trị từ `List<Integer>` vào `List<Number>` mà không ép kiểu thô. Tự giải thích vai trò của `? extends` và `? super` trong chữ ký phương thức.

**Bài tập 3 — Chạy tác vụ đồng thời.** Nộp ba `Callable<Integer>` vào `ExecutorService`, đọc kết quả qua `Future<Integer>` với timeout và luôn gọi `shutdown()`. Xử lý `InterruptedException` bằng cách khôi phục interrupt flag; xử lý `ExecutionException` theo nguyên nhân gốc.

**Bài tập 4 — Phân tích lỗi đa luồng.** Một lớp có `volatile int value` và phương thức `value++` được gọi đồng thời bởi nhiều luồng. Giải thích vì sao kết quả có thể thiếu lượt tăng; sửa bằng `AtomicInteger` hoặc khóa và lập luận theo JMM.

### Câu hỏi tự kiểm tra

1. Vì sao `List<Integer>` không thể gán trực tiếp vào biến `List<Number>`?
2. Khi nào nên chọn enum thay vì chuỗi?
3. Annotation có tự thực thi logic không? Cần thành phần nào để xử lý nó?
4. `Future.get()` có thể chặn luồng trong tình huống nào? Điều gì xảy ra nếu tác vụ ném ngoại lệ?
5. Tại sao `volatile` không làm `count++` trở thành atomic?
6. Hành động nào tạo quan hệ happens-before giữa tác vụ nộp vào executor và luồng đọc kết quả?

## 15. Những điểm cần ghi nhớ

**Java 5 tạo nền tảng lâu dài cho Java hiện đại ở ba lớp:**

1. **Ngôn ngữ và kiểu dữ liệu:** generics, enum, annotation, for-each, boxing và varargs giúp diễn đạt hợp đồng chương trình rõ hơn.
2. **Thư viện và tác vụ:** collections có kiểu, queue, `ExecutorService`/`Future`, lock và atomic cung cấp các cấu trúc có thể tái sử dụng.
3. **Tính đúng đắn khi đồng thời:** Java Memory Model và quan hệ *happens-before* giải thích khi nào dữ liệu có thể được quan sát an toàn giữa các luồng.

Nắm các cơ chế này giúp đọc hiểu cả mã Java lâu năm lẫn mã Java mới. Hãy học sâu hợp đồng kiểu, tính an toàn và phạm vi sử dụng của từng cơ chế, sau đó sử dụng cú pháp và API mới hơn khi chúng giải quyết bài toán tốt hơn.
