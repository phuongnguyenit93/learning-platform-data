# Các phép ép kiểu được trình biên dịch chèn vào

> **Chương:** Xóa kiểu (*type erasure*)  
> **Phạm vi:** Cơ chế Java chuyển mã generic thành bytecode, những vị trí trình biên dịch bổ sung phép kiểm tra/chuyển kiểu, và cách nhận diện lỗi `ClassCastException` phát sinh từ dữ liệu không an toàn kiểu.

Java 5 đưa **generics** vào ngôn ngữ và chọn cơ chế **type erasure** để duy trì khả năng tương thích với mã và thư viện có trước đó. Cơ chế này vẫn là nền tảng của generics trong Java hiện đại. Một hệ quả quan trọng: khi mã nguồn sử dụng `List<String>` hoặc `Box<T>`, trình biên dịch có thể **tự chèn phép ép kiểu** vào bytecode ở nơi cần lấy một giá trị có kiểu cụ thể hơn kiểu sau khi xóa.

Hiểu điều này giúp giải thích câu hỏi thường gặp: *Tại sao một danh sách khai báo là List<String> vẫn có thể ném ClassCastException khi gọi get()?* Lý do không phải JVM luôn kiểm tra từng phần tử ngay lúc được thêm vào một collection generic; kiểm tra kiểu tại runtime thường xuất hiện **khi giá trị được dùng dưới một kiểu cụ thể**. Bài học chỉ sử dụng những kiến thức vẫn áp dụng cho Java hiện đại.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích type erasure biến tham số kiểu `T` thành kiểu gì và vì sao cần chèn cast.
2. Đọc các ví dụ với `Box<T>`, `List<String>`, `Map<K,V>` để xác định nơi bytecode thường có lệnh `checkcast`.
3. Phân biệt kiểm tra kiểu của **trình biên dịch**, kiểm tra `checkcast` của **JVM**, và việc kiểu generic **không được reify đầy đủ** ở runtime.
4. Dự đoán vì sao `ClassCastException` có thể xuất hiện ở nơi đọc dữ liệu, dù dữ liệu sai đã được đưa vào từ trước.
5. Phân biệt cast được chèn ở **lời gọi phương thức generic** với cast trong **bridge method** do trình biên dịch tạo để bảo toàn overriding.
6. Tránh raw types, unchecked casts và các thiết kế khiến giả định về kiểu bị phá vỡ.

## 2. Xóa kiểu và phép ép kiểu bổ sung liên quan thế nào?

Xét lớp generic đơn giản:

```java
final class Box<T> {
    private T value;

    void set(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

Trong mã nguồn, `T` biểu thị một tham số kiểu. Nếu lớp được sử dụng dưới dạng `Box<String>`, trình biên dịch hiểu rằng:

- `set(...)` phải nhận một đối số tương thích với `String`.
- `get()` có **kiểu kết quả ở mức mã nguồn** là `String`.
- Một phép gán sai kiểu, chẳng hạn `box.set(123)`, bị từ chối **ngay khi biên dịch**.

Sau type erasure, kiểu không có bound như `T` được thay bằng `Object` tại những chỗ thích hợp. Có thể hình dung một phần dạng mã sau khi xóa như sau (**mô hình giải thích, không phải mã nguồn Java chính xác do javac xuất ra**):

```java
final class Box {
    private Object value;

    void set(Object value) {
        this.value = value;
    }

    Object get() {
        return value;
    }
}
```

Khi gọi `Box<String>.get()`, mã nguồn mong đợi `String`, trong khi chữ ký phương thức ở bytecode trả về `Object`. Để bảo đảm cách sử dụng có kiểu rõ ràng, trình biên dịch có thể thêm phép kiểm tra kiểu runtime tương đương `(String) box.get()`.

### Bảng erasure thường gặp

| Dạng khai báo trong mã nguồn | Kiểu sau erasure | Ý nghĩa khi lấy giá trị |
| --- | --- | --- |
| `T` trong `<T>` | `Object` | Có thể cần cast từ `Object` sang kiểu cụ thể |
| `T` trong `<T extends Number>` | `Number` | Có thể cần cast từ `Number` sang `Integer`, `Double`... |
| `T` trong `<T extends CharSequence & Comparable<T>>` | `CharSequence` | Bound đầu tiên xác định erasure của `T` |
| `List<String>` | `List` | Mỗi phần tử đọc qua `get()` được trả ở mức bytecode như `Object` |
| `Map<String, List<Integer>>` | `Map` | Việc đọc giá trị và phần tử trong danh sách có thể cần cast ở nhiều tầng |
| `T[]` với `T` không bound | `Object[]` | Mảng có kiểm tra kiểu runtime riêng, nên cần lưu ý cast của mảng |

Với type parameter có **nhiều bound**, erasure dùng bound đầu tiên; nếu cần sử dụng thành viên của các bound khác, trình biên dịch có thể phải thêm các chuyển kiểu thích hợp. Erasure không có nghĩa là toàn bộ kiểm tra kiểu bị loại bỏ: phần lớn lỗi sai kiểu được phát hiện trước khi chạy, và những kiểm tra runtime cần thiết vẫn được giữ lại.

## 3. Ví dụ cốt lõi: `Box<String>` và lệnh `checkcast`

Tạo tệp `ErasureCastDemo.java`:

```java
public class ErasureCastDemo {
    static final class Box<T> {
        private T value;

        void set(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    public static void main(String[] args) {
        Box<String> box = new Box<>();
        box.set("Java");

        String text = box.get();
        System.out.println(text.toUpperCase()); // JAVA
    }
}
```

```bash
javac ErasureCastDemo.java
javap -c -p ErasureCastDemo
```

`javap` là công cụ đi kèm JDK, dùng để xem bytecode. Trong phần bytecode của `main`, quanh biểu thức `String text = box.get()`, bạn thường thấy một chuỗi lệnh về ý tưởng như sau (đã lược bỏ chỉ số constant pool và tên lớp lồng):

```text
invokevirtual Box.get:()Ljava/lang/Object;
checkcast java/lang/String
astore ...
```

Trong đó:

- `invokevirtual ... get:()Ljava/lang/Object;` gọi một phương thức có kiểu trả về ở bytecode là `Object`.
- `checkcast java/lang/String` kiểm tra tham chiếu đang có tương thích với `String` hay không; nếu không tương thích thì JVM ném `ClassCastException`.
- `astore` lưu tham chiếu vào biến cục bộ.

**Điểm quan trọng:** Trong mã nguồn ban đầu, người lập trình **không viết** `(String)`. Phép kiểm tra được javac thêm vào khi biên dịch để sử dụng kết quả đã bị xóa kiểu dưới kiểu `String`. Chính sách tối ưu của trình biên dịch hoặc JIT có thể thay đổi cách thực thi thực tế; minh họa bytecode là cách hiểu cơ chế, không phải lời hứa mọi biểu thức generic đều sinh đúng một `checkcast`.

### 3.1. Khi nào không cần thêm cast?

Nếu chỉ giữ kết quả ở kiểu `Object`, không cần thu hẹp kiểu:

```java
Box<String> box = new Box<>();
box.set("Java");

Object value = box.get();  // Object đã phù hợp với kiểu trả về sau erasure
String text = box.get();  // Cần sử dụng dưới kiểu String
```

Đoạn này giả định lớp `Box<T>` ở mục trước đã có trong cùng phạm vi. Việc **không cần** cast với `Object` chứng minh rằng không phải cứ gọi phương thức generic là trình biên dịch luôn tạo một lệnh `checkcast`.

## 4. Đọc phần tử từ `List<String>` và `Map<K,V>`

Đây là trường hợp gặp hằng ngày trong các API collections hiện đại.

### 4.1. Một tầng: `List<String>`

```java
import java.util.ArrayList;
import java.util.List;

public class ListCastDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        names.add("An");
        names.add("Binh");

        String firstName = names.get(0);
        Object sameValue = names.get(0);
        System.out.println(firstName); // An
        System.out.println(sameValue); // An
    }
}
```

`List<E>.get(int)` được khai báo trả `E`. Với `List<String>`, mã nguồn coi `get(0)` là `String`. Nhưng erasure của `E` là `Object`, vì vậy bytecode dùng kết quả như `String` thường cần:

```text
List.get(int) -> Object
checkcast String
```

Trong phép gán `Object sameValue = names.get(0)`, kết quả `Object` là đủ nên không cần kiểm tra thu hẹp kiểu thành `String` tại đó.

### 4.2. Hai tầng: `Map<String, List<Integer>>`

Với cấu trúc lồng nhau, một biểu thức duy nhất có thể phát sinh nhiều lần thu hẹp kiểu:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class NestedCastDemo {
    public static void main(String[] args) {
        Map<String, List<Integer>> scoresByGroup = new HashMap<>();
        scoresByGroup.put("A", List.of(8, 9)); // List.of: Java 9+

        List<Integer> scores = scoresByGroup.get("A");
        Integer firstBoxed = scores.get(0);
        int firstPrimitive = scores.get(0);

        System.out.println(firstBoxed);    // 8
        System.out.println(firstPrimitive); // 8
    }
}
```

Luồng ý tưởng ở mức erasure:

```text
Map.get("A")                -> Object
checkcast java.util.List   -> List

List.get(0)                 -> Object
checkcast java.lang.Integer -> Integer

Nếu đích là int:
Integer.intValue()          -> int (unboxing)
```

Tham số kiểu của map không được kiểm tra đầy đủ trong `checkcast List`. Lệnh này chỉ xác nhận đối tượng là một `List` phù hợp tại runtime, **không xác nhận** mọi phần tử là `Integer`. Việc đọc phần tử dưới kiểu `Integer` mới đòi hỏi kiểm tra tương ứng.

Lưu ý: `Map.get("A")` trả về `null` nếu không có ánh xạ phù hợp trong ví dụ này. `checkcast` chấp nhận `null`, nhưng gọi `scores.get(0)` khi `scores == null` vẫn gây `NullPointerException`. Đó là lỗi khác với `ClassCastException`.

## 5. Erasure của type parameter có bound: có thể cast từ `Number`

Khi `T` bị ràng buộc bởi `Number`, `T` sẽ có erasure là `Number`, không phải `Object`:

```java
public class BoundedCastDemo {
    static final class NumberBox<T extends Number> {
        private final T value;

        NumberBox(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    public static void main(String[] args) {
        NumberBox<Integer> box = new NumberBox<>(42);

        Number asNumber = box.get();
        Integer asInteger = box.get();

        System.out.println(asNumber);  // 42
        System.out.println(asInteger); // 42
    }
}
```

Trong bytecode, `NumberBox.get()` trả về `Number`. Phép gán cho `Number` không cần cast thu hẹp; phép gán cho `Integer` thường cần `checkcast Integer`. Điều này minh họa quy tắc: **kiểu mục tiêu cụ thể hơn kiểu trả về sau erasure** thường dẫn tới một kiểm tra runtime.

Với generic method, cơ chế cũng tương tự:

```java
static <T extends Number> T chooseFirst(List<T> values) {
    return values.get(0);
}

// Ở nơi gọi, giả sử numbers là List<Integer>:
// Integer n = chooseFirst(numbers); // kết quả sau erasure là Number
```

Phương thức `chooseFirst` có erasure phần trả về là `Number`. Nếu bên gọi dùng kết quả như `Integer`, một cast tương ứng có thể được bổ sung ở lời gọi. Khi đọc mã generic, cần xem **type parameter có bound gì**, không mặc định erasure luôn là `Object`.

## 6. Vì sao dữ liệu sai có thể đi vào trước, nhưng lỗi xuất hiện khi đọc?

Trong mã generic được biên dịch và sử dụng đúng kiểu, nhiều lỗi được ngăn tại compile time:

```java
List<String> names = new ArrayList<>();
names.add("An");
// names.add(100); // LỖI BIÊN DỊCH: Integer không phải String
```

Nhưng Java vẫn cho phép tương tác với raw type vì lý do tương thích:

```java
import java.util.ArrayList;
import java.util.List;

public class RawTypeFailureDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();

        List raw = names; // Raw type: mất thông tin đối số kiểu
        raw.add(123);     // Cảnh báo unchecked, nhưng vẫn có thể biên dịch

        System.out.println(names.size()); // 1
        // String first = names.get(0);
        // Nếu bỏ chú thích: ClassCastException tại chỗ đọc giá trị như String
    }
}
```

Diễn biến:

1. `List<String>` mang thông tin kiểu trong **mã nguồn** để trình biên dịch kiểm tra những lời gọi như `names.add(...)`.
2. Biến `raw` làm mất kiểm tra ở mức đối số kiểu; `raw.add(123)` đưa một `Integer` vào chính danh sách mà `names` đang tham chiếu.
3. Runtime collection không duy trì một thông tin đầy đủ rằng danh sách này “chỉ được chứa String”; thao tác chèn qua raw reference không tự ném lỗi chỉ vì kiểu generic gốc.
4. Khi đọc `names.get(0)` vào `String`, cast `String` do javac chèn sẽ thất bại với `ClassCastException`.

Trạng thái dữ liệu trong ví dụ thường được gọi là **heap pollution**: một biến có kiểu tham số hóa trỏ tới cấu trúc chứa dữ liệu không thỏa kiểu mà biến đó cam kết.

**Phân biệt nơi phát sinh lỗi và nguyên nhân gốc:** Stack trace có thể chỉ tới dòng `String first = names.get(0)`, nhưng sự cố được tạo ra từ dòng `raw.add(123)`. Khi sửa lỗi, cần truy ngược nơi dữ liệu sai được đưa vào, không chỉ thêm cast quanh câu lệnh đang thất bại.

### 6.1. Dùng `javac -Xlint:unchecked` để tìm nguồn nguy cơ

```bash
javac -Xlint:unchecked RawTypeFailureDemo.java
```

Trình biên dịch sẽ chỉ ra lời gọi thêm phần tử qua raw `List` có nguy cơ làm mất an toàn kiểu. Đây là cảnh báo hữu ích, đặc biệt khi nâng cấp mã cũ hoặc kết nối với thư viện chưa định kiểu đầy đủ. Cũng có thể bật kiểm tra `-Xlint:rawtypes` để phát hiện khai báo raw type đáng nghi.

## 7. Cast của generic không kiểm tra toàn bộ đối số kiểu tại runtime

Type erasure khiến không thể kiểm tra trực tiếp `List<String>` bằng `instanceof List<String>`:

```java
Object value = List.of(1, 2);

if (value instanceof List<?>) {
    System.out.println("Đây là một List");
}

// if (value instanceof List<String>) { ... }
// LỖI BIÊN DỊCH: List<String> không phải kiểu reifiable
```

`List<?>` có thể dùng để kiểm tra cấu trúc collection ở mức runtime mà không giả định kiểu phần tử. Trái lại, `List<String>` chứa đối số kiểu không được reify đầy đủ.

Ép kiểu tường minh sang một generic type không chứng minh các phần tử hợp lệ:

```java
import java.util.List;

public class UncheckedCastDemo {
    public static void main(String[] args) {
        Object unknown = List.of(100); // List<Integer>

        @SuppressWarnings("unchecked")
        List<String> assumed = (List<String>) unknown;

        System.out.println(assumed.size()); // 1: cast chỉ xác nhận đối tượng là List
        // String first = assumed.get(0); // ClassCastException khi đọc như String
    }
}
```

Ở phép cast `(List<String>) unknown`, JVM về cơ bản chỉ kiểm tra đối tượng có tương thích với `List`; không duyệt mọi phần tử để xác minh chúng là `String`. Vì vậy trình biên dịch phát cảnh báo **unchecked cast**, và việc tắt cảnh báo bằng `@SuppressWarnings("unchecked")` không biến phép cast thành an toàn.

Với dữ liệu không tin cậy từ JSON, reflection, API raw hoặc cấu trúc dữ liệu bên ngoài, cách bền vững hơn là kiểm tra từng phần tử và **tạo collection mới có kiểu đúng**:

```java
import java.util.ArrayList;
import java.util.List;

public class SafeConversionDemo {
    static List<String> copyStrings(Object source) {
        if (!(source instanceof List<?>)) {
            throw new IllegalArgumentException("Expected a List");
        }

        List<?> values = (List<?>) source;
        List<String> result = new ArrayList<>();
        for (Object value : values) {
            if (!(value instanceof String)) {
                throw new IllegalArgumentException("Expected String elements");
            }
            result.add((String) value);
        }
        return result;
    }
}
```

Ở đây, mỗi phần tử được kiểm tra trước khi đưa vào `List<String>` mới. Phương pháp này diễn đạt rõ hợp đồng dữ liệu, thay vì xem một cast unchecked như bằng chứng rằng toàn bộ cấu trúc đã đúng kiểu.

## 8. Khi giá trị generic cần unboxing

Các collection Java lưu **tham chiếu**. Vì thế, mã dùng `List<Integer>` không thực sự trả một `int` trực tiếp từ `get()`:

```java
List<Integer> values = List.of(5, 10);
int first = values.get(0);
```

Các bước về mặt ngữ nghĩa:

```text
List.get(0) -> Object
checkcast Integer
Integer.intValue() -> int
```

Ở đây có hai cơ chế độc lập:

- **Cast sau erasure:** giá trị ở bytecode được trả dưới dạng `Object`, cần dùng dưới kiểu `Integer`.
- **Unboxing:** Java tự chuyển `Integer` thành `int` (tính năng xuất hiện từ Java 5).

Nếu phần tử thực tế không phải `Integer`, cast có thể gây `ClassCastException`. Nếu phần tử là `null`, unboxing có thể gây `NullPointerException`. Nên phân biệt hai nguyên nhân này khi đọc stack trace và kiểm tra dữ liệu.

## 9. Cast bên trong bridge method do trình biên dịch sinh ra

Type erasure còn ảnh hưởng tới **overriding**. Để bảo toàn tính đa hình giữa một lớp generic và lớp con chuyên biệt, javac có thể sinh **bridge method** (phương thức tổng hợp) và chèn cast ngay trong phương thức đó.

Ví dụ hoàn chỉnh trong `BridgeCastDemo.java`:

```java
public class BridgeCastDemo {
    static class Handler<T> {
        void handle(T value) {
            System.out.println("generic: " + value);
        }
    }

    static final class StringHandler extends Handler<String> {
        @Override
        void handle(String value) {
            System.out.println("string: " + value.toUpperCase());
        }
    }

    public static void main(String[] args) {
        Handler<String> handler = new StringHandler();
        handler.handle("java"); // string: JAVA

        Handler raw = handler;
        // raw.handle(123);
        // Bỏ chú thích: cảnh báo unchecked và ClassCastException khi chạy
    }
}
```

Mã nguồn lớp cha có `handle(T)`, sau erasure trở thành `handle(Object)`. Lớp con triển khai `handle(String)`. Để một lời gọi thông qua `Handler` vẫn đi tới đúng phương thức override, trình biên dịch tạo một bridge tương đương (mã minh họa):

```java
// Mã bridge do trình biên dịch tạo, không viết bằng tay:
void handle(Object value) {
    handle((String) value);  // Cast trước khi gọi handle(String)
}
```

Khi bên gọi sử dụng raw `Handler` và truyền `Integer`, bridge nhận đối tượng qua tham số `Object` nhưng thất bại ở phép cast sang `String`. Như vậy lỗi có thể xảy ra **ngay khi gọi phương thức thông qua bridge**, khác với ví dụ `List.get()` nơi lỗi thường lộ ra khi đọc phần tử.

Không phải bridge method nào cũng cần cast; có bridge phục vụ covariant return type. Trong tình huống generic parameter `T` bị xóa thành `Object` còn lớp con yêu cầu `String`, cast bên trong bridge là điều đáng nhận biết.

Bạn có thể quan sát bytecode bằng:

```bash
javac -Xlint:unchecked BridgeCastDemo.java
javap -c -p 'BridgeCastDemo$StringHandler'
```

Lệnh `javap` cho thấy các phương thức mà trình biên dịch đã tạo, bao gồm bridge khi phù hợp. Khi dùng PowerShell hoặc shell có xử lý ký tự `$`, cần chú ý cách trích dẫn tên lớp lồng trong lệnh xem bytecode; ví dụ trên sử dụng dấu nháy đơn.

## 10. Phân biệt ba lớp bảo đảm kiểu

| Tầng | Điều gì được kiểm tra? | Điều gì **không** được bảo đảm? |
| --- | --- | --- |
| **Kiểu generic ở compile time** | `List<String>.add(...)` chỉ nhận đối số tương thích `String` trong mã được kiểm tra đúng kiểu | Không ngăn mọi hành vi qua raw type, unchecked cast hoặc mã không an toàn |
| **`checkcast` ở JVM** | Tham chiếu đang có tương thích với lớp/interface/kiểu mảng tại runtime hay không | Không kiểm tra toàn bộ đối số kiểu generic như `List<String>` |
| **Kiểm tra dữ liệu nghiệp vụ** | Giá trị không null, cấu trúc đúng, điểm trong khoảng, quy tắc miền dữ liệu... | Không tự phát sinh chỉ vì đã khai báo generic |

Điểm cần nhớ về `checkcast`:

1. Nếu giá trị tham chiếu là `null`, bản thân `checkcast` **không** ném `ClassCastException`.
2. Nếu đối tượng không tương thích với kiểu cần cast, JVM ném `ClassCastException`.
3. Nếu cast thành công, dữ liệu không tự được sao chép hoặc biến đổi; tham chiếu vẫn trỏ tới cùng đối tượng.
4. Cast sang `List<String>` trong mã nguồn không khiến JVM xác thực mọi phần tử là `String`; sau erasure chỉ còn khả năng kiểm tra đối tượng thuộc loại `List`.

### Runtime và reflection có còn biết generics không?

Type erasure không đồng nghĩa “bytecode hoàn toàn không chứa dấu vết generics”. Compiler có thể lưu **thông tin khai báo generic** trong metadata như `Signature` để reflection đọc được khai báo `List<String>` ở một field hoặc phương thức. Nhưng một đối tượng `new ArrayList<String>()` **không giữ thẻ kiểu runtime riêng** dùng để kiểm tra mọi phần tử là `String`. Vì vậy, không nên lấy khả năng đọc metadata reflection làm bằng chứng rằng generic type arguments đều được JVM kiểm tra khi vận hành.

## 11. Một ví dụ về giới hạn của cast trên mảng generic

Mảng có thành phần kiểu được kiểm tra tại runtime, trong khi đối số kiểu generic bị erasure. Sự khác biệt này có thể gây lỗi đáng ngạc nhiên:

```java
public class GenericArrayPitfallDemo {
    @SuppressWarnings("unchecked")
    static <T> T[] unsafeArray(T first, T second) {
        Object[] values = {first, second};
        return (T[]) values; // Chỉ kiểm tra thành Object[] sau erasure
    }

    public static void main(String[] args) {
        // String[] names = unsafeArray("An", "Binh");
        // Nếu bỏ chú thích: ClassCastException khi bên gọi cần String[]
    }
}
```

Trong `unsafeArray`, erasure của `T[]` là `Object[]`; `(T[]) values` không chứng minh `values` là mảng `String[]`. Khi bên gọi yêu cầu `String[]`, cast được chèn tại nơi nhận kết quả kiểm tra **kiểu thành phần runtime của mảng** và thất bại, mặc dù hai phần tử hiện có đều là chuỗi.

Không nên dùng cách trên để tạo mảng generic trong mã ứng dụng. Với nhu cầu lưu nhiều giá trị kiểu `T`, `List<T>` thường là lựa chọn tự nhiên; nếu API bắt buộc trả mảng, cần chiến lược tạo mảng đúng kiểu, chẳng hạn nhận một mảng đích hoặc sử dụng `IntFunction<T[]>` để caller cung cấp cách tạo mảng.

## 12. Cách đọc và xử lý `ClassCastException` trong dự án thực tế

Khi gặp `ClassCastException` liên quan đến generics, nên điều tra theo thứ tự:

1. **Xác định giá trị được dùng như kiểu gì tại điểm lỗi.** Ví dụ, `String s = list.get(0)` đòi `String`; `Map.get` trả về kiểu `List<V>` có thể đòi cast sang `List`.
2. **Xem erasure của lời gọi.** `List.get` trả `Object` ở mức bytecode; `NumberBox<T extends Number>.get` trả `Number`.
3. **Truy nguồn giá trị.** Tìm raw types, `@SuppressWarnings("unchecked")`, cast unchecked, reflection, quá trình ánh xạ JSON, hoặc mã trao đổi dữ liệu không kiểm tra kiểu.
4. **Kiểm tra dữ liệu từng tầng.** Với `Map<String,List<Integer>>`, cần kiểm tra cả việc value có thực sự là `List` và các phần tử có thật sự là `Integer`.
5. **Sửa tại điểm đưa dữ liệu vào.** Chuẩn hóa dữ liệu sang collection có kiểu an toàn, thay vì chỉ thêm một cast khác ở nơi đọc.
6. **Bật cảnh báo của trình biên dịch.** Dùng `-Xlint:unchecked` và xem xét raw types xuất hiện trong vùng dữ liệu liên quan.
7. **Đọc bytecode khi thực sự cần.** `javap -c -p` giúp xác minh `checkcast` hoặc bridge method, đặc biệt khi stack trace trỏ tới dòng mã nguồn không có cast tường minh.

### Những lỗi suy luận phổ biến

| Nhận định | Kết luận đúng |
| --- | --- |
| “Dùng `List<String>` thì JVM bảo đảm mọi phần tử luôn là `String`.” | Kiểm tra generic chủ yếu ở compile time; raw type hoặc unchecked cast có thể phá giả định. |
| “Type erasure làm biến mọi kiểu thành `Object`.” | Chỉ đúng với type variable **không có bound**. Bounded type variable dùng erasure của bound đầu tiên; các lớp cụ thể như `String` vẫn là kiểu cụ thể. |
| “Lấy phần tử từ generic collection luôn sinh `checkcast`.” | Chỉ cần kiểm tra thu hẹp khi kiểu sử dụng đòi hỏi, và javac có thể thay đổi cách sinh mã trong từng ngữ cảnh. |
| “Cast `(List<String>) obj` kiểm tra hết các phần tử.” | Không. Runtime chỉ kiểm tra kiểu có thể reify, về cơ bản là `List`. |
| “Dữ liệu sai phải ném lỗi ngay khi gọi `raw.add(...)`.” | Không nhất thiết. Nhiều lỗi xuất hiện muộn tại cast khi đọc giá trị hoặc trong bridge method. |
| “`checkcast` sẽ báo lỗi nếu tham chiếu là `null`.” | Không; `null` qua `checkcast` vẫn hợp lệ, lỗi có thể xảy ra lúc truy cập đối tượng hoặc unboxing. |
| “Bridge method là mã do lập trình viên phải tự viết.” | Không. Javac tạo bridge khi cần duy trì tương thích overriding sau erasure. |

## 13. Tự luyện và kiểm tra hiểu biết

### Bài 1 — Chỉ ra vị trí cast

```java
List<String> values = List.of("Java");
Object a = values.get(0);
String b = values.get(0);
```

**Câu hỏi:** Phép gán nào thường cần `checkcast String`? Tại sao phép gán kia không cần?

**Gợi ý đáp án:** `String b = values.get(0)` cần sử dụng kết quả generic ở kiểu `String`, cụ thể hơn `Object` sau erasure. Với `Object a`, giá trị trả về đã phù hợp.

### Bài 2 — Bounded type

```java
class Holder<T extends Number> {
    T value;
    T get() { return value; }
}

Holder<Integer> holder = new Holder<>();
holder.value = 9;
Number n = holder.get();
Integer i = holder.get();
```

**Câu hỏi:** Erasure của `T` là gì? Phép gán nào thường cần cast thu hẹp?

**Gợi ý đáp án:** `T` bị xóa thành `Number`. Khi lấy thành `Integer` cần cast, còn lấy thành `Number` thì không.

### Bài 3 — Raw type và lỗi xuất hiện muộn

```java
List<String> letters = new ArrayList<>();
List raw = letters;
raw.add(42);
String letter = letters.get(0);
```

**Câu hỏi:** Dòng nào là nguyên nhân đưa dữ liệu sai vào? Dòng nào sẽ ném `ClassCastException`?

**Gợi ý đáp án:** `raw.add(42)` đưa `Integer` vào collection qua raw type (javac cảnh báo unchecked); phép gán `String letter = letters.get(0)` thất bại khi cast kết quả sang `String`.

### Bài 4 — Hai tầng generic và unboxing

```java
Map<String, List<Integer>> scores = Map.of("A", List.of(7, 8));
int first = scores.get("A").get(0);
```

**Câu hỏi:** Có những bước thu hẹp kiểu nào? Bước cuối để tạo `int` là gì?

**Gợi ý đáp án:** `Map.get` trả `Object` sau erasure nên cần dùng như `List`; `List.get` trả `Object` nên cần dùng như `Integer`; cuối cùng gọi unboxing sang `int`.

### Bài 5 — Unchecked generic cast

```java
Object unknown = List.of(123);
List<String> names = (List<String>) unknown; // unchecked cast
System.out.println(names.size());
// System.out.println(names.get(0).length());
```

**Câu hỏi:** Vì sao phép cast ban đầu có thể thành công, trong khi lời gọi `length()` có thể thất bại?

**Gợi ý đáp án:** Cast kiểm tra đối tượng là `List`, không kiểm tra kiểu phần tử. Khi cần dùng phần tử như `String` để gọi `length()`, cast `String` được chèn và thất bại vì phần tử là `Integer`.

### Checklist trước khi chuyển bài

- [ ] Tôi giải thích được vì sao `Box<T>.get()` có thể trả `Object` hoặc bound tương ứng ở mức bytecode.
- [ ] Tôi nhận ra trường hợp javac cần `checkcast` khi kết quả generic được dùng ở kiểu cụ thể hơn.
- [ ] Tôi không nhầm `checkcast List` với việc kiểm tra mọi phần tử của `List<String>`.
- [ ] Tôi biết raw types và unchecked casts có thể làm `ClassCastException` xuất hiện muộn khi đọc dữ liệu.
- [ ] Tôi phân biệt được `ClassCastException` với `NullPointerException` do unboxing.
- [ ] Tôi hiểu vì sao một bridge method có thể chứa cast để hỗ trợ overriding qua type erasure.
- [ ] Tôi biết dùng `javac -Xlint:unchecked` và `javap -c -p` khi cần truy nguyên.

## Tài liệu tham khảo

- [Java Language Specification — §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): quy tắc erasure đối với tham số kiểu, parameterized types và mảng.
- [Java Language Specification — §5.5 Casting Contexts](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.5): chuyển kiểu, kiểm tra runtime và các giới hạn.
- [Java Language Specification — §4.12.2 Variables of Reference Type](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.12.2): khái niệm heap pollution.
- [Dev.java — Generics](https://dev.java/learn/generics/): giải thích generics trong Java hiện đại.
- [Oracle Java Tutorials — Effects of Type Erasure and Bridge Methods](https://docs.oracle.com/javase/tutorial/java/generics/bridgeMethods.html): ví dụ bridge method do javac sinh ra. Nội dung nguyên lý vẫn áp dụng dù một số cú pháp trong tài liệu cũ chưa phản ánh những bổ sung Java mới hơn.
- [Java SE — javap](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html): xem bytecode và phương thức tổng hợp.

> **Ghi nhớ:** Generics giúp trình biên dịch kiểm tra kiểu ở mã nguồn; sau erasure, javac bổ sung những phép kiểm tra cần thiết để giá trị được dùng dưới kiểu mong đợi. Nếu mã raw hoặc unchecked cast làm dữ liệu sai đi qua, `ClassCastException` có thể xuất hiện ở **nơi đọc**, hoặc ở **bridge method**, chứ không nhất thiết tại nơi dữ liệu bị thêm sai.
