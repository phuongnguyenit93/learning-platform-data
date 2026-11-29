# Cận trên, cận dưới, cận trên đúng và cận dưới đúng

Khi mô hình hóa một bài toán bằng quan hệ thứ tự, ta thường cần tìm một đối tượng nằm trên hoặc nằm dưới **tất cả** các đối tượng đang xét. Chẳng hạn, một tập quyền phải bao gồm quyền của nhiều nhóm; một số phải chia hết cho nhiều kích thước khối dữ liệu; hoặc một kết quả phân tích chương trình phải bao quát mọi trạng thái có thể đến từ các nhánh điều khiển.

Cận trên và cận dưới diễn tả những yêu cầu đó. Cận trên đúng và cận dưới đúng bổ sung yêu cầu tối ưu theo quan hệ thứ tự: chọn cận trên nhỏ nhất hoặc cận dưới lớn nhất. Các khái niệm này nối trực tiếp tập hợp, quan hệ, lập luận chứng minh và cấu trúc dàn trong nền tảng toán học cho khoa học máy tính.

## 1. Bối cảnh: tập có thứ tự và tập con cần xét

Cho một tập có thứ tự bộ phận \((P,\preceq)\). Quan hệ \(\preceq\) có ba tính chất:

- Phản xạ: \(x\preceq x\) với mọi \(x\in P\).
- Phản đối xứng: nếu \(x\preceq y\) và \(y\preceq x\) thì \(x=y\).
- Bắc cầu: nếu \(x\preceq y\) và \(y\preceq z\) thì \(x\preceq z\).

Ta xét một tập con \(A\subseteq P\). Cần phân biệt hai vai trò:

- \(A\) là tập các phần tử cần được chặn.
- \(P\) là không gian cho phép chọn các cận.

Một cận của \(A\) phải thuộc \(P\), nhưng **không bắt buộc thuộc \(A\)**. Vì vậy, muốn phát biểu đầy đủ một bài toán về cận, phải biết cả tập \(A\), không gian \(P\) và quan hệ thứ tự đang dùng.

Ví dụ, quan hệ \(\subseteq\) trên các tập hợp và quan hệ chia hết \(\mid\) trên các số nguyên dương đều là thứ tự bộ phận. Trong các ví dụ này, “ở trên” không nhất thiết có nghĩa là “lớn hơn về giá trị số”.

## 2. Cận trên và cận dưới

### 2.1. Cận trên

Một phần tử \(u\in P\) là **cận trên** của \(A\) nếu:

\[
\forall a\in A,\quad a\preceq u.
\]

Ký hiệu tập tất cả các cận trên của \(A\) trong \(P\) là:

\[
U_P(A)=\{u\in P\mid \forall a\in A,\ a\preceq u\}.
\]

Nếu \(U_P(A)\ne\varnothing\), ta nói \(A\) **bị chặn trên** trong \(P\).

Với \(A=\{2,5\}\subseteq\mathbb R\) và thứ tự thông thường:

\[
U_{\mathbb R}(A)=[5,+\infty).
\]

Các số \(5\), \(6\), \(100\) đều là cận trên. Cận trên không phải là một giá trị duy nhất.

### 2.2. Cận dưới

Một phần tử \(\ell\in P\) là **cận dưới** của \(A\) nếu:

\[
\forall a\in A,\quad \ell\preceq a.
\]

Tập tất cả các cận dưới là:

\[
L_P(A)=\{\ell\in P\mid \forall a\in A,\ \ell\preceq a\}.
\]

Nếu \(L_P(A)\ne\varnothing\), ta nói \(A\) **bị chặn dưới** trong \(P\).

Với ví dụ \(A=\{2,5\}\subseteq\mathbb R\):

\[
L_{\mathbb R}(A)=(-\infty,2].
\]

Một tập được gọi là **bị chặn** nếu đồng thời bị chặn trên và bị chặn dưới.

### 2.3. Cận phải so sánh được với mọi phần tử của tập

Trong thứ tự bộ phận, có thể có hai phần tử không so sánh được. Một phần tử chỉ nằm trên một phần của \(A\) thì chưa phải cận trên của \(A\).

Xét \(P=\mathcal P(\{a,b,c\})\), thứ tự là bao hàm, và:

\[
A=\{\{a\},\{b\}\}.
\]

Tập \(\{a,c\}\) chứa \(\{a\}\), nhưng không chứa \(\{b\}\), nên không là cận trên của \(A\). Trong khi đó, \(\{a,b\}\) và \(\{a,b,c\}\) đều là cận trên.

Để bác bỏ một ứng viên cận trên, chỉ cần tìm **một** phần tử \(a\in A\) sao cho \(a\npreceq u\). Phủ định này không nhất thiết có nghĩa là \(u\prec a\); hai phần tử có thể không so sánh được.

## 3. Cận trên đúng: cận trên nhỏ nhất

Một phần tử \(s\in P\) là **cận trên đúng** của \(A\), hay **supremum**, nếu thỏa mãn đồng thời:

1. \(s\) là cận trên của \(A\): \(\forall a\in A,\ a\preceq s\).
2. \(s\) nằm dưới mọi cận trên của \(A\): \(\forall u\in U_P(A),\ s\preceq u\).

Ký hiệu:

\[
s=\sup_P A.
\]

Nếu không gian đã rõ, có thể viết \(\sup A\).

Như vậy:

\[
\boxed{\sup_P A=\text{phần tử nhỏ nhất của }U_P(A)}.
\]

Từ “đúng” trong thuật ngữ này nói đến tính nhỏ nhất trong các cận trên. Nó không yêu cầu \(a\prec s\) với mọi \(a\in A\); dấu bằng vẫn được phép.

Ví dụ:

\[
\sup_{\mathbb R}\{2,5\}=5.
\]

Ở đây \(5\) vừa thuộc tập đang xét, vừa là cận trên đúng. Ngược lại:

\[
\sup_{\mathbb R}(0,1)=1,
\]

nhưng \(1\notin(0,1)\).

Để chứng minh phát biểu thứ hai:

- Mọi \(x\in(0,1)\) đều thỏa \(x\le 1\), nên \(1\) là cận trên.
- Nếu \(u<1\), tồn tại \(x\in(0,1)\) với \(x>u\). Nếu \(u\le 0\), chọn \(x=1/2\); nếu \(0<u<1\), chọn \(x=(u+1)/2\). Do đó không số nào nhỏ hơn \(1\) là cận trên.

Hai bước này cùng xác nhận tính chất cận trên nhỏ nhất.

## 4. Cận dưới đúng: cận dưới lớn nhất

Một phần tử \(i\in P\) là **cận dưới đúng** của \(A\), hay **infimum**, nếu:

1. \(i\) là cận dưới của \(A\): \(\forall a\in A,\ i\preceq a\).
2. \(i\) nằm trên mọi cận dưới của \(A\): \(\forall \ell\in L_P(A),\ \ell\preceq i\).

Ký hiệu:

\[
i=\inf_P A.
\]

Tương đương:

\[
\boxed{\inf_P A=\text{phần tử lớn nhất của }L_P(A)}.
\]

Với \(A=(0,1)\subseteq\mathbb R\):

\[
\inf A=0.
\]

Mọi phần tử của \(A\) đều lớn hơn \(0\), và không số dương nào là cận dưới của cả khoảng. Dù vậy, \(0\notin A\).

Tất cả lập luận về cận trên có một phiên bản đối ngẫu cho cận dưới: đảo chiều quan hệ thứ tự và đổi vai trò “trên/dưới”, “nhỏ nhất/lớn nhất”.

## 5. Tính duy nhất và cách viết một chứng minh

### 5.1. Supremum và infimum là duy nhất nếu tồn tại

Giả sử \(s\) và \(t\) đều là cận trên đúng của \(A\).

Vì \(t\) là cận trên và \(s\) là cận trên nhỏ nhất nên \(s\preceq t\). Đổi vai trò, ta có \(t\preceq s\). Tính phản đối xứng suy ra \(s=t\).

Chứng minh cho infimum tương tự.

Có thể có nhiều cận trên, nhiều cận dưới, nhưng chỉ có nhiều nhất một supremum và nhiều nhất một infimum trong một tập có thứ tự đã xác định.

### 5.2. Mẫu chứng minh cần nhớ

Muốn chứng minh \(s=\sup_P A\), hãy viết rõ:

\[
\begin{aligned}
&\text{Bước 1: }s\in P\text{ và }\forall a\in A,\ a\preceq s.\\
&\text{Bước 2: Cho }u\in P\text{ tùy ý thỏa }\forall a\in A,\ a\preceq u;\text{ chứng minh }s\preceq u.
\end{aligned}
\]

Muốn chứng minh \(i=\inf_P A\), hãy viết:

\[
\begin{aligned}
&\text{Bước 1: }i\in P\text{ và }\forall a\in A,\ i\preceq a.\\
&\text{Bước 2: Cho }\ell\in P\text{ tùy ý thỏa }\forall a\in A,\ \ell\preceq a;\text{ chứng minh }\ell\preceq i.
\end{aligned}
\]

Chỉ chứng minh ứng viên là một cận chưa đủ để kết luận đó là cận đúng.

## 6. Phân biệt với phần tử lớn nhất, nhỏ nhất, cực đại và cực tiểu

### 6.1. Phần tử lớn nhất và nhỏ nhất phải thuộc tập

Một phần tử \(m\) là **phần tử lớn nhất** của \(A\) khi:

\[
m\in A\quad\text{và}\quad\forall a\in A,\ a\preceq m.
\]

Một phần tử \(n\) là **phần tử nhỏ nhất** của \(A\) khi:

\[
n\in A\quad\text{và}\quad\forall a\in A,\ n\preceq a.
\]

Do đó:

\[
\max A\text{ tồn tại}\ \Longrightarrow\ \sup A=\max A,
\]

\[
\min A\text{ tồn tại}\ \Longrightarrow\ \inf A=\min A.
\]

Chiều ngược lại cần thêm điều kiện thuộc tập:

\[
\sup A\in A\ \Longrightarrow\ \max A=\sup A,
\]

và tương tự cho infimum.

| Tập trong \(\mathbb R\) | Infimum | Minimum | Supremum | Maximum |
|---|---:|---:|---:|---:|
| \(\{2,5\}\) | \(2\) | \(2\) | \(5\) | \(5\) |
| \((0,1)\) | \(0\) | Không có | \(1\) | Không có |
| \([0,1)\) | \(0\) | \(0\) | \(1\) | Không có |
| \((0,1]\) | \(0\) | Không có | \(1\) | \(1\) |

### 6.2. “Cực tiểu” không thay thế được “nhỏ nhất”

Một phần tử cực tiểu của một tập có thứ tự là phần tử không có phần tử nào khác trong tập nằm dưới nó. Điều này yếu hơn việc nằm dưới **mọi** phần tử trong tập.

Vì vậy, một cận trên cực tiểu chưa chắc là cận trên đúng. Supremum phải là phần tử nhỏ nhất của toàn bộ tập cận trên.

Xét tập có thứ tự gồm bốn phần tử:

\[
P=\{a,b,u,v\},
\]

trong đó \(a\preceq u\), \(a\preceq v\), \(b\preceq u\), \(b\preceq v\), cùng các quan hệ phản xạ. Không có quan hệ so sánh giữa \(a,b\), cũng không có giữa \(u,v\).

Sơ đồ Hasse được hiểu theo chiều đi lên:

```text
u       v
|\     /|
| \   / |
|  \ /  |
|  / \  |
| /   \ |
|/     \|
a       b
```

Giao điểm của các nét vẽ không biểu diễn một phần tử mới. Bốn cạnh nối mỗi phần tử dưới với mỗi phần tử trên.

Với \(A=\{a,b\}\):

\[
U_P(A)=\{u,v\}.
\]

Cả \(u\) và \(v\) đều là cận trên cực tiểu, nhưng không phần tử nào nằm dưới phần tử còn lại. Do đó \(\sup_P A\) **không tồn tại**, dù \(A\) bị chặn trên.

Đây là tình huống thường làm sai các thuật toán chọn “một ứng viên không còn cải thiện được”: ứng viên đó có thể chỉ cực tiểu, chưa nhỏ nhất.

## 7. Sự tồn tại phụ thuộc vào không gian và quan hệ thứ tự

### 7.1. Không có cận thì không có cận đúng

Trong \((\mathbb R,\le)\), tập \(\mathbb N\) không bị chặn trên. Vì thế nó không có supremum là một số thực.

Trong thứ tự rời rạc, nơi \(x\preceq y\) chỉ khi \(x=y\), hai phần tử phân biệt không có cận trên chung, cũng không có cận dưới chung.

### 7.2. Có cận chưa bảo đảm có cận đúng

Ví dụ bốn phần tử ở trên cho thấy điều này ngay trong một thứ tự hữu hạn. Ngoài ra, trong \((\mathbb Q,\le)\), xét:

\[
A=\{q\in\mathbb Q\mid q\ge 0\text{ và }q^2<2\}.
\]

Tập này không rỗng, có cận dưới \(0\), có cận trên \(2\), nhưng không có supremum trong \(\mathbb Q\).

Để thấy điều đó, dùng \(\sqrt2\) như một số trong không gian \(\mathbb R\) lớn hơn:

- Một ứng viên hữu tỉ \(s<\sqrt2\) không thể là cận trên: nhờ tính trù mật của \(\mathbb Q\), chọn được số hữu tỉ \(q\) giữa \(\max(s,0)\) và \(\sqrt2\). Khi đó \(q\in A\) và \(q>s\).
- Một ứng viên hữu tỉ \(s>\sqrt2\) không thể là cận trên nhỏ nhất: có số hữu tỉ \(t\) giữa \(\sqrt2\) và \(s\), và \(t\) vẫn là cận trên của \(A\).
- Không có trường hợp \(s=\sqrt2\) trong \(\mathbb Q\), vì \(\sqrt2\) vô tỉ.

Nếu xét chính tập \(A\) đó như một tập con của \(\mathbb R\), ta có:

\[
\sup_{\mathbb R}A=\sqrt2.
\]

Sự khác biệt đến từ không gian được phép chứa cận đúng.

### 7.3. Tính đầy đủ của số thực

Một tính chất quan trọng của \(\mathbb R\) là:

> Mọi tập con không rỗng của \(\mathbb R\) bị chặn trên đều có supremum trong \(\mathbb R\).

Phát biểu đối ngẫu áp dụng cho infimum của tập không rỗng bị chặn dưới. Đây là tính đầy đủ của thứ tự số thực. Không được áp dụng nguyên xi cho \(\mathbb Q\) hoặc một thứ tự bộ phận bất kỳ.

### 7.4. Tập hữu hạn cũng cần phân biệt thứ tự toàn phần và bộ phận

Mọi tập con hữu hạn, không rỗng của một tập có thứ tự **toàn phần** đều có maximum và minimum, nên cũng có supremum và infimum.

Điều này không đúng cho thứ tự bộ phận: \(\{a,b\}\) trong ví dụ bốn phần tử là một phản ví dụ. Hữu hạn giúp việc tìm kiếm kết thúc; nó không tự tạo ra một cận chung hay một cận nhỏ nhất.

## 8. Ví dụ nền tảng: thứ tự bao hàm giữa các tập hợp

Cho \(E=\{r,w,x\}\) và \(P=\mathcal P(E)\), thứ tự là \(\subseteq\). Xét họ gồm hai tập:

\[
\mathcal A=\{\{r,w\},\{r,x\}\}.
\]

Một cận trên \(U\) phải chứa cả hai tập, do đó phải chứa mọi phần tử xuất hiện trong hợp của chúng. Một cận dưới \(L\) phải nằm trong cả hai tập, do đó chỉ có thể chứa các phần tử thuộc giao.

Ta có:

\[
\sup_{\mathcal P(E)}\mathcal A=\{r,w,x\},
\]

\[
\inf_{\mathcal P(E)}\mathcal A=\{r\}.
\]

Tổng quát, với một họ \(\mathcal A\subseteq\mathcal P(E)\):

\[
\boxed{\sup\mathcal A=\bigcup_{S\in\mathcal A}S},
\qquad
\boxed{\inf\mathcal A=\bigcap_{S\in\mathcal A}S}.
\]

Chứng minh công thức supremum:

1. Mỗi \(S\in\mathcal A\) đều là tập con của \(\bigcup\mathcal A\), nên hợp là cận trên.
2. Nếu \(U\) là cận trên, thì \(S\subseteq U\) với mọi \(S\in\mathcal A\). Bất kỳ phần tử nào của \(\bigcup\mathcal A\) thuộc một \(S\) nào đó, nên thuộc \(U\). Vì thế \(\bigcup\mathcal A\subseteq U\).

Chứng minh công thức infimum dùng lập luận đối ngẫu.

Trong mô hình quyền truy cập, nếu \(r,w,x\) lần lượt là các quyền đọc, ghi, thực thi, thì hợp là tập quyền nhỏ nhất bao gồm quyền của cả hai nhóm; giao là tập quyền lớn nhất được cả hai nhóm cùng có. Việc chọn hợp hay giao phụ thuộc yêu cầu nghiệp vụ đang mô hình hóa.

Nếu đổi quan hệ thành **bao hàm ngược** \(S\preceq T\iff S\supseteq T\), vai trò cũng đổi: supremum là giao, infimum là hợp. Các công thức phải đi cùng quan hệ thứ tự cụ thể.

## 9. Ví dụ nền tảng: thứ tự chia hết

Xét tập các số nguyên dương \(\mathbb Z_{>0}\), đặt:

\[
a\preceq b\iff a\mid b.
\]

Với \(A=\{6,10\}\):

- Cận trên là các số chia hết cho cả \(6\) và \(10\): các bội chung.
- Cận dưới là các số chia hết được cả \(6\) và \(10\): các ước chung.

Do đó:

\[
U(A)=\{30,60,90,\ldots\},\qquad L(A)=\{1,2\}.
\]

Cận trên đúng và cận dưới đúng là:

\[
\sup A=\operatorname{lcm}(6,10)=30,
\]

\[
\inf A=\operatorname{gcd}(6,10)=2.
\]

Lập luận ở đây là lập luận theo chia hết:

- \(30\) là bội chung và \(30\mid u\) với mọi bội chung \(u\).
- \(2\) là ước chung và \(\ell\mid 2\) với mọi ước chung \(\ell\).

Maximum của hai số theo thứ tự số học là \(10\), nhưng \(10\) không là cận trên theo chia hết, vì \(6\nmid10\).

Không gian cũng quan trọng trong ví dụ này. Nếu chỉ cho phép:

\[
P'=\{2,3,12,18\}
\]

với quan hệ chia hết, thì \(\{2,3\}\) có hai cận trên \(12,18\), nhưng không có cận trên đúng trong \(P'\). Số \(6\) là bội chung nhỏ nhất trong \(\mathbb Z_{>0}\), song \(6\notin P'\); còn \(12\nmid18\) và \(18\nmid12\).

## 10. Các trường hợp biên: một phần tử và tập rỗng

### 10.1. Tập một phần tử

Với mọi \(a\in P\):

\[
\sup\{a\}=a=\inf\{a\}.
\]

Tính phản xạ bảo đảm \(a\) là cận trên và cận dưới của chính nó. Định nghĩa của các cận khác bảo đảm \(a\) nhỏ nhất trong các cận trên và lớn nhất trong các cận dưới.

### 10.2. Tập rỗng

Vì một mệnh đề “với mọi \(a\in\varnothing\)” luôn đúng, mọi phần tử của \(P\) vừa là cận trên vừa là cận dưới của tập rỗng:

\[
U_P(\varnothing)=P=L_P(\varnothing).
\]

Vì thế:

- \(\sup_P\varnothing\) tồn tại khi và chỉ khi \(P\) có phần tử nhỏ nhất \(\bot\); khi đó \(\sup_P\varnothing=\bot\).
- \(\inf_P\varnothing\) tồn tại khi và chỉ khi \(P\) có phần tử lớn nhất \(\top\); khi đó \(\inf_P\varnothing=\top\).

Ví dụ trong \(\mathcal P(E)\) với thứ tự bao hàm:

\[
\sup\varnothing=\varnothing,\qquad \inf\varnothing=E.
\]

Ở đây tập rỗng bên trái là **họ không có tập thành viên nào**; kết quả supremum ở bên phải là tập con rỗng của \(E\). Quy ước giao của họ rỗng được hiểu tương đối với không gian \(E\).

Trong \((\mathbb R,\le)\), không có số thực nhỏ nhất hay lớn nhất, nên \(\sup\varnothing\) và \(\inf\varnothing\) không tồn tại trong \(\mathbb R\). Nếu chuyển sang hệ số thực mở rộng \(\overline{\mathbb R}=\mathbb R\cup\{-\infty,+\infty\}\), ta có:

\[
\sup\varnothing=-\infty,\qquad \inf\varnothing=+\infty.
\]

Không nên dùng \(\pm\infty\) như một phần tử của \(\mathbb R\) khi chưa thay đổi không gian.

## 11. Một số tính chất hữu ích

Các phát biểu dưới đây giả sử các cận đúng được nhắc đến đều tồn tại trong cùng một tập có thứ tự \(P\).

### 11.1. Mở rộng tập làm điều kiện cận chặt hơn

Nếu \(A\subseteq B\subseteq P\), thì:

\[
U_P(B)\subseteq U_P(A),\qquad L_P(B)\subseteq L_P(A).
\]

Lý do: cận của toàn bộ \(B\) tự động là cận của tập con \(A\). Từ đó:

\[
\sup A\preceq\sup B,
\qquad
\inf B\preceq\inf A.
\]

Thêm phần tử vào tập không thể làm supremum đi xuống hoặc infimum đi lên theo quan hệ đang xét.

### 11.2. Với tập không rỗng, infimum nằm dưới supremum

Nếu \(A\ne\varnothing\), chọn \(a\in A\). Khi đó:

\[
\inf A\preceq a\preceq\sup A,
\]

nên \(\inf A\preceq\sup A\).

Điều kiện không rỗng là cần thiết. Trong \(\mathcal P(E)\) với \(E\ne\varnothing\), ta có \(\inf\varnothing=E\) và \(\sup\varnothing=\varnothing\), nhưng \(E\nsubseteq\varnothing\).

### 11.3. Đặc trưng bằng các cận

Nếu \(s=\sup A\), thì với mọi \(u\in P\):

\[
s\preceq u
\quad\Longleftrightarrow\quad
\forall a\in A,\ a\preceq u.
\]

Chiều thuận dùng tính bắc cầu từ \(a\preceq s\preceq u\). Chiều ngược là tính nhỏ nhất của supremum.

Tương tự, nếu \(i=\inf A\):

\[
\ell\preceq i
\quad\Longleftrightarrow\quad
\forall a\in A,\ \ell\preceq a.
\]

Các tương đương này giúp biến một yêu cầu liên quan đến toàn bộ tập thành một so sánh với đúng một phần tử đại diện.

## 12. Tìm cận trong một thứ tự hữu hạn

Giả sử \(P\) hữu hạn và có thể kiểm tra quan hệ \(x\preceq y\).

Để tìm supremum của \(A\subseteq P\):

1. Liệt kê mọi \(u\in P\) thỏa \(a\preceq u\) với mọi \(a\in A\). Đây là \(U_P(A)\).
2. Nếu tập cận trên rỗng, kết luận không có supremum.
3. Trong \(U_P(A)\), tìm \(s\) sao cho \(s\preceq u\) với mọi \(u\in U_P(A)\).
4. Nếu tìm được, đó là supremum duy nhất. Nếu không tìm được, supremum không tồn tại trong \(P\).

Mã giả thể hiện trực tiếp định nghĩa:

```text
function supremum(P, A, leq):
    require A is a subset of P
    require leq is a partial order on P

    upper = []
    for u in P:
        if every a in A satisfies leq(a, u):
            upper.append(u)

    for s in upper:
        if every u in upper satisfies leq(s, u):
            return FOUND(s)

    return DOES_NOT_EXIST
```

Phiên bản infimum đảo chiều hai phép so sánh:

```text
function infimum(P, A, leq):
    require A is a subset of P
    require leq is a partial order on P

    lower = []
    for l in P:
        if every a in A satisfies leq(l, a):
            lower.append(l)

    for i in lower:
        if every l in lower satisfies leq(l, i):
            return FOUND(i)

    return DOES_NOT_EXIST
```

Với \(n=|P|\), \(k=|A|\), mỗi thuật toán cần tối đa \(O(nk+n^2)\) phép kiểm tra quan hệ và \(O(n)\) bộ nhớ phụ. Đánh giá thời gian này giả sử mỗi phép kiểm tra \(\preceq\) tốn \(O(1)\).

Nếu đầu vào là sơ đồ Hasse, một cạnh chỉ biểu diễn quan hệ phủ. Hai phần tử không có cạnh trực tiếp vẫn có thể so sánh được qua một đường đi. Vì vậy, cần tính hoặc truy vấn khả năng đi tới, đồng thời tính cả quan hệ phản xạ, trước khi dùng mã giả trên. Chi phí xử lý khả năng đi tới là phần bổ sung cho đánh giá vừa nêu.

Với tập rỗng, điều kiện `every a in A` đúng cho mọi ứng viên; thuật toán sẽ tìm phần tử nhỏ nhất hoặc lớn nhất của \(P\), đúng với định nghĩa.

## 13. Vai trò trong khoa học máy tính và liên hệ với dàn

### 13.1. Gộp kết quả phân tích chương trình

Giả sử mỗi điểm trong chương trình được gán một tập trạng thái có thể xảy ra. Quan hệ thứ tự là bao hàm: tập lớn hơn biểu diễn nhiều khả năng hơn.

Hai nhánh điều khiển cho kết quả:

\[
S_1=\{\texttt{null},\texttt{objectA}\},\qquad
S_2=\{\texttt{objectB}\}.
\]

Một kết quả gộp phải chứa mọi trạng thái từ cả hai nhánh. Kết quả nhỏ nhất đáp ứng yêu cầu là:

\[
\sup\{S_1,S_2\}=S_1\cup S_2.
\]

Chọn một tập lớn hơn vẫn bao quát các khả năng nhưng giữ ít thông tin chính xác hơn. Chọn một tập không chứa hết hai nhánh có thể bỏ sót hành vi thực tế. Supremum vì thế diễn tả phép gộp chính xác nhất trong mô hình tập hợp này.

Trong các miền trừu tượng khác, phép gộp có thể chỉ là một cận trên phù hợp thay vì supremum. Muốn khẳng định nó là phép gộp nhỏ nhất, cần chứng minh đủ hai điều kiện của định nghĩa trong miền đang dùng.

### 13.2. Cặp phần tử và ký hiệu join, meet

Với hai phần tử \(x,y\in P\), thường viết:

\[
x\vee y=\sup\{x,y\},
\qquad
x\wedge y=\inf\{x,y\}.
\]

Hai phép toán này lần lượt gọi là **join** và **meet** khi chúng tồn tại.

Một **dàn** là tập có thứ tự bộ phận mà mọi cặp phần tử đều có cả supremum và infimum. Chẳng hạn:

- Với các tập con của \(E\) theo bao hàm, join là hợp và meet là giao.
- Với các số nguyên dương theo chia hết, join của hai số là bội chung nhỏ nhất và meet là ước chung lớn nhất.

Một **dàn đầy đủ** yêu cầu mọi tập con, kể cả tập rỗng, đều có supremum và infimum. Hệ \(\mathcal P(E)\) là một ví dụ. Việc mọi cặp có cận đúng chưa tự bảo đảm điều đó cho mọi tập con vô hạn.

Các định nghĩa về cận là cơ sở để chứng minh một phép toán trong chương trình thực sự là join hay meet, thay vì chỉ dựa vào tên gọi của nó.

## 14. Sai lầm thường gặp và cách tự kiểm tra

| Sai lầm | Cách kiểm tra đúng |
|---|---|
| Tìm cận trong chính \(A\) | Tìm trong không gian \(P\); cận có thể nằm ngoài \(A\). |
| Chọn phần tử có giá trị số lớn nhất | Dùng đúng quan hệ thứ tự, chẳng hạn bao hàm hoặc chia hết. |
| Chứng minh ứng viên chặn được tập rồi kết luận là supremum | Chứng minh thêm ứng viên nằm dưới mọi cận trên. |
| Đồng nhất supremum với maximum | Kiểm tra supremum có thuộc \(A\) không. |
| Chọn một cận trên cực tiểu làm supremum | Kiểm tra nó nằm dưới mọi cận trên, kể cả các cận không so sánh được với nhau. |
| Thấy tập bị chặn rồi khẳng định có cận đúng | Kiểm tra cấu trúc không gian; ví dụ \(\mathbb Q\) và thứ tự bộ phận có thể thiếu cận đúng. |
| Dùng công thức hợp/giao sau khi đảo quan hệ bao hàm | Xác định lại “nằm trên” và “nằm dưới” theo quan hệ mới. |
| Dùng cạnh trực tiếp của Hasse làm toàn bộ quan hệ | Tính cả các đường đi bắc cầu và quan hệ phản xạ. |
| Gán \(\sup\varnothing=-\infty\) trong \(\mathbb R\) | Kiểm tra không gian có thực sự chứa phần tử \(-\infty\) hay không. |

Khi giải một bài toán, có thể dùng trình tự ngắn: xác định \(P\), xác định \(\preceq\), xác định \(A\), tìm các cận, rồi kiểm tra phần tử nhỏ nhất hoặc lớn nhất trong tập cận tương ứng.

## 15. Bài tập tự luyện có hướng dẫn

### Bài 1: Khoảng nửa mở

Trong \((\mathbb R,\le)\), xét \(A=[-2,3)\). Hãy tìm các cận, supremum, infimum, maximum và minimum.

**Hướng dẫn:**

\[
U(A)=[3,+\infty),\qquad L(A)=(-\infty,-2].
\]

Vì vậy \(\sup A=3\), \(\inf A=-2\). Không có maximum vì \(3\notin A\) và mọi \(x<3\) trong \(A\) đều có phần tử lớn hơn trong \(A\); minimum là \(-2\).

### Bài 2: Một họ tập con

Cho \(E=\{1,2,3,4\}\), \(P=\mathcal P(E)\), và:

\[
\mathcal A=\{\{1,2\},\{2,3\}\}.
\]

**Hướng dẫn:** Các cận trên là \(\{1,2,3\}\) và \(E\); các cận dưới là \(\varnothing\) và \(\{2\}\). Do đó:

\[
\sup\mathcal A=\{1,2,3\},\qquad\inf\mathcal A=\{2\}.
\]

Cả hai kết quả đều không thuộc họ \(\mathcal A\), nên họ này không có phần tử lớn nhất hay nhỏ nhất.

### Bài 3: Thứ tự chia hết trên các ước của một số

Cho \(P=\{1,2,3,4,6,12\}\), thứ tự chia hết và \(A=\{4,6\}\).

**Hướng dẫn:**

\[
U_P(A)=\{12\},\qquad L_P(A)=\{1,2\}.
\]

Vì vậy \(\sup_P A=12\), \(\inf_P A=2\). Tập \(A\) không có maximum hay minimum theo chia hết vì \(4\nmid6\) và \(6\nmid4\).

### Bài 4: Phát hiện thiếu cận đúng

Trong thứ tự bốn phần tử \(a,b,u,v\) ở mục 6, tại sao việc chọn \(u\) làm kết quả của một thuật toán gộp chưa thể được gọi là chọn supremum của \(\{a,b\}\)?

**Hướng dẫn:** \(u\) là một cận trên, nhưng cận trên \(v\) không thỏa \(u\preceq v\). Điều kiện nhỏ nhất thất bại. Chọn \(v\) cũng thất bại đối xứng.

### Bài 5: Quan hệ giữa tập và tập cận

Chứng minh rằng nếu \(A\subseteq B\), thì \(U_P(B)\subseteq U_P(A)\).

**Hướng dẫn:** Lấy \(u\in U_P(B)\) bất kỳ. Với mọi \(a\in A\), do \(a\in B\), ta có \(a\preceq u\). Vì vậy \(u\in U_P(A)\). Lập luận này chỉ dùng định nghĩa và quan hệ bao hàm, nên đúng cả khi một trong các tập là rỗng.

Sau các ví dụ trên, kỹ năng cốt lõi cần nắm là chuyển đúng qua lại giữa ngôn ngữ mô hình và hai tầng điều kiện: trước hết là một cận của toàn bộ tập, sau đó là cận tối ưu theo chính quan hệ thứ tự đã chọn.