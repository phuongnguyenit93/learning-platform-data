# Cận chặt tiệm cận với ký hiệu Θ

Trong **Computer Science Mathematical Foundations**, phân tích tăng trưởng hàm giúp mô tả lượng thời gian hoặc bộ nhớ mà một thuật toán cần khi kích thước đầu vào tăng. Ký hiệu \(O\) thường dùng để nói về cận trên, còn ký hiệu \(\Omega\) nói về cận dưới. Khi muốn mô tả chính xác bậc tăng trưởng bằng cả hai phía, ta dùng **ký hiệu Θ (Theta)**.

Một hàm \(f(n)\) thuộc \(\Theta(g(n))\) khi từ một kích thước đầu vào đủ lớn trở đi, \(f(n)\) luôn nằm giữa hai bội dương cố định của \(g(n)\). Nói cách khác, hai hàm tăng cùng bậc, bỏ qua hệ số hằng và hành vi ở những đầu vào nhỏ. Bài học trình bày định nghĩa hình thức, mối liên hệ giữa Θ với O và \(\Omega\), cách chứng minh cận chặt, các quy tắc biến đổi và cách áp dụng vào vòng lặp, thuật toán.

## 1. So sánh tốc độ tăng trưởng

Một hàm mô tả chi phí có thể biểu diễn số phép toán, thời gian chạy hoặc dung lượng bộ nhớ theo kích thước đầu vào \(n\). Khi \(n\) tăng, điều quan trọng thường là xu hướng tăng trưởng chứ không phải giá trị tại một đầu vào đơn lẻ.

Ví dụ, xét hai hàm:

\[
f(n)=3n^2+5n+7,\qquad g(n)=n^2.
\]

Khi \(n\) lớn, thành phần \(3n^2\) chi phối các thành phần bậc thấp hơn. Hai hàm có cùng bậc tăng trưởng, dù giá trị cụ thể của chúng không bằng nhau.

Ký hiệu Θ diễn đạt chính xác ý tưởng “cùng bậc tăng trưởng”. Ta không yêu cầu \(f(n)=g(n)\), cũng không yêu cầu tỷ số của chúng bằng 1. Chỉ cần tỷ số được giữ giữa hai hằng số dương khi \(n\) đủ lớn.

## 2. Định nghĩa hình thức của Θ

Cho hai hàm \(f(n)\) và \(g(n)\) không âm từ một điểm trở đi, với \(g(n)>0\) khi \(n\) đủ lớn. Ta nói:

\[
f(n)\in\Theta(g(n))
\]

nếu tồn tại các hằng số \(c_1,c_2>0\) và một số nguyên \(n_0\) sao cho với mọi \(n\geq n_0\):

\[
\boxed{c_1g(n)\leq f(n)\leq c_2g(n)}.
\]

Ba thành phần trong định nghĩa có ý nghĩa:

- \(c_1\) là hằng số dương tạo cận dưới.
- \(c_2\) là hằng số dương tạo cận trên.
- \(n_0\) là ngưỡng từ đó hai bất đẳng thức phải đúng với mọi \(n\).

Các hằng số \(c_1,c_2,n_0\) không được phụ thuộc vào \(n\). Ta có thể chọn chúng khác nhau cho từng bài toán chứng minh.

Điều kiện chỉ cần đúng từ \(n_0\) trở đi. Một số giá trị nhỏ có thể không thỏa bất đẳng thức mà không ảnh hưởng đến kết luận tiệm cận.

### Hình dung bằng hai cận

Nếu \(f(n)\in\Theta(g(n))\), đồ thị của \(f\) nằm giữa hai đường \(c_1g(n)\) và \(c_2g(n)\) kể từ ngưỡng \(n_0\). Khoảng cách giữa hai đường có thể lớn hoặc nhỏ, miễn là cả hai hệ số đều là hằng số dương.

Điều này có nghĩa \(f\) không tăng chậm hơn \(g\) quá nhiều và cũng không tăng nhanh hơn \(g\) quá nhiều, xét theo tỷ lệ hằng số.

## 3. Quan hệ giữa Θ, O và Ω

Ba ký hiệu mô tả ba kiểu cận:

**Big O — cận trên**

\[
f(n)\in O(g(n))
\]

nếu tồn tại \(c>0,n_0\) sao cho:

\[
0\leq f(n)\leq cg(n),\qquad n\geq n_0.
\]

**Big Omega — cận dưới**

\[
f(n)\in\Omega(g(n))
\]

nếu tồn tại \(c>0,n_0\) sao cho:

\[
0\leq cg(n)\leq f(n),\qquad n\geq n_0.
\]

**Big Theta — cận chặt hai phía**

\[
\boxed{\Theta(g(n))=O(g(n))\cap\Omega(g(n))}
\]

theo nghĩa một hàm thuộc \(\Theta(g)\) khi nó đồng thời có cận trên O và cận dưới \(\Omega\) theo cùng hàm \(g\).

### Ví dụ phân biệt

Với \(f(n)=3n^2+5n+7\):

- \(f(n)\in O(n^2)\).
- \(f(n)\in\Omega(n^2)\).
- Do đó \(f(n)\in\Theta(n^2)\).

Hàm này cũng thuộc \(O(n^3)\), vì \(n^2\) không tăng nhanh hơn \(n^3\) khi \(n\) lớn. Nhưng \(f(n)\notin\Theta(n^3)\), vì không thể tìm được hằng số dương \(c_1\) sao cho \(c_1n^3\leq f(n)\) với mọi \(n\) đủ lớn.

Một hàm có thể thuộc nhiều lớp O khác nhau; Θ thường được dùng để nêu bậc tăng trưởng chặt hơn.

## 4. Chứng minh bằng bất đẳng thức

Cách trực tiếp nhất là tìm hai hằng số dương và một ngưỡng \(n_0\) thỏa định nghĩa.

### Ví dụ: chứng minh \(3n^2+5n+7\in\Theta(n^2)\)

Với \(n\geq1\), ta có:

\[
3n^2\leq3n^2+5n+7.
\]

Mặt khác, vì \(n\leq n^2\) và \(1\leq n^2\) khi \(n\geq1\):

\[
\begin{aligned}
3n^2+5n+7
&\leq3n^2+5n^2+7n^2\\
&=15n^2.
\end{aligned}
\]

Vậy với mọi \(n\geq1\):

\[
3n^2\leq3n^2+5n+7\leq15n^2.
\]

Chọn \(c_1=3\), \(c_2=15\), \(n_0=1\). Theo định nghĩa:

\[
\boxed{3n^2+5n+7\in\Theta(n^2)}.
\]

### Ví dụ: chứng minh \(4n+6\in\Theta(n)\)

Với \(n\geq1\):

\[
4n\leq4n+6\leq4n+6n=10n.
\]

Chọn \(c_1=4\), \(c_2=10\), \(n_0=1\). Do đó:

\[
4n+6\in\Theta(n).
\]

Không cần tìm các hằng số nhỏ nhất. Chỉ cần chúng dương, độc lập với \(n\), và làm cho hai bất đẳng thức đúng từ một ngưỡng trở đi.

## 5. Chứng minh bằng giới hạn tỷ số

Một cách nhanh để so sánh hai hàm là xét tỷ số:

\[
\frac{f(n)}{g(n)}.
\]

Nếu giới hạn tồn tại và:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=L,
\qquad 0<L<\infty,
\]

thì:

\[
f(n)\in\Theta(g(n)).
\]

Lý do: khi tỷ số tiến đến một hằng số dương hữu hạn, từ một ngưỡng đủ lớn tỷ số sẽ nằm trong một khoảng có hai đầu dương. Chẳng hạn, có thể chọn khoảng \([L/2,3L/2]\) khi \(n\) đủ lớn.

### Ví dụ

Với:

\[
f(n)=3n^2+5n+7,\qquad g(n)=n^2,
\]

ta có:

\[
\begin{aligned}
\lim_{n\to\infty}\frac{f(n)}{g(n)}
&=\lim_{n\to\infty}
\left(3+\frac5n+\frac7{n^2}\right)\\
&=3.
\end{aligned}
\]

Vì giới hạn bằng 3, một số dương hữu hạn:

\[
f(n)\in\Theta(n^2).
\]

### Khi giới hạn bằng 0 hoặc vô hạn

Nếu \(f(n)/g(n)\to0\), thì \(f\) tăng chậm hơn \(g\) theo nghĩa \(f\in o(g)\), và không thể có \(f\in\Theta(g)\).

Nếu \(f(n)/g(n)\to\infty\), thì \(f\) tăng nhanh hơn \(g\) theo nghĩa \(f\in\omega(g)\), và cũng không thuộc \(\Theta(g)\).

Nếu giới hạn không tồn tại, ta chưa thể kết luận ngay. Định nghĩa Θ chỉ yêu cầu tỷ số bị chặn trên và bị chặn dưới bởi các hằng số dương; tỷ số không nhất thiết phải hội tụ.

## 6. Bậc tăng trưởng của đa thức

Với đa thức:

\[
p(n)=a_dn^d+a_{d-1}n^{d-1}+\cdots+a_1n+a_0,
\]

nếu \(a_d>0\), thì khi \(n\) đủ lớn, số hạng bậc cao nhất chi phối các số hạng bậc thấp hơn. Vì vậy:

\[
\boxed{p(n)\in\Theta(n^d)}.
\]

Ví dụ:

\[
7n^4-3n^2+20n+1\in\Theta(n^4).
\]

Các thành phần \(n^2,n,1\) không thay đổi bậc tăng trưởng chặt khi \(n\) tiến ra vô hạn.

### Vì sao bỏ hệ số hằng?

Với mọi hằng số \(a>0\):

\[
a\,n^d\in\Theta(n^d).
\]

Hệ số \(a\) được hấp thụ vào \(c_1,c_2\) trong định nghĩa. Tuy nhiên, điều này không có nghĩa hệ số hằng không quan trọng trong thực tế: nó có thể ảnh hưởng đáng kể đến thời gian chạy ở kích thước đầu vào vừa phải.

### Ví dụ so sánh

| Hàm | Lớp Θ |
|---|---|
| \(8n+100\) | \(\Theta(n)\) |
| \(4n^2+3n+1\) | \(\Theta(n^2)\) |
| \(2n^3-7n+9\) | \(\Theta(n^3)\) |
| \(5n^4+n^2\) | \(\Theta(n^4)\) |

## 7. Các quy tắc đại số thường dùng

Giả sử các hàm đang xét không âm từ một điểm trở đi và các điều kiện xác định đều được thỏa mãn.

### Cộng các hàm cùng bậc

Nếu:

\[
f(n)\in\Theta(g(n)),\qquad
h(n)\in\Theta(k(n)),
\]

thì:

\[
f(n)+h(n)\in\Theta(g(n)+k(n)).
\]

Một hệ quả thường dùng là với hai hàm không âm và \(\max(f(n),g(n))\) dương từ một ngưỡng trở đi:

\[
f(n)+g(n)\in\Theta(\max(f(n),g(n))).
\]

Ví dụ:

\[
n^2+7n+3\in\Theta(n^2),
\]

vì \(n^2\) là thành phần tăng nhanh nhất.

### Nhân các hàm

Nếu \(f(n)\in\Theta(g(n))\) và \(h(n)\in\Theta(k(n))\), với các hàm không âm, thì:

\[
f(n)h(n)\in\Theta(g(n)k(n)).
\]

Ví dụ:

\[
(3n+1)(2n^2+5)\in\Theta(n^3).
\]

### Nhân với hằng số dương

Với \(a>0\):

\[
a f(n)\in\Theta(f(n)).
\]

Nhân với một hằng số dương không làm thay đổi lớp Θ.

### Logarithm khác cơ số

Với \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Hai logarithm khác cơ số chỉ khác nhau một hệ số dương cố định, nên:

\[
\log_a n\in\Theta(\log_b n).
\]

Vì vậy, trong phân tích tiệm cận, thường không cần ghi cơ số logarithm nếu cơ số là hằng số lớn hơn 1.

## 8. So sánh các lớp tăng trưởng thường gặp

Một số lớp tăng trưởng phổ biến được sắp theo thứ tự từ chậm đến nhanh:

\[
1
\prec\log n
\prec n
\prec n\log n
\prec n^2
\prec n^3
\prec2^n
\prec n!.
\]

Ký hiệu \(\prec\) trong dòng này biểu thị tốc độ tăng trưởng chậm hơn theo nghĩa tiệm cận, không phải quan hệ thứ tự giữa các giá trị tại mọi \(n\) nhỏ.

| Lớp | Ví dụ tình huống |
|---|---|
| \(\Theta(1)\) | Truy cập một phần tử theo chỉ số trong mảng |
| \(\Theta(\log n)\) | Tìm kiếm nhị phân trên dữ liệu đã sắp xếp |
| \(\Theta(n)\) | Duyệt toàn bộ danh sách |
| \(\Theta(n\log n)\) | Merge sort |
| \(\Theta(n^2)\) | Duyệt mọi cặp phần tử |
| \(\Theta(2^n)\) | Liệt kê mọi tập con của \(n\) phần tử |

Đây là các ví dụ điển hình; độ phức tạp thực tế phụ thuộc vào cách cài đặt, mô hình chi phí và loại đầu vào được xét.

## 9. Phân tích vòng lặp bằng Θ

Khi phân tích mã giả, ta đếm số lần thực hiện thao tác cơ bản rồi tìm lớp tăng trưởng của tổng số lần đó.

### Một vòng lặp tuyến tính

```python
for i in range(n):
    process(i)
```

Nếu hàm process có chi phí \(\Theta(1)\), thân vòng lặp chạy \(n\) lần. Tổng chi phí:

\[
T(n)=n\cdot\Theta(1)=\Theta(n).
\]

### Hai vòng lặp lồng nhau

```python
for i in range(n):
    for j in range(n):
        process(i, j)
```

Thân trong chạy \(n\) lần cho mỗi giá trị \(i\), và có \(n\) giá trị \(i\). Tổng số lần gọi:

\[
T(n)=n\cdot n=n^2,
\]

nên:

\[
T(n)\in\Theta(n^2).
\]

### Vòng lặp tam giác

```python
for i in range(1, n + 1):
    for j in range(1, i + 1):
        process(i, j)
```

Số lần chạy thân trong là:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2.
\]

Vì:

\[
\frac12n^2\leq\frac{n(n+1)}2\leq n^2
\]

với \(n\geq1\), ta có:

\[
T(n)\in\Theta(n^2).
\]

### Vòng lặp nhân đôi chỉ số

```python
i = 1
while i < n:
    process(i)
    i *= 2
```

Sau \(k\) lần lặp, \(i=2^k\). Vòng lặp dừng khi \(2^k\geq n\), nên số lần lặp xấp xỉ \(\log_2 n\). Do đó:

\[
T(n)\in\Theta(\log n).
\]

### Hai vòng lặp tuần tự

Nếu một đoạn chạy \(\Theta(n)\) và đoạn tiếp theo chạy \(\Theta(n^2)\), tổng chi phí là:

\[
T(n)=\Theta(n)+\Theta(n^2)=\Theta(n^2).
\]

Thành phần tăng nhanh hơn chi phối tổng khi \(n\) đủ lớn.

## 10. Θ trong mô tả độ phức tạp thuật toán

Khi viết \(T(n)\in\Theta(g(n))\), cần nói rõ \(T(n)\) đang đo điều gì và trong trường hợp nào:

- Thời gian chạy hay bộ nhớ?
- Đầu vào có kích thước \(n\) được đo bằng số phần tử, số bit hay độ dài chuỗi?
- Đang xét trường hợp tốt nhất, trung bình hay xấu nhất?
- Mô hình chi phí có xem một phép toán số nguyên là hằng số hay phụ thuộc số bit?

Ví dụ, phát biểu “thuật toán có độ phức tạp \(\Theta(n^2)\)” chưa đầy đủ nếu chưa biết \(n\) đại diện cho kích thước nào và hàm chi phí nào đang được phân tích.

Θ cũng không tự động có nghĩa là thuật toán tối ưu. Nó mô tả bậc tăng trưởng của hàm chi phí đã chọn. Muốn kết luận tối ưu cần thêm một cận dưới cho bài toán hoặc chứng minh rằng không thuật toán nào trong mô hình đang xét có thể làm tốt hơn.

## 11. Phân biệt cận chặt với trường hợp tốt nhất và xấu nhất

Θ là ký hiệu về quan hệ giữa các hàm. Nó không phải tên gọi của một trường hợp đầu vào.

Giả sử \(T_{\mathrm{worst}}(n)\) là thời gian chạy xấu nhất và \(T_{\mathrm{best}}(n)\) là thời gian chạy tốt nhất. Có thể có:

\[
T_{\mathrm{worst}}(n)\in\Theta(n^2),
\]

trong khi:

\[
T_{\mathrm{best}}(n)\in\Theta(n).
\]

Cả hai phát biểu đều hợp lệ vì chúng nói về hai hàm chi phí khác nhau. Tương tự, thời gian chạy trung bình có thể có một lớp Θ riêng.

Khi trình bày kết quả, nên ghi rõ hàm chi phí đang xét, chẳng hạn “thời gian chạy trong trường hợp xấu nhất là \(\Theta(n^2)\)”.

## 12. Cách chứng minh một hàm thuộc Θ

Có thể dùng quy trình sau:

1. **Xác định hàm cần phân tích.** Viết rõ \(f(n)\), miền của \(n\) và điều kiện để hàm không âm.
2. **Đề xuất hàm so sánh \(g(n)\).** Dựa vào số hạng bậc cao nhất, số vòng lặp hoặc cấu trúc thuật toán.
3. **Tìm cận dưới.** Chứng minh \(c_1g(n)\leq f(n)\) với một hằng số \(c_1>0\).
4. **Tìm cận trên.** Chứng minh \(f(n)\leq c_2g(n)\) với một hằng số \(c_2>0\).
5. **Chọn ngưỡng \(n_0\).** Nêu rõ từ giá trị nào hai bất đẳng thức đồng thời đúng.
6. **Kết luận bằng định nghĩa.** Ghi \(f(n)\in\Theta(g(n))\).

Nếu giới hạn tỷ số dễ tính, có thể dùng tiêu chuẩn giới hạn với kết quả dương và hữu hạn. Nếu giới hạn không tồn tại, quay lại định nghĩa bằng hai bất đẳng thức.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Cho rằng \(f\in\Theta(g)\) nghĩa là \(f=g\) | Hai hàm chỉ cần nằm giữa hai bội dương cố định của nhau từ một ngưỡng trở đi. |
| Chỉ chứng minh cận trên rồi kết luận Θ | Cần cả cận trên O và cận dưới \(\Omega\). |
| Nghĩ hằng số \(c_1,c_2\) được phụ thuộc vào \(n\) | Các hằng số phải cố định, không thay đổi theo đầu vào. |
| Yêu cầu bất đẳng thức đúng với mọi \(n\) | Chỉ cần đúng với mọi \(n\geq n_0\). |
| Nhầm Θ với trường hợp xấu nhất | Θ mô tả hai cận của một hàm chi phí đã xác định; hàm đó có thể là best, average hoặc worst case. |
| Cho rằng bỏ hệ số hằng nghĩa là hiệu năng thực tế giống nhau | Θ bỏ qua hệ số hằng về mặt tiệm cận; hệ số vẫn có thể ảnh hưởng lớn trong thực tế. |
| Cho rằng mọi hàm thuộc O đều thuộc Θ | O chỉ là cận trên; cần thêm cận dưới cùng bậc. |
| Kết luận Θ từ giới hạn tỷ số bằng 0 | Giới hạn 0 cho thấy \(f\) nhỏ hơn \(g\) theo tỷ lệ, không phải cùng bậc. |

## 14. Tự kiểm tra

**Câu 1.** Phát biểu định nghĩa \(f(n)\in\Theta(g(n))\).

**Gợi ý:** Tồn tại \(c_1,c_2>0\) và \(n_0\) sao cho \(c_1g(n)\leq f(n)\leq c_2g(n)\) với mọi \(n\geq n_0\).

**Câu 2.** Chứng minh \(5n^2+4n+9\in\Theta(n^2)\).

**Gợi ý:** Với \(n\geq1\), cận dưới là \(5n^2\); cận trên có thể chọn \(18n^2\).

**Câu 3.** Nếu \(\lim_{n\to\infty}f(n)/g(n)=7\), có thể kết luận gì?

**Gợi ý:** Vì 7 dương và hữu hạn, \(f(n)\in\Theta(g(n))\).

**Câu 4.** Hàm \(n^2\) có thuộc \(\Theta(n^3)\) không?

**Gợi ý:** Không. Tỷ số \(n^2/n^3=1/n\) tiến về 0, nên không tồn tại cận dưới dương theo \(n^3\).

**Câu 5.** Một vòng lặp chạy \(n\) lần, mỗi lần thực hiện một vòng lặp bên trong chạy \(\log n\) lần. Tổng số lần thực hiện thân trong thuộc lớp nào?

**Gợi ý:** \(n\log n\), nên thuộc \(\Theta(n\log n)\).

**Câu 6.** Nếu thời gian xấu nhất thuộc \(\Theta(n^2)\), điều đó có cho biết thời gian tốt nhất cũng thuộc \(\Theta(n^2)\) không?

**Gợi ý:** Không. Hai trường hợp xác định hai hàm chi phí khác nhau và cần phân tích riêng.

## 15. Kết nối với các chủ đề tiếp theo

Ký hiệu Θ hoàn thiện bức tranh về tăng trưởng tiệm cận bằng cách kết hợp cận trên và cận dưới. Nó giúp nêu bậc tăng trưởng chặt của hàm chi phí, so sánh thuật toán và rút gọn các biểu thức có nhiều thành phần.

Trong khoa học máy tính, hãy bắt đầu từ mô hình chi phí và kích thước đầu vào, lập hàm đếm thao tác, rồi chứng minh cả hai cận bằng hằng số dương. Khi dùng kết quả để so sánh thuật toán, cần ghi rõ đang xét trường hợp tốt nhất, trung bình hay xấu nhất. Cách trình bày này giúp kết luận độ phức tạp có căn cứ toán học và có thể kiểm tra.
