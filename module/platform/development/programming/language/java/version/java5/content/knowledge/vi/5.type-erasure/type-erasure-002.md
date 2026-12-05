# Xóa kiểu của tham số không giới hạn và tham số có giới hạn

## Mục tiêu học tập

**Xóa kiểu (*type erasure*)** là quy tắc nền tảng của generics, được đưa vào Java 5 và vẫn áp dụng trong Java hiện đại. Khi biên dịch mã generic, Java kiểm tra ràng buộc kiểu ở mức nguồn rồi ánh xạ nhiều kiểu generic sang chữ ký JVM dựa trên **kiểu xóa** (*erasure*). Hai trường hợp cần phân biệt rõ:

- Tham số kiểu **không có giới hạn**: `<T>` → khi xóa, `T` trở thành `Object`.
- Tham số kiểu **có giới hạn**: `<T extends B>` → khi xóa, `T` trở thành **kiểu xóa của giới hạn đầu tiên** (`B`), chẳng hạn `Number`, `CharSequence` hoặc `Comparable`.

Sau bài học, bạn có thể giải thích và dự đoán chữ ký sau xóa kiểu; nhận ra hệ quả đối với method overload, generic class, cast do compiler chèn và bridge method; dùng `javap` cùng reflection để kiểm chứng mà vẫn phân biệt **kiểu tĩnh** và **kiểu runtime**.

> **Phạm vi:** Chương *Xóa kiểu* thuộc module **JAVA_VERSION_JAVA5**. Chỉ trình bày cơ chế generics và các API/công cụ vẫn được sử dụng hiện nay. Mẫu mã chạy với Java 17 trở lên; quy tắc type erasure vốn đã có từ Java 5. Không cần viết raw type trong code ứng dụng mới để hiểu erasure.

## 1. Generics được kiểm tra khi biên dịch

Xét hai biến:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>();
names.add("Java");

List<Integer> counts = new ArrayList<>();
counts.add(5);

// names.add(10); // Không biên dịch: Integer không phù hợp String
```

Ở **mã nguồn**, `List<String>` khác `List<Integer>` và compiler ngăn trộn phần tử sai kiểu. Tuy nhiên, ở **runtime**, hai `ArrayList` dùng cùng lớp:

```java
System.out.println(names.getClass() == counts.getClass()); // true
```

Điều đó xảy ra vì Java generics sử dụng **type erasure**, không tạo riêng một lớp `ArrayList<String>` và một lớp `ArrayList<Integer>`. Việc xóa kiểu phục vụ mô hình tương thích bytecode và liên kết giữa mã generic với JVM.

Điều quan trọng: **xóa kiểu không đồng nghĩa bỏ kiểm tra kiểu**. Compiler đã kiểm tra tính hợp lệ của những thao tác như `names.add("Java")`, ràng buộc `T extends Number`, và có thể chèn cast tại các vị trí cần thiết. Chữ ký runtime không phản ánh đầy đủ quan hệ kiểu tĩnh mà trình biên dịch đã dùng.

## 2. Quy tắc chuẩn trong Java Language Specification

Theo [Java Language Specification (JLS) §4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6):

1. **Xóa kiểu của một type variable** là xóa kiểu của **giới hạn ngoài cùng bên trái** (*leftmost bound*) của nó.
2. Với type variable **không ghi giới hạn**, giới hạn ngầm định là `Object`.
3. Với kiểu tham số hóa như `List<String>`, `List<? extends Number>` hay `Map<K,V>`, kết quả xóa kiểu là kiểu thô (*raw type*) tương ứng: `List` hoặc `Map`.
4. Với kiểu mảng `T[]`, erasure được áp dụng cho kiểu thành phần: `T[]` có thể trở thành `Object[]` hoặc `Number[]`, tùy bound của `T`.
5. Các thành phần kiểu phức tạp được xử lý đệ quy theo định nghĩa JLS.

Bảng tra nhanh:

| Khai báo nguồn | Kiểu xóa | Lý do |
| --- | --- | --- |
| `<T>` | `Object` | Bound ngầm định là `Object` |
| `<T extends Object>` | `Object` | Bound đầu tiên là `Object` |
| `<T extends Number>` | `Number` | Bound đầu tiên là `Number` |
| `<T extends CharSequence>` | `CharSequence` | Interface cũng có thể là bound đầu tiên |
| `<T extends Number & Comparable<T>>` | `Number` | Lấy **bound đầu tiên** |
| `<T extends CharSequence & Comparable<T>>` | `CharSequence` | Hai interface, lấy interface đứng đầu |
| `<T extends Comparable<? super T>>` | `Comparable` | Bound là kiểu tham số hóa; nó tiếp tục bị xóa |
| `List<T>` hoặc `List<? super Number>` | `List` | Xóa các đối số kiểu của kiểu tham số hóa |
| `T[]` với `T` không có bound | `Object[]` | Xóa kiểu thành phần của mảng |
| `T[]` với `T extends Number` | `Number[]` | Xóa kiểu thành phần thành `Number` |

**Phân biệt hai câu hỏi:**

- “Erasure của **type variable `T`** là gì?” → xem bound đầu tiên của `T`.
- “Erasure của **`List<T>`** là gì?” → luôn là kiểu `List` (không phải `List<Object>` hay `List<Number>`), bất kể `T` có bound hay không.

Một kiểu generic có thể còn thông tin khai báo trong **generic signature metadata** của file `.class` và được reflection truy cập; việc erasure không có nghĩa mọi metadata liên quan generics đều bị xóa sạch.

## 3. Tham số kiểu không giới hạn: `T` bị xóa thành `Object`

### 3.1. Generic method không giới hạn

```java
public static <T> T identity(T value) {
    return value;
}
```

Nhìn từ mã nguồn, `T` liên kết kiểu đầu vào với đầu ra. Ví dụ:

```java
String text = identity("Java"); // T được suy luận là String
Integer number = identity(42);  // T được suy luận là Integer
```

Nhưng vì `T` không có bound, **descriptor của phương thức sau biên dịch** tương đương với:

```java
// Mô phỏng descriptor sau xóa kiểu, KHÔNG phải mã nguồn thay thế:
public static Object identity(Object value) {
    return value;
}
```

Khi cần lấy kết quả như một kiểu cụ thể, compiler có thể chèn `checkcast` tại phía người gọi. Với lời gọi `String text = identity("Java")`, về ý tưởng bytecode sẽ nhận một `Object` rồi cast về `String`. Đây là **cast có cơ sở từ kiểm tra kiểu tĩnh**; không phải lời khuyên tự viết unchecked cast.

Nói chính xác, phần mã trên chỉ là cách diễn giải **dạng erasure của descriptor**, không mô tả toàn bộ bytecode mà `javac` sinh ra. Tên type variable, generic signature và cast được compiler xử lý theo vị trí sử dụng.

### 3.2. Generic class không giới hạn

```java
public class Box<T> {
    private T value;

    public Box(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }

    public void set(T value) {
        this.value = value;
    }
}
```

Trong bytecode của `Box<T>`, vì `T` không có bound:

- Trường `private T value` có **descriptor** kiểu `Object`.
- Constructor nhận tham số có descriptor kiểu `Object`.
- `get()` trả về `Object` theo descriptor.
- `set(T)` nhận `Object` theo descriptor.

Tuy vậy, tại mã nguồn:

```java
Box<String> title = new Box<>("Java");
String value = title.get();

// title.set(123); // Không biên dịch: Box<String> yêu cầu String
```

Compiler vẫn dùng thông tin `Box<String>` để từ chối `set(123)`. Ở nơi cần, nó chèn cast từ `Object` về `String` khi gọi `get()`.

**Điểm cần nhớ:** erasure của class-level type variable không tạo “nhiều phiên bản Box” ở runtime. Erasure chỉ xác định biểu diễn bytecode của các vị trí sử dụng `T`.

## 4. Tham số kiểu có một giới hạn: erasure theo bound

Ví dụ một generic method chỉ nhận những kiểu kế thừa `Number`:

```java
public static <N extends Number> N echoNumber(N input) {
    return input;
}
```

Khi gọi:

```java
Integer count = echoNumber(10);
Double price = echoNumber(19.5);

// String invalid = echoNumber("abc"); // Không biên dịch
```

Compiler suy luận `N = Integer` hoặc `N = Double` và yêu cầu kiểu đó phải tương thích `Number`.

Vì bound đầu tiên của `N` là `Number`, descriptor sau erasure tương ứng:

```java
// Chỉ minh họa dạng erasure:
public static Number echoNumber(Number input) {
    return input;
}
```

Erasure là `Number`, **không phải `Object`** và cũng không phải `Integer`. Đối số kiểu được suy luận riêng ở mỗi lời gọi; bound định nghĩa khả năng tối thiểu mà thân phương thức có thể dùng.

Một phương thức thực tế có thể gọi API của bound:

```java
public static <N extends Number> double asDouble(N value) {
    return value.doubleValue();
}
```

Hợp lệ vì mọi `N` thỏa `N extends Number` đều có `doubleValue()`. Trong descriptor bytecode, tham số `N` trở thành `Number` và phương thức trả về `double`, tương đương:

```java
// Chỉ minh họa dạng erasure:
public static double asDouble(Number value) {
    return value.doubleValue();
}
```

### 4.1. Một bound là interface

```java
public static <C extends CharSequence> int lengthOf(C value) {
    return value.length();
}
```

Với `C extends CharSequence`, erasure của `C` là **`CharSequence`**, vì chính interface đó là bound đầu tiên:

```java
// Mô phỏng chữ ký sau erasure:
public static int lengthOf(CharSequence value) {
    return value.length();
}
```

Chẳng hạn `lengthOf("Java")` hợp lệ: `String` thực hiện `CharSequence`. Nhưng `lengthOf(123)` không hợp lệ vì `Integer` không thực hiện interface đó.

**Không cần lớp cha cụ thể:** một interface có thể là bound duy nhất, và vẫn trở thành kiểu erasure của type variable.

## 5. Nhiều giới hạn: thứ tự bound quyết định erasure

Với cú pháp:

```java
<T extends ClassBound & InterfaceA & InterfaceB>
```

Java yêu cầu nếu có **class bound** thì nó phải đứng **đầu tiên**; các bound theo sau là interface. Nếu chỉ có interface, interface viết đầu tiên chính là bound ngoài cùng bên trái.

Ví dụ:

```java
public static <N extends Number & Comparable<N>> N greater(
        N first,
        N second) {
    return first.compareTo(second) >= 0 ? first : second;
}
```

`N` phải vừa là subtype của `Number`, vừa triển khai `Comparable<N>`. `Integer` và `Long` có thể đáp ứng điều kiện; `Number` nói chung không khai báo thực hiện `Comparable<Number>`.

Vì bound đầu tiên là `Number`, kiểu erasure của `N` vẫn là `Number`:

```java
// Dạng descriptor minh họa sau erasure:
public static Number greater(Number first, Number second) {
    // ...
}
```

Lưu ý: thân phương thức thực tế còn cần thao tác so sánh qua bound `Comparable<N>`. Compiler sử dụng kiểu thích hợp trong bytecode để gọi `compareTo`. **Chữ ký erasure của phương thức là `Number`**, nhưng điều đó không nói rằng chỉ các phương thức của `Number` mới dùng được trong thân generic method; compiler đã kiểm tra **cả các bound** trước khi hạ mã xuống bytecode.

### 5.1. Bound đầu tiên là một interface

```java
public static <C extends CharSequence & Comparable<C>> C longer(
        C first,
        C second) {
    return first.length() >= second.length() ? first : second;
}
```

Erasure của `C` là `CharSequence`, không phải `Comparable`. Việc kiểu trả về và tham số có descriptor `CharSequence` không làm mất yêu cầu cấp nguồn rằng `C` cũng phải triển khai `Comparable<C>`.

Nếu thiết kế phương thức chỉ cần `length()`, ràng buộc `Comparable<C>` trong ví dụ trên là **thừa**; nên dùng `<C extends CharSequence>`. Ví dụ hai bound ở đây nhằm làm rõ quy tắc erasure, không khuyến khích khai báo ràng buộc không sử dụng.

### 5.2. Bound đầu tiên là kiểu generic

```java
public static <T extends Comparable<? super T>> T larger(
        T first,
        T second) {
    return first.compareTo(second) >= 0 ? first : second;
}
```

Đối với `T` này:

1. Bound đầu tiên là `Comparable<? super T>`.
2. Erasure của **kiểu tham số hóa** `Comparable<? super T>` là **`Comparable`**.
3. Vì vậy, erasure của `T` là **`Comparable`**.

Đây là lý do không nên áp dụng máy móc quy tắc “`T extends ...` thì xóa thành nguyên văn biểu thức phía sau `extends`”. Cần **xóa chính bound** theo quy tắc JLS.

Trong thư viện Java, các bound kiểu `Comparable<? super T>` vẫn rất hữu ích cho thuật toán chọn phần tử lớn nhất hoặc sắp xếp theo thứ tự tự nhiên.

### 5.3. Erasure và thứ tự bound có liên hệ với ABI

Trong một API công khai, thay đổi **bound đầu tiên** có thể làm thay đổi **descriptor bytecode**, ngay cả khi biểu thức nguồn có vẻ tương đương về mặt điều kiện kiểu.

Ví dụ lý thuyết:

```java
<T extends CharSequence & java.io.Serializable>
<T extends java.io.Serializable & CharSequence>
```

Cả hai dòng đều yêu cầu kiểu thực hiện hai interface, nhưng erasure lần lượt là **`CharSequence`** và **`Serializable`**. Nếu chữ ký phương thức công khai sử dụng `T`, thay đổi thứ tự này có thể ảnh hưởng khả năng liên kết nhị phân của mã đã biên dịch.

**Hướng dẫn thực tế:** khi thay đổi bound của public generic class/method trong thư viện, kiểm tra tương thích nguồn **và** tương thích nhị phân; không xem đổi thứ tự bound là thay đổi chỉ để định dạng mã.

## 6. Phân biệt xóa type variable và xóa kiểu tham số hóa

Một lỗi hiểu thường gặp là “`T extends Number` nên `List<T>` bị xóa thành `List<Number>`”. Điều đó **không đúng**.

Xét:

```java
public static <N extends Number> void inspect(
        java.util.List<N> values,
        N fallback) {
    // ...
}
```

Kết quả erasure của **từng vị trí**:

| Vị trí ở mã nguồn | Dạng bytecode sau erasure |
| --- | --- |
| `N` | `Number` |
| `List<N>` | `List` |
| `N[]` (nếu được khai báo làm kiểu tham số hoặc kiểu trả về) | `Number[]` |
| `Map<String, N>` | `Map` |
| `List<? extends Number>` | `List` |

Vì vậy descriptor của `inspect(List<N>, N)` tương ứng `inspect(List, Number)`. Không có descriptor JVM kiểu `List<Number>`, bởi descriptor của đối tượng dùng tên lớp/interface đã xóa type arguments.

**Raw type** là khái niệm quan trọng để mô tả kết quả erasure của một kiểu tham số hóa; nó **không phải lời khuyên khai báo `List` hoặc `Map` không có type argument trong mã Java mới**. Mã ứng dụng nên tiếp tục dùng `List<N>`, `List<? extends N>`, `List<?>` theo hợp đồng kiểu cần thiết.

## 7. Ví dụ đầy đủ: dự đoán và kiểm chứng descriptor bằng reflection

Ví dụ sau sử dụng tính năng và API chuẩn còn áp dụng trong Java hiện đại, biên dịch được trên **Java 17**. Tạo một file duy nhất tên `ErasureBoundsDemo.java`:

```java
import java.lang.reflect.Method;

public class ErasureBoundsDemo {

    public static <T> T identity(T value) {
        return value;
    }

    public static <N extends Number> N echoNumber(N value) {
        return value;
    }

    public static <N extends Number & Comparable<N>> N greater(
            N first, N second) {
        return first.compareTo(second) >= 0 ? first : second;
    }

    public static <C extends CharSequence & Comparable<C>>
    int textLength(C value) {
        return value.length();
    }

    static final class Box<T> {
        private final T value;

        Box(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    static final class NumberBox<N extends Number> {
        private final N value;

        NumberBox(N value) {
            this.value = value;
        }

        N get() {
            return value;
        }
    }

    public static void main(String[] args) throws Exception {
        String text = identity("Java");
        Integer count = echoNumber(42);
        Long max = greater(10L, 20L);
        int length = textLength("hello");

        System.out.println(text + ", " + count + ", " + max + ", " + length);

        Box<String> words = new Box<>("abc");
        Box<Integer> numbers = new Box<>(5);
        NumberBox<Integer> boxedNumber = new NumberBox<>(7);

        System.out.println(words.getClass() == numbers.getClass());
        System.out.println(words.get() + ", " + boxedNumber.get());

        Method plain = ErasureBoundsDemo.class
                .getDeclaredMethod("identity", Object.class);
        Method oneBound = ErasureBoundsDemo.class
                .getDeclaredMethod("echoNumber", Number.class);
        Method multiBound = ErasureBoundsDemo.class
                .getDeclaredMethod("greater", Number.class, Number.class);
        Method interfaceBound = ErasureBoundsDemo.class
                .getDeclaredMethod("textLength", CharSequence.class);

        System.out.println(plain.getReturnType().getSimpleName());
        System.out.println(oneBound.getReturnType().getSimpleName());
        System.out.println(multiBound.getParameterTypes()[0].getSimpleName());
        System.out.println(interfaceBound.getParameterTypes()[0].getSimpleName());
        System.out.println(plain.getGenericReturnType().getTypeName());
    }
}
```

Biên dịch và chạy bằng JDK có hỗ trợ `--release 17`:

```sh
javac --release 17 -Xlint:unchecked,rawtypes ErasureBoundsDemo.java
java ErasureBoundsDemo
```

Đầu ra dự kiến:

```text
Java, 42, 20, 5
true
abc, 7
Object
Number
Number
CharSequence
T
```

Giải thích:

1. `identity("Java")` suy luận `T = String` ở nguồn, nhưng descriptor trả về `Object`.
2. `echoNumber(42)` suy luận `N = Integer`; descriptor trả về `Number`.
3. `greater(10L, 20L)` dùng `Long`, nhưng hai tham số bytecode đều mang kiểu `Number` vì bound đầu tiên là `Number`.
4. `textLength("hello")` chấp nhận `String` với hai interface bound; descriptor tham số là `CharSequence`.
5. `Box<String>` và `Box<Integer>` có cùng lớp runtime. `NumberBox<N extends Number>` lại dùng kiểu erasure là `Number` cho `N`.
6. `getReturnType()` phản ánh **kiểu trả về đã erasure** của method tại runtime, trong khi `getGenericReturnType()` có thể đọc metadata khai báo generic như `T`.

### 7.1. Kiểm chứng trực tiếp với `javap`

Trong thư mục đã biên dịch, chạy:

```sh
javap -s -p ErasureBoundsDemo
```

Tìm các descriptor trọng tâm (các dòng khác trong kết quả có thể thay đổi theo JDK):

```text
identity(java.lang.Object)
  descriptor: (Ljava/lang/Object;)Ljava/lang/Object;

echoNumber(java.lang.Number)
  descriptor: (Ljava/lang/Number;)Ljava/lang/Number;

greater(java.lang.Number, java.lang.Number)
  descriptor: (Ljava/lang/Number;Ljava/lang/Number;)Ljava/lang/Number;

textLength(java.lang.CharSequence)
  descriptor: (Ljava/lang/CharSequence;)I
```

**Cách đọc:** `Ljava/lang/Object;` là reference tới `Object`, `Ljava/lang/Number;` là reference tới `Number`, còn `I` là kiểu primitive `int`. Dấu ngoặc `(...)` bao phần tham số; phần sau ngoặc là kiểu trả về.

Để xem nested classes trên PowerShell, dùng dấu nháy đơn để tránh shell diễn giải ký tự `$`:

```powershell
javap -s -p 'ErasureBoundsDemo$Box'
javap -s -p 'ErasureBoundsDemo$NumberBox'
```

Ở `Box`, trường và getter kiểu `T` có descriptor `Object`; ở `NumberBox`, những thành viên kiểu `N` có descriptor `Number`.

Muốn xem những chỗ compiler chèn `checkcast` cho kết quả generic, thử:

```sh
javap -c -p ErasureBoundsDemo
```

Quan sát lời gọi `identity` và phép gán vào `String` trong `main`. `javap` là công cụ đọc bytecode; dùng nó để kiểm chứng quy tắc erasure, **không cần tự viết bytecode** hoặc cast không an toàn.

## 8. Compiler giữ an toàn kiểu bằng cast và bridge method

### 8.1. Cast do trình biên dịch thêm

Mã nguồn:

```java
String result = identity("abc");
```

Về bytecode, vì `identity` trả `Object`, compiler có thể phải chèn một `checkcast String` ở caller trước khi gán vào biến `String`. Việc này khác với tự viết:

```java
String result = (String) someUnknownObject;
```

Trong trường hợp generic được sử dụng đúng, compiler đã chứng minh quan hệ kiểu giữa đối số và kết quả. Với raw type hoặc unchecked cast, tính an toàn có thể bị phá vỡ và lỗi chỉ xuất hiện khi chạy.

### 8.2. Bridge method khi override generic method

Type erasure ảnh hưởng tới chữ ký của phương thức được kế thừa. JVM cần duy trì điều phối lời gọi đúng ngay cả khi một subclass chuyên biệt hóa type parameter.

```java
interface Receiver<T> {
    void accept(T value);
}

class StringReceiver implements Receiver<String> {
    @Override
    public void accept(String value) {
        System.out.println("Received: " + value);
    }
}
```

Trong mã nguồn, `StringReceiver.accept(String)` override `Receiver<String>.accept(T)`. Nhưng erasure của `Receiver<T>.accept(T)` là `accept(Object)`; nếu chỉ có method `accept(String)`, chữ ký bytecode không khớp với lời gọi tới interface sau erasure.

Vì vậy `javac` có thể sinh một **bridge method** dạng tương đương:

```java
// Mô phỏng phương thức do compiler tạo, KHÔNG tự thêm vào source:
public void accept(Object value) {
    accept((String) value);
}
```

Bridge có thuộc tính bytecode `ACC_BRIDGE` và `ACC_SYNTHETIC`. Dùng `javap -v -p StringReceiver` để quan sát. Khi viết mã bình thường, chỉ khai báo `accept(String)`; compiler tạo bridge cần thiết.

Bridge method là cơ chế vẫn áp dụng khi triển khai interface generic hoặc override method có kiểu trả về chuyên biệt, giúp giữ hành vi đa hình đúng sau erasure.

## 9. Hệ quả trong thiết kế overload và chữ ký API

### 9.1. Không overload chỉ bằng type argument

Ví dụ **không hợp lệ**:

```java
import java.util.List;

class Printer {
    // Không thể có cả hai:
    // void print(List<String> values) {}
    // void print(List<Integer> values) {}
}
```

Cả hai chữ ký có cùng erasure: `print(List)`. Java từ chối vì **name clash**.

Thay bằng một phương thức generic khi logic tương tự:

```java
public static <T> void printAll(java.util.List<T> values) {
    for (T value : values) {
        System.out.println(value);
    }
}
```

Hoặc, nếu không cần mối quan hệ kiểu giữa nhiều vị trí, dùng wildcard:

```java
public static void printAll(java.util.List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

Nếu hành vi hai loại dữ liệu khác nhau về nghiệp vụ, cân nhắc **đặt tên phương thức khác nhau**, thay vì tìm cách ép overload qua generics.

### 9.2. Bound đầu tiên có thể ảnh hưởng binary compatibility

Xem các chữ ký nguồn:

```java
static <T extends Number> T process(T value) { return value; }

// Giả sử API sau đó đổi bound đầu tiên thành:
static <T extends CharSequence> T process(T value) { return value; }
```

Descriptor thay đổi từ `process(Number): Number` sang `process(CharSequence): CharSequence`. Mã client đã biên dịch liên kết với tên và descriptor cụ thể, nên đổi kiểu này có thể gây lỗi liên kết nhị phân nếu chỉ cập nhật thư viện mà không biên dịch lại client.

Ngay cả khi **cùng tập các interface bound**, thay thứ tự của chúng cũng có thể làm thay đổi erasure như đã thấy ở mục 5.3.

Khi phát triển thư viện dùng chung, hãy xem erasure là một phần của **hợp đồng bytecode**. Thay đổi bound nên được kiểm tra theo quy tắc tương thích của JLS và được thử với mã client đã biên dịch trước đó.

### 9.3. Không thể tự động phân biệt `List<String>` và `List<Integer>` tại runtime

Code không hợp lệ:

```java
// if (value instanceof List<String>) { ... } // Không hợp lệ
```

Tuy nhiên, có thể kiểm tra **kiểu reifiable**:

```java
if (value instanceof java.util.List<?>) {
    System.out.println("This is a List");
}
```

`List<?>` không khẳng định kiểu phần tử cụ thể, nên phép kiểm tra `instanceof` hợp lệ. Nếu cần xác thực phần tử, hãy kiểm tra từng phần tử hoặc thiết kế API nhận thêm thông tin kiểu được truyền tường minh, chẳng hạn `Class<T>` khi áp dụng được.

Tương tự, `new T()` và `new T[10]` không hợp lệ khi `T` là type variable thông thường; trình biên dịch không biết được loại đối tượng/mảng cụ thể phải khởi tạo sau erasure. Có thể dùng factory hoặc `Supplier<? extends T>` (API từ Java 8) để người gọi cấp cách tạo đối tượng.

## 10. Erasure không làm mất toàn bộ thông tin generic trong reflection

Một hiểu nhầm khác là “Java hoàn toàn không biết generics sau biên dịch”. Thực tế, khi có metadata tương ứng trong class file, reflection có thể truy cập **khai báo** generics của lớp hoặc phương thức:

```java
import java.lang.reflect.Method;
import java.lang.reflect.Type;

Method method = ErasureBoundsDemo.class.getDeclaredMethod(
        "echoNumber", Number.class);

System.out.println(method.getReturnType());        // class java.lang.Number
Type genericType = method.getGenericReturnType();
System.out.println(genericType.getTypeName());     // N
```

- `getReturnType()` trả về `Class<?>` mô tả kiểu trả về đã erasure: ở đây là `Number`.
- `getGenericReturnType()` có thể trả về `TypeVariable` `N`, từ đó truy ra bound khai báo là `Number`.
- Thông tin này nói rằng **phương thức được khai báo như thế nào**, không cho biết lần gọi cụ thể trước đó đã suy luận `N = Integer` hay `N = Double`.

Không suy ra rằng `new Box<String>("x")` sẽ mang đầy đủ type argument `String` như một phần của đối tượng. Với một instance generic thông thường, `box.getClass()` cho biết lớp runtime `Box`, còn type argument của **biểu thức nguồn** không tự động thành trường dữ liệu trong đối tượng.

Metadata generic trong bytecode và **reification ở runtime** là hai khái niệm khác nhau.

## 11. Những nhầm lẫn thường gặp

| Nhận định dễ sai | Giải thích chính xác |
| --- | --- |
| “Mọi `T` đều bị xóa thành `Object`.” | Chỉ đúng với `T` không có bound tường minh (hoặc bound đầu tiên có erasure là `Object`). `T extends Number` → `Number`. |
| “`T extends Number & Comparable<T>` bị xóa thành `Comparable` vì có gọi `compareTo`.” | Erasure theo **bound đầu tiên**, nên là `Number`; compiler vẫn xử lý lời gọi `compareTo` đúng. |
| “Bound là interface thì erasure luôn là `Object`.” | Không. `T extends CharSequence` → `CharSequence`. |
| “`List<T>` với `T extends Number` thành `List<Number>`.” | Erasure của kiểu tham số hóa là `List`; erasure của riêng `T` mới là `Number`. |
| “Erasure bỏ mọi kiểm tra kiểu.” | Compiler kiểm tra generic và bounds ở mã nguồn; có thể thêm cast và bridge method. |
| “`Box<String>` và `Box<Integer>` là hai lớp JVM khác nhau.” | Chúng thường là cùng class runtime `Box`. |
| “Có thể overload `m(List<String>)` và `m(List<Integer>)`.” | Không, vì cùng erasure `m(List)`. |
| “Generic signature thấy được qua reflection nghĩa là từng đối tượng biết `T` thật sự.” | Reflection có thể đọc khai báo; type argument của một instance thường không được lưu tự động. |
| “Đổi thứ tự interface bounds chắc chắn không ảnh hưởng API.” | Erasure của type variable theo bound đầu tiên; đổi thứ tự có thể đổi descriptor và binary compatibility. |

## 12. Bài tập có đáp án

### Bài 1 — Điền kiểu sau erasure

Hãy điền erasure của type variable vào cột cuối:

| Khai báo | Kết quả |
| --- | --- |
| `<E>` | ? |
| `<E extends Object>` | ? |
| `<E extends java.io.Serializable>` | ? |
| `<E extends Number & Comparable<E>>` | ? |
| `<E extends Comparable<? super E> & java.io.Serializable>` | ? |
| `<E extends java.util.List<String>>` | ? |

**Đáp án:** lần lượt `Object`, `Object`, `Serializable`, `Number`, `Comparable`, `List`.

### Bài 2 — Chữ ký nào có thể cùng tồn tại?

Xem hai cặp khai báo:

```java
// Cặp A:
static <T> void consume(T value) {}
static void consume(Object value) {}

// Cặp B:
static <T extends Number> void accept(T value) {}
static void accept(Object value) {}
```

**Đáp án:**

- **Cặp A:** không hợp lệ trong cùng lớp; `consume(T)` bị xóa thành `consume(Object)`, đụng chữ ký.
- **Cặp B:** hợp lệ theo erasure; `accept(T extends Number)` thành `accept(Number)`, khác `accept(Object)`. Java cho phép overload theo loại tham số này. Khi gọi, quy tắc overload resolution còn quyết định phương thức được chọn.

### Bài 3 — Hiểu descriptor của lớp generic

Cho:

```java
class Cache<T extends Number> {
    private T value;
    void set(T value) { this.value = value; }
    T get() { return value; }
}
```

Hãy dự đoán kiểu bytecode của trường `value`, tham số `set` và kết quả `get`.

**Đáp án:** cả ba có erasure `Number`. Nhưng với `Cache<Integer>`, compiler vẫn kiểm tra đối số `set(Integer)` và cách sử dụng kết quả `get()` như `Integer` ở mã nguồn.

### Bài 4 — Tìm hai lỗi khác nhau

```java
import java.util.List;

class Mistakes {
    // 1) Hai overload dưới đây không thể cùng có:
    // void use(List<String> a) {}
    // void use(List<Integer> a) {}

    // 2) Phương thức dưới đây không thể tạo đối tượng T:
    // <T> T make() { return new T(); }
}
```

**Đáp án:** (1) hai chữ ký bị name clash do cùng erasure `use(List)`; (2) `T` là type variable, không phải lớp có thể khởi tạo trực tiếp bằng `new T()`. Cách sửa là truyền factory hoặc một cách tạo đối tượng cụ thể.

### Bài 5 — Phân biệt bound của type variable và type argument

Cho:

```java
static <T extends Number> void sum(java.util.List<T> values, T initial) {
    // ...
}
```

**Câu hỏi:** erasure của hai tham số đầu vào `values` và `initial` lần lượt là gì?

**Đáp án:** `List` và `Number`. Đối số kiểu của `List<T>` bị xóa cùng kiểu tham số hóa; riêng type variable `T` bị xóa theo bound đầu tiên.

## 13. Quy trình tự kiểm chứng khi đọc generic API

Khi gặp một chữ ký generic trong project thực tế:

1. **Xác định tham số kiểu:** `<T>` khai báo ở class hay method? Có `extends` hoặc nhiều bound không?
2. **Tính erasure cho từng vị trí:** type variable → bound đầu tiên đã xóa; parameterized type → raw type; mảng → xóa kiểu thành phần.
3. **Giữ phân biệt source và bytecode:** source type giúp compiler kiểm tra; descriptor định danh phương thức ở runtime.
4. **Kiểm tra `javap -s -p`:** xác minh descriptor; dùng `javap -c -p` khi cần thấy cast hoặc lời gọi.
5. **Kiểm tra overload/override:** có chữ ký trùng sau erasure, bridge method, hoặc đổi ABI khi sửa bound không?
6. **Giữ API an toàn kiểu:** tránh raw type và unchecked cast; dùng type parameters, wildcard và compiler warnings theo đúng nhu cầu.

Nếu build trên JDK mới nhưng ứng dụng phải chạy trên JDK cũ hơn, dùng `javac --release <phiên-bản-đích>` mà compiler hiện tại hỗ trợ, rồi chạy kiểm thử trên runtime thực tế. Type erasure là quy tắc ngôn ngữ ổn định; việc tương thích còn phụ thuộc vào **API chuẩn được sử dụng, dependency và môi trường chạy**.

## Nguồn tham khảo chính thức

- [JLS Java SE 25 — §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): định nghĩa chuẩn cho erasure của type variable, parameterized type và array type.
- [JLS Java SE 25 — §4.4 Type Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): bound của type variable và giới hạn ngầm định.
- [JLS Java SE 25 — §4.7 Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7): các kiểu có đủ thông tin runtime để thực hiện một số kiểm tra kiểu.
- [JLS Java SE 25 — §8.4.4 Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): khai báo tham số kiểu và bound ở cấp phương thức.
- [JLS Java SE 25 — §8.4.8.3 Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3): các yêu cầu quan trọng về override và erasure.
- [JLS Java SE 25 — §13 Binary Compatibility](https://docs.oracle.com/javase/specs/jls/se25/html/jls-13.html): thay đổi binary API và ảnh hưởng với client đã biên dịch.
- [Java SE 25 — công cụ `javap`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html): kiểm tra descriptor, chữ ký, bridge method và bytecode.
- [Java SE 25 API — `Method`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `getReturnType()` và `getGenericReturnType()`.
- [Java SE 25 API — `Class`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): reflection, generic declarations và metadata của lớp.

Các nguồn trên minh họa với Java SE 25; khi làm trên dự án, chọn đặc tả và Javadoc phù hợp phiên bản Java mà hệ thống thực sự hỗ trợ. **Erasure theo `Object` hoặc leftmost bound** vẫn là quy tắc cốt lõi của Java generics hiện đại.
