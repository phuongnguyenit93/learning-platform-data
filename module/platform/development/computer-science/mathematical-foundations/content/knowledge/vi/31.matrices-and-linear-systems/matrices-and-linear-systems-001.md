# Ma trận, kích thước và các loại ma trận cơ bản

Một bảng dữ liệu có hàng là lần đo và cột là đặc trưng. Một hệ phương trình có mỗi hàng chứa hệ số của một phương trình. Một đồ thị có thể được mô tả bằng bảng cho biết đỉnh nào nối với đỉnh nào. Cả ba đều có thể được tổ chức bằng **ma trận**.

Ma trận không chỉ là một bảng số tùy ý. Kích thước, thứ tự hàng–cột và các ràng buộc giữa phần tử quyết định những phép toán có thể thực hiện và ý nghĩa của kết quả. Nhận diện các loại ma trận cơ bản giúp đọc cấu trúc trước khi bắt đầu tính toán.

Trong chương **Ma trận và hệ tuyến tính**, bài học này xây dựng ký hiệu, cách kiểm tra kích thước và những dạng ma trận thường gặp. Các ví dụ nối định nghĩa đại số với hệ phương trình, dữ liệu, đồ thị và cách lưu trong chương trình Java.

## 1. Định nghĩa và kích thước

Một **ma trận thực** kích thước \(m\times n\) là một bảng chữ nhật gồm \(m\) hàng và \(n\) cột, với mỗi phần tử là số thực:

\[
\boxed{A=(a_{ij})\in\mathbb R^{m\times n}.}
\]

Trong bài, \(m,n\) là các số nguyên dương. Những mô hình cho phép ma trận có số hàng hoặc số cột bằng 0 cần quy ước riêng, không được sử dụng ngầm trong các ví dụ cơ bản.

Ký hiệu phần tử:

\[
a_{ij}=\text{phần tử ở hàng }i\text{, cột }j,
\]

với:

\[
1\le i\le m,\qquad1\le j\le n.
\]

Thứ tự luôn là **hàng trước, cột sau**. Ma trận \(2\times3\) và ma trận \(3\times2\) có cùng sáu phần tử nhưng khác hình dạng.

### Ví dụ xuyên suốt

\[
A=\begin{pmatrix}
2&-1&0\\
3&4&5
\end{pmatrix}.
\]

Ta có:

- Hai hàng, ba cột: \(A\in\mathbb R^{2\times3}\).
- \(a_{11}=2\), \(a_{12}=-1\), \(a_{23}=5\).
- Hàng thứ hai là \((3,4,5)\).
- Cột thứ ba là \((0,5)^T\).
- \(a_{32}\) không được xác định vì ma trận không có hàng thứ ba.

Nhận đúng kích thước giúp phát hiện lỗi chỉ số trước khi thực hiện một phép tính.

## 2. Hàng và cột là những vectơ có vai trò khác nhau

Mỗi hàng của ma trận \(m\times n\) có \(n\) thành phần. Mỗi cột có \(m\) thành phần.

Với ma trận \(A\) ở trên:

\[
\text{hàng 1}=(2,-1,0),
\qquad
\text{cột 1}=\begin{pmatrix}2\\3\end{pmatrix}.
\]

Một ma trận chỉ có một hàng gọi là **ma trận hàng** hoặc vectơ hàng:

\[
R=\begin{pmatrix}1&2&3\end{pmatrix}\in\mathbb R^{1\times3}.
\]

Một ma trận chỉ có một cột gọi là **ma trận cột** hoặc vectơ cột:

\[
C=\begin{pmatrix}1\\2\\3\end{pmatrix}\in\mathbb R^{3\times1}.
\]

Chúng có cùng danh sách ba giá trị nhưng khác kích thước ma trận. Khi nhân ma trận, không được bỏ qua sự khác biệt này.

Ma trận \(1\times1\) có một phần tử, chẳng hạn \((7)\). Trong một số công thức nó được đồng nhất với số 7 để tiện tính, nhưng về kiểu đối tượng cần phân biệt một ma trận với một vô hướng khi kích thước có ảnh hưởng.

## 3. Thứ tự, nhãn và sự bằng nhau

Hai ma trận bằng nhau khi và chỉ khi:

1. Có cùng kích thước.
2. Mọi phần tử ở cùng vị trí bằng nhau.

Tức là:

\[
A=B\iff a_{ij}=b_{ij}\text{ với mọi vị trí hợp lệ},
\]

kèm điều kiện hình dạng giống nhau.

Ví dụ:

\[
\begin{pmatrix}1&2\\3&4\end{pmatrix}
\ne
\begin{pmatrix}1&3\\2&4\end{pmatrix}.
\]

Cùng một tập giá trị không đủ để hai ma trận bằng nhau; thứ tự vị trí là một phần của cấu trúc.

### 3.1. Kích thước phù hợp chưa đủ về ngữ nghĩa

Hai bảng đều \(100\times3\) có thể dùng những cột khác nhau:

\[
(\text{thời gian},\text{bộ nhớ},\text{số lỗi})
\]

và:

\[
(\text{số lỗi},\text{thời gian},\text{bộ nhớ}).
\]

Không cộng hoặc so từng phần tử trước khi đưa về cùng thứ tự và đơn vị tương thích.

Ma trận toán học thường chỉ ghi giá trị. Trong ứng dụng, lược đồ hàng–cột và ý nghĩa phần tử là những thông tin phải được giữ cùng cách biểu diễn.

### 3.2. Trên số thực máy

Sự bằng nhau toán học là chính xác. Khi giá trị được tính bằng số thực hữu hạn, có thể cần kiểm tra gần bằng theo thang số và yêu cầu ứng dụng.

Một tiêu chí gần bằng không tự biến hai ma trận thành cùng một đối tượng toán học. Cần phân biệt việc phát hiện cấu trúc chính xác với việc chấp nhận sai số số học.

## 4. Ma trận chuyển vị

**Chuyển vị** đổi hàng thành cột:

\[
\boxed{(A^T)_{ij}=a_{ji}.}
\]

Nếu \(A\) có kích thước \(m\times n\), thì \(A^T\) có kích thước \(n\times m\).

Với ví dụ:

\[
A^T=\begin{pmatrix}
2&3\\
-1&4\\
0&5
\end{pmatrix}.
\]

Chuyển vị hai lần cho lại ma trận ban đầu:

\[
\boxed{(A^T)^T=A.}
\]

Một vectơ hàng chuyển vị thành vectơ cột và ngược lại.

Chuyển vị không phải đảo ngược thứ tự các phần tử của một hàng hay xoay bảng một góc tùy ý. Quy tắc chính xác là đổi hai chỉ số.

Nó cũng không phải nghịch đảo. Chuyển vị tồn tại cho mọi ma trận chữ nhật, còn nghịch đảo hai phía thông thường chỉ có thể tồn tại cho ma trận vuông thỏa điều kiện khác.

## 5. Ma trận không, ma trận vuông và đường chéo chính

### 5.1. Ma trận không

Ma trận có mọi phần tử bằng 0 gọi là **ma trận không**:

\[
0_{m\times n}=\begin{pmatrix}
0&\cdots&0\\
\vdots&&\vdots\\
0&\cdots&0
\end{pmatrix}.
\]

Ma trận không có thể có bất kỳ kích thước chữ nhật nào. Ký hiệu 0 nên kèm kích thước hoặc được suy ra rõ từ phép toán.

\(0_{2\times3}\) và \(0_{3\times2}\) không là cùng một ma trận dù mọi phần tử đều bằng 0.

### 5.2. Ma trận vuông

Ma trận có số hàng bằng số cột gọi là **ma trận vuông**, kích thước \(n\times n\). Số \(n\) thường được gọi là cấp của ma trận vuông.

Các phần tử:

\[
a_{11},a_{22},\ldots,a_{nn}
\]

tạo **đường chéo chính**, đi từ góc trên trái đến góc dưới phải.

Một ma trận chữ nhật vẫn có những vị trí \(a_{ii}\) với \(i\le\min(m,n)\). Tuy nhiên, các loại chéo, vô hướng và tam giác trong phần tiếp theo được xét theo quy ước ma trận vuông.

### 5.3. Vuông chưa có nghĩa khả nghịch

Ma trận vuông chỉ nói về hình dạng. Nó có thể bằng 0, có hàng lặp hoặc làm mất một hướng đầu vào.

Ví dụ:

\[
B=\begin{pmatrix}1&2\\2&4\end{pmatrix}
\]

là ma trận vuông nhưng:

\[
B\begin{pmatrix}2\\-1\end{pmatrix}=\begin{pmatrix}0\\0\end{pmatrix}.
\]

Một đầu vào khác 0 bị đưa về 0, nên phép biến đổi không thể được đảo duy nhất bằng một nghịch đảo hai phía. Cần điều kiện đại số ngoài việc có dạng vuông.

## 6. Ma trận chéo, vô hướng và đơn vị

### 6.1. Ma trận chéo

Ma trận vuông \(D\) là **ma trận chéo** nếu:

\[
\boxed{d_{ij}=0\quad\text{khi }i\ne j.}
\]

Chỉ những vị trí trên đường chéo chính được phép khác 0. Các phần tử chéo cũng có thể bằng 0.

Ví dụ:

\[
D=\begin{pmatrix}
2&0&0\\
0&-1&0\\
0&0&0
\end{pmatrix}
=\operatorname{diag}(2,-1,0).
\]

Từ “chéo” không có nghĩa mọi phần tử chéo phải khác 0. Ma trận \(D\) trên là chéo nhưng không khả nghịch vì nó xóa thành phần thứ ba của một vectơ đầu vào.

### 6.2. Ma trận vô hướng

Ma trận chéo có mọi phần tử trên đường chéo chính bằng cùng số \(c\) là **ma trận vô hướng**:

\[
cI_n=\operatorname{diag}(c,\ldots,c).
\]

Ví dụ:

\[
3I_2=\begin{pmatrix}3&0\\0&3\end{pmatrix}.
\]

Tên “ma trận vô hướng” vẫn chỉ một ma trận vuông, không phải một vô hướng đơn lẻ. Kích thước \(n\) tiếp tục có ý nghĩa.

### 6.3. Ma trận đơn vị

Khi \(c=1\), ta có **ma trận đơn vị**:

\[
\boxed{I_n=(\delta_{ij}),\qquad
\delta_{ij}=\begin{cases}1,&i=j,\\0,&i\ne j.\end{cases}}
\]

Ví dụ:

\[
I_3=\begin{pmatrix}
1&0&0\\0&1&0\\0&0&1
\end{pmatrix}.
\]

Nó giữ nguyên vectơ khi nhân:

\[
I_n\mathbf x=\mathbf x.
\]

Với \(A\in\mathbb R^{m\times n}\):

\[
\boxed{I_mA=A=AI_n.}
\]

Ma trận đơn vị bên trái và bên phải có thể khác cấp vì phải khớp số hàng hoặc số cột của \(A\).

Ma trận có mọi phần tử bằng 1 không là ma trận đơn vị khi \(n>1\). Đơn vị có số 1 trên đường chéo và số 0 ở ngoài đường chéo.

## 7. Ma trận tam giác trên và tam giác dưới

Một ma trận vuông \(U\) là **tam giác trên** nếu:

\[
\boxed{u_{ij}=0\quad\text{khi }i>j.}
\]

Tức phần bên dưới đường chéo chính bằng 0:

\[
U=\begin{pmatrix}
1&2&-1\\
0&0&4\\
0&0&3
\end{pmatrix}.
\]

Một ma trận vuông \(L\) là **tam giác dưới** nếu:

\[
\boxed{l_{ij}=0\quad\text{khi }i<j.}
\]

Ví dụ:

\[
L=\begin{pmatrix}
2&0&0\\
-1&3&0\\
5&4&1
\end{pmatrix}.
\]

Những phần không bị yêu cầu bằng 0 vẫn có thể chứa 0. Ma trận tam giác trên không bắt buộc mọi vị trí phía trên đường chéo khác 0.

### 7.1. Những quan hệ dễ kiểm tra

- Ma trận chéo đồng thời là tam giác trên và tam giác dưới.
- Ma trận vừa tam giác trên vừa tam giác dưới là ma trận chéo.
- Chuyển vị của tam giác trên là tam giác dưới và ngược lại.

### 7.2. Vì sao cấu trúc tam giác hữu ích?

Trong một hệ phương trình tam giác, phương trình đầu hoặc cuối có thể chỉ còn một ẩn mới cần giải, cho phép thế xuôi hoặc thế ngược khi các hệ số cần chia khác 0.

Hình dạng tam giác không tự bảo đảm có nghiệm duy nhất: một phần tử chéo bằng 0 có thể tạo biến tự do hoặc mâu thuẫn tùy vế phải. Cần kiểm tra điều kiện khi giải hệ, thay vì chỉ nhìn vùng số 0.

## 8. Ma trận đối xứng và phản đối xứng

### 8.1. Đối xứng

Ma trận thực vuông \(S\) gọi là **đối xứng** nếu:

\[
\boxed{S^T=S,\quad\text{tương đương }s_{ij}=s_{ji}.}
\]

Ví dụ:

\[
S=\begin{pmatrix}
2&1&-3\\
1&0&4\\
-3&4&5
\end{pmatrix}.
\]

Các phần tử ở hai phía đường chéo chính phản chiếu nhau. Phần tử chéo có thể là số thực bất kỳ.

Mọi ma trận chéo thực đều đối xứng, nhưng một ma trận đối xứng không nhất thiết là chéo.

### 8.2. Phản đối xứng

Ma trận thực vuông \(K\) gọi là **phản đối xứng** nếu:

\[
\boxed{K^T=-K,\quad\text{tương đương }k_{ij}=-k_{ji}.}
\]

Ví dụ:

\[
K=\begin{pmatrix}
0&2&-1\\
-2&0&3\\
1&-3&0
\end{pmatrix}.
\]

Trên đường chéo:

\[
k_{ii}=-k_{ii}\implies2k_{ii}=0,
\]

nên mọi phần tử chéo bằng 0 trong trường số thực đang xét.

### 8.3. Vừa đối xứng vừa phản đối xứng

Nếu \(A^T=A\) và \(A^T=-A\), thì \(A=-A\), suy ra \(A=0\) trên số thực.

Ma trận không vuông không thể thỏa \(A^T=A\) theo sự bằng nhau ma trận, vì hai vế có kích thước khác nhau. Điều kiện vuông là một phần của các loại đối xứng và phản đối xứng, không chỉ một thói quen vẽ bảng.

## 9. Ma trận trực giao: một ví dụ cấu trúc theo phép nhân

Một ma trận thực vuông \(Q\) là **trực giao** nếu:

\[
\boxed{Q^TQ=I.}
\]

Điều này tương đương các cột của \(Q\) tạo một họ trực chuẩn: mỗi cột có độ dài 1 và hai cột khác nhau có tích vô hướng 0. Với ma trận vuông, các hàng cũng trực chuẩn và \(QQ^T=I\).

Ví dụ:

\[
Q=\begin{pmatrix}0&-1\\1&0\end{pmatrix}
\]

biểu diễn phép quay \(90^\circ\) trong mặt phẳng theo quy ước vectơ cột chuẩn. Ta kiểm tra được \(Q^TQ=I_2\).

Ma trận trực giao giữ tích vô hướng và độ dài Euclid:

\[
\|Q\mathbf x\|^2
=\mathbf x^TQ^TQ\mathbf x
=\mathbf x^T\mathbf x.
\]

### Không nhầm “đối xứng” với “trực giao”

Đối xứng so sánh \(A\) với \(A^T\). Trực giao kiểm tra tích \(Q^TQ\). Đây là hai điều kiện khác nhau.

Ví dụ, \(2I\) đối xứng nhưng không trực giao vì:

\[
(2I)^T(2I)=4I\ne I.
\]

Ma trận quay ở trên trực giao nhưng không đối xứng. Một ma trận có thể có nhiều tính chất đồng thời, nhưng không suy thuộc loại này từ một tên loại khác khi chưa có lập luận.

## 10. Các loại có thể giao nhau hoặc bao hàm nhau

Bảng tóm tắt điều kiện, với các loại từ ma trận chéo trở xuống đang xét ma trận vuông thực:

| Loại | Điều kiện chính |
|---|---|
| Ma trận hàng | Có đúng một hàng |
| Ma trận cột | Có đúng một cột |
| Ma trận không | Mọi phần tử bằng 0 |
| Ma trận vuông | Số hàng bằng số cột |
| Ma trận chéo | Ngoài đường chéo chính đều bằng 0 |
| Ma trận vô hướng | \(cI\) |
| Ma trận đơn vị | Phần tử chéo bằng 1, ngoài chéo bằng 0 |
| Tam giác trên | \(a_{ij}=0\) khi \(i>j\) |
| Tam giác dưới | \(a_{ij}=0\) khi \(i<j\) |
| Đối xứng | \(A^T=A\) |
| Phản đối xứng | \(A^T=-A\) |
| Trực giao | \(A^TA=I\) |

Đây không phải những ngăn phân loại loại trừ nhau. Chẳng hạn, \(I_n\) đồng thời là đơn vị, vô hướng, chéo, tam giác trên, tam giác dưới, đối xứng và trực giao.

Ma trận không vuông vẫn là ma trận không nhưng không được gọi là đối xứng hoặc chéo theo những quy ước vuông trong bài.

Khi nhận diện loại, hãy dùng điều kiện chỉ số hoặc đẳng thức định nghĩa thay vì chỉ dựa vào hình ảnh một vùng có nhiều số 0.

## 11. Ma trận thưa và cấu trúc lưu trữ

Một ma trận có nhiều phần tử bằng 0 thường được gọi là **ma trận thưa**. Không có một ngưỡng tỷ lệ số 0 duy nhất làm định nghĩa này phù hợp mọi ứng dụng.

“Tính thưa” mô tả mẫu phần tử và khả năng khai thác biểu diễn, không phải cùng loại điều kiện đại số như đối xứng hoặc trực giao.

- Ma trận chéo kích thước lớn thường thưa.
- Ma trận đối xứng có thể thưa hoặc đặc.
- Một ma trận không có nhiều số 0 vẫn có thể được biểu diễn ngắn bằng một quy luật, chẳng hạn ma trận mọi phần tử bằng 1.

### 11.1. Chi phí lưu dạng đặc

Lưu mọi phần tử của ma trận \(m\times n\) cần \(O(mn)\) giá trị số. Số phần tử bằng 0 không tự làm một mảng đặc nhỏ đi.

### 11.2. Khai thác cấu trúc

- Ma trận chéo chỉ cần lưu \(n\) phần tử đường chéo nếu cấu trúc được biết trước.
- Ma trận đơn vị có thể được mô tả bằng cấp \(n\) thay vì lưu \(n^2\) ô.
- Một biểu diễn thưa theo hàng như CSR lưu các giá trị khác 0, chỉ số cột và vị trí bắt đầu hàng, với lượng lưu trữ cỡ \(O(\operatorname{nnz}+m)\), trong đó \(\operatorname{nnz}\) là số phần tử khác 0.

Biểu diễn rút gọn phải giữ đủ thông tin để khôi phục ý nghĩa ma trận. Chỉ lưu các giá trị khác 0 mà không lưu vị trí và hình dạng sẽ không xác định được một ma trận duy nhất.

Việc chọn biểu diễn còn phụ thuộc phép toán thường dùng, chi phí truy cập và mức cập nhật, không chỉ tỷ lệ số 0.

## 12. Đọc một hệ tuyến tính từ ma trận

Hệ:

\[
\begin{cases}
2x-y+0z=4,\\
3x+4y+5z=7
\end{cases}
\]

có thể viết:

\[
\boxed{A\mathbf x=\mathbf b,}
\]

với:

\[
A=\begin{pmatrix}2&-1&0\\3&4&5\end{pmatrix},
\quad
\mathbf x=\begin{pmatrix}x\\y\\z\end{pmatrix},
\quad
\mathbf b=\begin{pmatrix}4\\7\end{pmatrix}.
\]

Kích thước tương ứng:

\[
(2\times3)(3\times1)=(2\times1).
\]

Trong cách biểu diễn này:

- Mỗi hàng tương ứng một phương trình.
- Mỗi cột tương ứng một ẩn theo thứ tự đã chọn.
- Hệ số 0 giữ đúng vị trí của ẩn không xuất hiện trong một phương trình.

Ma trận mở rộng là:

\[
[A\mid\mathbf b]
=\begin{pmatrix}
2&-1&0&\mid&4\\
3&4&5&\mid&7
\end{pmatrix}.
\]

Dấu phân cách chỉ để đọc. Bảng số mở rộng có hai hàng, bốn cột; không phải một hệ có bốn ẩn chỉ vì đã thêm cột vế phải.

Chưa cần giải hệ để kiểm tra được tính đúng của kích thước và cách đặt hệ số. Những kiểm tra này ngăn nhiều lỗi trước các bước khử sau đó.

## 13. Bảng dữ liệu và ma trận kề của đồ thị

### 13.1. Bảng đặc trưng

Một ma trận \(X\in\mathbb R^{N\times d}\) có thể dùng:

- \(N\) hàng cho các quan sát.
- \(d\) cột cho các đặc trưng theo cùng thứ tự.

Một cột có thể là thời gian, một cột là dung lượng và một cột là số lần thử. Các phép cộng, đổi thang hoặc nhân cần được diễn giải theo ý nghĩa đó.

Chuyển vị bảng đổi vai trò hàng–cột trong cách lưu. Nó không tự thay đổi câu hỏi hoặc làm các đặc trưng có cùng đơn vị.

### 13.2. Ma trận kề

Với đồ thị có ba đỉnh theo thứ tự \(1,2,3\), trong đó có cạnh \(1-2\) và \(2-3\), ma trận kề vô hướng đơn là:

\[
A_G=\begin{pmatrix}
0&1&0\\
1&0&1\\
0&1&0
\end{pmatrix}.
\]

Phần tử \((i,j)\) bằng 1 khi hai đỉnh kề nhau, bằng 0 nếu không.

Ma trận đối xứng vì cạnh vô hướng xuất hiện theo cả hai chiều đọc. Đường chéo bằng 0 vì mô hình này không có khuyên.

Với đồ thị có hướng, nếu quy ước \(a_{ij}=1\) khi có cung từ \(i\) đến \(j\), ma trận nói chung không đối xứng. Chuyển vị tương ứng đổi hướng mọi cung theo chính quy ước đó.

Các đỉnh cần giữ cùng thứ tự ở hàng và cột. Đổi nhãn hoặc thứ tự đỉnh có thể đổi bảng số mà vẫn mô tả một cấu trúc đồ thị tương ứng; đó là vấn đề biểu diễn, không phải sự bằng nhau phần tử của cùng ma trận đã cố định thứ tự.

## 14. Kích thước định hướng các phép toán

Các phép toán chi tiết sẽ được phát triển sau, nhưng ngay từ đầu có thể kiểm tra hình dạng:

| Phép toán | Điều kiện kích thước | Kích thước kết quả |
|---|---|---|
| \(A+B\) | Cùng \(m\times n\) | \(m\times n\) |
| \(cA\) | \(c\) là vô hướng | Như \(A\) |
| \(A^T\) | Mọi \(A\in\mathbb R^{m\times n}\) | \(n\times m\) |
| \(AB\) | \(A:m\times n\), \(B:n\times p\) | \(m\times p\) |
| \(A\mathbf x\) | \(A:m\times n\), \(\mathbf x:n\times1\) | \(m\times1\) |

Nhân ma trận không yêu cầu cả hai phải vuông. Điều quyết định là hai kích thước bên trong phải khớp.

Ví dụ, \((2\times3)(3\times4)\) hợp lệ và cho ma trận \(2\times4\). Đổi thứ tự thành \((3\times4)(2\times3)\) thì không hợp lệ vì 4 khác 2.

Ngay cả khi cả hai thứ tự đều nhân được, không được mặc định \(AB=BA\). Ma trận mô tả những phép biến đổi hoặc quan hệ có thứ tự; phép nhân của chúng có những quy tắc khác phép nhân vô hướng.

Một kiểm tra kích thước đạt chỉ cho phép thực hiện phép toán về hình dạng. Tính có ý nghĩa về đơn vị, đặc trưng và quy ước vẫn cần được xác nhận riêng.

## 15. Mảng hai chiều trong Java không tự là một ma trận chữ nhật

Một biểu diễn thường dùng là `double[][]`. Tuy nhiên, đây là mảng các mảng. Những hàng có thể dài khác nhau hoặc một hàng có thể là `null`.

Ví dụ:

```java
double[][] values = {
    {1.0, 2.0, 3.0},
    {4.0, 5.0}
};
```

Đây là một cấu trúc mảng hợp lệ trong Java, nhưng không biểu diễn ma trận chữ nhật theo định nghĩa đang dùng.

Một kiểm tra hình dạng cơ bản, theo quy ước chỉ nhận số hàng và số cột dương, có thể viết:

```java
public static int[] shape(double[][] matrix) {
    if (matrix == null || matrix.length == 0) {
        throw new IllegalArgumentException("Expected non-empty matrix");
    }
    if (matrix[0] == null || matrix[0].length == 0) {
        throw new IllegalArgumentException("Expected non-empty rows");
    }

    int rows = matrix.length;
    int columns = matrix[0].length;

    for (int i = 0; i < rows; i++) {
        if (matrix[i] == null || matrix[i].length != columns) {
            throw new IllegalArgumentException("Expected rectangular rows");
        }
    }

    return new int[] {rows, columns};
}
```

Hàm chỉ kiểm tra hình dạng, không xác minh mọi giá trị là số thực hữu hạn hoặc kiểm tra loại ma trận. Nếu ứng dụng dùng `NaN`, vô cực hoặc có đơn vị cụ thể, cần một chính sách dữ liệu riêng.

### 15.1. Chỉ số toán học và chỉ số lập trình

Trong bài, chỉ số bắt đầu từ 1. Trong mảng Java, chỉ số bắt đầu từ 0:

\[
\boxed{a_{ij}\quad\longleftrightarrow\quad\texttt{matrix[i - 1][j - 1]}.}
\]

Ví dụ \(a_{23}=5\) của ma trận xuyên suốt nằm ở `matrix[1][2]`.

### 15.2. Chi phí kiểm tra phụ thuộc thông tin cần đọc

Kiểm tra các hàng có cùng độ dài như trên chỉ cần duyệt \(m\) hàng và xem độ dài, nên tốn \(O(m)\), không đọc mọi phần tử.

Ngược lại:

- Kiểm tra mọi phần tử bằng 0 cần \(O(mn)\) trong trường hợp tổng quát.
- Chuyển vị một ma trận đặc đọc và ghi \(mn\) phần tử, tốn \(O(mn)\).
- Kiểm tra đối xứng có thể chỉ so những cặp phía trên đường chéo, vẫn có chi phí \(O(n^2)\) theo bậc tăng trưởng.

Nếu cấu trúc đã được bảo đảm bởi cách biểu diễn, có thể không cần quét một bảng đặc để xác nhận lại. Ví dụ, một kiểu lưu chỉ các phần tử chéo đã mã hóa sẵn điều kiện ngoài chéo bằng 0.

### 15.3. Cấu trúc chính xác và cấu trúc gần đúng

Một ma trận số thực máy có thể gần đối xứng nhưng không bằng chuyển vị từng bit. Tương tự, một phần tử đáng lẽ bằng 0 sau tính toán có thể còn phần dư nhỏ.

Cần nêu đang kiểm tra loại chính xác của dữ liệu được cho hay chấp nhận một mức sai số. Dung sai phải gắn với thang giá trị và mục tiêu, không dùng một ngưỡng cố định tùy ý cho mọi bài toán.

## 16. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Kích thước \(m\times n\) là \(m\) cột, \(n\) hàng | Quy ước là hàng trước, cột sau. |
| Cùng số phần tử thì cùng kích thước | \(2\times3\) khác \(3\times2\). |
| Mọi phần tử bằng 1 là ma trận đơn vị | Đơn vị có 1 trên đường chéo và 0 ngoài đường chéo. |
| Ma trận chéo phải có mọi phần tử chéo khác 0 | Các phần tử chéo được phép bằng 0. |
| Ma trận vuông tự có nghịch đảo | Hình dạng vuông là điều kiện cần, không đủ cho nghịch đảo hai phía. |
| Tam giác trên không được có 0 ở phía trên | Chỉ có vùng dưới đường chéo bị bắt buộc bằng 0. |
| Đối xứng và trực giao là cùng điều kiện | Một loại so với chuyển vị, loại kia kiểm tra tích với chuyển vị. |
| Các loại ma trận loại trừ nhau | Một ma trận có thể đồng thời thuộc nhiều loại. |
| Ma trận thưa lưu bằng mảng đặc sẽ tự dùng ít bộ nhớ | Cần một cách biểu diễn khai thác vị trí khác 0. |
| Chuyển vị chính là nghịch đảo | Chuyển vị luôn tồn tại, nghịch đảo có điều kiện khác. |
| `double[][]` luôn chữ nhật | Java cho phép các hàng có độ dài khác nhau hoặc `null`. |
| Khớp kích thước là đủ để phép toán có nghĩa | Còn cần giữ thứ tự, đơn vị và ngữ nghĩa của hàng–cột. |

## 17. Bài tập tự kiểm tra

### Bài 1: Đọc phần tử

Cho \(A=\begin{pmatrix}1&0&-2\\3&4&5\end{pmatrix}\). Nêu kích thước, \(a_{13}\), \(a_{22}\), cột thứ hai và kích thước \(A^T\).

**Gợi ý đối chiếu:** Kích thước \(2\times3\), các phần tử -2 và 4, cột \((0,4)^T\), chuyển vị \(3\times2\).

### Bài 2: Nhận diện nhiều loại

Ma trận \(D=\operatorname{diag}(2,2,2)\) thuộc các loại chéo, vô hướng, đối xứng, đơn vị, trực giao nào?

**Gợi ý đối chiếu:** Nó chéo, vô hướng và đối xứng. Không là đơn vị vì phần tử chéo bằng 2; không trực giao vì \(D^TD=4I\).

### Bài 3: Tam giác

Ma trận \(U=\begin{pmatrix}1&0&2\\0&3&0\\0&0&0\end{pmatrix}\) có là tam giác trên không? Có là chéo không?

**Gợi ý đối chiếu:** Có là tam giác trên vì mọi phần tử dưới đường chéo bằng 0. Không là chéo vì phần tử \(u_{13}=2\) ở ngoài đường chéo.

### Bài 4: Phản đối xứng

Tìm \(a,b\) để \(K=\begin{pmatrix}a&3\\b&0\end{pmatrix}\) phản đối xứng trên \(\mathbb R\).

**Gợi ý đối chiếu:** \(a=0,b=-3\), từ điều kiện \(K^T=-K\).

### Bài 5: Kích thước phép nhân

Nếu \(A\) có kích thước \(4\times2\), \(B\) có kích thước \(2\times3\), \(AB\) và \(BA\) có hợp lệ không?

**Gợi ý đối chiếu:** \(AB\) hợp lệ và có kích thước \(4\times3\). \(BA\) không hợp lệ vì 3 cột của \(B\) không khớp 4 hàng của \(A\).

### Bài 6: Ma trận đơn vị đúng cấp

Với \(A\in\mathbb R^{2\times5}\), điền cấp vào \(I_{?}A=A=AI_{?}\).

**Gợi ý đối chiếu:** \(I_2A=A=AI_5\).

### Bài 7: Bảng kề

Vì sao ma trận kề của đồ thị vô hướng đơn không có khuyên đối xứng và có đường chéo bằng 0?

**Gợi ý đối chiếu:** Cạnh \(i-j\) xuất hiện tương đương cạnh \(j-i\), cho đối xứng. Không có cạnh từ một đỉnh về chính nó, cho các phần tử chéo bằng 0.

### Bài 8: Mảng và ma trận

Một `double[][]` có hàng đầu dài 3, hàng sau dài 2. Có thể gọi nó là ma trận \(2\times3\) theo quy ước bài này không?

**Gợi ý đối chiếu:** Không. Cấu trúc không chữ nhật; cần một quy tắc khác hoặc sửa dữ liệu trước khi biểu diễn ma trận \(2\times3\).

## 18. Những điều cần nắm vững

Ma trận \(m\times n\) có \(m\) hàng và \(n\) cột; phần tử \(a_{ij}\) dùng chỉ số hàng trước, cột sau. Hình dạng và thứ tự là một phần của đối tượng, quyết định việc các phép toán có hợp lệ hay không.

Những loại như không, chéo, vô hướng, đơn vị, tam giác, đối xứng và trực giao được xác định bằng điều kiện chính xác trên phần tử hoặc phép chuyển vị, phép nhân. Chúng không loại trừ nhau và không tự kéo theo mọi tính chất khác như khả nghịch.

Trong ứng dụng, ma trận còn cần nhãn, đơn vị và quy ước biểu diễn; trong chương trình, mảng hai chiều chưa tự bảo đảm cấu trúc chữ nhật. Nhận diện đúng hình dạng và loại ma trận là bước nền tảng trước khi phân tích phép biến đổi, giải hệ tuyến tính hoặc tối ưu cách lưu và tính toán.