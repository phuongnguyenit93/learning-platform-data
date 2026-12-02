# Định thức và ý nghĩa về biến đổi thể tích

Một phép biến đổi tuyến tính có thể kéo giãn, co lại, làm xiên hoặc phản chiếu một hình. Muốn biết diện tích hay thể tích bị thay đổi theo hệ số nào, ta không cần theo dõi riêng mọi điểm của hình: một số được tính từ ma trận đã đủ để trả lời.

Số đó là **định thức**. Giá trị tuyệt đối của định thức đo hệ số thay đổi thể tích đầy chiều; dấu của định thức phân biệt giữ hay đảo định hướng. Khi định thức bằng 0, phép biến đổi làm mất ít nhất một hướng độc lập và ép thể tích đầy chiều về 0.

Trong chương **Ma trận và hệ tuyến tính**, bài học này nối công thức đại số với hình học, điều kiện khả nghịch và cách tính bằng khử hàng. Trọng tâm là phân biệt thể tích, định hướng, độ dài theo từng hướng và độ ổn định của một phép tính số.

## 1. Định thức thuộc về ma trận vuông

Với ma trận thực:

\[
A\in\mathbb R^{n\times n},
\]

định thức là một số thực, ký hiệu:

\[
\boxed{\det A.}
\]

Ký hiệu bảng giữa hai vạch đứng cũng được dùng, nhưng cần phân biệt với giá trị tuyệt đối của một số hoặc những phép đo khác.

Định thức thông thường trong bài chỉ được định nghĩa cho ma trận **vuông**. Ma trận \(3\times2\) có thể biểu diễn một phép biến đổi hữu ích và có các cột độc lập, nhưng không có định thức toàn ma trận theo cùng định nghĩa.

Với \(1\times1\):

\[
\det\begin{pmatrix}a\end{pmatrix}=a.
\]

Với \(2\times2\):

\[
\boxed{
\det\begin{pmatrix}a&b\\c&d\end{pmatrix}=ad-bc.
}
\]

Ví dụ:

\[
\det\begin{pmatrix}2&1\\0&3\end{pmatrix}=6,
\]

\[
\det\begin{pmatrix}1&2\\2&4\end{pmatrix}=0.
\]

Một số phần tử khác 0 không bảo đảm định thức khác 0; quan hệ giữa các hàng và cột mới quyết định.

## 2. Diện tích của hình bình hành từ hai cột

Cho:

\[
A=\begin{pmatrix}a&b\\c&d\end{pmatrix}
=\begin{pmatrix}|&|\\\mathbf u&\mathbf v\\|&|\end{pmatrix},
\]

với:

\[
\mathbf u=(a,c)^T,
\qquad\mathbf v=(b,d)^T.
\]

Hai vectơ làm cạnh tạo một hình bình hành. Trong hệ tọa độ Euclid chuẩn, diện tích hình đó là:

\[
\boxed{\operatorname{Area}=|ad-bc|=|\det A|.}
\]

Để thấy quan hệ với ánh xạ, xét hình vuông đơn vị gồm:

\[
\mathbf x=s\mathbf e_1+t\mathbf e_2,
\qquad0\le s,t\le1.
\]

Sau phép biến đổi \(\mathbf x\mapsto A\mathbf x\):

\[
A\mathbf x=sA\mathbf e_1+tA\mathbf e_2=s\mathbf u+t\mathbf v.
\]

Hai cạnh chuẩn được đưa tới đúng hai cột, nên ảnh của hình vuông là hình bình hành sinh bởi các cột.

### Ví dụ co giãn và làm xiên

Với:

\[
A=\begin{pmatrix}2&1\\0&3\end{pmatrix},
\]

các cạnh là \((2,0)\), \((1,3)\). Cạnh thứ nhất có độ dài 2, chiều cao theo hướng vuông góc với nó là 3, nên diện tích bằng 6.

Thành phần ngang 1 của cột thứ hai làm hình xiên nhưng không đổi chiều cao. Công thức định thức ghi đúng yếu tố đó.

## 3. Dấu của định thức là dấu định hướng

Diện tích hình học không âm. Định thức có thể âm vì nó còn giữ thông tin về **định hướng** của thứ tự các cột so với hệ trục đã chọn.

Trong mặt phẳng:

- \(\det A>0\): cặp ảnh của hai trục giữ định hướng.
- \(\det A<0\): cặp ảnh đảo định hướng.
- \(\det A=0\): hai hướng ảnh phụ thuộc, không còn một hình bình hành có diện tích dương.

Đổi chỗ hai cột giữ cùng hình bình hành nhưng đảo thứ tự định hướng:

\[
\det\begin{pmatrix}b&a\\d&c\end{pmatrix}=-(ad-bc).
\]

### Ba phép biến đổi cần phân biệt

| Phép biến đổi trong mặt phẳng | Ma trận | Định thức |
|---|---|---:|
| Quay \(90^\circ\) | \(\begin{pmatrix}0&-1\\1&0\end{pmatrix}\) | 1 |
| Phản chiếu đổi dấu trục ngang | \(\operatorname{diag}(-1,1)\) | -1 |
| Co giãn cả hai trục gấp 2 | \(2I_2\) | 4 |

Quay và phản chiếu đều giữ diện tích. Chỉ phản chiếu trong ví dụ đảo định hướng.

Nhân mọi tọa độ với 2 trong hai chiều làm diện tích nhân 4, không phải 2. Trong \(n\) chiều, cùng phép nhân vô hướng đó làm thể tích nhân \(|2|^n\).

Không gọi \(\det A=-3\) là “thể tích âm 3”. Thể tích là 3 lần thể tích cũ, còn dấu âm mô tả định hướng.

## 4. Từ thể tích ba chiều đến thể tích n chiều

Với ma trận \(3\times3\) có các cột \(\mathbf a_1,\mathbf a_2,\mathbf a_3\), ảnh của khối lập phương đơn vị là một hình hộp sinh bởi ba cột. Thể tích là:

\[
\boxed{\operatorname{Vol}_3=|\det A|.}
\]

Ví dụ:

\[
A=\begin{pmatrix}
1&1&0\\
0&2&0\\
0&0&-3
\end{pmatrix}.
\]

Định thức là \(1\cdot2\cdot(-3)=-6\), nên thể tích hình hộp bằng 6. Dấu âm phản ánh việc một hướng đã bị đảo.

Trong \(n\) chiều, định thức tiếp tục đo thể tích có dấu của hình hộp sinh bởi \(n\) cột:

\[
\boxed{
\operatorname{Vol}_n(A R)=|\det A|\operatorname{Vol}_n(R)
}
\]

cho những vùng \(R\) phù hợp để đo thể tích, chẳng hạn các khối và vùng thông thường đang xét.

Kết quả không chỉ đúng cho khối đơn vị. Hệ số thể tích của một ánh xạ tuyến tính là như nhau trên toàn không gian, vì cùng ma trận được áp dụng ở mọi vị trí.

### 4.1. Tịnh tiến không đổi hệ số thể tích

Với phép affine:

\[
f(\mathbf x)=A\mathbf x+\mathbf b,
\]

phần \(\mathbf b\) chỉ dịch chuyển hình, không đổi thể tích. Hệ số thể tích vẫn là \(|\det A|\).

Không xem \(A\mathbf x+\mathbf b\) là một ánh xạ tuyến tính trên cùng không gian nếu \(\mathbf b\ne0\). Định thức ở đây thuộc phần tuyến tính \(A\).

### 4.2. Định thức bằng 0 không xóa mọi đại lượng hình học

Phép chiếu \(\operatorname{diag}(1,1,0)\) trong \(\mathbb R^3\) ép hình hộp xuống một mặt phẳng. Thể tích ba chiều bằng 0, nhưng hình ảnh vẫn có thể có diện tích hai chiều dương.

“Thể tích đầy chiều bằng 0” không có nghĩa mọi điểm bị đưa về gốc hoặc mọi độ dài đều bằng 0.

## 5. Định nghĩa đại số qua các cột

Có thể đặc trưng định thức bằng ba tính chất:

1. **Tuyến tính theo từng cột riêng lẻ**, khi giữ các cột khác cố định.
2. **Đổi dấu khi đổi chỗ hai cột**, tương đương tính luân phiên phù hợp.
3. **Chuẩn hóa tại ma trận đơn vị:** \(\det I_n=1\).

Ví dụ, với các cột khác cố định:

\[
\det(\ldots,a\mathbf u+b\mathbf v,\ldots)
=a\det(\ldots,\mathbf u,\ldots)
+b\det(\ldots,\mathbf v,\ldots).
\]

Không suy từ đây rằng \(\det(A+B)=\det A+\det B\) cho mọi ma trận. Khi cộng cả ma trận, nhiều cột cùng thay đổi và khai triển tạo các hạng trộn.

### 5.1. Công thức hoán vị

Một công thức tổng quát là:

\[
\boxed{
\det A=\sum_{\sigma\in S_n}\operatorname{sgn}(\sigma)
\prod_{i=1}^{n}a_{i,\sigma(i)}.
}
\]

Ở đây \(S_n\) là tập các hoán vị của \(1,\ldots,n\), còn \(\operatorname{sgn}(\sigma)\) bằng 1 hoặc -1 theo tính chẵn lẻ của hoán vị.

Mỗi tích chọn đúng một phần tử trong mỗi hàng và mỗi cột. Với \(n=2\), hai hoán vị cho \(a_{11}a_{22}-a_{12}a_{21}\).

Công thức giải thích định nghĩa và tính chất, nhưng có \(n!\) hạng. Nó không phải cách tính trực tiếp hiệu quả cho ma trận lớn.

### 5.2. Ma trận tam giác

Với ma trận tam giác trên hoặc dưới:

\[
\boxed{\det A=\prod_{i=1}^{n}a_{ii}.}
\]

Những hạng hoán vị khác trong công thức tổng quát bị triệt tiêu bởi các phần tử 0 của cấu trúc tam giác. Đặc biệt, định thức ma trận chéo là tích các phần tử đường chéo.

## 6. Tác động của các phép biến đổi hàng

Định thức của chuyển vị bằng định thức ban đầu, nên những tính chất theo cột cũng có phiên bản theo hàng.

| Phép biến đổi | Tác động lên định thức |
|---|---|
| Đổi chỗ hai hàng | Đổi dấu |
| Nhân một hàng với \(c\) | Nhân định thức với \(c\) |
| Cộng bội của một hàng khác vào một hàng | Giữ nguyên định thức |

Khi dùng phép nhân hàng trong khử hệ, cần \(c\ne0\) để giữ phép biến đổi khả nghịch. Công thức định thức vẫn cho giá trị 0 nếu nhân cả hàng với 0, nhưng thao tác đó mất thông tin và không tương đương hệ cũ.

### 6.1. Vì sao cộng bội một hàng không đổi định thức?

Dùng tính tuyến tính theo hàng:

\[
\det(\ldots,R_i+cR_j,\ldots,R_j,\ldots)
=\det A+c\det(\ldots,R_j,\ldots,R_j,\ldots).
\]

Định thức có hai hàng trùng nhau bằng 0 vì đổi chỗ hai hàng vừa giữ ma trận vừa buộc định thức đổi dấu. Do đó hạng thêm bằng 0.

### 6.2. Những dấu hiệu định thức bằng 0

- Có một hàng hoặc cột toàn 0.
- Có hai hàng hoặc hai cột trùng nhau.
- Có một hàng là tổ hợp tuyến tính của các hàng khác, hoặc tương tự cho cột.

Những dấu hiệu này phản ánh thiếu hướng độc lập. Chỉ có một phần tử bằng 0 không đủ kết luận: \(\begin{pmatrix}0&1\\1&0\end{pmatrix}\) có định thức -1.

## 7. Ví dụ tính bằng khử hàng và theo dõi dấu

Cho:

\[
A=\begin{pmatrix}
0&2&1\\
1&1&0\\
2&3&4
\end{pmatrix}.
\]

Đổi chỗ hai hàng đầu, thu được:

\[
B=\begin{pmatrix}
1&1&0\\
0&2&1\\
2&3&4
\end{pmatrix},
\qquad\det B=-\det A.
\]

Thực hiện:

\[
R_3\leftarrow R_3-2R_1,
\]

cho:

\[
\begin{pmatrix}
1&1&0\\
0&2&1\\
0&1&4
\end{pmatrix}.
\]

Sau đó:

\[
R_3\leftarrow R_3-\frac12R_2,
\]

thu được ma trận tam giác:

\[
U=\begin{pmatrix}
1&1&0\\
0&2&1\\
0&0&7/2
\end{pmatrix}.
\]

Hai phép cộng bội hàng giữ định thức, nên:

\[
\det B=\det U=1\cdot2\cdot\frac72=7.
\]

Do có một lần đổi hàng:

\[
\boxed{\det A=-7.}
\]

Phép biến đổi do \(A\) biểu diễn đảo định hướng và nhân thể tích ba chiều với 7.

Nếu có chuẩn hóa pivot bằng cách chia một hàng cho pivot, phải theo dõi thêm hệ số thay đổi. Không chỉ nhân các phần tử chéo của ma trận sau cùng rồi quên mọi phép nhân hoặc đổi hàng đã thực hiện.

## 8. Định thức, độc lập và khả nghịch

Với \(A\in\mathbb R^{n\times n}\), các điều kiện sau tương đương:

\[
\boxed{
\det A\ne0
\iff\operatorname{rank}(A)=n
\iff\ker A=\{0\}
\iff A\text{ khả nghịch}.
}
\]

Chúng cũng tương đương các cột độc lập tuyến tính và các hàng độc lập tuyến tính.

### 8.1. Giải thích hình học

Nếu các cột phụ thuộc, hình hộp sinh bởi chúng nằm trong một không gian con có số chiều thấp hơn \(n\). Thể tích \(n\) chiều bằng 0 và định thức bằng 0.

Nếu đủ \(n\) hướng độc lập, hình hộp có thể tích dương và ánh xạ không làm mất hướng đầu vào. Mỗi đầu ra có thể được khôi phục duy nhất qua ánh xạ nghịch đảo.

### 8.2. Liên hệ hệ tuyến tính

Nếu \(\det A\ne0\), mọi hệ:

\[
A\mathbf x=\mathbf b
\]

có đúng một nghiệm với mọi \(\mathbf b\in\mathbb R^n\).

Nếu \(\det A=0\), một hệ có thể vô nghiệm hoặc có vô số nghiệm, tùy vế phải. Không được kết luận vô nghiệm chỉ từ định thức 0.

Ví dụ:

\[
A=\begin{pmatrix}1&2\\2&4\end{pmatrix}
\]

có định thức 0. Vế phải \((1,2)^T\) cho vô số nghiệm, còn \((1,3)^T\) cho vô nghiệm.

Định thức 0 xác định mất tính khả nghịch của ma trận vuông, không xác định riêng tính tương thích của mọi vế phải.

## 9. Hợp thành và các quy tắc quan trọng

### 9.1. Định thức của tích

Với hai ma trận vuông cùng cấp:

\[
\boxed{\det(AB)=\det A\det B.}
\]

Nếu áp dụng B trước rồi A, hệ số thể tích tuyệt đối nhân với nhau. Dấu định hướng cũng nhân: hai lần đảo định hướng cho một kết quả giữ định hướng.

Quy tắc đúng cả khi có ma trận suy biến; khi một bước đã ép mọi thể tích đầy chiều về 0, bước tuyến tính sau không thể khôi phục chiều bị mất từ chỉ đầu ra đó.

Không suy \(AB=BA\) từ việc định thức hai tích bằng nhau. Phép nhân ma trận không giao hoán nói chung, dù:

\[
\det(AB)=\det(BA).
\]

### 9.2. Chuyển vị và nghịch đảo

\[
\boxed{\det(A^T)=\det A.}
\]

Nếu \(A\) khả nghịch, từ \(AA^{-1}=I\) suy ra:

\[
\boxed{\det(A^{-1})=\frac1{\det A}.}
\]

Một phép giãn thể tích \(c>0\) được hoàn tác bằng hệ số \(1/c\).

### 9.3. Nhân toàn ma trận với vô hướng

Với \(A\) cấp \(n\):

\[
\boxed{\det(cA)=c^n\det A.}
\]

Mỗi cột bị nhân với \(c\), và có \(n\) cột. Công thức khác với nhân chỉ một hàng hoặc một cột.

Đặc biệt, \(\det(-I_n)=(-1)^n\). Đảo mọi hướng tọa độ giữ hay đảo định hướng toàn không gian còn phụ thuộc tính chẵn lẻ của số chiều.

### 9.4. Định thức không phân phối qua cộng ma trận

Lấy \(A=B=I_2\):

\[
\det(A+B)=\det(2I_2)=4,
\]

trong khi:

\[
\det A+\det B=2.
\]

Tính tuyến tính theo từng hàng hoặc cột khi các phần còn lại cố định không đồng nghĩa tuyến tính theo toàn ma trận.

## 10. Bảo toàn thể tích không đồng nghĩa bảo toàn hình dạng

Nếu \(|\det A|=1\), phép biến đổi giữ thể tích đầy chiều. Nhưng có thể thay đổi độ dài và góc.

### 10.1. Phép làm xiên

\[
S=\begin{pmatrix}1&k\\0&1\end{pmatrix}
\]

có định thức 1 với mọi \(k\). Hình vuông đơn vị được biến thành hình bình hành cùng diện tích, nhưng các cạnh nói chung không còn vuông góc.

### 10.2. Giãn một hướng, co một hướng

\[
D=\operatorname{diag}(2,1/2)
\]

có định thức 1, nhưng độ dài theo trục đầu nhân 2 và theo trục sau nhân \(1/2\).

Ngược lại, ma trận trực giao \(Q\) thỏa \(Q^TQ=I\) giữ cả tích vô hướng và độ dài Euclid. Lấy định thức cho:

\[
(\det Q)^2=1,
\]

nên \(\det Q=1\) hoặc -1. Trực giao suy ra bảo toàn thể tích; chỉ bảo toàn thể tích chưa đủ suy ra trực giao.

Một định thức có độ lớn lớn hơn 1 cũng không nói mọi hướng đều bị giãn. Ví dụ, \(\operatorname{diag}(1000,0{,}01)\) có định thức 10 dù hướng thứ hai bị co mạnh.

## 11. Diện tích tam giác và thể tích tứ diện

Định thức của các vectơ cạnh cho hình bình hành hoặc hình hộp. Với các hình đơn hình, cần chia hệ số hình học tương ứng.

### 11.1. Tam giác từ ba điểm

Với các điểm \(P,Q,R\) trong mặt phẳng:

\[
\boxed{\operatorname{Area}(PQR)
=\frac12\left|\det\begin{pmatrix}|&|\\Q-P&R-P\\|&|\end{pmatrix}\right|.}
\]

Ví dụ:

\[
P=(1,1),\quad Q=(4,1),\quad R=(2,3).
\]

Hai cạnh từ P là \((3,0)\), \((1,2)\). Định thức bằng 6, nên diện tích tam giác bằng 3 đơn vị diện tích.

Cần dùng hiệu điểm để tạo vectơ cạnh. Không lấy trực tiếp hai tọa độ điểm bất kỳ như hai cạnh mà quên vị trí điểm gốc của tam giác.

### 11.2. Tứ diện trong ba chiều

Với bốn điểm \(P,Q,R,S\):

\[
\boxed{\operatorname{Vol}(PQRS)
=\frac16|\det(Q-P,R-P,S-P)|.}
\]

Ký hiệu bên trong định thức ghép ba vectơ làm cột.

Ví dụ, tứ diện có một đỉnh ở gốc và ba đỉnh \((1,0,0),(0,2,0),(0,0,3)\) có định thức cạnh bằng 6, nên thể tích tứ diện bằng 1.

Đổi gốc tính cạnh từ một đỉnh này sang một đỉnh khác không đổi thể tích tuyệt đối, dù thứ tự cạnh có thể làm đổi dấu định thức.

## 12. Ma trận chữ nhật và thể tích thấp chiều

Không có \(\det A\) thông thường nếu \(A\) không vuông. Tuy nhiên, vẫn có thể đo hình hộp thấp chiều do các cột độc lập sinh ra trong không gian Euclid.

Nếu \(A\in\mathbb R^{m\times k}\), \(k\le m\), các cột là \(\mathbf a_1,\ldots,\mathbf a_k\), ma trận Gram là:

\[
G=A^TA,
\qquad g_{ij}=\mathbf a_i\cdot\mathbf a_j.
\]

Thể tích \(k\) chiều của hình hộp do các cột sinh ra là:

\[
\boxed{\sqrt{\det(A^TA)}.}
\]

Nếu các cột phụ thuộc, thể tích \(k\) chiều này bằng 0.

Ví dụ, hai vectơ trong \(\mathbb R^3\):

\[
\mathbf u=(1,0,0),\qquad\mathbf v=(1,1,0)
\]

tạo ma trận \(A\) kích thước \(3\times2\). Ta có:

\[
A^TA=\begin{pmatrix}1&1\\1&2\end{pmatrix},
\]

định thức bằng 1, nên diện tích hình bình hành bằng 1.

Đây là một công thức sử dụng định thức của ma trận Gram vuông, không phải mở rộng bằng cách tự định nghĩa \(\det A\) cho mọi ma trận chữ nhật. Cần giữ đúng số chiều của đại lượng thể tích đang đo.

## 13. Liên hệ với đổi biến xác suất

Giả sử vectơ liên tục \(\mathbf X\) có mật độ \(f_{\mathbf X}\), và:

\[
\mathbf Y=A\mathbf X+\mathbf b
\]

với \(A\) vuông khả nghịch. Mật độ sau đổi biến là:

\[
\boxed{
f_{\mathbf Y}(\mathbf y)
=\frac{f_{\mathbf X}(A^{-1}(\mathbf y-\mathbf b))}{|\det A|}.
}
\]

Nếu thể tích được giãn gấp \(|\det A|\), mật độ phải giảm theo hệ số tương ứng để giữ tổng xác suất bằng 1.

Ví dụ, \(\mathbf X\) đều trên hình vuông đơn vị. Đặt:

\[
\mathbf Y=\operatorname{diag}(2,3)\mathbf X.
\]

Ảnh là hình chữ nhật diện tích 6, nên mật độ trong hình bằng \(1/6\). Diện tích nhân mật độ cho tổng xác suất 1.

Dùng \(\det A\) có dấu thay cho \(|\det A|\) trong mật độ sẽ tạo giá trị âm khi đảo định hướng, không hợp lệ với xác suất.

Nếu \(\det A=0\), công thức có nghịch đảo không áp dụng. Phân bố đầu ra có thể tập trung trên một đường hoặc mặt phẳng thấp chiều và không có mật độ thông thường theo thể tích \(n\) chiều. Điều đó không có nghĩa đầu ra có tổng xác suất bằng 0.

## 14. Tính định thức trong chương trình và giới hạn diễn giải số

Tính trực tiếp theo công thức hoán vị có \(n!\) hạng. Khai triển phần bù theo một hàng ở mỗi bước cũng có thể rất tốn kém nếu dùng đệ quy tổng quát mà không khai thác cấu trúc.

Với ma trận đặc, khử hàng hoặc một phân tích dạng LU có chi phí số học thường là \(O(n^3)\), phù hợp hơn cho việc tính tổng quát.

Nếu khử không chuẩn hóa hàng và có \(s\) lần đổi hàng, đưa về ma trận tam giác \(U\), thì:

\[
\boxed{\det A=(-1)^s\prod_i u_{ii}.}
\]

Cần theo dõi riêng mọi thao tác nhân hàng nếu thuật toán thực hiện chúng.

### 14.1. Tích nhiều pivot có thể quá lớn hoặc quá nhỏ

Trong số học hữu hạn, tích có thể tràn hoặc tràn xuống dù mỗi pivot vẫn biểu diễn được. Khi chỉ cần độ lớn theo log, có thể giữ:

\[
\log|\det A|=\sum_i\log|u_{ii}|
\]

cùng dấu từ các pivot và số lần đổi hàng, khi các pivot khác 0.

Đây là cách biểu diễn cùng đại lượng, không tự giải quyết vấn đề xác định hạng hoặc độ nhạy khi dữ liệu nhiễu.

### 14.2. Định thức rất nhỏ chưa đủ kết luận gần suy biến theo mọi nghĩa

Lấy:

\[
A=\varepsilon I_n,\qquad\varepsilon\ne0.
\]

Định thức là \(\varepsilon^n\), có thể cực nhỏ. Nhưng mọi hướng đều bị co cùng một hệ số; tỉ lệ giữa mức co giãn lớn nhất và nhỏ nhất vẫn bằng 1.

Ngược lại:

\[
B=\operatorname{diag}(10^6,10^{-6})
\]

có định thức 1 nhưng hai hướng có mức co giãn chênh nhau \(10^{12}\). Bài toán khôi phục đầu vào có thể rất nhạy theo thang tương đối phù hợp, dù thể tích tổng được giữ.

Định thức gom tích các hệ số co giãn, không ghi riêng từng hướng. Nó xác định khả nghịch chính xác qua điều kiện bằng 0, nhưng không phải một thước đo duy nhất đáng tin cho mức điều kiện số.

### 14.3. Không dùng một ngưỡng tuyệt đối tùy ý cho mọi đơn vị

Nhân toàn ma trận với \(c\) làm định thức nhân \(c^n\). Vì vậy, một quy tắc như “định thức nhỏ hơn cùng một số cố định nghĩa là suy biến” có thể đổi kết luận chỉ vì đổi thang hoặc đơn vị.

Khi cần đánh giá hạng số hoặc độ nhạy, phải xem thang dữ liệu, sai số và những đại lượng phù hợp như các mức co giãn theo hướng hoặc giá trị kỳ dị. Không xem một kết quả gần 0 được làm tròn như một chứng minh định thức đúng bằng 0 trên số thực.

## 15. Cách biểu diễn và đơn vị cần được giữ rõ

Hình học trong các ví dụ dùng tọa độ Euclid tương thích. Nếu ma trận là biểu diễn của cùng một ánh xạ từ một không gian về chính nó trong một cơ sở khác, ma trận mới có dạng:

\[
A_B=S^{-1}AS.
\]

Tính nhân của định thức cho:

\[
\det A_B=\det(S^{-1})\det A\det S=\det A.
\]

Vì vậy, định thức của một tự ánh xạ tuyến tính không đổi qua phép đổi cơ sở đồng thời đúng cách ở miền vào và miền ra.

Nếu đổi đơn vị hoặc chọn cơ sở ở hai phía độc lập, hệ số số học của ma trận có thể đổi theo các thang thể tích tương ứng. Khi diễn giải một định thức là hệ số thể tích vật lý, cần nêu rõ cách đo thể tích đầu vào và đầu ra.

Một ma trận dữ liệu có hàng là các quan sát và cột là những đặc trưng khác đơn vị có thể vô tình là vuông. Tính được định thức không tự tạo ra một đại lượng nghiệp vụ có ý nghĩa. Cần một mô hình giải thích các cột, phép biến đổi và đơn vị của thể tích đang được xét.

## 16. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Định thức âm nghĩa thể tích âm | Thể tích nhân \(|\det A|\); dấu chỉ định hướng. |
| Định thức 0 nghĩa mọi điểm về 0 | Ảnh có thể là một không gian thấp chiều còn độ dài hoặc diện tích dương. |
| Ma trận vuông luôn có định thức khác 0 | Quan hệ phụ thuộc giữa hàng hoặc cột có thể làm định thức 0. |
| Có phần tử 0 thì định thức 0 | Chỉ một phần tử 0 chưa đủ; cấu trúc toàn ma trận mới quyết định. |
| \(\det(cA)=c\det A\) cho mọi cấp | Nhân toàn ma trận cấp \(n\) cho hệ số \(c^n\). |
| \(\det(A+B)=\det A+\det B\) | Định thức không tuyến tính theo toàn ma trận. |
| Đổi hàng không ảnh hưởng dấu | Mỗi lần đổi chỗ hai hàng làm đổi dấu. |
| Nhân các pivot sau mọi kiểu khử là đủ | Phải tính cả đổi hàng và các hệ số chuẩn hóa hàng. |
| \(|\det A|=1\) nghĩa giữ độ dài và góc | Chỉ nói giữ thể tích đầy chiều; shear là phản ví dụ. |
| Định thức nhỏ tự là thước đo đầy đủ độ nhạy | Nó phụ thuộc thang và chỉ gom tích mức co giãn. |
| Ma trận chữ nhật có thể lấy tích đường chéo làm định thức | Định thức thường chỉ dành cho vuông; thể tích cột có công thức Gram riêng. |
| Định thức 0 luôn làm hệ vô nghiệm | Vế phải có thể vẫn tương thích và tạo vô số nghiệm. |

## 17. Bài tập tự kiểm tra

### Bài 1: Diện tích và định hướng

Cho \(A=\begin{pmatrix}3&1\\0&-2\end{pmatrix}\). Tính định thức, hệ số diện tích và kết luận định hướng.

**Gợi ý đối chiếu:** Định thức -6, diện tích nhân 6, định hướng bị đảo.

### Bài 2: Shear

Cho \(S=\begin{pmatrix}1&5\\0&1\end{pmatrix}\). Nó có giữ diện tích không? Có nhất thiết giữ độ dài mọi vectơ không?

**Gợi ý đối chiếu:** Định thức bằng 1 nên giữ diện tích. Vectơ \((0,1)\) thành \((5,1)\), độ dài thay đổi nên không giữ mọi độ dài.

### Bài 3: Theo dõi phép khử

Một ma trận A được đổi chỗ hai hàng một lần, rồi chỉ cộng bội hàng để thành ma trận tam giác có đường chéo \(2,3,4\). Tính \(\det A\).

**Gợi ý đối chiếu:** Tích đường chéo bằng 24; một lần đổi hàng làm \(\det A=-24\).

### Bài 4: Nhân toàn ma trận

Nếu \(A\) cấp 3 có định thức 2, định thức \(4A\) bằng bao nhiêu?

**Gợi ý đối chiếu:** \(4^3\cdot2=128\).

### Bài 5: Hợp thành

Hai phép biến đổi trong cùng không gian có định thức -2 và -3. Định thức hợp thành và hệ số thể tích là bao nhiêu?

**Gợi ý đối chiếu:** Định thức tích bằng 6, hệ số thể tích bằng 6. Hai lần đảo định hướng cho kết quả giữ định hướng.

### Bài 6: Hệ tuyến tính suy biến

Một ma trận vuông có định thức 0. Có đủ để kết luận \(A\mathbf x=\mathbf b\) vô nghiệm với vế phải đang xét không?

**Gợi ý đối chiếu:** Không. Cần kiểm tra \(\mathbf b\) có thuộc không gian cột hay không; nếu có, hệ có vô số nghiệm thực.

### Bài 7: Tam giác

Tính diện tích tam giác có ba đỉnh \((0,0),(2,1),(1,3)\).

**Gợi ý đối chiếu:** Định thức hai cạnh bằng \(2\cdot3-1\cdot1=5\), nên diện tích bằng \(5/2\).

### Bài 8: Định thức và độ nhạy

Hai ma trận \(10^{-8}I_2\) và \(\operatorname{diag}(10^8,10^{-8})\) có định thức lần lượt bao nhiêu? Có thể chỉ so độ lớn định thức để kết luận ma trận nào có mức co giãn theo hướng chênh lệch hơn không?

**Gợi ý đối chiếu:** Định thức lần lượt \(10^{-16}\) và 1. Ma trận đầu co mọi hướng cùng mức, còn ma trận sau có chênh lệch lớn giữa hai hướng. Chỉ định thức không mô tả đủ thông tin đó.

## 18. Những điều cần nắm vững

Định thức của ma trận vuông là hệ số thể tích có dấu của phép biến đổi tuyến tính. Giá trị tuyệt đối đo mức co giãn thể tích đầy chiều; dấu mô tả định hướng; giá trị 0 phản ánh mất một hay nhiều hướng độc lập.

Các quy tắc biến đổi hàng và tính nhân giúp tính định thức hiệu quả, đồng thời nối nó với độc lập tuyến tính, khả nghịch và nghiệm của hệ vuông. Cần theo dõi đúng dấu và các hệ số khi khử, thay vì chỉ đọc đường chéo cuối cùng.

Bảo toàn thể tích không đồng nghĩa bảo toàn hình dạng, và định thức rất nhỏ không tự là thước đo đầy đủ của độ nhạy số. Giữ đúng số chiều, cơ sở, đơn vị và loại thể tích đang xét giúp dùng định thức như một công cụ hình học và đại số chính xác.