# Ma trận biểu diễn ánh xạ tuyến tính

Một ánh xạ tuyến tính được xác định hoàn toàn bởi ảnh của các vectơ cơ sở. Ma trận gom những ảnh đó thành một bảng hệ số, giúp biến việc tác động lên một vectơ thành phép nhân với cột tọa độ.

Điểm cần giữ rõ là **ánh xạ**, **vectơ** và **biểu diễn tọa độ** không phải cùng một đối tượng. Cùng ánh xạ có thể có nhiều ma trận khi đổi cơ sở; một ma trận chữ nhật vẫn có thể biểu diễn một ánh xạ tuyến tính hoàn toàn hợp lệ. Bài học xây dựng công thức biểu diễn và giải thích cách các phép toán trên ánh xạ trở thành phép toán ma trận.

## 1. Từ tính tuyến tính đến một số hữu hạn dữ kiện

Cho V và W là các không gian vectơ hữu hạn chiều trên cùng trường \(\mathbb F\), với:

\[
\dim V=n,\qquad\dim W=m.
\]

Cho cơ sở có thứ tự:

\[
B=(b_1,\ldots,b_n)\quad\text{của V},
\]

\[
C=(c_1,\ldots,c_m)\quad\text{của W}.
\]

Xét ánh xạ tuyến tính \(T:V\to W\). Với mọi v, biểu diễn duy nhất theo B là:

\[
v=x_1b_1+\cdots+x_nb_n.
\]

Tính tuyến tính cho:

\[
\boxed{T(v)=x_1T(b_1)+\cdots+x_nT(b_n).}
\]

Do đó, sau khi biết \(T(b_1),\ldots,T(b_n)\), ta không cần định nghĩa riêng T trên từng vectơ còn lại. Những hệ số \(x_i\) ở đầu vào được giữ nguyên khi tổ hợp các ảnh cơ sở.

Mỗi \(T(b_j)\) lại có tọa độ duy nhất theo C. Ma trận biểu diễn ghi đúng những tọa độ đó.

## 2. Định nghĩa ma trận của ánh xạ theo hai cơ sở

Viết:

\[
T(b_j)=a_{1j}c_1+\cdots+a_{mj}c_m.
\]

Ma trận của T từ tọa độ B sang tọa độ C là:

\[
\boxed{
[T]_{C\leftarrow B}
=A=(a_{ij})
=\begin{pmatrix}
|&&|\\
[T(b_1)]_C&\cdots&[T(b_n)]_C\\
|&&|
\end{pmatrix}.
}
\]

Quy tắc cần nhớ là:

> Cột thứ j là tọa độ theo cơ sở đầu ra của ảnh vectơ cơ sở đầu vào thứ j.

Kích thước A là \(m\times n\):

- n cột vì miền có n vectơ cơ sở.
- m hàng vì mỗi ảnh có m tọa độ.

A không cần vuông. Nếu một phép biến đổi lấy bốn hệ số đa thức và trả về ba hệ số đạo hàm, ma trận tương ứng có ba hàng, bốn cột.

Với quy ước vectơ cột trong bài:

\[
[v]_B\in\mathbb F^{n\times1},
\qquad[T(v)]_C\in\mathbb F^{m\times1}.
\]

Mũi tên trong chỉ số nhắc rằng A nhận tọa độ B và tạo tọa độ C, không phải ngược lại.

## 3. Công thức biểu diễn và chứng minh

Định lý cơ bản là:

\[
\boxed{[T(v)]_C=A[v]_B.}
\]

Thật vậy, nếu \([v]_B=(x_1,\ldots,x_n)^{\mathsf T}\), thì:

\[
\begin{aligned}
T(v)
&=\sum_{j=1}^{n}x_jT(b_j)\\
&=\sum_{j=1}^{n}x_j\sum_{i=1}^{m}a_{ij}c_i\\
&=\sum_{i=1}^{m}\left(\sum_{j=1}^{n}a_{ij}x_j\right)c_i.
\end{aligned}
\]

Tọa độ thứ i của đầu ra là \(\sum_ja_{ij}x_j\), đúng bằng hàng i của A nhân với cột tọa độ đầu vào.

Có hai cách đọc phép nhân này:

| Cách nhìn | Nội dung |
|---|---|
| Theo cột | \(Ax=x_1a_1+\cdots+x_na_n\), tổ hợp các cột ảnh cơ sở |
| Theo hàng | \((Ax)_i=\sum_ja_{ij}x_j\), công thức cho từng tọa độ đầu ra |

Cách đọc theo cột giải thích ý nghĩa tuyến tính. Cách đọc theo hàng thuận tiện để tính và triển khai.

Sơ đồ tương ứng là:

```mermaid
flowchart LR
    V["v trong V"] -->|"T"| W["T(v) trong W"]
    V -->|"Lấy tọa độ theo B"| X["[v]_B"]
    X -->|"Nhân A"| Y["[T(v)]_C"]
    W -->|"Lấy tọa độ theo C"| Y
```

Hai đường đi cho cùng cột đầu ra. Ma trận giúp tính trong tọa độ mà vẫn phản ánh ánh xạ trên đối tượng ban đầu.

## 4. Ví dụ theo cơ sở chuẩn

Xét:

\[
T:\mathbb R^2\to\mathbb R^2,
\qquad T(x,y)=(2x+y,x-y).
\]

Cơ sở chuẩn là \(e_1=(1,0)\), \(e_2=(0,1)\). Ta tính:

\[
T(e_1)=(2,1),\qquad T(e_2)=(1,-1).
\]

Đặt hai ảnh làm cột:

\[
\boxed{A=\begin{pmatrix}2&1\\1&-1\end{pmatrix}.}
\]

Với \(v=(5,1)\):

\[
Av=\begin{pmatrix}2&1\\1&-1\end{pmatrix}
\begin{pmatrix}5\\1\end{pmatrix}
=\begin{pmatrix}11\\4\end{pmatrix},
\]

đúng với \(T(5,1)=(11,4)\).

Trong trường hợp dùng cơ sở chuẩn, ta thường bỏ các nhãn tọa độ và viết ngắn \(T(v)=Av\). Cách viết này hợp lệ nhờ đã đồng nhất vectơ với cột tọa độ chuẩn. Khi dùng cơ sở khác, bỏ nhãn có thể tạo hiểu nhầm.

### 4.1. Ví dụ ma trận chữ nhật

Cho:

\[
S:\mathbb R^3\to\mathbb R^2,
\qquad S(x,y,z)=(x+z,y+z).
\]

Theo cơ sở chuẩn:

\[
[S]=\begin{pmatrix}1&0&1\\0&1&1\end{pmatrix}.
\]

Ba cột tương ứng ảnh của ba vectơ cơ sở miền; mỗi cột có hai thành phần. Đây là một ma trận \(2\times3\), biểu diễn việc chuyển từ ba tọa độ đầu vào sang hai tọa độ đầu ra.

## 5. Ví dụ đổi cả cơ sở miền và cơ sở đối miền

Giữ ánh xạ \(T(x,y)=(2x+y,x-y)\), nhưng chọn:

\[
B=(b_1,b_2)=((1,1),(1,-1))
\]

cho miền, và:

\[
C=(c_1,c_2)=((1,0),(1,1))
\]

cho đối miền.

Tính ảnh các vectơ B:

\[
T(b_1)=(3,0)=3c_1+0c_2,
\]

\[
T(b_2)=(1,2)=-c_1+2c_2.
\]

Vậy:

\[
\boxed{[T]_{C\leftarrow B}
=\begin{pmatrix}3&-1\\0&2\end{pmatrix}.}
\]

Với \(v=(5,1)\), ta có:

\[
v=3b_1+2b_2,
\qquad[v]_B=\begin{pmatrix}3\\2\end{pmatrix}.
\]

Nhân ma trận biểu diễn:

\[
[T(v)]_C
=\begin{pmatrix}3&-1\\0&2\end{pmatrix}
\begin{pmatrix}3\\2\end{pmatrix}
=\begin{pmatrix}7\\4\end{pmatrix}.
\]

Cột \((7,4)^{\mathsf T}\) không phải tọa độ chuẩn của đầu ra. Khôi phục theo C:

\[
7c_1+4c_2=(7,0)+(4,4)=(11,4).
\]

Ánh xạ vẫn tạo cùng vectơ \((11,4)\) như trước; ma trận và cột tọa độ thay đổi vì hệ tham chiếu thay đổi.

## 6. Xây ma trận khi vectơ là đa thức

Cho:

\[
D:P_3(\mathbb R)\to P_2(\mathbb R),
\qquad D(p)=p'.
\]

Chọn:

\[
B=(1,t,t^2,t^3),\qquad C=(1,t,t^2).
\]

Tính từng ảnh:

\[
D(1)=0,\quad D(t)=1,\quad D(t^2)=2t,
\quad D(t^3)=3t^2.
\]

Tọa độ theo C tạo ma trận:

\[
\boxed{[D]_{C\leftarrow B}
=\begin{pmatrix}
0&1&0&0\\
0&0&2&0\\
0&0&0&3
\end{pmatrix}.}
\]

Với:

\[
p(t)=2-3t+4t^2+5t^3,
\qquad[p]_B=\begin{pmatrix}2\\-3\\4\\5\end{pmatrix},
\]

ta nhận:

\[
[D(p)]_C=\begin{pmatrix}-3\\8\\15\end{pmatrix},
\]

tương ứng \(p'(t)=-3+8t+15t^2\).

Cột đầu bằng 0 vì mọi bội của đa thức 1 bị đạo hàm gửi về 0. Ma trận làm lộ một phần cấu trúc của ánh xạ: các đa thức hằng nằm trong hạt nhân.

Ví dụ cho thấy bảng số không chỉ dành cho hàm trên cột số; nó biểu diễn một phép toán trên đa thức sau khi chọn cơ sở.

## 7. Mỗi ma trận xác định một ánh xạ tuyến tính duy nhất

Với hai cơ sở B, C đã cố định và một ma trận A bất kỳ kích thước \(m\times n\), định nghĩa:

\[
T(v)=\sum_{i=1}^{m}(A[v]_B)_ic_i.
\]

Vì phép lấy tọa độ, phép nhân A và phép khôi phục theo C đều bảo toàn tổ hợp tuyến tính, T là một ánh xạ tuyến tính.

Cột thứ j của A xác định \(T(b_j)\), nên không có hai ánh xạ tuyến tính khác nhau cùng ma trận theo cùng B, C. Ta có tương ứng một-một:

\[
\boxed{
\{\text{ánh xạ tuyến tính }V\to W\}
\longleftrightarrow\mathbb F^{m\times n}
}
\]

khi đã chọn các cơ sở.

Điều kiện “cùng cơ sở” là thiết yếu. Hai ma trận khác nhau có thể biểu diễn cùng T trong hai cặp cơ sở khác nhau; ngược lại, cùng một bảng số dùng với hai cặp cơ sở có thể biểu diễn hai ánh xạ khác nhau trên đối tượng gốc.

Không gian các ánh xạ tuyến tính V tới W có thể được cộng và nhân vô hướng theo từng giá trị. Qua biểu diễn ma trận, nó có số chiều mn: có một hệ số tự do cho mỗi ô ma trận. Những ánh xạ cơ sở tương ứng gửi một vectơ cơ sở miền vào một vectơ cơ sở đích và gửi các vectơ cơ sở miền còn lại về 0.

## 8. Phép toán trên ánh xạ trở thành phép toán ma trận

### 8.1. Cộng và nhân vô hướng

Nếu T và S cùng là ánh xạ V tới W, có ma trận A và M theo cùng B, C, thì:

\[
\boxed{[aT+bS]_{C\leftarrow B}=aA+bM.}
\]

Vì tọa độ của \(aT(v)+bS(v)\) là \((aA+bM)[v]_B\).

Phải dùng cùng hệ tọa độ trước khi cộng hai ma trận để biểu diễn tổng ánh xạ. Cộng hai bảng được lập theo các cơ sở khác nhau mà chưa chuyển đổi không tự biểu diễn tổng cần tìm.

### 8.2. Phép hợp

Cho:

\[
T:V\to W,\qquad S:W\to U,
\]

với cơ sở B của V, C của W, D của U. Giả sử:

\[
[T]_{C\leftarrow B}=A,\qquad[S]_{D\leftarrow C}=M.
\]

Khi đó:

\[
[(S\circ T)(v)]_D
=M[T(v)]_C=MA[v]_B.
\]

Vì vậy:

\[
\boxed{[S\circ T]_{D\leftarrow B}=MA.}
\]

T áp dụng trước nhưng A nằm bên phải. Cơ sở của không gian trung gian phải khớp: đầu ra tọa độ C của A được dùng đúng làm đầu vào của M.

Nếu hai ma trận trung gian dùng các cơ sở khác nhau của W, cần chèn ma trận đổi tọa độ tương ứng. Chỉ kiểm tra kích thước nhân được chưa đủ kiểm tra ý nghĩa của tọa độ.

### 8.3. Đồng nhất và nghịch đảo

Ánh xạ đồng nhất trên V có ma trận \(I_n\) nếu cả đầu vào và đầu ra dùng cùng cơ sở B:

\[
[\operatorname{id}]_{B\leftarrow B}=I_n.
\]

Nếu cùng đối tượng được đọc ở hai cơ sở khác nhau, ma trận của phép đồng nhất là ma trận đổi tọa độ, không nhất thiết là I.

Nếu T song ánh, n bằng m và A khả nghịch:

\[
\boxed{[T^{-1}]_{B\leftarrow C}=A^{-1}.}
\]

Chuyển vị \(A^{\mathsf T}\) nói chung không phải nghịch đảo. Chỉ trong những lớp đặc biệt, như ma trận trực giao thực với cơ sở Euclid chuẩn, mới có \(A^{-1}=A^{\mathsf T}\).

## 9. Công thức từ ma trận chuẩn sang ma trận theo cơ sở khác

Xét \(T:\mathbb F^n\to\mathbb F^m\), có ma trận chuẩn A. Gọi \(P_B\) là ma trận đặt các vectơ B làm cột theo tọa độ chuẩn miền; \(P_C\) tương tự cho cơ sở C của đối miền.

Ta có:

\[
v=P_B[v]_B,
\qquad T(v)=P_C[T(v)]_C.
\]

Kết hợp với \(T(v)=Av\):

\[
P_C[T(v)]_C=AP_B[v]_B.
\]

Suy ra:

\[
\boxed{[T]_{C\leftarrow B}=P_C^{-1}AP_B.}
\]

Cách đọc từ phải sang trái:

1. \(P_B\): khôi phục tọa độ chuẩn đầu vào từ tọa độ B.
2. A: áp dụng ánh xạ trong tọa độ chuẩn.
3. \(P_C^{-1}\): chuyển kết quả chuẩn sang tọa độ C.

### 9.1. Kiểm tra với ví dụ đã tính

Trong ví dụ T của mặt phẳng:

\[
A=\begin{pmatrix}2&1\\1&-1\end{pmatrix},
\quad P_B=\begin{pmatrix}1&1\\1&-1\end{pmatrix},
\quad P_C=\begin{pmatrix}1&1\\0&1\end{pmatrix}.
\]

Vì:

\[
P_C^{-1}=\begin{pmatrix}1&-1\\0&1\end{pmatrix},
\]

công thức cho:

\[
P_C^{-1}AP_B
=\begin{pmatrix}3&-1\\0&2\end{pmatrix},
\]

đúng với cách tính trực tiếp từng ảnh cơ sở. Hai phương pháp có thể kiểm tra chéo nhau mà không thay đổi ánh xạ đang xét.

## 10. Đổi hai cơ sở đã có và trường hợp đồng dạng

Giả sử A đang biểu diễn T theo B, C. Chọn cơ sở mới B', C'. Đặt:

\[
S=\begin{pmatrix}|&&|\\[b'_1]_B&\cdots&[b'_n]_B\\|&&|\end{pmatrix},
\]

\[
R=\begin{pmatrix}|&&|\\[c'_1]_C&\cdots&[c'_m]_C\\|&&|\end{pmatrix}.
\]

Theo định nghĩa, S chuyển tọa độ B' sang B, còn R chuyển tọa độ C' sang C. Do đó:

\[
\boxed{[T]_{C'\leftarrow B'}=R^{-1}AS.}
\]

Nếu T là ánh xạ từ V vào chính V và ta dùng cùng một cơ sở cho hai phía, rồi đổi cùng cơ sở đó bằng S, công thức rút gọn thành:

\[
\boxed{A'=S^{-1}AS.}
\]

A và A' được gọi là hai ma trận đồng dạng trong trường hợp này. Chúng biểu diễn cùng một phép biến đổi nội tại bằng hai hệ tọa độ.

Không được áp \(S^{-1}AS\) cho mọi trường hợp đổi cơ sở. Khi miền và đối miền khác nhau hoặc được đổi độc lập, cần hai ma trận R, S với kích thước và vai trò riêng.

Cách tránh nhầm hướng là viết quan hệ giữa các cột tọa độ trước, rồi thay vào phương trình \([T(v)]_C=A[v]_B\), thay vì học thuộc vị trí nghịch đảo mà không gắn với ý nghĩa.

## 11. Hạt nhân, ảnh và hạng qua biểu diễn ma trận

Từ:

\[
[T(v)]_C=A[v]_B,
\]

ta suy ra:

\[
v\in\ker T\iff[v]_B\in\ker A.
\]

Nghiệm của hệ \(Ax=0\) là **tọa độ theo B** của những vectơ trong hạt nhân. Muốn có vectơ gốc, cần khôi phục \(v=\sum_ix_ib_i\).

Tương tự, không gian cột của A chứa tọa độ theo C của những đầu ra T đạt được. Số chiều của nó bằng số chiều ảnh T, nên:

\[
\boxed{\operatorname{rank}A=\dim(\operatorname{im}T).}
\]

Các phép đổi cơ sở không làm đổi hạng hoặc số chiều hạt nhân vì chúng là những tương ứng tuyến tính khả nghịch trên tọa độ. Các hệ số và vectơ cột cụ thể có thể đổi, nhưng những số chiều nội tại giữ nguyên.

Ví dụ, ma trận đạo hàm \(P_3\to P_2\) có ba cột độc lập khác cột 0, hạng 3 và hạt nhân chiều 1. Hệ tọa độ hạt nhân là những cột dạng \((a_0,0,0,0)^{\mathsf T}\), tương ứng chính các đa thức hằng.

## 12. Ma trận thông thường không tự biểu diễn một tịnh tiến như ánh xạ tuyến tính

Một hàm affine:

\[
F(x)=Ax+b
\]

với b khác 0 không tuyến tính trên không gian đầu vào ban đầu vì \(F(0)=b\ne0\). Không có một ma trận \(m\times n\) thông thường M sao cho \(Mx=Ax+b\) với mọi x, vì M luôn gửi 0 về 0.

Tuy nhiên, có thể dùng tọa độ bổ sung để tính một hàm affine:

\[
\begin{pmatrix}F(x)\\1\end{pmatrix}
=
\begin{pmatrix}
A&b\\
0&1
\end{pmatrix}
\begin{pmatrix}x\\1\end{pmatrix}.
\]

Ở khối cuối, 0 là một hàng gồm n số 0. Ma trận lớn hơn là tuyến tính trên không gian tọa độ mở rộng; các cột \((x,1)\) chỉ nằm trên một tập affine có tọa độ cuối bằng 1, không phải không gian con qua gốc.

Cách tính này hữu ích cho việc ghép các phép biến đổi affine, nhưng không làm F trở thành tuyến tính trên miền ban đầu. Phải giữ rõ mô hình và tọa độ mở rộng được dùng.

Một hàm phi tuyến như bình phương từng thành phần cũng không có một ma trận cố định biểu diễn trên toàn không gian theo những cơ sở tuyến tính ban đầu. Việc một công thức có đầu vào và đầu ra là mảng số chưa đủ để biến nó thành phép nhân ma trận.

## 13. Từ công thức đến một vòng lặp tính toán

Với A kích thước \(m\times n\) và x là tọa độ đầu vào, phép tính cơ sở là:

```text
kiểm tra length(x) = n
tạo y có m phần tử bằng 0

với i từ 0 đến m - 1:
    với j từ 0 đến n - 1:
        y[i] += A[i][j] * x[j]

trả về y
```

Dùng chỉ số bắt đầu từ 0 trong mã giả, còn ký hiệu toán học trong bài bắt đầu từ 1. Hai quy ước phải được chuyển nhất quán.

Với ma trận dày đặc, phép nhân cơ sở có thời gian \(O(mn)\) và cần m vị trí đầu ra ngoài dữ liệu đã có. Nếu A thưa, lưu và chỉ tính trên những hệ số khác 0 có thể giảm số thao tác theo cấu trúc của ma trận.

Một biểu diễn ma trận tường minh không luôn là cách tính hiệu quả nhất. Chẳng hạn, đạo hàm đa thức có ma trận rất thưa; nhiều phép biến đổi có thuật toán tận dụng cấu trúc riêng thay vì lưu mọi ô. Tính tồn tại của ma trận và lựa chọn cách hiện thực là hai câu hỏi khác nhau.

Nếu tính trên số dấu phẩy động, sai số làm tròn có thể khiến kết quả gần đúng thay vì đúng tuyệt đối. Ma trận biểu diễn mô hình tuyến tính chính xác; hiện thực số cần được đánh giá theo độ ổn định và mức chính xác mong muốn.

## 14. Quy trình lập và kiểm tra một ma trận biểu diễn

1. **Kiểm tra T tuyến tính:** nêu miền, đối miền và trường.
2. **Chọn thứ tự hai cơ sở:** một cho đầu vào, một cho đầu ra.
3. **Tính ảnh từng vectơ cơ sở miền.**
4. **Biểu diễn từng ảnh theo cơ sở đích.**
5. **Đặt những cột tọa độ theo đúng thứ tự để tạo A.**
6. **Kiểm tra kích thước:** m hàng, n cột.
7. **Chọn một vectơ thử:** so sánh tính trực tiếp T(v) với khôi phục từ \(A[v]_B\).
8. **Khi ghép hoặc đổi cơ sở:** kiểm tra ý nghĩa tọa độ trung gian, không chỉ kích thước mảng.

Phép thử một vectơ giúp phát hiện sai số nhập liệu, nhưng không thay thế chứng minh tổng quát. Tính đúng đắn của quy trình đến từ định lý biểu diễn theo cơ sở và tính tuyến tính đã được xác nhận.

Một bộ dữ liệu mô tả ảnh của một hệ sinh phụ thuộc cần được kiểm tra tương thích. Nếu \(v_3=v_1+v_2\), các ảnh phải thỏa \(T(v_3)=T(v_1)+T(v_2)\). Nếu không, không có ma trận nào biểu diễn một ánh xạ tuyến tính thỏa đồng thời các yêu cầu ấy.

## 15. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Đặt ảnh cơ sở làm hàng trong quy ước vectơ cột | Đảo cấu trúc công thức | Mỗi ảnh cơ sở tạo một cột |
| Dùng số chiều miền làm số hàng | Nhầm đầu vào và đầu ra | Ma trận có m hàng theo đối miền, n cột theo miền |
| Coi cột đầu ra là tọa độ chuẩn dù dùng C khác chuẩn | Khôi phục sai vectơ | Đọc \([T(v)]_C\) theo đúng cơ sở C |
| Coi cùng ánh xạ luôn có cùng bảng hệ số | Biểu diễn phụ thuộc cơ sở | Ghi rõ cả cơ sở miền và đích |
| Nhân ma trận ghép theo thứ tự thao tác trái sang phải | Với cột, phép áp trước nằm bên phải | Viết phương trình tọa độ cho từng bước |
| Chỉ kiểm tra kích thước ma trận trung gian | Hai hệ tọa độ có thể không trùng | Kiểm tra cơ sở của không gian trung gian |
| Dùng \(S^{-1}AS\) cho mọi đổi cơ sở | Hai phía có thể đổi khác nhau | Dùng \(R^{-1}AS\) theo đúng ánh xạ tọa độ |
| Coi chuyển vị luôn là nghịch đảo | Hai phép toán khác nhau | Chỉ dùng khi có điều kiện đặc biệt được chứng minh |
| Coi \(Ax+b\) là tuyến tính nếu b khác 0 | Không giữ gốc | Phân biệt affine và tọa độ mở rộng |
| Coi bảng ma trận là lựa chọn tính toán duy nhất | Có thể có cấu trúc thưa hoặc thuật toán riêng | Tách biểu diễn toán học khỏi cách hiện thực |

## 16. Bài tập tự kiểm tra

### Bài 1: Tạo ma trận từ ảnh chuẩn

Cho \(T:\mathbb R^2\to\mathbb R^3\), \(T(e_1)=(1,2,0)\), \(T(e_2)=(0,-1,3)\). Viết ma trận theo cơ sở chuẩn và tính \(T(2,-1)\).

**Lời giải:**

\[
A=\begin{pmatrix}1&0\\2&-1\\0&3\end{pmatrix},
\qquad T(2,-1)=(2,5,-3).
\]

### Bài 2: Đọc kích thước

Một ánh xạ tuyến tính đi từ không gian 4 chiều sang không gian 7 chiều. Ma trận theo hai cơ sở có kích thước gì?

**Lời giải:** 7 hàng, 4 cột. Mỗi cột là một trong bốn ảnh cơ sở, được viết bằng bảy tọa độ đầu ra.

### Bài 3: Đọc đúng tọa độ đầu ra

Với \(C=((1,0),(1,1))\), một phép tính cho \([T(v)]_C=(2,3)^{\mathsf T}\). Vectơ đầu ra theo tọa độ chuẩn là gì?

**Lời giải:** \(2(1,0)+3(1,1)=(5,3)\), không phải \((2,3)\).

### Bài 4: Phép hợp

A kích thước \(3\times2\) biểu diễn T từ tọa độ B sang C. M kích thước \(4\times3\) biểu diễn S từ C sang D. Ma trận của S hợp T là gì và có kích thước gì?

**Lời giải:** MA, kích thước \(4\times2\). Cơ sở C ở hai phía trung gian trùng nhau nên tích có đúng ý nghĩa.

### Bài 5: Phép đồng nhất khác cơ sở

Phép đồng nhất trên V có luôn được biểu diễn bằng I khi đầu vào và đầu ra dùng hai cơ sở khác nhau không?

**Lời giải:** Không. Nó được biểu diễn bằng ma trận đổi tọa độ giữa hai cơ sở. Chỉ khi dùng cùng cơ sở cho hai phía mới có ma trận I theo cách thông thường.

### Bài 6: Đạo hàm đa thức

Theo các cơ sở \((1,t,t^2,t^3)\) và \((1,t,t^2)\), ảnh của cột \((4,0,-2,1)^{\mathsf T}\) qua ma trận đạo hàm là gì? Diễn giải thành đa thức.

**Lời giải:** Cột đầu vào biểu diễn \(4-2t^2+t^3\). Cột đầu ra là \((0,-4,3)^{\mathsf T}\), biểu diễn đạo hàm \(-4t+3t^2\).

## 17. Các điểm cần ghi nhớ

Ma trận biểu diễn ánh xạ tuyến tính được tạo bằng cách lấy tọa độ ảnh của từng vectơ cơ sở miền làm cột. Công thức nền tảng là \([T(v)]_C=[T]_{C\leftarrow B}[v]_B\); số hàng theo số chiều đích, số cột theo số chiều miền.

Ánh xạ và ma trận không nên bị đồng nhất ngoài một hệ tọa độ đã chọn. Đổi cơ sở biến ma trận theo quy tắc có cả bước chuyển đầu vào và đầu ra; phép hợp trở thành phép nhân ma trận theo thứ tự tương thích.

Cách nhìn theo cơ sở nối các đối tượng như vectơ tọa độ, đa thức và ma trận với cùng một phương pháp tính. Giữ rõ cơ sở, kích thước và hướng biến đổi là điều kiện để phép tính ma trận phản ánh đúng ánh xạ cần biểu diễn.