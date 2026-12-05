# Cơ chế duyệt mảng và cơ chế duyệt Iterable

> **Chương:** Vòng lặp for-each  
> **Phạm vi:** Cấu trúc `for (Type element : expression)`, được đưa vào từ Java 5, cùng hai cơ chế duyệt còn áp dụng trong Java hiện đại: truy cập từng phần tử **mảng** bằng chỉ số và lấy phần tử của **`Iterable`** thông qua `Iterator`.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

- Nhận biết chính xác khi nào Java chấp nhận cú pháp enhanced `for` (thường gọi là **for-each**).
- Giải thích vì sao vòng lặp for-each duyệt mảng theo **chỉ số**, còn vòng lặp duyệt collection gọi **`iterator()`**, `hasNext()` và `next()`.
- Phân biệt **biến phần tử trong vòng lặp** với vị trí lưu trữ trong mảng hoặc collection, tránh hiểu sai khi gán lại biến.
- Viết một lớp `Iterable<T>` có thể dùng trực tiếp với for-each.
- Chọn vòng lặp phù hợp khi cần chỉ số, xóa phần tử, xử lý `null` hoặc duyệt dữ liệu lớn.

## 2. Cú pháp chung, hai cơ chế thực thi

Java 5 đưa cú pháp **enhanced `for`** vào ngôn ngữ:

```java
for (ElementType element : source) {
    // Xử lý từng phần tử
}
```

Ở đây:

- `source` là biểu thức có kiểu phù hợp với **mảng** hoặc `Iterable` (bao gồm các lớp triển khai `Iterable` như `List`, `Set`).
- `element` là biến cục bộ được gán giá trị của phần tử ở mỗi lần lặp.
- `ElementType` phải tương thích với kiểu phần tử mà trình biên dịch suy ra.
- `source` được **đánh giá một lần** khi bắt đầu vòng lặp; Java không đánh giá lại biểu thức đó sau từng phần tử.

Hai ví dụ trông giống nhau:

```java
int[] scores = {10, 20, 30};

for (int score : scores) {
    System.out.println(score);
}

List<String> names = Arrays.asList("An", "Bình", "Chi");

for (String name : names) {
    System.out.println(name);
}
```

Nhưng bên dưới là hai quy tắc khác nhau:

```text
                              enhanced for
                                    │
                         Kiểu của biểu thức nguồn?
                                    │
                       ┌────────────┴────────────┐
                       │                         │
                     Mảng                     Iterable
                       │                         │
          Lưu tham chiếu mảng         Gọi source.iterator()
          Dùng chỉ số 0, 1, 2, ...    Kiểm tra hasNext()
          Lấy array[index]            Lấy next()
                       │                         │
                       └────────────┬────────────┘
                                    │
                       Gán giá trị vào biến phần tử
                       Thực thi thân vòng lặp
```

Điểm quan trọng: **mảng không phải triển khai `Iterable`**, nhưng vẫn dùng được for-each nhờ một nhánh riêng trong quy tắc ngôn ngữ. Ngược lại, `List` không phải mảng; nó được duyệt bằng `Iterator` do `Iterable` cung cấp.

## 3. Duyệt mảng: Java dùng chỉ số ngầm

### 3.1. Mã nguồn và mô hình tương đương

Cú pháp ngắn:

```java
int[] numbers = {4, 8, 12};

for (int number : numbers) {
    System.out.println(number);
}
```

Có thể hình dung trình biên dịch chuyển vòng lặp thành mã tương đương về ngữ nghĩa:

```java
int[] capturedArray = numbers; // Đánh giá biểu thức mảng một lần

for (int index = 0; index < capturedArray.length; index++) {
    int number = capturedArray[index];
    System.out.println(number);
}
```

Trong mã do compiler tạo, tên biến tạm có thể khác, và JVM/JIT có quyền tối ưu cách thực thi. Điều cần ghi nhớ là **mảng được đánh giá một lần, phần tử được đọc theo thứ tự chỉ số từ 0 đến `length - 1`**.

Vì không cần `Iterator`, for-each hoạt động trực tiếp với cả mảng nguyên thủy và mảng tham chiếu:

```java
long[] ids = {100L, 200L};
for (long id : ids) {
    System.out.println(id);
}

String[] tags = {"java", "backend"};
for (String tag : tags) {
    System.out.println(tag);
}
```

Điều này đặc biệt hữu ích với mảng nguyên thủy như `int[]`, vì từng phần tử có thể được xử lý trực tiếp dưới dạng `int` mà không phải tạo `Integer` chỉ để duyệt.

### 3.2. Tham chiếu nguồn được đánh giá một lần

Xét:

```java
int[] original = {2, 4};
int[] replacement = {8, 16};

for (int n : original) {
    System.out.println(n);
    original = replacement;
}
```

Kết quả vẫn là:

```text
2
4
```

Vì vòng lặp đã giữ tham chiếu tới mảng ban đầu. Việc gán lại biến `original` trong thân vòng lặp không đổi mảng đang được duyệt.

Tuy nhiên, **sửa chính phần tử của mảng ban đầu** có thể ảnh hưởng đến các lần lặp phía sau, vì mỗi phần tử tiếp theo được đọc từ mảng tại thời điểm tới chỉ số đó:

```java
int[] values = {1, 2, 3};

for (int n : values) {
    if (n == 1) {
        values[1] = 99;
    }
    System.out.println(n);
}
```

Kết quả:

```text
1
99
3
```

Hai ví dụ minh họa hai việc khác nhau: **đổi biến đang trỏ tới mảng** và **đổi phần tử bên trong mảng**.

### 3.3. Gán lại biến phần tử không ghi ngược vào mảng

```java
int[] values = {1, 2, 3};

for (int value : values) {
    value *= 10;
}

System.out.println(Arrays.toString(values)); // [1, 2, 3]
```

Trong mỗi lần lặp, `value` nhận **bản sao của giá trị nguyên thủy** tại vị trí tương ứng. Gán lại `value` không thay đổi `values[index]`.

Muốn sửa từng phần tử, dùng chỉ số:

```java
for (int i = 0; i < values.length; i++) {
    values[i] *= 10;
}

System.out.println(Arrays.toString(values)); // [10, 20, 30]
```

Đối với mảng đối tượng, biến for-each nhận **bản sao của tham chiếu** đến đối tượng; gọi phương thức làm thay đổi đối tượng có thể gây thay đổi quan sát được, nhưng gán lại biến không thay thế phần tử trong mảng:

```java
StringBuilder[] builders = {new StringBuilder("A")};

for (StringBuilder builder : builders) {
    builder.append("B");                   // Thay đổi đối tượng
    builder = new StringBuilder("Khác");   // Chỉ đổi biến cục bộ
}

System.out.println(builders[0]);          // AB
```

Vì vậy, hãy phân biệt **thay đổi trạng thái đối tượng được tham chiếu**, **thay thế phần tử tại một vị trí**, và **gán lại biến cục bộ của vòng lặp**.

### 3.4. Mảng nhiều chiều vẫn được duyệt từng phần tử của mảng ngoài

Một mảng hai chiều trong Java thực chất là một mảng chứa những mảng con. Vì vậy:

```java
int[][] matrix = {
    {1, 2},
    {3, 4, 5}
};

for (int[] row : matrix) {
    for (int cell : row) {
        System.out.print(cell + " ");
    }
    System.out.println();
}
```

Kết quả:

```text
1 2
3 4 5
```

Vòng ngoài lấy từng phần tử có kiểu `int[]`; vòng trong mới lấy từng `int`. Mảng con có độ dài khác nhau vẫn được duyệt bình thường.

## 4. Duyệt Iterable: Java sử dụng Iterator

`Iterable<T>` là giao diện tiêu chuẩn định nghĩa khả năng **cung cấp một iterator** để đi qua các phần tử kiểu `T`. Thành phần cốt lõi của nó là:

```java
public interface Iterable<T> {
    Iterator<T> iterator();
    // Lược bớt các phương thức khác có trên JDK hiện đại.
}
```

`Iterator<T>` cung cấp hai thao tác duyệt quan trọng:

- `boolean hasNext()`: còn phần tử tiếp theo hay không.
- `T next()`: lấy phần tử tiếp theo, đồng thời tiến vị trí của iterator.

Ví dụ:

```java
List<String> names = Arrays.asList("An", "Bình", "Chi");

for (String name : names) {
    System.out.println(name);
}
```

Có thể hình dung như:

```java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
```

Điều đó giải thích ba đặc điểm:

1. `List` có thể duyệt bằng for-each bởi `List` kế thừa `Collection`, và `Collection` kế thừa `Iterable`.
2. Cách đi tới phần tử kế tiếp do **triển khai `Iterator`** quyết định; nó không bắt buộc dùng chỉ số.
3. Vòng lặp không cần biết dữ liệu được lưu bằng mảng, danh sách liên kết, cây hay cấu trúc tùy chỉnh.

Trong một vòng lặp for-each trên `Iterable`, biểu thức nguồn và lời gọi lấy iterator được thực hiện một lần khi bắt đầu vòng lặp, rồi `hasNext()` và `next()` được dùng theo từng lượt. Đây là mô hình ngữ nghĩa; compiler có thể sinh bytecode khác với mã `while` viết thủ công, nhất là khi có generics, ép kiểu hoặc autoboxing.

### 4.1. Iterator là đối tượng giữ trạng thái duyệt

`Iterator` thường giữ thông tin về vị trí hiện tại trong quá trình duyệt. Mỗi lần gọi `next()`, trạng thái đó được cập nhật. Nếu gọi `next()` khi không còn phần tử, triển khai chuẩn phải ném `NoSuchElementException`.

```java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

Đây là API dùng được khi cần điều khiển việc tiến iterator theo logic riêng, hoặc khi cần sử dụng `Iterator.remove()` trên một iterator có hỗ trợ thao tác này.

**`Iterator<T>` tự nó không phải `Iterable<T>`.** Đoạn sau không hợp lệ:

```java
Iterator<String> iterator = names.iterator();

// for (String name : iterator) { } // Sai: Iterator không phải array/Iterable
```

Nếu đã có `Iterator`, duyệt bằng `while` hoặc đặt nó trong một `Iterable` có hợp đồng vòng đời rõ ràng khi thật sự cần.

### 4.2. Duyệt List không đồng nghĩa duyệt theo chỉ số

`ArrayList` có thể hỗ trợ lấy theo chỉ số rất nhanh, nhưng một `LinkedList` truy cập `get(i)` nhiều lần có thể tốn kém vì phải đi dọc danh sách.

Với mã:

```java
for (String name : names) {
    System.out.println(name);
}
```

Java sử dụng `names.iterator()` theo hợp đồng `Iterable`; không tự chuyển thành `names.get(0)`, `names.get(1)` ... chỉ vì nguồn có kiểu `List`.

Điều này giúp for-each là lựa chọn mặc định tốt cho **duyệt tuần tự và chỉ đọc** trong nhiều loại collection khác nhau.

## 5. So sánh cơ chế duyệt mảng và Iterable

| Tiêu chí | Nguồn là mảng | Nguồn là `Iterable<T>` |
|---|---|---|
| Đối tượng được hỗ trợ | `int[]`, `String[]`, `T[]`... | `List<T>`, `Set<T>`, collection và kiểu tùy chỉnh triển khai `Iterable<T>` |
| Cơ chế tương đương | Tham chiếu mảng + chỉ số `0..length - 1` | `iterator()` + `hasNext()` + `next()` |
| Có gọi `Iterator`? | Không | Có |
| Thứ tự | Theo chỉ số tăng dần | Theo thứ tự mà iterator của nguồn quy định |
| Trạng thái duyệt | Chỉ số tạm | Đối tượng iterator |
| Đọc phần tử | `array[index]` | `iterator.next()` |
| Gán lại biến phần tử | Không ghi ngược vào mảng | Không thay phần tử trong collection |
| Xóa phần tử | Mảng có độ dài cố định; có thể thay giá trị theo chỉ số | Phụ thuộc collection; có thể dùng iterator hoặc API chuyên biệt |
| Xử lý lỗi sửa đổi đồng thời | Không có fail-fast iterator của collection | Phụ thuộc kiểu iterator, có thể fail-fast, snapshot, weakly consistent... |
| Có thể duyệt `null` như nguồn? | Không; gây `NullPointerException` | Không; gây `NullPointerException` |

**Cùng cú pháp nhưng khác cách triển khai.** Đừng suy từ việc mảng dùng được for-each rằng mảng là `Iterable`, hoặc suy từ for-each trên `List` rằng runtime luôn sử dụng `get(i)`.

## 6. Tự triển khai Iterable để dùng với for-each

Một kiểu không phải collection vẫn có thể hỗ trợ for-each bằng cách triển khai `Iterable<T>` và trả về `Iterator<T>` phù hợp. Ví dụ, một dãy số nguyên từ `startInclusive` đến trước `endExclusive`:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class IntRange implements Iterable<Integer> {
    private final int startInclusive;
    private final int endExclusive;

    IntRange(int startInclusive, int endExclusive) {
        if (endExclusive < startInclusive) {
            throw new IllegalArgumentException("Khoảng không hợp lệ");
        }
        this.startInclusive = startInclusive;
        this.endExclusive = endExclusive;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int current = startInclusive;

            @Override
            public boolean hasNext() {
                return current < endExclusive;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return Integer.valueOf(current++);
            }

            @Override
            public void remove() {
                throw new UnsupportedOperationException(
                        "IntRange không hỗ trợ xóa phần tử");
            }
        };
    }
}
```

Sử dụng:

```java
IntRange range = new IntRange(3, 6);

for (int number : range) {
    System.out.println(number);
}
```

Kết quả:

```text
3
4
5
```

Điểm cần chú ý:

- `iterator()` trả về **một iterator mới** ở mỗi lần gọi, nên với `IntRange` này có thể thực hiện nhiều lượt duyệt độc lập.
- `hasNext()` kiểm tra điều kiện còn phần tử; `next()` trả phần tử và cập nhật `current`.
- `next()` ném `NoSuchElementException` nếu bị gọi sau phần tử cuối cùng, đúng hợp đồng `Iterator`.
- `remove()` không phù hợp với dãy được tính toán theo công thức; thông báo không hỗ trợ là lựa chọn rõ ràng.
- Kiểu phần tử của `Iterable` là `Integer`. Vòng lặp khai báo biến `int` sẽ **unbox** `Integer` để sử dụng kiểu nguyên thủy.

Đoạn trên sử dụng cơ chế `Iterable`/`Iterator` có từ Java 5 và cách viết `@Override` được hỗ trợ trong Java hiện đại; không cần Stream hay lambda. Tuy nhiên, `Iterable` không tự cam kết rằng *mọi triển khai* đều có thể duyệt lại nhiều lần: cách tạo iterator và ngữ nghĩa duyệt phụ thuộc hợp đồng của lớp cụ thể. Ví dụ này chủ động tạo iterator mới để hỗ trợ duyệt lặp lại.

## 7. Type checking và autoboxing khi duyệt

Cú pháp ngắn không làm mất kiểm tra kiểu của compiler.

### 7.1. Mảng nguyên thủy

```java
int[] values = {1, 2, 3};

for (int value : values) {
    System.out.println(value);
}
```

Phần tử của mảng đã có kiểu `int`. Nếu chọn biến có kiểu khác, quy tắc chuyển đổi kiểu của Java phải cho phép phép gán tương ứng; ví dụ `long` nhận được một `int`:

```java
for (long value : values) {
    System.out.println(value);
}
```

### 7.2. Iterable tham số hóa bằng kiểu tham chiếu

`Iterable<T>` dùng kiểu tham số, và type arguments của generics là **kiểu tham chiếu**, không phải kiểu nguyên thủy. Vì vậy `Iterable<int>` không hợp lệ; dùng `Iterable<Integer>`.

```java
List<Integer> values = Arrays.asList(1, 2, 3);

for (int value : values) {
    System.out.println(value); // Unboxing Integer -> int
}
```

Nếu có phần tử `null`, phép unboxing sang `int` gây `NullPointerException`:

```java
List<Integer> values = Arrays.asList(1, null, 3);

// for (int value : values) { ... }
// Ném NullPointerException khi tới phần tử null.
```

Khi `null` là giá trị cần xử lý, giữ biến vòng lặp ở kiểu `Integer` và kiểm tra trước khi sử dụng:

```java
for (Integer value : values) {
    if (value != null) {
        System.out.println(value.intValue());
    }
}
```

### 7.3. Wildcard và kiểu phần tử

```java
Iterable<?> items = Arrays.asList("Java", 42, true);

for (Object item : items) {
    System.out.println(item);
}
```

Ở đây compiler chỉ bảo đảm mỗi phần tử đọc được dưới dạng `Object`; không thể giả định mọi phần tử là `String`. Nếu API cần các thao tác đặc thù của `String`, khai báo `Iterable<String>` hoặc xác thực kiểu dữ liệu phù hợp.

Nếu dùng raw `Iterable` thay vì `Iterable<?>`, mã vẫn có thể chạy nhưng mất một số lợi ích kiểm tra kiểu. Nên ưu tiên loại có tham số kiểu hoặc wildcard đúng mục đích.

## 8. Những nguồn dữ liệu không hỗ trợ for-each trực tiếp

Enhanced `for` hoạt động với **mảng** hoặc **đối tượng có kiểu thích hợp triển khai `Iterable`**. Một đối tượng có phương thức tên giống `iterator()` nhưng không triển khai `Iterable` không tự động trở thành nguồn hợp lệ của for-each.

### 8.1. Map không phải Iterable

`Map<K, V>` không triển khai `Iterable`. Chọn view phù hợp:

```java
Map<String, Integer> stock = new LinkedHashMap<String, Integer>();
stock.put("pen", 3);
stock.put("notebook", 5);

for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    System.out.println(entry.getKey() + " = " + entry.getValue());
}

for (String key : stock.keySet()) {
    System.out.println(key);
}

for (Integer quantity : stock.values()) {
    System.out.println(quantity);
}
```

`entrySet()`, `keySet()` và `values()` trả về những collection view có thể duyệt bằng iterator. Thứ tự lặp phụ thuộc loại `Map`; với `LinkedHashMap` ở ví dụ này, thứ tự duyệt theo thứ tự chèn.

### 8.2. Iterator không phải Iterable

`Iterator<T>` đại diện cho quá trình duyệt đã bắt đầu, trong khi `Iterable<T>` cung cấp cách nhận iterator. Không viết `for (T x : anIterator)` khi biến chỉ có kiểu `Iterator<T>`.

### 8.3. Stream cũng không phải Iterable

`Stream<T>` từ Java 8 không triển khai `Iterable<T>`. Dùng thao tác terminal của Stream khi muốn xử lý pipeline, hoặc chuyển sang một collection khi việc duyệt lại nhiều lần thực sự cần thiết. `Stream` còn có hợp đồng sử dụng một lần, nên đừng coi nó như một collection có thể duyệt lặp lại.

Với một mảng, không cần chuyển thành collection chỉ để dùng for-each:

```java
String[] tags = {"a", "b"};
for (String tag : tags) {
    System.out.println(tag);
}
```

Đặc biệt với mảng nguyên thủy, chuyển đổi vội vàng sang collection có thể gây boxing hoặc tạo cấu trúc khác với ý định.

## 9. Sửa đổi cấu trúc collection trong khi đang duyệt

Đây là điểm dễ gây lỗi thực tế nhất khi dùng for-each trên `Iterable`.

### 9.1. Thay biến vòng lặp không thay phần tử lưu trong List

```java
List<String> names = new ArrayList<String>(
        Arrays.asList("An", "Bình"));

for (String name : names) {
    name = name.toUpperCase(); // Chỉ thay biến cục bộ
}

System.out.println(names); // [An, Bình]
```

Nếu cần thay thế từng vị trí, dùng API cho phép ghi theo chỉ số của `List` hoặc `ListIterator.set(...)` khi phù hợp. Với một `Set`, không tồn tại chỉ số để thay phần tử như danh sách.

### 9.2. Không tùy ý xóa trực tiếp khỏi ArrayList khi đang dùng for-each

```java
List<String> names = new ArrayList<String>(
        Arrays.asList("An", "Bình", "Chi"));

for (String name : names) {
    if ("An".equals(name)) {
        names.remove(name); // Không an toàn trong vòng lặp này
    }
}
```

Các iterator phổ biến của collection như `ArrayList` có cơ chế phát hiện thay đổi cấu trúc bất ngờ (*fail-fast*) và thường ném `ConcurrentModificationException` ở lần dùng iterator tiếp theo. Không nên dựa vào việc ngoại lệ **chắc chắn** xuất hiện để phát hiện mọi thay đổi: fail-fast là cơ chế phát hiện trên cơ sở nỗ lực tối đa, không phải cơ chế bảo đảm đồng bộ luồng.

**Cách đúng khi cần xóa trong lúc duyệt:** dùng iterator tường minh cùng `Iterator.remove()` nếu iterator hỗ trợ:

```java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if ("An".equals(name)) {
        iterator.remove();
    }
}

System.out.println(names); // [Bình, Chi]
```

`Iterator.remove()` (nếu được hỗ trợ) xóa phần tử cuối cùng do `next()` trả về, đồng thời cho iterator cơ hội cập nhật trạng thái nội bộ của nó. Không phải mọi iterator đều hỗ trợ `remove()`; có thể có `UnsupportedOperationException`.

Với nhiều collection hiện đại, khi chỉ cần xóa theo điều kiện, `removeIf` (Java 8 trở lên) thường thể hiện ý định ngắn gọn:

```java
names.removeIf(name -> name.startsWith("B"));
```

Tính hỗ trợ và khả năng sửa đổi vẫn phụ thuộc vào collection cụ thể. For-each phù hợp nhất khi thân vòng lặp **xử lý phần tử mà không thay đổi cấu trúc nguồn đang được duyệt**.

### 9.3. Iterator có nhiều chiến lược nhất quán khác nhau

Không phải mọi `Iterable` đều sử dụng một iterator fail-fast:

- `ArrayList` thường dùng iterator fail-fast để phát hiện sửa đổi cấu trúc ngoài iterator.
- `CopyOnWriteArrayList` có iterator dựa trên snapshot, nên không phản ánh các cập nhật xảy ra sau khi iterator được tạo.
- `ConcurrentHashMap` cung cấp iterator *weakly consistent*, cho phép duyệt trong môi trường thay đổi đồng thời với ngữ nghĩa nhất quán yếu.

Các chiến lược này là **đặc điểm triển khai/hợp đồng của collection**, không phải tính năng tự động của cú pháp for-each. Khi nhiều luồng cùng truy cập dữ liệu, cần chọn cấu trúc và quy tắc đồng thời phù hợp; chỉ viết for-each không tạo ra thread safety.

## 10. Khi nào nên dùng for-each, khi nào nên dùng vòng lặp khác?

| Nhu cầu | Lựa chọn khuyến nghị | Lý do |
|---|---|---|
| Duyệt và xử lý mọi phần tử của mảng | For-each | Ngắn gọn, theo chỉ số tăng dần một cách ngầm định |
| Duyệt mọi phần tử của `Collection` | For-each | Dựa trên `Iterable`, không cần biết cấu trúc lưu trữ |
| Thay đổi `array[i]` hoặc cần vị trí mảng | `for` có chỉ số | Cần ghi vào vị trí cụ thể |
| Cần chỉ số của `List` có hỗ trợ truy cập ngẫu nhiên hiệu quả | `for` có chỉ số | Chủ động truy cập `get(i)`/`set(i)` |
| Cần duyệt `LinkedList` tuần tự | For-each hoặc iterator | Tránh nhiều lần `get(i)` tốn chi phí |
| Cần xóa phần tử khỏi collection trong khi duyệt | `Iterator` tường minh hoặc `removeIf` khi phù hợp | Thực hiện thao tác thông qua API hỗ trợ |
| Cần kiểm soát chính xác số lần gọi `next()` | `while` cùng `Iterator` | Chủ động tiến iterator |
| Cần pipeline lọc, biến đổi, tổng hợp | Stream API khi phù hợp | Diễn đạt chuỗi thao tác thay vì thao tác trực tiếp từng phần tử |

Các lựa chọn này mang tính thiết kế, không phải quy tắc bắt buộc. Khi thao tác rất đơn giản và không cần chỉ số, for-each thường dễ đọc nhất. Khi cần thay đổi cấu trúc dữ liệu, loại nguồn và hợp đồng iterator quan trọng hơn độ ngắn của cú pháp.

## 11. Ví dụ tổng hợp có thể biên dịch

Tạo tệp `EnhancedForMechanicsDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;

public final class EnhancedForMechanicsDemo {

    static final class IntRange implements Iterable<Integer> {
        private final int start;
        private final int endExclusive;

        IntRange(int start, int endExclusive) {
            if (endExclusive < start) {
                throw new IllegalArgumentException("Khoảng không hợp lệ");
            }
            this.start = start;
            this.endExclusive = endExclusive;
        }

        @Override
        public Iterator<Integer> iterator() {
            return new Iterator<Integer>() {
                private int current = start;

                @Override
                public boolean hasNext() {
                    return current < endExclusive;
                }

                @Override
                public Integer next() {
                    if (!hasNext()) {
                        throw new NoSuchElementException();
                    }
                    return Integer.valueOf(current++);
                }

                @Override
                public void remove() {
                    throw new UnsupportedOperationException(
                            "Không thể xóa phần tử khỏi IntRange");
                }
            };
        }
    }

    public static void main(String[] args) {
        // Nhánh mảng: duyệt ngầm qua chỉ số.
        int[] values = {1, 2, 3};
        for (int value : values) {
            value *= 10; // Chỉ thay bản sao biến cục bộ.
        }
        System.out.println("after local assignment = "
                + Arrays.toString(values));

        for (int i = 0; i < values.length; i++) {
            values[i] *= 10; // Ghi trực tiếp vào mảng.
        }
        System.out.println("after indexed update = "
                + Arrays.toString(values));

        // Nhánh Iterable: duyệt qua iterator().
        List<String> names = new ArrayList<String>(
                Arrays.asList("An", "Bình", "Chi"));

        for (String name : names) {
            System.out.println("name = " + name);
        }

        // Iterable do ứng dụng tự triển khai.
        for (int number : new IntRange(3, 6)) {
            System.out.println("range = " + number);
        }

        // Khi xóa trong lúc duyệt, điều khiển iterator trực tiếp.
        Iterator<String> iterator = names.iterator();
        while (iterator.hasNext()) {
            String name = iterator.next();
            if ("Bình".equals(name)) {
                iterator.remove();
            }
        }
        System.out.println("remaining = " + names);

        // Map cần một collection view.
        Map<String, Integer> stock = new LinkedHashMap<String, Integer>();
        stock.put("pen", 3);
        stock.put("notebook", 5);

        for (Map.Entry<String, Integer> entry : stock.entrySet()) {
            System.out.println(entry.getKey() + " = " + entry.getValue());
        }
    }
}
```

Kết quả dự kiến:

```text
after local assignment = [1, 2, 3]
after indexed update = [10, 20, 30]
name = An
name = Bình
name = Chi
range = 3
range = 4
range = 5
remaining = [An, Chi]
pen = 3
notebook = 5
```

Ví dụ sử dụng các cơ chế `Iterable`, `Iterator`, generics, enhanced `for` và autoboxing có từ Java 5, đồng thời phù hợp để chạy trên các JDK hiện đại. `IntRange` trả iterator mới mỗi lần; mảng được cập nhật theo chỉ số; danh sách được xóa qua chính iterator; `Map` được duyệt thông qua `entrySet()`.

## 12. Các tình huống cần chú ý

### 12.1. Nguồn `null` gây NullPointerException

```java
int[] numbers = null;

// for (int n : numbers) { } // NullPointerException

Iterable<String> words = null;

// for (String word : words) { } // NullPointerException
```

Với mảng, lỗi phát sinh khi cần truy cập độ dài hoặc phần tử của mảng `null`; với `Iterable`, lỗi phát sinh khi cần gọi `iterator()` trên tham chiếu `null`. Đây là hai vị trí khác nhau nhưng đều không thể bắt đầu duyệt. Nếu nguồn có thể `null`, xử lý theo hợp đồng ứng dụng trước vòng lặp.

### 12.2. Phần tử `null` khác với nguồn `null`

```java
String[] words = {"Java", null, "JVM"};

for (String word : words) {
    if (word != null) {
        System.out.println(word.toUpperCase());
    }
}
```

Mảng là đối tượng hợp lệ dù chứa phần tử `null`. Collection cũng có thể chứa phần tử `null` nếu triển khai cho phép; cần xử lý chúng khi dùng phương thức hoặc unboxing.

### 12.3. Thứ tự trên Iterable do nguồn quyết định

```java
Set<String> set = new HashSet<String>();
set.add("B");
set.add("A");

for (String value : set) {
    System.out.println(value);
}
```

Không được giả định `HashSet` cho kết quả đúng thứ tự đã thêm. Nếu ứng dụng cần thứ tự ổn định, hãy dùng collection có hợp đồng thứ tự phù hợp, chẳng hạn `LinkedHashSet` theo thứ tự chèn hoặc `TreeSet` theo thứ tự sắp xếp.

### 12.4. `break` và `continue` hoạt động bình thường

```java
for (int number : new int[]{1, 2, 3, 4}) {
    if (number == 2) {
        continue;
    }
    if (number == 4) {
        break;
    }
    System.out.println(number);
}
```

Kết quả:

```text
1
3
```

Không cần tự gọi `hasNext()` hoặc cập nhật chỉ số để `break` và `continue` hoạt động. Tuy nhiên, for-each không cho truy cập trực tiếp đối tượng iterator ngầm để gọi `remove()`.

## 13. Bài tập thực hành

### Bài 1 — Viết lại vòng lặp mảng

Cho mã:

```java
int[] temperatures = {24, 27, 29};

for (int temperature : temperatures) {
    System.out.println(temperature);
}
```

Hãy viết vòng lặp `for` thông thường có chỉ số tương đương, bảo đảm biểu thức nguồn chỉ cần đánh giá một lần. Giải thích vì sao không cần `Iterator`.

**Gợi ý:**

```java
int[] captured = temperatures;
for (int i = 0; i < captured.length; i++) {
    int temperature = captured[i];
    System.out.println(temperature);
}
```

### Bài 2 — Dự đoán thay đổi của mảng

```java
int[] values = {5, 6, 7};

for (int x : values) {
    x += 100;
}

System.out.println(Arrays.toString(values));
```

Kết quả là gì? Hãy sửa chương trình để các phần tử thật sự tăng 100.

**Đáp án:** Vẫn là `[5, 6, 7]`, vì `x` chỉ là biến cục bộ. Dùng `for (int i = 0; i < values.length; i++) values[i] += 100;` để cập nhật mảng.

### Bài 3 — Tự viết Iterable cho dãy chẵn

Viết `EvenRange implements Iterable<Integer>` cho các số chẵn từ 2 đến 10. Giao diện dùng như sau:

```java
for (int even : new EvenRange()) {
    System.out.println(even);
}
```

Đảm bảo:

- `iterator()` trả iterator mới để có thể duyệt lại.
- `hasNext()` ngừng đúng lúc.
- `next()` ném `NoSuchElementException` khi đã kết thúc.

**Gợi ý:** Bắt đầu từ `current = 2`, tăng `current += 2` sau mỗi `next()`.

### Bài 4 — Sửa lỗi khi xóa phần tử

Đoạn sau có vấn đề gì?

```java
List<Integer> ids = new ArrayList<Integer>(
        Arrays.asList(1, 2, 3, 4));

for (Integer id : ids) {
    if (id % 2 == 0) {
        ids.remove(id);
    }
}
```

**Đáp án:** Thay đổi cấu trúc `ArrayList` trực tiếp trong lúc iterator của for-each đang duyệt. Hãy dùng `Iterator<Integer>` cùng `iterator.remove()` khi gặp số chẵn, hoặc `removeIf` trên Java 8 trở lên nếu collection hỗ trợ.

### Bài 5 — Chọn nhánh duyệt

Xác định cách Java xử lý mỗi dòng:

```java
int[] a = {1, 2};
List<Integer> b = Arrays.asList(1, 2);

for (int x : a) { }
for (int x : b) { }
```

**Đáp án:** Với `a`, Java dùng mảng và chỉ số ngầm. Với `b`, Java dùng `Iterator<Integer>` do `List` cung cấp và unbox từng `Integer` sang `int` khi gán cho biến `x`.

## 14. Những điều cần ghi nhớ

- Enhanced `for` từ Java 5 hỗ trợ **hai loại nguồn**: mảng và `Iterable`. Hai nguồn có cú pháp tương tự nhưng cơ chế thực thi khác nhau.
- **Mảng** được duyệt qua tham chiếu mảng và chỉ số ngầm. **`Iterable`** được duyệt qua `iterator()`, `hasNext()` và `next()`.
- Biểu thức nguồn chỉ được đánh giá **một lần** khi bắt đầu vòng lặp. Gán lại biến phần tử không thay phần tử lưu trữ; muốn thay theo vị trí, dùng API thích hợp.
- `Iterator` không tự động là `Iterable`; `Map` cũng không phải `Iterable`. Khi duyệt `Map`, chọn `entrySet()`, `keySet()` hoặc `values()`.
- Không sửa đổi cấu trúc collection một cách tùy ý trong for-each. Nếu phải xóa trong lúc duyệt, dùng iterator tường minh với `remove()` khi được hỗ trợ, hoặc API collection phù hợp.
- Thứ tự duyệt, khả năng sửa đổi và hành vi khi nhiều luồng cùng truy cập phụ thuộc **hợp đồng của nguồn**, không do for-each tự đảm bảo.
- Tất cả quy tắc cơ bản này tiếp tục áp dụng trong Java hiện đại, dù Java đã bổ sung Stream, lambda, `var` và nhiều API collection tiện ích về sau.

### Tài liệu tham khảo

- [Java Language Specification — The Enhanced `for` Statement (mục 14.14.2)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.14.2).
- [Java API — `Iterable<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Iterable.html) và [`Iterator<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html).
- [Java API — `Collection<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html), [`ArrayList<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayList.html), [`LinkedHashMap<K, V>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashMap.html).
