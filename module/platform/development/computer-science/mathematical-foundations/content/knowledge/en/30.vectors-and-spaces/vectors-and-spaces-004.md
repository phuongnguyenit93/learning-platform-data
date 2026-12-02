# Không gian con và cách kiểm tra

Một tập vectơ có thể chứa những trạng thái thỏa một ràng buộc, chẳng hạn tổng ba thành phần bằng 0. Nếu cộng hai trạng thái hợp lệ hoặc nhân một trạng thái với một số bất kỳ, kết quả có còn thỏa ràng buộc không?

Khi câu trả lời là có theo những điều kiện chính xác, tập đó tạo thành một **không gian con**. Nhờ vậy, ta có thể làm đại số tuyến tính bên trong tập mà không rời khỏi miền đang nghiên cứu.

Trong chương **Vectơ và không gian**, bài học này trình bày định nghĩa, các tiêu chuẩn kiểm tra và cách tạo phản ví dụ. Các ví dụ từ hệ phương trình, đa thức, ma trận và dữ liệu giúp phân biệt một cấu trúc tuyến tính thật sự với những tập chỉ trông giống nó về hình dạng hoặc cách viết.

## 1. Định nghĩa: không gian vectơ bên trong một không gian vectơ

Cho \(V\) là một không gian vectơ trên \(\mathbb R\). Tập \(W\subseteq V\) là một **không gian con của \(V\)** nếu bản thân \(W\), với phép cộng và phép nhân vô hướng được kế thừa từ \(V\), cũng là một không gian vectơ trên \(\mathbb R\).

Ba thành phần cần được giữ rõ:

- Không gian nền \(V\).
- Tập con \(W\) đang kiểm tra.
- Các phép toán và tập vô hướng được sử dụng.

Trong bài, vô hướng luôn là mọi số thực. Không được chỉ kiểm tra nhân với số dương rồi kết luận một tập là không gian con trên \(\mathbb R\).

### 1.1. Kế thừa phép toán, không tự đổi quy tắc

Nếu \(V=\mathbb R^3\), phép cộng trong \(W\) vẫn là cộng từng tọa độ và phép nhân vô hướng vẫn là nhân từng tọa độ.

Không thể cứu một tập không đóng bằng cách tự cắt kết quả về miền hợp lệ hoặc thay số âm bằng 0. Những thao tác đó là phép toán khác, không phải phép toán được kế thừa khi xét không gian con của \(\mathbb R^3\).

### 1.2. Hai ví dụ luôn đúng

Hai tập sau luôn là không gian con:

\[
\{\mathbf0\}\subseteq V,
\qquad V\subseteq V.
\]

Không gian con không bắt buộc phải có số chiều thấp hơn nghiêm ngặt so với không gian nền. Toàn bộ \(V\) cũng là một không gian con của chính nó.

## 2. Tiêu chuẩn ba điều kiện

Không cần kiểm tra lại mọi tiên đề của không gian vectơ. Với \(W\subseteq V\), đủ và cần kiểm tra:

1. **Chứa vectơ không:** \(\mathbf0\in W\).
2. **Đóng dưới phép cộng:** nếu \(\mathbf u,\mathbf v\in W\), thì \(\mathbf u+\mathbf v\in W\).
3. **Đóng dưới phép nhân vô hướng:** nếu \(\mathbf u\in W\), \(a\in\mathbb R\), thì \(a\mathbf u\in W\).

“Đóng” nghĩa là phép toán trên những đầu vào hợp lệ vẫn trả về phần tử của cùng tập.

### 2.1. Vì sao ba điều kiện này đủ?

Những tính chất như giao hoán, kết hợp và phân phối đã đúng trong \(V\), nên cũng đúng với những phần tử của \(W\).

Tính đóng bảo đảm các kết quả vẫn nằm trong \(W\). Vectơ không đã có trong tập. Với mỗi \(\mathbf u\in W\), tính đóng theo vô hướng cho:

\[
-\mathbf u=(-1)\mathbf u\in W,
\]

nên phần tử đối cũng có trong tập. Như vậy \(W\) thừa hưởng đầy đủ cấu trúc cần thiết.

### 2.2. Có thể thay “chứa 0” bằng “không rỗng” trong một cách viết khác

Nếu \(W\ne\varnothing\) và đóng dưới nhân vô hướng, chọn một \(\mathbf u\in W\) rồi nhân với 0:

\[
0\mathbf u=\mathbf0\in W.
\]

Vì vậy, tiêu chuẩn cũng có thể viết: không rỗng, đóng dưới cộng và đóng dưới nhân vô hướng.

Không được bỏ cả yêu cầu không rỗng lẫn yêu cầu chứa 0. Tập rỗng làm các phát biểu “với mọi phần tử trong tập” đúng một cách rỗng, nhưng không là một không gian vectơ.

## 3. Tiêu chuẩn gọn bằng tổ hợp tuyến tính

Một cách kiểm tra tương đương là:

\[
\boxed{
W\ne\varnothing\quad\text{và}\quad
\forall\mathbf u,\mathbf v\in W,\ \forall a,b\in\mathbb R:
\ a\mathbf u+b\mathbf v\in W.
}
\]

Tại sao tương đương?

- Đặt \(a=b=1\) cho tính đóng dưới cộng.
- Đặt \(b=0\) cho tính đóng dưới nhân vô hướng, sau khi chọn một phần tử bất kỳ của tập.
- Đặt \(a=b=0\) cho vectơ không.

Ngược lại, đóng dưới nhân vô hướng và cộng thì đóng dưới \(a\mathbf u+b\mathbf v\).

Tiêu chuẩn này thường làm chứng minh ngắn hơn vì một phép tính kiểm tra cả hai loại đóng.

### Đóng dưới mọi tổ hợp hữu hạn

Nếu \(W\) là không gian con, với mọi \(\mathbf v_1,\ldots,\mathbf v_k\in W\) và mọi hệ số thực \(a_i\):

\[
\sum_{i=1}^{k}a_i\mathbf v_i\in W.
\]

Kết quả này suy ra bằng lặp phép cộng và nhân vô hướng. Nó là nền tảng của tổ hợp tuyến tính, tập sinh và cơ sở.

## 4. Một ví dụ chứng minh đầy đủ bằng tọa độ

Xét:

\[
W=\{(x,y,z)\in\mathbb R^3:x+2y-z=0\}.
\]

### Bước 1: Vectơ không

\[
0+2\cdot0-0=0,
\]

nên \((0,0,0)\in W\).

### Bước 2: Chọn hai phần tử bất kỳ

Lấy:

\[
\mathbf u=(u_1,u_2,u_3),
\qquad
\mathbf v=(v_1,v_2,v_3)
\]

thuộc \(W\). Theo định nghĩa:

\[
u_1+2u_2-u_3=0,
\qquad
v_1+2v_2-v_3=0.
\]

### Bước 3: Kiểm tra một tổ hợp tuyến tính bất kỳ

Với \(a,b\in\mathbb R\), đặt \(\mathbf w=a\mathbf u+b\mathbf v\). Khi đó:

\[
\begin{aligned}
w_1+2w_2-w_3
&=(au_1+bv_1)+2(au_2+bv_2)-(au_3+bv_3)\\
&=a(u_1+2u_2-u_3)+b(v_1+2v_2-v_3)\\
&=a\cdot0+b\cdot0=0.
\end{aligned}
\]

Vậy \(\mathbf w\in W\). Tập không rỗng và đóng dưới mọi tổ hợp tuyến tính của hai phần tử, nên \(W\) là không gian con của \(\mathbb R^3\).

### Đọc cấu trúc qua tham số

Từ \(x=-2y+z\), mọi phần tử có dạng:

\[
(x,y,z)=y(-2,1,0)+z(1,0,1).
\]

Tập được tạo từ các tổ hợp tuyến tính của hai hướng cố định. Đây là một mặt phẳng đi qua gốc.

Điểm quyết định không chỉ là hình ảnh mặt phẳng, mà là phương trình thuần nhất bảo toàn qua cộng và nhân vô hướng.

## 5. Một phản ví dụ đủ để bác bỏ

Để chứng minh là không gian con, cần điều kiện đúng với **mọi** phần tử và hệ số được phép. Để chứng minh không phải, chỉ cần tìm một vi phạm.

Có thể kiểm tra theo thứ tự tiết kiệm:

1. Nếu không chứa \(\mathbf0\), dừng ngay: không phải không gian con.
2. Nếu chứa \(\mathbf0\), thử xem nhân với -1 hoặc 0 có phá ràng buộc không.
3. Nếu vẫn chưa thấy vi phạm, tìm hai vectơ hợp lệ nhưng tổng không hợp lệ.
4. Nếu các thử nghiệm gợi ý đúng, chuyển sang chứng minh với biến tùy ý.

Thử vài trường hợp chỉ giúp tìm phản ví dụ hoặc định hướng. Không có phản ví dụ trong một danh sách hữu hạn không tự chứng minh điều kiện đóng cho mọi số thực.

## 6. Chứa vectơ không là cần nhưng chưa đủ

### 6.1. Nửa mặt phẳng không âm

Xét:

\[
W_+=\{(x,y)\in\mathbb R^2:x\ge0\}.
\]

Tập chứa \((0,0)\) và đóng dưới cộng. Nhưng:

\[
(1,0)\in W_+,
\qquad
-1\cdot(1,0)=(-1,0)\notin W_+.
\]

Nó không đóng dưới mọi vô hướng thực, nên không phải không gian con.

Đóng dưới hệ số không âm là một tính chất khác, có thể hữu ích trong mô hình tài nguyên hoặc tối ưu, nhưng không đủ cho không gian con trên \(\mathbb R\).

### 6.2. Hợp của hai trục tọa độ

Xét:

\[
U=\{(x,y)\in\mathbb R^2:xy=0\}.
\]

Một vectơ trong \(U\) nằm trên trục ngang hoặc trục dọc. Tập chứa 0 và đóng dưới nhân vô hướng.

Tuy nhiên:

\[
(1,0),(0,1)\in U,
\]

nhưng:

\[
(1,0)+(0,1)=(1,1)\notin U.
\]

Tập không đóng dưới cộng. Hình ảnh “hai đường đều đi qua gốc” không làm hợp của chúng tự trở thành không gian con.

### 6.3. Đường tròn đơn vị

Tập:

\[
C=\{(x,y):x^2+y^2=1\}
\]

không chứa vectơ không, nên thất bại ngay điều kiện đầu. Không cần tính thêm mọi tổng hay mọi hệ số để bác bỏ.

## 7. Phương trình thuần nhất tạo không gian con

Cho ma trận thực \(A\) kích thước \(m\times n\). Xét tập nghiệm:

\[
\boxed{\ker A=\{\mathbf x\in\mathbb R^n:A\mathbf x=\mathbf0\}.}
\]

Tập này còn gọi là không gian nghiệm của hệ thuần nhất hoặc không gian không của \(A\).

Ta có:

\[
A\mathbf0=\mathbf0,
\]

và nếu \(A\mathbf u=A\mathbf v=\mathbf0\), thì:

\[
A(a\mathbf u+b\mathbf v)
=aA\mathbf u+bA\mathbf v
=\mathbf0.
\]

Vì vậy \(\ker A\) luôn là không gian con của \(\mathbb R^n\).

### 7.1. Nhiều ràng buộc vẫn có thể kiểm tra cùng lúc

Ví dụ:

\[
\begin{cases}
x+y+z=0,\\
x-y=0
\end{cases}
\]

tương đương \(A\mathbf x=0\) với:

\[
A=\begin{pmatrix}
1&1&1\\
1&-1&0
\end{pmatrix}.
\]

Giải hệ cho \(y=x,z=-2x\), nên tập nghiệm là:

\[
\{t(1,1,-2):t\in\mathbb R\}.
\]

Đây là một đường thẳng qua gốc và là không gian con.

Không cần kiểm tra đóng riêng từng phương trình nếu đã dùng định lý hệ thuần nhất, nhưng nên viết rõ vì sao tập đang xét đúng là một tập nghiệm dạng đó.

### 7.2. Không kết luận chỉ từ hình thức có lũy thừa

Ràng buộc phi tuyến thường không tạo không gian con, nhưng hình thức phi tuyến không tự là một phản chứng.

Ví dụ, tập \(\{(x,y):x^2=0\}\) trên số thực chính là \(\{(0,y):y\in\mathbb R\}\), một trục tọa độ và là không gian con.

Cần xét tập nghiệm thực sự hoặc tiêu chuẩn đóng, thay vì phân loại hoàn toàn theo việc công thức có xuất hiện bình phương hay không.

## 8. Hệ không thuần nhất và tập affine

Xét:

\[
W_b=\{\mathbf x:A\mathbf x=\mathbf b\}.
\]

Nếu \(\mathbf b\ne\mathbf0\), vectơ không không thỏa hệ, nên \(W_b\) không phải không gian con của \(\mathbb R^n\), dù hệ có nghiệm.

Ví dụ:

\[
x+y=1
\]

là một đường thẳng không đi qua gốc. Hai nghiệm \((1,0)\) và \((0,1)\) có tổng \((1,1)\), không còn thỏa phương trình.

### 8.1. Nếu có một nghiệm, các nghiệm còn lại là một bản dịch

Giả sử \(\mathbf p\) là một nghiệm riêng, \(A\mathbf p=\mathbf b\). Khi đó:

\[
A\mathbf x=\mathbf b
\iff A(\mathbf x-\mathbf p)=\mathbf0.
\]

Do đó:

\[
\boxed{W_b=\mathbf p+\ker A.}
\]

Tập nghiệm là một bản dịch của không gian con \(\ker A\), thường gọi là một tập affine.

Ví dụ:

\[
\{(x,y):x+y=1\}
=(1,0)+\{t(1,-1):t\in\mathbb R\}.
\]

Phần \(t(1,-1)\) mô tả các hướng dịch chuyển giữa những nghiệm, còn \((1,0)\) chọn vị trí của đường.

### 8.2. Hiệu hai nghiệm thuộc hệ thuần nhất

Nếu \(A\mathbf u=A\mathbf v=\mathbf b\), thì:

\[
A(\mathbf u-\mathbf v)=\mathbf0.
\]

Dù tập vị trí nghiệm không là không gian con, những độ dịch chuyển giữa các nghiệm nằm trong một không gian con. Phân biệt này hữu ích khi phân tích nghiệm có ràng buộc hoặc cấu hình cần giữ một tổng cố định.

Nếu hệ không có nghiệm, tập nghiệm rỗng và cũng không là không gian con.

## 9. Tập sinh luôn tạo không gian con

Cho các vectơ \(\mathbf v_1,\ldots,\mathbf v_k\in V\). Đặt:

\[
\operatorname{span}\{\mathbf v_1,\ldots,\mathbf v_k\}
=\left\{\sum_{i=1}^{k}a_i\mathbf v_i:a_i\in\mathbb R\right\}.
\]

Tập chứa 0 bằng cách chọn mọi hệ số bằng 0. Tổng của hai tổ hợp tuyến tính là một tổ hợp với hệ số cộng lại; nhân với vô hướng cũng chỉ nhân các hệ số.

Do đó:

\[
\boxed{\operatorname{span}\{\mathbf v_1,\ldots,\mathbf v_k\}\text{ là không gian con}.}
\]

Nó là không gian con nhỏ nhất chứa những vectơ đã cho: mọi không gian con chứa chúng đều phải chứa mọi tổ hợp tuyến tính của chúng.

Theo quy ước, span của tập rỗng là \(\{\mathbf0\}\), tương ứng tổ hợp tuyến tính rỗng.

### 9.1. Danh sách ban đầu khác với span của danh sách

Tập chỉ gồm hai vectơ \(\{(1,0),(0,1)\}\) không chứa 0 và không đóng dưới cộng, nên không phải không gian con.

Nhưng span của hai vectơ đó là toàn bộ \(\mathbb R^2\), một không gian con. Không được bỏ từ “span” mà giữ nguyên kết luận.

### 9.2. Không gian cột

Nếu các cột của ma trận \(A\) là \(\mathbf a_1,\ldots,\mathbf a_n\), thì mọi tích \(A\mathbf x\) là tổ hợp tuyến tính của các cột. Tập:

\[
\operatorname{col}(A)=\{A\mathbf x:\mathbf x\in\mathbb R^n\}
\]

là span của các cột và là một không gian con của \(\mathbb R^m\), với \(A\) kích thước \(m\times n\).

Không gian nghiệm \(\ker A\) nằm ở miền vào \(\mathbb R^n\); không gian cột nằm ở miền ra \(\mathbb R^m\). Giữ đúng không gian nền giúp tránh nhầm kích thước.

## 10. Giao và hợp của các không gian con

### 10.1. Giao luôn là không gian con

Nếu \(U,W\) là các không gian con của cùng \(V\), thì \(U\cap W\) chứa 0. Với \(\mathbf u,\mathbf v\in U\cap W\), mọi tổ hợp \(a\mathbf u+b\mathbf v\) đồng thời thuộc cả hai tập, nên thuộc giao.

Vì vậy:

\[
\boxed{U\cap W\text{ là không gian con}.}
\]

Kết quả mở rộng cho giao của một họ không gian con. Về mô hình, thêm những ràng buộc tuyến tính thuần nhất tương ứng lấy giao những tập nghiệm của từng ràng buộc.

### 10.2. Hợp nói chung không là không gian con

Hợp hai trục tọa độ ở ví dụ trước cho phản ví dụ. Hợp chỉ yêu cầu thuộc ít nhất một tập; khi cộng một vectơ ở tập này với một vectơ ở tập kia, kết quả có thể không thuộc tập nào.

Với hai không gian con:

\[
\boxed{U\cup W\text{ là không gian con}iff U\subseteq W\text{ hoặc }W\subseteq U.}
\]

Chiều có chứa nhau là hiển nhiên vì hợp bằng tập lớn hơn.

Ngược lại, nếu không tập nào chứa tập kia, chọn \(\mathbf u\in U\setminus W\), \(\mathbf w\in W\setminus U\). Nếu hợp là không gian con, \(\mathbf u+\mathbf w\) phải thuộc một trong hai tập.

- Nếu tổng thuộc \(U\), trừ \(\mathbf u\in U\) cho \(\mathbf w\in U\), mâu thuẫn.
- Nếu tổng thuộc \(W\), trừ \(\mathbf w\in W\) cho \(\mathbf u\in W\), cũng mâu thuẫn.

### 10.3. Tổng hai không gian con

Tập:

\[
U+W=\{\mathbf u+\mathbf w:\mathbf u\in U,\mathbf w\in W\}
\]

lại là không gian con. Với hai phần tử của tổng, một tổ hợp tuyến tính có thể nhóm riêng phần thuộc \(U\) và phần thuộc \(W\), nên vẫn nằm trong tổng.

Tổng khác hợp: tổng hai trục tọa độ trong \(\mathbb R^2\) là cả mặt phẳng, còn hợp chỉ gồm hai trục.

## 11. Không gian con không chỉ là đường và mặt phẳng

### 11.1. Đa thức

Gọi \(P_d\) là không gian các đa thức thực bậc không quá \(d\), có cả đa thức 0. Trong \(P_d\), tập:

\[
W=\{p:p(0)=0\}
\]

là không gian con vì:

\[
(ap+bq)(0)=ap(0)+bq(0)=0
\]

khi \(p(0)=q(0)=0\).

Ngược lại, tập các đa thức có bậc **đúng bằng** 2 không là không gian con: nó không chứa đa thức 0, và hai đa thức bậc hai có thể cộng thành một đa thức bậc thấp hơn.

Ví dụ \(x^2\) và \(-x^2+1\) đều bậc hai nhưng tổng là 1.

### 11.2. Ma trận đối xứng

Trong không gian ma trận thực vuông kích thước cố định, tập các ma trận đối xứng \(A^T=A\) là không gian con:

\[
(aA+bB)^T=aA^T+bB^T=aA+bB.
\]

Ma trận 0 đối xứng, nên đầy đủ tiêu chuẩn.

### 11.3. Ma trận suy biến: chứa 0 nhưng không đóng dưới cộng

Trong \(\mathbb R^{2\times2}\), hai ma trận:

\[
A=\begin{pmatrix}1&0\\0&0\end{pmatrix},
\qquad
B=\begin{pmatrix}0&0\\0&1\end{pmatrix}
\]

đều suy biến, nhưng:

\[
A+B=I
\]

khả nghịch. Vì vậy tập mọi ma trận suy biến không là không gian con trong trường hợp này.

Không phải mọi tính chất được mô tả bằng một phương trình về ma trận đều bảo toàn qua cộng.

## 12. Ví dụ dữ liệu: tổng bằng 0 và tổng bằng 1

### 12.1. Các độ lệch có tổng bằng 0

Xét:

\[
W=\left\{\mathbf x\in\mathbb R^n:\sum_{i=1}^{n}x_i=0\right\}.
\]

Đây là nghiệm của một phương trình tuyến tính thuần nhất, nên là không gian con.

Nếu một bản ghi được trừ đi trung bình các thành phần của chính nó, các độ lệch thu được có tổng bằng 0. Mọi tổ hợp tuyến tính của những vectơ độ lệch như vậy vẫn có tổng bằng 0.

Ví dụ trong \(\mathbb R^3\), các vectơ \((1,-1,0)\) và \((2,0,-2)\) đều thuộc tập; mọi tổ hợp tuyến tính của chúng cũng vậy.

### 12.2. Các phân bố xác suất có tổng bằng 1

Một vectơ xác suất thỏa:

\[
p_i\ge0,
\qquad\sum_i p_i=1.
\]

Tập này không chứa vectơ không, nên không là không gian con của \(\mathbb R^n\). Nó cũng không đóng dưới nhân với mọi số thực hoặc cộng hai vectơ xác suất.

Dù vậy, hiệu của hai vectơ xác suất có tổng thành phần bằng 0, nên nằm trong không gian con ở phần trước.

Sự khác biệt phản ánh hai vai trò:

- Phân bố đầy đủ là một trạng thái có chuẩn hóa và không âm.
- Hiệu hai phân bố là một độ thay đổi có tổng bằng 0, có thể có thành phần âm.

Một miền ứng dụng không là không gian con vẫn có thể rất quan trọng. Kết luận “không phải không gian con” chỉ xác định những phép toán tuyến tính nào không được bảo toàn, không đánh giá tập đó là vô ích.

## 13. Kiểm tra tư cách không gian con khác với kiểm tra một vectơ thuộc tập

Với một ma trận cố định \(A\), định lý đã chứng minh tập \(\ker A\) là không gian con. Để kiểm tra một vectơ cụ thể \(\mathbf v\) có thuộc tập không, cần tính:

\[
A\mathbf v
\]

và xem có bằng \(\mathbf0\) không.

Một phép nhân ma trận đặc kích thước \(m\times n\) với vectơ thường tốn \(O(mn)\) phép tính số học cơ bản. Đây là chi phí kiểm tra **tư cách phần tử** theo cách biểu diễn đó, không phải một thuật toán tổng quát chứng minh mọi tập được mô tả tùy ý là không gian con.

### 13.1. Không chứng minh tính đóng bằng một danh sách mẫu

Một chương trình thử nhiều \(\mathbf u,\mathbf v,a,b\) có thể tìm ra phản ví dụ. Nhưng chỉ thấy các thử nghiệm đều đạt không chứng minh một mệnh đề với mọi số thực.

Với tập được mô tả bằng biểu thức đại số rõ ràng, lập luận ký hiệu hoặc một định lý phù hợp mới bảo đảm tính chất toàn bộ.

### 13.2. Số học hữu hạn và kiểm tra gần bằng 0

Trong phép tính `double`, sai số làm tròn có thể tạo một phần dư rất nhỏ dù vectơ được xây để thỏa phương trình về mặt toán học. Ngược lại, một phần dư nhỏ chỉ nói gần thỏa theo tiêu chí số đã chọn, không chứng minh bằng đúng 0 trên \(\mathbb R\).

Dung sai cần gắn với độ lớn hệ số, vectơ, thuật toán và yêu cầu bài toán. Nếu mô hình dùng số nguyên hoặc phân số chính xác và kích thước cho phép, có thể tính chính xác để phân biệt kết quả bằng 0.

Tập những vectơ có \(\|A\mathbf x\|\le\varepsilon\), với \(\varepsilon>0\) cố định, nói chung không là không gian con: nhân vectơ với hệ số lớn có thể làm phần dư vượt dung sai. Một phép kiểm tra gần đúng không thay định nghĩa tập nghiệm thuần nhất chính xác.

## 14. Một mẫu trình bày chứng minh rõ ràng

Với một tập được cho bởi ràng buộc, có thể viết:

```text
1. Nêu không gian nền V và tập W.
2. Kiểm tra vectơ không thuộc W.
3. Lấy u, v bất kỳ thuộc W và a, b bất kỳ thuộc R.
4. Dùng điều kiện của u, v để chứng minh a*u + b*v thỏa ràng buộc.
5. Kết luận theo tiêu chuẩn không gian con.
```

Nếu muốn bác bỏ:

```text
1. Chỉ ra một điều kiện cần bị vi phạm.
2. Nếu dùng phần tử cụ thể, kiểm tra chúng thật sự thuộc W.
3. Tính kết quả phép toán và chỉ ra rõ vì sao kết quả không thuộc W.
4. Kết luận W không phải không gian con của V.
```

Ví dụ, với hợp hai trục, không chỉ nói “tổng có thể ra ngoài”. Cần đưa \((1,0)\), \((0,1)\), tính tổng \((1,1)\) và kiểm tra tích tọa độ bằng 1, khác 0.

Một phản ví dụ đúng và đầy đủ mạnh hơn nhiều thử nghiệm thuận lợi, vì nó trực tiếp bác bỏ mệnh đề “với mọi”.

## 15. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Chỉ cần chứa vectơ không | Còn cần đóng dưới cộng và mọi vô hướng trong trường đang xét. |
| Chỉ cần đóng dưới nhân vô hướng | Hợp hai trục vẫn thất bại dưới phép cộng. |
| Chỉ kiểm tra hệ số dương | Không gian con trên \(\mathbb R\) phải đóng cả với số âm và 0. |
| Tập rỗng thỏa tính đóng nên là không gian con | Không gian con phải không rỗng và chứa vectơ không. |
| Mọi đường thẳng hoặc mặt phẳng đều là không gian con | Trong không gian tọa độ với phép toán chuẩn, chúng phải đi qua gốc. |
| Mọi tập nghiệm phương trình đều là không gian con | Hệ tuyến tính thuần nhất cho kết luận chuẩn; phương trình khác cần kiểm tra. |
| Có bình phương thì chắc chắn không phải | Một ràng buộc phi tuyến có thể mô tả đúng một tập tuyến tính. |
| Hợp của các không gian con luôn là không gian con | Giao luôn đúng; hợp hai tập chỉ đúng khi một tập chứa tập kia. |
| Một danh sách vectơ chính là không gian do nó sinh | Cần lấy mọi tổ hợp tuyến tính, không chỉ các phần tử ban đầu. |
| Thử nhiều dữ liệu đều đạt là một chứng minh | Điều kiện định lượng trên mọi phần tử cần lập luận tổng quát. |
| Gần thỏa hệ thuần nhất nghĩa thuộc đúng không gian nghiệm | Đó là khái niệm số gần đúng, cần phân biệt với tư cách phần tử chính xác. |

## 16. Bài tập tự kiểm tra

### Bài 1: Một đường qua gốc

Xét \(W=\{(x,y)\in\mathbb R^2:y=3x\}\). Chứng minh là không gian con và viết một vectơ sinh.

**Gợi ý đối chiếu:** Mọi phần tử có dạng \(t(1,3)\), nên \(W=\operatorname{span}\{(1,3)\}\).

### Bài 2: Một đường bị dịch

Xét \(W=\{(x,y):y=3x+1\}\). Có phải không gian con không?

**Gợi ý đối chiếu:** Không, vì vectơ không không thỏa. Tập là một đường affine, không phải một đường con qua gốc.

### Bài 3: Không âm

Xét \(W=\{(x,y):x\ge0,y\ge0\}\). Chỉ ra điều kiện không gian con thất bại.

**Gợi ý đối chiếu:** \((1,1)\) thuộc tập nhưng nhân với -1 cho \((-1,-1)\) không thuộc tập.

### Bài 4: Ràng buộc tọa độ

Tập \(W=\{(x,y,z):x=z\}\) có là không gian con không? Viết biểu diễn theo tham số.

**Gợi ý đối chiếu:** Có. Mọi phần tử là \(s(1,0,1)+t(0,1,0)\), hoặc xem đây là nghiệm \(x-z=0\).

### Bài 5: Giao và hợp

Cho \(U\) là trục ngang, \(W\) là trục dọc trong \(\mathbb R^2\). Xác định \(U\cap W\), \(U\cup W\), \(U+W\) và tập nào là không gian con.

**Gợi ý đối chiếu:** Giao là \(\{0\}\), hợp là hai trục, tổng là \(\mathbb R^2\). Giao và tổng là không gian con; hợp không phải.

### Bài 6: Đa thức đúng bậc

Tập mọi đa thức có bậc đúng bằng 1 có là không gian con của \(P_2\) không?

**Gợi ý đối chiếu:** Không. Nó không chứa đa thức 0; hai đa thức \(x\) và \(-x\) cũng cộng thành 0 ngoài tập.

### Bài 7: Ràng buộc phi tuyến nhưng tập tuyến tính

Xét \(W=\{(x,y)\in\mathbb R^2:y^2=0\}\). Có phải không gian con không?

**Gợi ý đối chiếu:** Có. Trên số thực, \(y^2=0\iff y=0\), nên đây là trục ngang.

### Bài 8: Nghiệm hệ không thuần nhất

Nếu \(A\mathbf p=\mathbf b\ne0\), giải thích vì sao tập mọi nghiệm không là không gian con nhưng hiệu hai nghiệm luôn thuộc \(\ker A\).

**Gợi ý đối chiếu:** Vectơ không không thỏa \(A\mathbf x=\mathbf b\). Với hai nghiệm \(\mathbf u,\mathbf v\), tính tuyến tính cho \(A(\mathbf u-\mathbf v)=\mathbf b-\mathbf b=0\).

## 17. Những điều cần nắm vững

Không gian con là một tập không rỗng giữ nguyên phép cộng và nhân vô hướng của không gian nền. Tiêu chuẩn kiểm tra là chứa vectơ không và đóng dưới hai phép toán, hoặc tương đương đóng dưới mọi tổ hợp tuyến tính của hai phần tử.

Để chứng minh, cần lập luận với phần tử và hệ số tùy ý. Để bác bỏ, chỉ cần một phản ví dụ kiểm tra được. Hệ tuyến tính thuần nhất, span và giao các không gian con cung cấp những cách nhận diện cấu trúc đúng; hệ không thuần nhất, hợp tùy ý và các ràng buộc không âm thường đòi hỏi phân biệt cẩn thận.

Không gian con là một khái niệm đại số, không chỉ một hình vẽ. Giữ rõ không gian nền, miền vô hướng, phép toán và điều kiện chính xác giúp áp dụng nó cho vectơ tọa độ, đa thức, ma trận và các mô hình dữ liệu có ràng buộc.