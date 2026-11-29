# Tổng lũy thừa của số nguyên và các mẫu thường gặp

Các tổng \(1+2+\cdots+n\), \(1^2+2^2+\cdots+n^2\) và \(1^3+2^3+\cdots+n^3\) xuất hiện khi đếm các vùng chỉ số, số lần chạy của vòng lặp và chi phí tăng theo kích thước bài toán. Chúng có công thức đóng, nhưng điều quan trọng hơn là hiểu cách suy ra, đổi cận và nhận diện bậc tăng trưởng.

Bài học xét lũy thừa với số mũ nguyên không âm. Ta bắt đầu từ các công thức bậc thấp, dùng phép khử liên tiếp để chứng minh, rồi mở rộng sang tổng đa thức và phân tích thuật toán.

## 1. Ký hiệu và phạm vi

Với \(p\in\mathbb N_0\) và \(n\in\mathbb N_0\), đặt:

\[
\boxed{P_p(n)=\sum_{k=1}^{n}k^p}.
\]

Ở đây:

- \(k\) là chỉ số chạy của tổng.
- \(p\) là số mũ, được giữ cố định trong một tổng.
- \(n\) là cận trên, đồng thời là số số hạng khi \(n>0\).

Tổng rỗng có giá trị:

\[
P_p(0)=0.
\]

Với \(p=0\), mọi số hạng \(k^0\) trong miền \(k\ge1\) đều bằng 1, nên \(P_0(n)=n\). Chọn cận dưới bằng 1 giúp không phải dùng ký hiệu \(0^0\) trong định nghĩa.

Số mũ âm, chẳng hạn tổng \(\sum1/k\), thuộc một loại tổng khác. Các công thức trong bảng của bài không áp dụng bằng cách thay \(p=-1\).

## 2. Bảng công thức bậc thấp

Với mọi số nguyên \(n\ge0\):

| Tổng | Công thức |
|---|---|
| \(\displaystyle\sum_{k=1}^{n}1\) | \(n\) |
| \(\displaystyle\sum_{k=1}^{n}k\) | \(\displaystyle\frac{n(n+1)}2\) |
| \(\displaystyle\sum_{k=1}^{n}k^2\) | \(\displaystyle\frac{n(n+1)(2n+1)}6\) |
| \(\displaystyle\sum_{k=1}^{n}k^3\) | \(\displaystyle\left(\frac{n(n+1)}2\right)^2\) |
| \(\displaystyle\sum_{k=1}^{n}k^4\) | \(\displaystyle\frac{n(n+1)(2n+1)(3n^2+3n-1)}{30}\) |

Ví dụ tại \(n=5\):

\[
P_0(5)=5,\quad P_1(5)=15,\quad P_2(5)=55,
\]

\[
P_3(5)=225,\quad P_4(5)=979.
\]

Các công thức đều cho 0 tại \(n=0\), phù hợp tổng rỗng.

Mẫu bậc tăng rất đáng chú ý: tổng của lũy thừa bậc \(p\) có công thức đa thức bậc \(p+1\) theo \(n\). Phần sau giải thích vì sao đây là một quy luật tổng quát, không chỉ là hiện tượng của vài dòng đầu.

## 3. Nhắc lại tổng bậc nhất

Đặt:

\[
T_n=1+2+\cdots+n.
\]

Viết tổng theo hai chiều rồi cộng từng vị trí:

\[
2T_n=(1+n)+(2+(n-1))+\cdots+(n+1).
\]

Có \(n\) cặp, mỗi cặp bằng \(n+1\), nên:

\[
\boxed{T_n=\frac{n(n+1)}2}.
\]

Đây là tổng cấp số cộng có số hạng đầu 1 và số hạng cuối \(n\). Công thức vẫn đúng với \(n\) lẻ vì ta đang cộng hai bản sao của tổng, không yêu cầu tách một bản sao thành các cặp rời nhau.

## 4. Chứng minh tổng bình phương bằng khử liên tiếp

Khai triển hiệu hai lập phương liên tiếp:

\[
k^3-(k-1)^3=3k^2-3k+1.
\]

Cộng từ \(k=1\) đến \(n\). Vế trái khử liên tiếp:

\[
(1^3-0^3)+(2^3-1^3)+\cdots+(n^3-(n-1)^3)=n^3.
\]

Vế phải là:

\[
3P_2(n)-3P_1(n)+n.
\]

Vì vậy:

\[
n^3=3P_2(n)-3\frac{n(n+1)}2+n.
\]

Giải theo \(P_2(n)\):

\[
\begin{aligned}
P_2(n)
&=\frac{n^3}{3}+\frac{n(n+1)}2-\frac n3\\
&=\frac{2n^3+3n^2+n}{6}\\
&=\boxed{\frac{n(n+1)(2n+1)}6}.
\end{aligned}
\]

Ý tưởng cốt lõi: hiệu của hai lũy thừa bậc 3 tạo một đa thức bậc 2. Cộng các hiệu đó khiến gần như mọi hạng trung gian triệt tiêu, nên có thể giải ra tổng bình phương.

## 5. Chứng minh tổng lập phương bằng số tam giác

Tiếp tục dùng:

\[
T_k=\frac{k(k+1)}2,
\qquad T_{k-1}=\frac{k(k-1)}2.
\]

Ta có:

\[
T_k-T_{k-1}=k,
\]

\[
T_k+T_{k-1}=k^2.
\]

Do đó:

\[
T_k^2-T_{k-1}^2
=(T_k-T_{k-1})(T_k+T_{k-1})=k^3.
\]

Cộng từ 1 đến \(n\):

\[
\sum_{k=1}^{n}k^3
=\sum_{k=1}^{n}(T_k^2-T_{k-1}^2)
=T_n^2-T_0^2.
\]

Vì \(T_0=0\):

\[
\boxed{1^3+2^3+\cdots+n^3
=\left(1+2+\cdots+n\right)^2
=\left(\frac{n(n+1)}2\right)^2}.
\]

Đây là một đồng nhất thức đặc biệt giữa tổng lập phương và bình phương của tổng bậc nhất. Nó không cho phép chuyển số mũ qua dấu tổng trong các trường hợp tùy ý.

## 6. Phân biệt tổng lũy thừa và lũy thừa của tổng

Hai biểu thức:

\[
\sum_{k=1}^{n}k^2
\quad\text{và}\quad
\left(\sum_{k=1}^{n}k\right)^2
\]

khác nhau nói chung.

Với \(n=3\):

\[
1^2+2^2+3^2=14,
\]

\[
(1+2+3)^2=36.
\]

Khi khai triển bình phương của tổng, còn có các tích chéo:

\[
\left(\sum_{k=1}^{n}k\right)^2
=\sum_{k=1}^{n}k^2
+2\sum_{1\le i<j\le n}ij.
\]

Tương tự, tổng \(\sum k^3\) không bằng \((\sum k)^3\). Công thức ở phần trước có số mũ **2** ở ngoài tổng, và cần một chứng minh riêng.

Khi đọc công thức, cần xác định rõ số mũ tác động lên từng số hạng hay lên toàn bộ tổng.

## 7. Một quy trình sinh công thức cho số mũ cao hơn

Dùng khai triển nhị thức:

\[
(k+1)^{p+1}-k^{p+1}
=\sum_{j=0}^{p}\binom{p+1}{j}k^j.
\]

Ở đây \(\binom{p+1}{j}\) là hệ số nhị thức. Cộng từ \(k=1\) đến \(n\), vế trái khử thành:

\[
(n+1)^{p+1}-1.
\]

Vế phải là:

\[
\sum_{j=0}^{p}\binom{p+1}{j}P_j(n).
\]

Hệ số của \(P_p(n)\) bằng \(p+1\). Vì vậy:

\[
\boxed{
P_p(n)=\frac{1}{p+1}
\left((n+1)^{p+1}-1
-\sum_{j=0}^{p-1}\binom{p+1}{j}P_j(n)\right).
}
\]

Tổng ở trong ngoặc được hiểu là rỗng nếu \(p=0\). Công thức khi đó cho \(P_0(n)=n\).

Đây là một quan hệ truy hồi theo **số mũ**: khi đã có các công thức \(P_0,\ldots,P_{p-1}\), có thể suy ra \(P_p\). Áp dụng đến \(p=4\) cho công thức tổng lũy thừa bậc 4 trong bảng.

### Vì sao bậc tăng thêm một?

Chứng minh bằng quy nạp theo \(p\):

- \(P_0(n)=n\), là đa thức bậc 1.
- Giả sử các tổng bậc thấp hơn đã có bậc tương ứng. Trong công thức cho \(P_p\), phần \((n+1)^{p+1}\) có hạng đầu \(n^{p+1}\), còn mọi \(P_j\) với \(j<p\) có bậc không quá \(p\).

Do đó hạng bậc cao nhất không bị triệt tiêu, và:

\[
\boxed{P_p(n)\text{ có hạng đầu }\frac{n^{p+1}}{p+1}.}
\]

Các hệ số của đa thức tổng có thể là hữu tỉ, nhưng giá trị tại mọi số nguyên \(n\ge0\) vẫn nguyên vì đó là tổng các số nguyên.

## 8. Đổi cận bắt đầu từ 0

Trong lập trình, thường gặp các chỉ số \(0,\ldots,n-1\). Với số mũ dương, hạng tại 0 bằng 0, nên các công thức tương ứng là:

| Tổng | Công thức |
|---|---|
| \(\displaystyle\sum_{k=0}^{n-1}k\) | \(\displaystyle\frac{n(n-1)}2\) |
| \(\displaystyle\sum_{k=0}^{n-1}k^2\) | \(\displaystyle\frac{n(n-1)(2n-1)}6\) |
| \(\displaystyle\sum_{k=0}^{n-1}k^3\) | \(\displaystyle\left(\frac{n(n-1)}2\right)^2\) |

Với \(n\ge1\), các tổng này bằng \(P_p(n-1)\) khi \(p\ge1\). Các biểu thức đóng trong bảng cũng cho 0 tại \(n=0\), phù hợp tổng rỗng.

Không thay \(n\) của tổng từ 1 đến \(n\) bằng “số phần tử” mà bỏ qua cận cuối. Ví dụ:

\[
\sum_{k=0}^{4}k^2=30,
\]

trong khi:

\[
\sum_{k=1}^{5}k^2=55.
\]

Cả hai có năm số hạng, nhưng các số hạng khác nhau.

Nếu cần tổng một hằng 1 trên các chỉ số từ 0 đến \(n-1\), kết quả là \(n\). Có thể viết trực tiếp \(\sum1\), không cần đưa \(0^0\) vào biểu thức.

## 9. Tổng trên một đoạn và các chỉ số âm

Với \(1\le L\le U\):

\[
\boxed{\sum_{k=L}^{U}k^p=P_p(U)-P_p(L-1)}.
\]

Ví dụ:

\[
\sum_{k=4}^{7}k^2=P_2(7)-P_2(3)=140-14=126.
\]

Nếu đoạn được biểu diễn nửa mở \([l,r)\), phải dùng cận cuối \(r-1\). Với \(1\le l<r\):

\[
\sum_{k=l}^{r-1}k^p=P_p(r-1)-P_p(l-1).
\]

Trường hợp \(l=0\), \(p\ge1\), hạng ở 0 bằng 0 nên có thể dùng trực tiếp \(P_p(r-1)\) khi \(r>0\). Đoạn rỗng luôn có tổng 0.

### Đối xứng quanh 0

Với \(m\ge0\), nếu \(p\) là số nguyên dương lẻ:

\[
\boxed{\sum_{k=-m}^{m}k^p=0},
\]

vì các cặp \(k,-k\) triệt tiêu.

Nếu \(p\) là số nguyên dương chẵn:

\[
\boxed{\sum_{k=-m}^{m}k^p=2P_p(m)}.
\]

Ví dụ:

\[
\sum_{k=-2}^{2}k^2=4+1+0+1+4=10.
\]

Với tổng của hằng 1, có \(2m+1\) số hạng. Trường hợp này cần đếm riêng, thay vì bỏ hạng ở 0 như đối với số mũ dương.

## 10. Các mẫu tuyến tính và đa thức bên trong tổng

Tính tuyến tính của tổng hữu hạn cho phép tách:

\[
\sum_{k=1}^{n}(\alpha k^2+\beta k+\gamma)
=\alpha P_2(n)+\beta P_1(n)+\gamma n.
\]

Ví dụ:

\[
\sum_{k=1}^{n}k(k+1)
=P_2(n)+P_1(n)
=\boxed{\frac{n(n+1)(n+2)}3}.
\]

Không cần tìm một công thức mới từ đầu cho từng đa thức; khai triển rồi ghép những tổng đã biết.

### 10.1. Bình phương các số lẻ đầu tiên

Vì \((2k-1)^2=4k^2-4k+1\):

\[
\begin{aligned}
\sum_{k=1}^{n}(2k-1)^2
&=4P_2(n)-4P_1(n)+n\\
&=\boxed{\frac{n(4n^2-1)}3}.
\end{aligned}
\]

Với \(n=3\), \(1^2+3^2+5^2=35\), đúng với \(3(36-1)/3=35\).

### 10.2. Bình phương một cấp số cộng

Với \(a_k=a+dk\), \(0\le k<n\):

\[
(a+dk)^2=a^2+2adk+d^2k^2.
\]

Do đó:

\[
\boxed{
\sum_{k=0}^{n-1}(a+dk)^2
=na^2+2ad\frac{n(n-1)}2
+d^2\frac{n(n-1)(2n-1)}6.
}
\]

Cách làm tương tự áp dụng cho lũy thừa cao hơn, nhưng cần thêm các tổng \(P_j\) phù hợp sau khi khai triển.

## 11. Mẫu khử liên tiếp cần nhận ra

Nếu số hạng có dạng một hiệu:

\[
b_{k+1}-b_k,
\]

thì:

\[
\boxed{\sum_{k=L}^{U}(b_{k+1}-b_k)=b_{U+1}-b_L}.
\]

Ví dụ:

\[
\sum_{k=1}^{n}(k^2-(k-1)^2)=n^2.
\]

Có thể thấy trực tiếp vì mọi hạng bình phương trung gian bị khử. Hoặc khai triển \(k^2-(k-1)^2=2k-1\), rồi dùng tổng số lẻ.

### Cẩn thận với triệt tiêu khi phân tích bậc

Hai tổng:

\[
\sum_{k=1}^{n}k^2
\quad\text{và}\quad
\sum_{k=1}^{n}(k-1)^2
\]

đều tăng theo bậc \(n^3\), nhưng hiệu của chúng chỉ bằng \(n^2\).

Không thể “trừ hai đại lượng \(\Theta(n^3)\)” rồi mặc định hiệu vẫn là \(\Theta(n^3)\). Các hạng đầu có thể triệt tiêu. Khi có phép trừ, nên rút gọn chính xác hoặc phân tích các hệ số trước khi kết luận bậc tăng trưởng.

## 12. Bậc tăng trưởng của tổng lũy thừa

Với số mũ nguyên không âm \(p\) **cố định**:

\[
\boxed{\sum_{k=1}^{n}k^p=\Theta(n^{p+1})}.
\]

Có thể chứng minh không cần công thức chính xác.

### Cận trên

Mỗi số hạng không vượt quá \(n^p\), và có \(n\) số hạng:

\[
\sum_{k=1}^{n}k^p\le n\cdot n^p=n^{p+1}.
\]

### Cận dưới

Ít nhất \(n/2\) chỉ số nằm trong nửa cuối, và mỗi chỉ số đó có giá trị ít nhất \(n/2\). Vì thế, với \(n\ge2\):

\[
\sum_{k=1}^{n}k^p
\ge\frac n2\left(\frac n2\right)^p
=\frac{n^{p+1}}{2^{p+1}}.
\]

Hai cận chứng minh bậc \(n^{p+1}\). Hằng số ở cận dưới phụ thuộc \(p\), nên việc nói \(p\) cố định là một phần của phát biểu.

Công thức đa thức còn cho thông tin chính xác hơn:

\[
P_p(n)=\frac{n^{p+1}}{p+1}+O(n^p)
\]

với \(p\) cố định. Hệ số đầu giúp so sánh số lần thực hiện chính xác hơn, trong khi ký hiệu \(\Theta\) chỉ giữ thang bậc tăng trưởng.

## 13. Ứng dụng: vòng lặp tạo công việc bình phương

Xét mã giả:

```text
for i from 1 to n:
    for j from 1 to i:
        for k from 1 to i:
            perform one operation
```

Tại bước \(i\), hai vòng trong tạo \(i^2\) lần thực hiện. Tổng:

\[
T(n)=\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6.
\]

Nếu công việc trong cùng có chi phí hằng số, số lần thực hiện tăng theo \(\Theta(n^3)\).

### Một cấu trúc khác có cùng bậc nhưng khác công thức

```text
for i from 1 to n:
    for j from 1 to i:
        for k from 1 to j:
            perform one operation
```

Tại bước \(i\), tổng số lần là:

\[
\sum_{j=1}^{i}j=\frac{i(i+1)}2.
\]

Toàn bộ:

\[
\begin{aligned}
T(n)
&=\frac12\sum_{i=1}^{n}(i^2+i)\\
&=\frac12(P_2(n)+P_1(n))\\
&=\boxed{\frac{n(n+1)(n+2)}6}.
\end{aligned}
\]

Cả hai cùng bậc \(n^3\), nhưng số lần chính xác khác nhau. Cận của từng vòng lặp phải được mô hình hóa trước khi chọn mẫu tổng.

## 14. Tính chính xác các tổng bậc thấp bằng Java

Đoạn mã minh họa số mũ từ 0 đến 4, với \(n\ge0\):

```java
import java.math.BigInteger;

static BigInteger powerSum(int power, BigInteger n) {
    if (n.signum() < 0) {
        throw new IllegalArgumentException("n must be nonnegative");
    }
    if (power < 0 || power > 4) {
        throw new IllegalArgumentException("supported powers: 0 to 4");
    }

    BigInteger next = n.add(BigInteger.ONE);
    BigInteger triangular = n.multiply(next).divide(BigInteger.valueOf(2));

    switch (power) {
        case 0:
            return n;
        case 1:
            return triangular;
        case 2:
            return n.multiply(next)
                    .multiply(n.multiply(BigInteger.valueOf(2)).add(BigInteger.ONE))
                    .divide(BigInteger.valueOf(6));
        case 3:
            return triangular.multiply(triangular);
        case 4:
            BigInteger factor = n.multiply(n).multiply(BigInteger.valueOf(3))
                    .add(n.multiply(BigInteger.valueOf(3)))
                    .subtract(BigInteger.ONE);
            return n.multiply(next)
                    .multiply(n.multiply(BigInteger.valueOf(2)).add(BigInteger.ONE))
                    .multiply(factor)
                    .divide(BigInteger.valueOf(30));
        default:
            throw new IllegalStateException("unreachable");
    }
}
```

Phương thức được đặt trong một lớp Java và giả sử `n` khác `null`. Phép chia cuối cùng là chia hết vì các công thức biểu diễn tổng số nguyên.

### Thứ tự tính và tràn số

Với kiểu số nguyên cố định, tích như \(n(n+1)(2n+1)\) có thể tràn trước khi được chia cho 6, ngay cả khi người viết chỉ quan tâm một kết quả cuối nào đó trong miền kiểu.

Không được sửa bằng cách chia tùy ý một thừa số trước: `n / 6` có thể làm tròn. Muốn rút gọn trước cần chia các thừa số bằng những ước đã biết thực sự chia hết, hoặc dùng số học nguyên đủ miền như trong ví dụ.

Các công thức cho một số lượng cố định phép toán số học khi số mũ đã cố định. Thời gian thực vẫn phụ thuộc số bit của \(n\), các tích trung gian và kết quả; `BigInteger` không làm mọi phép toán thành thời gian hằng số.

## 15. Cách chọn công cụ cho một tổng

Có thể đi theo trình tự:

1. Viết rõ cận dưới, cận trên và số mũ.
2. Kiểm tra số mũ nằm trong số hạng hay ngoài toàn bộ tổng.
3. Nhận diện một mẫu trực tiếp trong bảng nếu có.
4. Nếu số hạng là đa thức, khai triển rồi dùng tính tuyến tính.
5. Nếu số hạng là hiệu của các biểu thức dịch chỉ số, thử khử liên tiếp trước.
6. Nếu chỉ cần bậc tăng trưởng, cân nhắc dùng cận thay vì tìm công thức đầy đủ.
7. Đối chiếu trường hợp \(n=0\), \(n=1\) và một giá trị nhỏ bằng cộng trực tiếp.

Khi tổng phát sinh từ thuật toán, phải xác định số lần chạy thật sự ở từng chỉ số. Một công thức tổng đúng không sửa được một mô hình đếm sai.

## 16. Những lỗi thường gặp

| Lỗi | Cách kiểm tra |
|---|---|
| Dùng công thức \(1^2+\cdots+n^2\) cho chỉ số \(0,\ldots,n-1\) | Đổi cận cuối về \(n-1\). |
| Viết \(\sum k^2=(\sum k)^2\) | Bình phương tổng có thêm các tích chéo. |
| Nhầm \(\sum k^p\) với \(\sum p^k\) | Một bên là cơ số thay đổi, bên kia là số mũ thay đổi. |
| Áp dụng bảng cho số mũ âm | Bảng đang xét \(p\) nguyên không âm. |
| Chỉ đếm số hạng mà không kiểm tra các giá trị | Hai tổng cùng số lượng có thể có cận khác và kết quả khác. |
| Bỏ qua triệt tiêu giữa các tổng bậc cao | Rút gọn hoặc xét hệ số trước khi suy ra bậc của hiệu. |
| Nói \(\Theta(n^{p+1})\) mà không nêu \(p\) cố định | Hằng số trong phân tích có thể phụ thuộc số mũ. |
| Chia sớm bằng phép chia nguyên dù chưa biết chia hết | Giữ số học chính xác hoặc rút gọn có chứng minh. |
| Công thức không có vòng lặp nên coi là \(O(1)\) theo mọi mô hình | Phân biệt số phép toán với chi phí theo số bit. |

## 17. Bài tập tự luyện có hướng dẫn

### Bài 1: Tổng bình phương

Tính \(1^2+2^2+\cdots+10^2\).

**Hướng dẫn:** \(10\cdot11\cdot21/6=385\).

### Bài 2: Tổng lập phương

Tính \(1^3+2^3+\cdots+6^3\).

**Hướng dẫn:** \((6\cdot7/2)^2=21^2=441\).

### Bài 3: Chỉ số từ 0

Tính \(\sum_{k=0}^{4}k^2\) và so sánh với \(P_2(5)\).

**Hướng dẫn:** Tổng thứ nhất bằng 30; \(P_2(5)=55\). Các cận cuối và số hạng khác nhau dù đều có năm số hạng.

### Bài 4: Tổng đa thức

Rút gọn \(\sum_{k=1}^{n}(3k^2-2k+1)\).

**Hướng dẫn:** \(3P_2(n)-2P_1(n)+n\). Thay công thức và thu gọn được:

\[
\frac{n(2n^2+n+1)}2.
\]

### Bài 5: Tổng đoạn

Tính \(\sum_{k=3}^{5}k^3\).

**Hướng dẫn:** \(P_3(5)-P_3(2)=225-9=216\), cũng bằng \(27+64+125\).

### Bài 6: Nhận diện khử liên tiếp

Tính \(\sum_{k=1}^{n}((k+1)^2-k^2)\).

**Hướng dẫn:** Các hạng giữa triệt tiêu, còn \((n+1)^2-1\). Chú ý cận cuối là \(n+1\), không phải \(n\).

### Bài 7: Chỉ cần bậc tăng trưởng

Với số mũ 4 cố định, \(\sum_{k=1}^{n}k^4\) có bậc tăng trưởng nào?

**Hướng dẫn:** \(\Theta(n^5)\). Có thể dùng cận trên \(n\cdot n^4\) và nửa cuối để có cận dưới cùng bậc.

### Bài 8: Đếm công việc

Tại bước \(i=1,\ldots,n\), một thuật toán thực hiện \(i(i+1)\) thao tác. Tổng số thao tác là bao nhiêu?

**Hướng dẫn:** \(P_2(n)+P_1(n)=n(n+1)(n+2)/3\).

### Bài 9: Chỉ số âm đối xứng

Tính \(\sum_{k=-3}^{3}k^3\) và \(\sum_{k=-3}^{3}k^2\).

**Hướng dẫn:** Tổng lập phương bằng 0 do triệt tiêu từng cặp. Tổng bình phương bằng \(2P_2(3)=2\cdot14=28\).

### Bài 10: Kiểm tra công thức bậc 4

Dùng công thức để tính \(P_4(3)\), rồi đối chiếu bằng cộng trực tiếp.

**Hướng dẫn:** \(3\cdot4\cdot7\cdot35/30=98\). Cộng trực tiếp \(1+16+81=98\).

Các tổng lũy thừa cung cấp một bộ mẫu cơ bản cho việc đếm và phân tích tăng trưởng. Giá trị lớn nhất của chúng đến từ việc biết cách đổi cận, khai triển và nhận diện triệt tiêu, nhờ đó chuyển một biểu thức mới về những cấu trúc đã có chứng minh rõ ràng.