# Khai báo lớp generic và tham số kiểu `T`, `E`, `K`, `V`

Generics (kiểu tổng quát) được bổ sung vào Java 5 và vẫn là nền tảng của Java hiện đại. Khi khai báo một lớp generic, ta mô tả **cấu trúc và hành vi chung** của lớp một lần, rồi chỉ định kiểu dữ liệu cụ thể khi sử dụng. Trình biên dịch kiểm tra việc sử dụng kiểu đó, nhờ vậy giảm ép kiểu thủ công và phát hiện nhiều lỗi ngay khi biên dịch.

Bài học tập trung vào cách khai báo lớp generic, ý nghĩa của các tên tham số kiểu `T`, `E`, `K`, `V`, cách kết hợp nhiều tham số kiểu và các giới hạn cần biết khi áp dụng vào chương trình thực tế.

## 1. Tham số kiểu và đối số kiểu

Xét lớp lưu trữ một giá trị:

```java
public class Box<T> {
    private T value;

    public Box(T value) {
        this.value = value;
    }

    public T getValue() {
        return value;
    }

    public void setValue(T value) {
        this.value = value;
    }
}
```

- `Box<T>` là **lớp generic**; phần `<T>` khai báo **tham số kiểu** (*type parameter*) mang tên `T`.
- Trong thân lớp, `T` được dùng ở những vị trí cần một kiểu dữ liệu: trường `value`, tham số phương thức và kiểu trả về.
- `Box<String>` và `Box<Integer>` là những **kiểu được tham số hóa** (*parameterized types*). `String` và `Integer` là **đối số kiểu** (*type arguments*) truyền vào vị trí `T`.
- `T` chỉ là tên đại diện cho kiểu; không phải một lớp có tên `T`, cũng không phải một từ khóa của Java.

Sử dụng lớp vừa khai báo:

```java
Box<String> title = new Box<String>("Java Generics");
String text = title.getValue();
title.setValue("Java 5");

Box<Integer> quantity = new Box<Integer>(5);
Integer count = quantity.getValue();
quantity.setValue(10);
```

Khi thao tác với `title`, trình biên dịch yêu cầu giá trị gán qua `setValue` phải tương thích với `String` và biết `getValue()` trả về `String`. Do đó, câu lệnh `title.setValue(123)` sẽ bị từ chối ngay khi biên dịch. Không cần tự ép kiểu `(String)` sau mỗi lần đọc dữ liệu.

**Phân biệt hai vị trí:** `<T>` trong `class Box<T>` là nơi *khai báo* tham số kiểu; `<String>` trong `Box<String>` là nơi *truyền* đối số kiểu. Mỗi lần dùng `Box` có thể chọn kiểu khác nhau, nhưng trong cùng một biến `Box<String>`, mọi thao tác liên quan đến `T` đều tuân theo `String`.

## 2. Vì sao thường đặt tên `T`, `E`, `K`, `V`?

Đây là các **quy ước đặt tên**, không phải bốn loại generic khác nhau:

| Tên | Ý nghĩa thường gặp | Ngữ cảnh điển hình |
| --- | --- | --- |
| `T` | *Type* — một kiểu bất kỳ | `Box<T>`, `Result<T>` |
| `E` | *Element* — kiểu phần tử | `List<E>`, `Set<E>` |
| `K` | *Key* — kiểu khóa | `Map<K, V>` |
| `V` | *Value* — kiểu giá trị ứng với khóa | `Map<K, V>` |

Ví dụ, `List<String>` là danh sách có phần tử `String`; `Map<String, Integer>` là ánh xạ từ khóa `String` tới giá trị `Integer`. Các lớp này dùng cùng cơ chế generic như `Box<T>`.

Có thể đặt tên rõ nghĩa hơn khi lớp có nhiều vai trò kiểu:

```java
public abstract class Converter<SOURCE, TARGET> {
    public abstract TARGET convert(SOURCE input);
}
```

Ví dụ này minh họa rằng Java cho phép tên tham số kiểu nhiều ký tự: `SOURCE` đại diện cho kiểu đầu vào và `TARGET` cho kiểu đầu ra. **Chỉ khai báo các tham số thực sự sử dụng** trong API. Trong thư viện Java, tên ngắn như `T`, `E`, `K`, `V` đặc biệt phổ biến; ở API có nhiều kiểu dễ nhầm lẫn, tên mô tả rõ hơn có thể giúp dễ đọc.

## 3. Lớp generic có nhiều tham số kiểu

Các tham số kiểu được khai báo trong cùng một cặp dấu `<>`, ngăn cách bằng dấu phẩy:

```java
public final class KeyValue<K, V> {
    private final K key;
    private final V value;

    public KeyValue(K key, V value) {
        this.key = key;
        this.value = value;
    }

    public K getKey() {
        return key;
    }

    public V getValue() {
        return value;
    }
}
```

Khi tạo đối tượng, mỗi vị trí kiểu được xác định độc lập:

```java
KeyValue<String, Integer> stock =
        new KeyValue<String, Integer>("BOOK-001", 25);

String productCode = stock.getKey();
Integer available = stock.getValue();

KeyValue<Long, String> user =
        new KeyValue<Long, String>(1001L, "An");
```

Trong `stock`, `K` tương ứng với `String` và `V` tương ứng với `Integer`; trong `user`, `K` tương ứng với `Long` và `V` tương ứng với `String`. Đừng suy diễn rằng `K` buộc phải là chuỗi hoặc `V` buộc phải là số — các tên này chỉ gợi ý vai trò sử dụng.

Một lớp cũng có thể nhận một **kiểu đã được tham số hóa** làm đối số kiểu:

```java
import java.util.List;

Box<List<String>> tags;  // T là List<String>, không chỉ là String
```

## 4. Ví dụ ứng dụng: kho lưu trữ đơn giản với `K` và `V`

Giả sử cần tra cứu dữ liệu theo mã. Thay vì tạo riêng lớp lưu trữ cho mã sản phẩm, mã người dùng và các kiểu giá trị khác nhau, ta viết một lớp generic:

```java
import java.util.HashMap;
import java.util.Map;

public class SimpleStore<K, V> {
    private final Map<K, V> items = new HashMap<K, V>();

    public void put(K key, V value) {
        items.put(key, value);
    }

    public V get(K key) {
        return items.get(key);
    }

    public boolean containsKey(K key) {
        return items.containsKey(key);
    }
}
```

Sử dụng cùng một lớp cho các trường hợp khác nhau:

```java
SimpleStore<String, Integer> inventory =
        new SimpleStore<String, Integer>();
inventory.put("BOOK-001", 25);
Integer count = inventory.get("BOOK-001");

SimpleStore<Long, String> userNames =
        new SimpleStore<Long, String>();
userNames.put(1001L, "An");
String name = userNames.get(1001L);
```

Trong mỗi đối tượng `SimpleStore<K, V>`, cả tham số và kiểu trả về của các phương thức được kiểm tra nhất quán. Ví dụ `inventory.put("BOOK-001", "25")` không hợp lệ vì giá trị phải là `Integer`.

Đây là ví dụ phục vụ việc học kiểu generic: `get` trả về `null` nếu không có khóa (hoặc nếu khóa được ánh xạ tới `null`), nên có thể dùng `containsKey` để phân biệt hai trường hợp. `HashMap` trong ví dụ cũng không tự bảo đảm an toàn khi nhiều luồng cùng sửa dữ liệu.

## 5. Giới hạn kiểu bằng `extends`

Mặc định, tham số `T` có thể đại diện cho bất kỳ **kiểu tham chiếu** phù hợp nào. Nếu thân lớp cần gọi một hành vi thuộc một kiểu cụ thể, hãy khai báo **cận trên** (*upper bound*):

```java
public class NumericBox<T extends Number> {
    private final T value;

    public NumericBox(T value) {
        this.value = value;
    }

    public double asDouble() {
        return value.doubleValue();
    }

    public T getValue() {
        return value;
    }
}
```

Ví dụ:

```java
NumericBox<Integer> a = new NumericBox<Integer>(12);
NumericBox<Double> b = new NumericBox<Double>(3.5);

double x = a.asDouble(); // 12.0
double y = b.asDouble(); // 3.5
```

`NumericBox<String>` không hợp lệ vì `String` không mở rộng `Number`. Trong ràng buộc generic, `extends` được dùng **cả với lớp lẫn interface**: `class SortedItem<T extends Comparable<T>>` là cú pháp hợp lệ dù `Comparable<T>` là interface.

Có thể kết hợp các cận bằng dấu `&`, chẳng hạn `<T extends Number & Comparable<T>>`. Nếu có cận là lớp, lớp phải đứng đầu; các cận còn lại là interface. Chỉ dùng ràng buộc khi lớp thực sự cần khả năng do ràng buộc đó cung cấp, tránh giới hạn API một cách không cần thiết.

## 6. Phạm vi tham số kiểu và phương thức `static`

`T` được khai báo tại `class Box<T>` thuộc về **ngữ cảnh kiểu của đối tượng**. Các trường và phương thức của thể hiện có thể dùng `T`, nhưng thành viên `static` không được tham chiếu trực tiếp đến `T`, vì một thành viên `static` được chia sẻ cho mọi cách tham số hóa của lớp.

Nếu cần phương thức `static` làm việc với generic, khai báo **tham số kiểu riêng cho phương thức**. Đoạn sau là một phiên bản độc lập của `Box<T>` để minh họa cách tạo đối tượng qua phương thức `of`:

```java
public class Box<T> {
    private final T value;

    public Box(T value) {
        this.value = value;
    }

    public T getValue() {
        return value;
    }

    public static <U> Box<U> of(U value) {
        return new Box<U>(value);
    }
}
```

Sử dụng:

```java
Box<String> text = Box.of("Generics");
Box<Integer> number = Box.of(42);
```

Ở đây `<U>` trước kiểu trả về `Box<U>` là **khai báo tham số kiểu của phương thức `of`**; trình biên dịch suy ra `U` từ đối số truyền vào. Phương thức này hoạt động độc lập với `T` của một thể hiện `Box<T>`. Một khai báo như `private static T sharedValue;` trong lớp generic sẽ gây lỗi biên dịch.

## 7. Những giới hạn quan trọng khi sử dụng lớp generic

### 7.1. Không truyền kiểu nguyên thủy trực tiếp

Đối số kiểu phải là kiểu tham chiếu; `Box<int>` và `Box<double>` không hợp lệ. Dùng kiểu bao (*wrapper*) tương ứng:

```java
Box<Integer> age = new Box<Integer>(20);
Box<Double> score = new Box<Double>(9.5);
```

Java 5 cũng đưa vào *autoboxing/unboxing*, nên trong các ví dụ trên, giá trị `int` hoặc `double` được chuyển đổi sang lớp bao tương ứng khi cần. Điều này không biến `int` hay `double` thành đối số kiểu generic hợp lệ.

### 7.2. Hai kiểu tham số hóa không tự động kế thừa nhau

Mặc dù `Integer` là lớp con của `Number`, **`Box<Integer>` không phải là lớp con của `Box<Number>`**:

```java
Box<Integer> integers = new Box<Integer>(10);

// KHÔNG hợp lệ:
// Box<Number> numbers = integers;
```

Quy tắc này giúp tránh việc gán một `Double` vào `Box<Integer>` qua một biến tham chiếu rộng hơn. Khi chỉ cần đọc giá trị số từ nhiều kiểu hộp khác nhau, có thể dùng wildcard:

```java
Box<? extends Number> numbers = integers;
Number current = numbers.getValue();

// Không thể gọi numbers.setValue(3.14) ở đây.
```

`? extends Number` cho phép nhận các hộp chứa một kiểu con chưa xác định của `Number`, nhưng không cho phép tùy ý thêm giá trị vào hộp đó. Wildcard là cơ chế riêng để diễn đạt tính linh hoạt của kiểu, không thay đổi tính bất biến (*invariance*) của `Box<T>`.

### 7.3. Generic sử dụng cơ chế *type erasure*

Java kiểm tra thông tin kiểu generic chủ yếu tại lúc biên dịch và dùng cơ chế **xóa kiểu** (*type erasure*) để duy trì khả năng tương thích ở mức bytecode. Vì vậy, ta không thể dùng trực tiếp một tham số kiểu như một lớp cụ thể tại thời điểm chạy:

```java
public class Example<T> {
    // Không hợp lệ:
    // T item = new T();
    // T[] items = new T[10];
}
```

Tương tự, không thể kiểm tra `obj instanceof Box<String>`; nếu muốn kiểm tra đối tượng có phải một `Box` với đối số kiểu bất kỳ hay không, có thể dùng `obj instanceof Box<?>`. Thông tin về một số khai báo generic vẫn có thể được lưu trong metadata để phục vụ reflection, nhưng đối tượng `Box<String>` và `Box<Integer>` không tạo thành hai lớp runtime riêng.

### 7.4. Tránh sử dụng *raw type*

`Box` đứng một mình, không có `<...>`, là *raw type*. Cú pháp này tồn tại để tương thích với mã cũ, nhưng làm mất phần lớn kiểm tra kiểu hữu ích của generics và dễ phát sinh cảnh báo biên dịch. Với mã mới, hãy viết `Box<String>`, `Box<Integer>` hoặc một kiểu tham số hóa thích hợp; nếu thực sự không cần biết đối số kiểu, cân nhắc `Box<?>`.

## 8. Cú pháp Java 5 và cách viết trên Java hiện đại

Các ví dụ chính trong bài dùng cú pháp khởi tạo tương thích Java 5:

```java
Box<String> a = new Box<String>("hello");
SimpleStore<String, Integer> b =
        new SimpleStore<String, Integer>();
```

Từ **Java 7**, toán tử kim cương (`<>`) cho phép trình biên dịch suy ra đối số kiểu ở vế tạo đối tượng:

```java
Box<String> a = new Box<>("hello");
SimpleStore<String, Integer> b = new SimpleStore<>();
```

Cú pháp ngắn hơn rất phổ biến trong Java hiện đại, nhưng **không có trong Java 5**. Cả hai cách đều dựa trên cùng một khái niệm lớp generic và tham số kiểu; học cách viết đầy đủ giúp hiểu chính xác mỗi tham số đến từ đâu.

## 9. Ghi nhớ khi tự thiết kế lớp generic

1. Đặt `<T>` hoặc `<K, V>` **ngay sau tên lớp** khi khai báo; dùng tên tham số ấy nhất quán trong trường, constructor và phương thức của thể hiện.
2. Chọn tên theo vai trò (`T`, `E`, `K`, `V`) hoặc tên rõ nghĩa nếu có nhiều tham số dễ nhầm. Mỗi tham số phải có mục đích cụ thể.
3. Truyền **kiểu tham chiếu** làm đối số kiểu (`String`, `Integer`, `List<String>`...), không truyền trực tiếp `int` hay `double`.
4. Thêm `extends` khi cần bảo đảm khả năng của đối số kiểu; đừng mặc định rằng hai lớp generic có quan hệ kế thừa chỉ vì đối số kiểu của chúng có quan hệ kế thừa.
5. Phân biệt tham số kiểu của **lớp** với tham số kiểu riêng của **phương thức generic**; `static` không thể dùng trực tiếp tham số kiểu của lớp.
6. Ưu tiên dùng kiểu có tham số đầy đủ thay cho *raw type*, đồng thời nhớ rằng generics được kiểm tra chủ yếu ở thời điểm biên dịch.

**Tự thực hành:** Hãy thiết kế lớp `Result<T>` với hai trường `boolean success` và `T data`, cùng phương thức `getData()`. Sau đó thử sử dụng `Result<String>` và `Result<Integer>` để quan sát cách trình biên dịch ràng buộc kiểu trả về. Khi đã quen, mở rộng thành `Result<T, E>` để tách kiểu dữ liệu thành công và kiểu thông tin lỗi; đặt lại tên tham số nếu cần để ý nghĩa hai vai trò rõ ràng hơn.
