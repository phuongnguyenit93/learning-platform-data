# Hợp thành ánh xạ và phép nhân ma trận

Một chương trình có thể đổi tọa độ đầu vào, co giãn kết quả rồi chiếu xuống một tập đặc trưng nhỏ hơn. Nếu mỗi bước là một ánh xạ tuyến tính, toàn bộ chuỗi cũng là một ánh xạ tuyến tính. Ma trận của chuỗi được tạo bằng **phép nhân ma trận**.

Cách nhìn này giải thích vì sao kích thước bên trong phải khớp, vì sao hàng nhân cột rồi cộng và vì sao thứ tự nhân thường không đổi được. Phép nhân ma trận được thiết kế để biểu diễn chính xác việc thực hiện một phép biến đổi sau một phép khác.

Trong chương **Ma trận và hệ tuyến tính**, bài học này xây dựng phép nhân từ hợp thành ánh xạ, kiểm tra bằng ví dụ tọa độ và phân tích các tính chất đại số cùng chi phí tính toán. Trong phần chính, mọi vectơ đầu vào được viết theo **cột** và mọi ma trận có phần tử thực.

## 1. Ma trận biểu diễn một ánh xạ tuyến tính

Một ma trận:

\[
A\in\mathbb R^{m\times n}
\]

xác định ánh xạ:

\[
T_A:\mathbb R^n\longrightarrow\mathbb R^m,
\qquad T_A(\mathbf x)=A\mathbf x.
\]

Kích thước cho biết:

- Có \(n\) thành phần đầu vào.
- Có \(m\) thành phần đầu ra.

Tọa độ thứ \(i\) của đầu ra là:

\[
(A\mathbf x)_i=\sum_{j=1}^{n}a_{ij}x_j.
\]

Mỗi hàng là một bộ hệ số dùng để tạo một tọa độ đầu ra. Đồng thời, nếu \(\mathbf a_j\) là cột thứ \(j\) của \(A\), thì:

\[
A\mathbf x=x_1\mathbf a_1+\cdots+x_n\mathbf a_n.
\]

Hai cách đọc hàng và cột mô tả cùng phép tính.

### 1.1. Vì sao ánh xạ này tuyến tính?

Với các vectơ \(\mathbf u,\mathbf v\) và vô hướng \(a,b\):

\[
\boxed{A(a\mathbf u+b\mathbf v)=aA\mathbf u+bA\mathbf v.}
\]

Đẳng thức được kiểm tra theo từng tọa độ bằng quy tắc phân phối của số thực. Đặc biệt, \(A\mathbf0=\mathbf0\).

Không phải mọi hàm biến đổi dữ liệu đều có dạng này. Hàm bình phương từng tọa độ hoặc phép tịnh tiến khác 0 nói chung không là ánh xạ tuyến tính trên cùng không gian đầu vào.

## 2. Hợp thành: thực hiện A trước rồi B

Giả sử:

\[
T_A:\mathbb R^n\to\mathbb R^m,
\qquad
T_B:\mathbb R^m\to\mathbb R^p,
\]

với:

\[
A:m\times n,
\qquad B:p\times m.
\]

Đầu ra của \(T_A\) nằm trong đúng không gian mà \(T_B\) nhận. Hợp thành là:

\[
(T_B\circ T_A)(\mathbf x)=T_B(T_A(\mathbf x))=B(A\mathbf x).
\]

Ma trận của hợp thành được định nghĩa là \(BA\), thỏa:

\[
\boxed{(BA)\mathbf x=B(A\mathbf x).}
\]

Vì vậy, với quy ước vectơ cột:

\[
\boxed{\text{Thực hiện A trước, B sau}\quad\Longleftrightarrow\quad BA.}
\]

Ma trận đứng gần vectơ đầu vào nhất được áp dụng trước. Thứ tự này khớp cách đọc hợp thành hàm: trong \(T_B\circ T_A\), \(T_A\) được thực hiện trước.

### Sơ đồ kích thước

\[
\mathbb R^n
\xrightarrow{\ A\ }
\mathbb R^m
\xrightarrow{\ B\ }
\mathbb R^p.
\]

Ma trận hợp thành có kích thước:

\[
\boxed{BA\in\mathbb R^{p\times n}.}
\]

Hai kích thước trung gian \(m\) phải khớp. Kích thước kết quả giữ số đầu ra cuối cùng và số đầu vào ban đầu.

## 3. Suy ra công thức phần tử của tích

Đặt \(C=BA\), với các kích thước như trên. Gọi \(\mathbf y=A\mathbf x\), rồi \(\mathbf z=B\mathbf y\).

Ta có:

\[
y_r=\sum_{j=1}^{n}a_{rj}x_j,
\]

và:

\[
\begin{aligned}
z_i
&=\sum_{r=1}^{m}b_{ir}y_r\\
&=\sum_{r=1}^{m}b_{ir}\left(\sum_{j=1}^{n}a_{rj}x_j\right)\\
&=\sum_{j=1}^{n}\left(\sum_{r=1}^{m}b_{ir}a_{rj}\right)x_j.
\end{aligned}
\]

Muốn \(\mathbf z=C\mathbf x\) với mọi \(\mathbf x\), hệ số của \(x_j\) trong tọa độ đầu ra thứ \(i\) phải là:

\[
\boxed{c_{ij}=\sum_{r=1}^{m}b_{ir}a_{rj}.}
\]

Đó là tích vô hướng giữa **hàng thứ i của B** và **cột thứ j của A**.

Không phải chỉ nhân các phần tử có cùng vị trí. Tổng theo chỉ số trung gian \(r\) gom mọi đóng góp đi qua các tọa độ trung gian.

### Công thức với ký hiệu AB quen thuộc

Nếu thay cách đặt tên để:

\[
A:m\times n,
\qquad B:n\times p,
\]

thì:

\[
\boxed{(AB)_{ij}=\sum_{r=1}^{n}a_{ir}b_{rj},\qquad AB:m\times p.}
\]

Cùng một quy tắc hàng–cột, chỉ đổi tên vai trò. Để tránh nhầm, luôn viết kích thước của các ma trận trong chính biểu thức đang dùng.

## 4. Cách đọc theo các cột của ma trận đầu vào

Gọi \(\mathbf a_j\) là cột thứ \(j\) của \(A\). Khi \(\mathbf e_j\) là vectơ cơ sở chuẩn của \(\mathbb R^n\):

\[
A\mathbf e_j=\mathbf a_j.
\]

Hợp thành cho:

\[
(BA)\mathbf e_j=B\mathbf a_j.
\]

Vì tích với \(\mathbf e_j\) lấy cột thứ \(j\), suy ra:

\[
\boxed{BA=\begin{pmatrix}B\mathbf a_1&\cdots&B\mathbf a_n\end{pmatrix}.}
\]

Nói cách khác, nhân \(B\) vào bên trái của \(A\) là áp dụng \(B\) cho từng cột của \(A\).

Một ánh xạ tuyến tính được xác định hoàn toàn bởi ảnh của các vectơ cơ sở. Vì vậy, nếu hai ma trận cùng kích thước cho cùng đầu ra trên mọi \(\mathbf e_j\), các cột tương ứng bằng nhau và hai ma trận bằng nhau.

Đây là lý do một ma trận hợp thành được xác định duy nhất bởi yêu cầu \((BA)\mathbf x=B(A\mathbf x)\) với mọi đầu vào.

## 5. Ví dụ ma trận chữ nhật đầy đủ

Cho:

\[
A=\begin{pmatrix}
1&0&2\\
0&1&-1
\end{pmatrix}\in\mathbb R^{2\times3},
\]

\[
B=\begin{pmatrix}
1&1\\
2&0\\
0&1
\end{pmatrix}\in\mathbb R^{3\times2}.
\]

Ánh xạ \(A\) nhận ba thành phần và trả hai thành phần. Ánh xạ \(B\) nhận hai thành phần và trả ba thành phần.

### 5.1. Nhân B với A

Theo hàng–cột:

\[
\boxed{
BA=\begin{pmatrix}
1&1&1\\
2&0&4\\
0&1&-1
\end{pmatrix}.
}
\]

Ví dụ, phần tử hàng 1 cột 3 là:

\[
1\cdot2+1\cdot(-1)=1.
\]

Phần tử hàng 2 cột 1 là:

\[
2\cdot1+0\cdot0=2.
\]

Kích thước kết quả là \(3\times3\), phù hợp chuỗi:

\[
\mathbb R^3\xrightarrow A\mathbb R^2\xrightarrow B\mathbb R^3.
\]

### 5.2. Kiểm tra bằng một đầu vào cụ thể

Chọn:

\[
\mathbf x=\begin{pmatrix}1\\2\\3\end{pmatrix}.
\]

Làm từng bước:

\[
A\mathbf x=\begin{pmatrix}7\\-1\end{pmatrix},
\]

\[
B(A\mathbf x)=\begin{pmatrix}6\\14\\-1\end{pmatrix}.
\]

Nhân trực tiếp ma trận hợp thành:

\[
(BA)\mathbf x
=\begin{pmatrix}
1+2+3\\
2+0+12\\
0+2-3
\end{pmatrix}
=\begin{pmatrix}6\\14\\-1\end{pmatrix}.
\]

Kết quả khớp. Một ví dụ đầu vào giúp đối chiếu số học; đẳng thức cho mọi đầu vào đã được chứng minh bằng công thức phần tử ở trên.

### 5.3. Đổi thứ tự cho một ánh xạ khác

Trong ví dụ này, \(AB\) cũng tồn tại:

\[
AB=\begin{pmatrix}
1&3\\
2&-1
\end{pmatrix}\in\mathbb R^{2\times2}.
\]

Nhưng nó biểu diễn chuỗi:

\[
\mathbb R^2\xrightarrow B\mathbb R^3\xrightarrow A\mathbb R^2.
\]

Không chỉ các giá trị khác: miền đầu vào và đầu ra còn khác với \(BA\). Không có cơ sở để coi hai tích là cùng một phép biến đổi.

## 6. Phép nhân ma trận thường không giao hoán

Ngay cả khi cả hai ma trận cùng vuông và hai thứ tự đều hợp lệ, thường:

\[
AB\ne BA.
\]

### Ví dụ quay và co giãn không đều

Trong mặt phẳng, đặt:

\[
R=\begin{pmatrix}0&-1\\1&0\end{pmatrix},
\qquad
S=\begin{pmatrix}2&0\\0&1\end{pmatrix}.
\]

\(R\) quay \(90^\circ\) ngược chiều kim đồng hồ trong hệ trục chuẩn; \(S\) giãn tọa độ ngang gấp đôi và giữ tọa độ dọc.

Thực hiện \(S\) trước, \(R\) sau:

\[
RS=\begin{pmatrix}0&-1\\2&0\end{pmatrix}.
\]

Thực hiện \(R\) trước, \(S\) sau:

\[
SR=\begin{pmatrix}0&-2\\1&0\end{pmatrix}.
\]

Với \(\mathbf x=(1,0)^T\):

\[
RS\mathbf x=(0,2)^T,
\qquad
SR\mathbf x=(0,1)^T.
\]

Co giãn trước khi quay và co giãn sau khi quay tác động lên những hướng khác nhau.

Một số cặp đặc biệt có giao hoán, chẳng hạn một ma trận với ma trận đơn vị phù hợp, hoặc các ma trận chéo cùng kích thước. Nhưng đó là tính chất cần được xác lập, không phải quy tắc chung của phép nhân.

## 7. Tính kết hợp và quy tắc phân phối

### 7.1. Phép nhân có tính kết hợp

Khi kích thước khớp:

\[
\boxed{C(BA)=(CB)A.}
\]

Cả hai ma trận áp dụng lên \(\mathbf x\) đều cho:

\[
C(B(A\mathbf x)).
\]

Hợp thành hàm có tính kết hợp; các ma trận của cùng một ánh xạ trong các cơ sở đã chọn phải bằng nhau.

Cũng có thể chứng minh trực tiếp bằng việc đổi thứ tự hai tổng hữu hạn trong công thức phần tử.

Tính kết hợp cho phép thay dấu ngoặc, **không cho phép đổi thứ tự**. \(CBA\) luôn áp dụng \(A\), rồi \(B\), rồi \(C\) theo quy ước vectơ cột, dù chọn cách nhóm nào để tính tích.

### 7.2. Phân phối qua phép cộng

Với các kích thước tương thích:

\[
\boxed{B(A_1+A_2)=BA_1+BA_2,}
\]

\[
\boxed{(B_1+B_2)A=B_1A+B_2A.}
\]

Ví dụ, vế đầu của đẳng thức thứ nhất áp dụng lên \(\mathbf x\):

\[
B(A_1\mathbf x+A_2\mathbf x)
=BA_1\mathbf x+BA_2\mathbf x,
\]

do \(B\) tuyến tính.

### 7.3. Vô hướng có thể đưa ra ngoài

Với \(a\in\mathbb R\):

\[
B(aA)=a(BA)=(aB)A.
\]

Đây là việc nhân mọi hệ số của một bước với cùng vô hướng, khác với phép đổi thứ tự hai ma trận tùy ý.

### 7.4. Ma trận đơn vị và ma trận không

Với \(A:m\times n\):

\[
I_mA=A=AI_n.
\]

Nếu một bước của chuỗi là ánh xạ không, toàn bộ chuỗi tương thích có đầu ra bằng 0. Nhưng chiều ngược lại không đúng: tích bằng 0 chưa buộc một ma trận thành phần bằng 0.

## 8. Tích bằng 0 và mất thông tin ở bước trung gian

Cho hai phép chiếu:

\[
P_x=\begin{pmatrix}1&0\\0&0\end{pmatrix},
\qquad
P_y=\begin{pmatrix}0&0\\0&1\end{pmatrix}.
\]

Không ma trận nào bằng 0. Nhưng:

\[
\boxed{P_yP_x=0.}
\]

Bước đầu chỉ giữ thành phần ngang; bước sau chỉ giữ thành phần dọc của kết quả trung gian, vốn đã bằng 0. Toàn bộ đầu ra biến mất.

Đây là cơ chế hình học của một tích không bằng 0 ở từng thành phần nhưng bằng 0 sau hợp thành: ảnh của bước đầu nằm trong tập những đầu vào bị bước sau đưa về 0.

### 8.1. Một nghịch đảo một phía chưa đủ trong hình dạng chữ nhật

Đặt:

\[
A=\begin{pmatrix}1&0\end{pmatrix},
\qquad
B=\begin{pmatrix}1\\0\end{pmatrix}.
\]

Ta có:

\[
AB=I_1,
\]

nhưng:

\[
BA=\begin{pmatrix}1&0\\0&0\end{pmatrix}\ne I_2.
\]

Nhúng một số thành vectơ \((x,0)\) rồi đọc tọa độ đầu tiên khôi phục số ban đầu. Nhưng đọc tọa độ đầu tiên của một vectơ bất kỳ rồi nhúng lại không khôi phục được tọa độ thứ hai đã mất.

Không suy “đảo được cả hai chiều” chỉ từ một tích bằng đơn vị khi các không gian đầu vào khác nhau.

### 8.2. Không khử ma trận tùy ý như khử một số khác 0

Từ \(AB=AC\), không tự suy \(B=C\). Nếu \(A\) xóa một hướng, hai đầu ra khác nhau của \(B,C\) theo hướng đó có thể bị \(A\) xóa giống nhau.

Muốn khử \(A\) bên trái cần một điều kiện phù hợp, chẳng hạn ánh xạ \(A\) đơn ánh trên toàn miền liên quan hoặc có nghịch đảo trái. Hình dạng đúng và \(A\ne0\) riêng lẻ chưa đủ.

## 9. Chuyển vị và nghịch đảo đảo thứ tự

### 9.1. Chuyển vị của tích

Với tích \(BA\) hợp lệ:

\[
\boxed{(BA)^T=A^TB^T.}
\]

Để kiểm tra bằng phần tử:

\[
((BA)^T)_{ij}=(BA)_{ji}
=\sum_rb_{jr}a_{ri}.
\]

Trong khi:

\[
(A^TB^T)_{ij}
=\sum_r(A^T)_{ir}(B^T)_{rj}
=\sum_ra_{ri}b_{jr},
\]

hai tổng bằng nhau vì các phần tử là số thực.

Đổi thứ tự ở công thức này là một quy tắc chính xác, không phải bằng chứng phép nhân ma trận giao hoán.

### 9.2. Nghịch đảo của hợp thành

Nếu \(A,B\) vuông cùng cấp và đều khả nghịch:

\[
\boxed{(BA)^{-1}=A^{-1}B^{-1}.}
\]

Muốn hoàn tác “A trước, B sau”, phải hoàn tác B trước rồi A. Theo vectơ cột, thao tác đó được viết \(A^{-1}B^{-1}\).

Có thể kiểm tra:

\[
(A^{-1}B^{-1})(BA)
=A^{-1}(B^{-1}B)A=I.
\]

Tính kết hợp cho phép nhóm lại; các nghịch đảo tương ứng triệt tiêu theo đúng thứ tự.

Không áp công thức khi một ma trận không có nghịch đảo hai phía. Phép chuyển vị tồn tại rộng hơn nghịch đảo và không thể dùng thay nó một cách tùy ý.

## 10. Lặp một ánh xạ và lũy thừa ma trận

Nếu \(A\in\mathbb R^{n\times n}\), nó nhận và trả vectơ cùng không gian tọa độ. Có thể hợp thành với chính nó:

\[
A^2\mathbf x=A(A\mathbf x),
\]

\[
A^k\mathbf x=\underbrace{A(A(\cdots A}_{k\text{ lần}}(\mathbf x)\cdots)).
\]

Đặt:

\[
A^0=I_n.
\]

Lũy thừa ma trận không phải lấy lũy thừa từng phần tử. Nó mô tả áp dụng lặp một phép biến đổi.

Ví dụ, ma trận quay \(R\) ở trên có:

\[
R^2=-I,
\qquad R^4=I.
\]

Hai lần quay \(90^\circ\) cho quay \(180^\circ\), bốn lần trở lại hướng ban đầu.

Ma trận chữ nhật \(m\times n\) với \(m\ne n\) không thể tự nhân theo phép nhân ma trận thông thường vì miền ra không có cùng kích thước với miền vào.

Một ma trận vuông có thể được lũy thừa dù không khả nghịch. Chỉ các lũy thừa âm thông thường mới cần điều kiện có nghịch đảo.

## 11. Cơ sở trung gian phải khớp, không chỉ số chiều

Nếu các ma trận biểu diễn ánh xạ trong những cơ sở khác nhau, cần giữ đúng tên cơ sở ở từng đầu.

Giả sử:

- \(A\) nhận tọa độ theo cơ sở \(B_0\), trả tọa độ theo \(B_1\).
- \(B\) nhận tọa độ theo \(B_1\), trả tọa độ theo \(B_2\).

Khi đó \(BA\) biểu diễn hợp thành từ tọa độ \(B_0\) sang tọa độ \(B_2\).

Nếu ma trận bước sau lại nhận tọa độ theo cơ sở \(C_1\), cần một phép chuyển tọa độ \(P\) từ \(B_1\) sang \(C_1\). Chuỗi đúng trở thành:

\[
\boxed{BPA.}
\]

Kích thước của \(BA\) có thể vẫn nhân được khi hai cơ sở trung gian cùng chiều, nhưng kết quả sẽ sai ý nghĩa nếu bỏ phép chuyển tọa độ cần thiết.

Tình huống tương tự xuất hiện với đơn vị đo, thứ tự đặc trưng hoặc quy ước trục màn hình. Một ma trận không tự mang nhãn của các tọa độ; ứng dụng phải giữ những giao ước đó.

### Quy ước vectơ hàng

Nếu một hệ thống dùng vectơ hàng và viết bước đầu là \(\mathbf xA\), bước sau là \((\mathbf xA)B\), toàn chuỗi được viết \(\mathbf x(AB)\). Kích thước và cách đặt ma trận đã theo quy ước khác.

Điều đó không mâu thuẫn với quy tắc vectơ cột. Cần chọn một quy ước và dùng nhất quán, không lấy thứ tự của quy ước này trộn với hình dạng ma trận của quy ước kia.

## 12. Tịnh tiến và tọa độ thuần nhất

Phép biến đổi:

\[
f(\mathbf x)=M\mathbf x+\mathbf b
\]

với \(\mathbf b\ne0\) là affine, không tuyến tính trên cùng không gian, vì:

\[
f(0)=\mathbf b\ne0.
\]

Tuy nhiên, có thể biểu diễn phép affine bằng ma trận trên tọa độ mở rộng. Trong hai chiều, viết điểm \((x,y)\) thành:

\[
\widetilde{\mathbf x}=\begin{pmatrix}x\\y\\1\end{pmatrix}.
\]

Với \(M=(m_{ij})\) và \(\mathbf b=(b_1,b_2)^T\), đặt:

\[
\widetilde M=\begin{pmatrix}
m_{11}&m_{12}&b_1\\
m_{21}&m_{22}&b_2\\
0&0&1
\end{pmatrix}.
\]

Khi đó:

\[
\widetilde M\widetilde{\mathbf x}
=\begin{pmatrix}M\mathbf x+\mathbf b\\1\end{pmatrix}.
\]

Phép nhân các ma trận mở rộng mô tả đúng chuỗi các phép affine, theo cùng quy tắc áp dụng ma trận bên phải trước.

Không có mâu thuẫn với tính chất ánh xạ ma trận đưa vectơ không về 0: điểm gốc hai chiều được biểu diễn bởi \((0,0,1)^T\), không phải vectơ không của \(\mathbb R^3\).

Các tọa độ có thành phần cuối bằng 1 tạo một miền affine, không phải không gian con của \(\mathbb R^3\). Biểu diễn mở rộng là một cách mã hóa điểm để dùng phép nhân ma trận, không biến mọi phép tịnh tiến thành tuyến tính trên mặt phẳng ban đầu.

## 13. Thuật toán nhân trực tiếp và chi phí

Với \(A:m\times n\), \(B:n\times p\), có thể tính \(C=AB\) bằng ba vòng lặp:

```text
function multiply(A, B):
    kiểm tra A, B là ma trận chữ nhật
    m = số hàng A
    n = số cột A
    kiểm tra số hàng B bằng n
    p = số cột B

    C = ma trận 0 kích thước m x p

    for i = 1 .. m:
        for j = 1 .. p:
            total = 0
            for r = 1 .. n:
                total = total + A[i, r] * B[r, j]
            C[i, j] = total

    return C
```

Có \(mp\) phần tử đầu ra. Mỗi phần tử dùng \(n\) phép nhân và khoảng \(n-1\) phép cộng theo công thức tổng, nên chi phí số học theo cách trực tiếp là:

\[
\boxed{O(mnp).}
\]

Ma trận kết quả cần \(O(mp)\) giá trị lưu. Ngoài đầu vào và kết quả, biến tổng tạm dùng bộ nhớ hằng trong thuật toán này.

Nếu \(A,B\) là ma trận thưa, chéo hoặc có cấu trúc khác, có thể tận dụng để bỏ các phép tính không cần thiết. Nhưng phép nhân có thể tạo nhiều phần tử khác 0 hơn các đầu vào, nên không mặc định kết quả vẫn thưa.

### Nhân theo từng phần tử là phép khác

Nếu hai ma trận cùng hình dạng, nhân các phần tử cùng vị trí cho tích Hadamard. Phép đó giữ hình dạng và không nói chung biểu diễn hợp thành các ánh xạ tuyến tính.

Một phép nhân mảng trong chương trình có thể mặc định là Hadamard hoặc phép khác tùy giao diện. Cần kiểm tra toán tử thực sự thực hiện quy tắc nào, không suy từ một ký hiệu ngắn.

## 14. Tính kết hợp không có nghĩa mọi cách tính tốn như nhau

Cho:

\[
A:1000\times10,
\quad B:10\times1000,
\quad C:1000\times1.
\]

Hai cách nhóm \((AB)C\) và \(A(BC)\) cho cùng kết quả trong số học thực chính xác, nhưng chi phí khác nhau.

### 14.1. Tính AB trước

\(AB\) có kích thước \(1000\times1000\), cần khoảng:

\[
1000\cdot10\cdot1000=10^7
\]

phép nhân. Nhân tiếp với \(C\) cần khoảng \(10^6\) phép nhân. Tổng khoảng 11 triệu, cùng ma trận trung gian một triệu phần tử.

### 14.2. Tính BC trước

\(BC\) có kích thước \(10\times1\), cần khoảng:

\[
10\cdot1000\cdot1=10^4
\]

phép nhân. Nhân tiếp với \(A\) cần thêm \(10^4\). Tổng khoảng 20.000, cùng ma trận trung gian chỉ 10 phần tử.

Không đổi thứ tự ma trận, chỉ đổi ngoặc đã tạo khác biệt lớn về thời gian và bộ nhớ. Đây là cơ sở của bài toán chọn thứ tự nhóm một chuỗi phép nhân ma trận.

### 14.3. Áp dụng chuỗi lên một vectơ hay tạo ma trận hợp thành?

Nếu chỉ cần \(B(A\mathbf x)\) cho một đầu vào, thường có thể tính hai tích ma trận–vectơ mà không tạo toàn bộ \(BA\).

Nếu chuỗi cố định được áp dụng cho rất nhiều đầu vào, tính trước ma trận hợp thành có thể có lợi. Quyết định phụ thuộc kích thước, cấu trúc thưa, số đầu vào, bộ nhớ và độ chính xác cần thiết.

Không có quy tắc “luôn nhân các ma trận trước” hoặc “luôn áp dụng từng bước” tối ưu cho mọi bài toán.

### 14.4. Số thực máy có sai số làm tròn

Tính kết hợp là đẳng thức của phép toán ma trận trên số thực chính xác. Với `double`, các cách nhóm tạo chuỗi phép cộng và nhân khác nhau nên kết quả có thể không giống từng bit.

Cách nhóm tốt về thời gian chưa tự tốt nhất về sai số. Khi độ chính xác là yêu cầu quan trọng, cần xét điều kiện bài toán và thuật toán số, không chỉ đếm số phép tính.

## 15. Quy trình kiểm tra một chuỗi ánh xạ

Có thể làm theo trình tự:

1. Viết miền vào và miền ra của từng bước.
2. Chọn quy ước vectơ cột hoặc hàng, dùng nhất quán.
3. Ghi kích thước và cơ sở ở hai đầu mỗi ma trận.
4. Sắp tích theo đúng thứ tự thực hiện, thêm chuyển tọa độ khi cần.
5. Tính các phần tử theo hàng–cột hoặc áp dụng lên từng cột.
6. Đối chiếu một số đầu vào, đồng thời giữ chứng minh hoặc cấu trúc bảo đảm cho mọi đầu vào.
7. Chọn dấu ngoặc để giảm chi phí mà không đổi thứ tự.
8. Nếu tính số, phân biệt đẳng thức toán học với mức sai số chấp nhận của chương trình.

Một kiểm tra đặc biệt hữu ích là thử các vectơ cơ sở chuẩn. Nếu hai ma trận cùng kích thước cho cùng ảnh trên mọi vectơ cơ sở, chúng bằng nhau. Thử một vectơ tùy ý riêng lẻ chỉ phát hiện được một số lỗi, không đủ chứng minh hai ma trận luôn bằng nhau.

## 16. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Thực hiện A rồi B luôn viết AB với vectơ cột | Hợp thành đúng là \(BA\), vì ma trận bên phải tác động trước. |
| Chỉ ma trận vuông mới nhân được | Ma trận chữ nhật nhân được khi kích thước trung gian khớp. |
| Nhân ma trận là nhân từng phần tử | Phải lấy tổng tích hàng–cột; nhân từng phần tử là phép khác. |
| Có thể đổi thứ tự vì phép nhân số thực giao hoán | Phép nhân ma trận thường không giao hoán. |
| Tính kết hợp cho phép đổi thứ tự các bước | Nó chỉ cho phép đổi dấu ngoặc. |
| Tích bằng 0 thì một ma trận thành phần bằng 0 | Hai phép chiếu khác 0 có thể hợp thành thành ánh xạ không. |
| Một tích bằng đơn vị bảo đảm nghịch đảo cả hai chiều trong mọi hình dạng | Ma trận chữ nhật có thể chỉ khôi phục được theo một chiều. |
| Chuyển vị tích không cần đảo thứ tự | Công thức đúng là \((BA)^T=A^TB^T\). |
| Khớp số chiều là đủ khi các bước dùng cơ sở khác nhau | Cần khớp cả cách biểu diễn trung gian hoặc thêm ma trận chuyển tọa độ. |
| Mọi phép tịnh tiến được biểu diễn bằng ma trận cùng chiều | Cần mô hình affine hoặc tọa độ mở rộng khi có phần dịch khác 0. |
| Các cách nhóm có cùng chi phí và cùng kết quả từng bit | Chi phí trung gian và sai số số học có thể khác nhiều. |

## 17. Bài tập tự kiểm tra

### Bài 1: Thứ tự hợp thành

\(A\) có kích thước \(2\times4\), \(B\) có kích thước \(3\times2\). Với vectơ cột, ma trận nào biểu diễn thực hiện A rồi B, và kích thước là gì?

**Gợi ý đối chiếu:** \(BA\), kích thước \(3\times4\), nhận \(\mathbb R^4\) và trả \(\mathbb R^3\).

### Bài 2: Công thức hàng–cột

Tính \(AB\) với:

\[
A=\begin{pmatrix}1&2\\0&1\end{pmatrix},
\qquad B=\begin{pmatrix}3&0\\1&4\end{pmatrix}.
\]

**Gợi ý đối chiếu:** \(AB=\begin{pmatrix}5&8\\1&4\end{pmatrix}\). Tích \(BA=\begin{pmatrix}3&6\\1&6\end{pmatrix}\) khác kết quả đó.

### Bài 3: Đọc theo cột

Nếu \(A\) có các cột \(\mathbf a_1,\mathbf a_2\), cột thứ hai của \(BA\) là gì?

**Gợi ý đối chiếu:** Là \(B\mathbf a_2\), ảnh của cột thứ hai qua bước B.

### Bài 4: Tích không

Hai ma trận \(P_x=\operatorname{diag}(1,0)\), \(P_y=\operatorname{diag}(0,1)\) có bằng 0 không? Tích \(P_yP_x\) bằng gì?

**Gợi ý đối chiếu:** Cả hai khác 0, nhưng tích bằng ma trận không vì bước sau xóa hướng còn lại của bước đầu.

### Bài 5: Chuyển vị

Nếu \(A:m\times n\), \(B:p\times m\), hai ma trận ở vế phải \((BA)^T=A^TB^T\) có kích thước nào?

**Gợi ý đối chiếu:** \(A^T:n\times m\), \(B^T:m\times p\), tích \(n\times p\), đúng với chuyển vị của \(BA:p\times n\).

### Bài 6: Hoàn tác chuỗi

Thực hiện A rồi B, với cả hai vuông và khả nghịch. Ma trận hoàn tác toàn chuỗi là \(B^{-1}A^{-1}\) hay \(A^{-1}B^{-1}\)?

**Gợi ý đối chiếu:** \(A^{-1}B^{-1}\). Theo vectơ cột, nó hoàn tác B trước rồi A.

### Bài 7: Một đầu vào chưa đủ

Hai ma trận cùng cho kết quả 0 trên vectơ không. Có chứng minh chúng biểu diễn cùng ánh xạ tuyến tính không?

**Gợi ý đối chiếu:** Không. Mọi ma trận đều đưa vectơ không về 0. Cần kiểm tra trên cả một cơ sở hoặc chứng minh đẳng thức tổng quát.

### Bài 8: Đổi dấu ngoặc

Cho \(A:100\times2\), \(B:2\times100\), \(C:100\times1\). Theo phép nhân trực tiếp, nhóm nào thường ít phép tính và ít bộ nhớ trung gian hơn?

**Gợi ý đối chiếu:** \(A(BC)\), vì \(BC\) chỉ là \(2\times1\), thay vì tạo \(AB\) kích thước \(100\times100\).

## 18. Những điều cần nắm vững

Phép nhân ma trận biểu diễn hợp thành các ánh xạ tuyến tính. Với vectơ cột, thực hiện A trước rồi B được viết \(BA\), có công thức phần tử là tổng tích hàng của B với cột của A.

Phép nhân có tính kết hợp và phân phối nhưng thường không giao hoán. Chuyển vị và nghịch đảo của một tích đảo thứ tự theo những điều kiện phù hợp. Tích bằng 0 hoặc đơn vị cần được đọc theo các không gian và hướng khôi phục thông tin, không theo trực giác khử vô hướng tùy ý.

Kích thước, cơ sở và đơn vị của trạng thái trung gian phải khớp. Trong chương trình, dấu ngoặc có thể làm thay đổi lớn chi phí và sai số dù biểu thức toán học tương đương. Giữ đồng thời cách nhìn ánh xạ và cách tính hàng–cột giúp thực hiện các chuỗi biến đổi đúng về cả ý nghĩa lẫn đại số.