# Phân biệt L2 regularization với decoupled weight decay

Khi huấn luyện mạng nơ-ron, ta thường muốn mô hình học tốt trên dữ liệu mới thay vì chỉ giảm loss của tập train. Hai kỹ thuật xuất hiện rất thường xuyên trong cấu hình optimizer là **L2 regularization** và **weight decay**. Chúng đều có thể làm giảm độ lớn trọng số, nhưng **không luôn tương đương về phép cập nhật tham số**, đặc biệt khi dùng momentum hay các optimizer thích nghi như Adam.

Trong module **AI_DEEP_LEARNING**, sự khác biệt này ảnh hưởng đến thực nghiệm trên mạng ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Chẳng hạn, việc chuyển từ SGD sang AdamW hoặc đổi chính sách weight decay cho embedding, bias và tham số normalization có thể làm thay đổi cả quỹ đạo huấn luyện lẫn metric validation. Bài học tập trung vào cách đọc công thức, nhận diện ý nghĩa của siêu tham số và kiểm chứng bằng mã PyTorch.

Sau bài học, người học có thể:

- Viết đúng hàm mục tiêu và gradient khi dùng L2 regularization.
- Chứng minh L2 penalty và weight decay trực tiếp tương đương với **SGD cơ bản**, trong một quy ước hệ số xác định.
- Giải thích vì sao **coupled L2** và **decoupled weight decay** khác nhau dưới momentum hoặc Adam.
- Phân biệt cách dùng `torch.optim.SGD`, `torch.optim.Adam` và `torch.optim.AdamW`, đồng thời đọc đúng `weight_decay` trong từng trường hợp.
- Thiết kế nhóm tham số có/không có decay, theo dõi learning rate và thực nghiệm có đối chứng.
- Chẩn đoán lỗi phổ biến như nhân đôi penalty, dùng sai hệ số \(1/2\), áp dụng decay cho tham số không mong muốn hoặc so sánh các optimizer không công bằng.

## 1. Vì sao phải phân biệt hai khái niệm?

**Regularization** là tên chung cho những kỹ thuật tác động vào quá trình học nhằm hỗ trợ khả năng tổng quát hóa. L2 regularization là cách **thêm một khoản phạt vào hàm mục tiêu**. Weight decay mô tả **phép làm co tham số trong bước cập nhật**. Trong một số điều kiện, hai cách cho cùng phép toán; ngoài các điều kiện ấy, chúng tạo ra những động lực học khác nhau.

Giả sử bộ dữ liệu train là \(\mathcal{D}\), mô hình có tham số \(\boldsymbol{\theta}\in\mathbb{R}^d\), và loss dữ liệu là:

\[
\mathcal{L}_{\mathrm{data}}(\boldsymbol{\theta})
=\frac{1}{N}\sum_{i=1}^{N}
\ell\bigl(f_{\boldsymbol{\theta}}(\boldsymbol{x}_i),y_i\bigr).
\]

Ta dùng các ký hiệu:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| \(\boldsymbol{\theta}_t\) | Vector tham số ở đầu bước cập nhật \(t\). |
| \(\boldsymbol{g}_t\) | Gradient của **loss dữ liệu**, chưa thêm penalty: \(\nabla_{\boldsymbol{\theta}}\mathcal{L}_{\mathrm{data}}\). |
| \(\eta_t>0\) | Learning rate tại bước \(t\). |
| \(\lambda\geq0\) | Hệ số L2 penalty hoặc weight decay theo quy ước đang xét. |
| \(\boldsymbol{m}_t,\boldsymbol{v}_t\) | Trạng thái moment bậc nhất, bậc hai của một optimizer thích nghi. |
| \(I\) | Ma trận đơn vị, khi cần xét gradient theo vector. |

Trong thực hành, \(\boldsymbol{g}_t\) thường là gradient trên một mini-batch. Các công thức vẫn giữ ý nghĩa nếu thay gradient toàn bộ train bằng gradient của batch đang xử lý.

### 1.1. Trực giác hình học

Penalty L2 ưu tiên các nghiệm có chuẩn Euclid nhỏ:

\[
\lVert\boldsymbol{\theta}\rVert_2^2
=\sum_{j=1}^{d}\theta_j^2.
\]

Nếu hai bộ trọng số có loss dữ liệu gần nhau, nghiệm có tổng bình phương trọng số nhỏ hơn sẽ chịu khoản phạt L2 nhỏ hơn. Nhưng **trọng số nhỏ không tự bảo đảm mô hình tổng quát hóa tốt**: kết quả còn phụ thuộc dữ liệu, kiến trúc, chuẩn hóa, tham số nào chịu phạt và các kỹ thuật regularization khác.

**Ví dụ:** với hai vector trọng số \((3,4)\) và \((1,1)\), bình phương chuẩn L2 lần lượt là \(25\) và \(2\). Với cùng hệ số phạt, vector thứ hai chịu penalty nhỏ hơn. Tuy nhiên, nếu vector thứ nhất dự đoán dữ liệu tốt hơn đáng kể, tổng mục tiêu vẫn có thể ưu tiên nó.

## 2. L2 regularization: thay đổi hàm mục tiêu

### 2.1. Định nghĩa và quy ước hệ số

Ta dùng **quy ước có hệ số \(\tfrac12\)**:

\[
\boxed{
\mathcal{J}(\boldsymbol{\theta})
=\mathcal{L}_{\mathrm{data}}(\boldsymbol{\theta})
+\frac{\lambda}{2}\lVert\boldsymbol{\theta}\rVert_2^2
}.
\]

Vì

\[
\nabla_{\boldsymbol{\theta}}
\left(\frac{\lambda}{2}
\lVert\boldsymbol{\theta}\rVert_2^2\right)
=\lambda\boldsymbol{\theta},
\]

nên gradient dùng để cập nhật là:

\[
\boxed{
\nabla\mathcal{J}(\boldsymbol{\theta}_t)
=\boldsymbol{g}_t+\lambda\boldsymbol{\theta}_t
}.
\]

Nếu tài liệu hoặc thư viện định nghĩa penalty là **\(\lambda\lVert\boldsymbol{\theta}\rVert_2^2\)** mà không chia hai, đạo hàm là **\(2\lambda\boldsymbol{\theta}\)**. Vì vậy không thể so sánh hai giá trị \(\lambda\) chỉ dựa vào tên tham số: cần xem quy ước của công thức và cách framework thực thi.

### 2.2. Tác dụng lên nghiệm và đạo hàm

Gradient L2 kéo các tham số về gần 0 theo độ lớn của từng tham số. Đối với một trọng số \(\theta_j\), thành phần penalty là \(\lambda\theta_j\). Tham số càng lớn về trị tuyệt đối sẽ chịu lực kéo càng mạnh.

Một lưu ý quan trọng: penalty L2 thường được áp dụng cho **một tập con tham số**, ví dụ ma trận kernel của Linear/Conv, chứ không nhất thiết cho toàn bộ bias, tham số affine của normalization hoặc embedding. Khi chỉ phạt tập \(S\), hàm mục tiêu là:

\[
\mathcal{J}
=\mathcal{L}_{\mathrm{data}}
+\frac{\lambda}{2}
\sum_{j\in S}\theta_j^2.
\]

Ngoài tập \(S\), gradient **không** có hạng \(\lambda\theta_j\). Việc chọn tập nào chịu regularization là một phần của thiết kế thực nghiệm, không phải chi tiết có thể bỏ qua.

### 2.3. L2 và góc nhìn xác suất

Với một hàm loss tương ứng negative log-likelihood và các giả định thích hợp, penalty bình phương có thể được xem như ưu tiên nghiệm gần 0 theo prior Gaussian trên trọng số. Đây là cách diễn giải về **hàm mục tiêu có penalty**, không có nghĩa mọi optimizer sử dụng weight decay đều đang tối ưu đúng cùng một mục tiêu MAP. Đặc biệt, decoupled weight decay cùng Adam không thể suy diễn đơn giản thành Adam áp dụng trên một hàm mục tiêu L2 duy nhất với cùng \(\lambda\).

## 3. SGD cơ bản: khi nào L2 bằng weight decay?

### 3.1. Cập nhật SGD với L2 penalty

SGD thông thường, không momentum và không phép tiền điều kiện, áp dụng:

\[
\begin{aligned}
\boldsymbol{\theta}_{t+1}
&=\boldsymbol{\theta}_{t}
-\eta_t\nabla\mathcal{J}(\boldsymbol{\theta}_t)\\
&=\boldsymbol{\theta}_{t}
-\eta_t(\boldsymbol{g}_t+\lambda\boldsymbol{\theta}_t)\\
&=(1-\eta_t\lambda)\boldsymbol{\theta}_{t}
-\eta_t\boldsymbol{g}_t.
\end{aligned}
\]

Công thức cuối có hai phần:

1. **Co trọng số cũ:** nhân \(\boldsymbol{\theta}_t\) với \(1-\eta_t\lambda\).
2. **Cập nhật gradient dữ liệu:** trừ \(\eta_t\boldsymbol{g}_t\).

Nếu áp dụng trực tiếp phép co và cập nhật gradient dữ liệu:

\[
\boxed{
\boldsymbol{\theta}_{t+1}
=\boldsymbol{\theta}_t-\eta_t\boldsymbol{g}_t
-\eta_t\lambda\boldsymbol{\theta}_t
},
\]

ta thu được **chính xác cùng cập nhật** như SGD với L2 penalty ở trên, nếu dùng cùng \(\boldsymbol{\theta}_t\), \(\boldsymbol{g}_t\), \(\eta_t\), \(\lambda\) và cùng tập tham số chịu phạt.

Đây là lý do trong tài liệu về SGD truyền thống, “L2 regularization” và “weight decay” đôi khi được dùng gần như đồng nghĩa. Nhưng phép tương đương này **không tự động mở rộng** sang mọi optimizer.

### 3.2. Ví dụ tính tay một bước

Cho một trọng số \(\theta_t=2\), gradient của loss dữ liệu \(g_t=0.5\), learning rate \(\eta_t=0.1\) và hệ số \(\lambda=0.1\).

**Cách A — L2 penalty:**

\[
g_t^{\mathrm{L2}}=0.5+0.1\cdot2=0.7,
\qquad
\theta_{t+1}=2-0.1\cdot0.7=\boxed{1.93}.
\]

**Cách B — weight decay trực tiếp:**

\[
\theta_{t+1}
=2-0.1\cdot0.5-0.1\cdot0.1\cdot2
=2-0.05-0.02=\boxed{1.93}.
\]

Kết quả trùng nhau. Nếu \(\lambda=0\), cả hai trở thành SGD không phạt; nếu \(\boldsymbol{g}_t=\boldsymbol{0}\), SGD với decay vẫn co trọng số theo hệ số \(1-\eta_t\lambda\), miễn optimizer thực sự thực hiện bước cập nhật đối với tham số đó.

### 3.3. Điều kiện của phép co

Khi \(0<\eta_t\lambda<1\), hệ số \(1-\eta_t\lambda\) thuộc \((0,1)\), nên phép decay làm giảm trị tuyệt đối của trọng số khi bỏ qua gradient dữ liệu. Nếu \(\eta_t\lambda\) quá lớn, hệ số có thể bằng 0 hoặc âm; thuật ngữ “weight decay” không còn mô tả đúng một phép co ổn định. Trong thực hành, \(\eta_t\lambda\) thường được chọn đủ nhỏ.

**Learning rate ảnh hưởng trực tiếp đến mức co.** Với learning rate biến thiên theo lịch, mỗi bước có hệ số decay riêng \(1-\eta_t\lambda\). Nếu chỉ xét decay, sau \(T\) bước:

\[
\boldsymbol{\theta}_T
=\left(\prod_{t=0}^{T-1}(1-\eta_t\lambda)\right)
\boldsymbol{\theta}_0.
\]

Như vậy, cùng \(\lambda\) nhưng số bước cập nhật hoặc lịch learning rate khác nhau có thể tạo tổng lượng decay khác nhau. Không nên coi weight decay là một mức phạt bất biến, độc lập hoàn toàn với quá trình huấn luyện.

## 4. Vì sao momentum và Adam làm hai cách khác nhau?

### 4.1. Momentum: hạng L2 đi vào bộ nhớ optimizer

Với một dạng SGD momentum, đặt \(\mu\in[0,1)\) là hệ số động lượng. Khi dùng **coupled L2**, ta có:

\[
\begin{aligned}
\boldsymbol{v}_{t}
&=\mu\boldsymbol{v}_{t-1}
+(\boldsymbol{g}_{t}+\lambda\boldsymbol{\theta}_{t}),\\
\boldsymbol{\theta}_{t+1}
&=\boldsymbol{\theta}_{t}-\eta_t\boldsymbol{v}_{t}.
\end{aligned}
\]

Hạng \(\lambda\boldsymbol{\theta}_t\) được đưa vào **bộ nhớ động lượng**. Vì vậy, ảnh hưởng của penalty ở bước trước còn xuất hiện trong những cập nhật sau.

Với **decoupled weight decay**, chỉ gradient dữ liệu đi vào momentum:

\[
\begin{aligned}
\boldsymbol{v}_{t}
&=\mu\boldsymbol{v}_{t-1}+\boldsymbol{g}_{t},\\
\boldsymbol{\theta}_{t+1}
&=(1-\eta_t\lambda)\boldsymbol{\theta}_{t}
-\eta_t\boldsymbol{v}_{t}.
\end{aligned}
\]

Hai công thức có thể trùng ở bước đầu nếu \(\boldsymbol{v}_{-1}=0\), nhưng thường **khác từ những bước tiếp theo** vì động lượng của trường hợp coupled đã tích lũy cả thành phần penalty.

### 4.2. Ví dụ momentum hai bước

Để dễ tính, cho gradient dữ liệu không đổi \(g_t=1\), trọng số đầu \(\theta_0=2\), \(\eta=0.1\), \(\lambda=0.1\), \(\mu=0.9\) và vận tốc khởi tạo bằng 0.

**Coupled L2:**

\[
\begin{aligned}
v_0&=1+0.1\cdot2=1.2,\\
\theta_1&=2-0.1\cdot1.2=1.88,\\
v_1&=0.9\cdot1.2+(1+0.1\cdot1.88)=2.268,\\
\theta_2&=1.88-0.1\cdot2.268=\boxed{1.6532}.
\end{aligned}
\]

**Decoupled decay:**

\[
\begin{aligned}
v_0&=1,\qquad
\theta_1=(1-0.01)\cdot2-0.1\cdot1=1.88,\\
v_1&=0.9\cdot1+1=1.9,\\
\theta_2&=(1-0.01)\cdot1.88-0.1\cdot1.9
=\boxed{1.6712}.
\end{aligned}
\]

Ở bước đầu hai cách cùng cho \(1.88\), nhưng ở bước thứ hai chênh lệch \(1.6712-1.6532=0.018\). Đây là ví dụ cơ học cập nhật, không phải một thử nghiệm tổng quát hóa trên dữ liệu.

### 4.3. Adam: tiền điều kiện theo từng tham số

Adam dùng hai trạng thái để điều chỉnh hướng và độ lớn cập nhật. Với gradient đầu vào \(\boldsymbol{q}_t\), một dạng Adam thông dụng có:

\[
\begin{aligned}
\boldsymbol{m}_t
&=\beta_1\boldsymbol{m}_{t-1}
+(1-\beta_1)\boldsymbol{q}_t,\\
\boldsymbol{v}_t
&=\beta_2\boldsymbol{v}_{t-1}
+(1-\beta_2)\boldsymbol{q}_t^{\,2},\\
\widehat{\boldsymbol{m}}_t
&=\frac{\boldsymbol{m}_t}{1-\beta_1^t},
\qquad
\widehat{\boldsymbol{v}}_t
=\frac{\boldsymbol{v}_t}{1-\beta_2^t},\\
\boldsymbol{\theta}_{t+1}
&=\boldsymbol{\theta}_t
-\eta_t\frac{\widehat{\boldsymbol{m}}_t}
{\sqrt{\widehat{\boldsymbol{v}}_t}+\epsilon}.
\end{aligned}
\]

Các phép bình phương, căn, chia được hiểu **theo từng phần tử**; \(\epsilon>0\) giúp ổn định số học. Khác SGD, Adam điều chỉnh bước đi ở từng tọa độ dựa trên lịch sử gradient.

Nếu **gộp L2 penalty vào gradient**, đặt:

\[
\boxed{\boldsymbol{q}_t
=\boldsymbol{g}_t+\lambda\boldsymbol{\theta}_t}.
\]

Cả \(\boldsymbol{m}_t\) và \(\boldsymbol{v}_t\) đều nhận thành phần regularization. Hạng phạt được trộn vào hệ thống điều chỉnh bước của Adam; vì thế không thể tách đơn giản ra thành một hệ số co chung \(1-\eta_t\lambda\) cho trọng số.

### 4.4. AdamW: decoupled weight decay

**AdamW** tách riêng hai hoạt động:

1. Tính moment và bước Adam chỉ bằng gradient của **loss dữ liệu** \(\boldsymbol{g}_t\).
2. Co trọng số bằng weight decay trực tiếp, không đưa \(\lambda\boldsymbol{\theta}_t\) vào moment.

Với công thức Adam đơn giản hóa (chưa xét biến thể AMSGrad, maximize, v.v.):

\[
\boxed{
\boldsymbol{\theta}_{t+1}
=(1-\eta_t\lambda)\boldsymbol{\theta}_t
-\eta_t
\frac{\widehat{\boldsymbol{m}}_t^{(\mathrm{data})}}
{\sqrt{\widehat{\boldsymbol{v}}_t^{(\mathrm{data})}}+\epsilon}
}.
\]

Ký hiệu “data” nhấn mạnh rằng hai moment chỉ được cập nhật từ \(\boldsymbol{g}_t\). Phép decay sử dụng \(\boldsymbol{\theta}_t\) **trước bước cập nhật**, không dùng trọng số sau bước Adam để thay cho nó trong công thức này.

~~~mermaid
flowchart LR
    X["Loss dữ liệu"] --> G["Gradient g"]
    G --> C["Coupled Adam: q = g + λθ"]
    G --> W["AdamW: chỉ g"]
    C --> CM["Moment m, v nhận cả g và L2"]
    W --> WM["Moment m, v chỉ nhận gradient dữ liệu"]
    WM --> A["Bước Adam"]
    T["Tham số cũ θ"] --> D["Decay: −ηλθ"]
    A --> SUM((" + "))
    D --> SUM
    SUM --> N["Tham số mới"]
    CM --> COUT["Cập nhật Adam coupled"]
~~~

Từ **decoupled** ở đây nghĩa là **tách decay ra khỏi gradient được đưa vào các moment của optimizer**. Nó **không** có nghĩa weight decay hoàn toàn độc lập với learning rate: trong công thức AdamW thông dụng, hạng co vẫn chứa \(\eta_t\lambda\). Ưu điểm là decay không bị biến đổi bởi phép chia cho ước lượng moment bậc hai theo từng tọa độ.

### 4.5. Ví dụ số: khác ngay ở bước đầu của Adam

Giả sử một tham số \(\theta_0=2\), gradient dữ liệu \(g_1=0.5\), learning rate \(\eta=0.1\), hệ số \(\lambda=0.1\), hai moment ban đầu bằng 0. Để tính tay, tạm bỏ \(\epsilon\) rất nhỏ; bias correction ở bước đầu khiến tỉ số moment của Adam bằng dấu của gradient dương.

**Adam coupled L2:**

\[
q_1=0.5+0.1\cdot2=0.7,
\qquad
\frac{\widehat m_1}{\sqrt{\widehat v_1}}
=\frac{0.7}{\sqrt{0.7^2}}=1,
\]

nên:

\[
\theta_1^{(\mathrm{Adam+L2})}
=2-0.1\cdot1=\boxed{1.90}.
\]

**AdamW decoupled:**

\[
q_1=g_1=0.5,\qquad
\theta_1^{(\mathrm{AdamW})}
=2-0.1\cdot1-0.1\cdot0.1\cdot2
=\boxed{1.88}.
\]

Hai giá trị khác nhau **ngay bước đầu**. Ví dụ cũng cho thấy điểm dễ nhầm: với coupled Adam, việc tăng gradient bởi L2 có thể không làm bước đầu tăng theo cùng tỷ lệ vì Adam chuẩn hóa theo moment bậc hai. Ngược lại, AdamW thực hiện một phép co trực tiếp rõ ràng trên trọng số.

### 4.6. Góc nhìn tiền điều kiện

Một optimizer có phép tiền điều kiện dạng ma trận \(P_t\) (ví dụ ma trận chéo tỷ lệ nghịch độ lớn gradient) có thể được viết khái quát:

\[
\text{Coupled:}\quad
\boldsymbol{\theta}_{t+1}
=\boldsymbol{\theta}_t
-\eta_t P_t
(\boldsymbol{g}_t+\lambda\boldsymbol{\theta}_t).
\]

Nếu coi \(P_t\) cố định tại thời điểm cập nhật, phần penalty hiệu dụng là \(-\eta_t\lambda P_t\boldsymbol{\theta}_t\): các tọa độ bị co theo những hệ số khác nhau. Trong optimizer thích nghi thực, chính \(P_t\) cũng phụ thuộc lịch sử gradient; gộp L2 vào gradient còn ảnh hưởng tới lịch sử ấy.

Với decoupled decay:

\[
\text{Decoupled:}\quad
\boldsymbol{\theta}_{t+1}
=\boldsymbol{\theta}_t
-\eta_tP_t\boldsymbol{g}_t
-\eta_t\lambda\boldsymbol{\theta}_t.
\]

Hạng decay trực tiếp không đi qua \(P_t\). Đây là điểm khác biệt cốt lõi khi đặt L2 và AdamW cạnh nhau.

## 5. Bảng so sánh nhanh

| Tiêu chí | L2 regularization, coupled | Decoupled weight decay |
| --- | --- | --- |
| Định nghĩa | Thêm \(\tfrac\lambda2\|\theta\|^2\) vào objective. | Thêm phép co \(-\eta_t\lambda\theta_t\) vào bước update. |
| Gradient đưa vào optimizer | \(g+\lambda\theta\). | Chỉ \(g\) từ loss dữ liệu. |
| Với SGD cơ bản | Tương đương phép co trọng số trực tiếp. | Tương đương L2 nếu cùng hệ số/quy ước. |
| Với SGD momentum | Penalty được tích lũy trong momentum. | Penalty không đi vào momentum. |
| Với Adam | Penalty đi vào moment bậc nhất và bậc hai. | Decay không đi vào moment; là ý tưởng của AdamW. |
| Quan hệ với learning rate | Penalty trong objective là \(\lambda\); tác động update còn phụ thuộc optimizer và \(\eta_t\). | Hệ số co mỗi bước thông thường là \(1-\eta_t\lambda\). |
| Tính theo từng tọa độ dưới Adam | Bị tác động qua normalization thích nghi. | Decay trực tiếp theo trọng số, ngoài bước thích nghi. |
| Triển khai điển hình | Tính thêm L2 penalty trong loss hoặc dùng optimizer có coupled decay. | Dùng optimizer hỗ trợ decoupled decay, ví dụ AdamW. |
| Lưu ý quan trọng | Không nhầm hệ số \(\lambda\) với \(2\lambda\), tránh phạt hai lần. | Không nhầm việc “decoupled” với không có tác động của learning rate. |

### 5.1. Cách hiểu những tên optimizer

Trong nhiều triển khai PyTorch truyền thống:

- `torch.optim.SGD(weight_decay=...)` cộng \(\lambda\theta\) vào gradient trước khi tính momentum; đây là cách triển khai **coupled penalty**. Nếu không có momentum, update số học tương đương decay trực tiếp.
- `torch.optim.Adam(weight_decay=...)` theo cách dùng coupled truyền thống cộng hạng L2 vào gradient trước khi tích lũy moment. Một số phiên bản có thêm lựa chọn `decoupled_weight_decay`; cần đọc đúng tài liệu và cấu hình phiên bản đang dùng.
- `torch.optim.AdamW(weight_decay=...)` thực hiện **decoupled weight decay**; hạng decay không đi vào moment Adam.

Tên tham số `weight_decay` **không đủ** để suy ra chính xác công thức của mọi optimizer trong mọi framework. Khi thay optimizer, phải kiểm tra tài liệu API, mặc định, nhóm tham số và trạng thái checkpoint, thay vì giả định cùng tên nghĩa là cùng thuật toán.

Ngoài ra, các optimizer có thể có những mặc định khác nhau. Chẳng hạn, nếu thử `SGD`, `Adam` và `AdamW`, nên **chỉ định tường minh** learning rate, weight decay, momentum/betas và các giá trị cần so sánh; không dựa vào mặc định rồi quy mọi khác biệt cho regularization.

## 6. Thực hành PyTorch: kiểm chứng bằng cập nhật thật

Các ví dụ sau cần PyTorch và chạy độc lập trên CPU. Mục đích là kiểm chứng **phép cập nhật**, chưa phải đo chất lượng tổng quát hóa trên dataset thực. Mã dựa trên cách dùng `torch.optim.Adam` với coupled decay truyền thống; nếu phiên bản framework có tùy chọn decoupled cho `Adam`, phải bảo đảm tùy chọn đó đang **tắt** trong phép so sánh coupled.

### 6.1. SGD: thêm L2 vào loss bằng `weight_decay`

Ta định nghĩa loss dữ liệu \(\mathcal L_{\mathrm{data}}(\theta)=\tfrac12(\theta-1)^2\). Hai cách sau bắt đầu từ \(\theta=2\), learning rate \(0.1\), \(\lambda=0.1\) và phải cho cùng kết quả sau một bước.

~~~python
import torch
from torch import nn

lr = 0.1
lam = 0.1


def one_step_sgd(manual_l2):
    theta = nn.Parameter(torch.tensor([2.0]))
    optimizer = torch.optim.SGD(
        [theta],
        lr=lr,
        momentum=0.0,
        weight_decay=0.0 if manual_l2 else lam,
    )
    optimizer.zero_grad(set_to_none=True)
    data_loss = 0.5 * (theta - 1.0).square().sum()

    if manual_l2:
        # Cùng quy ước lambda/2 * ||theta||^2.
        loss = data_loss + (lam / 2.0) * theta.square().sum()
    else:
        # SGD(weight_decay=lam) thêm lambda * theta vào update.
        loss = data_loss

    loss.backward()
    optimizer.step()
    return theta.detach().clone()


from_loss = one_step_sgd(manual_l2=True)
from_optimizer = one_step_sgd(manual_l2=False)

torch.testing.assert_close(
    from_loss, from_optimizer, rtol=0, atol=1e-7
)
print("SGD manual L2:", from_loss.item())
print("SGD weight_decay:", from_optimizer.item())
~~~

Ở đây \(\nabla\mathcal L_{\mathrm{data}}(2)=1\), nên kết quả lý thuyết là:

\[
\theta_1
=2-0.1(1+0.1\cdot2)
=\boxed{1.88}.
\]

Đừng nhầm kết quả \(1.88\) của ví dụ này với ví dụ ở mục 3.2: tại đó gradient dữ liệu được **cho bằng \(0.5\)** nên kết quả là \(1.93\). Hai ví dụ sử dụng gradient khác nhau.

**Cảnh báo:** không vừa cộng penalty thủ công vào loss, vừa đặt `weight_decay=lam` cho chính tham số đó. Việc làm này khiến thành phần L2 được áp dụng **hai lần** trong SGD cơ bản, tương đương dùng hệ số phạt lớn hơn dự định.

### 6.2. Momentum: hai quỹ đạo tách nhau ở bước thứ hai

Để tái hiện ví dụ ở mục 4.2, ta dùng loss dữ liệu \(L_{\mathrm{data}}(\theta)=\theta\), vốn cho gradient không đổi bằng 1. Đây chỉ là hàm để kiểm tra công thức cập nhật, không phải hàm loss phù hợp cho huấn luyện một mô hình dự đoán.

~~~python
def two_steps_momentum(decoupled):
    theta = nn.Parameter(torch.tensor([2.0]))
    optimizer = torch.optim.SGD(
        [theta],
        lr=0.1,
        momentum=0.9,
        weight_decay=0.0 if decoupled else 0.1,
    )
    trajectory = []

    for _ in range(2):
        optimizer.zero_grad(set_to_none=True)
        data_loss = theta.sum()  # Gradient dữ liệu = 1.
        data_loss.backward()

        if decoupled:
            # Co theta cũ, KHÔNG cho penalty vào momentum.
            with torch.no_grad():
                theta.mul_(1.0 - 0.1 * 0.1)

        optimizer.step()
        trajectory.append(theta.item())

    return trajectory


coupled = two_steps_momentum(decoupled=False)
separate = two_steps_momentum(decoupled=True)
print("Momentum coupled:", coupled)
print("Momentum decoupled:", separate)

assert abs(coupled[0] - 1.88) < 1e-5
assert abs(separate[0] - 1.88) < 1e-5
assert abs(coupled[1] - 1.6532) < 1e-5
assert abs(separate[1] - 1.6712) < 1e-5
~~~

Điểm khác biệt không đến từ việc dùng các giá trị siêu tham số khác nhau. Cả hai quy trình cùng \(\eta,\lambda,\mu\), nhưng ở quy trình coupled, decay đã đi vào bộ nhớ momentum. Trong quy trình decoupled, phép co không ảnh hưởng trực tiếp đến bộ nhớ ấy.

### 6.3. Adam và AdamW: khác ngay một bước

Để kiểm tra ví dụ ở mục 4.5, dùng \(L_{\mathrm{data}}(\theta)=\tfrac14(\theta-1)^2\), khi \(\theta=2\) có gradient \(0.5\):

~~~python
def one_step_adaptive(optimizer_class):
    theta = nn.Parameter(torch.tensor([2.0]))
    optimizer = optimizer_class(
        [theta],
        lr=0.1,
        betas=(0.9, 0.999),
        eps=1e-8,
        weight_decay=0.1,
    )
    optimizer.zero_grad(set_to_none=True)
    data_loss = 0.25 * (theta - 1.0).square().sum()
    data_loss.backward()
    optimizer.step()
    return theta.item()


adam_l2 = one_step_adaptive(torch.optim.Adam)
adamw = one_step_adaptive(torch.optim.AdamW)

print("Adam coupled L2:", round(adam_l2, 5))
print("AdamW decoupled:", round(adamw, 5))
assert abs(adam_l2 - 1.90) < 1e-5
assert abs(adamw - 1.88) < 1e-5
~~~

Hai dòng trên sử dụng **cùng** learning rate, betas, epsilon, loss dữ liệu, trọng số đầu và hệ số `weight_decay`. Khác biệt là Adam coupled cho L2 đi qua hệ thống moment; AdamW tách decay khỏi hệ thống ấy.

Lưu ý rằng **kết quả một bước không cho biết optimizer nào sẽ có validation loss thấp hơn** trên bài toán học thực tế. Điều đó phải được kiểm chứng với cùng dữ liệu, nhiều epoch, nhiều seed và cách chọn siêu tham số công bằng.

### 6.4. Quan sát gradient của loss và gradient optimizer

Một khác biệt khi gỡ lỗi là **nơi** xuất hiện thành phần penalty:

- Khi cộng L2 thủ công vào loss rồi gọi `backward()`, trường `parameter.grad` chứa gradient dữ liệu **cộng** \(\lambda\theta\) (đối với tham số bị phạt).
- Với optimizer thực hiện coupled penalty bên trong `step()`, trường `parameter.grad` sau `backward()` thường vẫn hiển thị gradient loss dữ liệu; optimizer mới cộng hạng decay khi xử lý bước cập nhật. Không nên suy ra không có decay chỉ bằng cách nhìn `parameter.grad`.
- Với AdamW, gradient để xây moment là gradient dữ liệu, còn decay được thực hiện ở bước cập nhật và không cần hiển thị thành hạng bổ sung của `parameter.grad`.

Nếu một tham số có `grad is None` vì không tham gia phép tính hoặc do zeroing không thích hợp, nhiều optimizer PyTorch bỏ qua update cho tham số đó, **kể cả weight decay**. `grad` bằng tensor 0 và `grad is None` không luôn tương đương. Khi phân tích một bước cập nhật, hãy xác minh tham số có thực sự thuộc nhóm được optimizer xử lý.

## 7. Cấu hình đúng weight decay trên tham số mạng

### 7.1. Nhóm decay và no-decay

Nhiều mô hình dùng chính sách:

- **Decay:** trọng số ma trận của các lớp Linear/Conv.
- **Không decay:** bias, tham số scale/shift của LayerNorm/BatchNorm và đôi khi những vector tham số đặc biệt khác.

Đây là **quy ước thực nghiệm phổ biến**, không phải định lý rằng mọi bias hay normalization weight đều phải được loại khỏi regularization. Chẳng hạn embedding có thể cần một chính sách riêng theo kiến trúc và quy mô dữ liệu.

Ví dụ PyTorch với một MLP đơn giản:

~~~python
import torch
from torch import nn

model = nn.Sequential(
    nn.Linear(20, 64),
    nn.LayerNorm(64),
    nn.GELU(),
    nn.Linear(64, 2),
)

decay_params = []
no_decay_params = []
decay_names = []
no_decay_names = []

for name, param in model.named_parameters():
    if not param.requires_grad:
        continue
    if param.ndim >= 2:
        # Heuristic: ma trận trọng số có decay.
        decay_params.append(param)
        decay_names.append(name)
    else:
        # Vector bias và scale/shift của normalization.
        no_decay_params.append(param)
        no_decay_names.append(name)

assert len(decay_names) + len(no_decay_names) == sum(
    1 for p in model.parameters() if p.requires_grad
)

optimizer = torch.optim.AdamW(
    [
        {"params": decay_params, "weight_decay": 0.01},
        {"params": no_decay_params, "weight_decay": 0.0},
    ],
    lr=3e-4,
    betas=(0.9, 0.999),
    eps=1e-8,
)

print("Decay:", decay_names)
print("No decay:", no_decay_names)
~~~

Với mô hình trên, heuristic dựa vào `param.ndim` là đủ minh họa: các kernel Linear có ít nhất hai chiều, còn bias và tham số LayerNorm là một chiều. **Không áp dụng máy móc** heuristic này cho mọi mô hình: embedding thường cũng là ma trận hai chiều; nếu muốn loại embedding khỏi decay, cần dùng thông tin tên module hoặc loại tham số thay vì chỉ kiểm tra số chiều.

Một số yêu cầu bổ sung khi tạo parameter groups:

1. Mỗi tham số được tối ưu phải thuộc **đúng một** nhóm.
2. Không nhầm số lượng tên với số lượng tensor nếu mô hình dùng tham số chia sẻ.
3. Khi freeze/unfreeze layer, tạo hoặc cập nhật nhóm tham số có chủ đích; optimizer state cũng cần được quản lý.
4. Khi nạp checkpoint, bảo đảm cấu trúc và thứ tự parameter groups tương thích, đặc biệt nếu thay đổi tập tham số được fine-tune.

### 7.2. Thế nào là “đúng hệ số”?

Giả sử objective L2 dùng hệ số \(\tfrac\lambda2\), còn `AdamW(weight_decay=lambda_)` dùng decay trực tiếp. Hai \(\lambda\) có thể được ghi cùng ký hiệu nhưng **không nên xem là tương đương về regularization hiệu dụng** dưới Adam. Nếu chuyển từ coupled Adam sang AdamW, hãy **tune lại** weight decay và learning rate trên validation; không chỉ giữ nguyên \(\lambda\) rồi mong quỹ đạo cập nhật tương đương.

Với lịch learning rate, hệ số co trên mỗi bước phụ thuộc \(\eta_t\). Với gradient accumulation, optimizer thực hiện ít bước hơn so với việc cập nhật sau mọi micro-batch; số lần decay cũng giảm theo. Cùng \(\lambda\) và cùng số epoch nhưng batch size, accumulation hay scheduler khác có thể tạo mức regularization khác nhau.

### 7.3. L2, loss hiển thị và log thực nghiệm

Nếu cộng penalty vào loss, cần phân biệt:

\[
\mathcal{J}
=\underbrace{\mathcal{L}_{\mathrm{data}}}_{\text{loss dự đoán}}
+\underbrace{\frac{\lambda}{2}
\lVert\boldsymbol{\theta}_S\rVert_2^2}_{\text{L2 penalty}}.
\]

Hãy log **data loss**, **penalty** và **tổng objective** riêng nếu dùng L2, để có thể đối chiếu với mô hình dùng AdamW (nơi decay thường không được tính vào loss báo cáo). Chỉ so sánh “training loss” của hai run mà không biết một bên có tính penalty hay không sẽ dẫn đến kết luận sai.

Với AdamW, có thể log thêm chuẩn tham số \(\|\theta_S\|_2\), learning rate thực tế, weight decay theo nhóm và metric validation. Chuẩn tham số nhỏ hơn **không tự động** chứng minh mô hình tốt hơn: nó chỉ là một dấu hiệu liên quan đến tác động decay.

## 8. Thí nghiệm có đối chứng: Adam coupled và AdamW

Một đoạn mã chứng minh công thức cập nhật là cần thiết, nhưng không đủ để quyết định chọn optimizer cho mô hình. Ta cần một thí nghiệm có dữ liệu train, validation, test và tiêu chí chọn rõ ràng.

### 8.1. Giao thức so sánh

Để cô lập sự khác biệt về cách xử lý weight decay, hãy giữ cố định:

- Dữ liệu và cách chia train/validation/test, bao gồm quy tắc chia nhóm hoặc thời gian nếu có.
- Kiến trúc, số tham số, khởi tạo và preprocessing.
- Batch size, thứ tự mẫu theo epoch, số epoch và ngân sách huấn luyện.
- Adam betas, epsilon, learning rate ban đầu, lịch learning rate và giá trị \(\lambda\) **ở lượt so sánh công thức ban đầu**.
- Tập tham số chịu decay và cách tính loss dữ liệu.

Sau lượt thử ban đầu cùng \(\lambda\), cần làm thêm thí nghiệm **tuning riêng** cho từng optimizer bằng validation, vì cùng một giá trị số của weight decay không có nghĩa hai thuật toán có regularization tương đương. Tránh kết luận AdamW kém/tốt hơn chỉ từ một \(\lambda\) bất lợi cho một bên.

### 8.2. Ví dụ phân loại nhị phân với dữ liệu tổng hợp

Đoạn mã dưới đây tạo một tập dữ liệu độc lập với 1.800 mẫu và 10 đặc trưng số. Nhãn phụ thuộc quan hệ phi tuyến giữa các cột. Mạng gồm hai lớp ẩn nhỏ và một logit đầu ra; cùng bản khởi tạo được dùng cho hai optimizer. Đây là dữ liệu **tổng hợp**, không có điểm số dự kiến cố định.

~~~python
import copy
import torch
from torch import nn

torch.manual_seed(123)
generator = torch.Generator().manual_seed(123)
X = torch.randn(1800, 10, generator=generator)
noise = 0.1 * torch.randn(1800, generator=generator)
target_score = (
    1.1 * X[:, 0] * X[:, 1]
    - 0.7 * X[:, 2]
    + 0.3 * torch.sin(X[:, 3])
    + noise
)
y = (target_score > 0).float()

# Cách chia chỉ phù hợp vì đây là dữ liệu i.i.d. tổng hợp.
order = torch.randperm(len(X), generator=generator)
train_ids = order[:1200]
val_ids = order[1200:1500]
test_ids = order[1500:]


class TinyMLP(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(10, 32),
            nn.ReLU(),
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, 1),
        )

    def forward(self, x):
        return self.net(x).squeeze(-1)


torch.manual_seed(456)
initial_weights = copy.deepcopy(TinyMLP().state_dict())


def train_variant(use_adamw, weight_decay=0.05,
                  lr=1e-3, num_epochs=40):
    model = TinyMLP()
    model.load_state_dict(initial_weights)

    optimizer_type = torch.optim.AdamW if use_adamw else torch.optim.Adam
    optimizer = optimizer_type(
        model.parameters(),
        lr=lr,
        betas=(0.9, 0.999),
        eps=1e-8,
        weight_decay=weight_decay,
    )
    criterion = nn.BCEWithLogitsLoss()
    best_val = float("inf")
    best_epoch = 0
    best_state = copy.deepcopy(model.state_dict())
    history = []

    for epoch in range(1, num_epochs + 1):
        model.train()
        # Cùng thứ tự batch ở từng epoch cho cả hai optimizer.
        batch_order = torch.randperm(
            len(train_ids),
            generator=torch.Generator().manual_seed(900 + epoch),
        )
        train_loss_sum = 0.0

        for positions in batch_order.split(64):
            ids = train_ids[positions]
            optimizer.zero_grad(set_to_none=True)
            logits = model(X[ids])
            loss = criterion(logits, y[ids])
            loss.backward()
            optimizer.step()
            train_loss_sum += loss.item() * len(ids)

        model.eval()
        with torch.inference_mode():
            val_loss = criterion(
                model(X[val_ids]), y[val_ids]
            ).item()

        train_loss = train_loss_sum / len(train_ids)
        history.append((epoch, train_loss, val_loss))

        if val_loss < best_val:
            best_val = val_loss
            best_epoch = epoch
            best_state = copy.deepcopy(model.state_dict())

    model.load_state_dict(best_state)
    model.eval()
    return model, best_epoch, best_val, history


adam_model, adam_epoch, adam_val, adam_history = train_variant(
    use_adamw=False
)
adamw_model, adamw_epoch, adamw_val, adamw_history = train_variant(
    use_adamw=True
)

print("Adam coupled: best epoch =", adam_epoch,
      "validation loss =", round(adam_val, 4))
print("AdamW:       best epoch =", adamw_epoch,
      "validation loss =", round(adamw_val, 4))

# Chọn theo validation, SAU ĐÓ chỉ đánh giá test của lựa chọn đã chốt.
selected_name, selected_model = (
    ("Adam coupled", adam_model)
    if adam_val <= adamw_val
    else ("AdamW", adamw_model)
)
with torch.inference_mode():
    test_logits = selected_model(X[test_ids])
    test_prob = torch.sigmoid(test_logits)
    test_pred = (test_prob >= 0.5).float()
    test_accuracy = (test_pred == y[test_ids]).float().mean().item()

print("Được chọn qua validation:", selected_name)
print("Test accuracy của mô hình được chọn:", round(test_accuracy, 4))
~~~

**Cách diễn giải:** nếu hai optimizer cho kết quả khác nhau, việc đó phù hợp với công thức cập nhật đã phân tích, nhưng chưa chứng minh bên nào luôn tốt hơn. Cần lặp lại với các seed khác nhau, xem train/validation loss theo epoch và thử các cấu hình weight decay được chọn riêng trên validation. Nếu việc đánh giá đa cấu hình và đa seed đã dùng rất nhiều lần, nên có một tập test giữ kín thực sự để đưa ra ước lượng cuối cùng.

Nếu muốn so sánh **công bằng hơn về thời gian huấn luyện**, có thể dùng số bước optimizer hoặc thời gian wall-clock làm ngân sách rồi ghi cả hai đại lượng. Cấu hình model nhỏ trên CPU chưa phản ánh đầy đủ tốc độ ở GPU, mạng có BatchNorm, mô hình nhiều tỷ tham số hay huấn luyện phân tán.

### 8.3. Mẫu bảng ghi lại kết quả

| Run | Optimizer | Loại decay | Learning rate | \(\lambda\) | Best validation loss | Best epoch | Norm trọng số | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R01 | Adam | Coupled L2 | Ghi giá trị chạy | Ghi giá trị chạy | Điền sau thực nghiệm | Điền sau thực nghiệm | Điền sau thực nghiệm | Cùng tập tham số chịu phạt. |
| R02 | AdamW | Decoupled | Ghi giá trị chạy | Ghi giá trị chạy | Điền sau thực nghiệm | Điền sau thực nghiệm | Điền sau thực nghiệm | Cùng điều kiện khởi tạo và dữ liệu. |
| R03 | Adam | Coupled, tuned | Chọn bằng validation | Chọn bằng validation | Điền sau thực nghiệm | Điền sau thực nghiệm | Điền sau thực nghiệm | Tuning riêng cho Adam. |
| R04 | AdamW | Decoupled, tuned | Chọn bằng validation | Chọn bằng validation | Điền sau thực nghiệm | Điền sau thực nghiệm | Điền sau thực nghiệm | Tuning riêng cho AdamW. |

Các ô trên là **mẫu báo cáo**, không phải dữ liệu quan sát. Tránh điền những kết quả “ước lượng” chưa chạy. Test chỉ dùng sau khi lựa chọn tiêu chí và cấu hình, không dùng lặp đi lặp lại để chọn giá trị decay.

## 9. Ý nghĩa thực tế với các kiến trúc deep learning

### 9.1. Mô hình ảnh và âm thanh

Trong CNN xử lý ảnh hoặc spectrogram, convolution kernels thường là ứng viên cho weight decay. Với BatchNorm hoặc GroupNorm, chính sách cho tham số scale/shift cần được cân nhắc riêng; ví dụ mã ở mục 7 cho thấy cách tách nhóm.

Trên cùng tập dữ liệu, chuyển từ SGD có momentum sang AdamW làm thay đổi **cả thuật toán cập nhật lẫn ý nghĩa của decay**. Nếu muốn khẳng định thay đổi chính đến từ decoupling, cần một đối chứng với cùng nền tảng adaptive optimizer (chẳng hạn Adam coupled so với AdamW) chứ không chỉ so sánh SGD với AdamW.

### 9.2. Transformer và embedding văn bản

Transformer có các ma trận attention, feed-forward, embedding, bias và tham số LayerNorm. Một cấu hình thường dùng là đặt decay cho ma trận trọng số lớn nhưng không decay cho bias/normalization. Đối với embedding, chính sách phụ thuộc kiến trúc và ứng dụng; không nên xem mọi embedding đều phải decay hoặc đều không được decay.

Khi fine-tune một mô hình tiền huấn luyện, các lớp có thể dùng **learning rate khác nhau** hoặc bị freeze. Decay được nhân với learning rate của từng parameter group nên tác động thực tế cũng khác nhau. Hãy kiểm tra tổng số nhóm tham số, hệ số và số bước để tránh áp dụng decay ngoài ý muốn cho encoder đã khóa.

### 9.3. Chuỗi thời gian và đồ thị

Với mạng dự báo chuỗi thời gian, weight decay có thể giảm độ lớn tham số nhưng **không giải quyết được data leakage** từ tương lai. Việc chia dữ liệu theo thời gian, tạo feature đúng thời điểm và đánh giá trên đoạn tương lai vẫn quan trọng hơn một lựa chọn optimizer.

Trong GNN, nhiều tham số điều khiển message passing, attention và projection. Có thể xem weight decay là một lựa chọn regularization khi dữ liệu giám sát ít; tuy nhiên oversmoothing, oversquashing và phụ thuộc cấu trúc đồ thị không tự biến mất nhờ decay. Cần đo khả năng tổng quát hóa theo đúng cách chia node/edge/graph và kiểm soát các nguồn leakage đặc thù.

### 9.4. Không thể thay thế những kỹ thuật khác

L2 và decoupled decay không đồng nghĩa với Dropout, early stopping, data augmentation hay label smoothing:

- **Dropout** ngẫu nhiên loại một phần activation khi train, tác động tới phép tính forward.
- **Early stopping** chọn thời điểm dừng theo validation.
- **Data augmentation** mở rộng biến thiên dữ liệu quan sát.
- **Weight decay** tác động tới quá trình cập nhật tham số.

Chúng có thể kết hợp, nhưng mức regularization tổng có thể quá mạnh. Khi training và validation đều không cải thiện, không nên tự động tăng \(\lambda\); hãy xem learning rate, chất lượng feature, mức độ khó của bài toán và loss trước.

## 10. Lỗi thường gặp và cách chẩn đoán

| Lỗi hoặc hiểu nhầm | Hệ quả | Cách kiểm tra hoặc sửa |
| --- | --- | --- |
| “L2 và weight decay luôn là một” | Suy diễn sai về Adam, AdamW và momentum | Viết công thức cập nhật; xem penalty vào gradient hay vào phép co trực tiếp. |
| Thêm \(\lambda\|\theta\|^2\) nhưng đối chiếu với hệ số \(\lambda\) của optimizer | Penalty gradient bị lệch hệ số 2 | Quy ước rõ \(\lambda/2\) hay không; xem gradient thực tế. |
| Cộng L2 thủ công và cũng bật coupled decay cho cùng trọng số | Penalty bị áp dụng hai lần | Chọn một cơ chế; kiểm tra parameter groups. |
| Coi `Adam(weight_decay=...)` và `AdamW(weight_decay=...)` như nhau | Moment bị ảnh hưởng khác nhau, quỹ đạo khác | Kiểm tra API/version và so sánh bằng một bước cập nhật tính tay. |
| Cho rằng “decoupled” nghĩa là không phụ thuộc learning rate | Ước tính sai lượng co khi đổi scheduler | Theo dõi tích \(1-\eta_t\lambda\) theo các bước update. |
| Đổi batch size hoặc gradient accumulation nhưng giữ \(\lambda\) và coi tác động không đổi | Số bước decay trên một epoch thay đổi | Ghi số optimizer steps và lịch learning rate. |
| Dùng `weight_decay` khác nhau theo mặc định của optimizer | So sánh không công bằng | Thiết lập tường minh mọi siêu tham số quan trọng. |
| Áp decay lên mọi tham số, kể cả bias và normalization, mà không chủ đích | Có thể ảnh hưởng hiệu năng/độ ổn định | Chia nhóm decay/no-decay, in tên và kiểm tra trainable params. |
| Áp heuristic “ma trận 2D đều decay” cho embedding mà không kiểm tra | Một số tham số embedding bị phạt trái ý định | Quy định ngoại lệ theo kiến trúc và loại module. |
| Chỉ nhìn `parameter.grad` sau `backward()` để khẳng định không có weight decay | Bỏ qua decay được thực hiện trong `optimizer.step()` | Đối chiếu trọng số trước/sau update và optimizer config. |
| Tham số có `grad is None` nhưng vẫn kỳ vọng weight decay tự động | Có thể không được optimizer cập nhật | Kiểm tra tham số có tham gia đồ thị tính toán và được step hay không. |
| So sánh training loss có chứa L2 với data-only loss của AdamW | Hai đại lượng khác định nghĩa | Log data loss, L2 penalty và validation metric riêng. |
| Nhìn test để chọn \(\lambda\) nhiều lần | Rò rỉ thông tin kiểm tra | Tune bằng validation, dùng test độc lập sau khi chốt. |
| Khôi phục model weights nhưng không khôi phục optimizer/scheduler | Moment, learning rate và bước decay tiếp theo khác phiên chạy cũ | Lưu checkpoint đầy đủ khi cần resume chính xác. |
| Kết luận trọng số nhỏ hơn đồng nghĩa dự đoán tốt hơn | Hiểu sai mục tiêu regularization | Đo metric validation/test, calibration hoặc lỗi nghiệp vụ thích hợp. |

Một tình huống dễ bỏ qua là **freeze tham số**. Nếu layer có `requires_grad=False` hoặc không thuộc optimizer, nó thường không nhận update/decay. Khi unfreeze, lịch learning rate, optimizer state và chính sách tham số chịu decay cũng cần được kiểm tra. Bảo đảm một tham số không xuất hiện ở nhiều parameter groups, nhất là khi model có weight tying hoặc shared embedding.

## 11. Bài tập thực hành

Hãy tự giải từng câu trước khi xem đáp án. Các câu độc lập và có đủ dữ kiện để tính.

### Bài 1 — Quy ước hệ số và gradient

Cho \(\mathcal{L}_{\mathrm{data}}(\theta)=\frac12(\theta-3)^2\), \(\theta=2\) và \(\lambda=0.2\).

1. Tính gradient của \(\mathcal{J}_A=\mathcal{L}_{\mathrm{data}}+\frac{\lambda}{2}\theta^2\).
2. Tính gradient của \(\mathcal{J}_B=\mathcal{L}_{\mathrm{data}}+\lambda\theta^2\).
3. Với learning rate \(0.1\), tính một bước SGD theo cả hai hàm mục tiêu.

### Bài 2 — Đối chiếu SGD L2 và decay trực tiếp

Cho \(\theta_t=4\), gradient dữ liệu \(g_t=-1\), \(\eta=0.1\), \(\lambda=0.2\). Hãy tính \(\theta_{t+1}\) theo hai cách:

1. SGD với L2 penalty \(\lambda\theta^2/2\).
2. Co trọng số trực tiếp \(1-\eta\lambda\), sau đó trừ \(\eta g_t\) tính từ trọng số cũ.

Kết quả hai cách có trùng nhau không?

### Bài 3 — Momentum có còn tương đương không?

Giữ \(\theta_0=2\), \(g_t=1\), \(\eta=0.1\), \(\lambda=0.1\), \(\mu=0.9\), \(v_{-1}=0\). Viết công thức hai bước cho coupled L2 và decoupled decay. Tính \(\theta_1,\theta_2\) trong cả hai cách. Giải thích nguyên nhân xuất hiện chênh lệch từ bước thứ hai.

### Bài 4 — Một bước Adam và AdamW

Cho \(\theta_0=2\), \(g_1=0.5\), \(\lambda=0.1\), \(\eta=0.1\), \(\beta_1=0.9\), \(\beta_2=0.999\), trạng thái moment khởi tạo bằng 0 và bỏ qua \(\epsilon\) khi tính tay. Tính kết quả bước đầu của Adam coupled L2 và AdamW decoupled. Có thể kết luận AdamW luôn cho trọng số nhỏ hơn Adam sau mọi bước không?

### Bài 5 — Lịch learning rate và tổng decay

Một tham số không có gradient dữ liệu (\(g_t=0\)) nhưng vẫn có gradient tensor bằng 0 và được optimizer cập nhật. Dùng decoupled decay với \(\theta_0=10\), \(\lambda=0.1\), hai bước có learning rate lần lượt \(\eta_0=0.1\), \(\eta_1=0.05\). Hãy tính \(\theta_1\), \(\theta_2\). Nếu tăng số bước trên một epoch nhưng giữ nguyên learning rate và \(\lambda\), xu hướng tổng lượng decay thay đổi ra sao?

### Bài 6 — Chọn nhóm tham số

Một mô hình có: Conv kernel shape `[32, 3, 3, 3]`, Conv bias shape `[32]`, LayerNorm weight shape `[128]`, LayerNorm bias shape `[128]` và embedding table shape `[10000, 128]`. Theo một chính sách muốn decay Conv kernel nhưng **không decay** bias, LayerNorm hoặc embedding, hãy chỉ rõ nhóm tham số và giải thích vì sao heuristic `param.ndim >= 2` chưa đủ.

### Bài 7 — Thiết kế thực nghiệm

Một nhóm thấy AdamW đạt validation accuracy cao hơn Adam ở một lần huấn luyện. Hai run có learning rate và weight decay lấy từ mặc định khác nhau, đồng thời batch size cũng khác. Hãy nêu tối thiểu sáu yếu tố cần kiểm soát trước khi quy khác biệt cho decoupled weight decay. Có nên dùng test để tìm hệ số \(\lambda\) tốt nhất không?

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Gradient dữ liệu là \(\theta-3=-1\). Với \(\mathcal{J}_A\), penalty gradient \(=0.2\cdot2=0.4\), gradient tổng \(=-0.6\), bước SGD cho \(2-0.1(-0.6)=\boxed{2.06}\). Với \(\mathcal{J}_B\), penalty gradient \(=2\lambda\theta=0.8\), gradient tổng \(=-0.2\), bước SGD cho \(2-0.1(-0.2)=\boxed{2.02}\). Hai giá trị \(\lambda\) bằng số nhưng định nghĩa penalty khác, nên kết quả khác.

**Bài 2.** L2 gradient \(=-1+0.2\cdot4=-0.2\). SGD: \(\theta_{t+1}=4-0.1(-0.2)=\boxed{4.02}\). Decay trực tiếp: \((1-0.1\cdot0.2)\cdot4-0.1(-1)=3.92+0.1=\boxed{4.02}\). Hai cách trùng trong SGD cơ bản. Dù có decay, tổng trọng số vẫn có thể tăng nếu gradient dữ liệu đẩy nó tăng đủ mạnh.

**Bài 3.** Coupled L2: \(v_0=1.2\), \(\theta_1=1.88\), \(v_1=0.9\cdot1.2+1+0.1\cdot1.88=2.268\), \(\theta_2=\boxed{1.6532}\). Decoupled: \(v_0=1\), \(\theta_1=0.99\cdot2-0.1=\boxed{1.88}\), \(v_1=1.9\), \(\theta_2=0.99\cdot1.88-0.19=\boxed{1.6712}\). Coupled đã tích lũy hạng \(\lambda\theta_0\) vào momentum; decoupled không.

**Bài 4.** Coupled Adam nhận \(q_1=0.7\); sau bias correction, tỉ số moment bằng \(0.7/\sqrt{0.7^2}=1\), nên \(\theta_1=\boxed{1.90}\). AdamW dùng gradient \(0.5\), bước Adam \(0.1\) và decay \(0.02\), nên \(\theta_1=\boxed{1.88}\). Không thể kết luận AdamW luôn cho trọng số nhỏ hơn ở mọi bước, vì gradient dữ liệu và lịch sử moment có thể thay đổi hướng lẫn độ lớn các cập nhật.

**Bài 5.** Bước 1 có hệ số \(1-0.1\cdot0.1=0.99\), nên \(\theta_1=9.9\). Bước 2 có hệ số \(1-0.05\cdot0.1=0.995\), nên \(\theta_2=9.9\cdot0.995=\boxed{9.8505}\). Nếu giữ nguyên \(\eta,\lambda\) và có thêm các optimizer step với hệ số co thuộc \((0,1)\), tích các hệ số co nhỏ hơn, nên tổng decay mạnh hơn. Đây là phần decay riêng; khi có gradient dữ liệu, quỹ đạo còn phụ thuộc gradient và optimizer.

**Bài 6.** Nhóm có decay chỉ gồm Conv kernel `[32, 3, 3, 3]`. Nhóm không decay gồm Conv bias `[32]`, LayerNorm weight/bias `[128]` và embedding table `[10000, 128]`. Vì embedding có hai chiều, heuristic `param.ndim >= 2` sẽ đưa embedding vào nhóm decay nếu không có ngoại lệ theo module/tên tham số.

**Bài 7.** Cần kiểm soát ít nhất: kiến trúc/khởi tạo, train/validation split, preprocessing, batch size, learning rate và scheduler, betas/epsilon, số optimizer steps, tập tham số chịu decay, số epoch/early stopping và seed. Tuning \(\lambda\) bằng validation cho từng optimizer, không sử dụng test để lặp lại quá trình lựa chọn. Khi báo kết quả cuối, nên có nhiều seed và ngân sách chạy tương đương.

</details>

## 12. Checklist và ghi nhớ

- [ ] Phân biệt rõ **penalty trong loss** với **phép co trong optimizer step**.
- [ ] Viết rõ quy ước \(\lambda\|\theta\|^2/2\) hoặc \(\lambda\|\theta\|^2\).
- [ ] Nhớ rằng L2 và decay trực tiếp **tương đương trong SGD cơ bản**, nhưng thường khác dưới momentum và Adam.
- [ ] Nếu dùng AdamW, biết rằng decay không đi vào moment bậc nhất/bậc hai.
- [ ] Đọc đúng hành vi `weight_decay` của optimizer và phiên bản framework.
- [ ] Không áp cả manual L2 lẫn optimizer coupled decay cho cùng tham số ngoài ý muốn.
- [ ] Quy định rõ tham số nào decay, tham số nào no-decay; kiểm tra bias, normalization, embedding và frozen layers.
- [ ] Ghi learning rate, scheduler, batch size, optimizer steps, gradient accumulation, weight decay và checkpoint state.
- [ ] Tune bằng validation, đo bằng test sau khi chốt, so sánh nhiều seed khi có thể.
- [ ] Báo **data loss** và metric đánh giá tách khỏi penalty, tránh so sánh hai giá trị loss không cùng định nghĩa.

**Kết luận cốt lõi:** L2 regularization thay đổi **hàm mục tiêu** bằng cách thêm \(\tfrac{\lambda}{2}\|\theta\|^2\); decoupled weight decay thay đổi **quy tắc cập nhật** bằng cách co trực tiếp trọng số ngoài bước gradient thích nghi. Với SGD không momentum, hai cách cho cùng công thức khi quy ước hệ số và tập tham số giống nhau. Với momentum và đặc biệt là Adam, coupling đưa penalty vào trạng thái optimizer; AdamW tách nó khỏi hệ thống moment. Sự khác nhau về thuật toán cần được hiểu trước, còn việc chọn giá trị \(\lambda\) và optimizer nào phù hợp phải dựa trên kết quả thực nghiệm đã kiểm soát.
