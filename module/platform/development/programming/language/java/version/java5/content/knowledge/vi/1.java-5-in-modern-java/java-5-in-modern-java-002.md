# Kiến thức Java cần có trước khi học các tính năng Java 5

> **Chương:** Java 5 trong Java hiện đại  
> **Mục đích:** Củng cố các kiến thức nền để hiểu đúng những tính năng được đưa vào Java 5 và vẫn dùng thường xuyên: generics, enum, annotation, vòng lặp for-each, autoboxing/unboxing, varargs, cùng các API về collections và lập trình đồng thời.

Java 5 là một cột mốc quan trọng của ngôn ngữ và thư viện Java. Tuy nhiên, để hiểu *vì sao* generics an toàn hơn việc ép kiểu thủ công, *vì sao* for-each hoạt động với collections, hay *vì sao* `synchronized` và `volatile` có ý nghĩa khi dùng `ExecutorService`, người học cần nắm vững một số cơ chế Java có từ trước và còn nguyên giá trị ngày nay.

Bài này dùng cách viết và công cụ Java hiện đại. **Không cần cài hoặc lập trình trên JDK 5**; nên học và thực hành trên một JDK hiện đại được dự án hỗ trợ. Trọng tâm là các nguyên lý bền vững, không phải ôn lại những API hoặc thói quen lập trình đã lỗi thời.

## 1. Sau bài này, bạn cần nắm được gì?

- Phân biệt kiểu nguyên thủy, kiểu tham chiếu, kiểu tĩnh khi biên dịch và kiểu thực tế khi chạy; biết lý do cần chuyển kiểu và kiểm tra kiểu.
- Hiểu lớp, đối tượng, constructor, đóng gói, `static`, `final`, kế thừa, interface, nạp chồng và ghi đè phương thức.
- Làm việc được với mảng, vòng lặp, `Iterator` và hiểu vai trò khác nhau của `List`, `Set`, `Map`.
- Giải thích được `==`, `equals()`, `hashCode()`, `null` và tính bất biến ở mức cơ bản.
- Đọc được mã có `try`, `catch`, `throw`, `throws` và hiểu cách xử lý lỗi khi có nhiều luồng.
- Nhận diện điều kiện tranh chấp dữ liệu (*data race*), biết tác dụng của `synchronized`, giới hạn của `volatile` và ý nghĩa sơ bộ của quan hệ *happens-before*.

### Bản đồ kiến thức nền

| Kiến thức cần có | Chuẩn bị cho nội dung Java 5 |
| --- | --- |
| Kiểu dữ liệu, `Object`, kế thừa, ép kiểu | Generics, ràng buộc kiểu, wildcard và type erasure |
| Kiểu nguyên thủy và lớp bao (*wrapper*) | Autoboxing và unboxing |
| Lớp, constructor, `static`, `final` | Enum và thiết kế tập hằng số có kiểu |
| Khai báo lớp/phương thức/field, ghi đè | Annotation, điển hình là `@Override` |
| Mảng, `for`, `Iterator` | For-each và giao diện `Iterable` |
| Tham số, nạp chồng phương thức, mảng | Varargs (`Type... args`) |
| `equals()`, `hashCode()`, collections | `List<E>`, `Set<E>`, `Map<K,V>` |
| Luồng, tác vụ, ngoại lệ, đồng bộ, bộ nhớ chia sẻ | `Executor`, `Future`, `Lock`, atomic và Java Memory Model |

## 2. Biết cách đọc, biên dịch và chạy một chương trình Java

Một tệp `.java` chứa mã nguồn; `javac` biên dịch mã nguồn thành bytecode (thường là các tệp `.class`); lệnh `java` khởi chạy chương trình trên JVM. **JDK** cung cấp công cụ phát triển như `javac` và runtime cần thiết. `package` phân nhóm tên lớp; `import` giúp dùng tên lớp từ package khác.

Ví dụ độc lập, lưu thành `PrerequisiteDemo.java`:

```java
import java.util.Arrays;

public class PrerequisiteDemo {
    private static double average(int total, int count) {
        if (count == 0) {
            throw new IllegalArgumentException("count must be positive");
        }
        return (double) total / count;
    }

    public static void main(String[] args) {
        int[] scores = {7, 8, 9};
        int total = scores[0] + scores[1] + scores[2];
        System.out.println(Arrays.toString(scores)); // [7, 8, 9]
        System.out.println(average(total, scores.length)); // 8.0
    }
}
```

```bash
javac PrerequisiteDemo.java
java PrerequisiteDemo
```

Ở đây, `main` là phương thức `static` nên có thể chạy mà không cần tạo đối tượng `PrerequisiteDemo`. Phương thức `average` cũng là `static`; còn phương thức thể hiện hành vi của từng đối tượng thường là phương thức instance. Phạm vi truy cập `private` giúp giấu chi tiết triển khai bên trong lớp.

**Vì sao cần trước Java 5?** Enum, annotation và generic type đều được khai báo trong cấu trúc lớp/interface và được kiểm tra lúc biên dịch. Cần phân biệt những gì trình biên dịch kiểm tra với những gì JVM kiểm tra khi chạy.

## 3. Kiểu nguyên thủy, tham chiếu và chuyển kiểu

Java là ngôn ngữ có kiểu tĩnh: mỗi biểu thức có một kiểu mà trình biên dịch có thể kiểm tra. Hai nhóm kiểu cơ bản là:

| Nhóm | Ví dụ | Điều quan trọng |
| --- | --- | --- |
| Nguyên thủy (*primitive*) | `boolean`, `byte`, `short`, `char`, `int`, `long`, `float`, `double` | Lưu giá trị nguyên thủy; không phải đối tượng, không nhận `null` |
| Tham chiếu (*reference*) | `String`, `Integer`, lớp tự tạo, interface, mảng | Biến giữ tham chiếu tới đối tượng hoặc `null`; nhiều biến có thể cùng trỏ tới một đối tượng |

Lưu ý: `String` là lớp tham chiếu, dù cú pháp chuỗi trông giống một giá trị đơn giản. Wrapper như `Integer` và `Double` là lớp, không phải kiểu nguyên thủy.

### 3.1. Chuyển kiểu số và phép chia

```java
int total = 7;
int count = 2;

int truncated = total / count;              // 3: phép chia số nguyên
double average = (double) total / count;   // 3.5
long widened = total;                      // int -> long: widening
// int narrowed = widened;                 // Lỗi biên dịch nếu không ép kiểu
```

Ép kiểu số có thể mất dữ liệu hoặc tràn phạm vi; không nên coi cast là cách “sửa” một thiết kế sai kiểu. Kiến thức này giúp hiểu conversion khi gọi phương thức, khi tự động boxing/unboxing và khi trình biên dịch chọn overload.

### 3.2. Kiểu tham chiếu, `null` và truyền tham số

Java **luôn truyền tham số theo giá trị**. Với tham chiếu, giá trị được sao chép là *tham chiếu* đến đối tượng: phương thức có thể sửa trạng thái của đối tượng đó, nhưng việc gán lại biến tham số không thay đổi biến của bên gọi.

```java
static void appendMark(StringBuilder text) {
    text.append("!");
    text = new StringBuilder("khác"); // Không gán lại biến của bên gọi
}

StringBuilder message = new StringBuilder("Java");
appendMark(message);
System.out.println(message); // Java!
```

Đoạn này minh họa bằng những câu lệnh; phần khai báo phương thức đặt trong một lớp khi chạy thực tế.

`null` chỉ áp dụng cho kiểu tham chiếu. Gọi phương thức qua tham chiếu `null` có thể gây `NullPointerException`. Khi học unboxing, hãy đặc biệt nhớ rằng **wrapper có thể là `null`, còn kiểu nguyên thủy không thể**.

### 3.3. `Object`, đa hình và ép kiểu tham chiếu

`Object` là lớp cha của mọi lớp Java; các giá trị nguyên thủy không trực tiếp là `Object`. Một biến khai báo kiểu lớp cha hoặc interface có thể tham chiếu đến đối tượng lớp con:

```java
Object value = "Hello";

if (value instanceof String) {
    String text = (String) value;
    System.out.println(text.length()); // 5
}
```

Kiểu tĩnh của `value` là `Object`, nhưng đối tượng thực tế là `String`. Cast được kiểm tra tính hợp lệ lúc chạy khi cần; cast sai có thể gây `ClassCastException`. Java hiện đại có cú pháp pattern matching cho `instanceof` giúp viết ngắn hơn, nhưng bản chất phân biệt **kiểu biên dịch** và **kiểu runtime** vẫn giữ nguyên.

**Cầu nối đến generics:** nếu một cấu trúc chỉ trả về `Object` thì người gọi thường phải cast và có nguy cơ lỗi runtime. Generics chuyển nhiều kiểm tra kiểu sang thời điểm biên dịch.

## 4. Lớp, interface, kế thừa và phương thức

Nắm bốn khái niệm cốt lõi:

1. **Đóng gói:** field thường để `private`; constructor và phương thức công khai xác định những thao tác hợp lệ.
2. **Kế thừa và interface:** `extends` thể hiện quan hệ kế thừa lớp; `implements` là cam kết thực hiện hợp đồng của interface. Lập trình theo interface giúp thay thế cách triển khai.
3. **Ghi đè (*override*):** lớp con triển khai phương thức có cùng chữ ký phù hợp với hợp đồng của lớp cha/interface; lời gọi phương thức instance được phân giải theo đối tượng thực tế.
4. **Nạp chồng (*overload*):** nhiều phương thức cùng tên nhưng khác danh sách tham số; trình biên dịch chọn cách gọi dựa vào kiểu và quy tắc chuyển đổi.

Ví dụ có thể biên dịch độc lập trong `PolymorphismDemo.java`:

```java
interface Priced {
    long priceInCents();
}

final class Ticket implements Priced {
    private final long price;

    Ticket(long price) {
        if (price < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
        this.price = price;
    }

    @Override
    public long priceInCents() {
        return price;
    }
}

public class PolymorphismDemo {
    static void printPrice(Priced item) {
        System.out.println(item.priceInCents());
    }

    public static void main(String[] args) {
        Priced item = new Ticket(5000);
        printPrice(item); // 5000
    }
}
```

`Priced` mô tả điều đối tượng **có thể làm**, còn `Ticket` cung cấp triển khai. Field `price` là `final`: nó chỉ được gán một lần trong quá trình khởi tạo. `final` với một *biến tham chiếu* chỉ ngăn gán lại tham chiếu, không tự khiến đối tượng được tham chiếu trở nên bất biến.

`@Override` là annotation được đưa vào từ Java 5 và tiếp tục là thực hành hữu ích hiện nay: nó yêu cầu trình biên dịch xác nhận việc ghi đè. Chúng ta dùng nó ở đây để xem ý nghĩa thực tế; cơ chế annotation sẽ được học sau.

**Cầu nối:** type parameter và bounded generic type dựa trên quan hệ subtype/interface; enum là một kiểu lớp đặc biệt với các instance được xác định sẵn; varargs liên quan tới chữ ký và overload của phương thức.

## 5. Mảng, vòng lặp, Iterator và Collections Framework

### 5.1. Mảng và vòng lặp thông thường

Mảng chứa các phần tử cùng kiểu, có độ dài cố định sau khi tạo, truy cập bằng chỉ số từ `0` đến `length - 1`:

```java
int[] points = {4, 6, 8};
int sum = 0;

for (int i = 0; i < points.length; i++) {
    sum += points[i];
}
System.out.println(sum); // 18
```

Vòng for-each được Java 5 bổ sung để biểu diễn ý định “duyệt từng phần tử” rõ hơn:

```java
for (int point : points) {
    System.out.println(point);
}
```

Mảng có đặc điểm **covariant**: `String[]` có thể được gán cho biến `Object[]`. Việc lưu sai loại phần tử vẫn bị JVM chặn tại runtime:

```java
Object[] values = new String[1];
// values[0] = Integer.valueOf(10); // Ném ArrayStoreException khi chạy
```

Điểm này quan trọng khi sau đó so sánh với quy tắc subtype của generics: chẳng hạn `List<String>` **không** phải subtype của `List<Object>`.

### 5.2. Collections: chọn cấu trúc theo yêu cầu dữ liệu

Collections Framework đã có trước Java 5, và Java 5 tăng độ an toàn kiểu cho nó bằng generics. Chỉ cần hiểu vai trò các interface trước:

| Interface | Mục đích thường gặp | Đặc điểm cần nhớ |
| --- | --- | --- |
| `List` | Dãy phần tử có thứ tự, có vị trí | Có thể trùng lặp, truy cập theo chỉ số |
| `Set` | Tập phần tử không trùng lặp | Việc xác định trùng lặp phụ thuộc hợp đồng equality của phần tử |
| `Map` | Ánh xạ khóa → giá trị | Khóa là duy nhất theo quy tắc equality của map |
| `Queue` | Hàng đợi để xử lý | Cách lấy phần tử tùy hợp đồng và implementation |
| `Iterator` | Duyệt tuần tự | `hasNext()` kiểm tra, `next()` lấy phần tử kế tiếp |

Ví dụ: `ArrayList` là một implementation thường dùng của `List`, `HashSet` của `Set`, `HashMap` của `Map`. Đừng mặc định mọi `Set` hoặc `Map` đều giữ thứ tự chèn; phải dựa vào hợp đồng của implementation cụ thể.

Để hình dung cách duyệt collection bằng `Iterator`, đọc ví dụ sau. Cú pháp `<String>` và `<>` lần lượt liên quan đến **generics (Java 5)** và **diamond operator (Java 7)**, sẽ được giải thích sâu hơn ở bài tương ứng:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

public class IteratorDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        names.add("An");
        names.add("Bình");

        Iterator<String> it = names.iterator();
        while (it.hasNext()) {
            System.out.println(it.next());
        }
    }
}
```

For-each làm việc với **mảng** hoặc đối tượng triển khai `Iterable`. `Iterable` cung cấp `iterator()`; còn `Map` không trực tiếp là `Iterable`, nên thường duyệt `entrySet()`, `keySet()` hoặc `values()`.

**Cầu nối:** để học for-each, hiểu mảng và khái niệm duyệt; để học generic collections, hiểu vai trò interface, kiểu phần tử và kiểm tra kiểu tại thời điểm biên dịch.

## 6. Equality, hash code, null và tính bất biến

Đây là kiến thức nền rất quan trọng của collections và mô hình dữ liệu Java hiện đại.

- Với **kiểu nguyên thủy**, `==` so sánh giá trị (lưu ý riêng quy tắc số dấu phẩy động).
- Với **kiểu tham chiếu**, `==` kiểm tra hai tham chiếu có chỉ đến cùng đối tượng hay không.
- `equals(Object)` mô tả quan hệ bằng nhau về mặt logic do lớp định nghĩa. Nếu không ghi đè, `Object.equals()` có ý nghĩa so sánh cùng đối tượng.
- Nếu ghi đè `equals()` thì thông thường cũng phải ghi đè `hashCode()`. **Hai đối tượng bằng nhau theo `equals()` bắt buộc có cùng hash code**; chiều ngược lại không bắt buộc đúng.

```java
String first = new String("java");
String second = new String("java");

System.out.println(first == second);      // false: hai đối tượng khác nhau
System.out.println(first.equals(second)); // true: cùng nội dung
```

Chỉ tạo chuỗi bằng `new String(...)` trong ví dụ để chứng minh sự khác nhau giữa *identity* và *equality*; thông thường hãy dùng string literal hoặc giá trị chuỗi sẵn có.

`HashMap` và `HashSet` phụ thuộc vào hợp đồng `equals()` / `hashCode()` để tra cứu phần tử đúng. Nếu dùng một đối tượng có thể thay đổi làm khóa và thay đổi field tham gia tính equality/hash khi khóa đang nằm trong map, thao tác tra cứu có thể cho kết quả bất ngờ. Vì vậy nên ưu tiên khóa bất biến.

**Bất biến (*immutability*)** nghĩa là trạng thái quan sát được của đối tượng không thay đổi sau khi tạo. `String` là ví dụ quen thuộc. Dùng `final` cho tham chiếu không đủ để bảo đảm toàn bộ đối tượng bất biến; cần kiểm soát cả field, đối tượng lồng bên trong và việc trả ra các cấu trúc có thể sửa đổi.

Khi có thể nhận `null`, cần xử lý rõ ràng thay vì dựa vào việc chương trình “hiếm khi” nhận `null`. Chẳng hạn `"ready".equals(input)` an toàn ngay cả khi `input` là `null`; thư viện Java hiện đại cũng có `Objects.equals(a, b)` để so sánh hai tham chiếu có thể null.

## 7. Phương thức, tham số và ngoại lệ

Một phương thức có tên, kiểu trả về, danh sách tham số và có thể khai báo ngoại lệ với `throws`. Phân biệt:

| Cú pháp | Vai trò |
| --- | --- |
| `throw new ...` | Chủ động phát sinh một ngoại lệ |
| `throws IOException` | Khai báo khả năng ném ngoại lệ để bên gọi xử lý hoặc khai báo tiếp |
| `try` / `catch` | Bắt và xử lý ngoại lệ thích hợp |
| `finally` | Chạy công việc dọn dẹp khi thoát khỏi khối `try` trong phần lớn tình huống |

**Checked exception** (ví dụ `IOException`, `InterruptedException`) thường phải được bắt hoặc khai báo. **Unchecked exception** là các lớp con của `RuntimeException` (ví dụ `IllegalArgumentException`, `NullPointerException`) hoặc `Error`; trình biên dịch không buộc người gọi bắt/khai báo chúng.

```java
static int parsePositive(String text) {
    int value = Integer.parseInt(text); // Có thể ném NumberFormatException
    if (value <= 0) {
        throw new IllegalArgumentException("Expected a positive integer");
    }
    return value;
}
```

Trong Java hiện đại, khi quản lý tài nguyên như tệp hoặc luồng I/O, hãy ưu tiên **try-with-resources** (giới thiệu ở Java 7) cho đối tượng `AutoCloseable`. Không cần học cú pháp này trước để hiểu Java 5, nhưng đây là thực hành nên dùng khi viết ứng dụng ngày nay.

Nắm nguyên lý xử lý ngoại lệ trước khi học `Future.get()`: tác vụ bất đồng bộ có thể thất bại và bên lấy kết quả phải xử lý điều đó. Với `InterruptedException`, không nên âm thầm bỏ qua tín hiệu ngắt. Nếu bắt ngắt mà không thể ném tiếp, thường cần khôi phục cờ ngắt bằng `Thread.currentThread().interrupt()` rồi dừng công việc thích hợp.

## 8. Luồng, dữ liệu chia sẻ và đồng bộ cơ bản

Các API đồng thời trong `java.util.concurrent` của Java 5 dễ học hơn khi hiểu vấn đề chúng giải quyết. **Luồng (thread)** là một dòng thực thi; nhiều luồng có thể truy cập cùng đối tượng. Một **tác vụ (task)** là công việc cần thực hiện, có thể được diễn tả bởi `Runnable` (không trả kết quả) hoặc `Callable<V>` (có kết quả và có thể ném checked exception).

### 8.1. Vì sao `count++` không an toàn khi nhiều luồng cùng ghi?

Biểu thức `count++` là thao tác đọc giá trị, tính giá trị mới, rồi ghi lại. Hai luồng có thể đọc cùng một giá trị và làm mất một lần tăng. Việc nhiều luồng truy cập cùng biến mà không có đồng bộ thích hợp có thể dẫn đến *data race*.

`synchronized` sử dụng monitor để chỉ cho một luồng thực thi vùng được bảo vệ tại một thời điểm và tạo bảo đảm về tính hiển thị bộ nhớ giữa các lần mở/đóng khóa tương ứng:

```java
final class Counter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int get() {
        return value;
    }
}

public class SynchronizedDemo {
    public static void main(String[] args) throws InterruptedException {
        Counter counter = new Counter();
        Runnable work = () -> {
            for (int i = 0; i < 10000; i++) {
                counter.increment();
            }
        };

        Thread first = new Thread(work);
        Thread second = new Thread(work);
        first.start();
        second.start();
        first.join();
        second.join();

        System.out.println(counter.get()); // 20000
    }
}
```

Đặt đoạn trên trong `SynchronizedDemo.java`. Cú pháp lambda `() -> ...` xuất hiện từ Java 8 và chỉ dùng cho ngắn gọn; ở đây điều cần hiểu là `Runnable` mô tả công việc và hai `Thread` chạy công việc đó. `join()` giúp luồng `main` chờ hai luồng kết thúc.

### 8.2. `volatile` khác gì `synchronized`?

- `volatile` cung cấp các bảo đảm về **tính hiển thị và thứ tự bộ nhớ** đối với việc đọc/ghi field đó; nó **không** làm phép `count++` trở nên nguyên tử.
- `synchronized` vừa bảo vệ vùng tới hạn bằng mutual exclusion, vừa tạo quan hệ đồng bộ bộ nhớ giữa các luồng sử dụng cùng monitor.
- `Thread.start()` và `Thread.join()` cũng mang bảo đảm về thứ tự quan sát bộ nhớ. Chúng không thay thế việc bảo vệ dữ liệu chia sẻ khi các luồng đang cùng hoạt động.

Khái niệm cần ghi nhớ là **happens-before**: nếu một thao tác xảy ra trước một thao tác khác theo quan hệ này, thao tác sau có những bảo đảm quan sát kết quả của thao tác trước. Ví dụ: hành động trước `Thread.start()` happens-before hành động trong luồng được khởi chạy; các hành động trong một luồng happens-before việc luồng khác trở về thành công từ `join()` của luồng đó.

Java 5 đưa vào những công cụ giải bài toán ở mức trừu tượng cao hơn: `Executor` / `ExecutorService` điều phối tác vụ, `Future` đại diện kết quả bất đồng bộ, `Lock` quản lý khóa tường minh và các kiểu atomic xử lý những phép toán nguyên tử cụ thể. Các cơ chế này vẫn rất hữu ích trên Java hiện đại. Khi học chúng, cần hiểu đúng bài toán *race, atomicity, visibility, ordering* trước khi chọn công cụ.

**Không dùng `Thread.sleep()` như một cách bảo đảm luồng khác đã hoàn thành**, và không tự giả định mọi collection đều an toàn khi chia sẻ giữa nhiều luồng.

## 9. Cầu nối đến từng tính năng của Java 5

| Tính năng sẽ học | Phải hiểu trước | Khi học cần trả lời được |
| --- | --- | --- |
| **Generics** | Kiểu tham chiếu, `Object`, interface, subtype, cast | Vì sao `List<String>` ngăn thêm phần tử sai kiểu? Vì sao generic type khác mảng? |
| **Enum** | Class, constructor, `static`, `final`, instance | Vì sao enum thích hợp để biểu diễn tập giá trị xác định và an toàn kiểu? |
| **Annotation** | Khai báo lớp/phương thức/field, trình biên dịch, reflection ở mức khái niệm | `@Override` giúp kiểm tra điều gì? Annotation có tự tạo ra hành vi khi chạy không? |
| **For-each** | Mảng, `for`, `Iterator` | Đối tượng cần đáp ứng hợp đồng nào để dùng trong for-each? |
| **Autoboxing / unboxing** | Primitive, wrapper, conversion, `null` | Khi nào chuyển đổi tự động diễn ra và vì sao unbox `null` có thể lỗi? |
| **Varargs** | Phương thức, tham số, mảng, overload | Vì sao `void log(String... values)` nhận nhiều đối số và trong thân hàm `values` là mảng? |
| **Generic collections** | `List`, `Set`, `Map`, equality/hash | Chọn kiểu collection theo yêu cầu nào và giữ an toàn kiểu bằng cách nào? |
| **Executors / Future** | `Runnable`, thread, checked exception, kết quả tác vụ | Gửi tác vụ khác gì trực tiếp tạo thread, và cần xử lý kết quả/lỗi/ngắt thế nào? |
| **Locks / atomic / JMM** | Dữ liệu chia sẻ, `synchronized`, `volatile`, happens-before | Khi nào cần loại trừ lẫn nhau, khi nào cần phép toán nguyên tử và khi nào cần bảo đảm hiển thị? |

## 10. Những nhầm lẫn nên xử lý trước khi đi tiếp

1. **“Mọi thứ trong Java đều là object.”** Sai: Java có tám kiểu nguyên thủy. Wrapper là các lớp tương ứng và có hành vi khác với primitive, nhất là với `null`.
2. **“Cast làm đối tượng đổi kiểu.”** Sai: cast tham chiếu không biến một đối tượng thành lớp khác. Nó chủ yếu là cách yêu cầu kiểm tra và nhìn tham chiếu dưới một kiểu tương thích.
3. **“`==` luôn giống `equals()`.”** Sai với kiểu tham chiếu. Collections thường cần equality theo giá trị hoặc quy tắc của key.
4. **“`final` nghĩa là đối tượng bất biến.”** Không nhất thiết. `final` trên biến tham chiếu ngăn gán lại tham chiếu, không tự khóa trạng thái bên trong đối tượng.
5. **“Mảng và generic collections có cùng quy tắc subtype.”** Không đúng; mảng cho phép covariance và có kiểm tra lúc chạy, còn kiểu generic như `List<String>` thường là invariant với `List<Object>`.
6. **“`volatile` biến `++` thành thao tác atomic.”** Sai: `volatile` không cung cấp mutual exclusion hoặc ghép nhiều thao tác thành một thao tác nguyên tử.
7. **“Bắt và bỏ qua `InterruptedException` là ổn.”** Sai trong đa số tác vụ có thể hủy: cần truyền tiếp hoặc khôi phục trạng thái ngắt và xử lý dừng phù hợp.

## 11. Tự kiểm tra mức sẵn sàng

Bạn có nền tảng đủ tốt để bắt đầu phần tính năng Java 5 khi tự giải thích và thực hiện được các việc sau:

- [ ] Viết một lớp có field `private`, constructor kiểm tra dữ liệu, một interface và một phương thức override.
- [ ] Giải thích tại sao một biến kiểu `Object` trỏ được đến `String`, nhưng không thể gọi thẳng `length()` nếu thiếu cách thu hẹp kiểu phù hợp.
- [ ] Phân biệt `int` và `Integer`; nhận ra rủi ro `null` khi chuyển wrapper sang primitive.
- [ ] Duyệt một mảng bằng `for`; mô tả cách `Iterator` duyệt một collection.
- [ ] Chọn được `List`, `Set` hoặc `Map` cho các yêu cầu cơ bản; giải thích quan hệ giữa `equals()` và `hashCode()`.
- [ ] Phân biệt checked/unchecked exception và biết khi nào cần truyền tiếp `InterruptedException`.
- [ ] Giải thích tại sao hai luồng cùng thực hiện `count++` có thể cho kết quả sai, và cách `synchronized` khắc phục trong ví dụ trên.

**Thứ tự học tiếp phù hợp:** generics và generic collections → enum → annotation → for-each → boxing/unboxing → varargs → concurrency utilities (`ExecutorService`, `Future`, lock, atomic) và Java Memory Model. Khi đọc ví dụ ở các bài tiếp theo, luôn đặt câu hỏi: *kiểu được kiểm tra ở thời điểm nào, dữ liệu được chia sẻ ra sao, và API đang bảo đảm điều gì?*

## Tài liệu tham khảo

- [Dev.java — Getting to Know the Language](https://dev.java/learn/language/): nền tảng ngôn ngữ, OOP, generic và ngoại lệ.
- [Dev.java — The Collections Framework](https://dev.java/learn/api/collections-and-streams/collections-framework/): interfaces, iteration và các collection thông dụng.
- [Java SE API — `Object`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html): hợp đồng chính thức của `equals()` và `hashCode()`.
- [Java SE API — `java.util.concurrent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): công cụ đồng thời và các bảo đảm về tính nhất quán bộ nhớ.
- [Java Language Specification, chương 17](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): threads, locks và Java Memory Model.

> **Ghi chú phạm vi:** Bài chỉ giới thiệu kiến thức nền còn đúng với Java hiện đại. Chi tiết về cú pháp và giới hạn của từng tính năng Java 5, cũng như lựa chọn API đồng thời cụ thể, thuộc các bài chuyên sâu sau.
