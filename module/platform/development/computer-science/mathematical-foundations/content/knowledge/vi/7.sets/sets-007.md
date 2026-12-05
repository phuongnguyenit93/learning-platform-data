# Tích Descartes và bộ có thứ tự

Khi mô hình hóa dữ liệu, ta thường cần ghép một phần tử từ tập này với một phần tử từ tập khác. Chẳng hạn, một điểm trên mặt phẳng được xác định bởi tọa độ ngang và tọa độ dọc; một bản ghi có thể gồm mã người dùng và mã vai trò; một cạnh có hướng được xác định bởi đỉnh đầu và đỉnh cuối. Những cấu trúc này đều có thể mô tả bằng **tích Descartes** và **bộ có thứ tự**.

Tích Descartes cho biết tất cả các cách chọn một phần tử từ mỗi tập theo đúng thứ tự. Bộ có thứ tự lưu lại vị trí của từng thành phần, nên đổi chỗ hai thành phần thường tạo ra một đối tượng khác. Đây là nền tảng để định nghĩa quan hệ, hàm nhiều đối số, tọa độ, bảng dữ liệu và nhiều cấu trúc rời rạc trong khoa học máy tính.

## 1. Cặp có thứ tự

Một **cặp có thứ tự** (ordered pair) là cấu trúc gồm hai thành phần được đặt ở hai vị trí xác định, thường viết \((a,b)\). Thành phần thứ nhất là \(a\), thành phần thứ hai là \(b\).

Hai cặp có thứ tự bằng nhau khi và chỉ khi các thành phần tương ứng bằng nhau:

\[
(a,b)=(c,d)\iff (a=c)\land(b=d).
\]

Thứ tự thành phần có ý nghĩa. Nói chung:

\[
(a,b)\ne(b,a)\quad\text{khi }a\ne b.
\]

Ví dụ, tọa độ \((2,5)\) biểu thị điểm có hoành độ 2 và tung độ 5. Cặp \((5,2)\) biểu thị một điểm khác. Tương tự, cặp (người gửi, người nhận) trong một thông điệp không thể đổi chỗ tùy ý vì vai trò của hai vị trí khác nhau.

Một cặp có thứ tự cho phép hai thành phần trùng nhau. Chẳng hạn \((3,3)\) là một cặp hợp lệ; không có yêu cầu hai thành phần phải khác nhau.

## 2. Định nghĩa tích Descartes

Cho hai tập hợp \(A\) và \(B\). **Tích Descartes** của \(A\) và \(B\), ký hiệu \(A\times B\), là tập hợp tất cả các cặp có thứ tự mà thành phần thứ nhất thuộc \(A\), thành phần thứ hai thuộc \(B\):

\[
A\times B=\{(a,b)\mid a\in A\land b\in B\}.
\]

Nói cách khác, để tạo một phần tử của \(A\times B\):

1. Chọn một phần tử \(a\) từ \(A\).
2. Chọn một phần tử \(b\) từ \(B\).
3. Ghép chúng theo thứ tự thành cặp \((a,b)\).

**Ví dụ.** Cho:

\[
A=\{1,2\},\qquad B=\{x,y,z\}.
\]

Khi đó:

\[
A\times B=
\{(1,x),(1,y),(1,z),(2,x),(2,y),(2,z)\}.
\]

Có 2 cách chọn thành phần thứ nhất và 3 cách chọn thành phần thứ hai, nên có 6 cặp.

Ta có thể biểu diễn quá trình tạo cặp bằng bảng:

| \(A\backslash B\) | \(x\) | \(y\) | \(z\) |
|---|---|---|---|
| \(1\) | \((1,x)\) | \((1,y)\) | \((1,z)\) |
| \(2\) | \((2,x)\) | \((2,y)\) | \((2,z)\) |

Mỗi ô trong bảng tương ứng với đúng một cặp có thứ tự. Tích Descartes là tập hợp các ô được tạo ra, không phải phép nhân các giá trị trong hai tập.

## 3. Vì sao thứ tự của hai tập quan trọng?

Đổi thứ tự hai tập sẽ đổi vị trí của các thành phần:

\[
A\times B=\{(a,b)\mid a\in A,b\in B\},
\]

\[
B\times A=\{(b,a)\mid b\in B,a\in A\}.
\]

Với \(A=\{1,2\}\) và \(B=\{x,y\}\):

\[
A\times B=\{(1,x),(1,y),(2,x),(2,y)\},
\]

\[
B\times A=\{(x,1),(x,2),(y,1),(y,2)\}.
\]

Hai tập này nói chung không bằng nhau vì các cặp có thứ tự khác nhau. Tuy nhiên, có một phép tương ứng một-một tự nhiên giữa chúng:

\[
f:A\times B\rightarrow B\times A,\qquad f(a,b)=(b,a).
\]

Phép đổi chỗ này là song ánh, nên hai tích có cùng số phần tử khi \(A,B\) hữu hạn, dù các phần tử của hai tập không nhất thiết giống nhau.

Trường hợp đặc biệt, nếu \(A=B\), ta có \(A\times A\). Khi đó:

\[
A\times A=\{(a,b)\mid a,b\in A\}.
\]

Ngay cả khi hai tập thành phần giống nhau, cặp \((a,b)\) vẫn có thứ tự. Nếu \(a\ne b\), cặp \((a,b)\) và \((b,a)\) là hai phần tử khác nhau của \(A\times A\).

## 4. Tính chất cơ bản của tích Descartes

### 4.1. Tích với tập rỗng

Nếu một trong hai tập rỗng thì không thể chọn đủ hai thành phần để tạo cặp:

\[
A\times\varnothing=\varnothing,\qquad
\varnothing\times A=\varnothing.
\]

Điều này đúng kể cả khi tập còn lại không rỗng.

### 4.2. Tính chất phân phối với hợp và giao

Với các tập \(A,B,C\):

\[
(A\cup B)\times C
=(A\times C)\cup(B\times C),
\]

\[
(A\cap B)\times C
=(A\times C)\cap(B\times C).
\]

Tương tự, có thể áp dụng các đẳng thức theo thành phần thứ hai:

\[
A\times(B\cup C)
=(A\times B)\cup(A\times C).
\]

Ví dụ, nếu một người dùng có thể thuộc nhóm nhân viên \(E\) hoặc nhóm quản trị \(M\), thì các cặp (người dùng, quyền) tạo từ \(E\cup M\) chính là hợp của các cặp tạo từ từng nhóm.

### 4.3. Tích không giao hoán

Phép hợp và giao có tính giao hoán, nhưng tích Descartes nói chung không có:

\[
A\times B\ne B\times A.
\]

Đừng nhầm việc hai tập có cùng lực lượng với việc chúng bằng nhau. Với hai tập hữu hạn, \(|A\times B|=|B\times A|\), nhưng điều đó chỉ nói số lượng phần tử bằng nhau.

### 4.4. Tích của ba tập

Với ba tập \(A,B,C\), ta có thể ghép lần lượt để tạo các bộ ba:

\[
A\times B\times C
=\{(a,b,c)\mid a\in A,b\in B,c\in C\}.
\]

Trong cách viết thông dụng, \((a,b,c)\) là bộ ba có thứ tự. Nếu định nghĩa tích nhị phân theo cặp lồng nhau, \((A\times B)\times C\) chứa các phần tử dạng \(((a,b),c)\), còn \(A\times(B\times C)\) chứa các phần tử dạng \((a,(b,c))\). Hai cách nhóm này có một song ánh tự nhiên, nhưng không nhất thiết là cùng một tập theo cách mã hóa cặp có thứ tự đã chọn.

## 5. Bộ có thứ tự nhiều thành phần

Một **bộ \(n\) thành phần có thứ tự** (ordered \(n\)-tuple) là dãy hữu hạn:

\[
(a_1,a_2,\ldots,a_n),
\]

trong đó mỗi thành phần có một vị trí xác định. Hai bộ \(n\) thành phần bằng nhau khi tất cả các thành phần tương ứng bằng nhau:

\[
(a_1,\ldots,a_n)=(b_1,\ldots,b_n)
\iff
\forall i\in\{1,\ldots,n\},\ a_i=b_i.
\]

Ví dụ, bộ \((2026,\text{vi},\text{active})\) có thể biểu diễn ba trường (năm, ngôn ngữ, trạng thái) của một cấu hình. Đổi thành \((\text{vi},2026,\text{active})\) làm thay đổi ý nghĩa của các vị trí.

Nếu các thành phần lần lượt thuộc \(A_1,A_2,\ldots,A_n\), tích Descartes tổng quát là:

\[
A_1\times A_2\times\cdots\times A_n
=\{(a_1,\ldots,a_n)\mid a_i\in A_i\text{ với mọi }i\}.
\]

Mỗi bộ có đúng \(n\) vị trí. Các tập thành phần không bắt buộc phải khác nhau; một tập có thể xuất hiện ở nhiều vị trí.

## 6. Lũy thừa Descartes

Khi mọi thành phần đều lấy từ cùng một tập \(A\), ta dùng **lũy thừa Descartes**:

\[
A^n=\underbrace{A\times A\times\cdots\times A}_{n\text{ lần}}
=\{(a_1,\ldots,a_n)\mid a_i\in A\}.
\]

Ví dụ, nếu \(A=\{0,1\}\), thì:

\[
A^2=\{(0,0),(0,1),(1,0),(1,1)\}.
\]

Các bộ hai thành phần này cũng có thể xem là các chuỗi nhị phân độ dài 2. Tương tự, \(A^3\) chứa các bộ ba và nếu \(A=\{0,1\}\), có 8 chuỗi nhị phân độ dài 3.

Theo quy ước thường dùng, \(A^0\) là tập chỉ chứa bộ rỗng:

\[
A^0=\{()\}.
\]

Quy ước này giúp công thức đếm và định nghĩa đệ quy nhất quán. Nếu \(A=\varnothing\) và \(n>0\), thì \(A^n=\varnothing\); còn \(A^0\) vẫn chứa bộ rỗng.

## 7. Lực lượng của tích Descartes

Với hai tập hữu hạn \(A,B\), số phần tử của tích Descartes bằng tích số phần tử của từng tập:

\[
|A\times B|=|A|\cdot|B|.
\]

Lý do: với mỗi phần tử \(a\in A\), có đúng \(|B|\) cách chọn thành phần thứ hai. Có \(|A|\) lựa chọn cho thành phần đầu, nên tổng số cặp là \(|A|\cdot|B|\).

Với \(n\) tập hữu hạn:

\[
|A_1\times\cdots\times A_n|
=\prod_{i=1}^{n}|A_i|.
\]

Nếu mọi thành phần cùng thuộc \(A\), ta có:

\[
|A^n|=|A|^n.
\]

**Ví dụ.** Một mã gồm 4 ký tự, mỗi ký tự được chọn từ 10 chữ số và các vị trí được phép lặp. Số mã có thể có là:

\[
10^4=10000.
\]

Nếu không cho phép lặp, không còn là toàn bộ \(A^4\); số cách chọn phụ thuộc vào việc các vị trí phải nhận giá trị khác nhau. Với 4 vị trí phân biệt lấy từ 10 chữ số, số bộ là \(10\cdot9\cdot8\cdot7\).

## 8. Tích Descartes và quan hệ

Một quan hệ hai ngôi từ tập \(A\) đến tập \(B\) là một tập con của tích Descartes:

\[
R\subseteq A\times B.
\]

Mỗi cặp \((a,b)\in R\) cho biết đối tượng \(a\) có quan hệ \(R\) với đối tượng \(b\).

**Ví dụ.** Cho \(A=\{1,2,3\}\), \(B=\{a,b\}\), và:

\[
R=\{(1,a),(2,a),(2,b)\}.
\]

Ta có \(R\subseteq A\times B\). Không phải mọi cặp trong tích đều thuộc quan hệ; tích Descartes cung cấp tất cả cặp có thể, còn quan hệ chọn ra những cặp thỏa mãn điều kiện.

Nếu \(A=B\), quan hệ \(R\subseteq A\times A\) được gọi là quan hệ trên \(A\). Các tính chất như phản xạ, đối xứng, phản đối xứng và bắc cầu được định nghĩa bằng cách xét các cặp hoặc bộ phần tử trong tích này.

Một hàm \(f:A\rightarrow B\) cũng có thể biểu diễn bằng tập các cặp:

\[
\{(a,f(a))\mid a\in A\}\subseteq A\times B.
\]

Khác với một quan hệ bất kỳ, mỗi phần tử \(a\in A\) phải xuất hiện với đúng một giá trị đầu ra trong \(B\). Vì vậy, tích Descartes là không gian chứa các cặp đầu vào–đầu ra có thể có; điều kiện hàm chọn đúng một đầu ra cho mỗi đầu vào.

## 9. Ứng dụng trong khoa học máy tính

### 9.1. Tọa độ và không gian trạng thái

Mặt phẳng tọa độ có thể mô hình hóa bằng \(\mathbb R\times\mathbb R=\mathbb R^2\). Mỗi điểm là một cặp \((x,y)\) với hai tọa độ thực. Không gian ba chiều tương ứng với \(\mathbb R^3\).

Trong một hệ thống, trạng thái có thể gồm nhiều thành phần, ví dụ:

\[
State=UserId\times SessionId\times Status.
\]

Mỗi trạng thái là một bộ có thứ tự; vị trí thứ nhất luôn là mã người dùng, vị trí thứ hai là mã phiên, vị trí thứ ba là trạng thái.

### 9.2. Bảng dữ liệu và khóa ghép

Một bảng dữ liệu có thể được xem là tập con của tích các miền giá trị của từng cột:

\[
Rows\subseteq UserId\times ProductId\times Quantity.
\]

Mỗi hàng là một bộ ba (người dùng, sản phẩm, số lượng). Nếu khóa chính là cặp (người dùng, sản phẩm), điều kiện duy nhất có thể diễn đạt rằng hai hàng có cùng hai thành phần khóa thì phải là cùng một hàng.

### 9.3. Đồ thị có hướng

Với tập đỉnh \(V\), tập cạnh có hướng là một quan hệ:

\[
E\subseteq V\times V.
\]

Cạnh \((u,v)\) biểu thị một cung từ \(u\) đến \(v\). Nói chung, \((u,v)\) và \((v,u)\) là hai cung khác nhau. Đồ thị vô hướng có thể được mô hình hóa bằng quan hệ đối xứng hoặc bằng các cạnh không thứ tự tùy cách biểu diễn.

### 9.4. Vòng lặp lồng nhau

Khi duyệt mọi cặp chỉ số trong hai khoảng, chương trình đang duyệt một tích Descartes:

~~~text
for i in 0 .. m-1:
    for j in 0 .. n-1:
        process(i, j)
~~~

Các cặp được xử lý chính là:

\[
\{(i,j)\mid 0\le i<m,\ 0\le j<n\}.
\]

Nếu mỗi lần xử lý tốn thời gian hằng số, số lần gọi process là \(mn\), nên phần công việc này có độ phức tạp \(\Theta(mn)\) khi \(m,n\) cùng tăng và cả hai đều dương.

Nếu chỉ xử lý các cặp có \(i<j\), ta không duyệt toàn bộ tích \(A\times A\), mà chỉ duyệt một tập con của nó. Với \(n\) chỉ số, số cặp như vậy là \(n(n-1)/2\).

## 10. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách kiểm tra |
|---|---|---|
| Cho rằng \(A\times B=B\times A\) | Cặp có thứ tự nên đổi vị trí thành phần làm đổi đối tượng | Viết ra một cặp ở mỗi tích và so sánh |
| Nhầm tích Descartes với phép nhân số | Tích Descartes tạo tập các cặp hoặc bộ | Dùng định nghĩa \(\{(a,b)\mid a\in A,b\in B\}\) |
| Nghĩ các thành phần phải khác nhau | Cặp \((a,a)\) hoàn toàn hợp lệ nếu \(a\) thuộc cả hai tập | Kiểm tra định nghĩa, không tự thêm điều kiện khác nhau |
| Nghĩ mọi cặp trong tích là quan hệ | Quan hệ chỉ là một tập con của tích | Kiểm tra điều kiện để một cặp thuộc quan hệ |
| Nhầm số phần tử với các phần tử của tích | Công thức lực lượng chỉ đếm số cặp | Liệt kê các cặp trước khi tính số lượng |
| Bỏ qua trường hợp tập rỗng | Không có cách chọn đủ thành phần | Dùng \(A\times\varnothing=\varnothing\) |
| Xem các cách nhóm bộ ba là cùng một tập một cách máy móc | Cặp lồng nhau có cấu trúc khác nhau | Viết rõ \(((a,b),c)\) và \((a,(b,c))\) |

## 11. Bài tập tự kiểm tra

**Câu 1.** Cho \(A=\{1,2\}\), \(B=\{a,b,c\}\). Hãy liệt kê \(A\times B\) và \(B\times A\). Hai tập có bằng nhau không?

**Câu 2.** Nếu \(|A|=4\) và \(|B|=7\), có bao nhiêu phần tử trong \(A\times B\)?

**Câu 3.** Với \(A=\{0,1\}\), hãy liệt kê \(A^3\) và cho biết số phần tử.

**Câu 4.** Cho \(A=\{1,2,3\}\), \(B=\{x,y\}\) và \(R=\{(1,x),(3,y)\}\). Vì sao \(R\) là quan hệ từ \(A\) đến \(B\)?

**Câu 5.** Một đồ thị có 5 đỉnh. Có bao nhiêu cặp có thứ tự có thể có trong \(V\times V\), kể cả các cặp dạng \((v,v)\)?

**Câu 6.** Phân biệt \((A\times B)\times C\) với \(A\times(B\times C)\) và nêu phép tương ứng tự nhiên giữa chúng.

### Gợi ý đáp án

1. \(A\times B=\{(1,a),(1,b),(1,c),(2,a),(2,b),(2,c)\}\); \(B\times A=\{(a,1),(a,2),(b,1),(b,2),(c,1),(c,2)\}\). Hai tập nói chung không bằng nhau.
2. \(4\cdot7=28\).
3. \(A^3=\{(0,0,0),(0,0,1),(0,1,0),(0,1,1),(1,0,0),(1,0,1),(1,1,0),(1,1,1)\}\), có \(2^3=8\) phần tử.
4. Vì mọi cặp của \(R\) đều có thành phần thứ nhất thuộc \(A\) và thành phần thứ hai thuộc \(B\), nên \(R\subseteq A\times B\).
5. \(5^2=25\) cặp.
6. Phần tử của tích thứ nhất có dạng \(((a,b),c)\), phần tử của tích thứ hai có dạng \((a,(b,c))\). Song ánh tự nhiên gửi \(((a,b),c)\) thành \((a,(b,c))\).

## Kết luận

Tích Descartes \(A\times B\) là tập các cặp có thứ tự với thành phần đầu thuộc \(A\) và thành phần sau thuộc \(B\). Bộ có thứ tự tổng quát hóa ý tưởng này cho nhiều thành phần, còn lũy thừa Descartes mô tả các bộ mà mọi vị trí đều lấy từ cùng một tập. Các cấu trúc đó giúp biểu diễn quan hệ, hàm, tọa độ, bản ghi, cạnh đồ thị và không gian trạng thái. Khi sử dụng, cần giữ đúng thứ tự thành phần, phân biệt tích với quan hệ là tập con của tích, và áp dụng công thức lực lượng đúng theo số cách chọn từng thành phần.
