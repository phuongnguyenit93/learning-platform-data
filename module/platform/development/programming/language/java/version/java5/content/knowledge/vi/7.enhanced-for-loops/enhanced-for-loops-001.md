# Cú pháp for-each cho mảng và Iterable

## 1. For-each là gì và được dùng khi nào?

**Vòng lặp for-each**, còn gọi là *enhanced for statement*, được bổ sung trong **Java 5** để duyệt tuần tự các phần tử của **mảng** hoặc đối tượng triển khai giao diện **`Iterable`**. Đây vẫn là cú pháp nền tảng trong Java hiện đại, dùng nhiều với `List`, `Set`, các collection khác và mảng kiểu nguyên thủy.

Giả sử cần tính tổng của một mảng số:

```java
int[] scores = {8, 9, 10};
int sum = 0;

for (int score : scores) {
    sum += score;
}

System.out.println(sum); // 27
```

Ở đây, vòng lặp nói rõ **điều cần làm với mỗi phần tử** mà không phải tự quản lý biến chỉ số. Cách viết này giúp giảm các lỗi như sai điều kiện dừng hay truy cập nhầm vị trí trong mảng.

For-each phù hợp khi thuật toán chỉ cần lấy lần lượt các phần tử. Nếu cần truy cập **chỉ số**, duyệt theo thứ tự ngược, thao tác trực tiếp với vị trí trong mảng hoặc xóa phần tử thông qua iterator, cần cân nhắc cách duyệt khác.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết đúng cú pháp for-each cho mảng và `Iterable<T>`, kể cả mảng nguyên thủy.
2. Giải thích vì sao `List`/`Set` dùng được nhưng một `Iterator` riêng lẻ hoặc `Map` không thể đặt trực tiếp sau dấu `:`.
3. Hiểu cách for-each duyệt mảng và gọi `iterator()` khi duyệt `Iterable`.
4. Phân biệt **gán lại biến vòng lặp** với **thay đổi phần tử trong mảng hoặc collection**.
5. Dùng `break`, `continue`, vòng lặp lồng nhau và xử lý `null` đúng cách.
6. Nhận biết nguy cơ thay đổi cấu trúc collection khi đang duyệt và lựa chọn API thích hợp.

## 2. Cú pháp tổng quát và điều kiện biên dịch

Hình thức của enhanced for:

```java
for (KiểuPhầnTử biếnPhầnTử : biểuThứcMảngHoặcIterable) {
    // Xử lý biếnPhầnTử
}
```

Chú ý ba thành phần:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `KiểuPhầnTử` | Kiểu có thể nhận phần tử được duyệt | `int`, `String`, `User`, `Map.Entry<String, Integer>` |
| `biếnPhầnTử` | Biến cục bộ đại diện cho phần tử ở lượt hiện tại | `number`, `name`, `entry` |
| `biểuThứcMảngHoặcIterable` | Biểu thức tạo ra mảng hoặc đối tượng có kiểu triển khai `Iterable` | `numbers`, `names`, `map.entrySet()` |

Một chương trình có thể dùng cú pháp giống nhau với hai nhóm nguồn khác nhau:

```java
int[] numbers = {1, 2, 3};
for (int n : numbers) {
    System.out.println(n);
}

java.util.List<String> names = java.util.List.of("An", "Bình");
for (String name : names) {
    System.out.println(name);
}
```

Ở **thời điểm biên dịch**, biểu thức sau dấu `:` phải có kiểu mảng hoặc kiểu con của `java.lang.Iterable`. Chỉ vì một đối tượng “có nhiều phần tử” không có nghĩa nó tự động phù hợp với enhanced for.

Ví dụ không hợp lệ:

```java
// int count = 5;
// for (int x : count) { } // int không phải mảng hoặc Iterable

// java.util.Iterator<String> iterator = names.iterator();
// for (String name : iterator) { } // Iterator không phải Iterable
```

**`Iterable<T>` khác `Iterator<T>`:** `Iterable` cung cấp một cách tạo iterator qua `iterator()`, còn `Iterator` thực hiện việc lấy từng phần tử. Java for-each nhận đối tượng `Iterable`, không nhận trực tiếp một `Iterator`.

### Về dấu `:`

Trong vòng lặp for-each, `:` có thể đọc nôm na là “trong”:

```java
for (String name : names) {
    System.out.println(name);
}
```

Không nhầm `:` với dấu `;` của vòng `for` truyền thống:

```java
for (int i = 0; i < names.size(); i++) {
    System.out.println(names.get(i));
}
```

Hai cách có thể duyệt cùng một danh sách, nhưng cơ chế hoạt động và những thao tác có thể thực hiện thuận tiện không hoàn toàn giống nhau.

## 3. Duyệt mảng: cả kiểu nguyên thủy và kiểu tham chiếu

Mảng là nhóm đầu vào đầu tiên được Java for-each hỗ trợ. Mảng **không cần triển khai `Iterable`**; trình biên dịch xử lý mảng theo quy tắc riêng.

### 3.1. Mảng kiểu nguyên thủy

```java
int[] temperatures = {28, 30, 31, 29};

int highest = Integer.MIN_VALUE;
for (int temperature : temperatures) {
    if (temperature > highest) {
        highest = temperature;
    }
}

System.out.println(highest); // 31
```

Cũng có thể duyệt `long[]`, `double[]`, `boolean[]`, `char[]` và các mảng nguyên thủy khác:

```java
double[] prices = {12.5, 19.0, 7.25};
double total = 0;
for (double price : prices) {
    total += price;
}

char[] letters = {'J', 'a', 'v', 'a'};
for (char letter : letters) {
    System.out.print(letter);
}
// In ra Java
```

Việc duyệt `int[]` bằng `for (int n : array)` không đòi hỏi phải đóng gói mỗi phần tử thành `Integer`. Lưu ý rằng những phép toán ở thân vòng lặp vẫn có thể cần xử lý riêng về tràn số hoặc sai số dấu phẩy động, tùy nghiệp vụ.

### 3.2. Mảng kiểu tham chiếu

```java
String[] cities = {"Hà Nội", "Đà Nẵng", "TP. Hồ Chí Minh"};

for (String city : cities) {
    System.out.println(city.toUpperCase());
}
```

Nếu mảng chứa phần tử `null`, biến vòng lặp ở lượt tương ứng cũng nhận `null`:

```java
String[] names = {"An", null, "Chi"};

for (String name : names) {
    if (name != null) {
        System.out.println(name.length());
    }
}
```

**Phần tử `null` khác với mảng `null`.** Mảng có thể tồn tại và chứa một số phần tử `null`; nếu chính biểu thức mảng là `null` thì for-each không thể duyệt và sẽ ném `NullPointerException` khi đánh giá vòng lặp.

### 3.3. Mảng rỗng

```java
int[] empty = {};
int count = 0;

for (int ignored : empty) {
    count++;
}

System.out.println(count); // 0
```

Mảng rỗng có độ dài bằng 0, nên thân vòng lặp không thực thi lần nào. Không cần thêm điều kiện kiểm tra riêng chỉ vì mảng rỗng.

## 4. Duyệt `Iterable<T>`: List, Set và các collection

Nhóm đầu vào thứ hai của for-each là các đối tượng có kiểu triển khai `Iterable<T>`. `java.util.Collection<E>` mở rộng `Iterable<E>`, vì vậy những collection chuẩn như `List` và `Set` có thể dùng trực tiếp.

```java
import java.util.List;
import java.util.Set;

List<String> languages = List.of("Java", "Kotlin", "Scala");
for (String language : languages) {
    System.out.println(language);
}

Set<Integer> uniqueIds = Set.of(10, 20, 30);
for (Integer id : uniqueIds) {
    System.out.println(id);
}
```

Với `List`, trình tự duyệt thông thường tuân theo thứ tự phần tử của danh sách. Với `Set`, **không được giả định thứ tự duyệt** nếu loại set đó không cam kết thứ tự. Chẳng hạn `HashSet` không bảo đảm thứ tự lặp cụ thể, còn `LinkedHashSet` giữ thứ tự chèn và `TreeSet` duyệt theo thứ tự sắp xếp của nó.

Trong ví dụ `Set.of(...)`, các phần tử là duy nhất, nhưng API này không cam kết thứ tự lặp; đừng viết kiểm tra hoặc logic nghiệp vụ phụ thuộc vào thứ tự in ra.

### 4.1. Generics giúp biến vòng lặp an toàn kiểu

```java
List<Integer> scores = List.of(7, 8, 9);

for (Integer score : scores) {
    System.out.println(score + 1);
}
```

Trình biên dịch biết `scores` là `Iterable<Integer>`, nên một phần tử đọc từ iterator được dùng với kiểu `Integer`, và khi tính `score + 1` Java tự unboxing sang `int`.

Nếu viết:

```java
// for (String score : scores) { } // Lỗi biên dịch
```

thì chương trình không thỏa hợp đồng kiểu: `Integer` không thể gán trực tiếp cho `String`.

### 4.2. Duyệt nguồn chỉ có interface `Iterable<T>`

Một API chỉ cần khả năng duyệt lần lượt có thể khai báo tham số `Iterable<T>` thay vì yêu cầu `List<T>`:

```java
static int totalLength(Iterable<String> values) {
    int result = 0;
    for (String value : values) {
        result += value.length();
    }
    return result;
}

int length = totalLength(List.of("An", "Bình")); // 2 + 4 = 6
```

Chọn `Iterable` giúp hợp đồng tập trung vào khả năng cần dùng: **duyệt phần tử**. Phương thức không cần truy cập chỉ số hay chỉnh sửa collection. Nếu chỉ cần đọc từng chuỗi, có thể tăng tính linh hoạt bằng:

```java
static void printAll(Iterable<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

Wildcard `?` biểu đạt rằng phương thức không yêu cầu một kiểu phần tử cụ thể. Đây là ứng dụng tự nhiên của generics và for-each trong Java hiện đại.

## 5. Cơ chế thực thi: mảng và Iterable có cách duyệt khác nhau

Hai biểu thức đều sử dụng cú pháp `for (T item : source)`, nhưng biên dịch theo những quy tắc khác nhau.

### 5.1. Với mảng: tương đương một vòng lặp theo chỉ số

```java
String[] names = {"An", "Bình"};

for (String name : names) {
    System.out.println(name);
}
```

Có thể hiểu về mặt hành vi như:

```java
String[] array = names;
for (int i = 0; i < array.length; i++) {
    String name = array[i];
    System.out.println(name);
}
```

Đây là **mô hình minh họa**, không yêu cầu trình biên dịch sinh đúng từng dòng Java này. Điểm quan trọng là nguồn mảng được đánh giá một lần để phục vụ vòng lặp; sau đó các phần tử được lấy theo chỉ số tăng dần từ 0 tới `length - 1`.

Nếu biểu thức nguồn có tác dụng phụ, nó không được gọi lại ở mỗi lượt:

```java
static int[] generateNumbers() {
    System.out.println("Tạo mảng");
    return new int[] {1, 2, 3};
}

for (int number : generateNumbers()) {
    System.out.println(number);
}
// "Tạo mảng" chỉ được in một lần
```

### 5.2. Với Iterable: tạo iterator rồi gọi `hasNext()`/`next()`

```java
List<String> names = List.of("An", "Bình");

for (String name : names) {
    System.out.println(name);
}
```

Có thể hình dung tương đương:

```java
java.util.Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
```

Với một `Iterable`, Java lấy iterator từ `iterator()` rồi lặp đến khi `hasNext()` trả `false`. Điều này giải thích vì sao bản thân `Iterator` không được chấp nhận trực tiếp trong cú pháp for-each: nó chưa phải một `Iterable`.

Sự tương đương trên minh họa cách duyệt tuần tự; các chi tiết như kiểu generic, biến sinh bởi trình biên dịch và giới hạn phạm vi biến được Java xử lý theo quy tắc ngôn ngữ.

### 5.3. Sự khác biệt đáng nhớ

| Vấn đề | For-each trên mảng | For-each trên Iterable |
| --- | --- | --- |
| Cấu trúc nguồn | Kiểu mảng, ví dụ `int[]` hoặc `String[]` | Đối tượng có kiểu triển khai `Iterable<T>` |
| Cách lấy phần tử | Theo chỉ số phần tử mảng | Qua `Iterator.next()` |
| Thứ tự | Từ chỉ số 0 tăng dần | Do implementation `iterator()` quyết định |
| Cần triển khai `Iterable`? | Không | Có |
| Có thể dùng trên dữ liệu rỗng? | Có | Có nếu implementation iterator đúng |
| Xử lý nguồn `null` | `NullPointerException` | `NullPointerException` |

## 6. Tự triển khai Iterable để dùng cú pháp for-each

Một lớp tự định nghĩa cũng có thể xuất hiện sau dấu `:` nếu triển khai `Iterable<T>` và trả về iterator thích hợp.

Ví dụ một dãy số nguyên từ `startInclusive` đến `endExclusive`, không cần lưu sẵn toàn bộ phần tử:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class IntRange implements Iterable<Integer> {
    private final int startInclusive;
    private final int endExclusive;

    IntRange(int startInclusive, int endExclusive) {
        if (startInclusive > endExclusive) {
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
                return current++;
            }
        };
    }
}
```

Sử dụng như các collection chuẩn:

```java
for (int n : new IntRange(2, 5)) {
    System.out.println(n);
}
// 2
// 3
// 4
```

Ví dụ này cố ý có giới hạn nhỏ để minh họa cơ chế. Trong quá trình lấy giá trị, `Integer` được boxing khi `next()` trả về và tự unboxing khi gán cho `int n`. Nếu xử lý số lượng lớn và nhạy cảm hiệu năng, các API chuyên kiểu nguyên thủy như `IntStream.range(2, 5)` có thể phù hợp hơn.

Một implementation `Iterable` tốt cần tuân thủ hợp đồng `Iterator`: `hasNext()` cho biết có phần tử tiếp theo không; `next()` trả về phần tử hoặc ném `NoSuchElementException` khi đã hết. Mỗi lần gọi `iterator()` trong ví dụ trả về iterator mới, do đó có thể duyệt lại dãy số.

Không nên mặc định mọi implementation `Iterable` đều có khả năng lặp lại: một số nguồn là *one-shot* hoặc phụ thuộc tài nguyên/luồng dữ liệu bên ngoài. Khả năng duyệt nhiều lần là hợp đồng cụ thể của từng implementation, không được chính giao diện bảo đảm tuyệt đối.

## 7. Vòng lặp lồng nhau và mảng nhiều chiều

Trong Java, một mảng hai chiều thường là **mảng chứa các mảng**. Với `int[][]`, mỗi phần tử của mảng ngoài có kiểu `int[]`; vì vậy cần hai vòng for-each nếu muốn duyệt từng số:

```java
int[][] matrix = {
    {1, 2, 3},
    {4, 5},
    {6}
};

for (int[] row : matrix) {
    for (int value : row) {
        System.out.print(value + " ");
    }
    System.out.println();
}
// 1 2 3
// 4 5
// 6
```

Các hàng có thể dài ngắn khác nhau; không cần giả định đây là ma trận chữ nhật. Mảng ngoài cũng có thể chứa một hàng `null`, trong trường hợp đó vòng lặp bên trong sẽ ném `NullPointerException`. Nếu dữ liệu cho phép hàng rỗng hoặc `null`, cần kiểm tra:

```java
for (int[] row : matrix) {
    if (row == null) {
        continue;
    }
    for (int value : row) {
        System.out.println(value);
    }
}
```

For-each giúp tập trung vào nội dung từng hàng và từng phần tử. Nếu cần biết tọa độ hàng/cột để thay đổi giá trị `matrix[i][j]` hoặc in chỉ số, vòng `for` thông thường sẽ dễ hiểu hơn.

## 8. Duyệt Map: dùng `entrySet()`, `keySet()` hoặc `values()`

`Map<K, V>` **không triển khai `Iterable`**, nên không thể viết:

```java
java.util.Map<String, Integer> stock = java.util.Map.of(
        "book", 4,
        "pen", 10
);

// for (var entry : stock) { } // Không biên dịch: Map không phải Iterable
```

Để duyệt mỗi cặp khóa–giá trị, dùng `entrySet()`:

```java
for (java.util.Map.Entry<String, Integer> entry : stock.entrySet()) {
    System.out.println(entry.getKey() + " = " + entry.getValue());
}
```

Để chỉ duyệt khóa hoặc giá trị:

```java
for (String key : stock.keySet()) {
    System.out.println(key);
}

for (Integer quantity : stock.values()) {
    System.out.println(quantity);
}
```

**Khi cần cả khóa và giá trị, ưu tiên `entrySet()`** để truy cập trực tiếp cặp dữ liệu đang được duyệt. Không cần lặp `keySet()` rồi gọi `get(key)` ở mỗi lượt nếu đã có `entrySet()`.

Thứ tự duyệt phụ thuộc loại `Map`. `HashMap` không bảo đảm thứ tự; `LinkedHashMap` giữ thứ tự theo hợp đồng của nó; `TreeMap` duyệt theo thứ tự khóa. `Map.of(...)` (Java 9+) cũng không hứa thứ tự duyệt cụ thể.

## 9. `break`, `continue`, `return` và phạm vi biến

For-each là câu lệnh vòng lặp thông thường của Java nên hỗ trợ các cấu trúc điều khiển:

### 9.1. `continue` bỏ qua lượt hiện tại

```java
int[] values = {-1, 0, 3, 5};

for (int value : values) {
    if (value <= 0) {
        continue;
    }
    System.out.println(value);
}
// 3
// 5
```

### 9.2. `break` dừng vòng lặp đang bao quanh

```java
String[] names = {"An", "Bình", "Chi"};

for (String name : names) {
    if (name.equals("Bình")) {
        System.out.println("Đã tìm thấy");
        break;
    }
}
```

### 9.3. `return` kết thúc phương thức đang thực thi

```java
static boolean containsNegative(int[] values) {
    for (int value : values) {
        if (value < 0) {
            return true;
        }
    }
    return false;
}
```

Với vòng lặp lồng nhau, một `break` thông thường chỉ thoát vòng lặp gần nhất. Java có `break` với nhãn khi cần thoát một vòng ngoài, tuy nhiên nên ưu tiên cấu trúc dễ đọc như tách thành phương thức và `return` nếu phù hợp.

Biến phần tử được khai báo ở đầu vòng lặp chỉ tồn tại trong phạm vi câu lệnh vòng lặp và được gán giá trị cho từng lượt. Không thể dùng biến đó sau khi vòng lặp kết thúc:

```java
for (String name : names) {
    System.out.println(name);
}
// System.out.println(name); // Lỗi: name nằm ngoài phạm vi
```

## 10. Gán lại biến vòng lặp không thay đổi phần tử nguồn

Đây là một trong những điểm dễ nhầm nhất của enhanced for. Với mảng nguyên thủy:

```java
int[] numbers = {1, 2, 3};

for (int number : numbers) {
    number *= 10;
}

System.out.println(java.util.Arrays.toString(numbers));
// [1, 2, 3]
```

Biến `number` nhận **giá trị phần tử** ở lượt hiện tại. Phép gán `number *= 10` chỉ thay đổi biến cục bộ, không ghi ngược lại ô mảng.

Nếu cần sửa trực tiếp các phần tử theo vị trí, dùng vòng `for` có chỉ số:

```java
for (int i = 0; i < numbers.length; i++) {
    numbers[i] *= 10;
}

System.out.println(java.util.Arrays.toString(numbers));
// [10, 20, 30]
```

Với mảng tham chiếu cũng tương tự: gán lại **tham chiếu cục bộ** không thay đổi tham chiếu đang lưu trong mảng.

```java
String[] labels = {"a", "b"};

for (String label : labels) {
    label = label.toUpperCase();
}

System.out.println(java.util.Arrays.toString(labels));
// [a, b]
```

Muốn thay thế các chuỗi, sử dụng `labels[i] = labels[i].toUpperCase()` trong vòng `for` có chỉ số.

### Phân biệt với sửa trạng thái đối tượng được tham chiếu

Nếu phần tử là **đối tượng có thể thay đổi trạng thái**, biến vòng lặp và collection đang trỏ tới **cùng một đối tượng**, nên lời gọi thay đổi trạng thái có thể quan sát được qua collection:

```java
final class Counter {
    int value;
    Counter(int value) { this.value = value; }
}

java.util.List<Counter> counters =
        new java.util.ArrayList<>(java.util.List.of(new Counter(1)));

for (Counter counter : counters) {
    counter.value += 5; // Thay đổi trạng thái của cùng đối tượng
}

System.out.println(counters.get(0).value); // 6
```

Khác biệt này xuất phát từ ngữ nghĩa **biến cục bộ nhận bản sao của giá trị**: với kiểu nguyên thủy là bản sao giá trị số; với kiểu tham chiếu là bản sao của tham chiếu đến đối tượng. Dù theo cách nào, gán lại biến vòng lặp không tự cập nhật một vị trí trong mảng hoặc collection.

## 11. Thay đổi cấu trúc collection trong lúc duyệt: điểm cần thận trọng

Với nhiều collection thông dụng, việc **thêm hoặc xóa phần tử trực tiếp từ collection** trong lúc đang duyệt bằng iterator có thể khiến iterator phát hiện thay đổi cấu trúc và ném `ConcurrentModificationException`. Đây không phải cơ chế khóa hay bảo đảm phát hiện mọi tình huống; nhiều iterator được mô tả là *fail-fast theo khả năng tốt nhất*.

Ví dụ nên tránh:

```java
java.util.List<String> names =
        new java.util.ArrayList<>(java.util.List.of("An", "Bình", "Chi"));

// Không nên sửa cấu trúc trực tiếp trong enhanced for:
// for (String name : names) {
//     if (name.equals("Bình")) {
//         names.remove(name);
//     }
// }
```

Tùy loại collection, vị trí thay đổi và trạng thái iterator, lỗi có thể xuất hiện; **không dựa vào việc nó nhất định ném ngoại lệ** để kiểm chứng mã đúng.

### 11.1. Khi muốn xóa theo điều kiện: `removeIf`

Từ Java 8, `Collection.removeIf` là API phù hợp để xóa theo điều kiện trên collection có hỗ trợ thao tác này:

```java
java.util.List<String> names =
        new java.util.ArrayList<>(java.util.List.of("An", "Bình", "Chi"));

names.removeIf(name -> name.startsWith("B"));
System.out.println(names); // [An, Chi]
```

Với collection không hỗ trợ sửa đổi, ví dụ kết quả trực tiếp của `List.of(...)`, thao tác xóa sẽ ném `UnsupportedOperationException`. Khi cần xóa, hãy dùng một collection có thể thay đổi hoặc tạo bản sao trước.

### 11.2. Khi cần điều khiển thao tác xóa: dùng Iterator trực tiếp

```java
java.util.List<Integer> numbers =
        new java.util.ArrayList<>(java.util.List.of(1, 2, 3, 4));

java.util.Iterator<Integer> iterator = numbers.iterator();
while (iterator.hasNext()) {
    if (iterator.next() % 2 == 0) {
        iterator.remove();
    }
}

System.out.println(numbers); // [1, 3]
```

Ở đây `iterator.remove()` là thao tác xóa qua **chính iterator đang duyệt**. Không phải mọi iterator đều hỗ trợ `remove()`; nếu không hỗ trợ, phương thức có thể ném `UnsupportedOperationException`. Lựa chọn tùy hợp đồng collection và iterator cụ thể.

**For-each không cho bạn truy cập trực tiếp iterator mà trình biên dịch tạo ra**, vì vậy nếu cần gọi `remove()` của iterator hoặc điều khiển quá trình duyệt theo trạng thái cụ thể, hãy viết vòng `while` với iterator rõ ràng.

### 11.3. Không đánh đồng mọi implementation collection

Một số collection dành cho lập trình đồng thời có cơ chế iterator khác, ví dụ *weakly consistent* hoặc snapshot. Vì vậy không thể khẳng định rằng mọi thay đổi cấu trúc trong lúc for-each đều gây ngoại lệ. Cần đọc hợp đồng của collection cụ thể và sử dụng API thread-safe phù hợp nếu nhiều luồng cùng truy cập.

## 12. Vấn đề null, unboxing, thứ tự và hiệu năng

### 12.1. Đối tượng nguồn null

```java
java.util.List<String> names = null;

// for (String name : names) { } // Ném NullPointerException
```

Nếu API cho phép nguồn vắng mặt, hãy xử lý rõ ràng, ví dụ kiểm tra `names != null` hoặc trả về collection rỗng theo hợp đồng. Không nên âm thầm coi `null` và collection rỗng là cùng một ý nghĩa khi nghiệp vụ cần phân biệt chúng.

### 12.2. Unboxing giá trị null

```java
java.util.List<Integer> values = new java.util.ArrayList<>();
values.add(10);
values.add(null);

// for (int value : values) {
//     System.out.println(value); // Có thể NPE tại phần tử null
// }
```

Biến `int value` yêu cầu Java tự unboxing phần tử kiểu `Integer`. Nếu phần tử `null`, thao tác unboxing ném `NullPointerException`. Khi dữ liệu có thể chứa `null`, duyệt bằng `Integer` và xử lý giá trị thiếu:

```java
for (Integer value : values) {
    if (value == null) {
        continue;
    }
    System.out.println(value);
}
```

### 12.3. Không mặc định thứ tự của Set/Map

Enhanced for chỉ lặp theo thứ tự mà nguồn cung cấp. Nó không tự sắp xếp danh sách, tập hợp hay map. Nếu bài toán cần thứ tự xác định, chọn cấu trúc có thứ tự theo hợp đồng hoặc sắp xếp bản sao dữ liệu bằng API phù hợp.

### 12.4. Chi phí duyệt phụ thuộc cấu trúc

For-each trên mảng thường tương đương một vòng truy cập chỉ số. Với `Iterable`, chi phí phụ thuộc triển khai `iterator()` và `next()`. Không nên giả định mọi `Iterable` đều có thể truy cập ngẫu nhiên hay có số phần tử hữu hạn.

Với danh sách liên kết, for-each thường dễ hiểu và có thể tránh một cách duyệt chỉ số kém hiệu quả (chẳng hạn liên tục gọi `get(i)` trên `LinkedList`). Với mảng số nguyên lớn, for-each giúp đọc mã rõ ràng mà không buộc phải boxing phần tử. Muốn tối ưu, cần đo trên dữ liệu và JVM thực tế; việc đổi từ vòng `for` sang for-each **không tự bảo đảm** cải thiện hiệu năng.

## 13. Khác gì với phương thức `forEach(Consumer)` từ Java 8?

Trong Java hiện đại, ta còn gặp lời gọi:

```java
java.util.List<String> names = java.util.List.of("An", "Bình");

names.forEach(name -> System.out.println(name));
```

Đây là **phương thức** `Iterable.forEach(Consumer<? super T>)` được bổ sung trong Java 8, khác với **cú pháp ngôn ngữ**:

```java
for (String name : names) {
    System.out.println(name);
}
```

| Tiêu chí | Câu lệnh `for (T x : source)` | Phương thức `source.forEach(action)` |
| --- | --- | --- |
| Có từ phiên bản nào? | Java 5 | `Iterable.forEach` từ Java 8 |
| Đầu vào | Mảng hoặc `Iterable` | Đối tượng có phương thức `forEach` tương ứng |
| Viết thân xử lý | Khối lệnh trong vòng lặp | `Consumer` / lambda / method reference |
| `break` hoặc `continue` trực tiếp? | Có | Không áp dụng trực tiếp như vòng lặp |
| `return` trong thân xử lý | Trả về từ phương thức bao quanh | `return` trong lambda chỉ kết thúc lần gọi lambda đó |
| Dùng trực tiếp với `int[]` | Có | Mảng không có phương thức instance `forEach` |

Ví dụ tìm phần tử đầu tiên thỏa điều kiện có thể dùng `break`:

```java
String found = null;
for (String name : names) {
    if (name.startsWith("B")) {
        found = name;
        break;
    }
}
```

Với `forEach` nhận lambda, không thể viết một câu lệnh `break` để thoát khỏi toàn bộ quá trình duyệt:

```java
// names.forEach(name -> {
//     if (name.startsWith("B")) break; // Không biên dịch
// });
```

Đừng nhầm `Iterable.forEach` với `Stream.forEach`. Stream là API xử lý dữ liệu theo chuỗi phép toán và có ngữ nghĩa riêng, đặc biệt khi chạy song song; `Stream` cũng **không** trực tiếp là `Iterable` để dùng cú pháp enhanced for. Chỉ chọn stream khi các phép biến đổi hoặc tổng hợp thực sự làm mã rõ hơn.

## 14. Khi nào nên dùng for-each, khi nào nên dùng vòng lặp khác?

| Yêu cầu | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Đọc tuần tự mọi phần tử mảng/collection | Enhanced for | Ngắn gọn, tránh quản lý chỉ số thủ công. |
| Tìm phần tử đầu tiên rồi dừng | Enhanced for + `break` hoặc `return` | Cho phép kết thúc sớm rõ ràng. |
| Cần sửa trực tiếp `array[i]` | `for` theo chỉ số | Có vị trí để ghi lại vào mảng. |
| Cần sử dụng chỉ số, bước nhảy hoặc duyệt ngược | `for` theo chỉ số, hoặc iterator thích hợp | Kiểm soát thứ tự và vị trí. |
| Xóa phần tử collection theo điều kiện | `removeIf` hoặc `Iterator.remove()` | Phù hợp với hợp đồng chỉnh sửa khi duyệt. |
| Duyệt Map và cần khóa lẫn giá trị | Enhanced for trên `entrySet()` | Có trực tiếp cặp khóa–giá trị. |
| Cần xử lý dữ liệu qua chuỗi phép toán | Stream API khi phù hợp | Các phép `map`, `filter`, `reduce` có thể dễ kết hợp. |
| Tự tạo nguồn dữ liệu có thể duyệt | Triển khai `Iterable<T>` và `Iterator<T>` | Dùng được với cú pháp for-each của Java. |

Không có một lựa chọn duy nhất luôn tốt hơn. **Ưu tiên cú pháp diễn tả rõ thao tác mà thuật toán cần thực hiện**, rồi cân nhắc đặc điểm nguồn dữ liệu và yêu cầu hiệu năng.

## 15. Ví dụ hoàn chỉnh: tổng hợp dữ liệu bằng mảng, List và Map

Chương trình Java 9+ sau dùng cùng cú pháp enhanced for với mảng nguyên thủy, danh sách generic và tập entry của map. Trong bài, các giá trị `List.of`/`Map.of` được dùng để trình bày ngắn gọn; hai API này xuất hiện từ Java 9, còn cú pháp enhanced for đã có từ Java 5.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class EnhancedForDemo {
    static int sum(int[] values) {
        int result = 0;
        for (int value : values) {
            result += value;
        }
        return result;
    }

    static List<String> filterByPrefix(
            Iterable<String> names, String prefix) {
        List<String> filtered = new ArrayList<>();
        for (String name : names) {
            if (name != null && name.startsWith(prefix)) {
                filtered.add(name);
            }
        }
        return filtered;
    }

    static void printStock(Map<String, Integer> stock) {
        for (Map.Entry<String, Integer> entry : stock.entrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }
    }

    public static void main(String[] args) {
        int[] scores = {6, 7, 8, 9};
        System.out.println("Tổng điểm: " + sum(scores)); // 30

        List<String> names = List.of("An", "Bình", "Chi", "Bảo");
        List<String> selected = filterByPrefix(names, "B");
        System.out.println(selected); // [Bình, Bảo]

        Map<String, Integer> stock = Map.of("pen", 12, "book", 4);
        printStock(stock); // Thứ tự các dòng không được Map.of cam kết
    }
}
```

Trong ví dụ này:

1. `sum` dùng mảng `int[]`, vì vậy không phải chuyển phần tử sang `Integer`.
2. `filterByPrefix` nhận `Iterable<String>` nên không bị ràng buộc vào riêng `ArrayList` hay `LinkedList`; dữ liệu đầu vào chỉ được đọc.
3. `printStock` duyệt `stock.entrySet()` vì `Map` không trực tiếp là `Iterable`.
4. `List.of` không chấp nhận `null`, nhưng `filterByPrefix` vẫn kiểm tra `null` để có thể hoạt động với những implementation `Iterable<String>` cho phép phần tử rỗng.

Đoạn mã có thể chạy trong một tệp tên `EnhancedForDemo.java`. Để sử dụng với Java 5 đúng nguyên gốc, cần thay các API tạo collection mới hơn bằng cách khởi tạo tương ứng; cú pháp enhanced for và giao diện `Iterable` không thay đổi về nguyên tắc.

## 16. Những lỗi và hiểu lầm thường gặp

| Viết hoặc hiểu sai | Điều đúng cần nhớ |
| --- | --- |
| Cho rằng for-each chạy với mọi đối tượng có phương thức `next()` | Biểu thức sau `:` phải là **mảng** hoặc triển khai **`Iterable`** theo kiểu tĩnh. |
| Cho rằng mảng phải triển khai `Iterable` | Mảng được ngôn ngữ hỗ trợ riêng; không cần triển khai interface này. |
| Viết `for (var entry : map)` | `Map` không triển khai `Iterable`; duyệt `entrySet()`, `keySet()` hoặc `values()`. |
| Gán `item = ...` và kỳ vọng phần tử nguồn thay đổi | Chỉ biến cục bộ thay đổi. Muốn ghi ngược vào mảng/list cần thao tác qua vị trí hoặc API thích hợp. |
| Xóa trực tiếp bằng `collection.remove(item)` ngay trong for-each | Có thể làm iterator mất hiệu lực; cân nhắc `removeIf` hoặc `Iterator.remove()`. |
| Mặc định mọi `Set` duyệt theo thứ tự chèn | Thứ tự do loại Set cụ thể quyết định; một số loại không cam kết thứ tự. |
| Nghĩ collection rỗng sẽ ném lỗi khi for-each | Nguồn rỗng hợp lệ; thân lặp đơn giản không chạy. |
| Nghĩ `null` trong nguồn và phần tử `null` giống nhau | Nguồn `null` gây `NullPointerException`; phần tử `null` có thể được trả về và cần xử lý riêng. |
| Nghĩ for-each tự boxing mọi mảng `int[]` | Duyệt mảng nguyên thủy với biến `int` không cần boxing. |
| Nghĩ `forEach(lambda)` là một cú pháp khác của cùng câu lệnh | Đây là lời gọi phương thức API, có khác biệt về điều khiển luồng và xử lý lambda. |
| Dùng `List.get(i)` để duyệt mọi loại List mà không xét chi phí | Enhanced for dựa trên iterator và thường phù hợp hơn với List không có truy cập ngẫu nhiên hiệu quả. |

### Bài tập tự kiểm tra

**Câu 1.** Vì sao mã sau biên dịch được?

```java
int[] raw = {1, 2, 3};
for (int value : raw) {
    System.out.println(value);
}
```

**Trả lời:** Vì mảng được câu lệnh enhanced for hỗ trợ trực tiếp. `int[]` không cần triển khai `Iterable` và các giá trị `int` được đọc theo từng chỉ số.

**Câu 2.** Vì sao không thể viết `for (String value : iterator)` nếu `iterator` có kiểu `Iterator<String>`?

**Trả lời:** `Iterator` không phải `Iterable`. For-each yêu cầu mảng hoặc kiểu triển khai `Iterable`; hãy duyệt bằng `while (iterator.hasNext())` hoặc dùng đối tượng `Iterable` vốn tạo ra iterator.

**Câu 3.** Vì sao đoạn sau vẫn in ra `[2, 4]`?

```java
int[] values = {2, 4};
for (int value : values) {
    value++;
}
System.out.println(java.util.Arrays.toString(values)); // [2, 4]
```

**Trả lời:** `value` là biến cục bộ chứa bản sao giá trị đọc từ mảng. Gán lại `value` không thay đổi `values[i]`.

**Câu 4.** Cần xóa các chuỗi trống khỏi một `ArrayList<String>` thì nên dùng gì?

**Trả lời:** Có thể dùng `items.removeIf(String::isEmpty)` nếu đã bảo đảm mọi phần tử khác `null`; nếu cho phép `null` thì điều kiện phải xử lý chúng rõ ràng. Khi cần điều khiển trực tiếp iterator, dùng vòng `while` và `iterator.remove()` trên iterator có hỗ trợ.

**Câu 5.** Vì sao vòng `for (Map.Entry<K, V> e : map.entrySet())` hợp lệ, còn `for (Map.Entry<K, V> e : map)` không?

**Trả lời:** `map.entrySet()` trả về một `Set<Map.Entry<K, V>>`, mà `Set` triển khai `Iterable`. Bản thân `Map` không triển khai `Iterable`.

**Câu 6.** Khi nào vòng `for` có chỉ số là lựa chọn rõ ràng hơn enhanced for?

**Trả lời:** Khi cần thay đổi phần tử tại một vị trí cụ thể, sử dụng chỉ số trong kết quả, duyệt ngược hoặc bước nhảy không tuần tự.

**Câu 7.** Có thể giả định rằng for-each trên `HashSet` sẽ luôn trả phần tử đúng thứ tự đã chèn không?

**Trả lời:** Không. Thứ tự duyệt do `HashSet` quyết định và không được nó cam kết theo thứ tự chèn; dùng cấu trúc có hợp đồng thứ tự phù hợp nếu nghiệp vụ cần.

## Ghi nhớ

Enhanced for là cú pháp duyệt **mảng** và **`Iterable`** được bổ sung từ Java 5 và còn thiết thực trong Java hiện đại. Với mảng, Java lấy phần tử tuần tự theo chỉ số; với `Iterable`, Java sử dụng iterator do `iterator()` cung cấp. Sử dụng for-each khi mục tiêu là **xử lý từng phần tử**, đồng thời nhớ rằng gán lại biến vòng lặp không ghi ngược vào nguồn, và việc thay đổi cấu trúc collection trong lúc duyệt cần tuân thủ hợp đồng của iterator. Chọn vòng `for` có chỉ số, iterator tường minh hoặc API collection chuyên dụng khi bài toán cần những thao tác mà for-each không biểu đạt trực tiếp.
