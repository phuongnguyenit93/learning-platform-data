# Không gian con và cách kiểm tra

## 1. Không gian con là gì?

Cho \(V\) là một không gian vectơ trên trường \(\mathbb F\), chẳng hạn \(\mathbb R\) hoặc \(\mathbb C\). Một tập con \(W\subseteq V\) được gọi là **không gian con** của \(V\) nếu bản thân \(W\), với phép cộng vectơ và phép nhân vô hướng kế thừa từ \(V\), cũng là một không gian vectơ.

Ký hiệu \(W\le V\) thường được dùng để chỉ \(W\) là không gian con của \(V\).

Một không gian con phải giữ nguyên các quy tắc đại số của không gian chứa. Ta không được tự định nghĩa phép cộng hoặc phép nhân vô hướng mới khi kiểm tra một tập con có phải không gian con hay không.

Các ví dụ quen thuộc:

- \(\{0\}\), chỉ gồm vectơ không, luôn là một không gian con.
- Toàn bộ \(V\) là một không gian con của chính nó.
- Trong \(\mathbb R^2\), mọi đường thẳng đi qua gốc tọa độ là một không gian con.
- Trong \(\mathbb R^3\), mọi mặt phẳng đi qua gốc tọa độ là một không gian con.

Một đường thẳng hoặc mặt phẳng không đi qua gốc tọa độ thường không phải không gian con, vì nó không chứa vectơ không.

## 2. Tiêu chuẩn kiểm tra không gian con

Để kiểm tra \(W\subseteq V\) có phải không gian con hay không, ta dùng tiêu chuẩn sau.

**Định lý tiêu chuẩn không gian con.** Tập \(W\) là không gian con của \(V\) khi và chỉ khi:

1. \(W\) không rỗng.
2. Với mọi \(u,v\in W\) và mọi \(\alpha,\beta\in\mathbb F\), ta có
   \[
   \boxed{\alpha u+\beta v\in W.}
   \]

Điều kiện thứ hai được gọi là **đóng dưới tổ hợp tuyến tính**.

Tiêu chuẩn này gói các yêu cầu về vectơ không, phép cộng và phép nhân vô hướng vào một điều kiện duy nhất.

### 2.1. Vì sao tiêu chuẩn này đúng?

Nếu \(W\) là không gian con, thì \(W\) không rỗng. Với \(u,v\in W\), do đóng dưới phép nhân vô hướng, \(\alpha u,\beta v\in W\); do đóng dưới phép cộng, \(\alpha u+\beta v\in W\).

Ngược lại, giả sử \(W\) không rỗng và đóng dưới tổ hợp tuyến tính. Chọn \(u\in W\). Lấy \(\alpha=\beta=0\), ta được

\[
0u+0u=0\in W.
\]

Với \(u,v\in W\), chọn \(\alpha=\beta=1\), suy ra \(u+v\in W\). Với \(u\in W\) và \(c\in\mathbb F\), chọn \(\alpha=c,\beta=0\), suy ra \(cu\in W\). Đặc biệt, chọn \(c=-1\) ta có \(-u\in W\).

Các phép toán trên \(W\) kế thừa từ \(V\), nên các tính chất kết hợp, giao hoán và phân phối đã đúng trong \(V\) cũng đúng khi giới hạn trên \(W\). Vì \(W\) chứa vectơ không và đóng dưới các phép toán cần thiết, \(W\) là một không gian vectơ, tức là không gian con của \(V\).

### 2.2. Cách kiểm tra thực hành

Khi đề bài cho một tập \(W\) bằng điều kiện hoặc phương trình, có thể làm theo thứ tự:

1. Xác định không gian chứa \(V\) và trường vô hướng \(\mathbb F\).
2. Kiểm tra \(W\) có chứa vectơ không hay không. Nếu không chứa, kết luận ngay \(W\) không phải không gian con.
3. Lấy hai vectơ tùy ý \(u,v\in W\).
4. Lấy hai vô hướng tùy ý \(\alpha,\beta\in\mathbb F\).
5. Thay \(\alpha u+\beta v\) vào điều kiện mô tả \(W\), rồi chứng minh nó vẫn thuộc \(W\).
6. Kết luận theo tiêu chuẩn không gian con.

Ở bước 2, kiểm tra \(0\in W\) là một cách loại nhanh. Tuy nhiên, chỉ chứa vectơ không chưa đủ để kết luận là không gian con; vẫn phải kiểm tra tính đóng.

## 3. Ví dụ: đường thẳng và mặt phẳng trong không gian tọa độ

### 3.1. Đường thẳng đi qua gốc tọa độ

Xét tập

\[
W=\{(x,y)\in\mathbb R^2:y=2x\}.
\]

Lấy \(u=(x_1,2x_1)\) và \(v=(x_2,2x_2)\) thuộc \(W\). Với \(\alpha,\beta\in\mathbb R\),

\[
\begin{aligned}
\alpha u+\beta v
&=(\alpha x_1+\beta x_2,\,
2\alpha x_1+2\beta x_2)\\
&=(t,2t),
\end{aligned}
\]

trong đó \(t=\alpha x_1+\beta x_2\). Vectơ mới vẫn thỏa mãn \(y=2x\), nên thuộc \(W\). Tập cũng chứa \((0,0)\). Do đó \(W\) là không gian con của \(\mathbb R^2\).

Ta có thể viết

\[
W=\{t(1,2):t\in\mathbb R\}
=\operatorname{span}\{(1,2)\}.
\]

Nó là một không gian con một chiều.

### 3.2. Mặt phẳng đi qua gốc tọa độ

Xét

\[
W=\{(x,y,z)\in\mathbb R^3:x+2y-z=0\}.
\]

Lấy \(u=(x_1,y_1,z_1)\) và \(v=(x_2,y_2,z_2)\) thuộc \(W\). Khi đó

\[
x_1+2y_1-z_1=0,\qquad
x_2+2y_2-z_2=0.
\]

Với \(\alpha,\beta\in\mathbb R\), ta có

\[
\begin{aligned}
&(\alpha x_1+\beta x_2)
+2(\alpha y_1+\beta y_2)
-(\alpha z_1+\beta z_2)\\
&=\alpha(x_1+2y_1-z_1)
+\beta(x_2+2y_2-z_2)\\
&=0.
\end{aligned}
\]

Vậy tổ hợp tuyến tính vẫn thuộc \(W\), và \(W\) là không gian con.

Giải phương trình theo \(z\), ta có \(z=x+2y\). Do đó

\[
\begin{aligned}
(x,y,z)
&=(x,y,x+2y)\\
&=x(1,0,1)+y(0,1,2).
\end{aligned}
\]

Suy ra

\[
W=\operatorname{span}\{(1,0,1),(0,1,2)\}.
\]

Hai vectơ sinh độc lập tuyến tính, nên chúng tạo thành một cơ sở của \(W\). Vì vậy \(\dim W=2\), đúng với việc \(W\) là một mặt phẳng qua gốc trong \(\mathbb R^3\).

## 4. Phản ví dụ: các tập không phải không gian con

Để chứng minh một tập không phải không gian con, chỉ cần chỉ ra một điều kiện bắt buộc bị vi phạm. Thường cách nhanh nhất là kiểm tra vectơ không hoặc tìm một cặp vectơ có tổng không thuộc tập.

### 4.1. Đường thẳng không đi qua gốc

Xét

\[
S=\{(x,y)\in\mathbb R^2:y=2x+1\}.
\]

Vectơ không \((0,0)\) không thuộc \(S\), vì \(0\ne2\cdot0+1\). Do đó \(S\) không phải không gian con.

Đây là một đường thẳng affine. Nó có thể là tập nghiệm của một phương trình tuyến tính không thuần nhất, nhưng không phải không gian con.

### 4.2. Tập nghiệm của phương trình không thuần nhất

Xét

\[
S=\{(x,y)\in\mathbb R^2:2x-y=3\}.
\]

Tại \((0,0)\), vế trái bằng 0 chứ không bằng 3. Vì \(0\notin S\), tập nghiệm không là không gian con.

Ngược lại, nếu phương trình là \(2x-y=0\), tập nghiệm chứa vectơ không và đóng dưới tổ hợp tuyến tính, nên là không gian con.

### 4.3. Tập có chứa vectơ không nhưng không đóng dưới phép cộng

Xét tập hai trục tọa độ trong \(\mathbb R^2\):

\[
S=\{(x,y)\in\mathbb R^2:xy=0\}.
\]

Tập này chứa \((0,0)\), đồng thời chứa \(u=(1,0)\) và \(v=(0,1)\). Nhưng

\[
u+v=(1,1)
\]

không thuộc \(S\), vì \(1\cdot1\ne0\). Vậy \(S\) không phải không gian con.

Ví dụ này cho thấy điều kiện chứa vectơ không chỉ là điều kiện cần, không phải điều kiện đủ.

### 4.4. Không đóng dưới phép nhân vô hướng

Xét nửa mặt phẳng

\[
S=\{(x,y)\in\mathbb R^2:y\ge0\}.
\]

Tập này chứa vectơ không và đóng dưới phép cộng. Tuy nhiên, \(u=(0,1)\in S\), còn \(-1\cdot u=(0,-1)\notin S\). Vì vậy, \(S\) không phải không gian con.

Không gian con phải đóng dưới mọi vô hướng trong trường, bao gồm cả các số âm.

## 5. Tập nghiệm của hệ phương trình tuyến tính

Một nguồn quan trọng tạo ra không gian con là hệ phương trình tuyến tính thuần nhất.

Cho ma trận \(A\in\mathbb R^{m\times n}\). Xét tập nghiệm

\[
W=\{x\in\mathbb R^n:Ax=0\}.
\]

Tập này được gọi là **không gian nghiệm** hoặc **kernel (hạt nhân)** của phép biến đổi \(x\mapsto Ax\).

Nếu \(u,v\in W\), thì \(Au=0\) và \(Av=0\). Với \(\alpha,\beta\in\mathbb R\),

\[
A(\alpha u+\beta v)
=\alpha Au+\beta Av
=0.
\]

Vậy \(\alpha u+\beta v\in W\), nên \(W\) là không gian con của \(\mathbb R^n\).

### 5.1. Ví dụ giải hệ thuần nhất

Xét hệ

\[
\begin{cases}
x+2y-z=0,\\
2x+4y-2z=0.
\end{cases}
\]

Phương trình thứ hai là bội của phương trình thứ nhất, nên hệ chỉ có một điều kiện độc lập:

\[
z=x+2y.
\]

Mọi nghiệm có dạng

\[
(x,y,z)=x(1,0,1)+y(0,1,2).
\]

Do đó không gian nghiệm là

\[
W=\operatorname{span}\{(1,0,1),(0,1,2)\}.
\]

Nó có số chiều 2.

### 5.2. Hệ không thuần nhất

Nếu thay \(Ax=0\) bằng

\[
Ax=b,\qquad b\ne0,
\]

tập nghiệm (nếu không rỗng) nói chung không phải không gian con vì không chứa vectơ không. Nếu \(x_0\) là một nghiệm riêng, mọi nghiệm có dạng

\[
x=x_0+v,\qquad v\in\ker A.
\]

Vì vậy, tập nghiệm của hệ không thuần nhất là một tập affine song song với không gian con \(\ker A\), chứ không phải chính không gian con đó.

## 6. Không gian sinh (span)

Cho các vectơ \(v_1,\ldots,v_k\in V\). **Không gian sinh** của chúng là tập mọi tổ hợp tuyến tính:

\[
\boxed{
\operatorname{span}\{v_1,\ldots,v_k\}
=
\left\{
\sum_{i=1}^{k}a_iv_i:
a_i\in\mathbb F
\right\}.
}
\]

Không gian sinh luôn là một không gian con của \(V\). Nó là không gian con nhỏ nhất chứa tất cả các vectơ \(v_1,\ldots,v_k\).

Nếu \(W\) là một không gian con và chứa các vectơ \(v_1,\ldots,v_k\), thì mọi tổ hợp tuyến tính của chúng cũng thuộc \(W\). Do đó

\[
\operatorname{span}\{v_1,\ldots,v_k\}\subseteq W.
\]

### 6.1. Ví dụ trong \(\mathbb R^3\)

Cho

\[
v_1=(1,1,0),\qquad v_2=(0,1,1).
\]

Không gian sinh là

\[
W=\{a(1,1,0)+b(0,1,1):a,b\in\mathbb R\}.
\]

Viết theo tọa độ:

\[
W=\{(a,a+b,b):a,b\in\mathbb R\}.
\]

Nếu đặt \((x,y,z)=(a,a+b,b)\), ta có \(y=x+z\). Vì vậy,

\[
W=\{(x,y,z)\in\mathbb R^3:y-x-z=0\}.
\]

Không gian sinh của hai vectơ này là một mặt phẳng qua gốc.

### 6.2. Cách nhận diện từ các vectơ sinh

Nếu đề bài cho \(W\) dưới dạng span, ta không cần kiểm tra lại từng phép đóng: theo định nghĩa, span luôn là không gian con.

Để tìm số chiều, ta kiểm tra các vectơ sinh có độc lập tuyến tính hay không. Nếu các vectơ sinh phụ thuộc, có thể loại bớt những vectơ thừa mà vẫn giữ nguyên không gian.

## 7. Kernel và image của ánh xạ tuyến tính

Cho \(T:V\to U\) là ánh xạ tuyến tính, nghĩa là

\[
T(\alpha u+\beta v)
=\alpha T(u)+\beta T(v).
\]

Hai tập quan trọng liên quan đến \(T\) là:

- **Kernel**:
  \[
  \ker T=\{v\in V:T(v)=0\}.
  \]
- **Image**:
  \[
  \operatorname{im}T=\{T(v):v\in V\}\subseteq U.
  \]

Cả hai đều là không gian con:

- Nếu \(u,v\in\ker T\), thì
  \[
  T(\alpha u+\beta v)
  =\alpha T(u)+\beta T(v)=0.
  \]
  Do đó \(\alpha u+\beta v\in\ker T\).
- Nếu \(y_1=T(u)\) và \(y_2=T(v)\) thuộc \(\operatorname{im}T\), thì
  \[
  \alpha y_1+\beta y_2
  =\alpha T(u)+\beta T(v)
  =T(\alpha u+\beta v),
  \]
  nên tổ hợp đó vẫn thuộc \(\operatorname{im}T\).

Kernel là không gian con của miền xác định \(V\); image là không gian con của miền giá trị \(U\). Cần chú ý chúng nằm trong hai không gian khác nhau.

Với ánh xạ tuyến tính được biểu diễn bởi ma trận \(A\), ta có

\[
\ker T=\{x:Ax=0\},\qquad
\operatorname{im}T=\{Ax:x\in\mathbb R^n\}.
\]

Kernel là không gian nghiệm của hệ thuần nhất; image là không gian cột của ma trận.

## 8. Giao, tổng và hợp của các không gian con

Cho \(U,W\) là hai không gian con của cùng một không gian vectơ \(V\).

### 8.1. Giao luôn là không gian con

Tập giao

\[
U\cap W=\{v:v\in U\text{ và }v\in W\}
\]

luôn là không gian con. Thật vậy, cả \(U\) và \(W\) đều chứa vectơ không. Nếu \(u,v\in U\cap W\), thì chúng thuộc cả \(U\) lẫn \(W\). Vì mỗi tập đóng dưới tổ hợp tuyến tính, \(\alpha u+\beta v\) cũng thuộc cả hai tập, nên thuộc giao.

Lập luận này mở rộng cho giao của bất kỳ họ không gian con nào.

### 8.2. Tổng của hai không gian con

Tổng của \(U\) và \(W\) được định nghĩa bởi

\[
\boxed{
U+W=\{u+w:u\in U,\ w\in W\}.
}
\]

Đây cũng là một không gian con. Nó là không gian con nhỏ nhất chứa cả \(U\) và \(W\).

Ví dụ, trong \(\mathbb R^3\), nếu \(U\) là trục \(x\) và \(W\) là trục \(y\), thì \(U+W\) là mặt phẳng \(xy\).

### 8.3. Hợp không nhất thiết là không gian con

Hợp \(U\cup W\) nói chung không phải không gian con. Chẳng hạn, lấy hai trục tọa độ:

\[
U=\{(x,0):x\in\mathbb R\},\qquad
W=\{(0,y):y\in\mathbb R\}.
\]

Ta có \((1,0)\in U\) và \((0,1)\in W\), nhưng tổng \((1,1)\notin U\cup W\). Vì vậy hợp không đóng dưới phép cộng.

Với hai không gian con, có một tiêu chuẩn chính xác:

\[
\boxed{
U\cup W\text{ là không gian con}
\iff U\subseteq W\text{ hoặc }W\subseteq U.
}
\]

Nếu một trong hai chứa tập còn lại, hợp chính là không gian con lớn hơn. Nếu không tập nào chứa tập kia, chọn \(u\in U\setminus W\) và \(w\in W\setminus U\). Nếu \(u+w\in U\), thì \(w=(u+w)-u\in U\), mâu thuẫn. Nếu \(u+w\in W\), thì \(u=(u+w)-w\in W\), cũng mâu thuẫn. Vì thế hợp không đóng dưới phép cộng.

## 9. Không gian con và số chiều

Nếu \(V\) hữu hạn chiều và \(W\le V\), thì

\[
\boxed{\dim W\le\dim V.}
\]

Nếu \(\dim W=\dim V\), ta có \(W=V\). Điều này là một cách hữu ích để chứng minh hai không gian con bằng nhau: chứng minh \(W\subseteq U\), rồi chứng minh \(\dim W=\dim U\).

Với hai không gian con hữu hạn chiều, công thức số chiều của tổng là

\[
\boxed{
\dim(U+W)
=\dim U+\dim W-\dim(U\cap W).
}
\]

Công thức này điều chỉnh phần giao bị đếm hai lần khi cộng số chiều của \(U\) và \(W\).

Ví dụ, trong \(\mathbb R^3\), hai mặt phẳng qua gốc khác nhau có giao là một đường thẳng qua gốc. Do đó:

\[
\dim(U+W)=2+2-1=3,
\]

nên tổng của chúng là toàn bộ \(\mathbb R^3\).

## 10. Quy trình giải bài toán không gian con

Khi gặp một tập con được mô tả bằng phương trình, tham số hoặc các vectơ sinh, hãy chọn cách kiểm tra phù hợp:

| Dạng mô tả | Cách làm |
|---|---|
| Tập được cho bằng điều kiện/phương trình | Kiểm tra vectơ không và đóng dưới tổ hợp tuyến tính |
| Tập được cho bằng span | Kết luận ngay là không gian con |
| Tập nghiệm \(Ax=0\) | Nhận ra đây là kernel, nên là không gian con |
| Tập nghiệm \(Ax=b\), \(b\ne0\) | Kiểm tra vectơ không; nếu có nghiệm thì thường là tập affine |
| Kernel hoặc image của ánh xạ tuyến tính | Dùng tính tuyến tính của ánh xạ để chứng minh đóng |
| Giao hoặc tổng các không gian con | Dùng định nghĩa và tính đóng |
| Hợp hai không gian con | Chỉ là không gian con khi một tập chứa tập kia |

Một lời giải chặt chẽ nên nêu rõ không gian chứa, trường vô hướng và lý do tập đang xét thỏa mãn hoặc vi phạm tiêu chuẩn.

## 11. Những nhầm lẫn thường gặp

- **Chỉ kiểm tra chứa vectơ không:** đây là điều kiện cần, chưa đủ. Cần kiểm tra tính đóng dưới tổ hợp tuyến tính.
- **Nhầm đường thẳng affine với không gian con:** đường thẳng không đi qua gốc không chứa vectơ không.
- **Quên vô hướng âm:** tập có thể đóng dưới phép cộng nhưng không đóng dưới phép nhân với mọi số thực.
- **Nhầm phương trình thuần nhất và không thuần nhất:** tập nghiệm \(Ax=0\) là không gian con; tập nghiệm \(Ax=b\) với \(b\ne0\), nếu không rỗng, là tập affine.
- **Cho rằng hợp của hai không gian con luôn là không gian con:** hợp chỉ là không gian con khi một không gian chứa không gian còn lại.
- **Nhầm kernel và image:** kernel nằm trong miền xác định; image nằm trong miền giá trị.
- **Kiểm tra từng vectơ sinh thay vì nhận ra span:** mọi span đều là không gian con theo định nghĩa.

## 12. Bài tập tự kiểm tra

**Bài 1.** Xét \(W=\{(x,y,z)\in\mathbb R^3:x-y+2z=0\}\). Chứng minh \(W\) là không gian con và tìm một tập vectơ sinh.

**Bài 2.** Xét \(S=\{(x,y)\in\mathbb R^2:x+y=1\}\). Giải thích vì sao \(S\) không phải không gian con.

**Bài 3.** Xét \(S=\{(x,y)\in\mathbb R^2:xy=0\}\). Tập này chứa vectơ không; hãy tìm hai vectơ chứng minh \(S\) không đóng dưới phép cộng.

**Bài 4.** Cho \(A\) là ma trận \(m\times n\). Chứng minh tập nghiệm của \(Ax=0\) là không gian con của \(\mathbb R^n\).

**Bài 5.** Cho \(U,W\) là hai không gian con của \(V\). Chứng minh \(U\cap W\) và \(U+W\) là không gian con.

**Bài 6.** Hai không gian con \(U,W\) đều có số chiều 2 và \(\dim(U\cap W)=1\). Tính \(\dim(U+W)\).

**Bài 7.** Một tập \(S\subseteq\mathbb R^2\) chứa \((0,0)\), đóng dưới phép cộng nhưng không đóng dưới phép nhân vô hướng. Có thể kết luận \(S\) là không gian con không? Giải thích.

**Đáp án kiểm tra:**

- Bài 1: Phương trình thuần nhất tuyến tính nên tập nghiệm là không gian con. Giải \(y=x+2z\), ta được
  \[
  (x,y,z)=x(1,1,0)+z(0,2,1),
  \]
  nên \(W=\operatorname{span}\{(1,1,0),(0,2,1)\}\).

- Bài 2: \((0,0)\notin S\), vì \(0+0\ne1\). Do đó \(S\) không phải không gian con.

- Bài 3: Chọn \(u=(1,0)\), \(v=(0,1)\). Cả hai thuộc \(S\), nhưng \(u+v=(1,1)\notin S\).

- Bài 4: Nếu \(Au=Av=0\), thì với mọi \(\alpha,\beta\),
  \[
  A(\alpha u+\beta v)=\alpha Au+\beta Av=0.
  \]
  Tập nghiệm chứa vectơ không và đóng dưới tổ hợp tuyến tính.

- Bài 5: Giao chứa vectơ không và đóng vì cả hai tập đều đóng. Tổng chứa vectơ không; nếu \(x=u_1+w_1\), \(y=u_2+w_2\), thì
  \[
  \alpha x+\beta y
  =(\alpha u_1+\beta u_2)+(\alpha w_1+\beta w_2)\in U+W.
  \]

- Bài 6:
  \[
  \dim(U+W)=2+2-1=3.
  \]

- Bài 7: Không. Điều kiện đóng dưới phép nhân vô hướng với mọi vô hướng là bắt buộc; chỉ chứa vectơ không và đóng dưới phép cộng vẫn chưa đủ.

Một tập con là không gian con khi nó giữ được cấu trúc tuyến tính của không gian chứa: có vectơ không và đóng dưới mọi tổ hợp tuyến tính. Tiêu chuẩn này giúp kiểm tra nhanh các đường thẳng, mặt phẳng, tập nghiệm hệ thuần nhất, span, kernel, image và các phép toán giữa những không gian con.
