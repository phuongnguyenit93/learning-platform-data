# Chuyển đổi tự động giữa kiểu nguyên thủy và lớp bao trong Java

## 1. Boxing và unboxing giải quyết vấn đề gì?

Java có hai nhóm kiểu thường gặp:

- **Kiểu nguyên thủy** (*primitive type*), như `int`, `double`, `boolean`: biểu diễn trực tiếp một giá trị thuộc tập giá trị của kiểu đó.
- **Kiểu tham chiếu** (*reference type*), trong đó có các **lớp bao** (*wrapper class*) như `Integer`, `Double`, `Boolean`: giá trị của biến là một tham chiếu đến đối tượng hoặc `null`.

Generic của Java chỉ nhận **đối số kiểu tham chiếu**. Vì vậy, mã như `List<int>` không hợp lệ, trong khi `List<Integer>` hợp lệ. Trước khi có chuyển đổi tự động, việc đưa một `int` vào vị trí cần `Integer`, rồi lấy `int` trở lại, đòi hỏi mã chuyển đổi tường minh.

Từ Java 5, trình biên dịch hỗ trợ:

- **Autoboxing**: tự động chuyển một giá trị nguyên thủy sang đối tượng lớp bao tương ứng khi ngữ cảnh cho phép.
- **Unboxing**: tự động lấy giá trị nguyên thủy từ một tham chiếu lớp bao tương ứng khi ngữ cảnh cần primitive.

Ví dụ:

```java
int raw = 42;
Integer boxed = raw;     // Autoboxing: int -> Integer.
int restored = boxed;   // Unboxing: Integer -> int.

System.out.println(boxed);    // 42
System.out.println(restored); // 42
```

Tính năng này vẫn là một phần thiết yếu của Java hiện đại: nó giúp làm việc với Collections, generic methods, Stream, callback và các API sử dụng lớp bao. Tuy nhiên, **cú pháp ngắn gọn không có nghĩa hai nhóm kiểu đã trở thành một**. Việc tự động chuyển đổi có hệ quả về `null`, phép so sánh, hiệu năng và ngữ nghĩa của biểu thức.

## 2. Tám cặp kiểu nguyên thủy và lớp bao

| Primitive | Wrapper | Ví dụ boxing | Ví dụ unboxing |
| --- | --- | --- | --- |
| `boolean` | `Boolean` | `Boolean b = true;` | `boolean x = b;` |
| `byte` | `Byte` | `Byte b = (byte) 7;` | `byte x = b;` |
| `short` | `Short` | `Short s = (short) 12;` | `short x = s;` |
| `char` | `Character` | `Character c = 'A';` | `char x = c;` |
| `int` | `Integer` | `Integer i = 42;` | `int x = i;` |
| `long` | `Long` | `Long l = 42L;` | `long x = l;` |
| `float` | `Float` | `Float f = 1.5f;` | `float x = f;` |
| `double` | `Double` | `Double d = 1.5;` | `double x = d;` |

Mỗi lớp bao tương ứng đại diện cho một kiểu primitive. Các lớp bao trong bảng là kiểu tham chiếu và có thể nhận `null`; các biến primitive thông thường thì không.

Lưu ý:

- `String` không phải lớp bao của một primitive. `String text = 42;` không hợp lệ chỉ nhờ autoboxing.
- `Void` không có một giá trị nguyên thủy `void` để boxing/unboxing như tám cặp trên. `void` dùng trong khai báo phương thức không trả kết quả.
- Primitive và wrapper **không thay thế tùy ý** cho nhau: `int[]` khác `Integer[]` và `List<int>` vẫn không hợp lệ.

## 3. Trình biên dịch thực hiện chuyển đổi như thế nào?

Về mặt ý nghĩa, autoboxing của `int` sang `Integer` có thể hình dung bằng `Integer.valueOf(int)`; unboxing của `Integer` sang `int` có thể hình dung bằng `intValue()`.

```java
int quantity = 5;

// Cách viết tự động:
Integer boxedAutomatically = quantity;
int unboxedAutomatically = boxedAutomatically;

// Cách viết tường minh tương đương về giá trị:
Integer boxedExplicitly = Integer.valueOf(quantity);
int unboxedExplicitly = boxedExplicitly.intValue();
```

Đây là cách **giải thích ngữ nghĩa**, không phải cam kết rằng mã máy luôn có chính xác hai lời gọi như ở ví dụ. JDK/JVM có thể tối ưu quá trình biên dịch và thực thi, miễn giữ đúng hành vi quan sát được theo đặc tả.

### Autoboxing

```text
int value = 5
     |
     | boxing (theo nghĩa Integer.valueOf(value))
     v
Integer boxed = 5
```

### Unboxing

```text
Integer boxed = Integer.valueOf(5)
     |
     | unboxing (theo nghĩa boxed.intValue())
     v
int value = 5
```

Lớp bao **không thay đổi giá trị bên trong sau khi tạo**. Ví dụ, `Integer` là immutable; một phép tính cho kết quả mới không sửa đối tượng `Integer` đang tồn tại.

## 4. Những ngữ cảnh Java tự thực hiện boxing/unboxing

### 4.1. Gán biến và trả về từ phương thức

```java
public class AssignmentDemo {
    static Integer asWrapper(int value) {
        return value; // Boxing.
    }

    static int asPrimitive(Integer value) {
        return value; // Unboxing; nếu value == null sẽ ném NPE.
    }

    public static void main(String[] args) {
        Integer wrapped = 7;  // Boxing ở phép gán.
        int raw = wrapped;    // Unboxing ở phép gán.

        System.out.println(asWrapper(raw)); // 7
        System.out.println(asPrimitive(wrapped)); // 7
    }
}
```

Việc phương thức khai báo `Integer` hay `int` vẫn quan trọng. Kiểu `Integer` có thể biểu diễn trạng thái không có giá trị bằng `null`; `int` luôn phải có một giá trị hợp lệ.

### 4.2. Truyền đối số phương thức

```java
static void printWrapper(Integer value) {
    System.out.println(value);
}

static void printPrimitive(int value) {
    System.out.println(value);
}

printWrapper(10);              // int -> Integer.
printPrimitive(Integer.valueOf(10)); // Integer -> int.
```

Trình biên dịch áp dụng chuyển đổi thích hợp khi xác định lời gọi hợp lệ. Tuy nhiên, Java không tự chuyển một `String` như `"10"` thành `Integer` chỉ vì tham số yêu cầu số nguyên.

### 4.3. Biểu thức số học

```java
Integer left = 10;
Integer right = 20;

int total = left + right;     // Unboxing hai toán hạng, cộng int.
Integer boxedTotal = left + right; // Cộng int, sau đó boxing kết quả.

System.out.println(total);      // 30
System.out.println(boxedTotal); // 30
```

Khi toán tử số học cần giá trị primitive, các wrapper thích hợp được unboxing. Kết quả của biểu thức phụ thuộc vào quy tắc **numeric promotion** và kiểu toán hạng, sau đó có thể được boxing nếu được gán cho wrapper.

### 4.4. Điều kiện logic

```java
Boolean enabled = Boolean.TRUE;

if (enabled) { // Unboxing Boolean -> boolean.
    System.out.println("Đang bật");
}

Boolean first = true;
Boolean second = false;
boolean both = first && second; // Hai toán hạng Boolean được unboxing.
```

Hãy chú ý đến `Boolean` có thể nhận `null`; ví dụ `if (enabled)` sẽ ném `NullPointerException` khi `enabled == null`.

## 5. Ứng dụng quan trọng: generics và Collections

Trong Java, tham số kiểu của `List<E>` phải là một **kiểu tham chiếu**, nên không thể khai báo `List<int>`. Ta dùng `List<Integer>`, còn việc chuyển giữa phần tử và biến primitive thường diễn ra tự động.

```java
import java.util.ArrayList;
import java.util.List;

public class CollectionBoxingDemo {
    public static void main(String[] args) {
        List<Integer> scores = new ArrayList<>();

        scores.add(8);          // Boxing: int -> Integer.
        scores.add(9);          // Boxing.

        int first = scores.get(0); // Unboxing: Integer -> int.

        int sum = 0;
        for (Integer score : scores) {
            sum += score;      // Unboxing trong phép cộng.
        }

        System.out.println(first); // 8
        System.out.println(sum);   // 17
    }
}
```

Với vòng lặp `for (Integer score : scores)`, biến lặp có kiểu wrapper; phép cộng vào `int sum` mới là nơi cần unboxing. Nếu viết `for (int score : scores)`, Java unboxing mỗi phần tử khi gán cho biến lặp.

### 5.1. Boxing với `Map` và các kiểu generic khác

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> frequency = new HashMap<>();
frequency.put("java", 2);   // int -> Integer.

Integer boxedCount = frequency.get("java");
int count = boxedCount;     // Integer -> int.
```

Sự tiện lợi này giúp Collections tương tác với primitive, nhưng cũng khiến dữ liệu thiếu (`null`) nguy hiểm nếu unboxing mà không kiểm tra. Phần 8 trình bày cách xử lý an toàn.

### 5.2. Generic method vẫn dùng kiểu tham chiếu

```java
static <T> T identity(T value) {
    return value;
}

Integer wrapped = identity(100); // int được boxing thành Integer.
int raw = identity(100);         // Boxing để tham gia generic, rồi unboxing.
```

Trình biên dịch suy luận đối số kiểu `T` là một kiểu tham chiếu phù hợp, thường là `Integer` trong ví dụ này. Nó không chuyên biệt hóa phương thức generic thành `identity(int)`. Đây là điểm cần nhớ khi thiết kế API generic hiện đại.

## 6. Boxing không phải mọi phép đổi kiểu số

Primitive Java có các quy tắc chuyển đổi số riêng như widening (`int` sang `long`). **Boxing**, **unboxing** và **primitive widening** không phải cùng một thao tác.

```java
int x = 10;
long widened = x;        // Widening primitive: int -> long.
Integer boxed = x;      // Boxing: int -> Integer.
Long longBoxed = 10L;   // Boxing: long -> Long.

Number number = x;      // int -> Integer, rồi widening reference -> Number.
Object object = x;      // int -> Integer, rồi widening reference -> Object.

long fromWrapper = boxed; // Integer -> int (unbox), rồi int -> long.

// Long invalid = x;     // Lỗi: không tự int -> long -> Long trong phép gán.
// Long alsoInvalid = boxed; // Lỗi: Integer không chuyển trực tiếp sang Long.
```

Nếu thật sự cần `Long` từ `int`, có thể dùng:

```java
Long explicit = Long.valueOf((long) x);
Long viaLongLiteral = 10L;
```

Đừng suy luận rằng “Java tự boxing” thì mọi kiểu số được chuyển đổi qua lại. `Integer`, `Long`, `Double` là **những lớp khác nhau**; autoboxing dùng cặp wrapper tương ứng với kiểu primitive cụ thể.

### 6.1. Chuyển đổi wrapper thành một primitive lớn hơn

```java
Integer age = 25;
long ageAsLong = age;       // Unboxing Integer -> int, widening -> long.
double ageAsDouble = age;   // Unboxing Integer -> int, widening -> double.
```

Cả hai phép gán hợp lệ; nếu `age == null`, quá trình unboxing vẫn ném `NullPointerException` **trước** khi thực hiện widening.

### 6.2. Chuyển đổi chuỗi là thao tác khác

```java
int parsed = Integer.parseInt("42");   // String -> int.
Integer parsedWrapper = Integer.valueOf("42"); // String -> Integer.
String text = String.valueOf(42);     // int -> String.

// Integer invalid = "42";           // Không có autoboxing String -> Integer.
```

`parseInt` và `valueOf(String)` có thể ném `NumberFormatException` nếu chuỗi không hợp lệ. Việc phân tích văn bản là logic API rõ ràng, không thuộc cơ chế autoboxing/unboxing.

## 7. Thứ tự chọn overload: widening trước boxing trong trường hợp phù hợp

Nếu tồn tại nhiều phương thức cùng tên, boxing có thể ảnh hưởng đến **overload resolution**. Java chọn một phương thức ở thời điểm biên dịch theo các pha kiểm tra khả năng áp dụng; với lời gọi thông thường, một overload phù hợp bằng chuyển đổi nguyên thủy rộng hơn có thể được xét trước overload cần boxing.

```java
public class OverloadBoxingDemo {
    static void show(long value) {
        System.out.println("long");
    }

    static void show(Integer value) {
        System.out.println("Integer");
    }

    public static void main(String[] args) {
        show(10);                   // long: int -> long.
        show(Integer.valueOf(10));  // Integer: khớp chính xác.
    }
}
```

Kết quả:

```text
long
Integer
```

Ở `show(10)`, `int` có thể chuyển widening sang `long` ngay trong pha không cần boxing. Vì vậy Java chọn `show(long)` trước khi xét nhu cầu boxing để gọi `show(Integer)`.

**Không nên quá phụ thuộc vào overload gần giống nhau giữa primitive và wrapper** trong API công khai, nhất là khi người gọi có thể truyền `null` hoặc khi API còn có varargs. Hãy viết chữ ký thể hiện rõ mục đích và thử các lời gọi phổ biến với kiểu cụ thể.

## 8. Rủi ro quan trọng nhất: unboxing `null` gây `NullPointerException`

Wrapper có thể nhận `null`; primitive thì không. Unboxing một tham chiếu `null` không có giá trị để lấy ra và làm chương trình ném `NullPointerException`.

```java
Integer count = null;

// int actual = count; // Biên dịch được, nhưng ném NullPointerException.
// int next = count + 1; // Cũng ném NullPointerException khi unboxing.
```

Tương tự với logic:

```java
Boolean approved = null;

// if (approved) { ... } // Ném NullPointerException.
```

### 8.1. Đọc giá trị từ `Map`

`Map.get(key)` có thể trả `null` nếu không có ánh xạ cho khóa hoặc nếu bản đồ cho phép giá trị `null` ở khóa đó.

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> counts = new HashMap<>();
counts.put("java", 3);

Integer existing = counts.get("java");  // 3.
Integer missing = counts.get("kotlin"); // null.

int safe = (missing == null) ? 0 : missing;
System.out.println(safe); // 0.

// int unsafe = counts.get("kotlin"); // Ném NullPointerException.
```

Với dữ liệu bảo đảm **không có mapping `null`**, `getOrDefault` là một lựa chọn tiện lợi:

```java
int count = counts.getOrDefault("kotlin", 0);
```

**Lưu ý quan trọng:** `Map.getOrDefault` trả giá trị đã ánh xạ nếu khóa tồn tại, kể cả khi giá trị đó là `null` ở implementation cho phép `null`. Trong trường hợp ấy, lời gán kết quả vào `int` vẫn ném `NullPointerException`. Không nên xem `getOrDefault` là phép lọc `null` tổng quát.

Nếu dữ liệu có thể thiếu, hãy quyết định rõ chính sách: dùng giá trị mặc định, trả wrapper để caller xử lý thiếu, hoặc báo lỗi. Đừng dựa vào unboxing tự động để quyết định thay bạn.

### 8.2. Với `Boolean`, so sánh an toàn khi nullable

```java
Boolean enabled = null;

if (Boolean.TRUE.equals(enabled)) {
    System.out.println("Enabled");
} else {
    System.out.println("Not explicitly enabled");
}
```

`Boolean.TRUE.equals(enabled)` không unboxing biến nullable. Nó chỉ trả `true` khi `enabled` là đối tượng `Boolean.TRUE`. Cách này phù hợp khi `null` có nghĩa “chưa xác định” hoặc “không bật rõ ràng”. Nếu `null` có ý nghĩa nghiệp vụ riêng, phải xử lý rõ ba trạng thái thay vì gộp nó với `false`.

### 8.3. Toán tử ba ngôi cũng có thể unboxing

```java
Integer maybe = null;
boolean useValue = true;

// Integer result = useValue ? maybe : 0;
// Có thể ném NullPointerException: biểu thức số cần unbox maybe.
```

Ngữ cảnh ở đây là **biểu thức điều kiện số**. Vì một nhánh là `int` và nhánh kia là `Integer`, quy tắc kiểu của toán tử `?:` có thể yêu cầu unboxing nhánh `Integer` ngay cả khi biến nhận kết quả là `Integer`. Nếu muốn giữ nguyên ý nghĩa nullable, cần thiết kế các nhánh và kiểu đích một cách tường minh; nếu muốn thay `null` bằng mặc định, hãy kiểm tra `null` trước:

```java
Integer maybe = null;
int safe = (maybe == null) ? 0 : maybe;
```

## 9. `==` và `equals`: giá trị khác danh tính đối tượng

Với hai biến primitive, `==` so sánh **giá trị**. Với hai tham chiếu wrapper (ví dụ hai `Integer`), `==` so sánh **danh tính tham chiếu**, không so sánh giá trị số.

```java
int a = 1000;
int b = 1000;
System.out.println(a == b); // true: so sánh hai int.

Integer x = 1000;
Integer y = 1000;

System.out.println(x.equals(y)); // true: cùng giá trị Integer.
// x == y so sánh tham chiếu; không nên dùng để so giá trị.
```

Java bảo đảm một số trường hợp boxing các hằng có giá trị nhỏ sẽ dùng các tham chiếu đồng nhất theo đặc tả; các triển khai có thể tái sử dụng thêm đối tượng wrapper. Vì vậy, một số thử nghiệm với số nhỏ thấy `a == b` là `true` không tạo thành quy tắc chung cho so sánh wrapper. **Không dùng `==` giữa hai `Integer` để kiểm tra bằng nhau về giá trị.**

### 9.1. So sánh wrapper đúng cách

```java
Integer left = 1000;
Integer right = 1000;

boolean sameValue = left.equals(right);             // true.
boolean nullSafe = java.util.Objects.equals(left, right); // true.
```

`Objects.equals(a, b)` hữu ích nếu một hoặc cả hai wrapper có thể là `null`. `left.equals(right)` sẽ ném `NullPointerException` nếu `left` là `null`.

### 9.2. So sánh wrapper với primitive có thể gây unboxing

```java
Integer boxed = 15;
int raw = 15;

System.out.println(boxed == raw); // true: boxed được unboxing thành int.
```

Đây là **quy tắc khác** với `Integer == Integer`. Nếu `boxed == null`, phép so sánh với `int` có thể ném `NullPointerException` vì cần unboxing.

### 9.3. `equals` không tự chuẩn hóa mọi kiểu số

```java
Integer intValue = 10;
Long longValue = 10L;

System.out.println(intValue.equals(longValue)); // false.
```

Hai wrapper khác lớp dù biểu diễn cùng trị số vẫn không nhất thiết được `equals` xem là bằng nhau. Khi cần so sánh số khác kiểu, hãy chọn cách chuẩn hóa an toàn theo miền giá trị của ứng dụng, chẳng hạn chuyển sang cùng primitive khi phù hợp và xem xét mất mát độ chính xác.

## 10. Wrapper là immutable; `++`, phép cộng và gán lại

Autoboxing giúp đoạn sau trông giống phép tăng `int`:

```java
Integer counter = 0;
counter++;
System.out.println(counter); // 1.
```

Về mặt ngữ nghĩa, thao tác này cần lấy giá trị `int` từ wrapper, tăng giá trị primitive, rồi tạo/lấy tham chiếu wrapper cho kết quả và **gán lại** biến `counter`. Nó không sửa trạng thái của đối tượng `Integer` ban đầu.

Điều đó dẫn đến hai lưu ý:

1. `Integer counter = null; counter++;` ném `NullPointerException` do unboxing `null`.
2. `Integer counter` dùng trong nhiều luồng với `counter++` **không** tự trở thành bộ đếm nguyên tử hoặc an toàn luồng. Có nhiều bước đọc, tính toán, ghi tham chiếu; boxing không cung cấp đồng bộ.

Nếu thực sự cần đếm chia sẻ giữa các luồng, cân nhắc API như `java.util.concurrent.atomic.AtomicInteger` hoặc `LongAdder` tùy nhu cầu. Với biến đếm cục bộ không cần biểu diễn `null`, `int` hoặc `long` thường đơn giản và rõ nghĩa hơn.

## 11. Mảng primitive, mảng wrapper và `Arrays.asList`

Boxing áp dụng cho **giá trị riêng lẻ** ở các ngữ cảnh chuyển đổi thích hợp; nó không tự động chuyển đổi cả mảng `int[]` thành `Integer[]`.

```java
int[] raw = {1, 2, 3};

// Integer[] boxedArray = raw; // Lỗi biên dịch.
// List<Integer> boxedList = Arrays.asList(raw); // Lỗi biên dịch.
```

Ví dụ sau có thể gây bất ngờ:

```java
import java.util.Arrays;
import java.util.List;

int[] values = {1, 2, 3};
List<int[]> oneArray = Arrays.asList(values);

System.out.println(oneArray.size()); // 1.
System.out.println(oneArray.get(0).length); // 3.
```

`Arrays.asList(values)` ở đây tạo một danh sách có **một phần tử là cả mảng `int[]`**, bởi bản thân `int[]` là kiểu tham chiếu hợp lệ cho generic. Nó không boxing từng phần tử của mảng.

### 11.1. Chuyển mảng primitive thành danh sách wrapper khi thật sự cần

Trong Java 8+ có thể dùng primitive Stream:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

int[] source = {1, 2, 3};
List<Integer> boxedValues = Arrays.stream(source)
        .boxed()
        .collect(Collectors.toList());

System.out.println(boxedValues); // [1, 2, 3]
```

`Arrays.stream(source)` tạo `IntStream` xử lý `int`; `boxed()` chuyển thành `Stream<Integer>`. Đây là cách viết tường minh, phù hợp khi API đích cần `List<Integer>`.

Ngược lại, khi muốn thu về `int[]`:

```java
List<Integer> values = Arrays.asList(1, 2, 3);
int[] rawValues = values.stream()
        .mapToInt(Integer::intValue)
        .toArray();
```

`mapToInt` unboxing từng phần tử. Nếu danh sách chứa `null`, method reference `Integer::intValue` sẽ gây `NullPointerException` khi gặp phần tử đó.

## 12. Chi phí hiệu năng và lựa chọn kiểu

Lợi ích của wrapper là tham gia vào API cần kiểu tham chiếu và biểu diễn được `null`. Đổi lại, so với mã thuần primitive, boxing/unboxing có thể gây thêm:

- Công việc chuyển đổi và thao tác trên đối tượng wrapper.
- Phân bổ hoặc sử dụng lại đối tượng wrapper tùy giá trị và tối ưu hóa của JVM.
- Lưu trữ tham chiếu thay vì các giá trị primitive trực tiếp trong một số cấu trúc dữ liệu.
- Rủi ro unboxing `null` trên các đường xử lý ít gặp.

JVM hiện đại có nhiều tối ưu hóa, nên **không thể kết luận mọi phép boxing đều tạo ra một đối tượng mới, hoặc mọi đoạn mã wrapper đều chậm một cách đáng kể**. Đánh giá hiệu năng phải dựa trên nhu cầu thực và phép đo phù hợp.

### 12.1. Vòng lặp tính toán nhiều lần

```java
long primitiveTotal = 0;
for (int i = 0; i < 1_000_000; i++) {
    primitiveTotal += i;
}
```

Khi không cần giá trị nullable hay giao diện generic, dùng `int`/`long` trực tiếp giúp tránh phần phức tạp của wrapper trong mã tính toán.

Đối với dữ liệu đã ở dạng `List<Integer>`, đọc ra `int` thường hợp lý:

```java
List<Integer> values = Arrays.asList(2, 4, 6);
long sum = 0;
for (int value : values) { // Unboxing mỗi phần tử.
    sum += value;
}
```

Nếu khối lượng xử lý lớn, có thể xem xét API primitive Stream:

```java
int total = java.util.stream.IntStream.rangeClosed(1, 100).sum();
System.out.println(total); // 5050.
```

`IntStream` xử lý `int` và tránh bắt buộc có `Stream<Integer>` ở mọi bước của pipeline. Tuy nhiên, việc chọn stream hay vòng lặp vẫn tùy độ rõ ràng và yêu cầu hiệu năng của ứng dụng.

## 13. Những bẫy khác cần biết

### 13.1. `List.remove(int)` và `List.remove(Object)`

`List<Integer>` có hai overload liên quan:

- `remove(int index)`: xóa phần tử ở **vị trí** chỉ định.
- `remove(Object value)`: xóa phần tử có **giá trị bằng** đối tượng cung cấp.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<Integer> values = new ArrayList<>(Arrays.asList(10, 20, 30));
values.remove(1);                 // Chọn remove(int): xóa phần tử tại index 1.
System.out.println(values);       // [10, 30]

values.remove(Integer.valueOf(10)); // Chọn remove(Object): xóa giá trị 10.
System.out.println(values);         // [30]
```

Việc có autoboxing không làm Java tự hiểu `remove(1)` là “xóa giá trị Integer 1”. Cần xác định rõ overload muốn gọi và dùng đối số wrapper khi xóa theo giá trị.

### 13.2. Overflow không biến mất khi boxing

```java
Integer max = Integer.MAX_VALUE;
Integer overflow = max + 1; // Unbox, cộng theo int, boxing lại.

System.out.println(overflow); // -2147483648.
```

Boxing không đổi giới hạn `int` và không tự phát hiện tràn số. Nếu nghiệp vụ không cho phép overflow, hãy cân nhắc `Math.addExact` hoặc kiểu số phù hợp. `Math.addExact` ném `ArithmeticException` khi phép cộng bị tràn.

### 13.3. Không đồng nhất “wrapper có giá trị” với “wrapper khác null”

```java
Integer zero = 0;
Integer absent = null;

System.out.println(zero == null);   // false.
System.out.println(absent == null); // true.
```

`0` là một giá trị hợp lệ; `null` là trạng thái thiếu tham chiếu. Khi thiết kế DTO, dữ liệu từ database hoặc kết quả tra cứu, chỉ dùng `Integer` nullable nếu trạng thái “chưa biết/không có” thật sự cần thiết và đã có quy ước xử lý rõ ràng.

## 14. Ví dụ tổng hợp có thể chạy: thống kê lượt truy cập

Chương trình Java 8+ sau đây dùng autoboxing ở `List<Integer>` và `Map<String, Integer>`, tránh unboxing `null` và sử dụng `Map.merge` để cập nhật số lần xuất hiện:

```java
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class BoxingUnboxingDemo {
    static int sumIgnoringNull(List<Integer> numbers) {
        int sum = 0;
        for (Integer number : numbers) {
            if (number != null) {
                sum += number; // Integer -> int.
            }
        }
        return sum;
    }

    static void record(Map<String, Integer> counts, String label) {
        counts.merge(label, 1, Integer::sum);
        // 1 được boxing thành Integer để đưa vào map;
        // Integer::sum nhận hai int và trả int; Java chuyển đổi khi cần.
    }

    public static void main(String[] args) {
        int raw = 7;
        Integer wrapped = raw; // Boxing.
        int restored = wrapped; // Unboxing.

        List<Integer> scores = Arrays.asList(2, null, 3);
        int safeTotal = sumIgnoringNull(scores);

        Map<String, Integer> visits = new HashMap<>();
        record(visits, "java");
        record(visits, "java");
        record(visits, "generics");

        int javaCount = visits.getOrDefault("java", 0);
        Integer missing = visits.get("absent");
        int missingAsZero = missing == null ? 0 : missing;

        System.out.println("boxed=" + wrapped + ", unboxed=" + restored);
        System.out.println("total=" + safeTotal);
        System.out.println("java=" + javaCount);
        System.out.println("absent=" + missingAsZero);
    }
}
```

Kết quả:

```text
boxed=7, unboxed=7
total=5
java=2
absent=0
```

Lưu thành `BoxingUnboxingDemo.java` rồi biên dịch và chạy:

```bash
javac BoxingUnboxingDemo.java
java BoxingUnboxingDemo
```

**Những điều cần quan sát:**

1. `Integer wrapped = raw` và `int restored = wrapped` không cần viết `valueOf` hay `intValue`.
2. `List<Integer>` vẫn có thể chứa `null` nếu implementation cho phép; `sumIgnoringNull` kiểm tra trước khi unboxing.
3. `Map.merge` kết hợp các giá trị wrapper với hàm tính toán số nguyên mà không yêu cầu cast raw. Trong ví dụ, bản đồ chỉ chứa số đếm không null.
4. `visits.get("absent")` trả `null`; mã đã đặt một mặc định rõ ràng thay vì gán trực tiếp cho `int`.
5. Không có phép đồng nhất danh tính đối tượng wrapper bằng `==`, vì logic nghiệp vụ ở đây chỉ cần giá trị số.

## 15. Lỗi phổ biến và cách sửa

| Mã hoặc giả định dễ gây lỗi | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| `Integer a = null; int b = a;` | Unboxing `null` ném `NullPointerException`. | Kiểm tra `null` hoặc thiết kế dữ liệu luôn có giá trị. |
| `Boolean enabled = null; if (enabled) ...` | `if` cần `boolean`, phải unboxing. | Dùng chính sách nullable rõ ràng, ví dụ `Boolean.TRUE.equals(enabled)`. |
| `Integer a = 1000, b = 1000; a == b` | `==` so danh tính wrapper, không phải bằng nhau về giá trị. | `Objects.equals(a, b)` hoặc `a.equals(b)` khi nonnull. |
| `Long x = 10;` | Không tự động widening `int` rồi boxing sang `Long`. | `Long x = 10L;` hoặc `Long.valueOf((long) 10)`. |
| `List<int> values` | Generic cần kiểu tham chiếu. | `List<Integer> values`. |
| `Arrays.asList(new int[]{1,2})` được kỳ vọng có 2 phần tử `Integer` | Đầu vào là một mảng `int[]` duy nhất. | `Arrays.asList(1, 2)` hoặc `Arrays.stream(array).boxed()`. |
| `list.remove(1)` được kỳ vọng xóa giá trị `1` | Chọn overload `remove(int index)`. | `list.remove(Integer.valueOf(1))`. |
| `Integer counter = 0; counter++;` được kỳ vọng là bộ đếm đa luồng an toàn | Unboxing/tính toán/boxing không tạo phép cập nhật nguyên tử. | Primitive cục bộ hoặc công cụ concurrent phù hợp. |
| Dùng `Integer` cho mọi biến tính toán | Tăng độ phức tạp và có thể tốn boxing/unboxing không cần thiết. | Dùng `int`/`long` nếu không cần nullable/generic. |
| `Integer value = "12";` | Autoboxing không chuyển `String` thành `Integer`. | Dùng `Integer.valueOf("12")` để nhận wrapper, hoặc `Integer.parseInt("12")` để nhận primitive `int`. |

Hai phương thức `Integer.parseInt(String)` và `Integer.valueOf(String)` đều thuộc lớp `Integer`, nhưng kiểu trả về lần lượt là `int` và `Integer`. Phân tích chuỗi số là thao tác riêng, không tự xảy ra thông qua autoboxing.

## 16. Bài tập tự luyện có lời giải

### Bài 1 — Xác định chiều chuyển đổi

Cho đoạn mã:

```java
int a = 5;
Integer b = a;
int c = b + 2;
Integer d = c;
```

**Đáp án:** `a -> b` là boxing; trong `b + 2` có unboxing của `b` để cộng kiểu primitive; `c -> d` là boxing. Kết quả `c` và `d` đều biểu diễn giá trị `7`.

### Bài 2 — Dự đoán lỗi khi chạy

```java
Map<String, Integer> counts = new HashMap<>();
Integer found = counts.get("missing");
// int number = found;
```

**Đáp án:** `found` là `null` khi khóa không có; phép gán vào `int` sẽ unboxing và ném `NullPointerException`. Cần kiểm tra `null` hoặc dùng mặc định phù hợp với hợp đồng dữ liệu.

### Bài 3 — Phân biệt hai overload `remove`

```java
List<Integer> values = new ArrayList<>(Arrays.asList(1, 2, 3));
values.remove(1);
System.out.println(values);
```

**Đáp án:** In `[1, 3]` vì `remove(1)` chọn tham số `int`, xóa phần tử tại vị trí 1 (giá trị 2). Muốn xóa phần tử có **giá trị** 1, hãy dùng `values.remove(Integer.valueOf(1))`.

### Bài 4 — Chọn kiểu dữ liệu

Một biến chỉ dùng làm chỉ số vòng lặp từ `0` tới `999`, không nhận `null` và không tham gia API generic. Nên dùng `int` hay `Integer`?

**Đáp án:** `int` rõ ràng hơn và không cần boxing. Nếu cần lưu giá trị trong `List<Integer>`, khi đó `Integer` là kiểu phần tử generic bắt buộc.

### Bài 5 — So sánh wrapper an toàn

```java
Integer left = null;
Integer right = null;
boolean equal = java.util.Objects.equals(left, right);
System.out.println(equal);
```

**Đáp án:** In `true`: `Objects.equals` xử lý được cả hai tham chiếu `null`. Không nên viết `left.equals(right)` khi `left` có thể là `null`.

## 17. Ghi nhớ

1. **Boxing** chuyển primitive thành wrapper tương ứng; **unboxing** lấy primitive từ wrapper. Java 5 giới thiệu hai cơ chế và chúng vẫn là nền tảng trong Java hiện đại.
2. Tám cặp tương ứng là `boolean/Boolean`, `byte/Byte`, `short/Short`, `char/Character`, `int/Integer`, `long/Long`, `float/Float`, `double/Double`.
3. Generic như `List<Integer>` dùng kiểu tham chiếu; boxing/unboxing giúp xử lý giá trị primitive nhưng **không cho phép** `List<int>`.
4. **Unboxing `null` ném `NullPointerException`**. Đặc biệt chú ý dữ liệu từ `Map.get`, wrapper nullable, toán tử logic và biểu thức số học.
5. **Wrapper với wrapper dùng `equals` để so sánh giá trị**, hoặc `Objects.equals` khi có thể `null`. `==` giữa hai tham chiếu wrapper so sánh danh tính đối tượng.
6. Boxing không thay thế widening/narrowing số, phân tích chuỗi, hay chuyển đổi mảng; kiểm tra đúng loại chuyển đổi đang diễn ra.
7. Wrapper là immutable; `counter++` với `Integer` không tạo một phép cập nhật nguyên tử. Với tính toán thuần số học, ưu tiên primitive khi không cần nullable hoặc generic.

### Tài liệu tham khảo

- [Java Language Specification — Boxing Conversion, mục 5.1.7](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.7)
- [Java Language Specification — Unboxing Conversion, mục 5.1.8](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.8)
- [Java Language Specification — Method Invocation Expressions, mục 15.12](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12)
- [Oracle Java Tutorials — Autoboxing and Unboxing](https://docs.oracle.com/javase/tutorial/java/data/autoboxing.html)
- [Java SE API — Integer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html)
- [Java SE API — Map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html)
