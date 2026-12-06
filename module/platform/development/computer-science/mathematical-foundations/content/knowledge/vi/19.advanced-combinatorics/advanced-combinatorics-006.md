# Số Stirling và các cách chia tập thành nhóm

Trong nhiều bài toán tổ hợp, ta cần chia một tập gồm \(n\) phần tử phân biệt thành \(k\) nhóm không rỗng. Các phần tử trong cùng nhóm không có thứ tự, và bản thân các nhóm cũng không được đánh số. Ví dụ, chia một tập sinh viên thành các nhóm làm việc, trong đó mọi sinh viên thuộc đúng một nhóm và tên gọi của nhóm không quan trọng.

**Số Stirling loại hai** đếm chính xác số cách chia như vậy. Chúng cũng liên hệ với số hàm toàn ánh, số quan hệ tương đương và số Bell. **Số Stirling loại một** đếm các hoán vị theo số chu trình rời nhau. Hai họ số này xuất hiện trong nhiều phép biến đổi đại số, công thức đếm và thuật toán tổ hợp.

Bài học xây dựng các số Stirling từ cách diễn giải tổ hợp, suy ra công thức truy hồi, công thức tường minh và hàm sinh; sau đó kết nối chúng với các cách chia tập có nhóm được gắn nhãn, số Bell, hoán vị và lập trình quy hoạch động.

## 1. Phân hoạch một tập thành các nhóm

### 1.1. Phân hoạch tập hợp

Cho một tập hữu hạn \(A\). Một **phân hoạch** của \(A\) là một họ các tập con không rỗng thỏa mãn:

1. Mỗi khối là tập con của \(A\).
2. Hai khối khác nhau không giao nhau.
3. Hợp của tất cả các khối bằng \(A\).

Nếu phân hoạch có \(k\) khối, ta nói \(A\) được chia thành \(k\) nhóm.

Ví dụ, với:

\[
A=\{1,2,3,4\},
\]

một phân hoạch thành hai nhóm là:

\[
\big\{\{1,3\},\{2,4\}\big\}.
\]

Mỗi phần tử xuất hiện trong đúng một khối. Hai khối không rỗng, không giao nhau và hợp của chúng là toàn bộ \(A\).

### 1.2. Nhóm không có nhãn

Trong phân hoạch:

\[
\big\{\{1,3\},\{2,4\}\big\}
=
\big\{\{2,4\},\{1,3\}\big\}.
\]

Đổi thứ tự viết các khối không tạo ra một phân hoạch mới. Các nhóm được xem là **không gắn nhãn** (unlabeled).

Điều này khác với việc chia phần tử vào các hộp có nhãn như hộp 1, hộp 2, hộp 3. Khi hộp có nhãn, đổi nhóm của hộp 1 và hộp 2 có thể tạo ra một cách phân phối khác.

### 1.3. Phân hoạch tập hợp khác phân hoạch số nguyên

Hai khái niệm thường có tên gần nhau:

- Phân hoạch một tập hợp chia các phần tử phân biệt thành các khối không rỗng.
- Phân hoạch một số nguyên \(n\) biểu diễn \(n\) thành tổng các số nguyên dương, không xét thứ tự các số hạng.

Ví dụ, số 4 có các phân hoạch số nguyên:

\[
4,\quad 3+1,\quad 2+2,\quad 2+1+1,\quad
1+1+1+1.
\]

Số cách phân hoạch số nguyên 4 là 5, nhưng số cách chia tập \(\{1,2,3,4\}\) thành hai nhóm là 7. Số Stirling loại hai đếm phân hoạch tập hợp, không đếm phân hoạch số nguyên.

## 2. Số Stirling loại hai

### 2.1. Định nghĩa

Số Stirling loại hai, ký hiệu:

\[
\boxed{\left\{\begin{matrix}n\\k\end{matrix}\right\}
=S(n,k),}
\]

là số cách phân hoạch một tập gồm \(n\) phần tử phân biệt thành đúng \(k\) khối không rỗng.

Ví dụ:

- \(S(3,1)=1\): chỉ có cách đặt cả ba phần tử vào cùng một khối.
- \(S(3,2)=3\): chọn phần tử nào đứng riêng; hai phần tử còn lại tạo khối thứ hai.
- \(S(3,3)=1\): mỗi phần tử là một khối riêng.

### 2.2. Các trường hợp biên

Ta quy ước:

\[
S(0,0)=1.
\]

Tập rỗng có đúng một phân hoạch: phân hoạch không có khối nào.

Với \(n>0\):

\[
S(n,0)=0,
\]

vì không thể chia tập không rỗng thành không khối.

Với \(k>0\):

\[
S(0,k)=0,
\]

vì tập rỗng không thể có khối không rỗng.

Ngoài ra:

\[
S(n,k)=0\quad\text{khi }k<0\text{ hoặc }k>n.
\]

Không thể chia \(n\) phần tử thành nhiều hơn \(n\) khối không rỗng.

### 2.3. Bảng giá trị đầu

| \(n\backslash k\) | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| 2 | 0 | 1 | 1 | 0 | 0 | 0 | 0 |
| 3 | 0 | 1 | 3 | 1 | 0 | 0 | 0 |
| 4 | 0 | 1 | 7 | 6 | 1 | 0 | 0 |
| 5 | 0 | 1 | 15 | 25 | 10 | 1 | 0 |
| 6 | 0 | 1 | 31 | 90 | 65 | 15 | 1 |

Bảng có dạng tam giác vì \(S(n,k)=0\) khi \(k>n\). Mỗi hàng cố định số phần tử \(n\), còn các cột lần lượt cho số khối \(k\).

## 3. Công thức truy hồi của số Stirling loại hai

### 3.1. Tách theo khối chứa phần tử cuối

Xét phân hoạch một tập gồm \(n\) phần tử thành \(k\) khối. Chọn một phần tử đặc biệt, chẳng hạn phần tử \(n\). Có hai trường hợp loại trừ nhau.

**Trường hợp 1: phần tử \(n\) tạo thành một khối riêng.**

Khi bỏ khối \(\{n\}\), còn \(n-1\) phần tử cần chia thành \(k-1\) khối. Có:

\[
S(n-1,k-1)
\]

cách.

**Trường hợp 2: phần tử \(n\) được thêm vào một khối đã có.**

Bỏ \(n\) khỏi khối chứa nó, ta nhận được phân hoạch \(n-1\) phần tử thành \(k\) khối. Có \(S(n-1,k)\) cách tạo phân hoạch đó. Với mỗi phân hoạch, chọn một trong \(k\) khối để thêm \(n\), nên có:

\[
kS(n-1,k)
\]

cách.

Hai trường hợp bao phủ mọi phân hoạch và không giao nhau.

### 3.2. Công thức truy hồi

Cộng hai trường hợp:

\[
\boxed{
S(n,k)=kS(n-1,k)+S(n-1,k-1).
}
\]

Công thức áp dụng với \(n\geq1\), kết hợp các giá trị biên đã nêu.

### 3.3. Tính thử một số giá trị

Tính \(S(4,2)\):

\[
\begin{aligned}
S(4,2)
&=2S(3,2)+S(3,1)\\
&=2\cdot3+1\\
&=7.
\end{aligned}
\]

Tính \(S(5,3)\):

\[
\begin{aligned}
S(5,3)
&=3S(4,3)+S(4,2)\\
&=3\cdot6+7\\
&=25.
\end{aligned}
\]

### 3.4. Vì sao có hệ số \(k\)?

Trong trường hợp phần tử mới không đứng riêng, nó phải được đưa vào một trong \(k\) khối hiện có. Mỗi phân hoạch cũ có đúng \(k\) lựa chọn cho khối nhận phần tử mới.

Nếu bỏ hệ số \(k\), ta chỉ đếm một cách thêm phần tử cho mỗi phân hoạch cũ và sẽ thiếu các lựa chọn khác nhau.

## 4. Ví dụ liệt kê phân hoạch

### 4.1. Chia bốn phần tử thành hai nhóm

Xét:

\[
A=\{1,2,3,4\}.
\]

Có hai kiểu kích thước khối:

- Một khối có 1 phần tử, khối còn lại có 3 phần tử.
- Hai khối đều có 2 phần tử.

Kiểu thứ nhất có bốn cách:

\[
\begin{aligned}
&\{\{1\},\{2,3,4\}\},\\
&\{\{2\},\{1,3,4\}\},\\
&\{\{3\},\{1,2,4\}\},\\
&\{\{4\},\{1,2,3\}\}.
\end{aligned}
\]

Kiểu thứ hai có ba cách:

\[
\begin{aligned}
&\{\{1,2\},\{3,4\}\},\\
&\{\{1,3\},\{2,4\}\},\\
&\{\{1,4\},\{2,3\}\}.
\end{aligned}
\]

Tổng cộng:

\[
S(4,2)=4+3=7.
\]

### 4.2. Vì sao không đếm đôi?

Trong kiểu chia \(2+2\), nếu chọn cặp \(\{1,2\}\) trước thì cặp còn lại buộc là \(\{3,4\}\). Không được xem việc chọn \(\{3,4\}\) trước là một cách khác, vì hai khối không có nhãn.

Một kỹ thuật tránh đếm đôi là yêu cầu phần tử nhỏ nhất của tập nằm trong khối được chọn trước. Khi đó mỗi phân hoạch chỉ được biểu diễn một lần.

## 5. Các trường hợp đặc biệt và đồng nhất thức

### 5.1. Một khối hoặc mỗi phần tử một khối

Với \(n\geq1\):

\[
\boxed{S(n,1)=1,\qquad S(n,n)=1.}
\]

Chỉ có một cách đặt tất cả phần tử vào một khối; cũng chỉ có một cách để mỗi phần tử thành một khối riêng.

### 5.2. Chia thành hai khối

Với \(n\geq2\):

\[
\boxed{S(n,2)=2^{n-1}-1.}
\]

Chứng minh: cố định phần tử 1 trong khối thứ nhất. Chọn các phần tử còn lại để đi cùng 1. Có \(2^{n-1}\) tập con của \(n-1\) phần tử, nhưng phải loại lựa chọn chứa tất cả phần tử còn lại vì khi đó khối thứ hai rỗng. Do đó có \(2^{n-1}-1\) cách.

### 5.3. Chia thành \(n-1\) khối

Với \(n\geq2\):

\[
\boxed{S(n,n-1)=\binom n2.}
\]

Để có \(n-1\) khối không rỗng từ \(n\) phần tử, phải có đúng một khối chứa hai phần tử và mọi khối còn lại là đơn. Chỉ cần chọn cặp phần tử được ghép, có \(\binom n2\) lựa chọn.

### 5.4. Chia thành \(n-2\) khối

Với \(n\geq3\), có hai dạng:

- Một khối chứa ba phần tử, các phần tử còn lại đứng riêng.
- Hai khối chứa hai phần tử, các phần tử còn lại đứng riêng.

Vì vậy:

\[
\boxed{
S(n,n-2)=\binom n3+3\binom n4.
}
\]

Trong trường hợp thứ hai, chọn bốn phần tử rồi ghép chúng thành hai cặp. Có đúng 3 cách ghép bốn phần tử thành hai cặp không thứ tự.

### 5.5. Tổng theo số khối

Với một \(n\) cố định, tổng:

\[
\sum_{k=0}^{n}S(n,k)
\]

đếm tất cả phân hoạch của tập \(n\) phần tử, không quan tâm số khối. Tổng này là số Bell \(B_n\), được trình bày ở phần sau.

## 6. Liên hệ với hàm toàn ánh

### 6.1. Hàm từ tập \(n\) phần tử đến tập \(k\) nhãn

Xét hàm:

\[
f:A\rightarrow\{1,2,\ldots,k\}.
\]

Mỗi nhãn \(i\) xác định một nhóm:

\[
B_i=f^{-1}(\{i\}).
\]

Hàm là **toàn ánh** khi và chỉ khi mọi nhóm \(B_i\) đều không rỗng. Khi đó các nhóm có nhãn \(1,\ldots,k\), nên đây là cách chia thành \(k\) nhóm có phân biệt nhãn.

### 6.2. Đếm hàm toàn ánh

Trước hết chia \(A\) thành \(k\) khối không nhãn: có \(S(n,k)\) cách. Sau đó gán \(k\) nhãn khác nhau cho \(k\) khối: có \(k!\) cách.

Do đó số hàm toàn ánh từ tập \(n\) phần tử đến tập \(k\) phần tử là:

\[
\boxed{k!S(n,k).}
\]

### 6.3. So sánh ba bài toán

| Bài toán | Số cách |
|---|---:|
| Gán mỗi phần tử vào một trong \(k\) hộp có nhãn, hộp có thể rỗng | \(k^n\) |
| Gán vào \(k\) hộp có nhãn, mọi hộp đều không rỗng | \(k!S(n,k)\) |
| Chia thành \(k\) nhóm không nhãn, mọi nhóm không rỗng | \(S(n,k)\) |

Phân biệt nhãn và không nhãn là bước quan trọng nhất khi chọn công thức.

### 6.4. Ví dụ

Có 5 sinh viên cần chia thành 2 nhóm không rỗng, hai nhóm không phân biệt nhãn:

\[
S(5,2)=2^4-1=15.
\]

Nếu hai nhóm được gọi là nhóm Đỏ và nhóm Xanh, số cách là:

\[
2!S(5,2)=2\cdot15=30.
\]

Nếu mỗi sinh viên tự chọn một trong hai nhóm và nhóm có thể rỗng, số cách là:

\[
2^5=32.
\]

Hai cách còn lại trong 32 trường hợp là tất cả sinh viên chọn cùng một nhóm; chúng không phải phép chia thành hai nhóm không rỗng.

## 7. Công thức tường minh bằng nguyên lý bao hàm – loại trừ

### 7.1. Đếm hàm toàn ánh bằng bao hàm – loại trừ

Có \(k^n\) hàm từ tập \(n\) phần tử đến tập \(k\) nhãn. Ta muốn đếm những hàm sử dụng mọi nhãn.

Gọi \(E_i\) là tập các hàm không sử dụng nhãn \(i\). Nếu cố định \(j\) nhãn bị bỏ qua, mỗi phần tử có \(k-j\) lựa chọn, nên có:

\[
(k-j)^n
\]

hàm tránh tất cả \(j\) nhãn đó.

Theo nguyên lý bao hàm – loại trừ, số hàm toàn ánh là:

\[
\sum_{j=0}^{k}(-1)^j\binom kj(k-j)^n.
\]

### 7.2. Công thức cho số Stirling loại hai

Vì số hàm toàn ánh bằng \(k!S(n,k)\), ta có:

\[
k!S(n,k)
=\sum_{j=0}^{k}(-1)^j\binom kj(k-j)^n.
\]

Đổi chỉ số \(j\mapsto k-j\):

\[
\boxed{
S(n,k)=\frac1{k!}
\sum_{j=0}^{k}(-1)^{k-j}
\binom kj j^n
}
\]

với \(1\leq k\leq n\). Trường hợp \(S(0,0)=1\) được xử lý riêng.

### 7.3. Ví dụ tính \(S(4,2)\)

Áp dụng công thức:

\[
\begin{aligned}
S(4,2)
&=\frac1{2!}\left[
(-1)^2\binom20 0^4
+(-1)^1\binom21 1^4
+(-1)^0\binom22 2^4
\right]\\
&=\frac12(0-2+16)\\
&=7.
\end{aligned}
\]

Công thức tường minh hữu ích trong chứng minh và biến đổi đại số. Khi tính nhiều giá trị nhỏ hoặc trung bình, công thức truy hồi thường thuận tiện hơn và tránh triệt tiêu giữa các số lớn.

## 8. Hàm sinh mũ của số Stirling loại hai

### 8.1. Hàm sinh mũ

Với \(k\) cố định, hàm sinh mũ của dãy \(S(n,k)\) là:

\[
\sum_{n=0}^{\infty}S(n,k)\frac{x^n}{n!}.
\]

Kết quả:

\[
\boxed{
\sum_{n=0}^{\infty}S(n,k)\frac{x^n}{n!}
=\frac{(e^x-1)^k}{k!}.
}
\]

### 8.2. Giải thích tổ hợp

Hàm sinh mũ của một khối không rỗng trên tập nhãn là:

\[
e^x-1=\sum_{m=1}^{\infty}\frac{x^m}{m!}.
\]

Lũy thừa \((e^x-1)^k\) mô tả một dãy có thứ tự gồm \(k\) khối không rỗng, vì các khối đang được đánh vị trí 1 đến \(k\). Chia cho \(k!\) để loại thứ tự giữa các khối, ta thu được phân hoạch thành \(k\) khối không nhãn.

Do đó:

\[
\frac{(e^x-1)^k}{k!}
\]

là hàm sinh mũ cho phân hoạch tập nhãn thành đúng \(k\) khối.

### 8.3. Vì sao hàm sinh mũ phù hợp?

Trong bài toán tổ hợp trên tập phần tử phân biệt, kích thước của tập nhãn có ý nghĩa. Hệ số \(x^n/n!\) được dùng để ghi nhận cấu trúc trên \(n\) phần tử phân biệt. Hàm sinh mũ giúp kết hợp các thành phần rời nhau theo quy tắc của tổ hợp cấu trúc.

## 9. Số Bell: đếm mọi phân hoạch của một tập

### 9.1. Định nghĩa

Số Bell \(B_n\) là số cách phân hoạch một tập có \(n\) phần tử thành bất kỳ số khối không rỗng nào:

\[
\boxed{B_n=\sum_{k=0}^{n}S(n,k).}
\]

Các giá trị đầu:

\[
B_0=1,\quad B_1=1,\quad B_2=2,\quad
B_3=5,\quad B_4=15,\quad B_5=52.
\]

### 9.2. Truy hồi của số Bell

Xét phân hoạch tập \(\{1,2,\ldots,n+1\}\). Gọi \(j\) là số phần tử trong khối chứa phần tử đặc biệt \(n+1\), không tính chính nó.

Chọn \(j\) phần tử trong \(n\) phần tử còn lại để đưa vào cùng khối với \(n+1\):

\[
\binom nj
\]

cách. Các phần tử còn lại có \(n-j\) phần tử và được phân hoạch tùy ý:

\[
B_{n-j}
\]

cách.

Cộng theo \(j\):

\[
B_{n+1}=\sum_{j=0}^{n}\binom nj B_{n-j}.
\]

Đổi chỉ số cho ta dạng tương đương:

\[
\boxed{
B_{n+1}=\sum_{j=0}^{n}\binom nj B_j.
}
\]

### 9.3. Hàm sinh mũ của số Bell

Cộng các hàm sinh mũ theo số khối:

\[
\begin{aligned}
\sum_{n=0}^{\infty}B_n\frac{x^n}{n!}
&=\sum_{k=0}^{\infty}
\sum_{n=0}^{\infty}S(n,k)\frac{x^n}{n!}\\
&=\sum_{k=0}^{\infty}\frac{(e^x-1)^k}{k!}\\
&=\exp(e^x-1).
\end{aligned}
\]

Vì vậy:

\[
\boxed{
\sum_{n=0}^{\infty}B_n\frac{x^n}{n!}
=e^{e^x-1}.
}
\]

### 9.4. Ví dụ: \(B_4=15\)

Từ hàng \(n=4\) của bảng số Stirling:

\[
B_4=S(4,1)+S(4,2)+S(4,3)+S(4,4)
\]

\[
=1+7+6+1=15.
\]

Số Bell gộp tất cả khả năng: một nhóm, hai nhóm, ba nhóm hoặc bốn nhóm.

## 10. Số Stirling loại một và các chu trình của hoán vị

### 10.1. Hoán vị dưới dạng chu trình rời nhau

Mọi hoán vị hữu hạn có thể được biểu diễn duy nhất thành các chu trình rời nhau, không xét thứ tự viết các chu trình và không xét vị trí bắt đầu trong từng chu trình.

Ví dụ, hoán vị:

\[
1\mapsto2,\quad2\mapsto1,\quad
3\mapsto4,\quad4\mapsto5,\quad5\mapsto3
\]

có biểu diễn chu trình:

\[
(1\ 2)(3\ 4\ 5).
\]

Hoán vị này có hai chu trình.

### 10.2. Định nghĩa

Số Stirling loại một không dấu, ký hiệu:

\[
\boxed{c(n,k)=\left[{n\atop k}\right],}
\]

là số hoán vị của \(n\) phần tử có đúng \(k\) chu trình rời nhau.

Số Stirling loại một có dấu thường ký hiệu:

\[
s(n,k)=(-1)^{n-k}c(n,k).
\]

Quy ước dấu này hữu ích trong các công thức với giai thừa giảm.

### 10.3. Công thức truy hồi

Xét hoán vị của \(n\) phần tử và phần tử mới \(n\). Có hai trường hợp:

**Trường hợp 1: \(n\) tạo thành chu trình riêng \((n)\).**

Bỏ chu trình đó, còn hoán vị \(n-1\) phần tử với \(k-1\) chu trình:

\[
c(n-1,k-1)
\]

cách.

**Trường hợp 2: \(n\) được chèn vào một chu trình có sẵn.**

Từ hoán vị của \(n-1\) phần tử với \(k\) chu trình, có \(n-1\) vị trí để chèn \(n\) ngay sau một phần tử hiện có trong biểu diễn chu trình. Số cách:

\[
(n-1)c(n-1,k).
\]

Suy ra:

\[
\boxed{
c(n,k)=c(n-1,k-1)+(n-1)c(n-1,k).
}
\]

Với số Stirling loại một có dấu \(s(n,k)=(-1)^{n-k}c(n,k)\), truy hồi tương ứng là:

\[
\boxed{
s(n,k)=s(n-1,k-1)-(n-1)s(n-1,k).
}
\]

### 10.4. Giá trị biên

\[
c(0,0)=1,\qquad
c(n,0)=0\quad(n>0),
\]

\[
c(n,n)=1,\qquad
c(n,1)=(n-1)!\quad(n\geq1).
\]

Với \(k<0\) hoặc \(k>n\), đặt \(c(n,k)=0\).

### 10.5. Bảng giá trị đầu

| \(n\backslash k\) | 0 | 1 | 2 | 3 | 4 |
|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 | 0 |
| 2 | 0 | 1 | 1 | 0 | 0 |
| 3 | 0 | 2 | 3 | 1 | 0 |
| 4 | 0 | 6 | 11 | 6 | 1 |

Ví dụ, \(c(4,2)=11\): có 11 hoán vị của bốn phần tử với đúng hai chu trình.

### 10.6. Hàm sinh mũ loại một

Với \(k\) cố định:

\[
\boxed{
\sum_{n=k}^{\infty}c(n,k)\frac{x^n}{n!}
=\frac{(-\ln(1-x))^k}{k!}.
}
\]

Với số Stirling loại một có dấu:

\[
\sum_{n=k}^{\infty}s(n,k)\frac{x^n}{n!}
=\frac{(\ln(1+x))^k}{k!}.
\]

## 11. Phân biệt hai loại số Stirling

| Đặc điểm | Loại hai \(S(n,k)\) | Loại một không dấu \(c(n,k)\) |
|---|---|---|
| Đối tượng được đếm | Phân hoạch tập thành \(k\) khối | Hoán vị có \(k\) chu trình |
| Cấu trúc | Các khối không rỗng, không nhãn | Các chu trình rời nhau |
| Truy hồi | \(S(n,k)=kS(n-1,k)+S(n-1,k-1)\) | \(c(n,k)=(n-1)c(n-1,k)+c(n-1,k-1)\) |
| Giá trị \(k=1\) | \(S(n,1)=1\) | \(c(n,1)=(n-1)!\) |
| Giá trị \(k=n\) | \(S(n,n)=1\) | \(c(n,n)=1\) |

Không nên dùng cùng một cách diễn giải cho hai họ số. Loại hai đếm các nhóm của một phân hoạch; loại một đếm số chu trình trong một hoán vị.

## 12. Liên hệ với giai thừa giảm và giai thừa tăng

### 12.1. Giai thừa giảm

Định nghĩa giai thừa giảm:

\[
x^{\underline n}
=x(x-1)(x-2)\cdots(x-n+1),
\qquad x^{\underline0}=1.
\]

Số Stirling loại một có dấu xuất hiện trong khai triển:

\[
\boxed{
x^{\underline n}
=\sum_{k=0}^{n}s(n,k)x^k.
}
\]

Ví dụ:

\[
x^{\underline3}=x(x-1)(x-2)
=x^3-3x^2+2x.
\]

Do đó:

\[
s(3,3)=1,\quad s(3,2)=-3,\quad s(3,1)=2.
\]

### 12.2. Giai thừa tăng

Định nghĩa giai thừa tăng:

\[
x^{\overline n}
=x(x+1)(x+2)\cdots(x+n-1),
\qquad x^{\overline0}=1.
\]

Số Stirling loại một không dấu xuất hiện trong:

\[
\boxed{
x^{\overline n}
=\sum_{k=0}^{n}c(n,k)x^k.
}
\]

Ví dụ:

\[
x^{\overline3}=x(x+1)(x+2)
=x^3+3x^2+2x.
\]

### 12.3. Khai triển lũy thừa thường bằng số Stirling loại hai

Ta có:

\[
\boxed{
x^n=\sum_{k=0}^{n}S(n,k)x^{\underline k}.
}
\]

Ví dụ với \(n=3\):

\[
\begin{aligned}
x^3
&=S(3,1)x^{\underline1}
+S(3,2)x^{\underline2}
+S(3,3)x^{\underline3}\\
&=x+3x(x-1)+x(x-1)(x-2).
\end{aligned}
\]

Khai triển vế phải cho \(x^3\).

Các công thức này cho thấy hai loại số Stirling liên hệ với nhau như các hệ số chuyển đổi giữa cơ sở lũy thừa thường và cơ sở giai thừa.

## 13. Phép biến đổi Stirling

### 13.1. Biến đổi từ một dãy

Cho dãy \(a_0,a_1,\ldots\), định nghĩa dãy mới:

\[
b_n=\sum_{k=0}^{n}S(n,k)a_k.
\]

Đây là phép biến đổi Stirling loại hai. Nó xuất hiện khi một đối tượng có thể được phân rã thành các khối, rồi mỗi khối được gán một cấu trúc có \(a_k\) khả năng theo kích thước hoặc số khối.

### 13.2. Phép biến đổi ngược

Ma trận số Stirling loại hai và ma trận số Stirling loại một có dấu là hai ma trận nghịch đảo theo nghĩa tam giác:

\[
\boxed{
a_n=\sum_{k=0}^{n}s(n,k)b_k.
}
\]

Ví dụ, nếu \(b_n=\sum_{k=0}^{n}S(n,k)a_k\), thì áp dụng tổng với \(s(n,k)\) sẽ khôi phục dãy \(a_n\).

### 13.3. Ý nghĩa

Phép biến đổi này giúp đổi giữa hai cách biểu diễn:

- Biểu diễn theo lũy thừa thường \(x^n\).
- Biểu diễn theo giai thừa giảm \(x^{\underline k}\).

Trong tổ hợp, giai thừa giảm thường xuất hiện khi chọn các phần tử có thứ tự; lũy thừa thường xuất hiện khi mỗi phần tử có một lựa chọn độc lập. Số Stirling kết nối hai kiểu đếm này.

## 14. Thuật toán quy hoạch động tính số Stirling loại hai

### 14.1. Dựa trên truy hồi

Từ:

\[
S(n,k)=kS(n-1,k)+S(n-1,k-1),
\]

ta có thể tính các giá trị theo thứ tự tăng của \(n\). Mỗi ô chỉ phụ thuộc vào hai ô ở hàng trước.

### 14.2. Bảng hai chiều

~~~python
def stirling_second_kind(n, k):
    if n < 0 or k < 0 or k > n:
        return 0

    dp = [[0] * (k + 1) for _ in range(n + 1)]
    dp[0][0] = 1

    for i in range(1, n + 1):
        for j in range(1, min(i, k) + 1):
            dp[i][j] = j * dp[i - 1][j] + dp[i - 1][j - 1]

    return dp[n][k]
~~~

Với một cặp \((n,k)\), thuật toán cần \(O(nk)\) phép cập nhật và \(O(nk)\) ô nhớ.

### 14.3. Tối ưu bộ nhớ

Do hàng hiện tại chỉ cần hàng trước, có thể dùng một mảng một chiều. Cập nhật \(j\) theo thứ tự giảm để không ghi đè giá trị của hàng trước khi còn cần dùng:

~~~python
def stirling_second_kind_1d(n, k):
    if n < 0 or k < 0 or k > n:
        return 0

    dp = [0] * (k + 1)
    dp[0] = 1

    for i in range(1, n + 1):
        for j in range(min(i, k), 0, -1):
            dp[j] = j * dp[j] + dp[j - 1]
        dp[0] = 0

    return dp[k]
~~~

Thuật toán vẫn dùng \(O(nk)\) phép cập nhật nhưng chỉ cần \(O(k)\) bộ nhớ.

### 14.4. Vì sao cập nhật theo chiều giảm?

Khi tính:

\[
dp[j]=j\cdot dp[j]+dp[j-1],
\]

hai giá trị ở vế phải phải thuộc hàng \(i-1\). Nếu duyệt \(j\) tăng dần, **dp[j - 1]** đã bị thay bằng giá trị của hàng hiện tại, khiến công thức dùng nhầm dữ liệu.

Khi duyệt \(j\) giảm dần, **dp[j - 1]** chưa được cập nhật và vẫn là giá trị của hàng trước.

### 14.5. Số nguyên lớn

Giá trị \(S(n,k)\) tăng nhanh. Với ngôn ngữ có số nguyên độ chính xác tùy ý như Python, phép tính nguyên giữ được kết quả chính xác. Trong ngôn ngữ dùng kiểu số nguyên có giới hạn, cần chọn kiểu đủ lớn hoặc tính theo modulo nếu bài toán chỉ yêu cầu phần dư.

Nếu tính theo modulo \(M\), mọi phép cộng và nhân trong truy hồi đều có thể lấy modulo \(M\), vì công thức chỉ dùng các phép toán nguyên tương thích với đồng dư.

## 15. Thuật toán tính số Stirling loại một

Truy hồi:

\[
c(n,k)=c(n-1,k-1)+(n-1)c(n-1,k)
\]

có cấu trúc tương tự. Bảng động:

~~~python
def stirling_first_kind_unsigned(n, k):
    if n < 0 or k < 0 or k > n:
        return 0

    dp = [[0] * (k + 1) for _ in range(n + 1)]
    dp[0][0] = 1

    for i in range(1, n + 1):
        for j in range(1, min(i, k) + 1):
            dp[i][j] = dp[i - 1][j - 1] + (i - 1) * dp[i - 1][j]

    return dp[n][k]
~~~

Điểm khác biệt chính là hệ số \(n-1\), phản ánh số vị trí để chèn phần tử mới vào các chu trình hiện có.

## 16. Ứng dụng trong khoa học máy tính và mô hình hóa

### 16.1. Chia công việc thành nhóm không rỗng

Một tập gồm \(n\) tác vụ phân biệt cần được chia thành \(k\) nhóm xử lý, không có nhóm rỗng và tên nhóm không quan trọng. Số cách là:

\[
S(n,k).
\]

Nếu các nhóm được gắn với \(k\) máy chủ phân biệt, số cách phân phối là:

\[
k!S(n,k).
\]

Nếu một máy chủ có thể không nhận tác vụ, số cách gán đơn giản là \(k^n\).

### 16.2. Quan hệ tương đương

Mỗi phân hoạch của một tập tương ứng duy nhất với một quan hệ tương đương:

- Hai phần tử tương đương khi chúng nằm trong cùng một khối.
- Các khối là các lớp tương đương.

Vì vậy \(S(n,k)\) cũng là số quan hệ tương đương trên một tập \(n\) phần tử có đúng \(k\) lớp tương đương.

Ứng dụng gồm phân nhóm đối tượng theo cùng thuộc tính, gom các trạng thái tương đương và xây dựng lớp tương đương trong thuật toán.

### 16.3. Phân rã dữ liệu thành các thành phần

Trong một số bài toán, mỗi nhóm là một thành phần có cấu trúc riêng. Ta có thể:

1. Chia tập nhãn thành \(k\) khối.
2. Gán một cấu trúc cho mỗi khối.
3. Tổng hợp số cách theo kích thước hoặc số khối.

Hàm sinh mũ và số Stirling hỗ trợ các phép đếm kiểu này, đặc biệt khi đối tượng được tạo từ các thành phần rời nhau.

### 16.4. Đếm chu trình trong hoán vị

Số Stirling loại một được dùng khi cần phân loại hoán vị theo số chu trình, chẳng hạn trong nghiên cứu cấu trúc hoán vị, phân tích thuật toán trên hoán vị và các công thức đại số với giai thừa tăng hoặc giảm.

### 16.5. Phân tích thuật toán tổ hợp

Quy hoạch động dựa trên truy hồi giúp tính số cách chia tập mà không phải liệt kê từng phân hoạch. Đây là lợi ích quan trọng khi số cách tăng rất nhanh theo \(n\), khiến việc sinh toàn bộ đối tượng trở nên tốn kém.

## 17. Quy trình chọn mô hình đếm

Khi bài toán nói đến “chia thành nhóm”, hãy kiểm tra:

1. **Phần tử có phân biệt không?** Nếu các phần tử giống hệt nhau, mô hình phân hoạch tập nhãn có thể không phù hợp.
2. **Nhóm có rỗng được không?** Số Stirling loại hai yêu cầu nhóm không rỗng.
3. **Nhóm có nhãn không?** Nếu không nhãn, dùng \(S(n,k)\); nếu có nhãn và mọi nhóm không rỗng, dùng \(k!S(n,k)\).
4. **Có bắt buộc dùng mọi nhóm không?** Nếu không, có thể là bài toán gán vào hộp cho phép rỗng, với \(k^n\) cách khi hộp có nhãn.
5. **Có giới hạn kích thước nhóm không?** Nếu có, cần xây dựng truy hồi hoặc hàm sinh có ràng buộc.
6. **Có đếm mọi số nhóm không?** Nếu có, cộng \(S(n,k)\) theo \(k\) để được số Bell.
7. **Đối tượng là phân hoạch hay chu trình của hoán vị?** Nếu là chu trình, xem xét số Stirling loại một.

Việc xác định đúng đối tượng được đếm thường quan trọng hơn việc nhớ một công thức.

## 18. Những lỗi thường gặp

- **Nhầm nhóm có nhãn với nhóm không nhãn:** đổi thứ tự các khối không tạo phân hoạch mới.
- **Cho phép nhóm rỗng khi dùng \(S(n,k)\):** định nghĩa số Stirling loại hai yêu cầu mọi khối không rỗng.
- **Nhầm \(S(n,k)\) với \(c(n,k)\):** loại hai đếm phân hoạch tập; loại một đếm hoán vị theo số chu trình.
- **Quên trường hợp \(S(0,0)=1\):** tập rỗng có một phân hoạch rỗng.
- **Dùng sai truy hồi:** hệ số \(k\) thuộc truy hồi loại hai; hệ số \(n-1\) thuộc truy hồi loại một không dấu.
- **Quên hệ số \(k!\) khi nhóm được gắn nhãn:** \(S(n,k)\) đếm nhóm không nhãn.
- **Dùng \(k^n\) cho bài toán yêu cầu mọi nhóm không rỗng:** \(k^n\) cho phép hộp rỗng.
- **Đếm đôi các khối:** hoán đổi hai khối không nhãn không tạo cách mới.
- **Áp dụng công thức bao hàm – loại trừ sai dấu:** phải luân phiên dấu theo số nhãn bị loại.
- **Cập nhật quy hoạch động sai chiều:** mảng một chiều cần duyệt \(k\) giảm để giữ dữ liệu hàng trước.
- **Bỏ qua giới hạn số nguyên:** số Stirling tăng nhanh và có thể vượt kiểu số nguyên cố định.

## 19. Tự kiểm tra

1. Số Stirling loại hai \(S(n,k)\) đếm đối tượng nào?
2. Vì sao \(S(0,0)=1\)?
3. Giải thích hai trường hợp trong truy hồi \(S(n,k)=kS(n-1,k)+S(n-1,k-1)\).
4. Tính \(S(4,2)\) bằng truy hồi.
5. Vì sao \(S(n,2)=2^{n-1}-1\) với \(n\geq2\)?
6. Số hàm toàn ánh từ tập \(n\) phần tử đến tập \(k\) phần tử là bao nhiêu?
7. Phân biệt \(k^n\), \(k!S(n,k)\) và \(S(n,k)\).
8. Số Bell \(B_n\) liên hệ với số Stirling loại hai như thế nào?
9. Số Stirling loại một không dấu \(c(n,k)\) đếm điều gì?
10. Vì sao truy hồi loại một có hệ số \(n-1\)?
11. Công thức \(x^n=\sum_{k=0}^{n}S(n,k)x^{\underline k}\) biểu diễn mối liên hệ nào?
12. Vì sao quy hoạch động một chiều cập nhật \(k\) theo chiều giảm?

**Gợi ý trả lời:**

1. Số phân hoạch tập \(n\) phần tử phân biệt thành \(k\) khối không rỗng, không nhãn.
2. Tập rỗng có đúng một phân hoạch gồm không khối nào.
3. Phần tử mới đứng riêng tạo \(S(n-1,k-1)\) cách; nếu được thêm vào một trong \(k\) khối cũ thì có \(kS(n-1,k)\) cách.
4. \(S(4,2)=2S(3,2)+S(3,1)=2\cdot3+1=7\).
5. Cố định phần tử 1 trong một khối; chọn một tập con không rỗng của \(n-1\) phần tử còn lại để đi cùng nó, nhưng không chọn tất cả.
6. \(k!S(n,k)\).
7. \(k^n\) cho hộp có nhãn và có thể rỗng; \(k!S(n,k)\) cho hộp có nhãn, không rỗng; \(S(n,k)\) cho nhóm không nhãn, không rỗng.
8. \(B_n=\sum_{k=0}^{n}S(n,k)\).
9. Số hoán vị của \(n\) phần tử có đúng \(k\) chu trình rời nhau.
10. Phần tử mới có thể được chèn sau một trong \(n-1\) phần tử đã có.
11. Chuyển đổi giữa lũy thừa thường và giai thừa giảm.
12. Để giá trị **dp[j - 1]** vẫn thuộc hàng trước khi dùng trong công thức truy hồi.

## 20. Kết nối với các chủ đề tiếp theo

Số Stirling loại hai mô tả cách chia tập nhãn thành các khối không rỗng; số Bell cộng các khả năng theo số khối; số Stirling loại một phân loại hoán vị theo số chu trình. Các công thức truy hồi xuất phát trực tiếp từ việc xét vị trí của phần tử mới, còn công thức tường minh dùng nguyên lý bao hàm – loại trừ để đếm các hàm toàn ánh.

Trong tổ hợp nâng cao, các số Stirling còn là hệ số chuyển đổi giữa lũy thừa thường và giai thừa. Chúng kết nối phép đếm cấu trúc, quan hệ tương đương, hàm sinh và quy hoạch động. Khi giải một bài toán chia nhóm, hãy xác định rõ nhóm có nhãn hay không, có được rỗng hay không và đối tượng đang đếm là phân hoạch hay chu trình trước khi chọn công thức.
