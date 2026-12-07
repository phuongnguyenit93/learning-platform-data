# Suy luận đúng đắn bằng bất biến và quy nạp

Đệ quy giúp mô tả một bài toán theo **các bài toán nhỏ hơn cùng dạng**. Nhưng một chương trình đệ quy trông tự nhiên, thậm chí chạy đúng trên vài ví dụ, vẫn có thể sai: thiếu trường hợp cơ sở, giảm kích thước không đủ, dùng một accumulator với ý nghĩa không rõ ràng hoặc đưa kết quả của bài toán con vào công thức sai. Để tin một thuật toán đệ quy, ta cần một **lập luận đúng đắn** dựa trên đặc tả, quy nạp và bất biến.

Bài thuộc chương **Đệ quy** của module **FUNCTIONAL_PROGRAMMING**. Module hướng tới tư duy lập trình hàm ở mức mô hình ngôn ngữ: hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, suy luận về tác dụng phụ và các khái niệm Functor/Monad. Ở đây, ta xem đệ quy là **định nghĩa của một phép tính và một cách triển khai nó**, rồi kiểm tra từng bước xem kết quả có đúng với ý nghĩa toán học của phép tính ấy không.

**Mục tiêu học tập:** Phân biệt đúng đắn bộ phận và đúng đắn toàn phần; nêu tiền điều kiện/hậu điều kiện; lập chứng minh quy nạp thường và quy nạp cấu trúc; tìm bất biến cho hàm có accumulator; xác định độ đo giảm để chứng minh dừng; suy luận về đệ quy trên List, cây và tìm kiếm nhị phân; nhận diện giới hạn của Java 17 như tràn số và `StackOverflowError`; thiết kế property/regression tests để củng cố những giả định của chứng minh.

> **Ý quan trọng:** Một chứng minh đệ quy có hai nghĩa vụ riêng: **(1) lời giải nhỏ hơn đúng thì bước hiện tại cho kết quả đúng**, và **(2) những lời gọi nhỏ hơn thực sự tiến tới trường hợp cơ sở**. Một bất biến giúp ta gắn trạng thái trung gian như `index`, `accumulator` hoặc khoảng tìm kiếm với **đặc tả ban đầu**.

## 1. “Chạy ra kết quả” chưa đồng nghĩa “đúng”

Xét hàm tính tổng từ 1 tới `n`:

~~~java
static long sumTo(long n) {
    if (n == 0) {
        return 0;
    }
    return n + sumTo(n - 1);
}
~~~

Nhìn thoáng qua, hàm này phù hợp công thức \(S(n)=n+S(n-1)\). Nhưng nếu gọi `sumTo(-1)`, chuỗi tham số có thể đi:

~~~text
-1 -> -2 -> -3 -> ... 
~~~

và không tới 0 theo quy tắc tính toán thông thường. Nếu `n` quá lớn, phép cộng `long` có thể tràn hoặc ngăn xếp có thể hết chỗ trước khi tới base case.

Một lập luận về tính đúng không thể bỏ qua câu hỏi **hàm được định nghĩa trên miền nào**.

Ta bắt đầu bằng đặc tả:

\[
S(n)=\sum_{k=1}^{n} k,\quad n\in\mathbb{N}_0.
\]

Quy ước \(S(0)=0\). Đặc tả trên chỉ nhắc tới **số tự nhiên không âm**, trong khi kiểu `long` của Java còn biểu diễn số âm và có giới hạn. Có ba việc khác nhau:

1. **Đúng toán học:** công thức đệ quy tính \(S(n)\) với mọi \(n\ge0\).
2. **Đúng theo hợp đồng Java:** hàm từ chối input không hợp lệ và không tràn trên miền được hỗ trợ.
3. **Khả năng thực thi:** JVM có đủ stack, thời gian và bộ nhớ để xử lý input được chấp nhận.

Đừng dùng kết quả đúng của ba test `n=0,1,3` làm bằng chứng cho cả ba việc.

## 2. Tiền điều kiện, hậu điều kiện và bất biến

Một cách diễn đạt tính đúng là **hợp đồng** (*contract*):

- **Tiền điều kiện** (*precondition*): những điều phải đúng trước khi bắt đầu.
- **Hậu điều kiện** (*postcondition*): khi lời gọi kết thúc bình thường, kết quả phải thỏa điều gì.
- **Bất biến** (*invariant*): mệnh đề luôn đúng tại các điểm được quy ước trong tiến trình tính toán.

Ví dụ với tổng:

~~~text
Precondition: n >= 0, nằm trong miền triển khai hỗ trợ.
Postcondition: result = 0 + 1 + ... + n.
Invariant: nếu dùng accumulator, acc là tổng phần đã xử lý.
~~~

Ta thường viết ký hiệu Hoare:

\[
\{P\}\;\operatorname{program}\;\{Q\},
\]

trong đó \(P\) là tiền điều kiện và \(Q\) là hậu điều kiện. Một bộ ba Hoare đơn lẻ thường diễn đạt **đúng đắn bộ phận**: nếu chương trình kết thúc bình thường từ trạng thái thỏa \(P\), kết quả thỏa \(Q\). Muốn nói **đúng đắn toàn phần**, phải chứng minh thêm **chương trình kết thúc** từ trạng thái thỏa tiền điều kiện.

Trong một hàm thuần, bất biến có thể xuất hiện như **quan hệ giữa tham số các lời gọi và bài toán gốc**. Nó không chỉ dành cho vòng lặp có biến mutable.

## 3. Đúng đắn bộ phận và đúng đắn toàn phần

Một thuật toán có thể thỏa mệnh đề “nếu nó trả về thì kết quả đúng”, nhưng lại không bao giờ trả về. Vì vậy cần phân biệt:

| Tính chất | Câu hỏi | Ví dụ lỗi |
| --- | --- | --- |
| Đúng đắn bộ phận (*partial correctness*) | Nếu trả về bình thường, giá trị có đúng? | Cộng sai một phần tử |
| Kết thúc (*termination*) | Mọi input hợp lệ có tới base case? | Gọi lại với cùng `n` |
| Đúng đắn toàn phần (*total correctness*) | Vừa kết thúc vừa trả kết quả đúng? | Thiếu guard cho `n < 0` |
| An toàn khi triển khai | Có tràn số, stack, resource issue? | `long` wrap; stack bị tràn |

Với cùng một thuật toán toán học, hai implementation có thể khác độ an toàn. Java không có tối ưu đệ quy đuôi được bảo đảm bởi ngôn ngữ/JVM. Do đó, dù đã chứng minh một lời gọi giảm kích thước, **chứng minh dừng trên số học lý tưởng chưa chứng minh JVM đủ stack cho mọi `n` mà kiểu `int` cho phép**.

Khi đặc tả trong phạm vi Java, nên nêu ranh giới như `0 <= n <= 100` để dùng đệ quy như bài học, hoặc dùng thuật toán lặp/cấu trúc phù hợp với input lớn.

## 4. Ba mảnh ghép của chứng minh quy nạp

Với thuật toán đệ quy dựa trên số tự nhiên, chứng minh thường theo khuôn:

1. **Trường hợp cơ sở:** Chứng minh kết quả đúng khi kích thước nhỏ nhất, thường `n=0` hoặc `n=1`.
2. **Giả thuyết quy nạp:** Giả sử lời giải cho bài toán nhỏ hơn đã đúng.
3. **Bước quy nạp:** Dựa trên kết quả đúng của bài toán con, chứng minh công thức kết hợp tạo kết quả đúng cho bài toán đang xét.

Ví dụ tổng:

\[
S(0)=0,\qquad S(n)=n+S(n-1), \ n>0.
\]

- **Cơ sở:** Với \(n=0\), trả 0, đúng theo tổng rỗng.
- **Giả thuyết:** Giả sử `sumTo(n-1)` trả \(\sum_{k=1}^{n-1}k\).
- **Bước:** `n + sumTo(n-1)` bằng \(\sum_{k=1}^{n}k\).

Không có điểm nào trong lập luận này cho phép suy ra `sumTo(-2)` đúng, vì giả thuyết chỉ áp dụng trên miền đã chọn.

### Vì sao “nó gọi lại chính nó” chưa phải chứng minh?

Viết:

~~~java
return n + sumTo(n - 1);
~~~

chỉ bày tỏ **ý định phân rã bài toán**. Ta vẫn phải xác minh:

- `sumTo(n-1)` có đầu vào thỏa tiền điều kiện.
- Bài toán con thực sự **nhỏ hơn** theo một độ đo có nền tảng tốt.
- Tổ hợp `n + kết quả-con` đúng công thức đặc tả.
- Base case trả đúng giá trị trung lập.
- Kiểu số/implementation không phá ngữ nghĩa giả định.

## 5. Chứng minh toán học cho tổng n số tự nhiên

Định nghĩa:

\[
S(n)=\sum_{k=1}^{n}k,\qquad S(0)=0.
\]

Thuật toán:

~~~text
sum(0) = 0
sum(n) = n + sum(n-1), nếu n > 0
~~~

**Mệnh đề:** \(\forall n\in\mathbb{N}_0,\;\operatorname{sum}(n)=S(n)\).

**Chứng minh bằng quy nạp:**

**Bước cơ sở \(n=0\):**

\[
\operatorname{sum}(0)=0=S(0).
\]

**Bước quy nạp:** Lấy \(n>0\). Giả sử:

\[
\operatorname{sum}(n-1)=S(n-1)=\sum_{k=1}^{n-1}k.
\]

Khi đó:

\[
\begin{aligned}
\operatorname{sum}(n)
&=n+\operatorname{sum}(n-1)\\
&=n+\sum_{k=1}^{n-1}k\\
&=\sum_{k=1}^{n}k\\
&=S(n).
\end{aligned}
\]

Mệnh đề đúng cho mọi \(n\ge0\), với điều kiện ý nghĩa toán học không có tràn và các lời gọi thực sự dừng.

Chứng minh **kết thúc** độc lập: với `n>0`, lời gọi tiếp có `n-1>=0` và nhỏ hơn `n`. Dãy giảm nghiêm ngặt trong tập số tự nhiên không thể giảm mãi; cuối cùng tới 0.

### Một implementation Java 17 có miền rõ

~~~java
static long sumSmall(int n) {
    if (n < 0 || n > 100) {
        throw new IllegalArgumentException(
                "Bài demo chỉ nhận n trong [0,100]");
    }
    return sumNonNegative(n);
}

private static long sumNonNegative(int n) {
    if (n == 0) {
        return 0L;
    }
    return Math.addExact(
            (long) n, sumNonNegative(n - 1));
}
~~~

Lựa chọn giới hạn 100 là **ràng buộc thực hành**, không phải giới hạn toán học của phép cộng. Nó tránh độ sâu lớn và đảm bảo tổng không tràn `long` trong miền đã nhận. Không suy từ đó rằng mọi JVM đều có một độ sâu stack cố định; giới hạn phù hợp phụ thuộc môi trường thực thi.

## 6. Bất biến của tham số và độ đo giảm

Đệ quy thường có **hai loại mệnh đề khác nhau**:

- **Bất biến miền:** Mọi lời gọi trung gian còn thỏa điều kiện `n>=0`.
- **Độ đo giảm** (*ranking function / variant*): Một đại lượng không âm giảm nghiêm ngặt trên mỗi nhánh đệ quy.

Với `sumNonNegative(n)`:

\[
I(n):n\ge0,\qquad \mu(n)=n.
\]

Nếu `n>0`, lời gọi tiếp nhận `n-1`:

\[
\mu(n-1)=\mu(n)-1<\mu(n).
\]

Ở cơ sở `n=0`, thuật toán trả về không gọi đệ quy nữa. Suy ra thuật toán kết thúc trên miền số tự nhiên không âm theo mô hình lý tưởng.

### Một lỗi phổ biến: có base case nhưng không tiến tới nó

~~~java
// Sai: mọi n>0 gọi lại cùng tham số.
static int broken(int n) {
    if (n == 0) {
        return 0;
    }
    return 1 + broken(n);
}
~~~

Base case `n==0` tồn tại, nhưng biến đo `n` **không giảm**. Từ `n=5` thuật toán không tiến tới cơ sở.

Một lỗi khác:

~~~java
// Sai với n>0 nếu nhánh này tăng n:
static int wrongDirection(int n) {
    if (n == 0) {
        return 0;
    }
    return 1 + wrongDirection(n + 1);
}
~~~

Số dòng code và việc thấy từ khóa `return` không chứng minh được dừng.

## 7. Quy nạp mạnh khi có nhiều lời gọi con

Không phải thuật toán nào cũng gọi với duy nhất `n-1`. Fibonacci có hai lời gọi:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2)\ (n\ge2).
\]

~~~java
static long fibSmall(int n) {
    if (n < 0 || n > 40) {
        throw new IllegalArgumentException(
                "Bài demo nhận n trong [0,40]");
    }
    return fibRec(n);
}

private static long fibRec(int n) {
    if (n <= 1) {
        return n;
    }
    return Math.addExact(
            fibRec(n - 1),
            fibRec(n - 2));
}
~~~

Một chứng minh **quy nạp mạnh** có giả thuyết: mọi `k<n` đã cho giá trị đúng. Với `n>=2`, hai đầu vào `n-1`, `n-2` đều nhỏ hơn `n` và không âm; áp dụng giả thuyết cho cả hai rồi cộng.

**Độ đo giảm:** Mỗi nhánh đệ quy đều giảm `n` ít nhất một đơn vị và `n` không âm, nên mọi nhánh hữu hạn. Tuy nhiên số lời gọi tăng rất nhanh, khoảng bậc mũ với implementation naive; **tính đúng và tính hiệu quả là hai bài toán khác nhau**.

### Quy nạp mạnh không có nghĩa có thể bỏ case cơ sở

Nếu chỉ có `if(n==0) return 0` mà quên `n==1`, `fibRec(1)` sẽ gọi `fibRec(-1)`. Với nhiều nhánh, cần chứng minh **tất cả** lời gọi con vẫn trong miền, và **mọi** base case cần thiết đều có.

## 8. Giai thừa: chứng minh quy nạp và tràn số

Đặc tả:

\[
0!=1,\qquad n!=n\cdot(n-1)!\quad(n>0).
\]

Với số tự nhiên, chứng minh đúng là trực tiếp từ định nghĩa đệ quy:

~~~java
static long factorialLong(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException(
                "Chỉ nhận n trong [0,20]");
    }
    if (n == 0) {
        return 1L;
    }
    return Math.multiplyExact(
            (long) n, factorialLong(n - 1));
}
~~~

- Base case `0! = 1`, **không phải 0**.
- Nếu lời gọi `factorialLong(n-1)` trả \((n-1)!\), thì nhân `n` cho đúng \(n!\).
- Độ đo `n` giảm tới 0.
- `20!` nằm trong phạm vi `long` có dấu; `21!` vượt phạm vi đó, nên giới hạn 20 là một lựa chọn bảo đảm không tràn cho phép tính factorial trên `long`.
- Với `n<0`, không dùng cùng định nghĩa này; hàm từ chối input.

Nếu muốn tính số lớn hơn, `BigInteger` giúp tránh tràn `long` nhưng **không làm biến mất chi phí bộ nhớ/stack**:

~~~java
import java.math.BigInteger;

static BigInteger factorialBig(int n) {
    if (n < 0 || n > 100) {
        throw new IllegalArgumentException(
                "Bài đệ quy giới hạn n <= 100");
    }
    return factBigRec(n);
}

private static BigInteger factBigRec(int n) {
    if (n == 0) {
        return BigInteger.ONE;
    }
    return BigInteger.valueOf(n)
            .multiply(factBigRec(n - 1));
}
~~~

`BigInteger` bất biến: `multiply` tạo ra giá trị kết quả mới. Hàm không sửa trạng thái bên ngoài, thuận tiện để suy luận. Giới hạn 100 của bản demo nhằm giữ độ sâu và chi phí thực hành ở mức nhỏ, không phải giới hạn của `BigInteger` nói chung.

## 9. Khi nào một bất biến cần mạnh hơn “tham số không âm”?

Với một hàm nhận **accumulator**, việc chỉ biết `remaining>=0` không đủ để chứng minh kết quả cuối. Ta cần biết accumulator đã **đại diện phần nào của bài toán**.

Ví dụ tính tổng danh sách `xs` bằng một hàm mang hai tham số:

~~~text
sumFrom(xs, index, acc)
~~~

Bất biến cần mô tả:

\[
acc=\sum_{k=0}^{index-1}xs[k].
\]

Nếu luôn giữ đúng quan hệ này, khi `index=xs.length` ta suy ra:

\[
acc=\sum_{k=0}^{xs.length-1}xs[k],
\]

chính là đặc tả cuối.

Một cách nhìn tương đương, linh hoạt hơn khi bắt đầu với accumulator ban đầu bất kỳ:

\[
acc+\sum_{k=index}^{n-1}xs[k]
=\text{tổng mục tiêu không đổi}.
\]

Đây là ý tưởng **bảo toàn một biểu thức qua từng lời gọi**. Khi biến thể tăng `index` và acc tăng giá trị phần tử tương ứng, hai thành phần thay đổi đối nghịch nhưng tổng vẫn như cũ.

Ở phần sau, ta sẽ viết code và chứng minh bất biến theo từng bước, thay vì chỉ ghi “acc là tổng tới hiện tại” mà không chỉ rõ khoảng chỉ số.

## 10. Chứng minh thuật toán tổng dùng accumulator

Một cách cài đặt đệ quy khác là mang theo kết quả một phần:

~~~java
import java.util.Objects;

static long sumArray(int[] xs) {
    Objects.requireNonNull(xs, "xs");
    return sumFrom(xs, 0, 0L);
}

private static long sumFrom(
        int[] xs,
        int index,
        long acc
) {
    if (index == xs.length) {
        return acc;
    }
    return sumFrom(
            xs,
            index + 1,
            Math.addExact(acc, (long) xs[index])
    );
}
~~~

Giả sử mảng `xs` không bị sửa trong quá trình tính toán, và tổng các phần tử nằm trong miền `long` mà các phép cộng trung gian không tràn. Ta muốn chứng minh:

\[
\operatorname{sumArray}(xs)
=\sum_{k=0}^{n-1}xs[k],
\quad n=xs.length.
\]

**Bất biến quan hệ:**

\[
I(index,acc):
\quad 0\le index\le n
\quad\land\quad
acc=\sum_{k=0}^{index-1}xs[k].
\]

Với `index=0`, tổng đoạn rỗng bằng 0, nên `acc=0` thỏa bất biến.

**Bước chuyển:** Giả sử `index<n` và bất biến đúng. Hàm truyền:

\[
index'=index+1,
\qquad
acc'=acc+xs[index].
\]

Theo giả thuyết:

\[
\begin{aligned}
acc'
&=\sum_{k=0}^{index-1}xs[k]+xs[index]\\
&=\sum_{k=0}^{index}xs[k].
\end{aligned}
\]

Do đó bất biến đúng ở lần gọi tiếp. Với `index=n`, hàm trả `acc` và bất biến cho:

\[
acc=\sum_{k=0}^{n-1}xs[k],
\]

đúng hậu điều kiện.

**Kết thúc:** Độ đo \(\mu=n-index\) là số tự nhiên. Nếu chưa ở base case, `index<n` nên \(\mu>0\); lần gọi sau tăng `index` thêm 1, khiến \(\mu\) giảm 1. Cuối cùng `index=n` và hàm dừng.

### Vì sao nêu rõ miền số là quan trọng?

`Math.addExact` ném `ArithmeticException` nếu phép cộng làm tràn `long`. Khi một trong các phép cộng trung gian vượt giới hạn, lời gọi không trả kết quả bình thường, nên hậu điều kiện “trả về tổng toán học” không áp dụng cho input ấy theo hợp đồng này.

Với mảng có cả số âm và dương, **tổng cuối cùng vừa `long` không tự bảo đảm mọi tổng prefix đều vừa `long`** trong bài toán tổng quát trên các giá trị `long`. Ở đây phần tử là `int` và một mảng Java có giới hạn chiều dài, nên có thể suy luận về biên của tổng prefix; khi tổng quát hóa sang `long[]` hoặc nguồn nhiều phần, hãy chọn `BigInteger` hoặc hợp đồng overflow rõ ràng.

### Bất biến tương đương với phần chưa xử lý

Đặt tổng mục tiêu:

\[
T=\sum_{k=0}^{n-1}xs[k].
\]

Khi đó quan hệ:

\[
acc+\sum_{k=index}^{n-1}xs[k]=T
\]

giúp thấy rõ **không mất và không đếm trùng phần tử**. Một bước chuyển đúng loại bỏ đúng phần tử `xs[index]` khỏi tổng phía sau và cộng nó vào `acc`.

## 11. Từ bất biến đệ quy sang bất biến vòng lặp

Đệ quy đuôi thường có một cấu trúc vòng lặp tương đương:

~~~java
import java.util.Objects;

static long sumLoop(int[] xs) {
    Objects.requireNonNull(xs);

    int index = 0;
    long acc = 0L;

    while (index < xs.length) {
        acc = Math.addExact(
                acc, (long) xs[index]);
        index++;
    }

    return acc;
}
~~~

Ở **đầu mỗi vòng lặp**, bất biến vẫn là:

\[
0\le index\le n,\quad
acc=\sum_{k=0}^{index-1}xs[k].
\]

Chứng minh quy tắc ba bước:

1. **Khởi tạo:** `index=0`, `acc=0`, đúng cho tổng rỗng.
2. **Duy trì:** vòng lặp cộng `xs[index]` và tăng `index`, nên bất biến giữ.
3. **Kết thúc:** điều kiện `index<n` sai, kết hợp `index<=n` trong bất biến suy ra `index=n`; vậy `acc=T`.

**Độ đo dừng** vẫn là \(n-index\). Như vậy, bất biến trong vòng lặp và bất biến trong hàm đệ quy mang accumulator thực chất là **cùng một quan hệ ngữ nghĩa**, chỉ khác cách tổ chức điều khiển.

Trong Java, vòng lặp thường an toàn hơn khi số phần tử lớn vì không cần một stack frame cho mỗi phần tử. **Java/JVM không bảo đảm tối ưu tail-call**, vì vậy không được suy từ chữ “tail recursion” rằng mức dùng stack là \(O(1)\).

## 12. Bất biến yếu và bất biến mạnh

Một câu khẳng định như “`acc` luôn là một số nguyên hợp lệ” **đúng nhưng quá yếu** để suy ra tổng cuối.

Bất biến hữu ích phải đủ mạnh để nối **trạng thái hiện tại** tới **hậu điều kiện**.

| Ứng viên bất biến | Đúng không? | Có giúp chứng minh kết quả? |
| --- | --- | --- |
| `index >= 0` | Đúng nếu logic tăng hợp lệ | Không đủ |
| `acc` có kiểu `long` | Luôn đúng theo kiểu | Không đủ |
| `index <= xs.length` | Đúng khi đi từ 0 và tăng một | Chưa đủ |
| `acc = tổng các phần tử [0,index)` | Đúng nếu mỗi bước cộng đúng phần tử | **Có** |
| `acc + tổng suffix chưa xử lý = tổng ban đầu` | Đúng với chuyển trạng thái chuẩn | **Có** |

Nếu bị kẹt khi tìm bất biến, hãy **bắt đầu từ hậu điều kiện**. Khi dừng, cần `acc=T`. Trước khi dừng, `acc` chưa bằng `T` vì còn phần tử chưa xử lý; thêm phần “nợ”:

\[
acc+\operatorname{sum}(\operatorname{suffix})=T.
\]

Hãy kiểm tra quan hệ này có đúng lúc khởi tạo và được duy trì qua đúng một bước không. Đây là phương pháp **đi ngược từ mục tiêu** để tìm bất biến.

### Một lỗi minh họa

~~~java
// Sai: nhảy hai chỉ số nhưng chỉ cộng một phần tử.
static long skipBug(int[] xs, int index, long acc) {
    if (index >= xs.length) {
        return acc;
    }
    return skipBug(
            xs, index + 2, acc + xs[index]);
}
~~~

Với `xs=[1,2,3]`, lời gọi tính `1+3=4` thay vì 6. Biến đo `n-index` vẫn giảm và hàm có thể kết thúc; nhưng **bất biến tổng prefix không được duy trì** vì phần tử ở chỉ số `index+1` bị bỏ qua.

Đây là ví dụ chứng minh **termination không suy ra correctness**.

## 13. Đệ quy trên danh sách: cơ sở là danh sách rỗng

Một danh sách bất biến có cấu trúc:

~~~text
List<T> = Empty | Cons(head, tail)
~~~

Tổng trên danh sách có thể được định nghĩa:

\[
\operatorname{sum}(\operatorname{Empty})=0,
\]
\[
\operatorname{sum}(\operatorname{Cons}(x,xs))
=x+\operatorname{sum}(xs).
\]

Suy luận quy nạp **theo cấu trúc danh sách**:

- **Cơ sở:** Empty có tổng 0.
- **Giả thuyết:** Tổng của tail `xs` được tính đúng.
- **Bước:** Tổng của Cons bằng head cộng tổng tail, đúng theo định nghĩa.
- **Kết thúc:** Mỗi bước lấy tail có ít hơn một phần tử, cuối cùng là Empty.

Với Java `List` thông thường, không nên gọi `subList(1,n)` một cách mù quáng rồi coi đó là một cấu trúc bất biến: `subList` có thể là **view chia sẻ backing collection**, chịu ảnh hưởng nếu nguồn bị sửa. Hơn nữa, gọi `subList` lặp lại tạo nhiều view và làm việc bằng recursion trên đầu mỗi List có thể gây stack overflow với list dài.

Một bản thực hành trên snapshot và index:

~~~java
import java.util.List;

static long sumList(List<Integer> source) {
    List<Integer> values = List.copyOf(source);
    return sumListFrom(values, 0);
}

private static long sumListFrom(
        List<Integer> values, int index
) {
    if (index == values.size()) {
        return 0L;
    }
    return Math.addExact(
            (long) values.get(index),
            sumListFrom(values, index + 1)
    );
}
~~~

Hợp đồng ví dụ: phần tử không null (được `List.copyOf` từ chối); tổng từng phần không tràn; kích thước đủ nhỏ để đệ quy thực thi trong giới hạn stack. `List.copyOf` cô lập thay đổi cấu trúc nguồn sau khi snapshot, nhưng **không bảo đảm atomic snapshot khi nguồn đang bị sửa đồng thời ngay lúc copy**.

**Bất biến cần chứng minh ở `sumListFrom`:** Kết quả của `sumListFrom(values,index)` bằng tổng phần tử trong suffix `[index,size)`. Từ đó, `sumList(values,0)` đúng bằng tổng toàn bộ List.

## 14. Quy nạp cấu trúc: đi theo hình dạng của dữ liệu

Quy nạp trên số tự nhiên dựa vào `n-1`. Quy nạp cấu trúc dựa vào **các thành phần con của dữ liệu**.

Ví dụ cây nhị phân hữu hạn:

~~~text
Tree =
    Leaf(value)
  | Branch(leftTree, rightTree)
~~~

Định nghĩa tổng:

\[
\operatorname{sum}(\operatorname{Leaf}(x))=x,
\]

\[
\operatorname{sum}(\operatorname{Branch}(L,R))
=\operatorname{sum}(L)+\operatorname{sum}(R).
\]

Giả sử:

- Với mọi cây con `L`, `R`, hàm tính tổng đúng.
- Với một cây `Branch(L,R)`, tổng bằng kết quả đúng của `L` cộng kết quả đúng của `R`.

Ta suy ra kết quả cho cây cha đúng. **Cơ sở** là `Leaf`. Cấu trúc hữu hạn đảm bảo mỗi nhánh cuối cùng gặp `Leaf`, nếu không có chu trình.

### Mô hình Java 17 theo kiểu dữ liệu bất biến

~~~java
import java.util.Objects;

sealed interface Tree permits Leaf, Branch {}

record Leaf(int value) implements Tree {}

record Branch(Tree left, Tree right)
        implements Tree {
    Branch {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
    }
}
~~~

Hàm tổng:

~~~java
static long sumTree(Tree tree) {
    Objects.requireNonNull(tree);

    if (tree instanceof Leaf leaf) {
        return leaf.value();
    }

    if (tree instanceof Branch branch) {
        return Math.addExact(
                sumTree(branch.left()),
                sumTree(branch.right()));
    }

    throw new IllegalStateException(
            "Biến thể cây chưa xử lý");
}
~~~

Dạng `if (tree instanceof ...)` chạy được với Java 17 không bật preview. Java 17 có pattern matching `instanceof`, trong khi pattern matching `switch` trên sealed hierarchy ở một số phiên bản là preview; không nên phụ thuộc vào preview khi trình bày một ví dụ Java 17 mặc định.

**Bảo vệ invariant:** `Branch` từ chối `null`, `Leaf` luôn có một `int`, các record là bất biến theo các field. Tuy vậy **định nghĩa kiểu không tự loại bỏ mọi khả năng tạo chu trình** nếu mở rộng hierarchy bằng class mutable hoặc cơ chế đặc biệt. Trong bài này, ta xét các cây finite, không có cạnh ngược và được tạo qua các record bất biến trên.

## 15. Chứng minh cây đúng bằng quy nạp cấu trúc

Đặt:

\[
V(t)=\text{tổng giá trị của mọi Leaf trong cây }t.
\]

**Mệnh đề:** Với mọi cây nhị phân hữu hạn `t` hợp lệ, `sumTree(t)=V(t)`, trong phạm vi số học đã chọn.

**Cơ sở:** `t=Leaf(x)`. Implementation trả `x`, cũng là tổng duy nhất của cây.

**Bước:** `t=Branch(L,R)`. Giả sử `sumTree(L)=V(L)` và `sumTree(R)=V(R)`. Implementation trả:

\[
\operatorname{sumTree}(L)+\operatorname{sumTree}(R)
=V(L)+V(R)=V(t).
\]

Do đó hàm đúng theo cấu trúc.

**Kết thúc:** Đặt \(\mu(t)\) bằng số node của cây. Hai cây con có ít node hơn cây cha; mọi đường đệ quy đi từ cây cha xuống cây con nhỏ hơn, nên kết thúc với cây finite.

**Độ sâu stack:** Bằng chiều cao cây, không phải số node. Cây lệch dài có thể cần độ sâu gần bằng số node, trong khi cây cân bằng có chiều cao logarit. Cần cân nhắc chuyển sang stack lặp tường minh nếu dữ liệu không kiểm soát được độ sâu.

### Bất biến riêng cho traversal dùng stack

Nếu chuyển recursion sang một vòng lặp với `Deque<Tree> pending` và `acc`, một quan hệ hữu ích là:

\[
acc+\sum_{t\in pending}V(t)=V(root).
\]

Mỗi lần lấy `Leaf(x)`, ta tăng `acc` thêm `x`; mỗi lần lấy `Branch(L,R)`, ta thay cây cha trong tập pending bằng hai cây con. Cả hai phép biến đổi bảo toàn tổng.

Độ đo kết thúc có thể chứng minh theo tổng số node **chưa duyệt** trong các cây pending (đếm theo các lần xuất hiện), vốn giảm mỗi khi lấy một node và thay bằng hai node con, vì số node còn lại giảm đúng một.

## 16. Tree khác graph: chu trình, chia sẻ và mục đích tính toán

Quy nạp cấu trúc trên cây chỉ hợp lệ khi cấu trúc thực sự **hữu hạn và không có chu trình**.

~~~text
Cây:             Graph có chu trình:

   Root              A ---> B
  /    \             ^      |
 L      R            |      v
                     +------C
~~~

Một hàm “duyệt node rồi gọi đệ quy trên mọi hàng xóm” không tự kết thúc trên graph có cycle; độ đo “độ sâu node con” không còn giảm đơn giản.

Nếu xử lý graph:

- Cần **tập visited** hoặc một cơ chế xác định phần tử đã xử lý khi mục tiêu là duyệt từng node một lần.
- Cần quyết định **ngữ nghĩa chia sẻ**: một node tới được qua hai đường được đếm một lần hay hai lần?
- Với `DAG`, không có cycle nhưng có thể có nhiều đường tới cùng node. Đệ quy thuần không có memoization có thể xử lý cùng node nhiều lần.
- Nếu graph có trọng số âm/dương, bất biến phải phản ánh đúng mục tiêu (tổng node unique, tổng theo path, độ dài đường ngắn nhất...), không thể dùng một bất biến tổng cây cho mọi trường hợp.
- Nếu dùng `Set` mutable cho visited, cần ranh giới ownership; có thể giữ mutation cục bộ hoặc dùng cấu trúc tập bất biến và trả trạng thái mới.

Một chứng minh traversal graph thường có bất biến kiểu:

~~~text
Mọi node trong visited đã được xử lý theo đặc tả.
Mọi node reachable cần xử lý nằm ở visited hoặc sẽ được xét
qua frontier (theo một điều kiện bao phủ đã chứng minh).
~~~

**Chỉ ghi “visited không lặp” chưa đủ**: còn phải chứng minh không bỏ sót node, đúng ý nghĩa được yêu cầu và thuật toán kết thúc trên graph finite.

## 17. Tìm kiếm nhị phân đệ quy: bất biến của khoảng ứng viên

Cho một mảng `int[] a` được sắp tăng dần **không giảm** (cho phép phần tử trùng). Ta muốn tìm một index chứa `target` hoặc trả `-1` nếu không tồn tại.

Thay vì đệ quy trên số phần tử theo một công thức tổng, ta đệ quy trên **khoảng ứng viên**:

\[
[lo,hi)\subseteq[0,n).
\]

Trong đó `lo` là chỉ số đầu **bao gồm**, `hi` là chỉ số cuối **không bao gồm**.

Bất biến quan trọng:

\[
0\le lo\le hi\le n,
\]

và:

> Nếu target có mặt trong mảng, thì **có ít nhất một vị trí của target trong khoảng `[lo,hi)`**, trừ khi thuật toán đã trả kết quả.

Đó là **bất biến bao phủ ứng viên**. Mỗi lần rút khoảng, ta phải chứng minh phần bị loại **không chứa target**.

~~~java
import java.util.Objects;

static int binarySearchSorted(
        int[] sorted, int target
) {
    Objects.requireNonNull(sorted, "sorted");
    // Tiền điều kiện do caller đảm bảo:
    // sorted[0] <= sorted[1] <= ... <= sorted[n-1].
    return searchIn(sorted, target, 0, sorted.length);
}

private static int searchIn(
        int[] a, int target, int lo, int hi
) {
    if (lo == hi) {
        return -1;
    }

    int mid = lo + (hi - lo) / 2;

    if (a[mid] == target) {
        return mid;
    }
    if (a[mid] < target) {
        return searchIn(a, target, mid + 1, hi);
    }
    return searchIn(a, target, lo, mid);
}
~~~

### Chứng minh duy trì bất biến

Giả sử mảng được sắp và target còn có ứng viên trong `[lo,hi)`.

- Nếu `a[mid]==target`, hàm trả một index đúng.
- Nếu `a[mid]<target`, do mảng không giảm, mọi `a[i]` với `i<=mid` cũng nhỏ hơn target. Vì vậy loại `[lo,mid+1)` không mất kết quả, giữ lại `[mid+1,hi)`.
- Nếu `a[mid]>target`, mọi `a[i]` với `i>=mid` cũng lớn hơn target. Vì vậy loại `[mid,hi)` và giữ `[lo,mid)`.
- Nếu `lo==hi`, khoảng ứng viên rỗng. Từ bất biến bao phủ, target không có trong mảng, trả `-1` đúng.

**Kết thúc:** `hi-lo` là số tự nhiên. Với `lo<hi`, cả hai khoảng mới đều có ít phần tử hơn khoảng cũ, nên độ đo giảm nghiêm ngặt. Khi bằng 0 thì dừng.

### Giới hạn cần ghi rõ

- **Tiền điều kiện mảng đã sắp** không được type `int[]` bảo đảm. Nếu gọi với mảng chưa sắp, chứng minh loại bỏ nửa khoảng không còn hợp lệ.
- Caller không được sửa mảng trong khi search chạy; nếu có data race, giả thiết trật tự và giá trị ổn định bị phá.
- Kết quả là **một vị trí** khớp, không hứa vị trí đầu tiên/cuối cùng khi có duplicate.
- `mid = lo + (hi-lo)/2` tránh việc tính `lo+hi` trực tiếp có nguy cơ tràn trên các cặp số lớn. Với `0<=lo<=hi<=a.length`, hiệu nằm trong miền chỉ số hợp lệ.
- Nếu muốn cho phép array unsorted như input hợp lệ, có thể validate sortedness ở biên hoặc thay thuật toán. Validation O(n) làm mất lợi thế tổng O(log n) của một lần tìm; cần chọn hợp đồng API rõ.

## 18. Thuật toán Euclid: bất biến hai tham số

Không phải mọi lời gọi đệ quy đều có một tham số đếm xuống. Thuật toán Euclid tìm ước chung lớn nhất dùng **hai tham số**:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\quad b>0,
\]

với điều kiện \(a,b\) nguyên không âm, không đồng thời bằng 0.

Đặc tả:

\[
\gcd(a,b)=\text{ước chung dương lớn nhất của }a,b.
\]

Implementation:

~~~java
static int gcd(int a, int b) {
    if (a < 0 || b < 0 || (a == 0 && b == 0)) {
        throw new IllegalArgumentException(
                "a,b phải không âm và không cùng bằng 0");
    }
    return gcdNonNegative(a, b);
}

private static int gcdNonNegative(int a, int b) {
    if (b == 0) {
        return a;
    }
    return gcdNonNegative(b, a % b);
}
~~~

### Bất biến của thuật toán

Nếu \((a_0,b_0)\) là cặp ban đầu, tại mọi lời gọi trung gian:

\[
\gcd(a,b)=\gcd(a_0,b_0).
\]

Lý do: nếu \(a=qb+r\) với \(0\le r<b\), một số chia cả \(a\) và \(b\) **khi và chỉ khi** nó chia cả \(b\) và \(r\); do đó hai cặp có cùng tập ước chung dương.

**Trường hợp cơ sở:** `b=0`. Vì a không âm và cặp không đồng thời 0, `gcd(a,0)=a`.

**Kết thúc:** Khi `b>0`, giá trị `a % b` là số nguyên trong khoảng `[0,b)` vì hai tham số không âm. Ở lời gọi tiếp, tham số thứ hai mới nhỏ hơn `b` cũ, nên biến đo \(b\) giảm. Cuối cùng tới `b=0`.

**Lưu ý về Java:** Không gọi `Math.abs(Integer.MIN_VALUE)` như một cách chuyển mọi int âm sang số dương: giá trị nhỏ nhất của int không có đối dương biểu diễn được dưới `int`. Bằng cách chọn miền không âm từ đầu, ta tránh trường hợp này và định nghĩa rõ hợp đồng.

### Đoạn trace

~~~text
gcd(48,18)
  -> gcd(18,12)
  -> gcd(12,6)
  -> gcd(6,0)
  -> 6
~~~

Qua mỗi bước, **giá trị gcd của cặp không đổi**, còn tham số thứ hai giảm; đây là một mẫu hình đệ quy tổng quát: **bất biến giữ ý nghĩa, độ đo giữ tiến triển**.

## 19. Nhiều tham số và độ đo có thứ tự tốt

Với một số thuật toán, không có một số đếm đơn giản giảm trong mọi bước. Ta có thể dùng:

- Tổng của các tham số không âm, ví dụ \(r+c\).
- Kích thước cấu trúc còn lại, ví dụ số node chưa xử lý.
- Một cặp có thứ tự từ điển \((m,n)\), với điều kiện mỗi lần đệ quy cặp giảm theo một thứ tự **well-founded** trên miền số tự nhiên.

Ví dụ với một quá trình xử lý từng vị trí của ma trận, có thể giảm số hàng còn lại, hoặc giữ số hàng và giảm số cột còn lại:

~~~text
(remainingRows, remainingColumns)

(3,5) -> (3,4)
(3,4) -> (3,3)
(3,0) -> (2,MAX_COLS)
...
~~~

Lúc chuyển từ hàng này sang hàng khác, thành phần thứ hai có thể **tăng trở lại**, nên “tổng hai tham số giảm” không đúng. Nhưng **thứ tự từ điển** vẫn giảm nếu thành phần thứ nhất giảm từ 3 xuống 2; còn nếu thứ nhất giữ nguyên, thành phần thứ hai giảm.

Với \(m,n\in\mathbb{N}_0\), định nghĩa:

\[
(m_1,n_1)<_{\mathrm{lex}}(m_2,n_2)
\]

nếu \(m_1<m_2\), hoặc \(m_1=m_2\) và \(n_1<n_2\).

Một chuỗi giảm nghiêm ngặt theo thứ tự từ điển trên \(\mathbb{N}_0\times\mathbb{N}_0\) không thể vô hạn. Với thuật toán có nhiều nhánh, **phải chứng minh từng lời gọi con** đều giảm theo biến đo đã chọn, chứ không chỉ có một nhánh giảm.

### Well-founded không tự áp dụng cho số thực

Nếu chỉ dùng số thực dương và giảm một nửa:

~~~text
1 -> 1/2 -> 1/4 -> 1/8 -> ...
~~~

ta có chuỗi giảm vô hạn **trong toán học** và không bao giờ bằng đúng 0. Vì vậy, nói “tham số nhỏ dần” **không đủ**. Cần một thứ tự có tính *well-founded*, hoặc một ngưỡng kết thúc rõ ràng. Trong máy tính với floating-point hữu hạn, việc lặp có thể dừng vì rounding/underflow, nhưng đó là sự kiện của biểu diễn số, **không phải chứng minh cho thuật toán trên số thực**.

## 20. Chương trình Java 17 tự chứa: từ chứng minh đến thực thi

Chương trình sau gom bốn phép tính minh họa:

1. `sumSmall(n)` với quy nạp số tự nhiên.
2. `sumArray(xs)` với bất biến accumulator.
3. `sumTree(tree)` với quy nạp cấu trúc.
4. `binarySearchSorted(a,target)` với bất biến khoảng ứng viên.
5. `gcd(a,b)` với bất biến bảo toàn ước chung.

Nó sử dụng **dữ liệu bất biến** ở những nơi cần (sealed record Tree) và hợp đồng input rõ ràng. Chương trình không cần thư viện ngoài JDK 17.

Lưu thành **`RecursionProofWorkshop.java`**:

~~~java
import java.util.Objects;

public final class RecursionProofWorkshop {
    private RecursionProofWorkshop() {}

    // 1. Natural number induction: S(n) = n + S(n-1).
    static long sumSmall(int n) {
        if (n < 0 || n > 100) {
            throw new IllegalArgumentException(
                    "n phải thuộc [0,100]");
        }
        return sumNonNegative(n);
    }

    private static long sumNonNegative(int n) {
        if (n == 0) {
            return 0L;
        }
        return Math.addExact(
                (long) n, sumNonNegative(n - 1));
    }

    // 2. Invariant: acc = sum(xs[0..index)).
    static long sumArray(int[] xs) {
        Objects.requireNonNull(xs, "xs");
        return sumFrom(xs, 0, 0L);
    }

    private static long sumFrom(
            int[] xs, int index, long acc
    ) {
        if (index == xs.length) {
            return acc;
        }
        return sumFrom(
                xs,
                index + 1,
                Math.addExact(acc, (long) xs[index])
        );
    }

    // 3. Structural induction over a finite binary tree.
    sealed interface Tree permits Leaf, Branch {}

    record Leaf(int value) implements Tree {}

    record Branch(Tree left, Tree right)
            implements Tree {
        Branch {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    static long sumTree(Tree tree) {
        Objects.requireNonNull(tree, "tree");

        if (tree instanceof Leaf leaf) {
            return leaf.value();
        }
        if (tree instanceof Branch branch) {
            return Math.addExact(
                    sumTree(branch.left()),
                    sumTree(branch.right())
            );
        }
        throw new IllegalStateException(
                "Unknown tree variant");
    }

    // 4. Precondition: sorted array in nondecreasing order.
    static int binarySearchSorted(
            int[] sorted, int target
    ) {
        Objects.requireNonNull(sorted, "sorted");
        return search(sorted, target, 0, sorted.length);
    }

    private static int search(
            int[] a, int target, int lo, int hi
    ) {
        if (lo == hi) {
            return -1;
        }

        int mid = lo + (hi - lo) / 2;

        if (a[mid] == target) {
            return mid;
        }
        if (a[mid] < target) {
            return search(a, target, mid + 1, hi);
        }
        return search(a, target, lo, mid);
    }

    // 5. Euclid: gcd(a,b) = gcd(b, a % b).
    static int gcd(int a, int b) {
        if (a < 0 || b < 0 || (a == 0 && b == 0)) {
            throw new IllegalArgumentException(
                    "a,b phải không âm và không cùng bằng 0");
        }
        return gcdRec(a, b);
    }

    private static int gcdRec(int a, int b) {
        if (b == 0) {
            return a;
        }
        return gcdRec(b, a % b);
    }

    private static void check(
            boolean condition, String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static boolean linearContains(
            int[] sorted, int target
    ) {
        for (int item : sorted) {
            if (item == target) {
                return true;
            }
        }
        return false;
    }

    public static void main(String[] args) {
        // Test cơ sở và công thức của tổng.
        for (int n = 0; n <= 100; n++) {
            long expected = (long) n * (n + 1) / 2;
            check(sumSmall(n) == expected,
                    "Sai sumSmall n=" + n);
        }

        int[] xs = {3, -1, 5, 0, 4};
        check(sumArray(xs) == 11L,
                "Sai accumulator sum");
        check(sumArray(new int[0]) == 0L,
                "Tổng mảng rỗng phải là 0");

        Tree tree = new Branch(
                new Leaf(7),
                new Branch(
                        new Leaf(-2),
                        new Leaf(5)
                )
        );
        check(sumTree(tree) == 10L,
                "Sai tree fold");
        check(sumTree(new Leaf(9)) == 9L,
                "Sai base case Leaf");

        int[] sorted = {-5, 0, 2, 2, 7, 11};
        for (int target = -7; target <= 13; target++) {
            int found = binarySearchSorted(sorted, target);
            if (found == -1) {
                check(!linearContains(sorted, target),
                        "Bỏ sót target=" + target);
            } else {
                check(found >= 0 && found < sorted.length,
                        "Index vượt miền");
                check(sorted[found] == target,
                        "Index trỏ sai giá trị");
            }
        }
        check(binarySearchSorted(new int[0], 42) == -1,
                "Search trên mảng rỗng");

        check(gcd(48, 18) == 6, "Sai Euclid");
        check(gcd(0, 7) == 7, "Sai gcd(0,7)");
        check(gcd(7, 0) == 7, "Sai gcd(7,0)");

        System.out.println(
                "PASS: induction, invariant, termination");
    }
}
~~~

### Cách đọc kết quả

- Phép cộng tổng được đối chiếu với **công thức đóng** \(\frac{n(n+1)}{2}\), cho một oracle khác với định nghĩa đệ quy.
- Accumulator được thử trên mảng có cả số âm và 0, đồng thời thử mảng rỗng.
- Cây được thử ở `Leaf` và `Branch` lồng nhau, nhằm chạm cả cơ sở và bước quy nạp.
- Binary search không so **index chính xác** với linear search khi có phần tử trùng; chỉ yêu cầu tìm được **một index có giá trị đúng**, hoặc xác minh không có target.
- Euclid có cả cặp tổng quát và hai trường hợp một đối số bằng 0.

Chương trình là **một bộ thử hữu hạn**, không phải công cụ chứng minh toán học tự động. Việc lập luận quy nạp và bất biến ở các phần trước giải thích *vì sao* thuật toán đúng trong miền giả định; kiểm thử giúp phát hiện lỗi triển khai và những giả định bị quên.

### Thực thi và tài nguyên

Độ sâu đệ quy của `sumArray` tăng tuyến tính theo số phần tử. Không dùng ví dụ này cho mảng khổng lồ mà không xét stack. Với dữ liệu lớn, `sumLoop` ở mục 11 thường phù hợp hơn. `sumTree` có độ sâu theo chiều cao cây; thuật toán `binarySearchSorted` có độ sâu logarit trên mảng đã sắp; Euclid cũng có số bước nhỏ theo kích thước giá trị đầu vào.

## 21. Chứng minh sai thường bắt đầu từ giả thuyết quá mạnh

Một lỗi logic phổ biến là **giả định chính điều cần chứng minh**.

Ví dụ:

~~~text
“sum(n) đúng, vì sum(n-1) đúng,
và sum(n-1) đúng vì sum(n) đúng.”
~~~

Đây là lập luận vòng tròn, không phải quy nạp.

Trong chứng minh hợp lệ:

1. Ta có một **cơ sở độc lập** đã được chứng minh.
2. Ta **chỉ** giả định tính đúng của trường hợp **nhỏ hơn** theo một quan hệ well-founded.
3. Ta chứng minh phép kết hợp đưa kết quả nhỏ hơn thành kết quả hiện tại.
4. Ta chứng minh phép giảm kích thước/độ đo giúp liên kết tới cơ sở.

Một lỗi khác là viết giả thuyết quá yếu. Nếu chỉ biết “`sumFrom(xs,index,acc)` trả về một `long`”, ta không thể suy ra nó trả tổng đúng. Giả thuyết phải mô tả **quan hệ với suffix hoặc prefix**, không phải chỉ một thuộc tính kiểu dữ liệu hiển nhiên.

### Phải chứng minh trên mọi nhánh

~~~java
static int wrongFib(int n) {
    if (n == 0) return 0;
    if (n == 1) return 1;
    return wrongFib(n - 1) + wrongFib(n - 3);
}
~~~

Không thể áp dụng giả thuyết quy nạp cho `n-3` khi `n=2` vì nó là -1, nằm ngoài miền số tự nhiên. Một nhánh không bảo toàn tiền điều kiện đủ làm toàn bộ lập luận thất bại.

Bảng kiểm tra trước khi dùng giả thuyết quy nạp:

| Điều kiện | Cần chứng minh |
| --- | --- |
| Miền | Input con có còn hợp lệ? |
| Nhỏ hơn | Độ đo của từng input con có giảm? |
| Đúng kết quả | Công thức kết hợp có khớp đặc tả? |
| Không phụ thuộc ẩn | Dữ liệu bị sửa/I/O có làm sai giả định? |
| Bắt đúng cơ sở | Mọi nhánh kết thúc tại base case phù hợp? |

## 22. Chứng minh trên số nguyên toán học khác số học Java

Trong toán học, các phép cộng trên số nguyên không tràn. Với Java:

~~~java
int x = Integer.MAX_VALUE;
int y = x + 1;

System.out.println(y); // -2147483648
~~~

Nếu một chứng minh dùng các tính chất số học nguyên **không giới hạn** nhưng implementation dùng `int` hoặc `long`, có thể có đầu vào làm mất ý nghĩa của chứng minh.

Ví dụ tổng từ 1 tới n:

\[
S(n)=\frac{n(n+1)}{2}
\]

là công thức đúng trên số nguyên. Nhưng trong Java:

~~~java
static int sumFormulaBad(int n) {
    return n * (n + 1) / 2;
}
~~~

`n*(n+1)` được tính bằng `int` trước khi chia, và có thể tràn dù kết quả cuối có thể biểu diễn được trong một số trường hợp. Để làm rõ ranh giới:

~~~java
static long sumFormulaSafeForSmallN(int n) {
    if (n < 0 || n > 100_000) {
        throw new IllegalArgumentException(
                "n ngoài miền đã hỗ trợ");
    }

    return (long) n * ((long) n + 1L) / 2L;
}
~~~

Phiên bản này chọn miền rõ để phép nhân trên `long` có kết quả chính xác. Nó không dùng recursion nên cũng không gặp độ sâu đệ quy tuyến tính. Muốn hỗ trợ n lớn hơn, hãy kiểm tra phạm vi phép toán trước hoặc chuyển sang `BigInteger`.

### Math.addExact có giải quyết toàn bộ vấn đề?

~~~java
long total = Math.addExact(a, b);
~~~

Nó **phát hiện** tràn bằng exception thay vì trả số sai âm thầm. Nó không mở rộng miền giá trị có thể biểu diễn; phải xử lý exception hoặc ghi rõ tiền điều kiện không tràn.

Một hợp đồng đúng đắn có thể nói:

- **Đầu vào hợp lệ:** có các giá trị thỏa điều kiện business và phép toán nằm trong phạm vi `long`.
- **Kết quả:** trả tổng chính xác.
- **Đầu vào vượt phạm vi:** ném `ArithmeticException` hoặc trả `Result<Overflow,Long>` theo đặc tả.

Việc nêu rõ hai nhánh này **mạnh hơn** một lời khẳng định mơ hồ “hàm luôn trả tổng đúng”.

## 23. Chứng minh kết thúc không đồng nghĩa không StackOverflowError

Thuật toán tổng:

~~~java
static long sumTo(int n) {
    if (n == 0) return 0L;
    return Math.addExact((long) n, sumTo(n - 1));
}
~~~

có độ đo `n` giảm, nên về mặt số học, mọi `n>=0` có đường gọi hữu hạn. Nhưng trên JVM, mỗi lời gọi đệ quy thông thường có thể dùng thêm stack frame, và một `n` rất lớn có thể gây `StackOverflowError`.

Không nên kết luận:

> “Đệ quy đuôi chắc chắn dùng O(1) stack trong Java.”

Java 17/JVM **không bảo đảm** tối ưu đệ quy đuôi (tail-call optimization) như một thuộc tính ngôn ngữ. Ví dụ:

~~~java
static long sumTail(int n, long acc) {
    if (n == 0) {
        return acc;
    }
    return sumTail(
            n - 1,
            Math.addExact(acc, (long) n)
    );
}
~~~

Lời gọi đệ quy là thao tác cuối cùng ở mỗi nhánh, nhưng vẫn có thể tiêu thụ stack tỷ lệ với số lời gọi.

### Ba lựa chọn khi input lớn

1. **Vòng lặp:** trực tiếp mô phỏng `index`/`acc` trong một stack frame. Đây thường là cách đơn giản nhất với phép tính tuyến tính.
2. **Stack/queue tường minh:** thích hợp với duyệt cây/graph, giúp quản lý độ sâu và thứ tự xử lý.
3. **Trampoline/Continuation:** biểu diễn lời gọi tiếp theo thành dữ liệu và dùng vòng lặp điều phối, nhưng cần thêm cấp phát/abstraction và có thể làm mã khó đọc.

Một chứng minh ở mức thuật toán phải được ghép với ràng buộc tài nguyên của implementation trước khi tuyên bố một hệ thống production hỗ trợ mọi input cùng kiểu.

## 24. Đệ quy thuần và tác dụng phụ: bước quy nạp cần giả định gì?

Đệ quy trong phong cách hàm thường dễ chứng minh khi **mỗi lời gọi nhận giá trị đầu vào ổn định và không sửa trạng thái ngoài**. Với một hàm có side effect, kết quả phụ thuộc cả lịch sử hiệu ứng.

Ví dụ:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();

static int recursiveWithSideEffects(
        int n,
        AtomicInteger counter
) {
    if (n == 0) {
        return 0;
    }
    counter.incrementAndGet();
    return 1 + recursiveWithSideEffects(n - 1, counter);
}
~~~

Giá trị trả về bằng n trong miền hợp lệ nếu counter chỉ là tác dụng phụ và không ảnh hưởng phép tính. Nhưng một đặc tả đầy đủ còn phải nói:

\[
\text{counter cuối}=\text{counter đầu}+n
\]

trong điều kiện không có thread khác sửa counter và không có tràn của counter. Nếu code chỉ chứng minh giá trị trả về, nó chưa chứng minh đúng **về hiệu ứng**.

Một phản ví dụ khác là đọc state ẩn:

~~~java
static long sumMutable(
        int[] values, int index
) {
    if (index == values.length) {
        return 0L;
    }
    return values[index]
            + sumMutable(values, index + 1);
}
~~~

Nếu thread khác sửa `values[index]` khi thuật toán đang chạy, giả định “mỗi phần tử của mảng là giá trị cố định” không còn được bảo đảm. Một bất biến viết theo **mảng ban đầu** có thể không còn đúng.

### Cô lập hiệu ứng ở ranh giới

~~~text
I/O / mutable sources
      |
      | snapshot + validation
      v
Immutable domain values
      |
      | pure recursion / fold
      v
Result value
      |
      | commit / output / logging
      v
I/O
~~~

Dữ liệu bất biến làm mệnh đề quy nạp trở nên ổn định. Tuy nhiên, việc lấy snapshot từ nguồn bị sửa đồng thời cũng phải có một giao thức phù hợp; `List.copyOf` không tự bảo đảm tính nhất quán nguyên tử của nguồn mutable trong lúc copy.

## 25. Quy nạp cho hàm map trên cây

Quy nạp cấu trúc không chỉ dành cho tổng. Một hàm biến đổi cấu trúc có thể giữ nguyên **hình dạng cây**:

~~~java
import java.util.function.IntUnaryOperator;

static Tree mapTree(
        Tree tree,
        IntUnaryOperator transform
) {
    if (tree instanceof Leaf leaf) {
        return new Leaf(
                transform.applyAsInt(leaf.value()));
    }

    if (tree instanceof Branch branch) {
        return new Branch(
                mapTree(branch.left(), transform),
                mapTree(branch.right(), transform)
        );
    }

    throw new IllegalStateException(
            "Unknown tree variant");
}
~~~

Giả sử các kiểu `Tree`/`Leaf`/`Branch` đã định nghĩa ở mục 14, và `transform` là một hàm thuần toàn phần trên các giá trị leaf. Ta muốn chứng minh:

\[
\operatorname{leaves}(\operatorname{mapTree}(t,f))
=
\operatorname{map}(f,\operatorname{leaves}(t)).
\]

Nói cách khác, thứ tự và số lá được giữ, mỗi giá trị lá được biến đổi đúng một lần theo `f`.

**Cơ sở:** Với `Leaf(x)`, kết quả là `Leaf(f(x))`; số lá là một, thứ tự không đổi.

**Bước:** Giả sử tính chất đúng cho cây con trái/phải. `mapTree` tạo một `Branch` từ hai cây con đã map; thứ tự của lá trái rồi lá phải không đổi. Vì vậy tính chất đúng cho cả cây.

Có thể suy ra các luật quen thuộc của Functor khi hàm thuần và việc so sánh cây theo giá trị:

\[
\operatorname{mapTree}(t,id)=t,
\]

\[
\operatorname{mapTree}(\operatorname{mapTree}(t,f),g)
=
\operatorname{mapTree}(t,g\circ f).
\]

Chứng minh hai luật này cũng dùng quy nạp cấu trúc. Ở ví dụ trên, `mapTree` có thể tạo object cây mới dù giá trị bằng cây cũ; `=` ở công thức nói **equality cấu trúc theo giá trị**, không nhất thiết là cùng reference.

### Tác dụng phụ làm luật map cần thận trọng

Nếu `f` tăng counter hoặc đọc đồng hồ, lời gọi `mapTree(t,f)` có thể làm thay đổi trạng thái ngoài; hai vế composition có thể gọi callback khác thứ tự, dẫn đến hiệu ứng khác nhau. Luật Functor/identity được nêu cho **các phép biến đổi thuần, tổng xác định trên miền**.

## 26. Fold: gom cách chứng minh đệ quy thành một khuôn

Nhiều hàm đệ quy trên cùng cấu trúc chỉ khác cách kết hợp kết quả.

Với cây `Tree = Leaf(value) | Branch(left,right)`, ta có thể định nghĩa một `foldTree` tổng quát:

~~~java
import java.util.Objects;
import java.util.function.BinaryOperator;
import java.util.function.Function;

static <R> R foldTree(
        Tree tree,
        Function<Integer, R> onLeaf,
        BinaryOperator<R> onBranch
) {
    Objects.requireNonNull(tree, "tree");
    Objects.requireNonNull(onLeaf, "onLeaf");
    Objects.requireNonNull(onBranch, "onBranch");

    if (tree instanceof Leaf leaf) {
        return onLeaf.apply(leaf.value());
    }
    if (tree instanceof Branch branch) {
        R left = foldTree(
                branch.left(), onLeaf, onBranch);
        R right = foldTree(
                branch.right(), onLeaf, onBranch);

        return onBranch.apply(left, right);
    }
    throw new IllegalStateException(
            "Unknown tree variant");
}
~~~

Ví dụ:

~~~java
long sum = foldTree(
        tree,
        value -> (long) value,
        Math::addExact
);

int leafCount = foldTree(
        tree,
        value -> 1,
        Math::addExact
);

String expression = foldTree(
        tree,
        value -> Integer.toString(value),
        (left, right) -> "(" + left + "+" + right + ")"
);
~~~

Các thuật toán này có cùng **dạng recursion**: xử lý Leaf trực tiếp, hoặc gọi cho hai nhánh rồi kết hợp.

### Khuôn chứng minh tính đúng cho fold

Để chứng minh `foldTree` tính một hàm `H(Tree)`:

1. Chứng minh khi `Leaf(x)`, `onLeaf(x)` đúng bằng `H(Leaf(x))`.
2. Giả sử hai lời gọi trên `left`/`right` cho `H(left)`/`H(right)`.
3. Chứng minh `onBranch(H(left), H(right))` bằng `H(Branch(left,right))`.
4. Chứng minh cây finite để recursion dừng.

Đây là cùng một mẫu quy nạp cấu trúc nhưng tách **hình dạng cây** khỏi **ngữ nghĩa kết hợp**. Đổi `onLeaf`/`onBranch` tương đương chọn cách diễn giải các constructor của cấu trúc dữ liệu.

**Đánh đổi:** Một fold khái quát rất hữu ích khi nhiều thuật toán có cùng cấu trúc. Nhưng nếu người học chưa hiểu base/step, một abstraction quá sớm có thể che mất bất biến; nên chứng minh một hàm cụ thể trước rồi mới rút ra khuôn.

## 27. Merge sort: quy nạp mạnh hơn nhờ hai bất biến

Trong thuật toán chia để trị như merge sort, bước đệ quy không chỉ trả **một số** mà trả một **cấu trúc đã sắp**. Ta muốn hai tính chất:

1. **Sortedness:** Kết quả có thứ tự không giảm.
2. **Permutation:** Kết quả chứa đúng cùng đa tập (*multiset*) phần tử như input.

Chỉ chứng minh sortedness chưa đủ: một thuật toán “trả danh sách rỗng” sẽ luôn sắp xếp, nhưng làm mất dữ liệu. Chỉ chứng minh permutation cũng chưa đủ: trả input nguyên trạng giữ mọi phần tử nhưng chưa sắp.

~~~text
mergeSort(xs):
  nếu size(xs) <= 1: trả xs
  split xs thành left và right, cả hai nhỏ hơn xs
  sortedLeft  = mergeSort(left)
  sortedRight = mergeSort(right)
  return merge(sortedLeft, sortedRight)
~~~

Giả thuyết quy nạp:

- `sortedLeft`/`sortedRight` đã sắp.
- Chúng giữ đúng đa tập của `left`/`right`.

Để bước quy nạp đúng, `merge` phải có hợp đồng:

- Nhận **hai danh sách đã sắp**, trả danh sách đã sắp.
- Giữ đúng toàn bộ phần tử của cả hai đầu vào, kể cả phần tử trùng.
- Nếu cần stability, bảo toàn thứ tự tương đối của phần tử bằng nhau theo chính sách so sánh.

Vì `left` và `right` là hai phần của input, hợp đồng của `merge` cho phép kết luận cả kết quả được sắp **và** giữ nguyên đa tập phần tử.

**Kết thúc:** Với `n>1`, split phải tạo hai phần có kích thước **nhỏ hơn n**; nếu luôn trả `left=xs` và `right=[]` thì một lời gọi con không giảm và thuật toán không dừng.

### Bất biến khi merge hai danh sách

Nếu merge dùng `i,j,out`, một bất biến hữu ích:

- `out` đã sắp.
- `out` chứa đúng toàn bộ phần tử prefix `left[0,i)` và `right[0,j)`.
- Mọi phần tử trong `out` không lớn hơn phần tử tiếp theo được chọn (khi hai input đã sắp và thuật toán chọn phần tử nhỏ hơn đầu mỗi suffix).

Bất biến này bảo vệ cả **thứ tự** và **không mất phần tử**. Độ đo giảm của vòng merge là tổng số phần tử chưa tiêu thụ:

\[
(|left|-i)+(|right|-j).
\]

Càng nhiều luật cần chứng minh, càng phải chọn bất biến đủ mạnh cho **tất cả hậu điều kiện**, không chỉ một luật thuận tiện.

## 28. Quy nạp và memoization: giảm công việc, không đổi công thức

Một implementation Fibonacci đệ quy thuần nhưng chậm:

~~~java
static long fib(int n) {
    if (n <= 1) {
        return n;
    }
    return fib(n - 1) + fib(n - 2);
}
~~~

mô tả đúng recurrence trên miền số tự nhiên nếu input và số học hợp lệ. Thêm memoization làm giảm số lần tính lặp, nhưng vẫn phải giữ cùng kết quả:

~~~java
import java.util.HashMap;
import java.util.Map;

static long fibMemoSmall(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException(
                "n ngoài miền Fibonacci long");
    }

    Map<Integer, Long> cache = new HashMap<>();
    return fibMemo(n, cache);
}

private static long fibMemo(
        int n,
        Map<Integer, Long> cache
) {
    if (n <= 1) {
        return n;
    }

    Long known = cache.get(n);
    if (known != null) {
        return known;
    }

    long result = Math.addExact(
            fibMemo(n - 1, cache),
            fibMemo(n - 2, cache)
    );
    cache.put(n, result);
    return result;
}
~~~

Với định nghĩa `F(0)=0`, `F(1)=1`, `F(92)` vừa `long` có dấu, còn `F(93)` không vừa. Giới hạn 92 tránh tràn cho ví dụ.

### Bất biến cache

Với mọi entry \((k,v)\) trong `cache`:

\[
v=F(k).
\]

- Lúc đầu, cache rỗng: bất biến đúng hiển nhiên.
- Nếu đọc cache có entry, dùng ngay giá trị đúng nhờ giả định bất biến.
- Nếu chưa có entry, gọi đệ quy trên `n-1`/`n-2` rồi cộng; theo quy nạp thu được `F(n)`, sau đó lưu `(n,F(n))`, bất biến vẫn đúng.

**Độ đo giảm** của các lời gọi chưa có cache vẫn là `n`; memoization có thể trả sớm, không tạo vòng gọi mới.

Map mutable ở đây là **chi tiết cục bộ** của một lời gọi `fibMemoSmall`, không bị lộ ra ngoài. Vì input hợp lệ cho cùng output, function có thể được xem là **thuần theo hành vi quan sát được** trong phạm vi giả định của ví dụ. Tuy nhiên, đổi cache thành static mutable toàn cục cần xem lại concurrent access, lifetime và ràng buộc purity.

### Không suy rằng cache hóa luôn đúng

Nếu hàm gốc đọc đồng hồ, random, I/O hoặc input mutable, việc cache theo tham số nhìn thấy có thể thay đổi ý nghĩa chương trình. Memoization dựa trên tính chất **cùng đầu vào đầy đủ cho cùng kết quả**; đó là điều phải chứng minh hoặc bảo đảm bằng hợp đồng.

## 29. Khi nào suy luận bằng quy nạp không đủ: lazy streams và phép tính vô hạn?

Với dữ liệu hữu hạn, ta chứng minh thuật toán đệ quy **kết thúc** bằng một độ đo giảm. Nhưng một luồng số vô hạn như:

~~~text
0, 1, 2, 3, 4, 5, ...
~~~

không có một cơ sở kết thúc chung cho việc “tạo ra toàn bộ luồng”. Nếu định nghĩa cấu trúc lazy, mục tiêu có thể đổi từ:

> “Hàm tạo xong toàn bộ giá trị và dừng”

sang:

> “Khi yêu cầu `k` phần tử, chương trình sinh được `k` phần tử đầu đúng trong thời gian hữu hạn”.

Đó là ý tưởng **productivity** của các định nghĩa đồng đệ quy (*corecursion*) hoặc streams lười, khác với termination toàn phần của phép tính trả một giá trị hữu hạn.

Trong Java Stream API:

~~~java
import java.util.List;
import java.util.stream.Stream;

List<Integer> firstFive =
        Stream.iterate(0, n -> n + 1)
                .limit(5)
                .toList();

System.out.println(firstFive); // [0, 1, 2, 3, 4]
~~~

`Stream.iterate` biểu diễn nguồn có thể phát sinh vô hạn phần tử; `limit(5)` giới hạn tiêu thụ, nên terminal operation lấy năm phần tử. Nhưng đừng khái quát thành “mọi pipeline lazy đều sẽ kết thúc”: một `filter` không bao giờ tìm thấy phần tử thỏa trên nguồn vô hạn có thể chạy mãi nếu một terminal operation đòi phần tử như vậy.

Bài này tập trung vào **recursion trên miền hữu hạn và phép tính cần dừng**. Với dữ liệu vô hạn, cần khung suy luận khác về productivity, fairness, short-circuiting và tác dụng phụ.

## 30. Từ chứng minh sang kiểm thử: property-based tests

Chứng minh quy nạp trả lời **vì sao** thuật toán đúng với mọi input thỏa giả định toán học; kiểm thử giúp xác minh **implementation cụ thể** tuân công thức, base case và các giả định ấy.

Một bộ test tốt nên có ba lớp:

1. **Ví dụ cố định:** trường hợp rỗng, một phần tử, nhiều phần tử, âm/dương, phần tử trùng.
2. **Property-based testing:** sinh nhiều input đúng miền và kiểm tra các luật hay oracle độc lập.
3. **Regression test:** giữ lại phản ví dụ tối giản từ những bug đã tìm thấy.

### Kiểm thử bất biến accumulator và binary search bằng jqwik

Đoạn dưới dùng jqwik 1.x trên JUnit Platform (cần dependency test phù hợp dự án). Đặt class cùng package với `RecursionProofWorkshop` ở mục 20:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.Arrays;

class RecursionProperties {

    @Provide
    Arbitrary<int[]> smallArrays() {
        return Arbitraries.integers()
                .between(-1_000, 1_000)
                .list()
                .ofMinSize(0)
                .ofMaxSize(60)
                .map(list -> list.stream()
                        .mapToInt(Integer::intValue)
                        .toArray());
    }

    @Provide
    Arbitrary<int[]> sortedArrays() {
        return smallArrays()
                .map(source -> {
                    int[] copy = source.clone();
                    Arrays.sort(copy);
                    return copy;
                });
    }

    @Provide
    Arbitrary<Integer> targetValues() {
        return Arbitraries.integers()
                .between(-1_200, 1_200);
    }

    @Property(tries = 250)
    void sumMatchesLoop(
            @ForAll("smallArrays") int[] values
    ) {
        long expected = 0L;
        for (int value : values) {
            expected += value;
        }

        long actual =
                RecursionProofWorkshop.sumArray(values);

        if (actual != expected) {
            throw new AssertionError(
                    "Sai tổng với " + Arrays.toString(values));
        }
    }

    @Property(tries = 250)
    void searchRespectsContract(
            @ForAll("sortedArrays") int[] values,
            @ForAll("targetValues") int target
    ) {
        int found =
                RecursionProofWorkshop.binarySearchSorted(
                        values, target);

        boolean contained = false;
        for (int value : values) {
            if (value == target) {
                contained = true;
                break;
            }
        }

        if (found == -1) {
            if (contained) {
                throw new AssertionError(
                        "Bỏ sót target=" + target);
            }
        } else {
            if (found < 0 || found >= values.length
                    || values[found] != target) {
                throw new AssertionError(
                        "Chỉ số không hợp lệ");
            }
        }
    }
}
~~~

**Vì sao generator sắp xếp trước?** Đặc tả `binarySearchSorted` yêu cầu mảng không giảm. Nếu generator gửi mảng tùy ý, test vi phạm tiền điều kiện và không còn đánh giá đúng luật đã chứng minh. Nếu muốn kiểm tra API *tự* validate sortedness, phải định nghĩa một contract khác trước rồi xây test tương ứng.

**Vì sao không so trực tiếp chỉ số với `Arrays.binarySearch`?** Khi có duplicate, hai implementation có thể trả **hai chỉ số khác nhau nhưng đều hợp lệ**. Property cần kiểm tra **ý nghĩa kết quả**, không áp một lựa chọn index không được hợp đồng hứa.

**Giới hạn test:** `smallArrays` có tối đa 60 phần tử nên không chạm lỗi stack ở độ sâu lớn; giá trị phần tử giới hạn nên không kiểm tra mọi điều kiện overflow. Muốn bao phủ những ranh giới ấy, cần test bổ sung có định hướng và cân nhắc resource/timeouts.

### Kiểm thử Euclid với oracle độc lập

Một kiểm thử dựa trên `BigInteger.gcd`:

~~~java
import java.math.BigInteger;

for (int a = 0; a <= 100; a++) {
    for (int b = 0; b <= 100; b++) {
        if (a == 0 && b == 0) {
            continue;
        }

        int expected = BigInteger.valueOf(a)
                .gcd(BigInteger.valueOf(b))
                .intValueExact();

        int actual = RecursionProofWorkshop.gcd(a, b);

        if (actual != expected) {
            throw new AssertionError(
                    "GCD sai với (" + a + "," + b + ")");
        }
    }
}
~~~

Ở đây ta dùng **một implementation thư viện độc lập** làm oracle. Điều này giúp bắt bug trong code đệ quy, nhưng vẫn cần đặc tả toán học để biết oracle đang kiểm tra đúng điều gì.

## 31. Phản ví dụ tốt: tìm điều kiện nhỏ nhất làm sai giả thuyết

Những test đầu tiên nên kiểm tra các biên quan trọng của đệ quy:

| Thuật toán | Dữ liệu tối giản | Bug dễ tìm |
| --- | --- | --- |
| Tổng 1..n | `n=0` | Base case trả sai |
| Tổng 1..n | `n=1` | Bỏ sót phần tử đầu |
| Giai thừa | `n=0` | Dùng 0 thay 1 làm đơn vị nhân |
| Fibonacci | `n=2` | Gọi `n-2` hoặc `n-1` sai |
| Tổng mảng | `[]` | Không xử lý mảng rỗng |
| Tổng mảng | `[7]` | Lỗi off-by-one |
| Tổng mảng | `[1,2]` | Nhảy index 2 và bỏ phần tử |
| Tổng mảng | `[-3,3]` | Giả định tổng luôn không âm |
| Cây | `Leaf(5)` | Sai base case |
| Cây | `Branch(Leaf(1),Leaf(2))` | Chỉ duyệt một nhánh |
| Binary search | `[]` | Đọc `a[mid]` khi không có phần tử |
| Binary search | `[7]` | Sai ranh giới `hi` |
| Binary search | `[2,2]` | Giả định không có duplicate |
| Binary search | `[1,5]`, target=3 | Nhận nhầm phần tử gần nhất |
| GCD | `(a,0)` | Base case sai |
| GCD | `(0,b)` | Tham số hoán đổi sai |

Một *shrinker* của property-based testing sẽ cố biến phản ví dụ lớn thành input nhỏ hơn nhưng **vẫn làm property thất bại**. Chẳng hạn, một lỗi tìm kiếm nhị phân chỉ xảy ra khi `hi` được xem là inclusive ở một chỗ và exclusive ở chỗ khác có thể rút về mảng một phần tử; lỗi sumFrom nhảy hai chỉ số có thể rút về `[1,2]`.

### Không shrink ra ngoài tiền điều kiện

Nếu property chứng minh tìm kiếm đúng trên mảng đã sắp, shrinker cần giữ **mảng vẫn đã sắp**. Nếu property chứng minh đệ quy trên `Tree` không rỗng, shrinker phải giữ một `Tree` hợp lệ, ví dụ rút `Branch(Leaf(a),Leaf(b))` thành `Leaf(a)`, không rút thành `null`.

Một phản ví dụ invalid có thể kiểm tra **validation**, nhưng không thể tự bác bỏ chứng minh của thuật toán vốn chỉ tuyên bố đúng trên miền valid.

### Một regression test có ích hơn ảnh chụp stack trace

Giả sử bug bỏ phần tử thứ hai:

~~~java
long result = sumArray(new int[] {1, 2});

if (result != 3L) {
    throw new AssertionError(
            "Regression: không bỏ phần tử khi tăng index");
}
~~~

Khi bug đã được sửa, giữ test này giúp tránh tái diễn. Thêm seed nếu dùng random/property test để hỗ trợ tái hiện, nhưng **input tối giản cố định** thường bền hơn seed khi generator hoặc thư viện thay đổi.

## 32. Khung chứng minh có thể tái sử dụng cho đệ quy

Khi được giao chứng minh một hàm đệ quy mới, có thể theo quy trình sau:

### Bước A — Viết đặc tả trước code

Nêu:

- **Miền** của input (`n>=0`, List không null, Tree finite, mảng đã sắp...).
- **Kết quả mong đợi** bằng công thức, quan hệ hoặc một tập tính chất.
- **Lỗi và phạm vi số học**: input sai được từ chối ra sao? Overflow được xử lý thế nào?
- **Tác dụng phụ cho phép**: hàm thuần hay thay đổi state được khai báo?

### Bước B — Chọn cấu trúc đệ quy

Với số tự nhiên: phân rã `n -> n-1` hoặc những số nhỏ hơn.

Với List: `Empty` hoặc `head + tail`.

Với Tree: `Leaf` hoặc `Branch(left,right)`.

Với tìm kiếm: khoảng ứng viên `[lo,hi)`.

Với Euclid: cặp `(a,b)` chuyển thành `(b,a%b)`.

### Bước C — Xác định base cases

Mỗi trường hợp cơ sở cần được:

1. Nhận diện chính xác.
2. Trả về đúng giá trị theo đặc tả.
3. Không thực hiện lời gọi con vô hạn.
4. Bao phủ mọi dạng input nhỏ nhất hợp lệ.

### Bước D — Nêu giả thuyết quy nạp rõ bằng một câu

Ví dụ:

- “`sumFrom(xs,index,acc)` cho đúng tổng suffix + acc.”
- “`sumTree(child)` cho đúng tổng mọi lá trong cây con.”
- “`search(a,target,lo,hi)` tìm được target nếu còn trong khoảng ứng viên.”
- “Mọi entry trong cache Fibonacci đều là giá trị `F(k)` đúng.”

Một mệnh đề **đúng nhưng quá yếu** sẽ không đủ cho bước chứng minh.

### Bước E — Kiểm tra từng lời gọi con

- Input con còn trong miền không?
- Nó nhỏ hơn theo độ đo nào?
- Có nhánh nào không giảm?
- Dữ liệu có bị sửa giữa hai lời gọi không?

### Bước F — Chứng minh phép kết hợp

Phải chỉ rõ:

\[
\text{Đúng các kết quả con}
\quad\Longrightarrow\quad
\text{Đúng kết quả hiện tại}.
\]

Với tổng, là phép cộng head/suffix; với merge sort, là hợp đồng của `merge`; với binary search, là tính sorted để loại bỏ nửa khoảng.

### Bước G — Chứng minh termination

Tìm \(\mu\) có miền well-founded:

- `n` trên số tự nhiên.
- `size-index`.
- Số node chưa xét.
- Chiều dài khoảng `hi-lo`.
- Tham số `b` của Euclid.
- Cặp lexicographic khi cần.

Chứng minh **mọi nhánh đệ quy** làm giảm \(\mu\), và base cases chặn lời gọi khi không thể giảm tiếp.

### Bước H — Đối chiếu môi trường triển khai

Xét giới hạn `int/long`, null, stack, mutable alias, concurrency, resource và hành vi exception. Một chứng minh đúng trên số tự nhiên không tự chứng minh rằng implementation trên mọi `int` sẽ chạy bình thường.

### Bước I — Tạo test có chủ đích

Thử base case, một bước quy nạp, biên, những nhánh phân kỳ, cấu trúc sâu, dữ liệu trùng và lỗi theo miền. Dùng oracle độc lập khi có thể.

### Bước J — Ghi lại điều chưa chứng minh

Một ghi chú tốt có thể nói:

> “Hàm đúng cho mảng `int[]` không bị sửa trong khi gọi; mảng có độ dài đủ nhỏ để không làm tràn stack. Về mặt thuật toán, mọi lời gọi giảm `length-index` và bảo toàn tổng prefix. Để hỗ trợ mảng rất lớn trong production, triển khai vòng lặp.”

Cách diễn đạt có điều kiện như vậy **đáng tin cậy hơn lời hứa ‘luôn đúng’**.

## 33. Bảng kiểm khi review code đệ quy

| Câu hỏi | Điều cần quan sát |
| --- | --- |
| Có đặc tả input/output rõ? | Không chỉ dựa vào tên method |
| Base case có đúng? | Rỗng, singleton, 0/1 |
| Tiền điều kiện có được bảo vệ? | Negative, null, unsorted |
| Mọi lời gọi con nhỏ hơn? | Biến đo giảm nghiêm ngặt |
| Có bất biến mạnh đủ? | Nối state hiện tại tới kết quả |
| Có giữ đúng số phần tử? | Không mất/đếm trùng trong fold/sort |
| Có đệ quy trên cấu trúc hữu hạn? | Tránh cycle, graph sai giả định |
| Có tràn số? | `addExact`, `multiplyExact`, BigInteger |
| Có rủi ro stack? | Độ sâu tối đa, tail-call không bảo đảm |
| Dữ liệu có mutable? | Snapshot, ownership, đồng bộ |
| Có callback không thuần? | Order, I/O và tác dụng phụ |
| Có cache? | Bất biến entry, key, lifecycle |
| Có concurrency? | Dữ liệu nhất quán và safe publication |
| Có property tests? | Miền đúng, shrink giữ tiền điều kiện |
| Có regression từ bug thật? | Input nhỏ, expected/actual rõ |
| Có đoạn code dùng preview? | Chỉ dùng cú pháp Java 17 chuẩn |
| Có giải pháp lặp đơn giản hơn? | Chọn đúng mức độ phức tạp |

**Không nhất thiết dùng recursion cho mọi bài toán**. Một vòng lặp rõ ràng với invariant được chứng minh có thể là lựa chọn phù hợp hơn khi xử lý hàng triệu phần tử. Trong FP, điều cốt lõi là **hàm có hợp đồng rõ, ít state ẩn và có thể suy luận**, không phải cấm mọi vòng lặp.

## 34. Bài tập vận dụng: tự lập chứng minh, không chỉ chạy test

Mỗi bài nên trả lời tối thiểu: **đặc tả**, **trường hợp cơ sở**, **giả thuyết/bất biến**, **bước duy trì**, **độ đo dừng**, **giới hạn implementation**. Khi bài yêu cầu tìm lỗi, hãy đưa một phản ví dụ nhỏ và giải thích **mệnh đề nào không còn đúng**.

**Bài 1 — tiền điều kiện.** Hàm `sum(n) = n + sum(n-1)` có base case `n==0`. Tại sao `n=-1` không thỏa một chứng minh quy nạp trên số tự nhiên? Thiết kế cách xử lý input âm.

**Bài 2 — quy nạp tổng.** Chứng minh `sumTo(n)` tính \(\sum_{k=1}^{n}k\) với mọi \(n\ge0\), nếu giả định các phép cộng không tràn và chương trình có đủ tài nguyên thực thi.

**Bài 3 — base case giai thừa.** Một người viết `if(n==0) return 0`. Xác định lỗi, phản ví dụ và base case đúng.

**Bài 4 — termination.** Hàm `f(n)` gọi `f(n)` khi `n>0`, có `if(n==0) return 0`. Vì sao không đủ để chứng minh dừng? Đề xuất một biến đo và cách sửa.

**Bài 5 — hai lời gọi đệ quy.** Với Fibonacci, nêu giả thuyết quy nạp mạnh và chứng minh cả hai tham số `n-1`/`n-2` đều thuộc miền khi `n>=2`.

**Bài 6 — accumulator.** Với `sumFrom(xs,index,acc)`, viết bất biến theo prefix. Tại sao `acc>=0` là sai hoặc quá yếu khi List có số âm?

**Bài 7 — chuyển bất biến.** Với mảng `[3,-1,5]`, liệt kê `(index,acc)` ở các bước của `sumFrom`, giải thích quan hệ với tổng prefix.

**Bài 8 — biến đo.** Tại sao \(\mu=n-index\) giảm khi tăng `index` thêm 1? Điều gì xảy ra nếu tăng `index` thêm 2 nhưng chỉ cộng một phần tử?

**Bài 9 — vòng lặp.** Chuyển `sumFrom` sang `while`. Chứng minh ba bước khởi tạo, duy trì, kết thúc của cùng bất biến.

**Bài 10 — linked list.** Với kiểu `List=Empty|Cons(head,tail)`, chứng minh bằng quy nạp cấu trúc rằng hàm `length` trả đúng số phần tử.

**Bài 11 — cây.** Với `Tree=Leaf(v)|Branch(l,r)`, chứng minh `sumTree` tính đúng tổng giá trị lá.

**Bài 12 — duyệt cây lặp.** Dùng `Deque<Tree> pending` và `acc` để cộng lá; đề xuất một bất biến bảo toàn tổng giữa các cây chờ và các lá đã cộng.

**Bài 13 — graph.** Tại sao chứng minh dừng của tree recursion không áp dụng trực tiếp cho graph có chu trình? Cần thêm thông tin trạng thái nào khi duyệt từng node một lần?

**Bài 14 — binary search.** Với `[1,3,5,7,9]` và target 7, ghi `[lo,hi)`, `mid` qua từng bước. Nêu lý do mỗi lần thu hẹp không bỏ sót target.

**Bài 15 — off-by-one.** Trong binary search dùng đoạn `[lo,hi)`, vì sao nhánh `a[mid]<target` phải dùng `lo=mid+1` thay vì `lo=mid`? Với mảng một phần tử, sai lệch nào có thể làm không dừng?

**Bài 16 — tiền điều kiện sorted.** Với mảng chưa sắp, có thể dùng chứng minh loại bỏ nửa khoảng như trước không? Cần sửa contract hay thuật toán?

**Bài 17 — Euclid.** Trace `gcd(48,18)`, chứng minh bất biến \(\gcd(a,b)\) được bảo toàn và độ đo `b` giảm.

**Bài 18 — cặp tham số.** Cho quá trình xử lý ma trận ở mục 19, giải thích tại sao `remainingRows + remainingColumns` có thể tăng khi đổi hàng nhưng cặp từ điển vẫn giảm.

**Bài 19 — tràn số.** Vì sao hàm `n*(n+1)/2` với kiểu int có thể sai ngay cả khi công thức toán học đúng? Viết một bản có miền và kiểu số rõ.

**Bài 20 — stack và tail recursion.** Viết hai phiên bản tính tổng mảng: một tail recursive và một loop. Tại sao không được tuyên bố chúng có cùng nhu cầu stack trong Java 17?

**Bài 21 — merge sort.** Chứng minh chỉ “kết quả đã sắp” không đủ. Nêu hai bất biến cần cho `merge` để chứng minh tính đúng của merge sort.

**Bài 22 — memoization.** Với Fibonacci có cache, phát biểu bất biến cho mỗi entry. Nếu cache bị một thread khác ghi giá trị sai, chứng minh còn hợp lệ không?

**Bài 23 — map trên cây.** Chứng minh `mapTree(t,id)=t` theo equality cấu trúc. Chứng minh tiếp luật composition với hai hàm thuần `f,g`.

**Bài 24 — property testing.** Viết generator tạo mảng đã sắp và property cho binary search. Vì sao không nên so sánh hai chỉ số cụ thể khi có duplicate?

**Bài 25 — phản ví dụ tối giản.** Với hàm cộng `xs[index]` rồi gọi `index+2`, tìm một mảng ngắn nhất thể hiện sai kết quả, nêu bất biến bị phá.

**Bài 26 — tổng hợp.** Chọn một thuật toán đệ quy của bạn (đếm node cây, duyệt thư mục, tính lũy thừa nhị phân hoặc xử lý chuỗi), viết bản chứng minh **đúng đắn bộ phận + kết thúc + giới hạn Java**. Sau đó tạo ít nhất bốn test gồm base case, bước quy nạp, input sai miền và input gần ranh giới.

## 35. Gợi ý đối chiếu và hướng lập luận

Các gợi ý dưới đây là **khung kiểm tra**, không phải thay toàn bộ chứng minh. Người học nên tự viết mệnh đề ở mỗi bước, chỉ rõ input/đầu ra và không bỏ qua miền.

1. **Miền tổng:** Chứng minh chỉ áp dụng cho \(n\in\mathbb{N}_0\). `-1` đi xa khỏi 0; từ chối số âm hoặc đổi đặc tả/độ đo.
2. **Tổng n:** Cơ sở `sum(0)=0`. Bước từ `sum(n-1)` đúng suy ra `sum(n)=n+sum(n-1)` đúng. Độ đo n.
3. **Giai thừa:** `0! = 1`, không phải 0. Với `n=0`, kết quả 0 là phản ví dụ trực tiếp; với `n>0`, mọi kết quả cũng nhân phải 0.
4. **Gọi lại cùng n:** Không có độ đo giảm; thay bằng lời gọi `f(n-1)` nếu recurrence và kết quả mục tiêu cho phép.
5. **Fibonacci:** Giả thuyết mọi `k<n` đúng; khi `n>=2`, cả `n-1` và `n-2` đều không âm, nhỏ hơn n.
6. **Accumulator:** \(acc=\sum_{k=0}^{index-1}xs[k]\). Với số âm, acc có thể âm; “acc>=0” không phải bất biến và không đủ chứng minh.
7. **Trace:** `(0,0) -> (1,3) -> (2,2) -> (3,7)`; mỗi acc bằng tổng prefix có độ dài index.
8. **Độ đo:** `n-index` giảm đúng một khi index tăng một. Nếu nhảy hai mà chỉ cộng một, độ đo vẫn giảm nhưng **bất biến tổng prefix** sai.
9. **While:** Khởi tạo `(0,0)`; duy trì qua `acc+=xs[index];index++`; kết thúc `index=n`, suy ra acc là tổng.
10. **Length List:** `length(Empty)=0`; `length(Cons(x,xs))=1+length(xs)`; dùng giả thuyết trên tail.
11. **Tree:** `Leaf(v)` trả v; `Branch(l,r)` trả tổng của hai cây con đã đúng; số node giảm trên mỗi nhánh.
12. **Pending:** \(acc+\sum_{t\in pending}V(t)=V(root)\), với các subtree pending được tính theo số lần xuất hiện trong frontier.
13. **Cycle:** Một node có thể trở lại qua edge; cần visited/frontier và một biến đo cho số node finite chưa xử lý.
14. **Binary search:** Ban đầu `[0,5)`, mid=2 là 5 <7 nên `[3,5)`, mid=4 là 9 >7 nên `[3,4)`, mid=3 là 7, trả 3.
15. **Off-by-one:** Vì `a[mid]<target` nên mid chắc chắn không phải đáp án. Nếu giữ mid với khoảng một phần tử, vòng gọi có thể lặp không giảm.
16. **Unsorted:** Không còn cơ sở loại trừ nửa khoảng; validate sort hoặc dùng linear search/algorithm khác.
17. **Euclid:** `(48,18)->(18,12)->(12,6)->(6,0)`. Ước chung không đổi khi chuyển `(a,b)` thành `(b,a%b)`; b giảm.
18. **Lexicographic:** Khi xuống hàng, thành phần hàng giảm nên cặp giảm dù cột reset thành giá trị lớn.
19. **Overflow:** `int` tính phép nhân trong miền 32 bit trước phép chia; dùng cast lên long trước nhân với giới hạn n thích hợp hoặc `BigInteger`.
20. **Tail recursion:** Cùng quan hệ bất biến có thể chuyển sang while; JVM/Java không hứa loại frame đệ quy đuôi.
21. **Merge sort:** Sortedness + permutation/multiset preservation; merge phải duy trì cả trật tự lẫn số lần xuất hiện mỗi phần tử.
22. **Cache:** Mọi `cache[k]` bằng `F(k)`; nếu một entry bị sửa sai, nhánh cache hit không còn cơ sở quy nạp.
23. **MapTree:** Cơ sở Leaf và bước Branch. Identity giữ từng leaf; composition dùng `g(f(x))` ở Leaf và giả thuyết cho hai cây con. So theo value, không reference.
24. **Binary property:** Sinh List rồi sort; nếu trả index, index phải trong miền và trỏ đúng target; nếu -1, linear contains phải false. Duplicate cho phép nhiều index đúng.
25. **Skip bug:** `[1,2]` cho 1 thay 3. Quan hệ `acc=tổng prefix [0,index)` không duy trì sau khi index tăng hai.
26. **Tự chọn:** Cần pre/post rõ, base/step, độ đo well-founded, mọi nhánh tiến triển, không giấu điều kiện stack/overflow/mutation/concurrency.

## 36. Tổng kết: bất biến nói điều gì luôn đúng, quy nạp giải thích vì sao

Ta có thể hình dung quy trình chứng minh như sau:

~~~text
ĐẶC TẢ (miền + kết quả)
          |
          v
 CHỌN CẤU TRÚC ĐỆ QUY
          |
          +--> Base case: đúng theo đặc tả?
          |
          +--> Bước đệ quy:
          |      input con hợp lệ?
          |      giả thuyết con đủ mạnh?
          |      phép kết hợp có đúng?
          |
          +--> Invariant:
          |      ý nghĩa của state trung gian
          |      được bảo toàn qua bước chuyển?
          |
          +--> Termination:
          |      độ đo well-founded giảm ở mọi nhánh?
          |
          v
  ĐÚNG ĐẮN TOÀN PHẦN
  (trong mô hình/miền đã nêu)
          |
          v
  ĐỐI CHIẾU TRIỂN KHAI
  overflow, stack, alias, I/O, concurrency
          |
          v
  PROPERTY TESTS + REGRESSION TESTS
~~~

**Ba trụ cột của suy luận đệ quy** cần được nhớ:

- **Quy nạp** kết nối tính đúng của các trường hợp cơ sở và bài toán con với tính đúng của toàn bộ bài toán.
- **Bất biến** kết nối những tham số/state trung gian với kết quả mục tiêu, đặc biệt khi có accumulator, khoảng chỉ số, hàng đợi node hoặc cache.
- **Biến đo giảm** chứng minh lời gọi không thể tiếp tục vô hạn trong một miền có thứ tự well-founded, miễn mỗi nhánh đều tiến về cơ sở.

Khi gặp thuật toán tổng, `index`/`acc` giúp chứng minh không bỏ sót phần tử. Khi gặp cây, quy nạp cấu trúc giúp chứng minh tổng, map, fold. Với binary search, khoảng `[lo,hi)` phải luôn chứa mọi ứng viên còn có thể đúng. Với Euclid, cặp tham số thay đổi nhưng `gcd` bất biến. Với merge sort, phải bảo toàn cả **tính sắp xếp** và **đa tập dữ liệu**. Những ý tưởng này áp dụng rộng hơn một ngôn ngữ hay một đoạn mã.

**Ghi nhớ:** Đừng chứng minh bằng câu “hàm đúng vì nó gọi chính nó”. Hãy nêu chính xác **cái gì đúng ở cơ sở, cái gì được giả định ở bài toán nhỏ hơn, cái gì được bảo toàn sau bước chuyển, và vì sao bài toán nhỏ hơn sẽ dừng**. Trong Java 17, phải bổ sung các điều kiện triển khai về số học, stack, null, cấu trúc hữu hạn và dữ liệu mutable; một chứng minh trên số nguyên toán học không tự biến thành bảo đảm tài nguyên JVM vô hạn. Khi các đầu vào bất biến và hàm thuần, lập luận quy nạp dễ giữ ổn định hơn. Khi có hiệu ứng, hãy đưa chúng vào đặc tả hoặc cô lập ở ranh giới, rồi kết hợp chứng minh với kiểm thử có mục tiêu.








