# Trực giao, trực chuẩn và phép chiếu

Trong một không gian vectơ, cơ sở cho phép biểu diễn mỗi vectơ bằng một bộ hệ số. Khi thêm một cách đo độ dài và góc, ta có thể chọn những hướng vuông góc, lấy tọa độ bằng tích trong và tìm vectơ gần một không gian con nhất.

**Trực giao**, **trực chuẩn** và **phép chiếu trực giao** kết nối cấu trúc tuyến tính với hình học. Chúng là nền tảng cho xấp xỉ bình phương tối thiểu, tách tín hiệu thành các thành phần và nhiều thuật toán biến đổi dữ liệu. Điểm quan trọng là phân biệt một cơ sở bất kỳ với cơ sở trực chuẩn, và phân biệt phép chiếu trực giao với một phép chiếu theo hướng khác.

## 1. Tích trong và chuẩn Euclid

Trong \(\mathbb R^n\), tích trong chuẩn của u và v là:

\[
\boxed{\langle u,v\rangle=u^{\mathsf T}v
=\sum_{i=1}^{n}u_iv_i.}
\]

Nó thỏa:

- Đối xứng: \(\langle u,v\rangle=\langle v,u\rangle\).
- Tuyến tính theo mỗi đối số trên trường thực.
- Xác định dương: \(\langle v,v\rangle\ge0\), bằng 0 đúng khi v bằng vectơ không.

Chuẩn Euclid được xác định bởi:

\[
\boxed{\|v\|=\sqrt{\langle v,v\rangle}.}
\]

Khoảng cách giữa hai vectơ là \(\|u-v\|\). Trong bài, các phép trực giao và chiếu ma trận được xét theo tích trong chuẩn này, trừ khi nêu rõ tích trong khác.

Những kết quả hình học tương tự còn đúng trong các không gian tích trong thực khác. Tuy nhiên, chỉ một cấu trúc không gian vectơ chưa tự chọn sẵn tích trong, độ dài hoặc góc.

## 2. Trực giao

Hai vectơ u, v trực giao nếu:

\[
\boxed{\langle u,v\rangle=0.}
\]

Ký hiệu \(u\perp v\). Với hai vectơ khác 0 trong hình học Euclid, điều này tương ứng góc vuông. Vectơ không trực giao với mọi vectơ theo định nghĩa tích trong, dù không có một hướng để gán góc thông thường.

Ví dụ:

\[
u=(1,2),\qquad v=(2,-1)
\]

có tích trong \(2-2=0\), nên trực giao.

Một hệ trực giao là hệ mà mọi cặp vectơ khác vị trí có tích trong bằng 0. Để dùng nó làm hệ độc lập hay cơ sở, cần loại vectơ không.

### 2.1. Hệ trực giao gồm các vectơ khác 0 thì độc lập

Giả sử \(v_1,\ldots,v_k\) trực giao đôi một, mỗi vectơ khác 0, và:

\[
\sum_i a_iv_i=0.
\]

Lấy tích trong với \(v_j\):

\[
\sum_i a_i\langle v_i,v_j\rangle
=a_j\|v_j\|^2=0.
\]

Vì \(\|v_j\|^2>0\), suy ra \(a_j=0\). Điều này đúng với mọi j, nên hệ độc lập.

Điều kiện khác 0 là thiết yếu: hệ chứa vectơ không không thể độc lập.

### 2.2. Định lý Pythagoras

Nếu \(u\perp v\):

\[
\begin{aligned}
\|u+v\|^2
&=\langle u+v,u+v\rangle\\
&=\|u\|^2+2\langle u,v\rangle+\|v\|^2\\
&=\|u\|^2+\|v\|^2.
\end{aligned}
\]

Tương tự, bình phương chuẩn của tổng hữu hạn các vectơ trực giao bằng tổng bình phương chuẩn từng vectơ.

## 3. Trực chuẩn

Một hệ \(q_1,\ldots,q_k\) là **trực chuẩn** nếu:

\[
\boxed{\langle q_i,q_j\rangle=
\begin{cases}1,&i=j,\\0,&i\ne j.\end{cases}}
\]

Nghĩa là các vectơ trực giao đôi một và mỗi vectơ có chuẩn bằng 1.

Một vectơ khác 0 có thể được chuẩn hóa:

\[
q=\frac v{\|v\|}.
\]

Không thể chuẩn hóa vectơ không bằng công thức này vì mẫu số bằng 0. Chuẩn hóa riêng từng vectơ cũng không tự làm một hệ trở nên trực giao; nó chỉ đổi độ dài, không tự loại các góc không vuông giữa các hướng.

Ví dụ:

\[
q_1=\frac1{\sqrt2}(1,1),
\qquad q_2=\frac1{\sqrt2}(1,-1)
\]

tạo một cơ sở trực chuẩn của \(\mathbb R^2\). Hai vectơ \((1,1),(1,-1)\) trước khi chia cho \(\sqrt2\) là trực giao nhưng chưa trực chuẩn.

## 4. Tọa độ theo một hệ trực giao

Giả sử \(b_1,\ldots,b_k\) là cơ sở trực giao của không gian con W và:

\[
w=\sum_i c_ib_i.
\]

Lấy tích trong với \(b_j\):

\[
\langle w,b_j\rangle=c_j\|b_j\|^2.
\]

Vì vậy:

\[
\boxed{c_j=\frac{\langle w,b_j\rangle}{\|b_j\|^2}.}
\]

Nếu cơ sở trực chuẩn, mẫu số bằng 1:

\[
\boxed{w=\sum_i\langle w,q_i\rangle q_i.}
\]

Tọa độ được đọc trực tiếp bằng tích trong, không cần giải một hệ tuyến tính tổng quát cho mỗi w.

Với cơ sở trực chuẩn của toàn \(\mathbb R^n\), Pythagoras cho đồng nhất thức Parseval:

\[
\boxed{\|w\|^2=\sum_{i=1}^{n}|\langle w,q_i\rangle|^2.}
\]

Tổng bình phương tọa độ bằng bình phương chuẩn nhờ tính trực chuẩn. Không được sử dụng nguyên công thức này với một cơ sở bất kỳ chỉ vì các hệ số đều được gọi là tọa độ.

## 5. Chiếu trực giao lên một đường qua gốc

Cho u khác 0 và đường thẳng:

\[
L=\operatorname{span}(u).
\]

Ta muốn tách v thành:

\[
v=p+r,
\]

với p thuộc L và \(r\perp u\). Viết \(p=cu\), điều kiện dư trực giao cho:

\[
0=\langle v-cu,u\rangle
=\langle v,u\rangle-c\|u\|^2.
\]

Do đó:

\[
\boxed{\operatorname{proj}_L(v)
=\frac{\langle v,u\rangle}{\langle u,u\rangle}u.}
\]

Công thức không phụ thuộc việc chọn u hay một bội khác 0 của u để sinh cùng đường. Hệ số trước u có thể đổi theo cách chọn vectơ sinh, nhưng vectơ chiếu p giữ nguyên.

### 5.1. Ví dụ số

Cho \(v=(3,1)\), \(u=(1,2)\). Ta có:

\[
\langle v,u\rangle=5,
\qquad\langle u,u\rangle=5.
\]

Vì vậy:

\[
p=(1,2),\qquad r=v-p=(2,-1).
\]

Kiểm tra \(\langle r,u\rangle=2-2=0\). Pythagoras cũng cho:

\[
\|v\|^2=10=5+5=\|p\|^2+\|r\|^2.
\]

Độ dài phần dư \(\|r\|=\sqrt5\) là khoảng cách từ v tới đường L.

## 6. Chiếu lên một không gian con

Cho W có cơ sở trực chuẩn \(q_1,\ldots,q_k\). Với v bất kỳ, đặt:

\[
\boxed{p=\sum_{i=1}^{k}\langle v,q_i\rangle q_i.}
\]

Rõ ràng p thuộc W. Với mỗi j:

\[
\begin{aligned}
\langle v-p,q_j\rangle
&=\langle v,q_j\rangle
-\sum_i\langle v,q_i\rangle\langle q_i,q_j\rangle\\
&=0.
\end{aligned}
\]

Do mọi vectơ của W là tổ hợp của các \(q_j\), phần dư \(r=v-p\) trực giao với **mọi vectơ trong W**, không chỉ những vectơ cơ sở.

Tập các vectơ trực giao với mọi phần tử W là phần bù trực giao:

\[
W^\perp=\{r:\langle r,w\rangle=0\text{ với mọi }w\in W\}.
\]

Ta có phân tích:

\[
\boxed{v=p+r,\qquad p\in W,\ r\in W^\perp.}
\]

Phân tích là duy nhất. Nếu \(v=p+r=p'+r'\), thì \(p-p'=r'-r\) vừa thuộc W vừa thuộc \(W^\perp\). Nó trực giao với chính nó, nên có chuẩn 0 và bằng 0. Do đó \(p=p'\), \(r=r'\).

Trong \(\mathbb R^n\), mọi không gian con đều có một cơ sở trực chuẩn, nên phép chiếu này tồn tại cho mọi v. Ta đang dùng phạm vi hữu hạn chiều; những kết luận tồn tại trong không gian vô hạn chiều cần thêm điều kiện thích hợp.

## 7. Phép chiếu là điểm gần nhất

Gọi p là phép chiếu trực giao của v lên W và \(r=v-p\). Với một vectơ tùy ý \(w\in W\):

\[
v-w=r+(p-w).
\]

Trong đó \(r\in W^\perp\), còn \(p-w\in W\), nên hai phần trực giao. Pythagoras cho:

\[
\boxed{\|v-w\|^2=\|v-p\|^2+\|p-w\|^2.}
\]

Vì số hạng cuối không âm:

\[
\|v-w\|\ge\|v-p\|.
\]

Dấu bằng chỉ xảy ra khi \(w=p\). Vậy p là vectơ duy nhất trong W gần v nhất theo khoảng cách Euclid.

Đây là đặc trưng tối ưu của phép chiếu: không chỉ đưa v về một điểm trong không gian con, nó giải bài toán xấp xỉ:

\[
\boxed{p=\operatorname*{arg\,min}_{w\in W}\|v-w\|^2.}
\]

Cách chứng minh còn cho một phương pháp kiểm tra kết quả. Chỉ cần p thuộc W và phần dư trực giao với W, tính gần nhất tự theo sau.

## 8. Ví dụ chiếu lên một mặt phẳng

Xét mặt phẳng:

\[
W=\{(x,y,z):x+y+z=0\}.
\]

Một cơ sở trực chuẩn là:

\[
q_1=\frac1{\sqrt2}(1,-1,0),
\qquad q_2=\frac1{\sqrt6}(1,1,-2).
\]

Hai vectơ thuộc W, có chuẩn 1 và tích trong bằng 0. Vì W có chiều 2, chúng là cơ sở.

Với \(v=(2,1,3)\):

\[
\langle v,q_1\rangle=\frac1{\sqrt2},
\qquad \langle v,q_2\rangle=-\frac3{\sqrt6}.
\]

Do đó:

\[
\begin{aligned}
p
&=\frac1{\sqrt2}q_1-\frac3{\sqrt6}q_2\\
&=(1/2,-1/2,0)+(-1/2,-1/2,1)\\
&=(0,-1,1).
\end{aligned}
\]

Phần dư là:

\[
r=(2,2,2),
\]

một bội của pháp tuyến \((1,1,1)\), nên trực giao mặt phẳng. Kiểm tra:

\[
\|v\|^2=14,
\quad\|p\|^2=2,
\quad\|r\|^2=12.
\]

Ta có đúng \(14=2+12\).

Cũng có thể lấy v trừ phép chiếu lên đường pháp tuyến:

\[
p=v-\frac{\langle v,n\rangle}{\langle n,n\rangle}n,
\qquad n=(1,1,1).
\]

Hai cách cùng biểu diễn một phân tích trực giao duy nhất.

## 9. Ma trận phép chiếu

Đặt Q là ma trận có các cột trực chuẩn \(q_1,\ldots,q_k\). Khi đó:

\[
Q^{\mathsf T}Q=I_k.
\]

Cột \(Q^{\mathsf T}v\) chứa các hệ số \(\langle v,q_i\rangle\), nên:

\[
\boxed{p=QQ^{\mathsf T}v.}
\]

Ma trận phép chiếu lên W là:

\[
\boxed{P=QQ^{\mathsf T}.}
\]

Nó có hai tính chất:

\[
\boxed{P^{\mathsf T}=P}
\]

và:

\[
\boxed{P^2=P.}
\]

Đối xứng đến từ chuyển vị tích; lũy đẳng đến từ:

\[
P^2=Q(Q^{\mathsf T}Q)Q^{\mathsf T}=QQ^{\mathsf T}=P.
\]

Chiếu một vectơ đã nằm trong W không đổi nó, nên chiếu lần nữa cũng không đổi kết quả.

Các không gian liên quan là:

\[
\operatorname{im}P=W,
\qquad\ker P=W^\perp.
\]

Trong \(\mathbb R^n\) với tích trong chuẩn, một ma trận đối xứng và lũy đẳng chính là ma trận chiếu trực giao lên ảnh của nó. Khi đó \(I-P\) chiếu trực giao lên phần bù trực giao.

### 9.1. Lũy đẳng riêng lẻ chưa đủ cho trực giao

Xét:

\[
A=\begin{pmatrix}1&1\\0&0\end{pmatrix}.
\]

Ta có \(A^2=A\), nhưng A không đối xứng. Nó gửi \((x,y)\) thành \((x+y,0)\), tức chiếu lên trục hoành theo một hướng nghiêng.

Với \(v=(0,1)\), ảnh là \((1,0)\), phần dư là \((-1,1)\), không trực giao trục hoành. Điểm gần v nhất trên trục hoành thực ra là \((0,0)\).

Vì vậy, “ma trận phép chiếu” theo nghĩa lũy đẳng cần được phân biệt với “ma trận phép chiếu trực giao”.

## 10. Khi các vectơ sinh chưa trực chuẩn

Nếu \(b_1,\ldots,b_k\) trực giao nhưng chưa chuẩn hóa:

\[
\boxed{\operatorname{proj}_W(v)
=\sum_i\frac{\langle v,b_i\rangle}{\|b_i\|^2}b_i.}
\]

Nếu chúng không trực giao, công thức tổng riêng từng hướng nói chung sai.

Ví dụ, \(b_1=(1,0)\), \(b_2=(1,1)\) sinh cả \(\mathbb R^2\), nên phép chiếu của \(v=(0,1)\) lên không gian sinh phải là chính v. Nhưng cộng hai phép chiếu đường riêng lẻ cho:

\[
0\cdot b_1+\frac12b_2=(1/2,1/2),
\]

không bằng v. Hai hướng không trực giao khiến các phần đóng góp chồng lấn.

### 10.1. Công thức với một cơ sở bất kỳ

Đặt A có các cột là một cơ sở của W, nên các cột độc lập. Tìm p bằng Ac sao cho phần dư trực giao từng cột:

\[
A^{\mathsf T}(v-Ac)=0.
\]

Ta được phương trình chuẩn:

\[
A^{\mathsf T}Ac=A^{\mathsf T}v.
\]

Vì cột A độc lập, \(A^{\mathsf T}A\) khả nghịch, nên:

\[
\boxed{p=A(A^{\mathsf T}A)^{-1}A^{\mathsf T}v.}
\]

Nếu A chính là Q trực chuẩn, công thức rút gọn về \(QQ^{\mathsf T}v\).

Nếu các cột A phụ thuộc, ma trận \(A^{\mathsf T}A\) không khả nghịch và không được dùng nguyên biểu thức nghịch đảo trên. Phép chiếu lên không gian cột vẫn duy nhất, nhưng có thể có nhiều cột hệ số tạo cùng p. Khi đó cần chọn cơ sở độc lập hoặc một công cụ khác phù hợp.

## 11. Tạo hệ trực chuẩn bằng Gram–Schmidt

Cho các vectơ độc lập \(a_1,\ldots,a_k\). Gram–Schmidt lần lượt bỏ những thành phần đã nằm trên các hướng trước đó rồi chuẩn hóa phần còn lại.

Đặt:

\[
u_1=a_1,
\qquad q_1=\frac{u_1}{\|u_1\|}.
\]

Ở bước j:

\[
\boxed{u_j=a_j-\sum_{i<j}\langle a_j,q_i\rangle q_i,}
\]

\[
\boxed{q_j=\frac{u_j}{\|u_j\|}.}
\]

Các tích trong với những \(q_i\) trước đó bằng 0 sau khi trừ, nên \(u_j\) trực giao mọi hướng đã tạo. Độc lập của đầu vào bảo đảm \(u_j\ne0\); nếu bằng 0 thì \(a_j\) đã nằm trong không gian sinh của các vectơ trước.

Hệ \(q_1,\ldots,q_k\) trực chuẩn và có cùng không gian sinh với hệ ban đầu. Mỗi bước chỉ lấy tổ hợp các vectơ đã có và có thể viết ngược \(a_j\) theo các q mới, nên không làm mất khả năng sinh.

### 11.1. Ví dụ trên mặt phẳng ở trên

Lấy:

\[
a_1=(1,-1,0),\qquad a_2=(1,0,-1).
\]

Bước đầu cho:

\[
q_1=(1,-1,0)/\sqrt2.
\]

Ta có \(\langle a_2,q_1\rangle=1/\sqrt2\), nên:

\[
u_2=a_2-\frac1{\sqrt2}q_1=(1/2,1/2,-1).
\]

Chuẩn của \(u_2\) bằng \(\sqrt6/2\). Sau chuẩn hóa:

\[
q_2=(1,1,-2)/\sqrt6.
\]

Đây chính là cơ sở trực chuẩn đã dùng để chiếu lên mặt phẳng \(x+y+z=0\).

### 11.2. Đầu vào phụ thuộc và tính toán gần đúng

Nếu chỉ cần cơ sở cho không gian sinh của một hệ có thể phụ thuộc, có thể bỏ vectơ có phần dư bằng 0 trong số học chính xác. Không được chia cho chuẩn 0.

Trong số dấu phẩy động, các hướng gần phụ thuộc có thể cho phần dư rất nhỏ. Việc chuẩn hóa phần dư đó có thể khuếch đại sai số; các thuật toán trực giao hóa dùng trong thực hành cần xét độ ổn định và dung sai. Một hệ tính được có các tích trong rất nhỏ là kết quả gần trực giao, không phải đẳng thức đại số chính xác do máy tự bảo đảm.

## 12. Phép chiếu và bài toán bình phương tối thiểu

Với dữ liệu hoặc tín hiệu v và không gian con W mô tả những mẫu có thể biểu diễn, phép chiếu tìm:

\[
p\in W\text{ sao cho }\|v-p\|^2\text{ nhỏ nhất}.
\]

Phần dư trực giao biểu diễn phần không thể được cải thiện bằng cách thêm một vectơ trong W. Nếu phần dư còn một thành phần theo W, dịch p theo thành phần đó sẽ giảm sai số, trái tính tối ưu.

### 12.1. Trung bình là phép chiếu lên các vectơ hằng

Cho v là cột n quan sát. Không gian các vectơ hằng là:

\[
W=\operatorname{span}(\mathbf 1),
\qquad\mathbf 1=(1,\ldots,1)^{\mathsf T}.
\]

Phép chiếu là:

\[
p=\frac{\mathbf 1^{\mathsf T}v}{n}\mathbf 1
=\bar v\mathbf 1.
\]

Phần dư là cột các độ lệch khỏi trung bình và thỏa:

\[
\mathbf 1^{\mathsf T}(v-p)=0.
\]

Nghĩa là tổng các độ lệch bằng 0. Trung bình vì thế là hằng số làm nhỏ nhất tổng bình phương sai lệch tới các quan sát.

### 12.2. Hồi quy tuyến tính

Nếu các cột ma trận A mô tả các thành phần được phép dùng để khớp dữ liệu, vectơ dự đoán Ac nằm trong không gian cột của A. Bình phương tối thiểu tìm phép chiếu trực giao của v lên không gian cột đó.

Các hệ số có thể không duy nhất khi cột A phụ thuộc, nhưng vectơ dự đoán tối ưu p vẫn duy nhất. Phân biệt hệ số và vectơ được khớp giúp hiểu tại sao dư thừa biểu diễn không nhất thiết tạo nhiều điểm gần nhất.

Nếu đổi thước đo sai số, chẳng hạn dùng một tích trong có trọng số, khái niệm trực giao và công thức chiếu cũng phải đổi tương ứng. Công thức theo tích trong Euclid không tự tối ưu cho mọi tiêu chí khác.

## 13. Phép chiếu trong không gian hàm

Trên các hàm thực liên tục trên \([0,1]\), có thể dùng tích trong:

\[
\langle f,g\rangle=\int_0^1f(t)g(t)\,dt.
\]

Xét không gian con các hàm hằng. Hàm \(q(t)=1\) có chuẩn 1 vì tích phân của 1 trên đoạn bằng 1.

Với \(f(t)=t\), hệ số chiếu lên q là:

\[
\langle f,q\rangle=\int_0^1t\,dt=\frac12.
\]

Phép chiếu là hàm hằng \(p(t)=1/2\). Phần dư có tích phân bằng 0:

\[
\int_0^1(t-1/2)\,dt=0.
\]

Sai số bình phương nhỏ nhất là:

\[
\int_0^1(t-1/2)^2\,dt=\frac1{12}.
\]

Pythagoras theo tích trong này cho:

\[
\int_0^1t^2\,dt
=\int_0^1(1/2)^2\,dt
+\int_0^1(t-1/2)^2\,dt,
\]

hay \(1/3=1/4+1/12\).

Ví dụ cho thấy các khái niệm không phụ thuộc việc vectơ được lưu bằng cột số hữu hạn. Cần có không gian, tích trong và một không gian con mục tiêu được xác định rõ.

## 14. Quy trình giải một bài phép chiếu

1. **Nêu tích trong:** chuẩn Euclid hay một cách đo khác?
2. **Xác định W:** đường, mặt phẳng hay không gian cột nào?
3. **Chọn biểu diễn thuận tiện:** cơ sở trực chuẩn, cơ sở trực giao hoặc cơ sở độc lập bất kỳ.
4. **Tính p theo công thức phù hợp:** không bỏ mẫu số của vectơ chưa chuẩn hóa.
5. **Kiểm tra p thuộc W.**
6. **Tính phần dư r bằng v-p và kiểm tra trực giao với cơ sở W.**
7. **Dùng Pythagoras hoặc đặc trưng điểm gần nhất để diễn giải sai số.**

Nếu có ma trận P, có thể kiểm tra thêm \(P^2=P\) và \(P^{\mathsf T}=P\) trong mô hình Euclid. Chỉ một trong hai tính chất chưa đủ để xác nhận toàn bộ ý nghĩa chiếu trực giao.

Khi đối tượng mục tiêu là một tập affine \(a+W\) không qua gốc, phép chiếu gần nhất có dạng:

\[
a+\operatorname{proj}_W(v-a).
\]

Không nên áp công thức không gian con trực tiếp mà bỏ phần tịnh tiến. Điều kiện phần dư trực giao với W vẫn thể hiện hướng có thể di chuyển trong tập affine.

## 15. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Gọi trực giao là trực chuẩn | Vectơ có thể chưa có chuẩn 1 | Kiểm tra cả độ dài và tích trong |
| Chuẩn hóa vectơ không | Chia cho 0 | Loại hoặc xử lý hướng phụ thuộc trước |
| Chỉ chuẩn hóa từng vectơ rồi coi hệ trực giao | Đổi độ dài không tự đổi góc | Trực giao hóa khi cần |
| Dùng \(\langle v,u\rangle u\) cho u chưa chuẩn hóa | Thiếu mẫu số \(\|u\|^2\) | Dùng công thức chiếu đường đầy đủ |
| Cộng các phép chiếu theo cơ sở không trực giao | Các hướng chồng lấn trong tích trong | Dùng Gram–Schmidt hoặc phương trình chuẩn |
| Coi mọi ma trận lũy đẳng là chiếu trực giao | Có thể là chiếu xiên | Kiểm tra thêm đối xứng theo tích trong chuẩn |
| Chỉ kiểm tra p thuộc W | Có nhiều điểm trong W không gần v nhất | Kiểm tra phần dư trực giao với W |
| Dùng nghịch đảo \(A^{\mathsf T}A\) khi cột A phụ thuộc | Ma trận không khả nghịch | Chọn cơ sở độc lập hoặc phương pháp phù hợp |
| Coi hệ số khớp không duy nhất là điểm chiếu không duy nhất | Dư thừa nằm ở tọa độ, không ở vectơ tối ưu | Phân biệt c với Ac |
| Đổi tiêu chí sai số mà giữ nguyên công thức chiếu | Hình học đã thay đổi | Xác định lại tích trong hoặc bài tối ưu |

## 16. Bài tập tự kiểm tra

### Bài 1: Trực giao hay trực chuẩn?

Hai vectơ \((2,0)\), \((0,3)\) có trực giao không? Có trực chuẩn không? Hãy chuẩn hóa chúng.

**Lời giải:** Chúng trực giao vì tích trong bằng 0, nhưng chuẩn lần lượt là 2 và 3 nên chưa trực chuẩn. Sau chuẩn hóa được \((1,0)\), \((0,1)\).

### Bài 2: Chiếu lên đường

Chiếu \(v=(4,2)\) lên đường sinh bởi \(u=(1,1)\).

**Lời giải:** Hệ số bằng \((4+2)/(1+1)=3\). Vectơ chiếu là \((3,3)\), phần dư \((1,-1)\) trực giao u.

### Bài 3: Chiếu lên trục

W là trục hoành trong \(\mathbb R^2\). Viết ma trận phép chiếu trực giao và kiểm tra lũy đẳng.

**Lời giải:**

\[
P=\begin{pmatrix}1&0\\0&0\end{pmatrix},
\qquad P^2=P.
\]

P cũng đối xứng; nó gửi \((x,y)\) thành \((x,0)\).

### Bài 4: Phần dư bằng 0

Nếu v đã nằm trong W, phép chiếu trực giao của v lên W và khoảng cách tới W là gì?

**Lời giải:** Phép chiếu bằng v, phần dư bằng 0 và khoảng cách bằng 0. Điều này cũng giải thích vì sao chiếu lần hai không đổi kết quả.

### Bài 5: Cơ sở chưa trực chuẩn

Q có các cột trực giao nhưng mỗi cột có chuẩn 2. Có thể dùng ngay \(QQ^{\mathsf T}\) làm ma trận chiếu trực giao lên không gian cột không?

**Lời giải:** Không. Cần chuẩn hóa các cột hoặc dùng \(Q(Q^{\mathsf T}Q)^{-1}Q^{\mathsf T}\). Trong trường hợp này \(Q^{\mathsf T}Q=4I\), nên ma trận chiếu là \((1/4)QQ^{\mathsf T}\).

### Bài 6: Điểm gần nhất

Đã tìm được p thuộc W và \(v-p\) trực giao mọi vectơ của W. Có cần thử thêm mọi w thuộc W để chứng minh p gần nhất không?

**Lời giải:** Không. Đẳng thức \(\|v-w\|^2=\|v-p\|^2+\|p-w\|^2\) chứng minh p là điểm gần nhất duy nhất.

## 17. Các điểm cần ghi nhớ

Trực giao nghĩa là tích trong bằng 0; trực chuẩn thêm yêu cầu mỗi vectơ có chuẩn 1. Một hệ trực chuẩn cho phép đọc tọa độ bằng tích trong và tách bình phương chuẩn thành tổng các đóng góp riêng.

Phép chiếu trực giao tách v thành phần trong W và phần dư thuộc \(W^\perp\). Tính trực giao của phần dư chứng minh phần trong W là vectơ gần v nhất duy nhất. Với cột trực chuẩn Q, ma trận chiếu là \(QQ^{\mathsf T}\), đối xứng và lũy đẳng.

Công thức phụ thuộc cơ sở và tích trong đã chọn. Dùng đúng điều kiện giúp nối hình học vectơ với bình phương tối thiểu, xử lý tín hiệu và các phép xấp xỉ dữ liệu một cách có thể kiểm tra.