# Tam giác Pascal và các đồng nhất thức tổ hợp

Tam giác Pascal là cách sắp xếp các hệ số nhị thức thành một bảng tam giác. Mỗi hàng biểu diễn các hệ số trong khai triển nhị thức Newton, còn mỗi phần tử bên trong bằng tổng của hai phần tử nằm ngay phía trên. Quy luật đơn giản này tạo ra nhiều đồng nhất thức tổ hợp quan trọng, dùng để đếm tập con, phân chia nhóm, chọn đối tượng từ các tập rời nhau và chứng minh công thức tổng.

Trong tổ hợp, một đồng nhất thức có thể được chứng minh bằng biến đổi đại số hoặc bằng cách đếm cùng một tập đối tượng theo hai cách. Cách chứng minh thứ hai thường làm rõ vì sao hai biểu thức bằng nhau và giúp phát hiện lỗi mô hình hóa.

Bài học thuộc chương **Tổ hợp nâng cao** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Định nghĩa hệ số nhị thức và đọc đúng hàng, cột trong tam giác Pascal.
- Xây dựng tam giác Pascal từ các điều kiện biên và quy tắc cộng hai phần tử phía trên.
- Chứng minh công thức truy hồi Pascal bằng lập luận chọn hoặc không chọn một phần tử cố định.
- Vận dụng tính đối xứng và các đồng nhất thức tổng của hệ số nhị thức.
- Chứng minh đồng nhất thức “gậy khúc côn cầu”, tổng có trọng số và tổng bình phương.
- Giải thích đồng nhất thức Vandermonde bằng cách chia một tập thành hai phần.
- Liên hệ tam giác Pascal với khai triển nhị thức Newton.
- Cài đặt cách sinh tam giác Pascal và phân tích chi phí tính toán.

## 1. Hệ số nhị thức

Với số nguyên \(n\geq0\) và \(0\leq k\leq n\), **hệ số nhị thức** \(\binom nk\) là số cách chọn \(k\) phần tử từ một tập có \(n\) phần tử, khi thứ tự chọn không quan trọng.

Công thức:

\[
\boxed{\binom nk=\frac{n!}{k!(n-k)!}}
\]

trong đó:

\[
n!=1\cdot2\cdot3\cdots n,\qquad 0!=1.
\]

Ví dụ, số cách chọn 2 người từ 5 người là:

\[
\binom52=\frac{5!}{2!3!}=10.
\]

Mỗi nhóm 2 người được tính đúng một lần, không phân biệt thứ tự hai người được chọn.

### 1.1. Các trường hợp biên

Có đúng một cách chọn không phần tử nào từ tập \(n\) phần tử:

\[
\boxed{\binom n0=1.}
\]

Cũng có đúng một cách chọn tất cả \(n\) phần tử:

\[
\boxed{\binom nn=1.}
\]

Nếu \(k>n\) hoặc \(k<0\), không thể chọn \(k\) phần tử theo nghĩa tổ hợp thông thường. Ta quy ước:

\[
\binom nk=0\qquad\text{khi }k<0\text{ hoặc }k>n.
\]

Quy ước này giúp viết các công thức tổng và công thức truy hồi gọn hơn mà không phải tách quá nhiều trường hợp biên.

### 1.2. Ý nghĩa của chỉ số hàng và cột

Trong tam giác Pascal:

- Hàng \(n\) chứa các hệ số \(\binom n0,\binom n1,\ldots,\binom nn\).
- Cột \(k\) chứa các hệ số \(\binom nk\) khi \(n\geq k\).
- Hàng \(n\) có đúng \(n+1\) phần tử.

Ví dụ, hàng 4 là:

\[
\binom40,\binom41,\binom42,\binom43,\binom44
=1,4,6,4,1.
\]

Cần phân biệt chỉ số hàng \(n\) với chỉ số cột \(k\). Phần tử ở hàng 4, cột 2 là \(\binom42=6\), nghĩa là có 6 cách chọn 2 phần tử từ 4 phần tử.

## 2. Xây dựng tam giác Pascal

Tam giác Pascal bắt đầu từ hàng 0. Hai đầu mỗi hàng đều bằng 1. Mỗi phần tử bên trong là tổng của hai phần tử liền kề ở hàng phía trên.

~~~text
                         1                    n = 0
                       1   1                  n = 1
                     1   2   1                n = 2
                   1   3   3   1              n = 3
                 1   4   6   4   1            n = 4
               1   5  10  10   5   1          n = 5
             1   6  15  20  15   6   1        n = 6
~~~

Ví dụ, hàng 5 được tạo từ hàng 4:

- Hai phần tử đầu và cuối vẫn là 1.
- Phần tử thứ nhất bên trong là \(1+4=5\).
- Phần tử tiếp theo là \(4+6=10\).
- Phần tử giữa là \(6+4=10\).
- Các phần tử còn lại đối xứng.

Vì vậy hàng 5 là:

\[
1,5,10,10,5,1.
\]

### 2.1. Quy tắc truy hồi Pascal

Với \(n\geq1\) và \(1\leq k\leq n-1\):

\[
\boxed{
\binom nk=\binom{n-1}{k-1}+\binom{n-1}{k}.
}
\]

Cùng với các điều kiện biên:

\[
\binom n0=\binom nn=1,
\]

quy tắc này xác định toàn bộ tam giác Pascal.

### 2.2. Chứng minh bằng cách chia hai trường hợp

Giả sử có tập \(U\) gồm \(n\) phần tử. Ta muốn chọn một tập con \(S\) có \(k\) phần tử.

Chọn trước một phần tử đặc biệt \(x\in U\). Mỗi tập con \(S\) thuộc đúng một trong hai trường hợp rời nhau:

1. **Có chứa \(x\):** đã chọn \(x\), nên cần chọn thêm \(k-1\) phần tử từ \(n-1\) phần tử còn lại. Có:
   \[
   \binom{n-1}{k-1}
   \]
   cách.
2. **Không chứa \(x\):** chọn cả \(k\) phần tử từ \(n-1\) phần tử còn lại. Có:
   \[
   \binom{n-1}{k}
   \]
   cách.

Hai trường hợp không giao nhau và bao phủ mọi tập con có \(k\) phần tử. Theo nguyên lý cộng:

\[
\binom nk
=\binom{n-1}{k-1}+\binom{n-1}{k}.
\]

Đây là một chứng minh tổ hợp: hai vế đếm cùng một tập đối tượng bằng hai cách phân loại.

### 2.3. Kiểm tra bằng công thức giai thừa

Với \(1\leq k\leq n-1\), ta có:

\[
\begin{aligned}
\binom{n-1}{k-1}+\binom{n-1}{k}
&=\frac{(n-1)!}{(k-1)!(n-k)!}
+\frac{(n-1)!}{k!(n-k-1)!}\\
&=\frac{k(n-1)!}{k!(n-k)!}
+\frac{(n-k)(n-1)!}{k!(n-k)!}\\
&=\frac{n(n-1)!}{k!(n-k)!}\\
&=\frac{n!}{k!(n-k)!}\\
&=\binom nk.
\end{aligned}
\]

Cách chứng minh đại số xác nhận cùng công thức. Chứng minh tổ hợp giải thích ý nghĩa đếm của phép cộng hai phần tử phía trên.

### 2.4. Tại sao hai cạnh luôn là 1?

Ở cột đầu, \(k=0\), chỉ có một cách chọn tập rỗng. Ở cột cuối, \(k=n\), chỉ có một cách chọn toàn bộ tập.

Do đó:

\[
\binom n0=\binom nn=1.
\]

Hai cạnh của tam giác đều là các số 1.

## 3. Tính đối xứng của tam giác Pascal

Một tính chất dễ nhận ra là mỗi hàng đối xứng qua phần tử chính giữa:

\[
1,5,10,10,5,1.
\]

Đồng nhất thức tương ứng là:

\[
\boxed{\binom nk=\binom n{n-k}.}
\]

### 3.1. Chứng minh bằng công thức

Từ công thức giai thừa:

\[
\begin{aligned}
\binom n{n-k}
&=\frac{n!}{(n-k)!(n-(n-k))!}\\
&=\frac{n!}{(n-k)!k!}\\
&=\binom nk.
\end{aligned}
\]

### 3.2. Chứng minh bằng phép lấy phần bù

Cho tập \(U\) có \(n\) phần tử. Mỗi tập con \(S\subseteq U\) có \(k\) phần tử tương ứng duy nhất với phần bù:

\[
U\setminus S,
\]

có \(n-k\) phần tử.

Phép lấy phần bù là một song ánh giữa tập các tập con có \(k\) phần tử và tập các tập con có \(n-k\) phần tử. Vì hai tập đối tượng có cùng số phần tử:

\[
\binom nk=\binom n{n-k}.
\]

Chứng minh này cho thấy tính đối xứng xuất phát từ một tương ứng một-một giữa các cách chọn.

### 3.3. Hệ quả về vị trí phần tử giữa

Nếu \(n\) chẵn, hàng \(n\) có một phần tử chính giữa tại \(k=n/2\). Nếu \(n\) lẻ, hàng có hai phần tử chính giữa bằng nhau.

Ví dụ:

- Hàng 4: \(1,4,6,4,1\), có một phần tử giữa là 6.
- Hàng 5: \(1,5,10,10,5,1\), có hai phần tử giữa cùng bằng 10.

Tính đối xứng giúp kiểm tra nhanh kết quả khi xây dựng tam giác Pascal hoặc tính hệ số nhị thức.

## 4. Tổng các phần tử của một hàng

Một đồng nhất thức cơ bản là:

\[
\boxed{
\sum_{k=0}^{n}\binom nk=2^n.
}
\]

### 4.1. Chứng minh bằng cách đếm tập con

Cho tập \(U\) có \(n\) phần tử.

Mỗi phần tử có hai lựa chọn độc lập: được đưa vào tập con hoặc không được đưa vào. Vì vậy số tập con của \(U\) là:

\[
2^n.
\]

Mặt khác, ta có thể phân loại các tập con theo kích thước:

- Có \(\binom n0\) tập con kích thước 0.
- Có \(\binom n1\) tập con kích thước 1.
- ...
- Có \(\binom nn\) tập con kích thước \(n\).

Các nhóm này rời nhau và bao phủ mọi tập con. Theo nguyên lý cộng:

\[
2^n=\binom n0+\binom n1+\cdots+\binom nn.
\]

Do đó:

\[
\sum_{k=0}^{n}\binom nk=2^n.
\]

### 4.2. Chứng minh bằng khai triển nhị thức

Theo định lý nhị thức Newton:

\[
(x+y)^n=\sum_{k=0}^{n}\binom nk x^{n-k}y^k.
\]

Thay \(x=1,y=1\):

\[
2^n=(1+1)^n
=\sum_{k=0}^{n}\binom nk.
\]

Hai cách chứng minh cùng cho kết quả: một cách dựa trên đếm tập con, một cách dựa trên khai triển đại số.

### 4.3. Ví dụ

Tổng hàng 5 của tam giác Pascal là:

\[
1+5+10+10+5+1=32=2^5.
\]

Tổng hàng 8 là:

\[
\sum_{k=0}^{8}\binom8k=2^8=256.
\]

Đồng nhất thức này là cách kiểm tra nhanh một hàng Pascal đã được tính đúng hay chưa.

## 5. Tổng luân phiên dấu

Một đồng nhất thức khác là:

\[
\boxed{
\sum_{k=0}^{n}(-1)^k\binom nk=0
\quad\text{khi }n\geq1.
}
\]

Với \(n=0\), tổng bằng 1.

### 5.1. Chứng minh bằng nhị thức Newton

Thay \(x=1,y=-1\) vào khai triển nhị thức:

\[
(1-1)^n
=\sum_{k=0}^{n}\binom nk(-1)^k.
\]

Với \(n\geq1\), vế trái bằng 0. Vì vậy:

\[
\sum_{k=0}^{n}(-1)^k\binom nk=0.
\]

### 5.2. Số tập con có kích thước chẵn và lẻ

Gọi \(E\) là số tập con có kích thước chẵn và \(O\) là số tập con có kích thước lẻ của tập \(n\) phần tử.

Ta có:

\[
E+O=2^n
\]

vì tổng số tập con là \(2^n\).

Từ tổng luân phiên dấu:

\[
E-O=0
\]

khi \(n\geq1\), bởi mỗi tập con kích thước chẵn đóng góp \(+1\), còn mỗi tập con kích thước lẻ đóng góp \(-1\).

Giải hệ:

\[
\boxed{E=O=2^{n-1}\quad(n\geq1).}
\]

Ví dụ, với tập có 4 phần tử, có \(2^3=8\) tập con kích thước chẵn và 8 tập con kích thước lẻ.

## 6. Tổng có trọng số của hàng Pascal

Một đồng nhất thức hữu ích khác là:

\[
\boxed{
\sum_{k=0}^{n}k\binom nk=n2^{n-1}
\quad(n\geq1).
}
\]

Số hạng \(k\) là trọng số của số tập con có kích thước \(k\).

### 6.1. Chứng minh bằng cách đếm cặp

Xét tập \(U\) có \(n\) phần tử. Đếm các cặp có thứ tự \((S,x)\) sao cho:

\[
S\subseteq U,\qquad x\in S.
\]

**Cách 1: chọn tập con trước.**

Nếu \(S\) có \(k\) phần tử, có \(\binom nk\) cách chọn \(S\), rồi có \(k\) cách chọn \(x\in S\). Tổng số cặp là:

\[
\sum_{k=0}^{n}k\binom nk.
\]

**Cách 2: chọn phần tử được đánh dấu trước.**

Có \(n\) cách chọn \(x\in U\). Sau khi chọn \(x\), mỗi phần tử còn lại có thể có hoặc không thuộc \(S\), nên có \(2^{n-1}\) cách chọn \(S\) chứa \(x\).

Tổng số cặp là:

\[
n2^{n-1}.
\]

Hai cách đếm cùng một tập cặp, do đó:

\[
\sum_{k=0}^{n}k\binom nk=n2^{n-1}.
\]

### 6.2. Ví dụ

Với \(n=4\):

\[
\begin{aligned}
&0\binom40+1\binom41+2\binom42
+3\binom43+4\binom44\\
&=0+4+12+12+4=32.
\end{aligned}
\]

Công thức cho:

\[
4\cdot2^3=32.
\]

Đồng nhất thức này cũng cho biết tổng kích thước của tất cả tập con của một tập \(n\) phần tử.

## 7. Đồng nhất thức “gậy khúc côn cầu”

Trong tam giác Pascal, tổng các phần tử trên một đường chéo xiên có thể bằng một phần tử ở cuối đường chéo đó. Hình dạng các số trên đường chéo gợi liên tưởng đến cán và lưỡi gậy khúc côn cầu, nên đồng nhất thức có tên **hockey-stick identity**.

Với \(0\leq r\leq n\):

\[
\boxed{
\sum_{k=r}^{n}\binom kr
=\binom{n+1}{r+1}.
}
\]

### 7.1. Ví dụ

Với \(r=2,n=5\):

\[
\begin{aligned}
\binom22+\binom32+\binom42+\binom52
&=1+3+6+10\\
&=20\\
&=\binom63.
\end{aligned}
\]

### 7.2. Chứng minh bằng cách chọn phần tử lớn nhất

Xét tập:

\[
U=\{1,2,\ldots,n+1\}.
\]

Ta cần đếm số tập con có \(r+1\) phần tử. Có:

\[
\binom{n+1}{r+1}
\]

cách chọn.

Bây giờ phân loại các tập con theo phần tử lớn nhất của chúng. Nếu phần tử lớn nhất là \(k+1\), thì \(r\) phần tử còn lại phải được chọn từ:

\[
\{1,2,\ldots,k\}.
\]

Có:

\[
\binom kr
\]

cách chọn các phần tử còn lại.

Phần tử lớn nhất có thể nhận các giá trị \(r+1,r+2,\ldots,n+1\), tương ứng với \(k=r,r+1,\ldots,n\). Các trường hợp này rời nhau và bao phủ mọi tập con kích thước \(r+1\).

Do đó:

\[
\binom{n+1}{r+1}
=\sum_{k=r}^{n}\binom kr.
\]

### 7.3. Liên hệ với quy tắc Pascal

Từ công thức Pascal:

\[
\binom{k+1}{r+1}
=\binom k{r+1}+\binom kr.
\]

Suy ra:

\[
\binom kr
=\binom{k+1}{r+1}-\binom k{r+1}.
\]

Cộng từ \(k=r\) đến \(n\), các số hạng ở giữa triệt tiêu theo kiểu tổng rút gọn:

\[
\sum_{k=r}^{n}\binom kr
=\binom{n+1}{r+1}-\binom r{r+1}.
\]

Vì \(\binom r{r+1}=0\), ta thu được công thức gậy khúc côn cầu.

## 8. Đồng nhất thức Vandermonde

Cho hai tập rời nhau \(A,B\) có lần lượt \(m,n\) phần tử. Số cách chọn \(r\) phần tử từ hợp \(A\cup B\) là:

\[
\binom{m+n}{r}.
\]

Ta cũng có thể phân loại theo số phần tử được chọn từ \(A\).

Nếu chọn \(k\) phần tử từ \(A\), ta phải chọn \(r-k\) phần tử từ \(B\). Số cách là:

\[
\binom mk\binom n{r-k}.
\]

Cộng tất cả khả năng:

\[
\boxed{
\binom{m+n}{r}
=\sum_{k=0}^{r}\binom mk\binom n{r-k}.
}
\]

Theo quy ước hệ số nhị thức bằng 0 ngoài miền hợp lệ, công thức vẫn đúng khi \(k>m\) hoặc \(r-k>n\).

### 8.1. Ví dụ

Có hai nhóm người rời nhau, nhóm thứ nhất có 4 người và nhóm thứ hai có 3 người. Số cách chọn 3 người từ tổng cộng 7 người là:

\[
\binom73=35.
\]

Phân loại theo số người được chọn từ nhóm thứ nhất:

\[
\begin{aligned}
\binom73
&=\binom40\binom33
+\binom41\binom32\\
&\quad+\binom42\binom31
+\binom43\binom30\\
&=1+12+18+4\\
&=35.
\end{aligned}
\]

### 8.2. Chứng minh bằng khai triển nhị thức

Ta có:

\[
(1+x)^m(1+x)^n=(1+x)^{m+n}.
\]

Khai triển hai thừa số ở vế trái:

\[
\left(\sum_{k=0}^{m}\binom mkx^k\right)
\left(\sum_{j=0}^{n}\binom njx^j\right).
\]

Hệ số của \(x^r\) trong tích là:

\[
\sum_{k=0}^{r}\binom mk\binom n{r-k}.
\]

Hệ số của \(x^r\) ở vế phải là \(\binom{m+n}{r}\). So sánh hệ số, ta thu được đồng nhất thức Vandermonde.

## 9. Tổng bình phương hệ số nhị thức

Một công thức quan trọng là:

\[
\boxed{
\sum_{k=0}^{n}\binom nk^2=\binom{2n}{n}.
}
\]

### 9.1. Chứng minh bằng cách chia tập thành hai phần

Cho hai tập rời nhau \(A,B\), mỗi tập có \(n\) phần tử. Hợp \(A\cup B\) có \(2n\) phần tử.

Ta muốn chọn \(n\) phần tử từ hợp. Có:

\[
\binom{2n}{n}
\]

cách.

Phân loại theo số phần tử được chọn từ \(A\). Nếu chọn \(k\) phần tử từ \(A\), ta phải chọn \(n-k\) phần tử từ \(B\). Số cách là:

\[
\binom nk\binom n{n-k}.
\]

Theo tính đối xứng:

\[
\binom n{n-k}=\binom nk.
\]

Vì vậy số cách trong trường hợp này là \(\binom nk^2\). Cộng theo mọi \(k\):

\[
\binom{2n}{n}
=\sum_{k=0}^{n}\binom nk^2.
\]

### 9.2. Ví dụ

Với \(n=3\), hàng 3 là \(1,3,3,1\). Tổng bình phương:

\[
1^2+3^2+3^2+1^2=20.
\]

Mặt khác:

\[
\binom63=20.
\]

Hai vế bằng nhau.

## 10. Đồng nhất thức liền kề

Hai hệ số nhị thức ở cùng hàng và ở hai cột liên tiếp có quan hệ:

\[
\boxed{
\binom n{k+1}
=\binom nk\frac{n-k}{k+1}
}
\]

với \(0\leq k<n\).

Chứng minh từ công thức giai thừa:

\[
\begin{aligned}
\frac{\binom n{k+1}}{\binom nk}
&=
\frac{n!}{(k+1)!(n-k-1)!}
\cdot
\frac{k!(n-k)!}{n!}\\
&=\frac{n-k}{k+1}.
\end{aligned}
\]

Do đó:

\[
\binom n{k+1}
=\binom nk\frac{n-k}{k+1}.
\]

Công thức này cho phép sinh các phần tử liên tiếp trong một hàng mà không cần tính lại hai giai thừa lớn ở mỗi cột.

Ví dụ, hàng 6 bắt đầu bằng:

\[
\binom60=1.
\]

Từ đó:

\[
\binom61=1\cdot\frac61=6,
\]

\[
\binom62=6\cdot\frac52=15,
\]

\[
\binom63=15\cdot\frac43=20.
\]

Các phần tử còn lại lấy theo tính đối xứng:

\[
1,6,15,20,15,6,1.
\]

Trong cài đặt số nguyên, cần thực hiện phép nhân và chia theo cách tránh sai số số thực; biểu thức cuối cùng luôn là số nguyên, nhưng phép chia trung gian cần được xử lý cẩn thận.

## 11. Định lý nhị thức Newton

Định lý nhị thức Newton liên hệ hệ số nhị thức với khai triển lũy thừa của tổng hai số hạng:

\[
\boxed{
(x+y)^n
=\sum_{k=0}^{n}\binom nk x^{n-k}y^k.
}
\]

Ví dụ:

\[
(x+y)^3=x^3+3x^2y+3xy^2+y^3.
\]

Các hệ số \(1,3,3,1\) chính là hàng 3 của tam giác Pascal.

### 11.1. Giải thích bằng cách chọn thừa số

Viết:

\[
(x+y)^n=(x+y)(x+y)\cdots(x+y)
\]

với \(n\) thừa số.

Khi khai triển, mỗi số hạng được tạo bằng cách chọn \(x\) hoặc \(y\) từ từng thừa số.

Để thu được đơn thức \(x^{n-k}y^k\), ta phải chọn \(y\) ở đúng \(k\) trong \(n\) thừa số, và chọn \(x\) ở các thừa số còn lại.

Số cách chọn vị trí cho \(k\) chữ \(y\) là:

\[
\binom nk.
\]

Vì vậy hệ số của \(x^{n-k}y^k\) là \(\binom nk\).

### 11.2. Ví dụ khai triển

Với \(n=4\):

\[
\begin{aligned}
(x+y)^4
&=\binom40x^4+\binom41x^3y
+\binom42x^2y^2\\
&\quad+\binom43xy^3+\binom44y^4\\
&=x^4+4x^3y+6x^2y^2+4xy^3+y^4.
\end{aligned}
\]

Hệ số của mỗi đơn thức được đọc trực tiếp từ hàng 4 của tam giác Pascal.

### 11.3. Một số hệ quả

Thay \(x=1,y=1\):

\[
\sum_{k=0}^{n}\binom nk=2^n.
\]

Thay \(x=1,y=-1\):

\[
\sum_{k=0}^{n}(-1)^k\binom nk=0
\quad(n\geq1).
\]

Thay \(x=1,y=t\):

\[
(1+t)^n=\sum_{k=0}^{n}\binom nk t^k.
\]

Lấy đạo hàm theo \(t\) rồi đặt \(t=1\) cho tổng có trọng số:

\[
\sum_{k=0}^{n}k\binom nk=n2^{n-1}.
\]

Các đồng nhất thức của những phần trước vì thế đều liên hệ với cùng một khai triển.

## 12. Sinh tam giác Pascal bằng thuật toán

Có thể xây dựng tam giác Pascal trực tiếp từ quy tắc truy hồi, không cần tính giai thừa.

### 12.1. Thuật toán tạo toàn bộ các hàng

Với mỗi hàng \(n\):

- Đặt phần tử đầu và cuối bằng 1.
- Với mỗi cột bên trong \(k\), cộng hai phần tử phía trên:
  \[
  P[n][k]=P[n-1][k-1]+P[n-1][k].
  \]

Mã giả:

~~~text
pascalTriangle(N):
    triangle = [[1]]

    for n = 1 to N:
        previous = triangle[n - 1]
        current = array of length n + 1

        current[0] = 1
        current[n] = 1

        for k = 1 to n - 1:
            current[k] = previous[k - 1] + previous[k]

        append current to triangle

    return triangle
~~~

Thuật toán tạo các hàng từ 0 đến \(N\).

### 12.2. Cài đặt Python

~~~python
def pascal_triangle(n):
    triangle = [[1]]

    for row_index in range(1, n + 1):
        previous = triangle[-1]
        current = [1]

        for column in range(1, row_index):
            current.append(
                previous[column - 1] + previous[column]
            )

        current.append(1)
        triangle.append(current)

    return triangle


for row in pascal_triangle(5):
    print(row)
~~~

Kết quả:

~~~text
[1]
[1, 1]
[1, 2, 1]
[1, 3, 3, 1]
[1, 4, 6, 4, 1]
[1, 5, 10, 10, 5, 1]
~~~

### 12.3. Phân tích độ phức tạp

Hàng \(n\) có \(n+1\) phần tử. Để tạo tất cả các hàng từ 0 đến \(N\), tổng số phần tử được tính là:

\[
1+2+\cdots+(N+1)
=\frac{(N+1)(N+2)}2.
\]

Vì vậy:

- Thời gian thực hiện phép cộng là \(O(N^2)\).
- Bộ nhớ lưu toàn bộ tam giác là \(O(N^2)\).

Đây là phân tích theo số phép toán số học. Các hệ số nhị thức có thể rất lớn, nên nếu dùng số nguyên độ dài tùy ý, chi phí thực tế của mỗi phép cộng còn phụ thuộc số bit của các số được lưu.

### 12.4. Chỉ lưu một hàng

Nếu chỉ cần hàng thứ \(N\), không cần giữ toàn bộ tam giác. Có thể cập nhật một mảng theo thứ tự cột giảm dần:

~~~python
def pascal_row(n):
    row = [1]

    for i in range(1, n + 1):
        row.append(1)

        for j in range(i - 1, 0, -1):
            row[j] += row[j - 1]

    return row


print(pascal_row(5))
~~~

Kết quả:

~~~text
[1, 5, 10, 10, 5, 1]
~~~

Phải cập nhật từ phải sang trái. Nếu cập nhật từ trái sang phải, giá trị vừa được cập nhật có thể bị dùng lại trong cùng một lượt, làm sai công thức Pascal.

Cách này dùng \(O(N)\) ô nhớ và \(O(N^2)\) phép cộng để tạo hàng \(N\).

## 13. Chọn cách chứng minh đồng nhất thức tổ hợp

Một đẳng thức giữa các biểu thức chứa hệ số nhị thức có thể được chứng minh theo nhiều cách. Việc chọn phương pháp phù hợp giúp lời giải dễ hiểu và ít sai sót.

### 13.1. Chứng minh đại số

Dùng công thức giai thừa:

\[
\binom nk=\frac{n!}{k!(n-k)!}.
\]

Phương pháp này thích hợp khi biểu thức có ít hệ số nhị thức và có thể rút gọn trực tiếp.

Ví dụ, chứng minh tính đối xứng:

\[
\binom nk=\binom n{n-k}.
\]

### 13.2. Chứng minh tổ hợp bằng đếm hai cách

Xác định một tập đối tượng cụ thể, sau đó đếm tập đó theo hai cách khác nhau.

Ví dụ:

- \(\sum_k\binom nk=2^n\): đếm mọi tập con theo kích thước hoặc theo quyết định chọn/không chọn từng phần tử.
- \(\sum_k k\binom nk=n2^{n-1}\): đếm các cặp gồm một tập con và một phần tử được đánh dấu trong tập con.
- Đồng nhất thức Vandermonde: đếm cách chọn \(r\) phần tử từ hợp của hai tập rời nhau theo số phần tử lấy từ tập thứ nhất.

Đây thường là cách chứng minh giàu ý nghĩa nhất vì mỗi số hạng có diễn giải đếm rõ ràng.

### 13.3. Chứng minh bằng khai triển nhị thức

Nếu đồng nhất thức liên quan đến tổng hệ số, dấu luân phiên hoặc hệ số của một lũy thừa, khai triển nhị thức Newton thường ngắn gọn.

Có thể so sánh hệ số của cùng một lũy thừa trong hai biểu thức bằng nhau để suy ra đồng nhất thức.

### 13.4. Chứng minh bằng quy nạp

Nếu công thức liên hệ hàng \(n\) với hàng \(n-1\), quy tắc Pascal có thể tạo bước quy nạp tự nhiên.

Một chứng minh quy nạp cần:

1. Nêu mệnh đề cần chứng minh và miền chỉ số.
2. Kiểm tra trường hợp cơ sở.
3. Giả sử mệnh đề đúng ở chỉ số \(n\).
4. Dùng công thức truy hồi hoặc biến đổi để chứng minh tại \(n+1\).
5. Kết luận mệnh đề đúng trên toàn miền.

Không được bỏ qua trường hợp cơ sở hoặc sử dụng một hệ số ngoài miền hợp lệ.

## 14. Những lỗi thường gặp

**Nhầm hàng với cột.** \(\binom nk\) nằm ở hàng \(n\), cột \(k\); hàng \(n\) có \(n+1\) phần tử.

**Đánh chỉ số hàng đầu tiên là 1.** Trong quy ước của tam giác Pascal ở bài học này, hàng đầu tiên là hàng 0 và chỉ có một phần tử 1.

**Quên hai điều kiện biên.** Công thức truy hồi chỉ áp dụng cho các cột bên trong; hai đầu hàng luôn bằng 1.

**Đảo vị trí hai hệ số trong quy tắc Pascal.** Phần tử \(\binom nk\) bằng \(\binom{n-1}{k-1}+\binom{n-1}{k}\), tức phần tử phía trên bên trái và phía trên bên phải.

**Nhầm tổ hợp với chỉnh hợp.** \(\binom nk\) đếm cách chọn không xét thứ tự. Nếu thứ tự quan trọng, cần dùng một mô hình đếm khác.

**Quên tính đối xứng.** Có thể kiểm tra \(\binom nk\) bằng \(\binom n{n-k}\). Nếu hai giá trị khác nhau, thường có lỗi tính toán hoặc ghi chỉ số.

**Cộng sai các trường hợp phân loại.** Trong chứng minh tổ hợp, các trường hợp phải rời nhau và bao phủ toàn bộ đối tượng cần đếm.

**Dùng đồng nhất thức gậy khúc côn cầu sai cận.** Với \(\sum_{k=r}^{n}\binom kr\), kết quả là \(\binom{n+1}{r+1}\), không phải \(\binom n{r+1}\).

**Quên phần giao trong Vandermonde hoặc bao hàm – loại trừ.** Khi phân loại theo số phần tử chọn từ từng nhóm, phải đảm bảo hai nhóm rời nhau và mọi cách chọn được tính đúng một lần.

**Cập nhật mảng Pascal từ trái sang phải.** Việc đó làm một phần tử mới dùng giá trị đã cập nhật của cùng hàng. Khi cập nhật tại chỗ, phải duyệt cột từ phải sang trái.

**Bỏ qua giới hạn số nguyên.** Hệ số nhị thức tăng nhanh; kiểu số nguyên có giới hạn có thể tràn khi tính hàng lớn.

## 15. Bài tập tự kiểm tra

**Bài 1 — Đọc tam giác Pascal.** Viết hàng 6 của tam giác Pascal và xác định \(\binom63\).

**Bài 2 — Quy tắc truy hồi.** Dùng quy tắc Pascal để tính \(\binom72\) từ hai hệ số ở hàng 6.

**Bài 3 — Tính đối xứng.** Chứng minh bằng công thức giai thừa rằng \(\binom n{k}=\binom n{n-k}\).

**Bài 4 — Tổng hàng.** Tính tổng các hệ số ở hàng 7 mà không cần cộng từng phần tử.

**Bài 5 — Tổng luân phiên.** Tính:

\[
\sum_{k=0}^{6}(-1)^k\binom6k.
\]

Giải thích bằng khai triển nhị thức.

**Bài 6 — Số tập con chẵn và lẻ.** Một tập có 5 phần tử. Có bao nhiêu tập con có kích thước chẵn và bao nhiêu tập con có kích thước lẻ?

**Bài 7 — Tổng có trọng số.** Tính:

\[
\sum_{k=0}^{5}k\binom5k.
\]

**Bài 8 — Gậy khúc côn cầu.** Tính:

\[
\binom22+\binom32+\binom42+\binom52+\binom62.
\]

Dùng đồng nhất thức gậy khúc côn cầu để kiểm tra.

**Bài 9 — Vandermonde.** Một tập gồm hai nhóm rời nhau có 5 và 4 phần tử. Viết tổng biểu diễn số cách chọn 3 phần tử từ hợp của hai nhóm, phân loại theo số phần tử lấy từ nhóm thứ nhất.

**Bài 10 — Tổng bình phương.** Tính:

\[
\sum_{k=0}^{4}\binom4k^2
\]

bằng một hệ số nhị thức duy nhất.

**Bài 11 — Khai triển nhị thức.** Khai triển \((x+2y)^4\) bằng hàng 4 của tam giác Pascal.

**Bài 12 — Thuật toán.** Vì sao khi cập nhật một hàng Pascal trong một mảng tại chỗ, phải duyệt chỉ số từ phải sang trái? Điều gì có thể xảy ra nếu duyệt từ trái sang phải?

**Đáp án gợi ý:**

1. Hàng 6 là \(1,6,15,20,15,6,1\), nên \(\binom63=20\).
2. \(\binom72=\binom61+\binom62=6+15=21\).
3. Từ công thức giai thừa, \(\binom n{n-k}=n!/((n-k)!k!)=\binom nk\).
4. Tổng hàng 7 là \(2^7=128\).
5. Bằng \((1-1)^6=0\).
6. Tổng số tập con chẵn bằng tổng số tập con lẻ, mỗi loại \(2^{5-1}=16\).
7. Bằng \(5\cdot2^4=80\).
8. Bằng \(\binom73=35\).
9. \(\binom50\binom43+\binom51\binom42+\binom52\binom41+\binom53\binom40=\binom93=84\).
10. Bằng \(\binom84=70\).
11. \((x+2y)^4=x^4+8x^3y+24x^2y^2+32xy^3+16y^4\).
12. Duyệt từ phải sang trái để hai giá trị ở hàng trước chưa bị ghi đè. Nếu duyệt từ trái sang phải, phần tử bên trái vừa cập nhật có thể bị dùng lại, khiến hệ số bị cộng lặp trong cùng lượt.

## 16. Kết luận học tập

Tam giác Pascal được xây dựng từ hai điều kiện biên bằng 1 và quy tắc truy hồi:

\[
\binom nk=\binom{n-1}{k-1}+\binom{n-1}{k}.
\]

Quy tắc này có chứng minh tổ hợp tự nhiên: chia các tập con cần chọn thành trường hợp chứa hoặc không chứa một phần tử cố định. Các hàng của tam giác đối xứng vì lấy phần bù tạo song ánh giữa tập con kích thước \(k\) và kích thước \(n-k\).

Từ tam giác Pascal và định lý nhị thức Newton, ta có nhiều đồng nhất thức: tổng hàng \(2^n\), tổng luân phiên, tổng có trọng số, đồng nhất thức gậy khúc côn cầu, Vandermonde và tổng bình phương hệ số nhị thức. Mỗi công thức có thể được giải thích bằng một cách đếm phù hợp hoặc bằng khai triển đại số.

Trong khoa học máy tính, các đồng nhất thức này hỗ trợ phân tích số cấu hình, đếm tập con, chia nhóm, thiết kế thuật toán tổ hợp và kiểm chứng chương trình sinh hệ số nhị thức. Khi sử dụng một công thức, hãy xác định rõ miền chỉ số, các trường hợp biên và lý do các trường hợp đếm tạo thành một phân hoạch đầy đủ.
