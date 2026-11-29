# Giới hạn hàm và giới hạn dãy

Giới hạn mô tả hành vi khi đầu vào tiến gần một điểm, khi chỉ số tăng không ngừng hoặc khi kích thước bài toán trở nên rất lớn. Nó cho phép nói chính xác rằng một sai số có thể nhỏ tùy ý, dù không có bước hữu hạn nào làm sai số bằng 0.

Trong khoa học máy tính, ý tưởng này xuất hiện ở thuật toán lặp, xấp xỉ số và phân tích tăng trưởng. Bài học xây dựng giới hạn dãy và giới hạn hàm bằng các lượng từ, giải thích mối liên hệ giữa chúng, đồng thời phân biệt chứng minh hội tụ với quan sát một số giá trị trên máy.

## 1. “Tiến gần” cần một điều kiện chính xác

Dãy \(a_n=1/n\), \(n\ge1\), có các giá trị:

\[
1,\frac12,\frac13,\frac14,\ldots
\]

Không số hạng nào bằng 0, nhưng có thể làm tất cả các số hạng về sau nằm trong bất kỳ khoảng nhỏ nào quanh 0. Đây là ý nghĩa của:

\[
\lim_{n\to\infty}a_n=0.
\]

Trong khi đó, với hàm \(f(x)=x+1\), các giá trị \(f(x)\) tiến gần 2 khi \(x\) tiến gần 1:

\[
\lim_{x\to1}f(x)=2.
\]

Hai tình huống có cùng mục tiêu là kiểm soát sai số đầu ra, nhưng cách kiểm soát đầu vào khác nhau:

- Với dãy, chọn chỉ số đủ lớn.
- Với hàm gần một điểm, chọn đầu vào đủ gần điểm đó.

Cụm từ “đủ lớn” hoặc “đủ gần” phải phụ thuộc vào mức sai số được yêu cầu, và phải kiểm soát mọi giá trị phù hợp về sau chứ không chỉ một vài giá trị thuận lợi.

## 2. Định nghĩa giới hạn dãy bằng epsilon–\(N\)

Một dãy số thực là một hàm trên các chỉ số tự nhiên, thường viết \((a_n)_{n\ge1}\). Dãy hội tụ tới \(L\in\mathbb R\) nếu:

\[
\boxed{
\forall\varepsilon>0\;\exists N\in\mathbb N\;
\forall n\ge N:\ |a_n-L|<\varepsilon.
}
\]

Viết \(a_n\to L\) hoặc \(\lim_{n\to\infty}a_n=L\). Ở đây:

- \(\varepsilon\) là mức sai số tùy ý do yêu cầu đặt ra.
- \(N\) có thể phụ thuộc vào \(\varepsilon\).
- Một khi chọn \(N\), mọi \(n\ge N\) đều phải thỏa bất đẳng thức.

Không đủ nếu chỉ có vô hạn số hạng gần \(L\). Dãy \((-1)^n\) có vô hạn số hạng bằng 1, nhưng cũng có vô hạn số hạng bằng \(-1\); nó không hội tụ tới 1.

Thay đổi hữu hạn số hạng đầu không làm đổi giới hạn. Định nghĩa chỉ quan tâm phần đuôi đủ xa của dãy, không buộc mọi số hạng từ đầu đều phải gần \(L\).

## 3. Chứng minh \(1/n\to0\)

Cho một \(\varepsilon>0\) bất kỳ. Cần chọn \(N\) sao cho:

\[
n\ge N\Rightarrow\frac1n<\varepsilon.
\]

Chọn một số nguyên \(N>1/\varepsilon\), chẳng hạn:

\[
N=\left\lfloor\frac1\varepsilon\right\rfloor+1.
\]

Khi \(n\ge N\):

\[
\left|\frac1n-0\right|
=\frac1n\le\frac1N<\varepsilon.
\]

Đây là chứng minh cho mọi mức sai số, không chỉ kiểm tra vài giá trị. Nó đồng thời cung cấp một cận thực dụng: muốn sai số nhỏ hơn \(10^{-3}\), chỉ số lớn hơn 1000 là đủ.

Một ví dụ có dấu dao động nhưng vẫn hội tụ là:

\[
a_n=\frac{(-1)^n}{n}.
\]

Vì \(|a_n|=1/n\), cùng lựa chọn \(N\) chứng minh \(a_n\to0\). Dao động dấu không ngăn hội tụ nếu biên độ tiến về 0.

## 4. Phủ định định nghĩa để chứng minh không hội tụ

Dãy không hội tụ tới một giá trị \(L\) cụ thể khi:

\[
\exists\varepsilon_0>0\;\forall N\in\mathbb N\;
\exists n\ge N:\ |a_n-L|\ge\varepsilon_0.
\]

Tức là có một mức sai số cố định mà ở xa đến đâu vẫn tìm được số hạng vi phạm. Điều này khác với việc “chưa tìm được \(N\)” sau vài lần thử.

Với \(a_n=(-1)^n\), nếu giả sử hội tụ tới \(L\), chọn \(\varepsilon=1/2\). Ở mọi phần đuôi đều có số hạng bằng 1 và bằng \(-1\), nên cả hai phải nằm cách \(L\) dưới \(1/2\). Bất đẳng thức tam giác sẽ cho:

\[
2=|1-(-1)|\le|1-L|+|L+1|<1,
\]

mâu thuẫn. Vì vậy dãy không có giới hạn hữu hạn.

Dãy phân kỳ có thể dao động, tăng không bị chặn hoặc có những hành vi khác. “Không hội tụ hữu hạn” không đồng nghĩa tự động “tiến tới \(+\infty\)”.

## 5. Định nghĩa giới hạn hàm bằng epsilon–delta

Cho hàm \(f:D\to\mathbb R\), với \(D\subseteq\mathbb R\). Giả sử \(a\) là một điểm tụ của \(D\): có các điểm của \(D\) khác \(a\) ở gần \(a\) tùy ý.

Ta nói \(f(x)\to L\) khi \(x\to a\), với \(x\in D\), nếu:

\[
\boxed{
\forall\varepsilon>0\;\exists\delta>0\;
\forall x\in D:
0<|x-a|<\delta\Rightarrow|f(x)-L|<\varepsilon.
}
\]

\(\delta\) kiểm soát độ gần của đầu vào; \(\varepsilon\) kiểm soát sai số đầu ra. Điều kiện \(0<|x-a|\) loại chính điểm \(a\) khỏi phép kiểm tra giới hạn.

Vì vậy \(f(a)\) có thể không tồn tại hoặc có giá trị khác \(L\) mà giới hạn vẫn bằng \(L\). Giới hạn nói về các điểm lân cận trong miền, không quyết định giá trị tại điểm đang tiến tới.

Giả thiết điểm tụ ngăn một tình huống rỗng: nếu quanh \(a\) không có điểm nào khác của miền, điều kiện kéo theo có thể đúng với mọi \(L\), nên không mô tả một giới hạn duy nhất theo ý nghĩa thông thường.

## 6. Hai ví dụ chọn delta cụ thể

### Hàm tuyến tính

Chứng minh:

\[
\lim_{x\to2}(3x+2)=8.
\]

Ta có:

\[
|(3x+2)-8|=3|x-2|.
\]

Với \(\varepsilon>0\), chọn \(\delta=\varepsilon/3\). Nếu \(0<|x-2|<\delta\), sai số đầu ra nhỏ hơn \(\varepsilon\).

### Hàm bình phương

Chứng minh:

\[
\lim_{x\to2}x^2=4.
\]

Phân tích:

\[
|x^2-4|=|x-2|\,|x+2|.
\]

Không thể chỉ đặt \(\delta=\varepsilon\) mà bỏ qua thừa số \(|x+2|\). Trước hết yêu cầu \(|x-2|<1\), khi đó \(1<x<3\) và \(|x+2|<5\). Chọn:

\[
\delta=\min\left(1,\frac\varepsilon5\right).
\]

Nếu \(0<|x-2|<\delta\), ta có \(|x^2-4|<5\delta\le\varepsilon\).

Kỹ thuật thường dùng là khống chế một thừa số bằng cách giới hạn đầu vào trong một lân cận cố định, rồi dùng phần tự do còn lại của \(\delta\) để điều chỉnh sai số.

## 7. Giới hạn không nhất thiết bằng giá trị hàm

Xét:

\[
f(x)=\frac{x^2-1}{x-1},\qquad x\ne1.
\]

Khi \(x\ne1\), phân tích tử cho:

\[
f(x)=x+1.
\]

Do đó:

\[
\lim_{x\to1}f(x)=2,
\]

dù biểu thức ban đầu không xác định tại 1. Có thể mở rộng hàm bằng cách đặt \(f(1)=2\) để tạo một hàm liên tục ở đó.

Nếu thay bằng \(f(1)=100\), giới hạn vẫn bằng 2 nhưng hàm không liên tục tại 1. Nếu không định nghĩa \(f(1)\), giới hạn vẫn tồn tại nhưng không thể nói hàm đã liên tục tại điểm không thuộc miền.

Sự khác biệt giữa giới hạn và giá trị tại điểm giúp phân tích các điểm gián đoạn có thể khử. Phép rút gọn phân thức đúng trên miền \(x\ne1\), không biến phép chia cho 0 ban đầu thành một phép tính hợp lệ.

## 8. Giới hạn một phía và miền xác định

Giới hạn phải:

\[
\lim_{x\to a^+}f(x)=L
\]

dùng các điểm \(x\in D\) với \(0<x-a<\delta\). Giới hạn trái dùng \(0<a-x<\delta\). Mỗi phía cần có các điểm của miền tiến sát \(a\) từ phía đó.

Nếu miền có điểm tiến tới \(a\) từ cả hai phía, giới hạn hai phía bằng \(L\) khi và chỉ khi cả hai giới hạn một phía tồn tại và cùng bằng \(L\).

Ví dụ hàm dấu:

\[
f(x)=\begin{cases}
-1,&x<0,\\
1,&x>0
\end{cases}
\]

có giới hạn trái bằng \(-1\), giới hạn phải bằng 1 tại 0, nên không có giới hạn hai phía.

Với \(f(x)=\sqrt x\), miền thực là \([0,\infty)\). Khi tiến tới 0 trong miền, chỉ có các đầu vào bên phải. Ta có \(\sqrt x\to0\), chẳng hạn chọn \(\delta=\varepsilon^2\). Không yêu cầu một giới hạn thực từ phía âm nơi hàm không được xác định.

Luôn xét miền trước khi chọn đường tiến hoặc dùng một quy tắc đại số. Một giới hạn trên miền rời rạc hay bị hạn chế có thể khác câu hỏi giới hạn trên toàn bộ một khoảng thực.

## 9. Giới hạn là duy nhất

Giả sử một dãy hội tụ tới hai số \(L,M\) khác nhau. Chọn:

\[
\varepsilon=\frac{|L-M|}{3}.
\]

Ở một phần đuôi đủ xa, đồng thời có \(|a_n-L|<\varepsilon\) và \(|a_n-M|<\varepsilon\). Bất đẳng thức tam giác cho:

\[
|L-M|\le|L-a_n|+|a_n-M|
<\frac23|L-M|,
\]

mâu thuẫn.

Chứng minh tương tự cho hàm bằng cách lấy \(\delta\) nhỏ nhất của hai lân cận rồi chọn một điểm miền khác \(a\) nằm trong đó. Sự tồn tại điểm như vậy dùng giả thiết \(a\) là điểm tụ.

Tính duy nhất không nói mỗi dãy hay mỗi hàm đều có giới hạn; nó nói rằng khi giới hạn hữu hạn tồn tại, không thể có hai giá trị khác nhau cùng thỏa định nghĩa.

## 10. Các quy tắc đại số của giới hạn hữu hạn

Nếu \(a_n\to L\), \(b_n\to M\), thì:

\[
\begin{aligned}
a_n+b_n&\to L+M,\\
a_n-b_n&\to L-M,\\
ca_n&\to cL,\\
a_nb_n&\to LM.
\end{aligned}
\]

Nếu thêm \(M\ne0\), thì \(b_n\ne0\) từ một chỉ số đủ lớn và:

\[
\frac{a_n}{b_n}\to\frac LM.
\]

Các quy tắc tương tự đúng cho giới hạn hàm trên miền chung, khi các giới hạn hữu hạn tồn tại và biểu thức được xác định tại những điểm cần xét.

Một ý trong chứng minh quy tắc tích là dãy hội tụ bị chặn. Viết:

\[
|a_nb_n-LM|
\le|a_n|\,|b_n-M|+|M|\,|a_n-L|.
\]

Khi \(|a_n|\) bị khống chế bởi một hằng số và hai sai số đều nhỏ, tích có sai số nhỏ. Không chỉ thay ký hiệu giới hạn vào biểu thức mà bỏ qua những giả thiết đó.

Nếu mẫu tiến về 0, quy tắc thương không áp dụng. Chẳng hạn \((1/n)/(1/n)=1\), còn \((1/n)/(1/n^2)=n\); cùng hình thức “0 chia 0” có thể dẫn đến hành vi khác nhau. Ký hiệu \(0/0\) không phải giá trị của một giới hạn.

## 11. Nguyên lý kẹp và kiểm soát trị tuyệt đối

Nếu từ một chỉ số đủ lớn:

\[
u_n\le a_n\le v_n,
\]

và \(u_n\to L\), \(v_n\to L\), thì \(a_n\to L\). Với mỗi mức sai số, hai biên cuối cùng đều nằm trong khoảng \((L-\varepsilon,L+\varepsilon)\), kéo theo dãy ở giữa cũng nằm trong đó.

Một dạng thường dùng là:

\[
|a_n-L|\le e_n,\qquad e_n\ge0,\qquad e_n\to0
\Rightarrow a_n\to L.
\]

Ví dụ:

\[
\left|\frac{\sin n}{n}\right|\le\frac1n,
\]

nên \(\sin n/n\to0\), dù bản thân \(\sin n\) không cần có giới hạn.

Với hàm, nguyên lý kẹp áp dụng trên một lân cận thủng của điểm đang xét. Chẳng hạn:

\[
|x\sin(1/x)|\le|x|\qquad(x\ne0).
\]

Vì \(|x|\to0\) khi \(x\to0\), ta có:

\[
\lim_{x\to0}x\sin(1/x)=0.
\]

Yếu tố dao động có thể không hội tụ, nhưng nếu được nhân với một biên độ tiến về 0 và luôn bị chặn, toàn bộ tích vẫn hội tụ. Đây là một kỹ thuật kiểm soát sai số thay vì cố tìm giới hạn từng thừa số không thỏa giả thiết.

## 12. Dãy con và các đường tiến khác nhau

Một dãy con có dạng \(a_{n_k}\), với các chỉ số \(n_k\) tăng nghiêm ngặt. Nếu \(a_n\to L\), mọi dãy con đều hội tụ tới \(L\), vì \(n_k\to\infty\) và cuối cùng vượt mọi mốc \(N\).

Với \(a_n=(-1)^n\):

\[
a_{2k}=1\to1,
\qquad
 a_{2k+1}=-1\to-1.
\]

Hai dãy con có giới hạn khác nhau, nên dãy gốc không hội tụ.

Nguyên tắc tương tự dùng cho hàm: nếu có hai dãy đầu vào cùng tiến tới \(a\) nhưng các giá trị hàm tiến tới hai số khác nhau, giới hạn hàm tại \(a\) không tồn tại.

Ví dụ với \(f(x)=\sin(1/x)\), xét:

\[
x_k=\frac1{\pi/2+2\pi k},
\qquad
 y_k=\frac1{3\pi/2+2\pi k}.
\]

Cả hai dãy tiến tới 0 từ bên phải, nhưng \(f(x_k)=1\), \(f(y_k)=-1\). Vì vậy ngay cả giới hạn phải tại 0 cũng không tồn tại.

Hai phía trái và phải không phải là hai cách duy nhất để kiểm tra hành vi của hàm. Trong cùng một phía, có thể có vô số dãy đầu vào tạo những hành vi khác nhau.

## 13. Tiêu chuẩn dãy cho giới hạn hàm

Với \(a\) là điểm tụ của miền \(D\), ta có:

\[
\boxed{
\lim_{x\to a}f(x)=L
\iff
\text{với mọi dãy }x_n\in D\setminus\{a\},\ x_n\to a,
\text{ ta có }f(x_n)\to L.
}
\]

### Chiều từ giới hạn hàm đến giới hạn dãy

Cho \(\varepsilon>0\), định nghĩa giới hạn hàm cung cấp \(\delta>0\). Vì \(x_n\to a\), tồn tại \(N\) để mọi \(n\ge N\) có \(0<|x_n-a|<\delta\). Khi đó \(|f(x_n)-L|<\varepsilon\).

### Chiều ngược lại bằng phản chứng

Nếu giới hạn hàm không bằng \(L\), tồn tại \(\varepsilon_0>0\) sao cho với mọi \(\delta>0\), có một \(x\in D\) thỏa:

\[
0<|x-a|<\delta,
\qquad |f(x)-L|\ge\varepsilon_0.
\]

Với mỗi \(n\), chọn một điểm như vậy khi \(\delta=1/n\), gọi là \(x_n\). Ta có \(x_n\to a\), nhưng \(f(x_n)\) không tiến tới \(L\), mâu thuẫn giả thiết về mọi dãy đầu vào.

Từ “mọi” rất quan trọng. Kiểm tra riêng \(x_n=a+1/n\) không đủ chứng minh giới hạn hàm. Một hàm có thể hành xử tốt trên dãy đó nhưng khác trên những dãy khác.

Ví dụ hàm bằng 1 tại các số hữu tỉ và bằng 0 tại các số vô tỉ: khi tiến tới 0 theo \(1/n\), giá trị luôn là 1; theo \(\sqrt2/n\), giá trị luôn là 0. Một dãy thử thuận lợi không đại diện cho toàn bộ lân cận.

## 14. Giới hạn ở vô cực và giới hạn vô hạn

Hai kiểu câu hỏi cần phân biệt là đầu vào tiến ra vô cực và đầu ra tăng không bị chặn theo một hướng.

### Đầu vào tiến tới \(+\infty\), đầu ra có giới hạn hữu hạn

\[
\lim_{x\to+\infty}f(x)=L
\]

nghĩa là:

\[
\forall\varepsilon>0\;\exists R\in\mathbb R\;
\forall x\in D:
 x>R\Rightarrow|f(x)-L|<\varepsilon,
\]

với miền có các điểm lớn tùy ý. Ví dụ \(1/x\to0\) khi \(x\to+\infty\). Giới hạn dãy là trường hợp đầu vào được xét trên các chỉ số tự nhiên.

### Đầu ra tiến tới \(+\infty\)

Dãy \(a_n\to+\infty\) nếu:

\[
\forall M>0\;\exists N\;\forall n\ge N:\ a_n>M.
\]

Nó phải cuối cùng vượt và ở trên mọi ngưỡng, không chỉ có một số số hạng rất lớn. Dãy \((-1)^n n\) không bị chặn trên nhưng không tiến tới \(+\infty\), vì các số hạng lẻ vẫn âm và giảm không bị chặn.

Với hàm gần \(a\), \(f(x)\to+\infty\) nghĩa là mọi ngưỡng \(M>0\) đều có một lân cận thủng sao cho mọi đầu vào trong miền tại đó cho \(f(x)>M\). Chẳng hạn:

\[
\lim_{x\to0}\frac1{x^2}=+\infty,
\]

vì có thể chọn \(\delta=1/\sqrt M\). Nhưng \(1/x\) tiến tới \(+\infty\) bên phải và \(-\infty\) bên trái, nên không có cùng một giới hạn hai phía trong các nghĩa đó.

Ký hiệu \(\infty\) không phải một số thực để thay vào mọi phép toán. Các dạng \(\infty-\infty\), \(0\cdot\infty\) hoặc \(\infty/\infty\) cần phân tích cụ thể, không có một giá trị cố định chỉ từ hình thức.

## 15. Bị chặn, đơn điệu và hội tụ

Mọi dãy hội tụ hữu hạn đều bị chặn. Thật vậy, chọn sai số 1 để phần đuôi nằm trong \((L-1,L+1)\). Hữu hạn số hạng đầu cũng có một cận chung về trị tuyệt đối, nên toàn dãy bị chặn.

Chiều đảo sai: \((-1)^n\) bị chặn nhưng không hội tụ. Cần thêm một cấu trúc, chẳng hạn tính đơn điệu.

Một dãy tăng không giảm thỏa \(a_{n+1}\ge a_n\). Nếu dãy đó bị chặn trên, nó hội tụ tới supremum của tập giá trị:

\[
L=\sup\{a_n:n\ge1\}.
\]

Với \(\varepsilon>0\), tính chất cận trên nhỏ nhất cho một số hạng \(a_N>L-\varepsilon\); nếu không, \(L-\varepsilon\) sẽ là một cận trên nhỏ hơn \(L\). Khi \(n\ge N\):

\[
L-\varepsilon<a_N\le a_n\le L,
\]

nên \(|a_n-L|<\varepsilon\). Dãy giảm không tăng và bị chặn dưới có kết luận tương tự với infimum.

Đơn điệu không có nghĩa luôn hội tụ hữu hạn: dãy \(a_n=n\) tăng và tiến tới \(+\infty\). Bị chặn cũng không tự đủ nếu thiếu đơn điệu hoặc một điều kiện khác.

Định lý này dựa vào tính đầy đủ của số thực. Nó thường giúp chứng minh một thuật toán lặp có giới hạn trước khi tìm chính xác giá trị giới hạn.

## 16. Tiêu chuẩn Cauchy và sai khác giữa hai số hạng liên tiếp

Một dãy thực là Cauchy nếu:

\[
\forall\varepsilon>0\;\exists N\;
\forall m,n\ge N:\ |a_m-a_n|<\varepsilon.
\]

Điều kiện yêu cầu mọi cặp số hạng đủ xa đều gần nhau, không cần biết trước giới hạn. Trên \(\mathbb R\), một dãy hội tụ hữu hạn khi và chỉ khi nó là dãy Cauchy.

Nếu \(a_n\to L\), chiều Cauchy đi từ:

\[
|a_m-a_n|\le|a_m-L|+|a_n-L|.
\]

Chiều ngược lại là một cách thể hiện tính đầy đủ của \(\mathbb R\).

Chỉ có \(|a_{n+1}-a_n|\to0\) là chưa đủ. Xét các tổng riêng điều hòa:

\[
H_n=\sum_{k=1}^n\frac1k.
\]

Ta có \(H_{n+1}-H_n=1/(n+1)\to0\), nhưng:

\[
H_{2n}-H_n
=\sum_{k=n+1}^{2n}\frac1k
\ge n\cdot\frac1{2n}=\frac12.
\]

Ở xa đến đâu cũng có hai số hạng cách nhau ít nhất \(1/2\), nên dãy không Cauchy và không hội tụ hữu hạn.

Một tiêu chí dừng chỉ nhìn độ thay đổi giữa hai bước lặp cần có lý do bổ sung nếu muốn suy ra khoảng cách tới nghiệm thật. Nhiều bước nhỏ vẫn có thể tích lũy thành một thay đổi lớn.

## 17. Giới hạn và tính liên tục

Hàm \(f\) liên tục tại \(a\) thuộc miền nếu giới hạn khi đầu vào trong miền tiến tới \(a\) bằng chính giá trị hàm:

\[
\lim_{x\to a}f(x)=f(a),
\]

tại các điểm tụ đang xét. Với dãy \(x_n\to a\), tính liên tục cho:

\[
f(x_n)\to f(a).
\]

Đây là lý do có thể chuyển giới hạn qua các phép tính liên tục khi điều kiện miền thỏa. Ví dụ, nếu \(a_n\to L>0\), thì \(\sqrt{a_n}\to\sqrt L\) khi các số hạng được xác định; nếu \(a_n\to L\ne0\), thì \(1/a_n\to1/L\).

Với một hàm ghép, nếu \(g(x)\to b\) và \(f\) liên tục tại \(b\), đồng thời các giá trị \(g(x)\) nằm trong miền của \(f\) tại những điểm đang xét, thì:

\[
f(g(x))\to f(b).
\]

Không thể bỏ điều kiện liên tục rồi thay \(b\) vào mọi hàm. Một hàm có bước nhảy hoặc được định nghĩa riêng tại \(b\) có thể làm phép chuyển giới hạn đó thất bại.

Chứng minh một dãy truy hồi hội tụ rồi mới dùng tính liên tục để xác định giới hạn là một trình tự hợp lệ. Chỉ giải phương trình mà một giới hạn giả định phải thỏa chưa chứng minh dãy thật sự có giới hạn.

## 18. Một ví dụ thuật toán lặp tính căn bậc hai

Xét \(x_0>0\) và:

\[
x_{n+1}=\frac12\left(x_n+\frac2{x_n}\right).
\]

Các số hạng luôn dương. Ta có:

\[
x_{n+1}-\sqrt2
=\frac{(x_n-\sqrt2)^2}{2x_n}\ge0,
\]

nên từ bước 1 trở đi, \(x_n\ge\sqrt2\). Đồng thời, nếu \(x_n\ge\sqrt2\):

\[
x_{n+1}-x_n=\frac{2-x_n^2}{2x_n}\le0.
\]

Phần đuôi dãy giảm không tăng và bị chặn dưới bởi \(\sqrt2\), nên có giới hạn \(L\ge\sqrt2>0\).

Bây giờ mới dùng quy tắc giới hạn trong truy hồi:

\[
L=\frac12\left(L+\frac2L\right),
\]

suy ra \(L^2=2\). Vì \(L>0\), \(L=\sqrt2\).

Nếu chỉ viết phương trình \(L^2=2\) mà không chứng minh hội tụ, ta mới tìm được ứng viên có thể là giới hạn. Lập luận đơn điệu và bị chặn hoàn thành phần còn thiếu.

Công thức sai số ở trên còn cho thấy khi đã gần \(\sqrt2\), sai số bước sau liên quan tới bình phương sai số bước trước. Đó là thông tin mạnh hơn chỉ biết dãy hội tụ; nó hỗ trợ phân tích tốc độ của thuật toán.

## 19. Giới hạn trong phân tích tăng trưởng và sai số

Nếu một sai số có cận:

\[
|e_n|\le\frac Cn,
\qquad C>0,
\]

thì nguyên lý kẹp cho \(e_n\to0\). Muốn \(|e_n|<\varepsilon\), chọn \(n>C/\varepsilon\) là đủ. Một cận định lượng chuyển phát biểu tiệm cận thành một mức công việc có thể dự tính.

Nếu hai hàm chi phí có:

\[
\frac{T(n)}{S(n)}\to1,
\]

với mẫu dương từ một chỉ số đủ lớn, ta viết \(T(n)\sim S(n)\): chúng tương đương tiệm cận. Chẳng hạn:

\[
\frac{3n^2+2n+1}{n^2}
=3+\frac2n+\frac1{n^2}\to3.
\]

Vì vậy \(3n^2+2n+1\sim3n^2\), không phải \(n^2\) nếu dùng ký hiệu \(\sim\). Tuy nhiên hàm vẫn thuộc \(\Theta(n^2)\); ký hiệu tăng trưởng theo bậc và tương đương tỉ số có mức chính xác khác nhau.

Tương tự, \(e_n\to0\) không nói tốc độ nhanh đến đâu. \(1/n\) và \(1/\sqrt n\) đều tiến về 0 nhưng để đạt cùng sai số có thể cần số bước rất khác. Cần một cận hoặc mô tả tốc độ nếu muốn quyết định số bước tính toán.

Một kết luận khi \(n\to\infty\) cũng không tự xác định ngưỡng tại đó một thuật toán bắt đầu có lợi với kích thước hữu hạn. Các hằng số, chi phí phụ và miền dữ liệu cụ thể vẫn có vai trò.

## 20. Java: quan sát giới hạn và giới hạn của việc quan sát

Đoạn mã sau tính phân thức có gián đoạn có thể khử gần \(x=1\), so với công thức đã rút gọn đúng khi \(x\ne1\):

```java
public class LimitObservationExample {
    public static void main(String[] args) {
        double[] offsets = {1e-1, 1e-4, 1e-8, 1e-12, 1e-17};

        for (double h : offsets) {
            double x = 1.0 + h;
            if (x == 1.0) {
                System.out.println(
                    "h=" + h + ": x was rounded to 1.0"
                );
                continue;
            }

            double original = (x * x - 1.0) / (x - 1.0);
            double simplified = x + 1.0;
            System.out.printf(
                "h=%g, original=%.17g, simplified=%.17g%n",
                h, original, simplified
            );
        }
    }
}
```

Khi \(h\) nhỏ, phép tính \(x^2-1\) có thể mất độ chính xác do trừ hai số gần nhau. Khi \(h\) quá nhỏ so với độ chính xác quanh 1, phép cộng `1.0 + h` có thể bị làm tròn về đúng `1.0`, khiến chương trình không còn đánh giá ở một điểm khác 1 như dự định.

Công thức \(x+1\) tránh phép chia và sự triệt tiêu trong biểu thức này. Nhưng giá trị của biểu thức đã rút gọn tại 1 là giá trị mở rộng, không phải kết quả hợp lệ của phép chia \(0/0\) ban đầu.

Bảng giá trị có thể giúp phát hiện giả thuyết hoặc lỗi số học, nhưng không kiểm tra được mọi điểm đủ gần hay mọi chỉ số đủ lớn. Chứng minh giới hạn \(2\) ở đây đến từ đẳng thức trên miền thủng và định nghĩa hoặc quy tắc giới hạn, không đến từ một số dòng in ra.

## 21. Quy trình giải một bài toán giới hạn

Có thể làm theo trình tự:

1. Xác định đối tượng là dãy hay hàm, miền xác định và cách đầu vào tiến tới mục tiêu.
2. Phân biệt giới hạn hữu hạn, đầu vào vô cực và đầu ra vô hạn.
3. Thử rút gọn hoặc dùng quy tắc đại số, giữ rõ điều kiện mẫu và miền.
4. Nếu có dao động, tìm cận biên độ để kẹp hoặc các dãy con tạo hành vi khác nhau.
5. Khi cần chứng minh trực tiếp, biến yêu cầu sai số thành một lựa chọn \(N\) hoặc \(\delta\).
6. Với truy hồi, chứng minh hội tụ trước khi giải phương trình của giới hạn.
7. Nếu dùng số gần đúng, xem kết quả là quan sát và kiểm tra ảnh hưởng của làm tròn.

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Hội tụ tới 0 thì phải có một số hạng bằng 0 | Có thể mọi số hạng khác 0, như \(1/n\) |
| Có vô hạn số hạng gần \(L\) là đủ | Mọi số hạng sau một mốc phải gần \(L\) |
| Giới hạn tại \(a\) luôn bằng \(f(a)\) | Cần tính liên tục và \(f(a)\) được xác định |
| Một dãy thử đủ chứng minh giới hạn hàm | Tiêu chuẩn dãy yêu cầu mọi dãy hợp lệ |
| Bị chặn thì hội tụ | Có thể dao động như \((-1)^n\) |
| Sai khác liên tiếp tiến về 0 thì hội tụ | Các tổng riêng điều hòa là phản ví dụ |
| Không bị chặn trên thì tiến tới \(+\infty\) | Cần cuối cùng nằm trên mọi ngưỡng |
| Có thể thay 0 vào mẫu trong quy tắc thương | Quy tắc cần giới hạn mẫu khác 0 |
| Giải được phương trình ứng viên là đã chứng minh giới hạn | Còn phải chứng minh dãy hoặc hàm thật sự tiến tới ứng viên |

## 22. Bài tập tự kiểm tra

### Bài 1: chọn chỉ số từ sai số

Với \(a_n=2/n\), chọn một \(N\) bảo đảm \(|a_n|<\varepsilon\) cho mọi \(n\ge N\).

**Gợi ý lời giải:** Chọn số nguyên \(N>2/\varepsilon\). Khi đó \(2/n\le2/N<\varepsilon\).

### Bài 2: một giới hạn hàm tuyến tính

Chứng minh \(\lim_{x\to1}(5x-2)=3\) bằng epsilon–delta.

**Gợi ý lời giải:** Sai số đầu ra là \(5|x-1|\); chọn \(\delta=\varepsilon/5\).

### Bài 3: giá trị tại điểm khác giới hạn

Hàm bằng \(x+1\) khi \(x\ne1\), nhưng được đặt \(f(1)=9\). Tìm giới hạn tại 1 và xét liên tục.

**Gợi ý lời giải:** Giới hạn bằng 2. Hàm không liên tục tại 1 vì \(f(1)=9\ne2\).

### Bài 4: dao động với biên độ giảm

Tìm giới hạn của \((-1)^n/n\) và của \(x\sin(1/x)\) khi các đầu vào tương ứng tiến ra vô cực và về 0.

**Gợi ý lời giải:** Cả hai giới hạn bằng 0, vì trị tuyệt đối được chặn lần lượt bởi \(1/n\) và \(|x|\).

### Bài 5: phản ví dụ bằng hai dãy con

Vì sao \((-1)^n\) không hội tụ? Nếu chỉ nhìn các chỉ số chẵn thì kết luận gì bị bỏ sót?

**Gợi ý lời giải:** Dãy con chẵn bằng 1, dãy con lẻ bằng \(-1\), nên chúng không thể có cùng giới hạn. Chỉ nhìn chỉ số chẵn bỏ qua những số hạng xuất hiện mãi ở phía khác.

### Bài 6: một phía và hai phía

So sánh hành vi của \(1/x\) và \(1/x^2\) khi \(x\to0\).

**Gợi ý lời giải:** \(1/x\) tiến tới \(+\infty\) bên phải và \(-\infty\) bên trái, không có cùng giới hạn hai phía. \(1/x^2\) tiến tới \(+\infty\) từ cả hai phía.

### Bài 7: điều kiện hội tụ của dãy đơn điệu

Một dãy tăng không giảm và bị chặn trên có thể không hội tụ hữu hạn trên \(\mathbb R\) không?

**Gợi ý lời giải:** Không. Nó hội tụ tới supremum tập giá trị, theo định lý đơn điệu bị chặn. Cần cả điều kiện bị chặn; dãy \(n\) cho thấy chỉ đơn điệu là chưa đủ.

### Bài 8: kiểm tra suy luận về truy hồi

Một người giả sử dãy truy hồi có giới hạn \(L\), giải được một phương trình cho \(L\), rồi kết luận dãy hội tụ. Lập luận còn thiếu điều gì?

**Gợi ý lời giải:** Nó mới đưa ra điều kiện cần cho một giới hạn giả định. Phải chứng minh hội tụ, chẳng hạn bằng đơn điệu bị chặn hoặc tiêu chuẩn Cauchy, và kiểm tra điều kiện chuyển giới hạn qua biểu thức truy hồi.

### Bài 9: tỉ số và bậc tăng trưởng

Tính \(\lim_{n\to\infty}(3n^2+2n+1)/n^2\). Có thể kết luận tử tương đương tiệm cận với \(n^2\) theo ký hiệu \(\sim\) không?

**Gợi ý lời giải:** Giới hạn bằng 3. Tử tương đương với \(3n^2\), và thuộc \(\Theta(n^2)\); tỉ số với \(n^2\) không tiến tới 1 nên không viết \(\sim n^2\).

## 23. Những điểm cần ghi nhớ

Giới hạn dãy dùng một mốc chỉ số \(N\); giới hạn hàm gần điểm dùng một lân cận \(\delta\). Cả hai đều yêu cầu kiểm soát mọi giá trị phù hợp sau khi mức sai số tùy ý đã được đặt ra.

Giới hạn không bắt buộc được đạt tại một bước hay bằng giá trị hàm tại điểm. Các quy tắc đại số cần đúng giả thiết; nguyên lý kẹp, dãy con và tiêu chuẩn dãy cung cấp những cách chứng minh hoặc bác bỏ giới hạn.

Đơn điệu bị chặn và tính Cauchy là các công cụ để chứng minh hội tụ mà không phải biết trước giá trị giới hạn. Trong thuật toán và tính toán số, cần phân biệt giới hạn tồn tại, tốc độ tiến gần, tiêu chí dừng và những gì một bảng giá trị hữu hạn thực sự chứng minh được.
