# Hàm sinh thông thường của một dãy

Một dãy có thể chứa rất nhiều số hạng, nhưng đôi khi ta muốn nghiên cứu toàn bộ dãy cùng lúc thay vì xử lý từng số hạng riêng lẻ. **Hàm sinh thông thường** (ordinary generating function, viết tắt là OGF) thực hiện việc đó bằng cách mã hóa mỗi số hạng thành hệ số của một lũy thừa.

Với dãy \(a_0,a_1,a_2,\ldots\), ta tạo một chuỗi lũy thừa mà hệ số của \(x^n\) chính là \(a_n\). Những phép toán trên chuỗi lũy thừa khi đó phản ánh các phép toán trên dãy. Phép nhân hàm sinh tạo ra tổng chập, phép dịch nhân với lũy thừa của \(x\), còn một truy hồi có thể được chuyển thành phương trình đại số để tìm công thức cho các số hạng.

Bài học trình bày định nghĩa OGF, cách đọc và lấy hệ số, các hàm sinh cơ bản, quy tắc biến đổi, cách giải truy hồi bằng hàm sinh và cách diễn giải hàm sinh trong bài toán đếm.

## 1. Định nghĩa hàm sinh thông thường

Cho một dãy:

\[
a_0,a_1,a_2,\ldots
\]

Hàm sinh thông thường của dãy là chuỗi lũy thừa:

\[
\boxed{A(x)=\sum_{n=0}^{\infty}a_nx^n}
\]

Khai triển ra:

\[
A(x)=a_0+a_1x+a_2x^2+a_3x^3+\cdots
\]

Trong đó:

- \(a_n\) là số hạng ở chỉ số \(n\).
- \(x\) là biến hình thức.
- Hệ số của \(x^n\) lưu giữ thông tin \(a_n\).

Ví dụ, dãy \(1,2,3,4,\ldots\) có \(a_n=n+1\) nếu bắt đầu từ \(n=0\). Hàm sinh của nó là:

\[
A(x)=1+2x+3x^2+4x^3+\cdots
\]

Hàm sinh không làm mất số hạng của dãy: ta có thể khôi phục dãy bằng cách lấy hệ số tương ứng.

### Ký hiệu lấy hệ số

Ký hiệu:

\[
[x^n]A(x)
\]

nghĩa là hệ số đứng trước \(x^n\) trong \(A(x)\). Vì vậy:

\[
[x^n]A(x)=a_n
\]

Ví dụ, nếu:

\[
A(x)=5+3x+7x^2+2x^3+\cdots
\]

thì:

\[
[x^0]A(x)=5,\quad
[x^1]A(x)=3,\quad
[x^2]A(x)=7
\]

Ký hiệu lấy hệ số đặc biệt hữu ích khi ta đã biến đổi hàm sinh và muốn tìm lại một số hạng cụ thể.

## 2. Hàm sinh như chuỗi lũy thừa hình thức

Trong tổ hợp, OGF thường được xem trước hết là **chuỗi lũy thừa hình thức** (formal power series). Ta thao tác trên các hệ số theo quy tắc đại số mà chưa cần hỏi chuỗi có hội tụ khi thay một giá trị cụ thể cho \(x\) hay không.

Hai chuỗi:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n
\]

được xem là bằng nhau khi và chỉ khi:

\[
a_n=b_n\quad\text{với mọi }n\ge0
\]

Do đó, việc chứng minh hai hàm sinh bằng nhau tương đương với việc chứng minh mọi hệ số tương ứng bằng nhau.

### Khi nào cần xét hội tụ?

Nếu \(a_n\) là số thực hoặc số phức và ta muốn xem \(A(x)\) như một hàm số thông thường, cần xét miền hội tụ của chuỗi. Chuỗi có thể hội tụ với một số giá trị \(x\), phân kỳ với các giá trị khác.

Tuy nhiên, nhiều phép biến đổi tổ hợp chỉ cần thao tác hình thức trên hệ số. Chẳng hạn:

\[
1+x+x^2+\cdots=\frac{1}{1-x}
\]

được hiểu như đẳng thức chuỗi hình thức vì:

\[
(1-x)(1+x+x^2+\cdots)=1
\]

theo phép nhân và triệt tiêu hệ số. Nếu xét như chuỗi số thực hoặc số phức, biểu thức hình học này hội tụ khi \(|x|<1\).

Phân biệt hai cách nhìn giúp tránh yêu cầu hội tụ không cần thiết khi giải bài toán đếm.

## 3. Các hàm sinh cơ bản

Một số chuỗi quen thuộc có thể được dùng như các mẫu để nhận dạng dãy.

### Dãy hằng bằng 1

Với \(a_n=1\) cho mọi \(n\ge0\):

\[
A(x)=1+x+x^2+\cdots
=\boxed{\frac{1}{1-x}}
\]

Đây là chuỗi hình học với công bội \(x\).

### Dãy hằng bằng \(c\)

Với \(a_n=c\):

\[
A(x)=c+cx+cx^2+\cdots
=\boxed{\frac{c}{1-x}}
\]

### Dãy hình học

Với \(a_n=r^n\):

\[
A(x)=1+rx+r^2x^2+\cdots
=\boxed{\frac{1}{1-rx}}
\]

Đẳng thức hình thức này có thể kiểm tra bằng cách nhân với \(1-rx\).

### Dãy số tự nhiên bắt đầu từ 0

Với \(a_n=n\):

\[
A(x)=0+x+2x^2+3x^3+\cdots
=\boxed{\frac{x}{(1-x)^2}}
\]

Ta có thể suy ra kết quả bằng cách lấy đạo hàm hình thức của:

\[
\frac{1}{1-x}=1+x+x^2+\cdots
\]

Lấy đạo hàm:

\[
\frac{1}{(1-x)^2}=1+2x+3x^2+\cdots
\]

Nhân hai vế với \(x\):

\[
\frac{x}{(1-x)^2}=x+2x^2+3x^3+\cdots
\]

### Dãy \(n+1\)

Với \(a_n=n+1\):

\[
A(x)=1+2x+3x^2+\cdots
=\boxed{\frac{1}{(1-x)^2}}
\]

### Dãy hệ số nhị thức

Với \(k\) là số nguyên không âm:

\[
\sum_{n=0}^{\infty}\binom{n+k}{k}x^n
=\boxed{\frac{1}{(1-x)^{k+1}}}
\]

Ví dụ khi \(k=2\):

\[
\frac{1}{(1-x)^3}
=1+3x+6x^2+10x^3+\cdots
\]

Hệ số của \(x^n\) là \(\binom{n+2}{2}\).

### Bảng ghi nhớ

| Dãy \(a_n\), \(n\ge0\) | Hàm sinh \(A(x)\) |
|---|---|
| \(1\) | \(\dfrac{1}{1-x}\) |
| \(c\) | \(\dfrac{c}{1-x}\) |
| \(r^n\) | \(\dfrac{1}{1-rx}\) |
| \(n\) | \(\dfrac{x}{(1-x)^2}\) |
| \(n+1\) | \(\dfrac{1}{(1-x)^2}\) |
| \(\binom{n+k}{k}\) | \(\dfrac{1}{(1-x)^{k+1}}\) |

## 4. Các phép toán trên hàm sinh

Các phép toán trên OGF tương ứng với những thao tác quen thuộc trên dãy.

### Cộng hai dãy

Nếu:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n
\]

thì:

\[
A(x)+B(x)=\sum_{n\ge0}(a_n+b_n)x^n
\]

Vì vậy, hàm sinh của dãy tổng \(a_n+b_n\) là \(A(x)+B(x)\).

Tương tự, nhân dãy với hằng số \(c\) tương ứng với nhân hàm sinh với \(c\):

\[
\sum_{n\ge0}(ca_n)x^n=cA(x)
\]

### Dịch dãy sang chỉ số lớn hơn

Nhân hàm sinh với \(x^k\):

\[
x^kA(x)=a_0x^k+a_1x^{k+1}+a_2x^{k+2}+\cdots
\]

Các hệ số được dịch sang phải \(k\) vị trí. Nếu xem dãy mới bắt đầu từ chỉ số 0, các số hạng đầu bằng 0 rồi đến \(a_0,a_1,\ldots\).

Ví dụ:

\[
A(x)=1+2x+3x^2+\cdots
\]

thì:

\[
x^2A(x)=x^2+2x^3+3x^4+\cdots
\]

### Dịch dãy sang chỉ số nhỏ hơn

Nếu:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots
\]

thì hàm sinh của dãy \(a_1,a_2,a_3,\ldots\) là:

\[
\boxed{\frac{A(x)-a_0}{x}}
\]

Ta trừ số hạng đầu để tử số chia hết cho \(x\), rồi chia cho \(x\) để dịch các hệ số sang trái một vị trí.

Tổng quát, hàm sinh của dãy \(a_{n+k}\) là:

\[
\frac{A(x)-a_0-a_1x-\cdots-a_{k-1}x^{k-1}}{x^k}
\]

### Đạo hàm hình thức

Đạo hàm của:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

là:

\[
A'(x)=\sum_{n\ge1}na_nx^{n-1}
\]

Nhân với \(x\):

\[
\boxed{xA'(x)=\sum_{n\ge0}na_nx^n}
\]

Do đó, nhân số hạng thứ \(n\) với \(n\) tương ứng với phép toán \(xA'(x)\) trên hàm sinh.

Ví dụ, nếu \(A(x)=1/(1-x)\), thì:

\[
xA'(x)=\frac{x}{(1-x)^2}
\]

đây là hàm sinh của dãy \(0,1,2,3,\ldots\).

## 5. Phép nhân hàm sinh và tích chập

Cho:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n
\]

Tích của hai chuỗi là:

\[
A(x)B(x)=
\sum_{n\ge0}
\left(\sum_{k=0}^{n}a_kb_{n-k}\right)x^n
\]

Vì vậy hệ số của \(x^n\) là:

\[
\boxed{[x^n]A(x)B(x)=\sum_{k=0}^{n}a_kb_{n-k}}
\]

Tổng này được gọi là **tích chập** (convolution) của hai dãy.

### Ví dụ

Cho:

\[
A(x)=1+x+x^2+\cdots=\frac1{1-x}
\]

và:

\[
B(x)=1+x+x^2+\cdots=\frac1{1-x}
\]

Khi nhân:

\[
A(x)B(x)=\frac1{(1-x)^2}
=1+2x+3x^2+4x^3+\cdots
\]

Hệ số của \(x^n\) là \(n+1\). Theo tích chập:

\[
[x^n]A(x)B(x)
=\sum_{k=0}^{n}1\cdot1=n+1
\]

### Ý nghĩa tổ hợp của tích

Giả sử có \(a_k\) cách chọn một thành phần có kích thước \(k\), và \(b_{n-k}\) cách chọn một thành phần thứ hai có kích thước \(n-k\). Khi tổng kích thước bằng \(n\), số cách ghép hai thành phần là:

\[
\sum_{k=0}^{n}a_kb_{n-k}
\]

Đây chính là hệ số của \(x^n\) trong \(A(x)B(x)\).

Phép nhân OGF vì thế thường mã hóa việc ghép hai cấu trúc độc lập có kích thước cộng lại.

## 6. Dùng hàm sinh để giải truy hồi Fibonacci

Xét dãy Fibonacci:

\[
F_0=0,\qquad F_1=1
\]

\[
F_n=F_{n-1}+F_{n-2},\qquad n\ge2
\]

Đặt hàm sinh:

\[
F(x)=\sum_{n\ge0}F_nx^n
\]

Ta có:

\[
F(x)=F_0+F_1x+\sum_{n\ge2}F_nx^n
=x+\sum_{n\ge2}F_nx^n
\]

Thay truy hồi vào tổng:

\[
\sum_{n\ge2}F_nx^n
=\sum_{n\ge2}F_{n-1}x^n
+\sum_{n\ge2}F_{n-2}x^n
\]

Đổi chỉ số ở từng tổng:

\[
\sum_{n\ge2}F_{n-1}x^n
=x\sum_{m\ge1}F_mx^m=xF(x)
\]

vì \(F_0=0\), và:

\[
\sum_{n\ge2}F_{n-2}x^n=x^2F(x)
\]

Do đó:

\[
F(x)=x+xF(x)+x^2F(x)
\]

Chuyển các hạng chứa \(F(x)\) về một phía:

\[
F(x)(1-x-x^2)=x
\]

Suy ra:

\[
\boxed{F(x)=\frac{x}{1-x-x^2}}
\]

Ta đã chuyển một truy hồi thành một biểu thức hữu tỉ. Khai triển biểu thức này thành chuỗi lũy thừa sẽ cho lại các số Fibonacci.

### Kiểm tra vài hệ số đầu

Ta viết:

\[
\frac{x}{1-x-x^2}
=x+x^2+2x^3+3x^4+5x^5+8x^6+\cdots
\]

Các hệ số lần lượt là:

\[
F_0=0,\ F_1=1,\ F_2=1,\ F_3=2,\ F_4=3,\ldots
\]

phù hợp với định nghĩa ban đầu.

## 7. Ví dụ đếm: số cách tạo tổng bằng các bước 1 và 2

Giả sử cần tạo tổng \(n\) bằng các bước có kích thước 1 hoặc 2, trong đó thứ tự các bước được phân biệt. Gọi \(c_n\) là số cách tạo tổng \(n\).

Ta có:

\[
c_0=1,\qquad c_1=1
\]

Với \(n\ge2\), bước cuối cùng có thể:

- Là bước 1, khi đó phần trước tạo tổng \(n-1\), có \(c_{n-1}\) cách.
- Là bước 2, khi đó phần trước tạo tổng \(n-2\), có \(c_{n-2}\) cách.

Hai trường hợp rời nhau và bao phủ mọi cách, nên:

\[
c_n=c_{n-1}+c_{n-2}
\]

Đặt:

\[
C(x)=\sum_{n\ge0}c_nx^n
\]

Với điều kiện đầu \(c_0=c_1=1\), ta có:

\[
C(x)=1+x+\sum_{n\ge2}c_nx^n
\]

Thay truy hồi:

\[
\sum_{n\ge2}c_nx^n
=x\sum_{n\ge1}c_nx^n+x^2C(x)
=x(C(x)-1)+x^2C(x)
\]

Suy ra:

\[
C(x)=1+x+x(C(x)-1)+x^2C(x)
\]

Rút gọn:

\[
C(x)(1-x-x^2)=1
\]

Vậy:

\[
\boxed{C(x)=\frac1{1-x-x^2}}
\]

Khai triển:

\[
C(x)=1+x+2x^2+3x^3+5x^4+\cdots
\]

Ví dụ, có 5 cách tạo tổng 4:

\[
1+1+1+1,\quad
1+1+2,\quad
1+2+1,\quad
2+1+1,\quad
2+2
\]

Hàm sinh đã mã hóa toàn bộ số cách theo từng tổng \(n\).

## 8. Hàm sinh và truy hồi tuyến tính hệ số hằng

Với một truy hồi tuyến tính, thao tác nhân với \(x^n\) rồi cộng theo \(n\) thường chuyển các số hạng dịch chỉ số thành biểu thức chứa \(A(x)\) và các số hạng đầu.

Ví dụ, xét:

\[
a_0=1,\qquad a_n=2a_{n-1}\quad(n\ge1)
\]

Đặt:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

Ta có:

\[
A(x)-a_0=\sum_{n\ge1}a_nx^n
=2\sum_{n\ge1}a_{n-1}x^n
=2xA(x)
\]

Vì \(a_0=1\):

\[
A(x)-1=2xA(x)
\]

Suy ra:

\[
A(x)=\frac1{1-2x}
\]

Khai triển hình học:

\[
A(x)=1+2x+4x^2+8x^3+\cdots
\]

Do đó \(a_n=2^n\).

### Mẫu tổng quát cho truy hồi bậc hai

Giả sử:

\[
a_n=\alpha a_{n-1}+\beta a_{n-2}+g_n
\quad(n\ge2)
\]

với \(a_0,a_1\) đã biết. Đặt:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
G(x)=\sum_{n\ge0}g_nx^n
\]

Ta có:

\[
\sum_{n\ge2}a_nx^n=A(x)-a_0-a_1x
\]

và:

\[
\sum_{n\ge2}a_{n-1}x^n=x(A(x)-a_0)
\]

\[
\sum_{n\ge2}a_{n-2}x^n=x^2A(x)
\]

Do đó:

\[
A(x)-a_0-a_1x
=\alpha x(A(x)-a_0)+\beta x^2A(x)
+G(x)-g_0-g_1x
\]

Ta thu được một phương trình đại số theo \(A(x)\). Sau khi giải phương trình, có thể phân tích thành các phân thức đơn giản hoặc dùng khai triển chuỗi để lấy hệ số \(a_n\).

## 9. Phân tích hàm hữu tỉ để lấy hệ số

Nhiều hàm sinh của truy hồi tuyến tính có dạng phân thức:

\[
A(x)=\frac{P(x)}{Q(x)}
\]

Ta có thể dùng phân tích nhân tử, phân tích phân thức hoặc các khai triển đã biết để tìm hệ số.

Ví dụ:

\[
A(x)=\frac1{(1-x)(1-2x)}
\]

Phân tích thành phân thức đơn giản:

\[
\frac1{(1-x)(1-2x)}
=\frac{-1}{1-x}+\frac{2}{1-2x}
\]

Vì:

\[
\frac1{1-x}=\sum_{n\ge0}x^n
\]

và:

\[
\frac1{1-2x}=\sum_{n\ge0}2^nx^n
\]

nên:

\[
A(x)=\sum_{n\ge0}(2^{n+1}-1)x^n
\]

Suy ra:

\[
\boxed{a_n=2^{n+1}-1}
\]

Phân tích phân thức giúp chuyển một biểu thức hữu tỉ thành các mẫu mà hệ số đã biết.

## 10. Diễn giải tổ hợp và các lựa chọn độc lập

OGF không chỉ là kỹ thuật giải truy hồi. Nó còn biểu diễn trực tiếp cách ghép các lựa chọn trong bài toán đếm.

### Chọn một cấu trúc từ hai loại

Nếu một cấu trúc có hàm sinh \(A(x)\), một cấu trúc khác có hàm sinh \(B(x)\), và ta tạo đối tượng bằng cách ghép một cấu trúc loại thứ nhất với một cấu trúc loại thứ hai, trong đó kích thước cộng lại, hàm sinh là:

\[
A(x)B(x)
\]

Điều này xuất phát từ công thức tích chập của hệ số.

### Chọn một số lượng tùy ý các thành phần giống nhau

Nếu một thành phần có kích thước 1 và ta có thể chọn từ 0 thành phần trở lên, mỗi thành phần đóng góp một \(x\). Hàm sinh là:

\[
1+x+x^2+\cdots=\frac1{1-x}
\]

Nếu mỗi thành phần có \(m\) lựa chọn phân biệt nhưng cùng kích thước 1, hàm sinh là:

\[
1+mx+m^2x^2+\cdots=\frac1{1-mx}
\]

vì với \(n\) vị trí độc lập, có \(m^n\) cách chọn.

### Chọn tối đa một thành phần ở mỗi kích thước

Nếu ở mỗi kích thước \(k\) ta có thể chọn hoặc không chọn một vật duy nhất có trọng số \(k\), hàm sinh cho lựa chọn đó là:

\[
1+x^k
\]

Khi có các kích thước \(1,2,\ldots,m\) độc lập:

\[
\prod_{k=1}^{m}(1+x^k)
\]

Hệ số của \(x^n\) là số cách chọn một tập con các trọng số có tổng bằng \(n\). Đây là ví dụ về cách hàm sinh biến một bài toán lựa chọn thành phép nhân các nhân tử.

## 11. Hàm sinh thông thường và hàm sinh mũ

Hai loại hàm sinh thường gặp có dạng gần nhau nhưng cách mã hóa khác nhau.

**Hàm sinh thông thường:**

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

**Hàm sinh mũ (exponential generating function, EGF):**

\[
E(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}
\]

OGF thường thuận tiện cho dãy đếm cấu trúc không gắn nhãn hoặc các truy hồi có tích chập thông thường. EGF thường phù hợp với cấu trúc có nhãn, trong đó cách phân phối nhãn giữa các thành phần đóng vai trò quan trọng.

Không được đổi từ OGF sang EGF bằng cách bỏ hoặc thêm \(n!\) tùy ý. Cần xác định loại đối tượng và quy tắc kết hợp trước khi chọn loại hàm sinh.

## 12. Quy trình giải bài toán bằng OGF

Khi dùng hàm sinh thông thường, có thể thực hiện theo các bước:

1. **Xác định dãy:** nêu rõ \(a_n\) đếm hoặc mô tả điều gì và chỉ số bắt đầu từ đâu.
2. **Định nghĩa OGF:** viết \(A(x)=\sum_{n\ge0}a_nx^n\).
3. **Ghi điều kiện đầu:** tách các số hạng đầu trước khi dịch chỉ số trong truy hồi.
4. **Chuyển truy hồi:** nhân với \(x^n\), cộng trên miền chỉ số và biểu diễn các tổng bằng \(A(x)\).
5. **Giải phương trình:** cô lập \(A(x)\), thường thu được phân thức hữu tỉ.
6. **Lấy hệ số:** dùng khai triển hình học, công thức đã biết, phân tích phân thức hoặc phép biến đổi phù hợp.
7. **Kiểm tra:** so sánh các hệ số đầu với điều kiện ban đầu và thế lại truy hồi.
8. **Diễn giải:** xác nhận hệ số thu được đúng với đối tượng cần đếm hoặc đại lượng cần mô tả.

Nếu chỉ cần một số hạng, đôi khi tính trực tiếp bằng truy hồi sẽ đơn giản hơn. OGF đặc biệt hữu ích khi cần công thức tổng quát, tổng số cách hoặc cấu trúc đại số của cả dãy.

## 13. Những lỗi thường gặp

- **Nhầm chỉ số bắt đầu:** dãy \(a_0,a_1,\ldots\) có OGF khác cách viết nếu ta bắt đầu từ \(a_1\) mà không dịch chỉ số.
- **Bỏ quên các số hạng đầu:** khi đổi tổng truy hồi, phải tách các số hạng không thuộc miền áp dụng của truy hồi.
- **Dịch chỉ số sai:** \(\sum_{n\ge1}a_{n-1}x^n=xA(x)\), không phải \(A(x)/x\).
- **Nhầm phép nhân hàm sinh với nhân từng hệ số:** hệ số của tích là tổng chập, không phải \(a_nb_n\).
- **Quên hệ số ở phép đạo hàm:** \(A'(x)\) có hệ số \(na_n\) tại \(x^{n-1}\); muốn hệ số ở \(x^n\), dùng \(xA'(x)\).
- **Giả định chuỗi luôn hội tụ:** nhiều phép biến đổi tổ hợp là hình thức; khi thay giá trị cụ thể cho \(x\), phải xét miền hội tụ.
- **Nhầm OGF với EGF:** OGF dùng \(a_nx^n\), EGF dùng \(a_nx^n/n!\).
- **Lấy hệ số từ phân thức chưa khai triển đúng:** cần phân tích hoặc dùng chuỗi cơ bản có điều kiện phù hợp.
- **Không kiểm tra điều kiện ban đầu:** phương trình đại số của hàm sinh phải giữ đúng các số hạng đầu của truy hồi.

## 14. Tự kiểm tra

**Bài 1.** Viết OGF của dãy \(1,1,1,1,\ldots\).

\[
A(x)=1+x+x^2+\cdots=\frac1{1-x}
\]

**Bài 2.** Tìm hệ số của \(x^5\) trong:

\[
A(x)=\frac1{(1-x)^2}
\]

Vì hệ số của \(x^n\) là \(n+1\), nên:

\[
[x^5]A(x)=6
\]

**Bài 3.** Nếu \(A(x)=\sum a_nx^n\), hàm sinh của dãy \(a_1,a_2,\ldots\) là gì?

\[
\frac{A(x)-a_0}{x}
\]

**Bài 4.** Cho \(A(x)=1/(1-x)\), hãy tìm \(xA'(x)\).

\[
xA'(x)=\frac{x}{(1-x)^2}
\]

Đây là OGF của dãy \(0,1,2,3,\ldots\).

**Bài 5.** Cho \(a_0=1\), \(a_n=2a_{n-1}\) với \(n\ge1\). Tìm OGF.

Từ truy hồi:

\[
A(x)-1=2xA(x)
\]

Do đó:

\[
A(x)=\frac1{1-2x}
\]

**Bài 6.** Vì sao tích của hai OGF tạo ra tổng chập?

Vì để tạo hệ số của \(x^n\), ta phải chọn một hạng \(a_kx^k\) từ hàm thứ nhất và một hạng \(b_{n-k}x^{n-k}\) từ hàm thứ hai. Cộng mọi khả năng \(k=0,\ldots,n\) cho:

\[
[x^n]A(x)B(x)=\sum_{k=0}^{n}a_kb_{n-k}
\]

**Bài 7.** Dãy số cách tạo tổng \(n\) bằng các bước 1 và 2 có OGF nào nếu \(c_0=c_1=1\)?

Truy hồi \(c_n=c_{n-1}+c_{n-2}\) cho:

\[
C(x)=\frac1{1-x-x^2}
\]

Hàm sinh thông thường mã hóa một dãy thành chuỗi lũy thừa, trong đó mỗi hệ số giữ nguyên số hạng tương ứng. Các phép cộng, dịch, đạo hàm và nhân hàm sinh chuyển thành những phép toán có ý nghĩa rõ ràng trên dãy. Khi áp dụng cho truy hồi hoặc bài toán đếm, OGF giúp biến quan hệ giữa các số hạng thành phương trình đại số, từ đó tìm công thức, lấy hệ số và diễn giải số cách một cách có hệ thống.
