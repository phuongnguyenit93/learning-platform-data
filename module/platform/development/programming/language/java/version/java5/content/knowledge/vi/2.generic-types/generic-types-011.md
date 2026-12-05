# Giới hạn sử dụng kiểu nguyên thủy làm đối số kiểu

## 1. Bài toán: vì sao `List<int>` không hợp lệ?

Generics được bổ sung từ **Java 5** để tái sử dụng lớp, giao diện và phương thức với các kiểu dữ liệu khác nhau mà vẫn kiểm tra kiểu khi biên dịch. Một nguyên tắc cơ bản vẫn đúng trong Java hiện đại là: **đối số kiểu của generics phải là kiểu tham chiếu (*reference type*), không được là kiểu nguyên thủy (*primitive type*)**.

```java
import java.util.ArrayList;
import java.util.List;

// List<int> numbers = new ArrayList<int>(); // LỖI BIÊN DỊCH

List<Integer> numbers = new ArrayList<>();   // ĐÚNG
numbers.add(10);                             // 10 được boxing thành Integer
int first = numbers.get(0);                  // Integer được unboxing thành int
```

Vì thế, nếu cần một danh sách chứa các giá trị số nguyên theo API `List<E>`, ta viết `List<Integer>`, không viết `List<int>`. Quy tắc tương tự áp dụng cho `Set<boolean>`, `Map<long, double>`, `Optional<int>` hay `Box<char>`: tất cả đều là khai báo không hợp lệ.

Điểm quan trọng không nằm ở việc `int` không thể được lưu trữ hay xử lý trong Java. `int` vẫn hoạt động bình thường với biến, tham số phương thức, mảng và toán tử. **Giới hạn chỉ xuất hiện khi dùng kiểu nguyên thủy ở vị trí đối số kiểu generic.**

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt kiểu nguyên thủy với kiểu tham chiếu khi truyền đối số kiểu cho generics.
2. Ánh xạ tám kiểu nguyên thủy sang các lớp wrapper và giải thích *autoboxing/unboxing*.
3. Nhận diện lỗi liên quan đến `null`, so sánh đối tượng, overload và tạo collection từ mảng nguyên thủy.
4. Lựa chọn giữa `List<Integer>`, `int[]`, `IntStream` và các API chuyên biệt theo nhu cầu sử dụng.
5. Thiết kế API generic rõ ràng mà không giả định `T` có thể là một kiểu nguyên thủy.

## 2. Kiểu nguyên thủy và kiểu tham chiếu khác nhau thế nào?

Java có tám kiểu nguyên thủy, dùng để biểu diễn giá trị như số, ký tự hoặc logic. Chúng không phải đối tượng của các lớp wrapper tương ứng. Ngược lại, `String`, `Integer`, `List<Integer>`, `int[]` và các lớp do lập trình viên định nghĩa là **kiểu tham chiếu**.

| Kiểu nguyên thủy | Wrapper tương ứng | Đối số generic hợp lệ |
| --- | --- | --- |
| `boolean` | `Boolean` | `List<Boolean>` |
| `byte` | `Byte` | `List<Byte>` |
| `short` | `Short` | `List<Short>` |
| `char` | `Character` | `List<Character>` |
| `int` | `Integer` | `List<Integer>` |
| `long` | `Long` | `List<Long>` |
| `float` | `Float` | `List<Float>` |
| `double` | `Double` | `List<Double>` |

Một số ví dụ cụ thể:

```java
// Các dạng sau không hợp lệ:
// List<double> temperatures;
// Set<char> letters;
// Map<int, boolean> flags;
// Optional<long> timestamp;

// Dùng wrapper cho đối số kiểu generic:
List<Double> temperatures = new ArrayList<>();
Map<Integer, Boolean> flags = new java.util.HashMap<>();
```

`void` không phải kiểu giá trị nguyên thủy để đặt vào `List<void>`. Lớp `Void` tồn tại trong Java và có thể xuất hiện trong API generic để diễn đạt kết quả không mang giá trị, ví dụ `CompletableFuture<Void>`; nó không làm `void` trở thành đối số kiểu hợp lệ.

### Ngoại lệ dễ nhầm: `int[]` là kiểu tham chiếu

Mảng chứa phần tử nguyên thủy vẫn là **một đối tượng mảng**, vì vậy chính kiểu mảng `int[]` được phép là đối số generic:

```java
List<int[]> batches = new ArrayList<>(); // HỢP LỆ: E = int[]
batches.add(new int[] {1, 2, 3});
batches.add(new int[] {4, 5});

int[] firstBatch = batches.get(0);
System.out.println(firstBatch[1]); // 2
System.out.println(batches.size()); // 2 mảng, không phải 5 số nguyên
```

`List<int[]>` là **danh sách các mảng `int`**, không phải danh sách có kiểu phần tử `int`. Đó là hai cấu trúc dữ liệu với ngữ nghĩa khác nhau.

## 3. Giới hạn này đến từ mô hình generics của Java

Java sử dụng cơ chế **type erasure** (*xóa kiểu*) cho generics: trình biên dịch kiểm tra tính nhất quán của đối số kiểu và ràng buộc kiểu; khi sinh bytecode, phần lớn tham số kiểu được thay bằng giới hạn của nó (hoặc `Object` nếu không bị ràng buộc). Khi cần, trình biên dịch chèn thao tác ép kiểu và các phương thức cầu nối để giữ hành vi đa hình.

Trong mô hình generic hiện hành, `T` biểu diễn một **kiểu tham chiếu**; trình biên dịch không tạo một phiên bản chuyên biệt `Box<int>` lưu `int` trực tiếp chỉ vì người gọi truyền giá trị `int`. Vì thế:

```java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}

Box<Integer> number = new Box<>(42); // Hợp lệ
// Box<int> invalid = new Box<int>(42); // Không hợp lệ
```

Lời gọi `new Box<>(42)` bên trên hợp lệ vì `42` được chuyển thành `Integer` để phù hợp với kiểu `Box<Integer>` mà trình biên dịch suy luận từ ngữ cảnh. **Suy luận kiểu không loại bỏ giới hạn của generics.**

Với phương thức generic, nguyên tắc cũng vậy:

```java
static <T> T identity(T value) {
    return value;
}

int result = identity(7); // int -> Integer -> T -> Integer -> int
```

Tại nguồn gọi, Java tự boxing `7` thành `Integer` rồi tự unboxing giá trị trả về thành `int`; điều đó **không có nghĩa** `T` đã được thay bằng kiểu nguyên thủy `int`.

Vì mỗi biểu thức boxing/unboxing có thể tạo thao tác bổ sung hoặc phát sinh lỗi, người thiết kế API cần biết sự chuyển đổi này đang diễn ra.

## 4. Wrapper, autoboxing và unboxing từ Java 5

Các lớp wrapper (`Integer`, `Long`, `Double`...) cung cấp kiểu tham chiếu tương ứng cho giá trị nguyên thủy. Java 5 cũng đưa vào **autoboxing** (tự chuyển nguyên thủy sang wrapper) và **unboxing** (tự lấy giá trị nguyên thủy từ wrapper), giúp dùng collection generic thuận tiện hơn.

```java
int primitive = 21;

Integer boxed = primitive; // Autoboxing: int -> Integer
int restored = boxed;      // Unboxing: Integer -> int

List<Integer> ages = new ArrayList<>();
ages.add(21);              // Tương đương boxing để gọi add(Integer)
ages.add(30);

int age = ages.get(0);     // Tự unboxing kết quả Integer
```

Ở chỗ cần chuyển đổi một cách tường minh, wrapper còn có các API hữu ích:

```java
int quantity = Integer.parseInt("125");     // String -> int
Integer object = Integer.valueOf("125");   // String -> Integer
long distance = Long.parseLong("4000");    // String -> long
double ratio = Double.parseDouble("0.75"); // String -> double
```

`parseInt` và `valueOf` có mục đích trả về khác nhau: `parseInt` trả về `int`, còn `valueOf` trả về `Integer`. Lựa chọn theo hợp đồng của API gọi đến; không cần chủ động bọc mọi biến nguyên thủy thành wrapper.

### `T extends Number` vẫn không chấp nhận `int`

Giới hạn kiểu cho phép một phương thức làm việc với nhiều lớp số:

```java
static <T extends Number> double average(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }
    double total = 0.0;
    for (T value : values) {
        total += value.doubleValue();
    }
    return total / values.size();
}

double a = average(List.of(1, 2, 3));       // List<Integer>
double b = average(List.of(1.5, 2.5, 3.5)); // List<Double>
```

`T` là `Integer` hoặc `Double` (đều là kiểu con của `Number`), không phải `int` hay `double`. Phương thức trên minh họa sử dụng chung các kiểu số; chuyển sang `double` có thể mất chính xác đối với một số giá trị lớn hoặc bài toán đòi hỏi số thập phân chính xác, vì vậy không nên dùng thuật toán này cho phép tính tiền tệ hoặc số nguyên lớn nếu yêu cầu độ chính xác tuyệt đối.

> **Lưu ý phiên bản:** `List.of(...)` được đưa vào Java 9; cú pháp `new ArrayList<>()` có từ Java 7. Chúng còn thông dụng trong Java hiện đại. Khi thực sự phải biên dịch trên Java 5, thay bằng `Arrays.asList(...)` và `new ArrayList<Integer>()` tương ứng. Bản thân quy tắc đối số generic, wrapper và boxing/unboxing đã có từ Java 5.

## 5. Hệ quả thực tế: null, so sánh và overload

Việc dùng `Integer` thay `int` không chỉ là khác nhau ở cú pháp. Wrapper là kiểu tham chiếu, có thể mang giá trị `null` và có ngữ nghĩa đối tượng.

### 5.1. Unboxing `null` gây `NullPointerException`

```java
List<Integer> scores = new ArrayList<>();
scores.add(null); // ArrayList cho phép null

Integer maybeScore = scores.get(0); // Hợp lệ: nhận null
// int score = maybeScore;          // Ném NullPointerException khi chạy
```

Nguy cơ này cũng xuất hiện với wrapper nằm trong `Map`, giá trị trả về của API hay kết quả phép toán:

```java
Map<String, Integer> stock = new java.util.HashMap<>();
stock.put("book", 4);

// int pencils = stock.get("pencil"); // get trả về null -> unboxing lỗi

int pencils = stock.getOrDefault("pencil", 0); // An toàn trong trường hợp thiếu khóa
```

`getOrDefault` chỉ dùng giá trị dự phòng khi khóa **không có ánh xạ**; nếu bản đồ chứa khóa với giá trị `null`, kết quả vẫn có thể là `null` và unboxing vẫn lỗi. Khi hợp đồng cho phép lưu `null`, cần kiểm tra rõ ràng:

```java
Integer count = stock.get("book");
if (count != null) {
    int available = count;
    System.out.println(available);
}
```

Các collection tạo bằng `List.of(...)` không chấp nhận phần tử `null`, nhưng không thể suy ra rằng mọi `List<Integer>` đều không chứa `null`. Hãy làm rõ chính sách null ở ranh giới API.

### 5.2. Dùng `.equals` để so sánh giá trị wrapper

Đối với hai biến nguyên thủy, `==` so sánh giá trị. Đối với hai biến tham chiếu `Integer`, `==` kiểm tra có trỏ tới cùng đối tượng hay không:

```java
Integer left = Integer.valueOf(1000);
Integer right = Integer.valueOf(1000);

System.out.println(left.equals(right)); // true: cùng giá trị
// left == right so sánh danh tính đối tượng; không dùng để so sánh số

int x = left;
int y = right;
System.out.println(x == y);             // true: so sánh hai int
```

Một số wrapper có thể được tái sử dụng qua cơ chế cache, nên thử nghiệm `==` trên vài giá trị nhỏ đôi khi cho kết quả `true`; không được dựa vào hiện tượng đó để viết logic. Dùng `equals` (khi chắc chắn khác null), `Objects.equals(left, right)` (nếu có thể null) hoặc so sánh sau khi unboxing đã kiểm soát null.

### 5.3. `List<Integer>.remove(int)` là xóa theo vị trí

Một lỗi dễ gặp là nhầm giá trị nguyên thủy `int` với đối tượng `Integer` ở các phương thức overload:

```java
List<Integer> values = new ArrayList<>(List.of(10, 20, 30));

values.remove(1);                    // Gọi remove(int index): xóa phần tử 20
System.out.println(values);          // [10, 30]

values.remove(Integer.valueOf(10));  // Gọi remove(Object): xóa giá trị 10
System.out.println(values);          // [30]
```

Lý do là `List` có cả `remove(int index)` và `remove(Object o)`. Một biểu thức `int` chọn overload theo chỉ số; truyền `Integer` chọn overload nhận đối tượng. Khi đọc hoặc bảo trì mã, cần phân biệt rõ mục đích xóa theo vị trí và xóa theo giá trị.

## 6. `Arrays.asList(int[])` không tạo ra `List<Integer>`

`Arrays.asList` là một phương thức generic nhận các phần tử kiểu `T`. Nếu truyền **một mảng `int[]`**, mảng đó được xem là một đối tượng thuộc kiểu tham chiếu `int[]`, tức là **một phần tử** của danh sách:

```java
int[] raw = {3, 5, 8};

List<int[]> oneArray = java.util.Arrays.asList(raw);
System.out.println(oneArray.size()); // 1
System.out.println(oneArray.get(0)[1]); // 5

// List<Integer> wrong = java.util.Arrays.asList(raw); // Không hợp lệ
```

Trái lại, khi truyền các giá trị `int` riêng lẻ, phương thức được suy luận với `T = Integer` nhờ boxing:

```java
List<Integer> threeNumbers = java.util.Arrays.asList(3, 5, 8);
System.out.println(threeNumbers.size()); // 3
```

Khi muốn chuyển **mọi phần tử của một mảng `int[]`** thành `List<Integer>`, có thể duyệt và boxing từng phần tử:

```java
int[] raw = {3, 5, 8};
List<Integer> boxed = new ArrayList<>(raw.length);

for (int n : raw) {
    boxed.add(n);
}

System.out.println(boxed); // [3, 5, 8]
```

Hoặc từ Java 8, dùng stream:

```java
List<Integer> boxed = java.util.Arrays.stream(raw)
        .boxed()
        .collect(java.util.stream.Collectors.toList());
```

`boxed()` đánh dấu chính xác bước chuyển từ `IntStream` mang giá trị `int` sang `Stream<Integer>` mang wrapper. Bước này thuận tiện khi một API thật sự yêu cầu `List<Integer>`, nhưng không cần thiết nếu công việc chỉ là tính tổng, lọc hoặc thống kê trực tiếp trên các số nguyên thủy.

## 7. Hiệu năng và bộ nhớ: chọn cấu trúc dữ liệu phù hợp

Tính an toàn kiểu không bảo đảm chi phí lưu trữ và thực thi như nhau. Mảng `int[]` chứa các phần tử số nguyên thủy, trong khi `List<Integer>` lưu các tham chiếu đến đối tượng `Integer` (cách bố trí thực tế và các tối ưu hóa cụ thể phụ thuộc JVM). Khi xử lý khối lượng dữ liệu lớn, việc tạo hoặc giữ wrapper có thể làm tăng lượng cấp phát, áp lực thu gom rác và mức sử dụng bộ nhớ.

| Lựa chọn | Phần tử hoặc kết quả | Nên dùng khi | Điều cần lưu ý |
| --- | --- | --- | --- |
| `int[]` | Các giá trị `int` | Dữ liệu số lượng lớn, truy cập bằng chỉ số, cần kiểm soát bộ nhớ | Kích thước cố định; tự quản lý thao tác thêm/xóa |
| `List<Integer>` | Wrapper `Integer` | Cần API collection, thay đổi kích thước, kết hợp với API generic | Có boxing/unboxing, có thể chứa `null` tùy implementation |
| `IntStream` | Luồng các giá trị `int` | Lọc, biến đổi, thống kê và tổng hợp số nguyên | Luồng chỉ được tiêu thụ một lần; không phải collection lưu trữ |
| `OptionalInt` | Có hoặc không có một giá trị `int` | Trả về kết quả số có thể vắng mặt | Không đồng nhất với `Optional<Integer>` ở kiểu và API |
| `IntUnaryOperator`, `IntPredicate` | Hàm nhận `int` | Callback tính toán số lặp lại | Chỉ chuyên cho kiểu `int`; không thay thế mọi loại generic |

Không nên giả định stream luôn nhanh hơn vòng lặp. Với tác vụ hiệu năng nhạy cảm, đo trên dữ liệu và môi trường thực tế; ưu tiên API rõ ràng, sau đó tối ưu điểm đã xác định là nút thắt.

### 7.1. Stream chuyên cho kiểu nguyên thủy

Java 8 bổ sung `IntStream`, `LongStream` và `DoubleStream` cùng các thao tác chuyên cho từng loại số. Chúng giúp thực hiện chuỗi phép toán mà không phải boxing **mỗi phần tử chỉ để đưa qua một `Stream<Integer>`**:

```java
import java.util.Arrays;
import java.util.OptionalInt;

int[] prices = {10, 25, 15, 30};

int sum = Arrays.stream(prices)
        .filter(p -> p >= 15)
        .sum(); // 25 + 15 + 30 = 70

OptionalInt maximum = Arrays.stream(prices).max();
int maxOrZero = maximum.orElse(0);

System.out.println(sum);       // 70
System.out.println(maxOrZero); // 30
```

`OptionalInt` biểu diễn giá trị `int` có thể có hoặc không, chẳng hạn kết quả `max()` của một luồng rỗng. `orElse(0)` là lựa chọn mặc định của ví dụ; trong nghiệp vụ thật, giá trị mặc định phải mang ý nghĩa phù hợp, hoặc dùng `isPresent()` / `orElseThrow()` để phân biệt trường hợp không có dữ liệu.

Với một `Stream<Integer>` đã tồn tại, có thể chuyển sang phần xử lý số nguyên thủy khi cần:

```java
List<Integer> ages = List.of(18, 25, 30);
int total = ages.stream().mapToInt(Integer::intValue).sum();
```

Các phần tử trong `ages` vẫn là wrapper; `mapToInt` chỉ chuyển bước xử lý tiếp theo sang `IntStream`. Ngoài ra, phép tính tổng kiểu `int` vẫn có thể bị tràn số. Nếu tổng dự kiến vượt giới hạn `int`, có thể chuyển sang `long` trước khi cộng:

```java
long safeSum = ages.stream().mapToLong(Integer::longValue).sum();
```

`long` tăng phạm vi biểu diễn nhưng bản thân nó cũng có giới hạn; không coi là giải pháp cho mọi mức độ lớn của dữ liệu.

### 7.2. Các giao diện hàm chuyên cho nguyên thủy

API hàm trong Java 8 có các dạng như `IntPredicate`, `IntConsumer`, `IntFunction<R>`, `ToIntFunction<T>`, `IntSupplier` và `IntUnaryOperator` để diễn đạt rõ việc nhận/trả một kiểu nguyên thủy:

```java
import java.util.function.IntPredicate;
import java.util.function.IntUnaryOperator;

IntPredicate even = n -> n % 2 == 0;
IntUnaryOperator square = n -> n * n;

System.out.println(even.test(8));       // true
System.out.println(square.applyAsInt(5)); // 25
```

Điểm khác biệt so với `Predicate<Integer>` hoặc `Function<Integer, Integer>` là những kiểu này có phương thức nhận/trả trực tiếp `int`, giảm nhu cầu boxing tại giao diện hàm khi các thao tác dùng luồng chuyên biệt. Tuy nhiên, `n * n` vẫn có khả năng tràn `int` nếu `n` lớn.

## 8. Thiết kế API generic khi có dữ liệu nguyên thủy

### 8.1. Khi hợp đồng cần collection generic

Dùng wrapper tương ứng và thiết kế chữ ký rõ ràng:

```java
static void addAllScores(List<? super Integer> target, int[] incoming) {
    for (int score : incoming) {
        target.add(score); // Mỗi score boxing thành Integer
    }
}

List<Number> history = new ArrayList<>();
addAllScores(history, new int[] {7, 8, 9});
```

`? super Integer` cho phép truyền `List<Integer>`, `List<Number>` hoặc `List<Object>` làm đích. Trường hợp này cho thấy generics vẫn tái sử dụng được khi **đầu vào là mảng nguyên thủy**; chỉ những giá trị được thêm vào collection cần boxing.

### 8.2. Khi xử lý dãy số thuần túy

Nếu không cần API collection generic, hãy cân nhắc nhận `int[]` hoặc `IntStream` trực tiếp:

```java
static long sumAsLong(int[] data) {
    long result = 0;
    for (int value : data) {
        result += value;
    }
    return result;
}
```

Phương thức này không sử dụng đối số kiểu generic và không cần tạo wrapper. Nó phù hợp khi yêu cầu chỉ liên quan đến `int`. Đổi lại, nó không tự xử lý được `long[]` hoặc `double[]`; khi thực sự có nhu cầu hỗ trợ nhiều kiểu nguyên thủy, cân nhắc các overload có mục đích hoặc các API chuyên biệt thay vì giả định `<T>` nhận được tất cả các kiểu.

### 8.3. Không nhầm `List<Integer>` với `List<Number>`

Ngay cả sau khi chuyển từ `int` sang `Integer`, generics của Java vẫn **bất biến (*invariant*)**:

```java
List<Integer> ints = List.of(1, 2, 3);
// List<Number> nums = ints; // Không hợp lệ

List<? extends Number> readable = ints; // Hợp lệ: đọc dạng Number
Number first = readable.get(0);
```

Đây là quy tắc độc lập với giới hạn kiểu nguyên thủy. `Integer` là con của `Number`, nhưng `List<Integer>` không phải con của `List<Number>`. Chữ ký dùng wildcard (`? extends Number`, `? super Integer`) cho phép mở rộng loại collection được chấp nhận theo hướng đọc/ghi an toàn.

## 9. Ví dụ hoàn chỉnh: từ `int[]` sang API generic khi cần

Chương trình Java 9+ sau kết hợp cách xử lý số nguyên thủy với bước chuyển sang collection generic. Các phép tính cộng được thực hiện trực tiếp trên `int[]`; chỉ khi cần một `List<Integer>` để sử dụng API collection, chương trình mới boxing:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.OptionalInt;

public class PrimitiveGenericExample {
    static long sumAsLong(int[] values) {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }

    static <T> T first(List<T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách rỗng");
        }
        return values.get(0);
    }

    public static void main(String[] args) {
        int[] raw = {4, 8, 12};

        System.out.println(sumAsLong(raw)); // 24

        OptionalInt max = Arrays.stream(raw).max();
        System.out.println(max.orElse(0));  // 12

        List<Integer> boxed = new ArrayList<>();
        for (int value : raw) {
            boxed.add(value); // int -> Integer
        }

        Integer object = first(boxed);
        int primitive = object; // Integer -> int

        System.out.println(primitive); // 4
        System.out.println(boxed);     // [4, 8, 12]
    }
}
```

Trong ví dụ này, `first` thực sự được tham số hóa với `Integer`, còn `sumAsLong` nhận mảng `int[]` trực tiếp. Hai phương thức cùng hợp lệ nhưng có hợp đồng dữ liệu khác nhau: một phương thức tái sử dụng cho nhiều kiểu tham chiếu, phương thức còn lại chuyên xử lý số nguyên thủy.

## 10. Checklist lựa chọn và các sai lầm cần tránh

| Câu hỏi | Cách xử lý |
| --- | --- |
| Muốn viết `List<int>` để lưu dãy số nguyên? | Dùng `List<Integer>` khi cần collection hoặc `int[]` khi cần mảng số nguyên thủy. |
| Muốn dùng `Map<long, double>`? | Dùng `Map<Long, Double>`; cân nhắc chi phí boxing nếu có dữ liệu số lớn. |
| Muốn truyền `int` vào phương thức `<T> T identity(T)`? | Cho phép gọi nhờ boxing, nhưng `T` là kiểu wrapper, không phải `int`. |
| Muốn dùng `List<int[]>`? | Hợp lệ nếu thực sự cần **danh sách các mảng**; mỗi phần tử danh sách là một mảng. |
| Muốn `Arrays.asList(rawIntArray)` trở thành `List<Integer>`? | Không được; phải duyệt để boxing hoặc dùng `Arrays.stream(raw).boxed()`. |
| Gặp `NullPointerException` khi lấy `int` từ `Map<K, Integer>`? | Kiểm tra kết quả wrapper có `null` trước khi unboxing. |
| Muốn xử lý nhiều phép tính số mà hạn chế boxing? | Cân nhắc `int[]`, `IntStream`, `LongStream`, `DoubleStream` và hàm chuyên kiểu nguyên thủy. |
| Muốn so sánh hai `Integer`? | So sánh giá trị bằng `equals` hoặc sau khi unboxing an toàn; không dựa vào `==` giữa hai tham chiếu. |

### Câu hỏi tự kiểm tra

**1. `List<int[]>` có vi phạm quy tắc “generic chỉ nhận kiểu tham chiếu” không?**

Không. `int[]` là kiểu tham chiếu đến một đối tượng mảng; chỉ các **phần tử bên trong mảng** mới là kiểu nguyên thủy.

**2. Khi gọi `identity(5)` với phương thức `<T> T identity(T value)`, `T` có là `int` không?**

Không. Trình biên dịch dùng boxing thành `Integer` để lời gọi phù hợp với tham số kiểu tham chiếu. Nếu kết quả được gán cho `int`, Java tự unboxing.

**3. Tại sao `List<Integer>` có thể gây lỗi khi gán một phần tử cho `int`?**

Vì wrapper trong collection có thể là `null` (tùy collection và cách tạo). Unboxing `null` ném `NullPointerException`.

**4. Vì sao `Arrays.asList(new int[] {1, 2})` không trả về `List<Integer>`?**

Vì lời gọi nhận một đối số có kiểu `int[]` và suy luận `T = int[]`, nên danh sách tạo ra chứa **một mảng**. `Arrays.asList(1, 2)` mới cho danh sách gồm hai `Integer` sau boxing.

**5. Nếu nhiệm vụ chỉ là tính tổng một triệu giá trị `int`, có bắt buộc phải chuyển sang `List<Integer>`?**

Không. Có thể duyệt `int[]` hoặc dùng `IntStream` để xử lý trực tiếp; chỉ boxing khi cần tương tác với API đòi hỏi wrapper hoặc collection generic.

## Kết luận

Trong Java từ phiên bản 5 đến hiện nay, **generic type argument phải là kiểu tham chiếu**. `List<int>` không hợp lệ, còn `List<Integer>` hợp lệ nhờ lớp wrapper. Autoboxing/unboxing làm việc với các API generic thuận tiện hơn, nhưng có thể phát sinh chi phí xử lý và rủi ro `NullPointerException`. Đối với dữ liệu số, hãy chọn `int[]`, collection wrapper hoặc các API chuyên kiểu nguyên thủy theo đúng mục đích; giữ hợp đồng kiểu và ranh giới chuyển đổi rõ ràng để mã vừa tái sử dụng được vừa dễ bảo trì.
