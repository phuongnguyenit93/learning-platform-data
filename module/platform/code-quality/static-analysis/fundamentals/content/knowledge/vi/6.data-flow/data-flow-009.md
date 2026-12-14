# Thông tin có thể đúng (may) và chắc chắn đúng (must)

Một công cụ phân tích tĩnh Java thường phải trả lời hai câu hỏi rất khác nhau: **“Có đường đi nào khiến biến có giá trị null?”** và **“Trên mọi đường đi đến đây, biến đã được kiểm tra khác null chưa?”**. Câu đầu là câu hỏi **may** (có thể đúng); câu sau là câu hỏi **must** (chắc chắn đúng). Phân biệt chúng là nền tảng để suy luận luồng dữ liệu, cảnh báo lỗi, phân tích bảo mật và đánh giá false positive.

Bài thuộc chương **Luồng dữ liệu** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Kiến thức may/must được dùng xuyên suốt phân tích mã nguồn và bytecode, từ control-flow graph (CFG), các phương trình dữ liệu, đến diễn giải trừu tượng, quy tắc nullness/taint và tích hợp bộ phân tích vào IDE, build, CI.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phát biểu chính xác ý nghĩa của **may** và **must** theo tập đường đi thực thi đến một điểm chương trình.
2. Phân biệt phép hợp **union** ở điểm hợp nhất của bài toán may với phép giao **intersection** của bài toán must trong mô hình tập fact cổ điển.
3. Tính tay một ví dụ **reaching definitions** (may), **available expressions** hoặc **definite assignment** (must).
4. Đọc các phương trình `IN`/`OUT`, `GEN`/`KILL`, hiểu vai trò của nhánh, vòng lặp và cạnh ngoại lệ.
5. Sử dụng may/must để giải thích cảnh báo null, taint, resource leak và những giới hạn của static analyzer Java.

## 1. May và must trả lời những câu hỏi khác nhau

Giả sử tại điểm `P` có một tập những đường thực thi **khả thi**, đã chạy tới `P`:

\[
\operatorname{Paths}(P) = \{\pi_1, \pi_2, \ldots\}.
\]

Với một mệnh đề `F` về trạng thái chương trình tại `P`:

- **May(F, P):** tồn tại **ít nhất một** đường đi `π` đến `P` mà `F` đúng.
- **Must(F, P):** trên **mọi** đường đi đến `P`, `F` đều đúng.

Viết ngắn gọn:

\[
\operatorname{May}(F,P) \iff \exists\pi\in\operatorname{Paths}(P):F(\pi)
\]

\[
\operatorname{Must}(F,P) \iff \forall\pi\in\operatorname{Paths}(P):F(\pi)
\]

Ở đây, “mọi đường đi” chỉ xét các đường **khả thi và có thể đến được P**. Nếu chương trình ném ngoại lệ hoặc trả về trước `P`, đường đó không đóng góp trạng thái tại `P`. Với điểm không thể đến được, bộ phân tích thường xử lý **unreachable** riêng, thay vì diễn giải một kết luận must rỗng là bằng chứng hữu ích về hành vi chạy.

### 1.1. Ví dụ đời thường của các lượng từ

Nếu một tính chất đúng trên 1 trong 10 đường đi tới `P`, nó là **may** nhưng không phải **must**. Nếu đúng trên cả 10 đường đi, nó là **must** và, khi `P` thực sự đạt tới được, đương nhiên cũng là **may**. Hai tính chất đối lập có thể đều là may: “giá trị có thể null” và “giá trị có thể khác null” có thể cùng đúng vì chúng xảy ra trên những đường khác nhau.

| Kết luận ở một điểm có thể đạt tới | Ý nghĩa | Điều **không** suy ra được |
|---|---|---|
| `MAY_NULL(x)` | Có ít nhất một đường đi khiến `x == null` | Không có nghĩa `x` luôn null |
| `MUST_NON_NULL(x)` | Mọi đường đi đến đây đều có `x != null` | Không có nghĩa không thể có ngoại lệ khác |
| `MAY_TAINTED(v)` | Có ít nhất một đường đi mà `v` mang dữ liệu chưa tin cậy | Không có nghĩa exploit chắc chắn xảy ra |
| `MUST_INITIALIZED(v)` | Mọi đường đi đến đây đã gán giá trị hợp lệ theo quy tắc đang xét | Không có nghĩa giá trị mới được gán trên một đường cụ thể |
| `MAY_REACH(d,P)` | Định nghĩa `d` có thể là lần ghi gần nhất cho biến tại `P` | Không có nghĩa mọi đường đi qua `d` |

**Lưu ý về độ chính xác:** trong toán học, may/must nói về đường đi thật. Công cụ tĩnh không nhất thiết biết được tập đường đi thật, nên kết quả máy báo còn phải được hiểu theo **mô hình xấp xỉ** của công cụ (mục 7).

## 2. Ví dụ Java xuyên suốt: một biến, nhiều đường đi

Xét phương thức hợp lệ trong Java:

```java
class Selection {
    static int lengthOrZero(String supplied, boolean useFallback) {
        String selected = supplied;     // d0: định nghĩa thứ nhất

        if (useFallback) {
            selected = "fallback";    // d1: định nghĩa thứ hai
        }

        if (selected == null) {
            return 0;
        }

        return selected.length();       // P: sử dụng selected
    }
}
```

Sơ đồ CFG rút gọn, ký hiệu `J` là điểm hợp nhất ngay trước `selected == null`:

```text
       [d0: selected = supplied]
                  |
          [useFallback?]
             /        \
           true      false
            |           |
 [d1: selected="fallback"] |
            |           |
            +-----+-----+
                  |
                  J
                  |
          [selected == null?]
             /        \
           true      false
            |           |
        [return 0]  [P: selected.length()]
```

Ngay tại `J`:

- `selected` **có thể null**: khi `useFallback == false` và `supplied == null`.
- `selected` **có thể khác null**: khi `useFallback == true`, hoặc khi `supplied` khác null.
- `selected` **chắc chắn đã được gán**: phép gán `d0` chạy trước nhánh và `d1` có thể ghi đè; mọi đường đến `J` đều có một giá trị cho biến.
- Không thể khẳng định **một định nghĩa cụ thể** (`d0` hoặc `d1`) là lần ghi gần nhất trên mọi đường đến `J`.

Ngay tại lời gọi `selected.length()` ở `P`, cạnh `selected == null` dẫn đến `return 0` đã loại bỏ đường null. Do đó **`MUST_NON_NULL(selected, P)` là đúng** với local `selected` (không bị ghi lại giữa phép kiểm tra và `P`). Cảnh báo null ở `P` do chỉ nhìn thấy kiểu `String` nullable mà bỏ qua CFG có thể là false positive.

| Đường đi qua nhánh đầu | Giá trị `supplied` | Lần ghi gần nhất tại `J` | Trạng thái tại `J` | Có đến `P` không? |
|---|---|---|---|---|
| `useFallback = false` | `null` | `d0` | `null` | Không; trả `0` |
| `useFallback = false` | `"abc"` | `d0` | Khác null | Có |
| `useFallback = true` | `null` | `d1` | `"fallback"` | Có |
| `useFallback = true` | `"abc"` | `d1` | `"fallback"` | Có |

Trường hợp này thể hiện khác biệt quan trọng: **“biến chắc chắn có giá trị” không đồng nghĩa “giá trị chắc chắn khác null”**, và **“hai định nghĩa có thể đến đây” không có nghĩa cả hai cùng là lần ghi cuối trên một đường**.

## 3. Gặp nhau ở CFG: union cho may, intersection cho must

Trong bài toán luồng dữ liệu dạng tập fact (*bitvector framework*) cổ điển, ký hiệu `Facts(π)` là tập fact đúng dọc theo một đường đi `π` đến điểm hợp nhất. Khi không cần phân biệt từng đường nữa, công cụ kết hợp chúng:

**May facts** giữ tất cả fact xuất hiện trên **ít nhất một** đường:

\[
\operatorname{MAY}_{J}=\bigcup_{\pi\to J}\operatorname{Facts}(\pi).
\]

**Must facts** chỉ giữ những fact đúng trên **mọi** đường:

\[
\operatorname{MUST}_{J}=\bigcap_{\pi\to J}\operatorname{Facts}(\pi).
\]

Ví dụ trực giác với hai nhánh đến `J`:

```text
                      [branch]
                      /      \
               path A        path B
             {f1, f2}      {f2, f3}
                      \      /
                          J

MAY(J)  = {f1, f2, f3}    // Union
MUST(J) = {f2}            // Intersection
```

`f2` là fact được bảo đảm trên cả hai nhánh; `f1` và `f3` chỉ xuất hiện trên một số nhánh. Phép toán hợp/giao ở đây áp dụng cho **những tập fact được định nghĩa cụ thể**. Với miền trừu tượng như khoảng số, hằng số, taint trên heap, quan hệ giữa các biến hoặc kiểu, phép hợp nhất có thể được biểu diễn bằng phép `join/meet` trừu tượng khác. **Đừng suy ra mọi thuật toán may luôn có một lệnh `union` trên các tập bất kỳ**; hãy xem định nghĩa miền dữ liệu và hướng xấp xỉ.

### 3.1. Khác biệt giữa “đúng chắc chắn” và “có thể tồn tại”

Hãy đặt `f1 = d0 là định nghĩa cuối` và `f3 = d1 là định nghĩa cuối` trong ví dụ `Selection`. Ở `J`, cả `f1` và `f3` đều thuộc tập **may-reaching definitions**, nhưng không fact nào thuộc tập **must-reaching definitions** xét riêng từng định nghĩa cuối. Trong khi đó, fact tổng quát `selected đã được gán ít nhất một lần` là một tính chất **must**.

Lý do là các bài toán **có tập fact khác nhau**: “định nghĩa nào có thể đến?” và “biến có chắc chắn được khởi tạo?” không phải hai cách diễn đạt cùng một truy vấn.

## 4. Bài toán may điển hình: Reaching Definitions

Một **definition** là thao tác tạo giá trị mới cho biến, chẳng hạn `selected = supplied` hoặc `selected = "fallback"`. Định nghĩa `d` được gọi là *reaching* tại điểm `P` nếu có **ít nhất một** đường đi từ `d` đến `P` mà không có phép gán khác cho cùng biến chặn lại.

Do đó reaching definitions truyền thống là **phân tích may, hướng tiến** (*forward may analysis*):

- **Forward:** dữ liệu chảy theo hướng thực thi từ lệnh định nghĩa đến điểm sử dụng.
- **May:** giữ mọi định nghĩa có khả năng đi đến nơi sử dụng trên bất kỳ đường nào.

Với mỗi basic block `B`, định nghĩa:

- `IN[B]`: các định nghĩa có thể đến đầu block.
- `OUT[B]`: các định nghĩa có thể đến cuối block.
- `GEN[B]`: các định nghĩa được tạo và còn hiệu lực tại cuối block.
- `KILL[B]`: các định nghĩa cho cùng biến bị phép ghi trong block loại bỏ.
- `pred(B)`: các block tiền nhiệm của `B` trong CFG.

Hệ phương trình bitvector phổ biến:

\[
IN[B]=\bigcup_{P\in pred(B)}OUT[P]
\]

\[
OUT[B]=GEN[B]\cup(IN[B]\setminus KILL[B]).
\]

Giá trị biên (*boundary value*) tại đầu chương trình còn tùy cách mô hình hóa tham số và trạng thái ban đầu. Có thể dùng những **định nghĩa giả ở entry** cho tham số hoặc field, hoặc tập rỗng nếu chỉ theo dõi phép gán trong phạm vi được chọn.

### 4.1. Tính tay cho ví dụ `Selection`

Giả sử theo dõi riêng `selected`, `d0` là phép gán đầu tiên, `d1` là phép gán trong `if`:

| Vị trí | Tập reaching definitions (may) của `selected` |
|---|---|
| Sau `d0` | `{d0}` |
| Sau `d1` ở nhánh true | `{d1}` vì `d1` **kill** `d0` |
| Cuối nhánh false | `{d0}` vì không có phép ghi mới |
| Điểm hợp nhất `J` | `{d0, d1}` vì hợp hai tập từ tiền nhiệm |

Tập `{d0, d1}` không bảo đảm bất kỳ định nghĩa nào chạy trên **tất cả** đường đi. Nó chỉ nói **mỗi định nghĩa có thể là nguồn giá trị** ở `J` tùy nhánh. Điều này hữu ích khi tìm use-def chain, khả năng ảnh hưởng của đầu vào, giá trị không mong đợi và những đường taint có thể xảy ra.

### 4.2. May còn có thể là bài toán hướng ngược

**Live-variable analysis** thường là *backward may analysis*. Biến `v` **live** tại điểm `P` nếu tồn tại một đường đi từ `P` tới một lần **đọc `v` trước khi bị ghi đè**. Nó giúp tối ưu hóa hoặc phát hiện một số dead store.

Ký hiệu `USE[B]` là biến được đọc trước bất kỳ phép định nghĩa nào trong block, `DEF[B]` là biến được định nghĩa tại block, `succ(B)` là các hậu nhiệm. Phương trình đơn giản:

\[
OUT[B]=\bigcup_{S\in succ(B)}IN[S]
\]

\[
IN[B]=USE[B]\cup(OUT[B]\setminus DEF[B]).
\]

Ở đây **may không đồng nghĩa phân tích tiến**. Hướng luồng (forward/backward) và lượng từ (may/must) là **hai trục độc lập**.

## 5. Bài toán must điển hình: Available Expressions

Một biểu thức thuần như `a + b` được xem là **available** trước một điểm `P` nếu **trên mọi đường đi** tới `P`, biểu thức đã được tính trước đó và các toán hạng liên quan **không bị thay đổi** từ lần tính ấy. Khi điều kiện phù hợp, compiler có thể tận dụng kết quả cũ cho common-subexpression elimination.

```java
static int calculate(int a, int b, boolean increment) {
    int first = a + b; // e0: biểu thức a + b đã được tính

    if (increment) {
        a++;           // Có thể làm mất tính available của a + b
    }

    int second = a + b; // Q
    return first + second;
}
```

Tại `Q`:

- Nếu `increment == false`, `a` và `b` không đổi, nên kết quả `a + b` trước đó **có thể tái sử dụng**.
- Nếu `increment == true`, `a` đã thay đổi trước `Q`; kết quả cũ của `a + b` **không còn đại diện cho giá trị mới**.
- Vậy biểu thức `a + b` **may available** nhưng **không must available** ở `Q`.

Đây là lý do một phép tối ưu chỉ dựa vào “đã nhìn thấy biểu thức ở nhánh nào đó” là không an toàn. Để thay `a + b` tại `Q` bằng kết quả `first` trên **mọi** đường, cần bằng chứng **must** rằng toán hạng có cùng giá trị ở tất cả đường đi liên quan.

### 5.1. Phương trình must cho tập biểu thức

Với tập các biểu thức thuần được chọn làm miền `E`:

\[
IN[B]=\bigcap_{P\in pred(B)}OUT[P]
\]

\[
OUT[B]=GEN[B]\cup(IN[B]\setminus KILL[B]).
\]

Ở đây `GEN[B]` là các biểu thức được tính trong block và vẫn available tại cuối block; `KILL[B]` gồm những biểu thức mất hiệu lực do biến liên quan bị ghi. Để giải bài toán **must** dạng tập, cách khởi tạo thường dùng là `IN[entry] = ∅`, những block khác bắt đầu bằng **tập vũ trụ E** (top của phép giao), rồi lặp đến điểm cố định. Chỉ nên lấy giao trên những tiền nhiệm **có thể đạt tới**, với quy ước xử lý riêng cho block unreachable.

**Điều kiện áp dụng:** ví dụ `a + b` với số nguyên đơn giản tránh vấn đề alias và tác dụng phụ; với lời gọi phương thức, phép đọc field, mảng hoặc biểu thức có thể ném ngoại lệ, tính available không chỉ dựa vào chuỗi cú pháp. Analyzer cần biết phép tính có thuần khiết, trạng thái heap có đổi, đường đi ngoại lệ và alias có ảnh hưởng hay không.

### 5.2. Must trong kiểm tra gán biến

**Definite assignment** của Java là ví dụ trực giác khác: một biến cục bộ phải được **chắc chắn gán** trước khi đọc theo quy tắc ngôn ngữ. Đoạn sau hợp lệ:

```java
static int decide(boolean flag) {
    int score;
    if (flag) {
        score = 10;
    } else {
        score = 20;
    }
    return score; // Trên mọi đường đến đây, score đã được gán.
}
```

Nếu xóa nhánh `else` nhưng vẫn `return score`, trình biên dịch Java sẽ báo lỗi biến cục bộ **có thể chưa được khởi tạo**. Lưu ý quy tắc definite assignment trong ngôn ngữ có nhiều trường hợp chi tiết (điều kiện Boolean, `final`, vòng lặp, pattern variable); không thể thay thế toàn bộ thuật toán compiler bằng phép giao thô một cách tùy tiện.

## 6. Bảng so sánh các bài toán luồng dữ liệu

| Bài toán | May/Must | Hướng | Câu hỏi chính |
|---|---|---|---|
| Reaching definitions | **May** | Forward | Định nghĩa nào **có thể** đến điểm sử dụng? |
| Live variables | **May** | Backward | Có đường đi nào sẽ **đọc** biến trước khi ghi đè? |
| Available expressions | **Must** | Forward | Biểu thức đã được tính và chưa mất hiệu lực trên **mọi** đường? |
| Very busy expressions (*anticipable*) | **Must** | Backward | Biểu thức chắc chắn sẽ được tính trước khi toán hạng bị thay đổi hoặc chương trình kết thúc theo mô hình? |
| Definite assignment | **Must** | Forward | Biến chắc chắn đã được gán trước lần đọc? |
| Possible null dereference | Thường dựa trên **may-null** | Thường forward | Có đường khả thi nào tới dereference với receiver null? |
| Potential taint at sink | Thường dựa trên **may-tainted** | Thường forward | Có đường dữ liệu chưa tin cậy nào tới sink? |
| Must non-null tại một lệnh | **Must** | Thường forward | Mọi trạng thái đến lệnh đều có receiver khác null? |

Một framework có thể kết hợp nhiều kỹ thuật: ví dụ nullness analysis dùng miền trạng thái `{NULL, NON_NULL, MAYBE_NULL}` và thu hẹp theo nhánh, thay vì trực tiếp lưu tập các fact dạng chuỗi. Cần xác định **tính chất đang được hỏi** trước khi gán nhãn một công cụ là may hoặc must.

## 7. Xấp xỉ tĩnh: soundness, precision và false positive

Static analyzer thường không thể duyệt mọi đầu vào và mọi đường thực thi của chương trình thực tế. Các thuật toán vì vậy tính **xấp xỉ** theo mục tiêu của mình.

Trong diễn giải phổ biến về tập hành vi:

- Với **may analysis**, muốn không bỏ sót hành vi có thể xảy ra, analyzer thường giữ một **tập bao trên** (*over-approximation*): chứa toàn bộ khả năng thật và có thể chứa khả năng không thể xảy ra.
- Với **must analysis**, muốn chỉ khẳng định những gì thực sự được bảo đảm, analyzer thường giữ một **tập chứng minh được** (*under-approximation* của các fact chắc chắn): có thể bỏ qua fact vốn đúng nhưng chưa chứng minh được.

Ví dụ, một công cụ không biết điều kiện hai nhánh có ràng buộc với nhau có thể giữ đường null giả và cảnh báo `Possible NPE`, dù đường đó không khả thi. Đây là một loại **false positive** do phân tích may quá bảo thủ. Ngược lại, một công cụ không thể chứng minh mọi đường đều an toàn có thể không đưa ra kết luận `MUST_NON_NULL`, dù chương trình thực tế bảo đảm điều đó; kết quả là **unknown**, không phải bằng chứng lỗi chắc chắn.

### 7.1. Cảnh báo “có thể lỗi” khác “chắc chắn lỗi”

Giả sử tại câu `s.length()`:

| Trạng thái analyzer | Kết luận phù hợp |
|---|---|
| Chứng minh `MUST_NON_NULL(s)` | Có thể loại cảnh báo NPE do receiver null tại lời gọi này, trong phạm vi mô hình |
| Chứng minh `MUST_NULL(s)` và lời gọi đạt tới được | Dereference sẽ ném NPE trên mọi đường đi bình thường đến lệnh, giả sử trạng thái không bị can thiệp |
| Chỉ biết `MAY_NULL(s)` | Có **nguy cơ** NPE; cần xem đường chứng cứ và điều kiện khả thi |
| Chưa đủ thông tin để biết nullness | Báo unknown hoặc cảnh báo bảo thủ theo chính sách rule; không được tự suy ra an toàn |

**“May be a bug” không đồng nghĩa “must be a bug”.** Đồng thời, không có cảnh báo **không mặc nhiên chứng minh** mã an toàn: một số công cụ cố ý đánh đổi độ bao phủ để giảm nhiễu, hoặc không mô hình đầy đủ reflection, native calls, dependency và concurrency.

### 7.2. Độ chính xác phụ thuộc ngữ cảnh

Các trục thường gặp:

- **Flow-sensitive:** phân biệt trạng thái trước và sau mỗi phép gán. Phân tích flow-insensitive có thể gộp các trạng thái ở nhiều điểm và mất chứng cứ must.
- **Path-sensitive:** ghi nhận điều kiện nhánh, nhờ đó loại đường đi không khả thi và chứng minh guard hiệu quả hơn.
- **Context-sensitive:** phân biệt cùng phương thức được gọi từ những ngữ cảnh khác nhau; thiếu nó có thể gộp các đầu vào không tương thích.
- **Alias/heap-sensitive:** phân biệt nhiều tham chiếu cùng trỏ một đối tượng, field bị cập nhật và lời gọi sửa trạng thái.

May/must chỉ mô tả **loại kết luận**; chúng không tự bảo đảm phân tích hiểu được các quan hệ trên.

## 8. Vòng lặp và điểm cố định

CFG của vòng lặp có cạnh quay lại block trước. Trạng thái đầu vòng phụ thuộc vào kết quả các lần lặp trước đó, nên phân tích luồng dữ liệu thường giải một hệ phương trình đến **điểm cố định** (*fixpoint*) bằng thuật toán *worklist*.

```java
static void loopExample(int iterations) {
    String last = null;
    int count = 0;

    while (count < iterations) {
        last = "processed";
        count++;
    }

    if (last != null) {
        System.out.println(last.length());
    }
}
```

Về ý nghĩa: nếu `iterations <= 0`, vòng lặp chạy **0 lần** và `last` vẫn null; nếu `iterations > 0`, vòng lặp chạy ít nhất một lần rồi thoát bình thường với `last = "processed"`. Do đó khi chưa biết giá trị `iterations`, tại điểm sau vòng lặp có cả `MAY_NULL(last)` và `MAY_NON_NULL(last)`. Không thể chứng minh `MUST_NON_NULL(last)` nếu không có thêm ràng buộc rằng số lượt chạy luôn dương. Nhưng sau guard `last != null`, tại `last.length()` có thể kết luận `MUST_NON_NULL(last)` trong mô hình đơn luồng này.

### 8.1. Vì sao phải lặp?

Với may-reaching definitions, mỗi vòng có thể bổ sung những định nghĩa được tạo ở lần lặp trước. Phép hợp ngày càng giữ nhiều khả năng cho đến khi không có fact mới. Với must-available expressions, phép giao có thể loại dần những biểu thức bị kill trên một đường đi qua vòng. Trên miền hữu hạn và các phép truyền **đơn điệu** (*monotone*), cách khởi tạo biên và lịch cập nhật phù hợp giúp thuật toán đi tới điểm cố định.

Một bộ giải đơn giản về nguyên lý:

```text
Khởi tạo IN/OUT cho từng block theo loại may/must và boundary.
Đưa các block cần xử lý vào worklist.

while worklist không rỗng:
    lấy block B
    newIN = merge(OUT của các tiền nhiệm tới được)
    newOUT = transfer(B, newIN)
    if IN[B] hoặc OUT[B] thay đổi:
        cập nhật IN[B], OUT[B]
        đưa các block hậu nhiệm liên quan vào worklist
```

Đây là bộ giải **forward** minh họa. Với phân tích backward, đổi hướng truyền và sử dụng hậu nhiệm khi tính `OUT`. Với miền vô hạn như khoảng số nguyên trừu tượng, thuật toán có thể cần **widening** để hội tụ. `merge` phải theo luật của bài toán cụ thể; không được cứng nhắc dùng union cho mọi phân tích.

## 9. Ngoại lệ, side effect và trạng thái heap

Thông tin may/must chỉ đáng tin nếu CFG chứa **các cạnh thực thi quan trọng**. Java có thể rẽ nhánh vì `return`, `break`, `continue`, `throw`, `catch`, `finally`, lời gọi ném exception và thao tác ngầm như dereference null, unboxing hoặc truy cập mảng.

```java
static int attempts;

static void handle(String input) {
    try {
        attempts++;
        String normalized = input.trim();
        persist(normalized);
    } catch (NullPointerException ex) {
        report(attempts);
    }
}
```

`persist` và `report` là những API minh họa. Nếu `input == null` và `attempts++` hoàn tất bình thường, đường ngoại lệ từ `trim()` đi vào `catch` với `attempts` **đã tăng**. Một analyzer chỉ nối các block theo lệnh tiếp theo trên đường bình thường có thể suy luận sai về may/must của trạng thái trong handler.

Các lời gọi chưa biết thân, field, collection và object trên heap còn làm bài toán khó hơn:

- Hai reference khác tên có thể **alias** cùng đối tượng; một lời gọi có thể đổi field được đọc ở nơi khác.
- Đối với field chia sẻ giữa các thread, chứng minh `MUST_NON_NULL(field)` từ một lần kiểm tra riêng lẻ có thể không đủ nếu field bị luồng khác sửa mà thiếu bảo đảm theo Java Memory Model.
- Một đường đi vừa ghi dữ liệu vừa ném ngoại lệ khiến **tác dụng phụ trước khi ném vẫn tồn tại**; phân tích may/must về resource hoặc taint phải xét đường đó.

Vì vậy, các kết luận ở ví dụ local đơn giản không được tự động áp dụng cho getter gọi hai lần, field có alias hoặc code có concurrency.

## 10. May/must trong cảnh báo bảo mật và phân tích Java

### 10.1. Taint là một bài toán may phổ biến

Xét luồng dữ liệu chưa tin cậy được mô phỏng:

```java
static void process(String requestParam, boolean useFixedValue) {
    String value = requestParam;     // Nguồn chưa tin cậy

    if (useFixedValue) {
        value = "fixed";           // Nhánh dùng dữ liệu hằng
    }

    riskySink(value);               // Sink minh họa
}
```

Ở `riskySink`, `value` **may-tainted** vì tồn tại đường `useFixedValue == false` truyền nguyên giá trị từ request. Nếu `useFixedValue == true`, `value` lấy từ hằng. Chỉ cần **một đường dữ liệu chưa được xử lý** đến sink đã đủ để một rule phân tích bảo mật theo hướng may cân nhắc cảnh báo. Tuy nhiên, cảnh báo thực tế phải xét hợp đồng sink và ngữ cảnh: chẳng hạn dùng `PreparedStatement` với tham số đúng cách khác hẳn tự ghép SQL từ chuỗi.

Giả sử muốn chứng minh sink chỉ nhận dữ liệu đã làm sạch, một **must-property** hữu ích là “trên mọi đường tới sink, giá trị hiện tại thỏa chính sách xử lý tương ứng”. Điều đó cần mô hình đúng các nhánh, phép gán, sanitizer, exception và alias. **Tên hàm `sanitize()` không đủ làm bằng chứng** rằng dữ liệu chắc chắn an toàn cho mọi kiểu sink.

### 10.2. Resource leak thường liên quan đến cả may và must

```java
static void copy(java.io.InputStream stream, boolean close) throws java.io.IOException {
    try {
        stream.read();
    } finally {
        if (close) {
            stream.close();
        }
    }
}
```

Giả sử phương thức sở hữu trách nhiệm đóng `stream` và `stream` ban đầu khác null: khi `close == false`, có đường đi mà resource **không được đóng ở đây**, nên thuộc tính “may leak” cần được xem xét. Nhưng từ code này không thể khẳng định resource **must leak**, vì có đường `close == true` gọi `close()`; cũng không thể chắc chắn resource thực sự rò rỉ nếu bên ngoài còn quản lý nó. Với một hợp đồng yêu cầu **đóng trên mọi đường**, analyzer phải xem ngoại lệ, quyền sở hữu và khả năng `close()` thất bại. Dùng `try-with-resources` thường làm hợp đồng sở hữu và đường đóng rõ ràng hơn khi phương thức thực sự sở hữu tài nguyên.

### 10.3. Đưa nhận thức may/must vào công cụ

| Công cụ/nguồn thông tin | Điều quan tâm khi phân tích may/must |
|---|---|
| **AST và semantic model từ Java source** | Khai báo/biến nào được dùng, `if`/`&&`/`||` tạo nhánh gì, annotation hoặc hợp đồng nullness nào có sẵn |
| **Bytecode JVM (`.class`, `.jar`)** | Lệnh nhảy, local slot, lời gọi, đọc/ghi field và bảng exception handler; cần classpath để hiểu thư viện |
| **CFG/IR của analyzer** | Basic block, cạnh khả thi, def–use, alias, phép nối trạng thái và summary liên hàm |
| **IDE** | Cảnh báo tại lúc viết code, thông tin kiểu/khai báo, quick fix, cấu hình kiểm tra tức thời |
| **Build/CI** | Phân tích theo classpath, bytecode và rule set được chốt; so sánh cảnh báo và kiểm soát chất lượng theo pipeline |

Các công cụ Java như PMD, Error Prone hoặc SpotBugs không nhất thiết dùng **cùng** một miền trừu tượng hay triển khai cùng một bộ phương trình. Khi chọn và cấu hình công cụ, cần xem rule cụ thể hỗ trợ flow/path sensitivity, phân tích liên hàm, dependency và các trường hợp ngoại lệ ra sao. Đừng suy luận “quét bytecode” đồng nghĩa “phân tích must chính xác” hoặc “quét source” đồng nghĩa “chỉ tìm theo tên biến”.

## 11. Cách đọc một cảnh báo và phân biệt false positive

Khi gặp cảnh báo “Possible null dereference”, “Potentially tainted input”, “Variable might not have been initialized” hoặc “Resource may not be closed”, hãy kiểm tra theo thứ tự:

1. **Fact đang xét là gì?** “Có thể null” (may) hay “đã chắc chắn non-null” (must)? Công cụ đang báo nguy cơ hay một vi phạm được chứng minh?
2. **Điểm chương trình nào?** Xác định source line, instruction hoặc IR node tại đó fact được dùng; không trộn fact ở hai vị trí khác nhau.
3. **Đường đi nào đưa fact đến đây?** Lần theo true/false, short-circuit, return, vòng lặp và cạnh exception. Cảnh báo may chỉ cần một đường đi **khả thi**, nhưng analyzer có thể xấp xỉ cả đường không khả thi.
4. **Điều gì kill hoặc refine fact?** Phép ghi đè, null check, sanitizer, khởi tạo resource, close, assertion hoặc lời gọi có summary nào thay đổi trạng thái?
5. **Có thiếu mô hình không?** Classpath, method body, reflection, framework annotations, generated code, alias, thread/interprocedural effects và khác biệt JDK/ruleset giữa IDE/CI.
6. **Kết luận bằng chứng:** nếu đường lỗi thực sự khả thi, sửa nguyên nhân; nếu đường analyzer đưa ra bất khả thi theo hợp đồng đã bảo đảm, ghi lại chứng cứ rồi cân nhắc cải thiện annotation/config hoặc suppress có lý do.

Lưu ý hai sai lầm đối lập: **bỏ qua warning vì “chỉ là may”** là nguy hiểm khi một đường có thể bị khai thác; **coi warning may như chứng minh lỗi luôn xảy ra** cũng sai và dẫn đến ưu tiên sửa không hợp lý. Tên rule, mức tin cậy và chứng cứ path trace quan trọng hơn nhãn may/must đứng riêng.

## 12. Bài tập tự kiểm tra

### Bài 1 — May-reaching definitions

```java
static int choose(int x, boolean flag) {
    int y = x;  // d1
    if (flag) {
        y = 7;  // d2
    }
    return y;   // Q
}
```

Tại `Q`, tập may-reaching definitions của `y` là gì? Có một định nghĩa riêng lẻ nào chắc chắn là định nghĩa cuối trên mọi đường không?

### Bài 2 — May-null và must-non-null

```java
static int length(String s, boolean useDefault) {
    String v = s;
    if (useDefault) v = "ok";
    if (v == null) return -1;
    return v.length();
}
```

`v` có thể null ngay trước câu `if (v == null)` không? `v` có chắc chắn khác null tại `return v.length()` không? Giải thích bằng đường đi.

### Bài 3 — Must-available expression

```java
int cached = a + b;
if (flag) b++;
int value = a + b;
```

Ở dòng tính `value`, `a + b` có available trên mọi đường không? Điều kiện nào khiến có thể dùng lại `cached` một cách đúng đắn?

### Bài 4 — Hướng và lượng từ

Reaching definitions và live variables có cùng loại may nhưng khác hướng phân tích nào? Viết định nghĩa ngắn cho live variable tại điểm `P`.

### Bài 5 — Taint và false positive

Một analyzer báo `MAY_TAINTED` tại sink vì thấy hai nhánh hợp nhất. Bạn kiểm tra thấy đường chưa làm sạch chỉ xảy ra khi hai điều kiện mâu thuẫn nhau, nên đường đó không khả thi. Đây là vấn đề gì? Vì sao không được vội coi mọi cảnh báo may là false positive?

### Gợi ý đáp án

- **Bài 1:** `{d1, d2}`; `d1` là lần ghi cuối nếu `flag == false`, `d2` nếu `flag == true`. Không có một định nghĩa riêng lẻ must-reach với nghĩa “lần ghi cuối trên mọi đường”.
- **Bài 2:** Có; khi `s == null` và `useDefault == false`. Tại lời gọi `length()`, nhánh null đã `return -1`, nên `v` phải non-null.
- **Bài 3:** Không; nhánh `flag == true` thay đổi `b`, làm kết quả cũ hết hiệu lực. Chỉ tái sử dụng `cached` nếu chứng minh `a`, `b` không đổi trên mọi đường tới phép tính mới (hoặc áp dụng tối ưu có phân nhánh phù hợp).
- **Bài 4:** Reaching definitions là *forward may*, live variables là *backward may*; biến live tại `P` nếu có đường đi từ `P` đến một lần đọc trước khi biến bị gán lại.
- **Bài 5:** Nếu xác minh được đường lỗi bất khả thi, cảnh báo có thể là false positive do xấp xỉ bảo thủ hoặc thiếu path sensitivity. Nhưng nhiều nguy cơ thực tế chỉ xảy ra trên một đường hiếm gặp; nhãn may tự nó không chứng minh cảnh báo sai.

**Ghi nhớ:** **may = tồn tại đường đi**, **must = mọi đường đi**. Ở các bài toán tập fact cổ điển, may thường dùng **union**, must thường dùng **intersection** tại điểm hợp nhất; hướng tiến/ngược lại là vấn đề độc lập. Phân tích tĩnh Java cần vận dụng các khái niệm ấy trên CFG/IR có xét nhánh, ngoại lệ, tác dụng phụ và trạng thái đối tượng. Đọc chính xác lượng từ của cảnh báo giúp phân biệt lỗi có thể xảy ra với sự an toàn đã được chứng minh, từ đó xử lý false positive đúng cách.
