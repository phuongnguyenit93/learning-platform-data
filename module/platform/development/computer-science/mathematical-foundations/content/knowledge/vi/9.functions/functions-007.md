# Ảnh và nghịch ảnh của tập con

Một hàm số không chỉ ánh xạ từng phần tử của miền xác định đến một giá trị ở đối miền. Ta còn có thể hỏi: một nhóm đầu vào được ánh xạ thành nhóm đầu ra nào, và những đầu vào nào được ánh xạ vào một nhóm đầu ra đã cho? Hai câu hỏi này dẫn đến hai khái niệm quan trọng là **ảnh của tập con** và **nghịch ảnh của tập con**.

Cho hàm \(f:A\rightarrow B\). Nếu \(S\subseteq A\), ảnh của S là tập các giá trị đầu ra mà hàm tạo ra từ những phần tử trong S. Nếu \(T\subseteq B\), nghịch ảnh của T là tập các phần tử trong A có ảnh thuộc T. Ảnh đi từ một tập đầu vào sang một tập đầu ra; nghịch ảnh đi từ một tập đầu ra trở về tập các đầu vào thỏa điều kiện.

Hai phép toán này xuất hiện trong đại số, giải tích, lý thuyết tập hợp và khoa học máy tính. Chúng giúp mô tả kết quả của một phép biến đổi, lọc các đầu vào theo điều kiện đầu ra, phân tích dữ liệu và suy luận về hàm mà không cần tìm một hàm ngược.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, cung cấp nền tảng về hàm và cấu trúc toán học để người học mô hình hóa dữ liệu, đặc tả phép biến đổi và lập luận về tính đúng đắn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt miền xác định, đối miền và tập ảnh của một hàm.
- Tính ảnh \(f(S)\) của một tập con \(S\subseteq A\).
- Tính nghịch ảnh \(f^{-1}(T)\) của một tập con \(T\subseteq B\).
- Giải thích vì sao nghịch ảnh của một tập không đòi hỏi hàm phải có hàm ngược.
- Phân biệt ảnh của tập con với nghịch ảnh của tập con và với ảnh/nghịch ảnh của một phần tử.
- Sử dụng các tính chất của ảnh và nghịch ảnh đối với hợp, giao, hiệu và phần bù.
- Liên hệ ảnh và nghịch ảnh với tính đơn ánh, toàn ánh, hàm hợp và truy vấn dữ liệu.
- Giải các bài toán ảnh và nghịch ảnh bằng ví dụ hữu hạn và hàm số thực.

## 1. Nhắc lại hàm số và ba tập hợp liên quan

Một hàm:

\[
f:A\rightarrow B
\]

gán cho mỗi phần tử \(x\in A\) đúng một phần tử \(f(x)\in B\).

Ba khái niệm cần phân biệt:

- **Miền xác định** A (domain): tập các đầu vào được phép đưa vào hàm.
- **Đối miền** B (codomain): tập được công bố là nơi các giá trị đầu ra thuộc về.
- **Tập ảnh** \(f(A)\) (image/range): tập các giá trị thực sự xuất hiện khi áp dụng hàm lên mọi phần tử của A.

Ta luôn có:

\[
f(A)\subseteq B
\]

Tập ảnh có thể bằng đối miền hoặc chỉ là một tập con thực sự của đối miền. Hàm được gọi là **toàn ánh** (surjective) nếu \(f(A)=B\).

Ví dụ, xét:

\[
f:\mathbb R\rightarrow\mathbb R,\qquad f(x)=x^2
\]

Mọi giá trị của hàm đều không âm, nên:

\[
f(\mathbb R)=[0,\infty)\subsetneq\mathbb R
\]

Hàm này không toàn ánh khi đối miền là \(\mathbb R\). Nếu thay đối miền thành \([0,\infty)\), cùng quy tắc \(f(x)=x^2\) trở thành toàn ánh:

\[
f:\mathbb R\rightarrow[0,\infty)
\]

Quy tắc tính giá trị không đổi, nhưng việc chỉ định đối miền làm thay đổi tính toàn ánh. Vì vậy, khi tính ảnh hoặc nghịch ảnh, phải ghi rõ hàm đang xét từ tập nào đến tập nào.

## 2. Ảnh của một tập con

Cho hàm \(f:A\rightarrow B\) và tập con \(S\subseteq A\). **Ảnh của S qua f** là tập gồm tất cả giá trị f(x) khi x chạy qua S:

\[
f(S)=\{f(x)\mid x\in S\}
\]

Có thể viết tương đương:

\[
f(S)=\{y\in B\mid \exists x\in S,\ f(x)=y\}
\]

Để xác định một phần tử y có thuộc \(f(S)\) hay không, ta kiểm tra xem có ít nhất một x thuộc S sao cho \(f(x)=y\).

### 2.1. Ví dụ với hàm trên tập hữu hạn

Cho:

\[
A=\{1,2,3,4\},\qquad B=\{a,b,c\}
\]

và hàm f được xác định bởi:

| Đầu vào x | f(x) |
|---:|---|
| 1 | a |
| 2 | b |
| 3 | b |
| 4 | c |

Nếu:

\[
S=\{2,4\}
\]

thì:

\[
f(S)=\{f(2),f(4)\}=\{b,c\}
\]

Nếu:

\[
S'=\{1,2,3\}
\]

thì:

\[
f(S')=\{a,b\}
\]

Lưu ý phần tử b chỉ xuất hiện một lần trong tập ảnh dù có hai đầu vào 2 và 3 cùng ánh xạ đến b. Tập hợp không ghi nhận số lần lặp.

### 2.2. Ảnh của tập rỗng và ảnh của toàn miền

Ảnh của tập rỗng là tập rỗng:

\[
f(\varnothing)=\varnothing
\]

Vì không có phần tử đầu vào nào trong tập rỗng để tạo ra giá trị đầu ra.

Ảnh của toàn miền xác định chính là tập ảnh của hàm:

\[
f(A)=\{f(x)\mid x\in A\}
\]

Đây là tập giá trị thực sự mà hàm đạt được, và luôn nằm trong đối miền B.

### 2.3. Ví dụ với hàm số thực

Xét:

\[
f:\mathbb R\rightarrow\mathbb R,\qquad f(x)=x^2
\]

Với \(S=[-2,1]\), các giá trị bình phương nhỏ nhất là 0 (tại x = 0) và lớn nhất là 4 (tại x = -2). Do hàm liên tục trên đoạn và đạt mọi giá trị trung gian, ta có:

\[
f([-2,1])=[0,4]
\]

Với \(S=[1,3]\), hàm tăng trên đoạn này nên:

\[
f([1,3])=[1,9]
\]

Với \(S=\{-2,1,3\}\), ảnh là tập hữu hạn:

\[
f(S)=\{4,1,9\}
\]

Khi tính ảnh, hãy áp dụng hàm lên mọi phần tử của tập đầu vào rồi loại bỏ các giá trị trùng nhau. Với tập vô hạn, cần dùng tính chất của hàm và cấu trúc của miền thay vì chỉ thế một vài giá trị mẫu.

## 3. Nghịch ảnh của một tập con

Cho hàm \(f:A\rightarrow B\) và tập con \(T\subseteq B\). **Nghịch ảnh của T qua f** (preimage hoặc inverse image) là tập tất cả đầu vào trong A có giá trị đầu ra thuộc T:

\[
f^{-1}(T)=\{x\in A\mid f(x)\in T\}
\]

Ta cũng có thể viết:

\[
f^{-1}(T)=\{x\in A\mid \exists y\in T,\ f(x)=y\}
\]

Để kiểm tra x có thuộc \(f^{-1}(T)\) hay không, ta tính f(x) rồi kiểm tra kết quả có thuộc T không.

### 3.1. Ví dụ với hàm trên tập hữu hạn

Tiếp tục dùng hàm:

| Đầu vào x | f(x) |
|---:|---|
| 1 | a |
| 2 | b |
| 3 | b |
| 4 | c |

Với \(T=\{b\}\), ta tìm các đầu vào được ánh xạ đến b:

\[
f^{-1}(\{b\})=\{2,3\}
\]

Với \(T'=\{a,c\}\):

\[
f^{-1}(T')=\{1,4\}
\]

Với \(T''=\{a,b,c\}=B\):

\[
f^{-1}(B)=A=\{1,2,3,4\}
\]

Nghịch ảnh của một giá trị có thể chứa nhiều phần tử. Trong ví dụ trên, b có hai đầu vào là 2 và 3. Nghịch ảnh cũng có thể rỗng nếu không có đầu vào nào được ánh xạ đến tập đầu ra đã chọn.

### 3.2. Nghịch ảnh của một phần tử

Nghịch ảnh của phần tử y được hiểu là nghịch ảnh của tập đơn \(\{y\}\):

\[
f^{-1}(\{y\})=\{x\in A\mid f(x)=y\}
\]

Tập này đôi khi được gọi là **thớ** (fiber) của f tại y. Nó có thể:

- Rỗng nếu không có đầu vào nào được ánh xạ đến y.
- Chứa đúng một phần tử nếu chỉ có một đầu vào được ánh xạ đến y.
- Chứa nhiều phần tử nếu nhiều đầu vào có cùng đầu ra.

Ví dụ, với \(f(x)=x^2\) trên \(\mathbb R\):

\[
f^{-1}(\{4\})=\{-2,2\}
\]

nhưng:

\[
f^{-1}(\{-4\})=\varnothing
\]

vì bình phương của số thực không thể bằng -4.

### 3.3. Ví dụ với hàm bình phương

Xét \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=x^2\). Với tập đầu ra:

\[
T=[1,4]
\]

ta cần tìm mọi x thỏa:

\[
1\leq x^2\leq4
\]

Điều này tương đương:

\[
-2\leq x\leq-1
\quad\text{hoặc}\quad
1\leq x\leq2
\]

Do đó:

\[
f^{-1}([1,4])=[-2,-1]\cup[1,2]
\]

Với \(T=(-\infty,4]\):

\[
x^2\leq4\Longleftrightarrow -2\leq x\leq2
\]

nên:

\[
f^{-1}((-\infty,4])=[-2,2]
\]

Nghịch ảnh được tính bằng cách giải điều kiện \(f(x)\in T\), không phải bằng cách tìm một biểu thức hàm ngược.

## 4. Nghịch ảnh không phải lúc nào cũng là hàm ngược

Ký hiệu \(f^{-1}(T)\) có thể khiến người học nghĩ rằng f phải có hàm ngược. Thực tế, **nghịch ảnh của tập con được định nghĩa với mọi hàm** \(f:A\rightarrow B\), kể cả khi hàm không đơn ánh hoặc không toàn ánh.

Cần phân biệt:

| Khái niệm | Đầu vào | Kết quả |
|---|---|---|
| Ảnh của tập S | \(S\subseteq A\) | Tập \(f(S)\subseteq B\) |
| Nghịch ảnh của tập T | \(T\subseteq B\) | Tập \(f^{-1}(T)\subseteq A\) |
| Hàm ngược | Một phần tử \(y\in B\) | Một phần tử \(x\in A\), nếu f có hàm ngược |

Hàm ngược \(f^{-1}:B\rightarrow A\) tồn tại như một hàm hai phía khi f là song ánh (vừa đơn ánh vừa toàn ánh). Khi đó, mỗi y trong B có đúng một x trong A sao cho \(f(x)=y\).

Nếu f không đơn ánh, một y có thể có nhiều đầu vào. Nếu f không toàn ánh, một số y trong B không có đầu vào nào. Trong hai tình huống đó, không thể định nghĩa một hàm ngược hai phía trên toàn bộ B theo cách thông thường, nhưng nghịch ảnh \(f^{-1}(T)\) vẫn luôn có nghĩa là một tập con của A.

Ví dụ, với \(f(x)=x^2\) từ \(\mathbb R\) đến \(\mathbb R\), không có hàm ngược hai phía vì f không đơn ánh và không toàn ánh. Tuy nhiên, \(f^{-1}([1,4])\) vẫn được xác định và bằng \([-2,-1]\cup[1,2]\).

## 5. Các tính chất của ảnh

Ảnh của tập con có một số tính chất hữu ích khi làm việc với phép toán tập hợp.

### 5.1. Tính đơn điệu

Nếu \(S\subseteq T\subseteq A\), thì:

\[
f(S)\subseteq f(T)
\]

**Giải thích.** Mọi phần tử trong f(S) là f(x) với x thuộc S. Vì S nằm trong T nên x cũng thuộc T, do đó f(x) thuộc f(T).

Tính chất này nói rằng mở rộng tập đầu vào không thể làm tập ảnh bị thu hẹp.

### 5.2. Ảnh của hợp

Với hai tập con S và T của A:

\[
f(S\cup T)=f(S)\cup f(T)
\]

Đẳng thức này cũng đúng với hợp của một họ tập con bất kỳ:

\[
f\left(\bigcup_{i\in I}S_i\right)
=\bigcup_{i\in I}f(S_i)
\]

Một đầu vào thuộc hợp nếu nó thuộc ít nhất một tập thành phần. Giá trị đầu ra của nó vì vậy thuộc ảnh của ít nhất một tập thành phần.

### 5.3. Ảnh của giao

Ta luôn có:

\[
f(S\cap T)\subseteq f(S)\cap f(T)
\]

Nhưng nói chung không thể thay dấu bao hàm bằng dấu bằng.

Ví dụ, xét \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=x^2\), và:

\[
S=\{-1\},\qquad T=\{1\}
\]

Ta có \(S\cap T=\varnothing\), nên:

\[
f(S\cap T)=\varnothing
\]

Trong khi:

\[
f(S)=\{1\},\qquad f(T)=\{1\}
\]

nên:

\[
f(S)\cap f(T)=\{1\}
\]

Hai ảnh có phần tử chung 1 vì hai đầu vào khác nhau có cùng đầu ra. Đây là lý do ảnh không nhất thiết bảo toàn phép giao.

Nếu f là đơn ánh, khi đó:

\[
f(S\cap T)=f(S)\cap f(T)
\]

với mọi \(S,T\subseteq A\). Tính đơn ánh ngăn hai tập đầu vào rời nhau tạo ra một giá trị đầu ra chung.

### 5.4. Ảnh của hiệu và phần bù

Ảnh không nói chung bảo toàn phép hiệu hoặc phần bù. Với hai tập S, T:

\[
f(S)\setminus f(T)\subseteq f(S\setminus T)
\]

Nhưng bao hàm ngược có thể sai. Một phần tử x thuộc S nhưng không thuộc T có thể có cùng ảnh với một phần tử của T. Khi đó, f(x) thuộc f(T), nên bị loại khỏi \(f(S)\setminus f(T)\).

Tương tự, nói chung:

\[
f(A\setminus S)\ne B\setminus f(S)
\]

Đặc biệt, nếu f không toàn ánh thì có những phần tử trong B không thuộc f(A), nên chúng không thể xuất hiện trong ảnh của bất kỳ tập con nào của A.

## 6. Các tính chất của nghịch ảnh

Khác với ảnh, nghịch ảnh bảo toàn chính xác các phép toán tập hợp cơ bản. Đây là một trong những lý do nghịch ảnh rất thuận tiện trong suy luận và truy vấn.

### 6.1. Nghịch ảnh của tập rỗng và đối miền

Ta có:

\[
f^{-1}(\varnothing)=\varnothing
\]

vì không có đầu ra nào thuộc tập rỗng, và:

\[
f^{-1}(B)=A
\]

vì mọi đầu vào đều được ánh xạ đến một phần tử trong B theo định nghĩa hàm \(f:A\rightarrow B\).

### 6.2. Tính đơn điệu

Nếu \(U\subseteq V\subseteq B\), thì:

\[
f^{-1}(U)\subseteq f^{-1}(V)
\]

Nếu f(x) thuộc U và U nằm trong V, thì f(x) cũng thuộc V. Do đó x thuộc nghịch ảnh của V.

### 6.3. Nghịch ảnh của hợp và giao

Với hai tập con U và V của B:

\[
f^{-1}(U\cup V)=f^{-1}(U)\cup f^{-1}(V)
\]

và:

\[
f^{-1}(U\cap V)=f^{-1}(U)\cap f^{-1}(V)
\]

Các đẳng thức này đúng vì:

\[
f(x)\in U\cup V
\]

khi và chỉ khi f(x) thuộc U hoặc V; đồng thời:

\[
f(x)\in U\cap V
\]

khi và chỉ khi f(x) vừa thuộc U vừa thuộc V.

Tính chất mở rộng cho họ tập con bất kỳ:

\[
f^{-1}\left(\bigcup_{i\in I}U_i\right)
=\bigcup_{i\in I}f^{-1}(U_i)
\]

\[
f^{-1}\left(\bigcap_{i\in I}U_i\right)
=\bigcap_{i\in I}f^{-1}(U_i)
\]

Với giao của họ tập rỗng, ta dùng quy ước giao của họ rỗng trong B là B; công thức tương ứng cho \(f^{-1}(B)=A\).

### 6.4. Nghịch ảnh của phần bù

Phần bù cần được hiểu tương đối với tập nền. Nếu \(U\subseteq B\), phần bù của U trong B là \(B\setminus U\). Khi đó:

\[
f^{-1}(B\setminus U)=A\setminus f^{-1}(U)
\]

**Giải thích.** Một đầu vào x thuộc vế trái khi f(x) không thuộc U. Điều này tương đương với việc x không thuộc nghịch ảnh của U.

Nghịch ảnh cũng bảo toàn hiệu:

\[
f^{-1}(U\setminus V)
=f^{-1}(U)\setminus f^{-1}(V)
\]

Những đẳng thức này là phiên bản của các quy tắc De Morgan khi chuyển điều kiện trên đầu ra về điều kiện trên đầu vào.

### 6.5. Bảng tổng hợp

| Phép toán trên tập | Ảnh trực tiếp | Nghịch ảnh |
|---|---|---|
| Tập rỗng | \(f(\varnothing)=\varnothing\) | \(f^{-1}(\varnothing)=\varnothing\) |
| Toàn tập | \(f(A)\subseteq B\) | \(f^{-1}(B)=A\) |
| Hợp | Bảo toàn: \(f(S\cup T)=f(S)\cup f(T)\) | Bảo toàn hợp |
| Giao | Chỉ có \(f(S\cap T)\subseteq f(S)\cap f(T)\) | Bảo toàn giao |
| Phần bù | Không bảo toàn nói chung | Bảo toàn phần bù tương đối |
| Hiệu | Không bảo toàn nói chung | Bảo toàn hiệu |
| Bao hàm | Bảo toàn chiều bao hàm | Bảo toàn chiều bao hàm |

## 7. Mối liên hệ giữa ảnh, nghịch ảnh và tính đơn ánh/toàn ánh

Ảnh và nghịch ảnh giúp diễn đạt tính đơn ánh và toàn ánh bằng ngôn ngữ tập hợp.

### 7.1. Đơn ánh và nghịch ảnh của phần tử

Hàm f đơn ánh nếu:

\[
f(x_1)=f(x_2)\rightarrow x_1=x_2
\]

Điều này tương đương với việc nghịch ảnh của mỗi phần tử y trong B có nhiều nhất một phần tử:

\[
|f^{-1}(\{y\})|\leq1
\]

Nếu nghịch ảnh của một y chứa hai đầu vào khác nhau, hàm không đơn ánh.

### 7.2. Toàn ánh và nghịch ảnh không rỗng

Hàm f toàn ánh nếu mọi phần tử của B đều là ảnh của ít nhất một phần tử trong A. Điều này tương đương:

\[
\forall y\in B,\quad f^{-1}(\{y\})\ne\varnothing
\]

Hay:

\[
f(A)=B
\]

### 7.3. Song ánh

Hàm f song ánh khi mỗi phần tử y trong B có đúng một đầu vào:

\[
\forall y\in B,\quad |f^{-1}(\{y\})|=1
\]

Khi đó f có hàm ngược \(f^{-1}:B\rightarrow A\). Trong trường hợp song ánh, hàm ngược trên phần tử và phép nghịch ảnh trên tập con có liên hệ:

\[
f^{-1}(T)=\{f^{-1}(y)\mid y\in T\}
\]

Ở đây vế phải dùng hàm ngược thật sự. Nếu f không song ánh, chỉ vế trái là luôn được định nghĩa; không thể viết vế phải bằng một hàm ngược thông thường.

## 8. Ảnh và nghịch ảnh qua hàm hợp

Cho hai hàm:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C
\]

Hàm hợp \(g\circ f:A\rightarrow C\) được xác định bởi:

\[
(g\circ f)(x)=g(f(x))
\]

Với tập con \(S\subseteq A\), ảnh qua hàm hợp là:

\[
(g\circ f)(S)=g(f(S))
\]

Ta áp dụng f trước để đưa S đến B, sau đó áp dụng g để đưa kết quả đến C.

Với tập con \(U\subseteq C\), nghịch ảnh qua hàm hợp thỏa:

\[
(g\circ f)^{-1}(U)=f^{-1}(g^{-1}(U))
\]

Thứ tự được đọc từ trong ra ngoài: trước hết tìm các phần tử của B được g ánh xạ vào U; sau đó tìm các phần tử của A được f ánh xạ vào tập vừa tìm.

Ví dụ, nếu f chuyển nhiệt độ Celsius sang một giá trị trung gian và g chuyển giá trị đó sang Fahrenheit, nghịch ảnh của một khoảng Fahrenheit được tìm bằng cách lần lượt kéo điều kiện qua g rồi qua f. Cách suy luận này cũng áp dụng cho chuỗi các phép biến đổi dữ liệu.

## 9. Ứng dụng trong khoa học máy tính

Ảnh và nghịch ảnh cho ta cách mô tả một phép biến đổi trên cả nhóm đầu vào và cách lọc đầu vào theo điều kiện đầu ra.

### 9.1. Lọc dữ liệu theo điều kiện đầu ra

Giả sử một hàm tính điểm cuối cùng từ mỗi hồ sơ:

\[
score:Students\rightarrow\mathbb R
\]

Gọi \(T=[8,\infty)\) là tập điểm từ 8 trở lên. Khi đó:

\[
score^{-1}(T)
=\{s\in Students\mid score(s)\geq8\}
\]

Nghịch ảnh của T chính là tập sinh viên đạt ít nhất 8 điểm. Ta không cần hàm score có nghịch đảo; ta chỉ cần kiểm tra điều kiện đầu ra của từng hồ sơ.

Nếu S là nhóm sinh viên của một lớp học, ảnh \(score(S)\) là tập các mức điểm thực sự xuất hiện trong lớp. Hai sinh viên có thể tạo ra cùng một điểm, nên số phần tử của ảnh có thể nhỏ hơn số sinh viên.

### 9.2. Truy vấn cơ sở dữ liệu

Một truy vấn lọc thường có thể được mô hình hóa bằng nghịch ảnh. Giả sử hàm \(department:Employees\rightarrow Departments\) gán mỗi nhân viên vào một phòng ban. Với tập phòng ban U:

\[
department^{-1}(U)
=\{e\in Employees\mid department(e)\in U\}
\]

Đây là tập nhân viên thuộc một trong các phòng ban trong U.

Nếu U là hợp của hai tập phòng ban U1 và U2, tính chất nghịch ảnh cho:

\[
department^{-1}(U_1\cup U_2)
=department^{-1}(U_1)\cup department^{-1}(U_2)
\]

Nhờ vậy, một điều kiện lọc kết hợp bằng OR có thể được phân tích thành hợp các tập kết quả. Điều kiện kết hợp bằng AND tương ứng với giao các nghịch ảnh.

### 9.3. Phân tích trạng thái chương trình

Giả sử hàm chuyển trạng thái:

\[
step:States\rightarrow States
\]

Với tập trạng thái an toàn Safe, nghịch ảnh:

\[
step^{-1}(Safe)
\]

là tập các trạng thái mà sau một bước chuyển sẽ đi đến trạng thái an toàn. Tập này có thể được dùng khi phân tích điều kiện trước của một bước chuyển.

Nếu cần tìm các trạng thái có thể đạt đến một nhóm trạng thái đích qua nhiều bước, ta có thể lặp phép nghịch ảnh và kết hợp các tập kết quả. Trong hệ thống không xác định, một quan hệ chuyển trạng thái tổng quát hơn có thể phù hợp hơn một hàm đơn trị; khi đó, cần định nghĩa rõ đang xét trạng thái có ít nhất một bước chuyển an toàn hay mọi bước chuyển đều an toàn.

### 9.4. Đồ họa và phép biến đổi hình học

Một phép biến đổi hình học có thể được mô hình hóa bằng hàm:

\[
T:\mathbb R^2\rightarrow\mathbb R^2
\]

Với một vùng S trên mặt phẳng, ảnh T(S) là vùng thu được sau phép biến đổi. Nghịch ảnh \(T^{-1}(U)\) của vùng U là tất cả điểm ban đầu được biến đổi vào U.

Ví dụ, nếu T tịnh tiến mọi điểm sang phải 3 đơn vị, nghịch ảnh của vùng có hoành độ từ 5 đến 8 là vùng ban đầu có hoành độ từ 2 đến 5. Trong đồ họa máy tính, nghịch ảnh giúp xác định điểm hoặc vùng nguồn tương ứng với một vùng đích.

### 9.5. Kiểm tra thuộc tính sau phép biến đổi

Giả sử một hàm encode ánh xạ thông điệp vào mã:

\[
encode:Messages\rightarrow Codes
\]

Nếu ValidCodes là tập mã được chấp nhận, thì:

\[
encode^{-1}(ValidCodes)
\]

là tập thông điệp tạo ra mã hợp lệ. Ảnh của một nhóm thông điệp S:

\[
encode(S)
\]

là tập mã có thể được tạo ra từ nhóm đó.

Hai khái niệm giúp tách câu hỏi về đầu vào khỏi câu hỏi về đầu ra. Chúng hữu ích trong đặc tả, kiểm thử và phân tích các bước chuyển đổi dữ liệu.

## 10. Quy trình tính ảnh và nghịch ảnh

Khi giải bài toán, hãy làm theo trình tự:

1. **Ghi rõ hàm.** Xác định \(f:A\rightarrow B\), không chỉ ghi công thức f(x).
2. **Xác định tập đang xét.** Ảnh nhận tập con của A; nghịch ảnh nhận tập con của B.
3. **Nếu tính ảnh:** lấy mọi x trong S, tính f(x), gom các kết quả thành tập và loại bỏ phần tử trùng.
4. **Nếu tính nghịch ảnh:** viết điều kiện \(f(x)\in T\), rồi giải để tìm tất cả x thuộc A.
5. **Kiểm tra miền.** Loại các nghiệm không thuộc miền xác định A.
6. **Dùng tính chất tập hợp.** Phân rã hợp, giao hoặc phần bù khi giúp việc tính toán đơn giản hơn.
7. **Kiểm tra kết quả.** Với ảnh, mọi giá trị phải thuộc B; với nghịch ảnh, mọi phần tử phải thuộc A và có ảnh nằm trong T.

Một lỗi thường gặp là chỉ giải phương trình \(f(x)=y\) cho một giá trị y rồi coi đó là nghịch ảnh của cả tập T. Với tập T gồm nhiều giá trị hoặc một khoảng, phải tìm tất cả x sao cho f(x) thuộc T.

## 11. Những lỗi thường gặp

**Nhầm đối miền với tập ảnh.** B là tập đầu ra được khai báo; \(f(A)\) là những giá trị hàm thực sự đạt được. Chúng chỉ bằng nhau khi f toàn ánh.

**Đảo nhầm chiều của ảnh và nghịch ảnh.** Ảnh nhận tập con của A và trả về tập con của B. Nghịch ảnh nhận tập con của B và trả về tập con của A.

**Cho rằng nghịch ảnh cần hàm ngược.** Nghịch ảnh của tập được định nghĩa với mọi hàm. Hàm ngược hai phía chỉ tồn tại khi hàm song ánh.

**Cho rằng mỗi đầu ra chỉ có một đầu vào.** Nếu hàm không đơn ánh, nhiều phần tử trong A có thể cùng ánh xạ đến một phần tử trong B. Vì vậy, nghịch ảnh của một phần tử có thể chứa nhiều đầu vào.

**Cho rằng ảnh bảo toàn giao.** Nói chung chỉ có \(f(S\cap T)\subseteq f(S)\cap f(T)\). Đẳng thức đúng với mọi S, T nếu f đơn ánh.

**Dùng phần bù sai tập nền.** Phần bù của T phải được hiểu trong B; phần bù của nghịch ảnh phải được hiểu trong A.

**Không loại nghiệm ngoài miền.** Khi giải điều kiện \(f(x)\in T\), nghiệm đại số vẫn phải thuộc miền xác định A mới được đưa vào nghịch ảnh.

**Nhầm ảnh của tập với danh sách giá trị có lặp.** Ảnh là một tập hợp, nên các giá trị đầu ra trùng nhau chỉ được tính một lần.

## 12. Bài tập tự kiểm tra

### Bài 1: Tính ảnh trên tập hữu hạn

Cho \(A=\{1,2,3,4\}\), \(B=\{a,b,c\}\), với \(f(1)=a\), \(f(2)=b\), \(f(3)=b\), \(f(4)=c\). Tính \(f(\{1,3,4\})\).

**Đáp án:** \(f(\{1,3,4\})=\{a,b,c\}\).

### Bài 2: Tính nghịch ảnh trên tập hữu hạn

Với cùng hàm ở Bài 1, tính \(f^{-1}(\{b,c\})\).

**Đáp án:** \(f^{-1}(\{b,c\})=\{2,3,4\}\), vì các đầu vào này được ánh xạ đến b hoặc c.

### Bài 3: Ảnh của hàm bình phương

Cho \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=x^2\). Tính \(f([-1,3])\).

**Đáp án:** Giá trị nhỏ nhất là 0 tại x = 0 và lớn nhất là 9 tại x = 3. Do đó \(f([-1,3])=[0,9]\).

### Bài 4: Nghịch ảnh của một khoảng

Với hàm ở Bài 3, tính \(f^{-1}([4,9])\).

**Đáp án:** Giải \(4\leq x^2\leq9\), được \(-3\leq x\leq-2\) hoặc \(2\leq x\leq3\). Vậy \(f^{-1}([4,9])=[-3,-2]\cup[2,3]\).

### Bài 5: Phân biệt nghịch ảnh và hàm ngược

Với \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=x^2\), biểu thức \(f^{-1}(\{4\})\) có nghĩa không? f có hàm ngược hai phía không?

**Đáp án:** Nghịch ảnh có nghĩa và bằng \(\{-2,2\}\). Hàm f không có hàm ngược hai phía vì không đơn ánh: \(f(-2)=f(2)\) nhưng \(-2\ne2\).

### Bài 6: Tính chất ảnh và nghịch ảnh

Với mọi hàm f và các tập con S, T của miền, mệnh đề nào luôn đúng: \(f(S\cap T)=f(S)\cap f(T)\) hay \(f(S\cap T)\subseteq f(S)\cap f(T)\)?

**Đáp án:** Mệnh đề bao hàm luôn đúng. Đẳng thức có thể sai nếu f không đơn ánh; ví dụ \(f(x)=x^2\), \(S=\{-1\}\), \(T=\{1\}\).

### Bài 7: Lọc dữ liệu

Cho \(department:Employees\rightarrow Departments\). Hãy diễn giải \(department^{-1}(\{Sales,Engineering\})\).

**Đáp án:** Đây là tập tất cả nhân viên thuộc phòng Sales hoặc Engineering. Không cần hàm department có hàm ngược.

## Kết luận

Ảnh của tập con S qua hàm f là tập các giá trị đầu ra được tạo ra từ những phần tử của S. Nghịch ảnh của tập con T là tập các đầu vào có giá trị đầu ra thuộc T. Ảnh bảo toàn phép hợp nhưng không nhất thiết bảo toàn phép giao; nghịch ảnh bảo toàn hợp, giao, phần bù và hiệu. Nghịch ảnh được định nghĩa với mọi hàm và không đòi hỏi hàm ngược. Khi phân biệt rõ miền xác định, đối miền và tập ảnh, người học có thể sử dụng hai phép toán này để mô tả phép biến đổi, lọc dữ liệu và chứng minh các tính chất của hàm trong khoa học máy tính.
