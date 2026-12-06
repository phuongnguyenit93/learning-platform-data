# Phân hoạch số nguyên và phân hoạch tập hợp

Trong tổ hợp nâng cao, từ *phân hoạch* mô tả việc chia một đối tượng thành các phần mà thứ tự giữa các phần không được xem là quan trọng. Có hai mô hình thường gặp: phân hoạch một số nguyên thành tổng các số nguyên dương và phân hoạch một tập hợp thành các khối không rỗng. Hai mô hình có liên hệ với nhau qua kích thước các khối, nhưng chúng đếm những đối tượng khác nhau.

Các công cụ này giúp mô hình hóa cách phân bổ tài nguyên, chia nhóm dữ liệu, gom các trạng thái tương đương và đếm cấu trúc rời rạc trong khoa học máy tính.

## 1. Phân hoạch số nguyên

Một **phân hoạch của số nguyên dương** \(n\) là cách viết \(n\) thành tổng của một hoặc nhiều số nguyên dương, trong đó thứ tự các số hạng không quan trọng.

Ví dụ, các phân hoạch của 5 là:

\[
\begin{aligned}
5&=5\\
 &=4+1\\
 &=3+2\\
 &=3+1+1\\
 &=2+2+1\\
 &=2+1+1+1\\
 &=1+1+1+1+1.
\end{aligned}
\]

Vì vậy số phân hoạch của 5 là \(p(5)=7\).

Ta thường biểu diễn một phân hoạch dưới dạng:

\[
\lambda=(\lambda_1,\lambda_2,\ldots,\lambda_k),
\qquad
\lambda_1\geq\lambda_2\geq\cdots\geq\lambda_k\geq1,
\]

với \(\lambda_1+\cdots+\lambda_k=n\). Các số \(\lambda_i\) được gọi là các phần của phân hoạch. Hàm \(p(n)\) đếm số phân hoạch của \(n\), với quy ước \(p(0)=1\): số 0 có đúng một cách biểu diễn thành tổng rỗng.

### Phân hoạch và tổ hợp có thứ tự

Phân hoạch số nguyên không phân biệt thứ tự các số hạng. Chẳng hạn \(4+1\) và \(1+4\) là cùng một phân hoạch của 5.

Ngược lại, một **composition** (cách viết có thứ tự) phân biệt thứ tự các số hạng. Do đó \(4+1\) và \(1+4\) là hai composition khác nhau. Với \(n\geq1\), số composition của \(n\) là \(2^{n-1}\): đặt hoặc không đặt dấu ngăn tại mỗi một trong \(n-1\) khoảng trống giữa các đơn vị.

Với \(n=5\), có \(2^4=16\) composition nhưng chỉ có 7 phân hoạch. Nhầm hai khái niệm này thường dẫn đến đếm thừa.

### Biểu diễn bằng sơ đồ Ferrers

Một phân hoạch có thể được biểu diễn bằng các hàng chấm, trong đó hàng thứ \(i\) có \(\lambda_i\) chấm. Ví dụ, phân hoạch \(7=4+2+1\) có sơ đồ:

~~~text
● ● ● ●
● ●
●
~~~

Đổi hàng thành cột trong sơ đồ tạo ra **phân hoạch liên hợp**. Với \(\lambda=(4,2,1)\), độ cao các cột lần lượt là \(3,2,1,1\), nên phân hoạch liên hợp là:

\[
\lambda'=(3,2,1,1).
\]

Phép liên hợp là một song ánh và áp dụng hai lần sẽ trở lại phân hoạch ban đầu. Vì vậy số phân hoạch có phần lớn nhất không vượt quá \(m\) bằng số phân hoạch có không quá \(m\) phần. Đây là một ví dụ về cách dùng song ánh để chứng minh hai tập đối tượng có cùng số phần tử.

## 2. Hàm sinh cho phân hoạch số nguyên

Một cách mô tả phân hoạch là đếm số lần mỗi số nguyên dương xuất hiện. Gọi \(m_j\) là số lần phần \(j\) xuất hiện. Khi đó:

\[
n=\sum_{j\geq1}j\,m_j,
\qquad m_j\geq0.
\]

Với một giá trị \(j\), ta có thể chọn 0, 1, 2, ... phần có giá trị \(j\). Hàm sinh tương ứng là chuỗi hình học:

\[
1+x^j+x^{2j}+\cdots=\frac{1}{1-x^j}.
\]

Nhân các lựa chọn độc lập cho mọi \(j\), ta thu được hàm sinh của số phân hoạch:

\[
\boxed{
\sum_{n\geq0}p(n)x^n
=\prod_{j\geq1}\frac{1}{1-x^j}
}.
\]

Hệ số của \(x^n\) chính là số cách chọn các phần sao cho tổng bằng \(n\).

Nếu muốn đếm phân hoạch của \(n\) thành đúng \(k\) phần, ta thêm biến \(y\) để đánh dấu số phần:

\[
\prod_{j\geq1}\frac{1}{1-yx^j}.
\]

Hệ số \([x^n y^k]\) của tích này là số phân hoạch của \(n\) có đúng \(k\) phần. Nếu mọi phần phải không vượt quá \(m\), chỉ cần lấy tích hữu hạn:

\[
\prod_{j=1}^{m}\frac{1}{1-x^j}.
\]

### Một hệ thức truy hồi

Có thể tính \(p(n)\) bằng hệ thức pentagonal của Euler. Đặt \(p(0)=1\) và \(p(t)=0\) khi \(t<0\). Với \(n\geq1\):

\[
\begin{aligned}
p(n)=\sum_{j\geq1}(-1)^{j+1}\bigg(&
p\left(n-\frac{j(3j-1)}{2}\right)\\
&+p\left(n-\frac{j(3j+1)}{2}\right)\bigg).
\end{aligned}
\]

Tổng trên là hữu hạn vì các đối số cuối cùng sẽ âm. Các số \(j(3j-1)/2\) và \(j(3j+1)/2\) được gọi là số pentagonal tổng quát. Hệ thức này cho phép tính số phân hoạch bằng một số lượng hạng nhỏ hơn nhiều so với việc liệt kê mọi cách phân hoạch khi \(n\) lớn.

## 3. Phân hoạch tập hợp

Cho tập hữu hạn \(A\) có \(n\) phần tử. Một **phân hoạch tập hợp** của \(A\) là một họ các tập con không rỗng, đôi một rời nhau và có hợp bằng \(A\). Các tập con đó được gọi là **khối** (block).

Nếu ký hiệu phân hoạch là \(\{B_1,B_2,\ldots,B_k\}\), các điều kiện là:

\[
\begin{aligned}
B_i&\neq\varnothing &&\text{với mọi }i,\\
B_i\cap B_j&=\varnothing &&\text{khi }i\neq j,\\
B_1\cup B_2\cup\cdots\cup B_k&=A.
\end{aligned}
\]

Thứ tự các khối không quan trọng. Ví dụ, \(\{\{1\},\{2,3\}\}\) và \(\{\{2,3\},\{1\}\}\) là cùng một phân hoạch của tập \(\{1,2,3\}\).

### Ví dụ: Phân hoạch tập có bốn phần tử thành hai khối

Các phân hoạch của \(\{1,2,3,4\}\) thành đúng hai khối là:

\[
\begin{array}{ll}
\{\{1\},\{2,3,4\}\},&
\{\{2\},\{1,3,4\}\},\\
\{\{3\},\{1,2,4\}\},&
\{\{4\},\{1,2,3\}\},\\
\{\{1,2\},\{3,4\}\},&
\{\{1,3\},\{2,4\}\},\\
\{\{1,4\},\{2,3\}\}.&
\end{array}
\]

Có 7 phân hoạch như vậy. Lưu ý rằng hai khối không mang nhãn: đổi vị trí hai khối không tạo ra kết quả mới.

## 4. Số Stirling loại hai và số Bell

Ký hiệu \(S(n,k)\), hay \(\left\{\begin{smallmatrix}n\\k\end{smallmatrix}\right\}\), là **số Stirling loại hai**: số cách phân hoạch một tập có \(n\) phần tử thành đúng \(k\) khối không rỗng.

Các giá trị biên:

\[
S(0,0)=1,\qquad
S(n,0)=0\ (n>0),\qquad
S(n,n)=1.
\]

Nếu \(k<0\) hoặc \(k>n\), ta quy ước \(S(n,k)=0\).

### Truy hồi Stirling loại hai

Xét tập \(\{1,2,\ldots,n\}\) và tập trung vào phần tử \(n\). Trong một phân hoạch thành \(k\) khối, có đúng hai trường hợp:

1. Phần tử \(n\) tạo thành một khối riêng. Bỏ khối đó đi, ta còn phân hoạch \(n-1\) phần tử thành \(k-1\) khối: có \(S(n-1,k-1)\) cách.
2. Phần tử \(n\) nằm trong một khối đã có. Trước tiên phân hoạch \(n-1\) phần tử thành \(k\) khối, sau đó chọn một trong \(k\) khối để thêm \(n\) vào: có \(kS(n-1,k)\) cách.

Hai trường hợp loại trừ nhau và bao phủ mọi khả năng, do đó:

\[
\boxed{S(n,k)=kS(n-1,k)+S(n-1,k-1)}.
\]

Ví dụ:

\[
S(4,2)=2S(3,2)+S(3,1)
=2\cdot3+1=7.
\]

### Bảng giá trị nhỏ

| \(n\) | \(S(n,0)\) | \(S(n,1)\) | \(S(n,2)\) | \(S(n,3)\) | \(S(n,4)\) | \(S(n,5)\) |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| 2 | 0 | 1 | 1 | 0 | 0 | 0 |
| 3 | 0 | 1 | 3 | 1 | 0 | 0 |
| 4 | 0 | 1 | 7 | 6 | 1 | 0 |
| 5 | 0 | 1 | 15 | 25 | 10 | 1 |

### Số Bell

Số **Bell** \(B_n\) đếm tổng số phân hoạch của một tập có \(n\) phần tử, không cố định số khối. Vì mỗi phân hoạch có đúng một số khối \(k\) nào đó:

\[
\boxed{B_n=\sum_{k=0}^{n}S(n,k)}.
\]

Các giá trị đầu tiên là:

\[
B_0=1,\quad B_1=1,\quad B_2=2,\quad
B_3=5,\quad B_4=15,\quad B_5=52.
\]

Quy ước \(B_0=1\) tương ứng với phân hoạch duy nhất của tập rỗng: họ khối rỗng. Đây là quy ước hữu ích để các công thức truy hồi và hàm sinh có dạng nhất quán.

Một hệ thức truy hồi khác của số Bell là:

\[
\boxed{B_{n+1}=\sum_{k=0}^{n}\binom{n}{k}B_k}.
\]

Có thể chứng minh bằng cách xét khối chứa một phần tử cố định, chẳng hạn phần tử \(n+1\). Chọn \(n-k\) phần tử còn lại cùng nằm trong khối đó; \(k\) phần tử chưa chọn được phân hoạch tùy ý thành các khối. Tổng theo mọi \(k\) cho công thức trên.

## 5. Hàm sinh của số Stirling và số Bell

Hàm sinh mũ của số Stirling loại hai theo \(n\), với \(k\) cố định, là:

\[
\boxed{
\sum_{n\geq0}S(n,k)\frac{x^n}{n!}
=\frac{(e^x-1)^k}{k!}
}.
\]

Ý nghĩa của biểu thức này có thể hiểu qua việc tạo \(k\) khối không rỗng: mỗi khối là một tập con không rỗng, được biểu diễn bởi \(e^x-1\); \(k\) khối chưa gắn nhãn tạo ra hệ số chia cho \(k!\).

Cộng theo mọi số khối \(k\), ta có hàm sinh mũ của số Bell:

\[
\begin{aligned}
\sum_{n\geq0}B_n\frac{x^n}{n!}
&=\sum_{k\geq0}\frac{(e^x-1)^k}{k!}\\
&=\boxed{e^{e^x-1}}.
\end{aligned}
\]

Hàm sinh mũ đặc biệt phù hợp với cấu trúc phân hoạch tập hợp vì các phần tử của tập được xem là có nhãn riêng.

## 6. Mối liên hệ giữa hai loại phân hoạch

Một phân hoạch tập hợp thành \(k\) khối sẽ tạo ra một phân hoạch số nguyên của \(n\): lấy kích thước của từng khối rồi sắp các kích thước theo thứ tự giảm dần. Ví dụ:

\[
\{\{1,4\},\{2\},\{3,5,6\}\}
\quad\longrightarrow\quad
(3,2,1).
\]

Tuy nhiên, nhiều phân hoạch tập hợp khác nhau có thể có cùng dãy kích thước khối. Vì vậy, chỉ biết phân hoạch số nguyên của \(n\) chưa đủ để xác định một phân hoạch tập hợp cụ thể.

Ta có thể dùng phân hoạch số nguyên để nhóm các trường hợp khi tính \(S(n,k)\). Giả sử \(\lambda\) là một phân hoạch số nguyên của \(n\) có đúng \(k\) phần. Gọi \(m_s(\lambda)\) là số lần kích thước \(s\) xuất hiện trong \(\lambda\). Số phân hoạch tập hợp có các kích thước khối đúng theo \(\lambda\) là:

\[
\frac{n!}{
  \left(\prod_{i=1}^{k}\lambda_i!\right)
  \left(\prod_{s\geq1}m_s(\lambda)!\right)
}.
\]

Thừa số \(\lambda_i!\) loại bỏ thứ tự bên trong từng khối. Thừa số \(m_s(\lambda)!\) loại bỏ việc hoán đổi các khối có cùng kích thước. Do đó:

\[
\boxed{
S(n,k)=
\sum_{\substack{\lambda\vdash n\\\text{có }k\text{ phần}}}
\frac{n!}{
  \left(\prod_i\lambda_i!\right)
  \left(\prod_{s\geq1}m_s(\lambda)!\right)
}
}.
\]

Ví dụ với \(n=4,k=2\), có hai phân hoạch số nguyên của 4 thành hai phần:

- \((3,1)\): số cách chia tập thành một khối 3 phần tử và một khối 1 phần tử là \(4!/(3!1!)=4\).
- \((2,2)\): số cách chia thành hai khối 2 phần tử là \(4!/(2!2!2!)=3\); thừa số \(2!\) cuối cùng loại bỏ việc đổi chỗ hai khối.

Vì thế \(S(4,2)=4+3=7\), khớp với truy hồi Stirling.

## 7. Tính toán bằng quy hoạch động

### Đếm phân hoạch số nguyên

Ta có thể tính \(p(n)\) bằng quy hoạch động. Gọi *dp[t]* là số phân hoạch của \(t\) chỉ sử dụng các phần không vượt quá giá trị *part* đang xét. Khởi tạo *dp[0] = 1*. Khi thêm một loại phần có giá trị *part*, duyệt tổng tăng dần để cho phép sử dụng phần đó nhiều lần:

~~~python
def integer_partition_count(n):
    if n < 0:
        raise ValueError("n must be non-negative")

    dp = [0] * (n + 1)
    dp[0] = 1

    for part in range(1, n + 1):
        for total in range(part, n + 1):
            dp[total] += dp[total - part]

    return dp[n]


print(integer_partition_count(5))  # 7
~~~

Vòng lặp *part* ở bên ngoài bảo đảm mỗi tập phần được xét theo một thứ tự chuẩn, nhờ đó không đếm các hoán đổi thứ tự như những kết quả mới. Thuật toán dùng \(O(n)\) bộ nhớ và \(O(n^2)\) phép cập nhật.

### Đếm phân hoạch tập hợp thành đúng k khối

Dùng truy hồi Stirling, ta chỉ cần lưu hàng giá trị hiện tại:

~~~python
def stirling_second_kind(n, k):
    if n < 0 or k < 0 or k > n:
        return 0
    if n == 0:
        return 1
    if k == 0:
        return 0

    dp = [0] * (k + 1)
    dp[0] = 1

    for size in range(1, n + 1):
        next_dp = [0] * (k + 1)
        for blocks in range(1, min(size, k) + 1):
            next_dp[blocks] = (
                blocks * dp[blocks] + dp[blocks - 1]
            )
        dp = next_dp

    return dp[k]


print(stirling_second_kind(4, 2))  # 7
~~~

Thuật toán có thời gian \(O(nk)\) và bộ nhớ \(O(k)\). Nếu cần số Bell \(B_n\), có thể tính các giá trị \(S(n,k)\) cho \(0\leq k\leq n\) rồi cộng chúng lại.

## 8. Chọn đúng mô hình khi giải bài toán

| Câu hỏi của bài toán | Mô hình phù hợp | Đại lượng thường dùng |
|---|---|---|
| Chia một số thành tổng các số dương, không quan tâm thứ tự số hạng | Phân hoạch số nguyên | \(p(n)\) |
| Chia \(n\) đối tượng phân biệt thành đúng \(k\) nhóm không rỗng, nhóm không có nhãn | Phân hoạch tập hợp | \(S(n,k)\) |
| Chia \(n\) đối tượng thành số nhóm bất kỳ, các nhóm không có nhãn | Phân hoạch tập hợp | \(B_n\) |
| Phân phối đối tượng vào \(k\) hộp có nhãn, hộp được phép rỗng | Hàm từ tập \(n\) phần tử đến tập \(k\) phần tử | \(k^n\) |
| Phân phối vào \(k\) hộp có nhãn và không hộp nào rỗng | Hàm toàn ánh | \(k!S(n,k)\) |

Hai trường hợp hộp có nhãn cần được phân biệt với phân hoạch tập hợp. Nếu các hộp không có nhãn, đổi tên hai hộp không tạo ra cách chia mới; khi đó số cách chia thành \(k\) nhóm không rỗng là \(S(n,k)\).

Trong khoa học máy tính, phân hoạch tập hợp còn xuất hiện khi chia các phần tử theo quan hệ tương đương. Mỗi lớp tương đương là một khối; các lớp tạo thành một phân hoạch của tập ban đầu. Ví dụ, khi gom các chuỗi theo cùng một giá trị chuẩn hóa, mỗi nhóm chuỗi có cùng giá trị chuẩn hóa tạo thành một khối.

## 9. Lỗi thường gặp và cách kiểm tra

- **Nhầm phân hoạch với composition:** phân hoạch không xét thứ tự các phần; composition có xét thứ tự.
- **Nhầm số Stirling với số Bell:** \(S(n,k)\) cố định số khối, còn \(B_n\) cộng qua mọi số khối.
- **Xem các khối có nhãn:** trong \(S(n,k)\), đổi chỗ các khối không tạo ra phân hoạch mới.
- **Cho phép khối rỗng:** định nghĩa phân hoạch tập hợp yêu cầu mọi khối đều không rỗng.
- **Đếm trùng khi các khối có cùng kích thước:** khi đếm theo kích thước khối, phải chia cho \(m_s!\) đối với mỗi kích thước \(s\) lặp lại.
- **Sai thứ tự vòng lặp quy hoạch động:** khi đếm phân hoạch số nguyên, cần kiểm soát thứ tự cập nhật để không biến bài toán thành đếm các dãy có thứ tự.

Một số kiểm tra nhanh hữu ích:

\[
S(n,1)=1,\qquad S(n,n)=1,\qquad
B_n=\sum_{k=0}^{n}S(n,k).
\]

Với phân hoạch số nguyên, luôn có \(p(0)=1\), \(p(1)=1\), \(p(2)=2\), \(p(3)=3\), \(p(4)=5\), \(p(5)=7\). Các giá trị nhỏ này giúp phát hiện lỗi trong chương trình hoặc phép tính tay.

## 10. Bài tập tự kiểm tra

**Bài 1.** Liệt kê tất cả phân hoạch số nguyên của 4 và xác định \(p(4)\).

**Đáp án:** \(4\), \(3+1\), \(2+2\), \(2+1+1\), \(1+1+1+1\). Do đó \(p(4)=5\).

**Bài 2.** Có bao nhiêu cách chia tập \(\{a,b,c,d,e\}\) thành đúng hai khối không rỗng?

**Đáp án:**

\[
S(5,2)=2S(4,2)+S(4,1)=2\cdot7+1=15.
\]

**Bài 3.** Có bao nhiêu cách chia tập bốn phần tử thành số nhóm bất kỳ?

**Đáp án:**

\[
B_4=S(4,1)+S(4,2)+S(4,3)+S(4,4)
=1+7+6+1=15.
\]

**Bài 4.** Có bao nhiêu cách phân phối bốn đối tượng phân biệt vào hai hộp có nhãn sao cho cả hai hộp đều có ít nhất một đối tượng?

**Đáp án:** Số cách là \(2!S(4,2)=2\cdot7=14\). Mỗi phân hoạch không gắn nhãn có hai cách gán hai khối vào hai hộp có nhãn.

**Bài 5.** Một phân hoạch tập hợp có kích thước khối là \((2,2,1)\). Có bao nhiêu phân hoạch của tập \(\{1,2,3,4,5\}\) có đúng các kích thước khối này?

**Đáp án:**

\[
\frac{5!}{2!\,2!\,1!\,2!}=15.
\]

Thừa số \(2!\) cuối cùng loại bỏ việc đổi chỗ hai khối cùng có kích thước 2.

Khi giải các bài toán này, hãy xác định rõ đối tượng được chia, các phần có được gắn nhãn hay không, thứ tự có quan trọng hay không và có cho phép phần rỗng hay không. Những quyết định mô hình hóa đó xác định công thức đếm cần sử dụng.
