# Kiểu tham số hóa và đối số kiểu cụ thể trong Java

## 1. Vì sao cần kiểu tham số hóa?

**Generics**, được đưa vào Java 5, cho phép biểu diễn mối quan hệ giữa một lớp hoặc interface với kiểu dữ liệu mà nó xử lý. Thay vì lưu mọi giá trị dưới kiểu `Object` rồi ép kiểu khi đọc, ta có thể khai báo `List<String>`, `Map<String, Integer>` hoặc một lớp `Box<T>` tự định nghĩa. Trình biên dịch kiểm tra các ràng buộc kiểu ngay khi biên dịch; đây vẫn là nền tảng của Java hiện đại, đặc biệt trong Collections, API trả về dữ liệu và thiết kế thư viện.

Xét hai khai báo:

```java
List<String> names = new ArrayList<>();
List<Integer> scores = new ArrayList<>();
```

Cả hai đều dùng interface generic `List<E>`, nhưng mỗi biến chỉ chấp nhận phần tử phù hợp với kiểu được chỉ định. Lệnh `names.add(123)` sẽ không biên dịch. Khi đọc `names.get(0)`, kết quả có kiểu `String` mà không cần ép kiểu thủ công.

> **Phạm vi bài học:** Phân biệt *tham số kiểu* (type parameter), *đối số kiểu* (type argument) và *kiểu tham số hóa* (parameterized type); biết chọn đối số kiểu cụ thể, sử dụng chúng trong mã thực tế và nhận diện các giới hạn còn hiệu lực trong Java hiện đại.

## 2. Ba khái niệm thường bị nhầm

Giả sử có khai báo:

```java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

| Thuật ngữ | Xuất hiện ở đâu? | Ý nghĩa |
| --- | --- | --- |
| **Kiểu generic (generic type)** | Khai báo `class Box<T>`, `interface List<E>` | Lớp/interface khai báo một hoặc nhiều tham số kiểu. |
| **Tham số kiểu (type parameter)** | `T` trong `Box<T>` khi khai báo lớp | Tên đại diện cho một kiểu sẽ được xác định tại nơi sử dụng. `T` không phải tên của một lớp có sẵn. |
| **Đối số kiểu (type argument)** | `String` trong `Box<String>` | Kiểu được cung cấp cho tham số tương ứng. |
| **Kiểu tham số hóa (parameterized type)** | `Box<String>`, `List<Integer>` | Một cách sử dụng kiểu generic với danh sách đối số kiểu xác định. |

Trong `Box<String>`, đối số `String` là một **kiểu cụ thể**. Trong `Map<String, Integer>`, hai đối số lần lượt tương ứng với `K` (kiểu khóa) và `V` (kiểu giá trị) của `Map<K, V>`. Một đối số kiểu cũng có thể là kiểu tham số hóa khác, như `List<String>` trong `Map<String, List<String>>`.

Tên tham số kiểu thường ngắn và có tính quy ước: `T` (type), `E` (element), `K` (key), `V` (value). Tên này không quyết định kiểu thực tế; điều quan trọng là vị trí và các ràng buộc trong khai báo.

### Tham số kiểu khác với đối số kiểu

```java
class Pair<K, V> {                 // K và V là tham số kiểu
    K key;
    V value;

    Pair(K key, V value) {
        this.key = key;
        this.value = value;
    }
}

Pair<String, Integer> item = new Pair<String, Integer>("page", 12);
// String và Integer là đối số kiểu cụ thể.
```

Ở dòng cuối, trình biên dịch hiểu `item.key` có kiểu `String` và `item.value` có kiểu `Integer`. Số lượng và thứ tự đối số phải khớp với khai báo: `Pair<String>` và `Pair<String, Integer, Boolean>` đều sai.

## 3. Ví dụ hoàn chỉnh: cùng một lớp, nhiều cách tham số hóa

Ví dụ dưới đây dùng cú pháp tường minh đã có từ Java 5; có thể biên dịch và chạy như một tệp `GenericBoxDemo.java`:

```java
public class GenericBoxDemo {
    static final class Box<T> {
        private final T value;

        Box(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    public static void main(String[] args) {
        Box<String> title = new Box<String>("Generics");
        Box<Integer> release = new Box<Integer>(5);

        String courseTitle = title.get();
        Integer version = release.get();

        System.out.println(courseTitle + " - Java " + version);

        // title = new Box<Integer>(10);  // Lỗi biên dịch: sai đối số kiểu.
        // Integer wrong = title.get();    // Lỗi biên dịch: get() trả String.
    }
}
```

Kết quả:

```text
Generics - Java 5
```

`Box<String>` và `Box<Integer>` áp dụng **cùng khai báo lớp** nhưng tạo ra hai kiểu tham số hóa khác nhau tại thời điểm kiểm tra kiểu. Trong `Box<String>`, mọi vị trí sử dụng `T` trong trường, tham số hàm và kết quả hàm được kiểm tra tương ứng với `String`. Java không tạo ra một bản mã máy riêng cho mỗi đối số kiểu; phần lớn thông tin generic được xử lý thông qua cơ chế *type erasure*, sẽ trình bày ở mục 8.

## 4. Dùng đối số kiểu trong Collections

Collections là nơi thường gặp kiểu tham số hóa nhất:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class CollectionTypesDemo {
    public static void main(String[] args) {
        List<String> tags = new ArrayList<>();
        tags.add("java");
        tags.add("generics");

        Map<String, List<Integer>> scoresByStudent = new HashMap<>();
        scoresByStudent.put("An", Arrays.asList(8, 9, 10));
        scoresByStudent.put("Binh", Arrays.asList(7, 9));

        String firstTag = tags.get(0);
        List<Integer> anScores = scoresByStudent.get("An");
        Integer firstScore = anScores.get(0);

        System.out.println(firstTag + ": " + firstScore);
    }
}
```

Ở đây:

- `List<String>`: phần tử của danh sách là `String`.
- `Map<String, List<Integer>>`: khóa là `String`; mỗi giá trị là một `List<Integer>`.
- `new ArrayList<>()` và `new HashMap<>()`: toán tử **diamond** (`<>`, từ Java 7) giúp trình biên dịch suy ra đối số kiểu từ ngữ cảnh bên trái. Trong Java 5, phải viết đầy đủ `new ArrayList<String>()` và `new HashMap<String, List<Integer>>()`.
- `Arrays.asList(8, 9, 10)`: các giá trị `int` được boxing thành `Integer`. Các phần tử của danh sách vẫn được kiểm tra theo `Integer`.

Nên khai báo biến qua interface phù hợp (ví dụ `List<String>`) và dùng implementation khi khởi tạo (ví dụ `new ArrayList<>()`). Cách này giữ hợp đồng kiểu rõ ràng, đồng thời không buộc mã sử dụng phải phụ thuộc vào một implementation cụ thể.

## 5. Đối số kiểu hợp lệ và các ràng buộc

### 5.1. Phải là kiểu tham chiếu, không phải kiểu nguyên thủy

```java
Box<Integer> count = new Box<>(10);     // Hợp lệ
Box<String> text = new Box<>("Hello");  // Hợp lệ
Box<int[]> values = new Box<>(new int[] {1, 2, 3}); // Hợp lệ

// Box<int> invalid = new Box<>(10);    // Lỗi: int không phải kiểu tham chiếu.
```

`int`, `long`, `double`, `boolean` và các primitive khác không được dùng trực tiếp làm đối số kiểu. Dùng lớp wrapper tương ứng như `Integer`, `Long`, `Double`, `Boolean`. Boxing/unboxing tự động giúp chuyển đổi giữa primitive và wrapper khi cần, nhưng không làm `List<int>` trở thành hợp lệ.

Đối số kiểu có thể là một lớp, interface, mảng, biến kiểu hoặc một kiểu tham số hóa khác, miễn thỏa ràng buộc của tham số kiểu. Ví dụ `List<int[]>` hợp lệ vì bản thân `int[]` là kiểu tham chiếu.

### 5.2. Phải đáp ứng giới hạn `extends` của tham số kiểu

```java
final class NumericBox<T extends Number> {
    private final T value;

    NumericBox(T value) {
        this.value = value;
    }

    double asDouble() {
        return value.doubleValue();
    }
}

NumericBox<Integer> quantity = new NumericBox<>(42);
NumericBox<Double> ratio = new NumericBox<>(3.5);

// NumericBox<String> label = new NumericBox<>("42");
// Lỗi: String không kế thừa Number.
```

Với `T extends Number`, Java yêu cầu đối số kiểu là `Number` hoặc một kiểu con của `Number`. Giới hạn này cho phép gọi các phương thức của `Number` trên giá trị `T` một cách an toàn. Khi giới hạn là interface, từ khóa vẫn viết là `extends`, ví dụ `T extends Comparable<T>`.

### 5.3. Phải đúng số lượng đối số và quan hệ vị trí

Với `Pair<K, V>`, `Pair<String, Integer>` nghĩa là `K = String` và `V = Integer`; đảo vị trí thành `Pair<Integer, String>` tạo ra kiểu khác. Không có cơ chế tự động hoán đổi đối số hoặc tự điền một đối số còn thiếu.

## 6. Đối số cụ thể, biến kiểu và wildcard khác nhau thế nào?

Không phải mọi đối số kiểu đều là một lớp cụ thể viết sẵn. Theo cú pháp Java, đối số kiểu trong một kiểu tham số hóa có thể là **kiểu tham chiếu** (bao gồm biến kiểu) hoặc **wildcard**.

| Ví dụ | Ý nghĩa |
| --- | --- |
| `List<String>` | Đối số kiểu cụ thể: phần tử là `String`. |
| `List<List<String>>` | Đối số là kiểu tham số hóa `List<String>`. |
| `List<T>` bên trong `class Store<T>` | `T` là biến kiểu được khai báo ở phạm vi bao ngoài; chưa xác định thành một lớp cụ thể. |
| `List<?>` | Danh sách với kiểu phần tử chưa biết. |
| `List<? extends Number>` | Danh sách có kiểu phần tử chưa biết nhưng thuộc `Number` hoặc kiểu con. |
| `List<? super Integer>` | Danh sách có kiểu phần tử chưa biết nhưng là `Integer` hoặc kiểu cha của nó. |

Ví dụ về **biến kiểu** trong một kiểu tham số hóa:

```java
class Store<T> {
    private final List<T> entries = new ArrayList<>();

    void add(T value) {
        entries.add(value);
    }

    List<T> entries() {
        return entries;
    }
}

Store<String> names = new Store<>();
names.add("An");
String first = names.entries().get(0);
```

`List<T>` trong `Store<T>` vẫn là một kiểu tham số hóa; ở chỗ đó, đối số `T` là biến kiểu. Khi sử dụng `Store<String>`, trình biên dịch liên hệ `T` với `String`.

Wildcard phù hợp khi một API cần chấp nhận **nhiều cách tham số hóa**. Chẳng hạn:

```java
static double sum(List<? extends Number> numbers) {
    double total = 0;
    for (Number number : numbers) {
        total += number.doubleValue();
    }
    return total;
}

List<Integer> integers = Arrays.asList(1, 2, 3);
List<Double> doubles = Arrays.asList(1.5, 2.5);

double a = sum(integers); // 6.0
double b = sum(doubles);  // 4.0
```

*Lưu ý:* Đoạn mã trên là các thành phần đặt trong một lớp/phương thức thích hợp và cần import `java.util.List`, `java.util.Arrays`. Với `List<? extends Number>`, đọc phần tử dưới kiểu `Number` là an toàn, nhưng không thể thêm một giá trị `Number` bất kỳ (ngoại trừ `null`) vì kiểu phần tử thực tế có thể là `Integer` hoặc `Double`. Với `List<? super Integer>`, ta có thể thêm `Integer`, nhưng khi đọc chỉ chắc chắn nhận được `Object`. Đây là điểm phân biệt quan trọng giữa đối số kiểu cụ thể và wildcard.

## 7. Tính bất biến của kiểu tham số hóa

Cho dù `Integer` là kiểu con của `Number`, **`List<Integer>` không phải kiểu con của `List<Number>`**:

```java
List<Integer> integers = new ArrayList<>();
integers.add(1);

// List<Number> numbers = integers; // Lỗi biên dịch.

List<? extends Number> numbers = integers; // Hợp lệ để đọc Number.
Number first = numbers.get(0);
```

Nếu phép gán bị cấm ở trên được cho phép, mã có thể thêm `Double` vào một danh sách vốn chỉ nhận `Integer`, phá vỡ cam kết kiểu của `List<Integer>`. Sự không tương thích này gọi là **invariance** (tính bất biến) của các cách tham số hóa thông thường.

Phân biệt hai tình huống:

```java
Number number = Integer.valueOf(10); // Hợp lệ: Integer là Number.

List<Number> values = new ArrayList<>();
values.add(Integer.valueOf(10));    // Hợp lệ: phần tử Integer là Number.

// List<Number> other = new ArrayList<Integer>(); // Không hợp lệ.
```

Trường hợp thứ hai thêm **một phần tử** kiểu con vào danh sách `Number`, còn trường hợp bị từ chối muốn coi **toàn bộ danh sách `Integer`** là danh sách `Number`. Hai quan hệ này khác nhau.

Khi viết API chỉ đọc dữ liệu kiểu con, cân nhắc `? extends T`; khi API cần nhận các giá trị kiểu `T` vào một collection, cân nhắc `? super T`. Chỉ dùng wildcard khi nhu cầu linh hoạt thực sự tồn tại; `List<String>` vẫn là lựa chọn rõ ràng khi hợp đồng yêu cầu chính xác `String`.

## 8. Kiểu tham số hóa và type erasure

Generics chủ yếu cung cấp **kiểm tra kiểu lúc biên dịch**. Java triển khai generic qua *type erasure*: tham số kiểu được xóa ở dạng chạy thực tế (thay bởi giới hạn phù hợp, hoặc `Object` nếu không có giới hạn), đồng thời trình biên dịch bổ sung phép chuyển kiểu hoặc phương thức cầu nối khi cần để bảo toàn ngữ nghĩa.

Hệ quả:

```java
Box<String> left = new Box<>("A");
Box<Integer> right = new Box<>(1);

boolean sameClass = left.getClass() == right.getClass(); // true
```

`Box<String>` và `Box<Integer>` không sinh ra hai lớp runtime khác nhau. Vì vậy:

```java
Object value = new ArrayList<String>();

boolean isList = value instanceof List<?>; // Hợp lệ.
// boolean invalid = value instanceof List<String>; // Lỗi biên dịch.
// List<String>[] invalidArray = new List<String>[2]; // Lỗi biên dịch.
```

Không thể kiểm tra trực tiếp phần đối số kiểu cụ thể bằng `instanceof List<String>`, cũng không thể tạo mảng trực tiếp bằng `new List<String>[...]`. Nếu cần xác thực kiểu phần tử của dữ liệu đến từ nguồn ngoài, phải kiểm tra chính các phần tử hoặc dùng cơ chế kiểm tra dữ liệu thích hợp; chỉ một khai báo `List<String>` không tự xác thực dữ liệu không đáng tin cậy ở runtime.

Một hệ quả khác là hai phương thức không thể overload nếu chữ ký của chúng chỉ khác nhau ở các đối số kiểu bị xóa:

```java
// void handle(List<String> values) { }
// void handle(List<Integer> values) { }
// Không thể khai báo đồng thời hai phương thức này trong cùng một lớp.
```

## 9. Những lỗi thường gặp và cách sửa

| Viết sai hoặc dễ gây hiểu nhầm | Vì sao? | Cách viết phù hợp |
| --- | --- | --- |
| `List<int>` | Primitive không phải đối số kiểu hợp lệ. | `List<Integer>` |
| `Map<String>` | `Map<K, V>` cần hai đối số kiểu. | `Map<String, Integer>` |
| `List<Object> all = new ArrayList<String>()` | Các cách tham số hóa thông thường bất biến. | `List<String> all = new ArrayList<>()` hoặc dùng wildcard theo nhu cầu |
| `List items = new ArrayList()` | *Raw type* bỏ qua phần lớn kiểm tra kiểu generic và dễ dẫn đến lỗi runtime. | `List<String> items = new ArrayList<>()` |
| `new T()` bên trong `class Box<T>` | Không thể khởi tạo trực tiếp biến kiểu sau type erasure. | Truyền đối tượng vào constructor hoặc nhận một factory |
| `obj instanceof List<String>` | Đối số `String` không được giữ lại như thông tin kiểu có thể kiểm tra trực tiếp ở runtime. | `obj instanceof List<?>` rồi xác thực phần tử nếu cần |

Raw type (`List` thay vì `List<String>` hoặc `List<?>`) vẫn tồn tại để tương thích với mã cũ, nhưng không nên dùng trong mã mới. Cũng không nên dùng ép kiểu unchecked để che lỗi thiết kế; hãy mô tả đúng kiểu trong chữ ký API.

## 10. Áp dụng vào thiết kế API hiện đại

Một kết quả API có thể bao bọc nhiều loại dữ liệu mà không phải sao chép lớp cho từng kiểu:

```java
import java.util.Arrays;
import java.util.List;

public class ApiResultDemo {
    static final class Result<T> {
        private final T data;

        Result(T data) {
            this.data = data;
        }

        T data() {
            return data;
        }
    }

    public static void main(String[] args) {
        Result<String> message = new Result<>("OK");
        Result<List<String>> users =
                new Result<>(Arrays.asList("An", "Binh"));

        String status = message.data();
        List<String> names = users.data();

        System.out.println(status + ": " + names.get(0));
    }
}
```

`Result<T>` là lớp generic. `Result<String>` và `Result<List<String>>` là hai kiểu tham số hóa, với các đối số cụ thể lần lượt là `String` và `List<String>`. Khi phương thức `data()` trả về `T`, bên gọi có đúng kiểu dữ liệu mình đã khai báo, không cần ép kiểu từ `Object`. Mẫu này vẫn hữu ích trong lớp kết quả xử lý, truy cập dữ liệu và các interface thư viện.

Để chọn đối số kiểu trong thực tế, hãy kiểm tra:

1. **Phần tử hoặc giá trị thực sự là gì?** Chọn `List<String>` nếu danh sách chỉ chứa chuỗi; chọn `Map<String, List<Integer>>` nếu cấu trúc đúng là ánh xạ từ tên sang danh sách điểm.
2. **Đã đủ và đúng các đối số chưa?** Đối chiếu `<E>`, `<K, V>`, hoặc các tham số của lớp do bạn định nghĩa.
3. **Đối số có thỏa giới hạn kiểu không?** Ví dụ `T extends Number` chấp nhận `Integer` và `Double`, nhưng không chấp nhận `String`.
4. **API cần chính xác một kiểu hay chấp nhận nhiều kiểu liên quan?** Dùng đối số cụ thể khi yêu cầu chính xác; cân nhắc wildcard cho các tham số đầu vào cần tính linh hoạt.
5. **Có đang dựa vào kiểu generic ở runtime không?** Nhớ rằng type erasure giới hạn `instanceof` và một số thao tác liên quan đến mảng.

## Ghi nhớ

- `T` trong khai báo `class Box<T>` là **tham số kiểu**; `String` trong `Box<String>` là **đối số kiểu cụ thể**; toàn bộ `Box<String>` là **kiểu tham số hóa**.
- Các đối số kiểu phải phù hợp với số lượng, vị trí và giới hạn khai báo. Kiểu nguyên thủy như `int` không được dùng trực tiếp.
- `List<Integer>` không tự động là `List<Number>`. Dùng wildcard khi API cần làm việc với nhiều cách tham số hóa tương thích.
- Generics bảo vệ hợp đồng kiểu khi biên dịch; thông tin về đối số kiểu cụ thể thường không thể kiểm tra trực tiếp ở runtime do type erasure.
- Cú pháp diamond `<>` giúp mã hiện đại gọn hơn, nhưng ý nghĩa kiểu tham số hóa và nguyên tắc an toàn kiểu từ Java 5 vẫn giữ nguyên.

### Tài liệu tham khảo

- [Java Language Specification — Section 4.5: Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5)
- [Oracle Java Tutorials — Generic Types](https://docs.oracle.com/javase/tutorial/java/generics/types.html)
- [Oracle Java Tutorials — Erasure of Generic Types](https://docs.oracle.com/javase/tutorial/java/generics/genTypes.html)
