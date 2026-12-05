# Giới hạn kế thừa và tạo đối tượng enum trong Java

## 1. Vì sao enum kiểm soát chặt việc tạo đối tượng?

Với class thông thường, lập trình viên có thể gọi constructor, tạo thêm đối tượng hoặc kế thừa để phát triển kiểu mới. Nhưng đối với một số miền nghiệp vụ, tập giá trị cần được xác định rõ ngay trong mã nguồn: trạng thái xử lý, mức ưu tiên, loại sự kiện hay các lựa chọn cố định của một giao thức.

`enum` (có từ Java 5 và vẫn là thành phần quan trọng của Java hiện đại) bảo đảm rằng **các đối tượng hợp lệ của một kiểu enum là những hằng số được khai báo trong chính kiểu đó**. Ví dụ:

```java
public enum JobStatus {
    NEW, RUNNING, SUCCEEDED, FAILED
}
```

Người gọi chỉ sử dụng các giá trị có sẵn:

```java
JobStatus current = JobStatus.RUNNING;
JobStatus parsed = JobStatus.valueOf("RUNNING");

System.out.println(current == JobStatus.RUNNING); // true
System.out.println(current == parsed);            // true
```

Mỗi lần tham chiếu `JobStatus.RUNNING`, chúng ta nhận lại cùng đối tượng của kiểu enum đã khởi tạo, chứ không tạo thêm một `JobStatus`. Tập giá trị này **đóng**: người sử dụng không được tự sinh thêm trạng thái như `PAUSED` nếu khai báo enum không chứa nó.

Bài học tập trung vào ba câu hỏi: **Ai tạo các đối tượng enum? Vì sao không thể kế thừa enum như class thông thường? Có thể mở rộng hành vi bằng cách nào?** Đây là những kiến thức Java 5 vẫn thiết thực khi viết ứng dụng Java hiện đại, bao gồm hệ thống xử lý bất đồng bộ, trạng thái tác vụ và các API có hợp đồng kiểu rõ ràng.

## 2. Enum vẫn là class, nhưng có quy tắc đặc biệt

Khai báo `enum` không phải một cách viết ngắn của `int` hay `String`. Java tạo một **kiểu class đặc biệt**, với những quy tắc cố định về superclass, thể hiện và khả năng mở rộng:

- `JobStatus` có superclass trực tiếp là `java.lang.Enum<JobStatus>`.
- `java.lang.Enum<E>` cung cấp các phương thức như `name()`, `ordinal()`, `compareTo()` và `getDeclaringClass()`.
- Mỗi tên hằng số như `RUNNING` tương ứng với một trường `public static final` được tạo ngầm định và giữ đối tượng enum tương ứng.
- Enum tự có `values()` để lấy tập hằng số và `valueOf(String)` để tìm theo tên; cả hai được cung cấp cho **từng kiểu enum**.
- Kiểu enum không có cú pháp `extends`, bởi superclass của nó đã được Java quy định. Tuy nhiên, enum có thể `implements` một hoặc nhiều interface.

Có thể hình dung mối quan hệ loại như sau:

```mermaid
classDiagram
    Object <|-- Enum
    Enum <|-- JobStatus
    class Enum {
        +name() String
        +ordinal() int
        +getDeclaringClass() Class
    }
    class JobStatus {
        <<enumeration>>
        NEW
        RUNNING
        SUCCEEDED
        FAILED
    }
```

Đây chỉ là sơ đồ khái niệm: phần `JobStatus` kế thừa `Enum<JobStatus>` được compiler và Java quy định, **không phải** do lập trình viên viết `extends Enum<JobStatus>`.

Hai hệ quả quan trọng:

1. Kiểu enum hỗ trợ **an toàn kiểu**. Dù hai enum đều có hằng số `RUNNING`, giá trị của chúng thuộc hai kiểu khác nhau.
2. Kiểu enum hỗ trợ **so sánh danh tính** bằng `==`. Đối với hai tham chiếu cùng kiểu enum, `==` kiểm tra chính xác chúng có là cùng hằng số hay không. Toán tử này cũng an toàn nếu một toán hạng là `null`.

```java
JobStatus first = JobStatus.NEW;
JobStatus second = JobStatus.valueOf("NEW");
JobStatus missing = null;

System.out.println(first == second);          // true
System.out.println(missing == JobStatus.NEW); // false
```

**Lưu ý:** `valueOf` chỉ tìm đối tượng đã tồn tại. Nếu không có tên phù hợp, nó ném `IllegalArgumentException`; nó không tạo mới một hằng số.

## 3. Constructor enum được gọi lúc nào?

Enum có thể khai báo constructor và nhận tham số cho từng hằng số. Constructor dùng để thiết lập thuộc tính của **những đối tượng do quá trình khởi tạo enum tạo ra**.

```java
public enum TaskPriority {
    LOW(1, "low"),
    NORMAL(5, "normal"),
    HIGH(10, "high");

    private final int weight;
    private final String wireCode;

    private TaskPriority(int weight, String wireCode) {
        this.weight = weight;
        this.wireCode = wireCode;
    }

    public int weight() {
        return weight;
    }

    public String wireCode() {
        return wireCode;
    }
}
```

Khi kiểu `TaskPriority` được khởi tạo, Java lần lượt tạo các hằng số `LOW`, `NORMAL`, `HIGH` theo thứ tự khai báo; với mỗi hằng số, các tham số tương ứng được đưa vào constructor. Chẳng hạn, `HIGH(10, "high")` chỉ mô tả cách tạo đối tượng hằng số `HIGH`; đó **không phải** cú pháp cho phép gọi constructor từ nơi khác.

```java
TaskPriority priority = TaskPriority.HIGH;
System.out.println(priority.weight());   // 10
System.out.println(priority.wireCode()); // high
```

Đặc điểm của constructor enum:

- Có thể khai báo rõ `private`, hoặc **không ghi access modifier**; khi đó constructor vẫn có quyền truy cập `private`.
- **Không được** khai báo constructor `public` hay `protected`.
- Không được viết lời gọi constructor superclass tường minh như `super(...)` trong constructor enum.
- Có thể có nhiều constructor với các bộ tham số khác nhau, miễn áp dụng các quy tắc của Java.
- Nếu không khai báo constructor, Java cung cấp constructor mặc định mang quyền truy cập `private`.
- Không thể tự gọi constructor enum từ phương thức, kể cả một phương thức bên trong chính enum.

Các trường `private final` ở ví dụ là cách thiết kế hợp lý vì hằng số enum được chia sẻ lâu dài giữa nhiều phần của chương trình. Một trường `final` kiểu tham chiếu vẫn có thể trỏ tới đối tượng thay đổi được; khi dùng `List`, `Map` hoặc một đối tượng mutable làm metadata, cần sao chép phòng vệ và thiết kế tính bất biến cho dữ liệu bên trong.

### 3.1. Thứ tự khởi tạo và giới hạn truy cập static field

Trong khai báo enum, các trường hằng số enum được khởi tạo trước các `static field` do người viết khai báo. Vì thế, constructor hoặc instance initializer của enum **không được tham chiếu trực tiếp** tới một `static field` của cùng enum, trừ trường là hằng số tại thời điểm biên dịch (`constant variable`).

Mẫu sai:

```java
// KHÔNG BIÊN DỊCH: truy cập static field không phải constant variable
enum Channel {
    EMAIL, SMS;

    static final java.util.Map<String, Channel> LOOKUP =
            new java.util.HashMap<>();

    Channel() {
        LOOKUP.put(name(), this);
    }
}
```

Hãy xây dựng bảng tra cứu sau khi các giá trị enum đã được tạo:

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

enum Channel {
    EMAIL, SMS;

    private static final Map<String, Channel> LOOKUP;

    static {
        Map<String, Channel> lookup = new HashMap<>();
        for (Channel channel : values()) {
            lookup.put(channel.name(), channel);
        }
        LOOKUP = Collections.unmodifiableMap(lookup);
    }

    public static Channel fromName(String name) {
        Channel channel = LOOKUP.get(name);
        if (channel == null) {
            throw new IllegalArgumentException("Unknown channel: " + name);
        }
        return channel;
    }
}
```

Điểm chính là **thời điểm** khởi tạo: sau khi tạo các hằng số, static initializer mới có thể duyệt `values()` để thiết lập dữ liệu phụ thuộc các hằng số đó.

## 4. Những thao tác tạo đối tượng không được phép

Sau đây là các ví dụ **cố ý sai**, dùng để nhận biết ranh giới ngôn ngữ. Đừng ghép các đoạn này vào chương trình đang chạy.

| Thử thực hiện | Kết quả và nguyên nhân |
|---|---|
| `new JobStatus()` | Lỗi biên dịch: người dùng không được tạo thể hiện enum trực tiếp. |
| `new JobStatus("RUNNING")` | Lỗi biên dịch: tham số không giúp vượt qua hạn chế `new`. |
| `class ExtendedStatus extends JobStatus {}` | Lỗi biên dịch: không thể định nghĩa subclass thông thường của enum. |
| `enum ExtendedStatus extends JobStatus { ... }` | Sai cú pháp: khai báo enum không có `extends`. |
| `class OwnStatus extends Enum<OwnStatus> {}` | Lỗi biên dịch: không thể tự kế thừa trực tiếp `java.lang.Enum`. |
| `public JobStatus() {}` bên trong enum | Lỗi biên dịch: constructor enum không được `public` hoặc `protected`. |
| `final enum JobStatus { ... }` | Lỗi biên dịch: enum không được ghi tường minh `final`. |
| `enum GenericStatus<T> { ... }` | Sai cú pháp: khai báo kiểu enum không có tham số kiểu như class generic. |

Ví dụ cú pháp hợp lệ:

```java
enum HttpMethod {
    GET, POST, PUT, DELETE
}

HttpMethod method = HttpMethod.GET;
```

Ví dụ cú pháp không hợp lệ:

```java
// KHÔNG BIÊN DỊCH
// HttpMethod another = new HttpMethod();
// enum CustomMethod extends HttpMethod { PATCH }
// class MyMethod extends HttpMethod {}
```

### 4.1. Reflection, clone và deserialization có tạo thêm enum được không?

Java bảo vệ bất biến số lượng hằng số ở nhiều tầng:

- **Reflection thông thường:** `Constructor.newInstance(...)` từ chối tạo đối tượng của kiểu enum, ngay cả khi chương trình cố lấy constructor bằng reflection.
- **Clone:** lớp `Enum` định nghĩa `clone()` là `final` và không cho phép sao chép các hằng số enum.
- **Java Object Serialization:** cơ chế tuần tự hóa riêng cho enum bảo toàn danh tính của hằng số được nhận diện bằng tên, thay vì dựng một bản sao độc lập như đối tượng thông thường.

Từ đó, `JobStatus.valueOf("RUNNING")` hoặc đọc lại một hằng số qua cơ chế Java serialization sẽ tham chiếu tới hằng số hiện có của kiểu đó. Tuy nhiên, **không nên chọn Java native serialization làm định dạng giao tiếp dài hạn hoặc nhận dữ liệu không đáng tin cậy** chỉ vì đặc điểm này; đối với API hoặc database, nên thiết kế mã trạng thái rõ ràng và kiểm soát tương thích phiên bản.

Không nên thử các kỹ thuật can thiệp bộ nhớ hay API nội bộ để vượt qua quy tắc enum. Những cách ấy không thuộc hợp đồng của ngôn ngữ và không phải cơ sở thiết kế ứng dụng an toàn.

## 5. Quy tắc kế thừa: khi nào final, khi nào sealed?

Một khẳng định thường gặp là “mọi enum đều là final”. Cách diễn đạt đó **thiếu chính xác** khi enum có phần thân riêng cho từng hằng số.

Theo Java Language Specification hiện đại:

- Nếu **không** có hằng số nào mang class body riêng, enum **ngầm định là `final`**.
- Nếu **có ít nhất một** hằng số mang class body riêng, enum **ngầm định là `sealed`**. Các subclass trực tiếp được phép chỉ là những class ẩn danh được Java sinh từ phần thân hằng số đó.
- Người viết không được đặt các modifier `abstract`, `final`, `sealed` hoặc `non-sealed` tường minh trên khai báo enum.

Chẳng hạn:

```java
enum PlainState {
    READY, BUSY
}
```

`PlainState` là enum ngầm định `final`. Trong khi đó:

```java
enum TextTransform {
    TRIM {
        @Override
        String apply(String input) {
            return input.trim();
        }
    },
    REVERSE {
        @Override
        String apply(String input) {
            return new StringBuilder(input).reverse().toString();
        }
    };

    abstract String apply(String input);
}
```

`TextTransform.TRIM` và `TextTransform.REVERSE` đều có class body riêng. Những phần thân này sinh ra các class ẩn danh, là subclass được kiểm soát của `TextTransform`. Không thể tự khai báo một subclass thứ ba như `class OtherTransform extends TextTransform`.

**Bối cảnh phiên bản:** Cú pháp class body trên từng hằng số đã có từ Java 5; cách mô tả bằng khái niệm **implicitly sealed** xuất hiện trong đặc tả Java hiện đại khi Java có sealed classes. Đây là cơ chế ngôn ngữ hiện hành, không phải lời khuyên tự thêm từ khóa `sealed` vào enum.

Sự khác biệt giữa kiểu khai báo và class thực thi có thể quan sát:

```java
System.out.println(
        TextTransform.TRIM.getDeclaringClass() == TextTransform.class); // true

System.out.println(
        TextTransform.TRIM.getClass() == TextTransform.class);          // false
```

`getClass()` trả về class cụ thể của đối tượng (có thể là class ẩn danh cho một hằng số có body); `getDeclaringClass()` luôn trả về **kiểu enum khai báo hằng số**. Khi cần xác định kiểu enum theo nghĩa nghiệp vụ, hãy dùng `getDeclaringClass()`.

## 6. Mở rộng hành vi bằng interface

Mặc dù enum không được kế thừa class tùy ý, nó vẫn có thể **triển khai interface**. Đây là cách rất hữu ích để đưa enum vào hệ thống dùng đa hình.

Giả sử ứng dụng xử lý văn bản có một hợp đồng chung:

```java
public interface TextOperation {
    String apply(String input);
}
```

Một nhóm lựa chọn chuẩn:

```java
import java.util.Locale;

public enum BasicTextOperation implements TextOperation {
    TRIM {
        @Override
        public String apply(String input) {
            return input.trim();
        }
    },
    UPPERCASE {
        @Override
        public String apply(String input) {
            return input.toUpperCase(Locale.ROOT);
        }
    };
}
```

Một nhóm lựa chọn khác vẫn triển khai cùng interface:

```java
import java.util.Locale;

public enum ExtraTextOperation implements TextOperation {
    LOWERCASE {
        @Override
        public String apply(String input) {
            return input.toLowerCase(Locale.ROOT);
        }
    };
}
```

Mã sử dụng phụ thuộc interface:

```java
public static String process(TextOperation operation, String text) {
    return operation.apply(text);
}

// Có thể gọi với hằng số của hai enum khác nhau:
String a = process(BasicTextOperation.TRIM, "  java  "); // "java"
String b = process(ExtraTextOperation.LOWERCASE, "JAVA"); // "java"
```

Điều này **không bổ sung hằng số vào `BasicTextOperation`**. Hai kiểu enum vẫn có tập hằng số riêng, còn code khách hàng có thể xử lý qua `TextOperation`. Nếu nghiệp vụ cho phép nhiều nhóm thao tác độc lập được bổ sung theo module, interface thường hợp lý hơn việc cố gắng tạo cây kế thừa enum.

Một enum cũng có thể thực thi nhiều interface, nhận phương thức mặc định từ interface và ghi đè khi cần, theo quy tắc chung của Java. Tránh biến mọi lựa chọn thành một enum khổng lồ chứa logic phụ thuộc nhiều dịch vụ bên ngoài.

## 7. Phần thân riêng của từng hằng số có phải subclass không?

Có, về mặt mô hình class do Java tạo ra, nhưng đó là subclass **chỉ phát sinh trong khai báo enum**.

Mẫu sử dụng phổ biến là mỗi lựa chọn cung cấp một cách thực hiện cho cùng phương thức:

```java
enum RetryDelay {
    IMMEDIATE {
        @Override
        long delayMillis(int attempt) {
            return 0L;
        }
    },
    LINEAR {
        @Override
        long delayMillis(int attempt) {
            return Math.multiplyExact(1000L, attempt);
        }
    };

    abstract long delayMillis(int attempt);
}
```

```java
long first = RetryDelay.IMMEDIATE.delayMillis(2); // 0
long second = RetryDelay.LINEAR.delayMillis(3);   // 3000
```

Đối với phương thức `abstract` khai báo trong enum, **mọi hằng số phải có phần thân cài đặt**. Nếu bỏ body của một hằng số, compiler sẽ phát hiện thiếu triển khai. Enum có thể định nghĩa phương thức chung không trừu tượng; từng hằng số có body riêng có thể ghi đè phương thức đó khi cần.

Những class ẩn danh gắn với hằng số:

- Không khai báo constructor riêng của chúng.
- Không cho người ngoài tạo thêm đối tượng.
- Không mở ra khả năng gọi `extends RetryDelay` từ một class thông thường.
- Không nên là nơi chứa trạng thái thay đổi theo từng request vì mỗi hằng số là đối tượng chia sẻ.

**Chọn cách triển khai:** Hành vi đơn giản, cố định và gắn chặt với từng hằng số thì có thể đặt trong enum. Hành vi phụ thuộc database, HTTP client, transaction, quyền người dùng hoặc cấu hình động nên đặt ở service/strategy tương ứng, rồi dùng enum như khóa lựa chọn nếu cần.

## 8. Tại sao enum phù hợp với singleton và những giới hạn thực tế

Vì một hằng số enum không thể được tạo thêm theo cơ chế Java thông thường, kiểu sau có thể biểu diễn một đối tượng dùng chung:

```java
import java.util.concurrent.atomic.AtomicLong;

public enum SequenceGenerator {
    INSTANCE;

    private final AtomicLong sequence = new AtomicLong();

    public long next() {
        return sequence.incrementAndGet();
    }
}
```

```java
long id = SequenceGenerator.INSTANCE.next();
```

Ở đây `INSTANCE` là một hằng số enum duy nhất trong phạm vi định nghĩa kiểu ở class loader tương ứng. Khởi tạo class có cơ chế đồng bộ an toàn do JVM bảo đảm. Tuy nhiên, **tạo hằng số an toàn không có nghĩa mọi dữ liệu mutable bên trong đều tự động an toàn đa luồng**; ví dụ dùng `AtomicLong` để cập nhật số đếm nguyên tử.

Các giới hạn thực tế cần nhớ:

- “Một hằng số” không có nghĩa “một bản thể duy nhất trên toàn bộ hệ thống phân tán”. Mỗi JVM hoặc class loader có thể nạp lớp riêng.
- Một biến `private final long` không thể thay đổi sẽ không làm được bộ đếm; nhưng một trường mutable không đồng bộ lại dễ gặp race condition.
- Không nên dùng enum singleton để lưu ngữ cảnh riêng của request, người dùng hoặc transaction.
- Với ứng dụng có dependency injection và nhiều môi trường kiểm thử, một service được quản lý bởi DI có thể cho phép thay thế phụ thuộc và kiểm soát vòng đời dễ hơn.

Mẫu enum singleton là một công cụ vẫn hợp lệ trong Java hiện đại, nhưng cần chọn dựa trên mô hình phụ thuộc và vòng đời của đối tượng.

## 9. Phân biệt không thể tạo mới và có thể lấy tham chiếu mới

Một số thao tác dễ bị nhầm:

```java
JobStatus a = JobStatus.RUNNING;
JobStatus b = JobStatus.valueOf("RUNNING");

JobStatus[] first = JobStatus.values();
JobStatus[] second = JobStatus.values();

System.out.println(a == b);             // true
System.out.println(first == second);    // false: hai mảng khác nhau
System.out.println(first[1] == a);      // true: cùng hằng số RUNNING
```

Mỗi lần gọi `values()` trả về một **mảng mới**, nhưng các phần tử bên trong vẫn là tham chiếu tới những đối tượng enum đã được tạo. Thay một phần tử trong mảng do `values()` trả về không thêm, xóa hoặc thay thế các hằng số thực tế của enum.

So sánh:

| Biểu thức | Tạo mới đối tượng enum? | Ý nghĩa |
|---|---|---|
| `JobStatus.NEW` | Không | Lấy tham chiếu tới hằng số có sẵn |
| `JobStatus.valueOf("NEW")` | Không | Tìm lại hằng số theo tên |
| `JobStatus.values()` | Không | Tạo mảng tham chiếu mới đến các hằng số |
| `EnumSet.of(JobStatus.NEW)` | Không | Tạo collection chứa tham chiếu enum |
| `new JobStatus()` | Không thể biên dịch | Không phải cú pháp được cho phép |
| `new TaskPriority(1, "low")` | Không thể biên dịch | Không được gọi constructor enum trực tiếp |

Điểm cần phân biệt là **tạo collection hay mảng mới** không đồng nghĩa **tạo một thể hiện mới của enum**.

## 10. Giới hạn kế thừa giúp bảo vệ điều gì?

Việc ngăn bổ sung đối tượng và subclass tùy ý cho phép code dựa vào tập giá trị được biết trước:

```java
static String describe(JobStatus status) {
    return switch (status) {
        case NEW -> "Chưa chạy";
        case RUNNING -> "Đang chạy";
        case SUCCEEDED -> "Hoàn thành";
        case FAILED -> "Thất bại";
    };
}
```

Đoạn trên dùng **switch expression**, được chuẩn hóa từ Java 14 và sẵn có trong các phiên bản Java hiện đại. Khi biên dịch, compiler có thể kiểm tra các trường hợp của enum đã được xử lý đầy đủ. Nếu bổ sung một hằng số mới vào `JobStatus`, nguồn chứa switch expression không có `default` như trên sẽ phải được xem xét và cập nhật.

Một enum có phần thân hằng số riêng vẫn là một **tập giá trị đóng**. Điều này khiến enum phù hợp để:

1. Diễn đạt các trạng thái đã được định nghĩa trong hợp đồng ứng dụng.
2. Kiểm tra đầy đủ các nhánh nghiệp vụ khi phát triển.
3. Dùng làm phần tử `EnumSet` hoặc khóa `EnumMap` với kiểu xác định.
4. Giao tiếp rõ ý nghĩa giữa các module trong cùng chương trình.

Đổi lại, khi cần **đăng ký lựa chọn mới tại runtime**, enum không phải công cụ phù hợp. Có thể dùng interface, registry hoặc một loại đối tượng dữ liệu được quản lý theo cấu hình. Với miền giá trị có nhiều dạng dữ liệu và cấu trúc đóng, `sealed interface` hoặc `sealed class` (có từ Java 17) là lựa chọn khác để biểu diễn các biến thể có kiểu, nhưng chúng không thay thế hoàn toàn khái niệm một tập hằng số singleton của enum.

## 11. Lưu ý khi thay đổi định nghĩa enum

Bởi việc thêm, bớt và đổi tên hằng số là thay đổi **cấu trúc kiểu**, các điều chỉnh này cần được xem xét ở nhiều chỗ:

- **Nguồn Java:** Các `switch`, bảng trạng thái và quy tắc chuyển trạng thái có thể cần thêm nhánh.
- **Database/API:** `name()` trả về tên được khai báo, nên việc đổi tên có thể làm dữ liệu cũ không giải mã được. Không dùng `ordinal()` làm khóa lưu trữ vì thứ tự khai báo có thể thay đổi.
- **Serialization:** Java serialization nhận diện enum bằng tên; đổi tên, xóa hằng số có thể làm dữ liệu tuần tự hóa cũ không còn tương thích.
- **Tích hợp:** Khi bên phát gửi hằng số mới mà bên nhận vẫn chạy phiên bản cũ, bên nhận có thể không biết giá trị đó. Cần định nghĩa rõ chính sách xử lý mã lạ.

Vì thế, nếu enum phải được biểu diễn ra bên ngoài ứng dụng, hãy định nghĩa một **mã trao đổi ổn định** thay vì phụ thuộc vào `name()` hoặc vị trí hằng số:

```java
public enum DeliveryStatus {
    PREPARING("preparing"),
    IN_TRANSIT("in_transit"),
    DELIVERED("delivered");

    private final String code;

    DeliveryStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public static DeliveryStatus fromCode(String code) {
        for (DeliveryStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Unsupported status: " + code);
    }
}
```

Cách này vẫn không cho phép sinh trạng thái tùy ý: `fromCode` chỉ ánh xạ mã về một hằng số đã khai báo. Nó giúp tách **hợp đồng dữ liệu bên ngoài** khỏi **tên hằng số ở nguồn Java**.

## 12. Bài thực hành tự kiểm tra

**Bối cảnh:** Một hệ thống gửi thông báo cho phép ba mức độ `LOW`, `NORMAL`, `URGENT`. Mỗi mức có mã giao tiếp và thời hạn xử lý tối đa. Hệ thống cũng hỗ trợ nhiều cách thông báo khác nhau.

Hãy thực hiện các yêu cầu:

1. Tạo `enum AlertLevel` với ba hằng số; mỗi hằng số nhận `code` và `timeoutSeconds` qua constructor `private`; hai trường dữ liệu đều `private final`. Viết phương thức đọc dữ liệu.
2. Thử viết `new AlertLevel(...)` và constructor `public AlertLevel(...)`. Ghi lại lý do compiler từ chối.
3. Viết interface `NotificationChannel` với phương thức `send(String message)`. Cho hai enum độc lập triển khai interface này rồi truyền các hằng số vào một phương thức xử lý qua interface.
4. Tạo enum `DeliveryPolicy` có hai hằng số, mỗi hằng số override một phương thức tính thời gian đợi; kiểm tra sự khác nhau giữa `getClass()` và `getDeclaringClass()` khi hằng số có class body.
5. Dùng `values()` hai lần; xác nhận hai mảng khác tham chiếu nhưng các phần tử tương ứng vẫn là cùng đối tượng enum.
6. Viết switch expression trả về thông báo cho từng mức cảnh báo; thêm tạm hằng số `CRITICAL` và quan sát compiler yêu cầu xử lý nhánh mới.

**Tiêu chí đạt:** Không dùng `new` để tạo enum; không cố viết `extends` giữa các enum; constructor không bị phơi ra công khai; dữ liệu mỗi hằng số là bất biến; cách mở rộng chức năng dùng interface hoặc phần thân hằng số khi phù hợp; mã giao tiếp không dựa trên `ordinal()`.

## 13. Ghi nhớ trọng tâm

- **Enum có superclass cố định:** `Enum<E>`; không khai báo `extends` và không tự định nghĩa subclass thông thường.
- **Các đối tượng hợp lệ là những hằng số đã khai báo:** không dùng `new`, `clone` hoặc reflection thông thường để nhân bản enum.
- **Constructor chỉ phục vụ tạo hằng số:** có quyền truy cập `private`, được compiler sử dụng trong quá trình khởi tạo; không thể gọi trực tiếp từ code thông thường.
- **Enum vẫn hỗ trợ đa hình có kiểm soát:** có thể triển khai interface, và class body trên từng hằng số có thể ghi đè hoặc cài đặt phương thức.
- **Không nên nói mọi enum đều final:** enum không có constant body thì ngầm định `final`; enum có constant body thì ngầm định `sealed` trong đặc tả hiện đại.
- **An toàn khởi tạo khác an toàn trạng thái mutable:** khi cần dữ liệu chia sẻ có thể thay đổi, phải áp dụng cơ chế đồng bộ thích hợp.
- **Độ ổn định của dữ liệu bên ngoài là quyết định thiết kế:** phân biệt `name()`, `ordinal()` và mã nghiệp vụ; đừng dùng thứ tự hằng số để lưu trữ.

### Tài liệu chuẩn

- [Java Language Specification, `8.9 — Enum Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9)
- [Java Language Specification, `8.9.1 — Enum Constants](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9.1)
- [Java Language Specification, `8.9.2 — Enum Body Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9.2)
- [Java API — java.lang.Enum](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html)
