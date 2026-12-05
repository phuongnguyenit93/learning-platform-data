# Cú pháp khai báo tham số kiểu của phương thức

## 1. Phương thức generic là gì?

**Phương thức generic (generic method)** khai báo một hoặc nhiều **tham số kiểu** (*type parameters*) của riêng nó để biểu diễn mối quan hệ kiểu dữ liệu giữa tham số truyền vào, giá trị trả về và những thành phần khác trong phương thức. Cú pháp này được giới thiệu từ **Java 5** và vẫn là nền tảng khi thiết kế API Java hiện đại, đặc biệt với Collections, thuật toán dùng chung và các tiện ích kiểm tra kiểu tại thời điểm biên dịch.

Ví dụ, phương thức sau nhận một giá trị thuộc kiểu bất kỳ và trả về **chính kiểu đó**:

```java
public static <T> T identity(T value) {
    return value;
}
```

Khi gọi `identity("Java")`, trình biên dịch suy luận `T` là `String`. Khi gọi `identity(42)`, đối số `int` được boxing thành `Integer`, nên `T` được suy luận là `Integer`. Một phương thức phục vụ được nhiều kiểu, đồng thời duy trì thông tin kiểu qua giá trị trả về.

Khác với khai báo `Object identity(Object value)`, phương thức generic cho phép viết `String text = identity("Java");` mà **không cần ép kiểu** (*cast*) thủ công. Generic method không có nghĩa là mọi đối số phải cùng một kiểu; quan hệ giữa các kiểu phụ thuộc trực tiếp vào chữ ký mà người viết khai báo.

## 2. Cấu trúc khai báo: `<T>` nằm ở đâu?

Mẫu tổng quát của một generic method:

```java
[modifiers] <TypeParameter1, TypeParameter2, ...> ReturnType methodName(
        ParameterType parameter1, ParameterType parameter2
) [throws ExceptionType] {
    // thân phương thức
}
```

Những dấu ngoặc vuông `[ ]` phía trên chỉ mô tả phần **tùy chọn của cú pháp**, không được gõ nguyên văn vào mã Java. Điểm quan trọng nhất: **danh sách khai báo tham số kiểu `<...>` nằm sau các modifier (nếu có) và ngay trước kiểu trả về**.

Ví dụ hoàn chỉnh:

```java
public final class GenericMethods {
    private GenericMethods() {
        // Lớp tiện ích: không cần tạo đối tượng.
    }

    // Một tham số kiểu T; T xuất hiện ở tham số và kiểu trả về.
    public static <T> T identity(T value) {
        return value;
    }

    // Hai tham số kiểu độc lập K và V.
    public static <K, V> java.util.Map<K, V> oneEntry(K key, V value) {
        return java.util.Collections.singletonMap(key, value);
    }

    // Phương thức trả về void vẫn có thể khai báo tham số kiểu.
    public static <T> void show(T value) {
        System.out.println(value);
    }
}
```

| Thành phần | Trong ví dụ | Vai trò |
| --- | --- | --- |
| Modifier | `public static` | Quy định mức truy cập và phương thức thuộc lớp hay đối tượng. |
| **Khai báo tham số kiểu** | `<T>` hoặc `<K, V>` | Giới thiệu tên kiểu mà phương thức được phép sử dụng. |
| Kiểu trả về | `T`, `Map<K, V>`, `void` | Có thể dùng hoặc không dùng tham số kiểu vừa khai báo. |
| Tên phương thức | `identity`, `oneEntry`, `show` | Tên dùng để gọi phương thức. |
| Danh sách tham số | `(T value)`, `(K key, V value)` | Có thể đặt tham số kiểu trong kiểu của đối số. |

Phương thức có thể khai báo `<T>` nhưng trả về `void`; mặt khác, **việc dùng tham số kiểu ở ít nhất hai vị trí có liên hệ** thường khiến API generic hữu ích hơn. Nếu phương thức chỉ in một đối tượng và không yêu cầu ràng buộc kiểu nào, `void show(Object value)` đôi khi đã là đủ.

### Phân biệt “khai báo kiểu” và “truyền đối số kiểu”

- Trong `<T> T identity(T value)`, `<T>` **khai báo tham số kiểu**; `T` là một tên kiểu, không phải kiểu cụ thể có sẵn.
- Trong `GenericMethods.<String>identity("Java")`, `<String>` **truyền đối số kiểu** (*type argument*) cho lời gọi phương thức. `String` là một kiểu cụ thể.
- Trong `GenericMethods.identity("Java")`, `<String>` không được viết tường minh vì **trình biên dịch suy luận kiểu**.
- Trong `List<String> names`, `String` là đối số kiểu của **kiểu `List`**, không phải khai báo tham số kiểu của phương thức.

## 3. Gọi phương thức generic: suy luận kiểu và chỉ định tường minh

```java
import java.util.List;
import java.util.Map;

public class Demo {
    public static <T> T identity(T value) {
        return value;
    }

    public static <K, V> Map<K, V> oneEntry(K key, V value) {
        return java.util.Collections.singletonMap(key, value);
    }

    public static void main(String[] args) {
        String language = identity("Java");       // T = String
        Integer number = identity(5);             // boxing: int -> Integer
        Map<String, Integer> ages = oneEntry("An", 20);

        // Truyền đối số kiểu tường minh khi cần.
        String label = Demo.<String>identity("generic");

        System.out.println(language + ": " + number);
        System.out.println(ages.get("An"));
        System.out.println(label);
    }
}
```

Đây là cú pháp và API tương thích với Java 5. `identity("Java")` cho thấy **method type inference** đã xuất hiện ngay từ Java 5. Hệ thống suy luận kiểu tiếp tục được cải tiến ở các phiên bản sau, nhất là Java 8; vì thế **không nên lấy mọi ví dụ suy luận phức tạp trên JDK mới để khẳng định sẽ biên dịch nguyên vẹn bằng Java 5**.

Ví dụ quen thuộc trong thư viện chuẩn:

```java
import java.util.Collections;
import java.util.List;

List<String> empty = Collections.<String>emptyList();
List<Integer> zeros = Collections.nCopies(3, Integer.valueOf(0));
```

Chữ ký tương ứng về mặt ý nghĩa là `static <T> List<T> emptyList()` và `static <T> List<T> nCopies(int n, T o)`. Cả hai khai báo `T` **ở cấp phương thức**, dù `Collections` không phải lớp generic. Cú pháp gọi tường minh `Collections.<String>emptyList()` vẫn hợp lệ; trong nhiều lời gọi trên Java hiện đại có thể bỏ `<String>` vì trình biên dịch suy luận được.

> **Lưu ý về phiên bản:** Generic methods và suy luận kiểu cơ bản thuộc Java 5. Dấu diamond `<>` trong `new ArrayList<>()` thuộc **Java 7**, lambda thuộc **Java 8**, còn `var` cho biến cục bộ thuộc **Java 10**. Chúng có thể xuất hiện cùng generic methods trong mã hiện đại nhưng không phải cú pháp của Java 5.

## 4. Phương thức generic độc lập với lớp generic

Một **lớp generic** khai báo tham số kiểu ngay sau tên lớp, ví dụ `class Box<T>`. Một **phương thức generic** có cặp ngoặc `<...>` riêng **trước kiểu trả về**. Hai phạm vi này khác nhau:

```java
public final class Box<T> {
    private final T value;

    public Box(T value) {
        this.value = value;
    }

    // Đây là phương thức thông thường của lớp generic.
    // T thuộc Box<T>, không được khai báo lại bởi get().
    public T get() {
        return value;
    }

    // Đây mới là generic method: U chỉ thuộc phương thức echo().
    public <U> U echo(U other) {
        return other;
    }

    // Static method không thể dùng trực tiếp T của Box<T>.
    // Nó phải tự khai báo tham số kiểu của chính mình.
    public static <V> V identity(V input) {
        return input;
    }
}
```

Ví dụ gọi:

```java
Box<String> box = new Box<String>("nội dung");
String content = box.get();         // T của lớp là String
Integer id = box.echo(100);         // U của phương thức là Integer
Long code = Box.identity(200L);     // V của static method là Long
```

Các điểm cần nhớ:

1. **`get()` không phải generic method chỉ vì dùng `T`**: tham số kiểu được khai báo bởi lớp `Box<T>`.
2. **`echo()` là generic method trong một lớp generic**: `<U>` thuộc về `echo`; mỗi lời gọi có thể suy luận `U` khác nhau.
3. **Generic method có thể nằm trong lớp không generic**: ví dụ `GenericMethods.identity` ở phần trước.
4. **Static method không tham chiếu trực tiếp tham số kiểu của lớp**: `static T getSomething()` bên trong `Box<T>` là lỗi biên dịch; cần một cơ chế khác, thường là tham số kiểu riêng `static <U> U ...`.

Không nên khai báo `class Box<T> { public <T> T echo(T input) { ... } }`: cách viết này hợp lệ ở một số ngữ cảnh nhưng **`T` của phương thức che khuất `T` của lớp**, khiến code khó hiểu. Hãy dùng tên khác như `U` hoặc tên gợi nghĩa.

## 5. Khai báo nhiều tham số kiểu và ràng buộc `extends`

### 5.1. Nhiều tham số kiểu

Mỗi tên trong `<K, V>` đại diện cho một kiểu có thể độc lập với kiểu còn lại. Tên `T`, `E`, `K`, `V`, `R` chỉ là quy ước phổ biến, **không phải từ khóa**:

```java
public static <K, V> java.util.Map<K, V> pair(K key, V value) {
    return java.util.Collections.singletonMap(key, value);
}
```

Lời gọi `pair("status", 200)` có `K = String` và `V = Integer`. Nếu hai tham số buộc phải cùng một kiểu thì khai báo một tham số kiểu dùng lại ở cả hai vị trí, ví dụ `<T> void swap(T left, T right)`. Tuy nhiên, trình biên dịch có thể suy luận **một kiểu chung rộng hơn** khi đối số khác kiểu; `<T>` tự nó không đảm bảo hai đối số có cùng lớp runtime.

### 5.2. Tham số kiểu có giới hạn trên

Cú pháp:

```java
<T extends UpperBound>
```

Trong khai báo tham số kiểu, `extends` có nghĩa là **`T` phải là kiểu con hoặc chính kiểu giới hạn**. Giới hạn có thể là lớp hoặc interface; **không dùng `implements`** ở vị trí này.

Ví dụ:

```java
public static <T extends Number> double twice(T number) {
    return 2.0 * number.doubleValue();
}

double x = twice(Integer.valueOf(7)); // 14.0
double y = twice(Double.valueOf(1.5)); // 3.0
// twice("7"); // Lỗi biên dịch: String không extends Number.
```

Nếu không chỉ định `extends`, tham số kiểu có giới hạn trên ngầm định là `Object`. Đây là khác biệt giữa `<T>` và `<T extends Number>`: trường hợp thứ hai cho phép gọi các phương thức của `Number` trên biến kiểu `T` ngay trong thân phương thức.

### 5.3. Nhiều giới hạn

Có thể yêu cầu một tham số kiểu đáp ứng nhiều ràng buộc, ngăn cách bằng `&`:

```java
public static <T extends Number & Comparable<T>> T greater(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}

Integer maximum = greater(Integer.valueOf(8), Integer.valueOf(12));
// maximum == 12
```

Điều kiện của `T` ở đây là vừa kế thừa `Number`, vừa triển khai `Comparable<T>`. Nếu xuất hiện **giới hạn là lớp**, lớp đó phải đứng **đầu tiên**; các giới hạn còn lại phải là interface. `Number & Comparable<T>` hợp lệ, còn `Comparable<T> & Number` không hợp lệ.

Khi mục tiêu là so sánh kiểu có thể triển khai `Comparable` theo kiểu cha của nó, một chữ ký linh hoạt thường dùng là:

```java
public static <T extends Comparable<? super T>> T max(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}

String later = max("alpha", "beta"); // "beta"
```

`Comparable<? super T>` nghĩa là kiểu `T` có thể được so sánh qua `Comparable` của chính `T` **hoặc một kiểu cha phù hợp**. Đây là mô hình quan trọng trong các thuật toán tổng quát; không cần đồng thời khai báo cả `T` và một biến thể riêng của `Comparable`.

## 6. Tham số kiểu `T` và wildcard `?`: chọn khi nào?

`<T>` là **khai báo một biến kiểu được đặt tên**, cho phép nối các vị trí trong chữ ký. `?` là **wildcard**, biểu diễn một kiểu chưa xác định trong một kiểu tham số hóa; wildcard không khai báo tên kiểu mới.

```java
import java.util.List;

public class CollectionMethods {
    // T liên kết kiểu phần tử đầu vào với kiểu trả về.
    public static <T> T first(List<T> items) {
        if (items.isEmpty()) {
            throw new IllegalArgumentException("Danh sách rỗng");
        }
        return items.get(0);
    }

    // Không cần khai báo T: chỉ đọc các giá trị như Object.
    public static void printAll(List<?> items) {
        for (Object item : items) {
            System.out.println(item);
        }
    }

    // T liên kết nguồn và đích; nguồn sản xuất T, đích nhận T.
    public static <T> void append(
            List<? super T> destination,
            List<? extends T> source) {
        for (T item : source) {
            destination.add(item);
        }
    }
}
```

`CollectionMethods.first(List<String>)` trả về `String` mà không cần cast. `printAll` không phụ thuộc kiểu phần tử nên `List<?>` là đủ. `append` dùng **PECS** (*Producer Extends, Consumer Super*): danh sách nguồn đọc ra `T` là `? extends T`, danh sách đích thêm phần tử `T` là `? super T`.

Ví dụ lời gọi hợp lệ:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<Integer> source = Arrays.asList(1, 2, 3);
List<Number> destination = new ArrayList<Number>();
CollectionMethods.append(destination, source);
// destination chứa 1, 2, 3 (kiểu phần tử khai báo là Number).
```

`List<Integer>` **không phải** kiểu con của `List<Number>`. Chính wildcard và tham số kiểu `T` làm chữ ký `append` chấp nhận được hai danh sách này. Ví dụ giả định nguồn và đích là hai danh sách độc lập; tránh sửa trực tiếp cùng danh sách đang được duyệt bởi enhanced for.

**Quy tắc thực hành:** Nếu chỉ cần làm việc với một danh sách mà không phải diễn đạt quan hệ kiểu với thành phần khác, thường ưu tiên wildcard. Nếu kiểu của giá trị trả về, nhiều đối số hoặc ràng buộc cần kết nối với nhau, khai báo `<T>` giúp trình biên dịch kiểm tra mối liên hệ đó.

## 7. Generic method với varargs và giới hạn thực tế

Java 5 cũng đưa vào **varargs** (`...`), nên cú pháp kết hợp generic method với varargs có thể gặp thường xuyên:

```java
import java.util.Arrays;
import java.util.List;

public static <T> List<T> listOf(T... items) {
    return Arrays.asList(items);
}
```

Tuy nhiên, `T...` được biên dịch thành **mảng `T[]`** trong khi generic type chịu ảnh hưởng của **type erasure**. Trường hợp varargs tham số hóa có thể gây cảnh báo *possible heap pollution*; trên các JDK hiện đại, hãy kiểm tra cảnh báo và cân nhắc API truyền `List<T>` nếu không cần varargs. Annotation `@SafeVarargs` chỉ được bổ sung từ **Java 7** và chỉ nên dùng khi phương thức thật sự an toàn theo hợp đồng của annotation. Không tự ý bỏ qua cảnh báo chỉ để biên dịch sạch.

Một số giới hạn khác:

| Thử viết | Kết quả | Nguyên nhân / hướng xử lý |
| --- | --- | --- |
| `static T identity(T x)` trong lớp không có `T` | Lỗi biên dịch | Phải khai báo `static <T> T identity(T x)`. |
| `static <T> T newValue() { return new T(); }` | Lỗi biên dịch | Không thể `new T()`; truyền factory hoặc `Class<T>` và cơ chế tạo phù hợp. |
| `<T> void check(Object x) { if (x instanceof T) ... }` | Lỗi biên dịch | Không thể dùng `instanceof T` do type erasure; kiểm tra qua kiểu runtime cụ thể hoặc type token khi phù hợp. |
| `<T> void add(List<T> items)` và `void add(List<String> items)` trong cùng lớp | Xung đột chữ ký sau xóa kiểu | Cả hai có cùng erasure của danh sách tham số là `List`; đổi API thay vì overload theo đối số kiểu. |
| `List<int>` | Lỗi biên dịch | Tham số kiểu yêu cầu **reference type**; dùng `List<Integer>`. |
| `<T super Number> ...` | Lỗi cú pháp | Tham số kiểu khai báo chỉ dùng `extends` làm giới hạn trên; `super` chỉ dùng trong **lower-bounded wildcard** như `<? super Number>`. |

**Về hiệu năng:** Generic methods chủ yếu đem lại **an toàn kiểu khi biên dịch**; chúng không tự sinh một bản phương thức riêng cho từng `T` như một số cơ chế generics của ngôn ngữ khác. Tránh boxing không cần thiết trong đoạn mã tính toán thường xuyên bằng cách dùng kiểu nguyên thủy khi hợp lý.

## 8. Bài tập thực hành và đáp án

### Bài 1 — Viết phương thức lấy phần tử cuối

Yêu cầu: nhận `List<T>`, trả về `T`, từ chối danh sách rỗng. Chữ ký nào duy trì được kiểu phần tử?

```java
public static <T> T last(java.util.List<T> items) {
    if (items.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    return items.get(items.size() - 1);
}
```

Khi gọi `String s = last(Arrays.asList("A", "B"));`, trình biên dịch suy luận `T = String`. Nếu đổi kiểu trả về thành `Object`, phương thức sẽ làm mất thông tin kiểu cho phía gọi.

### Bài 2 — Khai báo phương thức tìm giá trị lớn hơn

Yêu cầu: chỉ chấp nhận những kiểu có thể so sánh theo thứ tự tự nhiên của chúng và trả về cùng kiểu đó.

```java
public static <T extends Comparable<? super T>> T larger(T first, T second) {
    return first.compareTo(second) >= 0 ? first : second;
}
```

`Comparable<? super T>` cung cấp thao tác so sánh; `T` lặp lại ở hai tham số và kiểu trả về giúp duy trì liên hệ kiểu trong chữ ký. Ví dụ giả định `first` và `second` không phải `null`.

### Bài 3 — Chọn chữ ký thích hợp

Giả sử phương thức chỉ **in** toàn bộ phần tử từ một danh sách bất kỳ, không trả về phần tử và không ràng buộc kiểu với tham số khác. Hai cách viết sau đều có thể biên dịch:

```java
public static <T> void print(List<T> values) { /* ... */ }
public static void printAny(List<?> values) { /* ... */ }
```

**Đáp án:** `printAny(List<?> values)` diễn đạt trực tiếp hơn vì không cần đặt tên và liên kết kiểu `T`. Không khai báo đồng thời hai overload này với cùng tên `print`: chúng có cùng erasure của tham số là `List`.

### Tự kiểm tra nhanh

1. `<T>` phải nằm trước hay sau kiểu trả về? — **Trước kiểu trả về**, sau modifier.
2. Phương thức trong `class Box<T>` sử dụng `T` của lớp có tự động trở thành generic method không? — **Không**; nó phải tự khai báo `<...>` mới là generic method.
3. Có thể viết `public static <T extends Runnable> void run(T task)` không? — **Có**; `extends` dùng được cả với interface.
4. Muốn một phương thức trả về đúng kiểu phần tử của `List<T>`, nên dùng `Object`, `?` hay `<T> T`? — **`<T> T`** với chữ ký như `<T> T first(List<T> items)`.
5. Cú pháp `<T>` của generic method bắt đầu ở Java mấy? — **Java 5**; không phụ thuộc diamond/lambda của phiên bản sau.

## 9. Tổng kết kiến thức cần áp dụng

Khi khai báo phương thức generic, hãy bắt đầu từ quan hệ kiểu cần diễn đạt, rồi đặt **`<T>` ngay trước kiểu trả về**, ví dụ `public static <T> T identity(T input)`. Thêm các tham số kiểu khác (`<K, V>`) khi có nhiều kiểu độc lập và thêm `extends` khi thân phương thức cần gọi thao tác do kiểu giới hạn cung cấp. Dùng wildcard khi chỉ cần chấp nhận một nhóm kiểu mà không cần đặt tên cho kiểu đó.

Đối với Java hiện đại, đây vẫn là kỹ năng nền tảng: các API như `Collections.emptyList()`, `Collections.nCopies(...)` và nhiều phương thức tổng quát của thư viện chuẩn dựa trên chính cách khai báo này. Luôn phân biệt **generic method từ Java 5** với những cú pháp bổ sung sau như diamond (Java 7), lambda (Java 8) hoặc `var` (Java 10).

## Tài liệu tham khảo

1. [Oracle Java Tutorials — Generic Methods](https://docs.oracle.com/javase/tutorial/java/generics/methods.html): vị trí khai báo type parameters, gọi tường minh và ví dụ phương thức generic.
2. [Oracle Java Tutorials — Bounded Type Parameters](https://docs.oracle.com/javase/tutorial/java/generics/bounded.html): giới hạn `extends` và nhiều giới hạn kết hợp `&`.
3. [Oracle Java Tutorials — Type Inference](https://docs.oracle.com/javase/tutorial/java/generics/genTypeInference.html): suy luận kiểu trong lời gọi generic methods.
4. [Oracle Java Tutorials — Wildcards and Subtyping](https://docs.oracle.com/javase/tutorial/java/generics/subtyping.html) và [Wildcard Guidelines](https://docs.oracle.com/javase/tutorial/java/generics/wildcardGuidelines.html): khác biệt giữa generic invariance, `extends` và `super`.
5. [Java Language Specification — Mục 8.4.4: Generic Methods](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.4.4) và [Mục 4.4: Type Variables](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.4): quy tắc ngôn ngữ chính thức vẫn áp dụng.
6. [Oracle Java Tutorials — Restrictions on Generics](https://docs.oracle.com/javase/tutorial/java/generics/restrictions.html): type erasure, giới hạn khởi tạo kiểu và overload.
