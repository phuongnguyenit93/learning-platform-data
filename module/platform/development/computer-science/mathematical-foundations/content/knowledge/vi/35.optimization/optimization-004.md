# Tập lồi, tổ hợp lồi và hàm lồi

Tính lồi mô tả một dạng nhất quán khi pha trộn các phương án. Với một tập lồi, lấy trung bình có trọng số của những điểm hợp lệ vẫn tạo một điểm hợp lệ. Với một hàm lồi, giá trị tại điểm pha trộn không vượt trung bình có trọng số của các giá trị đầu mút.

Hai tính chất này tạo nền tảng cho tối ưu lồi: cực tiểu địa phương là toàn cục, tập nghiệm tối ưu có cấu trúc rõ ràng và một số điều kiện đạo hàm có thể trở thành chứng cứ tối ưu. Bài học giải thích các định nghĩa, chứng minh những hệ quả chính và nêu rõ các phép biến đổi nào bảo toàn tính lồi.

## 1. Đoạn thẳng giữa hai vectơ

Cho \(x,y\in\mathbb R^n\). Đoạn nối hai điểm là:

\[
[x,y]=\{(1-t)x+ty:0\le t\le1\}.
\]

Khi \(t=0\), ta được \(x\); khi \(t=1\), được \(y\); khi \(t=1/2\), được trung điểm. Các hệ số không âm và có tổng bằng 1.

Ví dụ với \(x=(0,0)\), \(y=(4,2)\), điểm ở \(t=1/4\) là \((1,1/2)\). Nếu \(t<0\) hoặc \(t>1\), điểm nằm trên phần kéo dài của đường thẳng, không nhất thiết thuộc đoạn.

Tập lồi được định nghĩa bằng việc chứa toàn bộ những đoạn này, không chỉ chứa đầu mút hoặc một vài trung điểm được thử.

## 2. Định nghĩa tập lồi

Một tập \(C\subseteq\mathbb R^n\) lồi nếu:

\[
\boxed{
\forall x,y\in C,\ \forall t\in[0,1]:
(1-t)x+ty\in C.
}
\]

Ví dụ hình chữ nhật, đĩa gồm cả miền trong và một đường thẳng đều lồi. Đường tròn chỉ gồm biên không lồi: hai điểm đối diện có trung điểm là tâm, không nằm trên đường tròn.

Tập rỗng và tập chỉ có một điểm được xem là lồi. Định nghĩa không yêu cầu tập mở, đóng, bị chặn hoặc có phần trong trong toàn không gian.

Một đường thẳng trong \(\mathbb R^3\) là tập lồi dù không chứa quả cầu mở ba chiều nào. Tính lồi nói về pha trộn những điểm trong tập, không nói tập có đầy đủ số chiều của không gian bao quanh.

Để bác bỏ tính lồi, chỉ cần tìm hai điểm thuộc tập và một \(t\in(0,1)\) khiến điểm pha trộn nằm ngoài tập. Để chứng minh lồi, phải xử lý mọi lựa chọn đó bằng một lập luận tổng quát.

## 3. Tổ hợp lồi của nhiều điểm

Một tổ hợp lồi hữu hạn là:

\[
\boxed{z=\sum_{i=1}^m\lambda_ix_i,
\qquad\lambda_i\ge0,
\quad\sum_{i=1}^m\lambda_i=1.}
\]

Nó khác tổ hợp tuyến tính tùy ý, vì hệ số không được âm và tổng bị cố định. Trung bình cộng là trường hợp \(\lambda_i=1/m\).

Nếu \(C\) lồi và mọi \(x_i\in C\), thì mọi tổ hợp lồi của chúng cũng thuộc \(C\). Có thể chứng minh bằng quy nạp: gom \(m-1\) điểm đầu thành một điểm trung gian với các trọng số được chuẩn hóa, rồi lấy tổ hợp hai điểm với điểm cuối.

Nếu một nhóm trọng số có tổng bằng 0, mọi trọng số trong nhóm đều bằng 0 và nhóm không đóng góp; cần xử lý trường hợp đó thay vì chia cho 0 khi chuẩn hóa.

Ví dụ ba điểm \((0,0),(2,0),(0,2)\), với trọng số \(1/2,1/4,1/4\), tạo điểm \((1/2,1/2)\). Toàn bộ tổ hợp lồi tạo tam giác gồm cả biên và miền trong.

## 4. Bao lồi và sự khác nhau với không gian sinh

Bao lồi của một tập \(S\), ký hiệu \(\operatorname{conv}(S)\), là tập mọi tổ hợp lồi hữu hạn của những điểm trong \(S\). Nó là tập lồi nhỏ nhất chứa \(S\), theo quan hệ bao hàm.

Mọi tập lồi chứa \(S\) phải chứa các tổ hợp lồi của \(S\), nên phải chứa \(\operatorname{conv}(S)\). Bản thân tập các tổ hợp lồi cũng lồi vì pha trộn hai tổ hợp lồi vẫn cho một tổ hợp lồi.

Với \(S=\{(1,0),(0,1)\}\):

\[
\operatorname{conv}(S)=\{(1-t,t):0\le t\le1\},
\]

chỉ là đoạn nối hai điểm. Nhưng:

\[
\operatorname{span}(S)=\mathbb R^2,
\]

vì không gian sinh cho phép hệ số thực tùy ý. Bao affine của \(S\) cho cả đường thẳng \(x+y=1\), vì chỉ yêu cầu tổng hệ số bằng 1 mà không yêu cầu không âm.

Các khái niệm này giữ những điều kiện hệ số khác nhau và phục vụ những câu hỏi khác nhau. Không được thay bao lồi bằng không gian sinh khi mô hình yêu cầu pha trộn theo tỷ lệ hợp lệ.

## 5. Các ví dụ tập lồi và cách chứng minh

### Nửa không gian và siêu phẳng

Tập \(a^{\mathsf T}x\le b\) lồi. Nếu hai điểm thỏa bất đẳng thức, thì:

\[
a^{\mathsf T}((1-t)x+ty)
=(1-t)a^{\mathsf T}x+ta^{\mathsf T}y\le b.
\]

Tập đẳng thức \(a^{\mathsf T}x=b\) cũng lồi bằng cùng phép tính với dấu bằng.

### Quả cầu của một chuẩn

Tập \(\{x:\|x-c\|\le r\}\), \(r\ge0\), lồi nhờ thuần nhất và bất đẳng thức tam giác:

\[
\|(1-t)(x-c)+t(y-c)\|
\le(1-t)\|x-c\|+t\|y-c\|\le r.
\]

### Simplex xác suất

Tập:

\[
\Delta=\{p\in\mathbb R^n:p_i\ge0,\ \sum_i p_i=1\}
\]

lồi vì tổ hợp lồi giữ cả tính không âm lẫn tổng bằng 1. Nó là bao lồi của các vectơ đơn vị tọa độ.

Tập các vectơ nhị phân \(\{0,1\}^n\) không lồi khi \(n\ge1\): trung điểm của hai vectơ khác nhau có thể chứa tọa độ \(1/2\). Điều kiện rời rạc không được bảo toàn bởi phép pha trộn trong không gian thực.

## 6. Phép toán nào bảo toàn tập lồi?

Giao của một họ tập lồi luôn lồi. Hai điểm trong giao thuộc từng tập; đoạn nối thuộc từng tập, nên cũng thuộc giao. Vì vậy hệ bất đẳng thức và đẳng thức tuyến tính tạo một miền lồi khi biến thực.

Hợp hai tập lồi không nhất thiết lồi. Chẳng hạn \([-2,-1]\cup[1,2]\) không chứa đoạn nối \(-1\) với 1. Muốn lấy tập lồi nhỏ nhất chứa cả hai phải xét bao lồi của hợp.

Ảnh của tập lồi qua ánh xạ affine \(T(x)=Ax+b\) là lồi, vì:

\[
T((1-t)x+ty)=(1-t)T(x)+tT(y).
\]

Ảnh ngược của một tập lồi qua ánh xạ affine cũng lồi: nếu \(T(x),T(y)\) thuộc tập đích, tổ hợp của chúng cũng thuộc, nên điểm pha trộn đầu vào nằm trong ảnh ngược.

Tổng Minkowski \(C+D=\{x+y:x\in C,y\in D\}\) của hai tập lồi là lồi, vì có thể pha trộn riêng các thành phần rồi cộng lại. Tích Descartes của các tập lồi cũng lồi theo từng nhóm tọa độ.

Những quy tắc này giúp chứng minh một miền phức tạp bằng cách tách nó thành các thành phần đã biết, thay vì khảo sát từng điểm bằng hình vẽ.

## 7. Định nghĩa hàm lồi

Cho miền lồi \(C\). Hàm \(f:C\to\mathbb R\) lồi nếu:

\[
\boxed{
f((1-t)x+ty)\le(1-t)f(x)+tf(y)
}
\]

với mọi \(x,y\in C\), \(t\in[0,1]\).

Trong một biến, đồ thị nằm không cao hơn dây cung nối hai điểm trên đồ thị. Trong nhiều biến, cùng bất đẳng thức được áp dụng trên mọi đoạn của miền.

Hàm lõm có chiều bất đẳng thức ngược; tương đương \(-f\) lồi. Hàm affine \(a^{\mathsf T}x+b\) vừa lồi vừa lõm, vì luôn có dấu bằng.

Miền lồi là một phần của giả thiết: điểm pha trộn phải thuộc miền để hai vế đều có ý nghĩa. Không thể chỉ kiểm tra đạo hàm trên các mảnh miền rời nhau rồi tuyên bố một bài toán là lồi mà bỏ qua hình dạng miền.

Tính lồi không yêu cầu khả vi. Hàm \(|x|\) lồi trên \(\mathbb R\) nhưng không khả vi tại 0.

## 8. Một số hàm lồi và không lồi

### Bình phương chuẩn Euclid

Với \(f(x)=\|x\|_2^2\), đẳng thức:

\[
\|(1-t)x+ty\|_2^2
=(1-t)\|x\|_2^2+t\|y\|_2^2
-t(1-t)\|x-y\|_2^2
\]

chứng minh tính lồi. Nếu \(x\ne y\), \(0<t<1\), hạng trừ dương, nên bất đẳng thức nghiêm.

### Chuẩn bất kỳ

Hàm \(f(x)=\|x\|\) lồi nhờ bất đẳng thức tam giác. Nhưng nó không nhất thiết lồi nghiêm ngặt như một hàm trên toàn không gian: trên một tia cùng hướng có thể đạt dấu bằng.

### Hàm một biến quen thuộc

\(e^x\) lồi trên \(\mathbb R\), \(-\ln x\) và \(1/x\) lồi trên \(x>0\). \(\ln x\) lõm trên miền dương. Những kết luận có thể kiểm tra bằng đạo hàm cấp hai và điều kiện miền ở phần sau.

### Phản ví dụ

Hàm \(f(x)=-x^2\) không lồi: tại \(x=-1,y=1,t=1/2\), vế trái bằng 0, còn trung bình hai giá trị đầu mút bằng \(-1\), nên bất đẳng thức lồi sai.

Không phải hàm tăng là lồi, và không phải hàm không âm là lồi. Tính lồi là một quan hệ giữa giá trị tại các điểm pha trộn, không chỉ là dấu hoặc chiều đơn điệu.

## 9. Bất đẳng thức Jensen hữu hạn

Nếu \(f\) lồi và \(x_1,\ldots,x_m\in C\), với \(\lambda_i\ge0\), \(\sum_i\lambda_i=1\), thì:

\[
\boxed{f\left(\sum_i\lambda_ix_i\right)
\le\sum_i\lambda_if(x_i).}
\]

Đây là mở rộng định nghĩa từ hai điểm sang hữu hạn điểm, chứng minh được bằng cách gom nhóm trọng số và quy nạp như tính đóng của tập lồi.

Với \(f(x)=x^2\) và trọng số bằng nhau:

\[
\left(\frac1m\sum_i x_i\right)^2
\le\frac1m\sum_i x_i^2.
\]

Bình phương của trung bình không vượt trung bình các bình phương. Với hàm lõm, chiều Jensen đảo lại.

Nếu trọng số âm hoặc tổng không bằng 1, không thể áp dụng nguyên xi phát biểu này. Cũng cần mọi điểm và tổ hợp nằm trong miền của hàm; tính lồi của miền bảo đảm điều kiện sau khi các điểm đầu vào đều hợp lệ.

## 10. Epigraph và tập dưới mức

Epigraph của \(f:C\to\mathbb R\) là phần nằm trên đồ thị:

\[
\operatorname{epi}(f)=\{(x,s):x\in C,\ s\ge f(x)\}.
\]

Hàm \(f\) lồi khi và chỉ khi epigraph lồi. Một chiều dùng bất đẳng thức lồi để pha trộn hai điểm nằm trên đồ thị; chiều còn lại áp dụng tính lồi của epigraph cho \((x,f(x))\), \((y,f(y))\).

Nếu \(f\) lồi, tập dưới mức:

\[
C_\alpha=\{x\in C:f(x)\le\alpha\}
\]

lồi. Thật vậy, hai đầu mút có giá trị không vượt \(\alpha\), nên giá trị tại mọi điểm pha trộn cũng không vượt \(\alpha\).

Nhưng tập trên mức của một hàm lồi không nhất thiết lồi. Với \(f(x)=x^2\), tập \(f(x)\ge1\) là \(( -\infty,-1]\cup[1,\infty)\), không lồi.

Điều này giải thích hình thức thường dùng trong tối ưu lồi: bất đẳng thức \(g_i(x)\le0\) với \(g_i\) lồi tạo miền lồi; đẳng thức thường cần affine để bảo toàn cấu trúc. Một đẳng thức của hàm lồi không tự tạo miền lồi, như \(x^2+y^2=1\).

## 11. Tiêu chuẩn bậc nhất cho hàm khả vi

Giả sử \(f\) khả vi trên một miền mở lồi \(C\). Khi đó \(f\) lồi khi và chỉ khi:

\[
\boxed{
f(y)\ge f(x)+\nabla f(x)^{\mathsf T}(y-x)
\quad\text{với mọi }x,y\in C.
}
\]

Mặt phẳng tiếp xúc tại \(x\) nằm không cao hơn toàn bộ đồ thị trên miền. Đây là một bất đẳng thức toàn miền, mạnh hơn việc có xấp xỉ tuyến tính tốt trong một lân cận nhỏ.

### Từ tính lồi đến bất đẳng thức tiếp xúc

Với \(0<t\le1\), tính lồi cho:

\[
f(x+t(y-x))\le(1-t)f(x)+tf(y).
\]

Chuyển vế và chia cho \(t\):

\[
\frac{f(x+t(y-x))-f(x)}t\le f(y)-f(x).
\]

Cho \(t\to0^+\), vế trái tiến tới \(\nabla f(x)^{\mathsf T}(y-x)\), thu được điều cần chứng minh.

### Chiều ngược lại

Đặt \(z=(1-t)x+ty\). Áp dụng bất đẳng thức tiếp xúc tại \(z\) cho hai điểm \(x,y\), rồi nhân lần lượt với \(1-t,t\) và cộng. Các hạng gradient triệt tiêu vì \((1-t)(x-z)+t(y-z)=0\). Kết quả là bất đẳng thức lồi.

## 12. Tiêu chuẩn Hessian

Nếu \(f\in C^2(C)\) trên miền mở lồi \(C\), thì:

\[
\boxed{f\text{ lồi trên }C
\iff H_f(x)\succeq0\text{ với mọi }x\in C.}
\]

Ký hiệu \(H\succeq0\) nghĩa ma trận đối xứng nửa xác định dương: \(v^{\mathsf T}Hv\ge0\) với mọi vectơ \(v\).

Để hiểu tiêu chuẩn, xét hạn chế trên đường thẳng:

\[
\phi(t)=f(x+tv).
\]

Ta có:

\[
\phi''(t)=v^{\mathsf T}H_f(x+tv)v.
\]

Nếu Hessian nửa xác định dương khắp miền, mỗi hàm một biến theo đoạn đều có đạo hàm cấp hai không âm, nên lồi. Ngược lại, nếu \(f\) lồi, hạn chế trên mọi đường thẳng trong miền lồi; đạo hàm cấp hai theo mọi hướng không âm, buộc Hessian nửa xác định dương.

Ví dụ \(f(x,y)=x^2+2y^2\) có Hessian \(\operatorname{diag}(2,4)\), dương khắp nơi. Hàm \(xy\) có Hessian \(\begin{pmatrix}0&1\\1&0\end{pmatrix}\), với trị riêng 1 và \(-1\), nên không lồi trên \(\mathbb R^2\).

Một Hessian dương tại một điểm chỉ mô tả độ cong tại điểm đó. Tiêu chuẩn lồi cần đúng trên toàn miền đang phát biểu, không chỉ tại một nghiệm hoặc vài điểm lấy mẫu.

## 13. Lồi, lồi nghiêm ngặt và lồi mạnh

Hàm lồi nghiêm ngặt nếu với \(x\ne y\), \(0<t<1\):

\[
f((1-t)x+ty)<(1-t)f(x)+tf(y).
\]

Hàm \(\mu\)-lồi mạnh, với \(\mu>0\), nếu:

\[
f((1-t)x+ty)
\le(1-t)f(x)+tf(y)
-\frac\mu2t(1-t)\|x-y\|_2^2.
\]

Lồi mạnh tạo một mức độ cong dương đồng nhất theo chuẩn Euclid. Tương đương, hàm \(f(x)-\mu\|x\|_2^2/2\) lồi.

Với hàm \(C^2\) trên miền mở lồi, điều kiện tương ứng là:

\[
H_f(x)\succeq\mu I\quad\text{với mọi }x.
\]

Các quan hệ là:

\[
\text{lồi mạnh}\Rightarrow\text{lồi nghiêm ngặt}\Rightarrow\text{lồi}.
\]

Chiều đảo không đúng nói chung. Hàm \(x^4\) lồi nghiêm ngặt trên \(\mathbb R\), nhưng không lồi mạnh với một \(\mu>0\) trên toàn trục vì đạo hàm cấp hai bằng 0 tại 0. Hàm affine lồi nhưng không lồi nghiêm ngặt trên một miền chứa đoạn không suy biến.

Hessian xác định dương tại mọi điểm là một điều kiện đủ cho lồi nghiêm ngặt trên miền mở lồi, nhưng không bắt buộc có một cận dưới đồng nhất \(\mu I\). Cũng không phải điều kiện cần cho lồi nghiêm ngặt, như ví dụ \(x^4\) cho thấy.

Những mức lồi khác nhau mang những bảo đảm khác nhau. Không nên dùng một nhãn mạnh hơn chỉ vì một vài trị riêng tính được dương trên những điểm đã kiểm tra.

## 14. Các phép kết hợp bảo toàn tính lồi

Một số quy tắc hữu ích:

### Tổng có trọng số không âm

Nếu \(f_i\) lồi trên cùng miền lồi và \(\alpha_i\ge0\), thì \(\sum_i\alpha_if_i\) lồi, bằng cách nhân rồi cộng các bất đẳng thức định nghĩa. Trọng số âm không có bảo đảm này.

### Cực đại hữu hạn

Nếu \(f_i\) lồi trên cùng miền lồi, \(f(x)=\max_i f_i(x)\) lồi. Với mỗi \(i\), giá trị tại điểm pha trộn không vượt \((1-t)\max_jf_j(x)+t\max_jf_j(y)\); lấy cực đại theo \(i\) vẫn giữ cận.

Cực tiểu của các hàm lồi không nhất thiết lồi. Ví dụ:

\[
f(x)=\min\{(x-1)^2,(x+1)^2\}
\]

bằng 0 tại \(\pm1\), nhưng bằng 1 tại trung điểm 0, vi phạm tính lồi.

### Hợp với ánh xạ affine

Nếu \(f\) lồi, thì \(g(x)=f(Ax+b)\) lồi trên miền ảnh ngược thích hợp, vì ánh xạ affine giữ tổ hợp lồi.

### Hàm ngoài lồi, không giảm

Trong trường hợp vô hướng, nếu \(g\) lồi và \(h\) lồi, không giảm trên một khoảng chứa các giá trị cần xét, thì \(h\circ g\) lồi. Tính không giảm cho phép đưa bất đẳng thức của \(g\) qua \(h\), sau đó dùng tính lồi của \(h\).

Không được bỏ điều kiện đơn điệu. Hàm ngoài \(h(u)=u^2\) và hàm trong \(g(x)=x^2-1\) đều lồi, nhưng \((x^2-1)^2\) có đạo hàm cấp hai bằng \(-4\) tại 0, nên không lồi quanh đó.

Tích của hai hàm lồi cũng không được bảo đảm lồi: \(x\) và \(-x\) đều affine, nhưng tích \(-x^2\) không lồi.

## 15. Mô hình bình phương tối thiểu và điều chuẩn

Xét:

\[
f(x)=\frac12\|Ax-b\|_2^2+\frac\lambda2\|x\|_2^2,
\qquad\lambda\ge0.
\]

Phép biến đổi \(x\mapsto Ax-b\) affine; bình phương chuẩn Euclid lồi; tổng có trọng số không âm bảo toàn lồi. Vì vậy mục tiêu lồi.

Nếu tính bằng đạo hàm:

\[
\nabla f(x)=A^{\mathsf T}(Ax-b)+\lambda x,
\]

\[
H_f=A^{\mathsf T}A+\lambda I.
\]

Với mọi \(v\):

\[
v^{\mathsf T}H_fv=\|Av\|_2^2+\lambda\|v\|_2^2.
\]

Nếu \(\lambda>0\), Hessian bị chặn dưới bởi \(\lambda I\), nên hàm \(\lambda\)-lồi mạnh. Nếu \(\lambda=0\), tính nghiêm ngặt phụ thuộc việc \(A\) có hạng cột đầy đủ hay không.

Nếu thêm các ràng buộc affine và bất đẳng thức lồi theo đúng chiều, miền khả thi vẫn lồi. Nhưng nếu ép \(x\) là vectơ nguyên hoặc nhị phân, bài toán nói chung mất cấu trúc miền lồi liên tục dù công thức mục tiêu giữ nguyên.

Một công thức mục tiêu lồi chưa đủ để gọi cả bài toán là tối ưu lồi. Cần xét cả miền, kiểu biến và chiều tối ưu.

## 16. Vì sao cực tiểu địa phương là toàn cục?

Giả sử \(C\) lồi, \(f\) lồi trên \(C\), và \(x_*\) là cực tiểu địa phương tương đối với \(C\). Nếu tồn tại \(y\in C\) có \(f(y)<f(x_*)\), xét:

\[
z_t=(1-t)x_*+ty,
\qquad0<t<1.
\]

Tính lồi của tập cho \(z_t\in C\); tính lồi của hàm cho:

\[
f(z_t)\le(1-t)f(x_*)+tf(y)<f(x_*).
\]

Khi \(t\to0^+\), \(z_t\to x_*\), nên có điểm khả thi gần tùy ý với giá trị thấp hơn, trái cực tiểu địa phương. Vậy không có \(y\) tốt hơn trên toàn miền.

Nếu \(f\) lồi nghiêm ngặt, không thể có hai nghiệm tối ưu khác nhau: trung điểm khả thi sẽ có giá trị nhỏ hơn trung bình hai giá trị tối ưu. Do đó cực tiểu nếu tồn tại là duy nhất.

Nếu chỉ lồi, tập nghiệm tối ưu là một tập lồi. Hai nghiệm tối ưu bất kỳ có mọi điểm trên đoạn cũng tối ưu, vì tính lồi cho giá trị không cao hơn mức tối ưu và định nghĩa tối ưu không cho thấp hơn mức đó.

Những kết luận này không bảo đảm tồn tại. Hàm \(e^x\) lồi nghiêm ngặt trên \(\mathbb R\), có infimum 0 nhưng không đạt tại điểm hữu hạn nào.

## 17. Chứng cứ tối ưu bậc nhất, kể cả tại biên

Nếu \(f\) khả vi trên một lân cận của miền lồi \(C\), và lồi trên \(C\), thì một điểm khả thi \(x_*\) tối ưu khi và chỉ khi:

\[
\boxed{
\nabla f(x_*)^{\mathsf T}(y-x_*)\ge0
\quad\text{với mọi }y\in C.
}
\]

Tính đủ theo ngay từ bất đẳng thức tiếp xúc. Tính cần theo việc xét các bước khả thi \(x_*+t(y-x_*)\) và đạo hàm một phía tại \(t=0\).

Nếu \(x_*\) là điểm trong, mọi hướng đủ nhỏ đều khả thi, nên điều kiện tương đương \(\nabla f(x_*)=0\). Tại biên, gradient có thể khác 0.

Ví dụ tối thiểu hóa \(f(x)=x\) trên \([0,1]\). Tại \(x_*=0\), gradient bằng 1 và \(1\cdot(y-0)\ge0\) với mọi \(y\) khả thi, chứng minh tối ưu.

Vì vậy tính lồi không cho phép bỏ qua ràng buộc rồi chỉ giải gradient bằng 0. Nó biến một điều kiện bậc nhất phù hợp với miền thành chứng cứ toàn cục.

## 18. Phép chiếu lên tập lồi

Với tập đóng, lồi, không rỗng \(C\subseteq\mathbb R^n\), xét:

\[
\min_{x\in C}\frac12\|x-v\|_2^2.
\]

Hàm mục tiêu liên tục và tăng khi \(x\) đi xa \(v\), nên có nghiệm trên tập đóng không rỗng bằng cách thu về một phần bị chặn đủ lớn. Tính lồi nghiêm ngặt của bình phương chuẩn cho nghiệm duy nhất, gọi là phép chiếu Euclid \(P_C(v)\).

Với \(p=P_C(v)\), điều kiện bậc nhất là:

\[
(p-v)^{\mathsf T}(x-p)\ge0
\quad\text{với mọi }x\in C.
\]

Ví dụ:

\[
C=\{(x,y):x,y\ge0,\ x+y\le2\},
\qquad v=(2,2).
\]

Chọn \(p=(1,1)\). Với mọi điểm trong \(C\):

\[
(p-v)^{\mathsf T}((x,y)-p)
=2-x-y\ge0.
\]

Vì vậy \(p\) là phép chiếu duy nhất, không cần duyệt từng điểm trong tam giác.

Nếu tập không lồi, phép chiếu có thể không duy nhất. Chẳng hạn chiếu 0 lên tập \(\{-1,1\}\) có hai điểm gần nhất. Tính đóng và lồi cung cấp những vai trò khác nhau: tồn tại và cấu trúc duy nhất của bài toán khoảng cách.

## 19. Java: kiểm tra một bất đẳng thức lồi cụ thể

Đoạn mã sau đánh giá định nghĩa trên một cặp điểm cho \(f(x,y)=x^2+2y^2\). Nó minh họa cách tính hai vế, không phải thuật toán chứng minh lồi của một hàm tùy ý.

```java
public class ConvexityExample {
    record Vec2(double x, double y) {
        Vec2 scale(double factor) {
            return new Vec2(factor * x, factor * y);
        }

        Vec2 add(Vec2 other) {
            return new Vec2(x + other.x(), y + other.y());
        }
    }

    static double value(Vec2 point) {
        return point.x() * point.x()
            + 2.0 * point.y() * point.y();
    }

    public static void main(String[] args) {
        Vec2 x = new Vec2(1.0, -1.0);
        Vec2 y = new Vec2(-2.0, 3.0);
        double t = 0.25;
        if (!(t >= 0.0 && t <= 1.0)) {
            throw new IllegalArgumentException(
                "Weight must belong to [0, 1]"
            );
        }

        Vec2 mixture = x.scale(1.0 - t).add(y.scale(t));
        double left = value(mixture);
        double right = (1.0 - t) * value(x) + t * value(y);

        System.out.println(mixture);
        // Vec2[x=0.25, y=0.0]
        System.out.println("Left: " + left);   // 0.0625
        System.out.println("Right: " + right); // 7.75
        System.out.println("Gap: " + (right - left));
        // 7.6875
    }
}
```

Chứng minh tổng quát cho hàm này có thể dùng Hessian \(\operatorname{diag}(2,4)\) hoặc đẳng thức:

\[
(1-t)f(x)+tf(y)-f((1-t)x+ty)=t(1-t)f(x-y)\ge0.
\]

Một lần kiểm tra số không chứng minh điều kiện với mọi \(x,y,t\). Tuy nhiên một phản ví dụ chính xác, nếu tìm được, đủ bác bỏ tính lồi. Trong tính gần đúng, một vi phạm rất nhỏ còn cần được đối chiếu với sai số số học.

Ví dụ dùng các giá trị hữu hạn nhỏ đã chọn sẵn, không bao gồm mọi kiểm tra tràn số hoặc dữ liệu không hữu hạn của một thư viện tổng quát.

## 20. Chứng minh cấu trúc và kiểm tra bằng dữ liệu số

Với một hàm được mô tả bằng công thức, thường nên tìm một chứng minh cấu trúc: quy tắc bảo toàn lồi, epigraph, bất đẳng thức tiếp xúc hoặc Hessian trên toàn miền.

Lấy mẫu ngẫu nhiên nhiều bộ \((x,y,t)\) có thể phát hiện vi phạm nhưng không chứng minh không còn vi phạm ở nơi khác. Tương tự, Hessian nửa xác định dương tại nhiều điểm mẫu chưa chứng minh nó giữ dấu trên toàn miền.

Với ma trận số gần đúng, các trị riêng rất gần 0 có thể bị sai số làm thay đổi dấu quan sát. Cần phân biệt một kết luận chính xác, một cận có chứng nhận và một kiểm tra thực nghiệm theo dung sai.

Số 0 trong Hessian cũng không có nghĩa hàm tuyến tính theo mọi cách. Hàm \(x^4\) có đạo hàm cấp hai bằng 0 tại 0 nhưng vẫn lồi nghiêm ngặt trên toàn trục. Tính lồi là tính chất của cả miền, không phải một nhãn gắn từ một giá trị đạo hàm duy nhất.

Nếu mô hình có biến rời rạc, có thể xét bao lồi để tạo một bài toán nới lỏng. Điều đó hỗ trợ phân tích cận, nhưng những điểm pha trộn mới chưa chắc là quyết định hợp lệ của mô hình gốc. Lời giải cuối vẫn cần thỏa đúng miền ban đầu.

## 21. Quy trình nhận diện một bài toán lồi

Có thể đi theo các bước:

1. Ghi miền và kiểu biến; kiểm tra tính lồi của tập đầu vào.
2. Xác định chiều tối ưu: tối thiểu hóa hàm lồi hoặc tương đương tối đa hóa hàm lõm.
3. Phân tích mục tiêu bằng định nghĩa, đạo hàm hoặc các phép bảo toàn lồi.
4. Với bất đẳng thức, kiểm tra đúng chiều tạo tập dưới mức của hàm lồi.
5. Với đẳng thức, kiểm tra cấu trúc affine hoặc chứng minh riêng miền vẫn lồi.
6. Phân biệt lồi, lồi nghiêm ngặt và lồi mạnh để dùng đúng bảo đảm.
7. Kiểm tra tồn tại nghiệm trước khi suy luận duy nhất.
8. Dùng một điều kiện tối ưu phù hợp với miền để chứng minh chất lượng phương án.

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Một tập nhìn không có chỗ lõm trong vài hình là đã lồi | Định nghĩa yêu cầu mọi đoạn nối hai điểm |
| Hợp các tập lồi luôn lồi | Giao bảo toàn lồi, hợp không được bảo đảm |
| Mọi tổ hợp tuyến tính của điểm trong tập lồi vẫn thuộc tập | Chỉ có bảo đảm cho trọng số không âm, tổng bằng 1 |
| Hàm lồi phải khả vi | Chuẩn hoặc giá trị tuyệt đối có thể lồi và không trơn |
| Hessian dương tại nghiệm chứng minh lồi toàn miền | Cần điều kiện trên mọi điểm của miền thích hợp |
| Lồi nghiêm ngặt tự bảo đảm có nghiệm | Nó cho nhiều nhất một nghiệm nếu nghiệm tồn tại |
| Hợp hai hàm lồi luôn lồi | Cần những điều kiện phù hợp, như đơn điệu của hàm ngoài |
| Mục tiêu lồi đủ để cả bài toán lồi | Còn cần miền lồi và đúng chiều tối ưu |
| Tối đa hóa hàm lồi cũng có cùng bảo đảm cực trị | Dạng tối ưu lồi thông thường là tối thiểu hàm lồi hoặc tối đa hàm lõm |

## 22. Bài tập tự kiểm tra

### Bài 1: đoạn và biên

Đĩa \(x^2+y^2\le1\) và đường tròn \(x^2+y^2=1\) có đều lồi không?

**Gợi ý lời giải:** Đĩa lồi, đường tròn không. Hai điểm đối diện trên đường tròn có trung điểm là gốc, không thuộc đường tròn.

### Bài 2: tổ hợp lồi

Tính tổ hợp của \((0,0),(2,0),(0,2)\) với trọng số \(1/2,1/4,1/4\). Vì sao nó nằm trong tam giác các đỉnh đó?

**Gợi ý lời giải:** Kết quả \((1/2,1/2)\); các trọng số không âm và tổng bằng 1, nên thuộc bao lồi của ba đỉnh.

### Bài 3: giao và hợp

Các khoảng \([-2,-1]\), \([1,2]\) đều lồi. Hợp của chúng có lồi không? Bao lồi của hợp là gì?

**Gợi ý lời giải:** Hợp không lồi; bao lồi là \([-2,2]\).

### Bài 4: Hessian

Kiểm tra tính lồi của \(f(x,y)=x^2+2y^2\) và của \(g(x,y)=xy\) trên \(\mathbb R^2\).

**Gợi ý lời giải:** Hessian \(f\) là \(\operatorname{diag}(2,4)\), xác định dương. Hessian \(g\) có trị riêng 1 và \(-1\), nên không nửa xác định dương; \(g\) không lồi.

### Bài 5: tập dưới mức

Với hàm lồi \(f(x)=x^2\), so sánh tính lồi của các tập \(f(x)\le1\) và \(f(x)\ge1\).

**Gợi ý lời giải:** Tập dưới mức là \([-1,1]\), lồi. Tập trên mức là hai tia rời nhau, không lồi.

### Bài 6: hợp hàm

Vì sao không thể từ việc \(u^2\) và \(x^2-1\) đều lồi kết luận \((x^2-1)^2\) lồi?

**Gợi ý lời giải:** Hàm ngoài \(u^2\) không không giảm trên toàn miền giá trị cần dùng. Đạo hàm cấp hai của hàm hợp tại 0 bằng \(-4\), trực tiếp bác bỏ tính lồi quanh đó.

### Bài 7: duy nhất và tồn tại

Hàm \(e^x\) lồi nghiêm ngặt trên \(\mathbb R\). Nó có đạt cực tiểu toàn cục không?

**Gợi ý lời giải:** Không. Infimum là 0 khi \(x\to-\infty\), nhưng mọi giá trị hữu hạn đều dương. Lồi nghiêm ngặt không tự bảo đảm tồn tại nghiệm.

### Bài 8: cực tiểu địa phương

Nêu lý do một cực tiểu địa phương của hàm lồi trên miền lồi phải là toàn cục.

**Gợi ý lời giải:** Nếu có điểm tốt hơn ở xa, mọi tổ hợp với trọng số dương đủ nhỏ hướng tới điểm đó đều nằm gần cực tiểu hiện tại và có giá trị thấp hơn, mâu thuẫn định nghĩa địa phương.

### Bài 9: phép chiếu

Chiếu \(v=(2,2)\) lên miền \(x,y\ge0,x+y\le2\). Kiểm tra ứng viên \(p=(1,1)\) bằng điều kiện bậc nhất.

**Gợi ý lời giải:** \((p-v)^{\mathsf T}((x,y)-p)=2-x-y\ge0\) trên miền. Do mục tiêu bình phương khoảng cách lồi nghiêm ngặt, \(p\) là nghiệm duy nhất.

## 23. Những điểm cần ghi nhớ

Tập lồi chứa mọi đoạn nối các điểm của nó; tổ hợp lồi dùng trọng số không âm có tổng bằng 1. Hàm lồi không cao hơn trung bình các giá trị đầu mút tại những điểm pha trộn, và có nhiều cách nhận diện qua epigraph, bất đẳng thức tiếp xúc hoặc Hessian dưới đúng giả thiết.

Tính lồi bảo đảm cực tiểu địa phương là toàn cục và tập nghiệm tối ưu lồi. Lồi nghiêm ngặt cho tính duy nhất nếu có nghiệm; lồi mạnh bổ sung một cận độ cong dương đồng nhất. Sự tồn tại vẫn cần điều kiện riêng.

Khi xây mô hình, phải kiểm tra cả mục tiêu, miền, kiểu biến và chiều bất đẳng thức. Các quy tắc bảo toàn lồi giúp chứng minh cấu trúc, còn phép thử số chỉ hỗ trợ tìm phản ví dụ hoặc kiểm tra cài đặt trên những điểm đã xét.
