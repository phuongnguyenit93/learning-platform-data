# Mối liên hệ giữa generics, collections, boxing và vòng lặp for-each

Java 5 đưa vào bốn khả năng thường xuất hiện cùng nhau trong mã Java hiện đại: **generics** mô tả kiểu phần tử, **collections** lưu và quản lý nhiều phần tử, **autoboxing/unboxing** chuyển đổi giữa kiểu nguyên thủy và kiểu bao, còn **vòng lặp for-each** giúp duyệt phần tử theo kiểu đã khai báo. Hiểu được cách chúng phối hợp sẽ giúp viết mã rõ ràng, tránh lỗi kiểu dữ liệu, lỗi `null` và thao tác duyệt không an toàn.

Bài học tập trung vào những cơ chế từ Java 5 **vẫn được sử dụng ngày nay**. Các ví dụ cũng chỉ rõ khi nào một tiện ích đến từ phiên bản Java mới hơn, để không nhầm chúng với tính năng được giới thiệu trong Java 5.

## 1. Bức tranh tổng thể: một giá trị đi qua bốn cơ chế

Xét một danh sách điểm số:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> scores = new ArrayList<Integer>();
scores.add(7);
scores.add(9);

int sum = 0;
for (int score : scores) {
    sum += score;
}
System.out.println(sum); // 16
```

Đoạn mã trên thể hiện cả bốn mối liên hệ:

| Thành phần | Vai trò trong ví dụ | Điều cần nhớ |
| --- | --- | --- |
| Collection | `ArrayList` giữ các điểm; biến được khai báo theo giao diện `List` | `List` quản lý một dãy có thứ tự, cho phép phần tử trùng nhau. |
| Generics | `List<Integer>` quy định phần tử phải có kiểu `Integer` | Trình biên dịch kiểm tra kiểu khi thêm và đọc phần tử. |
| Autoboxing | `scores.add(7)` chuyển `int` thành `Integer` | Generic collection dùng kiểu tham chiếu, không nhận `int` làm đối số kiểu. |
| For-each và unboxing | `for (int score : scores)` lần lượt lấy `Integer` và gán vào biến `int` | Phép gán cho biến vòng lặp tự unbox từng phần tử. |

Có thể hình dung luồng dữ liệu như sau:

```text
int 7, int 9
   │ autoboxing
   ▼
Integer 7, Integer 9
   │ lưu trong List<Integer> (collection + generics)
   ▼
for-each lấy từng phần tử Integer
   │ unboxing khi biến vòng lặp có kiểu int
   ▼
int score → phép tính sum += score
```

**Điểm cốt lõi:** `List<Integer>` không trở thành một mảng `int`. Các phần tử vẫn là đối tượng `Integer`; sự chuyển đổi tự động làm cho thao tác với chúng trông gần giống thao tác với `int`.

## 2. Generics tạo hợp đồng kiểu cho collections

Các giao diện collection được dùng nhiều nhất là:

| Giao diện | Đặc tính | Khai báo điển hình |
| --- | --- | --- |
| `List<E>` | Có thứ tự, truy cập theo vị trí, cho phép trùng lặp | `List<String> names` |
| `Set<E>` | Không chứa hai phần tử bằng nhau theo quy tắc của tập hợp | `Set<String> tags` |
| `Map<K, V>` | Ánh xạ khóa sang giá trị; khóa là duy nhất | `Map<String, Integer> stock` |

`E`, `K` và `V` là **tham số kiểu**. Khi viết `List<String>`, trình biên dịch biết rằng các phần tử được thêm vào phải tương thích với `String` và giá trị đọc ra có kiểu `String`:

```java
List<String> names = new ArrayList<String>();
names.add("An");
names.add("Bình");

String first = names.get(0); // Không cần ép kiểu thủ công
// names.add(123);            // Lỗi biên dịch: int/Integer không phải String
```

Một vài quy tắc quan trọng:

- `List<int>` **không hợp lệ**: đối số kiểu của generics phải là kiểu tham chiếu. Muốn lưu số nguyên, dùng `List<Integer>`.
- `List<Integer>` và `List<String>` khác nhau về kiểm tra kiểu tại thời điểm biên dịch. **Type erasure** khiến thông tin đối số kiểu phần lớn không còn được biểu diễn trực tiếp tại runtime. Vì vậy, không nên dựa vào generics để kiểm tra kiểu phần tử lúc chạy hoặc trộn mã `raw type` với mã có kiểu.
- Ưu tiên khai báo theo giao diện, chẳng hạn `List<Integer>`, rồi chọn lớp triển khai phù hợp như `ArrayList<Integer>`. Cách này giúp thay đổi cách lưu trữ mà ít ảnh hưởng mã gọi.
- Cú pháp `new ArrayList<>()` (diamond) có từ **Java 7**; `new ArrayList<Integer>()` ở ví dụ trên sử dụng được từ **Java 5**.

Trong Java hiện đại còn có `List.of(1, 2, 3)` (từ **Java 9**) để tạo danh sách **không thể thêm, xóa hoặc thay thế phần tử**. `List.of` cũng từ chối phần tử `null`. Nếu cần chỉnh sửa, có thể dùng `new ArrayList<>(List.of(1, 2, 3))` (Java 9 trở lên).

## 3. Autoboxing và unboxing nối kiểu nguyên thủy với generics

Java có kiểu nguyên thủy như `int`, `long`, `double`, `boolean` và các kiểu bao tương ứng `Integer`, `Long`, `Double`, `Boolean`. **Autoboxing** cho phép chuyển giá trị nguyên thủy sang kiểu bao tại ngữ cảnh phù hợp; **unboxing** chuyển ngược kiểu bao về kiểu nguyên thủy.

```java
Integer boxed = 42; // boxing: int -> Integer
int plain = boxed;   // unboxing: Integer -> int

List<Integer> numbers = new ArrayList<Integer>();
numbers.add(42);     // boxing khi thêm vào List<Integer>

Integer item = numbers.get(0); // Lấy một Integer
int value = numbers.get(0);    // Lấy Integer rồi unbox thành int
```

Trên thực tế, boxing thường tương đương với cách dùng `Integer.valueOf(...)`, còn unboxing tương đương gọi `intValue()`, tùy ngữ cảnh biên dịch. Viết ngắn gọn không có nghĩa là không có thao tác chuyển đổi hoặc chi phí cấp phát/đọc đối tượng.

### 3.1. `null` có thể nằm trong collection nhưng không thể unbox

Một `ArrayList<Integer>` có thể chứa `null`; biến `int` thì không.

```java
List<Integer> values = new ArrayList<Integer>();
values.add(10);
values.add(null);

for (Integer value : values) {
    if (value != null) {
        int number = value; // Chỉ unbox sau khi kiểm tra null
        System.out.println(number);
    }
}
```

Nếu đổi vòng lặp thành `for (int value : values)`, phần tử `null` sẽ gây `NullPointerException` **ngay khi được unbox để gán cho biến vòng lặp**, trước khi chạy phần thân cho phần tử đó.

Tránh tương tự khi unbox kết quả `Map.get(key)`: lời gọi này có thể trả về `null` nếu không có khóa hoặc khóa được ánh xạ đến `null`. Có thể dùng giá trị mặc định phù hợp, kiểm tra `null`, hoặc phân biệt trường hợp khóa không tồn tại bằng `containsKey`.

### 3.2. So sánh giá trị thay vì danh tính đối tượng

`==` giữa hai biến `Integer` kiểm tra **tham chiếu có trỏ cùng đối tượng hay không**, không phải cách đáng tin cậy để so sánh giá trị số. Một số giá trị boxing có thể dùng đối tượng được lưu đệm, khiến kết quả `==` dễ gây hiểu nhầm.

```java
Integer a = 1000;
Integer b = 1000;

System.out.println(a.equals(b)); // true: cùng giá trị
// Không dùng a == b để kết luận hai số có bằng nhau hay không.
```

Dùng `a.equals(b)` khi biết chắc `a` khác `null`; dùng `Objects.equals(a, b)` nếu cần so sánh an toàn khi có `null` (`Objects` được bổ sung từ Java 7). Với phép toán số học, kiểu nguyên thủy thường tự nhiên và tiết kiệm bộ nhớ hơn.

## 4. For-each sử dụng thông tin kiểu từ collection

Vòng lặp tăng cường (enhanced `for`, thường gọi là *for-each*) từ Java 5 có hai nhóm đầu vào:

1. **Mảng**: `int[]`, `String[]` và các mảng khác.
2. **Đối tượng triển khai `Iterable<T>`**: chẳng hạn `List<T>` và `Set<T>`.

Ví dụ:

```java
int[] rawScores = {7, 9};
for (int score : rawScores) {
    System.out.println(score); // Không boxing/unboxing khi duyệt mảng int[]
}

List<Integer> boxedScores = new ArrayList<Integer>();
boxedScores.add(7);
boxedScores.add(9);
for (Integer score : boxedScores) {
    System.out.println(score); // Biến score vẫn là Integer
}
for (int score : boxedScores) {
    System.out.println(score); // Unboxing từng Integer để gán vào int
}
```

Với một `Iterable<Integer>` như `List<Integer>`, cách duyệt for-each gần tương đương với việc sử dụng `Iterator<Integer>`:

```java
for (java.util.Iterator<Integer> it = boxedScores.iterator(); it.hasNext(); ) {
    int score = it.next(); // it.next() trả Integer; phép gán unbox
    System.out.println(score);
}
```

Điều này giải thích vì sao **generics và for-each kết nối trực tiếp**: kiểu phần tử do `Iterable<Integer>`/`Iterator<Integer>` công bố cho phép trình biên dịch kiểm tra kiểu biến vòng lặp. Với `Iterable<? extends Number>`, có thể khai báo biến vòng lặp là `Number`.

Một số giới hạn cần biết:

- For-each duyệt lần lượt các phần tử nhưng **không cung cấp chỉ số**. Nếu cần vị trí để cập nhật một `List`, dùng vòng lặp theo chỉ số hoặc phương thức phù hợp.
- **Thứ tự duyệt phụ thuộc collection**: `ArrayList` theo thứ tự danh sách; `HashSet` không cam kết thứ tự; `LinkedHashSet` giữ thứ tự chèn.
- `Map<K, V>` **không trực tiếp triển khai `Iterable`**. Muốn dùng for-each, duyệt `entrySet()`, `keySet()` hoặc `values()`.
- Phương thức `Iterable.forEach(...)` và `Collection.removeIf(...)` xuất hiện từ **Java 8**, khác với cú pháp vòng lặp for-each từ Java 5. Cú pháp vòng lặp cho phép `break` và `continue` trực tiếp; lambda truyền vào `forEach` không dùng chúng để điều khiển vòng lặp bao quanh.

### Duyệt map với kiểu khóa và giá trị rõ ràng

```java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Integer> stock = new LinkedHashMap<String, Integer>();
stock.put("Bút", 3);
stock.put("Vở", 5);

for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    String product = entry.getKey();
    int quantity = entry.getValue(); // Integer -> int
    System.out.println(product + ": " + quantity);
}
```

Ở đây, `Map<String, Integer>` xác định kiểu khóa/giá trị; `entrySet()` cung cấp một `Set<Map.Entry<String, Integer>>` để for-each duyệt; giá trị `Integer` được unbox thành `int`. `LinkedHashMap` bảo toàn thứ tự chèn của các mục, trong khi `HashMap` không bảo đảm thứ tự duyệt.

## 5. Ví dụ hoàn chỉnh: tính trung bình và xử lý dữ liệu thiếu

Giả sử một hệ thống nhận danh sách điểm, có thể có `null` vì dữ liệu chưa được nhập. Ta chỉ tính trên các điểm hợp lệ.

```java
import java.util.ArrayList;
import java.util.List;

public class ScoreSummary {
    public static void main(String[] args) {
        List<Integer> scores = new ArrayList<Integer>();
        scores.add(6);
        scores.add(8);
        scores.add(null);
        scores.add(10);

        long total = 0;
        int validCount = 0;

        for (Integer score : scores) {
            if (score == null) {
                continue;
            }

            total += score; // Unbox Integer; cộng vào long
            validCount++;
        }

        double average = validCount == 0
                ? 0.0
                : (double) total / validCount;

        System.out.println("Số điểm hợp lệ: " + validCount);
        System.out.println("Tổng điểm: " + total);
        System.out.println("Trung bình: " + average);
    }
}
```

Kết quả:

```text
Số điểm hợp lệ: 3
Tổng điểm: 24
Trung bình: 8.0
```

Phân tích từng lớp cơ chế:

1. `List<Integer>` bắt buộc điểm hợp lệ là `Integer`; `null` vẫn được cho phép bởi `ArrayList`.
2. Các lời gọi `scores.add(6)`, `scores.add(8)` và `scores.add(10)` tự boxing.
3. For-each lấy mỗi phần tử theo kiểu `Integer`, nhờ đó có thể kiểm tra `null` trước khi tính.
4. `total += score` tự unbox `score`, sau đó thực hiện phép cộng số học. Dùng `long` cho biến tổng giúp giảm nguy cơ tràn số so với dùng `int`, dù `long` vẫn có giới hạn.
5. Ép `total` sang `double` trước phép chia để tránh phép chia nguyên; kiểm tra `validCount == 0` để xử lý danh sách trống/toàn `null`.

**Khi thiết kế dữ liệu thực tế**, nên xác định từ đầu liệu `null` có nghĩa là “chưa nhập”, “không hợp lệ” hay “không có giá trị”. Nếu dữ liệu không cho phép thiếu, hãy chặn `null` sớm thay vì buộc mọi vòng lặp tự xử lý.

## 6. Generics giúp viết thuật toán duyệt tái sử dụng được

`List<Integer>` **không phải** kiểu con của `List<Number>`, dù `Integer` là kiểu con của `Number`. Generics trong Java mặc định là **bất biến** (*invariant*). Nếu cần đọc số từ nhiều collection có kiểu số khác nhau, dùng wildcard giới hạn trên:

```java
import java.util.List;

public class NumberTotals {
    static double sum(Iterable<? extends Number> numbers) {
        double result = 0.0;
        for (Number number : numbers) {
            if (number != null) {
                result += number.doubleValue();
            }
        }
        return result;
    }

    public static void main(String[] args) {
        List<Integer> integers = List.of(1, 2, 3);
        List<Double> decimals = List.of(1.5, 2.5);

        System.out.println(sum(integers)); // 6.0
        System.out.println(sum(decimals)); // 4.0
    }
}
```

`List.of(...)` trong ví dụ này yêu cầu Java 9 trở lên; phần **generics, wildcard, `Iterable` và for-each** đều đã có từ Java 5.

Ở đây:

- `? extends Number` nói rằng thuật toán **đọc** phần tử thuộc một kiểu con nào đó của `Number`, nhưng chưa biết chính xác là kiểu con nào.
- `for (Number number : numbers)` hợp lệ vì mọi phần tử đều có thể được nhìn nhận như `Number`.
- Không thể tự ý thêm một `Integer` vào `List<? extends Number>`: collection thực tế có thể là `List<Double>`.
- Khi API cần **nhận phần tử để thêm vào**, `Collection<? super Integer>` có thể phù hợp hơn: nó chấp nhận `Integer` và các collection có kiểu phần tử là một siêu kiểu của `Integer`. Tuy nhiên, đọc từ nó chỉ được đảm bảo kiểu `Object`.

Đây là nguyên tắc **PECS**: *Producer Extends, Consumer Super*. Nó giúp thiết kế hàm làm việc với collections mà vẫn giữ kiểm tra kiểu và khả năng dùng for-each. Lưu ý `doubleValue()` là phép chuyển đổi kiểu số; với số tiền hoặc yêu cầu độ chính xác thập phân tuyệt đối, cần mô hình số phù hợp như `BigDecimal`.

## 7. Thay đổi collection khi đang duyệt

For-each thuận tiện nhất cho trường hợp **đọc** các phần tử. Thay đổi cấu trúc của cùng một collection trực tiếp bên trong vòng lặp có thể khiến iterator phát hiện thay đổi và ném `ConcurrentModificationException`:

```java
List<Integer> numbers = new ArrayList<Integer>();
numbers.add(1);
numbers.add(2);
numbers.add(3);

// Tránh làm như sau:
// for (Integer number : numbers) {
//     if (number % 2 == 0) {
//         numbers.remove(number);
//     }
// }
```

Nếu cần vừa duyệt vừa xóa, dùng `Iterator.remove()` trên chính iterator đang duyệt:

```java
import java.util.Iterator;

for (Iterator<Integer> it = numbers.iterator(); it.hasNext(); ) {
    Integer number = it.next();
    if (number != null && number % 2 == 0) {
        it.remove();
    }
}
// numbers còn [1, 3]
```

Trong Java 8 trở lên có thể viết gọn:

```java
numbers.removeIf(number -> number != null && number % 2 == 0);
```

`removeIf` chỉ hoạt động nếu collection hỗ trợ xóa. Danh sách tạo bởi `List.of` không hỗ trợ thao tác này; cần một collection có thể thay đổi như `ArrayList`. Cơ chế phát hiện thay đổi kiểu *fail-fast* là hành vi **nỗ lực tối đa**, không phải công cụ bảo đảm an toàn khi nhiều luồng cùng truy cập; với xử lý đa luồng phải chọn chiến lược đồng bộ hoặc collection phù hợp.

## 8. Các lỗi dễ gặp và cách lựa chọn trong Java hiện đại

| Tình huống | Vấn đề | Cách xử lý |
| --- | --- | --- |
| `List<int> nums` | Generics không nhận kiểu nguyên thủy làm đối số kiểu. | Dùng `List<Integer>`; với lượng lớn số nguyên thuần túy, cân nhắc `int[]`. |
| `for (int n : boxedList)` khi có `null` | Unboxing `null` ném `NullPointerException`. | Duyệt bằng `Integer`, kiểm tra `null` trước; hoặc bảo đảm collection không chứa `null`. |
| `Integer a, b; a == b` | So sánh danh tính đối tượng. | Dùng `equals` hoặc `Objects.equals` khi cần an toàn với `null`. |
| `List<Number> list = integerList` | Generics bất biến, không gán được `List<Integer>` cho `List<Number>`. | Nếu chỉ đọc, dùng `List<? extends Number>` / `Iterable<? extends Number>`. |
| Xóa phần tử khỏi `List` bằng chính `list.remove(...)` trong for-each | Làm thay đổi cấu trúc trong lúc iterator đang duyệt. | Dùng `Iterator.remove()` hoặc `removeIf` (Java 8+). |
| `List.of(...)` rồi gọi `add`/`remove` | Danh sách này không hỗ trợ thay đổi. | Dùng `new ArrayList<>(List.of(...))` khi cần chỉnh sửa. |
| Duyệt `HashSet`/`HashMap` rồi dựa vào thứ tự quan sát được | Hai cấu trúc này không bảo đảm thứ tự duyệt. | Chọn `List`, `LinkedHashSet` hoặc `LinkedHashMap` nếu cần thứ tự phù hợp. |
| `Arrays.asList(new int[] {1, 2})` | Đối số là một **mảng `int[]`**, không tự biến thành hai `Integer`; kết quả là `List<int[]>` một phần tử. | Dùng `List.of(1, 2)` (Java 9+) hoặc thêm từng giá trị vào `List<Integer>`. |
| Dùng `List<Integer>` cho hàng triệu phép tính số học nặng | Boxing/unboxing và đối tượng có thể tốn bộ nhớ và chi phí xử lý. | Cân nhắc `int[]` hoặc `IntStream` (Java 8+) nếu phù hợp bài toán. |
| Dùng `raw List`, ví dụ `List values = ...` | Mất kiểm tra kiểu generic, có thể phát sinh lỗi ép kiểu ở runtime. | Khai báo tham số kiểu đầy đủ; chỉ xử lý raw type khi tích hợp mã cũ thật sự cần thiết. |

Hai lưu ý thực hành:

- **Collection không quyết định có boxing hay không; kiểu phần tử mới quyết định.** Duyệt `int[]` bằng for-each không boxing; thêm `int` vào `List<Integer>` cần boxing; lấy `Integer` từ `List<Integer>` vào biến `Integer` không cần unboxing.
- **Generics không tự biến đổi dữ liệu.** `List<Integer>` là hợp đồng kiểu tại biên dịch; nó không tự kiểm tra giới hạn số, loại `null`, sắp xếp hay làm collection an toàn cho đa luồng. Các yêu cầu đó phải được giải quyết riêng.

## 9. Tự kiểm tra

**Câu 1.** Đoạn mã sau chạy thế nào?

```java
List<Integer> data = new ArrayList<Integer>();
data.add(2);
data.add(null);

for (int x : data) {
    System.out.println(x);
}
```

**Đáp án:** In `2`, rồi ném `NullPointerException` khi unbox phần tử `null` vào biến `int x`. Nếu cần bỏ qua giá trị thiếu, dùng biến vòng lặp kiểu `Integer` và kiểm tra trước khi unbox.

**Câu 2.** Có thể truyền `List<Integer>` vào hàm nhận `Iterable<? extends Number>` không? Có thể thêm `42` vào tham số `Iterable<? extends Number>` trong hàm không?

**Đáp án:** Có thể truyền, vì `Integer` kế thừa `Number` và `List<Integer>` triển khai `Iterable<Integer>`. Không thể gọi `add` trên `Iterable` vì giao diện này không có phương thức `add`; ngay cả với `List<? extends Number>`, cũng không được thêm một `Integer` bất kỳ do chưa biết chính xác kiểu phần tử.

**Câu 3.** Vì sao vòng lặp sau không cần boxing?

```java
int[] values = {1, 2, 3};
for (int value : values) {
    System.out.println(value);
}
```

**Đáp án:** Mảng lưu trực tiếp các phần tử kiểu `int` và biến vòng lặp cũng là `int`, nên không phát sinh chuyển đổi `int` ↔ `Integer`.

## 10. Ghi nhớ để áp dụng

Khi gặp một đoạn mã như `for (int n : listOfIntegers)`, hãy tự đặt bốn câu hỏi: collection đó lưu phần tử **kiểu gì**; generics cho trình biên dịch biết **điều gì**; có **boxing/unboxing** ở vị trí nào; và for-each lấy phần tử qua **mảng hay `Iterable`**? Trả lời đúng bốn câu hỏi này giúp dự đoán lỗi kiểu, `null`, hiệu năng và hành vi duyệt trước khi chạy chương trình.

Nền tảng từ Java 5 này vẫn là một phần thiết yếu của Java hiện đại. Các API mới hơn như `List.of`, `removeIf` hay `IntStream` bổ sung lựa chọn, nhưng không thay thế nhu cầu hiểu sự tương tác giữa generics, collections, boxing và for-each.
