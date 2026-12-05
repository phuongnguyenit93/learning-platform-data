# Công cụ toán

## Tổng của i, i² và các lũy thừa cố định

Khi phân tích thời gian chạy, nhiều vòng lặp lồng nhau không thực hiện cùng một số thao tác ở mỗi lượt. Chẳng hạn, vòng lặp trong có thể chạy i lần ở lượt thứ i của vòng ngoài. Khi đó, tổng số thao tác không được tính bằng cách nhân đơn giản số lượt của hai vòng; ta phải cộng số lượt của vòng trong qua mọi giá trị của i.

Các tổng:

\[
1+2+\cdots+n,\qquad
1^2+2^2+\cdots+n^2,\qquad
1^3+2^3+\cdots+n^3
\]

xuất hiện thường xuyên trong phân tích thuật toán. Chúng cho phép chuyển một biểu thức đếm theo từng lượt thành công thức chính xác và sau đó xác định bậc tăng trưởng bằng ký pháp tiệm cận.

Bài học thuộc chương **Công cụ toán** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Sau bài học, người học có thể:

- Tính tổng các số nguyên liên tiếp và tổng bình phương, lập phương.
- Điều chỉnh công thức khi chỉ số bắt đầu từ 0 hoặc từ một cận bất kỳ.
- Dùng tổng lũy thừa để đếm chính xác số lần thực hiện thân vòng lặp.
- Chứng minh công thức tổng bằng quy nạp hoặc phép biến đổi tổng.
- Suy ra bậc tiệm cận của tổng i mũ p khi p là số nguyên không âm cố định.
- Nhận diện và sửa các lỗi đếm thường gặp trong vòng lặp lồng nhau.

## 1. Vì sao cần công thức tổng?

Xét chương trình:

    for i = 1 to n:
        for j = 1 to i:
            process(i, j)

Vòng ngoài chạy n lượt. Nhưng số lượt của vòng trong thay đổi theo i:

- Khi i = 1, vòng trong chạy 1 lần.
- Khi i = 2, vòng trong chạy 2 lần.
- Khi i = 3, vòng trong chạy 3 lần.
- ...
- Khi i = n, vòng trong chạy n lần.

Tổng số lần gọi process là:

\[
T(n)=1+2+\cdots+n
\]

Nếu chỉ nói vòng ngoài có n lượt và vòng trong tối đa n lượt, ta có thể kết luận cận trên O(n²), nhưng chưa có công thức chính xác. Công thức tổng cho biết:

\[
T(n)=\frac{n(n+1)}{2}
\]

Do đó:

\[
T(n)=\Theta(n^2)
\]

Việc viết tổng là bước nối giữa cấu trúc vòng lặp và hàm thời gian. Khi cận vòng lặp phụ thuộc vào chỉ số ngoài, tổng thường mô tả số thao tác chính xác hơn phép nhân.

## 2. Tổng các số nguyên liên tiếp

### 2.1. Công thức tổng từ 1 đến n

Với n là số nguyên không âm:

\[
\boxed{\sum_{i=1}^{n} i = \frac{n(n+1)}{2}}
\]

Khi n = 0, tổng rỗng được quy ước bằng 0 và công thức cũng cho kết quả 0.

Ví dụ, với n = 5:

\[
1+2+3+4+5=\frac{5\cdot6}{2}=15
\]

### 2.2. Vì sao công thức đúng?

Có thể ghép số đầu với số cuối:

\[
(1+n),\ (2+(n-1)),\ (3+(n-2)),\ldots
\]

Mỗi cặp có tổng n + 1. Nếu n chẵn, có n/2 cặp. Nếu n lẻ, có (n - 1)/2 cặp và một số ở giữa bằng (n + 1)/2. Trong cả hai trường hợp, tổng là:

\[
\frac{n(n+1)}{2}
\]

Một cách khác là viết tổng theo thứ tự xuôi và ngược:

\[
S=1+2+\cdots+(n-1)+n
\]

\[
S=n+(n-1)+\cdots+2+1
\]

Cộng hai dòng theo cột, mỗi cột có tổng n + 1 và có n cột:

\[
2S=n(n+1)
\]

Suy ra:

\[
S=\frac{n(n+1)}{2}
\]

### 2.3. Tổng từ 0 đến n - 1

Trong nhiều ngôn ngữ lập trình, chỉ số mảng bắt đầu từ 0. Khi đó:

\[
\boxed{\sum_{i=0}^{n-1} i = \frac{n(n-1)}{2}}
\]

Ví dụ:

\[
0+1+2+3+4=\frac{5\cdot4}{2}=10
\]

Hai công thức khác nhau vì hai dãy có số hạng khác nhau:

| Phạm vi | Dãy số | Tổng |
|---|---|---|
| \(1 \le i \le n\) | 1, 2, ..., n | \(n(n+1)/2\) |
| \(0 \le i < n\) | 0, 1, ..., n - 1 | \(n(n-1)/2\) |

Cả hai tổng đều thuộc \(\Theta(n^2)\), nhưng không được thay thế cho nhau khi cần đếm chính xác.

### 2.4. Tổng trên một đoạn bất kỳ

Với hai số nguyên \(1 \le L \le R\):

\[
\boxed{
\sum_{i=L}^{R} i
=
\frac{R(R+1)}{2}
-
\frac{(L-1)L}{2}
}
\]

Ta lấy tổng từ 1 đến R rồi bỏ phần từ 1 đến L - 1.

Ví dụ:

\[
4+5+6+7+8
=
\frac{8\cdot9}{2}-\frac{3\cdot4}{2}
=36-6=30
\]

Nếu L > R, đoạn không có phần tử và tổng được quy ước bằng 0.

## 3. Tổng bình phương

### 3.1. Công thức tổng từ 1 đến n

Với n là số nguyên không âm:

\[
\boxed{
\sum_{i=1}^{n} i^2
=
\frac{n(n+1)(2n+1)}{6}
}
\]

Ví dụ với n = 4:

\[
1^2+2^2+3^2+4^2
=1+4+9+16=30
\]

Công thức cho kết quả:

\[
\frac{4\cdot5\cdot9}{6}=30
\]

### 3.2. Chứng minh bằng hiệu hai lập phương

Ta dùng đẳng thức:

\[
(i+1)^3-i^3=3i^2+3i+1
\]

Cộng hai vế từ i = 0 đến n - 1:

\[
\sum_{i=0}^{n-1}\left((i+1)^3-i^3\right)
=
3\sum_{i=0}^{n-1}i^2
+
3\sum_{i=0}^{n-1}i
+
n
\]

Vế trái rút gọn dạng dây chuyền:

\[
n^3-0^3=n^3
\]

Đặt:

\[
S_2=\sum_{i=0}^{n-1}i^2
\]

và dùng công thức tổng số nguyên liên tiếp:

\[
\sum_{i=0}^{n-1}i=\frac{n(n-1)}{2}
\]

Ta có:

\[
n^3=3S_2+\frac{3n(n-1)}{2}+n
\]

Suy ra:

\[
\begin{aligned}
3S_2
&=n^3-\frac{3n(n-1)}{2}-n\\
&=\frac{n(n-1)(2n-1)}{2}
\end{aligned}
\]

Do đó:

\[
\sum_{i=0}^{n-1}i^2
=
\frac{n(n-1)(2n-1)}{6}
\]

Đổi phạm vi chỉ số sang 1 đến n, ta được công thức:

\[
\sum_{i=1}^{n}i^2
=
\frac{n(n+1)(2n+1)}{6}
\]

### 3.3. Tổng bình phương từ 0 đến n - 1

Công thức thường dùng trong vòng lặp có chỉ số bắt đầu từ 0 là:

\[
\boxed{
\sum_{i=0}^{n-1}i^2
=
\frac{n(n-1)(2n-1)}{6}
}
\]

Ví dụ với n = 5:

\[
0^2+1^2+2^2+3^2+4^2
=0+1+4+9+16=30
\]

Công thức cho kết quả:

\[
\frac{5\cdot4\cdot9}{6}=30
\]

### 3.4. Tổng bình phương trên đoạn

Với \(1 \le L \le R\):

\[
\boxed{
\sum_{i=L}^{R}i^2
=
\frac{R(R+1)(2R+1)}{6}
-
\frac{(L-1)L(2L-1)}{6}
}
\]

Ví dụ:

\[
4^2+5^2+6^2
=
\frac{6\cdot7\cdot13}{6}
-
\frac{3\cdot4\cdot5}{6}
=91-10=81
\]

Cách làm này áp dụng chung cho các tổng có công thức tổng tiền tố: tính tổng đến R rồi trừ tổng đến L - 1.

## 4. Tổng lập phương

Với n là số nguyên không âm:

\[
\boxed{
\sum_{i=1}^{n}i^3
=
\left(\frac{n(n+1)}{2}\right)^2
}
\]

Tổng các lập phương bằng bình phương của tổng các số nguyên liên tiếp.

Ví dụ với n = 4:

\[
1^3+2^3+3^3+4^3
=1+8+27+64=100
\]

Trong khi:

\[
\left(\frac{4\cdot5}{2}\right)^2=10^2=100
\]

Với chỉ số từ 0 đến n - 1:

\[
\boxed{
\sum_{i=0}^{n-1}i^3
=
\left(\frac{n(n-1)}{2}\right)^2
}
\]

Có thể kiểm tra với n = 5:

\[
0^3+1^3+2^3+3^3+4^3
=0+1+8+27+64=100
\]

và:

\[
\left(\frac{5\cdot4}{2}\right)^2=10^2=100
\]

Công thức lập phương hữu ích khi vòng lặp trong có số lượt tỷ lệ với i² và ta cần cộng chi phí đó qua i.

## 5. Bảng công thức tổng thường dùng

Bảng dưới đây tóm tắt các công thức từ 1 đến n. Tổng rỗng khi n = 0 được hiểu bằng 0.

| Tổng | Công thức chính xác | Bậc tiệm cận |
|---|---|---|
| \(\sum_{i=1}^{n}1\) | \(n\) | \(\Theta(n)\) |
| \(\sum_{i=1}^{n}i\) | \(n(n+1)/2\) | \(\Theta(n^2)\) |
| \(\sum_{i=1}^{n}i^2\) | \(n(n+1)(2n+1)/6\) | \(\Theta(n^3)\) |
| \(\sum_{i=1}^{n}i^3\) | \([n(n+1)/2]^2\) | \(\Theta(n^4)\) |
| \(\sum_{i=1}^{n}i^4\) | \(n(n+1)(2n+1)(3n^2+3n-1)/30\) | \(\Theta(n^5)\) |

Từ bảng có thể nhận ra quy luật: tổng lũy thừa bậc p có bậc tăng trưởng p + 1 khi p cố định.

Cần phân biệt số hạng và số lượt cộng. Ví dụ, tổng từ i = 1 đến n có đúng n số hạng. Tổng từ i = 0 đến n - 1 cũng có n số hạng, dù số đầu tiên là 0.

## 6. Tổng lũy thừa bậc p cố định

### 6.1. Quy luật tổng quát

Xét:

\[
S_p(n)=\sum_{i=1}^{n}i^p
\]

trong đó p là số nguyên không âm và **được giữ cố định khi n tăng**.

Khi đó:

\[
\boxed{
S_p(n)=\Theta(n^{p+1})
}
\]

Một dạng chính xác hơn về số hạng dẫn đầu là:

\[
\boxed{
S_p(n)=\frac{n^{p+1}}{p+1}+O(n^p)
}
\]

Công thức tổng đầy đủ của lũy thừa bậc p là một đa thức theo n có bậc p + 1. Hệ số của số hạng bậc cao nhất là \(1/(p+1)\). Các hệ số thấp hơn phụ thuộc p.

Ví dụ:

- p = 0: tổng n số 1 là n.
- p = 1: tổng là một đa thức bậc 2.
- p = 2: tổng là một đa thức bậc 3.
- p = 3: tổng là một đa thức bậc 4.

### 6.2. Hiểu bậc tăng trưởng bằng cận tích phân

Với p là số nguyên không âm cố định, hàm \(f(x)=x^p\) không giảm trên miền x không âm. Vì vậy, có thể chặn tổng bằng các tích phân:

\[
\int_0^n x^p\,dx
\le
\sum_{i=1}^{n}i^p
\le
\int_1^{n+1}x^p\,dx
\]

Tính tích phân:

\[
\int x^p\,dx=\frac{x^{p+1}}{p+1}
\]

Suy ra:

\[
\frac{n^{p+1}}{p+1}
\le
S_p(n)
\le
\frac{(n+1)^{p+1}-1}{p+1}
\]

Cả cận dưới và cận trên đều có bậc \(n^{p+1}\). Theo định nghĩa ký pháp Theta:

\[
S_p(n)=\Theta(n^{p+1})
\]

Cách chứng minh này đặc biệt hữu ích khi không cần nhớ công thức chính xác của tổng từng lũy thừa.

### 6.3. Vì sao p phải cố định?

Kết luận \(\Theta(n^{p+1})\) giả định p là hằng số độc lập với n. Nếu số mũ p cũng thay đổi theo n, ta không thể dùng kết luận này một cách máy móc.

Ví dụ, tổng:

\[
\sum_{i=1}^{n}i^n
\]

khác về bản chất với tổng \(\sum_{i=1}^{n}i^2\). Trong trường hợp thứ nhất, số mũ tăng cùng n; công thức bậc cố định không mô tả tốc độ tăng của nó.

Khi phân tích, hãy ghi rõ p là một hằng số, chẳng hạn p = 2 hoặc p = 5, hay p là một tham số thay đổi theo kích thước đầu vào.

### 6.4. Tổng của đa thức

Giả sử chi phí ở lượt i là một đa thức:

\[
c(i)=a_p i^p+a_{p-1}i^{p-1}+\cdots+a_1i+a_0
\]

với các hệ số cố định. Tổng chi phí là:

\[
T(n)=\sum_{i=1}^{n}c(i)
\]

Ta có thể tách tổng:

\[
T(n)
=
a_p\sum_{i=1}^{n}i^p
+
a_{p-1}\sum_{i=1}^{n}i^{p-1}
+\cdots+
a_0n
\]

Nếu \(a_p\ne0\) và tổng chi phí không âm theo miền xét, số hạng bậc cao nhất chi phối:

\[
T(n)=\Theta(n^{p+1})
\]

Ví dụ:

\[
c(i)=3i^2+2i+5
\]

thì:

\[
\begin{aligned}
T(n)
&=\sum_{i=1}^{n}(3i^2+2i+5)\\
&=3\sum_{i=1}^{n}i^2
+2\sum_{i=1}^{n}i+5n\\
&=\Theta(n^3)
\end{aligned}
\]

## 7. Chứng minh tổng lũy thừa bằng phép biến đổi dây chuyền

Một kỹ thuật tổng quát để suy ra công thức tổng lũy thừa là dùng hiệu hai lũy thừa liên tiếp:

\[
(i+1)^{p+1}-i^{p+1}
\]

Theo khai triển nhị thức Newton:

\[
(i+1)^{p+1}-i^{p+1}
=
(p+1)i^p
+
\binom{p+1}{2}i^{p-1}
+\cdots+1
\]

Cộng từ i = 0 đến n - 1, các lũy thừa liên tiếp ở vế trái triệt tiêu theo dây chuyền:

\[
\sum_{i=0}^{n-1}
\left((i+1)^{p+1}-i^{p+1}\right)
=n^{p+1}
\]

Vế phải trở thành một tổ hợp của các tổng:

\[
\sum_{i=0}^{n-1}i^p,\quad
\sum_{i=0}^{n-1}i^{p-1},\quad \ldots
\]

Do các tổng bậc thấp hơn có thể được tính trước, ta giải ra tổng bậc p. Bắt đầu từ tổng hằng số và lần lượt tăng p, phương pháp này cho thấy tổng lũy thừa là một đa thức bậc p + 1.

Ví dụ p = 2:

\[
(i+1)^3-i^3=3i^2+3i+1
\]

Cộng các đẳng thức rồi dùng tổng bậc 1 để suy ra tổng bậc 2, như đã thực hiện ở phần 3.

Kỹ thuật dây chuyền còn được gọi là tổng rút gọn (telescoping sum). Nó hữu ích trong chứng minh công thức tổng, phân tích truy hồi và nhiều bài toán toán học rời rạc.

## 8. Áp dụng vào vòng lặp lồng nhau

### 8.1. Vòng trong chạy i lần

    for i = 1 to n:
        for j = 1 to i:
            work()

Tổng số lần gọi work:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
\]

Do đó:

\[
T(n)=\Theta(n^2)
\]

### 8.2. Vòng trong chạy i bình phương lần

    for i = 1 to n:
        for j = 1 to i * i:
            work()

Ở lượt i, vòng trong chạy i² lần. Tổng:

\[
T(n)=\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}{6}
\]

Vì vậy:

\[
T(n)=\Theta(n^3)
\]

### 8.3. Vòng trong chạy i mũ p lần

    for i = 1 to n:
        for j = 1 to i^p:
            work()

Với p là số nguyên dương cố định:

\[
T(n)=\sum_{i=1}^{n}i^p
=\Theta(n^{p+1})
\]

Nếu p = 3, thời gian là \(\Theta(n^4)\). Nếu p = 4, thời gian là \(\Theta(n^5)\).

### 8.4. Ba vòng lặp có cận phụ thuộc nhau

Xét:

    for i = 1 to n:
        for j = 1 to i:
            for k = 1 to j:
                work()

Với mỗi i, vòng j chạy từ 1 đến i. Với mỗi j, vòng k chạy j lần. Tổng số lần gọi work là:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}j
\]

Dùng công thức tổng bậc 1 cho tổng bên trong:

\[
\begin{aligned}
T(n)
&=\sum_{i=1}^{n}\frac{i(i+1)}{2}\\
&=\frac{1}{2}\left(
\sum_{i=1}^{n}i^2+\sum_{i=1}^{n}i
\right)
\end{aligned}
\]

Thay công thức:

\[
T(n)
=
\frac{1}{2}
\left(
\frac{n(n+1)(2n+1)}{6}
+
\frac{n(n+1)}{2}
\right)
\]

Rút gọn:

\[
\boxed{T(n)=\frac{n(n+1)(n+2)}{6}}
\]

Do đó:

\[
T(n)=\Theta(n^3)
\]

Ví dụ này cho thấy tổng lồng nhau có thể được giải từ trong ra ngoài: tính tổng theo k trước, sau đó tính tổng theo j, cuối cùng là tổng theo i.

## 9. Thay đổi cận và dịch chỉ số

Công thức tổng thường được ghi từ 1 đến n, nhưng mã nguồn có thể dùng cận khác. Có thể xử lý bằng cách dịch chỉ số hoặc dùng tổng tiền tố.

Định nghĩa:

\[
F_p(n)=\sum_{i=1}^{n}i^p
\]

với p là số nguyên không âm và \(F_p(0)=0\). Khi đó, với \(1\le L\le R\):

\[
\boxed{
\sum_{i=L}^{R}i^p
=
F_p(R)-F_p(L-1)
}
\]

Ví dụ, tổng bình phương từ 5 đến 10 là:

\[
F_2(10)-F_2(4)
\]

\[
=
\frac{10\cdot11\cdot21}{6}
-
\frac{4\cdot5\cdot9}{6}
=385-30=355
\]

Nếu vòng lặp dùng chỉ số từ 0 đến n - 1, ta có thể đổi biến j = i + 1 để đưa tổng về dạng 1 đến n, hoặc dùng công thức đã nêu cho phạm vi 0 đến n - 1.

### 9.1. Đoạn nửa mở

Một đoạn nửa mở [L, R) bao gồm L nhưng không bao gồm R. Với 1 <= L <= R, nếu mỗi chỉ số được cộng một lần:

\[
\sum_{i=L}^{R-1}i
=
F_1(R-1)-F_1(L-1)
\]

Nếu L = R, đoạn rỗng và tổng bằng 0.

Nếu L = 0, có thể dùng trực tiếp công thức từ 0 đến R - 1: tổng các chỉ số là R(R - 1)/2.

Đoạn nửa mở thường được dùng trong xử lý mảng vì độ dài đoạn là R - L. Khi chuyển sang công thức tổng, cần nhớ cận R không được tính.

### 9.2. Cận bước nhảy

Nếu vòng lặp chỉ lấy các chỉ số cách nhau một bước d:

    for i = L; i <= R; i += d:
        work(i)

các chỉ số là:

\[
L,\ L+d,\ L+2d,\ldots
\]

Đây không còn là tổng của mọi số nguyên liên tiếp. Nếu chi phí ở lượt k là (L + kd) mũ p, cần cộng:

\[
\sum_{k=0}^{m-1}(L+kd)^p
\]

Có thể khai triển theo nhị thức Newton thành tổng của các lũy thừa k từ 0 đến m - 1. Với L không âm và cố định, d và p cố định, bậc tăng trưởng theo m vẫn là \(\Theta(m^{p+1})\) khi p dương.

Không được thay một dãy lấy mẫu theo bước nhảy bằng tổng đầy đủ từ L đến R nếu cần số lượt chính xác.

## 10. Từ công thức chính xác đến ký pháp tiệm cận

Ký pháp tiệm cận mô tả tốc độ tăng khi n lớn, nên các hạng bậc thấp và hệ số hằng số có thể được bỏ qua khi kết luận bậc.

Ví dụ:

\[
\frac{n(n+1)}{2}
=
\frac{n^2+n}{2}
\]

Số hạng bậc cao nhất là n²/2, nên:

\[
\frac{n(n+1)}{2}=\Theta(n^2)
\]

Tương tự:

\[
\frac{n(n+1)(2n+1)}{6}
=
\frac{2n^3+3n^2+n}{6}
\]

Số hạng bậc cao nhất là n³/3, do đó:

\[
\sum_{i=1}^{n}i^2=\Theta(n^3)
\]

Với tổng lũy thừa bậc p cố định:

\[
\sum_{i=1}^{n}i^p=\Theta(n^{p+1})
\]

### 10.1. Có thể bỏ qua sai khác cận khi nào?

Hai tổng:

\[
\sum_{i=1}^{n}i^2
\quad\text{và}\quad
\sum_{i=0}^{n-1}i^2
\]

có công thức chính xác khác nhau, nhưng đều là \(\Theta(n^3)\). Vì vậy, nếu chỉ cần bậc tiệm cận, sai khác một số hạng ở đầu hoặc cuối thường không làm đổi kết luận.

Tuy nhiên, không được bỏ qua cận khi:

- Cần đếm chính xác số lần chạy thân.
- Cần chứng minh không truy cập ngoài phạm vi mảng.
- Đầu vào nhỏ hoặc trường hợp biên quan trọng.
- Phải so sánh số phép toán thực tế giữa hai cách cài đặt.
- Cận thay đổi theo tham số khác chứ không chỉ lệch một hằng số.

Hãy tính chính xác trước, rồi rút gọn tiệm cận sau.

## 11. Những lỗi thường gặp

1. **Nhân số lượt của vòng ngoài với cận lớn nhất của vòng trong rồi coi đó là số chính xác.** Nếu cận trong phụ thuộc i, cần lập tổng.
2. **Nhầm tổng từ 0 đến n - 1 với tổng từ 1 đến n.** Số lượt có thể bằng nhau nhưng giá trị các số hạng khác nhau.
3. **Quên số hạng đầu hoặc cuối.** Đoạn đóng [L, R] có R - L + 1 phần tử; đoạn nửa mở [L, R) có R - L phần tử.
4. **Nhầm tổng bình phương với bình phương tổng.** Tổng các i² khác bình phương của tổng các i.
5. **Cho rằng tổng i mũ p có bậc p.** Có n số hạng, mỗi số có độ lớn tối đa cỡ n mũ p, nên tổng có bậc p + 1.
6. **Dùng công thức lũy thừa cố định khi p thay đổi theo n.** Kết luận \(\Theta(n^{p+1})\) yêu cầu p cố định.
7. **Chỉ giữ số hạng lớn nhất trước khi xử lý đúng tổng.** Phải lập tổng đúng rồi mới xác định bậc.
8. **Bỏ qua chi phí thân vòng lặp.** Nếu thân có chi phí c(i), phải cộng tổng c(i), không chỉ đếm số lượt.

Một mẹo kiểm tra nhanh là thay n bằng một số nhỏ như 3 hoặc 4, liệt kê từng số hạng rồi so sánh với công thức. Cách này phát hiện nhiều lỗi lệch một đơn vị.

## 12. Bài tập tự kiểm tra

### Bài 1: Tổng số nguyên liên tiếp

Tính số lần thực hiện thân vòng lặp:

    for i = 1 to 20:
        work()

**Đáp án:**

Có 20 lượt, tương đương:

\[
\sum_{i=1}^{20}1=20
\]

### Bài 2: Tổng từ 0 đến n - 1

Vòng lặp sau thực hiện thân bao nhiêu lần nếu n = 8?

    for i = 0 to n - 1:
        for j = 0 to i:
            work()

**Đáp án:**

Vòng trong chạy i + 1 lần. Tổng số lượt:

\[
\sum_{i=0}^{7}(i+1)
=
1+2+\cdots+8
=
\frac{8\cdot9}{2}=36
\]

### Bài 3: Tổng bình phương

Tính:

\[
1^2+2^2+\cdots+10^2
\]

**Đáp án:**

\[
\frac{10\cdot11\cdot21}{6}=385
\]

### Bài 4: Bậc tiệm cận của vòng lặp

    for i = 1 to n:
        for j = 1 to i * i:
            work()

**Đáp án:**

Tổng số lượt của thân trong:

\[
T(n)=\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}{6}
\]

Do đó:

\[
T(n)=\Theta(n^3)
\]

### Bài 5: Tổng lũy thừa bậc cố định

Một vòng lặp ngoài chạy i từ 1 đến n. Ở mỗi lượt, vòng trong chạy i⁴ lần. Bậc thời gian là bao nhiêu nếu thân trong có chi phí hằng số?

**Đáp án:**

\[
T(n)=\sum_{i=1}^{n}i^4
\]

Với số mũ 4 cố định:

\[
T(n)=\Theta(n^{4+1})=\Theta(n^5)
\]

### Bài 6: Đếm ba vòng lặp

    for i = 1 to n:
        for j = 1 to i:
            for k = 1 to j:
                work()

Tính công thức chính xác và bậc tiệm cận.

**Đáp án:**

\[
\begin{aligned}
T(n)
&=\sum_{i=1}^{n}\sum_{j=1}^{i}j\\
&=\sum_{i=1}^{n}\frac{i(i+1)}{2}\\
&=\frac{1}{2}
\left(
\frac{n(n+1)(2n+1)}{6}
+
\frac{n(n+1)}{2}
\right)\\
&=\frac{n(n+1)(n+2)}{6}
\end{aligned}
\]

Vì vậy:

\[
T(n)=\Theta(n^3)
\]

## 13. Quy trình dùng tổng lũy thừa khi phân tích thuật toán

Khi gặp vòng lặp có cận phụ thuộc chỉ số, hãy làm theo các bước:

1. Xác định chính xác giá trị của chỉ số ở mỗi lượt và điều kiện dừng.
2. Đếm số lần thân vòng lặp trong chạy ở lượt thứ i.
3. Viết tổng theo chỉ số vòng ngoài, chú ý cận đóng và cận mở.
4. Nếu thân có nhiều thao tác, biểu diễn chi phí mỗi lượt thành hàm c(i).
5. Chọn công thức tổng phù hợp: tổng hằng số, tổng i, tổng i², tổng i³ hoặc tổng i mũ p.
6. Nếu cận không bắt đầu từ 1, dùng tổng tiền tố và phép trừ hoặc dịch chỉ số.
7. Tính công thức chính xác nếu cần, sau đó lấy số hạng bậc cao nhất để suy ra Theta.
8. Kiểm tra kết quả bằng cách liệt kê vài giá trị nhỏ của n.

Các công thức tổng là công cụ cơ bản để biến số lần lặp thay đổi theo chỉ số thành hàm thời gian. Đặc biệt, với p cố định, tổng các lũy thừa bậc p có tốc độ tăng \(\Theta(n^{p+1})\). Nhận diện đúng dạng tổng giúp phân tích vòng lặp lồng nhau rõ ràng, chính xác và nhất quán với mô hình chi phí của thuật toán.

