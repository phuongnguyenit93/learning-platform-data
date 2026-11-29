# Giải quan hệ truy hồi bằng hàm sinh

Hàm sinh gom toàn bộ một dãy số vào một chuỗi lũy thừa. Nhờ đó, các số hạng trễ trong truy hồi trở thành những tích với lũy thừa của \(x\), và một hệ điều kiện trên nhiều chỉ số có thể chuyển thành một phương trình đại số.

Phương pháp gồm hai phần riêng: tìm đúng hàm sinh từ truy hồi và điều kiện đầu, rồi lấy hệ số để thu được công thức của dãy. Trong khoa học máy tính, cách làm này giúp phân tích số cấu hình, số lời giải của bài toán đếm và dạng tăng trưởng của các dãy phát sinh từ thuật toán.

## 1. Mô hình và các quy tắc cần dùng

Với dãy \((a_n)_{n\ge0}\), đặt hàm sinh thông thường

\[
A(x)=\sum_{n=0}^{\infty}a_nx^n.
\]

Ta làm việc với chuỗi lũy thừa hình thức: \(x\) ghi nhận chỉ số, và các đẳng thức được hiểu theo từng hệ số. Không cần chọn giá trị số cho \(x\) để cộng, nhân hoặc đổi chỉ số hợp lệ.

Các quy tắc cơ bản:

\[
\sum_{n=1}^{\infty}a_nx^n=A(x)-a_0,
\]

\[
\sum_{n=1}^{\infty}a_{n-1}x^n=xA(x),
\]

\[
\sum_{n=2}^{\infty}a_nx^n=A(x)-a_0-a_1x,
\]

\[
\sum_{n=2}^{\infty}a_{n-1}x^n=x(A(x)-a_0),
\]

\[
\sum_{n=2}^{\infty}a_{n-2}x^n=x^2A(x).
\]

Hai tổng chứa \(a_{n-1}\) có thể khác biểu thức nếu cận bắt đầu khác nhau. Điều kiện đầu xuất hiện chính từ những hạng phải trừ để đưa tổng về \(A(x)\).

Ký hiệu \([x^n]A(x)\) là hệ số của \(x^n\). Mục tiêu cuối cùng là tìm \(a_n=[x^n]A(x)\).

## 2. Quy trình giải một truy hồi

1. **Xác định miền:** truy hồi đúng từ \(n\) nào, có những điều kiện đầu nào?
2. **Đặt hàm sinh:** thường dùng \(A(x)=\sum_{n\ge0}a_nx^n\).
3. **Nhân với \(x^n\) và cộng:** chỉ cộng trên những chỉ số mà truy hồi thực sự đúng.
4. **Đổi chỉ số từng tổng:** ghi lại các đa thức hiệu chỉnh từ điều kiện đầu.
5. **Giải phương trình theo \(A(x)\).**
6. **Lấy hệ số:** dùng khai triển đã biết, phân tích phân thức hoặc đồng nhất hệ số.
7. **Đối chiếu:** kiểm tra điều kiện đầu và một vài giá trị tiếp theo với truy hồi ban đầu.

Việc tìm một phân thức có mẫu số phù hợp chưa đủ. Tử số còn phải phản ánh đúng điều kiện đầu và vế không thuần nhất.

## 3. Ví dụ tuyến tính bậc một có vế không thuần nhất

Cho

\[
a_0=1,\qquad a_n=2a_{n-1}+1\quad(n\ge1).
\]

Đặt \(A(x)=\sum_{n\ge0}a_nx^n\). Nhân truy hồi với \(x^n\), cộng từ \(n=1\):

\[
\sum_{n=1}^{\infty}a_nx^n
=2\sum_{n=1}^{\infty}a_{n-1}x^n
+\sum_{n=1}^{\infty}x^n.
\]

Suy ra

\[
A(x)-1=2xA(x)+\frac{x}{1-x}.
\]

Đưa các hạng chứa \(A(x)\) sang một phía:

\[
(1-2x)A(x)=1+\frac{x}{1-x}=\frac1{1-x}.
\]

Vậy

\[
A(x)=\frac1{(1-x)(1-2x)}.
\]

### Lấy hệ số bằng phân tích phân thức

Tìm \(u,v\) sao cho

\[
\frac1{(1-x)(1-2x)}
=\frac{u}{1-x}+\frac{v}{1-2x}.
\]

Nhân với mẫu chung:

\[
1=u(1-2x)+v(1-x).
\]

So hệ số cho \(u+v=1\), \(-2u-v=0\), nên \(u=-1,v=2\). Do đó:

\[
A(x)=-\frac1{1-x}+\frac2{1-2x}.
\]

Dùng chuỗi hình học \(1/(1-rx)=\sum_{n\ge0}r^nx^n\):

\[
\boxed{a_n=2^{n+1}-1},\qquad n\ge0.
\]

Kiểm tra: \(a_0=1\), và

\[
2a_{n-1}+1=2(2^n-1)+1=2^{n+1}-1=a_n.
\]

Dãy bắt đầu bằng \(1,3,7,15,31,\ldots\).

## 4. Ví dụ bậc hai: dãy Fibonacci

Cho

\[
f_0=0,\qquad f_1=1,\qquad
f_n=f_{n-1}+f_{n-2}\quad(n\ge2).
\]

Đặt \(F(x)=\sum_{n\ge0}f_nx^n\). Cộng truy hồi từ \(n=2\):

\[
F(x)-f_0-f_1x
=x(F(x)-f_0)+x^2F(x).
\]

Thay điều kiện đầu:

\[
F(x)-x=xF(x)+x^2F(x),
\]

nên

\[
\boxed{F(x)=\frac{x}{1-x-x^2}}.
\]

### Từ hàm sinh đến công thức tường minh

Đặt

\[
\alpha=\frac{1+\sqrt5}{2},
\qquad
\beta=\frac{1-\sqrt5}{2}.
\]

Ta có \(\alpha+\beta=1\), \(\alpha\beta=-1\), nên

\[
1-x-x^2=(1-\alpha x)(1-\beta x).
\]

Phân tích:

\[
F(x)=\frac1{\sqrt5}
\left(\frac1{1-\alpha x}-\frac1{1-\beta x}\right).
\]

Lấy hệ số:

\[
\boxed{f_n=\frac{\alpha^n-\beta^n}{\sqrt5}}.
\]

Các biểu thức có căn vẫn cho số nguyên vì chúng là hệ số của hàm sinh đã xác định bởi truy hồi nguyên. Công thức có thể dùng cho lập luận toán học; khi cần tính số nguyên chính xác trên máy, tính bằng truy hồi và số nguyên lớn tránh sai số do biểu diễn số thực.

Vì \(\alpha>1\) và \(\lvert\beta\rvert<1\), công thức cũng cho thấy

\[
f_n\sim\frac{\alpha^n}{\sqrt5}.
\]

Như vậy, hàm sinh không chỉ cho giá trị mà còn nối truy hồi với dạng tăng trưởng theo hàm mũ.

## 5. Nghiệm lặp của mẫu số tạo hệ số đa thức theo \(n\)

Xét

\[
a_0=1,\qquad a_1=3,\qquad
a_n=2a_{n-1}-a_{n-2}\quad(n\ge2).
\]

Từ cách đổi chỉ số tương tự:

\[
A(x)-1-3x=2x(A(x)-1)-x^2A(x).
\]

Suy ra

\[
A(x)=\frac{1+x}{1-2x+x^2}
=\frac{1+x}{(1-x)^2}.
\]

Khai triển cơ bản:

\[
\frac1{(1-x)^2}=\sum_{n=0}^{\infty}(n+1)x^n.
\]

Hạng \(1/(1-x)^2\) đóng góp \(n+1\). Hạng \(x/(1-x)^2\) đóng góp \(n\) khi \(n\ge1\), và 0 khi \(n=0\). Vì thế:

\[
\boxed{a_n=2n+1},\qquad n\ge0.
\]

Kiểm tra \(2(2n-1)-(2n-3)=2n+1\) với \(n\ge2\), và hai điều kiện đầu cũng đúng.

Tổng quát, với \(m\ge1\):

\[
\frac1{(1-rx)^m}
=\sum_{n=0}^{\infty}\binom{n+m-1}{m-1}r^nx^n.
\]

Khi \(r\ne0\), hệ số có dạng một đa thức theo \(n\), bậc \(m-1\), nhân với \(r^n\). Đây là lý do nhân tử lặp trong mẫu số dẫn đến những hạng như \(nr^n\), \(n^2r^n\) trong lời giải truy hồi.

## 6. Vế không thuần nhất phụ thuộc chỉ số

Cho

\[
s_0=0,\qquad s_n=s_{n-1}+n\quad(n\ge1).
\]

Hàm sinh của dãy \(n\) là

\[
\sum_{n=1}^{\infty}nx^n=\frac{x}{(1-x)^2}.
\]

Do đó:

\[
S(x)=xS(x)+\frac{x}{(1-x)^2}.
\]

Giải ra

\[
S(x)=\frac{x}{(1-x)^3}.
\]

Với \(n\ge1\), quy tắc dịch và khai triển lũy thừa cho:

\[
s_n=[x^{n-1}]\frac1{(1-x)^3}
=\binom{n+1}{2}
=\frac{n(n+1)}2.
\]

Trường hợp \(n=0\) cũng khớp với công thức cuối. Ta vừa khôi phục công thức tổng \(1+2+\cdots+n\) từ một truy hồi cộng dồn.

Điều cần lưu ý là tổng của vế \(n\) bắt đầu từ \(n=1\), đúng với miền áp dụng của truy hồi. Nếu vế phải có các giá trị đầu khác hoặc truy hồi bắt đầu muộn hơn, cần hiệu chỉnh hàm sinh của vế phải tương ứng.

## 7. Công thức tổng quát cho truy hồi tuyến tính hệ số hằng

Xét truy hồi bậc \(d\ge1\):

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_da_{n-d}+g_n,
\qquad n\ge d,
\]

với các điều kiện đầu \(a_0,\ldots,a_{d-1}\) đã cho. Các \(c_i\) là hằng số.

Đặt

\[
Q(x)=1-c_1x-c_2x^2-\cdots-c_dx^d,
\]

\[
H(x)=\sum_{n=d}^{\infty}g_nx^n.
\]

Ở đây \(H(x)\) chỉ chứa đúng phần vế không thuần nhất xuất hiện trong truy hồi. Không cần tự gán thêm các giá trị \(g_n\) trước \(n=d\).

Khi nhân với \(x^n\) và cộng từ \(n=d\), ta thu được

\[
Q(x)A(x)=P(x)+H(x),
\]

trong đó

\[
P(x)=\sum_{j=0}^{d-1}
\left(a_j-\sum_{i=1}^{j}c_i a_{j-i}\right)x^j.
\]

Tổng trong ngoặc tại \(j=0\) là tổng rỗng, bằng 0. Vì thế:

\[
\boxed{A(x)=\frac{P(x)+H(x)}{Q(x)}}.
\]

### Ý nghĩa của các thành phần

- \(Q(x)\) mã hóa các độ trễ và hệ số truy hồi.
- \(P(x)\) mã hóa các điều kiện đầu trước khi truy hồi bắt đầu.
- \(H(x)\) mã hóa vế không thuần nhất trên miền chỉ số đúng.

Với \(d=2\), công thức cho

\[
P(x)=a_0+(a_1-c_1a_0)x.
\]

Nếu truy hồi thuần nhất, \(H(x)=0\), nên \(A(x)=P(x)/Q(x)\) là một hàm hữu tỉ. Nếu \(H(x)\) hữu tỉ thì \(A(x)\) cũng hữu tỉ.

Hệ số tự do của \(Q(x)\) bằng 1, nên nó có nghịch đảo hình thức duy nhất. Điều này phù hợp với việc truy hồi và các điều kiện đầu xác định duy nhất dãy.

## 8. Những công cụ lấy hệ số thường dùng

| Hàm sinh | Hệ số của \(x^n\) |
|---|---|
| \(1/(1-rx)\) | \(r^n\) |
| \(1/(1-rx)^2\) | \((n+1)r^n\) |
| \(1/(1-rx)^m\), \(m\ge1\) | \(\binom{n+m-1}{m-1}r^n\) |
| \(x^sB(x)\) | 0 nếu \(n<s\); \([x^{n-s}]B(x)\) nếu \(n\ge s\) |
| \(uB(x)+vC(x)\) | \(u[x^n]B(x)+v[x^n]C(x)\) |

Với hàm hữu tỉ, một lộ trình phổ biến là:

1. Chia đa thức trước nếu phân thức không thực sự có bậc tử nhỏ hơn bậc mẫu.
2. Phân tích mẫu số thành các nhân tử phù hợp trên một trường hệ số thuận tiện.
3. Phân tích thành các phân thức đơn, kể cả những lũy thừa của nhân tử lặp.
4. Dùng bảng hệ số và tính tuyến tính.

Nếu chỉ cần một đoạn đầu của dãy, không nhất thiết phải tìm công thức đóng hay phân tích mẫu số. Có thể chia chuỗi hình thức hoặc dùng trực tiếp truy hồi.

Các nhân tử ở mẫu chỉ phản ánh đúng cấu trúc sau khi đã rút gọn các nhân tử chung với tử. Không nên kết luận dạng tăng trưởng từ một mẫu số chưa được kiểm tra khả năng triệt tiêu.

## 9. Khi truy hồi không còn tuyến tính hệ số hằng

Phương pháp hàm sinh vẫn hữu ích, nhưng loại phương trình nhận được có thể đổi.

### 9.1. Truy hồi có tích chập tạo phương trình phi tuyến

Cho

\[
c_0=1,\qquad
c_n=\sum_{i=0}^{n-1}c_i c_{n-1-i}\quad(n\ge1).
\]

Đặt \(C(x)=\sum_{n\ge0}c_nx^n\). Tích \(C(x)^2\) có hệ số bậc \(n-1\) bằng tổng tích chập trong truy hồi, nên

\[
C(x)-1=xC(x)^2.
\]

Giải phương trình bậc hai:

\[
C(x)=\frac{1\pm\sqrt{1-4x}}{2x}.
\]

Trong khai triển hình thức có hệ số tự do của căn bằng 1, nhánh dấu cộng tạo hạng bậc \(-1\), không phù hợp với hàm sinh thông thường. Nhánh đúng là

\[
C(x)=\frac{1-\sqrt{1-4x}}{2x}
=1+x+2x^2+5x^3+\cdots.
\]

Điều kiện đầu và yêu cầu không có số mũ âm giúp chọn nghiệm đúng của phương trình đại số. Giải phương trình mà bỏ qua nhánh nghiệm là chưa hoàn tất.

### 9.2. Hệ số phụ thuộc \(n\) có thể tạo đạo hàm

Đạo hàm hình thức cho

\[
xA'(x)=\sum_{n\ge0}na_nx^n.
\]

Vì vậy, truy hồi có thừa số \(n\) trước một số hạng của dãy có thể dẫn đến phương trình chứa đạo hàm, thay vì một phương trình tuyến tính đơn thuần theo \(A(x)\). Công thức hữu tỉ của phần trước chỉ được bảo đảm trong phạm vi đã nêu; không áp dụng nguyên dạng cho mọi truy hồi.

## 10. Lấy một đoạn hệ số của phân thức trong Java

Giả sử đã tìm được

\[
A(x)=\frac{P(x)}{Q(x)},\qquad Q(0)=1.
\]

Viết \(Q(x)=1+q_1x+\cdots+q_dx^d\), và đặt \(p_n=0\) ngoài phạm vi đa thức tử. Đồng nhất hệ số của \(Q(x)A(x)=P(x)\) cho:

\[
\boxed{a_n=p_n-\sum_{j=1}^{\min(d,n)}q_j a_{n-j}}.
\]

Ta có thể tính lần lượt mà không cần nghiệm của mẫu số.

```java
import java.math.BigInteger;
import java.util.Arrays;

public class RationalSeries {
    // Mảng hệ số được lưu từ bậc thấp đến bậc cao.
    public static BigInteger[] coefficients(
            long[] numerator, long[] denominator, int maxDegree) {
        if (numerator.length == 0 || denominator.length == 0
                || denominator[0] != 1 || maxDegree < 0) {
            throw new IllegalArgumentException("Require nonempty arrays, q0 = 1, N >= 0");
        }

        BigInteger[] a = new BigInteger[Math.addExact(maxDegree, 1)];
        for (int n = 0; n <= maxDegree; n++) {
            BigInteger value = n < numerator.length
                    ? BigInteger.valueOf(numerator[n])
                    : BigInteger.ZERO;

            for (int j = 1; j < denominator.length && j <= n; j++) {
                value = value.subtract(
                        a[n - j].multiply(BigInteger.valueOf(denominator[j])));
            }
            a[n] = value;
        }
        return a;
    }

    public static void main(String[] args) {
        long[] fibonacciNumerator = {0, 1};
        long[] fibonacciDenominator = {1, -1, -1};
        System.out.println(Arrays.toString(coefficients(
                fibonacciNumerator, fibonacciDenominator, 7)));
        // [0, 1, 1, 2, 3, 5, 8, 13]

        System.out.println(Arrays.toString(coefficients(
                new long[] {1, 1}, new long[] {1, -2, 1}, 5)));
        // [1, 3, 5, 7, 9, 11]
    }
}
```

Các hệ số đầu vào của đa thức được giới hạn bởi `long`, còn hệ số kết quả dùng `BigInteger`. Với mẫu bậc \(d\) và cần bậc tối đa \(N\), cách tính dùng \(O(Nd)\) phép nhân cộng số nguyên lớn và lưu \(O(N)\) hệ số kết quả.

Đoạn mã thực hiện việc lấy hệ số của phân thức đã cho. Nó không chứng minh phân thức ấy biểu diễn đúng bài toán ban đầu; điều đó vẫn phải đến từ bước chuyển truy hồi và điều kiện đầu.

## 11. Các lỗi thường gặp và cách phát hiện

| Lỗi | Cách kiểm tra |
|---|---|
| Cộng truy hồi từ chỉ số mà nó chưa đúng | Ghi rõ chỉ số bắt đầu trước khi lấy tổng |
| Biến mọi tổng trễ thành \(x^rA(x)\) | Đổi chỉ số và kiểm tra cận mới |
| Bỏ các hạng điều kiện đầu | Kiểm tra hệ số tự do và hệ số bậc thấp |
| Quên dịch hàm sinh của vế không thuần nhất | So tổng đúng miền với hàm sinh đầy đủ của vế đó |
| Chỉ tìm mẫu số rồi đoán tử | Tính đa thức hiệu chỉnh từ điều kiện đầu |
| Bỏ nhân tử lặp khi phân tích phân thức | Cần đủ các hạng với mẫu \((1-rx)^j\) |
| Chọn sai nhánh của phương trình đại số | Kiểm tra điều kiện đầu và số mũ không âm |
| Nhầm nghiệm đặc trưng \(r\) với nghiệm theo \(x\) của mẫu | Nhân tử \(1-rx\) triệt tiêu tại \(x=1/r\) khi \(r\ne0\) |
| Dùng số thực để tính số đếm lớn cần chính xác | Dùng truy hồi hoặc phép toán số nguyên lớn |

Một kiểm tra có giá trị là nhân biểu thức \(A(x)\) tìm được với mẫu số, rồi so các hệ số đầu với tử. Tuy nhiên, để xác nhận mô hình, còn phải đối chiếu với truy hồi gốc; kiểm tra một đẳng thức đại số nội bộ chưa đủ phát hiện mọi lỗi đặt bài toán.

## 12. Bài tập tự luyện có lời giải

### Bài 1. Truy hồi nhân đơn giản

Cho \(a_0=2\), \(a_n=3a_{n-1}\) với \(n\ge1\). Tìm hàm sinh và công thức dãy.

**Lời giải:** \(A(x)-2=3xA(x)\), nên

\[
A(x)=\frac2{1-3x},\qquad a_n=2\cdot3^n.
\]

### Bài 2. Tăng đều

Cho \(a_0=0\), \(a_n=a_{n-1}+2\) với \(n\ge1\).

**Lời giải:**

\[
A(x)=xA(x)+\frac{2x}{1-x},
\]

nên \(A(x)=2x/(1-x)^2\), và \(a_n=2n\) với \(n\ge0\).

### Bài 3. Hai nhân tử tuyến tính khác nhau

Cho \(b_0=0,b_1=1\) và \(b_n=3b_{n-1}-2b_{n-2}\) khi \(n\ge2\).

**Lời giải:**

\[
B(x)=\frac{x}{1-3x+2x^2}
=\frac1{1-2x}-\frac1{1-x}.
\]

Vì vậy \(b_n=2^n-1\).

### Bài 4. Lấy hệ số với mẫu lặp

Cho \(A(x)=(1+2x)/(1-x)^2\). Tìm \(a_n\).

**Lời giải:** hệ số của hạng thứ nhất là \(n+1\); hệ số của \(2x/(1-x)^2\) là \(2n\) khi \(n\ge1\), và 0 khi \(n=0\). Kết quả thống nhất:

\[
a_n=3n+1,\qquad n\ge0.
\]

### Bài 5. Phát hiện sai điều kiện đầu

Một lời giải cho dãy Fibonacci với \(f_0=0,f_1=1\) kết luận \(F(x)=1/(1-x-x^2)\). Chỉ ra sai sót mà chưa cần khai triển nhiều hạng.

**Lời giải:** hệ số tự do của biểu thức được đề xuất bằng 1, trái với \(f_0=0\). Hàm sinh đúng là \(x/(1-x-x^2)\). Tử số sai cho thấy bước hiệu chỉnh điều kiện đầu đã bị bỏ hoặc làm nhầm.

Giải truy hồi bằng hàm sinh là một chuỗi lập luận theo hệ số: cận tổng tạo điều kiện đầu, độ trễ tạo lũy thừa của \(x\), và khai triển cuối cùng trả lại dãy. Giữ đúng các liên hệ này giúp mỗi biến đổi đại số có ý nghĩa rõ ràng và kiểm tra được.
