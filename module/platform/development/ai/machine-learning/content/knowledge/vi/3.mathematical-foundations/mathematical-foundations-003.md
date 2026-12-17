# Trị riêng, phân rã trị kỳ dị và trực giác về giảm chiều

Trong chương **Toán học nền tảng** của học phần **AI_MACHINE_LEARNING**, ta cần một số công cụ đại số tuyến tính để hiểu cách dữ liệu nhiều biến được biểu diễn và biến đổi. Đây là nền tảng cho việc **chuyển bài toán thực tế thành bài toán học máy**, chuẩn bị dữ liệu và đặc trưng, huấn luyện, so sánh các mô hình cổ điển, phân tích sai số và khả năng khái quát hóa. Ba ý tưởng chính của bài này là **trị riêng (eigenvalue)**, **phân rã giá trị kỳ dị (singular value decomposition, SVD)** và **giảm chiều tuyến tính**, đặc biệt là **phân tích thành phần chính (principal component analysis, PCA)**.

Sau bài học, bạn có thể:

1. Giải thích trị riêng và véc-tơ riêng dưới góc nhìn phép biến đổi tuyến tính.
2. Xác định ý nghĩa của trị riêng, véc-tơ riêng của ma trận hiệp phương sai.
3. Mô tả SVD cho cả ma trận vuông và ma trận chữ nhật; phân biệt giá trị kỳ dị với trị riêng.
4. Suy ra mối liên hệ giữa SVD của dữ liệu đã trừ trung bình và PCA.
5. Tính tỷ lệ phương sai được giữ lại, biểu diễn dữ liệu ở không gian ít chiều và sai số tái tạo trong ví dụ nhỏ.
6. Nhận biết khi nào giảm chiều hữu ích, khi nào có thể làm mất tín hiệu dự đoán, và cách tránh rò rỉ dữ liệu.

## 1. Vì sao cần giảm chiều?

Giả sử một hệ thống dự đoán giao hàng trễ có hàng trăm đặc trưng: thời gian đặt hàng, khoảng cách, thời tiết, mật độ đơn, loại cửa hàng, dữ liệu lịch sử theo khu vực... Một số đặc trưng có thể chứa thông tin gần giống nhau. Chẳng hạn, **quãng đường dự kiến** và **thời gian di chuyển dự kiến** thường tương quan, dù không đồng nhất.

Khi các điểm dữ liệu nhiều chiều thực chất tập trung gần một số ít hướng biến thiên, ta có thể biểu diễn chúng bằng ít tọa độ hơn. Mục tiêu có thể là:

- **Trực quan hóa:** đưa dữ liệu nhiều chiều về hai hoặc ba chiều để khảo sát.
- **Nén và giảm nhiễu:** lưu ít tọa độ hơn và bỏ bớt những hướng biến động nhỏ, nếu chúng chủ yếu mang nhiễu.
- **Hỗ trợ mô hình học máy:** giảm số chiều đầu vào cho một số thuật toán, giảm phụ thuộc tuyến tính giữa các đặc trưng và chi phí tính toán trong những điều kiện phù hợp.

Tuy nhiên, **giữ nhiều phương sai không đồng nghĩa giữ nhiều thông tin hữu ích cho nhãn cần dự đoán**. PCA tự nó không biết nhãn “giao trễ”; vì vậy, việc giảm chiều có cải thiện một mô hình dự đoán hay không phải được kiểm tra trên dữ liệu độc lập.

Hãy hình dung một đám mây điểm hai chiều dài và mỏng, nằm gần một đường chéo. Nếu đo vị trí dọc theo đường chéo, ta giữ phần lớn sự khác biệt giữa các điểm; tọa độ vuông góc với đường chéo thay đổi ít hơn và có thể tạm bỏ để biểu diễn dữ liệu bằng một số thay vì hai số.

## 2. Trị riêng và véc-tơ riêng: hướng đặc biệt của phép biến đổi

Với ma trận vuông thực $A\in\mathbb{R}^{d\times d}$, một **véc-tơ riêng** $\mathbf v\ne\mathbf 0$ và **trị riêng** $\lambda$ thỏa mãn:

$$
A\mathbf v=\lambda\mathbf v.
$$

Điều này có nghĩa: khi áp dụng phép biến đổi $A$ lên $\mathbf v$, ta nhận lại một véc-tơ **cùng phương** với $\mathbf v$ và được nhân bởi hệ số $\lambda$.

- Nếu $\lambda>1$, véc-tơ dài ra theo cùng hướng; nếu $0<\lambda<1$, véc-tơ ngắn đi.
- Nếu $\lambda<0$, véc-tơ còn đảo chiều; độ dài được nhân với $|\lambda|$.
- Nếu $\lambda=0$, véc-tơ bị đưa về véc-tơ không.
- Ta chỉ nói đến **véc-tơ riêng khác không**. Véc-tơ không thỏa $A\mathbf 0=\lambda\mathbf 0$ với mọi $\lambda$ nên không mang thông tin về hướng.

Trị riêng được tìm bằng phương trình đặc trưng:

$$
\det(A-\lambda I)=0.
$$

Sau khi tìm được $\lambda$, giải $(A-\lambda I)\mathbf v=\mathbf 0$ để tìm các véc-tơ riêng tương ứng. Không phải mọi ma trận thực đều có đủ véc-tơ riêng thực hay chéo hóa được trên số thực. **Ma trận đối xứng thực** là trường hợp đặc biệt quan trọng trong học máy vì có các trị riêng thực và một cơ sở véc-tơ riêng trực chuẩn.

### 2.1. Ví dụ: một ma trận đối xứng 2 × 2

Xét:

$$
A=\begin{bmatrix}3&1\\1&3\end{bmatrix}.
$$

Từ $\det(A-\lambda I)=(3-\lambda)^2-1=0$, ta tìm được hai trị riêng:

$$
\lambda_1=4,\qquad \lambda_2=2.
$$

Hai véc-tơ riêng đơn vị tương ứng là:

$$
\mathbf v_1=\frac1{\sqrt2}\begin{bmatrix}1\\1\end{bmatrix},
\qquad
\mathbf v_2=\frac1{\sqrt2}\begin{bmatrix}1\\-1\end{bmatrix}.
$$

Kiểm tra trực tiếp: $A\mathbf v_1=4\mathbf v_1$ và $A\mathbf v_2=2\mathbf v_2$. Nghĩa là ma trận tác động mạnh hơn theo hướng đường chéo $x_1=x_2$ so với hướng $x_1=-x_2$.

Đặt $Q=[\mathbf v_1\ \mathbf v_2]$ và $\Lambda=\operatorname{diag}(4,2)$. Vì $A$ đối xứng thực và $Q^\top Q=I$, ta có **phân rã trị riêng**:

$$
A=Q\Lambda Q^\top.
$$

Có thể hình dung phép biến đổi gồm ba bước: đổi hệ trục sang các hướng riêng bằng $Q^\top$, co giãn từng trục bằng $\Lambda$, rồi đổi về hệ trục cũ bằng $Q$.

**Phân biệt quan trọng:** trị riêng có thể âm hoặc phức đối với ma trận tổng quát. Riêng ma trận hiệp phương sai (sẽ gặp ngay sau đây) là đối xứng, nửa xác định dương nên mọi trị riêng của nó **không âm**.

## 3. Ma trận hiệp phương sai: biến thiên theo từng hướng

Giả sử có $n$ quan sát và $d$ đặc trưng số. Quy ước **mỗi hàng là một quan sát, mỗi cột là một đặc trưng**:

$$
X\in\mathbb R^{n\times d}.
$$

Trước khi thực hiện PCA thông thường, trừ trung bình từng cột. Gọi $\boldsymbol\mu\in\mathbb R^d$ là véc-tơ trung bình, và $X_c$ là ma trận đã được căn giữa:

$$
X_c=X-\mathbf 1_n\boldsymbol\mu^\top.
$$

Với $n\ge2$, ma trận **hiệp phương sai mẫu** là:

$$
C=\frac{1}{n-1}X_c^\top X_c
\quad\in\mathbb R^{d\times d}.
$$

Đường chéo $C_{jj}$ là phương sai của đặc trưng $j$; phần tử $C_{ij}$ là hiệp phương sai giữa hai đặc trưng $i$ và $j$. Khi chúng cùng tăng hoặc cùng giảm, hiệp phương sai thường dương; ngược chiều thường âm. Hiệp phương sai phụ thuộc đơn vị đo và không nhất thiết nằm trong khoảng $[-1,1]$ như hệ số tương quan.

Cho một véc-tơ đơn vị $\mathbf v\in\mathbb R^d$ với $\|\mathbf v\|_2=1$. Khi chiếu mỗi quan sát lên hướng $\mathbf v$, tọa độ một chiều thu được là:

$$
\mathbf z=X_c\mathbf v\in\mathbb R^n.
$$

Phương sai mẫu của những tọa độ này bằng:

$$
\operatorname{Var}(\mathbf z)=\frac{\|X_c\mathbf v\|_2^2}{n-1}
=\mathbf v^\top C\mathbf v.
$$

Đây là cầu nối từ **đại số tuyến tính** tới **dữ liệu**: đại lượng $\mathbf v^\top C\mathbf v$ đo mức dữ liệu trải rộng theo hướng $\mathbf v$. Hướng làm nó lớn nhất, với ràng buộc $\|\mathbf v\|_2=1$, là véc-tơ riêng ứng với **trị riêng lớn nhất của $C$**. Giá trị lớn nhất chính là trị riêng đó.

Ta có thể hiểu một số tính chất:

1. $C=C^\top$, nên chọn được các véc-tơ riêng trực giao và các trị riêng thực.
2. Với mọi $\mathbf v$, $\mathbf v^\top C\mathbf v=\|X_c\mathbf v\|_2^2/(n-1)\ge0$; vì thế các trị riêng của $C$ không âm.
3. Tổng các trị riêng bằng $\operatorname{tr}(C)$, tức **tổng phương sai của các đặc trưng**.
4. Nếu một trị riêng bằng 0, dữ liệu đã căn giữa không có biến thiên theo hướng riêng tương ứng (ngoại trừ sai số làm tròn số).

### 3.1. Nếu $A$ ở ví dụ trước là ma trận hiệp phương sai?

Nếu coi ma trận đối xứng ở phần 2.1 là một ma trận hiệp phương sai $C$, phương sai dọc theo $\mathbf v_1$ là $4$ và dọc theo $\mathbf v_2$ là $2$. Tổng phương sai bằng $6$. Khi chỉ giữ hướng $\mathbf v_1$, tỷ lệ phương sai được giữ là:

$$
\frac{\lambda_1}{\lambda_1+\lambda_2}=\frac4{4+2}=\frac23\approx66{,}7\%.
$$

Đây là **ví dụ về ma trận hiệp phương sai giả định**, độc lập với bộ dữ liệu số sẽ sử dụng ở phần 6. Nó cho thấy trị riêng có thể được hiểu như lượng biến thiên tương ứng với một hướng dữ liệu.

## 4. SVD: phân rã được cả ma trận chữ nhật

Trong thực tế, ma trận dữ liệu thường có $n$ hàng và $d$ cột với $n\ne d$. Khái niệm trị riêng $A\mathbf v=\lambda\mathbf v$ chỉ áp dụng trực tiếp cho **ma trận vuông**. **SVD** cho phép phân tích **mọi ma trận thực**, kể cả ma trận chữ nhật và ma trận không đủ hạng.

Với $A\in\mathbb R^{m\times n}$, phân rã SVD dạng rút gọn (thin/economy SVD) là:

$$
A=U\Sigma V^\top,
$$

trong đó, đặt $q=\min(m,n)$:

| Thành phần | Kích thước | Vai trò |
| --- | --- | --- |
| $U$ | $m\times q$ | Các cột trực chuẩn, gọi là véc-tơ kỳ dị trái. |
| $\Sigma$ | $q\times q$ | Ma trận đường chéo chứa các **giá trị kỳ dị** $\sigma_1\ge\sigma_2\ge\cdots\ge\sigma_q\ge0$. |
| $V^\top$ | $q\times n$ | Chuyển tọa độ theo các hướng kỳ dị phải; các cột của $V$ trực chuẩn. |

Cách nhìn trực giác: $V^\top$ mô tả những **hướng đầu vào**, $\Sigma$ co giãn theo mỗi hướng với hệ số không âm $\sigma_i$, còn $U$ mô tả **hướng đầu ra**. Với ma trận chữ nhật, có thể kèm thay đổi số chiều; vì vậy gọi toàn bộ ba phép chỉ là “phép quay” sẽ không chính xác.

Nếu $\operatorname{rank}(A)=r$, có đúng $r$ giá trị kỳ dị dương, và:

$$
A=\sum_{i=1}^{r}\sigma_i\mathbf u_i\mathbf v_i^\top.
$$

Mỗi hạng $\sigma_i\mathbf u_i\mathbf v_i^\top$ là một ma trận hạng 1. Các hạng được sắp từ độ lớn kỳ dị lớn đến nhỏ; bỏ những hạng cuối tạo nên phép **xấp xỉ hạng thấp**.

Với $\sigma_i>0$, ta còn có các quan hệ:

$$
A\mathbf v_i=\sigma_i\mathbf u_i,
\qquad A^\top\mathbf u_i=\sigma_i\mathbf v_i.
$$

### 4.1. Trị riêng và giá trị kỳ dị khác nhau như thế nào?

| Tiêu chí | Trị riêng, véc-tơ riêng | SVD, giá trị kỳ dị |
| --- | --- | --- |
| Ma trận đầu vào | Vuông | Vuông hoặc chữ nhật |
| Định nghĩa cốt lõi | $A\mathbf v=\lambda\mathbf v$ | $A=U\Sigma V^\top$ |
| Giá trị đặc trưng | $\lambda$ có thể âm, hoặc phức với ma trận thực không đối xứng | $\sigma_i$ luôn **thực, không âm** |
| Hướng | Véc-tơ riêng của cùng không gian đầu vào/đầu ra | Véc-tơ kỳ dị **phải** và **trái** có thể ở hai không gian khác chiều |
| Vai trò trong PCA | Phân rã ma trận hiệp phương sai | Phân rã trực tiếp ma trận dữ liệu đã căn giữa |

Không được đồng nhất trị riêng của một ma trận bất kỳ với giá trị kỳ dị của chính nó. Chẳng hạn $A=\operatorname{diag}(-3,2)$ có trị riêng $-3,2$ nhưng các giá trị kỳ dị là $3,2$.

### 4.2. Mối liên hệ đại số giữa SVD và trị riêng

Thay $A=U\Sigma V^\top$ vào $A^\top A$:

$$
A^\top A=V\Sigma^2V^\top.
$$

Tương tự, $AA^\top=U\Sigma^2U^\top$ (với thin SVD, các hướng còn thiếu nếu có tương ứng với trị riêng bằng 0). Do đó:

$$
A^\top A\mathbf v_i=\sigma_i^2\mathbf v_i,
\qquad
AA^\top\mathbf u_i=\sigma_i^2\mathbf u_i.
$$

Nói cách khác, các giá trị kỳ dị **bằng căn bậc hai các trị riêng không âm của $A^\top A$**; véc-tơ kỳ dị phải là các hướng riêng tương ứng. Các ma trận $A^\top A$ và $AA^\top$ có cùng tập trị riêng **dương**, tính cả số lần lặp; số trị riêng bằng 0 có thể khác nhau vì kích thước hai ma trận khác nhau.

Khi áp dụng SVD trực tiếp lên $X_c$:

$$
X_c=U\Sigma V^\top,
\qquad
C=\frac{X_c^\top X_c}{n-1}
=V\left(\frac{\Sigma^2}{n-1}\right)V^\top.
$$

Vì thế các **trục chính của PCA** chính là các cột đầu tiên của $V$; các **phương sai dọc trục chính** là $\lambda_i=\sigma_i^2/(n-1)$.

Đây là lý do các thư viện thường dùng SVD để thực hiện PCA mà không cần tạo tường minh ma trận hiệp phương sai $d\times d$, nhất là khi số đặc trưng lớn.

## 5. PCA: tìm hệ trục giữ nhiều phương sai nhất

**PCA** là phép biến đổi tuyến tính **không giám sát**. PCA chọn các trục trực giao sao cho:

- Trục thứ nhất giữ phương sai lớn nhất trong mọi hướng đơn vị.
- Trục thứ hai giữ phương sai lớn nhất trong các hướng vuông góc với trục thứ nhất.
- Các trục tiếp theo được chọn tương tự cho đến hết các hướng có thể xét.

Các trục lần lượt là những véc-tơ riêng của $C$ tương ứng với các trị riêng giảm dần (hay các véc-tơ kỳ dị phải của $X_c$). Gọi $V_k=[\mathbf v_1,\ldots,\mathbf v_k]\in\mathbb R^{d\times k}$, $k\le d$.

### 5.1. Chiếu và tái tạo

**Biểu diễn giảm chiều**, còn gọi là điểm số thành phần chính (principal component scores):

$$
Z=X_cV_k\quad\in\mathbb R^{n\times k}.
$$

Hàng thứ $i$ của $Z$ là biểu diễn $k$ chiều của quan sát thứ $i$. Vì $X_cV_k=U_k\Sigma_k$, ta cũng có thể tính scores trực tiếp từ SVD. Muốn quay lại gần đúng không gian đặc trưng ban đầu:

$$
\widehat X_c=ZV_k^\top=X_cV_kV_k^\top,
\qquad
\widehat X=\widehat X_c+\mathbf1_n\boldsymbol\mu^\top.
$$

Khi $k<\operatorname{rank}(X_c)$, thông tin dọc những trục bị bỏ đi sẽ **không thể khôi phục chính xác** từ $Z$. PCA là cách **nén có mất mát**, trừ trường hợp dữ liệu nằm trọn trong không gian con đã giữ.

### 5.2. Bao nhiêu thông tin được giữ?

Vì PCA xét phương sai, ta thường đo:

$$
\operatorname{ExplainedVarianceRatio}(k)
=\frac{\sum_{i=1}^k\lambda_i}{\sum_{i=1}^d\lambda_i}
=\frac{\sum_{i=1}^k\sigma_i^2}{\sum_{i=1}^{q}\sigma_i^2}.
$$

Đẳng thức sử dụng các trị riêng của hiệp phương sai $C$ và các giá trị kỳ dị của **chính ma trận đã căn giữa $X_c$**. Nếu tổng phương sai bằng 0 (mọi quan sát giống nhau sau căn giữa), tỷ lệ trên **không xác định**, nên không được diễn giải thành một tỷ lệ thông thường.

PCA với $k$ trục đầu tiên còn có tính chất tối ưu **sai số tái tạo bình phương** trong lớp các phép xấp xỉ tuyến tính hạng tối đa $k$ của dữ liệu đã căn giữa:

$$
\|X_c-\widehat X_c\|_F^2
=\sum_{i=k+1}^{q}\sigma_i^2
=(n-1)\sum_{i=k+1}^{d}\lambda_i.
$$

$\|\cdot\|_F$ là chuẩn Frobenius; bình phương của nó là tổng bình phương mọi phần tử. Đây là biểu hiện của định lý xấp xỉ hạng thấp tốt nhất (Eckart–Young–Mirsky) dưới chuẩn Frobenius. **Tối ưu sai số tái tạo không đảm bảo tối ưu độ chính xác dự đoán nhãn**.

### 5.3. Lựa chọn số chiều $k$

Có thể xem đồ thị các $\lambda_i$ hoặc $\sigma_i^2$ theo thứ tự giảm dần (**scree plot**), hoặc đường tỷ lệ phương sai tích lũy. Ví dụ, ta thử số chiều nhỏ nhất giữ được 90% hay 95% tổng phương sai, **nếu mục tiêu của ứng dụng coi tỷ lệ đó là hữu ích**. Đây là ngưỡng do người thiết kế chọn, không phải định luật.

Khi PCA đứng trước một mô hình học có giám sát, nên chọn $k$ bằng **validation/cross-validation chỉ trên dữ liệu huấn luyện**, kết hợp với chỉ số dự đoán và chi phí tính toán. Điểm uốn trên scree plot cũng chỉ là gợi ý. Khi ma trận dữ liệu đã căn giữa có hạng $r$, giữ $k\ge r$ không làm giảm thêm sai số tái tạo vì mọi giá trị kỳ dị còn lại bằng 0.

## 6. Ví dụ tính tay: từ dữ liệu đến PCA một chiều

Xét bốn quan sát, mỗi quan sát có hai đặc trưng số. Đây là **dữ liệu giả định** để làm phép tính; hai cột được giả sử đã cùng thang đo:

| Quan sát | $x_1$ | $x_2$ |
| --- | ---: | ---: |
| A | 2 | 0 |
| B | -2 | 0 |
| C | 0 | 1 |
| D | 0 | -1 |

Ta có:

$$
X=\begin{bmatrix}
2&0\\-2&0\\0&1\\0&-1
\end{bmatrix}.
$$

**Bước 1 — Căn giữa.** Trung bình cả hai cột đều bằng 0, vì vậy $X_c=X$.

**Bước 2 — Tính ma trận hiệp phương sai.** Với $n=4$:

$$
X_c^\top X_c=
\begin{bmatrix}8&0\\0&2\end{bmatrix},
\qquad
C=\frac13\begin{bmatrix}8&0\\0&2\end{bmatrix}.
$$

**Bước 3 — Tìm trị riêng, trục chính.** Vì $C$ đã là ma trận đường chéo:

$$
\lambda_1=\frac83,\quad \mathbf v_1=\begin{bmatrix}1\\0\end{bmatrix};
\qquad
\lambda_2=\frac23,\quad \mathbf v_2=\begin{bmatrix}0\\1\end{bmatrix}.
$$

Hướng $x_1$ có phương sai lớn hơn hướng $x_2$. Nếu chỉ lấy một chiều, PCA chọn $\mathbf v_1$.

**Bước 4 — Liên hệ SVD.** Vì các trị riêng của $X_c^\top X_c$ là $8$ và $2$, các giá trị kỳ dị của $X_c$ là:

$$
\sigma_1=\sqrt8=2\sqrt2,\qquad \sigma_2=\sqrt2.
$$

Một phân rã SVD rút gọn hợp lệ là:

$$
U=\begin{bmatrix}
\frac1{\sqrt2}&0\\
-\frac1{\sqrt2}&0\\
0&\frac1{\sqrt2}\\
0&-\frac1{\sqrt2}
\end{bmatrix},
\quad
\Sigma=\begin{bmatrix}2\sqrt2&0\\0&\sqrt2\end{bmatrix},
\quad V=I_2.
$$

Kiểm tra $U\Sigma V^\top=X$. Dấu của véc-tơ kỳ dị có thể đảo đồng thời ở cột tương ứng của $U$ và $V$ mà không thay đổi tích; vì vậy các thư viện có thể trả về scores mang dấu ngược với biểu thức dưới đây.

**Bước 5 — Chiếu còn một chiều.** Chọn $k=1$, ta có:

$$
Z=X_c\mathbf v_1=
\begin{bmatrix}2\\-2\\0\\0\end{bmatrix}.
$$

Biểu diễn mới chỉ còn **một số trên mỗi quan sát**. Hai quan sát C và D bị chiếu về cùng điểm 0 dù ban đầu khác nhau dọc trục $x_2$.

**Bước 6 — Tỷ lệ phương sai và sai số tái tạo.**

$$
\operatorname{ExplainedVarianceRatio}(1)
=\frac{8/3}{8/3+2/3}=\frac8{10}=80\%.
$$

Tái tạo bằng $\widehat X=Z\mathbf v_1^\top$ (trung bình bằng 0):

$$
\widehat X=
\begin{bmatrix}
2&0\\-2&0\\0&0\\0&0
\end{bmatrix},
\qquad
\|X-\widehat X\|_F^2=1^2+(-1)^2=2.
$$

Tổng bình phương độ lệch ban đầu là $\|X_c\|_F^2=8+2=10$, nên tỷ lệ năng lượng bình phương giữ lại là $8/10=80\%$. Phần bị bỏ là $20\%$, đúng bằng $2/10$. Những tỷ lệ này đo **phương sai/sai số tái tạo**, không phải “độ chính xác 80%” của một mô hình phân loại.

Nếu bài toán sau đó cần phân biệt C và D vì hai quan sát mang nhãn khác nhau, phép chiếu lên một chiều này **làm mất hoàn toàn khả năng phân biệt chúng**: cả hai đều có tọa độ $Z=0$. Đó là ví dụ trực tiếp cho giới hạn của PCA trong bài toán có nhãn.

## 7. Thực hành SVD và PCA bằng NumPy

Ví dụ sau tái hiện bộ dữ liệu ở phần 6. Chỉ cần NumPy để tính SVD, phương sai giải thích, phép chiếu và sai số tái tạo; mã **chưa thực hiện huấn luyện mô hình dự đoán hay đánh giá khái quát hóa**.

```python
import numpy as np

# Hang la quan sat, cot la dac trung
X = np.array([
    [ 2.0,  0.0],
    [-2.0,  0.0],
    [ 0.0,  1.0],
    [ 0.0, -1.0],
])

# 1) Can giua tren cac mau dang co (du lieu minh hoa)
mean = X.mean(axis=0)
X_centered = X - mean

# 2) Thin SVD: X_centered = U @ diag(s) @ Vt
U, s, Vt = np.linalg.svd(X_centered, full_matrices=False)

# 3) PCA: gia tri rieng cua ma tran hiep phuong sai
eigenvalues = s**2 / (X.shape[0] - 1)
explained_ratio = eigenvalues / eigenvalues.sum()

# 4) Chieu xuong k chieu va tai tao
k = 1
components = Vt[:k, :]                 # (k, d)
Z = X_centered @ components.T          # (n, k)
X_reconstructed = Z @ components + mean

reconstruction_sse = np.sum((X - X_reconstructed)**2)

print("Singular values:", np.round(s, 6))
print("Explained ratios:", np.round(explained_ratio, 3))
print("Reduced shape:", Z.shape)
print("Reconstruction SSE:", round(float(reconstruction_sse), 3))
```

Kết quả cần đối chiếu (sai số làm tròn không đáng kể):

```text
Singular values: [2.828427 1.414214]
Explained ratios: [0.8 0.2]
Reduced shape: (4, 1)
Reconstruction SSE: 2.0
```

Trong đoạn mã:

- `mean` và `X_centered` làm rõ bước **căn giữa** dữ liệu.
- `Vt[:k, :]` chứa các **hướng thành phần chính**; `s**2/(n-1)` cho phương sai trên từng hướng.
- `Z` là dữ liệu giảm chiều; `X_reconstructed` là xấp xỉ đưa trở lại không gian ban đầu.
- `reconstruction_sse` đo thông tin bị bỏ dưới **tổng sai số bình phương**, không phải một chỉ số phân loại.

Khi dùng dữ liệu thật có train/validation/test, **không được làm đúng đoạn mã trên bằng cách ghép toàn bộ tập lại để tính `mean` và SVD**. Phải học các thống kê tiền xử lý và hướng PCA trên **train**; sau đó áp dụng đúng `mean`, phép chuẩn hóa và `components` đã học lên validation/test hay dữ liệu mới.

## 8. Đặt PCA vào quy trình học máy cổ điển

PCA là một phép **biến đổi đặc trưng**, không tự giải một bài toán hồi quy/phân loại có giám sát. Ví dụ với bài toán giao hàng trễ:

```text
Lich su don hang + nhan tre/dung gio
             |
  Chia train / validation / test
             |
  Train: xu ly thieu, ma hoa, chuan hoa
             |
         Fit PCA tren train
             |
       Chon k theo validation
             |
 Train mo hinh Logistic Regression
       hoac mo hinh co dien khac
             |
 Danh gia du doan, so voi baseline
             |
  Test doc lap khi da chot lua chon
```

Một trình tự triển khai:

1. **Nêu câu hỏi và tiêu chí đánh giá:** dự đoán nhãn nào, tại thời điểm nào, ưu tiên recall, precision, MAE hay một chi phí vận hành cụ thể?
2. **Chia dữ liệu phù hợp:** theo thời gian nếu cần mô phỏng dự đoán tương lai; giữ những bản ghi phụ thuộc trong cùng nhóm để tránh rò rỉ.
3. **Fit tiền xử lý trên train:** điền giá trị thiếu, mã hóa phân loại, chuẩn hóa/standardize nếu cần; áp dụng cùng biến đổi lên validation/test.
4. **Fit PCA trên phần train đã xử lý:** lấy các thành phần chính và thử một số giá trị $k$.
5. **Huấn luyện mô hình ở không gian mới:** ví dụ hồi quy logistic, SVM hay k-nearest neighbors; điều chỉnh $k$ và siêu tham số của mô hình chỉ bằng train/validation hoặc cross-validation đúng cách.
6. **So sánh với baseline không PCA:** xét chỉ số trên validation, thời gian tính, tính dễ giải thích; chỉ chốt PCA nếu có lợi ích phù hợp mục tiêu.
7. **Đánh giá cuối trên test độc lập:** không lặp lại việc sửa $k$ theo test; triển khai nguyên pipeline gồm tiền xử lý, PCA và mô hình.

### 8.1. Có nên chuẩn hóa trước PCA?

PCA tối đa hóa **phương sai**, nên rất nhạy với thang đo. Ví dụ, một đặc trưng đo bằng **đồng** có phương sai số học rất lớn so với một đặc trưng đo bằng **km**, dù chưa chắc hữu ích hơn. Thực hành phổ biến với đặc trưng có đơn vị khác nhau là **standardize**:

$$
x_j'=\frac{x_j-\mu_j}{s_j},
$$

trong đó $\mu_j$ và $s_j$ là trung bình và độ lệch chuẩn của **cột $j$ trên train**; cần xử lý riêng cột có $s_j=0$. Sau chuẩn hóa, PCA xem các cột theo thang đo độ lệch chuẩn và gần với phân tích trên ma trận tương quan (nếu cách tính độ lệch chuẩn nhất quán).

Nhưng chuẩn hóa không phải luôn bắt buộc. Nếu các biến đã cùng đơn vị và độ lớn phương sai có ý nghĩa vật lý mà ta muốn giữ, PCA trên dữ liệu chỉ căn giữa có thể phù hợp hơn. Quyết định phải dựa trên mục tiêu học và đánh giá thực nghiệm.

### 8.2. Trường hợp hữu ích và giới hạn

| Tình huống | PCA/SVD có thể giúp gì? | Cần chú ý gì? |
| --- | --- | --- |
| Nhiều đặc trưng số tương quan mạnh | Tìm các trục trực giao, giảm dư thừa tuyến tính. | Thành phần chính là tổ hợp nhiều cột nên khó diễn giải trực tiếp. |
| Trực quan hóa dữ liệu nhiều chiều | Chiếu xuống 2D/3D để khảo sát cấu trúc. | Các nhóm có thể chồng lấn trên biểu đồ dù tách được ở chiều bị bỏ. |
| Dữ liệu có nhiễu ở hướng phương sai nhỏ | Xấp xỉ hạng thấp có thể lọc một phần nhiễu. | Phương sai nhỏ cũng có thể là tín hiệu dự đoán quan trọng. |
| Nhiều đặc trưng hơn số mẫu | Hạng của dữ liệu đã căn giữa không vượt quá $\min(n-1,d)$. | Không có nghĩa mọi mô hình sau PCA đều khái quát hóa tốt. |
| Dữ liệu thưa rất lớn (ví dụ đếm từ) | Truncated SVD có thể giảm số chiều mà không cần căn giữa ma trận thưa. | **Truncated SVD trên dữ liệu chưa căn giữa không đồng nhất với PCA chuẩn**. |
| Dữ liệu nằm trên cấu trúc cong/phi tuyến | PCA cung cấp xấp xỉ bằng không gian con tuyến tính. | Có thể không giữ tốt hình dạng phi tuyến; cần phương pháp khác nếu mục tiêu đòi hỏi. |

PCA không chọn “một vài cột gốc” mà tạo ra các **trục mới là tổ hợp tuyến tính** của các cột. Đây là **feature extraction**, khác **feature selection** (chọn một tập con các cột gốc). Một thành phần chính cũng không tự động mang ý nghĩa nhân quả.

### 8.3. Các lỗi thường gặp

| Lỗi | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| Áp dụng công thức trị riêng trực tiếp cho ma trận dữ liệu chữ nhật | Trị riêng chuẩn cần ma trận vuông. | Dùng SVD của $X_c$, hoặc trị riêng của $X_c^\top X_c$. |
| Đồng nhất $\lambda_i$ với $\sigma_i$ | Với hiệp phương sai, $\lambda_i=\sigma_i^2/(n-1)$, không phải $\lambda_i=\sigma_i$. | Luôn kiểm tra ma trận và mẫu số đang sử dụng. |
| Dùng PCA mà chưa căn giữa | Thành phần thu được có thể phản ánh trung bình thay vì biến thiên quanh trung bình. | Căn giữa các cột; với dữ liệu thưa, xét kỹ lựa chọn truncated SVD. |
| Đưa toàn bộ train/validation/test vào PCA trước khi chia | Hướng trục đã sử dụng thông tin từ tập đánh giá. | Chia trước; fit mọi phép biến đổi trên train. |
| Chọn $k$ chỉ theo phần trăm phương sai | Có thể mất đặc trưng phương sai thấp nhưng quan trọng cho nhãn. | Kiểm tra chỉ số tác vụ trên validation, so với baseline. |
| Coi trị riêng lớn luôn là “quan trọng” với bài toán | PCA không nhìn nhãn hoặc chi phí quyết định. | Đánh giá liên hệ với mục tiêu thực tế. |
| So sánh trực tiếp dấu véc-tơ riêng giữa hai lần chạy | Dấu của véc-tơ riêng/véc-tơ kỳ dị không duy nhất; trục có trị riêng lặp có thể quay trong cùng không gian con. | So sánh không gian con, phép chiếu và chất lượng tái tạo. |
| Bỏ qua ngoại lệ hoặc sai đơn vị | PCA có thể bị chi phối bởi outlier hoặc đặc trưng có độ lớn vượt trội. | Kiểm tra dữ liệu, chuẩn hóa phù hợp, cân nhắc phương pháp bền vững khi cần. |

## 9. Tự luyện tập

**Bài 1 — Trị riêng cơ bản.** Cho ma trận $B=\operatorname{diag}(5,1)$. Hãy tìm các trị riêng, véc-tơ riêng đơn vị theo trục tọa độ. Nếu $B$ là ma trận hiệp phương sai, giữ trục chính đầu tiên sẽ bảo toàn bao nhiêu phần trăm tổng phương sai?

**Bài 2 — Kích thước SVD.** Một tập dữ liệu đã căn giữa có $100$ hàng (mẫu) và $20$ cột (đặc trưng). Viết kích thước của $U,\Sigma,V^\top$ trong thin SVD; kích thước của $Z$ nếu giữ $k=3$ thành phần PCA.

**Bài 3 — Trị riêng hay giá trị kỳ dị?** Ma trận $D=\operatorname{diag}(-4,3)$ có các trị riêng và giá trị kỳ dị nào? Tại sao hai tập giá trị khác nhau?

**Bài 4 — Năng lượng giữ lại.** Một ma trận dữ liệu đã căn giữa có các giá trị kỳ dị $\sigma=[5,3,2]$. Nếu giữ hai thành phần đầu, hãy tính tỷ lệ phương sai giữ lại và tổng sai số tái tạo bình phương tốt nhất dưới chuẩn Frobenius.

**Bài 5 — Thiết kế pipeline.** Bạn muốn dùng PCA trước hồi quy logistic dự đoán giao hàng trễ, có train/validation/test. Nêu ngắn gọn: (a) fit trung bình/standard scaler/PCA trên tập nào; (b) dùng tập nào để chọn $k$; (c) vì sao cần đo recall và precision ngoài tỷ lệ phương sai giải thích.

### Gợi ý tự đối chiếu

1. $B$ có $\lambda_1=5$ với $\mathbf v_1=(1,0)^\top$ và $\lambda_2=1$ với $\mathbf v_2=(0,1)^\top$. Tỷ lệ phương sai một chiều là $5/(5+1)=5/6\approx83{,}33\%$.
2. Với $m=100,n=20,q=20$, thin SVD có $U:100\times20$, $\Sigma:20\times20$, $V^\top:20\times20$. PCA $k=3$ cho $Z:100\times3$.
3. Trị riêng của $D$ là $-4,3$; giá trị kỳ dị là $4,3$ vì SVD lấy căn của trị riêng không âm của $D^\top D=\operatorname{diag}(16,9)$.
4. Tổng bình phương các giá trị kỳ dị là $25+9+4=38$; tỷ lệ giữ lại bằng $(25+9)/38=34/38\approx89{,}47\%$. Sai số tái tạo Frobenius bình phương là $2^2=4$.
5. (a) Chỉ fit các thống kê biến đổi và PCA bằng **train**, sau đó transform validation/test theo đúng pipeline. (b) Chọn $k$ bằng validation hoặc cross-validation trên phần dữ liệu dùng phát triển mô hình, giữ test độc lập. (c) PCA không dùng nhãn nên giữ phương sai cao chưa chắc phát hiện được đơn trễ; recall, precision phản ánh lỗi cảnh báo và bỏ sót.

## 10. Tổng kết

**Trị riêng và véc-tơ riêng** chỉ ra những hướng được ma trận vuông tác động bằng một hệ số; với **ma trận hiệp phương sai**, trị riêng cho biết phương sai trên các hướng trực giao. **SVD** phân tích được cả ma trận chữ nhật thành các hướng và độ lớn biến thiên, đồng thời cho quan hệ $\lambda_i=\sigma_i^2/(n-1)$ khi áp dụng lên dữ liệu đã căn giữa để làm PCA. **PCA** chọn một số hướng đầu tiên để giữ nhiều phương sai và giảm sai số tái tạo trong số các phép xấp xỉ tuyến tính cùng số chiều.

Trong học máy, đây là công cụ thiết kế đặc trưng và phân tích dữ liệu, **không thay thế việc chọn mục tiêu, chia tập dữ liệu đúng, đánh giá trên mẫu chưa gặp và phân tích sai số dự đoán**. Một phép giảm chiều có ích khi nó giúp giải bài toán thực tế và cho kết quả khái quát hóa phù hợp sau kiểm chứng.
