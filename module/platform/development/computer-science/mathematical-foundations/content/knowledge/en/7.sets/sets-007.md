# Tích Descartes và bộ có thứ tự

Một tài khoản có thể được mô tả bằng vai trò và trạng thái. Một ô trong bảng được xác định bằng hàng và cột. Một quyền truy cập gắn một người dùng với một tài liệu. Trong các mô hình này, chỉ biết các giá trị xuất hiện là chưa đủ: cần biết mỗi giá trị nằm ở vị trí nào.

Bài học thuộc chương **Tập hợp**, trong nền tảng toán học cho khoa học máy tính. Ta sẽ xây dựng cặp có thứ tự, bộ nhiều thành phần và tích Descartes, sau đó dùng chúng để mô hình hóa quan hệ, dữ liệu và không gian trạng thái. Các định nghĩa cũng giúp đếm số trường hợp và hiểu quy mô đầu ra của thuật toán liệt kê tổ hợp.

## 1. Cặp có thứ tự khác với tập hai phần tử

Một **cặp có thứ tự** gồm hai thành phần, viết:

\[
(a,b).
\]

Ở đây \(a\) là thành phần thứ nhất, \(b\) là thành phần thứ hai. Quy tắc bằng nhau là:

\[
(a,b)=(c,d)
\iff
(a=c\land b=d).
\]

Vị trí là một phần của cấu trúc.

Ví dụ:

\[
(1,2)\ne(2,1),
\]

vì thành phần thứ nhất của hai cặp khác nhau. Trong khi đó:

\[
\{1,2\}=\{2,1\},
\]

vì tập hợp không phụ thuộc thứ tự liệt kê.

### 1.1. Thành phần có thể lặp

Cặp \((a,a)\) hoàn toàn hợp lệ. Nó có hai vị trí, dù hai vị trí chứa cùng một giá trị.

Ngược lại:

\[
\{a,a\}=\{a\}.
\]

Tập không đếm số lần xuất hiện, còn cặp ghi nhận các vị trí. Không nên dùng tập \(\{a,b\}\) để thay cho cặp \((a,b)\) khi vai trò hai thành phần khác nhau.

### 1.2. Vai trò thành phần trong mô hình dữ liệu

Cặp:

\[
(\text{người gửi},\text{người nhận})
\]

có ý nghĩa khác cặp đảo lại. Một giao dịch từ An đến Bình không tự là giao dịch từ Bình đến An.

Tương tự, tọa độ \((hàng,cột)\) cần được giữ đúng thứ tự. Đổi vị trí thường chỉ một đối tượng khác.

## 2. Tích Descartes của hai tập

Cho hai tập \(A\) và \(B\). **Tích Descartes** của \(A\) với \(B\), ký hiệu \(A\times B\), là tập tất cả các cặp có thứ tự có thành phần thứ nhất thuộc \(A\) và thành phần thứ hai thuộc \(B\):

\[
\boxed{A\times B=\{(a,b)\mid a\in A\land b\in B\}.}
\]

Do đó:

\[
(a,b)\in A\times B
\iff
(a\in A\land b\in B).
\]

Tích Descartes chứa **mọi** cách chọn một phần tử từ tập thứ nhất và một phần tử từ tập thứ hai. Chưa có ràng buộc bổ sung giữa hai lựa chọn.

### Ví dụ liệt kê

Cho:

\[
A=\{1,2\},
\qquad
B=\{x,y\}.
\]

Khi đó:

\[
A\times B=
\{(1,x),(1,y),(2,x),(2,y)\}.
\]

Có thể nhìn bằng bảng:

| Thành phần từ \(A\) | Ghép với \(x\) | Ghép với \(y\) |
|---|---|---|
| \(1\) | \((1,x)\) | \((1,y)\) |
| \(2\) | \((2,x)\) | \((2,y)\) |

Mỗi ô cho một cặp. Thứ tự viết các cặp trong tập kết quả không quan trọng; thứ tự hai thành phần bên trong mỗi cặp lại quan trọng.

## 3. Kiểm tra phần tử và phân biệt với các phép toán khác

Vẫn với \(A=\{1,2\}\), \(B=\{x,y\}\):

- \((1,x)\in A\times B\).
- \((x,1)\notin A\times B\), vì \(x\notin A\) và \(1\notin B\).
- \((1,1)\notin A\times B\), vì thành phần thứ hai không thuộc \(B\).
- \(1\notin A\times B\), vì phần tử của tích là các cặp, không phải các thành phần đơn lẻ trong ví dụ này.

Tích không phải hợp hoặc giao:

\[
A\cup B=\{1,2,x,y\},
\]

\[
A\cap B=\varnothing,
\]

nhưng:

\[
A\times B=\{(1,x),(1,y),(2,x),(2,y)\}\ne\varnothing.
\]

Hai tập không có phần tử chung vẫn có thể tạo một tích không rỗng. Tích ghép các lựa chọn, không tìm các giá trị chung.

## 4. Thứ tự các thừa số và phép đổi tọa độ

Nói chung:

\[
A\times B\ne B\times A.
\]

Trong ví dụ trên:

\[
B\times A=\{(x,1),(x,2),(y,1),(y,2)\},
\]

khác với \(A\times B\).

Tuy nhiên, không được hiểu rằng hai tích luôn khác nhau. Nếu \(A=B\), hiển nhiên chúng bằng nhau. Nếu một thừa số rỗng, cả hai tích cũng rỗng.

Có một phép ghép tự nhiên:

\[
\tau:A\times B\to B\times A,
\qquad
\tau(a,b)=(b,a).
\]

Áp dụng phép đổi tọa độ hai lần trả về cặp ban đầu. Vì vậy, hai tích có một tương ứng một–một, dù không nhất thiết là cùng một tập.

Đây là sự khác biệt giữa **bằng nhau** và **có thể chuyển đổi tương ứng**. Trong mô hình dữ liệu, việc có thể đổi thứ tự trường không có nghĩa thứ tự trường ban đầu không mang ý nghĩa.

## 5. Tích với tập rỗng và tập một phần tử

### 5.1. Một thừa số rỗng làm tích rỗng

Với mọi tập \(A\):

\[
A\times\varnothing=\varnothing,
\]

\[
\varnothing\times A=\varnothing.
\]

Một cặp thuộc \(A\times\varnothing\) phải có thành phần thứ hai thuộc tập rỗng, điều không thể xảy ra.

Ngược lại, nếu \(A\) và \(B\) đều không rỗng, chọn \(a\in A\), \(b\in B\). Khi ấy \((a,b)\in A\times B\). Do đó:

\[
A\times B=\varnothing
\iff
A=\varnothing\lor B=\varnothing.
\]

### 5.2. Tích hai tập một phần tử

\[
\{a\}\times\{b\}=\{(a,b)\}.
\]

Tập kết quả có **một phần tử**, và phần tử ấy là một cặp có hai thành phần. Không được kết luận nó có hai phần tử chỉ vì cặp bên trong có hai vị trí.

### 5.3. Tập rỗng và tập chứa tập rỗng

\[
\{\varnothing\}\times\{0\}
=\{(\varnothing,0)\},
\]

không rỗng, vì \(\{\varnothing\}\) có một phần tử.

Trong khi đó:

\[
\varnothing\times\{0\}=\varnothing.
\]

Một lần nữa, phải phân biệt một tập không có phần tử với một tập có phần tử là tập rỗng.

## 6. Số phần tử của tích hữu hạn

Nếu \(A,B\) hữu hạn, \(|A|=m\), \(|B|=n\), thì:

\[
\boxed{|A\times B|=mn.}
\]

Với mỗi trong \(m\) lựa chọn thành phần đầu, có đúng \(n\) lựa chọn thành phần sau. Các cặp ứng với hai thành phần đầu khác nhau không trùng nhau theo quy tắc bằng nhau của cặp.

Ví dụ, một hệ thống có:

- \(3\) vai trò.
- \(4\) trạng thái tài khoản.

Không gian tất cả cặp vai trò–trạng thái có:

\[
3\cdot4=12
\]

phần tử, trước khi áp dụng các ràng buộc nghiệp vụ.

Công thức cũng đúng khi một tập rỗng: một trong \(m,n\) bằng \(0\), nên tích bằng \(0\).

### 6.1. Bình phương Descartes

Ký hiệu:

\[
A^2=A\times A.
\]

Nếu \(|A|=n\), thì \(|A^2|=n^2\). Ký hiệu ở đây chỉ tập các cặp, không phải tập chứa bình phương số học của từng phần tử.

Tích \(A^2\) có các cặp đường chéo:

\[
(a,a)\qquad(a\in A).
\]

Nếu chỉ muốn hai thành phần khác nhau, phải thêm điều kiện:

\[
D=\{(a,b)\in A^2\mid a\ne b\}.
\]

Với \(A\) hữu hạn có \(n\) phần tử:

\[
|D|=n(n-1).
\]

Cặp \((a,b)\) và \((b,a)\) vẫn là hai lựa chọn khác nhau khi \(a\ne b\). Bài toán chọn một nhóm hai người không phân vai khác với bài toán chọn hai người cho hai vị trí có thứ tự.

## 7. Bộ có thứ tự nhiều thành phần

Một **bộ \(k\) thành phần có thứ tự** được viết:

\[
(a_1,a_2,\ldots,a_k).
\]

Hai bộ bằng nhau khi có cùng số vị trí và các thành phần tương ứng bằng nhau:

\[
(a_1,\ldots,a_k)=(b_1,\ldots,b_k)
\iff
\forall i\in\{1,\ldots,k\},\ a_i=b_i.
\]

Với các tập \(A_1,\ldots,A_k\), tích nhiều tập là:

\[
A_1\times\cdots\times A_k
=\{(a_1,\ldots,a_k)\mid a_i\in A_i\text{ với mọi }i\}.
\]

Ví dụ, một cấu hình có thể là:

\[
(\text{môi trường},\text{khu vực},\text{vai trò}).
\]

Nếu ba miền lựa chọn lần lượt có \(2,3,4\) phần tử, không gian đầy đủ có:

\[
2\cdot3\cdot4=24
\]

bộ.

Với \(k\ge1\), nếu một tập thành phần rỗng thì không có bộ hoàn chỉnh nào, nên toàn bộ tích rỗng.

### 7.1. Các thành phần có thể thuộc các loại khác nhau

Bộ:

\[
(\text{An},25,\text{Đang hoạt động})
\]

có thể lấy thành phần từ tập tên, tập tuổi hợp lệ và tập trạng thái. Một bộ có thứ tự không yêu cầu mọi vị trí có cùng loại giá trị.

Thứ tự vị trí cần được thống nhất. Nếu đổi thứ tự, phải cập nhật cách đọc và miền tương ứng của từng trường.

## 8. Bộ phẳng và các cặp lồng nhau

Hai biểu thức:

\[
(A\times B)\times C
\]

và:

\[
A\times(B\times C)
\]

có cấu trúc phần tử khác nhau:

\[
((a,b),c)
\qquad\text{và}\qquad
(a,(b,c)).
\]

Chúng không được tự đồng nhất theo quy tắc bằng nhau của các bộ. Trong biểu thức đầu, thành phần thứ nhất là một cặp; trong biểu thức sau, thành phần thứ hai là một cặp.

Ví dụ:

\[
(\{1\}\times\{2\})\times\{3\}
=\{((1,2),3)\},
\]

\[
\{1\}\times(\{2\}\times\{3\})
=\{(1,(2,3))\}.
\]

Có một tương ứng tự nhiên:

\[
((a,b),c)\longleftrightarrow(a,(b,c)),
\]

và cả hai dạng có thể được chuyển thành bộ ba phẳng \((a,b,c)\).

Khi viết \(A\times B\times C\) trong bài này, ta dùng quy ước đó là tập các bộ ba phẳng. Quy ước giúp viết gọn nhưng không xóa sự khác biệt cấu trúc giữa các kiểu dữ liệu lồng nhau.

## 9. Một số đẳng thức với tích Descartes

### 9.1. Phân phối qua hợp

\[
A\times(B\cup C)
=(A\times B)\cup(A\times C).
\]

Để kiểm tra, xét điều kiện thành viên của một cặp \((a,b)\):

\[
\begin{aligned}
(a,b)\in A\times(B\cup C)
&\iff a\in A\land(b\in B\lor b\in C)\\
&\iff (a\in A\land b\in B)\lor(a\in A\land b\in C)\\
&\iff (a,b)\in(A\times B)\cup(A\times C).
\end{aligned}
\]

Tương tự:

\[
(A\cup B)\times C
=(A\times C)\cup(B\times C).
\]

### 9.2. Tích với giao và hiệu

Với cùng thừa số đầu:

\[
A\times(B\cap C)
=(A\times B)\cap(A\times C),
\]

\[
A\times(B\setminus C)
=(A\times B)\setminus(A\times C).
\]

Các công thức được chứng minh bằng cách chuyển điều kiện thuộc mỗi vế thành một công thức logic cho hai tọa độ.

### 9.3. Bao hàm theo từng thành phần

Nếu:

\[
A\subseteq C,
\qquad B\subseteq D,
\]

thì:

\[
A\times B\subseteq C\times D.
\]

Thật vậy, một cặp có tọa độ thuộc \(A,B\) cũng có tọa độ thuộc \(C,D\).

Không được đảo chiều kết luận mà bỏ qua trường hợp rỗng. Nếu \(B=\varnothing\), tích \(A\times B\) rỗng bất kể \(A\) là gì; quan hệ bao hàm của tích lúc ấy không cho thông tin về mọi phần tử của \(A\).

## 10. Tích là không gian khả năng, quan hệ là tập các cặp được chọn

Cho \(U\) là tập người dùng và \(F\) là tập tệp. Tích:

\[
U\times F
\]

chứa mọi cặp người dùng–tệp có thể xét.

Một quan hệ quyền đọc có thể là:

\[
R=\{(u,f)\in U\times F\mid u\text{ được phép đọc }f\}.
\]

Khi đó:

\[
R\subseteq U\times F.
\]

Không phải mọi người dùng đều được đọc mọi tệp, nên thông thường cần lọc tích bằng một điều kiện.

Ví dụ:

\[
U=\{\text{An},\text{Bình}\},
\qquad
F=\{f_1,f_2\},
\]

nhưng:

\[
R=\{(\text{An},f_1),(\text{An},f_2),(\text{Bình},f_2)\}.
\]

Tích có bốn cặp, quan hệ chỉ chọn ba cặp.

Một hàm \(f:A\to B\) cũng có thể được mô tả bằng đồ thị:

\[
G_f=\{(a,f(a))\mid a\in A\}\subseteq A\times B.
\]

Đặc điểm riêng là mỗi \(a\in A\) xuất hiện với đúng một giá trị đầu ra trong đồ thị. Một tập cặp bất kỳ chưa chắc đáp ứng điều kiện của hàm.

## 11. Ứng dụng vào không gian trạng thái và kiểm tra dữ liệu

Giả sử một tài khoản được mô tả bởi:

\[
Roles=\{\text{Guest},\text{Member},\text{Admin}\},
\]

\[
States=\{\text{Active},\text{Disabled}\}.
\]

Không gian cấu hình đầy đủ:

\[
Roles\times States
\]

có \(3\cdot2=6\) phần tử.

Nếu cần thêm lựa chọn vùng từ tập \(Regions\) có \(4\) phần tử, không gian đầy đủ trở thành:

\[
Roles\times States\times Regions,
\]

có \(3\cdot2\cdot4=24\) bộ.

Các ràng buộc nghiệp vụ tạo một tập con của không gian này. Ví dụ, một số vai trò có thể không được sử dụng ở một vùng nhất định. Khi đếm cấu hình hợp lệ, không thể tiếp tục dùng tích số lượng mà bỏ qua sự phụ thuộc giữa các lựa chọn.

Tích Descartes do đó thường là điểm xuất phát của mô hình, rồi điều kiện hợp lệ xác định những bộ thực sự được phép.

## 12. Liệt kê tích bằng hai vòng lặp

Với các tập hữu hạn:

```text
function enumerate_product(A, B):
    for each a in A:
        for each b in B:
            output (a, b)
```

Mỗi phần tử của \(A\) được ghép với từng phần tử của \(B\), đúng theo định nghĩa tích.

Nếu \(|A|=100\), \(|B|=200\), thuật toán tạo:

\[
100\cdot200=20000
\]

cặp. Kích thước đầu ra đã bằng tích số lượng hai tập. Với hai tập không rỗng và chi phí xuất mỗi cặp là hằng số, số lượt tạo cặp tăng theo \(|A||B|\).

Một thứ tự liệt kê có thể xuất hiện do cách duyệt hai vòng lặp, nhưng tập tích toán học không có thứ tự giữa các cặp. Điều quan trọng là mọi cặp được tạo với đúng thứ tự tọa độ.

Nếu dùng danh sách có giá trị lặp để thay cho các tập, việc duyệt có thể xuất cùng một cặp nhiều lần. Khi đó kết quả liệt kê có số lần xuất hiện, còn tập Descartes chỉ giữ các cặp phân biệt. Cần xác định rõ kiểu dữ liệu đang được mô hình hóa.

## 13. Những nhầm lẫn thường gặp

### 13.1. Nhầm cặp với tập

\((a,b)\) giữ vị trí; \(\{a,b\}\) không giữ vị trí. Quy tắc bằng nhau khác nhau.

### 13.2. Cho rằng mọi cặp phải có hai thành phần khác nhau

\((a,a)\) được phép trong \(A\times A\). Muốn loại nó phải thêm điều kiện \(a\ne b\).

### 13.3. Cho rằng A × B và B × A luôn bằng nhau vì có cùng số phần tử

Cùng số phần tử không có nghĩa cùng phần tử. Phép đổi tọa độ cho một tương ứng, nhưng các cặp có thứ tự có thể khác nhau.

### 13.4. Quên thừa số rỗng

Một bộ đầy đủ cần một lựa chọn cho mỗi vị trí. Nếu có vị trí không có giá trị nào để chọn, tích với ít nhất một thừa số sẽ rỗng.

### 13.5. Nhầm tích đầy đủ với các cấu hình hợp lệ

Tích chứa mọi cách ghép độc lập. Điều kiện giữa các trường phải được biểu diễn bằng một tập con.

### 13.6. Bỏ cấu trúc lồng nhau

\(((a,b),c)\), \((a,(b,c))\) và \((a,b,c)\) có thể chuyển đổi tự nhiên, nhưng không nên đồng nhất các kiểu cấu trúc mà không nêu quy ước.

## 14. Bài tập có lời giải

### Bài 1: Liệt kê tích

Cho \(A=\{0,1\}\), \(B=\{a\}\). Tính \(A\times B\) và \(B\times A\).

**Lời giải:**

\[
A\times B=\{(0,a),(1,a)\},
\]

\[
B\times A=\{(a,0),(a,1)\}.
\]

Hai tập có cùng hai phần tử theo số lượng nhưng chứa các cặp khác nhau.

### Bài 2: Trường hợp rỗng

Tính \(\{1,2\}\times\varnothing\) và \(\{\varnothing\}\times\{1\}\).

**Lời giải:** tích thứ nhất là \(\varnothing\); tích thứ hai là \(\{(\varnothing,1)\}\), có đúng một phần tử.

### Bài 3: Bình phương Descartes

Cho \(A=\{1,2\}\). Liệt kê \(A^2\), rồi chọn các cặp có hai thành phần khác nhau.

**Lời giải:**

\[
A^2=\{(1,1),(1,2),(2,1),(2,2)\}.
\]

Các cặp có hai thành phần khác nhau là \((1,2)\), \((2,1)\). Hai cặp đường chéo bị loại bởi điều kiện bổ sung.

### Bài 4: Đếm bộ cấu hình

Có \(2\) môi trường, \(3\) vùng và \(5\) mức dịch vụ. Nếu mọi cách kết hợp đều được phép, có bao nhiêu bộ cấu hình?

**Lời giải:** \(2\cdot3\cdot5=30\). Nếu có ràng buộc cấm một số tổ hợp, cần đếm tập con hợp lệ thay vì dùng ngay toàn bộ tích.

### Bài 5: Điều kiện thành viên

Với \(R\subseteq Users\times Files\), cặp \((u,f)\) thuộc tích có đủ để kết luận \((u,f)\in R\) không?

**Lời giải:** không. Thuộc tích chỉ bảo đảm \(u\) là người dùng và \(f\) là tệp trong miền. Quan hệ \(R\) còn có điều kiện lựa chọn riêng, chẳng hạn quyền truy cập.

### Bài 6: Cặp lồng nhau

Viết phần tử duy nhất của \((\{a\}\times\{b\})\times\{c\}\) và của \(\{a\}\times(\{b\}\times\{c\})\).

**Lời giải:** lần lượt là \(((a,b),c)\) và \((a,(b,c))\). Cả hai là cặp ở cấp ngoài, nhưng cặp con nằm ở vị trí khác nhau.

### Bài 7: Bác bỏ phép đảo bao hàm

Nếu \(A\times B\subseteq C\times D\), có luôn suy ra \(A\subseteq C\) không?

**Lời giải:** không. Chọn \(A=\{1\}\), \(B=\varnothing\), \(C=\varnothing\), \(D=\{0\}\). Hai tích đều rỗng nên bao hàm đúng, nhưng \(\{1\}\nsubseteq\varnothing\).

### Bài 8: Chứng minh phân phối

Chứng minh \((A\cup B)\times C=(A\times C)\cup(B\times C)\).

**Lời giải:** một cặp \((x,y)\) thuộc vế trái khi và chỉ khi \((x\in A\lor x\in B)\land y\in C\). Phân phối trong logic cho \((x\in A\land y\in C)\lor(x\in B\land y\in C)\), chính là điều kiện thuộc vế phải. Hai tập có cùng các cặp nên bằng nhau.

## 15. Điều cần giữ khi mô hình hóa

Bộ có thứ tự ghi nhận vị trí, còn tích Descartes tập hợp mọi bộ có các thành phần thuộc những miền tương ứng. Đừng nhầm số vị trí trong một bộ với số phần tử của tập chứa bộ ấy, hoặc nhầm toàn bộ không gian khả năng với tập cấu hình hợp lệ.

Khi xây mô hình, hãy ghi rõ ý nghĩa từng tọa độ, miền của nó và các ràng buộc giữa các thành phần. Với tập hữu hạn, tích số lượng cho biết quy mô của không gian đầy đủ và giúp dự đoán số trường hợp một thuật toán liệt kê sẽ phải tạo ra.