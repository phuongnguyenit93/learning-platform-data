# Huấn luyện PPO bằng tỷ số xác suất, mục tiêu clipped và theo dõi KL để phát hiện cập nhật chính sách quá lớn

Proximal Policy Optimization (PPO) là một thuật toán policy-gradient dùng dữ liệu rollout từ policy hiện tại để thực hiện một số bước tối ưu minibatch. Việc tái sử dụng rollout giúp PPO tận dụng dữ liệu hiệu quả hơn policy-gradient chỉ cập nhật một lần, nhưng cũng tạo ra rủi ro: sau nhiều epoch, policy mới có thể khác policy đã tạo ra dữ liệu quá nhiều. Khi đó, ước lượng advantage và importance ratio dựa trên rollout cũ trở nên kém tin cậy, training có thể mất ổn định hoặc hiệu năng giảm.

PPO-Clip hạn chế incentive cho những thay đổi probability ratio vượt khỏi một khoảng quanh 1 bằng clipped surrogate objective. Tuy nhiên, clipping **không phải** một ràng buộc cứng lên khoảng cách giữa hai policy. Vì vậy, một triển khai đáng tin cậy cần theo dõi thêm approximate Kullback–Leibler divergence (KL), clip fraction, entropy, reward và value-function diagnostics. Nếu KL vượt ngưỡng được chọn, có thể dừng sớm phần policy updates của rollout đó.

Bài học thuộc chương **Học tăng cường sâu** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào cơ chế PPO-Clip, cách tính probability ratio, ý nghĩa của KL monitoring và cách phát hiện policy update quá lớn trong thực nghiệm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao PPO lưu old log-probabilities từ rollout policy.
2. Tính importance probability ratio giữa policy mới và policy cũ.
3. Diễn giải clipped surrogate objective theo dấu của advantage.
4. Phân biệt ratio clipping với KL constraint hoặc parameter clipping.
5. Tính và diễn giải approximate KL theo các estimator phổ biến.
6. Theo dõi clip fraction, entropy, reward và value loss cùng KL.
7. Thiết lập target-KL early stopping và hiểu các giới hạn của nó.
8. Tích hợp PPO-Clip vào training loop với rollout buffer và minibatches.
9. Chẩn đoán policy updates quá lớn, collapse hoặc learning stagnation.
10. Thiết kế ablation cho clip range, số epochs, learning rate và KL threshold.

## 2. Bối cảnh policy-gradient và dữ liệu rollout

Trong reinforcement learning, policy $\pi_\theta(a\mid s)$ xác định xác suất chọn action $a$ khi agent ở state $s$. Với policy parameterized bởi neural network, mục tiêu là tối đa hóa expected return:

$$
J(\theta)=
\mathbb E_{\tau\sim\pi_\theta}
\left[\sum_{t=0}^{T}\gamma^t r_t\right],
$$

trong đó $\tau$ là trajectory, $r_t$ là reward và $\gamma$ là discount factor.

Policy-gradient dùng gradient ước lượng theo log-probability:

$$
\nabla_\theta J(\theta)
\approx
\mathbb E_t[
\nabla_\theta\log\pi_\theta(a_t\mid s_t)\,\hat A_t
],
$$

với $\hat A_t$ là advantage estimate. Advantage dương cho biết action có kết quả tốt hơn baseline/value estimate; advantage âm cho biết action kém hơn baseline.

### 2.1. Actor và critic

PPO thường dùng actor–critic:

- **Actor:** policy $\pi_\theta(a\mid s)$, tạo phân phối action.
- **Critic:** value function $V_\psi(s)$, ước lượng expected discounted return từ state.

Critic giúp tạo advantage estimate ít variance hơn so với dùng return trực tiếp. Actor và critic có thể chia sẻ backbone hoặc dùng networks riêng.

### 2.2. Rollout từ old policy

Tại đầu một iteration, cố định policy snapshot $\pi_{\theta_{\mathrm{old}}}$. Dùng policy này tương tác với environment để thu thập transitions:

$$
(s_t,a_t,r_t,s_{t+1},d_t).
$$

Với mỗi transition, lưu thêm:

- $\log\pi_{\theta_{\mathrm{old}}}(a_t\mid s_t)$.
- Value estimate $V_{\psi_{\mathrm{old}}}(s_t)$.
- Reward, termination/truncation flags.
- Advantage và return sau khi tính GAE.

Trong các epoch tối ưu rollout này, old log-probabilities và advantages được giữ cố định. Policy mới thay đổi qua optimizer steps, nhưng dữ liệu vẫn do old policy tạo ra.

### 2.3. Vì sao không dùng log-probability mới làm old log-probability?

Nếu mỗi minibatch lại thay old log-probability bằng giá trị policy hiện tại, ratio sẽ không còn đo mức thay đổi so với policy đã tạo ra rollout. Mốc so sánh phải là policy snapshot tại thời điểm thu thập dữ liệu.

## 3. Probability ratio giữa policy mới và policy cũ

Với một state-action pair lấy từ rollout cũ, PPO định nghĩa:

$$
r_t(\theta)=
\frac{\pi_\theta(a_t\mid s_t)}
{\pi_{\theta_{\mathrm{old}}}(a_t\mid s_t)}.
$$

Đây là importance sampling ratio cho action đã quan sát:

- $r_t(\theta)=1$: xác suất action dưới policy mới bằng policy cũ.
- $r_t(\theta)>1$: policy mới tăng xác suất action đó.
- $r_t(\theta)<1$: policy mới giảm xác suất action đó.

Trong code, tính bằng log-probabilities để ổn định số:

$$
\log r_t=
\log\pi_\theta(a_t\mid s_t)
-\log\pi_{\theta_{\mathrm{old}}}(a_t\mid s_t),
$$

$$
r_t=\exp(\log r_t).
$$

### 3.1. Ví dụ tính ratio

Giả sử policy cũ gán xác suất 0,20 cho action đã chọn; policy mới gán xác suất 0,26:

$$
r_t=\frac{0,26}{0,20}=1,30.
$$

Policy mới đã tăng xác suất action này 30% tương đối so với policy cũ. Đây không phải tăng 30 percentage points; xác suất tăng từ 20% lên 26%, tức tăng 6 điểm phần trăm.

### 3.2. Ratio không phải xác suất

$r_t$ là tỷ số của hai xác suất nên có thể lớn hơn 1 và không bị giới hạn trong $[0,1]$. Không diễn giải ratio 1,3 là “xác suất 130%”.

### 3.3. Discrete và continuous actions

Với categorical policy, log-probability là log-probability của action index được chọn. Với continuous policy, log-probability của một vector action thường là tổng log-probabilities trên các action dimensions nếu các dimensions được factorize có điều kiện:

$$
\log\pi(a\mid s)=\sum_{j=1}^{D}\log\pi(a_j\mid s).
$$

Không lấy trung bình log-probability theo action dimensions nếu objective yêu cầu joint log-density. Phải dùng cùng convention ở rollout và update.

## 4. Clipped surrogate objective

Policy-gradient surrogate không clipping có dạng:

$$
L^{\mathrm{PG}}(\theta)=
\mathbb E_t[r_t(\theta)\hat A_t].
$$

Nếu advantage dương, optimizer muốn tăng probability ratio. Nếu advantage âm, optimizer muốn giảm ratio. Khi tái sử dụng rollout qua nhiều epochs, ratio có thể đi xa khỏi 1 và làm surrogate objective quá lạc quan.

PPO-Clip giới hạn incentive đó bằng:

$$
L^{\mathrm{CLIP}}(\theta)=
\mathbb E_t\left[
\min\left(
r_t(\theta)\hat A_t,\,
\operatorname{clip}(r_t(\theta),1-\epsilon,1+\epsilon)\hat A_t
\right)
\right],
$$

trong đó $\epsilon$ là clip range, ví dụ ký hiệu $\epsilon=0,2$ thường xuất hiện trong minh họa; giá trị thực tế phải được chọn theo environment, action distribution và training setup.

PPO thường **maximize** $L^{\mathrm{CLIP}}$. Khi dùng optimizer minimization như PyTorch, policy loss là:

$$
\mathcal L_{\mathrm{policy}}=-L^{\mathrm{CLIP}}.
$$

### 4.1. Vì sao dùng min?

Phép minimum chọn objective bảo thủ hơn giữa surrogate chưa clip và surrogate đã clip. Nó loại bỏ lợi ích bổ sung từ một số thay đổi probability ratio vượt ra ngoài vùng cho phép theo hướng có lợi cho objective.

### 4.2. Advantage dương

Khi $\hat A_t>0$, policy-gradient muốn tăng $r_t$:

- Nếu $r_t<1-\epsilon$, minimum chọn unclipped term vì nó nhỏ hơn clipped term.
- Nếu $1-\epsilon\le r_t\le1+\epsilon$, hai terms bằng nhau.
- Nếu $r_t>1+\epsilon$, clipped term không tăng theo ratio nữa; minimum chọn clipped term.

Như vậy, objective không tiếp tục thưởng cho việc tăng xác suất action tốt vượt quá upper clip boundary.

### 4.3. Advantage âm

Khi $\hat A_t<0$, policy-gradient muốn giảm $r_t$:

- Nếu $r_t>1+\epsilon$, minimum chọn unclipped term.
- Nếu $1-\epsilon\le r_t\le1+\epsilon$, hai terms bằng nhau.
- Nếu $r_t<1-\epsilon$, minimum chọn clipped term và ngừng thưởng thêm cho việc giảm probability action xấu quá mức.

Vì advantage âm, dấu của tích ratio và advantage đảo chiều; do đó cần hiểu phép minimum cùng dấu của advantage, không diễn giải clipping như một thao tác đơn giản “ép mọi ratio vào khoảng”.

### 4.4. Ví dụ với $\epsilon=0,2$

Khoảng ratio là $[0,8;1,2]$.

| Advantage | Ratio | Unclipped $rA$ | Clipped term | Objective chọn |
| ---: | ---: | ---: | ---: | --- |
| $+2$ | 1,1 | 2,2 | 2,2 | 2,2 |
| $+2$ | 1,5 | 3,0 | 2,4 | 2,4 |
| $-2$ | 0,9 | -1,8 | -1,8 | -1,8 |
| $-2$ | 0,5 | -1,0 | -1,6 | -1,6 |

Ở hai trường hợp vượt clip boundary theo hướng cải thiện surrogate, objective bị giới hạn. Bảng không có nghĩa mọi ratio ngoài khoảng đều bị cắt gradient trong mọi trường hợp; tác động phụ thuộc dấu advantage và nhánh đang được chọn.

### 4.5. Clip range nhỏ và lớn

- $\epsilon$ nhỏ: hạn chế incentive mạnh hơn, nhưng có thể làm policy update quá thận trọng và học chậm.
- $\epsilon$ lớn: cho phép surrogate thay đổi rộng hơn, nhưng giảm tác dụng hạn chế update quá mạnh.
- $\epsilon=0$: ratio objective bị giới hạn rất chặt quanh 1 và thường không phải lựa chọn thực tế để học policy.

Clip range là hyperparameter, không phải một bảo đảm KL cố định.

## 5. Ratio clipping không phải KL constraint

Clipped objective chỉ giới hạn incentive của surrogate trên các state-action samples có trong rollout. Nó không trực tiếp giới hạn divergence giữa hai phân phối policy trên toàn bộ action space hoặc toàn bộ state space.

Các lý do:

1. Ratio được đánh giá trên các actions đã lấy mẫu; những actions không xuất hiện trong rollout có thể thay đổi mà metric ratio không quan sát trực tiếp.
2. Một state ít xuất hiện hoặc không có trong rollout có thể có policy change lớn.
3. Nhiều minibatch/epochs và optimizer steps tích lũy có thể làm policy thay đổi đáng kể dù từng update riêng lẻ có ratio nằm gần vùng clip.
4. Clipping một sample không buộc các samples khác phải có cùng mức thay đổi.
5. Shared neural-network parameters tạo tương tác giữa các states: update từ một minibatch có thể làm đổi action distribution ở nhiều states khác.

Do đó, clip range và KL monitoring kiểm soát hai góc nhìn khác nhau:

- **Clip range:** điều chỉnh surrogate incentive trên sampled state-action pairs.
- **KL divergence:** đo thay đổi của policy distribution giữa old và new policy trên state distribution được chọn.

Không được diễn giải PPO-Clip là trust-region method có hard guarantee tương tự một constrained optimization solver.

## 6. Kullback–Leibler divergence giữa hai policy

Với một state $s$, KL theo hướng old-to-new:

$$
D_{\mathrm{KL}}\left(
\pi_{\mathrm{old}}(\cdot\mid s)
\;\|\;
\pi_{\mathrm{new}}(\cdot\mid s)
\right)
=
\mathbb E_{a\sim\pi_{\mathrm{old}}}
\left[
\log\frac{\pi_{\mathrm{old}}(a\mid s)}
{\pi_{\mathrm{new}}(a\mid s)}
\right].
$$

KL không âm về mặt lý thuyết và bằng 0 khi hai distributions trùng nhau gần như ở mọi nơi (theo điều kiện tuyệt đối liên tục phù hợp). KL có hướng: nói chung

$$
D_{\mathrm{KL}}(P\|Q)\ne D_{\mathrm{KL}}(Q\|P).
$$

Trong PPO, thường theo dõi old-to-new KL trên states lấy từ rollout:

$$
\widehat D_{\mathrm{KL}}=
\mathbb E_{s\sim d_{\mathrm{old}}}
\left[
D_{\mathrm{KL}}(
\pi_{\mathrm{old}}(\cdot\mid s)
\|\pi_{\mathrm{new}}(\cdot\mid s))
\right].
$$

Đây là phép đo trên state distribution của rollout, không phải divergence trung bình trên mọi state có thể có trong environment.

### 6.1. Estimator từ sampled actions

Đặt:

$$
\ell_t=
\log\pi_{\mathrm{new}}(a_t\mid s_t)
-\log\pi_{\mathrm{old}}(a_t\mid s_t),
\qquad r_t=e^{\ell_t}.
$$

Estimator đơn giản:

$$
\widehat{KL}_{\mathrm{simple}}=
\frac1B\sum_{t=1}^{B}(-\ell_t)
=
\frac1B\sum_t
(\log p_{\mathrm{old}}-\log p_{\mathrm{new}}).
$$

Kỳ vọng của estimator này dưới samples từ old policy bằng $D_{\mathrm{KL}}(\pi_{\mathrm{old}}\|\pi_{\mathrm{new}})$, nhưng với batch hữu hạn giá trị quan sát có thể âm do sampling noise.

Một estimator thường dùng có tính chất không âm theo từng sample:

$$
\widehat{KL}_{\mathrm{nonneg}}=
\frac1B\sum_{t=1}^{B}
\left[(r_t-1)-\log r_t\right].
$$

Vì $x-1-\log x\ge0$ với $x>0$, mỗi phần tử không âm. Dưới phân phối action của old policy, kỳ vọng của biểu thức này bằng KL old-to-new khi ratio được xác định đúng. Trong code, biểu thức tương đương:

$$
\operatorname{mean}(\exp(\ell_t)-1-\ell_t).
$$

### 6.2. KL chính xác hơn khi lưu distribution parameters

Với categorical policy, nếu lưu old logits/probabilities cho từng state, có thể tính KL trên toàn bộ action categories:

$$
D_{\mathrm{KL}}=
\sum_a\pi_{\mathrm{old}}(a\mid s)
\left[
\log\pi_{\mathrm{old}}(a\mid s)
-\log\pi_{\mathrm{new}}(a\mid s)
\right].
$$

Với Gaussian policies có tham số mean/standard deviation, có thể dùng analytic KL giữa hai Gaussian distributions. Các cách này thường ít nhiễu hơn estimator chỉ dùng action đã sample, nhưng cần lưu đủ old distribution parameters và đảm bảo cùng action transform/convention.

### 6.3. KL theo batch và KL theo state

KL trung bình có thể che giấu một số states có divergence rất lớn. Nên xem thêm phân phối per-state KL, percentiles hoặc max/upper quantiles khi có đủ dữ liệu. Tuy nhiên, max rất nhạy với outliers và batch size; không nên dùng riêng một statistic.

## 7. Theo dõi KL và target-KL early stopping

### 7.1. Target KL

Chọn một ngưỡng $\mathrm{KL}_{\mathrm{target}}$ biểu thị mức thay đổi policy mà training recipe chấp nhận trong một rollout update. Sau mỗi minibatch hoặc epoch, tính approximate KL; nếu vượt ngưỡng, dừng các policy optimizer steps còn lại của rollout đó.

Quy trình:

1. Thu thập rollout bằng $\pi_{\mathrm{old}}$.
2. Tính old log-probabilities, advantages và returns.
3. Bắt đầu các minibatch updates với policy mới.
4. Đo KL giữa current policy và fixed old policy.
5. Nếu KL vượt target, kết thúc sớm policy optimization cho rollout.
6. Thu thập rollout mới từ policy hiện tại.

### 7.2. Vì sao early stopping có ích?

PPO thường chạy nhiều epochs trên cùng rollout. Nếu policy đã thay đổi đủ lớn, tiếp tục tối ưu có thể làm importance sampling estimates kém tin cậy và khiến update quá xa old policy. Early stopping hạn chế việc tiếp tục đẩy policy trong điều kiện đó.

### 7.3. Chọn ngưỡng KL

Không có target KL phù hợp cho mọi environment. Ngưỡng phụ thuộc action space và độ nhạy của policy, số rollout samples và batch size, số epochs/minibatches, learning rate và optimizer, reward scale và advantage normalization, mức stochasticity của environment, cũng như chất lượng critic và rollout distribution.

Có thể bắt đầu bằng một giá trị tham khảo trong implementation phổ biến rồi sweep trên validation seeds; không sao chép con số mà không kiểm tra dynamics.

### 7.4. Early stopping không sửa được mọi lỗi

Nếu KL vượt target ngay ở minibatch đầu, có thể learning rate quá lớn, advantage scale bất thường, old log-probs sai hoặc action distribution bị tính không nhất quán. Early stopping chỉ chặn các updates tiếp theo; nó không tự khôi phục optimizer step đã gây ra thay đổi lớn.

Để giảm nguy cơ vượt ngưỡng sau một bước, có thể đo KL trước optimizer step, giảm learning rate, dùng gradient clipping và theo dõi KL sau update. Trong thực tế, target có thể bị vượt giữa hai lần đo; đây là một giới hạn của kiểm tra rời rạc.

### 7.5. Dừng actor và critic

Nếu actor và critic dùng optimizer/backbone riêng, có thể dừng policy updates khi KL vượt target nhưng vẫn cân nhắc tiếp tục value updates theo recipe. Nếu actor/critic chia sẻ backbone, value updates cũng có thể làm thay đổi policy logits; khi đó cần đánh giá KL sau mọi optimizer step có cập nhật shared parameters.

## 8. Clip fraction và các diagnostics đi kèm

KL là một chỉ số quan trọng nhưng không đủ để đánh giá PPO.

### 8.1. Clip fraction

Clip fraction là tỷ lệ samples có probability ratio nằm ngoài clip interval:

$$
\operatorname{clipfrac}=
\frac1B\sum_t
\mathbf1[
|r_t-1|>\epsilon
].
$$

Clip fraction cao cho biết nhiều sampled ratios vượt clip range. Tuy nhiên, nó không đồng nghĩa đúng bằng tỷ lệ samples có gradient bằng zero, vì nhánh objective được chọn còn phụ thuộc dấu advantage.

### 8.2. Policy entropy

Entropy đo độ phân tán của action distribution:

$$
H(\pi(\cdot\mid s))=
-\sum_a\pi(a\mid s)\log\pi(a\mid s).
$$

Entropy giảm quá nhanh có thể là dấu hiệu policy trở nên deterministic sớm hoặc exploration collapse. Entropy tăng/duy trì cao không nhất thiết là tốt nếu policy không học được reward. Cần đọc cùng reward và task performance.

### 8.3. Episode return và success rate

Theo dõi mean/median episode return, success rate và failure modes. Reward tăng trong một khoảng ngắn nhưng KL/clip fraction đột biến có thể báo hiệu update không ổn định; reward giảm sau update lớn cần kiểm tra policy change và critic.

### 8.4. Value loss và explained variance

Critic loss cao hoặc explained variance thấp có thể khiến advantage estimates kém chất lượng. Nếu KL ổn định nhưng reward không tăng, vấn đề có thể nằm ở value estimation, reward design hoặc exploration chứ không phải policy step size.

### 8.5. Gradient norm và learning rate

Theo dõi gradient norm trước/sau clipping, optimizer learning rate và update magnitude. Gradient clipping giới hạn norm gradient; nó khác ratio clipping và không trực tiếp đảm bảo KL nhỏ.

### Bảng đọc diagnostics

| Quan sát | Diễn giải cần kiểm tra |
| --- | --- |
| KL tăng cao, clip fraction cao | Policy có thể đang đổi quá mạnh trên rollout states |
| KL thấp, clip fraction thấp | Update có thể thận trọng; kiểm tra reward/learning progress |
| KL thấp, clip fraction cao | Một phần samples có ratio xa 1 nhưng average KL có thể bị các samples khác bù; xem phân phối per-sample |
| KL cao, clip fraction thấp | Policy distributions có thể khác trên action probabilities chưa phản ánh qua sampled ratios; xem analytic KL nếu có |
| Entropy sụt mạnh, reward chưa ổn định | Có thể exploration collapse hoặc update quá mạnh |
| KL thấp, value loss tăng | Kiểm tra critic, returns, GAE và shared backbone |
| Reward giảm ngay sau update, KL spike | Nghi ngờ policy update quá lớn; xem LR, epochs và old log-probs |

Không có một ngưỡng clip fraction hay entropy phổ quát. Diễn giải dựa trên baseline của environment và xu hướng qua nhiều iterations.

## 9. Advantage estimation và vai trò của GAE

PPO-Clip phụ thuộc trực tiếp vào advantage estimates. Advantage sai hoặc scale bất thường có thể làm policy update không ổn định ngay cả khi ratio/KL code đúng.

### 9.1. TD residual

Một-step temporal-difference residual:

$$
\delta_t=r_t+\gamma V(s_{t+1})-V(s_t).
$$

Với terminal state thật, bootstrap term cần được xử lý theo termination semantics. Với time-limit truncation, thường cần bootstrap từ final observation nếu environment định nghĩa đó là truncation chứ không phải terminal state.

### 9.2. Generalized Advantage Estimation

GAE kết hợp nhiều TD residuals:

$$
\hat A_t^{\mathrm{GAE}(\gamma,\lambda)}
=\sum_{l=0}^{T-t-1}
(\gamma\lambda)^l\delta_{t+l}.
$$

Tham số $\lambda$ điều khiển bias-variance trade-off:

- $\lambda$ gần 0: advantage gần one-step TD, variance thường thấp hơn nhưng phụ thuộc critic nhiều hơn.
- $\lambda$ gần 1: gần Monte Carlo return-baseline, giảm dependence vào bootstrap nhưng variance thường cao hơn.

### 9.3. Advantage normalization

Nhiều implementation chuẩn hóa advantages trong rollout/minibatch:

$$
\hat A'_t=
\frac{\hat A_t-\mu_A}{\sigma_A+\varepsilon_A}.
$$

Normalization giúp ổn định scale của policy loss. Nhưng cần ghi rõ chuẩn hóa theo toàn rollout hay từng minibatch; hai lựa chọn có thể tạo dynamics khác nhau. Không dùng normalization để che giấu reward/advantage bugs.

### 9.4. Giữ advantages cố định trong rollout update

Advantages thường được tính một lần từ rollout và giữ cố định qua các epochs. Nếu tính lại từ critic đang thay đổi trong từng minibatch, objective thay đổi theo cách khác với PPO recipe tiêu chuẩn và khó so sánh.

## 10. Tổng loss actor–critic

Một PPO training objective phổ biến kết hợp policy loss, value loss và entropy bonus:

$$
\mathcal L_{\mathrm{total}}=
\mathcal L_{\mathrm{policy}}
+c_v\mathcal L_{\mathrm{value}}
-c_e H(\pi_\theta).
$$

Trong đó policy loss là $-L^{\mathrm{CLIP}}$, value loss đo sai số value prediction so với return target, $H(\pi_\theta)$ là entropy bonus để hỗ trợ exploration, và $c_v,c_e$ là coefficients.

Vì optimizer minimization, entropy được trừ khỏi total loss để tối đa hóa entropy.

### 10.1. Value loss

Một dạng đơn giản:

$$
\mathcal L_{\mathrm{value}}=
\frac12\mathbb E_t[
(V_\psi(s_t)-\hat R_t)^2
].
$$

Một số PPO implementations dùng value clipping riêng. Value clipping giới hạn thay đổi value prediction so với old value; nó không giống policy ratio clipping và không thay thế KL monitoring.

### 10.2. Entropy coefficient

$c_e$ quá thấp có thể khiến exploration giảm nhanh; quá cao có thể làm policy tiếp tục ngẫu nhiên và không tận dụng reward signal. Có thể dùng coefficient cố định hoặc schedule, nhưng cần báo rõ và đánh giá cùng reward/success rate.

### 10.3. Shared và separate networks

Nếu actor và critic chia sẻ encoder, value loss có thể cập nhật shared parameters và gián tiếp thay đổi policy distribution. Nếu tách networks, policy KL phản ánh trực tiếp actor optimizer hơn. Khi shared trunk được dùng chung, đo KL sau toàn bộ total-loss update, không chỉ sau phần policy loss.

## 11. Rollout reuse, minibatches và mức độ off-policy

PPO thu thập rollout từ old policy rồi chạy nhiều epochs trên cùng dữ liệu. Probability ratio là importance correction cục bộ cho action đã lấy mẫu, nhưng rollout vẫn không thể được tái sử dụng tùy ý.

### 11.1. Số epochs

- Quá ít epochs: có thể chưa khai thác hết dữ liệu rollout.
- Quá nhiều epochs: policy mới có thể đi xa old policy, tăng KL và làm dữ liệu cũ kém phù hợp.

Số epochs cần được tune cùng learning rate, batch size, clip range và rollout size.

### 11.2. Minibatch size

Minibatch nhỏ tạo nhiều optimizer updates trong một epoch và metric KL noisy hơn. Minibatch lớn giảm số updates nhưng có thể thay đổi optimization dynamics và memory use.

### 11.3. Rollout size

Rollout lớn có thể giảm variance của policy/advantage estimates nhưng tăng thời gian giữa các lần policy mới tương tác với environment. Với environment non-stationary hoặc distributed actors, cần quản lý policy version của từng trajectory.

### 11.4. Old policy phải khớp rollout

Mọi action, old log-probability và old value phải được tính từ đúng policy version tạo ra action đó. Nếu rollout được thu thập bởi nhiều actors với policy versions khác nhau, phải lưu version/log-probs tương ứng hoặc đồng bộ actors trước khi collect.

### 11.5. Dữ liệu stale

Nếu rollout được tạo bởi policy cũ hơn snapshot mà training dùng làm $\pi_{\mathrm{old}}$, ratio và KL sẽ sai mốc. Đây là lỗi phổ biến trong distributed PPO; cần version tags và kiểm tra policy lag.

## 12. PyTorch: tính PPO clipped policy loss và diagnostics

Ví dụ sau giả định action là discrete và actor trả logits. Old log-probabilities được lưu trong rollout buffer trước khi policy update.

### 12.1. Hàm loss

~~~python
import torch
from torch.distributions import Categorical


def ppo_clipped_policy_loss(
    logits,
    actions,
    old_log_probs,
    advantages,
    clip_eps=0.2,
):
    dist = Categorical(logits=logits)
    new_log_probs = dist.log_prob(actions)
    log_ratio = new_log_probs - old_log_probs
    ratio = log_ratio.exp()

    unclipped = ratio * advantages
    clipped_ratio = ratio.clamp(1.0 - clip_eps, 1.0 + clip_eps)
    clipped = clipped_ratio * advantages

    # Maximize the clipped surrogate; optimizer minimizes its negative.
    policy_loss = -torch.minimum(unclipped, clipped).mean()

    clip_fraction = (
        (ratio - 1.0).abs() > clip_eps
    ).float().mean()

    # Non-negative sample estimator of KL(old || new).
    approx_kl = (ratio - 1.0 - log_ratio).mean()
    simple_kl = (old_log_probs - new_log_probs).mean()
    entropy = dist.entropy().mean()

    metrics = {
        "approx_kl": approx_kl.detach(),
        "simple_kl": simple_kl.detach(),
        "clip_fraction": clip_fraction.detach(),
        "entropy": entropy.detach(),
        "ratio_mean": ratio.detach().mean(),
        "ratio_min": ratio.detach().min(),
        "ratio_max": ratio.detach().max(),
    }
    return policy_loss, metrics
~~~

Hàm dùng ratio theo từng sampled action. Simple KL là estimator old-log-prob minus new-log-prob; nó có thể âm trên batch hữu hạn. Approximate KL dùng biểu thức $r-1-\log r$, không âm theo từng sample và có kỳ vọng là KL old-to-new dưới rollout sampling assumptions.

### 12.2. Tính KL chính xác cho categorical distributions

Nếu có cả old và new logits trên cùng states:

~~~python
def categorical_kl_old_to_new(old_logits, new_logits):
    old_log_probs = torch.log_softmax(old_logits, dim=-1)
    new_log_probs = torch.log_softmax(new_logits, dim=-1)
    old_probs = old_log_probs.exp()
    kl_per_state = (
        old_probs * (old_log_probs - new_log_probs)
    ).sum(dim=-1)
    return kl_per_state
~~~

Hàm trả KL cho từng state; lấy mean trên rollout states để có estimate theo empirical state distribution. Cần đảm bảo old logits thực sự được lưu từ policy snapshot và không bị gradient update.

### 12.3. Lưu old log-probabilities trong rollout

~~~python
@torch.no_grad()
def sample_action_and_log_prob(actor, observations):
    logits = actor(observations)
    dist = Categorical(logits=logits)
    actions = dist.sample()
    old_log_probs = dist.log_prob(actions)
    return actions, old_log_probs
~~~

Lưu old_log_probs cùng action, observation và policy version. Không tính lại bằng actor sau khi đã update weights.

## 13. PyTorch: minibatch update với target-KL early stopping

Ví dụ dưới đây giả định actor–critic trả về categorical logits và scalar values. Buffer đã có observations, actions, old log-probabilities, old values, advantages và return targets.

~~~python
import torch
from torch.nn.utils import clip_grad_norm_


def ppo_update(
    model,
    optimizer,
    observations,
    actions,
    old_log_probs,
    old_values,
    advantages,
    returns,
    clip_eps=0.2,
    value_coef=0.5,
    entropy_coef=0.01,
    max_grad_norm=0.5,
    epochs=10,
    minibatch_size=256,
    target_kl=0.02,
):
    n = observations.shape[0]
    stop_early = False
    history = []

    for epoch in range(epochs):
        permutation = torch.randperm(n, device=observations.device)

        for start in range(0, n, minibatch_size):
            indices = permutation[start:start + minibatch_size]
            obs_mb = observations[indices]
            act_mb = actions[indices]
            old_lp_mb = old_log_probs[indices]
            old_v_mb = old_values[indices]
            adv_mb = advantages[indices]
            ret_mb = returns[indices]

            logits, values = model(obs_mb)
            policy_loss, metrics = ppo_clipped_policy_loss(
                logits=logits,
                actions=act_mb,
                old_log_probs=old_lp_mb,
                advantages=adv_mb,
                clip_eps=clip_eps,
            )

            # Optional value clipping, separate from policy ratio clipping.
            value_clipped = old_v_mb + (values - old_v_mb).clamp(
                -clip_eps, clip_eps
            )
            value_error = (values - ret_mb).pow(2)
            clipped_value_error = (value_clipped - ret_mb).pow(2)
            value_loss = 0.5 * torch.maximum(
                value_error, clipped_value_error
            ).mean()

            # Recompute entropy with gradients for the entropy bonus.
            entropy = torch.distributions.Categorical(
                logits=logits
            ).entropy().mean()
            total_loss = (
                policy_loss
                + value_coef * value_loss
                - entropy_coef * entropy
            )

            optimizer.zero_grad(set_to_none=True)
            total_loss.backward()
            grad_norm = clip_grad_norm_(
                model.parameters(), max_grad_norm
            )
            optimizer.step()

            # Re-evaluate KL after the optimizer step that just occurred.
            with torch.no_grad():
                new_logits, _ = model(obs_mb)
                new_dist = torch.distributions.Categorical(
                    logits=new_logits
                )
                new_lp = new_dist.log_prob(act_mb)
                log_ratio = new_lp - old_lp_mb
                ratio = log_ratio.exp()
                post_step_kl = (
                    ratio - 1.0 - log_ratio
                ).mean()

            history.append({
                "epoch": epoch,
                "policy_loss": float(policy_loss.detach()),
                "value_loss": float(value_loss.detach()),
                "entropy": float(entropy.detach()),
                "pre_step_kl": float(metrics["approx_kl"]),
                "post_step_kl": float(post_step_kl),
                "clip_fraction": float(metrics["clip_fraction"]),
                "grad_norm": float(grad_norm),
            })

            if target_kl is not None and post_step_kl > target_kl:
                stop_early = True
                break

        if stop_early:
            break

    return history, stop_early
~~~

Đây là skeleton để minh họa thứ tự tính toán, không phải một PPO implementation hoàn chỉnh cho mọi environment. Cần bổ sung rollout collection, GAE/return computation, bootstrap handling, observation normalization, action transforms, logging và checkpointing. Ví dụ dùng cùng clip_eps cho value clipping chỉ để đơn giản; nhiều implementation dùng value clipping riêng hoặc không dùng.

### 13.1. Vì sao kiểm tra KL sau optimizer step?

Nếu chỉ kiểm tra KL trước step, có thể thấy KL nhỏ rồi optimizer step mới đẩy policy vượt target. Ví dụ đo post-step KL giúp phát hiện ngay sau update đã thực hiện. Update đó vẫn đã xảy ra; early stopping chỉ ngăn các updates tiếp theo. Nếu cần giới hạn chặt hơn, giảm learning rate hoặc dùng bước update nhỏ hơn.

### 13.2. Đo KL trên minibatch hay full rollout?

Minibatch KL rẻ và có thể phát hiện update lớn sớm, nhưng noisy. Full-rollout KL sau mỗi epoch ổn định hơn nhưng phát hiện muộn hơn và tốn forward pass. Một số hệ thống dùng minibatch check để early stop, rồi log full-rollout KL ở cuối epoch hoặc rollout update.

### 13.3. Continuous action policy

Với Gaussian actor, thay Categorical bằng Normal/Independent distribution. Tính joint log-probability bằng cách cộng log-probabilities trên action dimensions. Nếu action được squashed qua tanh, log-probability phải tính đúng change-of-variables correction; không lấy log-probability của Gaussian pre-squash như thể đó là density của action sau tanh.

## 14. Cách đọc tình huống policy update quá lớn

### 14.1. KL spike sau một minibatch

Kiểm tra:

- Learning rate và optimizer state.
- Advantage scale/normalization.
- Gradient norm trước khi clipping.
- Batch có outlier states hoặc extreme advantages không.
- Old log-probabilities có khớp rollout policy không.
- Log-probability có tính đúng action transform không.

Nếu chỉ một minibatch làm KL tăng vọt, xem distribution per-minibatch và sample-level ratios để xác định batch gây thay đổi.

### 14.2. KL tăng dần qua epochs

Policy đang dịch chuyển xa dần khỏi rollout policy khi dữ liệu được tái sử dụng. Có thể giảm số epochs, giảm learning rate, giảm clip range hoặc dừng sớm theo target KL. Thay đổi từng yếu tố trong ablation để xác định nguyên nhân.

### 14.3. Clip fraction cao kéo dài

Nhiều ratios nằm ngoài clip interval. Điều này có thể cho thấy learning rate/epochs quá lớn, nhưng cũng có thể do rollout cũ đã stale hoặc advantage distribution có outliers. Xem KL và reward cùng clip fraction trước khi quyết định.

### 14.4. KL thấp nhưng policy không cải thiện

Có thể update quá nhỏ, advantages gần zero, critic kém, reward signal yếu hoặc exploration không đủ. Tăng learning rate không phải phản ứng duy nhất; cần kiểm tra reward scale, advantage variance, entropy và task reward.

### 14.5. Reward giảm dù KL không lớn

Một KL trung bình nhỏ không bảo đảm không có state-specific regression. Kiểm tra per-state KL quantiles, action probabilities ở critical states, success/failure trajectories và evaluation seeds.

### 14.6. Entropy collapse

Entropy giảm nhanh, policy chọn một số actions gần như deterministic nhưng reward/success chưa tăng. Có thể do entropy coefficient thấp, policy update lớn, reward imbalance hoặc environment exploration khó. Kiểm tra action histogram và state coverage.

### 14.7. Value loss tăng và KL tăng cùng lúc

Có thể critic/actor shared trunk bị update quá mạnh, returns/GAE sai hoặc reward scale thay đổi. Thử tách actor/critic, giảm value coefficient, kiểm tra bootstrap masks và log KL sau total-loss step.

## 15. Các lỗi triển khai thường gặp

1. **Tính old log-probabilities sau khi update:** mốc ratio bị sai.
2. **Không lưu policy version:** distributed rollout có thể bị stale.
3. **Dùng action khác khi tính new log-probability:** ratio không còn so sánh cùng event.
4. **Lấy mean thay vì sum cho joint action log-probability:** sai density trong continuous action space.
5. **Bỏ tanh log-Jacobian correction:** log-probability của squashed Gaussian bị sai.
6. **Đảo dấu policy loss:** maximize/minimize objective không đúng.
7. **Bỏ dấu advantage khi diễn giải clipping:** hiểu sai nhánh minimum.
8. **Coi clip range là KL guarantee:** bỏ qua distribution changes trên states/actions không được sample.
9. **Dùng simple KL như metric luôn không âm:** estimator batch hữu hạn có thể âm.
10. **Tính KL theo hướng ngược nhưng ghi nhãn old-to-new:** sai semantics.
11. **Chỉ log KL trung bình:** có thể bỏ sót states có divergence lớn.
12. **Dừng trước update nhưng không đo sau update:** không phát hiện step vừa thực hiện vượt target.
13. **Dùng target KL như hằng số phổ quát:** bỏ qua environment và batch configuration.
14. **Quên shared critic updates có thể đổi actor:** KL chỉ đo sau policy loss nhưng bỏ sót value gradients.
15. **Tính lại advantages trong từng minibatch:** objective khác recipe PPO rollout-fixed.
16. **Không xử lý termination và truncation riêng:** GAE/bootstrap targets sai.
17. **Dùng clip fraction như gradient-zero fraction:** hai đại lượng không tương đương.
18. **Chỉ nhìn reward trung bình:** bỏ qua success rate, variance và failure modes.
19. **Tăng epochs để giảm variance:** có thể làm rollout stale và KL tăng.
20. **Dùng value clipping như policy clipping:** hai cơ chế áp dụng lên outputs khác nhau.

## 16. PPO-Clip, KL penalty và target-KL stopping

Ba cơ chế này có liên quan nhưng không giống nhau.

### 16.1. PPO-Clip

PPO-Clip dùng clipped surrogate objective:

$$
L^{\mathrm{CLIP}}=
\mathbb E[\min(rA,\operatorname{clip}(r,1-\epsilon,1+\epsilon)A)].
$$

Không cần tính KL để định nghĩa policy loss, nhưng có thể dùng KL như diagnostics/early-stopping criterion.

### 16.2. KL-penalty objective

Một biến thể PPO dùng penalty:

$$
L^{\mathrm{KL}}=
\mathbb E[rA]
-\beta D_{\mathrm{KL}}(\pi_{\mathrm{old}}\|\pi_{\mathrm{new}}).
$$

Với optimizer minimization, đổi dấu toàn objective tương ứng. Coefficient $\beta$ điều khiển mức phạt divergence. Một số implementations điều chỉnh $\beta$ theo KL đo được:

- KL lớn hơn mục tiêu: tăng penalty coefficient.
- KL nhỏ hơn mục tiêu đáng kể: giảm penalty coefficient.

KL-penalty thay đổi objective; target-KL early stopping chỉ quyết định dừng cập nhật khi metric vượt ngưỡng. PPO-Clip có thể kết hợp KL monitoring mà không cần thêm KL penalty.

### 16.3. Target-KL early stopping

Đây là điều kiện dừng cho phần policy optimization của rollout update. Nó không thay đổi clipped objective của từng minibatch. Cần log số epochs/minibatches thực tế đã chạy vì early stopping khiến compute mỗi rollout thay đổi.

### Bảng so sánh

| Cơ chế | Vai trò | Hạn chế |
| --- | --- | --- |
| Ratio clipping | Giới hạn surrogate incentive trên sampled actions | Không tạo hard KL bound |
| KL penalty | Phạt policy distribution divergence trong objective | Cần chọn/điều chỉnh $\beta$ |
| Target-KL stopping | Dừng thêm updates khi KL vượt ngưỡng | Phát hiện sau khi policy đã đổi; phụ thuộc estimator/batch |

## 17. Thiết kế thí nghiệm và logging

### 17.1. Cố định các yếu tố nền

Khi so sánh clip range hoặc KL target, cố định environment version, reward definition, observation/action preprocessing, rollout size, network architecture, optimizer và evaluation protocol. Nếu thay nhiều yếu tố cùng lúc, không thể xác định nguyên nhân tạo ra khác biệt.

### 17.2. Ablation nên có

1. PPO-Clip với KL logging nhưng không early stopping.
2. PPO-Clip + target-KL early stopping.
3. Các clip ranges khác nhau.
4. Các target-KL thresholds khác nhau.
5. Số epochs/minibatches khác nhau.
6. Learning rates khác nhau.
7. Nếu phù hợp, so sánh KL-penalty variant.

Không cần chạy mọi tổ hợp Cartesian nếu compute hạn chế. Bắt đầu bằng baseline và thay đổi một nhóm tham số có giả thuyết rõ.

### 17.3. Metrics cần lưu

| Nhóm | Metrics |
| --- | --- |
| Policy change | Approx KL, exact KL nếu có, ratio mean/min/max, clip fraction |
| Exploration | Entropy, action histogram |
| Return | Mean/median episode return, success rate, episode length |
| Critic | Value loss, explained variance, value prediction statistics |
| Optimization | Learning rate, gradient norm, update count, early-stop epoch |
| Stability | Reward variance, failure rate, KL percentiles, non-finite values |

### 17.4. Logging theo rollout iteration

Mỗi iteration nên lưu:

- Policy version dùng để collect rollout.
- Số environment steps và episodes.
- Số epochs/minibatches đã chạy.
- KL trước/sau update và lý do dừng.
- Clip fraction và ratio distribution.
- Entropy, value loss, explained variance.
- Reward metrics trên rollout và evaluation episodes riêng.
- Random seed, checkpoint và config.

### 17.5. Evaluation không dùng training rollout

Reward trên rollout có thể thay đổi do policy vừa thu thập dữ liệu vừa tối ưu. Cần evaluation episodes với policy deterministic/stochastic theo mục tiêu benchmark, seeds cố định hoặc nhiều seeds, không cập nhật gradient. Báo mean và variation, không chỉ best episode.

### 17.6. Kiểm tra significance và variance

RL thường có variance lớn theo seed. So sánh nhiều seeds; dùng paired seeds nếu environment/reset protocol cho phép. Báo mean, standard deviation hoặc confidence intervals. Một lần KL spike hoặc reward peak không đủ để kết luận một cấu hình tốt hơn.

## 18. Ví dụ số: đọc ratio và approximate KL

Giả sử một sampled action có:

$$
\log\pi_{\mathrm{old}}(a\mid s)=-1,61,
\qquad
\log\pi_{\mathrm{new}}(a\mid s)=-1,35.
$$

Khi đó:

$$
\ell=-1,35-(-1,61)=0,26,
\qquad r=e^{0,26}\approx1,297.
$$

Nếu clip range $\epsilon=0,2$, upper boundary là 1,2. Ratio 1,297 nằm ngoài upper boundary.

Với advantage $A=1,5$:

$$
rA\approx1,297\times1,5=1,946,
$$

$$
\operatorname{clip}(r,0,8,1,2)A
=1,2\times1,5=1,8.
$$

PPO-Clip chọn giá trị surrogate nhỏ hơn là 1,8.

Estimator KL không âm cho sample này:

$$
r-1-\log r
\approx1,297-1-0,26
=0,037.
$$

Simple estimator cho riêng sample là $-\ell=-0,26$, có thể âm. Không kết luận KL thật là âm từ một sample; cần lấy trung bình theo batch/state distribution hoặc tính exact KL từ distributions.

### Một batch minh họa

Giả sử 4 samples có ratios $[0,95;1,05;1,30;0,70]$ với $\epsilon=0,2$. Hai trong bốn ratios nằm ngoài interval $[0,8;1,2]$:

$$
\operatorname{clipfrac}=\frac24=0,5.
$$

Clip fraction là 50%. Điều đó cho biết nhiều ratios đã đi ra ngoài vùng clip; để biết mức divergence của distributions cần xem KL estimator và phân phối per-state.

## 19. Case study: PPO cho agent điều khiển robot mô phỏng

Giả sử agent điều khiển robot trong simulator để đi tới waypoint và tránh vật cản. Policy nhận observation liên tục và tạo action continuous qua Gaussian distribution. Critic dự đoán state value. Reward gồm tiến gần mục tiêu, va chạm và thời gian hoàn thành.

### 19.1. Dấu hiệu ban đầu

Một run có reward tăng trong vài iterations đầu rồi giảm mạnh. Log cho thấy:

- KL old-to-new tăng đột biến sau epoch thứ ba.
- Clip fraction tăng qua từng epoch.
- Entropy giảm nhanh.
- Success rate dao động mạnh giữa evaluation seeds.

Đây là dấu hiệu cần điều tra policy update quá lớn, nhưng chưa đủ để kết luận learning rate là nguyên nhân duy nhất.

### 19.2. Kiểm tra dữ liệu và ratio

Nhóm xác minh:

1. Old log-probabilities được lưu khi action được sample.
2. Continuous action log-probability đã cộng trên action dimensions.
3. Tanh-squash correction được áp dụng nếu action bị squashed.
4. Rollout buffer chứa đúng policy version.
5. Advantages/returns được tính với termination và truncation masks đúng.
6. Ratio được tính từ cùng action và observation.

Nếu một trong các bước này sai, KL và clip fraction có thể không phản ánh policy change thực.

### 19.3. Thử nghiệm có kiểm soát

Giữ nguyên environment, rollout size và network. So sánh:

- Baseline hiện tại.
- Learning rate actor giảm.
- Số epochs giảm.
- Target-KL early stopping.
- Clip range nhỏ hơn.

Mỗi cấu hình chạy nhiều seeds. Log KL sau mỗi minibatch, clip fraction, entropy, return và success rate.

### 19.4. Diễn giải

Nếu giảm actor LR làm KL spike biến mất và reward ổn định hơn, LR có thể là một yếu tố chính. Nếu early stopping ngăn các epochs cuối nhưng policy vẫn không cải thiện, có thể rollout data hoặc critic estimates chưa đủ tốt. Nếu exact Gaussian KL lớn trong khi sampled-action KL nhỏ, sample estimator có thể chưa đại diện tốt hoặc batch quá nhỏ.

### 19.5. Quyết định

Chọn cấu hình dựa trên success rate và return trên evaluation seeds, đồng thời kiểm tra KL/clip fraction không thường xuyên vượt mức đã đặt. Không chọn chỉ vì KL thấp nhất: một policy gần như không đổi cũng có KL rất thấp nhưng không học được task.

## 20. Bài tập tự luyện

### Bài A — Probability ratio

Old policy gán xác suất 0,15 cho action đã chọn; new policy gán 0,21. Tính ratio và phần trăm tăng tương đối.

### Bài B — Clipped objective

Với $\epsilon=0,2$, tính objective sample $\min(rA,\operatorname{clip}(r,0,8,1,2)A)$ cho:

1. $A=2,r=1,4$.
2. $A=-3,r=0,6$.
3. $A=1,r=1,1$.

### Bài C — KL estimator

Một sample có log-ratio $\ell=0,2$. Tính $r$ và estimator $r-1-\ell$. Vì sao estimator simple $-\ell$ có thể âm?

### Bài D — Clip fraction

Với $\epsilon=0,1$, batch ratios là $[0,92;1,05;1,12;0,85;1,00]$. Tính clip fraction.

### Bài E — Early stopping

Target KL là 0,015. Approximate KL sau ba minibatches lần lượt là 0,004; 0,009; 0,021. Nêu thời điểm dừng và giới hạn của quyết định này.

### Bài F — Chẩn đoán

Reward giảm, KL tăng mạnh, clip fraction cao và entropy giảm nhanh. Nêu ít nhất bốn yếu tố cần kiểm tra trước khi chỉ giảm learning rate.

### Bài G — KL thấp nhưng không học

Một run có KL gần 0, clip fraction gần 0 và reward không đổi. Nêu các khả năng và một kế hoạch kiểm tra.

### Đáp án tự đối chiếu

**A.** $r=0,21/0,15=1,4$. Xác suất tăng tương đối $(0,21-0,15)/0,15=0,4$, tức 40%; tăng 6 percentage points theo thang xác suất.

**B.** (1) Clipped ratio 1,2; hai terms là 2,8 và 2,4, chọn 2,4. (2) Clipped ratio 0,8; hai terms là -1,8 và -2,4, chọn -2,4. (3) Ratio nằm trong khoảng nên objective là 1,1.

**C.** $r=e^{0,2}\approx1,2214$; estimator $1,2214-1-0,2\approx0,0214$. Simple estimator $-\ell=-0,2$ âm vì sample finite có noise; kỳ vọng dưới old policy mới bằng KL old-to-new.

**D.** Khoảng hợp lệ là $[0,9;1,1]$. Hai ratios 1,12 và 0,85 nằm ngoài khoảng; clip fraction $2/5=0,4$ hay 40%.

**E.** Dừng sau minibatch thứ ba vì KL 0,021 vượt 0,015. Minibatch thứ ba đã tạo ra policy change vượt target; early stopping chỉ ngăn các minibatches sau, không undo update đó.

**F.** Kiểm tra old log-probs/policy version, advantage scale và GAE masks, action log-probability/transform correction, actor LR/optimizer state, gradient norm, số epochs, reward scaling và shared critic updates.

**G.** Có thể LR quá nhỏ, advantages gần zero, reward signal yếu, critic/value baseline sai, entropy/exploration không phù hợp hoặc ratio/KL bị tính sai. Kiểm tra action/old log-prob alignment, advantage mean/std, gradients, reward/returns, entropy/action histogram và policy version; sau đó thay một yếu tố mỗi lần.

## 21. Checklist triển khai PPO-Clip và KL monitoring

- [ ] Cố định old policy snapshot trước rollout.
- [ ] Lưu action, observation, old log-probability và policy version.
- [ ] Tính joint log-probability đúng cho discrete/continuous actions.
- [ ] Áp dụng đúng log-density correction cho squashed continuous actions.
- [ ] Tính GAE/returns với termination và truncation masks đúng.
- [ ] Giữ old log-probabilities và advantages cố định trong rollout update.
- [ ] Tính ratio bằng exp(new_log_prob − old_log_prob).
- [ ] Dùng đúng clipped surrogate và dấu policy loss.
- [ ] Theo dõi approximate KL old-to-new và ghi rõ estimator.
- [ ] Nếu có thể, kiểm tra exact categorical/Gaussian KL trên rollout states.
- [ ] Theo dõi clip fraction, ratio distribution, entropy, reward và value metrics.
- [ ] Đặt target-KL theo environment/implementation và validation runs.
- [ ] Kiểm tra KL sau optimizer step nếu cần phát hiện overshoot.
- [ ] Dừng các policy updates còn lại khi KL vượt target.
- [ ] Nếu actor/critic shared trunk, đo KL sau mọi update có thể đổi policy.
- [ ] Log epochs/minibatches thực tế và lý do early stopping.
- [ ] Chạy nhiều seeds và evaluation episodes độc lập.
- [ ] Ablate clip range, target KL, learning rate và số epochs có kiểm soát.
- [ ] Kiểm tra failure modes, action histograms và KL percentiles.
- [ ] Lưu config, policy version, rollout metadata, checkpoints và metrics.

**Kết luận:** PPO-Clip sử dụng probability ratio giữa policy mới và policy cũ để xây dựng clipped surrogate objective, hạn chế incentive cho những thay đổi quá lớn trên các state-action samples đã thu thập. Ratio clipping không tạo hard bound cho KL divergence của toàn policy, vì vậy cần theo dõi approximate/exact KL cùng clip fraction, entropy, reward và critic metrics. Target-KL early stopping giúp ngăn các optimizer updates tiếp theo khi policy đã đi quá xa rollout policy, nhưng không hoàn tác update vừa gây vượt ngưỡng. Trong **AI_DEEP_LEARNING**, PPO cần được đánh giá qua nhiều seeds, evaluation episodes độc lập và ablation có kiểm soát; KL thấp chỉ có ý nghĩa khi policy vẫn cải thiện mục tiêu reward.
