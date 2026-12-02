# Tổng rút gọn (telescoping) và khử các số hạng

Một tổng có nhiều số hạng chưa chắc cần nhiều phép cộng để tính. Nếu mỗi số hạng là hiệu của hai giá trị liên tiếp, phần dương của một hạng có thể triệt tiêu với phần âm của hạng kế tiếp. Khi đó phần lớn biểu thức biến mất, chỉ còn những giá trị ở biên.

Kỹ thuật này gọi là **tổng rút gọn** hoặc *telescoping sum*. Nó xuất hiện trong tổng phân thức, hiệu căn, logarit, tổng tiền tố và phân tích chi phí của một chuỗi thao tác. Điểm cốt lõi là tìm một cách viết khiến các số hạng khớp nhau về giá trị nhưng trái dấu.

## 1. Mẫu rút gọn cơ bản

Cho dãy \(F(k)\), xét:

\[
S=\sum_{k=m}^{n}\bigl(F(k)-F(k+1)\bigr),
\qquad m\leq n.
\]

Khai triển:

\[
\begin{aligned}
S={}&F(m)-F(m+1)\\
&+F(m+1)-F(m+2)\\
&+\cdots\\
&+F(n)-F(n+1).
\end{aligned}
\]

Mỗi giá trị \(F(m+1),\ldots,F(n)\) xuất hiện một lần với dấu cộng và một lần với dấu trừ. Vì vậy:

\[
\boxed{
\sum_{k=m}^{n}\bigl(F(k)-F(k+1)\bigr)
=F(m)-F(n+1).
}
\]

Nếu đổi hướng hiệu:

\[
\boxed{
\sum_{k=m}^{n}\bigl(F(k+1)-F(k)\bigr)
=F(n+1)-F(m).
}
\]

Dấu và chỉ số ở hai biên phụ thuộc chính xác cách viết số hạng ban đầu.

### 1.1. Viết theo số lượng số hạng

Với \(N\geq0\):

\[
\sum_{k=m}^{m+N-1}\bigl(F(k)-F(k+1)\bigr)
=F(m)-F(m+N).
\]

Khi \(N=0\), tổng rỗng bằng \(0\), còn hai giá trị biên bằng nhau. Cách viết này làm rõ một tổng có \(N\) hiệu sẽ chạm đến giá trị \(F(m+N)\), tức vượt chỉ số bắt đầu của hiệu cuối thêm một bước.

### 1.2. Triệt tiêu là một đẳng thức, không phải bỏ hạng tùy ý

Trong tổng hữu hạn, tính giao hoán và kết hợp của phép cộng cho phép gom các giá trị đối nhau. Các hạng ở giữa không bị xem là nhỏ hoặc không đáng kể; tổng đóng góp của mỗi cặp đúng bằng \(0\).

Vì vậy kỹ thuật áp dụng được cả khi giá trị dương, âm hoặc đổi dấu, miễn là các biểu thức được xác định và những cặp cần khử thực sự bằng nhau.

## 2. Ví dụ đầu tiên: hiệu các phân số liên tiếp

Xét:

\[
S_n=\sum_{k=1}^{n}\left(\frac1k-\frac1{k+1}\right).
\]

Với \(n=4\):

\[
S_4=\left(1-\frac12\right)
+\left(\frac12-\frac13\right)
+\left(\frac13-\frac14\right)
+\left(\frac14-\frac15\right)
=1-\frac15.
\]

Tổng quát:

\[
\boxed{S_n=1-\frac1{n+1}=\frac n{n+1}.}
\]

Công thức biên giúp thay một tổng có \(n\) số hạng bằng hai phép đánh giá đơn giản.

Nếu tổng bắt đầu từ \(3\) và kết thúc ở \(8\):

\[
\sum_{k=3}^{8}\left(\frac1k-\frac1{k+1}\right)
=\frac13-\frac19=\frac29.
\]

Biên đầu không còn là \(1\), và biên cuối là \(1/9\), không phải \(1/8\).

## 3. Phân tích phân thức để tạo hiệu

Một tổng chưa có dạng hiệu rõ ràng vẫn có thể biến đổi thành dạng đó.

Với \(k\geq1\):

\[
\frac1{k(k+1)}
=\frac1k-\frac1{k+1},
\]

vì:

\[
\frac1k-\frac1{k+1}
=\frac{(k+1)-k}{k(k+1)}.
\]

Do đó:

\[
\boxed{
\sum_{k=1}^{n}\frac1{k(k+1)}
=1-\frac1{n+1}
=\frac n{n+1}.
}
\]

### 3.1. Cách tìm hệ số thay vì đoán

Đặt:

\[
\frac1{k(k+1)}=\frac Ak+\frac B{k+1}.
\]

Quy đồng tử số:

\[
1=A(k+1)+Bk=(A+B)k+A.
\]

So sánh hệ số cho \(A=1\), \(B=-1\). Dấu trừ tạo cơ hội triệt tiêu giữa những số hạng liên tiếp.

### 3.2. Một họ công thức cùng cấu trúc

Với số nguyên \(d>0\), \(k\geq1\):

\[
\frac1{k(k+d)}
=\frac1d\left(\frac1k-\frac1{k+d}\right).
\]

Khi cộng theo \(k\), độ lệch giữa hai chỉ số là \(d\), nên thường còn nhiều hơn một hạng ở mỗi biên. Không được dùng máy móc công thức chỉ còn một hạng đầu và một hạng cuối của trường hợp \(d=1\).

## 4. Rút gọn với độ lệch lớn hơn một

Xét trường hợp \(d=2\):

\[
S_n=\sum_{k=1}^{n}\frac1{k(k+2)}
=\frac12\sum_{k=1}^{n}
\left(\frac1k-\frac1{k+2}\right).
\]

Hai tổng tách ra là:

\[
\sum_{k=1}^{n}\frac1k
\quad\text{và}\quad
\sum_{k=1}^{n}\frac1{k+2}.
\]

Tổng thứ hai có các chỉ số từ \(3\) đến \(n+2\). Sau khi khử phần trùng, còn:

\[
\boxed{
S_n=\frac12\left(
1+\frac12-\frac1{n+1}-\frac1{n+2}
\right).
}
\]

Công thức đúng với \(n\geq1\). Nếu các khối biên có phần chồng lên nhau ở \(n\) nhỏ, những phần đó cũng tự triệt tiêu trong biểu thức cuối.

Ví dụ \(n=2\):

\[
\frac1{1\cdot3}+\frac1{2\cdot4}
=\frac13+\frac18=\frac{11}{24}.
\]

Biểu thức biên cũng cho:

\[
\frac12\left(1+\frac12-\frac13-\frac14\right)
=\frac{11}{24}.
\]

### 4.1. Mẫu độ lệch tổng quát

Với \(d\geq1\), \(n\geq1\):

\[
\sum_{k=1}^{n}\bigl(F(k)-F(k+d)\bigr)
=\sum_{k=1}^{d}F(k)
-\sum_{k=n+1}^{n+d}F(k).
\]

Có thể chứng minh bằng cách viết hai tổng theo cùng miền chỉ số. Công thức không yêu cầu \(n\geq d\); khi các khối biên chồng nhau, hai tổng biên vẫn khử các phần tử chung đúng cách.

Với \(d\) cố định, số hạng còn lại ở biên không tăng theo \(n\). Tuy nhiên, việc tính từng giá trị \(F(k)\) vẫn có thể có chi phí riêng.

## 5. Hiệu căn nhờ nhân liên hợp

Xét:

\[
S_n=\sum_{k=1}^{n}
\frac1{\sqrt{k+1}+\sqrt k}.
\]

Nhân tử và mẫu với biểu thức liên hợp:

\[
\frac1{\sqrt{k+1}+\sqrt k}
=\frac{\sqrt{k+1}-\sqrt k}{(k+1)-k}
=\sqrt{k+1}-\sqrt k.
\]

Vì \(k\geq1\), các căn và mẫu số đều được xác định, mẫu dương. Vậy:

\[
\boxed{S_n=\sqrt{n+1}-1.}
\]

Kỹ thuật ở đây gồm hai bước: biến đổi một phân thức thành hiệu, rồi áp dụng rút gọn. Chỉ nhận thấy có căn liên tiếp chưa đủ; phép nhân liên hợp cung cấp đẳng thức cần thiết.

## 6. Logarit và tích rút gọn

Với \(k\geq1\), dùng tính chất logarit:

\[
\ln\left(\frac{k+1}{k}\right)
=\ln(k+1)-\ln k.
\]

Do đó:

\[
\boxed{
\sum_{k=1}^{n}\ln\left(\frac{k+1}{k}\right)
=\ln(n+1)-\ln1=\ln(n+1).
}
\]

Mọi đối số logarit đều dương, nên phép biến đổi hợp lệ trên số thực.

Ta cũng có thể nhìn qua tích:

\[
\prod_{k=1}^{n}\frac{k+1}{k}
=\frac21\cdot\frac32\cdot\frac43\cdots\frac{n+1}{n}
=n+1.
\]

Lấy logarit của tích đưa ta trở lại tổng trên. Đây là sự liên hệ giữa triệt tiêu thừa số trong tích và triệt tiêu số hạng trong tổng.

Không được thay tổng logarit bằng logarit của tổng. Quy tắc đúng là tổng logarit bằng logarit của tích khi các đối số thỏa điều kiện.

## 7. Sai phân: nhìn tổng như phép toán ngược của hiệu

Định nghĩa sai phân tiến:

\[
\Delta F(k)=F(k+1)-F(k).
\]

Nếu tìm được \(F\) sao cho:

\[
a_k=\Delta F(k),
\]

thì:

\[
\boxed{
\sum_{k=m}^{n}a_k=F(n+1)-F(m).
}
\]

Có thể xem \(F\) là một “nguyên hàm rời rạc” của dãy \(a_k\). Đây là tên gợi trực giác; phép toán đang dùng là sai phân và tổng hữu hạn.

Về nguyên tắc, luôn có thể định nghĩa \(F\) bằng tổng các số hạng trước đó. Nhưng cách đó có thể chỉ chuyển bài toán sang một tên khác. Điều hữu ích là tìm được một biểu thức \(F(k)\) dễ tính hoặc có dạng đơn giản.

### 7.1. Tổng các số nguyên liên tiếp

Chọn:

\[
F(k)=\frac{k(k-1)}2.
\]

Ta có:

\[
F(k+1)-F(k)
=\frac{(k+1)k-k(k-1)}2=k.
\]

Vì vậy:

\[
\sum_{k=1}^{n}k
=F(n+1)-F(1)
=\frac{n(n+1)}2.
\]

Công thức tổng quen thuộc cũng có thể được chứng minh bằng rút gọn của một dãy sai phân.

### 7.2. Liên hệ với tổng cấp số nhân

Với \(r\ne1\):

\[
r^k=\frac{r^{k+1}-r^k}{r-1}.
\]

Cộng từ \(k=0\) đến \(n-1\):

\[
\sum_{k=0}^{n-1}r^k
=\frac{r^n-1}{r-1}.
\]

Như vậy tổng cấp số nhân cũng là một ví dụ dùng hiệu của hai giá trị liên tiếp, sau khi đưa vào hệ số thích hợp. Trường hợp \(r=1\) phải xử lý riêng vì không thể chia cho \(r-1\).

## 8. Tổng tiền tố và truy vấn một đoạn

Cho dãy \(a_1,\ldots,a_n\), đặt:

\[
P_0=0,
\qquad P_k=\sum_{i=1}^{k}a_i.
\]

Khi đó:

\[
a_k=P_k-P_{k-1}.
\]

Tổng trên đoạn \([L,R]\), với \(1\leq L\leq R\leq n\), là:

\[
\begin{aligned}
\sum_{k=L}^{R}a_k
&=\sum_{k=L}^{R}(P_k-P_{k-1})\\
&=P_R-P_{L-1}.
\end{aligned}
\]

Các tiền tố ở giữa triệt tiêu đúng như mẫu telescoping. Đây là cơ sở của kỹ thuật tổng tiền tố trong thuật toán.

Sau khi tính mảng \(P\) bằng \(O(n)\) phép cộng, mỗi truy vấn đoạn cần một phép trừ. Theo mô hình số học có chi phí hằng số, truy vấn mất \(O(1)\); nếu dùng số nguyên độ dài tùy ý, chi phí phép trừ còn phụ thuộc số bit.

Chỉ số \(L-1\) không phải chi tiết tùy ý: ta phải bỏ toàn bộ phần đứng trước đoạn cần lấy, nhưng giữ lại \(a_L\).

## 9. Ứng dụng: cộng các thay đổi của trạng thái

Nếu một đại lượng trạng thái có các giá trị:

\[
\Phi_0,\Phi_1,\ldots,\Phi_N,
\]

thì tổng thay đổi là:

\[
\boxed{
\sum_{t=1}^{N}(\Phi_t-\Phi_{t-1})
=\Phi_N-\Phi_0.
}
\]

Không cần biết từng biến động tăng giảm như thế nào để tính tổng biến động, nếu đã biết hai giá trị đầu cuối.

Đẳng thức này xuất hiện trong việc theo dõi số phần tử, số dư tài nguyên hoặc một hàm thế năng dùng để phân tích thuật toán.

### 9.1. Hàm thế năng trong phân tích khấu hao

Gọi \(c_t\) là chi phí thực của thao tác thứ \(t\). Định nghĩa chi phí khấu hao:

\[
\widehat c_t=c_t+\Phi_t-\Phi_{t-1}.
\]

Cộng \(N\) thao tác:

\[
\sum_{t=1}^{N}\widehat c_t
=\sum_{t=1}^{N}c_t+\Phi_N-\Phi_0.
\]

Sắp xếp lại:

\[
\boxed{
\sum_{t=1}^{N}c_t
=\sum_{t=1}^{N}\widehat c_t+\Phi_0-\Phi_N.
}
\]

Nếu \(\Phi_0=0\) và mọi thế năng cuối đều không âm, tổng chi phí thực không vượt tổng chi phí khấu hao.

### 9.2. Ví dụ ngăn xếp với thao tác lấy nhiều phần tử

Bắt đầu từ ngăn xếp rỗng, chọn thế năng bằng số phần tử hiện có.

- `push` thêm một phần tử, chi phí thực quy ước bằng \(1\). Thế năng tăng \(1\), nên chi phí khấu hao bằng \(2\).
- `multipop` lấy ra \(t\) phần tử đang có, chi phí thực quy ước bằng \(t+1\), gồm việc lấy từng phần tử và một chi phí gọi hằng số. Thế năng giảm \(t\), nên chi phí khấu hao bằng \(1\).

Với \(N\) thao tác thuộc hai loại này, tổng chi phí khấu hao không quá \(2N\). Thế năng ban đầu bằng \(0\), cuối không âm, nên tổng chi phí thực cũng không quá \(2N\) trong mô hình đã chọn.

Một lần `multipop` có thể rất đắt, nhưng tổng thay đổi số phần tử được gom về hai biên. Kỹ thuật rút gọn làm rõ vì sao chi phí lớn không thể xuất hiện tùy ý mà không có những lần thêm phần tử trước đó.

## 10. Tính tổng phân thức chính xác bằng Java

Xét tổng:

\[
\sum_{k=L}^{R}\frac1{k(k+1)}
=\frac1L-\frac1{R+1}
=\frac{R+1-L}{L(R+1)},
\qquad1\leq L\leq R.
\]

Đoạn mã dùng `BigInteger` để tránh tràn số ở các giá trị biên và giữ kết quả dưới dạng phân số chính xác.

```java
import java.math.BigInteger;

public class TelescopingSum {
    // Kết quả gồm tử số và mẫu số đã rút gọn.
    static BigInteger[] reciprocalProductSum(
            BigInteger left, BigInteger right) {
        if (left.signum() <= 0 || right.compareTo(left) < 0) {
            throw new IllegalArgumentException(
                "Require 1 <= left <= right"
            );
        }

        BigInteger afterRight = right.add(BigInteger.ONE);
        BigInteger numerator = afterRight.subtract(left);
        BigInteger denominator = left.multiply(afterRight);
        BigInteger common = numerator.gcd(denominator);

        return new BigInteger[]{
            numerator.divide(common),
            denominator.divide(common)
        };
    }

    static void printFraction(BigInteger[] fraction) {
        System.out.println(fraction[0] + "/" + fraction[1]);
    }

    public static void main(String[] args) {
        printFraction(reciprocalProductSum(
            BigInteger.ONE, BigInteger.valueOf(5)
        )); // 5/6

        printFraction(reciprocalProductSum(
            BigInteger.valueOf(3), BigInteger.valueOf(8)
        )); // 2/9
    }
}
```

Đoạn mã giả định các đối số khác `null` và chỉ nhận đoạn không rỗng có chỉ số dương. Không có vòng lặp qua từng \(k\); phép rút gọn đã chuyển toàn bộ tổng thành biểu thức ở hai biên.

Số phép toán số học không tăng theo số lượng số hạng trong đoạn, nhưng chi phí cộng, nhân, gcd và chia vẫn phụ thuộc độ dài bit của các đầu vào. Công thức ngắn không có nghĩa mọi phép tính trên số lớn đều mất thời gian hằng số.

### 10.1. Tránh chia nguyên sai nghĩa

Nếu viết trực tiếp trong Java:

```java
1 / k
```

với `k` nguyên lớn hơn \(1\), kết quả là \(0\), không phải phân số \(1/k\). Một tổng phân thức cần biểu diễn phù hợp, như phân số chính xác ở trên hoặc số dấu phẩy động khi chấp nhận gần đúng.

Tương tự, `1 / (k * (k + 1))` có thể vừa bị chia nguyên vừa tràn tích trung gian. Biến đổi toán học và lựa chọn kiểu số phải được xét cùng nhau.

## 11. Tổng hữu hạn và việc xét giới hạn

Telescoping trước hết là một đẳng thức cho các tổng hữu hạn. Nếu muốn xét tổng vô hạn, cách đúng là tìm tổng riêng \(S_n\), rồi xét giới hạn khi \(n\) tăng.

Ví dụ:

\[
S_n=\sum_{k=1}^{n}\frac1{k(k+1)}
=1-\frac1{n+1}
\]

tiến đến \(1\).

Ngược lại:

\[
\sum_{k=1}^{n}\bigl((k+1)-k\bigr)=n,
\]

nên các tổng riêng tăng không bị chặn. Có cấu trúc rút gọn không bảo đảm tổng vô hạn có giá trị hữu hạn.

Không nên viết một dãy vô hạn các hạng rồi tự khử và bỏ hạng cuối mà chưa xét giới hạn của phần biên. Chính biểu thức biên quyết định hành vi của tổng riêng.

## 12. Quy trình nhận diện và xử lý

Một cách làm có hệ thống là:

1. **Ghi rõ miền chỉ số và điều kiện xác định.** Chú ý mẫu bằng \(0\), căn và logarit.
2. **Tìm dạng hiệu.** Thử phân tích phân thức, nhân liên hợp, dùng logarit hoặc nhận ra sai phân đa thức.
3. **Xác định độ lệch.** Hai phần có dạng \(F(k),F(k+1)\) hay \(F(k),F(k+d)\)?
4. **Viết vài hạng đầu và cuối.** Chỉ ra những giá trị xuất hiện trái dấu, thay vì khử theo cảm giác.
5. **Giữ đủ các hạng biên.** Độ lệch lớn hơn một có thể để lại nhiều hạng mỗi phía.
6. **Đối chiếu trường hợp nhỏ.** Một số hạng hoặc hai số hạng giúp phát hiện dấu và chỉ số sai.
7. **Chỉ sau đó rút ra chi phí hoặc giới hạn.** Mỗi giá trị biên vẫn có thể cần tính toán riêng.

Không phải mọi tổng đều có một dạng rút gọn ngắn dễ tìm. Nếu biến đổi không tạo hai dãy giá trị khớp nhau theo chỉ số, không có cơ sở để bỏ phần giữa.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Chỉ cần trong ngoặc có dấu trừ là tổng sẽ rút gọn | Hai dãy phải khớp nhau theo một phép dịch chỉ số phù hợp |
| Tổng \(F(k)-F(k+1)\) kết thúc ở \(F(n)\) | Biên cuối là \(-F(n+1)\) |
| Độ lệch \(d\) vẫn chỉ còn một hạng mỗi phía | Có thể còn \(d\) hạng ở mỗi biên |
| Có thể bỏ các hạng giữa vì chúng nhỏ | Chúng triệt tiêu chính xác theo từng cặp, không phải bị bỏ gần đúng |
| Tổng logarit là logarit của tổng | Quy tắc đúng liên quan đến logarit của tích |
| Công thức biên có số phép toán ít thì luôn có thời gian hằng số | Cần xét chi phí đánh giá biên và kích thước số |
| Tổng rút gọn luôn cho một tổng vô hạn hội tụ | Phải xét giới hạn tổng riêng; phần biên có thể tăng vô hạn |
| Phân thức toán học dùng được nguyên xi với chia số nguyên | Phải chọn kiểu biểu diễn số phù hợp |

## 14. Bài tập tự kiểm tra

### Bài 1. Hiệu liên tiếp

Tính:

\[
\sum_{k=2}^{10}\left(\frac1k-\frac1{k+1}\right).
\]

**Đáp án:** \(1/2-1/11=9/22\).

### Bài 2. Phân thức

Tính:

\[
\sum_{k=1}^{9}\frac1{k(k+1)}.
\]

**Đáp án:** \(1-1/10=9/10\).

### Bài 3. Hiệu căn

Tính:

\[
\sum_{k=1}^{8}\frac1{\sqrt{k+1}+\sqrt k}.
\]

**Đáp án:** \(\sqrt9-1=2\).

### Bài 4. Độ lệch hai

Rút gọn:

\[
\sum_{k=1}^{n}\left(\frac1k-\frac1{k+2}\right).
\]

**Đáp án:**

\[
1+\frac12-\frac1{n+1}-\frac1{n+2}.
\]

Không có hệ số \(1/2\) ngoài tổng trong đề bài này; hệ số đó chỉ xuất hiện khi bắt đầu từ \(1/[k(k+2)]\).

### Bài 5. Tổng tiền tố

Biết \(P_0=0\), \(P_3=12\), \(P_7=31\). Tính tổng các phần tử từ vị trí \(4\) đến \(7\).

**Đáp án:** \(P_7-P_3=19\).

### Bài 6. Dấu của hiệu biên

Nếu \(a_k=F(k+1)-F(k)\), tổng \(\sum_{k=3}^{8}a_k\) bằng gì?

**Đáp án:** \(F(9)-F(3)\).

### Bài 7. Thế năng

Một chuỗi thao tác có tổng chi phí khấu hao bằng \(40\), thế năng ban đầu bằng \(3\), cuối bằng \(8\). Tổng chi phí thực là bao nhiêu?

**Đáp án:** \(40+3-8=35\).

### Bài 8. Không suy hội tụ từ triệt tiêu

Vì sao tổng \(\sum_{k=1}^{n}[(k+1)-k]\) rút gọn được nhưng không có giới hạn hữu hạn khi \(n\) tăng?

**Đáp án:** Tổng bằng \((n+1)-1=n\), tăng không bị chặn. Phần biên không tiến đến một số hữu hạn.

## 15. Các mốc cần nắm

Tổng telescoping rút gọn vì những giá trị ở giữa xuất hiện với hai dấu đối nhau. Mẫu cơ bản giữ lại hai giá trị biên, còn độ lệch lớn hơn một để lại các khối biên tương ứng. Bước khó thường là tìm cách viết số hạng thành một hiệu phù hợp.

Phân tích phân thức, nhân liên hợp, logarit và sai phân cung cấp các dạng hiệu thường gặp. Trong khoa học máy tính, cùng cấu trúc xuất hiện ở truy vấn tổng đoạn và tổng thay đổi của hàm thế năng. Mỗi ứng dụng đều cần giữ đúng chỉ số, điều kiện xác định và cách biểu diễn số khi đưa công thức vào chương trình.