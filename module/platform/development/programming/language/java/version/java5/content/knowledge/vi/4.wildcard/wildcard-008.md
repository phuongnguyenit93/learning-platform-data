# Quan hệ tương thích giữa các kiểu wildcard

## 1. Vấn đề: kiểu phần tử có quan hệ kế thừa, nhưng generic thì sao?

Trong Java, `Integer` là lớp con của `Number`, và `Number` là lớp con của `Object`. Tuy nhiên, điều đó **không đồng nghĩa** `List<Integer>` là kiểu con của `List<Number>`. Java generics, được giới thiệu từ **Java 5**, có tính **bất biến theo tham số kiểu** (*invariance*): hai cách chuyên biệt hóa một kiểu generic bằng các đối số kiểu khác nhau không mặc nhiên có quan hệ kế thừa với nhau.

Wildcard (`?`) giúp mô tả một **tập các đối số kiểu có thể chấp nhận**. Từ đó, trình biên dịch có thể cho phép một số phép gán và lời gọi phương thức an toàn mà không phải từ bỏ kiểm tra kiểu.

Bài này tập trung vào những quan hệ vẫn cần thiết trong Java hiện đại:

- Từ kiểu cụ thể sang `? extends T`, `? super T` và `?`.
- Từ wildcard này sang wildcard khác, gồm chiều tương thích của `extends` và `super`.
- Giới hạn của phép gán giữa các kiểu generic có wildcard.
- Ảnh hưởng của quan hệ kiểu đến thao tác đọc/ghi, chọn chữ ký API và generic methods.

**Mục tiêu:** Có thể tự xác định một phép gán như `List<? extends Integer>` → `List<? extends Number>` hoặc `List<? super Number>` → `List<? super Integer>` có biên dịch được hay không, đồng thời giải thích *vì sao*.

## 2. Nền tảng: đừng nhầm kế thừa với tính tương thích của generic

Xét ba kiểu:

```java
Integer value = Integer.valueOf(10);
Number number = value;    // Hợp lệ: Integer là subtype của Number.
Object object = number;   // Hợp lệ: Number là subtype của Object.
```

Đối với danh sách generic:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> integers = new ArrayList<Integer>();

// Không hợp lệ: List<Integer> KHÔNG là subtype của List<Number>.
// List<Number> numbers = integers;

// Hợp lệ: ArrayList<Integer> triển khai List<Integer>.
List<Integer> sameElementType = new ArrayList<Integer>();

// Hợp lệ nhờ wildcard có giới hạn trên.
List<? extends Number> numberSource = integers;
```

**Vì sao `List<Integer>` không gán được cho `List<Number>`?** Nếu phép gán đó hợp lệ, mã dùng `List<Number>` sẽ được phép thêm một `Double` vào danh sách thực sự được khai báo `List<Integer>`. Điều này phá vỡ bảo đảm kiểu của `List<Integer>`.

Phân biệt hai loại quan hệ:

| Quan hệ | Kết quả | Giải thích |
| --- | --- | --- |
| `Integer` → `Number` | Hợp lệ | Quan hệ subtype thông thường. |
| `ArrayList<Integer>` → `List<Integer>` | Hợp lệ | `ArrayList<E>` triển khai `List<E>` với **cùng** kiểu phần tử `E`. |
| `List<Integer>` → `List<Number>` | Không hợp lệ | Generic invariant theo đối số kiểu. |
| `List<Integer>` → `List<? extends Number>` | Hợp lệ | `Integer` thỏa giới hạn trên `Number`. |
| `List<Number>` → `List<? super Integer>` | Hợp lệ | `Number` là kiểu cha của `Integer`. |

Trong toàn bài, ký hiệu `A → B` có nghĩa là **giá trị/biến có kiểu tĩnh `A` có thể được gán cho biến kiểu `B` mà không cần cast**. Ký hiệu này mô tả phép gán do trình biên dịch kiểm tra, không phải thao tác chuyển đổi đối tượng thành một danh sách khác.

## 3. Ba dạng wildcard và hướng chấp nhận kiểu

| Dạng khai báo | Kiểu phần tử thực tế có thể là | Điều được bảo đảm |
| --- | --- | --- |
| `List<? extends Number>` | `List<Integer>`, `List<Double>`, `List<Number>` và các subtype khác của `Number` | Mỗi phần tử đọc ra đều gán được cho `Number`. |
| `List<? super Integer>` | `List<Integer>`, `List<Number>`, `List<Object>` | Có thể thêm một giá trị `Integer`; khi đọc, chỉ chắc chắn nhận được `Object`. |
| `List<?>` | `List<String>`, `List<Integer>`, `List<Object>`, ... | Không biết kiểu phần tử; có thể đọc ra `Object`. |

Ở đây, `? extends Number` nghĩa là *một kiểu cụ thể chưa biết thuộc phía dưới hoặc chính `Number`*; `? super Integer` nghĩa là *một kiểu cụ thể chưa biết thuộc phía trên hoặc chính `Integer`*. Không thể hiểu `?` là một kiểu độc lập có thể tùy ý thay đổi tại từng lần đọc/ghi: trong một lần sử dụng, trình biên dịch phải bảo vệ tính nhất quán của kiểu ẩn đó.

### Hình dung theo trục kế thừa

```text
                  Object
                    |
                  Number
                 /      \
             Integer   Double

List<? extends Number>  chấp nhận các list có kiểu phần tử
                         là Number hoặc subtype của Number.

List<? super Integer>   chấp nhận các list có kiểu phần tử
                         là Integer, Number hoặc Object.

List<?>                 chấp nhận list với mọi kiểu phần tử
                         tham chiếu.
```

Một đối tượng danh sách có thể đồng thời khớp nhiều wildcard: `List<Number>` tương thích với cả `List<? extends Number>` và `List<? super Integer>`. Sự trùng nhau này **không** làm hai kiểu wildcard trở thành tương đương.

## 4. Quan hệ tương thích của wildcard giới hạn trên: `extends`

Nếu `S` là subtype của `T`, thì với cùng một kiểu generic `G`, ta có quan hệ thường dùng:

```text
S <: T
    => G<? extends S> <: G<? extends T>
```

Giới hạn trên **càng rộng** thì kiểu wildcard càng chấp nhận nhiều đối số kiểu cụ thể. Ví dụ, `Integer <: Number <: Object`:

```java
import java.util.ArrayList;
import java.util.List;

List<? extends Integer> integers = new ArrayList<Integer>();

List<? extends Number> numbers = integers;  // Hợp lệ.
List<? extends Object> objects = numbers;   // Hợp lệ.
List<?> anything = objects;                 // Hợp lệ.
```

Minh họa quan hệ gán:

```text
List<? extends Integer>
          |
          v
List<? extends Number>
          |
          v
List<? extends Object>
          |
          v
  (có thể dùng như List<?>)
```

`List<?>` về khả năng chấp nhận các danh sách thông thường gần với `List<? extends Object>`; trong cả hai trường hợp bạn chỉ được đọc phần tử dưới kiểu bảo đảm là `Object`. Chúng không mang thông tin để tự suy ra một giới hạn cụ thể như `Number`.

Các phép gán sau **không** hợp lệ:

```java
List<? extends Number> numbers = new ArrayList<Integer>();

// Không hợp lệ: Number có thể là Double, không chắc là Integer.
// List<? extends Integer> onlyIntegers = numbers;

List<?> unknown = new ArrayList<String>();

// Không hợp lệ: List<?> có thể chứa String.
// List<? extends Number> numeric = unknown;
```

**Quy tắc nhớ:** Với hai kiểu đều dùng `? extends`, đi từ giới hạn **hẹp** (subtype) sang giới hạn **rộng** (supertype) thì an toàn. Chiều ngược lại không được bảo đảm.

## 5. Quan hệ tương thích của wildcard giới hạn dưới: `super`

Đối với `? super T`, chiều tương thích **đảo ngược** so với `? extends T`.

Nếu `S <: T`, thì:

```text
S <: T
    => G<? super T> <: G<? super S>
```

Chẳng hạn `Integer <: Number`. Một danh sách đủ khả năng chứa mọi `Number` chắc chắn chứa được `Integer`; nhưng danh sách chỉ được bảo đảm chứa `Integer` chưa chắc chứa được mọi `Number`.

```java
import java.util.ArrayList;
import java.util.List;

List<? super Number> numberSink = new ArrayList<Object>();

// Hợp lệ: đích chấp nhận Integer vì đã chấp nhận Number.
List<? super Integer> integerSink = numberSink;
integerSink.add(Integer.valueOf(7));

// Hợp lệ: mọi tham số kiểu vẫn là một kiểu tham chiếu.
List<?> unknown = integerSink;
Object first = unknown.get(0);
```

Quan hệ này có thể biểu diễn:

```text
List<? super Object>
         |
         v
List<? super Number>
         |
         v
List<? super Integer>
         |
         v
       List<?>
```

Tại mỗi mũi tên, **kiểu phía trên gán được cho kiểu phía dưới**. Không hiểu sơ đồ là danh sách thay đổi kiểu phần tử khi gán: cùng một đối tượng `ArrayList<Object>` có thể được tham chiếu qua nhiều biến với khả năng thao tác khác nhau.

Chiều ngược lại không hợp lệ:

```java
List<? super Integer> integerSink = new ArrayList<Integer>();

// Không hợp lệ: integerSink có thể là List<Integer>,
// nên không chắc nhận được một Number bất kỳ.
// List<? super Number> numberSink = integerSink;
```

**Quy tắc nhớ:** Với hai kiểu đều dùng `? super`, khi đi từ **giới hạn kiểu cha** sang **giới hạn kiểu con**, phép gán an toàn. Đây là dạng *contravariance ở vị trí sử dụng* (use-site variance).

## 6. Bảng kiểm tra phép gán: trường hợp đúng và sai

Giả sử các kiểu `Integer <: Number <: Object`; các ví dụ không dùng raw type hoặc cast:

| Kiểu nguồn | Kiểu đích | Gán được? | Lý do |
| --- | --- | --- | --- |
| `List<Integer>` | `List<Number>` | **Không** | Generic invariant. |
| `List<Integer>` | `List<? extends Number>` | **Có** | `Integer` nằm trong giới hạn trên `Number`. |
| `List<Double>` | `List<? extends Number>` | **Có** | `Double` cũng là subtype của `Number`. |
| `List<Object>` | `List<? extends Number>` | **Không** | `Object` rộng hơn `Number`. |
| `List<Number>` | `List<? super Integer>` | **Có** | `Number` là supertype của `Integer`. |
| `List<Object>` | `List<? super Integer>` | **Có** | `Object` là supertype của `Integer`. |
| `List<Integer>` | `List<? super Number>` | **Không** | Không thể thêm `Double` như một `Number` vào `List<Integer>`. |
| `List<? extends Integer>` | `List<? extends Number>` | **Có** | Giới hạn trên được mở rộng. |
| `List<? extends Number>` | `List<? extends Integer>` | **Không** | Không thể thu hẹp giới hạn trên. |
| `List<? super Number>` | `List<? super Integer>` | **Có** | Giới hạn dưới được thu hẹp. |
| `List<? super Integer>` | `List<? super Number>` | **Không** | Không thể mở rộng giới hạn dưới như vậy. |
| `List<? extends Number>` | `List<?>` | **Có** | Kiểu đích không yêu cầu giới hạn số. |
| `List<? super Integer>` | `List<?>` | **Có** | `List<?>` chấp nhận mọi kiểu phần tử. |
| `List<?>` | `List<? extends Number>` | **Không** | Phần tử của `List<?>` có thể không phải `Number`. |

### Ví dụ có thể đặt vào một chương trình Java 5

```java
import java.util.ArrayList;
import java.util.List;

public class WildcardAssignments {
    public static void main(String[] args) {
        List<Integer> integers = new ArrayList<Integer>();
        integers.add(12);

        List<Number> numbers = new ArrayList<Number>();
        numbers.add(Integer.valueOf(15));

        List<Object> objects = new ArrayList<Object>();
        objects.add("khác kiểu số");

        List<? extends Number> readIntegers = integers;
        List<? extends Number> readNumbers = numbers;
        List<? super Integer> writeIntoNumbers = numbers;
        List<? super Integer> writeIntoObjects = objects;

        List<? extends Object> anyRead = readIntegers;
        List<?> anyList = writeIntoObjects;

        Number first = readIntegers.get(0);
        writeIntoNumbers.add(Integer.valueOf(20));
        writeIntoObjects.add(Integer.valueOf(21));

        System.out.println(first);                 // 12
        System.out.println(readNumbers.get(0));    // 15
        System.out.println(anyRead.size());        // 1
        System.out.println(anyList.size());        // 2
    }
}
```

Mỗi phép gán đều thay đổi **kiểu tham chiếu tĩnh** mà trình biên dịch dùng để kiểm tra thao tác. Chúng không sao chép danh sách. Thay đổi qua một tham chiếu có thể nhìn thấy qua các tham chiếu khác trỏ tới cùng đối tượng.

## 7. Không thể suy ra quan hệ chung giữa `? extends T` và `? super T`

Hai wildcard có ý nghĩa khác nhau:

- `List<? extends Number>`: phần tử đọc ra luôn là `Number` hoặc subtype; thích hợp cho **nguồn cung cấp số**.
- `List<? super Integer>`: có thể thêm `Integer`; thích hợp cho **đích nhận Integer**.

Không có quy tắc gán tổng quát từ một dạng sang dạng kia:

```java
List<? extends Number> source = new ArrayList<Double>();

// Không hợp lệ: nếu đích là List<Double>, không thể thêm Integer.
// List<? super Integer> target = source;

List<? super Integer> sink = new ArrayList<Object>();

// Không hợp lệ: nếu sink thực sự là List<Object>,
// thì phần tử đọc ra không đảm bảo thuộc Number.
// List<? extends Number> numericSource = sink;
```

**Một đối tượng cụ thể có thể phù hợp với cả hai dạng** mà không làm phép gán giữa **hai biến wildcard** trở nên hợp lệ:

```java
List<Number> data = new ArrayList<Number>();

List<? extends Number> reader = data; // Hợp lệ.
List<? super Integer> writer = data;  // Hợp lệ.

// Không suy ra được rằng hai kiểu wildcard nói chung tương thích.
// List<? super Integer> otherWriter = reader; // Lỗi.
// List<? extends Number> otherReader = writer; // Lỗi.
```

Lý do nằm ở **thông tin kiểu tĩnh** mà biến giữ lại. `reader` không nói list thực là `List<Number>`; nó cũng có thể là `List<Double>`. `writer` không nói list thực là `List<Number>`; nó có thể là `List<Object>`.

## 8. Quan hệ kiểu quyết định thao tác đọc/ghi

Phép gán hợp lệ là một chuyện, **khả năng thao tác** trên biến sau phép gán là chuyện khác.

| Biến | Đọc `get(0)` an toàn dưới kiểu nào? | `add` phần tử khác `null` nào an toàn về kiểu? |
| --- | --- | --- |
| `List<Number> values` | `Number` | `Number` và subtype của nó. |
| `List<? extends Number> values` | `Number` | Không có giá trị thông thường nào được bảo đảm. |
| `List<? super Integer> values` | `Object` | `Integer` và subtype của nó. |
| `List<?> values` | `Object` | Không có giá trị thông thường nào được bảo đảm. |

Ví dụ:

```java
List<Integer> original = new ArrayList<Integer>();
original.add(3);

List<? extends Number> producer = original;
Number n = producer.get(0); // Được đọc dưới kiểu Number.
// producer.add(Integer.valueOf(4)); // Lỗi biên dịch.

List<? super Integer> consumer = original;
consumer.add(Integer.valueOf(4));  // Được thêm Integer.
Object readBack = consumer.get(0); // Chỉ chắc chắn kiểu Object.
// Integer exact = consumer.get(0); // Lỗi biên dịch.
```

**Điểm thường bị hiểu sai:** `? extends Number` không tạo collection bất biến. `producer.clear()` hoặc `producer.remove(0)` vẫn có thể biên dịch vì không yêu cầu cung cấp một phần tử thuộc kiểu ẩn. `add(null)` cũng có thể qua kiểm tra kiểu nhưng list cụ thể có thể cấm `null`. Một list không hỗ trợ sửa đổi có thể ném `UnsupportedOperationException` với `clear`/`add` ngay cả khi kiểu tĩnh cho phép lời gọi.

Quy tắc thiết kế thông dụng **PECS** (*Producer Extends, Consumer Super*) mô tả chính xác hai chiều:

> Nếu một tham số chủ yếu **cung cấp `T`** cho phương thức, cân nhắc `? extends T`. Nếu nó chủ yếu **nhận `T`**, cân nhắc `? super T`.

PECS là công cụ thiết kế chữ ký API; nó không thay thế việc kiểm tra phần tử, tính sửa đổi được hoặc những điều kiện nghiệp vụ khác.

## 9. Áp dụng vào phương thức tổng quát và Collections

### 9.1. Phương thức nhận nguồn chỉ đọc

```java
import java.util.List;

public static double sum(List<? extends Number> values) {
    double result = 0.0;
    for (Number value : values) {
        if (value == null) {
            throw new IllegalArgumentException("Không chấp nhận null");
        }
        result += value.doubleValue();
    }
    return result;
}
```

`sum(List<Integer>)`, `sum(List<Double>)` và `sum(List<Number>)` đều có thể biên dịch. Chữ ký `sum(List<Number>)` sẽ bỏ lỡ hai trường hợp đầu. Khi cần tính toán tiền tệ hoặc số thập phân chính xác, việc cộng bằng `double` có giới hạn về độ chính xác; ví dụ này chỉ dùng để minh họa quan hệ kiểu.

### 9.2. Phương thức vừa lấy từ nguồn vừa thêm vào đích

Chữ ký tổng quát kết nối kiểu `T` giữa nguồn và đích:

```java
import java.util.List;

public static <T> void append(
        List<? super T> destination,
        List<? extends T> source) {
    for (T item : source) {
        destination.add(item);
    }
}
```

Gọi với các kiểu khác nhau:

```java
List<Integer> integers = new ArrayList<Integer>();
integers.add(1);
integers.add(2);

List<Number> numbers = new ArrayList<Number>();
List<Object> objects = new ArrayList<Object>();

append(numbers, integers); // Hợp lệ: Number nhận Integer.
append(objects, integers); // Hợp lệ: Object nhận Integer.
// append(integers, numbers); // Không hợp lệ: đích không nhận Number bất kỳ.
```

**Lưu ý:** Đoạn gọi trên giả định đã import `java.util.List` và `java.util.ArrayList`, đồng thời `append` là phương thức đã khai báo trong cùng phạm vi có thể gọi. `append` yêu cầu đích hỗ trợ `add`; một danh sách không cho phép sửa đổi vẫn có thể gây lỗi tại runtime.

Trong thư viện chuẩn, chữ ký của `Collections.copy` cũng biểu diễn quan hệ này:

```java
public static <T> void copy(
        List<? super T> dest,
        List<? extends T> src)
```

Tuy cùng ý tưởng **nguồn `extends`, đích `super`**, `Collections.copy` **ghi đè các vị trí có sẵn** trong `dest` và yêu cầu danh sách đích có ít nhất số phần tử bằng danh sách nguồn; nó không thêm phần tử vào cuối như `append`.

Ví dụ hợp lệ:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Integer> src = Arrays.asList(2, 4, 6);
List<Number> dest = new ArrayList<Number>();
dest.add(0);
dest.add(0);
dest.add(0);

Collections.copy(dest, src);
System.out.println(dest); // [2, 4, 6]
```

### 9.3. Khi nào cần `<T>` thay vì chỉ wildcard?

Hai chữ ký sau có mục tiêu khác nhau:

```java
// Đọc chung như Number: không cần giữ subtype khi trả về.
public static Number firstAsNumber(List<? extends Number> xs) {
    return xs.get(0);
}

// Trả về đúng kiểu phần tử T được suy luận từ đầu vào.
public static <T extends Number> T firstExact(List<T> xs) {
    return xs.get(0);
}
```

`firstExact(List<Integer>)` có kiểu trả về `Integer`; `firstAsNumber(List<Integer>)` có kiểu trả về tĩnh là `Number`. Cả hai ví dụ giả định danh sách không rỗng. `<T extends Number>` **khai báo tham số kiểu của phương thức**, còn `? extends Number` **đặt wildcard làm đối số kiểu của `List`**.

## 10. Cẩn thận với generic lồng nhau

Một quan hệ kiểu đúng ở bên trong **không tự động** làm toàn bộ kiểu ngoài tương thích:

```java
import java.util.ArrayList;
import java.util.List;

List<List<Integer>> groups = new ArrayList<List<Integer>>();

// Không biên dịch: List<List<Integer>> không phải
// List<List<? extends Number>> do List<...> bên ngoài invariant.
// List<List<? extends Number>> wrong = groups;

// Hợp lệ: wildcard nằm ở cấp ngoài và cấp trong.
List<? extends List<? extends Number>> readableGroups = groups;
```

Giải thích từng bước:

1. `List<Integer>` tương thích với `List<? extends Number>`.
2. Nhưng `List<List<Integer>>` **không** tương thích với `List<List<? extends Number>>` vì tham số kiểu của **List ngoài** là invariant.
3. `List<? extends List<? extends Number>>` giải quyết đúng nhu cầu chỉ đọc: nó chấp nhận một danh sách ngoài có các phần tử thuộc một kiểu con thích hợp của `List<? extends Number>`.

Khi đọc `readableGroups.get(0)`, bạn có thể dùng giá trị như `List<? extends Number>`; phần tử đọc từ danh sách con có thể dùng như `Number`. Không được vì thế thêm một danh sách con bất kỳ vào `readableGroups`.

Tương tự, với `Map<K, V>`, **hai đối số kiểu được kiểm tra độc lập**:

```java
import java.util.HashMap;
import java.util.Map;

Map<Integer, String> original = new HashMap<Integer, String>();

Map<? extends Number, ? extends CharSequence> readable = original;
// Number key = readable.keySet().iterator().next();
// CharSequence value = readable.get(Integer.valueOf(1));
```

Trong ví dụ `Map`, cả khóa và giá trị đều được nhìn qua wildcard có giới hạn trên. Không được tùy ý `put` một khóa `Number` và giá trị `CharSequence` vì kiểu thực có thể chính là `Integer` và `String`. `Map.get(Object)` là phương thức nhận `Object`; lời gọi đọc thành công không chứng minh rằng có thể `put` cùng một khóa vào map.

## 11. Lỗi biên dịch, wildcard capture và cách sửa

### Lỗi 1: gán ngược chiều `extends`

```java
List<? extends Number> values = new ArrayList<Integer>();
// List<? extends Integer> narrower = values; // Sai.
```

Vì `values` cũng có thể đại diện cho `List<Double>`, không thể bảo đảm nó chỉ chứa `Integer`. Nếu API thực sự chỉ nhận số nguyên, yêu cầu một kiểu phù hợp ngay từ chữ ký hoặc xử lý dữ liệu theo hợp đồng rõ ràng.

### Lỗi 2: gán ngược chiều `super`

```java
List<? super Integer> values = new ArrayList<Integer>();
// List<? super Number> widerInput = values; // Sai.
```

Không thể hứa với phía gọi rằng danh sách chấp nhận mọi `Number` khi giá trị thực tế có thể chỉ là `List<Integer>`.

### Lỗi 3: nhầm kiểu của đối tượng thật với kiểu tĩnh của biến

```java
List<Integer> original = new ArrayList<Integer>();
List<? extends Number> reader = original;

// Trình biên dịch không dùng kiến thức rằng lúc đầu reader
// nhận original để cho phép thêm Integer qua wildcard.
// reader.add(Integer.valueOf(1)); // Sai.
```

Tham chiếu `reader` có thể được gán danh sách subtype khác ở một chỗ khác trong mã, nên trình biên dịch phải tôn trọng **chữ ký `List<? extends Number>`**.

### Lỗi 4: hai wildcard không nhất thiết là cùng một kiểu ẩn

```java
public static void appendWrong(
        List<? extends Number> a,
        List<? extends Number> b) {
    // b.add(a.get(0)); // Sai: kiểu phần tử ẩn của a và b có thể khác nhau.
}
```

Ví dụ `a` có thể là `List<Integer>`, còn `b` là `List<Double>`. Để biểu đạt quan hệ nguồn/đích, dùng một tham số kiểu `<T>` cùng `? extends T` và `? super T` như trong `append`.

### Lỗi 5: cần giữ đúng một kiểu ẩn trong thao tác nội bộ

`List<?>` cho phép đọc phần tử như `Object`, nhưng gọi `set(index, Object)` không an toàn. Khi chỉ muốn hoán đổi **hai phần tử của chính cùng một danh sách**, helper generic có thể *capture* kiểu ẩn:

```java
import java.util.List;

public static void swapFirstTwo(List<?> values) {
    if (values.size() < 2) {
        return;
    }
    swapCaptured(values);
}

private static <T> void swapCaptured(List<T> values) {
    T first = values.get(0);
    values.set(0, values.get(1));
    values.set(1, first);
}
```

`swapCaptured` sử dụng **cùng một `T`** cho cả hai thao tác trong danh sách, nên không đưa phần tử của kiểu khác vào. Đây là kỹ thuật **wildcard capture** có từ generics Java 5 và vẫn được trình biên dịch sử dụng. Nếu danh sách thực tế không cho sửa đổi, thao tác `set` vẫn có thể ném `UnsupportedOperationException` ở runtime.

Tránh dùng raw type hoặc cast không kiểm tra để “sửa” lỗi kiểu: những cách đó làm mất khả năng phát hiện sai sót ở thời điểm biên dịch.

## 12. Bài tập có lời giải

### Bài 1 — Xác định phép gán nào hợp lệ

Cho các biến:

```java
List<Integer> a = new ArrayList<Integer>();
List<Number> b = new ArrayList<Number>();
List<Object> c = new ArrayList<Object>();
```

Hãy dự đoán kết quả:

| Câu lệnh | Kết quả | Giải thích |
| --- | --- | --- |
| `List<? extends Number> x = a;` | **Đúng** | `Integer <: Number`. |
| `List<? super Integer> x = b;` | **Đúng** | `Number :> Integer`. |
| `List<? super Number> x = a;` | **Sai** | `Integer` không nhận được mọi `Number`. |
| `List<? extends Number> x = c;` | **Sai** | `Object` không bảo đảm là `Number`. |
| `List<?> x = c;` | **Đúng** | Wildcard không giới hạn nhận mọi kiểu phần tử. |

### Bài 2 — Xác định chiều đúng giữa hai wildcard

```java
List<? extends Integer> exInt = new ArrayList<Integer>();
List<? extends Number> exNumber = exInt; // Đúng.

List<? super Number> superNumber = new ArrayList<Object>();
List<? super Integer> superInt = superNumber; // Đúng.

// List<? extends Integer> back1 = exNumber; // Sai.
// List<? super Number> back2 = superInt;     // Sai.
```

Đáp án: `extends` cho phép chuyển từ **giới hạn trên hẹp hơn → rộng hơn**; `super` cho phép chuyển từ **giới hạn dưới rộng hơn → hẹp hơn**.

### Bài 3 — Chọn đúng chữ ký cho API

Yêu cầu: một phương thức nhận các `Integer` từ danh sách nguồn và thêm chúng vào một danh sách đích có thể là `List<Integer>`, `List<Number>` hoặc `List<Object>`. Dùng kiểu nào cho đích?

**Đáp án:** `List<? super Integer>` vì cả ba loại danh sách đều chứa được `Integer`.

```java
public static void appendIntegers(
        List<? super Integer> target,
        List<? extends Integer> source) {
    for (Integer value : source) {
        target.add(value);
    }
}
```

Vì `Integer` là `final`, giới hạn `? extends Integer` ở đây thường không tạo nhiều khả năng hơn `List<Integer>`. Trong API tổng quát, cách viết `<T> append(List<? super T>, List<? extends T>)` linh hoạt và diễn đạt mối quan hệ kiểu rõ hơn.

### Bài 4 — Generic lồng nhau

Tại sao đoạn sau không biên dịch?

```java
List<List<Integer>> groups = new ArrayList<List<Integer>>();
// List<List<? extends Number>> view = groups;
```

**Đáp án:** Kiểu phần tử của `List` ngoài được yêu cầu chính xác là `List<? extends Number>`, trong khi `groups` có kiểu phần tử chính xác là `List<Integer>`. Quan hệ wildcard ở tầng trong không phá vỡ invariance ở tầng ngoài. Nếu mục tiêu là chỉ đọc, có thể dùng:

```java
List<? extends List<? extends Number>> view = groups;
```

### Câu hỏi tự kiểm tra

1. **`List<Integer>` có phải subtype của `List<Number>`?** Không; generic invariant.
2. **`List<? extends Integer>` có gán được cho `List<? extends Number>`?** Có.
3. **`List<? super Number>` có gán được cho `List<? super Integer>`?** Có.
4. **`List<? extends Number>` có gán trực tiếp cho `List<? super Integer>`?** Không có quy tắc cho phép phép gán đó trong trường hợp tổng quát.
5. **Đọc `List<? super Integer>` dưới kiểu nào luôn an toàn?** `Object`.
6. **Đọc `List<? extends Number>` dưới kiểu nào luôn an toàn?** `Number` (cũng có thể dùng `Object`).
7. **`List<?>` có làm đối tượng thành immutable?** Không; nó chỉ hạn chế thao tác theo thông tin kiểu tĩnh.
8. **Có cần `<T>` khi phương thức chỉ đọc `Number` mà không trả về subtype cụ thể?** Thường không; `List<? extends Number>` đã đủ.

## 13. Nguyên tắc áp dụng trong Java hiện đại

Khi đọc một chữ ký generic có wildcard, hãy xác định **kiểu generic bên ngoài**, **giới hạn của đối số kiểu bên trong** và **hướng dùng dữ liệu**. Với `S <: T`, hai quan hệ cốt lõi cần nhớ là:

```text
G<? extends S>  ->  G<? extends T>   // extends: subtype -> supertype
G<? super T>    ->  G<? super S>     // super: supertype -> subtype

G<S>            -X-> G<T>           // Không tự động hợp lệ
                                        // chỉ vì S <: T
```

Thêm vào đó, `G<? extends T>` và `G<? super T>` luôn có thể được dùng qua `G<?>` cho cùng một kiểu generic `G`, còn phép gán ngược từ `G<?>` đòi hỏi thông tin giới hạn mà biến thường không giữ.

Trên Java hiện đại, lambda, Stream, diamond operator và các phương thức mới có thể làm code sử dụng collection gọn hơn, nhưng **không thay đổi những quy tắc tương thích generic này**. Khi cần API linh hoạt mà an toàn, hãy dùng PECS, cân nhắc `<T>` để liên kết kiểu giữa nhiều tham số, và tránh ép kiểu để né lỗi biên dịch.

## Tài liệu tham khảo

1. [Oracle Java Tutorials — Wildcards and Subtyping](https://docs.oracle.com/javase/tutorial/java/generics/subtyping.html): các quan hệ kiểu giữa `List<Integer>`, `List<? extends Number>` và `List<?>`.
2. [Oracle Java Tutorials — Upper Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/upperBounded.html): quy tắc đọc từ `? extends T`.
3. [Oracle Java Tutorials — Lower Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/lowerBounded.html): quy tắc ghi vào `? super T`.
4. [Oracle Java Tutorials — Guidelines for Wildcard Use](https://docs.oracle.com/javase/tutorial/java/generics/wildcardGuidelines.html): nguyên tắc PECS và lựa chọn wildcard theo vai trò.
5. [Oracle Java Tutorials — Wildcard Capture and Helper Methods](https://docs.oracle.com/javase/tutorial/java/generics/capture.html): sử dụng phương thức generic để capture kiểu ẩn.
6. [Java Language Specification, mục 4.5.1 — Type Arguments of Parameterized Types](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.5.1), [mục 4.10.2 — Subtyping among Class and Interface Types](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.10.2) và [mục 5.1.10 — Capture Conversion](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.1.10): quy tắc chuẩn về type containment, subtyping và wildcard capture.
