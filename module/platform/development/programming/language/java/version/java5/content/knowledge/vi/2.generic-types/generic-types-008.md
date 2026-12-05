# Phạm vi tham số kiểu và giới hạn trong ngữ cảnh static

> **Chương:** Kiểu generic  
> **Bối cảnh:** Java 5 đưa generics vào ngôn ngữ. Việc xác định đúng phạm vi sử dụng tham số kiểu (`T`, `E`, `K`, `V`, ...) là kiến thức nền tảng vẫn cần khi viết Java hiện đại, đặc biệt khi kết hợp lớp generic, phương thức generic, lớp lồng nhau và thành phần `static`.

## 1. Tham số kiểu là gì và “phạm vi” nghĩa là gì?

Xét một lớp generic:

```java
public class Box<T> {
    private final T value;

    public Box(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }
}
```

- `T` trong `class Box<T>` là **tham số kiểu** (*type parameter*) do lớp khai báo.
- `String` trong `Box<String>` là **đối số kiểu** (*type argument*) được truyền tại vị trí sử dụng.
- `T` có thể xuất hiện ở các thành phần gắn với một thể hiện `Box<T>`: trường `value`, tham số constructor, kiểu trả về của `get()` và phương thức thể hiện.
- Khi viết `Box<String> box = new Box<String>("hi")`, trình biên dịch kiểm tra `value` và `get()` theo kiểu `String`. Generics cung cấp **kiểm tra kiểu tại thời điểm biên dịch**, không tạo thêm một lớp runtime riêng cho mỗi `T`.

Một tham số kiểu chỉ được dùng ở những vị trí mà khai báo của nó có hiệu lực **và** ngữ cảnh Java cho phép tham chiếu đến tham số đó. Hai câu hỏi cần tách bạch:

1. **Ai khai báo tham số kiểu?** Lớp, interface, phương thức hay constructor?
2. **Đang ở ngữ cảnh nào?** Thành phần thể hiện, `static`, lớp trong không `static` hay lớp lồng nhau `static`?

Đây là lý do cùng tên `T` có thể dùng được trong `public T get()` nhưng không dùng được trong `public static T create()` nếu `T` chỉ do lớp bên ngoài khai báo.

## 2. Phạm vi tham số kiểu do lớp hoặc interface khai báo

Trong `Repository<T>` sau, `T` thuộc về lớp generic và có thể dùng ở các vị trí phụ thuộc vào kiểu thể hiện của lớp:

```java
interface Repository<T> {
    void save(T item);
    T findById(String id);
}

final class MemoryRepository<T> implements Repository<T> {
    private T current;

    public void save(T item) {
        current = item;
    }

    public T findById(String id) {
        return current;
    }
}
```

Khi sử dụng `Repository<String>`, hai phương thức làm việc với `String`; với `Repository<Integer>`, chúng làm việc với `Integer`. Việc một interface generic được triển khai bằng lớp generic không làm `T` trở thành biến toàn cục: mỗi khai báo định nghĩa phạm vi tham số kiểu riêng.

Một lớp có thể khai báo nhiều tham số:

```java
final class Entry<K, V> {
    private final K key;
    private final V value;

    Entry(K key, V value) {
        this.key = key;
        this.value = value;
    }

    K key() { return key; }
    V value() { return value; }
}
```

Tên tham số kiểu chỉ là định danh trong mã nguồn. `T` không phải từ khóa đặc biệt và không đại diện cho một lớp runtime cụ thể. Quy ước thường gặp: `T` (type), `E` (element), `K` (key), `V` (value), `R` (result).

### Các vị trí điển hình của `T` ở lớp generic

| Vị trí | Có thể dùng `T` của `class Box<T>`? | Ví dụ |
|---|---:|---|
| Trường thể hiện | Có | `private T value;` |
| Constructor của lớp | Có | `Box(T value)` |
| Kiểu trả về/tham số của phương thức thể hiện | Có | `T get()`, `void set(T value)` |
| Kiểu generic dùng trong trường/phương thức thể hiện | Có | `List<T> values;` |
| Phương thức `static` | **Không** | `static T get()` sai |
| Trường `static` | **Không** | `static T current;` sai |
| Khối khởi tạo `static` | **Không** | Không thể dùng `T` của lớp trong khối này |
| Lớp lồng nhau `static` | **Không** | Lớp lồng `static` phải khai báo tham số riêng nếu cần |
| Lớp bên trong không `static` | Có | `class Reader { T read() { ... } }` |

Về mặt quy tắc ngôn ngữ, tham số kiểu của lớp có phạm vi theo khai báo lớp, nhưng **Java cấm tham chiếu đến tham số kiểu của lớp bên ngoài trong ngữ cảnh `static`**. Nói “`T` không còn trong phạm vi” là cách nói tắt dễ hiểu nhưng chưa hoàn toàn chính xác: cần phân biệt *phạm vi khai báo* với *hạn chế sử dụng ở static context*.

## 3. Vì sao `static` không thể dùng trực tiếp `T` của lớp?

`static` là thành phần thuộc về **lớp**, không thuộc về một đối tượng cụ thể. Trong khi đó, đối số kiểu như `String` hay `Integer` được sử dụng để kiểm tra kiểu của từng biểu thức và thể hiện generic tại thời điểm biên dịch.

Nếu có:

```java
Box<String> words = new Box<String>("hello");
Box<Integer> count = new Box<Integer>(10);
```

cả hai đối tượng đều thuộc cùng một lớp runtime `Box`. Generics của Java phần lớn dựa trên **type erasure** (xóa thông tin tham số kiểu khỏi dạng runtime tương ứng). Không tồn tại hai ô `static` độc lập dành riêng cho `Box<String>` và `Box<Integer>`.

Đoạn dưới đây **không biên dịch**:

```java
class Box<T> {
    static T lastValue;         // Sai: dùng T của lớp ở trường static

    static T identity(T value) { // Sai: cả kiểu trả về và tham số
        return value;
    }
}
```

Giả sử `static T lastValue` được phép, biểu thức `Box<String>.lastValue` và `Box<Integer>.lastValue` sẽ hướng tới cùng một trường của lớp, trong khi người viết mong đợi hai kiểu bất đồng. Quy tắc cấm dùng `T` của lớp ở đây giúp duy trì tính nhất quán và an toàn kiểu.

**Điểm phân biệt:** Java không cấm *mọi* thành phần `static` trong lớp generic. Nó chỉ cấm dùng **tham số kiểu do lớp bao ngoài khai báo** trong ngữ cảnh `static`. Trường `static int count` và phương thức `static void reset()` hoàn toàn hợp lệ.

## 4. Phương thức static vẫn có thể là phương thức generic

Giải pháp cho phương thức cần kiểu tham số là **khai báo tham số kiểu ngay trên phương thức**, đặt `<U>` trước kiểu trả về:

```java
final class Box<T> {
    private final T value;

    private Box(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }

    public static <U> Box<U> of(U value) {
        return new Box<U>(value);
    }

    public static <U> U echo(U value) {
        return value;
    }
}
```

Ở đây:

- `T` được khai báo bởi `Box<T>`, dùng bởi constructor và `get()`.
- `U` được khai báo **riêng** bởi mỗi phương thức `static`. `U` không phụ thuộc vào `T` của lớp bao ngoài.
- `<U>` phải đứng trước **kiểu trả về**. `public static Box<U> of(U value)` là sai vì `U` chưa được khai báo.
- Trình biên dịch thường suy luận `U` từ đối số truyền vào hoặc ngữ cảnh lời gọi.

```java
Box<String> a = Box.of("Java");
Box<Integer> b = Box.of(Integer.valueOf(5));

String text = Box.echo("ok");
Integer number = Box.<Integer>echo(Integer.valueOf(7));
```

`Box.<Integer>echo(...)` cho thấy cú pháp truyền **đối số kiểu cho phương thức** một cách tường minh. Trong đa số lời gọi, suy luận kiểu khiến không cần viết phần này.

### Bounded type parameter trong phương thức static

Phương thức `static` cũng có thể tự đặt giới hạn cho tham số kiểu:

```java
public static <U extends Number> double twice(U value) {
    return value.doubleValue() * 2.0;
}
```

`U extends Number` cho phép gọi `doubleValue()` trên `U`. Đây là ràng buộc **của phương thức**, không cần lớp chứa phương thức là generic. Cú pháp `extends` cũng được dùng với interface bound (ví dụ `<U extends Comparable<U>>`).

Đừng nhầm hai khai báo sau:

```java
class Holder<T> {
    T instanceValue(T input) {       // T của lớp
        return input;
    }

    static <U> U staticValue(U input) { // U của phương thức
        return input;
    }
}
```

Đôi khi mã viết `static <T> T staticValue(T input)`; điều này **hợp lệ**, nhưng `T` của phương thức là một tham số kiểu *khác*, che khuất `T` của lớp. Dùng tên `U` hoặc `R` trong trường hợp này thường dễ đọc hơn.

## 5. Phương thức generic, constructor generic và sự khác nhau về phạm vi

Không chỉ phương thức `static` mới có tham số kiểu riêng. Phương thức thể hiện có thể khai báo một tham số kiểu độc lập với tham số kiểu của lớp:

```java
class Pair<A, B> {
    private final A first;
    private final B second;

    Pair(A first, B second) {
        this.first = first;
        this.second = second;
    }

    A first() { return first; }
    B second() { return second; }
}

class Holder<T> {
    private final T value;

    Holder(T value) {
        this.value = value;
    }

    <U> Pair<T, U> attach(U other) {
        return new Pair<T, U>(value, other);
    }
}
```

Với `Holder<String> h = new Holder<String>("id")`, lời gọi `h.attach(123)` trả về `Pair<String, Integer>`. `T` gắn với thể hiện `Holder<String>`; `U` do phương thức `attach` khai báo và được suy luận tại lời gọi.

Constructor cũng có thể khai báo tham số kiểu **riêng**, đặt trước tên constructor:

```java
class TaggedValue<T> {
    private final T value;

    <U extends CharSequence> TaggedValue(T value, U label) {
        this.value = value;
        System.out.println("Độ dài nhãn: " + label.length());
    }

    T get() { return value; }
}

TaggedValue<Integer> x =
        new TaggedValue<Integer>(42, new StringBuilder("mã"));
```

`U` chỉ thuộc constructor ở đây. Một constructor generic không khiến cả lớp trở thành generic nếu lớp chưa khai báo tham số kiểu. Ngược lại, `<U>` trên constructor không thay thế `T` của lớp.

**Quy tắc nhận diện nhanh:** tìm cặp dấu `<...>` ngay sau tên lớp/interface, hoặc ngay trước kiểu trả về của phương thức, hoặc ngay trước tên constructor. Vị trí khai báo cho biết tham số kiểu thuộc về ai.

## 6. Lớp lồng nhau: `static nested class` và `inner class`

Một nhầm lẫn phổ biến là tưởng mọi lớp đặt bên trong `Outer<T>` đều dùng được `T`. Điều đó phụ thuộc vào loại lớp lồng nhau.

```java
class Outer<T> {
    private final T item;

    Outer(T item) {
        this.item = item;
    }

    // Inner class: gắn với thể hiện Outer<T>.
    class Reader {
        T read() {
            return item; // Hợp lệ: tham chiếu T của Outer<T>
        }
    }

    // Static nested class: không mang theo một Outer<T> cụ thể.
    static class Holder<U> {
        private final U item;

        Holder(U item) {
            this.item = item;
        }

        U read() {
            return item;
        }

        // T readOuter() { ... } // Sai: T thuộc Outer<T>
    }
}
```

Cách sử dụng:

```java
Outer<String> outer = new Outer<String>("abc");
Outer<String>.Reader reader = outer.new Reader();

Outer.Holder<Integer> holder =
        new Outer.Holder<Integer>(10);

System.out.println(reader.read()); // abc
System.out.println(holder.read()); // 10
```

- `Outer<String>.Reader` là kiểu của inner class gắn với `Outer<String>`; một thể hiện `Reader` được tạo từ một đối tượng `outer` cụ thể.
- `Outer.Holder<Integer>` là lớp lồng nhau `static` với tham số `U` do **chính `Holder`** khai báo. Không viết `Outer<String>.Holder<Integer>`: lớp `static` không sử dụng đối số kiểu của lớp ngoài.
- Khi mã trong `static nested class` cần giá trị kiểu `T` của bên ngoài, hãy **khai báo kiểu riêng** hoặc **nhận đối tượng/dữ liệu qua tham số**, thay vì giả định có sẵn một `Outer<T>`.

Hai kiểu lớp lồng nhau này vẫn là lựa chọn thiết kế thông dụng trong Java hiện đại: inner class khi thực sự cần ngữ cảnh của thể hiện bên ngoài; static nested class khi muốn đóng gói một kiểu phụ trợ không phụ thuộc thể hiện đó.

## 7. Ví dụ hoàn chỉnh: một lớp generic có thành phần instance và static

Lưu mã sau trong tệp `GenericScopeDemo.java`. Ví dụ dùng các tính năng có từ Java 5 và tiếp tục hoạt động với JDK hiện đại.

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class GenericScopeDemo<T> {
    // static: một bộ đếm chung cho mọi GenericScopeDemo<...>.
    private static final AtomicInteger CREATED = new AtomicInteger();

    // instance: kiểu T do từng đối số kiểu của lớp xác định.
    private final T value;

    private GenericScopeDemo(T value) {
        this.value = value;
        CREATED.incrementAndGet();
    }

    public T get() {
        return value;
    }

    // Phương thức instance dùng cả T của lớp và U riêng của phương thức.
    public <U> Pair<T, U> attach(U extra) {
        return new Pair<T, U>(value, extra);
    }

    // Phương thức static khai báo U riêng; không dùng T của lớp.
    public static <U> GenericScopeDemo<U> of(U value) {
        return new GenericScopeDemo<U>(value);
    }

    public static int createdCount() {
        return CREATED.get();
    }

    // Inner class sử dụng T của GenericScopeDemo<T>.
    public class Reader {
        public T read() {
            return value;
        }
    }

    // Static nested class khai báo U riêng.
    public static final class Label<U> {
        private final U data;

        public Label(U data) {
            this.data = data;
        }

        public U get() {
            return data;
        }
    }

    // Static nested class khác, có hai tham số kiểu riêng.
    public static final class Pair<A, B> {
        private final A first;
        private final B second;

        private Pair(A first, B second) {
            this.first = first;
            this.second = second;
        }

        public A first() { return first; }
        public B second() { return second; }
    }

    public static void main(String[] args) {
        GenericScopeDemo<String> text = GenericScopeDemo.of("hello");
        GenericScopeDemo<Integer> count =
                GenericScopeDemo.of(Integer.valueOf(42));

        GenericScopeDemo<String>.Reader reader = text.new Reader();
        Pair<String, Integer> pair =
                text.attach(Integer.valueOf(7));
        Label<Boolean> label = new Label<Boolean>(Boolean.TRUE);

        System.out.println("reader = " + reader.read());
        System.out.println("count = " + count.get());
        System.out.println("pair = " + pair.first() + " / " + pair.second());
        System.out.println("label = " + label.get());
        System.out.println("created = " + createdCount());
        System.out.println(
                "same class = " + text.getClass().equals(count.getClass()));
    }
}
```

Kết quả mong đợi:

```text
reader = hello
count = 42
pair = hello / 7
label = true
created = 2
same class = true
```

Đọc kết quả theo ba lớp ý nghĩa:

1. **Kiểu ở compile time:** `Reader.read()` trả `String` vì `text` có kiểu `GenericScopeDemo<String>`; `attach(...)` kết hợp `T = String` và `U = Integer`.
2. **Thành phần static dùng chung:** cả hai lần tạo đối tượng cùng tăng `CREATED`. `AtomicInteger` ở đây giúp phép tăng bộ đếm an toàn khi nhiều luồng cùng tạo đối tượng; bản thân `static` không tự làm cho truy cập đồng thời an toàn.
3. **Kiểu ở runtime:** hai thể hiện có `getClass()` bằng nhau vì cùng một lớp runtime, dù tham số kiểu dùng tại compile time khác nhau.

Ví dụ này không cần dùng raw type `GenericScopeDemo` và không cần ép kiểu không kiểm soát. Đó là cách tổ chức nên ưu tiên trong mã Java hiện đại.

## 8. Các giới hạn khác liên quan đến `T` và type erasure

Không nên quy mọi lỗi với `T` về `static`. Một số giới hạn xảy ra **ngay cả trong phương thức thể hiện**, do kiểu generic không luôn tồn tại dưới dạng kiểu có thể kiểm tra đầy đủ lúc chạy.

| Biểu thức | Hợp lệ? | Nguyên nhân/cách thay thế |
|---|---:|---|
| `static T cached;` trong `class Box<T>` | Không | `T` của lớp không được dùng trong static context |
| `static <U> U copy(U value)` | Có | `U` được khai báo bởi chính phương thức |
| `static List<?> values;` | Có | Dùng wildcard, không tham chiếu `T` của lớp; cần quản lý trạng thái chia sẻ cẩn thận |
| `new T()` | Không | Không thể khởi tạo trực tiếp đối tượng từ type variable |
| `T.class` | Không | Không tồn tại class literal dành cho type variable |
| `new T[10]` | Không | Không được tạo mảng trực tiếp có component type là type variable |
| `value instanceof T` | Không | `T` không phải kiểu có thể kiểm tra bằng `instanceof` sau type erasure |
| `value instanceof List<String>` | Không | `List<String>` không phải kiểu reifiable; thường kiểm tra `instanceof List<?>` |
| `Class<T> type` làm trường **instance** | Có | Có thể nhận `String.class`, `Integer.class` từ bên ngoài và lưu type token |
| `Box.class` | Có | Đây là class literal của `Box` dạng runtime chung, không chứa đối số kiểu |

Ví dụ lưu `Class<T>` để kiểm tra kiểu runtime trong những trường hợp cần thiết:

```java
final class TypedValue<T> {
    private final Class<T> type;
    private final T value;

    TypedValue(Class<T> type, T value) {
        this.type = type;
        this.value = value;
    }

    T cast(Object candidate) {
        return type.cast(candidate);
    }

    T get() {
        return value;
    }
}

TypedValue<String> v =
        new TypedValue<String>(String.class, "Java");

String result = v.cast("hello"); // Hợp lệ lúc chạy
// v.cast(123);                 // ClassCastException lúc chạy
```

`Class<T>` là *type token* của một lớp có thể biểu diễn bằng `Class`. Nó không tự bảo toàn mọi thông tin generic lồng nhau: chẳng hạn không có class literal `List<String>.class` để phân biệt chính xác với `List<Integer>` khi chạy.

Phân biệt thêm một giới hạn liên quan nhưng khác nguồn gốc: kiểu tham số hóa có thể được ghi trong metadata của **khai báo** (chẳng hạn trường `List<String>`) và đôi khi đọc được qua reflection, trong khi đối tượng `new ArrayList<String>()` và `new ArrayList<Integer>()` dùng cùng lớp runtime. Bởi vậy không thể suy ra đầy đủ đối số kiểu của mọi đối tượng chỉ từ `getClass()`.

## 9. Lỗi thường gặp và cách sửa

### Lỗi 1 — Tưởng `static` tự động dùng được `T` của lớp

```java
class Cache<T> {
    // static T latest;       // Lỗi biên dịch
    // static T lookup() {    // Lỗi biên dịch
    //     return latest;
    // }
}
```

**Cách sửa:** Nếu dữ liệu gắn với một `Cache<T>` cụ thể, dùng trường và phương thức **instance**. Nếu cần tiện ích `static` dùng cho mọi kiểu, cho phương thức tự khai báo `<U>`. Nếu cần trạng thái dùng chung, thiết kế kiểu dữ liệu của trạng thái đó độc lập với `T` của lớp và cân nhắc tính an toàn đồng thời.

### Lỗi 2 — Đặt `<U>` sai chỗ

```java
class Util {
    // static U first(U value) { return value; } // Sai
    static <U> U first(U value) { return value; } // Đúng
}
```

**Cách sửa:** Phần khai báo tham số kiểu của phương thức phải nằm **trước kiểu trả về**. `<U>` không phải kiểu trả về mà là bộ khai báo tham số kiểu.

### Lỗi 3 — Cho rằng phương thức static generic dùng cùng `T` với lớp

```java
class Container<T> {
    static <T> T echo(T value) {
        return value;
    }
}
```

Đoạn này **biên dịch được**. Tuy nhiên `T` trong `echo` là kiểu riêng của phương thức; nó **che khuất tên `T`** của lớp. Ví dụ, `Container.echo(123)` có thể trả về `Integer` dù ta cũng đang sử dụng các đối tượng `Container<String>` ở nơi khác. Nên đổi tên tham số kiểu của phương thức thành `U` hoặc `R` để ý nghĩa rõ hơn.

### Lỗi 4 — Tưởng mỗi đối số kiểu có một static field riêng

```java
class Counter<T> {
    static int total = 0;
}

// Counter<String> và Counter<Integer> đều chia sẻ Counter.total.
```

**Cách sửa:** Nếu cần bộ đếm riêng theo từng loại nghiệp vụ, thiết kế bảng ánh xạ hoặc đối tượng quản lý phù hợp; đừng dựa vào `Counter<String>` và `Counter<Integer>` để có vùng nhớ `static` riêng. Việc đặt đối số kiểu khi sử dụng lớp không nhân bản lớp runtime.

### Lỗi 5 — Nhầm inner class với static nested class

```java
class Outer<T> {
    class Inner {
        T get(T value) { return value; } // Hợp lệ
    }

    static class Nested<U> {
        U get(U value) { return value; } // Hợp lệ
        // T bad(T value) { return value; } // Không hợp lệ
    }
}
```

**Cách sửa:** Nếu lớp lồng `static` cần generic type riêng, khai báo nó trên chính lớp đó; nếu cần ngữ cảnh thể hiện của lớp ngoài, xét inner class không `static`.

## 10. Hướng dẫn thiết kế khi dùng Java hiện đại

- **Ưu tiên instance state cho dữ liệu gắn với `T`.** Nếu một giá trị phải luôn là `T` của từng `Box<T>`, trường của đối tượng là lựa chọn trực tiếp.
- **Ưu tiên static generic factory cho việc tạo đối tượng.** Mẫu `static <U> Box<U> of(U value)` giúp mã gọi ngắn hơn mà vẫn có kiểm tra kiểu và suy luận kiểu.
- **Giữ tiện ích static độc lập với tham số kiểu của lớp.** Nếu một thuật toán không cần trạng thái của thể hiện, khai báo các tham số kiểu trên chính phương thức hoặc chuyển nó sang một lớp tiện ích phù hợp.
- **Chọn static nested class khi kiểu lồng không cần đối tượng ngoài.** Nó có thể có tham số kiểu riêng và tránh sự phụ thuộc không cần thiết vào thể hiện bên ngoài.
- **Không dùng raw type hoặc ép kiểu unchecked để vượt qua giới hạn static.** Những cách đó bỏ qua lợi ích kiểm tra kiểu của generics và dễ dẫn đến lỗi `ClassCastException` ở nơi khác.
- **Phân biệt an toàn kiểu và an toàn luồng.** Generics giúp trình biên dịch kiểm tra kiểu; `static` tạo trạng thái chia sẻ; nếu nhiều luồng cùng cập nhật trạng thái, vẫn cần thiết kế đồng bộ thích hợp, chẳng hạn `AtomicInteger` cho bộ đếm.

Dù ví dụ dùng cú pháp Java 5 để thể hiện nền tảng gốc, các nguyên tắc về phạm vi và `static` vẫn áp dụng trên các JDK hiện đại. Những cú pháp bổ sung ở phiên bản sau, như toán tử kim cương `<>` và `var`, có thể làm code ngắn hơn nhưng **không thay đổi** nguyên tắc rằng `static` không được tham chiếu trực tiếp tới tham số kiểu của lớp bao ngoài.

## 11. Bài tập thực hành và gợi ý kiểm tra

**Bài 1 — Sửa lỗi static.** Cho đoạn mã:

```java
class Response<T> {
    private final T body;

    Response(T body) { this.body = body; }

    static Response<T> wrap(T body) {
        return new Response<T>(body);
    }
}
```

Hãy sửa `wrap` để có thể gọi `Response.wrap("ok")` và `Response.wrap(200)` mà không dùng raw type. **Gợi ý:** khai báo tham số kiểu riêng ở trước kiểu trả về.

**Bài 2 — Xác định từng `T` thuộc về ai.**

```java
class Sample<T> {
    T instance(T input) { return input; }
    static <T> T echo(T input) { return input; }
    <U> U convert(U input) { return input; }
}
```

Hãy xác định `T` trong `instance` và `T` trong `echo` có cùng nghĩa hay không. Sau đó thử đổi tên `T` trong `echo` thành `R` mà không thay đổi cách hoạt động.

**Bài 3 — Phân biệt hai lớp lồng nhau.** Tạo `Store<T>` có inner class `Reader` trả về `T`, và static nested class `Record<U>` chứa `U`. Viết các khai báo kiểu chính xác để đọc `String` từ `Store<String>.Reader` và `Integer` từ `Store.Record<Integer>`.

**Bài 4 — Kiểm chứng trạng thái static chia sẻ.** Dùng `GenericScopeDemo<String>` và `GenericScopeDemo<Integer>` ở mục 7. Tạo thêm một thể hiện `GenericScopeDemo<Boolean>` rồi giải thích vì sao `createdCount()` tăng lên 3 và vì sao không có bộ đếm khác cho từng đối số kiểu.

**Đáp án tham khảo cho bài 1:**

```java
class Response<T> {
    private final T body;

    Response(T body) { this.body = body; }

    static <U> Response<U> wrap(U body) {
        return new Response<U>(body);
    }
}
```

Ở lời gọi `Response.wrap("ok")`, `U` được suy luận là `String`; ở `Response.wrap(200)`, `U` được suy luận là `Integer` nhờ autoboxing. Cách sửa đúng là đưa tham số kiểu vào phương thức `static`, không cần thay đổi kiểu `T` của từng `Response<T>`.

### Ghi nhớ

**Tham số kiểu thuộc về nơi nó được khai báo.** `T` của lớp generic phục vụ các thành phần gắn với thể hiện; thành phần `static` không thể dùng trực tiếp `T` đó. Khi thành phần `static` cần tính generic, nó khai báo tham số kiểu **riêng**, chẳng hạn `static <U> U identity(U value)`. Với lớp lồng nhau, inner class có thể sử dụng kiểu của thể hiện bao ngoài, còn static nested class phải dùng các tham số kiểu của chính mình.

### Tài liệu tham khảo

- [Java Language Specification — Type Parameters (mục 8.1.2)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.2): phạm vi và ràng buộc tham số kiểu của lớp.
- [Java Language Specification — Generic Methods (mục 8.4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): cú pháp và phạm vi tham số kiểu của phương thức.
- [Java Language Specification — Nested Classes (mục 8.5)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.5): các loại lớp thành viên và ngữ cảnh static.
- [`Class<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html) và [`AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): type token và bộ đếm an toàn đồng thời.
