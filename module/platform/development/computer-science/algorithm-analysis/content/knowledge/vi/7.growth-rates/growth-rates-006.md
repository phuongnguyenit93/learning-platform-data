# Dùng giới hạn tỉ số để xác định quan hệ tăng trưởng

Khi phân tích thuật toán, ta thường cần so sánh hai hàm chi phí để biết hàm nào tăng nhanh hơn khi kích thước đầu vào lớn dần. Chẳng hạn, một thuật toán có thời gian \(n\log n\), thuật toán khác có thời gian \(n^{1.2}\). Với đầu vào nhỏ, hằng số cài đặt có thể làm kết quả đo thực tế khác dự đoán; khi \(n\) đủ lớn, quan hệ tăng trưởng cho biết xu hướng của hai hàm.

Một công cụ trực tiếp để so sánh là **giới hạn tỉ số**. Thay vì nhìn riêng từng hàm, ta xét tỉ số \(f(n)/g(n)\) khi \(n\) tiến đến vô hạn. Giới hạn của tỉ số cho biết hai hàm cùng bậc, một hàm nhỏ hơn hẳn, hay một hàm lớn hơn hẳn theo nghĩa tiệm cận. Khi tính giới hạn khó, có thể dùng các quy tắc giới hạn, quy tắc L'Hôpital hoặc tỉ số của hai số hạng liên tiếp.

Bài học thuộc chương **Tốc độ tăng trưởng** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Nội dung đặt việc so sánh hàm chi phí trong bối cảnh đánh giá thuật toán theo quy mô đầu vào. Sau bài học, người học có thể:

- Dùng giới hạn \(f(n)/g(n)\) để so sánh tốc độ tăng của hai hàm không âm.
- Suy ra quan hệ \(o\), \(O\), \(\Omega\) và \(\Theta\) từ giới hạn tỉ số.
- Áp dụng các quy tắc giới hạn và quy tắc L'Hôpital trong những điều kiện phù hợp.
- So sánh đa thức, logarit, hàm mũ và giai thừa bằng giới hạn hoặc biến đổi logarit.
- Dùng tỉ số các số hạng liên tiếp để nghiên cứu một số dãy tăng trưởng.
- Nhận biết trường hợp giới hạn tỉ số bằng 1 hoặc không tồn tại và tránh kết luận quá mức.

## 1. So sánh hai hàm chi phí bằng tỉ số

Giả sử \(f(n)\) và \(g(n)\) là hai hàm không âm và \(g(n)>0\) khi \(n\) đủ lớn. Xét:

\[
R(n)=\frac{f(n)}{g(n)}
\]

Nếu giới hạn của \(R(n)\) tồn tại trong tập số thực mở rộng, ta có ba trường hợp chính:

| Giới hạn tỉ số | Quan hệ tăng trưởng | Ý nghĩa |
|---|---|---|
| \(\lim_{n\to\infty}R(n)=0\) | \(f(n)=o(g(n))\) | \(f\) tăng chậm hơn hẳn \(g\) |
| \(\lim_{n\to\infty}R(n)=c\), \(0<c<\infty\) | \(f(n)=\Theta(g(n))\) | Hai hàm cùng bậc tăng |
| \(\lim_{n\to\infty}R(n)=+\infty\) | \(f(n)=\omega(g(n))\) | \(f\) tăng nhanh hơn hẳn \(g\) |

Trong trường hợp thứ nhất, vì tỉ số tiến về 0 nên với mọi hằng số \(\varepsilon>0\), từ một ngưỡng đủ lớn ta có \(f(n)\leq\varepsilon g(n)\). Do đó \(f=O(g)\), và quan hệ mạnh hơn là \(f=o(g)\).

Trong trường hợp thứ hai, tỉ số tiến đến một hằng số dương. Chọn hai hằng số dương \(c_1,c_2\) nằm hai phía của giới hạn, ta có:

\[
c_1g(n)\leq f(n)\leq c_2g(n)
\]

khi \(n\) đủ lớn. Đây chính là định nghĩa của \(f=\Theta(g)\).

Trong trường hợp thứ ba, tỉ số \(f(n)/g(n)\) tăng không giới hạn. Khi đó \(g(n)/f(n)\to0\), nên \(g=o(f)\), hay tương đương \(f=\omega(g)\).

Các kết luận trên giả sử hàm chi phí không âm và mẫu số dương từ một ngưỡng trở đi. Điều kiện này phù hợp với số phép toán, thời gian và bộ nhớ. Nếu hàm có thể đổi dấu hoặc mẫu số bằng 0 vô hạn lần, cần xét miền xác định và định nghĩa quan hệ tiệm cận cẩn thận hơn.

## 2. Liên hệ với O, Ω, Θ và o, ω

Các ký hiệu tiệm cận có thể được hiểu thông qua tỉ số:

- \(f=O(g)\) nếu tỉ số \(f/g\) bị chặn trên bởi một hằng số từ một ngưỡng đủ lớn.
- \(f=\Omega(g)\) nếu tỉ số \(f/g\) bị chặn dưới bởi một hằng số dương từ một ngưỡng đủ lớn.
- \(f=\Theta(g)\) nếu đồng thời có cận trên và cận dưới như trên.
- \(f=o(g)\) nếu \(f/g\to0\).
- \(f=\omega(g)\) nếu \(f/g\to+\infty\), với các hàm không âm đang xét.

Vì vậy:

\[
f=o(g)\Rightarrow f=O(g)
\]

\[
f=\omega(g)\Rightarrow f=\Omega(g)
\]

\[
f=\Theta(g)\iff f=O(g)\ \text{và}\ f=\Omega(g)
\]

Giới hạn tỉ số dương hữu hạn là một cách thuận tiện để chứng minh \(\Theta\), nhưng không phải cách duy nhất. Nếu giới hạn không tồn tại, ta vẫn có thể chứng minh cận trên và cận dưới bằng bất đẳng thức trực tiếp.

### Ví dụ: hai đa thức cùng bậc

Xét:

\[
f(n)=3n^2+5n+7,\qquad
g(n)=n^2-2
\]

Với \(n\) đủ lớn, \(g(n)>0\). Chia cả tử và mẫu cho \(n^2\):

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}
=\lim_{n\to\infty}
\frac{3+5/n+7/n^2}{1-2/n^2}
=3
\]

Giới hạn bằng 3, là hằng số dương hữu hạn. Do đó:

\[
3n^2+5n+7=\Theta(n^2-2)=\Theta(n^2)
\]

Hệ số 3 và các số hạng bậc thấp không làm thay đổi bậc tăng trưởng.

## 3. So sánh các đa thức bằng hệ số bậc cao nhất

Với hai đa thức:

\[
f(n)=a_dn^d+\cdots+a_1n+a_0
\]

\[
g(n)=b_kn^k+\cdots+b_1n+b_0
\]

giả sử \(a_d,b_k>0\). Khi \(n\to\infty\), các số hạng bậc thấp hơn trở nên không đáng kể so với số hạng bậc cao nhất.

- Nếu \(d=k\), giới hạn tỉ số là \(a_d/b_k\), nên \(f=\Theta(g)\).
- Nếu \(d<k\), giới hạn tỉ số bằng 0, nên \(f=o(g)\).
- Nếu \(d>k\), giới hạn tỉ số là \(+\infty\), nên \(f=\omega(g)\).

Ví dụ:

\[
\frac{5n^3+2n}{7n^4+4}
=\frac{5/n+2/n^3}{7+4/n^4}
\longrightarrow0
\]

Vì thế \(5n^3+2n=o(7n^4+4)\). Ngược lại:

\[
\frac{7n^4+4}{5n^3+2n}\longrightarrow+\infty
\]

Đối với đa thức, so sánh bậc cao nhất thường nhanh hơn khai triển giới hạn đầy đủ. Tuy nhiên, phương pháp này chỉ áp dụng trực tiếp khi biểu thức thực sự là đa thức và hệ số dẫn đầu không triệt tiêu.

## 4. So sánh logarit và lũy thừa

Các hàm logarit tăng chậm hơn mọi lũy thừa dương của \(n\). Với \(a>0\) và \(p\) cố định:

\[
\lim_{n\to\infty}\frac{(\log n)^a}{n^p}=0
\]

Có thể thấy điều này bằng cách đặt \(x=\ln n\), khi đó \(n^p=e^{px}\), và tỉ số trở thành một hằng số nhân với \(x^a/e^{px}\). Hàm mũ ở mẫu tăng nhanh hơn lũy thừa ở tử.

Ví dụ:

\[
\lim_{n\to\infty}\frac{n\log n}{n^{3/2}}
=\lim_{n\to\infty}\frac{\log n}{\sqrt n}=0
\]

Do đó:

\[
n\log n=o(n^{3/2})
\]

Một cách tính bằng L'Hôpital được trình bày ở phần sau. Kết quả này giải thích vì sao thuật toán \(O(n\log n)\) có tốc độ tăng tiệm cận thấp hơn thuật toán \(O(n^{3/2})\), dù trên dữ liệu nhỏ hằng số thực nghiệm vẫn có thể ảnh hưởng thứ tự thời gian.

## 5. So sánh hàm mũ và đa thức

Với \(a>1\) và \(k\) cố định:

\[
\lim_{n\to\infty}\frac{n^k}{a^n}=0
\]

Để thấy rõ, xét logarit của tỉ số:

\[
\ln\left(\frac{n^k}{a^n}\right)
=k\ln n-n\ln a
\]

Vì \(\ln a>0\) và \(n\) tăng nhanh hơn \(\ln n\), biểu thức tiến đến \(-\infty\). Do đó tỉ số ban đầu tiến về 0. Suy ra:

\[
n^k=o(a^n)
\]

Ví dụ, \(n^{10}=o(2^n)\). Dù \(n^{10}\) có số mũ đa thức khá lớn, hàm mũ cuối cùng vẫn vượt nó.

Tương tự, với \(0<a<b\):

\[
\frac{a^n}{b^n}=\left(\frac{a}{b}\right)^n\longrightarrow0
\]

Vì thế \(a^n=o(b^n)\). Cơ số của hàm mũ có ảnh hưởng quyết định đến tốc độ tăng khi cơ số lớn hơn 1.

## 6. So sánh giai thừa với hàm mũ và đa thức

Giai thừa \(n!\) tăng nhanh hơn mọi hàm mũ \(a^n\) có cơ số \(a>1\) cố định. Dùng xấp xỉ Stirling:

\[
n!\sim\sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\]

Ta có:

\[
\frac{n!}{a^n}
\sim\sqrt{2\pi n}
\left(\frac{n}{ae}\right)^n
\]

Khi \(n>ae\) đủ xa, cơ số \(n/(ae)\) lớn hơn 1 và tiếp tục tăng. Do đó:

\[
\lim_{n\to\infty}\frac{n!}{a^n}=+\infty
\]

Suy ra \(a^n=o(n!)\). Vì mọi đa thức đều nhỏ hơn một hàm mũ có cơ số cố định đủ lớn khi \(n\) tiến đến vô hạn, giai thừa cũng tăng nhanh hơn mọi đa thức.

Một cách nhìn khác là xét tỉ số hai số hạng liên tiếp của dãy \(c_n=n!/a^n\):

\[
\frac{c_{n+1}}{c_n}
=\frac{(n+1)!/a^{n+1}}{n!/a^n}
=\frac{n+1}{a}
\]

Tỉ số này tiến đến \(+\infty\). Từ một chỉ số đủ lớn, nó lớn hơn một hằng số \(q>1\), nên \(c_n\) tăng ít nhất theo cấp số nhân kể từ chỉ số đó và tiến đến vô hạn.

## 7. Quy tắc L'Hôpital để tính giới hạn tỉ số

Khi \(f(n)/g(n)\) có dạng khó tính trực tiếp, ta có thể xem hai biểu thức như các hàm liên tục \(f(x)\), \(g(x)\) và sử dụng quy tắc L'Hôpital nếu thỏa điều kiện.

Quy tắc thường dùng cho hai dạng vô định:

- \(f(x)\to0\) và \(g(x)\to0\), tức dạng \(0/0\).
- \(|f(x)|\to\infty\) và \(|g(x)|\to\infty\), tức dạng \(\infty/\infty\).

Nếu \(f,g\) khả vi trong một lân cận phù hợp, \(g'(x)\neq0\) ở đó, và giới hạn:

\[
\lim_{x\to\infty}\frac{f'(x)}{g'(x)}=L
\]

tồn tại (hữu hạn hoặc vô hạn), thì trong các điều kiện của quy tắc L'Hôpital:

\[
\lim_{x\to\infty}\frac{f(x)}{g(x)}=L
\]

Đây là quy tắc của giải tích cho hàm liên tục khả vi. Khi phân tích dãy theo số nguyên \(n\), ta có thể xét hàm mở rộng theo biến thực \(x\) nếu các biểu thức có phần mở rộng thích hợp. Không được lấy đạo hàm trực tiếp của một dãy rời rạc nếu chưa định nghĩa hàm tương ứng.

### 7.1. Ví dụ: so sánh \(\ln n\) và \(n^\alpha\)

Với \(\alpha>0\), xét:

\[
L=\lim_{x\to\infty}\frac{\ln x}{x^\alpha}
\]

Đây là dạng \(\infty/\infty\). Lấy đạo hàm tử và mẫu:

\[
L=\lim_{x\to\infty}
\frac{1/x}{\alpha x^{\alpha-1}}
=\lim_{x\to\infty}\frac{1}{\alpha x^\alpha}=0
\]

Do đó \(\ln n=o(n^\alpha)\). Kết quả đúng với mọi \(\alpha>0\), dù \(\alpha\) có thể rất nhỏ.

### 7.2. Ví dụ: so sánh \(n\ln n\) và \(n^{1+\alpha}\)

Với \(\alpha>0\):

\[
\lim_{x\to\infty}\frac{x\ln x}{x^{1+\alpha}}
=\lim_{x\to\infty}\frac{\ln x}{x^\alpha}=0
\]

Theo kết quả trên:

\[
n\ln n=o(n^{1+\alpha})
\]

Như vậy, bất kỳ số mũ cố định nào lớn hơn 1 đều cuối cùng vượt \(n\ln n\), dù chênh lệch số mũ nhỏ.

### 7.3. L'Hôpital có thể phải áp dụng nhiều lần

Xét:

\[
\lim_{x\to\infty}\frac{x^2}{e^x}
\]

Đây là dạng \(\infty/\infty\). Lần thứ nhất:

\[
\lim_{x\to\infty}\frac{2x}{e^x}
\]

Vẫn là dạng \(\infty/\infty\). Áp dụng lần thứ hai:

\[
\lim_{x\to\infty}\frac{2}{e^x}=0
\]

Suy ra \(x^2=o(e^x)\). Có thể lặp lại quy tắc nếu các điều kiện tiếp tục được thỏa mãn.

### 7.4. Những điều L'Hôpital không cho phép

- Không áp dụng trực tiếp cho dạng không phải \(0/0\) hoặc \(\infty/\infty\) nếu chưa biến đổi hợp lệ.
- Không kết luận giới hạn của \(f/g\) chỉ từ một vài giá trị đạo hàm tại các điểm riêng lẻ.
- Không bỏ qua điều kiện khả vi và việc mẫu số đạo hàm khác 0 trong lân cận đang xét.
- Không dùng quy tắc này để suy ra quan hệ giữa các dãy rời rạc nếu chưa thiết lập hàm mở rộng thích hợp.
- Nếu giới hạn của tỉ số đạo hàm không tồn tại, điều đó không tự động chứng minh giới hạn ban đầu cũng không tồn tại.

## 8. Dùng tỉ số các số hạng liên tiếp

Đối với một dãy dương \(a_n\), đôi khi việc tính trực tiếp \(\lim a_n\) khó hơn việc xét:

\[
r_n=\frac{a_{n+1}}{a_n}
\]

Nếu giới hạn \(r=\lim r_n\) tồn tại:

- Nếu \(0\leq r<1\), thì \(a_n\to0\).
- Nếu \(r>1\), thì \(a_n\to+\infty\).
- Nếu \(r=1\), phép thử này không đưa ra kết luận chung.

Lý do ở trường hợp \(r<1\): chọn \(q\) sao cho \(r<q<1\). Từ một chỉ số đủ lớn, \(a_{n+1}\leq q a_n\). Lặp bất đẳng thức cho thấy dãy bị chặn trên bởi một cấp số nhân giảm và tiến về 0.

Ở trường hợp \(r>1\), chọn \(q\) sao cho \(1<q<r\). Từ một chỉ số đủ lớn, \(a_{n+1}\geq q a_n\), nên dãy tăng ít nhất theo cấp số nhân và tiến đến vô hạn.

### 8.1. So sánh hai dãy bằng tỉ số liên tiếp

Muốn so sánh hai dãy dương \(a_n\) và \(b_n\), đặt \(c_n=a_n/b_n\). Ta có:

\[
\frac{c_{n+1}}{c_n}
=\frac{a_{n+1}/a_n}{b_{n+1}/b_n}
\]

Nếu giới hạn của vế phải là \(r<1\), thì \(c_n\to0\), suy ra \(a_n=o(b_n)\). Nếu giới hạn lớn hơn 1, thì \(c_n\to+\infty\), suy ra \(b_n=o(a_n)\). Nếu giới hạn bằng 1, chưa thể kết luận.

Ví dụ, đặt \(a_n=n!\), \(b_n=3^n\). Khi đó:

\[
\frac{a_{n+1}/b_{n+1}}{a_n/b_n}
=\frac{n+1}{3}\longrightarrow+\infty
\]

Vì vậy \(n!/3^n\to+\infty\), hay \(3^n=o(n!)\).

### 8.2. Trường hợp tỉ số bằng 1 là không đủ

Xét ba dãy dương:

\[
a_n=n,\qquad b_n=n^2,\qquad c_n=2^n
\]

Ta có:

\[
\frac{a_{n+1}}{a_n}\to1,\qquad
\frac{b_{n+1}}{b_n}\to1
\]

nhưng cả \(a_n\) và \(b_n\) đều tăng đến vô hạn, còn \(a_n/b_n=1/n\to0\). Một dãy khác như \(d_n=n^3\) cũng có tỉ số liên tiếp tiến đến 1, nhưng tăng nhanh hơn \(n^2\). Vì vậy, giới hạn tỉ số liên tiếp bằng 1 không phân biệt được các tốc độ tăng này.

Quy tắc tỉ số của các số hạng liên tiếp thường được gọi là phép thử tỉ số trong các bài toán dãy hoặc chuỗi. Khi xét chuỗi vô hạn \(\sum a_n\), tiêu chuẩn hội tụ bằng tỉ số có kết luận riêng về chuỗi; không được nhầm kết luận hội tụ chuỗi với kết luận so sánh hai hàm chi phí.

## 9. Khi giới hạn tỉ số không tồn tại

Nếu \(\lim f(n)/g(n)\) không tồn tại, không có nghĩa hai hàm không thể so sánh. Có thể tỉ số dao động, nhưng vẫn bị chặn trên hoặc dưới.

Ví dụ:

\[
f(n)=n(2+\sin n),\qquad g(n)=n
\]

Ta có:

\[
\frac{f(n)}{g(n)}=2+\sin n
\]

Tỉ số không có giới hạn do dao động, nhưng luôn nằm trong đoạn \([1,3]\). Vì vậy:

\[
n\leq f(n)\leq3n
\]

và \(f(n)=\Theta(n)\).

Có thể dùng giới hạn trên và giới hạn dưới:

- Nếu \(\limsup f(n)/g(n)<\infty\), thì \(f=O(g)\), với các điều kiện không âm và \(g>0\) từ một ngưỡng.
- Nếu \(\liminf f(n)/g(n)>0\), thì \(f=\Omega(g)\).
- Nếu cả hai điều kiện cùng đúng, thì \(f=\Theta(g)\).

Nếu tỉ số không bị chặn trên, điều đó chưa đủ để kết luận \(f=\omega(g)\): tỉ số có thể có lúc rất lớn nhưng cũng có lúc gần 0. Để kết luận \(f/g\to+\infty\), tỉ số phải vượt mọi hằng số dương từ một ngưỡng trở đi.

## 10. Bảng so sánh một số tốc độ tăng

Các giới hạn sau thường hữu ích trong phân tích thuật toán:

| Hai hàm cần so sánh | Giới hạn tỉ số | Kết luận |
|---|---|---|
| \(\log n\) và \(n^\alpha\), \(\alpha>0\) | \(\log n/n^\alpha\to0\) | \(\log n=o(n^\alpha)\) |
| \(n^a\) và \(n^b\), \(0<a<b\) | \(n^a/n^b\to0\) | \(n^a=o(n^b)\) |
| \(n^k\) và \(c^n\), \(c>1\) | \(n^k/c^n\to0\) | \(n^k=o(c^n)\) |
| \(a^n\) và \(b^n\), \(1<a<b\) | \((a/b)^n\to0\) | \(a^n=o(b^n)\) |
| \(c^n\) và \(n!\), \(c>1\) | \(c^n/n!\to0\) | \(c^n=o(n!)\) |
| \(n^k\) và \(n^k+n^{k-1}\) | Tỉ số \(\to1\) | Cùng bậc \(\Theta(n^k)\) |

Các kết luận đều xét khi \(n\to\infty\) và các hằng số mũ được giữ cố định. Nếu số mũ cũng là tham số đầu vào, phải phân tích theo nhiều tham số thay vì dùng bảng một biến một cách máy móc.

## 11. Liên hệ với đánh giá thuật toán

Giới hạn tỉ số là công cụ toán học để so sánh các hàm chi phí sau khi đã xây dựng mô hình thuật toán. Nó không thay thế bước đếm phép toán, xác định đầu vào hoặc chọn mô hình máy tính.

Ví dụ, nếu hai thuật toán có thời gian:

\[
T_A(n)=4n\log n+20n,\qquad
T_B(n)=n^{1.2}+3n
\]

ta xét:

\[
\frac{T_A(n)}{T_B(n)}
\]

Các số hạng bậc thấp có thể bỏ qua khi lấy giới hạn. Do \(n\log n=o(n^{1.2})\), tỉ số tiến về 0. Vì vậy, \(T_A=o(T_B)\): theo mô hình tiệm cận, thuật toán A tăng chậm hơn B khi \(n\) đủ lớn.

Tuy nhiên, kết luận tiệm cận không xác định ngưỡng giao nhau cụ thể. Với hằng số triển khai, phần cứng và kích thước đầu vào thực tế, thuật toán B vẫn có thể chạy nhanh hơn trên một khoảng kích thước hữu hạn. Đo thực nghiệm giúp đánh giá vùng kích thước đó; giới hạn tỉ số giải thích xu hướng khi kích thước tiếp tục tăng.

Khi thời gian có nhiều tham số, tỉ số phải được xét trên miền và chế độ tăng đã xác định. Chẳng hạn \(T(n,m)/G(n,m)\) có thể tiến về 0 khi \(m=\Theta(n)\), nhưng không có cùng kết luận nếu \(m\) cố định hoặc lớn hơn \(n\) rất nhiều. Không được dùng một đường tiến tới vô hạn duy nhất để khẳng định cận đồng đều trên mọi cặp \((n,m)\).

## 12. Những sai lầm thường gặp

- **Thấy tỉ số tiến đến một số bất kỳ rồi kết luận hai hàm bằng nhau.** Giới hạn dương hữu hạn chỉ chứng minh cùng bậc \(\Theta\), không chứng minh hai hàm bằng nhau.
- **Nhầm \(O\) với \(\Theta\).** Cận trên không tự cung cấp cận dưới.
- **Coi giới hạn bằng 1 là hai hàm tương đương theo mọi nghĩa.** Nó cho cùng bậc tiệm cận trong điều kiện phù hợp, nhưng không có nghĩa giá trị bằng nhau hoặc sai khác bị chặn bởi một hằng số cộng.
- **Kết luận từ vài giá trị đầu.** Quan hệ tiệm cận nói về hành vi khi \(n\) đủ lớn, không phải thứ tự ở mọi kích thước nhỏ.
- **Dùng L'Hôpital cho dạng không phù hợp.** Cần kiểm tra dạng vô định và điều kiện khả vi trước khi áp dụng.
- **Nhầm đạo hàm của hàm với hiệu của dãy.** Với dãy rời rạc, cần lập luận theo số hạng hoặc xây dựng hàm mở rộng.
- **Kết luận từ tỉ số liên tiếp bằng 1.** Trường hợp này không cho biết dãy tăng đến 0, một hằng số hay vô hạn.
- **Nhầm phép thử tỉ số của chuỗi với so sánh tốc độ tăng của hàm.** Hai câu hỏi có liên quan nhưng kết luận cần được phát biểu đúng đối tượng.
- **Bỏ qua miền tham số.** Với hàm nhiều biến, cận phải đúng trên chế độ tăng đã nêu.
- **Bỏ qua chi phí số học lớn.** Một phép toán trên số nguyên dài có thể không phải thời gian hằng số trong mô hình bit.

## 13. Quy trình dùng giới hạn tỉ số

Khi cần so sánh hai hàm chi phí, hãy thực hiện:

1. Xác định miền \(n\) đủ lớn để hai hàm xác định và mẫu số dương.
2. Viết tỉ số \(R(n)=f(n)/g(n)\).
3. Chia cho lũy thừa cao nhất, lấy logarit hoặc biến đổi đại số để đơn giản biểu thức.
4. Nếu có dạng \(0/0\) hoặc \(\infty/\infty\), kiểm tra điều kiện rồi mới dùng L'Hôpital.
5. Nếu là dãy tích hoặc giai thừa, cân nhắc tỉ số giữa hai số hạng liên tiếp.
6. Diễn giải giới hạn 0, hằng số dương, vô hạn hoặc trường hợp không tồn tại theo đúng ký hiệu tiệm cận.
7. Nếu giới hạn không tồn tại, kiểm tra trực tiếp cận trên, cận dưới, giới hạn trên và giới hạn dưới.
8. Ghi rõ đây là so sánh theo trường hợp nào và theo chế độ tăng nào của các tham số.

## 14. Bài tập tự luyện

**Bài 1.** Dùng giới hạn tỉ số để so sánh \(f(n)=7n^3+2n\) và \(g(n)=4n^3-5n^2+1\).

**Gợi ý đáp án:** Chia cả tử và mẫu của \(f/g\) cho \(n^3\):

\[
\lim_{n\to\infty}\frac{7+2/n^2}{4-5/n+1/n^3}
=\frac74
\]

Giới hạn dương hữu hạn nên \(f(n)=\Theta(g(n))=\Theta(n^3)\).

**Bài 2.** Với \(\alpha>0\), hãy xác định quan hệ giữa \(\ln n\) và \(n^\alpha\).

**Gợi ý đáp án:** Dùng L'Hôpital cho hàm thực:

\[
\lim_{x\to\infty}\frac{\ln x}{x^\alpha}
=\lim_{x\to\infty}\frac{1/x}{\alpha x^{\alpha-1}}
=\lim_{x\to\infty}\frac{1}{\alpha x^\alpha}=0
\]

Do đó \(\ln n=o(n^\alpha)\).

**Bài 3.** Xét \(a_n=n!/5^n\). Dùng tỉ số hai số hạng liên tiếp để chứng minh \(a_n\to+\infty\).

**Gợi ý đáp án:**

\[
\frac{a_{n+1}}{a_n}=\frac{n+1}{5}\to+\infty
\]

Từ một chỉ số đủ lớn, tỉ số lớn hơn 2. Vì vậy mỗi số hạng sau ít nhất gấp đôi số hạng trước, nên dãy tiến đến vô hạn.

**Bài 4.** Cho \(f(n)=n(2+\sin n)\) và \(g(n)=n\). Tỉ số \(f/g\) không có giới hạn. Hãy chứng minh \(f=\Theta(g)\).

**Gợi ý đáp án:** Vì \(-1\leq\sin n\leq1\), nên \(1\leq2+\sin n\leq3\). Nhân với \(n>0\) được \(n\leq f(n)\leq3n\). Do đó \(f(n)=\Theta(n)=\Theta(g(n))\), dù giới hạn tỉ số không tồn tại.

## Kết luận

Giới hạn tỉ số \(f(n)/g(n)\) là cách trực tiếp để xác định quan hệ tăng trưởng: giới hạn bằng 0 cho quan hệ \(o\), giới hạn dương hữu hạn cho quan hệ \(\Theta\), và giới hạn vô hạn cho quan hệ \(\omega\), khi các điều kiện về miền và dấu được thỏa mãn. Quy tắc L'Hôpital hỗ trợ tính các giới hạn dạng vô định của hàm khả vi; tỉ số số hạng liên tiếp hữu ích với các dãy tích và giai thừa. Nếu giới hạn không tồn tại hoặc bằng 1 trong phép thử liên tiếp, vẫn cần quay lại các bất đẳng thức và định nghĩa tiệm cận. Khi áp dụng đúng miền và mô hình chi phí, công cụ này giúp so sánh thuật toán có cơ sở toán học rõ ràng.
