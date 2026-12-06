# Tính liên tục và các tính chất trên khoảng đóng

Một hàm số liên tục không có bước nhảy hoặc lỗ hổng tại những điểm thuộc miền đang xét. Trực giác này trở nên đặc biệt hữu ích khi miền xác định là một khoảng đóng \([a,b]\): ngoài tính liên tục tại các điểm bên trong, hàm còn phải liên tục một phía tại hai đầu mút. Sự kết hợp giữa tính liên tục và tính đóng, bị chặn của khoảng tạo ra những định lý nền tảng của giải tích.

Hai kết quả quan trọng là **định lý giá trị lớn nhất–nhỏ nhất** và **định lý giá trị trung gian**. Định lý thứ nhất bảo đảm hàm liên tục trên khoảng đóng đạt được giá trị lớn nhất và nhỏ nhất. Định lý thứ hai bảo đảm hàm nhận mọi giá trị nằm giữa hai giá trị ở hai đầu mút. Từ đó ta có thể chứng minh sự tồn tại nghiệm, bảo đảm nghiệm tối ưu tồn tại và xây dựng các thuật toán tìm nghiệm bằng cách chia đôi khoảng.

Chủ đề thuộc chương Giải tích một biến của COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS. Nó kết nối giới hạn, tính liên tục và tính compact với các lập luận về sự tồn tại trong tối ưu hóa, phân tích thuật toán số và mô hình hóa bằng hàm thực.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa tính liên tục tại một điểm bằng giới hạn và bằng điều kiện epsilon–delta.
- Phân biệt tính liên tục bên trong khoảng với tính liên tục một phía tại đầu mút.
- Sử dụng các quy tắc đại số và phép hợp hàm để suy ra tính liên tục.
- Phát biểu và áp dụng định lý giá trị lớn nhất–nhỏ nhất trên khoảng đóng.
- Phát biểu và áp dụng định lý giá trị trung gian để chứng minh tồn tại nghiệm.
- Giải thích vai trò của tính compact của khoảng đóng và bị chặn.
- Phân biệt tính liên tục tại từng điểm với tính liên tục đều.
- Nhận diện những kết luận không còn đúng khi miền không đóng hoặc không bị chặn.
- Liên hệ các định lý với tối ưu hóa và thuật toán tìm nghiệm.

## 1. Khoảng đóng và tính liên tục

### 1.1. Khoảng đóng \([a,b]\)

Với hai số thực \(a<b\), khoảng đóng:

\[
[a,b]=\{x\in\mathbb R:a\leq x\leq b\}
\]

bao gồm cả hai đầu mút a và b. Đây là một tập đóng và bị chặn trong \(\mathbb R\), do đó compact theo định lý Heine–Borel.

Tính compact là lý do các định lý quan trọng của giải tích có thể bảo đảm sự tồn tại của giá trị cực đại, cực tiểu hoặc điểm đạt một giá trị trung gian.

### 1.2. Tính liên tục tại một điểm bên trong

Cho hàm \(f\) xác định trong một lân cận của điểm c. Hàm f **liên tục tại c** nếu:

\[
\boxed{\lim_{x\to c}f(x)=f(c)}
\]

Điều này đòi hỏi giới hạn tồn tại và bằng giá trị của hàm tại c.

Theo định nghĩa epsilon–delta, f liên tục tại c nếu với mọi \(\varepsilon>0\), tồn tại \(\delta>0\) sao cho:

\[
|x-c|<\delta
\quad\Longrightarrow\quad
|f(x)-f(c)|<\varepsilon
\]

với mọi x thuộc miền xác định của hàm.

Ý nghĩa: nếu đầu vào x đủ gần c thì đầu ra f(x) có thể được bảo đảm gần f(c) đến mức tùy ý.

### 1.3. Tính liên tục tại đầu mút

Khi xét hàm trên khoảng đóng \([a,b]\), tại đầu mút a ta chỉ có thể tiến đến từ bên phải. Vì vậy f liên tục phải tại a nếu:

\[
\boxed{\lim_{x\to a^+}f(x)=f(a)}
\]

Tại đầu mút b, ta cần tính liên tục trái:

\[
\boxed{\lim_{x\to b^-}f(x)=f(b)}
\]

Ta nói f liên tục trên \([a,b]\) nếu:

- f liên tục tại mọi \(c\in(a,b)\).
- f liên tục phải tại a.
- f liên tục trái tại b.

Không yêu cầu f phải được xác định ở ngoài khoảng \([a,b]\).

### 1.4. Ví dụ

Hàm:

\[
f(x)=x^2
\]

liên tục trên mọi \(\mathbb R\), do đó liên tục trên bất kỳ khoảng đóng hữu hạn nào.

Hàm:

\[
g(x)=\sqrt{x}
\]

liên tục trên \([0,+\infty)\). Tại 0, tính liên tục được hiểu theo phía phải:

\[
\lim_{x\to0^+}\sqrt{x}=0=g(0)
\]

Hàm:

\[
h(x)=\frac1x
\]

liên tục trên \([1,2]\), nhưng không thể mở rộng thành hàm liên tục trên \([0,2]\) bằng công thức đó vì hàm không xác định tại 0.

## 2. Các cách nhận biết tính liên tục

### 2.1. Tiêu chuẩn dãy

Hàm f liên tục tại c khi và chỉ khi với mọi dãy \((x_n)\) trong miền xác định thỏa \(x_n\to c\), ta có:

\[
\boxed{f(x_n)\to f(c)}
\]

Tiêu chuẩn này hữu ích khi muốn chứng minh hàm không liên tục. Chỉ cần tìm một dãy \(x_n\to c\) mà \(f(x_n)\) không tiến đến \(f(c)\).

Ví dụ, hàm:

\[
f(x)=
\begin{cases}
1,&x\ne0\\
0,&x=0
\end{cases}
\]

không liên tục tại 0. Chọn \(x_n=1/n\), ta có \(x_n\to0\), nhưng \(f(x_n)=1\) với mọi n, nên \(f(x_n)\not\to f(0)=0\).

### 2.2. Tiêu chuẩn giới hạn

Để kiểm tra tính liên tục tại c, cần xác nhận ba điều:

1. \(f(c)\) được xác định.
2. \(\lim_{x\to c}f(x)\) tồn tại.
3. Giới hạn bằng \(f(c)\).

Nếu giới hạn trái và phải tồn tại nhưng khác nhau, giới hạn hai phía không tồn tại và hàm không liên tục tại c.

### 2.3. Liên tục trên một khoảng

Tính liên tục trên một khoảng là tính liên tục tại từng điểm của khoảng theo đúng phía được phép tiếp cận. Cụm từ “liên tục trên khoảng đóng” bao gồm hai điều kiện một phía ở đầu mút, chứ không chỉ kiểm tra các điểm nằm giữa a và b.

## 3. Các quy tắc bảo toàn tính liên tục

Nếu f và g liên tục tại c, thì các hàm sau cũng liên tục tại c:

\[
f+g,\qquad f-g,\qquad fg
\]

Với \(g(c)\ne0\), thương:

\[
\frac{f}{g}
\]

cũng liên tục tại c.

Nếu g liên tục tại c và f liên tục tại \(g(c)\), thì hàm hợp:

\[
(f\circ g)(x)=f(g(x))
\]

liên tục tại c.

### 3.1. Các hàm sơ cấp

Các hàm đa thức liên tục trên \(\mathbb R\). Hàm hữu tỷ liên tục tại mọi điểm mà mẫu số khác 0. Hàm căn bậc hai liên tục trên miền xác định \([0,+\infty)\); các hàm mũ, logarit, lượng giác và lượng giác ngược liên tục trên miền xác định tương ứng.

Từ các quy tắc tổng, tích, thương và hợp, ta có thể suy ra tính liên tục của nhiều biểu thức mà không cần quay lại chứng minh epsilon–delta từ đầu.

### 3.2. Ví dụ áp dụng quy tắc

Xét:

\[
f(x)=\frac{x^2+3x+1}{x+2}
\]

Tử số và mẫu số đều là đa thức nên liên tục trên \(\mathbb R\). Mẫu số khác 0 khi \(x\ne-2\). Vì vậy f liên tục trên:

\[
(-\infty,-2)\cup(-2,+\infty)
\]

Hàm không xác định tại \(x=-2\), nên không thể nói f liên tục trên một khoảng chứa điểm đó.

### 3.3. Giá trị tuyệt đối, cực đại và cực tiểu của hai hàm

Nếu f và g liên tục trên một miền thì:

\[
\max(f,g)=\frac{f+g+|f-g|}{2}
\]

và:

\[
\min(f,g)=\frac{f+g-|f-g|}{2}
\]

cũng liên tục, vì hàm giá trị tuyệt đối liên tục và các phép toán bảo toàn tính liên tục.

Điều này hữu ích khi mô tả một hàm được xác định theo giá trị lớn hơn hoặc nhỏ hơn của hai đại lượng.

## 4. Định lý giá trị lớn nhất–nhỏ nhất

### 4.1. Phát biểu

Nếu f liên tục trên khoảng đóng \([a,b]\), thì f bị chặn trên khoảng đó và đạt được cả giá trị lớn nhất lẫn giá trị nhỏ nhất. Cụ thể, tồn tại \(x_{\min},x_{\max}\in[a,b]\) sao cho:

\[
\boxed{
f(x_{\min})\leq f(x)\leq f(x_{\max})
\quad\text{với mọi }x\in[a,b]
}
\]

Giá trị \(f(x_{\min})\) là giá trị nhỏ nhất tuyệt đối (minimum), còn \(f(x_{\max})\) là giá trị lớn nhất tuyệt đối (maximum) của f trên \([a,b]\).

Định lý này còn được gọi là định lý Weierstrass về giá trị cực trị.

### 4.2. Phân biệt bị chặn và đạt cực trị

Một hàm bị chặn nếu tồn tại các số thực m, M sao cho:

\[
m\leq f(x)\leq M
\quad\text{với mọi }x\in[a,b]
\]

Điều này chưa bảo đảm m hoặc M là giá trị mà hàm thực sự nhận. Định lý giá trị lớn nhất–nhỏ nhất khẳng định mạnh hơn: có những điểm trong khoảng mà hàm đạt đúng hai giá trị cực trị.

### 4.3. Ví dụ

Xét:

\[
f(x)=x^2-2x+3,\qquad x\in[0,3]
\]

Ta viết:

\[
f(x)=(x-1)^2+2
\]

Giá trị nhỏ nhất là 2 tại \(x=1\). Trên đoạn [0,3], giá trị lớn nhất là:

\[
f(3)=9-6+3=6
\]

Vì thế:

\[
2\leq f(x)\leq6
\quad\text{với mọi }x\in[0,3]
\]

Hàm liên tục và khoảng đóng bảo đảm hai giá trị cực trị được đạt.

### 4.4. Vì sao cần cả tính liên tục lẫn khoảng đóng?

Hai điều kiện đóng và bị chặn của miền cùng với tính liên tục của hàm tạo ra bảo đảm tồn tại. Nếu thiếu một điều kiện, kết luận có thể thất bại.

**Miền không đóng:** xét \(f(x)=x\) trên \((0,1)\). Hàm liên tục và bị chặn, nhưng không đạt giá trị nhỏ nhất 0 cũng không đạt giá trị lớn nhất 1 vì hai đầu mút không thuộc miền.

**Miền không bị chặn:** xét \(f(x)=x\) trên \([0,+\infty)\). Hàm liên tục và đạt giá trị nhỏ nhất 0, nhưng không bị chặn trên nên không có giá trị lớn nhất.

**Hàm không liên tục trên khoảng đóng:** xét:

\[
g(x)=
\begin{cases}
x,&0<x<1\\
2,&x=0\text{ hoặc }x=1
\end{cases}
\]

Hàm bị chặn trên [0,1], nhưng không có giá trị nhỏ nhất: infimum bằng 0 mà không được đạt tại điểm nào. Vì vậy kết luận của định lý có thể thất bại khi thiếu tính liên tục.

Ví dụ này cho thấy tính liên tục là điều kiện thiết yếu để bảo đảm cả hai cực trị được đạt.

## 5. Ý tưởng chứng minh định lý giá trị lớn nhất–nhỏ nhất

Chứng minh dựa trên tính compact của khoảng đóng và tính chất ảnh của tập compact qua hàm liên tục vẫn compact.

### 5.1. Hai kết quả về compact

Trong không gian số thực:

- Một tập compact khi và chỉ khi nó đóng và bị chặn.
- Ảnh của một tập compact qua hàm liên tục là compact.

Vì \([a,b]\) đóng và bị chặn nên nó compact. Nếu f liên tục trên \([a,b]\), tập giá trị:

\[
f([a,b])=\{f(x):x\in[a,b]\}
\]

cũng compact trong \(\mathbb R\).

### 5.2. Suy ra hai cực trị

Một tập compact không rỗng trong \(\mathbb R\) là tập đóng và bị chặn. Vì vậy \(f([a,b])\) có infimum và supremum hữu hạn, đồng thời do tập đóng, hai giá trị này thuộc chính tập ảnh.

Do đó tồn tại \(x_{\min},x_{\max}\in[a,b]\) sao cho:

\[
f(x_{\min})=\min f([a,b])
\]

và:

\[
f(x_{\max})=\max f([a,b])
\]

Đó là kết luận của định lý.

### 5.3. Điều định lý không nói

Định lý bảo đảm điểm đạt cực trị tồn tại, nhưng không chỉ ra điểm đó nằm ở đâu. Nó cũng không bảo đảm điểm cực trị là duy nhất, và không cung cấp công thức tính giá trị cực trị.

Muốn tìm các điểm cực trị cụ thể, ta có thể cần thêm đạo hàm, khảo sát dấu, xét đầu mút hoặc các phương pháp tối ưu hóa khác.

## 6. Định lý giá trị trung gian

### 6.1. Phát biểu

Nếu f liên tục trên \([a,b]\) và L là một số nằm giữa \(f(a)\) và \(f(b)\), thì tồn tại ít nhất một \(c\in[a,b]\) sao cho:

\[
\boxed{f(c)=L}
\]

Nếu:

\[
f(a)\leq L\leq f(b)
\]

hoặc:

\[
f(b)\leq L\leq f(a)
\]

thì giá trị L được hàm nhận tại một điểm thuộc khoảng đóng.

Định lý này còn được gọi là định lý Bolzano–Cauchy về giá trị trung gian.

### 6.2. Trường hợp chứng minh có nghiệm

Đặt:

\[
g(x)=f(x)-L
\]

Hàm g liên tục trên [a,b]. Nếu:

\[
g(a)\cdot g(b)<0
\]

thì g(a) và g(b) trái dấu. Theo định lý giá trị trung gian, có \(c\in(a,b)\) sao cho \(g(c)=0\), hay:

\[
\boxed{f(c)=L}
\]

Đặc biệt, với \(L=0\), nếu f liên tục và:

\[
\boxed{f(a)f(b)<0}
\]

thì phương trình \(f(x)=0\) có ít nhất một nghiệm trong \((a,b)\).

### 6.3. Ví dụ chứng minh phương trình có nghiệm

Chứng minh phương trình:

\[
x^3+x-1=0
\]

có ít nhất một nghiệm trong [0,1].

Đặt:

\[
f(x)=x^3+x-1
\]

Đây là đa thức nên liên tục trên [0,1]. Ta tính:

\[
f(0)=-1<0,\qquad f(1)=1>0
\]

Hai giá trị trái dấu. Theo định lý giá trị trung gian, tồn tại \(c\in(0,1)\) sao cho:

\[
f(c)=0
\]

Vậy phương trình có ít nhất một nghiệm trong (0,1). Lập luận này chứng minh sự tồn tại mà không cần giải phương trình chính xác.

### 6.4. Ví dụ với một giá trị trung gian khác 0

Xét:

\[
f(x)=x^2,\qquad x\in[1,3]
\]

Ta có \(f(1)=1\) và \(f(3)=9\). Vì \(L=5\) nằm giữa 1 và 9, tồn tại c trong [1,3] sao cho:

\[
c^2=5
\]

Thực tế \(c=\sqrt5\), nhưng định lý chỉ cần bảo đảm c tồn tại.

## 7. Ý tưởng chứng minh định lý giá trị trung gian

Giả sử \(f(a)<L<f(b)\). Xét tập:

\[
S=\{x\in[a,b]:f(x)\leq L\}
\]

Vì \(f(a)<L\), tập S không rỗng. Vì S nằm trong [a,b], nó bị chặn trên. Đặt:

\[
c=\sup S
\]

Ta chứng minh \(f(c)=L\).

Do \(f(a)<L<f(b)\) và f liên tục một phía tại hai đầu mút, S chứa các điểm lớn hơn a đủ gần a và không chứa điểm nào đủ gần b. Vì vậy \(a<c<b\), nên có thể dùng tính liên tục hai phía tại c.

Nếu \(f(c)<L\), tính liên tục tại c bảo đảm tồn tại một lân cận của c mà tại đó f vẫn nhỏ hơn L. Khi ấy có điểm lớn hơn c vẫn thuộc S, trái với việc c là cận trên nhỏ nhất.

Nếu \(f(c)>L\), tính liên tục tại c bảo đảm f vẫn lớn hơn L trong một lân cận của c. Nhưng theo định nghĩa supremum, có các điểm của S tiến gần c từ phía trái; tại các điểm đó f không vượt L. Điều này mâu thuẫn với tính liên tục.

Vì hai khả năng \(f(c)<L\) và \(f(c)>L\) đều không thể xảy ra, ta có:

\[
f(c)=L
\]

Trường hợp \(f(b)<L<f(a)\) được chứng minh tương tự, hoặc áp dụng lập luận cho hàm \(-f\).

## 8. Hệ quả của định lý giá trị trung gian

### 8.1. Mọi giá trị giữa hai đầu mút đều được nhận

Nếu f liên tục trên [a,b], ảnh \(f([a,b])\) chứa mọi số nằm giữa \(f(a)\) và \(f(b)\). Vì vậy đồ thị của hàm không thể “nhảy qua” một giá trị trung gian.

### 8.2. Ảnh của khoảng là một khoảng

Với mọi \(x_1,x_2\in[a,b]\), giả sử \(f(x_1)\leq f(x_2)\). Mọi số L nằm giữa hai giá trị này đều được f nhận tại một điểm nằm giữa \(x_1\) và \(x_2\), nhờ tính liên tục trên đoạn nối hai điểm.

Do đó tập \(f([a,b])\) là một khoảng. Kết hợp với định lý giá trị lớn nhất–nhỏ nhất, ta còn biết khoảng ảnh này có dạng:

\[
\boxed{f([a,b])=[m,M]}
\]

trong đó:

\[
m=\min_{x\in[a,b]}f(x),\qquad
M=\max_{x\in[a,b]}f(x)
\]

### 8.3. Không bảo đảm nghiệm duy nhất

Định lý giá trị trung gian chỉ khẳng định tồn tại ít nhất một điểm c. Một giá trị L có thể được nhận tại nhiều điểm.

Ví dụ:

\[
f(x)=x(x-1)(x-2),\qquad x\in[0,2]
\]

Ta có \(f(0)=0\), \(f(2)=0\), và phương trình \(f(x)=0\) có ba nghiệm \(0,1,2\). Tính liên tục không tự bảo đảm tính đơn điệu hoặc tính duy nhất của nghiệm.

Muốn chứng minh nghiệm duy nhất, thường cần thêm điều kiện như f đơn điệu nghiêm ngặt trên khoảng.

## 9. Liên tục đều trên khoảng đóng

### 9.1. Tính liên tục tại từng điểm

Hàm f liên tục tại c nếu với mỗi \(\varepsilon>0\), ta có thể tìm một \(\delta>0\) sao cho:

\[
|x-c|<\delta
\Longrightarrow
|f(x)-f(c)|<\varepsilon
\]

Giá trị \(\delta\) có thể phụ thuộc vào cả c và \(\varepsilon\). Khi c thay đổi, ta có thể phải chọn một \(\delta\) khác.

### 9.2. Tính liên tục đều

Hàm f trên tập D được gọi là **liên tục đều** (uniformly continuous) nếu với mọi \(\varepsilon>0\), tồn tại một \(\delta>0\) sao cho:

\[
\boxed{
|x-y|<\delta
\Longrightarrow
|f(x)-f(y)|<\varepsilon
}
\]

với mọi \(x,y\in D\).

Điểm khác biệt là cùng một \(\delta\) phải dùng được cho tất cả các cặp điểm trong D. \(\delta\) chỉ phụ thuộc vào \(\varepsilon\), không phụ thuộc vị trí x hoặc y.

### 9.3. Định lý Heine–Cantor

Nếu f liên tục trên tập compact D trong \(\mathbb R\), thì f liên tục đều trên D. Đặc biệt:

\[
\boxed{
f\text{ liên tục trên }[a,b]
\Longrightarrow
f\text{ liên tục đều trên }[a,b]
}
\]

Định lý này bảo đảm rằng trên khoảng đóng và bị chặn, mức thay đổi của hàm có thể được kiểm soát đồng nhất trên toàn miền.

### 9.4. Ý tưởng chứng minh

Giả sử f liên tục trên [a,b] nhưng không liên tục đều. Khi đó tồn tại \(\varepsilon_0>0\) và hai dãy \(x_n,y_n\in[a,b]\) sao cho:

\[
|x_n-y_n|<\frac1n
\]

nhưng:

\[
|f(x_n)-f(y_n)|\geq\varepsilon_0
\]

Vì [a,b] compact, dãy \(x_n\) có một dãy con hội tụ đến một điểm c thuộc [a,b]. Do khoảng cách giữa \(x_n\) và \(y_n\) tiến về 0, dãy con tương ứng của \(y_n\) cũng hội tụ đến c.

Tính liên tục tại c cho biết giá trị hàm trên cả hai dãy con đều tiến đến \(f(c)\). Khi đó hiệu \(|f(x_n)-f(y_n)|\) trên các dãy con phải tiến về 0, mâu thuẫn với việc nó luôn không nhỏ hơn \(\varepsilon_0\).

Vì vậy f phải liên tục đều trên [a,b].

### 9.5. Ví dụ so sánh

Hàm:

\[
f(x)=x^2
\]

liên tục đều trên [0,2] theo định lý Heine–Cantor.

Trên \(\mathbb R\), hàm \(x^2\) không liên tục đều. Chọn:

\[
x_n=n,\qquad y_n=n+\frac1n
\]

Ta có:

\[
|x_n-y_n|=\frac1n\to0
\]

nhưng:

\[
|x_n^2-y_n^2|
=2+\frac1{n^2}\to2
\]

Do đó không thể tìm một \(\delta\) duy nhất dùng trên toàn \(\mathbb R\) cho mọi \(\varepsilon\).

Hàm:

\[
g(x)=\frac1x
\]

liên tục trên (0,1] nhưng không liên tục đều trên khoảng này. Chọn:

\[
x_n=\frac1n,\qquad
y_n=\frac1{n+1}
\]

thì \(|x_n-y_n|\to0\), trong khi:

\[
|g(x_n)-g(y_n)|=1
\]

với mọi n. Điều này cho thấy việc thiếu đầu mút 0 có thể làm mất tính liên tục đều.

### 9.6. Một điều kiện đủ đơn giản: Lipschitz

Nếu tồn tại hằng số \(K\geq0\) sao cho:

\[
|f(x)-f(y)|\leq K|x-y|
\quad\text{với mọi }x,y\in D
\]

thì f được gọi là hàm Lipschitz trên D. Mọi hàm Lipschitz đều liên tục đều: với \(K>0\), chọn \(\delta=\varepsilon/K\); nếu \(K=0\), hàm là hằng và hiển nhiên liên tục đều.

Nếu f liên tục trên [a,b], khả vi trên (a,b) và đạo hàm bị chặn bởi \(|f'(x)|\leq K\) với mọi \(x\in(a,b)\), định lý giá trị trung bình cho:

\[
|f(x)-f(y)|\leq K|x-y|
\]

với mọi x, y trong khoảng. Vì vậy f Lipschitz và liên tục đều.

## 10. Các phản ví dụ khi thiếu giả thiết

Các định lý về khoảng đóng thường không thể áp dụng nguyên vẹn trên khoảng mở hoặc khoảng không bị chặn.

### 10.1. Liên tục nhưng không đạt cực trị trên khoảng mở

Xét:

\[
f(x)=x,\qquad x\in(0,1)
\]

Hàm liên tục và bị chặn:

\[
0<f(x)<1
\]

nhưng không đạt giá trị 0 hoặc 1. Infimum là 0, supremum là 1; cả hai không thuộc tập giá trị.

### 10.2. Liên tục nhưng không bị chặn trên miền không compact

Xét:

\[
g(x)=\frac1x,\qquad x\in(0,1]
\]

Hàm liên tục trên miền của nó, nhưng không bị chặn trên khi x tiến về 0 từ bên phải. Do đó không có giá trị lớn nhất.

### 10.3. Thiếu liên tục làm mất tính chất giá trị trung gian

Xét hàm trên [-1,1]:

\[
h(x)=
\begin{cases}
-1,&x<0\\
1,&x\geq0
\end{cases}
\]

Ta có \(h(-1)=-1\) và \(h(1)=1\), nhưng không có x nào thỏa \(h(x)=0\). Hàm bị nhảy tại 0, nên không liên tục và không thể áp dụng định lý giá trị trung gian.

### 10.4. Bảng tóm tắt vai trò giả thiết

| Giả thiết | Kết luận được bảo đảm |
|---|---|
| f liên tục trên [a,b] | Bị chặn và đạt max, min |
| f liên tục trên [a,b] | Nhận mọi giá trị giữa f(a) và f(b) |
| f liên tục trên tập compact | Liên tục đều |
| Chỉ liên tục trên khoảng mở | Không đủ để bảo đảm đạt max hoặc min |
| Chỉ liên tục trên miền không bị chặn | Không đủ để bảo đảm bị chặn |
| Hàm không liên tục | Không đủ điều kiện áp dụng định lý giá trị trung gian |

## 11. Ứng dụng trong tìm nghiệm và tối ưu hóa

### 11.1. Chứng minh tồn tại nghiệm mà không cần giải chính xác

Trong nhiều bài toán, biểu thức \(f(x)=0\) quá phức tạp để giải tường minh. Nếu tìm được hai điểm a, b sao cho f liên tục trên [a,b] và:

\[
f(a)f(b)<0
\]

thì có thể kết luận phương trình có ít nhất một nghiệm trong khoảng đó. Đây là một chứng minh tồn tại, không phải công thức cho nghiệm.

### 11.2. Phương pháp chia đôi

Giả sử f liên tục trên [a,b] và \(f(a)f(b)<0\). Đặt điểm giữa:

\[
m=\frac{a+b}{2}
\]

Nếu \(f(m)=0\), ta đã tìm được nghiệm. Nếu chưa:

- Nếu \(f(a)f(m)<0\), nghiệm vẫn được bảo đảm trong [a,m].
- Nếu \(f(m)f(b)<0\), nghiệm vẫn được bảo đảm trong [m,b].

Mỗi bước giữ lại một khoảng có hai đầu mút mang dấu trái nhau, nên vẫn chứa ít nhất một nghiệm. Độ dài khoảng giảm một nửa sau mỗi lần lặp.

Sau n bước, độ dài khoảng còn:

\[
\frac{b-a}{2^n}
\]

Nếu chọn trung điểm của khoảng cuối làm xấp xỉ nghiệm, sai số tuyệt đối không vượt quá:

\[
\boxed{\frac{b-a}{2^{n+1}}}
\]

Đây là bảo đảm về sai số vị trí dựa trên tính liên tục và điều kiện đổi dấu ở hai đầu mút.

### 11.3. Mã giả chia đôi

~~~text
bisection(f, a, b, n):
    require f(a) * f(b) < 0

    for i = 1 to n:
        m = (a + b) / 2

        if f(m) == 0:
            return m

        if f(a) * f(m) < 0:
            b = m
        else:
            a = m

    return (a + b) / 2
~~~

Trong tính toán dấu phẩy động, cần xử lý trường hợp \(f(m)\) rất gần 0 bằng dung sai phù hợp, tránh kiểm tra bằng phép so sánh số thực chính xác. Cũng cần bảo đảm việc tính f không bị tràn số hoặc phát sinh giá trị không hữu hạn.

### 11.4. Bảo đảm tồn tại nghiệm tối ưu

Giả sử một hàm chi phí f liên tục trên miền khả thi compact K. Theo định lý giá trị lớn nhất–nhỏ nhất, f đạt giá trị nhỏ nhất trên K:

\[
\exists x^*\in K:
\quad f(x^*)=\min_{x\in K}f(x)
\]

Điều này bảo đảm bài toán tối ưu có ít nhất một nghiệm tối ưu. Tuy nhiên, định lý không bảo đảm nghiệm duy nhất, không nói thuật toán nào sẽ tìm được nghiệm và cũng không bảo đảm cực trị toàn cục có thể tính nhanh.

### 11.5. Ứng dụng trong khoa học máy tính

- **Tìm ngưỡng:** một hàm liên tục biểu diễn sai lệch theo tham số có thể được dùng để chứng minh tồn tại giá trị làm sai lệch đạt một ngưỡng.
- **Phân tích thuật toán số:** định lý giá trị trung gian giúp chứng minh phương trình xác định một điểm cân bằng hoặc nghiệm có tồn tại.
- **Tối ưu tham số:** nếu miền tham số đóng, bị chặn và hàm mục tiêu liên tục, ít nhất một cấu hình tối ưu tồn tại.
- **Kiểm tra hội tụ số:** tính liên tục đều cho phép kiểm soát thay đổi đầu ra đồng nhất khi sai số đầu vào nhỏ trên một miền compact.

## 12. Những lỗi thường gặp

**Chỉ kiểm tra tính liên tục bên trong khoảng.** Trên [a,b], còn phải kiểm tra liên tục phải tại a và liên tục trái tại b.

**Nhầm giới hạn với giá trị hàm.** Để liên tục tại c, giới hạn phải tồn tại, hàm phải xác định tại c và hai giá trị phải bằng nhau.

**Cho rằng hàm liên tục luôn đạt giá trị lớn nhất và nhỏ nhất.** Điều này cần miền compact, chẳng hạn khoảng đóng và bị chặn [a,b]. Trên khoảng mở hoặc miền không bị chặn, kết luận có thể sai.

**Nhầm bị chặn với đạt cực trị.** Hàm \(f(x)=x\) trên (0,1) bị chặn nhưng không đạt infimum 0 hoặc supremum 1.

**Dùng định lý giá trị trung gian khi hàm không liên tục.** Hai giá trị đầu mút trái dấu không đủ nếu hàm có bước nhảy ở bên trong.

**Kết luận định lý giá trị trung gian bảo đảm nghiệm duy nhất.** Định lý chỉ bảo đảm có ít nhất một nghiệm. Muốn duy nhất cần thêm điều kiện, chẳng hạn đơn điệu nghiêm ngặt.

**Nhầm giá trị trung gian với trung bình cộng.** Giá trị L có thể là bất kỳ số nào nằm giữa hai giá trị đầu mút; không nhất thiết là trung bình của chúng.

**Nhầm liên tục tại từng điểm với liên tục đều.** Trong định nghĩa liên tục đều, cùng một \(\delta\) phải dùng cho mọi cặp điểm trong miền.

**Cho rằng liên tục trên một miền bất kỳ kéo theo liên tục đều trên miền đó.** Hàm \(x^2\) liên tục trên \(\mathbb R\) nhưng không liên tục đều trên toàn \(\mathbb R\).

**Cho rằng định lý cực trị chỉ ra cách tìm cực trị.** Định lý bảo đảm điểm đạt cực trị tồn tại; để tìm điểm cụ thể cần phương pháp bổ sung.

**Dùng phương pháp chia đôi khi hai đầu mút cùng dấu.** Điều kiện đổi dấu là cách bảo đảm có nghiệm cho quy trình chia đôi cơ bản. Nếu hai đầu mút cùng dấu, có thể vẫn có nghiệm nhưng cần một cách lập luận hoặc phương pháp khác.

**Nhầm độ dài khoảng với sai số của trung điểm.** Sau n bước, độ dài khoảng là \((b-a)/2^n\); sai số của trung điểm không quá một nửa độ dài đó.

## 13. Quy trình áp dụng các định lý trên khoảng đóng

Khi cần chứng minh một hàm đạt cực trị hoặc nhận một giá trị, hãy làm theo trình tự:

1. **Xác định miền.** Kiểm tra miền có thực sự là [a,b] với a, b hữu hạn hay là một tập compact khác.
2. **Kiểm tra miền xác định.** Bảo đảm hàm được xác định tại mọi điểm trong miền, kể cả hai đầu mút.
3. **Chứng minh tính liên tục.** Dùng giới hạn, quy tắc đại số hoặc tính liên tục của hàm sơ cấp.
4. **Chọn đúng định lý.** Cần chứng minh đạt max/min thì dùng định lý giá trị lớn nhất–nhỏ nhất; cần chứng minh nhận một giá trị ở giữa thì dùng định lý giá trị trung gian.
5. **Kiểm tra điều kiện đầu mút.** Với bài toán tìm nghiệm, tính f(a), f(b) và kiểm tra dấu hoặc vị trí của giá trị mục tiêu.
6. **Viết đúng kết luận.** Nêu “tồn tại ít nhất một điểm” nếu định lý không bảo đảm duy nhất.
7. **Tìm giá trị cụ thể nếu cần.** Dùng đạo hàm, biến đổi đại số, chia đôi hoặc thuật toán số thích hợp.
8. **Nêu giới hạn.** Phân biệt bảo đảm tồn tại với khả năng tìm nghiệm, tính duy nhất và tốc độ hội tụ.

## 14. Bài tập tự kiểm tra

### Bài 1: Kiểm tra tính liên tục tại đầu mút

Cho \(f(x)=\sqrt{x}\) trên [0,4]. Hàm có liên tục tại đầu mút 0 không?

**Đáp án:** Có. Ta xét giới hạn phải:

\[
\lim_{x\to0^+}\sqrt{x}=0=f(0)
\]

### Bài 2: Phân loại hàm liên tục

Hàm \(f(x)=1/(x-2)\) có liên tục trên [0,1] không?

**Đáp án:** Có. Mẫu số khác 0 trên toàn [0,1], nên hàm hữu tỷ liên tục trên khoảng này.

### Bài 3: Tìm cực trị trên khoảng đóng

Tìm giá trị nhỏ nhất và lớn nhất của \(f(x)=x^2\) trên [-2,3].

**Đáp án:** Giá trị nhỏ nhất là 0 tại x = 0. Giá trị lớn nhất là 9 tại x = 3.

### Bài 4: Khoảng mở

Hàm \(f(x)=x\) trên (0,1) có đạt giá trị lớn nhất không?

**Đáp án:** Không. Hàm bị chặn trên bởi 1 nhưng không có x trong (0,1) sao cho \(f(x)=1\). Supremum bằng 1 nhưng không phải maximum.

### Bài 5: Định lý giá trị trung gian

Chứng minh \(x^3-2=0\) có nghiệm trong [1,2].

**Đáp án:** Đặt \(f(x)=x^3-2\). Hàm liên tục trên [1,2], \(f(1)=-1<0\) và \(f(2)=6>0\). Theo định lý giá trị trung gian, tồn tại c trong (1,2) sao cho \(f(c)=0\).

### Bài 6: Tồn tại nghiệm cho giá trị khác 0

Hàm liên tục f trên [0,2] có \(f(0)=3\) và \(f(2)=9\). Có bảo đảm tồn tại c sao cho \(f(c)=6\) không?

**Đáp án:** Có. 6 nằm giữa 3 và 9, nên định lý giá trị trung gian bảo đảm tồn tại c trong [0,2] với \(f(c)=6\).

### Bài 7: Đổi dấu có cần thiết để có nghiệm không?

Nếu f liên tục trên [a,b] và \(f(a)f(b)>0\), có thể kết luận f không có nghiệm trong khoảng không?

**Đáp án:** Không. Ví dụ \(f(x)=x^2-1\) trên [-2,2] có giá trị hai đầu đều dương nhưng có hai nghiệm −1 và 1. Đổi dấu là điều kiện đủ để bảo đảm có nghiệm, không phải điều kiện cần.

### Bài 8: Tính duy nhất

Định lý giá trị trung gian có bảo đảm phương trình \(f(x)=L\) chỉ có một nghiệm không?

**Đáp án:** Không. Định lý chỉ bảo đảm ít nhất một nghiệm. Tính đơn điệu nghiêm ngặt là một điều kiện đủ thường dùng để bảo đảm nhiều nhất một nghiệm.

### Bài 9: Số bước chia đôi

Một khoảng ban đầu có độ dài 8. Sau 4 bước chia đôi, độ dài khoảng còn lại là bao nhiêu?

**Đáp án:**

\[
\frac{8}{2^4}=\frac12
\]

### Bài 10: Sai số trung điểm

Khoảng ban đầu [0,4] được chia đôi 5 lần. Sai số của trung điểm khoảng cuối được bảo đảm không vượt quá bao nhiêu?

**Đáp án:**

\[
\frac{4}{2^{5+1}}=\frac1{16}=0,0625
\]

### Bài 11: Liên tục đều

Hàm \(f(x)=x^2\) có liên tục đều trên [−1,1] không?

**Đáp án:** Có, vì f liên tục trên khoảng đóng và bị chặn [−1,1], nên theo định lý Heine–Cantor, f liên tục đều.

### Bài 12: Phản ví dụ về liên tục đều

Hàm \(f(x)=x^2\) có liên tục đều trên \(\mathbb R\) không?

**Đáp án:** Không. Chọn \(x_n=n\), \(y_n=n+1/n\), khoảng cách đầu vào tiến về 0 nhưng hiệu giá trị hàm tiến về 2.

### Bài 13: Vai trò của tính liên tục

Cho hàm h trên [-1,1] bằng −1 khi x < 0 và bằng 1 khi x ≥ 0. Vì sao không thể dùng định lý giá trị trung gian để kết luận có \(h(c)=0\)?

**Đáp án:** h không liên tục tại 0. Thực tế h chỉ nhận −1 và 1, không nhận 0.

### Bài 14: Tối ưu trên miền compact

Một hàm chi phí liên tục trên tập tham số đóng và bị chặn K. Có thể kết luận điều gì về giá trị nhỏ nhất?

**Đáp án:** Theo định lý giá trị lớn nhất–nhỏ nhất trên tập compact, hàm đạt giá trị nhỏ nhất tại ít nhất một điểm của K. Định lý không bảo đảm điểm tối ưu duy nhất.

## Kết luận

Trên khoảng đóng [a,b], tính liên tục phải được hiểu tại mọi điểm bên trong cùng với tính liên tục một phía ở hai đầu mút. Tính liên tục kết hợp với tính compact bảo đảm hàm bị chặn và đạt giá trị lớn nhất, nhỏ nhất; đồng thời định lý giá trị trung gian bảo đảm hàm nhận mọi giá trị nằm giữa hai giá trị đầu mút. Trên khoảng compact, hàm liên tục còn liên tục đều, giúp kiểm soát thay đổi đầu ra đồng nhất. Các định lý này chứng minh sự tồn tại của nghiệm và nghiệm tối ưu, nhưng không tự bảo đảm tính duy nhất hay cung cấp thuật toán tìm chúng. Khi áp dụng, cần kiểm tra đầy đủ miền, tính liên tục và điều kiện đầu mút trước khi kết luận.
