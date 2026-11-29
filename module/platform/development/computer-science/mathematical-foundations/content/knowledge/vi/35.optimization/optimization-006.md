# Ý nghĩa của tính lồi đối với nghiệm tối ưu

Một thuật toán tối ưu có thể tìm được một điểm mà không còn hướng cải thiện gần đó. Với một bài toán tổng quát, điểm ấy vẫn có thể kém hơn nhiều phương án ở xa. Tính lồi làm thay đổi kết luận: trong một bài toán tối thiểu hóa lồi, cực tiểu địa phương cũng là cực tiểu toàn cục.

Nhưng tính lồi không tự bảo đảm có nghiệm, không tự bảo đảm nghiệm duy nhất và không làm mọi thuật toán hội tụ với mọi tham số. Cần phân biệt vai trò của tính lồi, lồi nghiêm ngặt, lồi mạnh và các điều kiện tồn tại nghiệm.

Bài học giải thích những bảo đảm đó qua định nghĩa, chứng minh ngắn, điều kiện đạo hàm và các ví dụ trong bình phương tối thiểu. Mục tiêu là biết một tính chất hình học cho phép kết luận gì về nghiệm, thay vì chỉ nhận diện hình dạng đồ thị.

## 1. Bài toán lồi cần cả mục tiêu và miền khả thi

Xét:

\[
\boxed{\min_{\mathbf x\in\mathcal F}f(\mathbf x).}
\]

Một bài toán tối thiểu hóa lồi có:

1. Miền khả thi \(\mathcal F\) là tập lồi.
2. Hàm mục tiêu \(f\) lồi trên miền đang xét.

Tập \(\mathcal F\) lồi nếu với mọi \(\mathbf x,\mathbf y\in\mathcal F\) và \(0\le t\le1\):

\[
(1-t)\mathbf x+t\mathbf y\in\mathcal F.
\]

Nghĩa là đoạn thẳng nối hai phương án khả thi vẫn nằm trong miền khả thi.

Hàm \(f\) lồi nếu:

\[
\boxed{f((1-t)\mathbf x+t\mathbf y)
\le(1-t)f(\mathbf x)+tf(\mathbf y).}
\]

Giá trị tại một phương án pha trộn không lớn hơn trung bình có trọng số của hai giá trị đầu mút.

Với đồ thị một biến, đoạn dây nối hai điểm nằm trên hoặc trùng đồ thị. Đây là quy ước lồi theo nghĩa convex được dùng trong bài.

### 1.1. Cách nhận diện miền lồi trong mô hình

Một biểu diễn thường gặp là:

\[
g_i(\mathbf x)\le0,
\qquad A\mathbf x=\mathbf b,
\]

trong đó mỗi \(g_i\) lồi. Tập mức dưới của hàm lồi và tập nghiệm của đẳng thức affine đều lồi; giao của chúng cũng lồi.

Không thay “đẳng thức affine” bằng “đẳng thức của hàm lồi bất kỳ”. Ví dụ \(x^2+y^2=1\) là đường tròn, không là tập lồi; còn \(x^2+y^2\le1\) là hình tròn đặc, có tính lồi.

Tối đa hóa một hàm lõm trên miền lồi tương đương tối thiểu hóa hàm lồi đối dấu. Các bảo đảm trong bài áp dụng theo chiều tối thiểu hóa lồi đó, không áp dụng tự động cho tối đa hóa một hàm lồi.

## 2. Vì sao cực tiểu địa phương trở thành toàn cục?

Giả sử \(f\) và \(\mathcal F\) thỏa tính lồi, còn \(\mathbf x_*\) là cực tiểu địa phương tương đối với \(\mathcal F\).

Nếu \(\mathbf x_*\) chưa tối ưu toàn cục, sẽ có \(\mathbf y\in\mathcal F\) sao cho:

\[
f(\mathbf y)<f(\mathbf x_*).
\]

Trên đoạn khả thi:

\[
\mathbf x_t=(1-t)\mathbf x_*+t\mathbf y,
\qquad0<t<1,
\]

tính lồi cho:

\[
\begin{aligned}
f(\mathbf x_t)
&\le(1-t)f(\mathbf x_*)+tf(\mathbf y)\\
&<f(\mathbf x_*).
\end{aligned}
\]

Nhưng \(\mathbf x_t\to\mathbf x_*\) khi \(t\to0^+\). Có các điểm khả thi tốt hơn ở gần \(\mathbf x_*\) tùy ý, mâu thuẫn với cực tiểu địa phương.

Do đó:

\[
\boxed{\text{Cực tiểu địa phương của bài toán lồi}
\implies\text{cực tiểu toàn cục}.}
\]

Chứng minh chỉ dùng định nghĩa lồi, không đòi hỏi hàm phải khả vi. Vì vậy kết luận còn đúng với những hàm lồi có điểm gãy như giá trị tuyệt đối.

### 2.1. Ý nghĩa đối với tìm kiếm

Trong bài toán lồi, không có một cực tiểu địa phương kém hơn một cực tiểu toàn cục ở xa. Khi đã có chứng nhận đúng rằng một điểm là cực tiểu địa phương, không cần lo một đáy tốt hơn bị che sau một vùng tăng.

Điều này không có nghĩa một thuật toán bất kỳ luôn tìm được cực tiểu, hay mọi trạng thái dừng của phần mềm đã là một cực tiểu thật. Cần phân biệt tính chất của bài toán với tiêu chí dừng và bảo đảm của thuật toán.

## 3. Vì sao miền lồi cũng cần thiết?

Xét hàm lồi nghiêm ngặt:

\[
f(x)=x^2,
\]

nhưng giới hạn miền thành:

\[
\mathcal F=[-2,-1]\cup[2,3].
\]

Điểm \(x=2\) là cực tiểu địa phương tương đối với miền, vì gần nó chỉ có các điểm trong nhánh \([2,3]\), nơi hàm tăng.

Tuy nhiên:

\[
f(2)=4>f(-1)=1.
\]

Nó không là nghiệm toàn cục. Đoạn nối 2 tới -1 đi qua những điểm không khả thi, nên lập luận pha trộn ở phần trước không dùng được.

Vì vậy “mục tiêu lồi” chưa đủ để gọi toàn bộ bài toán là bài toán lồi. Cấu trúc miền phải được kiểm tra riêng.

Ngược lại, miền lồi cũng không bù được việc mục tiêu phi lồi. Các bảo đảm cần đúng cặp mục tiêu–miền đã phát biểu.

## 4. Nếu có nhiều nghiệm, tập nghiệm có hình dạng gì?

Giả sử bài toán lồi có hai nghiệm toàn cục \(\mathbf x_*,\mathbf y_*\), cùng giá trị \(f_*\). Với \(0\le t\le1\):

\[
f((1-t)\mathbf x_*+t\mathbf y_*)
\le(1-t)f_*+tf_*=f_*.
\]

Vì \(f_*\) đã là giá trị nhỏ nhất, dấu \(\le\) phải là dấu bằng. Toàn bộ đoạn nối hai nghiệm cũng gồm các nghiệm.

Do đó:

\[
\boxed{\text{Tập nghiệm tối ưu của bài toán lồi là tập lồi}.}
\]

Nếu hai điểm tối ưu khác nhau tồn tại, sẽ có cả một đoạn phương án cùng tốt. Tính lồi thông thường không loại bỏ các hướng phẳng.

### Ví dụ không duy nhất

\[
f(x,y)=x^2,
\qquad\mathcal F=\mathbb R^2.
\]

Mọi điểm \((0,y)\) đều đạt giá trị nhỏ nhất 0. Hàm lồi nhưng không có nghiệm duy nhất, vì mục tiêu hoàn toàn không phụ thuộc \(y\).

## 5. Lồi nghiêm ngặt cho nhiều nhất một nghiệm

Hàm **lồi nghiêm ngặt** trên một tập lồi nếu với \(\mathbf x\ne\mathbf y\), \(0<t<1\):

\[
\boxed{f((1-t)\mathbf x+t\mathbf y)
<(1-t)f(\mathbf x)+tf(\mathbf y).}
\]

Nếu hai nghiệm khác nhau cùng đạt \(f_*\), giá trị tại trung điểm sẽ nhỏ hơn \(f_*\), mâu thuẫn tối ưu. Vì vậy:

\[
\boxed{\text{Lồi nghiêm ngặt trên miền lồi}
\implies\text{có nhiều nhất một nghiệm tối ưu}.}
\]

Cụm “nhiều nhất một” là quan trọng. Nó bao gồm khả năng không có nghiệm nào.

### 5.1. Lồi nghiêm ngặt không tự bảo đảm tồn tại

Hàm \(f(x)=e^x\) lồi nghiêm ngặt trên \(\mathbb R\), nhưng:

\[
\inf_{x\in\mathbb R}e^x=0
\]

không đạt tại một số thực hữu hạn. Không có nghiệm tối ưu dù nếu có thì nó phải duy nhất.

Hàm \(f(x)=x^2\) trên miền lồi mở \((0,+\infty)\) cũng không đạt cận dưới 0.

### 5.2. Nghiệm duy nhất không đòi hỏi lồi nghiêm ngặt

Lồi nghiêm ngặt là điều kiện đủ, không phải điều kiện cần. Hàm \(f(x)=|x|\) có nghiệm duy nhất 0 trên \(\mathbb R\), nhưng không lồi nghiêm ngặt trên các đoạn nằm hoàn toàn ở một phía của 0 vì ở đó nó là hàm affine.

Cần tránh biến một điều kiện đủ thuận tiện thành một mô tả bắt buộc của mọi bài toán có nghiệm duy nhất.

## 6. Điều kiện bậc nhất tạo một cận dưới toàn cục

Nếu \(f\) khả vi và lồi trên một miền mở lồi, thì với mọi \(\mathbf x,\mathbf y\) trong miền:

\[
\boxed{f(\mathbf y)\ge f(\mathbf x)
+\nabla f(\mathbf x)^T(\mathbf y-\mathbf x).}
\]

Vế phải là mô hình affine tiếp xúc tại \(\mathbf x\). Với hàm lồi, mô hình đó là cận dưới trên toàn miền, không chỉ một xấp xỉ gần điểm.

Đối với một hàm khả vi, bất đẳng thức này cho mọi cặp điểm cũng là một đặc trưng của tính lồi trên miền lồi.

### Ví dụ bình phương

Với \(f(x)=x^2\), tiếp tuyến tại \(a\) là:

\[
\ell_a(x)=a^2+2a(x-a)=2ax-a^2.
\]

Ta có:

\[
f(x)-\ell_a(x)=(x-a)^2\ge0.
\]

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 320" role="img" aria-labelledby="convex-title convex-desc">
  <title id="convex-title">Đồ thị lồi nằm dưới đoạn dây và trên tiếp tuyến</title>
  <desc id="convex-desc">Parabol y bằng x bình phương. Đoạn dây nối hai điểm âm một, một và một, một nằm phía trên cung giữa chúng. Tiếp tuyến y bằng hai x trừ một tại một, một nằm phía dưới đồ thị.</desc>
  <rect width="440" height="320" fill="#ffffff"/>
  <g stroke="#334155" stroke-width="1.5" fill="none">
    <path d="M50 250H335M180 300V35M330 246L335 250L330 254M176 40L180 35L184 40"/>
  </g>
  <path d="M80 90Q180 410 280 90" fill="none" stroke="#2563eb" stroke-width="3"/>
  <path d="M130 210H230" stroke="#d97706" stroke-width="2.5"/>
  <path d="M180 290L280 130" stroke="#059669" stroke-width="2.5"/>
  <g fill="#334155"><circle cx="130" cy="210" r="3"/><circle cx="230" cy="210" r="3"/></g>
  <g font-family="sans-serif" font-size="13" fill="#334155">
    <text x="123" y="269">−1</text><text x="166" y="269">0</text><text x="226" y="269">1</text><text x="344" y="254">x</text><text x="190" y="35">y</text>
    <text x="77" y="195" fill="#d97706">Đoạn dây</text><text x="287" y="150" fill="#059669">Tiếp tuyến tại x = 1</text>
    <text x="290" y="91" fill="#2563eb">y = x²</text>
  </g>
</svg>

Đoạn dây nằm phía trên theo định nghĩa lồi, còn tiếp tuyến nằm phía dưới theo bất đẳng thức bậc nhất. Đây là hai cách nhìn liên quan nhưng khác nhau.

## 7. Điểm dừng của hàm lồi khả vi là nghiệm toàn cục

Nếu không có ràng buộc bổ sung và \(\nabla f(\mathbf x_*)=0\), bất đẳng thức bậc nhất trở thành:

\[
f(\mathbf y)\ge f(\mathbf x_*)
\qquad\text{với mọi }\mathbf y.
\]

Vì vậy:

\[
\boxed{\nabla f(\mathbf x_*)=0
\iff\mathbf x_*\text{ tối ưu toàn cục}}
\]

trong trường hợp hàm lồi khả vi với điểm tối ưu nằm trong miền mở và không có ràng buộc chặn các hướng.

Ở bài phi lồi, gradient bằng 0 chỉ là điều kiện dừng; ở bài lồi, nó trở thành chứng nhận toàn cục.

### 7.1. Với ràng buộc lồi, gradient không nhất thiết bằng 0

Cho \(\mathcal F\) lồi và \(f\) khả vi trên một lân cận thích hợp. Điều kiện bậc nhất của nghiệm là:

\[
\boxed{\nabla f(\mathbf x_*)^T(\mathbf y-\mathbf x_*)\ge0
\qquad\forall\mathbf y\in\mathcal F.}
\]

Điều kiện này cần tại một cực tiểu địa phương, do mọi đoạn khả thi bắt đầu từ nghiệm không thể làm giảm mục tiêu ở bậc nhất. Nếu \(f\) lồi, nó cũng đủ cho tối ưu toàn cục nhờ cận dưới tiếp tuyến.

Ví dụ \(f(x)=(x-3)^2\) trên \([0,2]\) đạt nghiệm tại 2. Dù \(f'(2)=-2\), với mọi \(y\in[0,2]\):

\[
f'(2)(y-2)=-2(y-2)\ge0.
\]

Không có hướng khả thi giảm bậc nhất. Điều kiện tối ưu đã tính tới biên miền.

## 8. Không khả vi vẫn có chứng nhận bằng dưới gradient

Với hàm lồi, vectơ \(\mathbf g\) là một **dưới gradient** tại \(\mathbf x\) nếu:

\[
f(\mathbf y)\ge f(\mathbf x)
+\mathbf g^T(\mathbf y-\mathbf x)
\]

với mọi \(\mathbf y\) trong miền. Tập các dưới gradient được ký hiệu \(\partial f(\mathbf x)\).

Trong bài toán không ràng buộc:

\[
\boxed{0\in\partial f(\mathbf x_*)
\iff\mathbf x_*\text{ tối ưu toàn cục}.}
\]

Vì với \(\mathbf g=0\), bất đẳng thức trên đúng là phát biểu \(f(\mathbf y)\ge f(\mathbf x_*)\).

Ví dụ \(f(x)=|x|\) có:

\[
\partial f(0)=[-1,1].
\]

Tập này chứa 0 nên gốc là nghiệm toàn cục, dù đạo hàm cổ điển không tồn tại ở đó.

Với ràng buộc, cần kết hợp cấu trúc miền vào điều kiện thích hợp; không thay mọi bài tối ưu ở biên bằng yêu cầu dưới gradient mục tiêu riêng lẻ phải chứa 0.

## 9. Hessian giúp nhận diện tính lồi, nhưng phải xét trên miền

Nếu \(f\) có đạo hàm cấp hai liên tục trên một miền mở lồi, thì:

\[
\boxed{f\text{ lồi}\iff H_f(\mathbf x)\succeq0
\quad\text{tại mọi điểm trong miền}.}
\]

Lý do là khi hạn chế \(f\) lên một đường thẳng có hướng \(\mathbf d\), đạo hàm cấp hai theo đường là:

\[
\mathbf d^TH_f(\mathbf x)\mathbf d.
\]

Hessian nửa xác định dương làm mọi hạn chế một chiều có độ cong không âm.

Hessian xác định dương tại mọi điểm là một điều kiện đủ cho lồi nghiêm ngặt. Nhưng nó không là điều kiện cần: \(f(x)=x^4\) lồi nghiêm ngặt trên \(\mathbb R\), trong khi \(f''(0)=0\).

### 9.1. Một điểm không chứng minh tính chất toàn miền

Hessian nửa xác định dương tại riêng một điểm không chứng minh hàm lồi trên toàn miền, cũng chưa đủ phân loại điểm đó là cực tiểu.

Ví dụ \(f(x)=x^3\) có \(f'(0)=f''(0)=0\), nhưng không có cực tiểu tại 0 và không lồi trên toàn \(\mathbb R\).

Cần phân biệt:

- Phép thử độ cong tại một ứng viên cục bộ.
- Điều kiện Hessian trên mọi điểm để chứng minh tính lồi.

Định lượng “mọi điểm trong miền” là một phần thiết yếu của bảo đảm toàn cục.

## 10. Lồi mạnh: một mức độ cong dương thống nhất

Hàm khả vi là **lồi mạnh với hệ số \(\mu>0\)** theo chuẩn Euclid nếu:

\[
\boxed{f(\mathbf y)\ge f(\mathbf x)
+\nabla f(\mathbf x)^T(\mathbf y-\mathbf x)
+\frac\mu2\|\mathbf y-\mathbf x\|_2^2}
\]

với mọi cặp điểm trong miền lồi đang xét.

So với lồi thông thường, có thêm một mức tăng bậc hai thống nhất. Nếu hàm hai lần khả vi, điều kiện tương đương là:

\[
H_f(\mathbf x)\succeq\mu I
\qquad\text{tại mọi điểm}.
\]

Lồi mạnh kéo theo lồi nghiêm ngặt, nên nghiệm nếu tồn tại là duy nhất.

### 10.1. Lồi nghiêm ngặt chưa chắc lồi mạnh

Hàm \(x^4\) lồi nghiêm ngặt nhưng không có một \(\mu>0\) sao cho \(12x^2\ge\mu\) trên toàn \(\mathbb R\). Độ cong tiến về 0 ở gần gốc.

Vì vậy:

\[
\text{lồi mạnh}\implies\text{lồi nghiêm ngặt}\implies\text{lồi},
\]

nhưng các chiều ngược lại không đúng nói chung.

### 10.2. Hessian dương từng điểm chưa tự cho một hệ số mạnh toàn miền

Muốn lồi mạnh, cận dưới \(\mu\) phải là một số dương dùng chung cho toàn miền. Việc mỗi điểm có độ cong dương riêng chưa bảo đảm các độ cong đó không tiến sát 0 khi đi tới biên hoặc vô cực.

Một kết luận định lượng về sai số hoặc tốc độ thuật toán cần đúng hằng số và đúng miền, không chỉ nhãn “cong lên”.

## 11. Lồi mạnh cho các chặn sai số hữu ích

Giả sử bài không ràng buộc có hàm khả vi lồi mạnh hệ số \(\mu\), và nghiệm \(\mathbf x_*\). Khi đó \(\nabla f(\mathbf x_*)=0\). Bất đẳng thức lồi mạnh tại nghiệm cho:

\[
\boxed{f(\mathbf x)-f_*
\ge\frac\mu2\|\mathbf x-\mathbf x_*\|_2^2.}
\]

Sai số mục tiêu nhỏ kéo theo điểm đang xét gần nghiệm theo một chặn rõ ràng.

Mặt khác, mô hình bậc hai bên dưới tại \(\mathbf x\):

\[
f(\mathbf x)+\nabla f(\mathbf x)^T(\mathbf y-\mathbf x)
+\frac\mu2\|\mathbf y-\mathbf x\|_2^2
\]

có giá trị nhỏ nhất trên toàn không gian bằng:

\[
f(\mathbf x)-\frac{\|\nabla f(\mathbf x)\|_2^2}{2\mu}.
\]

Vì mô hình là cận dưới của hàm, suy ra:

\[
\boxed{f(\mathbf x)-f_*
\le\frac{\|\nabla f(\mathbf x)\|_2^2}{2\mu}.}
\]

Kết hợp hai chặn:

\[
\boxed{\|\mathbf x-\mathbf x_*\|_2
\le\frac{\|\nabla f(\mathbf x)\|_2}{\mu}.}
\]

Những công thức này nêu rõ các giả thiết và dành cho bài không ràng buộc. Không áp dụng trực tiếp tiêu chuẩn gradient nhỏ tại nghiệm biên, nơi gradient có thể khác 0.

### 11.1. Vì sao chỉ nhìn gradient nhỏ có thể gây hiểu nhầm?

Nếu không có một mức độ cong dưới, một vùng rất phẳng có thể có gradient nhỏ dù còn xa nghiệm theo khoảng cách. Chẳng hạn \(f(x)=\varepsilon x^2/2\) có gradient \(\varepsilon x\); với \(\varepsilon\) nhỏ, một điểm có \(|x|\) lớn vẫn có thể có gradient nhỏ.

Hằng số \(\mu\) trong chặn không là chi tiết phụ. Nó kết nối độ lớn gradient với chất lượng nghiệm theo một thang xác định.

## 12. Tính lồi và sự tồn tại nghiệm là hai vấn đề riêng

Một bảo đảm tồn tại thường dùng là: miền khả thi không rỗng, compact, và hàm mục tiêu liên tục trên miền. Tính lồi không thay thế các điều kiện đó.

Một hướng bảo đảm khác dùng tính **coercive**:

\[
f(\mathbf x)\to+\infty
\qquad\text{khi }\|\mathbf x\|\to+\infty.
\]

Một hàm liên tục coercive trên \(\mathbb R^n\) đạt giá trị nhỏ nhất, vì các điểm có giá trị đủ thấp bị giữ trong một miền bị chặn.

Nếu \(f\) khả vi, hữu hạn trên toàn \(\mathbb R^n\) và lồi mạnh, bất đẳng thức tại một điểm cố định cho một cận dưới bậc hai trừ đi một hạng tuyến tính. Cận đó tiến ra \(+\infty\), nên hàm coercive và có nghiệm duy nhất.

Tuy nhiên, hạn chế lên một miền mở có thể loại mất điểm tối ưu. Hàm \(x^2\) vẫn lồi mạnh trên \((0,+\infty)\) nhưng không đạt cận dưới 0 ở đó.

### Bảng tách các kết luận

| Giả thiết | Kết luận được bảo đảm |
|---|---|
| Mục tiêu lồi, miền lồi | Cực tiểu địa phương là toàn cục |
| Như trên và mục tiêu lồi nghiêm ngặt | Có nhiều nhất một nghiệm |
| Miền không rỗng compact, mục tiêu liên tục | Có nghiệm đạt cực tiểu |
| Khả vi, lồi mạnh và hữu hạn trên toàn \(\mathbb R^n\) | Có nghiệm duy nhất, cùng các chặn định lượng thích hợp |

Các hàng trả lời những câu hỏi khác nhau. Không bỏ điều kiện miền khi chuyển từ một kết luận sang kết luận khác.

## 13. Ví dụ hàm bậc hai và các hướng phẳng

Xét:

\[
f(\mathbf x)=\frac12\mathbf x^TA\mathbf x
-\mathbf b^T\mathbf x+c,
\qquad A=A^T.
\]

Gradient và Hessian:

\[
\nabla f=A\mathbf x-\mathbf b,
\qquad H_f=A.
\]

Nếu \(A\succeq0\), hàm lồi. Nếu \(A\succ0\), hàm lồi mạnh với \(\mu=\lambda_{\min}(A)>0\), có nghiệm duy nhất giải hệ:

\[
A\mathbf x_* =\mathbf b.
\]

### 13.1. Ma trận nửa xác định dương có thể cho nhiều nghiệm

Nếu \(A\succeq0\) suy biến và \(\mathbf b\in\operatorname{range}(A)\), hệ có nghiệm. Mọi nghiệm có dạng:

\[
\mathbf x_*+\ker(A),
\]

và đều tối ưu. Các hướng kernel tạo những hướng phẳng của mục tiêu.

Ví dụ \(f(x,y)=x^2\) tương ứng \(A=\operatorname{diag}(2,0)\), \(\mathbf b=0\), cho cả đường nghiệm \(x=0\).

### 13.2. Lồi vẫn có thể không bị chặn dưới

Nếu \(A\succeq0\) suy biến nhưng \(\mathbf b\notin\operatorname{range}(A)\), có một hướng kernel mà hạng tuyến tính thay đổi không bị chặn. Hàm có thể đi xuống \(-\infty\).

Ví dụ:

\[
f(x,y)=x^2-y
\]

lồi nhưng không bị chặn dưới khi \(y\to+\infty\). Không thể chỉ thấy Hessian nửa xác định dương rồi kết luận có nghiệm.

### 13.3. Ví dụ lồi mạnh cụ thể

\[
f(x,y)=(x-1)^2+4(y-1)^2
\]

có Hessian \(\operatorname{diag}(2,8)\), nên có thể chọn \(\mu=2\). Nghiệm duy nhất là \((1,1)\), giá trị bằng 0. Mức độ cong khác nhau theo hai trục còn ảnh hưởng đến lựa chọn bước và hiệu quả của các thuật toán lặp.

## 14. Bình phương tối thiểu: từ tính lồi tới tính duy nhất

Cho ma trận \(M\in\mathbb R^{m\times n}\), vectơ dữ liệu \(\mathbf y\), xét:

\[
f(\mathbf x)=\frac12\|M\mathbf x-\mathbf y\|_2^2.
\]

Ta có:

\[
\nabla f=M^T(M\mathbf x-\mathbf y),
\qquad H_f=M^TM\succeq0.
\]

Vì vậy bài toán không ràng buộc là lồi. Trong không gian hữu hạn chiều, nghiệm bình phương tối thiểu luôn tồn tại: \(M\mathbf x\) được chọn là hình chiếu của \(\mathbf y\) lên không gian cột của \(M\).

Nếu \(M\) có hạng cột đầy đủ, \(M^TM\succ0\), nên nghiệm duy nhất. Nếu \(M\) thiếu hạng, các vectơ khác nhau bởi một phần tử kernel tạo cùng dự đoán và cùng giá trị mục tiêu, nên nghiệm tham số có thể không duy nhất.

Thêm số hạng:

\[
\frac\lambda2\|\mathbf x\|_2^2,
\qquad\lambda>0,
\]

làm Hessian thành \(M^TM+\lambda I\succeq\lambda I\). Bài toán mới lồi mạnh và có nghiệm duy nhất.

Đây là một thay đổi mục tiêu có chủ đích: nó vừa tác động tới nghiệm vừa bổ sung độ cong. Không chỉ là một cách viết khác của bài bình phương tối thiểu gốc.

## 15. Tính lồi tạo các chứng nhận bằng cận dưới

Với một điểm khả thi \(\mathbf x\), giá trị \(f(\mathbf x)\) là một cận trên của giá trị tối ưu trong bài tối thiểu hóa.

Nếu \(f\) lồi khả vi, mô hình affine:

\[
\ell_{\mathbf x}(\mathbf y)
=f(\mathbf x)+\nabla f(\mathbf x)^T(\mathbf y-\mathbf x)
\]

là cận dưới của \(f(\mathbf y)\). Khi tìm được:

\[
L=\inf_{\mathbf y\in\mathcal F}\ell_{\mathbf x}(\mathbf y),
\]

ta có:

\[
\boxed{L\le f_*\le f(\mathbf x).}
\]

Nếu \(L\) hữu hạn, khoảng cách \(f(\mathbf x)-L\) là một chứng nhận sai số mục tiêu. Nếu hai cận trùng nhau, điểm đang xét là tối ưu toàn cục.

Việc tìm cận dưới có thể cần giải một bài toán phụ; nó không tự miễn phí. Giá trị của tính lồi là biến những mô hình cục bộ thành cận hợp lệ toàn cục.

### Ví dụ tại nghiệm biên

Với \(f(x)=(x-3)^2\), \(\mathcal F=[0,2]\), tại \(x=2\):

\[
\ell_2(y)=1-2(y-2).
\]

Trên \([0,2]\), giá trị nhỏ nhất của mô hình này là 1 tại \(y=2\). Vì mục tiêu thực tại ứng viên cũng bằng 1, hai cận khớp và chứng nhận nghiệm toàn cục dù gradient không bằng 0.

## 16. Tính lồi giúp thuật toán, nhưng chưa là toàn bộ bảo đảm hội tụ

Tính lồi loại bỏ cực tiểu địa phương kém chất lượng và cho nhiều cách xây cận dưới hoặc điều kiện đủ. Tuy nhiên, một phân tích thuật toán còn cần những thông tin như:

- Gradient có trơn theo một chặn phù hợp không?
- Có hệ số lồi mạnh hay một chặn độ cong không?
- Miền có bị chặn hoặc phép chiếu có tính được không?
- Bước cập nhật được chọn thế nào?
- Mục tiêu và gradient được tính chính xác hay có nhiễu?

Một bước gradient quá lớn có thể làm hàm lồi tăng hoặc làm dãy lặp dao động. Tính lồi của mô hình không làm mọi lựa chọn tham số trở nên đúng.

Các mức bảo đảm cũng khác nhau: giảm giá trị mục tiêu, tiến gần giá trị tối ưu, hội tụ của điểm lặp và độ gần của gradient không phải cùng một phát biểu. Lồi mạnh có thể nối một số đại lượng bằng các chặn ở phần trước; lồi thông thường cần thêm lập luận phù hợp.

Khi dùng một kết quả tính toán, nên tách giả thiết đã chứng minh về bài toán với điều kiện thực tế của thuật toán. Nhãn “bài lồi” không tự thay thế một chứng nhận khả thi và sai số của ứng viên được trả về.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Mục tiêu lồi thì toàn bộ bài toán luôn lồi | Miền khả thi cũng phải lồi. |
| Bài lồi luôn có nghiệm | Hàm eˣ trên toàn R có infimum nhưng không đạt. |
| Bài lồi luôn có nghiệm duy nhất | Có thể có cả một đoạn hoặc một không gian nghiệm. |
| Lồi nghiêm ngặt bảo đảm tồn tại | Nó chỉ bảo đảm nhiều nhất một nghiệm trên miền lồi. |
| Có nghiệm duy nhất thì bắt buộc lồi nghiêm ngặt | Hàm giá trị tuyệt đối có nghiệm duy nhất nhưng không lồi nghiêm ngặt. |
| Mọi điểm tối ưu của bài lồi đều có gradient bằng 0 | Nghiệm biên hoặc hàm không trơn cần điều kiện thích hợp khác. |
| Hessian nửa xác định dương tại một điểm chứng minh hàm lồi | Phải xét điều kiện trên toàn miền lồi liên quan. |
| Lồi nghiêm ngặt và lồi mạnh là cùng một khái niệm | Lồi mạnh có một cận độ cong dương thống nhất. |
| Gradient nhỏ tự cho khoảng cách nhỏ tới nghiệm | Cần một chặn định lượng phù hợp, chẳng hạn hệ số lồi mạnh. |
| Lồi mạnh vẫn bảo đảm có nghiệm trên mọi miền mở | Miền có thể loại mất điểm đạt cận. |
| Tối đa hóa hàm lồi có cùng bảo đảm với tối thiểu hóa | Chiều bài toán rất quan trọng; tối đa hóa lõm mới là dạng tương ứng. |
| Tính lồi bảo đảm mọi thuật toán và mọi bước đều hội tụ | Còn cần điều kiện về phương pháp, độ trơn và tham số. |

## 18. Bài tập tự kiểm tra

### Bài 1: Nhiều nghiệm

Với \(f(x,y)=x^2\) trên \(\mathbb R^2\), tìm tập nghiệm và giải thích vì sao không mâu thuẫn với tính lồi.

**Đối chiếu:** Tập nghiệm là \(\{(0,y):y\in\mathbb R\}\), một tập lồi. Tính lồi không đòi hỏi duy nhất.

### Bài 2: Tính duy nhất và tồn tại

Hàm \(e^x\) trên \(\mathbb R\) lồi nghiêm ngặt. Nó có nghiệm tối thiểu không?

**Đối chiếu:** Không. Infimum bằng 0 khi \(x\to-\infty\), nhưng không đạt. Lồi nghiêm ngặt chỉ cho kết luận nhiều nhất một nghiệm.

### Bài 3: Miền không lồi

Với \(f(x)=x^2\), \(\mathcal F=[-2,-1]\cup[2,3]\), điểm 2 có tối ưu toàn cục không?

**Đối chiếu:** Không. Nó là cực tiểu địa phương trên nhánh dương, giá trị 4, còn điểm -1 cho giá trị 1. Miền không lồi nên định lý địa phương–toàn cục không áp dụng.

### Bài 4: Chứng nhận bằng gradient

Nếu \(f\) lồi khả vi trên \(\mathbb R^n\) và \(\nabla f(\mathbf a)=0\), cần thêm việc thử nhiều điểm mới có thể kết luận tối ưu toàn cục không?

**Đối chiếu:** Không cần. Bất đẳng thức tiếp tuyến cho \(f(\mathbf y)\ge f(\mathbf a)\) với mọi \(\mathbf y\). Nếu chỉ biết điểm gần đúng có gradient nhỏ thì cần phân tích sai số riêng.

### Bài 5: Lồi nghiêm ngặt và lồi mạnh

Vì sao \(f(x)=x^4\) không lồi mạnh với một hệ số dương trên toàn \(\mathbb R\)?

**Đối chiếu:** \(f''(x)=12x^2\) có giá trị 0 tại gốc và không có cận dưới dương thống nhất. Hàm vẫn lồi nghiêm ngặt và có nghiệm duy nhất 0.

### Bài 6: Nghiệm biên

Tìm nghiệm của \(f(x)=(x-3)^2\) trên \([0,2]\) và kiểm tra điều kiện bậc nhất theo mọi điểm khả thi.

**Đối chiếu:** Nghiệm 2. Với \(y\in[0,2]\), \(f'(2)(y-2)=-2(y-2)\ge0\), dù đạo hàm tại nghiệm khác 0.

### Bài 7: Một chặn định lượng

Một hàm khả vi lồi mạnh hệ số \(\mu=2\) trên toàn \(\mathbb R^n\) có \(\|\nabla f(\mathbf x)\|_2\le0.1\). Cho chặn sai số mục tiêu và khoảng cách tới nghiệm.

**Đối chiếu:** \(f(\mathbf x)-f_*\le0.1^2/(2\cdot2)=0.0025\), và \(\|\mathbf x-\mathbf x_*\|_2\le0.1/2=0.05\).

### Bài 8: Bình phương tối thiểu thiếu hạng

Nếu \(M\) có một vectơ khác 0 trong kernel, bài \(\min\|M\mathbf x-\mathbf y\|^2/2\) có thể có nghiệm tham số duy nhất không trên toàn \(\mathbb R^n\)?

**Đối chiếu:** Không. Một nghiệm cộng với bất kỳ vectơ kernel nào vẫn cho cùng dự đoán và giá trị. Thêm số hạng \(\lambda\|\mathbf x\|^2/2\), \(\lambda>0\), tạo một mục tiêu lồi mạnh có nghiệm duy nhất.

## 19. Những điều cần nắm vững

Trong tối thiểu hóa lồi, cả hàm mục tiêu và miền khả thi phải lồi. Khi đó cực tiểu địa phương là toàn cục, tập nghiệm là tập lồi, và các mô hình tiếp tuyến cho cận dưới toàn cục.

Lồi nghiêm ngặt cho nhiều nhất một nghiệm; lồi mạnh bổ sung một mức độ cong dương thống nhất và các chặn định lượng. Sự tồn tại nghiệm vẫn cần được kiểm tra theo miền và hành vi của hàm, đặc biệt ở biên mở hoặc vô cực.

Các bảo đảm này giúp phân biệt tìm được một ứng viên với chứng nhận tối ưu. Khi áp dụng trong tính toán, cần nối đúng tính chất của bài toán với điều kiện của thuật toán, thay vì suy mọi kết luận về nghiệm và hội tụ chỉ từ một nhãn tính lồi.