# Tính liên tục và các tính chất trên khoảng đóng

Tính liên tục diễn đạt một yêu cầu về sự ổn định cục bộ: khi đầu vào thay đổi đủ nhỏ quanh một điểm, đầu ra cũng thay đổi nhỏ theo mức chính xác được yêu cầu. Trên một khoảng đóng và bị chặn, tính chất cục bộ này dẫn đến những bảo đảm toàn cục mạnh: hàm bị chặn, đạt giá trị lớn nhất và nhỏ nhất, nhận mọi giá trị trung gian và liên tục đều.

Những kết quả ấy là cơ sở để lập luận về sự tồn tại của nghiệm, nghiệm tối ưu và độ chính xác của các thuật toán gần đúng. Mỗi bảo đảm đi cùng giả thiết cụ thể; bỏ tính liên tục hoặc bỏ tính đóng, bị chặn của miền có thể làm kết luận thất bại.

## 1. Tính liên tục tại một điểm

Cho hàm \(f:D\to\mathbb R\), với \(D\subseteq\mathbb R\), và \(c\in D\). Hàm **liên tục tại \(c\)** nếu

\[
\forall\varepsilon>0,\ \exists\delta>0,\ 
\forall x\in D:
|x-c|<\delta\implies|f(x)-f(c)|<\varepsilon.
\]

Trong phát biểu này:

- \(\varepsilon\) là mức sai lệch đầu ra cho phép, được chọn trước.
- \(\delta\) là mức sai lệch đầu vào đủ để bảo đảm yêu cầu đó.
- \(\delta\) có thể phụ thuộc vào \(\varepsilon\), điểm \(c\) và hàm \(f\), nhưng phải dùng được cho mọi \(x\) trong vùng đang xét.

Tại một điểm mà giới hạn thông thường được xét, điều kiện tương đương với

\[
\lim_{x\to c}f(x)=f(c),
\]

trong đó \(x\) tiến đến \(c\) qua các điểm thuộc miền xác định. Cần có đủ ba yếu tố: \(f(c)\) được xác định, giới hạn tồn tại và giới hạn bằng giá trị tại điểm.

Việc một công thức có giới hạn hữu hạn chưa làm hàm liên tục nếu giá trị tại điểm được gán khác giới hạn.

### Ví dụ: kiểm tra bằng định nghĩa

Với \(f(x)=3x-2\), ta có

\[
|f(x)-f(c)|=3|x-c|.
\]

Cho \(\varepsilon>0\), chọn \(\delta=\varepsilon/3\). Khi \(|x-c|<\delta\), suy ra \(|f(x)-f(c)|<\varepsilon\). Hàm liên tục tại mọi số thực \(c\).

Định nghĩa không nói rằng sai lệch đầu ra bằng không. Nó bảo đảm có thể làm sai lệch nhỏ đến mức tùy ý bằng cách kiểm soát đầu vào đủ chặt.

## 2. Liên tục trên [a,b] và cách hiểu tại hai đầu mút

Trong bài, \([a,b]\) là một khoảng thực với \(a<b\), hai đầu mút hữu hạn. Khoảng này vừa **đóng** vừa **bị chặn**.

Hàm \(f:[a,b]\to\mathbb R\) liên tục trên \([a,b]\) khi liên tục tại mọi điểm theo miền đang xét. Cụ thể:

\[
\lim_{x\to c}f(x)=f(c),\qquad a<c<b,
\]

\[
\lim_{x\to a^+}f(x)=f(a),
\qquad
\lim_{x\to b^-}f(x)=f(b).
\]

Tại \(a\), chỉ cần xét từ bên phải; tại \(b\), chỉ cần xét từ bên trái. Không cần hàm được xác định ngoài khoảng để phát biểu tính liên tục trên khoảng đó.

Ví dụ \(f(x)=\sqrt{x}\) liên tục trên \([0,1]\). Tại \(0\), ta xét các đầu vào \(x\ge0\), không yêu cầu giá trị thực của \(\sqrt{x}\) khi \(x<0\).

Cách nói “liên tục trên khoảng đóng” không có nghĩa chỉ kiểm tra hai đầu mút. Phải kiểm tra mọi điểm bên trong và điều kiện một phía phù hợp ở hai đầu.

## 3. Các phép toán bảo toàn tính liên tục

Nếu \(f,g\) liên tục tại \(c\), thì các hàm sau cũng liên tục tại \(c\):

\[
f+g,\qquad f-g,\qquad fg,\qquad \alpha f
\]

với hằng số \(\alpha\). Thương \(f/g\) liên tục tại \(c\) nếu thêm điều kiện \(g(c)\ne0\).

Nếu \(g\) liên tục tại \(c\), \(f\) liên tục tại \(g(c)\) và các miền xác định phù hợp, thì hàm hợp \(f\circ g\) liên tục tại \(c\).

Nhờ các quy tắc này:

- Đa thức liên tục trên \(\mathbb R\).
- Hàm hữu tỉ liên tục tại những điểm mẫu số khác không.
- Hàm trị tuyệt đối liên tục trên \(\mathbb R\).
- Các hàm căn, mũ, logarit và lượng giác cơ bản liên tục trên miền xác định tương ứng.

Điều kiện về miền không được bỏ qua. Chẳng hạn \(1/(x-1)\) không phải hàm liên tục trên \([0,2]\), vì không được xác định tại \(1\).

### Hàm cho bởi nhiều công thức

Xét

\[
f(x)=
\begin{cases}
x+1,&x<0,\\
2x+c,&x\ge0.
\end{cases}
\]

Hai nhánh liên tục trong miền riêng. Tại điểm ghép \(0\), giới hạn trái bằng \(1\), giới hạn phải và \(f(0)\) bằng \(c\). Hàm liên tục tại \(0\) khi và chỉ khi \(c=1\).

Không thể kết luận một hàm nhiều nhánh liên tục chỉ vì mỗi công thức riêng đều là đa thức.

## 4. Nhận diện các dạng gián đoạn

### 4.1. Giá trị tại điểm không khớp giới hạn

Cho

\[
f(x)=
\begin{cases}
\dfrac{x^2-1}{x-1},&x\ne1,\\
0,&x=1.
\end{cases}
\]

Khi \(x\ne1\), công thức rút gọn thành \(x+1\), nên giới hạn tại \(1\) bằng \(2\). Vì \(f(1)=0\), hàm gián đoạn tại \(1\). Nếu gán lại \(f(1)=2\), gián đoạn được khử.

### 4.2. Hai giới hạn một phía khác nhau

Hàm

\[
g(x)=
\begin{cases}
-1,&x<0,\\
1,&x\ge0
\end{cases}
\]

có bước nhảy tại \(0\). Không thể sửa chỉ một giá trị \(g(0)\) để làm hai giới hạn một phía bằng nhau.

### 4.3. Giá trị tăng không bị chặn gần một điểm

Hàm \(1/x\) không có giới hạn hữu hạn khi \(x\to0^+\). Gán một số thực bất kỳ tại \(0\) không làm nó liên tục từ bên phải ở đó.

Phân biệt các tình huống này giúp xác định chính xác giả thiết của các định lý sau, thay vì dựa vào cảm giác rằng đồ thị “khá liền”.

## 5. Vì sao khoảng đóng và bị chặn có vai trò đặc biệt?

Khoảng \([a,b]\) có một tính chất nền tảng: mọi dãy điểm nằm trong khoảng đều có một dãy con hội tụ đến một điểm vẫn thuộc \([a,b]\). Đây là một biểu hiện của tính **compact** trong \(\mathbb R\).

Có hai phần cùng tham gia:

- Tính bị chặn ngăn dãy điểm đi xa vô hạn.
- Tính đóng giữ các giới hạn tại biên ở lại trong miền.

Tính liên tục nối sự hội tụ của đầu vào với đầu ra. Cụ thể, nếu \(x_k\to c\) và các \(x_k,c\) thuộc miền, thì

\[
f(x_k)\to f(c).
\]

Chiều ngược cũng đúng: nếu mọi dãy \(x_k\to c\) trong miền đều có \(f(x_k)\to f(c)\), thì hàm liên tục tại \(c\).

Sự kết hợp giữa dãy con hội tụ và tính liên tục là cơ sở cho các chứng minh về bị chặn, cực trị và liên tục đều trên \([a,b]\).

## 6. Định lý giá trị trung gian

Nếu \(f\) liên tục trên \([a,b]\), thì với mọi số \(y\) nằm giữa \(f(a)\) và \(f(b)\), tồn tại \(c\in[a,b]\) sao cho

\[
\boxed{f(c)=y.}
\]

Nếu \(y\) nằm nghiêm ngặt giữa hai giá trị đầu mút, có thể chọn \(c\in(a,b)\).

Hệ quả tìm nghiệm rất quan trọng:

\[
f(a)f(b)<0
\quad\Longrightarrow\quad
\exists c\in(a,b):f(c)=0.
\]

Nếu một đầu mút đã có giá trị bằng không, đầu mút đó là nghiệm. Tính liên tục bảo đảm hàm không nhảy từ một phía của mức \(y\) sang phía kia mà bỏ qua mức đó.

### Ý tưởng chứng minh bằng chia đôi

Giả sử \(f(a)<y<f(b)\). Chia đôi khoảng và giữ một nửa có hai đầu vẫn kẹp mức \(y\). Nếu giá trị tại trung điểm bằng \(y\), đã có kết quả. Nếu không, lặp lại.

Các khoảng đóng được giữ lồng nhau và độ dài tiến về không, nên có một điểm giới hạn chung \(c\). Hai dãy đầu mút cùng tiến về \(c\). Tính liên tục buộc các giá trị ở hai đầu cùng tiến về \(f(c)\); vì chúng luôn nằm ở hai phía của \(y\), suy ra \(f(c)=y\).

### Điều định lý không khẳng định

Định lý bảo đảm tồn tại, chưa bảo đảm duy nhất. Hàm có thể đi qua cùng mức nhiều lần. Nếu có thêm tính đơn điệu nghiêm ngặt trên khoảng, mỗi mức chỉ có nhiều nhất một nghiệm.

Điều kiện đổi dấu là điều kiện đủ để có nghiệm, không phải điều kiện cần. Ví dụ \(f(x)=x^2\) có nghiệm \(0\) trên \([-1,1]\), dù hai giá trị đầu mút đều bằng \(1\).

Nếu bỏ liên tục, kết luận có thể sai. Hàm bước nhảy ở mục 4 có \(g(-1)=-1\), \(g(1)=1\), nhưng không nhận giá trị \(0\).

## 7. Hàm liên tục trên [a,b] luôn bị chặn

Nếu \(f\) liên tục trên \([a,b]\), tồn tại một số hữu hạn \(K\) sao cho

\[
\boxed{|f(x)|\le K\quad\text{với mọi }x\in[a,b].}
\]

Điều này là một bảo đảm toàn cục. Định nghĩa liên tục tại từng điểm chỉ nói về lân cận của điểm đó; tính compact cho phép kiểm soát toàn bộ khoảng.

### Lập luận bằng phản chứng

Giả sử hàm không bị chặn. Với mỗi số nguyên dương \(k\), chọn \(x_k\in[a,b]\) sao cho

\[
|f(x_k)|>k.
\]

Dãy \(x_k\) có một dãy con \(x_{k_j}\) hội tụ đến \(c\in[a,b]\). Tính liên tục cho

\[
f(x_{k_j})\to f(c),
\]

một số hữu hạn. Nhưng \(|f(x_{k_j})|>k_j\to\infty\), mâu thuẫn.

Kết quả không nói rằng chỉ từ hai giá trị \(f(a),f(b)\) đã biết được một chặn tốt. Hàm có thể đạt giá trị lớn ở giữa khoảng. Chẳng hạn \(f(x)=1-x^2\) trên \([-1,1]\) có hai giá trị đầu mút bằng không nhưng giá trị lớn nhất bằng \(1\).

## 8. Định lý đạt giá trị lớn nhất và nhỏ nhất

Nếu \(f\) liên tục trên \([a,b]\), tồn tại \(x_{\min},x_{\max}\in[a,b]\) sao cho

\[
\boxed{
f(x_{\min})\le f(x)\le f(x_{\max})
\quad\text{với mọi }x\in[a,b].}
\]

Đây là định lý giá trị cực trị, thường gọi là định lý Weierstrass.

Cần phân biệt:

- **Bị chặn trên:** có một số lớn hơn hoặc bằng mọi giá trị hàm.
- **Có cận trên đúng:** có số nhỏ nhất trong các chặn trên, ký hiệu \(\sup f([a,b])\).
- **Đạt giá trị lớn nhất:** có một điểm của miền mà giá trị hàm bằng cận trên đúng ấy.

Tính liên tục trên \([a,b]\) bảo đảm điều cuối cùng, mạnh hơn việc chỉ bị chặn.

### Ý tưởng chứng minh cho giá trị lớn nhất

Theo mục 7, tập giá trị bị chặn. Đặt

\[
M=\sup\{f(x):x\in[a,b]\}.
\]

Với mỗi \(k\), chọn \(x_k\) sao cho \(M-1/k<f(x_k)\le M\). Có dãy con \(x_{k_j}\to x_*\in[a,b]\). Khi đó

\[
f(x_{k_j})\to M
\]

do cách chọn, đồng thời \(f(x_{k_j})\to f(x_*)\) do liên tục. Suy ra \(f(x_*)=M\). Giá trị nhỏ nhất được chứng minh tương tự hoặc bằng cách áp dụng kết quả cho \(-f\).

### Ví dụ

Với \(f(x)=(x-1)^2+2\) trên \([-1,3]\), giá trị nhỏ nhất là \(2\), đạt tại \(x=1\). Giá trị lớn nhất là \(6\), đạt tại cả \(-1\) và \(3\).

Định lý không bảo đảm vị trí đạt cực trị là duy nhất, cũng không bảo đảm nằm bên trong khoảng. Hàm \(f(x)=x\) trên \([0,1]\) đạt nhỏ nhất tại đầu trái và lớn nhất tại đầu phải.

Từ định lý cực trị và giá trị trung gian, ảnh của một khoảng đóng qua hàm liên tục là một khoảng đóng:

\[
f([a,b])=[m,M],
\]

với \(m\) và \(M\) là giá trị nhỏ nhất, lớn nhất. Chúng không nhất thiết bằng \(f(a),f(b)\), trừ khi có thêm cấu trúc như tính đơn điệu.

## 9. Phản ví dụ khi thiếu các giả thiết

| Tình huống | Ví dụ | Điều thất bại |
|---|---|---|
| Miền bị chặn nhưng không đóng | \(f(x)=x\) trên \((0,1)\) | Có cận \(0,1\) nhưng không đạt nhỏ nhất, lớn nhất |
| Miền không chứa điểm biên nguy hiểm | \(f(x)=1/x\) trên \((0,1]\) | Liên tục trên miền nhưng không bị chặn |
| Miền đóng nhưng không bị chặn | \(f(x)=x\) trên \(\mathbb R\) | Không bị chặn và không có cực trị toàn cục |
| Khoảng đóng, bị chặn nhưng hàm gián đoạn | \(f(x)=1/x\) với \(x>0\), \(f(0)=0\), trên \([0,1]\) | Không bị chặn |
| Hàm bị chặn nhưng gián đoạn trên khoảng đóng | \(f(x)=x\) nếu \(x<1\), \(f(1)=0\), trên \([0,1]\) | Cận trên đúng bằng \(1\) nhưng không đạt |

Các ví dụ không nói rằng thiếu một giả thiết thì kết luận luôn sai. Chẳng hạn hàm hằng vẫn bị chặn và đạt cực trị trên nhiều miền không compact. Ý nghĩa chính xác là: nếu thiếu giả thiết, không thể dùng định lý để bảo đảm kết luận cho mọi hàm thuộc tình huống đó.

Khoảng \([0,+\infty)\) chứa đầu mút \(0\) và là một tập đóng, nhưng không bị chặn. Nó không thuộc loại khoảng hữu hạn \([a,b]\) đang dùng trong các định lý trên.

## 10. Liên tục đều: một mức kiểm soát cho cả miền

Liên tục tại từng điểm cho phép \(\delta\) phụ thuộc vào điểm. **Liên tục đều** yêu cầu dùng một \(\delta\) chung cho mọi cặp điểm trong miền:

\[
\forall\varepsilon>0,\ \exists\delta>0,
\ \forall x,y\in D:
|x-y|<\delta\implies|f(x)-f(y)|<\varepsilon.
\]

Thứ tự lượng từ làm nên khác biệt. Sau khi chọn \(\delta\), ta chưa được biết trước cặp \(x,y\) nào sẽ được đưa vào.

Định lý Heine–Cantor phát biểu:

\[
\boxed{f\text{ liên tục trên }[a,b]
\implies f\text{ liên tục đều trên }[a,b].}
\]

### Ý tưởng chứng minh

Nếu không liên tục đều, có một \(\varepsilon_0>0\) và các cặp \(x_k,y_k\in[a,b]\) sao cho

\[
|x_k-y_k|<1/k,
\qquad
|f(x_k)-f(y_k)|\ge\varepsilon_0.
\]

Chọn dãy con \(x_{k_j}\to c\in[a,b]\). Vì khoảng cách giữa hai điểm tiến về không, \(y_{k_j}\to c\) theo cùng dãy con. Tính liên tục cho cả hai dãy giá trị tiến về \(f(c)\), nên hiệu của chúng tiến về không, mâu thuẫn.

### Ví dụ: cùng hàm nhưng khác miền

Với \(f(x)=x^2\) trên \([0,1]\),

\[
|x^2-y^2|=|x-y||x+y|\le2|x-y|.
\]

Chọn \(\delta=\varepsilon/2\) dùng được cho mọi \(x,y\in[0,1]\).

Nhưng \(x^2\) không liên tục đều trên toàn \(\mathbb R\). Lấy

\[
x_k=k,\qquad y_k=k+1/k.
\]

Ta có \(|x_k-y_k|=1/k\to0\), trong khi

\[
|y_k^2-x_k^2|=2+1/k^2>2.
\]

Khoảng cách đầu vào nhỏ dần nhưng không có kiểm soát đầu ra chung cho toàn miền vô hạn.

## 11. Liên tục đều không đồng nghĩa có chặn tuyến tính cho sai lệch

Nếu có hằng số \(L\) sao cho

\[
|f(x)-f(y)|\le L|x-y|
\quad\text{với mọi }x,y\in D,
\]

thì hàm có tính **Lipschitz** trên miền đó, và liên tục đều. Khi \(L>0\), có thể chọn \(\delta=\varepsilon/L\).

Chiều ngược không đúng. Hàm \(f(x)=\sqrt{x}\) liên tục đều trên \([0,1]\), nhưng không có một hằng số Lipschitz hữu hạn trên cả khoảng. Nếu có \(L\), đặt \(y=0\), \(x>0\), ta phải có

\[
\sqrt{x}\le Lx,
\qquad
\frac1{\sqrt{x}}\le L,
\]

điều không thể khi \(x\to0^+\).

Tuy nhiên,

\[
|\sqrt{x}-\sqrt{y}|\le\sqrt{|x-y|},
\]

nên chọn \(\delta=\varepsilon^2\) vẫn bảo đảm liên tục đều.

Định lý Heine–Cantor cho sự tồn tại của một mức kiểm soát chung, chưa tự cung cấp công thức tốt nhất để tính mức đó. Khi thiết kế thuật toán có sai số đầu vào, cần một đánh giá định lượng phù hợp với hàm, chứ không chỉ tên của định lý.

## 12. Mẫu số không bằng không sẽ cách đều không trên [a,b]

Giả sử \(g\) liên tục trên \([a,b]\) và

\[
g(x)\ne0\quad\text{với mọi }x\in[a,b].
\]

Hàm \(|g|\) cũng liên tục, nên đạt giá trị nhỏ nhất tại một điểm. Vì không có điểm nào bằng không, giá trị nhỏ nhất này là một số \(m>0\). Do đó,

\[
\boxed{|g(x)|\ge m>0\quad\text{trên toàn khoảng}.}
\]

Suy ra \(1/g\) liên tục và bị chặn về trị tuyệt đối bởi \(1/m\).

Điều này giúp phân biệt “mẫu số không bằng không tại từng điểm” với “mẫu số có một khoảng cách dương chung khỏi không”. Trên khoảng compact và với tính liên tục, hai yêu cầu được nối với nhau bởi định lý cực trị.

Ví dụ, \(g(x)=x+2\) trên \([-1,1]\) có \(g(x)\ge1\), nên \(|1/g(x)|\le1\). Ngược lại, \(g(x)=x\) trên \((0,1]\) luôn khác không nhưng không có chặn dưới dương chung; \(1/g(x)\) không bị chặn.

Tương tự, nếu \(f(x)>q\) tại mọi điểm trên \([a,b]\) và \(f\) liên tục, tồn tại một biên dương \(\eta\) sao cho \(f(x)\ge q+\eta\) trên cả khoảng. Bảo đảm này hữu ích khi cần chứng minh một điều kiện ngưỡng có khoảng an toàn chung.

## 13. Ứng dụng: phương pháp chia đôi có bảo đảm tồn tại và sai số

Giả sử \(f\) liên tục trên \([a_0,b_0]\) và

\[
f(a_0)f(b_0)<0.
\]

Định lý giá trị trung gian bảo đảm có ít nhất một nghiệm trong khoảng. Phương pháp chia đôi giữ một khoảng kẹp nghiệm:

```text
Nếu một đầu mút có giá trị bằng 0, trả về đầu mút đó.
Giữ khoảng [a,b] với hai giá trị đầu mút khác dấu.
Lặp:
    c = (a+b)/2
    Nếu f(c) = 0, trả về c.
    Nếu f(a) và f(c) khác dấu, giữ [a,c].
    Ngược lại, giữ [c,b].
```

Bất biến quan trọng là: hàm liên tục trên khoảng đang giữ, hai giá trị đầu mút khác dấu, nên khoảng vẫn chứa một nghiệm.

Sau \(k\) lần thu hẹp, độ dài khoảng bằng

\[
\frac{b_0-a_0}{2^k}.
\]

Nếu lấy trung điểm của khoảng lúc đó làm giá trị gần đúng, khoảng cách đến một nghiệm nằm trong khoảng không vượt quá

\[
\boxed{\frac{b_0-a_0}{2^{k+1}}.}
\]

Vì thế, có thể quyết định số bước từ yêu cầu sai số theo vị trí, với bậc số lần đánh giá hàm gắn với \(\log_2((b_0-a_0)/\varepsilon)\) khi cần độ chính xác \(\varepsilon\) nhỏ hơn độ dài ban đầu. Đây là đếm các bước đánh giá và chia khoảng, chưa phải phân tích chi phí bit để tính hàm với độ chính xác tùy ý.

### Ví dụ

Xét \(f(x)=x^3-x-1\) trên \([1,2]\). Hàm là đa thức nên liên tục; \(f(1)=-1\), \(f(2)=5\), nên có nghiệm trong \((1,2)\).

| Trung điểm được xét | Giá trị hàm | Khoảng được giữ |
|---|---|---|
| \(1.5\) | \(0.875\) | \([1,1.5]\) |
| \(1.25\) | \(-0.296875\) | \([1.25,1.5]\) |
| \(1.375\) | \(0.224609375\) | \([1.25,1.375]\) |

Sau ba lần thu hẹp, độ dài khoảng là \(1/8\). Trung điểm tiếp theo của khoảng này có sai số vị trí không vượt quá \(1/16\) đối với nghiệm được kẹp.

Phương pháp không đòi hàm đơn điệu để bảo đảm giữ ít nhất một nghiệm. Nếu cần kết luận nghiệm duy nhất, phải có lập luận bổ sung. Với ví dụ này, nếu \(1\le x<y\le2\), thì

\[
f(y)-f(x)=(y-x)(y^2+xy+x^2-1)>0,
\]

nên hàm tăng nghiêm ngặt và nghiệm trong khoảng là duy nhất.

### Hai điểm cần chú ý khi hiện thực

Nếu bỏ liên tục, chia đôi có thể thu hẹp quanh một điểm nhảy mà không có nghiệm. Ngoài ra, khi giá trị hàm được tính gần đúng, dấu nhận được có thể không chắc chắn nếu sai số đánh giá lớn so với độ lớn giá trị. Bảo đảm toán học dựa vào các dấu đúng; cài đặt cần kiểm soát độ chính xác hoặc nhận diện khi dấu chưa xác định đáng tin cậy.

## 14. Tính liên tục cung cấp điều gì cho một bài toán tính toán?

Các định lý trên cho những loại bảo đảm khác nhau:

| Câu hỏi | Công cụ phù hợp |
|---|---|
| Một mức đầu ra giữa hai mức đã biết có được đạt không? | Giá trị trung gian |
| Có nghiệm khi giá trị đổi dấu không? | Hệ quả của giá trị trung gian |
| Hàm có thể tăng vô hạn trên miền đang xét không? | Định lý bị chặn trên khoảng compact |
| Có tồn tại điểm tối ưu toàn cục không? | Định lý đạt cực trị |
| Có thể dùng một mức sai số đầu vào chung cho cả miền không? | Liên tục đều |
| Một mẫu số liên tục, không có nghiệm, có gần không tùy ý được không? | Cực trị của trị tuyệt đối mẫu số |

Bảo đảm tồn tại chưa là một thuật toán tìm kết quả. Định lý cực trị bảo đảm có điểm tối ưu, nhưng không tự cho vị trí của nó. Giá trị trung gian bảo đảm một nghiệm, còn chia đôi bổ sung quy trình và chặn sai số khi có khoảng đổi dấu.

Tính liên tục cũng không đồng nghĩa khả vi. Hàm \(|x|\) liên tục trên \([-1,1]\) nhưng không có đạo hàm tại \(0\). Các định lý bị chặn, cực trị, giá trị trung gian và liên tục đều vẫn áp dụng đầy đủ.

Một số hữu hạn mẫu trên máy tính không đủ tự chứng minh tính liên tục của một hàm tùy ý. Chứng minh thường đến từ công thức, quy tắc phép toán và việc kiểm tra các điểm có nguy cơ như mẫu số bằng không, đầu mút hoặc điểm ghép nhánh.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Có giới hạn thì liên tục | Giới hạn phải bằng giá trị đã xác định tại điểm |
| Trên \([a,b]\), hai đầu mút phải có giới hạn hai phía | Chỉ xét từ phía nằm trong miền |
| Mỗi nhánh liên tục thì hàm ghép liên tục | Phải kiểm tra sự khớp tại điểm ghép |
| Hàm liên tục trên mọi miền đều bị chặn | Cần điều kiện miền thích hợp; ở đây là khoảng đóng, bị chặn |
| Bị chặn là đã đạt lớn nhất và nhỏ nhất | Cận có thể không được đạt nếu thiếu giả thiết |
| Lớn nhất, nhỏ nhất luôn nằm ở hai đầu | Chúng có thể nằm bên trong khoảng |
| Đổi dấu cho một nghiệm duy nhất | Liên tục và đổi dấu chỉ bảo đảm có ít nhất một nghiệm |
| Không đổi dấu thì không có nghiệm | Nghiệm tiếp xúc như của \(x^2\) không cần đổi dấu |
| Liên tục và liên tục đều là cùng thứ tự lượng từ | Liên tục đều dùng một \(\delta\) chung cho mọi điểm |
| Liên tục đều luôn cho một hằng số Lipschitz | \(\sqrt{x}\) trên \([0,1]\) là phản ví dụ |
| Đóng nghĩa là đã compact trên trục số | Còn cần bị chặn |

## 16. Bài tập tự kiểm tra

### Bài 1: Sửa một gián đoạn có thể khử

Cho

\[
f(x)=
\begin{cases}
\dfrac{x^2-4}{x-2},&x\ne2,\\
c,&x=2.
\end{cases}
\]

Tìm \(c\) để hàm liên tục tại \(2\).

**Lời giải:** Với \(x\ne2\), biểu thức bằng \(x+2\), nên giới hạn bằng \(4\). Cần và đủ \(c=4\).

### Bài 2: Áp dụng giá trị trung gian

Chứng minh phương trình \(x^3+x-1=0\) có ít nhất một nghiệm trong \((0,1)\).

**Lời giải:** Hàm đa thức liên tục trên \([0,1]\), có giá trị tại \(0\) bằng \(-1\), tại \(1\) bằng \(1\). Định lý giá trị trung gian cho một nghiệm nằm nghiêm ngặt giữa hai đầu mút.

### Bài 3: Bị chặn nhưng không đạt cực trị

Hàm \(f(x)=x\) trên \((0,1)\) có bị chặn không? Có giá trị nhỏ nhất, lớn nhất không?

**Lời giải:** Hàm bị chặn, cận dưới đúng bằng \(0\), cận trên đúng bằng \(1\). Hai cận không thuộc tập giá trị, nên không có nhỏ nhất hoặc lớn nhất. Miền không đóng, vì vậy không áp dụng định lý cực trị trên \([a,b]\).

### Bài 4: Cực trị có thể nằm ở bên trong

Tìm lớn nhất, nhỏ nhất của \(f(x)=|x-2|\) trên \([0,5]\).

**Lời giải:** Nhỏ nhất bằng \(0\), đạt tại \(x=2\). Lớn nhất bằng \(3\), đạt tại \(x=5\). Hàm liên tục dù có điểm không khả vi tại \(2\).

### Bài 5: Một δ chung

Với \(f(x)=x^2\) trên \([-2,2]\), tìm một \(\delta\) theo \(\varepsilon\) để bảo đảm liên tục đều.

**Lời giải:** Vì \(|x+y|\le4\),

\[
|x^2-y^2|\le4|x-y|.
\]

Chọn \(\delta=\varepsilon/4\) dùng được cho mọi cặp điểm trong khoảng.

### Bài 6: Mẫu số có khoảng cách dương khỏi không

Giả sử \(g\) liên tục trên \([2,7]\) và \(g(x)>0\) tại mọi điểm. Có thể kết luận tồn tại \(m>0\) sao cho \(g(x)\ge m\) trên toàn khoảng không?

**Lời giải:** Có. Hàm đạt giá trị nhỏ nhất trên khoảng. Giá trị ấy phải dương vì được đạt tại một điểm và mọi giá trị đều dương. Đây là kết luận mạnh hơn việc mỗi điểm riêng lẻ có giá trị dương.

### Bài 7: Sai số chia đôi

Một nghiệm được kẹp trong khoảng ban đầu dài \(4\). Sau \(10\) lần thu hẹp bằng chia đôi, nếu lấy trung điểm khoảng cuối thì chặn sai số vị trí là bao nhiêu?

**Lời giải:** Độ dài khoảng cuối bằng \(4/2^{10}\). Khoảng cách từ trung điểm đến một nghiệm trong đó không vượt quá một nửa độ dài:

\[
\frac4{2^{11}}=\frac1{512}.
\]

Kết luận dựa vào việc quá trình duy trì một khoảng thực sự chứa nghiệm.

## 17. Những điểm cần ghi nhớ

Liên tục tại một điểm là yêu cầu kiểm soát đầu ra bằng đầu vào quanh chính điểm đó. Trên \([a,b]\), điều kiện ở hai đầu mút được hiểu một phía theo miền xác định.

Khi hàm liên tục trên một khoảng đóng và bị chặn, ta có bốn bảo đảm chính: nhận mọi giá trị trung gian, bị chặn, đạt lớn nhất và nhỏ nhất, liên tục đều. Tính compact của miền giúp chuyển những điều kiện tại từng điểm thành các kết luận cho toàn khoảng.

Trong lập luận và thuật toán, cần ghi đủ giả thiết, phân biệt tồn tại với duy nhất và với khả năng tính được, đồng thời dùng chặn sai số định lượng khi cần đưa ra bảo đảm về kết quả gần đúng.