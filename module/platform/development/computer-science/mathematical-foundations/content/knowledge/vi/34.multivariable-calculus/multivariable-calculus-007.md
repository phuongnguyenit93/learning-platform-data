# Ma trận Jacobian của ánh xạ nhiều đầu ra

Một hàm vô hướng có gradient để mô tả thay đổi bậc nhất của đầu ra. Nếu chương trình trả về nhiều giá trị cùng lúc, cần một đối tượng lưu độ nhạy của từng đầu ra đối với từng đầu vào. Ma trận Jacobian thực hiện vai trò đó.

Jacobian không chỉ là một bảng đạo hàm riêng. Khi ánh xạ khả vi, nó là ma trận của phép biến đổi tuyến tính xấp xỉ ánh xạ quanh một điểm. Cách nhìn này giải thích kích thước, quy tắc dây chuyền, sự truyền nhiễu và cách đưa gradient của một mục tiêu vô hướng ngược qua một khối tính toán nhiều đầu ra.

## 1. Ánh xạ nhiều đầu ra và quy ước tọa độ

Xét:

\[
F:U\subseteq\mathbb R^n\longrightarrow\mathbb R^m,
\qquad
F(x)=\begin{pmatrix}f_1(x)\\\vdots\\f_m(x)\end{pmatrix},
\]

với \(U\) mở. Vectơ đầu vào \(x\) có \(n\) tọa độ, vectơ đầu ra có \(m\) thành phần.

Bài này dùng vectơ cột. Jacobian là ma trận \(m\times n\):

\[
\boxed{
J_F(a)=\left(\frac{\partial f_i}{\partial x_j}(a)\right)_{
1\le i\le m,\ 1\le j\le n}.
}
\]

Hàng ứng với đầu ra; cột ứng với đầu vào. Chẳng hạn phần tử ở hàng 2 cột 3 cho biết tốc độ thay đổi của đầu ra thứ hai khi chỉ thay đổi tọa độ đầu vào thứ ba.

Có tài liệu dùng quy ước khác khi trình bày đạo hàm vectơ. Khi chuyển công thức hoặc mã giữa các nguồn, cần xác nhận kích thước và ý nghĩa của phép nhân, thay vì chỉ dựa vào tên Jacobian.

## 2. Ví dụ xuyên suốt: hai đầu vào, ba đầu ra

Xét ánh xạ:

\[
F(x,y)=\begin{pmatrix}
x^2+y\\
xy\\
\sin y
\end{pmatrix}.
\]

Mỗi thành phần có hai đạo hàm riêng:

\[
\boxed{
J_F(x,y)=\begin{pmatrix}
2x&1\\
y&x\\
0&\cos y
\end{pmatrix}.
}
\]

Tại \(a=(1,0)\):

\[
F(a)=\begin{pmatrix}1\\0\\0\end{pmatrix},
\qquad
J_F(a)=\begin{pmatrix}2&1\\0&1\\0&1\end{pmatrix}.
\]

Ma trận có ba hàng và hai cột vì mỗi trong ba đầu ra có độ nhạy đối với hai đầu vào. Nó không vuông và không có định thức, nhưng vẫn mô tả đầy đủ đạo hàm của ánh xạ theo quy ước này.

Cột đầu \((2,0,0)^{\mathsf T}\) là thay đổi bậc nhất của đầu ra khi tăng riêng \(x\) một đơn vị nhỏ theo tham số; cột thứ hai \((1,1,1)^{\mathsf T}\) là thay đổi tương ứng khi tăng riêng \(y\).

## 3. Khả vi toàn phần và vai trò tuyến tính

Ánh xạ \(F\) khả vi tại \(a\) nếu có một ánh xạ tuyến tính, biểu diễn bởi ma trận \(J_F(a)\), sao cho:

\[
\boxed{
F(a+h)=F(a)+J_F(a)h+r(h),
\qquad
\frac{\|r(h)\|_2}{\|h\|_2}\to0
\quad(h\to0).
}
\]

Vectơ \(h\in\mathbb R^n\) là thay đổi đầu vào, còn \(J_F(a)h\in\mathbb R^m\) là dự đoán tuyến tính cho thay đổi đầu ra. Kiểm tra kích thước:

\[
(m\times n)(n\times1)=m\times1.
\]

Nếu khả vi, các phần tử của ma trận đạo hàm bắt buộc là các đạo hàm riêng đã nêu. Ngược lại, chỉ có các đạo hàm riêng không tự bảo đảm xấp xỉ này đúng theo mọi hướng.

Một điều kiện đủ thường dùng là mọi hàm thành phần có các đạo hàm riêng liên tục trong một lân cận của \(a\). Khi đó \(F\) thuộc lớp \(C^1\) và khả vi ở đó.

Định nghĩa kiểm soát một phần dư vectơ, không chỉ kiểm tra từng đường tọa độ một cách riêng lẻ. Vì có hữu hạn thành phần, khả vi của từng hàm thành phần cũng tương đương khả vi của toàn ánh xạ.

## 4. Ý nghĩa của hàng và cột

Hàng thứ \(i\) là chuyển vị của gradient đầu ra thứ \(i\):

\[
[J_F(a)]_{i\cdot}=\nabla f_i(a)^{\mathsf T}.
\]

Vì vậy một thay đổi \(h\) tạo đầu ra bậc nhất thứ \(i\) bằng:

\[
[J_F(a)h]_i=\nabla f_i(a)^{\mathsf T}h.
\]

Cột thứ \(j\) là:

\[
[J_F(a)]_{\cdot j}
=\begin{pmatrix}
\partial f_1/\partial x_j\\
\vdots\\
\partial f_m/\partial x_j
\end{pmatrix}_{a}.
\]

Nó cho toàn bộ đáp ứng bậc nhất của các đầu ra khi đầu vào đi theo vectơ đơn vị \(e_j\).

Do đó:

\[
J_F(a)h=\sum_{j=1}^n h_j[J_F(a)]_{\cdot j}.
\]

Mọi thay đổi bậc nhất là một tổ hợp tuyến tính của các cột. Không gian cột mô tả những hướng đầu ra có thể được tạo ra ở bậc nhất quanh điểm đang xét.

## 5. Một bước xấp xỉ bằng số cụ thể

Dùng ví dụ xuyên suốt tại \(a=(1,0)\), chọn:

\[
h=\begin{pmatrix}0{,}01\\-0{,}02\end{pmatrix}.
\]

Khi đó:

\[
J_F(a)h=\begin{pmatrix}0\\-0{,}02\\-0{,}02\end{pmatrix},
\]

nên dự đoán:

\[
F(a+h)\approx
\begin{pmatrix}1\\-0{,}02\\-0{,}02\end{pmatrix}.
\]

Giá trị thật là:

\[
F(1{,}01,-0{,}02)
=\begin{pmatrix}
1{,}0001\\
-0{,}0202\\
\sin(-0{,}02)
\end{pmatrix}.
\]

Các sai lệch đầu tiên bằng \(h_1^2\) và \(h_1h_2\); ở thành phần thứ ba là \(\sin h_2-h_2\). Chúng nhỏ hơn bậc một khi \(h\to0\).

Đây là một xấp xỉ cục bộ tại \(a\). Nếu đổi điểm gốc, Jacobian cũng có thể đổi. Nhân một thay đổi lớn với Jacobian tại điểm cũ không tự cho bảo đảm chính xác trên toàn miền.

## 6. Đạo hàm theo hướng và đường đi

Với \(u\in\mathbb R^n\), nếu \(F\) khả vi tại \(a\):

\[
\left.\frac d{dt}F(a+tu)\right|_{t=0}=J_F(a)u.
\]

Kết quả là một vectơ tốc độ đầu ra, không phải một số. Nếu muốn tốc độ theo mỗi đơn vị độ dài đầu vào Euclid, chọn \(\|u\|_2=1\).

Tổng quát, nếu \(x=\gamma(t)\) là đường khả vi và \(F\) khả vi tại \(\gamma(t)\), thì:

\[
\boxed{
\frac d{dt}F(\gamma(t))
=J_F(\gamma(t))\gamma'(t).
}
\]

Jacobian mô tả độ nhạy tại điểm, còn \(\gamma'(t)\) mô tả vận tốc thực sự của đầu vào. Nhân hai đối tượng nối mô hình ánh xạ với quá trình thay đổi cụ thể.

Với ánh xạ một biến đầu vào \(\gamma:\mathbb R\to\mathbb R^n\), Jacobian của nó là cột \(n\times1\) chứa các đạo hàm thành phần. Đây là trường hợp đường cong tham số nằm trong cùng ngôn ngữ ma trận.

## 7. Quy tắc dây chuyền cho ánh xạ vectơ

Cho:

\[
F:\mathbb R^n\to\mathbb R^m,
\qquad
G:\mathbb R^m\to\mathbb R^p,
\]

với các miền mở thích hợp. Nếu \(F\) khả vi tại \(a\), \(G\) khả vi tại \(F(a)\), thì:

\[
\boxed{J_{G\circ F}(a)=J_G(F(a))J_F(a).}
\]

Kích thước là:

\[
(p\times m)(m\times n)=p\times n.
\]

Ánh xạ bên trong tác động trước, nên Jacobian của nó đứng bên phải trong phép nhân với vectơ cột. Đạo hàm của ánh xạ ngoài được đánh giá tại \(F(a)\), không phải tùy ý tại \(a\), vốn có thể còn thuộc một không gian khác.

Theo phần tử:

\[
\frac{\partial(G\circ F)_i}{\partial x_j}(a)
=\sum_{k=1}^m
\frac{\partial G_i}{\partial z_k}(F(a))
\frac{\partial f_k}{\partial x_j}(a).
\]

Tổng qua các biến trung gian cộng mọi con đường mà một đầu vào ảnh hưởng đến đầu ra. Đây là dạng nhiều đầu ra của quy tắc dây chuyền một biến.

## 8. Vì sao phép nhân Jacobian đúng?

Viết xấp xỉ của ánh xạ trong:

\[
F(a+h)=F(a)+Jh+r_F(h),
\qquad r_F(h)=o(\|h\|_2).
\]

Đặt \(k=F(a+h)-F(a)\). Vì \(J\) là ánh xạ tuyến tính hữu hạn chiều và phần dư nhỏ hơn bậc một, ta có \(\|k\|_2=O(\|h\|_2)\).

Xấp xỉ của ánh xạ ngoài:

\[
G(F(a)+k)=G(F(a))+Kk+r_G(k),
\qquad r_G(k)=o(\|k\|_2).
\]

Thế \(k=Jh+r_F(h)\):

\[
G(F(a+h))
=G(F(a))+KJh+Kr_F(h)+r_G(k).
\]

Hai hạng cuối đều nhỏ hơn bậc một theo \(\|h\|_2\). Vậy ánh xạ tuyến tính của hàm hợp là \(KJ\), tức tích Jacobian theo đúng thứ tự.

Lập luận không cần nghịch đảo hay chia cho biến thiên đầu ra trung gian. Nó vẫn đúng khi một số hướng bị ánh xạ trong đưa về thay đổi bậc nhất bằng 0.

## 9. Ví dụ hợp thành với kích thước khác nhau

Giữ:

\[
F(x,y)=(x^2+y,xy,\sin y)^{\mathsf T},
\]

và cho:

\[
G(u,v,w)=\begin{pmatrix}u+v\\v+2w\end{pmatrix}.
\]

Ta có:

\[
J_G=\begin{pmatrix}1&1&0\\0&1&2\end{pmatrix}.
\]

Do đó:

\[
J_{G\circ F}(x,y)
=\begin{pmatrix}1&1&0\\0&1&2\end{pmatrix}
\begin{pmatrix}2x&1\\y&x\\0&\cos y\end{pmatrix}
=\begin{pmatrix}
2x+y&1+x\\
y&x+2\cos y
\end{pmatrix}.
\]

Có thể kiểm tra trực tiếp từ:

\[
(G\circ F)(x,y)
=\begin{pmatrix}x^2+y+xy\\xy+2\sin y\end{pmatrix}.
\]

Tại \((1,0)\), Jacobian hàm hợp là \(\begin{pmatrix}2&2\\0&3\end{pmatrix}\). Tích ngược \(J_FJ_G\) có kích thước \(3\times3\) và mô tả một phép hợp thành khác nếu các ánh xạ tương ứng được xác định; nó không thể thay cho Jacobian \(2\times2\) đang cần.

## 10. Gradient của một mục tiêu sau khối nhiều đầu ra

Cho một hàm vô hướng \(\ell:\mathbb R^m\to\mathbb R\), và:

\[
L(x)=\ell(F(x)).
\]

Với quy ước gradient là cột, Jacobian của \(\ell\) là hàng \(\nabla\ell^{\mathsf T}\). Quy tắc dây chuyền cho:

\[
J_L=\nabla\ell(F(x))^{\mathsf T}J_F(x).
\]

Chuyển vị để có gradient cột:

\[
\boxed{\nabla L(x)=J_F(x)^{\mathsf T}\nabla\ell(F(x)).}
\]

Nếu \(\ell(z)=\tfrac12\|z-b\|_2^2\), thì \(\nabla\ell(z)=z-b\), nên:

\[
\nabla L(x)=J_F(x)^{\mathsf T}(F(x)-b).
\]

Đây là công thức nền tảng cho bình phương tối thiểu phi tuyến và truyền gradient qua một khối tính toán vectơ.

Chuyển vị xuất hiện vì một loại thông tin khác được truyền: \(J_Fu\) đưa biến thiên đầu vào ra biến thiên đầu ra; \(J_F^{\mathsf T}v\) đưa các trọng số độ nhạy đầu ra về độ nhạy theo đầu vào. Hai tích có kích thước và ý nghĩa khác nhau.

## 11. Hạng và những hướng không thấy ở bậc nhất

Tại một điểm, \(J=J_F(a)\) là một ma trận tuyến tính. Hạng của nó đếm số hướng đầu ra độc lập có thể được tạo ra ở bậc nhất:

\[
\operatorname{rank}(J)\le\min(m,n).
\]

Không gian không:

\[
\operatorname{Null}(J)=\{h:Jh=0\}
\]

gồm những thay đổi đầu vào không tạo thay đổi đầu ra ở bậc nhất. Không có nghĩa ánh xạ thật giữ nguyên chính xác trên những hướng đó.

Ví dụ:

\[
F(x,y)=\begin{pmatrix}x\\y^2\end{pmatrix},
\qquad
J_F(0,0)=\begin{pmatrix}1&0\\0&0\end{pmatrix}.
\]

Hướng \((0,1)\) nằm trong không gian không, nhưng:

\[
F(0,t)-F(0,0)=(0,t^2)^{\mathsf T},
\]

vẫn khác 0 khi \(t\ne0\). Thay đổi xuất hiện ở bậc hai.

Với ánh xạ xuyên suốt tại \((1,0)\), hai cột \((2,0,0)^{\mathsf T}\), \((1,1,1)^{\mathsf T}\) độc lập, nên hạng bằng 2. Mặc dù đầu ra có ba thành phần, chỉ có tối đa hai hướng đầu ra độc lập ở bậc nhất do chỉ có hai đầu vào.

Các kết luận hạng là cục bộ ở điểm đang xét. Hạng có thể thay đổi theo vị trí, và một hướng không thấy ở bậc nhất có thể hiện rõ ở bậc cao hơn.

## 12. Độ khuếch đại và các giá trị kỳ dị

Trong chuẩn Euclid, một biến thiên nhỏ thỏa:

\[
\|F(a+h)-F(a)\|_2
\le\|J_F(a)\|_2\|h\|_2+o(\|h\|_2).
\]

Chuẩn ma trận cảm sinh:

\[
\|J\|_2=\max_{\|u\|_2=1}\|Ju\|_2
\]

bằng giá trị kỳ dị lớn nhất \(\sigma_{\max}(J)\). Một vectơ kỳ dị phải tương ứng cho hướng đầu vào có độ khuếch đại đầu ra bậc nhất lớn nhất theo Euclid.

Nếu đầu ra là một số, \(J\) chỉ có một hàng là \(\nabla f^{\mathsf T}\), và kết luận trở về hướng gradient. Với nhiều đầu ra, không có một khái niệm “tăng tất cả nhanh nhất” mặc định: một đầu ra có thể tăng khi đầu ra khác giảm.

Cần nêu tiêu chí, chẳng hạn:

- Tối đa hóa độ lớn tổng thay đổi đầu ra \(\|Ju\|_2\).
- Tăng một thành phần cụ thể, dùng hàng Jacobian tương ứng.
- Tăng một tổng có trọng số \(v^{\mathsf T}F\), có gradient \(J^{\mathsf T}v\).

Các bài toán này có thể cho các hướng khác nhau. Ngay với \(J=I\), mọi hướng đơn vị đều có độ khuếch đại bằng 1, nên hướng cực đại của độ lớn không duy nhất.

Giá trị kỳ dị nhỏ cho thấy một số hướng đầu vào bị phản ánh yếu ở đầu ra. Nếu muốn suy đầu vào từ đầu ra, nhiễu theo những hướng đó có thể gây sai số lớn. Đây là một quan hệ điều kiện cục bộ, cần phân tích thêm khi bước thay đổi không còn nhỏ.

## 13. Jacobian vuông và định lý hàm ngược

Nếu \(m=n\), Jacobian vuông nên có định thức. Một kết quả quan trọng là: nếu \(F\) thuộc lớp \(C^1\) quanh \(a\) và:

\[
\det J_F(a)\ne0,
\]

thì tồn tại các lân cận đủ nhỏ trong đó \(F\) có hàm ngược khả vi. Tại đầu ra \(b=F(a)\):

\[
\boxed{J_{F^{-1}}(b)=J_F(a)^{-1}.}
\]

Công thức cũng theo quy tắc dây chuyền từ \(F^{-1}\circ F=I\), khi đã có đủ điều kiện tồn tại hàm ngược khả vi.

Kết luận là **cục bộ**, không phải toàn cục. Ví dụ:

\[
F(x,y)=\begin{pmatrix}e^x\cos y\\e^x\sin y\end{pmatrix}
\]

có định thức Jacobian bằng \(e^{2x}>0\) tại mọi điểm, nhưng \(F(x,y+2\pi)=F(x,y)\). Nó không một-một trên toàn \(\mathbb R^2\).

Ngược lại, định thức bằng 0 không tự chứng minh hàm không một-một trong mọi lân cận. Hàm một biến \(F(x)=x^3\) là một-một, nhưng đạo hàm tại 0 bằng 0 và hàm ngược không khả vi hữu hạn ở 0. Điều kiện định lý là điều kiện đủ cho một nghịch đảo khả vi tốt, không phải tiêu chuẩn phủ định mọi dạng khả nghịch khi nó thất bại.

Với Jacobian chữ nhật, không có định thức thông thường. Hạng đầy đủ có thể dẫn đến những kết luận hình học khác dưới giả thiết thích hợp, nhưng không tạo một nghịch đảo hai phía giữa hai không gian khác số chiều.

## 14. Định thức và hệ số diện tích, thể tích

Trong trường hợp vuông, \(|\det J_F(a)|\) là hệ số thay đổi thể tích bậc nhất quanh điểm, còn dấu định thức phản ánh định hướng của ánh xạ tuyến tính cục bộ.

Một ví dụ là tọa độ cực:

\[
F(r,\theta)=\begin{pmatrix}r\cos\theta\\r\sin\theta\end{pmatrix}.
\]

Jacobian:

\[
J_F(r,\theta)=\begin{pmatrix}
\cos\theta&-r\sin\theta\\
\sin\theta&r\cos\theta
\end{pmatrix},
\qquad
\det J_F(r,\theta)=r.
\]

Với \(r>0\), một ô nhỏ theo \((r,\theta)\) có diện tích ảnh bậc nhất \(r\,dr\,d\theta\). Đây là nguồn gốc hệ số \(r\) trong công thức đổi biến tích phân cực.

Để dùng một công thức đổi biến trên cả miền, cần quản lý tính một-một hoặc số lần phủ, miền tham số và những giả thiết trơn phù hợp. Góc có tính chu kỳ, và tại \(r=0\) mọi góc cùng cho một điểm, Jacobian suy biến.

Định thức không đo mọi khía cạnh độ nhạy. Ma trận \(\operatorname{diag}(10^6,10^{-6})\) có định thức 1 nhưng kéo giãn mạnh theo một hướng, co mạnh theo hướng kia. Muốn phân tích độ lớn tác động theo hướng phải xét chuẩn hoặc các giá trị kỳ dị, không chỉ tích của chúng.

## 15. Gradient, Jacobian và Hessian

Ba khái niệm liên quan nhưng có kích thước và đối tượng khác nhau:

| Đối tượng | Ánh xạ ban đầu | Dạng đạo hàm |
|---|---|---|
| Gradient \(\nabla f\) | \(f:\mathbb R^n\to\mathbb R\) | Vectơ cột \(n\times1\) |
| Jacobian \(J_F\) | \(F:\mathbb R^n\to\mathbb R^m\) | Ma trận \(m\times n\) |
| Hessian \(H_f\) | Hàm vô hướng có đạo hàm cấp hai | Ma trận \(n\times n\) |

Với quy ước đang dùng:

\[
J_f=\nabla f^{\mathsf T}.
\]

Hessian có thể được xem là Jacobian của ánh xạ gradient:

\[
H_f=J_{\nabla f}.
\]

Nếu \(f\) thuộc lớp \(C^2\), Hessian đối xứng nhờ các đạo hàm hỗn hợp bằng nhau. Một Jacobian vuông của ánh xạ tổng quát không tự đối xứng.

Ví dụ \(F(x,y)=(y,0)^{\mathsf T}\) có Jacobian \(\begin{pmatrix}0&1\\0&0\end{pmatrix}\), không đối xứng. Không được chuyển các tính chất phổ của Hessian đối xứng sang mọi ma trận Jacobian chỉ vì cùng có kích thước vuông.

## 16. Các đạo hàm riêng tồn tại vẫn cần kiểm tra khả vi

Xét hàm vô hướng:

\[
h(x,y)=\begin{cases}
\dfrac{xy}{x^2+y^2},&(x,y)\ne(0,0),\\
0,&(x,y)=(0,0).
\end{cases}
\]

Hai đạo hàm riêng tại gốc đều bằng 0 vì hàm bằng 0 trên các trục. Nhưng theo \(y=x\), giá trị bằng \(1/2\), nên hàm không liên tục tại gốc và không khả vi ở đó.

Nếu lập ánh xạ \(F(x,y)=(h(x,y),x)^{\mathsf T}\), bảng các đạo hàm riêng tại gốc là:

\[
\begin{pmatrix}0&0\\1&0\end{pmatrix}.
\]

Bảng đó không cung cấp xấp xỉ tuyến tính hợp lệ của toàn ánh xạ tại gốc. Thành phần đầu vẫn không liên tục.

Do đó khi gọi một bảng đạo hàm riêng là Jacobian, cần hiểu rõ đang chỉ nói các phần tử đã tồn tại hay đang dùng nó làm đạo hàm toàn phần. Các kết luận về xấp xỉ, quy tắc dây chuyền và nghịch đảo cần đúng giả thiết khả vi tương ứng.

## 17. Thang đo, đơn vị và Jacobian theo tọa độ mới

Phần tử \(\partial f_i/\partial x_j\) có đơn vị đầu ra thứ \(i\) chia cho đơn vị đầu vào thứ \(j\). Nếu các tọa độ dùng những thang khác nhau, độ lớn số học giữa các phần tử không tự so sánh được như cùng một loại đại lượng.

Với phép đổi đầu vào:

\[
x=\mu+Sz,
\qquad\widetilde F(z)=F(\mu+Sz),
\]

ta có:

\[
J_{\widetilde F}(z)=J_F(x)S.
\]

Nếu còn đổi thang đầu ra bằng \(\widetilde y=T^{-1}(F(x)-\nu)\), với \(S,T\) là các ma trận khả nghịch cố định, thì Jacobian mới là:

\[
\boxed{J_{\widetilde F}=T^{-1}J_FS.}
\]

Vì vậy chuẩn ma trận và độ khuếch đại số học phụ thuộc cách đo đầu vào lẫn đầu ra. Cần chọn thang có ý nghĩa trước khi kết luận một hướng nhạy hơn chỉ từ độ lớn các con số.

Một sự đổi tọa độ khả nghịch không thay bản chất ánh xạ nếu công thức và miền được chuyển nhất quán. Nhưng khi vẫn dùng chuẩn Euclid không đổi trên các con số mới, tiêu chí tối đa hóa thay đổi đã có một hình học khác.

## 18. Java: lập Jacobian và áp dụng lên một biến thiên

Đoạn mã sau dùng đúng quy ước hàng là đầu ra, cột là đầu vào cho ví dụ xuyên suốt:

```java
import java.util.Arrays;

public class JacobianExample {
    static double[] evaluate(double x, double y) {
        return new double[]{x * x + y, x * y, Math.sin(y)};
    }

    static double[][] jacobian(double x, double y) {
        return new double[][]{
            {2.0 * x, 1.0},
            {y, x},
            {0.0, Math.cos(y)}
        };
    }

    static double[] apply(double[][] matrix, double[] direction) {
        double[] result = new double[matrix.length];
        for (int i = 0; i < matrix.length; i++) {
            if (matrix[i].length != direction.length) {
                throw new IllegalArgumentException(
                    "Matrix columns must match input dimension"
                );
            }
            for (int j = 0; j < direction.length; j++) {
                result[i] += matrix[i][j] * direction[j];
            }
        }
        return result;
    }

    public static void main(String[] args) {
        double x = 1.0;
        double y = 0.0;
        double[] h = {0.01, -0.02};

        double[] base = evaluate(x, y);
        double[][] j = jacobian(x, y);
        double[] predictedChange = apply(j, h);
        double[] prediction = new double[base.length];
        for (int i = 0; i < base.length; i++) {
            prediction[i] = base[i] + predictedChange[i];
        }
        double[] actual = evaluate(x + h[0], y + h[1]);

        System.out.println(Arrays.deepToString(j));
        // [[2.0, 1.0], [0.0, 1.0], [0.0, 1.0]]
        System.out.println(Arrays.toString(prediction));
        // Gan [1.0, -0.02, -0.02]
        System.out.println(Arrays.toString(actual));
        // Gan [1.0001, -0.0202, -0.01999866669333308]
    }
}
```

Ví dụ giả sử các mảng và hàng khác `null`, đầu vào hữu hạn và các phép tính nằm trong miền biểu diễn phù hợp. Nó kiểm tra kích thước cho phép nhân, nhưng không phải một thư viện ma trận có đầy đủ xử lý dữ liệu không hợp lệ.

Sự khác nhau giữa `prediction` và `actual` là tổng của sai số tuyến tính hóa và sai số số học máy. Giảm độ lớn \(h\) giúp quan sát bậc phần dư trong một vùng phù hợp, nhưng nếu \(h\) quá nhỏ, làm tròn có thể che mất tín hiệu.

Kết quả mã cũng minh họa một kiểm tra quan trọng: vectơ biến thiên có hai tọa độ, còn dự đoán thay đổi có ba tọa độ. Đảo hàng và cột có thể làm phép nhân không hợp lệ hoặc tạo một phép truyền khác với mục tiêu.

## 19. Không phải lúc nào cũng cần dựng toàn bộ Jacobian

Hai thao tác thường gặp là:

\[
\operatorname{JVP}(u)=J_F(a)u,
\qquad
\operatorname{VJP}(v)=J_F(a)^{\mathsf T}v.
\]

JVP đưa một hướng đầu vào sang một biến thiên đầu ra. VJP đưa một vectơ trọng số độ nhạy đầu ra về độ nhạy đầu vào. Với \(v\) cố định, VJP là gradient của hàm vô hướng \(x\mapsto v^{\mathsf T}F(x)\) tại điểm đó.

Vi phân tự động chế độ thuận có thể truyền một hướng cùng các giá trị để tính JVP. Chế độ ngược có thể truyền độ nhạy của một mục tiêu vô hướng từ đầu ra về đầu vào để tính VJP, mà không cần xuất mọi phần tử Jacobian.

Dựng Jacobian tường minh có thể thực hiện bằng JVP trên các vectơ đơn vị đầu vào để lấy từng cột, hoặc VJP trên các vectơ đơn vị đầu ra để lấy từng hàng. Số chiều đầu vào, đầu ra và cấu trúc phép tính quyết định lựa chọn nào có lợi.

Nếu chỉ cần \(J^{\mathsf T}r\) cho một gradient mất mát, việc dựng một ma trận \(m\times n\) rồi nhân có thể tạo dữ liệu trung gian không cần thiết. Mặt khác, nếu thực sự cần mọi phần tử đầu ra của Jacobian, không thể bỏ qua chi phí xuất \(mn\) giá trị trong trường hợp đặc.

Vi phân tự động vẫn chịu giới hạn số học và cần xử lý đúng các phép toán không trơn hoặc nhánh điều kiện. Nó tính đạo hàm qua cấu trúc phép tính thích hợp, không tự chứng minh ánh xạ có đạo hàm tại mọi điểm.

## 20. Sai phân và kiểm tra phần dư tuyến tính hóa

Có thể ước lượng cột thứ \(j\) bằng:

\[
[J_F(a)]_{\cdot j}
\approx\frac{F(a+he_j)-F(a-he_j)}{2h},
\]

khi các điểm thuộc miền và hàm đủ trơn. Với \(n\) cột, cách trực tiếp này dùng khoảng \(2n\) lần đánh giá \(F\).

Nếu chỉ kiểm tra một tích JVP, có thể đối chiếu:

\[
J_F(a)u
\quad\text{với}\quad
\frac{F(a+hu)-F(a-hu)}{2h}.
\]

Một kiểm tra khác dựa trực tiếp vào định nghĩa khả vi:

\[
E(h)=\|F(a+h)-F(a)-J_F(a)h\|_2.
\]

Với Jacobian đúng và ánh xạ khả vi, \(E(h)/\|h\|_2\to0\). Nếu các đạo hàm cấp hai được kiểm soát trong lân cận, thường có thể chứng minh cận \(E(h)\le C\|h\|_2^2\) thích hợp.

Thử một số điểm và hướng giúp phát hiện lỗi dấu, chỉ số hoặc điểm đánh giá, nhưng không chứng minh định nghĩa theo mọi hướng. Một Jacobian sai có thể tình cờ đúng trên một hướng thử nằm trong không gian không của sai lệch ma trận.

Ngoài ra, sai phân đối xứng có thể cho kết quả hữu hạn ngay tại điểm không khả vi. Cần kiểm tra mô hình và giả thiết trơn trước khi diễn giải phép đối chiếu như bằng chứng về đạo hàm.

## 21. Chi phí, tính thưa và cấu trúc khối

Lưu một Jacobian đặc \(m\times n\) cần \(mn\) giá trị. Khi ma trận đã có, tính \(Ju\) hoặc \(J^{\mathsf T}v\) bằng các vòng lặp thông thường có thời gian \(O(mn)\).

Nếu đầu ra thứ \(i\) chỉ phụ thuộc một số ít đầu vào, hàng thứ \(i\) có nhiều phần tử 0 do cấu trúc. Có thể lưu hoặc tính Jacobian thưa, nhưng phải phân biệt số 0 do quan hệ mô hình với một giá trị đạo hàm tình cờ bằng 0 tại điểm đang xét.

Một chương trình chia thành các khối đầu vào và đầu ra tạo Jacobian khối. Những khối 0 thể hiện không có phụ thuộc trực tiếp bậc nhất theo nhóm, còn quy tắc dây chuyền tương ứng với nhân các ma trận khối tương thích.

Tích các Jacobian thưa có thể đặc hơn, và các đường phụ thuộc gián tiếp có thể xuất hiện sau hợp thành. Vì vậy không thể kết luận một mạng tính toán thưa ở từng bước luôn có Jacobian tổng thể cùng mức thưa.

Trong trường hợp dùng JVP hoặc VJP trực tiếp, chi phí còn phụ thuộc đồ thị phép tính, khả năng tái sử dụng và lượng thông tin trung gian phải lưu. Kích thước Jacobian mô tả một giới hạn đầu ra khi cần toàn ma trận, không tự xác định chi phí của mọi cách áp dụng đạo hàm.

## 22. Quy trình phân tích và những nhầm lẫn cần tránh

Có thể thực hiện theo các bước:

1. Ghi miền, số chiều đầu vào và số thành phần đầu ra.
2. Cố định thứ tự tọa độ và quy ước vectơ cột.
3. Tính từng đạo hàm riêng theo đúng cặp đầu ra–đầu vào.
4. Kiểm tra khả vi trước khi dùng ma trận như xấp xỉ tuyến tính toàn phần.
5. Khi hợp thành, kiểm tra điểm đánh giá và kích thước từng thừa số.
6. Xác định cần ma trận đầy đủ, JVP, VJP hay một mục tiêu vô hướng cụ thể.
7. Kiểm tra phần dư và độ nhạy theo thang đo phù hợp.

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Jacobian phải vuông | Ánh xạ \(n\) đầu vào, \(m\) đầu ra có Jacobian \(m\times n\) |
| Mỗi cột là gradient của một đầu ra | Mỗi hàng là chuyển vị gradient của một đầu ra |
| Có các đạo hàm riêng là đủ cho mọi xấp xỉ | Cần khả vi toàn phần để dùng định nghĩa tuyến tính hóa |
| Có thể đảo thứ tự Jacobian trong dây chuyền | Thứ tự theo phép hợp thành và kích thước là bắt buộc |
| Jacobian và định thức Jacobian là cùng một đối tượng | Một bên là ma trận; định thức chỉ có cho trường hợp vuông |
| Hướng trong không gian không không đổi đầu ra chính xác | Nó chỉ không đổi ở bậc nhất |
| Định thức khác 0 mọi nơi bảo đảm nghịch đảo toàn cục | Định lý hàm ngược cho kết luận cục bộ |
| Nhiều đầu ra có một hướng tăng chung mặc định | Phải nêu tiêu chí vô hướng hoặc độ lớn thay đổi |
| Mọi bài toán phải dựng toàn Jacobian | Có thể chỉ cần JVP hoặc VJP |

## 23. Bài tập tự kiểm tra

### Bài 1: kích thước

Một ánh xạ nhận 5 đầu vào và trả 2 đầu ra có Jacobian cỡ nào? Vectơ \(Ju\), \(J^{\mathsf T}v\) nằm trong những không gian nào?

**Gợi ý lời giải:** Jacobian \(2\times5\); với \(u\in\mathbb R^5\), \(Ju\in\mathbb R^2\); với \(v\in\mathbb R^2\), \(J^{\mathsf T}v\in\mathbb R^5\).

### Bài 2: tính Jacobian

Với \(F(x,y)=(x^2+y,xy,\sin y)^{\mathsf T}\), tính Jacobian tại \((1,0)\).

**Gợi ý lời giải:** \(J_F(1,0)=\begin{pmatrix}2&1\\0&1\\0&1\end{pmatrix}\). Hàng tương ứng các đầu ra theo đúng thứ tự đã khai báo.

### Bài 3: áp dụng lên biến thiên

Dùng Jacobian trên để dự đoán thay đổi khi \(h=(0{,}01,-0{,}02)^{\mathsf T}\).

**Gợi ý lời giải:** \(Jh=(0,-0{,}02,-0{,}02)^{\mathsf T}\). Cộng với \(F(1,0)\) cho dự đoán \((1,-0{,}02,-0{,}02)^{\mathsf T}\).

### Bài 4: quy tắc dây chuyền

Nếu \(F:\mathbb R^2\to\mathbb R^3\), \(G:\mathbb R^3\to\mathbb R^4\), hãy viết Jacobian hàm hợp và kích thước.

**Gợi ý lời giải:** \(J_{G\circ F}(a)=J_G(F(a))J_F(a)\), kích thước \((4\times3)(3\times2)=4\times2\).

### Bài 5: mục tiêu vô hướng

Với \(L(x)=\tfrac12\|F(x)-b\|_2^2\), viết gradient theo \(x\).

**Gợi ý lời giải:** \(\nabla L=J_F^{\mathsf T}(F-b)\). Kiểm tra tích đưa một vectơ \(m\) chiều về vectơ \(n\) chiều.

### Bài 6: không gian không

Với \(F(x,y)=(x,y^2)^{\mathsf T}\), hướng \((0,1)\) nằm trong không gian không Jacobian tại gốc. Đầu ra có giữ nguyên khi đi theo hướng đó không?

**Gợi ý lời giải:** Không. Thay đổi bằng \((0,t^2)^{\mathsf T}\), chỉ mất hạng bậc nhất chứ không mất mọi bậc.

### Bài 7: nghịch đảo cục bộ

Điều kiện \(F\in C^1\) và \(\det J_F(a)\ne0\) cho phép kết luận gì? Nó có tự bảo đảm một-một trên cả miền không?

**Gợi ý lời giải:** Có nghịch đảo khả vi trong các lân cận thích hợp quanh \(a\), \(F(a)\). Không tự bảo đảm toàn cục; ánh xạ \((e^x\cos y,e^x\sin y)\) lặp lại khi tăng \(y\) thêm \(2\pi\).

### Bài 8: tọa độ cực

Tính định thức Jacobian của \((r,\theta)\mapsto(r\cos\theta,r\sin\theta)\). Điểm \(r=0\) có gì đặc biệt?

**Gợi ý lời giải:** Định thức bằng \(r\). Tại \(r=0\), mọi góc cùng cho gốc và Jacobian suy biến; không thể dùng định lý hàm ngược tại đó.

### Bài 9: cần toàn ma trận không?

Nếu chỉ cần gradient của \(v^{\mathsf T}F(x)\) với \(v\) cố định, có bắt buộc dựng mọi phần tử \(J_F\) không?

**Gợi ý lời giải:** Không. Mục tiêu là VJP \(J_F^{\mathsf T}v\), có thể tính trực tiếp qua một phương pháp phù hợp với đồ thị phép tính.

## 24. Những điểm cần ghi nhớ

Jacobian của ánh xạ \(\mathbb R^n\to\mathbb R^m\) là ma trận \(m\times n\), với hàng theo đầu ra và cột theo đầu vào. Khi ánh xạ khả vi, nó biến một thay đổi đầu vào thành dự đoán thay đổi đầu ra bậc nhất.

Quy tắc dây chuyền là phép nhân Jacobian theo đúng thứ tự và đúng điểm đánh giá. Tích \(Ju\) truyền biến thiên về phía đầu ra, còn \(J^{\mathsf T}v\) truyền độ nhạy của một mục tiêu về phía đầu vào.

Hạng, giá trị kỳ dị và định thức trong trường hợp vuông cung cấp các thông tin hình học khác nhau. Mọi kết luận phải giữ rõ giả thiết khả vi, phạm vi cục bộ, thang đo và mục tiêu, đồng thời cân nhắc có thực sự cần dựng toàn bộ ma trận hay chỉ cần áp dụng nó lên một vectơ.
