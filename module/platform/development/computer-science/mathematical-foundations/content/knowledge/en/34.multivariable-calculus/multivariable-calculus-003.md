# Đạo hàm riêng và sự phụ thuộc theo từng biến

Một hàm nhiều biến nhận nhiều đầu vào cùng lúc. Để hiểu sự phụ thuộc vào từng đầu vào, ta có thể thay đổi một biến và giữ các biến còn lại cố định. Đạo hàm của lát cắt một biến thu được chính là một đạo hàm riêng.

Đạo hàm riêng là công cụ cơ bản để phân tích độ nhạy, xây dựng gradient và tính đạo hàm của các mô hình có nhiều tham số. Nhưng nó chỉ mô tả một cách thay đổi đầu vào cụ thể. Khi nhiều biến cùng thay đổi hoặc bị ràng buộc với nhau, cần kết hợp các đạo hàm theo đúng quy tắc, với những giả thiết đủ để phép xấp xỉ có ý nghĩa.

## 1. Hàm nhiều biến và các lát cắt một biến

Xét hàm vô hướng

\[
f:D\subseteq\mathbb R^2\to\mathbb R,
\qquad (x,y)\mapsto f(x,y).
\]

Đầu vào là một cặp số; đầu ra là một số. Miền \(D\) có thể có điều kiện như \(x>0\), \(x+y>0\) hoặc một giới hạn hình học.

Tại điểm \((a,b)\) nằm trong phần trong của miền, có hai lát cắt tự nhiên:

\[
g(x)=f(x,b),
\qquad h(y)=f(a,y).
\]

Trong \(g\), biến \(y\) được giữ bằng \(b\), chỉ \(x\) thay đổi. Trong \(h\), biến \(x\) được giữ bằng \(a\), chỉ \(y\) thay đổi.

Đồ thị \(z=f(x,y)\) là một mặt trong không gian ba chiều. Hai lát cắt tương ứng với việc cắt mặt bởi các mặt phẳng \(y=b\) và \(x=a\). Mỗi giao tuyến lại là một đồ thị một biến có thể phân tích bằng đạo hàm thông thường.

Cách nhìn này không yêu cầu các đại lượng đầu vào độc lập về mặt thống kê. “Giữ biến khác cố định” mô tả thao tác trên các tọa độ của mô hình, không phải một giả thiết xác suất.

## 2. Định nghĩa đạo hàm riêng

Đạo hàm riêng theo \(x\) tại \((a,b)\) là

\[
\boxed{
\frac{\partial f}{\partial x}(a,b)
=\lim_{t\to0}\frac{f(a+t,b)-f(a,b)}t,}
\]

nếu giới hạn hữu hạn tồn tại.

Tương tự,

\[
\boxed{
\frac{\partial f}{\partial y}(a,b)
=\lim_{t\to0}\frac{f(a,b+t)-f(a,b)}t.}
\]

Các ký hiệu thường dùng:

\[
f_x,\quad \partial_xf,\quad\frac{\partial f}{\partial x},
\]

và tương tự cho \(y\).

Ký hiệu \(\partial\) nhắc rằng ta chỉ thay đổi một trong nhiều biến. Trong định nghĩa \(f_x\), tọa độ \(y\) luôn bằng \(b\), không đi theo \(a+t\) và cũng không bị thay bằng không.

Điểm nằm trong phần trong của miền giúp cả hai phía của lát cắt đều hợp lệ khi \(t\) đủ nhỏ. Tại biên miền, có thể chỉ còn một phía hoặc không có chuyển động theo một trục; khi đó cần phát biểu rõ đạo hàm một phía hay cách mở rộng miền, thay vì mặc nhiên dùng định nghĩa hai phía trên.

## 3. Ví dụ trực tiếp từ định nghĩa

Xét

\[
f(x,y)=x^2y+3y^2.
\]

Đối với biến \(x\), giữ \(y\) cố định:

\[
\frac{f(x+t,y)-f(x,y)}t
=\frac{((x+t)^2-x^2)y}{t}
=2xy+ty.
\]

Cho \(t\to0\), ta được

\[
\boxed{f_x(x,y)=2xy.}
\]

Đối với biến \(y\), giữ \(x\) cố định:

\[
\frac{f(x,y+t)-f(x,y)}t
=x^2+6y+3t.
\]

Do đó,

\[
\boxed{f_y(x,y)=x^2+6y.}
\]

Tại \((2,1)\),

\[
f(2,1)=7,
\qquad f_x(2,1)=4,
\qquad f_y(2,1)=10.
\]

Nghĩa là quanh điểm này, nếu chỉ tăng \(x\) một lượng nhỏ \(h\), mức thay đổi bậc nhất khoảng \(4h\). Nếu chỉ tăng \(y\) một lượng nhỏ \(k\), mức thay đổi bậc nhất khoảng \(10k\).

Đạo hàm riêng là một tốc độ cục bộ. Nó không nói rằng thay \(x\) một lượng lớn bất kỳ sẽ làm giá trị hàm thay đổi đúng bằng \(4h\).

## 4. Tính bằng các quy tắc đạo hàm quen thuộc

Khi lấy đạo hàm riêng theo một biến, các biến còn lại đóng vai trò hằng số. Ta vẫn dùng quy tắc tổng, tích, thương và chuỗi như giải tích một biến.

| Hàm | Đạo hàm theo \(x\) | Đạo hàm theo \(y\) |
|---|---|---|
| \(x^2y^3\) | \(2xy^3\) | \(3x^2y^2\) |
| \(e^{xy}\) | \(ye^{xy}\) | \(xe^{xy}\) |
| \(\sin(x+y)\) | \(\cos(x+y)\) | \(\cos(x+y)\) |
| \(\ln(x+y^2)\) | \(1/(x+y^2)\) | \(2y/(x+y^2)\) |

Dòng logarit chỉ hợp lệ trên miền \(x+y^2>0\). Việc có một biểu thức đại số cho đạo hàm không cho phép đánh giá nó tại điểm mà hàm ban đầu không được xác định.

Ví dụ với thương,

\[
f(x,y)=\frac{x}{1+y^2},
\]

thì

\[
f_x(x,y)=\frac1{1+y^2},
\qquad
f_y(x,y)=-\frac{2xy}{(1+y^2)^2}.
\]

Theo \(x\), mẫu số là hằng số. Theo \(y\), tử số \(x\) là hệ số hằng, còn mẫu số thay đổi.

Một lỗi thường gặp là hiểu “coi \(y\) là hằng số” thành “đạo hàm của mọi biểu thức chứa \(y\) bằng không”. Trong \(x^2y\), \(y\) là hệ số, nhưng phần \(x^2\) vẫn thay đổi theo \(x\).

## 5. Đạo hàm riêng tại một điểm và hàm đạo hàm riêng

Ký hiệu \(f_x(x,y)\) thường chỉ một hàm mới được xác định tại những điểm mà giới hạn tương ứng tồn tại. Ký hiệu \(f_x(a,b)\) là giá trị số của hàm đó tại một điểm.

Hai cách tính sau thường tương đương khi các biểu thức trơn trên miền phù hợp:

1. Tính công thức \(f_x(x,y)\), rồi thay \((x,y)=(a,b)\).
2. Giữ \(y=b\), lấy đạo hàm của \(g(x)=f(x,b)\), rồi tính \(g'(a)\).

Tuy nhiên, với hàm có cách gán riêng tại một điểm hoặc có nhiều nhánh, không được tự động kéo dài công thức đạo hàm từ vùng khác đến điểm đó. Cần quay lại định nghĩa giới hạn theo đúng lát cắt.

Ví dụ, nếu một hàm được cho bằng một công thức khi \((x,y)\ne(0,0)\) và một giá trị riêng tại gốc, đạo hàm riêng ở gốc phải được kiểm tra từ \(f(t,0)\) và \(f(0,t)\), không chỉ bằng cách thay \(x=y=0\) vào công thức chưa chắc xác định ở đó.

## 6. Mở rộng đến n biến và ký hiệu gradient

Với

\[
f:\mathbb R^n\supseteq D\to\mathbb R,
\qquad x=(x_1,\ldots,x_n)^T,
\]

đặt \(e_i\) là vectơ đơn vị theo trục thứ \(i\). Đạo hàm riêng là

\[
\boxed{
\frac{\partial f}{\partial x_i}(a)
=\lim_{t\to0}\frac{f(a+te_i)-f(a)}t.}
\]

Ta chỉ thay đổi tọa độ thứ \(i\). Nếu các đạo hàm riêng tồn tại, có thể ghép chúng thành vectơ gradient theo quy ước cột:

\[
\nabla f(a)=
\begin{bmatrix}
\partial f/\partial x_1(a)\\
\vdots\\
\partial f/\partial x_n(a)
\end{bmatrix}.
\]

Gradient tập hợp thông tin theo các trục. Muốn dùng nó như một mô hình tuyến tính cho **mọi thay đổi đồng thời**, cần thêm tính khả vi toàn phần được trình bày ở mục tiếp theo.

Nếu đầu ra là một vectơ \(F=(F_1,\ldots,F_m)^T\), các đạo hàm riêng được tổ chức thành ma trận Jacobian:

\[
J_F(a)=\left[\frac{\partial F_i}{\partial x_j}(a)\right]_{i,j},
\]

kích thước \(m\times n\). Mỗi hàng liên quan đến một đầu ra; mỗi cột liên quan đến một biến đầu vào. Trong bài này, trọng tâm vẫn là hàm vô hướng và ảnh hưởng theo từng biến.

## 7. Thay đổi nhiều biến cùng lúc cần một xấp xỉ toàn phần

Nếu \(f\) khả vi toàn phần tại \((a,b)\), thì

\[
f(a+h,b+k)
=f(a,b)+f_x(a,b)h+f_y(a,b)k+r(h,k),
\]

với

\[
\frac{r(h,k)}{\sqrt{h^2+k^2}}\to0
\quad\text{khi }(h,k)\to(0,0).
\]

Phần chính là một ánh xạ tuyến tính theo cặp thay đổi \((h,k)\). Dạng ngắn gọn là

\[
\Delta f\approx\nabla f(a,b)^T
\begin{bmatrix}h\\k\end{bmatrix}.
\]

Một điều kiện đủ thuận tiện: các đạo hàm riêng tồn tại trong một lân cận của điểm và liên tục tại điểm đó. Khi ấy, mô hình tuyến tính trên hợp lệ.

Với hàm đa thức \(f(x,y)=x^2y+3y^2\), điều kiện này được thỏa mãn. Quanh \((2,1)\),

\[
\Delta f\approx4h+10k.
\]

Nếu \(h=0.01\), \(k=-0.02\), dự đoán là

\[
\Delta f\approx-0.16.
\]

Tính trực tiếp:

\[
f(2.01,0.98)=6.840498,
\]

nên độ thay đổi đúng là \(-0.159502\). Sai lệch giữa thay đổi đúng và mô hình bậc nhất bằng \(0.000498\).

Đây là xấp xỉ cục bộ, không phải một đẳng thức cho mọi kích thước bước. Những tích chéo và các số hạng bậc cao của thay đổi được gom vào phần dư.

## 8. Có các đạo hàm riêng chưa đủ để bảo đảm liên tục

Xét

\[
f(x,y)=
\begin{cases}
\dfrac{xy}{x^2+y^2},&(x,y)\ne(0,0),\\
0,&(x,y)=(0,0).
\end{cases}
\]

Trên hai trục,

\[
f(t,0)=0,
\qquad f(0,t)=0.
\]

Vì vậy,

\[
f_x(0,0)=0,
\qquad f_y(0,0)=0.
\]

Nhưng trên đường \(y=x\), với \(x\ne0\),

\[
f(x,x)=\frac12.
\]

Do đó hàm không liên tục tại gốc. Hai lát cắt theo trục không phát hiện được hành vi theo đường chéo.

Có thể có tình huống mạnh hơn: hàm liên tục và có các đạo hàm riêng mà vẫn chưa khả vi toàn phần. Chẳng hạn,

\[
g(x,y)=
\begin{cases}
\dfrac{xy}{\sqrt{x^2+y^2}},&(x,y)\ne(0,0),\\
0,&(x,y)=(0,0).
\end{cases}
\]

Ta có \(|g(x,y)|\le\tfrac12\sqrt{x^2+y^2}\), nên \(g\) liên tục tại gốc. Hai đạo hàm riêng tại gốc vẫn bằng không. Tuy nhiên, với \(x=y=t\ne0\),

\[
\frac{|g(t,t)|}{\sqrt{t^2+t^2}}=\frac12,
\]

không tiến về không. Mô hình tuyến tính dựa trên hai đạo hàm riêng bằng không không có phần dư nhỏ hơn bậc khoảng cách. Hàm không khả vi toàn phần tại gốc.

Vì vậy, “đã tính đủ các đạo hàm riêng” và “đã chứng minh khả vi toàn phần” là hai kết luận khác nhau.

## 9. Đạo hàm theo hướng và điều kiện dùng gradient

Với vectơ hướng \(v\), đạo hàm theo hướng tại \(a\) là

\[
D_vf(a)=\lim_{t\to0}\frac{f(a+tv)-f(a)}t,
\]

nếu giới hạn tồn tại. Khi \(\|v\|_2=1\), đại lượng được đo trên mỗi đơn vị độ dài theo hướng đó. Nếu \(v\) không chuẩn hóa, nó phản ánh tốc độ theo tham số \(t\) với độ lớn hướng đã cho.

Các đạo hàm riêng là các trường hợp \(v=e_i\). Nếu \(f\) khả vi toàn phần tại \(a\), thì

\[
\boxed{D_vf(a)=\nabla f(a)^Tv.}
\]

Ví dụ, với \(f(x,y)=x^2y+3y^2\) tại \((2,1)\), gradient là \((4,10)^T\). Theo hướng đơn vị

\[
v=\frac1{\sqrt2}(1,-1)^T,
\]

ta có

\[
D_vf(2,1)=\frac{4-10}{\sqrt2}=-3\sqrt2.
\]

Đầu vào tăng theo \(x\) và giảm theo \(y\) cùng lúc; hai ảnh hưởng được cộng với đúng dấu và tỷ lệ.

Không được dùng công thức tích vô hướng này chỉ dựa trên sự tồn tại riêng lẻ của các đạo hàm theo trục. Các phản ví dụ ở mục 8 cho thấy vì sao phải kiểm tra giả thiết khả vi phù hợp.

## 10. Khi các biến phụ thuộc nhau: dùng quy tắc chuỗi

Giả sử đầu vào thực tế nằm trên một đường

\[
x=x(t),\qquad y=y(t).
\]

Nếu \(f\) khả vi toàn phần tại các điểm đang xét và hai hàm tọa độ khả vi, thì

\[
\boxed{
\frac{d}{dt}f(x(t),y(t))
=f_x(x(t),y(t))x'(t)+f_y(x(t),y(t))y'(t).}
\]

Đạo hàm của đầu ra theo \(t\) cộng ảnh hưởng qua mọi đường phụ thuộc.

Đặc biệt, nếu \(y=g(x)\), thì

\[
\frac{d}{dx}f(x,g(x))
=f_x(x,g(x))+f_y(x,g(x))g'(x).
\]

### Ví dụ đơn giản

Cho \(f(x,y)=x^2+y^2\), và đầu vào bị ràng buộc \(y=x\). Đạo hàm riêng theo \(x\) là \(2x\), vì khi tính nó ta giữ \(y\) cố định.

Nhưng hàm bị hạn chế lên đường ràng buộc là \(f(x,x)=2x^2\), có đạo hàm \(4x\). Quy tắc chuỗi cho đúng kết quả:

\[
2x+2y\cdot1\bigm|_{y=x}=4x.
\]

Hai phép tính trả lời hai câu hỏi về cách thay đổi đầu vào khác nhau.

### Ví dụ giữ tổng hai biến không đổi

Với \(f(x,y)=x^2y+3y^2\), xét ràng buộc \(x+y=3\). Khi tăng \(x\), phải giảm \(y\) cùng lượng, nên

\[
\frac{d}{dx}f(x,3-x)=f_x-f_y.
\]

Tại \((2,1)\), tốc độ bằng \(4-10=-6\), trong khi đạo hàm riêng theo \(x\) là \(4\). Một thay đổi làm đầu ra tăng khi giữ \(y\) cố định có thể làm đầu ra giảm khi đi theo ràng buộc.

## 11. Theo dõi phụ thuộc trong một đồ thị tính toán

Xét các phép tính trung gian

\[
u=xy,\qquad v=x+y,\qquad z=u^2+v.
\]

Đầu ra \(z\) nhận ảnh hưởng từ \(x\) qua cả \(u\) lẫn \(v\). Khi \(x,y\) được xem là hai đầu vào độc lập theo tọa độ,

\[
\frac{\partial z}{\partial x}
=\frac{\partial z}{\partial u}\frac{\partial u}{\partial x}
+\frac{\partial z}{\partial v}\frac{\partial v}{\partial x}
=2u\,y+1=2xy^2+1.
\]

Tương tự,

\[
\frac{\partial z}{\partial y}=2u\,x+1=2x^2y+1.
\]

```mermaid
flowchart LR
    X["x"] --> U["u = xy"]
    Y["y"] --> U
    X --> V["v = x + y"]
    Y --> V
    U --> Z["z = u² + v"]
    V --> Z
```

Chỉ xét một đường phụ thuộc sẽ bỏ sót một phần đạo hàm. Nếu sau đó \(y\) lại được xác định bởi một hàm của \(x\), cần cộng thêm ảnh hưởng qua đường \(x\to y\to z\) theo quy tắc chuỗi của hàm hợp.

Đây là nguyên lý toán học phía sau việc lan truyền đạo hàm trong đồ thị tính toán: nhân dọc mỗi chuỗi phụ thuộc và cộng các đóng góp đi đến cùng một đầu ra.

## 12. Ví dụ với một hàm mất mát nhiều tham số

Xét

\[
L(w_1,w_2)=(w_1+2w_2-3)^2+\lambda(w_1^2+w_2^2),
\qquad\lambda\ge0.
\]

Trong lần tính này, \(\lambda\) là một tham số cố định. Đặt phần dư \(r=w_1+2w_2-3\). Khi đó,

\[
\frac{\partial L}{\partial w_1}=2r+2\lambda w_1,
\]

\[
\frac{\partial L}{\partial w_2}=4r+2\lambda w_2.
\]

Hệ số \(4r\) ở dòng thứ hai đến từ đạo hàm của biểu thức bên trong theo \(w_2\) bằng \(2\). Đây là quy tắc chuỗi, không chỉ đạo hàm của bình phương.

Với \(\lambda=1\), tại \((w_1,w_2)=(1,0)\), ta có \(r=-2\), nên

\[
\nabla L(1,0)=(-2,-8)^T.
\]

Nếu chỉ tăng một tham số một lượng dương rất nhỏ, các đạo hàm âm cho biết mức mất mát giảm đến bậc nhất. Nếu cập nhật cả hai tham số, cần xét tổng hai đóng góp theo thay đổi cụ thể.

Đạo hàm riêng bằng không tại một điểm chỉ có nghĩa tốc độ theo trục đó bằng không đến bậc nhất ở điểm ấy. Nó chưa chứng minh điểm là cực tiểu, chưa bảo đảm giá trị không đổi trên một đoạn và chưa mô tả các số hạng bậc cao.

## 13. Đạo hàm riêng cấp hai và thứ tự lấy đạo hàm

Nếu các hàm đạo hàm riêng tiếp tục có đạo hàm riêng, ta có thể xét cấp hai. Trong mục này, quy ước rõ

\[
f_{xy}=\frac{\partial}{\partial y}\left(\frac{\partial f}{\partial x}\right),
\qquad
f_{yx}=\frac{\partial}{\partial x}\left(\frac{\partial f}{\partial y}\right).
\]

Với \(f(x,y)=x^2y+3y^2\),

\[
f_{xx}=2y,\qquad f_{xy}=2x,
\qquad f_{yx}=2x,\qquad f_{yy}=6.
\]

Một điều kiện đủ quen thuộc để hai đạo hàm hỗn hợp bằng nhau là chúng tồn tại và liên tục trong một lân cận thích hợp của điểm. Chỉ biết hai đạo hàm hỗn hợp tồn tại tại điểm chưa đủ để tự động đổi thứ tự.

Ví dụ, đặt

\[
h(x,y)=
\begin{cases}
\dfrac{xy(x^2-y^2)}{x^2+y^2},&(x,y)\ne(0,0),\\
0,&(x,y)=(0,0).
\end{cases}
\]

Từ định nghĩa theo lát cắt,

\[
h_x(0,y)=-y,\qquad h_y(x,0)=x.
\]

Các công thức bao gồm cả giá trị bằng không tại gốc. Do đó,

\[
h_{xy}(0,0)=-1,
\qquad h_{yx}(0,0)=1.
\]

Ví dụ nhấn mạnh rằng thứ tự lấy đạo hàm và các giả thiết cho phép đổi thứ tự cần được giữ rõ ràng.

## 14. Ước lượng đạo hàm riêng bằng sai phân

Khi chỉ có thủ tục tính \(f\), có thể ước lượng theo từng tọa độ. Sai phân tiến theo \(x_i\) là

\[
\frac{f(a+he_i)-f(a)}h,
\]

và sai phân trung tâm là

\[
\boxed{
\frac{f(a+he_i)-f(a-he_i)}{2h}.}
\]

Các biểu thức chỉ dịch tọa độ thứ \(i\); mọi tọa độ khác giữ nguyên. Điểm dịch phải vẫn thuộc miền.

Nếu lát cắt có đủ đạo hàm trơn, sai số cắt của sai phân tiến thường là \(O(h)\), còn sai phân trung tâm là \(O(h^2)\). Các bậc này cần những chặn đạo hàm tương ứng trên một lân cận, không áp dụng chỉ từ việc đạo hàm tại điểm tồn tại.

Khi đánh giá hàm có sai số tuyệt đối không quá \(\varepsilon_f\), phép trừ hai giá trị gần nhau rồi chia cho \(h\) có thể khuếch đại sai số. Với công thức trung tâm, đóng góp từ sai số hai lần đánh giá được chặn bởi \(\varepsilon_f/|h|\).

Vì vậy, giảm \(h\) làm sai số cắt giảm nhưng có thể làm sai số đánh giá bị khuếch đại. Không nên coi bước nhỏ nhất máy biểu diễn được là bước tốt nhất.

Ước lượng gradient theo sai phân trung tâm từng tọa độ cần \(2n\) lần đánh giá hàm trong cách làm trực tiếp. Các phương pháp lan truyền đạo hàm dùng cấu trúc đồ thị tính toán để tính đạo hàm theo quy tắc chuỗi, với cách tổ chức chi phí khác; chúng không dựa vào việc chọn bước sai phân này.

## 15. Ý nghĩa của độ nhạy và đơn vị đo

Nếu đầu ra có đơn vị \(Z\), biến \(x\) có đơn vị \(X\), thì \(f_x\) có đơn vị \(Z/X\). Đạo hàm theo một biến khác có thể mang đơn vị khác.

Vì vậy, không nên chỉ nhìn \(|f_x|>|f_y|\) rồi kết luận biến \(x\) “quan trọng hơn” trong mọi nghĩa. Cần xét kích thước thay đổi thực tế và đơn vị của từng biến. Trong mô hình bậc nhất, các đóng góp là \(f_x\Delta x\) và \(f_y\Delta y\), có cùng đơn vị đầu ra.

Nếu đổi cách đo một tọa độ, giá trị số của đạo hàm theo tọa độ đó cũng đổi. Muốn so sánh ảnh hưởng, có thể chọn các thay đổi đầu vào có ý nghĩa trong bài toán hoặc chuẩn hóa thang đo một cách minh bạch.

Đạo hàm riêng mô tả sự phụ thuộc cục bộ trong một hàm đã cho. Một diễn giải nhân quả trong dữ liệu thực tế còn cần các giả thiết về mô hình và cách các biến được thay đổi; bản thân phép lấy đạo hàm không tự cung cấp những giả thiết đó.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Giữ biến khác cố định nghĩa là thay nó bằng không | Giữ nguyên giá trị của nó trong lát cắt |
| Biểu thức chứa biến khác đều có đạo hàm bằng không | Biến khác có thể là hệ số của một phần vẫn phụ thuộc biến đang xét |
| Đạo hàm riêng theo x bằng đạo hàm khi y cũng thay đổi theo x | Trường hợp phụ thuộc cần quy tắc chuỗi |
| Có đủ các đạo hàm riêng thì hàm liên tục | Hai lát cắt theo trục có thể bỏ sót đường đi khác |
| Liên tục và có các đạo hàm riêng thì chắc chắn khả vi toàn phần | Vẫn cần điều kiện đủ hoặc kiểm tra phần dư toàn phần |
| Có thể dùng gradient cho mọi hướng chỉ từ các đạo hàm riêng | Công thức theo mọi hướng cần giả thiết khả vi phù hợp |
| Đạo hàm hỗn hợp luôn đổi thứ tự được | Cần giả thiết đủ, chẳng hạn tính liên tục thích hợp của cấp hai |
| Đạo hàm riêng bằng không là đã tìm được cực tiểu | Đây chỉ là thông tin bậc nhất tại điểm |
| Bước sai phân càng nhỏ càng chính xác | Sai số đánh giá có thể bị khuếch đại khi chia cho bước nhỏ |
| Đạo hàm lớn hơn là biến quan trọng hơn bất kể đơn vị | Cần xét thang đo và mức thay đổi của đầu vào |

## 17. Bài tập tự kiểm tra

### Bài 1: Tính theo từng biến

Cho \(f(x,y)=x^3y+e^y\). Tìm \(f_x,f_y\) và giá trị tại \((1,0)\).

**Lời giải:**

\[
f_x=3x^2y,\qquad f_y=x^3+e^y.
\]

Do đó \(f_x(1,0)=0\), \(f_y(1,0)=2\).

### Bài 2: Không quên miền xác định

Với \(f(x,y)=\ln(x+y)\), tìm hai đạo hàm riêng và xét điểm \((1,-1)\).

**Lời giải:** Trên miền \(x+y>0\),

\[
f_x=f_y=\frac1{x+y}.
\]

Điểm \((1,-1)\) không thuộc miền, nên không có giá trị hàm hay đạo hàm riêng của hàm đã cho tại đó.

### Bài 3: Một thay đổi đồng thời

Tại một điểm, hàm khả vi có gradient \((3,-2)^T\). Với thay đổi \((h,k)=(0.01,0.02)\), ước lượng thay đổi bậc nhất.

**Lời giải:**

\[
\Delta f\approx3\cdot0.01-2\cdot0.02=-0.01.
\]

Đây là xấp xỉ cục bộ; độ chính xác cụ thể còn phụ thuộc phần dư.

### Bài 4: Đầu vào bị ràng buộc

Cho \(f(x,y)=xy\), với \(y=x^2\). So sánh \(f_x(x,y)\) với đạo hàm của hàm một biến \(f(x,x^2)\).

**Lời giải:** \(f_x=y\). Trên đường ràng buộc, hàm bằng \(x^3\), có đạo hàm \(3x^2\). Quy tắc chuỗi cho \(y+x\cdot2x=3x^2\) sau khi thay \(y=x^2\).

### Bài 5: Đạo hàm riêng không đủ kiểm soát mọi đường

Hàm ở mục 8 có \(f_x(0,0)=f_y(0,0)=0\). Vì sao không thể kết luận \(f\) liên tục tại gốc?

**Lời giải:** Đạo hàm riêng chỉ xét hai trục. Trên đường \(y=x\ne0\), giá trị bằng \(1/2\), không tiến về \(f(0,0)=0\). Do đó hàm không liên tục.

### Bài 6: Thứ tự lấy đạo hàm cấp hai

Với \(f(x,y)=x^2y^3\), theo quy ước \(f_{xy}=\partial_y(\partial_xf)\), tìm \(f_{xy},f_{yx}\).

**Lời giải:** \(f_x=2xy^3\), nên \(f_{xy}=6xy^2\). Đồng thời \(f_y=3x^2y^2\), nên \(f_{yx}=6xy^2\). Các đạo hàm này liên tục khắp mặt phẳng, phù hợp với việc hai thứ tự cho cùng kết quả.

### Bài 7: Chuẩn hóa hướng

Với gradient \((4,10)^T\), tốc độ theo tham số dọc vectơ \((1,-1)^T\) bằng bao nhiêu? Tốc độ trên mỗi đơn vị độ dài theo cùng hướng bằng bao nhiêu?

**Lời giải:** Tốc độ theo tham số là \(4-10=-6\). Vectơ đơn vị là \((1,-1)^T/\sqrt2\), nên tốc độ trên mỗi đơn vị độ dài là \(-6/\sqrt2=-3\sqrt2\), với giả thiết khả vi toàn phần.

## 18. Những điểm cần ghi nhớ

Đạo hàm riêng là đạo hàm của một lát cắt: thay đổi một tọa độ, giữ các tọa độ khác cố định. Nó có định nghĩa giới hạn và có thể tính bằng các quy tắc đạo hàm một biến khi miền và công thức phù hợp.

Các đạo hàm riêng mô tả ảnh hưởng theo các trục, còn việc thay đổi nhiều biến hoặc đi theo ràng buộc cần thông tin khả vi toàn phần và quy tắc chuỗi. Sự tồn tại của các đạo hàm riêng một mình không bảo đảm liên tục hay xấp xỉ tuyến tính theo mọi hướng.

Khi dùng đạo hàm riêng trong mô hình tính toán, cần theo dõi mọi đường phụ thuộc, kiểm tra miền, giữ rõ biến nào đang cố định và so sánh độ nhạy cùng với thang đo của các đầu vào.