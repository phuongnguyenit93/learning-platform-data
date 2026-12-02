# Đa thức, phép chia đa thức và nghiệm

Đa thức kết hợp các hệ số bằng phép cộng và phép nhân theo một quy tắc hữu hạn. Ngoài việc mô tả các hàm số, đa thức còn là đối tượng đại số có thể lưu trữ, cộng, nhân, chia lấy dư và phân tích thành nhân tử. Trong khoa học máy tính, cách nhìn này xuất hiện trong tính biểu thức, số học trên trường hữu hạn và các phương pháp so sánh đa thức.

Bài học tập trung vào đa thức một biến. Ta làm việc chủ yếu trên một **trường hệ số**, vì khả năng chia cho mọi hệ số khác 0 là giả thiết bảo đảm phép chia đa thức có thương và dư duy nhất.

## 1. Đa thức một biến và miền hệ số

Cho một trường \(F\), chẳng hạn \(\mathbb Q\), \(\mathbb R\), \(\mathbb C\), hoặc trường các lớp dư \(\mathbb F_p\) với \(p\) nguyên tố.

Một đa thức một biến \(x\) trên \(F\) có dạng:

\[
f(x)=a_0+a_1x+\cdots+a_nx^n,
\qquad a_i\in F.
\]

Chỉ hữu hạn số hệ số khác 0. Tập các đa thức đó ký hiệu \(F[x]\).

Các số mũ là số nguyên không âm. Vì vậy:

\[
3x^2-2x+5
\]

là đa thức, còn \(x^{-1}+1\) và \(\sqrt{x}+2\) không là đa thức theo định nghĩa này.

Nếu \(F=\mathbb Q\), mọi hệ số phải hữu tỉ. Biểu thức \(x+\sqrt2\) không thuộc \(\mathbb Q[x]\), nhưng thuộc \(\mathbb R[x]\).

### 1.1. Bậc và hệ số đầu

Nếu \(f\ne0\), bậc của \(f\), ký hiệu \(\deg f\), là số mũ lớn nhất có hệ số khác 0. Hệ số tại số mũ đó gọi là **hệ số đầu**, ký hiệu \(\operatorname{lc}(f)\).

Ví dụ:

\[
f(x)=2x^3+0x^2-5x+6
\]

có bậc 3, hệ số đầu 2 và hệ số tự do 6.

Đa thức có hệ số đầu bằng 1 được gọi là **đa thức monic**.

### 1.2. Đa thức hằng và đa thức không

Một đa thức hằng khác 0 có bậc 0. Đa thức không có mọi hệ số bằng 0; ta không gán cho nó một bậc nguyên không âm. Khi thuận tiện, có thể quy ước \(\deg0=-\infty\), nhưng mọi thuật toán vẫn cần nhận diện đa thức không một cách rõ ràng.

Trong biểu diễn bằng mảng, các hệ số 0 ở đầu phía bậc cao không làm tăng bậc. Chẳng hạn \([0,0,3,1]\) theo thứ tự bậc cao đến thấp biểu diễn \(3x+1\), có bậc 1.

## 2. Đa thức hình thức và hàm do đa thức tạo ra

Hai đa thức hình thức bằng nhau khi các hệ số ở từng bậc bằng nhau. Đó là tiêu chuẩn khác với việc kiểm tra giá trị tại một vài điểm.

Trên một trường vô hạn, hai đa thức cho cùng giá trị tại mọi điểm thì thực sự bằng nhau. Tuy nhiên, trên trường hữu hạn, hai đa thức khác nhau có thể tạo cùng một hàm.

Ví dụ trong \(\mathbb F_2\):

\[
f(x)=x^2-x
\]

là một đa thức khác 0, nhưng:

\[
f(0)=0,\qquad f(1)=0.
\]

Do trường chỉ có hai phần tử, hàm do \(f\) tạo ra là hàm không, giống hàm do đa thức không tạo ra. Điều này không biến các hệ số của \(f\) thành tất cả bằng 0.

Sự phân biệt quan trọng khi biểu diễn và so sánh đa thức trong chương trình: so sánh dãy hệ số là so sánh đối tượng hình thức; so sánh giá trị là một thao tác khác.

## 3. Cộng và nhân đa thức

Phép cộng thực hiện theo từng bậc:

\[
\left(\sum_i a_ix^i\right)+\left(\sum_i b_ix^i\right)
=\sum_i(a_i+b_i)x^i.
\]

Phép nhân dùng luật phân phối:

\[
\left(\sum_i a_ix^i\right)\left(\sum_j b_jx^j\right)
=\sum_k\left(\sum_{i+j=k}a_ib_j\right)x^k.
\]

Ví dụ:

\[
(x+2)(x-3)=x^2-x-6.
\]

Trên một trường, với các đa thức khác 0:

\[
\boxed{\deg(fg)=\deg f+\deg g}.
\]

Lý do là hệ số ở bậc cao nhất của tích bằng tích hai hệ số đầu. Trên trường, tích hai phần tử khác 0 không thể bằng 0.

Đối với tổng, chỉ có:

\[
\deg(f+g)\le\max(\deg f,\deg g)
\]

khi tổng khác 0. Dấu bằng có thể thất bại vì các hạng đầu triệt tiêu, chẳng hạn \((x^2+1)+(-x^2+x)=x+1\).

## 4. Định lý chia đa thức

Với \(f,g\in F[x]\) và \(g\ne0\), tồn tại duy nhất \(q,r\in F[x]\) sao cho:

\[
\boxed{f=qg+r},
\]

với:

\[
\boxed{r=0\quad\text{hoặc}\quad\deg r<\deg g}.
\]

Trong đó:

- \(f\) là đa thức bị chia.
- \(g\) là đa thức chia.
- \(q\) là thương.
- \(r\) là dư.

Khi \(r=0\), ta nói \(g\) chia hết \(f\), ký hiệu \(g\mid f\).

Điều kiện về bậc của dư là một phần thiết yếu. Nếu bỏ nó, đẳng thức \(f=qg+r\) có rất nhiều cách viết và không xác định một phép chia lấy dư duy nhất.

### Các trường hợp biên

- Nếu \(f=0\), thương và dư đều bằng 0.
- Nếu \(\deg f<\deg g\), thương bằng 0 và dư bằng \(f\).
- Nếu \(g\) là hằng khác 0, dư bằng 0 vì chia mọi hệ số của \(f\) cho \(g\) được.
- Không chia cho đa thức không.

## 5. Phép chia dài: khử hạng bậc cao nhất

Ở mỗi bước, chọn một đơn thức để khi nhân với đa thức chia sẽ khử hạng đầu của dư hiện tại.

Ví dụ trong \(\mathbb Q[x]\), chia:

\[
f(x)=x^3-2x^2-5x+6
\]

cho:

\[
g(x)=x^2-1.
\]

### Bước 1: Khử hạng \(x^3\)

Chia hai hạng đầu:

\[
x^3/x^2=x.
\]

Thêm \(x\) vào thương rồi trừ:

\[
f-xg
=(x^3-2x^2-5x+6)-(x^3-x)
=-2x^2-4x+6.
\]

### Bước 2: Khử hạng \(-2x^2\)

Chia hai hạng đầu:

\[
-2x^2/x^2=-2.
\]

Thêm \(-2\) vào thương rồi trừ:

\[
(-2x^2-4x+6)-(-2)(x^2-1)
=-4x+4.
\]

Dư có bậc 1, nhỏ hơn bậc 2 của đa thức chia, nên dừng.

Kết quả:

\[
\boxed{q=x-2,\qquad r=-4x+4}.
\]

Có thể kiểm tra trực tiếp:

\[
(x-2)(x^2-1)+(-4x+4)
=x^3-2x^2-5x+6.
\]

## 6. Vì sao phép chia tồn tại và duy nhất?

### 6.1. Sự tồn tại và kết thúc của thuật toán

Nếu dư hiện tại \(r\ne0\) và \(\deg r\ge\deg g\), đặt:

\[
t=\frac{\operatorname{lc}(r)}{\operatorname{lc}(g)}
x^{\deg r-\deg g}.
\]

Thay:

\[
q\leftarrow q+t,
\qquad
r\leftarrow r-tg.
\]

Phép chia hệ số đầu thực hiện được vì \(F\) là trường và \(\operatorname{lc}(g)\ne0\). Hạng đầu bị khử, nên dư mới bằng 0 hoặc có bậc nhỏ hơn dư cũ.

Bậc không thể giảm nghiêm ngặt mãi trong các số nguyên không âm. Vì vậy thuật toán kết thúc, với dư đạt điều kiện yêu cầu.

Bất biến trong suốt quá trình là:

\[
f=qg+r.
\]

Cập nhật \(q\) thêm \(t\) và \(r\) bớt \(tg\) giữ nguyên đẳng thức này.

Mã giả:

```text
function dividePolynomial(f, g):
    require coefficients belong to a field F
    require g != 0

    q = 0
    r = f
    while r != 0 and degree(r) >= degree(g):
        t = (leadingCoefficient(r) / leadingCoefficient(g))
            * x^(degree(r) - degree(g))
        q = q + t
        r = r - t * g
    return (q, r)
```

### 6.2. Tính duy nhất

Giả sử:

\[
f=q_1g+r_1=q_2g+r_2,
\]

với cả hai dư bằng 0 hoặc có bậc nhỏ hơn \(\deg g\). Khi đó:

\[
(q_1-q_2)g=r_2-r_1.
\]

Nếu \(q_1-q_2\ne0\), vế trái là đa thức khác 0 có bậc ít nhất \(\deg g\). Vế phải hoặc bằng 0 hoặc có bậc nhỏ hơn \(\deg g\). Mâu thuẫn.

Vì vậy \(q_1=q_2\), rồi \(r_1=r_2\).

Cả tồn tại lẫn duy nhất đều dựa vào những tính chất của miền hệ số. Không nên tách định lý khỏi giả thiết trường.

## 7. Nếu hệ số chỉ được phép là số nguyên

Tập \(\mathbb Z\) không phải trường: chẳng hạn 2 không có nghịch đảo nhân trong \(\mathbb Z\).

Ví dụ chia \(x\) cho \(2x+1\). Trong \(\mathbb Q[x]\):

\[
x=\frac12(2x+1)-\frac12.
\]

Thương và dư hợp lệ, nhưng không thuộc \(\mathbb Z[x]\). Không có thương và dư hệ số nguyên với dư bậc nhỏ hơn 1: để khử hệ số đầu 1 của \(x\), thương hằng bắt buộc phải là \(1/2\).

Một ngoại lệ hữu ích: nếu đa thức chia monic, phép chia dài vẫn giữ hệ số nguyên khi đầu vào thuộc \(\mathbb Z[x]\), vì chỉ chia hệ số đầu cho 1. Đặc biệt, chia cho \(x-\alpha\) với \(\alpha\in\mathbb Z\) không tạo phân số.

Vì vậy, một chương trình dùng hệ số nguyên cần biết nó đang xử lý loại phép chia nào. Dùng phép chia số nguyên làm tròn để thay cho \(1/2\) sẽ thay đổi bài toán, không thực hiện định lý chia trên trường hữu tỉ.

## 8. Nghiệm của đa thức

Với \(f\in F[x]\), một phần tử \(\alpha\in F\) là **nghiệm** nếu:

\[
\boxed{f(\alpha)=0}.
\]

Nghiệm luôn được xét trong một miền xác định. Một đa thức không có nghiệm trong trường hệ số có thể có nghiệm trong một trường lớn hơn.

| Đa thức | Miền xét nghiệm | Nghiệm |
|---|---|---|
| \(x^2-2\) | \(\mathbb Q\) | Không có |
| \(x^2-2\) | \(\mathbb R\) | \(\pm\sqrt2\) |
| \(x^2+1\) | \(\mathbb R\) | Không có |
| \(x^2+1\) | \(\mathbb C\) | \(i,-i\) |
| \(x^2-1\) | \(\mathbb F_5\) | Các lớp 1 và 4 |

Một đa thức hằng khác 0 không có nghiệm. Đa thức không có mọi phần tử của miền làm nghiệm; các kết quả giới hạn số nghiệm bên dưới luôn loại trừ đa thức không.

## 9. Định lý phần dư và định lý nhân tử

Chia \(f(x)\) cho \(x-\alpha\). Vì đa thức chia bậc 1, dư là một hằng \(r\):

\[
f(x)=(x-\alpha)q(x)+r.
\]

Thay \(x=\alpha\):

\[
f(\alpha)=r.
\]

Vậy:

\[
\boxed{\text{Dư khi chia }f(x)\text{ cho }x-\alpha\text{ bằng }f(\alpha).}
\]

Đây là **định lý phần dư**. Hệ quả là **định lý nhân tử**:

\[
\boxed{f(\alpha)=0\iff(x-\alpha)\mid f(x)}.
\]

Như vậy, tìm một nghiệm cho phép tách một nhân tử bậc nhất và giảm bậc bài toán.

### Ví dụ phân tích một đa thức

Với:

\[
f(x)=x^3-2x^2-5x+6,
\]

ta có \(f(1)=0\), nên \(x-1\) là nhân tử. Chia được:

\[
f(x)=(x-1)(x^2-x-6).
\]

Tiếp tục:

\[
x^2-x-6=(x-3)(x+2).
\]

Do đó:

\[
\boxed{f(x)=(x-1)(x-3)(x+2)}.
\]

Các nghiệm trong \(\mathbb Q\), \(\mathbb R\) hoặc \(\mathbb C\) là \(1,3,-2\).

## 10. Horner: tính giá trị và chia cho nhân tử bậc nhất

Đa thức:

\[
f(x)=a_nx^n+\cdots+a_1x+a_0
\]

có thể viết:

\[
f(x)=\big(\cdots((a_nx+a_{n-1})x+a_{n-2})x+\cdots\big)x+a_0.
\]

Đây là dạng Horner. Để tính \(f(\alpha)\), bắt đầu từ hệ số đầu rồi lặp thao tác “nhân với \(\alpha\), cộng hệ số tiếp theo”.

Mã giả, với hệ số theo thứ tự bậc cao đến thấp:

```text
value = 0
for coefficient in coefficients:
    value = value * alpha + coefficient
return value
```

Với đa thức bậc \(n\), cần \(O(n)\) phép cộng và nhân hệ số. Không cần tính riêng \(\alpha^2,\ldots,\alpha^n\).

### 10.1. Tính giá trị chính xác bằng Java

```java
import java.math.BigInteger;

static BigInteger evaluate(BigInteger[] coefficients, BigInteger x) {
    BigInteger value = BigInteger.ZERO;
    for (BigInteger coefficient : coefficients) {
        value = value.multiply(x).add(coefficient);
    }
    return value;
}
```

Phương thức được đặt trong một lớp Java. Mảng chứa hệ số từ bậc cao đến thấp; các đối số và hệ số được giả sử khác `null`. Mảng rỗng, nếu được chấp nhận theo hợp đồng này, biểu diễn đa thức không.

`BigInteger` giữ phép tính hệ số nguyên chính xác. Khi dùng số dấu phẩy động, một kết quả gần 0 không tự chứng minh \(\alpha\) là nghiệm chính xác; cần phân biệt tính gần đúng với mệnh đề đại số \(f(\alpha)=0\).

### 10.2. Horner đồng thời cho thương và dư

Với phép chia cho \(x-\alpha\), đặt:

\[
b_n=a_n,
\]

\[
b_k=a_k+\alpha b_{k+1},\qquad k=n-1,\ldots,0.
\]

Khi \(n\ge1\), thương có các hệ số:

\[
b_n,b_{n-1},\ldots,b_1,
\]

và dư là \(b_0=f(\alpha)\).

Ví dụ hệ số \([1,-2,-5,6]\), \(\alpha=1\):

\[
b_3=1,\quad b_2=-1,\quad b_1=-6,\quad b_0=0.
\]

Thương là \(x^2-x-6\), dư 0. Đây là cùng phép chia lấy dư, được tối ưu cho đa thức chia monic bậc nhất.

## 11. Số nghiệm và bội của nghiệm

### 11.1. Giới hạn số nghiệm phân biệt

Một đa thức khác 0 bậc \(n\) trên một trường có nhiều nhất \(n\) nghiệm phân biệt trong trường đó, và cũng có nhiều nhất \(n\) nghiệm phân biệt trong bất kỳ trường mở rộng nào.

**Ý tưởng chứng minh bằng quy nạp:**

- Bậc 0 khác 0 không có nghiệm.
- Nếu đa thức bậc \(n\) không có nghiệm, kết luận đúng.
- Nếu có nghiệm \(\alpha\), định lý nhân tử cho \(f=(x-\alpha)q\), với \(\deg q=n-1\).
- Mỗi nghiệm khác \(\beta\ne\alpha\) của \(f\) thỏa \((\beta-\alpha)q(\beta)=0\). Vì làm việc trong trường và \(\beta-\alpha\ne0\), suy ra \(q(\beta)=0\).
- Theo quy nạp, có nhiều nhất \(n-1\) nghiệm khác; cộng \(\alpha\) được nhiều nhất \(n\).

Kết quả chỉ là một **cận trên**, không khẳng định đa thức bậc \(n\) luôn có đúng \(n\) nghiệm trong miền đang xét.

### 11.2. Bội của một nghiệm

Với đa thức khác 0, nghiệm \(\alpha\) có bội \(k\ge1\) nếu:

\[
f(x)=(x-\alpha)^k h(x),\qquad h(\alpha)\ne0.
\]

Ví dụ:

\[
f(x)=(x-1)^2(x+2)
\]

có nghiệm 1 bội 2 và nghiệm \(-2\) bội 1. Đa thức bậc 3 nhưng chỉ có hai nghiệm phân biệt.

Tổng các bội của những nghiệm trong một trường không vượt quá bậc. Trên \(\mathbb C\), định lý cơ bản của đại số bảo đảm đa thức khác hằng phân tích hoàn toàn thành các nhân tử bậc nhất, nên tổng bội của các nghiệm bằng bậc.

### 11.3. Vì sao giả thiết trường quan trọng?

Trong vành các lớp dư modulo 8, đa thức \(x^2-1\) có bốn nghiệm:

\[
1,3,5,7.
\]

Mỗi bình phương đều đồng dư với 1. Số nghiệm phân biệt là 4, lớn hơn bậc 2.

Điều này không mâu thuẫn định lý vì \(\mathbb Z_8\) không phải trường. Nó có các phần tử khác 0 với tích bằng 0, chẳng hạn \(2\cdot4\equiv0\pmod8\). Bước suy từ tích bằng 0 sang một thừa số bằng 0 trong chứng minh không còn đúng.

## 12. Tìm ứng viên nghiệm hữu tỉ

Cho đa thức hệ số nguyên:

\[
f(x)=a_nx^n+\cdots+a_0,\qquad a_n\ne0.
\]

Nếu \(p/q\), với \(q>0\), \(\gcd(p,q)=1\), là một nghiệm hữu tỉ khác 0, thì:

\[
\boxed{p\mid a_0,\qquad q\mid a_n}.
\]

Đây là định lý nghiệm hữu tỉ. Có thể thấy bằng cách nhân \(f(p/q)=0\) với \(q^n\), rồi xét tính chia hết bởi \(p\) và bởi \(q\), dùng điều kiện nguyên tố cùng nhau.

Đặc biệt, nếu đa thức monic hệ số nguyên, mọi nghiệm hữu tỉ đều là số nguyên và phải chia hết hệ số tự do.

Với \(x^3-2x^2-5x+6\), các ứng viên hữu tỉ là:

\[
\pm1,\pm2,\pm3,\pm6.
\]

Kiểm tra bằng Horner tìm được nghiệm 1, rồi chia để giảm bài toán xuống bậc 2.

Nếu hệ số tự do bằng 0, nhận ra nghiệm 0 và tách nhân tử \(x\) trước. Nếu không có ứng viên nào thỏa, chỉ kết luận không có nghiệm hữu tỉ; đa thức vẫn có thể có nghiệm thực vô tỉ hoặc nghiệm phức.

## 13. Biểu diễn và độ phức tạp thuật toán

### 13.1. Biểu diễn đặc

Lưu mọi hệ số theo số mũ, kể cả các hệ số 0 nằm giữa. Cần thống nhất thứ tự: bậc tăng dần hay bậc giảm dần.

Với đa thức bậc \(n\), biểu diễn đặc dùng \(n+1\) hệ số. Cộng hai đa thức cùng thang bậc cần \(O(n)\) phép cộng hệ số. Nhân trực tiếp đa thức bậc \(n\) với đa thức bậc \(d\) cần \(O((n+1)(d+1))\) phép nhân–cộng hệ số.

### 13.2. Biểu diễn thưa

Nếu chỉ ít số hạng khác 0 nhưng bậc rất cao, có thể lưu các cặp \((\text{số mũ},\text{hệ số})\). Ví dụ \(x^{1000000}+1\) chỉ có hai số hạng khác 0.

Thuật toán và chi phí phụ thuộc dạng biểu diễn. Không nên đánh giá mọi thao tác chỉ theo số lượng hệ số khác 0 nếu thuật toán đang duyệt toàn bộ các bậc.

### 13.3. Phép chia dài

Với biểu diễn đặc, \(\deg f=n\), \(\deg g=d\), \(0\le d\le n\), có tối đa \(n-d+1\) lần khử hạng đầu. Mỗi lần cập nhật một bản dịch của \(g\), cần \(O(d+1)\) thao tác hệ số. Do đó chi phí cơ bản là:

\[
O((n-d+1)(d+1))
\]

phép toán trường, với cách triển khai cập nhật theo chỉ số phù hợp.

Đây là độ phức tạp theo phép toán hệ số. Hệ số hữu tỉ hoặc số nguyên lớn còn có chi phí theo số bit; các phân số trung gian cũng có thể tăng kích thước.

Sau mỗi phép toán, cần loại các hệ số 0 ở phía bậc cao để duy trì bậc đúng. Nếu không, một vòng lặp chia có thể không nhận ra rằng bậc thực đã giảm.

## 14. Ứng dụng: so sánh đa thức qua giá trị

Giả sử \(f,g\in\mathbb F_p[x]\), \(f\ne g\), đều có bậc không quá \(d\). Khi đó:

\[
h=f-g
\]

là đa thức khác 0 bậc không quá \(d\), nên có nhiều nhất \(d\) nghiệm trong \(\mathbb F_p\).

Nếu chọn \(\alpha\) đều ngẫu nhiên trong \(\mathbb F_p\), độc lập với hai đa thức đã cố định, thì:

\[
\Pr[f(\alpha)=g(\alpha)]
\le\min\left(1,\frac dp\right).
\]

Lý do: đẳng thức giá trị đúng chính xác tại các nghiệm của \(h\). Đây là một ứng dụng trực tiếp của giới hạn số nghiệm, nối đại số với phân tích xác suất thuật toán.

Một lần cho cùng giá trị không chứng minh hai đa thức bằng nhau. Nếu \(d\ge p\), cận có thể không mang thông tin, và ví dụ các đa thức khác nhau tạo cùng hàm trên trường hữu hạn càng cần được nhớ rõ.

Đối với kiểm tra chắc chắn trên một trường, nếu hai đa thức bậc không quá \(d\) có cùng giá trị tại \(d+1\) điểm phân biệt, chúng phải bằng nhau: nếu khác nhau, hiệu sẽ có quá nhiều nghiệm. Điều kiện có đủ điểm phân biệt phải thực hiện được trong trường đang dùng.

## 15. Những lỗi thường gặp

| Lỗi | Cách kiểm tra |
|---|---|
| Dùng độ dài mảng làm bậc mà không bỏ hệ số đầu bằng 0 | Xác định hệ số khác 0 có số mũ cao nhất. |
| Gán bậc 0 cho đa thức không như một hằng khác 0 | Xử lý đa thức không riêng hoặc dùng quy ước \(-\infty\) nhất quán. |
| Chia đa thức hệ số nguyên rồi làm tròn các hệ số thương | Phép chia trên trường hữu tỉ phải giữ phân số chính xác. |
| Chỉ kiểm tra \(f=qg+r\) | Cần thêm điều kiện dư bằng 0 hoặc có bậc nhỏ hơn đa thức chia. |
| Cho rằng nghiệm luôn thuộc trường hệ số ban đầu | Nêu rõ miền đang tìm nghiệm. |
| Cho rằng bậc \(n\) luôn có \(n\) nghiệm phân biệt | Phân biệt miền nghiệm và bội của nghiệm. |
| Áp dụng cận số nghiệm trên mọi vành modulo | Cần giả thiết phù hợp, đặc biệt môđun nguyên tố nếu dùng trường lớp dư. |
| Cùng giá trị tại vài điểm nên kết luận cùng đa thức | Dùng hệ số hoặc đủ số điểm phân biệt với một cận bậc đã biết. |
| Dùng số gần 0 của phép tính gần đúng làm bằng chứng nghiệm chính xác | Phân biệt sai số số học với đẳng thức đại số. |

## 16. Bài tập tự luyện có hướng dẫn

### Bài 1: Nhận diện bậc

Tìm bậc và hệ số đầu của \(0x^5+3x^2-7\), rồi so sánh với đa thức không.

**Hướng dẫn:** Đa thức đã cho có bậc 2, hệ số đầu 3. Đa thức không không có một bậc nguyên không âm theo quy ước thông thường.

### Bài 2: Chia đa thức

Chia \(x^3+2x^2-x-2\) cho \(x+2\) trên \(\mathbb Q\).

**Hướng dẫn:** Thương là \(x^2-1\), dư 0, vì:

\[
x^3+2x^2-x-2=(x+2)(x^2-1).
\]

Các nghiệm là \(-2,1,-1\).

### Bài 3: Tìm dư không cần chia dài

Tìm dư khi chia \(2x^4-3x+5\) cho \(x-2\).

**Hướng dẫn:** Dư là \(f(2)=2\cdot16-6+5=31\).

### Bài 4: Nghiệm và miền hệ số

Đa thức \(x^2-3\) có nghiệm trong \(\mathbb Q\) không? Trong \(\mathbb R\) thì sao?

**Hướng dẫn:** Không có nghiệm hữu tỉ; có hai nghiệm thực \(\pm\sqrt3\). Đổi miền nghiệm có thể đổi kết luận tồn tại nghiệm.

### Bài 5: Bội và số nghiệm phân biệt

Với \(f(x)=(x-2)^3(x+1)^2\), nêu bậc, các nghiệm phân biệt và bội của chúng.

**Hướng dẫn:** Bậc 5, nghiệm 2 bội 3 và nghiệm \(-1\) bội 2. Có hai nghiệm phân biệt, tổng bội bằng 5.

### Bài 6: Vì sao cần trường?

Trong \(\mathbb Z_8\), kiểm tra rằng 3 và 5 đều là nghiệm của \(x^2-1\). Điều này có mâu thuẫn cận số nghiệm bậc 2 không khi tính cả 1 và 7?

**Hướng dẫn:** \(3^2\equiv5^2\equiv1\pmod8\). Có tổng cộng bốn nghiệm, nhưng không mâu thuẫn vì \(\mathbb Z_8\) không phải trường.

### Bài 7: Kiểm tra đồng nhất bằng số điểm

Hai đa thức trên \(\mathbb Q\) có bậc không quá 3 và cho cùng giá trị tại bốn điểm hữu tỉ phân biệt. Có đủ kết luận chúng bằng nhau không?

**Hướng dẫn:** Có. Nếu khác nhau, hiệu là đa thức khác 0 bậc không quá 3 nhưng có ít nhất bốn nghiệm, trái với định lý giới hạn số nghiệm.

### Bài 8: Phân biệt biểu thức và hàm trên trường hữu hạn

Trong \(\mathbb F_2[x]\), \(x^2-x\) có bằng đa thức không không? Hàm do nó tạo trên \(\mathbb F_2\) có bằng hàm không không?

**Hướng dẫn:** Đa thức hình thức không bằng đa thức không vì có hệ số khác 0. Hàm tạo ra bằng hàm không vì cả hai phần tử 0 và 1 đều là nghiệm.

Làm việc chính xác với đa thức đòi hỏi giữ rõ ba lớp thông tin: miền hệ số, đối tượng đa thức hình thức và miền đang tìm nghiệm. Khi các lớp đó được xác định, phép chia lấy dư, định lý nhân tử và giới hạn số nghiệm trở thành những công cụ có thể dùng để xây dựng và chứng minh thuật toán.