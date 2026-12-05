# Định nghĩa O bằng hằng số và ngưỡng đủ lớn

Khi phân tích một thuật toán, ta thường biểu diễn số phép toán hoặc lượng bộ nhớ cần dùng thành một hàm theo kích thước đầu vào. Ký hiệu \(O\) mô tả một **cận trên tiệm cận** của hàm đó: từ một kích thước đầu vào đủ lớn trở đi, hàm được chặn bởi một bội số cố định của hàm so sánh.

Điểm cốt lõi của định nghĩa gồm hai thành phần:

- **Hằng số \(c\):** giới hạn hệ số nhân được phép dùng để chặn hàm.
- **Ngưỡng \(n_0\):** kích thước đầu vào bắt đầu từ đó bất đẳng thức phải luôn đúng.

Ta không cần bất đẳng thức đúng với mọi đầu vào nhỏ. Ta cần tìm được một cặp \(c,n_0\) cố định sao cho bất đẳng thức đúng với **tất cả** đầu vào \(n\) từ \(n_0\) trở đi.

Sau bài học này, bạn có thể phát biểu định nghĩa \(O\) bằng lượng từ, chứng minh một hàm thuộc \(O(g(n))\) bằng cách chọn \(c\) và \(n_0\), nhận ra một cận trên không đúng, và giải thích ý nghĩa của cận đó khi đánh giá thời gian hoặc bộ nhớ của thuật toán.

## 1. Vì sao cần cận trên tiệm cận?

Giả sử một thuật toán thực hiện khoảng \(T(n)=6n+20\) phép toán khi đầu vào có kích thước \(n\). Khi \(n\) tăng, phần \(6n\) tăng theo đầu vào, còn \(20\) là chi phí cố định. Ta muốn mô tả tốc độ tăng trưởng chính mà không phải mang theo từng hằng số trong mọi phép so sánh.

Với \(n\geq 10\), ta có \(20\leq 2n\), do đó:

\[
T(n)=6n+20\leq 6n+2n=8n.
\]

Vì vậy, từ ngưỡng \(n_0=10\) trở đi, \(T(n)\) không vượt quá \(8n\). Ta kết luận \(T(n)=O(n)\).

Kết luận này không nói rằng thuật toán luôn thực hiện đúng \(8n\) phép toán. Nó cũng không nói rằng \(T(n)\) bằng \(n\). Nó chỉ nói rằng có một hệ số cố định để chặn \(T(n)\) bởi hàm tuyến tính khi đầu vào đủ lớn.

Đó là cách ký hiệu \(O\) giúp ta so sánh mức tăng trưởng của các giải pháp khi quy mô đầu vào thay đổi.

## 2. Định nghĩa hình thức

Cho hai hàm \(f(n)\) và \(g(n)\), trong đó \(n\) là kích thước đầu vào và \(g(n)\) dương từ một ngưỡng nào đó trở đi. Ta nói:

\[
f(n)=O(g(n))
\]

nếu tồn tại hai hằng số \(c>0\) và \(n_0\geq 0\) sao cho:

\[
\boxed{0\leq f(n)\leq c\,g(n)\quad\text{với mọi }n\geq n_0}
\]

Đây là dạng thường dùng khi \(f\) và \(g\) là các hàm chi phí không âm, chẳng hạn số phép toán hoặc số ô nhớ.

Với hàm có thể nhận giá trị âm, dạng tổng quát dùng trị tuyệt đối:

\[
f(n)=O(g(n))
\iff
\exists c>0,\ n_0\geq 0:\ \forall n\geq n_0,
\quad |f(n)|\leq c|g(n)|.
\]

Trong phân tích thuật toán, các hàm độ phức tạp thường không âm nên ta chủ yếu dùng dạng bất đẳng thức không có trị tuyệt đối.

Hãy chú ý thứ tự các lượng từ trong định nghĩa:

1. **Tồn tại** một hằng số \(c>0\).
2. **Tồn tại** một ngưỡng \(n_0\).
3. Với **mọi** \(n\geq n_0\), bất đẳng thức phải đúng.

Ta chọn \(c\) và \(n_0\) một lần cho hàm đang xét. Không được thay đổi chúng theo từng giá trị \(n\). Sau khi đã chọn, bất đẳng thức phải đúng cho toàn bộ phần đuôi của miền xác định.

### Ý nghĩa của từng thành phần

| Thành phần | Ý nghĩa | Điều cần kiểm tra |
|---|---|---|
| \(f(n)\) | Hàm cần được chặn, ví dụ số phép toán của thuật toán | Xác định đúng đại lượng và kích thước đầu vào |
| \(g(n)\) | Hàm dùng làm mốc tăng trưởng | Hàm phải dương từ một ngưỡng trở đi trong cách dùng thông thường |
| \(c\) | Hệ số nhân cố định | Là một số dương, không phụ thuộc vào \(n\) |
| \(n_0\) | Ngưỡng bắt đầu áp dụng cận | Mọi \(n\geq n_0\) đều phải thỏa bất đẳng thức |

Ngưỡng \(n_0\) không nhất thiết phải lớn theo nghĩa thực tế. Nó có thể là \(0\), \(1\), \(2\), hoặc một số rất lớn. Cụm từ “đủ lớn” chỉ có nghĩa là mọi giá trị nằm sau ngưỡng đã chọn đều thỏa cận.

## 3. Cách chứng minh một hàm thuộc \(O(g(n))\)

Một chứng minh trực tiếp thường có bốn bước.

**Bước 1 — Xác định hai hàm.** Viết rõ hàm cần chặn \(f(n)\) và hàm mốc \(g(n)\). Đừng bỏ qua miền của \(n\); với bài toán thuật toán, \(n\) thường là số nguyên không âm hoặc số nguyên dương.

**Bước 2 — Chọn ngưỡng \(n_0\).** Chọn một ngưỡng giúp các bất đẳng thức đơn giản trở nên đúng. Ví dụ, khi \(n\geq 1\), ta có \(1\leq n\leq n^2\leq n^3\). Khi \(n\geq 2\), \(\log_2 n\geq 1\).

**Bước 3 — Chặn các thành phần.** Biến đổi \(f(n)\) để đưa nó về dạng không vượt quá một bội của \(g(n)\). Có thể chặn riêng từng số hạng rồi cộng lại.

**Bước 4 — Chọn \(c\) và kết luận.** Gom các hệ số thành một hằng số dương \(c\), sau đó ghi rõ bất đẳng thức đúng với mọi \(n\geq n_0\). Đây là phần xác nhận đầy đủ định nghĩa.

Không cần tìm \(c\) nhỏ nhất hoặc \(n_0\) nhỏ nhất. Chỉ cần tìm được một cặp hợp lệ.

## 4. Ví dụ chứng minh bằng hằng số và ngưỡng

### Ví dụ 1: Hàm tuyến tính cộng hằng số

Xét:

\[
f(n)=6n+20.
\]

Ta muốn chứng minh \(f(n)=O(n)\). Chọn \(n_0=10\). Với mọi \(n\geq 10\), ta có \(20\leq 2n\), nên:

\[
6n+20\leq 6n+2n=8n.
\]

Chọn \(c=8\). Cặp \(c=8,n_0=10\) thỏa định nghĩa, vì vậy:

\[
\boxed{6n+20=O(n).}
\]

Ta cũng có thể chọn một cặp khác, chẳng hạn \(c=26,n_0=1\), vì \(6n+20\leq 26n\) với mọi \(n\geq 1\). Một hàm có thể có nhiều cặp hằng số và ngưỡng hợp lệ.

### Ví dụ 2: Đa thức bậc hai

Xét:

\[
f(n)=5n^2+2n+9.
\]

Ta cần chứng minh \(f(n)=O(n^2)\). Với mọi \(n\geq 1\):

\[
2n\leq 2n^2,\qquad 9\leq 9n^2.
\]

Do đó:

\[
\begin{aligned}
5n^2+2n+9
&\leq 5n^2+2n^2+9n^2\\
&=16n^2.
\end{aligned}
\]

Chọn \(c=16,n_0=1\). Ta có:

\[
\boxed{5n^2+2n+9=O(n^2).}
\]

Đây là mẫu thường gặp: khi \(n\geq 1\), các số hạng bậc thấp hơn có thể được chặn bởi một bội của số hạng bậc cao nhất.

### Ví dụ 3: Hàm có logarit

Xét:

\[
f(n)=4n\log_2 n+3n,\qquad n\geq 2.
\]

Ta muốn chứng minh \(f(n)=O(n\log n)\). Vì \(n\geq 2\), ta có \(\log_2 n\geq 1\), suy ra:

\[
3n\leq 3n\log_2 n.
\]

Vậy:

\[
4n\log_2 n+3n\leq 7n\log_2 n.
\]

Chọn \(c=7,n_0=2\). Kết luận:

\[
\boxed{4n\log_2 n+3n=O(n\log n).}
\]

### Ví dụ 4: Hằng số cộng rất lớn

Xét:

\[
f(n)=1000n+10^9.
\]

Chọn \(n_0=10^9\). Với mọi \(n\geq n_0\), ta có \(10^9\leq n\), nên:

\[
1000n+10^9\leq 1000n+n=1001n.
\]

Chọn \(c=1001\). Do đó \(f(n)=O(n)\).

Ví dụ này cho thấy ngưỡng \(n_0\) có thể rất lớn. Ký hiệu tiệm cận mô tả hành vi khi kích thước đầu vào tiến tới lớn vô hạn; nó không đảm bảo cận đã chọn hữu ích cho mọi kích thước đầu vào thường gặp trong thực tế.

## 5. Liên hệ với việc đếm phép toán của thuật toán

Giả sử một chương trình có một vòng lặp lồng nhau và một vòng lặp đơn:

~~~text
for i = 1 to n:
    for j = 1 to n:
        thực hiện một thao tác có chi phí cố định

for k = 1 to n:
    thực hiện một thao tác có chi phí cố định
~~~

Vòng lặp lồng nhau thực hiện thao tác bên trong \(n\times n=n^2\) lần. Vòng lặp đơn thực hiện \(n\) lần. Nếu mỗi thao tác có chi phí cố định, ta có thể biểu diễn tổng chi phí dưới dạng:

\[
T(n)=a n^2+b n+d,
\]

trong đó \(a,b,d\geq 0\) là các hằng số phụ thuộc vào cách cài đặt và mô hình đếm.

Với \(n\geq 1\), ta có \(n\leq n^2\) và \(1\leq n^2\). Vì vậy:

\[
\begin{aligned}
T(n)&=a n^2+b n+d\\
&\leq a n^2+b n^2+d n^2\\
&=(a+b+d)n^2.
\end{aligned}
\]

Chọn \(c=a+b+d\) (nếu tổng này bằng \(0\), có thể chọn bất kỳ \(c>0\)) và \(n_0=1\). Ta kết luận \(T(n)=O(n^2)\).

Cùng cách lập luận có thể áp dụng cho bộ nhớ. Nếu \(S(n)\) là số ô nhớ tối đa cần dùng và ta chứng minh được \(S(n)\leq c n^2\) với mọi \(n\geq n_0\), thì \(S(n)=O(n^2)\). Cần nói rõ đang phân tích thời gian hay bộ nhớ, vì hai đại lượng có thể có tốc độ tăng trưởng khác nhau.

Khi dùng \(O\) cho thuật toán, hãy xác định thêm loại phân tích: trường hợp xấu nhất, trung bình hay tốt nhất. Ký hiệu \(O\) tự nó chỉ mô tả cận trên của hàm đã chọn; nó không tự xác định ta đang xét trường hợp nào.

## 6. Khi nào một cận trên không đúng?

Không phải cứ chọn hàm mốc tăng chậm hơn một chút là có thể tìm được hằng số \(c\) để chặn hàm cần xét.

Xét tuyên bố:

\[
n^2=O(n).
\]

Nếu tuyên bố đúng, phải tồn tại \(c>0,n_0\) sao cho:

\[
n^2\leq cn\quad\text{với mọi }n\geq n_0.
\]

Với \(n\geq 1\), chia hai vế cho \(n\) được \(n\leq c\). Nhưng \(n\) có thể lớn tùy ý. Ta luôn có thể chọn một số nguyên \(n\geq n_0\) và \(n>c\), khi đó bất đẳng thức không còn đúng. Mâu thuẫn với yêu cầu phải đúng cho mọi \(n\geq n_0\).

Vì thế:

\[
\boxed{n^2\notin O(n).}
\]

Một cách kiểm tra hữu ích là xét tỷ số \(f(n)/g(n)\) khi \(g(n)>0\). Nếu tỷ số tăng không bị chặn khi \(n\) tiến tới vô hạn, sẽ không có hằng số \(c\) nào thỏa định nghĩa. Ngược lại, nếu tỷ số bị chặn từ một ngưỡng trở đi, ta có thể dùng một cận trên của tỷ số làm \(c\).

## 7. Những hệ quả cần hiểu đúng

### Một hàm có thể có nhiều cận \(O\)

Với \(n\geq 1\), ta có \(n^2\leq n^3\leq n^4\). Vì vậy:

\[
n^2=O(n^2),\qquad n^2=O(n^3),\qquad n^2=O(n^4).
\]

Tất cả đều đúng, nhưng cung cấp mức thông tin khác nhau. \(O(n^2)\) là cận tăng trưởng chặt hơn các cận \(O(n^3)\) và \(O(n^4)\). Do đó, khi báo cáo độ phức tạp, hãy nêu cận trên hữu ích và chặt nhất mà phân tích chứng minh được.

### \(O(g(n))\) không có nghĩa là “bằng đúng \(g(n)\)”

Ký hiệu \(f(n)=O(g(n))\) không khẳng định \(f(n)\) có cùng tốc độ tăng trưởng với \(g(n)\). Ví dụ \(n=O(n^2)\), nhưng \(n^2\) không phải là \(O(n)\). Một cận trên có thể rộng hơn nhiều so với mức tăng trưởng thực tế.

Ba ký hiệu thường được dùng cùng nhau:

| Ký hiệu | Ý nghĩa trực quan | Điều kiện điển hình |
|---|---|---|
| \(O(g(n))\) | Cận trên tiệm cận | \(f(n)\leq c g(n)\) từ một ngưỡng trở đi |
| \(\Omega(g(n))\) | Cận dưới tiệm cận | \(f(n)\geq c g(n)\) từ một ngưỡng trở đi, với \(c>0\) |
| \(\Theta(g(n))\) | Cận trên và dưới cùng bậc | Tồn tại \(c_1,c_2>0\) sao cho \(c_1g(n)\leq f(n)\leq c_2g(n)\) từ một ngưỡng trở đi |

Ví dụ \(3n+5=\Theta(n)\), vì hàm này vừa có cận trên tuyến tính vừa có cận dưới tuyến tính khi \(n\) đủ lớn. Chỉ chứng minh \(3n+5=O(n)\) mới xác nhận cận trên; chưa đủ để kết luận \(\Theta(n)\).

### Đổi cơ số logarit không làm đổi bậc tiệm cận

Với các cơ số cố định \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Hệ số \(1/\log_b a\) là hằng số dương. Vì vậy, logarit ở các cơ số cố định khác nhau chỉ khác nhau một hệ số nhân và có cùng bậc \(O(\log n)\).

### Hằng số có thể phụ thuộc vào tham số cố định

Trong định nghĩa, \(c\) và \(n_0\) không được phụ thuộc vào \(n\). Tuy nhiên, chúng có thể phụ thuộc vào một tham số khác nếu bài toán tuyên bố tham số đó được giữ cố định. Chẳng hạn, khi phân tích một thuật toán theo \(n\) với số lượng luồng \(p\) được cố định, hằng số có thể phụ thuộc vào \(p\). Nếu \(p\) cũng tăng theo đầu vào, cần đưa \(p\) vào mô hình thay vì xem nó là hằng số.

## 8. Các lỗi thường gặp

**Chỉ kiểm tra một vài giá trị đầu vào.** Một bất đẳng thức đúng với \(n=1,2,3\) chưa chứng minh được nó đúng với mọi \(n\geq n_0\). Chứng minh phải bao phủ toàn bộ phần đuôi của miền xác định.

**Chọn \(c\) thay đổi theo \(n\).** Nếu mỗi đầu vào cần một hệ số khác nhau thì ta chưa tìm được hằng số trong định nghĩa. Hãy tìm một hệ số cố định dùng được cho tất cả \(n\geq n_0\).

**Quên nêu ngưỡng.** Khi dùng một bất đẳng thức chỉ đúng từ \(n\geq 2\) hoặc \(n\geq 10\), phải ghi rõ ngưỡng tương ứng. Không được áp dụng nó cho toàn bộ miền mà không kiểm tra.

**Nhầm cận trên với cận chặt.** Từ \(f(n)=O(n^3)\) không thể kết luận hàm thực sự tăng theo bậc ba. Muốn khẳng định cùng bậc, cần chứng minh thêm cận dưới để có \(\Theta(n^3)\).

**Bỏ qua đại lượng đang đo.** \(O(n^2)\) về số phép toán không tự động có nghĩa là bộ nhớ cũng là \(O(n^2)\). Hãy xây dựng và phân tích hàm riêng cho thời gian và bộ nhớ.

**Xem \(O\) là dự đoán thời gian chạy thực tế.** Ký hiệu này bỏ qua một phần thông tin về hằng số và các kích thước nhỏ. Hai thuật toán cùng \(O(n^2)\) vẫn có thể có thời gian chạy rất khác nhau trên máy thật do hằng số, cấu trúc dữ liệu, truy cập bộ nhớ, I/O và cách triển khai.

## 9. Bài tập tự kiểm tra

### Bài 1

Chứng minh \(7n+15=O(n)\).

**Gợi ý:** Với \(n\geq 1\), ta có \(15\leq 15n\). Có thể chọn \(c=22,n_0=1\).

### Bài 2

Chứng minh \(3n^3+9n^2+2=O(n^3)\).

**Gợi ý:** Với \(n\geq 1\), cả \(n^2\leq n^3\) và \(1\leq n^3\). Suy ra:

\[
3n^3+9n^2+2\leq 14n^3.
\]

Có thể chọn \(c=14,n_0=1\).

### Bài 3

Một bạn khẳng định \(4n^2+3n=O(n)\) vì có thể bỏ qua hệ số \(4\) và \(3\). Khẳng định này đúng hay sai?

**Đáp án:** Sai. Chia bất đẳng thức giả định \(4n^2+3n\leq cn\) cho \(n>0\) sẽ được \(4n+3\leq c\). Vế trái tăng không giới hạn, nên không tồn tại hằng số \(c\) thỏa mãn với mọi \(n\) đủ lớn. Hàm này thuộc \(O(n^2)\), không thuộc \(O(n)\).

### Bài 4

Với \(f(n)=n+100\), hãy tìm một cặp \(c,n_0\) để chứng minh \(f(n)=O(n)\). Có bắt buộc phải tìm cặp nhỏ nhất không?

**Đáp án:** Chọn \(n_0=1,c=101\). Khi \(n\geq 1\), ta có \(100\leq 100n\), nên \(n+100\leq 101n\). Không cần tìm cặp nhỏ nhất; chỉ cần một cặp hợp lệ.

## 10. Quy trình kiểm tra nhanh một lời khẳng định \(O\)

Khi gặp lời khẳng định \(f(n)=O(g(n))\), hãy tự hỏi:

1. \(f(n)\) và \(g(n)\) đã được xác định rõ chưa? \(n\) đo kích thước nào?
2. \(g(n)\) có dương từ một ngưỡng nào đó trở đi không?
3. Có thể chọn một hằng số \(c>0\) độc lập với \(n\) không?
4. Có một ngưỡng \(n_0\) sao cho bất đẳng thức đúng với mọi \(n\geq n_0\) không?
5. Kết luận đang nêu là cận trên \(O\), hay đã có đủ chứng minh cho cận chặt \(\Theta\)?

Định nghĩa bằng \(c\) và \(n_0\) là nền tảng để phân tích ký hiệu tiệm cận. Khi có thể biến một biểu thức chi phí thành bất đẳng thức đúng từ một ngưỡng cố định trở đi, ta đã chứng minh được cận trên \(O\) một cách hình thức và có thể sử dụng nó để so sánh mức tăng trưởng của thuật toán.
