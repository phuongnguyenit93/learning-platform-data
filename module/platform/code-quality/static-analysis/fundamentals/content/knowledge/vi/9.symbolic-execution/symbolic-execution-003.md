# Tách trạng thái khi gặp nhánh và tích lũy ràng buộc

## Mục tiêu học tập

Khi chạy một phương thức Java với đầu vào cụ thể, chương trình đi qua một nhánh của mỗi câu lệnh `if` tại một thời điểm. **Thực thi ký hiệu** (*symbolic execution*) thay giá trị đầu vào chưa biết bằng ký hiệu, rồi theo dõi **nhiều đường đi khả thi** và các điều kiện cần để đi qua từng nhánh. Mỗi khi gặp một nhánh, bộ phân tích có thể tạo các trạng thái mới với những **ràng buộc đường đi** (*path constraints*). Bộ giải ràng buộc giúp xác định đường nào có thể xảy ra, đường nào mâu thuẫn và giá trị đầu vào nào tái hiện được một lỗi.

Trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, kỹ thuật này kết nối đồ thị luồng điều khiển (CFG), luồng dữ liệu, ngữ nghĩa Java, suy luận lỗi và bảo mật. Nó cũng giúp đọc cảnh báo, phân biệt lỗi thật với *false positive* và hiểu vì sao một quy tắc Java trong IDE, build hoặc CI có thể cần nhiều tài nguyên.

Sau bài học, bạn có thể:

1. Mô tả một trạng thái ký hiệu và vai trò của **biểu thức ký hiệu** cùng **điều kiện đường đi**.
2. Tách trạng thái qua các nhánh `if`, cập nhật ràng buộc ở nhánh đúng/sai và phát hiện nhánh bất khả thi.
3. Theo dõi một ví dụ Java từ đầu vào ký hiệu đến cảnh báo **chia cho 0**, rồi tìm bộ đầu vào cụ thể tái hiện.
4. Phân biệt truy vấn **SAT**, **UNSAT**, **UNKNOWN** hoặc timeout; không đánh đồng kết quả chưa giải được với đường an toàn.
5. Giải thích khác biệt giữa **tách đường** và **gộp trạng thái**, cũng như các giới hạn do vòng lặp, lời gọi hàm, heap và ngữ nghĩa số nguyên Java.
6. Dùng các ràng buộc tích lũy để đánh giá cảnh báo phân tích tĩnh một cách có căn cứ.

## 1. Trạng thái ký hiệu gồm những gì?

Với một phương thức Java, mô hình giản lược của trạng thái thực thi ký hiệu có thể viết:

```text
State = (pc, σ, PC)

pc : vị trí câu lệnh hoặc instruction hiện tại
σ  : môi trường ánh xạ biến -> biểu thức ký hiệu
PC : path condition, điều kiện để đi đến vị trí này
```

Trong thực tế, công cụ còn có thể theo dõi heap, stack lời gọi, đối tượng, exception, thread, trạng thái thư viện, giới hạn tài nguyên và bộ nhớ ký hiệu. Ta dùng mô hình ba thành phần trước để làm rõ cơ chế.

Ví dụ, với phương thức nhận hai tham số `int x` và `boolean enabled`:

```text
Đầu vào: x = X, enabled = E
σ = { x ↦ X, enabled ↦ E }
PC = true
```

`X` là **giá trị ký hiệu kiểu int Java**; `E` là **giá trị ký hiệu kiểu boolean**. `PC = true` nghĩa là chưa tích lũy điều kiện nào loại bớt đầu vào. Khi gặp `if (x > 0)`, bộ phân tích có thể tạo:

```text
Nhánh đúng: PC_then = PC ∧ (X > 0)
Nhánh sai:  PC_else = PC ∧ (X <= 0)
```

Hai trạng thái có thể cùng chỉ đến các dòng tiếp theo khác nhau. Không có nghĩa một lần chạy thực tế đồng thời thực hiện cả hai nhánh; bộ phân tích đang khám phá những **lần chạy có thể** khác nhau.

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Symbolic input** | Giá trị đầu vào chưa được ấn định | `X`, `E` |
| **Symbolic store** | Biểu thức của biến theo các đầu vào | `sum ↦ X + 2` |
| **Path condition (PC)** | Hội các điều kiện từ những nhánh đã chọn | `E ∧ X > 5` |
| **Fork / split** | Sinh trạng thái ứng với hai kết quả của điều kiện | `PC ∧ g` và `PC ∧ ¬g` |
| **Constraint solving** | Kiểm tra có đầu vào thỏa PC và điều kiện lỗi không | `X = 5` |
| **Path pruning** | Loại trạng thái có PC mâu thuẫn, không có đầu vào thỏa | `X > 5 ∧ X = 5` |

## 2. Ví dụ Java: nhánh không thể đến và lỗi thật tại giá trị biên

Xét phương thức sau. Nhánh bên trong `if (x > base)` được viết cố ý để minh họa một đường **không khả thi**:

```java
public final class SymbolicScore {
    public static int score(int x, boolean premium) {
        int base = premium ? 5 : 10;

        if (x > base) {
            if (x == base) {
                return -1; // Không có đầu vào nào tới được.
            }
            return 100 / (x - base);
        }

        return 100 / (base - x);
    }
}
```

Có hai vấn đề khác nhau cần kiểm tra:

- **Nhánh bất khả thi:** nếu đã biết `x > base`, điều kiện tiếp theo `x == base` không thể đúng.
- **Lỗi chia cho 0 có thật:** nhánh cuối cho phép `x == base` vì điều kiện vào nhánh là `x <= base`; khi bằng nhau, `base - x = 0`.

Phân tích tĩnh cần chứng minh đúng cả hai điều, thay vì chỉ thấy cú pháp có phép chia và báo chung chung.

### 2.1. Bắt đầu bằng các ký hiệu

Đặt:

```text
X : symbolic int 32-bit, có dấu
P : symbolic boolean

σ₀ = { x ↦ X, premium ↦ P }
PC₀ = true
```

Biểu thức `premium ? 5 : 10` có thể được công cụ biểu diễn bằng hàm chọn `ite(P, 5, 10)` (*if-then-else*), hoặc tách thành hai trạng thái. Để thấy rõ cơ chế fork, ta **chọn cách tách**:

| Trạng thái sau phép chọn | Giá trị `base` trong `σ` | `PC` |
| --- | --- | --- |
| `S₁` — premium | `base = 5` | `P` |
| `S₂` — thường | `base = 10` | `¬P` |

Mỗi trạng thái đại diện một **lớp đầu vào**. Cả hai đều khả thi vì Java có thể nhận `premium = true` hoặc `premium = false`.

### 2.2. Tách tại điều kiện `x > base`

Từ `S₁`, khi kiểm tra `X > 5`:

```text
S₁T: PC = P ∧ (X > 5)       // nhánh true
S₁F: PC = P ∧ (X <= 5)      // nhánh false
```

Từ `S₂`, khi kiểm tra `X > 10`:

```text
S₂T: PC = ¬P ∧ (X > 10)
S₂F: PC = ¬P ∧ (X <= 10)
```

Như vậy, sau hai điều kiện, có **bốn trạng thái** đang xét. Đây là minh họa về khả năng số đường đi tăng nhanh khi nhiều điều kiện được khám phá.

Lưu ý: nhánh `false` của `x > base` là `x <= base`, **bao gồm bằng nhau**. Chỉ cần đổi dấu `<=` thành `<` trong phép suy luận sẽ bỏ lỡ lỗi chia cho 0 tại ranh giới.

### 2.3. Điều kiện lồng nhau trở thành UNSAT

Ở `S₁T` đã có `X > 5`. Khi thực thi ký hiệu đi vào `if (x == base)`, nó tách thêm:

```text
S₁T_then:
    PC = P ∧ (X > 5) ∧ (X == 5)      // UNSAT

S₁T_else:
    PC = P ∧ (X > 5) ∧ (X != 5)      // SAT
```

Vì một giá trị không thể vừa lớn hơn 5 vừa bằng 5, bộ giải kết luận **UNSAT** (*unsatisfiable*). Trạng thái ở `return -1` bị **prune**, tức không cần phân tích tiếp.

Tương tự với nhánh thường:

```text
¬P ∧ (X > 10) ∧ (X == 10)           // UNSAT
```

Đây là một ví dụ cho thấy thực thi ký hiệu **không chỉ lần theo cạnh CFG**; nó còn xét xem những điều kiện trên cả đường đi có thể **đồng thời** đúng hay không.

### 2.4. Truy vấn tìm chia cho 0

Ở hai nhánh `x > base`, mẫu số `x - base` chắc chắn lớn hơn 0 và không bị tràn do trừ đi một hằng dương nhỏ từ giá trị `int` lớn hơn hằng đó. Do vậy, không có chia cho 0 trên các đường này.

Ở nhánh `false`, mẫu số là `base - x`. Bộ phân tích tìm lỗi bằng cách kiểm tra **điều kiện đường đi VÀ điều kiện mẫu số bằng 0**.

Với premium:

```text
PC = P ∧ (X <= 5)
Bad = (5 - X == 0)

Truy vấn:
P ∧ (X <= 5) ∧ (5 - X == 0)

Kết quả: SAT
Ví dụ mô hình: P = true, X = 5
```

Với khách thường:

```text
PC = ¬P ∧ (X <= 10)
Bad = (10 - X == 0)

Truy vấn:
¬P ∧ (X <= 10) ∧ (10 - X == 0)

Kết quả: SAT
Ví dụ mô hình: P = false, X = 10
```

Hai kết quả **SAT** cung cấp hai bộ đầu vào có thể kiểm tra trực tiếp:

```java
SymbolicScore.score(5, true);   // ArithmeticException: / by zero
SymbolicScore.score(10, false); // ArithmeticException: / by zero
```

Ta đã tìm được **đường lỗi khả thi**. Đây là bằng chứng mạnh hơn câu “công cụ thấy mẫu số có thể bằng 0” vì có thể tái hiện bằng đầu vào cụ thể, với giả định mã được biên dịch/thực thi đúng như ví dụ.

## 3. Nhìn toàn bộ quá trình trên CFG

```mermaid
flowchart TD
    E([Entry: X, P]) --> B{"premium?"}
    B -- "true; PC=P" --> P5["base=5"]
    B -- "false; PC=¬P" --> P10["base=10"]
    P5 --> C5{"X > 5?"}
    P10 --> C10{"X > 10?"}
    C5 -- "true" --> Q5{"X == 5?"}
    C10 -- "true" --> Q10{"X == 10?"}
    Q5 -- "true: UNSAT" --> U5["Prune"]
    Q10 -- "true: UNSAT" --> U10["Prune"]
    Q5 -- "false" --> A5["100 / (X - 5), mẫu số != 0"]
    Q10 -- "false" --> A10["100 / (X - 10), mẫu số != 0"]
    C5 -- "false: X <= 5" --> D5["100 / (5 - X)"]
    C10 -- "false: X <= 10" --> D10["100 / (10 - X)"]
    D5 --> V5{"X == 5?"}
    D10 --> V10{"X == 10?"}
    V5 -- "SAT" --> F5["Chia cho 0: X=5"]
    V10 -- "SAT" --> F10["Chia cho 0: X=10"]
    V5 -- "X < 5" --> N5["Trả kết quả bình thường"]
    V10 -- "X < 10" --> N10["Trả kết quả bình thường"]
    A5 --> N([Normal exit])
    A10 --> N
    N5 --> N
    N10 --> N
    F5 --> EX([Exceptional exit])
    F10 --> EX
```

Sơ đồ này minh họa cả **cạnh điều khiển của chương trình** và **truy vấn phân tích tại điểm chia**. Hai nút `X == 5?` / `X == 10?` nằm sau phép chia ở phần nhánh `false` là **điều kiện lỗi do analyzer thêm để kiểm tra mẫu số**, không phải một câu lệnh `if` có thật trong mã nguồn.

Điều này phân biệt được **CFG chương trình** với **đồ thị trạng thái ký hiệu**: một CFG có thể có một block, nhưng analyzer tách block đó thành nhiều trạng thái mang `PC` khác nhau. Sơ đồ gộp cả hai loại thông tin để minh họa.

### Bảng rút gọn các đường đi

| Điều kiện đầu vào | Mẫu số của phép chia thực tế | Kết quả phân tích |
| --- | --- | --- |
| `P ∧ X > 5` | `X - 5 >= 1` | Không chia cho 0 |
| `P ∧ X == 5` | `5 - X = 0` | **Lỗi thật** |
| `P ∧ X < 5` | `5 - X != 0` | Không chia cho 0 |
| `¬P ∧ X > 10` | `X - 10 >= 1` | Không chia cho 0 |
| `¬P ∧ X == 10` | `10 - X = 0` | **Lỗi thật** |
| `¬P ∧ X < 10` | `10 - X != 0` | Không chia cho 0 |

Trong Java, `int` có bề rộng 32 bit. Với `X` cực nhỏ, `5 - X` hoặc `10 - X` có thể **tràn số nguyên**, nên không được mặc định mẫu số dương chỉ từ `X < base`. Tuy vậy, nó vẫn **không bằng 0** khi `X < base` trong phạm vi giá trị `int` ở ví dụ này. Kết luận về **chia cho 0** vẫn đúng; còn giá trị thương có thể chịu ảnh hưởng bởi ngữ nghĩa Java.

## 4. Tích lũy ràng buộc hoạt động như thế nào?

Điều kiện đường đi được hình thành bằng cách kết hợp các điều kiện nhánh trên một đường, thường ở dạng:

```text
PC₀ = true
PC₁ = PC₀ ∧ g₁
PC₂ = PC₁ ∧ ¬g₂
PC₃ = PC₂ ∧ g₃
...
```

Với một nhánh `if (guard)`:

```text
fork(state, guard):
    trueState.PC  := state.PC ∧ guard
    falseState.PC := state.PC ∧ ¬guard
    giữ lại các trạng thái có PC khả thi
```

**Cập nhật phép gán:** Khi chương trình thực hiện `y = x + 2`, bộ phân tích đặt biểu thức ký hiệu của `y` thành `X + 2` (theo kiểu Java phù hợp). Khi gặp `if (y == 4)`, điều kiện nhánh sẽ tương đương `X + 2 == 4`, nếu không có thay đổi khác.

**Cập nhật khi gán lại:** Công cụ cần phân biệt **giá trị cũ** và **giá trị mới**. Có thể dùng phiên bản kiểu SSA:

```java
int y = x + 2;
y = y * 2;
if (y == 8) {
    // ...
}
```

Một cách biểu diễn:

```text
y₁ = X + 2
y₂ = y₁ * 2
Nhánh đúng: PC ∧ (y₂ == 8)
```

Đối với đầu vào bình thường không tràn, điều kiện trên gợi ý `X == 2`; với số nguyên Java có tràn, kết quả của phép nhân và cộng phải được mô hình hóa theo **bit-vector 32-bit**, nên có thể tồn tại **nhiều nghiệm** hơn suy luận trên số nguyên toán học. Cần để solver giải theo đúng ngữ nghĩa Java thay vì tùy tiện rút gọn bằng các phép biến đổi trên số nguyên vô hạn.

## 5. Từ path condition đến SAT, UNSAT và UNKNOWN

Nhiều công cụ thực thi ký hiệu sử dụng **SMT solver** (*Satisfiability Modulo Theories*) để giải điều kiện liên quan boolean, số học, bit-vector, mảng và các cấu trúc được hỗ trợ.

| Kết quả | Ý nghĩa đúng | Hành động phù hợp |
| --- | --- | --- |
| **SAT** | Tồn tại một phép gán thỏa công thức **theo mô hình đã khai báo** | Lấy nghiệm (*model*), chuyển thành đầu vào và tái hiện/kiểm tra |
| **UNSAT** | Không có phép gán nào thỏa công thức **theo mô hình đã khai báo** | Prune đường không khả thi |
| **UNKNOWN** | Bộ giải chưa thể khẳng định SAT hoặc UNSAT, ví dụ do hạn chế lý thuyết hoặc tài nguyên | Giữ sự không chắc chắn; không tuyên bố an toàn |
| **Timeout / bị hủy** | Chưa có kết luận tin cậy cho truy vấn | Ghi giới hạn, thử cấu hình khác hoặc xem xét thủ công |

Ví dụ truy vấn:

```text
X > 5 ∧ X == 5                => UNSAT
X <= 5 ∧ 5-X == 0            => SAT, một nghiệm X=5
X >= 6 ∧ X <= 10             => SAT, ví dụ X=6
X > 5 ∧ X < 5                => UNSAT
```

**Đừng nhầm SAT với “lỗi đã xảy ra ở production”.** SAT chỉ chứng minh rằng **mô hình của công cụ** có đầu vào thỏa công thức. Với mã Java không có phụ thuộc ngoài như `SymbolicScore`, ta có thể gọi trực tiếp bằng nghiệm để kiểm chứng. Với chương trình dùng database, network, reflection, native code hoặc môi trường phức tạp, nghiệm có thể dựa vào giả định chưa được hiện thực hóa.

### 5.1. Giả lập phép hỏi solver

Ta không cần biết cú pháp SMT-LIB để hiểu truy vấn. Tư duy tương đương:

```text
Đường tới sink:        P == true và X <= 5
Điều kiện lỗi tại sink: 5 - X == 0

Hỏi: có cặp (P, X) nào thỏa đồng thời?
Đáp: có, (true, 5).
```

Nếu công cụ xuất chuỗi điều kiện (*path trace*), hãy kiểm tra mọi ràng buộc từ đầu đến sink. Rất nhiều cảnh báo giả bắt nguồn từ việc không giữ được một quan hệ đã có ở nhánh trước đó.

## 6. Đánh giá nhánh ngắn mạch trong Java

Java đánh giá `&&` và `||` **ngắn mạch** theo thứ tự từ trái sang phải. Bộ phân tích phải tôn trọng điều này, đặc biệt khi biểu thức bên phải có dereference hoặc lời gọi hàm có tác dụng phụ.

Ví dụ:

```java
static int lengthWhenEnabled(String text, boolean enabled) {
    if (enabled && text != null) {
        return text.length();
    }
    return 0;
}
```

Đặt `E` là boolean ký hiệu và `S` là tham chiếu ký hiệu:

| Đường | Ràng buộc được tích lũy | Hành vi |
| --- | --- | --- |
| `E == false` | `¬E` | Không đánh giá `text != null`, trả 0 |
| `E == true`, `S == null` | `E ∧ (S == null)` | Trả 0 |
| `E == true`, `S != null` | `E ∧ (S != null)` | Gọi `length()` |

Trên đường đi tới `text.length()`, đã có ràng buộc `S != null`. Nếu analyzer báo `Possible NullPointerException` chỉ vì thấy biến có thể null ở đầu phương thức mà không giữ ràng buộc từ `if`, cảnh báo có thể là false positive. Cần kiểm tra cả các phép gán lại hoặc side effect trên đường thực tế trước khi kết luận.

Với `a || b`, vế phải chỉ được đánh giá nếu `a` sai. Với toán tử `condition ? left : right`, chỉ một nhánh biểu thức được thực hiện, dù công cụ có thể biểu diễn kết quả bằng `ite` và không tạo hai trạng thái tách biệt ở mọi bước.

## 7. Tách trạng thái khác với gộp trạng thái như thế nào?

**Thực thi ký hiệu theo đường đi** thường giữ nhiều bộ `(pc, σ, PC)` riêng cho các nhánh. Điều này giúp bảo toàn quan hệ giữa điều kiện và giá trị.

**Diễn giải trừu tượng** có thể hợp nhất (*join*) các trạng thái tại cùng một điểm CFG để giảm chi phí. Một hệ thống thực tế có thể kết hợp cả hai, dùng **state merging** hoặc **if-then-else expression** để tránh nhân số đường.

Ví dụ:

```java
int y;
if (flag) {
    y = 1;
} else {
    y = 2;
}
if (flag && y == 2) {
    throw new AssertionError("unreachable");
}
```

| Cách biểu diễn | Thông tin tại điểm hội tụ | Có thể chứng minh nhánh lỗi bất khả thi? |
| --- | --- | --- |
| Hai trạng thái tách biệt | `F ∧ y=1` hoặc `¬F ∧ y=2` | **Có**, nếu giữ điều kiện đủ chính xác |
| Gộp dùng biểu thức điều kiện | `y = ite(F,1,2)` | **Có**, nếu solver xử lý quan hệ `F` với `y` |
| Miền khoảng độc lập | `F` chưa biết, `y∈[1,2]` | **Có thể không**, vì không còn quan hệ giữa `F` và `y` |

Với miền khoảng độc lập, trạng thái giả `(F=true, y=2)` có thể xuất hiện sau join. Nó có thể dẫn đến cảnh báo sai tại `throw`, trong khi mô hình ký hiệu có giữ quan hệ nhận ra công thức `F ∧ ite(F,1,2)=2` là UNSAT.

Không phải mọi phân tích ký hiệu đều giữ tất cả đường riêng mãi. **Gộp có kiểm soát** là một kỹ thuật quan trọng để giảm chi phí; hiệu quả và độ chính xác phụ thuộc biểu diễn công thức, solver và ngân sách phân tích.

## 8. Tại sao số trạng thái có thể bùng nổ?

Với `n` nhánh boolean độc lập, mỗi nhánh đều khả thi và không được gộp, số tổ hợp đường có thể lên tới `2^n`. Ví dụ 10 điều kiện độc lập có thể tạo 1.024 đường; 20 điều kiện có thể tạo 1.048.576 đường.

```java
static int manyChoices(
        boolean a, boolean b, boolean c, boolean d) {
    int count = 0;
    if (a) count++;
    if (b) count++;
    if (c) count++;
    if (d) count++;
    return count;
}
```

Bốn điều kiện độc lập có 16 tổ hợp đầu vào boolean. Số đường **không nhất thiết** bằng `2^n` nếu điều kiện phụ thuộc nhau hoặc một số đường bị prune; vòng lặp và đệ quy có thể làm số đường rất lớn, thậm chí không có giới hạn hữu hạn nếu không đặt bound.

Các kỹ thuật thường gặp để kiểm soát:

- **Pruning bằng solver:** bỏ ngay đường có `PC` mâu thuẫn; ví dụ `X > 5 ∧ X == 5`.
- **State merging:** hợp nhất hai nhánh và giữ biểu thức điều kiện khi thích hợp.
- **Giới hạn độ sâu đường đi/vòng lặp/đệ quy:** giảm chi phí nhưng có thể bỏ sót lỗi nằm ngoài giới hạn.
- **Path prioritization:** ưu tiên các đường gần sink, đường chưa có coverage hoặc đường có khả năng lỗi.
- **Summaries và mô hình thư viện:** tránh mở lại toàn bộ thân hàm khi phân tích liên phương thức.
- **Concolic execution:** kết hợp chạy đầu vào cụ thể với thu thập và phủ định các path condition để khám phá những đường khác.

Một công cụ trả báo cáo sạch sau khi đạt giới hạn đường đi **không chứng minh không còn lỗi**. Cần biết ranh giới đã phân tích và những trạng thái chưa được khám phá.

## 9. Các đặc thù Java phải tôn trọng khi tích lũy ràng buộc

### 9.1. `int`, `long` và phép toán bit-vector

Java `int` có dấu 32-bit, `long` có dấu 64-bit. Cộng/trừ/nhân có thể **wraparound**. Phép chia nguyên cắt về 0; chia nguyên cho 0 ném `ArithmeticException`. Nếu công cụ diễn giải `int` như số nguyên toán học vô hạn, một số truy vấn SAT/UNSAT có thể sai.

Ví dụ:

```java
static boolean overflowCase(int x) {
    return x + 1 < x;
}
```

Với Java `int`:

```text
X = Integer.MAX_VALUE
X + 1 = Integer.MIN_VALUE
X + 1 < X  là true
```

Nếu coi `X` là số nguyên toán học không giới hạn, công thức `X + 1 < X` sẽ bị coi là UNSAT, bỏ sót một đường thực. Do đó, biểu diễn và bộ giải phải dùng **ngữ nghĩa đúng với kiểu Java** cho những quy tắc cần đánh giá overflow.

### 9.2. Null, tham chiếu đối tượng và heap

Khi điều kiện là `if (obj != null)`, trạng thái nhánh đúng nhận ràng buộc `obj ≠ null`. Nếu tiếp theo truy cập `obj.field`, phân tích còn phải mô hình hóa đối tượng và trường đó. Hai tham chiếu có thể trỏ đến **cùng một đối tượng**, khiến thao tác qua một biến thay đổi giá trị đọc qua biến kia (*alias*).

Ví dụ:

```java
static int readAfterUpdate(Box first, Box second) {
    first.value = 7;
    return second.value;
}

static final class Box {
    int value;
}
```

Nếu `first` và `second` cùng trỏ một đối tượng khác null, kết quả là 7; nếu khác đối tượng, kết quả phụ thuộc trạng thái của `second.value`. Nếu một tham chiếu null, truy cập có thể ném `NullPointerException`. Thực thi ký hiệu muốn suy luận đúng phải xét ràng buộc alias, trạng thái heap và đường ngoại lệ.

### 9.3. Mảng, chỉ số và ngoại lệ

Với `values[i]`, công cụ có thể cần phân tách đường:

```text
values == null                 -> NullPointerException
values != null ∧ i < 0         -> ArrayIndexOutOfBoundsException
values != null ∧ i >= length  -> ArrayIndexOutOfBoundsException
values != null ∧ 0 <= i < length -> đọc phần tử
```

Các ràng buộc này chỉ đúng nếu biểu thức tương ứng thực sự được thực thi. Với điều kiện ngắn mạch, một vế có thể bị bỏ qua. Trong mã có thay đổi trạng thái, thứ tự đánh giá của Java cũng cần được mô hình hóa.

### 9.4. Lời gọi hàm, framework và môi trường

Khi gặp lời gọi, công cụ có thể **đi vào phương thức được gọi** (interprocedural symbolic execution), dùng summary/hợp đồng, hoặc coi kết quả là ký hiệu mới. Mô hình quá rộng có thể tạo cảnh báo giả; bỏ qua tác động thật của hàm có thể bỏ sót lỗi.

Reflection, dynamic dispatch, dependency injection, I/O, database, native method, concurrency và string/regex phức tạp là các nguồn khó khăn. Kết quả SAT cho một mô hình thiếu ràng buộc môi trường có thể không chuyển thành lần chạy tái hiện được. Vì vậy phải biết công cụ đang giả định điều gì.

## 10. Đọc cảnh báo: từ đường đi ký hiệu đến phản ví dụ

Giả sử công cụ phân tích `SymbolicScore.score` báo:

```text
Rule: Possible division by zero
Method: score(int, boolean)
Sink: return 100 / (base - x)
Path:
  premium = true
  base = 5
  !(x > base)        tức x <= 5
  base - x = 0
Model: x = 5, premium = true
```

Người review có thể đối chiếu **từng ràng buộc với từng câu lệnh**:

1. `premium = true` dẫn đến `base = 5`.
2. `x = 5` làm điều kiện `x > base` sai; chương trình vào nhánh cuối.
3. `base - x = 0`; Java ném `ArithmeticException` khi chia nguyên cho 0.
4. Test tái hiện xác nhận hành vi của bản build tương ứng.

Ngược lại, nếu báo `return -1` có thể được chạy, hãy hỏi tool có giữ `X > base` khi kiểm tra `X == base` không. Công thức hai điều kiện cùng đúng là UNSAT trong chương trình này. Cảnh báo về khả năng tới nhánh đó, nếu có, sẽ là false positive sau khi đối chiếu mã và các giả định.

### Phân biệt ba loại kết luận

| Kết luận | Cần có bằng chứng nào? | Không nên suy ra |
| --- | --- | --- |
| Đường **khả thi theo mô hình** | SAT và một model thỏa `PC` | Đã xảy ra trên production |
| Đường **bất khả thi theo mô hình** | UNSAT với mô hình chính xác trong phạm vi xét | Mọi đường lỗi khác đều bất khả thi |
| Không thể kết luận | UNKNOWN/timeout, bound cạn, dependency thiếu | Đường an toàn hoặc chắc chắn lỗi |

### Test kiểm chứng giá trị biên

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class SymbolicScoreTest {
    @Test
    void boundaryInputsDivideByZero() {
        assertThrows(ArithmeticException.class,
                () -> SymbolicScore.score(5, true));
        assertThrows(ArithmeticException.class,
                () -> SymbolicScore.score(10, false));
    }

    @Test
    void nearbyInputsAreSafe() {
        assertEquals(100, SymbolicScore.score(6, true));
        assertEquals(100, SymbolicScore.score(4, true));
        assertEquals(100, SymbolicScore.score(11, false));
        assertEquals(100, SymbolicScore.score(9, false));
    }
}
```

Những test này minh họa cách **chuyển mô hình SAT thành ca tái hiện**. Chúng không phải bằng chứng một bộ công cụ thực sự đã chạy symbolic execution: trong bài, các truy vấn và kết quả SAT/UNSAT được **suy luận từ đoạn mã minh họa**, còn kết quả thực của analyzer tùy triển khai, rule và cấu hình.

## 11. Một cách sửa lỗi và ảnh hưởng đến ràng buộc

Nếu hợp đồng nghiệp vụ yêu cầu chỉ chấp nhận `x` khác `base`, có thể kiểm tra ranh giới trước khi chia:

```java
public static int scoreChecked(int x, boolean premium) {
    int base = premium ? 5 : 10;
    if (x == base) {
        throw new IllegalArgumentException("x must differ from base");
    }
    if (x > base) {
        return 100 / (x - base);
    }
    return 100 / (base - x);
}
```

Đường tới phép chia giờ có ràng buộc `X != base`. Truy vấn `PC ∧ denominator == 0` trở thành UNSAT đối với mỗi đường thực thi phép chia theo ngữ nghĩa `int` của ví dụ. Phân tích vẫn cần xét overflow để suy ra những thuộc tính **khác** như dấu và giá trị chính xác của mẫu số.

Đây là **một lựa chọn hợp đồng API**, vì trường hợp `x == base` giờ ném `IllegalArgumentException` chủ động thay vì `ArithmeticException`. Nếu nghiệp vụ cần kết quả mặc định hoặc công thức khác, phải sửa theo quy tắc nghiệp vụ tương ứng. Không nên chỉ thay code để làm công cụ im lặng.

## 12. Quy trình thực hành khi điều tra nhánh và điều kiện đường đi

1. **Chọn đúng mã và artifact.** Xác định phương thức, phiên bản Git, JDK, source/bytecode và các dependency mà analyzer đang xét.
2. **Đánh dấu các nhánh trên CFG.** Gồm `if`, `switch`, toán tử điều kiện, `&&`/`||`, vòng lặp, `return` và cạnh ngoại lệ.
3. **Đặt ký hiệu cho đầu vào.** Ghi rõ kiểu Java, miền giá trị, nullness, độ dài mảng và những giả định hợp đồng đầu vào.
4. **Theo dõi biến ký hiệu.** Mỗi phép gán tạo biểu thức mới hoặc cập nhật store; lưu ý giá trị cũ và mới khi biến bị gán lại.
5. **Tách nhánh và cập nhật PC.** Với điều kiện `g`, xét `PC ∧ g` và `PC ∧ ¬g`; bỏ đường được chứng minh UNSAT.
6. **Ở sink, đặt điều kiện lỗi.** Chia cho 0: `denominator == 0`; null dereference: `reference == null`; index sai: `i < 0 ∨ i >= length`.
7. **Kiểm tra SAT/UNSAT/UNKNOWN.** Nếu SAT, lấy nghiệm và tái hiện. Nếu UNSAT, kiểm tra giả định của mô hình trước khi xem đường đó đã loại. Nếu chưa giải được, ghi rõ chưa có kết luận.
8. **Đánh giá giới hạn.** Có cạn loop bound, giới hạn call depth, timeout, bỏ qua thư viện, concurrency hay trộn trạng thái không?
9. **Quyết định theo bằng chứng.** Sửa lỗi khả thi; nếu chứng minh cảnh báo sai, ghi lại điều kiện mâu thuẫn và cân nhắc annotation/model/refactor hoặc suppress có giải thích.
10. **Đưa vào luồng phát triển.** Lưu rule ID, path trace, model đầu vào, bản build, phiên bản analyzer và ca test biên trong review/CI để những người khác kiểm tra được.

Trong IDE, công cụ thường ưu tiên phản hồi đủ nhanh; trong build/CI hoặc đợt quét chuyên sâu, có thể tăng độ sâu và ngân sách solver. Mức độ hỗ trợ symbolic execution và khả năng xuất path trace **phụ thuộc từng công cụ, phiên bản và quy tắc**, không phải đặc tính mặc định của mọi static analyzer Java.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai? | Diễn giải đúng |
| --- | --- | --- |
| “Tách nhánh nghĩa là Java chạy cả hai nhánh.” | Một lần chạy chỉ chọn nhánh theo điều kiện thực tế. | Analyzer khám phá các lớp đầu vào khác nhau. |
| “Chỉ cần có cạnh trên CFG là đường khả thi.” | Điều kiện tích lũy có thể mâu thuẫn. | Kiểm tra `PC` bằng suy luận hoặc solver. |
| “SAT chứng minh lỗi đã xảy ra.” | SAT nói về mô hình và ràng buộc. | Lấy model, tái hiện và xét môi trường. |
| “UNSAT cho một nhánh nghĩa là toàn phương thức an toàn.” | Chỉ một công thức đã được bác bỏ. | Vẫn phải xét các nhánh và loại lỗi khác. |
| “Timeout tương đương UNSAT.” | Không có chứng minh vô nghiệm. | Giữ trạng thái chưa biết và báo giới hạn. |
| “`int` giống số nguyên toán học.” | Java `int` có overflow 32-bit. | Dùng bit-vector/ngữ nghĩa Java đúng. |
| “Không có cảnh báo nghĩa là không có lỗi.” | Công cụ có thể giới hạn đường đi, thiếu mô hình hoặc rule. | Báo cáo sạch chỉ có ý nghĩa trong phạm vi phân tích. |
| “Mọi analyzer đều giữ đường tách biệt.” | Nhiều công cụ gộp trạng thái để giảm chi phí. | Xem mức nhạy đường đi và cơ chế join/summary của công cụ. |

## 14. Tự kiểm tra

**Câu 1.** Với `PC = X >= 0` và nhánh `if (X < 0)`, path condition của nhánh đúng là gì? Có khả thi không?

**Đáp án:** `X >= 0 ∧ X < 0`, là UNSAT. Nhánh sai có `X >= 0 ∧ X >= 0` và khả thi.

**Câu 2.** Với `premium=true`, điều kiện nào dẫn tới nhánh cuối ở `SymbolicScore.score`?

**Đáp án:** `P ∧ X <= 5` vì `base=5` và điều kiện `X > 5` phải sai.

**Câu 3.** Nêu đầu vào cụ thể làm phương thức `score` ném `ArithmeticException`.

**Đáp án:** `score(5, true)` hoặc `score(10, false)`. Chúng khiến `base-x=0` ở nhánh cuối.

**Câu 4.** Vì sao `X > 5 ∧ X == 5` là UNSAT? Điều này cho biết gì về `return -1`?

**Đáp án:** Một số không thể vừa lớn hơn 5 vừa bằng 5. Với nhánh `base=5`, `return -1` không thể đến được. Lập luận tương tự cho `base=10`.

**Câu 5.** Nếu solver trả UNKNOWN cho điều kiện gây lỗi, có được coi cảnh báo là false positive?

**Đáp án:** Không. UNKNOWN nghĩa là chưa xác định được tính thỏa mãn theo ngân sách/mô hình hiện tại; cần phân tích thêm hoặc giữ lại bất định.

**Câu 6.** Tại sao phân tích `x + 1 < x` của Java không thể mặc định dùng số nguyên toán học vô hạn?

**Đáp án:** Java `int` bị giới hạn 32-bit; với `x=Integer.MAX_VALUE`, phép cộng quay vòng thành `Integer.MIN_VALUE` và so sánh là đúng. Mô hình số nguyên vô hạn sẽ bỏ sót đường này.

**Câu 7.** Khi gặp `enabled && text != null`, nếu `enabled=false` thì constraint nào được tích lũy và vế phải có được đánh giá không?

**Đáp án:** Trạng thái thêm `enabled=false`; biểu thức `text != null` không được đánh giá vì `&&` ngắn mạch.

**Câu 8.** Vì sao việc gộp `(flag=true,y=1)` và `(flag=false,y=2)` thành `y∈[1,2]` có thể gây cảnh báo sai?

**Đáp án:** Mô hình khoảng độc lập không còn giữ quan hệ giữa `flag` và `y`. Nó có thể chấp nhận tổ hợp giả `flag=true,y=2`, trong khi phân tích tách đường hoặc `ite(flag,1,2)` giữ được quan hệ đó.

## Ghi nhớ

- **Mỗi nhánh tạo thêm ràng buộc** `PC ∧ guard` hoặc `PC ∧ ¬guard`; trạng thái không thỏa bị loại khi có chứng minh UNSAT.
- **Biểu thức ký hiệu** theo dõi giá trị biến theo đầu vào ban đầu; phép gán và lời gọi có thể làm trạng thái thay đổi.
- **SAT tại điều kiện lỗi** cho một bộ đầu vào khả thi **theo mô hình**; cần tái hiện trên Java thật. **UNSAT** loại đường tương ứng, **UNKNOWN/timeout** không đưa ra kết luận.
- **Tách đường giữ điều kiện tương quan**, nhưng có thể làm số trạng thái tăng nhanh; gộp trạng thái, pruning và giới hạn tìm kiếm là các đánh đổi kỹ thuật.
- **Muốn đánh giá đúng cảnh báo Java**, phải xét CFG, ngữ nghĩa `int`/`long`, null/heap, các giới hạn phân tích và điều kiện thực thi trước khi quyết định lỗi thật hay false positive.
