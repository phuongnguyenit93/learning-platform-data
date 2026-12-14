# Kiểm tra đường đi khả thi bằng bộ giải ràng buộc

Một đồ thị luồng điều khiển (*Control-Flow Graph*, **CFG**) cho thấy những đường chuyển điều khiển có thể xuất hiện trong chương trình. Tuy nhiên, **có cạnh trên CFG không có nghĩa mọi chuỗi cạnh đều thực thi được với một bộ dữ liệu đầu vào**. Hai nhánh có thể đòi hỏi những điều kiện mâu thuẫn, như cùng một số vừa lớn hơn `10` vừa nhỏ hơn `5`. Nếu công cụ phân tích tĩnh coi chuỗi cạnh đó là đường chạy thật, nó có thể phát cảnh báo **false positive**.

**Thực thi ký hiệu** (*symbolic execution*) giải quyết một phần vấn đề bằng cách dùng biểu thức ký hiệu thay cho những giá trị đầu vào chưa biết, tích lũy các điều kiện nhánh thành **điều kiện đường đi** (*path condition*) và hỏi **bộ giải ràng buộc** (*constraint solver*, thường là SMT solver) xem có tồn tại đầu vào thỏa tất cả điều kiện hay không.

Bài học thuộc chương **Thực thi ký hiệu** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Khả năng xác định đường đi khả thi hỗ trợ các luật phát hiện chia cho `0`, truy cập sai giới hạn, dereference `null` và một số đường dữ liệu nguy hiểm. Nó cũng giúp hiểu vì sao công cụ phân tích Java trên mã nguồn hoặc bytecode có thể đưa ra nhân chứng lỗi, bỏ qua cảnh báo giả hoặc gặp giới hạn khi chạy trong IDE, build và CI.

## 1. Đường đi trên CFG khác đường thực thi khả thi

Xét chương trình Java:

~~~java
static int inspect(int x) {
    if (x > 10) {
        if (x < 5) {
            return 100 / (x - 3);
        }
    }
    return 0;
}
~~~

CFG của hai câu `if` có thể biểu diễn đường:

~~~mermaid
flowchart TD
    E([Entry]) --> D1{"x > 10?"}
    D1 -->|true| D2{"x < 5?"}
    D1 -->|false| R0["return 0"]
    D2 -->|true| R1["return 100 / (x - 3)"]
    D2 -->|false| R0
    R1 --> X([Exit])
    R0 --> X
~~~

Về mặt **kết nối đồ thị**, có đường `Entry → D1(true) → D2(true) → R1`. Nhưng muốn thực thi được đường này, `x` phải thỏa đồng thời:

~~~text
x > 10
x < 5
~~~

Không tồn tại số nguyên Java nào đáp ứng cả hai điều kiện. Đường ấy **không khả thi** (*infeasible path*). Nếu một phép kiểm tra chỉ dựa vào CFG và báo nguy cơ phép chia tại `R1` mà không xét điều kiện nhánh, báo cáo có thể gây hiểu lầm.

Ngược lại, một đường có thể tồn tại và thỏa ràng buộc nhưng chỉ xảy ra với đầu vào đặc biệt. Bộ giải giúp tìm đầu vào như vậy, thay vì phải đoán thủ công.

### Ba khái niệm cần phân biệt

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Đường trong CFG** | Có thể nối các nút bằng những cạnh đã dựng không? | `D1(true) → D2(true)` là chuỗi cạnh trong hình. |
| **Đường khả thi** | Có bộ đầu vào và trạng thái thực thi hợp lệ để đi đúng chuỗi cạnh không? | `x > 10 ∧ x < 5` không khả thi. |
| **Lỗi khả thi** | Có đường khả thi đi đến hành vi lỗi theo ngữ nghĩa Java không? | Cần cả đường đến phép chia và mẫu số bằng `0`. |

Điều kiện đường đi cung cấp bằng chứng cho câu hỏi thứ hai. Để trả lời câu thứ ba, công cụ còn phải mô hình hóa **điều kiện phát sinh lỗi**, chẳng hạn mẫu số bằng `0`, receiver bằng `null` hoặc chỉ số mảng nằm ngoài giới hạn.

## 2. Trạng thái ký hiệu và điều kiện đường đi

Một trạng thái thực thi ký hiệu đơn giản có thể viết là:

~~~text
State = (location, environment, pathCondition)
~~~

- **location**: nút hoặc lệnh hiện tại trong CFG/IR.
- **environment** (môi trường ký hiệu): ánh xạ biến chương trình sang biểu thức theo đầu vào ký hiệu.
- **pathCondition**, viết tắt **PC**: biểu thức logic gồm các ràng buộc phải đúng để đi đến vị trí hiện tại qua các nhánh đã chọn.

Giả sử đầu vào `x` chưa biết. Ta đặt ký hiệu `X` cho giá trị của `x` khi bắt đầu phương thức:

~~~text
Môi trường ban đầu:
    x ↦ X

PC ban đầu:
    true
~~~

Khi đi qua `if (x > 10)`:

- Chọn cạnh **true**: thêm `X > 10` vào PC.
- Chọn cạnh **false**: thêm `X <= 10` vào PC.

Nếu đã chọn cạnh true của điều kiện thứ nhất rồi chọn true của `if (x < 5)`, PC trở thành:

~~~text
PC = (X > 10) AND (X < 5)
~~~

**Bộ giải không chạy chương trình Java**. Nó kiểm tra công thức logic được xây dựng từ chương trình. Vì vậy tính đúng đắn của kết quả phụ thuộc việc công cụ đã mã hóa chính xác ý nghĩa lệnh và điều kiện Java.

### Trường hợp có phép gán

~~~java
static boolean check(int input) {
    int a = input + 2;
    if (a > 7) {
        return a == 10;
    }
    return false;
}
~~~

Với ký hiệu đầu vào `N`:

~~~text
input ↦ N
a     ↦ N + 2

Nhánh a > 7:
    PC = (N + 2 > 7)

Nhánh return a == 10 trả true:
    PC = (N + 2 > 7) AND (N + 2 == 10)
~~~

PC thứ hai **thỏa được** với `N = 8`. Dữ liệu `a` không cần là hằng số trong bộ phân tích; biểu thức `N + 2` mô tả mọi giá trị tương ứng.

Khi biến được gán lại, môi trường ký hiệu được cập nhật để các lần đọc sau sử dụng **biểu thức mới**. Với mô hình SSA (*Static Single Assignment*), các phép gán khác nhau có thể mang tên phiên bản `a_0`, `a_1`, v.v.; ý tưởng vẫn là theo dõi quan hệ giữa đầu vào và giá trị tại điểm đang xét.

## 3. Ví dụ đầy đủ: một đường không khả thi và một lỗi thật

Dùng phương thức:

~~~java
public final class PathDemo {
    public static int evaluate(int x) {
        if (x > 10) {
            if (x < 5) {
                return 100 / (x - 3);  // A: đường không khả thi
            }
        }

        if (x > 0) {
            int divisor = x - 2;
            if (divisor == 0) {
                return 100 / divisor;  // B: có thể chia cho 0
            }
        }

        return 0;
    }
}
~~~

Ta phân tích hai đích cảnh báo **A** và **B** độc lập.

### 3.1. Đường đến A

Muốn đến A, điều kiện ngoài `x > 10` và điều kiện trong `x < 5` đều phải đúng:

~~~text
PC_A = (X > 10) AND (X < 5)
~~~

Bộ giải báo `UNSAT`: không tồn tại đầu vào đáp ứng. Không có đường thực thi Java bình thường nào đi qua đúng hai nhánh đó đến A. Vì vậy, lỗi ở phép chia A **không thể phát sinh qua đoạn mã này**, bất kể có hay không một giá trị làm `x - 3 == 0`.

Điều này có ý nghĩa trực tiếp với công cụ phân tích tĩnh: nếu đã có chứng minh `UNSAT` phù hợp với ngữ nghĩa và giả định, công cụ có thể **loại bỏ nhánh không khả thi** khi tìm lỗi.

### 3.2. Đường đến B

Để tới B, chương trình phải đi tới phần sau khối `if` đầu tiên, sau đó chọn:

~~~text
x > 0
divisor = x - 2
divisor == 0
~~~

Vì khối A không khả thi, không có đường hoàn thành bình thường nào kết thúc phương thức trước điều kiện thứ hai. Ràng buộc quan trọng cho B là:

~~~text
PC_B = (X > 0) AND (X - 2 == 0)
~~~

Bộ giải báo `SAT` với một nghiệm:

~~~text
X = 2
~~~

Kiểm tra bằng suy luận theo mã Java:

1. `x = 2`: `x > 10` sai, bỏ qua khối `if` đầu.
2. `x > 0` đúng, đi vào khối thứ hai.
3. `divisor = 2 - 2 = 0`.
4. `divisor == 0` đúng.
5. `100 / divisor` là phép chia số nguyên cho `0` và ném `ArithmeticException`.

Đây là **đầu vào phản ví dụ** (*counterexample*) cụ thể cho thuộc tính “phương thức không chia cho `0`”. Công cụ có thể dùng `x = 2` làm dữ liệu để kiểm chứng hoặc xây dựng ca kiểm thử.

| Đích | Điều kiện đường đi chính | Kết quả bộ giải | Diễn giải |
| --- | --- | --- | --- |
| A | `X > 10 ∧ X < 5` | **UNSAT** | Không có đầu vào đi đến A bằng đường đã xét. |
| B | `X > 0 ∧ X - 2 = 0` | **SAT**, ví dụ `X = 2` | Có đầu vào đến B và gây chia cho `0`. |

> `SAT` là kết quả cho **công thức đã mã hóa**. Để xem đây là lỗi thực tế, cần đối chiếu nghiệm với ngữ nghĩa Java, điều kiện môi trường và những lời gọi hoặc trạng thái chương trình có liên quan. Ví dụ ở trên chỉ dùng số nguyên và nhánh đơn giản nên có thể xác minh trực tiếp.

## 4. Bộ giải SAT/SMT trả lời những gì?

Các bộ giải ràng buộc thường được nhắc đến trong thực thi ký hiệu:

- **SAT solver** giải bài toán công thức Boolean có thỏa được không.
- **SMT solver** (*Satisfiability Modulo Theories*) mở rộng kiểm tra thỏa được với những lý thuyết như số nguyên, bit-vector, mảng, số thực hoặc hàm không diễn giải, tùy bộ giải hỗ trợ.

Mã Java chứa kiểu `int`, `long`, phép cộng, so sánh, mảng và tham chiếu. Với những biểu thức đó, SMT thường tiện hơn vì không phải tự biểu diễn từng phép toán thành các biến Boolean ở cấp bài học.

### Ba trạng thái cần đọc đúng

| Phản hồi | Ý nghĩa đối với công thức đang hỏi | Hành động của công cụ/người đọc |
| --- | --- | --- |
| **SAT** | Tồn tại ít nhất một cách gán biến thỏa công thức | Lấy mô hình (*model*) nếu có, đối chiếu đường đi và tái hiện lỗi. |
| **UNSAT** | Không có cách gán nào thỏa công thức dưới lý thuyết và giả định đã mã hóa | Có thể loại đường tương ứng **trong phạm vi mô hình**. |
| **UNKNOWN** | Bộ giải không xác định được SAT hay UNSAT cho truy vấn này | Không được coi là bằng chứng đường không khả thi; cần thận trọng hoặc thử chiến lược khác. |

`UNKNOWN` có thể do giới hạn thời gian/tài nguyên, công thức quá phức tạp hoặc khả năng của bộ giải. Một số giao diện còn phân biệt **timeout**, lỗi truy vấn hoặc trường hợp solver trả lời không đầy đủ. Các trạng thái này không đồng nghĩa với `UNSAT`.

**Bộ giải trả SAT không có nghĩa mọi đường tương ứng đều có lỗi.** Nếu truy vấn chỉ hỏi PC của một nhánh, nó chỉ xác nhận nhánh có thể đi được. Muốn kết luận nguy cơ ở một lệnh, phải thêm **điều kiện lỗi** và mô hình hóa hành vi lệnh đó.

## 5. Ví dụ SMT-LIB cho điều kiện trên Java int

Đối với Java `int`, số nguyên là **32-bit có dấu** và các phép toán cộng/trừ/nhân có quy tắc tràn theo 32 bit. Một cách mã hóa thích hợp là dùng **bit-vector 32-bit**, không mặc định dùng số nguyên toán học vô hạn.

Đoạn SMT-LIB minh họa truy vấn B (`x > 0` và `x - 2 == 0`):

~~~smt
(set-logic QF_BV)
(declare-fun x () (_ BitVec 32))
(assert (bvsgt x #x00000000))
(assert (= (bvsub x #x00000002) #x00000000))
(check-sat)
(get-model)
~~~

- `(_ BitVec 32)` biểu diễn vector 32 bit.
- `bvsgt` là so sánh **lớn hơn có dấu**.
- `bvsub` là phép trừ trên vector bit.
- `#x00000002` là hằng bit-vector 32 bit có giá trị `2`.

Một mô hình thỏa là `x = #x00000002` (tương ứng `2`). Trong SMT-LIB, `get-model` chỉ có ý nghĩa khi bộ giải đã đưa ra trạng thái hỗ trợ lấy mô hình; ví dụ trên minh họa truy vấn, **không phải kết quả đã chạy qua solver trong bài học**.

Đường A có thể mã hóa:

~~~smt
(set-logic QF_BV)
(declare-fun x () (_ BitVec 32))
(assert (bvsgt x #x0000000a))
(assert (bvslt x #x00000005))
(check-sat)
~~~

Đây là công thức vô nghiệm vì `x` không thể đồng thời lớn hơn `10` và nhỏ hơn `5` theo so sánh có dấu.

### Vì sao phải quan tâm chính xác đến kiểu Java?

~~~java
static boolean overflowExample(int x) {
    int next = x + 1;
    return x == Integer.MAX_VALUE && next < 0;
}
~~~

Trong Java, nếu `x = 2147483647` (`Integer.MAX_VALUE`), thì `x + 1` tràn thành `-2147483648` (`Integer.MIN_VALUE`). Biểu thức trả `true`.

Nếu công cụ mã hóa `x + 1` như cộng số nguyên toán học **không giới hạn**, nó có thể kết luận nhầm điều kiện `next < 0` là không thể khi `x` bằng giá trị lớn nhất. Mô hình hóa không đúng overflow có thể dẫn tới **UNSAT giả** và bỏ sót một đường thực sự khả thi.

Một số chi tiết khác của Java cũng cần mô hình đúng: phép chia nguyên và phần dư (kể cả trường hợp chia cho `0`), ép kiểu, phép dịch bit, giá trị `null`, mảng, thứ tự đánh giá biểu thức và lời gọi có tác dụng phụ.

## 6. Bộ giải xử lý nhánh, phép gán và đường đi như thế nào?

Một bộ thực thi ký hiệu khái niệm có thể hoạt động như sau:

~~~text
worklist = { trạng thái tại Entry, PC = true }

while worklist chưa rỗng và còn ngân sách phân tích:
    state = lấy một trạng thái
    instruction = lệnh ở vị trí hiện tại

    nếu instruction là phép gán:
        cập nhật biểu thức ký hiệu của biến
        đưa trạng thái sang lệnh tiếp theo

    nếu instruction là điều kiện C:
        truePC  = state.PC AND symbolic(C)
        falsePC = state.PC AND NOT symbolic(C)

        với mỗi nhánh:
            hỏi solver xem PC nhánh có khả thi không
            nếu SAT: đưa trạng thái nhánh vào worklist
            nếu UNSAT: không cần khám phá nhánh đó
            nếu UNKNOWN: áp dụng chính sách thận trọng

    nếu instruction có nguy cơ lỗi:
        hỏi solver xem PC AND điều_kiện_lỗi có thỏa không
        nếu SAT: lấy mô hình làm ứng viên phản ví dụ

    nếu instruction kết thúc đường:
        lưu kết quả hoặc dấu vết thích hợp
~~~

Đây là **pseudocode học thuật**, chưa bao gồm heap, ngoại lệ, đa luồng, lời gọi động, giới hạn vòng lặp, cơ chế khôi phục từ `UNKNOWN` hoặc xử lý mọi lệnh JVM.

### Đường đi được hình thành như thế nào?

~~~mermaid
flowchart TD
    EN["Entry: PC = true"] --> C1{"Điều kiện C1?"}
    C1 -->|"true: PC ∧ C1"| T["Trạng thái nhánh true"]
    C1 -->|"false: PC ∧ ¬C1"| F["Trạng thái nhánh false"]
    T --> ST{"Solver: SAT?"}
    F --> SF{"Solver: SAT?"}
    ST -->|SAT| ET["Tiếp tục nhánh true"]
    ST -->|UNSAT| PT["Loại nhánh"]
    SF -->|SAT| EF["Tiếp tục nhánh false"]
    SF -->|UNSAT| PF["Loại nhánh"]
~~~

Nếu PC không còn thỏa được sau khi thêm điều kiện, không cần tiêu tốn ngân sách để đi sâu hơn trên đường đó. Đây gọi là **path pruning** (cắt bỏ đường không khả thi). Tuy nhiên, lượng đường còn lại vẫn có thể lớn.

### Tối ưu hóa truy vấn

Trình phân tích thực tế có thể:

- Giữ solver theo trạng thái tăng dần (*incremental solving*) thay vì dựng lại toàn bộ ràng buộc cho mỗi nhánh.
- Dùng `push`/`pop` để thêm rồi rút các giả định khi khám phá nhánh.
- Lưu kết quả những truy vấn trùng hoặc đơn giản hóa biểu thức trước khi gọi solver.
- Dùng thông tin khoảng giá trị, nullness hoặc phân tích luồng dữ liệu để loại một số nhánh mà chưa cần solver đầy đủ.
- Gộp hoặc tóm tắt trạng thái khi các đường khác nhau nhập lại.

Những lựa chọn này nhằm cân bằng **độ chính xác** với **thời gian và bộ nhớ**; không có thuật toán duy nhất luôn phù hợp mọi chương trình.

## 7. Kiểm tra một đường có ngoại lệ hoặc dereference null

Đối với phép chia:

~~~java
int quotient = numerator / denominator;
~~~

Một điều kiện gây lỗi tiêu biểu là:

~~~text
PC AND (denominator == 0)
~~~

Với Java `int`/`long`, chia cho `0` gây `ArithmeticException`. Nếu `PC ∧ denominator == 0` **SAT**, bộ giải có thể cung cấp một đầu vào dẫn tới phép chia có nguy cơ, với giả định tất cả bước trước được mô hình hóa đúng.

Với gọi phương thức:

~~~java
String cleaned = input.trim();
~~~

Điều kiện gây dereference có thể mô hình là:

~~~text
PC AND (input == null)
~~~

Nhưng để loại bỏ đường gây lỗi cần xét cả **điều kiện nhánh**. Ví dụ:

~~~java
if (input == null) {
    return "";
}
return input.trim();
~~~

Muốn tới `trim()` theo luồng bình thường, ta phải chọn nhánh `input == null` **sai**, nên:

~~~text
PC_at_trim = (input != null)
Check_NPE  = (input != null) AND (input == null)
Result     = UNSAT
~~~

Đường lỗi này không khả thi. Công cụ có thể không phát cảnh báo NPE ở `trim()` nếu phạm vi mô hình đủ để chứng minh điều đó.

### Điều kiện đánh giá ngắn mạch

~~~java
if (input != null && input.length() > 3) {
    process(input);
}
~~~

Java chỉ gọi `input.length()` khi `input != null` đúng. Nếu bộ phân tích bỏ qua quy tắc **short-circuit** của `&&` và tự đánh giá cả hai vế, nó có thể tưởng tượng ra một đường NPE không thực sự xảy ra.

Để kiểm tra riêng `input.length()`, PC phải chứa `input != null`. Khi thêm điều kiện lỗi `input == null` sẽ cho công thức vô nghiệm.

Với `||`, vế phải chỉ được đánh giá nếu vế trái sai. Sự chính xác của mô hình CFG và các biểu thức ràng buộc quan trọng như chính khả năng giải của solver.

## 8. Giới hạn khi kiểm tra chương trình Java thực tế

Truy vấn ràng buộc trên vài biến nguyên như ví dụ thường đơn giản. Chương trình thực chứa nhiều thành phần khó hơn:

| Thành phần | Khó khăn với bộ thực thi ký hiệu |
| --- | --- |
| **Vòng lặp** | Có thể tạo vô số đường hoặc chuỗi trạng thái ngày càng dài nếu không có chặn/tóm tắt. |
| **Lời gọi liên phương thức** | Cần phân tích thân hàm, summary hoặc giả định phù hợp về hiệu ứng của lời gọi. |
| **Heap và alias** | Nhiều tham chiếu có thể trỏ cùng đối tượng; cập nhật một trường ảnh hưởng các đường dùng alias. |
| **Mảng và collection** | Cần mô hình chỉ số, chiều dài, ranh giới, nội dung và đôi khi contract của thư viện. |
| **String và regex** | Ràng buộc về nối chuỗi, độ dài và khớp mẫu có thể phức tạp. |
| **Reflection, native code, I/O** | Hành vi khó suy ra hoàn toàn từ mã hiện có; có thể phải dùng tóm tắt hoặc giả định. |
| **Đa luồng** | Phải xét lịch xen kẽ, thay đổi trạng thái chung, quan hệ đồng bộ và khả năng tương tranh. |
| **Ngoại lệ** | Cần mô hình các cạnh ném/bắt ngoại lệ, `finally` và dọn dẹp tài nguyên. |

Một số công cụ chọn **giới hạn số nhánh**, **giới hạn độ sâu**, **giới hạn thời gian** hoặc số lần *unroll* vòng lặp. Khi giới hạn bị chạm, chúng có thể dừng khám phá đường đang xét hoặc dùng xấp xỉ; khi đó **không tìm thấy lỗi không có nghĩa đã chứng minh lỗi không tồn tại**.

### Bùng nổ số đường (*path explosion*)

Nếu có `n` câu `if` độc lập, mỗi câu có hai lựa chọn, một cách đếm thô cho tối đa khoảng `2` lũy thừa `n` tổ hợp nhánh. Không phải mọi tổ hợp đều khả thi; solver có thể cắt bỏ nhiều đường, nhưng số đường còn lại vẫn lớn.

Ví dụ với `20` nhánh Boolean độc lập, có thể có hơn một triệu tổ hợp. Một bộ phân tích thăm từng đường tách biệt khó đảm bảo thời gian tương tác trong IDE hoặc thời gian build CI.

Các chiến lược đối phó gồm cắt đường không khả thi sớm, chia sẻ điều kiện, tóm tắt phương thức/vòng lặp, gộp trạng thái, heuristic ưu tiên đường đến vị trí nghi ngờ và kết hợp với **diễn giải trừu tượng**. Mỗi chiến lược có đánh đổi về độ bao phủ và độ chính xác.

### SAT với mô hình đơn giản hóa chưa chắc là lỗi thực

Giả sử công cụ không biết một API trả về giá trị **luôn khác null**. Nó có thể mô hình kết quả là một tham chiếu tùy ý và tìm được nghiệm `result == null`. Đây là nghiệm của **mô hình thiếu contract**, không nhất thiết là đầu vào thực tế có thể tạo ra kết quả đó.

Khi đánh giá finding, phải xem các **giả định về thư viện, annotation, framework và trạng thái môi trường**. Solver chỉ xác nhận công thức đầu vào; nó không tự xác minh công thức là mô tả đầy đủ thế giới thật.

## 9. Đường khả thi và false positive/false negative

Kiểm tra đường bằng solver thường giúp giảm **false positive** do kết hợp các nhánh mâu thuẫn. Nhưng cần đọc kết quả trong phạm vi đã xét:

- **UNSAT** với PC và điều kiện lỗi được mã hóa đúng: bác bỏ **đường lỗi cụ thể**. Nó không chứng minh mọi đường khác an toàn.
- **SAT** với PC và điều kiện lỗi: có **ứng viên đầu vào gây lỗi** theo mô hình. Nên kiểm tra khả năng tái hiện và các giả định về thư viện/hệ thống.
- **UNKNOWN / timeout**: chưa có kết luận về khả thi. Không được âm thầm biến thành “an toàn”.
- **Không có báo cáo**: có thể vì không còn đường lỗi, hoặc vì công cụ chưa khám phá đầy đủ, thiếu model, giới hạn tài nguyên hay luật không được bật.

**False positive** là cảnh báo lỗi không thể xảy ra trong bối cảnh thực tế. **False negative** là lỗi có thật nhưng không được báo. Một bộ phân tích cố gắng *sound* trong phạm vi giả định đã công bố có thể chọn cách báo bảo thủ khi solver chưa chắc chắn; cách này thường tăng số cảnh báo cần kiểm tra.

Trái lại, nếu một công cụ coi đường chưa khám phá như không tồn tại, nó có thể bỏ sót lỗi. Vì vậy cần phân biệt **không chứng minh được khả thi** với **đã chứng minh không khả thi**.

## 10. Từ bộ giải đến kết quả chẩn đoán trong IDE, build và CI

Khi phân tích nguồn Java, công cụ có thể chuyển AST thành CFG/IR rồi lập công thức đường đi. Khi phân tích bytecode `.class`, công cụ sử dụng lệnh JVM, cạnh nhảy và bảng handler để tạo các trạng thái tương ứng. Cả hai có thể tích hợp solver, nhưng khác về ánh xạ dòng nguồn, thông tin kiểu, contract thư viện và chi tiết mô hình.

Một finding thực tế thường cần:

1. **Vị trí lỗi**: file, dòng, phương thức hoặc offset bytecode.
2. **Luật**: ví dụ nguy cơ chia cho `0` hoặc dereference `null`.
3. **Bằng chứng đường đi**: các nhánh đã được chọn và giá trị/quan hệ liên quan.
4. **Nhân chứng** (*witness*) nếu có: ví dụ `x = 2` dẫn tới phép chia cho `0`.
5. **Giới hạn kết luận**: giả định về tham số, thư viện, môi trường và phạm vi phân tích.

Một báo cáo minh họa cho ví dụ `PathDemo.evaluate`:

~~~text
PathDemo.evaluate(int)
Finding: Possible division by zero
Location: return 100 / divisor
Path: x > 0 -> divisor = x - 2 -> divisor == 0
Constraint result: SAT
Example input: x = 2
Impact: java.lang.ArithmeticException
~~~

Đây là **định dạng minh họa**, không phải đầu ra nguyên văn của một công cụ cụ thể. Không phải mọi bộ phân tích đều cung cấp model hoặc đường trace trong giao diện.

Trong IDE, người viết mã cần kiểm tra vết đường đi và sửa logic; trong build/CI, đội phát triển có thể chọn quy tắc nào chặn build, theo dõi finding mới và ghi lại việc suppress có căn cứ. Cảnh báo của hai môi trường có thể khác nhau nếu phiên bản JDK, classpath, plugin, tập luật, thời gian phân tích hoặc mô hình thư viện khác nhau.

## 11. Quy trình thực hành kiểm chứng một cảnh báo

Khi nhìn thấy cảnh báo “có thể chia cho `0`” hoặc “có thể dereference `null`”:

1. **Xác định điểm phát tác**: phép chia, phép gọi, truy cập mảng hoặc sink bảo mật nào bị đánh dấu?
2. **Liệt kê điều kiện cần để đến đó**: từ CFG/trace, ghi các nhánh `true/false` theo đúng thứ tự.
3. **Thay phép gán bằng quan hệ ký hiệu**: ví dụ `divisor = x - 2`; chú ý loại số và overflow.
4. **Thêm điều kiện lỗi**: `divisor == 0` hoặc `receiver == null`.
5. **Phân loại kết quả**: SAT kèm model, UNSAT cho đường cụ thể, hoặc UNKNOWN nếu không đủ kết luận.
6. **Xác minh trong ngữ nghĩa Java**: xem lời gọi có thể ném ngoại lệ, short-circuit, contract, alias và dữ liệu ngoài hay không.
7. **Sửa nguyên nhân và chạy lại**: kiểm tra tất cả đường có thể tới sink. Nếu báo thừa, ghi rõ lý do và suppress có chọn lọc theo quy trình dự án.

Cần tránh chỉ sửa để công cụ không cảnh báo. Nếu phép chia thực sự có thể nhận `0`, phải xác định ý nghĩa nghiệp vụ của trường hợp ấy (trả lỗi, giá trị mặc định, chặn đầu vào hoặc quy tắc khác), sau đó thay đổi mã tương ứng.

## 12. Bài tập có đáp án

### Bài 1: đường mâu thuẫn

~~~java
if (x > 7) {
    if (x < 3) {
        fail();
    }
}
~~~

**Hỏi:** Có giá trị `int x` nào tới `fail()` không?

**Đáp án:** Không. `PC = (x > 7) ∧ (x < 3)` là `UNSAT`. Đường trong CFG không khả thi.

### Bài 2: tìm nhân chứng

~~~java
if (x >= 0 && x < 3) {
    if (x == 2) {
        report();
    }
}
~~~

**Hỏi:** `report()` có thể chạy không? Cho một nghiệm.

**Đáp án:** Có. `x = 2` thỏa `x >= 0`, `x < 3` và `x == 2`, nên PC là `SAT`.

### Bài 3: giá trị được suy ra từ phép gán

~~~java
int divisor = x - 4;
if (x > 0 && divisor == 0) {
    return 10 / divisor;
}
~~~

**Hỏi:** Đầu vào nào dẫn tới chia cho `0`?

**Đáp án:** `x = 4`. Từ `divisor = x - 4` và `divisor == 0` suy ra `x = 4`; `x > 0` cũng đúng. Phép chia cho `0` nằm trên đường khả thi.

### Bài 4: điều kiện ngắn mạch

~~~java
if (name != null && name.length() > 0) {
    use(name);
}
~~~

**Hỏi:** Có cần coi `name.length()` được gọi khi `name == null` không?

**Đáp án:** Không. Java đánh giá `&&` ngắn mạch; vế phải chỉ được gọi sau khi đã biết `name != null`. Ràng buộc để vừa tới `length()` vừa có `name == null` là vô nghiệm.

### Bài 5: khác biệt giữa số nguyên toán học và Java int

~~~java
int next = x + 1;
if (x == Integer.MAX_VALUE && next < 0) {
    warning();
}
~~~

**Hỏi:** Một solver mô hình `int` như số nguyên không giới hạn có thể kết luận sai thế nào?

**Đáp án:** Nó có thể nghĩ `next` luôn lớn hơn `0` khi `x` là số dương lớn, rồi báo `UNSAT`. Với tràn số `int` Java, `x = Integer.MAX_VALUE` làm `next = Integer.MIN_VALUE`, nên đường **SAT**. Cần mã hóa ngữ nghĩa 32-bit phù hợp.

### Bài 6: bộ giải trả UNKNOWN

**Hỏi:** Nếu bộ giải hết thời gian và trả `UNKNOWN` cho đường tới sink, có thể bỏ qua vì đã “không tìm được nghiệm” không?

**Đáp án:** Không. `UNKNOWN` không xác nhận có nghiệm hay vô nghiệm. Công cụ cần lựa chọn chính sách phù hợp với mục tiêu bao phủ: ghi nhận chưa chắc chắn, sử dụng phép phân tích bổ trợ hoặc đưa cảnh báo thận trọng.

## 13. Ghi nhớ

**CFG cho biết đường nào có thể nối về cấu trúc; PC mô tả điều kiện để thực sự đi qua đường ấy; solver kiểm tra những điều kiện đó có thỏa được hay không.** Trong thực thi ký hiệu, phép gán cập nhật biểu thức ký hiệu, nhánh bổ sung ràng buộc và điều kiện lỗi được kiểm tra cùng PC. `UNSAT` bác bỏ đường theo mô hình, `SAT` cung cấp ứng viên nhân chứng, còn `UNKNOWN` chưa cho phép kết luận.

Khả năng kiểm tra đường khả thi giúp giảm cảnh báo giả trong phân tích tĩnh Java và hỗ trợ tìm đầu vào gây lỗi. Để vận dụng đúng, cần giữ ngữ nghĩa kiểu dữ liệu, đặc biệt overflow `int`, xử lý lời gọi/ngoại lệ, đọc giới hạn của solver và hiểu rằng **điểm yếu của mô hình không thể được bộ giải tự sửa chữa**. Đây là cơ sở để đánh giá finding có bằng chứng trong IDE, build và CI.
