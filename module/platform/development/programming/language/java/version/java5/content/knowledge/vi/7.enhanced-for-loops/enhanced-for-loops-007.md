# Tác động của việc gán lại biến vòng lặp

## 1. Vấn đề: tại sao đã gán giá trị mới nhưng mảng vẫn giữ nguyên?

Vòng lặp **for-each** (*enhanced for*) xuất hiện từ Java 5 và vẫn là cách duyệt mảng, `Iterable` và các collection phổ biến trong Java hiện đại. Cú pháp của nó ngắn gọn:

```java
for (KiểuPhầnTử item : nguồn) {
    // Xử lý item
}
```

Nhưng một nhầm lẫn rất thường gặp là tưởng rằng **gán lại biến `item` sẽ ghi ngược vào phần tử của nguồn**. Hãy xem:

```java
int[] scores = {5, 7, 9};

for (int score : scores) {
    score = score + 1;
}

System.out.println(java.util.Arrays.toString(scores));
// [5, 7, 9] — mảng không đổi
```

Điều này đúng dù vòng lặp đã thực sự chạy ba lượt. Mỗi lượt, `score` là **biến cục bộ nhận giá trị được đọc ra từ một ô của mảng**. Lệnh `score = score + 1` chỉ gán lại biến cục bộ; nó không phải lệnh `scores[i] = ...`.

Quy tắc chung cần ghi nhớ:

> Gán lại biến phần tử trong for-each **không tự thay thế phần tử** trong mảng hoặc collection đang duyệt. Nếu biến chứa tham chiếu đến một đối tượng có thể thay đổi, việc gọi phương thức sửa **trạng thái của đối tượng ấy** lại có thể tác động đến đối tượng đang được nguồn lưu giữ.

Đây là hai loại thao tác khác nhau: **gán lại biến tham chiếu** và **sửa trạng thái đối tượng qua tham chiếu**.

### Mục tiêu của bài

Sau bài học, bạn có thể:

1. Giải thích biến phần tử được gán như thế nào trong mỗi lượt for-each.
2. Phân biệt phép gán `item = ...` với cập nhật `array[i]` hoặc `list.set(i, ...)`.
3. Nhận diện khác biệt giữa kiểu nguyên thủy, wrapper, chuỗi bất biến và đối tượng có trạng thái thay đổi được.
4. Hiểu vì sao thay đổi thuộc tính của đối tượng có thể được quan sát từ collection dù gán lại biến không có tác dụng đó.
5. Chọn vòng lặp theo chỉ số, `List.replaceAll` hoặc `ListIterator.set` để thay thế phần tử một cách rõ ràng.
6. Biết tác động của `final` và quy tắc *effectively final* khi biến for-each được lambda sử dụng.

## 2. Biến vòng lặp là biến cục bộ, không phải “tên khác” của ô dữ liệu

Với mảng:

```java
String[] names = {"An", "Bình"};

for (String name : names) {
    System.out.println(name);
}
```

Ta có thể hình dung quá trình duyệt bằng vòng `for` thông thường:

```java
String[] array = names;

for (int i = 0; i < array.length; i++) {
    String name = array[i];
    System.out.println(name);
}
```

Đây là mô hình gần tương đương về hành vi, không phải mã nguồn mà trình biên dịch bắt buộc phải tạo ra. Mỗi lượt, **giá trị của một phần tử được gán cho biến `name`**. Biến này có phạm vi trong câu lệnh vòng lặp và không phải một tham chiếu trực tiếp đến vị trí `array[i]`.

Khi viết:

```java
for (String name : names) {
    name = "Khác";
}
```

ta thay đổi **giá trị biến cục bộ `name`**; phần tử `names[0]` và `names[1]` giữ nguyên.

### Mô hình đọc và ghi

| Biểu thức | Đọc dữ liệu từ đâu? | Khi gán, nơi nào thay đổi? |
| --- | --- | --- |
| `String name = names[i]` | Ô mảng `names[i]` | Biến cục bộ `name` nhận bản sao giá trị tham chiếu. |
| `name = "Khác"` | Giá trị mới là tham chiếu đến chuỗi | Chỉ biến `name` thay đổi. |
| `names[i] = "Khác"` | Ô mảng xác định bởi `i` | Chính ô mảng `names[i]` được thay thế. |
| `list.set(i, "Khác")` | Vị trí `i` của danh sách có thể sửa | Thay phần tử trong danh sách khi thao tác được hỗ trợ. |

Java truyền và gán các giá trị **theo giá trị**. Với kiểu nguyên thủy, giá trị là số/logic/ký tự; với kiểu tham chiếu, giá trị được sao chép là **tham chiếu đến đối tượng**, không phải bản sao mới của toàn bộ đối tượng.

## 3. Gán lại biến có kiểu nguyên thủy

### 3.1. Phép gán trực tiếp và phép gán kết hợp

```java
int[] quantities = {2, 4, 6};

for (int quantity : quantities) {
    quantity = 100;
}

System.out.println(java.util.Arrays.toString(quantities));
// [2, 4, 6]
```

Các phép toán như `quantity++`, `quantity *= 2` hoặc `quantity += 10` cũng chỉ tính toán và cập nhật **biến vòng lặp**:

```java
double[] prices = {10.0, 20.0};

for (double price : prices) {
    price *= 1.1;
    System.out.println(price); // 11.0 rồi 22.0 (có thể thể hiện sai số floating point)
}

System.out.println(java.util.Arrays.toString(prices));
// [10.0, 20.0]
```

Việc giá trị đã thay đổi khi in **bên trong** vòng lặp không chứng minh nguồn đã được thay đổi. Muốn kiểm tra hiệu ứng thật, hãy quan sát chính mảng **sau khi lặp**.

### 3.2. Thay đổi đúng các ô mảng bằng chỉ số

Để nhân đôi mọi phần tử:

```java
int[] quantities = {2, 4, 6};

for (int i = 0; i < quantities.length; i++) {
    quantities[i] *= 2;
}

System.out.println(java.util.Arrays.toString(quantities));
// [4, 8, 12]
```

Khác biệt nằm ở vế trái phép gán: `quantities[i]` xác định **ô mảng** cần ghi, còn `quantity` trong for-each chỉ là biến cục bộ.

Từ Java 8, `Arrays.setAll` cũng có thể cập nhật trực tiếp mảng nguyên thủy qua hàm theo chỉ số:

```java
int[] quantities = {2, 4, 6};

java.util.Arrays.setAll(quantities, i -> quantities[i] * 2);

System.out.println(java.util.Arrays.toString(quantities));
// [4, 8, 12]
```

`Arrays.setAll` sửa chính mảng được truyền vào; nó không chỉ trả về một tập kết quả mới. Cần chọn rõ quy tắc biến đổi và tránh phụ thuộc các tác dụng phụ không cần thiết trong hàm tạo giá trị mới.

### 3.3. For-each không “tham chiếu trực tiếp” đến một phần tử nguyên thủy

Một mảng `int[]` lưu các giá trị `int`. Khi dùng `for (int value : values)`, việc đọc phần tử không cần boxing sang `Integer`. Biến `value` là một biến `int` độc lập ở lượt đang xử lý, nên ghi vào nó không có cơ chế nào để thay đổi mảng.

## 4. Gán lại biến kiểu tham chiếu: phần tử nguồn vẫn giữ tham chiếu cũ

Với đối tượng tham chiếu, hành vi tương tự ở cấp độ **vị trí lưu tham chiếu**:

```java
String[] names = {"An", "Bình"};

for (String name : names) {
    name = name.toUpperCase();
}

System.out.println(java.util.Arrays.toString(names));
// [An, Bình]
```

`String.toUpperCase()` trả về một chuỗi đại diện cho nội dung đã biến đổi. Dù phương thức trả về chính đối tượng hiện tại trong một số trường hợp hay trả về đối tượng mới, câu lệnh `name = ...` vẫn chỉ thay đổi **biến `name`**, không gán lại vị trí trong mảng.

Điều tương tự xảy ra với một `List<String>`:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>(List.of("An", "Bình"));

for (String name : names) {
    name = "Thay thế";
}

System.out.println(names); // [An, Bình]
```

Ngay cả danh sách **có thể sửa đổi** như `ArrayList` cũng không thay phần tử chỉ vì ta gán lại biến for-each. Khả năng sửa của collection và cơ chế gán biến là hai vấn đề riêng.

### Một ví dụ với đối tượng mới

```java
final class Item {
    final int id;

    Item(int id) {
        this.id = id;
    }
}

List<Item> items = new ArrayList<>(List.of(new Item(1), new Item(2)));

for (Item item : items) {
    item = new Item(99);
}

System.out.println(items.get(0).id); // 1
System.out.println(items.get(1).id); // 2
```

Lệnh `new Item(99)` có thể tạo ra một đối tượng mới, nhưng đối tượng mới chỉ được gán cho biến cục bộ `item`. Danh sách vẫn giữ các tham chiếu được lưu trước đó. Những đối tượng mới không được đưa vào danh sách chỉ bởi phép gán này.

## 5. Thay đổi trạng thái của đối tượng khác với gán lại tham chiếu

Khác biệt quan trọng nhất xuất hiện khi nguồn chứa những đối tượng **có trạng thái thay đổi được**:

```java
final class Counter {
    private int value;

    Counter(int value) {
        this.value = value;
    }

    void increment() {
        value++;
    }

    int value() {
        return value;
    }
}

List<Counter> counters = new ArrayList<>(
        List.of(new Counter(1), new Counter(3))
);

for (Counter counter : counters) {
    counter.increment();
}

System.out.println(counters.get(0).value()); // 2
System.out.println(counters.get(1).value()); // 4
```

Ở đây, tham chiếu trong biến `counter` và tham chiếu trong danh sách cùng trỏ đến **một đối tượng `Counter`**. Phương thức `increment()` thay đổi trạng thái của đối tượng đó, nên người gọi nhìn qua danh sách cũng thấy trạng thái mới.

Sơ đồ khái niệm:

```text
Trước khi gán lại biến:
list[0] ──► Counter(value=1)
local   ───► Counter(value=1)  (cùng một đối tượng)

Gọi local.increment():
list[0] ──► Counter(value=2)
local   ───► Counter(value=2)

Nếu gọi local = new Counter(99):
list[0] ──► Counter(value=2)
local   ───► Counter(value=99) (đối tượng khác)
```

Đây là phân biệt giữa **thay đổi đối tượng** và **thay đổi biến tham chiếu**:

- `counter.increment()` thay đổi đối tượng mà cả biến và collection cùng tham chiếu.
- `counter = new Counter(99)` thay đổi nơi biến cục bộ trỏ đến; phần tử trong collection vẫn trỏ đến đối tượng cũ.

### Kết hợp cả hai thao tác trong một vòng lặp

```java
for (Counter counter : counters) {
    counter.increment();       // Có tác động lên đối tượng trong danh sách
    counter = new Counter(99); // Không thay tham chiếu lưu trong danh sách
    counter.increment();       // Chỉ sửa đối tượng mới mà biến đang trỏ tới
}
```

Sau lượt lặp, các đối tượng cũ trong danh sách chỉ chịu tác động của lời gọi `increment()` đầu tiên. Lời gọi cuối tác động đến đối tượng mới không nằm trong collection.

**Lưu ý về thiết kế:** việc đối tượng có thể thay đổi không đồng nghĩa luôn nên sửa nó ngay trong vòng lặp. Nếu đối tượng được chia sẻ giữa các phần của chương trình, thay đổi trạng thái có thể gây tác dụng phụ. Các kiểu bất biến thường giúp giảm rủi ro này; khi muốn thay đổi dữ liệu bất biến, hãy tạo giá trị mới rồi cập nhật nguồn bằng một thao tác có chủ đích.

## 6. Wrapper và String: phép toán thường tạo giá trị mới cho biến cục bộ

Wrapper như `Integer`, `Long`, `Double` và `Boolean` là những lớp bất biến. Khi dùng chúng trong for-each, phép gán không ghi ngược vào collection:

```java
List<Integer> scores = new ArrayList<>(List.of(5, 7, 9));

for (Integer score : scores) {
    score++; // unboxing, cộng 1, boxing rồi gán lại biến score
}

System.out.println(scores); // [5, 7, 9]
```

Biểu thức `score++` đọc giá trị `Integer`, tự unboxing thành `int`, thực hiện phép cộng rồi boxing kết quả khi cần gán lại cho biến `Integer`. Không có bước tự gọi `List.set`.

Điều tương tự với `String`:

```java
List<String> labels = new ArrayList<>(List.of("a", "b"));

for (String label : labels) {
    label += "!";
}

System.out.println(labels); // [a, b]
```

`String` là bất biến; toán tử `+=` tạo kết quả ghép chuỗi rồi gán lại biến `label`. Nếu cần cập nhật dữ liệu, ta phải thay phần tử trong danh sách bằng cách khác.

### Rủi ro unboxing null

```java
List<Integer> values = new ArrayList<>();
values.add(null);

// for (Integer value : values) {
//     value++; // Ném NullPointerException khi unboxing null
// }
```

Dù ý định chỉ là sửa biến cục bộ, `value++` vẫn phải unboxing. Với phần tử có thể `null`, cần kiểm tra hoặc quy định rõ không cho phép giá trị null trong dữ liệu nguồn.

## 7. Trường hợp đặc biệt: mảng nhiều chiều và biến hàng

Mảng Java có thể chứa các **mảng con**, ví dụ `int[][]`. Với for-each:

```java
int[][] matrix = {
    {1, 2},
    {3, 4}
};

for (int[] row : matrix) {
    row = new int[] {9, 9}; // Chỉ thay biến row
}

System.out.println(java.util.Arrays.deepToString(matrix));
// [[1, 2], [3, 4]]
```

Biến `row` là **bản sao tham chiếu** đến mảng con. Gán cho `row` một mảng khác không thay `matrix[0]` hay `matrix[1]`.

Tuy nhiên, vẫn có thể thay đổi **phần tử trong mảng con đang được tham chiếu**:

```java
for (int[] row : matrix) {
    row[0] = 99; // Sửa trực tiếp mảng con
}

System.out.println(java.util.Arrays.deepToString(matrix));
// [[99, 2], [99, 4]]
```

`row[0]` là vị trí dữ liệu thực sự trong mảng con. Sự khác nhau giữa `row = ...` và `row[0] = ...` giống với việc gán lại tham chiếu và sửa trạng thái đối tượng.

Muốn thay **cả hàng** của ma trận, cần chỉ số của mảng ngoài:

```java
for (int i = 0; i < matrix.length; i++) {
    matrix[i] = new int[] {i, i + 1};
}

System.out.println(java.util.Arrays.deepToString(matrix));
// [[0, 1], [1, 2]]
```

Các mảng con có thể có độ dài khác nhau; nếu có hàng `null`, lệnh `row[0] = ...` sẽ gây `NullPointerException`. Hãy xử lý trường hợp này nếu đầu vào cho phép hàng null.

## 8. Thay thế phần tử List đúng cách: chỉ số và `List.replaceAll`

Với `List` có khả năng sửa đổi, cách rõ nhất để cập nhật phần tử tại một vị trí là gọi `set(index, newValue)`:

```java
List<String> names = new ArrayList<>(List.of("an", "binh"));

for (int i = 0; i < names.size(); i++) {
    names.set(i, names.get(i).toUpperCase());
}

System.out.println(names); // [AN, BINH]
```

Chữ ký `List.set(int, E)` thay phần tử tại chỉ số xác định và trả về phần tử cũ. Nó chỉ hoạt động nếu implementation hỗ trợ thao tác thay thế này.

### 8.1. Biến đổi mọi phần tử bằng `replaceAll`

Từ Java 8, `List.replaceAll(UnaryOperator<E>)` cung cấp một cách diễn đạt trực tiếp ý định “thay toàn bộ phần tử theo hàm biến đổi”:

```java
List<String> names = new ArrayList<>(List.of("an", "binh"));

names.replaceAll(String::toUpperCase);

System.out.println(names); // [AN, BINH]
```

Với dữ liệu số:

```java
List<Integer> scores = new ArrayList<>(List.of(5, 7, 9));

scores.replaceAll(score -> score + 1);

System.out.println(scores); // [6, 8, 10]
```

Khác với `score++` trong for-each, `replaceAll` thực hiện thao tác **thay phần tử của chính danh sách** bằng kết quả hàm áp dụng cho mỗi phần tử, theo hợp đồng của API.

Với danh sách bất biến hoặc không hỗ trợ sửa đổi như danh sách từ `List.of(...)`, gọi `replaceAll` có thể ném `UnsupportedOperationException`. Hãy tạo bản sao có thể sửa đổi khi cần:

```java
List<String> original = List.of("an", "binh");
List<String> copy = new ArrayList<>(original);
copy.replaceAll(String::toUpperCase);

System.out.println(original); // [an, binh]
System.out.println(copy);     // [AN, BINH]
```

### 8.2. Lưu ý chính sách null và khả năng thay đổi

Nếu đầu vào có thể chứa `null`, `String::toUpperCase` sẽ gây `NullPointerException` khi áp dụng cho phần tử null. Có thể diễn đạt rõ chính sách:

```java
List<String> names = new ArrayList<>();
names.add("an");
names.add(null);

names.replaceAll(name -> name == null ? null : name.toUpperCase());
System.out.println(names); // [AN, null]
```

Mọi cách cập nhật đều cần tuân thủ hợp đồng của collection; không nên giả định tất cả `List` hỗ trợ `set` hoặc `replaceAll`.

## 9. Khi cần iterator tường minh: `ListIterator.set`

For-each trên `Iterable` sử dụng iterator, nhưng không cung cấp trực tiếp biến iterator để gọi các phương thức nâng cao. Với `List` có thể sửa đổi, `ListIterator.set` có thể thay thế **phần tử vừa được trả về** bằng `next()` hoặc `previous()`:

```java
List<String> names = new ArrayList<>(List.of("an", "binh"));
java.util.ListIterator<String> it = names.listIterator();

while (it.hasNext()) {
    String current = it.next();
    it.set(current.toUpperCase());
}

System.out.println(names); // [AN, BINH]
```

`ListIterator.set` được phép khi iterator và list tương ứng hỗ trợ thao tác đó. Theo hợp đồng, lời gọi `set` cần tuân thủ trạng thái của iterator, ví dụ phải có phần tử vừa trả về bằng `next()`/`previous()` phù hợp. Nếu list/iterator không hỗ trợ sửa đổi, có thể phát sinh `UnsupportedOperationException`.

Khác với:

```java
for (String name : names) {
    name = name.toUpperCase(); // Chỉ sửa biến cục bộ
}
```

`it.set(...)` là thao tác **cập nhật phần tử trong danh sách** theo hợp đồng iterator.

Nếu nhiệm vụ chỉ cần biến đổi đồng loạt, `replaceAll` thường ngắn gọn hơn. `ListIterator` phù hợp khi cần điều khiển vị trí, duyệt hai chiều hoặc các thao tác iterator cụ thể.

## 10. Gán lại phần tử khác với thêm hoặc xóa phần tử khi đang duyệt

Khi tìm cách thay dữ liệu nguồn, người học có thể thử gọi trực tiếp `add` hoặc `remove` trên collection trong for-each:

```java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3));

// Không nên:
// for (Integer value : values) {
//     values.add(value + 10);
// }
```

Việc **thêm hoặc xóa** là thay đổi cấu trúc collection, khác với việc **thay phần tử ở vị trí có sẵn**. Với nhiều collection thông thường, iterator có thể phát hiện thay đổi cấu trúc ngoài iterator và ném `ConcurrentModificationException`. Cơ chế *fail-fast* không phải bảo đảm phát hiện mọi trường hợp, cũng không dùng để đồng bộ nhiều luồng.

Nếu cần:

- **Thay phần tử:** dùng `List.set`, `List.replaceAll` hoặc `ListIterator.set` khi được hỗ trợ.
- **Xóa phần tử theo điều kiện:** dùng `Collection.removeIf` (Java 8+) trên collection có thể sửa hoặc `Iterator.remove` khi iterator hỗ trợ.
- **Thêm phần tử vào collection khi duyệt:** tùy bài toán, tạo danh sách kết quả riêng hoặc sử dụng API chuyên dụng và hợp đồng iterator cụ thể.

Ví dụ lọc và tạo collection mới:

```java
List<Integer> source = List.of(1, 2, 3, 4);
List<Integer> doubledEven = new ArrayList<>();

for (int value : source) {
    if (value % 2 == 0) {
        doubledEven.add(value * 2);
    }
}

System.out.println(source);      // [1, 2, 3, 4]
System.out.println(doubledEven); // [4, 8]
```

Mã trên không sửa collection đang được duyệt, nên ý nghĩa vòng lặp minh bạch. Đối với `Map`, nếu muốn cập nhật giá trị theo khóa, có thể dùng các API như `computeIfPresent` hoặc `replaceAll` theo hợp đồng `Map`, thay vì kỳ vọng việc gán lại biến `Map.Entry` trong for-each sẽ thay phần tử của map.

## 11. `final` và *effectively final* với biến for-each

Trong Java, có thể khai báo biến phần tử của enhanced for là `final`:

```java
int[] values = {1, 2, 3};

for (final int value : values) {
    System.out.println(value);
    // value = value + 1; // Lỗi biên dịch: biến final
}
```

`final` **cấm gán lại biến cục bộ** trong mỗi lượt. Với biến kiểu tham chiếu, nó không tự làm đối tượng trở thành bất biến:

```java
List<StringBuilder> builders = new ArrayList<>();
builders.add(new StringBuilder("A"));
builders.add(new StringBuilder("B"));

for (final StringBuilder builder : builders) {
    builder.append("!"); // Hợp lệ: thay trạng thái đối tượng
    // builder = new StringBuilder("X"); // Lỗi: final
}

System.out.println(builders); // [A!, B!]
```

Nếu không muốn sửa trạng thái của đối tượng, cần dùng kiểu bất biến, API chỉ đọc hoặc thiết kế hợp đồng không cho phép sửa. Chỉ đặt `final` cho biến tham chiếu là chưa đủ.

### 11.1. Lambda và biến *effectively final*

Từ Java 8, một lambda chỉ được sử dụng biến cục bộ từ phạm vi bao quanh nếu biến đó là `final` hoặc **effectively final** (được gán giá trị ban đầu và không bị gán lại theo các quy tắc của Java).

```java
List<String> names = List.of("An", "Bình");
List<Runnable> jobs = new ArrayList<>();

for (String name : names) {
    jobs.add(() -> System.out.println(name));
}

jobs.forEach(Runnable::run); // An rồi Bình
```

Mỗi lượt enhanced for có biến phần tử của lượt tương ứng; lambda có thể giữ giá trị biến của lượt đó khi nó không bị gán lại. Không phải mọi lambda đều thực thi ngay ở thời điểm được tạo.

Đoạn dưới đây **không biên dịch**:

```java
// for (String name : names) {
//     name = name.toUpperCase();
//     jobs.add(() -> System.out.println(name));
// }
```

Vì `name` đã bị gán lại, nó không còn đáp ứng yêu cầu *effectively final* để lambda capture. Có thể dùng một biến cục bộ mới **được khởi tạo một lần** trong mỗi lượt:

```java
for (String name : names) {
    String upper = name.toUpperCase();
    jobs.add(() -> System.out.println(upper));
}
```

Mỗi `upper` không bị gán lại, nên có thể capture. Lambda không thay đổi nội dung mảng hay danh sách chỉ vì nó dùng một biến phần tử.

**Lưu ý:** *effectively final* chỉ nói về **gán lại biến**, không cấm thay đổi trạng thái của một đối tượng có thể sửa. Lambda capture một tham chiếu rồi gọi phương thức thay đổi đối tượng vẫn có thể tạo tác dụng phụ; hãy cân nhắc khi xử lý đồng thời.

### 11.2. Cú pháp `var` trong for-each

Từ Java 10, có thể dùng `var` cho biến phần tử nếu trình biên dịch suy luận được kiểu:

```java
for (var name : List.of("An", "Bình")) {
    System.out.println(name);
}
```

Việc dùng `var` **không thay đổi** ngữ nghĩa: `name` vẫn là biến cục bộ, và `name = ...` vẫn không tự cập nhật phần tử nguồn. Nếu cần tương thích cú pháp Java 5, dùng kiểu tường minh như `String`.

## 12. Phân biệt gán lại biến với biến đổi qua Stream

Các API hiện đại đôi khi tạo một collection kết quả **mới** thay vì sửa trực tiếp nguồn. Ví dụ:

```java
List<String> source = List.of("an", "binh");

List<String> upper = source.stream()
        .map(String::toUpperCase)
        .collect(java.util.stream.Collectors.toList());

System.out.println(source); // [an, binh]
System.out.println(upper);  // [AN, BINH]
```

`stream().map(...)` biểu diễn phép chuyển đổi từng phần tử và trong ví dụ này kết quả được thu vào một danh sách mới. Việc này khác với `List.replaceAll`, vốn cập nhật phần tử trong chính danh sách được gọi.

| Mã | Có thay các phần tử nguồn? | Ý nghĩa |
| --- | --- | --- |
| `for (String s : list) { s = s.toUpperCase(); }` | Không | Chỉ gán lại biến cục bộ. |
| `list.set(i, newValue)` | Có, nếu list hỗ trợ `set` | Thay phần tử tại chỉ số xác định. |
| `list.replaceAll(String::toUpperCase)` | Có, nếu list hỗ trợ | Biến đổi và thay từng phần tử tại nguồn. |
| `list.stream().map(...).collect(...)` | Không, nếu lambda thuần và chỉ thu vào kết quả mới | Tạo kết quả từ phép biến đổi. |
| `for (Mutable x : list) { x.mutate(); }` | Có thể thay trạng thái đối tượng | Không thay tham chiếu phần tử, nhưng sửa đối tượng đang được tham chiếu. |

Stream API và `List.replaceAll` từ Java 8 vẫn được dùng phổ biến. Khi yêu cầu là **tạo tập dữ liệu mới**, ưu tiên thao tác biến đổi rõ ràng; khi yêu cầu là **chỉnh sửa dữ liệu tại chỗ**, dùng API có hợp đồng cập nhật trực tiếp.

## 13. Ví dụ tổng hợp Java hiện đại: đối chiếu các tác động

Chương trình sau chạy trên Java 9+ và minh họa ba hành vi: gán biến nguyên thủy, gán biến tham chiếu và thay đổi đối tượng; sau đó cập nhật chính dữ liệu bằng API phù hợp.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class EnhancedForReassignmentDemo {
    static final class Task {
        private String title;

        Task(String title) {
            this.title = title;
        }

        void rename(String newTitle) {
            this.title = newTitle;
        }

        String title() {
            return title;
        }
    }

    public static void main(String[] args) {
        int[] scores = {1, 2, 3};
        for (int score : scores) {
            score *= 10;
        }
        System.out.println(Arrays.toString(scores)); // [1, 2, 3]

        for (int i = 0; i < scores.length; i++) {
            scores[i] *= 10;
        }
        System.out.println(Arrays.toString(scores)); // [10, 20, 30]

        List<String> labels = new ArrayList<>(List.of("a", "b"));
        for (String label : labels) {
            label = label.toUpperCase();
        }
        System.out.println(labels); // [a, b]

        labels.replaceAll(String::toUpperCase);
        System.out.println(labels); // [A, B]

        List<Task> tasks = new ArrayList<>(
                List.of(new Task("first"), new Task("second"))
        );

        for (Task task : tasks) {
            task.rename(task.title() + "!");
            task = new Task("not-in-list");
        }

        System.out.println(tasks.get(0).title()); // first!
        System.out.println(tasks.get(1).title()); // second!
    }
}
```

Diễn giải từng bước:

1. Lượt for-each trên `scores` chỉ sửa biến `score`; mảng vẫn là `[1, 2, 3]`.
2. Vòng lặp có chỉ số ghi trực tiếp vào `scores[i]`; mảng thành `[10, 20, 30]`.
3. Gán lại `label` chỉ sửa biến cục bộ; `labels` vẫn là `[a, b]`.
4. `labels.replaceAll(...)` gọi thao tác thay phần tử của danh sách; kết quả là `[A, B]`.
5. `task.rename(...)` thay trạng thái đối tượng mà danh sách giữ tham chiếu; còn `task = new Task(...)` chỉ thay tham chiếu cục bộ. Do đó danh sách giữ hai đối tượng có tên lần lượt là `first!` và `second!`.

Các đoạn mã sử dụng `List.of` (Java 9+) và `replaceAll` (Java 8+). Quy tắc cơ bản về biến for-each và phép gán đã có từ Java 5 và không thay đổi trong Java hiện đại.

## 14. Những lỗi và ngộ nhận thường gặp

| Ngộ nhận | Thực tế và cách xử lý |
| --- | --- |
| “`item = newValue` trong for-each sẽ sửa nguồn.” | Nó chỉ gán lại biến cục bộ. Dùng `array[i] = ...`, `List.set` hoặc API thay thế phần tử nếu cần. |
| “`item++` thay phần tử trong `List<Integer>`.” | Với wrapper, thao tác unboxing/tính toán/boxing chỉ gán lại biến `item`. |
| “Thay đổi đối tượng qua biến for-each cũng vô hiệu.” | Nếu biến vẫn tham chiếu đến cùng đối tượng có thể sửa, lời gọi thay trạng thái có thể nhìn thấy qua collection. |
| “Gán một mảng mới cho `row` sẽ thay hàng trong `int[][]`.” | Chỉ đổi biến `row`; muốn thay hàng dùng `matrix[i] = newRow`. |
| “`final` làm đối tượng trong danh sách bất biến.” | `final` chỉ chặn gán lại biến; không cấm gọi phương thức sửa trạng thái đối tượng. |
| “Danh sách tạo từ `List.of` cho phép `replaceAll`.” | Danh sách này không hỗ trợ sửa đổi; cần bản sao có thể sửa nếu muốn cập nhật. |
| “Đang for-each có thể thoải mái gọi `list.add`/`remove`.” | Thay đổi cấu trúc khi iterator đang duyệt có thể làm iterator mất hiệu lực; dùng API thích hợp. |
| “Lambda có thể capture biến vòng lặp dù biến đã được gán lại.” | Biến cục bộ được lambda dùng phải là `final` hoặc *effectively final*. |
| “Dùng `var` làm for-each trở thành tham chiếu đến phần tử.” | `var` chỉ suy luận kiểu, không thay ngữ nghĩa gán biến. |
| “`stream().map(...)` luôn sửa collection đầu vào.” | Phép `map` dùng để biến đổi phần tử trong luồng; ví dụ thu vào danh sách mới không tự thay các vị trí nguồn. |

### Câu hỏi tự kiểm tra

**1. Đoạn sau in gì và vì sao?**

```java
int[] numbers = {1, 2};
for (int number : numbers) {
    number = 99;
}
System.out.println(Arrays.toString(numbers));
```

**Trả lời:** `[1, 2]`. Biến `number` nhận bản sao của giá trị phần tử; phép gán không ghi vào ô mảng.

**2. Điều gì xảy ra với một `List<Integer>` nếu mỗi lượt viết `value += 1`?**

**Trả lời:** Danh sách giữ nguyên các phần tử. `value += 1` chỉ làm việc với giá trị cục bộ của lượt đó, có thể bao gồm unboxing và boxing.

**3. Vì sao `builder.append("!")` có thể thay đổi dữ liệu quan sát được từ `List<StringBuilder>`?**

**Trả lời:** Biến `builder` và phần tử list cùng tham chiếu đến một đối tượng `StringBuilder` có thể sửa. `append` thay đổi chính đối tượng đó.

**4. Muốn cập nhật tất cả phần tử của một `ArrayList<String>` thành chữ in hoa, chọn cách nào?**

**Trả lời:** `list.replaceAll(String::toUpperCase)` hoặc vòng `for` theo chỉ số dùng `list.set(i, ...)`. Gán lại biến `name` trong for-each sẽ không cập nhật danh sách.

**5. Với `int[][] matrix`, sự khác nhau giữa `row = new int[]{...}` và `row[0] = 7` là gì?**

**Trả lời:** Phép gán đầu đổi tham chiếu cục bộ `row`, không thay mảng ngoài; phép gán thứ hai sửa ô 0 của mảng con mà `row` tham chiếu.

**6. Đặt `final` trước biến for-each có cấm gọi phương thức thay đổi đối tượng không?**

**Trả lời:** Không. Nó cấm gán lại biến cục bộ, còn đối tượng tham chiếu vẫn có thể thay đổi nếu API cho phép.

**7. Vì sao lambda capture `name` hợp lệ ở vòng lặp không gán lại, nhưng không hợp lệ nếu viết `name = name.toUpperCase()` trước khi capture?**

**Trả lời:** Lambda yêu cầu biến cục bộ được capture là `final` hoặc *effectively final*. Khi gán lại `name`, yêu cầu đó không còn được đáp ứng.

## Ghi nhớ

Với enhanced for trong Java, **biến phần tử là biến cục bộ nhận giá trị đọc từ nguồn ở mỗi lượt**. Gán `item = ...`, `item++` hay `item += ...` chỉ thay giá trị của biến đó, không thay ô mảng hoặc vị trí lưu trong collection. Đối với kiểu tham chiếu, có thể sửa trạng thái đối tượng qua biến vòng lặp nếu đối tượng cho phép, bởi biến và collection cùng tham chiếu đến đối tượng ấy. Khi mục tiêu là **thay phần tử nguồn**, hãy dùng chỉ số của mảng, `List.set`, `List.replaceAll` hoặc `ListIterator.set` tùy yêu cầu và khả năng sửa đổi của dữ liệu. Phân biệt rõ các thao tác này giúp mã Java dễ hiểu, an toàn kiểu và tránh những lỗi logic âm thầm.
