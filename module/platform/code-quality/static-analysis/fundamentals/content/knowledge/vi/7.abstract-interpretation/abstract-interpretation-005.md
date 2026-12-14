# Thứ tự bộ phận và dàn thông tin (lattice) ở mức trực quan

## 1. Vì sao công cụ phân tích tĩnh cần “dàn thông tin”?

Xét mã Java sau:

```java
static int length(String text, boolean preferDefault) {
    String value = text;
    if (preferDefault) {
        value = "unknown";
    }
    return value.length();
}
```

Nếu `preferDefault` đúng, `value` là chuỗi khác `null`. Nếu `preferDefault` sai, `value` vẫn nhận giá trị đầu vào `text`, có thể là `null`. Không cần chạy chương trình trên mọi đầu vào để thấy rằng thao tác `value.length()` **có nguy cơ** gây `NullPointerException`.

Nhưng công cụ phải lưu thông tin này thế nào? Nó không thể ghi nhớ mọi chuỗi Java có thể có. Thay vào đó, nó có thể ghi:

- `NULL`: chắc chắn là `null`;
- `NON_NULL`: chắc chắn khác `null`;
- `MAYBE_NULL`: có thể `null` hoặc khác `null`;
- `BOTTOM`: không có trạng thái thực thi nào đạt tới vị trí đang xét.

Từ một tập nhỏ như vậy, công cụ phải biết **thông tin nào chính xác hơn**, **cách hợp nhất hai đường đi**, và **cách thay đổi thông tin sau một phép gán hoặc điều kiện**. Cấu trúc toán học trả lời những câu hỏi ấy là **thứ tự bộ phận (partial order)** và **dàn (lattice)**.

Bài **“Thứ tự bộ phận và dàn thông tin (lattice) ở mức trực quan”** thuộc chương **Diễn giải trừu tượng** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Kiến thức này kết nối phân tích mã nguồn/bytecode Java, CFG, luồng dữ liệu, diễn giải trừu tượng và các quy tắc phát hiện lỗi/bảo mật. Nó cũng giúp bạn đọc cảnh báo đúng ngữ cảnh, phân biệt false positive và đưa kết quả phân tích vào IDE, build, CI một cách có căn cứ.

Sau bài học, bạn có thể:

1. Đọc ký hiệu `a ⊑ b` và giải thích vì sao **ít khả năng hơn thường có nghĩa là chính xác hơn** trong một miền trừu tượng.
2. Nhận ra hai phần tử **không so sánh được** trong một thứ tự bộ phận.
3. Tìm được `join`, `meet`, `top` và `bottom` từ sơ đồ lattice.
4. Tính trạng thái tại điểm nhập nhánh trong CFG Java bằng `join`.
5. Hiểu vai trò của lattice trong giải thuật phân tích dữ liệu lặp đến **điểm cố định (fixed point)**.
6. Giải thích cách lựa chọn miền trừu tượng ảnh hưởng đến độ chính xác của cảnh báo null, chỉ số mảng, tràn số và dữ liệu không tin cậy.

## 2. “Thông tin nhiều hơn” có nghĩa là gì?

Hãy tưởng tượng một biến `name` tại một dòng mã. Một phép phân tích có thể biết:

| Nhận định | Các giá trị cụ thể còn được phép | Mức thông tin |
| --- | --- | --- |
| `name == null` | Chỉ `null` | Cụ thể, chính xác |
| `name != null` | Mọi tham chiếu khác `null` | Cụ thể về nullness, chưa biết nội dung |
| Không biết nullness | Cả `null` và tham chiếu khác `null` | Ít chính xác hơn |
| Đường đi không thể đến đây | Không có giá trị nào | Trạng thái bất khả đạt |

Chúng ta thống nhất **hướng ký hiệu** trong bài này:

> `a ⊑ b` nghĩa là **a chính xác ít nhất bằng b**, hay nói theo tập giá trị: mọi trạng thái cụ thể do `a` cho phép cũng được `b` cho phép.

Ví dụ: `NULL ⊑ MAYBE_NULL` và `NON_NULL ⊑ MAYBE_NULL`. Cả hai khẳng định cụ thể đều **mạnh hơn** (loại trừ nhiều khả năng hơn) so với “có thể null”.

Không phải mọi tài liệu đều đặt tên cho chiều thứ tự giống nhau. Một số nơi gọi hướng này là *precision order*, nơi khác nói *information order*. Vì vậy, khi đọc tài liệu hoặc mã nguồn công cụ, **hãy kiểm tra ý nghĩa của ký hiệu**, đừng chỉ dựa vào tên gọi “lớn hơn/nhỏ hơn”.

### Mô hình trực quan bằng tập hợp

Giả sử chỉ quan tâm tới hai loại giá trị: `null` và `not-null`. Tạm ký hiệu:

```text
γ(BOTTOM)     = ∅
γ(NULL)       = {null}
γ(NON_NULL)   = {mọi tham chiếu khác null}
γ(MAYBE_NULL) = {null} ∪ {mọi tham chiếu khác null}
```

Ký hiệu `γ` (gamma) gọi là **concretization**: một trạng thái trừu tượng đại diện cho những trạng thái cụ thể nào. Khi `γ(a) ⊆ γ(b)`, ta nói `a ⊑ b`. Đây là cách dựng đơn giản, có ích để kiểm tra trực giác về **độ chính xác**.

Điểm quan trọng: `NULL` và `NON_NULL` **không so sánh được**. `NULL` không chính xác “hơn” `NON_NULL`, cũng không ngược lại; chúng mô tả hai tập giá trị rời nhau. Cả hai đều chính xác hơn `MAYBE_NULL`.

## 3. Thứ tự bộ phận (partial order) là gì?

Một quan hệ `⊑` trên tập `D` được gọi là **thứ tự bộ phận** khi thỏa ba tính chất:

1. **Phản xạ:** `a ⊑ a`. Mỗi phần tử có độ chính xác bằng chính nó.
2. **Phản đối xứng:** nếu `a ⊑ b` và `b ⊑ a` thì `a = b`.
3. **Bắc cầu:** nếu `a ⊑ b` và `b ⊑ c` thì `a ⊑ c`.

Đó là **bộ phận**, vì có thể tồn tại hai phần tử `a, b` mà cả `a ⊑ b` lẫn `b ⊑ a` đều sai. Nếu mọi cặp đều so sánh được thì mới là **thứ tự toàn phần (total order)**.

Ví dụ thứ tự bao hàm tập hợp (`⊆`):

```text
{1} ⊆ {1,2}
{2} ⊆ {1,2}

{1} và {2}: không tập nào chứa tập kia.
```

**Ví dụ phản ví dụ dễ gặp:** nếu nói “trạng thái A nghiêm trọng hơn trạng thái B” thì chưa đủ để định nghĩa thứ tự cho phân tích tĩnh. Mức độ nghiêm trọng của cảnh báo là một đại lượng về **tác động hoặc ưu tiên**; thứ tự trừu tượng ở đây mô tả **những giá trị mà trạng thái có thể đại diện**, không phải severity của lỗi.

## 4. Dàn (lattice): ghép thông tin và tìm phần chung

Một thứ tự bộ phận được gọi là **lattice** nếu với mọi cặp `a, b` đều tồn tại:

- **Cận trên bé nhất** (*least upper bound*, `join`), ký hiệu `a ⊔ b`.
- **Cận dưới lớn nhất** (*greatest lower bound*, `meet`), ký hiệu `a ⊓ b`.

Định nghĩa bằng lời:

| Phép toán | Câu hỏi | Khi phân tích tĩnh thường dùng |
| --- | --- | --- |
| `join(a,b) = a ⊔ b` | “Mô tả **chung an toàn và chính xác nhất có thể** bao phủ cả a lẫn b là gì?” | Hợp nhất các đường đi tại nút CFG |
| `meet(a,b) = a ⊓ b` | “Mô tả chính xác nhất còn tương thích với **cả** ràng buộc a và b là gì?” | Kết hợp/lọc các ràng buộc |
| `top = ⊤` | “Khi không biết gì hữu ích, mô tả nào bao phủ **mọi** khả năng?” | Giá trị không xác định trong miền phân tích |
| `bottom = ⊥` | “Không có trạng thái cụ thể nào?” | Đường đi bất khả thi hoặc điểm chưa reachable |

**Đừng hiểu `join` là phép cộng, cũng đừng hiểu `meet` luôn là phép lấy giao tập thông thường.** Chúng được xác định theo thứ tự của **miền trừu tượng đang dùng**. Trên miền tập hợp đầy đủ, join đúng là hợp tập và meet đúng là giao tập; trên miền khoảng số, join có thể phải nới rộng đến *khoảng nhỏ nhất bao trùm*.

### Sơ đồ Hasse cho miền nullness

```text
                 ⊤ = MAYBE_NULL
                   /       \
                  /         \
               NULL       NON_NULL
                  \         /
                   \       /
                       ⊥
```

Quy ước trong sơ đồ: **càng lên trên, tập trạng thái cụ thể càng rộng, thông tin càng ít chính xác**. Các cạnh biểu diễn quan hệ thứ tự trực tiếp; từ đó suy ra các quan hệ bắc cầu.

Hai ví dụ cần thuộc:

```text
NULL ⊔ NON_NULL = MAYBE_NULL
NULL ⊓ NON_NULL = ⊥
```

Tại điểm nối của hai nhánh, một nhánh bảo đảm null, nhánh kia bảo đảm non-null, chỉ có thể kết luận **có thể null**. Nếu lại yêu cầu một trạng thái phải đồng thời “chắc chắn null” và “chắc chắn non-null”, tập khả năng rỗng, tức `⊥`.

### Bảng join của miền nullness

| `⊔` | `⊥` | `NULL` | `NON_NULL` | `MAYBE_NULL` |
| --- | --- | --- | --- | --- |
| `⊥` | `⊥` | `NULL` | `NON_NULL` | `MAYBE_NULL` |
| `NULL` | `NULL` | `NULL` | `MAYBE_NULL` | `MAYBE_NULL` |
| `NON_NULL` | `NON_NULL` | `MAYBE_NULL` | `NON_NULL` | `MAYBE_NULL` |
| `MAYBE_NULL` | `MAYBE_NULL` | `MAYBE_NULL` | `MAYBE_NULL` | `MAYBE_NULL` |

Bảng meet tương ứng có:

```text
a ⊓ ⊤ = a
a ⊓ ⊥ = ⊥
NULL ⊓ NON_NULL = ⊥
NULL ⊓ MAYBE_NULL = NULL
NON_NULL ⊓ MAYBE_NULL = NON_NULL
```

Những phép toán lattice có tính **giao hoán**, **kết hợp**, **lũy đẳng** (ví dụ `a ⊔ a = a`) và **hấp thụ** (`a ⊔ (a ⊓ b) = a`). Đây là tính chất hữu ích để phép hợp nhất không phụ thuộc tùy tiện vào thứ tự duyệt các predecessor.

### `⊤` không đồng nghĩa “lỗi”, `⊥` không đồng nghĩa “an toàn”

`MAYBE_NULL` chỉ nói **không đủ bằng chứng loại trừ null**; một lần chạy cụ thể có thể hoàn toàn an toàn. `⊥` nghĩa là **không có đường thực thi hợp lệ tới trạng thái đang xét** trong mô hình, không có nghĩa giá trị bằng `null`, bằng 0 hay một biến đã được khởi tạo.

Nhầm lẫn này dễ dẫn tới hai lỗi khi đọc báo cáo: coi mọi cảnh báo “possible null” là lỗi chắc chắn, hoặc tưởng rằng “bottom” là một trạng thái dữ liệu Java có thể quan sát trong runtime.

## 5. Bài toán Java: vì sao cần join sau `if/else`?

Tạo tệp `LatticeNullLab.java`:

```java
public final class LatticeNullLab {
    private LatticeNullLab() {}

    static int unsafeLength(boolean flag) {
        String value;
        if (flag) {
            value = null;
        } else {
            value = "ready";
        }
        return value.length();
    }

    static int safeLength(boolean flag) {
        String value;
        if (flag) {
            value = null;
        } else {
            value = "ready";
        }
        if (value == null) {
            return 0;
        }
        return value.length();
    }

    public static void main(String[] args) {
        System.out.println(safeLength(true));   // 0
        System.out.println(safeLength(false));  // 5
        // System.out.println(unsafeLength(true)); // NPE
    }
}
```

Biên dịch và chạy:

```bash
javac LatticeNullLab.java
java LatticeNullLab
```

CFG rút gọn cho `unsafeLength`:

```text
               [Entry]
                  |
             [if (flag)]
              /       \
           true       false
             |          |
       [value=null]  [value="ready"]
             \          /
              \        /
               [Join]
                  |
          [value.length()]
                  |
                [Exit]
```

Tại nhánh true, trừu tượng hóa `value` thành `NULL`; nhánh false thành `NON_NULL`. Ở `Join`, cả hai nhánh đều có thể đến:

```text
IN(Join).value
    = OUT(True).value ⊔ OUT(False).value
    = NULL ⊔ NON_NULL
    = MAYBE_NULL
```

Đó là lý do phân tích nullness có thể cảnh báo tại `value.length()`. Thực tế, gọi `unsafeLength(true)` sẽ gây `NullPointerException`; gọi `unsafeLength(false)` thì không.

### Điều kiện có thể làm trạng thái chính xác trở lại

Trong `safeLength`, sau join, chương trình thực hiện:

```java
if (value == null) {
    return 0;
}
return value.length();
```

Điều kiện tạo hai phép lọc:

```text
Trước if: value = MAYBE_NULL
  |
  +-- true  (value == null) --> value = NULL --> return 0
  |
  +-- false (value != null) --> value = NON_NULL --> length()
```

Đường true đã kết thúc bằng `return`, vì vậy tại `length()` chỉ còn trạng thái `NON_NULL`. **Join làm mất độ chính xác khi gộp đường; phép lọc trên cạnh điều kiện có thể khôi phục một phần độ chính xác ấy.**

Đừng kết luận rằng chỉ cần nhìn thấy dòng `if (value == null)` là đủ. Còn phải kiểm tra đường nào đến lời dùng, có phép gán lại hoặc lời gọi thay đổi dữ liệu giữa lúc kiểm tra và lúc dùng hay không, và liệu kiểm tra có nhắm đúng biến/trường cần đọc không.

## 6. Lattice không chỉ dùng cho null: miền khoảng số nguyên

Để phát hiện chỉ số mảng vượt giới hạn hoặc phép chia cho 0, công cụ có thể quan tâm đến **khoảng giá trị** (*interval domain*):

```text
[l, u] = mọi giá trị số nguyên trong khoảng l <= x <= u
[4, 4] = chỉ có thể là 4
[0, 9] = có thể từ 0 đến 9
[-∞, +∞] = không biết giới hạn số hữu ích
⊥ = tập giá trị rỗng
```

Trong mô hình số nguyên toán học đơn giản, đặt `[l₁,u₁] ⊑ [l₂,u₂]` khi `[l₁,u₁]` là tập con của `[l₂,u₂]`; tức `l₂ ≤ l₁` và `u₁ ≤ u₂`.

Ví dụ:

```text
[2,2] ⊑ [0,5] ⊑ [-∞,+∞]

[0,2] và [4,6] không so sánh được.
```

Với miền khoảng gồm các khoảng hợp lệ và `⊥`:

- `join([1,3],[5,7]) = [1,7]`: **bao lồi** (*interval hull*) nhỏ nhất chứa cả hai khoảng.
- `meet([1,5],[3,8]) = [3,5]`: phần giao.
- `meet([0,2],[5,7]) = ⊥`: hai khoảng không giao.
- `join(⊥,[2,6]) = [2,6]`.

**Một mất mát độ chính xác quan trọng:** `[1,3] ⊔ [5,7] = [1,7]` còn bao gồm cả giá trị 4 dù 4 không xuất hiện ở bất kỳ nhánh nào. Miền khoảng **không biểu diễn được lỗ hổng** giữa hai đoạn; đây là đánh đổi giữa chi phí phân tích và độ chính xác.

### Ví dụ Java với chỉ số mảng

```java
static int read(int[] values, boolean chooseFirst) {
    int index;
    if (chooseFirst) {
        index = 0;
    } else {
        index = 4;
    }
    return values[index];
}
```

Sau join, phân tích khoảng đơn giản ghi `index ∈ [0,4]`. Để khẳng định `values[index]` luôn hợp lệ, còn cần biết `values != null` và `values.length >= 5`. Nếu mảng có độ dài 3, nhánh `index = 4` gây `ArrayIndexOutOfBoundsException`.

Nếu chương trình bảo đảm chỉ số thực tế thuộc tập `{0,4}`, miền khoảng vẫn đưa ra một xấp xỉ `[0,4]` và chứa 1,2,3 không thể xảy ra. Đôi khi điều đó chỉ làm phân tích kém chính xác; đôi khi nó tạo **false positive** ở các điều kiện phức tạp hơn. Miền tập giá trị hữu hạn hoặc phân tích nhạy theo đường đi có thể giữ nhiều chi tiết hơn, nhưng cũng tốn tài nguyên hơn.

### Lưu ý đặc biệt về Java `int`, `long`

Các công thức khoảng dùng `-∞` và `+∞` thường minh họa **số nguyên toán học**. Trong Java thực tế, `int` là số nguyên có dấu 32 bit và `long` có dấu 64 bit; phép cộng có thể **tràn và quấn vòng**. Một miền khoảng chỉ mô phỏng số học vô hạn mà bỏ qua overflow có thể suy luận không vững (unsound). Công cụ phải mô hình hóa miền bit-vector, mở rộng bảo thủ khi có nguy cơ tràn, hoặc nêu rõ giả định không tràn.

## 7. Tập giá trị chính xác hơn và quan hệ đánh đổi

Một miền trừu tượng đơn giản khác là **tập con của một tập giá trị hữu hạn**. Cho `U = {0,1,2}`, ta có lattice `P(U)` gồm mọi tập con của `U`.

```text
                {0,1,2} = ⊤
          /         |         \
       {0,1}     {0,2}      {1,2}
         | \       / \        / |
         |  \     /   \      /  |
        {0}   {1}     {2}   (các cạnh theo bao hàm)
          \     |      /
                ∅ = ⊥
```

Sơ đồ trên chỉ mang tính **gợi hình**; hãy dùng quy tắc `⊆` để kiểm tra cạnh cho chính xác. Ở miền tập hợp:

```text
join(A,B) = A ∪ B
meet(A,B) = A ∩ B
```

Với `A = {0,2}` và `B = {1,2}`:

```text
A ⊔ B = {0,1,2}
A ⊓ B = {2}
```

Nếu chuyển sang miền khoảng, `{0,2}` thường bị xấp xỉ bởi `[0,2]`, bao gồm 1. Miền tập hợp chính xác hơn đối với dữ liệu hữu hạn, nhưng lưu một tập giá trị lớn hoặc mọi kết hợp của nhiều biến có thể đắt đỏ.

**Bài học thiết kế:** không có một lattice “tốt nhất cho mọi lỗi”. Miền nullness phù hợp để hỏi “có thể giải tham chiếu null không?”, miền khoảng phù hợp để hỏi “chỉ số có thể âm/vượt cận không?”, miền taint phù hợp để hỏi “dữ liệu không tin cậy có thể đến sink không?”. Công cụ thường kết hợp nhiều miền hoặc dùng nhiều bộ phân tích chuyên biệt.

## 8. Ghép nhiều biến: trạng thái trừu tượng của một chương trình

Với hai biến `x` và `y`, phân tích có thể dùng một môi trường:

```text
state = {
  x -> [0,5],
  y -> [3,3]
}
```

Thứ tự và join của một **tích trực tiếp (product domain)** có thể tính theo từng biến:

```text
stateA = { x -> [0,2], y -> [4,4] }
stateB = { x -> [5,7], y -> [4,4] }

stateA ⊔ stateB
  = { x -> [0,7], y -> [4,4] }
```

Cách này dễ triển khai nhưng có thể **mất quan hệ giữa các biến**. Ví dụ:

```java
int x, y;
if (flag) {
    x = 0;
    y = 1;
} else {
    x = 1;
    y = 0;
}
// Luôn có x + y == 1, nhưng miền khoảng theo từng biến
// chỉ biết x ∈ [0,1] và y ∈ [0,1].
```

Với thông tin khoảng độc lập, phép cộng được xấp xỉ thành `x + y ∈ [0,2]`, không còn biết chính xác là 1. Miền quan hệ (*relational domain*) như một số dạng ràng buộc tuyến tính có thể giữ tính chất `x + y = 1` tốt hơn, đổi lại chi phí phân tích và triển khai cao hơn.

Điều này giải thích tại sao cùng đoạn mã, hai công cụ có thể đưa ra cảnh báo khác nhau dù cả hai đều thực hiện phân tích dữ liệu: chúng có thể chọn **miền trừu tượng, độ nhạy theo nhánh và mô hình quan hệ** khác nhau.

## 9. Phép chuyển trạng thái phải đơn điệu

Để dùng lattice trong giải thuật phân tích dữ liệu, ta định nghĩa một **hàm chuyển (transfer function)** cho mỗi câu lệnh hoặc basic block:

```text
OUT[n] = F_n(IN[n])
```

Ví dụ phép gán local `value = "ok"` trong miền nullness:

```text
F_assign(state)[value] = NON_NULL
```

Với `value = other`, nếu không có side effect, ta sao chép trạng thái trừu tượng của `other` sang `value`. Với điều kiện `if (value == null)`, các cạnh true/false có thể lọc:

```text
F_true(NULL)       = NULL
F_true(NON_NULL)   = ⊥
F_true(MAYBE_NULL) = NULL

F_false(NULL)       = ⊥
F_false(NON_NULL)   = NON_NULL
F_false(MAYBE_NULL) = NON_NULL
```

Một yêu cầu quan trọng là **tính đơn điệu (monotonicity)**:

```text
Nếu a ⊑ b thì F(a) ⊑ F(b).
```

Nói cách khác, nếu đầu vào `b` ít chính xác hơn `a` thì phép chuyển không được tạo ra một kết quả ở `b` chính xác hơn kết quả ở `a` theo cách vi phạm quan hệ thứ tự. Trong thiết kế chuẩn của phân tích luồng dữ liệu đơn điệu, điều này giúp giải thuật hội tụ đến điểm cố định theo phương trình cần giải.

**Đơn điệu không tự động bảo đảm soundness.** Một hàm chuyển phải còn mô tả an toàn ngữ nghĩa thực của câu lệnh: mọi trạng thái cụ thể có thể xuất hiện sau lệnh phải nằm trong phần cụ thể hóa của kết quả trừu tượng. Nếu bỏ qua phép gán qua alias, lời gọi có side effect hoặc overflow, một hàm có thể vẫn đơn điệu nhưng cho kết quả không vững.

### Mối liên hệ giữa `α` và `γ`

Trong diễn giải trừu tượng, người ta thường phân biệt:

- `γ(a)`: tập trạng thái cụ thể mà phần tử trừu tượng `a` đại diện.
- `α(C)`: phần tử trừu tượng thích hợp để mô tả tập trạng thái cụ thể `C`.

Ví dụ:

```text
α({null})                          = NULL
α({một đối tượng khác null})       = NON_NULL
α({null, một đối tượng khác null}) = MAYBE_NULL
α(∅)                               = ⊥
```

Trong một thiết lập lý thuyết chuẩn, hai ánh xạ có thể tạo thành **Galois connection** với quan hệ:

```text
α(C) ⊑ a   khi và chỉ khi   C ⊆ γ(a)
```

Không cần chứng minh công thức này trong bài nhập môn, nhưng nó giúp hiểu ý tưởng: **trừu tượng hóa phải bao phủ những gì có thể xảy ra**, không được tùy tiện bỏ một trường hợp chỉ vì công cụ chưa quan sát thấy nó.

## 10. Điểm cố định: vì sao phân tích phải lặp lại?

Với CFG, thông tin tại đầu một block được hợp nhất từ các predecessor:

```text
IN[entry] = abstract(initialStates)
IN[n]     = ⨆ OUT[p] trên các cạnh p -> n
OUT[n]    = F_n(IN[n])
```

Ở rẽ nhánh không có vòng lặp, thường có thể đi qua CFG theo thứ tự phù hợp để tính kết quả. Nhưng với **vòng lặp**, một predecessor của header có thể là **cạnh quay lại** từ thân vòng. Trạng thái của header lại phụ thuộc vào kết quả một vòng chạy trước đó. Vì thế ta thường tính lặp cho đến khi:

```text
IN_mới[n] == IN_cũ[n] cho mọi nút (theo miền trừu tượng)
```

Khi kết quả không đổi nữa, ta đã đạt một **điểm cố định** của hệ phương trình đang giải.

### Ví dụ `while` với miền khoảng

```java
static int countToLimit(int limit) {
    int i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

Xét `limit` là một `int` đầu vào bất kỳ. Vì `i` bắt đầu từ 0, vòng chỉ tăng `i` khi `i < limit` và `limit` không lớn hơn `Integer.MAX_VALUE`, nên không cần đi qua một giá trị âm do tràn ở chính ví dụ này. Tuy nhiên, bộ phân tích miền khoảng đơn giản có thể trước tiên nhìn thấy các trạng thái:

```text
Từ entry đến header: i = [0,0]
Sau một số vòng:      i = [0,1]
Rồi:                  i = [0,2]
Rồi:                  i = [0,3]
...
```

Nếu bỏ qua ràng buộc hữu hạn và dùng miền khoảng trên số nguyên toán học với các cận bất kỳ, chuỗi này **không ổn định sau một số lượt cố định** khi không có cận trên hiệu quả. Trong Java `int`, tập giá trị thật hữu hạn, nhưng số lượng khả năng lớn khiến việc chờ đến khi duyệt hết là không thực tế.

### Widening: chủ động nới rộng để hội tụ

Để tránh lặp quá lâu trên miền có chuỗi tăng vô hạn hoặc rất dài, phân tích có thể dùng **widening**, ký hiệu `▽`, giúp đẩy nhanh việc đạt một xấp xỉ ổn định.

Một widening đơn giản trên khoảng có thể giữ cận dưới 0 và nới cận trên từ 1, 2, 3… thành `+∞`:

```text
[0,0] ⊔ [0,1] = [0,1]
[0,1] ▽ [0,2] = [0,+∞]    (ví dụ quy tắc widening)
```

Kết quả `[0,+∞]` có thể thừa nhiều giá trị so với những gì thực sự xảy ra, nhưng nó bao phủ an toàn các giá trị không âm. Một số giải thuật sau đó dùng **narrowing** hoặc thông tin điều kiện vòng để thu hẹp xấp xỉ mà vẫn bảo toàn tính đúng đắn.

Widening **không phải** phép join thông thường: nó có thể nhảy tới phần tử kém chính xác hơn nhiều để bảo đảm quá trình lặp dừng. Chọn thời điểm widening, bộ ngưỡng (*thresholds*), thứ tự duyệt và độ chính xác của guard là các quyết định kỹ thuật ảnh hưởng cả hiệu năng lẫn lượng cảnh báo.

### Sơ đồ trực quan

```text
Entry / trạng thái đầu
         |
         v
     Header vòng <---------------+
         |                       |
        join                     |
         |                       |
         v                       |
     Body transfer --------------+
         |
         v
   Lặp tới khi ổn định
     (có thể widening)
         |
         v
    Dùng kết quả ở exit
```

Tại mọi bước, việc **nới rộng tập khả năng** giúp tránh bỏ sót trạng thái thực, nhưng xấp xỉ quá rộng có thể khiến nhiều thao tác trông có nguy cơ hơn thực tế.

## 11. Từ lattice đến taint analysis và bảo mật

Một quy tắc bảo mật cần biết giá trị từ nguồn không tin cậy (*source*) có thể đi tới thao tác nhạy cảm (*sink*) hay không. Miền trừu tượng tối giản có thể dùng bốn trạng thái:

```text
                  MAYBE_TAINTED (⊤)
                    /          \
                 CLEAN        TAINTED
                    \          /
                        ⊥
```

- `CLEAN`: chắc chắn dữ liệu không bị đánh dấu taint theo mô hình đang dùng.
- `TAINTED`: chắc chắn mang taint theo mô hình.
- `MAYBE_TAINTED`: có thể clean hoặc tainted.
- `⊥`: không có trạng thái tại điểm đang xét.

Khi một nhánh lấy dữ liệu hằng an toàn, nhánh kia lấy chuỗi từ HTTP request, join có thể thành `MAYBE_TAINTED`. Nếu dùng giá trị đó trực tiếp để ghép SQL, công cụ cần xem xét nguy cơ injection.

Minh họa luồng dữ liệu:

```text
Nhánh A: "admin"             -> CLEAN
                                   \
                                    join -> MAYBE_TAINTED -> sink SQL
                                   /
Nhánh B: request parameter  -> TAINTED
```

**Lưu ý về ý nghĩa của taint:** nhiều công cụ dùng miền hai mức “chưa thấy taint / có thể taint” thay vì phân biệt chắc chắn `TAINTED` với `MAYBE_TAINTED`. Tên trạng thái, cách ghép và chính sách phát cảnh báo phụ thuộc thiết kế. Ở đây sơ đồ bốn phần tử chỉ để làm rõ quan hệ thứ tự và phép join.

Một giá trị đã đi qua sanitizer **chỉ có thể được coi là sạch đối với loại sink/ngữ cảnh mà sanitizer thật sự bảo vệ**. Ví dụ, lọc ký tự HTML không thay thế truy vấn SQL tham số hóa. Cấu trúc lattice giúp theo dõi thông tin; **nó không tự chứng minh** một hàm lọc dữ liệu là chính xác.

## 12. Lattice liên quan thế nào đến báo động sai?

Khi phân tích tĩnh phát ra cảnh báo, thường có một trạng thái trừu tượng tại dòng mã khiến nguy cơ **chưa được loại trừ**. Có hai kết luận khác nhau:

1. **Có lỗi thực:** tồn tại đầu vào/đường chạy hợp lệ đưa chương trình tới hành vi sai.
2. **Phân tích chưa đủ chính xác:** miền trừu tượng chứa cả một số trạng thái không thể xảy ra, nên công cụ cảnh báo dù đường chạy gây lỗi không khả thi trong chương trình thực.

Ví dụ:

```java
static int onlyOdd(boolean flag) {
    int x = flag ? 1 : 3;
    if (x == 2) {
        return 100 / (x - 2); // Nhánh này không thể xảy ra
    }
    return x;
}
```

Một phân tích khoảng thô có thể nhận `x ∈ [1,3]` sau phép chọn, tức bao gồm 2. Nếu chỉ dùng khoảng và không tận dụng đủ ràng buộc điều kiện, công cụ có thể nghĩ nhánh `x == 2` là khả thi và cảnh báo phép chia cho 0. Đây là **một ví dụ có thể phát sinh false positive**, không phải cam kết rằng công cụ cụ thể sẽ báo.

Miền tập giá trị `{1,3}` có thể loại trừ giá trị 2 ngay; một phân tích có khả năng chứng minh đường đi bất khả thi cũng có thể loại bỏ cảnh báo. Sự khác biệt không nhất thiết nằm ở việc công cụ “đúng” hay “sai” về Java; nó có thể nằm ở **lựa chọn xấp xỉ thông tin**.

Ngược lại, **false negative** là lỗi có thật nhưng không được cảnh báo. Trong lý thuyết, một phép phân tích **sound đối với loại lỗi và mô hình đã xác định**, nếu triển khai đúng và bao phủ đầy đủ những hành vi cần xét, sẽ không bỏ sót lỗi thuộc phạm vi bảo đảm đó. Trong ứng dụng thực tế, công cụ có thể giới hạn đường gọi, thư viện, reflection, native code, concurrency, cấu hình rule hoặc giả định môi trường; vì thế không được đồng nhất “không có cảnh báo” với “không có lỗi”.

### Khi đọc cảnh báo Java, hãy hỏi

| Câu hỏi | Mục đích |
| --- | --- |
| Phân tích đang theo dõi thuộc tính gì? | Nullness, khoảng số, taint, vòng đời tài nguyên… |
| Tại sink, công cụ còn những khả năng nào? | `NULL`/`MAYBE_NULL`, khoảng có 0, taint có thể tới sink… |
| Những đường đi nào nhập lại trước cảnh báo? | Xác định phép join làm mất thông tin hay không |
| Có giả định/ràng buộc nào công cụ chưa biết? | Contract, annotation, kiểm tra ở caller, bất biến nghiệp vụ |
| Có alias hoặc side effect không? | Tránh kết luận sai khi trường/mảng bị sửa qua tham chiếu khác |
| Có thể tái hiện được không? | Test với đầu vào biên, so CFG, đọc rule ID |
| Cấu hình đủ thông tin chưa? | JDK, classpath, bytecode, generated code, phiên bản rule |

Nếu chưa chứng minh được nguyên nhân, ghi **needs investigation**. Chỉ kết luận **false positive** và suppress khi có bằng chứng cụ thể về tính bất khả thi của đường chạy hoặc biện pháp bảo vệ đủ mạnh trong ngữ cảnh thực.

## 13. Áp dụng thực tế trong IDE, build và CI

Công cụ Java khác nhau chọn miền trừu tượng và cách triển khai khác nhau:

| Công cụ/nhóm công cụ | Thông tin và thời điểm phân tích điển hình | Điều nên kiểm tra khi đọc cảnh báo |
| --- | --- | --- |
| **Error Prone** | Kiểm tra mã Java trong quá trình biên dịch, dùng thông tin compiler | Kiểu, đường đi mà rule thực sự hiểu, cấu hình checker |
| **PMD** | Nhiều quy tắc trên AST/mã nguồn; độ sâu phụ thuộc quy tắc và khả năng type resolution | Rule ID, version, bộ quy tắc, classpath và khả năng phân giải tên |
| **SpotBugs** | Phân tích bytecode sau biên dịch, có một số phân tích luồng dữ liệu | Class đã biên dịch, dependency, loại mẫu lỗi, phạm vi phân tích |
| **Nền tảng tổng hợp như SonarQube** | Báo cáo quy tắc, theo dõi vấn đề và quality gate | Phiên bản analyzer, cấu hình, baseline và chính sách mã mới |

**Không nên tự suy đoán** rằng công cụ nào cũng dùng lattice bốn trạng thái giống ví dụ bài học. Nhiều công cụ dùng miền phức tạp hơn hoặc chỉ áp dụng quy tắc cú pháp mà không giải một bài toán fixed point toàn chương trình.

Trong IDE, nên quan sát vị trí cảnh báo và các nhánh dẫn tới đó để sửa sớm. Với build, dùng lệnh nhất quán và lưu phiên bản plugin/JDK. Trong CI, giữ báo cáo và phân biệt **cảnh báo mới** so với baseline để không đánh đồng nợ lịch sử với tác động của một pull request.

Khi thay phiên bản công cụ hoặc bộ quy tắc, số cảnh báo có thể thay đổi chỉ do **khác miền trừu tượng, khác chiến lược join/widening, khác mô hình thư viện hoặc khác cấu hình**, chứ chưa chắc do chất lượng mã nguồn thay đổi. Vì thế báo cáo đánh giá cần lưu điều kiện quét và giải thích cách phân loại.

## 14. Bài thực hành tính tay

### Bài A — Thứ tự bộ phận và nullness

Với lattice ở mục 4, trả lời:

1. `NULL ⊑ NON_NULL` có đúng không? Vì sao?
2. Tính `NULL ⊔ NON_NULL`, `NULL ⊓ NON_NULL`.
3. Tính `NON_NULL ⊔ ⊥` và `MAYBE_NULL ⊓ NON_NULL`.
4. Vì sao `⊤` không có nghĩa một biến **chắc chắn null**?

**Đối chiếu:** (1) sai vì hai tập rời nhau; (2) lần lượt là `MAYBE_NULL` và `⊥`; (3) lần lượt là `NON_NULL` và `NON_NULL`; (4) `⊤` mô tả cả null và non-null.

### Bài B — Chạy ví dụ Java theo đường đi

Với `LatticeNullLab`, thực hiện:

1. Dự đoán đầu ra của `safeLength(true)` và `safeLength(false)`.
2. Bỏ comment `unsafeLength(true)` để quan sát `NullPointerException`.
3. Vẽ CFG và điền nullness vào từng nhánh và điểm join.
4. Thay `value = null` bằng `value = "x"` rồi tính lại join; giải thích thay đổi về cảnh báo.

**Đối chiếu:** ban đầu điểm join ở `unsafeLength` là `MAYBE_NULL`. Sau khi đổi cả hai nhánh thành chuỗi khác null, join là `NON_NULL`.

### Bài C — Tính join/meet của khoảng

Không dùng công cụ trước, hãy tính:

| Phép tính | Kết quả cần tìm |
| --- | --- |
| `[0,2] ⊔ [4,5]` | Khoảng nhỏ nhất bao trùm cả hai |
| `[0,4] ⊓ [3,6]` | Phần giao |
| `[0,1] ⊓ [3,4]` | Giao rỗng |
| `[-∞,+∞] ⊓ [5,9]` | Khoảng bị ràng buộc |

**Đối chiếu:** lần lượt `[0,5]`, `[3,4]`, `⊥` và `[5,9]`. Nêu một giá trị mà kết quả join đầu tiên chứa dù không xuất hiện ở một trong hai khoảng ban đầu.

### Bài D — Lần theo fixed point của vòng lặp

Với `countToLimit` ở mục 10, hãy:

1. Xác định đầu vào của loop header từ entry và từ back edge.
2. Viết vài bước xấp xỉ của `i` nếu chỉ nhìn sự tăng theo vòng.
3. Giải thích tại sao có thể cần widening trong miền khoảng có cận không giới hạn.
4. Nêu vì sao `[0,+∞]` là một xấp xỉ bảo thủ nhưng có thể làm mất thông tin hữu ích.

### Bài E — Đánh giá một cảnh báo trong dự án

Chọn một cảnh báo Java thực sự xuất hiện trong IDE/build/CI liên quan đến nullness, chia cho 0, chỉ số mảng hoặc taint. Ghi tên và phiên bản công cụ, rule ID, commit và đường đi liên quan. Thử phác họa **miền thông tin** mà công cụ có thể đã dùng ở điểm cảnh báo; nêu rõ đó là **mô hình suy luận của người học**, không khẳng định là triển khai nội bộ nếu chưa có tài liệu.

Đưa ra một trong ba kết luận có bằng chứng: **true positive**, **false positive**, hoặc **needs investigation**. Nếu công cụ không phát hiện lỗi mẫu, ghi nhận giới hạn thực tế thay vì tạo cảnh báo giả.

## 15. Những ngộ nhận cần tránh

1. **“Partial order thì luôn so sánh được mọi cặp.”** Không: `NULL` và `NON_NULL` là hai phần tử không so sánh được.
2. **“Càng ở trên lattice càng chính xác.”** Với quy ước `a ⊑ b` trong bài, lên trên nghĩa là **bao phủ nhiều khả năng hơn** và thường **ít chính xác hơn**.
3. **“Join lấy một trong hai nhánh tùy ý.”** Join phải an toàn cho **mọi nhánh có thể tới điểm nối**.
4. **“Meet của hai trạng thái khác nhau luôn là bottom.”** Chỉ khi chúng không có phần thông tin chung theo miền; ví dụ `[0,5] ⊓ [3,8] = [3,5]`.
5. **“Top là lỗi chắc chắn, bottom là giá trị null.”** Cả hai đều sai về mặt ý nghĩa.
6. **“Miền khoảng thể hiện chính xác mọi tập số.”** Không: join của hai khoảng rời có thể chứa giá trị mới.
7. **“Đơn điệu nghĩa là chắc chắn sound.”** Đơn điệu hỗ trợ fixed point; soundness còn cần mô hình đúng hành vi cụ thể.
8. **“Widening là join và không mất thông tin.”** Widening có thể nới rộng vượt join để hội tụ nhanh, đánh đổi độ chính xác.
9. **“Không có cảnh báo nghĩa là mã an toàn.”** Kết quả phụ thuộc luật đang bật, phạm vi quét và giả định của analyzer.

## 16. Câu hỏi tự kiểm tra cuối bài

1. Trong miền nullness, `NULL` và `NON_NULL` ở cùng độ cao vì lý do gì? Có thể nói trạng thái nào “an toàn hơn” chỉ dựa trên quan hệ lattice không?
2. Với `a ⊑ b`, hãy dùng tập giá trị cụ thể hóa `γ` để giải thích hướng **chính xác hơn → ít chính xác hơn**.
3. Nếu một nhánh biết `x ∈ [1,3]` và nhánh còn lại biết `x ∈ [5,7]`, kết quả join là gì? Điểm yếu của kết quả là gì?
4. Tại sao tại `return value.length()` trong `safeLength`, phân tích nullness có thể biết `value` là `NON_NULL` dù ở một điểm trước đó nó là `MAYBE_NULL`?
5. Tại sao một phân tích chỉ giữ khoảng cho từng biến khó chứng minh `x + y == 1` trong ví dụ hai nhánh?
6. Phân biệt **join tại điểm nhập**, **meet khi kết hợp ràng buộc** và **widening ở vòng lặp** bằng một câu cho mỗi khái niệm.
7. Điều gì phải đúng về hàm chuyển `F` để phép lặp trên lattice có ý nghĩa, và vì sao điều kiện đó chưa đủ để bảo đảm soundness?
8. Nêu một tình huống false positive có thể do join làm mất thông tin, và một giới hạn công cụ có thể dẫn đến false negative.
9. Tại sao khi chuyển từ mã nguồn Java sang bytecode hoặc nâng cấp bộ phân tích, số cảnh báo có thể thay đổi dù mã nghiệp vụ không sửa?

**Ghi nhớ:** **Thứ tự bộ phận** trả lời “thông tin nào chính xác ít nhất bằng thông tin nào?”, còn **lattice** cho phép tính **join** để hợp nhất các khả năng và **meet** để kết hợp các ràng buộc. Trên nền lattice, phân tích tĩnh xây các **hàm chuyển đơn điệu**, giải phương trình luồng dữ liệu đến **điểm cố định**, và khi cần dùng **widening** để hội tụ. Đây là cách nhiều bộ phân tích suy luận về chương trình Java mà không phải chạy mọi đầu vào — đồng thời cũng là nguồn gốc các đánh đổi giữa **tính an toàn, độ chính xác và chi phí** mà người đọc cảnh báo cần hiểu.
