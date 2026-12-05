# Hàm đơn điệu giữa các tập có thứ tự

Khi so sánh các đối tượng, ta thường biết rằng một đối tượng “không lớn hơn” đối tượng khác, một tập con nằm trong tập khác, hoặc một số chia hết cho số khác. Những quan hệ như vậy tạo ra cấu trúc thứ tự trên tập hợp. Khi một hàm biến đổi các đối tượng có thứ tự, ta có thể hỏi liệu nó có giữ nguyên quan hệ thứ tự hay không.

Một hàm được gọi là **đơn điệu** (monotone, order-preserving) nếu mỗi khi đầu vào thứ nhất đứng trước đầu vào thứ hai theo thứ tự đã cho, đầu ra tương ứng cũng đứng trước nhau theo thứ tự ở tập đích. Ý tưởng này tổng quát hóa khái niệm hàm không giảm trên trục số sang các tập có thứ tự bộ phận, nơi không phải mọi cặp phần tử đều so sánh được.

Hàm đơn điệu là công cụ quan trọng trong lý thuyết thứ tự và dàn. Trong khoa học máy tính, chúng giúp chứng minh phép biến đổi dữ liệu bảo toàn quan hệ bao hàm, phân tích luồng dữ liệu, xây dựng thuật toán điểm bất động và xác minh các phép tính trên cấu trúc có thứ tự.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, xây dựng nền tảng toán học cho việc mô hình hóa quan hệ, cấu trúc thứ tự và lập luận về tính đúng đắn của thuật toán.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhắc lại khái niệm tập có thứ tự bộ phận và tập có thứ tự toàn phần.
- Phát biểu định nghĩa hàm đơn điệu giữa hai tập có thứ tự.
- Kiểm tra một hàm có bảo toàn thứ tự hay không bằng định nghĩa.
- Phân biệt hàm đơn điệu, hàm đơn điệu nghiêm ngặt, hàm đảo thứ tự và đẳng cấu thứ tự.
- Nhận diện những cặp phần tử không so sánh được trong một thứ tự bộ phận.
- Chứng minh hợp thành của các hàm đơn điệu vẫn là hàm đơn điệu.
- Phân tích ảnh hưởng của hàm đơn điệu lên thứ tự và các phép toán của dàn.
- Ứng dụng tính đơn điệu vào ánh xạ tập con, phân tích luồng dữ liệu và tính điểm bất động trên dàn hữu hạn.

## 1. Tập có thứ tự

Trước khi định nghĩa hàm đơn điệu, ta cần xác định thứ tự trên tập nguồn và tập đích. Một hàm có thể đơn điệu đối với một thứ tự nhưng không đơn điệu đối với thứ tự khác.

### 1.1. Quan hệ thứ tự bộ phận

Một quan hệ \(\leq\) trên tập P là **thứ tự bộ phận** (partial order) nếu thỏa ba tính chất:

1. **Phản xạ:** \(x\leq x\) với mọi \(x\in P\).
2. **Phản đối xứng:** nếu \(x\leq y\) và \(y\leq x\), thì \(x=y\).
3. **Bắc cầu:** nếu \(x\leq y\) và \(y\leq z\), thì \(x\leq z\).

Một tập cùng với quan hệ thứ tự bộ phận được gọi là **tập có thứ tự bộ phận** (partially ordered set, viết tắt là poset).

Ví dụ:

- Các số nguyên với quan hệ nhỏ hơn hoặc bằng.
- Các tập con của một tập U với quan hệ bao hàm \(\subseteq\).
- Các số nguyên dương với quan hệ chia hết: \(a\leq_{\mid}b\) khi \(a\mid b\).
- Các trạng thái hoặc cấu hình được sắp theo mức thông tin, mức quyền hoặc tập thuộc tính đã biết.

### 1.2. Thứ tự toàn phần và thứ tự bộ phận

Một thứ tự bộ phận là **thứ tự toàn phần** (total order, linear order) nếu mọi cặp x, y đều so sánh được: hoặc \(x\leq y\), hoặc \(y\leq x\).

Trên số thực, mọi cặp số đều so sánh được theo thứ tự thông thường. Nhưng trên tập con của U với quan hệ bao hàm, hai tập \(\{a\}\) và \(\{b\}\) không so sánh được nếu a khác b: không tập nào chứa tập còn lại.

Điểm khác biệt này quan trọng khi xét tính đơn điệu. Với thứ tự toàn phần, ta có thể nói đầu vào tăng hoặc giảm theo một trục. Với poset, hàm chỉ cần bảo toàn những cặp đã có quan hệ thứ tự; nó không bắt buộc phải tạo ra quan hệ giữa các cặp vốn không so sánh được.

### 1.3. Ví dụ về thứ tự bao hàm

Cho \(U=\{a,b\}\). Tập các tập con \(\mathcal P(U)\) với quan hệ bao hàm có bốn phần tử:

\[
\mathcal P(U)=\{\varnothing,\{a\},\{b\},\{a,b\}\}
\]

Ta có:

\[
\varnothing\subseteq\{a\}\subseteq\{a,b\}
\]

và:

\[
\varnothing\subseteq\{b\}\subseteq\{a,b\}
\]

Nhưng \(\{a\}\) và \(\{b\}\) không so sánh được. Đây là một poset, không phải thứ tự toàn phần.

Sơ đồ Hasse:

~~~mermaid
flowchart BT
    E["∅"] --> A["{a}"]
    E --> B["{b}"]
    A --> T["{a,b}"]
    B --> T
~~~

Sơ đồ chỉ vẽ các quan hệ bao hàm trực tiếp; hướng đi lên biểu diễn tập lớn hơn theo quan hệ bao hàm.

## 2. Định nghĩa hàm đơn điệu

Cho hai poset \((P,\leq_P)\) và \((Q,\leq_Q)\), cùng một hàm:

\[
f:P\rightarrow Q
\]

Hàm f được gọi là **đơn điệu** hoặc **bảo toàn thứ tự** nếu:

\[
\boxed{\forall x,y\in P,\quad
x\leq_P y\Rightarrow f(x)\leq_Q f(y)}
\]

Nói cách khác, nếu x đứng trước hoặc bằng y trong thứ tự nguồn, thì f(x) phải đứng trước hoặc bằng f(y) trong thứ tự đích.

Định nghĩa này phụ thuộc vào cả hai quan hệ thứ tự. Không thể kết luận f đơn điệu chỉ bằng cách nhìn công thức của f mà không biết thứ tự trên P và Q.

### 2.1. Trường hợp thứ tự thông thường trên số thực

Khi P và Q là các tập con của số thực với thứ tự \(\leq\), định nghĩa trở thành:

\[
x\leq y\Rightarrow f(x)\leq f(y)
\]

Đây chính là khái niệm hàm không giảm quen thuộc.

Ví dụ:

\[
f:\mathbb R\rightarrow\mathbb R,\qquad f(x)=3x+2
\]

Nếu \(x\leq y\), nhân hai vế với 3 và cộng 2, ta được:

\[
3x+2\leq3y+2
\]

Do đó f đơn điệu trên \(\mathbb R\).

### 2.2. Ví dụ hàm đơn điệu trên một miền nhưng không đơn điệu trên miền khác

Xét:

\[
f(x)=x^2
\]

Trên miền \([0,\infty)\), nếu \(0\leq x\leq y\), thì:

\[
x^2\leq y^2
\]

Vì vậy f đơn điệu trên \([0,\infty)\).

Nhưng trên toàn bộ \(\mathbb R\), f không đơn điệu. Chẳng hạn:

\[
-2\leq-1
\]

nhưng:

\[
f(-2)=4>1=f(-1)
\]

Một hàm có thể đơn điệu trên một miền và không đơn điệu trên miền lớn hơn. Miền xác định là một phần của phát biểu cần chứng minh.

### 2.3. Hàm hằng luôn đơn điệu

Cho \(c\in Q\) và định nghĩa:

\[
f(x)=c\quad\text{với mọi }x\in P
\]

Nếu \(x\leq_P y\), thì \(f(x)=c=f(y)\), nên \(f(x)\leq_Q f(y)\) theo tính phản xạ của thứ tự Q.

Do đó, mọi hàm hằng đều đơn điệu. Tuy nhiên, hàm hằng thường không đơn điệu nghiêm ngặt và không đơn ánh nếu miền có nhiều hơn một phần tử.

## 3. Cách kiểm tra tính đơn điệu

Để chứng minh một hàm f đơn điệu, ta cần chứng minh mệnh đề kéo theo theo định nghĩa:

\[
x\leq_P y\Rightarrow f(x)\leq_Q f(y)
\]

Một quy trình thực hành:

1. Ghi rõ thứ tự trên tập nguồn P và tập đích Q.
2. Lấy hai phần tử x, y tùy ý trong P.
3. Giả sử \(x\leq_P y\).
4. Dùng định nghĩa hoặc tính chất của thứ tự để suy ra quan hệ giữa f(x) và f(y).
5. Kết luận điều kiện đúng với mọi cặp x, y.

Nếu muốn chứng minh một hàm **không** đơn điệu, chỉ cần tìm một phản ví dụ gồm hai phần tử:

\[
x\leq_P y\quad\text{nhưng}\quad f(x)\not\leq_Q f(y)
\]

### 3.1. Ví dụ: hàm bình phương trên số không âm

Xét \(f:[0,\infty)\rightarrow[0,\infty)\), \(f(x)=x^2\).

Lấy \(x,y\in[0,\infty)\) và giả sử \(x\leq y\). Vì x, y không âm:

\[
y^2-x^2=(y-x)(y+x)\geq0
\]

Suy ra \(x^2\leq y^2\), tức \(f(x)\leq f(y)\). Vậy f đơn điệu.

Chứng minh dùng điều kiện x, y không âm. Nếu bỏ điều kiện này, tích \((y-x)(y+x)\) không nhất thiết không âm.

### 3.2. Ví dụ: hàm tập ảnh bảo toàn bao hàm

Cho một hàm bất kỳ \(h:U\rightarrow V\). Ta có hàm trên các tập con:

\[
\widehat h:\mathcal P(U)\rightarrow\mathcal P(V),
\qquad \widehat h(S)=h(S)
\]

Trong đó:

\[
h(S)=\{h(x)\mid x\in S\}
\]

Xét thứ tự bao hàm trên cả \(\mathcal P(U)\) và \(\mathcal P(V)\). Nếu \(S\subseteq T\), thì mọi phần tử của S cũng thuộc T. Vì vậy, mọi ảnh h(x) với x thuộc S cũng xuất hiện trong h(T):

\[
h(S)\subseteq h(T)
\]

Do đó, \(\widehat h\) là hàm đơn điệu đối với thứ tự bao hàm.

Điều này đúng với mọi hàm h, không cần h đơn ánh hoặc toàn ánh.

### 3.3. Ví dụ: hàm nghịch ảnh cũng bảo toàn bao hàm

Với cùng hàm \(h:U\rightarrow V\), xét:

\[
\widehat{h^{-1}}:\mathcal P(V)\rightarrow\mathcal P(U)
\]

được định nghĩa:

\[
\widehat{h^{-1}}(T)=h^{-1}(T)
=\{x\in U\mid h(x)\in T\}
\]

Nếu \(T_1\subseteq T_2\), mọi x có h(x) thuộc T1 cũng có h(x) thuộc T2. Do đó:

\[
h^{-1}(T_1)\subseteq h^{-1}(T_2)
\]

Nghịch ảnh cũng là một hàm đơn điệu theo thứ tự bao hàm.

## 4. Đơn điệu, đơn điệu nghiêm ngặt và đảo thứ tự

Các khái niệm này liên quan nhưng không đồng nghĩa.

### 4.1. Đơn điệu không giảm

Hàm f đơn điệu nếu:

\[
x\leq_P y\Rightarrow f(x)\leq_Q f(y)
\]

Đầu ra có thể bằng nhau ngay cả khi hai đầu vào khác nhau.

### 4.2. Bảo toàn thứ tự nghiêm ngặt

Một cách tăng cường điều kiện đơn điệu là yêu cầu:

\[
x<_P y\Rightarrow f(x)<_Q f(y)
\]

với \(x<_P y\) được hiểu là \(x\leq_P y\) và \(x\ne y\). Khi đó, f bảo toàn quan hệ thứ tự nghiêm ngặt.

Trên các tập có thứ tự toàn phần, điều kiện này tương ứng với hàm tăng nghiêm ngặt. Nó kéo theo tính đơn điệu và đơn ánh.

Trên poset tổng quát, điều kiện này chỉ ràng buộc các cặp so sánh được theo chiều nghiêm ngặt; hai phần tử không so sánh được vẫn có thể có cùng ảnh. Vì vậy, trên poset tổng quát, bảo toàn thứ tự nghiêm ngặt chưa chắc kéo theo đơn ánh.

### 4.3. Hàm đảo thứ tự

Hàm f được gọi là **đảo thứ tự** (order-reversing, antitone) nếu:

\[
x\leq_P y\Rightarrow f(y)\leq_Q f(x)
\]

Ví dụ, trên \(\mathbb R\), hàm \(f(x)=-x\) đảo thứ tự:

\[
x\leq y\Rightarrow -y\leq-x
\]

Hàm đảo thứ tự không phải hàm đơn điệu theo định nghĩa bảo toàn thứ tự, trừ trường hợp đặc biệt mà các quan hệ đầu ra đồng thời thỏa hai chiều.

### 4.4. Hàm hằng và hàm đơn điệu nghiêm ngặt

Hàm hằng luôn đơn điệu nhưng không bảo toàn thứ tự nghiêm ngặt nếu miền có hai phần tử khác nhau có thể so sánh. Ví dụ, \(f(x)=5\) cho mọi x làm mọi đầu ra bằng nhau.

Điều này cho thấy đơn điệu không đồng nghĩa với tăng nghiêm ngặt.

## 5. Đẳng cấu thứ tự và phép nhúng thứ tự

Một hàm đơn điệu chỉ bảo đảm chiều từ thứ tự nguồn sang thứ tự đích. Nó không nhất thiết giữ lại toàn bộ thông tin về thứ tự.

### 5.1. Hàm phản ánh thứ tự

Hàm f được gọi là **phản ánh thứ tự** (order-reflecting) nếu:

\[
f(x)\leq_Q f(y)\Rightarrow x\leq_P y
\]

Nếu f vừa bảo toàn vừa phản ánh thứ tự, ta có:

\[
x\leq_P y
\quad\Longleftrightarrow\quad
f(x)\leq_Q f(y)
\]

Khi đó, f là một **phép nhúng thứ tự** (order embedding). Với poset, phép nhúng thứ tự là đơn ánh: nếu f(x) = f(y), ta có cả \(f(x)\leq f(y)\) và \(f(y)\leq f(x)\); phản ánh thứ tự cho \(x\leq y\) và \(y\leq x\), rồi tính phản đối xứng suy ra x = y.

### 5.2. Đẳng cấu thứ tự

Một **đẳng cấu thứ tự** (order isomorphism) là một song ánh bảo toàn thứ tự và có hàm ngược cũng bảo toàn thứ tự. Tương đương, f là song ánh và:

\[
x\leq_P y
\quad\Longleftrightarrow\quad
f(x)\leq_Q f(y)
\]

Hai poset đẳng cấu thứ tự có cùng cấu trúc thứ tự; chúng có thể dùng các tên phần tử khác nhau nhưng có cùng cách sắp xếp và quan hệ so sánh.

Ví dụ, tập \(\{1,2,3\}\) với thứ tự thông thường và tập \(\{a,b,c\}\) với thứ tự \(a\preceq b\preceq c\) đẳng cấu qua ánh xạ 1 sang a, 2 sang b và 3 sang c.

### 5.3. So sánh các loại ánh xạ

| Loại ánh xạ | Điều kiện | Ý nghĩa |
|---|---|---|
| Đơn điệu | \(x\leq y\Rightarrow f(x)\leq f(y)\) | Bảo toàn thứ tự |
| Bảo toàn nghiêm ngặt | \(x<y\Rightarrow f(x)<f(y)\) | Giữ thứ tự nghiêm ngặt |
| Đảo thứ tự | \(x\leq y\Rightarrow f(y)\leq f(x)\) | Đảo chiều thứ tự |
| Phản ánh thứ tự | \(f(x)\leq f(y)\Rightarrow x\leq y\) | Không tạo quan hệ thứ tự giả |
| Nhúng thứ tự | Bảo toàn và phản ánh | Giữ nguyên cấu trúc so sánh |
| Đẳng cấu thứ tự | Song ánh và hai chiều bảo toàn | Hai poset có cùng cấu trúc thứ tự |

## 6. Các tính chất của hàm đơn điệu

### 6.1. Hợp thành của các hàm đơn điệu

Cho ba poset P, Q, R và hai hàm:

\[
f:P\rightarrow Q,\qquad g:Q\rightarrow R
\]

Nếu f và g đều đơn điệu thì hàm hợp \(g\circ f\) cũng đơn điệu.

**Chứng minh.** Lấy \(x,y\in P\) và giả sử \(x\leq_P y\). Vì f đơn điệu:

\[
f(x)\leq_Q f(y)
\]

Vì g đơn điệu:

\[
g(f(x))\leq_R g(f(y))
\]

Theo định nghĩa hàm hợp:

\[
(g\circ f)(x)\leq_R(g\circ f)(y)
\]

Vậy \(g\circ f\) đơn điệu. \(\square\)

Tính chất này cho phép chia một phép biến đổi phức tạp thành nhiều bước nhỏ. Nếu mỗi bước đều bảo toàn thứ tự, toàn bộ chuỗi biến đổi cũng bảo toàn thứ tự.

### 6.2. Hàm đồng nhất và hàm hằng

Hàm đồng nhất:

\[
id_P:P\rightarrow P,\qquad id_P(x)=x
\]

luôn đơn điệu vì nó giữ nguyên mọi phần tử và mọi quan hệ thứ tự.

Hàm hằng cũng luôn đơn điệu như đã chứng minh. Hai ví dụ này hữu ích khi xây dựng các phép biến đổi đơn điệu cơ bản.

### 6.3. Ảnh của phần tử nhỏ nhất và lớn nhất

Giả sử P có phần tử nhỏ nhất \(\bot\), nghĩa là:

\[
\bot\leq_P x\quad\text{với mọi }x\in P
\]

Nếu f đơn điệu, ta có:

\[
f(\bot)\leq_Q f(x)\quad\text{với mọi }x\in P
\]

Vì vậy, f(\(\bot\)) là phần tử nhỏ nhất của tập ảnh f(P), dù chưa chắc là phần tử nhỏ nhất của toàn bộ Q.

Tương tự, nếu P có phần tử lớn nhất \(\top\), thì f(\(\top\)) là phần tử lớn nhất của f(P).

Không thể kết luận f(\(\bot\)) bằng phần tử nhỏ nhất của Q nếu f không toàn ánh hoặc không có điều kiện bổ sung.

### 6.4. Hàm đơn điệu không nhất thiết bảo toàn hợp và giao

Nếu P và Q là các dàn, chúng có phép gặp (meet) và phép nối (join). Một hàm đơn điệu chỉ cần bảo toàn thứ tự; nó không nhất thiết bảo toàn hai phép toán này.

Xét:

\[
P=\mathcal P(\{a,b\}),\qquad Q=\{0,1\}
\]

với thứ tự bao hàm trên P và \(0<1\) trên Q. Định nghĩa:

\[
f(S)=
\begin{cases}
0 & \text{nếu }S=\varnothing,\\
1 & \text{nếu }S\ne\varnothing.
\end{cases}
\]

Nếu \(S\subseteq T\), việc S không rỗng kéo theo T không rỗng; do đó \(f(S)\leq f(T)\). Nếu S rỗng thì \(f(S)=0\leq f(T)\). Vậy f đơn điệu.

Nhưng với \(S=\{a\}\), \(T=\{b\}\):

\[
S\cap T=\varnothing,\qquad f(S\cap T)=0
\]

trong khi:

\[
f(S)\wedge f(T)=1\wedge1=1
\]

Do đó:

\[
f(S\cap T)\ne f(S)\wedge f(T)
\]

Hàm f bảo toàn thứ tự nhưng không bảo toàn phép gặp. Muốn có tính chất bảo toàn meet hoặc join, ta cần yêu cầu mạnh hơn tính đơn điệu.

## 7. Hàm đơn điệu giữa các dàn

Một **dàn** (lattice) là poset trong đó mọi cặp phần tử x, y đều có:

- **Meet** \(x\wedge y\): cận dưới lớn nhất của x và y.
- **Join** \(x\vee y\): cận trên nhỏ nhất của x và y.

Ví dụ, tập lũy thừa \(\mathcal P(U)\) với thứ tự bao hàm là một dàn:

\[
S\wedge T=S\cap T,\qquad S\vee T=S\cup T
\]

Tập các số nguyên với thứ tự chia hết cũng là một dàn nếu xét các số nguyên dương: meet là ước chung lớn nhất và join là bội chung nhỏ nhất.

### 7.1. Bảo toàn thứ tự và bảo toàn cấu trúc dàn

Cho hai dàn P và Q. Hàm f đơn điệu nếu:

\[
x\leq_P y\Rightarrow f(x)\leq_Q f(y)
\]

Hàm f được gọi là bảo toàn meet nếu:

\[
f(x\wedge y)=f(x)\wedge f(y)
\]

và bảo toàn join nếu:

\[
f(x\vee y)=f(x)\vee f(y)
\]

Hai điều kiện bảo toàn phép toán mạnh hơn tính đơn điệu trong nhiều cấu trúc. Nếu f bảo toàn meet và join, thì f đơn điệu: từ \(x\leq y\), ta có \(x\wedge y=x\), nên:

\[
f(x)=f(x\wedge y)=f(x)\wedge f(y)
\]

Suy ra \(f(x)\leq f(y)\).

Chiều ngược lại không đúng nói chung, như ví dụ hàm kiểm tra tập có rỗng hay không ở phần trước.

### 7.2. Ánh xạ đơn điệu trên tập các tập con

Tập lũy thừa \(\mathcal P(U)\) là mô hình quen thuộc của một dàn. Một hàm:

\[
F:\mathcal P(U)\rightarrow\mathcal P(U)
\]

đơn điệu khi:

\[
S\subseteq T\Rightarrow F(S)\subseteq F(T)
\]

Ý nghĩa: nếu T chứa ít nhất toàn bộ thông tin của S, thì kết quả F(T) không được mất các quan hệ bao hàm đã có trong F(S).

Đây là một điều kiện hữu ích khi F biểu diễn bước suy luận, bước phân tích dữ liệu hoặc một phép mở rộng tập thông tin.

## 8. Điểm bất động của hàm đơn điệu

Với hàm \(f:P\rightarrow P\), một phần tử x được gọi là **điểm bất động** (fixed point) nếu:

\[
f(x)=x
\]

Ta có thể tìm điểm bất động bằng cách lặp:

\[
x_0=\bot,\qquad x_{n+1}=f(x_n)
\]

trong đó \(\bot\) là phần tử nhỏ nhất của P.

Nếu P là một dàn hữu hạn và f đơn điệu, dãy lặp này tăng theo thứ tự và cuối cùng ổn định tại một điểm bất động.

### 8.1. Vì sao dãy lặp không giảm?

Vì \(\bot\) là phần tử nhỏ nhất:

\[
x_0=\bot\leq f(\bot)=x_1
\]

Giả sử \(x_n\leq x_{n+1}\). Do f đơn điệu:

\[
f(x_n)\leq f(x_{n+1})
\]

Theo định nghĩa dãy:

\[
x_{n+1}\leq x_{n+2}
\]

Theo quy nạp, ta có:

\[
x_0\leq x_1\leq x_2\leq\cdots
\]

### 8.2. Vì sao dãy phải ổn định?

P hữu hạn nên không thể có một dãy tăng nghiêm ngặt vô hạn gồm các phần tử khác nhau. Vì dãy không giảm, đến một chỉ số k nào đó phải có:

\[
x_k=x_{k+1}
\]

Nhưng \(x_{k+1}=f(x_k)\), do đó:

\[
f(x_k)=x_k
\]

Vậy \(x_k\) là điểm bất động.

### 8.3. Điểm bất động nhỏ nhất

Trong một dàn hữu hạn, điểm bất động thu được khi bắt đầu từ \(\bot\) còn là điểm bất động nhỏ nhất.

Thật vậy, lấy một điểm bất động bất kỳ y, tức \(f(y)=y\). Vì \(\bot\leq y\), ta có \(x_0\leq y\). Nếu \(x_n\leq y\), tính đơn điệu cho:

\[
x_{n+1}=f(x_n)\leq f(y)=y
\]

Theo quy nạp, mọi \(x_n\leq y\). Khi dãy ổn định tại \(x_k\), ta vẫn có \(x_k\leq y\). Vì y là điểm bất động tùy ý, \(x_k\) là điểm bất động nhỏ nhất.

Kết quả này là phiên bản hữu hạn của ý tưởng tìm điểm bất động trong lý thuyết thứ tự. Với dàn vô hạn, muốn bảo đảm tồn tại và thu được điểm bất động bằng phép lặp, ta cần thêm các điều kiện thích hợp về tính đầy đủ và tính liên tục của hàm.

## 9. Ứng dụng trong khoa học máy tính

Tính đơn điệu đặc biệt hữu ích khi trạng thái chương trình hoặc dữ liệu được sắp theo mức thông tin, mức quyền hoặc tập các sự kiện đã biết.

### 9.1. Phân tích luồng dữ liệu

Trong phân tích luồng dữ liệu tĩnh, ta thường tính các thuộc tính có thể có tại mỗi điểm của chương trình. Ví dụ, một tập biến đã được gán giá trị chắc chắn, một tập biểu thức có thể xuất hiện hoặc một tập quyền truy cập có thể được suy ra.

Ta có thể mô hình hóa trạng thái phân tích bằng một phần tử của dàn, thường là tập con của một tập hữu hạn U. Thứ tự bao hàm biểu diễn mức thông tin:

\[
S\subseteq T
\]

nghĩa là T chứa ít nhất các thuộc tính có trong S.

Một hàm chuyển trạng thái F được thiết kế đơn điệu nếu:

\[
S\subseteq T\Rightarrow F(S)\subseteq F(T)
\]

Khi thông tin đầu vào tăng, kết quả phân tích không được tự ý mất các kết luận đã suy ra từ trạng thái nhỏ hơn. Tính đơn điệu giúp bảo đảm quá trình lặp cập nhật có cấu trúc và có thể được phân tích bằng lý thuyết điểm bất động.

### 9.2. Ví dụ: lan truyền quyền truy cập

Giả sử U là tập hữu hạn các quyền. Một trạng thái S là tập quyền hiện có. Quy tắc F bổ sung các quyền suy ra từ những quyền đã có. Nếu quy tắc được thiết kế sao cho thêm quyền vào đầu vào không làm mất quyền suy ra trước đó, ta có:

\[
S\subseteq T\Rightarrow F(S)\subseteq F(T)
\]

F là đơn điệu.

Ta có thể bắt đầu từ tập quyền ban đầu và lặp F cho đến khi không còn quyền mới được thêm. Nếu tập U hữu hạn và mỗi vòng lặp thực hiện hữu hạn, quá trình tăng dần sẽ ổn định sau hữu hạn lần cập nhật.

Điều này không có nghĩa mọi chính sách phân quyền đều đơn điệu. Một quy tắc thu hồi quyền hoặc ưu tiên phủ định có thể làm kết quả giảm khi đầu vào tăng. Khi đó, cần chọn mô hình thứ tự và phương pháp phân tích phù hợp với ngữ nghĩa chính sách.

### 9.3. Hợp thành các bước phân tích

Một quy trình phân tích có thể gồm nhiều hàm:

\[
F_1:P\rightarrow Q,\qquad
F_2:Q\rightarrow R,\qquad
F_3:R\rightarrow S
\]

Nếu từng hàm đều đơn điệu, hàm hợp:

\[
F_3\circ F_2\circ F_1
\]

cũng đơn điệu. Vì vậy, ta có thể chứng minh từng bước cục bộ thay vì phải phân tích toàn bộ quy trình cùng lúc.

### 9.4. Kiểm tra đơn điệu trên poset hữu hạn

Nếu P và Q hữu hạn và bảng quan hệ thứ tự đã biết, có thể kiểm tra trực tiếp định nghĩa bằng cách duyệt mọi cặp phần tử:

~~~text
isMonotone(P, Q, orderP, orderQ, f):
    for x in P:
        for y in P:
            if orderP(x, y):
                if not orderQ(f(x), f(y)):
                    return false
    return true
~~~

Nếu P có n phần tử, cách kiểm tra trực tiếp xét \(n^2\) cặp đầu vào. Với poset nhỏ, cách này đơn giản và dễ xác minh. Với cấu trúc lớn, ta có thể tận dụng biểu diễn Hasse hoặc chỉ kiểm tra các cặp phủ (cover relations): nếu mọi cạnh trực tiếp của sơ đồ Hasse được bảo toàn và quan hệ thứ tự là bắc cầu, thì mọi quan hệ thứ tự cũng được bảo toàn.

## 10. Những lỗi thường gặp

**Không ghi thứ tự của tập nguồn và tập đích.** Tính đơn điệu luôn được xét tương đối với hai quan hệ thứ tự cụ thể. Cùng một hàm có thể đơn điệu theo một thứ tự và không đơn điệu theo thứ tự khác.

**Chỉ xét các giá trị đầu vào liền kề trong khi chưa có lý do.** Định nghĩa yêu cầu mọi cặp x, y thỏa \(x\leq y\). Chỉ có thể giảm số cặp cần kiểm tra nếu chứng minh được quan hệ thứ tự được sinh từ các cặp phủ hoặc một cấu trúc tương đương.

**Nhầm đơn điệu với đơn ánh.** Hàm hằng là đơn điệu nhưng không đơn ánh nếu miền có nhiều phần tử.

**Nhầm đơn điệu với tăng nghiêm ngặt.** Đơn điệu cho phép \(f(x)=f(y)\) dù \(x<y\).

**Cho rằng mọi cặp trong poset đều so sánh được.** Trong thứ tự bộ phận, có những cặp không so sánh được. Định nghĩa đơn điệu không đặt thêm điều kiện cho các cặp đó.

**Nhầm bảo toàn thứ tự với phản ánh thứ tự.** Bảo toàn là chiều từ x ≤ y sang f(x) ≤ f(y); phản ánh là chiều ngược lại. Muốn có phép nhúng thứ tự, cần cả hai.

**Nhầm hàm đảo thứ tự với hàm đơn điệu.** Hàm đảo thứ tự chuyển quan hệ theo chiều ngược lại. Ví dụ \(f(x)=-x\) trên số thực.

**Cho rằng hàm đơn điệu phải bảo toàn meet và join.** Đơn điệu chỉ yêu cầu bảo toàn thứ tự. Bảo toàn các phép toán của dàn là điều kiện mạnh hơn.

**Dùng kết quả điểm bất động khi thiếu giả thiết.** Lập luận dãy tăng ổn định ở phần trên dựa vào poset hữu hạn có phần tử nhỏ nhất và hàm đơn điệu. Với poset vô hạn, cần thêm điều kiện.

## 11. Quy trình giải bài toán về hàm đơn điệu

Khi kiểm tra hoặc xây dựng một hàm đơn điệu, hãy làm theo các bước:

1. **Xác định poset nguồn và đích.** Ghi tập nền cùng quan hệ thứ tự trên từng tập.
2. **Viết định nghĩa bảo toàn thứ tự.** Xác định rõ giả thiết \(x\leq_P y\) và kết luận cần chứng minh.
3. **Chọn cặp phần tử tùy ý.** Không chỉ kiểm tra ví dụ riêng lẻ nếu cần chứng minh tổng quát.
4. **Dùng cấu trúc của thứ tự.** Có thể dùng bất đẳng thức, bao hàm tập hợp, quan hệ chia hết hoặc các cặp phủ trong sơ đồ Hasse.
5. **Nếu muốn bác bỏ, tìm phản ví dụ.** Chỉ cần một cặp x, y làm sai điều kiện.
6. **Kiểm tra yêu cầu mạnh hơn.** Xác định bài toán chỉ cần đơn điệu hay cần đơn ánh, toàn ánh, bảo toàn nghiêm ngặt, phản ánh thứ tự hoặc bảo toàn meet/join.
7. **Khi có phép hợp, kiểm tra từng thành phần.** Hợp thành của các hàm đơn điệu tiếp tục đơn điệu.
8. **Nếu dùng lặp điểm bất động, nêu rõ giả thiết.** Kiểm tra poset có hữu hạn hay có điều kiện đầy đủ phù hợp, có phần tử khởi đầu nhỏ nhất và hàm có đơn điệu không.

## 12. Bài tập tự kiểm tra

### Bài 1: Kiểm tra hàm trên số thực

Cho \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=5x-1\). Chứng minh f đơn điệu.

**Đáp án:** Nếu \(x\leq y\), nhân hai vế với 5 rồi trừ 1 cho \(5x-1\leq5y-1\). Do đó f đơn điệu.

### Bài 2: Tìm miền đơn điệu

Hàm \(f(x)=x^2\) đơn điệu trên \(\mathbb R\) không? Hàm có đơn điệu trên \([0,\infty)\) không?

**Đáp án:** Không đơn điệu trên toàn bộ \(\mathbb R\), vì \(-2\leq-1\) nhưng \(4>1\). Hàm đơn điệu trên \([0,\infty)\), vì với \(0\leq x\leq y\), ta có \(x^2\leq y^2\).

### Bài 3: Hàm trên tập lũy thừa

Cho \(h:U\rightarrow V\) là một hàm bất kỳ. Chứng minh ánh xạ \(S\mapsto h(S)\) đơn điệu theo thứ tự bao hàm.

**Đáp án:** Nếu \(S\subseteq T\), mọi x thuộc S cũng thuộc T. Vì vậy mọi h(x) thuộc h(S) cũng thuộc h(T), suy ra \(h(S)\subseteq h(T)\).

### Bài 4: Phân biệt đơn điệu và nghiêm ngặt

Hàm hằng \(f(x)=7\) trên \(\mathbb R\) có đơn điệu không? Có bảo toàn thứ tự nghiêm ngặt không?

**Đáp án:** Có đơn điệu vì mọi đầu ra bằng nhau. Không bảo toàn thứ tự nghiêm ngặt, vì nếu \(x<y\) thì \(f(x)=f(y)=7\), không có \(f(x)<f(y)\).

### Bài 5: Hàm đảo thứ tự

Cho \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=-3x\). Nếu \(x\leq y\), quan hệ giữa f(x) và f(y) là gì?

**Đáp án:** Nhân bất đẳng thức với -3 làm đổi chiều, nên \(-3y\leq-3x\), tức \(f(y)\leq f(x)\). Hàm đảo thứ tự.

### Bài 6: Kiểm tra thứ tự bao hàm

Cho \(P=\mathcal P(\{a,b\})\) với thứ tự bao hàm và \(f(S)=1\) nếu S không rỗng, \(f(S)=0\) nếu S rỗng. Hàm f có đơn điệu từ P đến \(\{0<1\}\) không?

**Đáp án:** Có. Nếu \(S\subseteq T\) và S không rỗng thì T cũng không rỗng, nên f(S) = f(T) = 1. Nếu S rỗng thì f(S) = 0 ≤ f(T). Vì vậy f đơn điệu.

### Bài 7: Điểm bất động

Cho poset hữu hạn \(P=\{0,1,2,3\}\) với thứ tự thông thường và hàm \(f(x)=\min(x+1,3)\). Bắt đầu từ phần tử nhỏ nhất 0, hãy liệt kê dãy lặp cho đến khi ổn định.

**Đáp án:** \(x_0=0\), \(x_1=1\), \(x_2=2\), \(x_3=3\), \(x_4=3\). Dãy ổn định tại 3 và \(f(3)=3\), nên 3 là điểm bất động.

## Kết luận

Hàm đơn điệu giữa hai tập có thứ tự là hàm bảo toàn quan hệ thứ tự: nếu x ≤ y ở tập nguồn thì f(x) ≤ f(y) ở tập đích. Khái niệm này áp dụng cho cả thứ tự toàn phần lẫn thứ tự bộ phận, vì vậy cần xác định rõ quan hệ thứ tự trước khi kiểm tra một hàm. Hàm đơn điệu khác với hàm tăng nghiêm ngặt, hàm đảo thứ tự, phép nhúng và đẳng cấu thứ tự. Tính chất hợp thành cho phép chứng minh một quy trình nhiều bước vẫn bảo toàn thứ tự; trên dàn hữu hạn, hàm đơn điệu còn hỗ trợ lặp tìm điểm bất động. Những ý tưởng này là nền tảng cho phân tích luồng dữ liệu, lan truyền thông tin và xác minh các phép biến đổi trong khoa học máy tính.
