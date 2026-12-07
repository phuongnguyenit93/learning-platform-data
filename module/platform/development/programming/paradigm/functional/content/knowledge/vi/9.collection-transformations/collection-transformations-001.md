# Ánh xạ (map) để biến đổi từng phần tử và giữ cấu trúc

## 1. Bắt đầu từ một nhu cầu quen thuộc: biến đổi cả danh sách

Một hệ thống bán hàng lưu giá của ba mặt hàng dưới dạng số cent:

```java
import java.util.List;

List<Long> prices = List.of(
    1_200L, 2_500L, 900L
);
```

Giao diện muốn hiển thị những số tiền đó dưới dạng chuỗi. Cách viết Java 17:

```java
List<String> labels = prices.stream()
    .map(cents -> cents + " cents")
    .toList();

// ["1200 cents", "2500 cents", "900 cents"]
```

Phép `map` ở đây không đổi ý nghĩa của việc **có ba vị trí** trong danh sách. Nó chỉ thay **giá trị tại mỗi vị trí** bằng kết quả của một phép biến đổi:

```text
Input List<Long>                 Output List<String>

index 0 ── 1200 ── format ─────► "1200 cents" ── index 0
index 1 ── 2500 ── format ─────► "2500 cents" ── index 1
index 2 ─── 900 ── format ─────►  "900 cents" ── index 2
```

Đó là trực giác quan trọng nhất:

> **Map áp dụng cùng một phép biến đổi cho từng phần tử, đặt kết quả vào cùng vị trí logic, thay vì chọn bỏ phần tử, làm phẳng cấu trúc hay gộp thành một giá trị.**

Bài này thuộc chương **Biến đổi tập hợp** của module **FUNCTIONAL_PROGRAMMING**. Module xây dựng tư duy lập trình hàm từ pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy và lazy evaluation; đồng thời giúp suy luận về tác dụng phụ, Functor/Monad và đánh đổi trong thiết kế phần mềm.

Chúng ta sử dụng **Java 17**, đặc biệt là `Stream.map`, `Optional.map` và kiểu dữ liệu miền bằng `record`. Khái niệm “giữ cấu trúc” sẽ được phát biểu chính xác, vì một container Java không nhất thiết có cùng quy luật với mọi container khác.

### Kết quả cần đạt

Sau bài, người học có thể:

1. Diễn đạt phép ánh xạ bằng ký hiệu `A → B` và `List<A> → List<B>`.
2. Phân biệt **mapper**, **nguồn phần tử**, **container kết quả** và **thời điểm đánh giá**.
3. Dùng `Stream.map` với lambda, method reference và `Function` có tên.
4. Giải thích vì sao map giữ số vị trí và thứ tự gặp phần tử trong một pipeline List có thứ tự.
5. Phân biệt map với `filter`, `flatMap`, `distinct`, `sorted` và `reduce`.
6. Hiểu `Optional.map` có ngữ nghĩa vắng mặt và quy tắc đặc biệt khi mapper trả null.
7. Nhận biết sự khác biệt giữa **map toán học** và lời gọi `map` cụ thể của Stream/Optional.
8. Phát biểu và kiểm tra hai luật Functor: identity và composition.
9. Dự đoán hành vi của `Stream.map` khi pipeline lazy, terminal operation dừng sớm hoặc bỏ qua mapper.
10. Xử lý dữ liệu lồng nhau mà không vô tình thay đổi cấu trúc.
11. Bảo vệ tính bất biến, null policy, thứ tự, dữ liệu số và hợp đồng lỗi.
12. Viết chương trình Java 17, JUnit 5, property/metamorphic tests và đánh giá đánh đổi hiệu năng.

## 2. Map là gì theo mô hình ngôn ngữ?

Một hàm thường:

```text
f : A → B
```

nhận một giá trị loại `A` rồi trả một giá trị loại `B`.

Map “nâng” `f` lên làm việc với những giá trị nằm trong một ngữ cảnh chứa nhiều phần tử:

```text
map(f) : List<A> → List<B>
```

Nếu danh sách đầu vào là:

```text
[a₁, a₂, a₃]
```

thì kết quả là:

```text
[f(a₁), f(a₂), f(a₃)]
```

Không có phần tử nào bị bỏ đi hoặc được chèn thêm **theo định nghĩa phép ánh xạ List thuần**.

### 2.1. Ví dụ tính bằng tay

Cho:

```text
f(x) = 2 × x

xs = [1, 4, 4, 7]
```

Khi ánh xạ:

```text
map(f, xs)
    = [2, 8, 8, 14]
```

Có bốn phần tử đầu vào và bốn phần tử đầu ra. Hai số 4 ở hai vị trí khác nhau vẫn cho hai số 8 ở hai vị trí tương ứng. **Map không tự loại giá trị lặp.**

### 2.2. Phép biến đổi không cần giữ cùng kiểu phần tử

```text
String → Integer
Order  → Quote
User   → DisplayName
Money  → String
```

`map` giữ cấu trúc chứa, không buộc `A` phải giống `B`.

### 2.3. Map là một hàm bậc cao

Map nhận một **hàm khác** (`f`) làm tham số; do đó map là *higher-order function*. Nó tách hai trách nhiệm:

- **Cách biến đổi một phần tử**: được mô tả bởi `f`.
- **Cách duyệt và giữ ngữ cảnh chứa phần tử**: do List/Stream/Optional hoặc container tương ứng xử lý.

## 3. “Giữ cấu trúc” là chính xác đến đâu?

Cụm “giữ cấu trúc” ở đây nói về **hình dạng logic của container theo phép map**, không phải bảo đảm mọi chi tiết của object Java:

| Ngữ cảnh | Điều thường được giữ khi map | Điều có thể thay đổi |
| --- | --- | --- |
| Danh sách có thứ tự | Số phần tử, vị trí, thứ tự gặp | Kiểu/giá trị phần tử |
| `Optional` có giá trị | Một slot có giá trị, nếu mapper non-null | Kiểu/giá trị |
| `Optional.empty()` | Vẫn empty | Không gọi mapper |
| Stream có thứ tự | Encounter order ở pipeline hợp lệ | Kiểu phần tử; thời điểm đánh giá |
| Stream không có encounter order | Số phần tử do map không tự lọc | Không có thứ tự để cam kết |
| Danh sách lồng nhau | Số nhóm và số phần tử mỗi nhóm nếu map ở từng tầng | Giá trị từng ô |
| Cây/ADT có map đúng luật | Dạng nhánh/nút theo định nghĩa container | Giá trị được chứa |

Map **không** cam kết:

- Giữ cùng instance List/Stream/Optional.
- Giữ reference identity của từng phần tử.
- Trả List mutable hay trả implementation cụ thể như ArrayList.
- Mọi callback chắc chắn chạy một lần khi dùng Java Stream lazy.
- Mọi giá trị được xử lý thành công nếu mapper có thể ném lỗi.
- Phần tử đầu ra non-null nếu mapper không có hợp đồng non-null.

### 3.1. “Structure” là khái niệm theo từng kiểu

Với List, ta nói **vị trí và số phần tử**.

Với Optional, ta nói **có một giá trị hoặc không có giá trị**; nhưng Java Optional có một ngoại lệ quan trọng khi mapper trả null.

Với một kiểu cây, ta nói **cấu trúc nhánh/nút** nếu phép map của cây được thiết kế đúng. Không thể bê nguyên khẳng định “giữ thứ tự List” sang một container không có thứ tự.

## 4. Phân biệt phép map với kiểu `Map<K,V>` trong Java

Java có interface:

```java
java.util.Map<K, V>
```

để lưu cặp khóa–giá trị. Đây không phải cùng một khái niệm với phép toán `map(f)` trong lập trình hàm.

```java
Map<String, Integer> stockBySku =
    Map.of("A", 3, "B", 5);
```

Tên `Map` mô tả **bảng ánh xạ từ khóa sang giá trị**, còn method `Stream.map` mô tả **biến đổi từng phần tử của một chuỗi**.

Có thể dùng Stream để biến đổi các entry của `Map<K,V>`, nhưng đó là một bài toán khác cần chính sách khóa, thứ tự, duplicate keys và collection đích. Bài này sẽ quay lại trường hợp đó ở phần ứng dụng.

## 5. Java 17: phiên bản mệnh lệnh và phiên bản map

Hãy chuyển danh sách SKU thành chuỗi chuẩn hóa.

### 5.1. Dùng vòng lặp

```java
List<String> raw = List.of(
    " a-1 ", " b-2 ", " c-3 "
);

List<String> normalized =
    new ArrayList<>();

for (String sku : raw) {
    normalized.add(
        sku.strip().toUpperCase(Locale.ROOT)
    );
}
```

Dữ liệu được chuyển đổi đúng và vòng lặp rất rõ. Tuy nhiên, nó phối hợp cùng lúc:

- Duyệt các phần tử.
- Tạo cấu trúc chứa kết quả.
- Gọi phép biến đổi.
- Thêm phần tử.

### 5.2. Dùng Stream.map

```java
List<String> normalized = raw.stream()
    .map(String::strip)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();
```

Ở đây:

- `raw.stream()` tạo nguồn xử lý.
- `map(String::strip)` mô tả bước biến đổi thứ nhất.
- `map(...)` mô tả bước thứ hai.
- `toList()` là terminal operation tạo List kết quả.

Hai bước map có thể được hợp thành:

```java
Function<String, String> normalize =
    ((Function<String, String>) String::strip)
        .andThen(s ->
            s.toUpperCase(Locale.ROOT)
        );

List<String> result = raw.stream()
    .map(normalize)
    .toList();
```

### 5.3. Vòng lặp không mặc định là “không functional”

Một vòng lặp dùng mutable accumulator **cục bộ**, không sửa input và không để lộ state, vẫn có thể triển khai một phép biến đổi thuần ở cấp API.

Điểm khác biệt của `map` là nó diễn đạt trực tiếp ý định **biến đổi từng phần tử**, làm rõ quan hệ giữa dữ liệu và hàm chuyển đổi. Chọn nó khi làm code dễ suy luận hơn, không phải vì một quy tắc “không được có vòng lặp”.

## 6. Lambda và method reference chỉ là hai cách cung cấp mapper

```java
List<String> names = List.of(
    "Lan", "Minh", "An"
);

List<Integer> lengths = names.stream()
    .map(name -> name.length())
    .toList();
```

Cùng ý nghĩa:

```java
List<Integer> lengths = names.stream()
    .map(String::length)
    .toList();
```

### 6.1. Mapper có thể có tên

```java
Function<String, Integer> measureLength =
    String::length;

List<Integer> lengths = names.stream()
    .map(measureLength)
    .toList();
```

Đặt tên có ích khi mapper:

- Được dùng ở nhiều pipeline.
- Có ý nghĩa nghiệp vụ cần nêu rõ.
- Cần unit test độc lập.
- Có nhiều bước nên dùng composition.
- Có chính sách cấu hình rõ, ví dụ locale, precision hay timezone.

### 6.2. Lambda ngắn không nhất thiết tốt hơn một method có tên

```java
.map(order -> {
    // Hàng chục dòng kiểm tra nhiều nhánh,
    // gọi DB và cập nhật trạng thái...
})
```

Nếu mapper chứa cả một workflow phức tạp, nên tách phần **biến đổi một giá trị** thành function được kiểm thử riêng, đồng thời đưa I/O về boundary rõ. Map không tự làm khối code dài thành dễ hiểu chỉ vì nó nằm trong pipeline.

## 7. Kiểu của mapper: từ `A` sang `B`

Trong Java:

```java
Function<A, B>
```

có method:

```java
B apply(A value);
```

Ví dụ:

```java
Function<String, Integer> length =
    String::length;

Function<Integer, String> label =
    n -> "length=" + n;
```

Với một List<String>:

```java
List<Integer> lengths = names.stream()
    .map(length)
    .toList();
```

Với cùng nguồn:

```java
List<String> labels = names.stream()
    .map(length.andThen(label))
    .toList();
```

### 7.1. Đọc kiểu từ trái qua phải

```text
String          → Integer         → String
"Java"             4              "length=4"
     length.apply      label.apply
```

Các bước phải nối đúng kiểu. Nếu `length` trả Integer nhưng mapper sau yêu cầu Product, trình biên dịch không thể tự làm phép biến đổi nghiệp vụ vô nghĩa đó.

### 7.2. Đừng dùng `Function<Object,Object>` để tránh generic

Một pipeline dùng unchecked casts có thể đẩy lỗi về runtime và làm mất lợi ích của type checking. Giữ kiểu ở từng bước giúp Java ngăn nhiều phép hợp thành không hợp lệ trước khi chạy.

## 8. Vì sao chữ ký `Stream.map` dùng wildcard?

Về ý nghĩa, `Stream<A>` có thể map qua một hàm nhận A và trả B:

```text
map : Stream<A> × (A → B) → Stream<B>
```

Trong API Java:

```java
<R> Stream<R> map(
    Function<? super T, ? extends R> mapper
)
```

Đọc:

- `? super T`: mapper có thể nhận **T hoặc một kiểu cha phù hợp** của T.
- `? extends R`: mapper có thể trả **R hoặc kiểu con phù hợp** của R.

Ví dụ:

```java
Function<Object, String> describe =
    Object::toString;

List<String> labels =
    List.of(1, 2, 3).stream()
        .map(describe)
        .toList();
```

Mapper nhận Object, nên cũng nhận được các Integer của Stream.

### 8.1. Generic variance giúp API linh hoạt, không chứng minh mapper đúng nghĩa

Một `Function<Object,String>` có thể cast Object về một class không phù hợp bên trong. Compiler kiểm **hợp đồng kiểu khai báo**, không chứng minh mọi tiền điều kiện ẩn và không ngăn implementation có side effect.

## 9. Cardinality: bao nhiêu phần tử đi vào và đi ra?

Trong phép map lý tưởng trên List:

```text
length(map(f, xs)) = length(xs)
```

Ví dụ:

```java
List<Integer> source =
    List.of(1, 1, 2, 3);

List<Integer> mapped = source.stream()
    .map(n -> n * 10)
    .toList();

// source.size() == 4
// mapped.size() == 4
// mapped == [10, 10, 20, 30]
```

### 9.1. Map không loại trùng

Hai input giống nhau tạo hai output ở hai vị trí khác nhau. Ngay cả khi mapper gộp nhiều giá trị thành một nhãn:

```java
List<String> labels = List.of(1, 2, 3, 4)
    .stream()
    .map(n -> n % 2 == 0 ? "even" : "odd")
    .toList();

// ["odd", "even", "odd", "even"]
```

vẫn có bốn phần tử.

### 9.2. Map không làm phình số phần tử

Nếu mapper trả một List:

```java
List<List<Integer>> pairs = List.of(1, 2, 3)
    .stream()
    .map(n -> List.of(n, -n))
    .toList();
```

kết quả có **ba List con**, mỗi List con có hai số. Container ngoài không trở thành List sáu số. Để làm phẳng cần `flatMap`.

### 9.3. Mệnh đề có tiền điều kiện

Nếu mapper ném exception hoặc pipeline bị hủy/dừng sớm, không có “List kết quả đầy đủ” để khẳng định size bằng nhau. Tính bảo toàn cardinality nói về **phép biến đổi hoàn tất bình thường** với hợp đồng List/Stream map phù hợp.

## 10. Thứ tự: map không tự sắp xếp lại phần tử

Với nguồn có encounter order:

```java
List<String> input = List.of(
    "C", "A", "B"
);

List<String> output = input.stream()
    .map(String::toLowerCase)
    .toList();

// ["c", "a", "b"]
```

Các phần tử được giữ ở vị trí tương ứng. Map không làm công việc của `sorted`.

### 10.1. Đừng nhầm thứ tự logic với thứ tự thực thi callback

Một Stream song song có thể gọi mapper trên các phần tử theo lịch chạy không tuyến tính. Với ordered source và terminal thu thập `toList`, **thứ tự kết quả** được giữ theo encounter order, nhưng **thứ tự/chủ thread của các lời gọi callback** không nên được dùng làm contract.

### 10.2. Nguồn không có order

Một `HashSet` không cam kết thứ tự duyệt giống List. Map trên Stream của nó không tự tạo ý nghĩa “thứ tự ban đầu” đáng tin cậy:

```java
Set<String> codes =
    Set.of("A", "B", "C");

List<String> result = codes.stream()
    .map(String::toLowerCase)
    .toList();
```

Kết quả chứa ba nhãn tương ứng, nhưng **không được viết test giả định nhất thiết `["a","b","c"]`** khi source không có encounter order được bảo đảm.

## 11. Bất biến đầu vào: map không nên sửa source

Ví dụ:

```java
List<Integer> source =
    new ArrayList<>(List.of(1, 2, 3));

List<Integer> mapped = source.stream()
    .map(n -> n + 1)
    .toList();

// source vẫn [1, 2, 3].
// mapped là [2, 3, 4].
```

`Stream.map` tự nó không gọi `source.set` hoặc `source.add`. Tuy nhiên, mapper do người dùng cung cấp vẫn có thể mutate object bên ngoài:

```java
List<Order> orders = ...;

List<Order> mapped = orders.stream()
    .map(order -> {
        order.setStatus("PROCESSED");
        return order;
    })
    .toList();
```

Đoạn trên **có side effect**: sửa các Order đang được tham chiếu. Map không làm dữ liệu bất biến chỉ vì method có tên functional.

### 11.1. Thiết kế an toàn hơn với value object

```java
record Order(String id, String status) {}

List<Order> processed = orders.stream()
    .map(order -> new Order(
        order.id(),
        "PROCESSED"
    ))
    .toList();
```

Order cũ vẫn giữ nguyên. Sự thay đổi được thể hiện qua **giá trị mới**, giúp suy luận và testing dễ hơn.

### 11.2. Record không tự deep-freeze thành phần mutable

Nếu record chứa `List<MutableItem>`, chỉ có component reference là final. Muốn tạo snapshot, cần copy cấu trúc và bảo vệ các phần tử mutable theo hợp đồng. Map an toàn đòi quan tâm **ownership và aliasing**.

## 12. Java Stream là lazy: map không nhất thiết chạy khi được khai báo

```java
Stream<String> pipeline = List.of(
    "a", "b", "c"
).stream().map(value -> {
    System.out.println("transform " + value);
    return value.toUpperCase(Locale.ROOT);
});
```

Ở thời điểm biến `pipeline` được xây, callback **chưa cần được gọi**. `map` là **intermediate operation**.

Khi thêm terminal:

```java
List<String> result = pipeline.toList();
```

các phần tử được xử lý để tạo List đầu ra và callback có thể in log cho chúng.

### 12.1. Một Stream chỉ dùng một lần

```java
Stream<String> pipeline = source.stream()
    .map(String::strip);

List<String> once = pipeline.toList();

// Không gọi tiếp pipeline.count() trên
// Stream đã được tiêu thụ.
```

Nếu cần chạy lại, tạo Stream mới từ nguồn ổn định hoặc materialize kết quả và dùng collection thích hợp.

### 12.2. Function và Stream có vòng đời khác nhau

Có thể tái sử dụng cùng mapper:

```java
Function<String, String> normalize =
    String::strip;

List<String> a = source.stream()
    .map(normalize)
    .toList();

List<String> b = source.stream()
    .map(normalize)
    .toList();
```

Mapper là một giá trị hành vi tái sử dụng được; từng Stream chỉ dùng một lần. Hai lần chạy không tự có memoization.

## 13. Chú ý: terminal operation có thể không gọi mapper

Đây là chi tiết quan trọng của Java Stream.

```java
long count = List.of("A", "B", "C")
    .stream()
    .map(s -> {
        System.out.println("mapped " + s);
        return s.toLowerCase(Locale.ROOT);
    })
    .count();
```

Với nguồn kích thước đã biết và các operation giữ số phần tử, `count()` **có thể xác định kết quả mà không duyệt phần tử hoặc gọi mapper**, theo khả năng tối ưu của Stream.

Đó là một lý do không được dùng `map` để **bảo đảm thực hiện side effect** như gửi email, ghi audit hoặc thu tiền.

### 13.1. Luật bảo toàn size không có nghĩa callback chạy đúng n lần

- Về mô hình List, map tạo một output cho mỗi vị trí.
- Về Java Stream runtime, một terminal như `count` có thể **không cần vật hóa output**, nên mapper có thể bị bỏ qua.
- Với `findFirst`, `anyMatch` hoặc `limit`, chỉ một phần phần tử có thể cần được xử lý.
- Khi có exception, pipeline có thể dừng mà chưa chạy hết.

Điều cần bảo đảm là **kết quả và contract của Stream**, không phải số lần callback được gọi khi dùng sai mapper cho tác dụng phụ.

## 14. `Stream.toList()` trong Java 17

`Stream.toList()` có từ Java 16, dùng được trong Java 17:

```java
List<String> cleaned = words.stream()
    .map(String::strip)
    .toList();
```

Đặc điểm quan trọng:

- Trả một **List không cho phép sửa cấu trúc qua API**.
- Không hứa loại implementation cụ thể.
- Giữ encounter order của Stream khi source có order.
- Không tự tạo deep immutability cho mọi phần tử.
- Không nên dựa vào object identity hay serialization của List kết quả.

```java
// Ném UnsupportedOperationException:
cleaned.add("extra");
```

### 14.1. So với `Collectors.toList()`

```java
List<String> a = words.stream()
    .map(String::strip)
    .toList();

List<String> b = words.stream()
    .map(String::strip)
    .collect(Collectors.toList());
```

Không nhầm:

- `Stream.toList()`: unmodifiable List theo contract.
- `Collectors.toList()`: **không bảo đảm** implementation, mutability, serializability hoặc thread safety.
- Muốn rõ ràng một `ArrayList` mutable: dùng `Collectors.toCollection(ArrayList::new)`.

```java
List<String> mutable = words.stream()
    .map(String::strip)
    .collect(
        Collectors.toCollection(ArrayList::new)
    );
```

Không kiểm tra implementation List trả về bằng `instanceof ArrayList` để xác định contract của `toList()`.

### 14.2. Unmodifiable không đồng nghĩa immutable sâu

Nếu phần tử của List là mutable object, caller vẫn có thể sửa object qua alias. Những giới hạn của data modeling và defensive copy vẫn áp dụng.

## 15. Map trên `Optional`: cấu trúc có 0 hoặc 1 giá trị

`Optional<T>` là một ngữ cảnh khác List:

```java
Optional<String> name =
    Optional.of(" Lan ");

Optional<Integer> length =
    name.map(String::strip)
        .map(String::length);

// Optional chứa 3.
```

Nếu đầu vào empty:

```java
Optional<String> none = Optional.empty();

Optional<Integer> noLength =
    none.map(String::length);

// vẫn empty.
```

`Optional.map` chỉ áp dụng mapper khi có giá trị.

### 15.1. Bảng chân trị

| Optional đầu vào | Mapper | Optional kết quả |
| --- | --- | --- |
| `Optional.empty()` | Không được gọi | `Optional.empty()` |
| `Optional.of("hi")` | `String::length` | `Optional.of(2)` |
| `Optional.of("hi")` | `x -> x + "!"` | `Optional.of("hi!")` |
| `Optional.of("hi")` | `x -> null` | `Optional.empty()` |

Điểm cuối rất quan trọng: trong Java, `Optional.map` sử dụng kết quả kiểu nullable và biến **mapper result null** thành empty. Do vậy lời khẳng định “map luôn bảo toàn presence” chỉ đúng khi mapper **không trả null** theo hợp đồng.

### 15.2. Null không phải một phần tử được chứa trong Optional

`Optional.of(null)` ném `NullPointerException`. Một biến Optional tham chiếu vẫn có thể bị gán null trong Java 17; điều đó là vi phạm nếu contract method yêu cầu luôn trả Optional instance.

### 15.3. Không lẫn thiếu giá trị với lỗi thực thi

`Optional.empty()` không mang nguyên nhân lỗi. Khi parse sai cần báo `InvalidNumber`, hãy dùng `Result` hoặc một kiểu tổng có error code thay vì silently trả empty.

## 16. Map vs filter: biến đổi hay chọn phần tử?

`map` trả một giá trị mới cho mỗi phần tử:

```java
List<Integer> mapped = List.of(1, 2, 3, 4)
    .stream()
    .map(n -> n * 10)
    .toList();

// [10, 20, 30, 40]
```

`filter` chỉ giữ những phần tử thỏa predicate:

```java
List<Integer> filtered = List.of(1, 2, 3, 4)
    .stream()
    .filter(n -> n % 2 == 0)
    .toList();

// [2, 4]
```

Khi nối:

```java
List<Integer> result = List.of(1, 2, 3, 4)
    .stream()
    .filter(n -> n % 2 == 0)
    .map(n -> n * 10)
    .toList();

// [20, 40]
```

### 16.1. Thứ tự filter và map có thể đổi kết quả

```java
List<Integer> a = values.stream()
    .filter(n -> n > 0)
    .map(n -> n * 2)
    .toList();
```

Không được tùy tiện đổi thành:

```java
List<Integer> b = values.stream()
    .map(n -> n * 2)
    .filter(n -> n > 0)
    .toList();
```

Nếu dữ liệu chứa giá trị gần biên `int`, phép nhân có thể overflow và đổi kết quả so sánh. Nếu mapper không có nghịch đảo hoặc predicate không được chuyển đúng, hai pipeline còn có thể khác nhau ngay cả khi không overflow.

**Dùng luật và tiền điều kiện cụ thể**, không giả định filter/map giao hoán.

## 17. Map vs flatMap: có giữ tầng chứa lồng nhau không?

Cho mỗi số nguyên tạo hai giá trị:

```java
Function<Integer, List<Integer>> neighbors =
    n -> List.of(n, n + 1);
```

Với `map`:

```java
List<List<Integer>> nested = List.of(1, 3)
    .stream()
    .map(neighbors)
    .toList();

// [[1, 2], [3, 4]]
```

Với `flatMap`:

```java
List<Integer> flattened = List.of(1, 3)
    .stream()
    .flatMap(n -> neighbors.apply(n).stream())
    .toList();

// [1, 2, 3, 4]
```

**Khác biệt:**

```text
map:
    A → List<B>
    List<A> → List<List<B>>

flatMap:
    A → Stream<B>
    Stream<A> → Stream<B>
```

`flatMap` vừa tạo các phần tử con vừa **trải phẳng một tầng** Stream. Số lượng output có thể nhỏ, bằng hoặc lớn hơn input tùy mapper.

### 17.1. Đừng dùng flatMap khi thực sự cần giữ nhóm

Đơn hàng gồm nhiều dòng, mỗi dòng có nhiều thuế/chiết khấu: có trường hợp cần giữ **mỗi đơn hàng với danh sách kết quả riêng**. Dùng map của List ở tầng phù hợp. Chỉ flatMap khi nghiệp vụ muốn một sequence chung.

## 18. Map vs distinct, sorted và reduce

`distinct` thay số lượng theo equality:

```java
List<Integer> values = List.of(1, 1, 2);

List<Integer> dedup = values.stream()
    .distinct()
    .toList();

// [1, 2]
```

`sorted` thay thứ tự:

```java
List<Integer> ordered = List.of(3, 1, 2)
    .stream()
    .sorted()
    .toList();

// [1, 2, 3]
```

`reduce` gộp các phần tử thành một kết quả:

```java
int sum = List.of(1, 2, 3)
    .stream()
    .reduce(0, Integer::sum);

// 6
```

Bảng nhanh:

| Phép toán | Mục tiêu | Dạng output |
| --- | --- | --- |
| `map` | Biến đổi từng phần tử | Cùng số vị trí khi materialize đầy đủ |
| `filter` | Giữ phần tử thỏa điều kiện | 0..n phần tử |
| `flatMap` | Biến đổi và trải phẳng | 0..n..m phần tử |
| `distinct` | Loại trùng theo equality | Không vượt số input |
| `sorted` | Sắp xếp | Số phần tử giữ, thứ tự đổi |
| `reduce` | Gộp các giá trị | Một kết quả, có/không có identity |
| `collect` | Thu thập/tổng hợp | Theo collector, có thể map/group |

Map là một **phép biến đổi hình dạng giá trị phần tử**, không thay thế mọi thao tác collection.

## 19. Map trên dữ liệu lồng nhau: giữ cả hai tầng

Giả sử ma trận dạng List của các hàng:

```java
List<List<Integer>> matrix = List.of(
    List.of(1, 2),
    List.of(3),
    List.of(4, 5, 6)
);
```

Muốn tăng mọi số lên một:

```java
List<List<Integer>> increased = matrix.stream()
    .map(row -> row.stream()
        .map(n -> n + 1)
        .toList()
    )
    .toList();
```

Kết quả:

```text
[
  [2, 3],
  [4],
  [5, 6, 7]
]
```

Giữ:

- Ba hàng.
- Số phần tử từng hàng: 2, 1, 3.
- Thứ tự hàng.
- Thứ tự phần tử trong từng hàng.

### 19.1. Muốn gộp mọi số thì dùng flatMap

```java
List<Integer> allNumbers = matrix.stream()
    .flatMap(List::stream)
    .toList();

// [1, 2, 3, 4, 5, 6]
```

Đó là một kết quả **khác ý nghĩa**: không còn biết số nào thuộc hàng nào nếu không lưu metadata.

### 19.2. Map ngoài và map trong không giống nhau

```java
List<Integer> sizes = matrix.stream()
    .map(List::size)
    .toList();

// [2, 1, 3]
```

Ở ví dụ này map bên ngoài biến **mỗi hàng thành một số lượng**, chứ không biến từng ô. “Phần tử” luôn được hiểu theo **container hiện đang được map**, không phải mặc định mọi tầng dữ liệu.

## 20. Map trên primitive stream để tránh boxing khi phù hợp

Khi cần kết quả số nguyên:

```java
int totalLength = names.stream()
    .mapToInt(String::length)
    .sum();
```

`mapToInt` chuyển `Stream<String>` thành `IntStream`; `sum` cộng primitive int.

```java
long totalCents = lines.stream()
    .mapToLong(line -> line.priceCents())
    .sum();
```

### 20.1. Đừng nhầm tối ưu boxing với số học đúng

`IntStream.sum` và `LongStream.sum` dùng phép cộng primitive có thể overflow theo ngữ nghĩa Java. Nếu tiền/tổng yêu cầu phát hiện overflow:

```java
long total = lines.stream()
    .mapToLong(Line::priceCents)
    .reduce(0L, Math::addExact);
```

`Math.addExact` có thể ném `ArithmeticException` khi tổng không biểu diễn được. Đó là chính sách rõ, khác wraparound im lặng.

### 20.2. Chọn primitive stream theo kết quả thực sự

`mapToInt` phù hợp khi mapper trả `int` và pipeline cần các operation primitive. Nếu output là một record/Result có ý nghĩa nghiệp vụ, đừng ép mọi thứ thành số primitive chỉ để bớt boxing mà làm mất hợp đồng.

## 21. Map và null: cần xác định phạm vi rõ

`Stream.map` có thể nhận một mapper trả `null`:

```java
List<String> values = Stream.of("A", "B")
    .map(s -> s.equals("A") ? null : s)
    .toList();
```

Kết quả Java 17 có thể chứa null vì `Stream.toList()` không làm validation non-null như `List.copyOf`. Nhưng một phần tử null thường làm các stage sau như `String::length` ném `NullPointerException`.

### 21.1. Không âm thầm biến null thành “lọc phần tử”

```java
List<String> mapped = source.stream()
    .map(this::convert)
    .toList();
```

Nếu `convert` trả null, map **vẫn tạo một vị trí đầu ra** ở quá trình materialize đầy đủ. Đừng coi null là “bỏ qua giá trị”. Muốn bỏ các output null theo chủ đích:

```java
List<String> nonNull = source.stream()
    .map(this::convert)
    .filter(Objects::nonNull)
    .toList();
```

Nhưng đây là **map + filter**, không còn bảo toàn cardinality. Nếu null là **lỗi chuyển đổi**, cần model lỗi thay vì lọc để che mất dữ liệu.

### 21.2. `List.copyOf` từ chối null

```java
List<String> source = new ArrayList<>();
source.add(null);

// Ném NullPointerException:
List.copyOf(source);
```

Với domain cần non-null, xác thực tại boundary hoặc dùng kết quả có kiểu. Đừng hứa mọi collection immutable factory đều có cùng chính sách null.

## 22. Mapper có thể làm thay reference identity

Một map tạo bản sao value object:

```java
record User(String name) {}

List<User> copies = users.stream()
    .map(user -> new User(user.name()))
    .toList();
```

Mỗi User mới có nội dung `name` giống User cũ, nhưng thường là **object khác về reference identity**. Đây vẫn là map hợp lệ và giữ vị trí. Map không cam kết:

```text
mapped.get(i) == source.get(i)
```

Chỉ có contract của mapper quyết định có trả chính object cũ hay object mới.

### 22.1. Map với `Function.identity()`

```java
List<User> sameElements = users.stream()
    .map(Function.identity())
    .toList();
```

Mỗi phần tử đầu ra là cùng reference đầu vào tương ứng, nhưng **List kết quả** là một container khác về mặt API và không cần cùng identity object với nguồn. Luật identity trong mô hình List nói về **nội dung/shape tương đương**, không buộc container Java được tái sử dụng.

### 22.2. Giá trị bằng nhau nhưng trạng thái ngoài khác nhau

Nếu mapper copy object mutable bằng shallow copy, phần nội dung mutable lồng nhau vẫn có thể được chia sẻ. Cần xác định equality, ownership và deep copy ở tầng domain.

## 23. Luật Functor identity: map bằng hàm đồng nhất

Một phép map lý tưởng trên ngữ cảnh `F` tuân luật:

```text
map(identity, xs) = xs
```

Ở đây `identity(x) = x`.

Với List:

```java
List<String> source =
    List.of("A", "B", "B");

List<String> result = source.stream()
    .map(Function.identity())
    .toList();

assert source.equals(result);
```

Kết quả giữ đúng nội dung ba vị trí.

### 23.1. “Bằng nhau” theo nghĩa nào?

Luật này nói về **cấu trúc và nội dung theo giá trị**, không nói List kết quả phải là **cùng object**. Trong Java, `Stream.toList()` còn thay contract sửa cấu trúc so với một ArrayList nguồn mutable:

```java
List<String> source =
    new ArrayList<>(List.of("A"));

List<String> result = source.stream()
    .map(Function.identity())
    .toList();

source.equals(result); // true

// Có thể sửa source bằng add,
// còn result từ Stream.toList() không cho sửa.
```

Đánh giá luật Functor ở mức **giá trị trong container**, không phải nhất thiết mọi đặc điểm danh tính/mutability/representation.

### 23.2. Identity không có nghĩa copy phần tử

`Function.identity()` trả **chính tham chiếu input** với reference type. Nếu các phần tử mutable, map(identity) không giúp tránh aliasing. Muốn copy có chủ đích, dùng một mapper tạo value object mới và xác định độ sâu cần copy.

## 24. Luật Functor composition: hai map tương đương một map hợp thành

Cho:

```text
f : A → B
g : B → C
```

Luật:

```text
map(g, map(f, xs))
    =
map(g ∘ f, xs)
```

Trong Java:

```java
Function<String, String> normalize =
    String::strip;

Function<String, Integer> measure =
    String::length;

List<Integer> twoMaps = names.stream()
    .map(normalize)
    .map(measure)
    .toList();

List<Integer> composed = names.stream()
    .map(normalize.andThen(measure))
    .toList();

assert twoMaps.equals(composed);
```

Sơ đồ:

```text
[A, A, A]
   │
   │ map(f)
   ▼
[B, B, B]
   │
   │ map(g)
   ▼
[C, C, C]

Tương đương theo giá trị:

[A, A, A]
   │
   │ map(g ∘ f)
   ▼
[C, C, C]
```

### 24.1. Vì sao chứng minh dễ?

Ở vị trí thứ i:

```text
map(g, map(f, xs))[i]
    = g(f(xs[i]))

map(g ∘ f, xs)[i]
    = (g ∘ f)(xs[i])
    = g(f(xs[i]))
```

Hai bên áp dụng cùng hàm hợp thành lên cùng phần tử. Điều kiện: mapper thuần, xác định và trả kết quả thích hợp cho mọi phần tử thuộc miền đã công bố.

### 24.2. Giới hạn về null

Đối với Java `Optional.map`, nếu `f` trả null thì:

```text
Optional.of(x).map(f).map(g)
    → Optional.empty()
```

nhưng:

```text
Optional.of(x).map(f.andThen(g))
```

có thể gọi `g(null)` và ném lỗi hoặc trả giá trị. Bởi vậy luật composition của Optional cần mapper có **kết quả non-null thích hợp** hoặc một abstraction xác định cách xử lý null khác. Không dùng lý thuyết Functor như chứng minh cho callback Java tùy ý.

### 24.3. Giới hạn về side effect

Với Stream, hai pipeline có thể khác chi tiết tạo wrapper, callback hoặc cơ hội tối ưu nếu các mapper có side effect và terminal đặc biệt. Luật đại số khẳng định **kết quả giá trị trong một mô hình thích hợp**, không cho phép xem logging hay mutation là vô hình.

## 25. Map và hình mẫu Functor

Một **Functor** ở mức khái niệm là một ngữ cảnh/kiểu chứa `F<A>` cùng phép ánh xạ có dạng:

```text
map_F :
    (A → B) → (F<A> → F<B>)
```

và hai luật:

```text
map_F(id) = id

map_F(g ∘ f) =
    map_F(g) ∘ map_F(f)
```

Hai luật giúp map **tôn trọng cấu trúc của các phép biến đổi**, không tự thêm/xóa hoặc thay đổi ý nghĩa ngữ cảnh.

### 25.1. Các ví dụ về ngữ cảnh

- `List<A>`: nhiều vị trí có thứ tự.
- `Optional<A>`: có một giá trị hoặc không.
- `Tree<A>`: một hình dạng cây với các nhánh/nút chứa A, nếu có một hàm map đúng luật.
- `Result<A,E>`: thành công chứa A hoặc lỗi E, với `map` chỉ biến đổi nhánh thành công.

Không phải mọi kiểu Java có method tên `map` đều tự động là một Functor đúng luật cho mọi mapper. Cần kiểm **chữ ký**, **ngữ nghĩa** và **hai luật**.

### 25.2. Biết luật để làm gì?

Nhờ luật composition, ta có thể ghép hai bước map thuần thành một bước để làm code ngắn hơn hoặc tái sử dụng mapper. Nhờ identity, ta có thể có một bước tùy chọn “không thay đổi giá trị” mà vẫn giữ pipeline cùng kiểu.

### 25.3. Không nhầm map với monad

Map áp dụng `A → B` trong ngữ cảnh. `flatMap` nối `A → F<B>` và thường **làm phẳng một tầng ngữ cảnh**. Functor và Monad liên hệ nhưng không đồng nhất; có map không có nghĩa một kiểu tự động có `flatMap` với luật Monad.

## 26. Một ví dụ nhỏ về `Result.map`

Giả sử xử lý một kết quả có thể lỗi:

```text
Result<A,E> = Ok(A) | Err(E)
```

Một phép map hợp lý:

```text
Ok(a).map(f)  = Ok(f(a))
Err(e).map(f) = Err(e)
```

Với:

```java
Result<Quantity, Error> parsed =
    parseQuantity(raw);
```

ta có thể:

```java
Result<Integer, Error> doubled =
    parsed.map(q -> q.value() * 2);
```

Nếu parse lỗi, callback không chạy và error được giữ. Nếu parse thành công, chỉ giá trị bên trong Ok bị biến đổi.

### 26.1. Vì sao không trả `null` để báo lỗi?

Nếu mapper trả null và Result không có contract rõ, ta có thể làm mất invariant “Ok luôn chứa giá trị”. Một implementation Result hợp lý phải định nghĩa chính sách null cụ thể; ví dụ tự thiết kế có thể **cấm Ok(null)** và ném exception khi mapper vi phạm, không âm thầm biến null thành một error code bất kỳ.

### 26.2. Map không thay thế xử lý lỗi

Nếu `parseQuantity` trả `Err(InvalidInput)`, `map(q -> ...)` không tự phục hồi lỗi. Phục hồi, mapping lỗi hay fallback là các operation khác có hợp đồng riêng.

## 27. Khi mỗi phần tử có thể sai: `map` với kiểu kết quả

Cho ba chuỗi:

```java
List<String> raw =
    List.of("12", "oops", "30");
```

Nếu muốn **giữ vị trí mọi đầu vào** và lưu kết quả parse của từng phần tử:

```text
[
  Ok(12),
  Err(InvalidInteger),
  Ok(30)
]
```

Cấu trúc phù hợp là:

```text
List<String>
    ── map(parse)
List<Result<Integer, ParseError>>
```

### 27.1. Không lọc bỏ lỗi rồi nói rằng vẫn giữ cấu trúc

```java
List<Integer> values = raw.stream()
    .map(this::parseMaybe)
    .flatMap(Optional::stream)
    .toList();
```

Nếu `parseMaybe("oops")` trả empty, danh sách kết quả chỉ còn `[12,30]`. Đó là chính sách **bỏ đầu vào thất bại**, làm mất vị trí và nguyên nhân lỗi.

Nếu nghiệp vụ yêu cầu đối chiếu từng dòng import với lỗi của chính dòng đó, phải giữ `Result` hoặc cả index/row ID.

### 27.2. Khi muốn fail-fast toàn bộ

Có thể dùng `sequence` để chuyển:

```text
List<Result<A,E>>
    → Result<List<A>,E>
```

theo chính sách dừng ở lỗi đầu tiên. Nhưng đây là **một bước gộp ngữ cảnh riêng**, không phải bản thân map.

### 27.3. Khi muốn tích lũy mọi lỗi

Dùng một kiểu Validation chứa nhiều lỗi có vị trí:

```text
Validation<List<A>, List<RowError>>
```

để giữ tất cả lỗi độc lập. Phân biệt rõ nhu cầu **giữ kết quả mỗi dòng**, **dừng lỗi đầu tiên** và **thu thập mọi lỗi**.

## 28. Tại sao `map` không nhất thiết là một phép copy?

Trong Java:

```java
List<User> result = users.stream()
    .map(Function.identity())
    .toList();
```

Map tạo List mới về mặt hợp đồng xử lý, nhưng không deep-copy từng User.

Khi:

```java
.map(user -> new User(user.name()))
```

có thể tạo User mới, nhưng nội dung String có thể được chia sẻ mà vẫn an toàn nếu String bất biến.

### 28.1. Ngữ nghĩa của snapshot

Nếu caller có một ArrayList và sau đó thay đổi cấu trúc, List đã materialize từ `toList()` không tự thay số phần tử theo ArrayList nguồn. Tuy nhiên, nếu phần tử bên trong mutable và bị sửa, giá trị có thể biến đổi. Tách **snapshot cấu trúc** và **snapshot nội dung** là điều quan trọng.

### 28.2. Thứ tự xử lý và thread safety là hai chuyện khác

Một mapper tạo copy có thể vẫn đọc object mutable đang bị thread khác sửa, dẫn tới snapshot không nhất quán. Chọn boundary và cơ chế đồng bộ phù hợp nếu dữ liệu đồng thời.

## 29. Map trên `Map<K,V>`: ánh xạ các giá trị theo khóa

Dù `java.util.Map` không có method `map` giống Stream, ta vẫn có thể chuyển đổi từng value:

```java
Map<String, Integer> stock = Map.of(
    "A", 3,
    "B", 5
);

Map<String, String> labels =
    stock.entrySet().stream()
        .collect(Collectors.toMap(
            Map.Entry::getKey,
            entry -> entry.getValue() + " items"
        ));
```

Ở đây:

- Số entry không đổi.
- Tập khóa được giữ nguyên vì mapper không thay key.
- Value đổi từ Integer sang String.
- Không nên suy luận iteration order của Map kết quả nếu API không cam kết.

### 29.1. Chuyên biệt hóa helper giữ khóa và thứ tự của nguồn có order

```java
static <K, V, R> Map<K, R> mapValues(
    Map<K, V> source,
    Function<? super V, ? extends R> f
) {
    Objects.requireNonNull(source, "source");
    Objects.requireNonNull(f, "f");

    Map<K, R> output = new LinkedHashMap<>();

    source.forEach((key, value) ->
        output.put(
            key,
            Objects.requireNonNull(
                f.apply(value),
                "mapped value"
            )
        )
    );

    return Collections.unmodifiableMap(output);
}
```

Với `LinkedHashMap` đầu vào, vòng duyệt sẽ theo thứ tự iteration của nó; `LinkedHashMap` mới dùng insertion order. `Collections.unmodifiableMap` chỉ chặn mutation **qua wrapper**, không làm các value mutable bên trong trở thành bất biến sâu. Ở code này, `output` được tạo cục bộ và không thoát ra qua một reference mutable khác, nên cấu trúc ổn định nếu không có can thiệp ngoài bất thường.

### 29.2. Đổi key có thể gây collision

Nếu transform key:

```text
"abc" → "ABC"
"ABC" → "ABC"
```

hai khóa khác nhau thành cùng một khóa. Việc gộp thành Map mới cần **chính sách collision** (fail, merge, giữ first/last), nếu không sẽ làm mất một entry hoặc ném lỗi.

`Collectors.toMap` mặc định ném `IllegalStateException` khi key trùng sau transform. Không nên dùng merge ngầm và tuyên bố “map luôn giữ số entry” khi **thay key**.

## 30. Map với array: không có method `List.map` nhưng có thể triển khai trực tiếp

Java array có độ dài cố định:

```java
int[] source = {1, 2, 3};
int[] doubled = Arrays.stream(source)
    .map(n -> n * 2)
    .toArray();

// [2, 4, 6]
```

`IntStream.map` trên array primitive thực hiện phép biến đổi số nguyên từng phần tử. Kết quả là một **array mới** khi dùng `toArray`.

### 30.1. Dữ liệu đối tượng

```java
String[] source = {"a", "b"};

String[] upper = Arrays.stream(source)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toArray(String[]::new);
```

### 30.2. Array mutable

`int[]` không bất biến; caller có thể sửa `source[0]`. Một mảng kết quả riêng tách cấu trúc nhưng không tự bảo đảm phần tử object bên trong immutable.

### 30.3. Không ép Java map mọi mảng về List vì phong cách

Nếu API chuyên xử lý primitive array hiệu năng cao, dùng `IntStream.map` hoặc vòng lặp có thể hợp lý hơn. Cần đo và bảo đảm overflow/null/semantics tương đương khi thay implementation.

## 31. Map và pipeline hợp thành theo kiểu dữ liệu

Một chuỗi:

```text
RawSku → NormalizedSku → DisplaySku
```

có thể biểu diễn bằng ba kiểu riêng để ngăn nhầm đầu vào:

```java
record RawSku(String value) {}
record NormalizedSku(String value) {}
record DisplaySku(String value) {}
```

Các hàm:

```java
Function<RawSku, NormalizedSku> normalize =
    raw -> new NormalizedSku(
        raw.value().strip()
            .toUpperCase(Locale.ROOT)
    );

Function<NormalizedSku, DisplaySku> display =
    code -> new DisplaySku(
        "SKU:" + code.value()
    );
```

Áp dụng:

```java
List<DisplaySku> labels = rawSkus.stream()
    .map(normalize)
    .map(display)
    .toList();
```

Type checker đảm bảo output `NormalizedSku` khớp input của `display`.

### 31.1. Record constructor cần bảo vệ invariant thật

Ở snippet ngắn, `RawSku` và `NormalizedSku` chưa check null/blank/pattern. Để đưa vào production, hãy đặt invariant rõ ở các constructor/parse boundary. Kiểu có tên chỉ có giá trị nếu ý nghĩa được bảo vệ.

### 31.2. Kết hợp thành một mapper

```java
Function<RawSku, DisplaySku> combined =
    normalize.andThen(display);

List<DisplaySku> labels = rawSkus.stream()
    .map(combined)
    .toList();
```

Đây là ứng dụng của Functor composition trên dữ liệu List.

## 32. Closure của mapper: cấu hình cố định hay trạng thái sống?

Một mapper có cấu hình:

```java
static Function<String, String> prefixWith(
    String prefix
) {
    Objects.requireNonNull(prefix, "prefix");

    return text -> prefix + text;
}
```

Có thể tạo một lần:

```java
Function<String, String> withSku =
    prefixWith("SKU:");

List<String> labels = codes.stream()
    .map(withSku)
    .toList();
```

`prefix` là String bất biến, nên hành vi ổn định theo config đã capture.

### 32.1. Mutable capture

```java
List<String> allowed =
    new ArrayList<>(List.of("A"));

Function<String, Boolean> check =
    allowed::contains;

allowed.add("B");

check.apply("B"); // true
```

Map sử dụng callback này không nhất thiết deterministic nếu List có thể thay đổi. “Effectively final” của biến `allowed` chỉ giới hạn **gán lại tham chiếu**, không đóng băng object.

### 32.2. Snapshot khi cần

```java
Set<String> snapshot =
    Set.copyOf(allowed);

Function<String, Boolean> check =
    snapshot::contains;
```

Ví dụ membership không quan tâm duplicate/order. Nếu output cần thứ tự ưu tiên, phải dùng snapshot phù hợp như `List.copyOf`. Không thay List thành Set vô điều kiện.

## 33. Parallel map: độc lập theo phần tử và thứ tự output

```java
List<Integer> result =
    List.of(1, 2, 3, 4)
        .parallelStream()
        .map(n -> n * n)
        .toList();

// [1, 4, 9, 16]
```

Source List có encounter order; `toList` trả thứ tự kết quả tương ứng theo contract. Nhưng mapper có thể được gọi từ nhiều thread, thứ tự chạy thực tế không phải [1,2,3,4].

### 33.1. Điều kiện cho mapper phù hợp parallel stream

- **Stateless:** không cập nhật shared counter làm ý nghĩa output phụ thuộc số lần gọi.
- **Non-interfering:** không sửa source khi Stream đang duyệt.
- **Đầu vào ổn định:** không có mutable alias bị thay đổi đồng thời.
- **Thứ tự hiệu ứng không quan trọng:** tốt nhất không có side effect trong mapper.
- **Có chiến lược lỗi:** không giả định lỗi ở phần tử nào luôn là lỗi đầu tiên khi chạy song song.
- **Workload đủ lớn:** parallel overhead có thể cao hơn lợi ích.

### 33.2. Một lỗi thường gặp: thêm vào shared ArrayList

```java
List<Integer> output =
    new ArrayList<>();

source.parallelStream()
    .map(n -> n * 2)
    .forEach(output::add);
```

`ArrayList` không thread-safe cho ghi đồng thời; code có thể mất dữ liệu, sai thứ tự hoặc hỏng trạng thái. Nếu cần List kết quả, dùng:

```java
List<Integer> output = source.parallelStream()
    .map(n -> n * 2)
    .toList();
```

Không dùng shared mutable collection làm accumulator tùy tiện bên trong callback.

## 34. Side effects trong mapper: vì sao phải thận trọng?

```java
List<Order> processed = orders.stream()
    .map(order -> {
        auditService.write(order.id());
        return transform(order);
    })
    .toList();
```

Đây là một pipeline **có effect**. Nó có thể chạy trong một số hoàn cảnh, nhưng bạn phải xác định:

- Ghi audit có bắt buộc không?
- Có được ghi lại nhiều lần nếu retry không?
- Phải giữ encounter order của log không?
- Nếu `transform` ném exception ở giữa pipeline, những log nào đã ghi?
- Nếu đổi terminal từ `toList` sang `count`, callback còn được gọi không?
- Nếu chuyển sang parallel, audit service có thread-safe không?

### 34.1. Thiết kế ưu tiên functional core

```text
orders
   │
   ▼
map(pureTransform)
   │
   ▼
List<TransformedOrder>
   │
   ▼
imperative shell:
    validate/save/publish/audit
```

Điều này giúp test map như một phép biến đổi thuần và xử lý tác dụng phụ ở ranh giới có idempotency/transaction rõ ràng.

### 34.2. Không coi `peek` là cơ chế audit

`peek` chủ yếu hữu ích cho debug; Stream có thể không gọi callback nếu terminal tối ưu bỏ duyệt. Một thao tác audit bắt buộc cần được thực hiện bởi một operation có contract rõ, không phụ thuộc vào side effect của `map` hay `peek`.

## 35. Lazy map và short-circuit: không phải phần tử nào cũng được xử lý

```java
Optional<Integer> first =
    List.of(1, 2, 3, 4)
        .stream()
        .map(n -> n * 10)
        .findFirst();

// Optional[10]
```

`findFirst` thường chỉ cần biết giá trị đầu tiên khi có encounter order, không cần map toàn bộ bốn phần tử. Với một pipeline song song hoặc tối ưu cụ thể, số invocation có thể khác; không dùng callback count làm đặc tả.

### 35.1. `limit`

```java
List<Integer> firstTwo = source.stream()
    .map(transform)
    .limit(2)
    .toList();
```

Nếu nguồn có thứ tự và ít nhất hai phần tử, chỉ hai output đầu được materialize. Mapper không cần chạy trên mọi phần tử phía sau.

### 35.2. `anyMatch`

```java
boolean hasLarge = source.stream()
    .map(transform)
    .anyMatch(value -> value > threshold);
```

Có thể dừng khi gặp một kết quả thỏa điều kiện; không yêu cầu xử lý tất cả. Vì vậy map là nơi xấu để “ghi trạng thái đã xử lý” cho từng bản ghi trong một pipeline có terminal short-circuit.

### 35.3. `count` và tối ưu map elision

Một số terminal có thể bỏ qua mapper nếu chỉ cần cardinality và source/operation cung cấp đủ thông tin. Điều này **không làm sai luật map về kết quả khi được quan sát**, vì callback thuần không có effect bắt buộc.

## 36. Sắp xếp bước map theo điều kiện miền

Giả sử dữ liệu:

```java
List<String> raw = List.of(
    " 42 ", "oops", " 7 "
);
```

Nếu gọi trực tiếp:

```java
List<Integer> numbers = raw.stream()
    .map(String::strip)
    .map(Integer::parseInt)
    .toList();
```

pipeline ném `NumberFormatException` tại `"oops"`, không trả danh sách đầy đủ. Map không phải cơ chế thu thập lỗi.

### 36.1. Khi muốn xử lý mọi dòng

Thiết kế:

```text
String
   │ parse
   ▼
Result<Integer,ParseIssue>

List<String>
   │ map(parse)
   ▼
List<Result<Integer,ParseIssue>>
```

Giữ một outcome tương ứng từng input giúp UI highlight chính xác dòng sai.

### 36.2. Khi muốn dừng ngay ở lỗi đầu

Dùng một phép `sequence/traverse` với chính sách fail-fast. Nếu phải trả nhiều lỗi độc lập, dùng validation tích lũy lỗi. **Map chỉ định cách biến đổi từng phần tử**, còn việc xử lý kết quả lỗi là chính sách khác.

## 37. Bài toán thực hành: chuyển dòng đơn hàng thành dòng hiển thị

Một ứng dụng hiển thị từng dòng đơn hàng:

```text
Line(
    sku,
    unitPriceCents,
    quantity
)
```

thành:

```text
LineView(
    sku,
    lineTotalCents,
    displayLabel
)
```

Các yêu cầu:

1. Một `Line` hợp lệ có SKU không blank, giá không âm, quantity dương.
2. Một `LineView` cho **mỗi `Line`**, không loại duplicate, không tự sort.
3. Giá trị tiền bằng `unitPriceCents × quantity`; phát hiện overflow bằng `Math.multiplyExact`.
4. SKU có thể được viết hoa theo cấu hình, dùng `Locale.ROOT`.
5. Danh sách input và record là các value object ổn định.
6. Không đọc DB, không gửi email, không sửa nguồn trong mapper.
7. Kết quả là một List unmodifiable từ `Stream.toList`.
8. Có cả bản dùng vòng lặp để so sánh theo giá trị.

Đây là một bài map thuần tập trung vào **một-dòng-vào → một-dòng-ra**, không phải phép gộp tổng tiền của toàn bộ đơn hàng.

### 37.1. Bảng input/output dự kiến

| Vị trí | Input | Output sau map |
| --- | --- | --- |
| 0 | `("a-1", 1250, 2)` | `("A-1", 2500, "A-1 = 2500 cents")` |
| 1 | `("b-2", 900, 1)` | `("B-2", 900, "B-2 = 900 cents")` |
| 2 | `("a-1", 1250, 2)` | Bằng giá trị output vị trí 0 |

Ba input → ba output. Hai dòng giống nhau vẫn xuất hiện **ở hai vị trí**.

### 37.2. Vì sao không dùng `distinct()`?

Hai dòng giống nhau có thể đại diện hai hành động mua hàng khác nhau. Loại chúng sẽ thay đổi nghiệp vụ, không còn chỉ là phép hiển thị. `map` cố ý giữ cả hai.

## 38. Chương trình Java 17 hoàn chỉnh — map giữ số dòng và thứ tự

Lưu code trong file `MapOrderLinesDemo.java` của một **dự án thực hành riêng** để chạy. Đoạn code tự chứa, chỉ dùng API Java 17 và không bật preview.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Function;

public final class MapOrderLinesDemo {
    private MapOrderLinesDemo() {}

    public record Line(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        public Line {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank()) {
                throw new IllegalArgumentException(
                    "blank SKU"
                );
            }

            if (unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                    "negative unit price"
                );
            }

            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }
        }
    }

    public record LineView(
        String sku,
        long lineTotalCents,
        String label
    ) {
        public LineView {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(label, "label");

            if (sku.isBlank() || lineTotalCents < 0L) {
                throw new IllegalArgumentException(
                    "invalid line view"
                );
            }
        }
    }

    public record Batch(List<Line> lines) {
        public Batch {
            lines = List.copyOf(lines);
        }
    }

    // Factory trả mapper được chuyên biệt hóa.
    public static Function<Line, LineView> mapperFor(
        boolean uppercaseSku
    ) {
        return line -> {
            Objects.requireNonNull(line, "line");

            String displayedSku = uppercaseSku
                ? line.sku().toUpperCase(Locale.ROOT)
                : line.sku();

            long amount = Math.multiplyExact(
                line.unitPriceCents(),
                (long) line.quantity()
            );

            String label = displayedSku
                + " = "
                + amount
                + " cents";

            return new LineView(
                displayedSku,
                amount,
                label
            );
        };
    }

    // Nói rõ mục tiêu map: một Line -> một LineView.
    public static List<LineView> project(
        Batch batch,
        Function<? super Line,
                 ? extends LineView> mapper
    ) {
        Objects.requireNonNull(batch, "batch");
        Objects.requireNonNull(mapper, "mapper");

        return batch.lines().stream()
            .map(line -> Objects.requireNonNull(
                mapper.apply(line), "mapper result"
            ))
            .toList();
    }

    // Cùng chức năng, cài bằng vòng lặp cục bộ.
    public static List<LineView> projectLoop(
        Batch batch,
        Function<? super Line,
                 ? extends LineView> mapper
    ) {
        Objects.requireNonNull(batch, "batch");
        Objects.requireNonNull(mapper, "mapper");

        List<LineView> result = new ArrayList<>();

        for (Line line : batch.lines()) {
            result.add(
                Objects.requireNonNull(
                    mapper.apply(line),
                    "mapper result"
                )
            );
        }

        return List.copyOf(result);
    }

    public static void main(String[] args) {
        var mutableSource = new ArrayList<>(
            List.of(
                new Line("a-1", 1_250L, 2),
                new Line("b-2", 900L, 1),
                new Line("a-1", 1_250L, 2)
            )
        );

        Batch batch = new Batch(mutableSource);

        // Sửa source sau khi tạo Batch
        // không đổi snapshot cấu trúc của Batch.
        mutableSource.clear();

        Function<Line, LineView> mapper =
            mapperFor(true);

        List<LineView> mapped =
            project(batch, mapper);

        List<LineView> loop =
            projectLoop(batch, mapper);

        if (mapped.size() != 3
            || !mapped.equals(loop)
            || mapped.get(0).lineTotalCents() != 2_500L
            || mapped.get(1).lineTotalCents() != 900L
            || !mapped.get(0).equals(mapped.get(2))) {
            throw new AssertionError(
                "unexpected map output"
            );
        }

        System.out.println(
            mapped.stream()
                .map(LineView::label)
                .toList()
        );

        System.out.println(
            "count=" + mapped.size()
        );
    }
}
```

Kết quả minh họa:

```text
[A-1 = 2500 cents, B-2 = 900 cents, A-1 = 2500 cents]
count=3
```

### 38.1. Trình tự xử lý cụ thể

```text
Batch([Line0, Line1, Line2])
           │
           ▼
      stream.map(mapper)
           │
   ┌───────┼───────┐
   ▼       ▼       ▼
 View0   View1   View2
   │       │       │
   └───────┼───────┘
           ▼
   List<LineView>
       size == 3
```

### 38.2. Vì sao dùng một factory `mapperFor`?

Cờ `uppercaseSku` được cố định **trước khi biến đổi các dòng**. Mapper là một hàm nhận `Line` và trả `LineView`, có thể dùng lại ở nhiều Batch. Nó không lưu kết quả per-Line và không có cache ngầm.

### 38.3. Vì sao dùng `Math.multiplyExact`?

Với `Line("A", Long.MAX_VALUE, 2)`, hai đầu vào vẫn hợp lệ theo constructor, nhưng tích vượt long. Mapper ném `ArithmeticException` thay vì trả một số tiền âm do wraparound. Nếu nghiệp vụ cần mô hình lỗi số học bằng dữ liệu, đổi kiểu mapper thành `Function<Line,Result<LineView,MoneyError>>` và định nghĩa quy tắc gộp kết quả.

### 38.4. Vì sao cả hai bản `project` đều kiểm null mapper result?

Java `Stream.map` tự nó cho phép mapper trả null và `Stream.toList()` không có cùng quy tắc từ chối null như `List.copyOf`. Nhưng **API `project` của bài chủ động yêu cầu LineView không null**, nên cả hai phiên bản dùng `Objects.requireNonNull` trên output của mapper. Nhờ đó, caller nhận cùng chính sách đầu ra: hoặc có một LineView không null cho mỗi Line, hoặc thất bại vì mapper vi phạm hợp đồng.

Khi thiết kế một API nhận **mapper do caller cung cấp**, phải lựa chọn:

- Chấp nhận null với quy tắc cụ thể, nếu domain thật sự cho phép; hoặc
- Từ chối null bằng validation như hai phương thức trong demo.

Ví dụ tập trung vào mapper hợp lệ `mapperFor`, không giả định hai phiên bản có cùng *stack trace*, chi phí cấp phát hay mọi chi tiết runtime ngoài hợp đồng được nêu.

### 38.5. Vì sao input Batch bất biến?

`List.copyOf` tách cấu trúc khỏi mutable source; `Line` là record có String, primitive và invariant. Điều này giúp kết quả map xác định theo giá trị Batch và cấu hình, miễn không có yếu tố ngoài.

### 38.6. Không gọi đây là bộ máy báo giá sản xuất

Đây là một bài thực hành **projection từng dòng**. Nó chưa có thuế, chiết khấu, tiền tệ, rounding, quyền truy cập, tồn kho live và lưu giao dịch. Chúng là hợp đồng khác ở những tầng khác.

## 39. Trường hợp thất bại của mapper: output từng phần hay toàn bộ?

Giả sử Batch có ba dòng, dòng thứ ba làm `Math.multiplyExact` overflow.

Với:

```java
List<LineView> result = project(batch, mapper);
```

nếu terminal operation ném exception, caller **không nhận được List đầy đủ**. Không có hợp đồng rằng một partial List được trả về.

### 39.1. Map không tự biến lỗi thành dữ liệu

Phép toán thuần nhận đầu vào hợp lệ nhưng output chưa chắc biểu diễn được trong `long`. Thiết kế error policy:

```text
Line → Result<LineView, MoneyError>
```

Sau đó:

```text
List<Line>
    │ map(safeMapper)
    ▼
List<Result<LineView,MoneyError>>
```

mới giữ một outcome ở mỗi vị trí, kể cả dòng lỗi.

### 39.2. Khi muốn fail-fast toàn Batch

Dùng `sequence` hoặc một vòng gộp Result rõ chính sách. Không để nhiều partial side effect diễn ra rồi mới phát hiện lỗi nếu nghiệp vụ đòi atomicity.

### 39.3. Khi muốn kiểm lỗi tất cả dòng

Dùng Validation thu thập lỗi có vị trí/ID. Map vẫn có vai trò tạo kết quả mỗi dòng, còn một bước aggregate riêng tập hợp lỗi và quyết định có xuất quote hay không.

## 40. Một checklist nhỏ trước khi refactor vòng lặp sang `map`

Trước khi thay:

```java
for (A a : input) {
    output.add(transform(a));
}
```

bằng:

```java
List<B> output = input.stream()
    .map(transform)
    .toList();
```

hãy kiểm tra:

1. Vòng lặp cũ có **lọc hoặc bỏ qua** phần tử nào không?
2. Nó có **gộp nhiều phần tử** thành một kết quả không?
3. Nó có **thêm nhiều output** từ một input không?
4. Nó có mutate input hoặc trạng thái chung không?
5. Thứ tự cần giữ là **thứ tự logic của List** hay thứ tự gọi side effects?
6. Mapper có thể trả null hoặc ném exception không?
7. Kết quả cũ có bắt buộc mutable không?
8. Có yêu cầu List implementation cụ thể không?
9. Có vấn đề overflow, rounding, timezone hoặc locale không?
10. Việc đổi terminal có thể khiến mapper không chạy đầy đủ không?

Nếu vòng lặp cũ vừa lọc, vừa tạo nhiều output, vừa update DB, một lời gọi `map` đơn lẻ không bảo toàn hành vi. Hãy phân tách các trách nhiệm trước khi refactor.

## 41. JUnit 5: kiểm thử đúng số lượng, thứ tự và duplicate

Đặt các test sau trong `MapOrderLinesDemoTest.java` thuộc cùng package với `MapOrderLinesDemo`, và cấu hình dependency JUnit Jupiter 5 cho dự án thực hành. Dùng các import đầy đủ để tránh phụ thuộc vào snippet trước.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.function.Function;
import java.util.stream.IntStream;

import org.junit.jupiter.api.Test;

class MapOrderLinesDemoTest {

    private static MapOrderLinesDemo.Batch sample() {
        return new MapOrderLinesDemo.Batch(
            List.of(
                new MapOrderLinesDemo.Line(
                    "a-1", 1_250L, 2
                ),
                new MapOrderLinesDemo.Line(
                    "b-2", 900L, 1
                ),
                new MapOrderLinesDemo.Line(
                    "a-1", 1_250L, 2
                )
            )
        );
    }

    @Test
    void preservesSizeOrderAndRepeatedPositions() {
        var batch = sample();

        var mapped = MapOrderLinesDemo.project(
            batch,
            MapOrderLinesDemo.mapperFor(true)
        );

        assertEquals(3, mapped.size());

        assertEquals(
            List.of(
                "A-1 = 2500 cents",
                "B-2 = 900 cents",
                "A-1 = 2500 cents"
            ),
            mapped.stream()
                .map(MapOrderLinesDemo.LineView::label)
                .toList()
        );

        assertEquals(mapped.get(0), mapped.get(2));
    }

    @Test
    void projectionAgreesWithForLoop() {
        var batch = sample();
        var mapper = MapOrderLinesDemo.mapperFor(true);

        assertEquals(
            MapOrderLinesDemo.projectLoop(batch, mapper),
            MapOrderLinesDemo.project(batch, mapper)
        );
    }

    @Test
    void emptyBatchProducesEmptyList() {
        var batch = new MapOrderLinesDemo.Batch(
            List.of()
        );

        var output = MapOrderLinesDemo.project(
            batch,
            MapOrderLinesDemo.mapperFor(true)
        );

        assertTrue(output.isEmpty());
    }

    @Test
    void uppercaseFlagSpecializesMapper() {
        var batch = sample();

        var upper = MapOrderLinesDemo.project(
            batch,
            MapOrderLinesDemo.mapperFor(true)
        );

        var originalCase = MapOrderLinesDemo.project(
            batch,
            MapOrderLinesDemo.mapperFor(false)
        );

        assertEquals(
            "A-1",
            upper.get(0).sku()
        );

        assertEquals(
            "a-1",
            originalCase.get(0).sku()
        );

        assertEquals(
            upper.get(0).lineTotalCents(),
            originalCase.get(0).lineTotalCents()
        );
    }

    @Test
    void outputListIsUnmodifiable() {
        var output = MapOrderLinesDemo.project(
            sample(),
            MapOrderLinesDemo.mapperFor(true)
        );

        assertThrows(
            UnsupportedOperationException.class,
            () -> output.add(
                new MapOrderLinesDemo.LineView(
                    "X", 0L, "X = 0 cents"
                )
            )
        );
    }

    @Test
    void batchTakesStructuralSnapshot() {
        var source = new ArrayList<>(
            List.of(
                new MapOrderLinesDemo.Line(
                    "a-1", 1_250L, 2
                )
            )
        );

        var batch = new MapOrderLinesDemo.Batch(
            source
        );

        source.clear();

        assertEquals(1, batch.lines().size());
    }

    @Test
    void rejectsInvalidLineInput() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new MapOrderLinesDemo.Line(
                "A-1", -1L, 1
            )
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new MapOrderLinesDemo.Line(
                "A-1", 100L, 0
            )
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new MapOrderLinesDemo.Line(
                " ", 100L, 1
            )
        );
    }

    @Test
    void multiplicationOverflowIsDetected() {
        var batch = new MapOrderLinesDemo.Batch(
            List.of(
                new MapOrderLinesDemo.Line(
                    "BIG", Long.MAX_VALUE, 2
                )
            )
        );

        assertThrows(
            ArithmeticException.class,
            () -> MapOrderLinesDemo.project(
                batch,
                MapOrderLinesDemo.mapperFor(true)
            )
        );
    }

    @Test
    void mapperResultNullIsRejected() {
        Function<
            MapOrderLinesDemo.Line,
            MapOrderLinesDemo.LineView
        > badMapper = line -> null;

        assertThrows(
            NullPointerException.class,
            () -> MapOrderLinesDemo.project(
                sample(), badMapper
            )
        );

        assertThrows(
            NullPointerException.class,
            () -> MapOrderLinesDemo.projectLoop(
                sample(), badMapper
            )
        );
    }
}
```

### 41.1. Test nào đặc biệt liên quan đến map?

- `preservesSizeOrderAndRepeatedPositions`: đúng quan hệ **một vị trí → một vị trí**.
- `emptyBatchProducesEmptyList`: map trên List rỗng vẫn rỗng.
- `projectionAgreesWithForLoop`: hai cách triển khai cho cùng giá trị trên domain đã chọn.
- `mapperResultNullIsRejected`: hợp đồng riêng của **API project** chứ không tự gán cho mọi `Stream.map`.

### 41.2. Test không thay chứng minh luật

Test ba dòng có thể pass nhưng implementation vẫn sai ở input khác. Phần kế tiếp kiểm tra những **quan hệ tổng quát** và phân hoạch input, bổ sung bằng chứng cho những giả thiết của bài.

## 42. JUnit 5: kiểm tra luật identity và composition

Các test trong mục này cũng có thể đặt trong `MapOrderLinesDemoTest` ở phần trước.

### 42.1. Identity trên List dữ liệu miền

```java
@Test
void mapIdentityPreservesValuesAndPositions() {
    var batch = sample();

    List<MapOrderLinesDemo.Line> original =
        batch.lines();

    List<MapOrderLinesDemo.Line> mapped =
        original.stream()
            .map(Function.identity())
            .toList();

    assertEquals(original, mapped);
    assertEquals(original.size(), mapped.size());
}
```

Đây là cách kiểm tương đương nội dung, không assert `original == mapped`.

### 42.2. Composition với hai kiểu đầu ra khác nhau

```java
@Test
void mapCompositionLawHoldsForPureMappers() {
    var batch = sample();

    Function<MapOrderLinesDemo.Line, Long> total =
        line -> Math.multiplyExact(
            line.unitPriceCents(),
            (long) line.quantity()
        );

    Function<Long, String> label =
        cents -> cents + " cents";

    List<String> stepByStep = batch.lines()
        .stream()
        .map(total)
        .map(label)
        .toList();

    List<String> combined = batch.lines()
        .stream()
        .map(total.andThen(label))
        .toList();

    assertEquals(stepByStep, combined);
    assertEquals(
        List.of(
            "2500 cents",
            "900 cents",
            "2500 cents"
        ),
        combined
    );
}
```

**Ý nghĩa:** với các hàm thuần, không null và input hợp lệ, `map(f).map(g)` có cùng output như `map(f.andThen(g))`.

### 42.3. Không dùng hàm có side effect để “kiểm luật”

Nếu f ghi DB hoặc tăng counter, test có thể so output thành công nhưng đã bỏ qua side effect. Đó không phải phép chứng minh luật về mọi hành vi. Khi cần bảo toàn hiệu ứng trong refactor, viết test **trace/order/số lần** riêng và không đưa effect vào core map.

## 43. Kiểm thử theo thuộc tính: giữ kích thước và phép ánh xạ theo chỉ số

Với một List có `n` phần tử và mapper `f` thuần, tổng trên miền:

```text
size(map(f, xs)) = size(xs)

for each i in [0, n):
    map(f, xs)[i] = f(xs[i])
```

Một test theo kích thước nguồn thay đổi:

```java
@Test
void mappingPreservesSizeForManyListLengths() {
    for (int length = 0; length <= 100;
         length++) {

        List<Integer> source =
            IntStream.range(0, length)
                .boxed()
                .toList();

        List<Integer> mapped = source.stream()
            .map(n -> n * 3)
            .toList();

        assertEquals(
            source.size(),
            mapped.size()
        );

        for (int i = 0; i < length; i++) {
            assertEquals(
                source.get(i) * 3,
                mapped.get(i)
            );
        }
    }
}
```

Các giá trị `0..99` nhỏ, nên không có overflow trong phép nhân 3. Đây là test kỹ thuật của luật cardinality/position trên phạm vi đại diện; nó không thay lập luận toán học về map trên mọi List.

### 43.1. Những input khó hơn nên sinh thêm

- List rỗng.
- List một phần tử.
- List có phần tử lặp.
- List có giá trị âm/0/dương.
- Chuỗi Unicode/whitespace đa dạng.
- Số ở biên overflow.
- List lồng nhau có hàng rỗng, hàng dài.
- Những mapper trả null hoặc ném lỗi nếu API cho phép.
- Nguồn có hoặc không có encounter order.

### 43.2. Sinh dữ liệu theo hợp đồng thay vì sinh mọi thứ bừa bãi

Nếu `Line` chỉ cho phép số lượng dương, generator cho **Line hợp lệ** phải giữ invariant đó. Test riêng dữ liệu thô không hợp lệ ở constructor. Đưa input không thuộc miền vào rồi gọi đó là “phản ví dụ luật map” là sai hướng suy luận.

## 44. Metamorphic testing: chia input rồi map từng phần

Với một List:

```text
xs = left ++ right
```

trong đó `++` là phép nối List theo thứ tự, map thuần thỏa:

```text
map(f, left ++ right)
    =
map(f, left) ++ map(f, right)
```

Đây là luật hữu ích khi muốn chia một batch thành nhiều phần mà không đổi output **nếu việc ánh xạ từng phần tử độc lập**.

### 44.1. Minh họa Java

```java
@Test
void splittingInputPreservesMappedValues() {
    List<Integer> source =
        List.of(1, 2, 2, 5, 8);

    Function<Integer, Integer> f =
        n -> n * 10;

    List<Integer> whole = source.stream()
        .map(f)
        .toList();

    for (int split = 0;
         split <= source.size();
         split++) {

        List<Integer> left =
            source.subList(0, split)
                .stream().map(f).toList();

        List<Integer> right =
            source.subList(split, source.size())
                .stream().map(f).toList();

        List<Integer> joined =
            new ArrayList<>(left);

        joined.addAll(right);

        assertEquals(whole, joined);
    }
}
```

### 44.2. Tại sao phải test cả split = 0 và split = n?

Chúng kiểm trường hợp có một nhóm rỗng, tương ứng:

```text
map(f, [] ++ xs) = map(f, xs)

map(f, xs ++ []) = map(f, xs)
```

Với những luật về collection, đầu vào rỗng thường bộc lộ bug mà test chỉ có danh sách dài không phát hiện.

### 44.3. Điều kiện: mapper không phụ thuộc global index

Nếu mapper tăng một counter dùng chung để tạo số thứ tự, ánh xạ chia hai đợt có thể cho kết quả khác ánh xạ một đợt. Khi cần số thứ tự theo vị trí, dùng một dữ liệu **có index rõ** hoặc phép `IntStream.range`, thay vì counter có tác dụng phụ trong lambda.

## 45. Map và dữ liệu có index: khi vị trí là một phần nghiệp vụ

Bản thân `Function<T,R>` trong `Stream.map` nhận **phần tử**, không nhận index. Nếu cần gắn số dòng nhập:

```java
record IndexedValue<T>(int index, T value) {}

List<String> raw =
    List.of("A", "B", "C");

List<IndexedValue<String>> indexed =
    IntStream.range(0, raw.size())
        .mapToObj(i ->
            new IndexedValue<>(i, raw.get(i))
        )
        .toList();
```

Kết quả có:

```text
[(0,"A"), (1,"B"), (2,"C")]
```

### 45.1. Ánh xạ trên dữ liệu đã được đánh index

```java
List<IndexedValue<Integer>> lengths =
    indexed.stream()
        .map(item ->
            new IndexedValue<>(
                item.index(),
                item.value().length()
            )
        )
        .toList();
```

Bây giờ index được truyền qua mapper dưới dạng **dữ liệu**, không là side effect.

### 45.2. Cẩn thận khi source thay đổi đồng thời

Cách `IntStream.range(0, raw.size())` cộng với `raw.get(i)` giả định List ổn định trong khi duyệt. Với List mutable bị thread khác sửa, có thể đọc sai hoặc ném lỗi. Chọn snapshot trước khi đánh index nếu cần.

### 45.3. Không suy ra `map` tự bảo tồn ID nghiệp vụ

Nếu mapper trả một record mới và bỏ trường `orderId`, output vẫn giữ vị trí nhưng **mất định danh nghiệp vụ**. “Cấu trúc List” và “các field quan trọng của đối tượng” là hai loại hợp đồng khác nhau. Test cả hai nếu nghiệp vụ cần giữ ID.

## 46. Map với dữ liệu tùy chọn và kết quả lỗi: bốn hình dạng cần nhớ

Xét một phần tử kiểu `A`, một hàm `f : A → B` và một phép tính có thể lỗi `g : A → Result<B,E>`.

| Đầu vào | Phép toán | Kết quả |
| --- | --- | --- |
| `List<A>` | `map(f)` | `List<B>` |
| `Optional<A>` | `map(f)` | `Optional<B>` |
| `Result<A,E>` | `map(f)` | `Result<B,E>` |
| `List<A>` | `map(g)` | `List<Result<B,E>>` |

### 46.1. Hai chiều gộp khác nhau

```text
List<A>
   │ map(g)
   ▼
List<Result<B,E>>
```

là **kết quả từng vị trí**.

```text
List<Result<B,E>>
   │ sequence / traverse
   ▼
Result<List<B>,E>
```

là **kết quả của cả batch**, có thể thất bại nếu một phần tử lỗi theo chính sách đã định.

### 46.2. Cấu trúc bên ngoài quan trọng

`List<Optional<B>>` giữ một Optional ở mỗi vị trí. `Optional<List<B>>` có hoặc không có **một List tổng thể**. Hai kiểu này không hoán đổi tự do:

```text
List<Optional<B>>
    = nhiều vị trí, mỗi vị trí có thể thiếu

Optional<List<B>>
    = có hoặc không có cả danh sách
```

Suy luận đúng về “giữ cấu trúc” bắt đầu bằng việc **nhìn tầng ngoài cùng của kiểu**.

## 47. Những lỗi phổ biến khi học và dùng map

### 47.1. Viết `map` nhưng thực chất muốn lọc

```java
.map(x -> shouldKeep(x) ? x : null)
```

Nếu ý định là loại phần tử, dùng `filter`. Nếu muốn ghi một trạng thái “bị loại” ở cùng vị trí, dùng `Result` hoặc kiểu tổng có tên thay vì null.

### 47.2. Dùng `flatMap` khi còn cần nhóm dữ liệu

Kết quả bị phẳng sẽ mất ranh giới nhóm nếu không lưu metadata. Tách mục tiêu “biến đổi từng nhóm” và “gộp mọi phần tử”.

### 47.3. Tin rằng map chạy ngay

`Stream.map` lazy. Chưa có terminal operation thì phép biến đổi không cần chạy.

### 47.4. Tin rằng mọi mapper chạy đúng một lần

`count` có thể bỏ qua mapper; terminal short-circuit có thể dừng sớm. Đừng dựa vào số lần callback để gửi email hoặc update state.

### 47.5. Nghĩ `Stream.toList()` trả ArrayList có thể sửa

Nó trả List không cho sửa cấu trúc. Nếu cần mutable List, chọn collector đúng.

### 47.6. Coi map(identity) là deep copy

Identity giữ reference tới phần tử. Không tạo snapshot sâu.

### 47.7. Dùng `map` để xử lý exception mà không có error policy

Mapper ném exception làm terminal thất bại. Muốn kết quả từng dòng, trả Result tại mỗi vị trí.

### 47.8. Tin rằng map giữ thứ tự thực thi callback trong parallel stream

Chỉ có thể khẳng định **encounter order của kết quả** với những operation và nguồn có order theo contract. Thứ tự gọi mapper song song không được bảo đảm như vòng lặp đơn luồng.

### 47.9. Coi `List` và `Set` có cùng ngữ nghĩa duplicate

List cho phép vị trí trùng giá trị; Set loại duplicate. Chuyển List đã map sang Set có thể đổi cardinality.

### 47.10. Coi `Map<K,V>` và phương thức `map` là một

Map interface là bảng khóa–giá trị, còn `map` của Stream là phép biến đổi. Mapping key vào Map mới có thể gây collision.

### 47.11. Lẫn mapping với aggregation

Muốn tổng tiền toàn đơn hàng cần phép gộp/reduce; map chỉ tạo subtotal **từng dòng**.

### 47.12. Đổi thứ tự map/filter tùy tiện

Mapper có thể ảnh hưởng điều kiện lọc, kiểu hoặc error policy. Chỉ refactor khi đã chứng minh tương đương theo input hợp lệ.

### 47.13. Dùng mapper ghi vào shared List

Đặc biệt nguy hiểm trong parallel stream, có thể gây race condition.

### 47.14. Trả null từ mapper rồi gọi `List.copyOf`

`List.copyOf` từ chối null. Xác định null policy và bảo vệ bằng type/validation.

### 47.15. Cho rằng dùng record làm mọi phần tử bất biến sâu

Record với component mutable vẫn có aliasing. Cần defensive copy và immutable nested values khi domain yêu cầu.

### 47.16. Dùng số nguyên tiền mà không xử lý overflow

`mapToLong(...).sum()` và `price*quantity` có thể overflow. Xác định numeric policy và dùng phép kiểm tương ứng.

### 47.17. Kết luận một pipeline nhanh hơn chỉ vì ít dòng code

Stream có overhead và cơ hội JIT khác vòng lặp; cần benchmark với workload thật.

### 47.18. Dùng unit test chỉ kiểm phần tử đầu

Một map lỗi có thể đảo thứ tự phần cuối hoặc loại duplicate. Kiểm toàn bộ cấu trúc khi yêu cầu quan trọng.

## 48. Hiệu năng: map có mất phí không?

Tính đúng và dễ đọc nên đi trước. Về hiệu năng, `Stream.map` có thể tạo các wrapper và lambda, còn `toList()` cần materialize List kết quả. Vòng lặp có thể dùng ArrayList được cấp trước capacity.

### 48.1. Các yếu tố cần đo

- Kích thước dữ liệu.
- Chi phí mapper (nặng CPU hay gần như không).
- Boxing/unboxing (`Stream<Integer>` so với `IntStream`).
- Số object trung gian.
- Có materialize List hay chỉ aggregate?
- Dữ liệu có order, có cần ordered terminal?
- Có nguồn primitive array hay source object phức tạp?
- JIT warmup và escape analysis.
- Chi phí GC, memory retention và concurrency.

### 48.2. Pipeline có thể tránh tạo collection trung gian

```java
long sum = lines.stream()
    .mapToLong(Line::unitPriceCents)
    .reduce(0L, Math::addExact);
```

Về ngữ nghĩa, đây là mapping từ Line sang long rồi reduce thành sum. Không cần tạo một List<Long> tạm nếu mục tiêu chỉ là tổng.

### 48.3. Primitive mapping cho workload số

`mapToInt`, `mapToLong`, `mapToDouble` tránh một số boxing thường gặp khi map sang wrapper number. Đổi lại chúng có API khác Stream object; chọn theo ý nghĩa đầu ra.

### 48.4. Khi nào parallel stream đáng cân nhắc?

Mapper độc lập, thuần và tương đối tốn CPU trên lượng dữ liệu đủ lớn có thể có lợi. Những mapper cực nhẹ trên List nhỏ thường không đủ việc để bù overhead. Không benchmark bằng cách chỉ đếm thời gian một lượt chạy thiếu warmup.

### 48.5. Law không bảo đảm cùng performance

Hai pipeline:

```java
stream.map(f).map(g)
stream.map(f.andThen(g))
```

có thể tương đương theo giá trị với mapper thuần nhưng khác cấu trúc wrapper, khả năng inline và profiler trace. Luật Functor là **luật nghĩa**, không phải theorem về tốc độ.

## 49. Refactor an toàn: từ vòng lặp khó hiểu sang các bước có ý nghĩa

Ví dụ legacy:

```java
List<String> output = new ArrayList<>();

for (String raw : input) {
    if (raw != null && !raw.isBlank()) {
        String clean =
            raw.strip().toUpperCase(Locale.ROOT);

        if (clean.startsWith("SKU-")) {
            output.add(clean.substring(4));
        }
    }
}
```

Vòng lặp trên **vừa filter vừa map vừa filter vừa map**. Không thể thay bằng **một map duy nhất** và tuyên bố bảo toàn semantics.

Một refactor diễn đạt rõ:

```java
List<String> output = input.stream()
    .filter(Objects::nonNull)
    .filter(raw -> !raw.isBlank())
    .map(String::strip)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .filter(s -> s.startsWith("SKU-"))
    .map(s -> s.substring(4))
    .toList();
```

### 49.1. Điều gì được giữ?

- Những giá trị bị bỏ qua vẫn bị bỏ qua theo các điều kiện.
- Những giá trị được giữ được biến đổi theo thứ tự cũ.
- Encounter order từ List được giữ.
- Không tự loại trùng.
- Có thể trả một List không sửa được; nếu contract cũ cho phép sửa output, **đây là một thay đổi cần đánh giá**.

### 49.2. Đầu vào nào cần test?

```text
null
""
"  "
" SKU-A "
"SKU-A"
"SKU-B"
"OTHER"
" sku-a "
"SKU-"
```

Với input `"SKU-"`, code trả chuỗi rỗng trong output vì `substring(4)` cho empty. Đây có phải hợp đồng đúng? Nếu không, cần **thay đổi nghiệp vụ có chủ đích** và test, không mô tả mọi sửa đổi là refactor giữ nguyên.

### 49.3. Bảo toàn lỗi và effects

Nếu vòng lặp cũ ghi audit ở mỗi lần giữ một phần tử, việc bỏ ghi audit khỏi phiên bản mới là thay contract. Có thể tách audit ở shell sau khi materialize kết quả, nhưng phải đánh giá timing, failure policy và yêu cầu bắt buộc.

## 50. Map và thiết kế API: khi nào nên trả Function hoặc List?

Một factory:

```java
static Function<Line, LineView> mapperFor(
    boolean uppercaseSku
);
```

trả **hành vi biến đổi từng phần tử**.

Một method:

```java
static List<LineView> project(
    Batch batch,
    Function<Line, LineView> mapper
);
```

trả **kết quả biến đổi toàn bộ container**.

Hai abstraction có trách nhiệm khác nhau:

- Factory chọn policy.
- Mapper xử lý một phần tử.
- Project duyệt container và materialize kết quả.

### 50.1. Khi nào dùng method cụ thể?

Nếu hệ thống chỉ có một chính sách duy nhất và không cần injection, một method:

```java
static LineView toLineView(Line line)
```

có thể dễ đọc hơn factory trả Function. Không cần biến mọi method thành HOF.

### 50.2. Khi nào dùng custom functional interface?

Nếu `Function<Line,LineView>` chưa truyền đạt đủ hợp đồng, có thể có:

```java
@FunctionalInterface
interface LineProjector {
    LineView project(Line line);
}
```

API miền lớn có thể cần tên, tài liệu và chính sách exception cụ thể. Với code cục bộ, `Function` có sẵn thường đủ.

### 50.3. Khi nào không nên map?

Nếu mục tiêu là transaction nhiều bước có I/O phụ thuộc lẫn nhau, một chuỗi Stream.map lồng callback dài có thể che luồng điều khiển. Dùng service/workflow có tên và quản lý transaction rõ; giữ map cho những **phép biến đổi dữ liệu** có ý nghĩa.

## 51. Map trong kiến trúc functional core / imperative shell

```text
Imperative shell:
    HTTP / DB / file / message
           │
           ▼
   parse, authorize, load data
           │
           ▼
      immutable Batch
           │
           ▼
Functional core:
      stream.map(projector)
           │
           ▼
   List<LineView> / typed errors
           │
           ▼
Imperative shell:
    render, persist, emit event
```

Lợi ích:

- Có thể test core bằng input được tạo trong memory.
- Không cần mock DB để kiểm phép chuyển từng dòng.
- Có thể so output theo vị trí và equality của record.
- Có thể áp dụng luật Functor khi mapper đáp ứng điều kiện.
- Có thể tách chính sách lỗi cho toàn batch khỏi I/O transaction.

### 51.1. Tính thuần không đến từ tên method

`map` là một API, không phải chứng chỉ purity. Nếu mapper đọc clock hoặc sửa global state, pipeline vẫn effectful. Đưa dependency bất biến vào đầu vào/closure và đặt những tác dụng phụ bắt buộc ở shell.

### 51.2. Khi input là snapshot dữ liệu DB

Một Batch có thể được tạo từ snapshot tại một thời điểm. Map thuần của Batch đó có thể chính xác theo snapshot nhưng không hứa phản ánh dữ liệu mới nhất trong DB. Tính ổn định của phép tính và freshness của hệ thống là hai vấn đề khác nhau.

## 52. Bài tập thực hành

### Bài 1 — Biến đổi cơ bản

Cho `[2,4,6]`, dùng `map(n -> n * 3)` trong Java 17. Viết output bằng tay trước khi chạy.

### Bài 2 — Đổi kiểu phần tử

Cho List<String> tên người, dùng `map(String::length)` để nhận List<Integer>. Xác nhận số lượng List không đổi.

### Bài 3 — Mapper có tên

Trích mapper `String → String` chuẩn hóa whitespace thành một biến `Function` rồi dùng trong hai pipeline khác nhau.

### Bài 4 — Method reference

Thay `name -> name.length()` bằng `String::length`. Nêu điều kiện đầu vào không null.

### Bài 5 — Giữ duplicate

Cho `[1,1,2,2]`, map số thành chuỗi `"n=" + n`. Kiểm kết quả vẫn có bốn phần tử.

### Bài 6 — Thứ tự

Cho `["C","A","B"]`, dùng map lowercase và kiểm output `["c","a","b"]`. Không dùng sorted.

### Bài 7 — Map vs filter

Cho `[1,2,3,4,5]`, tạo một pipeline dùng filter số chẵn rồi map nhân mười. Giải thích vì sao output có ít vị trí hơn input.

### Bài 8 — Map vs flatMap

Cho mỗi `n` tạo `List.of(n,-n)`. So kết quả khi `map` và `flatMap` với nguồn `[1,2,3]`.

### Bài 9 — Dữ liệu lồng nhau

Cho `[[1,2],[3],[4,5,6]]`, tăng mọi phần tử lên một nhưng giữ số hàng và số phần tử mỗi hàng.

### Bài 10 — Map tầng ngoài

Với cùng ma trận, map mỗi hàng thành kích thước; giải thích output có ba số, không có sáu số.

### Bài 11 — Optional.map

Cho `Optional.of(" Lan ")`, áp dụng strip rồi length. Lặp lại với Optional.empty.

### Bài 12 — Optional và null

Map `Optional.of("A")` với mapper trả null; so với `Stream.of("A").map(...).toList()` trên Java 17. Giải thích ngữ nghĩa khác nhau.

### Bài 13 — Stream lazy

Tạo Stream với map có counter, chưa terminal. Chỉ ra vì sao counter chưa cần tăng. Không dùng counter như logic nghiệp vụ.

### Bài 14 — `count` có thể bỏ mapper

Tạo một Stream từ List có size rõ và map có diagnostic print. Gọi `count()`; giải thích vì sao không có bảo đảm callback in cho mọi phần tử.

### Bài 15 — Short-circuit

Cho nguồn lớn, map một function thuần rồi `findFirst` và `limit(2)`. So số output materialize, không suy đoán số callback trong parallel execution.

### Bài 16 — `toList` vs `Collectors.toList`

Dùng `Stream.toList()` rồi thử `add`. Nếu cần ArrayList mutable, dùng `Collectors.toCollection(ArrayList::new)`.

### Bài 17 — Primitive map

Cho List<Product> có giá cent, dùng `mapToLong` rồi reduce với `Math.addExact`. Test overflow bằng số lớn.

### Bài 18 — Mapping values trong Map

Cho `Map<String,Integer>` lưu số lượng, đổi value thành nhãn String mà giữ key. Nêu chính sách iteration order.

### Bài 19 — Collision khóa

Cho hai key `"a"` và `"A"`, uppercase key khi tạo Map mới. Nêu và cài chính sách collision rõ ràng.

### Bài 20 — Closure immutable

Tạo mapper thêm tiền tố được cấu hình qua factory. Đảm bảo prefix là String không null và không phụ thuộc global mutable state.

### Bài 21 — Không mutate input

Dùng record `User(name,status)`, tạo List<User> mới với status cập nhật thay vì gọi setter trên object cũ.

### Bài 22 — Chương trình hoàn chỉnh

Chạy `MapOrderLinesDemo`, kiểm ba input và ba output, bao gồm hai dòng trùng giá trị. Tính tổng tiền từng dòng bằng tay.

### Bài 23 — Test hai cách triển khai

So `project` và `projectLoop` bằng `assertEquals` trên List kết quả. Thêm test cho Batch rỗng, một dòng, nhiều dòng.

### Bài 24 — Luật Functor

Viết test `map(identity)` và `map(f).map(g)` bằng `map(f.andThen(g))` với mapper thuần trên List có duplicate.

### Bài 25 — Partition law

Cắt List nhiều vị trí, map từng nửa rồi nối lại. So với map cả List. Kiểm trường hợp cắt tại 0 và n.

### Bài 26 — Tập hợp lỗi theo từng dòng

Viết `parseQuantity` trả Result; dùng map để nhận `List<Result<Quantity,Error>>`, giữ mỗi vị trí và mã lỗi tương ứng.

### Bài 27 — Sequence

Cài một helper `sequence` cho List<Result<A,E>>. Mô tả chính sách fail-fast và so với giữ List<Result> theo từng dòng.

### Bài 28 — Chuyển vòng lặp legacy

Lấy một vòng lặp có filter, map và side effect. Tách ra thành các bước có tên mà không đổi hành vi public; viết characterization tests.

### Bài 29 — Parallel stream và shared state

Dùng mapper thuần tính square. So output ordered `toList` với sequential. Sau đó phân tích vì sao ghi vào ArrayList chia sẻ là không an toàn.

### Bài 30 — Đánh giá hiệu năng

Với workload đủ lớn, so for-loop, Stream.map và primitive map. Viết rõ workload, warmup, cách tiêu thụ kết quả và tính đúng của oracle trước khi so thời gian.

## 53. Câu hỏi tự đánh giá

1. Map là phép biến đổi gì ở mức mô hình?
2. Vì sao `map` là một higher-order function?
3. Kiểu `A → B` được nâng thành kiểu nào với List?
4. “Giữ cấu trúc” có nghĩa gì với List?
5. Map có tự loại duplicate không?
6. Map có tự sort không?
7. Map có tự đổi số phần tử đầu ra khi materialize đầy đủ không?
8. Vì sao mapper trả List không làm phẳng List ngoài?
9. `flatMap` khác map ở chỗ nào?
10. `filter` thay cardinality ra sao?
11. `distinct` khác map như thế nào?
12. `reduce` trả loại kết quả gì?
13. Java `List` có method `map` giống Optional không?
14. `Stream.map` có kiểu mapper nào?
15. Vì sao `Function<? super A,? extends B>` linh hoạt?
16. Khi nào method reference dễ đọc hơn lambda?
17. Có thể truyền `Function<Object,String>` vào Stream<String> không?
18. Vì sao generic typing không chứng minh mapper thuần?
19. Encounter order khác thứ tự gọi callback thế nào?
20. Một `HashSet` có cam kết thứ tự input như List không?
21. Java Stream.map là intermediate hay terminal operation?
22. Khi nào mapper thường bắt đầu chạy?
23. Một Stream đã terminal có dùng lại được không?
24. Mapper Function có dùng lại được không?
25. Vì sao `count` có thể không gọi mapper?
26. `findFirst` có thể dừng trước khi map hết nguồn không?
27. Map có phù hợp để gửi email bắt buộc không?
28. `Stream.toList()` có cho phép `add` không?
29. `Collectors.toList()` có bảo đảm mutable ArrayList không?
30. Khi nào dùng `toCollection(ArrayList::new)`?
31. `Optional.map` làm gì trên empty?
32. `Optional.map` có thể trả empty khi mapper trả null không?
33. `Stream.map` và `Optional.map` có chính sách null giống nhau không?
34. Null có nghĩa “lọc bỏ” đối với Stream.map không?
35. `List.copyOf` có chấp nhận phần tử null không?
36. Map trên List lồng nhau giữ những tầng nào nếu map ở cả hai tầng?
37. Map ngoài thành `List::size` thay đổi cấu trúc tầng trong thế nào?
38. `mapToInt` khác `map` trả Integer ở đâu?
39. `LongStream.sum()` có thể overflow không?
40. Khi nào cần `Math.addExact`/`multiplyExact`?
41. Luật Functor identity phát biểu ra sao?
42. Tại sao map(identity) không đồng nghĩa deep copy?
43. Luật Functor composition phát biểu thế nào?
44. Vì sao luật Optional composition cần chú ý mapper trả null?
45. Pure function ảnh hưởng việc kiểm luật như thế nào?
46. `List<Result<A,E>>` có ý nghĩa gì?
47. `Result<List<A>,E>` khác List<Result> thế nào?
48. Vì sao mapper có thể thất bại làm terminal không trả List?
49. Tại sao Set.copyOf không thích hợp thay List khi cần duplicate/order?
50. Khi mapping Map values, những thuộc tính nào được giữ?
51. Khi mapping Map keys, có thể xảy ra collision nào?
52. Một closure capture ArrayList mutable có làm mapper ổn định không?
53. Vì sao parallel Stream cần stateless/non-interfering mapper?
54. Vì sao một List kết quả unmodifiable chưa deep immutable?
55. Một vòng lặp có filter và side effect có thể đổi thành một map duy nhất mà không kiểm thêm không?
56. Test nào giúp chứng minh map giữ vị trí từng phần tử?
57. Metamorphic partition law của List map phát biểu thế nào?
58. Khi cần index, vì sao nên biến index thành dữ liệu thay vì mutable counter?
59. Để so hiệu năng Stream và vòng lặp, cần kiểm tra những điều gì?
60. Một refactor dùng map nên bảo toàn những hợp đồng nào ngoài output?

## 54. Checklist kiểm tra một phép ánh xạ trong thiết kế phần mềm

| Câu hỏi | Tiêu chí/kiểm tra |
| --- | --- |
| Một input cho bao nhiêu output? | Đúng một → map; 0/n → cân nhắc filter/flatMap |
| Container ngoài là gì? | List, Stream, Optional, Map, Result hay tree |
| “Giữ cấu trúc” nghĩa cụ thể gì? | Vị trí, encounter order, số slot, shape nhánh |
| Có duplicate quan trọng không? | Không đổi sang Set/distinct vô cớ |
| Source có encounter order không? | Không bịa thứ tự HashSet/HashMap |
| Mapper có thể trả null không? | Quy định validation hoặc Result |
| Mapper có thể ném lỗi không? | Chọn fail-fast hay typed per-row outcome |
| Có mutable alias không? | Snapshot, immutable elements, ownership |
| Có side effect không? | Đưa về imperative shell nếu có thể |
| Stream có terminal chưa? | Map là lazy intermediate |
| Terminal có short-circuit không? | Không dựa callback count |
| Kết quả có phải mutable List không? | `Stream.toList()` là unmodifiable |
| Có mapping lồng nhau không? | Chọn map ở đúng tầng |
| Có nhu cầu flatten không? | Dùng flatMap có chủ đích |
| Có tổng/gom nhóm không? | Dùng reduce/collector riêng |
| Có cần primitive stream không? | mapToInt/mapToLong |
| Có overflow/precision không? | Kiểm số học và đơn vị |
| Mapper có khớp kiểu không? | Generic A→B, tránh raw casts |
| Có thể gộp hai map không? | Functor composition + tiền điều kiện |
| Có cần default no-op không? | Function.identity khi thực sự trung tính |
| Có chạy song song không? | Stateless, non-interfering, stable input |
| Có mapping Map keys không? | Collision/merge policy |
| Có cần giữ row index/ID không? | Đưa vào kiểu đầu ra |
| Có test luật không? | Identity/composition/position/partition |
| Có đo hiệu năng không? | Workload thật và correctness oracle |

## 55. Tổng kết: biến đổi giá trị, giữ hình dạng logic

Cốt lõi của `map` là:

```text
f : A → B

map(f) : List<A> → List<B>

[a, b, c]
   │
   ▼
[f(a), f(b), f(c)]
```

**Với một List được ánh xạ thành công**, mỗi vị trí đầu vào có một vị trí đầu ra tương ứng; thứ tự và số phần tử được giữ, kể cả các phần tử trùng giá trị. Mapper có thể đổi kiểu A thành B, tạo object mới và thay giá trị từng phần tử.

Trong Java 17:

- `Stream.map` là **lazy intermediate operation**, không có bảo đảm callback luôn chạy một lần cho mỗi nguồn khi terminal dừng sớm hoặc tối ưu.
- `Stream.toList()` materialize kết quả theo encounter order khi có, trả List **unmodifiable**.
- `Optional.map` giữ empty, áp dụng lên giá trị present, nhưng **mapper trả null biến present thành empty**.
- `map` **không** phải `filter`, `flatMap`, `distinct`, `sorted` hay `reduce`; các phép này có ngữ nghĩa thay cấu trúc hoặc gộp khác.
- Hai luật Functor **identity** và **composition** giúp suy luận/refactor khi mapper thuần, tổng trên miền và phù hợp chính sách null.
- Một mapper có thể đổi kiểu, ném lỗi, giữ reference mutable hoặc có side effect. **Tên `map` không chứng minh purity hay thread safety.**
- Khi cần kết quả lỗi cho từng dòng, hãy map sang `List<Result<B,E>>`. Khi cần một kết quả lỗi cho toàn batch, thiết kế thêm bước gộp có chính sách rõ.
- Khi xuất output miền, giữ nguyên các thông tin nghiệp vụ quan trọng như index, order ID, đơn vị và invariant; “shape của container” không thay thế những hợp đồng đó.

**Câu hỏi quyết định trước khi dùng map:** “Tôi có thực sự muốn biến *mỗi phần tử* thành *một kết quả* ở cùng vị trí logic, hay tôi muốn chọn lọc, làm phẳng, gộp dữ liệu hoặc thực hiện tác dụng phụ?” Khi trả lời chính xác, map trở thành công cụ nhỏ nhưng mạnh để xây các phép biến đổi dữ liệu dễ đọc, dễ kiểm thử và dễ hợp thành.
