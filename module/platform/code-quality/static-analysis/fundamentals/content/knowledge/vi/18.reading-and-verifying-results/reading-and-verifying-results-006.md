# Phân biệt phản ví dụ thực sự khả thi và đường đi do mô hình xấp xỉ

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **đường đi cú pháp trên CFG**, **đường đi của mô hình trừu tượng**, **đường thực thi khả thi** và **phản ví dụ thật** (*concrete counterexample*).
- Viết **điều kiện đường đi** (*path condition – PC*) kết hợp **điều kiện vi phạm** (*error condition*) cho một đoạn Java và đánh giá khi nào các ràng buộc có nghiệm.
- Giải thích vì sao kết quả **SAT** trên một mô hình xấp xỉ không tự bảo đảm có một lần chạy Java tương ứng; phân biệt **UNSAT**, **UNKNOWN** và kết quả kiểm thử runtime.
- Nhận ra **đường giả** (*spurious path*) do hợp nhánh, mất tương quan biến, xấp xỉ khoảng số, heap/alias, call graph hoặc summary của thư viện.
- Xác thực một cảnh báo bằng **đầu vào cụ thể**, đối tượng/heap, thứ tự lời gọi, cấu hình, JDK và kiểm thử Java/JUnit 5.
- Hiểu vai trò của **counterexample-guided abstraction refinement (CEGAR)**: dùng đường giả để tinh chỉnh mô hình thay vì vội sửa mã đúng.
- Phân loại hợp lý các trạng thái **lỗi đã xác nhận**, **nguy cơ khả dĩ**, **false positive**, **false negative** và **chưa đủ chứng cứ** khi đọc báo cáo IDE/build/CI.

Bài thuộc chương **Đọc và xác minh kết quả** trong mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giới thiệu các nguyên lý phân tích tĩnh nguồn và bytecode Java: CFG, luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi và nguy cơ bảo mật, đọc cảnh báo/false positive và tích hợp công cụ vào IDE, build, CI. Khi đọc một finding, mục tiêu không chỉ là biết **dòng nào bị gắn cảnh báo**, mà phải phân biệt **điều công cụ đã chứng minh** với **điều mô hình chỉ cho là có thể xảy ra**.

> **Thông điệp chính:** Một đường đi được vẽ trên đồ thị hoặc được solver chấp nhận trong **mô hình chưa đầy đủ** không nhất thiết là một đường chạy của chương trình Java. Để gọi là **phản ví dụ thực sự**, phải thỏa đồng thời **điều kiện đường đi, ngữ nghĩa Java và điều kiện vi phạm** trong phạm vi đầu vào/môi trường đã xác định.

## 1. Bốn khái niệm cần tách rời trước khi đọc cảnh báo

| Khái niệm | Diễn giải | Có đủ kết luận có lỗi runtime? |
|---|---|---|
| **Đường CFG** (*control-flow path*) | Một chuỗi cạnh trên đồ thị điều khiển, ví dụ đi qua nhánh `if` rồi tới phép chia | **Không**: điều kiện các cạnh có thể mâu thuẫn |
| **Đường trong mô hình trừu tượng** | Một chuỗi trạng thái/nhánh được miền phân tích xem là “có thể” | **Không**: trạng thái trừu tượng có thể bao hàm trạng thái không đạt được |
| **Đường thực thi khả thi** (*feasible execution path*) | Tồn tại đầu vào và môi trường hợp lệ làm chương trình thực sự đi qua chuỗi thao tác ấy | **Chưa đủ** nếu đường không thực hiện hành vi bị cấm |
| **Phản ví dụ cụ thể** (*concrete counterexample*) | Một lần thực thi khả thi thực sự **vi phạm thuộc tính cần kiểm tra** | **Có**, đối với thuộc tính và phạm vi đã xác định |

Đọc cụm “counterexample found” trong log công cụ phải xem **loại counterexample**: có công cụ đưa ra **abstract counterexample** hoặc *candidate trace*, có công cụ xuất đầu vào cụ thể đã được kiểm chứng, và có công cụ chỉ hiển thị một đường giải thích mang tính heuristic.

### Ví dụ phân biệt đường đạt được với đường lỗi

```java
static int divide(int n) {
    if (n >= 0) {
        return 20 / (n + 1);
    }
    return -1;
}
```

Đường qua nhánh `n >= 0` **khả thi** với `n = 0`. Nhưng điều đó không đồng nghĩa phép chia bị lỗi: trong nhánh này, `n+1 >= 1` và không thể bằng 0 với các giá trị `int` Java từ 0 tới `Integer.MAX_VALUE`? **Có ngoại lệ cần xét:** với `n = Integer.MAX_VALUE`, `n+1` tràn số thành `Integer.MIN_VALUE`, vẫn **khác 0**. Do đó phép chia không có mẫu số 0 trong nhánh này. Kết luận chỉ xét **divide-by-zero**; bài toán overflow, kết quả thương hoặc yêu cầu nghiệp vụ có thể có đánh giá khác.

Một đường **có thể chạy** nhưng không **vi phạm `Q`** không phải phản ví dụ của `Q`.

## 2. Khung hình thức: hành vi cụ thể và xấp xỉ trên

Gọi `P` là chương trình, `I` là tập đầu vào được phép, `M` là môi trường và ngữ nghĩa thực thi cần xét. Đặt:

\[
T = \mathrm{Traces}(P,I,M)
\]

là tập các vết thực thi cụ thể. Một bộ phân tích tĩnh có thể tính tập vết trừu tượng `T^\#` cùng phép cụ thể hóa `\gamma` sao cho:

\[
T \subseteq \gamma(T^\#).
\]

Quan hệ này biểu diễn **over-approximation sound** trong phạm vi mô hình: mọi vết thực được bao phủ, nhưng `\gamma(T^\#)` có thể chứa vết **không thể xảy ra**.

Gọi `Bad` là tập vết vi phạm thuộc tính `Q`:

\[
T \cap Bad \ne \varnothing
\quad\Longleftrightarrow\quad
\text{có phản ví dụ thực sự đối với }Q.
\]

Hai trường hợp có ý nghĩa khác nhau:

1. Nếu `\gamma(T^\#)\cap Bad=\varnothing`, ta được phép kết luận `T\cap Bad=\varnothing` **với điều kiện mô hình bao phủ đầy đủ hành vi đang xét**.
2. Nếu `\gamma(T^\#)\cap Bad\ne\varnothing`, ta chỉ biết **mô hình trừu tượng chưa loại trừ vi phạm**. Có thể lỗi thật, hoặc có thể chỉ do xấp xỉ thêm đường giả.

Sơ đồ:

```text
             Các vết trong mô hình trừu tượng
       +-------------------------------------------+
       |                                           |
       |     +-----------------------------+       |
       |     | Vết Java có thể thực thi    |       |
       |     | (concrete traces)           |       |
       |     +-----------------------------+       |
       |                    x                      |
       |         đường giả đi tới Bad              |
       +-------------------------------------------+

x thuộc tập trừu tượng nhưng không thuộc vết thực:
  cảnh báo có thể là false positive.
```

**Cần phân biệt:** *soundness của chứng minh SAFE* và *soundness của lời khẳng định BUG*. Xấp xỉ trên giúp chứng minh **không có lỗi** khi tập trừu tượng không chạm `Bad`, nhưng **không chứng minh có lỗi** chỉ từ giao khác rỗng.

## 3. Ví dụ đầu tiên: đường CFG tồn tại nhưng điều kiện mâu thuẫn

```java
final class ImpossibleBranch {
    static int calculate(int x) {
        if (x > 10) {
            if (x < 0) {
                int divisor = 0;
                return 100 / divisor;
            }
        }
        return 1;
    }
}
```

Trên CFG, có thể vẽ chuỗi cạnh:

```text
         Entry
           |
        x > 10 ?
         /    \
       yes    no
        |
      x < 0 ?
      /   \
    yes   no
     |
  100 / 0
```

Nhưng đường đến phép chia yêu cầu:

\[
PC = (x>10)\land(x<0).
\]

Không có `int` Java nào thỏa đồng thời hai điều kiện. Vì vậy:

\[
PC = \mathrm{UNSAT}.
\]

**Kết luận:** Trong mã đã nêu, nhánh chia cho 0 không thể đạt được từ lời gọi thông thường chỉ thông qua tham số `x`. Một cảnh báo “**possible runtime division by zero**” tại phép chia chỉ dựa trên việc có cú pháp `/ divisor`, không xét feasibility, là **false positive đối với bài toán khả đạt lỗi tại vị trí này**.

Tuy nhiên một rule khác mang nghĩa **“dead code chứa phép chia với mẫu số hằng 0”** vẫn có thể báo đúng một **mẫu cú pháp**. Đánh giá false positive phải dựa vào **định nghĩa rule**, không chỉ nội dung code.

### Bài học rút ra

- Đường trên CFG là **khung khả năng điều khiển**, chưa phải lần chạy thật.
- Các điều kiện nhánh cần được **giao** với nhau, không chỉ xét từng điều kiện riêng lẻ.
- Một đường có điều kiện **UNSAT** phải được loại khỏi tập ứng viên phản ví dụ **theo mô hình ràng buộc đã dùng**.

## 4. Đường giả do mất tương quan giữa hai biến

Đây là ví dụ tinh tế hơn: các khoảng giá trị của từng biến có vẻ hợp lý, nhưng **hai biến không độc lập**.

```java
final class CorrelatedValues {
    static int alwaysTen(boolean flag) {
        int x = flag ? 0 : 1;
        int y = flag ? 1 : 0;
        return 10 / (x + y);
    }
}
```

Kiểm tra các đầu vào:

| `flag` | `x` | `y` | `x+y` | Kết quả |
|---|---:|---:|---:|---|
| `true` | 0 | 1 | 1 | 10 |
| `false` | 1 | 0 | 1 | 10 |

Mọi lần chạy hợp lệ của phương thức **đều có `x+y=1`**, nên không thể chia cho 0.

Nhưng một bộ phân tích **interval** gộp nhánh có thể ghi:

```text
x in [0, 1]
y in [0, 1]
x + y in [0, 2]
0 thuộc [0,2] -> possible division by zero
```

Miền khoảng trên từng biến đã mất quan hệ:

\[
x+y=1.
\]

Nó xem trường hợp **`x=0, y=0`** là ứng viên. Trường hợp này **không thể sinh ra từ cùng một giá trị `flag`**.

### Đường cảnh báo sai hình thành thế nào?

```text
                 flag?
                 /   \
              true   false
               |       |
          (x=0,y=1) (x=1,y=0)
               \       /
                join
                 |
           x=[0,1], y=[0,1]
                 |
           candidate x=0,y=0
                 |
              10 / 0

candidate bị mất điều kiện "x và y bổ sung nhau".
```

Đây là **false positive do relational information bị mất**. Không phải solver hay Java đã “sai”; cách xấp xỉ trạng thái đã đưa thêm cặp giá trị không tương thích.

### Cách tránh hoặc tinh chỉnh

- Giữ riêng trạng thái của hai nhánh (*path-sensitive/disjunctive analysis*).
- Dùng miền quan hệ đủ mạnh để biểu diễn `x+y=1`.
- Truy vấn bộ giải với những phép gán ban đầu **thay vì chỉ khoảng sau phép join**.
- Nếu cần, áp dụng CEGAR để loại ứng viên `(0,0)` và giữ lại predicate phân biệt hai nhánh.

Không có chiến lược nào miễn phí: giữ quá nhiều trạng thái có thể gây **state explosion** khi chương trình lớn.

## 5. Một phản ví dụ thật với cấu trúc gần giống

Chỉ thay một phép gán:

```java
final class ActualDivisionBug {
    static int divide(boolean flag) {
        int x = flag ? 0 : 1;
        int y = flag ? 0 : 1;
        return 10 / (x + y);
    }
}
```

Khi `flag = true`:

```text
x = 0
y = 0
denominator = 0
10 / 0 -> java.lang.ArithmeticException: / by zero
```

Điều kiện đường đi:

\[
PC=(flag=true),
\]

điều kiện vi phạm:

\[
Error=(x+y=0).
\]

Với `x=y=0` trên đường `flag=true`:

\[
PC\land Error
\]

có nghiệm cụ thể. Đây là **phản ví dụ thực sự khả thi** vì ta có đầu vào **`flag=true`**, chuỗi thao tác Java hợp lệ và ngoại lệ đúng loại.

**Điểm then chốt:** Sự khác biệt giữa bài 4 và bài 5 **không nằm ở dòng phép chia**. Nó nằm ở **quan hệ dữ liệu được thiết lập ở các nhánh trước đó**. Chỉ đọc dòng được đánh dấu cảnh báo sẽ không đủ để phân loại.

## 6. SAT, UNSAT và UNKNOWN: bộ giải xác nhận cái gì?

Một bộ phân tích dùng symbolic execution hoặc SMT có thể tìm nghiệm cho:

\[
PC \land Error \land Constraints_{\mathrm{environment}}.
\]

Ba kết quả thường gặp:

| Kết quả | Ý nghĩa chính xác | Điều **không** tự suy ra |
|---|---|---|
| **SAT** | Có gán giá trị thỏa **hệ ràng buộc đã mã hóa** | Không tự bảo đảm đường chạy trên JVM nếu ràng buộc bỏ mất ngữ nghĩa |
| **UNSAT** | Không có nghiệm thỏa **hệ ràng buộc đã mã hóa** | Không chứng minh mọi đường khác trong toàn chương trình an toàn |
| **UNKNOWN** | Solver không kết luận SAT hay UNSAT trong điều kiện chạy | Không đồng nghĩa “không có lỗi” hoặc “có lỗi” |

### Ví dụ SMT-LIB với cặp biến tương quan

Mô hình phương thức `alwaysTen` từ phần 4 bằng logic số nguyên:

```smt
(set-logic QF_LIA)
(declare-const flag Bool)
(declare-const x Int)
(declare-const y Int)

(assert (= x (ite flag 0 1)))
(assert (= y (ite flag 1 0)))
(assert (= (+ x y) 0))
(check-sat)
```

Kết quả logic là **`unsat`**, vì cả hai giá trị `flag` đều buộc `x+y=1`. Đối với ví dụ này, các giá trị chỉ 0 và 1 nên **không có tràn số**; mô hình `Int` phản ánh đủ phần số học liên quan.

Nếu bỏ quan hệ với `flag`, chỉ giữ:

```smt
(set-logic QF_LIA)
(declare-const x Int)
(declare-const y Int)
(assert (and (<= 0 x) (<= x 1)))
(assert (and (<= 0 y) (<= y 1)))
(assert (= (+ x y) 0))
(check-sat)
(get-model)
```

Khi ấy hệ **`sat`** với `x=0, y=0`. Bộ giải **không sai**: nghiệm đúng với mô hình **đã mất tương quan**. Nhưng không thể lấy kết quả đó rồi kết luận rằng `alwaysTen(true)` hoặc `alwaysTen(false)` sẽ chia cho 0.

### Một bẫy trong câu “solver đã tìm được counterexample”

Hãy hỏi:

1. Đây là ràng buộc từ **ngữ nghĩa cụ thể** hay từ **abstract state**?
2. Các biến có được ràng buộc nhất quán với **một lần chạy duy nhất** không?
3. Những phép gán, nhánh, gọi hàm, ngoại lệ và heap được mô hình đúng chưa?
4. Solver có trả một **đầu vào có thể nạp vào Java** hay chỉ một định giá nội bộ?
5. Có tái hiện được cùng lỗi với đúng artifact/classpath không?

SAT là **bằng chứng logic về hệ công thức được đưa vào**, không tự chứng nhận sự trung thực của hệ công thức với chương trình.

## 7. Kiểm tra ngữ nghĩa Java trước khi bác bỏ hoặc xác nhận đường đi

Một trường hợp bị coi là không khả thi trong **số nguyên toán học** có thể thật sự khả thi trong **`int` Java** vì tràn số:

```java
final class OverflowWitness {
    static int calculate(int x) {
        if (x + 1 < x) {
            int divisor = 0;
            return 10 / divisor;
        }
        return 1;
    }
}
```

Với `x = Integer.MAX_VALUE`:

```text
x                    =  2147483647
x + 1 (Java int)     = -2147483648
x + 1 < x            = true
divisor              = 0
result               = ArithmeticException
```

Nếu mô hình dùng `\mathbb{Z}` không có tràn số, bất đẳng thức `x+1<x` là bất khả thi. Nhưng Java `int` dùng số nguyên 32-bit có wraparound cho phép cộng thông thường, nên nhánh là **khả thi**.

### Những chi tiết ngữ nghĩa dễ làm kết luận sai

| Thành phần | Sai lầm thường gặp | Hệ quả |
|---|---|---|
| `int`/`long` | Dùng số nguyên vô hạn thay cho bit-vector có tràn | Loại sai đường đi hoặc tạo đường giả |
| Unboxing | Tưởng `Integer` luôn là `int` hợp lệ | Bỏ sót NPE khi unbox `null` |
| `float`/`double` | Dùng số thực toán học không xét NaN, vô cực, `-0.0` | So sánh/nhánh không tương đương |
| `&&`/`||` | Quên short-circuit | Giả lập lời gọi/ngoại lệ không thực thi |
| Thứ tự đánh giá | Giả định phép gán/lời gọi có thể đổi thứ tự tùy ý | Dựng trace giả |
| Array | Bỏ qua `a==null`, `a.length` hoặc chỉ số | NPE/array bounds cảnh báo sai hoặc bỏ sót |
| Exception và `finally` | Chỉ theo return path bình thường | Bỏ sót đường cleanup hay ngoại lệ |
| Heap/alias | Không nhận ra hai tham chiếu cùng một object | Trạng thái trường sau cập nhật sai |
| Dispatch | Chọn sai override runtime | Theo nhầm method summary |
| Concurrent access | Giả định không có thread xen vào | Bỏ sót lịch thực nếu có race |

**Nguyên tắc:** Khi truy vấn SAT/UNSAT để xác minh Java, phải bảo đảm solver xử lý đúng **lý thuyết và phép toán cần thiết**. Không dùng một chứng minh trong mô hình `Int` vô hạn để khẳng định tính an toàn của chương trình có thể tràn `int` mà chưa kiểm tra ranh giới đó.

## 8. Đường đi cần cả điều kiện đầu vào, đường gọi và trạng thái heap

Tại một nhánh nguy hiểm, không chỉ có điều kiện `if` tại chỗ. Một path condition đầy đủ cần bao gồm **những điều kiện dẫn tới điểm vào và các trạng thái liên quan**.

### Trường hợp có kiểm tra đầu vào

```java
static int firstLength(String[] words) {
    if (words == null || words.length == 0) {
        return 0;
    }
    return words[0].length();
}
```

Kiểm tra đầu tiên bảo đảm `words != null` và `words.length > 0` ở đường tới `words[0]`. Vì vậy **không có NPE do chính tham chiếu `words` null** và không có lỗi index 0 ngoài mảng trên đường đó.

Nhưng `words[0]` **vẫn có thể null**:

```java
firstLength(new String[] {null});
```

đi tới `words[0].length()` và ném `NullPointerException`. Nếu rule báo NPE **trên phần tử mảng**, đó là cảnh báo đúng. Nếu một rule nói **“words có thể null tại lời gọi words[0]”**, đó là lý do không đúng cho đường này.

Một finding tốt cần phân biệt **đối tượng nào là receiver có thể null**: mảng `words` hay phần tử `words[0]`.

### Đường gọi từ caller có thể làm hẹp tập đầu vào

```java
static int safeCaller() {
    return firstLength(new String[] {"ready"});
}
```

Đường từ `safeCaller` tới `firstLength` không có NPE đó. Nhưng bản thân `firstLength` khi được gọi từ **caller khác** có thể gặp phần tử null.

Hai câu hỏi khác nhau:

1. “Có **bất kỳ caller** nào truyền mảng có phần tử null tới `firstLength` không?”
2. “Lời gọi **cụ thể trong `safeCaller`** có thể gây lỗi không?”

Khi phân loại false positive phải biết **phạm vi công cụ đang kiểm**: tất cả input của method, những caller đã biết hay chỉ một đường call chain.

## 9. Heap và alias: hai tên không có nghĩa là hai đối tượng

Một counterexample về dereference hay tài nguyên có thể phụ thuộc vào **object identity**.

```java
final class Box {
    String text;

    Box(String text) {
        this.text = text;
    }
}

final class AliasExamples {
    static int realNpe() {
        Box a = new Box("ok");
        Box b = a;
        a.text = null;
        return b.text.length(); // NPE thật.
    }

    static int noNpe() {
        Box a = new Box("ok");
        Box b = new Box("safe");
        a.text = null;
        return b.text.length(); // 4.
    }
}
```

Trong `realNpe`, `a` và `b` **must-alias** trên đường đang xét: ghi `a.text` thay đổi đối tượng mà `b` đọc. Với `noNpe`, hai lần `new` tạo hai đối tượng khác nhau: ghi vào `a` không ảnh hưởng `b`.

Nếu công cụ:

- **Bỏ mất alias thật** ở `realNpe`, nó có thể bỏ sót NPE (*false negative*).
- **Gộp quá nhiều đối tượng khác nhau** ở `noNpe`, nó có thể báo NPE không thể xảy ra (*false positive*).

### Allocation-site abstraction có thể tạo đường giả tinh vi hơn

```java
static Box make() {
    return new Box("ready");
}

static int independentInstances() {
    Box left = make();
    Box right = make();
    left.text = null;
    return right.text.length(); // 5.
}
```

Hai lần gọi `make()` tạo hai đối tượng runtime khác nhau, nhưng cùng sử dụng một vị trí `new` trong mã nguồn. Một mô hình allocation-site có thể đại diện cả hai bởi **một đối tượng trừu tượng** rồi suy `right.text=MAYBE_NULL`.

Một “abstract witness” theo kiểu:

```text
left -> H_make
right -> H_make
left.text = null
right.text = null
```

không phải chứng cứ rằng **`left==right` ở runtime**. Cần phân biệt **cùng abstract heap node** với **cùng một Java object thật**.

**Lưu ý:** false positive hay không phụ thuộc cách phân tích quản lý summary object, context sensitivity và strong/weak update. Ví dụ này không khẳng định mọi analyzer allocation-site đều báo sai.

## 10. Liên phương thức và dynamic dispatch có thể tạo đường gọi giả

Xét một interface:

```java
interface Cleaner {
    String clean(String input);
}

final class NullReturningCleaner implements Cleaner {
    @Override
    public String clean(String input) {
        return null;
    }
}

final class AlwaysSafeCleaner implements Cleaner {
    @Override
    public String clean(String input) {
        return input == null ? "" : input.strip();
    }
}

final class Renderer {
    static int size(Cleaner cleaner, String raw) {
        return cleaner.clean(raw).length();
    }
}
```

Nếu runtime nhận `new NullReturningCleaner()`, lời gọi `size` gây NPE. Nếu `cleaner` chắc chắn là `new AlwaysSafeCleaner()`, kết quả của `clean` non-null cho mọi `String` đầu vào theo ví dụ.

Một call graph có thể có:

```text
            Renderer.size()
                   |
             cleaner.clean()
                 /      \
                v        v
      NullReturning   AlwaysSafe
         .clean()       .clean()
             |             |
          NULL          NON_NULL
```

### Khi nào đường tới `NullReturningCleaner` là giả?

Giả sử đang kiểm tra **một ứng dụng đóng** mà tất cả lần tạo `Cleaner` đều dùng `AlwaysSafeCleaner` và không có injection/plugin/reflective load khác. Nếu analyzer thêm mọi implementation trong classpath chỉ vì **CHA quá rộng** mà không xét tập đối tượng thực sự được khởi tạo, nó có thể dựng đường runtime không thể xảy ra **trong phạm vi đã chốt**.

Nhưng nếu đang kiểm tra **thư viện công khai** nhận `Cleaner` từ caller bên ngoài, không được tùy tiện loại `NullReturningCleaner` hoặc implementation khác khỏi tập đầu vào. Cùng một warning có thể được đánh giá khác khi **tập entry point và mô hình open-world/closed-world** khác nhau.

### Summary cũng có thể không khớp phiên bản

Một method summary có thể ghi “`clean` luôn non-null” vì dựa trên một dependency version cũ. Nếu runtime đang dùng phiên bản trả null, công cụ có thể **bỏ sót đường lỗi thật**. Ngược lại, summary quá bảo thủ có thể tạo đường null không khả thi. Muốn xác minh cần **classpath, phiên bản JAR và ngữ nghĩa method** thực sự đã được phân tích.

## 11. Điều kiện môi trường: SAT trong mô hình nhưng không chạy được ở production?

Một path condition có thể phụ thuộc **feature flag, profile, tài nguyên, quyền truy cập, dữ liệu DB hoặc phiên bản deployment**:

```java
final class FeatureGate {
    static int maybeCrash(boolean featureEnabled, int count) {
        if (!featureEnabled) {
            return 0;
        }
        return 100 / count;
    }
}
```

Đường chia cho 0 đòi:

\[
PC=(featureEnabled=true)\land(count=0).
\]

Nếu ứng dụng **cho phép bật tính năng** theo một cấu hình hợp lệ, đây là đường nguy hiểm. Nếu đang kiểm chứng **một deployment cụ thể** và có bằng chứng tin cậy rằng cờ **luôn false** trong toàn bộ thời gian/phạm vi xét, đường đó không khả thi **trong deployment ấy**.

Không được tự đánh dấu false positive chỉ vì:

- Mặc định local là `false`, nhưng production có thể override.
- Test hiện tại không đi vào nhánh.
- Một môi trường trước đây chưa bật tính năng.
- Scanner không có access tới config runtime.

### Phân biệt thuộc tính ở mức mã và ở mức triển khai

| Thuộc tính đang hỏi | Kết luận có thể đúng |
|---|---|
| “Phương thức có đầu vào hợp lệ nào gây chia cho 0?” | **Có**, `featureEnabled=true, count=0` |
| “Bản triển khai K có chạy đường này được không?” | Cần bằng chứng cấu hình K và khả năng thay đổi flag |
| “Đã xảy ra lỗi ở production chưa?” | Cần log/trace/tái hiện; phân tích tĩnh thường chỉ cho biết khả năng |

Trong các rule bảo mật, **source-to-sink taint path** có thể là vi phạm theo rule ngay cả khi một firewall giảm khả năng khai thác. Hãy tách **tính đúng của finding theo định nghĩa** khỏi **mức tác động trong deployment**.

## 12. Đồng thời: một trace “theo thứ tự dòng” chưa đủ

Trong code nhiều luồng, một lỗi có thể xuất hiện chỉ với một **lịch xen kẽ** cụ thể.

```java
final class SharedLabel {
    volatile String text = "ready";

    int lengthIfPresent() {
        if (text != null) {
            return text.length();
        }
        return 0;
    }

    void clear() {
        text = null;
    }
}
```

Hai lần đọc `text` trong `lengthIfPresent()` là **hai hành động volatile khác nhau**. Một lịch khả thi:

```text
Thread A                        Thread B
if (text != null) -> true
                                text = null
return text.length()
       |
       +--> đọc lại null -> NullPointerException
```

Lỗi này **có thể xảy ra** nếu cùng đối tượng được truy cập từ hai luồng như mô tả. Nếu analyzer giả định chỉ có một luồng, nó có thể bỏ qua đường lỗi. Ngược lại, nếu đối tượng **chắc chắn bị giới hạn trong một luồng**, việc tự thêm luồng ghi khác có thể tạo **đường giả**.

Một cách sửa cho trường hợp `String` là đọc một lần:

```java
int lengthIfPresent() {
    String snapshot = text;
    return snapshot == null ? 0 : snapshot.length();
}
```

Đây là cách giải cho lỗi **kiểm tra rồi đọc lại một trường tham chiếu `String`**. Nó không tự giải quyết race trên **nội dung của đối tượng mutable**, bất biến nhiều bước hoặc vấn đề đồng bộ khác.

**Kiểm chứng lịch nhiều luồng** cần biết object identity, thread entry points và **happens-before**; việc một công cụ vẽ hai action trên cùng dòng thời gian không đủ chứng minh scheduler có thể xếp lịch đúng như vậy.

## 13. CEGAR: khi phản ví dụ giả giúp cải thiện mô hình

**Counterexample-Guided Abstraction Refinement (CEGAR)** là một quy trình lặp giúp phân biệt đường lỗi thật với đường giả của mô hình trừu tượng.

```text
         Xây dựng abstraction ban đầu
                    |
                    v
         Phân tích thuộc tính Q
                    |
          +---------+----------+
          |                    |
    Không có abstract bad   Có abstract error path
          |                    |
          v                    v
  SAFE dưới giả định     Kiểm tra feasibility
  sound của abstraction         |
                       +--------+--------+
                       |                 |
                   Feasible          Infeasible
                       |                 |
                       v                 v
              Báo lỗi thật       Phân tích mất thông tin
                                         |
                                         v
                                 Tinh chỉnh abstraction
                                         |
                                         +--> Lặp lại
```

### Một vòng lặp cụ thể với ví dụ `alwaysTen`

1. **Abstraction ban đầu:** `x∈[0,1], y∈[0,1]`.
2. **Ứng viên lỗi:** solver tìm `x=0,y=0` khiến `x+y=0`.
3. **Feasibility check:** khôi phục quan hệ phép gán với `flag`; hệ ràng buộc trở thành **UNSAT**.
4. **Giải thích nguyên nhân:** phép join đã quên rằng hai biến có quan hệ `x+y=1`.
5. **Refinement:** giữ predicate liên quan, hoặc tách hai trạng thái `flag=true` và `flag=false`.
6. **Phân tích lại:** không còn ứng viên chia cho 0 ở `alwaysTen`.

Tùy thuật toán, refinement có thể dùng **predicate abstraction**, **interpolants**, miền quan hệ hoặc phương pháp khác. Không phải mọi công cụ gọi tính năng này là CEGAR hoặc có khả năng tự động sửa mô hình.

### CEGAR không bảo đảm giải xong mọi chương trình

- Có thể xuất hiện nhiều đường giả cần tinh chỉnh.
- Có thể vướng heap, library/native, ngữ nghĩa bytecode hoặc dữ liệu môi trường khó mô hình.
- Có thể hết ngân sách thời gian/bộ nhớ.
- Có thể phải trả **UNKNOWN/INCOMPLETE** thay vì SAFE hoặc BUG.

**Điều đúng cần nhớ:** một đường giả là tín hiệu **mô hình chưa đủ chính xác cho thuộc tính này**, không tự động là lỗi của source code.

## 14. Quy trình 10 bước xác minh một cảnh báo thực tế

Giả sử scanner báo `POSSIBLE_DIVIDE_BY_ZERO`, `POSSIBLE_NULL_DEREFERENCE` hoặc một source-to-sink security path.

### Bước 1 — Chốt thuộc tính đang kiểm tra

Rule cảnh báo **có thể** lỗi runtime, **chắc chắn** lỗi ở mọi đường, hay chỉ một **mẫu mã cần xem xét**? Ví dụ rule “unreachable branch” khác rule “reachable division by zero”.

### Bước 2 — Chốt phạm vi chương trình

Ghi module, tệp, entry point, caller, source/bytecode, dependency và profile. Một lời gọi an toàn trong một caller không chứng minh **mọi** caller an toàn.

### Bước 3 — Dựng đường từ entry tới vị trí nguy hiểm

Ghi điều kiện rẽ nhánh, lời gọi, return/throw, exceptional edge, loop bound và bất biến liên quan. Không chỉ chép các dòng scanner đã tô màu.

### Bước 4 — Gắn trạng thái giá trị với từng đoạn đường

Theo dõi biến cục bộ, trường, mảng, alias, nullness, khoảng số, taint và giá trị trả về của callee. Đặc biệt tìm những chỗ **hợp hai nhánh** làm mất tương quan.

### Bước 5 — Viết `PC ∧ Error`

Ví dụ `PC=(flag=true)`, `Error=(x+y=0)`. Ghi rõ điều kiện nào đến từ code, điều kiện nào là **giả định của analyzer**.

### Bước 6 — Kiểm tra logic và ngữ nghĩa Java

Solver SAT/UNSAT/UNKNOWN, overflow, array bounds, short-circuit, exception, dispatch, heap và concurrency. Không kết luận dựa trên một mô hình toán học khác Java.

### Bước 7 — Dựng một witness có thể thực thi

Ghi tham số cụ thể, object graph, class runtime, dữ liệu DB/file, cấu hình, JDK và lộ trình gọi. Với race, ghi các bước đồng bộ/lịch cần xảy ra.

### Bước 8 — Tái hiện trên artifact phù hợp

Dùng test đơn vị/tích hợp hoặc môi trường kiểm thử được phép. Với bảo mật, chỉ thử trên hệ thống được ủy quyền và tránh dùng tài nguyên bên thứ ba không được phép.

### Bước 9 — Phân loại mức bằng chứng

Lỗi thật, cảnh báo có khả năng nhưng chưa xác minh, đường giả đã chứng minh, hoặc không đủ dữ liệu. Đừng dùng **“không tái hiện được trong 10 lần chạy”** làm chứng minh không tồn tại bug.

### Bước 10 — Sửa đúng nguyên nhân và giữ hồi quy

Nếu là bug: sửa logic và viết test **hành vi mong muốn**. Nếu là đường giả: cải thiện summary/config, giảm ambiguity hoặc ghi suppression có lý do và phạm vi. Giữ báo cáo để đối chiếu.

### Bảng thao tác nhanh

| Câu hỏi | Chứng cứ cần có |
|---|---|
| Đường trong CFG có khả thi không? | Ràng buộc nhánh đồng thời thỏa |
| Đầu vào SMT là thật hay trừu tượng? | Mapping từ model tới input/heap Java |
| Callee nào chạy? | Runtime type, call graph và dependency version |
| Có tác dụng phụ không được mô hình? | Method body/summary, heap và alias |
| Lỗi có xảy ra với cấu hình thực? | Feature flags, entry points và environment |
| Đã thực sự lỗi chưa? | Test/exception/trace hoặc chứng minh khả đạt đúng ngữ nghĩa |
| Có thể khép lại là false positive không? | Bằng chứng không có đường vi phạm trong phạm vi rule |

## 15. Kiểm thử JUnit 5: đối chiếu một đường giả và một phản ví dụ thật

Ví dụ dưới đây độc lập, có thể dùng trong dự án Java hỗ trợ **JUnit Jupiter (JUnit 5)**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

final class PathFeasibilityExample {
    static int safe(boolean flag) {
        int x = flag ? 0 : 1;
        int y = flag ? 1 : 0;
        return 10 / (x + y);
    }

    static int broken(boolean flag) {
        int x = flag ? 0 : 1;
        int y = flag ? 0 : 1;
        return 10 / (x + y);
    }
}

class PathFeasibilityTest {
    @Test
    void correlationMakesTheReportedZeroDenominatorSpurious() {
        assertEquals(10, PathFeasibilityExample.safe(true));
        assertEquals(10, PathFeasibilityExample.safe(false));
    }

    @Test
    void aConcreteInputTriggersARealBug() {
        assertThrows(
            ArithmeticException.class,
            () -> PathFeasibilityExample.broken(true)
        );
        assertEquals(5, PathFeasibilityExample.broken(false));
    }
}
```

**Cách đọc kết quả:**

- `safe` chỉ có một tham số kiểu `boolean` với hai giá trị, không có trạng thái ngoài, nên hai case ở test bao phủ **toàn bộ miền giá trị tham số của hàm thuần này**. Kết hợp suy luận số học ta có bằng chứng chắc chắn không có mẫu số 0 trong ví dụ này.
- `broken(true)` cho phản ví dụ cụ thể gây `ArithmeticException`.
- Test `assertThrows` ghi nhận **hành vi lỗi hiện có**, không phải mục tiêu sửa lỗi.

### Kiểm thử hồi quy sau khi sửa

Nếu hợp đồng mới là “mẫu số 0 phải được xử lý bằng một giá trị mặc định”, có thể sửa thành:

```java
static int fixed(boolean flag) {
    int x = flag ? 0 : 1;
    int y = flag ? 0 : 1;
    int denominator = x + y;
    if (denominator == 0) {
        return 0; // Chỉ là ví dụ hợp đồng mới.
    }
    return 10 / denominator;
}
```

Khi đó test hồi quy cần khẳng định `fixed(true)==0` nếu đây là **quy định nghiệp vụ chính thức**. Không nên chọn giá trị fallback chỉ nhằm làm scanner hết báo lỗi mà chưa có hợp đồng.

## 16. Phân biệt “không có witness” và “đã chứng minh không có witness”

Giả sử một tool thử 1000 đầu vào nhưng không tạo được `ArithmeticException`. Có ít nhất ba cách hiểu:

1. **Không có lỗi thật** theo thuộc tính đã định.
2. **Có lỗi nhưng chưa tìm trúng đầu vào**.
3. **Có lỗi theo môi trường khác**: data, dependency, flag, concurrency hoặc entry point khác.

Chạy nhiều test giúp tăng bằng chứng thực nghiệm, nhưng **không tương đương chứng minh không tồn tại đầu vào lỗi** cho chương trình tổng quát.

### Ba kết luận thường bị dùng nhầm

| Ghi chú trong báo cáo | Diễn giải nên dùng |
|---|---|
| **Confirmed violation** | Có bằng chứng khả thi đáng tin; nên ghi witness và phạm vi |
| **Possible violation** | Mô hình chưa loại trừ đường lỗi; có thể thật hoặc giả |
| **Infeasible trace** | Đường đang xét bị loại bởi ràng buộc đủ mạnh; không chứng minh mọi đường khác an toàn |
| **Unknown / incomplete** | Hết ngân sách, thiếu mô hình/callee, solver không kết luận; không diễn giải là an toàn |
| **Not reproduced** | Chưa chạy được lỗi trong các thử nghiệm đã thực hiện; chưa phải false positive |
| **Suppressed** | Cảnh báo được ẩn theo chính sách; trạng thái an toàn của mã không tự đổi |

### False negative cũng có liên quan

Bài này tập trung đường giả (*false positive*), nhưng đừng quên chiều ngược: nếu analyzer **loại một đường thực vì giả định quá lạc quan**, nó có thể gây **false negative**. Ví dụ dùng `Int` vô hạn thay `int` có tràn, bỏ qua alias hoặc tin summary “callee luôn non-null” sai. **Một mô hình ít cảnh báo chưa chắc đáng tin hơn** nếu nó bỏ sót hành vi thực.

## 17. Tình huống bảo mật: source-to-sink path và khả năng khai thác

Xét một thao tác JDBC:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class UserLookup {
    static void safeLookup(String rawId, Connection connection)
            throws SQLException {
        String sql = "SELECT name FROM users WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, rawId);
            try (var rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getString(1));
                }
            }
        }
    }
}
```

Ở đây `rawId` có thể là dữ liệu không tin cậy, nhưng `PreparedStatement` với bind tham số phù hợp **tách giá trị khỏi cú pháp SQL** cho placeholder này. Nếu một taint analyzer không mô hình đúng JDBC và chỉ thấy “input tới database”, nó có thể báo **possible injection** dù không có đường nối cú pháp SQL như rule yêu cầu.

Ngược lại, nếu code dùng:

```java
String sql = "SELECT name FROM users WHERE id = '" + rawId + "'";
```

rồi đưa `sql` tới `Statement.executeQuery(sql)`, đường dữ liệu **tainted-to-dynamic-SQL-sink** có cơ sở trong mã. Tuy nhiên cần phân biệt:

- **Có đường source-to-sink không an toàn theo rule**.
- **Có payload cụ thể làm thay đổi cú pháp truy vấn trong driver/database đang dùng không**.
- **Ứng dụng production có khả năng bị truy cập và tài khoản DB có quyền nào**.

Một finding đúng ở mức **flow rule** không tự chứng minh **đã khai thác thành công**. Một biện pháp network hoặc quyền hạn có thể giảm tác động mà không làm biến mất luồng dữ liệu không an toàn trong source.

**Quan trọng:** “solver SAT” cho đường taint không đồng nghĩa nó đã chứng minh được một exploit trên môi trường thực. Tính đúng phải đánh giá theo **thuộc tính bảo mật được phát biểu chính xác**.

## 18. Mẫu hồ sơ xác minh và cách gửi finding cho nhóm

Một hồ sơ ngắn nên đủ để người khác tái chạy hoặc bác bỏ đường đi:

```text
Finding ID / rule:
Thuộc tính vi phạm được định nghĩa:
Source location + commit + artifact:
Analyzer/rule profile và phạm vi:
Entry point / caller:
Các điều kiện nhánh trên path:
Đối tượng, mảng, trường và alias liên quan:
Method summary / dependency version:
Error condition:
PC ∧ Error: SAT / UNSAT / UNKNOWN / chưa chạy:
Model solver: concrete hay abstract:
Đầu vào thử nghiệm và trạng thái môi trường:
Lời gọi Java / command test / JUnit:
Kết quả JVM quan sát được:
Giải thích tính khả thi hoặc lý do đường giả:
Mức bằng chứng: confirmed / possible / infeasible / unknown:
Hành động: sửa mã / refine model / sửa config / triage:
Regression test hoặc suppression có lý do:
```

Lưu **chính xác bản build và công cụ** nếu muốn người khác tái hiện. Đừng ghi password, token, nội dung khách hàng hay payload nhạy cảm vào báo cáo được chia sẻ rộng. Với lỗi liên quan DB/file/network, dùng môi trường kiểm thử được phép và dữ liệu mẫu vô hại.

### Một ví dụ báo cáo đúng mức bằng chứng

```text
Rule: POSSIBLE_DIVIDE_BY_ZERO
Method: CorrelatedValues.alwaysTen(boolean)
Candidate: x=0, y=0 -> x+y=0
Origin: interval join of two branches
Concrete relation:
  flag=true  => x=0, y=1
  flag=false => x=1, y=0
Feasibility: UNSAT after restoring branch relationship
Classification: spurious abstract path (false positive for reachable /0)
Action: retain path relation / refine analysis
```

Ví dụ này **đã loại được chính đường ứng viên** nhờ phân tích đầy đủ hai giá trị `boolean`. Với phương thức phức tạp, loại một ứng viên chưa đủ kết luận toàn phương thức không có lỗi.

## 19. Bài tập tự kiểm tra

Hãy quyết định liệu có **đường chạy Java gây đúng lỗi được nêu** không. Đọc kỹ hợp đồng về phạm vi và đầu vào; nếu thiếu dữ kiện, câu trả lời là **cần xác minh thêm**, không phải tự đoán.

### Bài A — Đường mâu thuẫn

```java
static int a(int x) {
    if (x > 5 && x < 0) {
        int z = 0;
        return 10 / z;
    }
    return 1;
}
```

Có đường runtime nào đi đến phép chia không? Điều kiện đường đi là gì?

### Bài B — Mất tương quan

```java
static int b(boolean flag) {
    int a = flag ? 1 : 0;
    int c = flag ? 0 : 1;
    return 10 / (a + c);
}
```

Interval riêng lẻ `a,c∈[0,1]` có thể báo chia cho 0. Cảnh báo này có thể được bác bỏ thế nào?

### Bài C — Phản ví dụ thật

```java
static int c(boolean flag) {
    int a = flag ? 0 : 2;
    int b = flag ? 0 : 3;
    return 10 / (a + b);
}
```

Cho đầu vào cụ thể gây lỗi.

### Bài D — SAT của mô hình quá rộng

Solver tìm `x=0,y=0` từ ràng buộc `x,y∈[0,1]`, nhưng code thực buộc `x+y=1`. SAT có chứng minh lỗi Java không?

### Bài E — Java overflow

```java
static int e(int x) {
    if (x + 1 < x) {
        int z = 0;
        return 10 / z;
    }
    return 1;
}
```

Đầu vào nào khiến nhánh đúng trên Java `int`? Tại sao mô hình toán học có thể trả UNSAT sai?

### Bài F — Mảng và receiver null

```java
static int f(String[] a) {
    if (a == null || a.length == 0) return 0;
    return a[0].length();
}
```

Điều kiện guard chứng minh được những gì? Đầu vào nào vẫn gây NPE?

### Bài G — Hai đối tượng

```java
static int g() {
    Box x = new Box("a");
    Box y = new Box("bbb");
    x.text = null;
    return y.text.length();
}
```

Nếu analyzer báo NPE vì gộp hai đối tượng riêng thành cùng một heap node, là loại sai lệch nào?

### Bài H — Một đối tượng qua hai tên

```java
static int h() {
    Box x = new Box("a");
    Box y = x;
    y.text = null;
    return x.text.length();
}
```

Đây có phản ví dụ thật không? Analyzer bỏ mất alias có nguy cơ gì?

### Bài I — Dynamic dispatch

`Renderer.size(cleaner, raw)` trong phần 10 có thể nhận cả hai implementation. Nếu caller cụ thể truyền `new AlwaysSafeCleaner()`, có thể kết luận đường đến `NullReturningCleaner` không xảy ra cho **caller đó** không? Có thể suy rộng cho mọi caller của method không?

### Bài J — SAT/UNSAT/UNKNOWN

Solver trả **UNSAT** cho `PC∧Error` của một đường. Có thể nói “toàn ứng dụng không còn lỗi” không? Nếu trả UNKNOWN thì sao?

### Bài K — Feature flag

`maybeCrash(featureEnabled,count)` được phân tích với flag chưa biết. Một bản production có config luôn false. Việc bác bỏ warning ở **bản triển khai này** cần bằng chứng gì?

### Bài L — Không tái hiện được

Một cảnh báo race tồn tại trong báo cáo, nhưng chạy test 500 lần không thấy lỗi. Có đủ kết luận false positive không?

### Bài M — CEGAR

Một analyzer tạo candidate `(x=0,y=0)` từ interval join. Check feasibility trả UNSAT. Hai bước hợp lý tiếp theo trong CEGAR là gì?

### Bài N — Rule bảo mật

Một taint rule báo dữ liệu request đến SQL sink, nhưng ứng dụng dùng `PreparedStatement.setString` cho placeholder `?`. Có thể tự kết luận SQL injection không? Còn cần kiểm tra gì?

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | **Không**. `PC=(x>5)∧(x<0)` là **UNSAT**, nên không thể tới phép chia trong mã và phạm vi đã nêu. |
| **B** | Với `flag=true`, `a+c=1`; với `flag=false`, cũng bằng 1. Không có mẫu số 0. Interval mất quan hệ nhánh, tạo **spurious path**. |
| **C** | `flag=true` cho `a=0,b=0`, gây `ArithmeticException`. Đây là witness cụ thể. |
| **D** | **Không**. SAT đúng với mô hình trừu tượng nhưng `x=0,y=0` không tương thích quan hệ thực `x+y=1`. |
| **E** | `x=Integer.MAX_VALUE`; phép cộng `int` tràn thành số âm. Mô hình số nguyên không tràn không phản ánh Java. |
| **F** | Guard loại `a==null` và mảng rỗng ở đường tới `a[0]`; **không chứng minh `a[0]!=null`**. `new String[]{null}` gây NPE. |
| **G** | **False positive** đối với null dereference: hai `new` tạo hai đối tượng riêng; sửa `x.text` không ảnh hưởng `y.text`. |
| **H** | **Có NPE thật** vì `x==y`. Bỏ mất alias có thể tạo **false negative**. |
| **I** | Có thể loại đích `NullReturningCleaner` cho **lời gọi cụ thể** khi runtime type được chứng minh. Không thể tự loại cho mọi caller/interface open-world. |
| **J** | **Không**; UNSAT chỉ loại đường/hệ công thức được xét. UNKNOWN là thiếu kết luận, không phải SAFE hoặc BUG. |
| **K** | Cần xác minh effective runtime config, đường override flag, môi trường/cửa sổ triển khai và thuộc tính rule; không chỉ dựa default local. |
| **L** | **Không**. Không tái hiện được sau 500 lần chưa loại một lịch race hiếm. Cần xét happens-before, thread escape, alias và feasibility. |
| **M** | Tìm nguyên nhân mất precision (ví dụ quan hệ `x+y=1`), **tinh chỉnh abstraction**/giữ predicate, sau đó **phân tích lại**. |
| **N** | **Không tự động**. Cần kiểm tra sink đúng, cách bind tham số, query khác có nối chuỗi không và định nghĩa rule. Có thể là FP nếu model bỏ qua semantics JDBC, nhưng không chứng minh toàn hệ thống an toàn. |

## 20. Tổng kết và checklist trước khi đóng cảnh báo

Trước khi gắn nhãn một finding là lỗi thật hoặc false positive, hãy tự hỏi:

1. **Rule phát biểu điều gì?** Vi phạm runtime khả đạt, mẫu cú pháp, đường taint hay lỗ hổng khai thác được?
2. **Đường được báo là CFG path, abstract trace hay concrete trace?**
3. **Điều kiện đường đi có mâu thuẫn không?** Đã xét đồng thời mọi guard và ràng buộc đầu vào?
4. **Có mất tương quan sau join không?** Một cặp giá trị được solver gán có thể xuất hiện trong cùng lần chạy?
5. **`PC∧Error` được mã hóa đúng ngữ nghĩa Java không?** Overflow, null, array, exception, short-circuit?
6. **Heap/alias đúng không?** Hai tham chiếu cùng đối tượng thật hay chỉ cùng abstract object?
7. **Call graph/summary đủ đúng không?** Override runtime, dependency, method effect, nullness?
8. **Môi trường nào được xét?** Config, feature flag, entry point, files/DB/network, concurrent threads?
9. **SAT/UNSAT/UNKNOWN áp dụng cho hệ công thức nào?** Có khôi phục điều kiện bị xấp xỉ bỏ đi?
10. **Có witness cụ thể có thể chạy không?** Đầu vào, object graph, JDK, artifact, test và exception?
11. **Không tái hiện được có phải chỉ do thiếu coverage?** Test hữu hạn không chứng minh bất khả thi cho chương trình tổng quát.
12. **Nếu đường giả, đã biết abstraction nào cần tinh chỉnh chưa?** Có thể sửa model thay vì sửa source đúng.
13. **Nếu lỗi thật, test hồi quy kiểm tra hành vi mong muốn chưa?** Không giữ duy nhất test chỉ tái hiện bug cũ.
14. **Có lưu được báo cáo triage không?** Rule, commit, scope, solver/model và lý do phân loại cho người khác kiểm chứng.

**Ghi nhớ:** **Đường CFG** chỉ mô tả các cạnh cú pháp; **đường trừu tượng** có thể bao gồm trạng thái không đạt được; **đường khả thi** cần đầu vào và trạng thái phù hợp; **phản ví dụ thật** còn phải thực sự vi phạm thuộc tính đang kiểm. Một kết quả **SAT trong mô hình đã mất thông tin** chỉ tạo ứng viên, không tự bảo đảm một lỗi Java. Cách xác minh đáng tin là kết hợp **ràng buộc đường đi, ngữ nghĩa JVM, heap/call graph, môi trường và ca tái hiện**, rồi dùng **refinement** khi phát hiện đường giả thay vì biến mọi cảnh báo thành một bản sửa mã.
