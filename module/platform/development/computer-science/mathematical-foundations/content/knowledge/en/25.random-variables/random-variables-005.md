# Phân phối chung của nhiều biến ngẫu nhiên

Biết phân bố của số yêu cầu đến một hệ thống và phân bố của số yêu cầu thất bại chưa đủ để biết hai đại lượng liên hệ với nhau như thế nào. Tương tự, hai thuật toán có thể có cùng phân bố thời gian chạy riêng lẻ nhưng phản ứng rất khác nhau trên cùng một đầu vào.

**Phân phối chung**, còn gọi là phân phối đồng thời hoặc phân phối liên hợp, mô tả các giá trị của nhiều biến ngẫu nhiên trong cùng một mô hình. Nó giữ lại thông tin về những tổ hợp có thể xảy ra và xác suất của từng tổ hợp, thay vì chỉ mô tả từng đại lượng riêng biệt.

Bài học tập trung vào cách tính với phân phối chung rời rạc, sau đó giới thiệu hàm phân phối chung để mở rộng cách nhìn sang những mô hình khác.

## 1. Nhiều biến ngẫu nhiên trên cùng một phép thử

Cho các biến ngẫu nhiên:

\[
X_1,X_2,\ldots,X_n:\Omega\longrightarrow\mathbb R.
\]

Với một kết quả sơ cấp \(\omega\), ta thu được một bộ giá trị:

\[
\mathbf X(\omega)=
\bigl(X_1(\omega),X_2(\omega),\ldots,X_n(\omega)\bigr).
\]

Bộ \(\mathbf X=(X_1,\ldots,X_n)\) được gọi là một **vectơ ngẫu nhiên**. Các thành phần không nhất thiết đến từ những phép thử tách biệt; chúng có thể là các đại lượng khác nhau được tính từ cùng một kết quả.

Ví dụ, trong một khoảng theo dõi:

- X là tổng số yêu cầu được xử lý.
- Y là số yêu cầu thất bại trong số đó.

Một lần quan sát có thể cho \((X,Y)=(2,1)\), nghĩa là có hai yêu cầu và một yêu cầu thất bại. Tổ hợp \((1,2)\) không hợp lệ vì số thất bại không thể vượt tổng số yêu cầu.

Phân phối chung mô tả xác suất các bộ giá trị như vậy. Về tổng quát, với một miền B thích hợp trong \(\mathbb R^n\), nó cho:

\[
P(\mathbf X\in B).
\]

Không cần giả định các thành phần độc lập để định nghĩa phân phối chung.

## 2. Hàm khối xác suất chung của hai biến rời rạc

Nếu X và Y là các biến rời rạc, **hàm khối xác suất chung** là:

\[
\boxed{p_{X,Y}(x,y)=P(X=x,\ Y=y).}
\]

Dấu phẩy giữa hai điều kiện nghĩa là đồng thời:

\[
P(X=x,\ Y=y)
=P(\{X=x\}\cap\{Y=y\}).
\]

Trong một mô hình hữu hạn, có thể tính bằng cách gom tất cả kết quả sơ cấp tạo cùng bộ giá trị:

\[
p_{X,Y}(x,y)=
\sum_{\omega:\,X(\omega)=x,\,Y(\omega)=y}
P(\{\omega\}).
\]

Nếu X có tập giá trị \(S_X\) và Y có tập giá trị \(S_Y\), có thể trình bày PMF chung bằng bảng trên \(S_X\times S_Y\). Không phải mọi ô đều phải có xác suất dương. Những tổ hợp không thể xảy ra nhận khối bằng 0.

### 2.1. Điều kiện của một PMF chung

Tương tự PMF một biến:

\[
\boxed{p_{X,Y}(x,y)\ge0,}
\]

và:

\[
\boxed{\sum_{x\in S_X}\sum_{y\in S_Y}p_{X,Y}(x,y)=1.}
\]

Các biến cố \(\{X=x,Y=y\}\) của những cặp khác nhau đôi một rời nhau, nên được cộng theo tiên đề xác suất. Không có giả định độc lập trong phép cộng này.

Một bảng có tổng mỗi hàng hợp lý vẫn có thể sai nếu tổng toàn bảng không bằng 1 hoặc có ô âm. Ngược lại, mọi bảng không âm, tổng bằng 1 đều có thể xác định một mô hình xác suất trên các cặp được liệt kê.

## 3. Ví dụ xuyên suốt: số yêu cầu và số thất bại

Xét mô hình trong đó một khoảng theo dõi có nhiều nhất hai yêu cầu:

\[
X\in\{0,1,2\},\qquad Y\in\{0,1,2\},\qquad Y\le X.
\]

Giả sử PMF chung được cho bởi:

| \(p_{X,Y}(x,y)\) | \(y=0\) | \(y=1\) | \(y=2\) | Tổng hàng |
|---|---:|---:|---:|---:|
| \(x=0\) | 0.20 | 0 | 0 | 0.20 |
| \(x=1\) | 0.25 | 0.15 | 0 | 0.40 |
| \(x=2\) | 0.20 | 0.15 | 0.05 | 0.40 |
| Tổng cột | 0.65 | 0.30 | 0.05 | 1 |

Đây là một mô hình giả định để minh họa, không phải một quy luật chung về hệ thống mạng.

Cách đọc ô ở hàng 2, cột 1 là:

\[
P(X=2,Y=1)=0.15.
\]

Ba ô có \(y>x\) bằng 0, phản ánh ràng buộc cấu trúc của bài toán. Tổng các ô khác 0 là:

\[
0.20+0.25+0.15+0.20+0.15+0.05=1.
\]

Các giá trị 0.20 ở hai ô khác nhau là xác suất của hai biến cố khác nhau; không được gộp chỉ vì chúng có cùng giá trị số.

## 4. Tính xác suất một điều kiện về nhiều biến

Với một tập cặp B, ta có:

\[
\boxed{
P((X,Y)\in B)
=\sum_{(x,y)\in B}p_{X,Y}(x,y),
}
\]

trong đó chỉ cần cộng trên các cặp mang khối xác suất. Quy trình là diễn giải điều kiện thành những ô phù hợp rồi cộng các ô đó.

### 4.1. Điều kiện đồng thời theo ngưỡng

Xác suất có ít nhất một yêu cầu và ít nhất một thất bại:

\[
\begin{aligned}
P(X\ge1,Y\ge1)
&=p_{X,Y}(1,1)+p_{X,Y}(2,1)+p_{X,Y}(2,2)\\
&=0.15+0.15+0.05=0.35.
\end{aligned}
\]

Trong mô hình này, \(Y\ge1\) đã kéo theo \(X\ge1\), nên cũng có thể viết xác suất trên là \(P(Y\ge1)\).

### 4.2. Điều kiện giữa các giá trị

Biến cố \(X=Y\) nằm trên đường chéo của bảng:

\[
P(X=Y)=0.20+0.15+0.05=0.40.
\]

Ở đây \(X=Y=0\) cũng được tính. Điều kiện “mọi yêu cầu đều thất bại” nếu muốn loại trường hợp không có yêu cầu cần viết rõ thêm \(X>0\):

\[
P(X=Y,\ X>0)=0.15+0.05=0.20.
\]

Xác suất có ít nhất một yêu cầu thành công là:

\[
P(X>Y)=0.25+0.20+0.15=0.60.
\]

Điều kiện bằng lời cần được dịch chính xác trước khi cộng, đặc biệt ở những trường hợp biên như số yêu cầu bằng 0.

## 5. Phân phối biên: cộng bỏ các thành phần không quan tâm

PMF riêng của X được gọi là một **phân phối biên** của phân phối chung:

\[
\boxed{p_X(x)=\sum_{y\in S_Y}p_{X,Y}(x,y).}
\]

Tương tự:

\[
\boxed{p_Y(y)=\sum_{x\in S_X}p_{X,Y}(x,y).}
\]

Trong bảng, đó chính là tổng hàng và tổng cột.

Với ví dụ:

\[
p_X(0)=0.20,\qquad p_X(1)=0.40,\qquad p_X(2)=0.40,
\]

\[
p_Y(0)=0.65,\qquad p_Y(1)=0.30,\qquad p_Y(2)=0.05.
\]

### 5.1. Vì sao phải cộng?

Khi cố định \(X=x\), Y vẫn có thể nhận mọi giá trị của nó. Các biến cố:

\[
\{X=x,Y=y\}
\]

theo những y khác nhau đôi một rời nhau và hợp thành \(\{X=x\}\). Vì vậy, xác suất của \(X=x\) là tổng xác suất của những trường hợp đó.

“Lấy biên” nghĩa là bỏ thông tin về một thành phần bằng cách cộng qua tất cả khả năng của thành phần ấy. Nó không phải chọn một cột đại diện hoặc lấy trung bình các ô trong hàng.

## 6. Các phân phối biên không xác định duy nhất phân phối chung

Cho hai biến nhị phân X, Y, mỗi biến nhận 0 và 1 với xác suất \(1/2\). Cùng hai PMF biên đó có thể đi với ba PMF chung rất khác nhau:

| Mô hình | \(p(0,0)\) | \(p(0,1)\) | \(p(1,0)\) | \(p(1,1)\) | \(P(X=Y)\) |
|---|---:|---:|---:|---:|---:|
| Luôn bằng nhau | 0.5 | 0 | 0 | 0.5 | 1 |
| Độc lập | 0.25 | 0.25 | 0.25 | 0.25 | 0.5 |
| Luôn khác nhau | 0 | 0.5 | 0.5 | 0 | 0 |

Trong cả ba mô hình, tổng hàng và tổng cột đều bằng \(1/2\). Nhưng xác suất X bằng Y lần lượt là 1, \(1/2\) và 0.

Do đó:

\[
\text{Phân phối chung}\Longrightarrow\text{các phân phối biên},
\]

nhưng chiều ngược lại không đúng nếu thiếu thông tin về quan hệ phụ thuộc.

Một chương trình sinh X và Y độc lập từ hai PMF biên sẽ tạo ra mô hình ở hàng giữa. Nó không tự tái hiện được mô hình mà X và Y luôn bằng nhau hoặc luôn khác nhau.

## 7. Phân phối có điều kiện từ bảng chung

Nếu \(p_X(x)>0\), PMF của Y khi biết \(X=x\) là:

\[
\boxed{
p_{Y\mid X}(y\mid x)
=\frac{p_{X,Y}(x,y)}{p_X(x)}.
}
\]

Ta lấy một hàng của bảng rồi chia các ô cho tổng hàng. Kết quả là một PMF theo y vì:

\[
\sum_y p_{Y\mid X}(y\mid x)
=\frac{\sum_y p_{X,Y}(x,y)}{p_X(x)}=1.
\]

Tương tự, nếu \(p_Y(y)>0\):

\[
p_{X\mid Y}(x\mid y)
=\frac{p_{X,Y}(x,y)}{p_Y(y)}.
\]

### 7.1. Hai hướng điều kiện khác nhau

Trong ví dụ:

\[
P(Y=1\mid X=2)=\frac{0.15}{0.40}=0.375,
\]

nhưng:

\[
P(X=2\mid Y=1)=\frac{0.15}{0.30}=0.5.
\]

Hai biểu thức có cùng tử số nhưng khác phạm vi điều kiện, nên không có lý do bằng nhau.

Phân phối của Y khi biết \(X=2\) là:

| y | 0 | 1 | 2 |
|---|---:|---:|---:|
| \(p_{Y\mid X}(y\mid2)\) | 0.5 | 0.375 | 0.125 |

Đây là phân bố số thất bại trong những khoảng có đúng hai yêu cầu, khác PMF biên của Y trên mọi khoảng theo dõi.

### 7.2. Quan hệ nhân và công thức toàn phần

Khi xác suất điều kiện xác định:

\[
p_{X,Y}(x,y)=p_X(x)p_{Y\mid X}(y\mid x).
\]

Cộng theo x:

\[
p_Y(y)=
\sum_{x:p_X(x)>0}p_X(x)p_{Y\mid X}(y\mid x).
\]

Những x có \(p_X(x)=0\) không đóng góp khối xác suất. Không cần và không được chia cho 0 để tạo các PMF có điều kiện ở những hàng đó theo công thức tỉ số.

## 8. Độc lập qua phân phối chung

Hai biến rời rạc X, Y độc lập khi và chỉ khi với **mọi** cặp giá trị:

\[
\boxed{p_{X,Y}(x,y)=p_X(x)p_Y(y).}
\]

Nếu độc lập, mỗi ô của bảng chung là tích tổng hàng với tổng cột tương ứng. Với những hàng có khối dương:

\[
p_{Y\mid X}(y\mid x)=p_Y(y).
\]

Biết X không làm thay đổi phân bố Y.

Trong ví dụ số yêu cầu và số thất bại:

\[
p_{X,Y}(0,1)=0,
\]

nhưng:

\[
p_X(0)p_Y(1)=0.20\cdot0.30=0.06.
\]

Vì một cặp đã vi phạm đẳng thức, X và Y không độc lập. Mô hình tích của hai PMF biên sẽ gán xác suất dương cho việc có 0 yêu cầu nhưng 1 thất bại, trái với ràng buộc bài toán.

Để bác bỏ độc lập, một phản ví dụ về cặp giá trị là đủ. Để chứng minh độc lập bằng PMF, phải kiểm tra hoặc chứng minh đẳng thức cho mọi cặp, không chỉ một vài ô thuận tiện.

## 9. Phân phối của một đại lượng tính từ nhiều biến

Nếu:

\[
Z=g(X,Y),
\]

thì:

\[
\boxed{
p_Z(z)=\sum_{(x,y):g(x,y)=z}p_{X,Y}(x,y).
}
\]

Mỗi giá trị z có thể được tạo ra bởi nhiều cặp khác nhau; cần cộng toàn bộ các cặp đó.

### 9.1. Số yêu cầu thành công

Trong ví dụ, đặt:

\[
Z=X-Y.
\]

Z là số yêu cầu thành công. Khi đó:

\[
p_Z(0)=p(0,0)+p(1,1)+p(2,2)=0.40,
\]

\[
p_Z(1)=p(1,0)+p(2,1)=0.40,
\]

\[
p_Z(2)=p(2,0)=0.20.
\]

Ba khối cộng thành 1. Chỉ biết PMF riêng của X và Y chưa đủ tính PMF của hiệu X−Y, vì cần biết chúng kết hợp như thế nào trong từng cặp.

### 9.2. Tổng của hai biến và điều kiện dùng tích chập

Với \(Z=X+Y\), công thức tổng quát là:

\[
p_Z(z)=\sum_x p_{X,Y}(x,z-x).
\]

Nếu có thêm giả định X và Y độc lập, mới được thay bằng:

\[
p_Z(z)=\sum_x p_X(x)p_Y(z-x).
\]

Đó là công thức tích chập trong trường hợp rời rạc. Bỏ qua điều kiện độc lập ở bước thay thế có thể tạo ra một phân bố tổng sai dù từng PMF biên đều đúng.

## 10. Mở rộng sang nhiều biến

Với n biến rời rạc:

\[
\boxed{
p_{X_1,\ldots,X_n}(x_1,\ldots,x_n)
=P(X_1=x_1,\ldots,X_n=x_n).
}
\]

Các khối không âm và tổng trên mọi bộ giá trị bằng 1.

### 10.1. Lấy phân phối biên của một nhóm thành phần

Ví dụ, với ba biến X, Y, Z:

\[
p_{X,Y}(x,y)=\sum_z p_{X,Y,Z}(x,y,z),
\]

\[
p_X(x)=\sum_y\sum_z p_{X,Y,Z}(x,y,z).
\]

Giữ lại thành phần nào thì không cộng qua thành phần đó; muốn bỏ thành phần nào thì cộng qua toàn bộ khả năng của nó.

### 10.2. Phân tích theo chuỗi điều kiện

Khi các tiền tố trong phần điều kiện có xác suất dương:

\[
\begin{aligned}
&p_{X_1,\ldots,X_n}(x_1,\ldots,x_n)\\
&\quad=p_{X_1}(x_1)
\prod_{k=2}^{n}
P(X_k=x_k\mid X_1=x_1,\ldots,X_{k-1}=x_{k-1}).
\end{aligned}
\]

Đây là quy tắc chuỗi, không đòi hỏi độc lập. Nếu một tiền tố có xác suất 0, xác suất của toàn bộ bộ giá trị chứa tiền tố đó bằng 0 và không cần tiếp tục chia để tạo điều kiện sau.

### 10.3. Độc lập đồng thời

Các biến rời rạc độc lập đồng thời khi PMF chung phân tích được thành:

\[
\boxed{
p_{X_1,\ldots,X_n}(x_1,\ldots,x_n)
=\prod_{i=1}^{n}p_{X_i}(x_i)
}
\]

cho mọi bộ giá trị. Đây là cách biểu diễn tương đương với định nghĩa độc lập đồng thời qua mọi nhóm biến cố \(\{X_i\in B_i\}\).

Độc lập từng đôi chỉ xác định các phân phối chung hai thành phần theo tích. Nó chưa đủ bảo đảm PMF chung của toàn bộ n biến có dạng tích khi \(n\ge3\). Các phụ thuộc chỉ hiện ra khi biết nhiều thành phần cùng lúc vẫn có thể tồn tại.

### 10.4. Số ô tăng nhanh theo số chiều

Nếu mỗi biến có d giá trị thì một bảng chung đầy đủ có \(d^n\) ô. Ngay cả khi các PMF riêng rất nhỏ, việc lưu toàn bộ bảng nhiều chiều có thể tốn nhiều bộ nhớ.

Các ràng buộc cấu trúc có thể làm nhiều ô bằng 0. Những giả định phân tích thành các thừa số có điều kiện có thể giúp biểu diễn gọn hơn. Tuy nhiên, sự thuận tiện về lưu trữ không phải bằng chứng rằng có thể tự ý giả sử độc lập.

## 11. Hàm phân phối chung: cách mô tả tổng quát hơn

Đối với hai biến bất kỳ, hàm phân phối chung là:

\[
\boxed{F_{X,Y}(a,b)=P(X\le a,Y\le b).}
\]

Với n biến:

\[
F_{X_1,\ldots,X_n}(a_1,\ldots,a_n)
=P(X_1\le a_1,\ldots,X_n\le a_n).
\]

Khác với PMF, cách mô tả này áp dụng cả cho biến rời rạc, biến liên tục và những mô hình hỗn hợp.

Trong trường hợp rời rạc:

\[
F_{X,Y}(a,b)=\sum_{x\le a}\sum_{y\le b}p_{X,Y}(x,y).
\]

Với bảng yêu cầu:

\[
F_{X,Y}(1,0)=0.20+0.25=0.45.
\]

Đó là tổng các ô nằm đồng thời trong hai điều kiện ngưỡng.

### 11.1. Xác suất một hình chữ nhật

Dùng bao hàm–loại trừ:

\[
\begin{aligned}
&P(a<X\le b,\ c<Y\le d)\\
&\quad=F_{X,Y}(b,d)-F_{X,Y}(a,d)
-F_{X,Y}(b,c)+F_{X,Y}(a,c).
\end{aligned}
\]

Các dấu mở và đóng ở biên được chọn đúng theo định nghĩa CDF. Nếu muốn bao gồm biên dưới, cần xử lý các giới hạn bên trái tương ứng; trong mô hình rời rạc, khối ở biên không được bỏ qua.

Nếu X và Y chỉ nhận giá trị nguyên, có thể lấy lại một ô bằng:

\[
\begin{aligned}
p_{X,Y}(i,j)
={}&F_{X,Y}(i,j)-F_{X,Y}(i-1,j)\\
&-F_{X,Y}(i,j-1)+F_{X,Y}(i-1,j-1).
\end{aligned}
\]

Công thức này không được dùng nguyên dạng trừ 1 cho những tập giá trị thực tùy ý.

### 11.2. Lấy biên từ CDF chung

\[
F_X(a)=\lim_{b\to\infty}F_{X,Y}(a,b),
\qquad
F_Y(b)=\lim_{a\to\infty}F_{X,Y}(a,b).
\]

Khi bỏ giới hạn trên của một thành phần, ta thu lại phân phối tích lũy của thành phần còn lại. Đây là phiên bản tổng quát của việc cộng toàn bộ cột hoặc hàng trong bảng rời rạc.

## 12. Khi phân phối chung có mật độ

Nếu cặp \((X,Y)\) có mật độ chung \(f_{X,Y}(x,y)\), thì:

\[
f_{X,Y}(x,y)\ge0,
\qquad
\int_{\mathbb R}\int_{\mathbb R}f_{X,Y}(x,y)\,dy\,dx=1.
\]

Xác suất một miền B được tính bằng tích phân trên miền đó:

\[
P((X,Y)\in B)=\iint_B f_{X,Y}(x,y)\,dx\,dy.
\]

Đây là phép thay tổng khối bằng tích phân mật độ. Giá trị mật độ tại một điểm không phải xác suất của điểm đó.

Ví dụ, X và Y độc lập, đều trên \([0,1]\), có mật độ chung bằng 1 trên hình vuông đơn vị. Xác suất \(X+Y\le1\) bằng diện tích tam giác tương ứng, tức \(1/2\).

Tuy nhiên, việc mỗi thành phần có phân phối liên tục không tự bảo đảm cả vectơ có một mật độ thông thường theo diện tích. Nếu X đều trên \([0,1]\) và \(Y=X\), cả hai phân phối biên đều liên tục, nhưng toàn bộ xác suất chung nằm trên đường chéo \(y=x\), một tập có diện tích bằng 0. Phân phối này không có mật độ hai chiều theo diện tích, dù CDF chung vẫn được định nghĩa đầy đủ.

Do đó, nên chọn cách biểu diễn theo loại mô hình thực sự đang có: PMF cho rời rạc, mật độ khi có mật độ, và CDF như một công cụ tổng quát.

## 13. Phân phối chung thực nghiệm cần giữ đúng các cặp quan sát

Giả sử thu được dữ liệu:

\[
(x_1,y_1),(x_2,y_2),\ldots,(x_N,y_N).
\]

Tần suất chung của một cặp rời rạc là:

\[
\widehat p_{X,Y}(x,y)
=\frac{\#\{i:x_i=x,\ y_i=y\}}{N}.
\]

Mỗi cặp phải thuộc cùng một lần quan sát. Nếu x là số yêu cầu của khoảng thứ i thì y phải là số thất bại của chính khoảng đó.

Đảo thứ tự hoặc trộn ngẫu nhiên cột y có thể giữ nguyên tần suất riêng của Y, nhưng làm thay đổi quan hệ giữa X và Y. Vì vậy, hai biểu đồ riêng lẻ không thay thế được bảng chung hoặc dữ liệu đã ghép cặp.

Một ô chưa được quan sát có tần suất thực nghiệm bằng 0, chưa chứng minh xác suất thật bằng 0. Ngược lại, ô bất khả do ràng buộc mô hình, như số thất bại vượt số yêu cầu, có xác suất 0 từ cấu trúc bài toán, không cần đợi dữ liệu để suy ra.

## 14. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Nhân hai PMF biên khi chưa có độc lập | Tạo một phân phối chung khác mô hình cần xét | Dùng bảng chung hoặc giả định có căn cứ |
| Lấy trung bình hàng để tính biên | Mất khối xác suất | Cộng qua toàn bộ thành phần bị bỏ |
| Đọc một ô như xác suất có điều kiện | Thiếu bước chia cho xác suất điều kiện | Chuẩn hóa đúng hàng hoặc cột |
| Đổi hướng điều kiện mà giữ nguyên giá trị | Trộn hai mẫu số khác nhau | Dùng tử số chung rồi chia theo đúng biên |
| Quên các ô bằng 0 do ràng buộc | Cho phép tổ hợp không thể xảy ra | Xác định tập giá trị hợp lệ trước |
| Coi cùng phân phối biên là cùng phân phối chung | Bỏ mất thông tin phụ thuộc | Kiểm tra xác suất các tổ hợp |
| Giả sử mọi cặp biến liên tục đều có mật độ hai chiều | Bỏ sót phân phối nằm trên đường hoặc cấu trúc đặc biệt | Dùng CDF khi cần mô tả tổng quát |
| Ghép các cột từ những lần quan sát khác nhau | Làm sai quan hệ giữa các đại lượng | Giữ chỉ số quan sát hoặc khóa ghép cặp |

## 15. Bài tập tự kiểm tra

### Bài 1: Tính biên và kiểm tra độc lập

Cho hai biến nhị phân với:

\[
p(0,0)=0.1,\quad p(0,1)=0.2,
\quad p(1,0)=0.3,\quad p(1,1)=0.4.
\]

Tính hai PMF biên và xác định X, Y có độc lập không.

**Lời giải:**

\[
p_X(0)=0.3,\quad p_X(1)=0.7,
\]

\[
p_Y(0)=0.4,\quad p_Y(1)=0.6.
\]

Không độc lập vì \(p(0,0)=0.1\ne0.3\cdot0.4=0.12\).

### Bài 2: Phân phối của tổng

Với bảng ở Bài 1, tìm PMF của \(Z=X+Y\).

**Lời giải:**

\[
p_Z(0)=0.1,\qquad
p_Z(1)=0.2+0.3=0.5,\qquad
p_Z(2)=0.4.
\]

Không dùng tích chập của hai PMF biên, vì X và Y không độc lập.

### Bài 3: Điều kiện theo một biến cố nhiều ô

Trong bảng yêu cầu và thất bại, tính \(P(X=2\mid Y\ge1)\).

**Lời giải:**

\[
P(Y\ge1)=0.30+0.05=0.35,
\]

\[
P(X=2,Y\ge1)=0.15+0.05=0.20.
\]

Do đó:

\[
P(X=2\mid Y\ge1)=\frac{0.20}{0.35}=\frac47.
\]

### Bài 4: Mức độ chưa xác định từ các biên

X và Y đều nhận 0, 1 với xác suất \(1/2\). Đặt \(q=P(X=1,Y=1)\). Viết các ô còn lại và khoảng giá trị hợp lệ của q.

**Lời giải:**

\[
p(1,0)=\frac12-q,\qquad
p(0,1)=\frac12-q,\qquad p(0,0)=q.
\]

Tính không âm cho \(0\le q\le1/2\). Các biên không xác định q; trường hợp độc lập ứng với \(q=1/4\).

### Bài 5: Nhiều biến độc lập đồng thời

Ba biến nhị phân độc lập đồng thời có xác suất nhận 1 lần lượt là 0.2, 0.3, 0.4. Tính xác suất bộ giá trị là \((1,0,1)\).

**Lời giải:**

\[
P(X_1=1,X_2=0,X_3=1)
=0.2\cdot(1-0.3)\cdot0.4=0.056.
\]

### Bài 6: Đọc CDF chung

Trong bảng yêu cầu, tính \(F_{X,Y}(1,1)\).

**Lời giải:** Cộng những ô có \(x\le1\) và \(y\le1\):

\[
F_{X,Y}(1,1)=0.20+0+0.25+0.15=0.60.
\]

## 16. Các điểm cần ghi nhớ

Phân phối chung mô tả xác suất các tổ hợp giá trị của nhiều biến trong cùng một mô hình. Với biến rời rạc, PMF chung không âm, có tổng bằng 1 và được dùng để tính xác suất bằng cách cộng những ô thỏa điều kiện.

Phân phối biên thu được bằng cách cộng bỏ những thành phần không quan tâm; phân phối có điều kiện thu được bằng cách giữ đúng phạm vi điều kiện rồi chuẩn hóa. Các biên không xác định duy nhất phân phối chung, vì thông tin phụ thuộc nằm ở cách khối xác suất được phân bổ giữa các tổ hợp.

Khi mở rộng sang nhiều biến, quy tắc chuỗi luôn giữ được quan hệ phụ thuộc qua các điều kiện. Chỉ khi có độc lập đồng thời mới được phân tích PMF chung thành tích các PMF riêng. CDF chung mở rộng cách mô tả này cho cả các mô hình không có bảng khối xác suất.