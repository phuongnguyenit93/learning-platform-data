# Đối ngẫu và các cận cho giá trị tối ưu

Một phương án khả thi cho biết ta đã đạt được mức mục tiêu nào, nhưng thường chưa chứng minh không còn phương án tốt hơn. Đối ngẫu tạo một loại chứng cứ khác: cận cho giá trị tối ưu, được xây dựng từ các ràng buộc và những nhân tử thích hợp.

Với bài toán tối thiểu hóa, phương án gốc khả thi cho cận trên; phương án đối ngẫu hợp lệ cho cận dưới. Khi hai cận trùng nhau, chúng chứng nhận tối ưu toàn cục. Khi chưa trùng, khoảng cách giữa chúng vẫn có thể đánh giá chất lượng của phương án đang có, với điều kiện cận đối ngẫu đã được tính đúng.

## 1. Bài toán gốc và quy ước dấu

Xét bài toán gốc, còn gọi là primal:

\[
\begin{aligned}
p^*=\inf_{x\in X}\quad &f(x),\\
\text{với}\quad &g_i(x)\le0,\quad i=1,\ldots,m,\\
&h_j(x)=0,\quad j=1,\ldots,q.
\end{aligned}
\]

Tập \(X\) giữ những điều kiện miền được xử lý trực tiếp, chẳng hạn \(x\ge0\) hoặc \(x\in\{0,1\}^n\). Trong phần xây dựng cơ bản, giả sử \(X\) không rỗng và các hàm có giá trị thực tại những điểm của \(X\).

Dùng \(\inf\) vì giá trị tốt nhất có thể không được đạt. Khi có một nghiệm \(x_*\), ta có \(f(x_*)=p^*\). Các kết luận về cận hữu hạn sẽ được hiểu trong những trường hợp tương ứng có phương án khả thi và giá trị hữu hạn.

Mọi bất đẳng thức được viết theo chiều \(g_i\le0\). Nếu đề bài dùng chiều ngược, cần đổi dấu trước khi áp dụng các công thức nhân tử trong bài.

## 2. Vì sao nhân tử không âm tạo được cận dưới?

Với \(x\) khả thi và \(\lambda_i\ge0\):

\[
\lambda_i g_i(x)\le0.
\]

Còn \(\nu_jh_j(x)=0\) với mọi \(\nu_j\in\mathbb R\). Đặt hàm Lagrange:

\[
\boxed{
\mathcal L(x,\lambda,\nu)
=f(x)+\sum_i\lambda_i g_i(x)+\sum_j\nu_jh_j(x),
\qquad\lambda\ge0.
}
\]

Tại mọi điểm khả thi:

\[
\mathcal L(x,\lambda,\nu)\le f(x).
\]

Điều kiện dấu của \(\lambda\) bảo đảm chiều bất đẳng thức này. Nhân tử đẳng thức \(\nu\) không cần điều kiện dấu, vì hạng tương ứng bằng 0 trên miền khả thi.

Nếu chỉ đánh giá \(\mathcal L\) tại một điểm tùy ý không khả thi, bất đẳng thức so với giá trị tối ưu không được bảo đảm. Bước lấy infimum theo toàn miền \(X\) ở phần tiếp theo mới tạo một cận độc lập với nghiệm chưa biết.

## 3. Hàm đối ngẫu là một infimum toàn cục

Định nghĩa hàm đối ngẫu:

\[
\boxed{d(\lambda,\nu)=\inf_{x\in X}\mathcal L(x,\lambda,\nu).}
\]

Với mỗi lựa chọn nhân tử, ta giải hoặc chặn một bài toán tối thiểu hóa bên trong trên \(X\), không yêu cầu các ràng buộc \(g_i\le0,h_j=0\) còn phải thỏa trong bước infimum đó.

Nếu hàm Lagrange không bị chặn dưới trên \(X\), giá trị đối ngẫu là \(-\infty\), không cung cấp cận dưới hữu ích hữu hạn. Một bộ nhân tử thường được gọi là khả thi đối ngẫu khi thỏa dấu và thuộc miền giá trị hữu hạn của hàm đối ngẫu.

Điều kiện \(\nabla_x\mathcal L=0\) chỉ tìm điểm dừng của bài toán bên trong. Nếu bài toán không lồi, điểm đó chưa chắc cho infimum. Một giá trị Lagrange tại điểm tìm được thường là cận trên của infimum bên trong, không tự là cận dưới hợp lệ cho bài toán gốc.

Vì vậy, tính chính xác hoặc một cận được chứng minh cho bước bên trong là phần thiết yếu của chứng cứ đối ngẫu.

## 4. Đối ngẫu yếu

Với mọi \(x\) khả thi gốc và mọi \(\lambda\ge0,\nu\), ta có:

\[
d(\lambda,\nu)
\le\mathcal L(x,\lambda,\nu)
\le f(x).
\]

Lấy infimum theo các điểm gốc khả thi:

\[
\boxed{d(\lambda,\nu)\le p^*.}
\]

Đây là đối ngẫu yếu. Nó không cần bài toán gốc lồi, không cần khả vi và không cần giá trị tối ưu được đạt. Khi có cận hữu hạn, nó cung cấp một mức mà mọi phương án gốc khả thi đều không thể tốt hơn đối với tối thiểu hóa.

Bài toán đối ngẫu tìm cận dưới tốt nhất trong họ này:

\[
\boxed{d^*=\sup_{\lambda\ge0,\nu}d(\lambda,\nu).}
\]

Do đó:

\[
\boxed{d^*\le p^*.}
\]

Sự tồn tại một cận không có nghĩa cận đó luôn sát. Việc \(d^*=p^*\) là một tính chất mạnh hơn, cần được chứng minh hoặc suy từ những giả thiết phù hợp.

## 5. Cận từ phương án gốc và đối ngẫu

Giả sử đã có \(\widehat x\) khả thi gốc và một cặp nhân tử cho cận hữu hạn \(L=d(\widehat\lambda,\widehat\nu)\). Đặt \(U=f(\widehat x)\). Khi đó:

\[
\boxed{L\le d^*\le p^*\le U.}
\]

Khoảng:

\[
G=U-L\ge0
\]

chặn độ kém tối ưu tuyệt đối:

\[
0\le f(\widehat x)-p^*\le G.
\]

Nếu \(G=0\), cả phương án gốc và cặp nhân tử đều tối ưu, và đối ngẫu mạnh đúng cho trường hợp này. Không cần biết trước một định lý đủ khác khi đã có hai chứng cứ hợp lệ trùng giá trị.

Nếu \(G\) nhỏ, có thể báo mức sai số mục tiêu không vượt \(G\). Điều đó không tự cho cận khoảng cách từ \(\widehat x\) đến một nghiệm, vì hàm có thể phẳng hoặc có nhiều nghiệm tối ưu.

Khe hở tối ưu lý thuyết \(p^*-d^*\) khác khoảng \(U-L\) của các phương án hiện có. Khoảng thực tế có thể lớn do chưa tối ưu đủ một hoặc cả hai phía, ngay cả khi khe hở lý thuyết bằng 0.

## 6. Ví dụ đầy đủ với mục tiêu bậc hai

Xét:

\[
\min_{x\in\mathbb R}x^2,
\qquad x\ge1.
\]

Viết ràng buộc \(g(x)=1-x\le0\), nhân tử \(\lambda\ge0\). Hàm Lagrange:

\[
\mathcal L(x,\lambda)=x^2+\lambda(1-x)
=\left(x-\frac\lambda2\right)^2
+\lambda-\frac{\lambda^2}{4}.
\]

Infimum theo mọi \(x\in\mathbb R\) đạt tại \(x=\lambda/2\), nên:

\[
\boxed{d(\lambda)=\lambda-\frac{\lambda^2}{4},
\qquad\lambda\ge0.}
\]

Đối ngẫu là tối đa hóa parabol lõm này. Cực đại tại \(\lambda_*=2\), giá trị \(d^*=1\). Phương án gốc \(x_*=1\) khả thi và có giá trị 1, nên:

\[
d^*=p^*=1.
\]

Chứng cứ cụ thể có thể viết:

\[
\mathcal L(x,2)=(x-1)^2+1\ge1
\]

với mọi \(x\), còn \(x=1\) thỏa ràng buộc và đạt cận. Đây là chứng minh toàn cục, không chỉ kiểm tra một đạo hàm bằng 0.

## 7. Khoảng cận chưa trùng trong cùng ví dụ

Lấy phương án gốc \(\widehat x=1{,}1\), có \(U=1{,}21\). Chọn \(\widehat\lambda=1{,}8\), khi đó:

\[
L=1{,}8-\frac{1{,}8^2}{4}=0{,}99.
\]

Ta có:

\[
0{,}99\le p^*\le1{,}21,
\qquad U-L=0{,}22.
\]

Vậy phương án \(1{,}1\) kém tối ưu về mục tiêu không quá 0,22 theo các chứng cứ đang có. Trong ví dụ đã biết \(p^*=1\), sai lệch thật là 0,21, nhỏ hơn cận.

Nếu chọn lại nhân tử 2, cận dưới tăng lên 1 và khoảng chứng cứ còn 0,21, dù phương án gốc chưa thay đổi. Cải thiện phía đối ngẫu cũng làm đánh giá chất lượng chặt hơn.

Các điểm tối thiểu của Lagrange bên trong không nhất thiết khả thi gốc. Với \(\lambda=1{,}8\), điểm đó là 0,9, vi phạm \(x\ge1\), nhưng giá trị infimum 0,99 vẫn là cận dưới hợp lệ. Tính khả thi của phương án gốc và điểm dùng trong infimum đối ngẫu có vai trò khác nhau.

## 8. Hàm đối ngẫu luôn lõm theo nhân tử

Với mỗi \(x\) cố định, \(\mathcal L(x,\lambda,\nu)\) là hàm affine theo các nhân tử. Infimum của một họ hàm affine là một hàm lõm.

Cụ thể, đặt \(z=(\lambda,\nu)\). Với \(0\le t\le1\):

\[
\begin{aligned}
d((1-t)z_1+tz_2)
&=\inf_x\left((1-t)\mathcal L(x,z_1)+t\mathcal L(x,z_2)\right)\\
&\ge(1-t)\inf_x\mathcal L(x,z_1)+t\inf_x\mathcal L(x,z_2)\\
&=(1-t)d(z_1)+td(z_2),
\end{aligned}
\]

với cách hiểu phù hợp trên miền hữu hạn của hàm đối ngẫu.

Điều này đúng ngay cả khi bài toán gốc không lồi. Nhưng tối đa hóa một hàm lõm không đồng nghĩa việc tính mỗi giá trị hàm đó dễ: infimum bên trong vẫn có thể là một bài toán khó.

Hàm đối ngẫu cũng có thể không khả vi, chẳng hạn khi nhiều điểm bên trong cùng đạt infimum và tạo các độ dốc khác nhau. Tính lõm là một cấu trúc, không phải bảo đảm mọi công thức đạo hàm hoặc thuật toán đều áp dụng trực tiếp.

## 9. Đối ngẫu của một dạng quy hoạch tuyến tính

Xét:

\[
\begin{aligned}
\min_x\quad &c^{\mathsf T}x,\\
\text{với}\quad &Ax\ge b,\qquad x\ge0.
\end{aligned}
\]

Giữ \(X=\{x:x\ge0\}\), viết bất đẳng thức là \(b-Ax\le0\), với nhân tử \(y\ge0\). Khi đó:

\[
\mathcal L(x,y)=b^{\mathsf T}y+(c-A^{\mathsf T}y)^{\mathsf T}x.
\]

Infimum theo \(x\ge0\) hữu hạn khi và chỉ khi:

\[
A^{\mathsf T}y\le c.
\]

Nếu có một hệ số âm, tăng tọa độ \(x\) tương ứng làm Lagrange xuống \(-\infty\). Khi tất cả hệ số không âm, infimum của phần theo \(x\) bằng 0 tại \(x=0\). Đối ngẫu là:

\[
\boxed{
\begin{aligned}
\max_y\quad &b^{\mathsf T}y,\\
\text{với}\quad &A^{\mathsf T}y\le c,\qquad y\ge0.
\end{aligned}
}
\]

Có thể kiểm tra đối ngẫu yếu trực tiếp bằng nhân bất đẳng thức:

\[
b^{\mathsf T}y\le(Ax)^{\mathsf T}y
=x^{\mathsf T}A^{\mathsf T}y\le c^{\mathsf T}x.
\]

Các điều kiện không âm bảo đảm chiều bất đẳng thức khi nhân. Đổi chiều ràng buộc hoặc loại miền biến sẽ làm dạng đối ngẫu thay đổi, nên không nên học thuộc một công thức mà bỏ quy ước của mô hình gốc.

## 10. Một chứng cứ tuyến tính nhỏ

Xét:

\[
\min_{x_1,x_2\ge0}3x_1+2x_2,
\qquad x_1+x_2\ge4.
\]

Đối ngẫu theo dạng trên là:

\[
\max_{y\ge0}4y,
\qquad y\le3,\quad y\le2.
\]

Chọn \(y_*=2\) được cận dưới 8. Phương án gốc \((x_1,x_2)=(0,4)\) khả thi và có giá trị 8. Hai cận trùng, nên cả hai tối ưu.

Một chứng minh ngắn tương đương là:

\[
3x_1+2x_2\ge2(x_1+x_2)\ge8
\]

với mọi phương án gốc khả thi. Nhân tử đối ngẫu tổ chức kiểu chứng minh bằng tổ hợp các ràng buộc này thành một bài toán có hệ thống.

Phương án \((4,0)\) cũng khả thi nhưng có giá trị 12. Tính khả thi một mình không bảo đảm chất lượng; cận 8 giúp phân biệt một phương án hợp lệ với phương án đã được chứng nhận tối ưu.

## 11. Đối ngẫu mạnh và khe hở đối ngẫu

Khi hai giá trị tối ưu hữu hạn thỏa:

\[
\boxed{d^*=p^*,}
\]

ta nói đối ngẫu mạnh đúng. Nếu \(p^*>d^*\), có khe hở đối ngẫu dương.

Đối ngẫu mạnh không tự có nghĩa hai bên đều đạt được giá trị tối ưu. Ký hiệu \(\inf\), \(\sup\) vẫn có thể chỉ là giới hạn của những dãy phương án. Muốn một cặp chứng cứ trùng chính xác, cần thêm sự đạt được ở cả hai phía.

Một định lý đủ thường dùng là điều kiện Slater trong tối ưu lồi. Trong phiên bản đơn giản, giả sử \(X=\mathbb R^n\), \(f,g_i\) là các hàm lồi có giá trị thực trên toàn không gian, các ràng buộc đẳng thức affine. Nếu tồn tại một điểm thỏa mọi đẳng thức và:

\[
g_i(x)<0\quad\text{với mọi bất đẳng thức},
\]

đồng thời \(p^*\) hữu hạn, thì đối ngẫu mạnh đúng và có một nghiệm đối ngẫu tối ưu. Sự tồn tại nghiệm gốc vẫn cần điều kiện riêng.

Với các hàm có miền hạn chế, phát biểu tổng quát cần xét miền chung và điều kiện nội tương đối thích hợp. Không nên áp dụng phiên bản đơn giản bằng cách bỏ qua những miền logarit, căn hoặc các điều kiện giữ trong \(X\).

Điều kiện Slater là đủ, không phải điều kiện cần cho mọi trường hợp đối ngẫu mạnh. Khi không thỏa, cần phân tích riêng thay vì tự kết luận chắc chắn có khe hở.

## 12. Ví dụ khe hở dương với biến nhị phân

Xét:

\[
\min_{x\in\{0,1\}}x,
\qquad \frac12-x\le0.
\]

Chỉ \(x=1\) khả thi, nên \(p^*=1\). Giữ miền nhị phân trong \(X\), hàm Lagrange là:

\[
\mathcal L(x,\lambda)=x+\lambda\left(\frac12-x\right),
\qquad\lambda\ge0.
\]

Chỉ có hai điểm để lấy infimum:

\[
d(\lambda)=\min\left\{\frac\lambda2,\ 1-\frac\lambda2\right\}.
\]

Hàm tăng tới \(\lambda=1\) rồi giảm, nên:

\[
d^*=\frac12,\qquad p^*-d^*=\frac12.
\]

Đối ngẫu yếu vẫn đúng, nhưng không thể tìm cận bằng 1 trong họ nhân tử này. Đây là một khe hở lý thuyết, không phải chỉ do thuật toán đối ngẫu chưa chạy đủ lâu.

Nếu nới miền nhị phân thành \([0,1]\), nghiệm gốc nới lỏng là \(x=1/2\), giá trị \(1/2\), trùng cận đối ngẫu trong ví dụ. Tuy nhiên không được báo \(1/2\) là quyết định hợp lệ của bài toán nhị phân ban đầu.

Ví dụ cũng cho thấy hàm đối ngẫu lõm vẫn có thể có góc: tại \(\lambda=1\), hai điểm bên trong cùng đạt infimum và hàm đối ngẫu không khả vi ở đó.

## 13. Khe hở bằng 0 nhưng không có nhân tử tối ưu hữu hạn

Xét bài toán lồi:

\[
\min_{x\in\mathbb R}x,
\qquad x^2\le0.
\]

Miền khả thi chỉ có 0, nên \(p^*=0\). Không có điểm thỏa bất đẳng thức nghiêm, vì \(x^2<0\) là không thể.

Với \(\lambda>0\):

\[
\mathcal L(x,\lambda)=x+\lambda x^2,
\qquad
 d(\lambda)=-\frac1{4\lambda}.
\]

Với \(\lambda=0\), infimum theo \(x\) bằng \(-\infty\). Khi \(\lambda\to\infty\), \(d(\lambda)\to0\), nên \(d^*=p^*=0\), nhưng không có \(\lambda\) hữu hạn đạt 0.

Như vậy không thỏa Slater vẫn có thể không có khe hở, trong khi sự đạt được đối ngẫu thất bại. Các phát biểu “giá trị hai phía bằng nhau” và “có nhân tử đạt giá trị đó” phải được kiểm tra riêng.

Một thuật toán thấy nhân tử tăng mãi trong tình huống này không nên tự báo đã tìm được một nhân tử tối ưu hữu hạn. Nó có thể đang tiếp cận supremum không được đạt.

## 14. Bù trừ bổ sung khi hai phía đạt cùng giá trị

Giả sử \(x_*\) tối ưu gốc, \((\lambda_*,\nu_*)\) tối ưu đối ngẫu và không có khe hở. Chuỗi:

\[
d(\lambda_*,\nu_*)
\le\mathcal L(x_*,\lambda_*,\nu_*)
\le f(x_*)
\]

có hai đầu bằng nhau, nên cả hai bất đẳng thức đều thành đẳng thức.

Đẳng thức thứ hai cho:

\[
\sum_i\lambda_{*,i}g_i(x_*)=0.
\]

Vì mỗi hạng không dương, từng hạng phải bằng 0:

\[
\boxed{\lambda_{*,i}g_i(x_*)=0\quad\text{với mọi }i.}
\]

Đây là điều kiện bù trừ bổ sung. Nó nói:

- Nếu một bất đẳng thức còn chùng, \(g_i(x_*)<0\), nhân tử tương ứng bằng 0.
- Nếu nhân tử dương, ràng buộc phải hoạt động, \(g_i(x_*)=0\).

Ràng buộc hoạt động không bắt buộc có nhân tử dương. Ví dụ \(\min x^2\), \(x\ge0\), có nghiệm 0 ở biên nhưng nhân tử tối ưu bằng 0.

Đẳng thức thứ nhất của chuỗi cận còn cho biết \(x_*\) đạt infimum toàn cục của \(\mathcal L(\cdot,\lambda_*,\nu_*)\) trên \(X\). Đây là một yêu cầu mạnh hơn chỉ là điểm dừng.

## 15. KKT và chứng cứ đủ trong trường hợp lồi

Trong trường hợp khả vi, \(X=\mathbb R^n\), các điều kiện KKT là:

\[
\begin{aligned}
&g_i(x_*)\le0,\quad h_j(x_*)=0,&&\text{khả thi gốc},\\
&\lambda_*\ge0,&&\text{dấu nhân tử},\\
&\lambda_{*,i}g_i(x_*)=0,&&\text{bù trừ bổ sung},\\
&\nabla f(x_*)+
\sum_i\lambda_{*,i}\nabla g_i(x_*)+
\sum_j\nu_{*,j}\nabla h_j(x_*)=0,&&\text{điều kiện dừng}.
\end{aligned}
\]

Nếu \(f,g_i\) lồi và \(h_j\) affine, hàm Lagrange tại \(\lambda_*\ge0\) là hàm lồi theo \(x\). Điều kiện dừng khi đó chứng minh \(x_*\) đạt infimum toàn cục của Lagrange. Kết hợp tính khả thi và bù trừ bổ sung cho:

\[
d(\lambda_*,\nu_*)=f(x_*),
\]

nên cặp đó là chứng cứ tối ưu toàn cục.

Để suy ra KKT là điều kiện cần từ một nghiệm gốc, cần thêm những điều kiện chính quy phù hợp, chẳng hạn Slater trong bối cảnh lồi nêu trước. Tính đủ của một cặp đã kiểm tra đúng và tính cần để nhân tử tồn tại là hai chiều lập luận khác nhau.

Trong bài toán không lồi, điều kiện dừng KKT không tự chứng minh điểm là cực tiểu toàn cục, và không tự cho giá trị infimum của Lagrange. Những kết luận đó cần phân tích thêm.

Nếu giữ một miền \(X\) không tầm thường, điều kiện dừng phải được thay bằng điều kiện tối ưu trên \(X\) thích hợp, không chỉ viết gradient bằng 0 rồi bỏ các cận hoặc kiểu biến.

## 16. Cách nhìn điểm yên ngựa của Lagrange

Một cặp nguyên–đối ngẫu có chứng cứ toàn cục và khe hở bằng 0 có thể được mô tả bằng:

\[
\boxed{
\mathcal L(x_*,\lambda,\nu)
\le\mathcal L(x_*,\lambda_*,\nu_*)
\le\mathcal L(x,\lambda_*,\nu_*)
}
\]

với mọi \(x\in X\), \(\lambda\ge0\), \(\nu\) tự do.

Phía trái đến từ tính khả thi của \(x_*\) và bù trừ bổ sung. Phía phải nói \(x_*\) tối thiểu hóa Lagrange tại nhân tử đã chọn. Như vậy biến gốc được tối thiểu hóa, còn nhân tử tìm cách tạo cận lớn nhất.

Điều này không phải tối thiểu hóa tự do đồng thời theo cả hai nhóm biến. Nếu điểm gốc vi phạm một bất đẳng thức, tăng nhân tử không âm tương ứng có thể đẩy Lagrange lên, làm lộ vi phạm; nếu điểm khả thi, những hạng nhân tử không được dùng để nâng vượt giá trị mục tiêu của nó.

Khái niệm điểm yên ngựa ở đây là một quan hệ min–max giữa hai nhóm biến, cần được đọc theo đúng miền và dấu, không chỉ bằng một hình dạng mặt ba chiều.

## 17. Độ nhạy theo vế phải và giới hạn diễn giải

Viết các bất đẳng thức dưới dạng:

\[
g_i^0(x)\le b_i,
\]

và Lagrange dùng \(\lambda_i(g_i^0(x)-b_i)\). Nếu hàm giá trị tối ưu khả vi theo \(b\) quanh điểm đang xét và có một cấu trúc nghiệm–nhân tử phù hợp, đạo hàm theo vế phải là:

\[
\frac{\partial p^*}{\partial b_i}=-\lambda_{*,i}.
\]

Tăng \(b_i\) nới một giới hạn trên, nên đối với tối thiểu hóa có thể làm giá trị tốt hơn hoặc giữ nguyên; dấu không dương phù hợp với \(\lambda_i\ge0\).

Đó là một diễn giải cục bộ dưới các giả thiết khả vi. Khi nghiệm chuyển nhánh, có nhiều nhân tử, biến rời rạc hoặc giá trị tối ưu không trơn theo dữ liệu, một nhân tử không tự trở thành một đạo hàm duy nhất có thể dùng cho mọi mức thay đổi.

Nhân tử cũng đổi thang khi ràng buộc đổi đơn vị. Nếu nhân một ràng buộc với số dương \(\alpha\), nhân tử tương ứng được chia cho \(\alpha\) để cùng tạo một hạng Lagrange. Phải giữ công thức, dấu và đơn vị khi so sánh các giá trị số.

## 18. Tính cận đối ngẫu gần đúng một cách hợp lệ

Giả sử một bộ giải bên trong trả về \(\widetilde x\) cho một cặp nhân tử. Ta luôn có:

\[
d(\lambda,\nu)\le\mathcal L(\widetilde x,\lambda,\nu).
\]

Vế phải là cận trên của infimum bên trong. Dùng trực tiếp nó như một cận dưới của \(p^*\) có thể báo một cận sai, thậm chí vượt một phương án gốc khả thi.

Cần một cách tính infimum chính xác hoặc một cận dưới được chứng minh cho nó. Ví dụ, nếu \(\phi(x)=\mathcal L(x,\lambda,\nu)\) là \(\mu\)-lồi mạnh khả vi trên toàn \(\mathbb R^n\), \(\mu>0\), thì tại mọi \(z\):

\[
\phi(x)\ge\phi(z)+\nabla\phi(z)^{\mathsf T}(x-z)
+\frac\mu2\|x-z\|_2^2.
\]

Tối thiểu hóa vế phải theo \(x\) cho:

\[
\boxed{
d(\lambda,\nu)\ge
\phi(z)-\frac{\|\nabla\phi(z)\|_2^2}{2\mu}.
}
\]

Biểu thức này là một cận dưới hợp lệ cho giá trị đối ngẫu trong số học chính xác, nên cũng là cận dưới của \(p^*\). Cần có một \(\mu\) được bảo đảm, không chỉ một ước lượng không kiểm chứng.

Trong thực thi, sai số tính giá trị, gradient và cận cũng phải được xét nếu muốn một chứng nhận chặt. Phần dư dừng nhỏ là thông tin hữu ích, nhưng không tự thay thế cận giá trị nếu thiếu giả thiết về độ cong.

## 19. Java: báo khoảng cận cho ví dụ bậc hai

Đoạn mã sau dùng công thức đối ngẫu đã được suy ra chính xác cho \(\min x^2\), \(x\ge1\). Nó kiểm tra tính khả thi, rồi báo hai cận và khoảng cách hiện có.

```java
public class DualBoundExample {
    static double primalValue(double x) {
        if (!Double.isFinite(x) || x < 1.0) {
            throw new IllegalArgumentException(
                "Primal point must be finite and satisfy x >= 1"
            );
        }
        double value = x * x;
        if (!Double.isFinite(value)) {
            throw new ArithmeticException("Primal value overflow");
        }
        return value;
    }

    static double dualValue(double lambda) {
        if (!Double.isFinite(lambda) || lambda < 0.0) {
            throw new IllegalArgumentException(
                "Multiplier must be finite and nonnegative"
            );
        }
        double value = lambda - lambda * lambda / 4.0;
        if (!Double.isFinite(value)) {
            throw new ArithmeticException("Dual value overflow");
        }
        return value;
    }

    static void report(double x, double lambda) {
        double upper = primalValue(x);
        double lower = dualValue(lambda);
        double gap = upper - lower;
        System.out.printf(
            "x=%g, lambda=%g, lower=%g, upper=%g, gap=%g%n",
            x, lambda, lower, upper, gap
        );
    }

    public static void main(String[] args) {
        report(1.1, 1.8);
        // lower gan 0.99; upper gan 1.21; gap gan 0.22.
        report(1.0, 2.0);
        // lower=1.0; upper=1.0; gap=0.0 trong vi du nay.
    }
}
```

Cận toán học đến từ phép hoàn thành bình phương và tính khả thi, không từ tên của hàm `dualValue`. Nếu công thức được lập sai dấu hoặc bước infimum chưa được chứng minh, việc in một số làm “lower” không biến nó thành cận hợp lệ.

Với tính toán `double`, các số in ra là giá trị gần đúng. Nếu cần chứng nhận làm tròn chặt, phải kiểm soát sai số hoặc dùng cách tính bao khoảng thích hợp. Không nên tự sửa một khoảng cận âm nhỏ thành 0 rồi báo tối ưu mà chưa xác định nguyên nhân.

## 20. Cập nhật nhân tử và tính khả thi của các điểm trung gian

Giả sử \(x_z\) đạt infimum Lagrange tại nhân tử \(z=(\lambda,\nu)\). Với một bộ nhân tử khác \(z'\):

\[
d(z')\le\mathcal L(x_z,z')
=d(z)+g(x_z)^{\mathsf T}(\lambda'-\lambda)
+h(x_z)^{\mathsf T}(\nu'-\nu).
\]

Vectơ vi phạm ràng buộc tạo một siêu gradient của hàm đối ngẫu lõm. Điều này gợi ý cập nhật tăng đối ngẫu:

\[
\lambda_{k+1}=\left[\lambda_k+\eta_k g(x_k)\right]_+,
\]

và cập nhật tự do tương tự cho nhân tử đẳng thức. Dấu \([\cdot]_+\) lấy cực đại với 0 theo từng tọa độ để giữ nhân tử không âm.

Nếu một bất đẳng thức bị vi phạm, \(g_i(x_k)>0\), cập nhật tăng nhân tử của nó. Tuy nhiên các điểm \(x_k\) dùng trong bài toán bên trong có thể không khả thi gốc. Một giá trị đối ngẫu tốt không tự cung cấp phương án thực thi hợp lệ.

Hội tụ của phương pháp cập nhật cần giả thiết về bài toán, nghiệm bên trong, bước và tiêu chí. Công thức trực giác không phải một bảo đảm phổ quát. Trong báo cáo kết quả, cần giữ riêng chất lượng cận và chất lượng phương án gốc.

## 21. Trạng thái không bị chặn và không khả thi

Đối ngẫu yếu cũng giúp suy ra một số chứng cứ trạng thái:

- Nếu các giá trị đối ngẫu hợp lệ tăng tới \(+\infty\), bài toán gốc không thể có một điểm khả thi với mục tiêu hữu hạn.
- Nếu bài toán gốc không bị chặn dưới, \(p^*=-\infty\), không thể tồn tại một cận đối ngẫu hữu hạn.

Các chiều đảo không tự đúng cho mọi bài toán. Không tìm thấy phương án đối ngẫu hữu hạn chưa chứng minh gốc không bị chặn; có thể do mô hình suy biến, không khả thi hoặc hạn chế của cách giải.

Tương tự, thuật toán đối ngẫu không hội tụ trong số bước cho phép không phải chứng cứ rằng không có đối ngẫu tối ưu. Phải phân biệt trạng thái toán học của mô hình với trạng thái thực thi của thuật toán.

Một báo cáo rõ ràng nên nêu: đã có phương án gốc khả thi chưa, cận dưới dựa trên chứng cứ nào, khoảng cận hiện tại bao nhiêu và có định lý nào bảo đảm không có khe hở lý thuyết hay không.

## 22. Quy trình lập và sử dụng cận đối ngẫu

Có thể đi theo các bước:

1. Cố định chiều tối ưu, dấu bất đẳng thức và miền giữ trong \(X\).
2. Lập Lagrange với nhân tử không âm cho \(g_i\le0\), tự do cho đẳng thức.
3. Tính hoặc chặn infimum toàn cục theo \(x\) trên đúng \(X\).
4. Xác định miền nhân tử tạo giá trị hữu hạn.
5. Chứng minh đối ngẫu yếu và so với một phương án gốc đã kiểm tra khả thi.
6. Xét các điều kiện đối ngẫu mạnh và sự đạt được, không gộp hai câu hỏi.
7. Nếu dùng KKT, kiểm tra đủ tính khả thi, dấu, bù trừ và ý nghĩa tối ưu bên trong.
8. Báo khoảng cận, dung sai và những giới hạn do tính toán gần đúng.

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Đối ngẫu luôn bằng giá trị tối ưu gốc | Đối ngẫu yếu chỉ cho cận; có thể có khe hở |
| Hàm đối ngẫu chỉ lõm khi gốc lồi | Infimum của các hàm affine theo nhân tử luôn lõm |
| Điểm tối thiểu Lagrange bên trong phải khả thi gốc | Nó được xét trên \(X\), có thể vi phạm các ràng buộc đã đưa vào Lagrange |
| Giá trị Lagrange tại điểm gần dừng là cận dưới | Cần infimum toàn cục hoặc một cận dưới được chứng minh |
| Đối ngẫu mạnh tự bảo đảm có nghiệm đạt ở cả hai phía | Bình đẳng giá trị và sự đạt được cần phân biệt |
| Ràng buộc hoạt động bắt buộc nhân tử dương | Nó có thể có nhân tử bằng 0 |
| KKT ở bài toán không lồi luôn chứng minh tối ưu toàn cục | Điều kiện dừng chưa bảo đảm tối thiểu Lagrange toàn cục |
| Cận gần nhau chứng minh nghiệm gần nhau về tọa độ | Khoảng mục tiêu chưa tự cho khoảng cách biến |
| Cận tốt tự cung cấp phương án thực thi | Cần một phương án gốc khả thi riêng |

## 23. Bài tập tự kiểm tra

### Bài 1: dấu nhân tử

Với bài toán tối thiểu hóa có \(g(x)\le0\), vì sao chọn \(\lambda\ge0\) trong \(\mathcal L=f+\lambda g\)?

**Gợi ý lời giải:** Tại điểm khả thi, \(\lambda g\le0\), nên Lagrange không vượt mục tiêu. Infimum theo \(x\) vì vậy tạo cận dưới.

### Bài 2: hoàn thành bình phương

Tính hàm đối ngẫu của \(\min x^2\), \(x\ge1\).

**Gợi ý lời giải:** \(\mathcal L=x^2+\lambda(1-x)=(x-\lambda/2)^2+\lambda-\lambda^2/4\), nên \(d(\lambda)=\lambda-\lambda^2/4\), \(\lambda\ge0\).

### Bài 3: chứng nhận tối ưu

Dùng \(x=1\), \(\lambda=2\) trong bài 2 để chứng minh tối ưu toàn cục.

**Gợi ý lời giải:** Phương án gốc có giá trị 1, cận đối ngẫu cũng bằng 1. Đối ngẫu yếu kẹp mọi giá trị tối ưu giữa hai số bằng nhau.

### Bài 4: khoảng cận

Với \(x=1{,}1\), \(\lambda=1{,}8\), tính \(U,L\) và cận kém tối ưu.

**Gợi ý lời giải:** \(U=1{,}21\), \(L=0{,}99\), khoảng 0,22. Sai lệch mục tiêu của phương án không vượt 0,22 theo chứng cứ này.

### Bài 5: khe hở nhị phân

Với \(\min_{x\in\{0,1\}}x\), \(1/2-x\le0\), tìm giá trị gốc và đối ngẫu.

**Gợi ý lời giải:** Gốc chỉ có nghiệm khả thi 1, nên \(p^*=1\). Hàm đối ngẫu là \(\min(\lambda/2,1-\lambda/2)\), có supremum \(1/2\) tại \(\lambda=1\). Khe hở bằng \(1/2\).

### Bài 6: không đạt đối ngẫu

Trong \(\min x\), \(x^2\le0\), vì sao \(d^*=0\) nhưng không có nhân tử hữu hạn đạt giá trị đó?

**Gợi ý lời giải:** Với \(\lambda>0\), \(d=-1/(4\lambda)<0\); khi \(\lambda\to\infty\), giá trị tiến tới 0. Tại \(\lambda=0\), infimum là \(-\infty\).

### Bài 7: bù trừ bổ sung

Nếu \(g_i(x_*)<0\) trong một cặp tối ưu không khe hở, nhân tử phải bằng gì? Nếu \(g_i(x_*)=0\), nhân tử có bắt buộc dương không?

**Gợi ý lời giải:** Trường hợp chùng buộc \(\lambda_i=0\). Trường hợp hoạt động cho phép \(\lambda_i=0\) hoặc dương, tùy bài toán.

### Bài 8: cận trong bài toán tuyến tính

Với \(\min 3x_1+2x_2\), \(x_1+x_2\ge4\), \(x\ge0\), tìm một phương án gốc và một nhân tử đối ngẫu có cùng giá trị.

**Gợi ý lời giải:** \(x=(0,4)\) cho 8; đối ngẫu \(\max4y\), \(0\le y\le2\), chọn \(y=2\) cũng cho 8.

### Bài 9: nghiệm bên trong gần đúng

Nếu chỉ biết \(\widetilde x\) là một điểm gần dừng của Lagrange, có thể dùng \(\mathcal L(\widetilde x,\lambda,\nu)\) như cận dưới chắc chắn không?

**Gợi ý lời giải:** Không. Giá trị đó không nhỏ hơn infimum bên trong. Cần một chứng minh tối thiểu toàn cục hoặc một cận dưới hợp lệ, có xét sai số số học nếu cần chứng nhận chặt.

## 24. Những điểm cần ghi nhớ

Đối ngẫu Lagrange xây các cận bằng infimum theo biến gốc và supremum theo những nhân tử có dấu phù hợp. Với tối thiểu hóa, đối ngẫu yếu luôn đặt cận đối ngẫu không cao hơn giá trị tối ưu gốc, còn phương án gốc khả thi cho cận trên.

Đối ngẫu mạnh, sự đạt được và khe hở là những vấn đề riêng. Tính lồi cùng các điều kiện chính quy như Slater có thể cung cấp bảo đảm, nhưng một cặp cận hợp lệ trùng nhau cũng trực tiếp chứng nhận tối ưu toàn cục.

Khi dùng kết quả số, phải xác minh tính khả thi, cách tính infimum bên trong và mức sai số. Một cận được báo cần có chứng cứ của nó; một giá trị gần dừng hoặc một nhãn đầu ra chưa tự là cận toán học đáng tin.
