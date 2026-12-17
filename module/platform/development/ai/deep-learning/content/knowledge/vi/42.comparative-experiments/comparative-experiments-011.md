# So sánh optimizer, learning rate schedule và batch size

Khi huấn luyện mạng nơ-ron, optimizer, learning rate schedule và batch size cùng quyết định cách mô hình cập nhật parameters qua từng bước. Một optimizer có thể hội tụ nhanh với learning rate này nhưng không ổn định với learning rate khác; batch size thay đổi gradient noise và số lần cập nhật trong một epoch; schedule quyết định learning rate biến đổi theo thời gian. Vì ba yếu tố tương tác với nhau, không thể kết luận một optimizer “tốt nhất” chỉ từ một lần chạy hoặc một cấu hình riêng lẻ.

So sánh có ý nghĩa cần xác định trước mục tiêu: đạt chất lượng tốt nhất, hội tụ nhanh nhất theo số updates, giảm thời gian thực tế, hay tối ưu chất lượng trong một compute/memory budget. Sau đó kiểm soát dữ liệu, preprocessing, model initialization, số seeds, validation protocol và cách tính budget. Kết quả phải thể hiện cả chất lượng cuối, tốc độ hội tụ, độ ổn định và chi phí.

Bài học thuộc chương **So sánh thực nghiệm** của mô-đun **AI_DEEP_LEARNING**. Mô-đun nghiên cứu thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào thiết kế thí nghiệm để so sánh optimizer, learning rate schedule và batch size một cách công bằng, có thể tái lập và có diễn giải thống kê phù hợp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của optimizer, learning rate schedule và batch size trong training dynamics.
2. Phân biệt SGD, SGD with momentum, Adam và AdamW.
3. Giải thích decoupled weight decay trong AdamW.
4. Phân biệt step-based, epoch-based và metric-based learning rate schedules.
5. So sánh warmup, step decay, cosine decay, exponential decay và OneCycle.
6. Tính effective/global batch size khi dùng nhiều devices và gradient accumulation.
7. Phân tích ảnh hưởng của batch size đến gradient noise, memory, throughput và convergence.
8. Thiết kế thí nghiệm factorial để phát hiện interaction effects.
9. Xác định budget fairness theo epochs, optimizer updates, samples/tokens hoặc wall-clock/compute.
10. Thực hiện multi-seed comparisons và báo cáo uncertainty.
11. Xây dựng PyTorch experiment skeleton cho optimizer/scheduler/batch sweeps.
12. Diễn giải kết quả theo quality, time-to-quality và deployment/training cost.

## 2. Ba yếu tố cần so sánh

### 2.1. Optimizer

Optimizer xác định cách gradients được chuyển thành parameter updates. Các optimizer khác nhau về:

- Cách dùng gradient hiện tại và lịch sử gradients.
- Adaptive scaling theo từng parameter.
- Momentum hoặc moving averages.
- Weight decay/regularization semantics.
- Memory state và compute overhead.
- Độ nhạy với learning rate và batch size.

### 2.2. Learning rate schedule

Schedule quy định learning rate theo optimizer update, epoch hoặc metric:

$$
\eta_t=f(t;\eta_{\max},\eta_{\min},\ldots).
$$

Schedule có thể có warmup, plateau, decay hoặc restart. Hai optimizer dùng cùng một scalar learning rate ban đầu nhưng schedule khác nhau thực chất là hai training procedures khác nhau.

### 2.3. Batch size

Batch size xác định số examples (hoặc tokens) đóng góp vào một gradient estimate. Batch lớn thường giảm variance của minibatch gradient nhưng tăng memory và có thể giảm số optimizer updates trong cùng một lượt dữ liệu.

Với data parallelism và gradient accumulation:

$$
B_{\mathrm{effective}}=
B_{\mathrm{per\ device}}\times
D\times A,
$$

trong đó $D$ là số devices/ranks và $A$ là số microbatches tích lũy trước một optimizer step. Công thức giả định các microbatches có kích thước bằng nhau.

### 2.4. Vì sao phải xem xét tương tác?

Learning rate phù hợp với batch 32 có thể không phù hợp với batch 512. AdamW và SGD có thể phản ứng khác nhau với cùng cosine schedule. Do đó, so sánh từng yếu tố riêng lẻ mà giữ những yếu tố còn lại ở một giá trị tùy ý có thể bỏ lỡ interaction effects.

## 3. Training objective và gradient updates

Cho dataset có $N$ examples, empirical objective:

$$
\mathcal L(\theta)=
\frac1N\sum_{i=1}^{N}
\ell(f_\theta(x_i),y_i).
$$

Tại step $t$, minibatch $\mathcal B_t$ tạo stochastic gradient:

$$
g_t=
\frac1{|\mathcal B_t|}
\sum_{i\in\mathcal B_t}
\nabla_\theta\ell_i(\theta_t).
$$

Optimizer dùng $g_t$ và state nội bộ để cập nhật:

$$
\theta_{t+1}=
\operatorname{Update}(\theta_t,g_t,s_t,\eta_t),
$$

trong đó $s_t$ là optimizer state và $\eta_t$ là learning rate tại step đó.

### 3.1. Batch gradient và minibatch gradient

Full-batch gradient dùng toàn bộ training set trong một update. Minibatch gradient chỉ dùng một phần dữ liệu, tạo estimate nhiễu hơn nhưng cho phép cập nhật thường xuyên và tận dụng hardware parallelism.

### 3.2. Gradient noise

Nếu examples được lấy mẫu độc lập và gradient covariance hữu hạn, variance của minibatch mean thường giảm xấp xỉ theo $1/B$:

$$
\operatorname{Var}(g_B)\propto\frac1B.
$$

Đây là trực giác trong điều kiện đơn giản; dữ liệu có correlation, sampling không đồng đều hoặc batch construction đặc biệt có thể làm quan hệ khác đi. Gradient noise ảnh hưởng optimization trajectory và có thể ảnh hưởng generalization.

### 3.3. Số updates trong một epoch

Với $N$ training examples và batch size $B$, nếu drop_last=False:

$$
S_{\mathrm{epoch}}=
\left\lceil\frac NB\right\rceil.
$$

Nếu drop_last=True, số batches thường là $\lfloor N/B\rfloor$. Khi tăng batch size, số updates/epoch giảm. Vì vậy, cùng số epochs không đồng nghĩa cùng số optimizer updates.

### 3.4. Training progress có nhiều trục

Nên theo dõi đồng thời:

- Epochs hoặc passes qua dữ liệu.
- Optimizer updates.
- Samples/tokens đã xử lý.
- Wall-clock time.
- FLOPs hoặc accelerator-hours nếu có thể ước lượng.

Một phương pháp có thể hội tụ nhanh hơn theo updates nhưng chậm hơn theo wall-clock, hoặc đạt quality cao hơn khi xử lý cùng số samples nhưng cần batch lớn hơn.

## 4. Optimizer: SGD và momentum

### 4.1. Stochastic Gradient Descent

SGD cơ bản cập nhật:

$$
\theta_{t+1}=
\theta_t-\eta_tg_t.
$$

Learning rate $\eta_t$ quyết định độ dài bước. Nếu quá lớn, training có thể dao động hoặc diverge; nếu quá nhỏ, tiến triển chậm hoặc mắc ở vùng phẳng.

### 4.2. SGD with momentum

Momentum tích lũy gradient history:

$$
v_t=\mu v_{t-1}+g_t,
$$

$$
\theta_{t+1}=\theta_t-\eta_t v_t,
$$

với momentum coefficient $0\le\mu<1$. Một số implementations dùng dampening, Nesterov momentum hoặc scale khác; khi so sánh phải ghi rõ convention.

Momentum giúp tích lũy hướng gradient nhất quán và giảm dao động theo một số directions. Nó thêm state cho mỗi parameter và có thể cần tune momentum/learning rate.

### 4.3. Nesterov momentum

Nesterov momentum đánh giá gradient tại một look-ahead position theo convention optimizer cụ thể. Nó có thể cải thiện optimization trong một số bài toán, nhưng không bảo đảm luôn tốt hơn classical momentum.

### 4.4. Ưu và nhược điểm của SGD

**Ưu điểm:**

- Update đơn giản, state nhỏ (ngoài momentum buffer).
- Có thể đạt generalization tốt trong nhiều vision tasks khi tune phù hợp.
- Hành vi learning rate và weight decay tương đối dễ diễn giải.

**Hạn chế:**

- Nhạy với learning rate, momentum và schedule.
- Có thể cần tuning lâu.
- Khó dùng một learning rate duy nhất cho parameters có scale/curvature khác nhau.

### 4.5. Weight decay với SGD

Với coupled L2 penalty, objective có thể viết:

$$
\mathcal L_{\mathrm{total}}(\theta)=
\mathcal L_{\mathrm{data}}(\theta)+
\frac{\lambda}{2}\|\theta\|_2^2.
$$

Gradient thêm $\lambda\theta$, nên update tương đương:

$$
\theta_{t+1}=
(1-\eta_t\lambda)\theta_t-\eta_tg_t
$$

theo convention SGD đơn giản. Trong practice, weight decay có thể áp dụng theo parameter groups và loại trừ bias/normalization parameters tùy recipe.

## 5. Optimizer thích nghi: Adam và AdamW

### 5.1. Adam

Adam duy trì moving averages của gradient và squared gradient:

$$
m_t=\beta_1m_{t-1}+(1-\beta_1)g_t,
$$

$$
v_t=\beta_2v_{t-1}+(1-\beta_2)g_t^2.
$$

Do $m_t,v_t$ khởi tạo từ zero, Adam dùng bias corrections:

$$
\hat m_t=\frac{m_t}{1-\beta_1^t},
\qquad
\hat v_t=\frac{v_t}{1-\beta_2^t}.
$$

Update:

$$
\theta_{t+1}=
\theta_t-\eta_t
\frac{\hat m_t}{\sqrt{\hat v_t}+\epsilon}.
$$

Adam thích nghi step size theo từng parameter dựa trên moment estimates. Các default $\beta_1,\beta_2,\epsilon$ phổ biến không phải tối ưu cho mọi task.

### 5.2. AdamW và decoupled weight decay

AdamW tách weight decay khỏi adaptive gradient update:

$$
\theta_{t+1}=
(1-\eta_t\lambda)\theta_t
-\eta_t\frac{\hat m_t}
{\sqrt{\hat v_t}+\epsilon}.
$$

Đây là dạng minh họa; thứ tự/chi tiết implementation có thể khác theo framework và parameter groups. Điểm cốt lõi là weight decay được áp dụng trực tiếp lên parameters thay vì đưa $\lambda\theta$ vào gradient rồi để Adam adaptive scaling biến đổi nó.

### 5.3. Vì sao AdamW khác Adam cộng L2 penalty?

Với optimizer thích nghi, đưa L2 penalty vào gradient làm thành phần regularization đi qua moment estimates và adaptive denominator. Decoupled weight decay không đi qua cùng phép biến đổi đó. Vì vậy, cùng một numeric coefficient không có nghĩa hai cách regularize tương đương.

### 5.4. Ưu và nhược điểm của AdamW

**Ưu điểm:**

- Thường hội tụ nhanh trong nhiều transformer, NLP và bài toán có gradients scale khác nhau.
- Ít nhạy hơn SGD trong một số settings, dù vẫn cần tuning.
- Decoupled weight decay có semantics rõ ràng hơn khi dùng adaptive optimizer.

**Hạn chế:**

- Cần lưu moment states, tăng memory.
- Có thể cần tuning learning rate, betas và weight decay.
- Validation quality/generalization có thể khác SGD; tốc độ loss giảm không bảo đảm test performance cao hơn.

### 5.5. Parameter groups

Có thể dùng learning rate hoặc weight decay khác nhau cho các parameter groups, ví dụ pretrained backbone và task head. Một số recipe không áp dụng weight decay cho bias và normalization parameters. Khi so sánh optimizers, phải giữ group definitions nhất quán hoặc giải thích đây là một biến thí nghiệm.

## 6. Các optimizer khác và tiêu chí lựa chọn

### 6.1. Adagrad

Adagrad tích lũy squared gradients:

$$
r_t=r_{t-1}+g_t^2,
\qquad
\theta_{t+1}=
\theta_t-\frac{\eta}{\sqrt{r_t}+\epsilon}g_t.
$$

Learning rates hiệu dụng giảm theo thời gian. Nó có thể phù hợp với sparse features nhưng accumulated denominator có thể tăng liên tục và làm updates rất nhỏ.

### 6.2. RMSprop

RMSprop dùng exponential moving average của squared gradients thay vì tổng tích lũy không giới hạn. Nó chuẩn hóa updates theo recent gradient scale; cần tune decay factor và learning rate.

### 6.3. Adafactor

Adafactor xấp xỉ second-moment statistics theo factorized form cho một số tensors, giảm optimizer-state memory so với lưu đầy đủ elementwise moments. Nó được dùng trong một số large-scale transformer training; cần chú ý relative step, parameter scaling và implementation-specific settings.

### 6.4. Lion và các optimizer mới

Lion dùng momentum-like state và sign-based updates, có thể giảm optimizer-state memory so với AdamW trong một số implementations. Tuy nhiên, nó cần hyperparameter tuning riêng và không nên được so sánh chỉ bằng cách copy learning rate của AdamW.

### 6.5. Bảng so sánh khái niệm

| Optimizer | State chính | Đặc điểm | Điểm cần tune |
| --- | --- | --- | --- |
| SGD | Không có state lớn | Update theo gradient | Learning rate |
| SGD + momentum | Momentum buffer | Tích lũy hướng gradient | LR, momentum, dampening |
| Adam | First/second moments | Adaptive per-parameter scaling | LR, betas, epsilon |
| AdamW | First/second moments | Adam + decoupled weight decay | LR, betas, weight decay |
| Adagrad | Accumulated squared gradients | LR hiệu dụng giảm dần | LR, epsilon |
| RMSprop | Moving average squared gradients | Adaptive scaling theo recent history | LR, decay |
| Adafactor | Factorized second-moment state (tùy tensor) | Tiết kiệm optimizer memory | Relative step, scale, LR |
| Lion | Momentum-like state | Sign-based update | LR, betas, weight decay |

Không có optimizer tốt nhất cho mọi model/dataset. Lựa chọn nên dựa trên validation quality, convergence, stability, memory và wall-clock cost.

## 7. Learning rate và schedule

Learning rate xác định mức thay đổi parameters ở mỗi update. Schedule làm learning rate thay đổi theo training progress:

$$
\eta_t=f(t).
$$

### 7.1. Constant learning rate

$$
\eta_t=\eta_0.
$$

Constant LR dễ phân tích và hữu ích làm baseline. Tuy nhiên, một LR đủ lớn để học nhanh ban đầu có thể gây dao động ở giai đoạn cuối; LR nhỏ thì học chậm.

### 7.2. Step decay

Giảm LR theo các milestones:

$$
\eta_t=\eta_0\gamma^{k(t)},
$$

trong đó $k(t)$ là số milestones đã đi qua và $0<\gamma<1$. Step decay đơn giản, nhưng kết quả phụ thuộc milestone placement.

### 7.3. Multi-step decay

Multi-step schedule đặt nhiều milestones, ví dụ giảm LR ở một số epochs đã định. Milestones cần được chuyển đổi đúng nếu thay dataset size hoặc batch size làm số updates/epoch thay đổi.

### 7.4. Exponential decay

$$
\eta_t=\eta_0\gamma^t
$$

với $\gamma$ gần 1 khi $t$ là từng update; trong thực tế thường parameterize theo epoch hoặc decay interval. Exponential decay mượt hơn step decay nhưng cần chọn decay rate và total duration.

### 7.5. Cosine decay

Cosine schedule giảm LR từ $\eta_{\max}$ về $\eta_{\min}$:

$$
\eta_t=
\eta_{\min}
+\frac12(\eta_{\max}-\eta_{\min})
\left(1+\cos\frac{\pi t}{T_{\max}}\right),
$$

với $0\le t\le T_{\max}$. Nó tạo decay mượt, thường dùng trong vision và transformer training. Cần định nghĩa $T_{\max}$ theo optimizer steps hay epochs.

### 7.6. Linear decay

$$
\eta_t=
\eta_{\max}-
(\eta_{\max}-\eta_{\min})\frac{t}{T_{\max}}.
$$

Linear decay dễ triển khai, phổ biến trong fine-tuning transformer cùng warmup.

### 7.7. Warmup

Warmup tăng LR từ một giá trị nhỏ lên peak LR:

$$
\eta_t=
\eta_{\mathrm{start}}+
(\eta_{\max}-\eta_{\mathrm{start}})
\frac{t}{T_{\mathrm{warmup}}}
$$

trong warmup interval. Warmup có thể giúp training ổn định khi model mới khởi tạo, batch lớn hoặc optimizer adaptive; nhưng warmup length quá dài làm giảm thời gian dùng LR cao.

### 7.8. Warmup + cosine

Một recipe phổ biến:

1. Linear warmup từ 0 hoặc LR nhỏ lên $\eta_{\max}$.
2. Cosine decay từ $\eta_{\max}$ về $\eta_{\min}$.

Schedule này cần total training steps đã biết. Nếu early stopping hoặc số batches thay đổi, phải xử lý scheduler progress nhất quán.

### 7.9. OneCycle

OneCycle tăng LR đến một maximum trong phần đầu, sau đó giảm mạnh về mức thấp trong phần còn lại; momentum có thể thay đổi ngược chiều tùy implementation. Nó có thể giúp training nhanh với hyperparameters phù hợp, nhưng cần định nghĩa total_steps và gọi scheduler theo từng optimizer update.

### 7.10. Reduce on plateau

ReduceLROnPlateau giảm LR khi validation metric không cải thiện trong một số epochs/patience. Scheduler này phụ thuộc metric validation và mode min/max; phải gọi sau khi tính metric ở mỗi epoch, không gọi mỗi minibatch.

### 7.11. Warm restarts

Cosine annealing with warm restarts đưa LR lên lại sau các cycles. Restarts có thể giúp exploration nhưng làm training trajectory khác schedule decay đơn điệu. Cần báo cycle lengths và multiplier.

## 8. So sánh learning rate schedules

| Schedule | Điều kiện tiến độ | Ưu điểm | Rủi ro/điểm cần kiểm soát |
| --- | --- | --- | --- |
| Constant | Không đổi | Baseline đơn giản | Cuối training có thể dao động |
| Step/Multi-step | Milestones | Dễ kiểm soát | Nhạy với milestone |
| Exponential | Step/epoch | Mượt | Chọn decay rate |
| Cosine | Total steps/epochs | Decay mượt | Cần biết horizon |
| Linear | Total steps | Đơn giản | LR giảm đều có thể chưa tối ưu |
| Warmup + decay | Warmup và total horizon | Ổn định giai đoạn đầu | Tune warmup length |
| OneCycle | Total optimizer updates | Có thể hội tụ nhanh | Phụ thuộc total_steps và peak LR |
| ReduceLROnPlateau | Validation metric | Phản ứng theo validation | Metric noise và patience |
| Cosine restarts | Cycle schedule | Nhiều pha exploration | So sánh khó hơn, thêm hyperparameters |

## 9. Batch size và effective batch size

### 9.1. Local batch và global batch

Trong distributed data parallel training, mỗi rank xử lý một local batch. Nếu có $D$ ranks, local batch $B$ và accumulation steps $A$:

$$
B_{\mathrm{global}}=BDA.
$$

Ví dụ 8 GPUs, mỗi GPU batch 16, accumulation 2:

$$
B_{\mathrm{global}}=16\times8\times2=256.
$$

Đây là số examples đóng góp vào một optimizer update nếu mọi microbatch đầy đủ và được weighted như nhau.

### 9.2. Gradient accumulation

Gradient accumulation chia một effective batch thành nhiều microbatches. Nếu mỗi microbatch loss là mean và các microbatches có cùng kích thước, scale loss bằng $1/A$ trước backward để thu gradient trung bình:

$$
g_{\mathrm{effective}}=
\frac1A\sum_{a=1}^{A}g_a.
$$

Nếu microbatch sizes khác nhau, cần weighted average theo số examples/tokens thay vì chia đều cho $A$. Với BatchNorm, mỗi microbatch vẫn dùng batch statistics riêng nên accumulation không hoàn toàn tương đương một physical batch lớn.

### 9.3. Batch size và optimizer updates

Với $N$ examples, một epoch có khoảng $N/B_{\mathrm{global}}$ optimizer updates khi dữ liệu được phân phối đều và không accumulation remainder. Khi tăng batch size gấp đôi, số updates/epoch xấp xỉ giảm một nửa.

Do đó, nếu so sánh cùng epochs:

- Số examples đã thấy có thể như nhau.
- Số optimizer updates khác nhau.
- Số lần scheduler step có thể khác nhau nếu schedule tính theo update.
- Số lần optimizer state được cập nhật khác nhau.

### 9.4. Gradient noise và generalization

Batch nhỏ tạo gradient estimates nhiễu hơn. Noise có thể giúp tránh một số vùng sharp minima hoặc tác động regularization, nhưng không có quy luật đơn giản rằng batch nhỏ luôn generalize tốt hơn. Kết quả phụ thuộc architecture, optimizer, learning rate, normalization, data size và training budget.

### 9.5. Batch size và hardware efficiency

Batch lớn thường tăng parallel work và tận dụng accelerator tốt hơn đến một điểm. Tuy nhiên:

- Memory usage tăng.
- Kernel efficiency có thể bão hòa.
- Batch formation/queueing có thể tăng latency.
- Số updates trên mỗi epoch giảm.
- Communication volume/overlap trong distributed training có thể thay đổi.

Đo throughput thực tế thay vì giả định batch lớn luôn nhanh hơn.

### 9.6. Batch size trong sequence tasks

Với NLP/speech, batch có thể được định nghĩa theo sequences, tokens hoặc frames. Batch size 32 sequences có thể có token counts rất khác nhau nếu sequence lengths thay đổi. Token-based batching/bucketing thường làm workload ổn định hơn.

Ghi rõ:

- Sequences per batch.
- Tokens/frames per batch.
- Maximum/mean sequence length.
- Padding policy.
- Gradient normalization denominator.

### 9.7. Batch size và normalization layers

BatchNorm sử dụng batch statistics trong training. Batch nhỏ hoặc microbatch accumulation có thể làm statistics nhiễu; SyncBatchNorm có thể tổng hợp statistics qua devices nhưng có communication cost. LayerNorm/GroupNorm không phụ thuộc batch statistics theo cùng cách. Khi so sánh batch sizes, normalization behavior là một phần của protocol.

## 10. Learning rate và batch size: tương tác quan trọng

### 10.1. Linear scaling rule

Một heuristic thường được dùng khi tăng batch size từ $B$ lên $kB$ là tăng learning rate từ $\eta$ lên $k\eta$:

$$
\eta_{\mathrm{new}}\approx k\eta_{\mathrm{old}}.
$$

Heuristic này có thể hữu ích trong một số large-batch training regimes, thường đi cùng warmup. Nó không phải định luật; cần tune và kiểm tra stability.

### 10.2. Square-root scaling

Một heuristic khác tăng LR theo căn bậc hai:

$$
\eta_{\mathrm{new}}\approx
\sqrt{k}\eta_{\mathrm{old}}.
$$

Nó phản ánh giả định khác về gradient noise/update scale. Không có một scaling rule phù hợp cho mọi optimizer và task.

### 10.3. Tại sao LR không thể scale tùy ý?

Khi batch tăng, gradient estimate ít nhiễu hơn nhưng optimizer nhận ít updates hơn cho cùng số examples. Learning rate lớn hơn có thể bù một phần số updates giảm, nhưng quá lớn làm vượt vùng ổn định. Adaptive optimizers, momentum, normalization và schedule cũng ảnh hưởng.

### 10.4. Warmup với large batch

Large batch training thường dùng warmup để tăng LR từ từ thay vì nhảy ngay đến peak LR. Warmup có thể giảm instability ở những updates đầu, đặc biệt khi optimizer state chưa ổn định hoặc model/normalization nhạy với update magnitude.

### 10.5. Effective batch không luôn tương đương physical batch

Gradient accumulation có thể tạo effective gradient batch lớn, nhưng:

- BatchNorm statistics vẫn theo microbatch.
- Dropout/random augmentation được lấy mẫu từng microbatch.
- Optimizer state chỉ update sau accumulation window.
- Gradient clipping có thể được áp dụng trước/sau accumulation và cho kết quả khác.
- Mixed precision gradient scaling cần xử lý đúng.

Vì vậy, ghi cả physical microbatch và effective batch.

## 11. Thiết kế thí nghiệm so sánh công bằng

### 11.1. Xác định câu hỏi nghiên cứu

Ví dụ:

- AdamW có đạt cùng validation quality nhanh hơn SGD không?
- Cosine schedule có cải thiện quality so với step decay trong cùng training budget không?
- Batch 256 có tăng throughput mà vẫn giữ quality so với batch 64 không?
- Tương tác optimizer × schedule có làm thay đổi kết luận không?

Mỗi câu hỏi nên có primary metric và budget definition.

### 11.2. Giữ các yếu tố khác cố định

Khi so sánh optimizer, giữ model architecture, dataset/split, preprocessing, augmentation, initialization policy, training budget và evaluation protocol nhất quán. Khi một yếu tố phải đổi theo optimizer (ví dụ LR tuning), ghi rõ đó là hyperparameter search của optimizer.

### 11.3. So sánh fixed epochs

Fixed epochs giữ số passes qua dataset gần bằng nhau. Nó phù hợp khi muốn so sánh quality sau cùng lượng dữ liệu đã xem. Tuy nhiên, batch size khác nhau dẫn đến số optimizer updates khác nhau và wall-clock khác nhau.

### 11.4. So sánh fixed updates

Fixed optimizer updates giữ số lần parameter update bằng nhau. Nhưng batch size khác nhau khiến tổng samples/tokens đã xử lý khác nhau. Đây là góc nhìn về optimization steps, không phải compute/data budget tương đương.

### 11.5. So sánh fixed samples/tokens

Fixed samples/tokens giữ lượng dữ liệu đã xử lý bằng nhau. Batch size lớn có ít updates hơn. Cách này hữu ích khi data exposure là budget chính.

### 11.6. So sánh fixed wall-clock hoặc accelerator-hours

Fixed wall-clock/accelerator-hours phản ánh giới hạn thực tế. Phương pháp có step nhanh nhưng cần nhiều steps có thể thua phương pháp chậm mỗi step nhưng hội tụ ít steps. Cần báo hardware, utilization và đo thời gian đúng ranh giới.

### 11.7. Không thể giữ mọi budget bằng nhau cùng lúc

Với batch size thay đổi, không thể đồng thời giữ cố định epochs, updates, samples và wall-clock trong cùng một comparison thông thường. Chọn budget theo câu hỏi nghiên cứu, báo các trục còn lại và nếu có thể bổ sung nhiều views.

### 11.8. Baselines và tuning budget

Mỗi optimizer/schedule cần tuning LR phù hợp. So sánh một optimizer được tune kỹ với optimizer khác dùng default hyperparameters là không công bằng. Đồng thời, không cho một phương pháp hàng trăm trials trong khi phương pháp khác chỉ một trial. Báo search space, số trials và compute dành cho tuning.

### 11.9. Train/validation/test separation

Dùng training set để fit, validation để tune hyperparameters/early stopping và test để đánh giá cuối cùng. Nếu liên tục chọn cấu hình dựa trên test score, test set đã bị dùng cho model selection. Với nhiều datasets, nêu rõ dataset nào dùng để tune và dataset nào chỉ dùng để kiểm tra transfer.

### 11.10. Multi-seed experiments

Chạy nhiều random seeds cho mỗi cấu hình. Dùng cùng danh sách seeds giữa các phương pháp khi có thể để tạo paired comparison, nhưng không bắt buộc các initializations giống hệt nếu architecture hoặc optimizer cần state khác. Báo tất cả seed-level results và cách aggregate.

## 12. Factorial design và interaction effects

Khi so sánh đồng thời optimizer, schedule và batch size, factorial design giúp đo main effects và interactions.

### 12.1. Main effects

Main effect của optimizer là mức thay đổi metric trung bình khi chuyển optimizer, lấy trung bình qua schedules và batch sizes đã thử. Tương tự cho schedule và batch size.

### 12.2. Interaction effect

Interaction xảy ra khi tác động của một yếu tố phụ thuộc mức của yếu tố khác. Ví dụ cosine schedule có thể tốt hơn step decay với AdamW nhưng không với SGD. Khi đó, chỉ báo một average schedule effect có thể che giấu kết quả khác nhau giữa optimizers.

### 12.3. Ví dụ ma trận factorial

| Optimizer | Schedule | Batch size |
| --- | --- | ---: |
| SGD + momentum | Step decay | 64 |
| SGD + momentum | Cosine | 64 |
| SGD + momentum | Step decay | 256 |
| SGD + momentum | Cosine | 256 |
| AdamW | Step decay | 64 |
| AdamW | Cosine | 64 |
| AdamW | Step decay | 256 |
| AdamW | Cosine | 256 |

Thiết kế $2\times2\times2$ có 8 combinations. Nếu thêm nhiều LR values, weight decay và warmup lengths, số runs tăng nhanh; cần ưu tiên factors theo câu hỏi và budget.

### 12.4. Full factorial và fractional factorial

Full factorial thử mọi combinations trong factor levels đã chọn. Fractional factorial chỉ thử một phần combinations để giảm chi phí, nhưng có thể confound một số effects/interactions. Khi dùng fractional design, phải mô tả aliasing assumptions và giới hạn suy luận.

### 12.5. Ablation có kiểm soát

Để hiểu tác động của một component, so sánh baseline với một thay đổi tại một thời điểm có thể hữu ích. Tuy nhiên, one-factor-at-a-time không phát hiện được interactions. Dùng factorial hoặc targeted interaction tests khi có lý do cho rằng factors phụ thuộc nhau.

### 12.6. Randomization và blocking

Randomize thứ tự chạy configs để giảm bias do GPU temperature, background jobs hoặc time-of-day. Có thể block theo seed, machine hoặc dataset shard để kiểm soát nuisance variation. Ghi block/run order để có thể phân tích sau.

### 12.7. Replication

Mỗi combination cần đủ repeated runs để ước lượng variability. Số seeds tùy compute và effect size; 3–5 seeds có thể là điểm bắt đầu cho một số experiments nhưng không phải quy tắc đủ cho mọi nghiên cứu. Nếu variance lớn hoặc effect nhỏ, cần nhiều hơn.

## 13. Metrics để đánh giá optimizer/schedule/batch size

Không nên chỉ so validation accuracy ở epoch cuối.

### 13.1. Quality metrics

Chọn metric theo task:

- Classification: accuracy, macro-F1, per-class recall, AUROC.
- Detection/segmentation: mAP, IoU, Dice.
- NLP: perplexity, exact match hoặc task-specific scores.
- Speech: WER/CER.
- Forecasting: MAE/RMSE, quantile loss và interval coverage.
- Graph tasks: node/graph classification hoặc link prediction metrics.

### 13.2. Convergence metrics

Ghi:

- Training/validation loss theo updates.
- Validation quality theo epochs và samples/tokens processed.
- Updates/time để đạt quality target.
- Best validation metric và step/epoch của checkpoint.
- Stability, divergence, gradient norm hoặc loss spikes.

### 13.3. Time-to-quality

Định nghĩa quality threshold $q^*$ rồi đo:

$$
T_{\mathrm{quality}}=
\min\{t:\operatorname{metric}_{\mathrm{val}}(t)\ge q^*\}
$$

với metric mà giá trị cao là tốt; với loss cần đảo điều kiện tương ứng. Time-to-quality kết hợp tốc độ optimization và hardware throughput, hữu ích khi compute budget là ràng buộc.

### 13.4. Training throughput

Báo samples/s hoặc tokens/s, optimizer steps/s và wall-clock per epoch. Với distributed jobs, ghi throughput aggregate của toàn job, không chỉ throughput một GPU.

### 13.5. Resource metrics

Đo peak GPU memory, optimizer-state memory, CPU RAM, accelerator utilization và energy/accelerator-hours nếu có. Adam-family optimizer thường dùng thêm moment buffers; batch lớn tăng activation memory.

### 13.6. Stability metrics

Ghi số runs diverged/OOM, loss NaN/Inf, gradient norm spikes và variance qua seeds. Nếu một config có quality cao nhưng chỉ ổn định ở một seed, điều đó là rủi ro quan trọng.

### 13.7. Pareto frontier

Một cấu hình Pareto-dominated nếu có cấu hình khác vừa tốt hơn hoặc bằng về mọi metric quan trọng và tốt hơn ít nhất một metric. Vẽ quality vs wall-clock, quality vs memory hoặc throughput vs validation quality để xác định các lựa chọn không bị dominated.

## 14. Thống kê và cách báo cáo chênh lệch

### 14.1. Mean và standard deviation qua seeds

Với $S$ runs có metric $m_s$:

$$
\bar m=\frac1S\sum_{s=1}^{S}m_s,
\qquad
s=\sqrt{\frac{1}{S-1}
\sum_{s=1}^{S}(m_s-\bar m)^2}.
$$

Báo mean ± standard deviation cùng số seeds và tốt nhất là từng seed values. Standard deviation mô tả dispersion giữa runs, không phải confidence interval của mean.

### 14.2. Paired comparison

Nếu mỗi config được chạy trên cùng seed set hoặc cùng folds/splits, tính paired differences:

$$
d_s=m_s^{(A)}-m_s^{(B)}.
$$

Báo mean difference và interval của differences. Pairing có thể giảm noise do seed-level variation nếu runs thực sự tương ứng.

### 14.3. Confidence interval

Có thể dùng t-interval cho mean differences khi assumptions hợp lý và sample size đủ; bootstrap qua paired runs là lựa chọn khác. Với rất ít seeds, mọi interval đều không chắc chắn; không nên tạo cảm giác precision quá mức.

### 14.4. Practical significance

Một chênh lệch statistically detectable có thể quá nhỏ để biện minh chi phí triển khai. Xác định trước effect size tối thiểu có ý nghĩa thực tế và xem xét latency, memory, energy cùng task metric.

### 14.5. Không chọn best seed

Chọn seed có metric cao nhất cho mỗi optimizer rồi so sánh tạo bias. Báo distribution qua seeds và checkpoint selection rule áp dụng nhất quán.

### 14.6. Hyperparameter search và winner's curse

Nếu thử nhiều learning rates rồi chọn kết quả tốt nhất trên cùng validation set, score tốt nhất có thể lạc quan do multiple comparisons. Dùng validation budget rõ ràng, nested validation hoặc independent final test để xác nhận lựa chọn.

## 15. PyTorch: cấu hình optimizer và scheduler

Ví dụ dưới đây minh họa cách tách optimizer configuration khỏi training loop để dễ chạy sweeps.

### 15.1. Tạo optimizer

~~~python
import torch


def build_optimizer(model, name, lr, weight_decay):
    name = name.lower()

    if name == "sgd":
        return torch.optim.SGD(
            model.parameters(),
            lr=lr,
            momentum=0.9,
            weight_decay=weight_decay,
            nesterov=True,
        )

    if name == "adamw":
        return torch.optim.AdamW(
            model.parameters(),
            lr=lr,
            betas=(0.9, 0.999),
            eps=1e-8,
            weight_decay=weight_decay,
        )

    raise ValueError(f"unsupported optimizer: {name}")
~~~

Đây là baseline configuration, không phải hyperparameters tối ưu chung. Khi so sánh SGD và AdamW, tune LR riêng trên validation trong cùng search budget; momentum/betas và weight decay cũng cần được ghi rõ.

### 15.2. Warmup + cosine theo optimizer steps

~~~python
import math
from torch.optim.lr_scheduler import LambdaLR


def build_warmup_cosine_scheduler(
    optimizer,
    total_steps,
    warmup_steps,
    min_lr_ratio=0.01,
):
    if total_steps <= 0:
        raise ValueError("total_steps must be positive")
    if not 0 <= warmup_steps < total_steps:
        raise ValueError("warmup_steps must be in [0, total_steps)")

    def lr_lambda(step):
        if warmup_steps > 0 and step < warmup_steps:
            return float(step + 1) / float(warmup_steps)

        decay_steps = max(1, total_steps - warmup_steps - 1)
        progress = min(
            1.0,
            max(0.0, (step - warmup_steps) / decay_steps),
        )
        cosine = 0.5 * (1.0 + math.cos(math.pi * progress))
        return min_lr_ratio + (1.0 - min_lr_ratio) * cosine

    return LambdaLR(optimizer, lr_lambda)
~~~

Scheduler trên gọi theo optimizer updates, không phải từng microbatch. Tổng steps phải tính từ số epochs, số DataLoader batches và accumulation steps; nếu batch size hoặc dataset size thay đổi, phải tính lại horizon.

### 15.3. Step decay theo epochs

~~~python
from torch.optim.lr_scheduler import MultiStepLR


def build_step_scheduler(optimizer):
    return MultiStepLR(
        optimizer,
        milestones=[30, 60, 80],
        gamma=0.1,
    )
~~~

Với MultiStepLR này, gọi scheduler.step() một lần sau mỗi epoch. Milestones chỉ là ví dụ và cần được điều chỉnh theo total training epochs.

### 15.4. ReduceLROnPlateau

~~~python
from torch.optim.lr_scheduler import ReduceLROnPlateau


def build_plateau_scheduler(optimizer):
    return ReduceLROnPlateau(
        optimizer,
        mode="max",
        factor=0.5,
        patience=3,
        threshold=1e-3,
    )
~~~

Nếu metric là validation accuracy/F1, dùng mode="max"; nếu là validation loss, dùng mode="min". Gọi scheduler.step(validation_metric) sau validation mỗi epoch. Cần giữ validation frequency và metric smoothing nhất quán giữa experiments.

### 15.5. OneCycleLR

~~~python
from torch.optim.lr_scheduler import OneCycleLR


def build_onecycle_scheduler(
    optimizer,
    max_lr,
    total_optimizer_steps,
):
    return OneCycleLR(
        optimizer,
        max_lr=max_lr,
        total_steps=total_optimizer_steps,
        pct_start=0.1,
        anneal_strategy="cos",
    )
~~~

OneCycleLR phải được step sau mỗi optimizer update. Không step ở từng microbatch nếu gradient accumulation đang dùng; nếu không, schedule sẽ chạy nhanh hơn dự kiến.

## 16. Training loop với gradient accumulation

### 16.1. Training skeleton

~~~python
import torch


def train_one_epoch(
    model,
    loader,
    optimizer,
    scheduler,
    loss_fn,
    device,
    accumulation_steps=1,
    max_grad_norm=None,
):
    model.train()
    optimizer.zero_grad(set_to_none=True)
    total_loss = 0.0
    total_examples = 0
    num_batches = len(loader)

    for batch_index, (inputs, targets) in enumerate(loader):
        inputs = inputs.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)

        # Scale for the actual number of microbatches in this window.
        window_start = (
            batch_index // accumulation_steps
        ) * accumulation_steps
        window_size = min(
            accumulation_steps,
            num_batches - window_start,
        )

        logits = model(inputs)
        loss = loss_fn(logits, targets)
        (loss / window_size).backward()

        batch_size = targets.shape[0]
        total_loss += loss.detach().item() * batch_size
        total_examples += batch_size

        is_update_step = (
            (batch_index + 1) % accumulation_steps == 0
            or batch_index + 1 == num_batches
        )
        if is_update_step:
            if max_grad_norm is not None:
                torch.nn.utils.clip_grad_norm_(
                    model.parameters(), max_grad_norm
                )
            optimizer.step()
            if scheduler is not None:
                scheduler.step()
            optimizer.zero_grad(set_to_none=True)

    return total_loss / max(total_examples, 1)
~~~

Ví dụ giả định các microbatches trong một accumulation window có cùng batch size; DataLoader có thể dùng drop_last=True để bảo đảm điều này. Nếu final batch hoặc token counts khác nhau, cần scale gradient theo tổng số examples/valid tokens trong window thay vì trung bình đều các microbatch means.

Training skeleton trên giả định scheduler step-based, như warmup/cosine hoặc OneCycleLR. Với MultiStepLR/StepLR theo epoch, bỏ scheduler.step() khỏi nhánh optimizer update và gọi một lần ở cuối epoch. Với ReduceLROnPlateau, gọi scheduler.step(validation_metric) sau khi tính validation metric ở cuối epoch. Không dùng cùng một step frequency cho mọi scheduler.

### 16.2. Tính total optimizer steps

Với $K$ batches mỗi epoch, $A$ accumulation steps và $E$ epochs:

$$
S_{\mathrm{total}}=
E\left\lceil\frac KA\right\rceil.
$$

Nếu drop_last hoặc accumulation handling khác, dùng số optimizer updates thực tế. Với OneCycleLR và warmup/cosine, total_steps phải khớp chính xác số lần optimizer.step().

### 16.3. Gradient clipping

Gradient clipping có thể ổn định training khi gradient norms lớn:

$$
g\leftarrow
g\cdot\min\left(1,\frac{c}{\|g\|_2}\right).
$$

Clip sau khi accumulation hoàn tất và trước optimizer.step() nếu muốn giới hạn norm của effective batch gradient. Nếu clip từng microbatch trước accumulation, kết quả khác. Ghi rõ norm type, threshold và vị trí clipping.

### 16.4. Mixed precision

Khi dùng FP16, có thể cần GradScaler để tránh underflow; BF16 thường có dynamic range rộng hơn nhưng vẫn phụ thuộc hardware. Nếu accumulation dùng GradScaler, scale/unscale gradients đúng trước clipping và optimizer step. Giữ precision policy cố định khi so sánh optimizer/schedule, trừ khi precision cũng là factor nghiên cứu.

## 17. Tổ chức experiment sweep và lưu kết quả

### 17.1. Định nghĩa experiment config

Mỗi run nên lưu:

- optimizer name và parameters.
- base learning rate, schedule, warmup và minimum LR.
- batch size per device, world size và accumulation steps.
- epochs, optimizer updates và samples/tokens budget.
- model/dataset/config version.
- random seed.
- training/validation metrics và resource metrics.

### 17.2. Config table

Ví dụ một sweep ban đầu:

| Run | Optimizer | Schedule | Global batch | LR search |
| --- | --- | --- | ---: | --- |
| A | SGD + momentum | Step | 128 | Tune riêng |
| B | SGD + momentum | Cosine | 128 | Tune riêng |
| C | AdamW | Step | 128 | Tune riêng |
| D | AdamW | Cosine | 128 | Tune riêng |
| E | AdamW | Cosine | 512 | Tune riêng |

Đây là thiết kế minh họa. Run E thay batch size nên phải xem riêng LR/batch interaction; không kết luận tác động batch size nếu LR không được tune phù hợp.

### 17.3. Lưu config bất biến

Gắn mỗi run với config snapshot, code commit, dataset version và seed. Không chỉnh config trong khi run đang chạy mà không tạo run ID mới. Lưu best checkpoint theo validation rule và final checkpoint riêng nếu chúng khác nhau.

### 17.4. Logging

Log theo optimizer step:

- Current learning rate của từng parameter group.
- Training loss và gradient norm.
- Samples/tokens processed.
- Throughput và elapsed time.
- Validation metrics theo lịch.
- Peak memory và warnings.

Với scheduler theo epoch, vẫn nên log LR sau mỗi epoch để kiểm tra milestones đã xảy ra đúng lúc.

### 17.5. Tái lập

Set Python/NumPy/PyTorch seeds và ghi deterministic settings. Một số CUDA operations có thể không deterministic hoặc deterministic mode làm chậm training. Ghi versions/hardware và không tuyên bố bitwise reproducibility nếu chỉ kiểm soát seed.

## 18. Case study: so sánh optimizer, schedule và batch size

Một nhóm huấn luyện image classifier trên cùng một dataset. Mục tiêu là chọn training recipe đạt macro-F1 cao trong giới hạn tối đa 12 accelerator-hours cho mỗi configuration và peak VRAM 16 GiB.

### 18.1. Câu hỏi nghiên cứu

1. AdamW hay SGD with momentum đạt validation macro-F1 tốt hơn?
2. Cosine decay có cải thiện so với multi-step decay không?
3. Global batch 128 hay 512 cho trade-off tốt hơn?
4. Recipe nào đạt target quality nhanh nhất theo wall-clock?

### 18.2. Kiểm soát thí nghiệm

- Cố định model architecture, data splits, preprocessing và augmentation.
- Dùng cùng training examples và evaluation protocol.
- Chạy cùng danh sách seeds cho các configurations.
- Tune LR riêng cho từng optimizer/schedule trong cùng search budget.
- Cố định weight decay policy và ghi parameter groups.
- Batch sizes là global batches; ghi per-device batch và accumulation.
- Báo epochs, updates, samples processed và wall-clock cùng nhau.
- Dùng validation để chọn hyperparameters/checkpoint; test chỉ dùng ở bước cuối.

### 18.3. Thiết kế factorial ban đầu

Chọn 2 optimizers × 2 schedules × 2 batch sizes:

| Optimizer | Schedule | Global batch |
| --- | --- | ---: |
| SGD + momentum | Multi-step | 128 |
| SGD + momentum | Cosine | 128 |
| SGD + momentum | Multi-step | 512 |
| SGD + momentum | Cosine | 512 |
| AdamW | Multi-step | 128 |
| AdamW | Cosine | 128 |
| AdamW | Multi-step | 512 |
| AdamW | Cosine | 512 |

Với 5 seeds, có 40 replications cho một lần chạy qua 8 combinations, chưa tính các trials dành cho hyperparameter tuning. Nếu budget không đủ, có thể chạy screening với ít seeds hoặc fractional design, sau đó xác nhận finalists bằng nhiều seeds hơn. Không trình bày screening results như final confirmatory evidence.

### 18.4. Budget và scheduler

Nhóm chọn fixed samples processed làm budget chính để mỗi config thấy cùng lượng dữ liệu. Vì batch 512 có ít optimizer updates hơn batch 128, schedule step-based phải được parameterize sao cho decay horizon được định nghĩa rõ theo samples/tokens hoặc optimizer updates. Một lựa chọn là schedule theo progress fraction của total examples processed; nếu dùng epochs, báo thêm số updates khác nhau.

### 18.5. Kết quả giả định

Giả sử validation results qua 5 seeds:

| Recipe | Macro-F1 mean | Std | Time-to-target | Peak VRAM |
| --- | ---: | ---: | ---: | ---: |
| SGD / Multi-step / 128 | 84,2 | 0,5 | 5,8 h | 9,2 GiB |
| SGD / Cosine / 128 | 84,8 | 0,4 | 5,1 h | 9,2 GiB |
| SGD / Multi-step / 512 | 83,8 | 0,8 | 4,9 h | 13,8 GiB |
| SGD / Cosine / 512 | 84,1 | 0,7 | 4,7 h | 13,8 GiB |
| AdamW / Multi-step / 128 | 84,6 | 0,3 | 4,4 h | 10,1 GiB |
| AdamW / Cosine / 128 | 85,1 | 0,3 | 3,9 h | 10,1 GiB |
| AdamW / Multi-step / 512 | 84,3 | 0,6 | 3,8 h | 14,7 GiB |
| AdamW / Cosine / 512 | 84,7 | 0,6 | 3,5 h | 14,7 GiB |

Các số liệu chỉ là ví dụ giả định để minh họa cách đọc kết quả; không phải benchmark thực tế.

Trước khi chạy, nhóm định nghĩa quality target là validation macro-F1 $q^*=83,5$; time-to-target trong bảng là median qua các seeds đã đạt ngưỡng.

### 18.6. Diễn giải

- AdamW/cosine/batch 128 có macro-F1 cao nhất trong các rows minh họa và peak memory dưới budget.
- Batch 512 đạt target nhanh hơn trong ví dụ nhưng memory headroom nhỏ hơn và variance lớn hơn.
- SGD/cosine tốt hơn SGD/multi-step trong các rows minh họa ở cả hai batch sizes; cần phân tích interaction terms và uncertainty thay vì chỉ so sánh các means.
- Chênh lệch mean cần được xem cùng paired intervals và per-seed results; không kết luận chắc chắn từ mean/std alone.

### 18.7. Quyết định

Nếu quality target là ưu tiên và 3,9 giờ/time-to-target phù hợp, AdamW/cosine/batch 128 là candidate để xác nhận trên test. Nếu throughput/total training time quan trọng hơn và memory còn headroom đủ, batch 512 có thể được khảo sát tiếp. Chỉ chọn sau khi kiểm tra full factorial results, uncertainty, stability và test evaluation cuối cùng.

### 18.8. Báo cáo cuối

Báo đầy đủ optimizer parameters, LR search ranges, scheduler steps/milestones, global/per-device batch, accumulation, seeds, budget, mean/std/interval, time-to-quality, throughput và peak memory. Nêu rõ số liệu minh họa hay số liệu đo thực tế.

## 19. Các lỗi thường gặp khi so sánh

1. **Dùng cùng LR cho mọi optimizer:** các optimizer có update scales và sensitivity khác nhau.
2. **Tune một optimizer kỹ hơn optimizer còn lại:** comparison bị lệch search budget.
3. **Dùng default settings như thể tối ưu:** defaults chỉ là starting point.
4. **Nhầm Adam với AdamW:** L2 penalty và decoupled weight decay có semantics khác.
5. **Không ghi weight decay policy:** parameter groups/bias/norm exclusions ảnh hưởng kết quả.
6. **So schedule mà không cố định horizon:** cosine/OneCycle có thể kết thúc ở progress khác nhau.
7. **Step scheduler sai tần suất:** OneCycle per optimizer update, MultiStep per epoch và ReduceLROnPlateau sau validation.
8. **Quên scheduler step khi accumulation:** LR schedule chạy nhanh hơn số optimizer updates.
9. **So cùng epochs rồi kết luận cùng compute:** batch size làm số updates và wall-clock khác nhau.
10. **So cùng updates rồi kết luận cùng data exposure:** batch size làm số samples/tokens khác nhau.
11. **Không định nghĩa fairness budget:** kết quả không trả lời một câu hỏi rõ ràng.
12. **Dùng linear LR scaling như định luật:** heuristic cần được kiểm chứng.
13. **Không warm up large batch khi cần:** có thể gây unstable early updates.
14. **Coi gradient accumulation hoàn toàn tương đương physical batch:** BatchNorm/statistics và clipping có thể khác.
15. **Không scale loss đúng khi microbatch sizes khác:** effective gradient weighting sai.
16. **Gọi batch size mà không nói local/global:** distributed results không thể so sánh.
17. **Không tính accumulation vào effective batch:** batch size báo cáo sai.
18. **Chỉ chạy một seed:** không ước lượng training variability.
19. **Chọn best seed hoặc best run:** tạo optimistic reporting.
20. **Bỏ runs diverged/OOM:** che giấu instability.
21. **Không kiểm soát initialization/data order:** variance làm nhiễu comparison.
22. **Chọn best checkpoint theo test:** data leakage.
23. **Chỉ báo final accuracy:** bỏ qua convergence, time-to-quality và resource cost.
24. **Chỉ báo throughput:** bỏ qua validation quality và generalization.
25. **Không đo peak memory:** optimizer states và activations có thể gây OOM.
26. **Bỏ qua interactions:** schedule có thể hoạt động khác nhau giữa SGD và AdamW.
27. **Thử quá nhiều combinations trên cùng validation:** winner's curse và overfitting validation.
28. **Dùng mean ± std như confidence interval:** diễn giải uncertainty sai.
29. **Không log actual learning rate:** khó phát hiện scheduler misconfiguration.
30. **Không kiểm tra optimizer state/resume:** resumed run có thể không tương đương training liên tục.

## 20. Bài tập tự luyện và checklist

### Bài A — Effective batch size

Có 4 GPUs, mỗi GPU local batch 16 và gradient accumulation 3 steps. Tính effective global batch size.

### Bài B — Optimizer updates

Dataset có 50.000 examples, global batch 250, drop_last=False. Tính số optimizer updates trong một epoch. Nếu tăng batch lên 500 thì số updates thay đổi thế nào?

### Bài C — Adam moments

Giải thích vai trò của first moment, second moment và bias correction trong Adam. AdamW khác Adam với L2 penalty ở điểm nào?

### Bài D — Cosine schedule

Với $\eta_{\max}=0,01$, $\eta_{\min}=0,001$ và progress $t/T_{\max}=0,5$, tính learning rate theo cosine schedule.

### Bài E — Budget fairness

Hai configs dùng cùng 100 epochs nhưng batch sizes 64 và 256. Nêu ít nhất ba đại lượng không còn bằng nhau và đề xuất cách báo cáo công bằng.

### Bài F — Scheduler và accumulation

OneCycleLR được cấu hình total_steps=1.000. Training dùng accumulation 4 microbatches. Scheduler nên được gọi bao nhiêu lần cho 1.000 optimizer updates? Vì sao không gọi sau mỗi microbatch?

### Bài G — Interaction

Cosine schedule cải thiện SGD nhưng không cải thiện AdamW. Vì sao cần báo interaction optimizer × schedule thay vì kết luận cosine luôn tốt hơn?

### Bài H — Multi-seed result

Hai methods có mean validation score lần lượt 85,0 và 85,2. Paired 95% interval của difference là [-0,1; 0,5]. Viết kết luận thận trọng.

### Đáp án tự đối chiếu

**A.** $B_{\mathrm{global}}=4\times16\times3=192$ examples mỗi optimizer update.

**B.** Batch 250: $\lceil50.000/250\rceil=200$ updates. Batch 500: 100 updates. Cùng một epoch nhưng số optimizer updates giảm một nửa.

**C.** First moment ước lượng trung bình gradient, second moment ước lượng trung bình squared gradient; bias correction điều chỉnh lệch do state khởi tạo zero. AdamW áp dụng weight decay trực tiếp lên parameters, tách khỏi adaptive gradient update.

**D.** Ở progress 0,5, $\cos(\pi/2)=0$. LR $=0,001+0,5(0,01-0,001)=0,0055$.

**E.** Số optimizer updates/epoch, effective batch, memory peak, throughput và wall-clock có thể khác. Chọn budget theo câu hỏi (fixed epochs, updates, samples/tokens hoặc wall-clock), ghi các trục còn lại và không khẳng định mọi budget đều bằng nhau.

**F.** Gọi scheduler 1.000 lần, sau mỗi optimizer.step(). Nếu gọi mỗi microbatch, schedule tiến nhanh gấp 4 lần so với optimizer updates.

**G.** Tác động schedule phụ thuộc optimizer; cần báo kết quả theo từng combination và kiểm tra interaction. Average effect có thể che giấu schedule chỉ có lợi với một optimizer.

**H.** Difference ước lượng là +0,2 nhưng interval còn bao gồm giảm 0,1 đến tăng 0,5. Chưa có bằng chứng rõ rằng method thứ hai tốt hơn; cũng không thể kết luận hai methods tương đương.

### Checklist so sánh optimizer, schedule và batch size

- [ ] Xác định research question, primary metric và budget trước khi chạy.
- [ ] Chọn optimizer candidates và ghi đầy đủ hyperparameters.
- [ ] Phân biệt SGD/Adam với AdamW weight decay semantics.
- [ ] Ghi schedule type, warmup, horizon và step frequency.
- [ ] Tune LR riêng trong cùng search budget.
- [ ] Ghi local batch, global batch, world size và accumulation.
- [ ] Xác định batch size theo examples, tokens hoặc frames.
- [ ] Chọn fixed epochs/updates/samples/wall-clock phù hợp câu hỏi.
- [ ] Kiểm soát architecture, data, preprocessing và initialization.
- [ ] Thiết kế factorial/interaction tests khi cần.
- [ ] Chạy nhiều seeds và lưu mọi runs.
- [ ] Log LR thực tế, optimizer updates và samples/tokens processed.
- [ ] Đo quality, convergence, time-to-quality và throughput.
- [ ] Đo peak memory, compute utilization và stability.
- [ ] Dùng validation để tune và test để đánh giá cuối.
- [ ] Báo mean/std/interval, per-seed results và practical effect size.
- [ ] Kiểm tra scheduler stepping với gradient accumulation.
- [ ] Kiểm tra checkpoint/resume và optimizer states.
- [ ] Lưu config, code commit, dataset version và hardware/software.
- [ ] Báo limitations, failed runs và trade-offs.

**Kết luận:** Optimizer, learning rate schedule và batch size tạo thành một hệ thống tương tác. So sánh có trách nhiệm phải tune từng optimizer trong cùng search budget, định nghĩa schedule theo đúng optimizer updates, tính effective batch size và chọn fairness budget theo câu hỏi nghiên cứu. Báo cáo cần vượt khỏi metric cuối cùng để bao gồm convergence, time-to-quality, throughput, memory, stability và uncertainty qua seeds. Trong **AI_DEEP_LEARNING**, kết luận về recipe tốt nhất chỉ có ý nghĩa khi gắn với model, dataset, hardware, training budget và evaluation protocol cụ thể.
