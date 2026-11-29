# Nội suy và xấp xỉ hàm

Trong chương trình, ta thường chỉ biết giá trị của một hàm tại một số điểm: một bảng tra, các mẫu đo, các mốc của một đường cong hoặc kết quả của một phép tính tốn kém. Để ước lượng giá trị tại nơi chưa biết, có thể xây dựng một hàm đơn giản hơn từ những thông tin đó.

Hai hướng cơ bản là **nội suy**, yêu cầu hàm dựng được đi qua các điểm dữ liệu, và **xấp xỉ**, tìm một hàm gần đối tượng cần mô tả theo một tiêu chí đã chọn. Sự khác biệt này quyết định cách lập bài toán, cách giải và cách đánh giá kết quả.

Bài học trình bày nội suy tuyến tính, nội suy đa thức, nội suy từng đoạn và hai cách xấp xỉ quen thuộc: Taylor và bình phương tối thiểu. Trọng tâm là mô hình toán học, sai số và những điều dữ liệu hữu hạn chưa đủ để bảo đảm.

## 1. Từ dữ liệu rời rạc đến một hàm

Giả sử có các cặp dữ liệu:

\[
(x_0,y_0),\ldots,(x_n,y_n),
\]

với các nút \(x_i\) phân biệt. Ta muốn xây dựng một hàm \(g(x)\) để dùng ở những giá trị \(x\) chưa có trong bảng.

Trong bài toán nội suy:

\[
g(x_i)=y_i\quad\text{với mọi }i=0,\ldots,n.
\]

Trong bài toán xấp xỉ, có thể không yêu cầu các đẳng thức đó. Thay vào đó, chọn \(g\) để giảm một đại lượng như:

\[
\max_{x\in[a,b]}|f(x)-g(x)|,
\]

hoặc:

\[
\sum_{i=0}^{n}(g(x_i)-y_i)^2.
\]

Hai biểu thức đo hai thứ khác nhau: sai số lớn nhất trên một khoảng liên tục và tổng bình phương sai số tại các điểm dữ liệu.

### Nội suy và ngoại suy

Nếu các nút nằm trong \([x_0,x_n]\) sau khi sắp tăng:

- Ước lượng tại \(x\in[x_0,x_n]\) là nội suy trong miền dữ liệu.
- Dùng mô hình tại \(x\) ngoài khoảng đó là ngoại suy.

Ngoại suy cần thận trọng vì hình dạng bên ngoài miền quan sát ít được dữ liệu ràng buộc. Một hàm khớp rất tốt các điểm đã biết có thể cho dự đoán rất khác ở bên ngoài.

## 2. Dữ liệu hữu hạn không xác định duy nhất hàm gốc

Xét ba điểm:

\[
(0,1),\quad(1,2),\quad(2,5).
\]

Đa thức:

\[
p(x)=x^2+1
\]

đi qua cả ba điểm. Nhưng với mọi số thực \(K\), hàm:

\[
q_K(x)=x^2+1+Kx(x-1)(x-2)
\]

cũng đi qua cả ba điểm vì phần bổ sung bằng \(0\) tại \(0,1,2\).

Tại \(x=3\):

\[
p(3)=10,\qquad q_K(3)=10+6K.
\]

Tại \(x=1/2\), hai hàm cũng có thể khác nhau:

\[
q_K(1/2)=\frac54+\frac{3K}{8}.
\]

Vì vậy, ngay cả bên trong miền dữ liệu, việc đi qua các mẫu chưa xác định được giá trị thật nếu không có giả thiết thêm về hàm gốc.

Khi chọn đa thức bậc không quá \(2\), ta đã thêm một ràng buộc mô hình. Ràng buộc đó tạo ra một nghiệm nội suy duy nhất trong lớp đã chọn, nhưng chưa chứng minh hàm gốc nhất thiết thuộc lớp đó.

## 3. Nội suy tuyến tính giữa hai điểm

Cho hai nút \(x_0<x_1\). Đường thẳng qua \((x_0,y_0)\) và \((x_1,y_1)\) là:

\[
p_1(x)
=y_0+\frac{x-x_0}{x_1-x_0}(y_1-y_0).
\]

Đặt:

\[
t=\frac{x-x_0}{x_1-x_0},
\]

thì:

\[
p_1(x)=(1-t)y_0+ty_1.
\]

Với \(x\in[x_0,x_1]\), ta có \(0\le t\le1\). Kết quả là một tổ hợp có trọng số không âm, tổng trọng số bằng \(1\), nên nằm giữa \(y_0\) và \(y_1\).

Ví dụ, giữa \((0,1)\) và \((1,2)\):

\[
p_1(1/2)=\frac12\cdot1+\frac12\cdot2=1,5.
\]

Nếu hàm gốc thực sự là \(f(x)=x^2+1\), thì \(f(1/2)=1,25\). Đường nội suy đi qua hai đầu mút nhưng không trùng hàm ở giữa.

### Sai số khi biết độ cong của hàm

Nếu \(y_i=f(x_i)\), \(f\) có đạo hàm cấp hai liên tục trên đoạn, thì với một điểm thích hợp \(\xi\) trong đoạn:

\[
f(x)-p_1(x)
=\frac{f''(\xi)}{2}(x-x_0)(x-x_1).
\]

Nếu \(|f''(x)|\le M\) trên đoạn có độ dài \(h=x_1-x_0\), suy ra:

\[
|f(x)-p_1(x)|\le\frac{Mh^2}{8}
\quad\text{với }x\in[x_0,x_1].
\]

Hệ số \(h^2\) giải thích vì sao giảm độ dài đoạn giúp cải thiện nội suy tuyến tính đối với hàm đủ trơn. Cận này dùng giả thiết về \(f''\); nó không thể được bảo đảm chỉ từ hai giá trị mẫu tùy ý.

## 4. Nội suy đa thức và tính duy nhất

Với \(n+1\) nút phân biệt, tồn tại duy nhất một đa thức bậc không quá \(n\) đi qua mọi điểm dữ liệu.

Điều kiện “không quá \(n\)” quan trọng: các dữ liệu có thể nằm trên một đa thức bậc thấp hơn. Chẳng hạn ba điểm thẳng hàng có đa thức nội suy bậc không quá \(2\), nhưng nghiệm thực tế có thể chỉ bậc \(1\).

### Vì sao duy nhất?

Giả sử \(p\) và \(q\) đều có bậc không quá \(n\) và khớp tại \(n+1\) nút phân biệt. Khi đó \(p-q\) có ít nhất \(n+1\) nghiệm phân biệt.

Một đa thức khác không bậc không quá \(n\) không thể có quá \(n\) nghiệm phân biệt. Vì vậy \(p-q\) phải là đa thức không, tức \(p=q\).

Lập luận này xác lập tính duy nhất trong lớp đa thức đã chọn, không phải tính duy nhất của mọi hàm có thể đi qua dữ liệu.

## 5. Dạng Lagrange: dựng trực tiếp đa thức nội suy

Định nghĩa các đa thức cơ sở:

\[
L_i(x)=
\prod_{\substack{0\le j\le n\\j\ne i}}
\frac{x-x_j}{x_i-x_j}.
\]

Vì các nút phân biệt, các mẫu số khác \(0\). Ta có:

\[
L_i(x_j)=
\begin{cases}
1,&i=j,\\
0,&i\ne j.
\end{cases}
\]

Do đó:

\[
\boxed{p_n(x)=\sum_{i=0}^{n}y_iL_i(x).}
\]

Thay \(x=x_k\), mọi số hạng trừ số hạng thứ \(k\) bằng \(0\), nên \(p_n(x_k)=y_k\). Công thức cũng cho thấy sự tồn tại của đa thức nội suy.

### Ví dụ với ba điểm

Với các nút \(0,1,2\), các cơ sở là:

\[
L_0(x)=\frac{(x-1)(x-2)}{2},
\]

\[
L_1(x)=-x(x-2),
\]

\[
L_2(x)=\frac{x(x-1)}{2}.
\]

Dùng giá trị \(1,2,5\):

\[
p_2(x)=L_0(x)+2L_1(x)+5L_2(x)=x^2+1.
\]

Tại \(x=1/2\), ta có:

\[
L_0=\frac38,\quad L_1=\frac34,\quad L_2=-\frac18.
\]

Suy ra:

\[
p_2(1/2)=\frac38+2\cdot\frac34-5\cdot\frac18=\frac54.
\]

Không giống nội suy tuyến tính trong một đoạn, các trọng số Lagrange của nội suy đa thức toàn cục có thể âm. Vì vậy, kết quả không nhất thiết nằm giữa các giá trị mẫu.

## 6. Dạng Newton và sai phân chia

Một cách biểu diễn khác của cùng đa thức dùng các sai phân chia.

Đặt:

\[
f[x_i]=y_i,
\]

và với các nút liên tiếp:

\[
f[x_i,\ldots,x_{i+k}]
=
\frac{f[x_{i+1},\ldots,x_{i+k}]
-f[x_i,\ldots,x_{i+k-1}]}
{x_{i+k}-x_i}.
\]

Dạng Newton là:

\[
\begin{aligned}
p_n(x)={}&f[x_0]
+f[x_0,x_1](x-x_0)\\
&+f[x_0,x_1,x_2](x-x_0)(x-x_1)\\
&+\cdots
+f[x_0,\ldots,x_n]\prod_{j=0}^{n-1}(x-x_j).
\end{aligned}
\]

Với ba điểm đang xét:

\[
f[0]=1,
\quad f[0,1]=1,
\quad f[1,2]=3,
\quad f[0,1,2]=\frac{3-1}{2-0}=1.
\]

Nên:

\[
p_2(x)=1+x+x(x-1)=x^2+1.
\]

Lagrange và Newton không tạo ra hai đa thức nội suy khác nhau. Chúng là hai biểu diễn của cùng một đa thức duy nhất, nhưng có cách xây dựng và tính toán khác nhau.

Dạng Newton thuận tiện khi bổ sung nút: các số hạng cũ vẫn giữ được và thêm số hạng bậc cao hơn. Có thể đánh giá đa thức theo dạng lồng nhau để tránh tính lại mọi tích từ đầu.

## 7. Dạng barycentric để đánh giá nội suy

Một biểu diễn hữu ích khác sử dụng trọng số:

\[
w_i=\frac{1}{\prod_{j\ne i}(x_i-x_j)}.
\]

Với \(x\) không trùng nút, đa thức nội suy có thể được tính bằng:

\[
p_n(x)=
\frac{\displaystyle\sum_{i=0}^{n}\frac{w_iy_i}{x-x_i}}
{\displaystyle\sum_{i=0}^{n}\frac{w_i}{x-x_i}}.
\]

Nếu \(x=x_i\), phải trả trực tiếp \(y_i\) thay vì đưa vào công thức có mẫu \(x-x_i\).

Công thức này đánh giá cùng đa thức Lagrange nhưng có thể tái sử dụng trọng số khi cần tính ở nhiều điểm. Khi cài đặt vẫn cần xét cách tạo trọng số, thang đo của nút và số học hữu hạn. Chọn một biểu diễn tốt không loại bỏ độ nhạy vốn có của bài toán nội suy.

Đối với nền tảng toán học, điểm cần hiểu là **đa thức** và **cách đánh giá đa thức** là hai tầng khác nhau. Hai công thức tương đương trong số học chính xác có thể có hành vi sai số làm tròn khác nhau.

## 8. Sai số nội suy đa thức và vai trò của nút

Giả sử \(y_i=f(x_i)\), các nút thuộc một khoảng, và \(f\) có đạo hàm cấp \(n+1\) liên tục trên khoảng chứa cả các nút lẫn điểm đang xét. Khi đó:

\[
f(x)-p_n(x)
=
\frac{f^{(n+1)}(\xi)}{(n+1)!}
\prod_{i=0}^{n}(x-x_i)
\]

với một điểm \(\xi\) thích hợp trong khoảng liên quan.

Công thức chỉ ra hai thành phần:

- Độ lớn đạo hàm cấp cao của hàm gốc.
- Tích khoảng cách từ điểm đánh giá tới các nút.

Không thể kết luận “tăng bậc luôn giảm sai số” chỉ vì mẫu có giai thừa. Đạo hàm cấp cao và tích khoảng cách cũng thay đổi khi tăng số nút.

Các đa thức toàn cục bậc cao với nút cách đều có thể dao động mạnh gần biên đối với một số hàm. Chọn các nút tập trung hơn gần hai đầu khoảng, hoặc dùng đa thức bậc thấp theo từng đoạn, là những hướng cần cân nhắc theo bài toán. Không có lựa chọn nào tự bảo đảm mọi dữ liệu đều cho xấp xỉ tốt nếu thiếu giả thiết về hàm và sai số dữ liệu.

### Dữ liệu nhiễu có thể bị khuếch đại

Nếu dữ liệu thay đổi từ \(y_i\) thành \(y_i+\delta y_i\), thì do tính tuyến tính theo các giá trị dữ liệu:

\[
\delta p_n(x)=\sum_{i=0}^{n}\delta y_iL_i(x).
\]

Suy ra:

\[
|\delta p_n(x)|
\le
\left(\max_i|\delta y_i|\right)
\sum_{i=0}^{n}|L_i(x)|.
\]

Nếu tổng độ lớn các cơ sở lớn tại một điểm, nhiễu nhỏ ở các mẫu có thể gây sai khác lớn ở kết quả nội suy. Đây là sự nhạy của mô hình đối với dữ liệu, khác với lỗi do lập trình hoặc làm tròn.

## 9. Nội suy từng đoạn

Thay vì một đa thức bậc cao trên toàn khoảng, có thể dùng một hàm đơn giản trên từng đoạn \([x_i,x_{i+1}]\).

### Tuyến tính từng đoạn

Với \(x\in[x_i,x_{i+1}]\):

\[
s(x)
=y_i+\frac{x-x_i}{x_{i+1}-x_i}(y_{i+1}-y_i).
\]

Hàm đi qua mọi nút và liên tục. Tuy nhiên, độ dốc có thể thay đổi đột ngột tại các nút, nên thường không khả vi ở đó.

Nếu hàm gốc có đạo hàm cấp hai được chặn bởi \(M\) trên toàn khoảng và:

\[
h=\max_i(x_{i+1}-x_i),
\]

thì sai số lớn nhất của nội suy tuyến tính từng đoạn không vượt:

\[
\frac{Mh^2}{8}.
\]

Đây là cận trên trong số học chính xác với dữ liệu mẫu chính xác và giả thiết độ trơn đã nêu.

### Spline bậc ba

Một spline bậc ba dùng đa thức bậc không quá \(3\) trên mỗi đoạn. Ngoài khớp giá trị tại nút, một mô hình spline thường còn yêu cầu đạo hàm cấp một và cấp hai liên tục tại các nút trong.

Cần thêm điều kiện biên để xác định một spline cụ thể. Ví dụ, spline tự nhiên đặt đạo hàm cấp hai bằng \(0\) ở hai đầu. Đây là một lựa chọn mô hình, không phải một tính chất tự suy ra từ các giá trị mẫu.

Độ trơn không đồng nghĩa bảo toàn mọi hình dạng. Một spline có thể vượt quá phạm vi các giá trị lân cận hoặc tạo dao động. Nếu bài toán yêu cầu luôn không âm hoặc đơn điệu, cần chọn phương pháp và ràng buộc phù hợp, rồi kiểm tra các tính chất đó riêng.

## 10. Giả mã nội suy tuyến tính từng đoạn

Cho các nút đã được kiểm tra:

\[
x_0<x_1<\cdots<x_n,\qquad n\ge1.
\]

Giả mã dưới đây chỉ nội suy trong miền dữ liệu:

```text
interpolateLinear(X, Y, x):
    require X and Y have the same length, at least 2
    require X is strictly increasing
    require the numeric inputs are finite

    last = length(X) - 1

    if x < X[0] or x > X[last]:
        return OUTSIDE_DOMAIN

    if x == X[last]:
        return Y[last]

    lo = 0
    hi = last

    while hi - lo > 1:
        mid = floor((lo + hi) / 2)
        if X[mid] <= x:
            lo = mid
        else:
            hi = mid

    t = (x - X[lo]) / (X[lo + 1] - X[lo])
    return (1 - t) * Y[lo] + t * Y[lo + 1]
```

Vòng tìm đoạn dùng tìm kiếm nhị phân, nên tốn \(O(\log n)\) phép so sánh theo số đoạn; tính giá trị trên đoạn đã xác định dùng số phép toán hằng số. Việc kiểm tra toàn bộ bảng có tăng nghiêm ngặt hay không cần \(O(n)\) thao tác và có thể được thực hiện một lần khi tạo bảng.

Điều kiện nút phân biệt ngăn phép chia cho \(0\). Nếu hai mẫu có cùng hoành độ nhưng tung độ khác nhau, không có một hàm đơn trị nào đi qua cả hai. Nếu cùng cả hoành độ và tung độ, chúng là dữ liệu lặp cần được xử lý theo chính sách đầu vào, không phải hai nút phân biệt mới.

Cách xử lý ngoài miền là một phần của đặc tả. Có thể báo lỗi, chặn ở biên hoặc cho phép ngoại suy, nhưng phải chọn rõ thay vì để hành vi phát sinh tình cờ từ phép tìm đoạn.

## 11. Xấp xỉ Taylor: dùng thông tin đạo hàm tại một điểm

Nội suy dùng giá trị tại nhiều nút. Xấp xỉ Taylor dùng giá trị hàm và các đạo hàm tại một tâm \(a\):

\[
T_m(x)=\sum_{k=0}^{m}\frac{f^{(k)}(a)}{k!}(x-a)^k.
\]

Với các giả thiết độ trơn phù hợp, phần dư có dạng:

\[
f(x)-T_m(x)
=\frac{f^{(m+1)}(\xi)}{(m+1)!}(x-a)^{m+1}.
\]

Ví dụ, quanh \(a=0\):

\[
e^x\approx1+x+\frac{x^2}{2}.
\]

Nếu \(|x|\le r\), ta có cận:

\[
\left|e^x-\left(1+x+\frac{x^2}{2}\right)\right|
\le\frac{e^r r^3}{6}.
\]

Xấp xỉ Taylor thường được dùng theo miền quanh tâm với cận phần dư đã phân tích. Một đa thức Taylor khớp nhiều đạo hàm tại tâm không có nghĩa nó tốt như nhau trên một khoảng rất rộng.

Không nên nhầm đa thức Taylor với đa thức nội suy đi qua các mẫu bất kỳ. Hai mô hình khai thác những loại thông tin khác nhau, dù đều tạo ra đa thức.

## 12. Bình phương tối thiểu: không bắt buộc đi qua từng mẫu

Nếu dữ liệu có nhiễu hoặc muốn dùng mô hình ít tham số hơn số điểm, việc khớp chính xác mọi mẫu có thể không phù hợp.

Chọn mô hình đường thẳng:

\[
g(x)=c_0+c_1x.
\]

Bài toán bình phương tối thiểu tìm \(c_0,c_1\) để giảm:

\[
J(c_0,c_1)
=\sum_{i=0}^{n}(c_0+c_1x_i-y_i)^2.
\]

Đặt ma trận thiết kế:

\[
V=\begin{bmatrix}
1&x_0\\
1&x_1\\
\vdots&\vdots\\
1&x_n
\end{bmatrix},
\quad
\mathbf c=\begin{bmatrix}c_0\\c_1\end{bmatrix},
\quad
\mathbf y=\begin{bmatrix}y_0\\\vdots\\y_n\end{bmatrix}.
\]

Khi đó:

\[
\min_{\mathbf c}\|V\mathbf c-\mathbf y\|_2^2.
\]

Nếu các cột của \(V\) độc lập tuyến tính, nghiệm là duy nhất. Nó thỏa phương trình chuẩn:

\[
V^TV\mathbf c=V^T\mathbf y.
\]

Phương trình này hữu ích để suy luận toán học. Khi tính bằng số gần đúng, tạo \(V^TV\) có thể làm tăng khó khăn về điều kiện số; các phương pháp giải dựa trên phân rã phù hợp có thể tránh việc tạo trực tiếp hệ chuẩn. Việc chọn cách giải số là một vấn đề riêng với việc đặt đúng mục tiêu bình phương tối thiểu.

### So sánh với nội suy trên cùng dữ liệu

Với ba điểm \((0,1),(1,2),(2,5)\), đường thẳng bình phương tối thiểu là:

\[
g(x)=\frac23+2x.
\]

Các giá trị dự đoán tại ba nút là:

\[
\frac23,\quad\frac83,\quad\frac{14}{3}.
\]

Phần dư theo quy ước \(y_i-g(x_i)\) là:

\[
\frac13,\quad-\frac23,\quad\frac13,
\]

với tổng bình phương:

\[
\frac19+\frac49+\frac19=\frac23.
\]

Đường thẳng không đi qua mọi mẫu. Nó tối ưu tiêu chí đã đặt trong lớp đường thẳng. Trong khi đó, đa thức nội suy bậc không quá \(2\) là \(x^2+1\) và có sai số khớp mẫu bằng \(0\).

Không thể chỉ từ sai số tại mẫu bằng \(0\) mà kết luận đa thức sẽ dự đoán dữ liệu mới tốt hơn. Nếu dữ liệu có nhiễu, tiêu chí đánh giá cần phản ánh mục tiêu ngoài việc khớp những số đã quan sát.

## 13. Cơ sở biểu diễn ảnh hưởng việc tính toán

Có thể viết đa thức theo cơ sở đơn thức:

\[
p(x)=c_0+c_1x+\cdots+c_mx^m.
\]

Khi khớp dữ liệu, ma trận có các cột \(1,x,x^2,\ldots\). Nếu \(|x|\) lớn hoặc bậc cao, các cột có thể có thang rất khác nhau, làm việc xác định hệ số nhạy trong số học hữu hạn.

Những lựa chọn cần xét gồm:

- Tịnh tiến và đổi thang biến để miền nằm gần một khoảng chuẩn.
- Dùng cơ sở phù hợp hơn với miền và tiêu chí xấp xỉ.
- Dùng biểu diễn Newton hoặc barycentric khi nội suy thay vì luôn khai triển về lũy thừa.
- Dùng từng đoạn nếu một đa thức toàn cục tạo mô hình quá nhạy hoặc quá phức tạp.

Các lựa chọn này hỗ trợ tính toán, nhưng không biến dữ liệu thiếu hoặc nhiễu thành dữ liệu chính xác. Cần phân biệt điều kiện của bài toán, cách biểu diễn và độ ổn định của thuật toán đánh giá.

## 14. Đánh giá sai số đúng với mục tiêu

Có nhiều chỉ số, và mỗi chỉ số hỗ trợ một loại kết luận:

| Chỉ số | Cho biết điều gì? | Giới hạn |
|---|---|---|
| Sai số tại các nút nội suy | Mức đáp ứng điều kiện khớp mẫu | Trong số học chính xác thường bằng \(0\), không đo chất lượng giữa các nút |
| Sai số lớn nhất trên một tập kiểm tra | Trường hợp xấu nhất trong tập đã kiểm tra | Chưa phải cận trên toàn khoảng nếu không có lập luận bổ sung |
| Sai số bình phương trung bình | Mức sai lệch tổng hợp trên tập đã chọn | Có thể che một số sai lệch cục bộ lớn |
| Cận sai số từ đạo hàm | Bảo đảm theo giả thiết về hàm và miền | Cần có cận đạo hàm đáng tin cậy |
| Sai khác giữa các mô hình hoặc mức lấy mẫu | Một tín hiệu về độ nhạy hoặc hội tụ | Các mô hình có thể cùng mang một sai lệch chung |

Với tập kiểm tra gồm \(N\) điểm có giá trị tham chiếu, có thể tính:

\[
E_{\max}=\max_{1\le k\le N}|g(z_k)-f(z_k)|,
\]

và:

\[
\operatorname{RMSE}
=\sqrt{\frac1N\sum_{k=1}^{N}(g(z_k)-f(z_k))^2}.
\]

Nếu dữ liệu tham chiếu cũng có sai số, các chỉ số đo độ lệch đối với tham chiếu đó, không tự đo đúng sai số với hàm gốc lý tưởng.

Khi mục tiêu là dự đoán mẫu mới, nên đánh giá trên dữ liệu không dùng để khớp theo một quy trình phù hợp. Cách chia dữ liệu cần phản ánh cấu trúc bài toán; chẳng hạn không thể tùy ý trộn các quan sát phụ thuộc rồi coi chúng như những mẫu độc lập.

## 15. Những giới hạn cần nêu khi sử dụng mô hình

### Độ trơn là giả thiết, không phải hệ quả của bảng mẫu

Một số điểm nhìn có vẻ nằm trên đường cong trơn không chứng minh hàm gốc có mọi đạo hàm cần dùng trong cận sai số.

### Bậc cao không tự bảo đảm chính xác hơn

Bậc cao tăng khả năng khớp mẫu nhưng có thể làm tăng dao động, độ nhạy và sai số tính toán. Cần xét miền sử dụng, nút và độ chính xác dữ liệu.

### Nhiều chữ số hiển thị không đồng nghĩa nhiều chữ số đúng

Kết quả có thể được in với rất nhiều chữ số dù mô hình chỉ đạt sai số cỡ \(10^{-3}\). Số chữ số báo cáo nên phù hợp mức bằng chứng độ chính xác.

### Ngoại suy cần giả thiết bổ sung

Hai hàm có thể khớp mọi mẫu nhưng khác tùy ý bên ngoài miền, như họ \(q_K\) ở đầu bài. Nếu cần ngoại suy, phải nêu mô hình hoặc hiểu biết bổ sung dùng để biện minh.

### Các yêu cầu hình dạng cần được đặc tả riêng

Không âm, đơn điệu, bảo toàn tổng hoặc giữ giá trị trong một khoảng là những điều kiện bổ sung. Nội suy chính xác tại nút không tự bảo đảm chúng ở mọi điểm.

## 16. Bài tập thực hành

### Bài 1 — Nội suy tuyến tính

Cho hai điểm \((2,4)\), \((6,12)\). Tính giá trị nội suy tại \(x=3\).

**Gợi ý kết quả.** \(t=(3-2)/(6-2)=1/4\), nên \(p(3)=(3/4)4+(1/4)12=6\).

### Bài 2 — Dựng đa thức Lagrange

Cho \((0,0),(1,1),(2,4)\). Viết đa thức nội suy bậc không quá \(2\) và tính tại \(x=3/2\).

**Gợi ý kết quả.** Đa thức là \(p(x)=x^2\), nên \(p(3/2)=9/4\). Tính duy nhất được hiểu trong lớp đa thức bậc không quá \(2\).

### Bài 3 — Cận sai số từng đoạn

Giả sử \(|f''(x)|\le8\) và độ dài đoạn lớn nhất là \(h=0,1\). Tìm cận sai số của nội suy tuyến tính từng đoạn.

**Gợi ý kết quả.** \(Mh^2/8=8\cdot0,01/8=0,01\), dưới các giả thiết về hàm và mẫu chính xác.

### Bài 4 — Phân biệt mục tiêu

Bạn có \(100\) mẫu đo có nhiễu và muốn một đường thẳng mô tả xu hướng. Có cần ép đường thẳng đi qua mọi điểm không? Hãy viết một tiêu chí xấp xỉ phù hợp.

**Gợi ý.** Có thể giảm tổng bình phương \(\sum_i(c_0+c_1x_i-y_i)^2\). Một đường thẳng nói chung không đi qua mọi mẫu; điều đó không vi phạm bài toán xấp xỉ đã đặt.

### Bài 5 — Dữ liệu lặp nút

Hai mẫu là \((1,2)\) và \((1,3)\). Có hàm đơn trị nào đi qua cả hai không? Vì sao công thức Lagrange cho hai nút không áp dụng?

**Gợi ý.** Một hàm không thể nhận đồng thời hai giá trị khác nhau tại cùng đầu vào. Các nút không phân biệt, nên mẫu \(x_0-x_1\) bằng \(0\).

### Bài 6 — Phản ví dụ cho ngoại suy

Với dữ liệu tại \(0,1,2\) của hàm \(x^2+1\), hãy tìm một đa thức cũng khớp dữ liệu nhưng cho giá trị \(16\) tại \(x=3\).

**Gợi ý kết quả.** Chọn \(K=1\) trong \(q_K(x)=x^2+1+Kx(x-1)(x-2)\). Khi đó \(q_1(3)=16\).

### Bài 7 — Kiểm tra yêu cầu hình dạng

Nếu tất cả \(y_i\ge0\), nội suy tuyến tính từng đoạn có giữ giá trị không âm bên trong miền dữ liệu không? Có thể suy nguyên kết luận đó cho mọi đa thức nội suy toàn cục không?

**Gợi ý.** Trên mỗi đoạn, tuyến tính là tổ hợp có trọng số không âm của hai đầu mút, nên không âm. Đa thức toàn cục có thể có trọng số cơ sở âm, nên cần phân tích riêng và không có bảo đảm chung tương tự.

## 17. Quy trình lựa chọn và kiểm tra

Khi cần dựng một hàm từ thông tin hữu hạn, hãy:

1. Xác định miền sử dụng và phân biệt nội suy với ngoại suy.
2. Xác định dữ liệu là giá trị chính xác, mẫu có nhiễu hay thông tin đạo hàm.
3. Chọn mục tiêu: khớp chính xác, giảm sai số trung bình, kiểm soát sai số lớn nhất hoặc bảo toàn hình dạng.
4. Chọn lớp hàm và kiểm tra điều kiện tồn tại, duy nhất nếu cần.
5. Chọn biểu diễn và thuật toán tính phù hợp với số học hữu hạn.
6. Đánh giá sai số bằng dữ liệu hoặc cận độc lập với việc chỉ khớp các nút.
7. Ghi rõ giả thiết về độ trơn, nhiễu, miền và chính sách ngoài miền.

Nội suy và xấp xỉ là cách đưa một tập thông tin hữu hạn vào một mô hình hàm có thể tính toán. Một kết quả đáng sử dụng cần sự khớp nhau giữa loại thông tin đã có, tiêu chí tối ưu, phương pháp tính và bằng chứng về sai số trên miền thực sự cần dùng.