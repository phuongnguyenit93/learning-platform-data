# Gradient descent, stochastic gradient descent và mini-batch learning

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **gradient descent toàn bộ dữ liệu (full-batch GD)**, **stochastic gradient descent (SGD) một mẫu** và **mini-batch SGD** bằng công thức, cách lấy mẫu và số lần cập nhật tham số.
2. Giải thích **loss, gradient, learning rate, batch size, step, iteration và epoch**; nhận ra rằng cùng số epoch chưa chắc tương đương cùng số bước tối ưu.
3. Tính tay một bước cập nhật và so sánh gradient đầy đủ với gradient của một mẫu hoặc một mini-batch.
4. Giải thích ý nghĩa của **nhiễu gradient**, tính không chệch trong điều kiện lấy mẫu thích hợp và sự đánh đổi giữa tốc độ tính toán, bộ nhớ và chất lượng nghiệm.
5. Viết vòng huấn luyện mini-batch bằng **NumPy** hoặc **PyTorch**, xử lý batch cuối đúng kích thước, tránh lỗi cộng dồn gradient và chuẩn hóa loss.
6. Thiết kế thí nghiệm so sánh phương pháp tối ưu trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị mà không rò rỉ dữ liệu hay đánh đồng các ngân sách tính toán.

Bài thuộc chương **Tối ưu hóa** của module **AI_DEEP_LEARNING**. Module hướng tới thiết kế, huấn luyện và đánh giá mạng nơ-ron, so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua thực nghiệm trên **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**. Trong đó, cách tạo batch và cập nhật gradient quyết định chi phí huấn luyện, sự ổn định và mức độ tái lập của thí nghiệm.

> **Phạm vi:** Bài tập trung vào ba cách lấy dữ liệu để tính gradient và cập nhật tham số. Momentum, Adam, AdamW hay phương pháp điều chỉnh learning rate là các lựa chọn liên quan nhưng khác trục so sánh: chúng thay đổi **quy tắc cập nhật** dựa trên gradient; còn full-batch, single-sample và mini-batch mô tả **những mẫu nào được dùng để ước lượng gradient tại một bước**.

## 1. Từ loss đến hướng cập nhật tham số

Giả sử tập train có \(N\) mẫu \(D_{\mathrm{train}}=\{(x_i,y_i)\}_{i=1}^N\), mạng có vector tham số \(\theta\), và loss của mẫu \(i\) là \(\ell_i(\theta)=\ell(f_\theta(x_i),y_i)\).

**Empirical risk** hay loss train trung bình:

\[
\boxed{
J(\theta)=\frac{1}{N}\sum_{i=1}^N\ell_i(\theta).
}
\]

Ở đây, để đơn giản, mỗi mẫu có cùng trọng số và không có penalty. Nếu thêm L2, class weights hoặc loss có mask, ta phải xác định hàm mục tiêu thực tế và hệ số chuẩn hóa tương ứng trước khi lấy gradient.

**Gradient**:

\[
\nabla_\theta J(\theta)=
\begin{bmatrix}
\frac{\partial J}{\partial \theta_1}\\
\vdots\\
\frac{\partial J}{\partial \theta_p}
\end{bmatrix}
=\frac1N\sum_{i=1}^N\nabla_\theta\ell_i(\theta).
\]

Gradient chỉ hướng **tăng nhanh nhất theo xấp xỉ bậc một** của loss trong hình học Euclidean; hướng \(-\nabla_\theta J\) là hướng giảm cục bộ khi gradient khác 0. Với tốc độ học \(\eta>0\):

\[
\boxed{
\theta_{t+1}=\theta_t-\eta\nabla_\theta J(\theta_t).
}
\]

Đây là quy tắc **gradient descent cơ bản**. Trong thực tế, người ta tính gradient của một tập mẫu thay vì toàn bộ \(N\) mẫu ở mỗi lần cập nhật.

### 1.1. Vì sao "đi theo gradient âm" có lý?

Với bước nhỏ \(\Delta\theta\), xấp xỉ Taylor:

\[
J(\theta+\Delta\theta)
\approx J(\theta)+\nabla J(\theta)^\top\Delta\theta.
\]

Chọn \(\Delta\theta=-\eta\nabla J(\theta)\), độ thay đổi xấp xỉ:

\[
J(\theta-\eta\nabla J(\theta))-J(\theta)
\approx-\eta\|\nabla J(\theta)\|_2^2\le0.
\]

Nhưng kết luận này chỉ dựa trên **xấp xỉ cục bộ**. Learning rate quá lớn có thể khiến loss tăng, đặc biệt với hàm phi tuyến, bề mặt loss cong hoặc gradient của một mini-batch khác gradient toàn tập. Không có bảo đảm rằng mỗi bước SGD làm loss train giảm.

### 1.2. Những khái niệm cần thống nhất

| Khái niệm | Định nghĩa trong bài | Dễ nhầm với |
|---|---|---|
| **Sample / example** | Đơn vị dữ liệu cơ bản của tập train, ví dụ một ảnh có nhãn. | Một token, một cửa sổ hoặc một nút đồ thị: có thể phụ thuộc nhau. |
| **Batch / mini-batch** | Một tập con các mẫu dùng để tính một gradient. | Một epoch, tức toàn bộ lượt duyệt tập train. |
| **Batch size \(B\)** | Số mẫu trong batch đang xử lý (có thể nhỏ hơn ở batch cuối). | Số mẫu hiệu dụng nếu dùng gradient accumulation. |
| **Step / optimizer step** | Một lần cập nhật tham số \(\theta\). | Một forward pass khi đang tích lũy gradient. |
| **Iteration** | Trong nhiều tài liệu là một optimizer step, nhưng cách dùng không hoàn toàn thống nhất. | Một epoch. Khi báo cáo nên ghi rõ định nghĩa. |
| **Epoch** | Một lượt duyệt qua tập train theo quy tắc lấy batch đã chọn. | Một bước cập nhật; một epoch thường có nhiều bước. |
| **Learning rate \(\eta\)** | Hệ số điều chỉnh bước cập nhật. | Batch size; hai đại lượng có ảnh hưởng khác nhau. |

## 2. Ba phương pháp tính gradient

### 2.1. Full-batch gradient descent

Mỗi bước dùng **toàn bộ \(N\) mẫu**:

\[
g_t^{\mathrm{full}}
=\frac1N\sum_{i=1}^N\nabla_\theta\ell_i(\theta_t),
\qquad
\theta_{t+1}=\theta_t-\eta g_t^{\mathrm{full}}.
\]

Nếu \(D_{\mathrm{train}}\) cố định và phép tính là xác định, gradient ở cùng tham số không bị nhiễu **do chọn mẫu**. Đổi lại, mỗi bước phải duyệt toàn bộ dữ liệu, nên một bước có thể tốn thời gian khi \(N\) lớn. Không nhất thiết phải nạp tất cả dữ liệu vào RAM/VRAM **cùng lúc**: có thể tính tích lũy gradient của toàn bộ mẫu mà không cập nhật tham số ở giữa.

Full-batch thuận tiện cho ví dụ toán học, tập dữ liệu nhỏ, hoặc để kiểm tra gradient; với học sâu trên dữ liệu lớn, nó thường kém linh hoạt so với mini-batch.

### 2.2. Stochastic gradient descent một mẫu

Ở cách hiểu **nghiêm ngặt**, mỗi bước chọn một chỉ số ngẫu nhiên \(i_t\):

\[
g_t^{\mathrm{SGD}}=\nabla_\theta\ell_{i_t}(\theta_t),
\qquad
\theta_{t+1}=\theta_t-\eta g_t^{\mathrm{SGD}}.
\]

Nếu \(i_t\) được chọn **đều, độc lập với trạng thái hiện tại** từ \(1,\ldots,N\), thì với \(\theta_t\) cố định:

\[
\mathbb E_{i_t}[g_t^{\mathrm{SGD}}\mid\theta_t]
=\nabla_\theta J(\theta_t).
\]

Nghĩa là gradient một mẫu **không chệch theo phép lấy mẫu đó**, nhưng có **phương sai**: các mẫu khác nhau có thể cho hướng và độ lớn gradient rất khác. Nếu lấy mẫu không đều, dùng trọng số sai, hoặc phân phối dữ liệu thay đổi, công thức kỳ vọng phải điều chỉnh.

Trong văn cảnh deep learning, thuật ngữ **SGD** thường còn được dùng cho **mini-batch SGD** (ví dụ `torch.optim.SGD` nhận gradient do một batch tạo ra). Vì vậy, để tránh hiểu nhầm, bài viết sẽ nói rõ **SGD một mẫu (\(B=1\))** và **mini-batch SGD (\(1<B<N\))**.

### 2.3. Mini-batch gradient descent

Chọn tập chỉ số \(S_t\) có \(B_t\) mẫu:

\[
\boxed{
g_t^{\mathrm{mini}}
=\frac{1}{B_t}\sum_{i\in S_t}\nabla_\theta\ell_i(\theta_t),
\qquad
\theta_{t+1}=\theta_t-\eta g_t^{\mathrm{mini}}.
}
\]

Mini-batch là cách kết hợp **ước lượng gradient từ nhiều mẫu** với lợi ích tính toán theo vector/tensor của CPU/GPU. Batch càng lớn, gradient ước lượng thường ít dao động hơn nếu mẫu được lấy hợp lý; đồng thời nhu cầu bộ nhớ và chi phí mỗi step thường tăng.

~~~mermaid
flowchart TD
    D["Tập train N mẫu"] --> F["Full-batch GD"]
    D --> S["SGD một mẫu"]
    D --> M["Mini-batch SGD"]
    F --> G1["Gradient từ N mẫu / lần cập nhật"]
    S --> G2["Gradient từ 1 mẫu / lần cập nhật"]
    M --> G3["Gradient trung bình từ B mẫu / lần cập nhật"]
    G1 --> U["Cập nhật tham số"]
    G2 --> U
    G3 --> U
~~~

| Đặc điểm | Full-batch GD | SGD một mẫu | Mini-batch SGD |
|---|---|---|---|
| Số mẫu cho một gradient | \(N\) | \(1\) | \(B\), \(1<B<N\) |
| Cập nhật trong một epoch duyệt đủ \(N\) mẫu | Thường 1 | Thường \(N\) | Thường \(\lceil N/B\rceil\) |
| Dao động do chọn mẫu | Không, nếu tính đủ tập cố định | Cao hơn | Thường giảm khi tăng \(B\) |
| Chi phí mỗi step | Lớn | Nhỏ nhưng overhead có thể cao | Trung gian, dễ vector hóa |
| Bộ nhớ cho activation mỗi lần forward | Có thể lớn nếu xử lý cả tập cùng lúc | Ít hơn | Tăng theo micro-batch/shape |
| Mức tận dụng GPU | Có thể tốt nhưng bước dài | Thường kém nếu mỗi lần chỉ 1 mẫu | Thường phù hợp |
| Mức độ dùng trong huấn luyện mạng sâu lớn | Ít phổ biến | Ít phổ biến theo nghĩa \(B=1\) | Rất phổ biến |

**Không đánh đồng tốc độ mỗi step với tốc độ học**: một step SGD một mẫu nhanh hơn không có nghĩa hoàn thành một epoch nhanh hơn; một epoch có cùng \(N\) mẫu lại chứa số lần cập nhật khác nhau. Cần so sánh dưới ngân sách được định nghĩa rõ.

## 3. Ví dụ tính tay: cùng dữ liệu, ba hướng gradient khác nhau

Xét hồi quy với mô hình **một tham số**:

\[
\hat y_i=\theta x_i,\qquad
\ell_i(\theta)=\frac12(\theta x_i-y_i)^2.
\]

Giả sử \(x_i=1\) cho cả bốn mẫu và \(y=(1,3,5,7)\). Mỗi gradient là:

\[
\frac{\partial \ell_i}{\partial\theta}
=(\theta-y_i)x_i=\theta-y_i.
\]

Khởi tạo \(\theta_0=0\), learning rate \(\eta=0{,}1\).

| Mẫu \(i\) | \(x_i\) | \(y_i\) | \(g_i(\theta_0)=\theta_0-y_i\) |
|---:|---:|---:|---:|
| 1 | 1 | 1 | \(-1\) |
| 2 | 1 | 3 | \(-3\) |
| 3 | 1 | 5 | \(-5\) |
| 4 | 1 | 7 | \(-7\) |

### 3.1. Một bước full-batch

\[
g_{\mathrm{full}}=\frac{-1-3-5-7}{4}=-4,
\quad
\boxed{\theta_1=0-0{,}1(-4)=0{,}4.}
\]

### 3.2. Một bước SGD một mẫu

Nếu chọn mẫu 1, gradient \(-1\), nên \(\theta_1=0{,}1\). Nếu chọn mẫu 4, gradient \(-7\), nên \(\theta_1=0{,}7\). **Cùng tham số ban đầu nhưng chỉ số mẫu khác nhau tạo bước cập nhật khác nhau**.

Nếu chọn ngẫu nhiên đều bốn mẫu thì:

\[
\mathbb E[g_i]=(-1-3-5-7)/4=-4,
\]

khớp gradient full-batch tại \(\theta_0=0\).

### 3.3. Một bước mini-batch gồm hai mẫu

Nếu batch chứa hai mẫu 1 và 2:

\[
g_{\mathrm{mini}}=\frac{-1-3}{2}=-2,
\quad
\boxed{\theta_1=0{,}2.}
\]

Nếu batch chứa hai mẫu 3 và 4, gradient là \(-6\), nên \(\theta_1=0{,}6\).

Các phép tính đều là **một bước**, thực hiện từ **cùng \(\theta_0=0\)**. Không được cộng các giá trị \(\theta_1\) này như thể chúng là những bước liên tiếp của cùng một lần chạy. Trong huấn luyện liên tiếp, gradient ở bước sau phải tính lại tại **tham số mới**.

### 3.4. Loss đầy đủ của ví dụ

\[
J(\theta)=\frac18\sum_{i=1}^4(\theta-y_i)^2,
\quad
J(0)=\frac{1+9+25+49}{8}=10{,}5.
\]

Với bước full-batch \(\theta_1=0{,}4\):

\[
J(0{,}4)
=\frac{(-0{,}6)^2+(-2{,}6)^2+(-4{,}6)^2+(-6{,}6)^2}{8}
=\frac{71{,}84}{8}=8{,}98.
\]

Ở ví dụ này loss train đã giảm sau bước full-batch; **một bước mini-batch bất kỳ không nhất thiết làm giảm loss đầy đủ** của mạng phi tuyến hoặc với learning rate lớn.

## 4. Epoch, step, batch size: đếm đúng trước khi benchmark

Nếu dùng `shuffle=True`, chia \(N\) mẫu thành các batch không chồng lấn trong một epoch và **không bỏ batch cuối**, số lần cập nhật:

\[
\boxed{S_{\mathrm{epoch}}=\left\lceil\frac{N}{B}\right\rceil.}
\]

Ví dụ \(N=103\), batch size cấu hình \(B=16\): có 6 batch đầy đủ \(16\) mẫu và 1 batch cuối **7 mẫu**, tổng **7 optimizer steps** cho một epoch.

| Quy tắc | Batch size | Số optimizer steps trên 103 mẫu/epoch | Lưu ý |
|---|---:|---:|---|
| Full-batch | 103 | 1 | Dùng tất cả 103 mẫu. |
| SGD một mẫu | 1 | 103 | Mỗi mẫu một cập nhật. |
| Mini-batch | 16 | 7 | 6 batch 16 mẫu + 1 batch 7 mẫu. |
| Mini-batch, `drop_last=True` | 16 | 6 | Chỉ duyệt 96 mẫu/epoch; 7 mẫu cuối bị bỏ trong epoch đó. |

Đây là số bước nếu **mỗi batch dẫn đến đúng một cập nhật** và không dùng gradient accumulation. Nếu dataset được lấy mẫu theo luồng, sinh vô hạn, hoặc sử dụng sampling có hoàn lại, một "epoch" có thể được định nghĩa theo số bước quy ước thay vì một lượt duyệt duy nhất.

### 4.1. Tại sao batch cuối phải dùng đúng mẫu số?

Với mean loss:

\[
J_B(\theta)=\frac1{B_t}\sum_{i\in S_t}\ell_i(\theta),
\]

batch cuối 7 mẫu phải lấy trung bình trên **7**, không chia cho 16. Ví dụ các gradient riêng lẻ của batch cuối có tổng là \(14\): gradient đúng là \(14/7=2\), không phải \(14/16=0{,}875\).

Nếu cần báo **loss trung bình của cả epoch**, không thể lấy trung bình đều các giá trị mean loss theo batch khi batch cuối nhỏ hơn. Công thức đúng:

\[
\boxed{
J_{\mathrm{epoch}}
=\frac{\sum_t B_tJ_{B_t}}{\sum_t B_t}.
}
\]

Tuy nhiên, lưu ý: nếu \(\theta\) được cập nhật giữa các batch, loss từng batch được đo **ở những tham số khác nhau**. Khi đó giá trị trên chỉ là chỉ số huấn luyện được tổng hợp trong quá trình chạy, **không phải** loss đầy đủ \(J(\theta)\) tại một bộ tham số cố định. Để đánh giá train/validation loss tại cuối epoch, chạy một lượt đánh giá không cập nhật trên toàn bộ tập với mô hình hiện tại.

## 5. Hiểu tính ngẫu nhiên và phương sai của gradient

Đặt \(g_i(\theta)=\nabla_\theta\ell_i(\theta)\), \(g(\theta)=N^{-1}\sum_i g_i(\theta)\). Với **chọn ngẫu nhiên đều một mẫu có hoàn lại**, tại \(\theta\) cố định:

\[
\mathbb E[g_i]=g.
\]

Với \(B\) chỉ số được chọn độc lập có hoàn lại và lấy trung bình:

\[
\mathbb E[g_B]=g,\qquad
\operatorname{Cov}(g_B)=\frac{\operatorname{Cov}(g_i)}{B}.
\]

Đó là cơ sở của trực giác **batch lớn làm nhiễu do lấy mẫu giảm**. Với lấy mẫu không hoàn lại từ tập hữu hạn, công thức phương sai có thêm hiệu chỉnh quần thể hữu hạn. Nếu batch gồm ví dụ phụ thuộc mạnh (các frame cùng video, đoạn âm thanh cùng bản ghi, token liền nhau, nút liên kết trên cùng đồ thị), mô hình độc lập đơn giản không còn mô tả đầy đủ mức nhiễu hữu hiệu.

### 5.1. Xáo trộn dữ liệu theo epoch

Một cách triển khai thường gặp là **random reshuffling**: đầu mỗi epoch xáo trộn các chỉ số, rồi đi qua từng mẫu đúng một lần. Cách này tránh việc mô hình luôn nhìn thấy các lớp theo một thứ tự cố định, nhưng có một điểm thống kê cần phân biệt:

- Nếu chọn batch từ toàn bộ tập **ngẫu nhiên và độc lập tại mỗi bước**, tính không chệch theo tập đầy đủ có dạng đơn giản nêu ở trên.
- Với **random reshuffling không hoàn lại**, các batch sau trong epoch phụ thuộc những mẫu đã dùng trước, đồng thời \(\theta_t\) cũng phụ thuộc các batch trước. Vì vậy, không nên áp nguyên xi khẳng định "mỗi gradient ở mọi bước đều không chệch có điều kiện theo \(\theta_t\)" như trường hợp lấy mẫu mới có hoàn lại.

Hai cách lấy mẫu đều được sử dụng, nhưng cần ghi **giao thức sampling** khi phân tích thuật toán hoặc so sánh thực nghiệm.

### 5.2. Nhiễu gradient tốt hay xấu?

**Có lợi ở một số bối cảnh:** Gradient thay đổi theo batch có thể giúp thuật toán di chuyển khỏi vài vùng không thuận lợi hoặc giảm xu hướng chỉ bám sát gradient train đầy đủ. Nhưng đây không phải bảo đảm thoát mọi local minimum hay tìm nghiệm tổng quát hóa tốt.

**Có hại ở một số bối cảnh:** Batch quá nhỏ có thể làm cập nhật dao động mạnh, cần learning rate thấp hơn hoặc nhiều bước hơn, và khó tận dụng GPU. Nhiễu từ nhãn sai, dữ liệu lệch hoặc sampling không đại diện không thể chỉ giải quyết bằng cách tăng số bước.

**Batch rất lớn:** Gradient có thể ít nhiễu nhưng mỗi bước tốn tài nguyên hơn; số bước trong cùng một lượt duyệt dữ liệu giảm. Muốn so sánh công bằng cần biết mục tiêu là **thời gian đạt metric**, **ngân sách mẫu đã xử lý**, **số optimizer steps** hay **chi phí phần cứng**.

## 6. Learning rate và hành vi hội tụ

Learning rate \(\eta\) là hệ số trong cập nhật, không phải mức giảm loss được bảo đảm. Một ví dụ một chiều giúp hiểu giới hạn:

\[
J(\theta)=\frac12(\theta-3)^2,\qquad
\nabla J(\theta)=\theta-3.
\]

Gradient descent cho:

\[
\theta_{t+1}=\theta_t-\eta(\theta_t-3)
=(1-\eta)\theta_t+3\eta.
\]

Khởi tạo \(\theta_0=0\):

| Learning rate | Bước đầu \(\theta_1\) | Kết quả định tính trên hàm bậc hai này |
|---:|---:|---|
| \(0{,}2\) | \(0{,}6\) | Tiến dần đến 3, tương đối chậm. |
| \(1\) | \(3\) | Đến nghiệm chính xác sau một bước. |
| \(1{,}5\) | \(4{,}5\) | Vượt qua nghiệm, rồi dao động tắt dần. |
| \(2\) | \(6\) | Dao động giữa 0 và 6, không hội tụ từ \(\theta_0=0\). |
| \(2{,}5\) | \(7{,}5\) | Biên độ dao động tăng, phân kỳ. |

Với riêng hàm bậc hai này và \(\theta_0\ne3\), GD hội tụ nếu \(0<\eta<2\). Đó **không phải ngưỡng learning rate phổ quát** cho mạng sâu.

**Kiểm tra loss:** \(J(0)=4{,}5\). Nếu \(\eta=0{,}2\), \(\theta_1=0{,}6\) và \(J(0{,}6)=\tfrac12(0{,}6-3)^2=2{,}88\). Khi \(\eta=2\), \(J(6)=4{,}5\), tức không có tiến bộ dù đã di chuyển rất xa.

### 6.1. Mini-batch và learning rate tương tác thế nào?

Ở cùng learning rate, mini-batch nhỏ có gradient nhiễu hơn, nên dao động quanh nghiệm có thể lớn hơn. Tăng batch có thể cho phép thử learning rate khác hoặc scheduling khác, nhưng **không có quy tắc luôn đúng rằng nhân batch lên \(k\) thì nhân learning rate lên \(k\)**.

Trong một số bài toán lớn, người ta nghiên cứu quy tắc scale tuyến tính, warm-up và learning-rate decay, nhưng các quy tắc đó phụ thuộc kiến trúc, optimizer, normalization, chế độ precision và mục tiêu thực nghiệm. Hãy xác nhận bằng validation, gradient norm và loss theo **optimizer step**, không chỉ so số epoch.

### 6.2. Dấu hiệu cần theo dõi

| Dấu hiệu | Nguyên nhân có thể | Phép thử có kiểm soát |
|---|---|---|
| Loss gần như đứng yên | Learning rate quá thấp, gradient yếu, feature/label lỗi. | In gradient norm, kiểm tra một batch nhỏ, thử learning rate khác. |
| Loss dao động lớn hoặc NaN/Inf | Learning rate cao, gradient bùng nổ, phép tính thiếu ổn định. | Giảm learning rate, kiểm tra norm/giá trị hữu hạn, cân nhắc gradient clipping. |
| Train loss giảm nhưng validation xấu đi | Quá khớp hoặc phân phối khác nhau. | Early stopping, điều chuẩn, xem split và metric phù hợp. |
| Mỗi epoch với batch lớn tiến rất chậm | Ít bước cập nhật hơn, lịch learning rate chưa tương thích. | So theo steps, samples seen và thời gian; cân nhắc kế hoạch huấn luyện khác. |
| GPU utilization thấp với \(B=1\) | Overhead Python và khởi tạo kernel lớn so với công việc. | Thử batch vừa, đo throughput và peak VRAM. |

**Gradient clipping** chỉ giới hạn độ lớn gradient khi vượt ngưỡng; nó không sửa loss bị xây sai, dữ liệu rò rỉ, hay learning rate thiếu hợp lý trong mọi trường hợp.

## 7. Triển khai NumPy: ba cách lấy batch trên cùng bài toán

Ta tạo dữ liệu hồi quy một chiều:

\[
y\approx 2x-1+\varepsilon,
\]

với \(\varepsilon\) là nhiễu ngẫu nhiên. Mô hình cần học \(\hat y=wx+b\); loss cho một batch \(S\) là:

\[
J_S(w,b)=\frac{1}{2|S|}\sum_{i\in S}(wx_i+b-y_i)^2.
\]

Gradient thủ công:

\[
\frac{\partial J_S}{\partial w}
=\frac1{|S|}\sum_{i\in S}(wx_i+b-y_i)x_i,
\qquad
\frac{\partial J_S}{\partial b}
=\frac1{|S|}\sum_{i\in S}(wx_i+b-y_i).
\]

Với cùng hàm mô hình và loss, chỉ cần đổi **batch size** để chuyển giữa full-batch, SGD một mẫu và mini-batch. Mã sau tự tạo dữ liệu, tách train/validation, không sử dụng autograd.

~~~python
import numpy as np

rng_data = np.random.default_rng(2026)
X = np.linspace(-2.0, 2.0, 240, dtype=np.float64).reshape(-1, 1)
Y = 2.0 * X - 1.0 + rng_data.normal(0.0, 0.2, size=(240, 1))

# Tách train/validation trước khi chọn cách tối ưu.
indices = rng_data.permutation(len(X))
train_ids, val_ids = indices[:200], indices[200:]
X_train, Y_train = X[train_ids], Y[train_ids]
X_val, Y_val = X[val_ids], Y[val_ids]


def loss_half_mse(x, y, w, b):
    residual = x @ w + b - y
    return 0.5 * float(np.mean(residual ** 2))


def train_with_batch_size(batch_size, epochs=80, lr=0.1, seed=17):
    n = len(X_train)
    assert 1 <= batch_size <= n

    # Cùng tham số khởi tạo giúp so sánh quá trình học.
    w = np.zeros((1, 1), dtype=np.float64)
    b = np.zeros((1, 1), dtype=np.float64)
    rng = np.random.default_rng(seed)
    steps = 0
    history = []

    for epoch in range(1, epochs + 1):
        order = rng.permutation(n)  # random reshuffling mỗi epoch
        for start in range(0, n, batch_size):
            sample_ids = order[start:start + batch_size]
            xb, yb = X_train[sample_ids], Y_train[sample_ids]
            m = len(xb)  # batch cuối có thể ít mẫu

            residual = xb @ w + b - yb
            dw = (xb.T @ residual) / m
            db = residual.sum(axis=0, keepdims=True) / m

            # Tính cả hai gradient trước khi thay đổi tham số.
            w -= lr * dw
            b -= lr * db
            steps += 1

        # Đánh giá tại tham số CUỐI epoch, không cập nhật trong đánh giá.
        if epoch in (1, 10, 40, epochs):
            train_loss = loss_half_mse(X_train, Y_train, w, b)
            val_loss = loss_half_mse(X_val, Y_val, w, b)
            history.append((epoch, steps, train_loss, val_loss))

    return w, b, steps, history


for label, size in [
    ("Full-batch GD", len(X_train)),  # B = 200
    ("SGD một mẫu", 1),               # B = 1
    ("Mini-batch SGD", 16),           # B = 16
]:
    w, b, steps, history = train_with_batch_size(
        batch_size=size, epochs=80, lr=0.1, seed=17
    )
    print(f"\n{label}: batch={size}, steps={steps}")
    print(f"w={w.item():.4f}, b={b.item():.4f}")
    for epoch, step_count, train_loss, val_loss in history:
        print(
            f"  epoch={epoch:3d}, step={step_count:5d}, "
            f"train_half_mse={train_loss:.6f}, val_half_mse={val_loss:.6f}"
        )
~~~

### 7.1. Những điều phải đọc từ đầu ra

- **Số bước khác nhau:** Với \(N_{\mathrm{train}}=200\), 80 epoch full-batch có **80 bước**, SGD một mẫu có **16.000 bước**, mini-batch \(B=16\) có \(80\times\lceil200/16\rceil=80\times13=\mathbf{1.040}\) bước (batch cuối 8 mẫu).
- **Dữ liệu cùng phân phối:** Ba lần chạy dùng cùng `X_train`, `Y_train` và cùng initialization. Khác biệt chính là batch size và lịch thứ tự mẫu.
- **Loss cuối không nhất thiết giống nhau:** Cùng learning rate và số epoch không có nghĩa tối ưu tương đương. SGD một mẫu có thể đã thực hiện nhiều bước hơn, trong khi các bước có gradient nhiễu hơn.
- **Đầu ra không phải benchmark được cung cấp sẵn:** Hãy chạy thực tế để ghi giá trị \(w,b\), train loss, validation loss, thời gian và độ biến động nhiều seed. Nhiễu dữ liệu là ngẫu nhiên nhưng có seed để ví dụ có thể lặp lại.
- **Validation không dùng để cập nhật:** Chỉ tính loss trên validation ở cuối epoch. Khi làm thí nghiệm lớn, validation được dùng để chọn hyperparameter và checkpoint; test độc lập dùng cho báo cáo cuối.

Mục tiêu của ví dụ là hiểu **mối liên hệ giữa công thức gradient với kích thước batch**. Nó không khẳng định mini-batch nào đạt chất lượng tốt nhất cho mọi dữ liệu; hồi quy tuyến tính nhỏ rất khác mạng sâu huấn luyện trên GPU.

### 7.2. Cách mở rộng từ hồi quy tuyến tính sang mạng nơ-ron

Trong mạng nhiều lớp, `dw`, `db` được thay bằng gradient của tất cả trọng số và bias do **backpropagation** tính. Cách lấy mẫu batch vẫn giữ nguyên nguyên tắc:

1. Chọn các đầu vào và nhãn của batch.
2. Forward qua mạng, tính loss của batch.
3. Backward để lấy gradient.
4. Dùng optimizer cập nhật tham số đúng một lần.
5. Tiếp tục với batch tiếp theo; đánh giá riêng sau epoch hoặc theo lịch.

## 8. Mini-batch SGD trong PyTorch

Đoạn ví dụ sau độc lập với khối NumPy: nó dùng dữ liệu giả lập, **`DataLoader`**, một mô hình `nn.Linear`, loss mean và vòng lặp cập nhật thủ công của PyTorch. `torch.optim.SGD` là **quy tắc cập nhật**; chọn `batch_size` trong DataLoader quyết định gradient dùng bao nhiêu mẫu.

~~~python
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

torch.manual_seed(2026)
features = torch.linspace(-2, 2, 103).unsqueeze(1)  # [103, 1]
targets = 2.0 * features - 1.0                      # [103, 1]

train_loader = DataLoader(
    TensorDataset(features, targets),
    batch_size=16,
    shuffle=True,
    drop_last=False,  # batch cuối có 7 mẫu
)

model = nn.Linear(1, 1)
optimizer = torch.optim.SGD(model.parameters(), lr=0.05)
loss_fn = nn.MSELoss(reduction="mean")

for epoch in range(10):
    model.train()
    running_sum = 0.0
    seen = 0

    for xb, yb in train_loader:
        optimizer.zero_grad(set_to_none=True)
        predictions = model(xb)
        loss = loss_fn(predictions, yb)  # chia theo số phần tử trong batch
        loss.backward()
        optimizer.step()

        # Chỉ số theo các batch ở các thời điểm tham số khác nhau.
        m = len(xb)
        running_sum += loss.detach().item() * m
        seen += m

    print(
        f"epoch={epoch + 1}, "
        f"running_train_mse={running_sum / seen:.6f}, "
        f"seen={seen}, steps={len(train_loader)}"
    )
~~~

### 8.1. Tại sao mỗi batch phải `zero_grad()`?

Theo mặc định, PyTorch **cộng gradient vào `.grad`**, chứ không tự thay thế gradient cũ sau mỗi lần `backward()`. Nếu bỏ `optimizer.zero_grad(...)`, gradient của các batch trước tiếp tục tích lũy, làm quy tắc cập nhật khác với mini-batch SGD dự định.

Thứ tự chuẩn:

~~~text
zero_grad → forward → loss → backward → optimizer.step
~~~

Nếu muốn **gradient accumulation có chủ đích**, cách đặt `zero_grad()` phải thay đổi và cần chia loss đúng theo tổng số mẫu hoặc token hợp lệ, không chỉ dựa vào một số bước cố định.

### 8.2. Cẩn thận khi dùng GPU

Trong PyTorch, mô hình và batch phải ở thiết bị tương thích:

~~~python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = model.to(device)

# Trong vòng lặp train đã mô tả ở trên:
# xb = xb.to(device)
# yb = yb.to(device)
# predictions = model(xb)
~~~

Đây chỉ là đoạn minh họa **chuyển thiết bị**; muốn áp dụng vào mã mục 8, cần đưa hai dòng `xb`, `yb` sang `device` **trước forward**. Khi benchmark GPU, cần warm-up và đồng bộ đúng trước/sau vùng đo, vì các phép toán thiết bị có thể bất đồng bộ.

## 9. Gradient accumulation và batch hiệu dụng

Đôi khi GPU không đủ VRAM để chạy batch \(B_{\mathrm{effective}}=64\) trong một forward. Một cách là dùng các **micro-batch** nhỏ và cộng gradient, rồi cập nhật optimizer **sau nhiều forward/backward**.

Giả sử có 4 micro-batch, mỗi micro-batch 16 mẫu, không có loss mask đặc biệt. Nếu chia **mean loss của từng micro-batch cho 4** trước `backward()`, gradient cộng lại tương đương trung bình của 64 mẫu:

\[
\frac14\sum_{j=1}^{4}
\left(\frac1{16}\sum_{i\in S_j}\nabla\ell_i\right)
=\frac1{64}\sum_{i\in\cup_j S_j}\nabla\ell_i.
\]

Đây là sự tương đương về gradient trong những điều kiện phù hợp (cùng tham số giữa các micro-batch, cùng cách tính loss, không có tác động phụ thuộc thành phần batch). Nếu micro-batch có kích thước **khác nhau**, chia đều cho số micro-batch không còn cho trọng số mỗi mẫu bằng nhau.

**Ví dụ:** Một cửa sổ accumulation có hai micro-batch 4 mẫu và 2 mẫu. Mean gradient lần lượt là \(g_4\) và \(g_2\). Gradient trung bình trên cả 6 mẫu:

\[
\boxed{
g_{\mathrm{effective}}=\frac{4g_4+2g_2}{6},
}
\]

**không phải** \((g_4+g_2)/2\).

### 9.1. Mẫu code đúng khi micro-batch khác kích thước

Ví dụ giả lập dưới đây áp dụng một optimizer step cho **một cửa sổ** gồm tối đa 3 micro-batch. Loss được tính theo **tổng bình phương sai số**, sau đó chia cho tổng số phần tử hợp lệ của cả cửa sổ. Ví dụ chỉ xét hồi quy một đầu ra/mẫu:

~~~python
# Giả sử model, optimizer, train_loader đã được khai báo.
# Mỗi window là danh sách tối đa 3 cặp (xb, yb) lấy từ DataLoader.
from itertools import islice

iterator = iter(train_loader)
while True:
    window = list(islice(iterator, 3))
    if not window:
        break

    total_examples = sum(xb.shape[0] for xb, _ in window)
    optimizer.zero_grad(set_to_none=True)

    for xb, yb in window:
        # Nếu model ở GPU, cũng phải chuyển xb/yb sang đúng device.
        pred = model(xb)
        summed_half_squared_error = 0.5 * (pred - yb).square().sum()
        (summed_half_squared_error / total_examples).backward()

    optimizer.step()  # Một step cho cả window.
~~~

Khi dùng lại đoạn này với ví dụ mục 8 trên CPU, `model`, `optimizer` và `train_loader` đã có sẵn. Nếu đã chuyển mô hình sang GPU ở mục 8.2, cũng cần chuyển từng `xb, yb` trước forward. Vì đây là **half-MSE**, gradient khác hệ số 2 so với `nn.MSELoss(reduction="mean")`; cả hai có cùng nghiệm hồi quy nhưng cần cân nhắc learning rate nếu so sánh quỹ đạo cập nhật.

**Không xem gradient accumulation là tương đương tuyệt đối với một batch vật lý lớn:** BatchNorm tính mean/variance cho từng micro-batch, dropout tạo randomness từng lần forward, và một số phép tính giảm độ chính xác trên GPU có thể khác. Tương đương về gradient lý tưởng không đồng nghĩa quỹ đạo số học hay thời gian giống hệt.

### 9.2. Loss theo token và mask

Trong mô hình ngôn ngữ, các câu/chuỗi có thể dài khác nhau và có **padding token**. Nếu lấy mean loss theo các token hợp lệ của từng micro-batch rồi trung bình đều các mean, token trong micro-batch ngắn có thể bị gán trọng số lớn hơn. Khi mục tiêu là mean loss theo **tất cả token hợp lệ**, cần:

\[
J_{\mathrm{window}}
=\frac{\sum_{\text{token hợp lệ}}\ell_{\text{token}}}
{\#\{\text{token hợp lệ}\}}.
\]

Nghĩa là phải cộng **tổng loss có mask** và chia cho **tổng số token hợp lệ**, thay vì chia tùy tiện theo số micro-batch. Với loss có class weights, CTC hoặc các bài toán sequence-level, mẫu số và định nghĩa objective có thể khác; cần theo **định nghĩa loss cụ thể**.

## 10. Batch size tác động tới hiệu năng và tính ổn định

Mini-batch phù hợp GPU vì phép toán mảng thường có khả năng song song hóa khi xử lý nhiều mẫu. Nhưng tăng batch size không cho tốc độ tăng mãi:

- **Batch quá nhỏ:** Nhiều lần khởi động kernel, điều phối Python và truyền dữ liệu; throughput có thể thấp dù một optimizer step nhanh.
- **Batch vừa:** Có thể tận dụng GPU hiệu quả hơn mà vẫn đủ VRAM cho activation, gradient và trạng thái optimizer.
- **Batch rất lớn:** Tốn VRAM, thời gian mỗi step dài hơn, số optimizer steps trên một epoch giảm; có thể không tốt hơn về thời gian đạt metric mong muốn.
- **Không đủ VRAM:** Giảm micro-batch, dùng accumulation, mixed precision hoặc checkpointing theo hỗ trợ; phải kiểm tra tác động của các lựa chọn lên phép đo và thuật toán.

Đối với \(N\) cố định, **cùng một epoch** thường xử lý xấp xỉ cùng số mẫu, nhưng không có nghĩa lượng FLOPs, thời gian, số cập nhật, chất lượng cuối hay năng lượng tiêu thụ bằng nhau. Data augmentation ngẫu nhiên và sampling có thay thế còn có thể làm số lần nhìn từng ví dụ khác nhau.

### 10.1. Các chế độ đo cần phân biệt

| Chỉ số | Đo cái gì? | Khi nào có ích? |
|---|---|---|
| **Thời gian một optimizer step** | Forward, backward, update cho một batch hoặc một cửa sổ accumulation. | Chẩn đoán overhead và cấu hình batch. |
| **Throughput (samples/s hoặc tokens/s)** | Số mẫu/token hợp lệ xử lý trong thời gian đã xác định. | So mức tận dụng phần cứng. |
| **Thời gian một epoch** | Duyệt một lượt tập train. | Lập kế hoạch buổi thực hành, nhưng số bước khác nhau. |
| **Time-to-target** | Thời gian đạt mức validation metric đã đặt trước. | So hiệu quả end-to-end của chiến lược tối ưu. |
| **Peak VRAM/RAM** | Đỉnh bộ nhớ trong workload. | Tính khả thi trên thiết bị/phòng máy. |
| **Độ biến động qua seed** | Phân tán metric qua các lần chạy độc lập. | Tránh kết luận từ một run may mắn. |

## 11. Chọn batch theo cấu trúc của từng loại dữ liệu

Không phải mọi đơn vị được gọi là "mẫu" đều độc lập theo thống kê. Cần phân biệt **batch cho phép tính gradient** với **đơn vị độc lập dùng để chia train/validation/test**.

| Loại dữ liệu / tác vụ | Mini-batch thường gồm | Điều cần lưu ý |
|---|---|---|
| **Ảnh — phân loại** | Nhiều ảnh kích thước tương thích; có thể qua augmentation. | Ảnh cùng đối tượng/bệnh nhân/phiên chụp có tương quan; không chia ngẫu nhiên nếu gây leakage. |
| **Âm thanh — nhận dạng** | Các đoạn waveform/spectrogram, thường pad đến chiều dài phù hợp. | Batch theo độ dài để giảm padding; giữ đoạn cùng bản ghi/người nói đúng đơn vị split khi mục tiêu yêu cầu. |
| **Văn bản — Transformer** | Chuỗi token hoặc nhóm chuỗi, padding/mask theo token. | Báo tokens/s, số token hợp lệ; causal mask và loss mask; không cộng token padding vào mean loss. |
| **Chuỗi thời gian — dự báo** | Cửa sổ quá khứ và mục tiêu tương lai theo horizon. | Không đưa dữ liệu tương lai vào input; sliding window chồng lấn có phụ thuộc mạnh; chia theo thời gian. |
| **Đồ thị — GNN** | Nút/cạnh được lấy mẫu, tiểu đồ thị hoặc cả đồ thị. | Neighbor sampling tạo gradient với nguồn ngẫu nhiên khác; nút trong cùng đồ thị phụ thuộc, bộ nhớ chịu ảnh hưởng số cạnh/hàng xóm. |

**BatchNorm và micro-batch:** Nếu mô hình dùng BatchNorm, các thống kê trong forward thường được tính trên **micro-batch hiện có** (và các trục không gian thích hợp), chứ không tự gộp qua những micro-batch dùng để accumulation. Vì thế, đổi batch size có thể đổi cả đặc điểm thống kê của mô hình, không chỉ nhiễu gradient.

### 11.1. Khác biệt giữa sampling cho SGD và sampling để đánh giá

Lấy mẫu ngẫu nhiên batch khi **huấn luyện** phục vụ ước lượng gradient. Lấy mẫu và chia dữ liệu khi **đánh giá** phục vụ ước lượng chất lượng trên phân phối mục tiêu. Các nguyên tắc khác nhau:

- Có thể shuffle các mẫu train theo nhóm hợp lệ để học tốt, nhưng **tuyệt đối không** để dữ liệu test xuất hiện trong train.
- Với dự báo chuỗi thời gian, không chọn ngẫu nhiên các cửa sổ cả trước và sau thời điểm đánh giá vào hai tập nếu mục tiêu là dự báo tương lai.
- Với nhận dạng người nói, chia theo bản ghi hoặc người nói tùy kịch bản triển khai; nhiều đoạn trong cùng bản ghi không thể coi như nhiều quan sát độc lập hoàn toàn.
- Với GNN, cần quy định tác vụ **transductive/inductive**, thông tin cạnh nào được phép sử dụng trong train và khi test.

Một nghiệm có train loss thấp không đảm bảo test metric cao nếu protocol đánh giá không phù hợp.

## 12. Thiết kế thí nghiệm công bằng giữa GD, SGD và mini-batch

Đề xuất một thí nghiệm phân loại ảnh: cùng mạng CNN, dataset, split, augmentation, loss và optimizer cơ bản **SGD không momentum**; thử:

| Cấu hình | Cách lấy gradient | Ý nghĩa so sánh |
|---|---|---|
| **G1** | Full-batch trên toàn bộ train (hoặc tích lũy chính xác toàn bộ train trước step). | Baseline gradient đầy đủ, một bước/epoch. |
| **G2** | \(B=1\). | Tác động của nhiều bước và gradient nhiễu. |
| **G3** | \(B=16\). | Mini-batch nhỏ. |
| **G4** | \(B=64\). | Mini-batch lớn hơn, thường tận dụng GPU tốt hơn nếu đủ VRAM. |

Nếu full-batch không đủ bộ nhớ, có thể tính gradient qua nhiều micro-batch **mà không cập nhật tham số ở giữa**, chuẩn hóa đúng để có gradient trên toàn bộ train. Nhưng BatchNorm, dropout và một số thành phần phụ thuộc batch có thể làm kết quả khác full-batch vật lý; muốn đối chiếu chính xác, cần kiểm soát hoặc thay những cơ chế đó.

### 12.1. Cần giữ cố định điều gì?

1. **Tập dữ liệu và cách chia:** Giữ train/validation/test, mọi tiền xử lý được fit trên train, augmentation và cách chọn mẫu hợp lý.
2. **Mô hình và khởi tạo:** Cùng cấu trúc, cùng nguyên tắc initialization; ghi seed. Nếu sử dụng BatchNorm, nhớ batch size có thể thay đổi forward, nên phải nêu đó là một yếu tố cần xem xét.
3. **Hàm mục tiêu:** Cùng reduction (`mean`/tổng), sample weighting, masks và penalty; không vô tình đổi thang gradient.
4. **Optimizer:** So GD/SGD cơ bản bằng cùng công thức cập nhật; khi muốn so momentum hoặc Adam, lập thí nghiệm khác.
5. **Learning rate:** Có thể chạy **cùng learning rate** để xem tác động trực tiếp của batch, và chạy thêm **điều chỉnh learning rate công bằng trên validation** cho từng batch để đánh giá hiệu năng tốt nhất có thể đạt.
6. **Ngân sách và điều kiện dừng:** Báo rõ số epoch, optimizer steps, examples/tokens seen, thời gian và quy tắc chọn checkpoint.
7. **Phần cứng và độ chính xác số học:** Giữ GPU/CPU, dtype, precision, số worker nạp dữ liệu và cách đo thời gian nhất quán.

### 12.2. Không nên chỉ nhìn một loại đồ thị

Có ít nhất ba đồ thị hữu ích:

1. **Train/validation loss theo optimizer step:** Cho biết một bước tối ưu tác động ra sao.
2. **Validation metric theo examples seen hoặc epochs:** Cho biết hiệu quả sử dụng dữ liệu.
3. **Validation metric theo thời gian thực:** Cho biết cấu hình nào đạt mục tiêu nhanh hơn trên thiết bị đang xét.

Thêm biểu đồ **gradient norm** hoặc độ biến động loss theo batch khi nghi có gradient nhiễu hoặc learning rate không phù hợp. Nếu một cấu hình đạt accuracy cao hơn nhưng tốn nhiều thời gian và VRAM hơn, cần mô tả rõ đánh đổi thay vì chỉ xếp hạng bằng accuracy.

### 12.3. Mẫu bảng kết quả cần điền sau khi chạy

| Cấu hình | Batch | LR | Epoch | Steps | Samples seen | Thời gian | Peak VRAM | Validation metric | Seed |
|---|---:|---:|---:|---:|---:|---|---|---|---:|
| G1 | \(N\) | *điền* | *điền* | *đếm* | *đếm* | *đo* | *đo* | *đo* | *điền* |
| G2 | 1 | *điền* | *điền* | *đếm* | *đếm* | *đo* | *đo* | *đo* | *điền* |
| G3 | 16 | *điền* | *điền* | *đếm* | *đếm* | *đo* | *đo* | *đo* | *điền* |
| G4 | 64 | *điền* | *điền* | *đếm* | *đếm* | *đo* | *đo* | *đo* | *điền* |

Các ô "*đo*" là **giá trị cần lấy từ thí nghiệm thực**, không phải dữ liệu đã được kiểm chứng sẵn. Chạy nhiều seed nếu chênh lệch nhỏ hoặc kết quả nhạy với khởi tạo.

## 13. Các lỗi thường gặp khi huấn luyện mini-batch

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và sửa |
|---|---|---|
| Model không học hoặc loss tăng bất thường | Gradient sai, learning rate quá cao, dữ liệu/nhãn không khớp. | Chạy thử trên một batch rất nhỏ; kiểm tra gradient, shape, range của đầu ra. |
| Batch cuối được gán trọng số sai | Cố chia loss cho batch size cấu hình thay vì kích thước thực tế. | Dùng mean loss trên số mẫu/token hợp lệ; log kích thước batch cuối. |
| Loss epoch lệch khi `drop_last=False` | Lấy trung bình các mean loss theo batch không có trọng số. | Tính tổng `loss.item()*B_t` chia cho tổng số mẫu; tách train-log khỏi evaluation. |
| Bỏ `zero_grad()` | Gradient các batch cộng dồn ngoài chủ đích. | Đặt `zero_grad` trước `backward`; nếu accumulation thì chuẩn hóa và đặt step theo cửa sổ. |
| Batch size tăng nhưng không đổi thời gian hội tụ như mong đợi | Số steps/epoch, learning rate và throughput đều thay đổi. | So theo steps, mẫu đã xem và thời gian, không chỉ epoch. |
| OOM trên GPU | Micro-batch quá lớn hoặc activation/optimizer states lớn. | Giảm micro-batch, accumulation, mixed precision hoặc checkpointing có đo lường. |
| Loss biến động theo thứ tự dữ liệu | Không shuffle hoặc dữ liệu được sắp theo lớp/ngày/người nói. | Shuffle train khi phù hợp, ghi seed và kiểm tra sampling. |
| Model dùng BN cho kết quả khác khi đổi batch | Thống kê BatchNorm phụ thuộc batch/micro-batch. | So `train()`/`eval()`, thử norm phù hợp và báo rõ setup. |
| Token padding làm thang gradient sai | Mean loss bao gồm padding hoặc micro-batch có số token khác nhau. | Dùng loss mask và tổng số token hợp lệ. |
| Đánh giá test cải thiện nhưng không lặp lại được | Test bị dùng để chọn hyperparameter hoặc nhiễu seed. | Chọn bằng validation, giữ test cuối, ghi cấu hình và chạy nhiều seed. |

### 13.1. Phân biệt data randomness với model randomness

Xáo trộn batch là một nguồn ngẫu nhiên, nhưng còn **khởi tạo trọng số**, **dropout**, **augmentation**, **neighbor sampling**, **các kernel bất định trên GPU**. Muốn kiểm tra tác động của batch size:

- Đặt seed cho các nguồn ngẫu nhiên có thể kiểm soát.
- Ghi môi trường, phiên bản thư viện và cấu hình thực nghiệm.
- Tránh kỳ vọng kết quả giống từng bit trên mọi GPU/framework chỉ vì cùng seed.
- Chạy nhiều lần và báo mức phân tán khi cần kết luận về chất lượng mô hình.

## 14. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tính gradient và bước cập nhật

Có bốn mẫu \(x_i=1\) và \(y_i\in\{1,3,5,7\}\); mô hình \(\hat y=\theta x\), loss từng mẫu \(\tfrac12(\theta x-y)^2\). Khởi tạo \(\theta=0\), \(\eta=0{,}1\).

1. Tính gradient full-batch và tham số sau **một** cập nhật full-batch.
2. Nếu chỉ lấy mẫu nhãn \(7\), tính gradient và tham số sau **một** cập nhật SGD.
3. Nếu lấy mini-batch hai nhãn \(1,3\), tính gradient và tham số sau **một** cập nhật.
4. Vì sao không thể gọi ba tham số sau cập nhật là ba bước liên tiếp của một lần train?

### Bài 2 — Đếm optimizer steps và batch cuối

Tập train có \(N=250\) mẫu; thử \(B\in\{1,32,64,250\}\), mỗi epoch duyệt đủ tập, không dùng accumulation, `drop_last=False`.

1. Tính số optimizer steps/epoch của từng cấu hình.
2. Với \(B=32\), batch cuối có bao nhiêu mẫu?
3. Nếu một lần train có 5 epoch với \(B=64\), tổng số mẫu đã xử lý và tổng optimizer steps là bao nhiêu?

### Bài 3 — Learning rate trên hàm bậc hai

Cho \(J(\theta)=\frac12(\theta-3)^2\), \(\theta_0=0\).

1. Tính \(\theta_1\) và \(J(\theta_1)\) với \(\eta=0{,}2\).
2. Tính \(\theta_1,\theta_2\) với \(\eta=2\); giải thích hiện tượng.
3. Từ truy hồi \(\theta_{t+1}-3=(1-\eta)(\theta_t-3)\), suy ra khoảng \(\eta\) hội tụ trong ví dụ này.

### Bài 4 — Tính loss epoch đúng khi batch không đều

Một epoch gồm hai batch: batch đầu 4 mẫu có **mean loss = 2**, batch cuối 2 mẫu có **mean loss = 5**.

1. Trung bình đơn giản của hai mean loss bằng bao nhiêu?
2. Mean loss có trọng số theo 6 mẫu là bao nhiêu?
3. Vì sao giá trị thứ hai vẫn chưa chắc là loss của toàn bộ train ở cùng một bộ tham số cuối epoch?

### Bài 5 — Gradient accumulation

Bạn có ba micro-batch với số mẫu \(4,4,2\), mỗi micro-batch có mean gradient lần lượt \(g_1=1\), \(g_2=3\), \(g_3=5\) (giả sử gradient vô hướng của cùng một tham số và **cùng tham số mô hình**).

1. Tính gradient đúng nếu mục tiêu là mean trên cả 10 mẫu.
2. Điều gì xảy ra nếu lấy trung bình đều \(g_1,g_2,g_3\)?
3. Nếu dùng BatchNorm, gradient accumulation có bảo đảm mô hình giống với chạy một batch 10 mẫu không?

### Bài 6 — Thiết kế thực nghiệm theo thời gian

Bạn huấn luyện mạng dự báo nhu cầu điện theo ngày, dùng cửa sổ 30 ngày quá khứ để dự đoán ngày kế tiếp. Dữ liệu có nhiều cửa sổ chồng lấn. Một nhóm đề xuất xáo trộn ngẫu nhiên **toàn bộ** cửa sổ rồi chia train/validation/test theo tỷ lệ 80/10/10.

1. Vì sao cách chia đó có thể làm đánh giá không phản ánh dự báo tương lai?
2. Đề xuất cách chia và cách shuffle **trong train**.
3. Nếu so \(B=1,16,64\), cần báo những thước đo nào để kết luận khách quan?

### Bài 7 — Thực hành với mã NumPy/PyTorch

Chạy ví dụ NumPy ở mục 7 và PyTorch ở mục 8, sau đó:

1. Thay \(B=16\) bằng \(B=32\) và \(B=200\) (trong ví dụ NumPy), ghi **số steps, tham số cuối và validation loss**.
2. Thay learning rate \(0{,}1\) bằng \(0{,}01\) rồi quan sát tốc độ giảm loss, giữ các điều kiện khác.
3. Ở PyTorch, bật và tắt `drop_last`, kiểm tra số batch và số mẫu đã được dùng mỗi epoch.
4. Vẽ hoặc lập bảng validation loss theo **steps** và **epochs**; giải thích vì sao hai cách nhìn có thể dẫn đến nhận xét khác nhau.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Gradient đầy đủ \((-1-3-5-7)/4=-4\), cập nhật \(\theta=0{,}4\). Với nhãn 7, gradient \(-7\), \(\theta=0{,}7\). Với batch nhãn 1 và 3, gradient \((-1-3)/2=-2\), \(\theta=0{,}2\). Tất cả dùng \(\theta_0=0\); để có bước tiếp theo phải tính gradient tại tham số vừa cập nhật của **cùng một run**.

**Bài 2.** Với \(\lceil250/B\rceil\): \(B=1\) có 250 steps, \(B=32\) có 8 steps, \(B=64\) có 4 steps, \(B=250\) có 1 step. Với \(B=32\), 7 batch đầy đủ dùng 224 mẫu, batch cuối **26**. Với \(B=64\), 5 epoch xử lý \(5\times250=1.250\) mẫu-lượt, có \(5\times4=20\) optimizer steps.

**Bài 3.** Với \(\eta=0{,}2\), \(\theta_1=0{,}6\), \(J(\theta_1)=2{,}88\). Với \(\eta=2\), \(\theta_1=6\), \(\theta_2=0\), dao động không giảm biên độ. Truy hồi cho \(|1-\eta|<1\), tức **\(0<\eta<2\)**, là điều kiện hội tụ trong bài bậc hai này khi bắt đầu ngoài nghiệm.

**Bài 4.** Trung bình đều hai batch là \((2+5)/2=3{,}5\); trung bình theo số mẫu \((4\times2+2\times5)/6=3\). Nếu mô hình được cập nhật sau batch đầu, hai loss được tính ở các tham số khác nhau, không phải cùng \(J(\theta_{\mathrm{cuối\ epoch}})\).

**Bài 5.** Gradient đúng: \((4\times1+4\times3+2\times5)/10=26/10=2{,}6\). Trung bình đều là \((1+3+5)/3=3\), gán trọng số quá cao cho micro-batch chỉ có hai mẫu. BatchNorm vẫn tính thống kê theo từng micro-batch, nên không có bảo đảm tương đương chạy batch 10 mẫu.

**Bài 6.** Các cửa sổ gần nhau có dữ liệu lịch sử và nhãn rất liên quan; chia ngẫu nhiên có thể đưa ví dụ gần tương lai vào train và tạo ước lượng lạc quan. Dùng chia **theo mốc thời gian**, với validation/test là các giai đoạn sau train, kiểm soát thông tin có sẵn ở thời điểm dự báo; có thể shuffle **những cửa sổ train hợp lệ** trong khi không trộn dữ liệu các giai đoạn. Báo validation MAE/RMSE theo horizon, samples seen, optimizer steps, thời gian huấn luyện, peak memory và nhiều seed nếu cần.

**Bài 7.** Không có một bộ số thực nghiệm cố định được cung cấp; người học phải chạy mã và ghi kết quả. Với \(N=200\), 80 epoch: \(B=32\) có \(80\times7=560\) bước; \(B=200\) có \(80\) bước. Các con số loss/tham số phụ thuộc điều kiện chạy và cần được đo chứ không tự suy từ batch size.

</details>

## 15. Checklist trước khi kết luận một phương pháp tối ưu tốt hơn

- [ ] Loss train được định nghĩa rõ: trung bình hay tổng, có mask/trọng số/điều chuẩn hay không.
- [ ] Đã phân biệt **SGD một mẫu** và **mini-batch SGD**, đồng thời ghi batch size thực tế, batch cuối và `drop_last`.
- [ ] Gradient được tính với **tham số hiện tại** rồi mới cập nhật; không quên `zero_grad` nếu không accumulation.
- [ ] Learning rate và lịch điều chỉnh được ghi rõ, không mặc định quy tắc scale khi tăng batch.
- [ ] Nếu accumulation, loss được chuẩn hóa theo **tổng mẫu/token hợp lệ** và optimizer step chỉ xảy ra sau cửa sổ accumulation.
- [ ] Với BatchNorm/Dropout, đã xét việc đổi batch size có thể đổi hành vi mô hình.
- [ ] Split và sampling phản ánh loại dữ liệu; không rò rỉ giữa train/validation/test.
- [ ] Có đủ thông tin để tái lập: seed, phiên bản framework, kiến trúc, optimizer, batch, precision, thiết bị.
- [ ] Kết quả được so theo **epochs, steps, dữ liệu đã xử lý và thời gian**, không chỉ bằng một đường train loss.
- [ ] Đánh giá bằng validation/test phù hợp, có phân tích độ biến động nếu chênh lệch giữa phương pháp nhỏ.

**Tóm lại:** Full-batch GD dùng tất cả dữ liệu để tìm một gradient mỗi bước; SGD một mẫu cập nhật từ một mẫu; mini-batch SGD ước lượng gradient từ một nhóm mẫu rồi cập nhật. Cả ba đều dựa trên **gradient của hàm mục tiêu**, nhưng khác phương sai, số bước cập nhật, chi phí phần cứng và động học tối ưu. Khi triển khai deep learning thực tế, hiểu rõ **đơn vị mẫu, cách lấy batch, quy mô loss, learning rate và quy tắc đánh giá** là điều kiện để so sánh khoa học thay vì chỉ chạy được mô hình.
