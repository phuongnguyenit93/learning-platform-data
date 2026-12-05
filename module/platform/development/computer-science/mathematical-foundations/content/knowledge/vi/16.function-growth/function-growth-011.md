# Chứng minh cận từ định nghĩa thay vì chỉ so vài giá trị

Khi phân tích tốc độ tăng của hàm hoặc độ phức tạp thuật toán, ta thường muốn biết một hàm có bị chặn trên, bị chặn dưới hay có cùng bậc tăng với một hàm chuẩn hay không. Các ký hiệu \(O\), \(\Omega\) và \(\Theta\) diễn đạt những quan hệ đó. Tuy nhiên, việc nhìn vài giá trị đầu rồi kết luận một hàm tăng nhanh hơn hàm khác không phải là chứng minh.

Một cận tiệm cận là một phát biểu về **mọi đầu vào đủ lớn**. Để chứng minh, ta phải tìm được các hằng số và một ngưỡng sao cho bất đẳng thức đúng với tất cả chỉ số từ ngưỡng trở đi. Đây là nội dung cốt lõi của định nghĩa Big-O, Big-Omega và Big-Theta.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Người học cần rèn khả năng lập luận về tính đúng đắn và phân tích tăng trưởng thuật toán. Sau bài học, người học có thể:

- Phát biểu chính xác định nghĩa \(O\), \(\Omega\) và \(\Theta\) bằng lượng từ, hằng số và ngưỡng.
- Phân biệt một quan sát thực nghiệm với một chứng minh tiệm cận.
- Chọn hằng số \(c\) và ngưỡng \(n_0\) để chứng minh một cận.
- Biến đổi biểu thức thành bất đẳng thức đúng với mọi \(n\geq n_0\).
- Chứng minh một cận không đúng bằng phản chứng hoặc chọn đầu vào đủ lớn.
- Kết hợp cận trên và cận dưới để chứng minh cận chặt.
- Áp dụng các kỹ thuật này khi phân tích số phép toán của thuật toán.

## 1. Cận tiệm cận nói về phần đuôi của hàm

Trong bài học, xét các hàm trên số nguyên dương:

\[
f,g:\mathbb{N}_{>0}\to\mathbb{R}_{\geq0}.
\]

Giá trị \(f(n)\) có thể biểu diễn thời gian chạy, bộ nhớ sử dụng hoặc một đại lượng phụ thuộc kích thước đầu vào \(n\). Hàm \(g(n)\) là hàm chuẩn dùng để so sánh, chẳng hạn \(1\), \(\log n\), \(n\), \(n\log n\), \(n^2\) hoặc \(2^n\).

Khi nói đến tăng trưởng tiệm cận, ta quan tâm đến hành vi khi \(n\) đủ lớn. Một số giá trị nhỏ có thể khác biệt đáng kể nhưng không làm thay đổi quan hệ tiệm cận nếu sau một ngưỡng, bất đẳng thức cần thiết luôn đúng.

Ví dụ, hai hàm:

\[
f(n)=n^2+100n,\qquad g(n)=n^2
\]

có giá trị khác nhau ở mọi \(n>0\), nhưng phần \(100n\) có thể được chặn bởi một hằng số nhân với \(n^2\) khi \(n\geq1\). Vì thế, hai hàm có cùng bậc tăng theo nghĩa \(\Theta\).

### 1.1. Hằng số và ngưỡng

Một chứng minh cận tiệm cận thường phải xác định:

- \(c>0\): hằng số nhân trong bất đẳng thức.
- \(n_0\geq1\): ngưỡng bắt đầu từ đó bất đẳng thức đúng.
- Điều kiện: bất đẳng thức phải đúng với **mọi** \(n\geq n_0\).

Hằng số \(c\) và ngưỡng \(n_0\) có thể phụ thuộc vào hai hàm đang xét, nhưng không được thay đổi theo \(n\). Nếu mỗi giá trị \(n\) cần một hằng số khác nhau thì chưa đáp ứng định nghĩa.

Không cần tìm hằng số nhỏ nhất hay ngưỡng nhỏ nhất. Chỉ cần tìm một cặp hợp lệ và chứng minh bất đẳng thức đúng từ ngưỡng đó trở đi.

### 1.2. Vì sao vài giá trị không đủ?

Giả sử ta kiểm tra hai hàm ở \(n=1,2,3,4,5\) và thấy \(f(n)\leq g(n)\). Điều này chỉ chứng minh bất đẳng thức tại năm đầu vào đó.

Có thể xây dựng một hàm trùng với \(f(n)\) trên toàn bộ các giá trị đã kiểm tra, nhưng tăng nhanh hơn \(g(n)\) sau đó. Chẳng hạn:

\[
h(n)=
\begin{cases}
n,&1\leq n\leq100,\\
n^2,&n>100.
\end{cases}
\]

Trong 100 giá trị đầu, \(h(n)=n\). Nếu chỉ quan sát các giá trị đó, ta có thể nhầm rằng \(h\) tăng tuyến tính. Nhưng từ \(n>100\), hàm bằng \(n^2\).

Một bảng số liệu có thể giúp hình thành giả thuyết, tìm mẫu và kiểm tra tính toán. Nó không thay thế được việc chứng minh bất đẳng thức cho mọi \(n\) đủ lớn.

## 2. Định nghĩa Big-O: cận trên

Cho \(f,g\) là các hàm không âm trên các số nguyên dương và \(g(n)>0\) khi \(n\) đủ lớn. Ta nói:

\[
\boxed{f\in O(g)}
\]

nếu tồn tại các hằng số \(c>0\) và \(n_0\geq1\) sao cho:

\[
\boxed{
0\leq f(n)\leq c\,g(n)
\quad\text{với mọi }n\geq n_0.
}
\]

Big-O biểu thị một **cận trên tiệm cận**: từ một ngưỡng nào đó, \(f(n)\) không vượt quá một hằng số nhân với \(g(n)\).

Cách viết \(f(n)=O(g(n))\) thường được dùng như cách viết tắt, nhưng về mặt tập hợp, \(O(g)\) là tập các hàm được chặn trên bởi một hằng số nhân với \(g\).

### 2.1. Đọc đúng lượng từ

Định nghĩa có dạng:

\[
\exists c>0\;\exists n_0\geq1\;
\forall n\geq n_0:
f(n)\leq c\,g(n).
\]

Thứ tự lượng từ rất quan trọng:

- Ta được quyền chọn một hằng số \(c\).
- Ta được quyền chọn một ngưỡng \(n_0\).
- Sau khi chọn, bất đẳng thức phải đúng cho mọi \(n\) từ ngưỡng trở đi.

Không được chọn \(c\) tùy theo từng \(n\), và không được chỉ kiểm tra một số hữu hạn giá trị.

### 2.2. Ví dụ đơn giản: chứng minh \(3n+5\in O(n)\)

Ta cần tìm \(c>0,n_0\) sao cho:

\[
3n+5\leq cn
\]

với mọi \(n\geq n_0\).

Với \(n\geq1\), ta có \(5\leq5n\). Do đó:

\[
3n+5\leq3n+5n=8n.
\]

Chọn:

\[
c=8,\qquad n_0=1.
\]

Vì bất đẳng thức đúng với mọi \(n\geq1\), theo định nghĩa:

\[
\boxed{3n+5\in O(n).}
\]

Ta không cần chứng minh bằng cách lập bảng giá trị của \(n\). Bất đẳng thức \(5\leq5n\) áp dụng đồng thời cho mọi số nguyên \(n\geq1\).

### 2.3. Ví dụ đa thức: chứng minh \(4n^2+7n+9\in O(n^2)\)

Với \(n\geq1\):

\[
n\leq n^2,\qquad 1\leq n^2.
\]

Nhân các bất đẳng thức với hệ số dương rồi cộng lại:

\[
\begin{aligned}
4n^2+7n+9
&\leq4n^2+7n^2+9n^2\\
&=20n^2.
\end{aligned}
\]

Chọn \(c=20\), \(n_0=1\). Ta có:

\[
0\leq4n^2+7n+9\leq20n^2
\]

với mọi \(n\geq1\). Vì vậy:

\[
\boxed{4n^2+7n+9\in O(n^2).}
\]

Đây là kỹ thuật thường dùng với đa thức: khi \(n\geq1\), mọi lũy thừa thấp hơn \(n^k\) đều không vượt quá \(n^k\).

### 2.4. Cận trên không cần chặt nhất

Từ ví dụ trên, ta cũng có thể chứng minh:

\[
4n^2+7n+9\in O(n^3)
\]

vì \(n^2\leq n^3\), \(n\leq n^3\) và \(1\leq n^3\) khi \(n\geq1\). Nhưng \(O(n^3)\) là cận lỏng hơn \(O(n^2)\).

Big-O chỉ yêu cầu một cận trên hợp lệ. Trong phân tích thuật toán, ta thường muốn tìm cận có bậc tăng nhỏ nhất có thể chứng minh, nhưng điều đó là mục tiêu mô tả tốt hơn chứ không phải điều kiện trong định nghĩa.

## 3. Định nghĩa Big-Omega: cận dưới

Ta nói:

\[
\boxed{f\in\Omega(g)}
\]

nếu tồn tại các hằng số \(c>0\) và \(n_0\geq1\) sao cho:

\[
\boxed{
0\leq c\,g(n)\leq f(n)
\quad\text{với mọi }n\geq n_0.
}
\]

Big-Omega biểu thị một **cận dưới tiệm cận**: từ một ngưỡng nào đó, \(f(n)\) ít nhất bằng một hằng số dương nhân với \(g(n)\).

Dạng lượng từ:

\[
\exists c>0\;\exists n_0\geq1\;
\forall n\geq n_0:
c\,g(n)\leq f(n).
\]

### 3.1. Ví dụ: chứng minh \(5n^2+3n+2\in\Omega(n^2)\)

Với \(n\geq1\), các số hạng \(3n\) và 2 đều không âm. Do đó:

\[
5n^2+3n+2\geq5n^2.
\]

Chọn:

\[
c=5,\qquad n_0=1.
\]

Ta có:

\[
5n^2\leq5n^2+3n+2
\]

với mọi \(n\geq1\). Vậy:

\[
\boxed{5n^2+3n+2\in\Omega(n^2).}
\]

### 3.2. Ví dụ cận dưới tuyến tính

Xét:

\[
f(n)=7n+4.
\]

Với \(n\geq1\):

\[
7n\leq7n+4.
\]

Chọn \(c=7,n_0=1\), ta được:

\[
\boxed{7n+4\in\Omega(n).}
\]

Khi chứng minh cận dưới, ta thường bỏ các số hạng không âm để giữ lại một phần dễ so sánh. Phải bảo đảm miền xét làm cho các số hạng bị bỏ thực sự không âm.

### 3.3. Không thể suy ra cận dưới từ một vài giá trị lớn

Giả sử \(f(1)\geq g(1)\), \(f(2)\geq g(2)\) và \(f(3)\geq g(3)\). Điều này không bảo đảm \(f(n)\geq c g(n)\) với một hằng số \(c>0\) cho mọi \(n\) đủ lớn.

Một cận dưới tiệm cận đòi hỏi cùng một hằng số dương và một ngưỡng cố định. Nếu tỷ lệ \(f(n)/g(n)\) tiến về 0, thì không thể có cận \(\Omega(g(n))\).

## 4. Định nghĩa Big-Theta: cận chặt

Ta nói:

\[
\boxed{f\in\Theta(g)}
\]

nếu tồn tại các hằng số \(c_1,c_2>0\) và \(n_0\geq1\) sao cho:

\[
\boxed{
0\leq c_1g(n)\leq f(n)\leq c_2g(n)
\quad\text{với mọi }n\geq n_0.
}
\]

Big-Theta biểu thị \(f\) và \(g\) có cùng bậc tăng tiệm cận: \(f\) vừa có cận trên vừa có cận dưới theo \(g\), bỏ qua các hệ số hằng số.

### 4.1. Chứng minh \(\Theta\) bằng hai bất đẳng thức

Xét:

\[
f(n)=3n^2+5n+7.
\]

**Cận dưới:** với \(n\geq1\):

\[
3n^2\leq3n^2+5n+7=f(n).
\]

**Cận trên:** vì \(n\leq n^2\) và \(1\leq n^2\):

\[
\begin{aligned}
f(n)
&=3n^2+5n+7\\
&\leq3n^2+5n^2+7n^2\\
&=15n^2.
\end{aligned}
\]

Chọn:

\[
c_1=3,\qquad c_2=15,\qquad n_0=1.
\]

Kết hợp hai phía:

\[
3n^2\leq f(n)\leq15n^2
\]

với mọi \(n\geq1\). Do đó:

\[
\boxed{3n^2+5n+7\in\Theta(n^2).}
\]

Điểm quan trọng là cả hai bất đẳng thức đều được chứng minh trên cùng miền \(n\geq1\).

### 4.2. Ví dụ tuyến tính

Xét:

\[
f(n)=7n+4.
\]

Với mọi \(n\geq1\):

\[
7n\leq7n+4
\]

và vì \(4\leq4n\):

\[
7n+4\leq11n.
\]

Do đó:

\[
7n\leq f(n)\leq11n.
\]

Chọn \(c_1=7,c_2=11,n_0=1\), suy ra:

\[
\boxed{7n+4\in\Theta(n).}
\]

### 4.3. Quan hệ giữa ba ký hiệu

Từ định nghĩa:

\[
\boxed{
f\in\Theta(g)
\iff
f\in O(g)\ \text{và}\ f\in\Omega(g).
}
\]

Nếu đã chứng minh được cả cận trên và cận dưới với cùng hàm tham chiếu, ta có cận chặt.

Chiều ngược lại cũng đúng: nếu có hai chứng minh riêng cho \(O(g)\) và \(\Omega(g)\), ta lấy ngưỡng lớn hơn trong hai ngưỡng để cả hai bất đẳng thức cùng đúng.

## 5. Quy trình chứng minh một cận từ định nghĩa

Một chứng minh rõ ràng thường có sáu bước:

1. **Viết phát biểu cần chứng minh.** Ví dụ \(f(n)\in O(g(n))\).
2. **Viết đúng bất đẳng thức từ định nghĩa.** Với Big-O, cần \(f(n)\leq c g(n)\).
3. **Chọn ngưỡng dự kiến.** Dùng \(n\geq1\), \(n\geq2\), hoặc một ngưỡng phù hợp để đơn giản hóa biểu thức.
4. **Tìm hằng số.** Dùng các bất đẳng thức đúng trên miền đã chọn để chặn các số hạng.
5. **Kiểm tra tính không âm.** Xác nhận hàm và vế cần so sánh không vi phạm điều kiện định nghĩa.
6. **Kết luận bằng lượng từ.** Ghi rõ \(c\), \(n_0\) và khẳng định bất đẳng thức đúng với mọi \(n\geq n_0\).

### 5.1. Ví dụ đầy đủ với đa thức có hệ số âm

Xét:

\[
f(n)=6n^2-4n+10.
\]

Ta muốn chứng minh \(f(n)\in O(n^2)\).

Với \(n\geq1\), ta có:

\[
-4n\leq0,\qquad10\leq10n^2.
\]

Suy ra:

\[
\begin{aligned}
f(n)
&=6n^2-4n+10\\
&\leq6n^2+10n^2\\
&=16n^2.
\end{aligned}
\]

Ngoài ra, \(f(n)\geq0\) với mọi \(n\geq1\), vì:

\[
6n^2-4n+10
=2n(3n-2)+10>0.
\]

Chọn \(c=16,n_0=1\). Vậy:

\[
\boxed{6n^2-4n+10\in O(n^2).}
\]

Không cần lấy trị tuyệt đối từng hệ số rồi cộng một cách máy móc. Cách biến đổi phải giữ đúng chiều bất đẳng thức trên miền đã chọn.

### 5.2. Ví dụ chọn ngưỡng để xử lý mẫu số

Xét:

\[
f(n)=\frac{n^2+3n}{2n+1}.
\]

Ta muốn chứng minh \(f(n)\in O(n)\).

Với \(n\geq1\):

\[
2n+1\geq2n>0
\]

và:

\[
n^2+3n\leq4n^2.
\]

Do mẫu số dương:

\[
\begin{aligned}
f(n)
&=\frac{n^2+3n}{2n+1}\\
&\leq\frac{4n^2}{2n}\\
&=2n.
\end{aligned}
\]

Chọn \(c=2,n_0=1\). Vậy \(f(n)\in O(n)\).

Nếu mẫu số có thể bằng 0 hoặc đổi dấu, phải xác định miền trước khi nhân chéo hoặc chia hai vế.

### 5.3. Ví dụ có căn

Xét:

\[
f(n)=\sqrt{n^2+4n}.
\]

Với \(n\geq1\), ta có \(4n\leq4n^2\). Vì hai vế không âm:

\[
n^2+4n\leq5n^2
\]

suy ra:

\[
\sqrt{n^2+4n}\leq\sqrt5\,n.
\]

Chọn \(c=\sqrt5,n_0=1\). Do đó \(f(n)\in O(n)\).

Để có cận dưới, ta cũng có:

\[
\sqrt{n^2+4n}\geq\sqrt{n^2}=n
\]

với \(n\geq1\). Vậy:

\[
n\leq f(n)\leq\sqrt5\,n,
\]

nên \(f(n)\in\Theta(n)\).

## 6. Chứng minh một phát biểu cận là sai

Không phải mọi quan hệ cận đều đúng. Để bác bỏ \(f(n)\in O(g(n))\), cần chứng minh không tồn tại cặp hằng số \(c,n_0\) thỏa định nghĩa.

Một cách thường dùng là giả sử cận đúng rồi suy ra mâu thuẫn khi chọn \(n\) đủ lớn.

### 6.1. Chứng minh \(n^2\notin O(n)\)

Giả sử ngược lại tồn tại \(c>0,n_0\) sao cho:

\[
n^2\leq cn
\]

với mọi \(n\geq n_0\).

Vì \(n>0\), chia hai vế cho \(n\):

\[
n\leq c.
\]

Nhưng ta có thể chọn số nguyên \(n\) lớn hơn cả \(n_0\) và \(c\). Khi đó \(n\leq c\) không thể đúng. Mâu thuẫn.

Do đó:

\[
\boxed{n^2\notin O(n).}
\]

### 6.2. Chứng minh \(n\notin\Omega(n^2)\)

Giả sử tồn tại \(c>0,n_0\) sao cho:

\[
cn^2\leq n
\]

với mọi \(n\geq n_0\).

Chia cho \(n>0\):

\[
cn\leq1.
\]

Chọn số nguyên \(n\) lớn hơn \(1/c\) và không nhỏ hơn \(n_0\). Khi đó \(cn>1\), mâu thuẫn.

Vậy:

\[
\boxed{n\notin\Omega(n^2).}
\]

### 6.3. Một cận trên đúng không có nghĩa cận chặt đúng

Xét:

\[
f(n)=2n+3.
\]

Với \(n\geq1\), ta có:

\[
2n+3\leq5n\leq5n^2.
\]

Do đó \(f(n)\in O(n^2)\). Tuy nhiên, \(f(n)\notin\Theta(n^2)\).

Nếu \(f(n)\in\Theta(n^2)\), phải tồn tại \(c_1>0,n_0\) sao cho:

\[
c_1n^2\leq2n+3
\]

với mọi \(n\geq n_0\).

Mà với \(n\geq1\), \(2n+3\leq5n\). Do đó điều kiện trên kéo theo:

\[
c_1n^2\leq5n
\quad\Rightarrow\quad
c_1n\leq5.
\]

Chọn \(n\) nguyên lớn hơn \(5/c_1\) và không nhỏ hơn \(n_0\), ta có mâu thuẫn. Vậy không thể có cận dưới theo \(n^2\).

Thực tế, \(2n+3\in\Theta(n)\), là mô tả chặt hơn.

## 7. Kỹ thuật bất đẳng thức thường dùng

Khi chứng minh cận, ta không cần đoán hằng số chính xác ngay từ đầu. Có thể sử dụng một số bất đẳng thức cơ bản để tìm cận hợp lệ.

### 7.1. So sánh lũy thừa trên \(n\geq1\)

Với các số nguyên \(0\leq j\leq k\):

\[
n^j\leq n^k.
\]

Vì vậy, nếu:

\[
f(n)=a_kn^k+a_{k-1}n^{k-1}+\cdots+a_0
\]

và các hệ số \(a_i\) không âm, thì với \(n\geq1\):

\[
f(n)\leq(a_k+a_{k-1}+\cdots+a_0)n^k.
\]

Đây là cách chứng minh đa thức có hệ số không âm thuộc \(O(n^k)\).

Nếu có hệ số âm, cần xét dấu và biến đổi riêng; không thể tự động thay mọi hệ số bằng giá trị tuyệt đối mà không giải thích.

### 7.2. Chặn tổng bằng số hạng lớn nhất

Nếu \(a_i\geq0\) và \(a_i\leq M\) cho mọi \(i\) trong một tập có \(n\) phần tử, thì:

\[
\sum_{i=1}^{n}a_i\leq nM.
\]

Ví dụ:

\[
\sum_{i=1}^{n}i\leq n\cdot n=n^2.
\]

Do đó tổng này thuộc \(O(n^2)\).

Để có cận dưới, nếu mỗi số hạng trong một tập con có kích thước \(m\) đều ít nhất bằng \(L\), thì tổng ít nhất bằng \(mL\).

### 7.3. Dùng \(n\geq n_0\) để thay thế số hạng

Một số bất đẳng thức hữu ích:

Với \(n\geq1\):

\[
1\leq n,\quad n\leq n^2,\quad
\log_2 n\leq n,\quad
\sqrt n\leq n.
\]

Với \(n\geq2\), ta có:

\[
\log_2 n\geq1.
\]

Không được dùng một bất đẳng thức khi chưa xác định miền mà nó đúng.

### 7.4. Tách một ngưỡng đủ lớn

Đôi khi biểu thức chỉ dễ chặn sau một ngưỡng lớn hơn 1. Ví dụ, với \(n\geq10\):

\[
n+100\leq11n.
\]

Ta có thể chọn \(c=11,n_0=10\) để chứng minh \(n+100\in O(n)\).

Không bắt buộc phải làm cho bất đẳng thức đúng từ \(n=1\). Định nghĩa cho phép bỏ qua một đoạn đầu hữu hạn.

## 8. Dùng giới hạn để hỗ trợ, nhưng vẫn hiểu định nghĩa

Nếu \(g(n)>0\) từ một ngưỡng trở đi và giới hạn tỷ số tồn tại, ta có thể suy ra các quan hệ cận:

- Nếu \(\lim_{n\to\infty}f(n)/g(n)=L\) với \(0<L<\infty\), thì \(f\in\Theta(g)\).
- Nếu giới hạn bằng 0, thì \(f\in o(g)\), do đó \(f\in O(g)\).
- Nếu giới hạn bằng \(+\infty\), thì \(f\in\omega(g)\), do đó \(f\in\Omega(g)\).

Các tiêu chuẩn giới hạn hữu ích, nhưng không thay đổi định nghĩa cơ bản. Khi giới hạn không tồn tại hoặc dao động, ta phải quay lại bất đẳng thức trực tiếp hoặc dùng các phương pháp khác.

### 8.1. Ví dụ tỷ số có giới hạn dương hữu hạn

Xét:

\[
f(n)=5n^2+2n,\qquad g(n)=n^2.
\]

Ta có:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}
=
\lim_{n\to\infty}\left(5+\frac2n\right)=5.
\]

Giới hạn bằng 5, nằm giữa 0 và vô cực. Vì vậy \(f\in\Theta(g)\).

Ta cũng có thể chứng minh trực tiếp: với \(n\geq1\), \(5n^2\leq f(n)\leq7n^2\). Cách trực tiếp thể hiện rõ các hằng số \(c_1=5,c_2=7,n_0=1\).

### 8.2. Khi tỷ số không có giới hạn

Xét:

\[
f(n)=n(2+(-1)^n),\qquad g(n)=n.
\]

Tỷ số:

\[
\frac{f(n)}{g(n)}=2+(-1)^n
\]

không có giới hạn khi \(n\to\infty\) vì nó luân phiên giữa 1 và 3. Ta có:

\[
n\leq f(n)\leq3n.
\]

Do đó \(f\in\Theta(n)\), dù giới hạn tỷ số không tồn tại.

Ví dụ này cho thấy định nghĩa bằng hằng số và bất đẳng thức rộng hơn tiêu chuẩn giới hạn.

## 9. Áp dụng vào phân tích thuật toán

Để phân tích thuật toán, trước hết cần mô hình hóa số phép toán theo kích thước đầu vào. Sau đó, chứng minh cận cho hàm đếm phép toán bằng định nghĩa.

### 9.1. Một vòng lặp tuyến tính

Xét mã giả:

~~~text
for i = 0 to n - 1:
    perform one constant-time operation
~~~

Nếu mỗi vòng thực hiện một số thao tác cố định và vòng lặp chạy đúng \(n\) lần, số thao tác có dạng:

\[
T(n)=an+b
\]

với các hằng số \(a>0,b\geq0\).

Với \(n\geq1\):

\[
an\leq an+b\leq(a+b)n.
\]

Do đó:

\[
T(n)\in\Theta(n).
\]

Kết luận dựa trên số vòng lặp và hai bất đẳng thức, không phải dựa trên việc chạy chương trình với vài giá trị \(n\).

### 9.2. Hai vòng lặp lồng nhau

Xét mã giả:

~~~text
for i = 1 to n:
    for j = 1 to i:
        perform one constant-time operation
~~~

Số lần thao tác bên trong là:

\[
T(n)=1+2+\cdots+n
=\frac{n(n+1)}2.
\]

Với \(n\geq1\), ta có:

\[
\frac{n^2}{2}
\leq
\frac{n(n+1)}2
\leq n^2,
\]

vì \(n+1\leq2n\).

Chọn \(c_1=1/2,c_2=1,n_0=1\). Suy ra:

\[
\boxed{T(n)\in\Theta(n^2).}
\]

Đây là cách chuyển số vòng lặp thành một biểu thức rồi chứng minh cận chặt.

### 9.3. Vòng lặp nhân đôi biến đếm

Xét:

~~~text
i = 1
while i < n:
    perform one constant-time operation
    i = 2 * i
~~~

Sau \(k\) lần lặp, \(i=2^k\). Vòng lặp dừng khi \(2^k\geq n\), nên số lần lặp là xấp xỉ \(\log_2 n\).

Có thể chứng minh cận bằng cách xác định số nguyên \(k\) nhỏ nhất sao cho \(2^k\geq n\). Khi đó:

\[
k=\lceil\log_2 n\rceil.
\]

Với \(n\geq2\):

\[
\log_2 n\leq k<\log_2 n+1\leq2\log_2 n.
\]

Do đó số vòng lặp thuộc \(\Theta(\log n)\). Việc sử dụng cơ số 2 hay một cơ số lớn hơn 1 khác chỉ làm thay đổi một hệ số hằng số.

### 9.4. Cận của thuật toán và cận của mọi trường hợp

Cần xác định rõ hàm \(T(n)\) đại diện cho điều gì:

- Thời gian chạy trên một đầu vào cụ thể.
- Thời gian tốt nhất trong các đầu vào kích thước \(n\).
- Thời gian xấu nhất trong các đầu vào kích thước \(n\).
- Thời gian trung bình theo một phân phối đã nêu.

Sau khi xác định, ta mới chứng minh \(O\), \(\Omega\) hoặc \(\Theta\) cho hàm tương ứng. Không được lấy số liệu của một trường hợp rồi kết luận cận cho mọi đầu vào nếu chưa có lập luận.

## 10. Các quy tắc suy luận từ định nghĩa

Các quy tắc dưới đây giúp kết hợp những cận đã chứng minh.

### 10.1. Cộng hai cận Big-O

Nếu:

\[
f(n)\in O(g(n)),\qquad h(n)\in O(g(n)),
\]

thì:

\[
f(n)+h(n)\in O(g(n))
\]

với giả thiết các hàm không âm từ một ngưỡng trở đi.

Giả sử có:

\[
f(n)\leq c_1g(n)\quad(n\geq n_1)
\]

và:

\[
h(n)\leq c_2g(n)\quad(n\geq n_2).
\]

Với \(n\geq\max(n_1,n_2)\):

\[
f(n)+h(n)\leq(c_1+c_2)g(n).
\]

Chọn hằng số mới \(c=c_1+c_2\) và ngưỡng mới là giá trị lớn hơn trong hai ngưỡng.

### 10.2. Nhân với hằng số dương

Nếu \(f\in O(g)\) và \(a>0\) là hằng số, thì:

\[
af\in O(g).
\]

Thật vậy, từ \(f(n)\leq cg(n)\), suy ra:

\[
af(n)\leq acg(n).
\]

Hệ số hằng số không làm thay đổi bậc tăng tiệm cận.

### 10.3. Tính bắc cầu của Big-O

Nếu:

\[
f\in O(g),\qquad g\in O(h),
\]

thì:

\[
f\in O(h).
\]

Giả sử từ một ngưỡng:

\[
f(n)\leq c_1g(n),\qquad
g(n)\leq c_2h(n).
\]

Khi \(n\) lớn hơn cả hai ngưỡng:

\[
f(n)\leq c_1c_2h(n).
\]

Chọn hằng số \(c=c_1c_2\). Đây là phép suy luận từ định nghĩa, không phải quy tắc dựa trên cảm giác về tốc độ tăng.

### 10.4. Tích của các cận

Nếu \(f\in O(g)\) và \(h\in O(k)\), với các hàm không âm, thì:

\[
fh\in O(gk).
\]

Thật vậy, nếu \(f(n)\leq c_1g(n)\) và \(h(n)\leq c_2k(n)\), thì:

\[
f(n)h(n)\leq c_1c_2g(n)k(n)
\]

từ ngưỡng lớn hơn của hai ngưỡng ban đầu.

Các quy tắc tương tự có thể áp dụng cho \(\Omega\) và \(\Theta\) khi điều kiện dấu và miền được thỏa mãn.

## 11. Những lỗi lập luận thường gặp

**Chỉ lập bảng vài giá trị.** Bảng giúp quan sát nhưng không chứng minh bất đẳng thức với mọi \(n\geq n_0\). Hãy quay về lượng từ trong định nghĩa.

**Chọn hằng số phụ thuộc vào \(n\).** Hằng số \(c\) phải được chọn một lần và giữ nguyên trên toàn bộ phần đuôi của miền.

**Quên nêu ngưỡng.** Một bất đẳng thức có thể sai ở các giá trị nhỏ nhưng đúng từ một ngưỡng. Cần ghi \(n_0\) và chứng minh miền áp dụng.

**Đảo chiều bất đẳng thức khi nhân hoặc chia.** Chỉ được nhân hoặc chia hai vế với số dương mà không đổi chiều. Nếu biểu thức có thể âm, phải xét dấu trước.

**Chỉ chứng minh cận trên rồi kết luận \(\Theta\).** Big-Theta cần cả cận trên và cận dưới với hằng số dương.

**Dùng cận lỏng rồi gọi đó là cận chặt.** \(n\in O(n^2)\) là đúng, nhưng \(n\notin\Theta(n^2)\). Cần kiểm tra cả hai phía.

**Bỏ số hạng âm sai cách.** Khi tìm cận trên, bỏ một số hạng âm có thể làm biểu thức lớn hơn, điều này có thể hữu ích; khi tìm cận dưới, phải phân tích ngược lại. Mỗi phép bỏ số hạng cần giữ đúng chiều bất đẳng thức.

**Dùng một ngưỡng cho một bất đẳng thức nhưng quên bất đẳng thức còn lại.** Với \(\Theta\), chọn ngưỡng lớn hơn của hai ngưỡng cận trên và cận dưới để cả hai cùng đúng.

**Nhầm Big-O với thời gian chạy xấu nhất.** Big-O là ký hiệu cận trên cho một hàm đã xác định. Muốn nói về trường hợp xấu nhất, phải định nghĩa hàm thời gian xấu nhất trước.

**Nhầm tăng trưởng tiệm cận với hiệu năng thực tế ở kích thước nhỏ.** Hệ số hằng số, chi phí bộ nhớ, phần cứng và dữ liệu có thể làm thuật toán có cận tiệm cận tốt hơn nhưng chậm hơn ở đầu vào nhỏ.

## 12. Bài tập tự kiểm tra

**Bài 1 — Chứng minh Big-O.** Chứng minh:

\[
6n+11\in O(n)
\]

bằng cách nêu rõ \(c\) và \(n_0\).

**Bài 2 — Chứng minh Big-O cho đa thức.** Chứng minh:

\[
2n^3+4n^2+7n+9\in O(n^3).
\]

**Bài 3 — Chứng minh Big-Omega.** Chứng minh:

\[
8n^2+3n+1\in\Omega(n^2).
\]

**Bài 4 — Chứng minh Big-Theta.** Tìm \(c_1,c_2,n_0\) để chứng minh:

\[
5n+6\in\Theta(n).
\]

**Bài 5 — Bác bỏ một cận.** Chứng minh:

\[
n^3\notin O(n^2).
\]

**Bài 6 — Phân biệt cận trên và cận chặt.** Chứng minh \(4n+7\in O(n^2)\), sau đó giải thích vì sao \(4n+7\notin\Theta(n^2)\).

**Bài 7 — Chọn ngưỡng.** Chứng minh \(n+50\in O(n)\). Có thể chọn ngưỡng \(n_0\) nào để dùng bất đẳng thức \(50\leq n\)?

**Bài 8 — Hàm phân thức.** Chứng minh:

\[
\frac{n^2+2n}{3n+1}\in O(n).
\]

Nêu điều kiện để phép chia bất đẳng thức hợp lệ.

**Bài 9 — Tổng.** Dùng bất đẳng thức để chứng minh:

\[
\sum_{i=1}^{n}i\in O(n^2).
\]

**Bài 10 — Vòng lặp lồng nhau.** Một thuật toán thực hiện đúng \(1+2+\cdots+n\) thao tác. Chứng minh số thao tác thuộc \(\Theta(n^2)\).

**Bài 11 — Cấp số nhân.** Một vòng lặp bắt đầu từ \(i=1\), mỗi lượt nhân đôi \(i\), và dừng khi \(i\geq n\). Giải thích vì sao số lượt thuộc \(\Theta(\log n)\).

**Bài 12 — Lập luận về lượng từ.** Giải thích vì sao phát biểu “với mỗi \(n\), tồn tại \(c_n>0\) sao cho \(f(n)\leq c_ng(n)\)” không đủ để chứng minh \(f\in O(g)\).

**Đáp án gợi ý:**

1. Với \(n\geq1\), \(11\leq11n\), nên \(6n+11\leq17n\). Chọn \(c=17,n_0=1\).
2. Với \(n\geq1\), \(n^2\leq n^3\), \(n\leq n^3\), \(1\leq n^3\). Do đó biểu thức không vượt quá \((2+4+7+9)n^3=22n^3\). Chọn \(c=22,n_0=1\).
3. \(8n^2+3n+1\geq8n^2\) với mọi \(n\geq1\). Chọn \(c=8,n_0=1\).
4. Với \(n\geq1\), \(5n\leq5n+6\leq11n\). Chọn \(c_1=5,c_2=11,n_0=1\).
5. Giả sử \(n^3\leq cn^2\) từ một ngưỡng. Chia cho \(n^2>0\) được \(n\leq c\), mâu thuẫn khi chọn số nguyên \(n\) lớn hơn \(c\) và ngưỡng.
6. Với \(n\geq1\), \(4n+7\leq11n\leq11n^2\), nên thuộc \(O(n^2)\). Nếu thuộc \(\Theta(n^2)\), phải có \(c n^2\leq4n+7\leq11n\), suy ra \(cn\leq11\), điều không thể đúng với mọi \(n\) đủ lớn.
7. Chọn \(n_0=50\). Với \(n\geq50\), \(50\leq n\), nên \(n+50\leq2n\). Chọn \(c=2\).
8. Với \(n\geq1\), tử số không vượt quá \(3n^2\), mẫu số ít nhất \(3n>0\). Do đó phân thức không vượt quá \(n\). Chọn \(c=1,n_0=1\).
9. Mỗi số hạng \(i\leq n\), có \(n\) số hạng. Vì vậy tổng không vượt quá \(n\cdot n=n^2\).
10. Với \(n\geq1\), \(n^2/2\leq n(n+1)/2\leq n^2\). Chọn \(c_1=1/2,c_2=1,n_0=1\).
11. Sau \(k\) lượt, giá trị là \(2^k\); số lượt là \(\lceil\log_2n\rceil\). Với \(n\geq2\), \(\log_2n\leq k<2\log_2n\), nên thuộc \(\Theta(\log n)\).
12. Vì \(c_n\) có thể tăng tùy ý theo \(n\), chẳng hạn chọn \(c_n=f(n)/g(n)\) khi \(g(n)>0\). Định nghĩa Big-O yêu cầu một hằng số \(c\) cố định dùng được cho mọi \(n\) từ một ngưỡng trở đi.

## 13. Kết luận học tập

Chứng minh cận tiệm cận là chứng minh một bất đẳng thức đúng đồng loạt trên phần đuôi của miền xác định. Big-O cần một cận trên \(f(n)\leq c g(n)\), Big-Omega cần một cận dưới \(c g(n)\leq f(n)\), còn Big-Theta cần cả hai cận cùng đúng từ một ngưỡng.

Kỹ năng quan trọng không phải là đoán một bậc tăng từ vài giá trị, mà là đọc đúng lượng từ, chọn hằng số không phụ thuộc đầu vào, xác định ngưỡng và biến đổi biểu thức bằng các bất đẳng thức hợp lệ. Khi muốn bác bỏ một cận, có thể giả sử định nghĩa đúng rồi chọn đầu vào đủ lớn để tạo mâu thuẫn.

Trong phân tích thuật toán, hãy bắt đầu từ số phép toán hoặc số vòng lặp, thiết lập hàm \(T(n)\), rồi chứng minh cận của hàm đó. Khi kết luận, cần nói rõ đang xét trường hợp nào và cận nào đã được chứng minh.
