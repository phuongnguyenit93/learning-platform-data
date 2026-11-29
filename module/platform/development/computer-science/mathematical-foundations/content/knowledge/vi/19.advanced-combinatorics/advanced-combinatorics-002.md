# Nhị thức Newton và hệ số nhị thức

Nhị thức Newton mô tả toàn bộ các hệ số khi khai triển một lũy thừa dạng \((a+b)^n\). Mỗi hệ số không xuất hiện ngẫu nhiên: nó đếm số cách chọn những thừa số sẽ đóng góp \(b\) thay vì \(a\).

Trong chương **Tổ hợp nâng cao**, bài này nối phép biến đổi đại số với phép đếm tập con. Qua đó, ta có thể chứng minh các đẳng thức tổ hợp, xác định hệ số mà không cần khai triển toàn bộ đa thức, và xây dựng thuật toán tính chính xác các số tổ hợp lớn.

## 1. Hệ số nhị thức là gì?

Với \(n\) và \(k\) là các số nguyên thỏa \(n\ge0\), \(0\le k\le n\), hệ số nhị thức được định nghĩa bởi:

\[
\boxed{\binom nk=\frac{n!}{k!(n-k)!}}.
\]

Ký hiệu \(\binom nk\) đọc là “n chọn k”. Một số tài liệu dùng \(C(n,k)\) hoặc \(C_n^k\).

Quy ước:

\[
0!=1.
\]

Khi \(n\ge0\) là số nguyên, ta còn thường mở rộng:

\[
\binom nk=0\quad\text{nếu }k<0\text{ hoặc }k>n.
\]

Quy ước bằng 0 phù hợp với việc không thể chọn một tập con có số phần tử âm hoặc lớn hơn tập ban đầu. Nó cũng làm nhiều công thức tổng trở nên gọn hơn.

### 1.1. Ý nghĩa tổ hợp

\(\binom nk\) là số tập con có đúng \(k\) phần tử của một tập gồm \(n\) phần tử phân biệt.

Ví dụ, với tập \(\{A,B,C,D\}\), các tập con hai phần tử là:

\[
\{A,B\},\{A,C\},\{A,D\},\{B,C\},\{B,D\},\{C,D\}.
\]

Do đó:

\[
\binom42=6.
\]

Thứ tự không được tính: \(\{A,B\}\) và \(\{B,A\}\) là cùng một tập con.

### 1.2. Vì sao có công thức giai thừa?

Chọn lần lượt \(k\) phần tử khác nhau từ \(n\) phần tử tạo ra:

\[
n(n-1)\cdots(n-k+1)=\frac{n!}{(n-k)!}
\]

bộ có thứ tự.

Mỗi tập con \(k\) phần tử có đúng \(k!\) thứ tự liệt kê. Chia cho \(k!\) loại số lần lặp đồng đều đó:

\[
\binom nk=
\frac{n(n-1)\cdots(n-k+1)}{k!}.
\]

Với \(k=0\), tích rỗng bằng 1, phù hợp với việc có đúng một tập con rỗng.

Các giá trị biên quan trọng:

\[
\binom n0=\binom nn=1,
\qquad
\binom n1=n\quad(n\ge1).
\]

## 2. Phát biểu nhị thức Newton

Với mọi số nguyên \(n\ge0\):

\[
\boxed{
(a+b)^n=\sum_{k=0}^{n}\binom nk a^{n-k}b^k.
}
\]

Ở đây \(a,b\) có thể là các số thực, số phức, hoặc các biến của một đa thức thông thường. Khi \(n=0\), khai triển là đa thức hằng 1.

Một số trường hợp đầu:

\[
(a+b)^0=1,
\]

\[
(a+b)^1=a+b,
\]

\[
(a+b)^2=a^2+2ab+b^2,
\]

\[
(a+b)^3=a^3+3a^2b+3ab^2+b^3,
\]

\[
(a+b)^4=a^4+4a^3b+6a^2b^2+4ab^3+b^4.
\]

Hạng ứng với chỉ số \(k\) là:

\[
T_k=\binom nk a^{n-k}b^k.
\]

Trong nhiều cách đánh số thông thường, \(T_k\) là **hạng thứ \(k+1\)** vì chỉ số tổng bắt đầu từ 0. Phải phân biệt chỉ số \(k\) với số thứ tự hạng để tránh lệch một đơn vị.

Trong mỗi hạng:

- Số mũ của \(a\) là \(n-k\).
- Số mũ của \(b\) là \(k\).
- Tổng hai số mũ luôn bằng \(n\).
- Hệ số là \(\binom nk\).

## 3. Chứng minh bằng cách đếm lựa chọn

Viết:

\[
(a+b)^n=
\underbrace{(a+b)(a+b)\cdots(a+b)}_{n\text{ thừa số}}.
\]

Khi nhân phân phối, từ mỗi thừa số ta chọn đúng một trong hai hạng \(a\) hoặc \(b\).

Muốn tạo ra đơn thức \(a^{n-k}b^k\), phải chọn \(b\) ở đúng \(k\) trong \(n\) thừa số, và chọn \(a\) ở các thừa số còn lại.

Có đúng:

\[
\binom nk
\]

cách chọn các vị trí đóng góp \(b\). Mỗi cách cho cùng đơn thức \(a^{n-k}b^k\), nên hệ số của đơn thức đó là \(\binom nk\).

Cộng theo \(k=0,1,\ldots,n\) thu được khai triển Newton.

### Ví dụ với n = 3

Các lựa chọn tạo ra \(a^2b\) là:

\[
(a,a,b),\qquad(a,b,a),\qquad(b,a,a).
\]

Có 3 cách, nên hệ số của \(a^2b\) trong \((a+b)^3\) bằng:

\[
\binom31=3.
\]

Chứng minh này giải thích đồng thời công thức đại số và tính nguyên không âm của các hệ số nhị thức.

## 4. Tam giác Pascal và hệ thức truy hồi

### 4.1. Hệ thức Pascal

Với \(n\ge1\), \(1\le k\le n-1\):

\[
\boxed{\binom nk=\binom{n-1}{k-1}+\binom{n-1}{k}.}
\]

Để chứng minh, chọn một phần tử đặc biệt \(x\) trong tập \(n\) phần tử. Mọi tập con \(k\) phần tử thuộc đúng một trong hai loại:

1. Có chứa \(x\): chọn thêm \(k-1\) phần tử từ \(n-1\) phần tử còn lại.
2. Không chứa \(x\): chọn đủ \(k\) phần tử từ \(n-1\) phần tử còn lại.

Hai loại không giao nhau và bao phủ mọi tập con cần đếm. Vì vậy, cộng hai số lượng cho hệ thức trên.

Với quy ước hệ số ngoài miền bằng 0, hệ thức còn đúng cho \(k=0\) và \(k=n\).

### 4.2. Các hàng của tam giác Pascal

| \(n\) | Các hệ số \(\binom n0,\binom n1,\ldots,\binom nn\) |
|---:|---|
| 0 | 1 |
| 1 | 1, 1 |
| 2 | 1, 2, 1 |
| 3 | 1, 3, 3, 1 |
| 4 | 1, 4, 6, 4, 1 |
| 5 | 1, 5, 10, 10, 5, 1 |
| 6 | 1, 6, 15, 20, 15, 6, 1 |

Mỗi số bên trong bằng tổng hai số nằm phía trên nó; hai đầu hàng đều bằng 1.

Hàng \(n\) chính là danh sách hệ số của khai triển \((a+b)^n\).

### 4.3. Chứng minh Newton bằng quy nạp

Khai triển đúng với \(n=0\). Giả sử khai triển đúng ở \(n\), nhân hai vế với \(a+b\):

\[
(a+b)^{n+1}
=
\left(\sum_{k=0}^{n}\binom nk a^{n-k}b^k\right)(a+b).
\]

Sau khi nhân phân phối, hệ số của \(a^{n+1-k}b^k\) nhận đóng góp từ:

- Hạng \(a^{n-k}b^k\) nhân với \(a\): hệ số \(\binom nk\).
- Hạng \(a^{n-(k-1)}b^{k-1}\) nhân với \(b\): hệ số \(\binom n{k-1}\).

Tổng là:

\[
\binom nk+\binom n{k-1}=\binom{n+1}{k}.
\]

Các hạng biên cũng khớp, nên khai triển đúng ở \(n+1\).

Cách chứng minh này cho thấy quan hệ giữa quy nạp, truy hồi và cấu trúc của một khai triển đại số.

## 5. Tính đối xứng và vị trí hệ số lớn nhất

### 5.1. Đối xứng

Với \(0\le k\le n\):

\[
\boxed{\binom nk=\binom n{n-k}.}
\]

Chọn \(k\) phần tử được lấy tương đương với chọn \(n-k\) phần tử bị bỏ lại. Phép lấy phần bù tạo một song ánh giữa hai loại tập con.

Ví dụ:

\[
\binom83=\binom85=56.
\]

Đây là lý do mỗi hàng Pascal đối xứng qua giữa hàng.

### 5.2. So sánh hai hệ số kề nhau

Với \(0\le k<n\):

\[
\frac{\binom n{k+1}}{\binom nk}
=\frac{n-k}{k+1}.
\]

Do đó:

- Nếu \(n-k>k+1\), hệ số tiếp theo lớn hơn.
- Nếu \(n-k=k+1\), hai hệ số bằng nhau.
- Nếu \(n-k<k+1\), hệ số tiếp theo nhỏ hơn.

Vì vậy, hàng Pascal tăng về phía giữa rồi giảm:

- Nếu \(n\) chẵn, có một hệ số lớn nhất tại \(k=n/2\).
- Nếu \(n\) lẻ, có hai hệ số lớn nhất bằng nhau tại \(k=(n-1)/2\) và \(k=(n+1)/2\).

Tính chất này hữu ích khi ước lượng quy mô không gian các tập con có kích thước cố định.

## 6. Khai triển và tìm hệ số

### 6.1. Khai triển một nhị thức có hệ số số học

Khai triển \((2x-3)^4\). Đặt \(a=2x\), \(b=-3\):

\[
(2x-3)^4
=\sum_{k=0}^{4}\binom4k(2x)^{4-k}(-3)^k.
\]

Tính từng hạng:

\[
(2x-3)^4
=16x^4-96x^3+216x^2-216x+81.
\]

Dấu âm đã nằm trong \(b=-3\), nên \((-3)^k\) làm các dấu luân phiên.

Một cách kiểm tra nhanh là thay \(x=0\): hai vế đều bằng 81. Kiểm tra này có thể phát hiện một số lỗi tính toán, nhưng chưa thay thế chứng minh hay khai triển đầy đủ.

### 6.2. Tìm một hệ số mà không khai triển tất cả

Tìm hệ số của \(x^3\) trong \((2+x)^7\).

Hạng tổng quát là:

\[
\binom7k2^{7-k}x^k.
\]

Muốn có \(x^3\), chọn \(k=3\). Hệ số cần tìm:

\[
\binom732^4=35\cdot16=560.
\]

### 6.3. Khi số mũ của x không trùng với chỉ số k

Tìm hệ số của \(x^5\) trong \((x^2+3x)^4\).

Hạng tổng quát:

\[
\binom4k(x^2)^{4-k}(3x)^k
=\binom4k3^kx^{8-k}.
\]

Giải điều kiện số mũ:

\[
8-k=5\quad\Longrightarrow\quad k=3.
\]

Vì \(3\) nằm trong miền \(0\le k\le4\), hệ số là:

\[
\binom433^3=4\cdot27=108.
\]

Nếu hỏi hệ số của \(x^3\), phương trình \(8-k=3\) cho \(k=5\), nằm ngoài miền khai triển. Hệ số đó bằng 0.

Quy trình chung là viết hạng tổng quát, gom số mũ, giải phương trình cho \(k\), kiểm tra miền, rồi mới thay vào hệ số.

## 7. Những đẳng thức quan trọng

### 7.1. Tổng một hàng Pascal

Đặt \(a=b=1\) trong nhị thức Newton:

\[
\boxed{\sum_{k=0}^{n}\binom nk=2^n.}
\]

Ý nghĩa tổ hợp: một tập \(n\) phần tử có \(2^n\) tập con. Phân loại theo kích thước \(k\) cho đúng tổng trên.

Từ góc nhìn thuật toán, việc liệt kê mọi tập con tạo \(2^n\) kết quả, dù tổng số lớp kích thước chỉ là \(n+1\).

### 7.2. Tổng luân phiên

Với \(n\ge1\), đặt \(a=1,b=-1\):

\[
\boxed{\sum_{k=0}^{n}(-1)^k\binom nk=0.}
\]

Tách theo \(k\) chẵn và lẻ:

\[
\sum_{k\text{ chẵn}}\binom nk
=
\sum_{k\text{ lẻ}}\binom nk
=2^{n-1}.
\]

Vậy một tập không rỗng có cùng số tập con kích thước chẵn và kích thước lẻ.

Có thể chứng minh bằng song ánh: cố định một phần tử \(x\), rồi đổi trạng thái có hoặc không có \(x\) trong mỗi tập con. Phép đổi đó ghép một tập con kích thước chẵn với một tập con kích thước lẻ.

Điều kiện \(n\ge1\) là cần thiết. Với \(n=0\), chỉ có tập rỗng, nên tổng luân phiên bằng 1.

### 7.3. Tổng có trọng số k

Với \(n\ge1\):

\[
\boxed{\sum_{k=0}^{n}k\binom nk=n2^{n-1}.}
\]

Đếm các cặp \((S,x)\), trong đó \(S\) là tập con của một tập \(n\) phần tử và \(x\in S\):

- Chọn kích thước \(k\), chọn \(S\), rồi chọn \(x\) trong \(S\): tổng \(\sum_k k\binom nk\).
- Chọn \(x\) trước: \(n\) cách. Mỗi phần tử còn lại tùy ý thuộc hoặc không thuộc \(S\): \(2^{n-1}\) cách.

Hai cách đếm cùng một tập các cặp cho đẳng thức.

### 7.4. Đồng nhất thức Vandermonde

Với \(r,s,m\) là số nguyên không âm:

\[
\boxed{
\sum_{k=0}^{m}\binom rk\binom s{m-k}
=\binom{r+s}{m}.
}
\]

Nếu \(m>r+s\), hai vế đều bằng 0 theo quy ước ngoài miền.

Giả sử có hai tập rời nhau, lần lượt gồm \(r\) và \(s\) phần tử. Chọn \(m\) phần tử từ hợp của chúng:

- Chọn trực tiếp: \(\binom{r+s}{m}\) cách.
- Nếu lấy \(k\) phần tử từ tập thứ nhất, phải lấy \(m-k\) phần tử từ tập thứ hai: \(\binom rk\binom s{m-k}\) cách.

Cộng theo mọi \(k\) cho công thức.

Từ phía đại số, đây cũng là kết quả so hệ số của \(x^m\) trong:

\[
(1+x)^r(1+x)^s=(1+x)^{r+s}.
\]

Một hệ quả, với \(n\ge0\), là:

\[
\boxed{\sum_{k=0}^{n}\binom nk^2=\binom{2n}{n}.}
\]

Ta dùng Vandermonde với \(r=s=m=n\), rồi áp dụng \(\binom n{n-k}=\binom nk\).

## 8. Ứng dụng trong khoa học máy tính

### 8.1. Đếm cấu hình có đúng k vị trí được chọn

Một mặt nạ bit dài \(n\) có đúng \(k\) bit 1 được xác định bởi việc chọn \(k\) vị trí trong \(n\) vị trí. Vì vậy có:

\[
\binom nk
\]

mặt nạ như thế.

Ví dụ, trong 10 tính năng độc lập, số cấu hình bật đúng 3 tính năng là:

\[
\binom{10}{3}=120.
\]

Nếu cho phép bật số lượng tùy ý, tổng là \(2^{10}=1024\).

Sự khác biệt này quan trọng khi đánh giá số kết quả mà thuật toán sinh tổ hợp cần xuất ra.

### 8.2. Đường đi trên lưới

Một đường đi gồm đúng \(r\) bước sang phải và \(u\) bước lên trên có tổng \(r+u\) bước.

Chọn \(r\) vị trí dành cho bước sang phải xác định toàn bộ đường đi:

\[
\text{số đường đi}=\binom{r+u}{r}=\binom{r+u}{u}.
\]

Công thức giả định không có vật cản và mỗi đường đi chỉ sử dụng hai loại bước đã nêu. Khi có vật cản, cần thêm điều kiện hoặc dùng quy hoạch động.

### 8.3. Mối liên hệ với phân bố nhị thức

Giả sử có \(n\) phép thử độc lập, mỗi phép thử thành công với cùng xác suất \(p\), với \(0<p<1\).

Một mẫu cụ thể có đúng \(k\) thành công và \(n-k\) thất bại có xác suất:

\[
p^k(1-p)^{n-k}.
\]

Có \(\binom nk\) cách chọn vị trí của các lần thành công, nên:

\[
P(X=k)=\binom nk p^k(1-p)^{n-k}.
\]

Nhị thức Newton giải thích tổng các xác suất bằng 1:

\[
\sum_{k=0}^{n}\binom nk p^k(1-p)^{n-k}
=(p+(1-p))^n=1.
\]

Ví dụ, với 5 phép thử độc lập có \(p=0{,}3\), xác suất đúng 2 thành công là:

\[
\binom52(0{,}3)^2(0{,}7)^3=0{,}3087.
\]

Nếu các phép thử phụ thuộc nhau hoặc có xác suất thành công khác nhau, không được tự động dùng công thức này. Hệ số nhị thức vẫn đếm cách chọn vị trí, nhưng xác suất của các mẫu có thể không còn bằng nhau hoặc không còn là tích trên.

## 9. Tính hệ số nhị thức trong chương trình

### 9.1. Vì sao không nên mặc định tính ba giai thừa?

Công thức:

\[
\binom nk=\frac{n!}{k!(n-k)!}
\]

đúng về toán học, nhưng cách tính trực tiếp bằng kiểu số nguyên hữu hạn có thể tràn ở các giai thừa trung gian, ngay cả khi kết quả cuối còn biểu diễn được.

Dùng số thực rồi làm tròn cũng có thể mất tính chính xác khi kết quả lớn. Nếu yêu cầu số đếm nguyên chính xác, cần chọn biểu diễn và thứ tự tính phù hợp.

### 9.2. Công thức nhân dần

Nhờ tính đối xứng, đặt:

\[
r=\min(k,n-k).
\]

Khi đó:

\[
\binom nk=
\prod_{i=1}^{r}\frac{n-r+i}{i}.
\]

Ta cập nhật:

\[
R_0=1,
\qquad
R_i=\frac{R_{i-1}(n-r+i)}{i}.
\]

Sau bước \(i\), bất biến là:

\[
R_i=\binom{n-r+i}{i}.
\]

Vì thế, nếu thực hiện phép nhân trước phép chia, phép chia tại mỗi bước đều chia hết trong số nguyên chính xác.

Ví dụ tính \(\binom72\):

\[
R_0=1,
\qquad
R_1=\frac{1\cdot6}{1}=6,
\qquad
R_2=\frac{6\cdot7}{2}=21.
\]

Không được tách thành phép chia nguyên \((n-r+i)/i\) trước rồi nhân, vì phân số riêng lẻ có thể không nguyên.

### 9.3. Java với BigInteger

```java
import java.math.BigInteger;

public final class Binomial {
    public static BigInteger choose(int n, int k) {
        if (n < 0) {
            throw new IllegalArgumentException("n phai khong am");
        }
        if (k < 0 || k > n) {
            return BigInteger.ZERO;
        }

        int r = Math.min(k, n - k);
        BigInteger result = BigInteger.ONE;

        for (int i = 1; i <= r; i++) {
            long numerator = (long) n - r + i;
            result = result
                .multiply(BigInteger.valueOf(numerator))
                .divide(BigInteger.valueOf(i));
        }
        return result;
    }
}
```

Các trường hợp minh họa:

```java
Binomial.choose(5, 2); // 10
Binomial.choose(7, 0); // 1
Binomial.choose(0, 0); // 1
Binomial.choose(5, 8); // 0
```

`BigInteger` lưu số nguyên lớn chính xác và tránh giới hạn cố định của `int` hoặc `long`, trong phạm vi tài nguyên máy tính cho phép.

Thuật toán dùng \(O(r)\) bước nhân–chia số nguyên lớn. Đây là số phép toán số học; thời gian thực tế còn phụ thuộc độ dài bit của các số trung gian. Không nên coi mỗi phép toán trên số nguyên lớn là luôn có chi phí hằng số.

### 9.4. Tính bằng Pascal và quy hoạch động

Nếu cần nhiều hệ số, có thể dùng hệ thức Pascal thay vì tính riêng từng hệ số.

Mã giả tính \(\binom nk\), với \(0\le k\le n\):

```text
row[0] = 1
row[1..k] = 0

for i = 1..n:
    for j = min(i, k) down to 1:
        row[j] = row[j] + row[j - 1]

return row[k]
```

Vòng lặp trong phải đi **từ phải sang trái**. Khi cập nhật `row[j]`, cả `row[j]` và `row[j - 1]` phải còn là giá trị của hàng trước. Đi từ trái sang phải sẽ dùng lẫn giá trị vừa cập nhật của hàng hiện tại.

Cách này dùng \(O(nk)\) phép cộng và \(O(k)\) ô nhớ. Nếu cần kết quả chính xác lớn, các ô vẫn phải có kiểu số nguyên đủ rộng hoặc kiểu số nguyên lớn.

Nếu chỉ tính theo một môđun, Pascal dùng phép cộng modulo thuận tiện. Với công thức nhân–chia, không được thay phép chia số nguyên bằng phép chia thông thường trên phần dư; việc chia modulo đòi hỏi điều kiện riêng, chẳng hạn sự tồn tại của nghịch đảo modulo.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần sửa |
|---|---|
| Cho rằng \((a+b)^n=a^n+b^n\) | Với \(n\ge2\), nói chung còn các hạng hỗn hợp |
| Dùng \(\binom nk\) để đếm lựa chọn có thứ tự | Hệ số này đếm tập con; lựa chọn có thứ tự cần công thức khác |
| Quên lũy thừa của hệ số như 2 hoặc -3 | Thay toàn bộ \(a,b\) vào hạng tổng quát trước khi tính |
| Nhầm chỉ số \(k\) với hạng thứ \(k\) | Chỉ số bắt đầu từ 0 nên hạng ứng với \(k\) thường là hạng thứ \(k+1\) |
| Tìm được \(k\) nhưng không kiểm tra miền | Chỉ \(0\le k\le n\) mới tạo hạng trong khai triển |
| Áp dụng tổng luân phiên bằng 0 cho \(n=0\) | Trường hợp \(n=0\) cho tổng bằng 1 |
| Tính giai thừa bằng kiểu số nhỏ rồi mới chia | Tràn số trung gian có thể phá hỏng kết quả |
| Chia từng thừa số bằng phép chia nguyên trước khi nhân | Phân số riêng có thể không nguyên dù tích cuối nguyên |
| Dùng công thức xác suất nhị thức khi thiếu giả thiết | Cần các phép thử độc lập và cùng xác suất thành công |

Bài này xét nhị thức Newton hữu hạn với số mũ nguyên không âm. Với số mũ âm hoặc không nguyên, các khai triển liên quan có thể là chuỗi vô hạn và cần điều kiện hội tụ; không được giữ nguyên tổng hữu hạn từ 0 đến \(n\).

## 11. Bài tập tự luyện có lời giải

### Bài 1. Đọc một hàng Pascal

Viết khai triển \((a+b)^5\).

**Lời giải:** dùng hàng \(1,5,10,10,5,1\):

\[
(a+b)^5=a^5+5a^4b+10a^3b^2+10a^2b^3+5ab^4+b^5.
\]

Tổng các hệ số là \(32=2^5\).

### Bài 2. Tìm hệ số có dấu

Tìm hệ số của \(x^2\) trong \((1-2x)^6\).

**Lời giải:** hạng ứng với \(k\) là:

\[
\binom6k(-2)^kx^k.
\]

Chọn \(k=2\), hệ số cần tìm là:

\[
\binom62(-2)^2=15\cdot4=60.
\]

### Bài 3. Số mũ biến đổi

Tìm hệ số của \(x^8\) trong \((x^3+2x)^4\).

**Lời giải:**

\[
\binom4k(x^3)^{4-k}(2x)^k
=\binom4k2^kx^{12-2k}.
\]

Điều kiện \(12-2k=8\) cho \(k=2\). Hệ số bằng:

\[
\binom422^2=6\cdot4=24.
\]

### Bài 4. Tính tổng bằng diễn giải tổ hợp

Tính \(\sum_{k=0}^{8}k\binom8k\).

**Lời giải:** đây là số cách chọn một tập con của tập 8 phần tử rồi đánh dấu một phần tử trong tập con đó. Chọn phần tử đánh dấu trước có 8 cách, sau đó chọn tùy ý các phần tử còn lại:

\[
\sum_{k=0}^{8}k\binom8k=8\cdot2^7=1024.
\]

### Bài 5. Kết hợp hai nhóm

Có 5 thiết bị loại A và 4 thiết bị loại B, tất cả phân biệt. Đếm số cách chọn 3 thiết bị mà không hạn chế số lượng mỗi loại.

**Lời giải:** chọn trực tiếp từ 9 thiết bị:

\[
\binom93=84.
\]

Phân loại theo số thiết bị loại A được chọn:

\[
\binom50\binom43
+\binom51\binom42
+\binom52\binom41
+\binom53\binom40
=4+30+40+10=84.
\]

Đây là một trường hợp của đồng nhất thức Vandermonde.

### Bài 6. Tìm lỗi tính bằng chia nguyên

Khi tính \(\binom52\), một chương trình lấy:

```text
result = 1
result = result * (4 / 1)
result = result * (5 / 2)
```

và dùng phép chia nguyên. Kết quả là gì, sai ở đâu?

**Lời giải:** sau bước đầu `result = 4`. Vì `5 / 2 = 2` trong phép chia nguyên, kết quả cuối là 8, khác giá trị đúng 10.

Phải nhân trước rồi chia:

```text
result = 1
result = (result * 4) / 1
result = (result * 5) / 2
```

Lúc này kết quả là 10. Trong chương trình thực tế còn phải bảo đảm phép nhân trung gian không tràn số, chẳng hạn dùng số nguyên lớn.

## 12. Các ý cần ghi nhớ

- \(\binom nk\) đếm số cách chọn \(k\) phần tử từ \(n\) phần tử phân biệt khi không xét thứ tự.
- Nhị thức Newton: \((a+b)^n=\sum_{k=0}^{n}\binom nk a^{n-k}b^k\), với \(n\) nguyên không âm.
- Hệ số xuất hiện vì phải chọn đúng \(k\) vị trí đóng góp \(b\) trong \(n\) thừa số.
- Đối xứng và hệ thức Pascal cho cả chứng minh tổ hợp lẫn thuật toán tính toán.
- Tổng một hàng Pascal bằng \(2^n\); với \(n\ge1\), tổng luân phiên bằng 0.
- Khi tìm một hệ số, hãy dùng hạng tổng quát và giải điều kiện về số mũ thay vì khai triển mọi hạng.
- Khi lập trình, tính đúng công thức chưa đủ: cần xử lý chính xác phép chia, giới hạn kiểu số và chi phí của số nguyên lớn.