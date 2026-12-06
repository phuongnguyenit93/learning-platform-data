# Điều kiện chéo hóa và vai trò của cơ sở vectơ riêng

Một phép biến đổi tuyến tính có thể rất khó quan sát khi được biểu diễn bằng một ma trận có nhiều phần tử khác 0. Nếu tìm được một cơ sở gồm các vectơ riêng, ma trận của phép biến đổi trong cơ sở đó trở thành ma trận đường chéo. Khi ấy, mỗi tọa độ được nhân độc lập với một trị riêng, nên việc tính lũy thừa ma trận, phân tích động lực tuyến tính và giải một số hệ phương trình trở nên đơn giản hơn.

**Chéo hóa** (diagonalization) là việc biểu diễn một ma trận dưới dạng tương tự với một ma trận đường chéo. Điều kiện cốt lõi là ma trận phải có đủ vectơ riêng độc lập tuyến tính để tạo thành một cơ sở. Có nhiều trị riêng phân biệt là một điều kiện đủ thuận tiện, nhưng không phải điều kiện cần; với trị riêng lặp, ta phải kiểm tra số chiều của không gian riêng.

## 1. Trị riêng, vectơ riêng và không gian riêng

Cho ma trận vuông \(A\in\mathbb F^{n\times n}\), trong đó \(\mathbb F\) thường là \(\mathbb R\) hoặc \(\mathbb C\). Một số \(\lambda\in\mathbb F\) được gọi là **trị riêng** (eigenvalue) của \(A\) nếu tồn tại vectơ khác 0 \(v\in\mathbb F^n\) sao cho:

\[
\boxed{Av=\lambda v,\qquad v\ne0.}
\]

Vectơ \(v\) được gọi là **vectơ riêng** (eigenvector) ứng với \(\lambda\).

Chuyển vế:

\[
(A-\lambda I)v=0.
\]

Vì \(v\ne0\), hệ thuần nhất có nghiệm khác 0 khi và chỉ khi:

\[
\boxed{\det(A-\lambda I)=0.}
\]

Đa thức:

\[
p_A(t)=\det(tI-A)
\]

được gọi là **đa thức đặc trưng** (characteristic polynomial). Các nghiệm của nó trong trường đang xét là các trị riêng của \(A\).

**Không gian riêng** ứng với \(\lambda\) là:

\[
\boxed{E_\lambda=\ker(A-\lambda I).}
\]

Không gian này chứa vectơ không và mọi vectơ riêng ứng với \(\lambda\). Số chiều:

\[
\dim E_\lambda
\]

được gọi là **bội hình học** (geometric multiplicity) của trị riêng \(\lambda\).

## 2. Chéo hóa là gì?

Ma trận \(A\) được gọi là **chéo hóa được** trên trường \(\mathbb F\) nếu tồn tại ma trận khả nghịch \(P\) và ma trận đường chéo \(D\) sao cho:

\[
\boxed{A=PDP^{-1}.}
\]

Tương đương:

\[
\boxed{P^{-1}AP=D.}
\]

Hai ma trận liên hệ bằng phép đồng dạng (similarity). Chúng biểu diễn cùng một phép biến đổi tuyến tính trong hai cơ sở khác nhau.

Nếu:

\[
D=\operatorname{diag}(\lambda_1,\ldots,\lambda_n),
\]

thì các cột \(v_1,\ldots,v_n\) của \(P\) phải là một cơ sở vectơ riêng:

\[
P=[v_1\ v_2\ \cdots\ v_n],
\qquad Av_i=\lambda_i v_i.
\]

Thứ tự các cột của \(P\) phải tương ứng với thứ tự các phần tử trên đường chéo của \(D\).

### 2.1. Ý nghĩa của cơ sở vectơ riêng

Trong cơ sở ban đầu, phép biến đổi có thể trộn nhiều tọa độ với nhau. Trong cơ sở vectơ riêng, mỗi vectơ cơ sở chỉ bị co giãn hoặc đổi hướng theo hệ số riêng:

\[
T(v_i)=\lambda_i v_i.
\]

Với một vectơ bất kỳ:

\[
x=c_1v_1+\cdots+c_nv_n,
\]

ta có:

\[
T(x)=c_1\lambda_1v_1+\cdots+c_n\lambda_nv_n.
\]

Do đó, tọa độ theo từng hướng riêng được biến đổi độc lập. Đây chính là lý do cơ sở vectơ riêng làm ma trận trở thành đường chéo.

## 3. Tiêu chuẩn cơ sở vectơ riêng

Ma trận vuông \(A\in\mathbb F^{n\times n}\) chéo hóa được trên \(\mathbb F\) khi và chỉ khi nó có \(n\) vectơ riêng độc lập tuyến tính trên \(\mathbb F\).

Nói cách khác:

\[
\boxed{
A\text{ chéo hóa được}
\iff
\mathbb F^n\text{ có một cơ sở gồm các vectơ riêng của }A.
}
\]

### 3.1. Vì sao tiêu chuẩn này đúng?

**Chiều thuận:** giả sử \(A=PDP^{-1}\), với \(P\) khả nghịch và \(D\) đường chéo. Viết các cột của \(P\) là \(v_1,\ldots,v_n\), các phần tử đường chéo của \(D\) là \(\lambda_1,\ldots,\lambda_n\). Từ:

\[
AP=PD
\]

ta suy ra:

\[
Av_i=\lambda_i v_i
\]

cho từng cột \(i\). Vì \(P\) khả nghịch, các cột của \(P\) độc lập tuyến tính. Vậy \(A\) có đủ \(n\) vectơ riêng độc lập.

**Chiều đảo:** giả sử \(v_1,\ldots,v_n\) là \(n\) vectơ riêng độc lập tuyến tính, với:

\[
Av_i=\lambda_i v_i.
\]

Đặt:

\[
P=[v_1\ \cdots\ v_n],\qquad
D=\operatorname{diag}(\lambda_1,\ldots,\lambda_n).
\]

Các cột của \(P\) độc lập nên \(P\) khả nghịch. Từ các phương trình vectơ riêng:

\[
AP=PD.
\]

Nhân bên phải với \(P^{-1}\):

\[
\boxed{A=PDP^{-1}.}
\]

Vậy \(A\) chéo hóa được.

## 4. Bội đại số và bội hình học

Giả sử \(\lambda\) là trị riêng của \(A\).

- **Bội đại số** (algebraic multiplicity), ký hiệu \(m_a(\lambda)\), là số lần nghiệm \(\lambda\) xuất hiện trong đa thức đặc trưng.
- **Bội hình học** (geometric multiplicity), ký hiệu \(m_g(\lambda)\), là số chiều của không gian riêng:
  \[
  m_g(\lambda)=\dim\ker(A-\lambda I).
  \]

Với mỗi trị riêng:

\[
\boxed{1\le m_g(\lambda)\le m_a(\lambda).}
\]

Bội đại số cho biết trị riêng xuất hiện bao nhiêu lần trong đa thức đặc trưng; bội hình học cho biết có bao nhiêu vectơ riêng độc lập có thể chọn cho trị riêng đó.

### 4.1. Điều kiện chéo hóa bằng bội

Giả sử đa thức đặc trưng của \(A\) phân tích hoàn toàn thành các nhân tử tuyến tính trên \(\mathbb F\). Khi đó \(A\) chéo hóa được trên \(\mathbb F\) khi và chỉ khi với mọi trị riêng \(\lambda\):

\[
\boxed{m_g(\lambda)=m_a(\lambda).}
\]

Tổng bội đại số của mọi trị riêng bằng \(n\). Nếu bội hình học bằng bội đại số tại từng trị riêng, tổng số chiều các không gian riêng bằng \(n\), nên ta có đủ \(n\) vectơ riêng độc lập để tạo cơ sở.

Ngược lại, nếu \(A\) chéo hóa được, số lần một trị riêng xuất hiện trên đường chéo của \(D\) bằng số vectơ riêng độc lập trong không gian riêng tương ứng; vì vậy hai bội bằng nhau.

Nếu đa thức đặc trưng không phân tích thành các nhân tử tuyến tính trên \(\mathbb F\), ma trận không thể chéo hóa trên trường đó, dù có thể chéo hóa trên một trường mở rộng như \(\mathbb C\).

## 5. Điều kiện đủ đơn giản: có đủ trị riêng phân biệt

Nếu ma trận \(n\times n\) có \(n\) trị riêng phân biệt trên trường \(\mathbb F\), thì nó chéo hóa được trên \(\mathbb F\).

Lý do là các vectơ riêng ứng với các trị riêng phân biệt luôn độc lập tuyến tính. Ta có thể chứng minh kết quả này bằng quy nạp theo số vectơ: trong một tổ hợp tuyến tính bằng 0, áp dụng \(A-\lambda_kI\) sẽ loại bỏ thành phần ứng với \(\lambda_k\); các trị riêng còn lại vẫn phân biệt, nên theo giả thiết quy nạp các hệ số tương ứng bằng 0, rồi hệ số cuối cũng bằng 0.

Đây là **điều kiện đủ**, không phải điều kiện cần. Một ma trận vẫn có thể chéo hóa được dù có trị riêng lặp, miễn là các không gian riêng có đủ số chiều.

## 6. Ví dụ chéo hóa được với trị riêng lặp

Xét:

\[
A=
\begin{bmatrix}
2&0&0\\
0&2&0\\
0&0&3
\end{bmatrix}.
\]

Ma trận đã ở dạng đường chéo. Đa thức đặc trưng:

\[
p_A(t)=(t-2)^2(t-3).
\]

Trị riêng 2 có bội đại số 2 và không gian riêng:

\[
E_2=\operatorname{span}\{(1,0,0),(0,1,0)\},
\]

nên bội hình học bằng 2.

Trị riêng 3 có bội đại số 1 và không gian riêng:

\[
E_3=\operatorname{span}\{(0,0,1)\},
\]

nên bội hình học bằng 1.

Tại mỗi trị riêng, bội hình học bằng bội đại số. Ma trận chéo hóa được dù không có ba trị riêng phân biệt.

Ví dụ này cho thấy không được dùng “có trị riêng lặp” để kết luận ma trận không chéo hóa được.

## 7. Ví dụ không chéo hóa được

Xét ma trận:

\[
A=
\begin{bmatrix}
2&1\\
0&2
\end{bmatrix}.
\]

Đa thức đặc trưng:

\[
p_A(t)=(t-2)^2.
\]

Trị riêng duy nhất là \(\lambda=2\), có bội đại số 2.

Không gian riêng:

\[
\begin{aligned}
E_2
&=\ker(A-2I)\\
&=\ker
\begin{bmatrix}
0&1\\
0&0
\end{bmatrix}.
\end{aligned}
\]

Điều kiện \(v_2=0\), nên:

\[
E_2=\operatorname{span}\{(1,0)\}.
\]

Vì:

\[
m_g(2)=1<2=m_a(2),
\]

ma trận chỉ có một hướng vectơ riêng độc lập, không đủ hai vectơ để tạo cơ sở của \(\mathbb R^2\). Do đó \(A\) không chéo hóa được.

Ma trận dạng này được gọi là ma trận khuyết (defective matrix). Trong dạng Jordan, phần tử 1 ngoài đường chéo thể hiện một khối Jordan kích thước lớn hơn 1.

## 8. Ví dụ dựng ma trận chéo hóa

Xét:

\[
A=
\begin{bmatrix}
1&1\\
0&2
\end{bmatrix}.
\]

Đa thức đặc trưng:

\[
p_A(t)=(t-1)(t-2).
\]

Hai trị riêng phân biệt là 1 và 2.

Với \(\lambda_1=1\):

\[
(A-I)v=0
\Rightarrow
\begin{bmatrix}
0&1\\
0&1
\end{bmatrix}
\begin{bmatrix}x\\y\end{bmatrix}=0,
\]

nên \(y=0\). Chọn:

\[
v_1=(1,0)^T.
\]

Với \(\lambda_2=2\):

\[
(A-2I)v=0
\Rightarrow
\begin{bmatrix}
-1&1\\
0&0
\end{bmatrix}
\begin{bmatrix}x\\y\end{bmatrix}=0,
\]

nên \(y=x\). Chọn:

\[
v_2=(1,1)^T.
\]

Lập ma trận có các vectơ riêng làm cột:

\[
P=
\begin{bmatrix}
1&1\\
0&1
\end{bmatrix},
\qquad
D=
\begin{bmatrix}
1&0\\
0&2
\end{bmatrix}.
\]

Ta có:

\[
P^{-1}=
\begin{bmatrix}
1&-1\\
0&1
\end{bmatrix}.
\]

Do đó:

\[
\boxed{A=PDP^{-1}.}
\]

Có thể kiểm tra bằng cách nhân \(PDP^{-1}\) để thu lại đúng ma trận \(A\).

## 9. Trường số thực và trường số phức

Khả năng chéo hóa phụ thuộc vào trường đang xét. Một ma trận thực có thể không có đủ vectơ riêng thực nhưng lại chéo hóa được trên \(\mathbb C\).

Xét ma trận quay:

\[
R=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}.
\]

Đa thức đặc trưng:

\[
p_R(t)=t^2+1.
\]

Trên \(\mathbb R\), đa thức không có nghiệm, nên \(R\) không có trị riêng thực và không thể chéo hóa trên \(\mathbb R\).

Trên \(\mathbb C\), hai trị riêng là \(i\) và \(-i\). Các vectơ:

\[
v_1=(1,-i)^T,\qquad v_2=(1,i)^T
\]

lần lượt thỏa:

\[
Rv_1=iv_1,\qquad Rv_2=-iv_2.
\]

Hai trị riêng phân biệt nên hai vectơ riêng độc lập trên \(\mathbb C\), và \(R\) chéo hóa được trên \(\mathbb C\).

Khi nói một ma trận “chéo hóa được”, cần nêu rõ trường \(\mathbb R\) hay \(\mathbb C\) nếu điều đó có thể ảnh hưởng đến kết luận.

## 10. Ma trận đối xứng thực và chéo hóa trực giao

Một kết quả đặc biệt quan trọng là **định lý phổ** (spectral theorem):

> Mọi ma trận đối xứng thực \(A=A^T\) đều chéo hóa được bằng một ma trận trực giao.

Nghĩa là tồn tại ma trận trực giao \(Q\), thỏa:

\[
Q^TQ=I,
\]

và ma trận đường chéo \(D\) sao cho:

\[
\boxed{A=QDQ^T.}
\]

Các cột của \(Q\) là một cơ sở trực chuẩn gồm các vectơ riêng của \(A\); mọi trị riêng đều là số thực.

Khác với chéo hóa tổng quát \(A=PDP^{-1}\), chéo hóa trực giao có:

\[
Q^{-1}=Q^T.
\]

Điều này giúp phép biến đổi tọa độ bảo toàn tích vô hướng, độ dài và góc.

### 10.1. Ví dụ ma trận đối xứng

Xét:

\[
A=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}.
\]

Trị riêng:

\[
\lambda_1=3,\qquad \lambda_2=1.
\]

Các vectơ riêng có thể chọn:

\[
v_1=(1,1)^T,\qquad v_2=(1,-1)^T.
\]

Chuẩn hóa:

\[
q_1=\frac1{\sqrt2}(1,1)^T,\qquad
q_2=\frac1{\sqrt2}(1,-1)^T.
\]

Đặt:

\[
Q=\frac1{\sqrt2}
\begin{bmatrix}
1&1\\
1&-1
\end{bmatrix},
\qquad
D=
\begin{bmatrix}
3&0\\
0&1
\end{bmatrix}.
\]

Khi đó \(Q^TQ=I\) và:

\[
A=QDQ^T.
\]

## 11. Tiêu chuẩn qua đa thức tối tiểu

Đa thức tối tiểu \(m_A(t)\) của ma trận \(A\) là đa thức đơn nhất bậc thấp nhất sao cho:

\[
m_A(A)=0.
\]

Một tiêu chuẩn tương đương cho chéo hóa là:

\[
\boxed{
A\text{ chéo hóa được trên }\mathbb F
\iff
m_A(t)\text{ phân tích thành tích các nhân tử tuyến tính phân biệt trên }\mathbb F.
}
\]

Nghĩa là có thể viết:

\[
m_A(t)=(t-\lambda_1)(t-\lambda_2)\cdots(t-\lambda_s),
\]

trong đó các \(\lambda_i\) đôi một khác nhau và thuộc \(\mathbb F\).

Không có nhân tử tuyến tính nào bị lặp. Tiêu chuẩn này đặc biệt hữu ích trong lý thuyết vì nó gói điều kiện chéo hóa vào một đa thức duy nhất; trong tính toán cụ thể, kiểm tra không gian riêng thường trực tiếp hơn.

## 12. Vì sao chéo hóa hữu ích?

Nếu:

\[
A=PDP^{-1},
\]

thì với số nguyên \(k\ge0\):

\[
\boxed{A^k=PD^kP^{-1}.}
\]

Vì \(D\) là đường chéo:

\[
D^k=\operatorname{diag}(\lambda_1^k,\ldots,\lambda_n^k).
\]

Thay vì nhân ma trận \(A\) với chính nó nhiều lần, ta chỉ cần lũy thừa từng trị riêng rồi đổi cơ sở.

Tương tự, với hàm mũ ma trận:

\[
e^{At}=Pe^{Dt}P^{-1},
\]

trong đó:

\[
e^{Dt}=\operatorname{diag}(e^{\lambda_1t},\ldots,e^{\lambda_nt}).
\]

Điều này hữu ích khi giải hệ phương trình vi phân tuyến tính:

\[
\frac{dx}{dt}=Ax.
\]

Nghiệm có thể được biểu diễn:

\[
x(t)=e^{At}x(0).
\]

Chéo hóa cũng giúp phân tích hành vi dài hạn:

- Nếu \(|\lambda_i|<1\) với mọi trị riêng, các thành phần riêng co lại khi lặp \(A^k\).
- Nếu có trị riêng có độ lớn lớn hơn 1, thành phần theo hướng riêng tương ứng có thể tăng.
- Trị riêng bằng 1 hoặc có độ lớn 1 có thể tạo thành phần không suy giảm; hành vi cụ thể còn phụ thuộc các trị riêng khác và vectơ ban đầu.

Với ma trận không chéo hóa được, dạng Jordan hoặc các phương pháp khác vẫn cho phép phân tích lũy thừa và hàm ma trận.

## 13. Quy trình kiểm tra một ma trận có chéo hóa được không

Với \(A\in\mathbb F^{n\times n}\):

1. **Tính đa thức đặc trưng**
   \[
   p_A(t)=\det(tI-A).
   \]
2. **Xác định các trị riêng** trong trường đang xét và bội đại số của từng trị riêng.
3. **Tìm không gian riêng**
   \[
   E_\lambda=\ker(A-\lambda I).
   \]
4. **Tính bội hình học**
   \[
   m_g(\lambda)=n-\operatorname{rank}(A-\lambda I).
   \]
5. **So sánh bội:** nếu đa thức đặc trưng phân tích hoàn toàn trên trường đang xét, kiểm tra \(m_g(\lambda)=m_a(\lambda)\) với mọi trị riêng.
6. **Kết luận:** nếu tổng số chiều các không gian riêng bằng \(n\), ma trận chéo hóa được.
7. **Dựng phép chéo hóa:** chọn một cơ sở vectơ riêng, đặt các vectơ làm cột \(P\), đặt trị riêng tương ứng lên đường chéo \(D\), rồi kiểm tra \(AP=PD\).

Khi ma trận có trị riêng phân biệt, bước so sánh bội có thể được thay bằng kết luận trực tiếp rằng các vectơ riêng ứng với các trị riêng phân biệt độc lập tuyến tính.

## 14. Chéo hóa trong tính toán số

Điều kiện chéo hóa là một khái niệm đại số chính xác. Trong tính toán dấu phẩy động, còn cần quan tâm đến độ ổn định:

- Ma trận \(P\) có thể gần suy biến hoặc có số điều kiện rất lớn.
- Sai số làm tròn khi tính vectơ riêng có thể làm phép biến đổi \(PDP^{-1}\) kém chính xác.
- Một ma trận gần khuyết có thể rất nhạy với nhiễu nhỏ dù về lý thuyết vẫn chéo hóa được.
- Với ma trận đối xứng thực, thuật toán trị riêng thường có tính ổn định tốt và có thể dùng cơ sở trực chuẩn.

Vì vậy, chéo hóa lý thuyết không đồng nghĩa mọi phép tính dựa trên \(P^{-1}\) đều ổn định về số. Trong ứng dụng, nên dùng thư viện đại số tuyến tính đã được kiểm chứng và chọn phân rã phù hợp.

## 15. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Cho rằng có trị riêng là đủ để chéo hóa | Có trị riêng không bảo đảm có đủ vectơ riêng độc lập | Kiểm tra tổng số chiều các không gian riêng |
| Cho rằng trị riêng lặp làm ma trận không chéo hóa được | Trị riêng lặp vẫn có thể có bội hình học bằng bội đại số | So sánh \(m_g\) và \(m_a\) |
| Dùng điều kiện \(n\) trị riêng phân biệt như điều kiện cần | Đây chỉ là điều kiện đủ | Dùng tiêu chuẩn cơ sở vectơ riêng hoặc bội |
| Nhầm bội đại số với bội hình học | Một đại lượng đếm nghiệm đa thức, đại lượng kia đếm số chiều không gian riêng | Tính riêng từng bội |
| Bỏ qua trường số đang xét | Ma trận thực có thể chỉ chéo hóa trên \(\mathbb C\) | Nêu rõ \(\mathbb R\) hay \(\mathbb C\) |
| Đặt vectơ riêng thành hàng của \(P\) trong khi dùng \(A=PDP^{-1}\) | Quy ước đúng là các vectơ riêng nằm ở cột | Kiểm tra đẳng thức \(AP=PD\) |
| Đặt trị riêng sai thứ tự trong \(D\) | Các cột của \(P\) và phần tử đường chéo phải tương ứng | Giữ cùng thứ tự khi lập \(P,D\) |
| Nhầm \(P^{-1}AP=D\) với \(PAP^{-1}=D\) | Thứ tự nhân ma trận không giao hoán | Xuất phát từ \(AP=PD\) |
| Cho rằng mọi ma trận đối xứng đều có thể dùng một \(P\) bất kỳ | Định lý phổ bảo đảm có ma trận trực giao \(Q\) phù hợp | Tìm cơ sở trực chuẩn gồm vectơ riêng |
| Bỏ qua điều kiện số khi tính nghịch đảo \(P\) | Ma trận có thể chéo hóa nhưng phép tính số nhạy | Kiểm tra số điều kiện và dùng thuật toán ổn định |

## 16. Bài tập tự kiểm tra

**Câu 1.** Phát biểu định nghĩa chéo hóa của ma trận vuông.

**Câu 2.** Nêu điều kiện cần và đủ để ma trận \(n\times n\) chéo hóa được theo cơ sở vectơ riêng.

**Câu 3.** Phân biệt bội đại số và bội hình học của một trị riêng.

**Câu 4.** Vì sao ma trận có \(n\) trị riêng phân biệt chéo hóa được?

**Câu 5.** Ma trận \(\operatorname{diag}(2,2,3)\) có chéo hóa được không dù có trị riêng lặp? Giải thích.

**Câu 6.** Xét \(A=\begin{bmatrix}2&1\\0&2\end{bmatrix}\). Tìm bội đại số, bội hình học của trị riêng và kết luận.

**Câu 7.** Vì sao ma trận quay \(\begin{bmatrix}0&-1\\1&0\end{bmatrix}\) không chéo hóa được trên \(\mathbb R\) nhưng chéo hóa được trên \(\mathbb C\)?

**Câu 8.** Phát biểu định lý phổ cho ma trận đối xứng thực.

**Câu 9.** Nếu \(A=PDP^{-1}\), hãy viết công thức \(A^k\) theo \(P,D\).

### Gợi ý đáp án

1. Tồn tại ma trận khả nghịch \(P\) và ma trận đường chéo \(D\) sao cho \(A=PDP^{-1}\).
2. Ma trận có \(n\) vectơ riêng độc lập tuyến tính tạo thành một cơ sở của \(\mathbb F^n\).
3. Bội đại số là số lần nghiệm xuất hiện trong đa thức đặc trưng; bội hình học là \(\dim\ker(A-\lambda I)\).
4. Vectơ riêng ứng với các trị riêng phân biệt độc lập tuyến tính; \(n\) vectơ như vậy tạo thành cơ sở.
5. Có. Trị riêng 2 có bội đại số và hình học đều bằng 2; trị riêng 3 có cả hai bội bằng 1.
6. Đa thức đặc trưng là \((t-2)^2\), bội đại số 2; không gian riêng là \(\operatorname{span}\{(1,0)^T\}\), bội hình học 1; ma trận không chéo hóa được.
7. Đa thức đặc trưng \(t^2+1\) không có nghiệm thực nhưng có hai nghiệm phức phân biệt \(i,-i\).
8. Mọi ma trận đối xứng thực chéo hóa trực giao: \(A=QDQ^T\), với \(Q^TQ=I\) và \(D\) đường chéo thực.
9. \(A^k=PD^kP^{-1}\), với \(D^k=\operatorname{diag}(\lambda_1^k,\ldots,\lambda_n^k)\).

## Kết luận

Ma trận vuông chéo hóa được khi và chỉ khi có đủ \(n\) vectơ riêng độc lập tuyến tính để tạo thành một cơ sở. Khi đa thức đặc trưng phân tích hoàn toàn trên trường đang xét, điều kiện tương đương là bội hình học bằng bội đại số tại mọi trị riêng. Có \(n\) trị riêng phân biệt là điều kiện đủ thuận tiện, nhưng trị riêng lặp không ngăn cản chéo hóa nếu không gian riêng vẫn đủ chiều. Cơ sở vectơ riêng biến phép biến đổi thành phép co giãn độc lập theo từng tọa độ, giúp tính lũy thừa, hàm ma trận và phân tích hệ tuyến tính. Với ma trận đối xứng thực, định lý phổ còn bảo đảm một cơ sở vectơ riêng trực chuẩn và phép chéo hóa trực giao.
