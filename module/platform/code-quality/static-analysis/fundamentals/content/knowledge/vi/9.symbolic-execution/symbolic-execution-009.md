# Quan hệ giữa thực thi ký hiệu, luồng dữ liệu và diễn giải trừu tượng

## 1. Ba cách nhìn vào cùng một chương trình

Hãy xét một hàm Java có vẻ chứa phép chia cho 0:

```java
static int evaluate(boolean first) {
    int x = first ? 1 : 3;
    if (x == 2) {
        return 10 / (x - 2);
    }
    return x;
}
```

Biểu thức `10 / (x - 2)` nguy hiểm nếu `x == 2`. Tuy nhiên, trong chương trình này `x` chỉ nhận **1 hoặc 3**, nên nhánh nguy hiểm **không thể thực thi**. Tại sao một công cụ phân tích tĩnh có thể chứng minh điều đó, còn một công cụ khác có thể vẫn đưa cảnh báo cần xem xét?

Có ba góc nhìn bổ sung cho nhau:

- **Phân tích luồng dữ liệu (data-flow analysis)** đặt các trạng thái tại những nút của đồ thị luồng điều khiển (CFG), truyền thông tin qua các câu lệnh và hợp nhất thông tin khi các nhánh gặp nhau.
- **Diễn giải trừu tượng (abstract interpretation)** cung cấp mô hình toán học để biểu diễn nhiều trạng thái cụ thể bằng một trạng thái trừu tượng, xác định thứ tự thông tin, phép `join`, hàm chuyển và cách đạt điểm cố định.
- **Thực thi ký hiệu (symbolic execution)** thay các đầu vào cụ thể bằng biến ký hiệu, đi theo những đường thực thi và giữ **điều kiện đường đi (path condition)**; một bộ giải ràng buộc có thể kiểm tra đường có khả thi không hoặc tìm giá trị đầu vào làm lộ lỗi.

Ba khái niệm **không phải ba hộp công nghệ tách biệt tuyệt đối**. Data-flow analysis thường được thiết kế trên nền abstract interpretation; symbolic execution cũng có thể dùng miền trừu tượng, hợp nhất trạng thái hoặc phân tích luồng dữ liệu để giảm chi phí. Trong lý thuyết, có những cách diễn đạt thực thi ký hiệu như một dạng diễn giải chương trình trừu tượng hoặc có tham số. Điểm khác nhau hữu ích cho người học là **đơn vị thông tin và chiến lược khám phá chương trình**.

Chủ đề này thuộc chương **Thực thi ký hiệu** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần nghiên cứu phân tích tĩnh mã nguồn và bytecode, CFG, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi và nguy cơ bảo mật, đọc cảnh báo, false positive và tích hợp công cụ Java trong IDE, build, CI. Bài học tập trung vào **mối liên hệ** để bạn hiểu một cảnh báo hình thành như thế nào và vì sao độ chính xác khác nhau.

**Sau bài này, bạn có thể:**

1. Mô tả đầu vào ký hiệu, cửa hàng ký hiệu, path condition và truy vấn bộ giải `SAT`/`UNSAT`/`UNKNOWN`.
2. Dựng CFG và bảng `IN`/`OUT` cho một phân tích luồng dữ liệu đơn giản.
3. Giải thích cách miền khoảng hoặc nullness thực hiện `join` và vì sao có thể mất quan hệ giữa các giá trị.
4. Lần theo cùng một ví dụ bằng thực thi ký hiệu và miền trừu tượng, so sánh kết luận.
5. Nhận biết sự khác biệt giữa khả thi theo **mô hình** và lỗi có thể tái hiện trên Java/JVM thực tế.
6. Giải thích sự đánh đổi giữa khám phá theo đường đi và hội tụ đến điểm cố định, từ đó triage cảnh báo trong dự án.

## 2. Định nghĩa và so sánh nhanh

| Khía cạnh | Phân tích luồng dữ liệu | Diễn giải trừu tượng | Thực thi ký hiệu |
| --- | --- | --- | --- |
| Câu hỏi trung tâm | “Thông tin gì đúng tại một điểm chương trình?” | “Biểu diễn/xấp xỉ và truyền thông tin thế nào cho an toàn?” | “Đường này có khả thi với đầu vào nào?” |
| Biểu diễn phổ biến | `IN[n]`, `OUT[n]` tại nút CFG | Phần tử miền trừu tượng, `⊑`, `⊔`, hàm chuyển | Biểu thức ký hiệu, path condition, trạng thái đường đi |
| Khi rẽ nhánh | Truyền tới các cạnh phù hợp; hợp nhất ở join | Quy định phép hợp nhất và phép lọc hợp lệ | Tách đường với hai bộ điều kiện khác nhau |
| Khi có vòng lặp | Lặp worklist đến trạng thái ổn định | Giải điểm cố định, có thể widening | Khám phá các lần lặp; cần giới hạn hoặc tổng quát hóa |
| Điểm mạnh thường gặp | Tính trạng thái hiệu quả cho nhiều nút | Bảo đảm tính bao phủ khi thiết kế đúng, có khả năng mở rộng | Giữ ràng buộc đường đi, tìm đầu vào minh họa |
| Giới hạn thường gặp | Phụ thuộc miền trừu tượng và chiến lược hợp nhất | Xấp xỉ quá thô có thể tạo false positive | Bùng nổ số đường đi, độ phức tạp solver và mô hình môi trường |

**Phân biệt phương pháp và cách triển khai:** abstract interpretation là một khuôn khổ ngữ nghĩa rộng, còn data-flow là một lớp bài toán và thuật toán cụ thể. Symbolic execution có thể chạy trên source, AST hoặc một IR/bytecode tùy công cụ; không được suy đoán chỉ từ tên trình phân tích rằng nó có hay không sử dụng SMT.

## 3. Trạng thái cụ thể, trạng thái trừu tượng và trạng thái ký hiệu

Một **trạng thái cụ thể** ở một vị trí chương trình có thể được mô tả bằng:

```text
S = (pc, rho, H)
pc  : vị trí điều khiển
rho : giá trị biến cục bộ và tham số
H   : đối tượng, trường và mảng trên heap
```

Đối với lần chạy `evaluate(true)`, `first = true` và `x = 1`; với `evaluate(false)`, `x = 3`. Một thực thi cụ thể chỉ đi qua **một đường** ứng với đầu vào được cấp.

Trong **phân tích luồng dữ liệu trừu tượng**, tại điểm sau phép gán `x = first ? 1 : 3`, công cụ có thể ghi:

```text
x ∈ [1,3]
```

Khoảng `[1,3]` bao phủ cả 1 và 3, nhưng cũng cho phép 2, mặc dù 2 không thực sự xảy ra. Đây là **xấp xỉ an toàn nhưng chưa chính xác**, nếu miền phân tích chỉ biết các khoảng liên tiếp.

Trong **thực thi ký hiệu**, biến đầu vào `first` có thể được thay bằng ký hiệu Boolean `p`; giá trị `x` được ghi thành:

```text
x = ite(p, 1, 3)
```

`ite` là biểu thức “if-then-else” của logic ràng buộc, không phải hàm Java. Nếu tách hai đường, hệ thống có thể giữ:

```text
Đường 1: PC = p;       x = 1
Đường 2: PC = not(p);  x = 3
```

**Mối liên hệ:** cả hai hướng đều mô tả **nhiều lần chạy** mà không cần dùng mỗi đầu vào một lần. Khác biệt quan trọng là trạng thái biểu diễn các khả năng bằng một **miền trừu tượng đã hợp nhất** hay bằng những **điều kiện đường đi có thể được hỏi bộ giải**.

## 4. Thực thi ký hiệu từng bước

Để luyện tay, ta có thể mô tả một trạng thái thực thi ký hiệu như sau:

```text
K = (pc, sigma, Hs, PC)

pc    : vị trí lệnh đang xét
sigma : ánh xạ biến tới biểu thức ký hiệu
Hs    : mô hình heap ký hiệu, nếu có đối tượng/mảng
PC    : điều kiện đường đi (path condition)
```

Nếu không xét heap thì chỉ cần `(pc, sigma, PC)`. Ở đầu hàm `evaluate`:

```text
sigma(first) = p
PC = true
```

Khi gặp `x = first ? 1 : 3`, một executor có thể giữ `ite(p,1,3)` hoặc tách hai đường. Ta chọn **tách đường** để dễ theo dõi:

| Bước | Đường A | Đường B |
| --- | --- | --- |
| Đầu vào | `PC = true`, `first = p` | `PC = true`, `first = p` |
| Sau toán tử `?:` | `PC = p`, `x = 1` | `PC = ¬p`, `x = 3` |
| Chọn nhánh `x == 2` | Thêm `1 == 2` | Thêm `3 == 2` |
| Kiểm tra khả thi | `p ∧ (1 == 2)`: không thỏa | `¬p ∧ (3 == 2)`: không thỏa |
| Kết luận | Không thể vào nhánh chia | Không thể vào nhánh chia |

Ở mức biểu thức điều kiện tổng hợp:

```text
PC_error = (ite(p,1,3) == 2)
```

Không có giá trị Boolean nào của `p` làm `PC_error` đúng. Nếu bộ giải xác minh ràng buộc đầy đủ, kết quả là `UNSAT`. Từ đó có thể **loại trừ đường đi vào phép chia** trong mô hình đang xét.

### Kết quả của solver phải được diễn giải đúng

| Kết quả | Ý nghĩa về truy vấn ràng buộc | Có được kết luận “lỗi thật” không? |
| --- | --- | --- |
| **SAT** | Tồn tại cách gán biến thỏa các ràng buộc đã mã hóa | Chưa chắc; phải đối chiếu mô hình Java và tái hiện khi có thể |
| **UNSAT** | Không có nghiệm theo logic/giả định đã mã hóa | Loại trừ đường **trong mô hình đó**; cần chắc mã hóa đầy đủ |
| **UNKNOWN** | Bộ giải chưa thể khẳng định SAT hay UNSAT | Không được coi là an toàn hoặc chắc có lỗi |

Khi SAT, một **model** có thể cung cấp giá trị đầu vào cụ thể để tạo test. Khi UNSAT, kết luận an toàn chỉ có giá trị trong phạm vi đường, kiểu dữ liệu, hàm thư viện và giả định môi trường mà executor đã mô hình hóa đúng.

## 5. Cùng một ví dụ qua CFG và phân tích luồng dữ liệu

CFG cho `evaluate` có thể vẽ:

```text
           B0: entry
               |
               v
        B1: if (first)
           /           \
        true          false
         v              v
     B2: x = 1      B3: x = 3
         \              /
          \            /
         B4: if (x == 2)
              /       \
           true       false
             |           |
    B5: 10/(x - 2)    B6: return x
             \           /
                   B7: exit
```

Với **phân tích khoảng (interval analysis)**:

```text
OUT[B2].x = [1,1]
OUT[B3].x = [3,3]

IN[B4].x = [1,1] ⊔ [3,3] = [1,3]
```

Miền khoảng không giữ được tập rời `{1,3}`: `[1,3]` còn chứa giá trị 2. Nếu phép lọc cạnh `x == 2` chỉ giao khoảng với `[2,2]`, nhánh true trông vẫn khả thi:

```text
[1,3] ∩ [2,2] = [2,2]
```

Tại `B5`, phép chia cho `x - 2` có thể bị coi là chia cho 0. Một bộ phân tích **chỉ dùng miền khoảng tại điểm join** có thể phát cảnh báo dù đường này không thể chạy. Đây là ví dụ về **false positive có thể do mất độ chính xác ở join**, chứ không khẳng định một công cụ cụ thể chắc chắn sẽ báo.

Nếu công cụ giữ **tập hằng số** `{1,3}` hoặc giữ riêng các đường đi cho đến sau `B4`, điều kiện `x == 2` sẽ tạo tập rỗng. Cả phân tích luồng dữ liệu có miền giàu thông tin lẫn thực thi ký hiệu đều có thể loại bỏ nhánh này.

**Không đánh đồng “data-flow” với “luôn kém chính xác”.** Sự khác biệt xuất phát từ miền dữ liệu, độ nhạy theo đường đi, cách rẽ nhánh và các phép phân tích phối hợp, chứ không chỉ từ tên thuật toán.

## 6. Diễn giải trừu tượng giải thích phép join như thế nào?

Một **miền trừu tượng** gom nhiều trạng thái cụ thể thành các mô tả có thể tính toán. Ví dụ miền nullness:

```text
                 MAYBE_NULL = ⊤
                    /    \
                 NULL   NON_NULL
                    \    /
                      ⊥
```

Ta dùng quan hệ `a ⊑ b` theo nghĩa **a ít nhất chính xác bằng b**: tập trạng thái cụ thể được `a` cho phép là tập con của tập được `b` cho phép. Khi đó:

```text
NULL ⊔ NON_NULL = MAYBE_NULL
NULL ⊓ NON_NULL = ⊥
```

`⊔` (*join*) cho mô tả chung ít mất chính xác nhất mà vẫn bao phủ cả hai đường. `⊓` (*meet*) mô tả phần giao của hai ràng buộc trong miền. `⊥` nghĩa là **không có trạng thái reachable trong mô hình**, không phải Java `null`.

### Mã Java về nullness

```java
static int guardedLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Một phân tích luồng dữ liệu có thể bắt đầu với `input = MAYBE_NULL` và chuyển như sau:

| Vị trí | Trạng thái `input` |
| --- | --- |
| Đầu phương thức | `MAYBE_NULL` |
| Cạnh true của `input == null` | `NULL` |
| Cạnh false của `input == null` | `NON_NULL` |
| Đường tới `input.length()` | Chỉ từ cạnh false: `NON_NULL` |

Với thực thi ký hiệu, gọi đầu vào `r`:

```text
Đường trả 0:    PC = (r == null)
Đường gọi length(): PC = (r != null)
```

Muốn kiểm tra `NullPointerException` ở đường thứ hai, phải xét:

```text
PC_NPE = (r != null) ∧ (r == null)
       = UNSAT
```

**Hai phương pháp cùng chứng minh một tính chất theo hai kiểu biểu diễn.** Abstract interpretation cung cấp trạng thái `NON_NULL` ở nút dùng, còn symbolic execution chứng minh đường `r == null` không thể đồng thời đi vào nút dùng.

### Khi nào join làm mất thông tin?

Giả sử trong hai nhánh:

```java
int x, y;
if (flag) {
    x = 0; y = 1;
} else {
    x = 1; y = 0;
}
// Tại đây: x + y luôn bằng 1.
```

Phân tích khoảng từng biến cho `x ∈ [0,1]` và `y ∈ [0,1]`, từ đó tính `x + y ∈ [0,2]`; quan hệ `x + y == 1` bị mất. Một executor giữ điều kiện đường đi hoặc một **miền quan hệ (relational domain)** có thể giữ được bất biến đó.

Tuy nhiên, giữ nhiều quan hệ thường tốn bộ nhớ và thời gian; không thể mặc định rằng càng chính xác thì luôn phù hợp cho mọi dự án.

## 7. Hệ phương trình luồng dữ liệu và điểm cố định

Với phân tích tiến trên CFG:

```text
IN[entry] = initialState
IN[n]     = ⨆ EdgeTransfer(p,n,OUT[p]), trên mọi p thuộc Pred(n)
OUT[n]    = Transfer(n, IN[n])
```

Ký hiệu `EdgeTransfer` mô hình hóa thông tin trên cạnh true/false và các điều kiện tương ứng. Nút có nhiều predecessor nhận `join` của các kết quả liên quan.

Với CFG không có chu trình, một thứ tự duyệt thích hợp thường đủ để tính các trạng thái. Nhưng với vòng lặp:

```java
static int countUp(int limit) {
    int i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

Header của vòng nhận trạng thái từ entry **và** từ cạnh quay lại của thân vòng. Phân tích cần lặp:

```text
IN[header] <- join(initialValue, OUT[body])
OUT[body]  <- transferBody(filterTrue(IN[header]))
... lặp cho tới khi không đổi
```

Phương pháp **worklist** chỉ xử lý lại các nút bị ảnh hưởng khi kết quả thay đổi. Khi các phương trình đạt trạng thái ổn định, ta gọi đó là **điểm cố định (fixed point)** hoặc một xấp xỉ ổn định thích hợp, tùy thiết kế phép phân tích.

### Widening và vòng lặp dài

Trong miền khoảng số nguyên toán học:

```text
[0,0] ⊑ [0,1] ⊑ [0,2] ⊑ [0,3] ⊑ ...
```

Chuỗi có thể dài vô hạn nếu miền không giới hạn. **Widening** nới rộng trạng thái, chẳng hạn lên `[0,+∞]`, để đưa phép phân tích đến một xấp xỉ ổn định trong hữu hạn bước. Đổi lại, miền có thể mất khả năng chứng minh những giới hạn chặt và tạo thêm cảnh báo cần kiểm tra.

Symbolic execution xử lý vòng theo cách khác: nó có thể tạo các đường biểu diễn 0, 1, 2, ... lần lặp, rồi dùng giới hạn unroll, điều kiện dừng, bất biến vòng, tóm tắt hoặc các chiến lược hybrid. Vì số đường có thể tăng rất nhanh, executor không thể luôn khám phá từng đường độc lập đến vô hạn.

**Điểm cần nhớ:** phân tích luồng dữ liệu + diễn giải trừu tượng thường thiên về **hợp nhất và hội tụ**, còn thực thi ký hiệu cổ điển thiên về **giữ đường đi và ràng buộc**. Trong các công cụ hiện đại, hai hướng có thể được kết hợp.

## 8. Path explosion: cái giá của việc giữ đường riêng

Một phương thức có `n` nhánh Boolean độc lập có thể có tới `2^n` tổ hợp đường đi, dù mỗi nhánh chỉ có hai lựa chọn. Với 20 nhánh độc lập, số tổ hợp lý thuyết là:

```text
2^20 = 1,048,576 đường
```

Không phải tất cả đều khả thi; các điều kiện có thể mâu thuẫn hoặc việc thực thi có thể kết thúc sớm. Nhưng **path explosion** vẫn là một trong những giới hạn lớn nhất của symbolic execution.

### Những chiến lược thường gặp

| Chiến lược | Tác dụng | Đánh đổi |
| --- | --- | --- |
| **Prune infeasible paths** | Hỏi solver sớm, bỏ đường `UNSAT` | Có chi phí gọi solver; `UNKNOWN` phải xử lý bảo thủ |
| **Path merging** | Hợp nhất trạng thái ở cùng vị trí điều khiển bằng biểu thức có điều kiện | Biểu thức có thể phức tạp và khó giải |
| **Loop bound / bounded exploration** | Chỉ khai thác số lần lặp hữu hạn | Có thể bỏ sót lỗi xảy ra sau giới hạn |
| **Function summaries** | Tái sử dụng tác động/hợp đồng của một phương thức | Chất lượng phụ thuộc độ chính xác của summary |
| **Abstract states / subsumption** | Nhận diện trạng thái đã được bao phủ, tránh khám phá lặp lại | Có thể mất thông tin theo đường đi |
| **Concolic execution** | Kết hợp chạy cụ thể với ràng buộc ký hiệu để tìm đầu vào mới | Vẫn phụ thuộc coverage và mô hình đường đi |
| **CEGAR / refinement** | Khởi đầu xấp xỉ thô, kiểm tra counterexample rồi làm giàu miền | Nhiều vòng phân tích, cần cơ chế tinh chỉnh thích hợp |

**Path merging** là cầu nối quan trọng giữa các hướng tiếp cận: thay vì giữ hai trạng thái `x = 1` và `x = 3` tách biệt, có thể dùng `x = ite(p,1,3)` ở điểm nhập. Cách này tránh nhân đôi trạng thái nhưng tạo biểu thức ký hiệu lớn hơn. Nếu thay bằng khoảng `[1,3]`, ta còn tiết kiệm hơn nhưng mất sự chính xác về tập giá trị.

Không có chiến lược duy nhất phù hợp mọi tình huống. Công cụ dành cho phản hồi trong IDE thường phải ưu tiên thời gian, còn phân tích chuyên sâu trước khi phát hành có thể được cấp ngân sách tài nguyên lớn hơn.

## 9. Java và JVM có những ngữ nghĩa nào phải mã hóa đúng?

Một chứng minh `SAT`/`UNSAT` chỉ đáng tin nếu công thức mô hình hóa đúng chương trình cần xét. Đây là điểm đặc biệt quan trọng với Java:

| Tính chất Java/JVM | Điều cần mô hình hóa | Nếu bỏ qua |
| --- | --- | --- |
| `int`, `long` và overflow | Số nguyên độ rộng cố định, dấu, phép dịch và quy tắc tràn | Có thể suy luận sai nếu dùng số nguyên toán học vô hạn |
| Chia cho 0 | Phân biệt chia số nguyên và phép chia số thực, các quy tắc ngoại lệ | Cảnh báo thiếu hoặc thừa |
| `null` và ép kiểu tham chiếu | Kiểm tra dereference, `instanceof`, cast, kiểu runtime | Sai về NPE hoặc `ClassCastException` |
| Mảng | Độ dài, chỉ số, alias và kiểu phần tử runtime | Bỏ sót lỗi index hoặc `ArrayStoreException` |
| Heap và alias | Nhiều tham chiếu có thể trỏ cùng đối tượng | Gộp nhầm hoặc bỏ sót tác dụng phụ |
| Ngoại lệ | Cạnh `throw`/`catch`/`finally` và trạng thái trước khi ném | Bỏ sót đường thực thi |
| Overload và override | Chữ ký được chọn khi biên dịch, đích động lúc chạy | Đi theo nhầm hàm |
| Thư viện, native, reflection | Mô hình hành vi và tập lời gọi khả dĩ | Kết quả không đầy đủ |
| Đa luồng | Java Memory Model, khóa, điều kiện tranh chấp | Một vết tuần tự không thể bao phủ mọi xen kẽ |

### Ví dụ không thể dùng toán học nguyên vô hạn một cách mù quáng

```java
int x = Integer.MAX_VALUE;
int y = x + 1;
System.out.println(y); // -2147483648
```

Với `int` Java, phép cộng tràn theo ngữ nghĩa 32 bit. Một solver dùng số nguyên toán học và suy luận `y > x` sẽ sai với chương trình thực tế. Công cụ có thể dùng lý thuyết **bit-vector độ rộng 32 bit**, hoặc làm trừu tượng có tính đến overflow.

Đối với `double`, `float`, `NaN` và vô cực, bộ phân tích còn phải tôn trọng ngữ nghĩa IEEE 754/JVM; không áp dụng máy móc luật của số thực toán học. Với `String`, heap và API thư viện, chất lượng mô hình quyết định khả năng chứng minh và tính khả thi của test sinh ra.

### Kết quả SAT cần tái hiện

Giả sử solver trả đầu vào `x = 2` cho một phép chia. Đó là **ứng viên counterexample**; hãy kiểm tra rằng đường thực sự đến phép chia trong mã Java với đầu vào đó, không vướng tiền điều kiện API, không đi qua một nhánh không thể xảy ra, và mô hình kiểu/overflow đúng. Một counterexample từ mô hình trừu tượng thô có thể là **spurious counterexample**.

## 10. Mối liên hệ với phát hiện lỗi và bảo mật

### 10.1. Null dereference

- Data-flow xác định `NULL`, `NON_NULL` hoặc `MAYBE_NULL` tại từng điểm.
- Abstract interpretation quy định ý nghĩa các trạng thái, phép hợp nhất và phép lọc ở nhánh `if`.
- Symbolic execution thử đường đến dereference đồng thời thỏa `receiver == null`.

Một cảnh báo đáng chú ý xuất hiện khi **đường dẫn tới phép dereference với receiver null có thể khả thi**. Nếu chỉ biết `MAYBE_NULL`, ta chưa có bằng chứng chắc chắn lỗi tồn tại; nếu solver giải được ràng buộc và có test tái hiện, độ tin cậy thường cao hơn.

### 10.2. Chỉ số mảng và phép chia

```java
static int read(int[] values, int index) {
    return values[index];
}
```

Điều kiện gây lỗi có thể là `values == null` hoặc `index < 0` hoặc `index >= values.length`. Một symbolic executor tìm điều kiện đường đi dẫn đến các trường hợp này; một interval analysis giữ khoảng của `index` và `values.length` để quyết định có thể vi phạm cận hay không. Nếu mất quan hệ giữa hai giá trị, phân tích khoảng có thể báo thừa.

### 10.3. Taint, source, sanitizer và sink

Ví dụ minh họa JDBC:

```java
static void unsafeQuery(java.sql.Connection connection, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + userInput + "'";
    try (java.sql.Statement statement = connection.createStatement()) {
        statement.executeQuery(sql);
    }
}
```

Nếu `userInput` đến từ nguồn không tin cậy, **taint analysis** (một dạng phân tích luồng dữ liệu) có thể đánh dấu dữ liệu `TAINTED` và theo dõi đến `Statement.executeQuery`. Symbolic execution có thể bổ sung điều kiện đường đi để hỏi liệu có thể đến sink với đầu vào mang mẫu nguy hiểm hay không; một số kỹ thuật còn tìm chuỗi thỏa các điều kiện kiểm tra đầu vào.

Tuy nhiên, symbolic execution **không tự biết** một sanitizer có an toàn đối với mọi ngữ cảnh. Hệ thống vẫn cần mô hình source/sink, ngữ nghĩa escape/encoding, API thực tế và chính sách bảo mật.

Giải pháp phù hợp cho **giá trị dữ liệu SQL** là truy vấn tham số hóa:

```java
static void safeQuery(java.sql.Connection connection, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (java.sql.PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        try (java.sql.ResultSet results = statement.executeQuery()) {
            while (results.next()) {
                System.out.println(results.getInt("id"));
            }
        }
    }
}
```

Phân tích thực tế còn cần xét nguồn đầu vào, quyền truy cập, truy vấn động và các tham số không thể truyền như tên bảng/cột. Không được kết luận an toàn chỉ vì một công cụ không phát hiện rủi ro trong mô hình đang bật.

## 11. Từ cảnh báo đến bằng chứng: đừng nhầm ba mức kết luận

Giả sử một analyzer phát cảnh báo “possible division by zero” hoặc “possible null dereference”:

| Mức bằng chứng | Ta thực sự biết gì? | Phản ứng phù hợp |
| --- | --- | --- |
| Chỉ có trạng thái trừu tượng nguy cơ | Miền hiện tại **không loại trừ được** lỗi | Tìm đường dẫn và ràng buộc bổ sung |
| Có đường ký hiệu `SAT` | Tồn tại nghiệm trong **mô hình** của đường | Kiểm tra tiền điều kiện, kiểu, môi trường; thử tái hiện |
| Có đầu vào và test tái hiện | Đường gây lỗi tồn tại trong môi trường kiểm thử | Ưu tiên sửa lỗi; đánh giá tác động thực tế |

Với `UNSAT`, cần xác định **chính xác truy vấn nào** là UNSAT. “Một đường gây lỗi không khả thi” chưa có nghĩa mọi đường gây lỗi khác đều không khả thi. Với `UNKNOWN`, không được đổi thành “không có lỗi”. Với đường đi bị bỏ qua vì giới hạn tài nguyên, không được coi là đã được chứng minh an toàn.

### False positive có thể đến từ đâu?

1. Miền trừu tượng quá thô: `{1,3}` bị nới thành `[1,3]`, làm xuất hiện giá trị 2 giả.
2. Thiếu tương quan giữa các biến: biết khoảng của `x` và `y` riêng nhưng quên bất biến `x + y == 1`.
3. Mô hình thư viện thiếu chính xác, đặc biệt các phương thức sanitizer, builder, parser và kiểm tra hợp đồng.
4. Không theo dõi đủ đường đi hoặc sai giả định về khả năng vào một nhánh.
5. Phân giải tên, kiểu, alias hoặc call target thiếu classpath và bytecode cần thiết.

### False negative có thể đến từ đâu?

1. Bỏ sót một đường vì giới hạn depth, path budget hoặc timeout.
2. Bỏ qua reflection, native call, callback, đa hình hoặc side effects qua alias.
3. Xem một hàm ngoài như “không thay đổi gì” dù nó sửa heap hoặc có thể ném ngoại lệ.
4. Mã hóa sai ngữ nghĩa overflow, concurrency hoặc kiểu runtime.
5. Rule chưa bật, file/module không nằm trong phạm vi quét hoặc báo cáo bị lọc.

Một phương pháp có thể **sound đối với một loại thuộc tính và mô hình được định nghĩa rõ**, nhưng việc triển khai công cụ thực tế còn có phạm vi, giới hạn và giả định. Vì vậy không thể nói “symbolic execution luôn chính xác hơn” hay “abstract interpretation luôn bỏ sót ít hơn” mà không xác định bài toán cụ thể.

## 12. Mô hình kết hợp: dùng nhanh để lọc, dùng sâu để xác minh

Một thiết kế phổ biến về mặt ý tưởng:

```text
Mã nguồn / bytecode Java
         |
         v
  AST / IR và CFG
         |
         v
Phân tích luồng dữ liệu trừu tượng
  (nullness, range, taint...)
         |
         v
Các vị trí có nguy cơ chưa loại trừ
         |
         v
Thực thi ký hiệu trên vùng/đường liên quan
         |
         v
    Bộ giải ràng buộc
     /       |       \
   SAT      UNSAT    UNKNOWN
    |         |         |
Kiểm chứng  Loại đường  Chưa kết luận
bằng test  theo mô hình  / cần phân tích thêm
```

Đây là **một kiến trúc minh họa**, không phải khẳng định các công cụ Java phổ biến đều dùng pipeline này. Cách phối hợp có thể đi chiều ngược lại: thực thi ký hiệu tìm trạng thái khó, trừu tượng hóa các trạng thái đó để hợp nhất, hoặc dùng CEGAR để tinh chỉnh một phép phân tích sau khi thấy counterexample giả.

Khi bạn hiểu mô hình kết hợp, các thuật ngữ sau trở nên dễ liên hệ:

- **Path sensitivity:** có giữ phân biệt các đường rẽ nhánh không?
- **Flow sensitivity:** có phân biệt trạng thái trước và sau lệnh gán không?
- **Context sensitivity:** có phân biệt cùng một phương thức được gọi từ các caller/ngữ cảnh khác nhau không?
- **Field/heap sensitivity:** có phân biệt các trường/đối tượng và quan hệ alias không?
- **Interprocedural analysis:** có truyền thông tin giữa các phương thức không?

Một công cụ có thể nhạy theo luồng nhưng không nhạy theo đường; một công cụ khác có thể theo đường trong một phương thức nhưng chỉ dùng summary thô cho thư viện. Sự khác nhau này trực tiếp ảnh hưởng chất lượng cảnh báo.

## 13. Ví dụ Java tổng hợp có thể biên dịch và chạy

Tạo file `SymbolicAnalysisLab.java`:

```java
public final class SymbolicAnalysisLab {
    private SymbolicAnalysisLab() {}

    static int guardedLength(String input) {
        if (input == null) {
            return 0;
        }
        return input.length();
    }

    static int chosenBranch(boolean first) {
        int x = first ? 1 : 3;
        if (x == 2) {
            return 10 / (x - 2); // Nhánh không thể xảy ra
        }
        return x;
    }

    static int guardedDivision(int x) {
        if (x == 2) {
            return 0;
        }
        return 10 / (x - 2);
    }

    static int riskyDivision(int x) {
        return 10 / (x - 2);
    }

    public static void main(String[] args) {
        System.out.println(guardedLength(null));   // 0
        System.out.println(guardedLength("java")); // 4
        System.out.println(chosenBranch(true));    // 1
        System.out.println(chosenBranch(false));   // 3
        System.out.println(guardedDivision(4));    // 5

        // riskyDivision(2); // Bỏ comment để quan sát ArithmeticException
    }
}
```

Biên dịch và chạy bằng JDK:

```bash
javac SymbolicAnalysisLab.java
java SymbolicAnalysisLab
```

Kết quả:

```text
0
4
1
3
5
```

Để quan sát các phép rẽ nhánh và phép chia ở mức JVM:

```bash
javac -g SymbolicAnalysisLab.java
javap -c -p SymbolicAnalysisLab
```

`javap` chỉ **hiển thị bytecode**, không tự thực hiện symbolic execution. Một bộ phân tích bytecode phải dựng CFG từ các chỉ thị JVM và tạo mô hình giá trị/nhánh riêng. Một công cụ phân tích mã nguồn có thể dùng AST hoặc IR khác nhưng vẫn giải bài toán tương tự.

### Lập path condition cho phép chia

Với `riskyDivision`, thay `x` bằng ký hiệu số nguyên 32 bit `X`:

```text
divisor = X - 2  (theo ngữ nghĩa Java int)
điều kiện ArithmeticException: divisor == 0
```

Giá trị `X = 2` thỏa điều kiện, nên có thể sinh test `riskyDivision(2)` để tái hiện.

Với `guardedDivision`, đường tới phép chia cần:

```text
PC = (X != 2)
điều kiện lỗi = ((X - 2) == 0)
PC_error = (X != 2) ∧ ((X - 2) == 0)
```

Với ngữ nghĩa `int` Java chuẩn, `PC_error` không thể thỏa: phép trừ `X - 2` bằng 0 theo modulo 32 bit chỉ khi `X` có đúng giá trị 2. Vì vậy, phép guard loại trừ chia cho 0 trong ví dụ này.

Với `chosenBranch`, điều kiện nguy hiểm `ite(p,1,3) == 2` cũng không thỏa. Điểm khác là một phân tích khoảng đã join hai nhánh có thể chưa chứng minh được điều này.

## 14. Thực hành suy luận theo ba phương pháp

### Bài A — Tính path condition

Với:

```java
static int divide(int x) {
    if (x < 0) {
        return -1;
    }
    if (x == 0) {
        return 0;
    }
    return 20 / x;
}
```

Hãy đặt đầu vào ký hiệu `X` và viết `PC` cho ba đường. Với đường cuối, thêm điều kiện gây `ArithmeticException` là `X == 0` rồi kiểm tra tính thỏa mãn.

**Gợi ý đối chiếu:** đường cuối có `X >= 0 ∧ X != 0`, nên `X == 0` tạo mâu thuẫn; trong ví dụ này lời chia được bảo vệ.

### Bài B — Tính trạng thái ở điểm join

Với `chosenBranch`, dựng CFG và tính `IN` tại lệnh `if (x == 2)` theo:

1. Miền **khoảng**: `[1,1] ⊔ [3,3]`.
2. Miền **tập giá trị hữu hạn**: `{1} ∪ {3}`.
3. Thực thi ký hiệu: `x = ite(p,1,3)`.

Hãy chỉ ra miền nào có thể giữ khả năng `x == 2` và vì sao câu trả lời thay đổi theo kiểu biểu diễn.

### Bài C — Nullness và path conditions

Với `guardedLength`:

1. Ghi trạng thái `MAYBE_NULL` ở entry.
2. Ghi trạng thái trên cạnh `input == null` và `input != null`.
3. Viết điều kiện để phép gọi `length()` xảy ra **đồng thời** với `input == null`.
4. Kết luận `SAT` hay `UNSAT` theo mô hình và giải thích.

### Bài D — Tìm counterexample có thật

Với `riskyDivision`, xác định đầu vào làm mẫu lỗi và chạy thử bằng cách bỏ comment dòng tương ứng trong `main`. Ghi loại ngoại lệ thực tế. Sau đó so sánh với `guardedDivision` để thấy ý nghĩa của việc thêm path condition.

### Bài E — Đánh đổi trong vòng lặp

Với `countUp` ở mục 7, viết các đường chạy tương ứng 0, 1 và 2 lần lặp (nếu phù hợp đầu vào), rồi mô tả vì sao việc liệt kê mọi số lần lặp gặp khó khăn. So sánh với cách dùng miền khoảng và điểm cố định tại header. Không cần giải toàn bộ logic bằng SMT.

### Bài F — Đọc cảnh báo thực tế

Chọn **một cảnh báo thực sự xuất hiện** trong công cụ Java của dự án (chẳng hạn quy tắc nullness, chia cho 0 hoặc taint). Ghi tên và phiên bản công cụ, rule ID, vị trí, commit, JDK và classpath. Sau đó lập bảng:

| Thông tin | Bạn cần cung cấp |
| --- | --- |
| Cảnh báo | Vị trí, rule ID, điều kiện nguy hiểm |
| CFG | Những nhánh đưa tới dòng bị báo |
| Data-flow | Trạng thái trừu tượng tại nơi dùng |
| Symbolic reasoning | Một `PC_error` mô phỏng hoặc nêu vì sao chưa thể dựng |
| Bằng chứng | Test tái hiện, hợp đồng hoặc chứng minh đường bất khả thi |
| Kết luận | `true positive`, `false positive` hoặc `needs investigation` |

Không tự dựng rule ID hay khẳng định công cụ dùng symbolic execution chỉ vì nó có cảnh báo. Nếu công cụ không cảnh báo trên ví dụ, ghi nhận giới hạn quan sát và cấu hình hiện tại.

## 15. Những ngộ nhận cần tránh

1. **“Data-flow analysis và abstract interpretation là hai phương pháp không liên quan.”** Nhiều phân tích luồng dữ liệu là ứng dụng cụ thể của diễn giải trừu tượng.
2. **“Symbolic execution luôn chạy từng đầu vào cụ thể.”** Nó sử dụng biến và điều kiện ký hiệu để đại diện cho nhiều đầu vào; *concolic* mới phối hợp thực thi cụ thể và ký hiệu theo một cách riêng.
3. **“Join của hai nhánh luôn giữ mọi quan hệ.”** Miền khoảng có thể mất tập giá trị rời và quan hệ giữa nhiều biến.
4. **“SAT tự động chứng minh lỗi Java thật.”** SAT chỉ chứng minh các ràng buộc trong mô hình có nghiệm; cần kiểm tra mô hình và khả năng tái hiện.
5. **“UNSAT một đường nghĩa là toàn chương trình an toàn.”** Vẫn có thể còn đường hoặc loại lỗi khác chưa xét.
6. **“UNKNOWN đồng nghĩa UNSAT.”** UNKNOWN không đưa ra kết luận về tính khả thi.
7. **“Một vòng lặp đã chạy qua vài lần trong symbolic execution nghĩa là đã được kiểm chứng đầy đủ.”** Giới hạn unroll có thể bỏ sót đường dài.
8. **“Dùng solver số nguyên toán học cho Java int luôn đúng.”** Phải xét overflow và bit-vector 32 bit nếu cần tương đương ngữ nghĩa.
9. **“Công cụ nào phân tích bytecode cũng thực thi ký hiệu.”** Nhiều công cụ dùng quy tắc/luồng dữ liệu khác, không nhất thiết giải SMT.
10. **“Không có cảnh báo nghĩa là hết nguy cơ.”** Phạm vi, dependency, rule bật, giới hạn đường đi và mô hình có thể chưa bao phủ lỗi.

## 16. Câu hỏi tự kiểm tra cuối bài

1. Path condition là gì và khác trạng thái `IN/OUT` ở nút CFG ở điểm nào?
2. Tại sao `[1,1] ⊔ [3,3] = [1,3]` có thể làm xuất hiện nhánh `x == 2` giả trong `evaluate`?
3. Một miền trừu tượng nào có thể giữ tập `{1,3}` và loại trừ giá trị 2 tốt hơn miền khoảng?
4. Với `guardedLength`, viết ràng buộc gây null dereference trên đường gọi `length()`; kết quả có thể là gì?
5. Khi nào một kết quả `SAT` chưa đủ để kết luận có thể tái hiện lỗi trên JVM?
6. Phân biệt `SAT`, `UNSAT` và `UNKNOWN` bằng một câu cho mỗi trạng thái.
7. Vì sao vòng lặp thường khiến data-flow cần fixed point còn symbolic execution gặp path explosion?
8. Abstract interpretation có thể hỗ trợ symbolic execution giải quyết path explosion bằng những cách nào?
9. Vì sao phải mã hóa phép cộng/trừ số nguyên Java theo bit-vector hoặc một mô hình bảo thủ thích hợp?
10. Khi một công cụ phát cảnh báo có vẻ sai, những dữ liệu nào cần thu thập trước khi phân loại false positive?
11. Vì sao taint analysis cần mô hình source/sink và sanitizer đúng ngữ cảnh dù đã có symbolic execution?
12. Một phương pháp phân tích có thể đồng thời flow-sensitive nhưng path-insensitive không? Giải thích ngắn gọn.

**Ghi nhớ:** **Phân tích luồng dữ liệu** truyền thông tin qua CFG; **diễn giải trừu tượng** định nghĩa cách xấp xỉ, hợp nhất và hội tụ của thông tin; **thực thi ký hiệu** giữ biểu thức và điều kiện đường đi để tìm hoặc loại trừ các cách chạy cụ thể trong một mô hình. Khi kết hợp khéo léo, chúng giúp công cụ phân tích tĩnh Java vừa bao quát chương trình vừa đưa ra bằng chứng sâu hơn cho các vị trí nguy hiểm. Khi đọc cảnh báo, luôn phân biệt **nguy cơ chưa bị loại trừ**, **đường ký hiệu có nghiệm** và **lỗi đã tái hiện**, đồng thời ghi rõ các giả định và giới hạn phân tích.
