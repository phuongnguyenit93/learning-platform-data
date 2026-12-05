# Nạp chồng phương thức generic và lỗi không xác định được lời gọi

> **Chương:** Phương thức generic  
> **Phạm vi:** Cách Java lựa chọn một lời gọi khi nhiều phương thức cùng tên có thể được gọi; ảnh hưởng của tham số kiểu, type inference, kiểu tham chiếu, `null`, boxing và varargs; phân biệt **lời gọi mơ hồ** với **xung đột chữ ký do type erasure**.

Generic methods và method overloading đều đã là một phần thiết thực của Java hiện đại. Java 5 bổ sung generics, autoboxing/unboxing và varargs; vì thế, việc sử dụng chúng cùng nhau có thể làm những lời gọi tưởng như đơn giản trở nên khó hiểu. Biết cách trình biên dịch chọn phương thức giúp bạn đọc API chuẩn, thiết kế thư viện dễ sử dụng và sửa những lỗi như `reference to ... is ambiguous` hoặc `name clash ... have the same erasure`.

**Mục tiêu:** Sau bài này, bạn có thể dự đoán overload nào được chọn dựa trên kiểu của đối số, chỉ ra lý do một lời gọi bị mơ hồ, phân biệt các lỗi xảy ra tại nơi **khai báo** và nơi **gọi** phương thức, đồng thời áp dụng cách thiết kế API để tránh mơ hồ.

Các ví dụ sử dụng cú pháp Java còn phù hợp ngày nay; một số ví dụ có chủ đích đặt lời gọi **không biên dịch được** trong chú thích. Các lớp hoàn chỉnh có thể lưu vào tệp `.java` trùng tên lớp `public` rồi chạy trên JDK hiện đại. Không cần sử dụng JDK 5.

## 1. Nhắc lại: generic method và method overloading

**Phương thức generic** tự khai báo một hoặc nhiều tham số kiểu ở phía trước kiểu trả về:

```java
public static <T> T identity(T value) {
    return value;
}

public static <K, V> V read(Map<K, V> source, K key) {
    return source.get(key);
}
```

Đối số kiểu `T`, `K`, `V` thường được suy luận từ đối số và ngữ cảnh gọi. Chúng thuộc phạm vi khai báo phương thức; phương thức vẫn có thể generic ngay cả khi lớp chứa nó không generic. Trong ví dụ trên, để chạy được mã cần có `import java.util.Map;` và đặt các phương thức bên trong một lớp.

**Nạp chồng phương thức (*overloading*)** cho phép nhiều phương thức cùng tên nhưng có danh sách tham số khác nhau:

```java
static void notifyUser(String email) { /* ... */ }
static void notifyUser(String email, String subject) { /* ... */ }
```

Phương thức generic cũng có thể được nạp chồng. Sự khác biệt giữa các overload phải được Java xem là khác biệt về **chữ ký phương thức**; chỉ thay kiểu trả về hoặc tên biến tham số không tạo ra overload hợp lệ.

| Khái niệm | Ý nghĩa | Kiểm tra tại |
| --- | --- | --- |
| **Overloading** | Nhiều phương thức cùng tên, danh sách tham số khác nhau | Chủ yếu ở thời điểm biên dịch |
| **Overriding** | Phương thức lớp con triển khai lại phương thức của lớp cha/interface phù hợp chữ ký | Biên dịch kiểm tra hợp đồng; runtime dispatch chọn triển khai instance |
| **Generic type inference** | Trình biên dịch giải các ràng buộc để xác định tham số kiểu như `T` | Thời điểm biên dịch |
| **Type erasure** | Trình biên dịch chuyển cách biểu diễn phần lớn thông tin tham số kiểu sang dạng đã xóa kiểu | Khi biên dịch sang bytecode |
| **Ambiguous method call** | Có nhiều overload phù hợp nhưng không chọn được một phương thức đặc trưng nhất | Tại biểu thức gọi |
| **Name clash / same erasure** | Hai khai báo tạo ra chữ ký xung đột sau khi xóa kiểu | Ngay tại khai báo |

Hai lỗi cuối **không giống nhau**: một trường hợp khai báo được cả hai phương thức nhưng một lời gọi cụ thể bị mơ hồ; trường hợp kia hai phương thức không thể cùng tồn tại dưới chữ ký đã viết.

## 2. Java chọn overload theo những bước nào?

Với biểu thức như `process(expression)`, Java không thử chạy từng overload để tìm phương thức “hợp lý”. Trình biên dịch xác định ứng viên bằng tên, phạm vi, quyền truy cập và danh sách tham số, rồi xét khả năng áp dụng theo các giai đoạn:

1. **Strict invocation:** xem các phương thức phù hợp khi chưa cần boxing/unboxing; có thể sử dụng các chuyển đổi như widening primitive, widening reference và các quy tắc suy luận kiểu thích hợp.
2. **Loose invocation:** nếu giai đoạn trước không tìm được ứng viên phù hợp, cho phép thêm boxing/unboxing và những chuyển đổi được quy định cho lời gọi phương thức.
3. **Variable arity (varargs):** nếu hai giai đoạn trước chưa tìm được ứng viên phù hợp, xét việc gom đối số thành mảng cho phương thức varargs.
4. **Chọn phương thức cụ thể nhất (*most specific*):** trong giai đoạn đầu tiên có ứng viên phù hợp, trình biên dịch so sánh các ứng viên theo quy tắc về kiểu tham số, generic và các ràng buộc liên quan. Nếu không tìm được một lựa chọn hợp lệ duy nhất, lời gọi là **ambiguous**.

Đây là mô hình đọc mã thực dụng của quy trình được quy định ở *Java Language Specification*, mục 15.12.2. Việc suy luận tham số kiểu và xác định *most specific* trong Java hiện đại có nhiều quy tắc chi tiết hơn một phép so sánh lớp cha/lớp con; đừng tự thay thế chúng bằng quy tắc đơn giản “có nhiều tham số khớp hơn sẽ thắng”.

**Hai điều cần giữ trong đầu:**

- Overload thường được chọn dựa trên **kiểu tại thời điểm biên dịch** của biểu thức đối số. Đối tượng thực tế là lớp con không tự làm Java chọn overload nhận lớp con.
- **Kiểu trả về không thể dùng một mình để khai báo hai overload khác nhau**. Với lời gọi generic hiện đại, *target type* của ngữ cảnh có thể tham gia suy luận kiểu, nhưng không nên kỳ vọng phép gán kết quả sẽ luôn giải quyết được một overload mơ hồ.

### 2.1. Ví dụ: kiểu khai báo quyết định overload

```java
public class StaticTypeDemo {
    static String describe(Number value) {
        return "Number";
    }

    static String describe(Integer value) {
        return "Integer";
    }

    public static void main(String[] args) {
        Number asNumber = Integer.valueOf(7);
        Integer asInteger = Integer.valueOf(7);

        System.out.println(describe(asNumber));  // Number
        System.out.println(describe(asInteger)); // Integer
        System.out.println(describe(7));         // Integer: boxing int -> Integer
    }
}
```

Mặc dù `asNumber` tham chiếu tới đối tượng `Integer`, lời gọi `describe(asNumber)` vẫn chọn `describe(Number)` vì kiểu khai báo của biến là `Number`.

## 3. Nạp chồng phương thức generic với overload cụ thể

Ta có thể nạp chồng một phương thức generic nhận đối số bất kỳ với một phương thức nhận riêng `String`:

```java
public class GenericAndSpecificDemo {
    static <T> String label(T value) {
        return "generic: " + value;
    }

    static String label(String value) {
        return "string: " + value;
    }

    public static void main(String[] args) {
        System.out.println(label("Java")); // string: Java
        System.out.println(label(42));     // generic: 42
        System.out.println(label(null));   // string: null
    }
}
```

Đây là hai chữ ký hợp lệ: phương thức `<T> label(T)` có kiểu tham số sau erasure là `Object`, còn `label(String)` có kiểu tham số là `String`. Với `String` hoặc `null`, overload `String` cụ thể hơn và được chọn. Với `42`, chỉ phương thức generic nhận kiểu phù hợp.

**Không có quy tắc “phương thức không generic luôn được ưu tiên”.** Ví dụ, khi một overload generic có kiểu tham số áp dụng được và cụ thể hơn, nó vẫn có thể thắng overload không generic.

### 3.1. Generic overload nào cụ thể hơn?

Một trường hợp hợp lệ khác là một overload nhận mọi `Collection`, một overload nhận riêng `List`:

```java
import java.util.Collection;
import java.util.List;

public class SpecificCollectionDemo {
    static <T> String kind(Collection<T> items) {
        return "Collection";
    }

    static <T> String kind(List<T> items) {
        return "List";
    }

    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh"); // Java 9+
        System.out.println(kind(names)); // List
        System.out.println(kind(null));  // List
    }
}
```

Ở đây `List` là subtype của `Collection`. Lời gọi `kind(null)` không mơ hồ vì hai overload có quan hệ cụ thể hơn rõ ràng. Vì vậy, **không phải cứ truyền `null` là chắc chắn bị lỗi**.

## 4. Lỗi mơ hồ khi hai generic overload có bound không liên quan

Xét hai phương thức cùng tên, mỗi phương thức giới hạn `T` bởi một kiểu khác nhau:

```java
public class BoundedOverloadDemo {
    static <T extends Number> String inspect(T value) {
        return "number";
    }

    static <T extends CharSequence> String inspect(T value) {
        return "text";
    }

    public static void main(String[] args) {
        System.out.println(inspect(10));      // number
        System.out.println(inspect("Java"));  // text

        // System.out.println(inspect(null)); // LỖI: ambiguous

        System.out.println(inspect((Number) null));       // number
        System.out.println(inspect((CharSequence) null)); // text
    }
}
```

Hai overload **khai báo hợp lệ** vì erasure của tham số lần lượt là `Number` và `CharSequence`. Tuy nhiên, khi gọi `inspect(null)`:

1. `null` tương thích với tham số kiểu tham chiếu trong cả hai overload.
2. `Number` và `CharSequence` không có quan hệ subtype theo hướng quyết định một overload cụ thể nhất.
3. Trình biên dịch không thể chọn duy nhất một phương thức nên báo lỗi **ambiguous method call**.

Ép kiểu tại nơi gọi, như `inspect((Number) null)`, cung cấp **kiểu tĩnh rõ ràng** và giải quyết lỗi cho mục đích minh họa. Trong mã ứng dụng, nếu `null` là dữ liệu hợp lệ, tốt hơn nên quy định API xử lý trường hợp không có giá trị một cách tường minh thay vì rải cast `null` khắp nơi.

### 4.1. Cùng một đối tượng có thể thỏa hai overload

Không chỉ `null` mới gây mơ hồ. Một lớp có thể triển khai hai interface không có quan hệ subtype, khiến một đối số cụ thể thỏa cả hai overload:

```java
public class InterfaceAmbiguityDemo {
    static <T extends Runnable> void execute(T action) {
        System.out.println("Runnable");
    }

    static <T extends AutoCloseable> void execute(T resource) {
        System.out.println("AutoCloseable");
    }

    static final class Job implements Runnable, AutoCloseable {
        @Override
        public void run() {
            System.out.println("running");
        }

        @Override
        public void close() {
            System.out.println("closed");
        }
    }

    public static void main(String[] args) {
        Job job = new Job();

        // execute(job); // LỖI: ambiguous
        execute((Runnable) job);       // Runnable
        execute((AutoCloseable) job);  // AutoCloseable
    }
}
```

Hai overload nhìn thấy một `Job` hợp lệ, nhưng không overload nào cụ thể hơn overload kia. Với một API do bạn kiểm soát, cách rõ ràng hơn thường là đặt tên riêng theo ý nghĩa nghiệp vụ, chẳng hạn `runAction(Runnable)` và `closeResource(AutoCloseable)`.

## 5. Lỗi mơ hồ với generic collections và `null`

Đây là trường hợp phổ biến khi thiết kế API nhận `List<T>`, `Set<T>` hoặc các loại collection khác:

```java
import java.util.List;
import java.util.Set;

public class CollectionOverloadDemo {
    static <T> void printAll(List<T> elements) {
        System.out.println("List: " + elements);
    }

    static <T> void printAll(Set<T> elements) {
        System.out.println("Set: " + elements);
    }

    public static void main(String[] args) {
        printAll(List.of("A", "B"));   // List: [A, B]
        printAll(Set.of("A", "B"));    // Set: ... (thứ tự không bảo đảm)

        // printAll(null);             // LỖI: ambiguous

        List<String> missingList = null;
        printAll(missingList);         // Chọn overload List
    }
}
```

Hai khai báo hợp lệ vì tham số sau erasure là `List` và `Set`. Lời gọi `printAll(null)` mơ hồ do hai interface này không có quan hệ subtype để chọn một overload duy nhất. Khi gán `null` vào biến `List<String>`, kiểu tĩnh của biến giúp chọn overload `List`, nhưng phương thức vẫn phải tự xử lý giá trị `null` nếu nó được phép xuất hiện. Ví dụ trên chỉ in tham chiếu nên không dereference `null`.

**Bài học thiết kế:** Nếu người gọi thường truyền giá trị có thể vắng mặt, hãy cân nhắc một phương thức nhận kiểu đầu vào chung có quy ước rõ ràng hoặc đặt hai tên phương thức mô tả hành vi riêng. API overload nhiều kiểu không liên quan thường khó sử dụng với `null`.

## 6. Khi nào Java báo `name clash` do type erasure?

Java generics áp dụng **type erasure**: thông tin phần lớn đối số kiểu như `<String>`, `<Integer>` không còn là phần phân biệt danh sách tham số ở runtime. Vì vậy hai phương thức dưới đây **không thể cùng khai báo trong một lớp**:

```java
// KHÔNG BIÊN DỊCH: hai khai báo có cùng erasure là inspect(List).
static void inspect(List<String> names) { }
static void inspect(List<Integer> numbers) { }
```

Tương tự:

```java
// KHÔNG BIÊN DỊCH: cùng erasure receive(List).
static void receive(List<Integer> values) { }
static void receive(List<? extends Number> values) { }
```

Và một phương thức generic không bị phân biệt với phương thức `Object` chỉ vì khai báo thêm `<T>`:

```java
// KHÔNG BIÊN DỊCH: sau erasure đều là show(Object).
static <T> void show(T value) { }
static void show(Object value) { }
```

Với `<T>` không có bound, erasure của `T` là `Object`. Với `<T extends Number>`, erasure của `T` là bound bên trái `Number`. Đó là lý do hai overload theo bound `Number` và `CharSequence` ở mục 4 **có thể được khai báo**, dù lời gọi với `null` có thể mơ hồ.

### 6.1. Sự khác nhau giữa hai loại lỗi

| Tình huống | Các khai báo có tồn tại hợp lệ? | Thời điểm báo lỗi | Ví dụ |
| --- | --- | --- | --- |
| **Name clash / same erasure** | Không, nếu các chữ ký xung đột như đã viết | Khi biên dịch các khai báo | `f(List<String>)` và `f(List<Integer>)` |
| **Ambiguous method call** | Có | Khi biên dịch một lời gọi cụ thể | `f(List<T>)`, `f(Set<T>)` rồi gọi `f(null)` |
| **Không tìm thấy overload phù hợp** | Có thể có nhiều khai báo hợp lệ | Khi không ứng viên nào nhận được đối số | Chỉ có `f(String)` mà gọi `f(123)` |

Không thể “sửa” name clash bằng cách thêm cast ở vị trí gọi, vì lỗi xảy ra trước khi có lời gọi. Cần **đổi API**:

```java
static void inspectNames(List<String> names) { /* ... */ }
static void inspectScores(List<Integer> scores) { /* ... */ }
```

Hoặc dùng một phương thức generic chung nếu hai trường hợp thật sự có cùng hợp đồng:

```java
static <T> int count(List<T> elements) {
    return elements.size();
}
```

Không nên dùng raw type `List` hay ép kiểu `Object` để che lỗi. Chúng đánh mất thông tin an toàn kiểu và không giải quyết được cách API nên phân biệt hành vi.

### 6.2. Kiểu trả về không phân biệt hai overload

```java
// KHÔNG BIÊN DỊCH: chỉ khác kiểu trả về.
static String load(String id) { return id; }
static Integer load(String id) { return id.length(); }
```

Chữ ký hai phương thức giống nhau. Bạn cần chọn một kiểu kết quả, đổi tên phương thức hoặc phân biệt tham số theo ý nghĩa thực sự; không thể viết `String x = load("A")` để yêu cầu trình biên dịch chọn overload chỉ dựa vào kiểu biến nhận.

## 7. Type inference tương tác với overload như thế nào?

Với phương thức generic, trình biên dịch phải giải ràng buộc cho tham số kiểu để biết một overload có áp dụng được hay không:

```java
static <T extends Number> void audit(T value) {
    System.out.println("number");
}

static <T extends CharSequence> void audit(T value) {
    System.out.println("text");
}
```

- `audit(Integer.valueOf(5))`: suy luận được `T` phù hợp với `Number`; overload `CharSequence` không áp dụng được.
- `audit("ok")`: suy luận được kiểu thỏa `CharSequence`; overload `Number` không áp dụng được.
- `audit(null)`: cả hai bound nhận `null`, nhưng không có overload cụ thể nhất; kết quả là mơ hồ.

**Đừng coi suy luận kiểu là cơ chế luôn chọn “kiểu thực tế mong muốn”.** Nếu có nhiều cách suy luận phù hợp cho các overload không có thứ tự ưu tiên, trình biên dịch vẫn cần báo ambiguous.

### 7.1. Kiểu đích trong Java hiện đại

Từ Java 8, suy luận kiểu generic và các *poly expressions* có thể sử dụng ngữ cảnh kiểu đích ở những vị trí do ngôn ngữ quy định. Điều này hữu ích nhưng không bảo đảm gỡ được overload mơ hồ. Ví dụ:

```java
public class InferenceContextDemo {
    static <T> T emptyValue() {
        return null;
    }

    static void consume(String value) {
        System.out.println("String");
    }

    static void consume(Integer value) {
        System.out.println("Integer");
    }

    public static void main(String[] args) {
        // consume(emptyValue()); // LỖI: ambiguous

        String text = emptyValue();
        consume(text);             // String

        Integer count = emptyValue();
        consume(count);            // Integer
    }
}
```

Trong lời gọi `consume(emptyValue())`, biểu thức generic `emptyValue()` có thể phù hợp với cả hai kiểu tham số đích. Nếu hai overload `consume` không có quan hệ cụ thể hơn, trình biên dịch không tự biết người viết muốn `String` hay `Integer`. Một biến cục bộ có kiểu khai báo tường minh giúp ý định của người gọi rõ ràng hơn.

Phương thức `emptyValue()` trả về `null` chỉ để minh họa cơ chế lựa chọn overload; trong thiết kế ứng dụng, hãy ưu tiên hợp đồng kết quả rõ ràng thay cho một phương thức tùy ý trả `null`.

### 7.2. Khi kiểu đối số là generic collection

Giả sử có:

```java
static <T> void collect(Collection<T> values) { /* ... */ }
static <T> void collect(List<T> values) { /* ... */ }
```

Với biến `List<String>`, cả hai overload đều áp dụng nhưng overload `List<T>` cụ thể hơn. Nếu chỉ có hai overload không liên quan như `List<T>` và `Set<T>`, một lời gọi với `null` lại mơ hồ. Việc cả hai đều là phương thức generic **không** tự quyết định kết quả.

Khi nhận `List<Integer>` và `List<Number>`, cũng cần nhớ **invariance**: `List<Integer>` không là subtype của `List<Number>`. Không thể dựa vào các kiểu đối số generic đó để tạo hai overload riêng vì chúng sẽ có cùng erasure `List`.

## 8. Boxing, widening và varargs làm kết quả dễ bất ngờ

Java 5 đưa autoboxing/unboxing và varargs vào ngôn ngữ. Chúng vẫn là nền tảng khi gọi API hiện đại, kể cả phương thức generic. Việc chọn giai đoạn thích hợp giúp dự đoán overload chính xác.

### 8.1. Widening primitive có thể được ưu tiên trước boxing

```java
public class BoxingOverloadDemo {
    static String classify(long value) {
        return "long";
    }

    static String classify(Integer value) {
        return "Integer";
    }

    public static void main(String[] args) {
        System.out.println(classify(5));                 // long
        System.out.println(classify(Integer.valueOf(5))); // Integer
    }
}
```

Đối số nguyên thủy `5` có kiểu `int`. Chuyển `int -> long` là **widening primitive**, có thể áp dụng ở giai đoạn strict. Chuyển `int -> Integer` cần **boxing**, chỉ được xét ở giai đoạn loose nếu trước đó chưa có overload phù hợp. Vì vậy `classify(5)` chọn `long`, không chọn `Integer`.

Trường hợp đưa `Integer` vào `classify` thì overload `Integer` khớp trực tiếp, nên được chọn.

**Lưu ý:** Không phải mọi chuỗi chuyển đổi đều hợp lệ. Chẳng hạn Java không mặc định thực hiện một chuỗi `int -> long -> Long` chỉ để phù hợp overload `Long`. Nên dùng kiểu đối số đúng ý nghĩa nghiệp vụ và tránh thiết kế overload quá phụ thuộc vào các chuyển đổi tự động.

### 8.2. Hai overload varargs có thể mơ hồ cả khi không truyền đối số

```java
public class VarargsAmbiguityDemo {
    static void emit(String... values) {
        System.out.println("String array: " + values.length);
    }

    static void emit(Integer... values) {
        System.out.println("Integer array: " + values.length);
    }

    public static void main(String[] args) {
        emit("A", "B");          // String array: 2
        emit(1, 2);              // Integer array: 2

        // emit();               // LỖI: ambiguous
        // emit(null);           // LỖI: ambiguous

        emit(new String[0]);     // String array: 0
        emit(new Integer[0]);    // Integer array: 0
    }
}
```

Hai overload hợp lệ vì erasure của các tham số varargs là `String[]` và `Integer[]`. Khi không truyền đối số, cả hai đều có thể được gọi bằng một mảng rỗng ở giai đoạn varargs, không có overload cụ thể hơn. Với `null`, cả hai tham số mảng đều tương thích với null nhưng không có quan hệ subtype để ưu tiên.

**Đừng xem varargs là “bao giờ cũng nhận nhiều phần tử”.** Trong thân phương thức `Type... values`, `values` là một mảng `Type[]`. Một lời gọi với một đối số dạng mảng có thể được xem là lời gọi arity cố định.

### 8.3. Khi chỉ có một overload varargs, `null` vẫn cần lưu ý

```java
static void tags(String... values) {
    System.out.println(values == null ? "null array" : values.length);
}

// Với duy nhất overload trên:
tags((String[]) null); // null array
tags((String) null);   // 1: mảng một phần tử có giá trị null
```

Lời gọi `tags(null)` không có cast có thể được diễn giải là truyền **một mảng `String[]` mang giá trị null**, đồng thời javac có thể cảnh báo về lời gọi varargs không rõ mục đích. Khi cần phân biệt “không có mảng” với “mảng chứa một phần tử null”, hãy sử dụng kiểu rõ ràng, hoặc tốt hơn là chọn hợp đồng API không cần sự mơ hồ này.

### 8.4. Generic varargs và an toàn kiểu

Với chữ ký `static <T> void inspectAll(T... values)`, tham số varargs là một mảng có kiểu thành phần phụ thuộc `T`. Các kiểu generic không *reifiable* có thể phát sinh cảnh báo liên quan đến khả năng **heap pollution** khi tạo hoặc sử dụng mảng varargs.

Không nên tắt cảnh báo một cách máy móc. `@SafeVarargs` chỉ phù hợp khi triển khai thực sự an toàn, ví dụ không ghi phần tử sai kiểu qua một alias của mảng và không làm lộ mảng có thể bị sửa theo cách không an toàn. Với API mới, một tham số `List<? extends T>` hoặc `Collection<? extends T>` đôi khi diễn đạt hợp đồng rõ ràng hơn varargs generic. `@SafeVarargs` đã xuất hiện từ Java 7 và tiếp tục được hỗ trợ trong Java hiện đại.

## 9. Overloading khác overriding: đừng nhầm cơ chế dispatch

Overloading được giải quyết tại **compile time** bằng kiểu tĩnh của đối số. Sau khi chọn chữ ký của một phương thức instance, việc **override** mới cho phép JVM chọn triển khai theo kiểu thực tế của đối tượng nhận lời gọi.

```java
public class DispatchDemo {
    static class Base {
        String act(Number value) {
            return "Base/Number";
        }
    }

    static class Child extends Base {
        @Override
        String act(Number value) {
            return "Child/Number";
        }

        String act(Integer value) {
            return "Child/Integer";
        }
    }

    public static void main(String[] args) {
        Base base = new Child();
        Number number = Integer.valueOf(3);
        System.out.println(base.act(number)); // Child/Number

        Child child = new Child();
        System.out.println(child.act(number));              // Child/Number
        System.out.println(child.act(Integer.valueOf(3))); // Child/Integer
    }
}
```

Trong `base.act(number)`, biến `base` có kiểu tĩnh `Base`; overload `act(Integer)` của `Child` không nằm trong tập phương thức có thể chọn thông qua kiểu `Base`. Sau khi Java chọn chữ ký `act(Number)`, lời gọi được dispatch đến triển khai override của `Child` ở runtime.

Sự khác biệt này cũng áp dụng cho phương thức generic: **type inference và chọn overload ở compile time; override của phương thức instance ở runtime**. Java có thể sinh bridge method để giữ đúng hành vi override qua type erasure; đó là chi tiết biên dịch, không phải lý do để xem overload là dispatch động.

## 10. Chiến lược sửa lỗi theo từng nguyên nhân

Khi gặp thông báo `reference to methodName is ambiguous` hoặc `both method ... match`, hãy kiểm tra theo trình tự:

1. **Xác định kiểu tĩnh của từng đối số.** Kiểu của biến đã khai báo quan trọng hơn lớp thực tế đang giữ; `null` không có một kiểu đối tượng cụ thể để phân biệt các overload không liên quan.
2. **Liệt kê các overload có thể truy cập.** Ghi danh sách tham số và các bound generic, kể cả phương thức thừa kế từ lớp cha hoặc interface.
3. **Xét khả năng áp dụng theo giai đoạn.** Xem có overload dùng chuyển đổi widening ở strict hay cần boxing/unboxing hoặc varargs ở giai đoạn sau.
4. **So sánh độ cụ thể.** Nếu các tham số kiểu tham chiếu không có quan hệ subtype thích hợp hoặc nhiều phương thức generic đều suy luận được kiểu hợp lệ, nguy cơ mơ hồ tăng.
5. **Sửa ngay tại ý định dùng API.** Dùng biến trung gian có kiểu tường minh, overload có tên riêng, hoặc chữ ký tham số thể hiện đúng khái niệm nghiệp vụ. Cast chỉ hợp lý khi nó thể hiện một lựa chọn có chủ đích và an toàn.

Khi gặp `name clash`, `same erasure` hoặc lỗi khai báo trùng chữ ký:

1. Viết ra chữ ký của mỗi phương thức **sau erasure**, gồm kiểu bound đầu tiên nếu có.
2. Kiểm tra liệu chúng chỉ khác các đối số kiểu như `<String>` và `<Integer>`, hoặc chỉ khác tên tham số/kiểu trả về hay không.
3. Chỉnh **khai báo** bằng tên phương thức khác hoặc một thiết kế generic chung. Sửa lời gọi không thể giải quyết hai khai báo xung đột.

### 10.1. Bảng chọn cách sửa nhanh

| Vấn đề | Ví dụ | Cách sửa phù hợp |
| --- | --- | --- |
| `null` khớp với hai tham số không liên quan | `f(List<T>)`, `f(Set<T>)` | Cung cấp kiểu rõ ràng cho bên gọi; nếu tự thiết kế API, cân nhắc hai tên có ý nghĩa riêng |
| Một đối tượng triển khai nhiều interface | `f(Runnable)` và `f(AutoCloseable)` | Gọi phương thức theo vai trò cần dùng; tốt hơn là đặt tên theo hành vi |
| Hai overload chỉ khác generic type argument | `f(List<String>)` và `f(List<Integer>)` | Đổi tên, đổi cấu trúc hợp đồng hoặc hợp nhất thành phương thức generic |
| Primitive bị widening trước boxing | `f(long)` và `f(Integer)` | Truyền kiểu rõ ràng; không dựa vào boxing để phân biệt nghiệp vụ |
| Varargs quá nhiều dạng | `f(String...)` và `f(Integer...)` | Dùng tên khác hoặc tham số mảng/list có kiểu rõ ràng |
| Suy luận generic không phân biệt được overload | `f(make())` khi `make()` suy luận được nhiều kiểu | Biến trung gian có kiểu tường minh hoặc hợp đồng API cụ thể hơn |

### 10.2. Một thiết kế API dễ đọc hơn

Giả sử hệ thống xử lý cả danh sách người nhận email và danh sách ID tác vụ. Hai loại dữ liệu đều là `List<String>`, nên dù ý nghĩa khác nhau, không thể viết hai overload chỉ khác “ngữ nghĩa” của các biến:

```java
// KHÔNG THỂ PHÂN BIỆT BẰNG OVERLOAD:
// static void submit(List<String> emailAddresses) { ... }
// static void submit(List<String> taskIds) { ... }
```

Đặt tên theo công việc:

```java
static void submitEmailBatch(List<String> emailAddresses) { /* ... */ }
static void submitTaskBatch(List<String> taskIds) { /* ... */ }
```

Tên phương thức thể hiện ý định rõ hơn; API cũng không cần thủ thuật cast, null hoặc kiểm tra runtime để phân biệt hai trường hợp.

## 11. Những quan niệm sai thường gặp

| Nhận định | Đánh giá và giải thích |
| --- | --- |
| “Phương thức không generic luôn thắng phương thức generic.” | **Sai.** Java xét khả năng áp dụng và độ cụ thể theo quy tắc overload; tính generic tự nó không quyết định thứ tự. |
| “Kiểu thực tế của đối tượng quyết định overload.” | **Sai.** Lời gọi được phân tích theo kiểu tĩnh của biểu thức; runtime dispatch chỉ liên quan đến override sau khi chọn chữ ký. |
| “Hai overload khác `List<String>` và `List<Integer>` là hợp lệ.” | **Sai.** Cả hai cùng erasure `List` nên khai báo xung đột. |
| “Gọi với `null` luôn ambiguous.” | **Sai.** Nếu có overload cụ thể nhất, chẳng hạn `List` so với `Collection`, Java vẫn chọn được. |
| “Lỗi ambiguous và lỗi same erasure là một.” | **Sai.** Ambiguous xảy ra ở lời gọi của những overload hợp lệ; same erasure xảy ra ngay ở khai báo. |
| “Boxing luôn được ưu tiên khi có wrapper cùng kiểu số.” | **Sai.** Giai đoạn strict có thể chọn widening primitive trước giai đoạn loose với boxing. |
| “Thêm varargs giúp tránh các lời gọi không khớp.” | **Không đủ.** Nhiều overload varargs có thể mơ hồ khi truyền rỗng hoặc `null`. |
| “Cast `null` là cách sửa API tốt nhất.” | **Không nên mặc định.** Cast có thể giải quyết một lời gọi cụ thể nhưng thường cho thấy hợp đồng API chưa rõ. |

## 12. Bài tập áp dụng

**Bài 1 — Dự đoán overload:**

```java
static <T> String choose(T value) { return "generic"; }
static String choose(String value) { return "String"; }

choose("A");
choose(100);
choose(null);
```

Hãy ghi kết quả ba lời gọi và giải thích dựa trên kiểu tĩnh, không dựa vào việc phương thức nào được khai báo trước.

**Bài 2 — Một lời gọi mơ hồ:**

```java
static <T extends Number> void print(T value) { }
static <T extends CharSequence> void print(T value) { }

// print(null);
```

Vì sao hai khai báo hợp lệ nhưng lời gọi bị lỗi? Hãy viết hai cách gọi có kiểu rõ ràng để chọn từng overload.

**Bài 3 — Xung đột do erasure:**

```java
// static void store(List<String> items) { }
// static void store(List<Long> items) { }
```

Viết kiểu tham số sau erasure của hai phương thức, giải thích tại sao không thể nạp chồng và đề xuất thiết kế tên khác hoặc một phương thức generic chung.

**Bài 4 — Boxing hay widening?**

```java
static String size(long value) { return "long"; }
static String size(Integer value) { return "Integer"; }

size(1);
size(Integer.valueOf(1));
```

Chọn kết quả từng lời gọi, nêu giai đoạn overload resolution khiến Java chọn như vậy.

**Bài 5 — Varargs mơ hồ:**

```java
static void batch(String... names) { }
static void batch(Integer... ids) { }

// batch();
// batch(null);
```

Giải thích lý do mơ hồ. Viết một lời gọi tạo mảng rỗng có kiểu để chọn overload `String...`.

### Gợi ý đáp án

| Bài | Điểm cần có |
| --- | --- |
| 1 | `choose("A")` → `String`; `choose(100)` → `generic`; `choose(null)` → `String` vì overload đó cụ thể hơn. |
| 2 | Erasure khác nhau (`Number` và `CharSequence`), nên khai báo hợp lệ. `print((Number) null)` và `print((CharSequence) null)` chọn từng overload. |
| 3 | Cả hai sau erasure là `store(List)`. Có thể đổi thành `storeNames` / `storeIds` hoặc dùng `static <T> void store(List<T> items)` nếu hành vi giống nhau. |
| 4 | `size(1)` → `long` (widening ở giai đoạn strict); `size(Integer.valueOf(1))` → `Integer` (khớp trực tiếp). |
| 5 | Hai overload varargs có thể nhận 0 đối số hoặc `null`; không có overload cụ thể nhất. `batch(new String[0])` chọn `String...`. |

## 13. Checklist khi tự đọc một lời gọi overload phức tạp

- [ ] Tôi biết **kiểu tĩnh** của từng đối số, kể cả biểu thức generic và `null`.
- [ ] Tôi tìm được tất cả phương thức cùng tên có thể truy cập, gồm các overload kế thừa.
- [ ] Tôi phân biệt được ứng viên áp dụng ở giai đoạn strict, loose và varargs.
- [ ] Tôi hiểu overload nào cụ thể nhất và vì sao, hoặc giải thích được chính xác tại sao mơ hồ.
- [ ] Tôi không dùng kiểu trả về để phân biệt hai khai báo có chữ ký trùng nhau.
- [ ] Tôi kiểm tra được chữ ký sau erasure khi overload dùng `List<T>`, `Map<K, V>` hoặc tham số kiểu có bound.
- [ ] Tôi ưu tiên tên phương thức và kiểu tham số diễn đạt hợp đồng rõ ràng hơn việc dựa vào cast hoặc chuyển đổi tự động.
- [ ] Tôi phân biệt được quyết định overload ở compile time với lựa chọn triển khai override ở runtime.

## Tài liệu tham khảo

- [Java Language Specification — Method Invocation Expressions, §15.12](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): quy trình chọn overload, kiểm tra khả năng áp dụng và chọn *most specific*.
- [Java Language Specification — Method Signatures, §8.4.2](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.2): chữ ký phương thức, subsignature và các quy tắc liên quan.
- [Java Language Specification — Type Erasure, §4.6](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): lý do nhiều đối số kiểu không phân biệt được các overload.
- [Java Language Specification — Type Inference, §18](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html): ràng buộc và suy luận kiểu trong Java hiện đại.
- [Dev.java — Generics](https://dev.java/learn/generics/): tài liệu chính thức về phương thức và kiểu generic.

> **Ghi nhớ:** Nạp chồng là bài toán **tìm phương thức phù hợp và cụ thể nhất tại thời điểm biên dịch**. Khi kết hợp generic methods với `null`, wildcard, boxing hoặc varargs, phải xét quy tắc suy luận kiểu và lựa chọn overload. Nếu hai khai báo có cùng erasure, sửa **chữ ký API**; nếu các khai báo hợp lệ nhưng lời gọi mơ hồ, làm rõ **kiểu đối số hoặc ý nghĩa của API**.
