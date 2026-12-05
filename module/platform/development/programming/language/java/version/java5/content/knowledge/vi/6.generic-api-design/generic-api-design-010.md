# Kiểm tra chữ ký generic bằng các trường hợp biên dịch hợp lệ và không hợp lệ

> **Chương:** Thiết kế API generic  
> **Phạm vi:** Generics và wildcard xuất hiện từ Java 5 và vẫn là nền tảng để thiết kế API cho collections, cấu trúc dữ liệu, tác vụ đồng thời và thư viện Java hiện đại. Bài này hướng dẫn **kiểm chứng hợp đồng kiểu ngay tại thời điểm biên dịch**: trường hợp hợp lệ phải biên dịch được, trường hợp không hợp lệ phải bị trình biên dịch từ chối.  
> **Môi trường:** Một JDK còn được nhà cung cấp duy trì, ví dụ JDK 21 hoặc JDK 25. Mã minh họa tập trung vào các tính năng/API vẫn có giá trị hiện nay; không cần cài JDK 5.

## 1. Vì sao thiết kế generic API phải thử cả trường hợp hợp lệ và không hợp lệ?

Một phương thức có chữ ký generic tốt không chỉ giải quyết được dữ liệu đầu vào “đúng kiểu”. Nó còn phải **từ chối những lời gọi mà thân phương thức không thể xử lý an toàn**.

Ví dụ, bạn muốn sao chép giá trị từ một danh sách các số nguyên sang một danh sách chứa mọi loại số:

```java
List<Integer> source = new ArrayList<Integer>();
List<Number> destination = new ArrayList<Number>();
```

Nếu viết:

```java
static <T> void copyExact(List<T> source, List<T> destination) {
    destination.addAll(source);
}
```

Lời gọi `copyExact(source, destination)` **không hợp lệ**: hai tham số `List<T>` cần cùng một tham số kiểu, trong khi `List<Integer>` và `List<Number>` không phải cùng một kiểu. Generics Java **bất biến** (*invariant*): `Integer extends Number` không dẫn đến `List<Integer> extends List<Number>`.

Một chữ ký linh hoạt hơn là:

```java
static <T> void appendAll(
        Collection<? extends T> source,
        Collection<? super T> destination) {

    for (T value : source) {
        destination.add(value);
    }
}
```

`appendAll(source, destination)` được chấp nhận: nguồn cung cấp `Integer`, đích chứa được `Number`, và compiler có thể suy luận quan hệ kiểu phù hợp. Trong khi đó, `appendAll(List<Integer>, List<String>)` phải bị từ chối vì không có kiểu `T` phù hợp để dữ liệu nguồn `Integer` được ghi an toàn vào đích `String`.

**Hai câu hỏi phải kiểm tra khi xem một chữ ký generic:**

1. **Positive case:** Có chấp nhận mọi lời gọi đúng theo yêu cầu nghiệp vụ không?
2. **Negative case:** Có từ chối các lời gọi có thể vi phạm an toàn kiểu không?

Bộ kiểm tra tốt cần cả hai nhóm, cùng với việc giải thích *tại sao* compiler đưa ra kết quả như vậy.

## 2. Cách đọc hợp đồng kiểu trong chữ ký phương thức

Một chữ ký generic có thể gồm nhiều dạng ràng buộc:

| Thành phần | Ví dụ | Ý nghĩa thực tế |
| --- | --- | --- |
| Tham số kiểu có tên | `<T> T first(List<T> values)` | `T` được liên kết giữa tham số và kiểu trả về. |
| Upper bound | `<T extends Number>` | `T` phải là subtype của `Number`. |
| Nhiều upper bounds | `<T extends Identified & Comparable<? super T>>` | `T` phải thỏa đồng thời hai yêu cầu; nếu có bound là lớp thì lớp đứng trước giao diện. |
| Wildcard nguồn | `Collection<? extends T>` | Các phần tử được đọc an toàn dưới dạng `T`. |
| Wildcard đích | `Collection<? super T>` | Có thể ghi một phần tử kiểu `T` vào collection. |
| Không quan tâm kiểu phần tử | `Collection<?>` | Đọc như `Object`; không thêm phần tử khác `null` theo cách an toàn thông thường. |
| Hai biến kiểu | `<K, V>` | Khóa và giá trị là hai tham số kiểu độc lập, có thể liên hệ giữa nhiều tham số phương thức. |

Nguyên tắc **PECS** (*Producer Extends, Consumer Super*) là điểm xuất phát: nguồn được **đọc** thường dùng `? extends T`, đích được **ghi** thường dùng `? super T`. Nếu cùng một loại dữ liệu cần xuất hiện ở nhiều vị trí trong chữ ký, hãy dùng tham số kiểu có tên `T`, `K`, `V`.

Phải đọc **toàn bộ chữ ký**. Một tham số kiểu có tên không tự buộc hai đối tượng có cùng lớp runtime. Compiler có thể suy luận một supertype chung khi điều kiện của phương thức cho phép; điều cần kiểm tra là quan hệ subtype và các ràng buộc thực tế.

## 3. Thiết lập quy trình kiểm tra bằng trình biên dịch

Sử dụng chính `javac` của JDK đang được hỗ trợ:

```sh
java -version
javac -version
javac --help
```

Trong bài này, các ví dụ dùng cú pháp và API tồn tại từ Java 5; có thể biên dịch với mức tương thích Java 8 trên JDK hiện đại để thực hành:

```sh
javac -encoding UTF-8 --release 8 -Xlint:all GenericSignatureValid.java
java GenericSignatureValid
```

Ý nghĩa:

- `-encoding UTF-8` bảo đảm đọc nội dung nguồn bằng UTF-8.
- `--release 8` yêu cầu kiểm tra cú pháp, API nền tảng và định dạng class theo Java 8, vốn chứa các tính năng generics từ Java 5; nó **không** kiểm thử ứng dụng trên JVM Java 8.
- `-Xlint:all` hiện cảnh báo như `rawtypes`, `unchecked`, `varargs` và những cảnh báo còn áp dụng.
- Tệp **positive** cần biên dịch thành công và chạy ra đầu ra dự kiến.
- Tệp **negative** cần bị compiler từ chối với các chẩn đoán thuộc đúng nguyên nhân thiết kế; không chạy tệp negative.

Không ghép các đoạn mã **cố ý sai** ở phần dưới vào tệp positive. Các thông điệp lỗi chính xác khác nhau giữa các phiên bản `javac`; hãy kiểm tra quy tắc bị vi phạm thay vì phụ thuộc một câu thông báo duy nhất.

## 4. Chương trình positive: các chữ ký hợp lệ và lời gọi được chấp nhận

Lưu toàn bộ ví dụ sau thành **`GenericSignatureValid.java`**. Đây là một chương trình độc lập, dùng collections và generic API vẫn phổ biến hiện nay.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class GenericSignatureValid {

    private GenericSignatureValid() {
    }

    interface Identified {
        String id();
    }

    static final class Order implements Identified, Comparable<Order> {
        private final String code;

        Order(String code) {
            this.code = code;
        }

        @Override
        public String id() {
            return code;
        }

        @Override
        public int compareTo(Order other) {
            return code.compareTo(other.code);
        }
    }

    // Nguồn sản xuất T, đích tiêu thụ T.
    static <T> void appendAll(
            Collection<? extends T> source,
            Collection<? super T> destination) {

        for (T value : source) {
            destination.add(value);
        }
    }

    // Liên hệ hai kiểu K và V giữa hai Map.
    static <K, V> void copyEntries(
            Map<? extends K, ? extends V> source,
            Map<? super K, ? super V> destination) {

        for (Map.Entry<? extends K, ? extends V> entry
                : source.entrySet()) {
            destination.put(entry.getKey(), entry.getValue());
        }
    }

    // Chỉ đọc các phần tử Number.
    static double sum(Collection<? extends Number> values) {
        double result = 0.0;
        for (Number value : values) {
            result += value.doubleValue();
        }
        return result;
    }

    // T thỏa đồng thời hai hợp đồng.
    static <T extends Identified & Comparable<? super T>>
    T later(T left, T right) {
        return left.compareTo(right) >= 0 ? left : right;
    }

    // Trả về kiểu T được liên hệ với kiểu phần tử đầu vào.
    static <T> T first(List<? extends T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("List must not be empty");
        }
        return values.get(0);
    }

    // Trường hợp không cần biết kiểu phần tử.
    static void describe(List<?> values) {
        System.out.println("Count: " + values.size());
    }

    public static void main(String[] args) {
        List<Integer> integers = Arrays.asList(2, 3);
        List<Number> numbers = new ArrayList<Number>();
        List<Object> objects = new ArrayList<Object>();

        appendAll(integers, numbers);
        appendAll(integers, objects);

        System.out.println("Numbers: " + numbers);
        System.out.println("Objects: " + objects);
        System.out.println("Sum: " + sum(integers));

        Map<Integer, String> names =
                new LinkedHashMap<Integer, String>();
        names.put(7, "seven");

        Map<Number, CharSequence> display =
                new LinkedHashMap<Number, CharSequence>();

        copyEntries(names, display);
        System.out.println("Copy: " + display);

        Order winner = later(new Order("A"), new Order("B"));
        System.out.println("Winner: " + winner.id());

        String firstWord = first(Arrays.asList("alpha", "beta"));
        System.out.println("First: " + firstWord);

        describe(integers);
    }
}
```

Lệnh biên dịch và chạy:

```sh
javac -encoding UTF-8 --release 8 -Xlint:all GenericSignatureValid.java
java GenericSignatureValid
```

**Đầu ra dự kiến:**

```text
Numbers: [2, 3]
Objects: [2, 3]
Sum: 5.0
Copy: {7=seven}
Winner: B
First: alpha
Count: 2
```

Tại sao những lời gọi trên hợp lệ?

- `appendAll(integers, numbers)`: `Integer` đọc được như `Number`, và `List<Number>` nhận được `Integer`.
- `appendAll(integers, objects)`: `List<Object>` nhận được mọi `Integer`.
- `sum(integers)`: `Integer` là subtype của `Number` nên có thể đọc từng phần tử dưới dạng `Number`.
- `copyEntries(names, display)`: khóa nguồn `Integer` phù hợp đích `Number`, giá trị `String` phù hợp đích `CharSequence`.
- `later(Order, Order)`: `Order` triển khai `Identified` và `Comparable<Order>`, đáp ứng cả hai bound.
- `first(List<String>)`: compiler suy luận kiểu trả về phù hợp là `String`.
- `describe(integers)`: `List<?>` chấp nhận danh sách có bất kỳ tham số kiểu nào và chỉ đọc kích thước.

Ví dụ `first` chủ động từ chối danh sách rỗng. **Biên dịch hợp lệ chỉ chứng minh hợp đồng kiểu**, không tự chứng minh các điều kiện nghiệp vụ như “danh sách luôn có phần tử” hay “khóa luôn khác null”.

## 5. Lập bảng kiểm thử positive/negative trước khi sửa API

Lấy ba phương thức ở phần 4 làm hợp đồng kiểm tra. Khi xem bảng, hiểu `List<Integer>` là một đối tượng đã khai báo đúng kiểu, không phải thao tác ép kiểu thủ công.

| Trường hợp gọi hoặc gán | Kỳ vọng | Nguyên nhân |
| --- | --- | --- |
| `appendAll(List<Integer>, List<Number>)` | **PASS** | Đích có thể nhận `Integer`. |
| `appendAll(List<Integer>, List<Object>)` | **PASS** | Đích `Object` có thể nhận `Integer`. |
| `appendAll(List<Number>, List<Integer>)` | **FAIL** | Không thể bảo đảm ghi một `Number` bất kỳ vào danh sách `Integer`. |
| `appendAll(List<Integer>, List<String>)` | **FAIL** | Hai họ kiểu không có quan hệ phù hợp cho thao tác ghi. |
| `sum(List<Integer>)` | **PASS** | Phần tử là subtype của `Number`. |
| `sum(List<Double>)` | **PASS** | `Double` cũng là subtype của `Number`. |
| `sum(List<String>)` | **FAIL** | `String` không kế thừa `Number`. |
| `describe(List<Integer>)` | **PASS** | `List<?>` không yêu cầu kiểu phần tử cụ thể. |
| `Map<Integer, String>` → `Map<Number, CharSequence>` qua `copyEntries` | **PASS** | Hai cặp kiểu nguồn/đích tương thích theo PECS. |
| `Map<String, Integer>` → `Map<Number, CharSequence>` qua `copyEntries` | **FAIL** | Khóa và giá trị nguồn không ghi an toàn vào kiểu đích. |
| `later(Order, Order)` | **PASS** | Thỏa `Identified` và `Comparable<? super Order>`. |
| `later(String, String)` | **FAIL** | `String` không triển khai `Identified`. |
| `List<Number> numbers = new ArrayList<Integer>()` | **FAIL** | Generic bất biến; không có quan hệ subtype giữa hai `List<...>` này. |
| `List<? extends Number> numbers = new ArrayList<Integer>()` | **PASS** | Wildcard cho phép loại phần tử là subtype của `Number`. |

**Chú ý:** Mỗi ô trên biểu đạt một **trường hợp kiểm thử**, không nhất thiết là mã Java có thể copy nguyên một dòng: các biểu thức dùng `List<Integer>` trong tham số là cách ghi ngắn cho một biến của kiểu đó. Để kiểm chứng thực tế, tạo biến và lời gọi tương ứng trong lớp thử nghiệm.

Mục tiêu không phải “làm cho mọi trường hợp đều PASS”. Nếu một lời gọi không thể được bảo đảm an toàn mà vẫn biên dịch, API đang nhận phạm vi rộng hơn dự định và cần xem lại hợp đồng kiểu.

## 6. Negative case A: invariant generic và wildcard

Đây là các đoạn mã **cố ý không hợp lệ**. Từng đoạn chỉ nên chép vào một lớp thử nghiệm riêng khi cần quan sát lỗi.

### 6.1. `List<Integer>` không phải là `List<Number>`

```java
List<Integer> integers = new ArrayList<Integer>();

// Lỗi biên dịch: hai tham số generic không tương thích.
// List<Number> numbers = integers;

// Hợp lệ khi chỉ cần đọc phần tử như Number:
List<? extends Number> reader = integers;
Number value = reader.get(0);
```

Nếu `List<Integer>` tự động là `List<Number>`, code nhận `List<Number>` có thể thêm `Double` vào một danh sách vốn phải chỉ có `Integer`. Wildcard `? extends Number` khắc phục vấn đề bằng cách cho phép **đọc** kiểu `Number` nhưng hạn chế việc **ghi**.

### 6.2. `? extends T` là nguồn đọc, không phải nơi chèn tùy ý

```java
List<Integer> integers = new ArrayList<Integer>();
List<? extends Number> reader = integers;

// Hợp lệ:
Number value = reader.isEmpty() ? 0 : reader.get(0);

// Lỗi biên dịch: kiểu phần tử chính xác chưa biết.
// reader.add(Integer.valueOf(5));
```

`reader` có thể trỏ đến `List<Integer>`, `List<Double>` hoặc `List<BigDecimal>`. Trình biên dịch không thể cho thêm một `Integer` tùy ý mà vẫn bảo đảm tất cả những khả năng này đều an toàn.

### 6.3. `? super T` là nơi ghi, nhưng không bảo đảm kiểu khi đọc

```java
List<? super Integer> destination = new ArrayList<Number>();

destination.add(5);        // Hợp lệ.
Object saved = destination.get(0); // Hợp lệ.

// Lỗi biên dịch: giá trị đọc được chỉ chắc chắn là Object.
// Integer number = destination.get(0);
```

Nếu phương thức cần **đọc và ghi với cùng kiểu cụ thể**, cân nhắc `List<Integer>` hoặc một tham số kiểu có tên. Chọn `? super Integer` chỉ khi hợp đồng cho phép các đích là `List<Integer>`, `List<Number>` hoặc `List<Object>`.

## 7. Negative case B: kiểm tra suy luận tham số kiểu giữa nguồn và đích

Phương thức:

```java
static <T> void appendAll(
        Collection<? extends T> source,
        Collection<? super T> destination) {
    for (T value : source) {
        destination.add(value);
    }
}
```

Những lời gọi sau được thiết kế để **không** biên dịch:

```java
List<Number> numbers = new ArrayList<Number>();
List<Integer> integers = new ArrayList<Integer>();
List<String> words = new ArrayList<String>();

// Sai: Number có thể chứa Double nên không ghi vào List<Integer>.
// appendAll(numbers, integers);

// Sai: Integer không thể được ghi an toàn vào List<String>.
// appendAll(integers, words);
```

Đừng sửa bằng raw type hoặc ép kiểu không kiểm chứng:

```java
// Không nên dùng để "chữa" lỗi generic:
// appendAll((Collection) integers, (Collection) words);
```

Đoạn ép kiểu raw có thể khiến compiler chỉ phát cảnh báo `unchecked`, nhưng cho phép dữ liệu sai loại chảy vào collection. Nếu sau đó đọc phần tử dưới dạng `String`, chương trình có thể ném `ClassCastException`.

### Vì sao `<T>` không luôn buộc hai đối số có cùng lớp?

Xét:

```java
static <T> T chooseLeft(T left, T right) {
    return left;
}

Object chosen = chooseLeft(1, "one"); // Có thể hợp lệ.
```

Compiler có thể suy luận một kiểu chung phù hợp (`Object` hoặc một supertype thích hợp) để tiếp nhận cả `Integer` lẫn `String`. Khai báo `<T>` không có nghĩa hai đối số phải có **cùng lớp runtime chính xác**.

Trong `appendAll`, điều kiện mới đáng chú ý: `T` đồng thời phải phù hợp với dữ liệu **đọc từ nguồn** và dữ liệu **ghi được vào đích**. Chính ràng buộc định hướng qua hai wildcard mới khiến các lời gọi không an toàn bị loại bỏ.

## 8. Negative case C: bounds và intersection bounds

Một chữ ký cần ít nhất hai khả năng:

```java
interface Identified {
    String id();
}

static <T extends Identified & Comparable<? super T>>
T later(T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}
```

Chữ ký đòi hỏi `T` phải:

- Là subtype của `Identified` để có thể gọi `id()`.
- Có khả năng so sánh với `T` hoặc một supertype của `T` nhờ `Comparable<? super T>`.

Một kiểu chỉ triển khai `Comparable` sẽ chưa đủ.

```java
String a = "A";
String b = "B";

// Sai: String triển khai Comparable<String> nhưng không triển khai Identified.
// String laterWord = later(a, b);
```

Một kiểu chỉ triển khai `Identified` nhưng không triển khai `Comparable` cũng bị từ chối.

### Thứ tự lớp/giao diện trong nhiều giới hạn

```java
// Hợp lệ: Number (lớp) đứng trước Comparable (giao diện).
static <T extends Number & Comparable<? super T>>
T maxNumber(T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}

// Sai: không được đặt lớp Number sau giao diện Comparable.
// static <T extends Comparable<T> & Number> T broken(T value) {
//     return value;
// }
```

Nếu có một class bound, nó phải đứng **đầu tiên**, theo sau là những interface bounds. Nhiều bounds cũng phải thực sự tương thích. Với hai interface, thứ tự có thể làm thay đổi erasure của biến kiểu, do đó đổi thứ tự trong **API công khai** có thể ảnh hưởng tương thích nhị phân, ngay cả khi các lời gọi nguồn vẫn hợp lệ.

### Không cần thêm bound nếu thân phương thức không dùng đến

Nếu một phương thức chỉ trả về phần tử đầu tiên của danh sách thì:

```java
static <T> T first(List<? extends T> values) {
    return values.get(0);
}
```

đã đủ; việc buộc `T extends Number` sẽ **loại bỏ không cần thiết** trường hợp `List<String>`. Hãy thiết kế tập bound tối thiểu để giữ các positive case cần thiết mà vẫn bảo đảm mọi thao tác trong thân hàm hợp lệ.

## 9. Negative case D: nhiều tham số kiểu và collection lồng nhau

Khi API làm việc với `Map<K, V>` hoặc nested generic, phải xét **từng tham số kiểu** và **từng tầng collection**.

Phương thức chuyển entry:

```java
static <K, V> void copyEntries(
        Map<? extends K, ? extends V> source,
        Map<? super K, ? super V> destination) {
    for (Map.Entry<? extends K, ? extends V> entry
            : source.entrySet()) {
        destination.put(entry.getKey(), entry.getValue());
    }
}
```

**Positive case:**

```java
Map<Integer, String> source = new HashMap<Integer, String>();
Map<Number, CharSequence> target =
        new HashMap<Number, CharSequence>();

copyEntries(source, target);
```

**Negative case:**

```java
Map<String, Integer> source = new HashMap<String, Integer>();
Map<Number, CharSequence> target =
        new HashMap<Number, CharSequence>();

// Sai: String không thể là khóa Number; Integer không là CharSequence.
// copyEntries(source, target);
```

Không chỉ cần chung supertype `Object`: đích được khai báo có **giới hạn loại khóa/giá trị rõ ràng**, nên phép ghi cần tôn trọng cả hai.

### Thử sai ở tầng `List` bên ngoài

```java
List<List<Integer>> nested =
        new ArrayList<List<Integer>>();

// Sai: wildcard ở List bên trong không biến List bên ngoài thành hiệp biến.
// List<List<? extends Number>> wrong = nested;

// Hợp lệ khi chỉ đọc những List con:
List<? extends List<? extends Number>> reader = nested;
```

Với generic lồng nhau, compiler kiểm tra lần lượt các mức bất biến và wildcard; một wildcard ở tầng trong **không tự áp dụng** cho tầng ngoài. Một API nhận nested collection cần định nghĩa rõ nó chỉ đọc cấu trúc ngoài, thay đổi các collection con hay thêm collection con mới.

## 10. Negative case E: type erasure và các chữ ký xung đột

Java generics sử dụng **type erasure**. Sau khi biên dịch, `List<String>` và `List<Integer>` đều có raw type là `List`, nên không thể overload hai phương thức chỉ dựa vào đối số kiểu này.

```java
// Hai khai báo đặt trong cùng một lớp: lỗi name clash.
static void inspect(List<String> words) {
    System.out.println(words.size());
}

static void inspect(List<Integer> ids) {
    System.out.println(ids.size());
}
```

Cả hai bị xóa kiểu thành tham số `List` trong chữ ký JVM, dẫn tới xung đột. Việc compiler từ chối ở đây là điều cần có để tránh hai phương thức không thể phân biệt qua erasure.

**Cách thiết kế phù hợp:**

```java
static void inspectWords(List<String> words) {
    System.out.println(words.size());
}

static void inspectIds(List<Integer> ids) {
    System.out.println(ids.size());
}
```

Nếu việc xử lý giống nhau cho mọi kiểu phần tử, dùng một phương thức tổng quát:

```java
static void inspectAny(List<?> values) {
    System.out.println(values.size());
}
```

Một vấn đề liên quan:

```java
Object object = new ArrayList<String>();

// Không hợp lệ: không thể kiểm tra tham số String của List tại runtime.
// boolean isStringList = object instanceof List<String>;

// Hợp lệ: kiểm tra được phần raw List, không biết kiểu phần tử.
boolean isList = object instanceof List<?>;
```

Không sử dụng `instanceof List<String>` để giải quyết lỗi compile-time của chữ ký; runtime không có thông tin tham số `String` trong đối tượng list theo cách cần thiết cho kiểm tra này.

### Cảnh báo unchecked vẫn khác lỗi biên dịch

```java
List<String> words = new ArrayList<String>();
List raw = words;
raw.add(123); // Có thể biên dịch với cảnh báo unchecked.
```

Với `-Xlint:rawtypes -Xlint:unchecked`, trình biên dịch cảnh báo rằng hợp đồng kiểu đã bị suy yếu; nó **không nhất thiết từ chối** source nếu chưa dùng `-Werror`. Dữ liệu trong `words` có thể bị nhiễm bẩn heap và gây `ClassCastException` khi đọc phần tử như `String`.

Khi thử một **negative case bắt buộc thất bại**, đừng dựa vào warning do raw type. Hãy chọn một thao tác thực sự trái với quan hệ generic được compiler bảo đảm, hoặc bật chính sách `-Werror` để xử lý cảnh báo như lỗi sau khi đội phát triển đã thống nhất.

## 11. Bài thực hành âm tính: tạo một tệp cố ý biên dịch lỗi

Để quan sát compiler từ chối trường hợp bất biến, tạo một tệp **riêng** tên `GenericSignatureInvalid.java`:

```java
import java.util.ArrayList;
import java.util.List;

public final class GenericSignatureInvalid {

    private GenericSignatureInvalid() {
    }

    public static void main(String[] args) {
        List<Integer> integers = new ArrayList<Integer>();
        integers.add(10);

        // Cố ý sai: List<Integer> không phải List<Number>.
        List<Number> numbers = integers;

        System.out.println(numbers.size());
    }
}
```

Biên dịch độc lập với tệp positive:

```sh
javac -encoding UTF-8 --release 8 -Xlint:all GenericSignatureInvalid.java
```

**Kỳ vọng:** `javac` trả về **mã thoát khác 0** và báo lỗi kiểu không tương thích, vì không thể chuyển `List<Integer>` thành `List<Number>`. Không có tệp class hợp lệ để chạy từ lần biên dịch thất bại này.

Để kiểm tra bản sửa, thay **duy nhất** dòng sai bằng:

```java
List<? extends Number> numbers = integers;
```

Giữ `System.out.println(numbers.size())` và biên dịch lại; chương trình hợp lệ vì chỉ đọc kích thước. Nếu cố thêm `numbers.add(3)` vào bản sửa này, compiler lại từ chối do wildcard `extends` không cho ghi giá trị cụ thể tùy ý.

### Thêm negative case theo từng vòng

Sau khi thử trường hợp đầu, sửa **tệp thử nghiệm** để mỗi lần chỉ có một sai phạm chủ đích:

1. Đổi thành `List<? extends Number> numbers = integers; numbers.add(5);` và kỳ vọng bị từ chối.
2. Thử gán `List<? super Integer> destination = new ArrayList<Number>(); Integer x = destination.get(0);` và kỳ vọng lỗi ở phép gán `Integer`.
3. Thêm một phương thức `sum(Collection<? extends Number>)` rồi truyền `List<String>`, kỳ vọng không tương thích bound.
4. Thêm hai overload `inspect(List<String>)` và `inspect(List<Integer>)`, kỳ vọng `name clash` do erasure.
5. Thay một giao diện bound ở `later` bằng kiểu không thỏa ràng buộc, kỳ vọng lỗi suy luận kiểu.

Không gom tất cả sai phạm vào một lần biên dịch nếu mục tiêu là học một quy tắc: một lỗi có thể kéo theo nhiều chẩn đoán khác, làm khó nhận biết nguyên nhân đầu tiên.

## 12. Viết bảng kiểm tra như một hợp đồng API

Với mỗi phương thức generic quan trọng trong thư viện, có thể lập bảng test tương tự:

| Mã | Đầu vào / lời gọi | Dự kiến | Điều đang kiểm tra |
| --- | --- | --- | --- |
| P01 | `appendAll(List<Integer>, List<Number>)` | PASS | Source/destination PECS |
| P02 | `appendAll(List<Integer>, List<Object>)` | PASS | Consumer nhận subtype |
| N01 | `appendAll(List<Number>, List<Integer>)` | FAIL | Consumer không nhận supertype rộng hơn |
| N02 | `appendAll(List<Integer>, List<String>)` | FAIL | Quan hệ kiểu không an toàn |
| P03 | `sum(List<Double>)` | PASS | Upper bound `Number` |
| N03 | `sum(List<String>)` | FAIL | Không thỏa upper bound |
| P04 | `later(Order, Order)` | PASS | Multiple bounds |
| N04 | `later(String, String)` | FAIL | Thiếu `Identified` |
| P05 | `copyEntries(Map<Integer,String>, Map<Number,CharSequence>)` | PASS | Hai tham số kiểu có quan hệ |
| N05 | `copyEntries(Map<String,Integer>, Map<Number,CharSequence>)` | FAIL | Sai cả khóa và giá trị |
| N06 | Hai overload khác `List<String>` và `List<Integer>` | FAIL | Erasure và name clash |
| P06 | `describe(List<Integer>)` | PASS | Wildcard không yêu cầu biết loại phần tử |

Trong pipeline build, nhóm **positive** phải luôn biên dịch thành công; nhóm **negative** là các tệp test/fixture tách khỏi source sản phẩm và được kiểm tra theo **kỳ vọng compiler thất bại**. Nếu dùng công cụ kiểm thử biên dịch hoặc một build script riêng, hãy xác nhận cả mã thoát lẫn nguyên nhân chẩn đoán.

Không đặt negative fixtures vào cùng nguồn sản phẩm rồi bỏ qua lỗi: cách đó sẽ làm các bước build thông thường thất bại. Đây là **kiểm tra hợp đồng kiểu** độc lập, bổ sung cho unit test runtime.

### Khi nào nên thay đổi chữ ký?

Một thay đổi từ:

```java
static <T> void appendAll(Collection<T> source, Collection<T> destination)
```

sang:

```java
static <T> void appendAll(
        Collection<? extends T> source,
        Collection<? super T> destination)
```

mở rộng được tập lời gọi hợp lệ. Nhưng trước khi sửa một API đã công bố, cần kiểm tra:

- **Hành vi trong thân phương thức:** chữ ký mới có vẫn cho phép những thao tác cần thiết không?
- **Tương thích mã nguồn:** các lời gọi hiện có và các overload xung quanh có còn suy luận không mơ hồ không?
- **Erasure và tương thích nhị phân:** chữ ký JVM, kiểu trả về bị erase và các bound có đổi không?
- **Giao ước nghiệp vụ:** việc nhận kiểu nguồn/đích rộng hơn có thể gây hành vi bị cấm, chẳng hạn tự ý thay thế dữ liệu đã có hay không?

Không phải thay đổi wildcard nào cũng đổi chữ ký JVM sau erasure; nhưng vì generic API có thể tương tác với overload resolution, type inference, reflection và binary clients, vẫn cần đánh giá theo cả source compatibility lẫn binary compatibility khi phát hành thư viện.

## 13. Các lỗi thường gặp khi thiết kế bài kiểm tra

| Nhầm lẫn | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Chạy được tức là chữ ký đúng.” | Runtime test không bao phủ những lời gọi phải bị từ chối trước khi chạy. | Có cả positive và negative compilation. |
| “`List<Integer>` là `List<Number>` vì `Integer extends Number`.” | Generic bất biến. | Dùng `? extends Number` cho nguồn đọc. |
| “`? super Integer` đọc chắc chắn ra `Integer`.” | Đích có thể là `List<Object>`. | Đọc như `Object` hoặc dùng loại phần tử cụ thể. |
| “`<T>` bắt buộc mọi đối số cùng một lớp runtime.” | Compiler có thể suy luận một supertype chung. | Xác định chính xác các ràng buộc cần giữa tham số/kiểu trả về. |
| “Hai overload khác nhau bởi `List<String>` và `List<Integer>`.” | Erasure khiến chữ ký xung đột. | Đổi tên hoặc dùng một phương thức generic chung. |
| “Không compile vì `-Xlint` nên đó là negative test.” | Warning không nhất thiết là lỗi. | Phân biệt compiler error với warning; chỉ dùng `-Werror` khi có chính sách rõ. |
| “Ép kiểu raw là cách làm cho API linh hoạt hơn.” | Có thể làm mất an toàn kiểu và gây heap pollution. | Dùng tham số kiểu, wildcard và validation tại ranh giới. |
| “Dùng thêm nhiều bound luôn tốt hơn.” | Thu hẹp lời gọi hợp lệ và có thể ảnh hưởng erasure. | Chỉ khai báo bound thân hàm thật sự cần. |

## 14. Bài tập tự thực hành

### Bài 1 — Thiết kế chữ ký để đạt bảng kỳ vọng

Viết phương thức `moveValues` sao cho:

- Nhận `List<Integer>` → `List<Number>`: **PASS**.
- Nhận `List<Integer>` → `List<Object>`: **PASS**.
- Nhận `List<String>` → `List<CharSequence>`: **PASS**.
- Nhận `List<Number>` → `List<Integer>`: **FAIL**.
- Nhận `List<String>` → `List<Integer>`: **FAIL**.

**Gợi ý:** Dùng `<T>` với producer `Collection<? extends T>` và consumer `Collection<? super T>`. Sau đó viết một chương trình positive và một chương trình negative riêng để quan sát kết quả.

### Bài 2 — Sửa ràng buộc đang quá rộng

Đoạn sau không bảo đảm mọi phần tử đều so sánh được:

```java
static <T> T larger(T left, T right) {
    // Không thể gọi left.compareTo(right) với T chưa bị ràng buộc.
    return left;
}
```

Yêu cầu sửa để có thể gọi `compareTo` một cách an toàn. Kiểm chứng `String` và `Integer` khi dùng riêng từng cặp; thử một lớp không triển khai `Comparable`.

**Gợi ý:** `<T extends Comparable<? super T>>` là một bound thông dụng.

### Bài 3 — Kiểm tra nested generic

Tạo:

```java
List<List<Integer>> groups =
        new ArrayList<List<Integer>>();
```

Hãy giải thích vì sao phép gán sang `List<List<? extends Number>>` bị từ chối, nhưng sang `List<? extends List<? extends Number>>` có thể hợp lệ. Kiểm tra xem có được thêm một `List<Double>` vào biến thứ hai không, và vì sao.

### Bài 4 — Thiết kế phương thức sao chép `Map`

Viết `copyEntries` nhận `Map<Integer, String>` làm nguồn và `Map<Number, CharSequence>` làm đích, nhưng từ chối `Map<String, Integer>` ghi vào `Map<Number, CharSequence>`. Không dùng raw type hoặc unchecked cast.

**Gợi ý:** `<K, V>` với wildcard `extends` ở nguồn và `super` ở đích.

### Bài 5 — Phân loại warning và error

Đọc ba trường hợp:

```java
List<String> names = new ArrayList<String>();

// A: lỗi biên dịch nếu bỏ comment.
// names.add(99);

// B: cảnh báo khi bật -Xlint:rawtypes/-Xlint:unchecked.
List raw = names;
raw.add(99);

// C: lỗi ở runtime có thể xuất hiện khi đọc phần tử đã bị chèn sai.
// String second = names.get(0);
```

**Lưu ý khi thực hành:** với đoạn trên, `names` ban đầu rỗng nên phải cân nhắc chỉ số phần tử thực sự được thêm. Sau `raw.add(99)`, phần tử sai kiểu nằm ở chỉ số 0. Hãy phân biệt lúc compiler báo warning ở B với lúc phép đọc gây `ClassCastException` ở C nếu bỏ comment.

### Bài 6 — Đánh giá một thay đổi thư viện

Một nhóm đề xuất đổi phương thức thư viện từ `Collection<T>` sang `Collection<? extends T>` để chấp nhận nhiều caller hơn. Hãy liệt kê positive cases được mở rộng, các thao tác `add` trong thân hàm có thể không còn biên dịch, và những điểm cần kiểm tra với overload/type inference trước khi phát hành bản mới.

## 15. Checklist trước khi chấp nhận chữ ký generic

Tự trả lời được các câu hỏi sau:

1. **Đọc hay ghi?** Mỗi tham số collection trong phương thức là producer, consumer, hay cả hai?
2. **Có quan hệ nào giữa tham số không?** Nếu có, các biến `T`/`K`/`V` có liên kết được quan hệ đó không?
3. **Cần bound nào?** Bound lớp/giao diện có phản ánh đúng phương thức được sử dụng không?
4. **Tập lời gọi hợp lệ đã đủ rộng chưa?** Positive cases của caller thường gặp có biên dịch không?
5. **Tập lời gọi bị cấm có thực sự bị từ chối không?** Negative cases có báo lỗi biên dịch đúng nguyên nhân không?
6. **Có chạm vào erasure không?** Overload, bridge method, raw type và bound đầu tiên có thể ảnh hưởng API không?
7. **Có cảnh báo unchecked không?** Nếu có, có phải vì một ranh giới legacy cần validation, hay chữ ký đang được thiết kế thiếu an toàn?
8. **Mã runtime có điều kiện ngoài hệ kiểu không?** Null, danh sách rỗng, khóa trùng, thread-safety và các quy tắc nghiệp vụ vẫn phải kiểm thử riêng.

## 16. Tài liệu chính thức

- [Java Language Specification `4.4 — Type Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): tham số kiểu và bounds.
- [Java Language Specification `4.5 — Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): kiểu tham số hóa, wildcard và quan hệ kiểu.
- [Java Language Specification `4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): chữ ký sau erasure.
- [Java Language Specification `5.1.10 — Capture Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10): cách compiler xử lý wildcard.
- [Java Language Specification `8.4.4 — Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): khai báo type parameter của phương thức.
- [Java Language Specification `15.12 — Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): điều kiện áp dụng method và overload resolution.
- [Tài liệu `javac` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): kiểm tra `--release`, `-Xlint` và các tùy chọn biên dịch.
- [API `Collection<E>` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): mô hình phương thức collection và chữ ký generic hiện hành.

**Kết quả mong muốn của một API generic tốt:** Những lời gọi đúng theo hợp đồng có thể được compiler chứng minh là an toàn, và những lời gọi phá vỡ hợp đồng bị phát hiện **trước khi chạy**. Dùng bảng positive/negative compilation song song với ví dụ runtime là một cách trực tiếp để kiểm chứng thiết kế này trong Java hiện đại.
