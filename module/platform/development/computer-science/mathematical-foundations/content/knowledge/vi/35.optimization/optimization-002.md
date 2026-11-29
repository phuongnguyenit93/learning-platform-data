# Bài toán có ràng buộc và không có ràng buộc

Một hàm mục tiêu cho biết phương án nào tốt hơn, nhưng chưa nói phương án nào được phép chọn. Trong tối ưu hóa, **miền khả thi** quan trọng ngang với hàm mục tiêu: cùng một công thức có thể cho nghiệm khác nhau khi thay đổi giới hạn đầu vào.

Bài toán không có ràng buộc tường minh cho phép tìm kiếm trên toàn không gian hoặc miền tự nhiên đã công bố. Bài toán có ràng buộc bổ sung các điều kiện như giới hạn tài nguyên, quan hệ cân bằng, yêu cầu không âm hoặc quy định biến phải là số nguyên.

Bài học xây dựng cách mô hình hóa hai loại bài toán, phân biệt khả thi với tối ưu, giải thích nghiệm ở biên và giới thiệu các cách xử lý ràng buộc. Trọng tâm là phát biểu đúng bài toán trước khi chọn thuật toán.

## 1. Ba thành phần của một bài toán tối ưu

Một bài toán tối thiểu hóa có thể viết:

\[
\boxed{\min_{\mathbf x\in\mathcal F}f(\mathbf x).}
\]

Trong đó:

| Thành phần | Ý nghĩa |
|---|---|
| \(\mathbf x\) | Vectơ biến quyết định |
| \(f(\mathbf x)\) | Hàm mục tiêu cần làm nhỏ |
| \(\mathcal F\) | Miền khả thi, tức tập các lựa chọn hợp lệ |

Một bài tối đa hóa \(f\) có thể đổi thành bài tối thiểu hóa \(-f\), giữ nguyên miền khả thi.

Biến quyết định cần được mô tả cả ý nghĩa lẫn kiểu giá trị: liên tục, nguyên, nhị phân hoặc kết hợp nhiều loại. Một nghiệm là một đầu vào, không chỉ là một giá trị của hàm.

Ví dụ, nếu \(x\) là lượng tài nguyên được cấp, \(f(x)\) có thể đo sai lệch so với mức mong muốn. Nếu \(x\) là số máy, yêu cầu nguyên không thể bị bỏ chỉ vì đạo hàm thuận tiện hơn.

## 2. Bài toán không có ràng buộc tường minh

Dạng cơ bản của tối ưu liên tục không ràng buộc là:

\[
\boxed{\min_{\mathbf x\in\mathbb R^n}f(\mathbf x).}
\]

Nếu hàm không được xác định trên toàn \(\mathbb R^n\), vẫn phải giữ miền tự nhiên. Chẳng hạn biểu thức chứa \(\ln x\) chỉ có nghĩa thực khi \(x>0\). Không có dòng ràng buộc riêng không có nghĩa được đánh giá hàm ngoài miền.

Trong các bài trơn không ràng buộc, nếu \(\mathbf x_*\) là điểm cực tiểu nằm trong miền mở và \(f\) khả vi, điều kiện cần là:

\[
\boxed{\nabla f(\mathbf x_*)=0.}
\]

Điều kiện này chưa đủ cho cực tiểu toàn cục: điểm dừng có thể là cực đại, điểm yên ngựa hoặc cực tiểu địa phương.

### Ví dụ đơn giản

\[
\min_{x\in\mathbb R}(x-3)^2.
\]

Vì bình phương luôn không âm, nghiệm duy nhất là \(x_*=3\), giá trị tối ưu bằng 0. Đạo hàm \(2(x-3)\) bằng 0 tại đúng điểm đó.

Không có ràng buộc cũng không bảo đảm có nghiệm. Bài \(\min_{x\in\mathbb R}x\) không bị chặn dưới, còn \(\min_{x\in\mathbb R}e^x\) có cận dưới 0 nhưng không đạt cận đó ở một đầu vào hữu hạn.

## 3. Dạng chuẩn của bài toán có ràng buộc

Một mô hình thường dùng là:

\[
\begin{aligned}
\min_{\mathbf x\in D}\quad &f(\mathbf x),\\
\text{với}\quad &g_i(\mathbf x)\le0,
\qquad i=1,\ldots,m,\\
&h_j(\mathbf x)=0,
\qquad j=1,\ldots,p.
\end{aligned}
\]

Miền \(D\) chứa thông tin về miền của các hàm và kiểu biến. Miền khả thi là:

\[
\boxed{\mathcal F=
\{\mathbf x\in D:g_i(\mathbf x)\le0\ \forall i,
\ h_j(\mathbf x)=0\ \forall j\}.}
\]

Hai loại điều kiện:

- **Ràng buộc bất đẳng thức:** giới hạn trên, giới hạn dưới hoặc vùng được phép.
- **Ràng buộc đẳng thức:** quan hệ phải thỏa chính xác, như tổng nguồn vào bằng tổng nguồn ra.

Ví dụ:

\[
x_1+x_2\le5
\]

có thể viết thành \(g(\mathbf x)=x_1+x_2-5\le0\). Điều kiện \(x_1\ge0\) tương đương \(-x_1\le0\).

Việc thống nhất chiều \(\le0\) rất hữu ích khi dùng điều kiện tối ưu với nhân tử. Nếu đổi chiều bất đẳng thức, phải đổi dấu hàm ràng buộc tương ứng.

### 3.1. Cận trên và cận dưới cũng là ràng buộc

\[
\ell_i\le x_i\le u_i
\]

là các ràng buộc hộp. Dù phần mềm có thể cho nhập chúng ở một mục riêng, chúng vẫn làm thay đổi miền khả thi.

Ràng buộc nguyên \(x_i\in\mathbb Z\) hoặc nhị phân \(x_i\in\{0,1\}\) lại quy định tập giá trị rời rạc. Đạo hàm của một hàm mở rộng liên tục không tự giải quyết được các điều kiện này.

## 4. Khả thi và tối ưu là hai câu hỏi khác nhau

Một điểm \(\mathbf x\) **khả thi** nếu thuộc \(\mathcal F\). Nó **tối ưu toàn cục** nếu còn thỏa:

\[
\boxed{f(\mathbf x)\le f(\mathbf y)
\qquad\text{với mọi }\mathbf y\in\mathcal F.}
\]

Một điểm có giá trị mục tiêu rất thấp nhưng vi phạm ràng buộc không là nghiệm hợp lệ của bài toán ban đầu.

Cực tiểu địa phương chỉ yêu cầu so sánh với các điểm khả thi đủ gần:

\[
f(\mathbf x_*)\le f(\mathbf y)
\quad\text{khi }\mathbf y\in\mathcal F,
\ \|\mathbf y-\mathbf x_*\|\text{ đủ nhỏ}.
\]

Lân cận được xét tương đối với miền khả thi. Những điểm nằm gần nhưng không khả thi không tham gia phép so sánh.

### 4.1. Giá trị tối ưu và điểm tối ưu

Nếu có nghiệm, giá trị tối ưu là \(f_*\), còn tập các điểm tối ưu có thể chứa một hoặc nhiều điểm.

Ví dụ \(\min_{(x,y)\in\mathbb R^2}x^2\) có giá trị tối ưu 0 tại mọi điểm \((0,y)\). Có một giá trị nhỏ nhất nhưng vô số nghiệm.

Nếu chỉ có cận dưới mà không đạt được, nên viết giá trị infimum và nói rõ không có điểm tối ưu, thay vì dùng ký hiệu min như thể đã có một nghiệm đạt cận.

## 5. Những tình trạng có thể xảy ra

| Tình trạng | Ý nghĩa | Ví dụ |
|---|---|---|
| Không khả thi | Không có điểm thỏa mọi điều kiện | \(x\ge2\), \(x\le1\) |
| Không bị chặn dưới | Có thể làm mục tiêu nhỏ tùy ý | Minimize \(-x\) với \(x\ge0\) |
| Có cận dưới nhưng không đạt | Có infimum hữu hạn, không có nghiệm đạt nó | Minimize \(x\) với \(x>0\) |
| Có nghiệm duy nhất | Một điểm đạt giá trị nhỏ nhất | Minimize \(x^2\) trên \(\mathbb R\) |
| Có nhiều nghiệm | Nhiều điểm cùng đạt giá trị nhỏ nhất | Minimize \(x^2\) trên \(\mathbb R^2\) |

Không nên gộp “không tìm được nghiệm” của một thuật toán với “bài toán không có nghiệm”. Đó là hai kết luận cần căn cứ khác nhau.

### 5.1. Một bảo đảm tồn tại thường dùng

Nếu \(\mathcal F\) không rỗng, đóng, bị chặn trong không gian hữu hạn chiều và \(f\) liên tục trên \(\mathcal F\), thì \(f\) đạt giá trị nhỏ nhất và lớn nhất trên \(\mathcal F\).

Các ràng buộc \(g_i\le0\), \(h_j=0\) với hàm liên tục tạo các tập đóng; kết hợp thêm các cận hữu hạn có thể tạo một miền compact phù hợp. Ràng buộc nghiêm ngặt như \(x>0\) có thể loại mất điểm đạt cận.

Miền không bị chặn vẫn có thể có nghiệm, như \(x^2\) trên \(\mathbb R\). Điều kiện compact là một bảo đảm đủ thuận tiện, không phải điều kiện cần cho mọi bài toán.

## 6. Cùng một mục tiêu, khác miền thì khác nghiệm

Xét:

\[
f(x)=(x-3)^2.
\]

| Miền khả thi | Điểm tối ưu | Giá trị tối ưu |
|---|---:|---:|
| \(\mathbb R\) | 3 | 0 |
| \([0,2]\) | 2 | 1 |
| \([4,6]\) | 4 | 1 |
| \(\{1\}\) | 1 | 4 |
| \((3,+\infty)\) | Không có điểm đạt | Infimum bằng 0 |

Trên \([0,2]\), hàm giảm về phía phải nên nghiệm là đầu mút 2. Đạo hàm ở đó:

\[
f'(2)=2(2-3)=-2\ne0.
\]

Điều này không mâu thuẫn với điều kiện đạo hàm bằng 0 của bài toán không ràng buộc: điểm 2 là biên của miền khả thi, không là điểm trong mà mọi hướng nhỏ đều được phép.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 300" role="img" aria-labelledby="constraint-title constraint-desc">
  <title id="constraint-title">Nghiệm tối ưu trên miền từ không đến hai nằm ở biên</title>
  <desc id="constraint-desc">Đồ thị x trừ ba bình phương có đỉnh tại ba, không. Miền khả thi từ không đến hai chỉ cho phép chọn phía trái đỉnh, nên điểm hai, một là tối ưu có ràng buộc.</desc>
  <rect width="440" height="300" fill="#ffffff"/>
  <rect x="60" y="45" width="100" height="205" fill="#dcfce7"/>
  <g stroke="#334155" stroke-width="1.5" fill="none">
    <path d="M35 250H350M60 275V25M345 246L350 250L345 254M56 30L60 25L64 30"/>
  </g>
  <path d="M60 70Q185 370 310 170" fill="none" stroke="#2563eb" stroke-width="3"/>
  <path d="M60 250H160" stroke="#16a34a" stroke-width="5"/>
  <path d="M160 230V250" stroke="#dc2626" stroke-dasharray="4 3"/>
  <circle cx="160" cy="230" r="4" fill="#dc2626"/>
  <circle cx="210" cy="250" r="4" fill="#2563eb"/>
  <g font-family="sans-serif" font-size="13" fill="#334155">
    <text x="48" y="270">0</text><text x="156" y="270">2</text><text x="206" y="270">3</text><text x="360" y="255">x</text><text x="70" y="27">y</text>
    <text x="175" y="55" fill="#15803d">Miền khả thi: 0 ≤ x ≤ 2</text>
    <text x="177" y="215" fill="#dc2626">(2,1): tối ưu trên miền</text>
    <text x="245" y="280" fill="#2563eb">(3,0): không khả thi</text>
    <text x="265" y="100" fill="#2563eb">y = (x − 3)²</text>
  </g>
</svg>

### 6.1. Thêm ràng buộc không thể cải thiện giá trị nhỏ nhất theo cùng mục tiêu

Nếu \(\mathcal F_2\subseteq\mathcal F_1\) và cả hai miền không rỗng, thì:

\[
\inf_{\mathbf x\in\mathcal F_2}f(\mathbf x)
\ge\inf_{\mathbf x\in\mathcal F_1}f(\mathbf x).
\]

Ta đang chọn từ một tập nhỏ hơn. Giá trị có thể xấu đi hoặc giữ nguyên nếu nghiệm cũ vẫn hợp lệ; không bắt buộc phải thay đổi nghiêm ngặt.

Đối với tối đa hóa, chiều bất đẳng thức đảo lại. Kết luận này giả sử giữ nguyên hàm mục tiêu, không đồng thời đổi cách đánh giá chất lượng.

## 7. Ràng buộc hoạt động và ràng buộc không hoạt động

Với bất đẳng thức \(g_i(\mathbf x)\le0\), tại một điểm khả thi:

- Ràng buộc **hoạt động** nếu \(g_i(\mathbf x)=0\).
- Ràng buộc **không hoạt động** nếu \(g_i(\mathbf x)<0\).

Ví dụ trên miền \(0\le x\le2\), viết:

\[
g_1(x)=x-2\le0,
\qquad g_2(x)=-x\le0.
\]

Tại nghiệm \(x=2\), \(g_1=0\) hoạt động, còn \(g_2=-2<0\) không hoạt động.

Các điều kiện hoạt động thường quyết định những hướng đi còn khả thi tại biên. Một ràng buộc không hoạt động liên tục còn một khoảng dư quanh điểm, nên trong một lân cận đủ nhỏ nó chưa chặn ngay chuyển động.

Đẳng thức phải luôn thỏa bằng 0; thuật ngữ hoạt động thường dùng chủ yếu để phân biệt các bất đẳng thức.

## 8. Điều kiện bậc nhất nhìn qua hướng khả thi

Nếu \(f\) khả vi và một đường khả thi \(\gamma(t)\), \(t\ge0\), đi từ \(\mathbf x_*\) với vận tốc \(\mathbf d=\gamma'(0)\), thì một cực tiểu địa phương phải thỏa:

\[
\boxed{\nabla f(\mathbf x_*)^T\mathbf d\ge0.}
\]

Nếu biểu thức âm, đi một bước đủ nhỏ theo đường đó sẽ làm mục tiêu giảm, trái với cực tiểu. Điều kiện xét tốc độ một phía vì đường có thể chỉ đi được vào miền.

Với ví dụ \(f=(x-3)^2\) tại biên phải \(x_*=2\), các hướng thẳng khả thi có \(d\le0\). Ta có:

\[
f'(2)d=-2d\ge0.
\]

Không có hướng khả thi giảm bậc nhất. Hướng âm gradient là hướng dương, nhưng nó đi ra ngoài \([0,2]\).

### 8.1. Điều kiện trên miền lồi

Nếu \(\mathcal F\) lồi, đoạn nối \(\mathbf x_*\) tới mọi \(\mathbf y\in\mathcal F\) đều khả thi. Điều kiện cần cho một cực tiểu địa phương khả vi là:

\[
\boxed{\nabla f(\mathbf x_*)^T(\mathbf y-\mathbf x_*)\ge0
\qquad\forall\mathbf y\in\mathcal F.}
\]

Nếu \(f\) còn lồi, điều kiện này cũng đủ cho tối ưu toàn cục, nhờ bất đẳng thức:

\[
f(\mathbf y)\ge f(\mathbf x_*)
+\nabla f(\mathbf x_*)^T(\mathbf y-\mathbf x_*).
\]

Khi \(\mathcal F=\mathbb R^n\), mọi hướng đều được phép, nên điều kiện trở về \(\nabla f(\mathbf x_*)=0\).

Với ràng buộc cong, cần xét các đường hoặc hướng tiếp tuyến khả thi thích hợp; không mặc định mọi đường thẳng theo một hướng tiếp tuyến đều nằm trọn trong miền.

## 9. Một ràng buộc đẳng thức có thể được loại bằng thế biến

Xét:

\[
\min_{x,y}\ x^2+y^2,
\qquad x+y=1.
\]

Nghiệm không ràng buộc \((0,0)\) không khả thi. Từ đẳng thức, viết \(y=1-x\). Bài toán tương đương:

\[
\min_{x\in\mathbb R}\ x^2+(1-x)^2
=\min_x\left[2\left(x-\frac12\right)^2+\frac12\right].
\]

Suy ra:

\[
\boxed{(x_*,y_*)=(1/2,1/2),
\qquad f_*=1/2.}
\]

Gradient mục tiêu tại nghiệm là \((1,1)\), không bằng 0. Nó vuông góc với đường khả thi \(x+y=1\), nên không có thành phần làm giảm mục tiêu dọc đường đó ở bậc nhất.

### 9.1. Thế biến phải giữ đầy đủ miền

Phép thế trên biểu diễn mọi điểm khả thi một cách duy nhất, nên không làm mất nghiệm.

Ngược lại, thay ràng buộc \(x^2+y^2=1\) bằng duy nhất \(y=\sqrt{1-x^2}\) chỉ giữ nửa trên đường tròn. Nếu mục tiêu là tối thiểu hóa \(y\), phép thế đó bỏ mất nghiệm thật \((0,-1)\).

Một tham số hóa chỉ có ích khi biết nó bao phủ đúng miền cần xét, có giữ các ràng buộc còn lại hay không và có bỏ sót nhánh nào không.

## 10. Ví dụ phân bổ tài nguyên liên tục

Giả sử hai thành phần muốn được cấp lần lượt 4 và 3 đơn vị tài nguyên. Chọn lượng cấp liên tục \(s_1,s_2\), tổng ngân sách không quá 5:

\[
\begin{aligned}
\min\quad &(s_1-4)^2+(s_2-3)^2,\\
\text{với}\quad&s_1,s_2\ge0,\\
&s_1+s_2\le5.
\end{aligned}
\]

Mục tiêu không ràng buộc chọn \((4,3)\), nhưng tổng bằng 7 nên không khả thi.

Đặt \(d_1=4-s_1\), \(d_2=3-s_2\). Với mọi điểm khả thi:

\[
d_1+d_2=7-(s_1+s_2)\ge2.
\]

Theo bất đẳng thức:

\[
d_1^2+d_2^2\ge\frac{(d_1+d_2)^2}{2}\ge2.
\]

Dấu bằng đạt khi \(d_1=d_2=1\), tức:

\[
\boxed{(s_1,s_2)=(3,2),\qquad f_*=2.}
\]

Điểm này khả thi, dùng hết ngân sách. Ràng buộc tổng hoạt động, còn hai ràng buộc không âm không hoạt động.

Đây là chứng minh tối ưu toàn cục bằng một cận dưới đạt được, không chỉ là tìm một điểm dừng của một hệ phương trình.

Nếu lượng tài nguyên thực sự chỉ nhận số nguyên, cần thêm điều kiện nguyên vào mô hình. Trong ví dụ này nghiệm tình cờ nguyên; không thể suy từ đó rằng mọi bài phân bổ liên tục đều có nghiệm nguyên hoặc làm tròn là luôn đúng.

## 11. Nhân tử Lagrange và điều kiện KKT: vai trò khái quát

Với một số ràng buộc trơn, có thể mô tả việc gradient mục tiêu được cân bằng bởi các pháp tuyến của ràng buộc.

Dùng quy ước \(g_i\le0\), định nghĩa Lagrangian:

\[
\mathcal L(\mathbf x,\boldsymbol\lambda,\boldsymbol\nu)
=f(\mathbf x)+\sum_i\lambda_i g_i(\mathbf x)
+\sum_j\nu_j h_j(\mathbf x).
\]

Các điều kiện KKT gồm:

\[
\begin{aligned}
&g_i(\mathbf x)\le0,\quad h_j(\mathbf x)=0,
&&\text{khả thi ban đầu},\\
&\lambda_i\ge0,
&&\text{dấu nhân tử bất đẳng thức},\\
&\nabla f+\sum_i\lambda_i\nabla g_i
+\sum_j\nu_j\nabla h_j=0,
&&\text{dừng theo biến quyết định},\\
&\lambda_i g_i(\mathbf x)=0,
&&\text{bù trừ bổ sung}.
\end{aligned}
\]

Nhân tử đẳng thức \(\nu_j\) không bị yêu cầu không âm. Một ràng buộc bất đẳng thức không hoạt động có \(\lambda_i=0\). Ràng buộc hoạt động không nhất thiết có nhân tử dương; nó vẫn có thể có nhân tử bằng 0.

Trong bài toán trơn, các điều kiện này là điều kiện cần tại nghiệm địa phương khi có điều kiện chính quy phù hợp, chẳng hạn độc lập tuyến tính của các gradient ràng buộc hoạt động trong một phiên bản thường dùng.

Với mục tiêu và bất đẳng thức lồi, đẳng thức affine, một điểm thỏa KKT cho một chứng nhận tối ưu toàn cục. Trong bài phi lồi, thỏa KKT không tự đủ để khẳng định cực tiểu toàn cục.

### 11.1. Đối chiếu nghiệm ở biên

Với \(f=(x-3)^2\), các ràng buộc \(x-2\le0\), \(-x\le0\), tại \(x=2\) chọn nhân tử lần lượt 2 và 0. Điều kiện dừng là:

\[
-2+2\cdot1+0\cdot(-1)=0.
\]

Gradient mục tiêu khác 0 nhưng được cân bằng bởi pháp tuyến của ràng buộc hoạt động.

### 11.2. Không bỏ điều kiện chính quy

Xét \(\min_x x\) với ràng buộc \(x^2\le0\). Miền chỉ gồm \(x=0\), nên đó là nghiệm tối ưu.

Nhưng gradient ràng buộc tại 0 bằng 0, còn gradient mục tiêu bằng 1. Không có nhân tử hữu hạn nào làm \(1+\lambda\cdot0=0\).

KKT dạng trên không cho điều kiện cần ở ví dụ suy biến này vì giả thiết chính quy không thỏa. Một nghiệm hợp lệ không bị bác bỏ chỉ vì ta áp dụng một tiêu chuẩn ngoài phạm vi của nó.

## 12. Ràng buộc cứng và phạt vi phạm không phải cùng một mô hình

Ràng buộc cứng loại mọi điểm vi phạm khỏi tập lựa chọn. Một phương pháp phạt đưa mức vi phạm vào hàm mục tiêu, chẳng hạn:

\[
\min_{\mathbf x}\ f(\mathbf x)
+\rho\sum_i\max(0,g_i(\mathbf x))^2,
\qquad\rho>0.
\]

Bài toán phạt có thể dễ đưa vào một thuật toán không ràng buộc, nhưng với \(\rho\) hữu hạn, nghiệm có thể vẫn vi phạm ràng buộc gốc.

### Ví dụ tính chính xác

Bài toán cứng:

\[
\min_x(x-2)^2,
\qquad x\le1
\]

có nghiệm \(x_*=1\), giá trị bằng 1.

Xét hàm phạt bình phương:

\[
\Phi_\rho(x)=(x-2)^2+\rho\max(0,x-1)^2.
\]

Trong phần \(x>1\), điều kiện đạo hàm bằng 0 cho:

\[
2(x-2)+2\rho(x-1)=0
\implies x_\rho=1+\frac1{1+\rho}>1.
\]

Đây là nghiệm của bài toán phạt; giá trị phạt tại đó bằng \(\rho/(1+\rho)<1\), thấp hơn giá trị tốt nhất ở phần \(x\le1\). Với mọi \(\rho\) hữu hạn, nghiệm vẫn vi phạm ràng buộc cứng một lượng \(1/(1+\rho)\).

Khi \(\rho\to+\infty\), nghiệm mới tiến về 1. Kết luận này dành cho dạng phạt bình phương đang xét; các dạng phạt khác có thể có tính chất khác.

### 12.1. Điều kiện bắt buộc và sở thích mềm

Nếu một điều kiện có thể được đánh đổi lấy cải thiện mục tiêu, mô hình phạt có thể đúng với ý định. Nếu đó là điều kiện bắt buộc, cần giữ hoặc kiểm tra khả thi của bài toán gốc.

Trọng số phạt cũng phụ thuộc thang và đơn vị của mức vi phạm. Cộng những đại lượng có độ lớn rất khác nhau mà không giải thích trọng số có thể tạo một sự đánh đổi ngoài ý muốn.

### 12.2. Hàm chắn vẫn có miền riêng

Một cách tiếp cận khác dùng hàm chắn logarit, như \(-\mu\ln(-g_i(\mathbf x))\), chỉ được xác định khi \(g_i(\mathbf x)<0\).

Dù chuyển một phần xử lý vào hàm mục tiêu, ta vẫn phải tôn trọng miền khả thi nghiêm ngặt của hàm chắn. Đây không phải một công thức trơn có thể đánh giá tùy ý trên toàn \(\mathbb R^n\).

## 13. Một số cách xử lý ràng buộc

| Cách tiếp cận | Ý tưởng | Điểm cần giữ rõ |
|---|---|---|
| Thế biến hoặc tham số hóa | Biểu diễn trực tiếp các điểm thỏa một số điều kiện | Phải bao phủ đúng miền và giữ các điều kiện còn lại |
| Chiếu lên miền | Đưa một bước thử về điểm khả thi gần nhất | Bản thân phép chiếu có thể cần giải một bài toán tối ưu |
| Nhân tử Lagrange, KKT | Cân bằng gradient với các pháp tuyến ràng buộc | Cần giả thiết chính quy và phân biệt cần với đủ |
| Phạt vi phạm | Đổi vi phạm thành chi phí | Nghiệm hữu hạn có thể chưa khả thi cho mô hình cứng |
| Hàm chắn | Hạn chế chuyển động ở phía trong các bất đẳng thức | Phải giữ miền của hàm chắn |
| Phương pháp rời rạc | Xử lý biến nguyên, nhị phân hoặc tập lựa chọn hữu hạn | Không thay bằng nghiệm đạo hàm rồi làm tròn tùy ý |

### 13.1. Ví dụ phép chiếu hộp

Với miền \([\ell,u]\), chiếu một số \(z\) lên miền là:

\[
\Pi_{[\ell,u]}(z)=\min(u,\max(\ell,z)).
\]

Một bước kiểu gradient có thể viết:

\[
x_{k+1}=\Pi_{[\ell,u]}(x_k-\eta f'(x_k)).
\]

Trong nhiều chiều, phép chiếu hộp thực hiện theo từng tọa độ. Với một tập không rỗng, đóng, lồi, phép chiếu Euclid có nghiệm duy nhất; với tập phi lồi, phép chiếu có thể không duy nhất và khó tính.

Thao tác giữ khả thi không tự chứng minh thuật toán tìm được tối ưu toàn cục. Bảo đảm hội tụ còn phụ thuộc tính chất của hàm, miền và cách chọn bước.

## 14. Phân loại bài toán trước khi chọn thuật toán

Nhãn “có ràng buộc” không có nghĩa bài toán luôn khó hơn mọi bài “không ràng buộc”. Cấu trúc mới quyết định nhiều điều:

- Mục tiêu và miền có lồi không?
- Hàm có trơn, có đạo hàm hoặc có điểm không khả vi không?
- Ràng buộc tuyến tính, affine hay phi tuyến?
- Biến liên tục, nguyên hay nhị phân?
- Miền có nhiều thành phần rời nhau không?
- Mục tiêu yêu cầu nghiệm toàn cục hay một điểm địa phương phù hợp?

Một bài lồi có ràng buộc tuyến tính có thể thuận lợi hơn nhiều so với một hàm phi lồi không ràng buộc có nhiều cực tiểu địa phương.

Nếu có \(n\) biến nhị phân và không khai thác cấu trúc, liệt kê mọi cấu hình cần xem tới \(2^n\) lựa chọn. Đó là hệ quả của kiểu biến và cách tìm kiếm, không chỉ của số dòng ràng buộc được viết ra.

Trong một số tài liệu tối ưu rời rạc, tên “không ràng buộc” có thể nghĩa là không có điều kiện bổ sung ngoài kiểu biến đã quy định. Cần đọc cả miền biến, không chỉ nhãn của bài toán.

## 15. Ghi nhận kết quả tính toán cho đúng bài toán

Khi một thuật toán trả một ứng viên \(\widehat{\mathbf x}\), có thể tách việc đánh giá thành:

1. Kiểm tra miền và kiểu biến: các phép tính có nghĩa, yêu cầu nguyên hoặc nhị phân được thỏa.
2. Kiểm tra khả thi: các đẳng thức, bất đẳng thức và cận.
3. Tính giá trị mục tiêu gốc tại ứng viên khả thi.
4. Xác định bằng chứng tối ưu: so sánh hữu hạn, cận dưới đạt được, tính lồi, điều kiện đủ hoặc một bảo đảm thuật toán phù hợp.
5. Phân biệt kết luận toàn cục với kết quả địa phương hoặc gần đúng.

Trong tính toán số, có thể dùng dung sai cho các phần dư ràng buộc. Cần gắn dung sai với thang của bài toán và báo rõ đó là mức khả thi gần đúng, không biến một điều kiện bắt buộc chính xác thành điều kiện mềm mà không nói.

Một trạng thái dừng vì bước nhỏ hoặc gradient nhỏ không tự bảo đảm khả thi. Ngược lại, một điểm khả thi chưa có bằng chứng tốt hơn không tự trở thành nghiệm tối ưu.

Làm tròn một nghiệm liên tục có thể phá đẳng thức, vượt ngân sách hoặc làm mục tiêu kém đi. Với biến rời rạc, việc khôi phục khả thi và đánh giá phương án nguyên là một phần của bài toán cần giải.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Chỉ cần hàm mục tiêu để xác định bài toán | Miền khả thi và kiểu biến quyết định lựa chọn hợp lệ. |
| Không viết ràng buộc nghĩa được thế mọi số vào hàm | Miền tự nhiên của biểu thức vẫn phải được giữ. |
| Điểm có mục tiêu thấp nhất trong các điểm đã thử là tối ưu | Cần bằng chứng trên đúng miền, không chỉ các mẫu đã thử. |
| Mọi nghiệm tối ưu phải có gradient bằng 0 | Nghiệm biên có thể có gradient khác 0. |
| Ràng buộc hoạt động luôn có nhân tử dương | Nhân tử có thể bằng 0 dù điều kiện được thỏa với dấu bằng. |
| Thỏa KKT luôn đủ cho tối ưu toàn cục | Cần cấu trúc đủ như tính lồi; ở bài phi lồi thường chưa đủ. |
| Không thỏa KKT thì chắc chắn không tối ưu | Điều kiện cần còn đòi hỏi giả thiết chính quy. |
| Phạt lớn hữu hạn luôn giữ chính xác ràng buộc cứng | Ví dụ phạt bình phương có thể vẫn vi phạm với mọi trọng số hữu hạn. |
| Thế một nhánh của đẳng thức luôn giữ toàn bộ nghiệm | Có thể bỏ mất những phần khác của miền. |
| Chiếu giữ khả thi nên tự bảo đảm tối ưu | Khả thi và tối ưu là hai tiêu chí khác nhau. |
| Thêm ràng buộc luôn làm thay đổi giá trị tối ưu | Giá trị có thể giữ nguyên nếu nghiệm cũ vẫn hợp lệ. |
| Giải liên tục rồi làm tròn luôn giải được bài nguyên | Có thể mất khả thi hoặc bỏ qua nghiệm nguyên tốt hơn. |

## 17. Bài tập tự kiểm tra

### Bài 1: Cùng mục tiêu, khác miền

Tìm nghiệm của \(\min(x-4)^2\) khi miền lần lượt là \(\mathbb R\) và \([0,3]\).

**Đối chiếu:** Không ràng buộc, nghiệm 4, giá trị 0. Trên đoạn, nghiệm 3, giá trị 1, với đạo hàm tại nghiệm bằng -2.

### Bài 2: Viết dạng chuẩn

Viết các điều kiện \(x\ge0\), \(y\ge0\), \(x+y\le7\), \(x-y=1\) bằng dạng \(g_i\le0\), \(h_j=0\).

**Đối chiếu:** \(-x\le0\), \(-y\le0\), \(x+y-7\le0\), \(x-y-1=0\).

### Bài 3: Không khả thi hay không đạt nghiệm?

So sánh hai bài: điều kiện \(x\ge2,x\le1\); và tối thiểu hóa \(x\) trên \(x>0\).

**Đối chiếu:** Bài đầu không khả thi. Bài sau có nhiều điểm khả thi, infimum bằng 0, nhưng không có điểm nào đạt giá trị đó.

### Bài 4: Loại một đẳng thức

Giải \(\min(x^2+y^2)\) với \(x+y=2\).

**Đối chiếu:** Thế \(y=2-x\), được \(2(x-1)^2+2\). Nghiệm \((1,1)\), giá trị 2.

### Bài 5: Ràng buộc hoạt động

Với miền \(x\ge0,y\ge0,x+y\le5\), tại điểm \((3,2)\), ràng buộc nào hoạt động?

**Đối chiếu:** Chỉ \(x+y\le5\) hoạt động. Hai ràng buộc không âm có khoảng dư dương.

### Bài 6: Phạt bình phương

Trong ví dụ \(\Phi_\rho=(x-2)^2+\rho\max(0,x-1)^2\), cho \(\rho=9\). Nghiệm bài phạt có khả thi với \(x\le1\) không?

**Đối chiếu:** \(x_\rho=1+1/10=1.1\), vẫn vi phạm 0.1. Nghiệm của bài phạt không đồng nhất nghiệm của bài ràng buộc cứng.

### Bài 7: Ràng buộc làm miền nhỏ hơn

Nếu \(\mathcal F_2\subseteq\mathcal F_1\) không rỗng, giá trị infimum của cùng một bài tối thiểu hóa trên \(\mathcal F_2\) có thể nhỏ hơn trên \(\mathcal F_1\) không?

**Đối chiếu:** Không. Chọn từ ít phương án hơn không thể cải thiện giá trị nhỏ nhất của cùng mục tiêu; giá trị có thể bằng hoặc lớn hơn.

### Bài 8: Nghiệm nguyên

Giải \(\min_{x\ge0}(x-1.4)^2\) khi x là số thực, rồi khi x phải là số nguyên.

**Đối chiếu:** Nghiệm thực là 1.4, giá trị 0. Nghiệm nguyên là 1, giá trị 0.16; số nguyên 2 cho giá trị 0.36. Nghiệm thực không là một lựa chọn hợp lệ trong bài nguyên.

## 18. Những điều cần nắm vững

Một bài toán tối ưu gồm biến quyết định, mục tiêu và miền khả thi. Phân biệt không ràng buộc với có ràng buộc chỉ có ý nghĩa khi đọc đầy đủ miền tự nhiên và kiểu biến đã quy định.

Ràng buộc có thể đưa nghiệm tới biên, nơi gradient mục tiêu không cần bằng 0. Điều kiện bậc nhất phải xét các hướng khả thi; các phương pháp như thế biến, phép chiếu, nhân tử và KKT là những cách khai thác cấu trúc miền với các giả thiết riêng.

Khả thi, tồn tại nghiệm và tối ưu là những câu hỏi khác nhau. Một mô hình phạt hoặc bài toán liên tục mở rộng có thể hữu ích cho tính toán, nhưng cần kiểm tra lại nó có giữ đúng các điều kiện bắt buộc của bài toán gốc hay không.