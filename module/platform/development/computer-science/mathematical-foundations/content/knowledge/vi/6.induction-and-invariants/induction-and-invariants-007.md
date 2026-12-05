# Quy nạp nhiều biến và thứ tự từ điển

Quy nạp toán học thường được giới thiệu với một biến tự nhiên \(n\): chứng minh trường hợp cơ sở, rồi chứng minh mệnh đề ở \(n\) kéo theo mệnh đề ở \(n+1\). Trong khoa học máy tính, nhiều trạng thái có nhiều thành phần, chẳng hạn một ô trong bảng hai chiều, một cặp số trong thuật toán hoặc một bộ chỉ số trong cấu trúc dữ liệu. Khi đó, ta cần mở rộng cách quy nạp để lập luận trên nhiều biến.

Quy nạp nhiều biến cho phép chứng minh một tính chất đúng với mọi bộ số tự nhiên. Quy nạp theo thứ tự từ điển (lexicographic induction) sắp các bộ thành một thứ tự có cấu trúc: so sánh thành phần đầu tiên khác nhau. Đây cũng là nền tảng để chứng minh một thuật toán kết thúc khi một thành phần giảm, còn các thành phần phía sau có thể thay đổi hoặc tăng lên.

## 1. Ôn lại quy nạp trên một biến

Với \(P(n)\) là mệnh đề về số tự nhiên \(n\), nguyên lý quy nạp toán học phát biểu rằng nếu:

1. **Cơ sở:** \(P(0)\) đúng.
2. **Bước quy nạp:** với mọi \(n\in\mathbb N\), \(P(n)\rightarrow P(n+1)\).

thì \(P(n)\) đúng với mọi \(n\in\mathbb N\). Trong bài này, ta dùng quy ước \(\mathbb N=\{0,1,2,\ldots\}\). Nếu một bài toán bắt đầu từ 1 hoặc một số \(n_0\), chỉ cần thay trường hợp cơ sở và miền chỉ số tương ứng.

Ví dụ, để chứng minh:

\[
1+2+\cdots+n=\frac{n(n+1)}2,
\]

ta kiểm tra \(n=0\), khi hai vế đều bằng 0. Giả sử công thức đúng tại \(n\), khi đó:

\[
\begin{aligned}
1+\cdots+n+(n+1)
&=\frac{n(n+1)}2+(n+1)\\
&=\frac{(n+1)(n+2)}2.
\end{aligned}
\]

Đó chính là công thức tại \(n+1\).

Điểm cốt lõi là mỗi bước quy nạp phải chỉ rõ mệnh đề nào được giả sử đúng và từ đó suy ra mệnh đề nào.

## 2. Quy nạp trên hai biến

Giả sử cần chứng minh \(P(m,n)\) đúng với mọi \(m,n\in\mathbb N\). Ta có thể xây dựng cách quy nạp theo hai tọa độ.

### 2.1. Quy nạp theo lưới hai chiều

Một nguyên lý đủ dùng là chứng minh ba điều:

1. \(P(0,0)\) đúng.
2. Với mọi \(m,n\), nếu \(P(m,n)\) đúng thì \(P(m+1,n)\) đúng.
3. Với mọi \(m,n\), nếu \(P(m,n)\) đúng thì \(P(m,n+1)\) đúng.

Khi đó \(P(m,n)\) đúng với mọi cặp số tự nhiên. Thật vậy, từ \((0,0)\), ta có thể đi đến bất kỳ \((m,n)\) bằng cách tăng tọa độ thứ nhất \(m\) lần và tọa độ thứ hai \(n\) lần. Mỗi bước đều bảo toàn tính đúng của \(P\).

Ta có thể hình dung các cặp \((m,n)\) nằm trên một lưới:

~~~text
(0,2)  -> (1,2)  -> (2,2)  -> ...
  ^        ^         ^
(0,1)  -> (1,1)  -> (2,1)  -> ...
  ^        ^         ^
(0,0)  -> (1,0)  -> (2,0)  -> ...
~~~

Mũi tên biểu thị một bước tăng một tọa độ. Từ ô gốc, mọi ô trong lưới đều đến được sau hữu hạn bước.

### 2.2. Ví dụ: đếm số ô trong hình chữ nhật

Xét mệnh đề:

\[
P(m,n):\quad
\sum_{i=0}^{m}\sum_{j=0}^{n}1=(m+1)(n+1).
\]

Ta chứng minh bằng quy nạp hai chiều.

**Cơ sở.** Với \(m=n=0\):

\[
\sum_{i=0}^{0}\sum_{j=0}^{0}1=1=(0+1)(0+1).
\]

**Tăng tọa độ thứ nhất.** Giả sử \(P(m,n)\) đúng. Khi tăng \(m\) lên \(m+1\), ta thêm một hàng gồm \(n+1\) số hạng bằng 1:

\[
\begin{aligned}
\sum_{i=0}^{m+1}\sum_{j=0}^{n}1
&=\sum_{i=0}^{m}\sum_{j=0}^{n}1+(n+1)\\
&=(m+1)(n+1)+(n+1)\\
&=(m+2)(n+1).
\end{aligned}
\]

Vậy \(P(m+1,n)\) đúng.

**Tăng tọa độ thứ hai.** Tương tự, tăng \(n\) lên \(n+1\) là thêm một cột gồm \(m+1\) số hạng:

\[
\begin{aligned}
\sum_{i=0}^{m}\sum_{j=0}^{n+1}1
&=\sum_{i=0}^{m}\sum_{j=0}^{n}1+(m+1)\\
&=(m+1)(n+1)+(m+1)\\
&=(m+1)(n+2).
\end{aligned}
\]

Vậy \(P(m,n+1)\) đúng. Theo nguyên lý quy nạp hai chiều, công thức đúng với mọi \(m,n\in\mathbb N\). Trong cách nhìn tổ hợp, đây chính là số cặp chỉ số \((i,j)\) với \(0\le i\le m\) và \(0\le j\le n\).

### 2.3. Quy nạp lồng nhau

Một cách tổ chức chứng minh khác là dùng quy nạp lồng nhau:

1. Với mỗi \(m\) cố định, chứng minh \(P(m,n)\) đúng với mọi \(n\) bằng quy nạp theo \(n\).
2. Dùng quy nạp theo \(m\) để chứng minh rằng kết luận “\(P(m,n)\) đúng với mọi \(n\)” đúng với mọi \(m\).

Đặt:

\[
Q(m):\quad \forall n\in\mathbb N,\ P(m,n).
\]

Ta chứng minh \(Q(m)\) bằng quy nạp theo \(m\):

- **Cơ sở ngoài:** chứng minh \(Q(0)\). Điều này được thực hiện bằng quy nạp theo \(n\): kiểm tra \(P(0,0)\), rồi chứng minh \(P(0,n)\rightarrow P(0,n+1)\).
- **Bước ngoài:** giả sử \(Q(m)\), tức \(P(m,n)\) đúng với mọi \(n\). Để chứng minh \(Q(m+1)\), lại dùng quy nạp theo \(n\): kiểm tra \(P(m+1,0)\), rồi chứng minh \(P(m+1,n)\rightarrow P(m+1,n+1)\). Hai bước bên trong có thể sử dụng giả thiết \(Q(m)\) nếu công thức cần các giá trị ở hàng trước.

Các điều kiện cơ sở và kéo theo cụ thể phụ thuộc vào bài toán; điều cần giữ là mỗi tầng quy nạp phải có cơ sở và bước chuyển riêng được chứng minh.

Quy nạp lồng nhau đặc biệt phù hợp khi một công thức có hai chỉ số với một chỉ số được giữ cố định trong vòng chứng minh bên trong. Không nên chỉ viết “quy nạp theo cả \(m,n\)” mà bỏ qua thứ tự và các giả thiết được sử dụng ở từng tầng.

## 3. Quy nạp mạnh và quan hệ thứ tự

Quy nạp mạnh trên \(\mathbb N\) cho phép ở bước chứng minh \(P(n)\), ta giả sử \(P(k)\) đúng với mọi \(k<n\), thay vì chỉ giả sử \(P(n-1)\). Nguyên lý này hữu ích khi trường hợp hiện tại phụ thuộc vào nhiều trường hợp nhỏ hơn.

Với nhiều biến, câu hỏi tương tự là: làm thế nào xác định những cặp nào “nhỏ hơn” cặp đang xét? Một lựa chọn quan trọng là thứ tự từ điển.

## 4. Thứ tự từ điển trên các cặp số tự nhiên

Với hai cặp \((a,b)\) và \((c,d)\), ta nói:

\[
(a,b)<_{\mathrm{lex}}(c,d)
\]

nếu:

\[
(a<c)\quad\text{hoặc}\quad(a=c\land b<d).
\]

Ta so sánh tọa độ thứ nhất trước. Chỉ khi hai tọa độ thứ nhất bằng nhau mới so sánh tọa độ thứ hai. Quy tắc giống thứ tự từ điển khi sắp xếp từ: so sánh ký tự đầu tiên, nếu bằng nhau mới xét ký tự tiếp theo.

Ví dụ:

- \((1,100)<_{\mathrm{lex}}(2,0)\), vì \(1<2\), dù \(100>0\).
- \((3,4)<_{\mathrm{lex}}(3,7)\), vì tọa độ thứ nhất bằng nhau và \(4<7\).
- \((2,9)>_{\mathrm{lex}}(2,5)\), vì tọa độ thứ nhất bằng nhau và \(9>5\).

Thứ tự từ điển khác với thứ tự theo từng tọa độ. Trong thứ tự từ điển, chỉ cần tọa độ đầu tiên khác nhau quyết định kết quả; không yêu cầu mọi tọa độ cùng tăng hoặc cùng giảm.

Với bộ \(k\) tọa độ, ta so sánh từ trái sang phải và dùng tọa độ khác nhau đầu tiên để quyết định:

\[
(a_1,\ldots,a_k)<_{\mathrm{lex}}(b_1,\ldots,b_k)
\]

nếu tồn tại vị trí \(r\) sao cho \(a_i=b_i\) với mọi \(i<r\), và \(a_r<b_r\).

## 5. Vì sao thứ tự từ điển trên bộ số tự nhiên là tốt nền

Một quan hệ thứ tự được gọi là **tốt nền** (well-founded) nếu không tồn tại dãy vô hạn giảm nghiêm ngặt theo quan hệ đó. Tính chất này bảo đảm một quá trình không thể giảm mãi mà không kết thúc.

Thứ tự từ điển trên \(\mathbb N^2\), với tọa độ thứ nhất được ưu tiên, là tốt nền. Ta có thể chứng minh bằng cách chọn phần tử nhỏ nhất:

1. Lấy một tập con khác rỗng \(S\subseteq\mathbb N^2\).
2. Trong tất cả tọa độ thứ nhất xuất hiện ở các cặp của \(S\), chọn giá trị nhỏ nhất \(a\).
3. Trong các cặp của \(S\) có tọa độ thứ nhất bằng \(a\), chọn tọa độ thứ hai nhỏ nhất \(b\).
4. Khi đó \((a,b)\) là phần tử nhỏ nhất của \(S\) theo thứ tự từ điển.

Vì mọi tập con khác rỗng đều có phần tử nhỏ nhất, thứ tự này là tốt nền. Tương đương, không thể có dãy vô hạn:

\[
(a_0,b_0)>_{\mathrm{lex}}(a_1,b_1)>_{\mathrm{lex}}\cdots
\]

với mọi \(a_i,b_i\in\mathbb N\).

Trực giác là tọa độ thứ nhất không thể giảm vô hạn. Nếu nó cuối cùng giữ nguyên, tọa độ thứ hai cũng không thể giảm vô hạn. Với bộ hữu hạn tọa độ, lập luận này mở rộng lần lượt qua từng tọa độ.

## 6. Nguyên lý quy nạp theo thứ tự từ điển

Với mệnh đề \(P(m,n)\), nguyên lý quy nạp mạnh theo thứ tự từ điển nói rằng: nếu với mọi cặp \((m,n)\), từ giả thiết rằng \(P(i,j)\) đúng với mọi cặp nhỏ hơn \((m,n)\) theo thứ tự từ điển, ta suy ra được \(P(m,n)\), thì \(P(m,n)\) đúng với mọi cặp trong \(\mathbb N^2\).

Viết hình thức:

\[
\left[
\forall m,n\in\mathbb N,\ 
\left(
\forall(i,j)<_{\mathrm{lex}}(m,n),\ P(i,j)
\right)\rightarrow P(m,n)
\right]
\]

\[
\Longrightarrow\quad
\forall m,n\in\mathbb N,\ P(m,n).
\]

Điều kiện \((i,j)<_{\mathrm{lex}}(m,n)\) bao gồm hai trường hợp:

- \(i<m\), với \(j\) là số tự nhiên bất kỳ.
- \(i=m\) và \(j<n\).

Nghĩa là khi chứng minh \(P(m,n)\), ta được sử dụng mọi trường hợp ở các hàng trước và các phần tử đứng trước trong cùng hàng. Đây là quy nạp mạnh theo một thứ tự tốt nền, không phải chỉ là hai bước tăng từng tọa độ.

### 6.1. Tổ chức chứng minh theo hàng

Với thứ tự ưu tiên tọa độ thứ nhất, ta có thể diễn giải quy nạp từ điển như sau:

1. Giả sử đã chứng minh \(P(i,j)\) cho mọi \(i<m\) và mọi \(j\).
2. Với \(m\) cố định, chứng minh \(P(m,n)\) theo quy nạp mạnh trên \(n\), sử dụng các trường hợp \(P(m,j)\) với \(j<n\).
3. Sau khi hoàn tất hàng \(m\), chuyển sang hàng tiếp theo.

Do mỗi hàng được chứng minh bằng quy nạp trên số tự nhiên, và hàng hiện tại chỉ dựa vào các hàng trước, toàn bộ các cặp được bao phủ. Cách diễn giải này làm rõ vì sao một hàng có vô hạn phần tử vẫn không gây trở ngại: mỗi phần tử \((m,n)\) chỉ cần các phần tử có chỉ số thứ hai nhỏ hơn \(n\) trong hàng đó.

### 6.2. Ví dụ về định nghĩa đệ quy theo thứ tự từ điển

Giả sử một hàm \(F:\mathbb N^2\to D\) được xác định sao cho giá trị tại \((m,n)\) chỉ phụ thuộc vào các giá trị ở những cặp nhỏ hơn theo thứ tự từ điển. Chẳng hạn:

- \(F(0,0)\) được cho trực tiếp.
- \(F(0,n)\), với \(n>0\), được tính từ \(F(0,n-1)\).
- \(F(m,0)\), với \(m>0\), được tính từ một số giá trị \(F(m-1,j)\).
- \(F(m,n)\), với \(m,n>0\), được tính từ \(F(m,n-1)\) và các giá trị ở hàng \(m-1\).

Mọi lời gọi đệ quy đều chuyển đến một cặp nhỏ hơn theo thứ tự từ điển. Vì thứ tự đó tốt nền, quá trình định nghĩa không thể tiếp tục lùi vô hạn. Điều này cung cấp cơ sở để chứng minh hàm được xác định cho mọi cặp đầu vào, miễn là mỗi trường hợp đệ quy được định nghĩa đầy đủ và các lời gọi đều nằm trong miền đã cho.

## 7. Dùng thứ tự từ điển để chứng minh thuật toán kết thúc

Một **hàm xếp hạng** (ranking function) ánh xạ trạng thái của thuật toán vào một tập có thứ tự tốt nền. Nếu mỗi bước lặp làm giá trị xếp hạng giảm nghiêm ngặt, thuật toán không thể thực hiện vô hạn bước.

Với trạng thái có hai biến tự nhiên \(x,y\), ta có thể chọn:

\[
\rho(x,y)=(x,y)
\]

và so sánh các giá trị \(\rho\) theo thứ tự từ điển, ưu tiên \(x\).

Xét thuật toán:

~~~text
while x > 0 or y > 0:
    if y > 0:
        y = y - 1
    else:
        x = x - 1
        y = x + 2
~~~

Giả sử ban đầu \(x,y\in\mathbb N\). Ta kiểm tra từng nhánh:

- Nếu \(y>0\), \(x\) không đổi còn \(y\) giảm 1. Do đó \((x,y-1)<_{\mathrm{lex}}(x,y)\).
- Nếu \(y=0\) và vòng lặp vẫn chạy, ta có \(x>0\). Sau lệnh giảm, tọa độ thứ nhất thành \(x-1\); tọa độ thứ hai được đặt thành \(x+2\) theo giá trị mới. Dù tọa độ thứ hai tăng, ta vẫn có \((x-1,x+2)<_{\mathrm{lex}}(x,0)\) vì tọa độ thứ nhất giảm.

Trong cả hai nhánh, cặp \((x,y)\) giảm nghiêm ngặt theo thứ tự từ điển trên \(\mathbb N^2\). Vì thứ tự này tốt nền, không thể có vô hạn bước lặp. Khi vòng lặp dừng, điều kiện \(x>0\) hoặc \(y>0\) sai, nên \(x=y=0\).

Ví dụ này cho thấy một biến phụ có thể được đặt lại thành giá trị lớn sau khi biến ưu tiên giảm. Điều đó vẫn phù hợp với chứng minh kết thúc nếu toàn bộ bộ xếp hạng giảm theo thứ tự từ điển.

## 8. Phân biệt thứ tự từ điển và thứ tự từng tọa độ

Với các cặp số:

- **Thứ tự từng tọa độ:** \((a,b)\le(c,d)\) khi \(a\le c\) và \(b\le d\). Đây là một thứ tự bộ phận; có những cặp không so sánh được.
- **Thứ tự từ điển:** so sánh tọa độ đầu tiên khác nhau. Với hai cặp số tự nhiên bất kỳ, ta luôn so sánh được.

Ví dụ, \((1,8)\) và \((2,3)\) không so sánh được theo thứ tự từng tọa độ vì tọa độ thứ nhất của cặp đầu nhỏ hơn, nhưng tọa độ thứ hai lại lớn hơn. Theo thứ tự từ điển, \((1,8)<_{\mathrm{lex}}(2,3)\).

Thứ tự từ điển hữu ích khi một bước thuật toán có thể cải thiện thành phần ưu tiên, dù các thành phần sau tạm thời xấu đi. Ngược lại, nếu yêu cầu mọi thành phần đều không tăng, thứ tự từng tọa độ có thể là mô hình phù hợp hơn.

## 9. Quy nạp trên bộ nhiều hơn hai biến

Với bộ \(k\) số tự nhiên:

\[
\mathbf n=(n_1,n_2,\ldots,n_k),
\]

thứ tự từ điển ưu tiên tọa độ thứ nhất, rồi thứ hai, tiếp tục đến tọa độ thứ \(k\). Bộ \(\mathbf a\) nhỏ hơn \(\mathbf b\) nếu tại tọa độ khác nhau đầu tiên, thành phần của \(\mathbf a\) nhỏ hơn thành phần tương ứng của \(\mathbf b\).

Thứ tự từ điển trên \(\mathbb N^k\), với \(k\) hữu hạn, là tốt nền. Có thể chứng minh bằng cách chọn tọa độ đầu tiên nhỏ nhất trong tập đang xét, sau đó chọn tọa độ thứ hai nhỏ nhất trong các bộ có tọa độ đầu tiên đã chọn, và tiếp tục cho đến tọa độ cuối cùng.

Nguyên lý quy nạp mạnh vẫn giữ nguyên: để chứng minh \(P(\mathbf n)\), giả sử \(P(\mathbf m)\) đúng với mọi bộ \(\mathbf m<_{\mathrm{lex}}\mathbf n\), rồi suy ra \(P(\mathbf n)\).

Khi thiết kế hàm xếp hạng cho thuật toán, thứ tự ưu tiên các tọa độ phải được chọn sao cho mọi chuyển trạng thái đều giảm theo thứ tự đó. Chỉ nói “một thành phần giảm” là chưa đủ nếu chưa xác định thành phần nào được ưu tiên và các thành phần trước nó có thay đổi hay không.

## 10. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách kiểm tra |
|---|---|---|
| Chỉ kiểm tra \(P(0,0)\) | Một trường hợp cơ sở không chứng minh các cặp khác | Nêu rõ các bước tăng tọa độ hoặc giả thiết quy nạp |
| Chỉ chứng minh tăng \(m\), bỏ qua \(n\) | Không bao phủ mọi cặp | Dùng quy nạp lưới, quy nạp lồng nhau hoặc quy nạp từ điển phù hợp |
| Dùng giả thiết \(P(m,n)\) để suy ra mọi \(P(m+1,n)\) mà không chứng minh | Bước quy nạp chưa được thiết lập | Viết phép biến đổi cụ thể từ giả thiết đến kết luận |
| Nhầm thứ tự từ điển với thứ tự từng tọa độ | Có thể kết luận sai rằng cặp không so sánh được | So sánh tọa độ đầu tiên khác nhau |
| Cho phép tọa độ sau tăng nhưng không kiểm tra tọa độ ưu tiên | Chưa chứng minh bộ giảm | Kiểm tra thành phần ưu tiên đầu tiên thay đổi |
| Dùng thứ tự không tốt nền | Có thể tồn tại dãy giảm vô hạn | Chứng minh mọi tập con khác rỗng có phần tử nhỏ nhất |
| Hàm xếp hạng có giá trị âm hoặc không thuộc miền tốt nền | Không áp dụng được lập luận kết thúc | Xác định miền xếp hạng và chứng minh mọi trạng thái hợp lệ thuộc miền |
| Không kiểm tra mọi nhánh vòng lặp | Một nhánh có thể không làm giảm xếp hạng | Phân tích riêng từng nhánh chuyển trạng thái |

## 11. Bài tập tự kiểm tra

**Câu 1.** Phát biểu nguyên lý quy nạp hai chiều trên \(\mathbb N^2\) bằng trường hợp cơ sở và hai bước tăng tọa độ.

**Câu 2.** So sánh \((2,100)\) và \((3,0)\) theo thứ tự từ điển. Vì sao kết quả không phụ thuộc vào việc \(100>0\)?

**Câu 3.** Chứng minh thứ tự từ điển trên \(\mathbb N^2\) là tốt nền bằng cách chọn phần tử nhỏ nhất của một tập con khác rỗng.

**Câu 4.** Một thuật toán có trạng thái \((a,b)\in\mathbb N^2\). Mỗi bước hoặc giảm \(b\) khi \(b>0\), hoặc khi \(b=0\) thì giảm \(a\) và gán lại \(b\) một giá trị tự nhiên bất kỳ. Chọn hàm xếp hạng và giải thích vì sao thuật toán kết thúc.

**Câu 5.** Phân biệt quy nạp lưới hai chiều và quy nạp mạnh theo thứ tự từ điển. Mỗi cách cần giả thiết nào ở bước quy nạp?

**Câu 6.** Vì sao không thể kết luận một cặp giảm theo thứ tự từ điển chỉ từ việc tọa độ thứ hai giảm?

### Gợi ý đáp án

1. Chứng minh \(P(0,0)\), \(P(m,n)\rightarrow P(m+1,n)\), và \(P(m,n)\rightarrow P(m,n+1)\) với mọi \(m,n\in\mathbb N\).
2. \((2,100)<_{\mathrm{lex}}(3,0)\), vì tọa độ đầu tiên \(2<3\) quyết định kết quả.
3. Chọn tọa độ thứ nhất nhỏ nhất xuất hiện trong tập, rồi chọn tọa độ thứ hai nhỏ nhất trong các cặp có tọa độ thứ nhất đó. Cặp thu được là nhỏ nhất theo thứ tự từ điển.
4. Dùng \(\rho(a,b)=(a,b)\). Khi \(b>0\), tọa độ thứ nhất giữ nguyên và tọa độ thứ hai giảm. Khi \(b=0\), tọa độ thứ nhất giảm; giá trị mới của \(b\) không ảnh hưởng đến thứ tự vì tọa độ ưu tiên đã giảm.
5. Quy nạp lưới dùng một cơ sở và hai bước tăng từng tọa độ. Quy nạp mạnh từ điển giả sử mệnh đề đúng với mọi cặp nhỏ hơn theo thứ tự từ điển.
6. Vì nếu tọa độ thứ nhất tăng thì cặp mới lớn hơn theo thứ tự từ điển, bất kể tọa độ thứ hai giảm bao nhiêu.

## Kết luận

Quy nạp nhiều biến mở rộng lập luận quy nạp sang các bộ chỉ số, trong khi thứ tự từ điển cung cấp một cách sắp xếp các bộ để áp dụng quy nạp mạnh. Trên các bộ số tự nhiên có số tọa độ hữu hạn, thứ tự từ điển là tốt nền: không có dãy giảm vô hạn. Vì vậy, nó vừa hỗ trợ chứng minh các tính chất đệ quy, vừa tạo ra hàm xếp hạng để chứng minh thuật toán kết thúc, kể cả khi một thành phần giảm còn thành phần phía sau được đặt lại hoặc tăng lên.
