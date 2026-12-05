# Wildcard giới hạn dưới với `? super T`

## Mục tiêu học tập

Trong generics của Java, `? super T` là **wildcard có giới hạn dưới** (*lower-bounded wildcard*). Cú pháp này xuất hiện từ Java 5 và vẫn được dùng rộng rãi trong Java hiện đại, đặc biệt trong API Collections, `Comparator` và `Consumer`.

Sau bài học, bạn có thể:

- Giải thích chính xác ý nghĩa của `List<? super T>` và mối quan hệ với tính **bất biến** (*invariance*) của generic.
- Biết **kiểu giá trị nào có thể thêm** vào một collection dùng `? super T` và **kiểu nào có thể đọc** ra an toàn.
- Áp dụng quy tắc **PECS** (*Producer Extends, Consumer Super*) để thiết kế phương thức nhận nguồn và đích.
- Đọc được các chữ ký generic trong `Collections.copy`, `Comparator<? super T>` và `Consumer<? super T>`.
- Tránh những lỗi thường gặp liên quan đến việc hiểu sai “super”, cố ép kiểu dữ liệu đọc ra hoặc viết API có kiểu quá chặt.

**Phạm vi:** Bài học thuộc chương **Wildcard** của module **Java 5 trong Java hiện đại**. Các ví dụ chỉ sử dụng kiến thức còn có giá trị trong Java hiện nay. Khi ví dụ dùng API hoặc cú pháp xuất hiện sau Java 5, bài sẽ ghi rõ mốc phiên bản.

## 1. `? super T` nghĩa là gì?

Cho hệ phân cấp kiểu:

```text
Object
  └── Number
        ├── Integer
        ├── Double
        └── Long
```

Khi khai báo:

```java
List<? super Integer> destination;
```

hãy đọc là: “`destination` là một `List` có **kiểu phần tử thực tế là `Integer` hoặc một kiểu cha của `Integer`**”.

Nói chính xác hơn, trình biên dịch chưa biết đối số kiểu thật sự là gì; gọi kiểu chưa biết đó là `U`, thì ta chỉ biết **`Integer` là kiểu con của `U`** (`Integer <: U`). Trong các kiểu hợp lệ có `Integer`, `Number`, `Object` và các siêu kiểu/giao diện thích hợp khác.

Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> integerList = new ArrayList<>();
List<Number> numberList = new ArrayList<>();
List<Object> objectList = new ArrayList<>();

List<? super Integer> destination;

destination = integerList;  // Hợp lệ
destination = numberList;   // Hợp lệ
destination = objectList;   // Hợp lệ

// List<Double> doubleList = new ArrayList<>();
// destination = doubleList; // Lỗi biên dịch: Double không phải kiểu cha của Integer
```

**Điểm quan trọng:** dấu `super` mô tả quan hệ của **đối số kiểu** trong `List<...>`, không biến `List<Integer>` thành một lớp con của `List<Number>`.

Đây là hai ý hoàn toàn khác nhau:

```java
List<Number> numbers = new ArrayList<>();
List<Integer> integers = new ArrayList<>();

// numbers = integers; // Không hợp lệ: Java generics là invariant

List<? super Integer> sink = numbers; // Hợp lệ
sink = integers;                      // Cũng hợp lệ
```

Java không cho gán `List<Integer>` trực tiếp vào `List<Number>`, vì nếu làm vậy, ta có thể thêm `Double` vào một danh sách thực sự chỉ chứa `Integer`. Wildcard giải quyết nhu cầu **sử dụng danh sách theo một quan hệ kiểu được giới hạn**, mà vẫn giữ kiểm tra kiểu ở thời điểm biên dịch.

### “Giới hạn dưới” ở đây giới hạn điều gì?

Với `List<? super Integer>`, **`Integer` là giới hạn dưới của đối số kiểu chưa biết**. Điều đó **không có nghĩa** mọi phần tử đang có trong danh sách đều là `Integer`.

Ví dụ, một `List<Number>` có thể chứa cả `Double` lẫn `Integer`. Nếu tham chiếu tới danh sách đó qua `List<? super Integer>`, các phần tử `Double` vẫn tồn tại và vẫn có thể được đọc ra.

## 2. Quy tắc quan trọng nhất: thêm được `T`, đọc ra chỉ chắc chắn là `Object`

Xét ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

List<Number> actualList = new ArrayList<>();
actualList.add(3.14); // Double

List<? super Integer> values = actualList;

values.add(10);                 // Đúng: int được boxing thành Integer
values.add(Integer.valueOf(20)); // Đúng
values.add(null);               // Đúng: null được phép với kiểu tham chiếu

// values.add(2.5);             // Sai: Double không phải Integer
// values.add(new Object());    // Sai: không biết List thực sự có phải List<Object> không

Object first = values.get(0);  // Đúng: first là Double được nhìn như Object
// Integer value = values.get(0); // Sai: compiler chỉ đảm bảo kiểu Object
```

Bảng quy tắc cho `List<? super Integer>`:

| Thao tác | Hợp lệ? | Vì sao? |
| --- | --- | --- |
| `add(Integer.valueOf(5))` | Có | Mọi kiểu phần tử có thể có đều nhận được `Integer` |
| `add(5)` | Có | Autoboxing `int` thành `Integer` |
| `add(null)` | Có | `null` gán được cho kiểu tham chiếu; giả định collection không có quy tắc cấm `null` riêng |
| `add(Double.valueOf(2.5))` | Không | Danh sách thực tế có thể là `List<Integer>` |
| `add(new Object())` | Không | Danh sách thực tế có thể là `List<Integer>` hoặc `List<Number>` |
| `Object x = get(0)` | Có | Mọi kiểu tham chiếu Java đều là subtype của `Object` |
| `Integer x = get(0)` | Không | Danh sách có thể đang chứa `Number` hoặc `Object` khác `Integer` |
| `size()`, `clear()`, `contains(...)` | Có | Không đòi biết kiểu phần tử chính xác |

Quy tắc **ghi (write)**: có thể ghi một giá trị kiểu `T` hoặc một **subtype của `T`**, vì mọi kiểu phần tử thực tế được wildcard chấp nhận đều là kiểu cha của `T`.

Quy tắc **đọc (read)**: chỉ được đảm bảo là `Object` (ngoại trừ thông tin do các phép kiểm tra runtime hoặc API khác cung cấp). Dù chính bạn vừa thêm một `Integer`, phương thức `get(index)` vẫn có kiểu biên dịch `Object` qua tham chiếu `List<? super Integer>`.

### Thử với `Number` để thấy subtype được phép thêm

```java
List<? super Number> results = new ArrayList<Object>();

results.add(Integer.valueOf(1)); // Integer extends Number
results.add(Double.valueOf(2.5)); // Double extends Number
results.add(Long.valueOf(9));     // Long extends Number
results.add(null);                // null

Object item = results.get(0);
// Number n = results.get(0); // Vẫn không hợp lệ
```

Trường hợp này chứng minh cách hiểu tổng quát: `? super Number` cho phép **ghi `Number` và các lớp con của `Number`**. Nhưng không thể đọc ra như `Number`, vì đối số kiểu thực tế hoàn toàn có thể là `Object`.

**Lưu ý về thư viện:** Kiểm tra kiểu của Java cho phép `add(null)` ở biểu thức trên, nhưng một implementation `Collection` cụ thể có thể cấm `null` bằng hợp đồng runtime. Wildcard không thay đổi quy tắc đó.

## 3. Tại sao Java thiết kế như vậy?

Giả sử phương thức cần thêm các mã số nguyên vào một collection do người gọi cung cấp. Người gọi có thể muốn lưu dưới dạng `List<Integer>`, `List<Number>` hoặc `List<Object>`.

Chữ ký quá chặt:

```java
static void addDefaults(List<Integer> target) {
    target.add(10);
    target.add(20);
}
```

Cách này chỉ nhận `List<Integer>`; `List<Number>` dù chứa được các giá trị nguyên cũng bị từ chối:

```java
List<Number> metrics = new ArrayList<>();
// addDefaults(metrics); // Lỗi: List<Number> không phải List<Integer>
```

Chữ ký linh hoạt và vẫn an toàn kiểu:

```java
static void addDefaults(List<? super Integer> target) {
    target.add(10);
    target.add(20);
}
```

Người gọi giờ có thể truyền:

```java
List<Integer> integers = new ArrayList<>();
List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

addDefaults(integers);
addDefaults(numbers);
addDefaults(objects);
```

Phương thức **chỉ cần quyền ghi các giá trị `Integer`**, nên không cần yêu cầu danh sách phải có đối số kiểu chính xác là `Integer`.

Đó là ý nghĩa của `Consumer Super`: một **đích nhận dữ liệu** thuộc kiểu `T` có thể dùng container chấp nhận chính `T` hoặc một kiểu rộng hơn.

## 4. So sánh `? super T`, `? extends T` và `?`

Ba kiểu wildcard mang các **cam kết sử dụng** khác nhau:

| Kiểu tham số | Cho phép gán từ | Ghi giá trị không phải `null` | Đọc ra với kiểu đảm bảo |
| --- | --- | --- | --- |
| `List<? super Integer>` | `List<Integer>`, `List<Number>`, `List<Object>`, … | `Integer` (hoặc subtype của nó) | `Object` |
| `List<? extends Number>` | `List<Integer>`, `List<Double>`, `List<Number>`, … | Không thể thêm tùy ý một `Number` | `Number` |
| `List<?>` | `List<String>`, `List<Integer>`, … | Không thể thêm tùy ý một phần tử khác `null` | `Object` |
| `List<Number>` | Chỉ các giá trị có kiểu tương thích với `List<Number>` | `Number` và subtype | `Number` |

Trong bảng, “không thể ghi” có nghĩa **không có một giá trị khác `null` nào được bảo đảm chấp nhận chỉ dựa trên kiểu wildcard**. Các thao tác như `clear()` vẫn có thể dùng được.

Ví dụ phía **đọc dữ liệu**:

```java
static double sum(List<? extends Number> source) {
    double total = 0;
    for (Number number : source) {
        total += number.doubleValue();
    }
    return total;
}
```

Ví dụ phía **ghi dữ liệu**:

```java
static void seed(List<? super Number> target) {
    target.add(1);   // Integer
    target.add(2.5); // Double
}
```

Khi API chỉ đọc từ nguồn, `? extends T` thường phù hợp; khi chỉ ghi giá trị `T` vào đích, `? super T` thường phù hợp. Với API có cả đọc và ghi theo kiểu chính xác, cần phân tích quan hệ kiểu cẩn thận trước khi chọn wildcard.

## 5. Quy tắc PECS: Producer Extends, Consumer Super

PECS là cách nhớ quan hệ giữa loại tham số với vai trò của nó:

- **Producer extends:** tham số **cung cấp** các phần tử để hàm đọc → `? extends T`.
- **Consumer super:** tham số **nhận** các phần tử do hàm ghi → `? super T`.

Thử thiết kế phương thức sao chép **bằng cách thêm** phần tử từ một collection sang một collection khác:

```java
import java.util.List;

public static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {

    for (T item : source) {
        destination.add(item);
    }
}
```

Trong phương thức này:

1. `source` có thể là một danh sách các phần tử `T` hoặc các kiểu con của `T`.
2. `destination` có thể nhận `T`, vì kiểu phần tử của nó là `T` hoặc một kiểu cha của `T`.
3. `<T>` là **type parameter của phương thức**, liên kết khả năng đọc từ nguồn với khả năng ghi vào đích.
4. Không có ép kiểu không kiểm tra (*unchecked cast*) và không dùng raw type.

Cách gọi:

```java
List<Integer> source = java.util.Arrays.asList(1, 2, 3);
List<Number> destination = new java.util.ArrayList<>();

appendAll(source, destination);
System.out.println(destination); // [1, 2, 3]
```

Nếu khai báo hai tham số đều là `List<T>`, trình biên dịch không chấp nhận trực tiếp `List<Integer>` làm nguồn cùng `List<Number>` làm đích, vì không có một `T` duy nhất thỏa cả hai theo invariant generics. Hai wildcard ở đây diễn đạt chính xác **hai chiều chuyển dữ liệu**.

### Trường hợp khác: sao chép sang danh sách `Object`

```java
List<Double> temperatures = java.util.Arrays.asList(25.5, 26.0);
List<Object> auditLog = new java.util.ArrayList<>();

appendAll(temperatures, auditLog);
System.out.println(auditLog); // [25.5, 26.0]
```

Vì `Object` là kiểu cha của `Double`, danh sách `List<Object>` có thể tiếp nhận các giá trị mà `List<Double>` cung cấp.

**Một giới hạn thực tế:** Phương thức `appendAll` ở trên **thêm vào cuối danh sách**, không thay thế phần tử có sẵn. Nó cũng giả định `destination` cho phép thêm phần tử; collection cố định kích thước hoặc bất biến có thể ném ngoại lệ ở runtime dù generic type hợp lệ.

## 6. `? super T` trong API chuẩn của Java

Kiểu wildcard có giới hạn dưới xuất hiện trực tiếp trong nhiều API chuẩn vẫn được sử dụng hiện nay.

### 6.1. `Collections.copy`

Chữ ký của phương thức:

```java
public static <T> void copy(
        List<? super T> dest,
        List<? extends T> src)
```

Nguồn `src` **cung cấp** các phần tử; đích `dest` **nhận** các phần tử. Cả hai được mô tả theo PECS.

Ví dụ:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Integer> source = Arrays.asList(5, 6, 7);
List<Number> destination =
        new ArrayList<Number>(Arrays.<Number>asList(0, 0, 0));

Collections.copy(destination, source);
System.out.println(destination); // [5, 6, 7]
```

**Phân biệt với `appendAll`:** `Collections.copy` **thay thế theo vị trí** trong danh sách đích, và đích phải có **ít nhất** số phần tử bằng danh sách nguồn; nếu không, phương thức ném `IndexOutOfBoundsException`. Nó không tự làm cho danh sách rỗng tăng kích thước. Đây là một giới hạn của **hợp đồng API**, độc lập với tính đúng đắn của `? super T`.

### 6.2. `Collections.addAll`

Một ví dụ khác là phương thức:

```java
public static <T> boolean addAll(
        Collection<? super T> c,
        T... elements)
```

Ví dụ:

```java
List<Number> metrics = new java.util.ArrayList<>();
java.util.Collections.addAll(metrics, 1, 2, 3);

System.out.println(metrics); // [1, 2, 3]
```

`Collection<? super T>` cho phép collection đích có kiểu phần tử rộng hơn kiểu của phần tử thêm vào. Varargs `T...` cũng là tính năng có từ Java 5; khi thiết kế **API generic varargs của riêng mình**, cần để ý các cảnh báo liên quan type erasure và heap pollution.

### 6.3. `Comparator<? super T>`

Từ Java 8, `List.sort` nhận đối tượng so sánh theo chữ ký:

```java
void sort(Comparator<? super E> c)
```

Nghĩa là: nếu danh sách chứa `String`, bộ so sánh có thể xử lý `String` **hoặc một kiểu cha của `String`**.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

Comparator<CharSequence> byLength =
        Comparator.comparingInt(CharSequence::length);

List<String> words = new ArrayList<>(Arrays.asList("three", "a", "two"));
words.sort(byLength);

System.out.println(words); // [a, two, three]
```

`String` triển khai `CharSequence`, nên `Comparator<CharSequence>` có thể nhận các phần tử `String` để so sánh. Đây là một tình huống thực tế của **consumer**: comparator *tiêu thụ* hai đối tượng được đưa vào để so sánh, không sản xuất các đối tượng có kiểu `String`.

### 6.4. `Consumer<? super T>`

Từ Java 8, giao diện `Iterable<T>` có phương thức `forEach(Consumer<? super T> action)`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;

List<String> languages = Arrays.asList("Java", "Kotlin");
Consumer<Object> printer = System.out::println;

languages.forEach(printer); // Java, Kotlin (mỗi giá trị một dòng)
```

`Consumer<Object>` xử lý được mọi `String` vì `String` là subtype của `Object`. Một `Consumer<String>` cũng hợp lệ. Đây là **wildcard ở vị trí đối số kiểu của tham số hàm**, cùng nguyên tắc với `List<? super Integer>`.

Các API từ Java 8 trở lên minh họa việc cơ chế wildcard ra đời trong Java 5 tiếp tục là nền tảng của các API hiện đại.

## 7. Ví dụ hoàn chỉnh, tự chạy và dự đoán kết quả

Ví dụ sau cố ý dùng các API hiện còn áp dụng. Tệp tên `LowerBoundWildcardDemo.java`; có thể biên dịch bằng JDK 17 hoặc phiên bản mới hơn hỗ trợ `--release 17`.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class LowerBoundWildcardDemo {

    static void addDefaults(List<? super Integer> destination) {
        destination.add(10);
        destination.add(20);
    }

    static <T> void appendAll(
            List<? extends T> source,
            List<? super T> destination) {
        for (T item : source) {
            destination.add(item);
        }
    }

    static void showValues(List<? super Integer> values) {
        for (Object value : values) {
            System.out.println(value);
        }
    }

    public static void main(String[] args) {
        List<Number> numbers = new ArrayList<>();
        numbers.add(1.5);              // Double

        addDefaults(numbers);          // Thêm Integer vào List<Number>
        appendAll(Arrays.asList(30, 40), numbers);

        List<Object> audit = new ArrayList<>();
        appendAll(numbers, audit);     // List<Number> -> List<Object>

        List<? super Integer> view = numbers;
        Object first = view.get(0);    // Kiểu đảm bảo là Object

        System.out.println("Numbers: " + numbers);
        System.out.println("Audit: " + audit);
        System.out.println("First: " + first.getClass().getSimpleName());

        // showValues(view);           // Có thể in lần lượt từng phần tử
    }
}
```

Chạy:

```sh
javac --release 17 -Xlint:unchecked,rawtypes LowerBoundWildcardDemo.java
java LowerBoundWildcardDemo
```

Kết quả dự kiến:

```text
Numbers: [1.5, 10, 20, 30, 40]
Audit: [1.5, 10, 20, 30, 40]
First: Double
```

Giải thích:

- `numbers` có kiểu thực tế `List<Number>`, nên chứa được cả `Double` và `Integer`.
- `addDefaults(numbers)` hợp lệ vì `List<Number>` thỏa `List<? super Integer>`.
- `appendAll(Arrays.asList(30, 40), numbers)` đọc giá trị `Integer` từ nguồn và ghi vào danh sách nhận `Number`.
- `appendAll(numbers, audit)` tiếp tục ghi các `Number` vào `List<Object>`.
- `view.get(0)` chỉ đảm bảo kiểu biên dịch `Object`. Phần tử đầu thực tế là `Double`, nên `getSimpleName()` in `Double`.

Các ví dụ dùng `diamond operator` (`new ArrayList<>()`) có từ **Java 7**. Riêng generics, bounded wildcard, enhanced for và autoboxing đã có từ **Java 5**.

## 8. Các trường hợp dễ nhầm

### 8.1. “`? super Integer` chỉ chứa `Integer`”

Sai. Kiểu tham chiếu `List<? super Integer>` **cho phép thêm `Integer`**, nhưng nếu danh sách thực tế là `List<Number>` thì nó hoàn toàn có thể đang chứa `Double`:

```java
List<Number> numbers = new ArrayList<>();
numbers.add(2.5);

List<? super Integer> sink = numbers;
sink.add(10);

Object first = sink.get(0); // Double, không phải Integer
```

Nếu viết `Integer first = (Integer) sink.get(0);`, code **biên dịch được** nhưng sẽ ném `ClassCastException` khi chạy với phần tử `Double`. Ép kiểu không làm thay đổi hợp đồng của wildcard.

### 8.2. “List<? super T> đọc ra được T vì T là lower bound”

Sai. Lower bound quyết định **kiểu giá trị có thể ghi**, không bảo đảm kiểu chính xác đã lưu. Nếu cần đọc trực tiếp như `T`, hãy dùng `List<T>` hoặc nguồn `List<? extends T>` theo mục đích.

### 8.3. “Nếu danh sách thật là List<Number>, biến List<? super Integer> có thể thêm Double”

Sai theo kiểu khai báo của biến:

```java
List<Number> actual = new ArrayList<>();
List<? super Integer> sink = actual;

actual.add(2.5);  // Hợp lệ qua List<Number>
// sink.add(2.5);  // Lỗi biên dịch qua List<? super Integer>
```

Hai biến trỏ đến **cùng một đối tượng**, nhưng compiler chỉ xét thông tin kiểu của biểu thức đang sử dụng. Điều này giúp một phương thức chỉ được quyền ghi `Integer` không vô tình ghi kiểu rộng hơn.

### 8.4. “Mọi List<?> đều là List<Object>”

Sai. `List<?>` có thể tham chiếu tới `List<String>`, `List<Integer>`, v.v. Phần tử đọc ra có thể gán cho `Object`, nhưng việc đó **không** đồng nghĩa đối số kiểu của danh sách là `Object`.

```java
List<String> strings = new ArrayList<>();
List<?> unknown = strings;

// List<Object> objects = strings; // Không hợp lệ
Object item = unknown.isEmpty() ? null : unknown.get(0); // Hợp lệ
```

### 8.5. “`? super T` là cách khai báo một type parameter”

Sai. Wildcard là **type argument ở vị trí sử dụng generic type**, không phải tên type parameter được khai báo:

```java
// Không hợp lệ:
// class Box<? super Number> { }
// <T super Number> void f(T input) { }
```

Cách đúng khi muốn lớp generic có **upper bound**:

```java
class NumericBox<T extends Number> {
    private final T value;

    NumericBox(T value) {
        this.value = value;
    }

    T value() {
        return value;
    }
}
```

Còn `? super Number` chỉ xuất hiện tại vị trí cần *một đối số kiểu* như `List<? super Number>` hoặc `Consumer<? super Number>`. Java không cung cấp cú pháp khai báo **lower bound cho một biến kiểu** tương ứng với `<T super Number>`.

### 8.6. “Hai List<? super Integer> có thể chép cho nhau bất cứ phần tử nào”

Không nhất thiết. Xem ví dụ:

```java
static void transferFirst(
        List<? super Integer> source,
        List<? super Integer> destination) {

    // destination.add(source.get(0)); // Lỗi biên dịch
}
```

Vì `source.get(0)` có kiểu biên dịch `Object`, `destination` không được đảm bảo nhận mọi `Object`. Hai dấu `?` có thể đại diện cho **hai kiểu chưa biết khác nhau**.

Nếu mục tiêu là sao chép phần tử, hãy dùng cặp `List<? extends T>` (nguồn) và `List<? super T>` (đích) như phương thức `appendAll` ở mục 5.

### 8.7. “Wildcard quyết định thread safety hoặc mutability”

Sai. `List<? super Integer>` là ràng buộc **kiểu tĩnh**. Nó không đảm bảo danh sách có thể thay đổi, có cho phép thêm `null`, có thread-safe hay có kích thước đủ lớn. Những điều đó đến từ hợp đồng implementation (ví dụ `ArrayList`, danh sách bất biến) và cách phối hợp các luồng.

## 9. Thiết kế API: dùng `? super T` khi thật sự cần quyền ghi

Giả sử một tác vụ nhận danh sách điểm số `Integer` và ghi kết quả sang một nơi lưu trữ rộng hơn.

Phiên bản hạn chế:

```java
static void recordScores(List<Integer> target, int first, int second) {
    target.add(first);
    target.add(second);
}
```

Phiên bản linh hoạt:

```java
static void recordScores(
        List<? super Integer> target,
        int first,
        int second) {

    target.add(first);
    target.add(second);
}
```

Phiên bản mới có thể dùng cùng `List<Integer>`, `List<Number>` hoặc `List<Object>`. Hợp đồng vẫn rõ ràng: phương thức này **ghi các `Integer`**.

Tuy vậy, **không nên tự động đặt wildcard ở mọi nơi**:

- Nếu phương thức cần **trả về phần tử theo đúng kiểu `T`** và cũng cần thêm phần tử vào cùng danh sách, tham số `List<T>` có thể dễ biểu đạt hơn.
- Nếu phương thức chỉ cần duyệt và đọc `Number`, `List<? extends Number>` phù hợp hơn `List<? super Number>`.
- Nếu tham số chỉ cần đếm phần tử, `Collection<?>` thường đủ rõ.
- Nếu liên hệ kiểu giữa **nhiều tham số** là yêu cầu chính, khai báo generic method như `<T> void appendAll(List<? extends T>, List<? super T>)`.
- Tránh trả về `List<? super T>` từ API nếu người gọi phải đọc các phần tử với kiểu cụ thể; việc đọc chỉ đảm bảo `Object` có thể khiến API khó sử dụng. Lựa chọn kiểu trả về nên phản ánh đúng hợp đồng.

**Câu hỏi thiết kế hữu ích:** “Tôi muốn tham số này **cung cấp** giá trị cho hàm hay **nhận** giá trị từ hàm?”. Câu trả lời định hướng lựa chọn `extends` hoặc `super`, sau đó cần kiểm tra các thao tác cụ thể mà phương thức thực sự thực hiện.

## 10. Bài tập tự kiểm tra

### Bài 1 — Chọn danh sách nào hợp lệ

Cho:

```java
List<Object> objects = new ArrayList<>();
List<Number> numbers = new ArrayList<>();
List<Integer> integers = new ArrayList<>();
List<Double> doubles = new ArrayList<>();
```

Trong bốn danh sách trên, danh sách nào truyền được vào phương thức:

```java
static void accept(List<? super Integer> target) {
    target.add(1);
}
```

**Đáp án:** `objects`, `numbers` và `integers` đều hợp lệ. `doubles` không hợp lệ, vì `Double` không phải kiểu cha của `Integer`.

### Bài 2 — Đoán compile thành công hay thất bại

```java
List<? super Number> output = new ArrayList<Object>();

output.add(5);
output.add(3.5);
Object a = output.get(0);

// Number b = output.get(0);
// output.add("text");
```

**Đáp án:** các câu lệnh không bị comment đều hợp lệ. `Number b = output.get(0)` không hợp lệ vì `get` chỉ đảm bảo `Object`. `output.add("text")` không hợp lệ vì `String` không phải `Number` hay subtype của `Number`.

### Bài 3 — Kết hợp `extends` và `super`

Viết phương thức có thể thêm các phần tử của `List<Integer>` vào `List<Number>` và đồng thời hỗ trợ `List<String>` vào `List<Object>`, không ép kiểu không kiểm tra.

**Đáp án gợi ý:**

```java
static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    for (T item : source) {
        destination.add(item);
    }
}
```

Đây là ví dụ điển hình cho PECS. `T` được suy luận riêng tại mỗi lần gọi phương thức.

### Bài 4 — Tìm lỗi logic khi dùng `Collections.copy`

```java
List<Integer> source = java.util.Arrays.asList(1, 2, 3);
List<Number> destination = new java.util.ArrayList<>();

java.util.Collections.copy(destination, source);
```

**Đáp án:** generic type hoàn toàn phù hợp; lỗi là `destination` đang **rỗng**, trong khi `Collections.copy` yêu cầu danh sách đích có kích thước ít nhất bằng nguồn. Kết quả là `IndexOutOfBoundsException`. Cần chuẩn bị danh sách đích có đủ phần tử hoặc dùng phương thức **thêm** phần tử nếu muốn tăng kích thước.

### Bài 5 — Phân tích API Java hiện đại

Giả sử có:

```java
Comparator<Number> byValue =
        Comparator.comparingDouble(Number::doubleValue);
List<Integer> values = new ArrayList<>(
        java.util.Arrays.asList(9, 1, 3)
);

values.sort(byValue);
```

**Đáp án:** hợp lệ trên Java 8+. `List<Integer>.sort` nhận `Comparator<? super Integer>`; `Number` là kiểu cha của `Integer`. Bộ so sánh có thể đọc các `Integer` như `Number` để gọi `doubleValue()`. Kết quả là `[1, 3, 9]`.

## 11. Ghi nhớ để áp dụng trong dự án

| Khi bạn cần… | Kiểu nên cân nhắc | Khả năng chính |
| --- | --- | --- |
| Ghi các `Integer` vào một danh sách | `List<? super Integer>` | Thêm `Integer` an toàn |
| Ghi các `Number` và subtype của chúng | `List<? super Number>` | Thêm `Integer`, `Double`, `Long`, … |
| Đọc các số và xử lý như `Number` | `List<? extends Number>` | Đọc ra `Number` |
| Duyệt phần tử bất kỳ chỉ dưới góc nhìn `Object` | `List<?>` | Đọc ra `Object` |
| Chuyển dữ liệu từ nguồn có kiểu hẹp sang đích có kiểu rộng | `<T> void f(List<? extends T> src, List<? super T> dst)` | Quan hệ kiểu an toàn giữa hai tham số |
| Truyền bộ so sánh cho một danh sách `T` | `Comparator<? super T>` | Comparator của `T` hoặc kiểu cha đều được chấp nhận |
| Truyền hàm xử lý phần tử `T` | `Consumer<? super T>` | Consumer của `T` hoặc kiểu cha đều được chấp nhận |

Với `? super T`, **hãy nhớ hai câu**: “Có thể thêm `T` (và subtype của `T`)”, “Khi đọc từ collection qua wildcard này, chỉ chắc chắn nhận `Object`”. Các thao tác khác phải xem hợp đồng cụ thể của collection và API được gọi.

## Nguồn tham khảo chính thức

1. [Java Language Specification, Java SE 25 — §4.5.1 Type Arguments and Wildcards](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1): định nghĩa upper/lower bounded wildcard.
2. [Java Language Specification, Java SE 25 — §4.10.2 Subtyping among Class and Interface Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.10.2): quan hệ subtype đối với các kiểu tham số hóa.
3. [Java Language Specification, Java SE 25 — §5.1.10 Capture Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10): cách trình biên dịch xử lý kiểu wildcard chưa biết.
4. [Java SE 25 API — `Collections`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): `copy`, `addAll` và các phương thức tiện ích generic còn sử dụng hiện nay.
5. [Java SE 25 API — `List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): `add`, `get`, `sort` và hợp đồng collection.
6. [Java SE 25 API — `Iterable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Iterable.html), [`Consumer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Consumer.html) và [`Comparator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html): các ứng dụng thực tế của `? super T` trong Java hiện đại.

Khi phát triển ứng dụng, hãy đối chiếu Javadoc và JLS theo **phiên bản JDK mà dự án thật sự hỗ trợ**. Các nguyên tắc về `? super T`, invariance, PECS và type safety trình bày trong bài vẫn áp dụng trong Java hiện nay.
