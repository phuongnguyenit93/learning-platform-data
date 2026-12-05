# Tích hữu hạn, giai thừa và hệ số tổ hợp

Khi đếm số cách sắp xếp, chọn nhóm, xây dựng chuỗi hoặc phân tích một biểu thức, ta thường gặp các phép nhân của nhiều thừa số liên tiếp. Ký hiệu tích hữu hạn giúp viết gọn những phép nhân đó. Giai thừa mô tả số cách sắp xếp các phần tử phân biệt, còn hệ số tổ hợp mô tả số cách chọn một nhóm khi thứ tự không quan trọng. Ba khái niệm này liên kết ký hiệu toán học với các bài toán đếm trong khoa học máy tính.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Việc hiểu tích hữu hạn, giai thừa và hệ số tổ hợp giúp mô hình hóa không gian lựa chọn, phân tích số cấu hình và sử dụng các công thức tổ hợp một cách chính xác.

## 1. Ký hiệu tích hữu hạn

Cho dãy số \(a_m,a_{m+1},\ldots,a_n\). Tích của các phần tử trong đoạn chỉ số từ \(m\) đến \(n\) được viết bằng ký hiệu Pi viết hoa:

\[
\prod_{i=m}^{n}a_i
=a_m\cdot a_{m+1}\cdots a_n.
\]

Ví dụ:

\[
\prod_{i=1}^{4}i=1\cdot2\cdot3\cdot4=24,
\]

\[
\prod_{i=2}^{5}(i+1)=3\cdot4\cdot5\cdot6=360.
\]

Chỉ số \(i\) là biến chạy, \(m\) là cận dưới, \(n\) là cận trên, còn \(a_i\) là thừa số ở vị trí \(i\). Ký hiệu này có vai trò tương tự ký hiệu tổng \(\sum\), nhưng phép toán được thực hiện là phép nhân.

### Số lượng thừa số

Khi \(m\leq n\), số thừa số trong tích là:

\[
n-m+1.
\]

Ví dụ, \(\prod_{i=3}^{7}a_i\) có năm thừa số: \(a_3,a_4,a_5,a_6,a_7\). Cần chú ý số lượng thừa số khi đưa một hằng số ra ngoài tích.

### Tích rỗng

Tích không chứa thừa số nào được quy ước bằng \(1\):

\[
\boxed{\prod_{i\in\varnothing}a_i=1.}
\]

Đây gọi là **tích rỗng**. Quy ước này phù hợp với vai trò phần tử đơn vị của phép nhân: nhân một tích với \(1\) không làm thay đổi giá trị. Nó cũng giúp công thức tổ hợp và công thức tích hoạt động thống nhất ở trường hợp không chọn phần tử nào.

Chẳng hạn, \(\prod_{i=1}^{0}i=1\) theo quy ước không có chỉ số nào được lấy. Khi gặp cận dưới lớn hơn cận trên, hãy xác định quy ước của tài liệu hoặc bài toán; trong các công thức tích hữu hạn chuẩn, một miền chỉ số rỗng có tích bằng \(1\).

## 2. Các tính chất của tích hữu hạn

Vì phép nhân số thực có tính kết hợp và giao hoán, tích hữu hạn có một số quy tắc biến đổi quen thuộc.

### Tách một tích thành hai đoạn

Với \(m\leq r<n\):

\[
\prod_{i=m}^{n}a_i
=
\left(\prod_{i=m}^{r}a_i\right)
\left(\prod_{i=r+1}^{n}a_i\right).
\]

Ví dụ:

\[
\prod_{i=1}^{5}i
=
\left(\prod_{i=1}^{3}i\right)
\left(\prod_{i=4}^{5}i\right)
=6\cdot20=120.
\]

Quy tắc này hữu ích khi tách một biểu thức thành các phần dễ tính hoặc khi chứng minh công thức bằng quy nạp.

### Đưa một thừa số chung ra ngoài

Nếu có \(N=n-m+1\) thừa số, thì:

\[
\prod_{i=m}^{n}(c\,a_i)
=c^N\prod_{i=m}^{n}a_i.
\]

Hằng số \(c\) xuất hiện một lần trong mỗi thừa số, vì vậy sau khi đưa ra ngoài ta nhận được \(c^N\), không phải chỉ \(c\).

Ví dụ:

\[
\prod_{i=1}^{3}(2a_i)
=8a_1a_2a_3.
\]

### Tích của hai dãy thừa số

\[
\left(\prod_{i=m}^{n}a_i\right)
\left(\prod_{i=m}^{n}b_i\right)
=
\prod_{i=m}^{n}(a_i b_i).
\]

Hai cách viết chỉ khác thứ tự nhóm các thừa số. Tính chất này áp dụng khi hai tích có cùng tập chỉ số.

### Đổi thứ tự các thừa số

Nếu một tích chứa cùng một tập thừa số, thay đổi thứ tự nhân không làm thay đổi kết quả. Tuy nhiên, khi viết tích theo chỉ số, cần bảo đảm không bỏ sót hoặc lặp thừa số ngoài ý muốn.

## 3. Giai thừa

Với số nguyên không âm \(n\), **giai thừa** của \(n\), ký hiệu \(n!\), là tích các số nguyên dương từ \(1\) đến \(n\):

\[
n!=\prod_{i=1}^{n}i
=1\cdot2\cdot3\cdots n.
\]

Ta quy ước:

\[
\boxed{0!=1.}
\]

Một số giá trị đầu tiên:

| \(n\) | \(n!\) |
|---:|---:|
| 0 | 1 |
| 1 | 1 |
| 2 | 2 |
| 3 | 6 |
| 4 | 24 |
| 5 | 120 |
| 6 | 720 |
| 7 | 5.040 |

Ví dụ:

\[
5!=1\cdot2\cdot3\cdot4\cdot5=120.
\]

### Công thức truy hồi

Với \(n\geq1\):

\[
\boxed{n!=n\cdot(n-1)!}
\]

và giá trị ban đầu là \(0!=1\). Công thức này cho phép tính giai thừa bằng vòng lặp hoặc đệ quy.

Ví dụ:

\[
6!=6\cdot5!=6\cdot120=720.
\]

### Vì sao \(0!=1\)?

Có hai cách nhìn tương thích:

1. Theo tích rỗng, \(0!=\prod_{i=1}^{0}i=1\).
2. Có đúng một cách sắp xếp tập rỗng: không đặt phần tử nào vào vị trí nào. Vì giai thừa đếm số hoán vị, số cách đó là \(1\).

Quy ước này còn giúp công thức truy hồi đúng tại \(n=1\):

\[
1!=1\cdot0!=1.
\]

### Giai thừa tăng rất nhanh

Mỗi lần tăng \(n\) thêm một đơn vị, giai thừa được nhân thêm \(n\). Chẳng hạn \(10!=3.628.800\), còn \(20!\) đã lớn hơn rất nhiều. Vì vậy, khi tính bằng chương trình, kiểu số nguyên có giới hạn có thể bị tràn ngay cả với \(n\) tương đối nhỏ.

## 4. Giai thừa và bài toán hoán vị

Một **hoán vị** của \(n\) phần tử phân biệt là một cách sắp xếp tất cả \(n\) phần tử theo thứ tự.

Để sắp xếp \(n\) phần tử:

- Vị trí đầu tiên có \(n\) lựa chọn.
- Vị trí thứ hai còn \(n-1\) lựa chọn.
- Vị trí thứ ba còn \(n-2\) lựa chọn.
- Tiếp tục cho đến vị trí cuối cùng chỉ còn một lựa chọn.

Theo quy tắc nhân:

\[
n(n-1)(n-2)\cdots1=n!.
\]

Do đó số hoán vị của \(n\) phần tử phân biệt là:

\[
\boxed{P(n)=n!.}
\]

Ví dụ, bốn cuốn sách khác nhau có:

\[
4!=24
\]

cách xếp trên một kệ thẳng.

### Chọn và sắp xếp một phần

Nếu chọn rồi sắp xếp \(k\) phần tử từ \(n\) phần tử phân biệt, với \(0\leq k\leq n\), số cách là:

\[
P(n,k)=n(n-1)\cdots(n-k+1)
=\frac{n!}{(n-k)!}.
\]

Đây là số **chỉnh hợp** (hay hoán vị chập \(k\)). Khi \(k=0\), tích là tích rỗng bằng \(1\), phù hợp với công thức:

\[
P(n,0)=\frac{n!}{n!}=1.
\]

Ví dụ, chọn ba người trong tám người để giữ ba vị trí khác nhau (trưởng nhóm, thư ký, thủ quỹ) có:

\[
P(8,3)=8\cdot7\cdot6=336
\]

cách. Các vị trí khác nhau nên đổi thứ tự người giữ chức vụ sẽ tạo ra một kết quả khác.

## 5. Hệ số tổ hợp

Một **tổ hợp chập \(k\) của \(n\) phần tử** là một tập con gồm \(k\) phần tử được chọn từ \(n\) phần tử phân biệt. Trong tổ hợp, thứ tự chọn không quan trọng.

Số tổ hợp được ký hiệu:

\[
\binom{n}{k}
\]

và đọc là “\(n\) chọn \(k\)”. Với \(n\geq0\) và \(0\leq k\leq n\):

\[
\boxed{\binom{n}{k}=\frac{n!}{k!(n-k)!}.}
\]

Đây là **hệ số nhị thức** hay **hệ số tổ hợp**.

### Vì sao phải chia cho \(k!\)?

Trước tiên, chọn và sắp xếp \(k\) phần tử từ \(n\) phần tử có:

\[
P(n,k)=\frac{n!}{(n-k)!}
\]

cách. Nhưng mỗi nhóm gồm \(k\) phần tử được đếm \(k!\) lần, một lần cho mỗi thứ tự sắp xếp của chính nhóm đó. Vì thứ tự không quan trọng, ta chia cho \(k!\):

\[
\binom{n}{k}
=\frac{P(n,k)}{k!}
=\frac{n!}{k!(n-k)!}.
\]

### Ví dụ

Một nhóm có 10 người. Số cách chọn 3 người tham gia một đội, không phân vai trò, là:

\[
\binom{10}{3}
=\frac{10!}{3!\,7!}
=\frac{10\cdot9\cdot8}{3\cdot2\cdot1}
=120.
\]

Nếu ba người được giao ba chức vụ khác nhau thì kết quả là \(P(10,3)=720\), vì lúc đó thứ tự vai trò có ý nghĩa. Đây là điểm cần xác định trước khi chọn công thức.

## 6. Các tính chất của hệ số tổ hợp

### Hai trường hợp biên

\[
\boxed{\binom{n}{0}=1,\qquad \binom{n}{n}=1.}
\]

Chỉ có một cách chọn không phần tử: chọn tập rỗng. Cũng chỉ có một cách chọn tất cả \(n\) phần tử: lấy toàn bộ tập.

### Tính đối xứng

\[
\boxed{\binom{n}{k}=\binom{n}{n-k}.}
\]

Chọn \(k\) phần tử để đưa vào nhóm tương đương với chọn \(n-k\) phần tử để ở ngoài nhóm. Hai cách mô tả xác định cùng một cách chia tập thành nhóm được chọn và phần bù.

Ví dụ:

\[
\binom{10}{3}=\binom{10}{7}=120.
\]

### Công thức Pascal

Với \(1\leq k\leq n-1\):

\[
\boxed{\binom{n}{k}
=\binom{n-1}{k-1}+\binom{n-1}{k}.}
\]

**Giải thích bằng cách đếm:** chọn một phần tử đặc biệt trong tập \(n\) phần tử. Mỗi nhóm \(k\) phần tử thuộc đúng một trong hai trường hợp:

- Có chứa phần tử đặc biệt: chọn thêm \(k-1\) phần tử từ \(n-1\) phần tử còn lại, có \(\binom{n-1}{k-1}\) cách.
- Không chứa phần tử đặc biệt: chọn cả \(k\) phần tử từ \(n-1\) phần tử còn lại, có \(\binom{n-1}{k}\) cách.

Hai trường hợp không giao nhau và bao phủ mọi nhóm có thể chọn, nên cộng hai số cách sẽ cho công thức Pascal.

### Công thức truy hồi theo tỉ số

Với \(1\leq k\leq n\):

\[
\boxed{\binom{n}{k}
=\binom{n}{k-1}\frac{n-k+1}{k}.}
\]

Công thức này suy ra trực tiếp từ biểu thức giai thừa. Nó thường được dùng để tính liên tiếp các hệ số trong cùng một hàng của tam giác Pascal. Kết quả cuối cùng luôn là số nguyên dù biểu thức trung gian có dạng phân số.

## 7. Tam giác Pascal

Tam giác Pascal sắp xếp các hệ số tổ hợp theo từng hàng. Hàng thứ \(n\) chứa:

\[
\binom{n}{0},\binom{n}{1},\ldots,\binom{n}{n}.
\]

Mỗi phần tử ở giữa bằng tổng hai phần tử ngay phía trên nó theo công thức Pascal:

~~~text
                 1
               1   1
             1   2   1
           1   3   3   1
         1   4   6   4   1
       1   5  10  10   5   1
~~~

Ví dụ, hàng thứ \(5\) là:

\[
1,\ 5,\ 10,\ 10,\ 5,\ 1.
\]

Do đó:

\[
\binom{5}{0}=1,\quad
\binom{5}{1}=5,\quad
\binom{5}{2}=10.
\]

Tam giác Pascal cung cấp cách tính hệ số tổ hợp mà không cần tính riêng các giai thừa lớn. Nó cũng thể hiện trực quan tính đối xứng của hệ số tổ hợp.

## 8. Định lý nhị thức Newton

Với số nguyên không âm \(n\), khai triển lũy thừa của tổng hai biến có dạng:

\[
\boxed{
(x+y)^n
=\sum_{k=0}^{n}\binom{n}{k}x^{n-k}y^k.
}
\]

Đây là **định lý nhị thức**. Hệ số của hạng tử \(x^{n-k}y^k\) chính là số cách chọn \(k\) thừa số \(y\) trong \(n\) thừa số của tích:

\[
(x+y)^n
=\underbrace{(x+y)(x+y)\cdots(x+y)}_{n\text{ thừa số}}.
\]

Mỗi lần khai triển, ta chọn \(x\) hoặc \(y\) từ từng ngoặc. Để tạo ra hạng tử chứa \(k\) thừa số \(y\), cần chọn \(k\) vị trí trong \(n\) vị trí; có \(\binom{n}{k}\) cách. Vì vậy hệ số của hạng tử đó là \(\binom{n}{k}\).

### Ví dụ khai triển

Với \(n=3\):

\[
(x+y)^3=x^3+3x^2y+3xy^2+y^3.
\]

Với \(n=4\):

\[
(x+2y)^4
=x^4+8x^3y+24x^2y^2+32xy^3+16y^4.
\]

Các hệ số \(1,4,6,4,1\) lấy từ hàng thứ \(4\) của tam giác Pascal; lũy thừa của \(2y\) tạo thêm các thừa số \(2^k\).

### Một số hệ quả

Cho \(x=y=1\):

\[
\boxed{\sum_{k=0}^{n}\binom{n}{k}=2^n.}
\]

Hai vế cùng đếm số tập con của một tập có \(n\) phần tử. Vế trái cộng số tập con theo kích thước \(k\); vế phải là số cách quyết định độc lập có chọn hoặc không chọn từng phần tử.

Với \(n\geq1\), cho \(x=1,y=-1\):

\[
\sum_{k=0}^{n}(-1)^k\binom{n}{k}=0.
\]

Hệ quả này cũng có thể được hiểu từ việc các tập con có kích thước chẵn và lẻ cân bằng số lượng khi \(n\geq1\).

## 9. Chọn có lặp và chọn không lặp

Khi giải bài toán đếm, cần xác định một phần tử có thể được chọn nhiều lần hay không.

| Tình huống | Thứ tự có quan trọng? | Công thức thường dùng |
|---|---|---|
| Chọn \(k\) phần tử phân biệt, không xét thứ tự | Không | \(\binom{n}{k}\) |
| Chọn \(k\) phần tử phân biệt, có xét thứ tự | Có | \(P(n,k)=\frac{n!}{(n-k)!}\) |
| Chọn \(k\) lần từ \(n\) loại, được lặp và không xét thứ tự | Không | \(\binom{n+k-1}{k}\), với \(n\geq1\) |
| Chọn \(k\) lần từ \(n\) loại, được lặp và có xét thứ tự | Có | \(n^k\) |

Ví dụ, chọn 3 loại bánh khác nhau từ 8 loại, mỗi loại lấy tối đa một chiếc, có \(\binom{8}{3}\) cách. Nếu có thể lấy nhiều chiếc cùng một loại và chỉ quan tâm số lượng từng loại, số cách chọn là \(\binom{8+3-1}{3}=\binom{10}{3}\).

Không nên dùng công thức tổ hợp thông thường \(\binom{n}{k}\) cho trường hợp được lặp, vì công thức đó giả định các phần tử được chọn là phân biệt.

## 10. Ứng dụng trong khoa học máy tính

### Đếm tập con và cấu hình

Một tập có \(n\) phần tử có \(2^n\) tập con. Nếu chỉ quan tâm các tập con có đúng \(k\) phần tử, số lượng là \(\binom{n}{k}\). Điều này xuất hiện khi chọn một tập tính năng, chọn tập đỉnh, hoặc xác định những vị trí được bật trong một cấu hình.

Ví dụ, một chuỗi bit dài \(8\) có đúng ba bit bằng \(1\) được xác định bằng cách chọn ba vị trí trong tám vị trí:

\[
\binom{8}{3}=56.
\]

### Đếm thứ tự xử lý

Nếu \(n\) tác vụ phân biệt cần được thực hiện theo một thứ tự tuyến tính và không có ràng buộc phụ thuộc, số thứ tự có thể có là \(n!\). Với \(n=5\), có \(120\) thứ tự.

Nếu chỉ cần chọn \(k\) tác vụ để đưa vào một hàng đợi có thứ tự, số cách là \(P(n,k)\). Nếu chỉ cần xác định nhóm tác vụ được chọn, số cách là \(\binom{n}{k}\).

### Đếm trường hợp kiểm thử

Giả sử có \(n\) cờ Boolean và cần kiểm tra mọi cấu hình có đúng \(k\) cờ bật. Số cấu hình cần kiểm tra là \(\binom{n}{k}\), thay vì toàn bộ \(2^n\) cấu hình. Cách đếm này giúp ước lượng quy mô bộ kiểm thử theo một điều kiện cụ thể.

### Phân tích độ phức tạp

Các thuật toán duyệt mọi tập con có thể phải xét \(2^n\) cấu hình. Thuật toán chỉ xét các tập con kích thước \(k\) có số trường hợp \(\binom{n}{k}\). Khi \(k\) cố định và nhỏ so với \(n\), số trường hợp này có thể nhỏ hơn nhiều so với \(2^n\); khi \(k\) gần \(n/2\), hệ số tổ hợp đạt giá trị lớn nhất trong hàng.

Vì vậy, hệ số tổ hợp giúp mô tả chính xác số ứng viên mà thuật toán cần xét.

## 11. Tính toán giai thừa và hệ số tổ hợp trong chương trình

### Tính giai thừa bằng vòng lặp

Ví dụ Java dùng lớp BigInteger để tránh tràn kiểu số nguyên có kích thước cố định:

~~~java
import java.math.BigInteger;

static BigInteger factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    BigInteger result = BigInteger.ONE;
    for (int i = 2; i <= n; i++) {
        result = result.multiply(BigInteger.valueOf(i));
    }
    return result;
}
~~~

Vòng lặp bắt đầu với \(1\), chính là giá trị của tích rỗng. Nếu \(n=0\) hoặc \(n=1\), vòng lặp không thực hiện và kết quả vẫn là \(1\).

### Tính hệ số tổ hợp bằng tích rút gọn

Tính trực tiếp \(n!/(k!(n-k)!)\) có thể tạo ra các giai thừa rất lớn dù kết quả cuối cùng nhỏ hơn. Ta có thể dùng:

\[
\binom{n}{k}
=\frac{n(n-1)\cdots(n-k+1)}{k!}
\]

và tính với \(k'=\min(k,n-k)\) nhờ tính đối xứng. Mã Java sau sử dụng BigInteger:

~~~java
import java.math.BigInteger;

static BigInteger binomial(int n, int k) {
    if (n < 0 || k < 0 || k > n) {
        throw new IllegalArgumentException("Require n >= 0 and 0 <= k <= n");
    }

    int r = Math.min(k, n - k);
    BigInteger result = BigInteger.ONE;

    for (int i = 1; i <= r; i++) {
        BigInteger numerator = BigInteger.valueOf(n - r + i);
        result = result.multiply(numerator)
                       .divide(BigInteger.valueOf(i));
    }
    return result;
}
~~~

Ở bước thứ \(i\), giá trị trước khi cập nhật là \(\binom{n-r+i-1}{i-1}\). Nhân với \((n-r+i)/i\) cho đúng \(\binom{n-r+i}{i}\), vì vậy phép chia ở mỗi bước là chính xác và kết quả trung gian luôn là số nguyên.

### Độ phức tạp và giới hạn số

- Vòng lặp tính \(n!\) thực hiện \(O(n)\) phép nhân số lớn.
- Cách tính \(\binom{n}{k}\) ở trên thực hiện \(O(\min(k,n-k))\) vòng lặp.
- Chi phí thực tế còn phụ thuộc số bit của kết quả và thuật toán nhân/chia số lớn.
- Kiểu số nguyên có giới hạn có thể tràn; dùng BigInteger khi cần kết quả chính xác với đầu vào lớn.
- Nếu chỉ cần kết quả modulo một số nguyên, có thể dùng thuật toán chuyên biệt cho modulo; không được tự ý chia sau khi đã lấy modulo vì phép chia có thể không khả nghịch.

## 12. Quy trình chọn công thức đếm

Trước khi áp dụng giai thừa hoặc hệ số tổ hợp, hãy trả lời các câu hỏi:

1. Có bao nhiêu phần tử phân biệt ban đầu?
2. Chọn bao nhiêu phần tử?
3. Thứ tự của các phần tử được chọn có làm thay đổi kết quả không?
4. Một phần tử có được chọn nhiều lần không?
5. Có điều kiện bổ sung như vị trí cố định, nhóm bắt buộc hoặc nhóm loại trừ không?

Nếu chọn \(k\) phần tử phân biệt và thứ tự quan trọng, dùng \(P(n,k)\). Nếu thứ tự không quan trọng, dùng \(\binom{n}{k}\). Nếu sắp xếp tất cả \(n\) phần tử, dùng \(n!\). Nếu cho phép lặp, phải mô hình hóa số loại và vai trò của thứ tự trước khi chọn công thức.

Sau khi tính, kiểm tra miền hợp lệ của tham số và đối chiếu với một trường hợp nhỏ có thể liệt kê trực tiếp.

## 13. Bài tập tự kiểm tra

**Bài 1.** Viết \(\prod_{i=2}^{5}i\) thành phép nhân thông thường và tính kết quả.

**Bài 2.** Giải thích vì sao tích rỗng được quy ước bằng \(1\), và cho biết \(0!\) bằng bao nhiêu.

**Bài 3.** Có bao nhiêu cách sắp xếp 6 cuốn sách phân biệt trên một kệ?

**Bài 4.** Từ 9 ứng viên, có bao nhiêu cách chọn một trưởng nhóm, một thư ký và một thủ quỹ?

**Bài 5.** Từ 9 ứng viên, có bao nhiêu cách chọn một nhóm gồm 3 người nếu không phân vai trò?

**Bài 6.** Chứng minh \(\binom{n}{k}=\binom{n}{n-k}\) bằng cách giải thích theo tập con và phần bù.

**Bài 7.** Dùng công thức Pascal để tính \(\binom{6}{2}\).

**Bài 8.** Một chuỗi bit dài 10 có đúng 4 bit bằng \(1\). Có bao nhiêu chuỗi như vậy?

### Đáp án gợi ý

1. \(\prod_{i=2}^{5}i=2\cdot3\cdot4\cdot5=120\).
2. Tích rỗng là phần tử đơn vị của phép nhân nên bằng \(1\). Do đó \(0!=1\).
3. \(6!=720\) cách.
4. Ba chức vụ khác nhau nên thứ tự có ý nghĩa: \(P(9,3)=9\cdot8\cdot7=504\) cách.
5. Không phân vai trò nên thứ tự không quan trọng: \(\binom{9}{3}=9!/(3!6!)=84\) nhóm.
6. Mỗi tập con có \(k\) phần tử xác định duy nhất phần bù có \(n-k\) phần tử và ngược lại. Hai tập hợp các lựa chọn có cùng số phần tử, nên hai hệ số bằng nhau.
7. \(\binom{6}{2}=\binom{5}{1}+\binom{5}{2}=5+10=15\).
8. Chọn 4 vị trí trong 10 vị trí để đặt bit \(1\): \(\binom{10}{4}=210\) chuỗi.

## Kết luận

Ký hiệu tích hữu hạn biểu diễn phép nhân một dãy thừa số theo chỉ số; tích rỗng được quy ước bằng \(1\). Giai thừa là tích các số nguyên dương đến \(n\), đồng thời đếm số hoán vị của \(n\) phần tử phân biệt. Hệ số tổ hợp \(\binom{n}{k}\) đếm số cách chọn \(k\) phần tử khi thứ tự không quan trọng, có các tính chất đối xứng và truy hồi Pascal. Định lý nhị thức kết nối hệ số tổ hợp với khai triển lũy thừa của tổng hai biến. Khi giải bài toán đếm, việc xác định rõ thứ tự, khả năng lặp và số phần tử được chọn là điều kiện để dùng đúng công thức.
