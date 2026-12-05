# Phối hợp generics, boxing và for-each với collection

Các collection trong Java hiện đại thường làm việc cùng ba tính năng được giới thiệu từ Java 5: **generics** để kiểm tra kiểu phần tử, **autoboxing/unboxing** để chuyển đổi giữa kiểu nguyên thủy và wrapper, và **for-each** để duyệt dữ liệu gọn, rõ ràng. Khi phối hợp đúng, mã xử lý danh sách và tập hợp giảm ép kiểu, dễ đọc và ít lỗi kiểu dữ liệu. Khi phối hợp thiếu chú ý, mã có thể phát sinh cấp phát wrapper, `NullPointerException`, nhầm overload hoặc lỗi sửa collection trong lúc duyệt.

Ví dụ phổ biến là `List<Integer>`: collection không lưu trực tiếp `int`, vì generic type arguments phải là kiểu tham chiếu. Java tự boxing `int` thành `Integer` khi thêm phần tử và unboxing khi lấy giá trị vào biến `int`. For-each giúp duyệt danh sách, nhưng phần tử thực sự vẫn là wrapper và có thể là `null`.

**Mục tiêu bài học:** sử dụng generic collection có kiểu rõ ràng; hiểu boxing/unboxing ở ranh giới collection; dùng for-each để duyệt `List`, `Set` và `Map`; xử lý null, overload và thao tác xóa; chọn primitive array hoặc primitive stream phù hợp khi cần giảm boxing.

> Phạm vi tập trung vào API collection còn được sử dụng trong Java hiện đại. Generics, boxing/unboxing và for-each có từ Java 5; một số cú pháp/API bổ trợ được ghi chú theo phiên bản: diamond operator (Java 7), lambda, `removeIf` và primitive streams (Java 8), `List.of` (Java 9). Không dựa vào các collection legacy như `Vector` hoặc `Hashtable` cho thiết kế mới.

## 1. Generics giúp collection giữ đúng kiểu

Trước generics, một collection có thể chứa nhiều loại đối tượng và người dùng phải ép kiểu khi đọc. Với generic, kiểu phần tử được khai báo tại compile time:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
names.add("An");
names.add("Binh");

String first = names.get(0); // Không cần cast.

// names.add(Integer.valueOf(10)); // Lỗi biên dịch.
```

`List<String>` chỉ nhận giá trị tương thích với `String`. Trình biên dịch phát hiện việc thêm `Integer` trước khi chương trình chạy, đồng thời cho phép `get` trả về `String` mà không cần ép kiểu thủ công.

Nếu không chỉ định type argument, mã có thể dùng **raw type**:

```java
List values = new ArrayList();
values.add("hello");
values.add(Integer.valueOf(42));

String text = (String) values.get(0);
// String number = (String) values.get(1); // ClassCastException lúc chạy.
```

Raw type làm mất phần lớn lợi ích kiểm tra kiểu của generics và có thể tạo cảnh báo unchecked. Trong mã mới, hãy khai báo type argument rõ ràng:

```java
List<String> values = new ArrayList<String>();
```

Từ Java 7, có thể dùng diamond operator để compiler suy luận type argument ở phía phải:

```java
List<String> values = new ArrayList<>();
```

Generic type argument không được là kiểu nguyên thủy:

```java
// Không hợp lệ:
// List<int> counts = new ArrayList<>();

// Hợp lệ:
List<Integer> counts = new ArrayList<>();
```

Lý do là generics của Java làm việc với kiểu tham chiếu. Khi cần biểu diễn số nguyên trong `List`, `Set` hoặc `Map`, dùng wrapper `Integer`; Java hỗ trợ chuyển đổi tự động ở các vị trí thích hợp.

## 2. Boxing và unboxing khi thêm, đọc collection

Autoboxing tự chuyển một giá trị primitive thành wrapper tương ứng; unboxing lấy primitive từ wrapper:

```java
List<Integer> scores = new ArrayList<>();

scores.add(10); // int -> Integer (boxing)
scores.add(20); // int -> Integer (boxing)

int first = scores.get(0); // Integer -> int (unboxing)
Integer second = scores.get(1); // Không cần unbox.

System.out.println(first + second); // 30
```

Về ngữ nghĩa, các dòng trên tương đương gần đúng với:

```java
scores.add(Integer.valueOf(10));
scores.add(Integer.valueOf(20));

int first = scores.get(0).intValue();
```

Trong thực tế, `Integer.valueOf` có cache cho ít nhất một khoảng giá trị và JVM có thể tối ưu một số thao tác. Không nên mặc định mỗi lần boxing luôn cấp phát một đối tượng mới. Dù vậy, `List<Integer>` vẫn lưu **tham chiếu tới wrapper**, không phải một mảng primitive `int[]`.

### 2.1. Duyệt collection bằng primitive sẽ unbox

```java
List<Integer> values = List.of(10, 20, 30); // List.of: Java 9

long total = 0L;
for (int value : values) {
    total += value; // Mỗi Integer được unbox sang int.
}
System.out.println(total); // 60
```

Biến `value` có kiểu `int`, nên mỗi phần tử `Integer` được unbox khi gán vào biến vòng lặp. Nếu muốn giữ wrapper, khai báo biến vòng lặp là `Integer`:

```java
for (Integer value : values) {
    if (value != null) {
        System.out.println(value);
    }
}
```

Việc dùng primitive giúp phần tính toán không cần giữ wrapper trong biến cục bộ, nhưng collection nguồn vẫn chứa `Integer`. Nếu dữ liệu rất lớn và phép tính thuần số là đường xử lý nóng, cân nhắc `int[]`, `long[]` hoặc primitive stream thay vì chuyển qua nhiều collection wrapper.

### 2.2. Unboxing null gây NullPointerException

Collection có thể chứa `null` nếu implementation và hợp đồng ứng dụng cho phép. Khi unbox phần tử null, Java ném `NullPointerException`:

```java
List<Integer> readings = new ArrayList<>();
readings.add(12);
readings.add(null);
readings.add(18);

int total = 0;
for (int reading : readings) {
    total += reading; // NullPointerException tại phần tử null.
}
```

Hãy xác định rõ ý nghĩa nghiệp vụ của `null`. Nếu `null` có nghĩa “không có số đo” và được phép bỏ qua:

```java
long total = 0L;
for (Integer reading : readings) {
    if (reading == null) {
        continue;
    }
    total += reading;
}
```

Nếu null là dữ liệu không hợp lệ, hãy từ chối đầu vào hoặc báo lỗi cụ thể thay vì âm thầm bỏ qua. Không tự động thay `null` bằng `0` nếu hai giá trị mang ý nghĩa khác nhau.

### 2.3. So sánh wrapper đúng cách

Không dùng `==` để so sánh giá trị số của hai wrapper:

```java
Integer a = 1000;
Integer b = 1000;

System.out.println(a == b);      // Không nên dựa vào kết quả identity.
System.out.println(a.equals(b)); // true: so sánh giá trị.
System.out.println(a.intValue() == b.intValue()); // true.
```

`==` so sánh hai tham chiếu có trỏ tới cùng đối tượng hay không. Cache wrapper có thể làm một số giá trị nhỏ có identity trùng nhau, nhưng đó không phải quy tắc so sánh giá trị số. Dùng `equals` sau khi kiểm tra null, hoặc unbox khi chắc chắn không null.

## 3. For-each giúp duyệt collection rõ ràng

Enhanced for (for-each) được bổ sung từ Java 5. Với một đối tượng triển khai `Iterable`, cú pháp:

```java
for (Element element : collection) {
    // Xử lý element.
}
```

cho phép duyệt từng phần tử mà không cần tự quản lý chỉ số hoặc gọi `Iterator` bằng tay.

### 3.1. Duyệt List

```java
List<String> tasks = new ArrayList<>();
tasks.add("validate");
tasks.add("persist");
tasks.add("notify");

for (String task : tasks) {
    System.out.println(task);
}
```

For-each phù hợp khi cần đọc hoặc xử lý từng phần tử theo thứ tự iterator của collection. Với `List`, thứ tự này thường là thứ tự phần tử trong danh sách.

### 3.2. Duyệt Set

```java
import java.util.HashSet;
import java.util.Set;

Set<String> roles = new HashSet<>();
roles.add("READER");
roles.add("EDITOR");
roles.add("ADMIN");

for (String role : roles) {
    System.out.println(role);
}
```

Không nên giả định `HashSet` duyệt theo thứ tự thêm hoặc thứ tự alphabet. Nếu thứ tự có ý nghĩa, chọn cấu trúc có thứ tự phù hợp như `LinkedHashSet` (giữ thứ tự chèn) hoặc `TreeSet` (theo natural ordering/comparator).

### 3.3. Duyệt Map bằng entrySet

`Map` không triển khai `Iterable`, nên không thể viết trực tiếp `for (entry : map)`. Cách phổ biến là duyệt `entrySet()`:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> stock = new HashMap<>();
stock.put("BOOK", 12);
stock.put("PEN", 50);

for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    String product = entry.getKey();
    Integer quantity = entry.getValue();
    System.out.println(product + ": " + quantity);
}
```

`entrySet()` cung cấp từng cặp key/value. Khi cần cả key lẫn value, cách này thường hiệu quả và rõ ràng hơn việc duyệt `keySet()` rồi gọi `map.get(key)` cho từng khóa.

Nếu chỉ cần value, có thể duyệt `values()`:

```java
for (Integer quantity : stock.values()) {
    System.out.println(quantity);
}
```

## 4. For-each hoạt động dựa trên Iterable và mảng

Với collection, compiler sử dụng cơ chế iterator tương ứng. Có thể hình dung:

```java
for (String name : names) {
    System.out.println(name);
}
```

tương đương về ý tưởng với:

```java
for (java.util.Iterator<String> iterator = names.iterator();
     iterator.hasNext();) {
    String name = iterator.next();
    System.out.println(name);
}
```

Đây là cách giải thích cơ chế, không phải khẳng định compiler luôn phát ra đúng văn bản bytecode như đoạn trên. Với mảng, for-each sử dụng chỉ số để đọc từng phần tử:

```java
int[] values = {3, 5, 8};
for (int value : values) {
    System.out.println(value);
}
```

For-each không yêu cầu collection phải là `List`; bất kỳ kiểu phù hợp với cơ chế enhanced for (mảng hoặc `Iterable`) đều có thể dùng.

## 5. Kết hợp generics, boxing và for-each trong một luồng xử lý

Giả sử hệ thống nhận danh sách số lượng đơn hàng, cần tính tổng và tìm các giá trị lớn hơn ngưỡng. Dùng generic collection cho dữ liệu, for-each cho duyệt và primitive cho phép tính:

```java
import java.util.ArrayList;
import java.util.List;

class OrderMetrics {
    public static void main(String[] args) {
        List<Integer> quantities = new ArrayList<>();
        quantities.add(2);
        quantities.add(5);
        quantities.add(8);

        long total = 0L;
        int aboveThreshold = 0;

        for (Integer quantity : quantities) {
            if (quantity == null) {
                throw new IllegalArgumentException("quantity must not be null");
            }

            int value = quantity; // Unboxing sau khi kiểm tra null.
            total += value;
            if (value > 4) {
                aboveThreshold++;
            }
        }

        System.out.println("total=" + total); // 15
        System.out.println("aboveThreshold=" + aboveThreshold); // 2
    }
}
```

Thiết kế này có các điểm rõ ràng:

- `List<Integer>` biểu diễn danh sách số lượng bằng kiểu wrapper vì collection generic không nhận primitive.
- Thao tác `add(2)` tự boxing giá trị `int`.
- For-each duyệt wrapper; biến `quantity` được kiểm tra null trước khi unbox.
- Biến tổng dùng `long` để giảm nguy cơ tràn `int` khi cộng nhiều giá trị lớn.
- Các biến tính toán là primitive, không cần boxing lại ở mỗi bước.

Nếu dữ liệu không được phép null, có thể kiểm tra và từ chối ngay ở ranh giới nhận dữ liệu để vòng lặp phía sau đơn giản hơn.

## 6. Generics với wildcard khi truyền collection cho phương thức

Generic type arguments thường **bất biến**. `List<Integer>` không phải subtype của `List<Number>`, dù `Integer` là subtype của `Number`:

```java
List<Integer> integers = new ArrayList<>();

// Không hợp lệ:
// List<Number> numbers = integers;
```

Nếu phương thức chỉ đọc các giá trị thuộc một hệ kiểu, dùng wildcard `? extends`:

```java
static double sumNumbers(List<? extends Number> values) {
    double total = 0.0;
    for (Number value : values) {
        if (value != null) {
            total += value.doubleValue();
        }
    }
    return total;
}

List<Integer> integers = List.of(1, 2, 3);
List<Double> decimals = List.of(1.5, 2.5);

System.out.println(sumNumbers(integers)); // 6.0
System.out.println(sumNumbers(decimals)); // 4.0
```

Phương thức có thể đọc từng phần tử như `Number`, nhưng không thể thêm một `Number` tùy ý vào `values`, vì danh sách thực tế có thể là `List<Integer>`.

Nếu phương thức cần **ghi** các phần tử kiểu `Integer` vào một collection có khả năng nhận `Integer`, dùng `? super Integer`:

```java
static void addDefaults(List<? super Integer> destination) {
    destination.add(10);
    destination.add(20);
}

List<Integer> integers = new ArrayList<>();
List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

addDefaults(integers);
addDefaults(numbers);
addDefaults(objects);
```

Quy tắc ghi nhớ thường gọi là **PECS**:

- **Producer Extends:** nguồn cung cấp dữ liệu để đọc thường dùng `? extends T`.
- **Consumer Super:** đích nhận dữ liệu để ghi thường dùng `? super T`.

Nếu một tham số vừa đọc vừa ghi cùng một kiểu cụ thể, dùng `List<T>` thường rõ hơn wildcard. Không thêm wildcard chỉ để làm chữ ký trông tổng quát; hãy căn cứ vào cách phương thức sử dụng collection.

## 7. Bẫy overload khi xóa phần tử khỏi List<Integer>

`List` có hai overload:

```java
boolean remove(Object value);
E remove(int index);
```

Vì vậy, với `List<Integer>`, biểu thức `remove(1)` chọn overload nhận **index `int`**, không phải overload xóa giá trị `Integer(1)`:

```java
List<Integer> values = new ArrayList<>(List.of(10, 20, 30));

values.remove(1); // Xóa phần tử ở index 1: giá trị 20.
System.out.println(values); // [10, 30]

values.remove(Integer.valueOf(10)); // Xóa phần tử có giá trị 10.
System.out.println(values); // [30]
```

Đây là tương tác giữa overload và boxing: đối số literal `1` có kiểu `int`, nên `remove(int)` khớp trực tiếp. Muốn xóa theo giá trị, truyền rõ wrapper hoặc một biến có kiểu `Integer`.

```java
Integer target = 30;
values.remove(target); // remove(Object), xóa giá trị tương ứng.
```

Tương tự, các API có overload primitive/wrapper cần được đọc theo **kiểu tĩnh của đối số**; không giả định compiler sẽ tự hiểu ý định nghiệp vụ.

## 8. Không sửa cấu trúc collection trực tiếp trong for-each

For-each trên collection thường sử dụng iterator. Nếu thay đổi cấu trúc collection trực tiếp trong vòng lặp, một số implementation có thể phát hiện thay đổi và ném `ConcurrentModificationException`:

```java
List<String> names = new ArrayList<>(
        List.of("An", "Binh", "Chi")
);

for (String name : names) {
    if (name.startsWith("A")) {
        names.remove(name); // Không an toàn; có thể ném ConcurrentModificationException.
    }
}
```

Nếu cần xóa phần tử trong lúc duyệt, có thể dùng `Iterator.remove()`:

```java
import java.util.Iterator;

List<String> namesForIterator = new ArrayList<>(
        List.of("An", "Binh", "Chi")
);
Iterator<String> iterator = namesForIterator.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("B")) {
        iterator.remove();
    }
}
```

`Iterator.remove()` chỉ hỗ trợ nếu iterator và collection cho phép xóa; một số collection bất biến hoặc không hỗ trợ remove sẽ ném `UnsupportedOperationException`.

Với Java 8 trở lên, có thể dùng `removeIf`:

```java
List<String> namesForFilter = new ArrayList<>(
        List.of("An", "Binh", "Chi")
);
namesForFilter.removeIf(name -> name.startsWith("B"));
```

Không được xem `ConcurrentModificationException` là cơ chế đồng bộ đa luồng. Đây là hành vi **fail-fast best-effort** của nhiều iterator; nó giúp phát hiện một số thay đổi cấu trúc không đúng cách, nhưng không bảo đảm phát hiện mọi race condition và không thay thế collection thread-safe.

Nếu nhiều thread cùng cập nhật dữ liệu, hãy dùng cơ chế đồng bộ hoặc collection đồng thời phù hợp với yêu cầu. Iterator của một số concurrent collection có thể là weakly consistent và không ném `ConcurrentModificationException` trong cùng cách như collection thông thường.

## 9. Khi nào nên tránh boxing?

`List<Integer>` tiện cho API collection tổng quát, nhưng với xử lý số lượng lớn, boxing/unboxing có thể tạo thêm chi phí bộ nhớ và truy cập gián tiếp. Chọn cấu trúc theo cách dữ liệu được dùng:

| Nhu cầu | Lựa chọn | Lưu ý |
| --- | --- | --- |
| Danh sách số cần thêm/xóa, kết hợp API `List` | `List<Integer>` | Boxing khi thêm primitive; unboxing khi tính toán |
| Mảng số có kích thước và vị trí truy cập rõ | `int[]` hoặc `long[]` | Lưu primitive trực tiếp, tránh wrapper từng phần tử |
| Tính toán tuần tự trên dãy `int` | `IntStream` (Java 8+) | Primitive stream có `map`, `filter`, `sum` |
| Tính toán tuần tự trên dãy `long` | `LongStream` (Java 8+) | Tránh boxing trong pipeline primitive |
| Làm việc với collection generic hoặc API nhận `Number` | Wrapper phù hợp | Không thể dùng `List<int>` |

Ví dụ primitive stream:

```java
import java.util.stream.IntStream;

int[] values = {10, 20, 30};
long total = IntStream.of(values)
        .asLongStream()
        .sum();
System.out.println(total); // 60
```

`IntStream` được giới thiệu từ Java 8, cho phép xử lý chuỗi số nguyên mà không chuyển mỗi giá trị thành `Integer` trong pipeline. Stream vẫn có chi phí điều phối; không kết luận rằng nó luôn nhanh hơn vòng `for`. Đo trên workload thực tế nếu hiệu năng là yêu cầu quan trọng.

## 10. Một số nguyên tắc thực hành

1. **Khai báo generic type rõ ràng.** Ưu tiên `List<Customer>` hơn raw `List`; không dựa vào cast để trì hoãn lỗi kiểu tới runtime.
2. **Biết vị trí boxing/unboxing.** `add(10)` vào `List<Integer>` boxing; đọc phần tử vào biến `int` unbox. Chú ý null trước khi unbox.
3. **Dùng for-each cho thao tác đọc.** Đây là lựa chọn rõ ràng khi không cần index và không thay đổi cấu trúc collection.
4. **Dùng iterator hoặc API xóa phù hợp.** Không gọi `list.remove(...)` trực tiếp trong for-each nếu đang duyệt chính list đó.
5. **Duyệt Map qua `entrySet()` khi cần key và value.** Dùng `values()` nếu chỉ cần value; dùng `keySet()` khi chỉ cần key.
6. **Dùng wildcard theo hướng dữ liệu.** `? extends T` để đọc nguồn; `? super T` để ghi vào đích.
7. **Chọn primitive khi dữ liệu thuần số và hiệu năng/bộ nhớ quan trọng.** Không ép mọi trường hợp dùng primitive nếu API cần collection generic.
8. **Không giả định thứ tự của collection.** Chọn `List`, `LinkedHashSet`, `TreeSet` hoặc implementation khác theo yêu cầu thứ tự.
9. **Tách rõ null và giá trị mặc định.** Null có thể biểu diễn thiếu dữ liệu; không thay bằng 0 nếu nghiệp vụ không cho phép.
10. **Không xem fail-fast là thread safety.** Chọn đồng bộ hoặc concurrent collection khi nhiều thread cùng truy cập.

## 11. Bài tập thực hành

### Bài 1 — Boxing và unboxing

```java
List<Integer> scores = new ArrayList<>();
scores.add(7);
scores.add(8);

int first = scores.get(0);
long total = 0;
for (int score : scores) {
    total += score;
}
```

Hãy chỉ ra những vị trí boxing và unboxing.

**Đáp án:** `scores.add(7)` và `scores.add(8)` boxing `int` thành `Integer`; `scores.get(0)` trả `Integer` rồi unbox vào `int first`; for-each với biến `int score` unbox từng phần tử.

### Bài 2 — Null trong for-each

```java
List<Integer> values = new ArrayList<>();
values.add(4);
values.add(null);
values.add(6);

for (int value : values) {
    System.out.println(value);
}
```

**Câu hỏi:** vì sao đoạn mã có thể ném `NullPointerException`? Hãy sửa theo chính sách bỏ qua null.

**Đáp án:**

```java
for (Integer value : values) {
    if (value != null) {
        System.out.println(value);
    }
}
```

### Bài 3 — Xóa theo index hay giá trị?

```java
List<Integer> values = new ArrayList<>(List.of(10, 20, 30));
values.remove(1);
```

**Câu hỏi:** phần tử nào bị xóa? Viết lệnh xóa giá trị `10`.

**Đáp án:** `remove(1)` xóa phần tử ở index 1, tức `20`. Dùng `values.remove(Integer.valueOf(10))` để xóa theo giá trị.

### Bài 4 — Wildcard

Một phương thức chỉ cần đọc danh sách các số bất kỳ mở rộng từ `Number`. Chọn `List<? extends Number>` hay `List<? super Number>`?

**Đáp án:** `List<? extends Number>` phù hợp vì phương thức đọc mỗi phần tử như `Number`. Nếu cần ghi các `Number` vào danh sách đích có thể nhận `Number`, cân nhắc `List<? super Number>`.

### Bài 5 — For-each và sửa collection

**Câu hỏi:** tại sao không nên gọi `list.remove(item)` trực tiếp khi đang for-each trên chính `list`? Hãy nêu hai cách phù hợp.

**Đáp án:** việc sửa cấu trúc ngoài iterator có thể khiến iterator fail-fast ném `ConcurrentModificationException`. Dùng `Iterator.remove()` trong vòng lặp iterator, hoặc `removeIf(...)` từ Java 8 khi điều kiện xóa biểu diễn được bằng predicate.

## Ghi nhớ

- Generics giúp collection kiểm tra kiểu phần tử tại compile time; generic type argument phải là kiểu tham chiếu, vì vậy dùng `Integer` thay cho `int`.
- Thêm primitive vào collection wrapper gây boxing; lấy phần tử vào biến primitive gây unboxing. Unboxing `null` ném `NullPointerException`.
- For-each duyệt mảng hoặc `Iterable`; dùng `entrySet()` khi cần cả key và value của `Map`.
- `List<Integer>.remove(1)` chọn xóa theo index; dùng `remove(Integer.valueOf(1))` nếu muốn xóa theo giá trị.
- Không sửa cấu trúc collection trực tiếp trong for-each; dùng iterator hoặc `removeIf` khi phù hợp. Fail-fast không phải cơ chế đồng bộ.
- Khi xử lý số lượng lớn, cân nhắc primitive array hoặc primitive stream; chọn theo hợp đồng API và đo hiệu năng thay vì tối ưu theo cảm tính.
