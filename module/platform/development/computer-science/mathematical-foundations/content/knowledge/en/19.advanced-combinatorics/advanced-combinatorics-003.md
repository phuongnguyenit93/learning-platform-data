# Tam giác Pascal và các đồng nhất thức tổ hợp

Tam giác Pascal sắp xếp các hệ số tổ hợp thành một cấu trúc mà mỗi giá trị bên trong bằng tổng hai giá trị phía trên. Từ quy tắc đơn giản này, ta có thể nhận ra và chứng minh nhiều công thức về tập con, khai triển nhị thức, đường đi và số cấu hình.

Trong toán học cho khoa học máy tính, tam giác Pascal còn là một ví dụ rõ ràng về quan hệ giữa **mô hình đếm**, **hệ thức truy hồi** và **quy hoạch động**. Các đồng nhất thức giúp biến đổi tổng, kiểm tra công thức và giải thích vì sao hai thuật toán đếm khác nhau cho cùng một kết quả.

## 1. Hệ số tổ hợp và quy ước chỉ số

Với số nguyên \(n\ge0\) và \(0\le k\le n\), ký hiệu

\[
\binom{n}{k}
\]

là số cách chọn một tập con có \(k\) phần tử từ một tập có \(n\) phần tử phân biệt. Thứ tự chọn không tạo ra kết quả mới.

Công thức giai thừa là

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!},
\qquad 0!=1.
\]

Để viết các tổng và hệ thức gọn hơn, ta dùng quy ước

\[
\binom{n}{k}=0\quad\text{khi }k<0\text{ hoặc }k>n,
\qquad n\ge0.
\]

Quy ước này phù hợp với ý nghĩa đếm: không thể chọn số phần tử âm hoặc chọn nhiều hơn số phần tử hiện có. Nó không có nghĩa được phép thay các số đó trực tiếp vào công thức giai thừa.

Các giá trị biên:

\[
\binom{n}{0}=\binom{n}{n}=1,
\qquad \binom00=1.
\]

Có đúng một tập con rỗng, và có đúng một cách lấy toàn bộ tập ban đầu.

Một **đồng nhất thức tổ hợp** là một đẳng thức đúng với mọi giá trị chỉ số trong miền đã nêu. Kiểm tra vài giá trị giúp phát hiện lỗi, nhưng không thay thế chứng minh cho toàn bộ miền.

## 2. Xây dựng tam giác Pascal

Đánh số hàng và vị trí trong hàng bắt đầu từ 0. Hàng \(n\) gồm các số

\[
\binom n0,\binom n1,\ldots,\binom nn.
\]

Những hàng đầu tiên:

```text
n = 0                 1
n = 1               1   1
n = 2             1   2   1
n = 3           1   3   3   1
n = 4         1   4   6   4   1
n = 5       1   5  10  10   5   1
n = 6     1   6  15  20  15   6   1
n = 7   1   7  21  35  35  21   7   1
```

Hai biên đều là 1. Mỗi số bên trong bằng tổng hai số ở hàng trước nằm ngay phía trên nó. Ví dụ:

\[
\binom62=\binom51+\binom52=5+10=15.
\]

Quy tắc tổng quát là **đồng nhất thức Pascal**:

\[
\boxed{\binom nk=\binom{n-1}{k-1}+\binom{n-1}{k}},
\qquad n\ge1.
\]

Với quy ước hệ số ngoài phạm vi bằng 0, công thức áp dụng cả tại \(k=0\) và \(k=n\).

### Chứng minh bằng cách chia trường hợp

Cần chọn \(k\) phần tử từ tập \(X\) có \(n\) phần tử. Cố định một phần tử \(a\in X\).

- Nếu tập con được chọn chứa \(a\), cần chọn thêm \(k-1\) phần tử từ \(n-1\) phần tử còn lại: có \(\binom{n-1}{k-1}\) cách.
- Nếu tập con không chứa \(a\), chọn đủ \(k\) phần tử từ \(n-1\) phần tử còn lại: có \(\binom{n-1}{k}\) cách.

Hai trường hợp không giao nhau và bao phủ mọi tập con cần đếm. Theo quy tắc cộng, tổng của chúng bằng \(\binom nk\).

Đây là một mẫu lập luận quan trọng: chia đối tượng theo một thuộc tính nhị phân, rồi đếm riêng từng trường hợp.

## 3. Tính đối xứng của mỗi hàng

Mỗi hàng của tam giác Pascal đối xứng qua tâm vì

\[
\boxed{\binom nk=\binom n{n-k}},\qquad 0\le k\le n.
\]

**Chứng minh bằng phần bù:** với mỗi tập con \(S\subseteq X\) có \(k\) phần tử, tập \(X\setminus S\) có \(n-k\) phần tử. Lấy phần bù lần nữa khôi phục \(S\), nên phép lấy phần bù là một song ánh giữa hai loại tập con.

Ví dụ, chọn 2 người tham gia từ 7 người tương đương với chọn 5 người không tham gia:

\[
\binom72=\binom75=21.
\]

Về tính toán, đối xứng cho phép thay \(k\) bằng \(\min(k,n-k)\), giúp giảm số bước khi tính một hệ số riêng lẻ bằng công thức nhân chia.

Các đường chéo đầu cũng có ý nghĩa đếm trực tiếp:

| Hệ số | Công thức | Ý nghĩa |
|---|---|---|
| \(\binom n0\) | 1 | Chọn tập rỗng |
| \(\binom n1\) | \(n\) | Chọn một phần tử |
| \(\binom n2\) | \(n(n-1)/2\) | Chọn một cặp không có thứ tự |
| \(\binom n3\) | \(n(n-1)(n-2)/6\) | Chọn một bộ ba không có thứ tự |

Các công thức trong bảng được hiểu trên miền mà số phần tử chọn không vượt \(n\).

## 4. Khai triển nhị thức: vì sao các hệ số xuất hiện?

Với \(n\ge0\), định lý nhị thức cho biết:

\[
\boxed{(x+y)^n=\sum_{k=0}^{n}\binom nk x^{n-k}y^k}.
\]

Xét tích gồm \(n\) thừa số giống nhau:

\[
(x+y)(x+y)\cdots(x+y).
\]

Để tạo một hạng \(x^{n-k}y^k\), phải chọn \(y\) trong đúng \(k\) thừa số và chọn \(x\) trong các thừa số còn lại. Có \(\binom nk\) cách chọn \(k\) vị trí đó. Những lựa chọn này tạo ra cùng một đơn thức nên hệ số của nó là \(\binom nk\).

Ví dụ, hàng 4 cho ngay:

\[
(x+y)^4=x^4+4x^3y+6x^2y^2+4xy^3+y^4.
\]

Điểm nối giữa đại số và tổ hợp nằm ở ý nghĩa của hệ số: nó đếm số lựa chọn dẫn đến cùng một dạng hạng tử.

## 5. Tổng một hàng và tổng luân phiên

### 5.1. Tổng một hàng bằng \(2^n\)

\[
\boxed{\sum_{k=0}^{n}\binom nk=2^n},\qquad n\ge0.
\]

**Chứng minh bằng đếm tập con:** một tập có \(n\) phần tử có \(2^n\) tập con vì mỗi phần tử có hai trạng thái: được chọn hoặc không được chọn. Nếu chia các tập con theo kích thước \(k\), số lượng ở mỗi nhóm là \(\binom nk\). Cộng các nhóm cho vế trái.

**Chứng minh bằng nhị thức:** thay \(x=y=1\) vào khai triển \((x+y)^n\).

Ví dụ, hàng 5 có tổng

\[
1+5+10+10+5+1=32=2^5.
\]

### 5.2. Tổng luân phiên bằng 0 khi \(n\ge1\)

\[
\boxed{\sum_{k=0}^{n}(-1)^k\binom nk=0},\qquad n\ge1.
\]

Thay \(x=1\), \(y=-1\) vào định lý nhị thức, ta được \((1-1)^n=0\).

Đẳng thức còn có chứng minh bằng song ánh. Cố định một phần tử \(a\) của tập ban đầu. Với mỗi tập con \(S\), đổi trạng thái của \(a\): nếu \(a\in S\) thì bỏ nó, nếu \(a\notin S\) thì thêm nó. Phép đổi này ghép mỗi tập con có kích thước chẵn với một tập con có kích thước lẻ, và làm hai chiều được.

Do đó, khi \(n\ge1\):

\[
\sum_{\substack{0\le k\le n\\k\text{ chẵn}}}\binom nk
=
\sum_{\substack{0\le k\le n\\k\text{ lẻ}}}\binom nk
=2^{n-1}.
\]

Trường hợp \(n=0\) phải tách riêng: chỉ có tập rỗng, nên tổng phía chẵn bằng 1, tổng phía lẻ bằng 0 và tổng luân phiên bằng 1.

Tính triệt tiêu chẵn–lẻ này cũng giải thích các dấu cộng trừ trong nhiều công thức bù trừ.

## 6. Đồng nhất thức “gậy khúc côn cầu”

Với \(n\ge r\ge0\):

\[
\boxed{\sum_{i=r}^{n}\binom ir=\binom{n+1}{r+1}}.
\]

Tên gọi mô tả hình dạng của các vị trí được cộng và vị trí kết quả trên tam giác Pascal.

Ví dụ:

\[
\binom22+\binom32+\binom42+\binom52
=1+3+6+10
=20
=\binom63.
\]

### Chứng minh bằng phần tử lớn nhất

Đếm các tập con có \(r+1\) phần tử của \(\{1,2,\ldots,n+1\}\). Tổng số là \(\binom{n+1}{r+1}\).

Nếu phần tử lớn nhất bằng \(i+1\), thì \(r\) phần tử còn lại phải được chọn từ \(\{1,2,\ldots,i\}\), có \(\binom ir\) cách. Phần tử lớn nhất chạy từ \(r+1\) đến \(n+1\), tương ứng với \(i=r,\ldots,n\).

Mỗi tập con có duy nhất một phần tử lớn nhất, nên các trường hợp tạo thành một phân hoạch của tập đối tượng cần đếm.

### Chứng minh bằng tổng triệt tiêu

Từ đồng nhất thức Pascal:

\[
\binom ir=\binom{i+1}{r+1}-\binom i{r+1}.
\]

Cộng theo \(i=r,\ldots,n\), các hạng ở giữa triệt tiêu:

\[
\sum_{i=r}^{n}\binom ir
=\binom{n+1}{r+1}-\binom r{r+1}
=\binom{n+1}{r+1}.
\]

Với \(r=1\), công thức trở thành tổng quen thuộc:

\[
1+2+\cdots+n=\binom{n+1}{2}=\frac{n(n+1)}2.
\]

## 7. Đồng nhất thức Vandermonde

Cho \(m,n\ge0\) và \(0\le r\le m+n\). Khi đó:

\[
\boxed{\sum_{k=0}^{r}\binom mk\binom n{r-k}=\binom{m+n}{r}}.
\]

Quy ước hệ số ngoài phạm vi bằng 0 giúp không phải viết riêng cận \(\max(0,r-n)\) và \(\min(m,r)\). Những giá trị \(k\) không khả thi tự đóng góp 0.

### Chứng minh bằng hai nhóm đối tượng

Có hai nhóm rời nhau: nhóm thứ nhất có \(m\) phần tử, nhóm thứ hai có \(n\) phần tử. Cần chọn tổng cộng \(r\) phần tử.

- Chọn trực tiếp từ hợp hai nhóm có \(m+n\) phần tử: \(\binom{m+n}{r}\) cách.
- Nếu chọn \(k\) phần tử từ nhóm thứ nhất, phải chọn \(r-k\) phần tử từ nhóm thứ hai: \(\binom mk\binom n{r-k}\) cách.

Các giá trị khác nhau của \(k\) là các trường hợp rời nhau. Cộng theo \(k\) cho vế trái.

Ví dụ, chọn 3 người từ hai nhóm lần lượt có 3 và 4 người:

\[
\begin{aligned}
\binom73
&=\binom30\binom43
+\binom31\binom42
+\binom32\binom41
+\binom33\binom40\\
&=4+18+12+1=35.
\end{aligned}
\]

### Liên hệ với phép nhân đa thức

Ta có

\[
(1+x)^m(1+x)^n=(1+x)^{m+n}.
\]

Hệ số của \(x^r\) ở vế trái là tổng các tích hệ số có số mũ cộng lại thành \(r\), tức \(\sum_k\binom mk\binom n{r-k}\). Hệ số ở vế phải là \(\binom{m+n}{r}\).

Đây là một dạng **tích chập**: chia một tổng chỉ số thành hai phần, rồi cộng tích số cách của từng phần. Mẫu này thường gặp khi kết hợp hai nhóm cấu hình độc lập trong các bài toán đếm.

## 8. Tổng bình phương của các hệ số

Một hệ quả của Vandermonde là

\[
\boxed{\sum_{k=0}^{n}\binom nk^2=\binom{2n}{n}},\qquad n\ge0.
\]

Thật vậy, chọn \(m=n\), \(r=n\) trong Vandermonde rồi dùng tính đối xứng:

\[
\binom nk\binom n{n-k}=\binom nk^2.
\]

Ví dụ, với \(n=4\):

\[
1^2+4^2+6^2+4^2+1^2
=1+16+36+16+1
=70
=\binom84.
\]

Không được nhầm tổng các bình phương với bình phương của tổng:

\[
\sum_k\binom nk^2
\quad\text{và}\quad
\left(\sum_k\binom nk\right)^2
\]

đếm những tập đối tượng khác nhau. Biểu thức thứ hai bằng \(4^n\), còn biểu thức thứ nhất bằng \(\binom{2n}{n}\).

## 9. Các tổng có trọng số và cách đếm một phần tử được đánh dấu

Với \(1\le k\le n\):

\[
\boxed{k\binom nk=n\binom{n-1}{k-1}}.
\]

Hai vế cùng đếm cách chọn một nhóm có \(k\) người và chỉ định một trưởng nhóm:

- Vế trái chọn nhóm trước rồi chọn một trong \(k\) người làm trưởng nhóm.
- Vế phải chọn trưởng nhóm trước từ \(n\) người, rồi chọn thêm \(k-1\) thành viên.

Cộng theo mọi kích thước nhóm, với \(n\ge1\), ta được

\[
\boxed{\sum_{k=0}^{n}k\binom nk=n2^{n-1}}.
\]

Có thể chứng minh trực tiếp: chọn một người được đánh dấu trong \(n\) người; mỗi người còn lại được chọn hoặc không chọn vào nhóm. Có \(n\cdot2^{n-1}\) kết quả. Nhóm rỗng không đóng góp vì không thể đánh dấu một thành viên của nó.

Ví dụ:

\[
\sum_{k=0}^{4}k\binom4k
=0+4+12+12+4=32=4\cdot2^3.
\]

Tương tự, nếu đánh dấu hai thành viên **có thứ tự**, ta có

\[
k(k-1)\binom nk=n(n-1)\binom{n-2}{k-2},
\qquad n\ge2,\quad 2\le k\le n.
\]

Suy ra:

\[
\sum_{k=0}^{n}k(k-1)\binom nk
=n(n-1)2^{n-2},\qquad n\ge2.
\]

Yếu tố thứ tự rất quan trọng: nếu chọn một cặp không có thứ tự trong nhóm, trọng số phải là \(\binom k2\), không phải \(k(k-1)\).

## 10. Đường đi trên lưới và ý nghĩa của truy hồi

Xét đường đi từ \((0,0)\) đến \((a,b)\), với \(a,b\ge0\), chỉ cho phép:

- Đi sang phải một đơn vị.
- Đi lên một đơn vị.

Mỗi đường đi có đúng \(a+b\) bước, trong đó \(a\) bước sang phải và \(b\) bước đi lên. Chọn vị trí cho các bước sang phải cho số đường đi:

\[
P(a,b)=\binom{a+b}{a}=\binom{a+b}{b}.
\]

Với \(a,b\ge1\), bước cuối cùng đến từ \((a-1,b)\) hoặc từ \((a,b-1)\). Hai trường hợp rời nhau, nên

\[
P(a,b)=P(a-1,b)+P(a,b-1).
\]

Đây chính là đồng nhất thức Pascal dưới cách đánh chỉ số khác. Trên hai trục, chỉ có một đường đi nên \(P(a,0)=P(0,b)=1\).

Ví dụ, từ \((0,0)\) đến \((3,2)\) có

\[
\binom53=10
\]

đường đi.

Nếu có ô cấm, bước đi bổ sung hoặc yêu cầu không vượt một đường biên, tập đường đi đã thay đổi. Công thức tổ hợp trên không tự động áp dụng; phải đưa các điều kiện đó vào mô hình đếm hoặc trạng thái quy hoạch động.

## 11. Sinh một hàng Pascal trong Java

Đồng nhất thức Pascal cho phép tính bằng phép cộng, không cần giai thừa hay phép chia. Với một mảng, có thể cập nhật các hệ số từ phải sang trái để giữ lại các giá trị của hàng trước cho đến khi dùng xong.

```java
import java.math.BigInteger;
import java.util.Arrays;

public class PascalTriangle {
    public static BigInteger[] row(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be nonnegative");
        }

        BigInteger[] values = new BigInteger[Math.addExact(n, 1)];
        Arrays.fill(values, BigInteger.ZERO);
        values[0] = BigInteger.ONE;

        for (int i = 1; i <= n; i++) {
            for (int k = i; k >= 1; k--) {
                values[k] = values[k].add(values[k - 1]);
            }
        }
        return values;
    }

    public static void main(String[] args) {
        System.out.println(Arrays.toString(row(0))); // [1]
        System.out.println(Arrays.toString(row(4))); // [1, 4, 6, 4, 1]
        System.out.println(Arrays.toString(row(6))); // [1, 6, 15, 20, 15, 6, 1]
    }
}
```

### Vì sao phải cập nhật từ phải sang trái?

Giả sử đang có hàng 1 trong mảng ba ô:

```text
[1, 1, 0]
```

Để tạo hàng 2, cập nhật đúng thứ tự:

```text
k = 2: [1, 1, 1]    // ô 2 dùng giá trị cũ của ô 1
k = 1: [1, 2, 1]
```

Nếu cập nhật từ trái sang phải, ô 1 trở thành 2 trước, rồi ô 2 dùng nhầm giá trị mới đó, tạo ra `[1, 2, 2]`.

### Bất biến và chi phí

Sau khi hoàn thành vòng ngoài \(i\), các ô từ 0 đến \(i\) chứa đúng \(\binom i0,\ldots,\binom ii\); các ô phía sau vẫn bằng 0. Khi cập nhật theo chiều giảm, hai toán hạng cần dùng đều còn là các hệ số phù hợp của hàng trước.

Thuật toán thực hiện

\[
1+2+\cdots+n=\frac{n(n+1)}2
\]

phép cộng số nguyên lớn, tức \(O(n^2)\) phép cộng, và dùng \(O(n)\) ô chứa số. Chi phí theo bit phụ thuộc độ dài của các hệ số, nên mỗi phép cộng `BigInteger` không được coi là có chi phí hằng số khi phân tích đến mức bit.

`BigInteger` tránh tràn giá trị hệ số. `Math.addExact` kiểm tra phép cộng dùng để xác định độ dài mảng; bộ nhớ và thời gian thực tế vẫn giới hạn kích thước hàng có thể tạo.

Nếu chỉ cần một hệ số \(\binom nk\), sinh mọi hàng đến \(n\) thường tốn nhiều bước hơn công thức nhân chia trực tiếp. Nếu cần nhiều hệ số hoặc dùng truy hồi trong một bài toán lớn hơn, cấu trúc Pascal lại rất thuận tiện.

## 12. Chọn phương pháp chứng minh phù hợp

| Dạng biểu thức | Ý tưởng thường hữu ích |
|---|---|
| Hai hệ số nằm ở vị trí đối xứng | Lấy phần bù của tập con |
| Một hệ số bằng tổng hai hệ số | Chia theo việc chứa một phần tử cố định |
| Tổng các hệ số theo kích thước tập con | Đếm toàn bộ tập con rồi phân nhóm |
| Tổng dọc một đường chéo | Phân nhóm theo phần tử lớn nhất hoặc dùng tổng triệt tiêu |
| Tổng các tích có chỉ số cộng thành một hằng số | Chia đối tượng thành hai nhóm hoặc so hệ số đa thức |
| Có thừa số \(k\), \(k(k-1)\) | Đánh dấu một hoặc hai thành viên |
| Dấu cộng trừ luân phiên | Ghép cặp chẵn–lẻ hoặc dùng khai triển tại \(-1\) |

Khi chứng minh bằng đếm đôi, cần nêu rõ một kết quả gồm những thông tin nào. Chẳng hạn, “nhóm có trưởng nhóm” là một cặp gồm tập thành viên và một người được đánh dấu; chỉ đếm tập thành viên sẽ thiếu thông tin.

Khi chứng minh bằng biến đổi đại số, phải kiểm tra miền chỉ số trước khi rút gọn giai thừa. Những trường hợp biên có thể đúng theo quy ước tổ hợp nhưng không phù hợp với một bước biến đổi chứa giai thừa âm.

## 13. Những lỗi thường gặp

- **Đánh số hàng từ 1 nhưng vẫn dùng công thức hàng 0:** cần xác định hàng đỉnh là \(n=0\).
- **Nhầm tổ hợp với chỉnh hợp:** tập con không có thứ tự; đổi thứ tự chọn không tạo kết quả mới.
- **Bỏ mất các hạng biên:** trong tổng từ \(k=0\) đến \(n\), cả hai hạng đầu và cuối đều bằng 1.
- **Áp dụng tổng luân phiên bằng 0 tại \(n=0\):** trường hợp đó có tổng bằng 1.
- **Đổi chỉ số nhưng quên đổi cận:** đặc biệt dễ gặp trong gậy khúc côn cầu và Vandermonde.
- **Nhầm tổng bình phương với bình phương tổng:** chúng đếm các đối tượng khác nhau.
- **Nhân thêm hệ số thứ tự không có trong mô hình:** chọn cặp khác với chọn hai vai trò có thứ tự.
- **Cập nhật mảng Pascal từ trái sang phải:** giá trị mới ghi đè dữ liệu của hàng trước.
- **Dùng giai thừa với kiểu số nhỏ:** giá trị trung gian có thể tràn trước khi thực hiện phép chia.

## 14. Bài tập tự luyện có lời giải

### Bài 1. Dùng truy hồi Pascal

Biết \(\binom73=35\) và \(\binom74=35\), hãy tính \(\binom84\).

**Lời giải:**

\[
\binom84=\binom73+\binom74=70.
\]

### Bài 2. Tổng hệ số ở vị trí chẵn

Tính \(\binom60+\binom62+\binom64+\binom66\).

**Lời giải:** vì \(n=6\ge1\), tổng hệ số ở vị trí chẵn bằng \(2^{6-1}=32\). Đối chiếu trực tiếp: \(1+15+15+1=32\).

### Bài 3. Tổng trên đường chéo

Tính \(\sum_{i=3}^{8}\binom i3\).

**Lời giải:** áp dụng gậy khúc côn cầu với \(r=3,n=8\):

\[
\sum_{i=3}^{8}\binom i3=\binom94=126.
\]

### Bài 4. Chọn từ hai nhóm

Hai nhóm rời nhau lần lượt có 4 và 6 người. Hãy giải thích và tính

\[
\sum_{k=0}^{3}\binom4k\binom6{3-k}.
\]

**Lời giải:** đây là số cách chọn 3 người từ tổng cộng 10 người, chia theo số người được chọn từ nhóm thứ nhất. Theo Vandermonde, kết quả là \(\binom{10}{3}=120\).

### Bài 5. Chọn nhóm có người được đánh dấu

Có 5 người. Chọn một nhóm bất kỳ không rỗng và chỉ định một thành viên làm người đại diện. Có bao nhiêu kết quả?

**Lời giải:** chọn người đại diện trước có 5 cách. Mỗi người trong 4 người còn lại được tham gia hoặc không, nên có \(2^4\) cách. Tổng là

\[
5\cdot2^4=80
=\sum_{k=0}^{5}k\binom5k.
\]

### Bài 6. Kiểm tra một công thức được đề xuất

Một người cho rằng \(\sum_{k=0}^{n}\binom nk^2=4^n\). Hãy chỉ ra lỗi.

**Lời giải:** với \(n=1\), vế trái bằng \(1+1=2\), còn vế phải bằng 4, nên mệnh đề đã sai. Công thức đúng là \(\sum_k\binom nk^2=\binom{2n}{n}\). Giá trị \(4^n\) thuộc về bình phương của tổng \(\left(\sum_k\binom nk\right)^2\), có cả các tích giữa những chỉ số khác nhau.

Khả năng quan trọng sau bài học là đọc một biểu thức tổ hợp như một phép đếm: phần tử nào đang được chọn, điều gì được đánh dấu, các trường hợp được chia theo tiêu chí nào. Khi làm rõ được những câu hỏi đó, các đồng nhất thức trở thành công cụ lập luận có thể tái sử dụng trong phân tích cấu hình, đường đi và thuật toán đếm.
