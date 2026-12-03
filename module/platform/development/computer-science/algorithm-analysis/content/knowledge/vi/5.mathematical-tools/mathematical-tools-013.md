# Dãy tăng trưởng, giới hạn và các phép so sánh tỉ số

Phân tích thuật toán thường yêu cầu so sánh hai hàm chi phí để biết hàm nào tăng nhanh hơn khi kích thước đầu vào lớn dần. Ta có thể nhìn vào bảng giá trị hoặc vẽ đồ thị, nhưng những cách đó chỉ cho biết hành vi trên một phạm vi hữu hạn. Giới hạn và phép so sánh tỉ số cung cấp công cụ toán học để mô tả xu hướng khi \(n\) tiến tới vô hạn.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, các công cụ này giúp so sánh những dãy tăng trưởng như \(\log n\), \(n\), \(n\log n\), \(n^2\), \(2^n\) và \(n!\). Chúng cũng giúp chứng minh quan hệ \(O\), \(\Omega\), \(\Theta\), phân biệt tăng trưởng đa thức với tăng trưởng mũ, và giải thích vì sao một số hạng chi phối tổng thời gian chạy khi đầu vào đủ lớn.

## 1. Hàm và dãy tăng trưởng trong phân tích thuật toán

Một thuật toán có thể được mô tả bằng hàm chi phí \(T(n)\), trong đó \(n\) là kích thước đầu vào. Với thuật toán đệ quy hoặc một quá trình lặp, ta cũng thường gặp một dãy \(a_0,a_1,a_2,\ldots\), trong đó mỗi số hạng mô tả chi phí tại một kích thước hoặc một bước.

Ví dụ:

- \(T(n)=3n+5\) mô tả một chi phí tăng tuyến tính.
- \(T(n)=n^2+4n+7\) mô tả một chi phí có thành phần bậc hai chi phối.
- \(a_n=2^n\) là dãy tăng theo cấp số nhân.
- \(a_n=n!\) là dãy giai thừa, tăng nhanh hơn mọi hàm mũ \(c^n\) với \(c\) cố định.

Trong phân tích tiệm cận, ta quan tâm đến hành vi khi \(n\) đủ lớn. Các giá trị nhỏ vẫn quan trọng trong thực tế, nhưng chúng thường không quyết định lớp tăng trưởng dài hạn.

### Vì sao cần so sánh tăng trưởng?

Giả sử hai thuật toán có thời gian:

\[
T_A(n)=4n^2+20n+8
\]

\[
T_B(n)=100n\log_2 n+50n
\]

Với đầu vào nhỏ, thuật toán B có thể chịu chi phí hằng số lớn hơn. Khi \(n\) tăng, thành phần \(n^2\) tăng nhanh hơn \(n\log n\), nên cuối cùng thuật toán A sẽ cần nhiều thao tác hơn thuật toán B theo mô hình này.

So sánh tăng trưởng cho biết xu hướng dài hạn và giúp nhận diện thành phần chi phối. Nó không tự dự đoán thời điểm giao nhau hay thời gian thực thi bằng giây; những điều đó còn phụ thuộc hằng số và môi trường chạy.

## 2. Giới hạn của một dãy số

Cho dãy \(a_n\). Ta nói dãy hội tụ đến \(L\) nếu các số hạng tiến gần tùy ý đến \(L\) khi chỉ số \(n\) đủ lớn. Ký hiệu:

\[
\lim_{n\to\infty}a_n=L
\]

Ý nghĩa trực quan: với mọi sai số dương \(\varepsilon\), tồn tại một chỉ số \(N\) sao cho với mọi \(n\geq N\), ta có:

\[
|a_n-L|<\varepsilon
\]

Nếu dãy tăng không bị chặn, ta có thể viết giới hạn là \(+\infty\). Tương tự, dãy giảm không bị chặn có giới hạn \(-\infty\).

Một vài giới hạn cơ bản:

\[
\lim_{n\to\infty}\frac{1}{n}=0
\]

\[
\lim_{n\to\infty}\frac{n+1}{n}=1
\]

\[
\lim_{n\to\infty}n^k=+\infty \quad (k>0)
\]

\[
\lim_{n\to\infty}c^n=+\infty \quad (c>1)
\]

Không phải dãy nào cũng có giới hạn. Chẳng hạn, dãy \((-1)^n\) luân phiên giữa 1 và -1 nên không hội tụ. Trong phân tích tăng trưởng, dãy không hội tụ vẫn có thể được so sánh bằng cận trên và cận dưới.

### Các quy tắc giới hạn thường dùng

Nếu các giới hạn tồn tại và các phép toán có nghĩa, ta có thể dùng các quy tắc:

- Tổng: \(\lim(a_n+b_n)=\lim a_n+\lim b_n\).
- Hiệu: \(\lim(a_n-b_n)=\lim a_n-\lim b_n\).
- Tích: \(\lim(a_nb_n)=(\lim a_n)(\lim b_n)\).
- Thương: \(\lim(a_n/b_n)=(\lim a_n)/(\lim b_n)\), nếu giới hạn mẫu khác 0.
- Lũy thừa: với số mũ cố định và điều kiện thích hợp, có thể chuyển giới hạn qua phép lũy thừa.

Khi gặp dạng vô định như \(\infty/\infty\), không thể kết luận chỉ bằng cách thay trực tiếp. Cần biến đổi biểu thức, so sánh bậc hoặc dùng một định lý phù hợp.

## 3. So sánh hai hàm bằng giới hạn tỉ số

Cho hai hàm \(f(n)\) và \(g(n)\) dương từ một điểm trở đi. Xét tỉ số:

\[
R(n)=\frac{f(n)}{g(n)}
\]

Giới hạn của \(R(n)\) cho biết mức tăng trưởng tương đối của hai hàm.

**Quy tắc so sánh tỉ số**

| Giới hạn của \(f(n)/g(n)\) | Kết luận |
|---|---|
| \(0\) | \(f(n)=o(g(n))\), do đó \(f(n)=O(g(n))\) |
| \(c\), với \(0<c<\infty\) | \(f(n)=\Theta(g(n))\) |
| \(+\infty\) | \(f(n)=\omega(g(n))\), do đó \(g(n)=O(f(n))\) |

Quy tắc này giả định các hàm dương từ một điểm trở đi. Nếu hàm có thể bằng 0 hoặc đổi dấu, cần điều chỉnh cách xét tỉ số hoặc dùng định nghĩa trực tiếp của ký pháp tiệm cận.

Các ký hiệu trong bảng có ý nghĩa cụ thể:

- \(f(n)=O(g(n))\) nếu tồn tại hằng số \(C>0\) và \(n_0\) sao cho \(f(n)\leq Cg(n)\) với mọi \(n\geq n_0\).
- \(f(n)=\Omega(g(n))\) nếu tồn tại hằng số \(c>0\) và \(n_0\) sao cho \(f(n)\geq cg(n)\) với mọi \(n\geq n_0\).
- \(f(n)=\Theta(g(n))\) khi cả hai cận trên và dưới đều đúng.
- \(f(n)=o(g(n))\) là quan hệ chặt hơn \(O\), tương ứng với tỉ số tiến về 0; \(f(n)=\omega(g(n))\) tương ứng với tỉ số tiến đến \(+\infty\).

### Trường hợp tỉ số tiến về 0

Nếu:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0
\]

thì \(f\) tăng chậm hơn \(g\) theo nghĩa tiệm cận chặt. Ví dụ:

\[
\lim_{n\to\infty}\frac{n}{n^2}
=\lim_{n\to\infty}\frac{1}{n}=0
\]

Suy ra:

\[
n=o(n^2)
\]

và do đó \(n=O(n^2)\).

### Trường hợp tỉ số tiến đến hằng số dương

Nếu:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=c,\qquad 0<c<\infty
\]

thì hai hàm cùng bậc tăng trưởng:

\[
f(n)=\Theta(g(n))
\]

Ví dụ:

\[
\lim_{n\to\infty}\frac{5n^2+3n}{2n^2+9}
=\frac{5}{2}
\]

Vì giới hạn là hằng số dương hữu hạn, ta kết luận:

\[
5n^2+3n=\Theta(2n^2+9)=\Theta(n^2)
\]

### Trường hợp tỉ số tiến đến vô hạn

Nếu:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty
\]

thì \(f\) tăng nhanh hơn \(g\). Ví dụ:

\[
\lim_{n\to\infty}\frac{n^3}{n\log n}
=\lim_{n\to\infty}\frac{n^2}{\log n}
=+\infty
\]

Do đó \(n\log n=o(n^3)\).

## 4. So sánh đa thức bằng hệ số và bậc cao nhất

Với đa thức:

\[
P(n)=a_dn^d+a_{d-1}n^{d-1}+\cdots+a_1n+a_0
\]

trong đó \(a_d\neq 0\), thành phần bậc cao nhất chi phối tốc độ tăng trưởng. Nếu hệ số đầu dương, ta có:

\[
P(n)=\Theta(n^d)
\]

Lý do là khi chia cả đa thức cho \(n^d\):

\[
\frac{P(n)}{n^d}
=a_d+\frac{a_{d-1}}{n}+\cdots+\frac{a_0}{n^d}
\]

Khi \(n\to\infty\), mọi phân số có mẫu chứa lũy thừa dương của \(n\) đều tiến về 0, nên giới hạn bằng \(a_d\).

Ví dụ:

\[
\frac{7n^4+2n^2+9}{n^4}
=7+\frac{2}{n^2}+\frac{9}{n^4}
\longrightarrow 7
\]

Suy ra \(7n^4+2n^2+9=\Theta(n^4)\).

Quy tắc này giải thích vì sao trong phân tích tiệm cận, ta thường bỏ các hệ số hằng và các số hạng bậc thấp hơn. Tuy nhiên, khi ước lượng thời gian chạy thực tế trên một miền đầu vào hữu hạn, các thành phần bị bỏ qua vẫn có thể quan trọng.

## 5. So sánh logarit, lũy thừa và hàm mũ

Một thứ tự tăng trưởng thường gặp trong phân tích thuật toán là:

\[
\log n \prec n^a \prec c^n \prec n!
\]

với \(a>0\), \(c>1\) cố định; thứ tự này được hiểu theo nghĩa hàm đứng bên trái là \(o\) của hàm đứng bên phải. Cụ thể:

\[
\log n=o(n^a)
\]

\[
n^a=o(c^n)
\]

\[
c^n=o(n!)
\]

Với các hằng số \(a>0\) và \(c>1\), có thể dùng giới hạn tỉ số để chứng minh từng quan hệ.

### Logarit so với lũy thừa

Xét:

\[
\lim_{n\to\infty}\frac{\log n}{n^a}=0
\]

Logarit tăng chậm hơn mọi lũy thừa dương của \(n\). Cụ thể, nếu thời gian chạy có bậc \(\Theta(\log n)\), nó tăng chậm hơn một hàm có bậc \(\Theta(n^a)\) với mọi \(a>0\).

### Lũy thừa so với hàm mũ

Xét \(f(n)=n^a\) và \(g(n)=c^n\). Ta có:

\[
\frac{f(n)}{g(n)}=\frac{n^a}{c^n}
\]

Mỗi khi \(n\) tăng thêm 1, tỉ số giảm theo hệ số tiệm cận \(1/c\), nhỏ hơn 1. Do đó tỉ số tiến về 0 và:

\[
n^a=o(c^n)
\]

Điều này giải thích vì sao thuật toán thời gian mũ có thể trở nên không khả thi rất nhanh khi đầu vào tăng, dù với \(n\) nhỏ nó có thể chạy tốt.

### Hàm mũ so với giai thừa

Theo công thức Stirling:

\[
n!\sim \sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\]

Với mọi hằng số \(c>1\), ta có:

\[
\frac{c^n}{n!}\longrightarrow 0
\]

nên \(c^n=o(n!)\). Giai thừa tăng nhanh hơn hàm mũ có cơ số cố định.

## 6. Dãy số và tỉ số của hai số hạng liên tiếp

Ngoài việc so sánh hai hàm \(f(n)\) và \(g(n)\), ta có thể khảo sát một dãy dương \(a_n\) bằng tỉ số hai số hạng liên tiếp:

\[
r_n=\frac{a_{n+1}}{a_n}
\]

Tỉ số này cho biết dãy thay đổi bao nhiêu lần sau mỗi bước. Nó đặc biệt hữu ích khi dãy được định nghĩa bằng truy hồi hoặc có dạng tích.

| Dãy | Tỉ số liên tiếp | Nhận xét |
|---|---|---|
| \(a_n=n^k\), \(k>0\) | \(\left(1+\frac{1}{n}\right)^k\to 1\) | Tăng đa thức |
| \(a_n=c^n\), \(c>1\) | \(c\) | Tăng theo hàm mũ |
| \(a_n=n!\) | \(n+1\) | Tỉ số tăng không bị chặn |
| \(a_n=1/n^k\) | \(\left(\frac{n}{n+1}\right)^k\to 1\) | Giảm về 0 theo đa thức |

### Khi giới hạn tỉ số nhỏ hơn 1

Nếu \(a_n>0\) và:

\[
\lim_{n\to\infty}\frac{a_{n+1}}{a_n}=r,\qquad 0<r<1
\]

thì chọn một số \(q\) sao cho \(r<q<1\). Từ một chỉ số đủ lớn, ta có \(a_{n+1}\leq q a_n\). Lặp bất đẳng thức cho thấy dãy bị chặn trên bởi một cấp số nhân giảm. Vì vậy \(a_n\) tiến về 0 với tốc độ ít nhất là cấp số nhân.

Nếu \(r>1\), chọn \(q\) thỏa \(1<q<r\). Từ một chỉ số đủ lớn, \(a_{n+1}\geq q a_n\), nên dãy tăng ít nhất theo cấp số nhân.

### Khi giới hạn tỉ số bằng 1

Nếu:

\[
\lim_{n\to\infty}\frac{a_{n+1}}{a_n}=1
\]

thì chưa thể kết luận dãy tăng chậm, tăng nhanh hay hội tụ. Nhiều dãy có tốc độ rất khác nhau nhưng cùng có tỉ số liên tiếp tiến đến 1:

- \(a_n=n\) tăng tuyến tính.
- \(a_n=n^5\) tăng đa thức bậc năm.
- \(a_n=e^{\sqrt n}\) tăng nhanh hơn mọi đa thức nhưng chậm hơn \(c^n\) với \(c>1\) cố định.
- \(a_n=1/n\) giảm về 0.

Vì vậy, giới hạn tỉ số liên tiếp bằng 1 là trường hợp chưa đủ thông tin. Cần dùng thêm phép so sánh khác, chẳng hạn lấy logarit, so sánh với \(n^k\), hoặc xét tỉ số của hai hàm.

### Tỉ số liên tiếp và tỉ số hai hàm là hai phép kiểm tra khác nhau

Không nên nhầm:

\[
\frac{a_{n+1}}{a_n}
\qquad\text{với}\qquad
\frac{f(n)}{g(n)}
\]

Tỉ số liên tiếp khảo sát tốc độ thay đổi của một dãy qua mỗi bước. Tỉ số \(f(n)/g(n)\) so sánh trực tiếp hai hàm hoặc hai dãy. Cả hai đều dùng giới hạn, nhưng trả lời câu hỏi khác nhau.

## 7. Quy tắc lấy logarit để so sánh tăng trưởng

Khi hàm có dạng lũy thừa hoặc giai thừa, lấy logarit có thể biến tích thành tổng và làm biểu thức dễ so sánh hơn. Với các hàm dương:

\[
\log(f(n)g(n))=\log f(n)+\log g(n)
\]

\[
\log(f(n)^k)=k\log f(n)
\]

Vì logarit là hàm tăng, nếu \(\log f(n)\) và \(\log g(n)\) có quan hệ tăng trưởng rõ ràng, ta có thể suy ra quan hệ giữa \(f(n)\) và \(g(n)\). Tuy nhiên, cần nhớ rằng việc lấy logarit không bảo toàn mọi ký hiệu tiệm cận theo cách máy móc; phải diễn giải kết quả qua hàm mũ.

Ví dụ so sánh \(n!\) với \(n^n\). Từ Stirling:

\[
\log(n!)=n\log n-n+O(\log n)
\]

Trong khi:

\[
\log(n^n)=n\log n
\]

Hiệu hai logarit là:

\[
\log(n^n)-\log(n!)=n-O(\log n)
\]

Hiệu này tiến đến vô hạn, nên:

\[
\frac{n^n}{n!}\longrightarrow\infty
\]

Do đó \(n!=o(n^n)\).

## 8. Quy tắc L'Hôpital và giới hạn của tỉ số

Khi so sánh hai hàm liên tục có dạng vô định \(0/0\) hoặc \(\infty/\infty\), quy tắc L'Hôpital có thể giúp tính giới hạn bằng cách xét đạo hàm của tử và mẫu. Dù phân tích thuật toán thường làm việc với dãy số nguyên, ta có thể mở rộng hàm sang biến thực để áp dụng định lý nếu các điều kiện của nó được thỏa mãn.

Ví dụ:

\[
\lim_{x\to\infty}\frac{\ln x}{x^a}
\]

Đây là dạng \(\infty/\infty\). Lấy đạo hàm tử và mẫu:

\[
\lim_{x\to\infty}\frac{1/x}{a x^{a-1}}
=
\lim_{x\to\infty}\frac{1}{a x^a}=0
\]

Vì vậy \(\ln n=o(n^a)\).

Không phải mọi giới hạn đều cần L'Hôpital. Với đa thức, chia cho lũy thừa cao nhất thường đơn giản hơn. Với hàm mũ, có thể dùng tỉ số liên tiếp. Chỉ áp dụng L'Hôpital khi biểu thức có dạng vô định thích hợp và các điều kiện khả vi, mẫu số và giới hạn đạo hàm được đáp ứng.

## 9. Khi giới hạn tỉ số không tồn tại

Giới hạn tỉ số là một công cụ mạnh, nhưng không phải lúc nào cũng tồn tại. Ví dụ:

\[
f(n)=n(2+\sin n),\qquad g(n)=n
\]

Khi đó:

\[
\frac{f(n)}{g(n)}=2+\sin n
\]

Tỉ số dao động và không hội tụ. Tuy vậy, vì:

\[
1\leq 2+\sin n\leq 3
\]

nên vẫn có:

\[
f(n)=\Theta(g(n))=\Theta(n)
\]

Điều này nhắc ta rằng giới hạn tỉ số là điều kiện đủ tiện lợi để kết luận, không phải cách duy nhất. Nếu tỉ số bị chặn trên bởi một hằng số thì có thể suy ra quan hệ \(O\). Nếu tỉ số bị chặn dưới bởi một hằng số dương thì có thể suy ra quan hệ \(\Omega\). Nếu cả hai điều kiện cùng đúng thì có quan hệ \(\Theta\).

Khi dãy có dao động mạnh hoặc bằng 0 tại nhiều vị trí, cần dùng định nghĩa trực tiếp của \(O\), \(\Omega\) và \(\Theta\), hoặc khảo sát giới hạn trên và giới hạn dưới.

## 10. Ứng dụng vào phân tích tổng thời gian chạy

Một thuật toán có thể thực hiện nhiều nhóm công việc:

\[
T(n)=5n^2+20n\log n+100n+7
\]

Để xác định bậc tăng trưởng, chia cho \(n^2\):

\[
\frac{T(n)}{n^2}
=5+\frac{20\log n}{n}+\frac{100}{n}+\frac{7}{n^2}
\]

Các số hạng sau 5 đều tiến về 0, nên:

\[
\lim_{n\to\infty}\frac{T(n)}{n^2}=5
\]

Suy ra:

\[
T(n)=\Theta(n^2)
\]

Điều này có nghĩa thành phần \(5n^2\) chi phối tổng thời gian khi \(n\) đủ lớn. Các thành phần còn lại vẫn tiêu tốn thời gian, nhưng tỷ trọng tương đối của chúng giảm dần so với \(n^2\).

### Ví dụ: hai vòng lặp có số lần chạy khác nhau

~~~python
def process(n):
    total = 0

    for i in range(n):
        total += 1

    for i in range(n):
        for j in range(n):
            total += 1

    return total
~~~

Vòng lặp đầu thực hiện \(n\) lần. Hai vòng lặp lồng nhau thực hiện \(n^2\) lần. Tổng số thao tác có dạng:

\[
T(n)=c_1n+c_2n^2+c_0
\]

với các hằng số dương phù hợp. Vì \(n=o(n^2)\), ta có \(T(n)=\Theta(n^2)\).

## 11. Bảng tăng trưởng tham khảo

Bảng dưới đây giúp định hướng so sánh. Thứ tự là từ tăng chậm đến tăng nhanh trong điều kiện các hằng số và số mũ được cố định như mô tả.

| Hàm | Tên thường gọi | Ví dụ trong thuật toán |
|---|---|---|
| \(1\) | Hằng số | Truy cập mảng theo chỉ số |
| \(\log n\) | Logarit | Tìm kiếm nhị phân |
| \((\log n)^k\) | Logarit lũy thừa | Một số thuật toán trên cấu trúc phân cấp |
| \(n\) | Tuyến tính | Duyệt mảng |
| \(n\log n\) | Tuyến tính-logarit | Merge Sort, Heap Sort |
| \(n^2\) | Bậc hai | So sánh mọi cặp phần tử |
| \(n^k\) | Đa thức bậc \(k\) | Một số quy hoạch động với số tham số cố định |
| \(c^n\) | Hàm mũ | Liệt kê mọi tập con |
| \(n!\) | Giai thừa | Liệt kê mọi hoán vị |

Bảng này là công cụ định hướng chứ không thay thế phép chứng minh. Ví dụ, \(n^{100}\) vẫn là đa thức dù có thể lớn hơn \(2^n\) ở một số miền đầu vào nhỏ. So sánh tiệm cận chỉ nói về xu hướng khi \(n\) đủ lớn.

## 12. Quy trình so sánh hai hàm tăng trưởng

Khi cần xác định quan hệ giữa \(f(n)\) và \(g(n)\), có thể thực hiện theo các bước:

1. **Xác định miền xác định:** kiểm tra hai hàm có dương từ một điểm trở đi hay không để phép chia hợp lệ.
2. **Lập tỉ số:** viết \(R(n)=f(n)/g(n)\).
3. **Rút gọn biểu thức:** chia cho lũy thừa cao nhất, tách logarit hoặc biến đổi tích và lũy thừa.
4. **Tính giới hạn:** xác định \(R(n)\) tiến về 0, hằng số dương, vô hạn hay không tồn tại.
5. **Suy ra ký hiệu:** lần lượt kết luận \(o\), \(\Theta\), \(\omega\) hoặc dùng cận để kết luận \(O\), \(\Omega\).
6. **Kiểm tra điều kiện:** nếu giới hạn không tồn tại, khảo sát cận trên/cận dưới hoặc dùng định nghĩa tiệm cận trực tiếp.
7. **Diễn giải theo thuật toán:** nêu thành phần nào chi phối và kết luận đang nói về trường hợp nào của đầu vào.

Với dãy \(a_n\), nếu mục tiêu là tìm tốc độ tăng của chính dãy, có thể khảo sát thêm \(a_{n+1}/a_n\). Nếu giới hạn tỉ số bằng 1, không nên dừng lại ở đó; hãy chuyển sang một phép so sánh khác.

## 13. Những nhầm lẫn thường gặp

- **Cho rằng giới hạn tỉ số bằng 0 là hai hàm cùng bậc:** thực tế \(f/g\to 0\) có nghĩa \(f=o(g)\), tức \(f\) tăng chậm hơn hẳn \(g\).
- **Nhầm giới hạn hữu hạn bất kỳ với \(\Theta\):** giới hạn phải là hằng số dương và hữu hạn. Nếu giới hạn bằng 0 thì quan hệ là \(o\); nếu vô hạn thì quan hệ là \(\omega\).
- **Kết luận khi giới hạn không tồn tại:** không có giới hạn không đồng nghĩa không thể so sánh. Tỉ số vẫn có thể bị chặn trên và dưới bởi các hằng số dương.
- **Dùng tỉ số liên tiếp thay cho tỉ số hai hàm:** \(a_{n+1}/a_n\) mô tả biến đổi qua bước; \(f(n)/g(n)\) so sánh hai hàm.
- **Kết luận từ một vài giá trị nhỏ:** các giá trị đầu có thể gây hiểu nhầm do hằng số và số hạng bậc thấp.
- **Dùng L'Hôpital không đúng điều kiện:** chỉ áp dụng cho dạng vô định thích hợp và khi các điều kiện của định lý được thỏa mãn.
- **Coi thứ tự tăng trưởng là dự đoán thời gian chạy tuyệt đối:** ký pháp tiệm cận bỏ qua hằng số, chi phí truy cập dữ liệu và đặc điểm phần cứng.
- **Quên giả định hàm dương:** quy tắc tỉ số cần mẫu khác 0 và thường giả định các hàm không âm từ một điểm trở đi.

## 14. Tự kiểm tra

**Câu 1.** Nếu \(\lim_{n\to\infty} f(n)/g(n)=0\), quan hệ tiệm cận nào đúng?

Đáp án: \(f(n)=o(g(n))\), và do đó \(f(n)=O(g(n))\).

**Câu 2.** Nếu \(\lim f(n)/g(n)=7\), với hai hàm dương từ một điểm trở đi, có thể kết luận gì?

Đáp án: \(f(n)=\Theta(g(n))\), vì giới hạn là hằng số dương hữu hạn.

**Câu 3.** So sánh \(3n^3+2n\) và \(8n^3+5n^2\).

Đáp án: tỉ số tiến đến \(3/8\), nên hai hàm cùng bậc \(\Theta(n^3)\).

**Câu 4.** Nếu \(a_{n+1}/a_n\to 1\), dãy có nhất thiết tăng tuyến tính không?

Đáp án: không. Dãy \(n^2\), \(n^5\), \(e^{\sqrt n}\) và \(1/n\) đều có tỉ số liên tiếp tiến đến 1 nhưng có hành vi tăng trưởng khác nhau.

**Câu 5.** Vì sao \(n!\) tăng nhanh hơn \(c^n\) với mọi \(c>1\) cố định?

Đáp án: theo Stirling, \(n!\sim\sqrt{2\pi n}(n/e)^n\), nên \(c^n/n!\to 0\).

**Câu 6.** Nếu tỉ số \(f(n)/g(n)\) dao động nhưng luôn nằm trong đoạn \([2,5]\), có thể kết luận gì?

Đáp án: \(f(n)=\Theta(g(n))\), vì tỉ số bị chặn trên và dưới bởi các hằng số dương.

## 15. Kết nối giới hạn và phép so sánh tỉ số với phân tích thuật toán

Giới hạn giúp chuyển nhận xét trực quan về “tăng nhanh hơn” thành kết luận toán học. Tỉ số \(f(n)/g(n)\) cho biết hai hàm có cùng bậc hay một hàm nhỏ hơn hẳn hàm kia; tỉ số liên tiếp \(a_{n+1}/a_n\) giúp nhận diện hành vi nhân lặp của một dãy. Khi các phép so sánh được áp dụng đúng điều kiện, ta có thể chứng minh số hạng chi phối, sắp xếp các lớp tăng trưởng và giải thích độ phức tạp tiệm cận của thuật toán.

Trong thực hành, hãy bắt đầu bằng cách xác định rõ kích thước đầu vào và hàm chi phí. Sau đó chọn phép so sánh phù hợp, tính giới hạn hoặc cận, rồi diễn giải kết quả theo số thao tác và bộ nhớ. Nếu giới hạn không đủ thông tin, hãy quay về định nghĩa hoặc dùng một công cụ khác. Cách làm này giúp mọi kết luận về tốc độ tăng trưởng có căn cứ và có thể kiểm tra.

