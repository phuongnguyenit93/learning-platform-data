# Dịch chỉ số và nhân với một lũy thừa

Trong hàm sinh thông thường, hệ số lưu số lượng còn số mũ lưu kích thước hoặc chỉ số. Vì vậy, nhân với \(x^r\) không làm tăng các hệ số lên \(r\) lần; nó chuyển chúng sang những vị trí có chỉ số lớn hơn \(r\) đơn vị.

Hiểu đúng phép dịch giúp chuyển tổng có chỉ số lệch thành biểu thức hàm sinh, đưa điều kiện đầu vào phương trình truy hồi và mô hình hóa các đối tượng phải có một phần kích thước tối thiểu. Đây cũng là bước dễ sai khi nhầm giữa đổi biến chỉ số và thay đổi cận của tổng.

## 1. Hàm sinh thông thường và phép lấy hệ số

Cho dãy \((a_n)_{n\ge0}\). Hàm sinh thông thường của nó là

\[
A(x)=\sum_{n=0}^{\infty}a_nx^n
=a_0+a_1x+a_2x^2+\cdots.
\]

Ký hiệu \([x^n]A(x)\) nghĩa là hệ số của \(x^n\) trong \(A(x)\), nên

\[
[x^n]A(x)=a_n.
\]

Trong bài này, ta làm việc với **chuỗi lũy thừa hình thức**: \(x\) là ký hiệu dùng để ghi chỉ số, không cần chọn một giá trị số cho nó hay xét hội tụ. Hai chuỗi bằng nhau khi các hệ số tương ứng bằng nhau.

Để viết công thức dịch gọn hơn, quy ước hệ số ở bậc âm của một chuỗi lũy thừa thông thường bằng 0:

\[
[x^j]A(x)=0\quad\text{khi }j<0.
\]

Mọi số dịch \(r\) dưới đây là số nguyên không âm, trừ khi có nêu điều kiện chặt hơn.

## 2. Nhân với \(x^r\): dịch dãy sang phải

Nhân trực tiếp:

\[
x^rA(x)
=\sum_{n=0}^{\infty}a_nx^{n+r}
=a_0x^r+a_1x^{r+1}+a_2x^{r+2}+\cdots.
\]

Đổi chỉ số \(m=n+r\), ta có

\[
x^rA(x)=\sum_{m=r}^{\infty}a_{m-r}x^m.
\]

Vì vậy, nếu \(B(x)=x^rA(x)=\sum_{n\ge0}b_nx^n\), thì

\[
\boxed{
b_n=
\begin{cases}
0,&0\le n<r,\\
a_{n-r},&n\ge r.
\end{cases}
}
\]

Đây là **dịch phải \(r\) vị trí**: thêm \(r\) số 0 vào đầu dãy và giữ nguyên thứ tự các hệ số ban đầu.

### Ví dụ với một dãy bất kỳ

Nếu

\[
A(x)=2+3x+5x^2+7x^3+\cdots,
\]

thì

\[
x^2A(x)=2x^2+3x^3+5x^4+7x^5+\cdots.
\]

| Chỉ số \(n\) | 0 | 1 | 2 | 3 | 4 | 5 |
|---:|---:|---:|---:|---:|---:|---:|
| Hệ số của \(x^2A(x)\) | 0 | 0 | 2 | 3 | 5 | 7 |

Không có hệ số nào bị nhân đôi. Số 2 trong \(x^2\) chỉ quyết định khoảng dịch của số mũ.

### Quy tắc lấy hệ số

\[
\boxed{[x^n]\bigl(x^rA(x)\bigr)=[x^{n-r}]A(x)}.
\]

Quy tắc đúng cho mọi \(n\ge0\) nhờ quy ước hệ số bậc âm bằng 0. Chẳng hạn, \([x^1]x^3A(x)=0\), còn \([x^5]x^3A(x)=a_2\).

Với \(r=0\), phép dịch giữ nguyên hàm sinh và dãy.

## 3. Dịch trái: phải loại các hệ số đầu trước khi chia

Giả sử cần hàm sinh của dãy

\[
a_r,a_{r+1},a_{r+2},\ldots.
\]

Đặt

\[
T_r(x)=\sum_{n=0}^{\infty}a_{n+r}x^n.
\]

Tách \(r\) hạng đầu của \(A(x)\):

\[
A(x)
=a_0+a_1x+\cdots+a_{r-1}x^{r-1}
+\sum_{m=r}^{\infty}a_mx^m.
\]

Phần đuôi bằng \(x^rT_r(x)\), nên

\[
\boxed{
T_r(x)
=\frac{A(x)-\displaystyle\sum_{j=0}^{r-1}a_jx^j}{x^r}
}.
\]

Khi \(r=0\), tổng hữu hạn rỗng được hiểu là 0, và \(T_0(x)=A(x)\).

### Vì sao không lấy ngay \(A(x)/x^r\)?

Với \(r=1\):

\[
\frac{A(x)}x=a_0x^{-1}+a_1+a_2x+\cdots.
\]

Nếu \(a_0\ne0\), biểu thức chứa số mũ âm nên không còn là chuỗi lũy thừa thông thường. Muốn thu được dãy bắt đầu bằng \(a_1\), phải dùng

\[
\frac{A(x)-a_0}{x}.
\]

Tương tự, trước khi chia cho \(x^r\), phải loại mọi hạng có bậc nhỏ hơn \(r\). Sau khi trừ, tử số có \(r\) hệ số đầu bằng 0, nên chia cho \(x^r\) chỉ dịch các số mũ còn lại về bậc không âm.

Chỉ khi \(a_0=\cdots=a_{r-1}=0\), có thể chia trực tiếp \(A(x)\) cho \(x^r\) mà không phải trừ thêm.

### Ví dụ dịch trái hai vị trí

Với

\[
A(x)=2+3x+5x^2+7x^3+\cdots,
\]

ta có

\[
\frac{A(x)-2-3x}{x^2}=5+7x+a_4x^2+\cdots.
\]

Dịch trái loại hai giá trị đầu khỏi dãy. Vì thông tin này bị bỏ đi, dịch trái không tự khôi phục được toàn bộ dãy ban đầu nếu không lưu các giá trị đã bỏ.

## 4. Đổi chỉ số trong tổng: giữ đúng cả hệ số lẫn cận

Các tổng xuất hiện trong truy hồi thường bắt đầu ở một chỉ số khác 0. Một cách làm an toàn là đổi chỉ số bằng biến mới rồi viết rõ cận mới.

### 4.1. Tổng dịch khớp với cận

Xét

\[
\sum_{n=r}^{\infty}a_{n-r}x^n.
\]

Đặt \(j=n-r\). Khi \(n=r\), \(j=0\); khi \(n\) tăng đến vô hạn, \(j\) cũng vậy. Vì \(x^n=x^{j+r}\):

\[
\sum_{n=r}^{\infty}a_{n-r}x^n
=x^r\sum_{j=0}^{\infty}a_jx^j
=x^rA(x).
\]

### 4.2. Cận bắt đầu lớn hơn độ dịch

Xét tổng

\[
\sum_{n=2}^{\infty}a_{n-1}x^n.
\]

Đặt \(j=n-1\), cận mới là \(j\ge1\), không phải \(j\ge0\):

\[
\sum_{n=2}^{\infty}a_{n-1}x^n
=x\sum_{j=1}^{\infty}a_jx^j
=\boxed{x(A(x)-a_0)}.
\]

Nếu viết \(xA(x)\), ta đã thêm thừa hạng \(a_0x\), trong khi tổng ban đầu bắt đầu từ bậc 2.

### 4.3. Công thức tổng quát cho số hạng trễ

Với \(m\ge r\ge0\):

\[
\boxed{
\sum_{n=m}^{\infty}a_{n-r}x^n
=x^r\left(A(x)-\sum_{j=0}^{m-r-1}a_jx^j\right)
}.
\]

Khi \(m=r\), tổng hữu hạn rỗng bằng 0. Công thức trở lại \(x^rA(x)\).

Ví dụ:

\[
\sum_{n=3}^{\infty}a_{n-1}x^n
=x(A(x)-a_0-a_1x),
\]

\[
\sum_{n=3}^{\infty}a_{n-2}x^n
=x^2(A(x)-a_0).
\]

## 5. Bảng quy tắc thường dùng

Với \(A(x)=\sum_{n\ge0}a_nx^n\):

| Biểu thức | Dạng theo \(A(x)\) |
|---|---|
| \(\sum_{n=0}^{\infty}a_nx^n\) | \(A(x)\) |
| \(\sum_{n=r}^{\infty}a_nx^n\) | \(A(x)-\sum_{j=0}^{r-1}a_jx^j\) |
| \(\sum_{n=r}^{\infty}a_{n-r}x^n\) | \(x^rA(x)\) |
| \(\sum_{n=0}^{\infty}a_{n+r}x^n\) | \((A(x)-\sum_{j=0}^{r-1}a_jx^j)/x^r\) |
| \(\sum_{n=1}^{\infty}a_{n-1}x^n\) | \(xA(x)\) |
| \(\sum_{n=2}^{\infty}a_{n-1}x^n\) | \(x(A(x)-a_0)\) |
| \(\sum_{n=2}^{\infty}a_{n-2}x^n\) | \(x^2A(x)\) |

Các dòng gần giống nhau nhưng khác cận bắt đầu. Điều cần nhớ là phép đổi chỉ số, thay vì chỉ ghi nhớ hình dạng \(a_{n-r}\).

## 6. Ứng dụng vào truy hồi Fibonacci

Cho

\[
f_0=0,\qquad f_1=1,\qquad
f_n=f_{n-1}+f_{n-2}\quad(n\ge2).
\]

Đặt \(F(x)=\sum_{n\ge0}f_nx^n\). Nhân truy hồi với \(x^n\) rồi cộng từ \(n=2\):

\[
\sum_{n=2}^{\infty}f_nx^n
=\sum_{n=2}^{\infty}f_{n-1}x^n
+\sum_{n=2}^{\infty}f_{n-2}x^n.
\]

Chuyển từng tổng, giữ nguyên cận:

\[
F(x)-f_0-f_1x
=x(F(x)-f_0)+x^2F(x).
\]

Thay điều kiện đầu:

\[
F(x)-x=xF(x)+x^2F(x).
\]

Do đó:

\[
\boxed{F(x)=\frac{x}{1-x-x^2}}.
\]

Mẫu số có hệ số tự do bằng 1, nên có nghịch đảo trong chuỗi lũy thừa hình thức. Không cần chọn giá trị số cho \(x\) để thực hiện biến đổi này.

Tử số \(x\) không phải chi tiết có thể bỏ qua: nó ghi lại điều kiện đầu \(f_0=0,f_1=1\). Khai triển cho

\[
F(x)=x+x^2+2x^3+3x^4+5x^5+\cdots.
\]

Nếu đổi điều kiện đầu, dù giữ nguyên truy hồi, tử số cũng có thể đổi.

### Cùng truy hồi, điều kiện đầu khác

Giả sử \(a_0=1,a_1=2\), vẫn có \(a_n=a_{n-1}+a_{n-2}\) khi \(n\ge2\). Khi đó:

\[
A(x)-1-2x=x(A(x)-1)+x^2A(x),
\]

nên

\[
\boxed{A(x)=\frac{1+x}{1-x-x^2}}.
\]

Tử số khác tạo ra dãy \(1,2,3,5,8,\ldots\). Đây là lý do cần đưa chính xác các hạng đầu đã bị bỏ khi lấy tổng.

## 7. Công thức cho truy hồi tuyến tính bậc hai

Xét

\[
a_n=c_1a_{n-1}+c_2a_{n-2},\qquad n\ge2,
\]

với \(a_0,a_1\) đã cho. Áp dụng các quy tắc dịch:

\[
A(x)-a_0-a_1x
=c_1x(A(x)-a_0)+c_2x^2A(x).
\]

Thu gọn:

\[
\boxed{
A(x)=\frac{a_0+(a_1-c_1a_0)x}{1-c_1x-c_2x^2}
}.
\]

Các hệ số truy hồi tạo mẫu số; điều kiện đầu tạo tử số. Công thức này được suy ra từ việc đổi chỉ số và trừ các hạng đầu, không phải từ một phép dịch hình thức bỏ qua cận tổng.

Nếu truy hồi có thêm một vế phụ thuộc \(n\), cần cộng hàm sinh của vế đó từ đúng chỉ số bắt đầu. Nếu truy hồi chỉ đúng từ một chỉ số lớn hơn 2, phải trừ thêm các hạng đầu tương ứng.

## 8. Ý nghĩa tổ hợp: thêm một phần kích thước cố định

Giả sử \(a_n\) đếm một loại đối tượng kích thước \(n\), và mỗi đối tượng mới được tạo bằng cách gắn thêm một thành phần cố định có kích thước \(r\).

Nếu thao tác gắn và tháo phần cố định là duy nhất, số đối tượng mới kích thước \(n\) là \(a_{n-r}\) khi \(n\ge r\), và bằng 0 khi \(n<r\). Hàm sinh mới là

\[
B(x)=x^rA(x).
\]

Ví dụ, nếu mỗi bản ghi có một phần tiêu đề cố định dài \(r\) đơn vị và phần tải có hàm sinh \(A(x)\), thì hàm sinh theo tổng độ dài là \(x^rA(x)\), với giả định phần tiêu đề có đúng một lựa chọn và phân tách được duy nhất.

Nếu có \(c\) lựa chọn tiêu đề khác nhau, mỗi lựa chọn đều dài \(r\) và mọi cách ghép đều hợp lệ, thừa số tương ứng là \(cx^r\).

### Mã hóa một cận dưới

Một biến nguyên \(u\ge r\) có các giá trị được mã hóa bởi

\[
x^r+x^{r+1}+x^{r+2}+\cdots
=\frac{x^r}{1-x}.
\]

Thừa số \(x^r\) ghi nhận phần tối thiểu phải có; \(1/(1-x)\) ghi nhận phần tăng thêm không âm.

Đây là cùng một thao tác với phép đặt \(u=r+v\), \(v\ge0\) trong bài toán nghiệm nguyên.

## 9. Ví dụ phân bổ với mức tối thiểu

Đếm các bộ nguyên thỏa mãn

\[
u+v+w=n,
\qquad u\ge2,\quad v\ge1,\quad w\ge0.
\]

Hàm sinh của từng biến lần lượt là

\[
\frac{x^2}{1-x},\qquad
\frac{x}{1-x},\qquad
\frac1{1-x}.
\]

Mỗi bộ giá trị xác định duy nhất một cách chọn hạng từ mỗi thừa số, nên hàm sinh đếm tổng là

\[
G(x)=\frac{x^3}{(1-x)^3}.
\]

Hệ số của \(x^m\) trong \(1/(1-x)^3\) là số nghiệm không âm của tổng ba biến bằng \(m\), bằng \(\binom{m+2}{2}\). Vì thế, quy tắc dịch cho:

\[
[x^n]G(x)=
\begin{cases}
0,&n<3,\\
\binom{n-1}{2},&n\ge3.
\end{cases}
\]

Ví dụ, khi \(n=6\), có \(\binom52=10\) bộ. Có thể kiểm tra bằng cách đặt \(u'=u-2\), \(v'=v-1\), được \(u'+v'+w=3\), với ba biến không âm.

Nhân với \(x^3\) đã dịch toàn bộ số đếm của bài toán không có mức tối thiểu sang tổng lớn hơn 3 đơn vị.

## 10. Phân biệt dịch chỉ số với các phép biến đổi khác

### 10.1. Nhân với một số khác nhân với một lũy thừa

\[
2A(x)=2a_0+2a_1x+2a_2x^2+\cdots
\]

nhân mọi hệ số với 2, còn

\[
x^2A(x)=a_0x^2+a_1x^3+\cdots
\]

giữ nguyên hệ số và dịch bậc.

### 10.2. Nhân với \(x^r\) khác thay \(x\) bằng \(x^r\)

Với \(r\ge1\):

\[
A(x^r)=a_0+a_1x^r+a_2x^{2r}+\cdots.
\]

Phép thế này nhân các chỉ số với \(r\), tạo các khoảng trống giữa các hệ số. Nó không thêm cùng một lượng \(r\) vào mỗi chỉ số.

Ví dụ:

\[
x^2A(x)=2x^2+3x^3+5x^4+\cdots,
\]

\[
A(x^2)=2+3x^2+5x^4+\cdots.
\]

### 10.3. Thêm số 0 ở đầu khác xóa các giá trị đầu

Dịch phải rồi dịch trái cùng một số vị trí khôi phục được dãy vì chỉ bỏ các số 0 vừa thêm. Ngược lại, dịch trái rồi dịch phải chỉ khôi phục phần đuôi, kèm các số 0 thay cho những giá trị đầu đã mất.

Với \(P_r(x)=\sum_{j=0}^{r-1}a_jx^j\), ta có

\[
x^r\frac{A(x)-P_r(x)}{x^r}=A(x)-P_r(x).
\]

Vế phải chỉ bằng \(A(x)\) nếu các hệ số đầu đã bằng 0.

## 11. Dịch một đoạn hệ số đã biết trong Java

Khi biểu diễn hàm sinh bằng mảng, ô thứ \(n\) lưu hệ số của \(x^n\). Phép dịch chỉ số trở thành thao tác thêm số 0 hoặc lấy phần đuôi của mảng.

Đoạn mã sau nhận một đoạn hệ số không rỗng đã biết, từ \(a_0\) đến \(a_N\). Các phần tử của mảng phải là những `BigInteger` hợp lệ.

```java
import java.math.BigInteger;
import java.util.Arrays;

public class GeneratingFunctionShift {
    public static BigInteger[] shiftRight(BigInteger[] source, int offset) {
        if (source.length == 0 || offset < 0) {
            throw new IllegalArgumentException("Nonempty source and offset >= 0 required");
        }

        int length = Math.addExact(source.length, offset);
        BigInteger[] result = new BigInteger[length];
        Arrays.fill(result, BigInteger.ZERO);
        System.arraycopy(source, 0, result, offset, source.length);
        return result;
    }

    public static BigInteger[] leftTail(BigInteger[] source, int offset) {
        if (offset < 0 || offset >= source.length) {
            throw new IllegalArgumentException("Require 0 <= offset < source.length");
        }
        return Arrays.copyOfRange(source, offset, source.length);
    }

    public static void main(String[] args) {
        BigInteger[] a = {
            BigInteger.valueOf(2), BigInteger.valueOf(3),
            BigInteger.valueOf(5), BigInteger.valueOf(7)
        };

        System.out.println(Arrays.toString(shiftRight(a, 2)));
        // [0, 0, 2, 3, 5, 7]

        System.out.println(Arrays.toString(leftTail(a, 2)));
        // [5, 7]
    }
}
```

`leftTail` chỉ trả về các hệ số đã biết sau khi bỏ phần đầu. Nếu mảng là một đoạn đầu của chuỗi vô hạn, hàm không tự suy ra những hệ số nằm ngoài đoạn đầu vào.

Với mảng đầu vào dài \(L\), dịch phải \(r\) vị trí cần mảng dài \(L+r\); lấy đuôi sau \(r\) vị trí trả về mảng dài \(L-r\). Đây là thao tác trên vị trí, không thực hiện nhân các giá trị hệ số.

## 12. Quy trình kiểm tra một phép dịch

1. Viết rõ hệ số tổng quát cần tạo: \(a_{n-r}\), \(a_{n+r}\) hay \(a_n\).
2. Ghi cận bắt đầu của tổng trước khi đổi biến.
3. Đặt chỉ số mới và tính cận mới tại chỉ số đầu tiên.
4. Đổi cả số mũ của \(x\) theo chỉ số mới.
5. Chỉ thay tổng bằng \(A(x)\) sau khi đã bổ sung hoặc loại đúng các hạng đầu.
6. Kiểm tra ít nhất hệ số bậc thấp nhất và một hệ số tiếp theo.

Các lỗi thường gặp là nhầm chiều dịch, quên số 0 ở đầu, chia cho \(x^r\) trước khi trừ các hạng đầu, dùng sai cận mới hoặc coi \(A(x^r)\) là \(x^rA(x)\).

Trong bài toán truy hồi, các hạng hiệu chỉnh từ điều kiện đầu thường quyết định tử số của hàm sinh. Bỏ chúng đi có thể tạo ra một hàm vẫn có vẻ hợp lý về dạng đại số nhưng biểu diễn một dãy khác.

## 13. Bài tập tự luyện có lời giải

### Bài 1. Đọc hệ số sau dịch phải

Cho \(A(x)=4+6x+9x^2+\cdots\). Tìm ba hệ số đầu của \(x^3A(x)\), và tìm hệ số của \(x^5\).

**Lời giải:** các hệ số của \(x^0,x^1,x^2\) đều bằng 0. Hệ số của \(x^5\) bằng \(a_{5-3}=a_2=9\).

### Bài 2. Dịch trái một vị trí

Viết hàm sinh của dãy \(a_1,a_2,a_3,\ldots\) theo \(A(x)\).

**Lời giải:**

\[
\sum_{n=0}^{\infty}a_{n+1}x^n=\frac{A(x)-a_0}{x}.
\]

### Bài 3. Tổng có cận lệch

Đưa \(\sum_{n=3}^{\infty}a_{n-1}x^n\) về dạng dùng \(A(x)\).

**Lời giải:** đặt \(j=n-1\), cận mới là 2. Kết quả:

\[
x(A(x)-a_0-a_1x).
\]

### Bài 4. Dãy số tự nhiên được dịch

Biết \(a_n=n+1\) có hàm sinh \(A(x)=1/(1-x)^2\). Tìm hàm sinh của \(a_{n+2}=n+3\).

**Lời giải:** theo quy tắc dịch trái:

\[
\frac{A(x)-1-2x}{x^2}
=\frac{3-2x}{(1-x)^2}.
\]

Cũng có thể dùng \(n+3=(n+1)+2\), cho hàm sinh \(1/(1-x)^2+2/(1-x)\), là cùng một biểu thức.

### Bài 5. Tử số từ điều kiện đầu

Cho \(a_0=2,a_1=5\) và \(a_n=3a_{n-1}+a_{n-2}\) với \(n\ge2\). Tìm hàm sinh.

**Lời giải:**

\[
A(x)=\frac{a_0+(a_1-3a_0)x}{1-3x-x^2}
=\frac{2-x}{1-3x-x^2}.
\]

Hệ số bậc 2 của dãy phải là \(3\cdot5+2=17\), phù hợp với phương trình \((1-3x-x^2)A(x)=2-x\).

### Bài 6. Tổng với mức tối thiểu

Với \(H(x)=x^4/(1-x)\), hệ số của \(x^2\) và \(x^6\) bằng bao nhiêu?

**Lời giải:** \(1/(1-x)\) có mọi hệ số không âm bằng 1. Dịch phải 4 vị trí làm hệ số bậc 2 bằng 0, còn hệ số bậc 6 bằng 1.

Quy tắc cốt lõi là số mũ biểu diễn vị trí của hệ số: nhân với \(x^r\) chuyển mọi vị trí sang phải, còn dịch trái yêu cầu bỏ đúng phần đầu rồi mới chia. Việc đổi chỉ số cẩn thận biến các quy tắc này thành công cụ đáng tin cậy khi lập phương trình hàm sinh.
