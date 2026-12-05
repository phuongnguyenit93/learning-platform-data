# Giai thừa, Fibonacci và độ dài của kết quả số học

*Chương: Độ phức tạp bit*

Khi phân tích thuật toán số học, đếm số phép cộng hoặc phép nhân là chưa đủ. Một phép toán trên hai số nguyên 32 bit có chi phí rất khác một phép toán trên hai số có hàng triệu bit. Kích thước của các số trung gian và kết quả có thể tăng nhanh trong quá trình tính toán, vì vậy cần phân tích **độ phức tạp bit** (bit complexity).

Hai ví dụ kinh điển là giai thừa \(n!\) và số Fibonacci \(F_n\). Cả hai đều được định nghĩa bằng những phép toán đơn giản, nhưng độ dài biểu diễn nhị phân của kết quả tăng theo những tốc độ khác nhau:

\[
\operatorname{bits}(n!)=\Theta(n\log n),
\qquad
\operatorname{bits}(F_n)=\Theta(n).
\]

Các cận này ảnh hưởng trực tiếp đến thời gian tối thiểu để ghi kết quả, bộ nhớ cần giữ số nguyên lớn và chi phí của các phép toán số học. Chúng cũng cho thấy vì sao phải phân biệt kích thước giá trị số \(n\) với số bit dùng để mã hóa chính đầu vào \(n\).

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Độ dài của giai thừa và Fibonacci là ví dụ trực tiếp về việc kích thước dữ liệu số học phải được đưa vào mô hình chi phí.

## 1. Mô hình độ phức tạp bit

Trong mô hình RAM đơn giản, ta thường giả định một phép cộng hoặc nhân số nguyên có chi phí \(O(1)\). Giả định này chỉ hợp lý khi mọi số nằm trong một từ máy có độ dài cố định.

Trong mô hình bit, chi phí phụ thuộc vào số bit của toán hạng. Với số nguyên dương \(x\), định nghĩa độ dài nhị phân:

\[
\ell(x)=\lfloor\log_2x\rfloor+1.
\]

Ta có thể quy ước \(\ell(0)=1\). Đối với số nguyên âm, độ dài còn cần tính bit dấu hoặc cách mã hóa dấu; trong các công thức tiệm cận, phần này không làm thay đổi bậc tăng trưởng.

Nếu \(x\) có \(b\) bit, thì:

\[
2^{b-1}\le x<2^b.
\]

Vì vậy, độ dài bit đo kích thước biểu diễn của số nguyên, không phải giá trị của nó. Một số có giá trị khoảng \(10^{1000}\) chỉ cần vài nghìn bit để biểu diễn nhị phân.

## 2. Chi phí các phép toán số học theo số bit

Gọi \(b\) là số bit của các toán hạng.

| Phép toán | Chi phí bit điển hình |
|---|---:|
| Đọc hoặc ghi một bit | \(O(1)\) |
| Cộng/trừ hai số \(b\) bit | \(O(b)\) |
| So sánh hai số \(b\) bit | \(O(b)\) trong trường hợp tổng quát |
| Nhân kiểu phổ thông (schoolbook) | \(O(b^2)\) |
| Chia số nguyên kiểu phổ thông | \(O(b^2)\) |
| Sao chép số \(b\) bit | \(O(b)\) |

Khi hai toán hạng có độ dài khác nhau \(b\) và \(c\), phép cộng có chi phí \(O(\max\{b,c\})\). Nhân kiểu phổ thông có thể được thực hiện trong \(O(bc)\) phép toán bit khi dùng cách nhân từng bit và cộng các tích riêng.

Các thuật toán nhân nhanh cải thiện cận \(O(b^2)\). Ta thường ký hiệu \(M(b)\) là chi phí nhân hai số có không quá \(b\) bit:

- Nhân phổ thông: \(M(b)=O(b^2)\).
- Karatsuba: \(M(b)=O(b^{\log_2 3})\).
- Các thuật toán dựa trên biến đổi Fourier đạt cận gần tuyến tính, chẳng hạn \(M(b)=O(b\log b\log\log b)\) trong một mô hình lý thuyết phù hợp.

Khi dùng \(M(b)\), cần nêu giả định về thuật toán nhân và các tính chất tăng trưởng được dùng trong chứng minh. Không nên mặc định mọi phép nhân số nguyên lớn đều có chi phí hằng số.

## 3. Độ dài nhị phân của giai thừa

Giai thừa của số nguyên không âm \(n\) được định nghĩa:

\[
n!=1\cdot2\cdot3\cdots n,
\qquad 0!=1.
\]

Độ dài bit của \(n!\) là:

\[
\ell(n!)=\lfloor\log_2(n!)\rfloor+1.
\]

Ta có:

\[
\log_2(n!)=\sum_{i=1}^{n}\log_2 i.
\]

Để xác định tốc độ tăng, dùng công thức Stirling:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Lấy logarit cơ số 2:

\[
\log_2(n!)
=n\log_2 n-n\log_2e
+\frac12\log_2(2\pi n)+O(1/n).
\]

Do đó:

\[
\boxed{\ell(n!)=\Theta(n\log n).}
\]

Số bit của giai thừa tăng nhanh hơn tuyến tính theo \(n\), dù đầu vào chỉ là một số nguyên \(n\).

## 4. Hiểu công thức Stirling bằng tổng logarit

Ta có thể thấy bậc tăng \(\Theta(n\log n)\) mà không cần dùng đầy đủ công thức Stirling.

Vì mọi thừa số \(i\) không vượt \(n\):

\[
\log_2(n!)\le n\log_2 n.
\]

Để có cận dưới, xét ít nhất \(n/2\) thừa số cuối:

\[
\frac n2+1,\frac n2+2,\ldots,n.
\]

Mỗi thừa số trong nhóm này không nhỏ hơn \(n/2\), nên:

\[
\log_2(n!)
\ge\frac n2\log_2(n/2).
\]

Với \(n\) đủ lớn:

\[
\frac n2\log_2(n/2)=\Omega(n\log n).
\]

Kết hợp hai cận:

\[
\log_2(n!)=\Theta(n\log n).
\]

Vì độ dài bit chỉ khác logarit một lượng làm tròn hằng số, ta cũng có:

\[
\ell(n!)=\Theta(n\log n).
\]

## 5. Số chữ số thập phân của giai thừa

Nếu cần in \(n!\) ở hệ thập phân, số chữ số là:

\[
D_{10}(n!)=\lfloor\log_{10}(n!)\rfloor+1.
\]

Từ Stirling:

\[
\log_{10}(n!)
=n\log_{10}n-n\log_{10}e
+\frac12\log_{10}(2\pi n)+O(1/n).
\]

Vì vậy:

\[
\boxed{D_{10}(n!)=\Theta(n\log n).}
\]

Số chữ số thập phân và số bit nhị phân có cùng bậc tiệm cận, dù hệ số khác nhau. Việc chuyển số nguyên lớn từ nhị phân sang thập phân cũng có chi phí; không thể xem thao tác in toàn bộ kết quả là \(O(1)\).

## 6. Độ dài nhị phân của số Fibonacci

Dãy Fibonacci được định nghĩa:

\[
F_0=0,\quad F_1=1,\quad
F_n=F_{n-1}+F_{n-2}\quad(n\ge2).
\]

Một vài giá trị đầu:

\[
0,1,1,2,3,5,8,13,21,34,\ldots
\]

Độ dài bit của \(F_n\) là:

\[
\ell(F_n)=\lfloor\log_2 F_n\rfloor+1
\]

với \(n\) đủ lớn để \(F_n>0\).

Công thức Binet cho:

\[
F_n=\frac{\varphi^n-\psi^n}{\sqrt5},
\]

trong đó:

\[
\varphi=\frac{1+\sqrt5}{2},\qquad
\psi=\frac{1-\sqrt5}{2}.
\]

Ta có \(|\psi|<1\), còn \(\varphi>1\). Vì vậy, khi \(n\) tăng:

\[
F_n\sim\frac{\varphi^n}{\sqrt5}.
\]

Lấy logarit cơ số 2:

\[
\log_2F_n
=n\log_2\varphi-\log_2\sqrt5+o(1).
\]

Suy ra:

\[
\boxed{\ell(F_n)=\Theta(n).}
\]

Khác với giai thừa, số bit của Fibonacci chỉ tăng tuyến tính theo chỉ số \(n\).

## 7. So sánh tốc độ tăng của hai kết quả

| Đại lượng | Giá trị xấp xỉ | Độ dài bit |
|---|---|---|
| \(n!\) | \(\sqrt{2\pi n}(n/e)^n\) | \(\Theta(n\log n)\) |
| \(F_n\) | \(\varphi^n/\sqrt5\) | \(\Theta(n)\) |

Tỷ lệ độ dài bit:

\[
\frac{\ell(n!)}{\ell(F_n)}
=\Theta(\log n).
\]

Vì vậy, với cùng chỉ số \(n\), biểu diễn nhị phân của giai thừa dài hơn Fibonacci một hệ số tiệm cận cỡ \(\log n\).

Điều này không có nghĩa mọi thuật toán tính giai thừa luôn chậm hơn mọi thuật toán Fibonacci theo cùng tỷ lệ. Thời gian còn phụ thuộc cách tính, thuật toán nhân/cộng và cách xuất kết quả. Nhưng kích thước đầu ra tạo ra một cận dưới không thể bỏ qua.

## 8. Đầu vào \(n\) có bao nhiêu bit?

Một điểm dễ nhầm là chỉ số \(n\) và kích thước mã hóa của \(n\) là hai đại lượng khác nhau.

Nếu \(n\) được nhập dưới dạng nhị phân, số bit của đầu vào là:

\[
m=\lfloor\log_2 n\rfloor+1=\Theta(\log n).
\]

Nhưng kết quả có độ dài:

\[
\ell(n!)=\Theta(n\log n),
\qquad
\ell(F_n)=\Theta(n).
\]

Viết theo \(m\), vì \(n\) có thể cỡ \(2^m\):

\[
\ell(n!)=\Theta(2^m m),
\qquad
\ell(F_n)=\Theta(2^m).
\]

Nếu phải xuất toàn bộ kết quả chính xác, chỉ riêng kích thước đầu ra đã tăng theo hàm mũ của số bit đầu vào \(m\). Vì vậy, không thể có thuật toán chạy đa thức theo \(m\) để luôn xuất đầy đủ kết quả nhị phân trong trường hợp này.

Nếu \(n\) được cho ở dạng unary, độ dài đầu vào là \(\Theta(n)\), và kích thước đầu ra của hai bài toán là đa thức theo độ dài unary. Cách mã hóa đầu vào làm thay đổi cách diễn đạt độ phức tạp.

## 9. Thuật toán lặp tính giai thừa

Thuật toán trực tiếp:

~~~text
factorial(n):
    result = 1
    for i = 2 to n:
        result = result * i
    return result
~~~

Thuật toán thực hiện \(n-1\) phép nhân. Trong mô hình RAM với số nguyên có độ dài cố định, ta có thể gọi thời gian là \(O(n)\). Nhưng trong mô hình bit, toán hạng result ngày càng dài.

Sau bước tính \(i!\), độ dài bit là:

\[
\ell(i!)=\Theta(i\log i).
\]

Số \(i\) có \(\Theta(\log i)\) bit. Với phép nhân phổ thông giữa số \(i!\) và số \(i+1\), chi phí một bước có cận:

\[
O((i\log i)(\log i))
=O(i\log^2 i)
\]

bit operations.

Cộng qua mọi bước:

\[
T_{\mathrm{fact,school}}(n)
=O\left(\sum_{i=2}^{n}i\log^2 i\right)
=O(n^2\log^2 n).
\]

Đây là cận trên đơn giản cho cách nhân phổ thông theo bit. Cận thực tế có thể khác nếu dùng phép nhân số nguyên lớn chuyên biệt, nhân với số nhỏ theo cách tối ưu hoặc cấu trúc sản phẩm cân bằng.

## 10. Cận dưới khi tính giai thừa chính xác

Nếu thuật toán phải xuất toàn bộ \(n!\) dưới dạng nhị phân, đầu ra có:

\[
\Theta(n\log n)\text{ bit}.
\]

Do đó:

\[
\boxed{T(n)=\Omega(n\log n)}
\]

chỉ từ chi phí ghi kết quả.

Cận này áp dụng bất kể thuật toán tính giai thừa bằng nhân tuần tự, cây tích, công thức số học hay phương pháp khác. Nếu chỉ cần một thuộc tính của giai thừa, chẳng hạn tính chẵn lẻ hoặc số dư modulo \(m\), không cần xuất toàn bộ số nguyên và cận đầu ra sẽ khác.

## 11. Tính giai thừa bằng cây tích

Thay vì nhân tuần tự:

\[
1\cdot2\cdot3\cdots n,
\]

ta có thể tổ chức phép nhân theo cây cân bằng:

- Mức đầu nhân các cặp số gần nhau.
- Mức tiếp theo nhân các tích con.
- Tiếp tục cho đến khi chỉ còn một tích là \(n!\).

Ưu điểm là các phép nhân cùng mức có kích thước tương đối cân bằng và có thể thực hiện song song. Khi dùng phép nhân số nguyên lớn, cây tích thường khai thác tốt hơn các thuật toán nhân nhanh so với việc liên tục nhân một số rất lớn với một số nhỏ.

Nếu \(M(b)\) là chi phí nhân hai số \(b\) bit và thỏa các giả định chuẩn về tính đều, một cận bảo thủ cho cách tổ chức cây cân bằng thường được biểu diễn theo tổng chi phí của các mức, chẳng hạn:

\[
T_{\mathrm{product\ tree}}(n)
=O(M(n\log n)\log n).
\]

Cận cụ thể có thể được cải thiện khi phân tích chi tiết kích thước các tích ở từng mức; không nên coi biểu thức này là cận tối ưu cho mọi thuật toán giai thừa.

Điểm chính là số bit của kết quả cuối cùng vẫn là \(\Theta(n\log n)\), nên không thuật toán nào xuất đầy đủ \(n!\) có thể tránh chi phí tuyến tính theo độ dài đầu ra.

## 12. Thuật toán lặp tính Fibonacci

Thuật toán lặp:

~~~text
fibonacci(n):
    if n == 0:
        return 0
    a = 0
    b = 1
    for i = 2 to n:
        a, b = b, a + b
    return b
~~~

Thuật toán thực hiện \(O(n)\) phép cộng. Tuy nhiên, độ dài của \(F_i\) là \(\Theta(i)\) bit.

Phép cộng hai số có \(i\) bit tốn \(O(i)\) bit operations. Tổng thời gian:

\[
T_{\mathrm{Fib,iter}}(n)
=O\left(\sum_{i=1}^{n}i\right)
=O(n^2).
\]

Đây là phân tích theo mô hình bit. Trong mô hình RAM có số nguyên từ máy cố định, cách đếm \(O(n)\) phép cộng chỉ phù hợp khi mọi giá trị đều nằm trong miền từ máy; điều kiện đó không đúng với \(n\) lớn nếu cần kết quả chính xác.

## 13. Cận dưới khi xuất Fibonacci chính xác

Ta đã có:

\[
\ell(F_n)=\Theta(n).
\]

Nếu phải xuất đầy đủ \(F_n\) dưới dạng nhị phân, cần ghi \(\Theta(n)\) bit. Vì vậy:

\[
\boxed{T(n)=\Omega(n).}
\]

Cận này nhỏ hơn cận trên \(O(n^2)\) của thuật toán lặp dùng phép cộng bit phổ thông. Điều đó gợi ý có thể cải thiện cách tính, nhưng không thể cải thiện thời gian xuất xuống dưới \(\Omega(n)\).

## 14. Fibonacci bằng fast doubling

Ta có các đồng nhất thức:

\[
F_{2k}=F_k(2F_{k+1}-F_k),
\]

\[
F_{2k+1}=F_k^2+F_{k+1}^2.
\]

Nếu biết cặp \((F_k,F_{k+1})\), ta tính được cặp cho chỉ số gấp đôi bằng một số phép nhân, cộng và trừ số nguyên lớn. Từ đó, có thể tính \(F_n\) bằng cách đệ quy theo chỉ số giảm một nửa.

Mã giả ở mức khái niệm:

~~~text
fib_pair(n):
    if n == 0:
        return (0, 1)

    (a, b) = fib_pair(floor(n / 2))
    c = a * (2*b - a)
    d = a*a + b*b

    if n is even:
        return (c, d)
    else:
        return (d, c + d)
~~~

Độ sâu đệ quy là \(O(\log n)\), nhưng không nên chỉ đếm số mức. Ở mức tạo chỉ số lớn, các toán hạng có thể dài \(\Theta(n)\) bit; ở mức nhỏ hơn, chúng ngắn dần.

Nếu \(M(b)\) là chi phí nhân hai số \(b\) bit và thỏa các giả định tăng trưởng thông dụng, tổng chi phí theo kích thước toán hạng có dạng:

\[
M(n)+M(n/2)+M(n/4)+\cdots.
\]

Với hàm nhân đủ đều và không giảm nhanh hơn tuyến tính, tổng này được chặn bởi \(O(M(n))\). Vì vậy, fast doubling có cận bit thường được viết:

\[
\boxed{T_{\mathrm{Fib,fast}}(n)=O(M(n)).}
\]

Với nhân phổ thông, đây là \(O(n^2)\). Với thuật toán nhân nhanh gần tuyến tính, cận có thể gần tuyến tính theo độ dài đầu ra. Fast doubling giảm số phép toán số học, nhưng chi phí cụ thể vẫn phụ thuộc thuật toán nhân số nguyên lớn.

## 15. So sánh các cách tính

| Bài toán | Cách tính | Cận bit điển hình |
|---|---|---|
| \(n!\) | Nhân tuần tự kiểu phổ thông | \(O(n^2\log^2 n)\) |
| \(n!\) | Cây tích kết hợp nhân nhanh | Phụ thuộc \(M(n\log n)\) và cách tổ chức cây |
| \(F_n\) | Cộng tuần tự kiểu phổ thông | \(O(n^2)\) |
| \(F_n\) | Fast doubling | \(O(M(n))\) với giả định nhân đều |

Các cận trên không thể so sánh trực tiếp nếu một thuật toán xuất kết quả theo nhị phân còn thuật toán khác chỉ tính modulo, hoặc nếu một cận tính cả chuyển đổi sang thập phân còn cận kia không tính.

## 16. Số học chính xác và số học modulo

Không phải ứng dụng nào cũng cần giá trị đầy đủ.

Nếu chỉ cần:

\[
n!\bmod m
\]

thì kết quả luôn nằm trong \([0,m-1]\), cần tối đa \(O(\log m)\) bit. Có thể nhân tuần tự và lấy modulo sau mỗi bước, giữ các số trung gian trong miền có kích thước \(O(\log m)\) bit:

\[
r_i=(r_{i-1}\cdot i)\bmod m.
\]

Với phép nhân phổ thông, mỗi bước có chi phí phụ thuộc độ dài bit của \(r_{i-1}\), \(i\) và \(m\). Nếu \(m\) vừa một từ máy, chi phí có thể gần \(O(1)\) theo word-RAM; trong mô hình bit, vẫn phải tính độ dài toán hạng.

Tương tự, fast doubling có thể tính:

\[
(F_n\bmod m,\ F_{n+1}\bmod m)
\]

bằng \(O(\log n)\) bước nhân/cộng modulo. Các toán hạng có \(O(\log m)\) bit, nên cận bit thường là:

\[
O(M(\log m)\log n).
\]

Đây là bài toán khác với xuất chính xác \(F_n\), vì đầu ra modulo chỉ có \(O(\log m)\) bit thay vì \(\Theta(n)\) bit.

## 17. Tràn số trong kiểu số nguyên cố định

Kiểu số nguyên \(w\) bit chỉ biểu diễn được một miền hữu hạn. Nếu kết quả vượt miền đó, phép tính có thể:

- Tràn và quay vòng theo modulo \(2^w\) với số học không dấu.
- Gây hành vi không xác định hoặc lỗi theo ngôn ngữ và kiểu dữ liệu.
- Bị từ chối hoặc báo ngoại lệ nếu thư viện kiểm tra tràn.

Giai thừa tăng rất nhanh. Với một kiểu số nguyên cố định, chỉ một số lượng nhỏ giá trị \(n\) có thể được biểu diễn chính xác. Fibonacci cũng vượt giới hạn sau một chỉ số hữu hạn.

Nếu bài toán yêu cầu kết quả chính xác với \(n\) lớn, cần dùng số nguyên độ chính xác tùy ý (big integer) hoặc một biểu diễn khác. Nếu chỉ cần kết quả modulo, phải thực hiện modulo có chủ đích; không được dựa vào tràn ngầm của kiểu số nguyên để thay thế.

## 18. Chi phí chuyển đổi và in kết quả

Một chương trình có thể tính được số nguyên lớn trong bộ nhớ nhưng vẫn cần thời gian để:

1. Chuyển biểu diễn nội bộ sang chuỗi thập phân.
2. Tạo dấu âm, dấu phân cách hoặc định dạng.
3. Ghi các chữ số ra tệp, terminal hoặc mạng.

Với \(n!\), số chữ số thập phân là \(\Theta(n\log n)\). Với \(F_n\), số chữ số thập phân là \(\Theta(n)\). Do đó, chỉ riêng việc ghi toàn bộ kết quả đã có cận dưới theo các độ dài này.

Chi phí chuyển đổi cơ số có thể phụ thuộc thuật toán chia để trị, phép chia số nguyên lớn và cấu trúc bộ đệm. Khi báo cáo thời gian, cần nêu có tính bước chuyển đổi và I/O hay không.

Không nên đo riêng thời gian tính số nguyên rồi dùng nó làm thời gian hoàn chỉnh của chương trình nếu ứng dụng thực sự phải in kết quả.

## 19. Bộ nhớ cần thiết cho kết quả và số trung gian

Để lưu một số nguyên \(b\) bit, cần \(\Theta(b)\) bit bộ nhớ.

Vì vậy:

- Lưu \(n!\) cần \(\Theta(n\log n)\) bit.
- Lưu \(F_n\) cần \(\Theta(n)\) bit.

Thuật toán Fibonacci lặp chỉ cần giữ hai số liên tiếp, nên bộ nhớ số học chính là \(O(n)\) bit ngoài biến điều khiển và bộ đệm.

Thuật toán giai thừa tuần tự có thể giữ tích hiện tại và biến \(i\), nên bộ nhớ số học chính là \(O(n\log n)\) bit. Cây tích có thể cần giữ nhiều tích trung gian cùng lúc; bộ nhớ đỉnh phụ thuộc cách thực hiện tuần tự hay song song.

Nếu thuật toán tạo bản sao của số nguyên lớn trong mỗi phép toán, bộ nhớ tạm có thể lớn hơn đáng kể. Phân tích triển khai cần tính số bản sao và vùng làm việc của thư viện big integer.

## 20. Vì sao đếm phép toán có thể gây kết luận sai?

Giả sử hai thuật toán đều thực hiện \(n\) phép toán số học:

- Thuật toán A cộng các số nhỏ có 32 bit.
- Thuật toán B nhân các số nguyên có hàng triệu bit.

Trong mô hình bit, chi phí hai thuật toán rất khác nhau.

Tương tự, thuật toán Fibonacci lặp thực hiện \(O(n)\) phép cộng, nhưng phép cộng thứ \(i\) thao tác trên số có \(\Theta(i)\) bit. Tổng chi phí là \(O(n^2)\), không phải \(O(n)\) bit operations.

Một phân tích đúng cần:

1. Xác định độ dài từng toán hạng ở mỗi bước.
2. Gán chi phí cho phép toán theo độ dài đó.
3. Cộng chi phí qua tất cả bước.
4. Tính kích thước đầu ra và chi phí ghi.
5. Tính bộ nhớ cho số trung gian và bản sao.

## 21. Đầu vào và đầu ra trong mô hình bit

Giả sử đầu vào chỉ là số \(n\) được mã hóa nhị phân. Kích thước đầu vào:

\[
m=\Theta(\log n).
\]

Nếu đầu ra là \(n!\) hoặc \(F_n\) chính xác, độ dài đầu ra lần lượt:

\[
\Theta(n\log n),\qquad\Theta(n).
\]

Đây là một ví dụ về bài toán có đầu ra dài hơn nhiều so với đầu vào. Một thuật toán có thể cần thời gian mũ theo số bit của đầu vào chỉ vì phải ghi kết quả.

Nếu yêu cầu chỉ là:

- Kiểm tra \(n!\) có chia hết cho một số cố định không.
- Tính \(F_n\bmod m\).
- Trả lời một tính chất của kết quả.

thì không nhất thiết phải tạo toàn bộ số nguyên. Độ phức tạp phụ thuộc vào đầu ra thực sự được yêu cầu.

## 22. Đo thực nghiệm với số nguyên lớn

Khi benchmark thuật toán giai thừa hoặc Fibonacci, cần ghi:

- Chỉ số \(n\) và cách mã hóa đầu vào.
- Độ dài bit của kết quả.
- Thư viện big integer và phiên bản.
- Thuật toán nhân được thư viện sử dụng nếu biết.
- Thời gian tính số nguyên.
- Thời gian chuyển sang chuỗi thập phân.
- Thời gian ghi tệp hoặc xuất ra thiết bị.
- Bộ nhớ cực đại và số lượng bản sao tạm.

Nên tách ba khoảng đo:

1. Khởi tạo và đọc đầu vào.
2. Tính kết quả số học.
3. Chuyển đổi và xuất kết quả.

Nếu chỉ đo tổng thời gian, ta khó biết chi phí đến từ phép toán số học, cấp phát bộ nhớ hay I/O. Nếu so sánh hai thuật toán, phải dùng cùng định dạng đầu ra và cùng quy ước tính thời gian.

## 23. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Đếm mỗi phép cộng/nhân là \(O(1)\) | Số bit của toán hạng tăng theo quá trình tính | Dùng bit complexity hoặc nêu rõ word-RAM |
| Kết luận giai thừa có \(O(n)\) bit | Bỏ qua tốc độ tăng của tích | Dùng Stirling hoặc tổng logarit để suy ra \(\Theta(n\log n)\) |
| Kết luận Fibonacci có \(\Theta(\log n)\) bit | Nhầm độ dài mã hóa chỉ số \(n\) với độ dài \(F_n\) | Dùng công thức Binet, suy ra \(\Theta(n)\) bit |
| Gọi thuật toán Fibonacci lặp là \(O(n)\) trong bit model | Có \(O(n)\) phép cộng nhưng độ dài toán hạng tăng | Cộng chi phí \(O(i)\) của từng phép cộng |
| Bỏ qua độ dài số trung gian | Phép nhân có thể đắt hơn phép cộng trên số nhỏ | Theo dõi số bit ở từng bước |
| Bỏ qua chi phí in kết quả | Kết quả có thể dài hàng triệu bit | Tính độ dài đầu ra và I/O |
| Dựa vào tràn số để tính chính xác | Giá trị bị thay đổi khi vượt miền kiểu dữ liệu | Dùng big integer hoặc số học modulo có chủ đích |
| Dùng cận số học chính xác cho bài toán modulo | Kết quả modulo nhỏ hơn rất nhiều | Phân tích riêng kích thước toán hạng modulo |
| So sánh thuật toán nhưng khác định dạng đầu ra | Chi phí chuyển đổi và ghi không tương đương | Chuẩn hóa đầu ra và cách đo |
| Chỉ báo thời gian mà không báo bộ nhớ | Số nguyên lớn và bản sao tạm có thể chiếm nhiều RAM | Báo số bit lưu trữ và vùng làm việc |

## 24. Quy trình phân tích một thuật toán số học

Khi phân tích giai thừa, Fibonacci hoặc thuật toán số nguyên lớn khác:

1. **Xác định cách mã hóa đầu vào.** \(n\) được cho bằng nhị phân, unary hay kiểu số nguyên cố định?
2. **Xác định yêu cầu đầu ra.** Số nguyên chính xác, chuỗi thập phân, modulo hay chỉ một thuộc tính?
3. **Tính độ dài kết quả.** Dùng logarit, Stirling, Binet hoặc cận phù hợp.
4. **Theo dõi kích thước trung gian.** Độ dài bit tăng ra sao sau mỗi vòng lặp?
5. **Chọn mô hình phép toán.** Phép cộng, nhân, chia dùng chi phí bit nào?
6. **Tính tổng chi phí.** Cộng chi phí của từng bước, không chỉ đếm số vòng.
7. **Xem xét thuật toán nhanh hơn.** Cây tích, fast doubling hoặc phép nhân nhanh có thể giảm chi phí nào?
8. **Tính cận dưới đầu ra.** Không thể ghi nhanh hơn độ dài kết quả tường minh.
9. **Tính bộ nhớ.** Bao gồm kết quả, số trung gian, bản sao và vùng làm việc.
10. **Kiểm tra tràn số.** Kiểu dữ liệu có đủ bit để giữ kết quả chính xác không?
11. **Tách chuyển đổi và I/O.** Ghi rõ thời gian in và truyền kết quả.
12. **Báo cáo tham số.** Phân biệt giá trị \(n\), số bit của đầu vào và số bit của đầu ra.

## 25. Bài tập tự kiểm tra

### Bài 1

Độ dài bit của \(n!\) thuộc bậc nào?

**Đáp án:**

\[
\Theta(n\log n).
\]

### Bài 2

Độ dài bit của \(F_n\) thuộc bậc nào?

**Đáp án:**

\[
\Theta(n).
\]

### Bài 3

Vì sao thuật toán Fibonacci lặp có \(O(n)\) phép cộng nhưng \(O(n^2)\) bit operations?

**Đáp án:** Phép cộng ở bước \(i\) thao tác trên các số có \(\Theta(i)\) bit, nên tổng chi phí là \(\sum_{i=1}^{n}O(i)=O(n^2)\).

### Bài 4

Nếu đầu vào \(n\) được mã hóa bằng \(m\) bit, độ dài kết quả \(F_n\) có thể lớn cỡ nào theo \(m\)?

**Đáp án:** Vì \(n\) có thể cỡ \(2^m\), độ dài \(F_n\) có thể là \(\Theta(2^m)\) bit.

### Bài 5

Một thuật toán phải xuất chính xác \(n!\) ở dạng nhị phân. Cận dưới thời gian chỉ từ việc ghi kết quả là bao nhiêu?

**Đáp án:**

\[
\Omega(n\log n).
\]

### Bài 6

Vì sao tính \(F_n\bmod m\) có thể rẻ hơn tính chính xác \(F_n\)?

**Đáp án:** Kết quả modulo chỉ cần \(O(\log m)\) bit; các số trung gian có thể được giữ trong miền modulo thay vì tăng lên \(\Theta(n)\) bit.

### Bài 7

Nếu dùng nhân phổ thông cho hai số \(b\) bit, cận thời gian điển hình là bao nhiêu?

**Đáp án:** \(O(b^2)\) bit operations. Các thuật toán nhân nhanh có thể cải thiện cận này.

## 26. Kết luận

Độ dài kết quả số học là một phần thiết yếu của phân tích thuật toán. Công thức Stirling cho thấy giai thừa có \(\Theta(n\log n)\) bit, trong khi công thức Binet cho thấy Fibonacci có \(\Theta(n)\) bit. Do đó, ngay cả khi một thuật toán chỉ thực hiện số lượng phép toán tuyến tính, chi phí bit vẫn có thể cao hơn vì mỗi phép toán làm việc trên số nguyên ngày càng dài.

Muốn phân tích đúng, cần phân biệt số phép toán với chi phí theo độ dài toán hạng; theo dõi kích thước số trung gian; dùng \(M(b)\) cho phép nhân số nguyên lớn; và tính cả bộ nhớ, chuyển đổi cơ số, ghi kết quả. Cũng phải phân biệt đầu vào \(n\) mã hóa nhị phân với giá trị số \(n\), và kết quả chính xác với kết quả modulo. Những phân biệt này giúp đánh giá đúng thời gian, bộ nhớ và giới hạn không thể tránh của thuật toán số học.
