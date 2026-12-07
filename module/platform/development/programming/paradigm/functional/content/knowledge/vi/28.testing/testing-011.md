# Kiểm thử phép gộp trên nhiều cách chia dữ liệu

## Mục tiêu học tập

Một phép tổng hợp dữ liệu có thể cho kết quả đúng khi xử lý tuần tự nhưng **sai khi dữ liệu được chia thành nhiều phần rồi gộp lại**. Chẳng hạn, thống kê doanh số theo từng lô, xử lý các phân vùng trong `parallelStream`, tính tổng theo từng shard hoặc sử dụng `Collector` có `combiner`: tất cả đều dựa trên một câu hỏi cốt lõi:

> Nếu cùng một dãy dữ liệu được chia thành những phần khác nhau, sau đó gộp theo các cấu trúc hợp lệ khác nhau, **kết quả quan sát được có giữ đúng hợp đồng không?**

Trong **Functional Programming**, câu hỏi này liên quan trực tiếp đến **phép gộp có phần tử đơn vị**, **tính kết hợp**, **tính thuần**, **tính không can thiệp** và thiết kế dữ liệu trung gian. Một cách kiểm thử tốt không chỉ chạy `stream.parallel()` rồi so với `stream.sequential()`, vì một lần chạy như vậy không bảo đảm thực thi đủ các cách chia hoặc gọi `combiner` theo những tình huống cần phát hiện lỗi.

Bài này xây dựng tư duy kiểm thử từ **đầu vào, kết quả kỳ vọng và luật đại số**, rồi áp dụng vào Java 17, Stream, `reduce`, `Collector.of` và các phép gộp miền nghiệp vụ.

Sau bài học, bạn có thể:

- Phân biệt **phần tử dữ liệu**, **phân đoạn** (*partition/chunk*), **trạng thái tổng hợp trung gian** và **kết quả cuối**.
- Nêu luật **identity** và **associativity**; hiểu vì sao phép gộp không nhất thiết **commutative**.
- Tạo các cách chia gồm **một khối, nhiều khối, khối rỗng, khối lệch kích thước** và thử nhiều cây gộp.
- Kiểm tra kết quả khi **tích lũy trực tiếp** so với **tích lũy từng phần rồi kết hợp**.
- Kiểm tra trực tiếp `supplier`, `accumulator`, `combiner`, `finisher` của một `Collector<T,A,R>`.
- Tránh test sai do **tái sử dụng mutable accumulator**, gộp sai thứ tự, hoặc áp dụng `finisher` quá sớm.
- Sử dụng **oracle độc lập**, bảng test, property-based testing và tạo dữ liệu với seed để dễ tái hiện lỗi.
- Nhận ra các giới hạn của **overflow, floating-point rounding, kết quả có thứ tự, parallel execution và side effect**.
- Áp dụng cho các báo cáo như **đếm và cộng tiền đơn hàng**, nối chuỗi có thứ tự, nhóm theo khóa và dữ liệu có lỗi.

> **Phiên bản:** Phần lớn ví dụ sử dụng API Stream/Collector có từ Java 8; chương trình đầy đủ hướng tới **JDK 17+**, dùng `record` và `List.copyOf`. Các snippet JUnit dùng JUnit Jupiter 5 và cần dependency kiểm thử riêng. Trọng tâm là **thiết kế ca kiểm thử theo hợp đồng**, không phải benchmark hiệu năng hay vòng QA chuyên môn của toàn bộ module.

## 1. Một phép gộp có thể đúng tuần tự nhưng sai khi chia dữ liệu

Giả sử cần tính **số lượng và tổng các số nguyên** trong danh sách:

```java
List<Integer> values = List.of(2, 4, 6, 8, 10);
```

Kết quả kỳ vọng, tính độc lập theo ý nghĩa dữ liệu:

```text
count = 5
sum   = 2 + 4 + 6 + 8 + 10 = 30
```

Một vòng lặp tuần tự có thể cho `(5, 30)`. Khi chia thành ba phần:

```text
[2, 4]  |  [6]  |  [8, 10]

Phần 1 → (count=2, sum=6)
Phần 2 → (count=1, sum=6)
Phần 3 → (count=2, sum=18)

Gộp → (count=5, sum=30)
```

Nếu `combiner` **chỉ giữ phần bên trái**, bỏ phần bên phải, chương trình tuần tự có thể vẫn thành công vì implementation không cần gọi combiner. Khi thực thi theo nhiều phân đoạn, kết quả bị mất dữ liệu.

### 1.1. Một dữ liệu, nhiều cách chia

Cùng một danh sách có thể được phân đoạn như sau:

```text
Cách A: [2, 4, 6, 8, 10]

Cách B: [2] | [4, 6, 8, 10]

Cách C: [2, 4] | [6] | [8, 10]

Cách D: [2, 4, 6] | [8] | [10]

Cách E: [2] | [4] | [6] | [8] | [10]

Cách F: [] | [2, 4] | [] | [6, 8, 10] | []
```

Nếu hợp đồng của phép gộp cho phép xử lý từng phần, mọi cách chia hợp lệ phải đưa đến **cùng ý nghĩa kết quả**. Với phép gộp có thứ tự, các phân đoạn trong ví dụ vẫn theo thứ tự xuất hiện ở dữ liệu nguồn.

### 1.2. Phân đoạn khác hoán vị

**Chia phân đoạn** là đặt những ranh giới vào dãy; **hoán vị** là đổi thứ tự dữ liệu. Hai phép này không tương đương.

```text
Dữ liệu gốc: A, B, C

Phân đoạn:   [A] | [B, C]       → vẫn là A, B, C
Hoán vị:     [B, C] | [A]       → thành B, C, A
```

Phép nối danh sách cần giữ thứ tự có thể chịu được nhiều cách **nhóm**, nhưng không chịu được việc **đổi vị trí** hai nhóm. Đây là lý do test đúng phải hiểu hợp đồng thứ tự.

## 2. Ba tầng cần phân biệt: phần tử, accumulator và kết quả

Giả sử API thu thập Java có kiểu:

```java
Collector<T, A, R>
```

Trong đó:

| Kiểu | Vai trò | Ví dụ |
| --- | --- | --- |
| `T` | Một phần tử nguồn | `Integer` |
| `A` | Vùng chứa tích lũy trung gian | `MutableStats` |
| `R` | Kết quả quan sát được | `Stats` |

Một Collector có bốn hàm cơ bản:

```text
supplier    : ()     → A
accumulator : (A, T) → void
combiner    : (A, A) → A
finisher    : A      → R
```

Khi kiểm thử nhiều cách chia, cần phân biệt:

1. **Tích lũy trong mỗi phân đoạn:** lấy một `A` mới, rồi gọi accumulator với từng `T`.
2. **Gộp các trạng thái `A`:** gọi combiner để có một trạng thái đại diện cho toàn bộ các phân đoạn.
3. **Hoàn tất:** gọi finisher **sau khi gộp toàn bộ** để nhận `R`.

Nếu `A` khác `R`, không thể tự giả định gộp các kết quả `R` cũng đúng như gộp trạng thái `A`. Ví dụ, lấy **trung bình của các trung bình** thường sai nếu kích thước các phần khác nhau.

### 2.1. Sơ đồ chia–xử lý–gộp

```mermaid
flowchart TD
    A["Dãy đầu vào T"] --> P["Chia thành những phân đoạn có thứ tự"]
    P --> P1["Phân đoạn 1"]
    P --> P2["Phân đoạn 2"]
    P --> P3["Phân đoạn 3"]
    P1 --> A1["supplier + accumulator → A1"]
    P2 --> A2["supplier + accumulator → A2"]
    P3 --> A3["supplier + accumulator → A3"]
    A1 --> M["combiner theo cây hợp lệ → A"]
    A2 --> M
    A3 --> M
    M --> F["finisher(A) → R"]
```

Cấu trúc cây gộp và cách chia có thể do thư viện hoặc scheduler quyết định khi chạy song song. **Bài kiểm thử nên tự kiểm soát các cấu trúc này** để không phụ thuộc vào may rủi của lần chạy `parallel()`.

## 3. Phần tử đơn vị: gộp với dữ liệu rỗng không làm đổi kết quả

Một phép gộp `⊕` thường cần phần tử đơn vị `e`:

```text
e ⊕ a = a
a ⊕ e = a
```

Ví dụ:

| Phép gộp | Phần tử đơn vị |
| --- | --- |
| Cộng số nguyên | `0` |
| Nhân số nguyên | `1` |
| Nối chuỗi | `""` |
| Nối danh sách | `[]` |
| Hợp tập hợp | Tập rỗng |
| Gộp thống kê `(count, sum)` | `(0, 0)` |

Với thống kê bất biến:

```java
record Stats(long count, long sum) {

    Stats plus(Stats other) {
        return new Stats(
            Math.addExact(count, other.count()),
            Math.addExact(sum, other.sum())
        );
    }
}

Stats empty = new Stats(0, 0);
Stats partial = new Stats(2, 6);

System.out.println(empty.plus(partial)); // Stats[count=2, sum=6]
System.out.println(partial.plus(empty)); // Stats[count=2, sum=6]
```

Trong miền không xảy ra overflow, ta kỳ vọng `empty.plus(partial).equals(partial)` và chiều ngược lại.

### 3.1. Sai lầm: supplier không tạo giá trị trung tính

```java
Supplier<List<String>> incorrect =
    () -> new ArrayList<>(List.of("DEFAULT"));
```

Nếu một phép collect chia thành bốn phân đoạn, supplier có thể được gọi nhiều lần và thêm `"DEFAULT"` nhiều lần vào đầu ra. Kết quả **phụ thuộc số lượng vùng chứa**, dù input không đổi.

### 3.2. Khối rỗng phải được kiểm thử

Hai cách chia:

```text
[A, B, C]

[] | [A, B] | [] | [C] | []
```

phải cùng nội dung kết quả nếu các phân đoạn rỗng hợp lệ và phép gộp dùng phần tử trung tính đúng. Đừng chỉ thử các khối không rỗng: lỗi supplier khởi tạo sai hoặc combiner bỏ qua trường hợp rỗng có thể bị che.

### 3.3. Hợp đồng Collector được mô tả qua tương đương

Với Collector, cách viết kiểm thử:

```text
combiner(a, supplier()) ≈ a
```

`≈` nghĩa là **tương đương về kết quả sau khi finisher**, không bắt buộc là cùng tham chiếu Java. Một combiner có thể sửa và trả chính `a`; so sánh `==` thường không phải oracle đúng cho kết quả nghiệp vụ.

## 4. Tính kết hợp: cách đặt dấu ngoặc không đổi kết quả

Một phép gộp có tính **associativity** khi:

```text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
```

Với thống kê `(count, sum)`:

```text
A = (1, 2)
B = (2, 10)
C = (2, 18)

(A ⊕ B) ⊕ C
    = (3, 12) ⊕ (2, 18)
    = (5, 30)

A ⊕ (B ⊕ C)
    = (1, 2) ⊕ (4, 28)
    = (5, 30)
```

Một parallel reduction có thể xây cây xử lý khác nhau tùy kích thước tập, số worker và cách nguồn được chia. Tính kết hợp cho phép thay đổi **cấu trúc nhóm** mà không đổi ý nghĩa cuối.

### 4.1. Phép trừ là phản ví dụ

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Nếu dùng phép trừ làm combiner, hai cây gộp sẽ cho hai kết quả. Một bài kiểm thử chỉ dùng một dạng gộp có thể bỏ sót điều này.

### 4.2. Kết hợp không nhất thiết giao hoán

**Commutativity** là luật khác:

```text
a ⊕ b = b ⊕ a
```

Phép nối danh sách:

```text
[A] ++ [B, C] = [A, B, C]
[B, C] ++ [A] = [B, C, A]
```

có tính kết hợp nhưng **không giao hoán**. Vì vậy, test cho collector nối danh sách phải thử **nhiều cách nhóm nhưng vẫn giữ encounter order**, không lấy mọi hoán vị rồi đòi kết quả giống nhau.

### 4.3. Khi nào cần test giao hoán?

Nếu nghiệp vụ công bố rằng kết quả **không phụ thuộc thứ tự**, chẳng hạn hợp tập hợp hoặc tổng số trong miền hợp lệ, kiểm tra hoán vị có thể là một property bổ sung. Đừng tự thêm tính giao hoán vào hợp đồng của kết quả có thứ tự như CSV, danh sách lịch sử hay chuỗi sự kiện.

## 5. Viết oracle độc lập trước khi thử nhiều phân đoạn

Một test đáng tin cậy cần có **expected** lấy từ quy tắc khác với triển khai combiner đang được kiểm tra.

Với dữ liệu nhỏ:

```java
List<Integer> input = List.of(2, 4, 6, 8, 10);

Stats expected = new Stats(5, 30);
```

Giá trị `(5, 30)` được tính tay. Ta có thể dùng nó để kiểm tra cả collector tuần tự, từng phần và các cây gộp.

Nếu test viết:

```java
Stats expected = collectWithSameCombiner(input);
Stats actual = collectWithSameCombiner(input);
```

thì hai lời gọi có thể cùng sai. Test này không chứng minh combiner đúng.

### 5.1. Với dữ liệu sinh tự động, dùng một mô hình tham chiếu đơn giản

```java
static Stats reference(List<Integer> values) {
    long sum = 0L;

    for (int value : values) {
        sum = Math.addExact(sum, value);
    }

    return new Stats(values.size(), sum);
}
```

Đây là **reference implementation** tuần tự dễ đọc. Nó không dùng `Collector.of` hoặc combiner cần kiểm thử. Tuy vậy, nếu chính quy tắc tổng không đúng đặc tả, reference vẫn có thể sai. Hãy luôn có ít nhất vài ví dụ **expected tính tay** để kiểm tra oracle này.

### 5.2. Kết quả nào được xem là tương đương?

Tùy kiểu `R`:

- `record Stats`: dùng `equals` theo giá trị.
- `List<String>`: dùng `equals` và **thứ tự phần tử**.
- `Set<T>`: thường dùng tập phần tử, không dựa vào thứ tự duyệt.
- `Map<K,V>`: dùng khóa và giá trị theo hợp đồng; lưu ý map nào cho phép null.
- `double`: xác định chính sách so sánh sai số **trước** khi test.
- Lỗi có kiểu: so cả **biến thể** và **payload lỗi**, không chỉ kiểm tra exception bất kỳ.

Một kết quả “gần giống” không phải tiêu chuẩn chung cho mọi phép gộp. Oracle cần khớp ý nghĩa miền.

## 6. Tạo nhiều cách chia liên tiếp của cùng một dãy

Với dãy `[A, B, C, D]`, có ba vị trí giữa các phần tử để đặt dấu ngăn:

```text
A  |  B  |  C  |  D
  ^     ^     ^
  1     2     3
```

Mỗi vị trí có thể **cắt** hoặc **không cắt**. Vì thế có `2^(n-1)` cách chia thành những **phân đoạn liên tiếp, không rỗng** khi dãy dài `n ≥ 1`.

Với `n=4` sẽ có `2^3 = 8` cách. Ví dụ:

```text
[A, B, C, D]
[A] | [B, C, D]
[A, B] | [C, D]
[A, B, C] | [D]
[A] | [B] | [C, D]
[A] | [B, C] | [D]
[A, B] | [C] | [D]
[A] | [B] | [C] | [D]
```

### 6.1. Biểu diễn các vết cắt bằng bit mask

Với `n=4`, mỗi mask có ba bit:

```text
000 → không cắt
001 → cắt sau A
010 → cắt sau B
011 → cắt sau A và B
...
111 → cắt sau A, B và C
```

Ví dụ Java:

```java
static <T> List<List<T>> splitByMask(
    List<T> input,
    int mask
) {
    if (input.isEmpty()) {
        return List.of(List.of());
    }

    List<List<T>> parts = new ArrayList<>();
    List<T> current = new ArrayList<>();

    for (int i = 0; i < input.size(); i++) {
        if (i > 0 && (mask & (1 << (i - 1))) != 0) {
            parts.add(List.copyOf(current));
            current = new ArrayList<>();
        }

        current.add(input.get(i));
    }

    parts.add(List.copyOf(current));
    return List.copyOf(parts);
}
```

Hàm này dành cho **input nhỏ** để liệt kê tất cả mask bằng `int`. Khi `n` lớn, số lượng phân đoạn tăng theo lũy thừa và phép dịch bit có giới hạn của kiểu `int`. Không nên dùng brute-force mọi mask cho tập một triệu phần tử.

### 6.2. Dùng exhaustive partition testing cho input nhỏ

```java
List<Integer> values = List.of(2, 4, 6, 8, 10);

int choices = 1 << (values.size() - 1); // 16 cách.

for (int mask = 0; mask < choices; mask++) {
    List<List<Integer>> parts =
        splitByMask(values, mask);

    // Kiểm tra phép gộp trên parts.
}
```

Với 5 phần tử, có 16 cách chia; đủ nhỏ để thử **toàn bộ**. Với 30 phần tử đã có hơn 500 triệu cách chia, cần chiến lược lấy mẫu khác.

### 6.3. Phân đoạn rỗng cần tạo thêm

Công thức `2^(n-1)` chỉ đếm **các khối liên tiếp không rỗng**. Nếu muốn kiểm tra identity, ta có thể đưa các khối rỗng vào trước, sau hoặc giữa các khối:

```java
List<List<Integer>> withEmpties = List.of(
    List.of(),
    List.of(2, 4),
    List.of(),
    List.of(6, 8, 10),
    List.of()
);
```

Sau khi bỏ các khối rỗng và nối các khối còn lại theo thứ tự, nguồn vẫn là `[2,4,6,8,10]`. Test phải kỳ vọng giống nhau.

## 7. Không chỉ chia khác: phải gộp theo các cây khác nhau

Cho ba phân đoạn `A`, `B`, `C`:

```text
Cây trái:
    combine(combine(A, B), C)

Cây phải:
    combine(A, combine(B, C))
```

Với bốn phân đoạn có thể thử thêm cây cân bằng:

```text
    combine(
        combine(A, B),
        combine(C, D)
    )
```

Nếu hàm gộp không kết hợp, các cấu trúc này có thể cho kết quả khác nhau **ngay cả khi phân đoạn đầu vào giữ nguyên**.

### 7.1. Lược đồ ba chiến lược

| Chiến lược | Cách nhóm | Điểm mạnh của test |
| --- | --- | --- |
| Gộp trái | `(((A⊕B)⊕C)⊕D)` | Bắt sai khác khi gộp dồn |
| Gộp phải | `(A⊕(B⊕(C⊕D)))` | Bắt vi phạm associativity |
| Gộp cân bằng | `((A⊕B)⊕(C⊕D))` | Gần với cách chia để song song |

Đối với một combiner **mutable**, phải **tạo bộ accumulator mới cho mỗi chiến lược**. Nếu dùng lại các object đã bị gộp ở cây trái để chạy cây phải, test có thể tự làm trùng dữ liệu rồi kết luận sai.

### 7.2. Sơ đồ cây gộp

```mermaid
flowchart TD
    A["Phần 1"] --> L["Combiner trái"]
    B["Phần 2"] --> L
    C["Phần 3"] --> R["Combiner phải"]
    D["Phần 4"] --> R
    L --> M["Combiner cuối"]
    R --> M
    M --> F["Finisher"]
```

Đây là sơ đồ **một cấu trúc gộp minh họa**, không phải lời cam kết JDK dùng chính cây đó mỗi lần `parallelStream()`.

### 7.3. Tương đương đầu ra là mục tiêu

Một collector có thể trả `ArrayList` mới, hoặc sửa `left` rồi trả `left`. Test nên so sánh **kết quả có nghĩa** sau finisher, không đòi mọi cây trả cùng object theo `==`. Điều bắt buộc là không mất, thêm trùng hoặc đảo dữ liệu ngoài hợp đồng.

## 8. Tự kiểm tra luật associativity bằng accumulator bất biến

Trước khi dùng `Collector` mutable, một mô hình bất biến giúp thấy luật rõ hơn:

```java
record Stats(long count, long sum) {
    Stats plus(Stats other) {
        return new Stats(
            Math.addExact(count, other.count()),
            Math.addExact(sum, other.sum())
        );
    }
}
```

Bài test ba phần:

```java
Stats a = new Stats(1, 2);
Stats b = new Stats(2, 10);
Stats c = new Stats(2, 18);

Stats left = a.plus(b).plus(c);
Stats right = a.plus(b.plus(c));

if (!left.equals(right)) {
    throw new AssertionError("Không kết hợp");
}
```

### 8.1. Test identity

```java
Stats neutral = new Stats(0, 0);

if (!neutral.plus(a).equals(a)) {
    throw new AssertionError("Sai đơn vị trái");
}

if (!a.plus(neutral).equals(a)) {
    throw new AssertionError("Sai đơn vị phải");
}
```

### 8.2. Test nhiều bộ dữ liệu hơn

Các trường hợp đáng thử:

- `(0, 0)` với trạng thái bất kỳ.
- Trạng thái có tổng bằng `0` nhưng count lớn hơn 0.
- Tổng âm, tổng dương, nhiều phần triệt tiêu nhau.
- Một phần rất lớn và nhiều phần nhỏ.
- Các bộ thỏa miền số học không overflow.

Đừng nhầm `Stats(count=0,sum=0)` với một báo cáo không có thông tin **nếu nghiệp vụ còn yêu cầu minimum, maximum hoặc thông tin lỗi**. Khi cần nhiều trường hơn, kiểu trung gian phải lưu đủ dữ liệu để phép gộp đúng.

## 9. Khi accumulator mutable, phép thử cần các object độc lập

Java `Collector` thường dùng một vùng chứa `A` mutable. Ví dụ:

```java
final class MutableStats {
    long count;
    long sum;

    void add(Integer value) {
        count = Math.addExact(count, 1L);
        sum = Math.addExact(sum, value.longValue());
    }

    MutableStats merge(MutableStats other) {
        count = Math.addExact(count, other.count);
        sum = Math.addExact(sum, other.sum);
        return this;
    }

    Stats finish() {
        return new Stats(count, sum);
    }
}
```

`merge` **thay đổi `this`** rồi trả lại nó. Đây là mẫu hợp lệ cho combiner khi các container thuộc quyền quản lý của phép collect và không bị chia sẻ ngoài ý muốn.

### 9.1. Collector đầy đủ

```java
static Collector<Integer, MutableStats, Stats> statsCollector() {
    return Collector.of(
        MutableStats::new,
        MutableStats::add,
        MutableStats::merge,
        MutableStats::finish
    );
}
```

Ở đây:

- `T = Integer`: phần tử dữ liệu.
- `A = MutableStats`: vùng chứa đếm và cộng.
- `R = Stats`: record kết quả.
- Không khai báo `IDENTITY_FINISH`, vì finisher **chuyển từ mutable object sang record**.

### 9.2. Hàm giúp tích lũy một phân đoạn

```java
static MutableStats accumulate(
    List<Integer> part,
    Collector<Integer, MutableStats, Stats> c
) {
    MutableStats acc = c.supplier().get();

    for (Integer value : part) {
        c.accumulator().accept(acc, value);
    }

    return acc;
}
```

Mỗi lần gọi tạo `MutableStats` mới. Đây là điểm quan trọng nhất để test không vô tình **gộp một container với chính nó**.

### 9.3. Buộc combiner được thực thi

```java
var c = statsCollector();

MutableStats left = accumulate(
    List.of(2, 4), c
);

MutableStats right = accumulate(
    List.of(6, 8, 10), c
);

MutableStats merged = c.combiner().apply(left, right);
Stats result = c.finisher().apply(merged);

// result phải bằng Stats(5, 30).
```

Một test dạng này **chắc chắn gọi combiner**, không trông đợi scheduler của parallel stream làm thay.

## 10. Những lỗi chỉ xuất hiện khi gộp từng phần

### 10.1. Combiner bỏ quên phần bên phải

```java
BinaryOperator<List<Integer>> broken =
    (left, right) -> left;
```

Một phép thu thập tuần tự có thể không gọi combiner nên vẫn trông đúng. Khi chia thành `[2,4]` và `[6,8,10]`, kết quả chỉ còn `[2,4]`.

**Test nên có:** hai container đều không rỗng, gọi combiner trực tiếp và kiểm tra đủ phần tử.

### 10.2. Combiner gộp cả hai phần hai lần

```java
BinaryOperator<List<Integer>> duplicate =
    (left, right) -> {
        left.addAll(right);
        left.addAll(right); // Sai: thêm một lần nữa.
        return left;
    };
```

**Test nên có:** phân đoạn phải có ít nhất một phần tử; kiểm tra cả số lượng lẫn nội dung. Nếu chỉ kiểm tra `containsAll`, dữ liệu bị thêm trùng có thể không bị phát hiện.

### 10.3. Combiner đổi thứ tự

```java
BinaryOperator<List<String>> reverseOrder =
    (left, right) -> {
        right.addAll(left);
        return right;
    };
```

Nếu kết quả phải giữ encounter order, combiner này sai. `[A]` gộp `[B,C]` cho `[B,C,A]` thay vì `[A,B,C]`.

**Test nên có:** dữ liệu phân biệt được vị trí, ví dụ chuỗi `A,B,C`, và so sánh toàn bộ `List` theo thứ tự.

### 10.4. Supplier dùng singleton mutable

```java
List<Integer> shared = new ArrayList<>();

Supplier<List<Integer>> brokenSupplier = () -> shared;
```

Nhiều “container” trong test thực ra cùng địa chỉ object. Gộp hai phần có thể nhân đôi cả vùng chứa, thậm chí gây race khi chạy song song.

**Test nên có:** tạo hai accumulator qua supplier, khẳng định chúng không phải cùng instance mutable, sau đó tích lũy và gộp. Test về **ownership** bổ trợ các luật giá trị.

### 10.5. Finisher chạy quá sớm

Giả sử accumulator giữ `(sum,count)`, finisher tính `average=sum/count`. Nếu kết thúc từng phần thành average rồi gộp averages bằng trung bình không trọng số, kết quả có thể sai.

```text
Phần 1: [2]          → avg = 2
Phần 2: [8, 10, 12]  → avg = 10

Sai:
(2 + 10) / 2 = 6

Đúng:
(2 + 8 + 10 + 12) / 4 = 8
```

**Test nên có:** các phân đoạn có **kích thước không bằng nhau**. Chỉ chia hai phần cùng số phần tử có thể che bug trung bình của trung bình.

## 11. Gộp dữ liệu có thứ tự: associative chưa đủ nếu đổi vị trí

Với đầu vào:

```java
List<String> events = List.of(
    "CREATED",
    "PAID",
    "SHIPPED"
);
```

Nếu phép gộp là nối danh sách theo thứ tự:

```java
static List<String> concat(
    List<String> left,
    List<String> right
) {
    List<String> result = new ArrayList<>(left);
    result.addAll(right);
    return List.copyOf(result);
}
```

Thử:

```java
List<String> a = List.of("CREATED");
List<String> b = List.of("PAID");
List<String> c = List.of("SHIPPED");

List<String> left = concat(concat(a, b), c);
List<String> right = concat(a, concat(b, c));

left.equals(right); // true
```

Nhưng đổi thứ tự phân đoạn:

```java
concat(b, a); // ["PAID", "CREATED"], không phải ["CREATED", "PAID"].
```

### 11.1. Encounter order và cây gộp

Với nguồn `List` ordered, phép collect cần giữ encounter order nếu hợp đồng của collector và terminal operation yêu cầu. **Tự xây cây gộp trong test phải giữ thứ tự các phân đoạn**.

Kết quả của `Collectors.joining(",")` trên một ordered stream có thể được so theo chuỗi đúng thứ tự. Không nên gắn `UNORDERED` vào collector nếu thứ tự thực sự có ý nghĩa.

### 11.2. Nối chuỗi có dấu phân cách: tránh lỗi ở biên khối

Nếu tự viết combiner cho CSV, cần xử lý dấu phẩy đúng ở ranh giới:

```text
Phần 1: "A,B"
Phần 2: "C,D"

Gộp đúng: "A,B,C,D"
Sai:      "A,BC,D"
Sai:      "A,B,,C,D"
```

Thay vì tái tạo bằng chuỗi thô dễ sai, có thể dùng `Collectors.joining(",")` hoặc `StringJoiner` để giữ thông tin về dấu phân cách. Test với **phần rỗng, phần một phần tử và phần nhiều phần tử**.

### 11.3. Ordered không đồng nghĩa callback chạy tuần tự

`parallelStream` có thể xử lý các phần ở nhiều thread và theo lịch khác nhau, dù kết quả `toList()` hoặc `joining` giữ thứ tự nguồn theo hợp đồng. Không dùng thứ tự log hoặc `System.out.println` bên trong mapper làm oracle cho encounter order.

## 12. Gộp các nhóm không thứ tự: thêm phép kiểm tra phù hợp

Một số kết quả không phụ thuộc encounter order, chẳng hạn tập mã khách hàng duy nhất:

```java
Set<String> ids = Stream.of(
    "u-1", "u-2", "u-1"
).collect(Collectors.toSet());

// Nội dung tập: {"u-1", "u-2"}.
```

Phép **hợp tập hợp** có identity là tập rỗng và có tính kết hợp; nó cũng giao hoán và lũy đẳng về nội dung:

```text
A ∪ ∅ = A
(A ∪ B) ∪ C = A ∪ (B ∪ C)
A ∪ B = B ∪ A
A ∪ A = A
```

Vì vậy có thể thêm test **đổi thứ tự phần** nếu mục tiêu là nội dung `Set`, nhưng không nên yêu cầu thứ tự lặp của `HashSet`.

### 12.1. Nhóm theo khóa

Giả sử các phần dữ liệu trả:

```text
Part A: {"Hà Nội": 2, "Huế": 1}
Part B: {"Hà Nội": 3, "Đà Nẵng": 1}

Kết quả gộp:
{"Hà Nội": 5, "Huế": 1, "Đà Nẵng": 1}
```

Phép gộp cần **cộng giá trị của khóa trùng**. Nếu combiner dùng `putAll` đơn thuần, một phía sẽ ghi đè phía kia và mất số đếm.

Ví dụ ý tưởng:

```java
static Map<String, Long> mergeCounts(
    Map<String, Long> first,
    Map<String, Long> second
) {
    Map<String, Long> result = new HashMap<>(first);

    second.forEach((key, count) ->
        result.merge(key, count, Math::addExact)
    );

    return Map.copyOf(result);
}
```

**Test nên có:** khóa chỉ ở bên trái, chỉ ở bên phải, xuất hiện cả hai phía, phần rỗng và các phân đoạn có số phần tử khác nhau. `Map.copyOf` không chấp nhận key/value null; nếu miền cho phép null phải chọn mô hình khác.

### 12.2. Không dùng thứ tự duyệt map làm tiêu chuẩn chung

`HashMap` không bảo đảm encounter order khi duyệt, nên so sánh `Map.equals` (nội dung) thay vì chuỗi `toString` có thứ tự key tùy ý. Nếu nghiệp vụ yêu cầu thứ tự, dùng kiểu map và collector có hợp đồng thứ tự rõ ràng rồi test theo hợp đồng đó.

## 13. Trường hợp biên của phân đoạn: rỗng, một phần tử, lệch và nhiều khối

Một ma trận test hữu ích:

| Dữ liệu | Kiểu chia | Điều phát hiện |
| --- | --- | --- |
| `[]` | `[]` hoặc một khối rỗng theo giao thức test | Supplier/finisher với nguồn rỗng |
| `[A]` | `[A]` | Accumulator cho một phần tử |
| `[A]` | `[] \| [A] \| []` | Phần tử đơn vị |
| `[A,B]` | `[A] \| [B]` | Combiner thực sự gộp hai bên |
| `[A,B,C]` | `[A] \| [B] \| [C]` | Cây trái và cây phải |
| `[A,B,C,D]` | `[A] \| [B,C,D]` | Hai nhóm lệch kích thước |
| `[A,B,C,D]` | `[A,B,C] \| [D]` | Lệch theo chiều ngược |
| Dữ liệu có duplicate | Chia quanh vị trí trùng | Không bỏ nhầm hoặc nhân đôi dữ liệu |
| Dữ liệu có số âm, 0 | Chia ở các điểm khác nhau | Không giả định mọi phần đều dương |
| Dữ liệu rất lớn | Chia ngẫu nhiên có seed | Kiểm tra thêm ngoài tập exhaustive nhỏ |

### 13.1. Khối rỗng không nhất thiết được scheduler tạo

Trong `parallelStream`, không có cam kết rằng JDK sẽ tạo accumulator cho một phân đoạn rỗng theo cách test cần. Vì vậy, **hãy tạo khối rỗng thủ công** khi kiểm tra identity của combiner.

### 13.2. Một phần tử vẫn có nhiều cây khi thêm khối rỗng

```text
[A]
[A] | []
[] | [A]
[] | [A] | []
```

Những trường hợp này giúp phát hiện lỗi supplier không trung tính hoặc xử lý phần rỗng sai.

### 13.3. Tập ngẫu nhiên không thay thế tập biên

Nếu generator sinh số từ 1 đến 100, nó sẽ không bao giờ kiểm tra `0`, giá trị âm, danh sách rỗng hoặc overflow. Thiết kế generator phải **chủ động đưa trường hợp biên vào**, không chỉ hy vọng chúng xuất hiện.

## 14. Khi nào phép gộp cần nhiều thông tin trung gian hơn?

Một bài toán điển hình là **trung bình cộng**. Dùng mỗi phần có:

```java
record AverageOnly(double average) {}
```

là không đủ để kết hợp đúng hai nhóm **khác kích thước**. Cần giữ ít nhất `sum` và `count`:

```java
record SumCount(long sum, long count) {
    SumCount plus(SumCount other) {
        return new SumCount(
            Math.addExact(sum, other.sum()),
            Math.addExact(count, other.count())
        );
    }

    double average() {
        return count == 0
            ? 0.0
            : (double) sum / count;
    }
}
```

Với `[2]` và `[8, 10, 12]`:

```text
Phần 1: (sum=2, count=1)
Phần 2: (sum=30, count=3)

Gộp: (sum=32, count=4)
Average: 32 / 4 = 8
```

### 14.1. Test với các nhóm có cùng trung bình chưa đủ

Nếu cả hai nhóm đều có average `5`, phép trung bình của trung bình sẽ tình cờ cho `5` dù implementation sai. Dùng nhóm **khác trung bình và khác kích thước** để phát hiện lỗi.

### 14.2. Finisher là nơi tính kết quả cuối

Với `Collector<T, SumCountAcc, Double>`, finisher có thể tính average. Khi test chia–gộp, hãy giữ **trạng thái trung gian cho đến cuối** rồi gọi finisher một lần. Không mặc định tính average cho từng phần rồi dùng average đó như một accumulator mới.

### 14.3. Lỗi miền cần có hợp đồng riêng

Nếu không có phần tử, average toán học không được xác định. Ví dụ trên chọn `0.0` theo quy ước minh họa; một API khác có thể trả `OptionalDouble.empty()` hoặc kết quả có kiểu. Test cần theo **hợp đồng được công bố**, không mặc định rỗng phải có average 0.

## 15. Nguy cơ tràn số và dấu phẩy động trong kiểm thử tính kết hợp

Luật đại số thường được phát biểu trên **tập giá trị và phép toán có miền xác định rõ**. Trong phần mềm, kiểu máy có giới hạn.

### 15.1. Cộng số nguyên theo Java

Nếu dùng phép cộng `long` thông thường, giá trị có thể tràn theo quy tắc biểu diễn số nguyên Java, không phải phép cộng số học trên vô hạn số nguyên. Nếu dùng `Math.addExact`, phép tính sẽ **ném `ArithmeticException`** khi một bước trung gian tràn.

Trường hợp đáng lưu ý:

```java
long a = Long.MAX_VALUE;
long b = 1L;
long c = -1L;

// Math.addExact(Math.addExact(a, b), c)
// ném ArithmeticException tại a+b.

// Math.addExact(a, Math.addExact(b, c))
// cho Long.MAX_VALUE vì b+c=0.
```

Vì thế **không được tuyên bố** mọi cây gộp dùng `Math.addExact` có kết quả/exception giống nhau trên mọi input `long`, dù tổng toán học cuối cùng nằm trong miền. Các phép thử property-based phải:

- Giới hạn dữ liệu để **mọi tổng trung gian cần xét** không tràn; hoặc
- Đổi sang một mô hình số học tổng quát như `BigInteger`; hoặc
- Xác định rõ chính sách lỗi và thứ tự gộp nếu hệ thống cần phát hiện overflow theo cách cụ thể.

### 15.2. Cộng `double` không kết hợp chính xác

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c; // 1.0
double right = a + (b + c); // Thường là 0.0
```

Các phép tính dấu phẩy động dùng độ chính xác hữu hạn, nên thay cây gộp có thể đổi kết quả làm tròn. Với thống kê số thực:

- Định nghĩa tolerance có căn cứ miền.
- Kiểm tra NaN, infinity, số âm và phân bố độ lớn.
- Cân nhắc thuật toán tổng có bù sai số hoặc kỹ thuật số học phù hợp.
- Đừng dùng `assertEquals` bit-for-bit nếu API chỉ bảo đảm gần đúng.

### 15.3. Kết quả bằng nhau có thể không đủ cho lỗi

Nếu một phép gộp có thể trả `Result<Stats, Error>`, test cũng cần xác định **chính sách gộp lỗi**: dừng ở lỗi đầu tiên theo thứ tự, ưu tiên lỗi nào, hay tích lũy tất cả lỗi. Mỗi lựa chọn có hệ quả khác đối với việc chia phân đoạn. Không được tự ý bỏ các error value như “phân đoạn rỗng”.

## 16. Property-based testing: sinh nhiều cách chia với seed tái hiện

Kiểm thử liệt kê mọi cách chia chỉ thích hợp với input ngắn. Với input lớn, có thể dùng **ngẫu nhiên có seed cố định** để chọn:

- Độ dài dãy.
- Giá trị trong miền hợp lệ.
- Vị trí cắt.
- Số khối rỗng.
- Hình dạng cây gộp (trái, phải, cân bằng).
- Các trường hợp cực trị hoặc nhóm kích thước rất lệch.

Một vòng lặp test Java 17 đơn giản:

```java
Random random = new Random(2026L);

for (int round = 0; round < 1_000; round++) {
    int size = random.nextInt(0, 13);

    List<Integer> sample = new ArrayList<>();

    for (int i = 0; i < size; i++) {
        sample.add(random.nextInt(-1_000, 1_001));
    }

    int mask = size < 2
        ? 0
        : random.nextInt(1 << (size - 1));

    List<List<Integer>> parts =
        splitByMask(sample, mask);

    // So sánh oracle tuần tự với nhiều cách gộp.
}
```

Đây là một cách minh họa với **size tối đa 12**, nên phép dịch bit an toàn và tổng rất nhỏ, không có overflow `long` trong ví dụ. Khi thay bằng dữ liệu thực, phải xem lại giới hạn.

### 16.1. Random không đồng nghĩa kiểm thử không xác định

Seed `2026L` làm generator phát cùng chuỗi giá trị trên cùng implementation theo hợp đồng `Random`. Nếu thất bại ở vòng thứ 472, in ra **seed, input, mask và cây gộp** để tái hiện.

Để test nhiều hơn, có thể chạy nhiều seed được công bố rõ trong CI. Không nên chỉ dùng seed lấy từ thời gian hệ thống mà không ghi lại nó khi test fail.

### 16.2. Framework property-based

Các thư viện như **jqwik** hoặc **QuickTheories** có thể hỗ trợ generator, phân phối dữ liệu, thống kê coverage và **shrinking** counterexample. Đây không phải API mặc định của JDK.

Ý tưởng property:

```text
For all valid lists xs
and for all valid contiguous partitions p of xs:

    finish(combine(accumulate(each partition p)))
        == oracle(xs)
```

Một property như vậy **không phải mã chạy được** cho tới khi định nghĩa generator và các hàm kiểm thử cụ thể. Mẫu Java hoàn chỉnh ở mục 19 có thể dùng trước khi đưa vào framework.

### 16.3. Shrinking giúp rút lỗi phức tạp

Giả sử một bộ dữ liệu 100 phần tử làm combiner sai. Shrinking có thể tìm được input chỉ gồm `[A,B]` bị mất phần tử phải. Một counterexample nhỏ giúp sửa nhanh hơn.

Tuy nhiên, shrinking phải giữ **điều kiện đầu vào hợp lệ và thứ tự dữ liệu có ý nghĩa**. Không nên rút gọn tùy tiện khiến bug biến mất hoặc thay đổi luật đang kiểm tra.

## 17. Vì sao so sánh sequential và parallel chưa đủ?

Một kiểm tra hữu ích:

```java
Stats sequential = values.stream()
    .collect(statsCollector());

Stats parallel = values.parallelStream()
    .collect(statsCollector());

assertEquals(sequential, parallel);
```

Nó phát hiện một số lỗi, nhưng có giới hạn:

1. Với input nhỏ, implementation có thể **không chia dữ liệu** theo cách cần phát hiện.
2. Một lần chạy chỉ quan sát **một số cách chia và lịch chạy**, không phải mọi cây.
3. Nếu **cả tuần tự và song song đều dùng chung một lỗi logic**, hai kết quả vẫn có thể bằng nhau.
4. Side effect, race hoặc thứ tự callback không bảo đảm sẽ bộc lộ ngay.
5. Nếu chỉ test output `count` mà bỏ `sum`, một lỗi mất thông tin vẫn có thể bị che.

### 17.1. Chiến lược mạnh hơn gồm ba lớp

- **Expected độc lập:** tính tay cho input nhỏ, reference implementation đơn giản cho input được sinh.
- **Gộp thủ công:** tự tạo container mỗi phần, buộc `combiner` và nhiều cây gộp chạy.
- **Pipeline thực:** so sánh `stream()` và `parallelStream()` để kiểm tra thêm hợp đồng tích hợp Stream.

Ba lớp bổ sung nhau. Không lớp nào tự chứng minh mọi hành vi trong mọi schedule/thread của hệ thống concurrent.

### 17.2. Không dựa vào số lần gọi combiner từ scheduler

Thêm `AtomicInteger` để đếm `combiner` trong một lần `parallelStream` có thể hữu ích khi khám phá implementation, nhưng **số lần gọi không phải hợp đồng nghiệp vụ**. Một test buộc có đúng 4 lần gọi combiner sẽ dễ gãy khi đổi JDK, kích thước input hoặc mức song song.

### 17.3. Parallelism không tự sửa tính kết hợp

Một callback thuần trên từng phần tử không đủ nếu combiner sai. Ngược lại, combiner associative cũng không cứu được một accumulator sửa nguồn đầu vào hoặc đọc trạng thái mutable dùng chung.

## 18. Ví dụ miền: gộp báo cáo đơn hàng theo lô

Giả sử mỗi đơn hàng có mã và tổng tiền theo **xu**, đã được tính, xác thực và không âm:

```java
record Order(String id, long payableCents) {
    Order {
        Objects.requireNonNull(id, "id");

        if (id.isBlank() || payableCents < 0) {
            throw new IllegalArgumentException("Đơn không hợp lệ");
        }
    }
}
```

Ta cần báo cáo:

```java
record RevenueSummary(long orderCount, long totalCents) {}
```

Một phép gộp bất biến:

```java
RevenueSummary plus(
    RevenueSummary a,
    RevenueSummary b
) {
    return new RevenueSummary(
        Math.addExact(a.orderCount(), b.orderCount()),
        Math.addExact(a.totalCents(), b.totalCents())
    );
}
```

Đây là **định nghĩa ý tưởng** cho hàm `plus` bên trong một class hoặc service; nó không sửa hai báo cáo đầu vào.

### 18.1. Bộ ví dụ có expected tính tay

```text
O-1: 20.000 xu
O-2: 30.000 xu
O-3:  5.000 xu
O-4: 45.000 xu

Expected:
  orderCount = 4
  totalCents = 100.000
```

Các phân đoạn:

```text
[O-1, O-2] | [O-3, O-4]
[O-1] | [O-2, O-3, O-4]
[] | [O-1, O-2, O-3] | [O-4]
```

phải cho cùng `RevenueSummary(4,100_000)` khi gộp đúng, với điều kiện số học không tràn.

### 18.2. Sai khác quan trọng giữa đếm đơn và đếm dòng hàng

Nếu đơn `O-1` có ba dòng sản phẩm, số lượng **đơn hàng** vẫn là 1. Một accumulator gộp ở cấp `LineItem` rồi tăng `orderCount` trên từng dòng sẽ trả sai.

Test cần nêu rõ **đơn vị đầu vào `T`** và chọn ví dụ có đơn nhiều dòng để bắt nhầm lẫn giữa “đơn” và “dòng”.

### 18.3. Không để phép gộp báo cáo thực hiện I/O

Nếu combiner ghi database, gửi event hoặc gọi hệ thống thanh toán, việc chia lại phân đoạn có thể gây **số lần hiệu ứng khác nhau**. Phép gộp nội bộ nên tính từ dữ liệu đã có; thao tác ghi báo cáo vào storage diễn ra một bước riêng ngoài lõi.

### 18.4. Nhất quán của snapshot

Các phép gộp đúng không bảo đảm toàn bộ report đúng nếu một phần dữ liệu lấy trước khi DB cập nhật, phần khác lấy sau. Cần xác định snapshot, mốc thời gian, transaction hoặc version khi truy xuất nguồn. **Đúng đại số không thay thế đúng dữ liệu nguồn**.

## 19. Chương trình Java 17+ hoàn chỉnh: thử mọi cách chia và nhiều cây gộp

Đặt mã sau vào file `PartitionMergeTestingDemo.java` rồi chạy với **JDK 17+**. Chương trình có một mô hình `Stats`, một `Collector` với accumulator mutable nội bộ và các phép kiểm thử **độc lập** với scheduling của parallel stream. Không cần thư viện ngoài.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.stream.Collector;
import java.util.stream.IntStream;

public class PartitionMergeTestingDemo {

    record Stats(long count, long sum) {}

    static final class MutableStats {
        long count;
        long sum;

        void add(Integer value) {
            count = Math.addExact(count, 1L);
            sum = Math.addExact(sum, value.longValue());
        }

        MutableStats merge(MutableStats other) {
            count = Math.addExact(count, other.count);
            sum = Math.addExact(sum, other.sum);
            return this;
        }

        Stats finish() {
            return new Stats(count, sum);
        }
    }

    static Collector<Integer, MutableStats, Stats> collector() {
        return Collector.of(
            MutableStats::new,
            MutableStats::add,
            MutableStats::merge,
            MutableStats::finish
        );
    }

    // Oracle đơn giản: không dùng combiner.
    static Stats reference(List<Integer> values) {
        long sum = 0L;

        for (int value : values) {
            sum = Math.addExact(sum, value);
        }

        return new Stats(values.size(), sum);
    }

    static <T> List<List<T>> splitByMask(
        List<T> input,
        int mask
    ) {
        if (input.isEmpty()) {
            return List.of(List.of());
        }

        List<List<T>> parts = new ArrayList<>();
        List<T> current = new ArrayList<>();

        for (int i = 0; i < input.size(); i++) {
            if (i > 0 && (mask & (1 << (i - 1))) != 0) {
                parts.add(List.copyOf(current));
                current = new ArrayList<>();
            }

            current.add(input.get(i));
        }

        parts.add(List.copyOf(current));
        return List.copyOf(parts);
    }

    static MutableStats accumulate(List<Integer> values) {
        var c = collector();
        MutableStats acc = c.supplier().get();

        for (int value : values) {
            c.accumulator().accept(acc, value);
        }

        return acc;
    }

    static Stats mergeFromLeft(
        List<List<Integer>> parts
    ) {
        MutableStats merged = new MutableStats();

        for (List<Integer> part : parts) {
            merged = merged.merge(accumulate(part));
        }

        return merged.finish();
    }

    static Stats mergeFromRight(
        List<List<Integer>> parts
    ) {
        MutableStats merged = new MutableStats();

        for (int i = parts.size() - 1; i >= 0; i--) {
            merged = accumulate(parts.get(i)).merge(merged);
        }

        return merged.finish();
    }

    // Phạm vi [start, end) và giữ thứ tự các phân đoạn.
    static MutableStats balancedAccumulator(
        List<List<Integer>> parts,
        int start,
        int end
    ) {
        if (start == end) {
            return new MutableStats();
        }

        if (end - start == 1) {
            return accumulate(parts.get(start));
        }

        int middle = start + (end - start) / 2;

        MutableStats left = balancedAccumulator(
            parts, start, middle
        );

        MutableStats right = balancedAccumulator(
            parts, middle, end
        );

        return left.merge(right);
    }

    static Stats mergeBalanced(
        List<List<Integer>> parts
    ) {
        return balancedAccumulator(
            parts, 0, parts.size()
        ).finish();
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static void checkPartitions(
        List<Integer> values
    ) {
        Stats expected = reference(values);
        Stats sequential = values.stream()
            .collect(collector());

        Stats parallel = values.parallelStream()
            .collect(collector());

        check(sequential.equals(expected),
            "Collector tuần tự sai: " + values);
        check(parallel.equals(expected),
            "Collector song song sai: " + values);

        int choices = values.size() < 2
            ? 1
            : 1 << (values.size() - 1);

        for (int mask = 0; mask < choices; mask++) {
            List<List<Integer>> parts =
                splitByMask(values, mask);

            check(mergeFromLeft(parts).equals(expected),
                "Gộp trái sai: " + parts);

            check(mergeFromRight(parts).equals(expected),
                "Gộp phải sai: " + parts);

            check(mergeBalanced(parts).equals(expected),
                "Gộp cân bằng sai: " + parts);
        }
    }

    public static void main(String[] args) {
        List<Integer> fixed =
            List.of(2, 4, 6, 8, 10);

        Stats expected = new Stats(5, 30);

        check(reference(fixed).equals(expected),
            "Oracle của ca tính tay sai");

        checkPartitions(fixed);  // 2^4 = 16 cách chia.
        checkPartitions(List.of());
        checkPartitions(List.of(7));
        checkPartitions(List.of(-5, 2, 0, 7, -4));

        // Kiểm tra identity với phân đoạn rỗng,
        // gồm trước, giữa và sau các khối có dữ liệu.
        List<List<Integer>> withEmpties = List.of(
            List.of(),
            List.of(2, 4),
            List.of(),
            List.of(6, 8, 10),
            List.of()
        );

        check(mergeFromLeft(withEmpties).equals(expected),
            "Khối rỗng làm sai gộp trái");

        check(mergeFromRight(withEmpties).equals(expected),
            "Khối rỗng làm sai gộp phải");

        check(mergeBalanced(withEmpties).equals(expected),
            "Khối rỗng làm sai gộp cân bằng");

        // Seed cố định giúp tái hiện ca lỗi.
        Random random = new Random(2026L);

        for (int round = 0; round < 1_000; round++) {
            int size = random.nextInt(0, 13);
            List<Integer> sample = new ArrayList<>();

            for (int i = 0; i < size; i++) {
                sample.add(random.nextInt(-1_000, 1_001));
            }

            checkPartitions(sample);
        }

        // Một collector tốt không phụ thuộc thứ tự
        // chạy callback; kiểm tra sự tương đương giá trị.
        Stats countAndSum = IntStream.rangeClosed(1, 1_000)
            .parallel()
            .boxed()
            .collect(collector());

        check(
            countAndSum.equals(new Stats(1_000, 500_500)),
            "Tổng lớn sai"
        );

        System.out.println("PASS: partition merge tests");
        System.out.println(expected);
        System.out.println(countAndSum);
    }
}
```

Đầu ra kỳ vọng:

```text
PASS: partition merge tests
Stats[count=5, sum=30]
Stats[count=1000, sum=500500]
```

### 19.1. Điều chương trình kiểm tra được

- Một **oracle tính tay** bảo đảm ca cơ bản là `(5,30)`.
- Một **reference implementation tuần tự** độc lập với `combiner`.
- Với `5` phần tử, tất cả `16` cách chia liên tiếp không rỗng.
- Ba chiến lược gộp: **trái, phải, cân bằng**.
- Nguồn rỗng, một phần tử, số âm, số dương, số 0.
- Phân đoạn rỗng ở đầu, giữa, cuối.
- Tập input được sinh bằng seed cố định trong miền không tràn.
- Phép collect thật theo hai cách `stream()` và `parallelStream()`.

### 19.2. Vì sao không dùng cùng accumulator ở ba chiến lược?

`MutableStats.merge` sửa receiver. Mỗi lần `mergeFromLeft`, `mergeFromRight` hoặc `mergeBalanced` gọi `accumulate(part)` sẽ tạo **container mới**. Nếu một test giữ lại danh sách `MutableStats` rồi dùng nó để tính nhiều cây, kết quả cây thứ hai có thể chứa dữ liệu đã bị gộp ở cây đầu.

Đó là lỗi **của test**, không phải lỗi của collector.

### 19.3. Vì sao vẫn chưa chứng minh đúng với mọi input?

- Input random trong chương trình nằm trong miền nhỏ và hữu hạn.
- Có thể còn bug chỉ xuất hiện với kiểu dữ liệu hoặc kích thước lớn khác.
- Các cây được thử là ba họ cấu trúc quan trọng, **không liệt kê mọi cây nhị phân có thể có** cho dữ liệu nhiều phần.
- Các phép gộp được kiểm tra không chứa I/O; vấn đề race và transaction bên ngoài còn cần kiểm thử khác.
- Chương trình không chạy benchmark; so sánh tuần tự và song song ở đây là **kiểm tra tính đúng**, không phải đo tốc độ.

Để tăng mức bao phủ, có thể sinh thêm cấu trúc cây ngẫu nhiên, giới hạn số học bằng `BigInteger` và dùng property-based framework có shrinking.

## 20. JUnit 5: viết test có tên và dữ liệu kiểm chứng rõ ràng

Với chương trình ở mục 19, có thể tạo một lớp kiểm thử **trong cùng package** để gọi các phương thức package-private.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class PartitionMergeTestingDemoTest {

    static Stream<Arguments> examples() {
        return Stream.of(
            Arguments.of(
                List.of(),
                new PartitionMergeTestingDemo.Stats(0, 0)
            ),
            Arguments.of(
                List.of(7),
                new PartitionMergeTestingDemo.Stats(1, 7)
            ),
            Arguments.of(
                List.of(2, 4, 6, 8, 10),
                new PartitionMergeTestingDemo.Stats(5, 30)
            ),
            Arguments.of(
                List.of(-5, 2, 0, 7, -4),
                new PartitionMergeTestingDemo.Stats(5, 0)
            )
        );
    }

    @ParameterizedTest
    @MethodSource("examples")
    void all_contiguous_partitions_match_hand_calculated_result(
        List<Integer> values,
        PartitionMergeTestingDemo.Stats expected
    ) {
        int choices = values.size() < 2
            ? 1
            : 1 << (values.size() - 1);

        for (int mask = 0; mask < choices; mask++) {
            var parts = PartitionMergeTestingDemo
                .splitByMask(values, mask);

            assertAll(
                () -> assertEquals(
                    expected,
                    PartitionMergeTestingDemo.mergeFromLeft(parts)
                ),
                () -> assertEquals(
                    expected,
                    PartitionMergeTestingDemo.mergeFromRight(parts)
                ),
                () -> assertEquals(
                    expected,
                    PartitionMergeTestingDemo.mergeBalanced(parts)
                )
            );
        }
    }

    @Test
    void empty_segments_are_neutral() {
        var parts = List.of(
            List.<Integer>of(),
            List.of(2, 4),
            List.<Integer>of(),
            List.of(6, 8, 10),
            List.<Integer>of()
        );

        var expected =
            new PartitionMergeTestingDemo.Stats(5, 30);

        assertAll(
            () -> assertEquals(
                expected,
                PartitionMergeTestingDemo.mergeFromLeft(parts)
            ),
            () -> assertEquals(
                expected,
                PartitionMergeTestingDemo.mergeFromRight(parts)
            ),
            () -> assertEquals(
                expected,
                PartitionMergeTestingDemo.mergeBalanced(parts)
            )
        );
    }

    @Test
    void parallel_collection_matches_oracle() {
        var values = List.of(2, 4, 6, 8, 10);

        var result = values.parallelStream()
            .collect(PartitionMergeTestingDemo.collector());

        assertEquals(
            new PartitionMergeTestingDemo.Stats(5, 30),
            result
        );
    }

    @Test
    void ordered_concat_preserves_encounter_order() {
        var a = List.of("A");
        var b = List.of("B", "C");
        var c = List.of("D");

        var left = PartitionMergeTestingDemoTest
            .concat(concat(a, b), c);

        var right = concat(a, concat(b, c));

        assertEquals(List.of("A", "B", "C", "D"), left);
        assertEquals(left, right);
    }

    static List<String> concat(
        List<String> first,
        List<String> second
    ) {
        var result = new java.util.ArrayList<>(first);
        result.addAll(second);
        return List.copyOf(result);
    }
}
```

### 20.1. Một lưu ý về tên method source

`@MethodSource("examples")` đọc phương thức `examples` trả `Stream<Arguments>`. Những giá trị này là **các ca cụ thể** có expected độc lập, không dựa vào kết quả của chính collector.

Nếu muốn báo rõ mask bị lỗi, có thể dùng `assertEquals(expected, actual, () -> "mask=" + mask + ", parts=" + parts)`. Trong vòng lặp Java, biến `mask` thay đổi nên lambda message supplier cần nắm **bản sao final của mask ở từng lượt** hoặc dùng chuỗi message được tạo ngay khi assert, tránh lỗi “local variables referenced from a lambda expression must be final or effectively final”.

### 20.2. Nếu dùng property-based framework

Có thể biến việc sinh `values` và `mask` thành arbitrary/generator, giới hạn miền để không tràn rồi so các cây gộp. Framework như **jqwik** hỗ trợ báo seed và shrinking; cần dependency và cấu hình riêng. Cách dùng cụ thể phụ thuộc phiên bản thư viện, nên không xem pseudocode `forAll` là API Java sẵn có.

### 20.3. Test tốt là test có thể chẩn đoán

Một failure hữu ích nên cho thấy:

- Input nguồn.
- Cách chia hoặc mask.
- Cây gộp (trái, phải, cân bằng).
- Expected, actual.
- Seed/vòng tạo dữ liệu nếu là random.

Không nên chỉ báo `"aggregation failed"` rồi buộc người sửa phải lần theo một triệu dữ liệu để tái hiện.

## 21. Những nhầm lẫn phổ biến

1. **“Collector chạy đúng tuần tự nghĩa là combiner đúng.”** Sai: tuần tự có thể không gọi combiner.
2. **“Chỉ cần so sánh stream với parallelStream một lần.”** Chưa đủ: không kiểm soát cách chia và số lần gộp.
3. **“Tính kết hợp nghĩa là được phép đảo các phân đoạn.”** Sai: kết hợp không đồng nghĩa giao hoán.
4. **“Gộp trái và gộp phải luôn cùng kết quả.”** Chỉ khi hợp đồng associativity phù hợp trên miền được xét.
5. **“Supplier trả cùng một ArrayList mutable để tiết kiệm bộ nhớ là ổn.”** Sai: chia sẻ accumulator có thể gây gộp với chính nó và race.
6. **“Khối rỗng không bao giờ ảnh hưởng nên khỏi test.”** Sai: lỗi identity có thể làm số giá trị mặc định tăng theo số khối.
7. **“Mỗi lần gộp một phần chỉ cần giữ left.”** Sai: sẽ mất dữ liệu bên phải.
8. **“Chỉ cần assert containsAll để kiểm tra danh sách.”** Yếu: có thể bỏ qua duplicate hoặc sai thứ tự.
9. **“Nếu gộp thống kê, lấy trung bình các average là đúng.”** Sai khi số lượng phần tử của từng nhóm khác nhau.
10. **“Chỉ cần kiểu kết quả R, không cần biết A.”** Sai: finisher có thể cần dữ liệu trung gian như sum/count.
11. **“Có thể finish từng phân đoạn rồi gộp bằng cùng combiner.”** Không được giả định nếu `A` và `R` khác kiểu hoặc luật khác nhau.
12. **“Kết quả của combiner phải là một instance mới.”** Không: mutable combiner có thể sửa và trả lại left.
13. **“Test các cây bằng cách tái dùng mutable accumulator đã gộp.”** Sai: có thể làm test tự thêm trùng dữ liệu.
14. **“Có thể test mọi partition của một triệu phần tử.”** Không thực tế: số cách chia tăng theo lũy thừa.
15. **“Kiểm thử random sẽ tự bao phủ dữ liệu rỗng và cực trị.”** Không nếu generator không sinh chúng.
16. **“Dùng seed ngẫu nhiên lấy theo giờ nhưng không lưu lại vẫn dễ tái hiện.”** Sai: cần lưu seed và counterexample.
17. **“`Math.addExact` bảo đảm mọi cách nhóm cho cùng một kết quả hoặc exception.”** Sai: overflow trung gian có thể phụ thuộc cây gộp.
18. **“Phép cộng double associative chính xác như số nguyên toán học.”** Sai: rounding có thể tạo khác biệt.
19. **“Một test đếm phần tử đủ kiểm tra gộp báo cáo.”** Sai nếu còn tổng tiền, loại lỗi hay thứ tự.
20. **“Đảo thứ tự map không ảnh hưởng gì vì Map.equals không quan tâm thứ tự.”** Chỉ đúng khi hợp đồng không yêu cầu encounter order; các API ordered map có thể cần kiểm thử thứ tự.
21. **“Gộp hai kết quả có type Result thì có thể bỏ mọi lỗi để lấy thành công.”** Sai: phải xác định chính sách ưu tiên/tích lũy lỗi.
22. **“Hàm thuần ở mỗi worker tự đảm bảo combiner đúng.”** Sai: luật gộp cần được kiểm tra riêng.
23. **“Pure aggregator không cần integration test.”** Sai: dữ liệu nguồn, DB snapshot, transaction, serialization và phân vùng thật cần các test thích hợp.
24. **“Test pass với 3 cây gộp chứng minh mọi cây đều đúng.”** Không: nó kiểm tra ba họ quan trọng; có thể tăng bằng test luật hoặc sinh thêm cây.
25. **“Parallel stream chắc chắn nhanh hơn.”** Không: overhead chia, gộp và contention có thể lớn hơn lợi ích.

## 22. Bài tập thực hành

**Bài 1 — Ý nghĩa partition.** Cho `[1,2,3,4]`, hãy liệt kê ít nhất bốn cách chia thành phân đoạn **liên tiếp** và giải thích vì sao `[3,4] | [1,2]` không còn giữ encounter order của nguồn.

**Bài 2 — Số cách chia.** Với dãy dài `n=5`, có bao nhiêu cách chia liên tiếp không rỗng? Dựa vào `n−1` khe để giải thích công thức.

**Bài 3 — Identity.** Với thống kê `(count,sum)` và phép gộp cộng từng trường, nêu phần tử trung tính. Viết hai test cho đơn vị trái và phải.

**Bài 4 — Associativity.** Với ba trạng thái `(1,2)`, `(2,10)`, `(2,18)`, tính kết quả của hai cây trái và phải. Vì sao đây là ví dụ tốt để bắt lỗi gộp không kết hợp?

**Bài 5 — Không giao hoán.** Dùng ba chuỗi `"A"`, `"B"`, `"C"` để minh họa phép nối chuỗi kết hợp được nhưng đổi thứ tự sẽ khác.

**Bài 6 — Combiner bỏ right.** Một collector dùng `(left,right) -> left`. Hãy tạo hai accumulator có dữ liệu để buộc test phát hiện mất phần bên phải, không cần chạy `parallelStream`.

**Bài 7 — Mutability của test.** Vì sao không nên tích lũy một lần rồi dùng cùng hai `MutableStats` để kiểm tra cả `combine(combine(A,B),C)` và `combine(A,combine(B,C))`? Viết cách tạo dữ liệu độc lập.

**Bài 8 — Khối rỗng.** Dữ liệu `[2,4,6]`, hãy tạo các phần `[] | [2,4] | [] | [6] | []`. So với kết quả gom trực tiếp và nêu bug supplier nào sẽ bị phát hiện.

**Bài 9 — Trọng số trung bình.** Một nhóm có dữ liệu `[2]`, nhóm khác `[8,10,12]`. Tính average đúng, average sai theo trung bình của hai average, và thiết kế kiểu A đủ thông tin.

**Bài 10 — Ordered collector.** Với `["CREATED","PAID","SHIPPED"]`, viết test gộp trái/phải giữ thứ tự. Có nên thử hoán vị phần để đòi cùng list không?

**Bài 11 — Grouping map.** Hai phân đoạn có số đếm `{"A":2,"B":1}` và `{"A":3,"C":1}`. Viết combiner không làm mất khóa `"A"` và một test cho kết quả đúng.

**Bài 12 — Java Collector.** Tạo `Collector<Integer, MutableStats, Stats>` có supplier, accumulator, combiner, finisher. Kiểm tra kiểu của bốn thành phần và giải thích vì sao không dùng `IDENTITY_FINISH`.

**Bài 13 — Oracle độc lập.** Cho input `[2,4,6,8,10]`, viết expected tính tay. Vì sao dùng `collect(...)` của chính collector cần test để làm oracle là yếu?

**Bài 14 — Mask.** Với `n=4` và mask `101` (bit 0, 2 bật), viết các phân đoạn được tạo theo quy tắc `splitByMask` ở mục 6.

**Bài 15 — Random với seed.** Viết vòng sinh input dài 0–12 gồm các số từ −1000 đến 1000, dùng seed cố định và test ba cây. Khi fail, cần ghi lại những thông tin nào?

**Bài 16 — Overflow.** Với `(Long.MAX_VALUE,1,-1)`, phân tích vì sao hai cây dùng `Math.addExact` có thể khác hành vi. Đề xuất cách giới hạn miền hoặc thay kiểu số để kiểm tra associativity.

**Bài 17 — Double.** Cho `(1e16,-1e16,1)`, tính hai cách nhóm. Có thể assert exact equality cho mọi input double không?

**Bài 18 — Parallel.** Vì sao `stream.collect(c).equals(parallelStream.collect(c))` hữu ích nhưng chưa đủ để chứng minh combiner thỏa luật?

**Bài 19 — Revenue.** Với bốn đơn 20.000, 30.000, 5.000 và 45.000 xu, thiết kế phép gộp `RevenueSummary` và ít nhất bốn ca partition có ý nghĩa.

**Bài 20 — Test toàn diện.** Lập ma trận test cho aggregator tổng hợp số lượng và tổng tiền: đầu vào rỗng, singleton, nhiều phần, khối rỗng, lệch kích thước, dữ liệu âm nếu được phép, số lớn, ordered/unordered, sequential/parallel. Chỉ ra ca nào thuộc unit test của combiner và ca nào thuộc integration/concurrency test.

### Gợi ý đáp án

- **Bài 1:** `[1,2,3,4]`, `[1] | [2,3,4]`, `[1,2] | [3,4]`, `[1] | [2] | [3,4]`; `[3,4] | [1,2]` đổi thứ tự nguồn.
- **Bài 2:** `2^(5−1)=16` cách vì có bốn khe độc lập chọn cắt/không cắt.
- **Bài 3:** `Stats(0,0)`; cả `empty.plus(a)` và `a.plus(empty)` bằng `a` khi so theo giá trị.
- **Bài 4:** Hai cây đều cho `Stats(5,30)` trong miền không tràn; dùng hai dạng nhóm để phát hiện combiner sai.
- **Bài 5:** `("A"+"B")+"C" = "A"+("B"+"C") = "ABC"`; nhưng `"AB" != "BA"`.
- **Bài 6:** Cho left chứa `[2,4]`, right `[6]`; sau combiner, expected phải chứa cả ba giá trị. Combiner chỉ trả left sẽ mất `6`.
- **Bài 7:** Mutable combiner có thể sửa receiver; phải tạo `A,B,C` mới cho mỗi cây hoặc sử dụng giá trị bất biến trong phép so sánh luật.
- **Bài 8:** Expected `Stats(3,12)`; supplier thêm giá trị `DEFAULT` hoặc trạng thái count/sum không trung tính sẽ làm kết quả phụ thuộc số khối.
- **Bài 9:** Trung bình đúng là `(2+8+10+12)/4=8`; sai nếu lấy `(2+10)/2=6`. Lưu `sum` và `count`, rồi finish sau gộp.
- **Bài 10:** Test `concat(concat(a,b),c)` và `concat(a,concat(b,c))` bằng cùng list theo thứ tự nguồn; không yêu cầu hoán vị nếu thứ tự có nghĩa.
- **Bài 11:** Dùng `result.merge(key,count,Long::sum)` hoặc `Math::addExact` theo miền; expected `{"A":5,"B":1,"C":1}`.
- **Bài 12:** `T=Integer`, `A=MutableStats`, `R=Stats`; finisher chuyển mutable sang record nên không phải identity finish.
- **Bài 13:** `Stats(5,30)` tính độc lập từ dữ liệu; dùng chính combiner làm oracle có thể lặp lại lỗi đang test.
- **Bài 14:** `101` cắt sau phần tử 1 và 3 của dãy `[A,B,C,D]` → `[A] | [B,C] | [D]`.
- **Bài 15:** `Random(2026L)`, tạo sample/mask và kiểm tra left/right/balanced; khi fail ghi seed, round, input, mask, phân đoạn và cây.
- **Bài 16:** `MAX+1` tràn và ném lỗi, còn `1+(-1)=0` rồi `MAX+0=MAX` thành công. Dùng miền không tràn mọi tổng trung gian hoặc `BigInteger` nếu cần kết hợp tổng quát.
- **Bài 17:** `(1e16 + -1e16) + 1 ≈ 1`; `1e16 + (-1e16 + 1) ≈ 0` do làm tròn. Cần policy sai số/thuật toán thích hợp.
- **Bài 18:** Scheduling có thể không dùng mọi cách chia; cả hai đường có thể cùng sai. Bổ sung oracle độc lập và gộp thủ công.
- **Bài 19:** `RevenueSummary(4,100_000)`; thử một khối, hai khối cân, hai khối lệch, một khối mỗi đơn, và khối rỗng.
- **Bài 20:** Unit test: supplier/accumulator/combiner/finisher, identity/associativity/ordered behavior trên phân đoạn cụ thể; integration test: Stream thật, parallel, snapshot DB, transaction và lỗi hạ tầng.

## Kết luận

**Kiểm thử phép gộp trên nhiều cách chia dữ liệu** là cách biến những luật đại số của Functional Programming thành **những kiểm tra có thể thực thi**. Một phép gộp đáng tin cậy cần giữ ý nghĩa đầu ra khi phân đoạn thay đổi và khi các nhánh được gộp theo những cây hợp lệ: **phần tử đơn vị không thêm thông tin, phép kết hợp không phụ thuộc cách nhóm**, và với dữ liệu có thứ tự thì **không tự hoán đổi các khối**.

Bộ kiểm thử tốt cần bắt đầu từ **oracle độc lập**, tạo **nhiều phân đoạn và cả khối rỗng**, tự gọi **combiner** trên các accumulator độc lập, so các cây **trái/phải/cân bằng**, rồi bổ sung **sequential/parallel Stream** và property-based tests có seed. Với thống kê, phải giữ đủ thông tin trung gian như `(sum,count)` thay vì gộp những giá trị đã finish không còn trọng số. Với số máy, cần xác định miền tràn và sai số của số thực trước khi đòi kết quả giống hệt nhau.

Kết quả không chỉ là một bộ test nhiều trường hợp hơn, mà là **một hợp đồng tổng hợp dữ liệu rõ ràng**. Khi logic phép gộp thuần, dữ liệu trung gian được sở hữu đúng và các luật được kiểm tra có hệ thống, ta có thể thay đổi kích thước lô hoặc chiến lược song song với độ tin cậy cao hơn — đồng thời vẫn tách các bài toán I/O, transaction và tính nhất quán của dữ liệu nguồn sang những lớp kiểm thử phù hợp.
