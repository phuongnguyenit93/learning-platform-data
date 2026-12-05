# Generics và vấn đề an toàn kiểu khi tái sử dụng mã

## 1. Vì sao generics quan trọng?

**Generics (kiểu tổng quát)** được đưa vào Java 5 để một lớp, giao diện hoặc phương thức có thể làm việc với nhiều kiểu dữ liệu mà vẫn giữ được thông tin kiểu khi biên dịch. Đây là nền tảng vẫn được dùng thường xuyên trong Java hiện đại: `List<String>`, `Map<String, Integer>`, `Optional<User>`, `Comparable<T>` hay các API bất đồng bộ như `Future<Result>` đều dựa trên generics.

Vấn đề generics giải quyết gồm hai phần có quan hệ chặt chẽ:

1. **Tái sử dụng mã:** viết một cấu trúc dữ liệu hoặc thuật toán một lần, dùng với nhiều kiểu khác nhau.
2. **An toàn kiểu:** trình biên dịch kiểm tra kiểu được đưa vào và lấy ra, giúp phát hiện lỗi sớm thay vì đợi đến lúc chạy mới gặp `ClassCastException`.

Ví dụ, một danh sách tên người dùng nên chỉ chứa `String`. Nếu vô tình thêm một `Integer`, ta muốn biết ngay khi biên dịch, trước khi lỗi lọt vào môi trường chạy.

### Mục tiêu sau bài học

- Giải thích được vì sao dùng `Object` hoặc *raw type* làm mất bảo đảm an toàn kiểu.
- Khai báo và sử dụng lớp, giao diện, phương thức generic.
- Phân biệt tham số kiểu (`T`) với đối số kiểu (`String`, `User`), hiểu tính bất biến (*invariance*) của generic.
- Chọn đúng `? extends T`, `? super T` và `?` cho API tái sử dụng.
- Hiểu giới hạn do *type erasure* và tránh các lỗi phổ biến khi phối hợp với mã cũ.

## 2. Trước và sau generics: lỗi được phát hiện ở đâu?

Trước khi có generics, mã làm việc với collection thường dùng kiểu `Object` hoặc `List` không khai báo kiểu phần tử:

```java
import java.util.ArrayList;
import java.util.List;

List names = new ArrayList(); // Raw type: ví dụ minh họa cách viết không an toàn
names.add("An");
names.add(42);               // Biên dịch được, dù không phải tên

String first = (String) names.get(0);  // Phải ép kiểu
String second = (String) names.get(1); // ClassCastException khi chạy
```

`List` có thể chứa nhiều kiểu mà trình biên dịch không biết ý định của người viết. Lỗi chỉ xuất hiện khi một phần tử được ép về kiểu sai.

Với generics, **kiểu phần tử là một phần của hợp đồng API**:

```java
List<String> names = new ArrayList<>();
names.add("An");
names.add("Bình");
// names.add(42); // Lỗi biên dịch: Integer không thể thêm vào List<String>

String first = names.get(0); // Không cần ép kiểu thủ công
```

`List<String>` cho biết các thao tác `add` nhận `String` và `get` trả về `String` ở góc nhìn của trình biên dịch. Dấu `<>` khi khởi tạo là *diamond operator*, được bổ sung từ Java 7; đây là cú pháp thông dụng trong Java hiện đại. Nếu viết đúng cú pháp Java 5, ta dùng `new ArrayList<String>()`.

**Điểm cốt lõi:** generics cung cấp kiểm tra an toàn kiểu chủ yếu **tại thời điểm biên dịch**. Nó không tự kiểm chứng dữ liệu từ JSON, cơ sở dữ liệu, mạng hay một nguồn chưa được kiểm tra kiểu ở thời điểm chạy.

## 3. Khai báo lớp generic để tái sử dụng

Thay vì viết `StringBox`, `IntegerBox`, `UserBox` có cùng một cấu trúc, ta dùng **tham số kiểu** `T`:

```java
public final class Box<T> {
    private final T value;

    public Box(T value) {
        this.value = value;
    }

    public T getValue() {
        return value;
    }
}
```

Lớp `Box<T>` được viết một lần. Khi sử dụng, `T` được thay bằng **đối số kiểu** cụ thể:

```java
Box<String> greeting = new Box<>("Xin chào");
String text = greeting.getValue();

Box<Integer> count = new Box<>(12);
int number = count.getValue(); // Integer tự unbox thành int

// Box<String> invalid = new Box<>(12); // Lỗi biên dịch
```

Sự khác nhau cần nhớ:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Tham số kiểu (*type parameter*) | `T` trong `class Box<T>` | Biến đại diện cho một kiểu ở phần khai báo. |
| Đối số kiểu (*type argument*) | `String` trong `Box<String>` | Kiểu cụ thể được cung cấp khi dùng lớp. |
| Kiểu tham số hóa (*parameterized type*) | `Box<Integer>` | Kiểu generic đã được chỉ định đối số kiểu. |
| Raw type | `Box` | Bỏ qua đối số kiểu; tương thích với mã cũ nhưng mất kiểm tra kiểu cần thiết. |

Các tên `T` (*type*), `E` (*element*), `K` (*key*), `V` (*value*), `R` (*result*) chỉ là quy ước đặt tên. Với nhiều tham số kiểu, có thể khai báo `Pair<K, V>` hoặc `Repository<ID, Entity>`; mỗi tham số có vai trò độc lập.

Generics cũng áp dụng cho **giao diện** và lớp triển khai:

```java
interface Store<ID, E> {
    E findById(ID id);
    void save(ID id, E entity);
}

// Một API có thể chọn Store<Long, User> hoặc Store<String, Product>
```

Việc tách `ID` và `E` khiến trình biên dịch ngăn việc truyền nhầm kiểu mã định danh hoặc kiểu thực thể, trong khi thiết kế giao diện vẫn tái sử dụng được.

## 4. Phương thức generic: tái sử dụng thuật toán

Không cần cả lớp là generic mới có thể viết phương thức generic. Ta khai báo tham số kiểu **trước kiểu trả về** của phương thức:

```java
import java.util.List;
import java.util.NoSuchElementException;

public static <T> T first(List<T> items) {
    if (items.isEmpty()) {
        throw new NoSuchElementException("Danh sách trống");
    }
    return items.get(0);
}
```

Khi gọi:

```java
String name = first(List.of("An", "Bình"));
Integer score = first(List.of(8, 9, 10));

// String wrong = first(List.of(8, 9)); // Lỗi biên dịch: kết quả là Integer
```

Trình biên dịch **suy luận `T` từ đối số**: `String` cho lời gọi thứ nhất, `Integer` cho lời gọi thứ hai. `List.of(...)` là API tạo danh sách không sửa đổi được, có từ Java 9; có thể thay bằng `Arrays.asList(...)` khi làm việc với phiên bản cũ hơn.

Chú ý sự khác biệt:

```java
public static <T> T first(List<T> items) { /* ... */ } // Khai báo T
public static void printAll(List<?> items) { /* ... */ } // Không khai báo T
```

Chỉ viết `<T>` khi phương thức cần đặt tên và **liên hệ nhiều vị trí kiểu**, chẳng hạn kiểu tham số với kiểu trả về, hoặc kiểu nguồn với kiểu đích. Nếu chỉ cần nhận danh sách thuộc một kiểu bất kỳ và không dùng mối liên hệ đó, wildcard `?` thường rõ hơn.

## 5. Ràng buộc kiểu (*bounded type parameters*)

Một tham số kiểu không ràng buộc như `T` chỉ bảo đảm các thao tác có trên `Object`. Muốn gọi phương thức đặc trưng của một họ kiểu, cần ràng buộc bằng `extends`:

```java
public static <T extends Number> double sum(List<T> numbers) {
    double total = 0;
    for (T n : numbers) {
        total += n.doubleValue();
    }
    return total;
}

double a = sum(List.of(1, 2, 3));     // T là Integer
double b = sum(List.of(1.5, 2.5));   // T là Double
// sum(List.of("a", "b"));            // Lỗi biên dịch
```

`T extends Number` ở đây có nghĩa là `T` phải là `Number` hoặc kiểu con của `Number`; từ khóa `extends` cũng được dùng khi ràng buộc bằng interface. Có thể chỉ định nhiều ràng buộc, ví dụ `<T extends Number & Comparable<T>>`; nếu có ràng buộc lớp thì lớp phải đứng trước các interface.

**Khi nào dùng ràng buộc?** Khi thuật toán thật sự cần khả năng mà kiểu giới hạn cung cấp. Tránh thêm giới hạn nếu thuật toán không cần, vì giới hạn không cần thiết làm giảm khả năng tái sử dụng API.

## 6. Tại sao `List<Integer>` không phải `List<Number>`?

Mặc dù `Integer` là kiểu con của `Number`, **`List<Integer>` không phải kiểu con của `List<Number>`**. Generics của Java mặc định có tính **bất biến** (*invariant*):

```java
List<Integer> integers = new ArrayList<>();
// List<Number> numbers = integers; // Lỗi biên dịch
```

Nếu phép gán trên được cho phép, đoạn mã sau sẽ phá vỡ lời hứa rằng `integers` chỉ chứa `Integer`:

```java
// Giả sử List<Integer> gán được cho List<Number> (thực tế không được):
// numbers.add(3.14); // Double hợp lệ trong List<Number>
// Integer n = integers.get(0); // Danh sách ban đầu có thể chứa Double
```

Để một API dùng được với các biến thể kiểu mà vẫn an toàn, Java cung cấp **wildcard**.

### `? extends T`: nhận dữ liệu từ nhiều kiểu con

```java
public static double total(List<? extends Number> numbers) {
    double result = 0;
    for (Number n : numbers) {
        result += n.doubleValue();
    }
    return result;
}

total(List.of(1, 2, 3));       // List<Integer>
total(List.of(1.5, 2.5));     // List<Double>
```

`List<? extends Number>` có thể tham chiếu một danh sách phần tử kiểu `Number` **hoặc một kiểu con chưa biết**. Ta đọc phần tử ra như `Number` được, nhưng không thể thêm một `Integer`, `Double` hay `Number` bất kỳ: kiểu phần tử thật có thể là một kiểu con khác. (`null` là ngoại lệ có thể thêm vào, nhưng không hữu ích cho mục đích này.)

### `? super T`: đưa dữ liệu vào nơi nhận kiểu rộng hơn

```java
public static void addDefaultScores(List<? super Integer> destination) {
    destination.add(0);
    destination.add(10);
}

List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();
addDefaultScores(numbers);
addDefaultScores(objects);
```

`List<? super Integer>` chấp nhận `List<Integer>`, `List<Number>` và `List<Object>`. Ta thêm `Integer` an toàn vì mỗi kiểu đích đều nhận được `Integer`. Ngược lại, khi lấy phần tử ra, kiểu duy nhất luôn được bảo đảm là `Object`.

### Quy tắc PECS

**Producer Extends, Consumer Super (PECS)** là cách nhớ hướng lưu chuyển dữ liệu:

| Nhu cầu của phương thức | Kiểu nên cân nhắc | Thao tác an toàn |
| --- | --- | --- |
| Chủ yếu **đọc** phần tử kiểu `T` từ nguồn | `? extends T` | Đọc dưới dạng `T`; không thêm giá trị `T` tùy ý. |
| Chủ yếu **ghi** phần tử kiểu `T` vào đích | `? super T` | Thêm `T`; đọc ra chỉ bảo đảm `Object`. |
| Chỉ cần duyệt/xem, không quan tâm kiểu phần tử | `?` | Đọc dưới dạng `Object`; không thêm phần tử khác `null`. |
| Cần cả đọc và ghi **chính xác cùng một `T`** | `List<T>` với `<T>` được khai báo | Liên kết kiểu đầu vào/đầu ra một cách cụ thể. |

Ví dụ tái sử dụng thuật toán sao chép phần tử giữa các kiểu danh sách tương thích:

```java
public static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    for (T element : source) {
        destination.add(element);
    }
}

List<Integer> integers = List.of(1, 2, 3);
List<Number> numbers = new ArrayList<>();
appendAll(integers, numbers); // Hợp lệ, vì Number nhận được Integer
```

Phương thức này giữ mối quan hệ an toàn giữa nguồn và đích, không cần ép kiểu và không buộc cả hai danh sách phải có cùng đối số kiểu.

### `List<?>` khác `List<Object>`

```java
public static void describe(List<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}

describe(List.of("A", "B")); // Hợp lệ
describe(List.of(1, 2));     // Hợp lệ

// void acceptObjects(List<Object> items) { ... }
// acceptObjects(List.of("A")); // Không hợp lệ: List<String> không phải List<Object>
```

`List<?>` nghĩa là danh sách có một kiểu phần tử chưa biết; `List<Object>` nghĩa là danh sách được khai báo chứa `Object`. Hai hợp đồng này khác nhau. Không tự động dùng wildcard cho mọi chỗ: kiểu trả về như `List<? extends User>` có thể gây khó cho người gọi khi họ cần sửa đổi danh sách; ưu tiên API rõ ràng và chỉ dùng wildcard khi thật sự cần tính linh hoạt.

## 7. Type erasure: an toàn kiểu khi biên dịch không đồng nghĩa giữ lại mọi kiểu lúc chạy

Java triển khai generics chủ yếu qua **type erasure** (*xóa kiểu*). Khi biên dịch, trình biên dịch kiểm tra ràng buộc kiểu, sau đó phần lớn tham số kiểu được xóa hoặc thay bằng giới hạn trên của chúng trong mã bytecode. Trình biên dịch có thể chèn phép ép kiểu cần thiết và tạo *bridge method* để bảo toàn tính đa hình.

Vì vậy, ở thời điểm chạy, một đối tượng `ArrayList<String>` không tự mang đủ thông tin để ta kiểm tra phần tử kiểu `String` bằng `instanceof List<String>`:

```java
Object value = List.of("An", "Bình");

if (value instanceof List<?>) { // Hợp lệ: chỉ kiểm tra có là List không
    List<?> items = (List<?>) value;
    System.out.println(items.size());
}

// if (value instanceof List<String>) { ... } // Không hợp lệ
```

Một số giới hạn xuất phát từ cơ chế này:

| Cách viết | Kết quả và lý do |
| --- | --- |
| `List<int>` | Không hợp lệ; đối số kiểu phải là kiểu tham chiếu. Dùng `List<Integer>` và boxing/unboxing khi cần. |
| `new T()` | Không hợp lệ; kiểu cụ thể của `T` không đủ để khởi tạo trực tiếp. Có thể truyền `Supplier<T>` hoặc factory vào API. |
| `new T[10]` | Không hợp lệ; không tạo trực tiếp mảng của tham số kiểu. Thường ưu tiên `List<T>`. |
| `new List<String>[10]` | Không hợp lệ; không tạo mảng trực tiếp của kiểu tham số hóa không *reifiable*. |
| `instanceof List<String>` | Không hợp lệ; kiểu phần tử không thể kiểm tra theo cách đó lúc chạy. Có thể dùng `instanceof List<?>`. |
| Hai overload `f(List<String>)`, `f(List<Integer>)` | Không hợp lệ trong cùng lớp; hai chữ ký xung đột sau khi xóa kiểu. |
| Trường `static T value` trong `class Box<T>` | Không hợp lệ; `T` gắn với tham số kiểu của đối tượng, trong khi trường `static` dùng chung. |

Điều này **không** có nghĩa là mọi thông tin generic biến mất khỏi tất cả metadata của chương trình: một số khai báo kiểu vẫn có thể được phản chiếu qua Reflection. Tuy nhiên, không thể dùng thông tin đó để giả định một `List<String>` bất kỳ tự kiểm tra và bảo vệ từng phần tử lúc chạy.

Nếu phải tạo một đối tượng kiểu `T` ở thời điểm chạy, nên **truyền cách tạo hoặc kiểm tra kiểu vào**, thay vì trông đợi `new T()`:

```java
import java.util.function.Supplier;

public static <T> T create(Supplier<T> factory) {
    return factory.get();
}

StringBuilder buffer = create(StringBuilder::new);
```

`Supplier<T>` và method reference là API/cú pháp từ Java 8; ví dụ cho thấy cách dùng generics phù hợp với Java hiện đại.

## 8. Nguy cơ khi trộn generic với raw type và dữ liệu chưa kiểm chứng

Raw type vẫn tồn tại để tương thích mã cũ, nhưng làm mất một phần kiểm tra kiểu và có thể dẫn tới **heap pollution**: một biến có kiểu tham số hóa trỏ tới cấu trúc chứa giá trị không đúng đối số kiểu đã khai báo.

```java
List<String> words = new ArrayList<>();
List raw = words;        // Raw type; nên tránh
raw.add(100);           // Cảnh báo gọi API thiếu kiểm tra kiểu

String word = words.get(0); // ClassCastException lúc chạy
```

Trong chương trình hiện đại, ưu tiên `List<String>` và các chữ ký generic phù hợp. Không dùng `@SuppressWarnings("unchecked")` chỉ để giấu cảnh báo khi chưa chứng minh được phép chuyển kiểu an toàn.

Kể cả không dùng raw type trực tiếp, dữ liệu bên ngoài vẫn cần được xác thực. Chẳng hạn, một JSON array có thể gồm cả chuỗi và số. Khai báo biến `List<String>` **không tự biến** dữ liệu nhận vào thành tập hợp chỉ có chuỗi; thư viện đọc dữ liệu hoặc lớp kiểm tra đầu vào phải chịu trách nhiệm xác minh nội dung.

Khi thực sự cần kiểm tra phần tử một collection không rõ kiểu, hãy duyệt qua `List<?>` và kiểm tra từng phần tử:

```java
public static List<String> requireStrings(List<?> source) {
    List<String> result = new ArrayList<>();
    for (Object item : source) {
        if (!(item instanceof String)) {
            throw new IllegalArgumentException("Phần tử không phải String");
        }
        result.add((String) item);
    }
    return result;
}
```

Đây là ranh giới quan trọng: **generics bảo vệ các lời gọi đã được biên dịch đúng kiểu; xác thực dữ liệu không tin cậy vẫn là việc riêng.**

## 9. Ví dụ tổng hợp có thể chạy trên Java hiện đại

Ví dụ sau kết hợp các ý: `List<Integer>` không gán trực tiếp được cho `List<Number>`, nhưng có thể truyền vào một thuật toán generic đọc từ nguồn và ghi sang đích an toàn. Đoạn mã dùng `List.of` (Java 9+) và diamond operator (Java 7+), đều là cú pháp còn thông dụng hiện nay.

```java
import java.util.ArrayList;
import java.util.List;

public class GenericsExample {
    static <T> void appendAll(
            List<? extends T> source,
            List<? super T> destination) {
        for (T item : source) {
            destination.add(item);
        }
    }

    static double total(List<? extends Number> values) {
        double sum = 0;
        for (Number value : values) {
            sum += value.doubleValue();
        }
        return sum;
    }

    public static void main(String[] args) {
        List<Integer> newScores = List.of(8, 9, 10);
        List<Number> history = new ArrayList<>();

        appendAll(newScores, history);
        history.add(9.5); // Number cho phép cả Integer và Double

        System.out.println(history);       // [8, 9, 10, 9.5]
        System.out.println(total(history)); // 36.5
    }
}
```

Trong ví dụ trên, `appendAll` không cần viết riêng cho `Integer`, `Double`, `Number`, hoặc các kiểu tự định nghĩa. Sự an toàn đến từ chữ ký generic của phương thức: nguồn cung cấp `T`, đích chấp nhận `T`.

## 10. Nguyên tắc áp dụng khi thiết kế API

1. **Khai báo kiểu cụ thể ở collection và kết quả trả về**, ví dụ `Map<String, List<Order>>`, thay vì `Map` hoặc `List` raw.
2. **Khai báo `<T>` khi nhiều vị trí cần cùng một quan hệ kiểu**, ví dụ `T first(List<T>)` hoặc `appendAll(List<? extends T>, List<? super T>)`.
3. **Chọn wildcard theo chiều dữ liệu:** `? extends T` khi đọc, `? super T` khi ghi, `?` khi không cần biết kiểu phần tử.
4. **Giữ hợp đồng kiểu đơn giản nhất đủ đáp ứng nhu cầu:** đừng thêm ràng buộc kiểu hoặc wildcard không cần thiết.
5. **Xử lý cảnh báo `unchecked` một cách có chủ đích:** tìm nguồn chuyển kiểu không an toàn, kiểm tra ranh giới dữ liệu và thu hẹp tối đa phạm vi thực sự cần chuyển kiểu.
6. **Không nhầm type safety với validation:** generics không thay thế kiểm tra đầu vào lúc chạy.

### Tự kiểm tra hiểu biết

**Câu 1.** Vì sao không thể gán `List<Integer>` cho `List<Number>`?

Vì generics của Java bất biến. Nếu gán được, ta có thể thêm `Double` qua biến `List<Number>` vào một danh sách được hứa là chỉ chứa `Integer`.

**Câu 2.** Hàm chỉ cần tính tổng các số trong `List<Integer>` và `List<Double>` nên nhận kiểu gì?

`List<? extends Number>` là một lựa chọn phù hợp vì hàm chỉ đọc phần tử dưới dạng `Number`. Nếu cần trả về một kiểu số cụ thể có liên hệ với tham số đầu vào, hãy cân nhắc khai báo tham số kiểu riêng.

**Câu 3.** `List<?>` có cho phép thêm một `String` không?

Không, vì kiểu phần tử thật chưa biết. Có thể duyệt và đọc từng phần tử như `Object`; `null` là ngoại lệ đối với thao tác thêm.

**Câu 4.** Sử dụng `List<String>` có loại bỏ mọi khả năng `ClassCastException` không?

Không. Raw type, chuyển kiểu không kiểm tra hoặc dữ liệu nhận từ bên ngoài có thể phá vỡ giả định kiểu; các chỗ này cần xử lý cẩn thận.

**Ghi nhớ:** giá trị dài hạn nhất của generics từ Java 5 đến nay là **tái sử dụng mã mà vẫn thể hiện và kiểm tra hợp đồng kiểu tại thời điểm biên dịch**. Các wildcard và ràng buộc kiểu giúp mở rộng khả năng tái sử dụng đó mà không đánh đổi tính an toàn kiểu trong các lời gọi hợp lệ.
