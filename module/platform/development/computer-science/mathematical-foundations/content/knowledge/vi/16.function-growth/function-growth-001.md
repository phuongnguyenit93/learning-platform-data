# Lũy thừa, hàm mũ và logarit

Trong khoa học máy tính, kích thước đầu vào tăng có thể làm số phép tính tăng theo những cách rất khác nhau. Một thuật toán có thể cần số bước tỷ lệ với \(\log n\), \(n^2\), hoặc \(2^n\). Để mô tả và so sánh các tốc độ tăng trưởng này, ta cần hiểu **lũy thừa**, **hàm mũ** và **logarit**.

Ba khái niệm có liên hệ nhưng không giống nhau. Lũy thừa là phép toán tạo ra \(a^b\); hàm mũ xem biến nằm ở số mũ, như \(f(x)=a^x\); còn logarit là phép toán ngược, trả lời câu hỏi cần nâng cơ số lên số mũ nào để được một giá trị đã cho. Những quan hệ này là công cụ cơ bản khi phân tích số phép lặp, độ sâu cây tìm kiếm, kích thước không gian trạng thái và độ phức tạp thuật toán.

## 1. Lũy thừa và các thành phần

Với số thực \(a\) và số nguyên dương \(n\), lũy thừa:

\[
a^n=\underbrace{a\cdot a\cdots a}_{n\text{ thừa số}}
\]

được gọi là \(a\) mũ \(n\). Trong đó:

- \(a\) là **cơ số**.
- \(n\) là **số mũ**.
- \(a^n\) là **giá trị lũy thừa**.

Ví dụ:

\[
2^4=2\cdot2\cdot2\cdot2=16.
\]

Với quy ước thông dụng, \(a^0=1\) khi \(a\ne0\), và \(a^{-n}=1/a^n\) khi \(a\ne0\). Chẳng hạn:

\[
5^0=1,\qquad 2^{-3}=\frac1{2^3}=\frac18.
\]

Với số mũ hữu tỉ, nếu biểu thức có nghĩa trong tập số thực:

\[
a^{1/n}=\sqrt[n]{a}.
\]

Ví dụ \(27^{1/3}=3\). Với số mũ thực tổng quát, cách định nghĩa chuẩn của \(a^x\) trong giải tích thường yêu cầu \(a>0\).

## 2. Các quy tắc lũy thừa

Với các biểu thức có nghĩa và cơ số thích hợp, ta có:

**Nhân hai lũy thừa cùng cơ số**

\[
a^m\cdot a^n=a^{m+n}.
\]

**Chia hai lũy thừa cùng cơ số**

\[
\frac{a^m}{a^n}=a^{m-n},\qquad a\ne0.
\]

**Lũy thừa của một lũy thừa**

\[
(a^m)^n=a^{mn}.
\]

**Lũy thừa của tích**

\[
(ab)^n=a^n b^n.
\]

**Lũy thừa của thương**

\[
\left(\frac ab\right)^n=\frac{a^n}{b^n},\qquad b\ne0.
\]

Ví dụ:

\[
2^3\cdot2^5=2^8=256,
\]

\[
\frac{3^7}{3^2}=3^5=243,
\]

\[
(5^2)^3=5^6.
\]

Các quy tắc này giúp rút gọn biểu thức, so sánh số lớn và phân tích số phép toán. Cần chú ý điều kiện cơ số khác 0 khi chia hoặc dùng số mũ âm.

## 3. Hàm lũy thừa và hàm mũ

Hai dạng hàm thường gặp có vị trí biến khác nhau.

### 3.1. Hàm lũy thừa

Hàm lũy thừa có dạng:

\[
f(x)=x^k,
\]

trong đó \(k\) là hằng số. Ví dụ:

\[
f(x)=x^2,\qquad g(x)=x^3,\qquad h(x)=\sqrt{x}=x^{1/2}.
\]

Với số mũ nguyên dương \(k\), hàm \(x^k\) là một hàm đa thức đơn thức và thường được gọi là tăng trưởng đa thức bậc \(k\) khi xét \(x\) lớn, dương.

### 3.2. Hàm mũ

Hàm mũ có dạng:

\[
f(x)=a^x,
\]

trong đó cơ số \(a\) là hằng số thỏa:

\[
a>0,\qquad a\ne1.
\]

Ở đây biến \(x\) nằm ở số mũ. Một số ví dụ:

\[
2^x,\qquad 10^x,\qquad \left(\frac12\right)^x.
\]

Nếu \(a>1\), hàm \(a^x\) tăng nghiêm ngặt theo \(x\). Nếu \(0<a<1\), hàm giảm nghiêm ngặt. Trường hợp \(a=1\) tạo hàm hằng \(1^x=1\), không thể hiện tăng trưởng mũ.

### 3.3. Phân biệt qua ví dụ

| Biểu thức | Dạng | Vị trí biến |
|---|---|---|
| \(x^5\) | Hàm lũy thừa | Cơ số |
| \(5^x\) | Hàm mũ | Số mũ |
| \(x^{1/2}\) | Hàm lũy thừa | Cơ số |
| \(2^x\) | Hàm mũ | Số mũ |

Hai hàm \(x^5\) và \(5^x\) có thể có giá trị gần nhau tại một số điểm, nhưng tốc độ tăng khi \(x\) lớn rất khác nhau: hàm mũ \(5^x\) cuối cùng vượt xa mọi đa thức cố định \(x^k\).

## 4. Logarit là phép toán ngược của hàm mũ

Với cơ số \(a>0\), \(a\ne1\), và \(y>0\), logarit cơ số \(a\) của \(y\) là số \(x\) thỏa:

\[
a^x=y.
\]

Ta viết:

\[
x=\log_a y.
\]

Do đó:

\[
\boxed{\log_a y=x\iff a^x=y}.
\]

Ví dụ:

\[
\log_2 8=3
\]

vì \(2^3=8\), và:

\[
\log_{10}1000=3
\]

vì \(10^3=1000\).

Điều kiện \(y>0\) là thiết yếu đối với logarit thực. Logarit của 0 hoặc số âm không được xác định trong tập số thực.

## 5. Các cơ số logarit thường dùng

### 5.1. Logarit cơ số 2

\[
\log_2 n
\]

thường xuất hiện khi đếm số lần chia đôi một kích thước hoặc độ sâu của cây nhị phân.

Ví dụ:

\[
\log_2 8=3,\qquad \log_2 1024=10.
\]

### 5.2. Logarit thập phân

\[
\log_{10}n
\]

thường được dùng trong biểu diễn số thập phân và các thang đo theo lũy thừa của 10.

Ví dụ \(\log_{10}100000=5\).

### 5.3. Logarit tự nhiên

Logarit cơ số \(e\) được ký hiệu:

\[
\ln x=\log_e x,
\]

trong đó \(e\approx2.71828\). Logarit tự nhiên thường xuất hiện trong giải tích, mô hình tăng trưởng liên tục và phân tích thuật toán.

## 6. Quy tắc logarit

Với \(x,y>0\) và cơ số \(a>0,\ a\ne1\):

**Logarit của tích**

\[
\log_a(xy)=\log_a x+\log_a y.
\]

**Logarit của thương**

\[
\log_a\left(\frac xy\right)=\log_a x-\log_a y.
\]

**Logarit của lũy thừa**

\[
\log_a(x^r)=r\log_a x.
\]

**Logarit của chính cơ số**

\[
\log_a a=1.
\]

**Logarit của 1**

\[
\log_a1=0.
\]

**Đổi cơ số**

\[
\boxed{\log_a x=\frac{\log_b x}{\log_b a}}
\]

với \(b>0,\ b\ne1\).

Ví dụ:

\[
\log_2 32=\log_2(2^5)=5,
\]

\[
\log_2 40=\log_2(8\cdot5)=3+\log_2 5.
\]

Quy tắc tích chuyển phép nhân thành phép cộng; quy tắc lũy thừa đưa số mũ xuống phía trước. Đây là lý do logarit hữu ích khi xử lý các tích lớn hoặc các phương trình có biến ở số mũ.

## 7. Quan hệ nghịch đảo giữa hàm mũ và logarit

Hàm mũ \(f(x)=a^x\) và logarit \(g(x)=\log_a x\) là hai hàm ngược của nhau khi \(a>0,\ a\ne1\):

\[
\log_a(a^x)=x,
\]

\[
a^{\log_a x}=x\qquad(x>0).
\]

Vì thế:

- Hàm mũ nhận số mũ và tạo ra giá trị dương.
- Logarit nhận một giá trị dương và trả về số mũ cần thiết.

Ví dụ, nếu một cấu trúc có \(2^k\) trạng thái và có \(n\) trạng thái tất cả, số bit \(k\) cần thiết thỏa:

\[
2^k=n\Rightarrow k=\log_2 n.
\]

## 8. So sánh tốc độ tăng trưởng

Khi phân tích thuật toán, ta thường xét \(n\) là kích thước đầu vào và quan tâm đến hành vi khi \(n\) lớn. Ba nhóm hàm cơ bản có thứ tự tăng trưởng:

\[
\log n\quad\prec\quad n^k\quad\prec\quad a^n
\]

với \(k>0\), \(a>1\) cố định. Ký hiệu \(\prec\) ở đây biểu thị hàm bên trái tăng chậm hơn hàm bên phải khi \(n\rightarrow\infty\).

### 8.1. Logarit tăng chậm

Hàm \(\log n\) tăng chậm. Khi \(n\) nhân đôi, logarit cơ số 2 chỉ tăng thêm 1:

\[
\log_2(2n)=\log_2 n+1.
\]

Đó là lý do các thuật toán liên tục chia đôi miền tìm kiếm thường có số bước tăng theo logarit.

### 8.2. Đa thức

Hàm \(n^k\) tăng nhanh hơn logarit với \(k>0\), nhưng chậm hơn hàm mũ \(a^n\) với \(a>1\) cố định.

Ví dụ, thuật toán có hai vòng lặp lồng nhau, mỗi vòng chạy \(n\) lần, thường thực hiện số thao tác tỷ lệ với \(n^2\).

### 8.3. Hàm mũ

Hàm \(a^n\) tăng rất nhanh khi \(a>1\). Nếu tăng \(n\) thêm 1:

\[
a^{n+1}=a\cdot a^n.
\]

Giá trị được nhân với cùng một hệ số \(a\) ở mỗi bước. Ví dụ, số chuỗi bit độ dài \(n\) là \(2^n\), vì mỗi vị trí có hai lựa chọn độc lập.

### 8.4. Bảng minh họa

| \(n\) | \(\log_2 n\) | \(n^2\) | \(2^n\) |
|---:|---:|---:|---:|
| 4 | 2 | 16 | 16 |
| 8 | 3 | 64 | 256 |
| 16 | 4 | 256 | 65.536 |
| 32 | 5 | 1.024 | 4.294.967.296 |
| 64 | 6 | 4.096 | \(1,84\times10^{19}\) |

Ở \(n=4\), \(n^2\) và \(2^n\) bằng nhau. Khi \(n\) lớn hơn, \(2^n\) nhanh chóng vượt xa \(n^2\).

## 9. Một số giới hạn tăng trưởng quan trọng

Các quan hệ sau là nền tảng cho so sánh tiệm cận:

\[
\lim_{n\to\infty}\frac{\log n}{n^k}=0
\qquad(k>0),
\]

\[
\lim_{n\to\infty}\frac{n^k}{a^n}=0
\qquad(k>0,\ a>1).
\]

Điều đó có nghĩa:

- Mọi lũy thừa dương của \(n\) cuối cùng vượt xa \(\log n\).
- Mọi hàm mũ có cơ số lớn hơn 1 cố định cuối cùng vượt xa mọi đa thức cố định.

Đổi cơ số logarit chỉ nhân với một hằng số:

\[
\log_a n=\frac{\ln n}{\ln a}.
\]

Vì vậy, trong phân tích Big-O, logarit ở các cơ số cố định lớn hơn 1 tương đương nhau:

\[
\log_2 n=\Theta(\log_{10}n)=\Theta(\ln n).
\]

Không nên kết luận hai hàm có cùng tốc độ tăng chỉ vì chúng có cùng hình dạng ở một vài giá trị nhỏ; cần xét quan hệ khi \(n\) tiến tới vô hạn.

## 10. Ứng dụng trong phân tích thuật toán

### 10.1. Tìm kiếm nhị phân

Trong một dãy đã sắp xếp, tìm kiếm nhị phân loại bỏ khoảng một nửa phạm vi tìm kiếm sau mỗi bước. Nếu ban đầu có \(n\) phần tử, sau \(k\) bước kích thước vùng còn lại xấp xỉ:

\[
\frac{n}{2^k}.
\]

Để vùng còn lại có kích thước không quá 1, cần:

\[
\frac{n}{2^k}\le1
\Rightarrow 2^k\ge n
\Rightarrow k\ge\log_2 n.
\]

Do đó số bước tìm kiếm nhị phân là \(O(\log n)\).

### 10.2. Duyệt mọi chuỗi bit

Một chuỗi bit độ dài \(n\) có hai lựa chọn ở mỗi vị trí. Số chuỗi khác nhau là:

\[
2\cdot2\cdots2=2^n.
\]

Nếu thuật toán cần duyệt mọi chuỗi, số trường hợp tăng theo hàm mũ. Với \(n=20\), đã có \(2^{20}=1.048.576\) chuỗi.

### 10.3. Số chữ số của một số nguyên

Với số nguyên dương \(N\), số chữ số thập phân của nó là:

\[
d=\lfloor\log_{10}N\rfloor+1.
\]

Ví dụ \(N=999\) có:

\[
\lfloor\log_{10}999\rfloor+1=2+1=3
\]

chữ số.

Trong máy tính, công thức này là mô hình toán học; khi triển khai, cần xét kiểu số, số 0 và số âm. Số 0 có một chữ số, còn số âm thường tính thêm ký tự dấu nếu đang đếm độ dài chuỗi biểu diễn.

### 10.4. Số bit cần để biểu diễn

Với số nguyên không âm \(N\ge1\), số bit tối thiểu để biểu diễn nhị phân là:

\[
b=\lfloor\log_2 N\rfloor+1.
\]

Với \(N=0\), cần ít nhất một bit theo cách biểu diễn thông thường. Nếu biểu diễn số có dấu hoặc dùng định dạng máy cụ thể, cần tính thêm quy tắc dành cho dấu và miền kiểu.

## 11. Giải phương trình mũ và logarit

Khi biến xuất hiện ở số mũ, logarit giúp đưa biến xuống vị trí dễ giải hơn.

**Ví dụ 1.**

\[
2^x=32=2^5\Rightarrow x=5.
\]

**Ví dụ 2.**

\[
3^x=10\Rightarrow x=\log_3 10
=\frac{\ln10}{\ln3}.
\]

**Ví dụ 3.**

\[
\log_2(x-1)=3.
\]

Điều kiện là \(x-1>0\). Từ định nghĩa logarit:

\[
x-1=2^3=8\Rightarrow x=9.
\]

Luôn kiểm tra điều kiện xác định của logarit trước khi giải và kiểm tra lại nghiệm trong phương trình ban đầu.

## 12. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Nhầm \(x^a\) với \(a^x\) | Một biểu thức có biến ở cơ số, biểu thức kia có biến ở số mũ | Xác định rõ biến nằm ở vị trí nào |
| Cho rằng \(a^x\) tăng với mọi \(a>0\) | Nếu \(0<a<1\), hàm giảm | Phân biệt \(a>1\) và \(0<a<1\) |
| Tính \(\log_a x\) khi \(x\le0\) trong số thực | Logarit thực chỉ xác định với đối số dương | Kiểm tra miền xác định |
| Viết \(\log(x+y)=\log x+\log y\) | Logarit biến tích thành tổng, không biến tổng thành tổng | Dùng đúng quy tắc logarit của tích |
| Quên điều kiện cơ số logarit | Cơ số phải dương và khác 1 | Ghi \(a>0,\ a\ne1\) |
| Cho rằng đổi cơ số làm thay đổi bậc tăng trưởng | Các cơ số cố định chỉ khác nhau bởi hằng số nhân | Dùng công thức đổi cơ số |
| Xem \(2^n\) và \(n^2\) tương đương vì có lúc bằng nhau | Tốc độ tăng tiệm cận khác nhau | So sánh khi \(n\to\infty\) |
| Dùng logarit để tính trực tiếp mọi giá trị nguyên mà bỏ qua làm tròn | Kết quả số thực có thể sai lệch gần ranh giới | Dùng phép toán số nguyên an toàn khi cần kết quả chính xác |

## 13. Bài tập tự kiểm tra

**Câu 1.** Rút gọn \(3^4\cdot3^2\) và \((2^3)^4\).

**Câu 2.** Tính \(\log_2 64\), \(\log_{10}0.01\) và \(\log_3 1\).

**Câu 3.** Giải phương trình \(5^{x-1}=125\).

**Câu 4.** Giải phương trình \(\log_2(x+3)=4\) và nêu điều kiện xác định.

**Câu 5.** Vì sao đổi cơ số logarit không làm thay đổi lớp Big-Theta của hàm \(\log n\)?

**Câu 6.** Một thuật toán chia đôi dữ liệu ở mỗi bước. Với \(n=1024\), cần khoảng bao nhiêu lần chia đôi để còn một phần tử?

**Câu 7.** Có bao nhiêu chuỗi bit độ dài 12?

### Gợi ý đáp án

1. \(3^4\cdot3^2=3^6=729\); \((2^3)^4=2^{12}=4096\).
2. \(\log_2 64=6\); \(\log_{10}0.01=-2\); \(\log_3 1=0\).
3. \(125=5^3\), nên \(x-1=3\), \(x=4\).
4. Điều kiện \(x+3>0\), tức \(x>-3\). Ta có \(x+3=2^4=16\), nên \(x=13\), thỏa điều kiện.
5. Vì \(\log_a n=\ln n/\ln a\), trong đó \(1/\ln a\) là hằng số dương khi \(a>0,\ a\ne1\) và \(a\) cố định.
6. \(\log_2 1024=10\) lần chia đôi.
7. \(2^{12}=4096\) chuỗi.

## Kết luận

Lũy thừa \(a^n\) là phép nâng cơ số lên số mũ; hàm mũ \(a^x\) có biến ở số mũ; logarit \(\log_a x\) là phép toán ngược của hàm mũ. Các quy tắc lũy thừa và logarit giúp biến đổi biểu thức, giải phương trình và so sánh tốc độ tăng trưởng. Trong phân tích thuật toán, logarit thường mô tả quá trình chia đôi, đa thức mô tả nhiều vòng lặp lồng nhau, còn hàm mũ mô tả việc xét mọi tổ hợp của nhiều lựa chọn nhị phân.
