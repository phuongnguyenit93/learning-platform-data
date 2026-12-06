# Bài toán có ràng buộc và không có ràng buộc

Tối ưu hóa là quá trình tìm đầu vào làm cho một đại lượng mục tiêu đạt giá trị tốt nhất theo một tiêu chí đã chọn. Trong khoa học máy tính, ta thường muốn giảm thời gian chạy, giảm sai số hoặc chi phí, tăng độ chính xác, hay phân bổ tài nguyên hiệu quả. Một số bài toán cho phép chọn mọi giá trị của biến; một số bài toán chỉ chấp nhận những lựa chọn thỏa giới hạn về ngân sách, dung lượng, năng lực xử lý hoặc quy tắc nghiệp vụ.

Sự khác nhau đó tạo thành hai nhóm cơ bản: **tối ưu hóa không có ràng buộc** và **tối ưu hóa có ràng buộc**. Bài học này trình bày cách mô hình hóa hai nhóm bài toán, nhận diện nghiệm tối ưu và hiểu vai trò của điều kiện đạo hàm, nhân tử Lagrange, điều kiện Karush–Kuhn–Tucker (KKT) cùng tính lồi.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Các công cụ tối ưu hóa kết nối giải tích, đại số tuyến tính và lập luận toán học để giải những bài toán lựa chọn và phân bổ trong hệ thống tính toán.

## 1. Mô hình tổng quát của một bài toán tối ưu

Một bài toán tối ưu thường có ba thành phần:

1. **Biến quyết định:** những giá trị ta được phép lựa chọn.
2. **Hàm mục tiêu:** đại lượng cần tối thiểu hóa hoặc tối đa hóa.
3. **Miền khả thi:** tập hợp các lựa chọn được phép.

Với vectơ biến quyết định:

\[
\mathbf x=(x_1,x_2,\ldots,x_n),
\]

ta có thể viết bài toán tối thiểu hóa tổng quát:

\[
\boxed{
\begin{aligned}
\text{minimize}\quad & f(\mathbf x)\\
\text{subject to}\quad
&g_i(\mathbf x)\leq0,\quad i=1,\ldots,m,\\
&h_j(\mathbf x)=0,\quad j=1,\ldots,p.
\end{aligned}
}
\]

Ở đây:

- \(f(\mathbf x)\) là hàm mục tiêu.
- \(g_i(\mathbf x)\leq0\) là các ràng buộc bất đẳng thức.
- \(h_j(\mathbf x)=0\) là các ràng buộc đẳng thức.
- \(m,p\) lần lượt là số ràng buộc bất đẳng thức và đẳng thức.

**Miền khả thi** là:

\[
\mathcal F=
\{\mathbf x:
g_i(\mathbf x)\leq0,\ h_j(\mathbf x)=0
\text{ với mọi }i,j\}.
\]

Một điểm \(\mathbf x\in\mathcal F\) được gọi là điểm khả thi. Điểm nằm ngoài \(\mathcal F\) vi phạm ít nhất một ràng buộc và không phải nghiệm hợp lệ của bài toán.

Với bài toán tối đa hóa, ta có thể đổi sang tối thiểu hóa hàm đối:

\[
\max_{\mathbf x\in\mathcal F} f(\mathbf x)
\quad\Longleftrightarrow\quad
\min_{\mathbf x\in\mathcal F} -f(\mathbf x).
\]

Vì vậy, nhiều lý thuyết có thể trình bày thống nhất cho bài toán tối thiểu hóa.

## 2. Bài toán không có ràng buộc

Bài toán không có ràng buộc chỉ yêu cầu tối ưu hàm mục tiêu trên toàn bộ miền xác định \(\mathcal D\) của nó:

\[
\boxed{\min_{\mathbf x\in\mathcal D} f(\mathbf x).}
\]

Không có điều kiện \(g_i\) hoặc \(h_j\) bổ sung giới hạn lựa chọn. Nếu hàm được xác định trên toàn bộ \(\mathbb R^n\), ta có thể lấy \(\mathcal D=\mathbb R^n\). Ta tìm điểm mà hàm đạt giá trị nhỏ nhất, nếu điểm đó tồn tại.

### Điểm dừng và điều kiện bậc nhất

Nếu \(f:\mathbb R^n\to\mathbb R\) khả vi và \(\mathbf x^*\) là một cực tiểu địa phương nằm bên trong miền xác định mở, thì điều kiện cần bậc nhất là:

\[
\boxed{\nabla f(\mathbf x^*)=\mathbf0.}
\]

Gradient:

\[
\nabla f(\mathbf x)=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{bmatrix}
\]

là vectơ chứa các đạo hàm riêng bậc nhất. Điều kiện gradient bằng 0 nói rằng mọi hướng tọa độ đều không có biến thiên bậc nhất tại điểm dừng.

Điều kiện này cũng đúng với cực đại địa phương ở bên trong miền. Tuy nhiên, nó chỉ là điều kiện cần: điểm dừng có thể là cực tiểu, cực đại hoặc điểm yên ngựa.

Nếu miền xác định có biên, một nghiệm tối ưu có thể nằm trên biên mà gradient không bằng 0. Khi đó phải xét biên như một phần của bài toán có ràng buộc.

### Ví dụ: tối thiểu hóa một hàm bậc hai

Xét:

\[
f(x,y)=(x-2)^2+2(y+1)^2.
\]

Đạo hàm riêng:

\[
f_x=2(x-2),\qquad
f_y=4(y+1).
\]

Điều kiện gradient bằng 0:

\[
2(x-2)=0,\qquad4(y+1)=0.
\]

Suy ra:

\[
(x^*,y^*)=(2,-1).
\]

Vì hai bình phương đều không âm:

\[
f(x,y)\geq0
\]

và chỉ bằng 0 tại \((2,-1)\). Do đó đây là cực tiểu toàn cục duy nhất:

\[
\boxed{f(2,-1)=0.}
\]

## 3. Điều kiện bậc hai và ma trận Hessian

Để phân loại một điểm dừng, ta xét các đạo hàm bậc hai. Với hàm hai biến, ma trận Hessian là:

\[
\boxed{
H_f(x,y)=
\begin{bmatrix}
f_{xx}&f_{xy}\\
f_{yx}&f_{yy}
\end{bmatrix}.
}
\]

Với hàm \(n\) biến, Hessian là ma trận \(n\times n\) chứa mọi đạo hàm riêng bậc hai.

Nếu các đạo hàm hỗn hợp liên tục, Hessian đối xứng. Tại một điểm dừng:

- Hessian xác định dương (positive definite) là điều kiện đủ cho cực tiểu địa phương nghiêm ngặt.
- Hessian xác định âm (negative definite) là điều kiện đủ cho cực đại địa phương nghiêm ngặt.
- Hessian không xác định (indefinite) cho biết điểm dừng là điểm yên ngựa.
- Hessian bán xác định (positive semidefinite hoặc negative semidefinite) có thể chưa đủ để kết luận; cần xét thêm các số hạng bậc cao hoặc cấu trúc hàm.

### Kiểm tra với hàm hai biến

Với Hessian đối xứng:

\[
H=
\begin{bmatrix}
A&B\\B&C
\end{bmatrix},
\]

đặt:

\[
D=AC-B^2.
\]

Tại điểm dừng:

- Nếu \(D>0\) và \(A>0\), có cực tiểu địa phương nghiêm ngặt.
- Nếu \(D>0\) và \(A<0\), có cực đại địa phương nghiêm ngặt.
- Nếu \(D<0\), là điểm yên ngựa.
- Nếu \(D=0\), phép kiểm tra này chưa kết luận được.

### Ví dụ: điểm yên ngựa

Xét:

\[
f(x,y)=x^2-y^2.
\]

Gradient:

\[
\nabla f=(2x,-2y).
\]

Điểm dừng duy nhất là \((0,0)\). Hessian:

\[
H_f=
\begin{bmatrix}
2&0\\0&-2
\end{bmatrix}.
\]

Hessian có một trị riêng dương và một trị riêng âm, nên không xác định. Thật vậy:

- Trên đường \(y=0\), \(f(x,0)=x^2\geq0\).
- Trên đường \(x=0\), \(f(0,y)=-y^2\leq0\).

Trong mọi lân cận của gốc đều có giá trị lớn hơn và nhỏ hơn \(f(0,0)=0\). Vì vậy gốc là điểm yên ngựa, không phải cực trị.

## 4. Cực tiểu địa phương và cực tiểu toàn cục

Điểm \(\mathbf x^*\) là **cực tiểu địa phương** nếu tồn tại một lân cận của nó sao cho:

\[
f(\mathbf x^*)\leq f(\mathbf x)
\]

với mọi \(\mathbf x\) trong lân cận đó thuộc miền khả thi.

Điểm \(\mathbf x^*\) là **cực tiểu toàn cục** nếu:

\[
\boxed{
f(\mathbf x^*)\leq f(\mathbf x)
\quad\text{với mọi }\mathbf x\in\mathcal F.
}
\]

Mọi cực tiểu toàn cục đều là cực tiểu địa phương, nhưng cực tiểu địa phương không nhất thiết là cực tiểu toàn cục.

Tương tự, ta định nghĩa cực đại địa phương và cực đại toàn cục bằng cách đảo chiều bất đẳng thức.

### Sự tồn tại của nghiệm tối ưu

Một điều kiện đủ thường dùng là định lý Weierstrass:

Nếu miền khả thi \(\mathcal F\) khác rỗng và compact (đóng, bị chặn trong không gian hữu hạn chiều), còn \(f\) liên tục trên \(\mathcal F\), thì \(f\) đạt cả giá trị nhỏ nhất và lớn nhất trên \(\mathcal F\).

Điều kiện này bảo đảm nghiệm tồn tại, nhưng không nói nghiệm duy nhất. Nếu miền không compact, hàm vẫn có thể có cực trị, song cần lập luận riêng.

## 5. Bài toán có ràng buộc

Bài toán có ràng buộc giới hạn các lựa chọn bằng một hoặc nhiều điều kiện:

\[
\boxed{
\begin{aligned}
\text{minimize}\quad &f(\mathbf x)\\
\text{subject to}\quad
&g_i(\mathbf x)\leq0,\\
&h_j(\mathbf x)=0.
\end{aligned}
}
\]

Ví dụ:

- Ngân sách: tổng chi phí không vượt quá một mức cho trước.
- Dung lượng: tổng bộ nhớ sử dụng không vượt quá RAM hiện có.
- Tài nguyên: số lõi CPU hoặc số máy chủ được phân bổ không vượt quá giới hạn.
- Quy tắc nghiệp vụ: tổng tỷ lệ phân bổ phải bằng 1.
- Ràng buộc vật lý: các biến phải không âm hoặc nằm trong một khoảng.

Ràng buộc có thể là tuyến tính hoặc phi tuyến, lồi hoặc không lồi. Cấu trúc ràng buộc ảnh hưởng trực tiếp đến cách giải và khả năng bảo đảm nghiệm tối ưu toàn cục.

### Ví dụ về miền khả thi

Xét:

\[
\begin{aligned}
\text{minimize}\quad &(x-3)^2+(y-2)^2\\
\text{subject to}\quad &x\geq0,\\
&y\geq0,\\
&x+y\leq3.
\end{aligned}
\]

Miền khả thi là tam giác trong góc phần tư thứ nhất, bị chặn bởi hai trục tọa độ và đường \(x+y=3\). Điểm không ràng buộc \((3,2)\) không khả thi vì \(3+2>3\). Nghiệm tối ưu có ràng buộc phải nằm trong tam giác đó.

## 6. Ràng buộc đẳng thức và nhân tử Lagrange

Xét bài toán:

\[
\boxed{
\begin{aligned}
\text{minimize}\quad &f(\mathbf x)\\
\text{subject to}\quad &h(\mathbf x)=0.
\end{aligned}
}
\]

Tại nghiệm tối ưu trơn nằm trên mặt ràng buộc, gradient của hàm mục tiêu thường vuông góc với các hướng tiếp tuyến khả thi. Điều này dẫn đến phương pháp **nhân tử Lagrange**.

Với một ràng buộc đẳng thức \(h(\mathbf x)=0\), định nghĩa hàm Lagrange:

\[
\boxed{
\mathcal L(\mathbf x,\lambda)
=f(\mathbf x)+\lambda h(\mathbf x).
}
\]

Điều kiện dừng Lagrange:

\[
\boxed{
\nabla_{\mathbf x}\mathcal L
=\nabla f(\mathbf x)+\lambda\nabla h(\mathbf x)
=\mathbf0,
}
\]

kết hợp với:

\[
h(\mathbf x)=0.
\]

Ở đây \(\lambda\) là nhân tử Lagrange. Với nhiều ràng buộc đẳng thức \(h_j(\mathbf x)=0\), ta dùng:

\[
\mathcal L(\mathbf x,\boldsymbol\lambda)
=f(\mathbf x)+\sum_{j=1}^{p}\lambda_jh_j(\mathbf x).
\]

Điều kiện dừng trở thành:

\[
\nabla f(\mathbf x)
+\sum_{j=1}^{p}\lambda_j\nabla h_j(\mathbf x)
=\mathbf0.
\]

Các điều kiện này là điều kiện cần tại nghiệm tối ưu trơn khi gradient các ràng buộc đẳng thức độc lập tuyến tính (một điều kiện chính quy phù hợp). Chúng tạo ra các điểm ứng viên; cần kiểm tra tính khả thi và so sánh giá trị mục tiêu để xác định cực trị.

### Ví dụ: điểm gần gốc nhất trên một đường thẳng

Tìm điểm trên đường \(x+y=4\) gần gốc tọa độ nhất. Bình phương khoảng cách đến gốc là:

\[
f(x,y)=x^2+y^2.
\]

Ràng buộc:

\[
h(x,y)=x+y-4=0.
\]

Hàm Lagrange:

\[
\mathcal L=x^2+y^2+\lambda(x+y-4).
\]

Điều kiện dừng:

\[
\begin{cases}
2x+\lambda=0,\\
2y+\lambda=0,\\
x+y=4.
\end{cases}
\]

Hai phương trình đầu cho \(x=y\). Kết hợp ràng buộc:

\[
x=y=2.
\]

Vậy điểm gần gốc nhất là:

\[
\boxed{(2,2)}
\]

và khoảng cách nhỏ nhất là:

\[
\sqrt{2^2+2^2}=2\sqrt2.
\]

Do \(x^2+y^2\) lồi nghiêm ngặt và ràng buộc là affine, đây là nghiệm tối ưu toàn cục duy nhất.

## 7. Ràng buộc bất đẳng thức và điều kiện KKT

Với ràng buộc bất đẳng thức, nghiệm tối ưu có thể nằm:

- Bên trong miền khả thi, nơi ràng buộc chưa chạm biên.
- Trên biên của miền khả thi, nơi một hoặc nhiều ràng buộc đang hoạt động.

Một ràng buộc \(g_i(\mathbf x)\leq0\) được gọi là **đang hoạt động** tại \(\mathbf x^*\) nếu:

\[
g_i(\mathbf x^*)=0.
\]

Nếu \(g_i(\mathbf x^*)<0\), ràng buộc đó không hoạt động tại điểm đang xét.

Đối với bài toán tối thiểu hóa:

\[
\begin{aligned}
\text{minimize}\quad &f(\mathbf x)\\
\text{subject to}\quad
&g_i(\mathbf x)\leq0,\quad i=1,\ldots,m,\\
&h_j(\mathbf x)=0,\quad j=1,\ldots,p,
\end{aligned}
\]

ta lập Lagrangian:

\[
\boxed{
\mathcal L(\mathbf x,\boldsymbol\lambda,\boldsymbol\nu)
=f(\mathbf x)
+\sum_{i=1}^{m}\lambda_i g_i(\mathbf x)
+\sum_{j=1}^{p}\nu_j h_j(\mathbf x).
}
\]

Trong quy ước này, nhân tử bất đẳng thức phải thỏa \(\lambda_i\geq0\), còn nhân tử đẳng thức \(\nu_j\) không bị giới hạn dấu.

**Điều kiện Karush–Kuhn–Tucker (KKT)** gồm bốn nhóm:

### 1. Khả thi nguyên thủy (primal feasibility)

\[
g_i(\mathbf x^*)\leq0,\qquad
h_j(\mathbf x^*)=0.
\]

Điểm phải thỏa tất cả ràng buộc ban đầu.

### 2. Khả thi đối ngẫu (dual feasibility)

\[
\lambda_i^*\geq0.
\]

Các nhân tử của ràng buộc bất đẳng thức không âm theo quy ước tối thiểu hóa ở trên.

### 3. Điều kiện dừng (stationarity)

\[
\boxed{
\nabla f(\mathbf x^*)
+\sum_i\lambda_i^*\nabla g_i(\mathbf x^*)
+\sum_j\nu_j^*\nabla h_j(\mathbf x^*)
=\mathbf0.
}
\]

### 4. Bù trừ (complementary slackness)

\[
\boxed{
\lambda_i^*g_i(\mathbf x^*)=0
\quad\text{với mọi }i.
}
\]

Điều kiện bù trừ nói rằng với mỗi ràng buộc bất đẳng thức, ít nhất một trong hai điều sau đúng:

- Ràng buộc còn dư độ chùng, \(g_i(\mathbf x^*)<0\), nên \(\lambda_i^*=0\).
- Ràng buộc đang hoạt động, \(g_i(\mathbf x^*)=0\), và nhân tử có thể dương.

KKT là công cụ trung tâm để phân tích nghiệm có ràng buộc. Với bài toán tổng quát không lồi, KKT thường là điều kiện cần dưới một điều kiện chính quy; nghiệm thỏa KKT chưa chắc là tối ưu toàn cục.

## 8. Ví dụ KKT với một ràng buộc biên

Xét bài toán:

\[
\begin{aligned}
\text{minimize}\quad &f(x)=(x-3)^2\\
\text{subject to}\quad &x\leq1.
\end{aligned}
\]

Viết ràng buộc theo dạng \(g(x)\leq0\):

\[
g(x)=x-1\leq0.
\]

Lagrangian:

\[
\mathcal L(x,\lambda)=(x-3)^2+\lambda(x-1).
\]

Điều kiện KKT:

\[
\begin{cases}
2(x-3)+\lambda=0, &\text{(dừng)},\\
x-1\leq0, &\text{(khả thi)},\\
\lambda\geq0, &\text{(đối ngẫu)},\\
\lambda(x-1)=0. &\text{(bù trừ)}
\end{cases}
\]

Nghiệm không ràng buộc của hàm mục tiêu là \(x=3\), nhưng không khả thi. Tại nghiệm có ràng buộc, biên \(x=1\) hoạt động. Thay \(x=1\) vào điều kiện dừng:

\[
2(1-3)+\lambda=0
\quad\Rightarrow\quad
\lambda=4.
\]

Các điều kiện còn lại cũng được thỏa. Vì hàm mục tiêu lồi nghiêm ngặt và miền khả thi \((-\infty,1]\) lồi, nghiệm:

\[
\boxed{x^*=1,\qquad f(x^*)=4}
\]

là cực tiểu toàn cục duy nhất.

## 9. Tính lồi và vai trò của nó

Một hàm \(f\) trên miền lồi \(\mathcal C\) được gọi là **lồi** nếu với mọi \(\mathbf x,\mathbf y\in\mathcal C\) và \(t\in[0,1]\):

\[
\boxed{
f(t\mathbf x+(1-t)\mathbf y)
\leq tf(\mathbf x)+(1-t)f(\mathbf y).
}
\]

Hình dung hình học: đoạn thẳng nối hai điểm trên đồ thị nằm phía trên hoặc trùng với đồ thị của hàm.

Nếu \(f\) khả vi trên miền lồi, điều kiện tương đương thường dùng là:

\[
f(\mathbf y)\geq
f(\mathbf x)+
\nabla f(\mathbf x)^T(\mathbf y-\mathbf x).
\]

Với hàm hai lần khả vi trên miền lồi, Hessian bán xác định dương tại mọi điểm là điều kiện đủ để hàm lồi; trong miền mở lồi, đây cũng là điều kiện cần.

### Hàm lồi nghiêm ngặt

Hàm lồi nghiêm ngặt nếu bất đẳng thức định nghĩa là nghiêm ngặt với hai điểm phân biệt và \(0<t<1\). Hàm lồi nghiêm ngặt có nhiều nhất một nghiệm cực tiểu toàn cục trên miền lồi.

### Bài toán tối ưu lồi

Một bài toán tối thiểu hóa là bài toán lồi tiêu chuẩn nếu:

- Hàm mục tiêu \(f\) lồi.
- Các hàm ràng buộc bất đẳng thức \(g_i\) lồi.
- Các ràng buộc đẳng thức \(h_j\) là affine (tuyến tính cộng hằng số).

Khi đó miền khả thi là tập lồi. Mọi cực tiểu địa phương đều là cực tiểu toàn cục. Nếu hàm mục tiêu lồi nghiêm ngặt trên miền khả thi lồi, nghiệm tối ưu toàn cục nếu tồn tại là duy nhất.

Tính lồi rất quan trọng vì nó biến một bài toán có thể có nhiều cực trị địa phương thành bài toán có cấu trúc dễ phân tích hơn.

## 10. KKT trong bài toán lồi

Với bài toán lồi khả vi, nếu tồn tại một điểm thỏa điều kiện Slater (một điểm thỏa nghiêm ngặt mọi bất đẳng thức lồi và thỏa các đẳng thức affine), thì điều kiện chính quy được bảo đảm trong nhiều dạng bài toán chuẩn.

Trong bối cảnh đó, các điều kiện KKT là điều kiện cần và đủ cho tối ưu toàn cục:

- Nếu một điểm khả thi và các nhân tử thỏa KKT, điểm đó là nghiệm tối ưu toàn cục.
- Nếu một nghiệm tối ưu tồn tại, có thể tìm được các nhân tử KKT dưới điều kiện chính quy thích hợp.

Không nên áp dụng kết luận này cho mọi bài toán phi lồi. Trong bài toán phi lồi, một điểm thỏa KKT có thể là cực tiểu địa phương, cực đại địa phương, điểm yên ngựa hoặc một điểm dừng khác.

### Điều kiện chính quy

Trong bài toán tổng quát, điều kiện KKT cần những giả thiết chính quy về gradient của các ràng buộc tại nghiệm. Một ví dụ là điều kiện độc lập tuyến tính của các gradient ràng buộc đang hoạt động (LICQ). Điều kiện Slater thường được dùng cho bài toán lồi với bất đẳng thức lồi và đẳng thức affine.

Các điều kiện này giúp tránh kết luận KKT khi hình học của miền khả thi bị suy biến. Trong bài nhập môn, có thể dùng KKT để tìm ứng viên, nhưng khi chứng minh tính cần hoặc đủ phải nêu rõ giả thiết.

## 11. So sánh tối ưu hóa có ràng buộc và không có ràng buộc

| Khía cạnh | Không có ràng buộc | Có ràng buộc |
|---|---|---|
| Miền tìm kiếm | Miền xác định của hàm | Giao các điều kiện khả thi |
| Điều kiện bậc nhất cơ bản | \(\nabla f=0\) tại nghiệm trong | KKT hoặc Lagrange khi đủ điều kiện |
| Biên miền | Có thể phải xét riêng | Là phần quan trọng của miền khả thi |
| Biến quyết định | Tự do trong miền xác định | Phải thỏa các giới hạn |
| Khó khăn chính | Nhiều điểm dừng, cực trị địa phương | Thêm hình học ràng buộc và tính khả thi |
| Ví dụ | Tìm tham số làm mất mát nhỏ nhất | Tối thiểu mất mát với giới hạn bộ nhớ |

Một bài toán không có ràng buộc có thể trở thành bài toán có ràng buộc nếu miền xác định hoặc yêu cầu nghiệp vụ giới hạn biến. Ngược lại, một số ràng buộc có thể được xử lý bằng cách thay biến hoặc dùng phép chiếu, nhưng không phải lúc nào cũng loại bỏ được ràng buộc một cách đơn giản.

## 12. Ví dụ phân bổ tài nguyên

Một hệ thống có hai tác vụ cần phân bổ tài nguyên \(x\) và \(y\). Giả sử mô hình chi phí là:

\[
C(x,y)=(x-4)^2+(y-1)^2.
\]

Tổng tài nguyên không được vượt quá 3:

\[
x+y\leq3,\qquad x\geq0,\quad y\geq0.
\]

Không ràng buộc, chi phí nhỏ nhất tại \((4,1)\), nhưng điểm này cần tổng tài nguyên 5 nên không khả thi.

Vì hàm mục tiêu đo bình phương khoảng cách đến \((4,1)\), nghiệm khả thi gần điểm đó nhất nằm trên biên \(x+y=3\). Dùng nhân tử Lagrange cho ràng buộc đang hoạt động:

\[
\mathcal L=(x-4)^2+(y-1)^2+\lambda(x+y-3).
\]

Điều kiện dừng:

\[
\begin{cases}
2(x-4)+\lambda=0,\\
2(y-1)+\lambda=0,\\
x+y=3.
\end{cases}
\]

Từ hai phương trình đầu:

\[
x-4=y-1
\quad\Rightarrow\quad x-y=3.
\]

Kết hợp \(x+y=3\):

\[
x=3,\qquad y=0.
\]

Tại điểm này, ràng buộc không âm của \(y\) cũng đang hoạt động. Có thể kiểm tra đầy đủ bằng KKT với:

\[
g_1=x+y-3,\qquad g_2=-x,\qquad g_3=-y.
\]

Gradient của hàm mục tiêu tại \((3,0)\) là \((-2,-2)\). Chọn các nhân tử:

\[
\lambda_1=2,\qquad\lambda_2=0,\qquad\lambda_3=0.
\]

Khi đó điều kiện dừng:

\[
(-2,-2)+2(1,1)+0(-1,0)+0(0,-1)=(0,0),
\]

và điều kiện bù trừ được thỏa cho cả ba ràng buộc. Các nhân tử đều không âm. Vì hàm mục tiêu lồi nghiêm ngặt và miền khả thi lồi, điều kiện KKT xác nhận đây là nghiệm tối ưu toàn cục duy nhất.

Giá trị mục tiêu:

\[
C(3,0)=(3-4)^2+(0-1)^2=2.
\]

Điểm \((3,0)\) là điểm khả thi gần \((4,1)\) nhất trong tam giác \(x\geq0,y\geq0,x+y\leq3\), nên là nghiệm tối ưu toàn cục. Ví dụ cho thấy nghiệm không ràng buộc có thể không hợp lệ và ràng buộc làm thay đổi nghiệm tối ưu.

## 13. Các phương pháp giải thường gặp

Không có một thuật toán duy nhất phù hợp cho mọi bài toán. Ta chọn phương pháp dựa trên tính trơn, tính lồi, kích thước, cấu trúc ràng buộc và độ chính xác cần thiết.

### Gradient descent cho bài toán không ràng buộc

Với hàm khả vi, một bước gradient descent là:

\[
\boxed{
\mathbf x_{k+1}
=\mathbf x_k-\eta_k\nabla f(\mathbf x_k),
}
\]

trong đó \(\eta_k>0\) là kích thước bước.

Gradient chỉ hướng tăng nhanh nhất tại điểm hiện tại, nên đi theo hướng âm gradient là hướng giảm nhanh nhất cục bộ theo chuẩn Euclid. Việc chọn bước quá lớn có thể làm thuật toán dao động hoặc phân kỳ; bước quá nhỏ khiến hội tụ chậm.

Gradient descent thường chỉ bảo đảm hội tụ đến điểm dừng dưới những giả thiết phù hợp. Với hàm lồi, điểm dừng là tối ưu toàn cục; với hàm phi lồi, thuật toán có thể dừng ở cực tiểu địa phương hoặc điểm dừng khác.

### Gradient có chiếu cho ràng buộc đơn giản

Nếu miền khả thi \(\mathcal F\) là tập lồi và phép chiếu lên \(\mathcal F\) tính được, có thể dùng:

\[
\boxed{
\mathbf x_{k+1}
=\Pi_{\mathcal F}
\left(\mathbf x_k-\eta_k\nabla f(\mathbf x_k)\right),
}
\]

trong đó \(\Pi_{\mathcal F}(\mathbf z)\) là điểm trong \(\mathcal F\) gần \(\mathbf z\) nhất theo khoảng cách Euclid.

Phép chiếu đưa bước cập nhật trở lại miền khả thi. Ví dụ, nếu \(\mathcal F=[0,1]^n\), phép chiếu có thể thực hiện bằng cách chặn từng tọa độ vào đoạn \([0,1]\).

### Nhân tử Lagrange và KKT

Khi có ràng buộc trơn, ta giải hệ điều kiện Lagrange hoặc KKT để tìm các điểm ứng viên. Sau đó kiểm tra:

- Tính khả thi.
- Dấu của các nhân tử.
- Điều kiện bù trừ.
- Điều kiện bậc hai hoặc tính lồi.

### Phương pháp phạt

Một cách tiếp cận là chuyển vi phạm ràng buộc thành chi phí bổ sung trong hàm mục tiêu. Ví dụ với \(g_i(\mathbf x)\leq0\):

\[
F_\rho(\mathbf x)
=f(\mathbf x)+
\rho\sum_i\max(0,g_i(\mathbf x))^2,
\]

trong đó \(\rho>0\) là hệ số phạt.

Khi ràng buộc bị vi phạm, số hạng phạt tăng. Tăng \(\rho\) khiến thuật toán ưu tiên tính khả thi hơn, nhưng có thể làm bài toán số trở nên kém điều kiện. Nghiệm của bài toán phạt với \(\rho\) hữu hạn nói chung có thể vẫn vi phạm ràng buộc một lượng nhỏ.

### Phương pháp rào cản

Với ràng buộc \(g_i(\mathbf x)<0\), một hàm rào cản logarit thường dùng là:

\[
F_\mu(\mathbf x)
=f(\mathbf x)-\mu\sum_i\ln(-g_i(\mathbf x)),
\qquad\mu>0.
\]

Hàm chỉ xác định bên trong miền thỏa nghiêm ngặt các bất đẳng thức. Khi tiến gần biên \(g_i(\mathbf x)=0\), số hạng rào cản tăng mạnh. Giảm dần \(\mu\) có thể đưa nghiệm của bài toán phụ tiến gần nghiệm tối ưu ban đầu dưới những giả thiết phù hợp.

## 14. Chọn mô hình và phương pháp

Trước khi giải, cần xác định rõ:

1. Đại lượng nào thật sự cần tối thiểu hóa hoặc tối đa hóa?
2. Biến nào là biến quyết định, biến nào là dữ liệu cố định?
3. Mỗi giới hạn là đẳng thức hay bất đẳng thức?
4. Miền khả thi có khác rỗng không?
5. Hàm mục tiêu và các ràng buộc có khả vi không?
6. Hàm mục tiêu và miền khả thi có lồi không?
7. Nghiệm cần chính xác tuyệt đối, gần đúng hay chỉ cần đạt một ngưỡng?
8. Có thể kiểm tra nghiệm bằng cách thế ngược vào các ràng buộc không?

Một mô hình tốt cần phản ánh đúng ý nghĩa của bài toán. Ràng buộc bị bỏ sót có thể tạo nghiệm không dùng được; ràng buộc đặt quá chặt có thể làm miền khả thi rỗng.

## 15. Kiểm tra nghiệm tối ưu

Sau khi thuật toán trả về \(\mathbf x^*\), không nên chỉ dựa vào giá trị hàm mục tiêu. Hãy kiểm tra:

- **Tính khả thi:** mọi ràng buộc có được thỏa trong sai số cho phép không?
- **Điều kiện dừng:** gradient hoặc residual của hệ KKT có đủ nhỏ không?
- **Điều kiện đối ngẫu:** các nhân tử bất đẳng thức có không âm không?
- **Bù trừ:** tích \(\lambda_i g_i(\mathbf x^*)\) có gần 0 không?
- **Độ ổn định:** thay đổi nhỏ dữ liệu đầu vào có làm nghiệm thay đổi quá lớn không?
- **Tính tối ưu:** có chứng minh lồi, cận dưới/cận trên hoặc so sánh ứng viên để hỗ trợ kết luận toàn cục không?

Trong tính toán số, các đẳng thức thường được kiểm tra với dung sai, ví dụ:

\[
|h_j(\mathbf x^*)|\leq\varepsilon_{\text{eq}},
\]

và bất đẳng thức:

\[
g_i(\mathbf x^*)\leq\varepsilon_{\text{ineq}}.
\]

Dung sai phải phù hợp với thang đo, đơn vị và yêu cầu của ứng dụng; không có một giá trị duy nhất phù hợp cho mọi bài toán.

## 16. Diễn giải nhân tử Lagrange và giá trị bóng

Nhân tử của ràng buộc có thể diễn giải mức thay đổi của giá trị tối ưu khi giới hạn ràng buộc thay đổi nhẹ. Đại lượng này thường được gọi là **giá trị bóng** (shadow price) trong tối ưu hóa tài nguyên.

Ví dụ, xét:

\[
V(B)=\min_{\mathbf x}f(\mathbf x)
\quad\text{với}\quad c(\mathbf x)\leq B.
\]

Trong điều kiện chính quy và khi nghiệm thay đổi trơn theo \(B\), đạo hàm \(V'(B)\) liên hệ với nhân tử tối ưu của ràng buộc. Với quy ước Lagrangian:

\[
\mathcal L=f(\mathbf x)+\lambda(c(\mathbf x)-B),
\]

định lý bao hàm cho:

\[
V'(B)=-\lambda^*
\]

trong trường hợp nghiệm và giá trị tối ưu khả vi theo \(B\).

Nếu \(\lambda^*>0\), ràng buộc đang hoạt động và nới giới hạn \(B\) một lượng nhỏ có thể làm giá trị tối thiểu giảm xấp xỉ \(\lambda^*\) lần lượng nới. Đây là diễn giải cục bộ; cần thỏa các giả thiết về tính khả vi và ổn định của nghiệm.

## 17. Ứng dụng trong khoa học máy tính

### Huấn luyện mô hình học máy

Một mô hình thường tối thiểu hóa hàm mất mát:

\[
\min_{\boldsymbol\theta}L(\boldsymbol\theta).
\]

Nếu có điều kiện về chuẩn trọng số hoặc ngân sách tham số:

\[
\|\boldsymbol\theta\|_2^2\leq C,
\]

thì bài toán trở thành tối ưu hóa có ràng buộc. Một cách tương đương trong một số thiết lập là đưa chuẩn vào hàm mục tiêu dưới dạng regularization, nhưng hai cách biểu diễn cần được phân biệt khi diễn giải tham số và điều kiện tối ưu.

### Phân bổ tài nguyên

Một hệ thống có thể tối thiểu hóa độ trễ hoặc chi phí trong khi giới hạn CPU, RAM, băng thông và năng lượng. Các ràng buộc mô tả tài nguyên hữu hạn, còn hàm mục tiêu thể hiện tiêu chí hiệu quả.

### Lập lịch

Lập lịch tác vụ có thể tối thiểu hóa tổng thời gian hoàn thành hoặc độ trễ, với ràng buộc mỗi máy chỉ xử lý một số tác vụ tại một thời điểm. Bài toán thực tế thường có biến nguyên hoặc biến nhị phân nên không còn là bài toán tối ưu trơn liên tục đơn giản.

### Xử lý tín hiệu và đồ họa

Khôi phục tín hiệu có thể tối thiểu hóa sai số giữa dữ liệu quan sát và tín hiệu ước lượng, đồng thời áp dụng ràng buộc về biên độ, tính không âm hoặc cấu trúc thưa.

### Cơ sở dữ liệu và truy vấn

Bộ tối ưu truy vấn lựa chọn thứ tự nối bảng, chỉ mục và kế hoạch thực thi để giảm chi phí ước lượng. Các lựa chọn phải thỏa ngữ nghĩa truy vấn và giới hạn tài nguyên của hệ thống.

## 18. Những lỗi thường gặp

- **Nhầm điểm dừng với nghiệm tối ưu:** gradient bằng 0 chỉ xác định ứng viên trong bài toán không ràng buộc trơn.
- **Bỏ qua biên:** nghiệm tối ưu có ràng buộc thường nằm trên biên, nơi gradient của hàm mục tiêu không nhất thiết bằng 0.
- **Không kiểm tra tính khả thi:** nghiệm không thỏa ràng buộc không phải nghiệm hợp lệ.
- **Đảo dấu ràng buộc KKT:** với bài toán tối thiểu hóa và quy ước \(g_i\leq0\), nhân tử tương ứng phải không âm.
- **Bỏ điều kiện bù trừ:** chỉ kiểm tra dừng và dấu nhân tử là chưa đủ để hoàn thành KKT.
- **Cho rằng KKT luôn đủ:** với bài toán phi lồi, KKT nói chung không bảo đảm tối ưu toàn cục.
- **Quên điều kiện chính quy:** điều kiện KKT cần giả thiết phù hợp để là điều kiện cần tại nghiệm.
- **Nhầm lồi với lồi nghiêm ngặt:** lồi bảo đảm cực tiểu địa phương là toàn cục; lồi nghiêm ngặt giúp bảo đảm tính duy nhất nếu nghiệm tồn tại.
- **Dùng Hessian bán xác định để kết luận cực tiểu nghiêm ngặt:** trường hợp bán xác định có thể cần phân tích thêm.
- **Chọn hệ số phạt quá lớn:** có thể làm bài toán số kém điều kiện.
- **Coi mọi bài toán lập lịch là tối ưu liên tục:** nhiều bài toán có biến nguyên hoặc nhị phân và cần mô hình tối ưu rời rạc.
- **Không xét đơn vị và thang đo:** biến và ràng buộc có đơn vị rất khác nhau có thể làm thuật toán khó hội tụ nếu không chuẩn hóa phù hợp.

## 19. Bài tập tự kiểm tra

**Bài 1.** Phân biệt biến quyết định, hàm mục tiêu và miền khả thi trong một bài toán tối thiểu hóa chi phí máy chủ với giới hạn RAM.

**Bài 2.** Tìm điểm dừng của:

\[
f(x,y)=(x-1)^2+3(y+2)^2.
\]

Đó là cực tiểu hay cực đại?

**Bài 3.** Với \(f(x,y)=x^2-y^2\), phân loại điểm dừng tại gốc bằng Hessian.

**Bài 4.** Tìm cực tiểu của \(x^2+y^2\) với ràng buộc \(x+y=6\) bằng nhân tử Lagrange.

**Bài 5.** Viết ràng buộc \(x\geq2\) dưới dạng \(g(x)\leq0\).

**Bài 6.** Với bài toán tối thiểu hóa có ràng buộc \(g(x)\leq0\), nêu bốn nhóm điều kiện KKT.

**Bài 7.** Giải bài toán:

\[
\min_x (x-5)^2
\quad\text{với}\quad x\leq2.
\]

Tìm nhân tử KKT theo quy ước \(\mathcal L=f+\lambda(x-2)\).

**Bài 8.** Vì sao tính lồi giúp phân biệt cực tiểu địa phương và cực tiểu toàn cục?

**Bài 9.** Một bài toán có \(f\) lồi, các \(g_i\) lồi và các \(h_j\) affine. Nêu tính chất của miền khả thi và ý nghĩa của một điểm thỏa KKT khi điều kiện chính quy thích hợp được đáp ứng.

**Bài 10.** Phân biệt phương pháp phạt và phương pháp rào cản.

### Đáp án gợi ý

1. Biến quyết định có thể là số máy chủ hoặc cấu hình tài nguyên; hàm mục tiêu là tổng chi phí; miền khả thi gồm các cấu hình thỏa giới hạn RAM và các điều kiện vận hành.
2. \(f_x=2(x-1)\), \(f_y=6(y+2)\), nên điểm dừng là \((1,-2)\). Hessian \(\operatorname{diag}(2,6)\) xác định dương, nên đây là cực tiểu toàn cục duy nhất.
3. Hessian là \(\begin{bmatrix}2&0\\0&-2\end{bmatrix}\), không xác định; gốc là điểm yên ngựa.
4. \(\mathcal L=x^2+y^2+\lambda(x+y-6)\). Điều kiện dừng cho \(2x+\lambda=0\), \(2y+\lambda=0\), nên \(x=y=3\). Giá trị nhỏ nhất là \(18\).
5. \(g(x)=2-x\leq0\).
6. Khả thi nguyên thủy, khả thi đối ngẫu, dừng và bù trừ.
7. Nghiệm không ràng buộc là 5 nhưng không khả thi; nghiệm tối ưu là \(x^*=2\). Điều kiện dừng \(2(x-5)+\lambda=0\) cho \(\lambda^*=6\), và điều kiện bù trừ được thỏa.
8. Trên miền lồi, mọi cực tiểu địa phương của hàm lồi đều là cực tiểu toàn cục.
9. Miền khả thi là tập lồi. Với bài toán lồi khả vi và điều kiện chính quy thích hợp, điểm thỏa KKT là nghiệm tối ưu toàn cục.
10. Phương pháp phạt cộng chi phí khi vi phạm ràng buộc; phương pháp rào cản làm hàm mục tiêu tăng mạnh khi tiến gần biên từ bên trong miền khả thi.

## Kết luận

Bài toán không có ràng buộc tìm cực trị trên miền xác định, thường bắt đầu bằng điều kiện gradient bằng 0 và dùng Hessian để phân loại điểm dừng. Bài toán có ràng buộc chỉ cho phép chọn điểm trong miền khả thi; ràng buộc đẳng thức dẫn đến nhân tử Lagrange, còn bất đẳng thức dẫn đến điều kiện KKT với khả thi nguyên thủy, khả thi đối ngẫu, dừng và bù trừ. Tính lồi giúp bảo đảm cực tiểu địa phương là cực tiểu toàn cục và làm cho KKT trở thành điều kiện đủ dưới các giả thiết thích hợp. Trong ứng dụng, cần mô hình hóa đúng biến, mục tiêu và giới hạn, kiểm tra tính khả thi cũng như sai số số học trước khi tin vào kết quả tối ưu.
