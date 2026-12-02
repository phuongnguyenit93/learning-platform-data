# Giới hạn, liên tục và đường tiếp cận

Với hàm một biến, tiến tới một điểm chủ yếu được quan sát từ bên trái và bên phải. Với hàm hai biến, ta có thể tiến tới cùng một điểm theo đường thẳng, đường cong hoặc một dãy điểm có hướng thay đổi liên tục.

Một giới hạn nhiều biến chỉ tồn tại khi đầu ra tiến tới cùng một giá trị theo **mọi cách tiếp cận hợp lệ trong miền xác định**. Kiểm tra vài đường có thể giúp bác bỏ giới hạn, nhưng thường không đủ để chứng minh nó tồn tại.

Bài học xây dựng định nghĩa theo khoảng cách, phân biệt các phép thử đường tiếp cận với chứng minh tổng quát, rồi trình bày tính liên tục và các phương pháp chặn sai số. Đây cũng là cơ sở để phân tích một công thức tính toán có ổn định khi nhiều đầu vào cùng thay đổi hay không.

## 1. Từ một biến sang vectơ đầu vào

Xét hàm thực:

\[
f:D\subseteq\mathbb R^2\longrightarrow\mathbb R.
\]

Một đầu vào là điểm \(\mathbf p=(x,y)\), một đầu ra là số thực \(f(x,y)\). Điểm cần tiếp cận được ký hiệu \(\mathbf a=(a,b)\).

Khoảng cách Euclid là:

\[
\boxed{\|\mathbf p-\mathbf a\|_2
=\sqrt{(x-a)^2+(y-b)^2}.}
\]

Viết \((x,y)\to(a,b)\) nghĩa là khoảng cách này tiến về 0. Điều đó tương đương cả \(x\to a\) và \(y\to b\), nhưng không quy định một quan hệ cố định giữa tốc độ thay đổi của hai tọa độ.

Chẳng hạn các điểm \((t,0)\), \((t,t)\), \((t,t^2)\) đều tiến tới \((0,0)\) khi \(t\to0\). Chúng có thể làm cùng một công thức cho những hành vi khác nhau.

### 1.1. Miền xác định quyết định các cách tiếp cận hợp lệ

Chỉ xét những điểm nằm trong \(D\). Nếu \(f(x,y)=\sqrt{y-x^2}\), miền thực là:

\[
D=\{(x,y):y\ge x^2\}.
\]

Khi tiến tới \((0,0)\), không được dùng các điểm có \(y<x^2\), vì hàm không được xác định ở đó.

Để nói về một giới hạn không tầm thường tại \(\mathbf a\), ta giả sử \(\mathbf a\) là điểm tụ của \(D\): có các điểm của \(D\), khác \(\mathbf a\), ở gần \(\mathbf a\) tùy ý. Điều kiện này tránh tình huống quanh điểm không có đầu vào nào để tiếp cận.

## 2. Định nghĩa ε–δ của giới hạn

Ta viết:

\[
\boxed{\lim_{(x,y)\to(a,b)}f(x,y)=L}
\]

nếu với mọi \(\varepsilon>0\), tồn tại \(\delta>0\) sao cho:

\[
\boxed{(x,y)\in D,\quad
0<\sqrt{(x-a)^2+(y-b)^2}<\delta
\implies |f(x,y)-L|<\varepsilon.}
\]

Các vai trò:

| Đại lượng | Ý nghĩa |
|---|---|
| \(\varepsilon\) | Mức sai số đầu ra muốn bảo đảm |
| \(\delta\) | Mức gần của đầu vào đủ để bảo đảm sai số đó |
| Điều kiện \(0<\|\mathbf p-\mathbf a\|\) | Không dùng chính giá trị tại điểm đang xét |
| Điều kiện \(\mathbf p\in D\) | Chỉ xét đầu vào hợp lệ |

Điểm quan trọng là **một** giá trị \(\delta\) phải kiểm soát tất cả các điểm hợp lệ trong lân cận, bất kể hướng hoặc đường đi.

Không được chọn \(\delta\) sau khi biết một hướng cụ thể rồi coi đó là chứng minh cho toàn bộ giới hạn. Nó có thể phụ thuộc \(\varepsilon\), hàm và điểm xét, nhưng phải làm việc đồng thời cho mọi điểm thỏa điều kiện khoảng cách.

### 2.1. Giới hạn không dùng trực tiếp giá trị tại tâm

Hàm không cần được xác định tại \((a,b)\) để có giới hạn ở đó. Nếu đã có giá trị tại tâm, thay giá trị ấy không thay đổi giới hạn, vì định nghĩa loại chính điểm đang xét.

Giá trị tại điểm chỉ trở nên quyết định khi hỏi hàm có liên tục hay không.

## 3. Kiểm tra bằng các đường tiếp cận

Một đường tiếp cận có thể được mô tả bởi:

\[
\gamma(t)=(x(t),y(t)),
\qquad\gamma(t)\to(a,b)
\quad(t\to0).
\]

Ta chỉ dùng những giá trị \(t\) gần 0 mà \(\gamma(t)\in D\setminus\{(a,b)\}\).

Nếu giới hạn nhiều biến bằng \(L\), thì trên mọi đường hợp lệ:

\[
\lim_{t\to0}f(\gamma(t))=L.
\]

Vì vậy:

\[
\boxed{\text{Hai đường cho hai giới hạn khác nhau}
\implies\text{giới hạn nhiều biến không tồn tại}.}
\]

Một đường mà giá trị hàm dao động không có giới hạn cũng đủ bác bỏ sự tồn tại của một giới hạn hữu hạn chung.

Nhưng chiều suy luận ngược từ một số đường mẫu là sai. Hai trục, hai đường chéo, thậm chí toàn bộ các đường thẳng qua điểm có thể cùng cho một giá trị mà một đường cong khác lại cho giá trị khác.

## 4. Phản ví dụ cơ bản: hai đường đã đủ bác bỏ

Xét:

\[
f(x,y)=\frac{xy}{x^2+y^2},
\qquad(x,y)\ne(0,0).
\]

Theo đường \(y=0\):

\[
f(x,0)=0,
\]

nên giới hạn theo đường này bằng 0.

Theo đường \(y=x\), với \(x\ne0\):

\[
f(x,x)=\frac{x^2}{2x^2}=\frac12.
\]

Hai đường cùng tiến tới gốc nhưng cho hai giá trị khác nhau. Do đó:

\[
\boxed{\lim_{(x,y)\to(0,0)}\frac{xy}{x^2+y^2}
\text{ không tồn tại}.}
\]

Hàm này vẫn bị chặn:

\[
\left|\frac{xy}{x^2+y^2}\right|\le\frac12,
\]

do \(2|xy|\le x^2+y^2\). Bị chặn gần điểm là chưa đủ để có giới hạn.

Nếu định nghĩa thêm \(f(0,0)=0\), hàm vẫn không liên tục tại gốc. Một giá trị tại tâm không sửa được sự phụ thuộc đường đi trong các điểm xung quanh.

## 5. Mọi đường thẳng cùng kết quả vẫn chưa đủ

Xét:

\[
g(x,y)=\frac{x^2y}{x^4+y^2},
\qquad(x,y)\ne(0,0).
\]

### 5.1. Các đường thẳng qua gốc

Trên \(y=mx\), với \(m\ne0\):

\[
g(x,mx)=\frac{mx^3}{x^4+m^2x^2}
=\frac{mx}{x^2+m^2}\to0.
\]

Với \(m=0\), giá trị bằng 0. Trên đường thẳng đứng \(x=0\), giá trị cũng bằng 0.

Như vậy mọi đường thẳng qua gốc đều cho giới hạn 0.

### 5.2. Một parabol cho kết quả khác

Theo đường \(y=x^2\):

\[
g(x,x^2)=\frac{x^4}{x^4+x^4}=\frac12,
\qquad x\ne0.
\]

Giới hạn chung vì vậy không tồn tại.

Tổng quát hơn, theo \(y=kx^2\):

\[
g(x,kx^2)=\frac{k}{1+k^2}.
\]

Các giá trị có thể phụ thuộc \(k\), dù mọi đường thẳng đều cho 0.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 450 300" role="img" aria-labelledby="paths-title paths-desc">
  <title id="paths-title">Hai cách tiếp cận gốc theo đường thẳng và parabol</title>
  <desc id="paths-desc">Đường thẳng y bằng x và đường cong y bằng x bình phương đều đi tới gốc. Với hàm x bình phương nhân y chia x mũ bốn cộng y bình phương, đường thẳng cho giới hạn không, parabol cho một phần hai.</desc>
  <rect width="450" height="300" fill="#ffffff"/>
  <g stroke="#334155" stroke-width="1.5" fill="none">
    <path d="M65 230H325M100 270V25M320 226L325 230L320 234M96 30L100 25L104 30"/>
  </g>
  <path d="M100 230L245 85" fill="none" stroke="#2563eb" stroke-width="2.5"/>
  <path d="M100 230Q148 230 196 76.4" fill="none" stroke="#dc2626" stroke-width="2.5"/>
  <circle cx="100" cy="230" r="4" fill="#ffffff" stroke="#334155" stroke-width="1.5"/>
  <g font-family="sans-serif" font-size="13" fill="#334155">
    <text x="82" y="250">(0,0)</text><text x="335" y="234">x</text><text x="110" y="29">y</text>
    <text x="252" y="85" fill="#2563eb">y = x: giới hạn 0</text>
    <text x="205" y="53" fill="#dc2626">y = x²: giới hạn 1/2</text>
    <text x="125" y="285">Cùng điểm đích, khác giới hạn đầu ra</text>
  </g>
</svg>

Ví dụ này chỉ ra giới hạn của một phương pháp thử: kiểm tra thêm nhiều đường đơn giản có thể tăng hiểu biết, nhưng không thay thế một chặn đúng cho mọi đầu vào gần điểm.

### 5.3. Cách chọn một đường phản ví dụ

Trong mẫu \(x^4+y^2\), hai hạng có cùng độ lớn khi \(y\) ở cỡ \(x^2\). Đường \(y=kx^2\) làm chúng cân bằng và bộc lộ hành vi bị che khuất trên các đường thẳng.

Đây là một chiến lược tìm ứng viên: so bậc các hạng rồi chọn một quan hệ làm các phần quan trọng cùng bậc. Sau khi tìm được đường, vẫn cần thế vào và tính giới hạn chính xác.

## 6. Chứng minh giới hạn bằng chặn theo khoảng cách

Để chứng minh tồn tại, một cách hiệu quả là chặn sai số bằng một hàm chỉ phụ thuộc khoảng cách \(r\) tới điểm, rồi cho \(r\to0\).

Xét:

\[
h(x,y)=\frac{x^2y}{x^2+y^2},
\qquad(x,y)\ne(0,0).
\]

Đặt:

\[
r=\sqrt{x^2+y^2}>0.
\]

Vì \(|x|\le r\), \(|y|\le r\), ta có:

\[
|h(x,y)|
=\frac{|x|^2|y|}{r^2}
\le\frac{r^3}{r^2}=r.
\]

Do đó:

\[
\boxed{\lim_{(x,y)\to(0,0)}h(x,y)=0.}
\]

Để viết đúng theo định nghĩa, với \(\varepsilon>0\), chọn \(\delta=\varepsilon\). Mọi điểm có \(0<r<\delta\) đều thỏa \(|h(x,y)|\le r<\varepsilon\).

Không có hướng nào xuất hiện trong giá trị \(\delta\), nên chặn này kiểm soát mọi cách tiếp cận cùng lúc.

### 6.1. Một mẫu tổng quát

Nếu gần \(\mathbf a\) có:

\[
|f(\mathbf p)-L|\le C\|\mathbf p-\mathbf a\|^\alpha,
\qquad C>0,\quad\alpha>0,
\]

thì giới hạn bằng \(L\). Có thể chọn \(\delta\) đủ nhỏ để:

\[
C\delta^\alpha\le\varepsilon,
\]

đồng thời bảo đảm chặn đang dùng có hiệu lực.

Không phải mọi giới hạn đều có sẵn một chặn lũy thừa đơn giản, nhưng đây là một dạng rất hữu ích khi xét biểu thức đại số.

## 7. Tọa độ cực: tách khoảng cách và hướng

Ở gần gốc, viết:

\[
x=r\cos\theta,
\qquad y=r\sin\theta,
\qquad r>0.
\]

Tiến tới gốc tương ứng \(r\to0\). Góc \(\theta\) có thể thay đổi cùng \(r\), không bắt buộc cố định.

Với hàm \(h\) ở phần trước:

\[
h(r\cos\theta,r\sin\theta)
=r\cos^2\theta\sin\theta.
\]

Vì \(|\cos^2\theta\sin\theta|\le1\) với mọi góc, ta có chặn thống nhất \(|h|\le r\), nên giới hạn bằng 0.

Một dạng tổng quát:

\[
|f(r\cos\theta,r\sin\theta)-L|\le\omega(r),
\qquad\omega(r)\to0,
\]

cho mọi góc hợp lệ, là đủ chứng minh giới hạn.

### 7.1. Góc cố định chỉ kiểm tra các tia

Cho \(r\to0\) với từng \(\theta\) cố định chỉ khảo sát các tia thẳng qua gốc. Phản ví dụ ở phần 5 đã cho thấy mọi tia có thể cùng giới hạn 0 mà giới hạn chung vẫn không tồn tại.

Điều cần có là kiểm soát đồng thời khi \(\theta=\theta(r)\) cũng thay đổi. Một hệ số phụ thuộc góc có thể tăng không bị chặn khi góc tiến tới một vị trí đặc biệt, làm mất hiệu quả của thừa số \(r\).

Không được bỏ toàn bộ sự phụ thuộc góc chỉ vì nhìn thấy một thừa số \(r\) trong tử số; cần kiểm tra cả mẫu và có một chặn thống nhất.

## 8. Tiêu chuẩn dãy: một cách phát biểu tương đương

Giới hạn \(f(\mathbf p)\to L\) khi \(\mathbf p\to\mathbf a\) tương đương với điều kiện:

> Với mọi dãy \(\mathbf p_k\in D\setminus\{\mathbf a\}\) thỏa \(\mathbf p_k\to\mathbf a\), ta có \(f(\mathbf p_k)\to L\).

Nếu định nghĩa ε–δ đúng, mọi dãy đủ gần \(\mathbf a\) cuối cùng đều nằm trong lân cận \(\delta\), nên đầu ra có sai số nhỏ.

Ngược lại, nếu giới hạn không bằng \(L\), tồn tại \(\varepsilon_0>0\) sao cho với mọi \(\delta>0\), vẫn có một điểm \(\mathbf p\) thỏa:

\[
0<\|\mathbf p-\mathbf a\|<\delta,
\qquad|f(\mathbf p)-L|\ge\varepsilon_0.
\]

Chọn lần lượt \(\delta=1/k\), ta tạo được dãy \(\mathbf p_k\to\mathbf a\) nhưng đầu ra không tiến tới \(L\). Đây là lý do tiêu chuẩn dãy đủ mạnh để mô tả toàn bộ giới hạn.

### Ví dụ hai dãy

Với \(f(x,y)=xy/(x^2+y^2)\), chọn:

\[
\mathbf p_k=(1/k,0),
\qquad\mathbf q_k=(1/k,1/k).
\]

Cả hai dãy tiến tới gốc, nhưng:

\[
f(\mathbf p_k)=0,
\qquad f(\mathbf q_k)=\frac12.
\]

Do đó không có giới hạn chung. Một dãy điểm phản ví dụ không cần được mô tả bằng một đường cong đặc biệt đẹp.

## 9. Giới hạn lặp không thay thế giới hạn đồng thời

Hai phép lấy giới hạn lặp là:

\[
\lim_{x\to0}\left(\lim_{y\to0}f(x,y)\right),
\]

\[
\lim_{y\to0}\left(\lim_{x\to0}f(x,y)\right).
\]

Chúng giữ một biến cố định khi cho biến kia tiến trước, rồi mới thay đổi biến còn lại. Giới hạn đồng thời cho phép cả hai thay đổi theo mọi quan hệ.

Vẫn với:

\[
f(x,y)=\frac{xy}{x^2+y^2},
\]

hai giới hạn lặp đều bằng 0. Thật vậy, với \(x\ne0\) cố định, cho \(y\to0\) được 0; chiều ngược lại tương tự.

Nhưng giới hạn đồng thời không tồn tại vì đường \(y=x\) cho \(1/2\).

Vì vậy ngay cả việc hai thứ tự giới hạn lặp cùng tồn tại và bằng nhau cũng chưa đủ chứng minh giới hạn nhiều biến. Khi dùng một định lý cho phép đổi thứ tự giới hạn, phải kiểm tra các giả thiết bổ sung của định lý đó.

## 10. Tính liên tục tại một điểm

Tại một điểm tụ \(\mathbf a\in D\), hàm liên tục nếu:

\[
\boxed{\lim_{\mathbf p\to\mathbf a}f(\mathbf p)=f(\mathbf a).}
\]

Ba yêu cầu thực chất là:

1. Hàm có giá trị tại \(\mathbf a\).
2. Giới hạn theo miền tồn tại.
3. Giới hạn bằng giá trị được định nghĩa tại điểm.

Định nghĩa trực tiếp bằng ε–δ của liên tục là: với mỗi \(\varepsilon>0\), có \(\delta>0\) sao cho mọi \(\mathbf p\in D\) thỏa \(\|\mathbf p-\mathbf a\|<\delta\) đều có \(|f(\mathbf p)-f(\mathbf a)|<\varepsilon\).

Định nghĩa trực tiếp này cũng áp dụng tại điểm cô lập của miền, nơi tính liên tục tự động đúng. Khi dùng đặc trưng bằng giới hạn ở trên, ta đang xét điểm tụ để giới hạn có ý nghĩa tiếp cận và tính duy nhất thông thường.

### 10.1. Một gián đoạn có thể sửa bằng giá trị tại tâm

Đặt:

\[
F(x,y)=
\begin{cases}
\dfrac{x^2y}{x^2+y^2},&(x,y)\ne(0,0),\\
k,&(x,y)=(0,0).
\end{cases}
\]

Phần trước chứng minh giới hạn tại gốc bằng 0. Vì vậy:

\[
\boxed{F\text{ liên tục tại gốc}\iff k=0.}
\]

Nếu \(k\ne0\), đổi đúng giá trị tại gốc thành 0 tạo được một mở rộng liên tục.

### 10.2. Một gián đoạn không thể sửa bằng một giá trị

Với biểu thức \(xy/(x^2+y^2)\), giới hạn tại gốc không tồn tại. Không có lựa chọn \(k\) nào cho giá trị tại gốc có thể làm hàm liên tục ở đó.

Cần phân biệt “giới hạn tồn tại nhưng giá trị tại điểm chưa đúng” với “các điểm xung quanh không có giới hạn chung”.

## 11. Các quy tắc liên tục và miền tương đối

Các đa thức nhiều biến liên tục trên toàn không gian. Tổng, tích và hàm hợp của các hàm liên tục vẫn liên tục ở những điểm mà chúng được xác định. Thương của hai hàm liên tục liên tục tại điểm mà mẫu khác 0.

Ví dụ:

\[
f(x,y)=\frac{x^2+y}{1+x^2+y^2}
\]

liên tục trên \(\mathbb R^2\), vì mẫu luôn dương. Có thể tính giới hạn tại một điểm bằng cách thay trực tiếp tọa độ.

Nếu mẫu tiến về 0, quy tắc thương không cho kết luận trực tiếp. Cần phân tích thêm; kết quả có thể là giới hạn hữu hạn, phân kỳ hoặc phụ thuộc đường đi.

### 11.1. Liên tục tại biên miền

Hàm:

\[
f(x,y)=\sqrt{y-x^2},
\qquad D=\{y\ge x^2\},
\]

liên tục trên \(D\), kể cả tại các điểm của đường biên \(y=x^2\). Đây là tính liên tục theo miền tương đối: chỉ xét các đầu vào trong \(D\).

Không đòi hỏi hàm phải có giá trị ở phía dưới parabol để được gọi là liên tục trên miền đã cho.

### 11.2. Hạn chế miền có thể đổi kết luận giới hạn

Biểu thức:

\[
g(x,y)=\frac{x^2y}{x^4+y^2}
\]

không có giới hạn tại gốc trên miền phẳng bị bỏ gốc. Nhưng nếu miền được quy định chỉ gồm các điểm \((x,x^2)\), \(x\ne0\), thì giá trị luôn bằng \(1/2\), nên giới hạn theo miền đó bằng \(1/2\).

Không có mâu thuẫn: các tập đầu vào và các cách tiếp cận được phép đã khác nhau. Vì vậy miền là một phần của đề bài giới hạn, không phải chi tiết có thể bỏ qua.

## 12. Một số phương pháp chứng minh thường dùng

### 12.1. Thay trực tiếp khi biết liên tục

Đầu tiên kiểm tra các quy tắc liên tục. Với biểu thức liên tục tại điểm, không cần tìm nhiều đường hay biến đổi sang tọa độ cực.

### 12.2. Chặn bằng chuẩn

Ở gốc, đặt \(r=\sqrt{x^2+y^2}\), rồi dùng:

\[
|x|\le r,\qquad|y|\le r,
\qquad x^2+y^2=r^2.
\]

Chẳng hạn:

\[
\left|\frac{x^3+y^3}{x^2+y^2}\right|
\le\frac{|x|^3+|y|^3}{r^2}
\le\frac{r(x^2+y^2)}{r^2}=r.
\]

Suy ra giới hạn bằng 0. Chặn này cho phép cả \(x,y\) thay đổi tùy ý.

### 12.3. Dùng định lý kẹp

Nếu gần điểm có \(|f-L|\le g\), với \(g\ge0\) và \(g\to0\), thì \(f\to L\). Hàm chặn phải có giới hạn đã được chứng minh theo toàn bộ miền liên quan.

### 12.4. Quy về một biến theo khoảng cách

Nếu biểu thức chỉ phụ thuộc \(r\), có thể dùng giới hạn một biến. Ví dụ:

\[
f(x,y)=\frac{\sin\sqrt{x^2+y^2}}{\sqrt{x^2+y^2}}
=\frac{\sin r}{r}
\]

với \(r>0\). Khi \((x,y)\to(0,0)\), \(r\to0^+\), nên giới hạn bằng 1.

Khác với việc cố định một góc, biểu thức này thật sự không còn phụ thuộc hướng.

### 12.5. Dịch điểm xét về gốc

Tại \((a,b)\), đặt \(u=x-a\), \(v=y-b\). Khi đó \((u,v)\to(0,0)\), và khoảng cách là \(\sqrt{u^2+v^2}\). Phép đổi tọa độ này giúp dùng lại các chặn quen thuộc mà không làm thay đổi bản chất bài toán.

## 13. Mở rộng sang nhiều chiều

Với \(f:D\subseteq\mathbb R^n\to\mathbb R\), định nghĩa giới hạn vẫn dùng:

\[
0<\|\mathbf x-\mathbf a\|<\delta
\implies |f(\mathbf x)-L|<\varepsilon.
\]

Số đường và cách tiếp cận còn đa dạng hơn, nhưng các chiến lược không đổi: dùng miền, phản ví dụ theo đường hoặc dãy để bác bỏ; dùng chặn theo chuẩn và các định lý để chứng minh tồn tại.

Trong không gian hữu hạn chiều, các chuẩn thông dụng là tương đương nên cho cùng khái niệm giới hạn, dù giá trị cụ thể của \(\delta\) trong một chặn có thể thay đổi. Ví dụ trong \(\mathbb R^2\):

\[
\max(|u|,|v|)
\le\sqrt{u^2+v^2}
\le\sqrt2\max(|u|,|v|).
\]

Với hàm đầu ra vectơ \(F=(f_1,\ldots,f_m)\), giới hạn \(F\to\mathbf L\) tương đương từng thành phần \(f_i\to L_i\). Có thể kết hợp các chặn thành phần bằng chuẩn đầu ra.

## 14. Liên hệ với tính ổn định của công thức

Một công thức có giới hạn chung tại điểm kỳ dị có thể cho phép mở rộng liên tục bằng cách gán giá trị thích hợp. Nếu không có giới hạn chung, một nhánh chương trình chỉ gán một giá trị đặc biệt tại điểm đó không làm đầu ra quanh điểm trở nên độc lập với cách tiếp cận.

Ví dụ với \(f(x,y)=xy/(x^2+y^2)\), nếu cả hai đầu vào cùng nhỏ, đầu ra vẫn có thể gần 0 hoặc \(1/2\) tùy quan hệ giữa chúng. Chỉ kiểm tra từng đầu vào tiến về 0 trong khi giữ đầu vào kia theo một kịch bản cố định sẽ bỏ sót hành vi này.

### 14.1. Thêm một số dương vào mẫu là đổi mô hình

Xét công thức mới:

\[
f_\eta(x,y)=\frac{xy}{x^2+y^2+\eta},
\qquad\eta>0\text{ cố định}.
\]

Hàm mới liên tục trên toàn \(\mathbb R^2\), và:

\[
|f_\eta(x,y)|
\le\frac{x^2+y^2}{2\eta}\to0
\]

khi đầu vào tiến tới gốc. Nhưng đây là một hàm khác, không phải bằng chứng hàm ban đầu có giới hạn 0.

Hơn nữa, trên đường \((x,y)=(t,t)\):

\[
f_\eta(t,t)=\frac{t^2}{2t^2+\eta}.
\]

Cho \(t\to0\) trước với \(\eta\) cố định được 0, rồi cho \(\eta\to0^+\) vẫn là 0. Đổi thứ tự, cho \(\eta\to0^+\) trước với \(t\ne0\), được \(1/2\), rồi cho \(t\to0\) vẫn là \(1/2\).

Việc đổi thứ tự giới hạn có thể thay đổi kết quả. Một tham số điều chỉnh cần được xem là một phần của mô hình và phân tích riêng.

### 14.2. Kiểm tra số không thay thế kiểm soát mọi hướng

Lưới mẫu, đồ thị bề mặt và các đường thử có thể phát hiện phản ví dụ. Nếu chưa tìm thấy phản ví dụ, không được suy ra giới hạn tồn tại chỉ từ số lượng điểm đã thử.

Một chặn dạng \(|f-L|\le C\|\mathbf x-\mathbf a\|^\alpha\) còn có giá trị tính toán: nó chuyển trực tiếp mức nhiễu đầu vào thành bảo đảm sai số đầu ra trong lân cận phù hợp.

## 15. Quy trình xử lý một bài giới hạn nhiều biến

1. Xác định miền, điểm xét và những hướng tiếp cận được phép.
2. Kiểm tra liệu tính liên tục của các hàm thành phần đã cho phép thay trực tiếp hay chưa.
3. Nếu biểu thức có dạng chưa xác định, thử những đường đơn giản để tìm khả năng phụ thuộc đường đi.
4. Khi cần phản ví dụ tinh hơn, so bậc các hạng và thử đường cong làm các phần trong mẫu cân bằng.
5. Nếu nghi ngờ một giới hạn \(L\), tìm chặn \(|f-L|\) theo khoảng cách hoặc dùng một định lý phù hợp.
6. Trong tọa độ cực, bảo đảm chặn đúng đồng thời cho mọi góc hợp lệ.
7. Với bài liên tục, so giới hạn với giá trị tại điểm.
8. Viết kết luận đúng phạm vi: giới hạn theo miền nào, có tồn tại hay không, hoặc giá trị nào cần gán để mở rộng liên tục.

Một phép thử đường có thể kết thúc bài rất nhanh khi tìm được hai kết quả khác nhau. Khi các đường đều cùng kết quả, cần chuyển sang một phương pháp chứng minh bao quát thay vì coi thêm đường thử là một sự bảo đảm.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Chỉ cần kiểm tra trục x và trục y | Các đường khác có thể cho giá trị khác. |
| Mọi đường thẳng cùng giới hạn thì giới hạn tồn tại | Một đường cong có thể là phản ví dụ. |
| Hai giới hạn lặp bằng nhau là đủ | Giới hạn đồng thời còn cho phép mọi quan hệ giữa các biến. |
| Hàm bị chặn gần điểm thì có giới hạn | Bị chặn không bảo đảm tiến tới một giá trị duy nhất. |
| Trong tọa độ cực chỉ cần cho từng góc cố định | Cần kiểm soát cả góc thay đổi cùng bán kính. |
| Nhìn thấy r trong tử là đủ cho giới hạn 0 | Mẫu và hệ số theo góc có thể phá chặn thống nhất. |
| Không có giá trị tại điểm thì không thể có giới hạn | Giới hạn xét các điểm gần nhưng khác điểm đó. |
| Gán giá trị 0 tại gốc luôn làm hàm liên tục | Chỉ làm được nếu giới hạn chung tại gốc đúng bằng 0. |
| Đường nằm ngoài miền cũng dùng được để bác bỏ | Chỉ các cách tiếp cận trong miền mới hợp lệ. |
| Liên tục tại biên cần có giá trị ở cả hai phía của biên | Tính liên tục được xét theo miền đã cho. |
| Một tham số dương nhỏ trong mẫu không đổi bài toán | Nó tạo một hàm khác và có thể làm thay đổi các giới hạn. |
| Kiểm tra nhiều điểm số đủ thay cho định nghĩa | Cần một lập luận bao quát hoặc một phản ví dụ chính xác. |

## 17. Bài tập tự kiểm tra

### Bài 1: Chặn theo chuẩn

Tính giới hạn của \(x^2y/(x^2+y^2)\) tại gốc.

**Đối chiếu:** Đặt \(r=\sqrt{x^2+y^2}\), chặn trị tuyệt đối bởi \(r\). Giới hạn bằng 0; có thể chọn \(\delta=\varepsilon\).

### Bài 2: Hai đường phản ví dụ

Chứng minh \(xy/(x^2+y^2)\) không có giới hạn tại gốc.

**Đối chiếu:** Đường \(y=0\) cho 0, đường \(y=x\) cho \(1/2\).

### Bài 3: Mọi đường thẳng chưa đủ

Với \(g=x^2y/(x^4+y^2)\), tính giới hạn theo \(y=0\) và \(y=2x^2\).

**Đối chiếu:** Đường đầu cho 0, đường sau cho \(2/(1+4)=2/5\). Vì vậy không có giới hạn chung.

### Bài 4: Mở rộng liên tục

Đặt \(h(x,y)=(x^3+y^3)/(x^2+y^2)\) ngoài gốc và \(h(0,0)=k\). Chọn \(k\) để hàm liên tục tại gốc.

**Đối chiếu:** Có \(|h(x,y)|\le\sqrt{x^2+y^2}\), nên giới hạn bằng 0. Cần và đủ \(k=0\).

### Bài 5: Biểu thức chỉ phụ thuộc khoảng cách

Tính giới hạn của \(\sin\sqrt{x^2+y^2}/\sqrt{x^2+y^2}\) tại gốc, với điểm gốc bị loại khỏi công thức.

**Đối chiếu:** Đặt \(r=\sqrt{x^2+y^2}\to0^+\), áp dụng \(\sin r/r\to1\). Giới hạn bằng 1.

### Bài 6: Miền hợp lệ

Với \(f(x,y)=\sqrt{y-x^2}\), có thể dùng đường \(y=-x^2\), \(x\ne0\), để kiểm tra giới hạn tại gốc không?

**Đối chiếu:** Không, vì \(y-x^2=-2x^2<0\), nằm ngoài miền thực. Theo miền hợp lệ \(y\ge x^2\), hàm liên tục và tiến tới 0 tại gốc.

### Bài 7: Giới hạn lặp

Hai giới hạn lặp của \(xy/(x^2+y^2)\) tại gốc đều bằng 0. Điều đó có mâu thuẫn với Bài 2 không?

**Đối chiếu:** Không. Giới hạn lặp và giới hạn đồng thời là các phép xét khác nhau; hai giới hạn lặp bằng nhau chưa kiểm soát mọi đường tiếp cận.

### Bài 8: Một tham số cố định

Với \(\eta>0\), tính giới hạn của \(xy/(x^2+y^2+\eta)\) khi \((x,y)\to(0,0)\).

**Đối chiếu:** Hàm có mẫu luôn dương và liên tục tại gốc, nên giới hạn bằng 0. Hoặc dùng chặn \(|xy|/\eta\le(x^2+y^2)/(2\eta)\). Kết luận này giữ \(\eta\) cố định.

## 18. Những điều cần nắm vững

Giới hạn nhiều biến đòi hỏi đầu ra gần cùng một số khi đầu vào đủ gần điểm xét theo mọi cách hợp lệ trong miền. Định nghĩa ε–δ dùng một mức khoảng cách chung, không được phụ thuộc vào đường tiếp cận đã chọn.

Hai đường cho hai giới hạn khác nhau đủ bác bỏ giới hạn. Ngược lại, nhiều đường mẫu, mọi đường thẳng hoặc hai giới hạn lặp cùng kết quả vẫn chưa đủ chứng minh tồn tại. Các chặn theo chuẩn, định lý kẹp và sự kiểm soát thống nhất theo góc giúp bao quát toàn bộ lân cận.

Tính liên tục còn yêu cầu giới hạn bằng giá trị của hàm tại điểm. Miền tương đối, điểm bị loại và tham số điều chỉnh phải được giữ rõ; chúng quyết định những đầu vào nào được xét và liệu một công thức có thể được mở rộng liên tục hay không.