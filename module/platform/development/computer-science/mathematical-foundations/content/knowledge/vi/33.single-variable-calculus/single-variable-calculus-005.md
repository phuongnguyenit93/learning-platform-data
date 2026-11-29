# Quy tắc đạo hàm và quy tắc dây chuyền

Định nghĩa đạo hàm bằng giới hạn cho biết tốc độ thay đổi tức thời của một hàm. Nhưng dùng định nghĩa từ đầu cho mọi biểu thức sẽ lặp lại rất nhiều phép tính. Các quy tắc đạo hàm cho phép kết hợp đạo hàm của những phần đơn giản để xử lý biểu thức lớn hơn, với điều kiện các hàm thực sự khả vi và được xác định tại những điểm cần xét.

Quy tắc dây chuyền đặc biệt quan trọng vì mô tả sự truyền thay đổi qua nhiều bước tính toán. Nó là nền tảng để lấy đạo hàm hàm hợp, phân tích độ nhạy và xây dựng các cơ chế tính đạo hàm trong chương trình.

## 1. Nhắc lại định nghĩa và phạm vi

Với hàm thực \(f\) được xác định trên một khoảng mở chứa \(a\), đạo hàm tại \(a\) là giới hạn hữu hạn:

\[
f'(a)=\lim_{h\to0}\frac{f(a+h)-f(a)}h,
\]

nếu giới hạn tồn tại. Đạo hàm có thể được viết \(df/dx\), hoặc \(y'\) nếu \(y=f(x)\).

Một cách viết tương đương là:

\[
f(a+h)=f(a)+f'(a)h+o(h),
\]

trong đó phần dư \(o(h)\) thỏa \(o(h)/h\to0\) khi \(h\to0\), \(h\ne0\). Hàm khả vi do đó có một xấp xỉ tuyến tính với sai số nhỏ hơn bậc một.

Khả vi tại một điểm kéo theo liên tục tại điểm đó, vì cả \(f'(a)h\) và phần dư đều tiến về 0. Chiều đảo không đúng: \(|x|\) liên tục tại 0 nhưng đạo hàm hai phía tại 0 không tồn tại.

Bài này xét đạo hàm hai phía tại các điểm trong miền mở. Ở đầu mút, có thể dùng đạo hàm một phía nếu được nêu rõ; không được tự coi kết quả một phía là đạo hàm hai phía thông thường.

## 2. Đạo hàm của hằng số và tổ hợp tuyến tính

Với hằng số \(c\):

\[
\frac d{dx}c=0,
\qquad
\frac d{dx}x=1.
\]

Nếu \(f,g\) khả vi tại điểm đang xét và \(\alpha,\beta\) là các hằng số thực:

\[
\boxed{(\alpha f+\beta g)'=\alpha f'+\beta g'.}
\]

Kết luận đi trực tiếp từ tính tuyến tính của thương sai phân và các quy tắc giới hạn hữu hạn. Chẳng hạn:

\[
\frac{(f+g)(a+h)-(f+g)(a)}h
=\frac{f(a+h)-f(a)}h
+\frac{g(a+h)-g(a)}h.
\]

Vì vậy:

\[
(3x^2-2x+7)'=6x-2.
\]

Hệ số cần là hằng theo biến lấy đạo hàm. Nếu một hệ số cũng phụ thuộc \(x\), không được kéo nó ra ngoài như một số cố định; phải xét phép nhân các hàm.

## 3. Quy tắc tích

Nếu \(f,g\) khả vi tại \(x\), thì:

\[
\boxed{(fg)'=f'g+fg'.}
\]

Không phải \((fg)'=f'g'\). Với \(f(x)=g(x)=x\), đạo hàm tích là \((x^2)'=2x\), trong khi tích hai đạo hàm chỉ bằng 1.

Để chứng minh tại \(a\), thêm và bớt \(f(a)g(a+h)\):

\[
\begin{aligned}
\frac{f(a+h)g(a+h)-f(a)g(a)}h
&=\frac{f(a+h)-f(a)}h\,g(a+h)\\
&\quad+f(a)\frac{g(a+h)-g(a)}h.
\end{aligned}
\]

Lấy giới hạn, dùng \(g(a+h)\to g(a)\) vì khả vi kéo theo liên tục, ta được \(f'(a)g(a)+f(a)g'(a)\).

Ví dụ:

\[
(x^2\sin x)'=2x\sin x+x^2\cos x.
\]

Với ba thừa số, áp dụng lặp lại:

\[
(fgh)'=f'gh+fg'h+fgh'.
\]

Mỗi hạng lấy đạo hàm một thừa số và giữ nguyên các thừa số còn lại. Các dấu ngoặc giúp tránh nhầm việc một biểu thức là tích hay hàm hợp.

## 4. Quy tắc thương và điều kiện mẫu

Nếu \(f,g\) khả vi tại \(x\) và \(g(x)\ne0\), thì:

\[
\boxed{\left(\frac fg\right)'
=\frac{f'g-fg'}{g^2}.}
\]

Thứ tự ở tử là “đạo hàm tử nhân mẫu, trừ tử nhân đạo hàm mẫu”. Đổi thứ tự hai hạng sẽ đổi dấu.

Tính liên tục của \(g\) cùng \(g(x)\ne0\) bảo đảm \(g\) vẫn khác 0 trong một lân cận đủ nhỏ, nên biểu thức thương được xác định tại các điểm cần cho giới hạn.

Một trường hợp riêng:

\[
\left(\frac1g\right)'=-\frac{g'}{g^2}.
\]

Có thể chứng minh trực tiếp bằng cách quy đồng thương sai phân của \(1/g\), rồi dùng giới hạn. Kết hợp quy tắc tích với công thức này cho quy tắc thương tổng quát.

Ví dụ:

\[
\left(\frac{x^2+1}{x+2}\right)'
=\frac{2x(x+2)-(x^2+1)}{(x+2)^2}
=\frac{x^2+4x-1}{(x+2)^2},
\qquad x\ne-2.
\]

Công thức không tạo ra đạo hàm của hàm ban đầu tại \(-2\), nơi hàm không được xác định. Rút gọn biểu thức đạo hàm cũng không tự mở rộng miền của hàm gốc.

## 5. Bảng đạo hàm cơ bản và điều kiện miền

Một số công thức thường dùng là:

| Hàm | Đạo hàm | Điều kiện trong số thực |
|---|---|---|
| \(x^n\), \(n\) nguyên dương | \(nx^{n-1}\) | Mọi \(x\) |
| \(x^{-n}\), \(n\) nguyên dương | \(-nx^{-n-1}\) | \(x\ne0\) |
| \(x^\alpha\), \(\alpha\) thực cố định | \(\alpha x^{\alpha-1}\) | \(x>0\) là miền chung bảo đảm công thức |
| \(e^x\) | \(e^x\) | Mọi \(x\) |
| \(a^x\), \(a>0\) | \(a^x\ln a\) | Mọi \(x\) |
| \(\ln x\) | \(1/x\) | \(x>0\) |
| \(\log_a x\), \(a>0,a\ne1\) | \(1/(x\ln a)\) | \(x>0\) |
| \(\sin x\) | \(\cos x\) | Mọi \(x\), góc theo radian |
| \(\cos x\) | \(-\sin x\) | Mọi \(x\), góc theo radian |
| \(\tan x\) | \(1/\cos^2x\) | \(\cos x\ne0\), góc theo radian |

Với số mũ 0, hàm hằng 1 có đạo hàm 0; cách viết này tránh dùng một biểu thức \(0\cdot x^{-1}\) chưa xác định tại 0 để giải thích đạo hàm ở đó.

Miền \(x>0\) cho lũy thừa thực là một điều kiện đủ thống nhất, không phải khẳng định mọi lũy thừa đều không có nghĩa với \(x\le0\). Số mũ nguyên hoặc một số số mũ hữu tỉ có thể cho miền rộng hơn, cần xét riêng điểm và cách định nghĩa.

Ví dụ \(\sqrt x\) có đạo hàm \(1/(2\sqrt x)\) trên \(x>0\). Tại 0, thương sai phân bên phải là \(1/\sqrt h\), tăng không bị chặn, nên không có đạo hàm hữu hạn theo nghĩa thông thường.

## 6. Quy tắc dây chuyền

Cho:

\[
y=f(u),\qquad u=g(x).
\]

Nếu \(g\) khả vi tại \(x\), \(f\) khả vi tại \(g(x)\) và hàm hợp được xác định trong lân cận thích hợp, thì:

\[
\boxed{(f\circ g)'(x)=f'(g(x))g'(x).}
\]

Theo ký hiệu Leibniz:

\[
\frac{dy}{dx}=\frac{dy}{du}\frac{du}{dx}.
\]

Ký hiệu giống phép rút gọn phân số giúp ghi nhớ, nhưng quy tắc phải được chứng minh bằng giới hạn hoặc xấp xỉ tuyến tính. Không được suy luận rằng mọi biểu thức có ký hiệu \(d\) đều có thể rút gọn tùy ý như các số khác 0.

Điểm đánh giá của đạo hàm ngoài rất quan trọng: \(f'\) phải được lấy tại \(g(x)\), không phải tại \(x\) nếu hai giá trị khác nhau.

Với ba tầng:

\[
y=f(g(h(x))),
\]

đạo hàm là:

\[
y'=f'(g(h(x)))\,g'(h(x))\,h'(x).
\]

Mỗi tầng giữ nguyên các tầng bên trong khi lấy đạo hàm, rồi nhân với tốc độ thay đổi của đầu vào tầng đó.

## 7. Chứng minh quy tắc dây chuyền không chia cho một số có thể bằng 0

Đặt \(a\) là điểm đang xét, \(b=g(a)\). Tính khả vi của \(f\) cho một hàm sai số \(\eta(k)\to0\) khi \(k\to0\), sao cho:

\[
f(b+k)-f(b)=f'(b)k+k\eta(k).
\]

Có thể đặt \(\eta(0)=0\) để đẳng thức vẫn đúng khi \(k=0\). Tính khả vi của \(g\) cho:

\[
k(h)=g(a+h)-g(a),
\qquad\frac{k(h)}h\to g'(a),
\qquad k(h)\to0.
\]

Khi \(h\ne0\):

\[
\frac{f(g(a+h))-f(g(a))}{h}
=\left(f'(b)+\eta(k(h))\right)\frac{k(h)}h.
\]

Lấy giới hạn thu được \(f'(b)g'(a)\).

Chứng minh này không cần giả sử \(g(a+h)-g(a)\ne0\). Đó là điểm cần chú ý: nếu viết thương \([f(g(a+h))-f(g(a))]/[g(a+h)-g(a)]\) rồi rút gọn mà không xét trường hợp mẫu bằng 0, có thể để lại một khoảng trống trong lập luận.

Ví dụ hàm trong có thể hằng trên một số điểm lân cận hoặc thậm chí hằng hoàn toàn. Quy tắc dây chuyền vẫn đúng nếu các giả thiết khả vi thỏa; không cần loại bỏ những tình huống đó.

## 8. Những công thức hàm hợp thường dùng

Với \(u=u(x)\) khả vi và các điều kiện miền phù hợp:

\[
\begin{aligned}
(u^n)'&=nu^{n-1}u',\\
(e^u)'&=e^u u',\\
(\ln u)'&=\frac{u'}u\quad(u>0),\\
(\sin u)'&=\cos u\,u',\\
(\cos u)'&=-\sin u\,u',\\
(\sqrt u)'&=\frac{u'}{2\sqrt u}\quad(u>0).
\end{aligned}
\]

Với lũy thừa thực tùy ý, dùng \(u>0\) để có miền bảo đảm; với số mũ nguyên có thể áp dụng trên miền rộng hơn. Điều kiện của hàm ngoài cần đúng tại giá trị \(u(x)\), không chỉ tại biến \(x\).

Ví dụ:

\[
(\sin(3x^2))'=\cos(3x^2)\cdot6x,
\]

\[
(e^{-2x})'=-2e^{-2x},
\]

\[
((x^2+1)^5)'=5(x^2+1)^4\cdot2x.
\]

Việc quên \(u'\) là một lỗi phổ biến. Đạo hàm của \(\sin(3x)\) là \(3\cos(3x)\), không phải \(\cos(3x)\) và cũng không phải \(3\cos x\).

## 9. Một hàm hợp nhiều tầng

Xét:

\[
y=\ln\left(1+\sin^2(3x)\right).
\]

Biểu thức trong logarit ít nhất bằng 1, nên hàm xác định và khả vi với mọi \(x\in\mathbb R\). Tách các tầng:

\[
u=3x,\qquad v=\sin u,\qquad w=1+v^2,\qquad y=\ln w.
\]

Đạo hàm từng tầng:

\[
\frac{du}{dx}=3,
\quad
\frac{dv}{du}=\cos u,
\quad
\frac{dw}{dv}=2v,
\quad
\frac{dy}{dw}=\frac1w.
\]

Ghép lại:

\[
\boxed{y'
=\frac{6\sin(3x)\cos(3x)}{1+\sin^2(3x)}.}
\]

Có thể dùng \(2\sin t\cos t=\sin(2t)\) để rút gọn tử thành \(3\sin(6x)\), nhưng việc rút gọn không bắt buộc. Một biểu thức đạo hàm chưa ngắn nhất vẫn đúng nếu các hệ số và điểm đánh giá chính xác.

Việc đặt biến trung gian giúp nhận ra mọi tầng và là cách chuẩn bị tự nhiên cho một đồ thị tính toán trong chương trình.

## 10. Kết hợp quy tắc tích, thương và dây chuyền

Xét:

\[
F(x)=(x^2+1)^5e^{-2x}.
\]

Ở tầng ngoài cùng là phép nhân, nên:

\[
\begin{aligned}
F'(x)
&=10x(x^2+1)^4e^{-2x}
-2(x^2+1)^5e^{-2x}\\
&=2e^{-2x}(x^2+1)^4\left(5x-(x^2+1)\right).
\end{aligned}
\]

Hai thừa số đều cần quy tắc dây chuyền bên trong. Chọn đúng phép toán ngoài cùng trước giúp tránh nhầm một tích thành một hàm hợp đơn tầng.

Với:

\[
G(x)=\left(\frac{x^2+1}{x+2}\right)^3,
\qquad x\ne-2,
\]

đặt \(u=(x^2+1)/(x+2)\). Ta có \(G'=3u^2u'\), trong đó \(u'\) dùng quy tắc thương. Kết quả:

\[
\boxed{G'(x)
=\frac{3(x^2+1)^2(x^2+4x-1)}{(x+2)^4},
\qquad x\ne-2.}
\]

Công thức kết hợp có thể được lập theo cây biểu thức: gốc là lũy thừa, nút bên trong là thương, bên trong nữa là đa thức. Mỗi nút dùng đúng quy tắc của phép toán tại đó.

## 11. Đạo hàm logarit và lũy thừa có số mũ thay đổi

Công thức \((x^\alpha)'=\alpha x^{\alpha-1}\) giả sử số mũ \(\alpha\) là hằng số. Nếu cả cơ số và số mũ đều thay đổi, cần một lập luận khác.

Giả sử \(u(x)>0\) trong một lân cận, \(u,v\) khả vi, và:

\[
y=u(x)^{v(x)}.
\]

Lấy logarit:

\[
\ln y=v\ln u.
\]

Áp dụng dây chuyền ở vế trái và tích ở vế phải:

\[
\frac{y'}y=v'\ln u+v\frac{u'}u.
\]

Vậy:

\[
\boxed{
(u^v)'=u^v\left(v'\ln u+v\frac{u'}u\right).
}
\]

Với \(y=x^x\), \(x>0\):

\[
y'=x^x(\ln x+1).
\]

Không thể thay số mũ biến thiên bằng một hằng rồi dùng \(xx^{x-1}\); cách đó bỏ qua đóng góp từ việc số mũ cũng thay đổi.

Một công thức liên quan là:

\[
(\ln|u|)'=\frac{u'}u\qquad(u\ne0).
\]

Trong một lân cận mà \(u\) giữ dấu, công thức theo sau từ \(\ln u\) hoặc \(\ln(-u)\). Nó cho miền rộng hơn \(\ln u\), nhưng vẫn không áp dụng tại \(u=0\).

Đạo hàm logarit cũng có thể làm một tích dài thành tổng các đạo hàm logarit khi các điều kiện dấu phù hợp. Cần ghi rõ miền trước khi lấy logarit; không được áp dụng một đẳng thức logarit thực cho các giá trị ngoài miền.

## 12. Đạo hàm hàm ẩn cũng dùng dây chuyền

Nếu \(y=y(x)\) được xác định khả vi bởi một phương trình, mọi biểu thức chứa \(y\) đều là hàm hợp theo \(x\).

Ví dụ trên đường tròn:

\[
x^2+y^2=1.
\]

Giả sử đang xét một nhánh khả vi. Lấy đạo hàm theo \(x\):

\[
2x+2y\,y'=0.
\]

Khi \(y\ne0\):

\[
y'=-\frac xy.
\]

Hệ số \(y'\) xuất hiện do \(y^2\) là bình phương của một hàm \(y(x)\). Viết \((y^2)'=2y\) sẽ bỏ qua quy tắc dây chuyền.

Tại các điểm \((1,0)\), \((-1,0)\), không được chia cho \(y=0\). Hai nhánh \(y=\pm\sqrt{1-x^2}\) không có đạo hàm hữu hạn theo \(x\) tại những đầu mút đó. Điều kiện \(y\ne0\) ở công thức phản ánh một vấn đề hình học thật, không chỉ là bất tiện ký hiệu.

Việc lấy đạo hàm phương trình giả sử có một nhánh hàm khả vi đang xét. Nó đưa ra điều kiện mà đạo hàm của nhánh phải thỏa, không tự chứng minh mọi phương trình đều xác định một hàm duy nhất quanh mọi điểm.

## 13. Đạo hàm cấp hai của hàm hợp

Nếu các đạo hàm cần thiết tồn tại, từ:

\[
y=f(g(x)),\qquad y'=f'(g(x))g'(x),
\]

dùng quy tắc tích rồi dây chuyền một lần nữa:

\[
\boxed{y''=f''(g(x))(g'(x))^2+f'(g(x))g''(x).}
\]

Có hai hạng, không phải chỉ \(f''(g(x))g''(x)\). Một hạng phản ánh độ cong của hàm ngoài, hạng còn lại phản ánh độ cong của hàm trong.

Ví dụ:

\[
y=\sin(x^2),
\qquad y'=2x\cos(x^2),
\]

nên:

\[
y''=2\cos(x^2)-4x^2\sin(x^2).
\]

Ngay sau lần lấy đạo hàm đầu, cấu trúc biểu thức có thể đã đổi thành một tích hoặc tổng lớn hơn. Mỗi lần lấy đạo hàm tiếp theo cần đọc lại cấu trúc hiện tại, không chỉ thay số bậc đạo hàm vào công thức trước.

Các điều kiện trơn cần được nêu phù hợp với số cấp đạo hàm. Một hàm khả vi một lần chưa chắc có đạo hàm cấp hai tại cùng điểm.

## 14. Miền xác định và điểm không khả vi

Xét:

\[
f(x)=\sqrt{x^2}=|x|.
\]

Với \(x\ne0\), dây chuyền cho:

\[
f'(x)=\frac{2x}{2\sqrt{x^2}}=\frac x{|x|}.
\]

Tại 0, hàm ngoài \(u\mapsto\sqrt u\) không có đạo hàm hữu hạn, nên giả thiết của dây chuyền không thỏa. Kiểm tra trực tiếp:

\[
\frac{|h|-0}h
=\begin{cases}1,&h>0,\\-1,&h<0,
\end{cases}
\]

cho hai giới hạn khác nhau. Vì vậy \(f\) không khả vi tại 0.

Ngược lại, nếu hàm ngoài không khả vi, hàm hợp vẫn có thể khả vi do cấu trúc riêng. Chẳng hạn \(f(u)=|u|\), \(g(x)=x^2\), thì:

\[
f(g(x))=|x^2|=x^2,
\]

có đạo hàm tại 0 dù \(f\) không khả vi tại \(g(0)=0\). Các giả thiết dây chuyền là điều kiện đủ để dùng công thức, không phải khẳng định rằng thiếu một giả thiết thì hàm hợp chắc chắn không có đạo hàm.

Với hàm từng đoạn, trước hết cần kiểm tra giá trị và tính liên tục tại điểm ghép, rồi xét các thương sai phân một phía. Lấy đạo hàm từng công thức trên hai miền mở chưa đủ xác định đạo hàm ngay tại điểm nối.

Rút gọn cũng cần giữ miền. Ví dụ \(x^2/x=x\) chỉ đúng với \(x\ne0\). Hàm phân thức ban đầu không có đạo hàm tại 0 vì nó chưa được xác định ở đó, dù có thể mở rộng thành một hàm khác khả vi.

## 15. Đơn vị, thay biến và góc theo radian

Nếu \(u\) đo bằng đơn vị U, \(y\) đo bằng đơn vị Y và \(x\) đo bằng đơn vị X, thì các đạo hàm có đơn vị:

\[
\frac{dy}{du}:\frac{Y}{U},
\qquad
\frac{du}{dx}:\frac{U}{X}.
\]

Tích trong quy tắc dây chuyền có đơn vị Y/X, đúng với \(dy/dx\). Đây là một phép kiểm tra ý nghĩa hữu ích, dù không thay thế chứng minh toán học.

Nếu vị trí là \(s(t)\) và thời gian thực được tham số hóa bằng \(t=t(\tau)\), thì:

\[
\frac{ds}{d\tau}=s'(t(\tau))t'(\tau).
\]

Thay tốc độ chạy của tham số làm đổi tốc độ theo tham số mới. Chỉ lấy \(s'\) mà bỏ \(t'\) sẽ cho sai đơn vị hoặc sai độ lớn.

Công thức \((\sin x)'=\cos x\) dùng radian. Nếu biến \(d\) biểu diễn số đo theo độ, đặt:

\[
F(d)=\sin\left(\frac\pi{180}d\right).
\]

Khi đó:

\[
F'(d)=\frac\pi{180}\cos\left(\frac\pi{180}d\right).
\]

Hệ số chuyển đơn vị chính là một đạo hàm của hàm trong. Quên hệ số này là một trường hợp cụ thể của việc bỏ quy tắc dây chuyền.

## 16. Cây biểu thức và truyền đạo hàm qua chương trình

Một biểu thức có thể được biểu diễn bằng đồ thị tính toán. Mỗi nút nhận các giá trị đầu vào, thực hiện một phép toán và cho đầu ra. Nếu biết đạo hàm của các đầu vào theo \(x\), có thể tính đạo hàm đầu ra bằng các quy tắc cục bộ.

Ví dụ với \(y=\ln(1+\sin^2(3x))\), dùng các nút:

```text
x → u = 3x → v = sin(u) → w = v*v → z = 1+w → y = log(z)
```

Mỗi nút lưu cặp \((\text{giá trị},\text{đạo hàm theo }x)\). Bắt đầu từ \((x,1)\). Một hằng số \(c\) có cặp \((c,0)\).

Các quy tắc truyền gồm:

\[
(a,a')+(b,b')=(a+b,a'+b'),
\]

\[
(a,a')(b,b')=(ab,a'b+ab'),
\]

\[
\sin(a,a')=(\sin a,\cos a\,a'),
\]

\[
\ln(a,a')=(\ln a,a'/a)\qquad(a>0).
\]

Đây là ý tưởng của vi phân tự động theo chế độ thuận với một biến đầu vào. Nó áp dụng quy tắc dây chuyền qua các phép toán đã thực hiện, không xấp xỉ bằng cách chọn một bước \(h\) nhỏ.

Nếu một giá trị trung gian được dùng ở nhiều nhánh, các đóng góp đạo hàm phải được cộng lại theo quy tắc tổng và tích. Chẳng hạn \(v\cdot v\) có đạo hàm \(v'v+vv'=2vv'\); chỉ theo một nhánh sử dụng \(v\) sẽ bỏ mất một đóng góp.

## 17. Java: mang giá trị và đạo hàm cùng nhau

Đoạn mã sau hiện thực các cặp trên bằng một `record`, rồi tính ví dụ hàm hợp. Mỗi phép toán trả về cả giá trị và đạo hàm mới:

```java
public class DualChainRuleExample {
    record Dual(double value, double derivative) {
        Dual add(Dual other) {
            return new Dual(
                value + other.value(),
                derivative + other.derivative()
            );
        }

        Dual multiply(Dual other) {
            return new Dual(
                value * other.value(),
                derivative * other.value()
                    + value * other.derivative()
            );
        }

        Dual sin() {
            return new Dual(
                Math.sin(value),
                Math.cos(value) * derivative
            );
        }

        Dual log() {
            if (!(value > 0.0)) {
                throw new IllegalArgumentException(
                    "Logarithm requires a positive value"
                );
            }
            return new Dual(
                Math.log(value),
                derivative / value
            );
        }
    }

    static Dual evaluate(double input) {
        Dual x = new Dual(input, 1.0);
        Dual three = new Dual(3.0, 0.0);
        Dual one = new Dual(1.0, 0.0);

        Dual u = three.multiply(x);
        Dual v = u.sin();
        Dual squared = v.multiply(v);
        return one.add(squared).log();
    }

    public static void main(String[] args) {
        double input = Math.PI / 12.0;
        Dual result = evaluate(input);

        System.out.println(result.value());
        // Gan log(1.5)
        System.out.println(result.derivative());
        // Gan 2.0
    }
}
```

Khi \(x=\pi/12\), ta có \(3x=\pi/4\), nên \(\sin^2(3x)=1/2\) và đạo hàm theo công thức tính tay bằng 2. Kết quả máy có thể khác một lượng nhỏ do các phép tính dấu phẩy động.

Ví dụ giả sử dữ liệu và các kết quả nằm trong miền số hữu hạn phù hợp. Vi phân tự động vẫn chịu sai số làm tròn và giới hạn của `double`; nó tránh sai số do lựa chọn bước sai phân, không biến toàn bộ phép tính thành số học thực chính xác.

Nếu chương trình có nhánh điều kiện hoặc phép toán không khả vi, đạo hàm được truyền qua nhánh đã chọn không tự chứng minh hàm tổng thể có đạo hàm tại điểm đổi nhánh. Cần phân tích hàm được chương trình biểu diễn, nhất là tại các ngưỡng và điểm nối.

## 18. Đạo hàm biểu thức, sai phân hữu hạn và vi phân tự động

Ba cách tiếp cận thường gặp là:

| Cách tính | Ý tưởng | Điểm cần lưu ý |
|---|---|---|
| Đạo hàm ký hiệu | Biến đổi biểu thức thành công thức đạo hàm | Công thức có thể lớn; phải giữ miền và điều kiện |
| Sai phân hữu hạn | Dùng các giá trị hàm tại điểm gần nhau | Có sai số cắt cụt, làm tròn và lựa chọn bước |
| Vi phân tự động | Truyền đạo hàm qua các phép toán của chương trình | Cần các phép toán và nhánh có ý nghĩa khả vi thích hợp |

Sai phân trung tâm:

\[
D_hf(x)=\frac{f(x+h)-f(x-h)}{2h}
\]

tiến tới \(f'(x)\) khi \(h\to0\) nếu \(f\) khả vi tại \(x\). Nếu hàm có độ trơn cao hơn với các đạo hàm được kiểm soát, có thể có cận sai số cắt cụt bậc hai; chỉ khả vi một lần không tự cho mọi cận bậc hai đó.

Trên máy, chọn \(h\) càng nhỏ không luôn càng chính xác. Hai giá trị hàm gần nhau bị trừ có thể mất chữ số có nghĩa; \(x+h\) còn có thể bị làm tròn về \(x\).

Quan trọng hơn, một sai phân đối xứng có thể tạo kết quả đánh lừa tại điểm không khả vi. Với \(f(x)=|x|\):

\[
\frac{|h|-|-h|}{2h}=0
\]

với mọi \(h\ne0\), nhưng \(f'(0)\) không tồn tại. Đối xứng đã làm hai phía triệt tiêu trong phép thử, không làm chúng có cùng đạo hàm một phía.

Vì vậy dùng sai phân để đối chiếu một công thức là một kiểm tra số hữu ích tại điểm trơn, không phải chứng minh tổng quát về tính khả vi hay công thức trên cả miền.

## 19. Kiểm tra một lời giải đạo hàm

Có thể kiểm tra ở nhiều mức:

1. **Miền:** hàm gốc, hàm trong và các mẫu, logarit, căn có hợp lệ không?
2. **Cấu trúc:** phép toán ngoài cùng là tổng, tích, thương hay hàm hợp?
3. **Hệ số:** mỗi tầng hàm trong đã đóng góp đạo hàm của nó chưa?
4. **Dấu và điểm đánh giá:** có giữ đúng dấu trừ, đối số của hàm ngoài và bậc lũy thừa không?
5. **Điểm đặc biệt:** công thức có loại bỏ các điểm cần kiểm tra riêng không?
6. **Đối chiếu:** có thể dùng định nghĩa tại một điểm đơn giản hoặc sai phân tại những điểm trơn để phát hiện lỗi tính toán không?

Ví dụ, đạo hàm của \(e^{-2x}\) phải âm với mọi \(x\), phù hợp với việc hàm giảm. Nếu kết quả thiếu dấu âm, kiểm tra ý nghĩa này có thể giúp tìm lỗi dây chuyền.

Tuy nhiên hình dạng hoặc dấu không đủ chứng minh toàn bộ công thức. Nhiều công thức sai vẫn có cùng dấu trên một khoảng. Chứng minh cần dựa trên các quy tắc đúng với giả thiết được kiểm tra, còn các đối chiếu đóng vai trò hỗ trợ.

Khi rút gọn, nên giữ lại miền ban đầu. Hai biểu thức có thể bằng nhau trên một khoảng nhưng khác miền tự nhiên nếu một phép chia hoặc căn đã bị che đi sau biến đổi.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Đạo hàm tích bằng tích các đạo hàm | Cần \(f'g+fg'\) |
| Đạo hàm thương bằng thương các đạo hàm | Cần quy tắc thương với mẫu \(g^2\) |
| Lấy đạo hàm hàm ngoài rồi dừng | Phải nhân đạo hàm của từng tầng trong |
| \((\sin u)'=\cos x\,u'\) | Đối số của cos phải là \(u\) |
| Số mũ thay đổi vẫn dùng quy tắc số mũ hằng | Có thể cần đạo hàm logarit hoặc viết qua hàm mũ |
| \(\sqrt{x^2}=x\) trên toàn trục thực | Đúng là \(|x|\), cần xét dấu và điểm 0 |
| Công thức đạo hàm xác định ở đâu thì hàm gốc cũng có đạo hàm ở đó | Phải giữ miền của hàm gốc và kiểm tra tính khả vi |
| Thiếu giả thiết dây chuyền thì hàm hợp chắc chắn không khả vi | Cần xét riêng; các giả thiết là điều kiện đủ để dùng quy tắc |
| Sai phân đối xứng ổn định chứng minh có đạo hàm | \(|x|\) tại 0 là phản ví dụ |
| Vi phân tự động loại bỏ mọi sai số số học | Nó vẫn dùng phép tính hữu hạn độ chính xác |

## 21. Một quy trình lấy đạo hàm có hệ thống

Bắt đầu bằng việc ghi miền và xem biểu thức như một cây phép toán. Xác định phép toán ở gốc, dùng quy tắc tương ứng rồi tiếp tục với từng thành phần. Với hàm hợp sâu, đặt biến trung gian để không bỏ tầng.

Sau khi có biểu thức đạo hàm, mới gom các nhân tử hoặc dùng đẳng thức để rút gọn nếu điều đó giúp đọc và tính. Việc rút gọn nên làm rõ kết quả, không che mất các điều kiện miền.

Cuối cùng, xử lý riêng các điểm mà công thức dùng không còn hợp lệ. Có những điểm hàm không xác định; có những điểm hàm xác định nhưng không khả vi; cũng có những điểm chỉ vì một cách phân tích biểu thức làm giả thiết quy tắc không thỏa, còn hàm có thể được phân tích bằng một cách khác.

Trong chương trình có một đầu vào thực và nhiều phép toán trơn cơ bản, truyền cặp giá trị–đạo hàm cho phép tính đạo hàm cùng với giá trị với một hệ số chi phí phụ. Số bước vẫn cùng bậc với việc duyệt các phép toán đó, theo mô hình mỗi phép toán cơ bản có giá hằng số. Với nhiều đầu vào hoặc đầu ra, cách tổ chức tính đạo hàm cần được phân tích thêm.

## 22. Bài tập tự kiểm tra

### Bài 1: tổng và tích

Tính đạo hàm của \(f(x)=3x^4-2x+5\) và \(g(x)=x^2e^x\).

**Gợi ý lời giải:** \(f'(x)=12x^3-2\); \(g'(x)=2xe^x+x^2e^x\). Với tích, phải có hai đóng góp.

### Bài 2: quy tắc thương

Tính đạo hàm của \((x^2+1)/(x+2)\) và ghi miền áp dụng.

**Gợi ý lời giải:** \((x^2+4x-1)/(x+2)^2\), với \(x\ne-2\).

### Bài 3: dây chuyền hai tầng

Tính \((\sin(3x^2))'\).

**Gợi ý lời giải:** \(6x\cos(3x^2)\). Hàm ngoài đóng góp cos tại đúng đối số, hàm trong đóng góp \(6x\).

### Bài 4: nhiều tầng

Tính đạo hàm \(\ln(1+\sin^2(3x))\) và kiểm tra miền.

**Gợi ý lời giải:** \(6\sin(3x)\cos(3x)/(1+\sin^2(3x))\). Đối số logarit luôn ít nhất bằng 1, nên hàm khả vi với mọi \(x\) thực.

### Bài 5: số mũ thay đổi

Tính đạo hàm \(x^x\) trên \(x>0\).

**Gợi ý lời giải:** Viết \(x^x=e^{x\ln x}\), rồi dùng dây chuyền và tích, thu được \(x^x(\ln x+1)\).

### Bài 6: đạo hàm cấp hai

Với \(y=\sin(x^2)\), tính \(y''\).

**Gợi ý lời giải:** \(y'=2x\cos(x^2)\), nên \(y''=2\cos(x^2)-4x^2\sin(x^2)\).

### Bài 7: không áp dụng máy móc tại 0

Vì sao \(\sqrt{x^2}\) không có đạo hàm tại 0, còn \(|x^2|\) có?

**Gợi ý lời giải:** Hàm thứ nhất bằng \(|x|\), có đạo hàm một phía \(-1\) và 1 tại 0. Hàm thứ hai bằng \(x^2\), có đạo hàm tại 0 bằng 0. Tính khả vi của hàm hợp cần xét đúng biểu thức và điểm.

### Bài 8: kiểm tra sai phân đối xứng

Tính \((|h|-|-h|)/(2h)\) với \(h\ne0\). Kết quả đó có chứng minh \((|x|)'\) tại 0 bằng 0 không?

**Gợi ý lời giải:** Thương bằng 0 nhưng không chứng minh đạo hàm. Định nghĩa đạo hàm tại 0 dùng \(|h|/h\), có hai giới hạn một phía khác nhau.

### Bài 9: thay đơn vị góc

Nếu \(F(d)=\sin(\pi d/180)\), đạo hàm theo số đo độ \(d\) là gì?

**Gợi ý lời giải:** \((\pi/180)\cos(\pi d/180)\). Hệ số chuyển sang radian là đạo hàm của hàm trong.

## 23. Những điểm cần ghi nhớ

Các quy tắc tổng, tích và thương cho phép kết hợp đạo hàm của các thành phần, nhưng phải giữ điều kiện khả vi và miền xác định. Quy tắc dây chuyền nhân tốc độ thay đổi qua từng tầng và đánh giá đạo hàm ngoài tại đúng giá trị của hàm trong.

Một biểu thức lớn nên được đọc theo cấu trúc phép toán, không chỉ theo hình thức các ký hiệu. Điểm ghép, giá trị tuyệt đối, căn, logarit và mẫu bằng 0 cần được kiểm tra riêng thay vì dùng công thức ngoài miền.

Quy tắc dây chuyền còn mô tả cách truyền đạo hàm qua đồ thị tính toán. Đạo hàm ký hiệu, sai phân hữu hạn và vi phân tự động có những vai trò khác nhau; kết quả số cần được hiểu cùng giả thiết trơn và giới hạn của số học máy.
