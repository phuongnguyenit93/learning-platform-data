# Kiểu reifiable và thông tin kiểu có thể kiểm tra lúc chạy

Generics được đưa vào từ Java 5 để trình biên dịch kiểm tra các quan hệ kiểu như `List<String>`, `Map<String, Integer>` và `<T> T identity(T value)`. Tuy nhiên, **không phải mọi thông tin kiểu trong mã nguồn đều có thể được kiểm tra trên một đối tượng ở thời điểm chạy** (*runtime*). Nguyên nhân chủ yếu là cơ chế **xóa kiểu** (*type erasure*).

Khái niệm **kiểu reifiable** giải thích kiểu nào có đủ thông tin ở runtime để thực hiện những phép kiểm tra như `instanceof`. Phân biệt đúng kiểu reifiable và non-reifiable giúp sử dụng `Class<T>`, reflection và mảng generic chính xác; đồng thời tránh tin rằng một phép kiểm tra `instanceof List<?>` có thể xác nhận mọi phần tử bên trong đều là `String`.

## 1. Kiểu reifiable là gì?

Theo mô hình kiểu của Java, một kiểu là **reifiable** khi biểu diễn runtime của kiểu đó có đủ thông tin để JVM thực hiện việc nhận diện kiểu tương ứng. Một số kiểu tổng quát không reifiable bởi vì phần đối số kiểu như `<String>` hoặc `<Integer>` bị xóa trong quá trình biên dịch.

Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
List<Integer> scores = new ArrayList<Integer>();

System.out.println(names.getClass() == scores.getClass()); // true
```

Hai đối tượng trên đều thuộc lớp runtime `java.util.ArrayList`. JVM không tạo riêng lớp `ArrayList<String>` và `ArrayList<Integer>` cho hai đối số kiểu. Dù vậy, trình biên dịch vẫn phân biệt `List<String>` và `List<Integer>` khi kiểm tra lời gọi `add`, kiểu kết quả của `get` và phép gán giữa các biến.

**Reifiable không có nghĩa là đối tượng không dùng generics.** Chẳng hạn `List<?>` là một kiểu được tham số hóa nhưng vẫn reifiable. Điều quan trọng là **thông tin cần kiểm tra ở runtime có thực sự được giữ lại hay không**.

## 2. Những kiểu nào reifiable trong Java?

| Nhóm kiểu | Ví dụ | Reifiable? | Giải thích |
| --- | --- | --- | --- |
| Kiểu nguyên thủy | `int`, `boolean`, `double` | **Có** | JVM biết rõ kiểu nguyên thủy. |
| Kiểu lớp/interface không tham số hóa | `String`, `Number`, `Runnable` | **Có** | Lớp/interface runtime tồn tại cụ thể. |
| Kiểu generic dùng dạng raw | `List`, `Map` | **Có** | Chỉ xác định được lớp/interface, không kiểm tra được đối số kiểu. |
| Kiểu được tham số hóa mà **mọi** đối số đều là `?` không cận | `List<?>`, `Map<?, ?>`, `Class<?>` | **Có** | Không yêu cầu JVM phân biệt đối số kiểu cụ thể. |
| Mảng có kiểu phần tử reifiable | `String[]`, `int[]`, `List<?>[]` | **Có** | Kiểu thành phần của mảng có thể kiểm tra ở runtime. |
| Kiểu generic với đối số cụ thể | `List<String>`, `Map<String, Integer>` | **Không** | Đối số kiểu cụ thể không được giữ để kiểm tra trên từng đối tượng. |
| Kiểu generic dùng wildcard có cận | `List<? extends Number>`, `List<? super Integer>` | **Không** | Không còn là dạng chỉ chứa `?` không cận. |
| Tham số kiểu | `T`, `E`, `K`, `V` | **Không** | Kiểu thực tế của tham số kiểu không được tái tạo cho từng đối tượng lúc chạy. |
| Mảng của kiểu phần tử non-reifiable | `List<String>[]`, `T[]` | **Không** | Không thể kiểm tra đầy đủ kiểu phần tử sau xóa kiểu. |

Một vài cách viết dễ nhầm:

```java
// Reifiable:
List<?> unknownElements;
Map<?, ?> unknownEntries;
String[] names;
List<?>[] groups;

// Non-reifiable:
List<String> strings;
List<? extends Number> numbers;
Map<String, ?> stringKeys;
```

`Map<String, ?>` vẫn **non-reifiable**, vì đối số kiểu thứ nhất là `String`, không phải `?`. Với kiểu được tham số hóa, điều kiện reifiable ở đây là **tất cả đối số kiểu** đều là wildcard không cận; chỉ một `?` là chưa đủ.

## 3. Type erasure xóa những gì và giữ lại những gì?

Trình biên dịch Java dùng *type erasure* để chuyển mã generic thành bytecode tương thích với mô hình runtime của Java. Hiểu đơn giản:

1. Tham số kiểu không có cận tường minh thường được thay bằng cận mặc định `Object` ở các vị trí liên quan; nếu có cận, kiểu xóa dựa trên **cận đầu tiên**.
2. Ở nơi cần thiết, trình biên dịch chèn phép ép kiểu để duy trì hành vi tương thích với kiểm tra kiểu ở mã nguồn.
3. Trong một số trường hợp kế thừa/ghi đè phương thức generic, trình biên dịch sinh **bridge method** để giữ đúng cơ chế dispatch sau khi xóa kiểu.

Ví dụ:

```java
public final class Holder<T> {
    private final T value;

    public Holder(T value) {
        this.value = value;
    }

    public T getValue() {
        return value;
    }
}
```

Với `T` không có cận, các vị trí sử dụng `T` trong bytecode thường dựa trên `Object`. Khi viết:

```java
Holder<String> box = new Holder<String>("Java");
String text = box.getValue();
```

trình biên dịch dùng thông tin generic để bảo đảm kết quả phù hợp với `String`, đồng thời có thể chèn thao tác kiểm tra kiểu `String` khi đọc kết quả sau xóa kiểu. Kiểm tra này có ích, nhưng **không có nghĩa JVM còn lưu `String` làm đối số kiểu riêng cho đối tượng `box`**.

Với tham số có cận, ví dụ `<T extends Number>`, kiểu xóa của `T` là `Number`. Bởi vậy, không nên đơn giản hóa rằng *mọi* `T` đều bị thay bằng `Object`.

**Điểm cần phân biệt:** một số **khai báo** generic vẫn được lưu trong metadata để reflection đọc được. Nhưng sự tồn tại của metadata khai báo không có nghĩa JVM biết đối số kiểu của **mọi đối tượng được tạo ra** hay có thể kiểm tra `List<String>` trực tiếp tại runtime.

## 4. `instanceof`: kiểm tra được đến đâu?

### 4.1. Kiểm tra lớp/interface hoặc wildcard không cận

Khi nhận dữ liệu ở kiểu `Object`, có thể kiểm tra đối tượng có phải một `List` hay không bằng kiểu reifiable `List<?>`:

```java
import java.util.ArrayList;
import java.util.List;

Object input = new ArrayList<String>();

if (input instanceof List<?>) {
    List<?> items = (List<?>) input;
    System.out.println("So phan tu: " + items.size());
}
```

`input instanceof List<?>` là **hợp lệ từ Java 5** và trả lời câu hỏi: “Đối tượng này có triển khai `List` hay không?”. Nó **không kiểm tra** các phần tử là `String`, `Integer` hay kiểu nào khác. `instanceof` trả về `false` nếu đối tượng là `null`.

### 4.2. Không thể dùng `instanceof List<String>` để kiểm tra phần tử

```java
Object input = new java.util.ArrayList<String>();

// KHÔNG hợp lệ với kiểu đầu vào Object:
// if (input instanceof java.util.List<String>) { }
// if (input instanceof java.util.List<? extends Number>) { }
```

Các kiểu trong phép kiểm tra trên đều **non-reifiable**. JVM có thể biết đối tượng là một `List`, nhưng không thể phân biệt tại runtime các trường hợp `List<String>` và `List<Integer>` chỉ bằng phần đối số kiểu generic.

Tương tự, không thể kiểm tra `value instanceof T` trong phương thức generic vì `T` là tham số kiểu non-reifiable:

```java
public static <T> void illustrateInvalidCheck(Object value) {
    // Không biên dịch:
    // boolean matches = value instanceof T;
}
```

Muốn kiểm tra kiểu runtime, cần truyền **thông tin kiểu có thể kiểm tra được** một cách tường minh, chẳng hạn `Class<T>`.

### 4.3. Cú pháp pattern matching trong Java hiện đại

Từ Java 16, có thể kết hợp phép kiểm tra reifiable với biến mẫu để tránh lặp phép ép kiểu:

```java
// Java 16+, không phải cú pháp Java 5.
if (input instanceof List<?> items) {
    System.out.println(items.size());
}
```

Quy tắc về **kiểu cần kiểm tra** vẫn giữ nguyên: cú pháp mới không giúp xác định được đối số `String` trong `List<String>` của một đối tượng chỉ biết qua `Object`.

## 5. `Class<?>`, `Class<T>` và giới hạn của thông tin runtime

Một đối tượng `Class` mô tả một lớp/interface (hoặc kiểu nguyên thủy, mảng) tại runtime. Dùng `Class<T>` khi phương thức cần liên hệ một kiểu cụ thể với kết quả:

```java
public static <T> T checkedCast(Object value, Class<T> expectedType) {
    return expectedType.cast(value);
}
```

```java
String text = checkedCast("Java", String.class);
Integer count = checkedCast(Integer.valueOf(5), Integer.class);

// Biên dịch được nhưng ném ClassCastException khi chạy:
// String wrong = checkedCast(Integer.valueOf(5), String.class);
```

`String.class` là một đối tượng `Class<String>`; `Class.cast` kiểm tra lớp runtime và trả kết quả có kiểu `T`. Nếu `value` là `null`, `cast` trả về `null`. Khi `value` không phù hợp, phương thức ném `ClassCastException`.

Đây là công cụ hữu ích để kiểm tra **kiểu lớp cụ thể**, nhưng không thể dùng nó để kiểm tra một đối số kiểu generic đã bị xóa:

```java
Class<?> stringClass = String.class;
Class<?> listClass = java.util.List.class;

System.out.println(stringClass.isInstance("ok")); // true
System.out.println(listClass.isInstance(
        new java.util.ArrayList<Integer>()));       // true

// Không biên dịch:
// Class<?> invalid = java.util.List<String>.class;
```

`List.class` chỉ đại diện cho lớp/interface `List`, không phải một `Class<List<String>>` chứa thông tin phần tử `String`. Bởi vậy, `List.class.isInstance(value)` tương tự về ý nghĩa kiểm tra runtime với `value instanceof List<?>`.

**Phân biệt hai cách dùng `Class`:** `Class<?>` là kiểu reifiable và thích hợp khi chưa quan tâm lớp cụ thể; `Class<T>` trong chữ ký phương thức tạo quan hệ giữa `expectedType` và kiểu trả về `T`. Tuy nhiên, **`Class<String>` bản thân là một kiểu tham số hóa non-reifiable**, dù đối tượng mà biến này tham chiếu vẫn có thể đại diện chính xác cho lớp runtime `String`.

## 6. Reflection có thể đọc khai báo generic, nhưng không khôi phục mọi kiểu đã bị xóa

Reflection cung cấp các API có từ Java 5 như `Field.getGenericType()`, `Method.getGenericReturnType()`, `ParameterizedType` và `TypeVariable`. Chúng đọc thông tin về **kiểu đã khai báo trong lớp/phương thức**, nếu có trong metadata; chúng không tự suy ra kiểu của tất cả phần tử trong một đối tượng `List` đang chạy.

Ví dụ:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.List;

public class ReflectionExample {
    private List<String> labels;

    public static void main(String[] args) throws Exception {
        Field field = ReflectionExample.class.getDeclaredField("labels");
        Type declaration = field.getGenericType();

        System.out.println(declaration); // java.util.List<java.lang.String>

        if (declaration instanceof ParameterizedType) {
            ParameterizedType parameterized =
                    (ParameterizedType) declaration;
            Type elementType = parameterized.getActualTypeArguments()[0];
            System.out.println(elementType); // class java.lang.String
        }
    }
}
```

Reflection ở đây thấy rằng **trường `labels` được khai báo là `List<String>`**. Nó không nói rằng một đối tượng `ArrayList` bất kỳ mang theo nhãn kiểu `String` ở runtime, cũng không chứng minh nội dung trường hiện tại luôn tuân thủ khai báo nếu chương trình đã dùng raw type hoặc thao tác không an toàn.

Có thể quan sát giới hạn đó như sau:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
List<Integer> quantities = new ArrayList<Integer>();

System.out.println(names.getClass() == quantities.getClass()); // true
System.out.println(names.getClass()); // class java.util.ArrayList
```

Mẫu *type token* như `Class<T>` phù hợp khi cần kiểm tra lớp runtime cụ thể. Đối với kiểu có cấu trúc generic lồng nhau (chẳng hạn `Map<String, List<Integer>>`), một số thư viện sử dụng các biểu diễn kiểu dựa trên `Type` hoặc lớp con mang metadata khai báo; **chỉ có `Class<?>` không đủ để mô tả toàn bộ cấu trúc đó**. Các thư viện vẫn phải tự thực hiện việc phân tích và kiểm tra dữ liệu theo hợp đồng của mình.

## 7. Vì sao có thể tạo `List<?>[]` nhưng không thể tạo `List<String>[]`?

Mảng Java lưu thông tin về kiểu thành phần ở runtime và thực hiện kiểm tra khi gán phần tử. Với một mảng `String[]`, JVM phát hiện nếu ai đó cố thêm đối tượng không phải `String` qua biến mảng kiểu rộng hơn:

```java
Object[] values = new String[2];
values[0] = "Java";

// Biên dịch được, nhưng ném ArrayStoreException khi chạy:
// values[1] = Integer.valueOf(10);
```

Nếu Java cho phép tạo trực tiếp `new List<String>[2]`, mảng runtime sẽ không có khả năng kiểm tra đối số `<String>` của từng phần tử `List` sau type erasure. Vì vậy, phép tạo mảng có kiểu thành phần non-reifiable bị cấm:

```java
// Không biên dịch:
// List<String>[] invalid = new List<String>[2];
// T[] unknownArray = new T[2]; // Bên trong mã có tham số kiểu T.
```

Ngược lại, `List<?>` là reifiable nên có thể dùng làm kiểu phần tử của mảng:

```java
import java.util.Arrays;
import java.util.List;

List<?>[] groups = new List<?>[2];
groups[0] = Arrays.asList("Java", "Generics");
groups[1] = Arrays.asList(10, 20);

Object first = groups[0].get(0); // Kiểu đọc an toàn là Object.
```

Mảng này chỉ yêu cầu mỗi phần tử là một `List`; nó **không ràng buộc** mọi danh sách bên trong phải chứa cùng một kiểu phần tử. Dùng `List<List<String>>` sẽ thích hợp hơn nếu yêu cầu lưu nhiều danh sách và bảo toàn kiểu phần tử `String` ngay từ lúc biên dịch:

```java
import java.util.ArrayList;
import java.util.List;

List<List<String>> batches = new ArrayList<List<String>>();
batches.add(new ArrayList<String>());
// batches.add(new ArrayList<Integer>()); // Không biên dịch.
```

## 8. Kiểm tra dữ liệu thực tế khi chỉ nhận được `Object`

Giả sử một API nhận giá trị từ nguồn bên ngoài ở kiểu `Object`. Sau khi kiểm tra `input instanceof List<?>`, ta **chỉ biết đó là một danh sách**. Nếu ứng dụng cần `List<String>` chứa toàn chuỗi không null, phải kiểm tra từng phần tử và tạo bản sao có kiểu rõ ràng:

```java
import java.util.ArrayList;
import java.util.List;

public final class StringListValidator {
    private StringListValidator() {
    }

    public static List<String> copyStrings(Object input) {
        if (!(input instanceof List<?>)) {
            throw new IllegalArgumentException("Dau vao phai la List");
        }

        List<?> source = (List<?>) input;
        List<String> result = new ArrayList<String>();

        for (Object item : source) {
            if (!(item instanceof String)) {
                // Quy tắc nghiệp vụ ở đây: không chấp nhận phần tử null.
                throw new IllegalArgumentException("Phan tu phai la String khac null");
            }
            result.add((String) item);
        }
        return result;
    }
}
```

```java
import java.util.Arrays;
import java.util.List;

Object incoming = Arrays.asList("A", "B");
List<String> safeCopy = StringListValidator.copyStrings(incoming);
System.out.println(safeCopy); // [A, B]

// Ném IllegalArgumentException vì có phần tử Integer:
// StringListValidator.copyStrings(Arrays.asList("A", 10));
```

**Vì sao tạo bản sao?** Việc duyệt và kiểm tra chỉ xác nhận trạng thái của danh sách **ở thời điểm kiểm tra**. Nếu giữ nguyên tham chiếu đến một danh sách còn bị nơi khác sửa, dữ liệu có thể thay đổi sau đó. Tạo một `ArrayList<String>` mới bằng cách chỉ thêm các phần tử đã kiểm tra sẽ cho ứng dụng một danh sách mà phần dữ liệu đầu vào vừa sao chép đã được xác thực. Nếu tiếp tục chia sẻ bản sao có thể sửa, người dùng API vẫn cần quản lý việc sửa đổi sau này.

**Giới hạn của kiểm tra nội dung:** danh sách rỗng không cho phép suy ra danh sách ban đầu được khai báo là `List<String>` hay `List<Integer>`. Việc kiểm tra từng phần tử chỉ xác thực **giá trị hiện có** theo quy tắc nghiệp vụ. Với kiểu lồng nhau, cần duyệt và kiểm tra từng tầng, thay vì kỳ vọng một phép `instanceof` duy nhất xác nhận toàn bộ `Map<String, List<Integer>>`.

## 9. Ví dụ Java 5 hoàn chỉnh: quan sát loại kiểu runtime

Đoạn mã sau có thể đặt vào `ReifiableTypesDemo.java` và biên dịch bằng cú pháp Java 5. Nó tổng hợp cách dùng `List<?>`, `Class<T>`, kiểm tra phần tử và mảng của kiểu reifiable.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class ReifiableTypesDemo {
    public static <T> T checkedCast(Object value, Class<T> expected) {
        return expected.cast(value);
    }

    public static List<String> checkedStrings(Object input) {
        if (!(input instanceof List<?>)) {
            throw new IllegalArgumentException("Not a List");
        }

        List<?> source = (List<?>) input;
        List<String> copy = new ArrayList<String>();
        for (Object item : source) {
            if (!(item instanceof String)) {
                throw new IllegalArgumentException("Not a String: " + item);
            }
            copy.add((String) item);
        }
        return copy;
    }

    public static void main(String[] args) {
        List<String> texts = new ArrayList<String>();
        texts.add("Java");

        List<Integer> counts = new ArrayList<Integer>();
        counts.add(Integer.valueOf(5));

        // Cùng một lớp runtime, dù có đối số kiểu khác nhau.
        System.out.println(texts.getClass() == counts.getClass()); // true

        Object value = texts;
        System.out.println(value instanceof List<?>); // true
        System.out.println(List.class.isInstance(value)); // true

        List<String> copy = checkedStrings(value);
        String first = copy.get(0);
        System.out.println(first); // Java

        String word = checkedCast("reifiable", String.class);
        System.out.println(word); // reifiable

        List<?>[] groups = new List<?>[2];
        groups[0] = Arrays.asList("A", "B");
        groups[1] = Arrays.asList(10, 20);
        System.out.println(groups[1].get(0)); // 10

        try {
            checkedStrings(counts);
        } catch (IllegalArgumentException expected) {
            System.out.println("Rejected non-String element");
        }

        // Không biên dịch nếu bỏ //:
        // boolean exact = value instanceof List<String>;
        // Class<?> exactClass = List<String>.class;
        // List<String>[] arrays = new List<String>[2];
    }
}
```

Chương trình cho thấy: JVM nhận diện được danh sách qua `instanceof List<?>` hoặc `List.class`, nhưng muốn tạo danh sách chỉ chứa `String` một cách đáng tin cậy từ dữ liệu chưa có kiểu thì phải kiểm tra phần tử. Đây là cách tiếp cận vẫn hữu ích trong Java hiện đại khi xử lý dữ liệu không tin cậy, tích hợp hệ thống và các API nhận `Object`.

## 10. Những nhầm lẫn phổ biến cần tránh

### 10.1. “Không reifiable” không có nghĩa là mất mọi kiểm tra kiểu

`List<String>` tuy không reifiable nhưng trình biên dịch vẫn biết rằng `add` cần giá trị tương thích `String` và `get` trả giá trị kiểu `String` tại mã nguồn. Xóa kiểu không làm generics vô dụng; nó giới hạn thông tin mà JVM có thể dùng để kiểm tra **đối tượng lúc chạy**.

### 10.2. `instanceof List<?>` không xác nhận `List<String>`

Một `List<Integer>` cũng vượt qua phép kiểm tra `instanceof List<?>`. Nếu cần một tập hợp chứa giá trị theo hợp đồng cụ thể, kiểm tra những giá trị đó rồi dùng cấu trúc dữ liệu phù hợp.

### 10.3. Raw type và ép kiểu không kiểm tra có thể gây *heap pollution*

*Heap pollution* là tình huống biến của một kiểu generic được tham số hóa tham chiếu dữ liệu không thực sự tuân theo kiểu đã khai báo. Nó có thể phát sinh qua raw type, ép kiểu không kiểm tra hoặc một số thao tác với mảng/varargs generic. Ví dụ sau **chỉ để nhận diện lỗi**, không dùng làm cách viết thực tế:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
List raw = names;           // Raw type: có cảnh báo từ trình biên dịch.
raw.add(Integer.valueOf(7)); // Cảnh báo unchecked.

// Biên dịch được nhưng có thể ném ClassCastException khi đọc:
// String name = names.get(0);
```

Nên giữ `List<String>` hoặc `List<?>` phù hợp với nhu cầu và tránh ép kiểu `List<String>` từ một đối tượng chỉ được kiểm tra qua `instanceof List<?>`. Nếu không tránh được dữ liệu không có kiểu, đặt bước xác thực tại ranh giới API.

### 10.4. Reflection không thể tự xác minh nội dung generic của một đối tượng

`Field.getGenericType()` có thể nói một **trường được khai báo** là `List<String>`; `Object.getClass()` chỉ trả về lớp thực của đối tượng như `ArrayList`. Không nên dùng thông tin khai báo để mặc định rằng danh sách nhận từ nguồn bên ngoài đã có các phần tử đúng kiểu.

### 10.5. `List<?>` reifiable nhưng không phải danh sách bất biến

`List<?>` cho phép đọc phần tử như `Object`, ngăn thêm một đối tượng bất kỳ vì chưa biết kiểu phần tử. Tuy nhiên, các thao tác như `clear()` hoặc `remove()` vẫn có thể hợp lệ nếu danh sách hỗ trợ sửa. Khái niệm **reifiable**, **an toàn kiểu** và **khả năng thay đổi dữ liệu** là ba vấn đề khác nhau.

## 11. Bài tập tự kiểm tra

1. Hãy phân loại `Object`, `List<?>`, `List<String>`, `Map<?, ?>`, `Map<String, ?>`, `int[]`, `List<?>[]` và `List<Integer>[]` thành reifiable hoặc non-reifiable; giải thích tiêu chí phân loại.
2. Cho `Object input = new ArrayList<Integer>();`, dự đoán kết quả của `input instanceof List<?>`, `List.class.isInstance(input)` và lý do không thể dùng `input instanceof List<String>` để xác định kiểu phần tử.
3. Viết phương thức `static List<Integer> copyIntegers(Object value)` kiểm tra đối tượng có phải danh sách và chỉ chấp nhận các phần tử `Integer` khác `null`; tạo bản sao an toàn mà không dùng ép kiểu unchecked `List<Integer>`.
4. Giải thích vì sao `String[] words = new String[2]` hợp lệ, `new List<String>[2]` không hợp lệ và `new List<?>[2]` hợp lệ.
5. Khai báo một lớp có trường `Map<String, Integer> counts`, sau đó dùng `Field.getGenericType()` để đọc hai đối số kiểu. Thử tạo một `HashMap<String, Integer>` và gọi `getClass()` để giải thích vì sao hai thao tác cho biết những loại thông tin khác nhau.

**Ghi nhớ:** reifiable mô tả **những kiểu có đủ thông tin để nhận diện ở runtime**. `String`, `List<?>` và `List<?>[]` là những ví dụ reifiable; `List<String>`, `List<? extends Number>` và `T` là non-reifiable. `instanceof` cùng `Class<T>` giúp kiểm tra lớp runtime, còn **đối số generic cụ thể của phần tử không được JVM tự kiểm tra** sau type erasure. Khi cần bảo đảm nội dung một tập hợp nhận từ dữ liệu chưa có kiểu, hãy kiểm tra các phần tử theo hợp đồng và tạo giá trị có kiểu rõ ràng.
