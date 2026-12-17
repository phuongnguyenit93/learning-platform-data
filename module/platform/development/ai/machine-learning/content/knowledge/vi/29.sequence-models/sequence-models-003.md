# Hidden Markov Model với trạng thái ẩn và phân phối phát xạ

Trong nhiều bài toán, ta quan sát được một chuỗi dữ liệu nhưng không nhìn thấy trực tiếp trạng thái đã tạo ra chuỗi đó. Ví dụ, ứng dụng chỉ ghi nhận người dùng đi bộ, mua sắm hoặc dọn dẹp; trạng thái thời tiết thực tế có thể không được ghi lại. Ta muốn suy ra ngày nào trời nắng hay mưa từ chuỗi hoạt động quan sát được.

**Hidden Markov Model (HMM, mô hình Markov ẩn)** mô tả loại dữ liệu này bằng hai chuỗi liên kết: chuỗi trạng thái ẩn và chuỗi quan sát. Trạng thái chuyển theo xác suất Markov; mỗi trạng thái tạo ra quan sát theo một **phân phối phát xạ (emission distribution)**. Nhờ đó, HMM có thể tính xác suất của chuỗi quan sát, suy ra trạng thái ẩn có khả năng nhất và học các tham số từ dữ liệu.

Bài học thuộc chương **Mô hình chuỗi** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. HMM là một mô hình xác suất cổ điển để biểu diễn dữ liệu tuần tự khi cơ chế sinh quan sát có trạng thái nội tại không được quan sát trực tiếp.

Sau bài học, bạn có thể:

- Phân biệt trạng thái ẩn và quan sát được.
- Giải thích giả định Markov và giả định phát xạ có điều kiện.
- Xác định phân phối ban đầu, ma trận chuyển trạng thái và phân phối phát xạ.
- Viết xác suất chung của một chuỗi trạng thái và chuỗi quan sát.
- Tính xác suất chuỗi quan sát bằng Forward Algorithm.
- Suy ra trạng thái ẩn theo thời gian bằng Forward–Backward.
- Tìm chuỗi trạng thái có xác suất lớn nhất bằng Viterbi.
- Phân biệt suy luận trạng thái với học tham số bằng Baum–Welch.
- Chọn phân phối phát xạ rời rạc hoặc liên tục phù hợp dữ liệu.
- Nhận biết giới hạn của HMM và các lỗi khi diễn giải kết quả.

## 1. Trạng thái ẩn và quan sát

Một chuỗi có độ dài T gồm:

- \(Z_1,Z_2,\ldots,Z_T\): trạng thái ẩn tại từng thời điểm.
- \(X_1,X_2,\ldots,X_T\): quan sát được tại từng thời điểm.

HMM giả định trạng thái \(Z_t\) ảnh hưởng đến quan sát \(X_t\). Ta quan sát X nhưng không trực tiếp quan sát Z.

Ví dụ theo dõi hoạt động:

| Thời điểm | Trạng thái ẩn (không quan sát trực tiếp) | Quan sát |
| --- | --- | --- |
| 1 | Ẩn: ở nhà | dọn dẹp |
| 2 | Ẩn: ngoài trời | đi bộ |
| 3 | Ẩn: ở nhà | nấu ăn |

Trạng thái ẩn có thể biểu diễn chế độ hoạt động, tình trạng thiết bị, trạng thái bệnh, thời tiết hoặc ý định người dùng. Quan sát có thể là nhãn rời rạc, số đo cảm biến, vector đặc trưng hay tín hiệu liên tục.

### 1.1. Chuỗi trạng thái Markov

HMM dùng giả định Markov bậc một:

$$
P(Z_t\mid Z_1,\ldots,Z_{t-1})
=P(Z_t\mid Z_{t-1}).
$$

Nghĩa là khi đã biết trạng thái ngay trước đó, các trạng thái xa hơn trong quá khứ không cung cấp thêm thông tin cho xác suất chuyển trạng thái hiện tại theo mô hình.

Đây là giả định của mô hình, không phải quy luật bắt buộc của mọi chuỗi thực tế. Nếu lịch sử xa hơn có ảnh hưởng đáng kể, có thể cần trạng thái mở rộng, HMM bậc cao hoặc mô hình chuỗi khác.

### 1.2. Quan sát phụ thuộc trạng thái hiện tại

Giả định phát xạ có điều kiện:

$$
P(X_t\mid Z_1,\ldots,Z_T,X_1,\ldots,X_{t-1})
=P(X_t\mid Z_t).
$$

Khi đã biết trạng thái hiện tại, quan sát tại thời điểm đó độc lập với các trạng thái và quan sát khác theo mô hình phát xạ.

Ví dụ, nếu trạng thái ẩn là thời tiết:

- Trạng thái nắng có thể phát ra quan sát “đi bộ” với xác suất cao.
- Trạng thái mưa có thể phát ra quan sát “ở trong nhà” với xác suất cao.

Quan sát không xác định duy nhất trạng thái; nhiều trạng thái có thể phát ra cùng một loại quan sát.

## 2. Ba thành phần xác suất của HMM

Một HMM rời rạc thường được ký hiệu:

$$
\lambda=(\pi,A,B).
$$

Trong đó:

### 2.1. Phân phối trạng thái ban đầu \(\pi\)

Với K trạng thái:

$$
\pi_i=P(Z_1=i),\qquad
\sum_{i=1}^{K}\pi_i=1.
$$

Vector \(\pi\) cho biết xác suất chuỗi bắt đầu ở từng trạng thái.

### 2.2. Ma trận chuyển trạng thái \(A\)

Phần tử:

$$
a_{ij}=P(Z_t=j\mid Z_{t-1}=i).
$$

Mỗi hàng là phân phối xác suất chuyển từ một trạng thái nguồn sang tất cả trạng thái đích:

$$
\sum_{j=1}^{K}a_{ij}=1.
$$

Với HMM đồng nhất theo thời gian (time-homogeneous), ma trận A không đổi theo t. Đây là một giả định thường dùng; có thể mở rộng sang mô hình có chuyển trạng thái phụ thuộc thời gian hoặc biến đầu vào.

### 2.3. Phân phối phát xạ \(B\)

Nếu có M loại quan sát rời rạc:

$$
b_j(v)=P(X_t=v\mid Z_t=j).
$$

Mỗi trạng thái j có một phân phối xác suất trên các ký hiệu quan sát:

$$
\sum_{v=1}^{M}b_j(v)=1.
$$

Khác với A, B mô tả trạng thái ẩn phát ra quan sát nào với xác suất bao nhiêu. Đây là phần nối trạng thái không nhìn thấy với dữ liệu thực tế.

### 2.4. Bảng tóm tắt

| Thành phần | Câu hỏi trả lời | Điều kiện chuẩn hóa |
| --- | --- | --- |
| \(\pi_i\) | Chuỗi bắt đầu ở trạng thái nào? | Tổng các phần tử bằng 1 |
| \(a_{ij}\) | Trạng thái i chuyển sang j với xác suất bao nhiêu? | Mỗi hàng A có tổng bằng 1 |
| \(b_j(v)\) | Trạng thái j phát ra quan sát v với xác suất bao nhiêu? | Mỗi hàng B có tổng bằng 1 |

## 3. Phân phối phát xạ: quan sát rời rạc và liên tục

Phân phối phát xạ phải phù hợp kiểu dữ liệu quan sát. Không phải mọi HMM đều dùng bảng xác suất rời rạc.

### 3.1. Phát xạ categorical

Nếu quan sát là một trong M ký hiệu, mỗi trạng thái có một phân phối categorical:

$$
P(X_t=v\mid Z_t=j)=b_j(v).
$$

Ví dụ trạng thái thời tiết có thể phát ra hoạt động:

| Trạng thái | Đi bộ | Mua sắm | Dọn dẹp |
| --- | ---: | ---: | ---: |
| Nắng | 0,6 | 0,3 | 0,1 |
| Mưa | 0,1 | 0,4 | 0,5 |

Mỗi hàng cộng lại bằng 1. Khi quan sát là “dọn dẹp”, xác suất phát xạ ở trạng thái mưa là 0,5; ở trạng thái nắng là 0,1.

### 3.2. Phát xạ Gaussian

Nếu quan sát là vector liên tục \(x_t\in\mathbb R^d\), một lựa chọn phổ biến là Gaussian:

$$
X_t\mid Z_t=j
\sim\mathcal N(\mu_j,\Sigma_j).
$$

Trong đó \(\mu_j\) là vector trung bình và \(\Sigma_j\) là ma trận hiệp phương sai của trạng thái j.

Ví dụ cảm biến máy móc:

- Trạng thái “bình thường” phát ra nhiệt độ và độ rung tập trung quanh một vùng giá trị.
- Trạng thái “bất thường” có thể phát ra nhiệt độ hoặc độ rung cao hơn.

Mỗi trạng thái có một mật độ xác suất; với biến liên tục, giá trị mật độ tại một điểm không phải xác suất điểm đó xảy ra. Xác suất được tính trên một khoảng hoặc miền.

### 3.3. Các lựa chọn phát xạ khác

- Gaussian mixture: một trạng thái có thể tạo dữ liệu từ hỗn hợp nhiều phân phối Gaussian.
- Poisson: phù hợp với số đếm trong một khoảng thời gian khi giả định phân phối phù hợp.
- Bernoulli: phù hợp với quan sát nhị phân.
- Categorical: phù hợp với ký hiệu hoặc nhóm rời rạc.

Chọn phát xạ theo bản chất dữ liệu và kiểm tra giả định. Ví dụ, Gaussian có thể không phù hợp với biến đếm không âm có phân phối lệch mạnh.

### 3.4. Phát xạ có điều kiện không đồng nghĩa quan sát độc lập vô điều kiện

Các quan sát thường có tương quan theo thời gian vì trạng thái ẩn có tính liên tục. HMM chỉ giả định chúng độc lập có điều kiện khi đã biết toàn bộ trạng thái liên quan. Không nên diễn giải rằng chuỗi quan sát X tự nó độc lập theo thời gian.

## 4. Xác suất chung và xác suất chuỗi quan sát

Với một chuỗi trạng thái \(z_{1:T}\) và chuỗi quan sát \(x_{1:T}\), xác suất chung là:

$$
P(z_{1:T},x_{1:T}\mid\lambda)
=\pi_{z_1}b_{z_1}(x_1)
\prod_{t=2}^{T}
a_{z_{t-1},z_t}b_{z_t}(x_t).
$$

Công thức gồm:

1. Xác suất trạng thái đầu tiên.
2. Xác suất trạng thái đầu phát ra quan sát đầu tiên.
3. Với mỗi thời điểm tiếp theo, xác suất chuyển trạng thái nhân xác suất phát ra quan sát tương ứng.

Ta thường không biết chuỗi trạng thái ẩn. Xác suất chuỗi quan sát được tính bằng cách cộng qua tất cả chuỗi trạng thái có thể:

$$
P(x_{1:T}\mid\lambda)
=\sum_{z_{1:T}}
P(z_{1:T},x_{1:T}\mid\lambda).
$$

Với K trạng thái và T thời điểm có \(K^T\) chuỗi trạng thái. Liệt kê tất cả rồi cộng trực tiếp sẽ nhanh chóng trở nên tốn kém. Forward Algorithm tính tổng này bằng quy hoạch động.

## 5. Ví dụ HMM rời rạc

Xét hai trạng thái ẩn:

- S: trời nắng.
- R: trời mưa.

Quan sát là một trong ba hoạt động:

- W: đi bộ.
- H: mua sắm.
- C: dọn dẹp.

Phân phối ban đầu:

$$
\pi=(0,6,\ 0,4).
$$

Ma trận chuyển trạng thái:

$$
A=
\begin{bmatrix}
0,7 & 0,3\\
0,4 & 0,6
\end{bmatrix}.
$$

Mỗi hàng là trạng thái trước, mỗi cột là trạng thái sau; ví dụ từ nắng sang mưa có xác suất 0,3.

Ma trận phát xạ:

$$
B=
\begin{bmatrix}
0,6 & 0,3 & 0,1\\
0,1 & 0,4 & 0,5
\end{bmatrix}.
$$

Các cột lần lượt là W, H, C. Ví dụ \(P(C\mid R)=0,5\).

Chuỗi quan sát cần phân tích:

$$
X=(W,H,C).
$$

Ta sẽ tính xác suất chuỗi quan sát và chuỗi trạng thái có xác suất lớn nhất ở các phần sau.

## 6. Forward Algorithm: xác suất của chuỗi quan sát

Định nghĩa:

$$
\alpha_t(j)=P(x_1,\ldots,x_t,Z_t=j\mid\lambda).
$$

Đây là xác suất đồng thời quan sát phần đầu chuỗi và kết thúc tại trạng thái j ở thời điểm t.

### 6.1. Khởi tạo

$$
\alpha_1(j)=\pi_jb_j(x_1).
$$

Với quan sát đầu là W:

$$
\alpha_1(S)=0,6\times0,6=0,36,
$$

$$
\alpha_1(R)=0,4\times0,1=0,04.
$$

### 6.2. Đệ quy

Với t từ 2 đến T:

$$
\alpha_t(j)=
b_j(x_t)\sum_{i=1}^{K}
\alpha_{t-1}(i)a_{ij}.
$$

Tại thời điểm 2, quan sát H:

$$
\alpha_2(S)
=(0,36\times0,7+0,04\times0,4)\times0,3
=0,0804.
$$

$$
\alpha_2(R)
=(0,36\times0,3+0,04\times0,6)\times0,4
=0,0528.
$$

Tại thời điểm 3, quan sát C:

$$
\alpha_3(S)
=(0,0804\times0,7+0,0528\times0,4)\times0,1
=0,00774.
$$

$$
\alpha_3(R)
=(0,0804\times0,3+0,0528\times0,6)\times0,5
=0,0279.
$$

### 6.3. Kết thúc

Cộng xác suất ở tất cả trạng thái cuối:

$$
P(W,H,C\mid\lambda)
=\sum_j\alpha_3(j)
=0,00774+0,0279
=0,03564.
$$

Vậy xác suất chuỗi quan sát W, H, C theo HMM này là 0,03564.

Forward không trả về một chuỗi trạng thái duy nhất. Nó cộng xác suất của mọi chuỗi trạng thái có thể dẫn đến chuỗi quan sát đã thấy.

## 7. Backward và Forward–Backward: suy ra trạng thái tại từng thời điểm

Forward trả về xác suất chuỗi quan sát và xác suất kết hợp với trạng thái cuối. Nếu muốn biết một trạng thái cụ thể có khả năng xuất hiện ở một thời điểm giữa chuỗi hay không, ta cần dùng cả thông tin trước và sau thời điểm đó.

Định nghĩa backward variable:

$$
\beta_t(i)=P(x_{t+1},\ldots,x_T\mid Z_t=i,\lambda).
$$

Đây là xác suất phần quan sát còn lại sau thời điểm t, với điều kiện trạng thái tại t là i.

### 7.1. Khởi tạo và đệ quy

Ở thời điểm cuối:

$$
\beta_T(i)=1.
$$

Đệ quy ngược:

$$
\beta_t(i)=
\sum_{j=1}^{K}
a_{ij}b_j(x_{t+1})\beta_{t+1}(j).
$$

Với ví dụ W–H–C, tại thời điểm 2:

$$
\beta_2(S)=0,7\times0,1+0,3\times0,5=0,22,
$$

$$
\beta_2(R)=0,4\times0,1+0,6\times0,5=0,34.
$$

Tại thời điểm 1:

$$
\beta_1(S)=
0,7\times0,3\times0,22+
0,3\times0,4\times0,34=0,087,
$$

$$
\beta_1(R)=
0,4\times0,3\times0,22+
0,6\times0,4\times0,34=0,108.
$$

Ta có thể kiểm tra lại likelihood từ phía đầu:

$$
P(W,H,C)=
0,6\times0,6\times0,087+
0,4\times0,1\times0,108
=0,03564.
$$

Kết quả khớp với Forward Algorithm.

### 7.2. Xác suất hậu nghiệm của trạng thái

Forward–Backward kết hợp hai phía:

$$
\gamma_t(i)=P(Z_t=i\mid x_{1:T},\lambda)
=\frac{\alpha_t(i)\beta_t(i)}
{P(x_{1:T}\mid\lambda)}.
$$

Với ví dụ, tại thời điểm 2:

$$
\gamma_2(S)=
\frac{0,0804\times0,22}{0,03564}
\approx0,4963,
$$

$$
\gamma_2(R)=
\frac{0,0528\times0,34}{0,03564}
\approx0,5037.
$$

Sau khi đã thấy toàn bộ chuỗi W–H–C, xác suất trạng thái mưa tại thời điểm 2 nhỉnh hơn một chút. Hai xác suất cộng lại bằng 1.

### 7.3. Filtering và smoothing

- **Filtering:** \(P(Z_t\mid x_{1:t})\), suy luận trạng thái tại t chỉ từ quan sát đến hiện tại. Dùng khi hệ thống cần cập nhật trực tuyến.
- **Smoothing:** \(P(Z_t\mid x_{1:T})\), suy luận trạng thái tại t sau khi đã nhìn toàn bộ chuỗi, gồm cả quan sát tương lai. Forward–Backward thực hiện dạng suy luận này.

Smoothing có thể chính xác hơn khi phân tích dữ liệu quá khứ, nhưng không thể dùng thông tin tương lai nếu ứng dụng yêu cầu quyết định ngay tại thời điểm t.

## 8. Viterbi: tìm chuỗi trạng thái có khả năng nhất

Forward cộng xác suất của mọi chuỗi trạng thái. Một câu hỏi khác là: **chuỗi trạng thái ẩn nào có xác suất chung lớn nhất khi đã quan sát chuỗi X?**

Viterbi giải bài toán:

$$
\hat z_{1:T}
=\arg\max_{z_{1:T}}
P(z_{1:T},x_{1:T}\mid\lambda).
$$

Vì chuỗi quan sát đã cố định, chuỗi trạng thái làm cực đại xác suất chung cũng làm cực đại xác suất hậu nghiệm \(P(z_{1:T}\mid x_{1:T},\lambda)\).

### 8.1. Công thức đệ quy

Đặt:

$$
\delta_t(j)=
\max_{z_{1:t-1}}
P(z_{1:t-1},Z_t=j,x_{1:t}\mid\lambda).
$$

Khởi tạo:

$$
\delta_1(j)=\pi_jb_j(x_1).
$$

Đệ quy:

$$
\delta_t(j)=
b_j(x_t)\max_i
\left[\delta_{t-1}(i)a_{ij}\right].
$$

Lưu trạng thái trước đó đạt cực đại:

$$
\psi_t(j)=
\arg\max_i\left[\delta_{t-1}(i)a_{ij}\right].
$$

Sau thời điểm cuối, chọn trạng thái có \(\delta_T\) lớn nhất rồi lần ngược theo các con trỏ \(\psi\).

### 8.2. Tính tay trên ví dụ

Ở thời điểm 1:

$$
\delta_1(S)=0,36,\qquad
\delta_1(R)=0,04.
$$

Ở thời điểm 2, quan sát H:

$$
\delta_2(S)=
\max(0,36\times0,7,\ 0,04\times0,4)
\times0,3=0,0756,
$$

$$
\delta_2(R)=
\max(0,36\times0,3,\ 0,04\times0,6)
\times0,4=0,0432.
$$

Ở thời điểm 3, quan sát C:

$$
\delta_3(S)=
\max(0,0756\times0,7,\ 0,0432\times0,4)
\times0,1=0,005292,
$$

$$
\delta_3(R)=
\max(0,0756\times0,3,\ 0,0432\times0,6)
\times0,5=0,01296.
$$

Trạng thái cuối tốt nhất là R. Lần ngược con trỏ cho chuỗi:

$$
\boxed{S\rightarrow R\rightarrow R}.
$$

Xác suất chung của đường đi này cùng chuỗi quan sát là 0,01296.

### 8.3. Forward và Viterbi không trả lời cùng câu hỏi

Trong ví dụ:

- Forward: \(P(W,H,C\mid\lambda)=0,03564\), tổng trên mọi chuỗi trạng thái.
- Viterbi: chuỗi tốt nhất là S–R–R, có xác suất chung 0,01296.

Xác suất Forward luôn lớn hơn hoặc bằng xác suất của một đường đi cụ thể vì Forward cộng cả các đường đi còn lại. Không lấy xác suất Viterbi làm likelihood của chuỗi quan sát.

### 8.4. Chuỗi tốt nhất khác với chọn trạng thái tốt nhất riêng lẻ

Có thể chọn trạng thái có posterior lớn nhất tại từng thời điểm bằng \(\arg\max_i\gamma_t(i)\). Cách đó tối đa hóa độ đúng kỳ vọng ở từng thời điểm riêng lẻ. Viterbi tối đa hóa xác suất của toàn bộ chuỗi trạng thái, có xét tính nhất quán của các chuyển tiếp. Hai kết quả không nhất thiết giống nhau trên mọi dữ liệu.

## 9. Học tham số HMM: Baum–Welch

Đến đây ta giả sử đã biết \(\pi,A,B\). Trong thực tế, các tham số này thường chưa biết và cần học từ một hoặc nhiều chuỗi quan sát.

**Baum–Welch** là thuật toán Expectation–Maximization (EM) cho HMM. Nó lặp hai bước:

1. **E-step:** dùng Forward–Backward để tính xác suất hậu nghiệm của trạng thái và chuyển trạng thái.
2. **M-step:** cập nhật \(\pi,A,B\) bằng các kỳ vọng số lần bắt đầu, chuyển trạng thái và phát xạ.

### 9.1. Posterior của chuyển trạng thái

Xác suất hậu nghiệm chuyển từ i sang j tại thời điểm t:

$$
\xi_t(i,j)=
P(Z_t=i,Z_{t+1}=j\mid x_{1:T},\lambda).
$$

Có thể tính:

$$
\xi_t(i,j)=
\frac{
\alpha_t(i)a_{ij}b_j(x_{t+1})\beta_{t+1}(j)
}{
P(x_{1:T}\mid\lambda)
}.
$$

Trong khi \(\gamma_t(i)\) cho biết xác suất trạng thái i tại t, \(\xi_t(i,j)\) cho biết xác suất cặp chuyển i→j giữa hai thời điểm liền nhau.

### 9.2. Cập nhật tham số cho phát xạ categorical

Với một chuỗi, cập nhật phân phối ban đầu:

$$
\pi_i^{new}=\gamma_1(i).
$$

Cập nhật xác suất chuyển:

$$
a_{ij}^{new}=
\frac{\sum_{t=1}^{T-1}\xi_t(i,j)}
{\sum_{t=1}^{T-1}\gamma_t(i)}.
$$

Cập nhật xác suất phát ra ký hiệu v:

$$
b_i^{new}(v)=
\frac{\sum_{t=1}^{T}\gamma_t(i)
\mathbb 1[x_t=v]}
{\sum_{t=1}^{T}\gamma_t(i)}.
$$

Với nhiều chuỗi độc lập, cộng các kỳ vọng đếm qua các chuỗi; xác suất ban đầu được ước lượng từ trạng thái đầu của từng chuỗi.

### 9.3. Phát xạ Gaussian

Với Gaussian emission, M-step cập nhật trung bình và hiệp phương sai theo trọng số posterior \(\gamma_t(i)\). Trực giác là các quan sát được gán xác suất lớn vào trạng thái i sẽ đóng góp nhiều hơn vào thống kê của phân phối Gaussian trạng thái đó.

### 9.4. Giới hạn của Baum–Welch

- EM thường hội tụ đến cực đại cục bộ, không bảo đảm cực đại toàn cục.
- Kết quả nhạy với khởi tạo và số trạng thái.
- Có thể cần nhiều lần khởi tạo, ràng buộc hoặc prior/smoothing để tránh xác suất bằng 0.
- Likelihood trên train thường không giảm qua các vòng EM, nhưng likelihood train cao không tự bảo đảm tổng quát hóa tốt.
- Nhãn trạng thái có thể hoán đổi mà không đổi likelihood; trạng thái số 0 không tự có ý nghĩa “nắng” hay “mưa”.

## 10. Thực hành HMM rời rạc với hmmlearn

Thư viện `hmmlearn` cung cấp `CategoricalHMM` cho quan sát ký hiệu rời rạc và `GaussianHMM` cho vector liên tục. Ví dụ dưới đây minh họa cách mã hóa chuỗi ký hiệu và huấn luyện mô hình; kết quả trạng thái cần được diễn giải từ tham số phát xạ đã học.

### 10.1. Mã hóa quan sát

Ta quy ước:

- 0: đi bộ (W).
- 1: mua sắm (H).
- 2: dọn dẹp (C).

Một chuỗi quan sát phải có dạng ma trận hai chiều, một cột nếu mỗi thời điểm có một ký hiệu:

```python
import numpy as np
from hmmlearn.hmm import CategoricalHMM

# W, H, C, W, C
X = np.array([[0], [1], [2], [0], [2]], dtype=int)

model = CategoricalHMM(
    n_components=2,
    n_features=3,
    n_iter=100,
    random_state=42,
)

model.fit(X)

log_likelihood = model.score(X)
hidden_states = model.predict(X)
posterior = model.predict_proba(X)

print("Log likelihood:", log_likelihood)
print("Decoded states:", hidden_states)
print("Posterior by time:", posterior)
print("Start probabilities:", model.startprob_)
print("Transition matrix:", model.transmat_)
print("Emission probabilities:", model.emissionprob_)
```

`n_components=2` yêu cầu mô hình có hai trạng thái ẩn. `n_features=3` khai báo ba ký hiệu quan sát. `predict` giải mã chuỗi trạng thái theo thuật toán mặc định của mô hình; `predict_proba` trả posterior trạng thái theo từng thời điểm.

### 10.2. Nhiều chuỗi độc lập

Nếu có nhiều phiên hoặc nhiều chuỗi độc lập, không nên nối chúng rồi để mô hình học một chuyển tiếp giả giữa cuối chuỗi trước và đầu chuỗi sau. Có thể nối dữ liệu để lưu trữ nhưng phải truyền độ dài từng chuỗi:

```python
sequence_a = np.array([[0], [1], [2]], dtype=int)
sequence_b = np.array([[2], [2], [0], [1]], dtype=int)

X_all = np.concatenate([sequence_a, sequence_b], axis=0)
lengths = [len(sequence_a), len(sequence_b)]

model.fit(X_all, lengths=lengths)
```

Tham số `lengths` đánh dấu ranh giới giữa các chuỗi. Không coi hai phiên độc lập là một chuỗi liên tục.

### 10.3. HMM với quan sát liên tục

Nếu mỗi thời điểm là vector số đo, dùng Gaussian emission:

```python
import numpy as np
from hmmlearn.hmm import GaussianHMM

# Mỗi hàng là một thời điểm, hai cột là hai cảm biến
X_sensor = np.array([
    [20.1, 0.12],
    [20.4, 0.10],
    [21.0, 0.15],
    [28.5, 0.75],
    [29.1, 0.82],
    [28.8, 0.79],
])

gaussian_model = GaussianHMM(
    n_components=2,
    covariance_type="diag",
    n_iter=100,
    random_state=42,
)
gaussian_model.fit(X_sensor)

states = gaussian_model.predict(X_sensor)
print("Decoded states:", states)
print("Means:", gaussian_model.means_)
print("Covariances:", gaussian_model.covars_)
```

Ví dụ có rất ít quan sát nên chỉ nhằm minh họa API, không đủ để kết luận hai trạng thái có ý nghĩa ổn định. Trong ứng dụng thực tế cần đủ dữ liệu, kiểm tra hội tụ và so sánh nhiều cách khởi tạo.

## 11. Đọc và diễn giải các tham số đã học

Sau khi huấn luyện, cần kiểm tra cả ba thành phần:

- `startprob_`: phân phối trạng thái ban đầu.
- `transmat_`: xác suất chuyển giữa các trạng thái.
- `emissionprob_` (CategoricalHMM) hoặc `means_`, `covars_` (GaussianHMM): phân phối phát xạ.

Ví dụ một trạng thái có xác suất phát ra “dọn dẹp” cao, xác suất phát ra “đi bộ” thấp; ta có thể đặt tên diễn giải cho trạng thái đó sau khi xem dữ liệu. Tên trạng thái là bước diễn giải của con người, không được mô hình tự biết.

### 11.1. Nhãn trạng thái không cố định

Nếu hoán đổi tên hai trạng thái và hoán đổi tương ứng hàng/cột của A cùng các phân phối phát xạ, likelihood không thay đổi. Vì vậy không so sánh trực tiếp “state 0” giữa hai lần huấn luyện như thể đó luôn là cùng một trạng thái có ý nghĩa cố định.

Muốn đối chiếu trạng thái giữa các lần chạy, hãy ghép chúng dựa trên đặc trưng phát xạ, hành vi chuyển tiếp hoặc một quy tắc tham chiếu bên ngoài.

### 11.2. Trạng thái ẩn không tự động là nhãn thật

HMM tìm các trạng thái tiềm ẩn giúp giải thích chuỗi quan sát theo mô hình. Một trạng thái có thể là tổ hợp nhiều yếu tố không đo được, không nhất thiết trùng với một nhãn nghiệp vụ cụ thể. Nếu có nhãn tham chiếu, hãy đánh giá riêng mức độ phù hợp.

## 12. Giả định và giới hạn của HMM

### 12.1. Markov bậc một

Trạng thái tiếp theo chỉ phụ thuộc trạng thái ngay trước. Nếu chuỗi có phụ thuộc dài hạn, HMM cơ bản có thể không mô tả đủ.

### 12.2. Phát xạ độc lập có điều kiện

Khi biết trạng thái hiện tại, các quan sát được giả định độc lập có điều kiện. Nếu quan sát còn phụ thuộc mạnh vào lịch sử gần, cần mở rộng trạng thái hoặc dùng mô hình khác.

### 12.3. Thời lượng trạng thái có phân phối hình học

Với xác suất tự chuyển trạng thái \(a_{ii}\) cố định, thời gian ở lại trạng thái i trong HMM chuẩn có phân phối hình học:

$$
P(D=d)=a_{ii}^{d-1}(1-a_{ii}),
\quad d=1,2,\ldots
$$

Điều này có thể không phù hợp nếu một trạng thái thường kéo dài theo một phân phối thời lượng cụ thể. Khi cần mô hình hóa duration tường minh, có thể cân nhắc Hidden Semi-Markov Model.

### 12.4. Chuyển trạng thái đồng nhất theo thời gian

Ma trận chuyển A cố định giả định xác suất chuyển không đổi theo thời điểm. Nếu cơ chế thay đổi theo mùa, ca làm việc hoặc biến đầu vào, có thể cần mô hình chuyển trạng thái phụ thuộc thời gian.

### 12.5. Khoảng thời gian lấy mẫu

Ma trận A thường biểu diễn chuyển tiếp giữa hai bước quan sát liên tiếp. Nếu khoảng cách thời gian giữa các quan sát không đều, một bước có thể đại diện 1 phút ở bản ghi này nhưng 3 giờ ở bản ghi khác. Cần chuẩn hóa thời gian, đưa thời lượng vào mô hình hoặc dùng mô hình thời gian liên tục phù hợp.

### 12.6. Số trạng thái và phát xạ chưa chắc đúng

Chọn quá ít trạng thái có thể gộp nhiều chế độ khác nhau; chọn quá nhiều có thể tách một chế độ thành các trạng thái khó diễn giải và overfit. Có thể so sánh likelihood trên validation, AIC/BIC, độ ổn định, khả năng giải thích và hiệu năng downstream.

### 12.7. Thiếu quan sát

Không tự động mã hóa giá trị thiếu thành một ký hiệu bình thường nếu việc thiếu không phải một sự kiện quan sát có ý nghĩa. Nếu bỏ qua một quan sát, cần xác định cách mô hình xử lý khoảng trống thời gian và cơ chế thiếu dữ liệu. Nếu khả năng thiếu phụ thuộc trạng thái, bản thân cơ chế thiếu cũng có thể chứa thông tin và cần được mô hình hóa.

## 13. Độ phức tạp tính toán và ổn định số

Với T thời điểm và K trạng thái, Forward và Viterbi dùng đệ quy trên các cặp trạng thái liên tiếp:

$$
O(TK^2)
$$

cho ma trận chuyển đầy đủ. Cách liệt kê tất cả chuỗi trạng thái có độ phức tạp theo \(K^T\), nên không phù hợp khi T tăng.

### 13.1. Underflow

Xác suất của một chuỗi dài thường là tích của nhiều số nhỏ, dễ bị làm tròn về 0 trong số thực dấu phẩy động. Thực tế thường tính log-likelihood:

$$
\log P(x_{1:T}\mid\lambda).
$$

Có thể dùng log-sum-exp để tính tổng các xác suất trong miền log. Với Forward, phép cộng xác suất trở thành phép log-sum-exp; với Viterbi, phép lấy max trong miền xác suất trở thành phép max của log-score và phép nhân trở thành phép cộng.

Một số thư viện tự xử lý scaling/log-space; khi tự cài thuật toán, không nên nhân xác suất trực tiếp cho chuỗi dài mà không có biện pháp ổn định số.

## 14. Quy trình xây dựng và đánh giá HMM

1. **Xác định đơn vị chuỗi:** phiên, người dùng, thiết bị, bệnh nhân hoặc ngày; phân định rõ ranh giới từng chuỗi.
2. **Xác định trạng thái tiềm ẩn:** chọn số trạng thái K dựa trên giả thuyết và khả năng diễn giải.
3. **Chọn emission:** categorical cho ký hiệu rời rạc, Gaussian hoặc phân phối phù hợp cho số đo liên tục.
4. **Chuẩn bị dữ liệu:** mã hóa ký hiệu, chuẩn hóa biến liên tục khi cần, xử lý thiếu và thời gian không đều.
5. **Khởi tạo tham số:** thử nhiều khởi tạo hoặc prior hợp lý.
6. **Huấn luyện:** dùng Baum–Welch/EM trên các chuỗi train.
7. **Kiểm tra hội tụ:** theo dõi log-likelihood, số vòng lặp và cảnh báo hội tụ.
8. **Suy luận:** dùng Forward để tính likelihood, Forward–Backward để lấy posterior theo thời điểm, Viterbi để giải mã đường đi.
9. **Đánh giá:** so likelihood trên validation, kiểm tra trạng thái/phát xạ, độ ổn định và metric downstream nếu có nhãn.
10. **Kiểm tra giả định:** thời lượng, Markov bậc một, phân phối phát xạ và khoảng thời gian lấy mẫu.
11. **Triển khai:** phân biệt filtering trực tuyến với smoothing ngoại tuyến; theo dõi drift và nhu cầu huấn luyện lại.

### 14.1. Checklist đọc một kết quả HMM

- Mỗi hàng của A có tổng bằng 1?
- Mỗi phân phối phát xạ có được chuẩn hóa đúng?
- Phân phối ban đầu có tổng bằng 1?
- Chuỗi quan sát có được mã hóa đúng và giữ ranh giới?
- Forward likelihood có được phân biệt với Viterbi path score?
- Posterior trạng thái có được phân biệt với nhãn thật?
- Trạng thái đã được diễn giải từ emission và transition chưa?
- Kết quả có ổn định qua nhiều khởi tạo?
- Giả định thời lượng và khoảng thời gian có hợp lý?
- Validation có tách khỏi quá trình học tham số không?

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Thành phần HMM.** Với một HMM có 3 trạng thái ẩn và 4 ký hiệu quan sát, ma trận A có kích thước nào? Ma trận phát xạ categorical B có kích thước nào?

**Bài 2 — Kiểm tra phân phối.** Một hàng A là (0,2; 0,5; 0,3), còn một hàng B là (0,1; 0,2; 0,4; 0,3). Hai hàng này có phải phân phối xác suất hợp lệ không? Vì sao?

**Bài 3 — Phát xạ.** Nếu \(P(C\mid S)=0,1\) và \(P(C\mid R)=0,5\), quan sát C ủng hộ trạng thái nào hơn theo emission likelihood? Điều này có đủ để kết luận trạng thái thật là gì không?

**Bài 4 — Forward.** Với ví dụ W–H–C, \(\alpha_3(S)=0,00774\), \(\alpha_3(R)=0,0279\). Tính likelihood của chuỗi quan sát.

**Bài 5 — Backward.** Trong ví dụ, \(\beta_2(S)=0,22\) và \(\beta_2(R)=0,34\). Dùng \(\alpha_2\) và likelihood để tính posterior của hai trạng thái tại thời điểm 2.

**Bài 6 — Viterbi.** Với các giá trị \(\delta_3(S)=0,005292\) và \(\delta_3(R)=0,01296\), trạng thái cuối tốt nhất là gì? Lần ngược backpointer cho chuỗi nào?

**Bài 7 — Phân biệt mục tiêu.** Forward và Viterbi khác nhau ở phép toán tổng hợp nào? Vì sao Viterbi score không phải likelihood của chuỗi quan sát?

**Bài 8 — Học tham số.** Baum–Welch dùng hai bước nào? Vì sao kết quả có thể phụ thuộc khởi tạo?

**Bài 9 — Giới hạn mô hình.** Một thiết bị thường ở trạng thái “làm nóng” đúng khoảng 10 phút, không phải thời lượng hình học. HMM chuẩn có thể gặp vấn đề gì? Đề xuất một mô hình phù hợp hơn.

### Tự đối chiếu đáp án

1. A có kích thước \(3\times3\); B có kích thước \(3\times4\) nếu mỗi hàng tương ứng một trạng thái và mỗi cột một ký hiệu quan sát.
2. Cả hai hàng đều hợp lệ: hàng A có tổng \(0,2+0,5+0,3=1\); hàng B có tổng \(0,1+0,2+0,4+0,3=1\). Mỗi phần tử không âm và tổng xác suất bằng 1.
3. Quan sát C có likelihood phát xạ cao hơn ở R (0,5 so với 0,1), nên ủng hộ R hơn. Nhưng posterior còn phụ thuộc xác suất trạng thái trước đó, chuyển trạng thái và toàn bộ chuỗi quan sát.
4. \(P(W,H,C)=0,00774+0,0279=0,03564\).
5. \(\gamma_2(S)=0,0804\times0,22/0,03564\approx0,4963\); \(\gamma_2(R)=0,0528\times0,34/0,03564\approx0,5037\).
6. Trạng thái cuối là R vì 0,01296 lớn hơn 0,005292. Backpointer cho chuỗi S→R→R.
7. Forward cộng xác suất của tất cả đường đi; Viterbi lấy đường đi có xác suất lớn nhất. Viterbi chỉ giữ một đường, không cộng các đường còn lại nên score của nó không phải tổng xác suất quan sát.
8. E-step dùng Forward–Backward để tính posterior trạng thái/chuyển tiếp; M-step cập nhật \(\pi,A,B\). EM có thể hội tụ vào các cực đại cục bộ khác nhau từ những khởi tạo khác nhau.
9. HMM chuẩn có thời lượng ở trạng thái theo phân phối hình học do xác suất tự chuyển cố định. Có thể dùng Hidden Semi-Markov Model để mô hình hóa duration tường minh.

## Ghi nhớ

HMM mô tả chuỗi bằng trạng thái ẩn \(Z_t\) và quan sát \(X_t\). Ba thành phần là phân phối ban đầu \(\pi\), ma trận chuyển trạng thái A và phân phối phát xạ B. Forward cộng xác suất của mọi chuỗi trạng thái để tính likelihood quan sát; Backward kết hợp với Forward để suy ra posterior trạng thái theo thời điểm; Viterbi tìm một đường đi trạng thái có xác suất chung lớn nhất. Baum–Welch dùng EM để học tham số từ chuỗi quan sát. Chất lượng HMM phụ thuộc lựa chọn emission, số trạng thái, cách lấy mẫu thời gian và mức phù hợp của các giả định Markov, độc lập có điều kiện và thời lượng trạng thái.
