# Ký hiệu o, ω và tăng trưởng nhỏ hơn hoặc lớn hơn nghiêm ngặt

Khi phân tích thuật toán, hai hàm có thể cùng thuộc một bậc tiệm cận nhưng vẫn khác nhau về tốc độ tăng trưởng. Chẳng hạn, \(n^2\) và \(7n^2+4n\) cùng thuộc \(\Theta(n^2)\), trong khi \(n\log n\) tăng chậm hơn \(n^2\) theo một nghĩa mạnh hơn việc chỉ nói nó có cận trên \(O(n^2)\). Để diễn đạt sự khác biệt nghiêm ngặt này, ta dùng ký hiệu \(o\) và \(\omega\).

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, các ký hiệu tiệm cận giúp mô tả thời gian, bộ nhớ, số phép toán và những tài nguyên khác theo kích thước đầu vào. Bài học này tập trung vào định nghĩa định lượng của \(o\) và \(\omega\), mối liên hệ với \(O\), \(\Omega\), \(\Theta\), cách dùng giới hạn tỉ số để chứng minh, và cách diễn giải kết quả khi so sánh thuật toán.

## 1. Ôn lại các hàm chi phí và miền xét

Gọi \(f(n)\) và \(g(n)\) là hai hàm mô tả chi phí theo kích thước đầu vào \(n\). Ví dụ:

- \(f(n)\) có thể là số phép so sánh của thuật toán A.
- \(g(n)\) có thể là số phép so sánh của thuật toán B.
- Một hàm có thể biểu diễn bộ nhớ phụ, số lần truyền khối I/O hoặc tổng số phép toán.

Trong phần lớn phân tích thuật toán, \(n\) là số nguyên không âm và ta quan tâm đến hành vi khi \(n\to\infty\). Các hàm chi phí thường không âm. Để dùng tỉ số \(f(n)/g(n)\), ta giả sử \(g(n)>0\) từ một chỉ số đủ lớn trở đi. Những giá trị nhỏ ban đầu không làm thay đổi quan hệ tiệm cận.

Ta cũng cần so sánh các hàm trên cùng một tham số và cùng một mô hình chi phí. Chẳng hạn, không thể trực tiếp kết luận thuật toán A tốt hơn B chỉ từ \(o\) nếu \(f\) đếm phép toán từ máy còn \(g\) đếm byte truyền qua mạng. Trước hết phải xác định cùng một đại lượng cần so sánh.

## 2. Ký hiệu \(o\): tăng trưởng nhỏ hơn nghiêm ngặt

Với hai hàm không âm từ một chỉ số đủ lớn và \(g(n)>0\) trên miền đó, ta nói:

\[
f(n)=o(g(n))
\]

nếu với **mọi** hằng số \(c>0\), tồn tại một chỉ số \(n_0\) sao cho:

\[
0\le f(n)<c\,g(n)
\qquad\text{với mọi }n\ge n_0.
\]

Điểm quan trọng là mệnh đề phải đúng với mọi \(c>0\), dù \(c\) nhỏ đến đâu. Khi \(n\) đủ lớn, \(f(n)\) cuối cùng nhỏ hơn mọi bội dương cố định của \(g(n)\).

Nói cách khác, tỉ số \(f(n)/g(n)\) tiến về 0:

\[
f(n)=o(g(n))
\quad\Longleftrightarrow\quad
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0,
\]

khi giới hạn tỉ số được xét với các điều kiện dương đã nêu.

### 2.1. Ý nghĩa trực quan

Nếu \(f(n)=o(g(n))\), thì khi kích thước đầu vào đủ lớn, \(g(n)\) vượt \(f(n)\) theo một hệ số không bị giới hạn bởi bất kỳ hằng số cố định nào. Không chỉ là \(g\) lớn hơn \(f\) một chút; tỉ lệ \(f/g\) còn tiến về 0.

Ví dụ:

\[
n=o(n\log n),
\]

vì:

\[
\frac{n}{n\log n}=\frac1{\log n}\longrightarrow0.
\]

Tương tự:

\[
n\log n=o(n^2),
\]

vì:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\longrightarrow0.
\]

### 2.2. Không có nghĩa là nhỏ hơn tại mọi đầu vào

Ký hiệu \(o\) là quan hệ tiệm cận. Nó không yêu cầu \(f(n)<g(n)\) ở mọi giá trị \(n\). Chẳng hạn, một số hạng đầu của \(f\) có thể lớn hơn \(g\); miễn là từ một ngưỡng thích hợp, tỉ số \(f/g\) tiến về 0.

Ví dụ:

\[
f(n)=1000n,\qquad g(n)=n^2.
\]

Với các giá trị \(n\) nhỏ hơn 1000, \(f(n)\) có thể lớn hơn \(g(n)\). Tuy nhiên:

\[
\frac{f(n)}{g(n)}=\frac{1000}{n}\longrightarrow0,
\]

nên \(1000n=o(n^2)\).

## 3. Ký hiệu \(\omega\): tăng trưởng lớn hơn nghiêm ngặt

Ký hiệu \(\omega\) là đối ngẫu của \(o\). Với hai hàm không âm từ một chỉ số đủ lớn và \(g(n)>0\), ta nói:

\[
f(n)=\omega(g(n))
\]

nếu với **mọi** hằng số \(c>0\), tồn tại \(n_0\) sao cho:

\[
f(n)>c\,g(n)
\qquad\text{với mọi }n\ge n_0.
\]

Điều đó có nghĩa là \(f(n)\) cuối cùng lớn hơn mọi bội dương cố định của \(g(n)\). Khi giới hạn tỉ số tồn tại, định nghĩa tương đương với:

\[
f(n)=\omega(g(n))
\quad\Longleftrightarrow\quad
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty.
\]

Ví dụ:

\[
n^2=\omega(n\log n),
\]

vì:

\[
\frac{n^2}{n\log n}=\frac{n}{\log n}\longrightarrow+\infty.
\]

Một ví dụ khác:

\[
2^n=\omega(n^k)
\]

với mọi hằng số \(k>0\), vì hàm mũ tăng nhanh hơn mọi đa thức có bậc cố định.

### 3.1. Ý nghĩa trực quan

Nếu \(f(n)=\omega(g(n))\), thì \(f\) tăng nhanh hơn \(g\) theo nghĩa tỉ số \(f/g\) không chỉ lớn hơn một hằng số; nó còn vượt mọi hằng số cố định khi \(n\) đủ lớn.

Ví dụ, \(n^3=\omega(n^2)\) vì:

\[
\frac{n^3}{n^2}=n\longrightarrow+\infty.
\]

Ngược lại, \(n^2=o(n^3)\). Hai phát biểu mô tả cùng một quan hệ nhưng đổi vị trí hai hàm.

## 4. Quan hệ đối ngẫu giữa \(o\) và \(\omega\)

Với các hàm không âm và mẫu số dương từ một chỉ số đủ lớn:

\[
f(n)=o(g(n))
\quad\Longleftrightarrow\quad
g(n)=\omega(f(n)).
\]

Điều này xuất phát trực tiếp từ việc:

\[
\frac{f(n)}{g(n)}\to0
\quad\Longleftrightarrow\quad
\frac{g(n)}{f(n)}\to+\infty,
\]

khi các mẫu số tương ứng dương.

Ví dụ, từ \(n\log n=o(n^2)\), ta cũng có:

\[
n^2=\omega(n\log n).
\]

Quan hệ đối ngẫu giúp kiểm tra chiều của ký hiệu. Nếu muốn diễn đạt \(f\) tăng chậm hơn \(g\), viết \(f=o(g)\); nếu muốn diễn đạt \(f\) tăng nhanh hơn \(g\), viết \(f=\omega(g)\).

## 5. So sánh \(o\), \(\omega\) với \(O\), \(\Omega\), \(\Theta\)

Các ký hiệu này có liên hệ nhưng không thể thay thế tùy ý cho nhau.

| Ký hiệu | Điều kiện tỉ số khi giới hạn tồn tại | Ý nghĩa |
|---|---|---|
| \(f=O(g)\) | \(f/g\) bị chặn trên | \(f\) có cận trên theo bội hằng số của \(g\) |
| \(f=\Omega(g)\) | \(f/g\) bị chặn dưới bởi hằng số dương | \(f\) có cận dưới theo \(g\) |
| \(f=\Theta(g)\) | \(f/g\) bị chặn trên và dưới bởi hằng số dương | Cùng bậc tăng trưởng |
| \(f=o(g)\) | \(f/g\to0\) | \(f\) nhỏ hơn \(g\) nghiêm ngặt về tiệm cận |
| \(f=\omega(g)\) | \(f/g\to+\infty\) | \(f\) lớn hơn \(g\) nghiêm ngặt về tiệm cận |

Các hệ quả quan trọng:

- \(f=o(g)\) kéo theo \(f=O(g)\).
- \(f=\omega(g)\) kéo theo \(f=\Omega(g)\).
- Nếu \(f=\Theta(g)\), thì \(f\) không thể là \(o(g)\) hoặc \(\omega(g)\).
- \(f=O(g)\) không đủ để kết luận \(f=o(g)\).
- \(f=\Omega(g)\) không đủ để kết luận \(f=\omega(g)\).

Ví dụ \(3n+5=O(n)\), nhưng không phải \(o(n)\), vì:

\[
\frac{3n+5}{n}=3+\frac5n\longrightarrow3.
\]

Tỉ số tiến đến hằng số dương nên hai hàm cùng bậc \(\Theta(n)\).

Tương tự, \(n^2+4n=\Omega(n^2)\), nhưng không phải \(\omega(n^2)\), vì tỉ số với \(n^2\) tiến đến 1.

## 6. Dùng giới hạn tỉ số để chứng minh

Khi các hàm dương từ một điểm trở đi, giới hạn tỉ số là cách nhanh nhất để chứng minh \(o\) hoặc \(\omega\).

Quy trình:

1. Chọn đúng tỉ số \(f(n)/g(n)\).
2. Rút gọn đại số hoặc chia cho thành phần chi phối.
3. Tính giới hạn khi \(n\to\infty\).
4. Nếu giới hạn bằng 0, kết luận \(f=o(g)\).
5. Nếu giới hạn bằng \(+\infty\), kết luận \(f=\omega(g)\).
6. Nếu giới hạn là hằng số dương hữu hạn, kết luận \(f=\Theta(g)\).

### 6.1. Ví dụ: \(n\log n\) và \(n^{3/2}\)

Xét:

\[
\frac{n\log n}{n^{3/2}}
=\frac{\log n}{\sqrt n}.
\]

Ta biết logarit tăng chậm hơn mọi lũy thừa dương, do đó:

\[
\lim_{n\to\infty}\frac{\log n}{\sqrt n}=0.
\]

Suy ra:

\[
n\log n=o(n^{3/2}).
\]

### 6.2. Ví dụ: \(n^2+10n\) và \(n^2\)

Xét:

\[
\lim_{n\to\infty}\frac{n^2+10n}{n^2}
=\lim_{n\to\infty}\left(1+\frac{10}{n}\right)=1.
\]

Giới hạn là hằng số dương, nên:

\[
n^2+10n=\Theta(n^2).
\]

Không thể dùng \(o\) hoặc \(\omega\) để mô tả cặp hàm này.

### 6.3. Ví dụ: \(3^n\) và \(n!\)

Ta có:

\[
\frac{3^n}{n!}
=\frac{3}{n}\cdot\frac{3^{n-1}}{(n-1)!}.
\]

Đặt \(a_n=3^n/n!\). Khi đó:

\[
\frac{a_{n+1}}{a_n}=\frac{3}{n+1}\longrightarrow0.
\]

Từ một chỉ số đủ lớn, tỉ số liên tiếp nhỏ hơn một hằng số \(q<1\), nên \(a_n\to0\). Do đó:

\[
3^n=o(n!).
\]

Ví dụ này cho thấy có thể dùng tỉ số liên tiếp để chứng minh tỉ số ban đầu tiến về 0, nếu ta thiết lập được một cận hình học cho các số hạng sau một ngưỡng.

## 7. Chứng minh trực tiếp từ định nghĩa

Không phải lúc nào cũng cần tính giới hạn. Ta có thể chứng minh trực tiếp bằng bất đẳng thức và lượng từ trong định nghĩa.

### 7.1. Chứng minh \(n=o(n^2)\)

Ta cần chứng minh với mọi \(c>0\), tồn tại \(n_0\) sao cho:

\[
n<c n^2\quad\text{với mọi }n\ge n_0.
\]

Với \(n>0\), bất đẳng thức tương đương:

\[
1<cn.
\]

Chọn \(n_0=\lfloor1/c\rfloor+1\). Khi \(n\ge n_0\), ta có \(cn>1\), nên \(n<cn^2\). Vì điều này đúng với mọi \(c>0\), suy ra:

\[
n=o(n^2).
\]

### 7.2. Chứng minh \(n^2=\omega(n)\)

Theo định nghĩa, với mọi \(c>0\), cần tìm \(n_0\) sao cho:

\[
n^2>cn\quad\text{với mọi }n\ge n_0.
\]

Với \(n>0\), điều này tương đương \(n>c\). Chọn \(n_0=\lfloor c\rfloor+1\). Vậy:

\[
n^2=\omega(n).
\]

Hai chứng minh cho thấy ký hiệu nhỏ và lớn nghiêm ngặt là các mệnh đề định lượng. Cần tìm ngưỡng \(n_0\) phụ thuộc vào hằng số \(c\), chứ không chỉ đưa ra vài giá trị thử.

## 8. Các tính chất đại số

Giả sử các hàm được xét không âm từ một chỉ số đủ lớn và các điều kiện dương cần thiết đều thỏa mãn.

### 8.1. Tính bắc cầu

Nếu:

\[
f=o(g)\quad\text{và}\quad g=o(h),
\]

thì:

\[
f=o(h).
\]

Thật vậy:

\[
\frac{f}{h}=\frac{f}{g}\cdot\frac{g}{h}.
\]

Cả hai thừa số đều tiến về 0, nên tích tiến về 0. Tương tự, nếu \(f=\omega(g)\) và \(g=\omega(h)\), thì \(f=\omega(h)\).

### 8.2. Nhân với hằng số dương

Với hằng số \(c>0\):

\[
f=o(g)\Longleftrightarrow cf=o(g),
\]

và:

\[
f=\omega(g)\Longleftrightarrow cf=\omega(g).
\]

Hệ số hằng dương không làm thay đổi tốc độ tăng nghiêm ngặt.

### 8.3. Cộng một thành phần nhỏ hơn

Nếu \(f=o(g)\), thì:

\[
f+g=\Theta(g),
\]

với \(g\) dương từ một điểm trở đi. Vì \(f/g\to0\), ta có:

\[
\frac{f+g}{g}=\frac fg+1\longrightarrow1.
\]

Ví dụ:

\[
n\log n+n^2=\Theta(n^2).
\]

### 8.4. Tích

Nếu \(f=o(g)\) và \(p=O(q)\), với các hàm không âm, thì:

\[
fp=o(gq).
\]

Điều này theo từ:

\[
\frac{fp}{gq}=\frac fg\cdot\frac pq,
\]

trong đó thừa số thứ nhất tiến về 0 và thừa số thứ hai bị chặn trên.

### 8.5. Cộng nhiều thành phần

Với một số hữu hạn các hàm không âm, nếu mỗi \(f_i=o(g)\), thì:

\[
\sum_{i=1}^{k}f_i=o(g),
\]

vì số lượng thành phần \(k\) là hằng số. Nếu số thành phần tăng theo \(n\), không thể áp dụng kết luận này mà không phân tích thêm tốc độ tăng của số lượng thành phần.

## 9. Không phải mọi cặp hàm đều so sánh được bằng \(o\) hoặc \(\omega\)

Hai hàm có thể dao động khiến tỉ số không tiến về 0, cũng không tiến về vô cực, và cũng không bị chặn trên lẫn dưới bởi các hằng số dương theo cách tạo ra \(\Theta\).

Xét:

\[
f(n)=
\begin{cases}
n^2,&n\text{ chẵn},\\
n,&n\text{ lẻ},
\end{cases}
\qquad
g(n)=n^{3/2}.
\]

Khi \(n\) chẵn:

\[
\frac{f(n)}{g(n)}=\sqrt n\longrightarrow+\infty.
\]

Khi \(n\) lẻ:

\[
\frac{f(n)}{g(n)}=\frac1{\sqrt n}\longrightarrow0.
\]

Do đó tỉ số không tiến về 0 và cũng không tiến về \(+\infty\). Ta không có \(f=o(g)\), cũng không có \(f=\omega(g)\). Đồng thời, tỉ số không bị chặn trên và không bị chặn dưới bởi một hằng số dương, nên \(f\) và \(g\) cũng không thuộc cùng bậc \(\Theta\).

Ví dụ này nhắc rằng \(o\) và \(\omega\) không tạo thành một phép phân loại đầy đủ cho mọi cặp hàm. Khi có dao động, cần xét các cận \(O\), \(\Omega\), các dãy con hoặc giới hạn trên và giới hạn dưới.

## 10. Ứng dụng khi so sánh thuật toán

### 10.1. So sánh hai thuật toán sắp xếp

Giả sử thuật toán A có số phép so sánh \(T_A(n)=\Theta(n\log n)\), còn thuật toán B có \(T_B(n)=\Theta(n^2)\). Ta có:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\longrightarrow0.
\]

Vì vậy:

\[
T_A(n)=o(T_B(n))
\]

nếu các hàm đại diện có cận tiệm cận tương ứng. Điều này nói rằng số phép so sánh của A nhỏ hơn B theo nghĩa nghiêm ngặt khi \(n\) đủ lớn.

Kết luận không bảo đảm A chạy nhanh hơn ở mọi kích thước thực tế. Hằng số cài đặt, truy cập bộ nhớ, tính ổn định, phân phối dữ liệu và I/O có thể làm kết quả đo ở đầu vào nhỏ khác dự đoán tiệm cận.

### 10.2. So sánh thuật toán tuyến tính và gần tuyến tính

Ta có:

\[
n=o(n\log n).
\]

Do đó, một thuật toán tuyến tính có tốc độ tăng số bước nhỏ hơn nghiêm ngặt một thuật toán \(n\log n\), nếu cả hai cùng dùng một mô hình phép toán. Tuy nhiên, thuật toán \(n\log n\) có thể cần bộ nhớ ít hơn hoặc có khả năng truy cập dữ liệu tuần tự tốt hơn. Cần xác định tài nguyên đang được tối ưu.

### 10.3. So sánh thuật toán đa thức và hàm mũ

Với mọi hằng số \(k>0\), \(c>1\):

\[
n^k=o(c^n).
\]

Điều này giải thích vì sao thuật toán đa thức thường mở rộng tốt hơn thuật toán hàm mũ khi kích thước đầu vào lớn. Tuy vậy, bậc đa thức và hệ số vẫn quan trọng: \(n^{20}\) có thể không khả thi ở kích thước vừa phải, trong khi \(1.01^n\) có thể hữu dụng cho một miền nhỏ.

### 10.4. Không trộn lẫn các tài nguyên

Giả sử thuật toán A có thời gian \(o\) của B nhưng bộ nhớ của A lại là \(\omega\) của B. Ta không thể kết luận A tốt hơn B một cách tuyệt đối. Cần xem giới hạn hệ thống:

- Nếu thời gian là nút thắt và RAM còn dư, A có thể phù hợp.
- Nếu bộ nhớ bị giới hạn, B có thể là lựa chọn thực tế hơn.
- Nếu dữ liệu nằm ngoài RAM, số lần đọc ghi và lượng dữ liệu truyền có thể chi phối cả hai.
- Với thuật toán song song, tổng công việc, span và giao tiếp cần được phân tích riêng.

## 11. Phân biệt tăng trưởng nghiêm ngặt với cận trường hợp

Ký hiệu \(o\) và \(\omega\) mô tả quan hệ giữa các hàm. Chúng không tự xác định hàm đó là trường hợp tốt nhất, xấu nhất, trung bình hay kỳ vọng.

Ví dụ, nếu \(T_{\mathrm{worst}}(n)\) là thời gian xấu nhất của A và \(T_{\mathrm{avg}}(n)\) là thời gian trung bình của B, việc chứng minh:

\[
T_{\mathrm{avg}}(n)=o(T_{\mathrm{worst}}(n))
\]

không tạo ra so sánh công bằng giữa hai thuật toán. Ta đang so sánh hai đại lượng được xác định theo những cách khác nhau.

Trước khi dùng ký hiệu, hãy xác định:

1. Cùng một bài toán và cùng một kích thước đầu vào.
2. Cùng mô hình tính toán và đơn vị chi phí.
3. Cùng loại phân tích, chẳng hạn trường hợp xấu nhất với trường hợp xấu nhất.
4. Cùng loại tài nguyên, chẳng hạn thời gian với thời gian hoặc bộ nhớ với bộ nhớ.

Khi các điều kiện này được giữ nhất quán, quan hệ \(o\) hoặc \(\omega\) mới có ý nghĩa trong việc so sánh.

## 12. Những lỗi thường gặp

- **Nhầm \(o\) với \(O\).** \(O\) chỉ yêu cầu một cận trên theo hệ số hằng; \(o\) yêu cầu tỉ số tiến về 0.
- **Nhầm \(\omega\) với \(\Omega\).** \(\Omega\) cho cận dưới theo hệ số hằng; \(\omega\) yêu cầu tỉ số tiến đến vô cực.
- **Đọc sai chiều tỉ số.** Muốn chứng minh \(f=o(g)\), xét \(f/g\), không phải \(g/f\).
- **Cho rằng \(f=o(g)\) nghĩa là \(f(n)<g(n)\) với mọi \(n\).** Kết luận chỉ cần đúng từ một ngưỡng đủ lớn và theo mọi bội hằng số.
- **Dùng giới hạn bằng hằng số dương để kết luận \(o\) hoặc \(\omega\).** Giới hạn đó chỉ cho quan hệ \(\Theta\).
- **Cho rằng mọi cặp hàm đều so sánh được.** Các hàm dao động có thể không thuộc quan hệ \(o\), \(\omega\) hoặc \(\Theta\) với nhau.
- **Bỏ qua điều kiện dương của mẫu.** Cần bảo đảm mẫu số dương từ một chỉ số đủ lớn khi dùng tỉ số.
- **So sánh hai loại tài nguyên hoặc hai trường hợp phân tích khác nhau.** Kết luận khi đó không trả lời câu hỏi về hiệu quả cùng loại.
- **Suy ra thời gian thực từ thứ bậc tiệm cận.** Ký hiệu không chứa thông tin về hằng số, phần cứng, I/O và chi phí triển khai.

## 13. Tự kiểm tra

**Câu 1.** Nếu \(\lim_{n\to\infty}f(n)/g(n)=0\), ta kết luận được gì?

**Đáp án:** \(f(n)=o(g(n))\), và do đó \(f(n)=O(g(n))\), với các điều kiện miền và dấu phù hợp.

**Câu 2.** Nếu \(\lim f(n)/g(n)=7\), có thể kết luận \(f=o(g)\) không?

**Đáp án:** Không. Giới hạn là hằng số dương hữu hạn, nên \(f=\Theta(g)\).

**Câu 3.** Viết quan hệ đối ngẫu của \(n\log n=o(n^2)\).

**Đáp án:** \(n^2=\omega(n\log n)\).

**Câu 4.** Vì sao \(1000n=o(n^2)\) dù \(1000n\) có thể lớn hơn \(n^2\) với một số giá trị nhỏ?

**Đáp án:** Vì \(1000n/n^2=1000/n\to0\). Quan hệ \(o\) chỉ yêu cầu bất đẳng thức theo mọi hệ số dương từ một ngưỡng đủ lớn.

**Câu 5.** Nếu \(f=O(g)\) và \(g=O(f)\), có thể kết luận \(f=o(g)\) không?

**Đáp án:** Không. Hai cận này cho \(f=\Theta(g)\); tỉ số có thể tiến đến một hằng số dương.

**Câu 6.** Hai hàm có tỉ số dao động giữa gần 0 và rất lớn theo các dãy con. Có nhất thiết một hàm là \(o\) của hàm kia không?

**Đáp án:** Không. Cần kiểm tra giới hạn và các cận trực tiếp. Hai hàm có thể không so sánh được bằng \(o\), \(\omega\) hoặc \(\Theta\).

---

Ký hiệu \(o\) và \(\omega\) diễn đạt hai quan hệ tăng trưởng nghiêm ngặt: một hàm nhỏ hơn mọi bội hằng số của hàm kia, hoặc lớn hơn mọi bội hằng số của nó khi đầu vào đủ lớn. Hãy bắt đầu từ định nghĩa lượng từ, dùng giới hạn tỉ số khi phù hợp và giữ nhất quán mô hình chi phí. Nhờ đó, ta có thể phân biệt rõ các thuật toán cùng có cận trên nhưng khác nhau về tốc độ tăng trưởng thực sự.
