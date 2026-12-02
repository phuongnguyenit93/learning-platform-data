# Tích hữu hạn, giai thừa và hệ số tổ hợp

Khi một quá trình có nhiều bước lựa chọn liên tiếp, số khả năng thường là một tích. Chọn phần tử đầu tiên trong \(n\) phần tử, rồi chọn phần tử tiếp theo trong \(n-1\) phần tử còn lại, tạo ra các thừa số \(n(n-1)\cdots\). Nếu thứ tự các phần tử được chọn không còn quan trọng, ta cần loại số lần đếm lặp; từ đó xuất hiện hệ số tổ hợp.

**Tích hữu hạn**, **giai thừa** và **hệ số tổ hợp** liên kết cách viết đại số với quy tắc đếm. Chúng còn giúp phân tích số trường hợp một thuật toán phải xét, hiểu kích thước không gian tìm kiếm và chọn cách tính chính xác khi các giá trị tăng rất nhanh.

## 1. Ký hiệu tích hữu hạn

Với dãy \(a_k\), ký hiệu:

\[
\prod_{k=m}^{n}a_k
=a_m a_{m+1}\cdots a_n,
\qquad m\leq n.
\]

Chữ \(\prod\) là ký hiệu nhân các thừa số theo miền chỉ số, tương tự \(\sum\) dùng cho phép cộng.

Ví dụ:

\[
\prod_{k=2}^{5}k=2\cdot3\cdot4\cdot5=120.
\]

Có \(n-m+1\) thừa số, không phải \(n-m\).

### 1.1. Tích rỗng bằng \(1\)

Một tích không có thừa số được quy ước bằng \(1\). Đây là phần tử trung hòa của phép nhân, giống như tổng rỗng bằng \(0\).

Quy ước này giữ các công thức ghép tích nhất quán. Nếu một khối không có thừa số, nhân thêm khối đó không được làm thay đổi kết quả.

Trong một bài toán đếm, thực hiện không bước lựa chọn nào vẫn tạo đúng một kết quả rỗng, chứ không phải không có kết quả nào.

### 1.2. Biến chỉ số chỉ là tên cục bộ

Ta có:

\[
\prod_{k=1}^{n}a_k=\prod_{j=1}^{n}a_j.
\]

Đổi tên chỉ số không đổi thừa số. Nhưng nếu đổi cận hoặc biểu thức theo chỉ số thì cần kiểm tra lại các giá trị thực sự được nhân.

## 2. Những quy tắc biến đổi tích

Trong phần này, các thừa số là số và phép nhân giao hoán.

### 2.1. Tách và ghép miền chỉ số

Nếu \(m\leq p<n\):

\[
\prod_{k=m}^{n}a_k
=\left(\prod_{k=m}^{p}a_k\right)
\left(\prod_{k=p+1}^{n}a_k\right).
\]

Điểm \(p\) thuộc khối đầu; khối sau bắt đầu ở \(p+1\), để không thiếu hoặc lặp thừa số.

### 2.2. Tích của các tích và thương

Ta có:

\[
\prod_{k=m}^{n}(a_kb_k)
=\left(\prod_{k=m}^{n}a_k\right)
\left(\prod_{k=m}^{n}b_k\right).
\]

Nếu mọi \(b_k\ne0\), thì:

\[
\prod_{k=m}^{n}\frac{a_k}{b_k}
=\frac{\prod_{k=m}^{n}a_k}{\prod_{k=m}^{n}b_k}.
\]

Nếu một hằng số \(c\) được lặp trong \(N\) thừa số:

\[
\prod_{k=1}^{N}(ca_k)=c^N\prod_{k=1}^{N}a_k.
\]

Hệ số được đưa ra ngoài thành \(c^N\), không chỉ thành \(c\).

### 2.3. Nhân các lũy thừa cùng cơ số

Ví dụ:

\[
\prod_{k=1}^{n}2^k
=2^{1+2+\cdots+n}
=2^{n(n+1)/2}.
\]

Khi nhân, các số mũ được cộng. Điều này khác tổng \(\sum_{k=1}^{n}2^k\), vốn là tổng cấp số nhân.

### 2.4. Không tách tổng thành hai tích

Nói chung:

\[
\prod_k(a_k+b_k)
\ne\prod_k a_k+\prod_k b_k.
\]

Ví dụ:

\[
(1+3)(2+4)=24,
\]

trong khi \(1\cdot2+3\cdot4=14\). Khai triển một tích các tổng tạo các hạng chọn thừa số từ từng ngoặc; không chỉ tạo hai hạng ngoài cùng.

## 3. Tích có các thừa số triệt tiêu

Xét:

\[
\prod_{k=1}^{n}\frac{k}{k+1}
=\frac12\cdot\frac23\cdot\frac34\cdots\frac n{n+1}.
\]

Các thừa số ở giữa tử và mẫu khử nhau, nên:

\[
\boxed{\prod_{k=1}^{n}\frac{k}{k+1}=\frac1{n+1}.}
\]

Đây là dạng tích rút gọn, tương tự tổng telescoping nhưng dùng triệt tiêu các thừa số khác \(0\).

Tổng quát, nếu mọi giá trị cần dùng khác \(0\):

\[
\prod_{k=m}^{n}\frac{F(k+1)}{F(k)}
=\frac{F(n+1)}{F(m)}.
\]

Điều kiện khác \(0\) là cần thiết để các phép chia và khử có nghĩa.

## 4. Giai thừa

Với số nguyên \(n\geq1\), định nghĩa:

\[
\boxed{n!=\prod_{k=1}^{n}k=1\cdot2\cdots n.}
\]

Đồng thời quy ước:

\[
\boxed{0!=1.}
\]

Đó là tích rỗng. Các giá trị đầu:

| \(n\) | \(n!\) |
|---:|---:|
| 0 | 1 |
| 1 | 1 |
| 2 | 2 |
| 3 | 6 |
| 4 | 24 |
| 5 | 120 |
| 6 | 720 |
| 7 | 5040 |

Giai thừa thỏa truy hồi:

\[
n!=n(n-1)!\quad(n\geq1).
\]

Trong bài, ký hiệu giai thừa chỉ dùng với số nguyên không âm. Không tự thay một số nguyên âm vào định nghĩa này.

### 4.1. Viết một tích liên tiếp bằng giai thừa

Với \(1\leq L\leq R\):

\[
\boxed{\prod_{k=L}^{R}k=\frac{R!}{(L-1)!}.}
\]

Ví dụ:

\[
4\cdot5\cdot6\cdot7\cdot8
=\frac{8!}{3!}=6720.
\]

Mẫu là \((L-1)!\), không phải \(L!\), vì thừa số \(L\) phải được giữ lại.

### 4.2. Tách các thừa số chẵn và lẻ

Ta có:

\[
\prod_{k=1}^{n}(2k)=2^n n!.
\]

Mặt khác:

\[
(2n)!
=\left(\prod_{k=1}^{n}2k\right)
\left(\prod_{k=1}^{n}(2k-1)\right).
\]

Suy ra:

\[
\boxed{
\prod_{k=1}^{n}(2k-1)=\frac{(2n)!}{2^n n!}.
}
\]

Ví dụ \(1\cdot3\cdot5\cdot7=105\), đúng bằng \(8!/(2^4\cdot4!)\).

## 5. Giai thừa trong quy tắc đếm

Có bao nhiêu cách xếp \(n\) phần tử phân biệt thành một hàng?

- Vị trí đầu có \(n\) lựa chọn.
- Vị trí thứ hai còn \(n-1\) lựa chọn.
- Tiếp tục đến vị trí cuối còn một lựa chọn.

Theo quy tắc nhân, số cách là:

\[
n(n-1)\cdots1=n!.
\]

Mỗi cách sắp xếp là một hoán vị. Với \(n=0\), có đúng một hoán vị rỗng, phù hợp \(0!=1\).

### 5.1. Chọn có thứ tự \(k\) phần tử không lặp

Với \(0\leq k\leq n\), số cách chọn một dãy dài \(k\) gồm các phần tử phân biệt từ \(n\) phần tử là:

\[
n(n-1)\cdots(n-k+1)
=\frac{n!}{(n-k)!}.
\]

Có \(k\) thừa số. Đôi khi tích này được gọi là giai thừa giảm.

Ví dụ chọn lần lượt ba người vào ba vị trí khác nhau từ sáu người có:

\[
6\cdot5\cdot4=120
\]

cách. Nếu các vị trí khác nhau, đổi thứ tự người là một kết quả khác.

## 6. Hệ số tổ hợp

Số cách chọn một **tập con có \(k\) phần tử** từ một tập có \(n\) phần tử phân biệt được ký hiệu:

\[
\binom nk.
\]

Với \(0\leq k\leq n\):

\[
\boxed{\binom nk=\frac{n!}{k!(n-k)!}.}
\]

### 6.1. Vì sao phải chia cho \(k!\)?

Tích \(n(n-1)\cdots(n-k+1)\) đếm các cách chọn **có thứ tự**. Nhưng một tập con \(k\) phần tử có đúng \(k!\) cách sắp thứ tự.

Vì vậy, mỗi tập con đã bị đếm \(k!\) lần. Chia cho \(k!\) cho số tập con khác nhau.

Ví dụ từ sáu phần tử, số nhóm ba phần tử là:

\[
\binom63=\frac{6\cdot5\cdot4}{3\cdot2\cdot1}=20.
\]

Con số \(120\) ở phần trước đếm các vai trò có thứ tự; con số \(20\) ở đây đếm các nhóm không có thứ tự.

### 6.2. Các trường hợp biên

Ta có:

\[
\binom n0=1,
\qquad\binom nn=1,
\qquad\binom n1=n.
\]

Chọn không phần tử nào có đúng một kết quả: tập rỗng. Chọn tất cả cũng có đúng một kết quả.

Với \(n\geq0\), thường mở rộng quy ước:

\[
\binom nk=0\quad\text{khi }k<0\text{ hoặc }k>n.
\]

Trong những trường hợp ngoài miền này, dùng quy ước giá trị \(0\), không thay vào công thức giai thừa rồi tạo ra giai thừa của số âm.

## 7. Những đẳng thức tổ hợp quan trọng

### 7.1. Đối xứng

\[
\boxed{\binom nk=\binom n{n-k}.}
\]

Chọn \(k\) phần tử giữ lại tương đương với chọn \(n-k\) phần tử bỏ đi. Đại số cũng cho cùng kết quả vì hai giai thừa ở mẫu đổi chỗ.

Tính chất này giúp giảm số bước tính bằng cách thay \(k\) bằng \(\min(k,n-k)\).

### 7.2. Đồng nhất thức Pascal

Với \(n\geq1\):

\[
\boxed{\binom nk=\binom{n-1}k+\binom{n-1}{k-1}.}
\]

Chọn một phần tử phân biệt của tập \(n\) phần tử. Một tập con \(k\) phần tử hoặc:

- Không chứa phần tử đã chỉ định: chọn \(k\) phần tử từ \(n-1\) phần tử còn lại.
- Có chứa nó: chọn thêm \(k-1\) phần tử từ \(n-1\) phần tử còn lại.

Hai trường hợp rời nhau và bao phủ mọi lựa chọn. Với quy ước ngoài miền bằng \(0\), công thức cũng giữ được các biên \(k=0,n\).

Các hàng đầu của tam giác Pascal là:

```text
n=0:          1
n=1:         1 1
n=2:        1 2 1
n=3:       1 3 3 1
n=4:      1 4 6 4 1
n=5:     1 5 10 10 5 1
```

### 7.3. Tổng theo kích thước tập con

Một tập \(n\) phần tử có \(2^n\) tập con, vì mỗi phần tử có hai lựa chọn: thuộc hoặc không thuộc.

Phân loại các tập con theo kích thước cho:

\[
\boxed{\sum_{k=0}^{n}\binom nk=2^n.}
\]

Ký hiệu tổng và hệ số tổ hợp xuất hiện ở đây vì ta đang cộng số cách chọn thuộc các nhóm rời nhau.

## 8. Vì sao gọi là hệ số tổ hợp trong khai triển?

Xét:

\[
(x+y)^n=\underbrace{(x+y)\cdots(x+y)}_{n\text{ ngoặc}}.
\]

Khi khai triển, mỗi hạng được tạo bằng cách chọn một trong hai thừa số \(x,y\) từ mỗi ngoặc. Muốn tạo \(x^{n-k}y^k\), phải chọn đúng \(k\) ngoặc lấy \(y\).

Có \(\binom nk\) cách chọn các ngoặc đó. Do đó:

\[
\boxed{(x+y)^n
=\sum_{k=0}^{n}\binom nk x^{n-k}y^k.}
\]

Đây là định lý nhị thức, với \(n\) nguyên không âm. Các biến được xét trong phép nhân giao hoán, như số hoặc đa thức thông thường.

Ví dụ:

\[
(x+y)^4=x^4+4x^3y+6x^2y^2+4xy^3+y^4.
\]

Thế \(x=y=1\) thu lại \(\sum_k\binom nk=2^n\). Như vậy một lập luận đếm vị trí chọn giải thích trực tiếp các hệ số của khai triển đại số.

## 9. Tính hệ số tổ hợp mà không tạo ba giai thừa lớn

Từ công thức giai thừa, rút gọn được:

\[
\boxed{
\binom nk=\prod_{i=1}^{k}\frac{n-k+i}{i}.
}
\]

Có thể dùng \(k=\min(k,n-k)\) trước khi tính.

Không nên tính từng thương bằng chia nguyên rồi nhân, vì từng thương có thể không nguyên. Thay vào đó, tích lũy:

\[
R_0=1,
\qquad
R_i=\frac{R_{i-1}(n-k+i)}{i}.
\]

Mỗi \(R_i\) là số nguyên vì:

\[
R_i=\binom{n-k+i}{i}.
\]

Do đó, **nhân trước rồi chia** tạo một phép chia hết tại mỗi bước trong số học chính xác.

### 9.1. Vì sao chia sớm có thể sai?

Để tính \(\binom63\), các giá trị tích lũy là:

\[
1\to4\to10\to20.
\]

Ở bước cuối phải tính:

\[
\frac{10\cdot6}{3}=20.
\]

Nếu chia nguyên \(10/3\) trước, kết quả bị cắt thành \(3\), rồi nhân \(6\) cho \(18\), sai đáp án.

Nhân trước với kiểu số cố định cũng có thể tràn dù thương cuối vừa kiểu. Cách xử lý chính xác cần chọn kiểu số đủ rộng, khử ước có kiểm soát hoặc dùng số nguyên độ dài tùy ý.

## 10. Cài đặt Java với `BigInteger`

```java
import java.math.BigInteger;

public class FactorialAndBinomial {
    static BigInteger factorial(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be nonnegative");
        }
        BigInteger result = BigInteger.ONE;
        for (long factor = 2; factor <= n; factor++) {
            result = result.multiply(BigInteger.valueOf(factor));
        }
        return result;
    }

    static BigInteger binomial(int n, int k) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be nonnegative");
        }
        if (k < 0 || k > n) {
            return BigInteger.ZERO;
        }

        int smaller = Math.min(k, n - k);
        BigInteger result = BigInteger.ONE;
        for (int i = 1; i <= smaller; i++) {
            long factor = (long) n - smaller + i;
            result = result.multiply(BigInteger.valueOf(factor))
                .divide(BigInteger.valueOf(i));
        }
        return result;
    }

    public static void main(String[] args) {
        System.out.println(factorial(0)); // 1
        System.out.println(factorial(5)); // 120
        System.out.println(binomial(6, 3)); // 20
        System.out.println(binomial(52, 5)); // 2598960
        System.out.println(binomial(5, 7)); // 0
    }
}
```

Hàm giai thừa dùng tích rỗng ban đầu bằng \(1\), nên tự xử lý đúng \(0!\) và \(1!\). Hàm tổ hợp áp dụng đối xứng và bất biến tích lũy đã chứng minh, nên mỗi phép chia đều là chia hết.

### 10.1. Đếm phép toán không đồng nhất với thời gian bit

Tính giai thừa theo vòng lặp dùng \(O(n)\) phép nhân. Tính hệ số tổ hợp bằng cách trên dùng \(O(\min(k,n-k))\) bước nhân–chia.

Tuy nhiên, các số trung gian có thể lớn. Phép nhân, chia `BigInteger` không có chi phí hằng số độc lập độ dài toán hạng. Vì vậy các đánh giá trên là số bước số học, chưa là mô tả đầy đủ thời gian theo bit.

### 10.2. Giai thừa tràn kiểu cố định rất sớm

\(12!=479001600\) còn vừa `int` có dấu 32 bit, nhưng \(13!=6227020800\) đã vượt.

\(20!=2432902008176640000\) còn vừa `long` có dấu 64 bit, nhưng \(21!\) đã vượt kiểu này.

Dùng số dấu phẩy động cũng không bảo đảm giữ đúng số nguyên lớn. Khi cần kết quả tổ hợp chính xác, phép chia gần đúng rồi làm tròn không thay thế được một thuật toán số nguyên đã chứng minh.

## 11. Tính bằng Pascal và quy hoạch động

Đồng nhất thức Pascal cung cấp một cách tính chỉ dùng phép cộng. Với \(0\leq k\leq n\), giữ một mảng một chiều:

```text
C[0] = 1
C[1 .. k] = 0

for row from 1 to n:
    for j from min(row, k) down to 1:
        C[j] = C[j] + C[j - 1]

return C[k]
```

Vòng trong phải chạy **giảm dần**. Khi cập nhật \(C[j]\), giá trị \(C[j-1]\) cần thuộc hàng cũ, chưa bị thay bằng hàng mới.

Ví dụ, nếu duyệt tăng dần ở hàng thứ hai, \(C[1]\) vừa thành \(2\) có thể bị dùng để cập nhật \(C[2]\), cho kết quả \(2\) thay vì \(\binom22=1\).

Cách này cần \(O(nk)\) phép cộng và \(O(k)\) ô lưu trữ; có thể giảm \(k\) bằng tính đối xứng trước khi chạy.

### 11.1. Khi tính theo mô-đun

Nếu chỉ cần \(\binom nk\bmod m\), cập nhật Pascal bằng phép cộng rồi giảm mô-đun vẫn đúng với mọi \(m>0\).

Ngược lại, không được lấy ba giai thừa theo mô-đun rồi chia tùy ý. Một mẫu số có thể không có nghịch đảo trong vành số dư, kể cả khi công thức phân số nguyên ban đầu cho kết quả nguyên.

Đồng nhất thức trên số nguyên vẫn đúng, nhưng cách thực hiện phép chia phải hợp lệ trong miền tính toán đã chọn. Quy hoạch động theo Pascal tránh chính yêu cầu chia này.

## 12. Tốc độ tăng và ý nghĩa trong phân tích thuật toán

### 12.1. Giai thừa tạo không gian tìm kiếm lớn

Một thuật toán thử mọi hoán vị của \(n\) phần tử có \(n!\) ứng viên. Việc tính được giá trị \(n!\) bằng một vòng lặp ngắn không có nghĩa có thể liệt kê từng hoán vị trong cùng số bước đó.

Số bit của \(n!\) có bậc \(\Theta(n\log n)\). Có thể thấy bằng hai cận:

\[
n!\leq n^n,
\]

và, với \(n\) đủ lớn, ít nhất \(\lfloor n/2\rfloor\) thừa số cuối không nhỏ hơn \(n/2\):

\[
n!\geq(n/2)^{\lfloor n/2\rfloor}.
\]

Lấy logarit hai phía cho bậc tăng đã nêu. Đây là lý do biểu diễn một giá trị giai thừa lớn cũng cần ngày càng nhiều bộ nhớ.

### 12.2. Các cặp không có thứ tự

Số cặp hai phần tử khác nhau từ \(n\) phần tử là:

\[
\binom n2=\frac{n(n-1)}2.
\]

Một vòng lặp xét mọi cặp \(i<j\) thực hiện đúng số lần này. Vì vậy số cặp có bậc \(\Theta(n^2)\).

Đếm cặp có thứ tự \((i,j)\) với \(i\ne j\) sẽ cho \(n(n-1)\), gấp đôi. Điều kiện về thứ tự là một phần của mô hình đếm.

### 12.3. Liệt kê các tập con kích thước \(k\)

Có \(\binom nk\) tập con cần tạo. Với \(k\) cố định, giá trị này có bậc \(\Theta(n^k)\) khi \(n\) tăng.

Nhưng nếu \(k\) cũng thay đổi theo \(n\), không thể dùng nhận xét đó như một cận đồng đều. Ví dụ \(k=n\) chỉ cho một tập con, còn tổng mọi kích thước có \(2^n\) tập con.

Khi đánh giá thuật toán, cần phân biệt việc **tính số lượng** với việc **xuất ra toàn bộ các đối tượng** được đếm. Chi phí xuất còn phụ thuộc kích thước mỗi đối tượng.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Tích rỗng bằng \(0\) | Bằng \(1\), phần tử trung hòa của phép nhân |
| \(0!=0\) | \(0!=1\), phù hợp tích rỗng và cách đếm kết quả rỗng |
| Đưa một hệ số khỏi \(n\) thừa số chỉ cần nhân một lần | Hệ số trở thành lũy thừa bậc \(n\) |
| Chọn có thứ tự và chọn tập con dùng cùng công thức | Chọn tập con cần chia số cách có thứ tự cho \(k!\) |
| \(\binom nk\) dùng công thức giai thừa cả khi \(k>n\) | Dùng quy ước \(0\), tránh giai thừa số âm |
| Từng thương trong công thức tích đều nguyên | Tích lũy nhân rồi chia mới có bảo đảm nguyên tại mỗi bước |
| Chia trước trong kiểu nguyên chỉ là đổi thứ tự phép tính | Nó có thể làm mất phần lẻ và đổi kết quả |
| Cập nhật Pascal một chiều theo chiều nào cũng được | Phải giảm dần để giữ các giá trị hàng trước |
| Công thức tổ hợp chính xác trên số nguyên nên chia mô-đun cũng tự đúng | Cần mẫu số khả nghịch hoặc một phương pháp khác |
| Tính được \(n!\) nhanh thì liệt kê \(n!\) trường hợp cũng nhanh | Giá trị đếm và số đối tượng cần xuất là hai công việc khác nhau |

## 14. Bài tập tự kiểm tra

### Bài 1. Tích liên tiếp

Viết \(5\cdot6\cdot7\cdot8\) bằng giai thừa và tính giá trị.

**Đáp án:** \(8!/4!=1680\).

### Bài 2. Thừa số chẵn

Rút gọn \(\prod_{k=1}^{n}(2k)\).

**Đáp án:** \(2^n n!\).

### Bài 3. Tích các lũy thừa

Tính \(\prod_{k=1}^{4}2^k\).

**Lời giải:** \(2^{1+2+3+4}=2^{10}=1024\).

### Bài 4. Chọn nhóm

Có bao nhiêu nhóm hai phần tử từ bảy phần tử phân biệt?

**Đáp án:** \(\binom72=7\cdot6/2=21\).

### Bài 5. Vai trò khác nhau

Chọn một người làm trưởng nhóm và một người khác làm thư ký từ bảy người có bao nhiêu cách? Vì sao khác bài trước?

**Đáp án:** \(7\cdot6=42\). Hai vai trò phân biệt nên đổi người giữa hai vai trò tạo kết quả khác.

### Bài 6. Pascal

Dùng đồng nhất thức Pascal tính \(\binom53\) từ hàng thứ tư.

**Đáp án:** \(\binom43+\binom42=4+6=10\).

### Bài 7. Hệ số khai triển

Hệ số của \(x^3y^2\) trong \((x+y)^5\) bằng bao nhiêu?

**Đáp án:** \(\binom52=10\), vì chọn hai trong năm ngoặc để lấy \(y\).

### Bài 8. Trường hợp biên

Tính \(\binom00\), \(\binom50\), \(\binom55\), \(\binom57\).

**Đáp án:** Lần lượt là \(1,1,1,0\).

### Bài 9. Lỗi chia nguyên

Trong bước cuối tính \(\binom63\), tại sao `(10 / 3) * 6` sai còn `(10 * 6) / 3` đúng nếu các phép nhân chưa tràn?

**Đáp án:** Phép chia nguyên đầu làm \(10/3\) thành \(3\), mất phần lẻ. Nhân trước cho \(60\), rồi chia hết cho \(3\), thu \(20\).

## 15. Các mốc cần nắm

Tích hữu hạn gom các phép nhân theo chỉ số, với tích rỗng bằng \(1\). Giai thừa là tích các số nguyên dương liên tiếp và đếm hoán vị. Hệ số tổ hợp đếm lựa chọn không có thứ tự, xuất hiện khi loại số lần sắp thứ tự bị đếm lặp và khi khai triển lũy thừa của một tổng.

Các công thức phải đi cùng điều kiện chỉ số và cách tính chính xác. Trong chương trình, đối xứng, tích lũy nhân–chia và đồng nhất thức Pascal cung cấp những phương pháp khác nhau; lựa chọn còn phụ thuộc số lớn và miền tính toán. Trong phân tích thuật toán, cần giữ rõ sự khác nhau giữa tính một con số đếm với việc duyệt toàn bộ các trường hợp mà nó biểu diễn.