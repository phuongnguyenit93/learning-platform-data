# Hàm đồng nhất và hàm ngược

Một phép biến đổi có thể được hoàn tác hay không? Nếu có, phép hoàn tác phải đưa mọi kết quả hợp lệ về đúng đầu vào ban đầu. Để diễn đạt chính xác điều đó, ta dùng **hàm đồng nhất** và **hàm ngược**.

Hàm đồng nhất giữ nguyên mỗi phần tử. Hàm ngược của $f$ phải hoàn tác $f$ theo cả hai hướng: áp dụng $f$ rồi hàm ngược trả lại đầu vào, và áp dụng hàm ngược rồi $f$ trả lại phần tử đích.

Các khái niệm này xuất hiện trong phép đổi biến, mã hóa và giải mã, sắp xếp lại dữ liệu, cũng như kiểm tra các phép chuyển đổi có thể khôi phục chính xác.

## 1. Nhắc lại hợp thành và kiểu của hàm

Cho:

$$
f:A\to B,
\qquad
g:B\to C.
$$

Hợp thành $g\circ f:A\to C$ được định nghĩa:

$$
(g\circ f)(x)=g(f(x)).
$$

Hàm ở bên phải được áp dụng trước. Đầu ra của $f$ phải nằm trong miền mà $g$ nhận được.

Ví dụ, nếu $f(x)=x+3$ và $g(x)=2x$ trên số thực, thì:

$$
(g\circ f)(x)=2(x+3)=2x+6.
$$

Theo chiều ngược lại:

$$
(f\circ g)(x)=2x+3.
$$

Hai kết quả khác nhau. Vì vậy thứ tự hợp thành phải được giữ rõ khi nói về hoàn tác.

## 2. Hàm đồng nhất trên một tập

Với tập $A$, hàm đồng nhất là:

$$
id_A:A\to A,
\qquad id_A(x)=x.
$$

Mỗi phần tử được đưa về chính nó.

Ví dụ, trên $A=\{a,b,c\}$:

$$
id_A(a)=a,\qquad id_A(b)=b,\qquad id_A(c)=c.
$$

Đồ thị của hàm đồng nhất là quan hệ đường chéo:

$$
\{(x,x)\mid x\in A\}.
$$

### 2.1. Hàm đồng nhất khác hàm hằng

Hàm hằng gửi mọi đầu vào về cùng một giá trị cố định. Hàm đồng nhất gửi mỗi đầu vào về chính đầu vào đó.

Trên một tập có ít nhất hai phần tử, hai loại hàm này khác nhau. Ký hiệu $id$ không có nghĩa là hàm luôn trả 1 hay trả một mã cố định.

### 2.2. Vai trò trung hòa đối với hợp thành

Với $f:A\to B$:

$$
f\circ id_A=f,
$$

và:

$$
id_B\circ f=f.
$$

Kiểm tra tại $x\in A$:

$$
(f\circ id_A)(x)=f(id_A(x))=f(x),
$$

$$
(id_B\circ f)(x)=id_B(f(x))=f(x).
$$

Chỉ số $A,B$ giúp giữ đúng miền và tập đích. Trước $f$ dùng đồng nhất trên $A$; sau $f$ dùng đồng nhất trên $B$.

## 3. Định nghĩa hàm ngược hai phía

Cho:

$$
f:A\to B.
$$

Một hàm:

$$
g:B\to A
$$

là hàm ngược của $f$ nếu:

$$
g\circ f=id_A
$$

và:

$$
f\circ g=id_B.
$$

Theo từng phần tử:

$$
g(f(x))=x\quad\text{với mọi }x\in A,
$$

$$
f(g(y))=y\quad\text{với mọi }y\in B.
$$

Khi hàm ngược tồn tại, nó được ký hiệu $f^{-1}$.

### Hai đẳng thức trả lời hai câu hỏi

| Đẳng thức | Ý nghĩa |
|---|---|
| $f^{-1}(f(x))=x$ | Biến đổi đầu vào rồi hoàn tác sẽ khôi phục đầu vào |
| $f(f^{-1}(y))=y$ | Mọi phần tử đích được đưa về một đầu vào thật sự tạo ra nó |

Cần cả hai đẳng thức trên đúng toàn bộ miền tương ứng. Kiểm tra một vài giá trị hoặc chỉ một phía chưa đủ để khẳng định có hàm ngược hai phía.

## 4. Khi nào một hàm có hàm ngược?

Một hàm $f:A\to B$ có hàm ngược hai phía khi và chỉ khi nó **song ánh**.

Song ánh gồm:

- Đơn ánh: hai đầu vào phân biệt không cho cùng đầu ra.
- Toàn ánh: mọi phần tử của $B$ đều được đạt tới.

### 4.1. Có hàm ngược thì phải đơn ánh

Giả sử $g$ là hàm ngược và $f(x_1)=f(x_2)$. Áp dụng $g$ vào hai vế:

$$
g(f(x_1))=g(f(x_2)).
$$

Vì $g\circ f=id_A$, suy ra $x_1=x_2$. Vậy $f$ đơn ánh.

Nếu hai đầu vào khác nhau đã thành cùng một đầu ra, một hàm chỉ nhận đầu ra đó không thể biết phải trả lại đầu vào nào.

### 4.2. Có hàm ngược thì phải toàn ánh

Lấy $y\in B$ tùy ý. Giá trị $g(y)$ thuộc $A$, và:

$$
f(g(y))=y.
$$

Vậy $y$ có một đầu vào tạo ra nó. Do $y$ tùy ý, $f$ toàn ánh.

### 4.3. Song ánh thì xây dựng được hàm ngược

Nếu $f$ song ánh, với mỗi $y\in B$ có đúng một $x\in A$ sao cho $f(x)=y$.

Định nghĩa:

$$
g(y)=\text{đầu vào duy nhất }x\text{ thỏa }f(x)=y.
$$

Tính toàn ánh bảo đảm có đầu vào. Tính đơn ánh bảo đảm lựa chọn đó duy nhất, nên $g$ thật sự là một hàm.

Theo định nghĩa, $f(g(y))=y$. Với $x\in A$, chính $x$ là đầu vào duy nhất của $f(x)$, nên $g(f(x))=x$.

Vậy $g$ là hàm ngược hai phía.

## 5. Tìm hàm ngược bằng giải phương trình

Xét:

$$
f:\mathbb R\to\mathbb R,
\qquad f(x)=5x-7.
$$

### 5.1. Tìm ứng viên

Đặt:

$$
y=5x-7.
$$

Giải theo $x$:

$$
x=\frac{y+7}{5}.
$$

Đề xuất:

$$
g(y)=\frac{y+7}{5}.
$$

Với mọi $y\in\mathbb R$, biểu thức này được xác định và thuộc $\mathbb R$.

### 5.2. Kiểm tra hai hợp thành

Với $x\in\mathbb R$:

$$
g(f(x))
=\frac{(5x-7)+7}{5}
=x.
$$

Với $y\in\mathbb R$:

$$
f(g(y))
=5\cdot\frac{y+7}{5}-7
=y.
$$

Do đó:

$$
f^{-1}(y)=\frac{y+7}{5}.
$$

Tìm công thức là bước đề xuất. Kiểm tra miền và hai đẳng thức là phần xác nhận công thức đó thật sự là hàm ngược trên miền, tập đích đã nêu.

## 6. Giới hạn miền có thể tạo hàm ngược

Xét hàm bình phương trên toàn bộ số thực:

$$
f:\mathbb R\to[0,+\infty),\qquad f(x)=x^2.
$$

Hàm toàn ánh nhưng không đơn ánh vì $f(1)=f(-1)$. Vì vậy không có hàm ngược hai phía với miền và tập đích này.

### 6.1. Nhánh không âm

Nếu xét:

$$
f_+:[0,+\infty)\to[0,+\infty),
\qquad f_+(x)=x^2,
$$

thì:

$$
f_+^{-1}(y)=\sqrt y.
$$

Ta có $\sqrt{x^2}=x$ khi $x\ge0$, và $(\sqrt y)^2=y$ khi $y\ge0$.

### 6.2. Nhánh không dương

Nếu xét:

$$
f_-:(-\infty,0]\to[0,+\infty),
\qquad f_-(x)=x^2,
$$

thì:

$$
f_-^{-1}(y)=-\sqrt y.
$$

Dấu âm đưa giá trị trở lại đúng miền không dương.

Hai nhánh có cùng công thức bình phương nhưng khác miền xác định, nên có các hàm ngược khác nhau.

### 6.3. Viết cộng trừ căn chưa tạo một hàm ngược

Biểu thức “$\pm\sqrt y$” mô tả hai khả năng khi $y>0$. Nó chưa gán đúng một giá trị cho mỗi $y$, nên chưa định nghĩa một hàm ngược của bình phương trên toàn $\mathbb R$.

Chọn một nhánh phải đi cùng thay đổi miền phù hợp, không phải tự ý bỏ một trong hai đầu vào của hàm ban đầu.

## 7. Ngược trái và ngược phải

Có thể chỉ một trong hai đẳng thức đồng nhất đúng.

Với $f:A\to B$ và $g:B\to A$:

- $g$ là ngược trái nếu $g\circ f=id_A$.
- $g$ là ngược phải nếu $f\circ g=id_B$.

Tên gọi chỉ vị trí của $g$ trong hợp thành.

### 7.1. Ngược trái nhưng không ngược phải

Trên $\mathbb N=\{0,1,2,\ldots\}$, đặt:

$$
f(n)=n+1,
$$

$$
g(n)=\max(n-1,0).
$$

Với mọi $n\in\mathbb N$:

$$
g(f(n))=g(n+1)=n.
$$

Vậy $g\circ f=id_{\mathbb N}$.

Nhưng tại 0:

$$
f(g(0))=f(0)=1\ne0.
$$

Không có đầu vào nào của $f$ tạo ra 0. $g$ hoàn tác được các đầu ra thật sự của $f$, nhưng không làm cho $f$ phủ hết tập đích đã chọn.

### 7.2. Ngược phải nhưng không ngược trái

Với $f:\mathbb R\to[0,+\infty)$, $f(x)=x^2$, đặt $g(y)=\sqrt y$.

Ta có:

$$
f(g(y))=y\quad\text{với mọi }y\ge0.
$$

Nhưng:

$$
g(f(-1))=1\ne-1.
$$

$g$ chọn được một đầu vào cho mỗi phần tử đích, nhưng không khôi phục mọi đầu vào ban đầu.

### 7.3. Mỗi phía bảo đảm điều gì?

| Điều đã có | Kết luận về $f$ |
|---|---|
| Có $g$ với $g\circ f=id_A$ | $f$ đơn ánh |
| Có $g$ với $f\circ g=id_B$ | $f$ toàn ánh |
| Cùng một $g$ thỏa cả hai phía | $f$ song ánh và $g=f^{-1}$ |

Các kết luận đi theo những chứng minh đơn ánh và toàn ánh ở phần trước. Không nên tự ghép một đẳng thức một phía thành khẳng định nghịch đảo hai phía.

## 8. Hàm ngược là duy nhất

Giả sử $g,h:B\to A$ đều là hàm ngược hai phía của $f:A\to B$.

Dùng tính kết hợp của hợp thành và các đẳng thức đồng nhất:

$$
\begin{aligned}
g
&=g\circ id_B\\
&=g\circ(f\circ h)\\
&=(g\circ f)\circ h\\
&=id_A\circ h\\
&=h.
\end{aligned}
$$

Vậy hai hàm ngược bất kỳ phải bằng nhau. Khi đã tồn tại hàm ngược hai phía, ta có thể gọi là **hàm ngược** của $f$ mà không cần chọn giữa nhiều ứng viên.

Ngoài ra:

$$
(f^{-1})^{-1}=f,
$$

vì hai đẳng thức hợp thành trong định nghĩa có vai trò đối xứng giữa $f$ và $f^{-1}$.

## 9. Hàm ngược của một chuỗi biến đổi

Cho các song ánh:

$$
f:A\to B,
\qquad g:B\to C.
$$

Khi đó:

$$
(g\circ f)^{-1}=f^{-1}\circ g^{-1}.
$$

Thứ tự hoàn tác đảo ngược thứ tự thực hiện: từ $C$ dùng $g^{-1}$ về $B$, rồi dùng $f^{-1}$ về $A$.

### 9.1. Kiểm tra hai phía

Đặt $h=f^{-1}\circ g^{-1}$. Ta có:

$$
\begin{aligned}
h\circ(g\circ f)
&=f^{-1}\circ(g^{-1}\circ g)\circ f\\
&=f^{-1}\circ id_B\circ f\\
&=id_A.
\end{aligned}
$$

Chiều còn lại:

$$
\begin{aligned}
(g\circ f)\circ h
&=g\circ(f\circ f^{-1})\circ g^{-1}\\
&=g\circ id_B\circ g^{-1}\\
&=id_C.
\end{aligned}
$$

Vậy công thức đúng.

### 9.2. Ví dụ số

Thực hiện hai bước:

1. $f(x)=x+3$.
2. $g(x)=2x$.

Kết quả chung là $2x+6$. Muốn khôi phục $x$ từ $y$, phải chia 2 trước rồi trừ 3:

$$
x=\frac y2-3.
$$

Với $x=2$, kết quả là $y=10$, và $10/2-3=2$.

Nếu trừ 3 trước rồi chia 2, ta được $(10-3)/2=3{,}5$, không khôi phục đầu vào. Việc hai bước đều có hàm ngược không cho phép giữ nguyên thứ tự khi hoàn tác.

## 10. Ví dụ trên tập hữu hạn và hàm tự ngược

Cho $A=\{a,b,c\}$ và phép hoán vị:

$$
f(a)=b,\qquad f(b)=c,\qquad f(c)=a.
$$

Hàm ngược đảo chiều từng phép gán:

| $x$ | $f(x)$ | $f^{-1}(x)$ |
|---|---|---|
| $a$ | $b$ | $c$ |
| $b$ | $c$ | $a$ |
| $c$ | $a$ | $b$ |

Không phải lúc nào $f^{-1}=f$.

### Một số hàm là ngược của chính nó

Trên $\mathbb R$, đặt $h(x)=-x$. Khi đó:

$$
h(h(x))=-(-x)=x.
$$

Vậy $h^{-1}=h$.

Nhưng $h$ không phải hàm đồng nhất vì chẳng hạn $h(1)=-1\ne1$. Đẳng thức $h\circ h=id$ nói hai lần áp dụng triệt tiêu nhau, không nói một lần áp dụng đã giữ nguyên mọi phần tử.

Hàm đồng nhất cũng tự ngược:

$$
id_A^{-1}=id_A.
$$

Điều này đúng cả khi $A$ rỗng: khi đó hàm đồng nhất và hàm ngược đều là hàm rỗng từ $\varnothing$ đến $\varnothing$.

## 11. Mã hóa, giải mã và khác biệt giữa giá trị với biểu diễn

Gọi $S$ là tập các chuỗi thập phân không âm hợp lệ, cho phép số 0 ở đầu, ví dụ:

```text
"7", "007", "0", "000"
```

Xét các hàm toán học:

$$
parse:S\to\mathbb N,
$$

$$
format:\mathbb N\to S,
$$

trong đó `format` luôn tạo dạng chuẩn không có số 0 thừa ở đầu, ngoại trừ số 0 được viết là `"0"`.

Ta có:

$$
parse(format(n))=n
\quad\text{với mọi }n\in\mathbb N.
$$

Nhưng:

$$
format(parse(\texttt{"007"}))
=\texttt{"7"}
\ne\texttt{"007"}.
$$

Vì vậy hai hàm không ngược hai phía trên toàn bộ $S$. Hàm `parse` gộp nhiều biểu diễn khác nhau thành cùng một số.

### 11.1. Giới hạn về chuỗi chuẩn

Gọi $S_{canonical}$ là tập các chuỗi chuẩn do `format` tạo ra. Trên miền này:

$$
parse:S_{canonical}\to\mathbb N
$$

và:

$$
format:\mathbb N\to S_{canonical}
$$

là hai hàm ngược của nhau.

Việc chọn miền làm rõ ta muốn khôi phục giá trị số hay khôi phục chính xác biểu diễn chuỗi ban đầu.

### 11.2. Chuẩn hóa khác hàm đồng nhất

Đặt:

$$
normalize=format\circ parse:S\to S.
$$

Chuẩn hóa hai lần cho cùng kết quả như một lần:

$$
normalize(normalize(s))=normalize(s).
$$

Đây là tính lũy đẳng. Nó không làm `normalize` thành hàm đồng nhất trên $S$, vì `"007"` vẫn bị đổi thành `"7"` ở lần đầu.

Cần phân biệt giữ nguyên mọi phần tử, khôi phục sau hai phép ngược nhau và ổn định sau một lần chuẩn hóa.

## 12. Hàm ngược không phải nghịch đảo số học hoặc nghịch ảnh tập hợp

### 12.1. f mũ trừ một khác một chia f

Với $f(x)=2x$ trên $\mathbb R$:

$$
f^{-1}(x)=\frac x2.
$$

Trong khi:

$$
\frac1{f(x)}=\frac1{2x}
$$

là một biểu thức khác, còn không xác định tại $x=0$.

Tại $x=4$, hai giá trị lần lượt là 2 và $1/8$.

### 12.2. Nghịch ảnh của một tập vẫn có nghĩa khi không có hàm ngược

Với một hàm $f:A\to B$ và tập $Y\subseteq B$, nghịch ảnh là:

$$
f^{-1}(Y)=\{x\in A\mid f(x)\in Y\}.
$$

Đây là một tập, không yêu cầu $f$ song ánh.

Ví dụ, với $f(x)=x^2$ trên $\mathbb R$:

$$
f^{-1}(\{4\})=\{-2,2\}.
$$

Ký hiệu này không nói rằng bình phương trên toàn $\mathbb R$ có một hàm ngược nhận đầu vào 4 và trả cùng lúc hai giá trị. Phải đọc theo kiểu đối tượng và ngữ cảnh của biểu thức.

## 13. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Chỉ kiểm tra $g(f(x))=x$ rồi kết luận ngược hai phía | Có thể chỉ có ngược trái | Kiểm tra thêm $f(g(y))=y$ trên toàn tập đích |
| Giải phương trình ra nhiều giá trị rồi gọi là một hàm | Chưa có đầu ra duy nhất | Kiểm tra đơn ánh hoặc giới hạn miền hợp lệ |
| Viết $\sqrt{x^2}=x$ với mọi số thực | Giá trị đúng là $|x|$ | Giữ điều kiện $x\ge0$ hoặc chọn đúng nhánh |
| Hoàn tác chuỗi theo cùng thứ tự | Hợp thành không giao hoán nói chung | Đảo thứ tự các hàm ngược |
| Coi $f^{-1}(x)$ là $1/f(x)$ | Nhầm hàm ngược với nghịch đảo số | Dùng định nghĩa hai hợp thành đồng nhất |
| Coi một hàm tự ngược là hàm đồng nhất | Hai lần giữ nguyên không suy ra một lần giữ nguyên | Kiểm tra trực tiếp $f(x)=x$ nếu cần đồng nhất |
| Khôi phục giá trị rồi kết luận khôi phục nguyên biểu diễn | Có thể mất định dạng hoặc thông tin thừa | Xác định đối tượng cần khôi phục và miền mã hợp lệ |
| Có ứng viên công thức nhưng bỏ kiểm tra miền | Hàm có thể không xác định ở một số đầu vào | Ghi kiểu $B\to A$ và kiểm tra mọi phần tử của $B$ |

## 14. Bài tập tự kiểm tra

### Bài 1: Tìm hàm ngược tuyến tính

Cho $f:\mathbb R\to\mathbb R$, $f(x)=7x+1$. Tìm hàm ngược và kiểm tra hai phía.

**Gợi ý đáp án:** $f^{-1}(y)=(y-1)/7$. Thay vào $f^{-1}(f(x))$ và $f(f^{-1}(y))$ lần lượt được $x$ và $y$.

### Bài 2: Nhánh bình phương không dương

Với $f:(-\infty,0]\to[0,+\infty)$, $f(x)=x^2$, vì sao hàm ngược là $-\sqrt y$ thay vì $\sqrt y$?

**Gợi ý đáp án:** đầu ra của hàm ngược phải thuộc miền gốc không dương. Với $x\le0$, ta có $-\sqrt{x^2}=-|x|=x$.

### Bài 3: Thứ tự hoàn tác

Cho $f(x)=2x+5$, $g(x)=x-1$ trên $\mathbb R$. Tìm $(g\circ f)^{-1}$.

**Gợi ý đáp án:** $g\circ f(x)=2x+4$. Theo thứ tự hoàn tác:

$$
(g\circ f)^{-1}(y)
=f^{-1}(g^{-1}(y))
=\frac{(y+1)-5}{2}
=\frac{y-4}{2}.
$$

### Bài 4: Đọc và ghi số

Nếu bộ đọc coi `"12"` và `"0012"` là cùng số 12, còn bộ ghi chỉ tạo `"12"`, hai hàm có ngược hai phía trên mọi chuỗi hợp lệ không?

**Gợi ý đáp án:** không. Đọc rồi ghi `"0012"` cho `"12"`, nên không giữ nguyên biểu diễn ban đầu. Có thể có ngược hai phía khi giới hạn về các chuỗi chuẩn.

### Bài 5: Lũy đẳng và song ánh

Giả sử $h:A\to A$ song ánh và $h(h(x))=h(x)$ với mọi $x\in A$. Chứng minh $h=id_A$.

**Gợi ý đáp án:** vì $h$ đơn ánh, từ $h(h(x))=h(x)$ suy ra $h(x)=x$. Do điều này đúng với mọi $x$, $h$ là hàm đồng nhất. Tính lũy đẳng một mình không đủ nếu thiếu đơn ánh.

## 15. Quy trình xác định một hàm ngược

Có thể làm theo thứ tự:

1. Ghi rõ $f:A\to B$ và kiểm tra đây là một hàm hợp lệ.
2. Xem tính đơn ánh, toàn ánh hoặc lý do phải giới hạn miền.
3. Giải $y=f(x)$ để đề xuất công thức theo $y$.
4. Kiểm tra ứng viên là hàm từ toàn bộ $B$ về $A$.
5. Chứng minh hai hợp thành lần lượt là $id_A$ và $id_B$.
6. Với một chuỗi biến đổi, đảo thứ tự hoàn tác.
7. Phân biệt hàm ngược với nghịch ảnh tập hợp và nghịch đảo số học.

Hàm đồng nhất là chuẩn để phát biểu việc không làm thay đổi đối tượng. Hàm ngược được xác nhận khi cả hai cách ghép với hàm ban đầu đều đạt chuẩn đó trên đúng miền và tập đích đã chọn.