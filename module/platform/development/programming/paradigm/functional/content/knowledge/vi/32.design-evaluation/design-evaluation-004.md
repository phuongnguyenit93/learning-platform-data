# Kiểm tra các quy luật cần đúng trước khi tái cấu trúc hoặc chạy song song

## 1. Vì sao một phép biến đổi “trông tương đương” vẫn có thể sai?

Một nhóm phát triển có hàm tính tổng trên danh sách:

```java
long total = amounts.stream()
    .reduce(0L, Long::sum);
```

Họ muốn tận dụng nhiều lõi CPU:

```java
long total = amounts.parallelStream()
    .reduce(0L, Long::sum);
```

Kết quả có vẻ hiển nhiên phải giống nhau. Trong trường hợp dữ liệu không bị thay đổi, phép cộng `long` tuân ngữ nghĩa overflow Java, callback không có hiệu ứng và nguồn được dùng hợp lệ, thay đổi này có nền tảng đại số phù hợp. Nhưng nếu phép gộp được thay thành **trừ**, **tính trung bình của các trung bình**, **cộng số thực có sai số**, hoặc **cập nhật một object mutable dùng chung**, hai cách chạy có thể trả kết quả khác nhau hoặc tạo race.

Vấn đề không nằm ở từ khóa `parallel`. Vấn đề là: **phép biến đổi hiện tại có những quy luật đủ mạnh để đổi cách nhóm, đổi thứ tự thực thi hay không?**

Bài học này thuộc chương **Đánh giá thiết kế**, module **FUNCTIONAL_PROGRAMMING**. Module tập trung tư duy lập trình hàm ở mức mô hình ngôn ngữ: pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy và lazy evaluation; đồng thời học cách suy luận về tác dụng phụ, Functor/Monad và đánh đổi khi ứng dụng phong cách hàm vào phần mềm. Bài tập trung vào việc **kiểm tra luật trước khi refactor hoặc song song hóa**, thay vì chỉ đổi API rồi chờ test phát hiện lỗi.

Ví dụ dùng **Java 17** và JUnit Jupiter 5. Những phương pháp suy luận cũng áp dụng được cho Haskell, Scala, Kotlin, JavaScript, C# hoặc các ngôn ngữ khác, nhưng ngữ nghĩa cụ thể về overflow, số thực, Stream và hiệu ứng phải được đối chiếu theo từng runtime.

### Sau bài học, bạn có thể

1. Xác định **hợp đồng quan sát được** của một phép biến đổi.
2. Kiểm tra **tính thuần, tính xác định, tính kết hợp, phần tử đơn vị** và khi nào cần tính giao hoán.
3. Phân biệt các luật của `reduce` hai đối số, `reduce` ba đối số và `collect`.
4. Phát hiện công thức tổng hợp sai khi đổi cách chia/gộp dữ liệu.
5. Giải thích vì sao `double`, `Math.addExact` và shared mutable state đòi phân tích riêng.
6. Kiểm tra các luật Functor/Monad trong miền callback phù hợp.
7. Giữ ngữ nghĩa thứ tự, dừng sớm, exception, tài nguyên và tác dụng phụ qua refactor.
8. Thiết kế test theo ví dụ, luật đại số, *metamorphic relation* và so sánh tuần tự/song song.
9. Chọn giải pháp song song hóa an toàn hoặc quyết định giữ tuần tự khi chưa đủ điều kiện.
10. Lập một biên bản đánh giá thiết kế có thể review trước khi thay đổi.

## 2. “Quy luật” trong bài này nghĩa là gì?

Một **quy luật** (*law*) là một quan hệ mà các giá trị hoặc phép toán phải thỏa trong một **miền được phát biểu rõ**.

Ví dụ với phép cộng số nguyên toán học:

```text
(a + b) + c = a + (b + c)
```

Đây là **tính kết hợp**. Nó cho phép đổi cách đặt dấu ngoặc mà không đổi kết quả toán học. Một phép gấp song song có thể chia dữ liệu thành nhiều nhóm, tính từng nhóm, rồi gộp các kết quả; do đó cần tính kết hợp của phép gộp.

Nhưng với **số thực dấu phẩy động**, biểu diễn hữu hạn gây làm tròn, nên phép cộng `double` không thỏa tính kết hợp tuyệt đối theo bit. Với `Math.addExact`, phép cộng có thể **ném ngoại lệ** tại một phép cộng trung gian tùy cách nhóm, dù tổng cuối cùng có thể biểu diễn được. Vì vậy không được nói chung chung “phép cộng luôn kết hợp” mà không xác định:

- **Kiểu dữ liệu**: số nguyên toán học, `long` wraparound, `double`, `BigInteger`?
- **Miền đầu vào**: số không âm, số có thể âm, số rất lớn?
- **Khái niệm tương đương**: bằng nhau tuyệt đối, sai số cho phép, cùng loại lỗi, cùng trace hiệu ứng?
- **Điều kiện vận hành**: source có bất biến, callback có thuần, nguồn có thứ tự không?
- **Khả năng quan sát**: chỉ kết quả cuối hay cả ngoại lệ, thời điểm, lưu trữ và thứ tự tác dụng phụ?

### 2.1. Luật cần mạnh vừa đủ

Để bảo đảm **giá trị tổng** khi gom các nhóm trong một phép `reduce`, tính kết hợp và identity đúng là cốt lõi. Để bảo đảm **thứ tự gửi các lệnh thanh toán**, chỉ chứng minh phép cộng kết hợp không đủ. Để cho phép **đổi chỗ hai phép lọc**, phải quan tâm cả predicate có ném lỗi, có hiệu ứng và có phụ thuộc trạng thái không.

**Kết luận:** Chứng minh một luật không tự động chứng minh toàn bộ phép refactor đúng.

## 3. Trước khi xem code, viết bản đồ những gì phải giữ

Một thay đổi thiết kế có thể ảnh hưởng nhiều kênh quan sát:

| Trục quan sát | Câu hỏi trước khi refactor |
| --- | --- |
| Giá trị | Kết quả có cùng nội dung, cùng chính sách làm tròn? |
| Miền hợp lệ | Input nào được nhận hoặc bị từ chối? |
| Ngoại lệ | Exception nào được ném và ở nhánh nào? |
| Thứ tự | Có cần encounter order, tie-breaking, thứ tự lỗi? |
| Tác dụng phụ | Có gọi DB/API, cập nhật state, gửi event? |
| Đồng thời | Có shared mutable state hoặc data race? |
| Tính lười | Có đánh giá thêm phần tử vốn không cần đến? |
| Bộ nhớ | Có materialize nguồn hoặc giữ object lâu hơn? |
| Tài nguyên | Có file, socket, connection phải close? |
| Giao diện | Có đổi mutability, identity hoặc loại collection? |
| Hiệu năng | Tốc độ và memory có thực sự được cải thiện? |

Một bản đánh giá có thể phân biệt hai mục tiêu:

- **Bảo toàn hành vi (semantic-preserving refactor):** không đổi hợp đồng công khai.
- **Thay đổi hợp đồng có chủ đích:** ví dụ từ wraparound sang reject overflow hoặc từ trả mutable List sang immutable snapshot.

Không gọi mục tiêu thứ hai là refactor “chỉ thay cú pháp”. Khi hành vi đổi, yêu cầu và test cũng phải được phê duyệt tương ứng.

## 4. Quy luật đầu tiên: hàm có thực sự thuần không?

Hàm thuần (*pure function*) có thể được suy luận dựa trên đầu vào:

```text
f(x) = y
Cùng x, cùng điều kiện đã định → cùng y
Không làm thay đổi trạng thái quan sát được bên ngoài
```

Ví dụ:

```java
static long lineAmount(long price, int quantity) {
    return Math.multiplyExact(price, quantity);
}
```

Hàm không đọc clock, không ghi DB, không sửa caller. Trong miền không overflow, nó trả giá trị xác định; ở input overflow nó ném `ArithmeticException` một cách xác định.

Ngược lại:

```java
static long currentDiscount(long price) {
    return price > 100
        ? System.currentTimeMillis() % 10
        : 0;
}
```

không phải một hàm thuần theo mô hình nêu trên. Nếu gọi lại sau một khoảng thời gian, cùng `price` có thể trả kết quả khác. Parallel execution có thể thay thời điểm gọi và kết quả.

### 4.1. Pure không đồng nghĩa “không có biến local”

```java
static long sum(List<Long> input) {
    long total = 0L;

    for (long value : input) {
        total += value;
    }

    return total;
}
```

Biến `total` được gán lại **trong phạm vi cục bộ**, nhưng không có mutable state thoát ra bên ngoài. Với nguồn đầu vào ổn định, không có effect bên ngoài. Cần phân biệt **local mutation có đóng gói** với shared mutation bị nhiều thread quan sát.

### 4.2. Callback nhận một object mutable vẫn có thể thiếu tính ổn định

```java
record Entry(String id, java.util.List<Integer> values) {}
```

Record không deep-copy `values`. Nếu thread khác sửa List khi pipeline đang đọc, cùng tham chiếu `Entry` không bảo đảm cùng dữ liệu. Điều kiện “đầu vào bất biến trong thời gian chạy” phải được đảm bảo bằng thiết kế snapshot/ownership, không chỉ vì object bên ngoài được khai báo `final`.

## 5. Tính kết hợp: luật cần cho phép đổi cách nhóm

Một phép toán hai ngôi `⊕` có tính kết hợp nếu:

```text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
```

Ví dụ hợp lệ trên miền phù hợp:

| Phép toán | Có kết hợp? | Ghi chú |
| --- | --- | --- |
| Cộng `BigInteger` | Có | Chính xác, không tràn theo `long` |
| Ghép chuỗi | Có | Không giao hoán; chi phí hiệu năng là vấn đề riêng |
| Nối danh sách | Có | Giữ thứ tự phép nối; có chi phí copy nếu bất biến |
| `max` trên số có thứ tự | Có | Cần xử lý tập rỗng riêng |
| And/Or boolean | Có | `true`/`false` là identity |
| Trừ số nguyên | Không | Đổi dấu ngoặc đổi kết quả |
| Chia | Không | Không kết hợp nói chung |
| “Lấy trung bình hai số” | Không | Không tính trung bình nhiều phần tử đúng |
| Cộng `double` | Không tuyệt đối | Sai số làm tròn khiến khác kết quả |

Ví dụ với phép trừ:

```text
(10 - 3) - 2 = 5

10 - (3 - 2) = 9
```

Nếu thay vòng lặp trừ tuần tự bằng một phép `parallel().reduce(...)` có combiner là trừ, các cách chia/gộp có thể tạo kết quả khác nhau. **Đừng song song hóa một phép toán không kết hợp bằng cách chỉ thêm `parallel()`.**

### 5.1. Tính kết hợp không phải cùng một thứ với tính giao hoán

Tính giao hoán là:

```text
a ⊕ b = b ⊕ a
```

Ghép chuỗi **có kết hợp**:

```text
("A" + "B") + "C" = "A" + ("B" + "C")
```

nhưng **không giao hoán**:

```text
"A" + "B" != "B" + "A"
```

Đây là khác biệt quyết định khi ta muốn vừa chia nhóm để tính song song, vừa giữ **thứ tự phần tử**.

## 6. Phần tử đơn vị: xử lý đúng danh sách rỗng và các nhóm con rỗng

Phần tử `e` là **identity** cho `⊕` nếu:

```text
e ⊕ x = x
x ⊕ e = x
```

Một số ví dụ:

| Phép toán | Identity |
| --- | --- |
| Cộng | `0` |
| Nhân | `1` |
| Ghép chuỗi | `""` |
| Nối List | `[]` |
| And | `true` |
| Or | `false` |
| Hợp của hai Set | Set rỗng |

Một phép giảm kết quả cần identity cho các **phân đoạn rỗng** trong quá trình gộp, không chỉ cho toàn bộ nguồn rỗng.

### 6.1. `reduce` với identity sai không cứu được bằng test happy path

```java
int wrong = List.of(3, 5).stream()
    .reduce(1, Integer::sum);

// 9, nhưng tổng mong muốn là 8.
```

`1` không phải identity của phép cộng. Tương tự, dùng `0` cho nhân:

```java
int wrongProduct = List.of(2, 3).stream()
    .reduce(0, (a, b) -> a * b);

// 0, thay vì 6.
```

### 6.2. Identity phải là cả trái lẫn phải

Có một số phép kết hợp trông như có “giá trị khởi đầu” khi duyệt từ trái, nhưng không thỏa:

```text
e ⊕ x = x
x ⊕ e = x
```

Khi parallel reduction chia source thành các phần rồi ghép lại, không nên chỉ kiểm tra một phía. Điều kiện tổng quát của một **Monoid** là: kiểu có phép toán kết hợp và phần tử đơn vị.

## 7. Không có identity nghiệp vụ: dùng Optional thay sentinel

Giả sử hàm cần tìm **số nhỏ nhất trong danh sách**, nhưng danh sách có thể rỗng.

```java
java.util.OptionalInt min =
    values.stream()
        .mapToInt(Integer::intValue)
        .min();
```

Nếu empty, kết quả là `OptionalInt.empty()`. Một hàm tổng quát dùng `reduce(0, Integer::min)` thường sai với danh sách dương:

```java
int wrong = List.of(4, 7).stream()
    .reduce(0, Integer::min);

// 0, không phải 4.
```

Có thể dùng `Integer.MAX_VALUE` làm identity toán học cho `min` trên **toàn miền int**, vì với mọi `x` trong int, `min(MAX_VALUE,x)=x`. Nhưng nếu danh sách rỗng, trả `Integer.MAX_VALUE` dễ bị hiểu nhầm là **có dữ liệu đạt cực tiểu MAX_VALUE**. Do đó, ngay cả khi tồn tại identity kỹ thuật, **hợp đồng nghiệp vụ về sự vắng mặt** vẫn phải được thiết kế rõ.

## 8. Tính giao hoán: khi nào bắt buộc và khi nào không?

Một số phát biểu sai thường gặp:

> “Muốn chạy parallel thì phép gộp bắt buộc phải giao hoán.”

Phát biểu này **quá mạnh**. Nếu pipeline có **encounter order** và framework giữ ngữ nghĩa ordered reduction, một phép toán **kết hợp nhưng không giao hoán** như nối chuỗi vẫn có thể được gộp theo các phân đoạn giữ thứ tự.

Ví dụ:

```java
String result = List.of("A", "B", "C")
    .parallelStream()
    .reduce("", String::concat);

// Kỳ vọng theo ordered reduction: "ABC".
```

Điều kiện quan trọng là phép nối có identity và kết hợp, còn thứ tự nguồn được tôn trọng. **Tính giao hoán** trở nên cần thiết hơn nếu thiết kế cho phép các phần tử/nhóm được **tái sắp không theo encounter order**, mà vẫn muốn giữ nguyên kết quả.

### 8.1. Khi order không có bảo đảm

```java
Set<String> ids = new HashSet<>(
    List.of("A", "B", "C")
);
```

`HashSet` không hứa encounter order theo thứ tự chèn. Nếu gộp chuỗi từ nguồn này mà muốn một chuỗi chính xác như `"ABC"`, thiết kế chưa đủ: phải **đưa order thành một quy tắc** (chẳng hạn sort theo ID) hoặc chấp nhận kết quả không có thứ tự cố định.

### 8.2. Tính giao hoán không thay thế việc xử lý dữ liệu trùng

Hợp của Set và cộng số đều giao hoán, nhưng khác nhau về duplicate: `A ∪ A = A` trong Set, còn `1 + 1 = 2`. Khi thay `List` bằng `Set`, dù phép toán kết hợp và giao hoán, ta có thể làm mất **số lần xuất hiện** có ý nghĩa nghiệp vụ.

## 9. Luật cơ bản của `Stream.reduce(identity, accumulator)`

Java Stream hỗ trợ:

```java
T result = stream.reduce(
    identity,
    accumulator
);
```

Ở overload hai đối số, `accumulator` phải là phép kết hợp được phép dùng để gộp các phần tử kiểu `T`, có identity và tính kết hợp phù hợp với hợp đồng.

Ví dụ:

```java
long total = List.of(10L, 20L, 30L)
    .parallelStream()
    .reduce(0L, Long::sum);

// 60L
```

Một cách hình dung parallel:

```text
[10, 20, 30, 40]
       │
       ├── [10, 20] → 30
       │
       └── [30, 40] → 70
                    │
                    ▼
                30 + 70 = 100
```

Nếu nguồn bị phân chia khác, các dấu ngoặc có thể khác. Luật kết hợp cho phép bỏ qua sự khác biệt đó **trong miền đã chứng minh**.

### 9.1. Đừng đổi dấu trừ rồi giữ nguyên identity

```java
int result = List.of(10, 3, 2)
    .parallelStream()
    .reduce(0, (a, b) -> a - b);
```

Phép trừ không kết hợp, và `0` không là identity hai phía của phép trừ. Kết quả không được bảo vệ bởi hợp đồng reduction; test một lần thấy đúng số nào đó cũng không tạo bằng chứng.

### 9.2. Không dùng `reduce` để ép side effect

```java
AtomicInteger calls = new AtomicInteger();

int sum = numbers.parallelStream().reduce(
    0,
    (a, b) -> {
        calls.incrementAndGet();
        return a + b;
    }
);
```

Biến `calls` không phải thành phần của kết quả toán học. Cách phân đoạn và số lần gọi accumulator là chi tiết thực thi; không nên đòi count cố định hay dùng nó để ghi nghiệp vụ. Kiểm tra tính đúng của `sum`, còn nếu cần đo công việc thực thi, sử dụng instrumentation riêng với mục tiêu đo rõ.

## 10. Overload ba đối số của `reduce` cần thêm luật tương thích

Java có overload:

```java
U result = stream.reduce(
    U identity,
    BiFunction<U, ? super T, U> accumulator,
    BinaryOperator<U> combiner
);
```

Nó cho phép kiểu tích lũy `U` khác kiểu phần tử `T`. Đổi lại, ta phải kiểm tra **ba nhóm điều kiện**:

1. **Identity cho combiner**: `combine(e,u)=u` và `combine(u,e)=u`.
2. **Combiner kết hợp**: `combine(combine(a,b),c)=combine(a,combine(b,c))`.
3. **Tương thích accumulator–combiner**: kết quả tích lũy thêm một `t` vào `u` phải khớp với việc gộp `u` và tích lũy `t` từ identity.

Viết dưới dạng luật:

```text
combine(u, accumulate(e, t))
    =
accumulate(u, t)
```

Ở đây `e` là identity và `u` là giá trị tích lũy hợp lệ. Các hàm còn phải **không gây can nhiễu nguồn** (*non-interfering*) và **không phụ thuộc trạng thái mutable dùng chung** (*stateless* theo hợp đồng Stream).

### 10.1. Ví dụ tính tổng độ dài chuỗi

```java
int totalLength = List.of(
    "Java", "FP", "Streams"
).parallelStream().reduce(
    0,
    (sum, text) -> sum + text.length(),
    Integer::sum
);

// 4 + 2 + 7 = 13
```

Kiểu phần tử là `String`, kiểu tích lũy là `Integer`. Với tổng nằm trong miền không gây vấn đề số học theo hợp đồng bài, identity 0, phép cộng kết hợp và tương thích.

### 10.2. Ví dụ phá luật tương thích

```java
int wrong = List.of("A", "BB", "CCC")
    .parallelStream().reduce(
        0,
        (sum, text) -> sum + text.length(),
        (left, right) -> left * right
    );
```

`accumulator` cộng độ dài nhưng `combiner` nhân các subtotal. Hai phép toán **không tương thích**. Kết quả có thể phụ thuộc cách chia nhóm; việc code biên dịch không có nghĩa reduction hợp lệ.

## 11. Chứng minh luật bằng trường hợp đơn vị và phân đoạn nhỏ

Trước khi chạy benchmark trên hàng triệu phần tử, tạo các nhóm nhỏ để suy luận:

```text
Input = [a, b, c]

Reduction tuần tự:
    acc(acc(acc(e,a),b),c)

Một cách chia:
    combine(
        acc(acc(e,a),b),
        acc(e,c)
    )

Một cách chia khác:
    combine(
        acc(e,a),
        acc(acc(e,b),c)
    )
```

Với phép cộng đúng:

```text
e = 0
acc(s,x) = s + x
combine(s1,s2) = s1 + s2
```

các cây gộp tương đương về giá trị trong miền đã định.

Với phép tính sai:

```text
acc(s,x) = (s + x) / 2
combine(a,b) = (a+b)/2
```

kết quả phụ thuộc số phần tử trong nhóm và cách chia nhóm. Một test với List một phần tử rất dễ không phát hiện được.

### 11.1. Test tốt nhất thường là nhóm có kích thước 0, 1, 2, 3

Trước tiên thử:

- Rỗng.
- Một phần tử.
- Hai phần tử.
- Ba phần tử có giá trị khác nhau.
- Một phân đoạn rỗng và một phân đoạn không rỗng.
- Thứ tự đảo và phần tử lặp.
- Biên số học gần giới hạn kiểu.

Nếu luật đã sai ở ba phần tử, không cần chạy parallel 1 triệu phần tử để “chứng minh” nó sai.

## 12. Sai lầm phổ biến: dùng accumulator mutable trong `reduce`

Đoạn sau **không phải cách gom List an toàn**:

```java
List<Integer> result = numbers.parallelStream().reduce(
    new ArrayList<Integer>(),
    (list, value) -> {
        list.add(value);
        return list;
    },
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
```

Vấn đề chính:

- Identity được cấp vào là **một object mutable**, không phải một giá trị đơn vị có ngữ nghĩa bất biến.
- Nhiều nhánh có thể tương tác với cùng object identity hoặc trạng thái aliasing không hợp lệ.
- Accumulator/combiner sửa chính object kết quả, vi phạm cách suy luận cho `reduce`; có thể race, lặp phần tử hoặc hỏng dữ liệu.
- Điều kiện reduction không được bảo vệ chỉ vì có `ArrayList` và `addAll`.

**Không dùng mutable reduction với `reduce` kiểu này.**

### 12.1. Cách đúng: `collect` quản lý container tích lũy

```java
List<Integer> result = numbers.parallelStream()
    .collect(
        ArrayList::new,
        List::add,
        List::addAll
    );
```

Ba callback:

1. `supplier`: tạo **container riêng** cho lần tích lũy.
2. `accumulator`: đưa một phần tử vào container.
3. `combiner`: gộp hai container.

Đây là API **mutable reduction được thiết kế riêng**, khác overload ba tham số của `reduce`. Không chia sẻ một instance container toàn cục giữa các worker, và không đánh dấu collector là `CONCURRENT` nếu accumulator không hỗ trợ cập nhật cùng container từ nhiều thread.

## 13. Luật của Collector: supplier, accumulator, combiner và finisher

Một `Collector<T,A,R>` có:

```text
supplier   : () → A
accumulate : (A,T) → void
combine    : (A,A) → A
finish     : A → R
```

Với mutable accumulator, luật không còn là equality đơn giản của object identity. Ta quan tâm **tương đương ở kết quả hoàn thiện** sau khi đưa cùng chuỗi phần tử vào container qua những cách chia/gộp hợp lệ.

### 13.1. Identity của container

Tạo accumulator trống `e` và accumulator `a` đã chứa dữ liệu:

```text
finish(combine(a,e)) ≡ finish(a)

finish(combine(e,a)) ≡ finish(a)
```

Ký hiệu `≡` là tương đương theo **contract kết quả**, không nhất thiết là cùng reference.

### 13.2. Kết hợp theo các cây gộp

```text
finish(combine(combine(a,b),c))
    ≡
finish(combine(a,combine(b,c)))
```

Phải tránh dùng **chính các accumulator mutable cũ** trong hai phép thử rồi để lần gộp trước sửa trạng thái của lần thử sau. Tạo **các bản accumulator độc lập** từ cùng dữ liệu trước mỗi phép so sánh.

### 13.3. Tính tương thích với việc nhận phần tử

Nếu `accept(e,t)` tạo trạng thái tương đương với một accumulator nhận một phần tử, việc ghép trạng thái đó vào `a` phải bằng việc trực tiếp thêm `t` vào `a`, khi thứ tự và kiểu dữ liệu cho phép.

### 13.4. Characteristics không phải annotation trang trí

- `CONCURRENT` đòi accumulator hỗ trợ việc nhiều thread cập nhật container kết quả tương ứng an toàn và đúng.
- `UNORDERED` chỉ nên dùng nếu kết quả không phụ thuộc encounter order.
- `IDENTITY_FINISH` chỉ phù hợp khi kết quả `R` thực sự chính là kiểu accumulator `A` theo hợp đồng finisher.

Khai báo sai có thể khiến Stream framework thực thi theo những giả định mà collector không đáp ứng.

## 14. Phép tính trung bình: trung bình của trung bình là bẫy

Giả sử danh sách: `[2, 4, 100]`.

Trung bình đúng:

```text
(2 + 4 + 100) / 3 = 35.333...
```

Nếu gộp lần lượt bằng phép `avg(a,b) = (a+b)/2`:

```text
avg(avg(2,4),100)
    = avg(3,100)
    = 51.5
```

Gộp theo nhóm khác:

```text
avg(2,avg(4,100))
    = avg(2,52)
    = 27
```

Phép “lấy trung bình hai giá trị” **không kết hợp**, nên không phải combiner đúng cho average của nhiều phần tử.

### 14.1. Dùng một summary có đủ thông tin

Thay một số `average` bằng cặp:

```text
Summary(sum, count)
```

Phép gộp:

```text
combine(
    Summary(s1,n1),
    Summary(s2,n2)
)
=
Summary(s1+s2, n1+n2)
```

Identity:

```text
Summary(0,0)
```

Chỉ tính average ở cuối:

```text
average = sum / count     nếu count > 0
average = missing         nếu count = 0
```

Đây là một **phép tổng hợp có thể chia/gộp**, nếu kiểu số và luật cộng được lựa chọn phù hợp.

## 15. Định nghĩa summary chính xác bằng `BigInteger`

Trong Java 17, ta có thể tránh overflow của tổng bằng `BigInteger`:

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.MathContext;
import java.util.Optional;

record IntSummary(
    BigInteger sum,
    long count
) {
    IntSummary {
        java.util.Objects.requireNonNull(sum);
        if (count < 0) {
            throw new IllegalArgumentException("negative count");
        }
    }

    static IntSummary empty() {
        return new IntSummary(BigInteger.ZERO, 0L);
    }

    static IntSummary single(long value) {
        return new IntSummary(
            BigInteger.valueOf(value),
            1L
        );
    }

    IntSummary combine(IntSummary other) {
        return new IntSummary(
            sum.add(other.sum),
            Math.addExact(count, other.count)
        );
    }

    Optional<BigDecimal> average() {
        if (count == 0L) {
            return Optional.empty();
        }

        BigDecimal total = new BigDecimal(sum);
        BigDecimal n = BigDecimal.valueOf(count);

        return Optional.of(
            total.divide(n, MathContext.DECIMAL64)
        );
    }
}
```

Phần **tổng** được tính chính xác bằng BigInteger. Phần average dùng `MathContext.DECIMAL64` và chỉ làm tròn **một lần ở bước cuối**. Nếu nghiệp vụ cần decimal chính xác tới một scale cụ thể, phải chọn `RoundingMode`/scale phù hợp thay vì coi DECIMAL64 là quy tắc tiền tệ mặc định.

### 15.1. Count vẫn có miền số

`Math.addExact(count,other.count)` báo overflow thay vì wraparound. Nếu số phần tử thật có thể nhiều hơn `Long.MAX_VALUE`, kiểu `long` không còn đủ để biểu diễn count; cần thay cả mô hình. Với một `List` Java thông thường, kích thước đầu vào thực tế nhỏ hơn giới hạn `int`; nhưng khi dữ liệu đến từ luồng phân tán nhiều ngày, giả định đó không còn hiển nhiên.

## 16. Một quy luật đúng về số học có thể sai về lỗi runtime

Xét:

```java
long a = Long.MAX_VALUE;
long b = 1L;
long c = -1L;
```

Về số nguyên toán học:

```text
(a + b) + c = a + (b + c) = Long.MAX_VALUE
```

Nhưng trong Java khi dùng `Math.addExact`:

```java
// Ném ArithmeticException tại MAX_VALUE + 1:
// long left = Math.addExact(
//     Math.addExact(a, b), c
// );

long right = Math.addExact(
    a,
    Math.addExact(b, c)
);

// right == Long.MAX_VALUE
```

Cách nhóm trái ném overflow, cách nhóm phải không ném. Do đó `Math.addExact` là **phép toán từng phần** (partial operation) trên `long`, không thỏa luật kết hợp theo quan sát “có ném lỗi hay không” trên toàn bộ miền long.

### 16.1. Miền đủ an toàn

Nếu mọi số cộng đều **không âm** và tổng cuối `<= Long.MAX_VALUE`, mọi tổng con không vượt tổng cuối; phép cộng exact có thể gộp lại theo các nhóm mà không overflow. Với dữ liệu có số âm và dương bù trừ, điều kiện “tổng cuối nằm trong long” **không đủ** để bảo đảm mọi nhóm trung gian an toàn.

### 16.2. Hai chính sách phải được phân biệt

- **Tổng chính xác và từ chối vượt long ở bất kỳ bước tính quy định nào:** cần quy định cách đánh giá và miền cho phép.
- **Tổng toán học chính xác rồi kiểm tra phạm vi cuối:** tính bằng `BigInteger` và chỉ chuyển về `long` sau khi tổng đã hoàn tất.

Hai chính sách này có thể khác nhau với input `[Long.MAX_VALUE,1,-1]`. Không được tự đổi chính sách thứ nhất sang thứ hai trong một refactor được mô tả là “không đổi behavior”.

## 17. Phép cộng `long` wraparound: kết hợp về bit nhưng có thể sai nghiệp vụ

Java số nguyên primitive có hành vi overflow theo kiểu số nguyên cố định. Với `long`, phép cộng thông thường `+` vận hành theo số học modulo \(2^{64}\); vì vậy **kết hợp và giao hoán về kết quả bit**:

```text
(a + b) + c
    ==
a + (b + c)
```

vẫn đúng theo ngữ nghĩa overflow của phép cộng primitive Java `long`.

Nhưng điều đó **không có nghĩa tổng tiền đúng**.

```java
long total = Long.MAX_VALUE + 1L;
// total == Long.MIN_VALUE
```

Một phép toán có thể **đủ luật để parallel hóa** nhưng lại **vi phạm hợp đồng nghiệp vụ**, nếu nghiệp vụ muốn tổng toán học chính xác. Việc đánh giá thiết kế gồm hai câu hỏi riêng:

1. Có thể thay cách nhóm mà giữ cùng kết quả theo ngữ nghĩa hiện tại?
2. Ngữ nghĩa hiện tại có thật sự đáp ứng yêu cầu sản phẩm?

Đừng dùng luật đại số để hợp thức hóa một chính sách overflow vốn đã sai.

## 18. `double`: phép cộng có sai số và có thể đổi kết quả theo cách nhóm

`double` dùng biểu diễn dấu phẩy động hữu hạn và làm tròn. Ví dụ:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0
```

Trong phép tính thứ hai, `b + c` có thể làm tròn về `-1e16`, khiến `1.0` biến mất.

Với `parallelStream().sum()` hoặc một collector tính tổng `double`, cách chia/gộp có thể ảnh hưởng sai số. Không nên viết test yêu cầu **bitwise equality** giữa mọi cách parallel reduction nếu hợp đồng số học cho phép kết quả xấp xỉ.

### 18.1. Chọn mức tương đương phù hợp

Có thể đặt yêu cầu:

```text
|actual - expected| <= absoluteTolerance
```

hoặc:

```text
|actual - expected|
    <= max(absoluteTolerance,
           relativeTolerance * magnitude)
```

Nhưng tolerance phải dựa trên **đơn vị đo, độ lớn, sai số tích lũy chấp nhận được**. Không chọn `1e-6` tùy tiện cho mọi phép tính.

### 18.2. NaN, infinity và signed zero

`double` còn có:

- `Double.NaN`.
- `Double.POSITIVE_INFINITY`/`NEGATIVE_INFINITY`.
- `+0.0` và `-0.0`.

Các giá trị này cần chính sách rõ nếu domain yêu cầu số hữu hạn. `Double.NaN == Double.NaN` theo toán tử `==` là false; một số kiểu so sánh object có ngữ nghĩa khác. Đừng đặt phép gộp hay comparator trên miền “số thực bình thường” rồi bỏ quên NaN/infinity ở biên dữ liệu.

### 18.3. Tiền không nên dựa vào double nếu cần chính xác tuyệt đối

Dùng số nguyên đơn vị nhỏ nhất (như cent) hoặc `BigDecimal` theo scale/rounding policy. Nhưng `BigDecimal` có `MathContext` làm tròn **trong mỗi phép tính** vẫn có thể cho kết quả phụ thuộc cách nhóm. Nếu muốn tổng chính xác, dùng phép cộng không làm tròn ở các bước trung gian rồi áp dụng rounding theo hợp đồng tại điểm cuối.

## 19. Refactor `map`: luật hợp thành cần hàm thuần và tổng

Với hai hàm thuần:

```text
f : A → B
g : B → C
```

ta mong đợi:

```text
xs.map(f).map(g)
    ≡
xs.map(x -> g(f(x)))
```

Khi cùng thứ tự phần tử, không có side effect hay exception ngoài contract, hai pipeline tạo cùng các giá trị.

Ví dụ:

```java
List<String> resultA = values.stream()
    .map(String::strip)
    .map(String::toLowerCase)
    .toList();

List<String> resultB = values.stream()
    .map(value ->
        value.strip().toLowerCase()
    )
    .toList();

assertEquals(resultA, resultB);
```

### 19.1. Phải xét miền null

Nếu `values` có phần tử `null`, cả hai phiên bản cụ thể sẽ ném NPE khi xử lý null; nhưng việc thay thứ tự, thêm filter hoặc vật liệu hóa trung gian có thể ảnh hưởng thời điểm lỗi. Nếu hợp đồng cấm null, viết precondition rõ; nếu chấp nhận null, chọn phép chuyển đổi có nghĩa với null.

### 19.2. Callback có effect phá điều kiện refactor “an toàn tuyệt đối”

```java
.map(value -> {
    audit.record(value);
    return value.strip();
})
```

Khi gộp, tách hoặc chuyển pipeline sang parallel, thứ tự và số lần `audit.record` có thể thay. Chứng minh cùng List kết quả không đồng nghĩa cùng audit trace.

## 20. Refactor `filter`: gộp predicate khác đảo thứ tự predicate

Với predicate thuần, xác định và tổng:

```text
filter(p).filter(q)
    ≡
filter(x -> p(x) && q(x))
```

trên cùng nguồn theo phép chọn phần tử.

Ví dụ:

```java
List<Integer> a = numbers.stream()
    .filter(n -> n > 0)
    .filter(n -> n % 2 == 0)
    .toList();

List<Integer> b = numbers.stream()
    .filter(n -> n > 0 && n % 2 == 0)
    .toList();
```

Khi `p` và `q` thuần, không ném và không phụ thuộc trạng thái, kết quả bằng nhau.

**Nhưng việc đảo thứ tự**:

```text
filter(p).filter(q)
    vs
filter(q).filter(p)
```

có thể khác về số lần callback được gọi, thời điểm lỗi và chi phí. Nếu `q` giả định `p` đã lọc các giá trị không hợp lệ, đảo thứ tự có thể ném exception mới.

### 20.1. Phản ví dụ lỗi chia cho zero

```java
List<Integer> values = List.of(0, 2, 4);

List<Integer> safe = values.stream()
    .filter(n -> n != 0)
    .filter(n -> 10 / n > 2)
    .toList();
```

Đổi thứ tự hai filter khiến predicate `10 / n` chạy với `n = 0`, ném `ArithmeticException`. Không thể biện hộ bằng “điều kiện AND giao hoán” khi các predicate là **phép toán từng phần có thể ném lỗi**.

## 21. Luật phân phối qua phép nối danh sách

Với phép `map(f)` có hàm thuần và tổng:

```text
map(f, xs ++ ys)
    =
map(f, xs) ++ map(f, ys)
```

Đây là một *metamorphic relation* hữu ích để kiểm tra việc chia nguồn thành hai phân đoạn rồi biến đổi.

Ví dụ:

```java
List<Integer> left = List.of(1, 2);
List<Integer> right = List.of(3);

List<Integer> together = Stream.concat(
    left.stream(),
    right.stream()
).map(n -> n * 2).toList();

List<Integer> separately = Stream.concat(
    left.stream().map(n -> n * 2),
    right.stream().map(n -> n * 2)
).toList();

assertEquals(together, separately);
```

Tương tự, `filter` với predicate thuần phân phối qua phép nối danh sách.

### 21.1. Không áp dụng luật này cho mọi operation

`sorted(xs ++ ys)` **không bằng** `sorted(xs) ++ sorted(ys)` nói chung. Hai danh sách đã sắp riêng khi nối lại có thể chưa được sắp toàn cục.

Ví dụ:

```text
xs = [3, 1]  → sorted(xs) = [1, 3]
ys = [2]     → sorted(ys) = [2]

sorted(xs ++ ys) = [1, 2, 3]
sorted(xs) ++ sorted(ys) = [1, 3, 2]
```

Do đó, muốn parallelize sort phải có thuật toán **merge hai dãy đã sắp** đúng, không chỉ nối kết quả con.

## 22. Một luật đổi giai đoạn chỉ đúng khi precondition được giữ

Xét pipeline:

```java
data.stream()
    .filter(p)
    .map(f)
```

Muốn đảo thành:

```java
data.stream()
    .map(f)
    .filter(q)
```

ta cần một quan hệ bảo đảm:

```text
p(x)  ⇔  q(f(x))
```

trên miền đầu vào và phép `f` phải có nghĩa với cả những input sẽ bị `p` loại ở bản cũ nếu `f` chạy trước.

Ví dụ `f` parse chuỗi thành số nguyên có thể ném lỗi, còn `p` loại chuỗi rỗng:

```java
List<String> values = List.of("", "10");

// Bản gốc: loại rỗng rồi parse.
List<Integer> good = values.stream()
    .filter(s -> !s.isBlank())
    .map(Integer::parseInt)
    .toList();
```

Đổi `map(Integer::parseInt)` lên trước sẽ cố parse `""` và ném lỗi. Không chỉ cần equivalence của predicate về giá trị; còn cần **điều kiện xác định của từng stage**.

## 23. Quy luật Functor: identity và composition

Một Functor cung cấp cơ chế `map` biến đổi giá trị mà giữ cấu trúc ngữ cảnh. Hai luật thường xét:

**Identity**

```text
fa.map(identity) = fa
```

**Composition**

```text
fa.map(f).map(g)
    = fa.map(x -> g(f(x)))
```

Với `Optional` trong Java:

```java
Optional<Integer> some = Optional.of(7);
Optional<Integer> none = Optional.empty();

assertEquals(
    some,
    some.map(java.util.function.Function.identity())
);

assertEquals(
    none,
    none.map(java.util.function.Function.identity())
);
```

### 23.1. Phải test cả Some và None

Nếu chỉ thử `Optional.of(7)`, một implementation lỗi bỏ mất nhánh empty có thể không bị phát hiện. Dùng cả `Optional.empty()` để kiểm tra luật trên phần tử thiếu.

### 23.2. Luật không cho phép callback tùy tiện

Trong Java, `Optional.map` có cơ chế chuyển mapper trả `null` thành `Optional.empty()`. `Optional.flatMap` không cho callback trả null. Vì thế, các luật trừu tượng phải được phát biểu **trên phạm vi hàm thuần, tổng, non-null phù hợp với contract**.

Một callback ghi log, đọc clock, sửa biến ngoài hoặc ném exception theo trạng thái có thể phá tương đương theo hiệu ứng dù giá trị output trùng nhau.

## 24. Quy luật Monad: ba luật của `flatMap`

Với kiểu ngữ cảnh có `pure` và `flatMap`, các luật phổ biến là:

**Left identity**

```text
pure(a).flatMap(f) = f(a)
```

**Right identity**

```text
m.flatMap(pure) = m
```

**Associativity**

```text
m.flatMap(f).flatMap(g)
    =
m.flatMap(x -> f(x).flatMap(g))
```

Ví dụ Optional:

```java
java.util.function.Function<Integer, Optional<Integer>>
    halfIfEven = n -> n % 2 == 0
        ? Optional.of(n / 2)
        : Optional.empty();

java.util.function.Function<Integer, Optional<String>>
    label = n -> Optional.of("n=" + n);

Optional<Integer> m = Optional.of(8);

Optional<String> left = m
    .flatMap(halfIfEven)
    .flatMap(label);

Optional<String> right = m.flatMap(n ->
    halfIfEven.apply(n).flatMap(label)
);

assertEquals(left, right);
```

### 24.1. Nhánh thiếu giá trị là trọng tâm

Hãy test cả `m = Optional.empty()`, `m = Optional.of(8)` và `m = Optional.of(7)` (hàm `halfIfEven` trả empty). Không suy ra luật chỉ từ happy path toàn Success.

### 24.2. Luật Monad không tạo phép cộng lỗi tự động

`flatMap` cho phép bước tiếp theo **phụ thuộc giá trị thành công trước đó**. Với kiểu Result/Validation, điều này thường có ngữ nghĩa fail-fast. Nếu mục tiêu là **tích lũy lỗi độc lập**, cần Applicative và phép gộp lỗi có tính kết hợp. Không đánh đồng hai loại luật.

## 25. Applicative tích lũy lỗi: phép gộp lỗi cũng cần luật

Một `Validation<T>` có `Success(value)` hoặc `Failure(errors)` có thể kết hợp hai kết quả độc lập:

```text
map2(Success(a), Success(b), f)
    = Success(f(a,b))

map2(Failure(e1), Failure(e2), f)
    = Failure(e1 ++ e2)
```

Nếu phép `++` dùng để nối lỗi không kết hợp, việc nhóm các kiểm tra qua `map3`/`map4` có thể đổi danh sách lỗi.

### 25.1. Thứ tự lỗi có thể là contract

```text
[name.required] ++ [email.invalid]
    = [name.required, email.invalid]
```

và đảo vế cho danh sách khác. Danh sách lỗi có thứ tự là phép gộp **kết hợp nhưng không giao hoán**. Nếu chạy các validator độc lập song song, cần **trả lại lỗi theo thứ tự trường chuẩn**, không đơn giản lấy thứ tự hoàn thành của các Future.

### 25.2. Lỗi phụ thuộc không thể sinh từ giá trị chưa có

Nếu kiểm tra province cần country đã được parse, phép kiểm tra province–country không thể chạy như một nhánh hoàn toàn độc lập. Ta dùng Applicative cho kiểm tra độc lập, sau đó `flatMap/andThen` cho điều kiện phụ thuộc. Quy luật của combinator phải khớp **đồ thị phụ thuộc dữ liệu thực tế**.

## 26. Quy luật không xóa tác dụng phụ: functional core và imperative shell

Một mô hình hữu ích:

```text
Input
  │
  ▼
Imperative shell
  │ read/store/network/time
  ▼
Stable snapshot
  │
  ▼
Functional core
  │ map/filter/fold/combine
  ▼
Pure result
  │
  ▼
Imperative shell
  │ persist/publish/respond
  ▼
Observed effects
```

Trong functional core, ta có thể áp dụng luật kết hợp và hợp thành sau khi xác định miền dữ liệu. Trong shell, thứ tự effect có thể có ý nghĩa nghiệp vụ: **lưu đơn thành công rồi mới phát event**, **không thanh toán hai lần**, **không gửi email khi validation thất bại**.

### 26.1. Không dùng `parallelStream` thay một hàng đợi lệnh cần thứ tự

```java
orders.parallelStream()
    .forEach(order -> paymentGateway.charge(order));
```

Ngay cả khi xử lý mỗi Order độc lập về dữ liệu, `charge` là một **tác dụng phụ bên ngoài** với giới hạn rate, timeout, retries và ràng buộc thứ tự/idempotency. Song song hóa đơn giản có thể tạo hành vi mới. Bất kỳ việc chạy đồng thời có chủ đích nào cũng cần cơ chế điều phối/transaction/idempotency và giới hạn tải riêng.

**Luật cộng tiền không phải luật về thanh toán.**

## 27. Mutation, aliasing và data race: một phép cộng đúng vẫn có thể cho tổng sai

Một phản ví dụ:

```java
long[] total = {0L};

values.parallelStream().forEach(value ->
    total[0] += value
);
```

`total[0] += value` không phải atomic read-modify-write. Các thread có thể đọc giá trị cũ cùng lúc, ghi đè nhau, tạo kết quả sai. Tính kết hợp của phép cộng **không chữa được race trên accumulator**.

Tương tự:

```java
List<Integer> collected = new ArrayList<>();

values.parallelStream().forEach(collected::add);
```

`ArrayList` không an toàn khi nhiều thread cùng cập nhật. Kết quả có thể thiếu/hỏng phần tử hoặc sinh lỗi. Thay bằng synchronized list chỉ giải quyết một phần an toàn truy cập, **không tự bảo đảm encounter order** hoặc hiệu năng.

### 27.1. Cách an toàn hơn

```java
long total = values.parallelStream()
    .mapToLong(Long::longValue)
    .sum();
```

hoặc:

```java
List<Long> copy = values.parallelStream()
    .toList();
```

Khi nguồn là List có thứ tự, `toList()` trả List theo encounter order của Stream và không cho phép sửa cấu trúc. Không tự động suy rằng các object phần tử lồng bên trong là immutable.

## 28. Non-interference: nguồn không được thay trong lúc đang duyệt

Đoạn sau có rủi ro:

```java
List<Integer> values = new ArrayList<>(
    List.of(1, 2, 3)
);

values.stream()
    .peek(n -> {
        if (n == 2) {
            values.add(4);
        }
    })
    .forEach(System.out::println);
```

Việc sửa source khi pipeline đang duyệt vi phạm điều kiện non-interference đối với nguồn thông thường và có thể dẫn đến `ConcurrentModificationException` hoặc hành vi không được bảo đảm.

Đổi vòng lặp sang Stream không có nghĩa phép biến đổi được phép vừa duyệt vừa sửa cùng collection.

### 28.1. Thiết kế dữ liệu đầu vào bất biến

Một snapshot:

```java
List<Integer> snapshot = List.copyOf(values);

long total = snapshot.parallelStream()
    .mapToLong(Integer::longValue)
    .sum();
```

giúp giữ cấu trúc List ổn định. Nếu phần tử là entity mutable, `List.copyOf` không sao chép sâu nội dung bên trong; cần snapshot kiểu giá trị hoặc chính sách ownership phù hợp.

## 29. Tính lười và short-circuit: refactor có thể đánh giá thêm dữ liệu

Xem:

```java
Optional<Integer> result = values.stream()
    .map(Parser::parse)
    .findFirst();
```

Nếu List có phần tử đầu parse được và một phần tử sau lỗi, pipeline có thể trả giá trị đầu mà **không parse phần tử sau**.

Nếu thay bằng:

```java
List<Integer> parsed = values.stream()
    .map(Parser::parse)
    .toList();

Optional<Integer> result =
    parsed.stream().findFirst();
```

bản mới duyệt toàn bộ nguồn và có thể ném exception ở phần tử sau. Hai pipeline **khác về error semantics** dù trên input “đều tốt” kết quả có vẻ giống.

### 29.1. Đừng đưa side effect bắt buộc vào `peek`

```java
long count = values.stream()
    .peek(value -> audit.record(value))
    .count();
```

Đối với nguồn mà số phần tử đã biết, `count()` có thể không cần duyệt các phần tử và được phép không gọi `peek`. Ghi audit là hành vi nghiệp vụ bắt buộc, không nên đặt trong giai đoạn mà Stream có quyền bỏ qua.

## 30. Ngoại lệ trong parallel Stream: loại lỗi và lỗi “đầu tiên” cần xem lại

Một phép biến đổi có thể ném lỗi cho nhiều phần tử:

```java
static int parsePositive(String text) {
    int value = Integer.parseInt(text);

    if (value <= 0) {
        throw new IllegalArgumentException(
            "must be positive"
        );
    }

    return value;
}
```

Với nguồn `["bad", "-1", "10"]`, pipeline tuần tự thường gặp phần tử `"bad"` trước. Trong một pipeline parallel, nhiều task có thể gặp lỗi ở các phần tử khác nhau và đường truyền exception có thể khác.

Nếu hợp đồng yêu cầu **báo lỗi của phần tử đầu tiên theo thứ tự nguồn**, không nên phụ thuộc vào exception bị ném từ parallel mapper để thỏa yêu cầu ấy. Thay vào đó, có thể dùng phép validation trả **lỗi có index** rồi gộp theo quy tắc chọn index nhỏ nhất hoặc gom tất cả lỗi theo thứ tự.

### 30.1. “Cùng ném một lỗi nào đó” không luôn đủ

Một API đăng ký tài khoản có thể cam kết mã lỗi chính xác; một batch importer có thể yêu cầu chỉ ra dòng nào hỏng. Khi đánh giá parallelization, kiểm tra:

- Kiểu và mã lỗi.
- Dòng/field liên quan.
- Nguyên nhân/chaining nếu công khai.
- Có hoàn thành side effect nào trước khi lỗi không.
- Chính sách hủy các task còn lại.

Không tự khẳng định mọi cách chạy song song ném **chính cùng một exception instance hoặc message đầu tiên**.

## 31. `findFirst`, `findAny` và thứ tự nguồn

`findFirst` có nghĩa “phần tử đầu tiên” đối với Stream có encounter order. `findAny` được phép chọn một phần tử phù hợp bất kỳ; nó hữu ích khi không cần thứ tự xác định.

```java
List<Integer> values = List.of(8, 3, 5);

Optional<Integer> first = values
    .parallelStream()
    .findFirst();

// Optional.of(8)
```

Nếu thay `findFirst` bằng `findAny` để cải thiện tốc độ, một kết quả như 3 hoặc 5 cũng có thể hợp lệ với `findAny`, **nhưng khác hợp đồng “đầu tiên”**.

### 31.1. Tie-breaking cũng là order rule

Nếu nghiệp vụ cần sản phẩm giá rẻ nhất và khi bằng giá thì lấy ID nhỏ nhất, nên viết comparator:

```java
record Product(String id, long price) {}

var comparator = Comparator
    .comparingLong(Product::price)
    .thenComparing(Product::id);

Optional<Product> cheapest = products.stream()
    .min(comparator);
```

Không dựa vào thứ tự vô tình của `HashMap` hoặc thời điểm worker xử lý phần tử.

## 32. Khi nào đổi sang unordered là an toàn?

`stream.unordered()` thông báo rằng pipeline có thể bỏ ràng buộc encounter order. Điều này có thể giúp một số thao tác trên parallel Stream tối ưu hơn, nhưng chỉ phù hợp nếu kết quả **không phụ thuộc thứ tự**.

Ví dụ đếm số phần tử thỏa điều kiện thuần:

```java
long count = values.parallelStream()
    .unordered()
    .filter(n -> n > 0)
    .count();
```

Nếu chỉ cần count và nguồn ổn định, thứ tự phần tử không ảnh hưởng kết quả.

Ngược lại, với:

```java
Optional<Integer> selected = values.parallelStream()
    .unordered()
    .findFirst();
```

đã bỏ ý nghĩa encounter order cần thiết để hiểu “first” theo nguồn ban đầu. Nếu API công khai hứa trả phần tử đầu, không được đưa `unordered` vào.

### 32.1. Một nguyên tắc kiểm tra

**Bỏ thứ tự chỉ sau khi chứng minh yêu cầu không quan tâm tới thứ tự**, không chỉ vì một benchmark nhanh hơn.

## 33. Idempotency không đồng nghĩa tính kết hợp

Một phép toán `f` có **idempotency** nếu:

```text
f(f(x)) = f(x)
```

Ví dụ loại trùng trên List theo cùng chính sách:

```text
distinct(distinct(xs)) = distinct(xs)
```

Idempotency hữu ích khi phân tích retry, deduplication, cập nhật trạng thái. Nhưng nó **không thay thế** tính kết hợp của combiner trong parallel reduce.

Tương tự, **khả năng gửi lại một lệnh thanh toán một cách an toàn** là vấn đề nghiệp vụ idempotency key và cổng thanh toán, không được suy từ việc hàm tính tổng tiền là pure.

### 33.1. Các thuộc tính khác nhau trả lời câu hỏi khác nhau

| Luật | Câu hỏi |
| --- | --- |
| Kết hợp | Đổi cách nhóm có giữ kết quả không? |
| Đơn vị | Phân đoạn rỗng có phá kết quả không? |
| Giao hoán | Đổi thứ tự vế có giữ kết quả không? |
| Idempotent | Lặp cùng một phép có đổi kết quả không? |
| Referential transparency | Thay lời gọi bằng giá trị có an toàn không? |
| Non-interference | Callback có sửa nguồn đang duyệt không? |
| Thread safety | Nhiều thread truy cập state có an toàn không? |

Không dùng thuật ngữ “thread-safe” thay cho “associative” hoặc ngược lại: đó là hai loại bảo đảm khác nhau.

## 34. Luật tổng hợp theo phân đoạn: mục tiêu quan trọng của thiết kế

Với phép biến đổi thành một summary `S`, ta muốn:

```text
summarize(xs ++ ys)
    =
combine(summarize(xs), summarize(ys))
```

khi `xs` và `ys` là hai phân đoạn của cùng nguồn theo thứ tự phù hợp, và các giả định hợp đồng được thỏa.

Đây là **luật phân đoạn** (*partition law*), rất hữu ích trong thiết kế hệ thống phân tán hoặc parallel processing.

Ví dụ summary tổng và count:

```java
record Summary(
    BigInteger sum,
    long count
) {
    static Summary empty() {
        return new Summary(
            BigInteger.ZERO, 0L
        );
    }

    Summary combine(Summary other) {
        return new Summary(
            sum.add(other.sum),
            Math.addExact(count, other.count)
        );
    }
}
```

Với input có số âm/dương, tổng `BigInteger` chính xác và không phụ thuộc cách nhóm. Count phải nằm trong miền long có thể biểu diễn.

### 34.1. Nếu muốn gộp theo thứ tự bất kỳ

Một `Summary` chỉ chứa sum/count có thể giao hoán, nên thứ tự gộp không ảnh hưởng giá trị. Nhưng nếu summary còn chứa “danh sách ID theo thứ tự xuất hiện”, phép combiner phải bảo toàn thứ tự hoặc thiết kế phải canonicalize order sau cùng.

## 35. Custom Collector an toàn với accumulator cục bộ

Một dạng thích hợp cho parallel Stream:

```java
final class SummaryAcc {
    BigInteger sum = BigInteger.ZERO;
    long count = 0L;

    void accept(long value) {
        sum = sum.add(BigInteger.valueOf(value));
        count = Math.addExact(count, 1L);
    }

    SummaryAcc merge(SummaryAcc other) {
        sum = sum.add(other.sum);
        count = Math.addExact(count, other.count);
        return this;
    }

    Summary snapshot() {
        return new Summary(sum, count);
    }
}
```

Và:

```java
Summary summary = values.parallelStream()
    .collect(
        java.util.stream.Collector.of(
            SummaryAcc::new,
            (acc, value) -> acc.accept(value),
            SummaryAcc::merge,
            SummaryAcc::snapshot
        )
    );
```

Điều kiện:

- Supplier tạo accumulator **mới** cho mỗi vùng tích lũy.
- `accept` chỉ sửa accumulator được cấp cho vùng đó, không sửa nguồn hoặc accumulator global.
- `merge` có ngữ nghĩa gộp kết quả tổng/count độc lập với cây gộp.
- Snapshot trả record theo nội dung.
- Không khai báo `CONCURRENT` vì `SummaryAcc` không thiết kế cho nhiều thread cùng sửa **một instance**.

### 35.1. Vì sao không cache một accumulator trong supplier?

```java
SummaryAcc shared = new SummaryAcc();

// Sai ý tưởng:
Supplier<SummaryAcc> supplier = () -> shared;
```

Mỗi lần gọi supplier trả **cùng một instance**, khiến nhiều phân đoạn dùng chung mutable state. Đó là điều trái với kỳ vọng phân vùng. Supplier đúng phải tạo mới:

```java
Supplier<SummaryAcc> supplier =
    SummaryAcc::new;
```

## 36. Case study: yêu cầu tổng hợp tiền và đếm giao dịch

Giả sử một dịch vụ cần lập báo cáo cho List giao dịch đã đọc từ DB:

- Mỗi dòng chứa `id` và `deltaCents`, có thể âm (hoàn tiền) hoặc dương.
- Cần **tổng toán học chính xác** của tất cả delta, không chấp nhận overflow long bị che.
- Cần **số dòng**.
- Input List phải ổn định trong thời gian tính, không được sửa.
- Báo cáo cuối là **giá trị bất biến**, không giữ entity/repository.
- Thứ tự giao dịch **không ảnh hưởng tổng và count**.
- Nếu dữ liệu lỗi null, từ chối theo hợp đồng cụ thể; không âm thầm bỏ dòng.

Một bản implementation ngây thơ có thể làm:

```java
long sum = 0L;

for (Transaction tx : transactions) {
    sum += tx.deltaCents(); // Có thể overflow.
}
```

Đây là rủi ro **độ chính xác** ngay cả khi không chạy parallel. Thêm `parallelStream` không sửa được.

### 36.1. Thiết kế summary phù hợp

```text
Transaction(deltaCents)
          │
          ▼
    Accumulator
   (BigInteger sum,
    long count)
          │
          ▼
    Summary immutable
          │
          ▼
    UI / report adapter
```

Tổng BigInteger kết hợp/giao hoán, count cộng với giới hạn đã kiểm tra, accumulator cục bộ không shared, finisher tạo record.

### 36.2. Một ví dụ tính tay

```text
Transaction A: +120 cent
Transaction B:  -20 cent
Transaction C:  +40 cent

sum = 120 - 20 + 40 = 140 cent
count = 3
```

Nếu thay đổi thứ tự giao dịch, report vẫn là total 140, count 3. Nếu yêu cầu báo cáo còn hiển thị **danh sách giao dịch** theo thứ tự, trường danh sách ấy cần luật/tiêu chí order riêng.

## 37. Lời giải Java 17 hoàn chỉnh: đối chiếu tuần tự và song song

Đoạn sau là một chương trình tự chứa; khi thực hành, có thể lưu thành `ParallelDesignLawLab.java` trong dự án Java riêng. Tài liệu chỉ hướng dẫn, không yêu cầu tạo file nguồn mới trong module bài học.

```java
import java.math.BigInteger;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collector;
import java.util.stream.Stream;

public final class ParallelDesignLawLab {
    private ParallelDesignLawLab() {}

    public record Transaction(
        String id,
        long deltaCents
    ) {
        public Transaction {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException(
                    "transaction id required"
                );
            }
        }
    }

    public record Report(
        BigInteger totalCents,
        long count
    ) {
        public Report {
            Objects.requireNonNull(
                totalCents, "totalCents"
            );

            if (count < 0L) {
                throw new IllegalArgumentException(
                    "negative count"
                );
            }
        }
    }

    private static final class Accumulator {
        private BigInteger total =
            BigInteger.ZERO;

        private long count = 0L;

        void accept(Transaction transaction) {
            Objects.requireNonNull(
                transaction, "transaction"
            );

            total = total.add(
                BigInteger.valueOf(
                    transaction.deltaCents()
                )
            );

            count = Math.addExact(count, 1L);
        }

        Accumulator merge(Accumulator other) {
            Objects.requireNonNull(other, "other");

            total = total.add(other.total);
            count = Math.addExact(
                count, other.count
            );

            return this;
        }

        Report finish() {
            return new Report(total, count);
        }
    }

    public static Report aggregate(
        List<Transaction> transactions,
        boolean parallel
    ) {
        Objects.requireNonNull(
            transactions, "transactions"
        );

        Stream<Transaction> source = parallel
            ? transactions.parallelStream()
            : transactions.stream();

        return source.collect(
            Collector.of(
                Accumulator::new,
                Accumulator::accept,
                Accumulator::merge,
                Accumulator::finish
            )
        );
    }

    public static Report reference(
        List<Transaction> transactions
    ) {
        Objects.requireNonNull(
            transactions, "transactions"
        );

        BigInteger total = BigInteger.ZERO;
        long count = 0L;

        for (Transaction transaction : transactions) {
            Objects.requireNonNull(
                transaction, "transaction"
            );

            total = total.add(
                BigInteger.valueOf(
                    transaction.deltaCents()
                )
            );

            count = Math.addExact(count, 1L);
        }

        return new Report(total, count);
    }

    public static void main(String[] args) {
        List<Transaction> transactions = List.of(
            new Transaction("A", 120L),
            new Transaction("B", -20L),
            new Transaction("C", 40L)
        );

        Report expected = new Report(
            BigInteger.valueOf(140L),
            3L
        );

        Report sequential =
            aggregate(transactions, false);

        Report parallel =
            aggregate(transactions, true);

        Report reference =
            reference(transactions);

        if (!sequential.equals(expected)
            || !parallel.equals(expected)
            || !reference.equals(expected)) {
            throw new AssertionError(
                "aggregation mismatch"
            );
        }

        System.out.println("total=140, count=3");
    }
}
```

### 37.1. Vì sao bài này dùng mutable accumulator mà vẫn đúng tinh thần FP?

- `Accumulator` là private class dùng bên trong Collector.
- Mỗi phép `supplier` tạo một instance mới; không có shared global accumulator.
- `merge` tạo kết quả theo luật gộp của sum/count.
- API công khai trả record `Report`, không phơi bày mutable accumulator.
- Không mutate input.
- Tách phần tổng hợp thuần ở tầng dữ liệu khỏi DB/event/HTTP.
- Dùng BigInteger để tránh làm sai tổng do overflow long.

Đây là ví dụ **encapsulated local mutation**: ưu tiên bất biến ở giao diện công khai, không nhất thiết cấp phát lại một cấu trúc persistent sau từng phần tử.

### 37.2. Những điều bài lab chưa chứng minh

- Không chứng minh parallel **nhanh hơn** sequential.
- Không chứng minh một nguồn DB trực tiếp có thể an toàn bị duyệt từ nhiều thread.
- Không xử lý transaction, authorization hay consistency giữa nhiều lần query DB.
- Không bao gồm business validation cho mọi `deltaCents`; ví dụ cho phép âm như số hoàn tiền.
- Không bảo đảm kết quả được lấy từ dữ liệu mới nhất khi List nguồn bị thay đổi bởi bên khác trong lúc tính.

Lập luận tính đúng của phép gộp chỉ là **một phần** của quyết định thiết kế.

## 38. JUnit 5: test luật và hành vi công khai trước khi đổi parallel

Đặt các test trong `ParallelDesignLawLabTest.java` cùng package với lớp lab.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigInteger;
import java.util.List;
import org.junit.jupiter.api.Test;

class ParallelDesignLawLabTest {
    @Test
    void emptyInputReturnsIdentity() {
        var expected = new ParallelDesignLawLab.Report(
            BigInteger.ZERO, 0L
        );

        assertEquals(
            expected,
            ParallelDesignLawLab.aggregate(
                List.of(), false
            )
        );

        assertEquals(
            expected,
            ParallelDesignLawLab.aggregate(
                List.of(), true
            )
        );
    }

    @Test
    void sequentialAndParallelMatchHandCheckedData() {
        var transactions = List.of(
            new ParallelDesignLawLab.Transaction(
                "A", 120L
            ),
            new ParallelDesignLawLab.Transaction(
                "B", -20L
            ),
            new ParallelDesignLawLab.Transaction(
                "C", 40L
            )
        );

        var expected = new ParallelDesignLawLab.Report(
            BigInteger.valueOf(140L),
            3L
        );

        assertEquals(
            expected,
            ParallelDesignLawLab.aggregate(
                transactions, false
            )
        );

        assertEquals(
            expected,
            ParallelDesignLawLab.aggregate(
                transactions, true
            )
        );

        assertEquals(
            expected,
            ParallelDesignLawLab.reference(
                transactions
            )
        );
    }
}
```

### 38.1. Test biên overflow long

```java
@Test
void mathematicalTotalSurvivesLongOverflowBoundary() {
    var input = List.of(
        new ParallelDesignLawLab.Transaction(
            "A", Long.MAX_VALUE
        ),
        new ParallelDesignLawLab.Transaction(
            "B", 1L
        ),
        new ParallelDesignLawLab.Transaction(
            "C", -1L
        )
    );

    var expected = new ParallelDesignLawLab.Report(
        BigInteger.valueOf(Long.MAX_VALUE),
        3L
    );

    assertEquals(
        expected,
        ParallelDesignLawLab.aggregate(input, false)
    );

    assertEquals(
        expected,
        ParallelDesignLawLab.aggregate(input, true)
    );
}
```

Phép cộng BigInteger mang ý nghĩa tổng **toán học cuối cùng**. Đây là một lựa chọn hợp đồng khác so với việc ném tại từng `Math.addExact` trung gian.

### 38.2. Test danh sách không bị sửa

```java
@Test
void aggregationDoesNotModifyInput() {
    var input = new java.util.ArrayList<>(
        List.of(
            new ParallelDesignLawLab.Transaction(
                "A", 3L
            )
        )
    );

    var before = List.copyOf(input);

    ParallelDesignLawLab.aggregate(input, true);

    assertEquals(before, input);
}
```

Record Transaction có các component bất biến, phù hợp kiểm tra snapshot nội dung. Nếu phần tử là entity mutable, phải kiểm tra alias/snapshot sâu theo contract.

## 39. Test luật kết hợp và identity trên summary thuần

Có thể kiểm tra một phép gộp **tách khỏi Collector**:

```java
record Metric(BigInteger sum, long count) {
    Metric plus(Metric other) {
        return new Metric(
            sum.add(other.sum),
            Math.addExact(count, other.count)
        );
    }

    static Metric zero() {
        return new Metric(
            BigInteger.ZERO, 0L
        );
    }
}
```

Test:

```java
@Test
void identityAndAssociativityHoldForSafeCounts() {
    Metric a = new Metric(
        BigInteger.valueOf(100), 1L
    );

    Metric b = new Metric(
        BigInteger.valueOf(-30), 1L
    );

    Metric c = new Metric(
        BigInteger.valueOf(50), 1L
    );

    Metric zero = Metric.zero();

    assertEquals(a, a.plus(zero));
    assertEquals(a, zero.plus(a));

    assertEquals(
        a.plus(b).plus(c),
        a.plus(b.plus(c))
    );
}
```

Tiền điều kiện: count không âm và tổng số lượng không vượt long. Nếu muốn test thuộc tính trên mọi `long` với count tùy ý, phép `Math.addExact` có thể ném và cần policy/miền rõ.

### 39.1. Tránh “test luật” mà không có expected độc lập

Test chỉ so `aggregate(input,false)` với `aggregate(input,true)` có thể cùng xanh khi cả hai triển khai sai giống nhau. Phải có thêm một ví dụ tính tay hoặc oracle reference độc lập cho behavior.

## 40. Property-based testing: ưu tiên biến đổi có thể phát biểu luật

Một số property phù hợp với `ParallelDesignLawLab.aggregate`:

1. **Empty:** `aggregate([]) = Report(0,0)`.
2. **Singleton:** một giao dịch có amount `a` → total `a`, count 1.
3. **Partition:** tổng hợp `xs ++ ys` bằng gộp tổng/count của hai phần.
4. **Permutation:** với yêu cầu chỉ total/count, đảo thứ tự input không đổi result.
5. **Sequential/parallel:** cùng List ổn định → cùng Report.
6. **No mutation:** input không bị sửa.
7. **Boundary:** tổng của `[Long.MAX_VALUE,1,-1]` vẫn là BigInteger(MAX_VALUE).
8. **Failure:** một `null` bị từ chối theo chính sách; không tự bỏ qua.
9. **Repeatability:** cùng snapshot ổn định được gọi lại cho cùng result.
10. **Conservation:** total đúng bằng BigInteger sum tính từ từng amount.

### 40.1. Generator cần cả trường hợp biên

Một generator lấy ngẫu nhiên các số nhỏ chỉ kiểm tra miền “dễ”. Hãy thêm:

```text
0
1
-1
Long.MIN_VALUE
Long.MAX_VALUE
nhiều số dương
nhiều số âm
cặp bù trừ
danh sách rỗng
một phần tử
nhiều phần tử
danh sách đảo thứ tự
danh sách có duplicate
```

Nếu source thật có transaction ID trùng, cần chính sách rõ: các dòng trùng ID có được cộng hai lần hay phải deduplicate? Không tự xóa duplicate trong test chỉ vì nhiều entry có cùng khóa.

### 40.2. Shrinking để tìm phản ví dụ nhỏ

Khi một phép gộp sai trên danh sách ngẫu nhiên dài, công cụ property-based có thể giảm về ba phần tử như `[2,4,100]` để thấy average-of-averages không kết hợp. Hãy giữ **seed**, input tối giản và môi trường để tái lập.

## 41. Metamorphic test cho các cách chia danh sách

Đôi khi oracle độc lập đắt. Có thể kiểm tra quan hệ giữa nhiều lần gọi:

```text
f(xs ++ ys)
    =
combine(f(xs), f(ys))
```

Ví dụ đối với Report:

```java
var all = List.of(
    new ParallelDesignLawLab.Transaction("A", 3L),
    new ParallelDesignLawLab.Transaction("B", -1L),
    new ParallelDesignLawLab.Transaction("C", 7L)
);

var first = all.subList(0, 1);
var second = all.subList(1, all.size());

var onePass = ParallelDesignLawLab.aggregate(
    all, false
);

var left = ParallelDesignLawLab.aggregate(
    first, false
);

var right = ParallelDesignLawLab.aggregate(
    second, false
);

var combined = new ParallelDesignLawLab.Report(
    left.totalCents().add(
        right.totalCents()
    ),
    Math.addExact(left.count(), right.count())
);

assertEquals(onePass, combined);
```

Đoạn này là một **luật miền**: summary của toàn bộ dữ liệu phải bằng summary của các phần, vì sum/count có thể gộp.

### 41.1. Thử mọi vị trí cắt với danh sách nhỏ

Với List độ dài 5, thử cắt tại 0,1,2,3,4,5. Cắt ở 0 và 5 kiểm tra **identity**; các điểm giữa kiểm tra **khả năng ghép phân đoạn**. Đây là kỹ thuật gọn nhưng có sức phát hiện tốt trước khi chuyển sang triển khai parallel.

## 42. Differential testing: so cũ–mới nhưng không chỉ so kết quả

Đối với một refactor thực sự, dùng một ma trận:

| Trường hợp | So sánh |
| --- | --- |
| Input bình thường | Kết quả giá trị và đơn vị |
| Input rỗng | Identity/Optional theo hợp đồng |
| Input biên | Overflow, rounding, null |
| Nguồn có thứ tự | Vị trí và tie-breaking |
| Input mutable | Trạng thái trước/sau |
| Nhiều lỗi | Kiểu/mã lỗi và chính sách chọn lỗi |
| Resource-backed | Scope close và số lần mở nguồn |
| Tác dụng phụ | Số lần, nội dung và thứ tự effect bắt buộc |
| Retry/time | Idempotency, timeout, stale data |
| Parallel | Kết quả, data race, error order phù hợp |

### 42.1. Legacy code có thể cùng sai với phiên bản mới

Nếu cả hai đều tính tổng bằng `long` wraparound và cùng trả âm cho số tiền lớn, differential test sẽ pass nhưng **vi phạm yêu cầu chính xác tiền**. Cần một oracle từ đặc tả, như BigInteger hoặc bảng số liệu tính tay.

### 42.2. Bug fix là thay đổi hành vi, không cần giả vờ tương đương

Nếu phiên bản mới chủ đích chuyển sang báo lỗi overflow, test cũ và mới nên khác theo specification được phê duyệt. Ghi nhận thay đổi trong tài liệu thiết kế thay vì sửa test âm thầm rồi gọi là “parallel refactor”.

## 43. Test chạy song song nhiều lần không phải bằng chứng chứng minh không có race

Một test:

```java
for (int run = 0; run < 100; run++) {
    assertEquals(
        sequential(),
        parallel()
    );
}
```

có thể bắt một số lỗi thực tế, nhưng **100 lần pass không chứng minh không tồn tại race**. Scheduling có thể tình cờ ít xung đột trong môi trường test.

Để đánh giá đồng thời:

- Kiểm tra ownership: accumulator nào được chia sẻ?
- Kiểm tra publication/synchronization khi có state dùng chung.
- Dùng test trên nhiều kích thước và cách chia dữ liệu.
- Dùng stress tests/profiling/concurrency tooling khi rủi ro cao.
- Không dựa vào `Thread.sleep` để “tạo race” theo ý muốn.
- Giữ pure core độc lập khỏi I/O và shared mutable state càng nhiều càng tốt.

Tính đúng của một chương trình song song cần cả **luật đại số** và **kỷ luật đồng thời**.

## 44. Đo hiệu năng sau khi xác minh tính đúng

`parallelStream` không phải công cụ tăng tốc tự động. Có chi phí:

- Chia nguồn thành task.
- Khởi tạo và gộp accumulator.
- Scheduling/coordination.
- Cạnh tranh CPU cache/memory bandwidth.
- Boxing/allocation.
- GC và tạm giữ dữ liệu.
- Đồng bộ nếu collector có contention.

Pipeline rất nhỏ hoặc phép tính mỗi phần tử rất rẻ có thể **chậm hơn** khi chạy song song.

### 44.1. Đo trên workload đại diện

Dùng JMH cho microbenchmark có warm-up và tiêu thụ kết quả đúng cách; dùng profiler/JFR/load test cho hệ thống thực. Ghi:

```text
input size
data distribution
CPU cores / load
sequential latency
parallel latency
allocation
GC behavior
correctness checks
```

Không dùng phép đo `System.nanoTime()` của một lượt cực ngắn trong unit test làm bằng chứng cuối cùng.

### 44.2. Đánh đổi thiết kế

Một Collector dùng BigInteger rất chính xác nhưng có thể cấp phát nhiều object. Nếu miền nghiệp vụ có bound chặt, kiểu primitive và overflow policy đúng có thể nhanh hơn. **Không tối ưu bằng cách loại bỏ tính đúng**; hãy kiểm chứng miền rồi mới chọn representation ít tốn hơn.

## 45. Những tình huống nên giữ tuần tự

Không phải pipeline nào cũng đáng chạy song song. Giữ tuần tự thường hợp lý khi:

1. Phép gộp không kết hợp và không có summary thay thế hợp lệ.
2. Thứ tự effect phải nghiêm ngặt, không có cơ chế điều phối song song phù hợp.
3. Có shared mutable state chưa được loại bỏ.
4. Nguồn là resource một-luồng hoặc transaction không được dùng đồng thời.
5. Nguồn quá nhỏ hoặc phép tính quá rẻ, overhead song song lấn át.
6. Exception đầu tiên theo encounter order là yêu cầu cốt lõi mà pipeline hiện tại không bảo đảm khi parallel.
7. Kết quả `double` cần reproducibility theo thứ tự cụ thể, chưa có thuật toán ổn định đáp ứng.
8. Không có test hoặc công cụ đo đủ để đánh giá rủi ro thay đổi.

**Quyết định giữ tuần tự không phải thất bại tối ưu**. Đó là một kết quả đánh giá thiết kế hợp lệ khi chưa đáp ứng các tiền điều kiện.

## 46. Bảng quyết định ngắn trước khi nhấn nút refactor

| Câu hỏi | Nếu “không” | Hướng xử lý |
| --- | --- | --- |
| Callback có thuần/stateless? | Có thể đổi hiệu ứng | Tách core/shell, bỏ shared mutation |
| Accumulator có identity đúng? | Sai trên empty/partition | Định nghĩa monoid hoặc Optional |
| Combiner có kết hợp? | Kết quả phụ thuộc cây gộp | Đổi summary/thuật toán |
| Accumulator–combiner tương thích? | Sai khi dùng `reduce` ba tham số | Sửa cặp phép toán |
| Có giữ encounter order khi cần? | Sai thứ tự/tie-break | Giữ ordered, dùng comparator |
| Kiểu số phù hợp độ chính xác? | Overflow/rounding khác | BigInteger/BigDecimal hoặc bound |
| Nguồn ổn định và không bị sửa? | Race/non-interference | Snapshot/ownership |
| Collector có container riêng? | Shared mutable state | Supplier mới mỗi phân đoạn |
| Lỗi và resource được giữ contract? | Thay exception/close timing | Thiết kế effect boundary |
| Test luật và biên đã có? | Chưa có bằng chứng | Viết example/property tests |
| Đã đo tải thực tế? | Chưa biết có lợi không | Benchmark/profile có kiểm soát |

Nếu một hàng quan trọng chưa đạt, đừng chỉ thêm `parallel()`; hãy làm rõ tiền điều kiện trước.

## 47. Những sai lầm cần nhận diện sớm

### Sai lầm 1 — Nghĩ mọi phép toán số học đều kết hợp

Trừ, chia, average-of-averages không kết hợp; `double` có sai số; `Math.addExact` có đường lỗi phụ thuộc cách nhóm.

### Sai lầm 2 — Nghĩ “phải giao hoán” mới được parallel

Với ordered reduction, nối chuỗi có thể đúng dù không giao hoán. Giao hoán cần khi cho phép đổi thứ tự kết hợp theo nghĩa không giữ order.

### Sai lầm 3 — Chỉ test List có ba số dương nhỏ

Không kiểm tra rỗng, identity, số âm, overflow, thứ tự, duplicate hoặc error.

### Sai lầm 4 — Chọn `0` cho min hoặc `1` cho sum

Identity phải thuộc **phép toán thật**, không phải “giá trị dễ nhớ”.

### Sai lầm 5 — Đổi `Math.addExact` thành `sum()`

Có thể đổi chính sách overflow từ ném lỗi sang wraparound.

### Sai lầm 6 — Dùng một ArrayList mutable làm identity cho parallel `reduce`

Có thể alias giữa các nhánh, sửa shared state và phá luật.

### Sai lầm 7 — Dùng `collect` nhưng supplier trả singleton accumulator

Mỗi phân đoạn cần container độc lập theo thiết kế collector hiện tại.

### Sai lầm 8 — Khai báo `CONCURRENT` mà accumulator không an toàn

Framework có thể dùng shared container theo giả định concurrency sai.

### Sai lầm 9 — Coi `findAny` giống `findFirst`

Một phép chọn bất kỳ có contract khác “đầu tiên theo encounter order”.

### Sai lầm 10 — Dùng `peek` để ghi DB, audit hoặc cập nhật nghiệp vụ

Callback có thể không chạy trong một số pipeline do tối ưu/dừng sớm; thứ tự không được bảo đảm như một lệnh nghiệp vụ.

### Sai lầm 11 — Đổi `filter` và `map` dù mapper không xác định với mọi input

Có thể ném lỗi ở phần tử trước đó được lọc.

### Sai lầm 12 — Đổi thứ tự `filter` với predicate có exception

Logic boolean thuần không đủ khi một predicate có thể ném hoặc đọc trạng thái.

### Sai lầm 13 — Nghĩ record luôn bất biến sâu

Component là List/Map/entity mutable vẫn có thể thay đổi dữ liệu bên trong.

### Sai lầm 14 — Đo một lần parallel nhanh hơn rồi xem là thiết kế đúng

Hiệu năng không thay bằng chứng về semantics; workload benchmark cũng phải đại diện.

### Sai lầm 15 — So cũ và mới là đủ

Cả hai có thể cùng sai; cần expected độc lập hoặc luật miền.

### Sai lầm 16 — Dùng `Thread.sleep` để kiểm tra race

Test timing không chứng minh thread safety. Cần ownership/synchronization và stress test phù hợp.

## 48. Bài tập thực hành

### Bài 1 — Phân biệt phép toán kết hợp và không kết hợp

Cho các phép: cộng BigInteger, nối String, trừ int, chia double, min int, average-of-two. Phân loại **kết hợp** trên miền nào và giải thích bằng ví dụ ba phần tử.

### Bài 2 — Chọn identity

Tìm identity cho cộng, nhân, nối chuỗi, nối List, boolean And và Or. Viết test hai phía của identity.

### Bài 3 — Tính giao hoán và thứ tự

Chứng minh nối chuỗi có tính kết hợp nhưng không giao hoán. Thiết kế một parallel reduction bảo toàn encounter order cho List String và chỉ ra điều gì thay đổi với HashSet.

### Bài 4 — Bắt lỗi average-of-averages

Với `[2,4,100]`, tính trung bình đúng, cách gộp trái và cách gộp phải. Thiết kế Summary(sum,count) rồi tính lại.

### Bài 5 — Luật cho `reduce` ba tham số

Với `Stream<String>` và accumulator tính tổng độ dài, viết combiner đúng. Sau đó thay combiner bằng phép nhân và chỉ ra luật tương thích nào bị phá.

### Bài 6 — Refactor từ mutable reduce sang collect

Thay một đoạn `reduce(new ArrayList<>(), add, addAll)` bằng `collect(ArrayList::new, List::add, List::addAll)`. Giải thích supplier và tính độc lập của container.

### Bài 7 — Custom Collector

Từ `SummaryAcc` ở mục 35, triển khai collector tổng/count, test rỗng, một, nhiều phần tử, có số âm/dương. Đảm bảo không dùng accumulator global.

### Bài 8 — Biên overflow

Với `[Long.MAX_VALUE,1,-1]`, so tổng bằng `+`, bằng `Math.addExact` theo hai cách nhóm và bằng BigInteger. Viết bản đặc tả chọn một chính sách.

### Bài 9 — Sai số `double`

Tính `(1e16 + -1e16) + 1` và `1e16 + (-1e16 + 1)`. Đề xuất oracle/tolerance cho một bài toán đo lường, nêu giới hạn.

### Bài 10 — Refactor `map`

Kiểm tra `map(f).map(g)` và `map(g∘f)` trên một List gồm empty, một, nhiều phần tử. Thêm callback có effect để lý giải vì sao luật về giá trị không chứng minh luật về trace.

### Bài 11 — Đổi thứ tự filter

Dùng input `[0,2,4]` và hai predicate `n!=0`, `10/n>2`. Chứng minh đổi thứ tự làm thay error semantics.

### Bài 12 — Short-circuit

So pipeline `map(Parser::parse).findFirst()` với `map(Parser::parse).toList().stream().findFirst()` khi phần tử đầu hợp lệ và phần tử sau lỗi.

### Bài 13 — Luật Functor

Viết test identity và composition cho `Optional` trên Some/None. Nêu tiền điều kiện về callback non-null và thuần.

### Bài 14 — Luật Monad

Viết test Left identity, Right identity và Associativity cho `Optional.flatMap` với hàm “chia đôi khi chẵn” và “tạo nhãn”, gồm Some hợp lệ, Some dẫn đến None và None.

### Bài 15 — Applicative errors

Thiết kế Validation tích lũy `List<FormError>`. Chứng minh nối lỗi kết hợp nhưng không giao hoán, và test thứ tự UI.

### Bài 16 — Parallel payment anti-pattern

Phân tích vì sao `orders.parallelStream().forEach(gateway::charge)` không thể được biện hộ chỉ bằng phép cộng số tiền kết hợp. Đề xuất ranh giới xử lý idempotency và rate limit.

### Bài 17 — Kiểm thử nguồn mutable

Một List chứa entity mutable được sửa đồng thời. Chỉ ra vì sao `List.copyOf` chưa đủ để tạo deep snapshot và đề xuất value DTO hoặc ownership rule.

### Bài 18 — Differential test

Viết bảng test đối chiếu implementation tuần tự và song song cho `ParallelDesignLawLab`: input rỗng, một/many, số âm, Long.MAX_VALUE, null và thứ tự đảo. Thêm expected tính tay.

### Bài 19 — Property partition

Viết property `aggregate(xs++ys)=combine(aggregate(xs),aggregate(ys))` cho mọi vị trí cắt của một danh sách nhỏ. Kiểm tra identity khi `xs=[]` hoặc `ys=[]`.

### Bài 20 — Báo cáo đánh giá thiết kế

Trình bày một phiếu review gồm: hợp đồng cần giữ, phép gộp/identity, chứng cứ kết hợp, mức yêu cầu order, domain số, side effects, trạng thái nguồn, collector concurrency, kế hoạch test và phương pháp benchmark.

## 49. Câu hỏi tự đánh giá

1. Tại sao tính kết hợp quan trọng khi thay đổi cây gộp của `reduce`?
2. Phát biểu chính xác tính kết hợp của một phép toán hai ngôi?
3. Tính giao hoán khác tính kết hợp thế nào?
4. Phép nối String có kết hợp không, có giao hoán không?
5. Vì sao ordered reduction có thể song song hóa phép nối String?
6. Khi nào bỏ encounter order làm thay kết quả?
7. Identity của cộng, nhân, nối List, And và Or là gì?
8. Tại sao cần test identity cả phía trái và phía phải?
9. Vì sao `reduce(0,Integer::min)` thường sai với List số dương?
10. `OptionalInt.empty()` giúp phân biệt điều gì?
11. Overload `reduce(identity,accumulator,combiner)` đòi luật gì ngoài kết hợp?
12. Viết luật tương thích giữa accumulator và combiner?
13. Vì sao mutable ArrayList identity không phù hợp với parallel `reduce`?
14. `collect` có các thành phần nào?
15. Supplier của collector phải đảm bảo đặc tính gì?
16. Có được khai báo `CONCURRENT` cho accumulator không đồng bộ không?
17. Tại sao trung bình hai giá trị không phải combiner cho average nhiều phần tử?
18. Summary(sum,count) giải quyết vấn đề chia/gộp như thế nào?
19. Vì sao Long.MAX_VALUE+1-1 có thể tạo lỗi với `Math.addExact` theo cách nhóm?
20. Vì sao phép `+` trên `long` có thể kết hợp về bit nhưng sai về tiền?
21. `double` gây sai lệch nào khi nhóm lại các phép cộng?
22. Khi dùng `BigDecimal`, policy làm tròn trung gian có quan trọng không?
23. Luật composition của `map` là gì?
24. Đổi thứ tự hai `filter` có phải luôn an toàn không?
25. Vì sao không nên chạy parser trước bước loại input rỗng?
26. `sorted(xs++ys)` có bằng `sorted(xs)++sorted(ys)` không?
27. Hai luật Functor phổ biến là gì?
28. Ba luật Monad của `flatMap` là gì?
29. Vì sao luật Monad phải có test nhánh None/Err?
30. Applicative tích lũy lỗi cần phép nối lỗi có tính chất nào?
31. Tại sao thứ tự lỗi UI có thể quan trọng dù mã lỗi giống nhau?
32. Tính thuần khác việc không được dùng biến cục bộ mutable như thế nào?
33. Vì sao record không tự cung cấp deep immutability?
34. Non-interference của Stream có ý nghĩa gì?
35. Một atomic counter trong lambda có đủ chứng minh phép tính thuần không?
36. Tại sao `peek` không nên là nơi audit bắt buộc?
37. `findAny` có giữ hợp đồng của `findFirst` không?
38. Khi nhiều phần tử lỗi trong parallel mapper, lỗi nào được báo có thể khác không?
39. Một bộ test chạy song song 100 lần pass có chứng minh không có race không?
40. Vì sao differential test phải đi kèm oracle độc lập?
41. Khi nào nên giữ một pipeline tuần tự thay vì parallel hóa?
42. Cần đo thêm gì ngoài kết quả để quyết định song song hóa?

## 50. Kết luận: chứng minh điều kiện trước, tối ưu sau

Đổi cú pháp từ vòng lặp sang Stream, chuyển `reduce` sang `collect` hoặc thêm `parallel()` có thể trông như một thay đổi nhỏ. Nhưng tính đúng phụ thuộc **luật và hợp đồng**:

```text
Specification
      │
      ▼
Pure / stable inputs?
      │
      ▼
Associative combine?
      │
      ▼
Correct identity?
      │
      ▼
Accumulator + combiner compatible?
      │
      ▼
Ordering required?
      │
      ▼
Numeric/error/side-effect semantics?
      │
      ▼
Property + boundary + differential tests
      │
      ▼
Benchmark on representative workload
      │
      ▼
Refactor / parallelize with evidence
```

Những nguyên tắc quan trọng nhất:

- **Tính kết hợp** cho phép thay cách nhóm; **identity** bảo vệ trường hợp rỗng.
- **Tính giao hoán** chỉ bắt buộc khi thật sự cho phép đổi thứ tự giá trị, không phải mọi kiểu chạy song song.
- `reduce` ba đối số đòi **accumulator–combiner compatibility**; với mutable state, dùng `collect` và accumulator độc lập.
- Luật đại số của `BigInteger`, `long` exact, `long` wraparound và `double` **không thể hoán đổi vô điều kiện**.
- Những thay đổi về exception, thứ tự, lazy evaluation, mutability, nguồn dữ liệu và I/O **là thay đổi hành vi** ngay cả khi happy path trả cùng một số.
- Kiểm thử theo luật, ví dụ biên và so sánh nhiều cách chia nguồn giúp phát hiện sai; nhưng test pass không thay thế phân tích race và contract.
- Chỉ đo và tối ưu hiệu năng **sau** khi đã xác định điều kiện hợp lệ, và chỉ chấp nhận cải tiến khi không phá yêu cầu sản phẩm.

**Câu hỏi kiểm tra cuối trước mỗi refactor hoặc chạy song song là:** “Nếu thay cách chia dữ liệu, đổi dấu ngoặc, đổi thứ tự đánh giá hoặc thực thi nhiều callback cùng lúc, điều gì bảo đảm **giá trị, lỗi, thứ tự và tác dụng phụ quan trọng** vẫn đúng?” Khi trả lời được bằng luật rõ ràng và test có bằng chứng, ta mới có nền tảng chắc để cải tiến thiết kế.
