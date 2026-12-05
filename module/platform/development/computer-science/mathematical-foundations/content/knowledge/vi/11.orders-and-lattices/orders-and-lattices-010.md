# Điểm bất động và mô hình lặp để đạt trạng thái ổn định

Nhiều hệ thống được mô tả bằng một trạng thái và một quy tắc cập nhật trạng thái đó. Ta áp dụng quy tắc, nhận trạng thái mới, rồi tiếp tục cập nhật. Nếu đến một thời điểm trạng thái không còn thay đổi, ta đạt được **điểm bất động** của quy tắc cập nhật. Ý tưởng này là nền tảng để mô hình hóa quá trình lan truyền thông tin, phân tích chương trình, tính bao đóng, giải hệ phương trình logic và đồng bộ trạng thái trong phần mềm.

Trong toán rời rạc, điểm bất động được nghiên cứu cùng quan hệ thứ tự và cấu trúc dàn. Quan hệ thứ tự cho phép so sánh các trạng thái; dàn cung cấp phép lấy cận trên và cận dưới; tính đơn điệu của quy tắc cập nhật giúp kiểm soát hướng thay đổi qua mỗi vòng lặp. Khi miền trạng thái có chiều cao hữu hạn, một quá trình tăng dần hoặc giảm dần phù hợp sẽ phải dừng sau hữu hạn bước.

## 1. Trạng thái và điểm bất động

### 1.1. Quy tắc cập nhật trạng thái

Gọi \(L\) là tập các trạng thái có thể có. Một quy tắc cập nhật là hàm:

\[
F:L\rightarrow L.
\]

Nếu trạng thái hiện tại là \(x\), sau một lần cập nhật ta nhận được:

\[
x_1=F(x).
\]

Lặp quy tắc nhiều lần:

\[
x_0,\quad x_1=F(x_0),\quad
x_2=F(x_1),\quad\ldots
\]

Ta có thể viết gọn:

\[
x_{n+1}=F(x_n).
\]

Đây là một quá trình lặp (iteration). Trạng thái ban đầu \(x_0\) và quy tắc \(F\) cùng quyết định dãy trạng thái được tạo ra.

### 1.2. Định nghĩa điểm bất động

Một phần tử \(x^*\in L\) được gọi là **điểm bất động** (fixed point) của \(F\) nếu:

\[
\boxed{F(x^*)=x^*.}
\]

Khi hệ thống đang ở trạng thái \(x^*\), áp dụng quy tắc cập nhật sẽ không làm thay đổi trạng thái.

Ví dụ, trên tập số thực, xét:

\[
F(x)=\frac{x+4}{2}.
\]

Điểm bất động thỏa:

\[
\frac{x+4}{2}=x
\quad\Longleftrightarrow\quad x=4.
\]

Vậy 4 là điểm bất động duy nhất của hàm này.

### 1.3. Điểm bất động và trạng thái ổn định

Trong mô hình cập nhật rời rạc, điểm bất động là trạng thái không đổi sau một lần áp dụng quy tắc. Tuy nhiên, trong các lĩnh vực như hệ động lực, từ “ổn định” có thể mang nghĩa mạnh hơn: nếu trạng thái bị nhiễu một lượng nhỏ, các lần cập nhật tiếp theo có đưa nó trở lại gần điểm bất động hay không.

Do đó cần phân biệt:

- **Điểm bất động:** trạng thái thỏa \(F(x^*)=x^*\).
- **Hội tụ đến điểm bất động:** dãy lặp tiến đến \(x^*\) theo một khái niệm khoảng cách hoặc thứ tự thích hợp.
- **Ổn định trước nhiễu:** các trạng thái gần \(x^*\) tiếp tục ở gần nó hoặc tiến về nó theo một tiêu chuẩn được xác định.

Một điểm bất động không tự động là điểm hút hoặc điểm ổn định trước mọi nhiễu. Muốn kết luận điều đó cần thêm điều kiện về hàm cập nhật và cấu trúc không gian trạng thái.

## 2. Quan hệ thứ tự và dàn

### 2.1. Quan hệ thứ tự bộ phận

Một quan hệ \(\preceq\) trên tập \(L\) là thứ tự bộ phận nếu có ba tính chất:

1. **Phản xạ:** \(x\preceq x\) với mọi \(x\in L\).
2. **Phản đối xứng:** nếu \(x\preceq y\) và \(y\preceq x\), thì \(x=y\).
3. **Bắc cầu:** nếu \(x\preceq y\) và \(y\preceq z\), thì \(x\preceq z\).

Ký hiệu \(x\preceq y\) không nhất thiết có nghĩa \(x\) là một số nhỏ hơn \(y\). Nó có thể biểu diễn quan hệ bao hàm, mức độ thông tin, số quyền đã cấp hoặc tập trạng thái đã biết.

Ví dụ, trên tập lũy thừa \(\mathcal{P}(U)\), ta dùng quan hệ bao hàm:

\[
A\preceq B\quad\Longleftrightarrow\quad A\subseteq B.
\]

Trạng thái \(A\) chứa ít phần tử hơn hoặc bằng trạng thái \(B\). Quan hệ này là thứ tự bộ phận.

### 2.2. Phần tử nhỏ nhất và phần tử lớn nhất

Một phần tử \(\bot\in L\) là phần tử nhỏ nhất (bottom) nếu:

\[
\bot\preceq x\quad\forall x\in L.
\]

Một phần tử \(\top\in L\) là phần tử lớn nhất (top) nếu:

\[
x\preceq\top\quad\forall x\in L.
\]

Trong tập lũy thừa \(\mathcal{P}(U)\) với quan hệ bao hàm:

- \(\bot=\varnothing\), vì tập rỗng là tập con của mọi tập.
- \(\top=U\), vì mọi tập con của \(U\) đều nằm trong \(U\).

Phần tử nhỏ nhất thường biểu diễn trạng thái chưa có thông tin hoặc chưa có sự kiện nào được xác nhận. Phần tử lớn nhất có thể biểu diễn trạng thái chứa mọi thông tin hoặc mọi khả năng đang xét.

### 2.3. Cận trên và cận dưới

Với hai phần tử \(x,y\in L\):

- Một cận trên của chúng là phần tử \(u\) sao cho \(x\preceq u\) và \(y\preceq u\).
- Một cận dưới của chúng là phần tử \(l\) sao cho \(l\preceq x\) và \(l\preceq y\).

**Cận trên nhỏ nhất** (least upper bound, supremum) được ký hiệu \(x\sqcup y\), nếu tồn tại. Nó là cận trên nhỏ hơn hoặc bằng mọi cận trên khác.

**Cận dưới lớn nhất** (greatest lower bound, infimum) được ký hiệu \(x\sqcap y\), nếu tồn tại. Nó là cận dưới lớn hơn hoặc bằng mọi cận dưới khác.

### 2.4. Dàn

Một tập có thứ tự bộ phận \(L\) là **dàn** (lattice) nếu mọi cặp phần tử \(x,y\in L\) đều có:

- Cận trên nhỏ nhất \(x\sqcup y\).
- Cận dưới lớn nhất \(x\sqcap y\).

Ví dụ, tập lũy thừa \(\mathcal{P}(U)\) là một dàn:

\[
A\sqcup B=A\cup B,\qquad
A\sqcap B=A\cap B.
\]

Nếu \(U\) hữu hạn, \(\mathcal{P}(U)\) cũng hữu hạn. Đây là cấu trúc phù hợp để mô hình hóa tập dữ kiện, tập quyền hoặc tập trạng thái đã được phát hiện.

### 2.5. Dàn đầy đủ

Một dàn \(L\) là **dàn đầy đủ** (complete lattice) nếu mọi tập con \(S\subseteq L\), kể cả tập rỗng, đều có cận trên nhỏ nhất và cận dưới lớn nhất.

Trong dàn đầy đủ:

- Cận trên nhỏ nhất của \(S\) được ký hiệu \(\bigsqcup S\).
- Cận dưới lớn nhất của \(S\) được ký hiệu \(\bigsqcap S\).
- Với tập rỗng, \(\bigsqcup\varnothing=\bot\) và \(\bigsqcap\varnothing=\top\).

Mọi tập lũy thừa \(\mathcal{P}(U)\) với quan hệ bao hàm là một dàn đầy đủ:

\[
\bigsqcup \mathcal{S}=\bigcup_{S\in\mathcal{S}}S,
\qquad
\bigsqcap \mathcal{S}=\bigcap_{S\in\mathcal{S}}S,
\]

với quy ước giao của họ rỗng bằng \(U\).

## 3. Hàm đơn điệu trên tập có thứ tự

### 3.1. Định nghĩa tính đơn điệu

Hàm \(F:L\rightarrow L\) là **đơn điệu** (monotone) nếu:

\[
x\preceq y\quad\Longrightarrow\quad
F(x)\preceq F(y).
\]

Nói cách khác, nếu trạng thái \(y\) chứa ít nhất lượng thông tin của \(x\), thì sau cập nhật, \(F(y)\) vẫn chứa ít nhất lượng thông tin của \(F(x)\).

Tính đơn điệu không có nghĩa \(F(x)\succeq x\) với mọi \(x\). Nó chỉ bảo toàn thứ tự giữa hai đầu vào. Điều kiện \(x\preceq F(x)\) là một điều kiện riêng, thường gọi là \(x\) là điểm dưới bất động (post-fixed point).

### 3.2. Ví dụ hàm đơn điệu trên tập lũy thừa

Cho \(U=\{a,b,c\}\) và một tập sự kiện ban đầu \(S_0=\{a\}\). Xét:

\[
F(X)=S_0\cup X.
\]

Nếu \(X\subseteq Y\), thì:

\[
S_0\cup X\subseteq S_0\cup Y.
\]

Do đó \(F\) đơn điệu.

Điểm bất động của \(F\) là mọi tập \(X\) chứa \(S_0\), vì:

\[
F(X)=X
\quad\Longleftrightarrow\quad
S_0\subseteq X.
\]

Điểm bất động nhỏ nhất là \(S_0\).

### 3.3. Ví dụ hàm không đơn điệu

Trên \(\mathcal{P}(\{a,b\})\), xét:

\[
F(X)=U\setminus X.
\]

Ta có \(\varnothing\subseteq\{a\}\), nhưng:

\[
F(\varnothing)=U,\qquad
F(\{a\})=\{b\}.
\]

Không có \(U\subseteq\{b\}\), nên \(F\) không đơn điệu theo quan hệ bao hàm.

Ví dụ này cho thấy phép lấy phần bù đảo chiều quan hệ bao hàm, vì vậy không thể mặc nhiên dùng định lý dành cho hàm đơn điệu.

## 4. Lặp từ dưới lên để tìm điểm bất động nhỏ nhất

### 4.1. Quá trình lặp tăng dần

Giả sử \(L\) có phần tử nhỏ nhất \(\bot\), và \(F:L\rightarrow L\) là hàm đơn điệu. Ta bắt đầu từ:

\[
x_0=\bot
\]

và lặp:

\[
x_{n+1}=F(x_n).
\]

Vì \(\bot\preceq x_1\) theo định nghĩa phần tử nhỏ nhất. Do \(F\) đơn điệu, từ \(x_0\preceq x_1\) suy ra:

\[
x_1=F(x_0)\preceq F(x_1)=x_2.
\]

Lặp lại lập luận:

\[
x_0\preceq x_1\preceq x_2\preceq\cdots.
\]

Vì vậy, dãy trạng thái không giảm theo thứ tự.

### 4.2. Vì sao dãy lặp không bỏ qua điểm bất động nhỏ nhất?

Giả sử \(y\) là một điểm bất động bất kỳ của \(F\), tức \(F(y)=y\). Vì \(\bot\preceq y\), ta có:

\[
x_0=\bot\preceq y.
\]

Nếu \(x_n\preceq y\), tính đơn điệu cho:

\[
x_{n+1}=F(x_n)\preceq F(y)=y.
\]

Theo quy nạp:

\[
x_n\preceq y\quad\forall n\in\mathbb{N}.
\]

Nếu dãy lặp đạt đến một trạng thái ổn định \(x^*\), thì \(x^*\preceq y\) với mọi điểm bất động \(y\). Do đó \(x^*\) là điểm bất động nhỏ nhất.

### 4.3. Hội tụ hữu hạn trên dàn hữu hạn

Nếu \(L\) hữu hạn và \(F\) đơn điệu, dãy bắt đầu từ \(\bot\) là dãy tăng:

\[
x_0\preceq x_1\preceq x_2\preceq\cdots.
\]

Trong một dàn hữu hạn, không thể có dãy tăng nghiêm ngặt vô hạn. Vì vậy, phải có một chỉ số \(k\) sao cho:

\[
x_k=x_{k+1}.
\]

Theo quy tắc lặp:

\[
F(x_k)=x_{k+1}=x_k.
\]

Vậy \(x_k\) là điểm bất động. Từ lập luận ở mục trước, đó là điểm bất động nhỏ nhất của \(F\).

Điều kiện hữu hạn có thể được nới thành điều kiện **chiều cao hữu hạn** (finite height): không tồn tại chuỗi tăng nghiêm ngặt có độ dài tùy ý. Một dàn có thể có vô hạn phần tử nhưng vẫn có chiều cao hữu hạn; khi đó dãy tăng nghiêm ngặt vẫn phải dừng sau một số bước bị chặn.

### 4.4. Ví dụ trên dàn hữu hạn

Xét dàn chuỗi:

\[
L=\{0,1,2,3\},\qquad 0\preceq1\preceq2\preceq3.
\]

Định nghĩa:

\[
F(x)=\min(x+1,3).
\]

Bắt đầu từ phần tử nhỏ nhất \(x_0=0\):

| Lần lặp | Trạng thái |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2 | 2 |
| 3 | 3 |
| 4 | 3 |

Vì \(F(3)=3\), thuật toán dừng ở điểm bất động \(x^*=3\). Trong ví dụ này, 3 là điểm bất động duy nhất.

### 4.5. Điểm bất động nhỏ nhất và điểm bất động lớn nhất

Khi lặp từ dưới lên, ta tìm điểm bất động nhỏ nhất nếu các điều kiện của lập luận được thỏa mãn. Tương tự, nếu \(L\) có phần tử lớn nhất \(\top\), ta có thể lặp từ trên xuống:

\[
x_0=\top,\qquad x_{n+1}=F(x_n).
\]

Với \(F\) đơn điệu, dãy sẽ giảm:

\[
\top\succeq x_1\succeq x_2\succeq\cdots.
\]

Nếu quá trình dừng, điểm bất động đạt được là điểm bất động lớn nhất. Hai hướng lặp thường được dùng cho hai kiểu phân tích khác nhau: tích lũy thông tin từ trạng thái rỗng hoặc loại dần các trạng thái khỏi tập ứng viên ban đầu.

## 5. Định lý Knaster–Tarski

### 5.1. Phát biểu

Một kết quả nền tảng của lý thuyết thứ tự là **định lý điểm bất động Knaster–Tarski**:

> Nếu \(L\) là dàn đầy đủ và \(F:L\rightarrow L\) đơn điệu, thì tập các điểm bất động của \(F\) không rỗng và bản thân nó tạo thành một dàn đầy đủ.

Đặc biệt, \(F\) có điểm bất động nhỏ nhất và điểm bất động lớn nhất.

Định lý này bảo đảm sự tồn tại của điểm bất động trong một dàn đầy đủ, ngay cả khi dàn có vô hạn phần tử và quá trình lặp không nhất thiết dừng sau hữu hạn bước.

### 5.2. Mô tả điểm bất động nhỏ nhất

Một phần tử \(x\) được gọi là **điểm trên bất động** (pre-fixed point) nếu:

\[
F(x)\preceq x.
\]

Tập các điểm trên bất động được ký hiệu:

\[
P=\{x\in L\mid F(x)\preceq x\}.
\]

Trong dàn đầy đủ, điểm bất động nhỏ nhất có thể được mô tả bởi:

\[
\operatorname{lfp}(F)=\bigsqcap P.
\]

Nghĩa là lấy cận dưới lớn nhất của tất cả các điểm trên bất động. Tương tự, với tập các điểm dưới bất động:

\[
Q=\{x\in L\mid x\preceq F(x)\},
\]

điểm bất động lớn nhất là:

\[
\operatorname{gfp}(F)=\bigsqcup Q.
\]

Ở đây \(\operatorname{lfp}\) là least fixed point và \(\operatorname{gfp}\) là greatest fixed point.

### 5.3. Vì sao định lý hữu ích?

Trong một mô hình phân tích chương trình, ta thường muốn tìm lượng thông tin nhỏ nhất đủ để thỏa mọi quy tắc suy diễn. Điểm bất động nhỏ nhất thể hiện chính xác kết quả đóng nhỏ nhất được tạo ra từ các quy tắc đó.

Trong một bài toán an toàn, ta có thể muốn tìm tập trạng thái lớn nhất vẫn thỏa một điều kiện an toàn qua mọi bước chuyển. Điểm bất động lớn nhất thường phù hợp với cách mô hình hóa này.

Định lý Knaster–Tarski bảo đảm hai đối tượng toán học đó tồn tại khi miền trạng thái là dàn đầy đủ và hàm cập nhật đơn điệu. Nó không nói rằng một chương trình tính chúng sẽ luôn dừng sau hữu hạn bước.

## 6. Khi nào lặp vô hạn vẫn cho điểm bất động?

### 6.1. Dàn đầy đủ chưa đủ để bảo đảm lặp hữu hạn

Trên một dàn đầy đủ vô hạn, một dãy tăng có thể không ổn định sau hữu hạn bước. Ví dụ, trên đoạn \([0,1]\) với thứ tự thông thường, xét:

\[
F(x)=\frac{x+1}{2}.
\]

Bắt đầu từ \(x_0=0\):

\[
x_1=\frac12,\quad
x_2=\frac34,\quad
x_3=\frac78,\quad\ldots
\]

Ta có:

\[
x_n=1-\frac{1}{2^n}.
\]

Dãy tiến gần 1 nhưng \(x_n\ne1\) với mọi \(n\) hữu hạn. Điểm bất động là 1, nhưng quá trình lặp không đạt đúng 1 sau một số bước hữu hạn.

Ví dụ này phân biệt hai kết luận:

- **Dừng hữu hạn:** tồn tại \(k\) sao cho \(x_k=x_{k+1}\).
- **Hội tụ:** dãy tiến đến giới hạn theo một cấu trúc tô-pô hoặc thứ tự đang xét.

Hai khái niệm không tương đương.

### 6.2. Tính liên tục Scott

Để liên hệ điểm bất động nhỏ nhất với giới hạn của dãy lặp trên dàn đầy đủ, ta cần điều kiện mạnh hơn tính đơn điệu. Một điều kiện thường dùng là **liên tục Scott**.

Một hàm đơn điệu \(F\) trên dàn có phần tử nhỏ nhất được gọi là liên tục Scott nếu nó bảo toàn cận trên nhỏ nhất của các chuỗi tăng có hướng thích hợp. Với một chuỗi tăng:

\[
x_0\preceq x_1\preceq x_2\preceq\cdots,
\]

điều kiện này có dạng:

\[
F\left(\bigsqcup_{n\in\mathbb{N}}x_n\right)
=\bigsqcup_{n\in\mathbb{N}}F(x_n).
\]

Với một dàn đầy đủ và hàm liên tục Scott, định lý Kleene cho biết:

\[
\operatorname{lfp}(F)
=\bigsqcup_{n\in\mathbb{N}}F^n(\bot).
\]

Ở đây \(F^0(\bot)=\bot\) và \(F^{n+1}(\bot)=F(F^n(\bot))\).

Nói cách khác, điểm bất động nhỏ nhất bằng cận trên nhỏ nhất của toàn bộ dãy lặp bắt đầu từ \(\bot\). Kết quả có thể là một giới hạn của vô hạn bước chứ không phải trạng thái mà một vòng lặp hữu hạn đã đạt tới.

### 6.3. Phân biệt ba bảo đảm

Khi phân tích một mô hình lặp, hãy xác định mình đang có bảo đảm nào:

| Điều kiện | Kết luận có thể dùng |
|---|---|
| \(F\) đơn điệu trên dàn đầy đủ | Có điểm bất động nhỏ nhất và lớn nhất theo Knaster–Tarski |
| \(F\) đơn điệu, bắt đầu từ \(\bot\), dàn có chiều cao hữu hạn | Dãy lặp tăng và ổn định sau hữu hạn bước |
| \(F\) liên tục Scott trên dàn đầy đủ thích hợp | Điểm bất động nhỏ nhất bằng cận trên của dãy lặp từ \(\bot\) |

Không nên thay thế một điều kiện bằng điều kiện khác. Đặc biệt, tính đơn điệu riêng lẻ không bảo đảm dãy lặp trên dàn vô hạn sẽ dừng sau hữu hạn bước.

## 7. Mô hình điểm bất động trong phân tích chương trình

### 7.1. Tập trạng thái có thể đạt tới

Xét một đồ thị có hướng \(G=(V,E)\), trong đó \(V\) là tập trạng thái và \((u,v)\in E\) nghĩa là hệ thống có thể chuyển từ \(u\) sang \(v\). Cho \(I\subseteq V\) là tập trạng thái ban đầu.

Định nghĩa toán tử:

\[
F(X)=I\cup\{v\in V\mid
\exists u\in X,\;(u,v)\in E\}.
\]

Với tập \(X\) gồm các trạng thái đã biết, \(F(X)\) bổ sung trạng thái ban đầu và mọi trạng thái có thể đi đến trong một bước từ \(X\).

Hàm \(F:\mathcal{P}(V)\rightarrow\mathcal{P}(V)\) đơn điệu: nếu \(X\subseteq Y\), mọi trạng thái đi được từ \(X\) cũng đi được từ \(Y\), nên \(F(X)\subseteq F(Y)\).

### 7.2. Lặp để tìm mọi trạng thái đạt tới

Bắt đầu:

\[
X_0=\varnothing,\qquad X_{n+1}=F(X_n).
\]

Các lần lặp lần lượt bổ sung:

- \(X_1\): trạng thái ban đầu.
- \(X_2\): trạng thái ban đầu và các trạng thái đi được trong một bước.
- \(X_3\): các trạng thái đi được trong tối đa hai bước.
- Tiếp tục cho đến khi không còn trạng thái mới.

Ví dụ, cho:

\[
V=\{a,b,c,d\},\quad I=\{a\},
\]

và các cạnh:

\[
E=\{(a,b),(a,c),(b,d)\}.
\]

Ta có:

| Lần lặp | Tập trạng thái |
|---:|---|
| \(X_0\) | \(\varnothing\) |
| \(X_1\) | \(\{a\}\) |
| \(X_2\) | \(\{a,b,c\}\) |
| \(X_3\) | \(\{a,b,c,d\}\) |
| \(X_4\) | \(\{a,b,c,d\}\) |

Vì \(X_4=X_3\), tập trạng thái đã ổn định. Điểm bất động nhỏ nhất là:

\[
X^*=\{a,b,c,d\}.
\]

Đây chính là tập tất cả trạng thái đạt tới từ \(a\).

### 7.3. Chứng minh tính đúng của kết quả

Để xác nhận tập điểm bất động thu được chính là tập trạng thái đạt tới, ta cần hai chiều:

1. Mọi trạng thái được thuật toán thêm vào đều đạt tới: điều này đúng vì trạng thái ban đầu đạt tới, và mỗi bước chỉ thêm trạng thái có cạnh đi từ một trạng thái đã đạt tới.
2. Mọi trạng thái đạt tới đều được thêm vào: nếu một trạng thái có đường đi độ dài \(k\) từ \(I\), thì sau tối đa \(k+1\) lần lặp, trạng thái đó được đưa vào tập.

Với đồ thị hữu hạn, quá trình thêm trạng thái sẽ dừng vì mỗi vòng lặp chưa ổn định phải thêm ít nhất một phần tử mới của \(V\). Khi dừng, ta có tập đóng theo quan hệ chuyển trạng thái và chứa \(I\).

### 7.4. Cài đặt bằng hàng đợi

Một cách triển khai hiệu quả là dùng hàng đợi để chỉ xử lý trạng thái mới:

    def reachable(start, successors):
        seen = set(start)
        queue = list(start)
        head = 0

        while head < len(queue):
            state = queue[head]
            head += 1
            for nxt in successors(state):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)

        return seen

Tập các trạng thái đã phát hiện tăng dần theo quan hệ bao hàm. Mỗi trạng thái được thêm vào hàng đợi nhiều nhất một lần, nên với đồ thị hữu hạn thuật toán kết thúc.

Thuật toán này là cách hiện thực hóa việc tính điểm bất động nhỏ nhất của toán tử đạt tới. Hàng đợi giúp tránh quét lại toàn bộ tập trạng thái ở mọi vòng lặp.

## 8. Ứng dụng trong phân tích dữ liệu và chương trình

### 8.1. Phân tích luồng dữ liệu

Trình biên dịch cần biết dữ kiện nào có thể tồn tại tại mỗi điểm trong chương trình. Ví dụ:

- Biến nào chắc chắn đã được gán giá trị?
- Biểu thức nào có thể có sẵn kết quả tính toán?
- Những định nghĩa nào có thể đến được một câu lệnh?

Mỗi điểm trong chương trình có thể gắn với một phần tử của dàn dữ kiện. Các phương trình dữ liệu mô tả cách dữ kiện được truyền qua cạnh điều khiển. Giải các phương trình bằng lặp đơn điệu sẽ tìm một điểm bất động biểu diễn kết quả phân tích.

Với miền dữ kiện hữu hạn, chẳng hạn tập lũy thừa của một tập biến hữu hạn, lặp tăng hoặc giảm thích hợp sẽ dừng sau hữu hạn bước.

### 8.2. Lan truyền quyền và quan hệ phụ thuộc

Trong hệ thống quyền, một vai trò có thể kế thừa quyền từ vai trò khác. Ta có thể định nghĩa một toán tử lấy tập quyền hiện tại và bổ sung mọi quyền được suy ra từ các quy tắc kế thừa.

Bắt đầu từ tập quyền ban đầu rồi áp dụng toán tử đến khi không còn quyền mới. Nếu toán tử đơn điệu và miền quyền là tập hữu hạn, quá trình dừng tại tập quyền đóng nhỏ nhất thỏa các quy tắc.

Mô hình này cũng áp dụng cho:

- Lan truyền nhãn và thuộc tính.
- Tính bao đóng của quan hệ.
- Tìm các phụ thuộc suy ra từ tập quy tắc.
- Tính các thành phần có thể truy cập trong đồ thị.

### 8.3. Tính bao đóng

Cho một tập quy tắc suy diễn. Nếu từ các phần tử trong \(X\) có thể suy ra thêm phần tử mới, định nghĩa \(F(X)\) là \(X\) hợp với tất cả kết quả suy ra trực tiếp.

Điểm bất động \(X^*\) thỏa:

\[
F(X^*)=X^*.
\]

Điều này có nghĩa tập \(X^*\) đã đóng dưới các quy tắc: áp dụng thêm quy tắc không tạo ra thông tin mới.

Nếu bắt đầu từ \(\bot=\varnothing\) và \(F\) đơn điệu, kết quả là bao đóng nhỏ nhất chứa các dữ kiện ban đầu. Tính nhỏ nhất bảo đảm ta không thêm thông tin không cần thiết ngoài những gì quy tắc suy ra.

## 9. Điểm bất động lớn nhất và mô hình an toàn

### 9.1. Tập trạng thái an toàn

Giả sử hệ thống có tập trạng thái \(V\), quan hệ chuyển \(E\), và \(Safe\subseteq V\) là tập trạng thái thỏa điều kiện an toàn.

Định nghĩa:

\[
\operatorname{Pre}_{\forall}(X)
=\{s\in V\mid
\forall t,\;(s,t)\in E\rightarrow t\in X\}.
\]

Đây là tập trạng thái mà mọi bước chuyển tiếp hợp lệ đều dẫn đến một trạng thái thuộc \(X\).

Xét toán tử:

\[
G(X)=Safe\cap\operatorname{Pre}_{\forall}(X).
\]

Nếu \(X\subseteq Y\), ta có \(\operatorname{Pre}_{\forall}(X)\subseteq\operatorname{Pre}_{\forall}(Y)\), nên \(G\) đơn điệu.

### 9.2. Lặp từ trên xuống

Bắt đầu từ:

\[
X_0=V,\qquad X_{n+1}=G(X_n).
\]

Lần đầu loại các trạng thái không an toàn. Các lần sau loại trạng thái có thể chuyển đến một trạng thái đã bị loại. Khi ổn định, tập còn lại là điểm bất động lớn nhất của \(G\).

Với hệ thống hữu hạn, quá trình dừng sau hữu hạn bước vì mỗi bước thay đổi phải loại ít nhất một trạng thái. Tập kết quả biểu diễn các trạng thái an toàn theo tiêu chí mọi bước chuyển tiếp vẫn ở trong tập an toàn.

### 9.3. Vì sao dùng điểm bất động lớn nhất?

Ở bài toán đạt tới, ta thường muốn tìm tập nhỏ nhất chứa trạng thái ban đầu và đóng dưới các bước chuyển. Ở bài toán an toàn, ta thường muốn giữ lại tập lớn nhất gồm các trạng thái thỏa điều kiện và không dẫn ra ngoài tập đó.

Hai bài toán có hướng lặp khác nhau:

- Lặp từ \(\bot\) để tích lũy những gì chắc chắn suy ra.
- Lặp từ \(\top\) để loại dần những gì không thể thỏa điều kiện.

Việc chọn điểm bất động nhỏ nhất hay lớn nhất phụ thuộc vào ý nghĩa của thứ tự và câu hỏi cần trả lời.

## 10. Điều kiện để mô hình lặp hoạt động đúng

Khi xây dựng mô hình lặp, cần kiểm tra các điều kiện sau:

1. **Miền trạng thái rõ ràng:** xác định tập \(L\) và ý nghĩa của từng phần tử.
2. **Thứ tự phù hợp:** xác định \(x\preceq y\) biểu diễn quan hệ gì.
3. **Quy tắc tự ánh xạ:** \(F\) phải nhận trạng thái trong \(L\) và trả về trạng thái cũng thuộc \(L\).
4. **Tính đơn điệu:** chứng minh \(x\preceq y\Rightarrow F(x)\preceq F(y)\) nếu dùng các định lý điểm bất động đơn điệu.
5. **Điểm bắt đầu phù hợp:** để có dãy tăng từ dưới lên, bắt đầu tại \(\bot\); để có dãy giảm từ trên xuống, bắt đầu tại \(\top\).
6. **Điều kiện kết thúc hoặc hội tụ:** xác định dàn hữu hạn, chiều cao hữu hạn hoặc điều kiện liên tục thích hợp.
7. **Tiêu chuẩn dừng:** kiểm tra \(x_{n+1}=x_n\), hoặc một điều kiện hội tụ được định nghĩa rõ.

Không phải mọi quy tắc cập nhật đều đơn điệu. Không phải mọi dãy lặp đều tăng hoặc giảm. Nếu không chứng minh được các điều kiện, việc lặp có thể dao động hoặc đi vào chu kỳ.

### 10.1. Ví dụ dao động khi thiếu tính đơn điệu

Trên dàn \(\mathcal{P}(\{a,b\})\), xét hàm phần bù:

\[
F(X)=U\setminus X,\qquad U=\{a,b\}.
\]

Bắt đầu từ \(X_0=\{a\}\):

\[
\{a\}\rightarrow\{b\}\rightarrow\{a\}\rightarrow\cdots.
\]

Quá trình tạo chu kỳ độ dài 2 và không đạt điểm bất động. Hàm phần bù không đơn điệu theo quan hệ bao hàm, nên không thể áp dụng kết luận về dãy tăng từ dưới lên.

### 10.2. Kiểm tra điểm bất động không đồng nghĩa chứng minh điểm bất động mong muốn

Một trạng thái thỏa \(F(x)=x\) chỉ chứng minh nó là điểm bất động. Nếu bài toán yêu cầu điểm bất động nhỏ nhất hoặc lớn nhất, cần chứng minh thêm quan hệ với mọi điểm bất động khác.

Tương tự, một chương trình dừng khi không còn cập nhật nào thay đổi dữ liệu. Điều đó chứng minh trạng thái hiện tại là điểm bất động của quy tắc đã cài đặt, nhưng chưa chứng minh quy tắc được cài đặt đúng với đặc tả ban đầu.

## 11. Quy trình thiết kế và chứng minh một mô hình lặp

Có thể tổ chức lời giải theo trình tự:

1. **Mô tả trạng thái:** nêu rõ mỗi trạng thái lưu thông tin gì.
2. **Định nghĩa thứ tự:** giải thích khi nào trạng thái này chứa ít nhất thông tin của trạng thái kia.
3. **Định nghĩa toán tử:** viết \(F(x)\) bằng công thức hoặc quy tắc.
4. **Chứng minh đơn điệu:** lấy \(x\preceq y\) tùy ý và suy ra \(F(x)\preceq F(y)\).
5. **Chọn hướng lặp:** dùng \(\bot\) cho quá trình tăng hoặc \(\top\) cho quá trình giảm.
6. **Chứng minh dãy có hướng:** dùng tính đơn điệu và quan hệ giữa phần tử đầu với ảnh của nó.
7. **Chứng minh dừng hoặc hội tụ:** dựa trên tính hữu hạn, chiều cao hữu hạn hoặc điều kiện liên tục.
8. **Xác nhận tính chất điểm bất động:** kiểm tra \(F(x^*)=x^*\).
9. **Chứng minh tính tối tiểu hoặc tối đại:** so sánh \(x^*\) với các điểm bất động khác.
10. **Liên hệ với yêu cầu:** giải thích vì sao điểm bất động biểu diễn trạng thái cần tìm.

Trình tự này tách biệt ba câu hỏi thường bị trộn lẫn: điểm bất động có tồn tại không, phép lặp có tìm được nó không, và kết quả có đúng với ý nghĩa của bài toán không.

## 12. Những lỗi thường gặp

- **Nhầm điểm bất động với điểm hút:** \(F(x^*)=x^*\) không tự bảo đảm các trạng thái lân cận tiến về \(x^*\).
- **Nhầm đơn điệu với tăng nghiêm ngặt:** đơn điệu chỉ bảo toàn thứ tự giữa các đầu vào.
- **Không nêu quan hệ thứ tự:** các khái niệm nhỏ nhất, lớn nhất, tăng và giảm phụ thuộc vào quan hệ đang dùng.
- **Bắt đầu từ trạng thái tùy ý:** với hàm đơn điệu, một điểm bắt đầu bất kỳ không nhất thiết tạo dãy tăng hoặc giảm.
- **Cho rằng dàn đầy đủ bảo đảm lặp dừng hữu hạn:** dàn vô hạn có thể có dãy tăng không ổn định sau hữu hạn bước.
- **Nhầm hội tụ với dừng:** dãy có thể tiến đến giới hạn mà không bao giờ đạt đúng giới hạn ở một bước hữu hạn.
- **Dùng định lý Knaster–Tarski khi thiếu dàn đầy đủ hoặc tính đơn điệu:** phải kiểm tra đủ giả thiết.
- **Nhầm điểm bất động nhỏ nhất với phần tử nhỏ nhất của toàn dàn:** điểm bất động nhỏ nhất chỉ nhỏ nhất trong tập các điểm bất động.
- **Chỉ kiểm tra điều kiện dừng:** cần chứng minh kết quả điểm bất động cũng đáp ứng đặc tả của hệ thống.
- **Bỏ qua trạng thái không thể đạt tới:** trong phân tích đạt tới, chỉ các trạng thái được suy ra từ trạng thái ban đầu mới thuộc điểm bất động nhỏ nhất.

## 13. Tự kiểm tra

1. Định nghĩa điểm bất động của hàm \(F:L\rightarrow L\).
2. Phân biệt điểm bất động với điểm hút hoặc trạng thái ổn định trước nhiễu.
3. Một hàm đơn điệu trên tập có thứ tự phải thỏa điều kiện nào?
4. Trong dàn lũy thừa \(\mathcal{P}(U)\), phần tử nhỏ nhất và lớn nhất là gì?
5. Vì sao lặp một hàm đơn điệu từ \(\bot\) tạo ra dãy không giảm?
6. Điều kiện nào bảo đảm dãy tăng lặp sẽ dừng sau hữu hạn bước?
7. Định lý Knaster–Tarski bảo đảm điều gì?
8. Vì sao dàn đầy đủ vô hạn không tự bảo đảm lặp hữu hạn?
9. Trong bài toán tìm trạng thái đạt tới của đồ thị, toán tử \(F(X)\) có ý nghĩa gì?
10. Khi nào nên tìm điểm bất động lớn nhất thay vì nhỏ nhất?

**Gợi ý trả lời:**

1. \(x^*\) là điểm bất động nếu \(F(x^*)=x^*\).
2. Điểm bất động chỉ nói cập nhật không đổi trạng thái; điểm hút hoặc ổn định còn yêu cầu hành vi của các trạng thái lân cận.
3. Nếu \(x\preceq y\) thì \(F(x)\preceq F(y)\).
4. \(\bot=\varnothing\), \(\top=U\).
5. Vì \(\bot\preceq F(\bot)\), rồi tính đơn điệu bảo toàn quan hệ qua mỗi lần lặp.
6. Dàn hữu hạn hoặc có chiều cao hữu hạn, cùng với tính đơn điệu và khởi tạo từ \(\bot\).
7. Mọi hàm đơn điệu trên dàn đầy đủ có điểm bất động nhỏ nhất và lớn nhất.
8. Có thể tồn tại dãy tăng vô hạn chỉ tiến tới cận trên mà không đạt nó ở bước hữu hạn.
9. Nó hợp trạng thái ban đầu với mọi trạng thái đi được trong một bước từ tập hiện tại.
10. Khi cần giữ tập lớn nhất thỏa một điều kiện bất biến, chẳng hạn tập trạng thái an toàn dưới mọi bước chuyển.

## 14. Kết nối với các chủ đề tiếp theo

Điểm bất động kết nối quan hệ thứ tự, dàn, tính đơn điệu và mô hình lặp thành một phương pháp chung để giải các bài toán trạng thái ổn định. Lặp từ phần tử nhỏ nhất thường xây dựng điểm bất động nhỏ nhất bằng cách tích lũy thông tin; lặp từ phần tử lớn nhất thường tìm điểm bất động lớn nhất bằng cách loại bỏ các khả năng không phù hợp.

Trong khoa học máy tính, mô hình này được dùng để tính trạng thái đạt tới, phân tích luồng dữ liệu, suy diễn quyền, tính bao đóng và kiểm tra điều kiện an toàn. Khi áp dụng, hãy chứng minh rõ miền trạng thái, thứ tự, tính đơn điệu và điều kiện dừng hoặc hội tụ trước khi diễn giải kết quả như một trạng thái ổn định.
