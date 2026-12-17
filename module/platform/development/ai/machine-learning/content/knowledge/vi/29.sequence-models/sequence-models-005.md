# Viterbi algorithm để tìm chuỗi trạng thái có khả năng cao

## 1. Bài toán giải mã trạng thái ẩn

Nhiều hệ thống tạo ra dữ liệu quan sát được theo thời gian, nhưng trạng thái thực sự tạo ra dữ liệu lại không thể đo trực tiếp. Ví dụ:

- Ta quan sát nhiệt độ, độ rung và âm thanh của máy, nhưng chế độ vận hành hoặc tình trạng sức khỏe bên trong máy chỉ được suy ra.
- Ta quan sát các từ trong câu, nhưng muốn suy ra chuỗi nhãn từ loại hoặc nhãn thực thể.
- Ta quan sát chuỗi ký hiệu từ một thiết bị, nhưng muốn suy ra chế độ hoạt động đã tạo ra các ký hiệu đó.
- Ta quan sát tín hiệu cảm biến, nhưng muốn tìm chuỗi trạng thái ẩn như bình thường, cảnh báo và lỗi.

**Hidden Markov Model (HMM)** mô tả mối quan hệ giữa chuỗi trạng thái ẩn và chuỗi quan sát. Sau khi có mô hình, một câu hỏi quan trọng là: với chuỗi quan sát đã nhận được, chuỗi trạng thái ẩn nào có khả năng nhất?

**Viterbi algorithm** giải bài toán này bằng quy hoạch động. Thuật toán tìm chuỗi trạng thái có xác suất chung lớn nhất khi xét đồng thời xác suất trạng thái ban đầu, xác suất chuyển giữa các trạng thái và xác suất phát sinh quan sát.

Thay vì liệt kê tất cả chuỗi trạng thái có thể, Viterbi lưu kết quả tốt nhất kết thúc tại từng trạng thái ở mỗi thời điểm, sau đó lần theo các con trỏ truy vết để khôi phục chuỗi tối ưu.

Trong mô-đun **AI_MACHINE_LEARNING**, Viterbi là một ví dụ về cách chuyển dữ liệu tuần tự thành bài toán suy luận có cấu trúc. Người học cần hiểu mô hình xác suất, chuẩn bị chuỗi quan sát, xác định trạng thái, tính toán ổn định và đánh giá kết quả theo đúng thứ tự thời gian.

Sau bài học, bạn có thể:

- Mô tả HMM bằng phân phối ban đầu, ma trận chuyển và mô hình phát xạ.
- Phát biểu bài toán tìm chuỗi trạng thái có xác suất chung lớn nhất.
- Giải thích ba giai đoạn khởi tạo, truy hồi và kết thúc của Viterbi.
- Sử dụng backpointer để khôi phục chuỗi trạng thái tối ưu.
- Chuyển phép nhân xác suất thành phép cộng log để tránh underflow.
- Phân biệt Viterbi decoding với chọn trạng thái có posterior lớn nhất riêng ở từng thời điểm.
- Phân biệt giải mã trạng thái với học tham số HMM.
- Phân tích độ phức tạp và các trường hợp xác suất bằng 0.
- Triển khai Viterbi cho HMM rời rạc bằng NumPy.

## 2. HMM: trạng thái ẩn và quan sát

### 2.1. Hai chuỗi khác nhau

Gọi:

\[
Z_1,Z_2,\ldots,Z_T
\]

là chuỗi trạng thái ẩn và:

\[
O_1,O_2,\ldots,O_T
\]

là chuỗi quan sát được.

Ở mỗi thời điểm \(t\):

- \(Z_t\) là trạng thái ẩn của hệ thống.
- \(O_t\) là dữ liệu quan sát phát sinh từ trạng thái đó.

Ví dụ, trạng thái sức khỏe của máy có thể là:

\[
\mathcal{S}=\{\text{Bình thường},\text{Quá nhiệt}\}.
\]

Các quan sát có thể là:

\[
\mathcal{O}=\{\text{Âm thấp},\text{Âm vừa},\text{Âm cao}\}.
\]

Ta không nhìn thấy trực tiếp trạng thái sức khỏe, nhưng có thể đo âm thanh của máy. HMM mô tả xác suất chuyển giữa trạng thái sức khỏe và xác suất quan sát âm thanh trong từng trạng thái.

### 2.2. Ba thành phần của HMM

Một HMM rời rạc cơ bản được xác định bởi ba thành phần:

**1. Phân phối trạng thái ban đầu**

\[
\pi_i=P(Z_1=i).
\]

Nó mô tả xác suất chuỗi bắt đầu ở trạng thái \(i\).

**2. Ma trận xác suất chuyển**

\[
a_{ij}=P(Z_t=j\mid Z_{t-1}=i).
\]

Với quy ước hàng là trạng thái trước và cột là trạng thái sau:

\[
A=[a_{ij}],\qquad \sum_j a_{ij}=1.
\]

Ma trận này mô tả cách trạng thái ẩn thay đổi theo thời gian.

**3. Xác suất phát xạ**

Với quan sát rời rạc \(o\):

\[
b_j(o)=P(O_t=o\mid Z_t=j).
\]

Mô hình phát xạ mô tả quan sát nào có khả năng xuất hiện trong mỗi trạng thái ẩn. Với HMM phát xạ rời rạc, mỗi trạng thái có một phân phối xác suất trên tập ký hiệu quan sát.

Có thể ký hiệu toàn bộ mô hình là:

\[
\lambda=(\pi,A,B).
\]

### 2.3. Các giả định của HMM cơ bản

HMM thường sử dụng hai giả định có điều kiện:

**Markov property của trạng thái ẩn:**

\[
P(Z_t\mid Z_{1:t-1})=P(Z_t\mid Z_{t-1}).
\]

Trạng thái ẩn hiện tại chỉ phụ thuộc trạng thái ẩn ngay trước đó.

**Độc lập có điều kiện của quan sát:**

\[
P(O_t\mid Z_{1:t},O_{1:t-1})=P(O_t\mid Z_t).
\]

Khi biết trạng thái ẩn tại thời điểm \(t\), quan sát tại thời điểm đó độc lập với các trạng thái và quan sát khác theo cấu trúc HMM cơ bản.

Đây là giả định mô hình hóa. Trong dữ liệu thực, quan sát có thể còn phụ thuộc trực tiếp vào quan sát trước đó hoặc trạng thái có thể cần lịch sử dài hơn. Nếu giả định không phù hợp, chuỗi giải mã có thể không đáng tin cậy.

## 3. Bài toán Viterbi

### 3.1. Đầu vào và đầu ra

Cho:

- HMM đã biết \(\lambda=(\pi,A,B)\).
- Chuỗi quan sát \(O=(O_1,O_2,\ldots,O_T)\).
- Tập trạng thái ẩn gồm \(K\) trạng thái.

Cần tìm:

\[
\boxed{
Z^*=\arg\max_{Z_1,\ldots,Z_T}
P(Z_1,\ldots,Z_T,O_1,\ldots,O_T\mid\lambda)
}
\]

Vì chuỗi quan sát đã cố định, ta cũng có thể viết:

\[
Z^*=\arg\max_Z P(Z,O\mid\lambda).
\]

Theo Bayes:

\[
P(Z\mid O,\lambda)
=
\frac{P(Z,O\mid\lambda)}
{P(O\mid\lambda)}.
\]

Mẫu số không phụ thuộc vào chuỗi trạng thái ứng viên \(Z\). Vì vậy:

\[
\arg\max_Z P(Z\mid O,\lambda)
=
\arg\max_Z P(Z,O\mid\lambda).
\]

Viterbi tìm chuỗi trạng thái ẩn tối ưu toàn cục theo xác suất chung đó.

### 3.2. Phân rã xác suất chuỗi

Theo cấu trúc HMM:

\[
\begin{aligned}
P(Z,O\mid\lambda)
={}&\pi_{z_1}b_{z_1}(o_1)\\
&\times\prod_{t=2}^{T}
a_{z_{t-1},z_t}b_{z_t}(o_t).
\end{aligned}
\]

Một chuỗi trạng thái được đánh giá bằng tích của:

1. Xác suất bắt đầu ở trạng thái đầu tiên.
2. Xác suất quan sát đầu tiên được phát ra từ trạng thái đó.
3. Xác suất chuyển ở mỗi bước.
4. Xác suất quan sát tại từng trạng thái tiếp theo.

Một đường đi có thể có các quan sát riêng lẻ khá hợp lý nhưng vẫn có xác suất chung thấp nếu chứa những chuyển tiếp rất hiếm.

### 3.3. Vì sao không liệt kê mọi chuỗi?

Nếu có \(K\) trạng thái và chuỗi dài \(T\), số chuỗi trạng thái có thể là:

\[
K^T.
\]

Ví dụ, với 5 trạng thái và 100 thời điểm, số chuỗi là \(5^{100}\), quá lớn để liệt kê.

Viterbi tận dụng cấu trúc Markov: để tìm đường đi tốt nhất kết thúc tại trạng thái \(j\) ở thời điểm \(t\), ta chỉ cần xem các đường đi tốt nhất kết thúc ở từng trạng thái tại thời điểm \(t-1\). Những đường đi kém hơn kết thúc cùng một trạng thái có thể bị loại vì chúng không thể trở nên tốt hơn khi nối thêm cùng một phần tiếp theo.

Đây là nguyên lý tối ưu con của quy hoạch động.

## 4. Truy hồi Viterbi

### 4.1. Định nghĩa trạng thái động

Đặt:

\[
\delta_t(j)
=
\max_{z_1,\ldots,z_{t-1}}
P(z_1,\ldots,z_{t-1},Z_t=j,o_1,\ldots,o_t).
\]

Đây là xác suất lớn nhất của một đường đi kết thúc tại trạng thái \(j\) ở thời điểm \(t\), đồng thời đã giải thích các quan sát từ 1 đến \(t\).

Ta cũng lưu:

\[
\psi_t(j)
=
\arg\max_i
\left[
\delta_{t-1}(i)a_{ij}
\right].
\]

\(\psi_t(j)\) là trạng thái trước đó tốt nhất dẫn đến trạng thái \(j\) tại thời điểm \(t\). Giá trị này được gọi là **backpointer** hay con trỏ truy vết.

### 4.2. Bước 1 — Khởi tạo

Ở thời điểm đầu tiên:

\[
\boxed{
\delta_1(j)=\pi_j b_j(o_1)
}
\]

Và không có trạng thái trước đó để truy vết:

\[
\psi_1(j)=\text{không xác định}.
\]

Ta kết hợp xác suất bắt đầu ở trạng thái \(j\) với xác suất trạng thái đó phát ra quan sát đầu tiên.

### 4.3. Bước 2 — Truy hồi

Với \(t=2,\ldots,T\):

\[
\boxed{
\delta_t(j)
=
b_j(o_t)
\max_i
\left[
\delta_{t-1}(i)a_{ij}
\right]
}
\]

Con trỏ truy vết được lưu bằng:

\[
\boxed{
\psi_t(j)
=
\arg\max_i
\left[
\delta_{t-1}(i)a_{ij}
\right]
}
\]

Với mỗi trạng thái hiện tại \(j\), thuật toán:

1. Xem xét tất cả trạng thái trước \(i\).
2. Lấy xác suất đường đi tốt nhất kết thúc tại \(i\).
3. Nhân với xác suất chuyển từ \(i\) sang \(j\).
4. Chọn giá trị lớn nhất.
5. Nhân với xác suất phát ra quan sát hiện tại \(o_t\).
6. Lưu trạng thái \(i\) đạt cực đại vào backpointer.

Ta chỉ cần giữ điểm tốt nhất cho từng trạng thái hiện tại, không cần lưu toàn bộ các đường đi.

### 4.4. Bước 3 — Kết thúc

Sau khi xử lý quan sát cuối cùng, chọn trạng thái cuối có xác suất đường đi lớn nhất:

\[
\boxed{
z_T^*=\arg\max_j\delta_T(j)
}
\]

Xác suất chung lớn nhất của chuỗi là:

\[
P^*=\max_j\delta_T(j).
\]

Nếu mô hình có phân phối kết thúc riêng hoặc trạng thái kết thúc tường minh, cần đưa xác suất kết thúc vào bước này. Với HMM cơ bản không có mô hình kết thúc riêng, ta chỉ lấy cực đại trên các trạng thái cuối.

### 4.5. Bước 4 — Backtracking

Từ trạng thái cuối đã chọn, lần ngược các con trỏ:

\[
\boxed{
z_t^*=\psi_{t+1}(z_{t+1}^*)
}
\]

cho \(t=T-1,T-2,\ldots,1\).

Kết quả là chuỗi trạng thái tối ưu theo toàn bộ chuỗi quan sát.

Backpointer rất quan trọng. Nếu chỉ giữ giá trị cực đại ở mỗi bước mà không lưu trạng thái tiền nhiệm, ta có thể biết xác suất tốt nhất nhưng không thể khôi phục đường đi đã tạo ra xác suất đó.

## 5. Dùng log xác suất để tránh underflow

### 5.1. Vấn đề tích các xác suất nhỏ

Mỗi xác suất chuyển và xác suất phát xạ thường nằm trong khoảng từ 0 đến 1. Khi nhân nhiều xác suất, tích có thể rất nhỏ.

Ví dụ:

\[
0.1^{100}=10^{-100}.
\]

Với chuỗi dài hơn, số có thể nhỏ tới mức máy tính biểu diễn thành 0 do giới hạn độ chính xác dấu phẩy động. Hiện tượng này gọi là **underflow**.

Nếu tất cả đường đi đều bị làm tròn thành 0, phép so sánh xác suất có thể mất ý nghĩa.

### 5.2. Chuyển tích thành tổng

Dùng logarit:

\[
\log(ab)=\log a+\log b.
\]

Vì log là hàm tăng đơn điệu trên số dương:

\[
\arg\max_x P(x)=\arg\max_x\log P(x).
\]

Do đó, tối ưu tích xác suất tương đương tối ưu tổng log xác suất.

Đặt:

\[
D_t(j)=\log\delta_t(j).
\]

### 5.3. Truy hồi trong log-space

Khởi tạo:

\[
\boxed{
D_1(j)=\log\pi_j+\log b_j(o_1)
}
\]

Truy hồi:

\[
\boxed{
D_t(j)=
\log b_j(o_t)
+
\max_i
\left[
D_{t-1}(i)+\log a_{ij}
\right]
}
\]

Backpointer:

\[
\boxed{
\psi_t(j)=
\arg\max_i
\left[
D_{t-1}(i)+\log a_{ij}
\right]
}
\]

Kết thúc:

\[
z_T^*=\arg\max_jD_T(j).
\]

Giá trị log xác suất chung lớn nhất là:

\[
\log P^*=\max_jD_T(j).
\]

Nếu cần xác suất chung, có thể lấy hàm mũ của log probability khi giá trị nằm trong miền biểu diễn. Trong nhiều ứng dụng, giữ log probability là đủ.

### 5.4. Xác suất bằng 0

Vì:

\[
\log 0=-\infty,
\]

một chuyển tiếp hoặc phát xạ có xác suất 0 sẽ tạo ra đường đi không hợp lệ với điểm số âm vô hạn.

Điều này phù hợp với mô hình: nếu một chuyển tiếp bị cấm hoàn toàn, đường đi dùng chuyển tiếp đó không thể được chọn.

Không nên thay mọi xác suất 0 bằng một số rất nhỏ một cách tùy tiện nếu số 0 biểu thị ràng buộc cấu trúc thực sự. Nếu số 0 chỉ do dữ liệu chưa quan sát, có thể dùng smoothing khi ước lượng mô hình.

### 5.5. Viterbi dùng max, Forward dùng sum

Viterbi không cộng xác suất của tất cả đường đi. Nó lấy đường đi có xác suất lớn nhất.

Forward algorithm dùng phép cộng để tính tổng xác suất của mọi đường đi có thể tạo ra chuỗi quan sát:

\[
P(O\mid\lambda).
\]

Trong log-space:

- Viterbi dùng phép **max**.
- Forward dùng **log-sum-exp**.

Hai thuật toán có cấu trúc truy hồi tương tự nhưng trả lời hai câu hỏi khác nhau:

- Viterbi: đường đi trạng thái nào có xác suất chung lớn nhất?
- Forward: tổng xác suất quan sát được dưới mô hình là bao nhiêu?

## 6. Ví dụ tính tay Viterbi

### 6.1. Mô hình gồm hai trạng thái

Giả sử trạng thái ẩn của một người là:

\[
\mathcal{S}=\{\text{Healthy},\text{Fever}\}.
\]

Các quan sát triệu chứng là:

\[
\mathcal{O}=\{\text{normal},\text{cold},\text{dizzy}\}.
\]

Phân phối ban đầu:

\[
\pi=
\begin{bmatrix}
0.6&0.4
\end{bmatrix}.
\]

Ma trận chuyển:

\[
A=
\begin{bmatrix}
0.7&0.3\\
0.4&0.6
\end{bmatrix}.
\]

Hàng đầu mô tả chuyển từ Healthy; hàng thứ hai mô tả chuyển từ Fever.

Ma trận phát xạ:

\[
B=
\begin{bmatrix}
0.5&0.4&0.1\\
0.1&0.3&0.6
\end{bmatrix}.
\]

Cột lần lượt tương ứng normal, cold và dizzy.

Chuỗi quan sát:

\[
O=(\text{normal},\text{cold},\text{dizzy}).
\]

Ta muốn tìm chuỗi trạng thái ẩn có xác suất chung lớn nhất.

### 6.2. Khởi tạo ở thời điểm 1

Với quan sát normal:

\[
\delta_1(H)=0.6\times0.5=0.30
\]

\[
\delta_1(F)=0.4\times0.1=0.04.
\]

Trong đó H là Healthy, F là Fever.

### 6.3. Truy hồi ở thời điểm 2

Quan sát thứ hai là cold.

Để kết thúc tại Healthy:

\[
\begin{aligned}
\delta_2(H)
&=0.4\times
\max(0.30\times0.7,\ 0.04\times0.4)\\
&=0.4\times\max(0.21,\ 0.016)\\
&=0.084.
\end{aligned}
\]

Trạng thái trước tốt nhất là Healthy.

Để kết thúc tại Fever:

\[
\begin{aligned}
\delta_2(F)
&=0.3\times
\max(0.30\times0.3,\ 0.04\times0.6)\\
&=0.3\times\max(0.09,\ 0.024)\\
&=0.027.
\end{aligned}
\]

Trạng thái trước tốt nhất cũng là Healthy.

### 6.4. Truy hồi ở thời điểm 3

Quan sát thứ ba là dizzy.

Để kết thúc tại Healthy:

\[
\begin{aligned}
\delta_3(H)
&=0.1\times
\max(0.084\times0.7,\ 0.027\times0.4)\\
&=0.1\times\max(0.0588,\ 0.0108)\\
&=0.00588.
\end{aligned}
\]

Trạng thái trước tốt nhất là Healthy.

Để kết thúc tại Fever:

\[
\begin{aligned}
\delta_3(F)
&=0.6\times
\max(0.084\times0.3,\ 0.027\times0.6)\\
&=0.6\times\max(0.0252,\ 0.0162)\\
&=0.01512.
\end{aligned}
\]

Trạng thái trước tốt nhất là Healthy.

### 6.5. Kết thúc và truy vết

So sánh:

\[
\delta_3(H)=0.00588
\]

\[
\delta_3(F)=0.01512.
\]

Trạng thái cuối tối ưu là Fever.

Backpointer cho biết:

- Fever tại thời điểm 3 đến từ Healthy tại thời điểm 2.
- Healthy tại thời điểm 2 đến từ Healthy tại thời điểm 1.

Vì vậy, chuỗi tối ưu là:

\[
\boxed{
(\text{Healthy},\text{Healthy},\text{Fever})
}
\]

Xác suất chung của đường đi này:

\[
0.6\times0.5\times0.7\times0.4\times0.3\times0.6
=0.01512.
\]

Ví dụ cho thấy Viterbi chọn một đường đi thống nhất trên toàn chuỗi, xét cả trạng thái ban đầu, chuyển tiếp và phát xạ.

## 7. Viterbi khác gì với chọn trạng thái có posterior lớn nhất?

### 7.1. Chọn riêng từng thời điểm

Một cách giải mã khác là tính:

\[
\gamma_t(j)=P(Z_t=j\mid O_{1:T},\lambda)
\]

rồi chọn:

\[
\hat z_t=\arg\max_j\gamma_t(j)
\]

ở từng thời điểm độc lập.

Đây là cách chọn trạng thái có posterior biên lớn nhất (*marginal decoding*).

Nó tối ưu xác suất đúng trung bình ở từng vị trí theo loss Hamming, nhưng không nhất thiết tạo ra một chuỗi hợp lệ hoặc có xác suất chung lớn nhất.

### 7.2. Viterbi tối ưu cả chuỗi

Viterbi tìm:

\[
\arg\max_{z_{1:T}}P(z_{1:T}\mid O_{1:T},\lambda).
\]

Nó tối ưu xác suất của toàn bộ đường đi. Vì vậy, một trạng thái được chọn tại thời điểm \(t\) có thể không phải trạng thái có posterior riêng lẻ lớn nhất ở thời điểm đó, nhưng lại nằm trong đường đi có xác suất chung cao nhất.

### 7.3. Hai mục tiêu khác nhau

| Phương pháp | Mục tiêu | Đặc điểm |
| --- | --- | --- |
| Viterbi decoding | Tối đa hóa xác suất toàn bộ chuỗi trạng thái | Đảm bảo đường đi tối ưu theo mô hình |
| Marginal decoding | Tối đa hóa posterior riêng ở từng thời điểm | Tối ưu độ đúng trung bình theo vị trí, có thể tạo chuyển tiếp không hợp lệ |

Nếu bài toán có ràng buộc chuyển tiếp cứng, Viterbi thường phù hợp hơn vì đường đi tối ưu chỉ dùng những chuyển tiếp có xác suất hợp lệ theo mô hình.

Nếu mục tiêu là gán nhãn từng vị trí và tối ưu số vị trí đúng, marginal decoding có thể là mục tiêu phù hợp hơn. Cần chọn theo hàm mất mát của ứng dụng.

## 8. Độ phức tạp và bộ nhớ

### 8.1. Độ phức tạp thời gian

Với:

- \(T\): độ dài chuỗi quan sát.
- \(K\): số trạng thái ẩn.

Ở mỗi thời điểm, với mỗi trạng thái hiện tại \(j\), thuật toán xét tối đa \(K\) trạng thái trước đó.

Do đó, độ phức tạp thời gian là:

\[
\boxed{O(TK^2)}
\]

Nếu ma trận chuyển thưa và mỗi trạng thái chỉ có \(E\) chuyển tiếp hợp lệ trung bình, có thể giảm chi phí bằng cách chỉ xét các cạnh hợp lệ, với độ phức tạp gần \(O(TE)\).

### 8.2. Độ phức tạp bộ nhớ

Để truy vết toàn bộ chuỗi, cần lưu backpointer cho mỗi thời điểm và trạng thái:

\[
O(TK).
\]

Có thể chỉ giữ hai vector điểm số của thời điểm trước và hiện tại, nên phần bộ nhớ cho điểm số là \(O(K)\). Tuy nhiên, nếu cần khôi phục chuỗi tối ưu, vẫn cần lưu backpointer hoặc dùng một chiến lược truy vết khác.

### 8.3. Khi số trạng thái lớn

Nếu K lớn:

- Ma trận chuyển có thể rất tốn bộ nhớ.
- Mỗi bước cần nhiều phép so sánh.
- Cấu trúc chuyển tiếp thưa có thể giúp giảm chi phí.
- Có thể khai thác ràng buộc chuyển tiếp để bỏ các cạnh không hợp lệ.
- Cần cân nhắc mô hình phân cấp hoặc biểu diễn trạng thái gọn hơn.

Không nên giảm số trạng thái chỉ để tăng tốc nếu việc gộp làm mất khác biệt quan trọng của hệ thống.

## 9. Những trường hợp cần chú ý

### 9.1. Xác suất chuyển hoặc phát xạ bằng 0

Nếu \(a_{ij}=0\), chuyển từ \(i\) sang \(j\) bị cấm theo mô hình. Nếu \(b_j(o_t)=0\), trạng thái \(j\) không thể phát ra quan sát đó.

Trong log-space, các trường hợp này trở thành âm vô hạn. Nếu mọi đường đi đều bị loại tại một thời điểm, mô hình không thể giải thích chuỗi quan sát. Cần kiểm tra:

- Quan sát có nằm ngoài tập ký hiệu đã biết không?
- Ma trận chuyển có thiếu cạnh hợp lệ do dữ liệu ít không?
- Mô hình phát xạ có bỏ sót một loại quan sát không?
- Có cần smoothing hoặc trạng thái unknown không?

### 9.2. Chuỗi quan sát rỗng

Viterbi cơ bản cần ít nhất một quan sát để xác định trạng thái đầu và đường đi. Nếu đầu vào rỗng, cần trả lỗi rõ ràng hoặc quy ước riêng cho bài toán; không nên truy cập phần tử đầu tiên của mảng rỗng.

### 9.3. Quan sát chưa từng thấy

Với HMM rời rạc, một ký hiệu ngoài vocabulary có thể không có cột trong ma trận phát xạ. Cần quy định:

- Chuẩn hóa ký hiệu về một token unknown.
- Dùng smoothing cho phân phối phát xạ.
- Cập nhật vocabulary và huấn luyện lại mô hình nếu cần.

Không nên tự động gán xác suất đồng đều cho mọi trạng thái mà không nêu rõ giả định.

### 9.4. Chuỗi rất dài

Ngay cả trong log-space, điểm số có thể trở thành số âm rất lớn, nhưng phép cộng vẫn ổn định hơn nhân nhiều xác suất nhỏ. Có thể trừ một hằng số chung ở mỗi thời điểm khỏi toàn bộ vector điểm số mà không thay đổi đường đi tối ưu, nếu cần kiểm soát độ lớn số học.

### 9.5. HMM không đồng nhất theo thời gian

Nếu xác suất chuyển thay đổi theo thời điểm, dùng ma trận \(A_t\) riêng ở từng bước:

\[
D_t(j)=\log b_{t,j}(o_t)+
\max_i[D_{t-1}(i)+\log a_{t,ij}].
\]

Cấu trúc truy hồi vẫn giữ nguyên; chỉ thay ma trận chuyển theo thời gian.

### 9.6. Phát xạ liên tục

Với quan sát liên tục, \(b_j(o_t)\) thường là mật độ xác suất thay vì xác suất của một ký hiệu rời rạc. Ví dụ, mỗi trạng thái có thể phát xạ Gaussian:

\[
b_j(o_t)=\mathcal{N}(o_t\mid\mu_j,\Sigma_j).
\]

Viterbi vẫn dùng cùng truy hồi nếu tính được log-density. Cần phân biệt mật độ xác suất với xác suất của một giá trị rời rạc; mật độ có thể lớn hơn 1 mà không vi phạm quy tắc xác suất.

## 10. Viterbi là giải mã, không phải học tham số

### 10.1. Tham số phải có trước

Viterbi nhận vào:

- Phân phối ban đầu \(\pi\).
- Ma trận chuyển \(A\).
- Mô hình phát xạ \(B\).
- Chuỗi quan sát \(O\).

Nó không tự học các tham số này từ dữ liệu. Nó chỉ tìm chuỗi trạng thái tối ưu theo mô hình đã cho.

### 10.2. Học tham số HMM

Các hướng học tham số thường gặp:

- **Supervised estimation:** nếu có nhãn trạng thái, đếm trạng thái ban đầu, chuyển tiếp và phát xạ để ước lượng xác suất.
- **Baum-Welch / EM:** khi trạng thái ẩn chưa được gán nhãn, dùng thuật toán Forward-Backward để ước lượng tham số bằng cách tối đa hóa likelihood hoặc tìm cực đại cục bộ.
- **Bayesian estimation:** đưa prior lên tham số và suy luận phân phối hậu nghiệm.

Sau khi tham số được học, có thể dùng Viterbi để giải mã chuỗi trạng thái cho dữ liệu mới.

### 10.3. Phân biệt ba bài toán HMM

| Bài toán | Câu hỏi | Thuật toán điển hình |
| --- | --- | --- |
| Evaluation | Chuỗi quan sát có xác suất bao nhiêu dưới HMM? | Forward |
| Decoding | Chuỗi trạng thái ẩn nào có xác suất chung lớn nhất? | Viterbi |
| Learning | Tham số HMM nào phù hợp dữ liệu? | Baum-Welch/EM hoặc ước lượng có giám sát |

Nhầm lẫn ba bài toán dễ dẫn đến đánh giá sai. Ví dụ, likelihood cao không bảo đảm chuỗi trạng thái giải mã có nhãn đúng ở từng vị trí.

## 11. Ví dụ Python với NumPy

Ví dụ sau triển khai Viterbi cho HMM rời rạc. Thuật toán làm việc trong log-space và lưu backpointer để truy vết.

~~~python
import numpy as np

states = ["Healthy", "Fever"]
observations = ["normal", "cold", "dizzy"]

observation_to_index = {
    symbol: index
    for index, symbol in enumerate(observations)
}

initial = np.array([0.6, 0.4])

transition = np.array([
    [0.7, 0.3],
    [0.4, 0.6],
])

# Hàng là trạng thái ẩn; cột là ký hiệu quan sát.
emission = np.array([
    [0.5, 0.4, 0.1],
    [0.1, 0.3, 0.6],
])

observation_sequence = ["normal", "cold", "dizzy"]
observation_indices = np.array([
    observation_to_index[symbol]
    for symbol in observation_sequence
])


def viterbi_decode(obs, initial_prob, transition_prob, emission_prob):
    if len(obs) == 0:
        raise ValueError("Observation sequence must not be empty.")

    n_states = len(initial_prob)
    n_steps = len(obs)

    if transition_prob.shape != (n_states, n_states):
        raise ValueError("Transition matrix has an invalid shape.")

    if emission_prob.shape[0] != n_states:
        raise ValueError("Emission matrix has an invalid shape.")

    if np.any(obs < 0) or np.any(obs >= emission_prob.shape[1]):
        raise ValueError("Observation index is out of range.")

    if np.any(initial_prob < 0):
        raise ValueError("Initial probabilities must be non-negative.")

    if np.any(transition_prob < 0) or np.any(emission_prob < 0):
        raise ValueError("Probabilities must be non-negative.")

    if not np.isclose(initial_prob.sum(), 1.0):
        raise ValueError("Initial probabilities must sum to one.")

    if not np.allclose(transition_prob.sum(axis=1), 1.0):
        raise ValueError("Each transition row must sum to one.")

    if not np.allclose(emission_prob.sum(axis=1), 1.0):
        raise ValueError("Each emission row must sum to one.")

    # Log(0) = -inf, tương ứng một sự kiện bị cấm.
    with np.errstate(divide="ignore"):
        log_initial = np.log(initial_prob)
        log_transition = np.log(transition_prob)
        log_emission = np.log(emission_prob)

    # delta[t, j]: log-score tốt nhất kết thúc tại state j ở thời điểm t.
    delta = np.full((n_steps, n_states), -np.inf)

    # backpointer[t, j]: trạng thái trước tốt nhất dẫn đến state j.
    backpointer = np.zeros((n_steps, n_states), dtype=int)

    # Khởi tạo.
    delta[0] = (
        log_initial
        + log_emission[:, obs[0]]
    )

    # Truy hồi.
    for t in range(1, n_steps):
        candidates = (
            delta[t - 1][:, np.newaxis]
            + log_transition
        )

        backpointer[t] = np.argmax(candidates, axis=0)

        delta[t] = (
            np.max(candidates, axis=0)
            + log_emission[:, obs[t]]
        )

    # Kết thúc.
    last_state = int(np.argmax(delta[-1]))
    best_log_probability = float(delta[-1, last_state])

    if np.isneginf(best_log_probability):
        raise ValueError("No valid state path explains this sequence.")

    # Truy vết từ cuối về đầu.
    best_path = np.empty(n_steps, dtype=int)
    best_path[-1] = last_state

    for t in range(n_steps - 1, 0, -1):
        best_path[t - 1] = backpointer[t, best_path[t]]

    return best_path, best_log_probability, delta, backpointer


path_indices, best_log_probability, delta, backpointer = viterbi_decode(
    observation_indices,
    initial,
    transition,
    emission,
)

best_path = [states[index] for index in path_indices]

print("Observation sequence:", observation_sequence)
print("Best hidden-state path:", best_path)
print("Best log probability:", best_log_probability)
print("Best joint probability:", np.exp(best_log_probability))
print("Viterbi score table:")
print(delta)
print("Backpointer table:")
print(backpointer)
~~~

### 11.1. Kết quả kỳ vọng

Với tham số trong ví dụ, đường đi tối ưu là:

\[
(\text{Healthy},\text{Healthy},\text{Fever}).
\]

Xác suất chung:

\[
0.01512.
\]

Khi chạy chương trình, log probability là logarit tự nhiên của 0,01512. Các giá trị trong bảng delta là log-score của đường đi tốt nhất kết thúc tại từng trạng thái ở mỗi thời điểm.

### 11.2. Vai trò của từng mảng

- **delta:** lưu log-score tốt nhất cho mỗi thời điểm và trạng thái.
- **backpointer:** lưu chỉ số trạng thái trước tạo ra score tốt nhất.
- **path_indices:** lưu chuỗi chỉ số trạng thái sau backtracking.
- **best_log_probability:** log xác suất chung lớn nhất của đường đi.
- **best_path:** chuyển chỉ số trạng thái thành tên trạng thái.

Trong code, ma trận transition dùng hàng là trạng thái trước và cột là trạng thái sau. Vì vậy, phép cộng broadcasting tạo ma trận ứng viên với mỗi hàng là trạng thái trước và mỗi cột là trạng thái hiện tại; lấy max theo trục 0 sẽ chọn tiền nhiệm tốt nhất cho từng trạng thái hiện tại.

### 11.3. Kiểm tra tính hợp lệ

Một triển khai thực tế nên kiểm tra:

- Chuỗi quan sát không rỗng.
- Chỉ số quan sát nằm trong vocabulary.
- Kích thước ma trận phù hợp số trạng thái.
- Xác suất không âm.
- Phân phối ban đầu có tổng bằng 1.
- Mỗi hàng ma trận chuyển và ma trận phát xạ có tổng bằng 1.
- Có ít nhất một đường đi hợp lệ giải thích chuỗi.

Nếu có nhiều đường đi đồng hạng, hàm argmax trong NumPy chọn phần tử đầu tiên theo thứ tự chỉ số. Nếu muốn xử lý đồng hạng theo quy tắc khác, cần định nghĩa rõ chính sách.

## 12. Đánh giá chất lượng giải mã

### 12.1. Khi có nhãn trạng thái tham chiếu

Nếu dữ liệu có chuỗi trạng thái chuẩn, có thể so sánh chuỗi Viterbi với nhãn tham chiếu bằng:

- **Token accuracy:** tỷ lệ thời điểm dự đoán đúng.
- **Confusion matrix:** xem các trạng thái nào thường bị nhầm.
- **Precision, recall và F1 theo trạng thái:** hữu ích khi trạng thái hiếm.
- **Sequence exact match:** tỷ lệ toàn bộ chuỗi được giải mã đúng hoàn toàn.

Sequence exact match nghiêm ngặt hơn token accuracy. Một chuỗi chỉ sai một vị trí vẫn bị tính là sai toàn bộ theo metric này.

### 12.2. Khi không có nhãn trạng thái

Nếu trạng thái ẩn không được gắn nhãn, không thể tính accuracy trực tiếp. Có thể xem xét:

- Log-likelihood của chuỗi quan sát trên validation.
- Độ ổn định của đường đi khi dữ liệu hoặc tham số thay đổi nhẹ.
- Tính hợp lý của các chuyển tiếp theo miền ứng dụng.
- Khả năng dự báo và giải thích của các trạng thái.
- Đánh giá thủ công trên các đoạn chuỗi đại diện.

Likelihood quan sát thường được tính bằng Forward algorithm, không phải chỉ bằng xác suất đường đi Viterbi. Xác suất của đường đi tốt nhất thường nhỏ hơn hoặc bằng tổng xác suất của mọi đường đi.

### 12.3. Chia dữ liệu đúng cách

Với dữ liệu chuỗi:

- Giữ nguyên thứ tự thời gian.
- Không chia ngẫu nhiên các bước của cùng một chuỗi rồi để dữ liệu tương lai lọt vào train.
- Nếu nhiều cá thể độc lập, cân nhắc chia theo cá thể để đánh giá khả năng áp dụng cho cá thể mới.
- Nếu dự báo tương lai, train trên giai đoạn trước và test trên giai đoạn sau.
- Ước lượng tham số HMM chỉ từ tập train.

Nếu nhãn trạng thái được tạo thủ công, cần kiểm tra tính nhất quán giữa người gán nhãn và định nghĩa trạng thái.

## 13. Các lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Liệt kê mọi chuỗi trạng thái | Số chuỗi tăng theo \(K^T\) | Dùng quy hoạch động Viterbi |
| Nhân trực tiếp nhiều xác suất nhỏ | Có thể gây underflow | Dùng log-space |
| Dùng tổng thay cho max trong truy hồi | Đang tính tổng xác suất thay vì đường đi tốt nhất | Dùng max cho Viterbi; dùng sum/log-sum-exp cho Forward |
| Không lưu backpointer | Không khôi phục được đường đi tối ưu | Lưu tiền nhiệm tốt nhất ở mỗi bước |
| Truy vết từ đầu thay vì cuối | Không theo các quyết định tối ưu toàn cục | Chọn trạng thái cuối rồi backtrack về đầu |
| Nhầm Viterbi với marginal decoding | Hai phương pháp tối ưu hai mục tiêu khác nhau | Xác định cần đường đi tốt nhất hay nhãn tốt nhất từng vị trí |
| Nghĩ Viterbi học luôn tham số HMM | Viterbi chỉ giải mã với tham số đã biết | Dùng ước lượng có giám sát hoặc Baum-Welch/EM để học tham số |
| Bỏ qua xác suất bằng 0 | Có thể tạo đường đi không hợp lệ hoặc NaN | Dùng log(0) = -inf và kiểm tra đường đi hợp lệ |
| Không xử lý observation unknown | Chỉ số phát xạ có thể ngoài phạm vi | Xây dựng token unknown hoặc smoothing |
| Dùng một ma trận chuyển cho mọi thời điểm khi có mùa vụ | Xác suất chuyển có thể thay đổi theo thời gian | Dùng ma trận theo thời điểm hoặc thêm covariate |
| Đánh giá bằng likelihood Viterbi thay cho likelihood chuỗi | Viterbi chỉ lấy một đường đi | Dùng Forward để tính tổng xác suất quan sát |
| Chia ngẫu nhiên các bước trong chuỗi | Rò rỉ thông tin tương lai | Chia theo chuỗi hoặc theo thời gian |

## 14. Quy trình thực hành đề xuất

1. **Xác định bài toán:** cần suy ra trạng thái ẩn nào từ chuỗi quan sát?
2. **Định nghĩa trạng thái:** mô tả từng trạng thái và bảo đảm có thể diễn giải.
3. **Xác định quan sát:** chọn vocabulary rời rạc hoặc mô hình phát xạ liên tục.
4. **Kiểm tra giả định HMM:** Markov bậc một và độc lập có điều kiện của quan sát.
5. **Chuẩn bị chuỗi:** sắp xếp thời gian, giữ ranh giới từng cá thể và xử lý dữ liệu thiếu.
6. **Chia dữ liệu:** train/validation/test theo thời gian hoặc cá thể phù hợp.
7. **Học tham số:** ước lượng phân phối ban đầu, chuyển tiếp và phát xạ.
8. **Giải mã:** chạy Viterbi trong log-space và lưu backpointer.
9. **Truy vết:** khôi phục chuỗi trạng thái tối ưu từ cuối về đầu.
10. **Đánh giá:** token accuracy, F1, exact match hoặc kiểm tra nghiệp vụ.
11. **So sánh:** cân nhắc marginal decoding nếu mục tiêu là độ đúng từng vị trí.
12. **Giám sát:** theo dõi trạng thái hiếm, chuyển tiếp bất thường và drift của phân phối quan sát.

## 15. Bài tập tự luyện

### Bài 1 — Phát biểu bài toán Viterbi

Một HMM có ba trạng thái ẩn và chuỗi quan sát dài 20 bước.

1. Đầu vào của Viterbi gồm những thành phần nào?
2. Đầu ra là gì?
3. Vì sao không cần liệt kê toàn bộ chuỗi trạng thái?

### Bài 2 — Tính bước khởi tạo

Một HMM có:

\[
\pi=[0.6,\ 0.4]
\]

và xác suất phát xạ quan sát đầu tiên:

\[
b(o_1)=[0.5,\ 0.1].
\]

Tính hai giá trị delta ở thời điểm đầu tiên.

### Bài 3 — Tính một bước truy hồi

Cho:

\[
\delta_{t-1}=[0.30,\ 0.04]
\]

và:

\[
A=
\begin{bmatrix}
0.7&0.3\\
0.4&0.6
\end{bmatrix}.
\]

Xác suất phát xạ quan sát hiện tại là:

\[
b(o_t)=[0.4,\ 0.3].
\]

1. Tính delta kết thúc tại trạng thái 1.
2. Tính delta kết thúc tại trạng thái 2.
3. Trạng thái trước tốt nhất cho từng trạng thái hiện tại là gì?

### Bài 4 — Log-space

Một đường đi có xác suất chung bằng 0,000001.

1. Log probability là bao nhiêu theo log cơ số tự nhiên?
2. Vì sao tối đa hóa log probability cho cùng kết quả đường đi như tối đa hóa xác suất?
3. Log của xác suất bằng 0 được biểu diễn thế nào?

### Bài 5 — Phân biệt các cách giải mã

Một nhóm dùng Forward-Backward để tính posterior của từng trạng thái ở từng thời điểm, sau đó chọn trạng thái có posterior lớn nhất tại mỗi vị trí.

1. Đây có phải Viterbi không?
2. Phương pháp này tối ưu mục tiêu nào?
3. Vì sao chuỗi kết quả có thể chứa một chuyển tiếp bị cấm?

### Đáp án tự đối chiếu

**Bài 1:** Đầu vào gồm phân phối trạng thái ban đầu, ma trận chuyển, mô hình phát xạ và chuỗi quan sát. Đầu ra là chuỗi trạng thái có xác suất chung lớn nhất cùng log-score tương ứng. Viterbi dùng quy hoạch động để giữ đường đi tốt nhất kết thúc tại từng trạng thái nên không cần liệt kê \(3^{20}\) chuỗi.

**Bài 2:**

\[
\delta_1(1)=0.6\times0.5=0.30
\]

\[
\delta_1(2)=0.4\times0.1=0.04.
\]

**Bài 3:**

Kết thúc ở trạng thái 1:

\[
0.4\times\max(0.30\times0.7,\ 0.04\times0.4)
=0.4\times0.21=0.084.
\]

Tiền nhiệm tốt nhất là trạng thái 1.

Kết thúc ở trạng thái 2:

\[
0.3\times\max(0.30\times0.3,\ 0.04\times0.6)
=0.3\times0.09=0.027.
\]

Tiền nhiệm tốt nhất cũng là trạng thái 1.

**Bài 4:**

\[
\log(0.000001)=\log(10^{-6})\approx -13.8155.
\]

Log là hàm tăng đơn điệu nên giữ nguyên thứ tự so sánh. Log của xác suất bằng 0 là âm vô hạn.

**Bài 5:** Đây là marginal decoding, không phải Viterbi. Nó tối ưu posterior lớn nhất riêng tại từng vị trí, tương ứng với mục tiêu giảm lỗi gán nhãn theo vị trí. Vì các quyết định được đưa ra độc lập, hai trạng thái liền nhau có thể không có chuyển tiếp hợp lệ trong ma trận A.

## 16. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **HMM** | Mô hình trạng thái ẩn sinh ra chuỗi quan sát. |
| **Initial distribution** | Xác suất trạng thái tại thời điểm đầu. |
| **Transition matrix** | Xác suất chuyển từ trạng thái trước sang trạng thái hiện tại. |
| **Emission probability** | Xác suất quan sát khi biết trạng thái ẩn. |
| **Viterbi** | Tìm chuỗi trạng thái có xác suất chung lớn nhất. |
| **Delta** | Điểm tốt nhất kết thúc tại mỗi trạng thái và thời điểm. |
| **Backpointer** | Trạng thái tiền nhiệm tạo ra điểm tốt nhất. |
| **Backtracking** | Truy vết từ trạng thái cuối để khôi phục đường đi. |
| **Log-space** | Biến tích xác suất thành tổng log để tránh underflow. |
| **Forward algorithm** | Tính tổng xác suất của mọi chuỗi trạng thái phù hợp với quan sát. |
| **Marginal decoding** | Chọn posterior lớn nhất riêng ở từng thời điểm. |
| **Baum-Welch** | Thuật toán EM thường dùng để học tham số HMM khi trạng thái ẩn chưa có nhãn. |
| **Time complexity** | \(O(TK^2)\) với T thời điểm và K trạng thái. |
| **Backpointer memory** | \(O(TK)\) để lưu đường đi truy vết. |

**Kết luận:** Viterbi là thuật toán quy hoạch động để tìm chuỗi trạng thái ẩn có xác suất chung lớn nhất trong HMM. Thuật toán khởi tạo score từ phân phối ban đầu và phát xạ, truy hồi bằng cách chọn tiền nhiệm tốt nhất, lưu backpointer rồi truy vết từ trạng thái cuối. Tính toán trong log-space giúp tránh underflow và làm rõ rằng Viterbi dùng phép max, khác với Forward dùng phép cộng để tính tổng xác suất. Cần phân biệt giải mã Viterbi với marginal decoding và với bước học tham số HMM; lựa chọn đúng phụ thuộc mục tiêu dự báo, cấu trúc trạng thái và dữ liệu chuỗi thực tế.
