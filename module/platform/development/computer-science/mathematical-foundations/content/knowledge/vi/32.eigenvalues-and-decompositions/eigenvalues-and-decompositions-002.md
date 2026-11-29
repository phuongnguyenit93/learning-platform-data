# Không gian riêng và bội của trị riêng

Một trị riêng có thể xuất hiện nhiều lần trong đa thức đặc trưng, nhưng số lần xuất hiện đó không cho biết ngay có bao nhiêu vectơ riêng độc lập. Hai ma trận có cùng đa thức đặc trưng vẫn có thể có cấu trúc không gian riêng rất khác nhau.

Bài học này xây dựng **không gian riêng**, phân biệt **bội đại số** với **bội hình học**, rồi giải thích cách dùng chúng để đếm số hướng riêng độc lập. Đây là bước cần thiết để hiểu khi nào một phép biến đổi tuyến tính có thể được mô tả bằng một cơ sở gồm các vectơ riêng, cũng như khi nào cách phân tích đó còn thiếu thông tin.

## 1. Nhắc lại định nghĩa cặp riêng

Cho ma trận vuông \(A\in\mathbb F^{n\times n}\), trong đó \(\mathbb F\) là \(\mathbb R\) hoặc \(\mathbb C\). Một số \(\lambda\in\mathbb F\) là trị riêng của \(A\) nếu tồn tại vectơ \(\mathbf v\in\mathbb F^n\), \(\mathbf v\ne\mathbf0\), sao cho:

\[
A\mathbf v=\lambda\mathbf v.
\]

Vectơ \(\mathbf v\) gọi là vectơ riêng ứng với \(\lambda\). Chuyển vế được:

\[
(A-\lambda I)\mathbf v=\mathbf0.
\]

Vì vậy, sau khi biết \(\lambda\), tìm các vectơ riêng là một bài toán giải hệ tuyến tính thuần nhất.

Điều kiện \(\mathbf v\ne0\) thuộc định nghĩa vectơ riêng. Trị riêng \(\lambda=0\) vẫn hợp lệ: khi đó có một vectơ khác 0 bị \(A\) đưa về 0.

## 2. Không gian riêng là toàn bộ kernel tương ứng

Với một trị riêng \(\lambda\), **không gian riêng** của \(A\) ứng với \(\lambda\) là:

\[
\boxed{E_\lambda=\ker(A-\lambda I)
=\{\mathbf v\in\mathbb F^n:A\mathbf v=\lambda\mathbf v\}.}
\]

Không gian riêng chứa mọi vectơ riêng ứng với \(\lambda\), đồng thời chứa vectơ 0. Chính xác hơn:

\[
\{\text{các vectơ riêng ứng với }\lambda\}
=E_\lambda\setminus\{\mathbf0\}.
\]

Nếu một số \(\alpha\) không là trị riêng, thì \(\ker(A-\alpha I)=\{0\}\). Tập kernel này vẫn được xác định, nhưng không có vectơ riêng khác 0 ứng với \(\alpha\).

### 2.1. Vì sao đây là một không gian con?

Đầu tiên, \(A\mathbf0=\lambda\mathbf0\), nên \(\mathbf0\in E_\lambda\).

Nếu \(\mathbf u,\mathbf v\in E_\lambda\) và \(a,b\in\mathbb F\), thì:

\[
\begin{aligned}
A(a\mathbf u+b\mathbf v)
&=aA\mathbf u+bA\mathbf v\\
&=a\lambda\mathbf u+b\lambda\mathbf v\\
&=\lambda(a\mathbf u+b\mathbf v).
\end{aligned}
\]

Vì vậy \(a\mathbf u+b\mathbf v\in E_\lambda\). Tập này đóng với tổ hợp tuyến tính và là một không gian con của \(\mathbb F^n\).

Tổ hợp trên được gọi là vectơ riêng nếu nó khác 0. Chẳng hạn, tổng của \(\mathbf v\) và \(-\mathbf v\) vẫn thuộc không gian riêng, nhưng không là vectơ riêng.

### 2.2. Một vectơ riêng không đại diện cho mọi nghiệm theo cùng một đường

Nếu \(\mathbf v\) là vectơ riêng, mọi bội \(c\mathbf v\), \(c\ne0\), cũng là vectơ riêng. Nhưng không gian riêng có thể có số chiều lớn hơn 1, khi đó chỉ đưa ra một vectơ không đủ mô tả toàn bộ nghiệm.

Ví dụ, với \(A=3I_2\), mọi vectơ khác 0 trong \(\mathbb R^2\) là vectơ riêng ứng với 3:

\[
E_3=\mathbb R^2.
\]

Các vectơ \((1,0)^T\) và \((0,1)^T\) không cùng một đường sinh, nhưng cùng thuộc một không gian riêng.

## 3. Tính không gian riêng bằng giải hệ

Để mô tả \(E_\lambda\), cách thông dụng là tìm một cơ sở của kernel \(A-\lambda I\).

1. Lập ma trận \(A-\lambda I\).
2. Giải hệ thuần nhất \((A-\lambda I)\mathbf v=0\) bằng phép khử.
3. Biểu diễn nghiệm theo các biến tự do.
4. Tách các vectơ hệ số của tham số để thu được một cơ sở.
5. Nêu rõ các vectơ riêng là mọi nghiệm khác 0 trong không gian đó.

### Ví dụ có hai biến tự do

Cho:

\[
A=\begin{pmatrix}
4&0&0\\
0&4&1\\
0&0&4
\end{pmatrix}.
\]

Ma trận tam giác có trị riêng duy nhất 4. Ta có:

\[
A-4I=\begin{pmatrix}
0&0&0\\
0&0&1\\
0&0&0
\end{pmatrix}.
\]

Với \(\mathbf v=(x,y,z)^T\), hệ chỉ yêu cầu \(z=0\). Hai biến \(x,y\) tự do:

\[
\mathbf v=(x,y,0)^T
=x(1,0,0)^T+y(0,1,0)^T.
\]

Do đó:

\[
\boxed{E_4=\operatorname{span}\{(1,0,0)^T,(0,1,0)^T\},
\qquad\dim E_4=2.}
\]

Đây là một mặt phẳng trong \(\mathbb R^3\). Các vectơ riêng là mọi điểm của mặt phẳng đó trừ gốc. Không thể thêm một vectơ riêng thứ ba độc lập, dù có vô số vectơ riêng khác nhau trong mặt phẳng.

### 3.1. Số chiều từ định lý hạng–số khuyết

Vì \(A-\lambda I\) có \(n\) cột:

\[
\boxed{\dim E_\lambda=n-\operatorname{rank}(A-\lambda I).}
\]

Trong ví dụ trên, hạng bằng 1 nên số chiều bằng \(3-1=2\).

Cần tính hạng của \(A-\lambda I\), không phải hạng của \(A\). Ma trận \(A\) ở ví dụ khả nghịch và có hạng 3, nhưng điều đó không khiến không gian riêng có số chiều 0.

### 3.2. Kiểm tra một cơ sở ứng viên

Để các cột của ma trận \(V\) là một cơ sở của \(E_\lambda\), cần đủ ba điều kiện:

- \((A-\lambda I)V=0\): mọi cột nằm trong không gian riêng.
- Các cột của \(V\) độc lập tuyến tính.
- Số cột bằng \(n-\operatorname{rank}(A-\lambda I)\).

Chỉ kiểm tra từng cột là vectơ riêng chưa bảo đảm chúng sinh toàn bộ không gian riêng hoặc độc lập với nhau.

## 4. Bội đại số: số lần xuất hiện trong đa thức

Chọn quy ước đa thức đặc trưng:

\[
p_A(t)=\det(tI-A).
\]

Một trị riêng \(\lambda\) có **bội đại số** \(m_A(\lambda)=m\) nếu:

\[
\boxed{p_A(t)=(t-\lambda)^m q(t),\qquad q(\lambda)\ne0.}
\]

Nói cách khác, \(m\) là số mũ lớn nhất của nhân tử \(t-\lambda\) trong đa thức đặc trưng.

Ví dụ:

\[
p_A(t)=(t-2)^3(t+1)^2
\]

cho trị riêng 2 bội đại số 3 và trị riêng \(-1\) bội đại số 2.

Bội đại số là thuộc tính của một nghiệm đa thức, không trực tiếp là số vectơ riêng độc lập.

Với ma trận cấp \(n\), đa thức đặc trưng có bậc \(n\). Trên \(\mathbb C\), tổng bội đại số của mọi trị riêng bằng \(n\). Trên \(\mathbb R\), kết luận này cho toàn bộ \(n\) nghiệm thực chỉ áp dụng khi đa thức tách hoàn toàn thành nhân tử tuyến tính thực.

Nếu dùng quy ước \(\det(A-tI)\), đa thức khác một hệ số \((-1)^n\), nên nghiệm và bội của nghiệm không thay đổi.

## 5. Bội hình học: số chiều của không gian riêng

**Bội hình học** của trị riêng \(\lambda\) được định nghĩa là:

\[
\boxed{g_A(\lambda)=\dim E_\lambda
=\dim\ker(A-\lambda I).}
\]

Đây là số lượng vectơ độc lập trong một cơ sở của \(E_\lambda\), cũng là số lớn nhất các vectơ riêng độc lập có thể chọn ứng với \(\lambda\).

| Đại lượng | Tính từ đâu? | Ý nghĩa |
|---|---|---|
| Bội đại số \(m_A(\lambda)\) | Nhân tử của \(p_A(t)\) | Số lần lặp của nghiệm đặc trưng |
| Bội hình học \(g_A(\lambda)\) | Kernel của \(A-\lambda I\) | Số hướng riêng độc lập ứng với trị đó |

Từ “số hướng độc lập” ở đây được hiểu theo đại số tuyến tính. Một không gian hai chiều chứa vô số đường qua gốc; một cơ sở của nó cần đúng hai vectơ độc lập.

### Một trị riêng đơn

Nếu \(m_A(\lambda)=1\), trị riêng đó được gọi là **trị riêng đơn**. Khi ấy bội hình học cũng bằng 1, theo bất đẳng thức sẽ chứng minh ở phần tiếp theo.

Điều ngược lại không đúng: bội hình học bằng 1 vẫn có thể đi kèm bội đại số lớn hơn 1.

## 6. Vì sao bội hình học không lớn hơn bội đại số?

Với mọi trị riêng \(\lambda\):

\[
\boxed{1\le g_A(\lambda)\le m_A(\lambda).}
\]

Cận dưới xuất phát từ định nghĩa trị riêng: tồn tại ít nhất một vectơ riêng khác 0, nên kernel có số chiều ít nhất 1.

Để hiểu cận trên, giả sử:

\[
g_A(\lambda)=g.
\]

Chọn một cơ sở \(\mathbf v_1,\ldots,\mathbf v_g\) của \(E_\lambda\), rồi bổ sung thành cơ sở của toàn bộ \(\mathbb F^n\). Gọi \(P\) là ma trận chứa các vectơ cơ sở đó theo cột.

Trong cơ sở mới, \(A\) có dạng khối:

\[
P^{-1}AP=
\begin{pmatrix}
\lambda I_g&C\\
0&B
\end{pmatrix}.
\]

Sở dĩ góc dưới bên trái bằng 0 là vì \(A\) đưa mỗi \(\mathbf v_j\) thành \(\lambda\mathbf v_j\), không tạo thành phần theo các vectơ bổ sung. Khối \(C\) có thể khác 0; không cần giả sử phần không gian bổ sung cũng bất biến.

Phép đổi cơ sở giữ đa thức đặc trưng, và định thức của ma trận tam giác khối bằng tích định thức hai khối trên đường chéo. Vì vậy:

\[
p_A(t)=(t-\lambda)^g\det(tI-B).
\]

Như vậy \((t-\lambda)^g\) là một nhân tử của \(p_A\), nên bội đại số của \(\lambda\) ít nhất bằng \(g\). Nếu \(g=n\), toàn bộ ma trận trong cơ sở đó là \(\lambda I_n\), và kết luận cũng đúng.

Chứng minh giải thích ý nghĩa: có \(g\) hướng riêng độc lập buộc đa thức đặc trưng chứa ít nhất \(g\) bản sao của nhân tử tương ứng. Nhưng đa thức có thể chứa thêm bản sao mà không tạo thêm vectơ riêng độc lập.

## 7. Cùng đa thức đặc trưng, khác không gian riêng

Xét hai ma trận:

\[
D=\begin{pmatrix}
2&0&0\\
0&2&0\\
0&0&5
\end{pmatrix},
\qquad
B=\begin{pmatrix}
2&1&0\\
0&2&0\\
0&0&5
\end{pmatrix}.
\]

Cả hai đều tam giác, nên:

\[
p_D(t)=p_B(t)=(t-2)^2(t-5).
\]

Trị riêng 2 có bội đại số 2; trị riêng 5 có bội đại số 1 ở cả hai ma trận.

### 7.1. Không gian riêng của ma trận D

Với \(\lambda=2\):

\[
D-2I=\operatorname{diag}(0,0,3).
\]

Hệ cho \(z=0\), còn \(x,y\) tự do:

\[
E_2(D)=\operatorname{span}\{\mathbf e_1,\mathbf e_2\},
\qquad g_D(2)=2.
\]

Với \(\lambda=5\), hệ buộc \(x=y=0\):

\[
E_5(D)=\operatorname{span}\{\mathbf e_3\},
\qquad g_D(5)=1.
\]

Ba vectơ \(\mathbf e_1,\mathbf e_2,\mathbf e_3\) là một cơ sở riêng.

### 7.2. Không gian riêng của ma trận B

Với \(\lambda=2\):

\[
B-2I=\begin{pmatrix}
0&1&0\\
0&0&0\\
0&0&3
\end{pmatrix}.
\]

Hệ buộc \(y=0,z=0\), chỉ \(x\) tự do:

\[
E_2(B)=\operatorname{span}\{\mathbf e_1\},
\qquad g_B(2)=1.
\]

Với \(\lambda=5\):

\[
B-5I=\begin{pmatrix}
-3&1&0\\
0&-3&0\\
0&0&0
\end{pmatrix}.
\]

Từ hàng thứ hai suy ra \(y=0\), rồi hàng đầu cho \(x=0\), còn \(z\) tự do:

\[
E_5(B)=\operatorname{span}\{\mathbf e_3\},
\qquad g_B(5)=1.
\]

Bảng so sánh:

| Ma trận | Trị riêng | Bội đại số | Bội hình học |
|---|---:|---:|---:|
| \(D\) | 2 | 2 | 2 |
| \(D\) | 5 | 1 | 1 |
| \(B\) | 2 | 2 | 1 |
| \(B\) | 5 | 1 | 1 |

Ma trận \(B\) chỉ có tổng cộng hai hướng riêng độc lập trong không gian ba chiều. Riêng \(\mathbf e_2\) không là vectơ riêng của \(B\), vì:

\[
B\mathbf e_2=\mathbf e_1+2\mathbf e_2,
\]

không là bội của \(\mathbf e_2\).

Phần tử 1 phía trên đường chéo không đổi các nghiệm đặc trưng, nhưng làm thay đổi cấu trúc vectơ riêng.

## 8. Một trị riêng lặp ba lần có thể có bội hình học nào?

Xét ba ma trận cấp 3:

\[
A_1=\begin{pmatrix}2&0&0\\0&2&0\\0&0&2\end{pmatrix},
\]

\[
A_2=\begin{pmatrix}2&1&0\\0&2&0\\0&0&2\end{pmatrix},
\]

\[
A_3=\begin{pmatrix}2&1&0\\0&2&1\\0&0&2\end{pmatrix}.
\]

Cả ba có đa thức đặc trưng \((t-2)^3\), nên \(m(2)=3\). Tuy nhiên:

| Ma trận | Điều kiện của \((A_i-2I)\mathbf v=0\) | Không gian riêng | Bội hình học |
|---|---|---|---:|
| \(A_1\) | Không có ràng buộc | \(\mathbb F^3\) | 3 |
| \(A_2\) | \(y=0\) | \(\operatorname{span}\{\mathbf e_1,\mathbf e_3\}\) | 2 |
| \(A_3\) | \(y=z=0\) | \(\operatorname{span}\{\mathbf e_1\}\) | 1 |

Do đó bội đại số bằng 3 chưa quyết định bội hình học bằng 1, 2 hay 3. Phải xét kernel.

Nếu một ma trận chỉ có trị riêng \(\lambda\) và có \(n\) vectơ riêng độc lập, thì nó tác động bằng \(\lambda\) lên mọi vectơ trong một cơ sở, nên thực ra \(A=\lambda I_n\). Ví dụ này là một cách kiểm tra nhanh: ma trận không bằng \(2I_3\) không thể có cả không gian ba chiều là \(E_2\).

## 9. Các không gian riêng khác trị riêng độc lập với nhau

Nếu \(\lambda\ne\mu\) và \(\mathbf v\in E_\lambda\cap E_\mu\), thì:

\[
\lambda\mathbf v=A\mathbf v=\mu\mathbf v.
\]

Suy ra \((\lambda-\mu)\mathbf v=0\), nên \(\mathbf v=0\). Vì vậy:

\[
E_\lambda\cap E_\mu=\{0\}.
\]

Có một kết luận mạnh hơn: với các trị riêng đôi một khác nhau \(\lambda_1,\ldots,\lambda_r\), tổng các không gian riêng là **tổng trực tiếp**:

\[
E_{\lambda_1}\oplus\cdots\oplus E_{\lambda_r}.
\]

Nghĩa là nếu:

\[
\mathbf u_1+\cdots+\mathbf u_r=0,
\qquad\mathbf u_i\in E_{\lambda_i},
\]

thì mọi \(\mathbf u_i=0\). Mỗi vectơ trong tổng có biểu diễn duy nhất bằng một thành phần từ từng không gian riêng.

### 9.1. Chứng minh bằng một đa thức của ma trận

Cố định chỉ số \(i\), rồi áp dụng:

\[
\prod_{j\ne i}(A-\lambda_j I)
\]

lên đẳng thức \(\sum_k\mathbf u_k=0\). Các nhân tử đều là đa thức của \(A\), nên giao hoán.

Với \(k\ne i\), tích có nhân tử \(A-\lambda_k I\), vì vậy thành phần \(\mathbf u_k\) bị đưa về 0. Thành phần thứ \(i\) trở thành:

\[
\left(\prod_{j\ne i}(\lambda_i-\lambda_j)\right)\mathbf u_i=0.
\]

Hệ số là một số khác 0 vì các trị riêng phân biệt, nên \(\mathbf u_i=0\). Lập luận áp dụng cho mọi \(i\).

### 9.2. Hệ quả cho việc đếm vectơ riêng

Chọn một cơ sở trong mỗi \(E_{\lambda_i}\). Ghép tất cả các cơ sở đó lại luôn thu được một tập độc lập tuyến tính. Số vectơ trong tập là:

\[
\boxed{g_A(\lambda_1)+\cdots+g_A(\lambda_r)\le n.}
\]

Bất kỳ vectơ riêng nào của \(A\) cũng nằm trong một trong các không gian riêng đó nếu danh sách đã bao gồm mọi trị riêng trên trường đang xét. Vì vậy tổng trên là số lớn nhất các vectơ riêng độc lập có thể chọn.

Không thể khắc phục việc thiếu một hướng riêng bằng cách chọn thêm nhiều bội của cùng một vectơ hoặc thêm vectơ phụ thuộc trong cùng không gian riêng.

## 10. Bội của trị riêng và điều kiện chéo hóa

Một ma trận chéo hóa được trên \(\mathbb F\) khi tồn tại cơ sở của \(\mathbb F^n\) gồm các vectơ riêng. Khi đó ghép các vectơ cơ sở thành ma trận khả nghịch \(P\), ta có:

\[
A=PDP^{-1},
\]

với \(D\) là ma trận đường chéo chứa các trị riêng tương ứng.

Từ kết quả về tổng trực tiếp:

\[
\boxed{A\text{ chéo hóa được trên }\mathbb F
\iff\sum_{\lambda\in\mathbb F\text{ là trị riêng}}g_A(\lambda)=n.}
\]

Một cách phát biểu tương đương là:

1. Đa thức đặc trưng tách hoàn toàn thành nhân tử tuyến tính trên \(\mathbb F\).
2. Với mọi trị riêng \(\lambda\), có \(g_A(\lambda)=m_A(\lambda)\).

Điều kiện thứ nhất bảo đảm không thiếu nghiệm do trường số. Điều kiện thứ hai bảo đảm không thiếu vectơ riêng độc lập tại các nghiệm đã có.

### 10.1. Trị phân biệt là điều kiện đủ

Nếu có \(n\) trị riêng phân biệt trên \(\mathbb F\), mỗi trị có bội đại số 1, nên bội hình học 1. Tổng bội hình học bằng \(n\), do đó ma trận chéo hóa được.

Nhưng trị phân biệt không là điều kiện cần. Ma trận \(D\) ở ví dụ trước có trị riêng 2 lặp hai lần mà vẫn có cơ sở riêng.

### 10.2. Khi nào một trị riêng được gọi là nửa đơn?

Một trị riêng có bội hình học bằng bội đại số được gọi là **trị riêng nửa đơn**. Thuật ngữ này nói về một trị riêng cụ thể, không yêu cầu nó phải là trị riêng đơn.

Nếu đa thức đặc trưng tách hoàn toàn, ma trận chéo hóa được đúng khi mọi trị riêng đều nửa đơn. Trong ma trận \(B\) ở trên, trị 2 không nửa đơn vì \(g_B(2)=1<2=m_B(2)\).

## 11. Vì sao phải giữ rõ trường số?

Xét ma trận quay một góc \(90^\circ\):

\[
R=\begin{pmatrix}0&-1\\1&0\end{pmatrix},
\qquad p_R(t)=t^2+1.
\]

Trên \(\mathbb R\), không có trị riêng, nên không thể có cơ sở riêng thực. Việc đa thức bậc 2 không cung cấp hai hướng riêng thực.

Trên \(\mathbb C\), các trị riêng là \(i\) và \(-i\), đều đơn. Chẳng hạn:

\[
R\begin{pmatrix}1\\-i\end{pmatrix}
=i\begin{pmatrix}1\\-i\end{pmatrix},
\]

\[
R\begin{pmatrix}1\\i\end{pmatrix}
=-i\begin{pmatrix}1\\i\end{pmatrix}.
\]

Mỗi không gian riêng phức có số chiều 1, tổng bằng 2, nên ma trận chéo hóa được trên \(\mathbb C\).

Ở đây trở ngại trên số thực là đa thức không tách thành các nhân tử tuyến tính thực, chứ không phải một trị riêng thực nào đó có bội hình học quá nhỏ.

Khi làm bài, nên ghi rõ “chéo hóa trên \(\mathbb R\)” hoặc “trên \(\mathbb C\)” nếu có khả năng nhầm lẫn.

## 12. Không gian riêng không thay đổi bản chất khi đổi cơ sở

Giả sử:

\[
B=S^{-1}AS,
\qquad S\text{ khả nghịch}.
\]

Ta có:

\[
(B-\lambda I)\mathbf w=0
\iff(A-\lambda I)S\mathbf w=0.
\]

Do đó:

\[
\boxed{E_\lambda(B)=S^{-1}E_\lambda(A).}
\]

Phép \(S^{-1}\) là một ánh xạ tuyến tính khả nghịch giữa hai không gian riêng, nên chúng có cùng số chiều. Đồng thời hai ma trận có cùng đa thức đặc trưng. Như vậy cả bội đại số và bội hình học đều được bảo toàn qua phép đồng dạng.

Tọa độ của các vectơ cơ sở có thể đổi, nhưng số chiều của không gian riêng không phụ thuộc việc chọn hệ tọa độ.

Điều này khác với việc thực hiện tùy ý phép biến đổi hàng trực tiếp trên \(A\): phép khử không nói chung bảo toàn trị riêng hoặc bội. Phép khử được dùng để giải hệ \(A-\lambda I\) khi \(\lambda\) đã xác định.

## 13. Việc thiếu hướng riêng ảnh hưởng đến phép lặp thế nào?

Trên một không gian riêng, mọi vectơ thỏa:

\[
A^k\mathbf v=\lambda^k\mathbf v,
\qquad k\ge1.
\]

Nếu có một cơ sở riêng, mọi đầu vào có thể tách thành các thành phần riêng và áp dụng công thức này cho từng thành phần.

Nếu tổng bội hình học nhỏ hơn \(n\), có những vectơ không biểu diễn được thành tổng các vectơ riêng. Không thể dùng riêng công thức \(\lambda^k\) trên các không gian riêng để mô tả toàn bộ phép lặp.

Ví dụ:

\[
C=\begin{pmatrix}2&1\\0&2\end{pmatrix}
=2I+N,
\qquad N=\begin{pmatrix}0&1\\0&0\end{pmatrix}.
\]

Ta có \(N^2=0\), nên khai triển lũy thừa cho \(k\ge1\):

\[
C^k=2^kI+k2^{k-1}N.
\]

Do đó:

\[
C^k\mathbf e_2
=2^k\mathbf e_2+k2^{k-1}\mathbf e_1.
\]

Trị riêng duy nhất là 2, nhưng đầu vào \(\mathbf e_2\) tạo thêm một hệ số phụ thuộc \(k\). Trong khi đó, trên không gian riêng \(E_2=\operatorname{span}\{\mathbf e_1\}\), công thức chỉ là \(C^k\mathbf e_1=2^k\mathbf e_1\).

Ví dụ cho thấy vì sao việc biết bội hình học có ý nghĩa đối với phân tích thuật toán lặp và mô hình động: nó cho biết các hướng riêng có đủ để mô tả mọi trạng thái hay không.

Các không gian xây dựng từ \(\ker(A-\lambda I)^k\) mở rộng lý thuyết để xử lý phần còn thiếu. Chúng khác không gian riêng thông thường \(\ker(A-\lambda I)\); không nên gọi mọi vectơ trong các kernel mở rộng là vectơ riêng.

## 14. Tính toán chính xác và tính toán gần đúng

Trong bài toán ký hiệu, bội đại số được xác định chính xác bằng nhân tử đa thức, còn bội hình học được tính bằng hạng chính xác. Với số dấu phẩy động, cả việc quyết định hai trị riêng có bằng nhau và việc xác định hạng đều cần thận trọng.

### 14.1. Một thay đổi nhỏ có thể tách trị lặp

Xét:

\[
C_\varepsilon=\begin{pmatrix}2&1\\\varepsilon&2\end{pmatrix},
\qquad p_{C_\varepsilon}(t)=(t-2)^2-\varepsilon.
\]

Khi \(\varepsilon=0\), trị riêng 2 có bội đại số 2 và bội hình học 1. Khi \(\varepsilon>0\), có hai trị riêng thực phân biệt:

\[
2+\sqrt\varepsilon,
\qquad2-\sqrt\varepsilon.
\]

Mỗi trị mới có bội đại số và hình học bằng 1. Vì vậy một cặp giá trị tính được rất gần nhau không đủ để kết luận chúng là một trị riêng lặp chính xác của dữ liệu gốc.

### 14.2. Tìm nullspace có dung sai

Nếu thay \(\lambda\) chính xác bằng một xấp xỉ \(\widehat\lambda\), ma trận \(A-\widehat\lambda I\) có thể không suy biến chính xác. Một phép kiểm tra bằng 0 tuyệt đối có thể trả kernel chỉ gồm 0 dù ứng viên số rất tốt.

Thực hành tính toán số thường cần kỹ thuật tìm không gian gần kernel, thang đo và dung sai phù hợp. Cần kiểm tra phần dư của các vectơ ứng viên:

\[
\mathbf r=A\mathbf v-\widehat\lambda\mathbf v.
\]

Phần dư phải được đọc theo độ dài \(\mathbf v\) và thang ma trận; chỉ nhân \(\mathbf v\) với một số rất nhỏ không làm chất lượng tương đối của cặp riêng tốt hơn.

Khi báo cáo số chiều gần đúng, cần nêu tiêu chí hạng hoặc dung sai đã dùng. Không đồng nhất một quyết định số có dung sai với bội chính xác trong đại số.

### 14.3. Giả mã cho bài toán chính xác quy mô nhỏ

```text
input: ma trận vuông A, trường số F
p = characteristicPolynomial(A)
roots = distinctRootsWithMultiplicities(p, F)

for each (lambda, algebraicMultiplicity) in roots:
    V = nullspaceBasis(A - lambda * I)
    geometricMultiplicity = numberOfColumns(V)
    kiểm tra 1 <= geometricMultiplicity <= algebraicMultiplicity
    ghi lambda, algebraicMultiplicity, geometricMultiplicity, V

sumGeometric = tổng các geometricMultiplicity
có cơ sở riêng trên F khi sumGeometric == số hàng của A
```

Trên \(\mathbb R\), danh sách nghiệm thực có thể không bao phủ đủ bậc của đa thức. Đó là một thông tin cần giữ lại khi kết luận về cơ sở riêng thực.

Giả mã mô tả cấu trúc toán học, không khuyến nghị khai triển đa thức đặc trưng cho mọi ma trận lớn. Trong ứng dụng, chọn thuật toán còn phụ thuộc kích thước, độ thưa, tính đối xứng và mục tiêu cần toàn bộ hay chỉ một phần thông tin phổ.

## 15. Quy trình trình bày một lời giải đầy đủ

Với bài yêu cầu không gian riêng và bội của trị riêng, có thể trình bày theo thứ tự:

1. Nêu ma trận vuông và trường số đang xét.
2. Tính, phân tích đa thức đặc trưng để ghi các trị riêng và bội đại số.
3. Với từng trị riêng, giải hệ \((A-\lambda I)\mathbf v=0\).
4. Viết không gian riêng dưới dạng span của một cơ sở.
5. Đếm số vectơ cơ sở để ghi bội hình học, hoặc đối chiếu bằng công thức hạng–số khuyết.
6. Kiểm tra \(1\le g_A(\lambda)\le m_A(\lambda)\).
7. Nếu cần, cộng các bội hình học để kết luận có đủ cơ sở riêng hay không.

Một bảng kết quả nên có cả cột cơ sở, thay vì chỉ ghi hai con số bội. Cơ sở cho phép người đọc kiểm tra kết quả bằng phép nhân ma trận–vectơ và sử dụng các hướng riêng trong bài toán tiếp theo.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Không gian riêng không chứa 0 | Nó là không gian con nên chứa 0; riêng định nghĩa vectơ riêng loại 0. |
| Một trị riêng tương ứng đúng một đường | Không gian riêng có thể có nhiều chiều. |
| Có vô số vectơ riêng nên có vô số vectơ riêng độc lập | Số vectơ độc lập tối đa bị chặn bởi số chiều không gian. |
| Bội đại số là số vectơ riêng độc lập | Bội hình học mới là số chiều không gian riêng. |
| Trị riêng lặp luôn làm ma trận không chéo hóa được | Trị lặp vẫn có thể có bội hình học bằng bội đại số. |
| Bội hình học bằng 1 thì bội đại số bằng 1 | Bội đại số có thể lớn hơn 1. |
| Cùng đa thức đặc trưng thì cùng cấu trúc không gian riêng | Có thể khác bội hình học và khả năng chéo hóa. |
| Lấy hạng của A để tính bội hình học | Phải lấy \(n-\operatorname{rank}(A-\lambda I)\). |
| Các không gian riêng khác trị riêng có thể chia sẻ vectơ khác 0 | Giao của chúng chỉ gồm 0; tổng của toàn bộ là trực tiếp. |
| Tổng bội đại số luôn bằng n trên số thực | Chỉ khi tính đủ nghiệm phức, hoặc đa thức tách hoàn toàn trên số thực. |
| Chọn thêm bội của vectơ sẽ bù số hướng còn thiếu | Các bội không làm tăng hạng của tập vectơ. |
| Hai trị riêng gần nhau về số nhất thiết là trị lặp | Cần phân biệt dữ liệu chính xác, sai số và dung sai. |

## 17. Bài tập tự kiểm tra

### Bài 1: Đọc hai loại bội

Cho ma trận cấp 4 có:

\[
p_A(t)=(t-1)^3(t+2),
\qquad\operatorname{rank}(A-I)=2.
\]

Tìm bội đại số và hình học của trị riêng 1.

**Đối chiếu:** \(m_A(1)=3\), còn \(g_A(1)=4-2=2\). Hai loại bội không bằng nhau.

### Bài 2: Tìm toàn bộ không gian riêng

Cho:

\[
A=\operatorname{diag}(3,3,-1).
\]

Hãy tìm các không gian riêng và hai loại bội.

**Đối chiếu:** \(E_3=\operatorname{span}\{\mathbf e_1,\mathbf e_2\}\), nên \(m_A(3)=g_A(3)=2\). Còn \(E_{-1}=\operatorname{span}\{\mathbf e_3\}\), nên hai bội đều bằng 1. Ma trận có cơ sở riêng.

### Bài 3: Trị lặp với một hướng

Với:

\[
A=\begin{pmatrix}7&2\\0&7\end{pmatrix},
\]

hãy tính \(E_7\), bội đại số và bội hình học.

**Đối chiếu:** Đa thức là \((t-7)^2\). Hệ riêng cho \(2y=0\), nên \(E_7=\operatorname{span}\{(1,0)^T\}\). Bội đại số bằng 2, bội hình học bằng 1.

### Bài 4: Một tập vectơ riêng chưa chắc là cơ sở

Với \(A=2I_3\), ba vectơ \((1,0,0)^T,(2,0,0)^T,(0,1,0)^T\) có phải một cơ sở riêng không?

**Đối chiếu:** Chúng đều là vectơ riêng, nhưng hai vectơ đầu phụ thuộc. Tập có hạng 2, không sinh \(\mathbb R^3\). Có thể thay vectơ thứ hai bằng \((0,0,1)^T\).

### Bài 5: Tổng bội hình học

Một ma trận cấp 6 có đa thức đặc trưng \((t-1)^4(t+2)^2\). Biết:

\[
\operatorname{rank}(A-I)=3,
\qquad\operatorname{rank}(A+2I)=4.
\]

Ma trận có chéo hóa được trên \(\mathbb R\) không?

**Đối chiếu:** Bội hình học lần lượt là 3 và 2, tổng bằng 5, nhỏ hơn 6. Không đủ một cơ sở riêng dù đa thức đã tách hoàn toàn trên số thực.

### Bài 6: Kiểm tra một dữ kiện bất khả thi

Một lời giải ghi trị riêng \(\lambda=4\) có bội đại số 2 nhưng \(\dim\ker(A-4I)=3\). Có thể chấp nhận kết quả này không?

**Đối chiếu:** Không. Nó vi phạm \(g_A(4)\le m_A(4)\). Cần xem lại đa thức đặc trưng, trị riêng hoặc bước tính kernel.

### Bài 7: Giao các không gian riêng

Cho \(A\mathbf u=2\mathbf u\) và \(A\mathbf u=-\mathbf u\). Có thể kết luận gì về \(\mathbf u\)?

**Đối chiếu:** \(3\mathbf u=0\), nên \(\mathbf u=0\). Vì vậy một vectơ riêng khác 0 không thể cùng thuộc hai không gian riêng ứng với 2 và \(-1\).

### Bài 8: Trường số

Ma trận \(R=\begin{pmatrix}0&-1\\1&0\end{pmatrix}\) có thể có cơ sở riêng phức mà không có cơ sở riêng thực không?

**Đối chiếu:** Có. Trên số phức, hai trị \(i,-i\) đều đơn và có tổng bội hình học 2. Trên số thực, đa thức \(t^2+1\) không có nghiệm, nên không có vectơ riêng thực.

## 18. Những điều cần nắm vững

Không gian riêng \(E_\lambda\) là kernel của \(A-\lambda I\). Nó chứa 0, còn các vectơ riêng là những phần tử khác 0 trong không gian đó. Một cơ sở mô tả toàn bộ không gian riêng và cho biết có bao nhiêu vectơ riêng độc lập ứng với trị đã chọn.

Bội đại số đếm số lần lặp của nghiệm trong đa thức đặc trưng; bội hình học đếm số chiều của kernel. Với mỗi trị riêng, luôn có \(1\le g_A(\lambda)\le m_A(\lambda)\), nhưng hai bội có thể khác nhau.

Các không gian riêng ứng với các trị phân biệt cộng trực tiếp. Vì vậy tổng bội hình học là số hướng riêng độc lập có thể thu được. Ma trận có một cơ sở riêng trên trường đang xét đúng khi tổng đó bằng số chiều của toàn không gian; tương đương đa thức đặc trưng tách hoàn toàn và mọi trị riêng đều có hai loại bội bằng nhau.