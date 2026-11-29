# Khai triển Taylor và phần dư xấp xỉ

Một hàm phức tạp có thể được thay gần một điểm bằng một đa thức dễ tính. Nhưng một công thức đa thức tự nó chưa cho biết xấp xỉ tốt đến đâu, đúng trên khoảng nào hoặc cần bao nhiêu số hạng. Phần dư Taylor trả lời những câu hỏi đó bằng các điều kiện đạo hàm và những cận sai số cụ thể.

Bài học xây dựng đa thức Taylor từ việc khớp các đạo hàm, trình bày phần dư Lagrange và phần dư tích phân, rồi áp dụng vào việc chọn bậc, phân tích sai số số học và giải thích một số công thức trong thuật toán. Cần giữ rõ sự khác nhau giữa khai triển hữu hạn có phần dư và chuỗi vô hạn bằng chính hàm.

## 1. Từ xấp xỉ tuyến tính đến đa thức bậc cao

Nếu \(f\) khả vi tại \(a\), ta có:

\[
f(a+h)=f(a)+f'(a)h+o(h).
\]

Hai hạng đầu tạo tiếp tuyến tại \(a\). Khi có các đạo hàm cấp cao hơn, có thể bổ sung độ cong và những biến thiên tinh hơn bằng các lũy thừa của \(h\).

Đa thức Taylor bậc không quá \(n\) tại \(a\) là:

\[
\boxed{
T_{n,a}(x)=\sum_{k=0}^{n}\frac{f^{(k)}(a)}{k!}(x-a)^k.
}
\]

Ở đây \(f^{(0)}=f\), \(0!=1\). Nếu tâm \(a=0\), còn gọi là đa thức Maclaurin.

Phần dư được định nghĩa bằng sai lệch thật:

\[
\boxed{R_{n,a}(x)=f(x)-T_{n,a}(x).}
\]

Vì vậy đẳng thức \(f=T_{n,a}+R_{n,a}\) luôn đúng tại những điểm hàm và đa thức được xác định. Nội dung của định lý Taylor là mô tả hoặc khống chế \(R_{n,a}\), không phải chỉ đặt tên cho sai lệch.

## 2. Vì sao hệ số có dạng đạo hàm chia giai thừa?

Xét đa thức viết theo tâm \(a\):

\[
p(x)=c_0+c_1(x-a)+\cdots+c_n(x-a)^n.
\]

Muốn nó khớp giá trị và các đạo hàm của \(f\) tại \(a\):

\[
p^{(j)}(a)=f^{(j)}(a),\qquad j=0,\ldots,n.
\]

Khi lấy đạo hàm cấp \(j\) rồi thay \(x=a\), các hạng bậc thấp hơn đã biến mất, còn các hạng bậc cao hơn vẫn chứa thừa số \(x-a\). Chỉ hạng bậc \(j\) còn lại:

\[
p^{(j)}(a)=j!c_j.
\]

Do đó:

\[
c_j=\frac{f^{(j)}(a)}{j!}.
\]

Đây cũng là chứng minh tính duy nhất của đa thức bậc không quá \(n\) khớp các đạo hàm tới cấp \(n\) tại tâm. Nó không khẳng định Taylor là đa thức tối ưu theo mọi tiêu chí sai số trên một khoảng; mục tiêu ở đây là khớp thông tin vi phân tại một điểm.

Nếu một số đạo hàm bằng 0, bậc thực tế của \(T_{n,a}\) có thể nhỏ hơn \(n\). Tên gọi bậc \(n\) thường chỉ mức cắt của công thức, không buộc hệ số \((x-a)^n\) khác 0.

## 3. Vai trò của tâm khai triển

Đặt \(h=x-a\). Độ lớn của \(h\) là khoảng cách từ điểm cần tính đến tâm. Với một cận đạo hàm cố định, phần dư thường chứa lũy thừa của \(|h|\), nên chọn tâm gần điểm cần xấp xỉ có thể giảm sai số.

Ví dụ với \(f(x)=x^3\), tại \(a=1\):

\[
f(1)=1,\quad f'(1)=3,\quad f''(1)=6,\quad f'''(1)=6.
\]

Vì vậy:

\[
x^3=1+3(x-1)+3(x-1)^2+(x-1)^3.
\]

Đa thức Taylor cấp hai là:

\[
T_{2,1}(x)=1+3(x-1)+3(x-1)^2,
\]

với phần dư chính xác \(R_{2,1}(x)=(x-1)^3\). Tại \(x=1{,}1\), phần dư bằng \(0{,}001\); tại \(x=2\), nó bằng 1.

Cùng một đa thức có thể rất tốt gần tâm và kém hơn ở xa. Một phát biểu sai số phải gắn với vùng đầu vào, không chỉ với tên hàm và bậc đa thức.

## 4. Định lý Taylor với phần dư Lagrange

Một giả thiết đủ thuận tiện là \(f\) có đạo hàm liên tục tới cấp \(n+1\) trên một khoảng mở chứa đoạn nối \(a\) và \(x\). Khi \(x\ne a\), tồn tại \(\xi\) nằm giữa \(a\) và \(x\) sao cho:

\[
\boxed{
f(x)=T_{n,a}(x)
+\frac{f^{(n+1)}(\xi)}{(n+1)!}(x-a)^{n+1}.
}
\]

Điểm \(\xi\) có thể phụ thuộc vào \(x\), \(a\), \(n\) và hàm \(f\). Định lý không nói \(\xi=a\), không cung cấp nó bằng một công thức đơn giản và không cho phép tùy ý chọn một điểm thuận lợi.

Nếu có cận:

\[
|f^{(n+1)}(t)|\le M
\]

trên toàn đoạn giữa \(a,x\), ta thu được:

\[
\boxed{|R_{n,a}(x)|\le
\frac{M}{(n+1)!}|x-a|^{n+1}.}
\]

Tại \(x=a\), phần dư bằng 0 trực tiếp. Công thức cận áp dụng cho cả \(x>a\) và \(x<a\) nhờ giá trị tuyệt đối.

Cận trên có thể không sắc. Nếu cận lớn hơn mức sai số yêu cầu, chỉ có nghĩa nó chưa chứng nhận được độ chính xác đó, không tự chứng minh sai số thật lớn.

## 5. Ý tưởng chứng minh bằng định lý Rolle

Cố định \(x\ne a\), đặt \(R=f(x)-T_{n,a}(x)\) và xây dựng:

\[
H(t)=f(t)-T_{n,a}(t)
-\frac{R}{(x-a)^{n+1}}(t-a)^{n+1}.
\]

Theo cách dựng:

\[
H(a)=H(x)=0,
\qquad
H^{(j)}(a)=0\quad(j=1,\ldots,n).
\]

Áp dụng Rolle lặp lại trên những đoạn phù hợp cho thấy có một \(\xi\) giữa \(a\) và \(x\) với \(H^{(n+1)}(\xi)=0\). Vì đạo hàm cấp \(n+1\) của \(T_{n,a}\) bằng 0:

\[
0=f^{(n+1)}(\xi)
-\frac{(n+1)!R}{(x-a)^{n+1}}.
\]

Giải theo \(R\) thu được phần dư Lagrange.

Cách chứng minh cho thấy vì sao khớp \(n\) cấp đạo hàm tại tâm dẫn đến phần dư chứa lũy thừa bậc \(n+1\). Các giả thiết trơn bảo đảm được dùng Rolle ở những cấp cần thiết.

## 6. Phần dư tích phân

Với giả thiết đạo hàm liên tục tới cấp \(n+1\), một biểu thức chính xác khác là:

\[
\boxed{
R_{n,a}(x)=\frac1{n!}\int_a^x f^{(n+1)}(t)(x-t)^n\,dt.
}
\]

Công thức có thể được suy ra bằng định lý cơ bản của giải tích và tích phân từng phần lặp lại. Nó biểu diễn sai số như tổng tích lũy ảnh hưởng của đạo hàm cấp cao trên cả đoạn.

Nếu \(|f^{(n+1)}(t)|\le M\), lấy trị tuyệt đối và tính tích phân của độ lớn hạt nhân cho cùng cận:

\[
|R_{n,a}(x)|\le\frac{M}{(n+1)!}|x-a|^{n+1}.
\]

Dạng tích phân đặc biệt hữu ích để xét dấu. Với \(n=1\), \(x>a\) và \(f''(t)\ge0\) trên đoạn, ta có:

\[
f(x)-f(a)-f'(a)(x-a)
=\int_a^x f''(t)(x-t)\,dt\ge0.
\]

Đồ thị nằm trên tiếp tuyến trong trường hợp này. Cận đạo hàm và dấu đạo hàm có thể cung cấp những thông tin khác nhau: một bên khống chế độ lớn, bên kia xác định chiều của sai lệch.

## 7. Dạng Peano và ký hiệu bậc sai số

Nếu \(f\) có đạo hàm liên tục tới cấp \(n\) trong một lân cận của \(a\), với \(n\ge1\), thì:

\[
f(a+h)=\sum_{k=0}^n\frac{f^{(k)}(a)}{k!}h^k+o(h^n)
\qquad(h\to0).
\]

Dạng này không yêu cầu thêm một đạo hàm cấp \(n+1\) liên tục, nhưng không tự cung cấp một cận số cụ thể như \(M|h|^{n+1}/(n+1)!\).

Hai ký hiệu cần phân biệt:

- \(R(h)=O(h^p)\): tồn tại \(C,\delta>0\) sao cho \(|R(h)|\le C|h|^p\) khi \(0<|h|<\delta\).
- \(R(h)=o(h^p)\): \(R(h)/h^p\to0\) khi \(h\to0\), \(h\ne0\).

Ký hiệu \(O\) diễn tả bị chặn theo bậc; \(o\) diễn tả nhỏ hơn hẳn theo tỉ số giới hạn. Cả hai là phát biểu cục bộ khi \(h\to0\), không tự xác định một cận đồng nhất trên toàn trục thực.

Nếu đạo hàm cấp \(n+1\) bị chặn gần tâm, Lagrange cho \(R_{n,a}(a+h)=O(h^{n+1})\), nên cũng là \(o(h^n)\). Nhưng việc biết \(o(h^n)\) một mình không đủ để thay bằng mọi cận bậc \(n+1\) mong muốn.

## 8. Ví dụ hàm mũ và chọn bậc theo sai số

Với \(f(x)=e^x\), mọi đạo hàm đều là \(e^x\). Tại tâm 0:

\[
T_{n,0}(x)=1+x+\frac{x^2}{2!}+\cdots+\frac{x^n}{n!}.
\]

Trên \(|x|\le0{,}1\), đoạn giữa 0 và \(x\) nằm trong \([-1,1]\), nên có thể dùng cận đơn giản \(e^t\le e<3\). Do đó:

\[
|R_{n,0}(x)|\le\frac{3(0{,}1)^{n+1}}{(n+1)!}
\]

cho mọi đầu vào trong khoảng đó.

Với \(n=3\), cận là:

\[
\frac{3\cdot10^{-4}}{24}=1{,}25\cdot10^{-5}.
\]

Với \(n=4\), cận là:

\[
\frac{3\cdot10^{-5}}{120}=2{,}5\cdot10^{-7}.
\]

Vì vậy bậc 4 đủ để chứng nhận sai số cắt cụt không vượt \(10^{-6}\) trên toàn \([-0{,}1,0{,}1]\) theo cận này. Bậc 3 chưa được cận trên chứng nhận ở mức đó; chưa thể từ đó kết luận mọi đầu vào đều sai quá \(10^{-6}\).

Tại \(x=0{,}1\):

\[
T_{3,0}(0{,}1)=1{,}105166666\ldots
\]

gần \(e^{0{,}1}\). Điều đáng tin cậy trong phân tích không chỉ là sự gần nhau của hai số in ra, mà là cận phần dư chứng minh cho mọi đầu vào đã nêu.

## 9. Hàm lượng giác và các hệ số bằng 0

Các đạo hàm của \(\sin x\), \(\cos x\) lặp chu kỳ, và trị tuyệt đối đều không vượt quá 1. Với góc theo radian:

\[
\sin x=x-\frac{x^3}{3!}+\frac{x^5}{5!}+\cdots,
\]

\[
\cos x=1-\frac{x^2}{2!}+\frac{x^4}{4!}-\cdots.
\]

Để xem các biểu thức hữu hạn với cận rõ ràng, xét:

\[
\sin x\approx x-\frac{x^3}{6}.
\]

Đa thức Taylor cấp 4 của \(\sin\) tại 0 vẫn là \(x-x^3/6\), vì hệ số bậc 4 bằng 0. Dùng đạo hàm cấp 5 có độ lớn không vượt 1 cho:

\[
\left|\sin x-x+\frac{x^3}{6}\right|
\le\frac{|x|^5}{120}.
\]

Tương tự, đa thức Taylor cấp 3 của \(\cos\) là \(1-x^2/2\), nên:

\[
\left|\cos x-1+\frac{x^2}{2}\right|
\le\frac{|x|^4}{24}.
\]

Việc tận dụng hệ số bằng 0 có thể tạo một cận tốt hơn so với chỉ nhìn bậc lớn nhất đang xuất hiện rồi dừng ở cấp đó.

Các cận này đúng trên đoạn xét, nhưng ở xa tâm chúng có thể rất lớn và không hữu ích. Trong tính lượng giác, giảm đối số về một khoảng thích hợp là một bước khác với bản thân định lý phần dư.

## 10. Một phần dư chính xác: cấp số nhân hữu hạn

Với \(x\ne1\):

\[
\frac1{1-x}
=1+x+\cdots+x^n+\frac{x^{n+1}}{1-x}.
\]

Đây là đẳng thức hữu hạn, có thể kiểm tra bằng cách nhân hai vế với \(1-x\). Đa thức đầu cũng là Taylor tại 0, và:

\[
R_{n,0}(x)=\frac{x^{n+1}}{1-x}.
\]

Trên \(|x|\le r<1\):

\[
|R_{n,0}(x)|\le\frac{r^{n+1}}{1-r}.
\]

Khi \(n\to\infty\), cận tiến về 0, nên chuỗi vô hạn bằng hàm trên khoảng \(|x|<1\).

Đẳng thức hữu hạn vẫn đúng tại \(x=2\), nhưng phần dư lúc đó không tiến về 0 khi tăng \(n\). Vì vậy không thể suy từ việc có các đa thức Taylor mọi cấp sang việc chuỗi Taylor hội tụ tới hàm tại mọi điểm.

Miền xác định của hàm và miền hội tụ của chuỗi Taylor quanh một tâm là hai khái niệm khác nhau. Hàm \(1/(1-x)\) được xác định ở nhiều điểm ngoài \((-1,1)\), nhưng chuỗi tại 0 không biểu diễn nó ở những điểm đó.

## 11. Logarit và một cận qua tích phân

Trên \(x>-1\), đa thức Taylor của \(\ln(1+x)\) tại 0 là:

\[
T_{n,0}(x)=x-\frac{x^2}{2}+\frac{x^3}{3}-\cdots+
\frac{(-1)^{n+1}x^n}{n},\qquad n\ge1.
\]

Từ đẳng thức cấp số nhân hữu hạn cho \(1/(1+t)\), tích phân từ 0 đến \(x\) cho phần dư:

\[
R_{n,0}(x)=(-1)^n\int_0^x\frac{t^n}{1+t}\,dt.
\]

Với \(0\le x\le1\), mẫu ít nhất bằng 1, nên:

\[
|R_{n,0}(x)|\le\frac{x^{n+1}}{n+1}.
\]

Dấu phần dư cũng được xác định bởi \((-1)^n\) khi \(x>0\). Các đa thức liên tiếp nằm luân phiên hai phía của giá trị thật.

Trên một khoảng đối xứng \(|x|\le r<1\), dùng \(1+t\ge1-r\) trên đoạn giữa 0 và \(x\) cho:

\[
|R_{n,0}(x)|\le\frac{|x|^{n+1}}{(n+1)(1-r)}.
\]

Cách khai thác biểu thức tích phân cụ thể có thể cho cận hữu ích hơn một cận đạo hàm thô. Không phải mọi bài toán đều có một dạng phần dư dễ tính như vậy, nhưng khi có, nó cung cấp cả độ lớn và dấu sai lệch.

Cận “sai số không quá số hạng kế tiếp” cần được chứng minh bằng cấu trúc thích hợp, chẳng hạn một chuỗi luân phiên có độ lớn số hạng giảm về 0. Nó không phải quy tắc đúng cho mọi đa thức Taylor chỉ vì có thể viết thêm một số hạng.

## 12. Xấp xỉ căn bậc hai và điều kiện gần biên miền

Với \(f(x)=\sqrt{1+x}\), \(x>-1\), tại 0:

\[
f(0)=1,\qquad f'(0)=\frac12,\qquad f''(0)=-\frac14.
\]

Đa thức cấp hai là:

\[
T_{2,0}(x)=1+\frac x2-\frac{x^2}{8}.
\]

Đạo hàm cấp ba:

\[
f'''(t)=\frac3{8(1+t)^{5/2}}.
\]

Trên \(|x|\le r<1\), toàn đoạn nối 0 với \(x\) có \(1+t\ge1-r\), nên:

\[
\boxed{
\left|\sqrt{1+x}-1-\frac x2+\frac{x^2}{8}\right|
\le\frac{|x|^3}{16(1-r)^{5/2}}.
}
\]

Cận lớn lên khi \(r\) tiến gần 1 từ dưới, vì đạo hàm cấp cao có thể lớn gần biên \(x=-1\). Một đa thức cục bộ không mang cùng mức bảo đảm trên mọi khoảng nằm trong miền xác định.

Ví dụ để xấp xỉ \(\sqrt{1{,}04}\), đặt \(x=0{,}04\), cho giá trị đa thức:

\[
1+0{,}02-\frac{0{,}04^2}{8}=1{,}0198.
\]

Có thể chọn \(r=0{,}04\) hoặc một cận khoảng thuận tiện lớn hơn nhưng dưới 1 để chứng nhận sai số. Khoảng nhỏ hơn tạo cận đạo hàm tốt hơn trong ví dụ này.

## 13. Từ đa thức hữu hạn đến chuỗi Taylor

Nếu có mọi đạo hàm tại \(a\), ta có thể viết chuỗi hình thức:

\[
\sum_{k=0}^{\infty}\frac{f^{(k)}(a)}{k!}(x-a)^k.
\]

Để kết luận chuỗi này bằng \(f(x)\), cần:

\[
\boxed{R_{n,a}(x)\to0\quad\text{khi }n\to\infty.}
\]

Có ba câu hỏi khác nhau:

1. Các hệ số Taylor có tồn tại ở mọi cấp không?
2. Chuỗi được tạo từ những hệ số đó có hội tụ tại điểm đang xét không?
3. Nếu hội tụ, tổng có đúng bằng hàm ban đầu không?

Không thể gộp cả ba thành một kết luận chỉ từ việc hàm có nhiều đạo hàm.

Với \(e^x\) và \(x\) cố định, đạo hàm trên đoạn từ 0 đến \(x\) bị chặn bởi \(e^{|x|}\). Cận phần dư:

\[
|R_{n,0}(x)|\le e^{|x|}\frac{|x|^{n+1}}{(n+1)!}
\]

tiến về 0. Thật vậy, tỉ số hai lượng \(|x|^k/k!\) liên tiếp là \(|x|/(k+1)\), cuối cùng nhỏ hơn một hằng số dưới 1. Vì vậy chuỗi mũ biểu diễn hàm trên toàn trục thực.

Với những hàm khác, miền hội tụ có thể nhỏ hơn. Cấp số nhân ở phần trước cho ví dụ chuỗi tại 0 chỉ bằng \(1/(1-x)\) trên \(|x|<1\).

## 14. Hàm trơn không nhất thiết bằng chuỗi Taylor của nó

Xét:

\[
f(x)=\begin{cases}
e^{-1/x^2},&x\ne0,\\
0,&x=0.
\end{cases}
\]

Hàm có đạo hàm mọi cấp trên \(\mathbb R\), và:

\[
f^{(k)}(0)=0\qquad\text{với mọi }k\ge0.
\]

Ý tưởng kiểm tra là mỗi đạo hàm ở \(x\ne0\) có dạng một đa thức theo \(1/x\) nhân với \(e^{-1/x^2}\). Với mọi số nguyên \(p\ge0\):

\[
\frac{e^{-1/x^2}}{|x|^p}\to0\qquad(x\to0),
\]

vì hàm mũ giảm nhanh hơn mọi lũy thừa của \(1/|x|\). Dùng giới hạn này trong thương sai phân tại 0 cho thấy từng đạo hàm kế tiếp đều bằng 0; đồng thời các đạo hàm liên tục tại đó.

Do đó mọi đa thức Taylor tại 0 đều bằng 0, và chuỗi Taylor có tổng bằng 0 với mọi \(x\). Nhưng \(f(x)>0\) khi \(x\ne0\).

Ví dụ này không mâu thuẫn định lý Taylor hữu hạn. Với mỗi cấp cố định, phần dư vẫn có biểu diễn và tính chất cục bộ tương ứng. Điều thất bại là phần dư không tiến về 0 khi tăng cấp tại một điểm \(x\ne0\) cố định: vì đa thức luôn bằng 0, phần dư luôn bằng \(f(x)\).

Một hàm bằng chuỗi Taylor của nó trong một lân cận được gọi là giải tích tại tâm đó. Trơn mọi cấp và giải tích là hai yêu cầu khác nhau trên số thực.

## 15. Cận điểm và cận đồng nhất trên một khoảng

Một cận tại \(x\) cụ thể có thể dùng đạo hàm trên đoạn nối tâm với đúng điểm đó. Nếu muốn một đa thức dùng cho mọi đầu vào \(|x-a|\le r\), phải khống chế đạo hàm trên toàn khoảng:

\[
M_{n+1}=\max_{|t-a|\le r}|f^{(n+1)}(t)|,
\]

khi các giả thiết bảo đảm cực đại tồn tại. Khi đó:

\[
\sup_{|x-a|\le r}|R_{n,a}(x)|
\le\frac{M_{n+1}r^{n+1}}{(n+1)!}.
\]

Đây là bảo đảm đồng nhất cho vùng đầu vào, hữu ích khi một hàm xấp xỉ trong chương trình phải đáp ứng hợp đồng sai số trên cả một khoảng.

Để chọn cấp, có thể xét lần lượt \(n\) và tìm một cấp thỏa:

\[
\frac{M_{n+1}r^{n+1}}{(n+1)!}\le\varepsilon.
\]

Lưu ý \(M_{n+1}\) có thể phụ thuộc \(n\). Không được giả sử tử luôn có cùng một hằng số cho mọi cấp nếu chưa có cận như vậy.

Nếu một cận đồng nhất chưa đủ nhỏ, có thể tăng cấp, thu hẹp khoảng hoặc đổi tâm. Thay đổi nào phù hợp phụ thuộc chi phí tính hệ số, số lần đánh giá và mục tiêu chính xác.

## 16. Sai số tuyệt đối và sai số tương đối

Cận Lagrange trực tiếp khống chế sai số tuyệt đối:

\[
|f(x)-T_{n,a}(x)|\le E.
\]

Nếu \(f(x)\ne0\), sai số tương đối là:

\[
\frac{|f(x)-T_{n,a}(x)|}{|f(x)|}.
\]

Muốn bảo đảm một mức tương đối, cần kiểm soát mẫu. Nếu trên vùng xét có \(|f(x)|\ge m>0\), thì sai số tương đối không vượt \(E/m\).

Gần một nghiệm của \(f\), sai số tuyệt đối nhỏ có thể đi kèm sai số tương đối lớn. Tại \(f(x)=0\), tỉ số tương đối theo công thức đó không xác định; cần một tiêu chí khác hoặc một cách kết hợp sai số tuyệt đối và tương đối.

Ví dụ \(\sin x\approx x\) có sai số tuyệt đối cấp \(|x|^3\) gần 0. Để phân tích sai số tương đối khi \(x\ne0\), phải xét thêm độ lớn của \(\sin x\), không chỉ chia cho một số được mặc định là 1.

Nếu \(f\) có đại lượng vật lý, hệ số \(f^{(k)}(a)\) mang đơn vị đầu ra chia cho đơn vị đầu vào mũ \(k\); nhân với \((x-a)^k\) làm mỗi hạng trở về cùng đơn vị đầu ra. Kiểm tra này giúp phát hiện một số công thức thiếu thừa số hoặc sai tâm.

## 17. Tính đa thức bằng sơ đồ Horner

Với \(h=x-a\), viết:

\[
T_{n,a}(x)=c_0+c_1h+\cdots+c_nh^n.
\]

Sơ đồ Horner tổ chức lại thành:

\[
T_{n,a}(x)=c_0+h(c_1+h(c_2+\cdots+h c_n)\cdots).
\]

Mã giả:

```text
HORNER(coefficients, h):
    value = coefficients[n]
    với k từ n - 1 giảm xuống 0:
        value = coefficients[k] + h * value
    trả về value
```

Cách này dùng \(n\) phép nhân và \(n\) phép cộng, thời gian \(O(n)\), vùng nhớ phụ \(O(1)\) nếu các hệ số đã được lưu. Nó tránh tính riêng từng lũy thừa từ đầu.

Một cách khác cho các số hạng của \(e^x\) là truy hồi:

\[
t_0=1,\qquad t_{k+1}=t_k\frac{x}{k+1},
\]

rồi cộng các \(t_k\). Truy hồi tránh dựng giai thừa và lũy thừa riêng, nhưng vẫn cần kiểm soát sai số cộng và tiêu chí dừng.

Tổ chức phép tính tốt không thay thế cận cắt cụt. Một đa thức được đánh giá rất chính xác vẫn có thể là xấp xỉ kém của hàm nếu dùng ngoài vùng đã được chứng nhận.

## 18. Java: đa thức mũ với hợp đồng sai số cắt cụt

Hàm dưới đây đánh giá đa thức Taylor cấp 4 của \(e^x\) tại 0 trên \(|x|\le0{,}1\), nơi đã có cận sai số cắt cụt \(2{,}5\cdot10^{-7}\).

```java
public class TaylorApproximationExample {
    static double expTaylor4(double x) {
        if (!Double.isFinite(x) || Math.abs(x) > 0.1) {
            throw new IllegalArgumentException(
                "Input must be finite and in [-0.1, 0.1]"
            );
        }
        return 1.0 + x * (
            1.0 + x * (
                0.5 + x * (
                    1.0 / 6.0 + x * (1.0 / 24.0)
                )
            )
        );
    }

    static double truncationBound(double x) {
        if (!Double.isFinite(x) || Math.abs(x) > 0.1) {
            throw new IllegalArgumentException(
                "Input must be finite and in [-0.1, 0.1]"
            );
        }
        double h = Math.abs(x);
        return 3.0 * h * h * h * h * h / 120.0;
    }

    public static void main(String[] args) {
        double[] inputs = {-0.1, -0.05, 0.0, 0.05, 0.1};
        for (double x : inputs) {
            double approximation = expTaylor4(x);
            double reference = Math.exp(x);
            double difference = Math.abs(approximation - reference);
            System.out.printf(
                "x=%g, approximation=%.12g, difference=%g, bound=%g%n",
                x, approximation, difference, truncationBound(x)
            );
        }
    }
}
```

Cận toán học đã được chứng minh cho đa thức chính xác với các hệ số hữu tỉ tương ứng. Đoạn mã còn có sai số do biểu diễn hệ số và đánh giá bằng `double`; bản thân phép tính `truncationBound` cũng có làm tròn, không tự là một cận làm tròn hướng ra ngoài được máy chứng nhận.

Đối chiếu vài giá trị với `Math.exp` giúp kiểm tra cài đặt và phát hiện lỗi rõ ràng. Nó không thay chứng minh trên toàn khoảng, và giá trị tham chiếu tính trên máy cũng là một kết quả số hữu hạn độ chính xác.

Nếu cần một hợp đồng chặt cho tổng sai số thực thi, phải cộng thêm cận đánh giá số học hoặc dùng cơ chế tính bao khoảng phù hợp. Phân biệt hai loại sai số giúp báo đúng mức bảo đảm đang có.

## 19. Sai số cắt cụt, làm tròn và lựa chọn bậc

Gọi \(\widehat T_n(x)\) là giá trị đa thức do chương trình trả về. Ta có:

\[
|f(x)-\widehat T_n(x)|
\le|f(x)-T_n(x)|+|T_n(x)-\widehat T_n(x)|.
\]

Hạng thứ nhất là sai số cắt cụt; hạng thứ hai là sai số đánh giá số học. Tăng bậc có thể giảm cắt cụt nhưng cũng thêm phép tính, các hệ số nhỏ hoặc sự triệt tiêu. Không thể khẳng định mọi chương trình Taylor chính xác hơn chỉ bằng cách thêm số hạng vô hạn trên một kiểu số cố định.

Một ví dụ quan trọng là tính \(e^x-1\) khi \(x\) rất nhỏ. Tính \(e^x\) gần 1 rồi trừ 1 có thể mất chữ số có nghĩa. Biểu thức:

\[
x+\frac{x^2}{2!}+\frac{x^3}{3!}+\cdots
\]

nhắm trực tiếp vào đại lượng nhỏ cần tìm, tránh phép trừ hai số gần nhau trong cách đánh giá đó. Tương tự, \(\ln(1+x)\) cần được tính cẩn thận khi phép cộng \(1+x\) có thể mất thông tin về \(x\).

Một cận phần dư theo biến thực \(x\) cũng không tự bao gồm sai số đầu vào. Nếu chương trình thực sự nhận \(\widehat x=x+\delta x\), còn có sai lệch do thay đầu vào. Có thể dùng xấp xỉ bậc nhất hoặc định lý giá trị trung bình để phân tích ảnh hưởng này riêng.

## 20. Taylor trong phân tích thuật toán số

### Sai phân trung tâm

Giả sử \(f\) có đạo hàm liên tục tới cấp 3 quanh \(a\), và \(|f'''|\le M\) trên đoạn từ \(a-h\) đến \(a+h\), với \(h>0\). Taylor cấp hai tại \(a\) cho:

\[
f(a+h)=f(a)+hf'(a)+\frac{h^2}{2}f''(a)+R_+,
\]

\[
f(a-h)=f(a)-hf'(a)+\frac{h^2}{2}f''(a)+R_-,
\]

với \(|R_+|,|R_-|\le Mh^3/6\). Lấy hiệu và chia cho \(2h\):

\[
\boxed{
\left|\frac{f(a+h)-f(a-h)}{2h}-f'(a)\right|
\le\frac{Mh^2}{6}.
}
\]

Đây là cận sai số cắt cụt bậc hai. Khi tính trên máy, phép trừ và chia cho \(h\) còn khuếch đại sai số làm tròn, nên \(h\) càng nhỏ không luôn càng tốt.

### Bước Newton

Để tìm nghiệm \(f(x)=0\), tuyến tính hóa tại \(x_k\):

\[
f(x_k+s)\approx f(x_k)+f'(x_k)s.
\]

Cho vế phải bằng 0 dẫn đến:

\[
x_{k+1}=x_k-\frac{f(x_k)}{f'(x_k)}.
\]

Taylor giải thích nguồn gốc công thức, nhưng không tự chứng minh hội tụ từ mọi điểm xuất phát. Cần thêm điều kiện về đạo hàm, nghiệm và phần dư; nếu \(f'(x_k)=0\), công thức còn không được xác định.

Các ví dụ cho thấy phần dư là cầu nối giữa một công thức xấp xỉ và tuyên bố về độ chính xác hoặc hội tụ của thuật toán.

## 21. Quy trình xây dựng một xấp xỉ có thể kiểm tra

Có thể thực hiện theo các bước:

1. Xác định hàm, miền, tâm \(a\), vùng đầu vào và đại lượng cần xấp xỉ.
2. Chọn tiêu chí sai số tuyệt đối hoặc tương đối.
3. Tính các đạo hàm tại tâm và lập đúng các hệ số có giai thừa.
4. Chọn dạng phần dư phù hợp và kiểm tra giả thiết trơn trên toàn đoạn cần dùng.
5. Tìm cận đạo hàm hoặc biểu thức phần dư, rồi chọn cấp đủ để chứng nhận sai số.
6. Tổ chức đánh giá đa thức bằng Horner hoặc một truy hồi thích hợp.
7. Tách sai số cắt cụt khỏi sai số đầu vào và số học máy.
8. Nếu phát biểu về chuỗi vô hạn, chứng minh phần dư tiến về 0 thay vì chỉ nêu nhiều số hạng.

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Có đa thức Taylor thì xấp xỉ đúng trên mọi khoảng | Cận phụ thuộc vùng đầu vào và đạo hàm trên đoạn |
| \(\xi\) trong phần dư có thể tùy chọn | Định lý chỉ bảo đảm tồn tại một điểm thích hợp |
| Sai số luôn nhỏ hơn số hạng kế tiếp | Cần điều kiện hoặc chứng minh riêng |
| Bậc cao hơn luôn cho giá trị máy tốt hơn | Cần xét cả cắt cụt và làm tròn |
| Hàm có mọi đạo hàm thì bằng chuỗi Taylor | Có hàm trơn không giải tích |
| Cận lớn hơn dung sai chứng minh sai số thật vượt dung sai | Chỉ cho thấy cận chưa đủ để chứng nhận |
| Sai số tuyệt đối nhỏ thì tương đối cũng nhỏ | Cần kiểm soát độ lớn của giá trị thật |
| Thử vài điểm thay được chứng minh trên cả khoảng | Các phép thử hữu hạn chỉ kiểm tra những điểm đã xét |

## 22. Bài tập tự kiểm tra

### Bài 1: hệ số và tâm

Lập \(T_{2,1}(x)\) cho \(f(x)=x^3\) và tìm phần dư chính xác.

**Gợi ý lời giải:** \(T_{2,1}(x)=1+3(x-1)+3(x-1)^2\); phần dư là \((x-1)^3\).

### Bài 2: cận mũ

Dùng \(|f^{(5)}(t)|<3\) trên \([-0{,}1,0{,}1]\) để chặn sai số đa thức Taylor cấp 4 của \(e^x\) tại 0.

**Gợi ý lời giải:** \(|R_4(x)|\le3|x|^5/120\le2{,}5\cdot10^{-7}\) trên khoảng đó.

### Bài 3: hệ số bằng 0

Vì sao có thể dùng phần dư cấp 4 để chặn sai số của đa thức \(x-x^3/6\) đối với \(\sin x\)?

**Gợi ý lời giải:** Hệ số bậc 4 của Taylor \(\sin\) tại 0 bằng 0, nên \(T_4\) vẫn là đa thức đó. Đạo hàm cấp 5 có độ lớn không vượt 1, cho cận \(|x|^5/120\).

### Bài 4: cận cấp số nhân

Trên \(|x|\le1/2\), chặn phần dư sau tổng \(1+x+\cdots+x^n\) của \(1/(1-x)\).

**Gợi ý lời giải:** \(|R_n(x)|\le(1/2)^{n+1}/(1-1/2)=2^{-n}\). Muốn cận không quá \(10^{-3}\), \(n=10\) là đủ vì \(2^{-10}<10^{-3}\).

### Bài 5: xấp xỉ căn

Lập đa thức cấp hai cho \(\sqrt{1+x}\) tại 0. Điều gì xảy ra với cận đạo hàm khi vùng xét tiến gần \(x=-1\)?

**Gợi ý lời giải:** Đa thức là \(1+x/2-x^2/8\). Đạo hàm cấp ba chứa \((1+x)^{-5/2}\), nên cận có thể lớn lên mạnh khi khoảng tiến gần biên đó.

### Bài 6: hữu hạn và vô hạn

Nếu \(f\) có đạo hàm mọi cấp tại 0, có thể kết luận chuỗi Taylor bằng \(f\) quanh 0 không?

**Gợi ý lời giải:** Không. Cần chứng minh phần dư tiến về 0. Hàm bằng \(e^{-1/x^2}\) khi \(x\ne0\), bằng 0 tại 0, có mọi hệ số Taylor bằng 0 nhưng dương ở mọi điểm khác 0.

### Bài 7: ý nghĩa của cận trên

Một cận Lagrange cho \(|R_n(x)|\le10^{-2}\), trong khi dung sai yêu cầu là \(10^{-4}\). Có chứng minh được xấp xỉ sai quá dung sai không?

**Gợi ý lời giải:** Không. Cận chưa đủ chứng nhận; sai số thật vẫn có thể nhỏ hơn \(10^{-4}\). Cần cận sắc hơn, cấp khác hoặc thông tin bổ sung.

### Bài 8: tổng sai số

Nếu sai số cắt cụt không quá \(E_T\) và sai số đánh giá đa thức không quá \(E_F\), cận tổng đơn giản là gì?

**Gợi ý lời giải:** Bất đẳng thức tam giác cho tổng sai số không quá \(E_T+E_F\). Nếu còn sai số đầu vào, cần phân tích và cộng thêm đóng góp tương ứng.

### Bài 9: sai phân trung tâm

Với \(|f'''|\le M\) trên đoạn thích hợp, cận cắt cụt của \([f(a+h)-f(a-h)]/(2h)\) là gì? Cận đó đã bao gồm sai số dấu phẩy động chưa?

**Gợi ý lời giải:** Không quá \(Mh^2/6\). Nó chưa bao gồm sai số đánh giá hàm, phép trừ và phép chia trên máy.

## 23. Những điểm cần ghi nhớ

Đa thức Taylor khớp các đạo hàm tại tâm; phần dư đo sai lệch giữa hàm và đa thức. Dạng Lagrange hoặc tích phân cùng các cận đạo hàm biến công thức xấp xỉ thành một bảo đảm sai số trên vùng đã nêu.

Khai triển hữu hạn không đồng nghĩa chuỗi vô hạn bằng hàm. Muốn chuyển sang chuỗi, cần phần dư tiến về 0; tính trơn mọi cấp một mình chưa đủ.

Trong tính toán, bậc, tâm, vùng đầu vào và cách đánh giá cùng quyết định hiệu quả xấp xỉ. Cần tách sai số cắt cụt, làm tròn và đầu vào, rồi chọn tiêu chí tuyệt đối hoặc tương đối phù hợp với mục tiêu của chương trình.
