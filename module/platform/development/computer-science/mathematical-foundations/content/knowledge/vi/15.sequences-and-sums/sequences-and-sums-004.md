# Cấp số nhân và tổng cấp số nhân hữu hạn

Một số đại lượng thay đổi bằng cách nhân với cùng một hệ số qua mỗi bước. Số lượng bản sao sau mỗi vòng tăng gấp đôi, giá trị còn lại sau mỗi lần giảm một nửa, hoặc một khoản tiền tăng theo cùng tỷ lệ phần trăm mỗi kỳ. Những quá trình như vậy được mô hình hóa bằng **cấp số nhân**.

Khi cần cộng các giá trị qua nhiều bước, ta gặp **tổng cấp số nhân hữu hạn**. Công thức tổng giúp tính nhanh tổng của rất nhiều số hạng mà không phải cộng từng số một. Trong khoa học máy tính, cấu trúc này xuất hiện khi phân tích thuật toán có kích thước tăng hoặc giảm theo hệ số cố định, cây phân cấp, phân tích vòng lặp và các mô hình tăng trưởng theo cấp số nhân.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS. Việc hiểu dãy và tổng cấp số nhân giúp người học mô tả sự thay đổi theo bước, suy ra công thức tổng quát và phân tích tổng chi phí của thuật toán.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận biết một dãy là cấp số nhân và xác định công bội.
- Viết số hạng tổng quát khi biết số hạng đầu và công bội.
- Tính một số hạng bất kỳ của cấp số nhân.
- Tính tổng hữu hạn của n số hạng khi công bội khác 1 hoặc bằng 1.
- Giải thích và chứng minh công thức tổng bằng phép nhân và trừ hai biểu thức.
- Xử lý các trường hợp công bội bằng 0, âm, lớn hơn 1 hoặc nằm giữa 0 và 1.
- Mô hình hóa bài toán thực tế bằng cấp số nhân và tổng cấp số nhân.
- Nhận diện tổng hình học trong phân tích độ phức tạp thuật toán.

## 1. Dãy cấp số nhân

Một dãy số \(a_1,a_2,\ldots\) được gọi là **cấp số nhân** nếu tồn tại một hằng số r sao cho mỗi số hạng sau bằng số hạng trước nhân với r:

\[
a_{n+1}=r\,a_n
\]

Hằng số r được gọi là **công bội** (common ratio) của cấp số nhân.

Ví dụ:

\[
3,\ 6,\ 12,\ 24,\ 48,\ldots
\]

Đây là cấp số nhân có số hạng đầu \(a_1=3\) và công bội \(r=2\), vì mỗi số hạng bằng số đứng ngay trước nhân 2.

Một ví dụ khác:

\[
81,\ 27,\ 9,\ 3,\ 1,\ldots
\]

Có \(a_1=81\) và \(r=\frac13\).

### 1.1. Cách nhận biết công bội

Nếu \(a_n\ne0\), ta có thể tính:

\[
r=\frac{a_{n+1}}{a_n}
\]

Một dãy là cấp số nhân nếu tỉ số giữa hai số hạng liên tiếp không đổi ở mọi vị trí mà phép chia được xác định.

Ví dụ, với dãy:

\[
5,\ -10,\ 20,\ -40,\ 80,\ldots
\]

Ta có:

\[
\frac{-10}{5}=-2,\quad
\frac{20}{-10}=-2,\quad
\frac{-40}{20}=-2
\]

Do đó công bội là \(r=-2\).

Không nên chỉ kiểm tra một cặp số hạng. Cần xác minh cùng một tỉ số áp dụng cho toàn dãy. Nếu một số hạng bằng 0, cách dùng phép chia có thể không phù hợp; khi đó hãy kiểm tra trực tiếp điều kiện \(a_{n+1}=r a_n\).

### 1.2. Số hạng tổng quát

Với số hạng đầu \(a_1\) và công bội r:

\[
\begin{aligned}
a_2&=a_1r\\
a_3&=a_1r^2\\
a_4&=a_1r^3\\
&\ \vdots
\end{aligned}
\]

Vì vậy, số hạng thứ n là:

\[
\boxed{a_n=a_1r^{n-1}}
\]

Số mũ là n−1 vì để đi từ số hạng đầu đến số hạng thứ n, ta nhân với r đúng n−1 lần.

Nếu dãy được đánh chỉ số từ 0 với số hạng đầu \(a_0\), công thức tương ứng là:

\[
\boxed{a_n=a_0r^n}
\]

Hai công thức cùng mô tả một quy luật, chỉ khác cách đánh chỉ số. Cần xác định rõ số hạng đầu được gọi là \(a_0\) hay \(a_1\) trước khi thay số.

### 1.3. Ví dụ tính số hạng

Cho cấp số nhân có \(a_1=4\), \(r=3\). Tính số hạng thứ sáu.

Áp dụng công thức:

\[
a_6=a_1r^{6-1}=4\cdot3^5
\]

Vì \(3^5=243\), ta được:

\[
a_6=4\cdot243=972
\]

### 1.4. Công bội đặc biệt

**Công bội \(r=1\).** Mọi số hạng đều bằng số hạng đầu:

\[
a_n=a_1
\]

Ví dụ: \(7,7,7,7,\ldots\).

**Công bội \(r=0\).** Nếu \(a_1\) bất kỳ, dãy bắt đầu bằng \(a_1\), sau đó mọi số hạng đều bằng 0:

\[
a_1,0,0,0,\ldots
\]

**Công bội âm.** Dấu của các số hạng thường luân phiên nếu số hạng đầu khác 0. Ví dụ với r = −2:

\[
1,-2,4,-8,16,\ldots
\]

**Công bội có trị tuyệt đối nhỏ hơn 1.** Nếu \(0<|r|<1\), độ lớn của các số hạng giảm dần về 0, dù dấu có thể luân phiên khi r âm.

**Công bội có trị tuyệt đối lớn hơn 1.** Nếu \(|r|>1\) và \(a_1\ne0\), độ lớn các số hạng tăng theo cấp số nhân.

## 2. Tổng cấp số nhân hữu hạn

Tổng của n số hạng đầu tiên của cấp số nhân được ký hiệu:

\[
S_n=a_1+a_2+\cdots+a_n
\]

Thay công thức số hạng tổng quát:

\[
S_n=a_1+a_1r+a_1r^2+\cdots+a_1r^{n-1}
\]

Đặt \(a_1\) ra ngoài:

\[
S_n=a_1(1+r+r^2+\cdots+r^{n-1})
\]

### 2.1. Công thức khi công bội khác 1

Nếu \(r\ne1\), tổng n số hạng đầu là:

\[
\boxed{S_n=a_1\frac{1-r^n}{1-r}}
\]

Có thể viết dạng tương đương:

\[
\boxed{S_n=a_1\frac{r^n-1}{r-1}}
\]

Hai biểu thức bằng nhau vì cả tử và mẫu ở dạng thứ hai đều là đối của tử và mẫu ở dạng thứ nhất.

### 2.2. Công thức khi công bội bằng 1

Khi r = 1, mọi số hạng đều bằng \(a_1\), nên:

\[
\boxed{S_n=na_1}
\]

Không thay r = 1 vào công thức phân thức ở phần trước vì mẫu số \(1-r\) bằng 0. Trường hợp này cần dùng công thức riêng.

### 2.3. Bảng tóm tắt

| Điều kiện | Số hạng thứ n | Tổng n số hạng đầu |
|---|---|---|
| \(r\ne1\) | \(a_n=a_1r^{n-1}\) | \(S_n=a_1\dfrac{1-r^n}{1-r}\) |
| \(r=1\) | \(a_n=a_1\) | \(S_n=na_1\) |

Với n là số nguyên dương. Nếu dãy đánh chỉ số từ 0 và có số hạng đầu \(a_0\), tổng n số hạng \(a_0\) đến \(a_{n-1}\) là \(a_0(1-r^n)/(1-r)\) khi r khác 1.

## 3. Chứng minh công thức tổng hữu hạn

Ta bắt đầu từ:

\[
S_n=a_1+a_1r+a_1r^2+\cdots+a_1r^{n-1}
\]

Nhân hai vế với r:

\[
rS_n=a_1r+a_1r^2+\cdots+a_1r^{n-1}+a_1r^n
\]

Lấy biểu thức thứ nhất trừ biểu thức thứ hai. Các số hạng ở giữa triệt tiêu từng cặp:

\[
S_n-rS_n=a_1-a_1r^n
\]

Đặt nhân tử chung:

\[
S_n(1-r)=a_1(1-r^n)
\]

Nếu \(r\ne1\), chia hai vế cho \(1-r\):

\[
S_n=a_1\frac{1-r^n}{1-r}
\]

Đó là công thức tổng cấp số nhân hữu hạn.

Nếu \(r=1\), phép chia trên không hợp lệ. Trở lại định nghĩa, ta có n số hạng đều bằng \(a_1\), nên \(S_n=na_1\).

### 3.1. Vì sao phép triệt tiêu hoạt động?

Các số hạng của tổng cấp số nhân có dạng liên tiếp:

\[
a_1,\ a_1r,\ a_1r^2,\ldots,a_1r^{n-1}
\]

Khi nhân toàn bộ tổng với r, mỗi số hạng dịch sang vị trí kế tiếp:

\[
a_1r,\ a_1r^2,\ldots,a_1r^{n-1},a_1r^n
\]

Hai dãy gần như giống nhau; khi trừ, tất cả các số hạng ở giữa bị khử, chỉ còn số hạng đầu và số hạng cuối. Đây là lý do công thức có thể tính tổng n số hạng chỉ bằng một lũy thừa và vài phép toán.

## 4. Ví dụ tính tổng

### 4.1. Công bội lớn hơn 1

Tính tổng năm số hạng đầu của dãy:

\[
2,\ 6,\ 18,\ 54,\ 162,\ldots
\]

Ta có \(a_1=2\), \(r=3\), \(n=5\). Vì \(r\ne1\):

\[
S_5=2\cdot\frac{1-3^5}{1-3}
\]

\[
=2\cdot\frac{1-243}{-2}=242
\]

Kiểm tra bằng cách cộng trực tiếp:

\[
2+6+18+54+162=242
\]

### 4.2. Công bội nằm giữa 0 và 1

Tính:

\[
16+8+4+2
\]

Đây là cấp số nhân có \(a_1=16\), \(r=\frac12\), \(n=4\):

\[
S_4=16\cdot
\frac{1-(\frac12)^4}{1-\frac12}
\]

\[
=16\cdot\frac{1-\frac1{16}}{\frac12}
=16\cdot\frac{15}{16}\cdot2
=30
\]

Tổng bằng 30.

### 4.3. Công bội âm

Tính tổng:

\[
16-8+4-2
\]

Ta có \(a_1=16\), \(r=-\frac12\), \(n=4\):

\[
S_4=16\cdot
\frac{1-(-\frac12)^4}{1-(-\frac12)}
\]

\[
=16\cdot\frac{1-\frac1{16}}{\frac32}
=16\cdot\frac{15}{16}\cdot\frac23
=10
\]

Dấu âm của công bội làm dấu các số hạng luân phiên; công thức tổng vẫn áp dụng bình thường.

### 4.4. Công bội bằng 1

Tính tổng 12 số hạng của dãy:

\[
5,\ 5,\ 5,\ 5,\ldots
\]

Vì r = 1 và \(a_1=5\):

\[
S_{12}=12\cdot5=60
\]

Không sử dụng công thức có mẫu \(1-r\) trong trường hợp này.

### 4.5. Công bội bằng 0

Cho dãy:

\[
9,\ 0,\ 0,\ 0,\ldots
\]

Với \(a_1=9\), r = 0. Tổng n số hạng đầu với n dương là:

\[
S_n=9
\]

Áp dụng công thức \(r\ne1\):

\[
S_n=9\cdot\frac{1-0^n}{1-0}=9
\]

Kết quả cũng đúng.

## 5. Tìm số hạng đầu, công bội hoặc số lượng số hạng

Ngoài việc tính số hạng và tổng, ta thường cần tìm ngược các tham số của cấp số nhân.

### 5.1. Tìm công bội từ hai số hạng

Nếu biết \(a_1\) và \(a_n\), với \(a_1\ne0\), ta có:

\[
a_n=a_1r^{n-1}
\]

Suy ra:

\[
r^{n-1}=\frac{a_n}{a_1}
\]

Việc tìm r cần xét nghiệm thực hoặc nguyên phù hợp với dữ kiện. Nếu n−1 chẵn, phương trình có thể có hai nghiệm trái dấu; không được tự động chỉ chọn căn dương khi đề bài chưa giới hạn r.

Ví dụ, nếu \(a_1=2\), \(a_4=54\), thì:

\[
2r^3=54\Rightarrow r^3=27\Rightarrow r=3
\]

### 5.2. Tìm số hạng đầu

Nếu biết \(a_n\), r và n:

\[
a_1=\frac{a_n}{r^{n-1}}
\]

Điều kiện là phép chia có nghĩa; đặc biệt, nếu r = 0 và n lớn hơn 1 thì \(a_n=0\) không đủ để xác định \(a_1\).

### 5.3. Tìm số lượng số hạng từ tổng

Với \(r\ne1\) và \(a_1\ne0\), nếu biết \(S_n\), \(a_1\) và r:

\[
S_n=a_1\frac{1-r^n}{1-r}
\]

Ta có thể biến đổi để tìm \(r^n\):

\[
r^n=1-\frac{S_n(1-r)}{a_1}
\]

Sau đó giải n bằng logarit nếu các dữ kiện cho phép và biểu thức phù hợp. Trong bài toán đếm số kỳ, n phải là số nguyên không âm hoặc số nguyên dương theo quy ước của đề bài; kết quả thực từ logarit cần được kiểm tra lại.

## 6. Tính chất tăng giảm của cấp số nhân

Số hạng tổng quát:

\[
a_n=a_1r^{n-1}
\]

cho biết độ lớn và dấu của số hạng thay đổi theo công bội.

| Điều kiện của r | Hành vi khi \(a_1>0\) |
|---|---|
| \(r>1\) | Số hạng dương tăng nghiêm ngặt |
| \(r=1\) | Dãy không đổi |
| \(0<r<1\) | Số hạng dương giảm dần về 0 |
| \(r=0\) | Từ số hạng thứ hai trở đi bằng 0 |
| \(-1<r<0\) | Dấu luân phiên, độ lớn giảm về 0 |
| \(r=-1\) | Hai giá trị luân phiên \(a_1\) và \(-a_1\) |
| \(r<-1\) | Dấu luân phiên, độ lớn tăng |

Nếu \(a_1<0\), dấu và chiều tăng giảm của giá trị số thay đổi tương ứng; bảng trên mô tả trường hợp \(a_1>0\). Nếu xét độ lớn, quy tắc tổng quát phụ thuộc vào \(|r|\):

- \(|r|>1\): độ lớn tăng theo cấp số nhân khi số hạng đầu khác 0.
- \(|r|<1\): độ lớn giảm về 0.
- \(|r|=1\): độ lớn không đổi.

### 6.1. Ví dụ tăng theo hệ số cố định

Một số lượng ban đầu là 200 và tăng 10% sau mỗi kỳ. Sau mỗi kỳ, số lượng mới bằng 110% số lượng trước:

\[
r=1+0.10=1.1
\]

Sau n kỳ, nếu kỳ đầu được xem là thời điểm 0:

\[
A_n=200(1.1)^n
\]

Đây là mô hình cấp số nhân. Cần phân biệt “sau n kỳ” với “số hạng thứ n” nếu dùng chỉ số bắt đầu từ 1.

### 6.2. Ví dụ giảm theo tỷ lệ cố định

Một dung lượng còn lại giảm 20% mỗi lần xử lý. Mỗi bước còn 80% giá trị trước:

\[
r=0.8
\]

Nếu ban đầu có 500 đơn vị, sau n lần:

\[
A_n=500(0.8)^n
\]

Khi n tăng, giá trị tiến gần 0 nhưng trong mô hình toán học không nhất thiết bằng 0 sau một số bước hữu hạn.

## 7. Ứng dụng của tổng cấp số nhân trong khoa học máy tính

Tổng cấp số nhân thường xuất hiện khi kích thước dữ liệu hoặc số lượng công việc thay đổi theo một hệ số cố định sau mỗi cấp hoặc mỗi vòng.

### 7.1. Tổng số nút của cây phân nhánh đều

Giả sử một cây có gốc và mỗi nút trong có đúng b nút con. Nếu gốc ở mức 0, số nút tối đa ở từng mức là:

\[
1,\ b,\ b^2,\ b^3,\ldots,b^h
\]

trong đó h là độ sâu của cây. Tổng số nút từ mức 0 đến mức h là:

\[
N=1+b+b^2+\cdots+b^h
\]

Với \(b\ne1\):

\[
\boxed{N=\frac{b^{h+1}-1}{b-1}}
\]

Nếu b = 1, cây chỉ có một nút ở mỗi mức nên \(N=h+1\).

Ví dụ, cây nhị phân đầy đủ có h = 3:

\[
N=1+2+4+8=15
\]

Theo công thức:

\[
N=\frac{2^4-1}{2-1}=15
\]

Đây là số nút tối đa khi mọi nút ở các mức trước h đều có đủ hai nút con.

### 7.2. Phân tích vòng lặp giảm một nửa

Xét quy trình xử lý n phần tử ở lượt đầu, sau đó mỗi lượt chỉ xử lý một nửa số phần tử của lượt trước:

\[
n,\ \frac n2,\ \frac n4,\ \frac n8,\ldots
\]

Nếu n là lũy thừa của 2 và ta dừng khi còn một phần tử, tổng số đơn vị công việc là:

\[
W=n+\frac n2+\frac n4+\cdots+1
\]

Đây là cấp số nhân có \(a_1=n\), \(r=\frac12\), số hạng cuối là 1. Vì \(n=2^k\), có \(k+1\) số hạng:

\[
W=n\cdot
\frac{1-(\frac12)^{k+1}}{1-\frac12}
=2n-1
\]

Do đó:

\[
W<2n
\]

Tổng công việc tăng tuyến tính theo n, nên có độ phức tạp \(O(n)\), dù số lượt xử lý chỉ tăng theo \(O(\log n)\).

Phải phân biệt số lượt lặp với tổng lượng công việc. Một vòng có thể xử lý nhiều phần tử; số vòng ít không tự động có nghĩa tổng chi phí nhỏ.

### 7.3. Phân tích vòng lặp tăng gấp đôi

Nếu số phần tử được xử lý mỗi lượt tăng gấp đôi:

\[
1,\ 2,\ 4,\ 8,\ldots,2^{k-1}
\]

thì tổng sau k lượt là:

\[
W=1+2+4+\cdots+2^{k-1}=2^k-1
\]

Tổng này tăng theo hàm mũ của k. Vì vậy, một quy trình mà lượng công việc tăng gấp đôi ở mỗi vòng có thể nhanh chóng trở nên tốn kém.

### 7.4. Chia để trị và tổng chi phí theo tầng

Trong một số thuật toán chia để trị, mỗi tầng của cây đệ quy có số bài toán con hoặc lượng công việc thay đổi theo một cấp số nhân. Nếu chi phí tại tầng i là:

\[
C_i=C_0r^i
\]

và có L tầng, tổng chi phí là:

\[
T=C_0+C_0r+\cdots+C_0r^{L-1}
\]

Khi \(r\ne1\):

\[
T=C_0\frac{1-r^L}{1-r}
\]

Phân tích này giúp ước lượng tổng công việc qua tất cả tầng. Tuy nhiên, cần xác định đúng chi phí của từng tầng và số tầng trước khi áp dụng công thức; không phải mọi truy hồi đều tạo thành một tổng hình học đơn giản.

### 7.5. Sao chép dữ liệu theo nhiều thế hệ

Giả sử mỗi nút trong một mạng tạo ra b bản sao mới ở bước tiếp theo. Số bản sao mới ở các bước có dạng:

\[
b,\ b^2,\ b^3,\ldots,b^n
\]

Tổng số bản sao mới qua n bước là:

\[
b+b^2+\cdots+b^n
=b\frac{b^n-1}{b-1}
\]

với \(b\ne1\). Mô hình này có thể dùng để ước lượng tải tạo bản sao, số tác vụ phát sinh hoặc quy mô lan truyền trong một hệ thống. Khi b lớn hơn 1, số lượng tăng rất nhanh và cần cơ chế giới hạn hoặc kiểm soát.

## 8. Phân biệt tổng hữu hạn và tổng vô hạn

Bài học này tập trung vào **tổng hữu hạn**, nghĩa là chỉ cộng một số lượng n số hạng xác định:

\[
S_n=a_1+a_1r+\cdots+a_1r^{n-1}
\]

Một khái niệm liên quan là tổng vô hạn:

\[
a_1+a_1r+a_1r^2+\cdots
\]

Tổng vô hạn không được hiểu đơn giản là áp dụng công thức hữu hạn với n bằng vô hạn. Ta phải xét giới hạn của tổng riêng \(S_n\). Khi \(|r|<1\), giới hạn tồn tại và bằng \(a_1/(1-r)\); nếu \(|r|\geq1\), tổng vô hạn thường không hội tụ, trừ một số trường hợp đặc biệt như dãy toàn số 0.

Ví dụ, với \(a_1=8\), \(r=\frac12\), tổng hữu hạn bốn số hạng là:

\[
8+4+2+1=15
\]

Trong khi tổng vô hạn có giá trị 16 theo giới hạn. Hai đối tượng khác nhau: tổng hữu hạn có số hạng cuối, tổng vô hạn được xác định bằng giới hạn.

## 9. Những lỗi thường gặp

**Nhầm số hạng thứ n với số hạng có số mũ n.** Nếu đánh chỉ số từ 1, công thức là \(a_n=a_1r^{n-1}\). Nếu đánh chỉ số từ 0, công thức là \(a_n=a_0r^n\).

**Quên trường hợp \(r=1\).** Công thức phân thức có mẫu \(1-r\), nên không áp dụng khi r = 1. Khi đó \(S_n=na_1\).

**Nhầm số số hạng với số mũ cuối.** Dãy từ \(a_1\) đến \(a_1r^{n-1}\) có n số hạng, nhưng số mũ lớn nhất là n−1.

**Dùng sai công bội.** Công bội là tỉ số số hạng sau chia số hạng trước, không phải hiệu giữa hai số hạng.

**Bỏ qua dấu âm của công bội.** Nếu r âm, dấu các số hạng luân phiên. Công thức tổng vẫn đúng, nhưng cần giữ dấu khi thay số.

**Chỉ xét \(r>0\).** Cấp số nhân có thể có công bội âm hoặc bằng 0.

**Dùng công thức tổng hữu hạn cho tổng vô hạn.** Tổng vô hạn cần xét hội tụ bằng giới hạn; không thể đơn giản thay n bằng vô hạn.

**Đánh giá sai độ phức tạp từ số vòng lặp.** Cần cộng chi phí mỗi vòng. Một vòng xử lý n phần tử và một vòng xử lý một phần tử có chi phí khác nhau.

**Quên kiểm tra số hạng đầu và chỉ số thời gian.** “Sau n kỳ” thường tương ứng \(a_0r^n\), còn “số hạng thứ n” theo cách đánh chỉ số từ 1 là \(a_1r^{n-1}\).

## 10. Quy trình giải bài toán cấp số nhân

Khi gặp bài toán, hãy làm theo các bước:

1. **Xác định dãy có phải cấp số nhân không.** Kiểm tra tỉ số giữa các số hạng liên tiếp hoặc điều kiện \(a_{n+1}=ra_n\).
2. **Xác định cách đánh chỉ số.** Ghi rõ số hạng đầu là \(a_0\) hay \(a_1\).
3. **Tìm số hạng đầu và công bội.** Ghi đơn vị và ý nghĩa của r nếu bài toán thực tế có tỷ lệ tăng/giảm.
4. **Chọn công thức phù hợp.** Dùng \(a_n=a_1r^{n-1}\) để tính số hạng; dùng công thức \(S_n\) để tính tổng.
5. **Kiểm tra trường hợp r.** Nếu r = 1, dùng \(S_n=na_1\); nếu r âm, giữ đúng dấu luân phiên.
6. **Đếm chính xác số số hạng.** Nếu bắt đầu ở mức 0 và kết thúc mức h, số mức là h+1.
7. **Kiểm tra kết quả.** Với n nhỏ, thử cộng trực tiếp hoặc viết vài số hạng để phát hiện sai lệch chỉ số.
8. **Khi phân tích thuật toán, cộng chi phí từng tầng/vòng.** Không chỉ đếm số vòng; hãy xác định công việc trong mỗi vòng.

## 11. Bài tập tự kiểm tra

### Bài 1: Xác định công bội

Cho dãy \(4,12,36,108,\ldots\). Tìm số hạng đầu và công bội.

**Đáp án:** \(a_1=4\), \(r=3\), vì mỗi số hạng sau bằng số trước nhân 3.

### Bài 2: Tính số hạng

Một cấp số nhân có \(a_1=5\), \(r=2\). Tính \(a_8\).

**Đáp án:** \(a_8=5\cdot2^7=640\).

### Bài 3: Tính tổng hữu hạn

Tính tổng sáu số hạng đầu của cấp số nhân \(3,6,12,\ldots\).

**Đáp án:** \(a_1=3\), \(r=2\), \(n=6\):

\[
S_6=3\frac{1-2^6}{1-2}
=3\cdot63=189
\]

### Bài 4: Trường hợp công bội bằng 1

Một dãy có 15 số hạng, mỗi số hạng đều bằng 4. Tính tổng.

**Đáp án:** \(r=1\), \(S_{15}=15\cdot4=60\).

### Bài 5: Công bội âm

Tính tổng bốn số hạng đầu của dãy \(8,-4,2,-1,\ldots\).

**Đáp án:** \(a_1=8\), \(r=-\frac12\), \(n=4\):

\[
S_4=8\frac{1-(-\frac12)^4}{1+\frac12}
=8\cdot\frac{15}{16}\cdot\frac23=5
\]

### Bài 6: Cây nhị phân

Một cây nhị phân đầy đủ có các mức từ 0 đến 4. Tính số nút tối đa.

**Đáp án:** \(1+2+4+8+16=31\), hoặc \((2^5-1)/(2-1)=31\).

### Bài 7: Tổng chi phí vòng lặp

Một thuật toán xử lý n phần tử, rồi nửa số phần tử, rồi tiếp tục giảm một nửa cho đến một phần tử. Nếu n là lũy thừa của 2, tổng số phần tử được xử lý là bao nhiêu?

**Đáp án:** \(n+n/2+\cdots+1=2n-1\). Tổng chi phí là \(O(n)\).

### Bài 8: Tăng gấp đôi

Một quy trình tạo ra 1 tác vụ ở bước đầu và số tác vụ mới tăng gấp đôi qua mỗi bước. Tổng số tác vụ mới trong 10 bước là bao nhiêu?

**Đáp án:** \(1+2+\cdots+2^9=2^{10}-1=1023\).

## Kết luận

Cấp số nhân là dãy mà mỗi số hạng được tạo bằng cách nhân số hạng trước với một công bội cố định. Số hạng thứ n có dạng \(a_n=a_1r^{n-1}\). Tổng n số hạng đầu có công thức \(S_n=a_1(1-r^n)/(1-r)\) khi \(r\ne1\), và \(S_n=na_1\) khi r = 1. Công thức tổng được chứng minh bằng cách nhân tổng với r rồi trừ hai biểu thức để các số hạng ở giữa triệt tiêu. Trong khoa học máy tính, tổng cấp số nhân giúp phân tích số nút theo tầng, công việc tăng hoặc giảm theo vòng và tổng chi phí của các quy trình phân cấp.
