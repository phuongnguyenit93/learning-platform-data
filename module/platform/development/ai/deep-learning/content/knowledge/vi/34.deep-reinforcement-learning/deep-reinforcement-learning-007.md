# Ước lượng advantage bằng baseline giá trị và GAE với đánh đổi sai lệch, phương sai của tín hiệu cập nhật chính sách

Trong học tăng cường sâu (deep reinforcement learning), policy gradient cập nhật chính sách dựa trên tín hiệu cho biết một hành động tốt hơn hay kém hơn mức kỳ vọng tại trạng thái hiện tại. Tín hiệu đó là **advantage**. Nếu dùng trực tiếp return của một trajectory, cập nhật thường có phương sai lớn vì return chứa cả phần thưởng ngẫu nhiên và biến động ở những bước tương lai. Nếu chỉ dùng một ước lượng bootstrap ngắn, phương sai có thể thấp hơn nhưng sai lệch phụ thuộc vào độ chính xác của value function.

Một cách phổ biến để giảm phương sai là trừ **baseline giá trị** \(V(s_t)\) khỏi return hoặc action value. Baseline phụ thuộc trạng thái nhưng không phụ thuộc hành động được chọn, nên có thể giảm biến động của policy-gradient estimator mà không làm thay đổi kỳ vọng gradient trong điều kiện phù hợp. Để kiểm soát mức bootstrap, **Generalized Advantage Estimation (GAE)** kết hợp nhiều TD residual với hệ số suy giảm \((\gamma\lambda)^l\). Tham số \(\lambda\) điều chỉnh đánh đổi bias–variance: giá trị nhỏ ưu tiên tín hiệu bootstrap ngắn hạn; giá trị lớn đưa thêm thông tin từ phần thưởng xa hơn.

Bài học này giải thích cách ước lượng advantage từ baseline giá trị, TD residual và GAE; phân tích vai trò riêng của \(\gamma\) và \(\lambda\); đồng thời trình bày cách xử lý terminal states, time-limit truncation và rollout boundaries trong PPO/A2C. Các ví dụ số và mã PyTorch giúp kiểm tra phép tính, tạo critic targets và tránh lỗi mask thường gặp.

Bài học thuộc chương **Học tăng cường sâu** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Trong bài này, mạng nơ-ron được dùng để biểu diễn policy và value function, còn advantage là tín hiệu trung tâm để cập nhật policy.

Sau bài học, người học có thể:

1. Phân biệt return, value, action value và advantage.
2. Giải thích vì sao baseline trạng thái làm giảm phương sai mà không làm lệch kỳ vọng policy gradient.
3. Tính TD residual và n-step advantage.
4. Dẫn xuất và triển khai GAE(\(\gamma,\lambda\)).
5. Phân tích tác động của \(\lambda\) lên bias–variance.
6. Phân biệt terminal state, time-limit truncation và rollout boundary.
7. Tạo advantage và value targets đúng cho PPO/A2C.
8. Chẩn đoán critic errors và đánh giá lựa chọn \(\lambda\) bằng thí nghiệm.

## 1. Bối cảnh: cập nhật chính sách bằng policy gradient

Một policy \(\pi_\theta(a\mid s)\) xác định phân phối hành động khi agent ở trạng thái \(s\). Mục tiêu là tối đa hóa expected discounted return:

\[
J(\theta)=
\mathbb E_{\tau\sim\pi_\theta}
\left[\sum_{t=0}^{T-1}\gamma^t r_t\right],
\]

trong đó \(\tau=(s_0,a_0,r_0,\ldots)\) là trajectory, \(r_t\) là reward và \(0\le\gamma\le1\) là discount factor.

Policy gradient theorem cho một dạng estimator:

\[
\nabla_\theta J(\theta)=
\mathbb E\left[
\nabla_\theta\log\pi_\theta(a_t\mid s_t)
\,Q^\pi(s_t,a_t)
\right],
\]

Trong công thức trên, tích giữa score function và action value là phép nhân vô hướng giữa vector gradient và scalar \(Q^\pi\). Trong thực hành, ta thay \(Q^\pi\) bằng một estimate và thường dùng advantage để giảm phương sai.

Kỳ vọng trong dạng policy-gradient theorem này được hiểu theo discounted state-visitation distribution. Nếu viết estimator trực tiếp dưới dạng tổng trên trajectory bắt đầu từ \(s_0\), hệ số \(\gamma^t\) xuất hiện tường minh ở bước \(t\).

## 2. Return, value, action value và advantage

Bốn đại lượng cần phân biệt:

**Discounted return** từ thời điểm \(t\):

\[
G_t=\sum_{l=0}^{T-t-1}\gamma^l r_{t+l}.
\]

**State value**:

\[
V^\pi(s)=
\mathbb E_\pi[G_t\mid s_t=s].
\]

**Action value**:

\[
Q^\pi(s,a)=
\mathbb E_\pi[G_t\mid s_t=s,a_t=a].
\]

**Advantage**:

\[
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s).
\]

Advantage biểu thị hành động \(a\) tốt hơn hay kém hơn mức trung bình mà policy hiện tại kỳ vọng ở trạng thái \(s\). Nếu \(A^\pi(s,a)>0\), hành động có return kỳ vọng cao hơn baseline tại trạng thái đó; nếu âm, thấp hơn baseline.

### 2.1. Vì sao không chỉ dùng reward tức thời?

Một hành động có thể tạo reward tức thời thấp nhưng dẫn đến trạng thái tốt trong tương lai. Advantage cần phản ánh ảnh hưởng dài hạn theo discount factor, nên không thể thay bằng \(r_t\) trong các tác vụ có delayed rewards mà không thay đổi mục tiêu học.

### 2.2. Advantage phụ thuộc policy

\(A^\pi\) là advantage dưới policy \(\pi\). Khi policy thay đổi, state visitation distribution, action distribution và value functions cũng thay đổi. Trong actor-critic, critic thường ước lượng value của policy hiện hành hoặc policy gần hiện hành.

## 3. REINFORCE và phương sai của return

REINFORCE dùng sampled return làm estimate cho action value:

\[
\hat g=
\sum_t
\gamma^t\nabla_\theta\log\pi_\theta(a_t\mid s_t)G_t.
\]

Return chứa ngẫu nhiên từ:

- Stochastic policy và sampled actions.
- Environment transitions.
- Reward noise.
- Những sự kiện tương lai xa.

Do đó, hai lần chạy từ trạng thái gần giống nhau có thể cho \(G_t\) rất khác. Gradient estimate có thể dao động mạnh, làm việc tối ưu kém ổn định và cần nhiều samples.

## 4. Baseline giá trị để giảm phương sai

Ta có thể trừ một baseline \(b(s_t)\):

\[
\hat g_b=
\sum_t
\gamma^t\nabla_\theta\log\pi_\theta(a_t\mid s_t)
\left(G_t-b(s_t)\right).
\]

Nếu baseline chỉ phụ thuộc trạng thái, không phụ thuộc action được sample, kỳ vọng của policy-gradient estimator không đổi:

\[
\mathbb E_{a\sim\pi_\theta(\cdot\mid s)}
\left[
\nabla_\theta\log\pi_\theta(a\mid s)b(s)
\right]=0.
\]

Lý do:

\[
\begin{aligned}
&b(s)\sum_a
\pi_\theta(a\mid s)
\nabla_\theta\log\pi_\theta(a\mid s)\\
&=b(s)\sum_a\nabla_\theta\pi_\theta(a\mid s)\\
&=b(s)\nabla_\theta\sum_a\pi_\theta(a\mid s)\\
&=b(s)\nabla_\theta 1=0.
\end{aligned}
\]

Vì vậy, baseline có thể thay đổi phương sai của gradient nhưng không làm thay đổi kỳ vọng gradient trong giả định trên.

### 4.1. Baseline tối ưu theo phương sai

Baseline giảm phương sai tốt nhất có thể phụ thuộc trạng thái và độ lớn score function. Một biểu thức scalar lý thuyết:

\[
b^*(s)=
\frac{
\mathbb E_a[
\|\nabla_\theta\log\pi_\theta(a\mid s)\|_2^2 Q^\pi(s,a)]
}{
\mathbb E_a[
\|\nabla_\theta\log\pi_\theta(a\mid s)\|_2^2]
}.
\]

Trong thực tế, biểu thức này không được tính trực tiếp; value function \(V_\phi(s)\) là baseline dễ học và thường hữu ích.

## 5. Critic và state-value baseline

Actor-critic dùng hai thành phần:

- **Actor:** policy \(\pi_\theta(a\mid s)\), được cập nhật bằng policy gradient.
- **Critic:** value function \(V_\phi(s)\), ước lượng expected return từ state.

Baseline phổ biến:

\[
b(s_t)=V_\phi(s_t).
\]

Nếu dùng Monte Carlo return:

\[
\hat A_t^{\mathrm{MC}}=G_t-V_\phi(s_t).
\]

Critic được huấn luyện để dự đoán return:

\[
\mathcal L_V(\phi)=
\frac12\mathbb E_t[
(V_\phi(s_t)-G_t)^2].
\]

Critic không cần dự đoán chính xác từng trajectory return; nó học expected return có điều kiện theo state. Khi critic tốt, baseline loại bỏ phần biến động return có thể dự đoán từ state.

### 5.1. Critic không trực tiếp chọn action

Trong actor-critic chuẩn, \(V_\phi(s)\) chỉ đánh giá state. Actor vẫn quyết định action theo policy. Critic cung cấp baseline hoặc bootstrap estimate, còn gradient policy đi qua log-probability của action.

### 5.2. Dùng chung backbone

Actor và critic có thể dùng chung encoder với hai output heads. Khi đó value loss và policy loss cùng ảnh hưởng shared representation. Cần theo dõi scale của hai loss và tách optimizer/gradient flow nếu kiến trúc yêu cầu.

## 6. TD residual (temporal-difference error)

TD(0) dùng một bước reward và bootstrap value:

\[
\delta_t=
r_t+\gamma V_\phi(s_{t+1})-V_\phi(s_t).
\]

Nếu transition kết thúc episode thực sự, bootstrap term phải bằng 0:

\[
\delta_t=r_t-V_\phi(s_t).
\]

TD residual đo chênh lệch giữa target một bước \(r_t+\gamma V(s_{t+1})\) và dự đoán hiện tại \(V(s_t)\). Nó vừa là learning signal cho critic vừa là thành phần cơ bản để xây dựng GAE.

### 6.1. TD target

Target một bước:

\[
y_t^{\mathrm{TD}}=
r_t+\gamma V_\phi(s_{t+1}).
\]

Critic loss:

\[
\mathcal L_V=
\frac12(V_\phi(s_t)-y_t^{\mathrm{TD}})^2.
\]

Khi tạo target, thường detach bootstrap value để critic không tối ưu target bằng cách truyền gradient xuyên qua chính target:

~~~python
with torch.no_grad():
    td_target = reward + gamma * next_value * bootstrap_mask
td_error = td_target - value
~~~

## 7. n-step return và n-step advantage

n-step return dùng \(n\) rewards rồi bootstrap từ state cuối:

\[
G_t^{(n)}=
\sum_{l=0}^{n-1}\gamma^l r_{t+l}
+\gamma^n V(s_{t+n}).
\]

n-step advantage:

\[
\hat A_t^{(n)}=
G_t^{(n)}-V(s_t).
\]

Khi \(n=1\), đây là TD(0) residual. Khi \(n\) tăng, estimate dựa nhiều hơn vào rewards thực tế và ít phụ thuộc bootstrap ở gần; phương sai thường tăng trong khi bias do critic có thể giảm.

Biểu thức trên giả định có đủ \(n\) transitions. Nếu trajectory kết thúc trước \(n\) bước, chỉ cộng rewards đến boundary: true terminal thì không bootstrap; time-limit truncation thì có thể bootstrap từ final observation; rollout boundary thì bootstrap từ observation cuối buffer.

## 8. Từ TD residual đến GAE

GAE cộng các TD residual tương lai với hệ số suy giảm:

\[
\hat A_t^{\mathrm{GAE}(\gamma,\lambda)}
=
\sum_{l=0}^{\infty}
(\gamma\lambda)^l\delta_{t+l}.
\]

Trong trajectory hữu hạn, tổng chỉ chạy đến episode/rollout boundary theo đúng masks. Với \(0\le\lambda\le1\):

- \(\lambda=0\): chỉ dùng \(\delta_t\), tương đương TD(0) advantage.
- \(\lambda\) gần 1: tích lũy nhiều TD residual hơn.
- \(\lambda=1\): tổng TD residual telescopes thành Monte Carlo return trừ value hiện tại khi trajectory kết thúc terminal đúng cách.

GAE tạo một họ advantage estimators giữa TD ngắn hạn và Monte Carlo dài hạn.

## 9. Công thức GAE dạng truy hồi

Từ tổng vô hạn, có thể tính ngược thời gian:

\[
\hat A_t=
\delta_t+\gamma\lambda\hat A_{t+1}.
\]

Đây là dạng triển khai hiệu quả: duyệt rollout từ bước cuối về đầu, không cần tạo từng n-step return riêng.

Với masks:

\[
\delta_t=
r_t+\gamma m_t^{\mathrm{boot}}V(s_{t+1}^{\mathrm{final}})
-V(s_t),
\]

\[
\hat A_t=
\delta_t+
\gamma\lambda m_t^{\mathrm{trace}}\hat A_{t+1}.
\]

Hai masks có vai trò khác nhau:

- \(m_t^{\mathrm{boot}}\): có được bootstrap value từ next state không?
- \(m_t^{\mathrm{trace}}\): có được nối GAE recursion sang transition kế tiếp trong cùng episode không?

Với terminal state thật, cả hai bằng 0. Với time-limit truncation, bootstrap mask thường bằng 1 nếu có final observation, nhưng trace mask bằng 0 để không nối sang episode mới đã reset. Với transition thông thường, cả hai bằng 1.

## 10. GAE như trung bình có trọng số của n-step estimators

GAE cũng có thể được diễn giải như một tổ hợp có trọng số của nhiều n-step advantages:

\[
\hat A_t^{\mathrm{GAE}(\gamma,\lambda)}
=(1-\lambda)
\sum_{n=1}^{\infty}
\lambda^{n-1}\hat A_t^{(n)},
\]

trong trường hợp infinite-horizon hoặc boundary handling phù hợp. Với finite trajectories, các terms cuối cần điều chỉnh theo terminal/bootstrap convention.

Các hệ số \((1-\lambda)\lambda^{n-1}\) tạo phân phối hình học trên n-step horizons. \(\lambda\) nhỏ đặt trọng số nhiều hơn vào horizons ngắn; \(\lambda\) lớn mở rộng trọng số sang horizons dài.

Diễn giải này giúp hiểu vì sao GAE điều chỉnh được bias–variance liên tục thay vì chọn một giá trị \(n\) cố định.

## 11. Vai trò của \(\gamma\) và \(\lambda\)

Hai tham số đều xuất hiện trong GAE nhưng có vai trò khác nhau:

| Tham số | Vai trò | Tác động chính |
|---|---|---|
| \(\gamma\) | Discount factor của objective | Xác định mức coi trọng reward tương lai |
| \(\lambda\) | Smoothing parameter của advantage estimator | Điều chỉnh độ dài hiệu dụng của chuỗi TD residual |

\(\gamma\) thay đổi mục tiêu discounted return mà agent tối ưu. \(\lambda\) chủ yếu thay đổi estimator dùng để cập nhật policy, tạo trade-off giữa bootstrap bias và sampling variance.

### 11.1. Discount horizon

Khi \(\gamma\) nhỏ, reward xa trong tương lai có trọng số thấp hơn. Khi \(\gamma\) gần 1, agent coi trọng kết quả dài hạn hơn. Trong episodic task, \(\gamma=1\) có thể phù hợp nếu return hữu hạn và không có lý do discount theo thời gian; trong continuing task thường cần \(\gamma<1\) hoặc điều kiện đảm bảo tổng return hội tụ.

### 11.2. Effective GAE horizon

Hệ số của TD residual cách \(l\) bước là:

\[
w_l=(\gamma\lambda)^l.
\]

Nếu \(\gamma\lambda\) nhỏ, ảnh hưởng của residual xa giảm nhanh. Nếu gần 1, GAE tích lũy tín hiệu từ xa hơn. Đây là horizon hiệu dụng của estimator, không đồng nhất với horizon của task.

## 12. Bias–variance trade-off của GAE

Ước lượng advantage luôn đối mặt hai nguồn sai số:

- **Bias:** estimate lệch so với advantage thật, thường do bootstrap từ critic không chính xác hoặc do estimator/approximation.
- **Variance:** estimate dao động giữa các trajectories/batches vì rewards, transitions và sampled actions ngẫu nhiên.

GAE điều chỉnh mức độ dựa vào critic và sampled rewards:

| \(\lambda\) | Cách ước lượng | Bias thường gặp | Variance thường gặp |
|---:|---|---|---|
| 0 | TD(0), bootstrap một bước | Cao hơn nếu critic sai | Thấp hơn |
| Trung bình | Kết hợp nhiều TD residual | Trung gian | Trung gian |
| Gần 1 | Dựa nhiều vào reward trajectory | Thấp hơn do ít bootstrap hơn | Cao hơn |
| 1 | Monte Carlo return trừ baseline (với terminal handling đúng) | Không có bootstrap bias từ \(V(s_{t+1})\); baseline state-dependent không làm lệch kỳ vọng policy gradient | Cao hơn |

Đây là xu hướng, không phải bảo đảm tuyệt đối. Nếu reward noise thấp và critic tốt, \(\lambda\) cao có thể hoạt động tốt; nếu trajectory dài và reward rất nhiễu, \(\lambda\) thấp hơn có thể ổn định hơn.

### 12.1. Vì sao bootstrap tạo bias?

TD target dùng \(V_\phi(s_{t+1})\) thay cho toàn bộ rewards tương lai. Nếu critic overestimate hoặc underestimate, sai số đi vào TD residual và advantage. Giá trị \(\lambda\) thấp dùng bootstrap nhiều hơn nên nhạy hơn với critic errors.

### 12.2. Vì sao Monte Carlo có variance cao?

Monte Carlo dùng realized rewards của cả phần trajectory còn lại. Một sự kiện hiếm hoặc stochastic ở cuối episode có thể ảnh hưởng advantage của nhiều bước trước đó. Ước lượng không phụ thuộc bootstrap critic cho return nhưng vẫn biến động theo trajectory.

## 13. Sai lệch do critic không chính xác

Giả sử critic:

\[
V_\phi(s)=V^\pi(s)+e(s),
\]

trong đó \(e(s)\) là value estimation error. TD residual dùng:

\[
\delta_t=
r_t+\gamma V_\phi(s_{t+1})-V_\phi(s_t).
\]

Thay \(V_\phi=V^\pi+e\), phần sai số critic đi vào residual:

\[
\gamma e(s_{t+1})-e(s_t).
\]

Các residual này được GAE cộng dồn với hệ số \((\gamma\lambda)^l\). Vì vậy, critic error có thể tạo bias trong advantage estimates, đặc biệt khi bootstrap nhiều.

### 13.1. Critic underfit và overfit

- Underfit: value function không nắm được cấu trúc state/reward; bootstrap bias lớn.
- Overfit: critic dự đoán tốt trên rollout cũ nhưng kém trên states mới; targets thay đổi theo policy và distribution shift.
- Non-stationary targets: actor thay đổi policy, làm value target thay đổi liên tục.

Theo dõi value loss, explained variance, prediction calibration và distribution của TD residual để biết critic có đủ tin cậy hay không.

### 13.2. Explained variance

Một chỉ số thường dùng:

\[
\operatorname{EV}=
1-
\frac{\operatorname{Var}(R-\hat V)}
{\operatorname{Var}(R)+\epsilon}.
\]

Ở đây \(R\) là value target/return và \(\hat V\) là critic prediction. EV gần 1 nghĩa critic giải thích phần lớn variance của targets; EV bằng 0 tương đương baseline dự đoán hằng số theo variance; EV âm nghĩa dự đoán tệ hơn baseline đó. EV phụ thuộc phân phối rollout và cách tạo targets, không phải thước đo duy nhất của critic quality.

## 14. Baseline không phụ thuộc action

Tính không chệch của baseline dựa trên việc baseline không phụ thuộc action được sample, khi điều kiện trên state:

\[
b=b(s).
\]

Nếu dùng baseline \(b(s,a)\) tùy ý trong score-function estimator, kỳ vọng phần baseline không còn bằng 0 nói chung:

\[
\mathbb E_a[
\nabla_\theta\log\pi_\theta(a\mid s)b(s,a)]
\ne0.
\]

Vì vậy, state-value \(V(s)\) là lựa chọn chuẩn. Một số estimator có action-dependent control variates nhưng cần hiệu chỉnh thêm để giữ đúng kỳ vọng.

## 15. Advantage và actor loss

Policy gradient tối đa hóa expected advantage-weighted log probability. Trong code optimizer thường tối thiểu hóa loss âm:

\[
\mathcal L_{\mathrm{actor}}=
-\mathbb E_t[
\log\pi_\theta(a_t\mid s_t)\hat A_t].
\]

Nếu \(\hat A_t>0\), tối ưu khuyến khích tăng log probability của action đã sample. Nếu \(\hat A_t<0\), tối ưu giảm log probability của action đó.

Trong PPO, policy ratio:

\[
r_t(\theta)=
\frac{\pi_\theta(a_t\mid s_t)}
{\pi_{\theta_{\mathrm{old}}}(a_t\mid s_t)}
=\exp(\log\pi_\theta-\log\pi_{\theta_{\mathrm{old}}}).
\]

Clipped surrogate:

\[
\mathcal L_{\mathrm{PPO}}^{\mathrm{actor}}=
-\mathbb E_t\left[
\min\left(
r_t(\theta)\hat A_t,\,
\operatorname{clip}(r_t(\theta),1-\epsilon,1+\epsilon)\hat A_t
\right)\right].
\]

Advantage estimate vẫn là tín hiệu quyết định chiều cập nhật; clipping giới hạn tác động của policy ratio, không thay thế việc ước lượng advantage tốt.

## 16. Value targets từ GAE

Sau khi có GAE advantage, critic target thường được tạo:

\[
\hat R_t^{\lambda}=
\hat A_t^{\mathrm{GAE}}+V_{\phi_{\mathrm{old}}}(s_t).
\]

Critic được train để dự đoán \(\hat R_t^\lambda\):

\[
\mathcal L_V(\phi)=
\frac12\mathbb E_t[
(V_\phi(s_t)-\hat R_t^\lambda)^2].
\]

Trong rollout-based actor-critic, cần tính \(\hat A_t\) và \(\hat R_t^\lambda\) từ value predictions đã thu thập trước khi update critic, rồi detach targets. Nếu tính target bằng critic đang được cập nhật trong cùng graph, có thể tạo gradient path không mong muốn.

## 17. Chuẩn hóa advantage

Một số implementation chuẩn hóa advantage trong batch/minibatch:

\[
\tilde A_t=
\frac{\hat A_t-\mu_A}
{\sigma_A+\epsilon}.
\]

Trong đó \(\mu_A,\sigma_A\) là mean và standard deviation của advantages trong nhóm samples được chọn.

Mục đích:

- Giữ scale policy-gradient signal ổn định hơn.
- Giảm sensitivity với reward scale.
- Hỗ trợ optimizer khi advantage magnitudes biến động giữa rollout batches.

### 17.1. Chuẩn hóa có thay đổi objective không?

Trừ một hằng số baseline chung có thể không đổi kỳ vọng policy gradient dưới điều kiện score expectation bằng 0. Chia cho standard deviation thay đổi scale gradient; với vanilla policy gradient, đây gần như là thay đổi learning-rate scale nếu scale cố định. Trong PPO, do clipped objective phi tuyến và advantages được dùng trong min/clipping expression, normalization có thể làm thay đổi hành vi clipping và không hoàn toàn tương đương chỉ đổi learning rate.

### 17.2. Chuẩn hóa theo batch hay minibatch?

Có thể chuẩn hóa toàn rollout batch trước khi chia minibatches hoặc chuẩn hóa từng minibatch. Hai cách cho \(\mu_A,\sigma_A\) khác nhau; cần chọn nhất quán, tránh minibatch quá nhỏ làm statistics nhiễu. Nếu advantages có outliers, kiểm tra clipping/robust normalization thay vì mặc định z-score là tối ưu.

## 18. Terminal state, truncation và rollout boundary

Ba tình huống này không giống nhau:

| Tình huống | Ý nghĩa | Bootstrap value? | Nối GAE qua bước kế? |
|---|---|---:|---:|
| True termination | Môi trường kết thúc episode theo semantics của task | Không | Không |
| Time-limit truncation | Episode bị dừng do giới hạn thời gian/runner | Có, từ final observation nếu hợp lệ | Không qua episode reset |
| Rollout boundary | Buffer thu thập hết nhưng episode vẫn tiếp tục | Có, từ observation cuối | Không có residual kế trong buffer; recursion khởi tạo 0 ở cuối buffer |

Với Gymnasium, `terminated` và `truncated` được trả riêng. Không nên gộp hai cờ thành một `done` duy nhất nếu cần xử lý bootstrap chính xác.

### 18.1. True termination

Khi state là terminal thật, value của state sau episode được coi là 0 theo episodic return:

\[
\delta_t=r_t-V(s_t).
\]

Không bootstrap từ observation reset của episode kế tiếp.

### 18.2. Time-limit truncation

Nếu episode bị cắt bởi time limit nhưng underlying task vẫn tiếp tục, reward tương lai chưa biến mất. Có thể bootstrap từ final observation:

\[
\delta_t=r_t+\gamma V(s_{t+1}^{\mathrm{final}})-V(s_t).
\]

Tuy nhiên, recursion GAE không được đi qua observation đầu của episode mới, vì đó là trajectory khác. Do đó bootstrap mask bằng 1 nhưng trace mask bằng 0.

Trong vectorized environments có auto-reset, observation trả về ngay sau `truncated=True` có thể là observation đầu episode mới. Phải lấy `final_observation`/terminal observation từ `info` để tính \(V(s_{t+1}^{\mathrm{final}})\), không dùng reset observation.

### 18.3. Rollout boundary

Nếu rollout buffer kết thúc giữa episode, bootstrap từ observation tiếp theo cuối buffer để tính TD residual cuối. Không có \(\delta_{t+1}\) trong buffer nên reverse recursion bắt đầu với \(\hat A_{T}=0\) tại ranh giới buffer. Khi buffer tiếp theo được thu thập, nó có trajectory segment mới cho lần update kế tiếp.

## 19. Tạo masks cho GAE

Với mỗi transition, lưu hai mask:

| Transition | `bootstrap_mask` | `trace_mask` |
|---|---:|---:|
| Bình thường, cùng episode | 1 | 1 |
| True termination | 0 | 0 |
| Time-limit truncation | 1 | 0 |
| Cuối rollout nhưng episode chưa kết thúc | 1 | 0 tại buffer boundary |

`bootstrap_mask` xác định có dùng \(V(s_{t+1})\) trong TD target hay không. `trace_mask` xác định có cộng \(\gamma\lambda\hat A_{t+1}\) vào GAE recursion hay không.

Không thể dùng một `done` mask duy nhất cho cả hai mục đích nếu cần bootstrap qua time-limit truncation.

## 20. PyTorch: tính GAE cho một rollout

Hàm dưới đây hỗ trợ tensors có shape `[T]` hoặc `[T, N]`, trong đó \(T\) là số bước rollout và \(N\) là số environments song song:

~~~python
import torch

@torch.no_grad()
def compute_gae(
    rewards,
    values,
    next_values,
    bootstrap_masks,
    trace_masks,
    gamma=0.99,
    gae_lambda=0.95,
):
    """
    Tất cả tensors có shape [T] hoặc [T, N].
    next_values[t] là V(final next observation) của transition t.
    masks có giá trị 0 hoặc 1, cùng shape với rewards.
    """
    if not (
        rewards.shape == values.shape
        == next_values.shape
        == bootstrap_masks.shape
        == trace_masks.shape
    ):
        raise ValueError("Các tensors phải cùng shape")

    advantages = torch.zeros_like(rewards)
    last_gae = torch.zeros_like(rewards[0])

    for t in reversed(range(rewards.shape[0])):
        delta = (
            rewards[t]
            + gamma * bootstrap_masks[t] * next_values[t]
            - values[t]
        )
        last_gae = (
            delta
            + gamma * gae_lambda * trace_masks[t] * last_gae
        )
        advantages[t] = last_gae

    value_targets = advantages + values
    return advantages, value_targets
~~~

Hàm giả định `next_values[t]` đã được tính đúng cho từng transition, đặc biệt là final observation ở truncation. `@torch.no_grad()` bảo đảm advantage/value targets không tạo graph ngược qua critic. Trong PPO, lưu các outputs cũ trước khi update policy/critic.

### 20.1. Xây dựng masks

Giả sử `terminated` và `truncated` là boolean tensors cùng shape:

~~~python
episode_end = terminated | truncated
bootstrap_masks = (~terminated).float()
trace_masks = (~episode_end).float()
~~~

Ở rollout cuối buffer, đặt `trace_masks[-1] = 0` cho tất cả environments đang có trajectory tiếp tục. `bootstrap_masks[-1]` vẫn bằng 1 nếu transition không terminal. Với truncation, `next_values[t]` phải được tính từ final observation; với termination, mask bằng 0 nên giá trị `next_values[t]` không ảnh hưởng.

## 21. Ví dụ thu thập value predictions

Trong rollout, policy và critic được dùng để lấy action, log probability và value:

~~~python
with torch.no_grad():
    action_dist = actor.get_distribution(obs)
    action = action_dist.sample()
    log_prob = action_dist.log_prob(action)
    value = critic(obs).squeeze(-1)

next_obs, reward, terminated, truncated, info = env.step(
    action.cpu().numpy()
)
~~~

Khi vectorized environment auto-reset, cần xử lý `info` để lấy final observations cho các environments truncated. Tính `next_values[t]` bằng critic trên final observation đối với truncations, observation tiếp theo bình thường đối với transitions chưa kết thúc; terminal true có thể gán 0 vì bootstrap mask bằng 0.

Trong implementation thực tế, lưu tối thiểu:

- Observation và action.
- Reward.
- Old log probability.
- Old value prediction.
- `terminated`, `truncated`.
- Next/final observation hoặc next value tương ứng.

Không dùng observation reset thay cho final observation ở time-limit truncation.

## 22. Tạo actor và critic losses

Sau khi tính GAE:

~~~python
advantages, value_targets = compute_gae(
    rewards=rewards,
    values=old_values,
    next_values=next_values,
    bootstrap_masks=bootstrap_masks,
    trace_masks=trace_masks,
    gamma=0.99,
    gae_lambda=0.95,
)

normalized_advantages = (
    advantages - advantages.mean()
) / (advantages.std(unbiased=False) + 1e-8)

new_log_probs, entropy, new_values = evaluate_actions(
    actor, critic, observations, actions
)
ratio = torch.exp(new_log_probs - old_log_probs)

unclipped = ratio * normalized_advantages
clipped = torch.clamp(
    ratio, 1.0 - clip_eps, 1.0 + clip_eps
) * normalized_advantages
policy_loss = -torch.minimum(unclipped, clipped).mean()

value_loss = 0.5 * (
    new_values - value_targets
).pow(2).mean()
entropy_bonus = entropy.mean()
total_loss = (
    policy_loss
    + value_coef * value_loss
    - entropy_coef * entropy_bonus
)
~~~

Đây là skeleton PPO loss; `evaluate_actions` và tensors cần flatten theo `[T, N, ...]` trước khi tạo minibatches. Nếu dùng value clipping, cần tính clipped value prediction theo PPO variant tương ứng. `value_targets` phải được detach; hàm `compute_gae` đã làm điều đó.

### 22.1. Value clipping

Một biến thể PPO giới hạn thay đổi value prediction:

\[
V_{\mathrm{clip}}=
V_{\mathrm{old}}+
\operatorname{clip}
(V_{\mathrm{new}}-V_{\mathrm{old}},-\epsilon_V,\epsilon_V).
\]

Sau đó so sánh loss của value prediction thường và clipped prediction theo convention implementation. Value clipping là lựa chọn của PPO implementation, không phải thành phần bắt buộc của GAE.

## 23. Critic loss và value targets

Critic có thể dùng MSE:

\[
\mathcal L_V=
\frac12\mathbb E_t[
(V_\phi(s_t)-\hat R_t^\lambda)^2].
\]

Hoặc Huber loss khi target có outliers:

\[
\mathcal L_V=
\mathbb E_t[
\operatorname{Huber}(V_\phi(s_t),\hat R_t^\lambda)].
\]

Nếu reward scale lớn hoặc thay đổi theo task, có thể cân nhắc reward normalization/value normalization. Phải đảm bảo transform nhất quán giữa target và prediction, đồng thời lưu statistics để inference/resume đúng.

## 24. Advantage normalization và reward scaling

Advantage normalization chuẩn hóa tín hiệu policy trong batch; reward scaling thay đổi scale của reward và do đó ảnh hưởng value targets. Hai thao tác khác nhau:

- Advantage normalization thường áp dụng sau GAE và trước actor update.
- Reward normalization/clipping áp dụng trước khi tính TD residual/return.

Reward clipping có thể thay đổi thứ tự ưu tiên giữa các reward magnitudes và do đó thay đổi objective thực tế. Không coi reward clipping chỉ là một thủ thuật số học vô hại.

## 25. Lựa chọn \(\lambda\) trong thực nghiệm

Không có một \(\lambda\) tối ưu cho mọi environment. Một quy trình:

1. Chọn \(\gamma\) theo task horizon và mục tiêu discounted return.
2. Dùng critic baseline và GAE với \(\lambda\) trung bình làm điểm bắt đầu.
3. Đo critic explained variance và TD residual distribution.
4. Chạy ablation trên vài giá trị \(\lambda\), giữ nguyên seed set và training budget.
5. So sánh learning curves, final return, stability và sample efficiency.
6. Kiểm tra sensitivity với rollout length, batch size và reward noise.

Giá trị như \(\lambda=0.95\) thường gặp trong PPO implementations nhưng không phải quy tắc cố định. Với critic kém, giảm bootstrap reliance có thể giúp; với reward variance cao và critic đủ tốt, \(\lambda\) thấp hơn có thể ổn định hơn.

## 26. Chẩn đoán advantage và critic

Theo dõi:

- Mean/std/min/max của \(\hat A_t\).
- Mean/std của value predictions và value targets.
- Critic loss và explained variance.
- TD residual mean/std.
- Tỷ lệ terminal/truncated transitions.
- Policy entropy và approximate KL trong PPO.
- Gradient norms của actor và critic.

Nếu advantage mean lệch mạnh hoặc có outliers, kiểm tra reward scale, masks, bootstrap values và terminal handling trước khi chỉ tăng/giảm \(\lambda\).

### 26.1. Critic explained variance thấp

EV thấp có thể do:

- Critic underfit hoặc model capacity nhỏ.
- Value targets noisy.
- Observation thiếu thông tin.
- Reward scale thay đổi.
- Bug trong terminal/truncation masks.
- Policy thay đổi quá nhanh.

EV âm không tự động chứng minh GAE sai; nó cho biết critic dự đoán targets kém trong rollout hiện tại.

### 26.2. Advantage distribution bất thường

Nếu mọi advantages gần 0, có thể reward quá nhỏ, value gần khớp targets hoặc masks làm mất bootstrap. Nếu magnitude rất lớn, kiểm tra reward scaling, value prediction và episode boundaries. Không nên chỉ clamp advantages để che lỗi target.

## 27. Ví dụ số: tính GAE ngược thời gian

Giả sử một episode có ba transitions, với:

| \(t\) | \(r_t\) | \(V(s_t)\) | \(V(s_{t+1})\) | Terminal? |
|---:|---:|---:|---:|---|
| 0 | 1 | 2.0 | 2.5 | Không |
| 1 | 0 | 2.5 | 3.0 | Không |
| 2 | 2 | 3.0 | 0.0 | Có |

Chọn \(\gamma=0.99\), \(\lambda=0.95\). TD residual:

\[
\begin{aligned}
\delta_0&=1+0.99(2.5)-2=1.475,\\
\delta_1&=0+0.99(3.0)-2.5=0.470,\\
\delta_2&=2-3.0=-1.000.
\end{aligned}
\]

Tính ngược:

\[
\hat A_2=\delta_2=-1.
\]

\[
\hat A_1=
0.470+(0.99)(0.95)(-1)
=-0.4705.
\]

\[
\begin{aligned}
\hat A_0
&=1.475+(0.99)(0.95)(-0.4705)\\
&=1.03249475.
\end{aligned}
\]

Value targets:

\[
\hat R_t^\lambda=\hat A_t+V(s_t),
\]

nên xấp xỉ `[3.0325, 2.0295, 2.0000]`.

### 27.1. So sánh \(\lambda=0\) và \(\lambda=1\)

Với \(\lambda=0\), advantages chỉ là TD residual:

\[
\hat A^{\lambda=0}=[1.475,\;0.470,\;-1.000].
\]

Với \(\lambda=1\), GAE telescopes thành Monte Carlo return trừ value:

\[
\begin{aligned}
G_0&=1+0.99(0)+0.99^2(2)=2.9602,\\
G_1&=0+0.99(2)=1.98,\\
G_2&=2.
\end{aligned}
\]

\[
\hat A^{\lambda=1}
=[0.9602,\;-0.5200,\;-1.0000].
\]

Ví dụ cho thấy \(\lambda\) thay đổi cả magnitude và cách reward tương lai truyền ngược về các bước trước. Không thể kết luận một vector advantage tốt hơn chỉ bằng cách so trị số; cần xem critic quality, return variance và hiệu quả học policy.

## 28. Ảnh hưởng của rollout length

GAE chỉ có thể tích lũy residual nằm trong rollout segment hiện tại. Nếu buffer kết thúc giữa episode:

- Bootstrap từ value ở observation cuối buffer.
- Reverse recursion khởi tạo bằng 0 ở cuối buffer.
- Không có residual ngoài buffer trong lần tính advantage hiện tại.

Rollout ngắn làm bootstrap xuất hiện thường xuyên hơn, nên critic quality quan trọng hơn. Rollout dài cung cấp thêm sampled rewards nhưng tăng memory, data collection time và có thể tăng variance.

### 28.1. Vectorized environments

Với \(N\) environments, mỗi bước có một transition cho mỗi environment. GAE recursion chạy ngược theo time dimension và giữ độc lập từng environment bằng masks:

\[
\hat A_t^{(n)}=
\delta_t^{(n)}
+\gamma\lambda m_t^{(n)}
\hat A_{t+1}^{(n)}.
\]

Không trộn advantages giữa environments; chỉ flatten `[T, N]` thành batch sau khi đã tính xong GAE.

## 29. GAE và on-policy data

GAE thường được tính trên rollouts thu thập từ policy hiện hành hoặc behavior policy gần hiện hành. Với PPO:

1. Thu thập rollout và lưu old log probabilities/value predictions.
2. Tính GAE/value targets một lần trên rollout.
3. Chia rollout thành minibatches.
4. Cập nhật actor/critic nhiều epochs với PPO objective.
5. Thu thập rollout mới từ policy đã cập nhật.

Nếu dùng dữ liệu quá cũ hoặc policy behavior khác xa policy đang tối ưu, advantage estimates và importance ratios có thể kém phù hợp. PPO clipping hạn chế policy update nhưng không biến dữ liệu tùy ý thành on-policy data.

## 30. Reward shaping và baseline

Reward shaping thêm tín hiệu reward phụ để hướng agent đến hành vi mong muốn. Khi reward function thay đổi, return, value targets và advantage distribution cũng thay đổi.

Một potential-based shaping có dạng:

\[
r'_t=r_t+\gamma\Phi(s_{t+1})-\Phi(s_t),
\]

với điều kiện phù hợp, có thể giữ nguyên optimal policy trong discounted MDP. Tuy nhiên, reward shaping tùy ý có thể thay đổi objective. Sau khi thay reward, cần đánh giá lại critic, GAE scale và \(\lambda\); không giả định hyperparameters cũ vẫn tối ưu.

## 31. Baseline, control variate và critic gradient

Trong actor loss, advantages thường được detach:

~~~python
actor_loss = -(
    log_probs * advantages.detach()
).mean()
~~~

Nếu không detach, gradient actor có thể truyền qua critic/value target và tối ưu một objective khác với policy-gradient estimator dự định. Critic được cập nhật bằng value loss riêng:

~~~python
critic_loss = 0.5 * (
    values - value_targets.detach()
).pow(2).mean()
~~~

Khi actor và critic dùng shared backbone, gradients từ hai losses vẫn có thể cùng cập nhật shared parameters qua total loss; detach chỉ ngăn đường gradient ngoài ý muốn qua advantage/target.

## 32. Lựa chọn \(\lambda\) theo đặc điểm môi trường

Một số gợi ý để hình thành giả thuyết:

| Đặc điểm | Hướng thử nghiệm |
|---|---|
| Reward nhiều noise, episode dài | Thử \(\lambda\) thấp/trung bình để giảm variance |
| Critic chính xác, delayed reward | Thử \(\lambda\) cao hơn để dùng thêm sampled return |
| Critic underfit | So sánh giảm bootstrap reliance với cải thiện critic |
| Rollout ngắn | Kiểm tra độ nhạy với bootstrap/value errors |
| Reward sparse | Theo dõi variance và propagation của reward hiếm |
| Environment stochastic mạnh | So sánh learning stability qua nhiều seeds |

Đây là giả thuyết để chạy ablation, không phải quy tắc chọn tự động. \(\gamma\), rollout length, critic architecture, reward scale và policy update epochs đều ảnh hưởng kết quả.

## 33. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng \(V(s_t)\) thay cho advantage | Không phân biệt action tốt/xấu trong state | Dùng return/action value trừ baseline |
| Nhầm \(\gamma\) với \(\lambda\) | Thay đổi nhầm objective hoặc estimator | Chọn gamma theo task, lambda theo estimator |
| Dùng một mask cho bootstrap và trace | Truncation bị xử lý sai | Tách `bootstrap_mask` và `trace_mask` |
| Bootstrap từ reset observation | Value target nối sang episode mới | Dùng final observation của truncated episode |
| Bootstrap qua true terminal | Return bị cộng value không tồn tại | Đặt bootstrap mask bằng 0 |
| Nối GAE qua episode boundary | Advantage trộn hai trajectories | Đặt trace mask bằng 0 |
| Cắt rollout nhưng không bootstrap | Advantage cuối buffer bị bias thấp | Bootstrap từ observation cuối buffer |
| Không detach advantages/value targets | Gradient đi qua target ngoài ý muốn | Detach khi tạo actor/critic losses |
| Tính GAE sau mỗi minibatch với critic mới | Targets thay đổi trong cùng rollout | Tính targets từ old values trước PPO epochs |
| Chọn lambda chỉ theo value loss | Bỏ qua policy return và variance | Đo return, stability, EV và ablation |
| Chuẩn hóa advantage trên minibatch quá nhỏ | Statistics nhiễu | Chuẩn hóa rollout hoặc batch đủ lớn |
| Reward clipping không được ghi nhận | Objective thực tế thay đổi khó truy vết | Version hóa reward transform |
| Gộp terminated/truncated thành done | Mất khả năng bootstrap time-limit | Giữ hai flags riêng |
| Không log advantage distribution | Khó chẩn đoán critic/mask errors | Log mean/std/quantiles và TD residuals |

## 34. Quy trình triển khai

1. **Xác định objective:** episodic/continuing task, reward, discount factor \(\gamma\).
2. **Thiết kế actor và critic:** policy distribution và state-value output.
3. **Thu thập rollout:** lưu rewards, old log probabilities, values và episode flags.
4. **Lấy next values:** dùng next observations; với truncation dùng final observations.
5. **Tạo masks:** tách bootstrap và trace masks.
6. **Tính TD residuals:** \(\delta_t=r_t+\gamma m_t^{boot}V_{next}-V_t\).
7. **Tính GAE ngược:** \(\hat A_t=\delta_t+\gamma\lambda m_t^{trace}\hat A_{t+1}\).
8. **Tạo value targets:** \(\hat R_t^\lambda=\hat A_t+V_t\).
9. **Chuẩn hóa advantages:** nếu implementation dùng, thực hiện nhất quán.
10. **Cập nhật actor/critic:** PPO/A2C losses với targets detached.
11. **Theo dõi diagnostics:** return, EV, TD residuals, advantage stats, entropy và KL.
12. **Ablation:** thay \(\lambda\), rollout length và critic capacity có kiểm soát.

## 35. Bài tập thực hành

### Bài A — Return và advantage

Một state có \(V(s)=4\). Agent chọn action có \(Q(s,a)=7\).

1. Advantage của action bằng bao nhiêu?
2. Diễn giải dấu của advantage.
3. Nếu action khác có \(Q(s,a')=2\), advantage bằng bao nhiêu?

### Bài B — Baseline không chệch

Với một state cố định, policy có hai actions:

\[
\pi(a_1\mid s)=0.25,\qquad
\pi(a_2\mid s)=0.75.
\]

Score gradients theo một tham số là:

\[
\nabla_\theta\log\pi(a_1\mid s)=3,\qquad
\nabla_\theta\log\pi(a_2\mid s)=-1.
\]

1. Tính kỳ vọng score gradient.
2. Với baseline \(b(s)=5\), tính kỳ vọng phần score nhân baseline.
3. Kết quả minh họa điều gì?

### Bài C — TD residual

Một transition có \(r_t=2\), \(V(s_t)=3\), \(V(s_{t+1})=4\), \(\gamma=0.9\).

1. Tính \(\delta_t\) nếu transition bình thường.
2. Tính \(\delta_t\) nếu đây là true terminal.
3. Vì sao hai kết quả khác nhau?

### Bài D — GAE recursion

Cho:

\[
\delta_0=1,\quad\delta_1=2,\quad\delta_2=-1,
\quad\gamma=0.9,\quad\lambda=0.8.
\]

Transition cuối là terminal.

1. Tính \(\hat A_2\).
2. Tính \(\hat A_1\).
3. Tính \(\hat A_0\).

### Bài E — Bias–variance

Hai cấu hình:

- X: \(\lambda=0.1\), critic còn sai lệch rõ.
- Y: \(\lambda=0.98\), critic tốt nhưng rewards stochastic.

1. Cấu hình nào phụ thuộc bootstrap nhiều hơn?
2. Cấu hình nào thường có variance cao hơn?
3. Cần chạy thí nghiệm nào để chọn?

### Bài F — Terminal và truncation

Một environment trả `terminated=False`, `truncated=True` và cung cấp `final_observation`.

1. `bootstrap_mask` bằng bao nhiêu?
2. `trace_mask` bằng bao nhiêu?
3. Observation nào được dùng để tính next value?

### Bài G — Rollout boundary

Buffer kết thúc sau transition không terminal, trong khi episode vẫn tiếp tục.

1. Có bootstrap value không?
2. Có nối GAE recursion sang rollout kế tiếp trong lần tính hiện tại không?
3. `trace_mask` ở cuối buffer nên bằng bao nhiêu?

### Bài H — Critic diagnostics

Sau vài PPO updates, explained variance âm, advantage std tăng mạnh và value loss dao động.

1. Nêu ba nguyên nhân có thể.
2. Cần kiểm tra masks nào?
3. Vì sao không nên chỉ giảm \(\lambda\) ngay?

## 36. Tự đối chiếu

**Bài A:** \(A(s,a)=Q(s,a)-V(s)=7-4=3\), action tốt hơn mức kỳ vọng tại state. Với action thứ hai, \(A=2-4=-2\).

**Bài B:** Kỳ vọng score gradient \(=0.25(3)+0.75(-1)=0.75-0.75=0\). Kỳ vọng score nhân baseline \(=5\times0=0\). Ví dụ minh họa baseline chỉ phụ thuộc state không làm thay đổi kỳ vọng policy-gradient estimator.

**Bài C:** Transition bình thường: \(\delta=2+0.9(4)-3=2.6\). True terminal: \(\delta=2-3=-1\). Terminal không có future value để bootstrap.

**Bài D:** \(\hat A_2=-1\). \(\hat A_1=2+0.9(0.8)(-1)=1.28\). \(\hat A_0=1+0.72(1.28)=1.9216\).

**Bài E:** X có bootstrap nhiều hơn vì lambda nhỏ; do đó nhạy với critic bias. Y dựa nhiều hơn vào sampled rewards nên thường variance cao hơn trong environment stochastic. Cần ablation cùng seeds/budget, theo dõi final return, sample efficiency, variance giữa seeds, critic EV và stability.

**Bài F:** `bootstrap_mask=1`, `trace_mask=0`; next value lấy từ `final_observation`, không lấy observation reset.

**Bài G:** Có bootstrap từ observation cuối buffer vì episode chưa kết thúc. Không có GAE residual kế tiếp trong buffer hiện tại, nên recursion dừng tại boundary. Đặt `trace_mask=0` ở transition cuối buffer.

**Bài H:** Có thể do critic underfit, reward/target scale thay đổi, value target/mask sai, rollout quá ngắn hoặc policy update quá mạnh. Kiểm tra true termination có bootstrap bằng 0; truncation có bootstrap bằng 1 nhưng trace bằng 0; rollout boundary có bootstrap bằng 1 và trace bằng 0. Không nên chỉ giảm lambda vì vấn đề có thể nằm ở data, critic hoặc masks; giảm lambda còn tăng phụ thuộc bootstrap.

## 37. Ghi nhớ

- Advantage là \(A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s)\), cho biết action tốt hơn baseline state bao nhiêu.
- Baseline chỉ phụ thuộc state làm giảm variance mà không đổi kỳ vọng policy gradient.
- Critic \(V_\phi(s)\) cung cấp baseline và bootstrap values; critic error có thể tạo bias.
- TD residual là \(\delta_t=r_t+\gamma V(s_{t+1})-V(s_t)\), có terminal mask khi episode kết thúc thật.
- GAE cộng TD residual với trọng số \((\gamma\lambda)^l\) và có thể tính bằng reverse recursion.
- \(\gamma\) xác định discounting của objective; \(\lambda\) điều chỉnh estimator bias–variance.
- \(\lambda=0\) tương đương TD(0); \(\lambda\) tiến gần 1 đưa estimator về Monte Carlo advantage.
- Tách bootstrap mask và trace mask để xử lý terminal, truncation và rollout boundary.
- Tạo value targets bằng advantage cộng old value; detach targets trước khi cập nhật critic.
- Chọn lambda bằng ablation và diagnostics, không chỉ dựa vào một giá trị mặc định.

Baseline giá trị và GAE giúp tạo advantage estimates có phương sai thấp hơn so với dùng raw returns trong nhiều bài toán actor-critic. Hiệu quả phụ thuộc critic quality, reward noise, rollout horizon và cách xử lý episode boundaries. Một triển khai đúng phải phân biệt bootstrap với trace continuation, sau đó xác nhận bằng learning curves, critic diagnostics và nhiều lần chạy.
