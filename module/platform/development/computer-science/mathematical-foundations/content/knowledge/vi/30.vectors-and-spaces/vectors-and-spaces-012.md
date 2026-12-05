# Trực giao, trực chuẩn và phép chiếu

Trong khoa học máy tính, ta thường cần tách một vectơ thành phần nằm trong một không gian con và phần sai khác vuông góc với không gian đó. Ví dụ, khi xấp xỉ dữ liệu bằng một mô hình tuyến tính, ta tìm vectơ trong không gian sinh bởi các cột của ma trận sao cho khoảng cách đến dữ liệu nhỏ nhất. Khi xây dựng cơ sở trực chuẩn, ta biến các vectơ độc lập tuyến tính thành các hướng vuông góc có độ dài bằng 1 để tính toán ổn định và đơn giản hơn.

Ba khái niệm **trực giao**, **trực chuẩn** và **phép chiếu** liên kết chặt chẽ với nhau. Trực giao mô tả hai hướng vuông góc theo tích vô hướng; trực chuẩn là một hệ vectơ trực giao đã được chuẩn hóa; phép chiếu lấy thành phần của một vectơ nằm theo một hướng hoặc trong một không gian con. Các ý tưởng này là nền tảng của bình phương tối thiểu, phân rã QR, xử lý tín hiệu và nhiều phương pháp học máy.

## 1. Tích vô hướng và độ dài vectơ

Trong không gian Euclid \(\mathbb R^n\), với hai vectơ:

\[
u=(u_1,\ldots,u_n),\qquad
v=(v_1,\ldots,v_n),
\]

tích vô hướng chuẩn được định nghĩa:

\[
\boxed{
u\cdot v=\sum_{i=1}^{n}u_iv_i=u^Tv.
}
\]

Độ dài (chuẩn Euclid) của vectơ \(v\):

\[
\boxed{
\|v\|=\sqrt{v\cdot v}
=\sqrt{\sum_{i=1}^{n}v_i^2}.
}
\]

Nếu \(v\ne0\), vectơ đơn vị cùng hướng với \(v\) là:

\[
\widehat v=\frac{v}{\|v\|}.
\]

Một số tính chất của tích vô hướng:

- Giao hoán: \(u\cdot v=v\cdot u\).
- Tuyến tính theo từng thành phần: \((u+v)\cdot w=u\cdot w+v\cdot w\).
- Nhân vô hướng: \((cu)\cdot v=c(u\cdot v)\).
- Không âm: \(v\cdot v\ge0\), và bằng 0 khi \(v=0\).

Tích vô hướng liên hệ với góc \(\theta\) giữa hai vectơ khác 0:

\[
u\cdot v=\|u\|\|v\|\cos\theta.
\]

Do đó tích vô hướng bằng 0 khi góc giữa hai vectơ là \(90^\circ\).

## 2. Trực giao

Hai vectơ \(u,v\) được gọi là **trực giao** (orthogonal) nếu:

\[
\boxed{u\cdot v=0}.
\]

Ta cũng viết \(u\perp v\). Nếu cả hai vectơ đều khác 0, điều này tương đương với việc góc giữa chúng bằng \(90^\circ\).

Ví dụ:

\[
u=(1,2),\qquad v=(2,-1).
\]

Ta có:

\[
u\cdot v=1\cdot2+2\cdot(-1)=2-2=0.
\]

Vậy \(u\) và \(v\) trực giao.

**Lưu ý:** vectơ không trực giao với mọi vectơ theo định nghĩa tích vô hướng, nhưng không có hướng xác định và không thể chuẩn hóa thành vectơ đơn vị. Khi nói đến một hệ trực giao dùng làm cơ sở, ta thường yêu cầu các vectơ thành phần đều khác 0.

### 2.1. Trực giao giữa vectơ và không gian con

Cho \(W\) là một không gian con của \(\mathbb R^n\). Vectơ \(v\) trực giao với \(W\) nếu:

\[
v\cdot w=0\qquad\text{với mọi }w\in W.
\]

Tập tất cả các vectơ trực giao với \(W\) được gọi là **không gian trực giao** (orthogonal complement):

\[
\boxed{
W^\perp=\{v\in\mathbb R^n:
v\cdot w=0\text{ với mọi }w\in W\}.
}
\]

Trong không gian Euclid hữu hạn chiều:

\[
\dim W+\dim W^\perp=n.
\]

Ngoài ra:

\[
\mathbb R^n=W\oplus W^\perp.
\]

Nghĩa là mỗi vectơ trong \(\mathbb R^n\) có thể được biểu diễn duy nhất thành tổng của một vectơ thuộc \(W\) và một vectơ thuộc \(W^\perp\).

## 3. Hệ vectơ trực giao và trực chuẩn

Một tập vectơ khác 0 \(\{v_1,\ldots,v_k\}\) là **hệ trực giao** nếu:

\[
v_i\cdot v_j=0
\qquad\text{khi }i\ne j.
\]

Nếu mỗi vectơ còn có độ dài bằng 1:

\[
\|v_i\|=1,
\]

thì hệ được gọi là **hệ trực chuẩn** (orthonormal set).

Gộp hai điều kiện:

\[
\boxed{
v_i\cdot v_j=
\begin{cases}
1,&i=j,\\
0,&i\ne j.
\end{cases}
}
\]

### 3.1. Ví dụ trong \(\mathbb R^2\)

Xét:

\[
q_1=\left(\frac1{\sqrt2},\frac1{\sqrt2}\right),
\qquad
q_2=\left(\frac1{\sqrt2},-\frac1{\sqrt2}\right).
\]

Độ dài:

\[
\|q_1\|^2=\frac12+\frac12=1,
\qquad
\|q_2\|^2=\frac12+\frac12=1.
\]

Tích vô hướng:

\[
q_1\cdot q_2=\frac12-\frac12=0.
\]

Vậy \(\{q_1,q_2\}\) là một cơ sở trực chuẩn của \(\mathbb R^2\).

### 3.2. Hệ trực giao khác 0 luôn độc lập tuyến tính

Giả sử \(v_1,\ldots,v_k\) đôi một trực giao và đều khác 0. Xét:

\[
c_1v_1+\cdots+c_kv_k=0.
\]

Lấy tích vô hướng hai vế với \(v_j\):

\[
c_1(v_1\cdot v_j)+\cdots+
c_k(v_k\cdot v_j)=0.
\]

Do các vectơ đôi một trực giao, chỉ còn:

\[
c_j\|v_j\|^2=0.
\]

Vì \(v_j\ne0\), nên \(\|v_j\|^2>0\), suy ra \(c_j=0\). Điều này đúng với mọi \(j\), nên các vectơ độc lập tuyến tính.

Kết quả này giúp kiểm tra độc lập tuyến tính dễ dàng khi đã có một hệ trực giao.

## 4. Định lý Pythagore cho vectơ

Nếu \(u\perp v\), thì:

\[
\|u+v\|^2
=(u+v)\cdot(u+v).
\]

Khai triển:

\[
\begin{aligned}
\|u+v\|^2
&=u\cdot u+2u\cdot v+v\cdot v\\
&=\|u\|^2+\|v\|^2.
\end{aligned}
\]

Vì vậy:

\[
\boxed{
u\perp v
\Rightarrow
\|u+v\|^2=\|u\|^2+\|v\|^2.
}
\]

Đây là định lý Pythagore trong ngôn ngữ vectơ. Nó là cơ sở để phân tích bình phương độ dài của một vectơ thành tổng bình phương độ dài các thành phần trực giao.

## 5. Phép chiếu lên một vectơ

Cho vectơ \(u\ne0\) và một vectơ \(v\). **Phép chiếu trực giao** của \(v\) lên đường thẳng sinh bởi \(u\) là:

\[
\boxed{
\operatorname{proj}_{u}(v)
=\frac{v\cdot u}{u\cdot u}u.
}
\]

Đặt:

\[
p=\operatorname{proj}_{u}(v).
\]

Phần dư:

\[
r=v-p.
\]

Theo công thức:

\[
\begin{aligned}
r\cdot u
&=\left(v-\frac{v\cdot u}{u\cdot u}u\right)\cdot u\\
&=v\cdot u-\frac{v\cdot u}{u\cdot u}(u\cdot u)\\
&=0.
\end{aligned}
\]

Do đó \(r\perp u\). Ta đã tách:

\[
\boxed{v=p+r}
\]

thành phần \(p\) nằm trên đường thẳng sinh bởi \(u\), còn \(r\) vuông góc với đường thẳng đó.

### 5.1. Khi vectơ chỉ phương đã chuẩn hóa

Nếu \(q\) là vectơ đơn vị, \(\|q\|=1\), thì:

\[
\boxed{
\operatorname{proj}_{q}(v)=(v\cdot q)q.
}
\]

Việc dùng vectơ đơn vị giúp công thức gọn hơn vì mẫu số \(q\cdot q=1\).

### 5.2. Ví dụ chiếu lên trục hoành

Cho:

\[
v=(3,4),\qquad u=(1,0).
\]

Ta có:

\[
v\cdot u=3,\qquad u\cdot u=1.
\]

Vậy:

\[
\operatorname{proj}_{u}(v)=3(1,0)=(3,0).
\]

Phần dư:

\[
r=(3,4)-(3,0)=(0,4).
\]

Kiểm tra:

\[
r\cdot u=(0,4)\cdot(1,0)=0.
\]

Thành phần \((3,0)\) là phần của \(v\) theo trục hoành; phần \((0,4)\) vuông góc với trục đó.

### 5.3. Ví dụ chiếu lên một đường thẳng bất kỳ

Cho:

\[
v=(4,1),\qquad u=(1,2).
\]

Ta tính:

\[
v\cdot u=4+2=6,\qquad
u\cdot u=1+4=5.
\]

Do đó:

\[
p=\operatorname{proj}_{u}(v)
=\frac65(1,2)
=\left(\frac65,\frac{12}5\right).
\]

Phần dư:

\[
r=v-p
=\left(\frac{14}5,-\frac75\right).
\]

Kiểm tra tính trực giao:

\[
r\cdot u
=\frac{14}5-\frac{14}5=0.
\]

## 6. Phép chiếu lên không gian con có cơ sở trực chuẩn

Cho \(W\) là không gian con có cơ sở trực chuẩn:

\[
\{q_1,q_2,\ldots,q_k\}.
\]

Phép chiếu trực giao của \(v\) lên \(W\) là:

\[
\boxed{
\operatorname{proj}_W(v)
=\sum_{i=1}^{k}(v\cdot q_i)q_i.
}
\]

Mỗi số \(v\cdot q_i\) là hệ số của thành phần \(v\) theo hướng \(q_i\).

Đặt:

\[
p=\operatorname{proj}_W(v),\qquad r=v-p.
\]

Với mỗi \(j\):

\[
\begin{aligned}
r\cdot q_j
&=v\cdot q_j-
\sum_{i=1}^{k}(v\cdot q_i)(q_i\cdot q_j)\\
&=v\cdot q_j-(v\cdot q_j)\\
&=0.
\end{aligned}
\]

Vì các \(q_j\) sinh ra \(W\), phần dư \(r\) trực giao với toàn bộ \(W\):

\[
r\in W^\perp.
\]

Vì vậy:

\[
\boxed{
v=\operatorname{proj}_W(v)
+\left(v-\operatorname{proj}_W(v)\right)
}
\]

với thành phần thứ nhất thuộc \(W\), thành phần thứ hai thuộc \(W^\perp\).

## 7. Ví dụ chiếu lên một mặt phẳng

Xét không gian con:

\[
W=\{(x,y,z)\in\mathbb R^3:x+y+z=0\}.
\]

Hai vectơ:

\[
q_1=\frac1{\sqrt2}(1,-1,0),
\qquad
q_2=\frac1{\sqrt6}(1,1,-2)
\]

là một cơ sở trực chuẩn của \(W\). Thật vậy, mỗi vectơ có độ dài 1, tích vô hướng của chúng bằng 0 và cả hai đều thỏa phương trình \(x+y+z=0\).

Chiếu:

\[
v=(1,2,3)
\]

lên \(W\):

\[
v\cdot q_1=-\frac1{\sqrt2},
\qquad
v\cdot q_2=-\frac3{\sqrt6}.
\]

Do đó:

\[
\begin{aligned}
p
&=(v\cdot q_1)q_1+(v\cdot q_2)q_2\\
&=-\frac12(1,-1,0)-\frac12(1,1,-2)\\
&=(-1,0,1).
\end{aligned}
\]

Phần dư:

\[
r=v-p=(2,2,2).
\]

Ta có \(p\in W\) vì \(-1+0+1=0\), và \(r\) trực giao với \(W\) vì:

\[
r\cdot q_1=0,\qquad r\cdot q_2=0.
\]

Ví dụ này minh họa việc tách một vectơ thành thành phần nằm trên mặt phẳng và thành phần vuông góc với mặt phẳng.

## 8. Tính chất gần nhất của phép chiếu

Trong tất cả các vectơ \(w\in W\), phép chiếu \(p=\operatorname{proj}_W(v)\) là vectơ gần \(v\) nhất theo chuẩn Euclid:

\[
\boxed{
\|v-p\|\le\|v-w\|
\quad\text{với mọi }w\in W.
}
\]

### 8.1. Chứng minh

Vì \(p\in W\) và \(w\in W\), hiệu \(p-w\) cũng thuộc \(W\). Mặt khác \(v-p\in W^\perp\), nên:

\[
(v-p)\cdot(p-w)=0.
\]

Viết:

\[
v-w=(v-p)+(p-w).
\]

Áp dụng định lý Pythagore:

\[
\|v-w\|^2
=\|v-p\|^2+\|p-w\|^2
\ge\|v-p\|^2.
\]

Lấy căn hai vế:

\[
\|v-w\|\ge\|v-p\|.
\]

Đẳng thức chỉ xảy ra khi \(w=p\), nên phép chiếu là điểm gần nhất duy nhất trong không gian con \(W\).

Đây là lý do phép chiếu xuất hiện trong bài toán xấp xỉ dữ liệu và bình phương tối thiểu.

## 9. Ma trận chiếu trực giao

Giả sử các cột của ma trận \(Q\in\mathbb R^{n\times k}\) là một cơ sở trực chuẩn của \(W\):

\[
Q=[q_1\ q_2\ \cdots\ q_k].
\]

Do các cột trực chuẩn:

\[
Q^TQ=I_k.
\]

Phép chiếu lên \(W\) có thể viết:

\[
\boxed{p=QQ^Tv}.
\]

Ma trận:

\[
\boxed{P=QQ^T}
\]

được gọi là ma trận chiếu trực giao lên \(W\).

### 9.1. Các tính chất của ma trận chiếu

Ma trận \(P\) thỏa:

**Đối xứng**

\[
P^T=(QQ^T)^T=QQ^T=P.
\]

**Lũy đẳng**

\[
\begin{aligned}
P^2
&=QQ^TQQ^T\\
&=Q(Q^TQ)Q^T\\
&=Q I_k Q^T\\
&=P.
\end{aligned}
\]

**Ảnh của \(P\) là \(W\):** với mọi \(v\), \(Pv\) là tổ hợp tuyến tính của các cột \(Q\), nên \(Pv\in W\). Ngược lại, nếu \(w=Qc\in W\), thì:

\[
Pw=QQ^TQc=Q c=w.
\]

Vì vậy \(P\) giữ nguyên mọi vectơ thuộc \(W\).

**Phần dư trực giao với \(W\):**

\[
Q^T(v-Pv)=Q^Tv-Q^TQQ^Tv=0.
\]

### 9.2. Phép chiếu lên một đường thẳng

Nếu \(u\ne0\) là vectơ chỉ phương của đường thẳng, ma trận chiếu là:

\[
\boxed{
P=\frac{uu^T}{u^Tu}.
}
\]

Khi đó \(Pv\) chính là \(\operatorname{proj}_u(v)\).

## 10. Ma trận chiếu khi cơ sở không trực chuẩn

Giả sử các cột của \(A\in\mathbb R^{n\times k}\) độc lập tuyến tính nhưng chưa trực chuẩn. Không gian cột:

\[
W=\operatorname{Col}(A).
\]

Ma trận chiếu trực giao lên \(W\) là:

\[
\boxed{
P=A(A^TA)^{-1}A^T.
}
\]

Ma trận \(A^TA\) khả nghịch vì các cột của \(A\) độc lập tuyến tính.

Nếu các cột không độc lập tuyến tính, công thức nghịch đảo này không dùng trực tiếp được; có thể dùng phân rã hạng đầy đủ, giả nghịch đảo Moore–Penrose hoặc loại bỏ các cột phụ thuộc.

Ma trận chiếu này vẫn đối xứng và lũy đẳng:

\[
P^T=P,\qquad P^2=P.
\]

Trong tính toán số, thường không nên tính nghịch đảo \(A^TA\) một cách tường minh. Phân rã QR hoặc các phương pháp ổn định hơn thường được ưu tiên.

## 11. Trực chuẩn hóa bằng Gram–Schmidt

Nếu có các vectơ độc lập tuyến tính nhưng chưa trực giao, thuật toán **Gram–Schmidt** biến chúng thành một hệ trực chuẩn sinh cùng không gian con.

Cho các vectơ độc lập tuyến tính:

\[
a_1,a_2,\ldots,a_k.
\]

Đầu tiên:

\[
u_1=a_1,\qquad q_1=\frac{u_1}{\|u_1\|}.
\]

Với bước \(j\ge2\):

\[
u_j=a_j-\sum_{i=1}^{j-1}(a_j\cdot q_i)q_i,
\]

\[
\boxed{q_j=\frac{u_j}{\|u_j\|}}.
\]

Ta trừ khỏi \(a_j\) tất cả các thành phần theo những hướng trực chuẩn đã tạo trước đó. Phần còn lại \(u_j\) trực giao với \(q_1,\ldots,q_{j-1}\), sau đó chuẩn hóa để có độ dài 1.

Nếu các vectơ đầu vào độc lập tuyến tính, \(u_j\ne0\) ở mỗi bước.

### 11.1. Ví dụ Gram–Schmidt

Cho:

\[
a_1=(1,1),\qquad a_2=(1,0).
\]

Bước 1:

\[
u_1=(1,1),\qquad
q_1=\frac1{\sqrt2}(1,1).
\]

Bước 2:

\[
\begin{aligned}
u_2
&=a_2-(a_2\cdot q_1)q_1\\
&=(1,0)-\frac1{\sqrt2}\frac1{\sqrt2}(1,1)\\
&=(1,0)-\left(\frac12,\frac12\right)\\
&=\left(\frac12,-\frac12\right).
\end{aligned}
\]

Độ dài:

\[
\|u_2\|=\sqrt{\frac14+\frac14}=\frac1{\sqrt2}.
\]

Chuẩn hóa:

\[
q_2=\frac1{\sqrt2}(1,-1).
\]

Kiểm tra:

\[
q_1\cdot q_2=\frac12-\frac12=0,
\qquad
\|q_1\|=\|q_2\|=1.
\]

Vậy \(\{q_1,q_2\}\) là hệ trực chuẩn sinh cùng \(\mathbb R^2\) với hai vectơ ban đầu.

## 12. Liên hệ với bình phương tối thiểu

Cho hệ phương trình tuyến tính:

\[
Ax=b,
\]

trong đó \(A\in\mathbb R^{m\times n}\), \(b\in\mathbb R^m\). Nếu hệ không có nghiệm chính xác, ta tìm \(\widehat x\) sao cho:

\[
\boxed{
\widehat x=\arg\min_x\|Ax-b\|^2.
}
\]

Vectơ \(A\widehat x\) là hình chiếu trực giao của \(b\) lên không gian cột \(\operatorname{Col}(A)\). Vì vậy phần dư:

\[
r=b-A\widehat x
\]

phải trực giao với mọi cột của \(A\):

\[
\boxed{A^Tr=0}.
\]

Thay \(r=b-A\widehat x\):

\[
A^T(b-A\widehat x)=0.
\]

Suy ra **phương trình chuẩn** (normal equations):

\[
\boxed{
A^TA\widehat x=A^Tb.
}
\]

Nếu \(A\) có hạng cột đầy đủ, nghiệm bình phương tối thiểu là:

\[
\widehat x=(A^TA)^{-1}A^Tb.
\]

Trong thực tế tính toán, phân rã QR thường được dùng để giải bài toán bình phương tối thiểu ổn định hơn so với việc tạo \(A^TA\) rồi nghịch đảo.

### 12.1. Ví dụ: xấp xỉ một hằng số

Ta có ba quan sát:

\[
b=(1,2,2)^T.
\]

Muốn xấp xỉ cả ba giá trị bằng cùng một hằng số \(c\), đặt:

\[
A=
\begin{bmatrix}
1\\1\\1
\end{bmatrix},
\qquad x=c.
\]

Bài toán:

\[
\min_c\left\|
\begin{bmatrix}1\\2\\2\end{bmatrix}
-
\begin{bmatrix}c\\c\\c\end{bmatrix}
\right\|^2.
\]

Phương trình chuẩn:

\[
A^TAc=A^Tb.
\]

Ta có:

\[
A^TA=3,\qquad A^Tb=1+2+2=5.
\]

Do đó:

\[
\widehat c=\frac53.
\]

Vectơ xấp xỉ:

\[
p=A\widehat c=
\left(\frac53,\frac53,\frac53\right)^T.
\]

Phần dư:

\[
r=b-p=
\left(-\frac23,\frac13,\frac13\right)^T.
\]

Kiểm tra:

\[
A^Tr=-\frac23+\frac13+\frac13=0.
\]

Vậy phần dư trực giao với không gian cột của \(A\), đúng tính chất phép chiếu.

## 13. Phân rã QR

Nếu các cột của \(A\) độc lập tuyến tính, ta có thể viết:

\[
\boxed{A=QR},
\]

trong đó:

- Các cột của \(Q\) trực chuẩn.
- \(R\) là ma trận tam giác trên khả nghịch.

Phân rã QR được xây dựng từ trực chuẩn hóa các cột (chẳng hạn Gram–Schmidt hoặc các phép biến đổi Householder).

Nó hữu ích vì:

- Giúp giải hệ bình phương tối thiểu mà không cần tính nghịch đảo \(A^TA\).
- Tách hướng trực chuẩn \(Q\) khỏi hệ số phối hợp \(R\).
- Hỗ trợ các thuật toán số trong đại số tuyến tính.

Với \(A=QR\), bài toán:

\[
\min_x\|Ax-b\|
\]

được chuyển thành:

\[
\min_x\|QRx-b\|.
\]

Do \(Q\) có các cột trực chuẩn, ta có thể chiếu \(b\) lên không gian cột của \(Q\), rồi giải hệ tam giác theo \(R\).

## 14. Một số ứng dụng khác

### 14.1. Khử tương quan và biểu diễn dữ liệu

Các hướng trực giao giúp tách những thành phần không chồng lấn theo tích vô hướng. Trong phân tích dữ liệu, các thành phần chính của PCA được chọn trực giao; sau khi chuẩn hóa, chúng tạo thành các hướng trực chuẩn.

Trực giao về mặt hình học không tự động đồng nghĩa với độc lập thống kê. Hai biến ngẫu nhiên không tương quan chỉ độc lập trong một số điều kiện bổ sung, chẳng hạn khi chúng có phân phối chuẩn đồng thời.

### 14.2. Xử lý tín hiệu

Một tín hiệu có thể được biểu diễn theo các hàm cơ sở trực giao. Hệ số chiếu cho biết lượng thành phần tín hiệu theo từng hướng cơ sở. Với cơ sở trực chuẩn, việc khôi phục hoặc tính năng lượng tín hiệu trở nên thuận tiện.

### 14.3. Tối ưu hóa

Trong tối ưu hóa, gradient có thể được phân tích thành thành phần theo không gian khả thi và thành phần trực giao với không gian đó. Phép chiếu giúp đưa một điểm trở lại tập ràng buộc tuyến tính hoặc một không gian con.

### 14.4. Đồ họa máy tính

Phép chiếu lên các hướng hoặc mặt phẳng được dùng trong biến đổi tọa độ, tính thành phần pháp tuyến và phân tích chuyển động. Các vectơ đơn vị trực giao tạo thành hệ trục thuận tiện để mô tả vị trí và hướng.

## 15. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Nhầm trực giao với trực chuẩn | Trực giao chỉ yêu cầu tích vô hướng bằng 0; trực chuẩn còn yêu cầu độ dài bằng 1 | Kiểm tra cả tích vô hướng và chuẩn |
| Chuẩn hóa vectơ không | Không thể chia cho chuẩn bằng 0 | Chỉ chuẩn hóa vectơ khác 0 |
| Dùng công thức chiếu mà quên mẫu \(u\cdot u\) | Công thức chỉ rút gọn khi \(u\) là vectơ đơn vị | Dùng \((v\cdot u)/(u\cdot u)\,u\) |
| Nhầm \(v-p\) với thành phần chiếu | \(p\) là thành phần trong không gian; \(v-p\) là phần dư trực giao | Kiểm tra \(p\in W\) và \(v-p\in W^\perp\) |
| Dùng tổng hệ số chiếu khi cơ sở chưa trực chuẩn | Công thức tổng đơn giản giả sử các vectơ cơ sở trực chuẩn | Trực chuẩn hóa hoặc dùng ma trận \(A(A^TA)^{-1}A^T\) |
| Cho rằng \(P^2=P\) là đủ để là phép chiếu trực giao | Phép chiếu xiên cũng có thể lũy đẳng | Với phép chiếu trực giao, kiểm tra thêm \(P^T=P\) |
| Tính nghịch đảo \(A^TA\) khi cột \(A\) phụ thuộc | Ma trận \(A^TA\) suy biến | Kiểm tra hạng hoặc dùng QR/SVD |
| Nhầm phần dư bình phương tối thiểu với vectơ không | Hệ \(Ax=b\) có thể không có nghiệm chính xác | Phần dư chỉ cần trực giao với không gian cột của \(A\) |
| Coi hai vectơ trực giao là hai biến ngẫu nhiên độc lập | Trực giao là tính chất đại số/hình học | Phân biệt tích vô hướng với độc lập xác suất |
| Bỏ qua sai số số học trong Gram–Schmidt cổ điển | Các vectơ tính được có thể mất tính trực giao do làm tròn | Dùng modified Gram–Schmidt hoặc Householder khi cần ổn định số |

## 16. Bài tập tự kiểm tra

**Câu 1.** Định nghĩa hai vectơ trực giao bằng tích vô hướng.

**Câu 2.** Kiểm tra \(u=(2,1)\) và \(v=(1,-2)\) có trực giao không.

**Câu 3.** Phân biệt hệ trực giao và hệ trực chuẩn.

**Câu 4.** Tính phép chiếu của \(v=(3,4)\) lên đường thẳng sinh bởi \(u=(1,0)\).

**Câu 5.** Cho \(q_1,q_2\) là cơ sở trực chuẩn của \(W\). Viết công thức chiếu \(v\) lên \(W\).

**Câu 6.** Nêu hai tính chất đại số của ma trận chiếu trực giao \(P\).

**Câu 7.** Cho \(a_1=(1,1)\), \(a_2=(1,0)\). Tính hệ trực chuẩn bằng Gram–Schmidt.

**Câu 8.** Vì sao phần dư trong bài toán bình phương tối thiểu trực giao với mọi cột của \(A\)?

### Gợi ý đáp án

1. \(u\perp v\) khi \(u\cdot v=0\).
2. \(u\cdot v=2-2=0\), nên trực giao.
3. Hệ trực giao có các vectơ đôi một trực giao; hệ trực chuẩn còn yêu cầu mỗi vectơ có chuẩn 1.
4. \(\operatorname{proj}_u(v)=(v\cdot u)/(u\cdot u)\,u=(3,0)\).
5. \(\operatorname{proj}_W(v)=(v\cdot q_1)q_1+(v\cdot q_2)q_2\).
6. \(P^T=P\) và \(P^2=P\).
7. \(q_1=(1,1)/\sqrt2\), \(q_2=(1,-1)/\sqrt2\).
8. Tại nghiệm tối ưu, phần dư \(r=b-A\widehat x\) vuông góc với không gian cột; tương đương \(A^Tr=0\), là điều kiện tối ưu của bình phương tối thiểu.

## Kết luận

Hai vectơ trực giao khi tích vô hướng bằng 0; một hệ trực chuẩn gồm các vectơ đôi một trực giao và đều có độ dài 1. Phép chiếu trực giao tách một vectơ thành thành phần thuộc không gian con và phần dư vuông góc với không gian đó; thành phần chiếu là điểm gần nhất trong không gian con theo chuẩn Euclid. Khi cơ sở trực chuẩn, phép chiếu có công thức tổng hệ số và ma trận \(P=QQ^T\), thỏa \(P^T=P\) và \(P^2=P\). Gram–Schmidt tạo cơ sở trực chuẩn, còn các tính chất chiếu giải thích phương trình chuẩn và nghiệm bình phương tối thiểu. Đây là những công cụ cốt lõi trong đại số tuyến tính, xử lý dữ liệu và tính toán khoa học.
