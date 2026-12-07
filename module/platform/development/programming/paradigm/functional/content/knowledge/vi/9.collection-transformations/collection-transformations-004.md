# Phân biệt một–một, một–nhiều và nhiều–một trong phép biến đổi

Khi biến đổi tập hợp, ta không chỉ cần biết **mỗi phần tử được tính như thế nào**, mà còn phải biết **một phần tử đầu vào có thể tạo ra bao nhiêu kết quả**, và **nhiều phần tử được gộp theo quy tắc nào**. Ba hình dạng phổ biến là:

- **Một–một (1 → 1):** mỗi phần tử đầu vào tạo **đúng một** giá trị đầu ra. Điển hình là `map`.
- **Một–nhiều (1 → 0..N):** mỗi phần tử có thể tạo **không, một hoặc nhiều** giá trị đầu ra. Điển hình là `flatMap`; `filter` là trường hợp giới hạn **1 → 0..1**.
- **Nhiều–một (N → 1):** kết hợp cả tập hợp hoặc một nhóm phần tử thành **một giá trị tổng hợp**. Điển hình là `reduce`, tổng, đếm; `groupingBy` tạo **một kết quả cho mỗi khóa**, không nhất thiết chỉ một cho toàn bộ nguồn.

Nhầm ba hình dạng dễ dẫn đến những lỗi tinh vi: dùng `map` tạo `List<List<T>>` thay vì danh sách phẳng; dùng `distinct` để “gộp” mà làm mất số lượng; dùng `toMap` với khóa trùng và không có merge policy; tính tổng bằng callback có tác dụng phụ; hoặc tưởng `groupingBy` cho đúng một giá trị duy nhất thay vì một **bảng các nhóm**.

Bài học thuộc chương **Biến đổi tập hợp** của module **FUNCTIONAL_PROGRAMMING**. Ta dùng mô hình lập trình hàm — **hàm thuần khiết**, dữ liệu bất biến, hàm bậc cao và phép hợp thành — để suy luận về **hình dạng dữ liệu** trước khi chọn API. Các ví dụ sử dụng Java 8, chủ yếu là `Stream.map`, `filter`, `flatMap`, `reduce` và `Collectors`. Một chương trình Java 8 hoàn chỉnh ở phần 11 minh họa chuỗi **đơn hàng → dòng hàng → đóng góp doanh thu → tổng hợp theo SKU → báo cáo**.

> **Điểm mấu chốt:** Các nhãn 1–1, 1–N và N–1 mô tả **số lần xuất hiện của kết quả trên phần tử/nhóm**, không tự khẳng định hàm là song ánh, dữ liệu không có duplicate, tính toán bất đồng bộ, hay có/không có tác dụng phụ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại phép biến đổi theo **số phần tử đầu vào/đầu ra** và nhận biết miền **0..1**, **0..N**.
2. Phân biệt `map` với `flatMap` và `filter` bằng **chữ ký kiểu** và **hình dạng collection**.
3. Dự đoán cardinality và kiểu kết quả của một pipeline khi có hoặc không có bước mở phẳng.
4. Giải thích `reduce`/`collect`/`groupingBy` là các dạng **tổng hợp** và chỉ rõ phạm vi gộp.
5. Xử lý khóa trùng khi dùng `Collectors.toMap` theo chính sách nghiệp vụ rõ ràng.
6. Phân biệt **số dòng**, **số đơn**, **số lượng đơn vị hàng**, **số SKU duy nhất** và **tổng tiền**.
7. Chọn phép tổng hợp phù hợp với luật **phần tử đơn vị** và **tính kết hợp**.
8. Giữ các callback biến đổi thuần khiết, tránh state mutation và kết quả phụ thuộc thứ tự không mong muốn.
9. Phân tích trường hợp rỗng, giá trị null, overflow, nhiều nhóm và lỗi dữ liệu đầu vào.
10. So sánh vòng lặp, Stream pipeline và phương pháp tổng hợp theo **đúng kết quả**, **khả năng đọc**, **bộ nhớ** và **độ phức tạp**.
11. Kiểm thử kết quả và các bất biến cardinality của một pipeline nhiều giai đoạn.
12. Liên hệ `map` với Functor, `flatMap` với phép hợp thành trong ngữ cảnh, và `reduce` với fold mà không đồng nhất mọi API có tên tương tự.

## 1. Cardinality: số lượng kết quả có thể phát sinh

**Cardinality** ở đây là số lần xuất hiện của phần tử, không phải số giá trị phân biệt theo `equals`. Giả sử tập đầu vào là một **List** có `n` phần tử. Một hàm biến đổi có thể:

- Tạo **đúng một kết quả cho mỗi phần tử**, cho List đầu ra có `n` phần tử.
- Giữ lại một phần tử hoặc bỏ đi, đầu ra từ `0` đến `n`.
- Mở mỗi phần tử ra `k_i` phần tử, tổng đầu ra là `k_1 + ... + k_n`, có thể lớn hơn, bằng hoặc nhỏ hơn `n`.
- Gộp tất cả phần tử thành một giá trị cuối, bao gồm phần tử trung lập cho nguồn rỗng nếu hợp đồng cho phép.
- Gom theo khóa, cho `g` nhóm, với `0 <= g <= n` khi mỗi phần tử được gán đúng một khóa không null và có khóa bằng nhau được gộp theo hợp đồng.

### 1.1. Một bảng phân biệt nhanh

| Hình dạng | Ví dụ | Đầu vào giả định | Đầu ra |
|---|---|---|---|
| 1 → 1 | `map(x -> x * 2)` | `[2, 3, 4]` | `[4, 6, 8]` |
| 1 → 0..1 | `filter(x -> x % 2 == 0)` | `[2, 3, 4]` | `[2, 4]` |
| 1 → 0..N | `flatMap(x -> Stream.of(x, -x))` | `[2, 3]` | `[2, -2, 3, -3]` |
| N → 1 | `reduce(0, Integer::sum)` | `[2, 3, 4]` | `9` |
| N → 0..1 | `reduce(Integer::sum)` | `[]` hoặc `[2, 3]` | `Optional.empty()` hoặc `Optional[5]` |
| N → G nhóm | `groupingBy(key)` | `[A, B, A]` | `{A: [...], B: [...]}` |
| N → K khóa | `toMap(key, value, merge)` | `[A1, B1, A2]` | `{A: merged, B: ...}` |

**Chú ý:** `Stream` là nguồn/phép tính **lười**; bảng mô tả kết quả khi pipeline được **tiêu thụ** bằng terminal operation. Các cấu trúc trong bảng là ví dụ minh họa giá trị, không phải cam kết `toString` chính xác của mọi collection.

### 1.2. “Một–một” không có nghĩa mọi đầu ra đều khác nhau

Trong toán học, “hàm một–một” đôi khi nghĩa là **đơn ánh** (*injective*): hai input khác nhau phải cho output khác nhau. Trong bài này, “1 → 1” là **mỗi phần tử tạo một kết quả**, khác với tính đơn ánh.

```java
List<Integer> source = Arrays.asList(3, 4, 5);
List<Integer> mapped = source.stream()
        .map(x -> x % 2)
        .collect(Collectors.toList());
// mapped = [1, 0, 1] — ba input, ba output.
```

Hai input `3` và `5` cùng cho output `1`. `map` vẫn **1 → 1 về số lần xuất hiện**, dù hàm `x -> x % 2` **không đơn ánh**.

### 1.3. “Nhiều–một” khác “một output cho mỗi khóa”

Giả sử bốn dòng hàng có khóa `A, B, A, C`:

```text
4 dòng  --groupingBy(SKU)-->  3 nhóm {A, B, C}
4 dòng  --sum(all amounts)--> 1 tổng tiền
```

`groupingBy` là tổng hợp **nhiều dòng vào từng nhóm**, nhưng kết quả toàn cục là **một Map chứa nhiều nhóm**, chứ không đơn giản một số duy nhất. Cần ghi rõ phạm vi mỗi phép N → 1: **toàn collection**, **mỗi khóa** hay **mỗi cửa sổ thời gian**.

### 1.4. Thứ tự và duplicate là một phần cardinality

`List.of` chưa có trong Java 8; dùng `Arrays.asList` hoặc các constructor khác.

```java
List<String> input = Arrays.asList("A", "A", "B");

List<String> same = input.stream()
        .map(String::toLowerCase)
        .collect(Collectors.toList());
// ["a", "a", "b"]: vẫn ba lần xuất hiện.

List<String> unique = input.stream()
        .distinct()
        .collect(Collectors.toList());
// ["A", "B"]: chỉ hai giá trị phân biệt.
```

`distinct` không phải phép tổng hợp bằng cách cộng số lượng. Nó **loại những phần tử được coi là trùng theo `equals/hashCode`**. Nếu nghiệp vụ cần cả số lần xuất hiện, dùng aggregation có đếm, không đơn giản xóa duplicate.

## 2. Chữ ký kiểu cho biết hình dạng phép biến đổi

Hãy đọc các phép biến đổi như các hàm ở mức kiểu:

\[
f:A\rightarrow B
\]

\[
g:A\rightarrow \operatorname{List}(B)
\]

\[
r:\operatorname{List}(A)\rightarrow R
\]

Với `f` ta có thể áp dụng lên từng phần tử: `map(f)`. Với `g` ta có thể tạo List lồng List bằng `map(g)` hoặc tạo một luồng phẳng bằng `flatMap`. Với `r` ta cần **toàn bộ tập** hoặc một phép gộp tuần tự/collector để ra `R`.

### 2.1. Hình dạng 1 → 1

```text
List<A> = [a1, a2, a3]
             |   |   |
             f   f   f
             v   v   v
List<B> = [b1, b2, b3]
```

`Function<A,B>` trong Java mô tả hành vi đơn phần tử. Áp dụng `map` lên nguồn có ba phần tử sinh **ba output**, trừ khi terminal/đường chạy khác dừng sớm hoặc pipeline không cần đánh giá mapper.

### 2.2. Hình dạng 1 → nhiều

```text
Order O-01 --lines--> [A, B]
Order O-02 --lines--> [A, C]
Order O-03 --lines--> []

flatMap:
  [O-01, O-02, O-03] --> [A, B, A, C]
```

Mỗi Order là một phần tử cấp ngoài. Callback mở ra `Stream<Line>`; `flatMap` **nối các stream con thành một stream phẳng**. Không tạo thêm dòng cho đơn rỗng.

### 2.3. Hình dạng nhiều → một giá trị

```text
[1000, 2000, 1500, 1500]
        | cộng dồn
        v
       6000
```

Đó là một phép **fold/reduction**: bắt đầu từ giá trị đơn vị và kết hợp từng phần tử. Nếu phép gộp có tác dụng phụ hay không kết hợp được, tính đúng trong môi trường parallel có thể bị phá vỡ.

### 2.4. Hình dạng nhiều → một *theo khóa*

```text
[A:1000, B:2000, A:1500, C:1500]
                |
           group/merge
                |
                v
{A:2500, B:2000, C:1500}
```

Một Map có **ba entry** đại diện cho **ba nhóm SKU**. Nó cũng là **một object Map** ở mức Java, nhưng đừng vì vậy kết luận đã có một giá trị vô hướng tổng hợp. Khi báo cáo, cần phân biệt “số object trả về” với “số nhóm hay phần tử bên trong”.

## 3. Một–một với `map`: biến đổi từng phần tử nhưng giữ số lần xuất hiện

`map` thực thi một hàm `A → B` cho các phần tử được tiêu thụ:

```java
List<String> rawCodes = Arrays.asList(
        " ab-1 ", "xy-2", " ab-1 ");

List<String> normalized = rawCodes.stream()
        .map(String::trim)
        .map(x -> x.toUpperCase(Locale.ROOT))
        .collect(Collectors.toList());

// ["AB-1", "XY-2", "AB-1"].
```

Trong snippet Java 8 độc lập, cần import `java.util.List`, `Arrays`, `Locale` và `java.util.stream.Collectors`. Dù hai đầu vào cho cùng mã chuẩn hóa, List đầu ra vẫn có **ba phần tử**.

### 3.1. Vì sao dùng `map`?

- **Dữ liệu thay đổi kiểu/representation:** `String → Sku`, `Product → Card`.
- **Số lần xuất hiện được giữ:** một dòng source tương ứng một kết quả.
- **Luồng dữ liệu có thể hợp thành:** `map(trim).map(upper)` biểu diễn hai bước rõ ràng.
- **Dễ suy luận khi mapper pure:** cùng input cho cùng output, không làm thay đổi nguồn.

### 3.2. `map` không tự bỏ phần tử khi callback trả null

```java
List<String> values = Arrays.asList("a", "skip", "b");
List<String> mapped = values.stream()
        .map(x -> "skip".equals(x) ? null : x)
        .collect(Collectors.toList());
// mapped chứa ba phần tử, trong đó phần tử thứ hai null.
```

`map` biến mỗi giá trị thành **một giá trị**, kể cả khi đó là `null`. Nó không phải `filter`. Một số terminal operation hoặc API sau đó có thể không chấp nhận null; tốt hơn là dùng giá trị có kiểu (ví dụ `Optional`/`Result`) khi domain cần biểu diễn thiếu dữ liệu, hoặc lọc theo điều kiện rõ.

### 3.3. Bất biến giúp `map` không phá nguồn

```java
List<Integer> source = Arrays.asList(1, 2, 3);
List<Integer> doubled = source.stream()
        .map(x -> x * 2)
        .collect(Collectors.toList());
// source vẫn là [1,2,3], doubled là [2,4,6].
```

Với kiểu immutable `Integer` và pure mapper, không có việc sửa nguồn. Tuy vậy, **`map` không cấm mapper sửa một object mutable**: nếu callback thực hiện `p.setName(...)`, source object có thể thay đổi. Purity là **hợp đồng của callback và dữ liệu**, không phải thuộc tính tự động của toán tử `map`.

### 3.4. `map` có thể đổi kiểu

```java
List<String> codes = Arrays.asList("A", "BB", "CCC");
List<Integer> lengths = codes.stream()
        .map(String::length)
        .collect(Collectors.toList());
// [1, 2, 3].
```

`map` không yêu cầu kiểu output giống input; quan trọng là `Function<? super T,? extends R>` có một kết quả `R` cho mỗi phần tử thực sự được xử lý.

### 3.5. `map` có làm giảm số phần tử trong mọi trường hợp không?

Nếu pipeline tiêu thụ **toàn bộ nguồn hữu hạn** và không có bước lọc/giới hạn/short-circuit hay exception, `map` giữ đúng cardinality. Nhưng một chuỗi:

```java
long count = source.stream().map(expensiveMapper).count();
```

**không bảo đảm mapper được gọi đúng `n` lần** trên mọi JDK/nguồn; khi nguồn có kích thước đã biết, một số triển khai Stream có thể tối ưu `count` mà bỏ qua evaluation mapper vì output cardinality không đổi. Vì vậy đừng viết audit/logging bắt buộc trong mapper rồi dựa vào số lần được gọi.

### 3.6. Một–một không hứa giữ thứ tự khi tùy tiện đổi cơ chế thực thi

Với ordered source `List` và Stream tuần tự, `collect(toList())` phản ánh encounter order. Khi dùng parallel Stream, callback có thể **chạy trên nhiều worker theo thứ tự khác**, dù kết quả thu gom vào ordered List vẫn có thể giữ encounter order theo hợp đồng. Đừng dùng thứ tự log ở mapper để kết luận về thứ tự danh sách kết quả.

## 4. Một–không hoặc một: `filter` là phép biến đổi 1 → 0..1

`filter` giữ phần tử nếu predicate trả true, nếu không thì **bỏ**. Nó không tạo kiểu mới:

```java
List<Integer> source = Arrays.asList(2, 3, 4, 5);
List<Integer> even = source.stream()
        .filter(n -> n % 2 == 0)
        .collect(Collectors.toList());
// [2, 4].
```

Với mỗi phần tử nguồn, cardinality output là **0 hoặc 1**. Với `n` phần tử, tổng output nằm trong khoảng `0..n`.

### 4.1. `filter` và `map` trả khác hình dạng

| Tiêu chí | `filter(predicate)` | `map(mapper)` |
|---|---|---|
| Callback | `T → boolean` | `T → R` |
| Quyết định | Giữ hay bỏ `T` | Biến `T` thành `R` |
| Output cho một input | 0 hoặc 1 phần tử `T` | Một phần tử `R` |
| Kiểu phần tử | Giữ `T` | Có thể đổi `T` sang `R` |
| Tổng cardinality | Không vượt `n` | Bằng `n` nếu tiêu thụ hết, không có lỗi |

### 4.2. `filter` là một trường hợp đặc biệt của `flatMap`

Về giá trị, có thể biểu diễn:

```java
List<Integer> even = source.stream()
        .flatMap(n -> n % 2 == 0
                ? Stream.of(n)
                : Stream.<Integer>empty())
        .collect(Collectors.toList());
```

Nhưng `filter` truyền đạt **ý định lựa chọn** rõ hơn, tránh tạo một stream con mỗi input. Không cần thay `filter` bằng `flatMap` nếu chỉ cần giữ/bỏ cùng một phần tử.

### 4.3. Predicate có thể không pure

```java
AtomicInteger checks = new AtomicInteger();
source.stream().filter(n -> {
    checks.incrementAndGet();
    return n > 0;
});
```

Đây mới chỉ **tạo pipeline lười**, chưa có terminal operation. Không thể suy rằng bộ đếm đã tăng. Ngay cả khi có terminal operation, API Stream có thể short-circuit, tối ưu hoặc xử lý song song; một predicate có side effect khiến việc tái cấu trúc khó dự đoán.

### 4.4. Số lượng bị loại không nhất thiết là số lỗi

Một `OrderLine` hợp lệ nhưng không đáp ứng chính sách hiển thị vẫn có thể bị lọc. Còn dữ liệu thiếu SKU hoặc số lượng âm nên được xử lý theo **validation error**, không nên im lặng loại rồi coi nó là một dòng hợp lệ “không được chọn”. Cần phân biệt **lựa chọn nghiệp vụ** và **dữ liệu hỏng**.

## 5. Một–nhiều với `flatMap`: mở cấu trúc lồng nhau

Giả sử mỗi đơn hàng có nhiều dòng:

```text
orders = [
  Order("O-01", [A, B]),
  Order("O-02", [A, C]),
  Order("O-03", [])
]
```

Nếu dùng `map`:

```java
List<List<Line>> nested = orders.stream()
        .map(Order::lines)
        .collect(Collectors.toList());
```

Kết quả có **3 List con** (một List cho mỗi Order), trong đó độ dài là `2, 2, 0`. Kiểu `List<List<Line>>` diễn đạt **cấu trúc lồng**, không phải một danh sách bốn dòng.

Nếu muốn xử lý mọi dòng:

```java
List<Line> flattened = orders.stream()
        .flatMap(order -> order.lines().stream())
        .collect(Collectors.toList());
```

Kết quả là `List<Line>` với **4 dòng**, theo thứ tự `A,B,A,C` trên nguồn List tuần tự trong ví dụ.

### 5.1. `map` rồi flatten so với `flatMap`

```text
map:
  [O1, O2, O3] -> [[A,B], [A,C], []]

flatMap:
  [O1, O2, O3] -> [A,B,A,C]
```

`flatMap` về ý tưởng tương ứng với **`map` tạo container con rồi nối nội dung**, nhưng API thực tế sử dụng callback trả `Stream<R>` để cung cấp các phần tử.

### 5.2. Độ dài output phụ thuộc từng phần tử

Nếu Order `i` có `k_i` dòng, tổng số dòng sau flatten:

\[
N_{\text{lines}}=\sum_{i=1}^{m} k_i,
\]

với `m` là số đơn. Một Order không có dòng đóng góp **0**; một Order có 20 dòng đóng góp **20**. **Không thể suy số dòng từ số đơn** nếu chưa biết phân bố `k_i`.

### 5.3. `flatMap` không tự tạo dữ liệu mới

```java
orders.stream()
        .flatMap(order -> order.lines().stream())
```

Chỉ **mở danh sách dòng** đã có. Nếu muốn chuyển từng dòng thành một **Contribution** mang `orderId` và doanh thu, callback có thể lồng một `map`:

```java
orders.stream()
        .flatMap(order -> order.lines().stream()
                .map(line -> Contribution.from(order.id(), line)))
```

`Contribution` được định nghĩa đầy đủ ở chương trình phần 11. Việc tạo object mới ở inner `map` là **1 → 1 với mỗi Line**, còn outer `flatMap` là **1 Order → nhiều Contribution**.

### 5.4. Vì sao phải giữ ngữ cảnh của Order khi flatten?

Sau:

```java
orders.stream().flatMap(order -> order.lines().stream())
```

nếu `Line` chỉ chứa SKU/số lượng/đơn giá, dữ liệu **không còn biết nó thuộc Order nào**. Nếu cần audit, truy ngược hay nhóm theo đơn, hãy mang `orderId` vào `Contribution` trước khi flatten, hoặc giữ một cấu trúc cặp `(OrderId,Line)` có nghĩa.

### 5.5. Một–nhiều có thể tạo tập con rỗng

```java
Stream<String> tokens = Stream.of("", "A B", "C")
        .flatMap(s -> s.isEmpty()
                ? Stream.<String>empty()
                : Arrays.stream(s.split(" ")));
```

Input rỗng tạo **0 token**, `"A B"` tạo **2 token**, `"C"` tạo **1 token**. Đó là biến đổi **0..N** chứ không phải “luôn tăng số phần tử”.

### 5.6. Không nhầm một–nhiều với tích Descartes

Nếu mỗi khách hàng có danh sách đơn thực tế của họ, flatten là quan hệ **một khách hàng → những đơn thuộc họ**. Nhưng nếu lấy mọi khách hàng ghép với mọi sản phẩm:

```java
customers.stream()
        .flatMap(customer -> products.stream()
                .map(product -> new Pair<>(customer, product)))
```

đó là **tích Descartes** với tối đa `|customers| × |products|` cặp. `Pair` chỉ là kiểu minh họa chưa định nghĩa ở đây. Tích Descartes có thể làm bùng nổ cardinality và bộ nhớ; cần phân biệt với quan hệ một–nhiều có ràng buộc.

### 5.7. `flatMap` không đồng nghĩa bất đồng bộ

`Stream.flatMap` là toán tử biến đổi của pipeline; khi terminal operation tiêu thụ **Stream tuần tự**, callback có thể chạy trên chính thread caller. Không cần tạo executor. “Mở nhiều phần tử” nói về **hình dạng dữ liệu**, không nói về **scheduling**.

## 6. Nhiều–một với `reduce`: gộp thành một giá trị

Với một danh sách số:

```java
List<Integer> numbers = Arrays.asList(2, 3, 4);
int sum = numbers.stream()
        .reduce(0, Integer::sum);
// sum = 9.
```

Đầu vào **3 phần tử**, output là **một số**. `0` là **phần tử đơn vị** cho phép cộng: `0+x=x` và `x+0=x`.

### 6.1. Công thức fold

Với phép kết hợp `⊕` và phần tử đơn vị `e`:

\[
\operatorname{fold}([a_1,\ldots,a_n])
=e\oplus a_1\oplus\cdots\oplus a_n.
\]

Trên danh sách rỗng, kết quả là `e`. Đối với phép cộng nguyên, `e=0`; đối với phép nhân, `e=1`; đối với nối danh sách, `e=[]`.

### 6.2. Không có identity thì kết quả có thể vắng

```java
Optional<Integer> maximum = numbers.stream()
        .reduce(Integer::max);

Optional<Integer> none = Stream.<Integer>empty()
        .reduce(Integer::max);
```

Kết quả là `Optional<Integer>`: **có thể có một giá trị**, hoặc **không có** khi nguồn rỗng. `max` trên nguồn rỗng không tự có “giá trị lớn nhất” thuộc miền nếu chưa chọn một giá trị đặc biệt phù hợp.

### 6.3. Nhiều–một có thể giữ kiểu đầu vào hoặc đổi kiểu

- `Stream<Integer>.reduce(0, Integer::sum)` trả `Integer`.
- `Stream<OrderLine>.collect(someCollector)` có thể trả `Report` hoặc `Map<K,V>`.
- `mapToLong(...).reduce(0L, Math::addExact)` trả `long`.

Mục đích N → 1 không có nghĩa mọi phép gộp đều là `Stream.reduce` overload hai tham số; một số tổng hợp có **stateful collector** là cách biểu đạt rõ/hiệu quả hơn.

### 6.4. Dùng phép cộng chính xác cho tiền

```java
long revenueCents = contributions.stream()
        .mapToLong(Contribution::lineTotalCents)
        .reduce(0L, Math::addExact);
```

`Contribution` là value object ở phần 11. `Math.addExact` phát hiện tràn `long`, khác với `LongStream.sum()` vốn dùng cộng kiểu `long` thông thường (có thể tràn âm thầm theo semantics Java). **Không dùng `double` chỉ vì thuận tiện** khi nghiệp vụ cần số tiền chính xác theo đơn vị nhỏ nhất.

### 6.5. Tổng số dòng khác tổng số lượng

```java
long lineCount = contributions.stream().count();

long unitsSold = contributions.stream()
        .mapToLong(Contribution::quantity)
        .reduce(0L, Math::addExact);
```

Với bốn dòng có số lượng `2,1,3,2`, `lineCount=4` nhưng `unitsSold=8`. Cùng là phép N → 1 nhưng **đơn vị đo khác nhau**. Tên biến và hàm tổng hợp phải phân biệt **dòng**, **đơn vị hàng** và **tiền**.

### 6.6. Tổng hợp theo boolean

```java
boolean allPositive = numbers.stream()
        .allMatch(n -> n > 0);

boolean anyEven = numbers.stream()
        .anyMatch(n -> n % 2 == 0);
```

Cả hai cho **một boolean**, nhưng là các phép **short-circuit**: có thể không gọi predicate cho mọi phần tử. Với Stream rỗng, `allMatch` trả true và `anyMatch` trả false theo quy ước lượng từ logic. Đừng dùng predicate có side effect như một cách “duyệt chắc chắn toàn bộ dữ liệu”.

## 7. Nhiều–một *theo khóa*: `groupingBy` và `toMap` có merge

Tập dữ liệu có khóa nghiệp vụ thường cần **mỗi khóa một kết quả tổng hợp**, không phải tổng toàn nguồn.

```text
Contributions:
  A / amount=1000
  B / amount=2000
  A / amount=1500
  C / amount=1500

Kết quả:
  A -> 2500
  B -> 2000
  C -> 1500
```

### 7.1. `groupingBy`: giữ các thành viên của nhóm

```java
Map<String, List<Contribution>> groups =
        contributions.stream().collect(
                Collectors.groupingBy(Contribution::sku));
```

Đây là **N → Map<K,List<V>>**. `groups.get("A")` chứa **hai Contribution**; dữ liệu chi tiết chưa bị gộp thành một số. Nếu mục tiêu chỉ là tổng tiền theo SKU, giữ toàn bộ List nhóm có thể dùng nhiều bộ nhớ hơn cần thiết.

### 7.2. `groupingBy` với downstream collector

```java
Map<String, Long> lineCounts =
        contributions.stream().collect(
                Collectors.groupingBy(
                        Contribution::sku,
                        Collectors.counting()));
```

Mỗi SKU có **một giá trị count**. Với ví dụ, `A=2`, `B=1`, `C=1`. Đây là một phép N → 1 **trong từng nhóm**.

### 7.3. `toMap` có merge: gộp trực tiếp theo khóa

```java
Map<String, Long> revenues = contributions.stream()
        .collect(Collectors.toMap(
                Contribution::sku,
                Contribution::lineTotalCents,
                Math::addExact));
```

Mỗi Contribution tạo cặp `(sku,amount)`. Nếu SKU xuất hiện nhiều lần, hàm merge **cộng số tiền** thành một giá trị mỗi khóa. Với input đã được chuẩn hóa SKU, kết quả có cùng tổng doanh thu theo SKU.

### 7.4. Nếu không có merge function?

```java
Map<String, Long> broken = contributions.stream()
        .collect(Collectors.toMap(
                Contribution::sku,
                Contribution::lineTotalCents));
```

Vì `A` có hai dòng, overload `toMap(keyMapper,valueMapper)` sẽ **ném `IllegalStateException` khi khóa trùng**. Tên API “toMap” không tự quyết định giữ bản đầu, bản cuối hay cộng. Chính sách duplicate phải được quy định **trước khi viết collector**.

### 7.5. “Giữ dòng đầu” khác “tổng hợp”

```java
Map<String, Long> firstValue = contributions.stream()
        .collect(Collectors.toMap(
                Contribution::sku,
                Contribution::lineTotalCents,
                (first, later) -> first));
```

Đoạn này **không tổng hợp doanh thu**; nó bỏ tiền các dòng trùng khóa. Nếu nghiệp vụ cần mỗi SKU một dòng nhưng có nhiều giao dịch, giữ bản đầu là sai trừ khi yêu cầu thật sự là “lấy giá trị đầu tiên”.

### 7.6. Khóa trùng phụ thuộc equality/comparator

Với `HashMap`, hai khóa được coi trùng theo `equals`/`hashCode`; với `TreeMap`, tính tương đương khóa theo **comparator**. Nếu SKU phân biệt/chung chữ hoa tùy chính sách, hai mã `"ab-1"` và `"AB-1"` có thể bị xem khác hoặc cùng theo representation/comparator.

**Chuẩn hóa khóa tại ranh giới tạo dữ liệu** hoặc dùng một kiểu `Sku` có equality đúng hợp đồng. Không để mỗi collector tự đoán chính sách chuẩn hóa.

### 7.7. `groupingBy` không xác nhận thứ tự Map mặc định

Overload mặc định của `groupingBy` không hứa một loại Map cụ thể. Nếu muốn thứ tự khóa tăng dần để báo cáo ổn định:

```java
Map<String, Long> counts = contributions.stream()
        .collect(Collectors.groupingBy(
                Contribution::sku,
                TreeMap::new,
                Collectors.counting()));
```

Tương tự, overload bốn tham số của `toMap` có thể dùng `TreeMap::new` hoặc `LinkedHashMap::new` tùy **thứ tự nghiệp vụ cần bảo đảm**. Đừng dùng thứ tự duyệt ngẫu nhiên của HashMap làm tiêu chí báo cáo.

## 8. Phối hợp ba hình dạng trong một pipeline

Một pipeline thực tế thường chứa **nhiều hình dạng biến đổi nối tiếp nhau**. Giả sử có ba đơn hàng, tổng cộng bốn dòng, ba SKU:

```text
Collection<Order>
     |
     | 1 → 0..N: flatMap(Order::lines)
     v
Collection<Line>                 (4 dòng)
     |
     | 1 → 1: map(Line → Contribution)
     v
Collection<Contribution>         (4 đóng góp)
     |
     +-----------------------------+
     |                             |
     | N → 1: reduce(amount)        | N → G: group/merge by SKU
     v                             v
Revenue = 6000                  Map<Sku,ProductTotal>
                                A, B, C (3 nhóm)
```

Việc đọc được **kiểu dữ liệu tại mỗi giai đoạn** rất quan trọng: lúc nào ta có Order, lúc nào có Line, lúc nào chỉ còn tổng hợp? Một lỗi hay gặp là flatten quá sớm làm mất mã đơn, hoặc reduce quá sớm làm mất khả năng nhóm theo SKU.

### 8.1. Chú ý thứ tự: lọc trước hoặc sau flatten không phải lúc nào tương đương

```java
// Lọc toàn bộ đơn trước khi mở dòng.
orders.stream()
        .filter(Order::approved)
        .flatMap(order -> order.lines().stream());

// Mở tất cả dòng rồi lọc theo thuộc tính của từng Line.
orders.stream()
        .flatMap(order -> order.lines().stream())
        .filter(Line::eligible);
```

`approved` và `eligible` chỉ là ví dụ API giả định. Hai pipeline nói đến **hai quy tắc khác nhau**: chọn đơn đủ điều kiện rồi lấy mọi dòng, hoặc lấy tất cả dòng rồi chọn dòng đủ điều kiện. Chỉ được đổi thứ tự nếu đặc tả cho phép và điều kiện có thể được diễn đạt tương đương sau flatten.

### 8.2. Giữ provenance khi cần gộp theo nhiều chiều

Nếu Contribution chỉ có `sku` và số tiền, sau flatten ta **không thể** xây báo cáo theo Order ID một cách tin cậy. Một model có:

```text
Contribution(orderId, sku, quantity, amountCents)
```

cho phép gộp:

- Toàn bộ: `sum(amountCents)`.
- Theo SKU: `groupBy(sku)`.
- Theo Order ID: `groupBy(orderId)`.
- Theo cặp `(orderId, sku)`: `groupBy(compositeKey)`.

Không nên mang hàng chục trường chỉ “để phòng hờ”, nhưng cần giữ **những khóa phân tích mà use case yêu cầu** trước khi aggregation làm mất chi tiết.

### 8.3. Tổng đầu ra của phép hợp thành

Cho `m` đơn, mỗi đơn `i` có `k_i` dòng. Sau flatten có:

\[
L=\sum_{i=1}^{m} k_i.
\]

Sau `map` thành Contribution, số lần xuất hiện vẫn `L`. Sau `filter` còn `F` với `0\le F\le L`. Sau gộp theo SKU còn `G` nhóm với `0\le G\le F` nếu mỗi dòng có đúng một khóa, các khóa có thể so sánh hợp lệ, không xảy ra lỗi và mọi dòng được gán một nhóm.

Nếu nhiều dòng có cùng SKU, **`G` không phản ánh tổng số đơn vị hàng**. Phải tính tổng quantity riêng.

### 8.4. Pipeline không nhất thiết chỉ có một terminal operation

Nếu vừa cần **tổng doanh thu**, vừa cần **bảng theo SKU**, có thể:

1. Vật hóa danh sách Contribution (một lần flatten/map).
2. Tạo hai aggregation độc lập từ danh sách ổn định.
3. Hoặc viết một collector tổng hợp cả hai trong một lượt duyệt với accumulator có ownership đúng.

Lựa chọn thứ nhất thường **dễ kiểm thử, minh bạch** hơn cho bài học; lựa chọn thứ ba có thể tối ưu memory/passes khi dataset rất lớn, nhưng đòi hỏi collector kết hợp đúng và chính sách lỗi rõ.

## 9. Các trường hợp 0..1, thiếu dữ liệu và lỗi

Không phải mọi phép biến đổi đều 1 → 1 hoặc 1 → nhiều. Thực tế còn có **một → không hoặc một kết quả**, thường được biểu diễn bằng `Optional<T>`:

```java
static Optional<Integer> parseNonNegative(String raw) {
    if (raw == null) return Optional.empty();
    try {
        int value = Integer.parseInt(raw.trim());
        return value >= 0
                ? Optional.of(value)
                : Optional.empty();
    } catch (NumberFormatException invalid) {
        return Optional.empty();
    }
}
```

Hàm này chọn chính sách “không có giá trị khi không thể parse hoặc giá trị âm”. **Chính sách ấy chỉ phù hợp nếu caller thật sự không cần biết lý do**. Với dữ liệu nhập nghiệp vụ, nên cân nhắc `Result<Value,Error>` hoặc mô hình validation để phân biệt lỗi cú pháp, sai miền và thiếu giá trị.

### 9.1. `map` trên Optional khác `flatMap` trên Optional

```java
Optional<Integer> a = Optional.of(5);

Optional<Integer> doubled = a.map(n -> n * 2);
// Optional[10].

Optional<Optional<Integer>> nested =
        a.map(n -> Optional.of(n * 2));

Optional<Integer> flattened =
        a.flatMap(n -> Optional.of(n * 2));
```

`Optional.map` giữ một **ngữ cảnh có/không**, còn `Optional.flatMap` nhận callback đã trả Optional rồi **hợp nhất một lớp ngữ cảnh**. Đây là một dạng ý tưởng **1 → 0..1**, không phải `Stream.flatMap` trả hàng chục phần tử.

### 9.2. Khi có List các Optional

```java
List<Optional<Integer>> parsed = Arrays.asList(
        Optional.of(2),
        Optional.empty(),
        Optional.of(5));

List<Integer> values = parsed.stream()
        .filter(Optional::isPresent)
        .map(Optional::get)
        .collect(Collectors.toList());
// [2, 5].
```

Java 8 chưa có `Optional.stream()`; method đó được bổ sung từ **Java 9**. Với Java 8, có thể dùng cách `filter(isPresent).map(get)` trong pipeline này, hoặc:

```java
List<Integer> values = parsed.stream()
        .flatMap(option -> option.isPresent()
                ? Stream.of(option.get())
                : Stream.<Integer>empty())
        .collect(Collectors.toList());
```

Chỉ gọi `get()` sau khi đã kiểm tra `isPresent()` để tránh `NoSuchElementException`.

### 9.3. `Optional.empty` không phải exception hay “dòng bị từ chối”

Một giá trị Optional rỗng có thể đại diện cho:

- Không tồn tại bản ghi theo yêu cầu.
- Một trường tùy chọn chưa được cung cấp.
- Kết quả có thể có nhưng không bắt buộc.

Nó **không tự chứa nguyên nhân**; không nên biến timeout database thành empty rồi làm báo cáo thiếu dòng mà không có cảnh báo.

### 9.4. `map` + `filter` có thể khác `flatMap` về loại lỗi

```java
List<Integer> values = rawStrings.stream()
        .map(raw -> parseNonNegative(raw))
        .filter(Optional::isPresent)
        .map(Optional::get)
        .collect(Collectors.toList());
```

Pipeline chọn **bỏ giá trị không parse được** theo hợp đồng của helper `parseNonNegative` ở trên. Nếu báo cáo yêu cầu liệt kê tất cả lỗi, phải thiết kế luồng **tích lũy lỗi riêng** thay vì lọc hết giá trị empty.

## 10. Bài toán xuyên suốt: đơn hàng, dòng hàng và báo cáo SKU

Giả sử hệ thống nhận một **List đơn hàng** đã được tải và chụp ổn định. Mỗi Order có:

- `id`: mã đơn.
- `lines`: List các dòng hàng (có thể rỗng).

Mỗi Line có:

- `sku`: mã hàng, chuẩn hóa chữ hoa và khoảng trắng ASCII theo chính sách của ví dụ.
- `quantity`: số lượng nguyên **dương**.
- `unitPriceCents`: đơn giá **không âm** ở đơn vị cent.

Mỗi Contribution có:

```text
orderId
sku
quantity
lineTotalCents = quantity * unitPriceCents
```

Báo cáo cần trả:

1. **Danh sách Contribution** theo thứ tự Order/Line để giữ chi tiết nguồn.
2. **Map theo SKU** với mỗi SKU một tổng lượng hàng và tổng doanh thu.
3. **Số lần xuất hiện của mỗi SKU** trong các dòng hàng.
4. **Tổng doanh thu** trên tất cả Contribution.
5. **Tổng số đơn vị hàng** trên tất cả Contribution.

### 10.1. Dữ liệu đầu vào mẫu

| Order | Dòng | SKU | Quantity | Unit price (cent) | Line total (cent) |
|---|---:|---|---:|---:|---:|
| O-01 | 1 | A | 2 | 500 | 1.000 |
| O-01 | 2 | B | 1 | 2.000 | 2.000 |
| O-02 | 1 | A | 3 | 500 | 1.500 |
| O-02 | 2 | C | 2 | 750 | 1.500 |
| O-03 | — | — | — | — | 0 dòng |

### 10.2. Kết quả mong đợi

| Chỉ số | Giá trị | Giải thích |
|---|---:|---|
| Số Order | 3 | O-01, O-02, O-03 |
| Số Contribution | 4 | 2 + 2 + 0 dòng |
| Số SKU khác nhau | 3 | A, B, C |
| Tổng quantity | 8 | 2 + 1 + 3 + 2 |
| Tổng doanh thu (cent) | 6.000 | 1.000 + 2.000 + 1.500 + 1.500 |

Với nhóm:

| SKU | Số dòng | Tổng quantity | Tổng tiền (cent) |
|---|---:|---:|---:|
| A | 2 | 5 | 2.500 |
| B | 1 | 1 | 2.000 |
| C | 1 | 2 | 1.500 |

**Quy ước rõ:** số **dòng** khác số **đơn**, số **SKU** khác số **đơn vị hàng**. Bảng này là expected độc lập để kiểm tra implementation.

### 10.3. Pipeline mong muốn

```text
orders (3)             -- N phần tử Order
  |
  | flatMap
  v
contributions (4)      -- một Order có 0..n dòng
  |
  +---- sum(amount) --> revenue = 6000
  |
  +---- sum(quantity) -> units = 8
  |
  +---- groupBy(sku) --> 3 nhóm
  |
  +---- merge totals --> A / B / C
```

`Order` không tự trở thành một SKU; `Line` không tự trở thành tổng doanh thu; và `ProductTotal` không còn đại diện cho một giao dịch cụ thể. **Kiểu dữ liệu ở mỗi giai đoạn phản ánh ý nghĩa mà phép biến đổi đã giữ hoặc làm mất.**

## 11. Chương trình Java 8 độc lập: từ Order đến báo cáo tổng hợp

Lưu toàn bộ mã sau trong **`CollectionCardinalityDemo.java`**. Chương trình gồm các value object không có setter, copy List ở boundary, chuẩn hóa SKU, tính tiền bằng `long` với kiểm tra overflow, và thực hiện ba nhóm phép biến đổi trên cùng nguồn.

Các test trong `main` kiểm tra **kết quả tính tay** trước khi thử các hành vi biên. Không cần thư viện ngoài JDK 8.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class CollectionCardinalityDemo {
    private CollectionCardinalityDemo() {}

    // Đơn vị nhỏ nhất là cent, không dùng double.
    static final class Line {
        private final String sku;
        private final int quantity;
        private final long unitPriceCents;

        Line(String rawSku, int quantity, long unitPriceCents) {
            String canonical = Objects.requireNonNull(
                    rawSku, "sku").trim()
                    .toUpperCase(Locale.ROOT);

            if (!canonical.matches("[A-Z0-9-]+")
                    || quantity <= 0
                    || unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid order line");
            }
            this.sku = canonical;
            this.quantity = quantity;
            this.unitPriceCents = unitPriceCents;
        }

        String sku() { return sku; }
        int quantity() { return quantity; }
        long unitPriceCents() { return unitPriceCents; }
    }

    static final class Order {
        private final String id;
        private final List<Line> lines;

        Order(String rawId, List<Line> source) {
            this.id = Objects.requireNonNull(
                    rawId, "id").trim();
            if (id.isEmpty()) {
                throw new IllegalArgumentException(
                        "Order id must not be blank");
            }

            List<Line> copy = new ArrayList<>(
                    Objects.requireNonNull(source, "lines"));
            for (Line line : copy) {
                Objects.requireNonNull(line, "line");
            }
            // Copy cấu trúc, Line là immutable value.
            this.lines = Collections.unmodifiableList(copy);
        }

        String id() { return id; }
        List<Line> lines() { return lines; }
    }

    // Một dòng đã mang ngữ cảnh Order và tổng tiền.
    static final class Contribution {
        private final String orderId;
        private final String sku;
        private final long quantity;
        private final long lineTotalCents;

        private Contribution(
                String orderId, String sku,
                long quantity, long lineTotalCents
        ) {
            this.orderId = Objects.requireNonNull(
                    orderId, "orderId");
            this.sku = Objects.requireNonNull(sku, "sku");
            if (quantity <= 0L || lineTotalCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid contribution");
            }
            this.quantity = quantity;
            this.lineTotalCents = lineTotalCents;
        }

        static Contribution from(Order order, Line line) {
            Objects.requireNonNull(order, "order");
            Objects.requireNonNull(line, "line");
            long amount = Math.multiplyExact(
                    (long) line.quantity(),
                    line.unitPriceCents());
            return new Contribution(
                    order.id(), line.sku(),
                    line.quantity(), amount);
        }

        String orderId() { return orderId; }
        String sku() { return sku; }
        long quantity() { return quantity; }
        long lineTotalCents() { return lineTotalCents; }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Contribution)) return false;
            Contribution that = (Contribution) other;
            return quantity == that.quantity
                    && lineTotalCents == that.lineTotalCents
                    && orderId.equals(that.orderId)
                    && sku.equals(that.sku);
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                    orderId, sku, quantity, lineTotalCents);
        }

        @Override
        public String toString() {
            return orderId + "/" + sku
                    + " qty=" + quantity
                    + " cents=" + lineTotalCents;
        }
    }

    // Một giá trị tổng hợp cho mỗi SKU.
    static final class ProductTotal {
        private final String sku;
        private final long units;
        private final long amountCents;

        private ProductTotal(
                String sku, long units, long amountCents
        ) {
            this.sku = Objects.requireNonNull(sku, "sku");
            if (units < 0L || amountCents < 0L) {
                throw new IllegalArgumentException(
                        "Negative aggregate");
            }
            this.units = units;
            this.amountCents = amountCents;
        }

        static ProductTotal from(Contribution contribution) {
            Objects.requireNonNull(
                    contribution, "contribution");
            return new ProductTotal(
                    contribution.sku(),
                    contribution.quantity(),
                    contribution.lineTotalCents());
        }

        static ProductTotal combine(
                ProductTotal first, ProductTotal second
        ) {
            Objects.requireNonNull(first, "first");
            Objects.requireNonNull(second, "second");
            if (!first.sku.equals(second.sku)) {
                throw new IllegalArgumentException(
                        "Cannot merge different SKU");
            }
            return new ProductTotal(
                    first.sku,
                    Math.addExact(first.units, second.units),
                    Math.addExact(
                            first.amountCents,
                            second.amountCents));
        }

        String sku() { return sku; }
        long units() { return units; }
        long amountCents() { return amountCents; }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof ProductTotal)) return false;
            ProductTotal that = (ProductTotal) other;
            return units == that.units
                    && amountCents == that.amountCents
                    && sku.equals(that.sku);
        }

        @Override
        public int hashCode() {
            return Objects.hash(sku, units, amountCents);
        }

        @Override
        public String toString() {
            return sku + "(units=" + units
                    + ", cents=" + amountCents + ")";
        }
    }

    // Snapshot kết quả; List/Map không cho sửa qua API.
    static final class Report {
        private final List<Contribution> contributions;
        private final Map<String, ProductTotal> totalsBySku;
        private final Map<String, Long> lineCountsBySku;
        private final long revenueCents;
        private final long totalUnits;

        Report(
                List<Contribution> contributions,
                Map<String, ProductTotal> totalsBySku,
                Map<String, Long> lineCountsBySku,
                long revenueCents,
                long totalUnits
        ) {
            this.contributions =
                    Collections.unmodifiableList(
                            new ArrayList<>(contributions));
            this.totalsBySku =
                    Collections.unmodifiableMap(
                            new TreeMap<>(totalsBySku));
            this.lineCountsBySku =
                    Collections.unmodifiableMap(
                            new TreeMap<>(lineCountsBySku));
            this.revenueCents = revenueCents;
            this.totalUnits = totalUnits;
        }

        List<Contribution> contributions() {
            return contributions;
        }

        Map<String, ProductTotal> totalsBySku() {
            return totalsBySku;
        }

        Map<String, Long> lineCountsBySku() {
            return lineCountsBySku;
        }

        long revenueCents() { return revenueCents; }
        long totalUnits() { return totalUnits; }
    }

    // Thực hiện ba nhóm phép biến đổi và thu gom.
    static Report buildReport(List<Order> source) {
        Objects.requireNonNull(source, "orders");

        // Snapshot List ở boundary; mỗi Order tự bảo vệ
        // List dòng hàng, mỗi Line là immutable value.
        List<Order> orders = new ArrayList<>(source);
        for (Order order : orders) {
            Objects.requireNonNull(order, "order");
        }

        // 1 → 0..N: mỗi Order mở ra các Line của nó.
        // 1 → 1: mỗi Line được gắn orderId và tính amount.
        List<Contribution> contributions = orders.stream()
                .flatMap(order -> order.lines().stream()
                        .map(line -> Contribution.from(
                                order, line)))
                .collect(Collectors.toList());

        // N → một ProductTotal theo mỗi SKU, merge có nghĩa.
        Map<String, ProductTotal> totalsBySku =
                contributions.stream().collect(
                        Collectors.toMap(
                                Contribution::sku,
                                ProductTotal::from,
                                ProductTotal::combine,
                                TreeMap::new));

        // N → một count theo mỗi SKU, không cộng quantity.
        Map<String, Long> lineCountsBySku =
                contributions.stream().collect(
                        Collectors.groupingBy(
                                Contribution::sku,
                                TreeMap::new,
                                Collectors.counting()));

        // N → 1 trên toàn bộ danh sách.
        long revenue = contributions.stream()
                .mapToLong(Contribution::lineTotalCents)
                .reduce(0L, Math::addExact);

        long units = contributions.stream()
                .mapToLong(Contribution::quantity)
                .reduce(0L, Math::addExact);

        return new Report(
                contributions, totalsBySku,
                lineCountsBySku, revenue, units);
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void checkEquals(
            long expected, long actual, String label
    ) {
        if (expected != actual) {
            throw new AssertionError(label
                    + ": expected=" + expected
                    + ", actual=" + actual);
        }
    }

    public static void main(String[] args) {
        List<Order> orders = new ArrayList<>(Arrays.asList(
                new Order("O-01", Arrays.asList(
                        new Line(" a ", 2, 500L),
                        new Line("B", 1, 2_000L))),
                new Order("O-02", Arrays.asList(
                        new Line("A", 3, 500L),
                        new Line("C", 2, 750L))),
                new Order("O-03", Collections.<Line>emptyList())
        ));

        // Một–một: ba Order tạo ba ID.
        List<String> orderIds = orders.stream()
                .map(Order::id)
                .collect(Collectors.toList());
        check(orderIds.equals(
                Arrays.asList("O-01", "O-02", "O-03")),
                "1:1 order ids");

        // map(Order::lines) giữ ba List con.
        List<List<Line>> nested = orders.stream()
                .map(Order::lines)
                .collect(Collectors.toList());
        checkEquals(3L, nested.size(), "Nested outer size");
        checkEquals(2L, nested.get(0).size(), "First order");
        checkEquals(2L, nested.get(1).size(), "Second order");
        checkEquals(0L, nested.get(2).size(), "Empty order");

        // filter: mỗi Order cho ra 0 hoặc 1 Order.
        long nonEmptyOrders = orders.stream()
                .filter(order -> !order.lines().isEmpty())
                .count();
        checkEquals(2L, nonEmptyOrders, "Filter 0..1");

        Report report = buildReport(orders);
        checkEquals(4L, report.contributions().size(),
                "Flattened contribution count");
        checkEquals(3L, report.totalsBySku().size(),
                "Distinct SKU groups");
        checkEquals(8L, report.totalUnits(),
                "Sum of quantities");
        checkEquals(6_000L, report.revenueCents(),
                "Revenue in cents");

        ProductTotal a = report.totalsBySku().get("A");
        ProductTotal b = report.totalsBySku().get("B");
        ProductTotal c = report.totalsBySku().get("C");
        checkEquals(5L, a.units(), "SKU A units");
        checkEquals(2_500L, a.amountCents(), "SKU A revenue");
        checkEquals(1L, b.units(), "SKU B units");
        checkEquals(2_000L, b.amountCents(), "SKU B revenue");
        checkEquals(2L, c.units(), "SKU C units");
        checkEquals(1_500L, c.amountCents(), "SKU C revenue");

        checkEquals(2L, report.lineCountsBySku().get("A"),
                "SKU A appears on two lines");
        checkEquals(1L, report.lineCountsBySku().get("B"),
                "SKU B appears on one line");
        checkEquals(1L, report.lineCountsBySku().get("C"),
                "SKU C appears on one line");

        // Toàn bộ tổng tiền = tổng các nhóm tiền.
        long sumBySku = report.totalsBySku().values().stream()
                .mapToLong(ProductTotal::amountCents)
                .reduce(0L, Math::addExact);
        checkEquals(report.revenueCents(), sumBySku,
                "Conservation of revenue");

        // Đúng ngữ cảnh Order khi flatten.
        check("O-01".equals(
                report.contributions().get(0).orderId()),
                "Provenance of first contribution");
        check("O-02".equals(
                report.contributions().get(2).orderId()),
                "Provenance of third contribution");

        // ToMap không có merge phải thất bại khi key A trùng.
        boolean duplicateRejected = false;
        try {
            report.contributions().stream()
                    .collect(Collectors.toMap(
                            Contribution::sku,
                            Contribution::lineTotalCents));
        } catch (IllegalStateException expected) {
            duplicateRejected = true;
        }
        check(duplicateRejected, "Duplicate key policy");

        // Nguồn rỗng: không group, tổng là 0.
        Report empty = buildReport(
                Collections.<Order>emptyList());
        checkEquals(0L, empty.contributions().size(),
                "Empty contribution list");
        checkEquals(0L, empty.totalsBySku().size(),
                "Empty groups");
        checkEquals(0L, empty.revenueCents(),
                "Empty revenue");
        checkEquals(0L, empty.totalUnits(),
                "Empty units");

        // Giá 0 là hợp lệ, khác trạng thái thiếu giá.
        Report free = buildReport(Arrays.asList(
                new Order("O-FREE", Arrays.asList(
                        new Line("FREE", 2, 0L)))));
        checkEquals(0L, free.revenueCents(),
                "Zero-price revenue");
        checkEquals(2L, free.totalUnits(),
                "Zero-price units still counted");

        // Tràn ở bước 1 → 1: quantity × price.
        boolean productOverflow = false;
        try {
            buildReport(Arrays.asList(new Order(
                    "O-HUGE", Arrays.asList(
                            new Line("BIG", 2, Long.MAX_VALUE)))));
        } catch (ArithmeticException expected) {
            productOverflow = true;
        }
        check(productOverflow, "Line multiplication overflow");

        // Mỗi dòng vừa long, nhưng tổng toàn nguồn bị tràn.
        boolean sumOverflow = false;
        try {
            buildReport(Arrays.asList(new Order(
                    "O-SUM", Arrays.asList(
                            new Line("X", 1, Long.MAX_VALUE),
                            new Line("Y", 1, 1L)))));
        } catch (ArithmeticException expected) {
            sumOverflow = true;
        }
        check(sumOverflow, "Revenue aggregation overflow");

        // Order copy danh sách Line tại constructor.
        List<Line> mutableLines = new ArrayList<>();
        mutableLines.add(new Line("STABLE", 1, 100L));
        Order defensive = new Order("O-SAFE", mutableLines);
        mutableLines.clear();
        checkEquals(1L, defensive.lines().size(),
                "Defensive copy of line list");

        // Báo cáo đã là snapshot độc lập với List nguồn.
        orders.clear();
        checkEquals(4L, report.contributions().size(),
                "Report survives source mutation");

        boolean listBlocked = false;
        try {
            report.contributions().clear();
        } catch (UnsupportedOperationException expected) {
            listBlocked = true;
        }
        check(listBlocked, "Unmodifiable report list");

        boolean mapBlocked = false;
        try {
            report.totalsBySku().clear();
        } catch (UnsupportedOperationException expected) {
            mapBlocked = true;
        }
        check(mapBlocked, "Unmodifiable report map");

        System.out.println(
                "PASS: 1:1 / 1:N / N:1; revenue="
                        + report.revenueCents()
                        + "; SKU="
                        + report.totalsBySku().keySet());
    }
}
```

### 11.1. Biên dịch và chạy

```bash
javac -encoding UTF-8 CollectionCardinalityDemo.java
java CollectionCardinalityDemo
```

Đầu ra mong đợi:

```text
PASS: 1:1 / 1:N / N:1; revenue=6000; SKU=[A, B, C]
```

### 11.2. Đối chiếu kiểu dữ liệu với cardinality

| Biểu thức | Kiểu | Nghĩa |
|---|---|---|
| `orders.stream().map(Order::id)` | `Stream<String>` | Một Order → một mã |
| `orders.stream().map(Order::lines)` | `Stream<List<Line>>` | Giữ danh sách con |
| `orders.stream().flatMap(o -> o.lines().stream())` | `Stream<Line>` | Một Order → 0..N Line |
| `flatMap(... Contribution.from(...))` | `Stream<Contribution>` | Giữ ngữ cảnh và tính số tiền |
| `groupingBy(Contribution::sku, counting())` | `Map<String,Long>` | Số dòng theo SKU |
| `toMap(... ProductTotal::combine)` | `Map<String,ProductTotal>` | Tổng nhóm theo SKU |
| `mapToLong(...).reduce(0L, Math::addExact)` | `long` | Một tổng toàn nguồn |

### 11.3. Vì sao chuẩn hóa SKU trong `Line`?

Ví dụ coi `"a"` và `" A "` là **cùng SKU** theo một quy tắc ASCII đơn giản. Chuẩn hóa ngay lúc tạo Line làm khóa của nhiều collector thống nhất. Không tự áp quy tắc này cho **email, token bảo mật hay Unicode identifier bất kỳ**; mỗi domain phải định nghĩa canonicalization phù hợp.

### 11.4. Vì sao cần `Contribution` thay vì trực tiếp nhóm Line?

`Line` chỉ có đơn giá và quantity. `Contribution` mang **orderId** để giữ nguồn gốc và **lineTotalCents** đã tính một lần. Khi tổng hợp, các nhóm sử dụng dữ kiện **chung đã được xác thực**, không phải lặp phép nhân ở nhiều collector hoặc đọc giá live từ nguồn khác.

### 11.5. Mỗi phép cộng có đơn vị

- `lineCountsBySku` đếm **số lần xuất hiện của Line**.
- `ProductTotal.units` cộng **quantity**.
- `ProductTotal.amountCents` cộng **tiền**.
- `Report.revenueCents` cộng **tiền trên toàn nguồn**.

Đây đều là phép gộp, nhưng không thể hoán đổi kết quả. Ví dụ A có **2 dòng**, **5 đơn vị**, **2.500 cent** — ba số khác nhau.

### 11.6. Lỗi số học được báo, không che bằng số âm

Ví dụ dùng `Math.multiplyExact` khi tính tiền dòng và `Math.addExact` khi gộp. Một dòng có thể tính vừa `long` nhưng tổng doanh thu của các dòng vượt `Long.MAX_VALUE`; cả hai nơi đều cần kiểm tra. Nếu domain cần miền tiền lớn hơn, cân nhắc `BigInteger` hoặc một kiểu Money với chính sách biểu diễn và lỗi rõ ràng.

### 11.7. Pure core và quyền sở hữu dữ liệu

Các value object không có setter; `Order` copy danh sách dòng; `Report` trả List/Map không cho sửa qua API và chứa phần tử bất biến. Với đầu vào ổn định trong lúc copy, phép `buildReport` chỉ tính từ input, không gọi database/clock hay ghi log.

**Giới hạn:** copy một `List` mutable trong khi thread khác đồng thời sửa nó không tự là snapshot nguyên tử. Mẫu này dùng giả định nguồn ổn định tại boundary. Một ứng dụng đa luồng cần ownership/đồng bộ hoặc snapshot đã được công bố an toàn.

### 11.8. Chương trình dùng Stream tuần tự

Không có lời hứa tăng tốc hoặc chạy bất đồng bộ. `flatMap` và `collect` ở đây dùng Stream tuần tự; nguồn có encounter order là `ArrayList`/List. Nếu đổi sang `parallelStream`, các collector/mapper phải đáp ứng contract stateless, non-interfering, combiner phù hợp và chính sách tài nguyên riêng.

## 12. Các phép 1–1, 1–N và N–1 có thể hợp thành theo thứ tự nào?

Một chuỗi biến đổi thường thay đổi **cả kiểu và số lượng dữ liệu**:

```text
List<Order> (3)
  | flatMap 1→0..N
  v
List<Line> (4)
  | map 1→1
  v
List<Contribution> (4)
  | group N→mỗi khóa 1
  v
Map<Sku,ProductTotal> (3 khóa)
  | reduce values N→1
  v
GrandTotal (1)
```

### 12.1. `map` rồi `map` vẫn là phép 1 → 1

Giả sử:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C.
\]

Khi chỉ thực hiện trên một nguồn hữu hạn được tiêu thụ đầy đủ và không có bước khác làm thay đổi số lượng:

```java
List<C> result = source.stream()
        .map(f)
        .map(g)
        .collect(Collectors.toList());
```

Mỗi `A` qua `f` thành một `B`, rồi qua `g` thành một `C`. Có `n` phần tử nguồn thì có `n` output. Có thể viết `map(f.andThen(g))` nếu các callback tương thích kiểu, việc hợp thành không làm đổi hợp đồng lỗi/tác dụng phụ và vẫn đúng thứ tự.

### 12.2. `map` trước `flatMap` có thể là một–nhiều

```java
List<String> normalizedTokens = documents.stream()
        .map(Document::text)
        .flatMap(text -> Arrays.stream(text.split(" ")))
        .collect(Collectors.toList());
```

Mỗi Document tạo một String, sau đó String tạo nhiều token. Tổng output tùy số từ trong các văn bản; không thể suy ra từ số Document nếu chưa biết độ dài.

### 12.3. `flatMap` rồi `map` vẫn có cardinality 0..N

```java
List<String> normalizedSkus = orders.stream()
        .flatMap(order -> order.lines().stream())
        .map(Line::sku)
        .collect(Collectors.toList());
```

`map(Line::sku)` không xóa SKU trùng. Trong ví dụ, output là `[A, B, A, C]`, vẫn **4 lần xuất hiện**, dù chỉ **3 mã phân biệt**.

### 12.4. Một phép giảm N → 1 thường làm mất khả năng quay lại chi tiết

```java
long grandTotal = contributions.stream()
        .mapToLong(Contribution::lineTotalCents)
        .reduce(0L, Math::addExact);
```

Giá trị `6000` không cho biết nó đến từ bao nhiêu đơn, số lượng hàng thế nào, hay SKU nào đóng góp bao nhiêu. **Aggregation là phép mất thông tin**, trừ khi output được thiết kế giữ thêm metadata. Không nên tính grand total rồi mới cố “group theo SKU” vì khóa đã biến mất.

### 12.5. Tổng các nhóm phải bằng tổng toàn nguồn khi partition đúng

Với các Contribution hợp lệ, mỗi Contribution được gán đúng một SKU, và phép cộng chính xác không tràn:

\[
\sum_{\text{sku}}\sum_{\text{line thuộc sku}}
amount(line)
=
\sum_{\text{toàn bộ line}} amount(line).
\]

Đây là bất biến **bảo toàn tổng tiền** rất hữu ích khi test. Nếu số gộp theo nhóm không bằng tổng toàn nguồn, có thể đã **bỏ dòng, tính trùng dòng, gán sai khóa hoặc đổi đơn vị**.

### 12.6. Tổng hợp và nhóm không tự đảo qua nhau

```text
N dòng -> sum toàn bộ -> 1 scalar
N dòng -> groupingBy SKU -> nhiều nhóm -> sum mỗi nhóm
```

Hai nhánh có thể cuối cùng cho cùng grand total khi cộng lại, nhưng **Map theo SKU chứa thông tin phân rã** mà scalar không còn. Việc refactor chỉ nhìn vào tổng cuối sẽ bỏ sót thay đổi quan trọng với các báo cáo khác.

## 13. Luật tổng hợp: phần tử đơn vị và tính kết hợp

Để `reduce` và merge có thể chia nhỏ/batch/parallel mà vẫn giữ nghĩa, phép kết hợp thường cần có những luật cụ thể.

### 13.1. Phần tử đơn vị

Một `e` là identity của phép `⊕` nếu:

\[
e\oplus x=x,\qquad x\oplus e=x.
\]

| Phép gộp | `e` | Chú ý |
|---|---|---|
| Cộng các số nguyên | 0 | Xem xét overflow |
| Nhân các số nguyên | 1 | Xem xét overflow |
| Nối chuỗi | Chuỗi rỗng | Thứ tự có ý nghĩa |
| Nối danh sách | List rỗng | Thứ tự/phần tử lặp có ý nghĩa |
| Kết hợp các tổng theo SKU | Tổng 0 đơn vị/0 tiền **cùng SKU** | SKU là thành phần ngữ cảnh |
| `allMatch` | true | Phép logic AND trên tập rỗng |
| `anyMatch` | false | Phép logic OR trên tập rỗng |

Một identity **không phù hợp** sẽ làm kết quả sai ngay cả khi nguồn không rỗng.

### 13.2. Tính kết hợp

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

Với phép cộng số nguyên toán học, luật đúng. Với Java `long` không kiểm tra overflow, kết quả được tính theo số học modulo 2⁶⁴ ở mức biểu diễn và có hành vi tràn xác định của primitive. Với `Math.addExact`, phép tính là **partial**: có thể ném exception nếu trung gian vượt miền; trong bài mẫu **mọi amount không âm**, nên nếu tổng cuối vừa `long` thì các tổng trung gian theo bất kỳ nhóm phần tử không âm nào cũng không vượt tổng cuối.

### 13.3. Tính giao hoán là một thuộc tính khác

\[
a\oplus b=b\oplus a.
\]

**Nối chuỗi** là kết hợp nhưng không giao hoán:

```java
String a = "AB";
String b = "C";
System.out.println(a + b); // ABC.
System.out.println(b + a); // CAB.
```

Vì vậy một reduction không giao hoán vẫn có thể hợp lệ, nhưng phải **bảo vệ encounter order** hoặc chính sách thứ tự nếu kết quả phụ thuộc nó. Đừng cho rằng mọi collector song song/unordered trả cùng trình tự với phiên bản tuần tự.

### 13.4. Phép trừ không kết hợp

```java
int a = 10;
int b = 3;
int c = 2;
int left = (a - b) - c;  // 5.
int right = a - (b - c); // 9.
```

Dùng `(x,y)->x-y` làm combiner trong parallel reduction có thể cho kết quả thay đổi theo cách chia nhóm và thứ tự, nên không phải phép tổng hợp parallel an toàn theo contract đó.

### 13.5. Lỗi thường gặp: identity sai

```java
int wrong = Arrays.asList(2, 3, 4).stream()
        .reduce(1, Integer::sum);
// 10 thay vì 9 vì cộng thêm identity sai 1.
```

`1` là identity của phép nhân, **không phải phép cộng**. Kết quả 10 có thể trông hợp lý nếu không kiểm tra expected tính tay.

### 13.6. Aggregator bất biến giúp merge an toàn

`ProductTotal.combine` trong chương trình:

1. Kiểm tra cả hai tổng thuộc **cùng SKU**.
2. Cộng lượng và tiền bằng `Math.addExact`.
3. Trả **ProductTotal mới** thay vì sửa đối số.

Với dữ liệu có lượng/tiền không âm, trong miền tổng không tràn, phép merge có tính kết hợp về giá trị. Vì vậy có thể gộp các phần từ nhiều batch mà giữ kết quả nghiệp vụ — **với điều kiện policy grouping/comparator không đổi**.

### 13.7. Lỗi làm tròn có thể phá luật kết hợp

Với số thập phân, nếu mỗi lần combine đều **làm tròn sau phép cộng**, kết quả có thể phụ thuộc cách đặt ngoặc. Ví dụ về mặt nguyên tắc:

```text
round(round(a + b) + c)
        có thể khác
round(a + round(b + c))
```

Nếu tính tiền, cần chọn **đơn vị nguyên** hoặc chính sách decimal/rounding tại **ranh giới có ý nghĩa**, thay vì làm tròn từng cặp tùy cách Stream chia nhóm.

## 14. `reduce` và `collect`: cùng N → 1 nhưng khác cách xây kết quả

`reduce` phù hợp khi có một **phép kết hợp giá trị** rõ ràng. `collect` phù hợp hơn khi kết quả cần một **container mutable được tích lũy có kiểm soát** như `List`, `Map` hoặc bảng nhóm.

### 14.1. Tính một giá trị scalar bằng reduce

```java
long total = contributions.stream()
        .mapToLong(Contribution::lineTotalCents)
        .reduce(0L, Math::addExact);
```

Đây là reduction thuần từ dãy số tiền về một `long`.

### 14.2. Xây List bằng collector

```java
List<String> skus = contributions.stream()
        .map(Contribution::sku)
        .collect(Collectors.toList());
```

Ở mức Java, kết quả cũng là **một List object**; về số phần tử, ta có **N mã**, kể cả mã trùng. Nó **không** tương đương với việc gộp N số thành một tổng.

### 14.3. Đừng dùng `reduce` để sửa một List dùng chung

Phản ví dụ:

```java
List<String> result = contributions.parallelStream()
        .map(Contribution::sku)
        .reduce(
                new ArrayList<String>(),
                (list, sku) -> {
                    list.add(sku);
                    return list;
                },
                (left, right) -> {
                    left.addAll(right);
                    return left;
                });
```

Đoạn này nguy hiểm: **identity là cùng object List mutable**, các bước accumulation trả và sửa chính object đó, có thể vi phạm contract reduction (nhất là parallel). Cách đúng hơn là:

```java
List<String> result = contributions.parallelStream()
        .map(Contribution::sku)
        .collect(Collectors.toList());
```

Collector tổ chức accumulator/combiner theo hợp đồng; không bắt caller tự truyền cùng mutable identity vào nhiều nhánh.

### 14.4. `reduce` không tạo side effect làm hợp đồng nghiệp vụ

```java
AtomicLong auditCount = new AtomicLong();
long total = contributions.stream()
        .mapToLong(c -> {
            auditCount.incrementAndGet();
            return c.lineTotalCents();
        })
        .sum();
```

Đây là callback effectful; số lần chạy có thể bị ảnh hưởng bởi pipeline/terminal optimization và execution mode. Việc đếm/audit quan trọng phải là một **bước nghiệp vụ có hợp đồng riêng**, hoặc một **giá trị được tổng hợp** (ví dụ count) thay vì tác dụng phụ ngoài stream.

### 14.5. Collector tùy biến cần combiner đúng

Khi viết custom collector, các bước:

- `supplier()` tạo container tích lũy.
- `accumulator()` đưa một phần tử vào container.
- `combiner()` hợp nhất hai kết quả một phần.
- `finisher()` biến accumulator thành kết quả (nếu cần).

phải tuân luật identity/associativity và ownership của Collector. Sai ở `combiner` có thể chỉ lộ lỗi khi chạy parallel, dù pipeline tuần tự vẫn cho expected.

## 15. Thứ tự, duplicate và khóa nhóm: ba thứ không thể bỏ qua

### 15.1. List khác Set và Map

```text
List: [A, B, A, C]
Set:  {A, B, C}         (mất một lần A)
Map:  A -> ?, B -> ?, C -> ? (cần chính sách gộp A)
```

Nếu hai dòng A biểu diễn **hai giao dịch**, `Set` không phải phép thay thế trung tính cho List. Nếu chuyển sang Map, phải nêu `A → tổng`, `A → dòng đầu` hay `A → List dòng`.

### 15.2. Group theo mã không có nghĩa chọn duy nhất một dòng gốc

`Collectors.groupingBy(Contribution::sku)` mặc định thu các thành viên của mỗi nhóm vào List. **Hai dòng A vẫn nằm trong nhóm A**. Sự kiện Map chỉ có một entry A không có nghĩa một trong hai Contribution đã biến mất.

### 15.3. Cardinality nhóm phụ thuộc định nghĩa khóa bằng nhau

Nếu mã nguồn là `"a"` và `"A"`:

- Không chuẩn hóa với HashMap dùng String: có thể tạo **hai khóa**.
- Chuẩn hóa cùng `"A"`: có **một khóa**.
- Dùng TreeMap với comparator không phân biệt case: có thể coi là một khóa theo comparator.

Không nên thay comparator/hàm chuẩn hóa mà không kiểm tra migration dữ liệu và ý nghĩa domain. Chọn chính sách tại ranh giới tạo giá trị.

### 15.4. `TreeMap` giữ thứ tự **khóa**, không phải thứ tự giao dịch

`TreeMap<String,...>` sắp các SKU `A,B,C`. Nhưng danh sách Contribution vẫn theo Order/Line `A,B,A,C`. Hai thứ tự phục vụ mục đích khác nhau:

- **Encounter order:** theo trình tự nguồn.
- **Key order:** theo comparator của Map.

Nếu báo cáo cần thứ tự doanh thu giảm dần, TreeMap theo SKU **không đủ**. Cần sắp xếp entry theo giá trị, xử lý tie-breaker và tạo cấu trúc output phù hợp.

### 15.5. Null key và null value

`groupingBy` trong Java 8 không phải cơ chế cho khóa null tùy tiện; một classifier trả null có thể gây `NullPointerException`. `toMap` và các collector khác cũng có khác biệt cụ thể về null, Map supplier và JDK. **Đừng dùng null làm một nhóm lỗi ngầm**.

Thay vào đó:

- Validate/canonicalize trước khi vào core.
- Nếu “không biết SKU” là trạng thái hợp lệ, tạo một **kiểu khóa riêng** cho Unknown, hoặc một nhánh dữ liệu có nghĩa.
- Nếu SKU không hợp lệ, trả lỗi validation thay vì gộp vào khóa null.

### 15.6. Chọn merge “giữ đầu” hoặc “giữ cuối” cần thứ tự

```java
Map<String, Contribution> first = contributions.stream()
        .collect(Collectors.toMap(
                Contribution::sku,
                c -> c,
                (earlier, later) -> earlier));
```

Với ordered sequential Stream, callback merge có thể giữ giá trị được duyệt trước theo trình tự này; nhưng ý nghĩa “đầu tiên” là gì? Ngày giao dịch sớm nhất, dòng xuất hiện trước trong file hay giá mới nhất theo version? Khi xử lý song song hoặc nguồn unordered, không nên ngầm coi merge order là một tiêu chí thời gian nghiệp vụ.

Nếu cần **giá mới nhất**, hãy dùng timestamp/version có hợp đồng tie-break rõ thay vì chỉ “dòng gặp sau”.

## 16. Lazy evaluation: số phần tử đầu ra không nói số lần callback chạy

`Stream` có thể xây pipeline mà chưa thực thi callback:

```java
Stream<Contribution> pipeline = orders.stream()
        .flatMap(order -> order.lines().stream()
                .map(line -> Contribution.from(order, line)));

// Pipeline chưa được tiêu thụ.
List<Contribution> results =
        pipeline.collect(Collectors.toList());
```

### 16.1. Số phần tử logic khác số lần mapper được gọi trong mọi terminal

Nếu pipeline được tiêu thụ đầy đủ để **xây từng Contribution**, sẽ có một kết quả cho mỗi Line. Nhưng một terminal operation như `findFirst` hoặc `anyMatch` có thể **dừng sớm**, khiến nhiều dòng không được duyệt. Một tối ưu `count` có thể suy số lượng mà không đánh giá toàn bộ mapper trong các pipeline thích hợp.

Vì vậy:

- **Cardinality logic:** đặc tính dữ liệu mà phép biến đổi mô tả.
- **Số lần callback thực tế:** phụ thuộc terminal operation, ngữ nghĩa Stream và tối ưu hợp lệ.

Không dùng mapper/flatMapper như nơi lưu audit cần “chạy đúng một lần cho mỗi dòng”.

### 16.2. Stream chỉ có thể được tiêu thụ một lần

```java
Stream<Contribution> once = orders.stream()
        .flatMap(order -> order.lines().stream()
                .map(line -> Contribution.from(order, line)));

long count = once.count();
// Không được lấy once để collect lại sau terminal count().
```

Nếu cần ba tổng hợp từ cùng dữ liệu:

- Tạo ba Stream **mới từ nguồn ổn định**.
- Vật hóa Contribution vào List một lần rồi tạo các Stream từ List.
- Hoặc dùng một collector tổng hợp nhiều kết quả.

Đừng cố **tái sử dụng cùng một Stream instance** sau terminal operation; API sẽ báo `IllegalStateException` khi phát hiện Stream đã được tiêu thụ.

### 16.3. Vô hạn hoặc rất lớn: N → 1 có thể không kết thúc

```java
long total = Stream.generate(() -> 1L)
        .reduce(0L, Math::addExact);
```

Nguồn ở đây **vô hạn**, không có `limit`/điều kiện kết thúc. Phép reduction phải đợi mọi phần tử để trả kết quả nên **không hoàn thành hữu hạn** trong mô hình này; với phép cộng exact, nó còn có thể ném overflow trước khi chạy vô hạn. Không suy rằng `reduce` luôn trả nhanh chỉ vì kiểu output là một số.

Nếu nguồn vô hạn, cần **window, limit, deadline, streaming state** hoặc chiến lược lấy mẫu khác phù hợp.

### 16.4. `flatMap` có thể mở nguồn cực lớn

```java
orders.stream()
        .flatMap(order -> order.lines().stream())
        .collect(Collectors.toList());
```

Nếu số dòng tổng lên tới hàng trăm triệu, vật hóa toàn bộ có thể gây áp lực bộ nhớ. Có thể chọn **aggregation trực tiếp từ stream đã flatten** nếu chỉ cần tổng theo SKU, hoặc xử lý batch/chunk với chính sách ordering/overflow rõ.

### 16.5. I/O trong callback làm cardinality trở nên khó dự đoán

```java
.flatMap(order -> repository.loadLines(order.id()).stream())
```

`repository` là cổng I/O giả định. Nếu DB trả dữ liệu live mỗi lần, hai lần duyệt nguồn có thể cho **số dòng khác nhau**, chưa kể timeout và retry. Một chức năng báo cáo nhất quán thường cần **snapshot/version/transaction** ở shell, rồi biến đổi dữ liệu đã ổn định trong core.

## 17. Phân biệt lọc dòng với lọc nhóm

Hai pipeline đều có `filter`, nhưng **thời điểm lọc** quyết định đối tượng mà điều kiện áp dụng.

Giả sử có hai dòng SKU A với doanh thu `1000` và `1500`; ngưỡng là `2000`.

### 17.1. Lọc từng dòng trước khi nhóm

```java
Map<String, Long> totals = contributions.stream()
        .filter(c -> c.lineTotalCents() >= 2_000L)
        .collect(Collectors.toMap(
                Contribution::sku,
                Contribution::lineTotalCents,
                Math::addExact));
```

Cả hai dòng A đều nhỏ hơn 2000, nên **nhóm A không xuất hiện** trong kết quả. Đây là câu hỏi: “dòng nào tự đạt ngưỡng?”

### 17.2. Gộp trước, lọc nhóm sau

```java
Map<String, Long> totals = contributions.stream()
        .collect(Collectors.toMap(
                Contribution::sku,
                Contribution::lineTotalCents,
                Math::addExact));

Map<String, Long> qualified = totals.entrySet().stream()
        .filter(entry -> entry.getValue() >= 2_000L)
        .collect(Collectors.toMap(
                Map.Entry::getKey,
                Map.Entry::getValue));
```

Nhóm A có `2500` nên **được giữ**. Đây là câu hỏi: “nhóm nào có tổng doanh thu đạt ngưỡng?”

### 17.3. Liên hệ SQL: `WHERE` khác `HAVING`

Trong tư duy truy vấn dữ liệu:

```sql
-- Lọc giao dịch trước khi GROUP BY (minh họa).
SELECT sku, SUM(line_total_cents)
FROM lines
WHERE line_total_cents >= 2000
GROUP BY sku;

-- Lọc nhóm sau khi cộng toàn bộ dòng của SKU.
SELECT sku, SUM(line_total_cents)
FROM lines
GROUP BY sku
HAVING SUM(line_total_cents) >= 2000;
```

Hai phép xử lý **không tương đương**. Java Stream và SQL đều cần ranh giới rõ giữa **lọc hàng** và **lọc kết quả tổng hợp**.

### 17.4. Cardinality thay đổi qua hai giai đoạn

```text
4 dòng --filter dòng--> F dòng --group--> G nhóm

4 dòng --group--> G0 nhóm --filter nhóm--> G1 nhóm
```

Trong tổng quát, `G` và `G1` không cần bằng nhau, và tổng tiền có thể khác nhau. Một refactor đổi vị trí `filter`/`grouping` phải được test với một nhóm có **nhiều dòng nhỏ nhưng tổng lớn**.

## 18. Từ một–nhiều đến join: tránh bùng nổ tổ hợp

Không phải mọi `flatMap` đều chỉ mở collection con đã sở hữu. Nó cũng có thể thực hiện **join** giữa hai tập.

### 18.1. Tích Descartes

```java
List<String> users = Arrays.asList("U1", "U2");
List<String> features = Arrays.asList("A", "B", "C");

List<String> combinations = users.stream()
        .flatMap(user -> features.stream()
                .map(feature -> user + "/" + feature))
        .collect(Collectors.toList());
// ["U1/A", "U1/B", "U1/C", "U2/A", "U2/B", "U2/C"].
```

Hai users nhân ba features tạo **6 cặp**. Với `m` và `n` đầu vào, tích Descartes có `m×n` output. Khi cả hai đều lớn, đây có thể là nguyên nhân trực tiếp của việc tăng bộ nhớ và CPU.

### 18.2. Join theo khóa có thể ít kết quả hơn

```java
List<String> matches = users.stream()
        .flatMap(user -> features.stream()
                .filter(feature -> allowed(user, feature))
                .map(feature -> user + "/" + feature))
        .collect(Collectors.toList());
```

`allowed` là một predicate nghiệp vụ giả định. Kết quả chỉ chứa các cặp hợp lệ, nhưng **thuật toán vẫn có thể kiểm tra tất cả `m×n` cặp**. Lọc output không làm chi phí quét tự nhiên giảm về O(m+n).

### 18.3. Index theo khóa trước khi join

Nếu hai tập có khóa join cụ thể, ta có thể dựng:

```text
productsBySku: Map<Sku, ProductInfo>
lines:         List<Line>

lines.map(line ->
    enrich(line, productsBySku.get(line.sku)))
```

Mỗi Line tra Map theo key thay vì quét mọi Product. Dù output là **1 → 1** khi match đủ, cần định nghĩa rõ trường hợp **không có ProductInfo**, khóa trùng trong bảng sản phẩm và cách xử lý sản phẩm bị xóa/version khác.

### 18.4. Một nguồn – nhiều kết quả có thể nở theo dữ liệu nghiệp vụ

Một đơn có 2 line, một đơn khác có 100.000 line, nên flatten có cardinality khác rất xa **dù số đơn bằng nhau**. Thiết kế xử lý batch phải đo theo **tổng số dòng**, không chỉ số Order. Nếu mỗi dòng tạo 5 sự kiện cho 5 downstream target, số output lại nhân thêm.

### 18.5. Giữ phép mở rộng có ý nghĩa

Không phải mọi mối quan hệ một–nhiều đều nên `flatMap`. Nếu use case cần **mỗi Order một tổng**, tốt hơn là:

```java
Map<String, Long> revenueByOrder = orders.stream()
        .collect(Collectors.toMap(
                Order::id,
                order -> order.lines().stream()
                        .mapToLong(line -> Math.multiplyExact(
                                (long) line.quantity(),
                                line.unitPriceCents()))
                        .reduce(0L, Math::addExact),
                Math::addExact));
```

Đoạn này **tổng hợp trong từng Order** trước khi tạo Map theo Order ID. Hàm merge xử lý trường hợp mã Order trùng bằng cộng (chính sách chỉ minh họa, cần xác minh nghiệp vụ). Nếu yêu cầu phân biệt mỗi Order instance là một giao dịch riêng, **gộp Order ID trùng có thể không được phép**. Việc chọn phạm vi N → 1 phải đi cùng hợp đồng định danh.

## 19. Độ phức tạp và chi phí bộ nhớ theo cardinality

Các phép biến đổi có thể có chi phí khác nhau dù dùng ít dòng code:

| Công việc | Số phần tử được xử lý | Chi phí điển hình | Lưu ý |
|---|---|---|---|
| `map` trên List có `n` phần tử | `n` | `O(n)` nếu mapper `O(1)` | Mapper có thể đắt hơn |
| `filter` trên List có `n` phần tử | `n` trong duyệt đầy đủ | `O(n)` nếu predicate `O(1)` | Output ≤ n |
| `flatMap` mở `k_i` phần tử từ item `i` | `L=\sum k_i` output | `O(n+L)` nếu tạo/duyệt con `O(k_i)` | Có thể tăng mạnh |
| `reduce` trên `L` phần tử | `L` | `O(L)` nếu combiner `O(1)` | Một tổng cuối |
| `groupingBy` dùng hash-based Map | `L` | **Trung bình** `O(L)` nếu hash phân bố tốt | Collision/mapper/merge ảnh hưởng |
| `toMap` với `TreeMap` | `L` | `O(L log G)` với `G` khóa khác nhau | Cần comparator nhất quán |
| Tích Descartes m×n | `m×n` cặp | `O(mn)` ít nhất để materialize mọi cặp | Có thể vượt RAM |

Các công thức là **ước lượng thuật toán**, không phải cam kết hiệu năng cho mọi JDK, nguồn, hàm callback hoặc collector. Nếu mapper gọi HTTP, chi phí I/O có thể thống trị độ phức tạp của toàn pipeline.

### 19.1. Vật hóa Contribution có chi phí

Chương trình ở phần 11 tạo `List<Contribution>` chứa cả chi tiết, rồi chạy nhiều aggregation. Chi phí bộ nhớ `O(L)` cho danh sách và các Contribution, cộng `O(G)` cho Map nhóm.

Nếu chỉ cần tổng theo SKU mà không cần lưu từng dòng, có thể thu thập trực tiếp:

```java
Map<String, ProductTotal> totals = orders.stream()
        .flatMap(order -> order.lines().stream()
                .map(line -> Contribution.from(order, line)))
        .collect(Collectors.toMap(
                Contribution::sku,
                ProductTotal::from,
                ProductTotal::combine,
                TreeMap::new));
```

Ở phiên bản này, Contribution vẫn được tạo làm phần tử trung gian nhưng **không có một List Contribution riêng** phải giữ sau aggregation. Đây có thể là lựa chọn tốt khi **không cần provenance cho output**.

### 19.2. Một lượt duyệt nhiều số liệu có khó hơn?

Muốn tổng doanh thu, units, count theo SKU và bảng totals trong **một lượt**, có thể tạo accumulator:

```text
Accumulator:
  revenueCents
  totalUnits
  Map<Sku, ProductTotal>
  Map<Sku, lineCount>
```

và một collector hợp nhất hai accumulator theo luật phù hợp. Cách đó giảm số lượt duyệt nhưng có thêm complexity, đặc biệt về **tràn số**, combiner khi parallel, thứ tự Map và mức độ giữ chi tiết. Không nhất thiết tối ưu nó trước khi đo.

### 19.3. Collector default có thể tạo cấu trúc mutable

`Collectors.toList()` trong Java 8 không hứa List bất biến hay kiểu List cụ thể. `groupingBy` mặc định tạo Map/List nội bộ cho các nhóm; nếu trả ra làm API public, cần cân nhắc **defensive copy, immutable elements và snapshot ownership**.

### 19.4. Đừng đánh giá throughput chỉ từ số chữ `stream`

Nhiều pipeline ngắn có thể chạy lại toàn bộ dữ liệu hoặc tạo các List trung gian, trong khi một vòng lặp với accumulator cục bộ có thể ít cấp phát hơn. Ngược lại, các callback pure/Stream giúp biểu đạt quy tắc và có thể được JVM tối ưu. Khi hiệu năng quan trọng, đo với workload đại diện (ví dụ JMH cho JVM) và kiểm tra **correctness trước**.

## 20. Song song và tính đúng của aggregation

Một câu hỏi hay gặp: “Nếu `reduce` chỉ cộng thì có thể chuyển sang `parallelStream` không?”

### 20.1. Pure mapper/merge thuận lợi cho xử lý song song

```java
long total = contributions.parallelStream()
        .mapToLong(Contribution::lineTotalCents)
        .reduce(0L, Math::addExact);
```

Với Contribution bất biến, số tiền không âm, phép cộng exact và kết quả trong miền `long`, reduction này không phụ thuộc thứ tự đặt ngoặc về giá trị. Nhưng **không có nghĩa parallel sẽ nhanh hơn**: overhead chia và gộp công việc có thể lớn hơn lợi ích.

### 20.2. Đừng sửa cùng một Map bên ngoài từ `forEach`

```java
Map<String, Long> totals = new HashMap<>();

contributions.parallelStream().forEach(c -> {
    totals.merge(
            c.sku(), c.lineTotalCents(), Math::addExact);
});
```

Đây là **phản ví dụ**: `HashMap` không thread-safe cho nhiều cập nhật đồng thời. Có thể mất dữ liệu hoặc sai cấu trúc. Đừng chỉ thay bằng `ConcurrentHashMap` rồi coi như toàn bộ invariant nghiệp vụ/overflow/thứ tự tự được giải quyết; dùng collector phù hợp thường dễ review hơn.

### 20.3. `toConcurrentMap` có những đánh đổi khác

`Collectors.toConcurrentMap` là một collector concurrent phù hợp khi không cần thứ tự Map hay có chính sách gộp thích hợp. Nếu cần **thứ tự SKU** hoặc logic merge không giao hoán, không nên đổi collector chỉ để “tăng tốc” mà chưa kiểm tra hợp đồng đầu ra.

### 20.4. `groupingByConcurrent` không có nghĩa mọi downstream đều tùy ý sửa đồng thời

Collector concurrent có cách quản lý accumulator và concurrency riêng; không được tự ý chia sẻ List/Map downstream rồi sửa ngoài contract. Việc một Map kết quả là concurrent cũng **không tự làm các phần tử mutable bên trong nó bất biến hoặc giao dịch cập nhật nhóm thành atomic business transaction**.

### 20.5. Phép tính N → 1 có thể kết hợp nhưng không giao hoán

Ví dụ nối chuỗi là associative nhưng phụ thuộc thứ tự:

```java
String joined = Stream.of("A", "B", "C")
        .reduce("", String::concat);
// "ABC".
```

Nếu chuyển nguồn thành unordered hoặc collector không giữ thứ tự, kết quả có thể không còn như “ABC”. Hãy ghi rõ **ordering requirement**, không chỉ phép kết hợp.

### 20.6. Side effect trong mapper làm sai suy luận parallel

```java
List<Long> audit = new ArrayList<>();

contributions.parallelStream()
        .map(c -> {
            audit.add(c.lineTotalCents());
            return c;
        })
        .count();
```

Đoạn này vừa có **shared mutable state không thread-safe**, vừa dựa vào số lần callback mà `count` có thể tối ưu bỏ. Không dùng để kiểm tra đã xử lý đủ dòng. Nếu cần audit đầy đủ, thiết kế **một bước I/O riêng** có khóa/idempotency và kênh lỗi.

## 21. Kiểm thử cardinality và bảo toàn dữ liệu

Một bài test chỉ kiểm tra tổng cuối `6000` chưa đủ để khẳng định pipeline đúng. Có thể một dòng bị tính hai lần và dòng khác bị bỏ nhưng tổng tiền tình cờ vẫn bằng nhau.

### 21.1. Ma trận test cho ba hình dạng

| Hình dạng | Input | Điều phải kiểm |
|---|---|---|
| 1 → 1 | `[A,B,A]` | Output có **3 lần xuất hiện**, kể cả mã trùng |
| 1 → 0..1 | `[2,3,4]`, lọc chẵn | `[2,4]`, không sinh thêm phần tử |
| 1 → 0..N | 3 đơn có 2/2/0 dòng | Tổng output **4 dòng**, thứ tự và provenance đúng |
| N → 1 | `[1000,2000,1500,1500]` | Tổng `6000` |
| N → G | `[A,B,A,C]` | Đúng **3 SKU**, A gồm 2 dòng |
| N → 1 mỗi SKU | A có qty 2 và 3 | Qty A là **5**, không phải 2 |
| Nhóm rỗng | Không có đơn/dòng | Map rỗng, total 0 |
| Giữ khóa trùng | Hai dòng cùng A | Không bị mất tiền/doanh thu |
| Overflow một dòng | `2×Long.MAX_VALUE` | Báo lỗi chính xác |
| Overflow tổng | `MAX+1` | Báo lỗi, không đổi thành số âm |

### 21.2. Bất biến bảo toàn số lần xuất hiện

Nếu mỗi Order chứa `k_i` Line và mỗi Line tạo đúng một Contribution, không bị filter hoặc lỗi:

\[
|\operatorname{Contribution}|
=\sum_i |Order_i.lines|.
\]

Trong bài mẫu:

\[
4=2+2+0.
\]

Một test tốt so sánh **số lượng và danh sách phần tử**, không chỉ kiểm một phép tổng hợp cuối.

### 21.3. Bất biến bảo toàn tiền và quantity

Khi mọi Line được gán đúng một SKU, không có overflow và merge đúng:

\[
\sum_{c\in Contributions}c.amount
=
\sum_{s\in SKU}Totals[s].amount.
\]

Tương tự:

\[
\sum_{c\in Contributions}c.quantity
=
\sum_{s\in SKU}Totals[s].units.
\]

Hai bất biến này độc lập: một bug có thể cộng tiền đúng nhưng bỏ quantity hoặc ngược lại.

### 21.4. Invariant của nhóm

Với mỗi SKU `s`:

\[
lineCountsBySku[s]
=|\{c:c.sku=s\}|.
\]

Và:

\[
totalsBySku[s].amountCents
=\sum_{c.sku=s}c.lineTotalCents.
\]

Với SKU A ở ví dụ: `lineCounts[A]=2` và `totals[A].amount=2500`, `units=5`.

### 21.5. Test expected phải độc lập

Nếu tính expected bằng chính `buildReport` rồi so sánh với `buildReport`, test chỉ xác nhận cùng code lặp lại. Hãy tính expected bằng tay trên một fixture nhỏ hoặc dùng **một implementation tham chiếu độc lập**, như vòng lặp có phép cộng exact.

### 21.6. Property-based testing theo miền

Một số property có thể sinh tự động:

- `map(f)` trên nguồn ổn định, tiêu thụ đầy đủ, **giữ kích thước**.
- `filter(p)` không cho output lớn hơn nguồn.
- `flatMap(Order::lines)` cho số dòng bằng **tổng độ dài các List con**.
- `groupingBy(sku)` cho tổng kích thước các List nhóm bằng số Contribution.
- `sum(amount)` của từng nhóm cộng lại bằng grand total.
- Thêm một Order **không có Line** không đổi total và Map nhóm, nhưng đổi số Order.
- Tách một Line thành hai Line có cùng SKU và tổng quantity/amount bằng nhau sẽ giữ tổng SKU và grand total **nếu cùng đơn giá, arithmetic không tràn, không có rounding khác**, nhưng số dòng tăng.
- Hoán vị Order có thể đổi encounter order của Contribution nhưng **không đổi các tổng** khi merge associative trên miền không tràn.

Khi test, phân loại **input hợp lệ** và **input phải báo lỗi**. Không dùng các số ngoài `long` rồi tự coi `Math.addExact` thất bại là bug của collector.

### 21.7. Test quyền sở hữu, không chỉ unmodifiable wrapper

Một List có thể không cho sửa qua API nhưng vẫn là view của nguồn mutable. Trong bài mẫu:

1. `Order` copy nguồn List Line.
2. `Contribution` và `ProductTotal` là immutable values.
3. `Report` copy List/Map vào cấu trúc mới rồi bọc unmodifiable.

Test sửa **List gốc sau khi tạo**; test thử sửa List/Map trả về; đồng thời xét các phần tử con. Một **shallow copy** không đủ nếu object con vẫn mutable.

### 21.8. Property “thêm một dòng giá 0” cần nói rõ điều gì không đổi

Thêm một Line giá 0 với quantity 3:

- **Doanh thu** không đổi.
- **Tổng units** tăng 3.
- **Số dòng** tăng 1.
- **Số SKU khác nhau** có thể tăng nếu SKU mới.

Đây là ví dụ điển hình vì sao nhiều chỉ số tổng hợp **không thể bị xem như cùng một phép nhiều–một**.

## 22. Refactor vòng lặp thành pipeline mà không đổi cardinality

Một implementation mệnh lệnh có thể rất rõ:

```java
List<Contribution> contributions = new ArrayList<>();

for (Order order : orders) {
    for (Line line : order.lines()) {
        contributions.add(Contribution.from(order, line));
    }
}
```

Đây là **vòng lặp lồng nhau**:

- Vòng ngoài: mỗi Order.
- Vòng trong: mỗi Line của Order.
- Mỗi Line được chuyển thành một Contribution.

### 22.1. Phiên bản Stream tương đương

```java
List<Contribution> contributions = orders.stream()
        .flatMap(order -> order.lines().stream()
                .map(line -> Contribution.from(order, line)))
        .collect(Collectors.toList());
```

Về mặt cardinality, cả hai tạo `\sum_i k_i` Contribution, giữ Order ID theo nguồn nếu mỗi Order/Line ổn định. Phiên bản Stream làm rõ **phép mở một–nhiều**; phiên bản vòng lặp dễ debug bước tạo từng Contribution.

### 22.2. Sai lầm: chỉ dùng `map`

```java
List<List<Contribution>> nested = orders.stream()
        .map(order -> order.lines().stream()
                .map(line -> Contribution.from(order, line))
                .collect(Collectors.toList()))
        .collect(Collectors.toList());
```

Output là **List của List**, không phải `List<Contribution>`. Nó không tự sai nếu nghiệp vụ cần **mỗi Order một nhóm đóng góp**, nhưng sẽ sai nếu caller mong một danh sách phẳng.

### 22.3. Sai lầm: lấy `findFirst` từ mỗi Order

```java
List<Contribution> onlyFirst = orders.stream()
        .map(order -> order.lines().stream()
                .findFirst()
                .map(line -> Contribution.from(order, line)))
        .filter(Optional::isPresent)
        .map(Optional::get)
        .collect(Collectors.toList());
```

Đây là một phép **1 Order → 0..1 Contribution**, không phải 1 Order → tất cả Line. Với hai đơn có hai dòng, output chỉ có **2 Contribution**, làm mất hai dòng hàng.

### 22.4. Sai lầm: `distinct` trên SKU trước khi tính tổng

```java
List<String> uniqueSkus = contributions.stream()
        .map(Contribution::sku)
        .distinct()
        .collect(Collectors.toList());
```

`uniqueSkus=[A,B,C]` chỉ giữ mã, không biết mỗi SKU có bao nhiêu đơn vị hay tiền. Không thể dùng nó như một **báo cáo doanh thu**.

### 22.5. Sai lầm: `toMap` mà không nói duplicate policy

```java
Map<String, Long> totals = contributions.stream()
        .collect(Collectors.toMap(
                Contribution::sku,
                Contribution::lineTotalCents));
```

Trên dữ liệu mẫu, key A trùng nên **ném exception**. Khi sửa, không nên tự chọn `(old,new)->new` chỉ để code chạy; phải hỏi nghiệp vụ **tổng doanh thu, giá gần nhất hay dòng đại diện?**

### 22.6. Đọc pipeline như phép biến đổi dữ liệu

Hãy tự đánh dấu mỗi bước:

```text
OrderList
  | Stream (duyệt source)
  | flatMap (0..N Line/Order)
  | map (1 Contribution/Line)
  | collect (List chi tiết)
  |
  +-- group/merge (1 ProductTotal/SKU)
  +-- reduce (1 grand total)
```

Nếu không thể ghi rõ hình dạng và kiểu sau mỗi stage, pipeline có thể đã vượt mức trừu tượng dễ kiểm tra.

## 23. Liên hệ với Functor, Monad và Fold

Không nhất thiết học lý thuyết phạm trù trước khi dùng Java Stream, nhưng các khái niệm giúp hiểu **tại sao có nhiều phép toán khác nhau**.

### 23.1. `map`: biến đổi giá trị trong ngữ cảnh

Với container `F<A>`, một phép `map` áp dụng `A→B` để tạo `F<B>` mà vẫn giữ dạng ngữ cảnh:

\[
\operatorname{map}:(A\rightarrow B)
\rightarrow(F<A>\rightarrow F<B>).
\]

`List.map` (diễn đạt ở mức ý tưởng qua `Stream.map`) có thể giữ số lần xuất hiện trên pipeline tiêu thụ đầy đủ; `Optional.map` giữ ngữ cảnh **có/không**. Trong lý thuyết, những kiểu có `map` thỏa các luật identity/composition được mô hình là **Functor**.

### 23.2. `flatMap`: callback tạo kết quả đã ở trong ngữ cảnh

Một hàm:

\[
f:A\rightarrow F<B>
\]

khi được áp dụng qua `flatMap` có thể tạo:

\[
F<A>\rightarrow F<B>
\]

thay vì `F<F<B>>`. Với List/Stream, nó **nối các container con**; với Optional, nó **tránh Optional lồng Optional**; với Future, nó **hợp nhất một stage trả future** theo hợp đồng riêng.

### 23.3. `reduce/fold`: gom cấu trúc thành giá trị

`fold` diễn đạt cách **kết hợp các phần tử** theo một phép toán:

\[
\operatorname{fold}:\;F<A>\times B\times(A\times B\rightarrow B)
\rightarrow B
\]

ở một cách nhìn tổng quát. Trong Java Stream, các overload của `reduce` và collector có contract riêng về identity, accumulator và combiner.

### 23.4. Các luật không tự đúng chỉ vì tên phương thức

Java không mã hóa “hàm thuần” trong `Function`. `map` gọi callback đọc giờ hiện tại, `flatMap` làm I/O hoặc `reduce` sửa shared state không thể được suy luận bằng mọi luật toán học như các hàm thuần. **Cần kiểm tra hành vi thật của callback và contract của container**.

### 23.5. Không đồng nhất các ngữ cảnh

`List/Stream` có **0..n kết quả**; `Optional` có **0..1 giá trị**; `CompletableFuture` đại diện cho **một completion có thể thành công/thất bại**. Đều có thao tác `map`/`flatMap` ở mức ý tưởng, nhưng timing, lỗi, cancellation và tài nguyên **khác nhau đáng kể**.

## 24. Các phản mẫu thường gặp

| Phản mẫu | Hậu quả | Sửa bằng |
|---|---|---|
| Gọi mọi phép biến đổi là “map” | Nhầm 1→1 với 1→N và N→1 | Đọc chữ ký và cardinality |
| `map(Order::lines)` rồi giả định có List phẳng | Kiểu `List<List<Line>>` | `flatMap` hoặc giữ nhóm có chủ ý |
| `flatMap` rồi bỏ Order ID | Mất provenance | Tạo value có context trước flatten |
| `distinct` thay gộp doanh thu | Mất dòng và quantity | `groupingBy`/`toMap` merge |
| `toMap` không merge khi key trùng | `IllegalStateException` | Duplicate policy rõ |
| Merge “giữ sau” không có luật thời gian | Bỏ dữ liệu hợp lệ | Cộng/group hoặc chọn theo version |
| Group theo SKU chưa chuẩn hóa | Một SKU thành nhiều nhóm | Canonicalize tại boundary |
| Dùng null key cho dữ liệu sai | NPE/mất ý nghĩa | Validation hoặc kiểu Unknown |
| Lọc dòng thay vì lọc tổng nhóm | Bỏ những nhóm có tổng lớn | Group trước rồi lọc nhóm |
| Đếm dòng coi là số lượng | Báo cáo sai đơn vị | `count` vs `sum(quantity)` |
| Dùng `int`/`double` tùy tiện cho tiền | Overflow/sai số | Kiểu số/đơn vị đúng |
| `sum()` mà quên overflow | Tiền có thể âm thầm tràn | `Math.addExact`/Money phù hợp |
| `reduce` với mutable identity chung | Sai parallel hoặc duplicate | `collect` đúng contract |
| Cộng/trộn Map bên ngoài trong parallel `forEach` | Race và dữ liệu sai | Collector/ownership phù hợp |
| `peek` dùng làm audit | Callback có thể không được gọi như mong đợi | Shell I/O độc lập |
| Dùng Stream đã terminal xong lần nữa | `IllegalStateException` | Tạo Stream mới hoặc vật hóa |
| Tích Descartes không nhận ra `m×n` | Nổ memory/CPU | Join theo key/index |
| Lọc lỗi bằng Optional.empty | Báo cáo thiếu dòng mà không có lỗi | Validation/Result |
| Vật hóa từng stage để “dễ đọc” | Thừa List/GC/duyệt nhiều lần | Chỉ materialize có lý do |
| Thay Stream tuần tự bằng parallel không review | Thứ tự/hiệu ứng khác, không chắc nhanh | Kiểm luật, đo workload |

### 24.1. Một lỗi có thể gây sai nhiều chỉ số cùng lúc

Nếu hai dòng A bị gộp bằng cách **chọn dòng sau**:

```text
A: 1000
A: 1500
=> A: 1500
```

Doanh thu toàn nguồn có thể vẫn là 6000 nếu tính riêng, nhưng tổng theo SKU chỉ là 1500 thay vì 2500. Hệ thống lúc đó có **hai con số không khớp nhau**. Một invariant “tổng các nhóm bằng grand total” sẽ phát hiện lỗi này ngay.

### 24.2. Tác dụng phụ làm phép biến đổi khó hợp thành

Nếu một mapper vừa tính giá vừa cập nhật cache hoặc ghi DB, việc dùng lại ở một pipeline khác có thể **ghi dữ liệu nhiều lần**. Hãy đặt I/O trong **imperative shell**, dùng pure core để tạo Contribution/ProductTotal bất biến, rồi có một bước xuất bản/commit với hợp đồng lỗi và idempotency.

## 25. Bài thực hành: tags của bài học

**Đề bài.** Mỗi bài học có nhiều tag. Cần thống kê số lần mỗi tag xuất hiện, **không được xóa lần xuất hiện lặp**, và **không tính bài học không có tag**. Tag được chuẩn hóa bằng `trim` và `toLowerCase(Locale.ROOT)` theo hợp đồng ví dụ; tag trống bị loại.

Dữ liệu:

```text
Lesson("L1", ["Java", " FP "])
Lesson("L2", ["java", "Streams"])
Lesson("L3", [])
Lesson("L4", ["FP", "fp"])
```

### 25.1. Phân tích cardinality trước khi code

| Giai đoạn | Input | Output |
|---|---:|---:|
| Lesson | 4 | 4 Lesson |
| `flatMap(tags)` | 4 Lesson | 6 lần xuất hiện tag |
| `map(normalize)` | 6 tag | 6 tag chuẩn hóa |
| `filter(notBlank)` | 6 tag | 6 tag (với input mẫu) |
| `groupingBy(tag,counting())` | 6 tag | 3 nhóm |

Trong dữ liệu mẫu: `java=2`, `fp=3`, `streams=1`. Hai tag `"FP"` và `"fp"` trong cùng một Lesson được **đếm hai lần** theo yêu cầu; nếu nghiệp vụ đổi thành “số bài học chứa tag”, cần deduplicate **trong mỗi Lesson** trước khi flatten, không phải distinct toàn bộ pipeline.

### 25.2. Mã Java 8 gọn và rõ ý nghĩa

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class LessonTagCounts {
    static final class Lesson {
        final String id;
        final List<String> tags;

        Lesson(String id, List<String> tags) {
            this.id = Objects.requireNonNull(id, "id");
            this.tags = Collections.unmodifiableList(
                    new ArrayList<>(
                            Objects.requireNonNull(tags, "tags")));
            for (String tag : this.tags) {
                Objects.requireNonNull(tag, "tag");
            }
        }
    }

    static String normalizeTag(String raw) {
        return raw.trim().toLowerCase(Locale.ROOT);
    }

    static Map<String, Long> countTags(List<Lesson> lessons) {
        Objects.requireNonNull(lessons, "lessons");
        return Collections.unmodifiableMap(
                lessons.stream()
                        .flatMap(lesson -> lesson.tags.stream())
                        .map(LessonTagCounts::normalizeTag)
                        .filter(tag -> !tag.isEmpty())
                        .collect(Collectors.groupingBy(
                                tag -> tag,
                                TreeMap::new,
                                Collectors.counting())));
    }

    public static void main(String[] args) {
        List<Lesson> lessons = Arrays.asList(
                new Lesson("L1", Arrays.asList("Java", " FP ")),
                new Lesson("L2", Arrays.asList("java", "Streams")),
                new Lesson("L3", Collections.<String>emptyList()),
                new Lesson("L4", Arrays.asList("FP", "fp"))
        );
        Map<String, Long> counts = countTags(lessons);
        if (!Long.valueOf(3).equals(counts.get("fp"))
                || !Long.valueOf(2).equals(counts.get("java"))
                || !Long.valueOf(1).equals(counts.get("streams"))
                || counts.size() != 3) {
            throw new AssertionError(counts);
        }
        System.out.println("PASS: " + counts);
    }
}
```

Lưu `LessonTagCounts.java`, chạy:

```bash
javac -encoding UTF-8 LessonTagCounts.java
java LessonTagCounts
```

Kết quả mong đợi:

```text
PASS: {fp=3, java=2, streams=1}
```

### 25.3. Thực hành mở rộng: đếm số Lesson khác nhau theo tag

Đổi yêu cầu thành:

> Mỗi tag được đếm **tối đa một lần trong một Lesson**, kể cả nếu Lesson chứa `"FP"` và `"fp"`.

Khi đó phải đặt `distinct()` **sau normalize nhưng trong luồng tags của từng Lesson**:

```java
Map<String, Long> distinctLessonCounts = lessons.stream()
        .flatMap(lesson -> lesson.tags.stream()
                .map(LessonTagCounts::normalizeTag)
                .filter(tag -> !tag.isEmpty())
                .distinct())
        .collect(Collectors.groupingBy(
                tag -> tag,
                TreeMap::new,
                Collectors.counting()));
```

Kết quả thay thành `fp=2` (L1 và L4), `java=2`, `streams=1`. Nếu đặt `distinct()` **sau outer flatMap**, mỗi tag trên toàn bộ danh sách chỉ xuất hiện một lần và count sẽ toàn 1 — đó là **đổi cardinality ở phạm vi sai**.

### 25.4. Vì sao ví dụ này quan trọng?

Cùng các operator `map`, `filter`, `flatMap`, `distinct` và `groupingBy`, nhưng vị trí của một phép `distinct` thay đổi câu hỏi:

- **Đếm lần xuất hiện tag:** không distinct.
- **Đếm Lesson chứa tag:** distinct trong mỗi Lesson.
- **Liệt kê những tag duy nhất:** distinct toàn bộ nguồn.

Không có cách duy nhất “đúng” nếu chưa định nghĩa **đơn vị đếm**. Đây là cốt lõi của việc phân biệt một–một, một–nhiều và nhiều–một trong thiết kế báo cáo.

### 25.5. Tiêu chí nghiệm thu

Một lời giải tốt phải:

1. Viết đúng kiểu dữ liệu và cardinality của từng stage.
2. Xử lý Lesson có List rỗng.
3. Chuẩn hóa tag trước khi so sánh/trùng khóa.
4. Phân biệt tổng số **tag appearances** với tổng số **Lessons per tag**.
5. Không dùng `peek`/counter bên ngoài để thay cho collector.
6. Có test cho tag trùng trong cùng Lesson và ở hai Lesson khác nhau.
7. Định nghĩa chính sách đối với tag `null` và List đầu vào bị sửa đồng thời.

## 26. Bài tập tự kiểm tra

Các câu dưới đây yêu cầu phân biệt **hình dạng biến đổi**, **đơn vị đếm**, **phạm vi tổng hợp** và **luật kết hợp**. Hãy thử dự đoán kiểu và số lượng đầu ra trước khi xem lời giải.

**Câu 1.** “Một–một” trong bài này có đồng nghĩa với hàm **đơn ánh** trong toán học không? Cho phản ví dụ.

**Câu 2.** Với `List<Integer> xs = [3,4,5]`, `xs.stream().map(x -> x % 2)` tạo bao nhiêu output nếu được thu gom đầy đủ? Giá trị nào trùng?

**Câu 3.** `filter(x -> x>0)` thuộc hình dạng 1→1 hay 1→0..1? Với nguồn `[-2,0,3,4]`, output là gì?

**Câu 4.** Với ba Order có số dòng `[2,2,0]`, `map(Order::lines)` cho kiểu và số phần tử cấp ngoài nào?

**Câu 5.** Cũng ba Order trên, `flatMap(o -> o.lines().stream())` tạo bao nhiêu Line? Công thức tổng quát là gì?

**Câu 6.** Vì sao `map(Order::lines)` không tự biến `List<List<Line>>` thành `List<Line>`?

**Câu 7.** Nếu một Order có 0 Line, đóng góp của Order đó vào output của `flatMap` là bao nhiêu?

**Câu 8.** Với các quantity `[2,1,3,2]`, phân biệt `count()` với `sum(quantity)`.

**Câu 9.** Với amount `[1000,2000,1500,1500]`, grand total là bao nhiêu? Đây là phép biến đổi N→1 ở phạm vi nào?

**Câu 10.** Với SKU `[A,B,A,C]`, `groupingBy(sku)` có bao nhiêu nhóm? Có bao nhiêu Contribution còn trong các List nhóm?

**Câu 11.** `groupingBy(sku)` và `groupingBy(sku,counting())` khác kiểu kết quả và ý nghĩa như thế nào?

**Câu 12.** Trên `[A:1000,B:2000,A:1500]`, `Collectors.toMap(key,value)` không merge sẽ có hành vi gì?

**Câu 13.** Nếu dùng merge `(first,later)->first`, kết quả cho A là gì? Vì sao không phải phép tổng doanh thu?

**Câu 14.** Nếu dùng merge `Math::addExact` theo SKU, kết quả cho A là gì? Khi nào phép cộng báo lỗi?

**Câu 15.** `distinct()` trên danh sách SKU `[A,B,A,C]` có thể cho `[A,B,C]`. Tại sao nó không thay được `groupingBy` khi cần tổng quantity?

**Câu 16.** SKU `" a "` và `"A"` có chắc được gộp thành cùng khóa với `HashMap<String,...>` không? Nên làm gì?

**Câu 17.** `TreeMap` dùng comparator không phân biệt chữ hoa/thường có thể coi hai String khác `equals` là cùng key không? Rủi ro nào?

**Câu 18.** Một classifier của `groupingBy` trả `null`. Có nên coi null là nhóm lỗi mặc định trong Java 8 không?

**Câu 19.** `reduce(0, Integer::sum)` trên `[2,3,4]` trả gì? Nếu identity đổi thành `1` thì sao?

**Câu 20.** `reduce(Integer::max)` trên Stream rỗng trả kiểu gì và giá trị gì?

**Câu 21.** Cho `a=10,b=3,c=2`. So sánh `(a-b)-c` với `a-(b-c)`. Điều này nói gì về phép giảm dùng trừ?

**Câu 22.** Tính kết hợp và giao hoán khác nhau ra sao? Phép nối chuỗi có thuộc tính nào?

**Câu 23.** Với `Math.addExact`, tại sao cần định nghĩa miền không tràn và vì sao các amount **không âm** giúp suy luận merge?

**Câu 24.** Vì sao `LongStream.sum()` chưa đủ nếu báo cáo yêu cầu **báo lỗi khi tràn**?

**Câu 25.** `collect(toList())` trả một object List, vậy có thể gọi đây là N→1 giống phép tính tổng tiền không?

**Câu 26.** Có nên dùng `reduce(new ArrayList<>(), accumulator.add, combiner.addAll)` để xây List khi chạy parallel không? Giải thích.

**Câu 27.** Trong hai cách lọc: lọc từng dòng `amount>=2000` trước gộp và lọc tổng mỗi nhóm `sum>=2000` sau gộp, SKU A với 1000+1500 có được giữ không?

**Câu 28.** Với `m` khách hàng và `n` sản phẩm, một `flatMap` ghép tất cả cặp tạo bao nhiêu output? Vấn đề hiệu năng chính?

**Câu 29.** Join theo khóa đã index bằng Map có thể giúp giảm chi phí như thế nào so với quét toàn bộ tập đối ứng cho mỗi dòng?

**Câu 30.** `Stream.map` có bảo đảm side effect trong mapper chạy đúng một lần cho mọi phần tử khi terminal là `count()` hoặc `findFirst()` không?

**Câu 31.** Sau khi gọi `once.count()`, có thể dùng chính Stream `once` để `collect` tiếp không? Cách xử lý đúng?

**Câu 32.** `parallelStream().forEach(c -> hashMap.merge(...))` có an toàn không? Thay bằng một collection concurrent đã đủ để chứng minh đúng nghiệp vụ chưa?

**Câu 33.** Một `Optional.empty()` là kết quả của parse lỗi; hệ thống cần liệt kê mọi validation error. Có nên chỉ `filter(Optional::isPresent)` và bỏ dữ liệu lỗi không?

**Câu 34.** Java 8 có `Optional.stream()` không? Có thể mở Optional 0..1 vào Stream bằng cách nào?

**Câu 35.** Với Input 3 Order và 4 Line, thêm một Order không có Line sẽ làm thay đổi số gì và không thay đổi số gì?

**Câu 36.** Thêm một Line có quantity 3 nhưng unit price bằng 0 có làm đổi revenue, units, line count và số SKU khác nhau không?

**Câu 37.** Trong bài tag, `["Java"," FP "]`, `["java","Streams"]`, `[]`, `["FP","fp"]` cho tổng xuất hiện của `fp` và `java` là bao nhiêu?

**Câu 38.** Nếu chỉ muốn đếm **số Lesson chứa tag** (một lần tối đa mỗi Lesson), `distinct` phải được đặt ở đâu? Vì sao distinct trên toàn nguồn là sai?

**Câu 39.** Một bài toán cần **mỗi Order một tổng tiền**, không cần danh sách mọi Line. Nên flatten toàn bộ rồi bỏ Order ID, hay gộp trong từng Order rồi giữ ID? Giải thích.

**Câu 40.** Hãy nêu ít nhất sáu câu hỏi cần trả lời trước khi chọn `map`, `flatMap`, `reduce` hoặc `groupingBy` trong một báo cáo thực tế.

<details>
<summary>Đáp án và giải thích</summary>

1. Không. 1→1 ở đây nghĩa là **mỗi phần tử đầu vào sinh đúng một phần tử đầu ra**, không yêu cầu hàm đơn ánh. `x%2` cho `3` và `5` cùng output `1`.
2. Ba output `[1,0,1]`, giá trị `1` xuất hiện hai lần. `map` giữ số lần xuất hiện khi được tiêu thụ đầy đủ, không tự loại duplicate.
3. Là `1→0..1` vì mỗi input hoặc được giữ hoặc bị bỏ. Output `[3,4]`.
4. `List<List<Line>>` với **3 List con**, có độ dài `2,2,0`. Map giữ cấp ngoài.
5. **4 Line**. Tổng quát `L=Σ_i k_i` với `k_i` là số Line của Order `i`; đơn rỗng đóng góp 0.
6. Vì mapper trả một **List** và `map` đưa cả List thành một phần tử của stream bên ngoài. Muốn mở nội dung cần `flatMap` (hoặc một bước flatten riêng).
7. **0** phần tử. `flatMap` không tự phát sinh một placeholder để đại diện Order không có Line.
8. `count()=4` là **số dòng**; `sum(quantity)=8` là **số đơn vị hàng**. Không trộn hai đơn vị.
9. **6000 cent**, là một phép N→1 **trên toàn danh sách** Contribution; không phải tổng riêng mỗi SKU.
10. **3 nhóm** A,B,C, nhưng tổng các List nhóm vẫn chứa **4 Contribution**, gồm hai dòng A.
11. `groupingBy(sku)` trả `Map<String,List<Contribution>>`, giữ chi tiết theo nhóm; `groupingBy(sku,counting())` trả `Map<String,Long>`, chỉ số dòng mỗi nhóm.
12. **Ném `IllegalStateException` do khóa A trùng** theo overload không merge. Không tự ghi đè bản cũ.
13. A còn **1000** theo thứ tự duyệt ví dụ, vì nó bỏ giá trị 1500. Đây là “giữ một đại diện”, không phải aggregation của hai giao dịch.
14. A bằng **2500**. `Math.addExact` ném `ArithmeticException` nếu tổng vượt miền `long`.
15. `distinct` loại số lần xuất hiện lặp theo equality, nên không còn lượng hàng hay giá trị đóng góp của các dòng trùng. Muốn tổng quantity cần cộng theo SKU.
16. Không. String thô `" a "` và `"A"` không bằng nhau. Cần chuẩn hóa/canonicalization theo hợp đồng miền ở boundary hoặc một kiểu Sku có equality đúng.
17. Có, vì TreeMap dùng comparator xác định khóa tương đương. Nếu comparator không nhất quán với equality hoặc quy tắc domain, key có thể bị gộp bất ngờ; cần kiểm tra nghiệp vụ và migration.
18. Không. `groupingBy` Java 8 có thể ném khi classifier trả null. Nên validate, hoặc biểu diễn Unknown bằng một kiểu khóa có nghĩa; đừng giấu lỗi trong null.
19. `9`. Identity `1` cho tổng `10`, sai vì `1` không phải phần tử đơn vị phép cộng.
20. `Optional<Integer>` chứa **empty** khi Stream rỗng; không có identity max hợp lệ được chọn sẵn.
21. `(10−3)−2=5`, còn `10−(3−2)=9`. Phép trừ **không kết hợp**, không an toàn để gộp tùy cách chia nhóm trong parallel reduction.
22. Kết hợp là đổi cách đặt ngoặc không đổi kết quả; giao hoán là đổi thứ tự toán hạng không đổi kết quả. Nối chuỗi **kết hợp**, nhưng không giao hoán.
23. `Math.addExact` có thể ném khi trung gian tràn. Khi lượng/tiền không âm và tổng cuối vừa `long`, tổng của bất kỳ nhóm con nào cũng không vượt tổng cuối, giúp tính kết hợp trên miền hợp lệ; nếu tổng vượt giới hạn thì có lỗi thay vì giá trị.
24. `LongStream.sum()` dùng phép cộng long thông thường, có thể tràn theo semantics primitive mà không báo lỗi. Dùng `reduce(0L,Math::addExact)` hoặc kiểu số lớn hơn theo hợp đồng.
25. Nó trả **một container** nhưng container chứa **N phần tử** (kể cả duplicate). Về hình dạng tập hợp, nó không giống N dòng → một số tổng; phải phân biệt số object Java với số phần tử bên trong.
26. Không nên. Mutable identity và accumulator sửa object chung có thể vi phạm luật `reduce`, đặc biệt khi song song. Dùng `collect(Collectors.toList())` hoặc custom Collector có supplier/combiner đúng.
27. Lọc từng dòng: cả 1000 và 1500 bị bỏ, nên A không xuất hiện. Gộp trước rồi lọc nhóm: tổng A bằng 2500 nên A **được giữ**.
28. **`m×n` cặp**. Materialization có thể cần thời gian và bộ nhớ `O(mn)`, rất lớn khi cả hai nguồn đều lớn.
29. Có thể xây index một lần rồi lookup từng Line theo key, tránh so sánh toàn bộ `m×n` cặp. Cần xác định duplicate key, missing match và chi phí xây index.
30. Không. `findFirst` short-circuit, `count` có thể được tối ưu bỏ evaluation mapper trong trường hợp thích hợp; callback cũng có thể không chạy nếu pipeline chưa được tiêu thụ.
31. Không. Stream đã terminal xong không thể tái sử dụng; tạo Stream mới từ nguồn ổn định, vật hóa List, hoặc dùng một collector tổng hợp.
32. `HashMap` không an toàn khi nhiều worker cập nhật. Concurrent Map có thể giải quyết một phần race ở thao tác nhưng **không tự bảo đảm thứ tự, quy tắc merge, overflow, idempotency hoặc transaction**; dùng collector có contract rõ.
33. Không nếu nghiệp vụ cần báo tất cả lỗi. `Optional.empty` không giữ lý do, filter sẽ bỏ dữ liệu; nên dùng kiểu validation/Result có thông tin lỗi và chính sách tích lũy.
34. `Optional.stream()` xuất hiện từ Java 9. Trong Java 8, dùng `filter(Optional::isPresent).map(Optional::get)` hoặc `flatMap(o -> o.isPresent()?Stream.of(o.get()):Stream.empty())`.
35. Số Order tăng từ 3 lên 4; số Line/Contribution, tổng revenue, tổng units và Map SKU không đổi, nếu Order mới thật sự rỗng và không có tác dụng phụ bên ngoài.
36. Revenue không đổi; units tăng 3; line count tăng 1; số SKU khác nhau tăng nếu SKU là mã mới, còn giữ nguyên nếu SKU đã tồn tại.
37. `fp=3` vì L1 có một, L4 có hai; `java=2` vì L1 và L2 có một. `streams=1`. Chuẩn hóa rồi group.
38. `distinct()` phải nằm **trong inner stream tags của từng Lesson**, sau normalization, trước outer flatten. Distinct trên toàn bộ nguồn khiến chỉ còn một lần mỗi tag trong cả hệ thống, không đếm số Lesson chứa tag.
39. Nên tổng hợp ở phạm vi **mỗi Order** và giữ Order ID; flatten rồi bỏ ID sẽ làm mất khả năng tính báo cáo theo đơn, trừ khi đã mang provenance và group lại đúng.
40. Ví dụ: (1) Mỗi input có thể tạo 0,1,n output? (2) Có cần giữ duplicate và encounter order không? (3) Đơn vị đang đếm là dòng, item, SKU hay tiền? (4) Gộp toàn nguồn hay theo khóa? (5) Khóa được chuẩn hóa/so sánh thế nào? (6) Overflow/null/invalid input xử lý ra sao? (7) Có cần giữ provenance? (8) Có bảo đảm identity/associativity và ownership khi chạy song song không?

</details>

## 27. Ghi nhớ

- **1 → 1 (`map`):** mỗi phần tử tạo một giá trị mới. Giữ **số lần xuất hiện** khi duyệt đủ, không có nghĩa kết quả phải phân biệt (đơn ánh).
- **1 → 0..1 (`filter`):** giữ hoặc bỏ từng phần tử theo predicate. Đây không phải tổng hợp, và dữ liệu bị loại không nhất thiết là dữ liệu lỗi.
- **1 → 0..N (`flatMap`):** mở mỗi phần tử ra một tập/stream con rồi nối lại. Output có thể rỗng, bằng hoặc nhiều hơn input; chú ý provenance và nguy cơ nở `m×n`.
- **N → 1 (`reduce`):** gộp nhiều giá trị thành **một kết quả** theo phép kết hợp, cần đúng phần tử đơn vị, tính kết hợp và hợp đồng số học/lỗi.
- **N → 1 theo khóa (`groupingBy`/`toMap` merge):** mỗi SKU có một nhóm hoặc một tổng, toàn bộ output vẫn là Map **nhiều khóa**. Phân biệt **mỗi nhóm** với **toàn bộ collection**.
- **`count` khác `sum(quantity)` khác `sum(amount)`.** Nói rõ đơn vị và phạm vi tổng hợp, không coi số Order, số Line, số SKU và số đơn vị hàng là cùng một thứ.
- **Duplicate cần chính sách**. `distinct` loại lần xuất hiện; `groupingBy` giữ thành viên; `toMap` cần merge khi key trùng nếu muốn tổng hợp.
- **Thứ tự stage thay đổi nghĩa**: lọc dòng trước grouping khác lọc tổng nhóm sau grouping; distinct trong mỗi inner stream khác distinct toàn bộ nguồn.
- **Pure functions và dữ liệu bất biến giúp suy luận**. Không ghi I/O trong mapper, không sửa shared accumulator ở parallel stream, và không dựa vào số lần callback bị tối ưu.
- **Test theo những bất biến bảo toàn**: số dòng sau flatten bằng tổng độ dài collection con, tổng tiền các nhóm bằng grand total, tổng units theo SKU bằng units toàn nguồn; kiểm tra biên, lỗi và dữ liệu rỗng.

Khi gặp một pipeline mới, hãy bắt đầu bằng hai câu hỏi: **“Mỗi phần tử đầu vào tạo ra bao nhiêu phần tử đầu ra?”** và **“Nếu gộp, ta gộp những phần tử nào theo khóa/đơn vị nào?”**. Trả lời chính xác trước khi chọn `map`, `flatMap`, `reduce` hay `groupingBy` giúp thiết kế tập hợp vừa rõ nghĩa, vừa bảo toàn dữ liệu, vừa có thể được kiểm thử và tối ưu một cách có cơ sở.
