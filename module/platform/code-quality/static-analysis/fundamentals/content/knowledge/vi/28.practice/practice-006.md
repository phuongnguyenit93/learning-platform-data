# Viết điều kiện đường đi và kiểm tra một phản ví dụ

## Mục tiêu thực hành

Trong bài này, bạn sẽ đi từ một đoạn Java có nhánh rẽ đến một phản ví dụ có thể chạy lại. Sau khi hoàn thành, bạn có thể:

- Đọc control-flow graph (CFG) và xác định đường đi dẫn tới câu lệnh cần kiểm tra.
- Viết **path condition** bằng cách kết hợp điều kiện nhánh, điều kiện phủ định và ràng buộc đầu vào.
- Cập nhật symbolic state khi biến được gán lại, khi có phép toán và khi lời gọi phương thức trả về.
- Chuyển một thuộc tính cần bảo đảm thành điều kiện phủ định để tìm đường vi phạm.
- Phân biệt đường đi **khả thi**, **không khả thi** và **chưa xác định**.
- Tìm một mô hình đầu vào thỏa path condition nhưng làm sai thuộc tính, sau đó kiểm chứng mô hình đó bằng Java.
- Nhận ra khi phép toán số nguyên, alias, exception hoặc giả định môi trường làm thay đổi semantics.
- Sửa lỗi và bổ sung regression test để giữ lại phản ví dụ.

Bài thuộc chương **Thực hành tổng hợp** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun nghiên cứu phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi và nguy cơ bảo mật; đồng thời rèn kỹ năng đọc cảnh báo, nhận diện false positive và tích hợp công cụ vào build, IDE, CI.

> **Mục tiêu của bài:** Không dừng ở câu “có vẻ có lỗi”. Hãy ghi được **đường đi**, **điều kiện của đường đi**, **thuộc tính bị vi phạm**, **giá trị đầu vào cụ thể** và **bằng chứng tái chạy**. Đó là một phản ví dụ có thể kiểm tra.

## 1. Bài toán: phần trăm có thể âm dù đầu vào hợp lệ

Xét hàm Java tính tỷ lệ công việc đã hoàn thành:

```java
public final class Progress {
    public static int percentage(int completed, int total) {
        if (total <= 0) {
            return 0;
        }

        if (completed < 0 || completed > total) {
            throw new IllegalArgumentException("Invalid progress");
        }

        return completed * 100 / total;
    }
}
```

Người viết đã kiểm tra:

- Total phải lớn hơn 0.
- Completed phải nằm trong khoảng từ 0 đến total.

Vì thế, người đọc có thể kỳ vọng kết quả nằm trong khoảng **0 đến 100**. Ta biểu diễn thuộc tính cần bảo đảm:

\[
0 \le percentage(completed,total) \le 100
\]

Nhưng kiểm tra đầu vào chưa đủ để chứng minh phép tính không tràn số. Trong Java, phép nhân hai giá trị int được tính bằng int; nếu kết quả toán học nằm ngoài miền biểu diễn, giá trị bị wrap theo arithmetic của kiểu 32-bit.

Một đầu vào có thể thỏa tất cả điều kiện đầu vào nhưng phép nhân vẫn overflow. Nhiệm vụ là tìm một đầu vào như vậy bằng path condition.

## 2. Từ câu lệnh Java đến control-flow graph

CFG biểu diễn các basic block và cạnh điều khiển giữa chúng. Với hàm trên, ta có thể rút gọn thành:

```text
             [Entry]
                |
                v
          [total <= 0 ?]
             /       \
          true       false
           |           |
           v           v
      [return 0] [completed < 0
                   || completed > total ?]
                     /          \
                  true          false
                   |              |
                   v              v
              [throw]       [multiply/divide]
                                  |
                                  v
                               [return]
```

Có ba đường điều khiển chính:

1. Total <= 0: trả về 0.
2. Total > 0 và điều kiện đầu vào thứ hai đúng: ném exception.
3. Total > 0 và điều kiện đầu vào thứ hai false: thực hiện phép nhân/chia rồi trả về.

Nếu muốn kiểm tra thuộc tính của giá trị trả về bình thường, đường thứ ba là đường cần tập trung. Hai đường còn lại không thực hiện phép tính đang nghi vấn.

### Basic block và cạnh nhánh

- **Basic block** là đoạn lệnh có một điểm vào và một điểm ra, không có nhánh rẽ giữa block.
- **Edge** là chuyển tiếp điều khiển từ block này sang block tiếp theo.
- **Branch condition** là biểu thức quyết định edge nào được chọn.
- **Path** là một chuỗi edge từ entry đến một điểm trong chương trình.

CFG thường không chứa đầy đủ giá trị biến. Để biết đường nào có thể chạy, analyzer phải kết hợp CFG với **symbolic state** và **path condition**.

## 3. Path condition là gì?

Path condition (PC) là biểu thức logic mô tả các điều kiện đầu vào cần đúng để một đường đi cụ thể được thực hiện.

Với đường trả về bình thường trong ví dụ:

1. Không đi vào nhánh total <= 0, nên cần total > 0.
2. Không đi vào nhánh exception, nên biểu thức completed < 0 OR completed > total phải false.

Phủ định của phép OR:

\[
\neg(A \lor B) = \neg A \land \neg B
\]

Do đó:

\[
\begin{aligned}
PC_{return} &=
 \neg(total \le 0) \\
 &\land \neg(completed < 0 \lor completed > total) \\
 &= total > 0 \\
 &\land completed \ge 0 \\
 &\land completed \le total
\end{aligned}
\]

Đây là **điều kiện đường đi**, chưa phải bằng chứng rằng kết quả trả về đúng. Nó chỉ mô tả miền đầu vào đi đến câu lệnh tính phần trăm.

### Quy tắc ghép điều kiện

| Cấu trúc | Điều kiện trên nhánh được chọn |
|---|---|
| if (c) vào nhánh then | PC AND c |
| if (c) vào nhánh else | PC AND NOT c |
| if (a && b) đi vào then | PC AND a AND b |
| if (a || b) đi vào then | PC AND (a OR b) |
| return sớm | Các điều kiện đã đi qua trước lệnh return |
| Ném exception | PC của đường tới lệnh throw |
| else if (b) sau if (a) | PC AND NOT a AND b |

Điều kiện của một đường là phép AND của tất cả nhánh đã chọn. Mỗi lần đi qua nhánh else, ta thêm phủ định của biểu thức nhánh tương ứng.

## 4. Viết path condition từng bước

Ta dùng ký hiệu:

- c: giá trị completed tại đầu hàm.
- t: giá trị total tại đầu hàm.
- PC0 = true: trước khi xét nhánh, mọi đầu vào đều được phép.

| Bước | Lệnh/nhánh | Điều kiện được thêm | Path condition |
|---|---|---|---|
| 0 | Entry | Không có | true |
| 1 | if (total <= 0) chọn false | t > 0 | t > 0 |
| 2 | if (completed < 0 OR completed > total) chọn false | c >= 0 AND c <= t | t > 0 AND c >= 0 AND c <= t |
| 3 | Tính c * 100 / t | Không có nhánh mới | Giữ nguyên PC |
| 4 | Return | Không có nhánh mới | t > 0 AND 0 <= c <= t |

Ta có thể viết ngắn:

\[
PC = t > 0 \land 0 \le c \land c \le t
\]

### Kiểm tra điều kiện có mâu thuẫn không

Ví dụ nếu một đường yêu cầu đồng thời:

\[
t > 0 \land t \le 0
\]

thì đường đó không thể xảy ra. Solver trả UNSAT cho path condition này.

Ngược lại, t > 0 AND 0 <= c <= t có nhiều nghiệm, nên chỉ riêng PC này là khả thi. Nhưng **khả thi không đồng nghĩa có lỗi**. Ta còn phải kết hợp nó với điều kiện vi phạm thuộc tính.

## 5. Từ thuộc tính cần bảo đảm đến điều kiện tìm lỗi

Ta muốn xác minh:

\[
P(c,t): 0 \le result \le 100
\]

Một cách tìm phản ví dụ là tìm đầu vào thỏa:

\[
PC \land \neg P(c,t)
\]

Vì:

\[
\neg(0 \le result \le 100)
\equiv result < 0 \lor result > 100
\]

Điều kiện tìm lỗi trở thành:

\[
\boxed{
PC \land (result < 0 \lor result > 100)
}
\]

Nếu solver tìm được nghiệm, đó là **ứng viên phản ví dụ**. Nếu solver chứng minh UNSAT trong mô hình đã chọn, không có phản ví dụ trong mô hình/phạm vi đó. Nếu solver trả UNKNOWN hoặc timeout, ta chưa có kết luận.

### Đừng quên định nghĩa result

Trong chương trình:

```java
int result = completed * 100 / total;
```

Biểu thức completed * 100 được tính bằng int, sau đó kết quả chia cho total cũng là phép chia số nguyên int.

Nếu mô hình hóa result bằng số nguyên toán học không giới hạn, ta sẽ vô tình thay đổi semantics Java và có thể bỏ lỡ overflow. Đây là điểm quan trọng khi chuyển code sang SMT hoặc symbolic execution.

## 6. Số nguyên Java: phép nhân có wrap

Java int là số nguyên có dấu 32-bit, miền giá trị:

\[
-2^{31} \le x \le 2^{31}-1
\]

Giá trị lớn nhất:

\[
2^{31}-1 = 2,147,483,647
\]

Trong khi đó, với:

- completed = 30,000,000
- total = 50,000,000

ta có:

\[
completed \times 100 = 3,000,000,000
\]

Giá trị toán học này vượt Integer.MAX_VALUE. Phép nhân int trong Java wrap về miền 32-bit:

\[
3,000,000,000 - 2^{32}
= -1,294,967,296
\]

Sau đó:

\[
-1,294,967,296 / 50,000,000 = -25
\]

Java chia số nguyên theo hướng cắt phần thập phân về 0, vì vậy kết quả là -25.

Đầu vào vẫn thỏa:

\[
50,000,000 > 0
\]

\[
0 \le 30,000,000 \le 50,000,000
\]

Nhưng kết quả -25 vi phạm thuộc tính 0 <= result <= 100.

<badge color="success">Phản ví dụ cụ thể</badge>

```text
completed = 30_000_000
total     = 50_000_000
path      = total > 0
            AND completed >= 0
            AND completed <= total
result    = -25
violation = result < 0
```

Điều này cho thấy kiểm tra biên đầu vào đúng vẫn có thể bỏ sót lỗi số học ở phần thân hàm.

## 7. Kiểm chứng phản ví dụ bằng Java

Không nên dừng ở mô hình solver. Hãy chạy giá trị cụ thể trên đúng implementation:

```java
public final class ProgressDemo {
    public static int percentage(int completed, int total) {
        if (total <= 0) {
            return 0;
        }
        if (completed < 0 || completed > total) {
            throw new IllegalArgumentException("Invalid progress");
        }
        return completed * 100 / total;
    }

    public static void main(String[] args) {
        int completed = 30_000_000;
        int total = 50_000_000;

        int result = percentage(completed, total);
        System.out.println(result);
    }
}
```

Kết quả mong đợi từ implementation lỗi:

```text
-25
```

### Phân biệt witness với exploit

Phản ví dụ chứng minh rằng:

- Có đầu vào cụ thể thỏa path condition.
- Chương trình thực thi theo đường đã nêu.
- Thuộc tính đã chọn bị vi phạm.

Nó **không tự chứng minh** người dùng ngoài hệ thống có thể điều khiển các giá trị đó trong production. Nếu muốn kết luận về khả năng khai thác, cần kiểm tra source/trust boundary, validation trước lời gọi, quyền gọi hàm và ngữ cảnh triển khai.

## 8. Cách solver biểu diễn số nguyên có dấu

Solver SMT thường có hai cách mô hình số nguyên khác nhau:

| Mô hình | Ngữ nghĩa | Có phù hợp trực tiếp với Java int không? |
|---|---|---|
| Mathematical integer (Int) | Không tràn, miền không giới hạn | Không, nếu phép toán có thể overflow |
| Bit-vector 32-bit (BitVec 32) | Phép toán trên đúng 32 bit | Phù hợp hơn với Java int |

Với bit-vector, phép nhân có thể được mô tả bằng bvmul; so sánh số có dấu dùng các phép signed comparison; chia số có dấu dùng phép signed division với semantics phù hợp.

Ví dụ **SMT-LIB minh họa** cho các biến 32-bit:

```lisp
(declare-const completed (_ BitVec 32))
(declare-const total (_ BitVec 32))

; Chọn đường return bình thường.
(assert (bvsgt total #x00000000))
(assert (bvsge completed #x00000000))
(assert (bvsle completed total))

; result = completed * 100 / total theo arithmetic 32-bit.
(define-fun result () (_ BitVec 32)
  (bvsdiv
    (bvmul completed #x00000064)
    total))

; Tìm phản ví dụ: result âm hoặc lớn hơn 100 theo signed order.
(assert
  (or
    (bvslt result #x00000000)
    (bvsgt result #x00000064)))

(check-sat)
(get-model)
```

Đây là mô hình minh họa, chưa phải harness hoàn chỉnh cho mọi Java bytecode. Cần xác minh solver hỗ trợ operator và quy tắc chia/overflow phù hợp; cần thêm điều kiện cho exception, input type và các lời gọi ngoài.

### Vì sao dùng mathematical integer có thể sai?

Nếu viết result = 100*c/t trên số nguyên toán học, với 0 <= c <= t và t > 0, ta có 0 <= result <= 100. Mô hình này không thấy overflow của c * 100.

Đây là **false negative do abstraction/mô hình số học không khớp semantics**. Một analyzer có thể chủ động dùng mathematical integer cho một số phân tích, nhưng khi đó phải bảo toàn hoặc kiểm tra riêng overflow.

## 9. Symbolic state: biến thay đổi thì path condition ra sao?

Path condition mô tả điều kiện của đường đi; symbolic state mô tả giá trị biểu tượng của biến tại điểm hiện tại.

Ví dụ:

```java
int x = input;
if (x > 10) {
    x = x - 3;
}
if (x < 0) {
    report();
}
```

Ở đầu:

\[
state_0: x_0 = input
\]

Đi vào nhánh đầu:

\[
PC_1: input > 10
\]

Sau phép gán:

\[
state_1: x_1 = input - 3
\]

Để đi vào nhánh thứ hai:

\[
PC_2: input > 10 \land input - 3 < 0
\]

Điều kiện này tương đương:

\[
input > 10 \land input < 3
\]

Không có giá trị nào thỏa mãn, nên đường gọi report() là **infeasible**.

### Dùng phiên bản biến (SSA) để tránh nhầm

Khi biến được gán lại, có thể đặt tên phiên bản:

- x0: giá trị ban đầu.
- x1: giá trị sau phép gán.
- x2: giá trị sau lần gán tiếp theo.

Việc này giúp ghi rõ mỗi điều kiện đang nói về giá trị nào. Nhiều IR của compiler/analyzer dùng dạng SSA hoặc một biểu diễn tương đương để đơn giản hóa data flow.

## 10. Short-circuit: && và || tạo nhiều đường nhỏ

Java đánh giá && và || theo short-circuit:

- Với a && b, nếu a false thì b không được đánh giá.
- Với a || b, nếu a true thì b không được đánh giá.

Ví dụ:

```java
if (user != null && user.isActive()) {
    return user.name().trim();
}
```

Đường vào thân if có:

\[
PC = user \ne null \land user.isActive() = true
\]

Nhưng điều đó **không chứng minh** user.name() khác null. Nếu name() có thể trả null, biểu thức trim() vẫn có thể ném NullPointerException.

Một phản ví dụ cho NPE ở trim() cần thỏa:

\[
user \ne null
\land user.isActive()
\land user.name() = null
\]

Điều kiện cuối chỉ hợp lệ nếu contract/mô hình của name() cho phép null. Nếu analyzer không biết contract, kết quả có thể là may-flow hoặc unknown.

### Viết nhánh else của short-circuit

Với if (a && b):

- Then: a AND b.
- Else: NOT a OR (a AND NOT b).

Với if (a || b):

- Then: a OR (NOT a AND b).
- Else: NOT a AND NOT b.

Khi chỉ quan tâm điều kiện logic và b không có side effect, có thể rút gọn tương ứng thành a AND b, NOT a OR NOT b, a OR b, NOT a AND NOT b. Khi b có side effect hoặc ném exception, thứ tự đánh giá cần được giữ trong CFG.

## 11. else if, early return và exception path

Ví dụ:

```java
static String label(int score) {
    if (score < 0) {
        throw new IllegalArgumentException();
    } else if (score < 50) {
        return "LOW";
    } else if (score < 80) {
        return "MEDIUM";
    }
    return "HIGH";
}
```

Path condition của từng kết quả:

| Kết quả | Path condition |
|---|---|
| Throw | score < 0 |
| LOW | score >= 0 AND score < 50 |
| MEDIUM | score >= 0 AND score >= 50 AND score < 80 |
| HIGH | score >= 0 AND score >= 50 AND score >= 80 |

Rút gọn:

- LOW: 0 <= score < 50.
- MEDIUM: 50 <= score < 80.
- HIGH: score >= 80.

Nếu cần chứng minh kết quả không null, ta phải kiểm tra cả các nhánh return và exception theo đúng thuộc tính đang xét. Không được bỏ qua nhánh throw nếu thuộc tính yêu cầu “không có exception” thay vì chỉ “giá trị trả về nằm trong miền”.

## 12. Vòng lặp: path condition có thể dài vô hạn

Với vòng lặp:

```java
int i = 0;
while (i < limit) {
    i++;
}
```

Một execution cụ thể có thể đi qua thân vòng lặp 0, 1, 2 hoặc nhiều lần. Path condition sau k lần lặp có dạng:

\[
limit > 0 \land \text{các điều kiện lặp đúng ở các bước trước}
\]

Đối với vòng lặp không có giới hạn rõ, số path có thể vô hạn. Analyzer thường dùng loop unrolling giới hạn, invariant, abstract interpretation với join/widening, symbolic execution có giới hạn path/depth hoặc SMT solving kết hợp summary/induction.

Một kết quả “không tìm thấy phản ví dụ trong 2 vòng unroll” **không chứng minh** không có phản ví dụ sau 3 vòng hoặc ở mọi số vòng.

### Ví dụ lỗi off-by-one

```java
static int lastIndex(int size) {
    int i = 0;
    while (i <= size) {
        i++;
    }
    return i - 1;
}
```

Nếu mục tiêu là chỉ số hợp lệ của mảng có size phần tử, miền hợp lệ là 0 đến size - 1. Nhưng khi size = 0, vòng lặp vẫn chạy một lần và trả về 0, không phải chỉ số hợp lệ. Điều kiện đầu vào và invariant cần nêu rõ size >= 0, và vòng lặp có thể phải là i < size.

## 13. Đường đi khả thi và không khả thi

Một chuỗi nhánh trong CFG có thể tồn tại về mặt cấu trúc nhưng không thể xảy ra với bất kỳ đầu vào nào.

Ví dụ:

```java
if (x > 10) {
    if (x < 5) {
        dangerous();
    }
}
```

Path condition:

\[
PC = x > 10 \land x < 5
\]

PC mâu thuẫn, nên đường đến dangerous() không khả thi.

### Ba kết quả của solver

| Kết quả | Ý nghĩa | Cách xử lý |
|---|---|---|
| **SAT** | Có ít nhất một mô hình thỏa constraints | Kiểm chứng witness và ngữ nghĩa |
| **UNSAT** | Không có mô hình trong encoding đã dùng | Đường không khả thi trong mô hình |
| **UNKNOWN/TIMEOUT** | Solver không kết luận được | Giữ trạng thái chưa xác định, không coi là an toàn |

UNSAT chỉ có ý nghĩa đối với **constraints và semantics đã encode**. Nếu model thiếu alias, reflection, environment hoặc overflow, kết luận không tự mở rộng sang toàn bộ chương trình thực.

## 14. Từ phản ví dụ biểu tượng đến witness cụ thể

Một symbolic execution engine có thể giữ biến đầu vào ở dạng symbol:

```text
completed = c
total = t

PC:
  t > 0
  c >= 0
  c <= t

Bad property:
  result < 0 OR result > 100
```

Solver tìm model, ví dụ:

```text
c = 30_000_000
t = 50_000_000
```

Để biến model thành witness đáng tin:

1. Kiểm kiểu dữ liệu: cả hai là Java int, không phải long.
2. Kiểm các điều kiện nhánh: total > 0, completed >= 0, completed <= total.
3. Tính từng phép toán theo Java semantics, kể cả overflow.
4. Chạy đúng method với đầu vào đó.
5. So output/exception với thuộc tính đã nêu.
6. Ghi lại commit, JDK, command và test.

Nếu model dùng giá trị không thể tạo trong môi trường thực (ví dụ input parser luôn giới hạn ở 0..1000), cần thêm constraint môi trường và giải lại. Nếu không có ràng buộc đó trong đề bài, không tự ý giả định nó tồn tại.

## 15. Sửa lỗi và chứng minh phản ví dụ không còn

Với ví dụ phần trăm, có thể ép phép nhân sang long trước khi nhân:

```java
public final class Progress {
    public static int percentage(int completed, int total) {
        if (total <= 0) {
            return 0;
        }
        if (completed < 0 || completed > total) {
            throw new IllegalArgumentException("Invalid progress");
        }

        long scaled = (long) completed * 100L;
        return (int) (scaled / total);
    }
}
```

Với đầu vào int, tích lớn nhất có độ lớn khoảng 2.15 × 10^11, nhỏ hơn Long.MAX_VALUE. Vì 0 <= completed <= total và total > 0, thương nằm trong khoảng 0..100, nên ép về int an toàn.

Một cách khác là dùng phép nhân có kiểm tra:

```java
long scaled = Math.multiplyExact((long) completed, 100L);
return (int) (scaled / total);
```

Ở đây Math.multiplyExact không cần thiết cho miền int đã chuyển sang long, nhưng hữu ích khi kiểu đầu vào là long và phép nhân có thể overflow.

Nếu cả hai đầu vào là long, ép sang long không giải quyết được mọi trường hợp. Có thể dùng Math.multiplyExact, kiểm tra giới hạn trước khi nhân hoặc BigInteger tùy yêu cầu.

### Xem lại path condition sau khi sửa

Path condition đầu vào không đổi:

\[
PC = total > 0 \land 0 \le completed \le total
\]

Nhưng biểu thức kết quả nay là:

\[
result =
 (long(completed) \times 100L) / total
\]

Trong miền PC:

\[
0 \le completed \times 100 \le total \times 100
\]

Vì completed là int và được chuyển sang long trước phép nhân, tích không overflow long. Chia số nguyên với total > 0 cho kết quả từ 0 đến 100.

Điều kiện phản ví dụ:

\[
PC \land (result < 0 \lor result > 100)
\]

không còn nghiệm trong mô hình kiểu dữ liệu đã mô tả. Sau đó vẫn cần regression test và kiểm tra các kiểu đầu vào thực tế.

## 16. Viết regression test giữ phản ví dụ

Một test JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

final class ProgressTest {
    @Test
    void percentageDoesNotOverflowForLargeValidInputs() {
        assertEquals(
                60,
                Progress.percentage(30_000_000, 50_000_000));
    }

    @Test
    void percentageAcceptsBoundaryValues() {
        assertEquals(0, Progress.percentage(0, 100));
        assertEquals(100, Progress.percentage(100, 100));
    }

    @Test
    void nonPositiveTotalReturnsZero() {
        assertEquals(0, Progress.percentage(0, 0));
        assertEquals(0, Progress.percentage(10, -1));
    }

    @Test
    void rejectsCompletedOutsideRange() {
        assertThrows(
                IllegalArgumentException.class,
                () -> Progress.percentage(-1, 10));
        assertThrows(
                IllegalArgumentException.class,
                () -> Progress.percentage(11, 10));
    }
}
```

Test quan trọng nhất là đầu vào cụ thể do phản ví dụ cung cấp. Các test biên giữ hành vi của nhánh khác để việc sửa overflow không vô tình làm hỏng validation.

### Property-based test

Với miền đầu vào:

\[
total > 0 \land 0 \le completed \le total
\]

thuộc tính mong đợi:

\[
0 \le percentage(completed,total) \le 100
\]

Có thể dùng property-based testing để sinh nhiều cặp completed/total, bao gồm giá trị lớn gần Integer.MAX_VALUE. Property test bổ sung độ rộng đầu vào; nó không thay thế việc lưu witness đã phát hiện.

## 17. Viết path condition khi có lời gọi phương thức

Ví dụ:

```java
static boolean allowed(User user) {
    return user != null && user.isEnabled();
}

static String displayName(User user) {
    if (allowed(user)) {
        return user.getName().trim();
    }
    return "unknown";
}
```

Nếu analyzer có body của allowed, nó có thể inline hoặc xây dựng summary:

\[
allowed(user) = (user \ne null) \land user.isEnabled()
\]

Đường vào trim() có:

\[
PC = user \ne null \land user.isEnabled()
\]

Nhưng vẫn cần điều kiện:

\[
user.getName() \ne null
\]

để tránh NPE tại trim().

Nếu không có body/summary của allowed, analyzer có thể chỉ biết một kết quả boolean chưa được liên kết với user != null. Khi đó đường đi có thể bị over-approximate. Model/contract phù hợp giúp tăng precision.

### Interprocedural summary

Một method summary có thể mô tả:

- Điều kiện trước khi gọi (precondition).
- Điều kiện sau khi trả về (postcondition).
- Giá trị trả về và quan hệ với tham số.
- Side effects lên field/heap.
- Exception có thể phát sinh.

Summary sai hoặc stale có thể làm path condition thiếu hoặc thừa điều kiện. Khi điều tra, cần xác minh summary có khớp method body và dependency revision không.

## 18. Alias và heap state: hai biến có thể trỏ cùng đối tượng

Ví dụ:

```java
final class Box {
    String value;
}

static int length(Box first, Box second) {
    first.value = "ready";
    if (second.value == null) {
        return 0;
    }
    return second.value.length();
}
```

Nếu first và second alias cùng một object, phép gán first.value = "ready" ảnh hưởng second.value. Nếu không alias, second.value có thể vẫn null.

Path condition cho nhánh second.value == null phụ thuộc:

- first == second hay không.
- Heap state trước/sau phép gán.
- Giá trị ban đầu của second.value.

Một analyzer bỏ qua alias có thể tạo đường giả hoặc bỏ sót đường thật. Khi viết PC cho heap, phải ghi **object identity và field state**, không chỉ tên biến.

## 19. Điều kiện môi trường và input validation

Ví dụ:

```java
int port = Integer.parseInt(config.get("port"));
if (port < 1 || port > 65535) {
    throw new IllegalArgumentException();
}
connect(port);
```

Đường tới connect(port) có:

\[
1 \le port \le 65535
\]

Nhưng nếu config.get("port") có thể null hoặc chuỗi không parse được, có các exception path trước nhánh kiểm tra.

Nếu config được bảo đảm bởi schema bên ngoài, đó là một **environment assumption**. Muốn loại exception path, analyzer cần model/contract hoặc chứng cứ validation ở caller.

Không thêm ràng buộc kiểu “port luôn hợp lệ” chỉ vì tài liệu vận hành nói vậy nếu code path đang phân tích không thực thi hoặc không kiểm chứng giả định đó.

## 20. Từ một finding đến một báo cáo phản ví dụ tốt

Một báo cáo có thể đọc và tái chạy nên chứa:

| Trường | Nội dung |
|---|---|
| Rule/property | Thuộc tính đang bị vi phạm |
| Entry point | Hàm/đường vào |
| Source/input | Biến đầu vào và nguồn dữ liệu |
| Path | Các nhánh đã chọn |
| Path condition | Biểu thức logic đầy đủ |
| Symbolic state | Giá trị biến tại điểm lỗi |
| Counterexample | Bộ giá trị cụ thể |
| Semantics | Kiểu dữ liệu, overflow, null, exception, alias |
| Sink/failure point | Câu lệnh hoặc biểu thức gây lỗi |
| Expected vs actual | Thuộc tính mong đợi và kết quả thực tế |
| Reproduction | Test/lệnh chạy lại |
| Limits | Assumptions, model và phần chưa được kiểm |

### Mẫu báo cáo

```text
Property:
  0 <= percentage(completed, total) <= 100

Path:
  total <= 0                         -> false
  completed < 0 OR completed > total -> false
  return completed * 100 / total

Path condition:
  total > 0
  completed >= 0
  completed <= total

Counterexample:
  completed = 30_000_000
  total = 50_000_000

Java int evaluation:
  completed * 100 = -1_294_967_296 after 32-bit wrap
  result = -25

Violation:
  result < 0

Reproduction:
  Progress.percentage(30_000_000, 50_000_000)
```

## 21. Những lỗi thường gặp khi tự viết path condition

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Quên phủ định nhánh else | PC mô tả sai đường đã chọn | Thêm NOT condition |
| Dùng OR thay cho AND giữa các nhánh nối tiếp | Đường phải thỏa tất cả nhánh đã đi qua | Ghép các điều kiện bằng AND |
| Bỏ điều kiện short-circuit | Có thể đánh giá biểu thức chưa được thực thi | Giữ thứ tự CFG và điều kiện đánh giá |
| Không đổi symbolic state sau assignment | Dùng giá trị biến cũ ở câu lệnh sau | Đặt version mới hoặc thay thế biểu thức |
| Bỏ exception edge | Mất đường ném exception/NPE/arithmetic exception | Mô hình hóa exception theo mục tiêu |
| Coi mọi đường CFG là khả thi | Có thể có constraints mâu thuẫn | Kiểm SAT/UNSAT |
| Dùng số nguyên toán học cho Java int | Bỏ qua overflow | Dùng bit-vector hoặc kiểm tra overflow riêng |
| Bỏ alias | Heap state có thể sai | Theo dõi points-to/object identity |
| Coi UNKNOWN là UNSAT | Biến giới hạn solver thành kết luận an toàn | Giữ trạng thái chưa xác định |
| Tin model mà không chạy lại | Có thể sai kiểu hoặc semantics | Concrete validation bằng test |

## 22. Quy trình thực hành có thể áp dụng cho finding khác

Khi nhận một cảnh báo từ analyzer:

1. **Chốt thuộc tính:** Null không được dereference? Resource phải được đóng? Dữ liệu không tin cậy không được tới sink?
2. **Chọn điểm bắt đầu:** Entry point, source hoặc method chứa nhánh.
3. **Dựng CFG tối thiểu:** Chỉ giữ các block liên quan đến đường lỗi.
4. **Viết symbolic state:** Ghi giá trị đầu vào và các phép gán.
5. **Ghép path condition:** Thêm điều kiện của từng nhánh được chọn.
6. **Mô hình hóa semantics:** Integer width, signedness, null, exception, alias, method summary.
7. **Phủ định thuộc tính:** Tạo công thức tìm lỗi.
8. **Kiểm tính khả thi:** Solver hoặc suy luận logic.
9. **Lấy witness:** Chuyển model thành input cụ thể.
10. **Tái chạy:** Dùng test hoặc harness với đúng phiên bản code.
11. **Phân loại:** True positive, false positive, incomplete/unknown hoặc out of scope.
12. **Sửa và hồi quy:** Thêm test để witness không còn tái xuất hiện.

### Câu hỏi khi không tìm được witness

- PC có tự mâu thuẫn không?
- Có bỏ nhánh exception/short-circuit không?
- Có dùng nhầm kiểu dữ liệu không?
- Có thiếu source/sink hoặc method summary không?
- Có ràng buộc môi trường nào đang bị bỏ sót?
- Solver trả UNSAT hay UNKNOWN/TIMEOUT?
- Analyzer có giới hạn depth/path/context không?

Không tìm được witness có thể là dấu hiệu FP, nhưng cũng có thể do mô hình chưa đủ hoặc solver chưa kết luận.

## 23. Bài tập thực hành

Với mỗi bài, hãy viết:

1. Đường đi cần xét.
2. Path condition.
3. Thuộc tính cần bảo đảm.
4. Công thức phản ví dụ (PC AND NOT property).
5. Nếu có thể, một witness cụ thể hoặc lý do chưa thể kết luận.

### Bài A — Nhánh đơn

```java
static int absLike(int x) {
    if (x >= 0) {
        return x;
    }
    return -x;
}
```

Kiểm tra thuộc tính: kết quả luôn không âm. Viết PC của nhánh else và tìm một phản ví dụ nếu có, xét Java int.

### Bài B — Hai điều kiện nối tiếp

```java
static int read(int[] values, int index) {
    if (values == null) {
        return -1;
    }
    if (index < 0 || index > values.length) {
        return -1;
    }
    return values[index];
}
```

Viết PC tới lệnh truy cập mảng. Xác định điều kiện còn thiếu để không có ArrayIndexOutOfBoundsException.

### Bài C — Short-circuit

```java
if (user != null && user.getName() != null) {
    return user.getName().trim();
}
```

Viết PC của nhánh then. Có thể phát sinh NPE ở đâu nếu getName() có side effect hoặc trả các giá trị khác nhau giữa hai lần gọi?

### Bài D — Điều kiện mâu thuẫn

```java
if (x > 20) {
    if (x <= 20) {
        sink();
    }
}
```

Viết PC tới sink() và phân loại SAT/UNSAT.

### Bài E — Overflow

```java
static int scale(int value) {
    if (value >= 0 && value <= 50_000_000) {
        return value * 100;
    }
    throw new IllegalArgumentException();
}
```

Kiểm tra thuộc tính: kết quả không âm. Tìm một giá trị hợp lệ gây overflow.

### Bài F — Chia cho zero

```java
static int ratio(int numerator, int denominator) {
    if (denominator < 0) {
        return 0;
    }
    return numerator / denominator;
}
```

Viết PC tới phép chia. Điều kiện nào còn thiếu để tránh ArithmeticException?

### Bài G — Early return

```java
static String category(int age) {
    if (age < 0) {
        return "INVALID";
    }
    if (age < 18) {
        return "MINOR";
    }
    return "ADULT";
}
```

Viết PC cho ba kết quả và kiểm tra chúng có giao nhau không.

### Bài H — Alias

```java
static String read(Box a, Box b) {
    a.value = "ok";
    if (b.value == null) {
        return "empty";
    }
    return b.value;
}
```

Nếu a == b, nhánh b.value == null có khả thi sau phép gán không? Nếu không biết alias, analyzer nên biểu diễn điều gì?

### Bài I — Vòng lặp

```java
static int sum(int n) {
    int total = 0;
    for (int i = 0; i <= n; i++) {
        total += i;
    }
    return total;
}
```

Nêu invariant phù hợp và một rủi ro overflow của total. Vì sao chỉ unroll vài vòng không chứng minh an toàn cho mọi n?

### Bài J — Phản ví dụ và ground truth

Một solver tìm được model cho path condition nhưng test harness không tái hiện finding. Hãy nêu ít nhất năm điều cần kiểm tra trước khi gắn nhãn false positive.

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | Nhánh else có x < 0. Với x = Integer.MIN_VALUE, -x vẫn là Integer.MIN_VALUE do overflow, vi phạm kết quả không âm. |
| **B** | PC tới access: values != null AND index >= 0 AND index <= values.length. Còn thiếu index < values.length; khi index == length sẽ out of bounds. |
| **C** | PC then theo biểu thức là user != null AND getName() != null ở lần gọi thứ nhất. Nếu getName() có side effect hoặc không ổn định, lần gọi thứ hai có thể null; lưu kết quả vào local rồi kiểm tra một lần. |
| **D** | x > 20 AND x <= 20, mâu thuẫn nên UNSAT; đường đến sink không khả thi theo semantics số nguyên thông thường. |
| **E** | PC là 0 <= value <= 50_000_000. value = 30_000_000 làm tích toán học 3 tỷ vượt Integer.MAX_VALUE, wrap thành số âm. |
| **F** | PC tới phép chia là denominator >= 0. Còn thiếu denominator != 0; khi denominator bằng 0 sẽ ném ArithmeticException. |
| **G** | INVALID: age < 0; MINOR: age >= 0 AND age < 18; ADULT: age >= 0 AND age >= 18. Các miền loại trừ nhau và bao phủ mọi int. |
| **H** | Nếu a == b, sau phép gán b.value là "ok", nhánh null không khả thi. Nếu không biết alias, cần giữ hai khả năng: may-alias và no-alias hoặc dùng points-to abstraction. |
| **I** | Invariant: i >= 0, total = 0 + 1 + ... + (i-1) trước lần kiểm tra tiếp theo. Tổng có thể overflow int khi n đủ lớn. Unroll hữu hạn không bao phủ mọi số vòng lặp. |
| **J** | Kiểm đúng commit/working tree, kiểu đầu vào, build artifact, JDK, classpath, source/sink model, solver semantics, path constraints, môi trường và test harness có thực thi đúng method không. Model không tái hiện chưa đủ để kết luận FP. |

## 24. Checklist khi nộp một phản ví dụ

Trước khi báo cáo, hãy xác nhận:

- [ ] Thuộc tính cần bảo đảm được viết rõ.
- [ ] Đã chọn đúng đường trong CFG.
- [ ] Mỗi nhánh được thêm điều kiện đúng chiều.
- [ ] Assignment và symbolic state được cập nhật.
- [ ] Short-circuit và exception semantics được giữ.
- [ ] Kiểu số học Java được mô hình đúng, kể cả overflow.
- [ ] Alias, heap và method summary được xem xét khi liên quan.
- [ ] Solver status là SAT/UNSAT/UNKNOWN rõ ràng.
- [ ] Witness thỏa toàn bộ path condition.
- [ ] Witness chạy được trên implementation tương ứng.
- [ ] Expected và actual được so sánh theo thuộc tính.
- [ ] Regression test giữ lại witness.
- [ ] Assumptions và giới hạn được ghi rõ.

**Ghi nhớ:** Một phản ví dụ có sức thuyết phục là một chuỗi có thể kiểm tra: **CFG → path condition → phủ định thuộc tính → witness → chạy lại → regression test**. Đường đi phải thỏa mọi nhánh đã chọn; witness phải tuân theo đúng semantics Java; và kết luận chỉ được áp dụng trong phạm vi model, input và môi trường đã xác minh.
