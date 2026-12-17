# Phân biệt tối ưu lồi và không lồi trong mạng nơ-ron

Trong module **AI_DEEP_LEARNING**, ta cần thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm. Muốn đọc đúng đường cong huấn luyện, lý giải vì sao hai lần chạy có thể cho nghiệm khác nhau và đánh giá giới hạn của thuật toán tối ưu, trước hết phải phân biệt **bài toán tối ưu lồi (convex)** với **bài toán tối ưu không lồi (non-convex)**.

Khác biệt quan trọng nhất liên quan đến **đảm bảo về nghiệm**: với một hàm mục tiêu lồi trên miền khả thi lồi, mọi cực tiểu địa phương đều là cực tiểu toàn cục. Trong mạng nơ-ron nhiều tầng, mục tiêu theo **toàn bộ tham số học được** thường không lồi; thuật toán có thể gặp điểm yên ngựa, vùng phẳng hoặc cực tiểu địa phương, và việc gradient nhỏ không đủ chứng minh đã tìm được nghiệm toàn cục.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phát biểu điều kiện lồi của tập hợp và hàm số; phân biệt lồi, lồi nghiêm ngặt, lồi mạnh và không lồi.
2. Xác định **biến đang được tối ưu** trước khi kết luận một loss lồi hay không lồi.
3. Chứng minh bình phương tối thiểu và hồi quy logistic tuyến tính là các ví dụ tối ưu lồi theo tham số tương ứng.
4. Chỉ ra một mạng có hai lớp tuyến tính vẫn có hàm mất mát **không lồi theo cặp trọng số**, dù loss đầu ra là bình phương sai số.
5. Phân biệt nghiệm toàn cục, nghiệm địa phương và điểm yên ngựa bằng gradient và Hessian khi có thể dùng.
6. Diễn giải ý nghĩa và giới hạn của gradient descent, SGD, momentum và Adam trong huấn luyện deep learning.
7. Thiết kế thí nghiệm so sánh ảnh hưởng của khởi tạo, loss, độ ổn định và khả năng tổng quát hóa mà không nhầm tính lồi với năng lực biểu diễn của mô hình.

## 2. Tối ưu điều gì trong học sâu?

Cho bộ dữ liệu huấn luyện `\mathcal D=\{(x_i,y_i)\}_{i=1}^n`, mô hình `f_\theta` với vector tham số `\theta`, hàm mất mát từng mẫu `\ell` và hàm điều chuẩn `\Omega`. Một bài toán huấn luyện phổ biến là:

\[
\min_{\theta\in\Theta} F(\theta)
=\frac1n\sum_{i=1}^n \ell(f_\theta(x_i),y_i)
+\lambda\Omega(\theta).
\]

Trong đó:

- `\theta` gồm các trọng số và bias mà thuật toán thực sự cập nhật.
- `\Theta` là miền giá trị tham số được phép nhận; nếu không có ràng buộc thường lấy `\mathbb R^p`.
- `f_\theta(x_i)` là dự đoán từ dữ liệu, còn `\ell` đo độ sai lệch so với nhãn hoặc mục tiêu.
- `\Omega(\theta)` có thể là phạt L2, L1 hoặc một điều chuẩn khác; `\lambda\ge 0` kiểm soát mức phạt.

**Tính lồi phải được xét đối với `\theta` và trên miền `\Theta`.** Một hàm mất mát có thể lồi theo **dự đoán/logit** nhưng hàm hợp `\ell(f_\theta(x),y)` vẫn không lồi theo **trọng số mạng**. Cần nói rõ đang xét loss từng mẫu, loss toàn bộ dữ liệu, hay loss đã cộng điều chuẩn; ba hàm này không nhất thiết có cùng tính chất.

Trong SGD hoặc Adam, mini-batch tại một bước thường chỉ tạo **ước lượng gradient** của mục tiêu huấn luyện. Việc thay đổi mini-batch làm đường tối ưu có nhiễu; nó không tự động biến một hàm lồi thành không lồi, hoặc ngược lại.

## 3. Tối ưu lồi: định nghĩa và hệ quả

### 3.1. Tập lồi và hàm lồi

Một tập `C\subseteq\mathbb R^p` là **lồi** nếu đoạn thẳng nối mọi hai điểm trong tập vẫn nằm trong tập:

\[
\theta_1,\theta_2\in C,\ t\in[0,1]
\quad\Longrightarrow\quad
t\theta_1+(1-t)\theta_2\in C.
\]

Ví dụ `\mathbb R^p`, hình cầu đặc và nửa không gian là tập lồi; tập gồm hai đĩa tách rời không lồi.

Một hàm `F:C\to\mathbb R` được gọi là **lồi** nếu với mọi `\theta_1,\theta_2\in C` và `t\in[0,1]`:

\[
F(t\theta_1+(1-t)\theta_2)
\le tF(\theta_1)+(1-t)F(\theta_2).
\]

Nói bằng hình học, đoạn dây cung nối hai điểm trên đồ thị nằm **không thấp hơn** giá trị hàm tại điểm nội suy. Nếu tồn tại một cặp điểm và một `t` vi phạm bất đẳng thức trên, hàm **không lồi** trên miền đang xét.

- **Lồi nghiêm ngặt (strictly convex):** bất đẳng thức là nghiêm ngặt với hai điểm phân biệt và `0<t<1`. Nếu nghiệm tối ưu tồn tại thì không thể có hai nghiệm toàn cục khác nhau.
- **Lồi mạnh (strongly convex) với `\mu>0`:** trên miền lồi, `F(\theta)-\frac{\mu}{2}\|\theta\|_2^2` là hàm lồi. Khi nghiệm tối ưu tồn tại thì nghiệm là duy nhất; trong nhiều bài toán trơn, tính lồi mạnh còn cho tốc độ hội tụ tốt hơn.
- **Không lồi:** không đáp ứng định nghĩa lồi trên miền được xét. Không có nghĩa là mọi điểm cực tiểu địa phương đều xấu hoặc luôn có vô số cực tiểu.

Ví dụ một chiều:

\[
F_1(w)=(w-2)^2,\qquad
F_2(w)=(w^2-1)^2.
\]

Hàm `F_1` lồi mạnh, có cực tiểu toàn cục duy nhất tại `w=2`. Hàm `F_2` không lồi trên `\mathbb R`; có hai nghiệm toàn cục `w=-1` và `w=1`, đều cho loss bằng 0. Giữa hai nghiệm, `w=0` có đạo hàm bằng 0 nhưng không phải cực tiểu.

### 3.2. Vì sao cực tiểu địa phương của hàm lồi là toàn cục?

Gọi `\theta_*` là một cực tiểu địa phương của hàm lồi `F` trên tập lồi `C`. Giả sử tồn tại `\theta'` sao cho `F(\theta')<F(\theta_*)`. Với `t>0` đủ nhỏ, điểm `\theta_t=(1-t)\theta_*+t\theta'` nằm gần `\theta_*` và thuộc `C`. Tính lồi cho:

\[
F(\theta_t)
\le(1-t)F(\theta_*)+tF(\theta')
<F(\theta_*),
\]

mâu thuẫn với tính cực tiểu địa phương. Vì vậy không tồn tại điểm có giá trị thấp hơn `F(\theta_*)` ở nơi khác trên miền khả thi.

**Lưu ý:** kết luận trên không bảo đảm thuật toán bất kỳ sẽ hội tụ, không bảo đảm luôn có nghiệm (nếu hàm không đạt infimum), và không bảo đảm nghiệm là duy nhất nếu hàm chỉ lồi mà không lồi nghiêm ngặt.

### 3.3. Kiểm tra bằng đạo hàm và Hessian

Với hàm khả vi và lồi trên miền lồi, điều kiện tiếp tuyến bậc nhất là:

\[
F(v)\ge F(u)+\nabla F(u)^\mathsf T(v-u)
\qquad\text{với mọi }u,v.
\]

Nếu `F` khả vi hai lần trên **miền mở lồi**, tính lồi tương đương Hessian **nửa xác định dương** tại mọi điểm trong miền:

\[
z^\mathsf T\nabla^2F(\theta)z\ge0
\qquad\forall z,\theta.
\]

Hessian nửa xác định dương nghĩa là mọi trị riêng đều không âm (trong tính toán số, phải chấp nhận sai số làm tròn nhỏ). Nếu tìm được **một điểm** mà Hessian có trị riêng âm, hàm không lồi trên miền mở lồi chứa điểm đó. Ngược lại, Hessian nửa xác định dương **chỉ tại một điểm** không đủ chứng minh hàm lồi trên toàn miền.

Với bài toán **không ràng buộc**, khả vi tại nghiệm nội `\theta_*`, điều kiện `\nabla F(\theta_*)=0` là cần thiết cho cực tiểu. Nếu `F` lồi, đây cũng là điều kiện đủ để `\theta_*` tối ưu toàn cục. Nếu tối ưu có **ràng buộc**, nghiệm trên biên có thể có gradient khác 0; phải xét hướng khả thi hoặc điều kiện tối ưu có ràng buộc.

Không phải hàm lồi nào cũng trơn: `F(w)=|w|` là hàm lồi nhưng không có đạo hàm tại `w=0`. Khi đó dùng **dưới vi phân (subgradient)**; với bài toán lồi không ràng buộc, `0\in\partial F(\theta_*)` là điều kiện tối ưu toàn cục.

## 4. Hai bài toán lồi làm mốc so sánh

### 4.1. Bình phương tối thiểu tuyến tính

Mô hình dự đoán `\hat y=Xw`, với `X\in\mathbb R^{n\times d}` cố định, `w\in\mathbb R^d` là tham số học. Hàm mục tiêu:

\[
F(w)=\frac{1}{2n}\|Xw-y\|_2^2.
\]

Gradient và Hessian:

\[
\nabla F(w)=\frac1n X^\mathsf T(Xw-y),\qquad
\nabla^2F(w)=\frac1nX^\mathsf TX.
\]

Với mọi `z`, ta có `z^\mathsf T X^\mathsf TXz=\|Xz\|_2^2\ge0`; vì vậy Hessian nửa xác định dương và `F` **lồi theo `w`**. Nếu `X` có hạng cột đầy đủ, Hessian xác định dương và nghiệm bình phương tối thiểu là duy nhất. Nếu `X` thiếu hạng, có thể có nhiều nghiệm tham số cho cùng dự đoán tối ưu.

Thêm phạt L2 cho toàn bộ `w`:

\[
F_\lambda(w)=\frac{1}{2n}\|Xw-y\|_2^2+
\frac{\lambda}{2}\|w\|_2^2,\qquad \lambda>0,
\]

thì `\nabla^2F_\lambda(w)=X^\mathsf TX/n+\lambda I` xác định dương, nên hàm lồi mạnh và có nghiệm duy nhất. Nếu mô hình có bias nhưng **không phạt bias**, phải kiểm tra riêng để kết luận có lồi mạnh theo toàn bộ vector tham số hay không.

### 4.2. Phân loại logistic với đặc trưng cố định

Cho `y_i\in\{0,1\}` và `z_i=x_i^\mathsf Tw`. Xác suất lớp 1 là `p_i=\sigma(z_i)=1/(1+e^{-z_i})`. Negative log-likelihood một mẫu có thể viết:

\[
\ell_i(w)=\log(1+e^{z_i})-y_i z_i.
\]

Đạo hàm bậc hai theo `w` là:

\[
\nabla^2\ell_i(w)=p_i(1-p_i)x_ix_i^\mathsf T.
\]

Vì `p_i(1-p_i)\ge0`, Hessian nửa xác định dương; tổng hoặc trung bình các mẫu cũng nửa xác định dương. Do vậy **hồi quy logistic với logit affine theo tham số, dữ liệu và nhãn cố định, cùng binary cross-entropy** là bài toán lồi theo trọng số. Hồi quy softmax đa lớp với logit affine cũng có negative log-likelihood lồi theo các trọng số tuyến tính.

Điều này **không** khẳng định mọi mô hình dùng sigmoid hoặc cross-entropy đều lồi. Nếu `z_i=f_\theta(x_i)` do mạng nhiều tầng sinh ra, `z_i` thường là hàm phi tuyến theo `\theta`. Tính lồi của cross-entropy **theo logit `z`** không được bảo toàn khi thay `z=f_\theta(x)` tùy ý.

Một số hàm loss thường gặp và miền xét:

| Hàm hoặc mô hình | Biến đang tối ưu | Nhận xét |
|---|---|---|
| `(w-2)^2` | `w\in\mathbb R` | Lồi mạnh |
| `\|Xw-y\|_2^2`, `X` cố định | `w` | Lồi; chưa chắc nghiệm duy nhất |
| Binary cross-entropy trên logit `z` | `z` | Lồi theo `z` |
| Hồi quy logistic với `z=Xw+b` | `(w,b)` | Lồi theo các tham số tuyến tính |
| Binary cross-entropy sau MLP | Tất cả trọng số và bias MLP | Nói chung không lồi |
| Loss bình phương của mạng hai tầng `\hat y=abx` | Cặp `(a,b)` | Nói chung không lồi |

## 5. Tối ưu không lồi: ngay cả mạng tuyến tính sâu cũng gặp

Xét một mẫu `x=1` có nhãn mục tiêu `y=1`. Mô hình **một tầng** chỉ có một trọng số `w`, dự đoán `\hat y=w`, với loss:

\[
F_{\mathrm{một\ tầng}}(w)=(w-1)^2.
\]

Đây là bài toán lồi, có nghiệm duy nhất `w=1`.

Bây giờ viết cùng một dự đoán thành **hai tầng tuyến tính** với hai trọng số `a,b` và không có bias:

\[
\hat y=b(ax)=ab,\qquad
F_{\mathrm{hai\ tầng}}(a,b)=(ab-1)^2.
\]

Hai cách tham số hóa đều có thể biểu diễn mọi giá trị dự đoán thực tại `x=1`, nhưng loss thứ hai **không lồi theo cặp tham số `(a,b)`**. Việc ghép hai trọng số tạo phép nhân `ab`, tức một quan hệ không affine theo tham số.

### 5.1. Gradient và Hessian của ví dụ hai tầng

Đặt `e=ab-1`. Khi đó:

\[
\nabla F_{\mathrm{hai\ tầng}}(a,b)
=
\begin{bmatrix}2(ab-1)b\\2(ab-1)a\end{bmatrix}.
\]

Hessian là:

\[
\nabla^2 F_{\mathrm{hai\ tầng}}(a,b)=
\begin{bmatrix}
2b^2&4ab-2\\
4ab-2&2a^2
\end{bmatrix}.
\]

Tại `(a,b)=(0,0)`:

\[
F(0,0)=1,\qquad \nabla F(0,0)=0,\qquad
\nabla^2F(0,0)=
\begin{bmatrix}0&-2\\-2&0\end{bmatrix}.
\]

Hessian có hai trị riêng `-2` và `2`, nên **không** nửa xác định dương. Đây là bằng chứng hàm mục tiêu không lồi.

Điểm `(0,0)` là **điểm yên ngựa (saddle point)**, không phải cực tiểu địa phương:

- Đi theo `a=b=t` nhỏ, `F(t,t)=(t^2-1)^2<1` khi `0<|t|<\sqrt2`: có hướng làm loss **giảm**.
- Đi theo `a=t,b=-t`, `F(t,-t)=(1+t^2)^2>1` khi `t\ne0`: có hướng làm loss **tăng**.

Tất cả các cặp `(a,b)` thỏa `ab=1` đều là **nghiệm toàn cục** với loss bằng 0, chẳng hạn `(1,1)`, `(2,0.5)` và `(-1,-1)`. Mô hình này minh họa cả nghiệm không duy nhất lẫn điểm dừng không tối ưu.

**Giới hạn của ví dụ:** gradient descent bắt đầu *chính xác* tại `(0,0)` sẽ đứng yên vì cả hai đạo hàm bằng 0; điều đó không có nghĩa khởi tạo ngẫu nhiên thông thường luôn mắc kẹt tại điểm này. Trên thực tế, hành vi còn phụ thuộc khởi tạo, độ lớn bước học, dữ liệu và cấu trúc mạng.

### 5.2. Vì sao mạng nhiều tầng thường không lồi?

Với mạng nơ-ron nhiều tầng:

\[
h_1=\phi(W_1x+b_1),\qquad
h_2=\phi(W_2h_1+b_2),\qquad
\hat y=W_3h_2+b_3,
\]

các trọng số xuất hiện trong những phép **hợp thành**; đầu ra nói chung không affine theo tất cả các tham số cùng lúc. Phi tuyến như ReLU, tanh và GELU tăng năng lực biểu diễn nhưng làm hình dạng hàm mục tiêu phức tạp hơn. Mạng tuyến tính sâu ở ví dụ trên cho thấy ngay cả khi **bỏ** phi tuyến, việc phân tích trọng số thành tích nhiều ma trận vẫn có thể tạo không lồi theo từng ma trận.

Các nguyên nhân hoặc đặc trưng thường gặp:

- **Tương tác giữa các tầng:** thay `W_1` có thể làm thay đổi gradient đối với `W_2` và các tầng sau.
- **Đối xứng tham số:** đổi thứ tự các neuron ẩn cùng với các kết nối tương ứng có thể giữ nguyên hàm dự đoán; vì vậy một nghiệm chức năng có thể có nhiều cách biểu diễn bằng tham số.
- **Đối xứng co giãn trong một số mạng ReLU:** khi `c>0`, `\mathrm{ReLU}(cz)=c\mathrm{ReLU}(z)`. Co giãn trọng số một tầng và bù bằng tầng sau có thể bảo toàn dự đoán nếu cấu trúc cho phép; điều chuẩn tham số có thể phá vỡ sự tương đương này.
- **Các vùng phẳng và điểm yên ngựa:** gradient nhỏ không phải luôn là tín hiệu “đã tìm được nghiệm tốt”.
- **Hàm kích hoạt không trơn:** ReLU không có đạo hàm cổ điển tại 0; do đó tiêu chí Hessian phải dùng thận trọng ở các điểm không khả vi.

Không nên kết luận “hàm không lồi thì luôn có cực tiểu địa phương xấu”. Có những lớp bài toán không lồi được nghiên cứu với cấu trúc đặc biệt, và nhiều mô hình thực nghiệm đạt nghiệm có loss huấn luyện rất thấp. Tuy nhiên, **không có bảo đảm toàn cục tổng quát** chỉ từ việc dùng gradient descent hoặc Adam.

## 6. Phân biệt cực tiểu toàn cục, cực tiểu địa phương và điểm yên ngựa

Với hàm `F` trên miền `\Theta`:

- **Cực tiểu toàn cục:** `F(\theta_*)\le F(\theta)` với mọi `\theta\in\Theta`.
- **Cực tiểu địa phương:** tồn tại một lân cận của `\theta_*` sao cho trong lân cận đó không có điểm nào có giá trị thấp hơn.
- **Điểm dừng:** với hàm khả vi không ràng buộc, `\nabla F(\theta_*)=0`.
- **Điểm yên ngựa:** theo nghĩa hình học trong bài này, một điểm dừng có hướng tăng và hướng giảm loss ở lân cận; `(0,0)` của `(ab-1)^2` là ví dụ.

| Tính chất | Bài toán lồi | Bài toán không lồi |
|---|---|---|
| Cực tiểu địa phương | Luôn là cực tiểu toàn cục (trên miền lồi) | Có thể là toàn cục hoặc kém toàn cục |
| Gradient bằng 0 ở điểm khả vi, không ràng buộc | Đủ để kết luận cực tiểu toàn cục | Chỉ biết là điểm dừng; chưa biết loại |
| Hessian nửa xác định dương tại mọi điểm của miền mở lồi khi khả vi hai lần | Là tiêu chí tương đương tính lồi | Không được bảo đảm |
| Khởi tạo khác nhau | Không loại bỏ bảo đảm về loại nghiệm tối ưu đạt được | Có thể dẫn đến quỹ đạo hoặc nghiệm khác nhau |
| Thuật toán gradient/SGD | Có lý thuyết hội tụ dưới giả thiết thích hợp | Thường có bảo đảm đến gần điểm dừng dưới giả thiết thích hợp, không tự bảo đảm cực tiểu toàn cục |
| Đánh giá chất lượng dự đoán ngoài dữ liệu huấn luyện | Vẫn cần tập validation/test | Vẫn cần tập validation/test |

**Hessian tại điểm dừng:** Hessian có trị riêng âm và dương là bằng chứng điểm dừng dạng yên ngựa cho hàm đủ trơn. Hessian xác định dương tại một điểm dừng là điều kiện đủ để có cực tiểu địa phương nghiêm ngặt. Hessian chỉ nửa xác định dương tại một điểm chưa đủ kết luận; cần khảo sát thêm các bậc cao hoặc vùng lân cận.

Một vấn đề tối ưu có nghiệm toàn cục tốt chưa chắc tổng quát hóa tốt. **Tối ưu hóa** hỏi tìm được loss huấn luyện nhỏ đến đâu; **tổng quát hóa** hỏi mô hình hoạt động ra sao trên dữ liệu chưa thấy. Đó là hai câu hỏi cần đánh giá riêng.

## 7. Điều này thay đổi cách huấn luyện mạng nơ-ron ra sao?

### 7.1. Gradient descent và ý nghĩa bảo đảm

Bước cập nhật gradient descent:

\[
\theta_{k+1}=\theta_k-\eta\nabla F(\theta_k),
\]

với `\eta>0` là learning rate.

Với `F` **lồi, khả vi, gradient Lipschitz** (thường gọi là `L`-smooth), có nghiệm đạt được và lựa chọn bước học thích hợp, gradient descent có các bảo đảm về giảm giá trị mục tiêu và tiến đến giá trị tối ưu; tốc độ giảm khoảng cách giá trị mục tiêu có thể ở mức `O(1/k)` trong thiết lập tiêu chuẩn. Nếu hàm còn **lồi mạnh**, có thể đạt tốc độ hội tụ tuyến tính theo vòng lặp dưới giả thiết thích hợp.

Với mục tiêu **không lồi**, ngay cả khi `F` trơn, bị chặn dưới và learning rate phù hợp, dạng bảo đảm phổ biến chỉ nói rằng thuật toán đi đến vùng có **chuẩn gradient nhỏ**, chẳng hạn `\min_{0\le j<k}\|\nabla F(\theta_j)\|_2^2` giảm khi số bước tăng trong các điều kiện tiêu chuẩn. Gradient nhỏ có thể tương ứng với cực tiểu tốt, cực tiểu kém hoặc điểm yên ngựa. Kết quả lý thuyết cho một lớp bài toán không thể được suy rộng tự động sang mọi mạng nơ-ron.

### 7.2. SGD, momentum và Adam

SGD dùng gradient một mẫu hoặc mini-batch `\mathcal B_k`:

\[
\theta_{k+1}
=\theta_k-\eta_k\nabla F_{\mathcal B_k}(\theta_k).
\]

Nếu mini-batch được lấy mẫu phù hợp, gradient mini-batch là ước lượng không chệch của gradient dữ liệu huấn luyện (xét phần loss và cách chuẩn hóa nhất quán). Nhiễu do lấy mẫu có thể giúp quỹ đạo di chuyển khỏi một số vùng phẳng hoặc điểm yên ngựa, nhưng không bảo đảm tìm nghiệm toàn cục.

Momentum tích lũy hướng từ các gradient trước đó, có thể giảm dao động ở một số hướng. Adam điều chỉnh bước học theo thống kê mô-men bậc nhất và bậc hai của gradient. Các thuật toán này **thay đổi cách tìm nghiệm**, không biến một hàm không lồi thành hàm lồi theo định nghĩa.

Phạt L2 bổ sung một hàm lồi vào mục tiêu; tuy nhiên, **cộng một điều chuẩn lồi không tự động làm toàn bộ loss mạng nơ-ron trở thành lồi**. Gradient clipping, learning-rate scheduler, batch normalization, dropout và cách khởi tạo có thể ảnh hưởng hành vi huấn luyện; cần mô tả đúng thành phần nào làm thay đổi mục tiêu, thành phần nào thay đổi thuật toán hoặc chế độ huấn luyện.

### 7.3. Một số khác biệt thực nghiệm quan trọng

| Quan sát | Giải thích cần xem xét | Kiểm tra phù hợp |
|---|---|---|
| Loss dao động, có thể tăng ở một số bước | Gradient mini-batch nhiễu, learning rate lớn, mục tiêu thay đổi qua augmentation/dropout | So sánh loss toàn tập tại các mốc, learning rate và chuẩn gradient |
| Hai seed tạo loss cuối khác nhau | Khởi tạo, thứ tự mini-batch, dropout hoặc các nguồn ngẫu nhiên khác | Chạy lặp lại nhiều seed với cùng cấu hình |
| Loss huấn luyện thấp nhưng validation kém | Overfitting hoặc dữ liệu train/validation khác phân phối | Theo dõi metric trên tập validation/test tách biệt |
| Gradient gần 0 nhưng loss chưa thấp | Điểm yên ngựa, cực tiểu địa phương, saturation, vùng phẳng hoặc vấn đề số học | Xem histogram gradient, quỹ đạo loss, khởi tạo khác |
| MLP tốt hơn hồi quy logistic trên tác vụ phi tuyến | Có thể do **khả năng biểu diễn** tốt hơn | Kiểm soát tập dữ liệu, ngân sách huấn luyện và đánh giá ngoài mẫu |

Chỉ nhìn một loss curve không đủ để kết luận “đã mắc cực tiểu địa phương”: một vùng gần như phẳng cũng có thể khiến tối ưu chậm, và nhiễu số học hoặc điều kiện learning rate có thể tạo biểu hiện tương tự.

## 8. Thực hành: cùng bài toán dự đoán, hai cách tham số hóa

Thí nghiệm dưới đây so sánh `F_1(w)=(w-1)^2` và `F_2(a,b)=(ab-1)^2` với cùng một mẫu `x=y=1`, dùng NumPy. Hai mô hình có thể biểu diễn cùng tập giá trị dự đoán tại điểm dữ liệu này, nên khác biệt dễ quan sát nằm ở **không gian tham số và bề mặt tối ưu**.

### 8.1. Mã thực hành

```python
import numpy as np

def convex_loss(w):
    return (w - 1.0) ** 2

def factored_loss(a, b):
    return (a * b - 1.0) ** 2

def train_one_weight(w0, lr=0.1, steps=100):
    w = float(w0)
    history = []
    for _ in range(steps):
        history.append(convex_loss(w))
        grad_w = 2.0 * (w - 1.0)
        w -= lr * grad_w
    return w, np.array(history)

def train_two_weights(a0, b0, lr=0.1, steps=100):
    a, b = float(a0), float(b0)
    history = []
    for _ in range(steps):
        history.append(factored_loss(a, b))
        error = a * b - 1.0
        grad_a = 2.0 * error * b
        grad_b = 2.0 * error * a

        # Cập nhật đồng thời từ cùng trạng thái cũ.
        a_new = a - lr * grad_a
        b_new = b - lr * grad_b
        a, b = a_new, b_new
    return (a, b), np.array(history)

def hessian_two_weights(a, b):
    return np.array([
        [2.0 * b * b, 4.0 * a * b - 2.0],
        [4.0 * a * b - 2.0, 2.0 * a * a],
    ])

w, hist = train_one_weight(w0=0.0)
print("Một trọng số:", "w =", w, "loss =", convex_loss(w))

initializations = [(0.0, 0.0), (0.5, 0.5),
                   (-0.5, -0.5), (2.0, -0.5)]

for a0, b0 in initializations:
    (a, b), hist2 = train_two_weights(a0, b0)
    print(
        f"Khởi tạo ({a0:4.1f}, {b0:4.1f}): "
        f"({a:8.4f}, {b:8.4f}), "
        f"dự đoán={a*b:8.4f}, loss={factored_loss(a,b):.8f}"
    )

eigenvalues = np.linalg.eigvalsh(hessian_two_weights(0.0, 0.0))
print("Trị riêng Hessian tại (0,0):", eigenvalues)

assert np.allclose(eigenvalues, [-2.0, 2.0])
assert train_two_weights(0.0, 0.0)[0] == (0.0, 0.0)
assert convex_loss(train_one_weight(0.0)[0]) < 1e-10
```

Không cần ghi nhớ loss cuối chính xác của mọi khởi tạo: mục tiêu là **so sánh quỹ đạo**, kiểm tra điểm dừng và nhận biết sự khác biệt giữa tham số với dự đoán. Với khởi tạo `(0,0)`, mô hình hai trọng số giữ nguyên loss bằng 1 qua tất cả bước gradient descent lý tưởng; trong khi mô hình một trọng số từ `w=0` đi về `w=1` với learning rate trong ví dụ.

**Thử mở rộng:** vẽ `history` của từng khởi tạo, sau đó thay learning rate từ `0.1` thành `0.01` và `0.5`. Nếu thấy dao động hoặc không hội tụ, trước hết kiểm tra **bước học**; một hành vi không ổn định không tự nó chứng minh hàm mục tiêu không lồi.

### 8.2. Một so sánh thực tế khác: phân loại tuyến tính và MLP

Dùng tập dữ liệu XOR/XNOR nhỏ: bốn đầu vào `(-1,-1),(-1,1),(1,-1),(1,1)` với nhãn `1,0,0,1`. Không có đường thẳng phân tách hoàn hảo hai lớp trên bốn điểm; do đó hồi quy logistic với logit affine không thể đưa tất cả bốn mẫu về phía dự đoán đúng với biên phân loại dương. MLP có tầng ẩn phi tuyến có thể biểu diễn ranh giới phức tạp hơn.

Nếu triển khai:

1. Giữ nguyên bốn điểm, nhãn, cách đo accuracy, binary cross-entropy trên logit và số bước huấn luyện được báo cáo.
2. Huấn luyện mô hình `z=w^\mathsf Tx+b` và mô hình `z=W_2\tanh(W_1x+b_1)+b_2` với cùng dữ liệu.
3. Lặp lại MLP qua nhiều seed, lưu loss và accuracy từng lần; mô hình logistic là một đường cơ sở lồi theo tham số.
4. Diễn giải rõ: nếu MLP phù hợp dữ liệu tốt hơn, điều này phản ánh **khác biệt năng lực biểu diễn**; nó không chứng minh một phương pháp tối ưu không lồi tốt hơn một phương pháp tối ưu lồi.

Tập dữ liệu chỉ có bốn điểm nhằm minh họa, **không đủ** để kết luận khả năng tổng quát hóa. Khi đánh giá ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị trong thực tế, cần chia dữ liệu thích hợp, tránh rò rỉ thông tin và báo cáo metric ngoài tập huấn luyện.

## 9. Thiết kế thực nghiệm để kết luận đúng

Đối với mô hình deep learning không lồi, nên lưu cả những thông tin sau:

| Nhóm thông tin | Cần ghi nhận | Vì sao |
|---|---|---|
| Bài toán | Loại dữ liệu, tập train/validation/test, cách chia và metric | Biết mô hình có giải đúng tác vụ và tổng quát hóa hay không |
| Kiến trúc | Số tầng, kích thước tầng, activation, tham số, hình dạng đầu vào/ra | Năng lực biểu diễn khác nhau ảnh hưởng loss tối ưu có thể đạt |
| Hàm mục tiêu | Loss, reduction `mean`/`sum`, điều chuẩn, class weighting | Các lựa chọn này thay đổi bề mặt tối ưu hoặc tỷ lệ gradient |
| Tối ưu hóa | SGD/Adam, learning rate, batch size, scheduler, clipping | Giải thích khác biệt quỹ đạo huấn luyện |
| Ngẫu nhiên | Seed khởi tạo, trộn dữ liệu, dropout, augmentation | Đánh giá biến thiên giữa các lần chạy |
| Kết quả | Train loss, validation loss/metric, test metric, trung bình và độ phân tán qua seed | Không dùng một lần chạy đơn lẻ để suy rộng |
| Tài nguyên | Số epoch/bước, thời gian, bộ nhớ, phần cứng, precision | So sánh hiệu quả theo ngân sách tính toán |

**Hai cách so sánh phục vụ hai câu hỏi khác nhau:**

- **Giữ năng lực biểu diễn gần như nhau, đổi tham số hóa:** ví dụ một trọng số `w` với hai trọng số `a,b` có tích `ab`. Thí nghiệm này làm nổi bật thay đổi về tính lồi và đường tối ưu.
- **Giữ dữ liệu và metric, đổi kiến trúc:** ví dụ logistic tuyến tính và MLP. Thí nghiệm này đánh giá lợi ích thực tiễn của biểu diễn phi tuyến nhưng không cô lập riêng ảnh hưởng của tính lồi.

Khi so sánh SGD với Adam trên **cùng mô hình**, cần điều chỉnh learning rate công bằng cho từng thuật toán, thống nhất ngân sách tính toán và lặp seed. Kết quả tốt hơn trên một tập validation không phải bằng chứng thuật toán tìm được cực tiểu toàn cục; các đánh giá về nghiệm tối ưu toàn cục cần thông tin hoặc chứng minh riêng.

## 10. Những nhầm lẫn cần tránh

**“Dùng cross-entropy thì bài toán lồi.”** Chỉ đúng trong một số cách tham số hóa, như logit tuyến tính theo trọng số cố định đầu vào. Cross-entropy có thể lồi theo logit nhưng không lồi theo toàn bộ trọng số của MLP.

**“Hessian dương ở một điểm chứng minh hàm lồi.”** Không. Tính lồi cần đúng trên toàn miền lồi đang xét; Hessian tại một điểm chỉ cho thông tin địa phương.

**“Gradient gần bằng 0 chứng minh đã tối ưu tốt.”** Không. Gradient bằng 0 cũng xuất hiện tại điểm yên ngựa của `(ab-1)^2` ở `(0,0)`.

**“Không lồi nghĩa là không học được.”** Không. Nhiều mạng nơ-ron không lồi vẫn học tốt bằng phương pháp dựa trên gradient. Điều mất đi là bảo đảm toàn cục tổng quát chỉ dựa trên tính lồi.

**“Adam xử lý được non-convex nên chắc chắn tới nghiệm toàn cục.”** Không. Adam là thuật toán cập nhật dựa trên gradient; kết quả phụ thuộc bài toán và cấu hình, không có bảo đảm đó cho mạng bất kỳ.

**“Thêm L2 hoặc tăng số epoch sẽ làm mục tiêu lồi.”** Điều chuẩn có thể làm thay đổi độ cong và chọn nghiệm, nhưng không tự động loại bỏ mọi tính không lồi. Số epoch không thay đổi định nghĩa của hàm mục tiêu.

**“Train loss thấp nhất là mô hình tốt nhất.”** Không. Chọn mô hình cần xem validation metric, sai lệch giữa train và validation, dữ liệu ngoài mẫu, chi phí tính toán và yêu cầu của tác vụ.

## 11. Bài tập tự kiểm tra

### Bài 1 — Nhận diện tính lồi

Xét ba hàm trên `\mathbb R`:

\[
F_1(w)=3(w-2)^2,\quad
F_2(w)=|w|,\quad
F_3(w)=(w^2-1)^2.
\]

a. Hàm nào lồi trên toàn trục số?  
b. Hàm nào có đạo hàm không tồn tại tại một điểm?  
c. Với `F_3`, chứng minh hàm không lồi bằng đạo hàm bậc hai tại 0.

<details>
<summary>Đáp án đối chiếu bài 1</summary>

a. `F_1` và `F_2` lồi; `F_3` không lồi.  
b. `F_2` không khả vi tại `w=0`.  
c. `F_3(w)=w^4-2w^2+1`, `F_3''(w)=12w^2-4`. Tại `w=0`, đạo hàm bậc hai là `-4<0`, bác bỏ tính lồi trên `\mathbb R`.

</details>

### Bài 2 — Nghiệm của một bài toán lồi

Cho:

\[
F(w)=\tfrac12\left[(w-1)^2+(w-3)^2\right].
\]

Tính `F'(w)`, `F''(w)`, tìm nghiệm tối ưu và giá trị loss nhỏ nhất.

<details>
<summary>Đáp án đối chiếu bài 2</summary>

`F'(w)=(w-1)+(w-3)=2w-4`, `F''(w)=2>0`. Nghiệm duy nhất `w_*=2` và `F(w_*)=\frac12(1+1)=1`.

</details>

### Bài 3 — Điểm dừng không tối ưu

Với `F(a,b)=(ab-1)^2`:

a. Tính gradient tại `(0,0)`.  
b. Tính trị riêng của Hessian tại `(0,0)`.  
c. Cho một điểm có loss nhỏ hơn `F(0,0)`.

<details>
<summary>Đáp án đối chiếu bài 3</summary>

a. `\nabla F(0,0)=(0,0)^\mathsf T`.  
b. Hessian tại điểm này là `\begin{bmatrix}0&-2\\-2&0\end{bmatrix}`, có trị riêng `-2` và `2`; do đó điểm này là yên ngựa.  
c. Chẳng hạn `(1,1)` có loss bằng 0, nhỏ hơn `F(0,0)=1`.

</details>

### Bài 4 — Cross-entropy và không gian tham số

Một lớp cuối của mô hình dùng logits `z=W h+b` và cross-entropy. Xét:

1. `h` là đặc trưng đã tính sẵn, giữ cố định; chỉ học `W,b`.
2. `h=\mathrm{ReLU}(Vx+c)`; học đồng thời `V,c,W,b`.

Trường hợp nào có cơ sở để kết luận bài toán tối ưu cross-entropy lồi theo tham số được học? Vì sao?

<details>
<summary>Đáp án đối chiếu bài 4</summary>

Trong trường hợp 1, logits là affine theo các tham số được học; với cross-entropy tiêu chuẩn, hàm mục tiêu là lồi theo `W,b`. Trong trường hợp 2, logits là hàm hợp qua tầng ReLU và các trọng số, nên bài toán **nói chung không lồi** theo toàn bộ `V,c,W,b`. Việc cross-entropy lồi theo logits không đủ để suy ra tính lồi sau khi thay bằng một mạng phi tuyến.

</details>

### Bài 5 — Đánh giá kết quả huấn luyện

Một MLP đạt train accuracy 100% và validation accuracy 70%. Một logistic classifier đạt train accuracy 92% và validation accuracy 88% trên cùng cách chia dữ liệu. Có thể kết luận mô hình nào có loss tối ưu toàn cục? Có thể kết luận mô hình nào tổng quát hóa tốt hơn trong phép đo này?

<details>
<summary>Đáp án đối chiếu bài 5</summary>

Không thể suy ra nghiệm toàn cục của MLP hoặc logistic chỉ từ các tỷ lệ accuracy vì accuracy khác với loss huấn luyện và không cho biết thuật toán đã tối ưu loss đến đâu. Trên tập validation được báo cáo, logistic classifier có accuracy cao hơn (88% so với 70%). Để kết luận ngoài thí nghiệm này, vẫn cần kiểm tra độ tin cậy của cách chia dữ liệu, độ phân tán qua các lần chạy và đánh giá trên tập test độc lập.

</details>

### Bài 6 — Câu hỏi phản biện

Một báo cáo viết: “Mô hình đạt gradient norm nhỏ hơn `10^{-5}` nên chắc chắn đã tới nghiệm toàn cục.” Hãy nêu ít nhất hai lý do câu này chưa đủ căn cứ và đề xuất phép kiểm tra bổ sung.

<details>
<summary>Đáp án đối chiếu bài 6</summary>

Gradient nhỏ cũng có thể xuất hiện tại điểm yên ngựa hoặc cực tiểu địa phương không toàn cục trong bài toán không lồi; gradient cũng có thể nhỏ do saturation hoặc cách scale loss. Nên kiểm tra loss thực tế, độ lớn gradient theo tầng, nhiều khởi tạo, so sánh với baseline và validation metric. Nếu bài toán nhỏ và trơn, có thể khảo sát Hessian quanh điểm dừng; nhưng Hessian nửa xác định dương chỉ tại một điểm chưa đủ chứng minh nghiệm toàn cục của một mục tiêu không lồi.

</details>

## 12. Ghi nhớ khi triển khai mô hình thực tế

Tính lồi là tính chất **của hàm mục tiêu theo biến tối ưu và miền khả thi**, không phải nhãn gắn sẵn cho một hàm loss hoặc một thuật toán. Hồi quy tuyến tính và logistic với đặc trưng cố định cung cấp ví dụ lồi hữu ích để kiểm tra pipeline; mạng nơ-ron sâu thường là tối ưu không lồi vì các tầng tương tác qua tham số. Trong thực hành AI_DEEP_LEARNING, điều này dẫn đến ba thói quen: xác nhận rõ objective và shape của tham số, đọc loss/gradient cùng điều kiện khởi tạo và learning rate, và đánh giá kết quả bằng dữ liệu độc lập qua nhiều lần chạy. Nhờ đó, khi nghiên cứu mạng cho ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị, ta có thể tách bạch **độ khó tối ưu**, **năng lực biểu diễn** và **khả năng tổng quát hóa**.
