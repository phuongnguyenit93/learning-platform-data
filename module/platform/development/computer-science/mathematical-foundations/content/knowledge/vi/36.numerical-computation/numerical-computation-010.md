# Nội suy và xấp xỉ hàm

## 1. Từ một số điểm dữ liệu đến một hàm

Trong tính toán số, ta thường chỉ biết giá trị của một đại lượng tại một số điểm rời rạc. Ví dụ, cảm biến ghi nhiệt độ mỗi phút, hệ thống lưu độ trễ tại một số mức tải, hoặc một chương trình chỉ có bảng giá trị của hàm được tính trước. Khi cần ước lượng giá trị ở một đầu vào chưa được đo, ta phải xây dựng một hàm từ các dữ liệu đã biết.

Hai cách tiếp cận cơ bản là **nội suy** và **xấp xỉ hàm**:

- **Nội suy** xây dựng hàm đi qua chính xác các điểm dữ liệu đã cho. Giữa các điểm, hàm nội suy cung cấp giá trị ước lượng.
- **Xấp xỉ hàm** tìm một hàm mô tả xu hướng dữ liệu theo một tiêu chí sai số. Hàm xấp xỉ thường không đi qua tất cả các điểm, đặc biệt khi dữ liệu có nhiễu.

Việc chọn phương pháp phụ thuộc vào ý nghĩa dữ liệu. Nếu các giá trị tại nút được xem là chính xác, nội suy có thể phù hợp. Nếu dữ liệu đến từ phép đo có sai số, ép hàm đi qua mọi điểm có thể khiến mô hình chạy theo nhiễu; khi đó xấp xỉ, chẳng hạn bình phương tối thiểu, thường hợp lý hơn.

## 2. Bài toán nội suy

### 2.1. Dữ liệu nút

Giả sử ta biết \(n+1\) cặp dữ liệu:

\[
(x_0,y_0),(x_1,y_1),\ldots,(x_n,y_n),
\]

trong đó các nút \(x_0,x_1,\ldots,x_n\) đôi một khác nhau. Ta muốn tìm một đa thức \(p_n(x)\) bậc không vượt quá \(n\) sao cho

\[
\boxed{p_n(x_i)=y_i,\qquad i=0,1,\ldots,n.}
\]

Đa thức \(p_n\) được gọi là đa thức nội suy đi qua các nút dữ liệu.

### 2.2. Định lý tồn tại và duy nhất

Với \(n+1\) nút phân biệt và các giá trị \(y_i\) tùy ý, luôn tồn tại duy nhất một đa thức bậc không vượt quá \(n\) thỏa mãn các điều kiện nội suy.

Tính duy nhất rất quan trọng: nếu có hai đa thức bậc không vượt quá \(n\) cùng đi qua \(n+1\) nút, hiệu của chúng có ít nhất \(n+1\) nghiệm phân biệt. Một đa thức khác không bậc không vượt quá \(n\) không thể có nhiều hơn \(n\) nghiệm phân biệt. Vì vậy hiệu phải là đa thức không, tức hai đa thức trùng nhau.

Điều kiện các nút phân biệt là thiết yếu. Nếu hai nút có cùng hoành độ nhưng được gán hai giá trị khác nhau, không tồn tại hàm đơn trị nào đi qua cả hai điểm đó.

### 2.3. Nội suy không có nghĩa là biết chính xác hàm gốc

Đa thức nội suy khớp chính xác các giá trị tại các nút, nhưng điều đó không bảo đảm nó trùng với hàm sinh ra dữ liệu ở mọi điểm khác. Độ chính xác giữa các nút phụ thuộc vào độ trơn của hàm gốc, cách chọn nút, bậc đa thức và sai số dữ liệu.

Đây là khác biệt giữa điều kiện khớp dữ liệu và khả năng mô tả đúng hành vi của hàm.

## 3. Công thức nội suy Lagrange

### 3.1. Các đa thức cơ sở Lagrange

Với các nút phân biệt \(x_0,\ldots,x_n\), định nghĩa đa thức cơ sở thứ \(i\):

\[
\boxed{
L_i(x)=\prod_{\substack{j=0\\j\ne i}}^n
\frac{x-x_j}{x_i-x_j}.
}
\]

Các đa thức cơ sở có tính chất:

\[
L_i(x_j)=
\begin{cases}
1,&i=j,\\
0,&i\ne j.
\end{cases}
\]

Tại nút \(x_i\), mọi thừa số đều bằng 1 nên \(L_i(x_i)=1\). Tại một nút khác \(x_j\), tử số có thừa số \(x_j-x_j=0\), nên \(L_i(x_j)=0\).

### 3.2. Công thức Lagrange

Đa thức nội suy Lagrange là:

\[
\boxed{
p_n(x)=\sum_{i=0}^{n}y_iL_i(x).
}
\]

Tại \(x=x_k\), chỉ có \(L_k(x_k)=1\), còn các đa thức cơ sở khác bằng 0. Do đó \(p_n(x_k)=y_k\), đúng với mọi nút.

Công thức này thể hiện rõ cách xây dựng đa thức từ dữ liệu. Tuy nhiên, nếu thêm một nút mới, việc viết lại toàn bộ các đa thức cơ sở có thể tốn công.

### 3.3. Ví dụ tính đa thức Lagrange

Cho ba điểm:

\[
(0,1),\qquad(1,3),\qquad(2,2).
\]

Ta có ba đa thức cơ sở:

\[
L_0(x)=\frac{(x-1)(x-2)}{(0-1)(0-2)}
=\frac{(x-1)(x-2)}2,
\]

\[
L_1(x)=\frac{x(x-2)}{(1-0)(1-2)}
=-x(x-2),
\]

\[
L_2(x)=\frac{x(x-1)}{(2-0)(2-1)}
=\frac{x(x-1)}2.
\]

Thay các giá trị \(y_0=1,y_1=3,y_2=2\):

\[
\begin{aligned}
p_2(x)
&=L_0(x)+3L_1(x)+2L_2(x)\\
&=\frac{(x-1)(x-2)}2-3x(x-2)+x(x-1)\\
&=\boxed{-\frac32x^2+\frac72x+1}.
\end{aligned}
\]

Kiểm tra:

\[
p_2(0)=1,\qquad p_2(1)=3,\qquad p_2(2)=2.
\]

Nếu cần ước lượng tại \(x=1,5\):

\[
p_2(1,5)
=-\frac32(1,5)^2+\frac72(1,5)+1
=2,875.
\]

Giá trị này là kết quả của mô hình nội suy, không phải một phép đo trực tiếp.

### 3.4. Ưu và nhược điểm

Ưu điểm của công thức Lagrange:

- Biểu thức trực tiếp, dễ hiểu và dễ chứng minh.
- Không cần giải một hệ phương trình để tìm các hệ số đa thức.
- Phù hợp khi cần trình bày công thức nội suy từ một tập nút cố định.

Hạn chế:

- Nếu thêm hoặc thay một nút, các đa thức cơ sở phải được cập nhật.
- Khai triển đa thức thành các hệ số đơn thức có thể gây sai số làm tròn.
- Với nhiều nút hoặc các nút phân bố không phù hợp, đa thức bậc cao có thể dao động mạnh.

Trong chương trình số, dạng barycentric của Lagrange thường được ưu tiên để đánh giá đa thức ổn định và hiệu quả hơn so với việc khai triển rồi tính từng hệ số.

## 4. Công thức nội suy Newton

### 4.1. Dạng Newton

Đa thức nội suy cũng có thể được viết dưới dạng:

\[
\boxed{
\begin{aligned}
p_n(x)=\;&f[x_0]
+f[x_0,x_1](x-x_0)\\
&+f[x_0,x_1,x_2](x-x_0)(x-x_1)\\
&+\cdots\\
&+f[x_0,\ldots,x_n]\prod_{j=0}^{n-1}(x-x_j).
\end{aligned}
}
\]

Các đại lượng \(f[x_0,\ldots,x_k]\) được gọi là **sai phân chia** (*divided differences*). Ở đây \(f[x_i]=y_i\).

### 4.2. Định nghĩa sai phân chia

Sai phân chia được tính đệ quy:

\[
f[x_i,x_{i+1}]
=\frac{f[x_{i+1}]-f[x_i]}{x_{i+1}-x_i},
\]

và tổng quát:

\[
\boxed{
f[x_i,\ldots,x_{i+k}]
=\frac{
f[x_{i+1},\ldots,x_{i+k}]
-f[x_i,\ldots,x_{i+k-1}]
}{x_{i+k}-x_i}.
}
\]

Các nút phải phân biệt để mẫu số khác 0.

### 4.3. Ví dụ bảng sai phân chia

Với dữ liệu:

\[
(0,1),\qquad(1,3),\qquad(2,2),
\]

ta có:

\[
f[x_0]=1,\quad f[x_1]=3,\quad f[x_2]=2.
\]

Sai phân chia cấp một:

\[
f[x_0,x_1]=\frac{3-1}{1-0}=2,
\]

\[
f[x_1,x_2]=\frac{2-3}{2-1}=-1.
\]

Sai phân chia cấp hai:

\[
f[x_0,x_1,x_2]
=\frac{-1-2}{2-0}=-\frac32.
\]

Bảng tính có dạng:

| Nút \(x_i\) | \(f[x_i]\) | Sai phân cấp 1 | Sai phân cấp 2 |
|---:|---:|---:|---:|
| 0 | 1 | 2 | \(-3/2\) |
| 1 | 3 | -1 | |
| 2 | 2 | | |

Đa thức Newton:

\[
\begin{aligned}
p_2(x)
&=1+2(x-0)-\frac32(x-0)(x-1)\\
&=\boxed{-\frac32x^2+\frac72x+1}.
\end{aligned}
\]

Đây chính là đa thức Lagrange tìm được ở phần trước. Hai công thức chỉ là hai cách biểu diễn cùng một đa thức nội suy duy nhất.

### 4.4. Ưu điểm của dạng Newton

Dạng Newton thuận tiện khi thêm nút mới. Nếu đã có \(p_n(x)\) cho \(n+1\) nút và thêm nút \(x_{n+1}\), ta chỉ cần thêm một số hạng:

\[
p_{n+1}(x)=p_n(x)
+f[x_0,\ldots,x_{n+1}]
\prod_{j=0}^{n}(x-x_j).
\]

Các hệ số cũ được giữ nguyên. Điều này hữu ích khi dữ liệu được bổ sung tuần tự.

Khi các nút cách đều, sai phân chia có thể được liên hệ với sai phân hữu hạn. Khi các nút không cách đều, công thức sai phân chia vẫn dùng được trực tiếp.

### 4.5. Đánh giá đa thức Newton theo dạng lồng

Không nhất thiết phải khai triển đa thức Newton thành tổng các lũy thừa. Có thể tính theo dạng lồng:

\[
\begin{aligned}
p_n(x)=f[x_0]+(x-x_0)\big(&f[x_0,x_1]\\
+(x-x_1)(&f[x_0,x_1,x_2]+\cdots)\big).
\end{aligned}
\]

Dạng lồng giảm số phép tính và tránh tạo các hệ số đơn thức lớn. Khi cài đặt, có thể tính từ hệ số sai phân chia theo thứ tự ngược, tương tự cách Horner đánh giá đa thức.

## 5. Sai số nội suy đa thức

### 5.1. Công thức phần dư

Nội suy khớp chính xác tại các nút nhưng thường có sai số giữa các nút. Nếu \(f\) có đạo hàm liên tục đến cấp \(n+1\) trên một khoảng chứa các nút và điểm cần ước lượng \(x\), phần dư nội suy có dạng:

\[
\boxed{
f(x)-p_n(x)
=\frac{f^{(n+1)}(\xi)}{(n+1)!}
\prod_{i=0}^{n}(x-x_i),
}
\]

với một điểm \(\xi\) nằm trong khoảng chứa các nút và \(x\).

Nếu

\[
|f^{(n+1)}(t)|\le M
\]

trên khoảng đang xét, ta có cận:

\[
\boxed{
|f(x)-p_n(x)|
\le\frac{M}{(n+1)!}
\left|\prod_{i=0}^{n}(x-x_i)\right|.
}
\]

Công thức cho thấy sai số phụ thuộc vào hai yếu tố:

1. Độ biến thiên của hàm, thể hiện qua đạo hàm bậc \(n+1\).
2. Vị trí các nút so với điểm cần nội suy, thể hiện qua tích \(\prod_i(x-x_i)\).

Tăng số nút không tự động làm sai số giảm tại mọi điểm. Cách bố trí nút và hành vi của hàm cũng rất quan trọng.

### 5.2. Sai số bằng 0 tại các nút

Nếu \(x=x_i\) là một nút nội suy, tích \(\prod_j(x-x_j)\) bằng 0. Do đó:

\[
f(x_i)-p_n(x_i)=0.
\]

Điều này phản ánh điều kiện nội suy chính xác tại dữ liệu đã cho.

### 5.3. Ví dụ cận sai số

Xét nội suy tuyến tính \(n=1\) cho \(f(x)=e^x\) trên \([0,1]\), dùng hai nút \(x_0=0,x_1=1\). Ta có:

\[
f''(x)=e^x\le e\quad\text{trên }[0,1].
\]

Với \(x\in[0,1]\), sai số thỏa:

\[
|f(x)-p_1(x)|
\le\frac e2|x(x-1)|.
\]

Vì \(|x(x-1)|\le1/4\) trên đoạn này:

\[
|f(x)-p_1(x)|\le\frac e8.
\]

Đây là cận bảo đảm, thường lớn hơn sai số thực tế. Nó cho biết sai số không vượt quá một mức nhất định dưới các giả định đã nêu.

## 6. Chọn nút nội suy

### 6.1. Nút cách đều

Một lựa chọn đơn giản trên \([a,b]\) là các nút cách đều:

\[
x_i=a+i\frac{b-a}{n},\qquad i=0,\ldots,n.
\]

Ưu điểm là dễ tạo bảng dữ liệu, thuận tiện cho sai phân hữu hạn và các phép tính lặp.

Tuy nhiên, nội suy đa thức bậc cao với các nút cách đều có thể dao động mạnh ở gần hai đầu khoảng. Hiện tượng này thường được minh họa bằng hàm Runge:

\[
f(x)=\frac{1}{1+25x^2},\qquad x\in[-1,1].
\]

Khi tăng bậc đa thức nội suy với các nút cách đều, sai số ở gần biên có thể tăng thay vì giảm.

### 6.2. Nút Chebyshev

Một lựa chọn phổ biến để giảm dao động là các nút Chebyshev. Trên đoạn \([-1,1]\), có thể chọn các nghiệm của đa thức Chebyshev:

\[
\boxed{
x_k=\cos\left(\frac{(2k+1)\pi}{2(n+1)}\right),
\quad k=0,\ldots,n.
}
\]

Các nút tập trung dày hơn gần hai đầu đoạn, nơi đa thức nội suy thường dễ dao động. Trên đoạn \([a,b]\), ánh xạ các nút từ \([-1,1]\) bằng:

\[
t_k=\frac{a+b}{2}+\frac{b-a}{2}x_k.
\]

Nút Chebyshev không làm mọi bài toán nội suy trở nên chính xác tuyệt đối, nhưng thường cải thiện hành vi của nội suy đa thức so với nút cách đều khi bậc tăng.

### 6.3. Khi nào không nên dùng một đa thức bậc cao?

Nếu dữ liệu có nhiều nút, hàm thay đổi cục bộ hoặc có độ cong khác nhau trên từng vùng, một đa thức bậc cao duy nhất có thể không phải lựa chọn tốt. Ta có thể dùng nội suy từng đoạn bằng đa thức bậc thấp, đặc biệt là spline.

## 7. Nội suy từng đoạn và spline

### 7.1. Nội suy tuyến tính từng đoạn

Với hai nút liên tiếp \((x_i,y_i)\) và \((x_{i+1},y_{i+1})\), nội suy tuyến tính dùng đoạn thẳng:

\[
\boxed{
p_i(x)=y_i+
\frac{y_{i+1}-y_i}{x_{i+1}-x_i}(x-x_i).
}
\]

Ghép các đoạn thẳng trên từng khoảng \([x_i,x_{i+1}]\) tạo thành một hàm liên tục đi qua tất cả các nút.

Ưu điểm:

- Dễ tính và dễ triển khai.
- Không có dao động bậc cao giữa các nút.
- Thêm một điểm dữ liệu chỉ ảnh hưởng đến một số đoạn lân cận.

Hạn chế là đạo hàm thường bị gián đoạn tại các nút, nên đồ thị có thể có góc gãy.

### 7.2. Sai số nội suy tuyến tính

Nếu \(f\) có đạo hàm bậc hai liên tục trên một khoảng \([x_i,x_{i+1}]\), độ dài khoảng là \(h=x_{i+1}-x_i\), và

\[
|f''(x)|\le M,
\]

thì sai số nội suy tuyến tính thỏa:

\[
\boxed{
|f(x)-p_i(x)|\le\frac{M h^2}{8},
\quad x\in[x_i,x_{i+1}].
}
\]

Khi giảm một nửa độ dài mỗi khoảng, cận sai số giảm theo bình phương độ dài, nếu cận \(M\) giữ nguyên.

### 7.3. Spline bậc ba

**Spline bậc ba** (*cubic spline*) là hàm được tạo từ các đa thức bậc không vượt quá 3 trên từng khoảng giữa hai nút. Spline được ghép sao cho hàm và các đạo hàm bậc nhất, bậc hai liên tục tại các nút bên trong:

\[
S_i(x_i)=S_{i-1}(x_i),
\]

\[
S_i'(x_i)=S_{i-1}'(x_i),
\]

\[
S_i''(x_i)=S_{i-1}''(x_i).
\]

Nhờ đó, đường cong thường mượt hơn nội suy tuyến tính và tránh một số dao động của đa thức bậc cao toàn cục.

### 7.4. Điều kiện biên của spline

Các điều kiện liên tục tại nút trong chưa đủ để xác định duy nhất spline. Cần thêm điều kiện biên. Với **spline tự nhiên** (*natural cubic spline*), ta đặt:

\[
S''(x_0)=0,\qquad S''(x_n)=0.
\]

Một lựa chọn khác là spline kẹp (*clamped spline*), trong đó chỉ định đạo hàm tại hai đầu:

\[
S'(x_0)=m_0,\qquad S'(x_n)=m_n.
\]

Điều kiện biên cần được chọn theo bản chất dữ liệu hoặc yêu cầu bài toán. Spline tự nhiên không phải lúc nào cũng phù hợp nhất.

## 8. Xấp xỉ hàm bằng bình phương tối thiểu

### 8.1. Vì sao cần xấp xỉ?

Khi dữ liệu có nhiễu đo, yêu cầu một đa thức đi qua mọi điểm có thể khiến mô hình bám cả những dao động ngẫu nhiên. Thay vào đó, ta chọn một hàm có cấu trúc đơn giản và làm cho tổng sai số tại các điểm dữ liệu nhỏ nhất.

Cho các điểm \((x_i,y_i)\), \(i=1,\ldots,m\), và một mô hình:

\[
\hat f(x)=\sum_{j=0}^{p}c_j\phi_j(x),
\]

trong đó \(\phi_j\) là các hàm cơ sở và \(c_j\) là hệ số cần tìm. Phương pháp bình phương tối thiểu chọn hệ số để tối thiểu hóa:

\[
\boxed{
J(c_0,\ldots,c_p)
=\sum_{i=1}^{m}
\left(y_i-\sum_{j=0}^{p}c_j\phi_j(x_i)\right)^2.
}
\]

Khác với nội suy, không yêu cầu từng sai số bằng 0.

### 8.2. Xấp xỉ tuyến tính

Với mô hình đường thẳng:

\[
\hat f(x)=a+bx,
\]

ta chọn \(a,b\) để tối thiểu hóa:

\[
J(a,b)=\sum_{i=1}^{m}(y_i-a-bx_i)^2.
\]

Nếu các \(x_i\) không đồng nhất, nghiệm bình phương tối thiểu có thể viết:

\[
b=\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sum_i(x_i-\bar x)^2},
\qquad
a=\bar y-b\bar x,
\]

trong đó \(\bar x\) và \(\bar y\) là trung bình mẫu của các tọa độ và giá trị quan sát.

### 8.3. Ví dụ hồi quy đường thẳng

Cho ba điểm dữ liệu:

\[
(0,1),\qquad(1,2),\qquad(2,2).
\]

Ta có:

\[
\bar x=1,\qquad \bar y=\frac53.
\]

Hệ số góc:

\[
\begin{aligned}
b
&=\frac{(-1)(-2/3)+0(1/3)+(1)(1/3)}
{(-1)^2+0^2+1^2}\\
&=\frac{1}{2}.
\end{aligned}
\]

Hệ số tự do:

\[
a=\frac53-\frac12=\frac76.
\]

Vậy đường thẳng xấp xỉ là:

\[
\boxed{\hat f(x)=\frac76+\frac12x.}
\]

Tại các nút, giá trị dự đoán lần lượt là \(7/6,5/3,13/6\), không trùng hoàn toàn với các quan sát \(1,2,2\). Mô hình chấp nhận sai số ở từng điểm để giảm tổng bình phương sai số.

### 8.4. Dạng ma trận

Đặt vectơ hệ số:

\[
\mathbf c=
\begin{bmatrix}c_0\\c_1\\\vdots\\c_p\end{bmatrix},
\qquad
\mathbf y=
\begin{bmatrix}y_1\\y_2\\\vdots\\y_m\end{bmatrix},
\]

và ma trận thiết kế:

\[
\Phi=
\begin{bmatrix}
\phi_0(x_1)&\phi_1(x_1)&\cdots&\phi_p(x_1)\\
\phi_0(x_2)&\phi_1(x_2)&\cdots&\phi_p(x_2)\\
\vdots&\vdots&\ddots&\vdots\\
\phi_0(x_m)&\phi_1(x_m)&\cdots&\phi_p(x_m)
\end{bmatrix}.
\]

Khi đó:

\[
\hat{\mathbf y}=\Phi\mathbf c,\qquad
J(\mathbf c)=\|\mathbf y-\Phi\mathbf c\|_2^2.
\]

Nếu các cột của \(\Phi\) độc lập tuyến tính, nghiệm bình phương tối thiểu là duy nhất. Về lý thuyết, nghiệm thỏa hệ phương trình chuẩn:

\[
\boxed{\Phi^T\Phi\mathbf c=\Phi^T\mathbf y.}
\]

Trong tính toán số, không nên mặc định giải bằng cách tạo \((\Phi^T\Phi)^{-1}\). Phép tạo tích \(\Phi^T\Phi\) có thể làm xấu số điều kiện. Các phương pháp QR hoặc SVD thường ổn định hơn.

### 8.5. Bình phương tối thiểu có trọng số

Nếu các điểm dữ liệu có độ tin cậy khác nhau, ta có thể gán trọng số \(w_i>0\):

\[
J(\mathbf c)=\sum_{i=1}^{m}w_i
\left(y_i-\hat f(x_i)\right)^2.
\]

Điểm có trọng số lớn ảnh hưởng nhiều hơn đến mô hình. Trong dạng ma trận, với \(W=\operatorname{diag}(w_1,\ldots,w_m)\), bài toán là:

\[
\min_{\mathbf c}
(\mathbf y-\Phi\mathbf c)^TW(\mathbf y-\Phi\mathbf c).
\]

Trọng số cần phản ánh thông tin về sai số hoặc độ tin cậy; không nên chọn tùy tiện chỉ để làm đẹp kết quả.

## 9. So sánh nội suy và xấp xỉ

| Tiêu chí | Nội suy | Xấp xỉ |
|---|---|---|
| Mục tiêu | Khớp chính xác các nút | Giảm sai số theo một tiêu chí |
| Sai số tại nút | Bằng 0 trong số học chính xác | Thường khác 0 |
| Dữ liệu có nhiễu | Có thể bám theo nhiễu | Có thể làm trơn xu hướng |
| Số tham số | Thường đủ để đi qua mọi nút | Có thể ít hơn số điểm |
| Ví dụ | Lagrange, Newton, spline nội suy | Bình phương tối thiểu, hồi quy |
| Rủi ro | Dao động giữa các nút, điều kiện số | Sai lệch mô hình, quá khớp hoặc thiếu khớp |

Không có phương pháp tốt nhất cho mọi trường hợp. Cần xác định dữ liệu là giá trị chính xác hay phép đo nhiễu, mục tiêu là tái tạo đúng tại nút hay dự báo xu hướng, và mức sai số nào được chấp nhận.

## 10. Quá khớp, thiếu khớp và lựa chọn bậc mô hình

### 10.1. Quá khớp

Mô hình **quá khớp** (*overfitting*) khi bám quá sát dữ liệu huấn luyện, kể cả nhiễu, nhưng dự đoán kém trên dữ liệu mới. Đa thức có bậc cao với nhiều hệ số có thể tạo ra đường cong uốn lượn mạnh để đi qua mọi điểm.

Nội suy luôn khớp các nút theo định nghĩa, nhưng điều đó không đồng nghĩa với việc mô hình tổng quát tốt ở những vị trí khác.

### 10.2. Thiếu khớp

Mô hình **thiếu khớp** (*underfitting*) khi cấu trúc quá đơn giản để biểu diễn xu hướng chính của dữ liệu. Ví dụ, dùng đường thẳng để mô tả dữ liệu có quan hệ cong rõ rệt có thể tạo sai số lớn có hệ thống.

### 10.3. Chọn mô hình

Một quy trình thực tế có thể gồm:

1. Vẽ hoặc khảo sát dữ liệu để nhận biết xu hướng, ngoại lệ và nhiễu.
2. Chọn họ hàm phù hợp: đường thẳng, đa thức bậc thấp, spline hoặc cơ sở khác.
3. Chia dữ liệu thành tập xây dựng mô hình và tập kiểm tra khi mục tiêu là dự đoán.
4. Đánh giá sai số trên dữ liệu không dùng để khớp hệ số.
5. Chọn độ phức tạp cân bằng giữa sai lệch mô hình và độ nhạy với nhiễu.

Với dữ liệu đo, cần tránh đánh giá mô hình chỉ bằng sai số tại chính các điểm đã dùng để xây dựng mô hình.

## 11. Ổn định số và điều kiện của bài toán nội suy

### 11.1. Sai số dữ liệu và sai số tính toán

Trong tính toán số, kết quả có thể chịu ảnh hưởng từ:

- **Sai số dữ liệu**: giá trị \(y_i\) không chính xác tuyệt đối do đo lường hoặc làm tròn.
- **Sai số phương pháp**: sai số do mô hình nội suy hoặc xấp xỉ không biểu diễn đúng hàm cần mô tả.
- **Sai số làm tròn**: sai số phát sinh khi số học dấu phẩy động chỉ lưu hữu hạn chữ số.

Ba nguồn sai số có bản chất khác nhau. Một công thức đúng về mặt đại số vẫn có thể cho kết quả kém nếu bài toán nhạy với dữ liệu hoặc cách tính không ổn định.

### 11.2. Điều kiện và tính ổn định

Một bài toán được gọi là kém điều kiện khi thay đổi rất nhỏ trong dữ liệu đầu vào có thể gây thay đổi lớn trong kết quả. Với nội suy đa thức, ma trận Vandermonde trong cơ sở đơn thức có thể kém điều kiện, đặc biệt khi bậc cao hoặc các nút phân bố không phù hợp.

**Tính ổn định của thuật toán** nói về mức độ thuật toán kiểm soát sai số phát sinh trong quá trình tính. Bài toán kém điều kiện có thể khó giải ngay cả với thuật toán ổn định; một thuật toán không ổn định còn có thể làm sai số tăng thêm.

### 11.3. Một số cách cải thiện

- Chuẩn hóa biến đầu vào, chẳng hạn ánh xạ khoảng \([a,b]\) về \([-1,1]\).
- Tránh giải hệ Vandermonde trong cơ sở đơn thức khi không cần thiết.
- Dùng dạng Newton hoặc công thức barycentric Lagrange để đánh giá đa thức.
- Cân nhắc nút Chebyshev thay cho nút cách đều khi nội suy đa thức bậc cao.
- Dùng spline khi cần đường cong mượt cục bộ trên nhiều nút.
- Dùng QR hoặc SVD cho bài toán bình phương tối thiểu.
- Kiểm tra sai số trên các điểm độc lập với dữ liệu xây dựng mô hình.

## 12. Ví dụ lựa chọn phương pháp theo dữ liệu

Giả sử một hệ thống ghi độ trễ tại các mức tải \(q\). Có hai tình huống:

**Tình huống A: bảng giá trị được tạo từ một hàm xác định.** Nếu các cặp \((q_i,t_i)\) là giá trị chính xác của mô hình và cần ước lượng giữa các nút, nội suy tuyến tính hoặc spline có thể phù hợp. Nếu chỉ có ít nút và hàm đủ trơn, nội suy đa thức cũng có thể dùng.

**Tình huống B: số liệu đến từ phép đo thực tế.** Độ trễ thay đổi do lịch chạy, tải nền và sai số đo. Ép một đa thức đi qua mọi phép đo có thể làm mô hình dao động. Hồi quy tuyến tính, đa thức bậc thấp hoặc spline xấp xỉ có thể mô tả xu hướng ổn định hơn.

Trong cả hai tình huống, cần giữ đơn vị của biến và đầu ra nhất quán. Nếu dữ liệu chỉ bao phủ một khoảng tải, việc ngoại suy xa khỏi khoảng đó có thể không đáng tin cậy.

## 13. Nội suy và ngoại suy

**Nội suy** ước lượng giá trị tại điểm nằm trong khoảng bao phủ bởi các nút. **Ngoại suy** (*extrapolation*) ước lượng tại điểm nằm ngoài khoảng dữ liệu.

Ví dụ, nếu các nút có hoành độ từ 0 đến 10:

- Ước lượng tại \(x=6\) là nội suy.
- Ước lượng tại \(x=15\) là ngoại suy.

Ngoại suy thường rủi ro hơn vì không có nút dữ liệu bao quanh điểm cần dự đoán để ràng buộc hành vi của hàm. Một đa thức khớp tốt trong khoảng có thể tăng rất nhanh hoặc dao động mạnh bên ngoài khoảng.

Không nên coi giá trị ngoại suy là đáng tin chỉ vì công thức vẫn tính được. Cần thêm hiểu biết về mô hình, quy luật vật lý hoặc dữ liệu ở vùng lân cận.

## 14. Quy trình giải bài toán nội suy và xấp xỉ

Khi nhận một tập dữ liệu, hãy thực hiện:

1. Xác định ý nghĩa các cặp dữ liệu, đơn vị, phạm vi và độ tin cậy của từng giá trị.
2. Kiểm tra các nút có phân biệt hay không; xử lý dữ liệu trùng hoành độ theo ý nghĩa đo lường trước khi nội suy.
3. Quyết định cần khớp chính xác tại nút hay cần mô hình hóa xu hướng có nhiễu.
4. Nếu nội suy, chọn Lagrange hoặc Newton cho đa thức toàn cục; chọn tuyến tính từng đoạn hoặc spline khi cần tính cục bộ và độ mượt.
5. Chọn vị trí nút phù hợp; cân nhắc Chebyshev nếu dùng đa thức bậc cao trên một khoảng.
6. Nếu xấp xỉ, chọn họ hàm và tiêu chí sai số, chẳng hạn bình phương tối thiểu có hoặc không có trọng số.
7. Đánh giá sai số và độ nhạy với dữ liệu; phân biệt sai số nội suy, sai số đo và sai số làm tròn.
8. Dùng nội suy cho điểm nằm trong khoảng dữ liệu; thận trọng khi ngoại suy.
9. Kiểm tra kết quả bằng cách thay lại các nút hoặc đánh giá trên dữ liệu kiểm tra độc lập.

## 15. Những nhầm lẫn thường gặp

1. **Cho rằng nội suy và xấp xỉ là một.** Nội suy khớp chính xác tại các nút; xấp xỉ tối thiểu hóa sai số theo một tiêu chí.
2. **Cho rằng đa thức nội suy luôn chính xác giữa các nút.** Nó chỉ bảo đảm khớp tại nút; sai số ở nơi khác phụ thuộc hàm và cách chọn nút.
3. **Tăng bậc đa thức luôn làm kết quả tốt hơn.** Bậc cao có thể gây dao động, quá khớp và vấn đề điều kiện số.
4. **Dùng nút cách đều trong mọi trường hợp.** Nút Chebyshev thường giúp giảm dao động ở biên trong nội suy đa thức.
5. **Nhầm sai số tại nút với sai số toàn miền.** Sai số bằng 0 tại nút không cho biết sai số giữa các nút.
6. **Dùng nội suy cho dữ liệu đo nhiễu mà không cân nhắc.** Mô hình có thể bám nhiễu; xấp xỉ có thể phù hợp hơn.
7. **Coi ngoại suy như nội suy.** Dự đoán ngoài khoảng dữ liệu thường nhạy với mô hình và kém đáng tin hơn.
8. **Giải bình phương tối thiểu bằng nghịch đảo tường minh.** QR hoặc SVD thường ổn định hơn việc tạo nghịch đảo hoặc giải hệ chuẩn theo cách trực tiếp.

## 16. Bài tập tự kiểm tra

**Bài 1.** Tìm đa thức nội suy bậc không quá 1 đi qua hai điểm \((0,2)\) và \((2,6)\).

Đường thẳng có hệ số góc:

\[
m=\frac{6-2}{2-0}=2.
\]

Vì đi qua \((0,2)\), ta có:

\[
\boxed{p_1(x)=2+2x.}
\]

**Bài 2.** Cho ba điểm \((0,1),(1,3),(2,2)\). Viết đa thức nội suy Newton.

Các sai phân chia:

\[
f[x_0]=1,\quad f[x_0,x_1]=2,\quad
f[x_0,x_1,x_2]=-\frac32.
\]

Do đó:

\[
\boxed{
p_2(x)=1+2x-\frac32x(x-1).
}
\]

Khai triển được \(p_2(x)=-\frac32x^2+\frac72x+1\).

**Bài 3.** Vì sao các nút nội suy phải có hoành độ phân biệt?

Vì một hàm đơn trị chỉ có thể nhận một giá trị tại một đầu vào. Nếu hai nút có cùng \(x_i\) nhưng hai giá trị \(y_i\) khác nhau, không tồn tại hàm đi qua cả hai điểm. Ngoài ra, mẫu số trong công thức sai phân chia sẽ bằng 0 nếu hai nút trùng nhau.

**Bài 4.** Nêu khác biệt giữa nội suy và bình phương tối thiểu.

Nội suy buộc hàm đi qua tất cả các nút. Bình phương tối thiểu chọn hệ số để tổng bình phương sai số tại các điểm nhỏ nhất, nên thường không đi qua mọi điểm. Cách thứ hai phù hợp khi dữ liệu có nhiễu hoặc số điểm lớn hơn số tham số mô hình.

**Bài 5.** Với nội suy tuyến tính trên một khoảng dài \(h=0,2\) và \(|f''(x)|\le5\), hãy tìm cận sai số.

\[
|f(x)-p_1(x)|
\le\frac{5(0,2)^2}{8}
=\boxed{0,025}.
\]

**Bài 6.** Vì sao nút Chebyshev thường được dùng khi nội suy đa thức bậc cao?

Các nút tập trung dày hơn ở gần hai đầu khoảng, giúp giảm dao động ở biên và thường cải thiện sai số cực đại so với các nút cách đều trong nội suy đa thức.

**Bài 7.** Một bảng dữ liệu độ trễ được đo nhiều lần và có nhiễu. Nên ưu tiên nội suy qua mọi điểm hay xấp xỉ xu hướng? Giải thích.

Thông thường nên thử xấp xỉ xu hướng, chẳng hạn bình phương tối thiểu hoặc spline xấp xỉ, vì ép mô hình đi qua mọi phép đo có thể khiến nó bám theo nhiễu. Cần đánh giá mô hình trên dữ liệu độc lập và chọn độ phức tạp phù hợp.

**Bài 8.** Dữ liệu chỉ có các nút trong đoạn \([0,10]\). Dự đoán tại \(x=14\) là nội suy hay ngoại suy? Vì sao cần thận trọng?

Đó là ngoại suy vì điểm nằm ngoài khoảng dữ liệu. Không có các nút bao quanh điểm dự đoán để kiểm soát hành vi của mô hình, nên kết quả phụ thuộc mạnh vào giả định về hàm bên ngoài miền quan sát.

Các bài tập kiểm tra công thức nội suy, sai phân chia, điều kiện nút, phân biệt nội suy/xấp xỉ, cận sai số, chọn nút và diễn giải dữ liệu nhiễu.
