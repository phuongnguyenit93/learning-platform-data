# Danh tính, tuần tự hóa và các giả định không nên đặt lên đối tượng lambda

Trong Java, một biểu thức lambda như `x -> x + 1` có thể được gán vào biến, truyền cho một phương thức, lưu trong bộ sưu tập hoặc trả về từ một phương thức khác. Vì thế, lambda tham gia chương trình như **một đối tượng thực thi một functional interface**. Nhưng điều đó **không** có nghĩa ta được quyền suy luận về đối tượng ấy giống như một thực thể miền có danh tính ổn định, tên lớp cố định hay biểu diễn tuần tự hóa bền vững.

Xem hai lần yêu cầu tạo một hàm tăng số:

~~~java
import java.util.function.IntUnaryOperator;

class Example {
    static IntUnaryOperator incrementer() {
        return x -> x + 1;
    }

    static void demo() {
        IntUnaryOperator a = incrementer();
        IntUnaryOperator b = incrementer();

        System.out.println(a.applyAsInt(5)); // 6
        System.out.println(b.applyAsInt(5)); // 6
        System.out.println(a == b);          // Không nên giả định true hay false
    }
}
~~~

**Hai hàm cho cùng kết quả không chứng minh chúng là cùng một đối tượng**, và **hai lần đánh giá biểu thức lambda không bảo đảm tạo ra hai đối tượng khác nhau**. Java cho phép runtime chọn cách tạo hoặc tái sử dụng đối tượng lambda miễn là ngữ nghĩa chương trình được giữ đúng theo đặc tả. Chính vì vậy, viết chương trình phụ thuộc vào `==`, `System.identityHashCode`, tên lớp runtime hoặc định dạng serialization của lambda là một quyết định dễ hỏng khi thay compiler, JDK hoặc cách tổ chức mã.

Bài thuộc chương **Lambda trong Java** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm không chỉ là cú pháp `->`, mà là những giới hạn cần hiểu khi dùng lambda để xây dựng chương trình theo tư duy **hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và cô lập tác dụng phụ**.

Sau bài này, bạn có thể:

- Phân biệt **hành vi của hàm** với **danh tính đối tượng** thực thi hàm.
- Giải thích vì sao không được dựa vào `==`, `equals`, `hashCode`, `getClass()` hoặc tên lớp sinh ra cho lambda.
- Hiểu điều kiện để lambda có thể **được tuần tự hóa** và các giới hạn tương thích của cơ chế Java serialization.
- Nhận diện rủi ro khi lambda capture biến, đối tượng có thể sửa, receiver `this` hoặc đối tượng không serializable.
- Thiết kế cache, listener, registry, tác vụ phân tán và DTO mà **không gắn hợp đồng nghiệp vụ vào chi tiết triển khai lambda**.
- Kiểm thử dựa trên **đầu vào/đầu ra và hiệu ứng được cam kết**, thay vì chi tiết đối tượng mà đặc tả không hứa hẹn.

Các ví dụ dùng Java 17 trở lên (một số phần dùng `record`), trừ nơi ghi rõ ngược lại. Những nguyên tắc về danh tính và tuần tự hóa lambda áp dụng rộng hơn cho Java hỗ trợ lambda.

## 1. Lambda Java là giá trị hàm được nhìn qua functional interface

Một **functional interface** có đúng một phương thức trừu tượng làm *functional method* (không tính các phương thức của `Object` theo quy tắc xác định interface). Một biểu thức lambda phải được đặt trong **target type** tương thích:

~~~java
import java.util.function.IntUnaryOperator;
import java.util.function.Predicate;
import java.util.function.Function;

IntUnaryOperator doubleIt = x -> x * 2;
Predicate<String> nonBlank = s -> !s.isBlank();
Function<String, Integer> length = s -> s.length();

System.out.println(doubleIt.applyAsInt(7)); // 14
System.out.println(nonBlank.test("hi"));   // true
System.out.println(length.apply("Java"));  // 4
~~~

Java thực hiện **target typing**: cùng một thân lambda có thể phù hợp với nhiều functional interface khác nhau tùy ngữ cảnh.

~~~java
import java.util.function.Function;
import java.util.function.UnaryOperator;

Function<Integer, Integer> f = x -> x + 1;
UnaryOperator<Integer> g = x -> x + 1;
~~~

Điều này không biến lambda thành một kiểu hàm cấu trúc độc lập với mọi interface. Mã gọi được phép sử dụng **hợp đồng của target interface**, chẳng hạn `apply` hoặc `applyAsInt`, chứ không nên suy đoán một lớp triển khai ổn định phía sau.

Với phương thức tham chiếu (**method reference**), nguyên tắc cũng tương tự:

~~~java
Function<String, Integer> length = String::length;
~~~

`String::length` là cách diễn đạt một hành vi theo functional interface, **không** phải giấy chứng nhận rằng runtime có một đối tượng singleton duy nhất đại diện cho phương thức `length`.

### 1.1. Hàm như dữ liệu không đồng nghĩa một thực thể miền có ID

Một `Customer`, `Invoice` hoặc `TaskDefinition` có thể cần **mã định danh** để lưu, so sánh, đối soát hoặc gửi qua mạng. Lambda Java là **giá trị hành vi**: nó diễn đạt *cách xử lý*, không tự cung cấp một ID nghiệp vụ.

| Điều được phép dựa vào | Điều không nên suy ra |
| --- | --- |
| Lambda tương thích functional interface đã chọn | Có tên lớp Java ổn định theo source |
| Gọi functional method thực thi hành vi theo ngữ nghĩa lambda | Mỗi lần đánh giá sẽ tạo object mới |
| Có thể giữ tham chiếu lambda trong một biến hoặc field | Mọi lần tạo lambda tương đương sẽ trả cùng tham chiếu |
| Có thể truyền lambda cho API nhận functional interface | `equals` tự hiểu hai hàm có cùng thuật toán |
| Có thể capture giá trị từ phạm vi từ vựng | Capture làm mọi dữ liệu trở thành bất biến hoặc serializable |

## 2. Đặc tả Java nói gì về danh tính đối tượng lambda?

Điểm mấu chốt nằm ở **Java Language Specification, mục 15.27.4 về đánh giá biểu thức lambda**: **danh tính của kết quả đánh giá một biểu thức lambda là không thể dự đoán theo hợp đồng ngôn ngữ**. Một cách triển khai có thể tạo đối tượng mới mỗi lần, hoặc tái sử dụng đối tượng hiện có, khi vẫn giữ đúng ngữ nghĩa.

Từ đó, lập trình viên **không được khẳng định**:

~~~text
Mỗi lần gặp biểu thức lambda -> chắc chắn new object.
Mọi lần gặp một lambda không capture -> chắc chắn cùng singleton.
Hai lambda có thân giống nhau -> chắc chắn cùng identity.
Hai lambda có thân khác nhau -> luôn suy luận được identity bằng phép so sánh.
~~~

Ví dụ:

~~~java
import java.util.function.Supplier;

class IdentityDemo {
    static Supplier<String> create() {
        return () -> "ready";
    }

    static void run() {
        Supplier<String> first = create();
        Supplier<String> second = create();

        // Mục tiêu ổn định: cả hai thực hiện được hành vi.
        System.out.println(first.get());  // ready
        System.out.println(second.get()); // ready

        // Không có hợp đồng ổn định cho kết quả này:
        System.out.println(first == second);
    }
}
~~~

Một JDK cụ thể có thể tái sử dụng **lambda không capture** nhằm giảm cấp phát. Nhưng đây là **lựa chọn triển khai**, không phải luật mà code nghiệp vụ được quyền dựa vào. Với lambda capture dữ liệu, runtime phải bảo toàn hành vi phụ thuộc vào dữ liệu được capture; điều đó cũng không cấp cho ta quyền suy đoán chính xác chiến lược cấp phát.

### 2.1. Khi nào `==` vẫn có ý nghĩa?

`==` trên các tham chiếu Java luôn kiểm tra **cùng đối tượng hay không**. Điều sai là dùng nó để trả lời **“hai hàm có cùng hành vi không?”**.

~~~java
Runnable callback = () -> System.out.println("done");
Runnable alias = callback;

System.out.println(callback == alias); // true
~~~

`alias` được gán từ **chính tham chiếu `callback`**, nên hai biến chỉ cùng một đối tượng đã có. Không có biểu thức lambda mới nào được đánh giá ở dòng gán. Đây là bảo đảm của **phép gán tham chiếu**, không phải bảo đảm rằng runtime luôn trả cùng instance cho mọi đánh giá lambda giống nhau.

Vì vậy, lưu **một tham chiếu cụ thể** để đăng ký rồi hủy đăng ký listener có thể hợp lý; dùng **hai lần viết lại biểu thức lambda** để mong nhận cùng tham chiếu thì không.

## 3. `equals`, `hashCode` và `System.identityHashCode` không biểu diễn bình đẳng hàm

Trong Java, `Object.equals` theo triển khai mặc định là so sánh danh tính. Functional interface không bắt buộc các đối tượng lambda phải cài một quy tắc bình đẳng hành vi.

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator plusOne = n -> n + 1;
IntUnaryOperator alsoPlusOne = n -> n + 1;

System.out.println(plusOne.applyAsInt(10));     // 11
System.out.println(alsoPlusOne.applyAsInt(10)); // 11

// Không dùng hai biểu thức này như phép so sánh "cùng hàm".
System.out.println(plusOne.equals(alsoPlusOne));
System.out.println(plusOne == alsoPlusOne);
~~~

`System.identityHashCode(object)` trả một mã băm dựa trên danh tính đối tượng theo cơ chế Java, **không phải ID duy nhất của hàm**, không được bảo đảm không trùng giữa hai đối tượng, và không nên lưu làm khóa bền vững.

~~~java
System.out.println(System.identityHashCode(plusOne));
~~~

Kết quả là một số dùng cho mục đích chẩn đoán hoặc cấu trúc dữ liệu cần identity trong một tiến trình, không phải:

- Mã định danh nghiệp vụ có thể gửi qua mạng.
- Hash của mã nguồn lambda.
- Bằng chứng hai lambda có cùng ngữ nghĩa khi cùng mã hash.
- Giá trị được hứa hẹn ổn định giữa những lần chạy chương trình.

**So sánh hai hàm bằng hành vi trên một vài dữ liệu thử cũng không chứng minh chúng bằng nhau cho mọi đầu vào.** Bài toán bình đẳng tổng quát của hai chương trình không thể được giải quyết bằng một `equals` đơn giản. Nếu nghiệp vụ cần khái niệm **“cùng quy tắc”**, hãy mô hình hóa quy tắc đó bằng **dữ liệu có thể so sánh**, không dùng identity của closure.

## 4. Không dùng lambda làm khóa cache theo ý nghĩa nghiệp vụ

Một thiết kế dễ sai là cache theo key kiểu `Function`:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.function.IntUnaryOperator;

Map<IntUnaryOperator, String> cache = new HashMap<>();

IntUnaryOperator first = x -> x + 5;
IntUnaryOperator second = x -> x + 5;

cache.put(first, "result-for-plus-five");

// Không có cam kết rằng hàm giống ngữ nghĩa sẽ lấy được entry này.
String found = cache.get(second);
~~~

`HashMap` dựa vào `equals` và `hashCode` của khóa, không biết callback biểu diễn một phép cộng 5. Việc `cache.get(second)` có ra entry hay không không phải điều ta được quyền xây thành hợp đồng cho hai biểu thức lambda tương đương.

### 4.1. Thay bằng khóa dữ liệu có nghĩa

Nếu đây là một quy tắc cộng số, hãy mã hóa bằng một kiểu giá trị:

~~~java
import java.util.Map;
import java.util.HashMap;
import java.util.function.IntUnaryOperator;

record AddRule(int delta) {}

Map<AddRule, IntUnaryOperator> operators = new HashMap<>();
AddRule key = new AddRule(5);

operators.put(key, x -> x + key.delta());

IntUnaryOperator operator = operators.get(new AddRule(5));
System.out.println(operator.applyAsInt(10)); // 15
~~~

`record` tự cung cấp các thao tác bình đẳng theo những thành phần được khai báo, nên `new AddRule(5)` và một giá trị `AddRule(5)` khác có thể được dùng làm **cùng khóa logic**.

Đây là sự tách biệt quan trọng:

~~~text
AddRule(5)              -- dữ liệu mô tả quy tắc và được dùng làm ID logic
          |
          v
compileRule(AddRule(5))
          |
          v
IntUnaryOperator        -- đối tượng thực thi quy tắc ở runtime
~~~

Nếu nhiều luồng truy cập và thay đổi cache, cần loại map/concurrency policy thích hợp (ví dụ `ConcurrentHashMap` khi phù hợp), không phải chỉ đổi key là đủ an toàn đồng thời.

### 4.2. Nếu cố ý cần cache theo cùng instance

Có trường hợp API nói rõ **key là cùng đối tượng callback**, chẳng hạn lưu metadata cho một handler đã được đăng ký. Khi đó có thể giữ **tham chiếu được cấp ra** làm key; nếu muốn identity thay vì `equals`, Java còn có `IdentityHashMap`. Nhưng đây là hợp đồng **theo instance cụ thể** trong vòng đời một tiến trình, hoàn toàn khác **so sánh hai hàm có cùng ý nghĩa**.

Hãy chọn và ghi rõ bạn đang định danh **quy tắc**, **tác vụ**, **đăng ký** hay **đối tượng callback cụ thể**.

## 5. Listener: phải giữ đúng tham chiếu để hủy đăng ký

Nhiều API sự kiện yêu cầu người gọi cung cấp **đúng listener đã đăng ký** khi muốn hủy đăng ký. Việc viết lại một method reference hoặc một lambda không bảo đảm trả về đúng instance cũ.

Ví dụ về **mẫu thiết kế nguy hiểm**:

~~~java
// Giả sử eventSource có addListener/removeListener nhận Consumer<Event>.
eventSource.addListener(this::handleEvent);

// Không nên giả định lần đánh giá thứ hai tạo đúng cùng object.
eventSource.removeListener(this::handleEvent);
~~~

Các tên `eventSource`, `Event`, `handleEvent` ở đây minh họa một API listener, không phải các định nghĩa độc lập có sẵn. Rủi ro là: hai method reference được đánh giá ở hai vị trí/lần khác nhau; nếu API hủy bằng **tham chiếu listener đã nhận**, lời gọi hủy có thể không trúng đăng ký ban đầu.

### 5.1. Giải pháp: lưu tham chiếu callback một lần

~~~java
import java.util.function.Consumer;

class Event {}

interface EventSource {
    void addListener(Consumer<Event> listener);
    void removeListener(Consumer<Event> listener);
}

final class Controller {
    private final EventSource eventSource;
    private final Consumer<Event> listener = this::handleEvent;

    Controller(EventSource eventSource) {
        this.eventSource = eventSource;
    }

    void start() {
        eventSource.addListener(listener);
    }

    void stop() {
        eventSource.removeListener(listener);
    }

    private void handleEvent(Event event) {
        // Xử lý sự kiện ở ranh giới có tác dụng phụ.
    }
}
~~~

`listener` chỉ được tạo và gán một lần cho mỗi đối tượng `Controller`; `start` và `stop` dùng **cùng tham chiếu**. Đây là cách làm có căn cứ nếu `EventSource` thiết kế theo hợp đồng nhận/hủy bằng cùng listener. Trong hệ thống thực tế, còn cần xử lý khả năng `start` gọi nhiều lần, đăng ký trùng, đóng tài nguyên và thread safety.

**Không nhất thiết mọi API dùng listener identity.** Một số API trả token hoặc handle đăng ký. Nếu vậy, hãy ưu tiên lưu **token đăng ký** vì đó mới là ID do API cam kết.

## 6. Không xem `getClass()` và tên lớp runtime là hợp đồng

Một lambda được nhìn như đối tượng có phương thức `getClass()`, nhưng **lớp triển khai cụ thể** có thể do runtime và compiler lựa chọn.

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator transform = value -> value * 3;

System.out.println(transform.getClass());
System.out.println(transform.getClass().getName());
System.out.println(transform.toString());
~~~

Những chuỗi in ra có thể mang thông tin về lớp sinh động hoặc cách triển khai ở một JDK cụ thể. **Không nên**:

- Lưu `transform.getClass().getName()` như định danh lâu dài của thao tác.
- Dự đoán tên lớp có tiền tố/hậu tố cụ thể hoặc thứ tự tạo lớp.
- Suy ra lambda chắc chắn có một field capture với tên xác định.
- Dựa vào `getDeclaredFields()` để đọc cấu trúc closure nhằm triển khai nghiệp vụ.
- Dùng `toString()` của lambda làm nội dung JSON hoặc khóa lookup.

Java có thể dùng những cơ chế runtime khác nhau để hiện thực lambda; ví dụ, một số JDK dùng kỹ thuật lớp được sinh động hoặc **hidden classes**. Chi tiết đó giúp hiểu hệ thống, nhưng **không phải hợp đồng ở cấp mã nguồn**.

### 6.1. `instanceof` có ý nghĩa; tên lớp sinh ra thì không

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator triple = n -> n * 3;

System.out.println(triple instanceof IntUnaryOperator); // true
~~~

Ta có thể dựa vào **target functional interface** mà chương trình đã chọn. Không nên suy ra một lớp Java cụ thể nằm sau interface ấy.

### 6.2. Tương quan với reflection và framework

Một số framework suy luận tên property hoặc phương thức bằng cách khảo sát lambda hay **method reference** ở runtime. Những thư viện như vậy có thể dùng metadata, phương thức riêng hoặc quy ước compiler. Nếu một framework **công bố API và các giới hạn hỗ trợ**, người dùng có thể dựa vào hợp đồng cụ thể của framework; tuy nhiên, không nên tự tạo một cơ chế reflection phụ thuộc vào tên lớp lambda hoặc các field được sinh động rồi coi nó là tính chất phổ quát của Java.

Khi cần ánh xạ trường dữ liệu, các lựa chọn ổn định hơn thường là **tên trường được công bố**, annotation, schema, metamodel hoặc descriptor do framework quản lý.

## 7. Không đồng bộ trên đối tượng lambda tùy tiện

Nếu runtime có quyền tái sử dụng hay tạo mới đối tượng lambda, việc dùng lambda làm **khóa đồng bộ** chỉ dựa trên giả định “cùng biểu thức thì cùng object” là sai.

~~~java
Runnable task = () -> doWork();

// Không nên chọn khóa này chỉ vì task là một lambda.
synchronized (task) {
    // ...
}
~~~

Trong đoạn trên, `task` là một tham chiếu cụ thể nên `synchronized(task)` vẫn có ngữ nghĩa **khóa monitor của object đó**. Rủi ro thực sự là:

- Các đoạn code khác **tạo lại lambda** rồi tưởng đang khóa cùng đối tượng.
- Một library nhận object `task` cũng có thể đồng bộ trên nó, gây coupling không dự kiến.
- Việc dùng đối tượng callback làm khóa che khuất mục đích đồng bộ và tạo rủi ro khi refactor.

### 7.1. Dùng khóa có vòng đời và chủ sở hữu rõ ràng

~~~java
final class SafeCounter {
    private final Object lock = new Object();
    private int count;

    void increment() {
        synchronized (lock) {
            count++;
        }
    }

    int current() {
        synchronized (lock) {
            return count;
        }
    }
}
~~~

Ở đây, **`lock` là đối tượng khóa được thiết kế riêng**, không dựa vào chiến lược cấp phát lambda. Với hệ thống có nhiều luồng hoặc cấu trúc đồng thời phức tạp hơn, có thể cân nhắc `AtomicInteger`, `Lock`, immutable snapshot và các công cụ `java.util.concurrent` phù hợp.

Tương tự, không dùng lambda làm sentinel duy nhất cho một tài nguyên hay khóa quản lý tiến trình nếu chưa có hợp đồng identity cụ thể. Hãy tạo **ID hoặc đối tượng khóa riêng**.

## 8. Capture: giữ binding theo lexical scope không đồng nghĩa bất biến

Lambda Java dùng **lexical scope** để tìm tên từ phạm vi nơi nó được viết. Lambda có thể capture các biến cục bộ **final hoặc effectively final**.

~~~java
import java.util.function.IntUnaryOperator;

class CaptureDemo {
    static IntUnaryOperator adder(int delta) {
        return value -> value + delta;
    }

    static void demo() {
        IntUnaryOperator plusFive = adder(5);
        System.out.println(plusFive.applyAsInt(10)); // 15
    }
}
~~~

`delta` không bị gán lại trong `adder`, nên phù hợp điều kiện effectively final. Lambda được trả về vẫn dùng được giá trị capture sau khi lời gọi `adder` kết thúc. Điều này giống ý tưởng **closure** trong lập trình hàm, nhưng Java có những quy tắc riêng về biến cục bộ và object.

### 8.1. Không capture biến cục bộ rồi gán lại

~~~java
int delta = 5;
IntUnaryOperator add = value -> value + delta;

// delta = 10; // Nếu thêm gán này, đoạn capture phía trên không hợp lệ:
               // delta không còn effectively final.
~~~

Đây là ràng buộc về **biến cục bộ được capture**. Nó không có nghĩa mọi giá trị Java đi qua lambda đều bất biến.

### 8.2. Capture tham chiếu tới object có thể sửa

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntSupplier;

AtomicInteger amount = new AtomicInteger(3);
IntSupplier readAmount = () -> amount.get();

System.out.println(readAmount.getAsInt()); // 3
amount.set(9);
System.out.println(readAmount.getAsInt()); // 9
~~~

Binding cục bộ `amount` không bị gán lại, nhưng **đối tượng `AtomicInteger` được tham chiếu có trạng thái thay đổi**. Lambda không giữ một snapshot bất biến của giá trị số nguyên 3.

`AtomicInteger` có thể hữu ích cho đồng thời, nhưng hàm `readAmount` **không phải hàm thuần theo tham số rỗng**: kết quả phụ thuộc trạng thái bên ngoài thay đổi giữa các lần gọi.

### 8.3. Capture `this` và method reference có receiver

~~~java
import java.util.function.IntSupplier;

final class Meter {
    private int reading;

    Meter(int initial) {
        this.reading = initial;
    }

    IntSupplier reader() {
        return () -> this.reading;
    }

    void setReading(int value) {
        this.reading = value;
    }
}

Meter meter = new Meter(7);
IntSupplier read = meter.reader();

System.out.println(read.getAsInt()); // 7
meter.setReading(11);
System.out.println(read.getAsInt()); // 11
~~~

Trong lambda `() -> this.reading`, **`this` là đối tượng bao quanh nơi lambda được viết**. Điều này khác một anonymous inner class, trong đó `this` ở thân anonymous class tham chiếu tới instance anonymous class đó.

Một method reference gắn receiver như `meter::someMethod` cũng có thể giữ receiver cần thiết để gọi hàm sau này. **Việc giữ receiver còn có hệ quả về vòng đời**: nếu callback tồn tại lâu, nó có thể giữ object và các tài nguyên liên quan còn được tham chiếu.

## 9. Pure function là đặc tính hành vi, không phải cú pháp `->`

Hai lambda có cùng cú pháp tổng quát nhưng khác bản chất:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntUnaryOperator;

IntUnaryOperator pureDouble = x -> x * 2;

AtomicInteger calls = new AtomicInteger();
IntUnaryOperator countedDouble = x -> {
    calls.incrementAndGet();
    return x * 2;
};
~~~

`pureDouble` không đọc hoặc sửa trạng thái bên ngoài và trả kết quả chỉ theo đầu vào. `countedDouble` tăng một bộ đếm nên có **tác dụng phụ quan sát được**. Việc dùng lambda không tự động đem lại **referential transparency**.

Một lambda không capture cũng có thể không thuần:

~~~java
import java.util.function.LongSupplier;

LongSupplier now = System::currentTimeMillis;
~~~

`now.getAsLong()` phụ thuộc đồng hồ hệ thống. Ngược lại, một lambda capture **giá trị bất biến** có thể thuần theo ngữ nghĩa mong muốn:

~~~java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator multiplyBy(int factor) {
    return x -> x * factor;
}
~~~

**Tư duy FP cần bảo vệ hành vi và dữ liệu**, không chỉ chọn đúng cú pháp hàm. Nếu cần đồng hồ, random, I/O hoặc cấu hình thay đổi, hãy xem xét truyền nguồn dữ liệu như tham số hoặc cô lập thao tác ở lớp biên.

## 10. Serialization: lambda có được ghi ra byte không?

**Không phải mọi lambda Java mặc nhiên serializable.** Một biểu thức lambda có thể được tuần tự hóa khi **target type** của nó là một functional interface có yêu cầu `Serializable` phù hợp, hoặc một intersection type gồm functional interface và `Serializable`.

~~~java
import java.io.Serializable;
import java.util.function.IntUnaryOperator;

@FunctionalInterface
interface SerializableIntUnaryOperator
        extends IntUnaryOperator, Serializable {
}

SerializableIntUnaryOperator addThree = x -> x + 3;
~~~

`SerializableIntUnaryOperator` vừa có functional method `applyAsInt`, vừa đánh dấu đối tượng là phù hợp với cơ chế Java serialization.

Một cách khác:

~~~java
import java.io.Serializable;
import java.util.function.IntUnaryOperator;

IntUnaryOperator multiplyByTwo =
    (IntUnaryOperator & Serializable) (x -> x * 2);
~~~

**Intersection target type** cho biết đối tượng lambda có khả năng đáp ứng hai giao diện này. Tuy nhiên, `Serializable` chỉ là **điều kiện cần về giao diện**. Nó không bảo đảm mọi đồ thị đối tượng được capture đều tuần tự hóa được, và **không cam kết định dạng kết quả bền vững giữa các phiên bản**.

### 10.1. `Serializable` không phải một phương thức lưu byte

`Serializable` trong Java là **marker interface**; nó không đưa ra functional method nào để bạn gọi. Thao tác ghi/đọc qua `ObjectOutputStream` và `ObjectInputStream` thuộc cơ chế Java Object Serialization.

Trong nhiều ứng dụng hiện đại, cơ chế Java serialization **không phải lựa chọn mặc định** để truyền message qua mạng, lưu trạng thái nghiệp vụ lâu dài hoặc trao đổi dữ liệu với hệ thống khác. Đó là một công nghệ có hợp đồng và rủi ro riêng, không phải hệ quả tất yếu của việc dùng hàm bậc cao.

## 11. Ví dụ round-trip lambda trong cùng phiên bản chương trình

Ví dụ sau ghi một lambda serializable vào **mảng byte trong bộ nhớ** rồi đọc lại, không truy cập tệp. Nó minh họa khả năng kỹ thuật trong môi trường kiểm soát.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serializable;
import java.util.function.IntUnaryOperator;

public class LambdaSerializationDemo {

    @FunctionalInterface
    interface SerializableIntUnaryOperator
            extends IntUnaryOperator, Serializable {
    }

    static byte[] serialize(Object value) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (ObjectOutputStream out = new ObjectOutputStream(bytes)) {
            out.writeObject(value);
        }
        return bytes.toByteArray();
    }

    static Object deserialize(byte[] data)
            throws IOException, ClassNotFoundException {
        try (ObjectInputStream in = new ObjectInputStream(
                new ByteArrayInputStream(data))) {
            return in.readObject();
        }
    }

    public static void main(String[] args) throws Exception {
        SerializableIntUnaryOperator addFive = value -> value + 5;

        byte[] data = serialize(addFive);
        SerializableIntUnaryOperator restored =
            (SerializableIntUnaryOperator) deserialize(data);

        System.out.println(restored.applyAsInt(7)); // 12

        // Không khẳng định restored == addFive.
        // Không lưu data như một định dạng workflow lâu dài.
    }
}
~~~

**Điều ví dụ cam kết trong bối cảnh chạy:** lambda sau khi đọc lại tiếp tục thực hiện phép cộng 5. Không có lý do nghiệp vụ nào để yêu cầu instance sau deserialize phải là **cùng đối tượng** ban đầu, hoặc việc gọi `getClass()` phải trả tên lớp giống mọi lần chạy.

**Giới hạn rất quan trọng:** mã này là bài minh họa với byte **do chính chương trình tạo ra trong một lần thực thi đáng tin cậy**. Không được mở rộng thành lời khuyên deserialize byte từ người dùng, mạng hoặc nguồn không tin cậy bằng `ObjectInputStream`; Java object deserialization có rủi ro bảo mật nghiêm trọng.

## 12. Capture một object không serializable có thể khiến ghi thất bại

Giả sử target type của lambda đánh dấu `Serializable`, nhưng thân hàm dùng một **đối tượng cấu hình** không serializable:

~~~java
import java.io.Serializable;
import java.util.function.IntUnaryOperator;

@FunctionalInterface
interface SerializableOp extends IntUnaryOperator, Serializable {}

final class Settings {
    final int delta;

    Settings(int delta) {
        this.delta = delta;
    }
    // Không implements Serializable.
}

class CaptureSerializationExample {
    static SerializableOp create(Settings settings) {
        return x -> x + settings.delta;
    }
}
~~~

`settings` là tham chiếu mà lambda cần để tính `settings.delta`. Khi object serialization cố tuần tự hóa lambda này, nó có thể phải tuần tự hóa **giá trị được capture**. Vì `Settings` không triển khai giao diện serialization thích hợp, việc ghi đối tượng như ví dụ có thể thất bại với **`NotSerializableException`**.

**Không được suy ra**:

~~~text
Lambda implements Serializable
    -> mọi object được nó capture đều serializable
    -> writeObject chắc chắn thành công
~~~

Ngay cả khi mọi đối tượng capture đều serializable, hệ thống vẫn phải kiểm soát **tính tương thích của class**, dữ liệu nhạy cảm, phiên bản và bảo mật của việc deserialize.

### 12.1. Capture `this` cũng là capture một đối tượng

~~~java
import java.io.Serializable;
import java.util.function.Supplier;

final class ReportService {
    private final String prefix = "report-";

    Supplier<String> createSupplier() {
        return (Supplier<String> & Serializable)
            () -> prefix + System.currentTimeMillis();
    }
}
~~~

Lambda tham chiếu field `prefix` của instance bao ngoài và vì thế có thể liên quan đến **`this`**. Nếu `ReportService` hoặc những đối tượng cần được capture không serializable, ta không thể chỉ dựa vào intersection cast để kết luận việc ghi sẽ thành công.

Ví dụ trên còn đọc đồng hồ nên **không phải hàm thuần**, và minh họa rằng “lambda serializable” không đồng nghĩa “lambda deterministic”.

Khi một phép tính chỉ cần **giá trị primitive hoặc chuỗi bất biến**, nên ưu tiên truyền rõ giá trị đó vào factory thay vì capture cả service, repository hoặc object lớn. Cách này giúp giảm phụ thuộc ẩn và các rủi ro về vòng đời.

## 13. Vì sao serialization của lambda không ổn định để lưu lâu dài?

Đặc tả Java **không khuyến khích dựa vào serialization của lambda cho việc lưu trữ lâu dài**. Đối tượng lambda không có một *tên class nguồn và danh sách field* ổn định được định nghĩa giống cách ta tự thiết kế một DTO hay record.

Khi một ứng dụng thay đổi, các yếu tố sau có thể ảnh hưởng việc đọc lại lambda đã được serialize:

- Biên dịch lại mã và thay đổi cấu trúc lambda.
- Đổi tên, di chuyển, hoặc sửa phương thức chứa lambda.
- Đổi kiểu capture, chữ ký functional interface hoặc thứ tự những biểu thức liên quan.
- Thay JDK, compiler, cách tạo lớp tại runtime hoặc class loader.
- Thay cơ chế phân phối ứng dụng làm mất phiên bản mã nguồn tương ứng.

Vì vậy, các giả định sau đều nguy hiểm:

~~~text
serialize(lambda) hôm nay
  -> ghi bytes vào database
  -> deploy phiên bản mới trong năm sau
  -> deserialize vẫn tái tạo chính xác "cùng hàm" như cũ
~~~

**Không có hợp đồng tổng quát như vậy.** Một thử nghiệm round-trip thành công trong cùng build chỉ xác nhận trường hợp đó, không chứng minh định dạng ổn định giữa các bản phát hành.

### 13.1. Java có `SerializedLambda`, nhưng đó không phải schema nghiệp vụ

`java.lang.invoke.SerializedLambda` là một lớp trong thư viện chuẩn hỗ trợ cơ chế serialization đối với lambda. Nó có thể chứa thông tin về functional interface, cách triển khai, những giá trị capture và các chi tiết liên quan tới việc tái dựng lambda.

**Sự tồn tại của lớp này không có nghĩa** developer nên:

- Coi nội dung metadata như JSON schema vĩnh viễn cho quy tắc nghiệp vụ.
- Suy ra mã phương thức sinh động rồi lưu lâu dài để chạy lại ở phiên bản khác.
- Dùng tên phương thức triển khai hoặc lớp runtime làm khóa dữ liệu.
- Xây cơ chế RPC từ bytes của `SerializedLambda` mà không có hợp đồng phiên bản và bảo mật riêng.

Nếu một thư viện khai thác `SerializedLambda` cho tính năng được hỗ trợ, phải hiểu **điều kiện và phiên bản mà chính thư viện cam kết**. Đó không phải một bảo đảm chung cho mọi lambda và mọi JVM.

## 14. Không deserialize Java object từ nguồn không tin cậy

Java Object Serialization có thể kích hoạt quá trình dựng object và các hành vi liên quan trong đồ thị đối tượng. Vì vậy, `ObjectInputStream.readObject()` đối với **nguồn byte không tin cậy** không đơn thuần tương đương với đọc JSON vào một object dữ liệu vô hại.

**Nguyên tắc an toàn:**

- Không chấp nhận một Java serialized lambda/object từ request HTTP hoặc message queue công khai rồi deserialize tùy tiện.
- Nếu bắt buộc dùng Java serialization trong một hệ thống cũ có kiểm soát, cần giới hạn kiểu cho phép, nguồn tin cậy, kích thước, độ sâu đồ thị và chính sách bảo mật phù hợp (ví dụ serialization filters trong Java).
- Với giao tiếp mạng và lưu trữ nghiệp vụ, thường ưu tiên **schema dữ liệu tường minh** như JSON, Protocol Buffers hoặc một định dạng phù hợp với yêu cầu.
- Không để client gửi **mã thực thi dưới dạng lambda** rồi cho server tự động chạy chỉ dựa trên việc deserialize thành công.

Ngay cả khi có bộ lọc, một cơ chế truyền **hành vi thực thi** xuyên ranh giới tin cậy đòi hỏi mô hình bảo mật, phân quyền và sandbox riêng. Đối tượng serializable không phải là một capability an toàn mặc định.

## 15. Thay serialize lambda bằng mô tả quy tắc bằng dữ liệu

Giả sử ứng dụng cần lưu một quy tắc tính giá để chạy lại sau khi deploy. Thay vì lưu object `IntUnaryOperator`, ta có thể lưu **loại quy tắc và tham số**.

~~~java
import java.util.function.IntUnaryOperator;

enum OperationKind {
    ADD, MULTIPLY
}

record OperationSpec(OperationKind kind, int argument) {}

final class OperationFactory {
    static IntUnaryOperator compile(OperationSpec spec) {
        return switch (spec.kind()) {
            case ADD -> x -> x + spec.argument();
            case MULTIPLY -> x -> x * spec.argument();
        };
    }
}

class Example {
    static void demo() {
        OperationSpec savedRule =
            new OperationSpec(OperationKind.ADD, 5);

        IntUnaryOperator action =
            OperationFactory.compile(savedRule);

        System.out.println(action.applyAsInt(10)); // 15
    }
}
~~~

Đây là hai tầng có trách nhiệm rõ:

| Tầng | Trách nhiệm | Có nên lưu lâu dài? |
| --- | --- | --- |
| `OperationSpec` | Dữ liệu mô tả quy tắc được phép, có kiểu và giá trị | Có thể, sau khi thiết kế schema/version |
| `IntUnaryOperator` | Hàm thực thi được tạo từ mô tả quy tắc | Thông thường không cần |

Để lưu qua JSON, có thể đưa `OperationKind` thành một mã chuỗi ổn định (`"ADD"`, `"MULTIPLY"`) và `argument` thành số nguyên trong phạm vi kiểm tra. Khi load, **decode**, **validate** và **compile** lại quy tắc bằng code đang được triển khai.

**Không nên dùng tùy tiện tên `enum` nếu schema cần tồn tại nhiều năm**: hãy có chính sách version/migration khi thêm, đổi hoặc xóa loại quy tắc.

### 15.1. Những lợi ích thực tế

- **Dễ so sánh:** hai `OperationSpec(ADD,5)` có ngữ nghĩa quy tắc giống nhau theo hợp đồng đã định nghĩa.
- **Dễ cache:** dùng `OperationSpec` làm khóa logic, không phụ thuộc instance lambda.
- **Dễ kiểm tra:** chỉ cho phép danh sách thao tác và tham số hợp lệ, thay vì chấp nhận code tùy ý.
- **Dễ lưu:** DTO/schema có thể được version hóa và chuyển đổi.
- **Dễ chạy lại:** hệ thống có thể biên dịch lại hành vi từ dữ liệu theo phiên bản quy tắc đã xác định.

Nếu cần lưu **một chiến lược phức tạp**, có thể thiết kế một AST hoặc DSL có giới hạn và interpreter. Đây là kiến trúc **data describing behavior**, khác với việc gửi một closure Java đã serialize.

## 16. Những giả định về identity dễ làm hệ thống phân tán sai

Một đối tượng lambda trong tiến trình A không có ID có ý nghĩa với tiến trình B. Ngay cả khi source code trong hai tiến trình giống nhau, **reference identity** không phải thứ có thể so sánh qua biên JVM.

~~~text
Process A:
    lambda object A -- identity chỉ có nghĩa trong tiến trình A
        |
      HTTP / Queue
        |
        v
Process B:
    lambda object B -- môi trường và runtime khác
~~~

Những lỗi thiết kế thường gặp:

1. Dùng `System.identityHashCode(handler)` làm mã tác vụ trong message.
2. Lưu `handler.getClass().getName()` để nhận diện quy tắc sau khi deploy.
3. Gửi bytes Java serialized lambda rồi cho worker khác thực thi.
4. Dùng một `HashMap<Function, ...>` làm kho metadata bền vững cho các quy tắc được tạo lại.
5. Dựa vào việc callback không capture được JVM cache thành singleton.

Thay thế:

- **Task ID** hoặc **registration ID** do ứng dụng cấp với vòng đời và tính duy nhất rõ.
- **RuleSpec/Command DTO** có schema và phiên bản.
- Các hàm xử lý được ánh xạ từ **ID logic** bằng registry trong mỗi tiến trình.
- Trạng thái nghiệp vụ được lưu bằng **dữ liệu**, còn logic thực thi nằm trong phiên bản phần mềm đã triển khai.

Đây cũng là một lý do quan trọng để tách **functional core** và **imperative shell**. Logic thuần có thể được tái tạo từ đầu vào tường minh; I/O, persistence, retry và định danh tác vụ được quản lý bởi lớp biên có hợp đồng vận hành.

## 17. `Stream`, lazy evaluation và danh tính lambda

Lambda thường được dùng với Stream API:

~~~java
import java.util.List;

List<Integer> values = List.of(1, 2, 3);
List<Integer> result = values.stream()
    .map(x -> x * 2)
    .filter(x -> x > 2)
    .toList();

System.out.println(result); // [4, 6]
~~~

Các bước `map` và `filter` là **mô tả phép xử lý** trong pipeline stream; việc tiêu thụ thực tế thường được kích hoạt bởi terminal operation như `toList()`.

Nhưng **lười đánh giá stream** không liên quan đến chuyện runtime có tái sử dụng object lambda hay không:

- Stream laziness nói về **khi nào các phần tử được xử lý**.
- Lambda allocation/caching nói về **khi nào và có tạo đối tượng thực thi callback không**.
- Referential transparency nói về **liệu thay lời gọi hàm bằng kết quả của nó có bảo toàn hành vi không**.

Ba câu hỏi này độc lập.

### 17.1. Capture trạng thái có thể sửa trong stream

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> seen = new ArrayList<>();
List<Integer> values = List.of(1, 2, 3);

List<Integer> transformed = values.stream()
    .map(x -> {
        seen.add(x);   // side effect lên danh sách chia sẻ
        return x * 2;
    })
    .toList();
~~~

Ví dụ thể hiện một callback có **tác dụng phụ**. Trong thiết kế stream có thể song song hoặc tối ưu pipeline, điều này làm việc suy luận về thứ tự và đồng thời khó hơn. Không nên mặc định mọi callback side-effect sẽ được gọi đúng một lần theo thứ tự mong muốn trong mọi biến đổi stream; các API stream có những ràng buộc riêng đối với **non-interference, statelessness** và tối ưu hóa.

Lựa chọn tốt hơn là trả giá trị từ `map`, dùng collector phù hợp để tổng hợp và đặt I/O tại ranh giới rõ ràng. Không nhất thiết phải serialize hoặc so sánh identity của lambda để triển khai bất kỳ thao tác stream nào ở trên.

## 18. Kiểm thử dựa trên hợp đồng, không dựa vào lớp runtime

Một phép kiểm thử tốt xác định **đầu vào và kết quả quan sát được**:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.function.IntUnaryOperator;

class OperatorTest {
    @org.junit.jupiter.api.Test
    void additionWorks() {
        IntUnaryOperator addFive = x -> x + 5;

        assertEquals(6, addFive.applyAsInt(1));
        assertEquals(15, addFive.applyAsInt(10));
    }
}
~~~

Đoạn trên minh họa JUnit Jupiter (cần dependency thích hợp nếu đưa vào dự án). Với lambda thuần, đây là kiểu test phù hợp: xác nhận hành vi theo dữ liệu.

### 18.1. Những assertion không nên viết

~~~java
import java.util.function.Supplier;

Supplier<String> first = () -> "A";
Supplier<String> second = () -> "A";

// Sai nếu test coi đó là hợp đồng của Java:
// assertSame(first, second);
// assertNotSame(first, second);
// assertEquals("TenLopDuDoan", first.getClass().getName());
// assertEquals(fixedHash, System.identityHashCode(first));
~~~

Nếu bạn viết factory đánh giá lambda hai lần, **không có luật ngôn ngữ** cho rằng nhất định cùng hoặc khác object. Tương tự, tên lớp triển khai và identity hash code không phải hợp đồng ổn định của hàm.

### 18.2. Khi thật sự cần kiểm thử listener

Nếu listener được đăng ký một lần và phải hủy cùng tham chiếu, hãy kiểm tra **API nhận cùng tham chiếu đã lưu**:

~~~java
import java.util.function.Consumer;

Consumer<String> listener = text -> {};
Consumer<String> savedReference = listener;

// Đây là kiểm thử thuộc tính gán tham chiếu, không phải
// một suy luận về việc đánh giá lại biểu thức lambda.
System.out.println(listener == savedReference); // true
~~~

Đối với đăng ký/hủy thật, nên dùng fake event source lưu callback được truyền vào rồi xác minh callback đó được hủy; không cần dựa vào lớp nội bộ của lambda.

### 18.3. Kiểm thử serialization phải nêu phạm vi

Nếu ứng dụng **bắt buộc** dùng Serializable lambda trong một môi trường kiểm soát, một bài kiểm thử round-trip trong cùng build có thể phát hiện object capture không serializable. Tuy nhiên:

- Test cùng build **không** chứng minh tương thích sau khi deploy phiên bản mới.
- Test với một payload nhỏ **không** chứng minh an toàn deserialize từ nguồn không tin cậy.
- Test hành vi sau restore **không** có nghĩa instance restore giữ identity đối tượng gốc.

Nếu hợp đồng nghiệp vụ yêu cầu lưu bền vững nhiều năm, nên chuyển sang **mô tả quy tắc dưới dạng dữ liệu có version**, rồi viết migration/integration tests theo schema.

## 19. Danh tính, hiệu năng và những tối ưu hóa không nên đoán

Lambda có thể giúp mã súc tích, nhưng hiệu năng phụ thuộc nhiều yếu tố: kiểu capture, JIT, escape analysis, inlining, cơ chế dispatch, mức độ cấp phát và cấu trúc chương trình.

Không nên suy luận:

~~~text
Lambda không capture -> chắc chắn không cấp phát ở mọi JDK.
Lambda có capture -> chắc chắn cấp phát một object mới ở mỗi lần.
Lambda nhanh hơn/mất bộ nhớ ít hơn anonymous class trong mọi trường hợp.
getClass() đổi -> nghĩa là thuật toán nghiệp vụ đổi.
~~~

Những kết luận định lượng cần **benchmark trong môi trường mục tiêu**. Nếu hiệu năng thực sự quan trọng, sử dụng công cụ profiling hoặc benchmark phù hợp (ví dụ JMH cho microbenchmark Java) và tránh để kết quả đo trên một JDK trở thành giả thiết về ngữ nghĩa cho mọi runtime.

### 19.1. Capture và vòng đời bộ nhớ

Lambda capture tham chiếu tới một object lớn có thể giữ object đó còn được truy cập qua callback:

~~~java
import java.util.function.Supplier;

final class LargeReport {
    String summary() {
        return "done";
    }
}

static Supplier<String> makeReporter(LargeReport report) {
    return () -> report.summary();
}
~~~

Nếu callback được lưu trong registry sống lâu, **`report` có thể còn reachable** qua lambda. Không thể khẳng định mọi JVM sẽ giữ chính xác cùng những field nội bộ, nhưng chương trình không nên capture object không cần thiết rồi mong runtime tự giải phóng khi callback vẫn phải sử dụng nó.

Cách giảm rủi ro:

- Capture **giá trị nhỏ, bất biến** thay vì toàn bộ request/session/service nếu đủ.
- Quản lý vòng đời listener, subscription, task và các tham chiếu trong cache.
- Tránh dùng identity của lambda để giữ metadata trong registry khi ID logic thích hợp hơn.
- Đo bằng memory profiler khi nghi ngờ retention; không đoán từ tên lớp lambda.

## 20. So sánh lambda với anonymous class mà không ngộ nhận

Lambda và anonymous class có thể cùng triển khai một interface:

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator lambda = x -> x + 1;

IntUnaryOperator anonymous = new IntUnaryOperator() {
    @Override
    public int applyAsInt(int value) {
        return value + 1;
    }
};
~~~

Hai giá trị đều cho phép gọi `applyAsInt`. Nhưng:

| Khía cạnh | Lambda | Anonymous class |
| --- | --- | --- |
| Mục đích chính | Biểu diễn hành vi theo functional interface | Khai báo một instance lớp nặc danh |
| Object identity mỗi lần đánh giá | **Không nên dự đoán** mới hay tái sử dụng | Biểu thức `new ...` tạo đối tượng mới theo ngữ nghĩa tạo đối tượng |
| `this` trong thân | Tham chiếu instance bao ngoài theo lexical scope nếu có | Tham chiếu instance anonymous class |
| Capture biến cục bộ | Phải final/effectively final | Cũng phải theo quy tắc capture hợp lệ của Java |
| Bình đẳng hàm theo thuật toán | Không có hợp đồng mặc định | Cũng không tự có bình đẳng hành vi |
| Tuần tự hóa lâu dài | **Không nên dựa vào** serialized lambda làm schema bền vững | Cũng không nên dùng object triển khai tùy tiện như DTO bền vững |

Việc anonymous class tạo object mới với `new` **không đồng nghĩa** cứ cần identity rõ thì nên đổi mọi lambda thành anonymous class. Nếu cần ID nghiệp vụ, tốt hơn là **thêm ID hoặc model dữ liệu**. Nếu cần một instance listener duy nhất, **lưu tham chiếu** đã tạo thường là đủ.

## 21. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Mỗi lần đánh giá lambda đều tạo object mới.” | Java không cam kết; runtime có thể tái sử dụng instance. |
| “Lambda không capture chắc chắn là singleton.” | Tái sử dụng có thể xảy ra nhưng không được hứa hẹn ở cấp ngôn ngữ. |
| “Hai lambda có cùng thân thì `equals` phải true.” | Functional interface không cung cấp bình đẳng ngữ nghĩa cho hai thuật toán. |
| “`hashCode` hoặc `identityHashCode` là ID của phép tính.” | Chúng không biểu diễn một ID nghiệp vụ ổn định hay duy nhất. |
| “Tên lớp lambda dùng làm mã quy tắc được.” | Cách triển khai và tên runtime không phải hợp đồng public ổn định. |
| “Viết lại `this::handler` để hủy listener luôn hiệu quả.” | Cần dùng lại callback hoặc token đăng ký mà API cam kết. |
| “Khóa `synchronized(lambda)` an toàn vì cùng lambda sẽ cùng object.” | Không được dựa vào giả định tái sử dụng instance; dùng khóa riêng. |
| “`const` tương đương Java final và làm mọi object capture bất biến.” | Java có final/effectively final cho binding; object được tham chiếu vẫn có thể mutate. |
| “Lambda dùng `->` thì mặc nhiên pure.” | Lambda vẫn có thể sửa trạng thái, đọc đồng hồ, thực hiện I/O. |
| “Lambda `Serializable` sẽ luôn được ghi thành công.” | Object capture và điều kiện serialization khác vẫn có thể gây lỗi. |
| “Ghi lambda hôm nay thì năm sau đọc lại phiên bản mới vẫn đúng.” | Serialized lambda không được thiết kế làm schema lưu dài hạn ổn định. |
| “`SerializedLambda` là định dạng nghiệp vụ chính thức.” | Đây là cơ chế hỗ trợ serialization, không thay thế schema/ID/version của ứng dụng. |
| “Deserialize byte không tin cậy an toàn nếu object là lambda.” | Java Object Serialization có rủi ro bảo mật; tránh deserialize nguồn không tin cậy. |
| “Dùng lambda làm cache key là cache theo thuật toán.” | Cache theo instance khác cache theo quy tắc; dùng descriptor có bình đẳng giá trị. |
| “Stream lười là vì JVM tái sử dụng object lambda.” | Laziness của stream và identity của lambda là hai khái niệm độc lập. |

## 22. Bài tập thực hành có lời giải

### Bài 1 — Dự đoán identity

Cho:

~~~java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator factory() {
    return x -> x + 1;
}

IntUnaryOperator a = factory();
IntUnaryOperator b = factory();
System.out.println(a == b);
~~~

**Câu hỏi:** khẳng định `true` hay `false` là chính xác cho mọi cách triển khai Java?

**Lời giải:** **Không thể khẳng định một trong hai**. Đặc tả không bảo đảm mỗi lần đánh giá tạo instance mới hoặc tái sử dụng instance cũ. Điều có thể kiểm tra theo hợp đồng là `a.applyAsInt(5)` và `b.applyAsInt(5)` đều cho `6`.

### Bài 2 — Trường hợp có thể khẳng định identity

~~~java
Runnable listener = () -> {};
Runnable alias = listener;

System.out.println(listener == alias);
~~~

**Lời giải:** `true`, vì `alias` nhận **chính tham chiếu `listener`**, không phải kết quả đánh giá một lambda mới.

### Bài 3 — Hủy đăng ký listener

Một API đăng ký bằng `addListener(this::onMessage)` rồi hủy bằng `removeListener(this::onMessage)`. Vì sao không nên dựa vào cách này?

**Lời giải:** Hai biểu thức method reference được đánh giá riêng và không bảo đảm có cùng identity. Nên lưu `Consumer<Message> listener = this::onMessage` vào một field, dùng field ấy cho cả đăng ký và hủy; hoặc dùng token đăng ký do API trả về.

### Bài 4 — Cache theo hành vi

Giả sử cần cache phép tính `x + delta`. Tại sao `Map<IntUnaryOperator, Value>` có thể không phù hợp để tìm lại bằng một lambda mới `x -> x + delta`?

**Lời giải:** `Map` không hiểu **ngữ nghĩa thuật toán** của lambda. Hãy dùng một descriptor như `record AddRule(int delta) {}` làm key; ánh xạ descriptor sang operator để thực thi. Khi ấy quy tắc `AddRule(5)` có bình đẳng theo dữ liệu.

### Bài 5 — Capture trạng thái có thể sửa

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntSupplier;

AtomicInteger value = new AtomicInteger(1);
IntSupplier supplier = () -> value.get();
value.set(4);

System.out.println(supplier.getAsInt());
~~~

**Lời giải:** `4`. Binding cục bộ `value` không bị gán lại nhưng object `AtomicInteger` bị sửa. Closure đọc trạng thái hiện tại khi được gọi; không phải snapshot `1`.

### Bài 6 — Điều kiện Serializable

Cho:

~~~java
import java.io.Serializable;
import java.util.function.IntUnaryOperator;

IntUnaryOperator op =
    (IntUnaryOperator & Serializable) (n -> n * 2);
~~~

**Câu hỏi:** Có thể kết luận mọi lần serialize `op` trong mọi phiên bản ứng dụng đều thành công và có thể đọc lại lâu dài không?

**Lời giải:** Không. Intersection target yêu cầu instance có khả năng `Serializable`, nhưng việc ghi còn phụ thuộc các đối tượng capture và cơ chế serialization; việc đọc lại lâu dài phụ thuộc tính tương thích của phiên bản mã, class và runtime. Không nên dùng bytes làm schema bền vững.

### Bài 7 — Captured object không Serializable

~~~java
final class Settings {
    final int delta;
    Settings(int delta) { this.delta = delta; }
}

Settings settings = new Settings(5);
SerializableOp operation = n -> n + settings.delta;
~~~

Giả sử `SerializableOp` là interface serializable đã khai báo ở phần trên. Điều gì có thể xảy ra khi dùng `ObjectOutputStream.writeObject(operation)`?

**Lời giải:** Vì lambda cần object `settings` để đọc `delta`, việc serialization phải xử lý đối tượng capture đó. `Settings` không implements `Serializable`, nên `writeObject` có thể ném `NotSerializableException`. Đánh dấu target lambda serializable **không biến object capture thành serializable**.

### Bài 8 — Khóa đồng bộ

Hai phương thức riêng biệt đều tạo lambda giống nhau rồi dùng `synchronized (lambda)` với hy vọng chặn nhau. Cách này ổn không?

**Lời giải:** Không có bảo đảm hai lần tạo lambda dẫn tới cùng đối tượng monitor. Cần một đối tượng khóa riêng được chia sẻ rõ, hoặc cấu trúc đồng thời phù hợp với tài nguyên cần bảo vệ.

### Bài 9 — Thay một workflow lambda đã serialize

Một hệ thống lưu `ObjectOutputStream` của `x -> x * 3` trong database để năm sau chạy lại ở worker dùng phiên bản mới. Hãy đề xuất thiết kế khác.

**Gợi ý lời giải:** lưu `OperationSpec(kind = MULTIPLY, argument = 3, schemaVersion = ...)`; worker **decode và validate descriptor**, rồi ánh xạ sang hàm thực thi đã được triển khai trong phiên bản phần mềm tương thích. Không nhận code tùy ý từ dữ liệu và không dựa vào tên lớp lambda.

### Bài 10 — Kiểm thử lambda đúng hợp đồng

Một test yêu cầu `factory().getClass().getName()` bằng một chuỗi cố định, trong khi mục tiêu nghiệp vụ là luôn thêm 7 vào đầu vào. Viết lại hướng kiểm thử.

**Lời giải:** gọi `factory().applyAsInt(0)`, `factory().applyAsInt(5)` và các trường hợp biên thích hợp; kiểm tra đầu ra đúng 7 và 12. Nếu cần kiểm thử luật tổng quát, có thể dùng property-based testing trên miền số không tràn theo hợp đồng. Đừng kiểm tra tên lớp runtime hoặc identity hash code.

## 23. Checklist trước khi dựa vào một đối tượng lambda

Khi truyền lambda qua API, đưa vào cache, listener hoặc hệ thống vận hành, hãy tự hỏi:

1. **Mục tiêu là hành vi hay danh tính?** Có thật sự cần biết **cùng instance** hay chỉ cần **cùng quy tắc**?
2. **Có đang dựa vào `==` giữa hai lần tạo lambda không?** Nếu có, bỏ giả định đó.
3. **Có dùng `equals`, `hashCode` hoặc `identityHashCode` làm ID nghiệp vụ không?** Nên thay bằng key dữ liệu có ý nghĩa.
4. **Có suy diễn từ `getClass()`, `toString()` hoặc reflection của lớp sinh động không?** Chỉ dùng chi tiết được API chính thức cam kết.
5. **Listener có được lưu tham chiếu hoặc token đăng ký không?** Có hủy đúng đăng ký và quản lý vòng đời không?
6. **Có khóa đồng bộ theo đối tượng callback không?** Khóa riêng có rõ chủ sở hữu và phạm vi chia sẻ hơn không?
7. **Lambda capture những gì?** Primitive/value bất biến, object có thể sửa, `this`, service hay tài nguyên lớn?
8. **Lambda có thực sự thuần không?** Có đọc thời gian, random, trạng thái dùng chung hoặc gây I/O không?
9. **Có cần serialization không?** Target type có `Serializable`, captured graph có khả năng ghi và môi trường đọc có đáng tin cậy không?
10. **Dữ liệu serialize sẽ sống qua deploy không?** Nếu có, cần DTO/rule descriptor có schema, version và migration thay vì Java serialized lambda.
11. **Có deserialize object từ nguồn không tin cậy không?** Tránh thực hiện điều đó; dùng giao thức dữ liệu và ranh giới bảo mật phù hợp.
12. **Đang kiểm thử cái gì?** Hành vi, kiểu target và hiệu ứng được cam kết, hay chi tiết triển khai không được hứa hẹn?
13. **Hiệu năng và bộ nhớ đã được đo chưa?** Đừng đoán chiến lược cấp phát/caching của JVM; profile khi cần.

**Lambda trong Java là một cách biểu diễn hành vi theo functional interface, không phải một định danh nghiệp vụ hoặc một định dạng lưu trữ.** Đặc tả cho phép runtime linh hoạt trong việc tạo và tái sử dụng đối tượng lambda, nên những giả định về identity, lớp sinh động và tên phương thức nội bộ đều dễ hỏng. Cơ chế `Serializable` có thể cho phép round-trip trong bối cảnh kiểm soát, nhưng không biến closure thành một artifact tương thích lâu dài hay an toàn khi nhận từ nguồn không tin cậy. Thiết kế Functional Programming vững chắc là **so sánh quy tắc bằng dữ liệu**, **kiểm thử hàm bằng hành vi**, **cung cấp phụ thuộc tường minh**, và **đặt persistence, I/O, đăng ký listener cùng định danh tác vụ ở những ranh giới có hợp đồng rõ ràng**.
