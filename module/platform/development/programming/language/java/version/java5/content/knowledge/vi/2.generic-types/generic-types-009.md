# Kế thừa lớp generic với đối số kiểu cố định hoặc được truyền tiếp

> **Chương:** Kiểu generic · **Module:** `JAVA_VERSION_JAVA5`  
> **Trọng tâm:** Hiểu cách một lớp con kế thừa lớp generic bằng cách **cố định đối số kiểu** hoặc **khai báo tham số kiểu mới và truyền tiếp cho lớp cha**. Đây là cơ chế generics được đưa vào từ Java 5, vẫn được dùng thường xuyên trong Java hiện đại. Bài chỉ sử dụng những nguyên tắc và API còn phù hợp hiện nay; các tiện ích cú pháp/API xuất hiện sau Java 5 được ghi rõ phiên bản khi cần.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tham số kiểu** (`T`, `E`, `K`, `V`) với **đối số kiểu** (`String`, `Integer`, `List<String>`).
2. Tự viết lớp con `extends Parent<String>` khi muốn cố định kiểu dữ liệu mà lớp cha xử lý.
3. Tự viết lớp con `class Child<T> extends Parent<T>` khi muốn giữ khả năng tái sử dụng với nhiều kiểu dữ liệu.
4. Truyền tiếp kiểu có **giới hạn** hoặc **biến đổi thành một kiểu phức hợp**, chẳng hạn `Parent<List<E>>`.
5. Hiểu kiểu phương thức được kế thừa, tính bất biến (*invariance*), wildcard, ghi đè phương thức và ảnh hưởng của *type erasure*.
6. Chọn cách tổ chức API dễ đọc, an toàn kiểu và có ý nghĩa về quan hệ kế thừa.

**Ý chính:** Khi kế thừa một lớp generic, bạn phải xác định lớp cha sẽ nhận **kiểu nào**. Kiểu đó có thể được xác định ngay trong khai báo lớp con hoặc phụ thuộc vào đối số kiểu mà người dùng truyền cho lớp con.

## 2. Khung kiến thức: lớp cha generic và hai nhánh kế thừa

Xét một lớp cơ sở lưu một giá trị kiểu `T`:

```java
public class Box<T> {
    private T value;

    protected Box(T value) {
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

`T` là **tham số kiểu** (*type parameter*) của `Box`. Khi dùng `Box<String>`, `String` là **đối số kiểu** (*type argument*) được thay cho `T` trong các thành viên liên quan.

Có hai hướng kế thừa cơ bản:

```text
                     Box<T>
                    /      \
                   /        \
     StringBox extends       TaggedBox<E> extends
          Box<String>                 Box<E>
       [cố định T]               [truyền tiếp T]
```

| Cách khai báo | Kiểu mà lớp cha nhận | Lớp con còn generic không? |
| --- | --- | --- |
| `class StringBox extends Box<String>` | Cố định thành `String` | Không, nếu lớp con không tự khai báo tham số kiểu |
| `class TaggedBox<E> extends Box<E>` | Chính `E` mà người dùng cung cấp | Có |
| `class Batch<E> extends Box<List<E>>` | Kiểu được tạo từ `E`: `List<E>` | Có |
| `class IntegerBox extends NumericBox<Integer>` | Cố định `Integer` cho lớp cha có ràng buộc | Không |

Đây là cơ chế **kiểm tra tại thời điểm biên dịch**. Nó giúp tránh ép kiểu thủ công và giảm các lỗi dùng sai loại dữ liệu.

## 3. Cố định đối số kiểu: `extends Box<String>`

Lớp con sau luôn xử lý chuỗi:

```java
public final class StringBox extends Box<String> {
    public StringBox(String value) {
        super(value);
    }

    public int length() {
        return get().length();
    }
}
```

Khi viết `extends Box<String>`, về mặt kiểm tra kiểu, mọi vị trí `T` trong các phương thức kế thừa của `Box<T>` được **thế bằng `String`** đối với `StringBox`:

| Trong `Box<T>` | Nhìn từ `StringBox` |
| --- | --- |
| `protected Box(T value)` | Lời gọi `super(...)` cần một `String` |
| `public T get()` | `get()` cho giá trị `String` |
| `public void set(T value)` | `set(...)` nhận `String` |

Ví dụ sử dụng:

```java
StringBox box = new StringBox("Java");
String text = box.get();       // Không cần ép kiểu
box.set("Generics");           // Hợp lệ
System.out.println(box.length());

// box.set(123);               // LỖI BIÊN DỊCH: cần String
Box<String> parentView = box;  // Hợp lệ: StringBox là một Box<String>
```

**Điểm cần nhớ:** `StringBox` kế thừa `Box<String>`, chứ không kế thừa một “`Box` chung chung”. Lớp con cũng **không tự có tham số kiểu tên `T`**: `T` được khai báo trong phạm vi lớp cha, còn trong lớp con, kiểu tương ứng đã được chốt là `String`.

**Khi nào nên cố định kiểu?**

- Lớp con có hành vi đặc thù cho một kiểu cụ thể, ví dụ `StringBox.length()`.
- API muốn thể hiện rõ một loại giá trị hoặc một hợp đồng chuyên biệt.
- Người dùng lớp con không cần chọn thêm kiểu dữ liệu khi khởi tạo.

Đừng tạo hàng loạt lớp con chỉ để đổi `String` thành `Integer`, `Long`, v.v. nếu không có hành vi hoặc ý nghĩa miền nghiệp vụ khác biệt. Khi đó dùng trực tiếp `Box<T>` hoặc một lớp con generic thường đơn giản hơn.

## 4. Truyền tiếp tham số kiểu: `class TaggedBox<E> extends Box<E>`

Lớp con cũng có thể khai báo tham số kiểu riêng rồi truyền cho lớp cha:

```java
public class TaggedBox<E> extends Box<E> {
    private final String tag;

    public TaggedBox(String tag, E value) {
        super(value);
        this.tag = tag;
    }

    public String tag() {
        return tag;
    }
}
```

Ở đây:

- `<E>` sau `TaggedBox` **khai báo** tham số kiểu mới trong phạm vi lớp con.
- `Box<E>` **sử dụng** tham số `E` đó làm đối số kiểu cho lớp cha.
- Với `TaggedBox<Integer>`, cả giá trị của lớp con lẫn giá trị quản lý bởi lớp cha đều là `Integer`.
- Tên `E` không bắt buộc phải trùng `T` của lớp cha. Điều quan trọng là quan hệ truyền kiểu, không phải tên chữ cái.

```java
TaggedBox<Integer> count = new TaggedBox<>("requests", 42);
Integer value = count.get();
count.set(43);

TaggedBox<String> title = new TaggedBox<>("page-title", "Home");
String text = title.get();

Box<Integer> parentView = count; // Đúng: E được thế bằng Integer
// count.set("wrong");           // LỖI BIÊN DỊCH
```

Cả hai thể hiện của `TaggedBox` đều chia sẻ phần cài đặt `tag`, `get()` và `set()`, trong khi trình biên dịch vẫn kiểm tra kiểu của giá trị.

**Quy tắc cú pháp quan trọng:** Nếu muốn sử dụng `U` ở vị trí `extends Box<U>`, bạn phải khai báo `U` tại lớp con (hoặc dùng một tên tham số kiểu hợp lệ đã nằm trong phạm vi):

```java
class Correct<U> extends Box<U> {
    Correct(U value) {
        super(value);
    }
}

// class Incorrect extends Box<U> { }
// LỖI: U chưa được khai báo trong phạm vi lớp Incorrect.
```

Không nên viết `extends Box` thiếu đối số kiểu. Đó là cách sử dụng **raw type**, làm giảm an toàn kiểu và có thể tạo cảnh báo `unchecked`; mã Java hiện đại nên sử dụng đối số kiểu tường minh hoặc tham số generic có ý nghĩa.

## 5. Truyền tiếp kiểu kết hợp: `extends Box<List<E>>`

Không bắt buộc chuyển nguyên một tham số kiểu cho lớp cha. Có thể xây dựng đối số kiểu của lớp cha từ tham số kiểu lớp con.

Ví dụ, một `Batch<E>` lưu **danh sách phần tử `E`** trong `Box`:

```java
import java.util.List;

public class Batch<E> extends Box<List<E>> {
    public Batch(List<E> items) {
        super(List.copyOf(items));
    }

    public int size() {
        return get().size();
    }
}
```

`List.copyOf` (Java 10+) tạo bản sao danh sách không thể sửa qua chính danh sách đó; ví dụ dùng để tránh phụ thuộc vào những thay đổi sau này của danh sách đầu vào. Lưu ý `Box` ở ví dụ vẫn có phương thức `set`, vì vậy toàn bộ đối tượng `Batch` **không phải bất biến** chỉ nhờ lời gọi `List.copyOf`.

Cách trình biên dịch suy kiểu:

```java
Batch<String> names = new Batch<>(List.of("An", "Bình"));
List<String> values = names.get();
Box<List<String>> parentView = names;

// Box<String> wrong = names; // LỖI: kiểu cha thực tế là Box<List<String>>
```

`List.of` được giới thiệu từ Java 9; toán tử diamond `<>` khi tạo đối tượng có từ Java 7. **Quan hệ generic `Batch<E> extends Box<List<E>>` tự nó vẫn dựa trên ngữ nghĩa đã có từ Java 5.**

Bạn có thể tổ chức chuỗi kế thừa nhiều tầng; trình biên dịch thế kiểu lần lượt:

```java
class NamedBatch<E> extends Batch<E> {
    NamedBatch(List<E> items) {
        super(items);
    }
}

final class UserNames extends NamedBatch<String> {
    UserNames(List<String> names) {
        super(names);
    }
}
```

Suy ra:

```text
UserNames
  -> NamedBatch<String>
  -> Batch<String>
  -> Box<List<String>>
```

Mỗi tầng phải cung cấp **đủ** đối số kiểu mà lớp cha yêu cầu; các tham số truyền ở nhiều tầng có thể khác tên nhưng phải nhất quán với kiểu đã khai báo.

## 6. Truyền tiếp kiểu có giới hạn: `<N extends Number>`

Giả sử lớp con chỉ dành cho các kiểu số:

```java
public class NumericBox<N extends Number> extends Box<N> {
    public NumericBox(N value) {
        super(value);
    }

    public double asDouble() {
        return get().doubleValue();
    }
}

public final class IntegerBox extends NumericBox<Integer> {
    public IntegerBox(Integer value) {
        super(value);
    }
}
```

Trong `NumericBox<N extends Number>`:

- `N` được truyền tiếp cho `Box<N>`.
- Ràng buộc `extends Number` cho phép gọi các phương thức của `Number`, như `doubleValue()`, trên giá trị nhận được.
- `NumericBox<Integer>` và `NumericBox<Double>` hợp lệ; `NumericBox<String>` bị chặn ngay khi biên dịch.
- `IntegerBox` chọn cố định `Integer` và kế thừa `asDouble()`.

```java
NumericBox<Double> price = new NumericBox<>(12.5);
double amount = price.asDouble();

IntegerBox quantity = new IntegerBox(8);
double count = quantity.asDouble();
```

Nếu **chính lớp cha** yêu cầu một giới hạn kiểu, lớp con truyền tiếp cũng phải thỏa mãn giới hạn đó:

```java
class NumberParent<N extends Number> {
    N value;
}

class ValidChild<N extends Number> extends NumberParent<N> { }

// class InvalidChild<T> extends NumberParent<T> { }
// LỖI: T chưa được bảo đảm là subtype của Number.
```

Giới hạn `extends` trong khai báo generic chỉ quan hệ subtype; nó **không** có nghĩa lớp con phải sử dụng kiểu dữ liệu “được tạo bằng kế thừa class” (một interface phù hợp cũng có thể làm bound). Các kiểu nguyên thủy như `int` không phải đối số kiểu generic; dùng wrapper như `Integer`.

## 7. Lớp con nhiều tham số kiểu: chỉ một số được đưa vào lớp cha

Một lớp con có thể khai báo nhiều tham số kiểu, đồng thời chỉ chuyển một trong số đó cho lớp cha:

```java
public class KeyedBox<K, V> extends Box<V> {
    private final K key;

    public KeyedBox(K key, V value) {
        super(value);
        this.key = key;
    }

    public K key() {
        return key;
    }
}
```

`K` phục vụ thành viên `key` của lớp con, còn `V` là kiểu giá trị do `Box` lưu:

```java
KeyedBox<Long, String> record = new KeyedBox<>(1001L, "active");

Long id = record.key();
String state = record.get();

Box<String> asBox = record; // Hợp lệ
// Box<Long> wrong = record; // LỖI: Box nhận V, không phải K
```

Lớp con **vẫn có thể generic dù đối số kiểu của lớp cha đã cố định**:

```java
class DescribedStringBox<M> extends Box<String> {
    private final M metadata;

    DescribedStringBox(String value, M metadata) {
        super(value);
        this.metadata = metadata;
    }

    M metadata() {
        return metadata;
    }
}
```

`DescribedStringBox<Integer>` và `DescribedStringBox<Boolean>` đều có kiểu lớp cha là `Box<String>`. Tham số `M` chỉ điều khiển loại metadata của chính lớp con.

## 8. Đa hình, tính bất biến và wildcard khi kế thừa generic

Đừng nhầm **kế thừa lớp** với **quan hệ giữa các đối số kiểu**.

Ví dụ:

```java
StringBox text = new StringBox("Hello");

Box<String> a = text;  // ĐÚNG: StringBox extends Box<String>
// Box<Object> b = text; // SAI: Box<String> không phải Box<Object>
```

Dù `String` kế thừa `Object`, `Box<String>` **không** kế thừa `Box<Object>`. Đây là **tính bất biến (invariance)** của các tham số kiểu Java. Nếu cho phép chuyển `Box<String>` thành `Box<Object>`, một bên có thể chèn một `Object` không phải `String` vào cùng hộp, phá vỡ bảo đảm kiểu.

Khi cần một API làm việc với nhiều loại `Box`, dùng wildcard theo **cách sử dụng**:

```java
Box<String> strings = new StringBox("hello");

// Đọc giá trị là một CharSequence:
Box<? extends CharSequence> reader = strings;
CharSequence result = reader.get();
// reader.set("new"); // Không hợp lệ: không biết kiểu cụ thể bên trong

// Cho phép ghi String:
Box<? super String> writer = strings;
writer.set("updated");
Object received = writer.get(); // Chỉ bảo đảm kiểu Object khi đọc
```

| Khai báo | Cách nhìn dữ liệu | Thao tác an toàn tiêu biểu |
| --- | --- | --- |
| `Box<String>` | Biết chính xác kiểu `String` | Đọc và ghi `String` |
| `Box<? extends CharSequence>` | Chỉ biết kiểu bên trong là một subtype chưa xác định của `CharSequence` | Đọc như `CharSequence`; không ghi giá trị khác `null` |
| `Box<? super String>` | Chỉ biết kiểu bên trong là `String` hoặc một supertype của `String` | Ghi `String`; đọc như `Object` |
| `Box<?>` | Không biết kiểu đối số | Đọc như `Object`; không ghi giá trị khác `null` |

Đây là ứng dụng thực tế của nguyên tắc **PECS** (*Producer Extends, Consumer Super*): nếu đối tượng cung cấp dữ liệu để ta đọc, ưu tiên `? extends T`; nếu nhận dữ liệu để ta ghi, ưu tiên `? super T`. Đó là hướng dẫn cho API theo hành vi, không thay đổi quan hệ kế thừa được khai báo của lớp.

**Cẩn thận với wildcard:** `Box<? extends Number>` không nhất thiết là `Box<Number>`; nó có thể đại diện cho `Box<Integer>`, `Box<Double>`, v.v. Vì vậy thao tác ghi bị giới hạn để bảo vệ kiểu thực sự.

## 9. Ghi đè phương thức sau khi lớp cha được chuyên biệt hóa

Khi lớp con cố định `T = String`, chữ ký phương thức inherited được nhìn nhận theo kiểu đã thế; bạn có thể ghi đè bằng kiểu `String`:

```java
public class TrimmedTextBox extends Box<String> {
    public TrimmedTextBox(String text) {
        super(text);
    }

    @Override
    public String get() {
        return super.get().strip();
    }

    @Override
    public void set(String text) {
        super.set(text.strip());
    }
}
```

`String.strip()` xuất hiện từ Java 11. Với lớp này, trình biên dịch xác nhận `get(): String` và `set(String)` là ghi đè hợp lệ cho phương thức tương ứng của `Box<String>`. `@Override` giúp phát hiện lỗi nếu chữ ký không thực sự ghi đè.

**Vì sao chạy đúng dù Java dùng type erasure?** Sau khi biên dịch, phần lớn tham số generic được xóa về *erasure* (`Object` với `T` không có bound). Để giữ đa hình cho các phương thức đã chuyên biệt hóa, trình biên dịch có thể sinh **bridge methods** ở bytecode. Lập trình viên không cần tự viết bridge methods; việc cần làm là khai báo đúng generic và ghi đè đúng chữ ký.

Tránh tự thêm một phương thức nhận `Object` để “bắt” mọi giá trị trong lớp con của `Box<String>`; cách đó có thể gây xung đột chữ ký sau erasure và làm suy yếu hợp đồng kiểu.

## 10. Kế thừa generic và triển khai generic interface

Quy tắc truyền đối số kiểu áp dụng tương tự với `implements`. Lớp có thể kế thừa một lớp và triển khai một hay nhiều interface:

```java
import java.util.function.Supplier;

public class SuppliedBox<T> extends Box<T> implements Supplier<T> {
    public SuppliedBox(T value) {
        super(value);
    }
}
```

`Supplier<T>` là interface từ Java 8 có phương thức `T get()`. Phương thức `public T get()` kế thừa từ `Box<T>` đã đáp ứng hợp đồng đó, nên `SuppliedBox<T>` không cần viết lại `get()`:

```java
Supplier<String> supplier = new SuppliedBox<>("ready");
String value = supplier.get();

Box<String> asBox = new SuppliedBox<>("ready");
```

Một lưu ý về Java generics: **một lớp không thể trở thành subtype của cùng một generic interface với hai đối số kiểu khác nhau**, chẳng hạn vừa `Comparable<String>` vừa `Comparable<Integer>`. Ràng buộc này liên quan đến erasure và tính nhất quán của hệ kiểu.

## 11. Type erasure và những giới hạn cần hiểu

Generics Java cung cấp an toàn kiểu mạnh ở thời điểm biên dịch, nhưng đối số kiểu của một thể hiện generic thông thường không trở thành một lớp runtime riêng:

```java
TaggedBox<String> first = new TaggedBox<>("name", "Mai");
TaggedBox<Integer> second = new TaggedBox<>("age", 25);

boolean sameClass = first.getClass() == second.getClass(); // true
```

Điều này giải thích một số quy tắc:

| Điều muốn viết | Kết luận | Hướng thay thế |
| --- | --- | --- |
| `new Box<String>(...)` | Hợp lệ nếu constructor truy cập được, nhưng runtime không tạo một bản `Box` riêng cho `String` | Dùng API generic thông thường |
| `new T()` trong `class Child<T>` | Không hợp lệ: không biết constructor của `T` | Truyền factory, `Supplier<T>` hoặc `Class<T>` khi phù hợp |
| `value instanceof Box<String>` | Không hợp lệ: không kiểm tra được đối số kiểu cụ thể theo cách này | Kiểm tra `instanceof Box<?>` và xác thực dữ liệu theo hợp đồng |
| `static T cached;` trong `class Child<T>` | Không hợp lệ: trường static thuộc lớp, không gắn với một thể hiện tham số kiểu | Dùng trường instance hoặc thiết kế static với kiểu độc lập |
| `Box<int>` | Không hợp lệ: generic không nhận primitive | Dùng `Box<Integer>` |

Sự xóa kiểu **không** có nghĩa mọi khai báo generic biến mất hoàn toàn khỏi class file: các chữ ký generic khai báo trên lớp/phương thức có thể được giữ để reflection đọc. Tuy nhiên, `getClass()` của hai đối tượng `TaggedBox<String>` và `TaggedBox<Integer>` không cho biết tham số kiểu của từng thể hiện.

**Tránh raw type** (`Box box = ...`). Raw type có thể cho phép gọi `set` với giá trị sai loại rồi phát nổ ở điểm đọc hoặc ép kiểu về sau. Nếu không biết đối số kiểu, `Box<?>` thể hiện sự không chắc chắn một cách an toàn hơn.

## 12. Cách chọn thiết kế trong dự án thực tế

| Nhu cầu | Thiết kế nên cân nhắc | Lý do |
| --- | --- | --- |
| Cần tên và hành vi riêng cho hộp chuỗi | `class StringBox extends Box<String>` | Kiểu đã được cố định, có thể bổ sung hành vi đặc thù |
| Cần bổ sung metadata nhưng giữ mọi kiểu giá trị | `class TaggedBox<T> extends Box<T>` | Truyền tiếp loại dữ liệu cho lớp cha |
| Cần biểu diễn nhóm phần tử và giữ loại từng phần tử | `class Batch<E> extends Box<List<E>>` | Đối số kiểu lớp cha là một kiểu tổng hợp từ `E` |
| Chỉ cho phép kiểu số | `class NumericBox<N extends Number> extends Box<N>` | Giới hạn ở thời điểm biên dịch và dùng được phương thức của `Number` |
| Cần thêm một key có kiểu khác value | `class KeyedBox<K,V> extends Box<V>` | Chỉ truyền `V` lên lớp cha; `K` dùng tại lớp con |
| Muốn thêm một năng lực không thật sự là “một loại Box” | Dùng **composition**: giữ `Box<T>` làm trường | Tránh buộc quan hệ kế thừa khi hợp đồng “is-a” không phù hợp |

**Cách suy luận trước khi viết `extends`:**

1. Lớp cha là `Parent<P>`. `P` cần đại diện cho loại dữ liệu gì ở lớp con?
2. Nếu luôn là một kiểu: viết `extends Parent<ConcreteType>`.
3. Nếu phụ thuộc người sử dụng: khai báo `class Child<T> extends Parent<T>`.
4. Nếu cần biến đổi: viết `extends Parent<Container<T>>` hoặc một biểu thức kiểu hợp lệ khác.
5. Nếu lớp cha có bound, kiểm tra mọi tham số truyền vào đều thỏa bound.
6. Kiểm tra hợp đồng kế thừa có đúng hay không: liệu lớp con có thể được dùng như một `Parent<...>` mà không gây bất ngờ về hành vi?

**Không nên kế thừa chỉ để tái sử dụng vài dòng mã** khi mô hình quan hệ giữa hai lớp không rõ. Generic cho phép tái sử dụng kiểu; việc đặt quan hệ `extends` vẫn phải hợp lý theo thiết kế hướng đối tượng.

## 13. Ví dụ hoàn chỉnh có thể biên dịch và chạy

Lưu đoạn sau vào tệp `GenericInheritanceDemo.java` và chạy trên **Java 11+**. Tất cả lớp trong ví dụ dùng chung một bộ định nghĩa, nên không gặp xung đột tên với các đoạn minh họa bên trên.

```java
import java.util.List;

public class GenericInheritanceDemo {

    static class Box<T> {
        private T value;

        protected Box(T value) {
            this.value = value;
        }

        public T get() {
            return value;
        }

        public void set(T value) {
            this.value = value;
        }
    }

    // Cố định T của Box thành String.
    static final class StringBox extends Box<String> {
        StringBox(String value) {
            super(value);
        }

        int length() {
            return get().length();
        }
    }

    // Truyền tiếp E.
    static class TaggedBox<E> extends Box<E> {
        private final String tag;

        TaggedBox(String tag, E value) {
            super(value);
            this.tag = tag;
        }

        String tag() {
            return tag;
        }
    }

    // Biến đổi E thành List<E> khi truyền cho Box.
    static class Batch<E> extends Box<List<E>> {
        Batch(List<E> items) {
            super(List.copyOf(items));
        }
    }

    // Truyền tiếp kiểu có bound.
    static class NumericBox<N extends Number> extends Box<N> {
        NumericBox(N value) {
            super(value);
        }

        double asDouble() {
            return get().doubleValue();
        }
    }

    public static void main(String[] args) {
        StringBox title = new StringBox("Generics");
        Box<String> titleAsBox = title;
        System.out.println(titleAsBox.get());      // Generics
        System.out.println(title.length());         // 8

        TaggedBox<Integer> retries = new TaggedBox<>("retries", 3);
        retries.set(4);
        System.out.println(retries.tag() + "=" + retries.get()); // retries=4

        Batch<String> names = new Batch<>(List.of("An", "Bình"));
        Box<List<String>> asListBox = names;
        System.out.println(asListBox.get().size()); // 2

        NumericBox<Double> amount = new NumericBox<>(12.5);
        System.out.println(amount.asDouble());      // 12.5

        Box<? extends CharSequence> readable = title;
        CharSequence text = readable.get();
        System.out.println(text.length());          // 8
    }
}
```

Lệnh biên dịch/chạy từ thư mục chứa tệp:

```bash
javac GenericInheritanceDemo.java
java GenericInheritanceDemo
```

Kết quả dự kiến:

```text
Generics
8
retries=4
2
12.5
8
```

Ví dụ sử dụng `List.of` (Java 9) và `List.copyOf` (Java 10), nhưng toàn bộ **quy tắc kế thừa generic** được minh họa có từ Java 5 và vẫn hoạt động trong các JDK hiện đại.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Ví dụ | Cách sửa |
| --- | --- | --- |
| Dùng tham số kiểu chưa khai báo | `class Child extends Box<T>` | `class Child<T> extends Box<T>` hoặc cố định `Box<String>` |
| Quên truyền đối số kiểu | `class Child extends Box` | Chỉ định `Box<String>`, `Box<T>`, `Box<?>` tùy hợp đồng; không dựa vào raw type |
| Nhầm quan hệ kiểu | Gán `Box<String>` cho `Box<Object>` | Giữ cùng đối số kiểu hoặc dùng wildcard theo thao tác |
| Vi phạm bound | `class Child<T> extends NumericBox<T>` khi `T` không bị giới hạn | Viết `class Child<T extends Number> extends NumericBox<T>` |
| Cho rằng lớp con cố định vẫn còn `T` của lớp cha | Viết trường `T value` bên trong `StringBox` | Dùng `String` hoặc khai báo tham số kiểu mới nếu thật sự cần |
| Ghi đè theo kiểu đã erasure | Viết `set(Object)` nhằm thay `set(String)` | Ghi đè với `set(String)` và dùng `@Override` |
| Tin rằng runtime nhớ `T` của mỗi object generic | Kiểm tra `instanceof TaggedBox<String>` | Thiết kế kiểm tra dữ liệu dựa trên contract/factory/type token rõ ràng |
| Tạo lớp con không có ý nghĩa | `IntBox`, `LongBox` chỉ để gọi `get()` | Sử dụng `Box<Integer>`, `Box<Long>` trực tiếp nếu không có hành vi riêng |

## 15. Bài tập tự kiểm tra

**Bài 1 — Nhận diện kiểu thực sự.** Cho:

```java
class A<T> extends Box<List<T>> {
    A(List<T> value) {
        super(value);
    }
}

class B extends A<String> {
    B(List<String> value) {
        super(value);
    }
}
```

Hỏi: `B` có quan hệ kế thừa với `Box<String>` hay `Box<List<String>>`? `B.get()` trả về kiểu gì?

**Đáp án:** `B extends A<String> extends Box<List<String>>`; `get()` trả về `List<String>`, không phải `String`.

**Bài 2 — Sửa khai báo generic.** Hãy sửa lớp con này để chấp nhận mọi loại `Number` và vẫn truy cập được `doubleValue()`:

```java
// Sai:
class Metric<T> extends NumericBox<T> {
    Metric(T value) {
        super(value);
    }
}
```

**Đáp án:**

```java
class Metric<T extends Number> extends NumericBox<T> {
    Metric(T value) {
        super(value);
    }
}
```

**Bài 3 — Thiết kế API.** Bạn muốn một `Result<T>` generic và một lớp `TextResult` chuyên dụng; người dùng `TextResult` luôn nhận `String` khi gọi `get()`. Nên viết `class TextResult extends Result<String>` hay `class TextResult<T> extends Result<T>`?

**Đáp án:** Nếu chuyên dụng cho chuỗi, dùng `class TextResult extends Result<String>`. Chỉ dùng `<T>` và truyền tiếp khi lớp con cần cho phép người sử dụng chọn kiểu.

**Bài 4 — Wildcard.** Tại sao `Box<? extends Number> x` cho phép đọc một `Number` nhưng không cho `x.set(1)`?

**Đáp án:** `x` có thể đang trỏ tới `Box<Double>`, `Box<Long>`, v.v. Không biết kiểu cụ thể, nên việc thêm `Integer` không an toàn; đọc như `Number` thì an toàn do tất cả kiểu hợp lệ đều kế thừa `Number`.

## Tài liệu tham khảo chuẩn

- [Oracle Java Tutorials — Generics: Inheritance and Subtypes](https://docs.oracle.com/javase/tutorial/java/generics/inheritance.html): quan hệ giữa các thể hiện của lớp generic và lớp con.
- [Oracle Java Tutorials — Bounded Type Parameters](https://docs.oracle.com/javase/tutorial/java/generics/bounded.html): khai báo và áp dụng giới hạn kiểu.
- [Java Language Specification — Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): hợp đồng ngôn ngữ của kiểu có đối số generic.
- [Java Language Specification — Type Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): cách khai báo tham số kiểu và bound.
- [Java Language Specification — Erasure of a Type](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): ý nghĩa của type erasure.

**Ghi nhớ:** `extends Parent<ConcreteType>` **cố định** đối số kiểu; `class Child<T> extends Parent<T>` **truyền tiếp** đối số kiểu; `extends Parent<List<T>>` **biến đổi** tham số kiểu trước khi truyền cho lớp cha. Ba cách đều được kiểm tra kiểu tại thời điểm biên dịch và là công cụ nền tảng để xây dựng API generic trong Java hiện đại.
