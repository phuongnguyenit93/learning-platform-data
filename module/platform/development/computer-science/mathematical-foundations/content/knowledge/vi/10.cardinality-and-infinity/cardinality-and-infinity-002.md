# So sánh lực lượng bằng đơn ánh và song ánh

Với tập hữu hạn, ta có thể đếm số phần tử rồi so sánh hai con số. Với tập vô hạn, việc ghép các phần tử bằng hàm trở thành công cụ cơ bản: có thể đặt mỗi phần tử của tập này vào một vị trí riêng trong tập kia hay không, và có thể ghép đôi mà không bỏ sót bên nào hay không?

Hai loại hàm giữ vai trò chính là:

- **Đơn ánh:** giúp chứng minh một tập không có lực lượng lớn hơn tập kia.
- **Song ánh:** giúp chứng minh hai tập có cùng lực lượng.

Phương pháp này cũng làm rõ vì sao một tập vô hạn có thể cùng lực lượng với một tập con thực sự của nó.

## 1. Lực lượng và ý nghĩa của việc ghép đôi

Ký hiệu $|A|$ biểu diễn lực lượng của tập $A$.

Với tập hữu hạn, lực lượng chính là số phần tử. Chẳng hạn:

$$
|\{a,b,c\}|=3.
$$

Hai tập không cần có cùng phần tử để có cùng lực lượng. Ví dụ $\{1,2,3\}$ và $\{a,b,c\}$ có thể được ghép:

$$
1\leftrightarrow a,
\qquad2\leftrightarrow b,
\qquad3\leftrightarrow c.
$$

Ý tưởng ghép đôi này mở rộng sang tập vô hạn mà không cần kết thúc một quá trình đếm từng phần tử.

Trong bài, quy ước:

$$
\mathbb N=\{0,1,2,\ldots\}.
$$

## 2. Đơn ánh biểu diễn không lớn hơn về lực lượng

Ta viết:

$$
|A|\le|B|
$$

khi tồn tại một đơn ánh:

$$
f:A\to B.
$$

Đơn ánh nghĩa là:

$$
f(x_1)=f(x_2)\rightarrow x_1=x_2.
$$

Mỗi phần tử của $A$ được gán một vị trí riêng trong $B$. Không có hai phần tử phân biệt của $A$ phải dùng chung một vị trí.

Một số phần tử của $B$ có thể chưa được dùng. Điều đó không ảnh hưởng kết luận $|A|\le|B|$.

### 2.1. Ví dụ hữu hạn

Cho:

$$
A=\{a,b\},
\qquad B=\{1,2,3\}.
$$

Định nghĩa:

$$
f(a)=1,\qquad f(b)=2.
$$

Đây là đơn ánh, nên $|A|\le|B|$. Phần tử 3 chưa được dùng vẫn phù hợp với yêu cầu.

### 2.2. Tập con cho một đơn ánh tự nhiên

Nếu $A\subseteq B$, hàm bao hàm:

$$
i:A\to B,\qquad i(a)=a
$$

là đơn ánh. Do đó:

$$
A\subseteq B\rightarrow |A|\le|B|.
$$

Nhưng bao hàm thực sự $A\subsetneq B$ chưa tự cho lực lượng nhỏ hơn nghiêm ngặt khi các tập vô hạn.

### 2.3. Hướng của hàm phải khớp với kết luận

Muốn chứng minh $|A|\le|B|$, cần đặt các phần tử của $A$ vào $B$, tức xây dựng đơn ánh **từ $A$ sang $B$**.

Đơn ánh theo chiều ngược chứng minh bất đẳng thức ngược. Ghi rõ miền và tập đích giúp tránh đảo hướng khi so sánh.

## 3. Song ánh biểu diễn cùng lực lượng

Ta viết:

$$
|A|=|B|
$$

khi tồn tại một song ánh:

$$
f:A\to B.
$$

Song ánh vừa đơn ánh vừa toàn ánh:

- Mỗi phần tử của $A$ có một đối tác riêng trong $B$.
- Mọi phần tử của $B$ đều được ghép với một phần tử của $A$.

Tương đương:

$$
\forall b\in B\;\exists!a\in A:\quad f(a)=b.
$$

Không cần tất cả các hàm từ $A$ sang $B$ đều song ánh. Chỉ cần tìm được **một** song ánh.

Cũng không cần song ánh đó duy nhất. Có thể có nhiều cách ghép đôi cùng chứng minh một đẳng thức lực lượng.

### Hai cách chứng minh một ứng viên là song ánh

1. Chứng minh đơn ánh và toàn ánh riêng.
2. Đưa ra hàm ngược và kiểm tra hai hợp thành là các hàm đồng nhất.

Cách thứ hai thường thuận tiện khi công thức ghép và công thức khôi phục đều rõ ràng.

## 4. Số tự nhiên và tập số chẵn có cùng lực lượng

Đặt:

$$
E=\{0,2,4,6,\ldots\}.
$$

Tập $E$ là tập con thực sự của $\mathbb N$. Xét:

$$
f:\mathbb N\to E,\qquad f(n)=2n.
$$

### 4.1. Đơn ánh

Nếu $f(m)=f(n)$ thì $2m=2n$, nên $m=n$.

### 4.2. Toàn ánh lên E

Lấy $e\in E$ tùy ý. Vì $e$ chẵn và không âm, có $n\in\mathbb N$ sao cho $e=2n$. Do đó $f(n)=e$.

Vậy $f$ song ánh và:

$$
|\mathbb N|=|E|.
$$

Bảng ghép đôi có dạng:

| Số tự nhiên | Số chẵn tương ứng |
|---:|---:|
| 0 | 0 |
| 1 | 2 |
| 2 | 4 |
| 3 | 6 |
| $n$ | $2n$ |

### 4.3. Vì sao không mâu thuẫn với bao hàm?

Bao hàm nói về phần tử nào nằm trong tập nào. Lực lượng nói về sự tồn tại của cách ghép đôi.

Trong tập hữu hạn, bỏ đi ít nhất một phần tử làm giảm lực lượng. Tập vô hạn có thể được ghép lại để vẫn dùng mỗi phần tử của hai phía đúng một lần.

Điều này không có nghĩa hai tập bằng nhau:

$$
E\ne\mathbb N,
$$

vì chẳng hạn $1\in\mathbb N$ nhưng $1\notin E$. Chúng chỉ có cùng lực lượng.

## 5. Một đơn ánh không toàn ánh chưa chứng minh nhỏ hơn nghiêm ngặt

Xét cùng công thức:

$$
f:\mathbb N\to\mathbb N,\qquad f(n)=2n.
$$

Hàm đơn ánh nhưng không toàn ánh vì bỏ sót các số lẻ. Tuy nhiên, miền và tập đích ở đây đều là $\mathbb N$, nên rõ ràng chúng có cùng lực lượng; hàm đồng nhất là một song ánh khác.

Vì vậy không thể lập luận:

> Đã tìm được một đơn ánh bỏ sót phần tử đích, nên lực lượng miền nhỏ hơn lực lượng đích.

Hàm đang xét có thể không dùng hết tập đích, trong khi một cách ghép khác dùng hết.

Để viết:

$$
|A|<|B|,
$$

cần chứng minh:

1. Có một đơn ánh từ $A$ sang $B$.
2. Không có song ánh nào từ $A$ sang $B$.

Việc không tìm được song ánh trong vài lần thử không phải bằng chứng rằng không tồn tại song ánh.

## 6. Ghép số nguyên với số tự nhiên

Có thể ghép các số nguyên theo thứ tự:

$$
0,1,-1,2,-2,3,-3,\ldots
$$

Định nghĩa $e:\mathbb N\to\mathbb Z$:

$$
e(0)=0,
$$

$$
e(2k-1)=k\quad(k\ge1),
$$

$$
e(2k)=-k\quad(k\ge1).
$$

Bảng đầu:

| $n$ | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| $e(n)$ | 0 | 1 | $-1$ | 2 | $-2$ | 3 | $-3$ |

Mỗi số nguyên có đúng một vị trí:

- 0 ở chỉ số 0.
- Số dương $k$ ở chỉ số $2k-1$.
- Số âm $-k$ ở chỉ số $2k$.

Vậy $e$ song ánh và:

$$
|\mathbb Z|=|\mathbb N|.
$$

Một hàm ngược cụ thể là:

$$
e^{-1}(z)=
\begin{cases}
0,&z=0,\\
2z-1,&z>0,\\
-2z,&z<0.
\end{cases}
$$

Định nghĩa theo trường hợp đã bao phủ mọi số nguyên và cho đúng một chỉ số. Một danh sách gợi ý vài số đầu chưa đủ; công thức và lập luận bao phủ mới xác nhận song ánh.

## 7. Hai đơn ánh ngược chiều: định lý Cantor–Schröder–Bernstein

Một công cụ quan trọng là:

> Nếu có đơn ánh $f:A\to B$ và đơn ánh $g:B\to A$, thì có một song ánh giữa $A$ và $B$.

Do đó:

$$
|A|\le|B|\land|B|\le|A|
\rightarrow |A|=|B|.
$$

Định lý cho phép chứng minh cùng lực lượng mà không phải đoán ngay công thức của một song ánh.

### 7.1. Hai đơn ánh không nhất thiết là hai hàm ngược

Không được tự kết luận $g=f^{-1}$. Hai đơn ánh chỉ cho thấy mỗi tập đặt được vào tập kia mà không gộp phần tử. Định lý bảo đảm tồn tại một cách ghép song ánh, có thể khác cả $f$ lẫn $g$.

### 7.2. Ý tưởng xây dựng song ánh

Giả sử đã có hai đơn ánh như trên. Đặt:

$$
A_0=A\setminus g(B),
$$

$$
A_{n+1}=g(f(A_n)),
$$

và:

$$
C=\bigcup_{n\ge0}A_n.
$$

Ở đây $f(A_n)$ và $g(B)$ là ảnh của các tập tương ứng.

Định nghĩa $h:A\to B$:

$$
h(a)=
\begin{cases}
f(a),&a\in C,\\
g^{-1}(a),&a\notin C.
\end{cases}
$$

Ký hiệu $g^{-1}(a)$ ở nhánh thứ hai là phần tử duy nhất của $B$ được $g$ đưa tới $a$. Nó có nghĩa vì:

- $a\notin C$ nên $a\notin A_0$, do đó $a\in g(B)$.
- $g$ đơn ánh nên đầu vào đó duy nhất.

### 7.3. Vì sao h đơn ánh?

Trong phần $C$, hàm $h$ dùng đơn ánh $f$. Trong phần ngoài $C$, nó dùng phép đảo của đơn ánh $g$ trên ảnh, nên cũng không gộp hai đầu vào.

Hai phần cũng không thể va chạm nhau. Nếu $a\in C$, $b\notin C$ mà:

$$
f(a)=g^{-1}(b),
$$

thì $b=g(f(a))$. Nhưng $a$ thuộc một $A_n$, nên $g(f(a))\in A_{n+1}\subseteq C$, trái với $b\notin C$.

Vậy $h$ đơn ánh.

### 7.4. Vì sao h toàn ánh?

Lấy $b\in B$ tùy ý.

- Nếu $g(b)\notin C$, nhánh thứ hai cho $h(g(b))=b$.
- Nếu $g(b)\in C$, nó không thuộc $A_0$ vì nằm trong $g(B)$. Do đó nó thuộc một $A_{n+1}=g(f(A_n))$. Có $a\in A_n$ với $g(b)=g(f(a))$. Tính đơn ánh của $g$ cho $b=f(a)=h(a)$.

Mọi phần tử của $B$ đều được đạt tới. Vậy $h$ song ánh.

Phần xây dựng này giải thích vì sao hai chiều đơn ánh đủ cho kết luận, dù hai hàm ban đầu không trực tiếp là nghịch đảo của nhau.

## 8. Ví dụ dùng hai đơn ánh: cặp số tự nhiên

Ta chứng minh:

$$
|\mathbb N\times\mathbb N|=|\mathbb N|.
$$

### 8.1. Đơn ánh từ số tự nhiên vào các cặp

Đặt:

$$
i:\mathbb N\to\mathbb N\times\mathbb N,
\qquad i(n)=(n,0).
$$

Nếu $(m,0)=(n,0)$ thì $m=n$, nên $i$ đơn ánh.

### 8.2. Đơn ánh từ các cặp vào số tự nhiên

Đặt:

$$
j(m,n)=2^m(2n+1).
$$

Giá trị là một số tự nhiên dương, nên thuộc $\mathbb N$.

Giả sử:

$$
2^m(2n+1)=2^p(2q+1).
$$

Nếu $m<p$, chia cho $2^m$ sẽ cho một số lẻ bằng một số chẵn, điều không thể. Trường hợp $p<m$ cũng không thể. Do đó $m=p$.

Khử $2^m$ được $2n+1=2q+1$, nên $n=q$. Vậy $j$ đơn ánh.

### 8.3. Kết luận

Có đơn ánh theo cả hai chiều. Theo Cantor–Schröder–Bernstein:

$$
|\mathbb N\times\mathbb N|=|\mathbb N|.
$$

Hàm $j$ không dùng đầu ra 0, nhưng không cần toàn ánh để áp dụng phương pháp hai đơn ánh. Định lý cung cấp kết luận về sự tồn tại của một song ánh khác.

## 9. Cùng lực lượng không có nghĩa cùng độ dài hình học

Có một song ánh giữa $\mathbb R$ và khoảng $(-1,1)$:

$$
h:\mathbb R\to(-1,1),
\qquad h(x)=\frac{x}{1+|x|}.
$$

Ta có:

$$
|h(x)|=\frac{|x|}{1+|x|}<1,
$$

nên đầu ra thật sự nằm trong khoảng.

Ứng viên ngược là:

$$
k:(-1,1)\to\mathbb R,
\qquad k(y)=\frac{y}{1-|y|}.
$$

Mẫu số dương vì $|y|<1$.

Kiểm tra:

$$
k(h(x))
=\frac{x/(1+|x|)}{1-|x|/(1+|x|)}
=x,
$$

và:

$$
h(k(y))
=\frac{y/(1-|y|)}{1+|y|/(1-|y|)}
=y.
$$

Vậy hai hàm ngược nhau và:

$$
|\mathbb R|=|(-1,1)|.
$$

Khoảng bị chặn và toàn bộ trục số có cùng lực lượng. Điều đó không khẳng định chúng có cùng độ dài hoặc cùng các tính chất hình học. Lực lượng chỉ đo khả năng ghép đôi phần tử theo song ánh.

## 10. Chứng minh lực lượng nhỏ hơn: ví dụ tập lũy thừa

Với mọi tập $A$, ta có:

$$
|A|<|\mathcal P(A)|,
$$

trong đó $\mathcal P(A)$ là tập mọi tập con của $A$.

Cần làm đủ hai phần.

### 10.1. Có đơn ánh từ A vào tập lũy thừa

Đặt:

$$
s:A\to\mathcal P(A),\qquad s(a)=\{a\}.
$$

Nếu $\{a\}=\{b\}$ thì $a=b$, nên $s$ đơn ánh. Vậy:

$$
|A|\le|\mathcal P(A)|.
$$

### 10.2. Không có toàn ánh từ A lên tập lũy thừa

Giả sử có toàn ánh:

$$
f:A\to\mathcal P(A).
$$

Xây dựng tập:

$$
D=\{a\in A\mid a\notin f(a)\}.
$$

Vì $D\subseteq A$, ta có $D\in\mathcal P(A)$. Tính toàn ánh cho một $d\in A$ sao cho $f(d)=D$.

Theo định nghĩa của $D$:

$$
d\in D
\quad\leftrightarrow\quad
d\notin f(d)
\quad\leftrightarrow\quad
d\notin D.
$$

Mâu thuẫn. Vậy không có toàn ánh như giả sử, và đặc biệt không có song ánh từ $A$ lên $\mathcal P(A)$.

Kết hợp với đơn ánh đã xây dựng, suy ra bất đẳng thức nghiêm ngặt.

Lập luận này áp dụng cả với tập vô hạn. Nó cho thấy không phải mọi tập vô hạn đều có cùng lực lượng.

## 11. Các quy tắc so sánh cơ bản

### 11.1. Phản xạ

Hàm đồng nhất là song ánh, nên:

$$
|A|=|A|.
$$

### 11.2. Đối xứng của cùng lực lượng

Nếu $f:A\to B$ song ánh, hàm ngược $f^{-1}:B\to A$ cũng song ánh. Vì vậy:

$$
|A|=|B|\rightarrow |B|=|A|.
$$

### 11.3. Bắc cầu qua hợp thành

Nếu $f:A\to B$ và $g:B\to C$ đều đơn ánh thì $g\circ f$ đơn ánh. Do đó:

$$
|A|\le|B|\land|B|\le|C|
\rightarrow |A|\le|C|.
$$

Nếu cả hai là song ánh, hợp thành cũng song ánh, cho tính bắc cầu của đẳng thức lực lượng.

### 11.4. Hai chiều không lớn hơn cho cùng lực lượng

Theo Cantor–Schröder–Bernstein:

$$
|A|\le|B|\land|B|\le|A|
\rightarrow |A|=|B|.
$$

Vì vậy, khi đã có đơn ánh $A\to B$, muốn chứng minh nhỏ hơn nghiêm ngặt cũng có thể loại khả năng tồn tại đơn ánh $B\to A$.

Mỗi cách loại khả năng cần một lập luận tổng quát, không phải chỉ thử một vài công thức không thành công.

## 12. Trường hợp hữu hạn và ý nghĩa trong mã hóa

Nếu $A,B$ hữu hạn, có $m,n$ phần tử tương ứng, thì:

$$
|A|\le|B|\leftrightarrow m\le n,
$$

và:

$$
|A|=|B|\leftrightarrow m=n.
$$

Nếu $m\le n$, liệt kê $A=\{a_1,\ldots,a_m\}$, $B=\{b_1,\ldots,b_n\}$ và gán $a_i\mapsto b_i$ tạo một đơn ánh.

Nếu $m>n$, nguyên lý chuồng bồ câu ngăn một đơn ánh vì phải có hai đầu vào dùng chung một phần tử đích.

### 12.1. Không gian mã cần đủ lớn

Có $2^k$ chuỗi bit độ dài đúng $k$. Nếu muốn mã hóa phân biệt mọi đối tượng của một tập hữu hạn $A$ bằng các mã đó, cần:

$$
|A|\le2^k.
$$

Nếu số đối tượng lớn hơn số mã, không thể có mã hóa đơn ánh trên toàn tập.

Ngược lại, số mã đủ lớn mới là điều kiện về khả năng chứa. Một phép mã hóa cụ thể vẫn phải được kiểm tra để bảo đảm không tạo va chạm.

### 12.2. Song ánh toán học chưa nói chi phí tính toán

Một chứng minh tồn tại song ánh xác lập cùng lực lượng. Nó chưa tự cho một cách mã hóa nhanh, một công thức dễ tính hoặc một cài đặt dùng ít bộ nhớ.

Để dùng cách ghép trong chương trình, cần thêm biểu diễn, thuật toán và phân tích chi phí phù hợp.

### 12.3. Tập rỗng

Có một đơn ánh rỗng từ $\varnothing$ vào mọi tập $B$, nên:

$$
0=|\varnothing|\le|B|.
$$

Nếu $B\ne\varnothing$, không có song ánh từ $\varnothing$ lên $B$. Nếu cả hai tập rỗng, hàm rỗng là song ánh.

## 13. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Tập con thực sự thì luôn có lực lượng nhỏ hơn | Sai với tập vô hạn | Kiểm tra sự tồn tại của song ánh |
| Có đơn ánh không toàn ánh thì hai lực lượng khác nhau | Có thể còn một song ánh khác | Phải loại mọi song ánh để chứng minh nhỏ hơn |
| Đặt sai hướng của đơn ánh | Chứng minh bất đẳng thức ngược | Ghi rõ miền và tập đích trước khi xây dựng |
| Có hai đơn ánh rồi coi chúng là nghịch đảo | Định lý chỉ bảo đảm tồn tại song ánh | Dùng Cantor–Schröder–Bernstein đúng nội dung |
| Có một công thức nhưng không kiểm tra miền | Giá trị có thể ra ngoài tập đích | Kiểm tra tính xác định trước khi chứng minh đơn ánh |
| Chỉ viết vài cặp đầu của một danh sách | Chưa bao phủ toàn bộ tập vô hạn | Đưa công thức hoặc quy tắc và chứng minh không sót, không trùng |
| Không tìm thấy song ánh rồi kết luận không tồn tại | Thất bại tìm kiếm chưa phải chứng minh | Dùng phản chứng hoặc một định lý loại trừ |
| Đồng nhất lực lượng với độ dài hoặc diện tích | Các khái niệm đo khác nhau | Dùng định nghĩa qua ghép đôi phần tử |

## 14. Bài tập tự kiểm tra

### Bài 1: Số tự nhiên dương

Chứng minh $\mathbb N$ và $\{1,2,3,\ldots\}$ có cùng lực lượng.

**Gợi ý đáp án:** dùng song ánh $f(n)=n+1$, với hàm ngược $g(m)=m-1$ trên số nguyên dương.

### Bài 2: Bội không âm của 3

Chứng minh $\{0,3,6,9,\ldots\}$ có cùng lực lượng với $\mathbb N$.

**Gợi ý đáp án:** dùng $f(n)=3n$. Hai đầu ra bằng nhau suy ra hai đầu vào bằng nhau; mọi bội không âm của 3 đều có dạng $3n$.

### Bài 3: Một suy luận sai

Một người dùng $f(n)=n+1$ từ $\mathbb N$ sang $\mathbb N$, thấy bỏ sót 0 rồi kết luận $|\mathbb N|<|\mathbb N|$. Sai ở đâu?

**Gợi ý đáp án:** một đơn ánh không toàn ánh không loại trừ song ánh khác. Hàm đồng nhất là song ánh từ $\mathbb N$ tới chính nó.

### Bài 4: Hai chiều đơn ánh

Để chứng minh $|A|=|B|$, bạn đã có đơn ánh $A\to B$ và đơn ánh $B\to A$. Còn phải đoán trực tiếp một song ánh không?

**Gợi ý đáp án:** có thể áp dụng Cantor–Schröder–Bernstein để kết luận tồn tại song ánh. Không được tự coi hai đơn ánh đã có là hàm ngược của nhau.

### Bài 5: Khả năng chứa của mã

Có 300 đối tượng phân biệt, mỗi đối tượng cần một mã nhị phân dài đúng 8 bit. Có thể gán mã đơn ánh không?

**Gợi ý đáp án:** không. Chỉ có $2^8=256$ mã, ít hơn 300 đối tượng. Cần một không gian mã lớn hơn để có khả năng gán phân biệt mọi đối tượng.

## 15. Quy trình chọn cách so sánh lực lượng

Có thể thực hiện theo thứ tự:

1. Ghi chính xác hai tập và kết luận cần chứng minh: không lớn hơn, cùng lực lượng hay nhỏ hơn.
2. Với “không lớn hơn”, tìm đơn ánh đúng hướng.
3. Với “cùng lực lượng”, tìm song ánh trực tiếp hoặc hai đơn ánh ngược chiều.
4. Kiểm tra miền, tính đơn ánh và tính phủ hết nếu cần.
5. Với “nhỏ hơn”, bổ sung bằng chứng không thể có song ánh.
6. Phân biệt bao hàm tập hợp, lực lượng và các đại lượng hình học hoặc chi phí tính toán.

Đơn ánh và song ánh biến việc so sánh số phần tử thành một bài toán xây dựng hàm. Chúng giữ nguyên trực giác ghép đôi của tập hữu hạn, đồng thời cho phép lý giải những hiện tượng của tập vô hạn mà cách đếm thông thường chưa mô tả được.