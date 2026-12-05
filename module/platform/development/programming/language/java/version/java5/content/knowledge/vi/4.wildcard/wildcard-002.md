# Wildcard giới hạn trên với `? extends T`

## 1. Mục tiêu và bối cảnh

Trong Java, **upper-bounded wildcard** (`? extends T`) biểu diễn một kiểu chưa biết nhưng được bảo đảm là **`T` hoặc một kiểu con của `T`**. Đây là thành phần của **generics từ Java 5**, tiếp tục được dùng rộng rãi trong API Collections, thư viện chuẩn và mã Java hiện đại.

Ví dụ, `List<? extends Number>` có thể tham chiếu đến `List<Integer>`, `List<Double>` hoặc `List<Number>`. Nhờ vậy, một phương thức chỉ cần đọc các số có thể xử lý nhiều loại danh sách mà vẫn giữ kiểm tra kiểu tại thời điểm biên dịch.

Kết thúc bài học, bạn có thể:

1. Đọc và khai báo đúng cú pháp `? extends T`.
2. Giải thích **vì sao đọc được dưới kiểu `T` nhưng không tùy ý thêm đối tượng `T`**.
3. Phân biệt `List<T>`, `List<? extends T>`, `List<?>` và `<T extends Number>`.
4. Chọn upper-bounded wildcard khi thiết kế API đọc dữ liệu và kết hợp với `? super T` khi sao chép phần tử.
5. Tránh nhầm wildcard với tính bất biến (immutability), kế thừa của chính `List` hoặc kiểu của đối tượng lúc chạy.

## 2. Cú pháp và ý nghĩa của giới hạn trên

Mẫu chung:

```java
GenericType<? extends UpperBound>
```

Trong đó:

| Thành phần | Ý nghĩa |
| --- | --- |
| `?` | Đại diện cho **một kiểu cụ thể nhưng chưa biết**, được trình biên dịch quản lý. |
| `extends` | Giới hạn kiểu chưa biết là `UpperBound` hoặc kiểu con/kiểu triển khai phù hợp của `UpperBound`. |
| `UpperBound` | Có thể là **lớp**, **interface** hoặc **tham số kiểu đã được khai báo**. |
| `GenericType<...>` | Một kiểu generic, chẳng hạn `List`, `Collection`, `Iterable` hoặc `Class`. |

Ví dụ khai báo:

```java
List<? extends Number> numbers;
Collection<? extends CharSequence> texts;
Iterable<? extends Runnable> tasks;
Class<? extends Number> numericClass;
```

Với `List<? extends Number>`, trình biên dịch hiểu rằng phần tử có kiểu **CAP#1**, tức là một kiểu chưa biết thỏa `CAP#1 extends Number`. Không được tự chọn `CAP#1 = Number`, vì danh sách thực tế có thể là `List<Integer>`.

**`extends` ở vị trí wildcard áp dụng được cho cả interface**. Ví dụ `List<? extends CharSequence>` nhận `List<String>`, dù `String` **implements** `CharSequence`. Java không cho viết `? implements CharSequence`.

Nếu giới hạn là tham số kiểu, hãy khai báo nó trong lớp hoặc phương thức trước:

```java
public static <T> void inspect(List<? extends T> source) {
    // T do phương thức khai báo; ? extends T là wildcard trong List.
}
```

`? extends T` không phải một kiểu có thể đứng một mình thay cho tên kiểu trong khai báo biến thông thường. Nó là **đối số kiểu wildcard** nằm bên trong một kiểu được tham số hóa như `List<? extends T>`.

## 3. Vì sao cần `? extends T`? Tính bất biến của generic

Giả sử có `Integer extends Number`. Nhiều người nghĩ `List<Integer>` cũng phải là `List<Number>`. Nhưng Java generics **invariant** (bất biến theo tham số kiểu):

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> integers = new ArrayList<Integer>();
integers.add(10);

// Không biên dịch:
// List<Number> numbers = integers;

// Hợp lệ:
List<? extends Number> readableNumbers = integers;
```

Nếu `List<Integer>` được xem như `List<Number>`, code khác có thể thêm một `Double` vào danh sách vốn chỉ được phép chứa `Integer`:

```java
// Mã GIẢ ĐỊNH để thấy nguy cơ nếu Java cho phép gán sai:
// List<Number> invalidView = integers;
// invalidView.add(Double.valueOf(2.5)); // Phá cam kết List<Integer>.
```

Java ngăn kiểu gán đó; thay vào đó, `List<? extends Number>` cung cấp **một góc nhìn giới hạn**: cho phép đọc như `Number` nhưng không cho thêm một `Number` bất kỳ. Điều này đôi khi được gọi là **covariance ở vị trí sử dụng** (*use-site variance*) của kiểu generic.

Hình dung quan hệ được phép:

```text
                    List<? extends Number>
                       /      |       \
                      /       |        \
         List<Integer>  List<Double>  List<Number>

      List<Integer>  -X->  List<Number>    (không hợp lệ)
```

Mũi tên ở trên diễn tả **tương thích phép gán với kiểu wildcard**, không có nghĩa bản thân interface `List` trở thành kiểu covariant.

## 4. Đọc được gì, ghi được gì?

Khi có biến `List<? extends Number> values`, mọi phần tử đọc ra đều có thể được xử lý **dưới kiểu `Number`**, vì kiểu phần tử thực tế là `Number` hoặc một kiểu con của nó.

```java
import java.util.Arrays;
import java.util.List;

List<Integer> integers = Arrays.asList(1, 2, 3);
List<? extends Number> values = integers;

Number first = values.get(0);   // Hợp lệ.
double amount = first.doubleValue();

for (Number value : values) {  // Hợp lệ.
    System.out.println(value.doubleValue());
}
```

Ngược lại, các phép thêm thông thường không hợp lệ:

```java
// Các dòng sau không biên dịch:
// values.add(Integer.valueOf(4));
// values.add(Double.valueOf(2.5));
// values.add((Number) Integer.valueOf(4));
// values.set(0, Integer.valueOf(4));
```

**Lý do:** Giả sử `values` thực chất tham chiếu đến `List<Double>`, thì thêm `Integer` sẽ sai. Nếu `values` thực chất tham chiếu đến `List<Integer>`, thì thêm `Double` cũng sai. Khi biết chắc mỗi phần tử *là một `Number` để đọc*, ta vẫn **không biết kiểu con chính xác để ghi**.

| Thao tác với `List<? extends Number> values` | Được phép? | Giải thích |
| --- | --- | --- |
| `Number n = values.get(0);` | Có | Kết quả chắc chắn có thể gán cho `Number`, dù có thể là `null`. |
| `Object o = values.get(0);` | Có | Mọi `Number` là một `Object`. |
| `Integer n = values.get(0);` | Không trực tiếp | Phần tử có thể là `Double`; cần bảo đảm runtime và ép kiểu nếu thực sự có lý do. |
| `values.add(Integer.valueOf(1));` | Không | Không biết kiểu phần tử cụ thể được wildcard đại diện. |
| `values.add((Number) 1);` | Không | Giới hạn trên không có nghĩa loại phần tử thực tế là `Number`. |
| `values.add(null);` | **Có về mặt kiểm tra kiểu** | `null` phù hợp với mọi kiểu tham chiếu; chính đối tượng list vẫn có thể cấm `null`. |
| `values.clear();` hoặc `values.remove(0);` | Có về mặt kiểm tra kiểu | Xóa không yêu cầu cung cấp phần tử kiểu `CAP#1`; list thực tế có thể không cho phép sửa đổi. |

### `? extends T` có nghĩa danh sách chỉ đọc hay không?

**Không hoàn toàn.** Upper-bounded wildcard hạn chế các thao tác **đưa phần tử mới vào danh sách** do thiếu thông tin về kiểu phần tử, nhưng **không tạo danh sách bất biến**:

- `clear()`, `remove(int)` và những thao tác không cần cung cấp phần tử thuộc kiểu ẩn vẫn có thể hợp lệ về mặt kiểu.
- `add(null)` cũng có thể qua kiểm tra kiểu, nhưng thường không có ích và có thể bị từ chối lúc chạy.
- `List<? extends T>` có thể trỏ đến `ArrayList` sửa đổi được hoặc một danh sách không cho sửa đổi.

Vì thế, lời khuyên “`extends` thì đọc” là quy tắc **về an toàn kiểu và thiết kế API**, không phải lời bảo đảm rằng đối tượng là immutable. Muốn hợp đồng không cho sửa đổi, cần chọn API thích hợp (ví dụ danh sách không cho sửa đổi) và mô tả rõ điều đó.

## 5. Ví dụ thực tế: tính tổng trên nhiều kiểu số

Một phương thức nhận `List<Number>` sẽ **không** nhận trực tiếp `List<Integer>` hay `List<Double>`. Nếu phương thức chỉ cần đọc mỗi số, dùng `List<? extends Number>`:

```java
import java.util.Arrays;
import java.util.List;

public final class UpperBoundedDemo {
    private UpperBoundedDemo() {
    }

    // Chỉ đọc: có thể nhận List<Integer>, List<Double>, List<Number>...
    public static double sum(List<? extends Number> values) {
        double total = 0.0;
        for (Number value : values) {
            if (value == null) {
                throw new IllegalArgumentException("Không chấp nhận null");
            }
            total += value.doubleValue();
        }
        return total;
    }

    public static void main(String[] args) {
        List<Integer> ints = Arrays.asList(1, 2, 3);
        List<Double> doubles = Arrays.asList(1.5, 2.5);
        List<Number> mixed = Arrays.<Number>asList(
                Integer.valueOf(10), Double.valueOf(0.5));

        System.out.println(sum(ints));    // 6.0
        System.out.println(sum(doubles)); // 4.0
        System.out.println(sum(mixed));   // 10.5
    }
}
```

Ví dụ dùng cú pháp và API có từ **Java 5**: generics, wildcard, enhanced for, autoboxing, `Arrays.asList`. `Number.doubleValue()` là một phương thức của `Number` được dùng để đọc giá trị; đối với bài toán yêu cầu độ chính xác thập phân như tiền tệ, hãy lựa chọn mô hình số thích hợp (chẳng hạn `BigDecimal`) và không dựa vào việc cộng bằng `double`.

**Chọn kiểu tham số vừa đủ:** Nếu chỉ muốn duyệt tuần tự, có thể dùng `Iterable<? extends Number>`; nếu cần số phần tử, thao tác tập hợp, hãy dùng `Collection<? extends Number>`; chỉ yêu cầu `List<? extends Number>` khi bài toán cần thao tác đặc thù của `List` như `get(index)`.

## 6. Từ nguyên tắc PECS đến chữ ký API thực tế

Quy tắc phổ biến trong thiết kế generic API là **PECS — Producer Extends, Consumer Super**.

- **Producer (nguồn sinh/đọc `T`):** sử dụng `? extends T`.
- **Consumer (đích nhận/ghi `T`):** sử dụng `? super T`.

Ví dụ sao chép phần tử từ một list nguồn sang một list đích:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class CopyExample {
    private CopyExample() {
    }

    public static <T> void appendAll(
            List<? super T> destination,
            List<? extends T> source) {
        for (T element : source) {
            destination.add(element);
        }
    }

    public static void main(String[] args) {
        List<Integer> source = Arrays.asList(3, 5, 8);
        List<Number> destination = new ArrayList<Number>();

        appendAll(destination, source);
        System.out.println(destination); // [3, 5, 8]
    }
}
```

Trong `appendAll`:

1. `<T>` là **tham số kiểu của phương thức**, gắn quan hệ kiểu giữa nguồn và đích.
2. `List<? extends T> source` là nguồn có thể cung cấp các phần tử **gán được cho `T`**.
3. `List<? super T> destination` là đích nhận được các phần tử kiểu `T`.
4. Trình biên dịch có thể suy luận một `T` phù hợp để gọi `appendAll(List<Number>, List<Integer>)`; thân phương thức giữ được an toàn kiểu.

Trong thư viện chuẩn, `Collections.copy` thể hiện đúng nguyên tắc:

```java
public static <T> void copy(
        List<? super T> dest,
        List<? extends T> src)
```

Phương thức chuẩn này **thay thế phần tử sẵn có ở vị trí tương ứng** trong `dest` và yêu cầu `dest` có ít nhất số phần tử bằng `src`. Nó khác với phương thức `appendAll` vừa tự viết, vốn **thêm phần tử vào cuối danh sách**. Nếu dùng `Collections.copy` với list đích rỗng và nguồn không rỗng, lời gọi sẽ thất bại lúc chạy do đích không đủ chỗ.

Ví dụ dùng đúng `Collections.copy`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Integer> source = Arrays.asList(1, 2, 3);
List<Number> destination = new ArrayList<Number>();
destination.add(0);
destination.add(0);
destination.add(0);

Collections.copy(destination, source);
System.out.println(destination); // [1, 2, 3]
```

Với một tham số phương thức **vừa đọc vừa ghi phần tử**, không áp dụng máy móc PECS để thay bằng `? extends T`. Nếu một phương thức cần đặt lại giá trị bằng phần tử mới thuộc `T`, hãy thiết kế ràng buộc cho phép thao tác ghi an toàn, ví dụ dùng `List<T>` khi phù hợp.

## 7. Phân biệt wildcard giới hạn trên với các khai báo gần giống

| Cú pháp | Diễn giải | Khi nào dùng? |
| --- | --- | --- |
| `List<Number>` | Danh sách **có tham số kiểu chính xác là `Number`**. | Cần thêm `Integer`, `Double`... dưới kiểu `Number`; không nhận trực tiếp `List<Integer>`. |
| `List<? extends Number>` | Danh sách có một kiểu phần tử chưa biết, là `Number` hoặc subtype. | Đọc số từ nhiều loại danh sách mà không cần biết subtype cụ thể. |
| `List<? super Integer>` | Danh sách có kiểu phần tử chưa biết nhưng là `Integer` hoặc supertype. | Thêm `Integer` vào đích phù hợp, đọc ra an toàn tối thiểu dưới kiểu `Object`. |
| `List<?>` | Danh sách có kiểu phần tử chưa biết, không yêu cầu giới hạn cụ thể. | Chỉ cần thao tác không phụ thuộc kiểu phần tử hoặc đọc dưới kiểu `Object`. |
| `<T extends Number>` | **Khai báo biến kiểu tên `T` có giới hạn trên** ở cấp lớp/phương thức. | Cần sử dụng hoặc liên kết tên `T` ở nhiều vị trí, ví dụ kiểu trả về cùng kiểu đầu vào. |

So sánh hai phương thức đều hợp lệ:

```java
// Không cần đặt tên kiểu ẩn: nhận nhiều kiểu list và chỉ đọc số.
public static double sum(List<? extends Number> values) {
    double result = 0;
    for (Number value : values) {
        result += value.doubleValue();
    }
    return result;
}

// Cần giữ nguyên kiểu phần tử khi trả về:
public static <T extends Number> T first(List<T> values) {
    return values.get(0);
}
```

Khi gọi `Integer n = first(List<Integer>)`, `T` được suy luận là `Integer` nên giá trị trả về giữ nguyên kiểu đó. Nếu chỉ dùng `Number first(List<? extends Number>)` thì thông tin subtype sẽ không còn trong kiểu trả về. Với list rỗng, cả hai cách truy cập phần tử đầu tiên đều cần kiểm tra trước (nếu không sẽ ném `IndexOutOfBoundsException`).

**Chú ý ranh giới cú pháp:**

```java
public static <T extends Number> T first(List<T> xs) { ... }
//             ^^^^^^^^^^^^^^^
//             Khai báo biến kiểu T ở mức phương thức.

public static void printAll(List<? extends Number> xs) { ... }
//                                 ^^^^^^^^^^^^^^^^
//                                 Đối số kiểu wildcard của List.
```

Hai dòng trên có dấu `extends` nhưng đóng vai trò khác nhau. Trong khai báo type parameter, có thể liệt kê nhiều giới hạn bằng `<T extends Number & Comparable<T>>`. Wildcard giới hạn trên chỉ có cú pháp `? extends Bound` với **một giới hạn**; không dùng `? extends Number & Comparable<?>`.

## 8. Wildcard capture: khi cần thao tác với đúng kiểu ẩn

Wildcard thường được **capture** thành một biến kiểu nội bộ do trình biên dịch đặt ra. Điều này giải thích vì sao `List<? extends Number>` có thể đọc ra `Number` nhưng không chấp nhận thêm `Integer` chỉ vì `Integer extends Number`.

Đôi khi cần thao tác kiểu như “đặt lại chính phần tử vừa đọc” mà vẫn giữ **kiểu thực sự được capture**. Một helper generic có thể biểu diễn mối liên hệ đó:

```java
import java.util.List;

public final class CaptureExample {
    private CaptureExample() {
    }

    public static void replaceFirstWithItself(
            List<? extends Number> values) {
        if (!values.isEmpty()) {
            replaceCaptured(values);
        }
    }

    private static <N extends Number> void replaceCaptured(List<N> values) {
        N first = values.get(0);
        values.set(0, first); // Ghi lại đúng kiểu N vừa đọc.
    }
}
```

Đây là trường hợp **hợp lệ về an toàn kiểu**, nhưng đối tượng danh sách vẫn có thể không cho thao tác `set` (ví dụ list không cho sửa đổi), dẫn đến `UnsupportedOperationException` khi chạy. Ví dụ minh họa **capture conversion**, không phải khuyến nghị thay phần tử bằng chính nó trong ứng dụng.

Khi code báo lỗi có dạng `capture of ? extends Number`, hãy tự hỏi: thao tác có đòi đưa một giá trị **cụ thể** vào vị trí cần kiểu ẩn hay không? Nếu cần giữ quan hệ giữa các giá trị thuộc cùng kiểu ẩn, một helper với `<N>` có thể là giải pháp. Không sửa lỗi bằng cách ép sang raw `List` hoặc tắt cảnh báo vì các cách đó đánh mất kiểm tra kiểu.

## 9. Các lỗi thường gặp

### Lỗi 1 — Thêm phần tử vào producer

```java
List<? extends Number> values = new ArrayList<Integer>();
// values.add(Integer.valueOf(7)); // compile-time error
```

**Cách xử lý:** Nếu cần đọc danh sách các subtype, giữ `? extends Number`. Nếu nghiệp vụ thực sự cần thêm `Number` bất kỳ, dùng danh sách được khai báo `List<Number>` và kiểm soát cách tạo/nhận tham số đó.

### Lỗi 2 — Nhận sai kiểu từ wildcard

```java
Number number = values.get(0); // Đúng về kiểu, nếu danh sách có phần tử.
// Integer integer = values.get(0); // Không được suy ra Integer.
```

`? extends Number` bao gồm `List<Double>`, nên không thể mặc nhiên coi phần tử đọc ra là `Integer`. Chỉ ép kiểu khi có hợp đồng hoặc kiểm tra runtime rõ ràng; trong đa số trường hợp chỉ cần thao tác qua API của `Number`.

### Lỗi 3 — Tưởng rằng `List<Integer>` gán được cho `List<Number>`

```java
List<Integer> ints = new ArrayList<Integer>();
// List<Number> nums = ints;  // Sai: invariance.
List<? extends Number> nums = ints; // Hợp lệ cho chiều đọc.
```

**Cách xử lý:** Dùng `? extends Number` ở tham số nhận nguồn chỉ đọc, hoặc dùng `? super Integer` ở đích cần nhận giá trị `Integer`. Không ép kiểu để bỏ qua kiểm tra.

### Lỗi 4 — Đồng nhất wildcard với immutable list

```java
List<Integer> original = new ArrayList<Integer>();
original.add(1);
List<? extends Number> view = original;
view.clear();                     // Biên dịch được, danh sách mutable sẽ bị xóa.
System.out.println(original.size()); // 0
```

**Cách xử lý:** Nếu API không được phép sửa đổi dữ liệu đầu vào, xác định rõ hợp đồng và chỉ sử dụng các thao tác đọc; cân nhắc dạng danh sách không cho sửa đổi hoặc sao chép phòng vệ khi cần.

### Lỗi 5 — Dùng `? extends T` cho mục tiêu chính là thêm dữ liệu

```java
// Không thể thêm Integer bất kỳ vào đích sau:
// static void addValue(List<? extends Integer> target, Integer value) {
//     target.add(value);
// }

// Nếu chỉ cần đích nhận Integer:
static void addValue(List<? super Integer> target, Integer value) {
    target.add(value);
}
```

`? super Integer` nhận được `List<Integer>`, `List<Number>` và `List<Object>`. Đọc lại từ một biến `List<? super Integer>` chỉ bảo đảm kiểu `Object`, vì kiểu phần tử thực tế của danh sách có thể là `Object`.

## 10. Thực hành và tự kiểm tra

### Bài tập 1 — Sửa chữ ký cho phương thức thống kê

Đoạn code sau chỉ đọc số nhưng không nhận `List<Integer>`:

```java
static double average(List<Number> values) {
    double total = 0;
    for (Number value : values) {
        total += value.doubleValue();
    }
    return total / values.size();
}
```

**Yêu cầu:** Sửa chữ ký để chấp nhận `List<Integer>`, `List<Double>`, `List<Number>`. Đồng thời quyết định cách xử lý danh sách rỗng.

**Đáp án gợi ý:**

```java
static double average(List<? extends Number> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    double total = 0;
    for (Number value : values) {
        if (value == null) {
            throw new IllegalArgumentException("Không chấp nhận null");
        }
        total += value.doubleValue();
    }
    return total / values.size();
}
```

### Bài tập 2 — Dự đoán kết quả biên dịch

Cho các khai báo:

```java
List<Integer> ints = new ArrayList<Integer>();
ints.add(10);
List<? extends Number> nums = ints;
```

Hãy đánh giá từng câu:

| Câu lệnh | Kết quả |
| --- | --- |
| `Number n = nums.get(0);` | Biên dịch được. |
| `Object o = nums.get(0);` | Biên dịch được. |
| `Integer n = nums.get(0);` | Không biên dịch: subtype chưa biết. |
| `nums.add(20);` | Không biên dịch: không thể thêm `Integer` tùy ý. |
| `nums.add(null);` | Biên dịch được về mặt kiểu; việc có chấp nhận `null` lúc chạy phụ thuộc list. |
| `nums.clear();` | Biên dịch được; `ArrayList` thực tế sẽ bị xóa hết phần tử. |

### Bài tập 3 — Thiết kế API sao chép phần tử

**Yêu cầu:** Một phương thức đọc các phần tử từ `List<Integer>` và thêm chúng vào `List<Number>`. Nên dùng cặp khai báo nào?

```java
public static <T> void append(
        List<? super T> destination,
        List<? extends T> source) {
    for (T item : source) {
        destination.add(item);
    }
}
```

Nguồn dùng `extends` vì **sản xuất dữ liệu kiểu `T`**; đích dùng `super` vì **tiêu thụ dữ liệu kiểu `T`**. Đây là cách viết linh hoạt, an toàn kiểu và không đòi ép kiểu.

### Câu hỏi củng cố

1. **`? extends Number` có bao gồm chính `Number` không?** Có: giới hạn trên cho phép `Number` hoặc subtype.
2. **Vì sao không gọi được `add(Integer)` trên `List<? extends Number>`?** Vì kiểu phần tử thực tế có thể là `Double` hoặc một subtype khác.
3. **Có thể viết `? extends Runnable` dù `Runnable` là interface không?** Có. `extends` áp dụng cho cả giới hạn kiểu interface trong generics.
4. **`List<? extends Number>` có tự động trở thành danh sách immutable không?** Không. Đây là ràng buộc kiểu, không phải cơ chế khóa sửa đổi.
5. **Khi cần giữ kiểu chính xác của phần tử đầu vào ở giá trị trả về, ưu tiên gì?** Khai báo phương thức `<T extends Number> T first(List<T> values)` để liên kết kiểu.
6. **Khi nguồn được đọc, đích được ghi, nguyên tắc nào hữu ích?** PECS: producer dùng `extends`, consumer dùng `super`.

## 11. Áp dụng trong Java hiện đại

**`? extends T` không phải kỹ thuật cũ đã bị thay thế.** Dù dự án dùng Java 8, 17, 21 hay các JDK mới, upper-bounded wildcard vẫn cần thiết để diễn đạt quan hệ an toàn kiểu giữa các collection. Stream, lambda, diamond operator và các factory như `List.of` ra đời ở các phiên bản sau, nhưng không thay đổi nguyên tắc **invariance của generic** và **PECS**.

Khi review chữ ký API, hãy đặt ba câu hỏi:

1. Tham số collection này có chủ yếu **cung cấp** phần tử kiểu `T` không? Nếu có, cân nhắc `? extends T`.
2. Tham số này có cần **nhận** phần tử kiểu `T` không? Nếu có, cân nhắc `? super T` hoặc `T` tùy hợp đồng.
3. Có cần giữ **liên hệ chính xác** giữa kiểu của đầu vào và đầu ra không? Nếu có, cân nhắc khai báo phương thức `<T>` thay vì chỉ dùng wildcard.

Để hiểu đúng kiểu của một phương thức, đọc cả **type parameter** khai báo ở đầu phương thức (`<T>`) và **wildcard** bên trong tham số (`? extends T`). Hai thành phần bổ sung cho nhau, giúp viết API linh hoạt mà vẫn được trình biên dịch kiểm tra.

## Tài liệu tham khảo

1. [Oracle Java Tutorials — Upper Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/upperBounded.html): cú pháp và ví dụ `List<? extends Number>`.
2. [Oracle Java Tutorials — Wildcards and Subtyping](https://docs.oracle.com/javase/tutorial/java/generics/subtyping.html): minh họa invariance và quan hệ giữa kiểu generic có wildcard.
3. [Oracle Java Tutorials — Guidelines for Wildcard Use](https://docs.oracle.com/javase/tutorial/java/generics/wildcardGuidelines.html): lựa chọn `extends`, `super` theo vai trò nguồn/đích.
4. [Oracle Java Tutorials — Wildcard Capture and Helper Methods](https://docs.oracle.com/javase/tutorial/java/generics/capture.html): cách helper generic xử lý kiểu ẩn do wildcard capture.
5. [Java Language Specification, mục 4.5.1 — Type Arguments of Parameterized Types](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.5.1) và [mục 5.1.10 — Capture Conversion](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.1.10): quy tắc chính thức của wildcard.
6. [Javadoc — Collections.copy](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html#copy(java.util.List,java.util.List)): chữ ký `<T> copy(List<? super T>, List<? extends T>)` và điều kiện kích thước đích.
