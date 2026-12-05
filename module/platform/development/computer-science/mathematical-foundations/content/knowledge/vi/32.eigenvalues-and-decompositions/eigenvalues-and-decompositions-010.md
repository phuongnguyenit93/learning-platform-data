# Bài toán bình phương tối thiểu và phần dư trực giao

Trong nhiều bài toán tính toán, ta cần tìm một vectơ x sao cho hệ phương trình tuyến tính `Ax=b` được thỏa mãn. Nhưng dữ liệu có thể dư thừa, nhiễu hoặc không nhất quán, khiến không tồn tại nghiệm chính xác. Ví dụ, ta đo thời gian xử lý ở nhiều tải khác nhau rồi muốn tìm đường thẳng mô tả xu hướng; các điểm đo thường không nằm chính xác trên cùng một đường thẳng.

**Phương pháp bình phương tối thiểu** chọn nghiệm làm cho tổng bình phương sai lệch giữa `Ax` và b nhỏ nhất. Hình học của bài toán cho thấy vectơ dự đoán `A x̂` là hình chiếu trực giao của b lên không gian cột của A. Vì thế, phần dư `r=b−A x̂` vuông góc với mọi cột của A và thỏa phương trình chuẩn:

\[
\boxed{A^T A\hat{x}=A^T b.}
\]

Bài học thuộc chương **Trị riêng và phân rã** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Ta sẽ thiết lập bài toán, giải thích hình học phần dư trực giao, suy ra phương trình chuẩn, xét điều kiện nghiệm duy nhất và tìm hiểu cách dùng phân rã QR hoặc SVD để tính ổn định hơn.

Sau bài học, bạn có thể:

- Mô hình hóa hệ tuyến tính không nhất quán bằng bài toán bình phương tối thiểu.
- Định nghĩa vectơ phần dư và hàm mục tiêu.
- Giải thích vì sao phần dư tại nghiệm tối ưu vuông góc với không gian cột của A.
- Suy ra và giải hệ phương trình chuẩn.
- Xác định khi nào nghiệm bình phương tối thiểu là duy nhất.
- Dùng hình chiếu trực giao để diễn giải nghiệm và giá trị dự đoán.
- Tính nghiệm qua ví dụ hồi quy tuyến tính đơn giản.
- Nêu ưu điểm của phân rã QR và SVD so với việc tính trực tiếp nghịch đảo `AᵀA`.

## 1. Từ hệ phương trình đến bài toán xấp xỉ

Cho ma trận `A∈ℝ^{m×n}`, vectơ dữ liệu `b∈ℝ^m` và vectơ tham số `x∈ℝ^n`. Ta muốn giải:

\[
Ax=b.
\]

Nếu `b` thuộc không gian cột của A, hệ có ít nhất một nghiệm chính xác. Nhưng trong nhiều tình huống:

- Số phương trình lớn hơn số ẩn (`m>n`).
- Dữ liệu đo có nhiễu.
- Các phương trình được xây dựng từ nhiều phép đo có nhiễu nên có thể không hoàn toàn tương thích.
- Mô hình tuyến tính chỉ xấp xỉ quá trình thực tế.

Khi đó có thể không tồn tại x sao cho `Ax=b` đúng tuyệt đối. Ta tìm x để `Ax` gần b nhất theo chuẩn Euclid.

Nếu `b∈Col(A)`, hệ có nghiệm chính xác và giá trị nhỏ nhất của `||b−Ax||₂²` bằng 0. Nếu `b∉Col(A)`, phần dư tối ưu khác vectơ không và biểu diễn khoảng cách từ b đến không gian cột của A.

Định nghĩa **vectơ phần dư**:

\[
\boxed{r(x)=b-Ax.}
\]

Phần dư cho biết sai lệch giữa dữ liệu quan sát b và giá trị mô hình Ax. Bài toán bình phương tối thiểu là:

\[
\boxed{\hat{x}=\arg\min_{x\in\mathbb R^n}
\|b-Ax\|_2^2.}
\]

Ở đây:

\[
\|r\|_2^2=r^Tr=\sum_{i=1}^{m}r_i^2.
\]

Ta cũng có thể tối thiểu hóa `||b−Ax||₂`; vì căn bậc hai là hàm tăng trên các số không âm, hai mục tiêu có cùng nghiệm. Dùng bình phương giúp biểu thức khả vi và thuận tiện cho việc suy ra phương trình chuẩn.

### Vì sao bình phương sai lệch?

Bình phương làm mọi sai lệch đóng góp không âm, không triệt tiêu nhau giữa sai số dương và âm, đồng thời phạt mạnh các sai lệch lớn. Đây là tiêu chuẩn phù hợp với nhiều mô hình nhiễu, nhưng không phải lúc nào cũng là lựa chọn tốt nhất: nếu dữ liệu có ngoại lệ lớn, bình phương có thể khiến các điểm đó chi phối kết quả.

## 2. Diễn giải hình học: hình chiếu lên không gian cột

Không gian cột của A là:

\[
\operatorname{Col}(A)=\{Ax:x\in\mathbb R^n\}.
\]

Mọi vectơ dự đoán Ax đều nằm trong `Col(A)`. Bài toán bình phương tối thiểu tìm vectơ trong không gian này gần b nhất:

\[
\boxed{A\hat{x}=\arg\min_{y\in\operatorname{Col}(A)}\|b-y\|_2.}
\]

Vì `Col(A)` là một không gian con hữu hạn chiều, tồn tại duy nhất vectơ trong không gian cột gần b nhất. Vectơ đó là hình chiếu trực giao của b lên `Col(A)`.

Gọi:

\[
\hat{b}=A\hat{x}.
\]

Khi đó:

\[
b=\hat{b}+r,
\]

trong đó:

- `b̂` nằm trong `Col(A)`.
- `r=b−b̂` vuông góc với mọi vectơ trong `Col(A)`.

Do đó:

\[
\boxed{r\perp\operatorname{Col}(A).}
\]

Đây là tính chất cốt lõi của nghiệm bình phương tối thiểu.

### Hình dung trong mặt phẳng

Nếu `Col(A)` là một đường thẳng đi qua gốc và b nằm ngoài đường thẳng, hình chiếu `b̂` là điểm trên đường thẳng có khoảng cách tới b nhỏ nhất. Đoạn nối từ `b̂` đến b chính là phần dư r và tạo góc vuông với đường thẳng.

Tính trực giao không phải giả thiết thêm. Nó được suy ra từ điều kiện tối ưu của bài toán bình phương tối thiểu.

## 3. Suy ra phương trình chuẩn từ điều kiện trực giao

Các cột của A sinh ra không gian cột. Phần dư r vuông góc với mọi cột khi và chỉ khi tích vô hướng của r với từng cột đều bằng 0. Viết gọn:

\[
A^Tr=0.
\]

Thay `r=b−A x̂`:

\[
A^T(b-A\hat{x})=0.
\]

Khai triển:

\[
A^Tb-A^TA\hat{x}=0.
\]

Suy ra **phương trình chuẩn** (normal equations):

\[
\boxed{A^TA\hat{x}=A^Tb.}
\]

Nghiệm của phương trình chuẩn chính là nghiệm bình phương tối thiểu. Ma trận `AᵀA` có kích thước n×n và `Aᵀb` có n thành phần.

### Suy ra bằng đạo hàm

Đặt hàm mục tiêu:

\[
f(x)=\|b-Ax\|_2^2.
\]

Khai triển:

\[
\begin{aligned}
f(x)
&=(b-Ax)^T(b-Ax)\\
&=b^Tb-2x^TA^Tb+x^TA^TAx.
\end{aligned}
\]

Gradient theo x là:

\[
\nabla f(x)=2A^T(Ax-b).
\]

Tại điểm cực tiểu:

\[
\nabla f(\hat{x})=0,
\]

nên:

\[
A^T(A\hat{x}-b)=0,
\]

đúng bằng phương trình chuẩn. Vì `AᵀA` luôn nửa xác định dương, hàm mục tiêu là hàm lồi; mọi điểm thỏa phương trình chuẩn đều là nghiệm toàn cục.

## 4. Điều kiện nghiệm duy nhất

Phương trình chuẩn có ít nhất một nghiệm với mọi A và b. Tuy nhiên, nghiệm x có thể không duy nhất.

Nghiệm bình phương tối thiểu là duy nhất khi và chỉ khi các cột của A độc lập tuyến tính, tức:

\[
\boxed{\operatorname{rank}(A)=n.}
\]

Điều kiện này còn gọi là A có **hạng cột đầy đủ**.

Khi A có hạng cột đầy đủ, `AᵀA` khả nghịch và nghiệm có công thức:

\[
\boxed{\hat{x}=(A^TA)^{-1}A^Tb.}
\]

### Vì sao hạng cột đầy đủ bảo đảm nghiệm duy nhất?

Với mọi `z∈ℝⁿ` khác 0:

\[
z^TA^TAz=(Az)^T(Az)=\|Az\|_2^2.
\]

Nếu các cột A độc lập tuyến tính thì `Az=0` chỉ có nghiệm `z=0`. Vì vậy với `z≠0`:

\[
z^TA^TAz>0.
\]

Do đó `AᵀA` xác định dương và khả nghịch. Phương trình chuẩn có nghiệm duy nhất.

### Nếu các cột phụ thuộc tuyến tính

Nếu `rank(A)<n`, tồn tại `z≠0` sao cho `Az=0`. Nếu `x̂` là một nghiệm bình phương tối thiểu, thì với mọi số thực t:

\[
A(\hat{x}+tz)=A\hat{x}+tAz=A\hat{x}.
\]

Mọi vectơ `x̂+tz` tạo ra cùng một dự đoán và cùng giá trị hàm mục tiêu. Vì thế hệ số có thể không duy nhất.

Tổng quát, nếu `x₀` là một nghiệm bình phương tối thiểu, tập tất cả nghiệm là:

\[
\boxed{x=x_0+z,\qquad z\in\ker A.}
\]

Dù hệ số không duy nhất, vectơ dự đoán tối ưu `A x̂` vẫn duy nhất: đó là hình chiếu của b lên không gian cột của A.

## 5. Ví dụ đầy đủ: khớp một đường thẳng với dữ liệu

Giả sử ta đo một đại lượng y tại ba thời điểm `t=0,1,2` và thu được:

| Thời điểm t | Giá trị quan sát y |
|---:|---:|
| 0 | 1 |
| 1 | 2 |
| 2 | 2 |

Ta muốn tìm đường thẳng:

\[
y\approx a+mt,
\]

trong đó a là hệ số chặn và m là hệ số góc. Viết thành hệ:

\[
\begin{bmatrix}
1&0\\
1&1\\
1&2
\end{bmatrix}
\begin{bmatrix}a\\m\end{bmatrix}
\approx
\begin{bmatrix}1\\2\\2\end{bmatrix}.
\]

Đặt:

\[
A=\begin{bmatrix}1&0\\1&1\\1&2\end{bmatrix},
\quad
x=\begin{bmatrix}a\\m\end{bmatrix},
\quad
b=\begin{bmatrix}1\\2\\2\end{bmatrix}.
\]

### Tính phương trình chuẩn

Ta có:

\[
A^TA=
\begin{bmatrix}
3&3\\
3&5
\end{bmatrix},
\qquad
A^Tb=\begin{bmatrix}5\\6\end{bmatrix}.
\]

Phương trình chuẩn:

\[
\begin{cases}
3a+3m=5,\\
3a+5m=6.
\end{cases}
\]

Lấy phương trình thứ hai trừ phương trình thứ nhất:

\[
2m=1\Rightarrow m=\frac12.
\]

Thay vào phương trình đầu:

\[
3a+\frac32=5
\Rightarrow a=\frac76.
\]

Vậy đường thẳng bình phương tối thiểu là:

\[
\boxed{\hat{y}=\frac76+\frac12t.}
\]

### Tính giá trị dự đoán và phần dư

Các giá trị dự đoán:

\[
A\hat{x}=\begin{bmatrix}
7/6\\10/6\\13/6
\end{bmatrix}.
\]

Phần dư `r=b−A x̂`:

\[
r=\begin{bmatrix}
1-7/6\\2-10/6\\2-13/6
\end{bmatrix}
=\boxed{\begin{bmatrix}-1/6\\1/3\\-1/6\end{bmatrix}}.
\]

Tổng bình phương phần dư:

\[
\begin{aligned}
\|r\|_2^2
&=\left(-\frac16\right)^2
+\left(\frac13\right)^2
+\left(-\frac16\right)^2\\
&=\frac1{36}+\frac4{36}+\frac1{36}\\
&=\boxed{\frac16}.
\end{aligned}
\]

### Kiểm tra tính trực giao

Hai cột của A là:

\[
a_1=\begin{bmatrix}1\\1\\1\end{bmatrix},
\qquad
a_2=\begin{bmatrix}0\\1\\2\end{bmatrix}.
\]

Ta tính:

\[
a_1^Tr=-\frac16+\frac13-\frac16=0,
\]

\[
a_2^Tr=0\cdot\left(-\frac16\right)
+1\cdot\frac13+2\cdot\left(-\frac16\right)=0.
\]

Vì `Aᵀr=0`, phần dư vuông góc với cả hai cột của A và do đó vuông góc với toàn bộ không gian cột. Đây là kiểm tra độc lập cho kết quả đã tìm.

## 6. Ma trận chiếu trực giao

Giả sử A có hạng cột đầy đủ. Khi đó:

\[
\hat{x}=(A^TA)^{-1}A^Tb.
\]

Vectơ dự đoán là:

\[
\hat{b}=A\hat{x}
=A(A^TA)^{-1}A^Tb.
\]

Đặt ma trận chiếu:

\[
\boxed{P_A=A(A^TA)^{-1}A^T.}
\]

Khi đó:

\[
\boxed{\hat{b}=P_Ab,\qquad r=(I-P_A)b.}
\]

Ma trận `P_A` có các tính chất:

**Đối xứng:**

\[
P_A^T=P_A.
\]

**Lũy đẳng:**

\[
\begin{aligned}
P_A^2
&=A(A^TA)^{-1}A^TA(A^TA)^{-1}A^T\\
&=P_A.
\end{aligned}
\]

Ma trận đối xứng và lũy đẳng này chiếu trực giao lên `Col(A)`. Ma trận `I−P_A` chiếu trực giao lên phần bù trực giao của không gian cột.

Nếu A không có hạng cột đầy đủ, có thể định nghĩa phép chiếu bằng giả nghịch đảo Moore–Penrose:

\[
P_A=AA^+,
\]

trong đó `A⁺` là giả nghịch đảo của A. Công thức `A(AᵀA)⁻¹Aᵀ` khi đó không dùng được vì `AᵀA` suy biến.

## 7. Phân rã QR: giải bình phương tối thiểu ổn định hơn

Phương trình chuẩn thuận tiện về mặt lý thuyết, nhưng tính trực tiếp nghịch đảo hoặc giải hệ với `AᵀA` có thể làm sai số số học lớn hơn. Một cách tính phổ biến là phân rã QR.

Giả sử A có hạng cột đầy đủ và `m≥n`. Phân rã QR mảnh viết:

\[
\boxed{A=QR,}
\]

trong đó:

- Q có kích thước m×n và các cột trực chuẩn: `QᵀQ=I`.
- R là ma trận tam giác trên n×n khả nghịch.

Thay vào bài toán:

\[
\min_x\|b-QRx\|_2^2.
\]

Phân tích b thành thành phần trong không gian cột Q và thành phần vuông góc:

\[
b=QQ^Tb+(I-QQ^T)b.
\]

Hai thành phần trực giao, nên:

\[
\|b-QRx\|_2^2
=\|Q^Tb-Rx\|_2^2
+\|(I-QQ^T)b\|_2^2.
\]

Số hạng thứ hai không phụ thuộc x. Giá trị nhỏ nhất đạt được khi:

\[
Rx=Q^Tb.
\]

Vì vậy ta giải hệ tam giác trên:

\[
\boxed{\hat{x}=R^{-1}Q^Tb,}
\]

trong thực hành nên dùng phép thế tam giác thay vì tính R nghịch đảo tường minh.

Phần dư là:

\[
\boxed{r=(I-QQ^T)b,}
\]

và trực giao với các cột của Q cũng như các cột của A.

## 8. Phân rã SVD và giả nghịch đảo

Phân rã giá trị kỳ dị (singular value decomposition, SVD) biểu diễn ma trận A dưới dạng:

\[
\boxed{A=U\Sigma V^T.}
\]

Với ma trận thực:

- U và V là các ma trận trực giao vuông (hoặc các phiên bản mảnh tương ứng).
- Σ chứa các giá trị kỳ dị không âm trên đường chéo.
- Số giá trị kỳ dị khác 0 bằng rank(A).

SVD cho thấy A co giãn các hướng trực giao theo các giá trị kỳ dị, rồi quay/đổi hệ tọa độ. Những hướng có giá trị kỳ dị bằng 0 thuộc kernel của A.

**Giả nghịch đảo Moore–Penrose** được tạo bằng cách đảo các giá trị kỳ dị khác 0 và giữ 0 ở những vị trí bằng 0:

\[
\boxed{A^+=V\Sigma^+U^T.}
\]

Một nghiệm bình phương tối thiểu có chuẩn Euclid nhỏ nhất là:

\[
\boxed{\hat{x}_{min}=A^+b.}
\]

Nếu A có hạng cột đầy đủ, nghiệm này chính là nghiệm bình phương tối thiểu duy nhất. Nếu A thiếu hạng cột, có nhiều nghiệm; `A⁺b` chọn nghiệm có chuẩn nhỏ nhất trong số đó.

SVD đặc biệt hữu ích khi A gần suy biến hoặc có các cột gần phụ thuộc tuyến tính. Các giá trị kỳ dị nhỏ cho biết những hướng mà dữ liệu xác định yếu; việc cắt bỏ giá trị kỳ dị nhỏ có thể tạo mô hình xấp xỉ ổn định hơn, nhưng đồng thời làm thay đổi mô hình và cần được lựa chọn có căn cứ.

## 9. Bình phương tối thiểu có trọng số

Không phải mọi quan sát đều có độ tin cậy như nhau. Nếu sai số của một quan sát có phương sai nhỏ hơn, ta có thể muốn nó ảnh hưởng nhiều hơn đến nghiệm.

Cho W là ma trận đối xứng xác định dương biểu diễn trọng số. Bài toán bình phương tối thiểu có trọng số là:

\[
\boxed{\hat{x}=\arg\min_x(b-Ax)^TW(b-Ax).}
\]

Điều kiện tối ưu:

\[
\boxed{A^TW A\hat{x}=A^TWb.}
\]

Với phần dư `r=b−A x̂`:

\[
\boxed{A^TWr=0.}
\]

Nghĩa là phần dư trực giao với không gian cột theo tích vô hướng có trọng số:

\[
\langle u,v\rangle_W=u^TWv.
\]

Nếu `W=I`, ta trở về bình phương tối thiểu thông thường. Khi W xác định dương và A có hạng cột đầy đủ, nghiệm là duy nhất.

## 10. Phần dư nói gì về mô hình?

Phần dư cho biết sai lệch giữa dữ liệu quan sát và mô hình. Trong bình phương tối thiểu thông thường, phần dư tại nghiệm tối ưu thỏa:

\[
A^Tr=0.
\]

Nếu A chứa một cột toàn số 1 (hệ số chặn trong hồi quy), thì tổng phần dư bằng 0:

\[
\sum_{i=1}^{m}r_i=0.
\]

Nếu một cột của A chứa các giá trị của biến giải thích t, thì:

\[
\sum_{i=1}^{m}t_ir_i=0.
\]

Đây là các tính chất đại số của nghiệm tối ưu, không phải bằng chứng rằng mô hình đã mô tả dữ liệu hoàn hảo.

### Kiểm tra phần dư trong thực nghiệm

Sau khi khớp mô hình, có thể vẽ phần dư theo giá trị dự đoán, theo thời gian hoặc theo biến giải thích để tìm dấu hiệu mô hình chưa phù hợp:

- Mẫu cong có thể cho thấy quan hệ thực tế không tuyến tính.
- Độ phân tán tăng theo giá trị dự đoán có thể cho thấy phương sai sai số không đồng nhất.
- Các cụm hoặc chuỗi có cấu trúc có thể cho thấy quan sát phụ thuộc.
- Một vài phần dư rất lớn có thể chỉ ra ngoại lệ, lỗi dữ liệu hoặc trường hợp mô hình chưa giải thích được.

Tính trực giao với các cột của A không bảo đảm phần dư độc lập, phân phối chuẩn hoặc có phương sai không đổi. Những tính chất đó cần giả định và kiểm tra riêng nếu dùng cho suy luận thống kê.

## 11. Ứng dụng trong khoa học máy tính

### Hồi quy và dự đoán

Trong hồi quy tuyến tính, A chứa các đặc trưng của từng mẫu, x là hệ số cần ước lượng và b là nhãn hoặc giá trị quan sát. Bình phương tối thiểu tìm hệ số làm tổng bình phương sai lệch dự đoán nhỏ nhất.

### Hiệu chỉnh tham số hệ thống

Một hệ thống có đầu ra gần tuyến tính theo một số tham số. Ta thu thập nhiều phép đo và dùng bình phương tối thiểu để tìm tham số phù hợp nhất với dữ liệu.

### Khử nhiễu và xấp xỉ tín hiệu

Một tín hiệu quan sát có thể là tổng của thành phần nằm trong không gian mô hình và nhiễu vuông góc với không gian đó. Phép chiếu trực giao tách thành phần mô hình khỏi phần dư.

### Giải hệ dư thừa

Trong các bài toán định vị, đồ họa, tối ưu và ước lượng trạng thái, nhiều phép đo có thể tạo ra nhiều phương trình cho cùng một số ẩn. Bình phương tối thiểu kết hợp các phép đo để tạo một nghiệm xấp xỉ.

## 12. Những lỗi thường gặp

- **Nhầm phần dư với sai số tham số:** phần dư `b−Ax̂` là sai lệch trong không gian dữ liệu; sai số của x là một khái niệm khác và thường không biết trực tiếp.
- **Đổi dấu phần dư giữa các công thức:** bài này dùng `r=b−Ax̂`; nếu dùng `Ax̂−b`, phương trình trực giao vẫn bằng 0 nhưng các biểu thức phần dư đổi dấu.
- **Cho rằng hệ `Ax=b` luôn có nghiệm:** bài toán bình phương tối thiểu được dùng chính khi dữ liệu có thể không nhất quán.
- **Nói phần dư bằng 0 ở nghiệm tối ưu:** điều này chỉ xảy ra khi b thuộc không gian cột của A.
- **Cho rằng phương trình chuẩn luôn có nghiệm duy nhất:** nghiệm duy nhất cần A có hạng cột đầy đủ.
- **Tính nghịch đảo `AᵀA` trong mọi trường hợp:** nếu A thiếu hạng, `AᵀA` suy biến; nếu A kém điều kiện, tính toán có thể không ổn định.
- **Nhầm trực giao với độc lập thống kê:** `Aᵀr=0` là quan hệ hình học/đại số, không tự động chứng minh phần dư độc lập.
- **Nhầm không gian cột với không gian hàng:** dự đoán `Ax` nằm trong không gian cột của A ở `ℝᵐ`.
- **Dùng công thức chiếu khi A không có hạng cột đầy đủ:** `A(AᵀA)⁻¹Aᵀ` yêu cầu `AᵀA` khả nghịch; trường hợp tổng quát dùng QR/SVD hoặc giả nghịch đảo.
- **Coi nghiệm hệ số là duy nhất khi có cột phụ thuộc:** nhiều vectơ x có thể tạo cùng Ax; dự đoán tối ưu vẫn duy nhất.
- **Bỏ qua đơn vị và thang đo:** bình phương sai lệch làm đơn vị bị bình phương và biến đổi thang đo có thể ảnh hưởng cách đặt trọng số.
- **Diễn giải tổng bình phương nhỏ là mô hình chắc chắn tốt:** cần so sánh với thang đo dữ liệu, cấu trúc phần dư và mục tiêu ứng dụng.

## 13. Quy trình giải bài toán bình phương tối thiểu

Khi xây dựng hoặc giải một bài toán, hãy làm theo các bước:

1. **Xác định dữ liệu:** lập A và b; mỗi hàng thường tương ứng một quan sát, mỗi cột một đặc trưng hoặc tham số.
2. **Viết mục tiêu:** `min ||b−Ax||₂²` hoặc mục tiêu có trọng số nếu quan sát có độ tin cậy khác nhau.
3. **Kiểm tra kích thước và hạng:** xác định A có bao nhiêu hàng, cột và có hạng cột đầy đủ không.
4. **Suy ra điều kiện tối ưu:** `Aᵀ(b−A x̂)=0`.
5. **Chọn phương pháp tính:** dùng QR cho bài toán hạng cột đầy đủ; dùng SVD khi cần xử lý thiếu hạng hoặc gần suy biến.
6. **Tính nghiệm:** giải hệ tam giác hoặc dùng giả nghịch đảo; tránh tính nghịch đảo tường minh nếu không cần.
7. **Tính dự đoán và phần dư:** `b̂=A x̂`, `r=b−b̂`.
8. **Kiểm tra trực giao:** xác nhận `Aᵀr≈0` trong sai số số học.
9. **Đánh giá mô hình:** xem tổng bình phương phần dư, phân bố phần dư và mục tiêu thực tế.
10. **Báo cáo giới hạn:** nêu giả thiết tuyến tính, trọng số, hạng ma trận và độ nhạy số học.

| Câu hỏi | Kiểm tra hoặc công cụ |
|---|---|
| Hệ có nghiệm chính xác không? | Kiểm tra `b∈Col(A)` |
| Nghiệm bình phương tối thiểu là gì? | `min ||b−Ax||₂²` |
| Điều kiện trực giao là gì? | `Aᵀr=0` |
| Phương trình chuẩn là gì? | `AᵀA x̂=Aᵀb` |
| Nghiệm có duy nhất không? | `rank(A)=n` |
| Tính ổn định hơn thế nào? | Phân rã QR hoặc SVD |
| Nếu ma trận thiếu hạng? | Dùng SVD/giả nghịch đảo; chọn nghiệm chuẩn nhỏ nhất |
| Dữ liệu có trọng số? | `AᵀWA x̂=AᵀWb` |

## 14. Bài tập tự kiểm tra

**Bài 1 – Thiết lập bài toán.** Cho ba quan sát `b=(2,3,5)ᵀ` và mô hình `Ax` với `A=[[1,0],[1,1],[1,2]]`. Viết hàm mục tiêu bình phương tối thiểu và giải thích ý nghĩa hai tham số.

**Bài 2 – Phương trình chuẩn.** Với A và b ở Bài 1, tính `AᵀA`, `Aᵀb`, giải phương trình chuẩn và tìm phần dư.

**Bài 3 – Trực giao.** Với nghiệm ở Bài 2, kiểm tra `Aᵀr=0`. Diễn giải điều kiện này theo các cột của A.

**Bài 4 – Nghiệm duy nhất.** Cho `A=[[1,2],[2,4],[3,6]]`. Xác định rank(A), kiểm tra `AᵀA` có khả nghịch không và giải thích vì sao hệ số bình phương tối thiểu không duy nhất.

**Bài 5 – Hình chiếu.** Giả sử A có hạng cột đầy đủ. Chứng minh `P_A=A(AᵀA)⁻¹Aᵀ` đối xứng và lũy đẳng.

**Bài 6 – QR.** Cho A có phân rã mảnh `A=QR`, với `QᵀQ=I`. Suy ra hệ tam giác cần giải để tìm nghiệm bình phương tối thiểu.

**Bài 7 – SVD.** Giải thích vai trò của các giá trị kỳ dị bằng 0 đối với kernel và các giá trị kỳ dị rất nhỏ đối với độ ổn định của nghiệm.

**Bài 8 – Có trọng số.** Cho W đối xứng xác định dương. Từ hàm mục tiêu `(b−Ax)ᵀW(b−Ax)`, suy ra phương trình chuẩn có trọng số và điều kiện trực giao tương ứng.

**Bài 9 – Kiểm tra diễn giải.** Một mô hình hồi quy có cột hệ số chặn và đã được khớp bằng bình phương tối thiểu. Tổng phần dư bằng 0. Điều này có chứng minh rằng mô hình không có sai lệch hoặc mọi phần dư độc lập không? Giải thích.

**Bài tập tổng hợp:** Một cảm biến đo một đại lượng theo ba mức đầu vào `t=0,1,2` và ghi nhận `b=(1,2,2)ᵀ`. Ta mô hình hóa bằng `y=a+mt`. Hãy (a) lập A, b và x; (b) giải phương trình chuẩn; (c) tính giá trị dự đoán và phần dư; (d) kiểm tra phần dư vuông góc với từng cột của A; (e) tính tổng bình phương phần dư; (f) giải thích bằng hình học vì sao nghiệm là phép chiếu của b lên không gian cột; (g) nêu một cách dùng QR hoặc SVD để giải bài toán khi dữ liệu có nhiều quan sát hơn.

Bình phương tối thiểu tìm vectơ trong không gian cột của A gần b nhất theo chuẩn Euclid. Tại nghiệm, phần dư vuông góc với mọi cột của A và thỏa `Aᵀr=0`, dẫn đến phương trình chuẩn. Hạng cột đầy đủ bảo đảm nghiệm hệ số duy nhất; QR và SVD cung cấp cách tính ổn định hơn trong thực tế. Luôn phân biệt nghiệm xấp xỉ, phần dư và các giả định của mô hình khi diễn giải kết quả.
