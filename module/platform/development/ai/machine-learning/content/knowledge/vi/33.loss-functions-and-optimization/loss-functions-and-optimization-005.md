# Lựa chọn learning rate, tiêu chí hội tụ và điều kiện dừng

Trong chương **Hàm mục tiêu và tối ưu** của học phần **AI_MACHINE_LEARNING**, huấn luyện mô hình là quá trình điều chỉnh tham số để giảm một hàm loss hoặc tối ưu một mục tiêu đã xác định. Thuật toán tối ưu có thể đúng về mặt công thức nhưng vẫn học rất chậm, dao động, phân kỳ hoặc dừng ở một nghiệm có khả năng khái quát hóa kém nếu learning rate và điều kiện dừng được chọn không phù hợp.

**Learning rate** điều khiển độ lớn bước cập nhật tham số. Bước quá lớn có thể vượt qua vùng tối ưu hoặc làm loss tăng mất kiểm soát; bước quá nhỏ khiến quá trình học chậm và tốn tài nguyên. Learning rate cũng tương tác với optimizer, batch size, scale của feature, kiến trúc mô hình và lịch học (learning-rate schedule).

Hội tụ trong tối ưu và dừng huấn luyện trong học máy là hai khái niệm liên quan nhưng không đồng nhất. Một thuật toán có thể chưa hội tụ về nghiệm tối ưu nhưng đã nên dừng vì validation không cải thiện; ngược lại, training loss có thể tiếp tục giảm trong khi khả năng khái quát hóa đã suy giảm. Bài học này trình bày cách chọn learning rate, đọc tín hiệu hội tụ, thiết kế điều kiện dừng và ghi nhận kết quả một cách có thể tái lập.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học giúp người học kiểm soát quá trình tối ưu, phân biệt lỗi do learning rate với lỗi do mô hình/dữ liệu và lựa chọn điểm dừng phù hợp với mục tiêu thực tế.

Sau bài học, bạn có thể:

1. Giải thích vai trò của learning rate trong gradient-based optimization.
2. Nhận biết dấu hiệu learning rate quá lớn, quá nhỏ hoặc chưa phù hợp.
3. Lựa chọn giữa learning rate cố định và các learning-rate schedules.
4. Hiểu tương tác giữa learning rate, optimizer, batch size và scale dữ liệu.
5. Phân biệt tiêu chí hội tụ toán học với điều kiện dừng huấn luyện thực nghiệm.
6. Sử dụng gradient norm, loss change, parameter change và validation metric để theo dõi.
7. Thiết kế early stopping với patience, min_delta và khôi phục checkpoint tốt nhất.
8. Xây dựng vòng huấn luyện Python có learning-rate schedule và điều kiện dừng.

## 1. Learning rate trong quá trình tối ưu

Xét bài toán tối thiểu hóa hàm mục tiêu:

$$
\min_{\theta} J(\theta),
$$

trong đó $\theta$ là vector tham số và $J(\theta)$ là loss trên dữ liệu huấn luyện.

Với gradient descent, cập nhật tham số:

$$
\theta_{t+1}=\theta_t-\eta_t\nabla J(\theta_t),
$$

trong đó $\eta_t>0$ là learning rate tại bước $t$.

Learning rate quyết định độ dài bước đi theo hướng ngược gradient. Gradient cho biết hướng tăng nhanh nhất cục bộ của hàm mục tiêu; learning rate quyết định mức dịch chuyển theo hướng giảm đó.

### 1.1. Learning rate không phải hệ số chất lượng mô hình

Learning rate không làm thay đổi trực tiếp biểu diễn hoặc năng lực của mô hình. Nó ảnh hưởng cách thuật toán đi qua không gian tham số để tìm nghiệm. Cùng một mô hình và loss có thể cho kết quả rất khác nhau nếu learning rate thay đổi.

Một learning rate phù hợp phụ thuộc vào:

- Độ cong và scale của hàm loss.
- Scale của feature và tham số.
- Optimizer và cách chuẩn hóa gradient.
- Batch size và mức nhiễu của gradient.
- Kiến trúc mô hình và khởi tạo.
- Giai đoạn huấn luyện.

Vì vậy, không có một learning rate tối ưu dùng chung cho mọi mô hình.

### 1.2. Ví dụ một chiều

Xét:

$$
J(\theta)=\frac{1}{2}\theta^2,
\qquad \nabla J(\theta)=\theta.
$$

Gradient descent trở thành:

$$
\theta_{t+1}=(1-\eta)\theta_t.
$$

Nếu $0<\eta<1$, tham số tiến dần về 0 mà không đổi dấu. Nếu $1<\eta<2$, tham số đổi dấu qua mỗi bước nhưng độ lớn vẫn giảm. Nếu $\eta=2$, độ lớn không giảm; nếu $\eta>2$, độ lớn tăng và thuật toán phân kỳ.

Ví dụ này cho thấy learning rate lớn không luôn tốt hơn. Ngay cả với hàm lồi đơn giản, bước cập nhật quá lớn có thể khiến thuật toán không hội tụ.

### 1.3. Learning rate toàn cục và learning rate theo tham số

Trong gradient descent cơ bản, cùng một $\eta$ được dùng cho mọi tham số. Một số optimizer điều chỉnh bước hiệu dụng theo lịch sử gradient của từng tham số, ví dụ AdaGrad, RMSProp và Adam.

Ngay cả khi optimizer có adaptive scaling, learning rate cơ sở vẫn quan trọng. Adam với learning rate quá lớn vẫn có thể phân kỳ; learning rate quá nhỏ vẫn có thể khiến huấn luyện chậm.

## 2. Dấu hiệu learning rate quá lớn hoặc quá nhỏ

Không nên chọn learning rate chỉ dựa vào một con số loss cuối cùng. Hãy quan sát đường cong loss, gradient, validation metric và độ ổn định qua seed.

### 2.1. Learning rate quá lớn

Dấu hiệu thường gặp:

- Training loss tăng nhanh hoặc thành NaN/Inf.
- Loss dao động mạnh giữa các bước hoặc epoch.
- Gradient và tham số có độ lớn bất thường.
- Validation metric thay đổi thất thường.
- Mô hình không học được dù training time tăng.

Nguyên nhân có thể là learning rate quá cao, nhưng cũng cần kiểm tra dữ liệu không hữu hạn, loss sai, gradient exploding, khởi tạo hoặc preprocessing.

### 2.2. Learning rate quá nhỏ

Dấu hiệu:

- Loss giảm rất chậm qua nhiều epoch.
- Gradient có thể còn lớn nhưng tham số thay đổi rất ít.
- Mô hình dường như đứng yên ở hiệu năng thấp.
- Tăng số epoch chỉ cải thiện rất ít trong ngân sách hiện tại.

Learning rate nhỏ không nhất thiết là sai nếu mục tiêu cần tinh chỉnh gần nghiệm. Nhưng nếu loss gần như không đổi ngay từ đầu, cần kiểm tra scale dữ liệu, gradient, optimizer và khả năng mô hình.

### 2.3. Dao động quanh vùng tối ưu

Khi learning rate hơi lớn so với độ cong theo một số hướng, cập nhật có thể liên tục vượt qua đáy loss. Trong không gian nhiều chiều, các hướng có curvature khác nhau làm đường đi zigzag.

Có thể thử:

- Giảm learning rate.
- Chuẩn hóa feature.
- Dùng momentum hoặc optimizer phù hợp.
- Dùng schedule giảm learning rate khi gần vùng tối ưu.

### 2.4. Loss plateau

Loss plateau là giai đoạn loss gần như không cải thiện. Nó có thể do:

- Learning rate quá nhỏ.
- Đã đến vùng nghiệm tốt.
- Gradient rất nhỏ hoặc bề mặt loss phẳng.
- Mô hình thiếu năng lực hoặc feature chưa đủ thông tin.
- Learning rate schedule giảm quá sớm.
- Gradient bị triệt tiêu, bão hòa hoặc dữ liệu có vấn đề.

Không nên tự động tăng learning rate khi thấy plateau. Trước tiên cần kiểm tra training loss, validation loss, gradient norm, learning rate hiện tại và các metric theo lớp.

### 2.5. Phân biệt vấn đề tối ưu và vấn đề tổng quát hóa

| Quan sát | Khả năng cần kiểm tra |
| --- | --- |
| Training và validation loss đều cao | Underfitting, learning rate, feature, kiến trúc hoặc dữ liệu. |
| Training loss giảm, validation loss tăng | Overfitting hoặc shift giữa train và validation. |
| Cả hai loss dao động mạnh | Learning rate, batch noise, dữ liệu hoặc gradient instability. |
| Training loss gần như không đổi từ đầu | Learning rate quá nhỏ, gradient lỗi, scale hoặc pipeline. |
| Training loss tốt nhưng metric nghiệp vụ thấp | Loss/metric không khớp, threshold hoặc imbalance. |

Learning rate chủ yếu tác động đến tối ưu. Nó không thể tự sửa nhãn sai, leakage, feature không có tín hiệu hoặc metric được chọn không phù hợp.

## 3. Chọn learning rate ban đầu

### 3.1. Bắt đầu từ baseline có kiểm soát

Một quy trình thực tế:

1. Chuẩn hóa dữ liệu hoặc kiểm tra scale feature.
2. Chọn optimizer phù hợp với bài toán.
3. Bắt đầu từ learning rate phổ biến cho optimizer/kiến trúc tương ứng.
4. Chạy thử một số epoch ngắn và theo dõi loss.
5. Thử các giá trị cách nhau theo thang log.
6. Chọn vùng learning rate ổn định có tiến triển rõ.
7. Tinh chỉnh schedule và dừng bằng validation.

Giá trị cụ thể phụ thuộc framework, optimizer, batch size và kiến trúc. Không nên chuyển learning rate giữa hai optimizer như thể chúng có cùng ý nghĩa.

### 3.2. Log-scale search

Learning rate thường được thử theo cấp số nhân thay vì tăng tuyến tính:

$$
10^{-5},\ 3\cdot10^{-5},\ 10^{-4},\
3\cdot10^{-4},\ 10^{-3},\ 3\cdot10^{-3},\ldots
$$

Thử theo log scale giúp khảo sát nhiều bậc độ lớn với ít lần chạy hơn. Khi đã tìm được vùng có loss giảm ổn định, thu hẹp khoảng tìm kiếm xung quanh vùng đó.

### 3.3. Learning-rate range test

Range test tăng learning rate dần qua một khoảng rộng trong một lần chạy ngắn:

$$
\eta_t=\eta_{\min}
\left(\frac{\eta_{\max}}{\eta_{\min}}\right)^{t/T},
$$

trong đó $T$ là số bước thử. Ghi nhận loss theo learning rate:

- Ở vùng quá nhỏ, loss có thể giảm chậm.
- Ở vùng phù hợp, loss bắt đầu giảm rõ.
- Ở vùng quá lớn, loss thường tăng hoặc dao động mạnh.

Có thể chọn learning rate thấp hơn vùng bắt đầu mất ổn định. Range test chỉ cung cấp điểm khởi đầu; cần xác nhận bằng huấn luyện và validation thực tế.

### 3.4. Không chọn theo training loss duy nhất

Learning rate tạo training loss thấp nhanh nhất chưa chắc cho validation tốt nhất. Cần theo dõi:

- Validation loss hoặc metric mục tiêu.
- Độ ổn định qua seed.
- Thời gian đạt chất lượng mong muốn.
- Gradient/parameter stability.
- Hiệu năng trên các nhóm quan trọng.

Nếu có nhiều lần thử hyperparameter, hãy dùng validation cho lựa chọn và giữ test cuối độc lập.

## 4. Learning-rate schedules

Learning rate không nhất thiết giữ nguyên trong toàn bộ quá trình. Schedule thay đổi learning rate theo bước, epoch hoặc tín hiệu validation để cân bằng tiến nhanh ở đầu và tinh chỉnh ổn định ở cuối.

### 4.1. Constant learning rate

Giữ một learning rate:

$$
\eta_t=\eta_0.
$$

Ưu điểm là đơn giản, dễ tái lập và dễ so sánh. Nhược điểm là một giá trị phù hợp đầu quá trình có thể quá lớn khi gần vùng tối ưu; một giá trị phù hợp cuối quá trình có thể học quá chậm lúc đầu.

Constant learning rate vẫn là baseline tốt, nhất là khi số epoch ngắn hoặc optimizer đã có cơ chế thích nghi phù hợp.

### 4.2. Step decay

Giảm learning rate theo các mốc:

$$
\eta_t=\eta_0\cdot\alpha^{\lfloor t/K\rfloor},
$$

trong đó $K$ là khoảng bước/epoch giữa các lần giảm và $0<\alpha<1$.

Ví dụ giảm learning rate còn 0,1 lần sau mỗi 20 epoch. Step decay dễ giải thích nhưng cần chọn thời điểm giảm.

### 4.3. Exponential decay

Giảm liên tục theo cấp số nhân:

$$
\eta_t=\eta_0e^{-kt},
$$

với $k>0$. Learning rate giảm đều theo thời gian, dễ triển khai nhưng có thể giảm quá nhanh hoặc quá chậm tùy $k$.

### 4.4. Inverse-time decay

Một dạng khác:

$$
\eta_t=\frac{\eta_0}{1+kt}.
$$

Learning rate giảm chậm dần theo thời gian. Dạng này có thể phù hợp với một số phương pháp tối ưu stochastic cần bước cập nhật nhỏ dần.

### 4.5. Cosine decay

Cosine schedule giảm learning rate trơn từ $\eta_{\max}$ về $\eta_{\min}$:

$$
\eta_t=\eta_{\min}
+\frac{1}{2}(\eta_{\max}-\eta_{\min})
\left(1+\cos\frac{\pi t}{T}\right),
$$

với $0\le t\le T$. Schedule này thường dùng trong huấn luyện deep learning; có thể kết hợp warmup ở đầu quá trình.

### 4.6. Warmup

Warmup tăng learning rate từ giá trị nhỏ lên mức mục tiêu trong một số bước đầu:

$$
\eta_t=\eta_{\max}\frac{t}{T_w},
\qquad 0\le t\le T_w.
$$

Warmup có thể giúp ổn định giai đoạn đầu khi mô hình lớn, batch lớn hoặc optimizer nhạy với cập nhật ban đầu. Không phải bài toán nào cũng cần warmup.

### 4.7. Reduce on plateau

Schedule giảm learning rate khi metric validation không cải thiện trong một số epoch:

$$
\eta\leftarrow\alpha\eta,
\qquad 0<\alpha<1.
$$

Ví dụ, nếu validation loss không giảm trong 5 epoch, giảm learning rate còn một nửa. Cần đặt min learning rate và patience hợp lý; nếu validation nhiễu, scheduler có thể giảm quá sớm.

### 4.8. Cyclical learning rate và cosine restarts

Một số schedule cho learning rate tăng/giảm theo chu kỳ thay vì chỉ giảm đơn điệu. Ý tưởng là thỉnh thoảng cho phép bước lớn hơn để khám phá vùng tham số khác, rồi giảm để tinh chỉnh.

Các schedule này có thể hữu ích trong một số bài toán deep learning, nhưng tăng độ phức tạp khi so sánh. Nên dùng khi có lý do thực nghiệm thay vì thêm schedule chỉ vì phổ biến.

### 4.9. So sánh nhanh

| Schedule | Khi nào đáng thử | Rủi ro cần theo dõi |
| --- | --- | --- |
| Constant | Baseline đơn giản, huấn luyện ngắn | Quá lớn ở cuối hoặc quá nhỏ từ đầu. |
| Step decay | Có mốc huấn luyện tương đối rõ | Giảm quá sớm/muộn theo epoch. |
| Exponential/inverse-time | Muốn giảm đều và đơn giản | Learning rate về quá thấp. |
| Cosine | Huấn luyện theo lịch cố định | Phụ thuộc tổng số bước và thời lượng. |
| Warmup + decay | Mô hình lớn hoặc batch lớn | Warmup dài/ngắn không phù hợp. |
| Reduce on plateau | Validation metric có ý nghĩa | Nhiễu validation làm scheduler phản ứng sai. |
| Cyclical/restarts | Cần khám phá nhiều vùng | Khó phân tích và tuning hơn. |

## 5. Learning rate và optimizer

Learning rate có ý nghĩa khác nhau tùy cách optimizer xử lý gradient.

### 5.1. SGD

Stochastic Gradient Descent dùng gradient tính trên một mẫu hoặc mini-batch:

$$
\theta_{t+1}=\theta_t-\eta g_t,
$$

trong đó $g_t$ là gradient ước lượng từ batch. Vì gradient mini-batch có nhiễu, tham số có thể dao động quanh vùng nghiệm.

### 5.2. Momentum

Momentum tích lũy hướng gradient qua nhiều bước:

$$
v_t=\beta v_{t-1}+g_t,
$$

$$
\theta_{t+1}=\theta_t-\eta v_t.
$$

Momentum có thể tăng tốc theo hướng gradient nhất quán và giảm zigzag ở một số bề mặt loss. Nhưng learning rate quá lớn vẫn có thể gây dao động/phân kỳ; $\beta$ và $\eta$ cần được chọn cùng nhau.

### 5.3. AdaGrad

AdaGrad tích lũy bình phương gradient theo từng tham số:

$$
G_t=G_{t-1}+g_t\odot g_t,
$$

$$
\theta_{t+1}=
\theta_t-\frac{\eta}{\sqrt{G_t}+\epsilon}\odot g_t.
$$

Các tham số thường xuyên có gradient lớn sẽ có bước hiệu dụng giảm dần. Điều này có thể hữu ích với feature thưa, nhưng learning rate hiệu dụng có thể giảm quá mạnh theo thời gian.

### 5.4. RMSProp

RMSProp dùng trung bình trượt của bình phương gradient:

$$
v_t=\rho v_{t-1}+(1-\rho)g_t^2,
$$

$$
\theta_{t+1}=
\theta_t-\frac{\eta}{\sqrt{v_t}+\epsilon}g_t.
$$

Nó tránh việc tích lũy không giới hạn như AdaGrad và điều chỉnh bước theo thang gradient gần đây.

### 5.5. Adam

Adam kết hợp trung bình trượt bậc một và bậc hai:

$$
m_t=\beta_1m_{t-1}+(1-\beta_1)g_t,
$$

$$
v_t=\beta_2v_{t-1}+(1-\beta_2)g_t^2.
$$

Sau hiệu chỉnh bias:

$$
\hat m_t=\frac{m_t}{1-\beta_1^t},
\qquad
\hat v_t=\frac{v_t}{1-\beta_2^t},
$$

và cập nhật:

$$
\theta_{t+1}=
\theta_t-\eta
\frac{\hat m_t}{\sqrt{\hat v_t}+\epsilon}.
$$

Adam thường dễ dùng như baseline cho deep learning, nhưng learning rate cơ sở vẫn cần tuning. Một số bài toán tổng quát hóa tốt hơn với SGD + momentum hoặc AdamW; phải so sánh thực nghiệm.

### 5.6. Weight decay không phải learning-rate schedule

Weight decay điều chỉnh tham số bằng regularization; learning rate điều chỉnh bước cập nhật. Hai khái niệm tương tác nhưng không thay thế nhau. Với decoupled weight decay như AdamW, weight decay được tách khỏi phần adaptive gradient update.

Khi thay optimizer hoặc weight decay, cần đánh giá lại learning rate thay vì giữ nguyên và giả định hiệu quả giống nhau.

## 6. Tương tác với batch size và dữ liệu

### 6.1. Batch size

Batch nhỏ tạo gradient nhiễu hơn nhưng mỗi epoch có nhiều bước cập nhật hơn. Batch lớn tạo gradient ổn định hơn theo batch nhưng tốn bộ nhớ và có thể thay đổi đặc tính tổng quát hóa.

Không có quy tắc tuyến tính phổ quát rằng tăng batch size gấp đôi thì luôn phải tăng learning rate gấp đôi. Linear scaling rule đôi khi được dùng khi tăng batch trong huấn luyện phân tán, thường đi kèm warmup và điều kiện kiến trúc cụ thể.

### 6.2. Feature scaling

Nếu một feature có thang giá trị rất lớn so với feature khác, loss có thể có curvature rất khác theo các hướng tham số. Gradient descent với một learning rate chung có thể zigzag hoặc tiến rất chậm.

Chuẩn hóa feature (standardization, normalization hoặc biến đổi thích hợp) thường giúp tối ưu ổn định hơn. Cần fit bộ biến đổi trên train data và áp dụng nhất quán cho validation/test.

### 6.3. Loss scale và gradient clipping

Loss scale lớn hoặc gradient exploding có thể làm cập nhật quá lớn. Gradient clipping giới hạn norm hoặc từng thành phần gradient:

$$
g\leftarrow g\cdot
\min\left(1,\frac{c}{\|g\|}\right),
$$

với ngưỡng norm $c$. Clipping có thể giảm bước bất thường nhưng không thay thế việc tìm nguyên nhân gradient exploding hoặc learning rate không phù hợp.

### 6.4. Mixed precision

Huấn luyện mixed precision có thể thay đổi đặc tính số học. Loss scaling giúp tránh gradient underflow ở định dạng số chính xác thấp. Nếu xuất hiện NaN/Inf, kiểm tra loss scaling, overflow và optimizer state cùng với learning rate.

## 7. Tiêu chí hội tụ trong tối ưu

Hội tụ là khái niệm toán học về hành vi của chuỗi nghiệm/giá trị khi số bước tăng. Trong thực hành, ta dùng các tiêu chí gần đúng vì không thể luôn biết nghiệm tối ưu thật.

### 7.1. Gradient norm

Một điểm dừng gần stationary point khi gradient có norm nhỏ:

$$
\|\nabla J(\theta_t)\|_2\le\varepsilon_g.
$$

Gradient nhỏ cho biết hàm mục tiêu thay đổi ít theo hướng bậc nhất tại điểm hiện tại. Nó không đảm bảo đó là global minimum; có thể là local minimum, saddle point hoặc vùng phẳng.

Với mini-batch stochastic gradient, gradient norm của từng batch có nhiễu. Có thể theo dõi trung bình/median trên nhiều batch hoặc dùng gradient ước lượng trên một tập cố định.

### 7.2. Thay đổi loss

Một tiêu chí thực nghiệm:

$$
|J(\theta_t)-J(\theta_{t-1})|
\le\varepsilon_J.
$$

Hoặc dùng thay đổi tương đối:

$$
\frac{|J_t-J_{t-1}|}{\max(1,|J_{t-1}|)}
\le\varepsilon_{\mathrm{rel}}.
$$

Loss change nhỏ có thể do đã hội tụ, nhưng cũng có thể do learning rate quá nhỏ, gradient bị triệt tiêu hoặc scheduler giảm quá mạnh.

### 7.3. Thay đổi tham số

Một tiêu chí khác:

$$
\|\theta_t-\theta_{t-1}\|_2\le\varepsilon_\theta.
$$

Tham số ít thay đổi không đủ chứng minh đã tối ưu; learning rate gần 0 cũng tạo ra thay đổi rất nhỏ. Cần xem cùng gradient norm và loss.

### 7.4. Objective gap và nghiệm tham chiếu

Nếu biết nghiệm tối ưu $J^*$, có thể xét:

$$
J(\theta_t)-J^*\le\varepsilon.
$$

Trong bài toán thực tế, $J^*$ thường không biết. Với bài toán convex nhỏ, có thể dùng nghiệm tham chiếu hoặc solver chính xác để kiểm tra thuật toán.

### 7.5. Hội tụ theo kỳ vọng trong stochastic optimization

Với stochastic gradient, từng bước không nhất thiết làm loss giảm. Mục tiêu thường là hội tụ theo kỳ vọng hoặc trung bình của gradient norm dưới các giả định về smoothness, variance và learning-rate schedule.

Vì vậy, một vài batch loss tăng không tự động có nghĩa thuật toán thất bại. Cần quan sát xu hướng trên nhiều bước và validation.

### 7.6. Hội tụ không đồng nghĩa tổng quát hóa tốt

Training objective có thể hội tụ rất tốt trong khi validation performance kém. Tối ưu hóa trả lời câu hỏi mô hình giảm loss huấn luyện đến đâu; generalization trả lời mô hình hoạt động ra sao trên dữ liệu chưa thấy.

Không dùng training loss nhỏ nhất làm tiêu chí duy nhất để chọn checkpoint cuối.

## 8. Điều kiện dừng huấn luyện

Điều kiện dừng xác định khi nào vòng tối ưu kết thúc. Trong ML, dừng không nhất thiết có nghĩa thuật toán đã tìm thấy nghiệm tối ưu; thường đó là quyết định cân bằng chất lượng validation, chi phí tính toán và rủi ro overfitting.

### 8.1. Maximum epochs hoặc maximum steps

Đặt giới hạn số epoch hoặc số bước cập nhật:

$$
t\ge T_{\max}\Rightarrow\text{stop}.
$$

Đây là điều kiện an toàn để giới hạn tài nguyên và bảo đảm quá trình chạy kết thúc. Tuy nhiên, nó không đảm bảo mô hình đã hội tụ hoặc đạt chất lượng đủ tốt.

### 8.2. Loss change tolerance

Dừng nếu loss thay đổi ít hơn ngưỡng trong nhiều bước liên tiếp:

$$
|J_t-J_{t-1}|<\varepsilon_J.
$$

Nên yêu cầu điều kiện đúng trong một cửa sổ hoặc số lần liên tiếp để tránh dừng do một batch tình cờ có loss gần bằng batch trước.

### 8.3. Gradient norm tolerance

Dừng khi gradient norm đủ nhỏ:

$$
\|\nabla J(\theta_t)\|_2<\varepsilon_g.
$$

Tiêu chí này hữu ích với tối ưu batch/full-gradient và bài toán cần nghiệm stationary. Với SGD mini-batch, cần làm mượt hoặc ước lượng trên một tập dữ liệu cố định để giảm nhiễu.

### 8.4. Validation-based early stopping

Early stopping theo dõi metric trên validation. Nếu metric không cải thiện sau một số epoch, dừng và khôi phục checkpoint tốt nhất.

Quy trình:

1. Sau mỗi epoch, tính validation metric.
2. Nếu cải thiện đủ mức min_delta, lưu checkpoint và đặt lại bộ đếm.
3. Nếu không cải thiện, tăng bộ đếm.
4. Khi bộ đếm đạt patience, dừng.
5. Khôi phục checkpoint có validation metric tốt nhất.

Early stopping là một dạng regularization thực nghiệm: nó giới hạn mức độ mô hình tiếp tục khớp vào training data sau khi validation không còn cải thiện.

### 8.5. Patience và min_delta

- **Patience:** số epoch liên tiếp cho phép không cải thiện trước khi dừng.
- **Min_delta:** mức cải thiện tối thiểu để xem là có tiến triển.

Nếu validation metric nhiễu, patience quá nhỏ khiến dừng sớm. Patience quá lớn làm tốn tài nguyên và có thể overfit lâu hơn.

Min_delta cần theo thang metric. Ví dụ, cải thiện 0,00001 có thể không đáng kể với metric có dao động lớn, nhưng lại quan trọng trong bài toán tối ưu rất chính xác.

### 8.6. Theo dõi loss hay metric?

Có thể theo dõi validation loss, accuracy, F1, AUC hoặc metric nghiệp vụ. Chọn tiêu chí gắn với mục tiêu triển khai:

- Validation loss phản ánh objective và thường nhạy với confidence.
- Accuracy dễ hiểu nhưng có thể bỏ qua class imbalance.
- Macro-F1 cân bằng đóng góp các lớp.
- Recall/precision theo lớp phù hợp khi chi phí lỗi khác nhau.

Nếu metric không liên tục như F1 hoặc accuracy, biến động theo epoch có thể lớn; cần patience phù hợp và có thể theo dõi thêm validation loss.

### 8.7. Reduce learning rate trước khi early stop

Một chiến lược phổ biến:

1. Validation loss plateau.
2. Giảm learning rate.
3. Cho mô hình thêm thời gian tinh chỉnh.
4. Nếu vẫn không cải thiện sau patience dài hơn, dừng.

Scheduler và early stopping có thể dùng chung nhưng cần tránh đặt patience của scheduler và early stopping quá gần nhau khiến mô hình dừng ngay sau khi learning rate vừa giảm.

### 8.8. Dừng khi đạt mục tiêu

Trong ứng dụng có yêu cầu rõ, có thể dừng khi đạt tiêu chí:

- Validation loss dưới một ngưỡng.
- Recall lớp quan trọng đạt mức yêu cầu.
- Tỷ lệ lỗi hoặc chi phí dự báo đạt ngưỡng.
- Thời gian huấn luyện/chi phí inference nằm trong ngân sách.

Điều kiện đạt mục tiêu cần được định nghĩa trước khi xem test. Không điều chỉnh ngưỡng theo kết quả test.

## 9. Early stopping và checkpoint

Early stopping chỉ hữu ích nếu lưu và khôi phục đúng checkpoint.

### 9.1. Best checkpoint

Giả sử validation loss qua epoch:

$$
0.72,\ 0.61,\ 0.55,\ 0.53,\ 0.54,\ 0.57.
$$

Loss tốt nhất là 0,53 ở epoch thứ tư. Nếu dừng ở epoch thứ sáu mà giữ tham số cuối cùng, mô hình có thể kém hơn checkpoint epoch thứ tư. Do đó cần lưu best weights và khôi phục khi dừng.

### 9.2. Checkpoint nên lưu gì?

Ít nhất:

- Model parameters.
- Optimizer state (momentum, moments hoặc adaptive accumulators).
- Scheduler state.
- Epoch/step hiện tại.
- Best validation metric và epoch tương ứng.
- Random state/seed nếu cần tái lập.
- Cấu hình và phiên bản dữ liệu.

Nếu muốn tiếp tục huấn luyện sau khi tạm dừng, chỉ lưu model weights là chưa đủ với optimizer có state.

### 9.3. Validation phải độc lập với training

Không cập nhật gradient từ validation. Nếu dùng validation để chọn threshold, scheduler, architecture hoặc epoch, đó là dữ liệu phát triển; test cuối vẫn cần được giữ độc lập.

Lặp lại tuning quá nhiều lần trên cùng validation cũng có thể overfit vào validation. Với nhiều quyết định, nên dùng cross-validation, nested validation hoặc một tập kiểm tra bổ sung tùy quy mô dữ liệu.

### 9.4. Không early stop theo training loss một cách máy móc

Training loss tiếp tục giảm là điều bình thường trong khi validation loss đã tăng. Nếu mục tiêu là khái quát hóa, checkpoint tốt nhất thường được chọn theo validation metric chứ không phải training loss.

## 10. Đọc đường cong học và chẩn đoán

Loss curve là công cụ chẩn đoán, không chỉ là biểu đồ báo cáo.

### 10.1. Loss giảm ổn định

Nếu training loss giảm đều và validation loss cũng cải thiện, quá trình tối ưu có vẻ đang tiến triển. Tiếp tục theo dõi cho đến khi plateau hoặc đạt mục tiêu.

### 10.2. Loss dao động lớn

Nguyên nhân có thể:

- Learning rate quá cao.
- Batch size quá nhỏ hoặc dữ liệu có phương sai lớn.
- Gradient bị ảnh hưởng bởi outlier.
- Batch normalization hoặc pipeline dữ liệu không ổn định.
- Dữ liệu có lỗi hoặc thứ tự batch tạo ra drift.

Thử giảm learning rate, tăng batch size nếu phù hợp, kiểm tra feature/loss và xem moving average thay vì một batch đơn lẻ.

### 10.3. Loss tăng hoặc phân kỳ

Nếu loss tăng liên tục, thành NaN/Inf hoặc tham số vượt phạm vi:

1. Dừng run để tránh lãng phí.
2. Kiểm tra learning rate và schedule.
3. Kiểm tra NaN/Inf trong input, target, loss và gradient.
4. Kiểm tra gradient norm và clipping.
5. Kiểm tra loss implementation, label encoding và optimizer state.
6. Chạy lại với learning rate thấp hơn trên cùng seed để cô lập nguyên nhân.

### 10.4. Training giảm, validation tăng

Đây là dấu hiệu thường gặp của overfitting hoặc distribution shift. Cần xem:

- Early stopping và regularization.
- Số lượng/độ đại diện của train data.
- Chia train/validation có leakage hoặc khác phân phối không.
- Feature nào tạo khác biệt lớn giữa hai tập.
- Metric theo nhóm/lớp.

Giảm learning rate không phải lúc nào cũng giải quyết overfitting; đôi khi cần dữ liệu, regularization hoặc mô hình phù hợp hơn.

### 10.5. Cả train và validation đều plateau

Có thể giảm learning rate để tinh chỉnh, nhưng trước đó kiểm tra:

- Gradient norm có còn lớn không?
- Learning rate đã giảm về gần 0 chưa?
- Mô hình có đủ năng lực không?
- Feature có tín hiệu không?
- Loss có bị mắc ở vùng phẳng hoặc saddle không?
- Có bug khiến tham số không cập nhật?

Nếu gradient vẫn lớn nhưng loss không giảm, thử schedule khác hoặc kiểm tra conditioning. Nếu gradient rất nhỏ nhưng metric chưa đạt, có thể mô hình đã tối ưu một objective không phù hợp.

### 10.6. Gradient norm và update norm

Theo dõi:

$$
\|g_t\|_2,\qquad
\|\theta_{t+1}-\theta_t\|_2.
$$

Gradient norm lớn nhưng update norm nhỏ có thể do learning rate nhỏ hoặc optimizer scaling. Update norm lớn bất thường có thể báo hiệu bước quá mạnh. Cần đọc cùng loss và scale tham số.

### 10.7. Logging tối thiểu

Mỗi epoch hoặc khoảng bước nên ghi:

- Training loss trung bình.
- Validation loss và metric mục tiêu.
- Learning rate hiện tại.
- Gradient norm hoặc update norm nếu khả thi.
- Epoch/step và thời gian.
- Best checkpoint epoch.
- Số lần không cải thiện (patience counter).

Logging nhất quán giúp so sánh nhiều lần chạy và tìm nguyên nhân khi một mô hình không ổn định.

## 11. Một số bảo đảm hội tụ và giới hạn của chúng

Các bảo đảm lý thuyết giúp hiểu learning rate nên nằm trong vùng nào, nhưng giả định thường đơn giản hơn mạng neural và dữ liệu thực tế.

### 11.1. Smoothness và Lipschitz gradient

Hàm $J$ được gọi là $L$-smooth nếu gradient thay đổi không nhanh hơn:

$$
\|\nabla J(x)-\nabla J(y)\|_2
\le L\|x-y\|_2.
$$

Hằng số $L$ phản ánh mức biến thiên của gradient, liên quan đến độ cong lớn nhất của hàm theo nghĩa phù hợp. Với gradient descent trên hàm lồi, khả vi và $L$-smooth, chọn learning rate cố định trong vùng đủ bảo thủ như:

$$
0<\eta\le\frac{1}{L}
$$

cho phép có bảo đảm loss không tăng theo bước trong điều kiện chuẩn của định lý. Các kết quả hội tụ cụ thể còn phụ thuộc giả định về miền tối ưu, tính lồi và cách đo sai số.

Trong thực tế, $L$ thường không biết chính xác; deep neural network còn không lồi. Do đó, công thức này giúp hiểu quan hệ giữa curvature và bước cập nhật chứ không cung cấp một learning rate có thể dùng trực tiếp cho mọi mô hình.

### 11.2. Strong convexity

Nếu hàm còn strongly convex với hằng số $\mu>0$, nghiệm tối ưu là duy nhất và gradient descent có thể hội tụ tuyến tính với learning rate phù hợp. Tốc độ phụ thuộc condition number:

$$
\kappa=\frac{L}{\mu}.
$$

Condition number lớn nghĩa là bề mặt loss có hướng cong rất khác nhau; gradient descent có thể zigzag và cần nhiều bước. Feature scaling hoặc preconditioning có thể cải thiện conditioning.

### 11.3. Stochastic gradient

SGD dùng gradient ước lượng:

$$
g_t=\nabla J(\theta_t)+\xi_t,
$$

trong đó $\xi_t$ là nhiễu do sampling mini-batch. Nếu learning rate cố định, thuật toán có thể dao động quanh vùng tối ưu thay vì hội tụ chính xác về một điểm. Learning rate giảm dần phù hợp có thể giảm dao động và cải thiện hội tụ theo các giả định về gradient noise.

### 11.4. Dừng thực nghiệm không phải chứng minh hội tụ

Early stopping, maximum epochs hoặc validation plateau là quy tắc vận hành. Chúng không chứng minh đã đạt global optimum. Báo cáo nên phân biệt:

- **Optimization status:** số bước, gradient norm, loss change và lý do dừng.
- **Model selection status:** checkpoint nào được chọn theo validation.
- **Generalization status:** metric trên test độc lập.

## 12. Quy trình chọn learning rate và điểm dừng

Một quy trình có thể áp dụng cho nhiều mô hình cổ điển và neural network:

1. **Kiểm tra dữ liệu:** scale feature, nhãn, missing, outlier và leakage.
2. **Chọn optimizer:** bắt đầu từ một optimizer phù hợp, chưa cần thử quá nhiều biến thể.
3. **Chọn vùng learning rate:** dùng log-scale search hoặc range test ngắn.
4. **Chạy baseline:** theo dõi train/validation loss, metric và learning rate.
5. **Chẩn đoán:** phân biệt divergence, oscillation, slow progress, plateau và overfitting.
6. **Chọn schedule:** constant, decay, warmup hoặc reduce-on-plateau theo tín hiệu.
7. **Thiết lập stopping:** max steps, early stopping, patience, min_delta và checkpoint.
8. **Chạy lại nhiều seed:** kiểm tra kết quả có ổn định không.
9. **Đánh giá cuối:** dùng test một lần sau khi cấu hình đã chốt.
10. **Ghi lý do dừng:** hội tụ gần đúng, validation plateau, đạt mục tiêu hay hết ngân sách.

### 12.1. Gợi ý khi chọn giữa các tình huống

| Quan sát | Hướng xử lý ban đầu |
| --- | --- |
| Loss giảm rất chậm từ đầu, gradient còn rõ | Thử tăng learning rate có kiểm soát; kiểm tra scale và optimizer. |
| Loss tăng mạnh hoặc NaN | Dừng run, giảm learning rate và kiểm tra dữ liệu/gradient/loss. |
| Loss dao động lớn quanh xu hướng giảm | Giảm learning rate, xem batch size và gradient variance. |
| Train và validation cùng plateau | Kiểm tra gradient, schedule, feature và năng lực mô hình; cân nhắc giảm learning rate để tinh chỉnh. |
| Train loss giảm nhưng validation tăng | Dùng early stopping/checkpoint; kiểm tra overfitting và shift. |
| Validation plateau nhưng gradient còn ổn định | Thử reduce-on-plateau rồi cho thêm patience. |
| Metric đạt yêu cầu và ổn định | Dừng theo tiêu chí mục tiêu, không cần tối ưu thêm vô hạn. |

### 12.2. Những gì cần giữ cố định khi so sánh

Khi so sánh learning rate hoặc schedule, giữ cố định:

- Train/validation split.
- Preprocessing và feature set.
- Model architecture và initialization policy.
- Batch size, optimizer và regularization nếu đang chỉ kiểm tra learning rate.
- Số seed hoặc ngân sách tính toán.

Nếu thay nhiều yếu tố cùng lúc, không thể quy sự khác biệt cho learning rate. Khi cần thay optimizer hoặc batch size, xem đó là thí nghiệm riêng hoặc dùng thiết kế factorial có kiểm soát.

## 13. Thực hành Python: gradient descent, cosine schedule và early stopping

Ví dụ dùng NumPy để huấn luyện logistic regression trên dữ liệu phân loại giả lập. Ta dùng full-batch gradient descent, cosine decay, theo dõi gradient norm và validation loss, dừng theo patience rồi khôi phục checkpoint validation tốt nhất.

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
)

# Tao du lieu gia lap.
X, y = make_classification(
    n_samples=3000,
    n_features=12,
    n_informative=7,
    n_redundant=3,
    weights=[0.70, 0.30],
    class_sep=1.0,
    random_state=42,
)

# Tach test truoc; validation chi dung de chon checkpoint.
X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=10,
)
X_train, X_valid, y_train, y_valid = train_test_split(
    X_dev,
    y_dev,
    test_size=0.25,
    stratify=y_dev,
    random_state=11,
)

# Fit scaler tren train, sau do transform validation/test.
scaler = StandardScaler()
X_train = scaler.fit_transform(X_train)
X_valid = scaler.transform(X_valid)
X_test = scaler.transform(X_test)

def sigmoid(z):
    z = np.clip(z, -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-z))

def binary_log_loss(X, y, weights, bias, l2=1e-3):
    logits = X @ weights + bias
    data_loss = np.mean(
        np.logaddexp(0.0, logits) - y * logits
    )
    penalty = 0.5 * l2 * np.sum(weights ** 2)
    return float(data_loss + penalty)

def cosine_lr(epoch, total_epochs, lr_max, lr_min):
    progress = epoch / max(1, total_epochs - 1)
    return lr_min + 0.5 * (lr_max - lr_min) * (
        1.0 + np.cos(np.pi * progress)
    )

def train_logistic(
    X_train,
    y_train,
    X_valid,
    y_valid,
    max_epochs=500,
    lr_max=0.2,
    lr_min=0.005,
    patience=25,
    min_delta=1e-5,
    l2=1e-3,
):
    weights = np.zeros(X_train.shape[1], dtype=float)
    bias = 0.0

    best_weights = weights.copy()
    best_bias = bias
    best_valid_loss = np.inf
    best_epoch = 0
    wait = 0
    history = []

    for epoch in range(max_epochs):
        learning_rate = cosine_lr(
            epoch, max_epochs, lr_max, lr_min
        )

        probabilities = sigmoid(X_train @ weights + bias)
        error = probabilities - y_train
        grad_w = (X_train.T @ error) / len(y_train) + l2 * weights
        grad_b = float(np.mean(error))
        grad_norm = float(
            np.sqrt(np.sum(grad_w ** 2) + grad_b ** 2)
        )

        weights -= learning_rate * grad_w
        bias -= learning_rate * grad_b

        train_loss = binary_log_loss(
            X_train, y_train, weights, bias, l2
        )
        valid_loss = binary_log_loss(
            X_valid, y_valid, weights, bias, l2
        )

        history.append({
            "epoch": epoch + 1,
            "learning_rate": learning_rate,
            "train_loss": train_loss,
            "valid_loss": valid_loss,
            "gradient_norm": grad_norm,
        })

        if valid_loss < best_valid_loss - min_delta:
            best_valid_loss = valid_loss
            best_weights = weights.copy()
            best_bias = bias
            best_epoch = epoch + 1
            wait = 0
        else:
            wait += 1

        if wait >= patience:
            break

    return {
        "weights": best_weights,
        "bias": best_bias,
        "best_epoch": best_epoch,
        "best_valid_loss": best_valid_loss,
        "history": history,
        "stopped_epoch": len(history),
    }

result = train_logistic(
    X_train,
    y_train,
    X_valid,
    y_valid,
)

# Danh gia checkpoint tot nhat tren test sau khi da chot quy trinh.
test_prob = sigmoid(
    X_test @ result["weights"] + result["bias"]
)
test_pred = (test_prob >= 0.5).astype(int)

print("Best epoch:", result["best_epoch"])
print("Stopped epoch:", result["stopped_epoch"])
print("Best validation loss:", result["best_valid_loss"])
print("Test accuracy:", accuracy_score(y_test, test_pred))
print("Test balanced accuracy:",
      balanced_accuracy_score(y_test, test_pred))
print("Test macro F1:", f1_score(y_test, test_pred, average="macro"))

# Xem cac epoch dau/cuoi va learning rate tuong ung.
for row in result["history"][:3] + result["history"][-3:]:
    print(row)
~~~

### 13.1. Giải thích vòng huấn luyện

- StandardScaler chỉ fit trên train, tránh dùng thống kê validation/test khi fit preprocessing.
- Cosine schedule giảm learning rate trơn từ lr_max về lr_min trong số epoch tối đa.
- Gradient được tính từ train; validation chỉ dùng tính loss và chọn checkpoint.
- min_delta yêu cầu validation loss cải thiện đủ mức mới reset patience.
- Khi patience đạt giới hạn, vòng lặp dừng và trả về best weights, không phải weights ở epoch cuối.
- Test được dùng sau khi đã chọn quy trình, không tham gia chọn learning rate hoặc epoch.

### 13.2. Hạn chế của ví dụ

Ví dụ dùng full-batch gradient descent cho logistic regression lồi với regularization L2. Mạng neural, mini-batch SGD, Adam hoặc loss phức tạp có thể có đường cong và tiêu chí phù hợp khác. Trong production, cần lưu checkpoint đầy đủ, nhiều seed và log metric theo lớp/nhóm.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chọn learning rate chỉ bằng một lần chạy | Kết quả có thể do seed hoặc batch order. | Thử nhiều seed và log-scale range. |
| Learning rate quá cao | Loss dao động, tăng hoặc phân kỳ. | Giảm learning rate và kiểm tra gradient/data. |
| Learning rate quá thấp | Huấn luyện chậm hoặc plateau sớm. | Kiểm tra gradient, scale và thử vùng learning rate lớn hơn. |
| Giữ learning rate cố định cho mọi giai đoạn | Bước đầu/ cuối có thể không phù hợp. | Thử schedule có warmup/decay nếu cần. |
| Đổi nhiều yếu tố cùng lúc | Không biết yếu tố nào tạo khác biệt. | Ablation và giữ các điều kiện khác cố định. |
| Tăng learning rate theo batch size một cách máy móc | Có thể gây mất ổn định. | Xác nhận bằng range test, warmup và validation. |
| Xem loss plateau là đã hội tụ | Có thể do gradient nhỏ, schedule quá thấp hoặc model thiếu tín hiệu. | Kiểm tra gradient norm, update norm và metric. |
| Dừng theo một batch loss | Dao động stochastic có thể gây dừng sai. | Dùng trung bình theo epoch/cửa sổ và patience. |
| Dừng theo training loss nhỏ nhất | Có thể chọn checkpoint overfit. | Chọn theo validation và giữ test độc lập. |
| Không lưu best checkpoint | Giữ lại weights sau khi validation đã xấu đi. | Lưu và khôi phục best weights. |
| Patience quá ngắn | Dừng trước khi scheduler có cơ hội cải thiện. | Phối hợp patience của scheduler và early stopping. |
| Patience quá dài | Tốn tài nguyên và tăng nguy cơ overfit. | Dựa trên noise validation và ngân sách. |
| Dùng gradient norm mini-batch như bằng chứng tuyệt đối | Gradient nhiễu theo batch. | Làm mượt hoặc đo trên tập cố định. |
| Nhầm hội tụ với generalization | Training loss tốt nhưng test kém. | Báo riêng optimization status và test metrics. |
| Bỏ qua scale feature | Conditioning xấu và gradient zigzag. | Fit scaler trên train và kiểm tra feature range. |
| Xem NaN/Inf chỉ là learning rate | Có thể là lỗi dữ liệu, loss hoặc mixed precision. | Kiểm tra toàn bộ pipeline và gradient. |

## 15. Bài tập tự luyện

### Bài 1 — Ảnh hưởng của learning rate

Xét hàm:

$$
J(\theta)=\frac{1}{2}\theta^2,\qquad \theta_0=4.
$$

a. Viết công thức cập nhật gradient descent.

b. Tính $\theta_1$ với $\eta=0,5$.

c. Điều gì xảy ra khi $\eta=2$?

d. Điều gì xảy ra khi $\eta=2,2$?

### Bài 2 — Chẩn đoán learning rate

Một mô hình có training loss tăng/giảm mạnh giữa các epoch và đôi lúc thành NaN.

a. Nêu nguyên nhân liên quan learning rate.

b. Nêu ít nhất hai nguyên nhân khác cần kiểm tra.

c. Đề xuất thứ tự xử lý.

### Bài 3 — Chọn schedule

Một mô hình học nhanh trong 10 epoch đầu, sau đó validation loss plateau. Training loss vẫn giảm chậm.

a. Schedule nào đáng thử?

b. Vì sao reduce-on-plateau có thể phù hợp?

c. Cần tránh điều gì khi phối hợp scheduler với early stopping?

### Bài 4 — Tiêu chí hội tụ

Một lần huấn luyện có:

- Gradient norm giảm từ 2,0 xuống 0,0008.
- Relative loss change trong 5 epoch cuối dưới 0,0001.
- Validation loss bắt đầu tăng.

a. Có thể kết luận đã hội tụ global optimum không?

b. Có thể chọn checkpoint nào?

c. Nêu một tiêu chí khác cần xem.

### Bài 5 — Patience và min_delta

Validation loss tốt nhất hiện tại là 0,420. min_delta = 0,002 và patience = 3. Ba epoch tiếp theo lần lượt có validation loss 0,419; 0,4185; 0,417.

a. Theo quy tắc cải thiện ít nhất min_delta so với best hiện tại, epoch nào được xem là cải thiện?

b. Bộ đếm patience thay đổi thế nào?

c. Vì sao cần xác định rõ min_delta so với best hay so với epoch liền trước?

### Bài 6 — Training và validation

Training loss giảm liên tục từ 0,8 xuống 0,1, trong khi validation loss giảm đến 0,35 rồi tăng lên 0,6.

a. Dấu hiệu này gợi ý điều gì?

b. Có nên tiếp tục đến khi training loss bằng 0 không?

c. Cần lưu checkpoint nào?

### Bài 7 — Batch size và learning rate

Một nhóm tăng batch size từ 64 lên 512 và giữ nguyên learning rate.

a. Gradient estimate có thay đổi phương sai như thế nào trong điều kiện lấy mẫu tương tự?

b. Vì sao không thể khẳng định phải tăng learning rate theo đúng tỷ lệ 8 lần?

c. Nêu cách kiểm tra thực nghiệm.

### Bài 8 — Stochastic convergence

Training loss theo batch lần lượt là 0,52; 0,48; 0,55; 0,46; 0,50.

a. Có thể kết luận optimizer không hội tụ chỉ từ chuỗi này không?

b. Nên theo dõi thêm gì?

c. Vì sao moving average hữu ích?

### Bài 9 — Thiết kế quy trình dừng

Một mô hình phân loại có lớp hiếm cần recall cao. Validation F1 dao động nhưng validation loss giảm ổn định.

a. Nên theo dõi metric nào để chọn checkpoint?

b. Có thể dùng validation loss làm tín hiệu phụ như thế nào?

c. Nêu cách chọn patience và kiểm tra trên test.

### Gợi ý tự đối chiếu

1. (a) $\theta_{t+1}=(1-\eta)\theta_t$. (b) $\theta_1=2$. (c) Với $\eta=2$, $\theta_1=-4$, độ lớn không giảm và dao động. (d) Với $\eta=2,2$, $\theta_1=-4,8$, độ lớn tăng; lặp lại sẽ phân kỳ.
2. (a) Learning rate có thể quá lớn. (b) NaN trong input/target, loss không ổn định, gradient exploding, mixed precision overflow hoặc bug optimizer. (c) Dừng run, kiểm tra dữ liệu/loss/gradient, giảm learning rate và chạy lại có kiểm soát.
3. (a) Reduce-on-plateau hoặc cosine/step decay. (b) Nó giảm bước khi validation không còn cải thiện. (c) Patience scheduler và early stopping không nên khiến dừng ngay sau khi vừa giảm learning rate.
4. (a) Không; gradient nhỏ và loss ổn định không chứng minh global optimum. (b) Checkpoint có validation loss/metric tốt nhất trước khi tăng. (c) Kiểm tra update norm, metric theo lớp hoặc nhiều seed.
5. (a) Epoch đầu 0,419 cải thiện 0,001 < 0,002 nên không tính; epoch hai 0,4185 cải thiện 0,0015 so với best cũ nên vẫn không đủ; epoch ba 0,417 cải thiện 0,003 so với best cũ nên đủ. (b) Bộ đếm tăng 1, 2 rồi reset về 0. (c) Hai cách so sánh cho kết quả patience khác nhau; phải định nghĩa nhất quán.
6. (a) Overfitting có thể xảy ra. (b) Không; validation đã suy giảm. (c) Lưu checkpoint tại validation loss tốt nhất hoặc metric mục tiêu tốt nhất.
7. (a) Với batch độc lập và cùng phân phối, phương sai gradient trung bình thường giảm khi batch lớn hơn. (b) Quan hệ tuyến tính chỉ là heuristic trong một số điều kiện, còn phụ thuộc optimizer, normalization, kiến trúc và warmup. (c) Range test, nhiều seed, so sánh cùng số mẫu/compute và theo dõi validation.
8. (a) Không; batch loss có nhiễu. (b) Epoch-average loss, validation loss, gradient norm và xu hướng qua nhiều bước. (c) Moving average giảm nhiễu ngẫu nhiên để nhìn xu hướng.
9. (a) Recall lớp hiếm hoặc metric chi phí đã định trước, có thể dùng macro-F1. (b) Theo dõi validation loss để đánh giá calibration/fit và hỗ trợ khi F1 dao động, nhưng không để nó thay thế mục tiêu recall. (c) Chọn patience theo mức nhiễu validation, lưu best checkpoint theo metric mục tiêu và chỉ đánh giá test sau khi chốt.

## 16. Checklist lựa chọn learning rate và điều kiện dừng

- [ ] Đã kiểm tra scale feature, dữ liệu và nhãn?
- [ ] Đã chọn optimizer và learning rate baseline có căn cứ?
- [ ] Đã thử learning rate theo log scale hoặc range test?
- [ ] Đã theo dõi train loss, validation loss và metric mục tiêu?
- [ ] Đã kiểm tra loss dao động, plateau, NaN/Inf và gradient norm?
- [ ] Đã chọn schedule phù hợp với thời lượng và hành vi validation?
- [ ] Đã xem xét tương tác với batch size, momentum và weight decay?
- [ ] Đã phân biệt gradient convergence với validation early stopping?
- [ ] Đã đặt max epochs/steps làm giới hạn tài nguyên?
- [ ] Patience và min_delta có phù hợp độ nhiễu/thang metric?
- [ ] Có lưu và khôi phục best checkpoint?
- [ ] Có lưu optimizer/scheduler state khi cần resume?
- [ ] Validation không tham gia cập nhật gradient?
- [ ] Test cuối được giữ độc lập khỏi tuning?
- [ ] Đã chạy nhiều seed và báo độ dao động?
- [ ] Đã ghi learning rate cuối, epoch tốt nhất và lý do dừng?
- [ ] Đã kiểm tra metric theo lớp/nhóm và mục tiêu nghiệp vụ?

## 17. Tổng kết

Learning rate điều khiển độ lớn bước cập nhật tham số. Giá trị quá lớn có thể gây dao động hoặc phân kỳ; giá trị quá nhỏ làm quá trình học chậm. Việc lựa chọn cần xét optimizer, batch size, scale dữ liệu, độ cong loss và giai đoạn huấn luyện. Constant learning rate là baseline; step/exponential/cosine decay, warmup, reduce-on-plateau và schedule theo chu kỳ là các lựa chọn tùy tình huống.

Hội tụ có thể được theo dõi qua gradient norm, thay đổi loss, thay đổi tham số hoặc objective gap khi có nghiệm tham chiếu. Với stochastic optimization, từng batch loss có thể tăng giảm do nhiễu. Các tiêu chí này không chứng minh mô hình đã đạt global optimum và cũng không bảo đảm khả năng khái quát hóa.

Điều kiện dừng thực tế thường kết hợp maximum steps, validation-based early stopping, patience, min_delta và mục tiêu nghiệp vụ. Cần lưu best checkpoint, khôi phục đúng tham số và giữ test độc lập. Đọc đường cong train/validation cùng learning rate, gradient norm và metric theo lớp giúp phân biệt lỗi tối ưu, overfitting và giới hạn của dữ liệu/mô hình.

**Một quy trình tối ưu tốt không chỉ tìm learning rate làm loss giảm nhanh, mà còn theo dõi được vì sao mô hình tiến triển, khi nào nên dừng và checkpoint nào thực sự đáp ứng mục tiêu khái quát hóa.**
