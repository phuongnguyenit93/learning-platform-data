# Tích phân suy rộng và điều kiện hội tụ

Một tích phân có thể trải trên một khoảng vô hạn hoặc gặp hàm tăng không bị chặn gần một điểm. Khi đó, không thể áp dụng định nghĩa tích phân thông thường trên một đoạn hữu hạn rồi coi kết quả tự động có nghĩa. Cần thay bài toán bằng những tích phân hữu hạn và kiểm tra giới hạn của chúng.

Tích phân suy rộng cung cấp khuôn khổ này. Vấn đề đầu tiên là **hội tụ hay phân kỳ**; chỉ sau đó mới nói đến giá trị hoặc xấp xỉ số. Bài học xây dựng các định nghĩa, tiêu chuẩn so sánh, hội tụ tuyệt đối và có điều kiện, rồi nối chúng với việc khống chế phần đuôi trong tính toán.

## 1. Hai nguồn gây suy rộng

Trong tích phân Riemann thông thường trên đoạn \([a,b]\), miền hữu hạn và hàm phải bị chặn cùng những điều kiện khả tích thích hợp. Tích phân suy rộng mở rộng tình huống bằng giới hạn khi:

- Một hoặc hai đầu mút của miền tiến ra vô cực.
- Hàm không bị chặn gần một đầu mút hoặc một điểm bên trong miền.

Ví dụ:

\[
\int_1^{\infty}\frac1{x^2}\,dx
\]

có miền vô hạn, còn:

\[
\int_0^1\frac1{\sqrt x}\,dx
\]

có hàm không bị chặn gần 0. Hai tích phân đều có thể hội tụ dù các nguyên nhân suy rộng khác nhau.

Một điểm không được định nghĩa nhưng có thể mở rộng thành hàm bị chặn khả tích không nhất thiết tạo ra vấn đề hội tụ thực sự. Cần xem hành vi gần điểm đó, không chỉ nhìn việc công thức có thiếu một giá trị.

Trong bài này, giả sử các hàm khả tích trên mọi đoạn đóng hữu hạn nằm tránh những điểm suy rộng. Như vậy mọi tích phân cắt ngắn được dùng trong định nghĩa đều có nghĩa.

## 2. Miền kéo dài tới vô cực

Định nghĩa:

\[
\boxed{
\int_a^{\infty}f(x)\,dx
=\lim_{R\to\infty}\int_a^R f(x)\,dx,
}
\]

nếu giới hạn bên phải tồn tại và hữu hạn. Khi đó tích phân hội tụ. Nếu không có giới hạn hữu hạn, tích phân phân kỳ.

Tương tự:

\[
\int_{-\infty}^{b}f(x)\,dx
=\lim_{L\to-\infty}\int_L^b f(x)\,dx.
\]

Ký hiệu vô cực là mô tả một quá trình giới hạn, không phải một số để thay trực tiếp vào mọi nguyên hàm. Có thể dùng nguyên hàm để tính tích phân cắt ngắn, nhưng vẫn phải lấy giới hạn hợp lệ.

Ví dụ:

\[
\int_1^R\frac1{x^2}\,dx=1-\frac1R\to1.
\]

Vì vậy tích phân hội tụ và bằng 1. Trong khi:

\[
\int_1^R\frac1x\,dx=\ln R\to+\infty,
\]

nên tích phân \(\int_1^{\infty}1/x\,dx\) phân kỳ, dù hàm dưới dấu tích phân tiến về 0.

## 3. Hàm không bị chặn tại đầu mút

Nếu hàm có vấn đề ở đầu trái \(a\), định nghĩa:

\[
\boxed{
\int_a^b f(x)\,dx
=\lim_{\varepsilon\to0^+}
\int_{a+\varepsilon}^b f(x)\,dx,
}
\]

khi giới hạn hữu hạn. Với đầu phải \(b\), dùng \(\int_a^{b-\varepsilon}f\).

Ví dụ:

\[
\int_\varepsilon^1\frac1{\sqrt x}\,dx
=2-2\sqrt\varepsilon\to2.
\]

Do đó \(\int_0^1x^{-1/2}\,dx=2\). Việc hàm tăng không bị chặn không tự quyết định phân kỳ: cần xem mức tăng và độ hẹp của phần miền ở gần điểm đó.

Ngược lại:

\[
\int_\varepsilon^1\frac1x\,dx=-\ln\varepsilon\to+\infty,
\]

nên tích phân này phân kỳ.

Giá trị được gán riêng tại đúng đầu mút không khắc phục hay làm hỏng hành vi suy rộng. Điều quyết định là hàm ở các điểm tiến sát đầu mút.

## 4. Nhiều điểm suy rộng phải được kiểm tra riêng

Nếu có một điểm kỳ dị \(c\in(a,b)\), tách:

\[
\int_a^b f(x)\,dx
=\int_a^c f(x)\,dx+\int_c^b f(x)\,dx,
\]

nhưng tổng chỉ được định nghĩa theo nghĩa suy rộng thông thường khi **cả hai tích phân một phía đều hội tụ hữu hạn**.

Nếu cả hai đầu mút đều có vấn đề, chọn một điểm thường \(c\in(a,b)\) và xét riêng từng đầu. Với toàn trục thực:

\[
\int_{-\infty}^{\infty}f(x)\,dx
=\int_{-\infty}^{c}f(x)\,dx+
\int_c^{\infty}f(x)\,dx,
\]

cũng yêu cầu hai vế hữu hạn riêng biệt. Khi hội tụ, kết quả không phụ thuộc lựa chọn điểm chia thường \(c\).

Ví dụ \(f(x)=1/\sqrt{|x|}\) trên \([-1,1]\setminus\{0\}\) có hai tích phân một phía đều bằng 2, nên tổng bằng 4. Với \(f(x)=1/x\), tích phân bên trái phân kỳ về \(-\infty\), bên phải về \(+\infty\), nên không có tích phân suy rộng thông thường trên \([-1,1]\).

Không được cộng \(-\infty\) và \(+\infty\) rồi cho chúng triệt tiêu thành 0. Đây không phải phép cộng hai số thực hữu hạn.

## 5. Giá trị chính Cauchy không phải hội tụ thông thường

Một quá trình lấy giới hạn đối xứng có thể tạo ra giá trị dù các phần một phía không hội tụ. Chẳng hạn:

\[
\int_{-R}^{R}\frac{x}{1+x^2}\,dx=0
\]

với mọi \(R>0\), vì hàm lẻ. Nhưng:

\[
\int_0^R\frac{x}{1+x^2}\,dx
=\frac12\ln(1+R^2)\to+\infty.
\]

Tích phân trên toàn trục không hội tụ theo định nghĩa thông thường. Giới hạn đối xứng bằng 0 được gọi là một **giá trị chính Cauchy** theo quy ước đối xứng này.

Tương tự, với kỳ dị tại 0:

\[
\lim_{\varepsilon\to0^+}
\left(
\int_{-1}^{-\varepsilon}\frac1x\,dx
+\int_\varepsilon^1\frac1x\,dx
\right)=0,
\]

nhưng hai phần riêng đều phân kỳ. Nếu cắt hai phía theo tốc độ khác nhau, sự triệt tiêu có thể thay đổi.

Giá trị chính là một khái niệm riêng hữu ích trong những bài toán thích hợp. Khi câu hỏi yêu cầu tích phân suy rộng thông thường, tìm được giới hạn đối xứng chưa chứng minh hội tụ.

## 6. Hai phép thử lũy thừa cơ bản

### Ở vô cực

Với \(p\in\mathbb R\):

\[
\boxed{\int_1^{\infty}\frac1{x^p}\,dx
\text{ hội tụ khi và chỉ khi }p>1.}
\]

Nếu \(p\ne1\):

\[
\int_1^R x^{-p}\,dx
=\frac{R^{1-p}-1}{1-p}.
\]

Khi \(p>1\), \(R^{1-p}\to0\), cho giá trị \(1/(p-1)\). Khi \(p<1\), biểu thức tăng không bị chặn. Trường hợp \(p=1\) cho \(\ln R\), cũng phân kỳ.

### Gần 0

\[
\boxed{\int_0^1\frac1{x^p}\,dx
\text{ hội tụ khi và chỉ khi }p<1.}
\]

Khi \(p<1\), tích phân bằng \(1/(1-p)\). Khi \(p\ge1\), nó phân kỳ. Với một số \(p\), hàm còn có thể được mở rộng thành hàm thường tại 0; kết luận về giới hạn tích phân vẫn đúng.

Hai chiều điều kiện đối nhau vì đang xét hai vùng khác nhau. Một công thức \(x^{-p}\) không thể được phân loại mà không biết vấn đề nằm gần 0 hay ở vô cực.

Đặc biệt, \(\int_0^{\infty}x^{-p}\,dx\) không hội tụ với bất kỳ \(p\) thực nào: đầu 0 cần \(p<1\), đầu vô cực cần \(p>1\), không thể đồng thời thỏa.

## 7. So sánh trực tiếp cho hàm không âm

Giả sử từ một điểm \(A\) trở đi:

\[
0\le f(x)\le g(x).
\]

Khi đó:

- Nếu \(\int_A^{\infty}g\) hội tụ, \(\int_A^{\infty}f\) cũng hội tụ.
- Nếu \(\int_A^{\infty}f\) phân kỳ về \(+\infty\), \(\int_A^{\infty}g\) cũng phân kỳ.

Với hàm không âm, các tích phân cắt ngắn tăng không giảm theo điểm cắt. Trong trường hợp thứ nhất, chúng bị chặn trên bởi tích phân của \(g\), nên có giới hạn hữu hạn theo nguyên lý đơn điệu bị chặn.

So sánh chỉ cần đúng ở phần đuôi. Một đoạn đầu hữu hạn trên đó hàm khả tích không quyết định hội tụ ở vô cực. Quy tắc tương tự đúng gần một điểm kỳ dị, với bất đẳng thức trong một lân cận một phía thích hợp.

Ví dụ trên \(x\ge1\):

\[
0\le\frac1{x^2+1}\le\frac1{x^2},
\]

nên tích phân ở vô cực hội tụ. Còn:

\[
\frac1{x+1}\ge\frac1{2x},
\]

nên \(\int_1^{\infty}1/(x+1)\,dx\) phân kỳ.

So sánh với một tích phân phân kỳ ở phía trên không cho kết luận; so sánh với một tích phân hội tụ ở phía dưới cũng không đủ. Hướng bất đẳng thức là phần thiết yếu của tiêu chuẩn.

## 8. So sánh bằng giới hạn và tương đương cục bộ

Giả sử \(f,g>0\) ở phần miền đang xét và:

\[
\frac{f(x)}{g(x)}\to c,
\qquad0<c<\infty.
\]

Khi đó \(f\) cuối cùng bị kẹp giữa hai bội dương cố định của \(g\), chẳng hạn \((c/2)g\) và \((3c/2)g\). Hai tích phân cùng hội tụ hoặc cùng phân kỳ tại đầu mút đó.

Ví dụ khi \(x\to\infty\):

\[
\frac{(3x+1)/(x^3+2)}{1/x^2}
=\frac{3x^3+x^2}{x^3+2}\to3.
\]

Vì tích phân \(1/x^2\) hội tụ ở vô cực, tích phân của \((3x+1)/(x^3+2)\) cũng hội tụ ở đó.

Gần 0 từ bên phải:

\[
\frac{1/(\sqrt x(1+x))}{x^{-1/2}}=\frac1{1+x}\to1,
\]

nên tích phân gần 0 hội tụ.

Nếu tỉ số tiến về 0, chỉ suy ra một chiều hữu ích: \(g\) khả tích kéo theo \(f\) khả tích ở phần miền đó. Nếu \(g\) phân kỳ thì chưa đủ quyết định \(f\). Tương tự, tỉ số vô cực cần được đọc theo chiều so sánh phù hợp, không dùng kết luận hai chiều dành cho \(0<c<\infty\).

## 9. Hành vi gần từng điểm quyết định điều kiện tổng

Xét:

\[
I=\int_0^{\infty}\frac{dx}{\sqrt x(1+x)}.
\]

Tách tại 1. Gần 0, hàm tương đương \(x^{-1/2}\), nên phần đầu hội tụ. Khi \(x\to\infty\), hàm tương đương \(x^{-3/2}\), nên phần đuôi cũng hội tụ. Vì vậy toàn tích phân hội tụ.

Để tính giá trị, đặt \(x=t^2\) trên các đoạn cắt ngắn dương. Khi đó \(dx=2t\,dt\), và giới hạn cận tương ứng cho:

\[
I=2\int_0^{\infty}\frac{dt}{1+t^2}
=2\left[\arctan t\right]_0^{\infty}=\pi.
\]

Cách làm hợp lệ là đổi biến trên những tích phân hữu hạn rồi lấy giới hạn, giữ đúng ảnh của mỗi đầu mút. Không chỉ thay ký hiệu vô cực và kỳ dị một cách hình thức.

Ví dụ này cũng cho thấy một hàm có thể có hai tốc độ khác nhau tại hai đầu: \(x^{-1/2}\) ở gần 0 và \(x^{-3/2}\) ở vô cực. Chính sự thay đổi đó cho phép cả hai phần cùng hội tụ.

## 10. Tiêu chuẩn Cauchy cho tích phân suy rộng

Với tích phân ở vô cực, hội tụ tương đương với điều kiện:

\[
\boxed{
\forall\varepsilon>0\;\exists R_0\;
\forall v>u\ge R_0:
\left|\int_u^v f(x)\,dx\right|<\varepsilon.
}
\]

Điều kiện nói rằng mọi phần đuôi đủ xa có tổng đóng góp có dấu nhỏ. Nó là tiêu chuẩn Cauchy của hàm tích lũy \(F(R)=\int_a^R f\), và dùng tính đầy đủ của số thực.

Gần một đầu mút hữu hạn, điều kiện tương tự yêu cầu các tích phân trên mọi đoạn đủ gần điểm kỳ dị đều nhỏ.

Không đủ nếu chỉ thấy các giá trị \(F(R+1)-F(R)\) nhỏ trên một số đoạn độ dài 1. Nhiều đóng góp nhỏ có thể tích lũy thành vô hạn, như hàm \(1/x\). Điều kiện Cauchy cần kiểm soát mọi cặp mốc \(u,v\) đủ xa.

Tiêu chuẩn này còn giúp chứng minh hội tụ của hàm đổi dấu: sự triệt tiêu có thể làm tích phân có dấu trên mọi phần đuôi nhỏ, dù tích phân của trị tuyệt đối không nhỏ.

## 11. Hội tụ tuyệt đối và hội tụ có điều kiện

Tích phân \(\int_a^{\infty}f\) hội tụ tuyệt đối nếu:

\[
\int_a^{\infty}|f(x)|\,dx<\infty.
\]

Hội tụ tuyệt đối kéo theo hội tụ thông thường. Thật vậy:

\[
\left|\int_u^v f(x)\,dx\right|
\le\int_u^v|f(x)|\,dx,
\]

và phần đuôi bên phải nhỏ theo tiêu chuẩn Cauchy khi tích phân trị tuyệt đối hội tụ.

Nếu \(\int f\) hội tụ nhưng \(\int|f|\) phân kỳ, ta gọi là hội tụ có điều kiện. Sự triệt tiêu giữa các phần dương và âm là thiết yếu để tạo giới hạn.

Ví dụ:

\[
\int_1^{\infty}\frac{\sin x}{x^2}\,dx
\]

hội tụ tuyệt đối, vì \(|\sin x|/x^2\le1/x^2\). Với mẫu chỉ là \(x\), tình huống khác và cần dùng cấu trúc dao động.

Các định nghĩa tương tự áp dụng gần điểm kỳ dị hữu hạn. Khi có nhiều điểm suy rộng, phải kiểm tra từng phần theo định nghĩa đã tách, không dùng triệt tiêu giữa những đầu mút độc lập để thay cho hội tụ.

## 12. Ví dụ hội tụ có điều kiện: \(\sin x/x\)

Xét:

\[
\int_1^{\infty}\frac{\sin x}{x}\,dx.
\]

Tích phân từng phần trên \([1,R]\):

\[
\int_1^R\frac{\sin x}{x}\,dx
=-\frac{\cos R}{R}+\cos1
-\int_1^R\frac{\cos x}{x^2}\,dx.
\]

Hạng biên \(\cos R/R\to0\), còn tích phân cuối hội tụ tuyệt đối vì \(|\cos x|/x^2\le1/x^2\). Vậy tích phân ban đầu hội tụ.

Để xét trị tuyệt đối, lấy các đoạn:

\[
I_k=[k\pi+\pi/6,\ k\pi+5\pi/6],\qquad k\ge1.
\]

Trên mỗi đoạn, \(|\sin x|\ge1/2\), và \(x\le(k+1)\pi\). Do đó:

\[
\int_{I_k}\frac{|\sin x|}{x}\,dx
\ge\frac12\cdot\frac{2\pi/3}{(k+1)\pi}
=\frac1{3(k+1)}.
\]

Các đoạn không giao nhau và tổng các cận dưới là một bội của chuỗi điều hòa phân kỳ. Vì vậy \(\int_1^{\infty}|\sin x|/x\,dx\) phân kỳ.

Tích phân \(\sin x/x\) hội tụ có điều kiện. Việc biết hàm bị chặn hoặc tiến về 0 một mình không đủ cho kết luận; chứng minh đã dùng cả dao động lẫn biên độ giảm.

## 13. Một dạng tiêu chuẩn Dirichlet

Giả sử \(f\) liên tục trên các đoạn hữu hạn từ \(a\), và nguyên hàm tích lũy:

\[
F(t)=\int_a^t f(x)\,dx
\]

bị chặn về trị tuyệt đối bởi \(M\). Giả sử \(g\) không âm, khả vi liên tục, giảm không tăng và \(g(x)\to0\) khi \(x\to\infty\). Khi đó:

\[
\int_a^{\infty}f(x)g(x)\,dx
\]

hội tụ.

Trên \([u,v]\), tích phân từng phần cho:

\[
\int_u^v fg=[Fg]_u^v-\int_u^v Fg'.
\]

Vì \(g'\le0\):

\[
\begin{aligned}
\left|\int_u^v fg\right|
&\le M(g(v)+g(u))+M\int_u^v(-g')\\
&=M(g(v)+g(u))+M(g(u)-g(v))\\
&=2Mg(u).
\end{aligned}
\]

Vế phải tiến về 0 khi \(u\to\infty\), độc lập với \(v>u\). Tiêu chuẩn Cauchy cho hội tụ.

Trường hợp \(f(x)=\sin x\), \(g(x)=1/x\) đáp ứng các giả thiết trên miền \([1,\infty)\). Tiêu chuẩn mô tả một nguyên lý: phần dao động có tổng tích lũy bị chặn, còn biên độ giảm về 0.

Không thể chỉ giữ điều kiện \(g\to0\) rồi bỏ mọi kiểm soát khác. Những biến thiên của biên độ hoặc của hàm dao động có thể phá vỡ lập luận; mỗi giả thiết phải được đối chiếu với bài toán cụ thể.

## 14. Kiểm tra một vài họ tích phân thường gặp

### Mũ giảm

Với \(\alpha>0\):

\[
\int_0^{\infty}e^{-\alpha x}\,dx=\frac1\alpha.
\]

Hàm mũ giảm tạo một phần đuôi hội tụ. Nếu \(\alpha=0\), hàm bằng 1 và tích phân phân kỳ; nếu \(\alpha<0\), hàm tăng mũ và cũng phân kỳ.

### Logarit tại 0

Trên \((0,1]\), \(|\ln x|=-\ln x\). Tính trên đoạn cắt ngắn:

\[
\int_\varepsilon^1-\ln x\,dx
=1+\varepsilon\ln\varepsilon-\varepsilon\to1.
\]

Vì \(\varepsilon\ln\varepsilon\to0\), tích phân hội tụ dù \(|\ln x|\) không bị chặn tại 0.

### Logarit ở ngưỡng lũy thừa

Với \(q\in\mathbb R\):

\[
\int_e^{\infty}\frac{dx}{x(\ln x)^q}.
\]

Đặt \(u=\ln x\), \(du=dx/x\), được:

\[
\int_1^{\infty}\frac{du}{u^q}.
\]

Do đó tích phân hội tụ khi và chỉ khi \(q>1\). Dù có thêm một thừa số logarit ở mẫu, vẫn cần xét chính xác số mũ; câu nói “mẫu lớn hơn \(x\)” chưa đủ chứng minh hội tụ.

## 15. Hàm tiến về 0 chưa đủ, và cũng không luôn là điều kiện cần

Hàm \(1/x\to0\) nhưng tích phân ở vô cực phân kỳ. Vì vậy giới hạn đầu ra bằng 0 không phải điều kiện đủ.

Ngược lại, với một hàm liên tục không âm tổng quát, hội tụ của tích phân cũng không bắt buộc giá trị hàm phải tiến về 0. Có thể dựng những đỉnh tam giác ngày càng hẹp, cao bằng 1, đặt quanh các số nguyên \(n\ge2\).

Chọn nửa bề rộng \(\delta_n=2^{-n-2}\), và đặt:

\[
f(x)=\sum_{n=2}^{\infty}
\max\left(1-\frac{|x-n|}{\delta_n},0\right).
\]

Các đỉnh có miền đỡ rời nhau và trên mỗi đoạn hữu hạn chỉ có hữu hạn đỉnh, nên hàm liên tục. Diện tích đỉnh thứ \(n\) bằng \(\delta_n\), vì đáy dài \(2\delta_n\), cao 1. Tổng diện tích:

\[
\sum_{n=2}^{\infty}\delta_n<\infty.
\]

Tích phân hội tụ, nhưng \(f(n)=1\) với mọi \(n\ge2\), còn giữa các đỉnh có giá trị 0. Hàm không tiến về 0.

Nếu thêm điều kiện như không âm và giảm không tăng trên phần đuôi, hội tụ sẽ buộc hàm tiến về 0: giới hạn đơn điệu tồn tại, và nếu giới hạn dương thì diện tích đuôi không thể hữu hạn. Những điều kiện bổ sung thay đổi kết luận; cần tránh dùng một quy tắc của lớp hàm hẹp cho mọi hàm.

## 16. Cận phần đuôi cho tính toán gần đúng

Nếu tích phân hội tụ, cắt miền tại \(R\) tạo sai số:

\[
E_{\mathrm{tail}}(R)=\int_R^{\infty}f(x)\,dx.
\]

Với hội tụ tuyệt đối:

\[
|E_{\mathrm{tail}}(R)|\le\int_R^{\infty}|f(x)|\,dx.
\]

Một số cận cụ thể:

\[
\int_R^{\infty}x^{-p}\,dx
=\frac{R^{1-p}}{p-1},\qquad p>1,
\]

\[
\int_R^{\infty}e^{-\alpha x}\,dx
=\frac{e^{-\alpha R}}\alpha,\qquad\alpha>0.
\]

Muốn đuôi mũ không vượt \(\varepsilon\), có thể chọn \(R\) đủ lớn theo bất đẳng thức \(e^{-\alpha R}/\alpha\le\varepsilon\), thay vì dùng một mốc cố định không liên quan dung sai.

Gần điểm kỳ dị 0, cắt bỏ đoạn \((0,\varepsilon)\) với \(p<1\) gây sai số:

\[
\int_0^{\varepsilon}x^{-p}\,dx
=\frac{\varepsilon^{1-p}}{1-p}.
\]

Khi \(p\) gần 1 từ dưới, phần bỏ đi giảm rất chậm. Một điểm cắt nhìn có vẻ rất nhỏ vẫn có thể bỏ sót lượng tích phân đáng kể.

Với tích phân có điều kiện, cận bằng trị tuyệt đối có thể không hữu hạn. Tuy vậy, tích phân từng phần cho \(\sin x/x\):

\[
\left|\int_R^{\infty}\frac{\sin x}{x}\,dx\right|
\le\frac1R+\int_R^{\infty}\frac{dx}{x^2}
=\frac2R.
\]

Sự triệt tiêu phải được đưa vào phân tích để có cận đuôi hữu ích.

## 17. Đổi biến có thể chuyển loại suy rộng

Với miền vô hạn, một phép đổi biến có thể đưa bài toán về một khoảng hữu hạn nhưng tạo kỳ dị ở đầu mút. Chẳng hạn đặt:

\[
x=\frac{t}{1-t},\qquad0\le t<1.
\]

Khi \(x\to\infty\), \(t\to1^-\), và:

\[
dx=\frac{dt}{(1-t)^2}.
\]

Vì vậy, khi được thực hiện trên các đoạn cắt ngắn rồi lấy giới hạn:

\[
\int_0^{\infty}f(x)\,dx
=\int_0^1 f\left(\frac{t}{1-t}\right)\frac{dt}{(1-t)^2}.
\]

Miền hữu hạn không có nghĩa vấn đề hội tụ đã biến mất. Hàm mới có thể tăng không bị chặn hoặc biến thiên nhanh gần 1; phải xét cả hệ số Jacobian \((1-t)^{-2}\).

Đối với kỳ dị \(x^{-1/2}\) tại 0, phép đặt \(x=t^2\) có thể triệt tiêu hệ số suy rộng khi nhân với \(dx=2t\,dt\). Một phép đổi biến phù hợp giúp tính số thuận lợi hơn, nhưng tính hợp lệ vẫn dựa trên các giới hạn của tích phân cắt ngắn.

Không được bỏ hệ số \(dx/dt\), đổi sai cận hoặc tích phân trực tiếp qua một điểm mà hàm biến đổi chưa được xác định mà không phân tích trước.

## 18. Java: tách sai số cắt miền và sai số rời rạc

Xét tích phân:

\[
I=\int_0^{\infty}e^{-x}\,dx=1.
\]

Cắt tại \(R=10\), rồi dùng hình thang ghép trên \([0,R]\) với \(N=10\,000\) khoảng con. Phần đuôi là \(e^{-10}\). Với \(f''(x)=e^{-x}\le1\), cận sai số hình thang trong số học chính xác là:

\[
E_{\mathrm{quad}}\le\frac{R^3}{12N^2}.
\]

Đoạn mã sau minh họa hai thành phần đó:

```java
public class ImproperIntegralExample {
    static double finiteTrapezoid(double right, int intervals) {
        if (!Double.isFinite(right) || right <= 0.0
                || intervals <= 0) {
            throw new IllegalArgumentException("Invalid interval setup");
        }
        double h = right / intervals;
        double sum = 0.5 * (1.0 + Math.exp(-right));
        for (int i = 1; i < intervals; i++) {
            sum += Math.exp(-(i * h));
        }
        return h * sum;
    }

    public static void main(String[] args) {
        double right = 10.0;
        int intervals = 10_000;
        double approximation = finiteTrapezoid(right, intervals);

        double tailBound = Math.exp(-right);
        double quadratureBound =
            right * right * right
            / (12.0 * intervals * (double) intervals);

        System.out.println("Approximation: " + approximation);
        System.out.println("Difference from 1: "
            + Math.abs(1.0 - approximation));
        System.out.println("Tail bound: " + tailBound);
        System.out.println("Quadrature bound: " + quadratureBound);
        System.out.println("Sum of mathematical bounds: "
            + (tailBound + quadratureBound));
    }
}
```

Về mặt toán học:

\[
|I-I_{R,N}|\le e^{-R}+\frac{R^3}{12N^2},
\]

trong đó \(I_{R,N}\) là công thức hình thang được đánh giá chính xác. Với các tham số trên, tổng cận nhỏ hơn \(4{,}7\cdot10^{-5}\).

Kết quả chương trình còn có sai số làm tròn, đánh giá hàm mũ và cộng dồn. Các cận được tính bằng `double` cũng không tự là các cận làm tròn hướng ra ngoài được chứng nhận. Ví dụ minh họa cách phân chia ngân sách sai số, chưa phải một bộ tích phân có chứng nhận chặt cho mọi nguồn sai số.

Tăng số khoảng con chỉ giảm phần sai số rời rạc trên \([0,R]\); nó không làm giảm phần đuôi bị bỏ nếu \(R\) giữ nguyên. Tăng \(R\) mà giữ nguyên \(N\) cũng làm bước lưới lớn hơn, nên hai lựa chọn cần được phối hợp.

## 19. Vì sao số gần đúng có thể tạo cảm giác hội tụ giả?

Một tích phân phân kỳ rất chậm có thể nhìn gần như ổn định trên những mốc hữu hạn. Với \(1/x\), đóng góp từ \([R,2R]\) luôn bằng \(\ln2\), dù giá trị hàm ở đầu đoạn tiến về 0. Mở rộng miền theo một lượng cố định nhỏ có thể che khuất lượng đóng góp tiếp tục xuất hiện khi xét các thang lớn hơn.

Hàm dao động có thể triệt tiêu mạnh trên những mốc lấy mẫu thuận lợi. Nếu chỉ chọn các điểm cắt đối xứng hoặc trùng chu kỳ, một tổng gần ổn định chưa bảo đảm hội tụ theo định nghĩa với mọi mốc đủ xa.

Một lưới quá thưa còn có thể bỏ qua các đỉnh hẹp hoặc mẫu dao động. Không thể dùng việc “không thấy đóng góp” trên các điểm mẫu để chứng minh phần miền đó không có diện tích đáng kể.

Với một kỳ dị bên trong đoạn, cần chia miền theo các giới hạn một phía trước khi tích phân số. Đánh giá qua kỳ dị bằng một lưới đối xứng có thể vô tình ước lượng giá trị chính thay vì tích phân suy rộng thông thường.

Phân tích hội tụ và cận đuôi cung cấp căn cứ để chọn miền và lưới. Các phép tính số hữu hạn có thể đối chiếu cài đặt nhưng không thay thế những điều kiện đó.

## 20. Một liên hệ xác suất và các đại lượng cần kiểm tra riêng

Một hàm không âm trên miền vô hạn có thể được chuẩn hóa thành mật độ xác suất chỉ khi tổng tích phân hữu hạn và dương. Ví dụ với \(\alpha>0\):

\[
p(x)=\alpha e^{-\alpha x},\qquad x\ge0
\]

có tích phân bằng 1.

Tuy nhiên chuẩn hóa hữu hạn không bảo đảm mọi mômen hữu hạn. Xét:

\[
p(x)=\frac1{x^2},\qquad x\ge1.
\]

Tích phân bằng 1 nên đây là một mật độ hợp lệ. Nhưng kỳ vọng:

\[
\int_1^{\infty}x p(x)\,dx
=\int_1^{\infty}\frac1x\,dx
\]

phân kỳ về \(+\infty\).

Mỗi đại lượng yêu cầu một tích phân riêng, với tốc độ đuôi sau khi nhân trọng số tương ứng. Việc một tích phân đã hội tụ không cho phép suy ra những tích phân khác cũng hội tụ.

Với kỳ vọng có dấu, hội tụ của tích phân trị tuyệt đối còn có vai trò quan trọng để định nghĩa một kỳ vọng hữu hạn theo cách thông thường. Không nên dùng một sự triệt tiêu đối xứng hình thức để báo một giá trị trung bình hữu hạn khi các phần dương và âm không được kiểm soát.

## 21. Quy trình phân loại và những nhầm lẫn cần tránh

Có thể đi theo các bước:

1. Xác định mọi đầu mút vô hạn và điểm hàm không bị chặn.
2. Tách miền để mỗi phần chỉ còn một đầu suy rộng cần kiểm tra.
3. Viết giới hạn định nghĩa, tránh cộng các giới hạn vô hạn không xác định.
4. Với hàm không âm, thử so sánh lũy thừa, so sánh trực tiếp hoặc tỉ số giới hạn.
5. Với hàm đổi dấu, xét hội tụ tuyệt đối trước; nếu không có, phân tích dao động bằng tích phân từng phần hoặc tiêu chuẩn thích hợp.
6. Chỉ sau khi xác định hội tụ, tính giá trị hoặc lập xấp xỉ kèm cận đuôi.
7. Tách sai số cắt miền, rời rạc và số học; giữ rõ tích phân thông thường hay giá trị chính.

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Hàm tiến về 0 thì tích phân ở vô cực hội tụ | \(1/x\) là phản ví dụ |
| Hàm tăng vô hạn tại đầu mút thì tích phân phân kỳ | \(x^{-1/2}\) gần 0 là phản ví dụ |
| Hai phía vô hạn trái dấu có thể triệt tiêu trong định nghĩa | Mỗi phần suy rộng phải hội tụ riêng |
| Hàm lẻ trên toàn trục luôn có tích phân bằng 0 | Có thể chỉ tồn tại giá trị chính đối xứng |
| So sánh với một hàm lớn hơn phân kỳ là đủ | Không có kết luận từ chiều đó |
| Hội tụ có dấu đồng nghĩa hội tụ tuyệt đối | \(\sin x/x\) là phản ví dụ |
| Đổi miền vô hạn thành hữu hạn loại bỏ mọi suy rộng | Có thể xuất hiện kỳ dị ở đầu mút mới |
| Tăng số điểm lưới xử lý được phần đuôi bị bỏ | Phần đuôi cần cận và mốc cắt riêng |
| Mật độ tích phân bằng 1 thì mọi kỳ vọng hữu hạn | Trọng số trong mỗi mômen có thể làm đuôi phân kỳ |

## 22. Bài tập tự kiểm tra

### Bài 1: phép thử lũy thừa

Phân loại \(\int_1^{\infty}x^{-3/2}\,dx\) và \(\int_0^1x^{-3/2}\,dx\).

**Gợi ý lời giải:** Tích phân ở vô cực hội tụ vì \(p=3/2>1\); gần 0 phân kỳ vì cần \(p<1\). Cùng hàm nhưng hai vùng có điều kiện khác nhau.

### Bài 2: so sánh

Chứng minh \(\int_1^{\infty}1/(x^2+1)\,dx\) hội tụ mà không cần tính nguyên hàm.

**Gợi ý lời giải:** Hàm không âm và không vượt \(1/x^2\), có tích phân hội tụ ở vô cực.

### Bài 3: hai điểm suy rộng

Vì sao \(\int_0^{\infty}1/(\sqrt x(1+x))\,dx\) hội tụ? Tính giá trị bằng phép đặt \(x=t^2\).

**Gợi ý lời giải:** Gần 0 tương đương \(x^{-1/2}\), ở vô cực tương đương \(x^{-3/2}\); cả hai phần hội tụ. Đổi biến cho \(2\int_0^{\infty}1/(1+t^2)\,dt=\pi\).

### Bài 4: đối xứng chưa đủ

Vì sao các tích phân \(\int_{-R}^{R}x/(1+x^2)\,dx=0\) không chứng minh tích phân trên toàn trục hội tụ?

**Gợi ý lời giải:** Từng phía phải hội tụ riêng. Phần từ 0 tới \(R\) bằng \(\tfrac12\ln(1+R^2)\), tăng không bị chặn. Giá trị 0 chỉ là giới hạn đối xứng theo nghĩa giá trị chính.

### Bài 5: hội tụ tuyệt đối hay có điều kiện?

Phân biệt \(\int_1^{\infty}\sin x/x^2\,dx\) và \(\int_1^{\infty}\sin x/x\,dx\).

**Gợi ý lời giải:** Tích phân thứ nhất hội tụ tuyệt đối nhờ so sánh \(1/x^2\). Tích phân thứ hai hội tụ nhờ dao động nhưng tích phân trị tuyệt đối phân kỳ, nên hội tụ có điều kiện.

### Bài 6: chọn mốc cắt

Muốn phần đuôi \(\int_R^{\infty}x^{-2}\,dx\) không vượt \(10^{-4}\), cần chọn \(R\) thế nào?

**Gợi ý lời giải:** Phần đuôi bằng \(1/R\), nên \(R\ge10^4\) là đủ. Đây mới là sai số cắt miền, chưa bao gồm sai số tích phân số trên phần còn lại.

### Bài 7: logarit tại ngưỡng

Tích phân \(\int_e^{\infty}1/[x(\ln x)^q]\,dx\) hội tụ với những \(q\) nào?

**Gợi ý lời giải:** Đặt \(u=\ln x\), thu được \(\int_1^{\infty}u^{-q}\,du\). Điều kiện là \(q>1\).

### Bài 8: chuẩn hóa và kỳ vọng

Hàm \(p(x)=1/x^2\) trên \([1,\infty)\) có tổng tích phân 1. Kỳ vọng của biến ngẫu nhiên có mật độ đó hữu hạn không?

**Gợi ý lời giải:** Không. Tích phân kỳ vọng là \(\int_1^{\infty}1/x\,dx\), phân kỳ về \(+\infty\).

### Bài 9: phân chia sai số số học

Nếu cận phần đuôi là \(E_T\), cận tích phân số hữu hạn trong số học chính xác là \(E_Q\), và cận làm tròn là \(E_F\), cận tổng đơn giản là gì?

**Gợi ý lời giải:** Bất đẳng thức tam giác cho \(E_T+E_Q+E_F\). Tăng số khoảng con chỉ tác động trực tiếp đến một phần của tổng, không tự làm mọi thành phần cùng giảm.

## 23. Những điểm cần ghi nhớ

Tích phân suy rộng được định nghĩa qua các giới hạn hữu hạn của những tích phân cắt ngắn. Với nhiều đầu mút hoặc kỳ dị, từng phần phải hội tụ riêng; giới hạn đối xứng có thể là giá trị chính chứ không phải hội tụ thông thường.

Các phép thử lũy thừa và so sánh xử lý nhiều hàm không âm; hội tụ tuyệt đối kéo theo hội tụ. Với hàm dao động, hội tụ có điều kiện cần khai thác sự triệt tiêu theo một chứng minh như tích phân từng phần hoặc Dirichlet.

Khi tính gần đúng, phải kiểm soát phần miền bị bỏ và sai số rời rạc riêng, rồi xét thêm sai số số học. Giá trị hàm nhỏ hoặc một bảng tổng có vẻ ổn định không tự chứng minh tích phân hội tụ.
