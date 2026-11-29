# Gradient và hướng tăng nhanh nhất

Một hàm nhiều biến có thể tăng theo một hướng, giảm theo hướng khác và gần như không đổi theo một hướng thứ ba. Gradient gói các tốc độ thay đổi theo tọa độ thành một vectơ, từ đó mô tả mọi thay đổi bậc nhất của một hàm khả vi.

Trong hình học Euclid, gradient khác không chỉ hướng có tốc độ tăng tức thời lớn nhất trên mỗi đơn vị độ dài đầu vào; âm gradient chỉ hướng giảm nhanh nhất theo cùng tiêu chí. Kết luận này có giả thiết và phạm vi cụ thể: hàm phải khả vi, các hướng được so ở cùng độ dài, và nó nói về hành vi cục bộ bậc nhất chứ không tự bảo đảm một bước lớn sẽ cải thiện mục tiêu.

## 1. Gradient là một vectơ các đạo hàm riêng

Cho \(f:U\subseteq\mathbb R^n\to\mathbb R\), với \(U\) mở. Tại điểm \(a\), nếu các đạo hàm riêng tồn tại, gradient theo tọa độ Euclid được viết:

\[
\boxed{
\nabla f(a)=
\begin{pmatrix}
\dfrac{\partial f}{\partial x_1}(a)\\
\vdots\\
\dfrac{\partial f}{\partial x_n}(a)
\end{pmatrix}.
}
\]

Đạo hàm riêng thứ \(i\) xét khi chỉ tọa độ \(x_i\) thay đổi, các tọa độ khác giữ nguyên. Vectơ gradient có cùng số thành phần với đầu vào, còn giá trị hàm vẫn là một số.

Ví dụ:

\[
f(x,y)=x^2+2y^2
\]

có:

\[
\nabla f(x,y)=\begin{pmatrix}2x\\4y\end{pmatrix}.
\]

Tại \(a=(1,-1)\):

\[
f(a)=3,\qquad
\nabla f(a)=(2,-4)^{\mathsf T}.
\]

Giá trị 3 và vectơ \((2,-4)\) mang hai loại thông tin khác nhau: mức hiện tại và thay đổi cục bộ theo đầu vào.

## 2. Khả vi toàn phần là giả thiết nối các hướng

Tồn tại các đạo hàm riêng chưa đủ bảo đảm hành vi theo những hướng khác được mô tả bằng gradient. Điều kiện then chốt là khả vi tại \(a\):

\[
\boxed{
f(a+h)=f(a)+\nabla f(a)^{\mathsf T}h+r(h),
\qquad
\frac{r(h)}{\|h\|_2}\to0
\quad(h\to0).
}
\]

Hàm được xấp xỉ bởi một ánh xạ tuyến tính theo toàn bộ vectơ thay đổi \(h\), với sai số nhỏ hơn bậc một theo mọi cách tiến đủ gần.

Một điều kiện đủ thuận tiện là các đạo hàm riêng tồn tại và liên tục trong một lân cận của \(a\), thường gọi là hàm thuộc lớp \(C^1\) ở đó. Điều kiện này mạnh hơn mức tối thiểu cần thiết nhưng dễ kiểm tra với các công thức trơn thông thường.

Với \(f(x,y)=x^2+2y^2\), khai triển chính xác cho:

\[
f(a+h)-f(a)
=\nabla f(a)^{\mathsf T}h+h_1^2+2h_2^2.
\]

Phần dư không vượt \(2\|h\|_2^2\), nên chia cho \(\|h\|_2\) sẽ tiến về 0. Đây là kiểm tra trực tiếp tính khả vi và vai trò của gradient.

## 3. Đạo hàm theo hướng

Với vectơ đơn vị \(u\), đạo hàm theo hướng tại \(a\) là:

\[
D_uf(a)=\lim_{t\to0}\frac{f(a+tu)-f(a)}t,
\]

nếu giới hạn hữu hạn tồn tại. Khi \(f\) khả vi tại \(a\), thay \(h=tu\) vào xấp xỉ tuyến tính cho:

\[
\boxed{D_uf(a)=\nabla f(a)^{\mathsf T}u.}
\]

Nếu dùng một vectơ \(v\) không có độ dài 1, giới hạn tương tự vẫn là \(\nabla f(a)^{\mathsf T}v\), nhưng đo tốc độ theo tham số của đường \(a+tv\). Khi \(t\) tăng một đơn vị, đầu vào đi được \(\|v\|_2\) đơn vị độ dài.

Để so sánh “hướng nào tăng nhanh nhất trên mỗi đơn vị di chuyển”, cần chuẩn hóa hướng hoặc áp đặt một ngân sách độ dài chung. Nếu cho phép nhân hướng với một số lớn tùy ý, tốc độ theo tham số cũng tăng tùy ý và câu hỏi cực đại không còn đúng nghĩa ban đầu.

## 4. Chứng minh hướng tăng nhanh nhất

Đặt \(g=\nabla f(a)\ne0\). Với mọi \(u\) có \(\|u\|_2=1\), Cauchy–Schwarz cho:

\[
g^{\mathsf T}u\le|g^{\mathsf T}u|
\le\|g\|_2\|u\|_2=\|g\|_2.
\]

Cận đạt được tại:

\[
\boxed{u_{\max}=\frac{g}{\|g\|_2}.}
\]

Khi đó:

\[
\boxed{\max_{\|u\|_2=1}D_uf(a)=\|\nabla f(a)\|_2.}
\]

Chiều giảm nhanh nhất là:

\[
\boxed{u_{\min}=-\frac{g}{\|g\|_2},
\qquad
\min_{\|u\|_2=1}D_uf(a)=-\|g\|_2.}
\]

Khi \(g\ne0\), dấu bằng phía tăng yêu cầu \(u\) cùng hướng \(g\), và điều kiện đơn vị xác định hướng chuẩn hóa duy nhất. Phía giảm tương tự với hướng đối.

Vì vậy gradient chứa cả hướng tăng và mức tăng bậc nhất tối đa. Kết luận dùng chuẩn Euclid của đầu vào; nếu đổi cách đo ngân sách thay đổi, bài toán tối ưu hướng có thể cho đáp án khác.

## 5. Ví dụ tính hướng và tốc độ

Với \(f(x,y)=x^2+2y^2\), \(a=(1,-1)\), ta có:

\[
g=(2,-4)^{\mathsf T},
\qquad\|g\|_2=\sqrt{20}=2\sqrt5.
\]

Hướng tăng nhanh nhất là:

\[
u_{\max}=\frac{(1,-2)^{\mathsf T}}{\sqrt5},
\]

và tốc độ tăng theo hướng đó là \(2\sqrt5\). Hướng giảm nhanh nhất là \((-1,2)^{\mathsf T}/\sqrt5\), với tốc độ \(-2\sqrt5\).

So sánh vài hướng đơn vị:

| Hướng \(u\) | \(D_uf(a)=g^{\mathsf T}u\) |
|---|---:|
| \((1,0)\) | 2 |
| \((0,1)\) | -4 |
| \((1,1)/\sqrt2\) | \(-\sqrt2\) |
| \((1,-2)/\sqrt5\) | \(2\sqrt5\) |
| \((2,1)/\sqrt5\) | 0 |

Một thành phần đạo hàm riêng có độ lớn lớn nhất chưa chắc cho hướng tối ưu trong Euclid: có thể kết hợp những thay đổi tọa độ để tạo tốc độ lớn hơn mọi thay đổi dọc một trục.

Dấu tốc độ cũng phụ thuộc chiều đi. Đảo \(u\) thành \(-u\) đảo dấu đạo hàm theo hướng khi hàm khả vi.

## 6. Góc giữa hướng và gradient

Nếu \(g\ne0\), \(u\) đơn vị và \(\theta\) là góc giữa chúng:

\[
D_uf(a)=g^{\mathsf T}u=\|g\|_2\cos\theta.
\]

Do đó:

- Góc nhọn với gradient cho tốc độ tăng dương.
- Góc tù cho tốc độ giảm âm.
- Hướng vuông góc cho thay đổi bậc nhất bằng 0.

Đạo hàm theo hướng bằng 0 không nói hàm giữ nguyên trên cả đường đó. Với \(f(x,y)=x^2+2y^2\) tại \((1,-1)\), hướng \(u=(2,1)/\sqrt5\) trực giao gradient. Khai triển cho:

\[
f(a+tu)-f(a)
=t^2(u_1^2+2u_2^2)=\frac65t^2.
\]

Hàm vẫn tăng khi \(t\ne0\), nhưng tăng ở bậc hai nên đạo hàm tại \(t=0\) bằng 0. “Không đổi ở bậc nhất” khác với “không đổi chính xác”.

## 7. Gradient vuông góc với tập mức trơn

Giả sử một đường khả vi \(\gamma(t)\) nằm trong tập mức \(f(x)=c\), và \(\gamma(t_0)=a\). Theo quy tắc dây chuyền:

\[
0=\left.\frac d{dt}f(\gamma(t))\right|_{t=t_0}
=\nabla f(a)^{\mathsf T}\gamma'(t_0).
\]

Vậy gradient trực giao mọi vectơ tiếp tuyến của những đường như vậy. Khi \(\nabla f(a)\ne0\), nó cho một hướng pháp tuyến của tập mức trơn quanh \(a\).

Với ellipse \(x^2+2y^2=3\), tại \((1,-1)\), gradient \((2,-4)\) là pháp tuyến. Phương trình đường tiếp tuyến là:

\[
2(x-1)-4(y+1)=0.
\]

Ở điểm có gradient bằng 0, lập luận trực giao không cung cấp một pháp tuyến khác không. Tập mức còn có thể suy biến hoặc có giao cắt; không nên từ vectơ 0 suy ra một hướng pháp tuyến duy nhất.

## 8. Gradient bằng 0 nói lên điều gì?

Nếu \(f\) khả vi và \(\nabla f(a)=0\), thì:

\[
D_uf(a)=0
\]

với mọi hướng \(u\). Không có một hướng đơn vị duy nhất tăng nhanh nhất ở bậc nhất: mọi hướng cùng có tốc độ 0.

Nhưng điểm đó có thể có các bản chất khác nhau:

| Hàm tại gốc | Gradient tại gốc | Hành vi |
|---|---|---|
| \(x^2+y^2\) | 0 | Cực tiểu nghiêm ngặt |
| \(-x^2-y^2\) | 0 | Cực đại nghiêm ngặt |
| \(x^2-y^2\) | 0 | Điểm yên ngựa |
| \(x^3+y^3\) | 0 | Có hướng tăng và giảm ở bậc cao hơn |

Điều kiện gradient bằng 0 là điều kiện cần cho cực trị ở điểm trong của một miền mở khi hàm khả vi. Nó không phải điều kiện đủ. Muốn phân loại, cần thêm thông tin như khai triển bậc cao hoặc tính lồi.

Tại biên của miền ràng buộc, một nghiệm tối ưu còn có thể có gradient khác 0, vì hướng giúp giảm mục tiêu có thể nằm ngoài miền khả thi.

## 9. Vì sao chỉ có đạo hàm riêng chưa đủ?

Xét:

\[
f(x,y)=\begin{cases}
\dfrac{xy}{x^2+y^2},&(x,y)\ne(0,0),\\
0,&(x,y)=(0,0).
\end{cases}
\]

Trên hai trục, hàm bằng 0, nên hai đạo hàm riêng tại gốc đều bằng 0. Nếu chỉ lập vectơ đạo hàm riêng, ta được \((0,0)\).

Nhưng trên đường \(y=x\), \(x\ne0\), hàm bằng \(1/2\), không tiến tới \(f(0,0)=0\). Hàm không liên tục tại gốc, do đó không khả vi tại đó.

Với hướng \(u=(1,1)/\sqrt2\), thương sai phân theo hướng là \((1/2)/t\), không có giới hạn hữu hạn khi \(t\to0\). Công thức \(D_uf=\nabla f^{\mathsf T}u\) không áp dụng chỉ từ sự tồn tại của các đạo hàm riêng.

Một bảng đạo hàm riêng có thể được viết tại nhiều điểm bất thường, nhưng để dùng nó làm ánh xạ tuyến tính mô tả mọi thay đổi cục bộ cần giả thiết khả vi hoặc một điều kiện đủ thích hợp.

## 10. Hướng giảm và bước giảm hữu hạn

Một hướng \(d\) được gọi là hướng giảm tại \(a\) nếu:

\[
\nabla f(a)^{\mathsf T}d<0,
\]

với \(f\) khả vi và các bước đủ nhỏ theo hướng đó nằm trong miền. Từ xấp xỉ tuyến tính:

\[
f(a+td)-f(a)
=t\nabla f(a)^{\mathsf T}d+o(t)
\qquad(t\to0^+),
\]

nên mọi \(t>0\) đủ nhỏ làm hàm giảm.

Với \(g\ne0\), \(d=-g\) thỏa \(g^{\mathsf T}d=-\|g\|_2^2<0\). Đây là cơ sở của bước hạ gradient:

\[
x_{k+1}=x_k-\eta_k\nabla f(x_k),\qquad\eta_k>0.
\]

Tuy nhiên một bước lớn có thể đi qua vùng thấp rồi tăng trở lại. Với \(f(x)=x^2\), bước từ \(x\ne0\) có dạng:

\[
x_{\mathrm{new}}=(1-2\eta)x.
\]

Hàm giảm khi và chỉ khi \(|1-2\eta|<1\), tức \(0<\eta<1\). Nếu \(\eta=1\), giá trị không đổi; nếu \(\eta>1\), giá trị tăng.

Hướng giảm nhanh nhất ở một điểm không phải lời hứa rằng mọi độ dài bước theo nó đều tốt. Hướng và độ dài bước là hai quyết định cần phân tích riêng.

## 11. Một cận cho bước hữu hạn khi gradient Lipschitz

Giả sử \(f\) khả vi liên tục và gradient thỏa:

\[
\|\nabla f(x)-\nabla f(y)\|_2\le L\|x-y\|_2,
\qquad L>0,
\]

trên vùng chứa toàn bộ đoạn từ \(a\) đến \(a+h\). Khi đó:

\[
\boxed{
f(a+h)\le f(a)+\nabla f(a)^{\mathsf T}h
+\frac L2\|h\|_2^2.
}
\]

Có thể chứng minh bằng cách tích phân đạo hàm của \(t\mapsto f(a+th)\):

\[
f(a+h)-f(a)-\nabla f(a)^{\mathsf T}h
=\int_0^1(\nabla f(a+th)-\nabla f(a))^{\mathsf T}h\,dt.
\]

Cauchy–Schwarz và điều kiện Lipschitz chặn trị tuyệt đối của biểu thức dưới dấu tích phân bởi \(Lt\|h\|_2^2\), rồi tích phân cho \(L\|h\|_2^2/2\).

Với \(h=-\eta g\), \(g=\nabla f(a)\):

\[
f(a-\eta g)
\le f(a)-\eta\left(1-\frac{L\eta}{2}\right)\|g\|_2^2.
\]

Nếu \(g\ne0\), \(0<\eta<2/L\) và đoạn bước nằm trong vùng giả thiết, vế phải nhỏ hơn \(f(a)\). Đây là một bảo đảm định lượng về bước giảm, mạnh hơn phát biểu “đủ nhỏ” của tính khả vi đơn thuần.

Cận Lipschitz phải đúng trên đoạn thực sự đi qua. Một cận cục bộ ở một vùng không được tự dùng cho một bước nhảy ra ngoài vùng đó.

## 12. Hướng chuẩn hóa khác vectơ gradient thô

Hướng đơn vị tăng nhanh nhất là \(g/\|g\|_2\), còn \(g\) có độ dài \(\|g\|_2\). Hai vectơ cùng hướng nhưng tạo bước hữu hạn khác nhau nếu dùng cùng một hệ số.

Với ngân sách di chuyển \(\|h\|_2\le\rho\), bài toán tuyến tính hóa là:

\[
\max_{\|h\|_2\le\rho}g^{\mathsf T}h.
\]

Nếu \(g\ne0\), nghiệm là:

\[
h_{\max}=\rho\frac g{\|g\|_2},
\qquad\text{giá trị tối ưu }\rho\|g\|_2.
\]

Trong bước \(-\eta g\), độ dài di chuyển là \(\eta\|g\|_2\). Khi gradient lớn hơn, cùng \(\eta\) tạo bước dài hơn. Trong bước \(-\rho g/\|g\|_2\), độ dài luôn bằng \(\rho\), nhưng hướng không được xác định theo công thức này tại gradient 0.

Hai lựa chọn là những quy tắc cập nhật khác nhau. Khi mô tả thuật toán, cần nêu rõ đang kiểm soát hệ số học hay trực tiếp độ dài bước, thay vì dùng từ “bước” cho cả hai mà không phân biệt.

## 13. Thang đo đầu vào làm thay đổi hình học

Với đầu vào có các tọa độ mang đơn vị khác nhau, việc coi một đơn vị theo mọi trục có cùng chi phí là một giả thiết mô hình. Thay đơn vị có thể làm đổi hướng tăng nhanh nhất khi vẫn dùng khoảng cách Euclid trên các con số mới.

Giả sử đổi tọa độ bằng:

\[
x=\mu+Sz,
\]

với \(S\) khả nghịch, và \(F(z)=f(\mu+Sz)\). Quy tắc dây chuyền cho:

\[
\boxed{\nabla_zF=S^{\mathsf T}\nabla_xf.}
\]

Nếu hạ gradient Euclid theo \(z\), rồi đổi bước về \(x\), ta được hướng thay đổi tỉ lệ với:

\[
-S\nabla_zF=-SS^{\mathsf T}\nabla_xf.
\]

Nó không nhất thiết song song với \(-\nabla_xf\). Hai cách cập nhật dùng hai cách hiểu khác nhau về ngân sách thay đổi đầu vào.

Điều này không làm định lý hướng tăng nhanh nhất sai. Định lý luôn gắn với tích vô hướng và chuẩn đã chọn. Khi đơn vị hoặc tọa độ thay đổi, cũng cần theo dõi hình học mà tiêu chí “nhanh nhất” đang dùng.

Với dữ liệu đặc trưng, việc đổi thang và lựa chọn bước cần dựa vào ý nghĩa của từng tọa độ, không chỉ so trị tuyệt đối các thành phần gradient mà quên đơn vị tương ứng.

## 14. Nếu ngân sách dùng chuẩn khác Euclid

Đạo hàm theo một vectơ thay đổi vẫn là \(g^{\mathsf T}h\), nhưng nghiệm của bài toán tối đa hóa phụ thuộc miền hướng được cho phép.

Nếu \(\|h\|_\infty\le1\), mỗi tọa độ có thể thay đổi độc lập trong \([-1,1]\). Khi đó:

\[
\max_{\|h\|_\infty\le1}g^{\mathsf T}h=\|g\|_1,
\]

đạt được bằng cách chọn \(h_i=\operatorname{sign}(g_i)\) khi \(g_i\ne0\). Với tọa độ \(g_i=0\), mọi giá trị hợp lệ của \(h_i\) đều không ảnh hưởng hàm tuyến tính.

Nếu \(\|h\|_1\le1\), ta có:

\[
\max_{\|h\|_1\le1}g^{\mathsf T}h=\|g\|_\infty.
\]

Có thể dồn ngân sách vào một tọa độ có \(|g_i|\) lớn nhất, với dấu cùng \(g_i\). Khi có nhiều tọa độ cùng đạt cực đại, nghiệm hướng có thể không duy nhất.

Ví dụ \(g=(2,-4)\):

- Ngân sách Euclid cho hướng \((1,-2)/\sqrt5\), giá trị \(2\sqrt5\).
- Ngân sách \(L_\infty\) cho một lựa chọn \((1,-1)\), giá trị 6.
- Ngân sách \(L_1\) cho một lựa chọn \((0,-1)\), giá trị 4.

Các con số cực đại khác nhau vì ba tập bước hợp lệ khác nhau, không phải ba kết luận mâu thuẫn. Đây là lý do cần kèm chuẩn khi nói về hướng dốc nhất.

## 15. Khi chỉ có một số hướng khả thi

Nếu miền bị ràng buộc, hướng gradient đầy đủ có thể đi ra ngoài miền. Với ràng buộc tuyến tính, các hướng tiếp tuyến hợp lệ tạo một không gian con \(T\). Gọi \(P_Tg\) là phép chiếu trực giao của gradient lên \(T\).

Với mọi \(u\in T\):

\[
g^{\mathsf T}u=(P_Tg)^{\mathsf T}u.
\]

Vì vậy, nếu \(P_Tg\ne0\), hướng đơn vị tăng nhanh nhất trong \(T\) là:

\[
\boxed{u_{\max,T}=\frac{P_Tg}{\|P_Tg\|_2}.}
\]

Ví dụ \(f(x,y)=x^2+2y^2\) với ràng buộc \(x+y=3\), tại \((1,2)\). Gradient đầy đủ là \((2,8)\). Các hướng khả thi thỏa \(u_1+u_2=0\), và phép chiếu gradient là:

\[
P_Tg=(-3,3).
\]

Hướng tăng nhanh nhất khả thi là \((-1,1)/\sqrt2\), tốc độ \(3\sqrt2\). Hướng gradient đầy đủ không giữ tổng hai tọa độ bằng 3.

Với ràng buộc cong, các hướng tiếp tuyến mô tả tính khả thi ở bậc nhất; một bước thẳng hữu hạn theo tiếp tuyến chưa chắc nằm trên mặt ràng buộc. Cần một đường khả thi hoặc cơ chế hiệu chỉnh phù hợp.

Tại biên có bất đẳng thức, tập hướng khả thi có thể là một nón thay vì không gian con, nên công thức chiếu lên không gian con không áp dụng trực tiếp. Ví dụ tối thiểu hóa \(f(x)=x\) trên \(x\ge0\) có nghiệm tại 0 dù gradient bằng 1: hướng giảm duy nhất theo trục thực đi ra ngoài miền.

## 16. Gradient và thay đổi theo một quá trình

Nếu \(x=\gamma(t)\) là một đường khả vi và \(f\) khả vi, quy tắc dây chuyền cho:

\[
\frac d{dt}f(\gamma(t))
=\nabla f(\gamma(t))^{\mathsf T}\gamma'(t).
\]

Gradient mô tả độ nhạy của đầu ra theo vị trí hiện tại; \(\gamma'(t)\) mô tả vận tốc thực sự của đầu vào. Tích vô hướng kết hợp hai thông tin đó.

Nếu \(\|\gamma'(t)\|_2=v\), tốc độ tăng theo thời gian không vượt \(v\|\nabla f\|_2\). Đạt cận khi chuyển động cùng hướng gradient tại điểm đó. Nếu tốc độ chuyển động thay đổi, không thể chỉ nhìn hướng mà so mức tăng trên mỗi đơn vị thời gian.

Trong một trường nhiệt độ không gian \(T(x,y,z)\), gradient chỉ hướng tăng nhiệt độ nhanh nhất trên mỗi đơn vị quãng đường theo thang đo không gian đang dùng. Một vật di chuyển theo quỹ đạo riêng có tốc độ đổi nhiệt độ do vị trí bằng tích vô hướng giữa gradient và vận tốc.

Nếu nhiệt độ còn phụ thuộc thời gian trực tiếp, \(T(x,y,z,t)\), tổng tốc độ còn có hạng đạo hàm riêng theo thời gian. Việc giữ những biến nào cố định là một phần của ý nghĩa mô hình.

## 17. Gradient của một hàm mất mát tuyến tính theo tham số

Với \(A\in\mathbb R^{m\times n}\), \(b\in\mathbb R^m\), \(m\ge1\), xét:

\[
L(\theta)=\frac1{2m}\|A\theta-b\|_2^2.
\]

Lấy đạo hàm theo các tham số hoặc dùng quy tắc dây chuyền cho:

\[
\boxed{\nabla L(\theta)=\frac1mA^{\mathsf T}(A\theta-b).}
\]

Vectơ sai lệch \(A\theta-b\) nằm trong không gian quan sát \(\mathbb R^m\); nhân với \(A^{\mathsf T}\) đưa nó về không gian tham số \(\mathbb R^n\). Kiểm tra kích thước giúp giữ đúng thứ tự các phép nhân.

Âm gradient cho một hướng giảm nếu gradient khác 0 và tham số không bị ràng buộc. Điều kiện gradient bằng 0 tương đương phương trình chuẩn của bình phương tối thiểu.

Vì hàm này lồi, mọi điểm gradient bằng 0 đều là cực tiểu toàn cục; nếu \(A\) có hạng cột đầy đủ, cực tiểu là duy nhất. Đây là kết luận nhờ cấu trúc lồi cụ thể, không phải quy tắc chung cho mọi hàm có gradient 0.

Nếu thêm hạng phạt \(\lambda\|\theta\|_2^2/2\), gradient có thêm \(\lambda\theta\). Thay hàm mục tiêu phải thay cả gradient; dùng lại gradient của mục tiêu cũ sẽ dẫn tới một thuật toán cho bài toán khác.

## 18. Java: tính hướng tăng và đối chiếu đạo hàm theo hướng

Ví dụ dưới đây dùng \(f(x,y)=x^2+2y^2\), chuẩn Euclid và điểm \((1,-1)\). Nó tính hướng tăng đơn vị, tốc độ lý thuyết và một sai phân trung tâm để đối chiếu tại điểm trơn.

```java
public class GradientDirectionExample {
    record Vec2(double x, double y) {
        double norm() {
            return Math.hypot(x, y);
        }

        Vec2 scale(double factor) {
            return new Vec2(factor * x, factor * y);
        }

        Vec2 add(Vec2 other) {
            return new Vec2(x + other.x(), y + other.y());
        }

        double dot(Vec2 other) {
            return x * other.x() + y * other.y();
        }
    }

    static double value(Vec2 point) {
        return point.x() * point.x()
            + 2.0 * point.y() * point.y();
    }

    static Vec2 gradient(Vec2 point) {
        return new Vec2(2.0 * point.x(), 4.0 * point.y());
    }

    public static void main(String[] args) {
        Vec2 point = new Vec2(1.0, -1.0);
        Vec2 g = gradient(point);
        double norm = g.norm();
        if (norm == 0.0) {
            System.out.println("No unique first-order steepest direction");
            return;
        }

        Vec2 increase = g.scale(1.0 / norm);
        double predictedRate = g.dot(increase);

        double h = 1e-5;
        Vec2 plus = point.add(increase.scale(h));
        Vec2 minus = point.add(increase.scale(-h));
        double observedRate = (value(plus) - value(minus)) / (2.0 * h);

        double learningRate = 0.01;
        Vec2 next = point.add(g.scale(-learningRate));

        System.out.println("Gradient: " + g);
        System.out.println("Unit increase direction: " + increase);
        System.out.println("Predicted rate: " + predictedRate);
        System.out.println("Finite-difference rate: " + observedRate);
        System.out.println("Before: " + value(point));
        System.out.println("After: " + value(next));
        // Before: 3.0; after gan 2.8036.
    }
}
```

Ví dụ dùng dữ liệu hữu hạn đã chọn sẵn và không phải lớp vectơ tổng quát có kiểm tra mọi trường hợp tràn số, `NaN` hoặc đầu vào ngoài miền. `Math.hypot` hỗ trợ tính độ dài tránh một số tràn hoặc hụt trung gian không cần thiết, nhưng kết quả vẫn thuộc số học dấu phẩy động.

Sai phân theo hướng nên gần \(2\sqrt5\), nhưng đây chỉ là đối chiếu số tại một điểm và một hướng. Chứng minh hướng tối ưu đến từ tính khả vi và Cauchy–Schwarz, không từ việc thử một tập hướng hữu hạn.

Bước cuối dùng gradient thô \(-\eta g\), không dùng hướng đơn vị \(-\eta g/\|g\|_2\). Vì vậy `learningRate` và một ngân sách độ dài cố định không mang cùng ý nghĩa.

## 19. Ước lượng gradient và kiểm tra số học

Nếu không có công thức đạo hàm, có thể ước lượng từng thành phần bằng sai phân:

\[
\frac{\partial f}{\partial x_i}(a)
\approx\frac{f(a+he_i)-f(a-he_i)}{2h},
\]

khi các điểm đều thuộc miền và hàm đủ trơn. Tính toàn bộ \(n\) thành phần theo cách trực tiếp cần khoảng \(2n\) lần đánh giá hàm.

Sai số cắt cụt phụ thuộc độ trơn, còn sai số làm tròn có thể tăng khi \(h\) quá nhỏ. Không nên dùng một \(h\) chung không xét thang đo cho mọi tọa độ và mọi hàm.

Một kiểm tra thường hữu ích là so \(\widehat g^{\mathsf T}u\) với sai phân theo hướng ngẫu nhiên hoặc một số hướng chọn trước. Nếu gradient cài đặt sai, những kiểm tra này có thể phát hiện nhiều lỗi chỉ số hoặc thiếu hệ số. Chúng không thay thế chứng minh đúng trên mọi điểm của miền.

Vi phân tự động áp dụng quy tắc dây chuyền qua chương trình có thể tính gradient mà không chọn bước sai phân. Nó vẫn cần những phép toán khả vi phù hợp và vẫn có sai số làm tròn. Với hàm không trơn hoặc nhánh điều kiện, một vectơ chương trình trả về không tự bảo đảm là gradient toán học tại điểm chuyển nhánh.

Khi gradient gần 0 trên máy, cần phân biệt điểm dừng thật, sai số tính và vùng mà hàm thay đổi yếu theo đơn vị đang chọn. Một ngưỡng số phải gắn với thang đo và mục tiêu dừng, không tự chứng minh tối ưu toàn cục.

## 20. Chi phí và thông tin cần cho một hướng

Nếu đã có gradient \(g\in\mathbb R^n\), tính chuẩn, chuẩn hóa và một tích vô hướng theo biểu diễn đặc đều tốn \(O(n)\) phép toán số. Nhưng chi phí tạo gradient phụ thuộc chính hàm và cách tính.

Với hàm mất mát \(L(\theta)=\|A\theta-b\|_2^2/(2m)\), có thể tính sai lệch \(r=A\theta-b\), rồi \(A^{\mathsf T}r/m\). Với ma trận đặc, chi phí ở mức \(O(mn)\); không cần dựng \(A^{\mathsf T}A\) để thực hiện một bước gradient.

Nếu chỉ cần đạo hàm theo một hướng, đôi khi có thể tính trực tiếp \(Df(a)[u]\) mà không lưu toàn bộ gradient. Lựa chọn phụ thuộc số đầu vào, số đầu ra và cấu trúc phép tính.

Trong bài toán rất lớn, dữ liệu hoặc gradient có thể thưa, được chia theo khối hay tính theo từng nhóm mẫu. Khi chỉ dùng một phần dữ liệu, hướng thu được có thể là một ước lượng của gradient đầy đủ; bảo đảm giảm của gradient chính xác không tự áp dụng nguyên vẹn cho mọi bước ước lượng.

## 21. Quy trình phân tích và những nhầm lẫn cần tránh

Có thể đi theo trình tự:

1. Xác định miền, điểm đang xét và các hướng thay đổi hợp lệ.
2. Kiểm tra khả vi hoặc một điều kiện đủ như \(C^1\), thay vì chỉ liệt kê đạo hàm riêng.
3. Tính gradient đúng theo thứ tự tọa độ và đơn vị.
4. Nêu chuẩn dùng để đo ngân sách di chuyển.
5. Nếu không có ràng buộc và gradient khác 0, chuẩn hóa để tìm hướng tăng hoặc giảm Euclid nhanh nhất.
6. Nếu có ràng buộc, tối ưu đạo hàm trên tập hướng khả thi thay vì dùng toàn bộ không gian.
7. Chọn độ dài bước và kiểm tra giả thiết cho bảo đảm hữu hạn.
8. Đối chiếu giá trị, phần dư đạo hàm số và mức sai số phù hợp.

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Có mọi đạo hàm riêng là đủ dùng mọi công thức theo hướng | Cần khả vi hoặc giả thiết thích hợp |
| Thành phần gradient lớn nhất luôn là hướng tối ưu Euclid | Có thể phối hợp nhiều tọa độ theo hướng gradient |
| Gradient thô luôn là một vectơ đơn vị | Cần chia cho chuẩn khi gradient khác 0 |
| Đạo hàm theo hướng bằng 0 nghĩa hàm không thay đổi | Có thể còn thay đổi ở bậc hai hoặc cao hơn |
| Gradient bằng 0 chứng minh cực tiểu | Có thể là cực đại hoặc yên ngựa |
| Đi theo âm gradient với mọi bước đều làm giảm | Độ dài bước cần được kiểm soát |
| Hướng dốc nhất không phụ thuộc chuẩn hay đơn vị | Nó gắn với hình học ngân sách đầu vào |
| Gradient đầy đủ luôn khả thi khi có ràng buộc | Cần xét hướng tiếp tuyến hoặc tập hướng hợp lệ |
| Thử vài hướng chứng minh đã tìm cực đại trên mọi hướng | Chứng minh tổng quát dùng bất đẳng thức và giả thiết khả vi |

## 22. Bài tập tự kiểm tra

### Bài 1: tính gradient

Với \(f(x,y)=x^2+2y^2\), tính gradient tại \((1,-1)\), chuẩn của gradient và hướng tăng Euclid đơn vị.

**Gợi ý lời giải:** Gradient \((2,-4)\), chuẩn \(2\sqrt5\), hướng \((1,-2)/\sqrt5\).

### Bài 2: một hướng cụ thể

Tại cùng điểm, đạo hàm theo hướng \((1,1)/\sqrt2\) là bao nhiêu? Hàm tăng hay giảm ở bậc nhất theo chiều đó?

**Gợi ý lời giải:** Tích vô hướng bằng \(-\sqrt2\), nên hàm giảm với các bước dương đủ nhỏ theo hướng đó.

### Bài 3: trực giao gradient

Với hướng \((2,1)/\sqrt5\), đạo hàm theo hướng bằng 0. Điều đó có nghĩa hàm hằng trên đường đi không?

**Gợi ý lời giải:** Không. Với ví dụ này, thay đổi chính xác bằng \(6t^2/5\), nên vẫn tăng khi \(t\ne0\).

### Bài 4: điểm dừng

Các hàm \(x^2+y^2\), \(-x^2-y^2\), \(x^2-y^2\) đều có gradient 0 tại gốc. Chúng có cùng bản chất cực trị không?

**Gợi ý lời giải:** Không. Lần lượt là cực tiểu, cực đại và yên ngựa. Gradient 0 chỉ loại bỏ thay đổi bậc nhất.

### Bài 5: bước quá lớn

Với \(f(x)=x^2\), bước \(x_{\mathrm{new}}=x-\eta f'(x)\) giảm mục tiêu từ mọi \(x\ne0\) với những \(\eta>0\) nào?

**Gợi ý lời giải:** Cần \(|1-2\eta|<1\), tương đương \(0<\eta<1\).

### Bài 6: thay chuẩn ngân sách

Với \(g=(2,-4)\), tìm một bước tối đa hóa \(g^{\mathsf T}h\) dưới \(\|h\|_1\le1\), rồi dưới \(\|h\|_\infty\le1\).

**Gợi ý lời giải:** Với \(L_1\), chọn \(h=(0,-1)\), được 4. Với \(L_\infty\), chọn \(h=(1,-1)\), được 6. Không so các giá trị này như thể ngân sách là cùng một tập bước.

### Bài 7: ràng buộc tuyến tính

Với \(f=x^2+2y^2\), \(x+y=3\), tại \((1,2)\), tìm gradient chiếu lên các hướng giữ tổng tọa độ không đổi.

**Gợi ý lời giải:** Gradient \((2,8)\), thành phần tiếp tuyến \((-3,3)\), hướng tăng đơn vị \((-1,1)/\sqrt2\).

### Bài 8: kiểm tra giả thiết

Vì sao hai đạo hàm riêng bằng 0 tại gốc của hàm \(xy/(x^2+y^2)\), đặt bằng 0 tại gốc, không đủ kết luận mọi đạo hàm theo hướng đều bằng 0?

**Gợi ý lời giải:** Hàm không liên tục tại gốc, vì trên \(y=x\) có giá trị \(1/2\). Nó không khả vi, nên công thức đạo hàm theo hướng bằng tích vô hướng với gradient không được bảo đảm.

### Bài 9: hàm mất mát

Tính gradient của \(L(\theta)=\|A\theta-b\|_2^2/(2m)\) và kiểm tra số chiều.

**Gợi ý lời giải:** \(\nabla L=A^{\mathsf T}(A\theta-b)/m\in\mathbb R^n\) khi \(A\) cỡ \(m\times n\). Vectơ sai lệch ban đầu nằm trong \(\mathbb R^m\).

## 23. Những điểm cần ghi nhớ

Với hàm khả vi, gradient biểu diễn ánh xạ tuyến tính bậc nhất và cho \(D_uf=\nabla f^{\mathsf T}u\). Trong chuẩn Euclid, hướng đơn vị cùng gradient khác 0 có tốc độ tăng lớn nhất, còn hướng đối có tốc độ giảm lớn nhất.

Kết luận này là cục bộ và phụ thuộc hình học đầu vào. Gradient 0 không tự phân loại cực trị, hướng trực giao chỉ làm mất thay đổi bậc nhất, và một bước lớn theo hướng giảm vẫn có thể làm mục tiêu tăng.

Thang đo, chuẩn, ràng buộc và sai số số học đều ảnh hưởng cách dùng gradient trong thuật toán. Cần giữ rõ giả thiết khả vi, tập hướng hợp lệ và độ dài bước để chuyển thông tin vi phân thành một cập nhật có ý nghĩa.
