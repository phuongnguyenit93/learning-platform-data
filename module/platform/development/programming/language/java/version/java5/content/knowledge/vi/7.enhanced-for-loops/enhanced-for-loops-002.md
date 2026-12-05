# Kiểu của biến vòng lặp và chuyển đổi kiểu phần tử

## 1. Vì sao kiểu của biến `for-each` quan trọng?

**Enhanced for** (thường gọi là **for-each**) được đưa vào Java 5 để duyệt từng phần tử của **mảng** hoặc một đối tượng có kiểu triển khai `Iterable`. Mỗi lượt lặp, một phần tử được lấy từ nguồn và gán cho **biến vòng lặp**. Kiểu của biến này quyết định phép gán có hợp lệ hay không, có phát sinh **boxing/unboxing**, có bị mất khả năng truy cập phương thức đặc thù của subtype hay không và có thể ném lỗi gì khi chạy.

```java
int[] values = {1, 2, 3};

for (long value : values) {
    System.out.println(value);
}
```

Đoạn mã trên hợp lệ dù mảng có phần tử kiểu `int` còn biến vòng lặp là `long`: Java thực hiện **widening primitive conversion** (mở rộng kiểu nguyên thủy) từ `int` sang `long` tại mỗi lượt. Nhưng nếu biến là `short`, mã không biên dịch vì không có phép thu hẹp `int` sang `short` tự động trong ngữ cảnh này.

**Mục tiêu bài học:** Đọc đúng `for (Type item : source)`; xác định kiểu phần tử tĩnh của `source`; phân biệt các phép chuyển đổi hợp lệ đối với mảng, `Iterable<E>` và wildcard; nhận biết chi phí boxing/unboxing, `NullPointerException` và những giới hạn thực tế của biến vòng lặp. Các quy tắc từ Java 5 này vẫn được áp dụng trong các JDK hiện đại.

## 2. Cú pháp, nguồn dữ liệu và kiểu phần tử

Cú pháp cơ bản:

```java
for (ElementType element : expression) {
    // Sử dụng element trong từng lượt.
}
```

Có thể khai báo biến vòng lặp với `final` nếu không muốn thay đổi giá trị của biến:

```java
for (final String name : names) {
    System.out.println(name);
}
```

Trong Java 5, biểu thức sau dấu `:` phải có kiểu **mảng** hoặc tương thích với **`java.lang.Iterable`**. `Iterable<E>` là giao diện generic được bổ sung cùng enhanced for; `Collection<E>`, `List<E>` và `Set<E>` đều là nguồn thường gặp. Một `Iterator<E>` riêng lẻ **không** phải nguồn trực tiếp cho enhanced for, vì `Iterator` không nhất thiết triển khai `Iterable`.

| Biểu thức nguồn | Kiểu phần tử tĩnh mà trình biên dịch biết | Ví dụ biến phù hợp |
| --- | --- | --- |
| `int[]` | `int` | `int`, `long`, `double`, `Integer` |
| `String[]` | `String` | `String`, `CharSequence`, `Object` |
| `List<Integer>` | `Integer` | `Integer`, `Number`, `Object`, `int`, `long` |
| `Iterable<String>` | `String` | `String`, `CharSequence`, `Object` |
| `List<? extends Number>` | Một kiểu chưa biết, là `Number` hoặc subtype | `Number`, `Object` |
| `List<? super Integer>` | Một kiểu chưa biết, là `Integer` hoặc supertype | `Object` |
| `List<?>` | Một kiểu chưa biết | `Object` |

Kiểu phần tử được xét từ **kiểu tĩnh của biểu thức nguồn**, không phải chỉ từ lớp của một đối tượng bất kỳ đang được chứa bên trong. Biến vòng lặp có thể có kiểu **rộng hơn** kiểu phần tử nếu Java cho phép chuyển đổi an toàn. Nó không mặc nhiên được phép có kiểu **hẹp hơn** chỉ vì dữ liệu thực tế lúc chạy đang có các đối tượng thuộc kiểu đó.

### `Iterable` và `Map` có gì khác?

Một `Map<K, V>` không trực tiếp triển khai `Iterable`; muốn duyệt cặp khóa/giá trị, lấy `entrySet()`:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> counts = new HashMap<String, Integer>();
counts.put("A", 2);
counts.put("B", 4);

for (Map.Entry<String, Integer> entry : counts.entrySet()) {
    String key = entry.getKey();
    Integer count = entry.getValue();
    System.out.println(key + ": " + count);
}
```

Trong ví dụ này, mỗi phần tử của `entrySet()` có kiểu `Map.Entry<String, Integer>`. Kiểu `Map.Entry<K, V>` là kiểu của biến vòng lặp; `String` và `Integer` là đối số generic của chính entry.

## 3. Nguyên tắc chuyển đổi ở mỗi lượt lặp

Hãy hình dung enhanced for tương đương về mặt ý nghĩa với việc:

1. Lấy một phần tử từ mảng hoặc qua `Iterator.next()`.
2. **Gán** phần tử đó vào biến có kiểu đã khai báo sau `for (`.
3. Thực thi thân vòng lặp với biến ấy.

Do đó, muốn một vòng lặp hợp lệ, cần có **phép chuyển đổi được Java chấp nhận trong ngữ cảnh gán** từ kiểu phần tử nguồn sang kiểu biến vòng lặp. Các trường hợp có ích nhất:

| Phép chuyển đổi | Ví dụ trong enhanced for | Có hợp lệ? |
| --- | --- | --- |
| Cùng kiểu (*identity*) | `int` → `int`, `String` → `String` | Có |
| Mở rộng kiểu nguyên thủy (*widening primitive*) | `int` → `long`, `char` → `int` | Có |
| Mở rộng kiểu tham chiếu (*widening reference*) | `Integer` → `Number`, `String` → `CharSequence` | Có |
| Boxing | `int` → `Integer` | Có |
| Boxing rồi mở rộng tham chiếu | `int` → `Number` | Có |
| Unboxing | `Integer` → `int` | Có; phần tử `null` gây `NullPointerException` |
| Unboxing rồi mở rộng nguyên thủy | `Integer` → `long` | Có; phần tử `null` cũng gây lỗi |
| Thu hẹp nguyên thủy | `long` → `int` | Không tự động |
| Thu hẹp tham chiếu | `Number` → `Integer` | Không tự động |
| Mở rộng nguyên thủy rồi boxing | `int` → `Long` | Không tự động |
| Unboxing kiểu không phải wrapper thích hợp | `Number` → `int` | Không |

Các dòng sai trong bảng là lỗi **biên dịch** nếu không có chuyển đổi tường minh hợp lệ. Không nên thay đổi kiểu biến vòng lặp bằng cách đoán từ **giá trị** như “các số đều nhỏ nên có thể là `short`”.

Điều này là một ứng dụng của **assignment conversion** trong Java, gồm widening, boxing, unboxing và một số chuỗi chuyển đổi hợp lệ. Java không tự động cho phép mọi chuỗi nhiều bước có vẻ “hợp lý”.

## 4. Với mảng nguyên thủy: biến cùng kiểu, rộng hơn hoặc wrapper

Mảng primitive chứa trực tiếp giá trị nguyên thủy nên enhanced for có thể đọc và chuyển đổi mỗi giá trị theo quy tắc gán.

```java
public final class PrimitiveArrayLoop {
    public static void main(String[] args) {
        int[] data = {10, 20, 30};

        for (int value : data) { // int -> int
            System.out.println("int: " + value);
        }

        for (long value : data) { // int -> long: widening
            System.out.println("long: " + value);
        }

        for (Integer value : data) { // int -> Integer: boxing
            System.out.println("Integer: " + value);
        }

        for (Number value : data) { // int -> Integer -> Number
            System.out.println("Number: " + value.doubleValue());
        }
    }
}
```

Trong trường hợp cuối, `int` được boxing thành `Integer`, sau đó widening reference để dùng dưới kiểu `Number`. Đây là **chuyển đổi của giá trị phần tử** trong mỗi lượt lặp; mảng ban đầu vẫn có kiểu `int[]`.

Các khai báo sau không hợp lệ:

```java
long[] measures = {100L, 200L};
// for (int measure : measures) { } // Sai: long -> int là narrowing.

int[] counts = {1, 2};
// for (Long count : counts) { }     // Sai: int -> Long không phải
//                                 // phép gán tự động được hỗ trợ.
```

Một tình huống khác: `char` có thể mở rộng sang `int` để đọc mã đơn vị UTF-16 của ký tự:

```java
char[] letters = {'A', 'B'};
for (int codeUnit : letters) {
    System.out.println(codeUnit); // 65, 66
}
```

Ví dụ chỉ minh họa quy tắc widening của `char`. Mỗi `char` là **một đơn vị mã UTF-16**, không mặc nhiên tương ứng với toàn bộ một Unicode code point; nếu xử lý ký tự ngoài Basic Multilingual Plane, cần dùng API duyệt code point thích hợp.

## 5. Với `Iterable<E>`: kiểu `E` quyết định việc đọc

`Iterable<E>` cung cấp `Iterator<E>`. Khi duyệt `List<Integer>`, kiểu phần tử tĩnh là `Integer`; khi duyệt `List<String>`, kiểu phần tử là `String`.

```java
import java.util.Arrays;
import java.util.List;

public final class IterableTypes {
    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(1, 2, 3);

        for (Integer n : numbers) { // Integer -> Integer
            System.out.println(n);
        }

        for (Number n : numbers) { // Integer -> Number
            System.out.println(n.doubleValue());
        }

        for (Object n : numbers) { // Integer -> Object
            System.out.println(n);
        }

        for (int n : numbers) { // Integer -> int: unboxing
            System.out.println(n * 2);
        }

        for (long n : numbers) { // Integer -> int -> long
            System.out.println(n + 10L);
        }
    }
}
```

Không có yêu cầu biến vòng lặp phải **bằng đúng** `E`. Biến `Number` và `Object` ở ví dụ trên hợp lệ nhờ widening reference; biến `int` hoặc `long` hợp lệ nhờ unboxing thích hợp.

### Tại sao `List<Integer>` duyệt bằng biến `Number` được, nhưng không gán cho `List<Number>`?

Hai phép kiểm tra là khác nhau:

```java
List<Integer> numbers = Arrays.asList(1, 2);

// Không hợp lệ: generics là invariant.
// List<Number> other = numbers;

// Hợp lệ: MỖI PHẦN TỬ Integer có thể được gán cho Number.
for (Number value : numbers) {
    System.out.println(value.intValue());
}
```

Phép gán `List<Integer>` → `List<Number>` sẽ cho phép thêm `Double` vào danh sách `Integer`, nên Java từ chối. Enhanced for chỉ **lấy một `Integer` ra rồi dùng như `Number`**; nó không tạo quyền thêm `Number` vào list.

### Biến vòng lặp có kiểu hẹp hơn phần tử tĩnh thì sao?

```java
List<Number> values = Arrays.<Number>asList(
        Integer.valueOf(1), Double.valueOf(2.5));

// Không biên dịch: Number -> Integer cần narrowing reference.
// for (Integer number : values) { }

for (Number number : values) {
    System.out.println(number.doubleValue());
}
```

Dù list trên có một phần tử `Integer`, phần tử còn lại là `Double`. Quan trọng hơn, **ngay cả list chỉ chứa `Integer` tại thời điểm chạy**, kiểu tĩnh `List<Number>` cũng không cho phép suy luận toàn bộ phần tử là `Integer`.

## 6. Boxing, unboxing và giá trị `null`

Boxing/unboxing là tính năng Java 5 nhưng vẫn có chi phí và rủi ro khi dùng collection wrapper.

```java
import java.util.Arrays;
import java.util.List;

List<Integer> values = Arrays.asList(1, 2, 3);

int total = 0;
for (int value : values) { // Mỗi phần tử Integer được unbox thành int.
    total += value;
}
System.out.println(total); // 6
```

Kiểu `List<Integer>` chỉ cam kết phần tử là **`Integer` hoặc `null`** (nếu collection cho phép), không bảo đảm mọi phần tử đều khác null. Khi duyệt với biến nguyên thủy, `null` sẽ gây lỗi tại bước unboxing:

```java
List<Integer> values = Arrays.asList(1, null, 3);

// Có thể ném NullPointerException ở phần tử thứ hai:
// for (int value : values) {
//     System.out.println(value);
// }

// Duyệt bằng wrapper rồi chủ động xử lý null:
for (Integer value : values) {
    if (value != null) {
        System.out.println(value.intValue());
    }
}
```

Với biến vòng lặp tham chiếu `Integer`, bản thân phép gán `null` là hợp lệ; khi gọi `intValue()` mới cần kiểm tra. Với biến `int`, Java phải unbox ngay trước khi đi vào thân vòng lặp, nên **một lệnh `if (value == null)` trong thân lặp không thể cứu được trường hợp ấy**: biến `int` không thể là `null` và lỗi đã xảy ra.

**Chọn kiểu theo dữ liệu:**

- Nếu nguồn là `int[]` và bạn chỉ cần tính toán số học, dùng `int` hoặc kiểu nguyên thủy phù hợp để tránh boxing không cần thiết.
- Nếu nguồn là `List<Integer>` và chắc chắn không chứa `null` theo hợp đồng API, biến `int` có thể thuận tiện; vẫn có unboxing.
- Nếu dữ liệu có thể chứa `null`, dùng `Integer` và xử lý nó một cách tường minh.
- Khi biến `Integer` được dùng dưới kiểu `Number`, không có unboxing tự động chỉ vì biến vòng lặp khai báo `Number`; unboxing chỉ xảy ra khi ngữ cảnh thật sự cần giá trị primitive.

Ngoài ra, `List<int>` không hợp lệ vì generic type arguments phải là kiểu tham chiếu. Mảng nguyên thủy như `int[]` vẫn hỗ trợ for-each trực tiếp và thường phù hợp với bài toán thao tác nhiều giá trị primitive.

## 7. Wildcard thay đổi kiểu phần tử được bảo đảm

Điều này thường gặp khi thiết kế phương thức nhận collection từ nhiều lớp con.

### `? extends Number` — đọc dưới kiểu `Number`

```java
import java.util.Arrays;
import java.util.List;

public static double sum(Iterable<? extends Number> source) {
    double total = 0.0;

    for (Number number : source) {
        if (number == null) {
            throw new IllegalArgumentException("Không chấp nhận null");
        }
        total += number.doubleValue();
    }
    return total;
}

// Ví dụ lời gọi trong một phương thức:
List<Integer> ints = Arrays.asList(1, 2, 3);
List<Double> doubles = Arrays.asList(0.5, 1.5);

System.out.println(sum(ints));    // 6.0
System.out.println(sum(doubles)); // 2.0
```

Chữ ký `Iterable<? extends Number>` chấp nhận nguồn có phần tử `Number` hoặc subtype của nó. Trong thân vòng lặp, mỗi phần tử có thể đọc dưới kiểu `Number`. Không được viết `for (Integer n : source)` vì kiểu ẩn có thể là `Double`.

Ví dụ dùng `double` để minh họa số học; với tiền tệ hoặc các yêu cầu độ chính xác thập phân cụ thể, hãy chọn mô hình số thích hợp (chẳng hạn `BigDecimal`).

### `? super Integer` — đọc an toàn dưới kiểu `Object`

```java
List<? super Integer> target = new java.util.ArrayList<Number>();
target.add(Integer.valueOf(7)); // Hợp lệ: đích nhận Integer.

for (Object value : target) {
    System.out.println(value);
}

// Không biên dịch: phần tử có thể được lưu dưới kiểu Number hoặc Object.
// for (Integer value : target) { }
```

Vì wildcard `? super Integer` có thể đại diện cho `Integer`, `Number` hoặc `Object`, Java chỉ bảo đảm rằng phần tử đọc ra gán được cho `Object`. Việc list hiện thời chỉ chứa một `Integer` không thay đổi quy tắc ấy.

### `List<?>` — chỉ chắc chắn đọc được `Object`

```java
List<?> items = Arrays.asList("A", "B");

for (Object item : items) {
    System.out.println(item);
}

// Không biên dịch vì kiểu tĩnh của phần tử là một kiểu ẩn:
// for (String item : items) { }
```

| Kiểu nguồn | Biến vòng lặp nên dùng | Lý do |
| --- | --- | --- |
| `List<Integer>` | `Integer`, `Number`, `Object`, `int` hoặc `long` | Biết phần tử là `Integer`. |
| `List<? extends Number>` | `Number` hoặc `Object` | Chỉ biết giới hạn trên. |
| `List<? super Integer>` | `Object` | Chỉ biết phần tử có một kiểu cha chưa xác định của `Integer`. |
| `List<?>` | `Object` | Không biết giới hạn trên cụ thể ngoài `Object`. |

**Không nhầm hai bước:** Wildcard quyết định **kiểu phần tử tĩnh mà `Iterable` cung cấp**; còn kiểu biến vòng lặp quyết định **chuyển đổi nào được phép** từ kiểu phần tử đó. Đây là lý do cần nhìn cả `source` lẫn `ElementType` trước khi kết luận.

## 8. Type erasure và việc lấy phần tử từ `Iterator`

Với `Iterable<E>`, enhanced for về mặt ý nghĩa sử dụng `iterator()`, `hasNext()` và `next()`. Ví dụ:

```java
List<String> names = Arrays.asList("An", "Bình");

for (String name : names) {
    System.out.println(name);
}
```

Để hình dung luồng duyệt, có thể viết tương đương:

```java
java.util.Iterator<String> it = names.iterator();
while (it.hasNext()) {
    String name = it.next();
    System.out.println(name);
}
```

Generic type `String` giúp trình biên dịch bảo vệ phép gán. Dưới cơ chế **type erasure** của Java 5, bytecode có thể cần các thao tác chuyển kiểu được trình biên dịch chèn vào lúc lấy đối tượng từ iterator. Nếu một collection bị làm hỏng hợp đồng kiểu qua mã không an toàn hoặc các thao tác unchecked, lúc duyệt có thể phát sinh `ClassCastException`.

Không nên kết luận rằng “for-each tự động ép mọi `Object` thành `String`”. Ví dụ, một `List<Object>` **không thể** được duyệt bằng `for (String x : list)` chỉ vì các phần tử đang tình cờ là chuỗi:

```java
List<Object> mixed = Arrays.<Object>asList("A", "B");

// Lỗi biên dịch: Object không tự chuyển thành String.
// for (String s : mixed) { }

for (Object element : mixed) {
    System.out.println(element);
}
```

Nếu thật sự cần xử lý riêng `String` trong tập đối tượng hỗn hợp, hãy kiểm tra kiểu cụ thể rồi mới ép kiểu:

```java
for (Object element : mixed) {
    if (element instanceof String) {
        String text = (String) element;
        System.out.println(text.length());
    }
}
```

Đây là cú pháp hoạt động từ Java 5; các dạng **pattern matching cho `instanceof`** được chuẩn hóa ở Java 16 giúp viết gọn hơn trên JDK mới nhưng không làm thay đổi nguyên tắc chuyển đổi kiểu khi duyệt.

## 9. Thay đổi biến vòng lặp có thay đổi phần tử gốc không?

**Không.** Biến enhanced for là biến cục bộ nhận **bản sao của giá trị phần tử** ở lượt đó. Với primitive, đó là bản sao giá trị; với reference type, đó là bản sao **tham chiếu** trỏ tới đối tượng.

### 9.1. Đổi giá trị biến không cập nhật mảng

```java
int[] data = {1, 2, 3};

for (int value : data) {
    value *= 10; // Chỉ đổi biến cục bộ value.
}

System.out.println(java.util.Arrays.toString(data)); // [1, 2, 3]
```

Muốn cập nhật từng ô của mảng, dùng index:

```java
for (int i = 0; i < data.length; i++) {
    data[i] *= 10;
}
System.out.println(java.util.Arrays.toString(data)); // [10, 20, 30]
```

### 9.2. Gán lại biến tham chiếu không thay danh sách

```java
List<String> names = new java.util.ArrayList<String>();
names.add("an");
names.add("binh");

for (String name : names) {
    name = name.toUpperCase(); // Gán lại biến cục bộ, list không đổi.
}
System.out.println(names); // [an, binh]
```

Nếu cần thay toàn bộ giá trị của phần tử trong `List`, hãy dùng API cập nhật theo vị trí phù hợp hoặc cách biến đổi tạo list mới. `List.replaceAll` được bổ sung ở **Java 8**, nên không phải cú pháp hay API của Java 5.

### 9.3. Nhưng vẫn có thể sửa **trạng thái của đối tượng** được tham chiếu

```java
List<StringBuilder> builders =
        new java.util.ArrayList<StringBuilder>();
builders.add(new StringBuilder("A"));
builders.add(new StringBuilder("B"));

for (StringBuilder builder : builders) {
    builder.append("!"); // Sửa chính đối tượng mà phần tử tham chiếu tới.
}

System.out.println(builders); // [A!, B!]
```

Điều này khác với `builder = new StringBuilder("X")`, vốn chỉ thay đổi biến cục bộ. Vì thế, từ **“for-each là chỉ đọc”** cần được hiểu chính xác: biến vòng lặp không cung cấp trực tiếp vị trí để gán lại phần tử, nhưng nó có thể tham chiếu đến đối tượng có trạng thái sửa được.

## 10. Các lỗi biên dịch và lỗi runtime thường gặp

| Tình huống | Lỗi hoặc kết quả | Cách xử lý |
| --- | --- | --- |
| `for (short x : intArray)` | Lỗi biên dịch: primitive narrowing | Dùng `int`/`long` hoặc chuyển đổi tường minh khi có kiểm tra phạm vi. |
| `for (Integer x : List<Number>)` | Lỗi biên dịch: narrowing reference | Duyệt bằng `Number`; kiểm tra runtime nếu thật sự cần subtype cụ thể. |
| `for (int x : List<Number>)` | Lỗi biên dịch: `Number` không phải wrapper có thể unbox trực tiếp | Dùng `Number` rồi gọi phương thức chuyển đổi phù hợp. |
| `for (Long x : intArray)` | Lỗi biên dịch: chuỗi int → long → Long không được tự gộp | Dùng `long` hoặc boxing tường minh sau chuyển đổi. |
| `for (int x : listOfNullableInteger)` | `NullPointerException` khi gặp `null` | Dùng biến `Integer` và kiểm tra null trước khi unbox. |
| `for (String x : List<?>)` | Lỗi biên dịch: phần tử chỉ chắc chắn là `Object` | Dùng `Object`, nếu cần thì kiểm tra kiểu cụ thể. |
| Duyệt một nguồn mảng/`Iterable` có giá trị `null` | `NullPointerException` trước khi duyệt phần tử | Kiểm tra nguồn trước vòng lặp. |
| Sửa cấu trúc `ArrayList` qua `list.add/remove` ngay khi duyệt | Có thể ném `ConcurrentModificationException` | Dùng `Iterator.remove`, thuật toán hai lượt hoặc API phù hợp. |

### Chú ý khi collection thay đổi trong lúc duyệt

Ví dụ sai về cách sửa cấu trúc `ArrayList`:

```java
List<String> names = new java.util.ArrayList<String>();
names.add("A");
names.add("B");

// Không nên sửa trực tiếp cấu trúc list đang được duyệt như sau:
// for (String name : names) {
//     names.remove(name);
// }
```

`ArrayList` sử dụng iterator có cơ chế **fail-fast** khi phát hiện sửa đổi cấu trúc không thông qua iterator; việc phát hiện là **best effort**, không phải bảo đảm tuyệt đối trong mọi thời điểm. Khi cần xóa phần tử trong lúc duyệt, có thể dùng iterator tường minh:

```java
java.util.Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if ("A".equals(name)) {
        iterator.remove();
    }
}
```

Trên Java 8+, `Collection.removeIf` là lựa chọn ngắn gọn khi bài toán đúng là xóa theo điều kiện. Phần này là giới hạn của **cơ chế duyệt và cập nhật collection**, không phải bản thân việc đặt kiểu `String` hay `Object` cho biến vòng lặp.

## 11. Đọc gần đúng cách enhanced for được thực thi

Enhanced for không tạo một “kiểu danh sách mới”. Với **mảng**, trình biên dịch tổ chức duyệt theo **chỉ số**; với **`Iterable`**, nó duyệt qua **`Iterator`**. Hai ví dụ diễn giải:

### Mảng

```java
int[] values = {3, 4};

for (long n : values) {
    System.out.println(n);
}

// Minh họa tương đương về ý nghĩa:
for (int i = 0; i < values.length; i++) {
    long n = values[i]; // int -> long.
    System.out.println(n);
}
```

### `Iterable`

```java
List<Integer> values = Arrays.asList(3, 4);

for (long n : values) {
    System.out.println(n);
}

// Minh họa tương đương về ý nghĩa:
for (java.util.Iterator<Integer> it = values.iterator();
        it.hasNext();) {
    long n = it.next(); // Integer -> int -> long.
    System.out.println(n);
}
```

Đây là **minh họa ý nghĩa**, không phải lời khẳng định compiler giữ nguyên tên biến trung gian hoặc thứ tự mọi chi tiết nội bộ như bản mã viết tay. Quy tắc quan trọng là có một phép lấy phần tử và một bước chuyển đổi để gán vào biến vòng lặp ở mỗi lượt.

**Về hiệu năng:** Duyệt `int[]` với biến `int` tránh việc boxing từng phần tử. Duyệt `List<Integer>` bằng biến `int` cần unboxing; nếu dữ liệu lớn và code chạy thường xuyên, hãy cân nhắc cấu trúc dữ liệu và đo hiệu năng thực tế. Không mặc định enhanced for luôn nhanh hơn hoặc luôn chậm hơn vòng `for` có chỉ số: hiệu năng phụ thuộc collection, iterator, JIT và việc truy cập dữ liệu.

## 12. Bài tập thực hành và lời giải

### Bài 1 — Chọn kiểu biến đúng

Cho:

```java
int[] counts = {2, 4, 6};
```

Xác định lệnh nào hợp lệ:

| Lệnh | Kết quả |
| --- | --- |
| `for (int x : counts) { }` | Đúng: identity. |
| `for (long x : counts) { }` | Đúng: widening primitive. |
| `for (Integer x : counts) { }` | Đúng: boxing. |
| `for (Number x : counts) { }` | Đúng: boxing rồi widening reference. |
| `for (short x : counts) { }` | Sai: cần narrowing primitive. |
| `for (Long x : counts) { }` | Sai: không tự động widening primitive rồi boxing. |

### Bài 2 — Dự đoán lỗi do `null`

```java
List<Integer> values = Arrays.asList(5, null, 7);

for (int value : values) {
    System.out.println(value);
}
```

**Đáp án:** In `5` rồi ném `NullPointerException` khi lấy phần tử thứ hai vì unboxing `null` thành `int`. Nếu muốn bỏ qua giá trị thiếu:

```java
for (Integer value : values) {
    if (value != null) {
        System.out.println(value);
    }
}
```

### Bài 3 — Chọn biến khi có wildcard

Cho:

```java
List<? extends Number> source = Arrays.asList(1, 2, 3);
List<? super Integer> destination =
        new java.util.ArrayList<Number>();
```

**Đáp án:** Duyệt `source` bằng `Number` và `destination` bằng `Object`.

```java
for (Number number : source) {
    destination.add(Integer.valueOf(number.intValue()));
}

for (Object item : destination) {
    System.out.println(item);
}
```

Việc chuyển qua `intValue()` trong ví dụ là **quyết định xử lý dữ liệu tường minh**, có thể làm mất phần thập phân nếu `source` chứa `Double`. Nếu muốn sao chép đúng phần tử mà không đổi giá trị, hãy thiết kế generic method với `List<? extends T>` cho nguồn và `List<? super T>` cho đích; đích trong ví dụ này chỉ nhận `Integer` nên không được thêm một `Number` bất kỳ.

### Bài 4 — Viết phương thức duyệt nhiều loại số

Yêu cầu: duyệt `Iterable` chứa các subtype của `Number`, trả về tổng số phần tử, không cần cast.

```java
public static int countNumbers(Iterable<? extends Number> numbers) {
    int count = 0;
    for (Number number : numbers) {
        count++;
    }
    return count;
}
```

Chữ ký cho phép truyền `List<Integer>`, `List<Double>` hoặc `List<Number>`. Vì chỉ cần đếm và không dùng thao tác của `Number`, một chữ ký đơn giản hơn thực tế là `Iterable<?>` với biến `Object`; điều đó phản ánh nguyên tắc **không ràng buộc kiểu chặt hơn nhu cầu**.

### Bài 5 — Biến vòng lặp và giá trị gốc

```java
String[] words = {"a", "b"};
for (String word : words) {
    word = word + "!";
}
System.out.println(java.util.Arrays.toString(words));
```

**Đáp án:** `[a, b]`. Việc gán lại `word` chỉ thay biến cục bộ. Để đổi phần tử trong mảng, dùng chỉ số và gán `words[i] = ...`.

### Câu hỏi tự kiểm tra

1. **Có thể duyệt `List<Integer>` bằng biến `long` không?** Có: `Integer` được unbox thành `int` rồi widening thành `long`.
2. **Có thể duyệt `int[]` bằng biến `Long` không?** Không bằng chuyển đổi ngầm định; `int` không tự widening rồi boxing thành `Long`.
3. **`for (Number n : List<Integer>)` có làm danh sách thành `List<Number>` không?** Không; chỉ mỗi phần tử đọc được dùng dưới kiểu `Number`.
4. **`for (Integer n : List<? extends Number>)` có hợp lệ không?** Không, vì kiểu phần tử thực tế có thể là `Double`.
5. **Khi nào `NullPointerException` xảy ra với `List<Integer>`?** Khi phần tử `null` bị unbox vào biến primitive như `int`.
6. **Thay `n` bên trong `for (int n : array)` có thay phần tử trong mảng không?** Không.
7. **`Map<K,V>` có duyệt trực tiếp bằng enhanced for không?** Không; thường dùng `entrySet()`, `keySet()` hoặc `values()`.
8. **Enhanced for và `Iterable.forEach` có cùng mốc Java không?** Không; cú pháp enhanced for thuộc Java 5, phương thức `Iterable.forEach` và lambda thuộc Java 8.

## 13. Áp dụng trong Java hiện đại

Khi review một vòng lặp `for (Type element : source)`, hãy kiểm tra ba điểm theo thứ tự:

1. **Nguồn cung cấp kiểu gì?** Mảng nguyên thủy, mảng tham chiếu, `Iterable<E>` hay `Iterable<? extends T>`? Biểu thức nguồn có thể là `null` không?
2. **Biến vòng lặp đòi kiểu gì?** Có phép gán hợp lệ giữa kiểu phần tử và kiểu biến đó không? Có boxing/unboxing hoặc khả năng mất thông tin do ép kiểu tường minh không?
3. **Thân vòng lặp làm gì?** Chỉ đọc, sửa đối tượng được tham chiếu, hay muốn sửa vị trí phần tử? Có thể gặp `null` hoặc sửa cấu trúc collection trong lúc duyệt không?

Những nguyên tắc này không thay đổi vì dự án chuyển sang JDK mới. Trên Java 10+, có thể khai báo `for (var element : source)` để suy luận kiểu biến cục bộ; trên Java 8+ có `Iterable.forEach`, lambda và Stream. Đây là những lựa chọn cú pháp/API được thêm **sau Java 5**. Khai báo kiểu tường minh trong enhanced for vẫn rất hữu ích khi muốn trình bày chính xác quan hệ chuyển đổi hoặc xử lý dữ liệu nullable.

**Ghi nhớ:** Biến enhanced for nhận một phần tử theo kiểu được compiler kiểm tra; phép chuyển đổi có thể là widening, boxing, unboxing hoặc tổ hợp được Java cho phép. Suy luận từ **kiểu tĩnh của nguồn** rồi mới chọn **kiểu của biến vòng lặp** sẽ giúp tránh lỗi biên dịch, `NullPointerException` và hiểu nhầm về khả năng thay đổi dữ liệu.

## Tài liệu tham khảo

1. [Java Language Specification — Mục 14.14.2: The enhanced for Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.14.2): quy tắc kiểu nguồn, biến vòng lặp và cách dịch enhanced for đối với mảng/Iterable.
2. [Java Language Specification — Mục 5.2: Assignment Contexts](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.2): các chuyển đổi được phép khi gán một giá trị.
3. [Java Language Specification — Mục 5.1.7: Boxing Conversion](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.1.7) và [Mục 5.1.8: Unboxing Conversion](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.1.8): boxing, unboxing và hệ quả khi giá trị `null`.
4. [Oracle Java Tutorials — The for Statement](https://docs.oracle.com/javase/tutorial/java/nutsandbolts/for.html): cú pháp vòng lặp enhanced for và điểm khác với vòng lặp cổ điển.
5. [Javadoc — Iterable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Iterable.html) và [Iterator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Iterator.html): hợp đồng các API duyệt phần tử.
6. [Oracle Java Tutorials — Wildcards and Subtyping](https://docs.oracle.com/javase/tutorial/java/generics/subtyping.html): ý nghĩa kiểu phần tử khi nguồn dùng wildcard.
