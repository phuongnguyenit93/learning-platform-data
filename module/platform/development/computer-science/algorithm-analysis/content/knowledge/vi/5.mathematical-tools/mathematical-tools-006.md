# Tổng của i, i² và các lũy thừa cố định

Khi phân tích một thuật toán có vòng lặp lồng nhau, số phép toán thường được biểu diễn bằng một tổng. Nếu vòng lặp bên trong chạy \(i\) lần ở lượt thứ \(i\), ta cần tính \(1+2+\cdots+n\). Nếu nó chạy \(i^2\) lần, ta cần tính \(1^2+2^2+\cdots+n^2\). Những tổng này xuất hiện thường xuyên đến mức có thể dùng công thức trực tiếp thay vì đếm từng bước.

Bài học này trình bày công thức tổng của các số nguyên liên tiếp, bình phương và lũy thừa cố định; giải thích cách suy ra và ước lượng chúng; sau đó áp dụng vào việc đếm phép toán. Điểm cần nhớ là số mũ \(p\) phải là một hằng số độc lập với \(n\) khi dùng kết luận \(\sum_{i=1}^{n}i^p=\Theta(n^{p+1})\).

## 1. Ký hiệu tổng

Ký hiệu sigma dùng để viết gọn phép cộng nhiều số hạng:

\[
\sum_{i=1}^{n}f(i)=f(1)+f(2)+\cdots+f(n)
\]

Trong biểu thức này:

- \(i\) là chỉ số chạy qua các giá trị nguyên từ 1 đến \(n\).
- \(f(i)\) là số hạng được cộng ở mỗi bước.
- \(n\) là số lượng số hạng.

Ví dụ:

\[
\sum_{i=1}^{4}i^2=1^2+2^2+3^2+4^2=30
\]

Chỉ số bắt đầu và kết thúc phải được đọc chính xác. Tổng từ \(i=0\) đến \(n-1\) có thể có công thức khác với tổng từ \(i=1\) đến \(n\), dù hai tổng thường có cùng bậc tăng trưởng.

Một số quy tắc biến đổi thường dùng:

\[
\begin{aligned}
\sum_{i=1}^{n}(f(i)+g(i))
&=\sum_{i=1}^{n}f(i)+\sum_{i=1}^{n}g(i)\\
\sum_{i=1}^{n}c f(i)
&=c\sum_{i=1}^{n}f(i)\\
\sum_{i=1}^{n}c
&=cn
\end{aligned}
\]

Ở đây \(c\) không phụ thuộc vào \(i\) hoặc \(n\). Các quy tắc tuyến tính này cho phép tách một tổng phức tạp thành các tổng đơn giản hơn.

## 2. Tổng các số nguyên liên tiếp

Tổng từ 1 đến \(n\) có công thức:

\[
\boxed{\sum_{i=1}^{n}i=\frac{n(n+1)}{2}}
\]

Do đó:

\[
\sum_{i=1}^{n}i=\frac{n^2+n}{2}
=\Theta(n^2)
\]

### Cách suy ra bằng ghép cặp

Đặt:

\[
S=1+2+\cdots+(n-1)+n
\]

Viết tổng theo thứ tự ngược lại:

\[
S=n+(n-1)+\cdots+2+1
\]

Cộng hai dòng theo từng vị trí, mỗi cặp đều có tổng \(n+1\), và có \(n\) cặp:

\[
2S=n(n+1)
\quad\Longrightarrow\quad
S=\frac{n(n+1)}{2}
\]

### Cách nhìn như một tổng lồng nhau

Có thể nhìn tổng trên như số cặp số nguyên \((i,j)\) thỏa \(1\leq j\leq i\leq n\). Với mỗi \(i\), có \(i\) giá trị của \(j\), nên số cặp là \(\sum_{i=1}^{n}i\). Công thức ghép cặp ở trên cho biết số cặp đó bằng \(n(n+1)/2\).

### Ví dụ tính giá trị

Với \(n=5\):

\[
1+2+3+4+5=\frac{5\cdot6}{2}=15
\]

Nếu một vòng lặp ngoài chạy \(n\) lượt và vòng lặp trong chạy \(i\) lượt ở lượt ngoài thứ \(i\), tổng số lần chạy của vòng trong là \(n(n+1)/2\), không phải \(n\cdot n\). Hai biểu thức vẫn cùng bậc \(\Theta(n^2)\), nhưng công thức chính xác giúp đếm đúng số thao tác.

## 3. Tổng bình phương

Tổng bình phương các số nguyên từ 1 đến \(n\) là:

\[
\boxed{\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}{6}}
\]

Khai triển theo lũy thừa của \(n\):

\[
\sum_{i=1}^{n}i^2
=\frac{2n^3+3n^2+n}{6}
=\Theta(n^3)
\]

### Suy ra bằng hiệu hai lập phương

Dùng hằng đẳng thức:

\[
(i+1)^3-i^3=3i^2+3i+1
\]

Cộng hai vế từ \(i=1\) đến \(n\). Vế trái triệt tiêu theo từng cặp:

\[
\sum_{i=1}^{n}\big((i+1)^3-i^3\big)
=(n+1)^3-1
\]

Vế phải là:

\[
3\sum_{i=1}^{n}i^2
+3\sum_{i=1}^{n}i+n
\]

Thay công thức tổng các số nguyên liên tiếp:

\[
(n+1)^3-1
=3\sum_{i=1}^{n}i^2
+\frac{3n(n+1)}{2}+n
\]

Chuyển vế và rút gọn:

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}{6}
\]

### Ví dụ tính giá trị

Với \(n=3\):

\[
1^2+2^2+3^2
=\frac{3\cdot4\cdot7}{6}=14
\]

Nếu số lần lặp bên trong tăng theo bình phương chỉ số vòng ngoài, tổng số lần lặp sẽ có bậc ba theo \(n\). Đây là khác biệt quan trọng giữa \(\sum i\) và \(\sum i^2\).

## 4. Tổng các lũy thừa cố định

Với một số nguyên \(p\geq0\) được cố định, xét:

\[
S_p(n)=\sum_{i=1}^{n}i^p
=1^p+2^p+\cdots+n^p
\]

Kết quả tiệm cận quan trọng là:

\[
\boxed{S_p(n)=\Theta(n^{p+1})}
\]

Điều này có nghĩa tồn tại các hằng số dương \(c_1,c_2\) và \(n_0\) sao cho với mọi \(n\geq n_0\):

\[
c_1n^{p+1}\leq S_p(n)\leq c_2n^{p+1}
\]

### Giải thích bằng chặn tích phân

Với \(p\geq0\), hàm \(x^p\) không giảm trên đoạn không âm. Vì vậy, diện tích dưới đồ thị cho ta các chặn:

\[
\int_{0}^{n}x^p\,dx
\leq\sum_{i=1}^{n}i^p
\leq\int_{1}^{n+1}x^p\,dx
\]

Tính tích phân:

\[
\frac{n^{p+1}}{p+1}
\leq S_p(n)
\leq
\frac{(n+1)^{p+1}-1}{p+1}
\]

Với \(p\) cố định, cả hai cận đều có bậc \(n^{p+1}\). Do đó \(S_p(n)=\Theta(n^{p+1})\).

### Công thức chính xác và công thức tiệm cận

Với \(p\) là số nguyên không âm cố định, tổng lũy thừa còn có thể viết thành một đa thức theo \(n\), có bậc \(p+1\). Đây là nội dung của công thức Faulhaber. Hệ số của số hạng bậc cao nhất luôn là \(1/(p+1)\):

\[
\sum_{i=1}^{n}i^p
=\frac{1}{p+1}n^{p+1}+O(n^p)
\]

Một vài trường hợp:

| \(p\) | Tổng chính xác | Bậc tiệm cận |
|---:|---|---|
| 0 | \(n\) | \(\Theta(n)\) |
| 1 | \(\dfrac{n(n+1)}{2}\) | \(\Theta(n^2)\) |
| 2 | \(\dfrac{n(n+1)(2n+1)}{6}\) | \(\Theta(n^3)\) |
| 3 | \(\dfrac{n^2(n+1)^2}{4}\) | \(\Theta(n^4)\) |

Khi phân tích độ phức tạp, thường chỉ cần bậc tiệm cận. Công thức chính xác hữu ích khi cần đếm số lần thực hiện cụ thể, kiểm tra một cài đặt hoặc so sánh số thao tác với quy mô vừa phải.

### Vì sao số mũ phải cố định?

Kết luận \(\Theta(n^{p+1})\) giả định \(p\) không đổi khi \(n\) tăng. Nếu \(p=p(n)\), ta không thể áp dụng kết luận này như thể \(p\) là hằng số. Chẳng hạn, tổng \(\sum_{i=1}^{n}i^n\) có hành vi tăng trưởng khác hẳn tổng với một số mũ cố định như 2 hoặc 3.

## 5. Tổng của đa thức theo chỉ số

Trong đếm phép toán, số bước ở lượt \(i\) thường là một biểu thức như \(3i^2+2i+5\). Có thể tách tổng:

\[
\begin{aligned}
\sum_{i=1}^{n}(3i^2+2i+5)
&=3\sum_{i=1}^{n}i^2
+2\sum_{i=1}^{n}i
+5\sum_{i=1}^{n}1\\
&=3\frac{n(n+1)(2n+1)}{6}
+2\frac{n(n+1)}{2}+5n
\end{aligned}
\]

Số hạng bậc cao nhất có bậc ba, nên tổng là \(\Theta(n^3)\). Các số hạng bậc hai, bậc nhất và hằng số không làm thay đổi bậc tăng trưởng cao nhất.

Nói chung, nếu \(f(i)\) là đa thức bậc \(d\) có hệ số bậc cao nhất dương, thì:

\[
f(i)=a_di^d+O(i^{d-1}),\quad a_d>0
\]

và:

\[
\sum_{i=1}^{n}f(i)=\Theta(n^{d+1})
\]

Lý do là tổng của số hạng bậc \(d\) có bậc \(d+1\), còn tổng các số hạng bậc thấp hơn có bậc nhỏ hơn. Khi đếm số phép toán, số hạng bậc cao nhất thường quyết định độ phức tạp tiệm cận.

## 6. Ứng dụng vào vòng lặp lồng nhau

Các tổng trên thường xuất hiện khi số lần lặp của vòng trong phụ thuộc vào chỉ số vòng ngoài.

### Vòng trong chạy từ 1 đến i

    count = 0
    for i = 1 to n:
        for j = 1 to i:
            count = count + 1

Với mỗi \(i\), vòng trong chạy \(i\) lần. Tổng số lần thực hiện câu lệnh tăng biến đếm là:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
=\Theta(n^2)
\]

### Vòng trong chạy từ 1 đến i²

    count = 0
    for i = 1 to n:
        for j = 1 to i*i:
            count = count + 1

Ở lượt ngoài thứ \(i\), vòng trong chạy \(i^2\) lần. Vì vậy:

\[
T(n)=\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}{6}
=\Theta(n^3)
\]

### Ba tầng vòng lặp phụ thuộc lẫn nhau

    count = 0
    for i = 1 to n:
        for j = 1 to i:
            for k = 1 to j:
                count = count + 1

Với mỗi cặp \((i,j)\), vòng trong cùng chạy \(j\) lần. Do đó:

\[
\begin{aligned}
T(n)
&=\sum_{i=1}^{n}\sum_{j=1}^{i}j\\
&=\sum_{i=1}^{n}\frac{i(i+1)}{2}\\
&=\frac{1}{2}\left(
\sum_{i=1}^{n}i^2+\sum_{i=1}^{n}i
\right)\\
&=\Theta(n^3)
\end{aligned}
\]

Có ba tầng vòng lặp, nhưng không phải cứ ba tầng là tự động có \(n^3\) lần lặp. Ở ví dụ này, kết quả vẫn là \(\Theta(n^3)\), nhưng cần tính tổng để chứng minh. Với giới hạn vòng lặp khác, bậc có thể thay đổi.

### Vòng lặp có số bước là đa thức

Nếu ở lượt \(i\), một vòng trong chạy \(a i^p+b i^{p-1}+\cdots+c\) lần, với \(a>0\) và \(p\) cố định, tổng số lần chạy qua \(n\) lượt có bậc:

\[
\sum_{i=1}^{n}
\left(ai^p+bi^{p-1}+\cdots+c\right)
=\Theta(n^{p+1})
\]

Đây là cách nhanh để nhận ra bậc độ phức tạp khi giới hạn vòng lặp là một đa thức theo chỉ số.

## 7. Tổng từ 0 hoặc từ một cận khác

Trong chương trình, vòng lặp thường bắt đầu từ 0. Các công thức tương ứng là:

\[
\sum_{i=0}^{n-1}i
=\frac{n(n-1)}{2}
\]

\[
\sum_{i=0}^{n-1}i^2
=\frac{(n-1)n(2n-1)}{6}
\]

Với số nguyên cố định \(p\geq1\):

\[
\sum_{i=0}^{n-1}i^p=\Theta(n^{p+1})
\]

Riêng \(p=0\), tổng có \(n\) số hạng bằng 1:

\[
\sum_{i=0}^{n-1}1=n=\Theta(n)
\]

Nếu chỉ số chạy từ \(a\) đến \(n\), trong đó \(a\) là số nguyên dương cố định, ta có thể viết:

\[
\sum_{i=a}^{n}i^p
=\sum_{i=1}^{n}i^p-\sum_{i=1}^{a-1}i^p
\]

Phần bị trừ là hằng số theo \(n\), nên không làm thay đổi bậc tiệm cận. Tương tự, thay \(i\) bằng \(i+c\) với \(c\) cố định chỉ làm thay đổi các số hạng bậc thấp hơn.

Tuy nhiên, nếu cận bắt đầu hoặc kết thúc cũng phụ thuộc vào \(n\), cần xem xét lại tổng. Ví dụ \(\sum_{i=\lceil n/2\rceil}^{n}i\) vẫn có bậc \(\Theta(n^2)\), nhưng chỉ có khoảng một nửa số hạng. Nếu khoảng chạy có số lượng phần tử khác, bậc có thể khác.

## 8. Phân biệt lũy thừa của chỉ số và cấp số nhân

Hai dạng tổng dễ nhầm là:

\[
\sum_{i=1}^{n}i^p
\qquad\text{và}\qquad
\sum_{i=0}^{n-1}a^i
\]

Ở tổng thứ nhất, \(p\) là số mũ cố định của chỉ số \(i\). Tổng tăng theo đa thức:

\[
\sum_{i=1}^{n}i^p=\Theta(n^{p+1})
\]

Ở tổng thứ hai, \(a\) là cơ số cố định. Nếu \(a>1\), đây là cấp số nhân:

\[
\sum_{i=0}^{n-1}a^i
=\frac{a^n-1}{a-1}
=\Theta(a^n)
\]

Ví dụ:

- \(\sum i^2=\Theta(n^3)\), tăng theo đa thức.
- \(\sum 2^i=\Theta(2^n)\), tăng theo hàm mũ.

Không được nhầm \(i^2\) với \(2^i\). Trong biểu thức thứ nhất, chỉ số là cơ số và số mũ cố định; trong biểu thức thứ hai, cơ số cố định còn số mũ tăng theo chỉ số.

## 9. Cách dùng công thức để phân tích thuật toán

Khi gặp một tổng trong phân tích thuật toán, có thể thực hiện theo trình tự:

1. **Xác định số lần lặp ở lượt thứ \(i\):** viết rõ số lần thực hiện phần thân vòng lặp.
2. **Lập tổng:** dùng chỉ số và cận chạy đúng như chương trình.
3. **Nhận dạng số hạng:** đó là hằng số, \(i\), \(i^2\), \(i^p\), đa thức hay cấp số nhân?
4. **Chọn công thức:** dùng công thức chính xác nếu cần đếm cụ thể, hoặc chặn tiệm cận nếu chỉ cần bậc tăng trưởng.
5. **Rút gọn:** giữ số hạng bậc cao nhất và bỏ các hệ số hằng khi dùng ký pháp tiệm cận.
6. **Kiểm tra các thao tác khác:** cộng thêm chi phí khởi tạo, kiểm tra điều kiện, cập nhật chỉ số và phần việc ngoài vòng lặp nếu chúng không bị chi phối.

Ví dụ, xét:

    total = 0
    for i = 1 to n:
        for j = 1 to i:
            total = total + a[j]

Nếu truy cập mảng, cộng và cập nhật đều có chi phí hằng số trong mô hình đã chọn, phần thân được thực hiện:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}
\]

Việc khởi tạo và kiểm tra điều kiện vòng lặp thêm một lượng thao tác cùng bậc hoặc thấp hơn. Vì vậy, thời gian tổng thể là \(\Theta(n^2)\). Nếu mỗi phần tử \(a[j]\) là một số nguyên có độ dài biến đổi, cần tính thêm chi phí số học theo số bit của toán hạng.

## 10. Những lỗi thường gặp

**Nhân số lần lặp lớn nhất với số lượt ngoài mà không xét giới hạn thay đổi.** Nếu vòng trong chạy \(i\) lần, cận \(n\cdot n\) có thể cho đúng bậc nhưng không phải số lần chính xác. Hãy lập tổng \(\sum i\).

**Nhầm tổng bình phương với bình phương của tổng.** Nói chung:

\[
\sum_{i=1}^{n}i^2\ne
\left(\sum_{i=1}^{n}i\right)^2
\]

Vế trái có bậc \(\Theta(n^3)\), còn vế phải có bậc \(\Theta(n^4)\).

**Bỏ sót cận chỉ số.** Tổng từ 0 đến \(n-1\) khác công thức chính xác với tổng từ 1 đến \(n\). Cần ghi rõ số hạng đầu và cuối.

**Giữ số hạng bậc thấp mà bỏ số hạng bậc cao.** Với \(n^3+4n^2+7n\), bậc tăng trưởng là \(\Theta(n^3)\), không phải \(\Theta(n^2)\).

**Áp dụng công thức lũy thừa cố định khi số mũ thay đổi.** Kết luận \(\Theta(n^{p+1})\) yêu cầu \(p\) cố định.

**Nhầm tổng đa thức với tổng cấp số nhân.** \(\sum i^p\) tăng đa thức; \(\sum a^i\) với \(a>1\) tăng theo hàm mũ.

## 11. Bài tập tự kiểm tra

**Bài 1.** Tính chính xác số lần câu lệnh trong vòng lặp sau được thực hiện:

    for i = 1 to n:
        for j = 1 to 2*i:
            work()

Lời giải:

\[
T(n)=\sum_{i=1}^{n}2i
=2\cdot\frac{n(n+1)}{2}
=n(n+1)=\Theta(n^2)
\]

**Bài 2.** Xác định bậc tăng trưởng của:

\[
T(n)=\sum_{i=1}^{n}(4i^3+2i^2+9)
\]

Số hạng bậc cao nhất là \(4i^3\), nên tổng có bậc:

\[
T(n)=\Theta(n^4)
\]

**Bài 3.** So sánh hai tổng:

\[
A(n)=\sum_{i=1}^{n}i^2,\qquad
B(n)=\sum_{i=1}^{n}2^i
\]

Ta có \(A(n)=\Theta(n^3)\) và \(B(n)=\Theta(2^n)\). Tổng cấp số nhân tăng nhanh hơn tổng lũy thừa cố định khi \(n\) đủ lớn.

## 12. Kết luận sử dụng trong phân tích độ phức tạp

Ba công thức cần nhớ nhất là:

\[
\sum_{i=1}^{n}1=n
\]

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}
=\Theta(n^2)
\]

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}{6}
=\Theta(n^3)
\]

Mở rộng cho mọi số nguyên \(p\geq0\) cố định:

\[
\sum_{i=1}^{n}i^p=\Theta(n^{p+1})
\]

Khi phân tích vòng lặp, hãy chuyển số lần thực hiện ở từng lượt thành tổng trước, rồi mới áp dụng công thức. Cách làm này giúp xác định đúng bậc tăng trưởng, giải thích được vì sao vòng lặp lồng nhau có chi phí như vậy và tránh nhầm lẫn giữa các tổng có hình thức gần giống nhau.
