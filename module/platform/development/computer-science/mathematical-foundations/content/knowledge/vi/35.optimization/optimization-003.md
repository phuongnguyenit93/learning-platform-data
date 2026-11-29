# Cực tiểu cục bộ, cực tiểu toàn cục và sự tồn tại nghiệm

Một thuật toán tìm được một điểm có giá trị hàm nhỏ chưa đồng nghĩa đã tìm được nghiệm tối ưu toàn cục. Ngay cả trước khi chọn thuật toán, bài toán có thể không có điểm nào đạt giá trị tốt nhất, dù hàm có một cận dưới hữu hạn.

Để lập luận chính xác, cần tách các câu hỏi: điểm đang xét có khả thi không, tốt nhất trong vùng nào, giá trị tối ưu có được đạt không và nếu có thì nghiệm có duy nhất không. Các câu hỏi này liên quan nhưng có những giả thiết và cách chứng minh khác nhau.

## 1. Mô hình một bài toán cực tiểu

Xét

\[
\min_{x\in C}f(x),
\]

trong đó:

- \(x\) là biến quyết định, thường thuộc \(\mathbb R^n\).
- \(C\) là tập khả thi, chứa các lựa chọn được phép.
- \(f:C\to\mathbb R\) là hàm mục tiêu cần làm nhỏ.

Một điểm \(x\in C\) là khả thi. Điểm nằm ngoài \(C\) không thể là nghiệm của bài toán, dù có giá trị theo một công thức mở rộng thấp hơn các điểm khả thi.

Trong học máy, \(x\) có thể là vectơ tham số và \(f\) là hàm mất mát. Trong một mô hình phân bổ tài nguyên, \(C\) chứa các giới hạn công suất và \(f\) mô tả mức tiêu thụ. Trong bài toán rời rạc, \(C\) có thể là một tập cấu hình hữu hạn.

Bài học chủ yếu dùng không gian hữu hạn chiều \(\mathbb R^n\). Các khái niệm địa phương luôn được hiểu tương đối với tập khả thi đã nêu.

## 2. Giá trị tối ưu, nghiệm tối ưu và cận dưới đúng

Với \(C\ne\varnothing\), đặt

\[
p_*=\inf_{x\in C}f(x).
\]

Đây là **cận dưới đúng** của tập giá trị: cận dưới lớn nhất. Nó có thể hữu hạn hoặc bằng \(-\infty\) nếu hàm không bị chặn dưới.

Một điểm \(x_*\in C\) là nghiệm tối ưu toàn cục nếu

\[
f(x_*)=p_*.
\]

Khi có điểm đạt cận dưới, ta mới có thể viết giá trị nhỏ nhất theo nghĩa được đạt:

\[
\min_{x\in C}f(x)=f(x_*).
\]

Tập nghiệm được ký hiệu

\[
\boxed{\operatorname*{argmin}_{x\in C}f(x)
=\{x\in C:f(x)=p_*\}.}
\]

Ký hiệu \(\min\) nói về giá trị; \(\operatorname{argmin}\) nói về điểm hoặc tập các điểm. Tập nghiệm có thể rỗng, có một phần tử hoặc có nhiều phần tử.

### Có cận dưới hữu hạn nhưng không có nghiệm

Xét \(f(x)=x\) trên \(C=(0,1)\). Ta có \(p_*=0\), nhưng không có điểm khả thi nào bằng \(0\). Với mọi \(x\in(0,1)\), điểm \(x/2\) vẫn khả thi và có giá trị nhỏ hơn.

Do đó, bài toán có một giá trị cận dưới rõ ràng nhưng không có điểm đạt cực tiểu.

## 3. Cực tiểu toàn cục

Điểm \(x_*\in C\) là **cực tiểu toàn cục** nếu

\[
\boxed{f(x_*)\le f(x)\quad\text{với mọi }x\in C.}
\]

Nếu bất đẳng thức nghiêm ngặt với mọi \(x\ne x_*\), điểm đó là cực tiểu toàn cục nghiêm ngặt. Khi ấy nó là nghiệm toàn cục duy nhất.

Ví dụ, \(f(x)=(x-2)^2+3\) trên \(\mathbb R\) có

\[
f(x)\ge3,
\]

với dấu bằng chỉ khi \(x=2\). Vì vậy \(x_*=2\) là cực tiểu toàn cục nghiêm ngặt, giá trị tối ưu bằng \(3\).

Một chứng minh toàn cục phải so sánh với toàn bộ tập khả thi, có thể thông qua một bất đẳng thức chung. Không cần liệt kê từng điểm riêng nếu cấu trúc hàm đã cung cấp cận dưới đạt được.

## 4. Cực tiểu cục bộ và vai trò của lân cận

Điểm \(x_*\in C\) là **cực tiểu cục bộ** nếu tồn tại \(\delta>0\) sao cho

\[
\boxed{
f(x_*)\le f(x)
\quad\text{với mọi }x\in C
\text{ thỏa }\|x-x_*\|_2<\delta.}
\]

Nếu dấu \(<\) đúng với mọi điểm khả thi khác \(x_*\) trong lân cận đó, ta có cực tiểu cục bộ nghiêm ngặt.

Mọi cực tiểu toàn cục đều là cực tiểu cục bộ. Chiều ngược không đúng vì một vùng khác, xa điểm đang xét, có thể có giá trị thấp hơn.

Một cực tiểu cục bộ nghiêm ngặt vẫn có thể cùng giá trị với một cực tiểu toàn cục khác ở xa. Ví dụ,

\[
f(x)=(x^2-1)^2
\]

có hai nghiệm toàn cục \(x=-1,1\), cùng giá trị \(0\). Mỗi điểm là cực tiểu cục bộ nghiêm ngặt, nhưng không điểm nào là cực tiểu toàn cục nghiêm ngặt vì điểm còn lại có cùng giá trị.

Với hàm hằng trên một khoảng, mọi điểm là cực tiểu cục bộ và toàn cục, nhưng không nghiêm ngặt.

## 5. Ví dụ có cực tiểu cục bộ chưa toàn cục

Xét

\[
f(x)=3x^4-4x^3-12x^2,
\qquad x\in\mathbb R.
\]

Đạo hàm là

\[
f'(x)=12x(x-2)(x+1).
\]

Các điểm dừng là \(-1,0,2\). Xét dấu đạo hàm:

| Khoảng | Dấu \(f'\) | Hành vi |
|---|---|---|
| \(( -\infty,-1)\) | Âm | Giảm |
| \((-1,0)\) | Dương | Tăng |
| \((0,2)\) | Âm | Giảm |
| \((2,+\infty)\) | Dương | Tăng |

Do đó \(-1\) và \(2\) đều là cực tiểu cục bộ nghiêm ngặt, còn \(0\) là cực đại cục bộ.

Giá trị tại các điểm này là

\[
f(-1)=-5,\qquad f(0)=0,\qquad f(2)=-32.
\]

Vì \(f(x)\to+\infty\) khi \(|x|\to\infty\), kết hợp các khoảng tăng giảm cho thấy \(2\) là cực tiểu toàn cục duy nhất. Điểm \(-1\) chỉ tối ưu trong một lân cận; giá trị \(-5\) vẫn lớn hơn \(-32\).

Một thuật toán chỉ tìm cách đi xuống quanh trạng thái hiện tại có thể dừng ở vùng quanh \(-1\), tùy quy tắc cập nhật và điểm bắt đầu. Việc không còn thấy bước giảm nhỏ không tự chứng minh đã đạt giá trị tốt nhất trên cả miền.

## 6. Địa phương phải được hiểu theo tập khả thi

Xét \(f(x)=x\) trên \([0,1]\). Điểm \(0\) là cực tiểu toàn cục dù đạo hàm của công thức bằng \(1\), vì mọi điểm khả thi gần đó đều nằm bên phải và có giá trị lớn hơn.

Nếu đổi miền thành \(\mathbb R\), cùng điểm \(0\) không còn là cực tiểu. Có thể đi sang một số âm để giảm giá trị.

Với tập hữu hạn hoặc các điểm cô lập, khái niệm cục bộ còn có thể rất yếu. Nếu \(C=\{0,1\}\), mỗi điểm có một lân cận đủ nhỏ không chứa điểm khả thi nào khác. Theo định nghĩa tương đối, cả hai đều là cực tiểu cục bộ của bất kỳ hàm nào trên \(C\); chỉ so sánh giá trị mới xác định nghiệm toàn cục.

Vì vậy, một kết luận về cực tiểu cần đi kèm miền và những chuyển động được phép, đặc biệt khi có ràng buộc hoặc biến rời rạc.

## 7. Điểm dừng chưa phải nghiệm tối ưu

Nếu \(x_*\) là cực tiểu địa phương ở điểm trong của miền không ràng buộc và \(f\) khả vi, điều kiện cần là

\[
\boxed{\nabla f(x_*)=0.}
\]

Có thể thấy bằng cách xét hàm một biến \(t\mapsto f(x_*+tv)\) theo mỗi hướng \(v\). Cực tiểu tại \(t=0\) và khả vi buộc đạo hàm theo hướng bằng không; do đó gradient bằng không.

Chiều ngược không đúng:

- \(f(x)=x^2\) có điểm dừng tại \(0\), là cực tiểu.
- \(f(x)=-x^2\) có điểm dừng tại \(0\), là cực đại.
- \(f(x)=x^3\) có điểm dừng tại \(0\), không là cực tiểu hay cực đại.
- \(f(x,y)=x^2-y^2\) có điểm dừng tại gốc, là điểm yên ngựa.

Hessian có thể giúp phân loại địa phương dưới các giả thiết cấp hai. Nhưng ngay cả đã chứng minh cực tiểu địa phương, vẫn cần cấu trúc hoặc một lập luận bổ sung để có kết luận toàn cục.

Ở biên miền, điều kiện gradient bằng không không áp dụng trực tiếp. Với một hướng \(d\) mà \(x_*+td\) khả thi cho mọi \(t>0\) đủ nhỏ, một điều kiện cần là \(\nabla f(x_*)^Td\ge0\), khi các đạo hàm phù hợp tồn tại. Không được đòi các hướng không khả thi cũng phải thỏa điều kiện cực tiểu của bài toán.

## 8. Các cách bài toán không có nghiệm

| Tình huống | Ví dụ | Nguyên nhân |
|---|---|---|
| Không có điểm khả thi | Ràng buộc đồng thời \(x\ge1\), \(x\le0\) | \(C=\varnothing\) |
| Không bị chặn dưới | \(f(x)=x\), \(C=\mathbb R\) | Giá trị có thể giảm vô hạn |
| Cận dưới hữu hạn nhưng không đạt ở biên | \(f(x)=x\), \(C=(0,1)\) | Điểm giới hạn tốt nhất không thuộc miền |
| Cận dưới hữu hạn nhưng chỉ tiến gần khi đi ra xa | \(f(x)=e^x\), \(C=\mathbb R\) | \(e^x\to0\) khi \(x\to-\infty\), nhưng luôn dương |

Cần phân biệt “không có nghiệm tối ưu” với “chưa tìm được nghiệm”. Một chứng minh không tồn tại là kết luận về mô hình; một lần chạy thuật toán chưa thành công là thông tin về quá trình tìm kiếm.

Bị chặn dưới chỉ bảo đảm cận dưới đúng hữu hạn, chưa bảo đảm cận đó được đạt. Tính liên tục một mình trên miền không compact cũng chưa bảo đảm tồn tại, như ví dụ hàm mũ.

## 9. Dãy tối tiểu hóa và điểm giới hạn

Nếu \(p_*\) hữu hạn, một dãy khả thi \((x_k)\) thỏa

\[
f(x_k)\to p_*
\]

được gọi là một **dãy tối tiểu hóa**.

Dãy này có thể tồn tại ngay cả khi không có nghiệm tối ưu. Với \(f(x)=x\) trên \((0,1)\), chọn \(x_k=1/(k+1)\). Giá trị tiến về \(0\), nhưng điểm giới hạn không khả thi.

Nếu một dãy con \(x_{k_j}\) hội tụ đến \(x_*\in C\), và \(f\) liên tục tại \(x_*\), thì

\[
f(x_*)=\lim_jf(x_{k_j})=p_*.
\]

Khi đó \(x_*\) là nghiệm. Đây là cấu trúc cốt lõi của nhiều chứng minh tồn tại: ngăn dãy đi ra vô hạn, giữ giới hạn trong miền và cho phép chuyển giới hạn qua hàm mục tiêu.

Ngược lại, việc giá trị mục tiêu hội tụ chưa bảo đảm bản thân dãy điểm hội tụ. Với \(f(x)=(x^2-1)^2\), dãy \(x_k=(-1)^k\) luôn đạt giá trị tối ưu \(0\), nhưng luân phiên giữa hai nghiệm.

## 10. Bảo đảm tồn tại trên tập compact

Định lý Weierstrass trong không gian hữu hạn chiều phát biểu:

> Nếu \(C\) không rỗng, compact và \(f\) liên tục trên \(C\), thì \(f\) đạt giá trị nhỏ nhất trên \(C\).

Trong \(\mathbb R^n\), compact tương đương với đóng và bị chặn. Vì vậy, một bộ điều kiện đủ thường dùng là

\[
\boxed{C\ne\varnothing,\quad C\text{ đóng và bị chặn},
\quad f\text{ liên tục trên }C.}
\]

Khi ấy \(\operatorname{argmin}_C f\ne\varnothing\).

Vai trò của từng phần:

- Không rỗng: có ít nhất một lựa chọn được phép.
- Bị chặn: dãy tối tiểu hóa có thể được giữ trong một vùng hữu hạn.
- Đóng: giới hạn của dãy khả thi vẫn khả thi.
- Liên tục: giá trị tại giới hạn khớp giới hạn các giá trị.

Một ví dụ là tối ưu một hàm liên tục trên quả cầu đóng \(\{x:\|x\|_2\le R\}\), với \(R\ge0\). Một ví dụ khác là tập được xác định bởi hộp giới hạn hữu hạn cùng các ràng buộc liên tục dạng \(g_i(x)\le0\), \(h_j(x)=0\), miễn tập đó không rỗng.

Các điều kiện đủ này không bảo đảm tính duy nhất và chưa cho một thuật toán hiệu quả để tìm nghiệm.

## 11. Thiếu giả thiết có thể gây thất bại

### Miền không đóng

Hàm \(f(x)=x^2\) trên \((0,1)\) liên tục và bị chặn dưới, nhưng cận dưới \(0\) không được đạt.

### Miền đóng nhưng không bị chặn

Hàm \(f(x)=e^x\) trên \(\mathbb R\) liên tục, miền đóng, nhưng không đạt cận dưới \(0\).

### Hàm không liên tục trên tập compact

Trên \([0,1]\), đặt

\[
f(x)=
\begin{cases}
1,&x=0,\\
x,&0<x\le1.
\end{cases}
\]

Mọi giá trị đều dương, nhưng có thể nhỏ tùy ý khi \(x\to0^+\). Cận dưới đúng bằng \(0\) không được đạt. Miền compact không bù được bước nhảy của hàm ở điểm giới hạn.

Các phản ví dụ cho thấy vì sao cần giả thiết để dùng định lý, không nói rằng thiếu một giả thiết thì mọi bài toán đều không có nghiệm. Chẳng hạn \(x^2\) vẫn đạt nhỏ nhất trên miền mở \((-1,1)\), vì điểm tối ưu \(0\) nằm trong miền.

## 12. Miền không bị chặn: điều kiện coercive

Một hàm được gọi là **coercive trên \(C\)** nếu

\[
f(x)\to+\infty
\quad\text{khi }\|x\|_2\to\infty,\ x\in C.
\]

Nó khiến những điểm đủ xa có giá trị mục tiêu lớn, nên một dãy muốn làm nhỏ hàm không cần đi ra vô hạn.

Nếu \(C\subseteq\mathbb R^n\) không rỗng, đóng, \(f\) liên tục trên \(C\) và coercive trên \(C\), thì \(f\) đạt cực tiểu toàn cục.

### Vì sao điều kiện này đủ?

Chọn \(x_0\in C\) và xét tập mức dưới

\[
K=\{x\in C:f(x)\le f(x_0)\}.
\]

Tập này không rỗng. Nó đóng nhờ tính đóng của \(C\) và liên tục của \(f\); nó bị chặn nhờ coercive. Do đó \(K\) compact, nên \(f\) đạt nhỏ nhất tại một điểm \(x_*\in K\).

Ngoài \(K\), giá trị hàm lớn hơn \(f(x_0)\), trong khi \(f(x_*)\le f(x_0)\). Vì vậy \(x_*\) cũng là cực tiểu trên toàn \(C\).

Ví dụ, \(f(x)=\|x\|_2^2+b^Tx+c\) trên \(\mathbb R^n\) coercive vì phần bậc hai tăng nhanh hơn phần tuyến tính khi chuẩn đầu vào tăng.

Coercive là điều kiện đủ, không phải cần. Hàm \(\sin^2x\) trên \(\mathbb R\) không coercive nhưng vẫn đạt giá trị nhỏ nhất \(0\) tại mọi \(x=k\pi\).

## 13. Tính lồi nối cực tiểu cục bộ với toàn cục

Giả sử \(C\) là tập lồi và \(f\) lồi trên \(C\), nghĩa là

\[
f((1-t)x+ty)\le(1-t)f(x)+tf(y)
\]

với mọi \(x,y\in C\), \(0\le t\le1\).

Khi đó,

\[
\boxed{\text{Mọi cực tiểu cục bộ của }f\text{ trên }C
\text{ đều là cực tiểu toàn cục}.}
\]

### Chứng minh

Giả sử \(x_*\) là cực tiểu cục bộ nhưng tồn tại \(y\in C\) có \(f(y)<f(x_*)\). Với \(t>0\) đủ nhỏ,

\[
x_t=(1-t)x_*+ty
\]

vừa khả thi nhờ tính lồi của \(C\), vừa nằm tùy gần \(x_*\). Tính lồi của hàm cho

\[
f(x_t)\le(1-t)f(x_*)+tf(y)<f(x_*),
\]

mâu thuẫn với cực tiểu cục bộ.

Kết quả không cần đạo hàm. Nhưng nó cũng không tự khẳng định một cực tiểu tồn tại. Hàm \(e^x\) trên \(\mathbb R\) lồi nghiêm ngặt mà vẫn không đạt cận dưới.

Tính lồi của miền là một phần của định lý. Với tập không lồi như \(\{0,1\}\), ngay cả hàm tuyến tính cũng có thể có điểm cực tiểu cục bộ chưa toàn cục theo định nghĩa tương đối.

## 14. Tính duy nhất là một câu hỏi riêng

Nếu \(f\) lồi nghiêm ngặt trên tập lồi \(C\), tức bất đẳng thức lồi là nghiêm ngặt khi \(x\ne y\) và \(0<t<1\), thì có nhiều nhất một nghiệm tối ưu.

Nếu có hai nghiệm khác nhau \(x_1,x_2\) cùng giá trị \(p_*\), tính lồi nghiêm ngặt cho

\[
f\left(\frac{x_1+x_2}2\right)<p_*,
\]

mâu thuẫn. Do đó,

\[
\boxed{\text{Lồi nghiêm ngặt bảo đảm nhiều nhất một nghiệm,
không bảo đảm tự có nghiệm}.}
\]

Muốn kết luận tồn tại duy nhất, cần kết hợp một bảo đảm tồn tại với một bảo đảm duy nhất. Chẳng hạn, liên tục trên tập compact không rỗng cộng tính lồi nghiêm ngặt trên miền lồi cho kết luận đó.

Một hàm lồi mạnh trên miền mở vẫn có thể không đạt cận dưới nếu điểm tối ưu bị loại khỏi miền: \(x^2\) trên \((0,1)\) là ví dụ. Miền và tính đóng không biến mất chỉ vì hàm có hình dạng tốt.

## 15. Chứng nhận toàn cục bằng bất đẳng thức hoặc độ dốc

Một cách chứng minh mạnh là tìm cận dưới \(L\) sao cho

\[
f(x)\ge L\quad\text{với mọi }x\in C,
\]

rồi tìm điểm khả thi \(x_*\) đạt \(f(x_*)=L\).

Ví dụ,

\[
f(x,y)=(x+y-1)^2+(x-y)^2+5
\]

luôn không nhỏ hơn \(5\). Dấu bằng xảy ra khi \(x+y=1\), \(x-y=0\), tức \((x,y)=(1/2,1/2)\). Đây là nghiệm toàn cục duy nhất.

Với hàm lồi khả vi trên một tập lồi, có bất đẳng thức bậc nhất

\[
f(y)\ge f(x)+\nabla f(x)^T(y-x).
\]

Vì vậy, một điểm khả thi \(x_*\) là nghiệm toàn cục nếu

\[
\boxed{\nabla f(x_*)^T(x-x_*)\ge0
\quad\text{với mọi }x\in C.}
\]

Trong bối cảnh lồi khả vi thích hợp, điều kiện này cũng là cần. Với bài toán không ràng buộc trên \(\mathbb R^n\), nó trở thành \(\nabla f(x_*)=0\).

Ví dụ \(f(x)=x\) trên \([0,1]\) tại \(x_*=0\) có \(f'(0)(x-0)=x\ge0\) với mọi điểm khả thi. Điều kiện chứng nhận tối ưu phù hợp với biên, dù gradient không bằng không.

## 16. Ví dụ mô hình bình phương tối thiểu có điều chuẩn

Xét

\[
f(x)=\frac12\|Ax-b\|_2^2
+\frac\lambda2\|x\|_2^2,
\qquad x\in\mathbb R^n,\quad\lambda>0.
\]

Hàm liên tục và

\[
f(x)\ge\frac\lambda2\|x\|_2^2\to+\infty
\]

khi \(\|x\|_2\to\infty\), nên coercive. Do miền \(\mathbb R^n\) đóng, không rỗng, nghiệm tồn tại.

Hessian là

\[
A^TA+\lambda I,
\]

xác định dương vì

\[
v^T(A^TA+\lambda I)v
=\|Av\|_2^2+\lambda\|v\|_2^2>0
\]

với \(v\ne0\). Hàm lồi nghiêm ngặt, nên nghiệm duy nhất.

Ta đã trả lời riêng hai câu hỏi: tăng trưởng ở vô hạn cho sự tồn tại; độ cong dương cho tính duy nhất.

Khi không có điều chuẩn, nghiệm vẫn có thể tồn tại nhưng không duy nhất. Ví dụ \(f(x_1,x_2)=\tfrac12(x_1-1)^2\) có tập nghiệm \(\{(1,t):t\in\mathbb R\}\). Hàm không coercive vì đi xa theo \(x_2\) không làm giá trị tăng.

Thêm điều chuẩn thay đổi hàm mục tiêu, không chỉ là một chứng minh cho bài toán cũ. Khi mô hình thay đổi, điểm tối ưu nói chung cũng thay đổi.

## 17. Tồn tại nghiệm và tìm nghiệm hiệu quả là hai vấn đề khác nhau

Nếu tập \(C\) hữu hạn, không rỗng và mọi giá trị hàm là số thực, nghiệm nhỏ nhất luôn tồn tại bằng cách so sánh hữu hạn giá trị. Nhưng nếu \(|C|=2^n\), liệt kê toàn bộ cấu hình có thể đòi số lần đánh giá tăng theo hàm mũ.

Tương tự, định lý Weierstrass cho sự tồn tại trên miền compact nhưng không tự cung cấp một cách tìm nghiệm với chi phí nhỏ. Một bài toán có nghiệm duy nhất vẫn có thể khó giải bằng phương pháp hoặc dữ liệu đang dùng.

Khi thuật toán trả về \(\widehat x\), cần phân biệt:

- Tính khả thi của \(\widehat x\).
- Chất lượng giá trị \(f(\widehat x)\).
- Khoảng cách đến tập nghiệm, nếu tập nghiệm tồn tại.
- Chứng nhận cục bộ hoặc toàn cục mà ta thực sự có.

Một gradient rất nhỏ chưa tự cho sai số vị trí nhỏ nếu thiếu thông tin về độ cong. Chẳng hạn, \(f(x)=10^{-12}x^2\) có nghiệm duy nhất \(0\), nhưng tại \(x=100\), đạo hàm chỉ bằng \(2\cdot10^{-10}\) dù khoảng cách đến nghiệm là \(100\).

Nếu có một cận dưới toàn cục \(L\le p_*\) và một điểm khả thi cho giá trị \(U=f(\widehat x)\), thì

\[
0\le f(\widehat x)-p_*\le U-L.
\]

Khoảng cách \(U-L\) là một chứng nhận sai số giá trị. Nó có ý nghĩa khác với độ lớn gradient hoặc độ thay đổi giữa hai bước lặp.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Có cận dưới là có nghiệm | Cận dưới có thể không được đạt |
| \(\min\) và \(\operatorname{argmin}\) là cùng đối tượng | Một bên là giá trị, một bên là tập điểm đạt giá trị |
| Cực tiểu cục bộ luôn toàn cục | Cần thêm cấu trúc, chẳng hạn tính lồi trên miền lồi |
| Cục bộ nghiêm ngặt nghĩa là nghiệm toàn cục duy nhất | Có thể có cực tiểu khác ở xa cùng hoặc thấp hơn giá trị |
| Gradient bằng không chứng minh tối ưu | Có thể là cực đại, điểm yên ngựa hoặc một điểm dừng khác |
| Cực tiểu luôn có gradient bằng không | Điều kiện cần này dành cho điểm trong khả vi của bài toán không ràng buộc |
| Liên tục tự bảo đảm tồn tại trên mọi miền | Cần điều kiện về miền hoặc mức tăng của hàm |
| Tập compact tự đủ cho mọi hàm | Thiếu tính liên tục thích hợp, cận dưới có thể không được đạt |
| Lồi nghiêm ngặt bảo đảm tồn tại duy nhất | Nó cho nhiều nhất một nghiệm; tồn tại là câu hỏi riêng |
| Giá trị thuật toán hội tụ thì điểm cũng hội tụ | Dãy có thể luân phiên giữa nhiều nghiệm |
| Định lý tồn tại chứng minh bài toán dễ giải | Nó không tự đưa ra chi phí tìm kiếm |
| Một lần chạy không tìm thấy nghiệm chứng minh vô nghiệm | Cần phân tích mô hình hoặc chứng nhận thích hợp |

## 19. Bài tập tự kiểm tra

### Bài 1: Min và inf

Với \(f(x)=x^2\) trên \((0,2]\), tìm cận dưới đúng và tập nghiệm tối ưu.

**Lời giải:** Cận dưới đúng bằng \(0\), nhưng \(0\) không thuộc miền và mọi giá trị đều dương. Vì vậy \(\operatorname{argmin}\) rỗng; không có giá trị nhỏ nhất được đạt.

### Bài 2: Cực tiểu nghiêm ngặt và nhiều nghiệm

Hàm \((x^2-4)^2\) trên \(\mathbb R\) có những nghiệm toàn cục nào? Mỗi nghiệm có là cực tiểu cục bộ nghiêm ngặt không?

**Lời giải:** Giá trị nhỏ nhất là \(0\), đạt tại \(x=\pm2\). Mỗi điểm là cực tiểu cục bộ nghiêm ngặt vì có thể chọn lân cận không chứa nghiệm còn lại. Không điểm nào là cực tiểu toàn cục nghiêm ngặt.

### Bài 3: Dùng Weierstrass

Một hàm liên tục được tối ưu trên tập không rỗng \(C=\{(x,y):x^2+y^2\le4\}\). Có bảo đảm nghiệm tồn tại không? Có bảo đảm duy nhất không?

**Lời giải:** Có bảo đảm tồn tại vì \(C\) đóng, bị chặn và không rỗng. Chưa bảo đảm duy nhất; chẳng hạn hàm hằng có mọi điểm đều tối ưu.

### Bài 4: Lồi nghiêm ngặt chưa đủ tồn tại

Vì sao \(e^x\) trên \(\mathbb R\) không mâu thuẫn với kết quả về tính duy nhất của hàm lồi nghiêm ngặt?

**Lời giải:** Hàm có cận dưới \(0\) nhưng không đạt. Kết quả lồi nghiêm ngặt nói có nhiều nhất một nghiệm nếu nghiệm tồn tại, không khẳng định phải có một nghiệm.

### Bài 5: Coercive và không gian nhiều chiều

Xét \(f(x,y)=x^2+y^2+x\) trên \(\mathbb R^2\). Hãy chứng minh tồn tại nghiệm và tìm nó.

**Lời giải:**

\[
f(x,y)=(x+1/2)^2+y^2-1/4.
\]

Hàm liên tục, coercive, nên đạt nhỏ nhất. Đẳng thức cho nghiệm duy nhất \((-1/2,0)\), giá trị \(-1/4\).

### Bài 6: Giá trị hội tụ nhưng điểm không hội tụ

Cho \(f(x)=(x^2-1)^2\), \(x_k=(-1)^k\). Dãy có tối tiểu hóa hàm không? Có hội tụ đến một nghiệm không?

**Lời giải:** Mọi giá trị đều bằng tối ưu \(0\), nên là dãy tối tiểu hóa. Dãy điểm không hội tụ vì luân phiên giữa \(-1,1\); nó có hai dãy con hội tụ đến hai nghiệm khác nhau.

### Bài 7: Chứng nhận sai số giá trị

Một điểm khả thi cho giá trị \(U=12.03\). Đã chứng minh mọi điểm khả thi có giá trị không nhỏ hơn \(L=12\). Có thể chặn sai số giá trị tối ưu thế nào?

**Lời giải:** \(0\le f(\widehat x)-p_*\le0.03\). Chưa thể từ đó suy một chặn khoảng cách đến nghiệm nếu không có thêm quan hệ giữa giá trị và vị trí.

### Bài 8: Miền không lồi

Trên \(C=\{0,1\}\), với \(f(x)=x\), điểm \(1\) có là cực tiểu cục bộ theo định nghĩa tương đối không? Có là cực tiểu toàn cục không?

**Lời giải:** Có thể chọn lân cận bán kính nhỏ hơn \(1\) chỉ chứa điểm khả thi \(1\), nên nó là cực tiểu cục bộ. Nó không toàn cục vì \(f(0)=0<f(1)=1\). Điều kiện miền lồi của định lý cục bộ suy toàn cục không được thỏa mãn.

## 20. Những điểm cần ghi nhớ

Cực tiểu cục bộ chỉ so sánh trong một lân cận khả thi; cực tiểu toàn cục so sánh trên toàn tập khả thi. Giá trị cận dưới có thể tồn tại mà không có điểm nào đạt nó, nên phải tách giá trị tối ưu khỏi tập nghiệm.

Liên tục trên một tập compact không rỗng là bảo đảm tồn tại cơ bản. Trên miền đóng không bị chặn, tính coercive giúp giữ các điểm có mục tiêu nhỏ trong một vùng compact. Tính lồi nối cực tiểu cục bộ với toàn cục, còn lồi nghiêm ngặt hỗ trợ tính duy nhất mà không tự thay thế điều kiện tồn tại.

Khi đánh giá kết quả tính toán, cần nêu đúng chứng nhận đang có: khả thi, điểm dừng, cực tiểu địa phương, nghiệm toàn cục hay một chặn sai số giá trị. Những kết luận này có ý nghĩa khác nhau và cần bằng chứng tương ứng.