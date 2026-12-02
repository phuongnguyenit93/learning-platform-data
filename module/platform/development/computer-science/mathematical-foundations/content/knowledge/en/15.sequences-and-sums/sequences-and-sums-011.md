# Bất đẳng thức cơ bản và đánh giá cận của tổng

Không phải tổng nào cũng cần được tính chính xác. Khi phân tích thuật toán, ta thường chỉ cần biết tổng không vượt quá một mức tài nguyên hoặc tăng theo bậc nào. Một cận tốt có thể được suy ra từ tính chất của số hạng, cách chia miền chỉ số hoặc một bất đẳng thức tổng quát.

Bài học xây dựng những công cụ đó và nhấn mạnh hai yêu cầu: giữ đúng điều kiện về dấu, và phân biệt một cận đúng với một cận đủ chặt để trả lời câu hỏi đang xét.

## 1. Phạm vi và ký hiệu

Xét các tổng hữu hạn của số thực:

\[
S=\sum_{i=1}^{n}a_i,
\qquad n\ge0.
\]

Tổng rỗng bằng 0. Khi dùng trung bình hoặc chia cho \(n\), ta yêu cầu \(n\ge1\).

Một **cận dưới** \(L\) và **cận trên** \(U\) của tổng thỏa:

\[
L\le S\le U.
\]

Không phải mọi cận đều có cùng mức hữu ích. Nếu biết \(S\le n^3\), điều đó không tự cho biết \(S\) có thật sự tăng theo bậc \(n^3\) hay chỉ là một hằng số nằm dưới cận đó.

Các giả thiết như \(a_i\ge0\), \(x_i>0\), hoặc một số mũ được giữ cố định sẽ được nêu tại nơi sử dụng.

## 2. Các quy tắc bất đẳng thức cần giữ đúng

### 2.1. Cộng hai vế

Nếu \(a\le b\), thì với mọi \(c\in\mathbb R\):

\[
a+c\le b+c.
\]

Nếu \(a\le b\) và \(c\le d\), thì:

\[
a+c\le b+d.
\]

### 2.2. Nhân với một số

- Nếu \(c\ge0\), từ \(a\le b\) suy ra \(ca\le cb\).
- Nếu \(c<0\), chiều bất đẳng thức đảo lại: \(ca\ge cb\).

Đặc biệt, từ \(0\le a\le A\) và \(0\le b\le B\), có thể suy ra \(ab\le AB\). Nếu bỏ điều kiện không âm, cách nhân các cận như vậy có thể sai.

### 2.3. Lấy nghịch đảo của số dương

Nếu:

\[
0<a\le b,
\]

thì:

\[
\boxed{\frac1a\ge\frac1b}.
\]

Mẫu lớn hơn tạo phân số nhỏ hơn khi tử là một số dương cố định. Quy tắc này rất thường dùng để chặn các tổng phân số, đồng thời cũng là nguồn lỗi nếu quên đảo chiều.

### 2.4. Bình phương không giữ thứ tự trên toàn số thực

Từ \(a\le b\) không luôn suy ra \(a^2\le b^2\). Ví dụ \(-3\le2\), nhưng \(9>4\). Nếu \(0\le a\le b\), kết luận bình phương mới hợp lệ theo chiều đó.

## 3. So sánh từng số hạng rồi cộng

Nếu với mọi \(i\):

\[
\ell_i\le a_i\le u_i,
\]

thì:

\[
\boxed{\sum_{i=1}^{n}\ell_i
\le\sum_{i=1}^{n}a_i
\le\sum_{i=1}^{n}u_i}.
\]

Quy tắc cộng cận này không yêu cầu các số hạng không âm. Nó chỉ yêu cầu từng bất đẳng thức riêng đúng.

Trường hợp có cận chung \(m\le a_i\le M\):

\[
\boxed{nm\le S\le nM}.
\]

Ví dụ nếu mỗi trong 100 phép xử lý có chi phí từ 3 đến 7 đơn vị, tổng chi phí nằm từ 300 đến 700 đơn vị.

### Tổng có trọng số

Nếu \(w_i\ge0\) và \(m\le a_i\le M\), thì:

\[
\boxed{m\sum_iw_i\le\sum_iw_ia_i\le M\sum_iw_i}.
\]

Điều kiện trọng số không âm cho phép nhân mà không đổi chiều. Với trọng số âm, cần đảo chiều ở những hạng đó hoặc xử lý chúng riêng.

## 4. Tổng không âm và số hạng lớn nhất

Nếu mọi \(a_i\ge0\), với \(n\ge1\), đặt:

\[
M=\max_i a_i.
\]

Khi đó:

\[
\boxed{M\le\sum_{i=1}^{n}a_i\le nM}.
\]

Cận dưới đúng vì tổng chứa số hạng lớn nhất cùng các hạng không âm khác. Cận trên đúng vì mỗi hạng không vượt quá \(M\).

Nếu có số hạng âm, cận dưới \(M\le S\) có thể sai. Ví dụ \(10+(-100)=-90\), nhỏ hơn số hạng lớn nhất 10.

Khoảng từ \(M\) đến \(nM\) có thể còn rộng. Muốn có cận chặt hơn, ta cần khai thác thêm cấu trúc của dãy thay vì chỉ biết một giá trị lớn nhất.

## 5. Dùng một phần miền để tạo cận dưới tốt

Với các số hạng không âm, bỏ bớt số hạng tạo cận dưới:

\[
\sum_{i=1}^{n}a_i\ge\sum_{i\in J}a_i
\]

cho mọi \(J\subseteq\{1,\ldots,n\}\).

Ví dụ tổng bình phương:

\[
S_n=\sum_{k=1}^{n}k^2.
\]

Cận trên đơn giản:

\[
S_n\le n\cdot n^2=n^3.
\]

Để có cận dưới cùng bậc, chỉ lấy nửa cuối. Có ít nhất \(n/2\) chỉ số thỏa \(k\ge n/2\), nên với \(n\ge2\):

\[
S_n\ge\frac n2\left(\frac n2\right)^2=\frac{n^3}{8}.
\]

Vậy:

\[
\boxed{\frac{n^3}{8}\le S_n\le n^3\quad(n\ge2)}.
\]

Không cần công thức chính xác vẫn nhận diện được bậc tăng trưởng.

Tổng quát, với số mũ nguyên không âm \(p\) cố định:

\[
\boxed{\frac{n^{p+1}}{2^{p+1}}
\le\sum_{k=1}^{n}k^p\le n^{p+1}\quad(n\ge2)}.
\]

Hằng số của cận dưới phụ thuộc \(p\), nên phát biểu giữ \(p\) cố định khi xét \(n\) tăng.

## 6. Bất đẳng thức tam giác và các tổng có dấu

Với số thực:

\[
|a+b|\le|a|+|b|.
\]

Lặp lại cho tổng hữu hạn:

\[
\boxed{\left|\sum_{i=1}^{n}a_i\right|
\le\sum_{i=1}^{n}|a_i|}.
\]

Đây là cách lấy cận trên cho độ lớn của tổng khi các hạng có dấu khác nhau. Nếu \(|a_i|\le M_i\), thì:

\[
\left|\sum_i a_i\right|\le\sum_iM_i.
\]

Ví dụ các sai lệch \(\varepsilon_i\) thỏa \(|\varepsilon_i|\le\delta\) thì tổng sai lệch có độ lớn không vượt quá \(n\delta\).

### Cận đúng có thể rất lỏng

Xét:

\[
A_n=\sum_{k=1}^{n}(-1)^k.
\]

Bất đẳng thức tam giác cho \(|A_n|\le n\), nhưng ghép từng cặp cho thấy \(A_n\) chỉ bằng 0 hoặc \(-1\). Vì vậy có cận mạnh hơn:

\[
|A_n|\le1.
\]

Các giá trị tuyệt đối loại bỏ thông tin triệt tiêu. Đây có thể là lựa chọn thuận tiện cho cận an toàn, nhưng chưa đủ để suy ra tốc độ tăng chính xác.

## 7. Hai số không âm và AM–GM

Với \(x,y\ge0\):

\[
(\sqrt x-\sqrt y)^2\ge0.
\]

Khai triển:

\[
x+y\ge2\sqrt{xy}.
\]

Do đó:

\[
\boxed{\frac{x+y}{2}\ge\sqrt{xy}}.
\]

Đây là bất đẳng thức trung bình cộng–trung bình nhân cho hai số, thường gọi là AM–GM. Dấu bằng xảy ra khi \(x=y\).

Một cách viết hữu ích khác:

\[
\boxed{xy\le\frac{(x+y)^2}{4}}.
\]

Nếu biết tổng của hai số không âm, tích của chúng đạt lớn nhất khi chúng bằng nhau.

Với hai số thực bất kỳ \(a,b\), áp dụng bình phương cho trị tuyệt đối cho:

\[
\boxed{2|ab|\le a^2+b^2}.
\]

Bất đẳng thức này giúp thay các tích hỗn hợp bởi bình phương để tạo cận dễ cộng hơn.

## 8. Bất đẳng thức Cauchy–Schwarz

Với các số thực \(a_1,\ldots,a_n\), \(b_1,\ldots,b_n\):

\[
\boxed{
\left(\sum_{i=1}^{n}a_ib_i\right)^2
\le
\left(\sum_{i=1}^{n}a_i^2\right)
\left(\sum_{i=1}^{n}b_i^2\right).
}
\]

### Một chứng minh bằng tổng các bình phương

Đặt:

\[
A=\sum_i a_ib_i,
\qquad B=\sum_i b_i^2.
\]

Nếu \(B=0\), mọi \(b_i=0\), nên hai vế của bất đẳng thức bằng 0.

Nếu \(B>0\), chọn \(t=A/B\). Vì tổng bình phương không âm:

\[
\sum_i(a_i-tb_i)^2\ge0.
\]

Khai triển và thay \(t\):

\[
\sum_i a_i^2-2tA+t^2B
=\sum_i a_i^2-\frac{A^2}{B}\ge0.
\]

Nhân với \(B>0\) cho kết quả.

### 8.1. Chặn tổng bằng tổng bình phương

Lấy \(b_i=1\), với \(n\ge1\):

\[
\boxed{\left(\sum_i a_i\right)^2\le n\sum_i a_i^2}.
\]

Tương đương:

\[
\boxed{\sum_i a_i^2\ge\frac{(\sum_i a_i)^2}{n}}.
\]

Nếu ba số thực có tổng 12, tổng bình phương của chúng ít nhất là \(12^2/3=48\). Cận đạt được khi cả ba bằng 4.

### 8.2. Tổng các nghịch đảo dương

Nếu \(x_i>0\), lấy \(a_i=\sqrt{x_i}\), \(b_i=1/\sqrt{x_i}\). Khi đó \(\sum_i a_ib_i=n\), nên:

\[
\boxed{\left(\sum_i x_i\right)
\left(\sum_i\frac1{x_i}\right)\ge n^2}.
\]

Vì \(\sum_i x_i>0\):

\[
\boxed{\sum_i\frac1{x_i}\ge\frac{n^2}{\sum_i x_i}}.
\]

Ví dụ ba số dương có tổng 12 thì tổng nghịch đảo ít nhất là \(9/12=3/4\), đạt tại \(4,4,4\).

Điều kiện dương không chỉ giúp chứng minh; nó còn bảo đảm các căn và nghịch đảo đang dùng có nghĩa theo mô hình thực này.

## 9. Tổng điều hòa: chia thành các khối để thấy logarithm

Đặt:

\[
H_n=\sum_{k=1}^{n}\frac1k,
\qquad n\ge1.
\]

Cận \(1\le H_n\le n\) đúng nhưng quá rộng để nhận ra tăng trưởng. Ta chia chỉ số thành các khối có kích thước tăng gấp đôi.

Đặt:

\[
m=\lfloor\log_2 n\rfloor,
\qquad2^m\le n<2^{m+1}.
\]

Tách số hạng đầu 1. Với mỗi \(j=1,\ldots,m\), xét khối:

\[
2^{j-1}+1,\ldots,2^j.
\]

Khối có \(2^{j-1}\) số hạng. Trong khối:

\[
\frac1{2^j}\le\frac1k\le\frac1{2^{j-1}}.
\]

Vì thế tổng mỗi khối nằm từ \(1/2\) đến 1.

Sau các khối đầy đủ, phần đuôi từ \(2^m+1\) đến \(n\) có ít hơn \(2^m\) số hạng, mỗi hạng không quá \(1/2^m\), nên tổng đuôi không quá 1.

Kết quả:

\[
\boxed{1+\frac m2\le H_n\le m+2}.
\]

Do số khối tăng theo \(\log n\), tổng điều hòa cũng tăng theo bậc logarithm. Đây là một chứng minh chỉ dùng so sánh các hạng và đếm số phần tử trong từng khối.

## 10. Một tổng phân số bị chặn bởi hằng số

Xét:

\[
Q_n=\sum_{k=1}^{n}\frac1{k^2},
\qquad n\ge1.
\]

Với \(k\ge2\):

\[
\frac1{k^2}\le\frac1{k(k-1)}
=\frac1{k-1}-\frac1k.
\]

Cộng các cận:

\[
\begin{aligned}
Q_n
&\le1+\sum_{k=2}^{n}\left(\frac1{k-1}-\frac1k\right)\\
&=1+1-\frac1n\\
&=2-\frac1n.
\end{aligned}
\]

Vì số hạng đầu bằng 1 và mọi hạng không âm:

\[
\boxed{1\le Q_n\le2-\frac1n<2}.
\]

Tổng có ngày càng nhiều số hạng nhưng vẫn bị chặn bởi một hằng số. Không cần biết giá trị giới hạn chính xác để chứng minh cận này.

So sánh với \(H_n\) cho thấy việc mỗi số hạng tiến gần 0 không đủ quyết định tổng tiền tố bị chặn hay tăng không giới hạn. Tốc độ giảm và số lượng hạng ở mỗi thang kích thước đều quan trọng.

## 11. Tổng hình học và số hạng lớn nhất

Với \(q>1\) cố định và \(h\ge0\) nguyên:

\[
G_h=1+q+\cdots+q^h.
\]

Cận dưới trực tiếp:

\[
G_h\ge q^h.
\]

Từ công thức tổng hình học:

\[
G_h=\frac{q^{h+1}-1}{q-1}
\le\frac{q}{q-1}q^h.
\]

Do đó:

\[
\boxed{q^h\le G_h\le\frac{q}{q-1}q^h}.
\]

Tổng chỉ lớn hơn số hạng cuối bởi một hệ số hằng khi \(q\) được giữ cố định. Cận đơn giản \(G_h\le(h+1)q^h\) vẫn đúng nhưng chưa chặt bằng.

Nếu \(q=1\), tổng bằng \(h+1\); không được dùng công thức có mẫu \(q-1\) hoặc kết luận bị chặn bởi một hằng số lần \(q^h\).

Mẫu này xuất hiện khi tổng hợp công việc qua các tầng có kích thước tăng hoặc giảm theo cấp số nhân.

## 12. Từ cận số học đến ký hiệu tăng trưởng

Với các hàm không âm khi \(n\) đủ lớn:

- \(S(n)=O(g(n))\) nghĩa là có hằng số \(C>0\) và \(n_0\) sao cho \(S(n)\le Cg(n)\) với mọi \(n\ge n_0\).
- \(S(n)=\Omega(g(n))\) nghĩa là có \(c>0,n_0\) sao cho \(S(n)\ge cg(n)\) với mọi \(n\ge n_0\).
- \(S(n)=\Theta(g(n))\) khi có cả hai cận cùng bậc.

Ví dụ:

\[
\frac{n^3}{8}\le\sum_{k=1}^{n}k^2\le n^3
\]

cho:

\[
\sum_{k=1}^{n}k^2=\Theta(n^3).
\]

Từ các phần trước:

\[
H_n=\Theta(\log n),
\]

\[
\sum_{k=1}^{n}\frac1{k^2}=\Theta(1),
\]

\[
\sum_{k=0}^{h}q^k=\Theta(q^h)\quad(q>1\text{ cố định}).
\]

Một cận trên đơn lẻ chỉ chứng minh \(O\), không chứng minh \(\Theta\). Chẳng hạn \(H_n\le n\) cho \(H_n=O(n)\), nhưng cận bậc tuyến tính đó không mô tả chặt sự tăng thực của tổng.

Nếu tổng có thể âm, cần xác định đang xét giá trị có dấu hay độ lớn. Trong phân tích số lần thực hiện công việc, các đại lượng đếm vốn không âm.

## 13. Ứng dụng: tổng số lần duyệt các bội

Xét mã giả với \(n\ge1\):

```text
for i from 1 to n:
    j = i
    while j <= n:
        perform one operation
        j = j + i
```

Với \(i\) cố định, các giá trị \(j\) là:

\[
i,2i,3i,\ldots,\left\lfloor\frac ni\right\rfloor i.
\]

Số lần chạy là \(\lfloor n/i\rfloor\), nên:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor.
\]

Cận trên:

\[
T(n)\le\sum_{i=1}^{n}\frac ni=nH_n.
\]

Để có cận dưới đơn giản, dùng:

\[
\lfloor x\rfloor\ge\frac x2\quad(x\ge1).
\]

Thật vậy, khi \(1\le x<2\), phần nguyên là 1; khi \(x\ge2\), có \(\lfloor x\rfloor\ge x-1\ge x/2\).

Vì \(n/i\ge1\):

\[
T(n)\ge\frac n2H_n.
\]

Vậy:

\[
\boxed{\frac n2H_n\le T(n)\le nH_n},
\]

suy ra:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

Không cần tính chính xác tổng các phần nguyên. Chỉ cần đặt nó giữa hai bội hằng của một tổng đã biết bậc tăng trưởng.

Đánh giá này giả sử công việc bên trong có chi phí hằng số. Khi hiện thực bằng kiểu số nguyên cố định, phép tăng chỉ số và điều kiện dừng còn phải giữ đúng miền giá trị của chương trình.

## 14. Cận bằng tích phân khi đã có kiến thức giải tích

Một công cụ bổ sung là so sánh diện tích với các hình chữ nhật. Nếu \(f\) không âm, giảm trên miền thích hợp, thì:

\[
\boxed{\int_1^{n+1}f(x)\,dx
\le\sum_{k=1}^{n}f(k)
\le f(1)+\int_1^n f(x)\,dx}.
\]

Lý do: trên mỗi đoạn đơn vị, giá trị hàm giảm bị chặn giữa hai giá trị tại đầu mút. Cộng các cận diện tích tạo hai bất đẳng thức.

Với \(f(x)=1/x\):

\[
\boxed{\ln(n+1)\le H_n\le1+\ln n}.
\]

Các cận này sắc hơn cách chia khối về hệ số, nhưng kết luận bậc logarithm đã có thể chứng minh hoàn toàn bằng khối chỉ số ở phần 9.

Trước khi dùng phép so sánh tích phân, cần xác định hàm đơn điệu theo chiều nào và các đoạn đơn vị đang dùng. Vẽ nhầm vị trí hình chữ nhật có thể đảo cận trên với cận dưới.

## 15. Lựa chọn một chiến lược đánh giá cận

Một quy trình thường hiệu quả:

1. Kiểm tra dấu của các số hạng và các tham số.
2. Xác định cần cận trên, cận dưới hay hai cận cùng bậc.
3. Thử so sánh từng số hạng với một biểu thức dễ cộng.
4. Nếu một cận chung quá lỏng, chia miền thành các khối có kích thước phù hợp.
5. Với cận dưới của tổng không âm, chọn một phần miền có nhiều hạng đủ lớn.
6. Với tổng có dấu, kiểm tra triệt tiêu trước khi thay bằng tổng trị tuyệt đối.
7. Với tích hoặc bình phương của tổng, cân nhắc AM–GM hoặc Cauchy–Schwarz.
8. Kiểm tra các hằng số có phụ thuộc tham số đang tăng hay không.

Không phải bài nào cũng cần công thức đóng. Một chứng minh bằng hai cận thường ngắn hơn và trực tiếp hơn khi câu hỏi chỉ yêu cầu bậc tăng trưởng.

## 16. Những lỗi thường gặp

| Lỗi | Cách kiểm tra |
|---|---|
| Nhân bất đẳng thức với số âm mà giữ chiều | Đảo chiều khi nhân hoặc chia bởi số âm. |
| Lấy nghịch đảo các số dương mà giữ chiều | Mẫu lớn hơn cho nghịch đảo nhỏ hơn. |
| Dùng tổng lớn hơn số hạng lớn nhất khi có hạng âm | Giả thiết không âm là cần thiết cho cận đó. |
| Có cận trên \(O(g)\) rồi kết luận \(\Theta(g)\) | Cần thêm cận dưới cùng bậc. |
| Dùng số hạng nhỏ nhất làm cận dưới dù quá yếu | Thử lấy nửa cuối hoặc chia khối để thu được nhiều hạng đủ lớn. |
| Coi \(|\sum a_i|=\sum|a_i|\) trong mọi trường hợp | Chỉ có bất đẳng thức nói chung; dấu khác nhau có thể triệt tiêu. |
| Từ hai tổng cùng \(\Theta(n^3)\) suy hiệu cũng \(\Theta(n^3)\) | Các hạng đầu có thể bị khử. |
| Bỏ điều kiện dương trong tổng nghịch đảo | Kiểm tra cả miền xác định và chiều bất đẳng thức. |
| Coi mọi số mũ hoặc tỉ số là hằng số trong phân tích | Nêu rõ tham số nào cố định, tham số nào tăng. |
| Cận số học đúng nên mọi mã máy đều thực hiện đúng nó | Kiểu dữ liệu và phép làm tròn hoặc tràn cần phù hợp mô hình. |

## 17. Bài tập tự luyện có hướng dẫn

### Bài 1: Cận chung

Có 40 số thực, mỗi số nằm trong đoạn \([-2,5]\). Chặn tổng của chúng.

**Hướng dẫn:** \(-80\le S\le200\). Không cần các số đều dương để cộng các cận từng hạng.

### Bài 2: Nửa cuối của tổng

Không dùng công thức đóng, chứng minh \(\sum_{k=1}^{n}k^3=\Theta(n^4)\).

**Hướng dẫn:** Cận trên \(n\cdot n^3=n^4\); nửa cuối cho cận dưới \((n/2)(n/2)^3=n^4/16\) với \(n\ge2\).

### Bài 3: Trị tuyệt đối

Nếu \(|a_i|\le2/i\), \(1\le i\le n\), hãy chặn \(|\sum_i a_i|\).

**Hướng dẫn:** Bất đẳng thức tam giác cho \(|\sum_i a_i|\le2H_n\), nên độ lớn có cận trên \(O(\log n)\). Chưa đủ kết luận độ lớn là \(\Theta(\log n)\), vì các dấu có thể triệt tiêu.

### Bài 4: Cauchy–Schwarz

Bốn số thực có tổng 20. Tổng bình phương của chúng ít nhất bao nhiêu?

**Hướng dẫn:** Ít nhất \(20^2/4=100\), đạt khi cả bốn bằng 5.

### Bài 5: Tổng nghịch đảo

Năm số dương có tổng 25. Chặn dưới tổng các nghịch đảo.

**Hướng dẫn:** Ít nhất \(5^2/25=1\), đạt khi cả năm bằng 5.

### Bài 6: Cận không chặt

Từ \(H_n\le n\), có thể kết luận tổng điều hòa tăng tuyến tính không?

**Hướng dẫn:** Không. Đây chỉ là cận trên; chia khối cho thấy bậc chặt là logarithm.

### Bài 7: Tổng bị chặn

Chứng minh \(\sum_{k=1}^{n}1/k^2<2\) bằng một tổng khử liên tiếp.

**Hướng dẫn:** Với \(k\ge2\), so sánh với \(1/(k-1)-1/k\). Cộng cùng số hạng đầu 1 được cận \(2-1/n<2\).

### Bài 8: Số hạng cuối của tổng hình học

Với \(h\ge0\), chặn \(1+2+\cdots+2^h\) giữa hai bội hằng của \(2^h\).

**Hướng dẫn:** \(2^h\le S\le2\cdot2^h\). Từ đó \(S=\Theta(2^h)\).

### Bài 9: Phần nguyên

Giải thích vì sao \(\sum_{i=1}^{n}\lfloor n/i\rfloor\) có cùng bậc với \(nH_n\).

**Hướng dẫn:** Vì \(n/i\ge1\), mỗi phần nguyên nằm giữa \(n/(2i)\) và \(n/i\). Cộng các cận cho hai bội hằng của \(nH_n\).

### Bài 10: Triệt tiêu

Hai tổng \(A_n=\sum_{k=1}^{n}k^2\), \(B_n=\sum_{k=1}^{n}(k-1)^2\) đều bậc ba. Tính chính xác \(A_n-B_n\).

**Hướng dẫn:** Các bình phương trung gian triệt tiêu, còn \(n^2\). Hiệu có bậc hai, cho thấy không thể trừ các ký hiệu \(\Theta\) như các đa thức cụ thể.

Đánh giá cận của tổng là việc chọn thông tin đủ cho câu hỏi: cận từng hạng, phần miền đủ lớn, cấu trúc khối hay bất đẳng thức toàn cục. Một lời giải chặt chẽ nêu rõ giả thiết về dấu và tham số, rồi chỉ ra từng cận bảo đảm điều gì về giá trị hoặc tốc độ tăng của tổng.