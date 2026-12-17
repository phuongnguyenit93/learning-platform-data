# Vector, ma trận, tích vô hướng và phép biến đổi tuyến tính

Trong học máy, mỗi quan sát thường được biểu diễn bằng **vector đặc trưng**, nhiều quan sát tạo thành **ma trận dữ liệu**, còn mô hình sử dụng các phép toán trên vector và ma trận để tính dự đoán, đo sai số và cập nhật tham số. Nắm vững các phép toán này giúp bạn hiểu vì sao một mô hình tuyến tính hoạt động, kiểm tra kích thước dữ liệu khi lập trình và nhận ra giới hạn của một cách biểu diễn đặc trưng.

Bài học thuộc chương **Toán học nền tảng** của module **AI_MACHINE_LEARNING**. Kiến thức được đặt trong quy trình chuyển bài toán thực tế thành bài toán học máy: chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Mọi ví dụ số bên dưới đều là ví dụ minh họa, không phải dữ liệu thực nghiệm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Biểu diễn một đối tượng dưới dạng vector và tập quan sát dưới dạng ma trận với kích thước rõ ràng.
2. Thực hiện phép cộng, nhân vô hướng, chuẩn, khoảng cách, tích vô hướng và hiểu ý nghĩa hình học của chúng.
3. Kiểm tra điều kiện nhân ma trận, tính tích ma trận và phân biệt nhân ma trận với nhân từng phần tử.
4. Giải thích định nghĩa phép biến đổi tuyến tính, phân biệt nó với phép biến đổi affine và đọc được các biến đổi hình học cơ bản.
5. Liên hệ các công thức với dự đoán của mô hình hồi quy, phân loại tuyến tính và các phép đo tương đồng trong ML.
6. Viết được phép toán tương ứng trong NumPy và phát hiện các lỗi kích thước thường gặp.

## 1. Vector: cách lưu nhiều đặc trưng trong một đối tượng

### 1.1. Vector và số chiều

Một **vector** có thể hiểu ban đầu là danh sách có thứ tự các số. Chẳng hạn, ta muốn biểu diễn một khách hàng qua ba đặc trưng đã được quy ước:

- Số lần truy cập trong tuần: 8.
- Số giao dịch trong tháng: 2.
- Số tháng đã sử dụng dịch vụ: 12.

Khi đó:

\[
\mathbf{x}=\begin{bmatrix}8\\2\\12\end{bmatrix}\in\mathbb{R}^{3}.
\]

Ký hiệu \(\mathbb{R}^{3}\) nghĩa là vector có ba tọa độ thực. Trong bài học, ta quy ước \(\mathbf{x}\) là **vector cột** kích thước \(3\times 1\). Vector hàng tương ứng là \(\mathbf{x}^{\mathsf T}=[8\;2\;12]\), kích thước \(1\times3\); ký hiệu \(\mathsf T\) là *chuyển vị*.

Một vector không nhất thiết luôn biểu diễn vị trí trong không gian vật lý. Trong ML, tọa độ có thể là số liệu kinh doanh, thông số cảm biến, điểm số, hoặc giá trị đặc trưng đã biến đổi. **Thứ tự tọa độ và ý nghĩa từng tọa độ phải được giữ nhất quán** giữa dữ liệu huấn luyện và dữ liệu dự đoán.

Hai vector chỉ cộng hoặc trừ trực tiếp được khi có cùng số chiều và các tọa độ tương ứng có cùng ý nghĩa.

### 1.2. Cộng vector và nhân với một số

Cho \(\mathbf{u}=(2,1)^{\mathsf T}\), \(\mathbf{v}=(-1,3)^{\mathsf T}\), \(c=2\):

\[
\mathbf{u}+\mathbf{v}=\begin{bmatrix}1\\4\end{bmatrix},
\quad
\mathbf{u}-\mathbf{v}=\begin{bmatrix}3\\-2\end{bmatrix},
\quad
c\mathbf{u}=\begin{bmatrix}4\\2\end{bmatrix}.
\]

Tổng quát với \(\mathbf{u},\mathbf{v}\in\mathbb R^d\), ta tính theo từng tọa độ:

\[
(\mathbf{u}+\mathbf{v})_j=u_j+v_j,
\qquad (c\mathbf{u})_j=cu_j.
\]

Phép nhân với **một số** ở đây gọi là *nhân vô hướng* (*scalar multiplication*), khác với **tích vô hướng** của hai vector ở phần sau.

### 1.3. Độ dài, khoảng cách và chuẩn hóa

**Chuẩn Euclid** (chuẩn \(L_2\)) của vector \(\mathbf{x}\in\mathbb R^d\):

\[
\|\mathbf{x}\|_2=\sqrt{x_1^2+x_2^2+\cdots+x_d^2}.
\]

Ví dụ \(\mathbf{u}=(3,4)^{\mathsf T}\) có \(\|\mathbf{u}\|_2=\sqrt{9+16}=5\). Khoảng cách Euclid giữa hai điểm/vector cùng chiều là:

\[
d(\mathbf{u},\mathbf{v})=\|\mathbf{u}-\mathbf{v}\|_2.
\]

Với vector **khác vector không** \(\mathbf{u}\), ta có thể chuẩn hóa về độ dài 1:

\[
\widehat{\mathbf{u}}=\frac{\mathbf{u}}{\|\mathbf{u}\|_2},
\qquad \|\widehat{\mathbf{u}}\|_2=1.
\]

Không được chia cho \(\|\mathbf{0}\|_2=0\). Trong bài toán tìm hàng xóm gần nhất (*k-nearest neighbors*), khoảng cách có thể dùng để so sánh các quan sát, nhưng việc một đặc trưng đo bằng nghìn đồng còn đặc trưng khác đo bằng số lần truy cập có thể khiến khoảng cách bị chi phối bởi thang đo. Khi đó, cần cân nhắc chuẩn hóa/thay đổi tỷ lệ đặc trưng phù hợp với ý nghĩa nghiệp vụ và dữ liệu huấn luyện.

## 2. Tích vô hướng: từ phép nhân thành một con số

### 2.1. Định nghĩa và ví dụ

Với hai vector cùng số chiều \(\mathbf{u},\mathbf{v}\in\mathbb R^d\), **tích vô hướng** (*dot product*, hay *inner product* Euclid) là:

\[
\boxed{\mathbf{u}\cdot\mathbf{v}=\mathbf{u}^{\mathsf T}\mathbf{v}
=\sum_{j=1}^{d}u_jv_j}
\]

Đầu vào là hai vector; kết quả là **một số**, không phải vector. Ví dụ:

\[
\mathbf{u}=\begin{bmatrix}2\\1\end{bmatrix},\quad
\mathbf{v}=\begin{bmatrix}1\\3\end{bmatrix}
\quad\Longrightarrow\quad
\mathbf{u}\cdot\mathbf{v}=2\cdot1+1\cdot3=5.
\]

Nếu \(\mathbf{w}\) là các trọng số của mô hình và \(\mathbf{x}\) là đặc trưng của một quan sát, tích \(\mathbf{w}^{\mathsf T}\mathbf{x}\) tạo thành một **điểm số có trọng số**. Trong học máy tuyến tính, đây là thành phần chính của giá trị dự đoán trước khi cộng bias hoặc áp dụng hàm kích hoạt.

### 2.2. Ý nghĩa hình học: góc giữa hai vector

Khi cả hai vector khác \(\mathbf 0\), tích vô hướng còn thỏa mãn:

\[
\mathbf{u}\cdot\mathbf{v}
=\|\mathbf{u}\|_2\,\|\mathbf{v}\|_2\cos\theta,
\]

với \(\theta\) là góc giữa hai vector. Từ đó, **độ tương đồng cosine** được định nghĩa:

\[
\cos\theta=\frac{\mathbf{u}\cdot\mathbf{v}}
{\|\mathbf{u}\|_2\|\mathbf{v}\|_2}.
\]

Đối với vector thực khác không, độ tương đồng cosine nằm trong \([-1,1]\):

| Giá trị | Ý nghĩa hình học |
| --- | --- |
| Gần \(1\) | Hai vector gần cùng hướng. |
| Gần \(0\) | Hai vector gần vuông góc. |
| Gần \(-1\) | Hai vector gần ngược hướng. |

Trong ví dụ trên, \(\|\mathbf{u}\|_2=\sqrt{5}\), \(\|\mathbf{v}\|_2=\sqrt{10}\), do đó:

\[
\cos\theta=\frac{5}{\sqrt5\sqrt{10}}
=\frac{1}{\sqrt2}\approx0{,}7071.
\]

Với \(\mathbf{a}=(1,2)^{\mathsf T}\) và \(\mathbf{b}=(2,-1)^{\mathsf T}\), ta có \(\mathbf{a}\cdot\mathbf{b}=2-2=0\), nên hai vector **vuông góc**. Tích vô hướng cũng có tính tuyến tính theo từng đối số:

\[
(\alpha\mathbf{u}+\beta\mathbf{v})\cdot\mathbf{w}
=\alpha(\mathbf{u}\cdot\mathbf{w})
+\beta(\mathbf{v}\cdot\mathbf{w}).
\]

**Phân biệt:** tích vô hướng thô bị ảnh hưởng bởi độ dài của hai vector; cosine xét **hướng** khi bỏ ảnh hưởng của độ lớn. Nếu một trong hai vector là vector không, cosine **không xác định** nếu chưa có quy ước xử lý riêng của ứng dụng. Cosine cao cũng không tự chứng minh hai khách hàng/sản phẩm giống nhau về mặt nghiệp vụ: điều đó còn tùy cách xây dựng đặc trưng.

### 2.3. Phép chiếu của một vector

Chiếu \(\mathbf{x}\) lên hướng của \(\mathbf{v}\ne\mathbf 0\):

\[
\operatorname{proj}_{\mathbf v}(\mathbf x)
=\frac{\mathbf x^{\mathsf T}\mathbf v}
{\mathbf v^{\mathsf T}\mathbf v}\,\mathbf v.
\]

Ví dụ \(\mathbf{x}=(3,2)^{\mathsf T}\), \(\mathbf{v}=(1,0)^{\mathsf T}\): phần của \(\mathbf{x}\) nằm theo trục ngang là \((3,0)^{\mathsf T}\). Phép chiếu minh họa ý tưởng giữ lại một phần thông tin theo một hướng đặc trưng; các phương pháp giảm chiều như PCA có liên hệ với việc chiếu lên những hướng được chọn từ dữ liệu.

## 3. Ma trận: tổ chức nhiều vector và tính toán hàng loạt

### 3.1. Kích thước và phần tử

**Ma trận** \(A\in\mathbb R^{m\times n}\) có \(m\) hàng và \(n\) cột. Phần tử tại hàng \(i\), cột \(j\) là \(A_{ij}\). Ví dụ:

\[
A=\begin{bmatrix}
1&2&0\\
0&1&3
\end{bmatrix}\in\mathbb R^{2\times3}.
\]

Vector cột \(d\) chiều có thể xem là ma trận \(d\times1\). Chuyển vị hoán đổi hàng và cột:

\[
A^{\mathsf T}
=\begin{bmatrix}1&0\\2&1\\0&3\end{bmatrix}
\in\mathbb R^{3\times2}.
\]

Hai ma trận chỉ cộng trực tiếp nếu có cùng kích thước; phép cộng và nhân với một số diễn ra theo từng phần tử:

\[
(A+B)_{ij}=A_{ij}+B_{ij},
\qquad (cA)_{ij}=cA_{ij}.
\]

### 3.2. Nhân ma trận: điều kiện số cột bằng số hàng

Nếu \(A\in\mathbb R^{m\times n}\) và \(B\in\mathbb R^{n\times p}\), tích \(AB\) tồn tại và có kích thước \(m\times p\):

\[
\boxed{(AB)_{ij}=\sum_{k=1}^{n}A_{ik}B_{kj}},
\qquad
(m\times n)(n\times p)\to(m\times p).
\]

Mỗi phần tử của tích chính là tích vô hướng giữa **hàng thứ \(i\) của A** và **cột thứ \(j\) của B**. Ví dụ:

\[
A=\begin{bmatrix}1&2&0\\0&1&3\end{bmatrix},
\quad
B=\begin{bmatrix}1&0\\2&1\\0&2\end{bmatrix},
\]

\[
AB=\begin{bmatrix}
1\cdot1+2\cdot2+0\cdot0&1\cdot0+2\cdot1+0\cdot2\\
0\cdot1+1\cdot2+3\cdot0&0\cdot0+1\cdot1+3\cdot2
\end{bmatrix}
=\begin{bmatrix}5&2\\2&7\end{bmatrix}.
\]

Lưu ý:

- Nhân ma trận **không giao hoán** nói chung: \(AB\ne BA\); đôi khi \(BA\) còn không xác định vì không khớp kích thước.
- Nhân ma trận **có tính kết hợp**: \((AB)C=A(BC)\) khi các tích tồn tại.
- \((AB)^{\mathsf T}=B^{\mathsf T}A^{\mathsf T}\), thứ tự bị đảo sau khi chuyển vị.
- **Nhân từng phần tử** là phép toán khác: \((A\odot B)_{ij}=A_{ij}B_{ij}\) khi hai ma trận cùng kích thước.

Trong lập trình NumPy, toán tử `@` biểu diễn nhân ma trận, còn `*` với hai mảng cùng hình dạng thực hiện nhân từng phần tử. Không thể thay `@` bằng `*` và mong có kết quả đại số tuyến tính tương đương.

### 3.3. Các ma trận thường gặp

| Khái niệm | Định nghĩa ngắn | Vai trò |
| --- | --- | --- |
| Ma trận không \(0\) | Mọi phần tử bằng 0. | Khởi tạo hoặc biểu diễn ánh xạ đưa mọi vector về 0. |
| Ma trận đơn vị \(I_d\) | Đường chéo chính bằng 1, chỗ khác bằng 0. | \(I_d\mathbf{x}=\mathbf{x}\), không đổi vector. |
| Ma trận đường chéo | Các phần tử ngoài đường chéo chính bằng 0. | Co giãn riêng từng tọa độ. |
| Ma trận đối xứng | \(A=A^{\mathsf T}\), chỉ dùng cho ma trận vuông. | Xuất hiện trong ma trận hiệp phương sai, \(X^{\mathsf T}X\). |
| Ma trận khả nghịch | Ma trận vuông \(A\) có \(A^{-1}\) sao cho \(A^{-1}A=AA^{-1}=I\). | Có thể khôi phục đầu vào của phép biến đổi tuyến tính. |

**Hạng** (*rank*) của ma trận là số cột/hàng độc lập tuyến tính tối đa (hạng cột bằng hạng hàng). Với ma trận vuông \(d\times d\), hạng bằng \(d\) khi và chỉ khi ma trận khả nghịch. Nếu \(A\mathbf{x}=\mathbf{0}\) với một \(\mathbf{x}\ne\mathbf{0}\), ma trận vuông đó không khả nghịch: ít nhất một hướng thông tin đã bị mất. Không phải ma trận nào cũng có nghịch đảo; trong tính toán số thường nên **giải hệ** hoặc dùng phương pháp ổn định phù hợp thay vì tạo nghịch đảo tường minh khi không cần.

## 4. Phép biến đổi tuyến tính: ma trận tác động lên vector

### 4.1. Điều kiện để một phép biến đổi là tuyến tính

Xét hàm \(T:\mathbb R^d\to\mathbb R^m\). Hàm được gọi là **tuyến tính** nếu với mọi \(\mathbf u,\mathbf v\in\mathbb R^d\) và mọi số \(\alpha,\beta\):

\[
T(\alpha\mathbf u+\beta\mathbf v)
=\alpha T(\mathbf u)+\beta T(\mathbf v).
\]

Trong các không gian vector hữu hạn chiều đã chọn hệ tọa độ chuẩn, mỗi ánh xạ tuyến tính đều có thể viết dưới dạng:

\[
\boxed{T(\mathbf{x})=A\mathbf{x}},
\qquad
A\in\mathbb R^{m\times d}.
\]

Kết quả \(A\mathbf x\in\mathbb R^m\). Vì tính tuyến tính, \(T(\mathbf0)=\mathbf0\). Đây là một phép thử nhanh để bác bỏ tính tuyến tính: nếu phép biến đổi đưa gốc tọa độ đến điểm khác gốc thì nó không tuyến tính.

### 4.2. Các biến đổi hình học điển hình trong hai chiều

Cho vector cột \(\mathbf{x}=(x,y)^{\mathsf T}\):

| Mục đích | Ma trận \(A\) | Kết quả \(A\mathbf{x}\) |
| --- | --- | --- |
| Giữ nguyên | \(\begin{bmatrix}1&0\\0&1\end{bmatrix}\) | \((x,y)^{\mathsf T}\). |
| Co giãn trục \(x\) gấp 2 | \(\begin{bmatrix}2&0\\0&1\end{bmatrix}\) | \((2x,y)^{\mathsf T}\). |
| Quay ngược chiều kim đồng hồ \(90^\circ\) | \(\begin{bmatrix}0&-1\\1&0\end{bmatrix}\) | \((-y,x)^{\mathsf T}\). |
| Chiếu lên trục \(x\) | \(\begin{bmatrix}1&0\\0&0\end{bmatrix}\) | \((x,0)^{\mathsf T}\). |
| Biến đổi xiên theo trục \(x\) | \(\begin{bmatrix}1&k\\0&1\end{bmatrix}\) | \((x+ky,y)^{\mathsf T}\). |

Với phép quay một góc tổng quát \(\theta\) trong mặt phẳng:

\[
R(\theta)=
\begin{bmatrix}
\cos\theta&-\sin\theta\\
\sin\theta&\cos\theta
\end{bmatrix}.
\]

Chẳng hạn \(R(90^\circ)(2,1)^{\mathsf T}=(-1,2)^{\mathsf T}\). Với ma trận chiếu lên trục \(x\), vector \((3,2)^{\mathsf T}\) trở thành \((3,0)^{\mathsf T}\); thông tin thành phần \(y\) đã mất và phép chiếu không khả nghịch.

### 4.3. Ghép các biến đổi và thứ tự thực hiện

Giả sử \(S=\begin{bmatrix}2&0\\0&1\end{bmatrix}\) là phép co giãn và \(R=\begin{bmatrix}0&-1\\1&0\end{bmatrix}\) là phép quay \(90^\circ\). Với \(\mathbf{x}=(2,1)^{\mathsf T}\):

\[
RS\mathbf{x}=R\begin{bmatrix}4\\1\end{bmatrix}
=\begin{bmatrix}-1\\4\end{bmatrix},
\qquad
SR\mathbf{x}=S\begin{bmatrix}-1\\2\end{bmatrix}
=\begin{bmatrix}-2\\2\end{bmatrix}.
\]

Hai kết quả khác nhau: **ma trận ở bên phải tác động trước** lên vector cột, và thứ tự ghép biến đổi có ý nghĩa. Khi dữ liệu có nhiều bước biến đổi, thứ tự thực hiện cần được xác định rõ ràng.

### 4.4. Tuyến tính khác affine ở chỗ nào?

Nhiều mô hình ML dùng:

\[
f(\mathbf{x})=A\mathbf{x}+\mathbf{b},
\]

với \(\mathbf b\) là vector **bias** (hay hệ số chặn). Đây là **phép biến đổi affine**; nếu \(\mathbf b\ne\mathbf0\) thì không phải phép biến đổi tuyến tính theo định nghĩa toán học ở trên, vì \(f(\mathbf0)=\mathbf b\).

Trong thuật ngữ ML, "mô hình tuyến tính" vẫn thường được dùng cho mô hình có dạng \(\mathbf{w}^{\mathsf T}\mathbf{x}+b\), do phần phụ thuộc vào các đặc trưng có dạng tuyến tính. Cần phân biệt cách gọi thực hành này với định nghĩa ánh xạ tuyến tính trong đại số.

Một cách nhìn hữu ích: nếu thêm một tọa độ cố định bằng 1, ta có

\[
\widetilde{\mathbf x}=\begin{bmatrix}\mathbf x\\1\end{bmatrix},
\qquad
f(\mathbf x)=\begin{bmatrix}A&\mathbf b\end{bmatrix}
\widetilde{\mathbf x}.
\]

Như vậy phép affine trong không gian cũ có thể được biểu diễn bằng phép nhân ma trận trong **không gian tọa độ mở rộng**.

## 5. Từ công thức đến dữ liệu và mô hình học máy

### 5.1. Ma trận dữ liệu: mỗi hàng là một quan sát

Giả sử có \(n\) quan sát, mỗi quan sát gồm \(d\) đặc trưng. Quy ước phổ biến trong scikit-learn và NumPy:

\[
X=
\begin{bmatrix}
\mathbf{x}_1^{\mathsf T}\\
\mathbf{x}_2^{\mathsf T}\\
\vdots\\
\mathbf{x}_n^{\mathsf T}
\end{bmatrix}
\in\mathbb R^{n\times d}.
\]

Nghĩa là **hàng là mẫu, cột là đặc trưng**. Một vector tham số \(\mathbf w\in\mathbb R^d\) cùng bias \(b\in\mathbb R\) cho dự đoán hồi quy:

\[
\widehat{\mathbf y}=X\mathbf w+b\mathbf1_n,
\]

trong đó \(X\mathbf w\in\mathbb R^n\), \(\mathbf1_n\) là vector gồm \(n\) số 1. Với quan sát thứ \(i\), công thức là \(\widehat y_i=\mathbf{x}_i^{\mathsf T}\mathbf w+b\).

**Ví dụ tính tay:** Cho ba khách hàng và hai đặc trưng số đã quy ước:

\[
X=\begin{bmatrix}
2&1\\
0&3\\
1&-1
\end{bmatrix},
\quad
\mathbf w=\begin{bmatrix}0{,}5\\2\end{bmatrix},
\quad b=1.
\]

Từng bước:

\[
X\mathbf w=
\begin{bmatrix}
2\cdot0{,}5+1\cdot2\\
0\cdot0{,}5+3\cdot2\\
1\cdot0{,}5-1\cdot2
\end{bmatrix}
=\begin{bmatrix}3\\6\\-1{,}5\end{bmatrix},
\]

\[
\boxed{\widehat{\mathbf y}=
\begin{bmatrix}4\\7\\-0{,}5\end{bmatrix}}.
\]

**Kiểm tra kích thước:** \(X\) là \(3\times2\), \(\mathbf w\) là \(2\times1\), kết quả là \(3\times1\), ứng với một dự đoán trên mỗi quan sát. Tên hoặc đơn vị của hai đặc trưng phải giống nhau khi huấn luyện và dự đoán.

### 5.2. Tích vô hướng trong phân loại tuyến tính

Hồi quy logistic tính một điểm số \(z=\mathbf w^{\mathsf T}\mathbf x+b\), rồi dùng hàm sigmoid:

\[
\sigma(z)=\frac{1}{1+e^{-z}},
\qquad
P(y=1\mid\mathbf x)=\sigma(z)
\]

(khi mô hình và cách diễn giải xác suất phù hợp). Mặt phân cách ở ngưỡng xác suất \(0{,}5\) tương ứng với \(\mathbf w^{\mathsf T}\mathbf x+b=0\). Vì thế, dù hàm sigmoid là phi tuyến, **ranh giới quyết định** trong không gian đặc trưng gốc vẫn là một siêu phẳng với ngưỡng này.

Trong k-NN, khoảng cách Euclid \(\|\mathbf{x}-\mathbf{x}_i\|_2\) giúp xác định các quan sát gần nhau; trong các bài toán tìm kiếm tương đồng, tích vô hướng hoặc cosine có thể giúp xếp hạng đối tượng, nếu cách biểu diễn đặc trưng phù hợp.

### 5.3. Vì sao chuyển vị xuất hiện khi huấn luyện?

Xét hồi quy tuyến tính với hàm mất mát bình phương trung bình, quy ước \(n\ge1\):

\[
J(\mathbf w,b)
=\frac1n\|X\mathbf w+b\mathbf1_n-\mathbf y\|_2^2.
\]

Đặt \(\mathbf e=X\mathbf w+b\mathbf1_n-\mathbf y\in\mathbb R^n\). Khi lấy đạo hàm, gradient theo trọng số là:

\[
\nabla_{\mathbf w}J=\frac{2}{n}X^{\mathsf T}\mathbf e,
\qquad
\frac{\partial J}{\partial b}=\frac{2}{n}\mathbf1_n^{\mathsf T}\mathbf e.
\]

Điểm đáng chú ý là kích thước: \(X^{\mathsf T}\) có dạng \(d\times n\), nên \(X^{\mathsf T}\mathbf e\) có đúng \(d\) phần tử, mỗi phần tử ứng với một trọng số cần cập nhật. Đây là một lý do thiết thực để kiểm tra kích thước vector và ma trận trước khi viết hoặc gỡ lỗi thuật toán huấn luyện.

Không phải tất cả mô hình cổ điển đều chỉ gồm phép biến đổi tuyến tính; cây quyết định, kernel và các bước xử lý phi tuyến có cấu trúc khác. Tuy nhiên, biểu diễn vector/ma trận vẫn là ngôn ngữ chung khi chuẩn bị dữ liệu và đánh giá đầu ra.

## 6. Thực hành NumPy: kiểm tra kết quả và kích thước

Ví dụ dưới đây có thể chạy độc lập với Python và NumPy đã được cài đặt. Các kết quả in ra được xác định bởi những số đã khai báo, không yêu cầu tải dữ liệu.

```python
import numpy as np

# Vector trong NumPy: dạng một chiều (2,), không tự có chiều hàng/cột.
u = np.array([2.0, 1.0])
v = np.array([1.0, 3.0])

print("dot:", u @ v)                 # 5.0
print("norm_u:", np.linalg.norm(u)) # sqrt(5)
cosine = (u @ v) / (np.linalg.norm(u) * np.linalg.norm(v))
print("cosine:", cosine)            # xấp xỉ 0.7071

# Ba mẫu, hai đặc trưng; mỗi hàng là một mẫu.
X = np.array([[2.0, 1.0],
              [0.0, 3.0],
              [1.0, -1.0]])
w = np.array([0.5, 2.0])
b = 1.0
predictions = X @ w + b
print("X.shape:", X.shape)             # (3, 2)
print("w.shape:", w.shape)             # (2,)
print("predictions:", predictions)     # [4. 7. -0.5]
assert np.allclose(predictions, [4.0, 7.0, -0.5])

# Hai phép biến đổi tuyến tính không đổi thứ tự tùy ý.
S = np.array([[2.0, 0.0],
              [0.0, 1.0]])
R = np.array([[0.0, -1.0],
              [1.0,  0.0]])
x = np.array([2.0, 1.0])
print("R @ S @ x:", R @ S @ x)      # [-1.  4.]
print("S @ R @ x:", S @ R @ x)      # [-2.  2.]

# Chuyển vị hàng/cột là thao tác tường minh khi cần ma trận 2 chiều.
column = x.reshape(2, 1)           # (2, 1)
row = x.reshape(1, 2)              # (1, 2)
print("row @ column:", row @ column) # [[5.]]
print("column @ row:", column @ row) # [[4., 2.], [2., 1.]]
```

**Đọc kỹ hai dòng cuối:** \((1\times2)(2\times1)\) cho một ma trận \(1\times1\) chứa tích vô hướng; ngược lại \((2\times1)(1\times2)\) cho một ma trận \(2\times2\), còn gọi là **tích ngoài** (*outer product*). Các kết quả khác nhau dù cùng sử dụng hai vector ban đầu.

NumPy có thể tự mở rộng chiều (*broadcasting*) khi cộng một số \(b\) vào mảng dự đoán. Điều này thuận tiện trong \(X@w+b\), nhưng cũng có thể che lỗi khi một mảng lẽ ra có hình dạng \((n,)\) lại có \((n,1)\). Cần kiểm tra `shape` ở những điểm quan trọng thay vì giả định thư viện luôn suy đúng ý định.

### Đọc dạng biểu thức trước khi viết mã

| Công thức toán | NumPy | Điều kiện |
| --- | --- | --- |
| \(\mathbf u^{\mathsf T}\mathbf v\) | `u @ v` với mảng 1 chiều | Hai vector cùng số phần tử. |
| \(\|\mathbf u\|_2\) | `np.linalg.norm(u)` | Kết quả không âm; vector không có chuẩn 0. |
| \(AB\) | `A @ B` | Số cột A bằng số hàng B. |
| \(A^{\mathsf T}\) | `A.T` | Với mảng 2 chiều, hoán đổi hàng/cột. |
| \(A\odot B\) | `A * B` | Phép nhân theo phần tử nếu hình dạng phù hợp. |
| \(X\mathbf w+b\mathbf1_n\) | `X @ w + b` | X có \(d\) cột, w có \(d\) phần tử. |

## 7. Những lỗi thường gặp khi đưa đại số tuyến tính vào ML

| Sai lầm | Vì sao sai hoặc gây rủi ro | Cách xử lý |
| --- | --- | --- |
| Nhân hai ma trận dù kích thước trong không khớp | \((m\times n)(p\times q)\) chỉ hợp lệ nếu \(n=p\). | Ghi \(shape\) của từng đối số, theo dõi kích thước từ trái sang phải. |
| Dùng `*` thay `@` | Hai phép toán có ý nghĩa khác nhau. | Dùng `@` cho tích vô hướng/tích ma trận, `*` cho nhân từng phần tử. |
| Cho rằng `A @ B` bằng `B @ A` | Nhân ma trận không giao hoán. | Kiểm tra thứ tự biến đổi và phương hướng vector. |
| Nhầm vector 1 chiều của NumPy với vector cột | Mảng dạng \((d,)\) không có trục hàng/cột riêng. | Dùng `reshape(d, 1)` hoặc `reshape(1, d)` khi cần ma trận hai chiều rõ ràng. |
| Tính cosine với vector không | Mẫu số bằng 0. | Kiểm tra chuẩn khác 0; xác định cách xử lý theo bài toán. |
| So khoảng cách Euclid trên các đặc trưng có thang đo rất khác | Một vài đặc trưng có thể áp đảo khoảng cách. | Kiểm tra đơn vị, ý nghĩa; chuẩn hóa trên **tập huấn luyện** rồi áp dụng cùng phép biến đổi cho validation/test. |
| Coi \(A\mathbf x+\mathbf b\) là ánh xạ tuyến tính thuần túy | Nếu \(\mathbf b\ne\mathbf0\), đầu vào 0 không ánh xạ tới 0. | Gọi chính xác là affine khi dùng định nghĩa toán học. |
| Giả định mọi ma trận vuông đều khả nghịch | Ma trận suy biến có hạng không đầy đủ. | Kiểm tra điều kiện phù hợp; tránh tạo nghịch đảo trực tiếp nếu không cần. |
| Diễn giải tích vô hướng lớn là "giống nhau" | Tích vô hướng phụ thuộc vào độ lớn và ý nghĩa đặc trưng. | Cân nhắc cosine, chuẩn hóa và kiểm định bằng nhãn/tiêu chí nghiệp vụ. |

## 8. Bài tập tự luyện

**Bài 1 — Vector và tích vô hướng.** Cho \(\mathbf a=(1,2,-1)^{\mathsf T}\), \(\mathbf b=(3,0,4)^{\mathsf T}\). Tính \(\mathbf a+\mathbf b\), \(\mathbf a\cdot\mathbf b\) và \(\|\mathbf a\|_2\).

**Bài 2 — Nhân ma trận với vector.** Cho \(A=\begin{bmatrix}1&2\\0&-1\end{bmatrix}\), \(\mathbf x=(3,1)^{\mathsf T}\). Tính \(A\mathbf x\) và ghi kích thước của kết quả.

**Bài 3 — Dự đoán đồng thời.** Cho \(X=\begin{bmatrix}1&2\\3&0\end{bmatrix}\), \(\mathbf w=(2,-1)^{\mathsf T}\), \(b=0{,}5\). Tính \(X\mathbf w+b\mathbf1_2\). Cho biết có bao nhiêu mẫu và bao nhiêu đặc trưng.

**Bài 4 — Tuyến tính hay affine?** Xét \(f(\mathbf x)=A\mathbf x+\mathbf b\), với \(\mathbf b\ne\mathbf0\). Hàm có tuyến tính theo định nghĩa đại số không? Chỉ ra một phép thử ngắn.

**Bài 5 — Liên hệ ML.** Một bài toán tìm khách hàng có hành vi gần nhau dùng khoảng cách Euclid trên hai đặc trưng: chi tiêu tính bằng đồng và số lần mở ứng dụng. Vì sao kết quả có thể thiên lệch về đặc trưng chi tiêu? Bước tiền xử lý nào có thể xem xét, và bước đó cần được học trên dữ liệu nào?

### Đáp án để tự đối chiếu

1. \(\mathbf a+\mathbf b=(4,2,3)^{\mathsf T}\); \(\mathbf a\cdot\mathbf b=1\cdot3+2\cdot0+(-1)\cdot4=-1\); \(\|\mathbf a\|_2=\sqrt{1+4+1}=\sqrt6\).
2. \(A\mathbf x=(1\cdot3+2\cdot1,\;0\cdot3-1\cdot1)^{\mathsf T}=(5,-1)^{\mathsf T}\); kết quả \(2\times1\).
3. \(X\mathbf w=(0,6)^{\mathsf T}\), nên dự đoán là \((0{,}5,6{,}5)^{\mathsf T}\). Có 2 mẫu, mỗi mẫu 2 đặc trưng.
4. Không tuyến tính nếu \(\mathbf b\ne\mathbf0\): \(f(\mathbf0)=\mathbf b\ne\mathbf0\). Đó là phép affine.
5. Độ lớn số đo chi tiêu có thể lớn hơn nhiều so với số lần mở ứng dụng, khiến nó chi phối khoảng cách Euclid ngay cả khi không quan trọng hơn về nghiệp vụ. Có thể xét đổi thang đo hoặc chuẩn hóa đặc trưng sau khi xác định ý nghĩa, **fit bộ biến đổi trên train**, rồi dùng cùng tham số để transform validation/test nhằm tránh rò rỉ dữ liệu.

## Tổng kết

- Vector mô tả một đối tượng bằng các tọa độ có thứ tự; chuẩn và khoảng cách đo độ lớn và độ khác biệt.
- Tích vô hướng đưa hai vector cùng chiều về một số; liên hệ với góc, độ tương đồng và điểm số có trọng số.
- Ma trận tổ chức dữ liệu và biểu diễn phép biến đổi; nhân ma trận đòi hỏi kích thước khớp và thứ tự nhân có ý nghĩa.
- Phép biến đổi \(T(\mathbf x)=A\mathbf x\) là tuyến tính; thêm bias \(\mathbf b\) tạo thành biến đổi affine.
- Trong ML, \(X\mathbf w+b\mathbf1_n\) là nền tảng của dự đoán tuyến tính, còn \(X^{\mathsf T}\) xuất hiện khi tính gradient. Việc kiểm tra hình dạng, thang đo và dữ liệu được phép dùng giúp mô hình đúng về mặt kỹ thuật và có cơ sở khái quát hóa.
