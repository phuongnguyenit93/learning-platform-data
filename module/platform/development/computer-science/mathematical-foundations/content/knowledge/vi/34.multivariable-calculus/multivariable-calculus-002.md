# Giới hạn, liên tục và đường tiếp cận

Trong giải tích một biến, khi \(x\) tiến đến \(a\), ta có thể tiếp cận \(a\) từ bên trái hoặc bên phải. Với hàm nhiều biến, một điểm có thể được tiếp cận theo vô số hướng, đường cong và cách di chuyển khác nhau. Vì vậy, để xác định giới hạn tại một điểm, ta phải kiểm tra hành vi của hàm khi biến đầu vào tiến đến điểm đó từ mọi hướng có thể.

Khái niệm **giới hạn nhiều biến** mô tả giá trị mà hàm tiến gần khi đầu vào tiến đến một điểm, không phụ thuộc đường tiếp cận. **Tính liên tục** yêu cầu giới hạn này tồn tại và bằng giá trị của hàm tại điểm đang xét. Đây là nền tảng để nghiên cứu đạo hàm riêng, gradient, tối ưu hóa và các mô hình có nhiều đầu vào.

Bài học trình bày lân cận và giới hạn trong không gian nhiều chiều; định nghĩa epsilon-delta và tiêu chuẩn dãy; cách dùng đường tiếp cận để bác bỏ giới hạn; các kỹ thuật tọa độ cực và định lý kẹp để chứng minh giới hạn; các quy tắc tính giới hạn; rồi xác định tính liên tục, phân loại gián đoạn và áp dụng vào mô hình tính toán.

## 1. Hàm nhiều biến và điểm đang xét

Một hàm hai biến thực thường có dạng:

\[
f:D\subseteq\mathbb{R}^2\to\mathbb{R},\qquad
(x,y)\mapsto f(x,y)
\]

Hàm nhận một cặp đầu vào \((x,y)\) và trả về một giá trị thực. Tổng quát hơn:

\[
f:D\subseteq\mathbb{R}^n\to\mathbb{R}^m
\]

Trong bài học này, phần lớn ví dụ dùng hàm hai biến vô hướng \(f:\mathbb{R}^2\to\mathbb{R}\), nhưng các định nghĩa mở rộng được cho không gian nhiều chiều.

Một điểm \(a=(a_1,a_2)\) có thể được tiếp cận theo nhiều cách. Ví dụ, khi \((x,y)\to(0,0)\), ta có thể:

- đi dọc trục \(x\), tức \(y=0\);
- đi dọc trục \(y\), tức \(x=0\);
- đi theo đường thẳng \(y=mx\);
- đi theo parabol \(y=x^2\);
- đi theo một đường cong phức tạp hơn.

Giới hạn tồn tại chỉ khi hàm tiến đến cùng một giá trị trên mọi cách tiếp cận hợp lệ.

## 2. Khoảng cách và lân cận trong \(\mathbb{R}^2\)

Khoảng cách Euclid giữa hai điểm \((x,y)\) và \((a,b)\) là:

\[
\boxed{
d((x,y),(a,b))
=\sqrt{(x-a)^2+(y-b)^2}
}
\]

Ký hiệu chuẩn Euclid của vector sai khác:

\[
\|(x,y)-(a,b)\|
=\sqrt{(x-a)^2+(y-b)^2}
\]

Một **lân cận mở bán kính \(\delta\)** quanh điểm \((a,b)\) là tập các điểm thỏa:

\[
\sqrt{(x-a)^2+(y-b)^2}<\delta
\]

với \(\delta>0\). Hình học của tập này là một hình tròn mở tâm \((a,b)\), bán kính \(\delta\).

Trong \(\mathbb{R}^n\), ta dùng chuẩn Euclid:

\[
\|x-a\|_2=
\sqrt{\sum_{i=1}^{n}(x_i-a_i)^2}
\]

Lân cận bán kính \(\delta\) là quả cầu mở:

\[
B_\delta(a)=\{x\in\mathbb{R}^n:\|x-a\|_2<\delta\}
\]

Để xét giới hạn tại \(a\), ta bỏ chính điểm \(a\) khỏi lân cận. Tập còn lại được gọi là **lân cận thủng**:

\[
B_\delta(a)\setminus\{a\}
\]

Điều này quan trọng vì giới hạn mô tả hành vi khi tiến gần đến điểm, không bắt buộc phụ thuộc vào giá trị hàm ngay tại điểm đó.

## 3. Định nghĩa giới hạn nhiều biến

Cho \(f:D\subseteq\mathbb{R}^n\to\mathbb{R}\), và \(a\) là điểm tụ của miền \(D\). Ta nói:

\[
\lim_{x\to a}f(x)=L
\]

nếu với mọi \(\varepsilon>0\), tồn tại \(\delta>0\) sao cho mọi \(x\in D\) thỏa:

\[
0<\|x-a\|<\delta
\]

đều có:

\[
|f(x)-L|<\varepsilon
\]

Viết đầy đủ:

\[
\boxed{
\forall\varepsilon>0,\ \exists\delta>0:
0<\|x-a\|<\delta
\Rightarrow |f(x)-L|<\varepsilon
}
\]

Với hàm hai biến tại \((a,b)\):

\[
\lim_{(x,y)\to(a,b)}f(x,y)=L
\]

nghĩa là:

\[
\forall\varepsilon>0,\ \exists\delta>0:
\]

\[
0<\sqrt{(x-a)^2+(y-b)^2}<\delta
\]

kéo theo:

\[
|f(x,y)-L|<\varepsilon
\]

### Ý nghĩa của hai lượng \(\varepsilon\) và \(\delta\)

- \(\varepsilon\) quy định mức sai khác tối đa cho đầu ra.
- \(\delta\) quy định bán kính vùng đầu vào đủ gần điểm đang xét.
- Với mỗi độ chính xác đầu ra \(\varepsilon\), ta phải tìm được một bán kính \(\delta\) phù hợp.
- \(\delta\) có thể phụ thuộc vào \(\varepsilon\), nhưng không được phụ thuộc vào đường tiếp cận cụ thể.

Điểm cuối cùng là khác biệt quan trọng giữa giới hạn một biến và nhiều biến: một bán kính \(\delta\) phải kiểm soát mọi hướng cùng lúc.

## 4. Giới hạn không phụ thuộc giá trị tại điểm

Xét hàm:

\[
f(x,y)=
\begin{cases}
x+y,&(x,y)\ne(0,0)\\
7,&(x,y)=(0,0)
\end{cases}
\]

Khi \((x,y)\to(0,0)\) với \((x,y)\ne(0,0)\), ta có:

\[
x+y\to0
\]

nên giới hạn bằng 0. Giá trị \(f(0,0)=7\) không làm thay đổi giới hạn.

Ví dụ này minh họa rằng giới hạn tại một điểm và giá trị của hàm tại điểm đó là hai thông tin khác nhau. Để hàm liên tục, chúng mới cần bằng nhau.

## 5. Tính duy nhất của giới hạn

Nếu giới hạn của một hàm tại một điểm tồn tại, thì giới hạn đó là duy nhất.

Giả sử:

\[
\lim_{x\to a}f(x)=L_1,\qquad
\lim_{x\to a}f(x)=L_2
\]

Nếu \(L_1\ne L_2\), chọn:

\[
\varepsilon=\frac{|L_1-L_2|}{3}>0
\]

Theo định nghĩa giới hạn, khi \(x\) đủ gần \(a\) nhưng khác \(a\), ta đồng thời có:

\[
|f(x)-L_1|<\varepsilon
\]

và:

\[
|f(x)-L_2|<\varepsilon
\]

Theo bất đẳng thức tam giác:

\[
|L_1-L_2|
\le|L_1-f(x)|+|f(x)-L_2|
<2\varepsilon
\]

Nhưng \(2\varepsilon=2|L_1-L_2|/3<|L_1-L_2|\), mâu thuẫn. Do đó \(L_1=L_2\).

## 6. Tiêu chuẩn dãy (Heine)

Một cách kiểm tra giới hạn nhiều biến là dùng các dãy điểm tiến đến điểm đang xét.

**Tiêu chuẩn dãy.** Ta có:

\[
\lim_{x\to a}f(x)=L
\]

khi và chỉ khi với mọi dãy \(x_k\in D\setminus\{a\}\) thỏa \(x_k\to a\), ta đều có:

\[
\boxed{f(x_k)\to L}
\]

Nghĩa là bất kể chọn dãy nào tiến đến \(a\), giá trị hàm trên dãy đó phải tiến đến cùng \(L\).

### Dùng tiêu chuẩn dãy để bác bỏ giới hạn

Nếu tìm được hai dãy cùng tiến đến \(a\) nhưng giá trị hàm tiến đến hai giới hạn khác nhau, giới hạn nhiều biến không tồn tại.

Cách này thường dễ hơn việc phủ định trực tiếp định nghĩa epsilon-delta.

Ví dụ, xét:

\[
f(x,y)=\frac{xy}{x^2+y^2}
\]

với \((x,y)\ne(0,0)\).

Chọn dãy thứ nhất:

\[
(x_k,y_k)=\left(\frac1k,0\right)
\]

Ta có:

\[
f(x_k,y_k)=0
\]

nên giới hạn theo dãy này là 0.

Chọn dãy thứ hai:

\[
(u_k,v_k)=\left(\frac1k,\frac1k\right)
\]

Ta có:

\[
f(u_k,v_k)
=\frac{1/k^2}{1/k^2+1/k^2}
=\frac12
\]

Hai dãy đều tiến đến \((0,0)\), nhưng giá trị hàm tiến đến hai số khác nhau. Vì vậy:

\[
\boxed{
\lim_{(x,y)\to(0,0)}
\frac{xy}{x^2+y^2}
\text{ không tồn tại}
}
\]

## 7. Kiểm tra theo đường tiếp cận

Trong thực hành, ta thường thay một quan hệ giữa \(x\) và \(y\) để thu biểu thức một biến.

### Đường thẳng qua gốc

Đặt:

\[
y=mx
\]

với \(m\) là hằng số. Với hàm ở ví dụ trước:

\[
f(x,mx)
=\frac{mx^2}{x^2+m^2x^2}
=\frac{m}{1+m^2}
\]

Giá trị phụ thuộc vào \(m\). Chẳng hạn:

- \(m=0\) cho giá trị 0.
- \(m=1\) cho giá trị \(1/2\).
- \(m=-1\) cho giá trị \(-1/2\).

Do các đường thẳng cho kết quả khác nhau, giới hạn không tồn tại.

### Đường cong cũng có thể cần thiết

Không phải lúc nào đường thẳng cũng phát hiện được sự phụ thuộc đường đi. Xét:

\[
g(x,y)=\frac{x^2y}{x^4+y^2}
\]

với \((x,y)\ne(0,0)\).

Theo đường \(y=0\):

\[
g(x,0)=0
\]

Theo đường parabol \(y=x^2\):

\[
g(x,x^2)
=\frac{x^2\cdot x^2}{x^4+x^4}
=\frac12
\]

Vậy giới hạn không tồn tại.

### Điều quan trọng về phép thử đường đi

- Hai đường cho hai giới hạn khác nhau đủ để kết luận giới hạn không tồn tại.
- Nhiều đường cho cùng một giá trị vẫn chưa đủ để chứng minh giới hạn tồn tại.
- Có vô số đường cong và dãy điểm tiến đến một điểm; không thể chứng minh chỉ bằng cách thử một số hữu hạn đường.
- Muốn chứng minh tồn tại, cần một lập luận kiểm soát mọi hướng, chẳng hạn bất đẳng thức, định lý kẹp hoặc định nghĩa epsilon-delta.

## 8. Tọa độ cực trong giới hạn hai biến

Khi xét giới hạn tại gốc \((0,0)\), tọa độ cực thường giúp biểu diễn mọi điểm khác gốc dưới dạng:

\[
x=r\cos\theta,\qquad
y=r\sin\theta
\]

với:

\[
r=\sqrt{x^2+y^2}>0
\]

Khi \((x,y)\to(0,0)\), ta có \(r\to0^+\). Góc \(\theta\) biểu diễn hướng tiếp cận.

Nếu sau khi đổi tọa độ, biểu thức có dạng:

\[
f(r,\theta)=r^\alpha h(r,\theta)
\]

và ta chứng minh được \(|h(r,\theta)|\le C\) với một hằng số \(C\) độc lập với \(\theta\) khi \(r\) đủ nhỏ, đồng thời \(\alpha>0\), thì:

\[
|f(r,\theta)|\le Cr^\alpha\to0
\]

Do đó giới hạn bằng 0.

Điều cần kiểm tra là cận phải đồng đều theo góc. Chỉ thấy \(f(r,\theta)\to0\) với từng góc cố định chưa đủ, vì góc có thể thay đổi theo \(r\) trên một đường tiếp cận.

### Ví dụ chứng minh bằng tọa độ cực

Xét:

\[
f(x,y)=\frac{x^2y}{x^2+y^2}
\]

với \((x,y)\ne(0,0)\).

Thay tọa độ cực:

\[
x=r\cos\theta,\qquad y=r\sin\theta
\]

Ta được:

\[
\begin{aligned}
f(r,\theta)
&=\frac{r^2\cos^2\theta\cdot r\sin\theta}{r^2}\\
&=r\cos^2\theta\sin\theta
\end{aligned}
\]

Vì:

\[
|\cos^2\theta\sin\theta|\le1
\]

nên:

\[
|f(r,\theta)|\le r
\]

Khi \(r\to0\), vế phải tiến đến 0. Theo định lý kẹp:

\[
\boxed{
\lim_{(x,y)\to(0,0)}
\frac{x^2y}{x^2+y^2}=0
}
\]

Giá trị hàm tại gốc có thể được định nghĩa là 0 để tạo một phần mở rộng liên tục.

## 9. Định lý kẹp

Nếu tồn tại các hàm \(g,h\) sao cho trong một lân cận thủng của \(a\):

\[
g(x)\le f(x)\le h(x)
\]

và:

\[
\lim_{x\to a}g(x)
=\lim_{x\to a}h(x)=L
\]

thì:

\[
\boxed{\lim_{x\to a}f(x)=L}
\]

Với giá trị tuyệt đối, nếu:

\[
|f(x)|\le g(x)
\]

và \(g(x)\to0\), thì \(f(x)\to0\).

### Ví dụ

Xét:

\[
f(x,y)=\frac{x^2y^2}{x^2+y^2}
\]

với \((x,y)\ne(0,0)\).

Ta có:

\[
0\le \frac{x^2y^2}{x^2+y^2}
\]

Mặt khác:

\[
y^2\le x^2+y^2
\]

nên:

\[
0\le \frac{x^2y^2}{x^2+y^2}\le x^2
\]

Khi \((x,y)\to(0,0)\), \(x^2\to0\). Theo định lý kẹp:

\[
\boxed{
\lim_{(x,y)\to(0,0)}
\frac{x^2y^2}{x^2+y^2}=0
}
\]

Cách chứng minh này kiểm soát mọi đường tiếp cận cùng lúc.

## 10. Các quy tắc tính giới hạn

Nếu:

\[
\lim_{x\to a}f(x)=L,\qquad
\lim_{x\to a}g(x)=M
\]

thì, với các biểu thức được xác định trong lân cận thủng phù hợp:

### Tổng và hiệu

\[
\lim_{x\to a}(f(x)\pm g(x))=L\pm M
\]

### Nhân với hằng số

\[
\lim_{x\to a}cf(x)=cL
\]

### Tích

\[
\lim_{x\to a}f(x)g(x)=LM
\]

### Thương

Nếu \(M\ne0\), thì:

\[
\lim_{x\to a}\frac{f(x)}{g(x)}=\frac{L}{M}
\]

### Lũy thừa và hàm liên tục

Nếu \(h\) liên tục tại \(L\), thì:

\[
\lim_{x\to a}h(f(x))=h(L)
\]

Các quy tắc này áp dụng cho giới hạn nhiều biến tương tự như trong giải tích một biến. Tuy nhiên, trước khi dùng quy tắc, phải bảo đảm các giới hạn thành phần thực sự tồn tại theo nghĩa nhiều biến.

### Ví dụ rút gọn biểu thức

Xét:

\[
f(x,y)=\frac{x^2-y^2}{x-y}
\]

trên miền \(x\ne y\). Ta phân tích:

\[
x^2-y^2=(x-y)(x+y)
\]

nên với \(x\ne y\):

\[
f(x,y)=x+y
\]

Do đó:

\[
\lim_{(x,y)\to(0,0)}f(x,y)=0
\]

Phép rút gọn hợp lệ trên miền thủng nơi biểu thức ban đầu xác định. Không cần hàm ban đầu phải xác định tại chính điểm đang xét.

## 11. Giới hạn lặp không thay thế giới hạn nhiều biến

Với hàm hai biến, ta có thể tính giới hạn lặp theo hai thứ tự:

\[
\lim_{x\to a}\left(\lim_{y\to b}f(x,y)\right)
\]

và:

\[
\lim_{y\to b}\left(\lim_{x\to a}f(x,y)\right)
\]

Hai giới hạn lặp có thể khác nhau. Ngay cả khi chúng bằng nhau, điều đó cũng không đủ để kết luận giới hạn hai biến tồn tại.

### Ví dụ

Xét:

\[
f(x,y)=\frac{xy}{x^2+y^2}
\]

trên miền khác gốc.

Với \(x\ne0\) cố định:

\[
\lim_{y\to0}f(x,y)=0
\]

nên giới hạn lặp theo thứ tự \(y\) trước rồi \(x\) là 0. Tương tự, giới hạn lặp theo thứ tự \(x\) trước rồi \(y\) cũng bằng 0.

Tuy nhiên, theo đường \(y=x\):

\[
f(x,x)=\frac12
\]

nên giới hạn hai biến tại gốc không tồn tại.

Giới hạn lặp xét một thứ tự tiếp cận đặc biệt; giới hạn nhiều biến phải kiểm soát mọi cách tiến đến điểm.

## 12. Tính liên tục tại một điểm

Hàm \(f:D\subseteq\mathbb{R}^n\to\mathbb{R}\) được gọi là **liên tục tại \(a\in D\)** nếu:

1. \(f(a)\) được xác định.
2. \(\lim_{x\to a}f(x)\) tồn tại.
3. Giới hạn bằng giá trị hàm:

\[
\boxed{\lim_{x\to a}f(x)=f(a)}
\]

Tương đương, với mọi \(\varepsilon>0\), tồn tại \(\delta>0\) sao cho:

\[
x\in D,\quad \|x-a\|<\delta
\]

kéo theo:

\[
|f(x)-f(a)|<\varepsilon
\]

Ở định nghĩa liên tục, ta không cần điều kiện \(x\ne a\), vì tại \(x=a\) bất đẳng thức hiển nhiên đúng.

Hàm liên tục trên một tập nếu nó liên tục tại mọi điểm của tập đó, theo tô-pô tương đối của miền.

## 13. Ví dụ về tính liên tục

### Hàm đa thức

Mọi hàm đa thức nhiều biến đều liên tục trên toàn bộ miền Euclid. Ví dụ:

\[
f(x,y)=x^2+3xy-y^2+4
\]

liên tục tại mọi \((a,b)\in\mathbb{R}^2\).

Vì các hàm tọa độ liên tục và tổng, tích của các hàm liên tục vẫn liên tục.

### Hàm hữu tỷ

Một hàm hữu tỷ:

\[
f(x,y)=\frac{p(x,y)}{q(x,y)}
\]

liên tục tại mọi điểm mà \(p,q\) liên tục và \(q(x,y)\ne0\).

Ví dụ:

\[
f(x,y)=\frac{x+y}{x^2+y^2+1}
\]

liên tục trên toàn bộ \(\mathbb{R}^2\), vì mẫu số luôn dương.

### Hàm hợp

Nếu \(g:\mathbb{R}^n\to\mathbb{R}^m\) liên tục tại \(a\), và \(h:\mathbb{R}^m\to\mathbb{R}^k\) liên tục tại \(g(a)\), thì hàm hợp \(h\circ g\) liên tục tại \(a\).

Ví dụ:

\[
F(x,y)=\exp(x^2+y^2)
\]

liên tục vì \(x^2+y^2\) liên tục và hàm mũ liên tục.

## 14. Tiêu chuẩn dãy cho tính liên tục

Hàm \(f\) liên tục tại \(a\) khi và chỉ khi với mọi dãy \(x_k\in D\) thỏa \(x_k\to a\), ta có:

\[
\boxed{f(x_k)\to f(a)}
\]

Tiêu chuẩn này thường thuận tiện khi phân tích các dãy điểm hoặc khi làm việc với thuật toán số.

Ví dụ, nếu một thuật toán tạo ra dãy đầu vào \(x_k\to a\), tính liên tục bảo đảm đầu ra \(f(x_k)\to f(a)\). Ngược lại, nếu có một dãy tiến đến \(a\) nhưng đầu ra không tiến đến \(f(a)\), hàm không liên tục tại \(a\).

## 15. Liên tục theo từng biến không đảm bảo liên tục nhiều biến

Một hàm có thể liên tục theo \(x\) khi giữ \(y\) cố định và liên tục theo \(y\) khi giữ \(x\) cố định, nhưng vẫn không liên tục đồng thời tại điểm.

Xét:

\[
f(x,y)=
\begin{cases}
\dfrac{xy}{x^2+y^2},&(x,y)\ne(0,0)\\
0,&(x,y)=(0,0)
\end{cases}
\]

Khi giữ \(y=0\), hàm theo \(x\) tại gốc bằng 0. Khi giữ \(x=0\), hàm theo \(y\) tại gốc cũng bằng 0. Hai hàm một biến thu được đều liên tục tại 0.

Nhưng theo đường \(y=x\):

\[
f(x,x)=\frac12
\]

nên hàm không liên tục tại gốc.

Vì vậy, liên tục riêng theo từng biến yếu hơn liên tục đồng thời theo vector đầu vào.

## 16. Các kiểu gián đoạn thường gặp

Trong nhiều biến, cấu trúc gián đoạn có thể phức tạp hơn trường hợp một biến. Một số tình huống cơ bản:

### Gián đoạn có thể khử

Nếu giới hạn tại \(a\) tồn tại hữu hạn nhưng \(f(a)\) chưa được định nghĩa hoặc khác giới hạn, ta có thể gán lại giá trị tại \(a\) bằng giới hạn để tạo phần mở rộng liên tục.

Ví dụ:

\[
f(x,y)=\frac{x^2y^2}{x^2+y^2}
\]

không xác định tại gốc theo biểu thức ban đầu, nhưng giới hạn bằng 0. Định nghĩa thêm \(f(0,0)=0\) tạo hàm liên tục tại gốc.

### Gián đoạn do giới hạn không tồn tại

Nếu hai đường tiếp cận cho hai giá trị giới hạn khác nhau, giới hạn không tồn tại và không thể sửa bằng cách chỉ gán một giá trị tại điểm.

Ví dụ:

\[
\frac{xy}{x^2+y^2}
\]

cho 0 theo trục \(x\) và \(1/2\) theo đường \(y=x\).

### Dao động khi tiến đến điểm

Một hàm có thể dao động ngày càng nhanh khi đầu vào tiến đến điểm. Khi đó giới hạn có thể không tồn tại dù không có hai đường đơn giản nào dễ nhận ra ngay.

Ví dụ một hàm phụ thuộc vào \(1/(x^2+y^2)\) qua hàm lượng giác có thể dao động vô hạn khi \((x,y)\to(0,0)\). Cần phân tích bằng dãy hoặc định nghĩa giới hạn để kết luận.

## 17. Tính liên tục trên tập và các tính chất quan trọng

Nếu \(f,g\) liên tục tại \(a\), thì:

- \(f+g\) liên tục tại \(a\).
- \(cf\) liên tục tại \(a\) với hằng số \(c\).
- \(fg\) liên tục tại \(a\).
- \(f/g\) liên tục tại \(a\) nếu \(g(a)\ne0\).
- Hàm hợp của các hàm liên tục vẫn liên tục tại điểm tương ứng.

Một hệ quả quan trọng: nếu \(f\) liên tục trên một tập compact \(K\subset\mathbb{R}^n\), thì \(f\) đạt giá trị lớn nhất và nhỏ nhất trên \(K\) (định lý giá trị cực trị).

Trong \(\mathbb{R}^n\), một tập đóng và bị chặn là compact. Kết quả này là nền tảng cho việc chứng minh tồn tại nghiệm tối ưu trên miền đóng, bị chặn.

Nếu miền không compact, hàm liên tục không nhất thiết đạt cực đại hoặc cực tiểu. Ví dụ \(f(x)=x\) liên tục trên khoảng mở \((0,1)\) nhưng không đạt giá trị lớn nhất hoặc nhỏ nhất trên khoảng đó.

## 18. Liên hệ với đạo hàm riêng và khả vi

Tính liên tục là một khái niệm yếu hơn tính khả vi. Trong nhiều biến, khả vi tại một điểm đòi hỏi hàm có xấp xỉ tuyến tính tốt quanh điểm đó.

Nếu \(f:\mathbb{R}^n\to\mathbb{R}\) khả vi tại \(a\), thì \(f\) liên tục tại \(a\). Chiều ngược lại không đúng: một hàm liên tục có thể có góc nhọn hoặc không có xấp xỉ tuyến tính tại điểm.

Sự tồn tại của tất cả đạo hàm riêng tại một điểm cũng không tự động bảo đảm hàm liên tục hoặc khả vi tại điểm đó.

Ví dụ:

\[
f(x,y)=
\begin{cases}
\dfrac{xy}{x^2+y^2},&(x,y)\ne(0,0)\\
0,&(x,y)=(0,0)
\end{cases}
\]

Các đạo hàm riêng tại gốc theo từng trục có thể được tính bằng giới hạn một biến và đều bằng 0, nhưng hàm không liên tục tại gốc vì theo \(y=x\), giá trị bằng \(1/2\). Do đó không thể suy ra tính liên tục nhiều biến chỉ từ các đạo hàm riêng tại một điểm.

## 19. Ứng dụng trong khoa học máy tính

### Hàm mất mát trong học máy

Một hàm mất mát thường phụ thuộc vào nhiều tham số:

\[
L(\theta_1,\ldots,\theta_n)
\]

Tính liên tục giúp hiểu cách giá trị mất mát thay đổi khi tham số thay đổi nhỏ. Nếu hàm không liên tục, các thuật toán tối ưu dựa trên gradient hoặc bước cập nhật nhỏ có thể gặp khó khăn.

### Mô hình hóa hiệu năng

Độ trễ hoặc thông lượng có thể phụ thuộc vào số luồng, dung lượng bộ nhớ, kích thước dữ liệu và tải hệ thống:

\[
T=T(n_1,n_2,\ldots,n_k)
\]

Giới hạn mô tả xu hướng của đầu ra khi một hoặc nhiều tham số tiến đến một cấu hình nhất định. Tính liên tục có thể là giả thiết của mô hình xấp xỉ, nhưng hệ thống thực có thể có ngưỡng, chuyển trạng thái hoặc hàng đợi gây gián đoạn.

### Phân tích sai số đầu vào

Nếu hàm liên tục tại \(a\), sai lệch đầu vào đủ nhỏ quanh \(a\) sẽ làm sai lệch đầu ra nhỏ theo định nghĩa epsilon-delta. Điều này là cơ sở định tính cho ổn định số.

Tuy nhiên, liên tục không đảm bảo sai số đầu ra nhỏ theo một tỷ lệ tuyến tính. Để có cận định lượng tốt hơn, thường cần tính khả vi hoặc điều kiện Lipschitz.

### Tối ưu hóa nhiều tham số

Trong bài toán tối ưu:

\[
\min_{x\in K}f(x)
\]

tính liên tục của \(f\) trên tập compact \(K\) bảo đảm tồn tại điểm đạt giá trị nhỏ nhất. Điều này giải quyết câu hỏi tồn tại trước khi thiết kế thuật toán tìm nghiệm.

## 20. Quy trình giải bài toán giới hạn và liên tục

Khi xét:

\[
\lim_{(x,y)\to(a,b)}f(x,y)
\]

có thể làm theo các bước:

1. **Xác định miền:** hàm có được định nghĩa trong lân cận thủng của điểm không?
2. **Kiểm tra biểu thức trực tiếp:** nếu hàm được tạo từ các hàm liên tục và mẫu không bằng 0, dùng tính liên tục của các phép toán.
3. **Thử các đường đơn giản:** trục tọa độ, đường thẳng \(y=mx\), parabol hoặc đường cong phù hợp.
4. **Nếu các đường cho kết quả khác nhau:** kết luận giới hạn không tồn tại.
5. **Nếu các đường cho cùng kết quả:** chưa kết luận; tìm cận đồng đều hoặc dùng tọa độ cực.
6. **Dùng định lý kẹp:** tìm một cận tiến đến 0 hoặc cùng một giá trị.
7. **Dùng epsilon-delta khi cần:** chứng minh một bán kính \(\delta\) kiểm soát mọi hướng.
8. **Xét liên tục:** so sánh giới hạn với giá trị \(f(a,b)\).
9. **Phân biệt kết luận:** giới hạn tồn tại, hàm liên tục, liên tục riêng và khả vi là các tính chất khác nhau.

## 21. Những lỗi thường gặp

- **Chỉ thử một đường tiếp cận:** một đường cho một giá trị không chứng minh giới hạn tồn tại.
- **Dùng nhiều đường nhưng xem đó là chứng minh đầy đủ:** thử hữu hạn đường chỉ có thể bác bỏ khi tìm thấy hai kết quả khác nhau.
- **Bỏ qua hướng tiếp cận thay đổi theo khoảng cách:** trong tọa độ cực phải có cận đồng đều theo \(\theta\).
- **Nhầm giới hạn với giá trị hàm:** giới hạn không phụ thuộc giá trị tại đúng điểm.
- **Quên lân cận thủng:** giới hạn xét các điểm khác điểm đang xét.
- **Nhầm giới hạn lặp với giới hạn hai biến:** hai giới hạn lặp bằng nhau chưa đủ để bảo đảm giới hạn chung.
- **Cho rằng liên tục theo từng biến suy ra liên tục đồng thời:** điều này không đúng nói chung.
- **Cho rằng đạo hàm riêng tồn tại suy ra liên tục:** các đạo hàm riêng tại một điểm chưa đủ.
- **Rút gọn biểu thức mà không xét miền:** phép rút gọn chỉ hợp lệ ở nơi biểu thức ban đầu xác định.
- **Dùng quy tắc thương khi giới hạn mẫu bằng 0:** cần kỹ thuật khác như phân tích, tọa độ cực hoặc định lý kẹp.
- **Bỏ qua điểm tụ của miền:** giới hạn tại một điểm cần có các điểm miền khác điểm đó tiến đến điểm đang xét.
- **Kết luận liên tục khi giới hạn tồn tại nhưng không so sánh \(f(a)\):** liên tục còn yêu cầu giá trị hàm bằng giới hạn.

## 22. Tự kiểm tra

**Bài 1.** Định nghĩa giới hạn:

\[
\lim_{(x,y)\to(a,b)}f(x,y)=L
\]

bằng epsilon-delta.

Với mọi \(\varepsilon>0\), tồn tại \(\delta>0\) sao cho nếu:

\[
0<\sqrt{(x-a)^2+(y-b)^2}<\delta
\]

thì:

\[
|f(x,y)-L|<\varepsilon
\]

**Bài 2.** Nếu hai đường tiếp cận cho hai giới hạn khác nhau, ta kết luận gì?

Giới hạn hai biến không tồn tại.

**Bài 3.** Xét:

\[
f(x,y)=\frac{xy}{x^2+y^2}
\]

theo đường \(y=0\) và \(y=x\). Hai kết quả là gì?

Theo \(y=0\), giá trị là 0. Theo \(y=x\), giá trị là \(1/2\). Vì khác nhau nên giới hạn tại gốc không tồn tại.

**Bài 4.** Tính:

\[
\lim_{(x,y)\to(0,0)}
\frac{x^2y}{x^2+y^2}
\]

Đổi tọa độ cực:

\[
x=r\cos\theta,\quad y=r\sin\theta
\]

suy ra:

\[
f=r\cos^2\theta\sin\theta
\]

Do \(|f|\le r\to0\), giới hạn bằng 0.

**Bài 5.** Điều kiện để \(f\) liên tục tại \(a\) là gì?

Hàm phải được xác định tại \(a\), giới hạn khi \(x\to a\) phải tồn tại và bằng \(f(a)\).

**Bài 6.** Hai giới hạn lặp theo hai thứ tự đều bằng 0 có bảo đảm giới hạn hai biến bằng 0 không?

Không. Ví dụ \(xy/(x^2+y^2)\) có cả hai giới hạn lặp bằng 0 nhưng giới hạn chung không tồn tại.

**Bài 7.** Một hàm đa thức hai biến có liên tục trên \(\mathbb{R}^2\) không?

Có. Mọi hàm đa thức nhiều biến đều liên tục trên toàn bộ không gian Euclid tương ứng.

**Bài 8.** Nếu hàm liên tục theo từng biến tại gốc, điều đó có đủ để kết luận liên tục đồng thời tại gốc không?

Không. Cần kiểm tra giới hạn theo mọi cách tiếp cận trong không gian hai chiều.

Giới hạn nhiều biến yêu cầu đầu ra tiến đến cùng một giá trị khi đầu vào tiến đến điểm từ mọi hướng. Định nghĩa epsilon-delta và tiêu chuẩn dãy diễn đạt chính xác yêu cầu đó; đường tiếp cận giúp bác bỏ giới hạn, còn tọa độ cực và định lý kẹp thường hỗ trợ chứng minh giới hạn tồn tại. Tính liên tục bổ sung điều kiện giới hạn bằng giá trị hàm tại điểm, tạo nền tảng cho các khái niệm đạo hàm riêng, khả vi và tối ưu hóa nhiều biến.
