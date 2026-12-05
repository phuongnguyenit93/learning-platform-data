# Nguyên tắc nguồn cung cấp và nơi tiếp nhận dữ liệu theo PECS

## 1. Mục tiêu và bối cảnh

**PECS** là quy tắc thiết kế API generic trong Java: **Producer Extends, Consumer Super** — *nguồn cung cấp giá trị dùng `? extends T`, nơi tiếp nhận giá trị dùng `? super T`*. Quy tắc này giúp phương thức làm việc với các collection hoặc thành phần có kiểu liên quan theo quan hệ kế thừa, trong khi trình biên dịch vẫn kiểm tra tính an toàn kiểu.

Wildcard và generic là những nền tảng được giới thiệu từ Java 5, vẫn được dùng rộng rãi trong các API như `Collection`, `Comparator`, `Function` và `Collections` của Java hiện đại. Bài học thuộc chương **Wildcard** của module `JAVA_VERSION_JAVA5` và tập trung vào kiến thức còn hữu ích trong thực tế.

Học xong bài này, bạn có thể:

- Giải thích vì sao `List<Integer>` không tự động là `List<Number>`.
- Phân biệt vai trò **producer** (nguồn đọc giá trị) và **consumer** (đích ghi giá trị) trong một API.
- Chọn `? extends T`, `? super T`, `?` hoặc `T` phù hợp với thao tác đọc, ghi và mối liên hệ kiểu.
- Thiết kế một phương thức sao chép dữ liệu từ collection con sang collection cha với an toàn kiểu.
- Nhận biết các trường hợp PECS áp dụng cho `Comparator`, `Function`, `Consumer`, `Supplier` và các API tiêu chuẩn.
- Tránh hiểu lầm rằng wildcard tạo ra một danh sách bất biến hoặc có thể thêm mọi loại dữ liệu.

## 2. Vấn đề gốc: generic trong Java là bất biến

Giả sử `Integer` là một kiểu con của `Number`:

~~~java
Integer integer = 5;
Number number = integer; // Hợp lệ: gán đối tượng Integer cho biến Number.
~~~

Nhưng điều tương tự **không áp dụng trực tiếp** cho kiểu generic:

~~~java
import java.util.List;

List<Integer> integers = List.of(1, 2, 3);

// List<Number> numbers = integers; // Lỗi biên dịch.
~~~

Lý do là `List<T>` **bất biến** (*invariant*) theo tham số kiểu `T`. Nếu phép gán trên được cho phép, mã có thể đưa một `Double` vào danh sách vốn chỉ được phép chứa `Integer`:

~~~java
// Giả sử List<Integer> được xem như List<Number>:
// List<Number> numbers = integers;
// numbers.add(3.14); // Sai về hợp đồng List<Integer>.
~~~

Để chấp nhận các danh sách có kiểu phần tử khác nhau mà không làm mất an toàn kiểu, Java cung cấp **wildcard có giới hạn**:

- `List<? extends Number>`: một danh sách có kiểu phần tử *nào đó* là `Number` hoặc kiểu con của `Number`.
- `List<? super Integer>`: một danh sách có kiểu phần tử *nào đó* là `Integer` hoặc kiểu cha của `Integer`.

Hai kiểu này không đồng nghĩa với `List<Number>`. Chúng biểu diễn **những điều ta biết và không biết** về kiểu phần tử của đối tượng được truyền vào.

## 3. Producer: nguồn cung cấp — dùng `? extends T`

Một **producer** là nguồn mà phương thức cần **lấy** giá trị ra để sử dụng. Khi kiểu cụ thể của nguồn có thể là `T` hoặc kiểu con của `T`, khai báo `? extends T` thường hợp lý.

Ví dụ, tính tổng các giá trị số:

~~~java
import java.util.List;
import java.util.Objects;

static double sum(Iterable<? extends Number> source) {
    Objects.requireNonNull(source, "source");
    double total = 0.0;
    for (Number value : source) {
        total += Objects.requireNonNull(value, "element").doubleValue();
    }
    return total;
}

double a = sum(List.of(1, 2, 3));        // List<Integer> -> 6.0
double b = sum(List.of(1.5, 2.5));      // List<Double>  -> 4.0
double c = sum(List.<Number>of(1, 2.5)); // List<Number> -> 3.5
~~~

Trong chữ ký `Iterable<? extends Number>`, trình biên dịch biết **mỗi phần tử đọc ra đều dùng được như `Number`**, nên có thể gọi `doubleValue()`. Phương thức không yêu cầu mọi nguồn đều có kiểu phần tử chính xác là `Number`.

### Tại sao không thể tự do thêm phần tử?

~~~java
List<Integer> ints = new java.util.ArrayList<>(List.of(1, 2));
List<? extends Number> source = ints;

Number first = source.get(0); // Đọc được dưới dạng Number.

// source.add(3);    // Lỗi biên dịch.
// source.add(3.14); // Lỗi biên dịch.
// source.add((Number) 3); // Vẫn lỗi.
~~~

Kiểu phần tử thực tế phía sau `source` có thể là `Integer`, `Double` hoặc một lớp con khác của `Number`. Trình biên dịch không biết kiểu nào; vì vậy việc đưa một đối tượng `Number` bất kỳ vào sẽ không an toàn.

Với `Collection<? extends T>`, có thể gọi `add(null)` vì `null` tương thích với mọi kiểu tham chiếu; đồng thời những thao tác như `clear()` hoặc `remove(...)` vẫn có thể làm thay đổi collection nếu implementation hỗ trợ. Do đó, **`? extends T` không có nghĩa collection bất biến**; nó chỉ giới hạn những giá trị không null có thể thêm thông qua kiểu tham chiếu này. Muốn cung cấp danh sách bất biến, hãy chọn API/implementation có hợp đồng bất biến riêng.

## 4. Consumer: nơi tiếp nhận — dùng `? super T`

Một **consumer** là nơi phương thức cần **đưa** các giá trị kiểu `T` vào. Nếu đích có thể lưu `T` hoặc các đối tượng thuộc kiểu con của `T`, kiểu phần tử của đích có thể là `T` hay một **kiểu cha** của `T`. Ta dùng `? super T`.

Ví dụ, thêm một số nguyên mặc định:

~~~java
import java.util.Collection;

static void appendDefaults(Collection<? super Integer> destination) {
    destination.add(10);
    destination.add(20);
}

List<Integer> integers = new java.util.ArrayList<>();
List<Number> numbers = new java.util.ArrayList<>();
List<Object> objects = new java.util.ArrayList<>();

appendDefaults(integers); // Hợp lệ: đích nhận Integer.
appendDefaults(numbers);  // Hợp lệ: đích nhận Number.
appendDefaults(objects);  // Hợp lệ: đích nhận Object.

// appendDefaults(new ArrayList<Double>()); // Lỗi: Double không là kiểu cha của Integer.
~~~

Một `Collection<Number>` nhận được `Integer` vì `Integer extends Number`. Một `Collection<Object>` cũng vậy vì mọi `Integer` đều là `Object`. **Đích không bắt buộc là `Collection<Integer>`**.

### Đọc từ `? super T` cho ra kiểu nào?

~~~java
List<? super Integer> destination = new java.util.ArrayList<Number>();
destination.add(7); // Có thể ghi Integer.

Object value = destination.get(0); // Đọc an toàn dưới dạng Object.
// Integer number = destination.get(0); // Lỗi biên dịch.
~~~

Biến `destination` có thể trỏ đến `List<Integer>`, `List<Number>` hoặc `List<Object>`. Vì thế, kết quả đọc từ nó chỉ được đảm bảo dưới dạng `Object` (trừ khi có thông tin kiểu bổ sung); không được tự suy luận rằng phần tử luôn là `Integer`.

Ngoài kiểu `Integer`, có thể thêm **kiểu con của Integer** nếu tồn tại; nhưng `Integer` là lớp `final` nên không có lớp con. Với các kiểu không `final`, ví dụ `Animal` và `Dog extends Animal`, `Collection<? super Animal>` có thể nhận cả đối tượng `Animal` lẫn `Dog`. Điều không thể làm là thêm một kiểu cha bất kỳ, chẳng hạn `Number`, vào `Collection<? super Integer>`: đích thực tế có thể là `Collection<Integer>`.

## 5. So sánh hai hướng bằng một bảng

| Khai báo | Những collection phù hợp (ví dụ) | Đọc an toàn | Thêm giá trị không null |
| --- | --- | --- | --- |
| `List<Number>` | `List<Number>` | `Number` | `Number` hoặc kiểu con |
| `List<? extends Number>` | `List<Integer>`, `List<Double>`, `List<Number>` | `Number` | Không thể thêm tùy ý |
| `List<? super Integer>` | `List<Integer>`, `List<Number>`, `List<Object>` | `Object` | `Integer` |
| `List<?>` | `List<String>`, `List<Integer>`, … | `Object` | Không thể thêm tùy ý |

Quy tắc dễ nhớ:

~~~text
Nguồn cung cấp phần tử T   ──đọc──▶  phương thức
Iterable<? extends T>

Phương thức              ──ghi T──▶  nơi tiếp nhận
Collection<? super T>
~~~

Từ **producer** và **consumer** mô tả **vai trò của thành phần đối với giá trị `T`**, không phải bản thân tham số đó là tham số đầu vào hay đầu ra của phương thức. Ví dụ, một `Comparator` được truyền **vào** phương thức sắp xếp nhưng lại là **consumer** vì nó *nhận* các đối tượng `T` để so sánh.

## 6. Ví dụ hoàn chỉnh: sao chép an toàn từ nguồn sang đích

Sao chép từ `List<Integer>` vào `List<Number>` là tình huống điển hình cần kết hợp cả hai nửa của PECS.

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public final class PecsDemo {
    private PecsDemo() {}

    // Đọc từ nguồn, ghi T vào đích.
    public static <T> void copyAll(
            Iterable<? extends T> source,
            Collection<? super T> destination) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(destination, "destination");
        for (T element : source) {
            destination.add(element);
        }
    }

    // Producer chỉ cung cấp Number hoặc các kiểu con.
    public static double sum(Iterable<? extends Number> source) {
        Objects.requireNonNull(source, "source");
        double total = 0.0;
        for (Number number : source) {
            total += Objects.requireNonNull(number, "number").doubleValue();
        }
        return total;
    }

    // Consumer nhận Integer (hoặc kiểu con tương thích).
    public static void appendDefaults(Collection<? super Integer> destination) {
        Objects.requireNonNull(destination, "destination");
        destination.add(10);
        destination.add(20);
    }

    // values sản xuất T; comparator tiêu thụ T.
    public static <T> T greatest(
            List<? extends T> values,
            Comparator<? super T> comparator) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(comparator, "comparator");
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách rỗng");
        }
        T best = values.get(0);
        for (int i = 1; i < values.size(); i++) {
            T candidate = values.get(i);
            if (comparator.compare(candidate, best) > 0) {
                best = candidate;
            }
        }
        return best;
    }

    public static void main(String[] args) {
        List<Integer> ids = List.of(1, 2, 3);
        List<Double> rates = List.of(1.5, 2.5);
        List<Number> numbers = new ArrayList<>();

        copyAll(ids, numbers);      // Nguồn Integer, đích Number.
        appendDefaults(numbers);   // Đích Number nhận Integer.
        copyAll(rates, numbers);    // Nguồn Double, đích Number.

        System.out.println(numbers); // [1, 2, 3, 10, 20, 1.5, 2.5]
        System.out.println(sum(ids)); // 6.0

        Comparator<Number> byNumericValue =
                Comparator.comparingDouble(Number::doubleValue);
        Integer greatestId = greatest(ids, byNumericValue);
        System.out.println(greatestId); // 3
    }
}
~~~

Lưu thành `PecsDemo.java` và chạy với JDK hiện đại:

~~~bash
javac PecsDemo.java
java PecsDemo
~~~

### Đọc kỹ chữ ký `copyAll`

~~~java
public static <T> void copyAll(
        Iterable<? extends T> source,
        Collection<? super T> destination)
~~~

1. `<T>` khai báo một tham số kiểu **của phương thức**; `T` là kiểu chung được suy luận từ các đối số và ngữ cảnh hợp lệ.
2. `Iterable<? extends T> source` bảo đảm đọc các phần tử dưới dạng `T`. Nguồn có thể giữ `T` hoặc một kiểu con của `T`.
3. `Collection<? super T> destination` bảo đảm có thể thêm một giá trị `T` vào đích. Đích có thể là collection của `T` hoặc kiểu cha của `T`.
4. Trong vòng lặp, mỗi `element` được dùng như `T`; lời gọi `destination.add(element)` được trình biên dịch xác nhận an toàn.
5. Phương thức hoạt động với `List<Integer> -> List<Number>`, `List<Integer> -> List<Object>`, `List<Double> -> List<Number>` và các cặp nguồn/đích tương thích khác mà không cần cast.

Lớp `List` là một `Iterable` và `Collection`, nên có thể dùng cho cả nguồn và đích. Sử dụng `Iterable` ở tham số nguồn giúp nhận thêm những cấu trúc dữ liệu chỉ hỗ trợ duyệt; sử dụng `Collection` ở đích yêu cầu thao tác `add`.

**Giới hạn quan trọng:** `copyAll` chỉ mô tả **an toàn kiểu**. Nó không đảm bảo đích có thể sửa, không tự xử lý tính đồng thời hay giao dịch, và không tự bảo vệ tình huống nguồn/đích cùng một collection khi đang duyệt và thêm. Ví dụ `List.of(...)` là danh sách không hỗ trợ thêm phần tử, nên không dùng làm đích ghi. Nếu nguồn và đích trùng nhau, hãy xác định rõ hành vi hoặc sao chép nguồn trước.

## 7. PECS trong API tiêu chuẩn của Java

### 7.1. `Collection.addAll(Collection<? extends E>)`

Một collection có kiểu phần tử `E` có thể nhận phần tử từ nguồn có kiểu `E` hoặc kiểu con:

~~~java
List<Integer> ints = List.of(1, 2, 3);
List<Number> numbers = new ArrayList<>();

numbers.addAll(ints); // Hợp lệ nhờ tham số Collection<? extends Number>.
~~~

Ở đây, `addAll` nhìn collection đối số như **producer** của phần tử cần thêm; kiểu `E` thuộc collection đích.

### 7.2. `Collections.copy` có cả nguồn và đích

API chuẩn có chữ ký (rút gọn):

~~~java
public static <T> void copy(
        List<? super T> destination,
        List<? extends T> source);
~~~

Cách dùng:

~~~java
List<Number> destination =
        new ArrayList<>(List.of(0, 0, 0));
List<Integer> source = List.of(5, 6, 7);

java.util.Collections.copy(destination, source);
System.out.println(destination); // [5, 6, 7]
~~~

**Lưu ý khác biệt với `copyAll`:** `Collections.copy` dùng `set` để **ghi đè vị trí hiện có**, nên danh sách đích phải có ít nhất bằng số phần tử danh sách nguồn; chỉ tạo `new ArrayList<>(3)` là chưa đủ vì đó mới là dung lượng (*capacity*), không phải kích thước (*size*). Nếu cần **nối thêm**, dùng `addAll` hoặc một phương thức như `copyAll`.

### 7.3. `Comparator<? super T>` là consumer

`Comparator<T>` nhận hai giá trị kiểu `T` để so sánh. Vì vậy, API sắp xếp thường nhận `Comparator<? super T>`:

~~~java
List<Integer> scores = new ArrayList<>(List.of(12, 3, 20));
Comparator<Number> byNumericValue =
        Comparator.comparingDouble(Number::doubleValue);

scores.sort(byNumericValue); // Hợp lệ: Comparator<Number> xử lý được Integer.
System.out.println(scores); // [3, 12, 20]
~~~

Mặc dù comparator là đối số truyền vào `sort`, xét theo **giá trị kiểu `T`**, nó là *consumer*. Quy tắc PECS dựa trên luồng giá trị, không dựa trên chiều truyền đối số tại lời gọi.

### 7.4. `Function<? super S, ? extends R>` kết hợp hai vai trò

Một hàm chuyển đổi **nhận** giá trị kiểu `S` và **trả về** giá trị kiểu `R`:

~~~java
import java.util.function.Function;

static <S, R> List<R> transform(
        Iterable<? extends S> source,
        Function<? super S, ? extends R> mapper) {
    Objects.requireNonNull(source, "source");
    Objects.requireNonNull(mapper, "mapper");
    List<R> result = new ArrayList<>();
    for (S item : source) {
        result.add(mapper.apply(item));
    }
    return result;
}

List<Integer> numbers = List.of(2, 4, 6);
Function<Number, String> format = Object::toString;
List<String> formatted = transform(numbers, format);
System.out.println(formatted); // [2, 4, 6]
~~~

`Function<? super S, ? extends R>` nói rằng mapper có thể **tiêu thụ `S`** và **cung cấp `R`**. Đây là dạng PECS trên giao diện hàm, không riêng collection. Những khai báo tương tự rất phổ biến ở `Stream.map`, `Optional.map` và các API nhận lambda.

## 8. Chọn giữa `T`, `?`, `? extends T` và `? super T`

Không phải lúc nào wildcard cũng tốt hơn tham số kiểu cụ thể. Hãy chọn theo hợp đồng mà phương thức cần thể hiện.

| Nhu cầu API | Kiểu tham số nên cân nhắc | Vì sao |
| --- | --- | --- |
| Chỉ duyệt một danh sách bất kỳ và in phần tử | `List<?>` | Không cần biết hoặc giữ kiểu phần tử |
| Chỉ đọc các số để tính toán | `Iterable<? extends Number>` | Chấp nhận Integer, Double, Number |
| Thêm các giá trị Integer vào đích | `Collection<? super Integer>` | Cho phép đích của Integer, Number, Object |
| Chuyển dữ liệu từ nguồn sang đích | `<T> copy(Iterable<? extends T>, Collection<? super T>)` | Liên hệ an toàn kiểu hai tham số |
| Đọc và ghi giá trị cùng một kiểu cụ thể trong một collection | `List<T>` | Giữ khả năng đọc/ghi theo đúng kiểu `T` |
| Nhận phép so sánh các giá trị `T` | `Comparator<? super T>` | Comparator của kiểu cha cũng so sánh được `T` |
| Nhận hàm đổi `S` thành `R` | `Function<? super S, ? extends R>` | Đầu vào là consumer, đầu ra là producer |

Ví dụ một phương thức cần đọc rồi ghi lại **cùng một kiểu**:

~~~java
static <T> void replaceFirst(List<T> values, T replacement) {
    if (!values.isEmpty()) {
        values.set(0, replacement);
    }
}

List<String> names = new ArrayList<>(List.of("An", "Bình"));
replaceFirst(names, "Lan");
~~~

`List<T>` phù hợp ở đây vì phương thức phải ghi giá trị kiểu `T` vào collection. Sử dụng `List<? extends T>` sẽ không cho phép `set(0, replacement)`: kiểu phần tử thực tế của wildcard không xác định.

Trong một số trường hợp, phương thức chỉ đọc rồi lấy ra phần tử mà không cần giữ quan hệ kiểu với nơi khác:

~~~java
static void printAll(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
~~~

`List<?>` ngắn gọn và đúng mục đích. Khai báo `<T> void printAll(List<T>)` vẫn hợp lệ nhưng không cung cấp thêm mối quan hệ kiểu nào có giá trị cho người gọi.

## 9. Những hiểu lầm thường gặp

### 9.1. “`? extends T` là collection chỉ đọc tuyệt đối”

Không chính xác. Nó **ngăn việc thêm tùy ý các phần tử không null bằng lời gọi như `add(T)`**. Tùy implementation, vẫn có thể gọi `clear`, `remove` hoặc `add(null)`. Muốn bất biến, hãy dùng danh sách bất biến hoặc cơ chế bảo vệ dữ liệu phù hợp.

### 9.2. “`? super T` đọc được ra kiểu `T`”

Không. Đọc từ `List<? super Integer>` chỉ được bảo đảm là `Object` vì collection thực có thể là `List<Object>`. Muốn lấy ra `Integer` cần thông tin kiểu khác hoặc cách thiết kế API phù hợp.

### 9.3. “`? extends Number` nhận được cả `List<Object>`”

Sai. `Object` là **kiểu cha** của `Number`, không phải kiểu con của `Number`. `List<Object>` phù hợp với `List<? super Number>`, còn `List<? extends Number>` phù hợp với `List<Number>` và các danh sách kiểu con của `Number`.

### 9.4. “PECS chỉ dùng khi copy collection”

PECS cũng áp dụng cho callback/function:

~~~java
java.util.function.Consumer<? super Integer> sink;
java.util.function.Supplier<? extends Number> source;
java.util.function.Function<? super Integer, ? extends Number> mapper;
~~~

`Consumer` nhận giá trị; `Supplier` trả giá trị; `Function` vừa nhận vừa trả. Hãy xem vai trò của kiểu `T` trong **phương thức của interface**, thay vì chỉ xem tên interface.

### 9.5. “Chỉ cần ép kiểu là thay được wildcard”

Ép kiểu thô hoặc sử dụng raw type có thể khiến kiểm tra an toàn kiểu bị trì hoãn đến runtime, dẫn tới `ClassCastException` hoặc dữ liệu sai kiểu trong collection. Khi có thể mô tả quan hệ kiểu bằng `? extends T` / `? super T`, hãy để trình biên dịch kiểm tra thay vì thêm ép kiểu không kiểm chứng.

## 10. Wildcard capture: khi cần giữ chính xác kiểu chưa biết

Với `List<?>`, ta không biết kiểu phần tử cụ thể, nhưng đôi khi vẫn muốn **đọc một phần tử và ghi lại chính phần tử đó vào cùng danh sách**. Tham số kiểu của phương thức trợ giúp có thể *capture* wildcard:

~~~java
static void swapFirstTwo(List<?> values) {
    swapCaptured(values);
}

private static <T> void swapCaptured(List<T> values) {
    if (values.size() < 2) {
        return;
    }
    T first = values.get(0);
    values.set(0, values.get(1));
    values.set(1, first);
}

List<String> letters = new ArrayList<>(List.of("A", "B"));
swapFirstTwo(letters);
System.out.println(letters); // [B, A]
~~~

`swapCaptured` không cần biết kiểu cụ thể là `String` hay `Integer`, nhưng nó biết cả hai phần tử thuộc cùng một kiểu `T` của danh sách trong lời gọi này. Đây là ví dụ cho thấy **PECS là hướng dẫn lựa chọn wildcard theo vai trò**; khi cần đọc và ghi đúng cùng một kiểu chưa biết, một phương thức generic trợ giúp có thể diễn đạt hợp đồng tốt hơn.

`Collections.swap(List<?>, int, int)` của Java đã cung cấp thao tác hoán đổi cho danh sách có thể sửa; đoạn trên chỉ minh họa nguyên lý capture, không có ý định thay thế API chuẩn.

## 11. Bài tập thực hành

### Bài 1 — Xác định hướng dữ liệu

Cho các lời gọi:

~~~java
List<Integer> integers = List.of(1, 2, 3);
List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

copyAll(integers, numbers); // (1)
copyAll(integers, objects); // (2)
copyAll(numbers, objects);  // (3)
// copyAll(objects, integers); // (4): có biên dịch không?
~~~

**Gợi ý:** (1)–(3) hợp lệ vì dữ liệu nguồn có thể thêm vào đích. (4) không hợp lệ: dữ liệu `Object` tùy ý không thể ghi an toàn vào `List<Integer>`.

### Bài 2 — Đọc và ghi với wildcard

Dự đoán kết quả biên dịch:

~~~java
List<? extends Number> source = List.of(1, 2, 3);
Number a = source.get(0);       // (1)
// source.add(4);               // (2)

List<? super Integer> sink = new ArrayList<Number>();
sink.add(5);                    // (3)
Object b = sink.get(0);         // (4)
// Integer c = sink.get(0);     // (5)
~~~

**Đáp án:** (1), (3), (4) hợp lệ; (2), (5) không hợp lệ vì kiểu phần tử thực của wildcard không đủ cụ thể cho những thao tác ấy.

### Bài 3 — Thiết kế API linh hoạt

Viết `static <T> void transfer(Iterable<? extends T> source, Collection<? super T> destination)` để chuyển các phần tử từ nguồn sang đích bằng `add`. Kiểm tra với `List<String> -> List<CharSequence>` và `List<Integer> -> List<Number>`. Nếu mục tiêu là **di chuyển** (xóa từ nguồn sau khi thêm), cần thiết kế hợp đồng về mutability, thất bại giữa chừng và iterator; chữ ký trên mới chỉ thể hiện khả năng **sao chép/đọc–ghi**.

### Bài 4 — Chọn wildcard cho callback

Hoàn thiện chữ ký:

~~~java
static <T, R> List<R> convertAll(
        Iterable<? extends T> input,
        java.util.function.Function<? super T, ? extends R> converter) {
    List<R> result = new ArrayList<>();
    for (T item : input) {
        result.add(converter.apply(item));
    }
    return result;
}
~~~

Giải thích vì sao input và kết quả của converter dùng `extends`, còn tham số đầu vào của converter dùng `super`. Thử converter `Function<Number, String>` với đầu vào `List<Integer>` và kết quả `List<String>`.

### Bài 5 — Hiểu đúng `Collections.copy`

Vì sao đoạn dưới đây ném lỗi khi chạy, dù kiểu generic đều hợp lệ?

~~~java
List<Number> destination = new ArrayList<>();
List<Integer> source = List.of(1, 2, 3);
// Collections.copy(destination, source); // IndexOutOfBoundsException.
~~~

**Đáp án:** `Collections.copy` thay thế các vị trí hiện có trong đích; `destination.size() == 0`, không đủ chỗ để ghi ba giá trị. Cần chuẩn bị danh sách đích có ít nhất ba phần tử hoặc dùng `destination.addAll(source)` để nối thêm.

## 12. Ghi nhớ và áp dụng

**PECS = Producer Extends, Consumer Super.**

- Nếu API **đọc các phần tử kiểu `T` từ một nguồn**, cân nhắc `? extends T`.
- Nếu API **đưa các phần tử kiểu `T` vào một đích**, cân nhắc `? super T`.
- Nếu API cần **đọc và ghi theo đúng một kiểu phần tử xác định**, cân nhắc `T` hoặc generic helper để giữ quan hệ kiểu.
- Nếu kiểu phần tử hoàn toàn không quan trọng cho công việc chỉ quan sát, `?` thường là lựa chọn rõ ràng.
- Wildcard chỉ kiểm tra kiểu; khả năng sửa collection, thứ tự, đồng thời và chính sách lỗi phụ thuộc hợp đồng API/implementation.

Trong Java hiện đại, áp dụng PECS cho collection và functional interface giúp phương thức tái sử dụng tốt hơn với nhiều kiểu dữ liệu, đồng thời tránh ép kiểu thủ công và giữ việc kiểm tra lỗi ngay lúc biên dịch.
