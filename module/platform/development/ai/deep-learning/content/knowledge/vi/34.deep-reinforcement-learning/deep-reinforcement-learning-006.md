# Actor-critic và các ý tưởng cốt lõi của tối ưu chính sách

Trong module **AI_DEEP_LEARNING**, học tăng cường sâu (Deep Reinforcement Learning — Deep RL) dùng mạng nơ-ron để biểu diễn chính sách và/hoặc hàm giá trị trong môi trường tương tác. Tác nhân quan sát trạng thái, chọn hành động, nhận phần thưởng và chuyển sang trạng thái tiếp theo. Mục tiêu là học cách chọn hành động để tối đa hóa tổng phần thưởng dài hạn.

**Policy optimization** tối ưu trực tiếp tham số của chính sách. **Actor-critic** kết hợp hai thành phần: actor biểu diễn chính sách chọn hành động; critic ước lượng giá trị trạng thái hoặc hành động để cung cấp tín hiệu học cho actor. Critic giúp giảm phương sai của policy gradient và hỗ trợ ước lượng advantage, nhờ đó việc tối ưu chính sách thường ổn định và hiệu quả mẫu hơn so với dùng return thô.

Bài học thuộc chương **Học tăng cường sâu** trình bày policy gradient, REINFORCE, value baseline, temporal-difference learning, advantage estimation, generalized advantage estimation (GAE), entropy regularization, on-policy và off-policy actor-critic. PPO được dùng làm ví dụ chính cho policy optimization hiện đại: lưu log-probability của hành động cũ, tính importance ratio và giới hạn cập nhật bằng clipped surrogate objective. Các ví dụ PyTorch minh họa actor-critic cho action rời rạc, GAE với phân biệt termination/truncation và một PPO update cơ bản. Phần cuối so sánh A2C/A3C, DDPG, TD3, SAC và đề xuất quy trình đánh giá thực nghiệm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả bài toán Markov decision process và return.
2. Phân biệt policy-based, value-based và actor-critic methods.
3. Giải thích stochastic policy và policy parameterization.
4. Viết policy gradient objective và REINFORCE estimator.
5. Giải thích vì sao state-dependent baseline giảm phương sai.
6. Phân biệt actor, critic, state value và action value.
7. Tính temporal-difference error và n-step return.
8. Giải thích advantage function và vai trò của nó trong actor update.
9. Suy ra GAE và hiểu trade-off bias–variance.
10. Xây dựng actor loss, critic loss và entropy bonus.
11. Phân biệt on-policy với off-policy learning.
12. Mô tả A2C, A3C và PPO.
13. Giải thích importance ratio, clipping và KL monitoring trong PPO.
14. Xử lý action distributions cho discrete và continuous control.
15. Phân biệt terminal transitions với time-limit truncations khi bootstrap.
16. Triển khai actor-critic và GAE bằng PyTorch.
17. Xây dựng PPO update từ rollout đã thu thập.
18. Nhận diện các lỗi thường gặp như critic collapse, entropy collapse và reward scale issues.
19. So sánh actor-critic với DDPG, TD3 và SAC ở mức khái niệm.
20. Thiết kế benchmark với nhiều seeds, sample budgets và evaluation protocols.

## 2. Bài toán học tăng cường

Một môi trường tương tác thường được mô tả bằng Markov decision process (MDP):

\[
(\mathcal S,\mathcal A,P,R,\gamma),
\]

trong đó:
- \(\mathcal S\): không gian trạng thái.
- \(\mathcal A\): không gian hành động.
- \(P(s'|s,a)\): dynamics chuyển trạng thái.
- \(R(s,a)\): reward function.
- \(\gamma\in[0,1)\): discount factor.

Tại thời điểm t, agent nhận state s_t, chọn action a_t theo policy, nhận reward r_t và quan sát s_{t+1}.

### 2.1. Return

Return chiết khấu từ thời điểm t:

\[
G_t=\sum_{k=0}^{\infty}\gamma^k r_{t+k}.
\]

Gamma nhỏ nhấn mạnh reward gần; gamma gần 1 xem trọng reward dài hạn hơn. Với episode hữu hạn, tổng được dừng khi episode kết thúc.

### 2.2. Mục tiêu tối ưu chính sách

Một stochastic policy có dạng:

\[
\pi_\theta(a|s),
\]

trong đó theta là tham số mạng nơ-ron. Mục tiêu:

\[
J(\theta)=
\mathbb E_{\tau\sim\pi_\theta}
\left[
\sum_{t=0}^{T}\gamma^t r_t
\right].
\]

Trajectory tau bao gồm chuỗi states, actions và rewards sinh ra khi tương tác với môi trường. Policy optimization tìm theta làm tăng expected return.

### 2.3. Vì sao stochastic policy?

Policy stochastic gán xác suất cho nhiều hành động. Nó hỗ trợ exploration và cho phép tính gradient thông qua log-probability. Với continuous control, policy thường là phân phối Gaussian hoặc một phân phối được biến đổi để giới hạn action range.

## 3. Ba họ phương pháp: policy-based, value-based và actor-critic

**Value-based methods** học giá trị hành động như Q(s,a), sau đó chọn hành động có giá trị cao. DQN là ví dụ nổi bật cho action rời rạc.

**Policy-based methods** học trực tiếp policy parameters. REINFORCE và các policy gradient methods thuộc nhóm này.

**Actor-critic methods** kết hợp cả hai:
- Actor: policy \(\pi_\theta(a|s)\).
- Critic: value estimator, thường là \(V_\phi(s)\) hoặc \(Q_\phi(s,a)\).

Critic đánh giá chất lượng trạng thái/hành động để tạo learning signal cho actor. Actor thay đổi policy để tăng xác suất các hành động có advantage dương và giảm xác suất các hành động có advantage âm.

### 3.1. Tại sao không chỉ dùng critic?

Một value function tốt có thể hỗ trợ chọn action, nhưng với action liên tục hoặc policy có cấu trúc phức tạp, tối ưu trực tiếp policy thường thuận tiện hơn. Actor cung cấp phân phối hành động rõ ràng để sampling hoặc điều khiển.

### 3.2. Tại sao không chỉ dùng actor?

Policy gradient dùng return thô có phương sai cao. Critic cung cấp baseline/value estimates để tạo advantage, thường làm gradient ít nhiễu hơn và giúp học nhanh hơn.

## 4. Policy gradient và REINFORCE

Policy gradient theorem cho một dạng biểu diễn gradient:

\[
\nabla_\theta J(\theta)
=
\mathbb E_{s\sim d^\pi,a\sim\pi_\theta}
\left[
\nabla_\theta\log\pi_\theta(a|s)
Q^\pi(s,a)
\right],
\]

với \(d^\pi\) là state visitation distribution tương ứng policy và \(Q^\pi\) là action-value function. Cách định nghĩa discount/normalization của state distribution có thể khác giữa các tài liệu.

REINFORCE thay Q bằng return sample G_t:

\[
\widehat{\nabla_\theta J}
=
\sum_t
\nabla_\theta\log\pi_\theta(a_t|s_t)G_t.
\]

Đây là Monte Carlo policy gradient estimator.

### 4.1. Diễn giải

Nếu return cao, gradient tăng log-probability của hành động đã chọn. Nếu return thấp, gradient làm giảm log-probability tương đối của hành động đó. Vì return phụ thuộc nhiều yếu tố ngẫu nhiên trong trajectory, estimator có thể có phương sai lớn.

### 4.2. REINFORCE objective trong code

Vì optimizer thường minimize loss, actor loss đổi dấu:

\[
\mathcal L_{actor}
=
-\mathbb E_t[
\log\pi_\theta(a_t|s_t)G_t
].
\]

Return phải được tính đúng theo episode boundary và discount factor. Với continuing tasks, cần xác định rollout horizon và bootstrap policy/value nếu dùng truncated trajectories.

## 5. Baseline và variance reduction

Ta có thể trừ một baseline b(s_t) khỏi return:

\[
\nabla_\theta J
=
\mathbb E[
\nabla_\theta\log\pi_\theta(a_t|s_t)
(G_t-b(s_t))
].
\]

Nếu baseline chỉ phụ thuộc state, không phụ thuộc action được sampling, kỳ vọng policy gradient không đổi theo điều kiện thông thường. Baseline giúp giảm phương sai bằng cách đo return tương đối so với kỳ vọng tại state đó.

### 5.1. Vì sao state baseline không làm bias policy gradient?

Với mỗi state:

\[
\mathbb E_{a\sim\pi_\theta}
[
\nabla_\theta\log\pi_\theta(a|s)b(s)
]
=
b(s)\nabla_\theta
\sum_a\pi_\theta(a|s)=0.
\]

Do đó, baseline state-dependent có thể được trừ mà không đổi kỳ vọng gradient chính xác.

### 5.2. Baseline tốt

Một baseline gần với expected return tại state có thể giảm variance. Critic thường học \(V^\pi(s)\), tạo advantage:

\[
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s).
\]

Nếu critic sai, advantage estimate có thể nhiễu hoặc biased khi dùng bootstrapping; nhưng baseline state-only vẫn không tự tạo bias trong policy gradient Monte Carlo chỉ vì nó được ước lượng không hoàn hảo, miễn cách dùng không phụ thuộc action theo cách phá điều kiện trên.

## 6. Actor và critic

Actor biểu diễn policy:

\[
\pi_\theta(a|s).
\]

Critic state-value biểu diễn:

\[
V_\phi(s)\approx
\mathbb E_\pi[G_t|s_t=s].
\]

Một critic khác có thể học action-value:

\[
Q_\phi(s,a)\approx
\mathbb E_\pi[G_t|s_t=s,a_t=a].
\]

Actor và critic có thể dùng:
- Hai mạng riêng.
- Một shared encoder và hai output heads.
- Shared layers một phần, tách riêng phần còn lại.

### 6.1. Shared encoder

Shared encoder tiết kiệm compute và học representation chung. Tuy nhiên, actor và critic có thể tạo gradient cạnh tranh. Nếu critic loss lớn hơn nhiều, encoder có thể bị critic chi phối.

### 6.2. Separate networks

Mạng riêng tăng số parameters và compute nhưng giúp điều chỉnh learning rates, architectures và gradient flow độc lập. Với các bài toán khó, lựa chọn này có thể ổn định hơn.

### 6.3. Critic không chọn hành động thay actor

Trong actor-critic, critic đánh giá state/action. Actor vẫn là thành phần tạo policy. Đừng nhầm value prediction với policy logits hoặc action distribution.

## 7. Value function và Bellman equation

State value dưới policy pi:

\[
V^\pi(s)=
\mathbb E_\pi[
r_t+\gamma V^\pi(s_{t+1})|s_t=s
].
\]

Đây là Bellman expectation equation cho state value.

Action value:

\[
Q^\pi(s,a)=
\mathbb E[
r_t+\gamma Q^\pi(s_{t+1},a_{t+1})
|s_t=s,a_t=a
].
\]

Critic học xấp xỉ các giá trị này từ transitions thu được khi tương tác với môi trường.

### 7.1. Bootstrap target

Một one-step TD target:

\[
y_t=r_t+\gamma V_\phi(s_{t+1})
\]

nếu transition không kết thúc terminal state. Với terminal transition, không bootstrap qua terminal state.

### 7.2. Critic regression

Critic thường tối ưu squared error:

\[
\mathcal L_V(\phi)
=
\mathbb E_t[
(V_\phi(s_t)-\hat V_t)^2
].
\]

Target \(\hat V_t\) có thể là Monte Carlo return, n-step return hoặc GAE return target. Mỗi lựa chọn có trade-off bias/variance.

## 8. Temporal-difference error

TD error một bước:

\[
\delta_t=
r_t+\gamma V_\phi(s_{t+1})-V_\phi(s_t),
\]

với bootstrap term được nhân mask phù hợp khi episode kết thúc thật sự.

TD error đo chênh lệch giữa value prediction hiện tại và một target một bước có bootstrap. Nó có thể được dùng để cập nhật critic và xây advantage estimate.

### 8.1. TD(0)

Một TD(0) update cho value tabular:

\[
V(s_t)\leftarrow V(s_t)+
\alpha\delta_t.
\]

Với neural critic, ta tối ưu loss regression theo TD target thay vì cập nhật trực tiếp một ô state.

### 8.2. Bias và variance

TD bootstrap dựa vào critic hiện tại nên có thể bias nếu critic sai, nhưng thường giảm variance so với chờ full Monte Carlo return. Monte Carlo return ít bootstrap bias hơn nhưng có variance cao hơn.

## 9. Advantage function

Advantage đo một hành động tốt hơn hay kém hơn mức trung bình của policy tại state:

\[
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s).
\]

- Advantage dương: action tốt hơn expected value của state.
- Advantage âm: action kém hơn baseline.
- Advantage gần 0: action gần mức kỳ vọng.

### 9.1. Dùng advantage trong actor loss

\[
\mathcal L_{actor}
=
-\mathbb E_t[
\log\pi_\theta(a_t|s_t)\hat A_t
].
\]

Trong implementation, advantage thường được detach khỏi computation graph của actor loss. Critic có objective riêng để học value targets.

### 9.2. Advantage normalization

Có thể chuẩn hóa advantages trong rollout:

\[
\hat A'=
\frac{\hat A-\operatorname{mean}(\hat A)}
{\operatorname{std}(\hat A)+\epsilon}.
\]

Điều này giúp scale gradient ổn định hơn trong nhiều PPO implementations. Nó thay đổi scale và finite-sample weighting của minibatch objective, nên phải dùng nhất quán và kiểm tra theo thuật toán.

## 10. N-step return

N-step target dùng một chuỗi N rewards rồi bootstrap từ state cuối:

\[
G_t^{(N)}
=
\sum_{k=0}^{N-1}\gamma^k r_{t+k}
+\gamma^N V(s_{t+N}).
\]

Nếu episode kết thúc terminal trước N steps, bỏ bootstrap qua terminal state và dừng tổng tại boundary.

### 10.1. N nhỏ

N nhỏ bootstrap sớm, thường giảm variance nhưng phụ thuộc độ chính xác critic.

### 10.2. N lớn

N lớn dùng nhiều reward thực tế hơn, giảm mức bootstrap nhưng có thể tăng variance và yêu cầu rollout dài.

### 10.3. N-step trong actor-critic

N-step return có thể làm target cho critic hoặc tạo advantage bằng cách trừ V(s_t). A2C thường dùng rollout nhiều steps và bootstrap value ở cuối rollout.

## 11. Generalized Advantage Estimation (GAE)

GAE kết hợp TD errors qua nhiều bước theo trọng số suy giảm:

\[
\hat A_t^{GAE(\gamma,\lambda)}
=
\sum_{l=0}^{\infty}
(\gamma\lambda)^l\delta_{t+l}.
\]

Lambda trong [0,1] điều khiển bias–variance trade-off:
- Lambda=0 gần TD(0).
- Lambda gần 1 tiến gần advantage Monte Carlo trong episode hữu hạn, với các điều kiện bootstrap/boundary phù hợp.

### 11.1. GAE recursion

Có thể tính ngược:

\[
\hat A_t=
\delta_t+\gamma\lambda
(1-d_t)\hat A_{t+1},
\]

trong đó d_t đánh dấu episode boundary cho recursion. Cần tách mask bootstrap terminal với mask dừng recursion khi bị truncation.

### 11.2. Returns cho critic

Một target thường dùng:

\[
\hat R_t=\hat A_t+V_\phi(s_t).
\]

Critic được train để khớp \(\hat R_t\), còn actor dùng \(\hat A_t\).

### 11.3. GAE không phải ground truth

GAE là estimator dựa trên rewards và critic predictions. Lambda và gamma ảnh hưởng bias/variance. Critic kém có thể làm advantage targets kém chất lượng.

## 12. Entropy regularization và exploration

Entropy của policy đo độ phân tán/xáo trộn của action distribution:

\[
\mathcal H(\pi(\cdot|s))
=
-\mathbb E_{a\sim\pi}
[\log\pi(a|s)].
\]

Một objective có entropy bonus:

\[
J_{reg}(\theta)
=
J(\theta)+
\beta\mathbb E_s[\mathcal H(\pi_\theta(\cdot|s))].
\]

Trong loss minimize, entropy thường được trừ:

\[
\mathcal L=
\mathcal L_{actor}
+c_V\mathcal L_V
-\beta\mathcal H.
\]

### 12.1. Tác dụng

Entropy bonus khuyến khích policy duy trì exploration, tránh trở nên deterministic quá sớm. Nó đặc biệt hữu ích khi reward thưa hoặc exploration khó.

### 12.2. Hệ số entropy

- Quá nhỏ: policy có thể collapse sớm vào vài hành động.
- Quá lớn: policy quá ngẫu nhiên, khó khai thác reward đã học.
- Có thể decay hoặc tune entropy coefficient theo task.

### 12.3. Entropy không thay thế reward design

Entropy giúp exploration nhưng không sửa reward sai, environment bug hoặc action distribution không phù hợp.

## 13. On-policy và off-policy actor-critic

**On-policy** dùng dữ liệu thu được từ policy hiện tại hoặc policy gần hiện tại. Ví dụ A2C và PPO. Khi policy thay đổi đáng kể, dữ liệu cũ không còn đúng phân phối để dùng tùy ý.

**Off-policy** có thể học từ transitions do behavior policy khác tạo ra, thường lưu trong replay buffer. Ví dụ DDPG, TD3 và SAC.

### 13.1. On-policy advantages

- Objective và data policy tương đối rõ ràng.
- Ít phụ thuộc replay distribution cũ.
- PPO có thể reuse rollout trong một số epochs có giới hạn.

Hạn chế là cần thu thập dữ liệu mới thường xuyên, sample efficiency có thể thấp hơn các off-policy methods.

### 13.2. Off-policy advantages

- Reuse experience qua replay buffer.
- Có thể hiệu quả mẫu hơn.
- Phù hợp nhiều continuous-control tasks.

Hạn chế:
- Distribution mismatch giữa behavior và target policy.
- Cần target networks, importance corrections hoặc entropy mechanisms tùy thuật toán.
- Replay buffer có thể lưu dữ liệu lỗi thời hoặc lệch phân phối.

### 13.3. Importance sampling

Với action lấy từ behavior policy mu và muốn đánh giá target policy pi, ratio:

\[
\rho_t=
\frac{\pi(a_t|s_t)}
{\mu(a_t|s_t)}.
\]

Ratio có thể có variance lớn nếu hai policies khác nhau nhiều. PPO dùng ratio giữa new và old policy trên rollout on-policy, nhưng clipping để hạn chế surrogate update.

## 14. Advantage Actor-Critic: A2C và A3C

A2C (Advantage Actor-Critic) dùng rollout từ nhiều môi trường song song, tính n-step/GAE advantages rồi cập nhật đồng bộ.

A3C (Asynchronous Advantage Actor-Critic) dùng nhiều workers tương tác độc lập và cập nhật shared parameters bất đồng bộ.

### 14.1. A2C workflow

1. Đồng bộ actor parameters tới vector environments.
2. Thu thập rollout N steps.
3. Bootstrap value ở state cuối.
4. Tính returns/advantages.
5. Tính policy loss, value loss và entropy.
6. Backpropagate và update.
7. Lặp lại với policy mới.

### 14.2. A3C workflow

Workers có thể tương tác độc lập, tính gradients cục bộ và cập nhật parameters chung. Các gradients có thể được tính từ weights đã cũ hơn so với global weights tại thời điểm update.

### 14.3. So sánh

| Thuật toán | Thu thập dữ liệu | Update | Đặc điểm |
|---|---|---|---|
| A2C | Nhiều environments song song | Đồng bộ | Dễ vectorize và tái lập |
| A3C | Nhiều workers độc lập | Bất đồng bộ | Có thể giảm tương quan trajectories |
| PPO | Rollout từ policy hiện tại | Nhiều minibatch epochs | Clipped policy update |

## 15. Proximal Policy Optimization (PPO)

PPO là on-policy actor-critic method. Nó dùng rollout từ policy cũ, sau đó tối ưu policy mới trong một số epochs nhưng hạn chế thay đổi quá mạnh bằng clipped surrogate objective.

Importance ratio:

\[
r_t(\theta)=
\frac{\pi_\theta(a_t|s_t)}
{\pi_{\theta_{old}}(a_t|s_t)}
=
\exp(
\log\pi_\theta(a_t|s_t)
-\log\pi_{\theta_{old}}(a_t|s_t)
).
\]

Clipped objective dạng maximize:

\[
L^{CLIP}(\theta)=
\mathbb E_t
\left[
\min
\left(
r_t(\theta)\hat A_t,
\operatorname{clip}(r_t(\theta),1-\epsilon,1+\epsilon)\hat A_t
\right)
\right].
\]

Trong code minimize negative objective.

### 15.1. Vì sao clip?

Nếu advantage dương, tăng probability action có lợi; nếu ratio tăng vượt vùng clip, surrogate không tiếp tục thưởng cho tăng probability quá mạnh. Với advantage âm, clipping tương tự giới hạn hướng cập nhật có lợi giả tạo do ratio thay đổi quá lớn.

### 15.2. Clip không phải hard constraint

PPO clipping không bảo đảm policy mới nằm trong một trust region chính xác hoặc KL divergence luôn dưới ngưỡng. Nó là surrogate objective nhằm hạn chế incentive cho updates quá lớn. Cần theo dõi approximate KL và có thể early-stop khi KL vượt target.

### 15.3. Rollout reuse

PPO dùng cùng rollout qua nhiều minibatch epochs. Nếu quá nhiều epochs hoặc learning rate quá lớn, policy mới có thể lệch xa old policy và dữ liệu trở nên stale. Cần giới hạn số epochs và theo dõi KL.

### 15.4. Liên hệ với Trust Region Policy Optimization (TRPO)

TRPO giới hạn policy update bằng một ràng buộc KL gần dạng:

\[
\mathbb E_{s\sim d^{\pi_{old}}}
\left[D_{KL}(\pi_{old}(\cdot|s)\|\pi_{new}(\cdot|s))\right]
\leq \delta.
\]

Ý tưởng là tối ưu surrogate objective trong khi giữ policy mới đủ gần policy cũ. TRPO thường dùng natural-gradient approximation, conjugate-gradient solver và line search, nên implementation phức tạp hơn. PPO thay ràng buộc tối ưu có kiểm soát bằng clipped surrogate objective dễ triển khai hơn; clipping không tạo cùng một bảo đảm toán học với hard KL constraint. Có thể xem approximate KL trong PPO là diagnostics để phát hiện update quá lớn, không phải bằng chứng rằng trust-region constraint luôn được thỏa.

## 16. PPO critic loss và value clipping

Critic dự đoán V_phi(s). Target thường là return target từ GAE:

\[
\hat R_t=\hat A_t+V_{old}(s_t).
\]

Value loss cơ bản:

\[
\mathcal L_V=
\frac12
\mathbb E_t[
(V_\phi(s_t)-\hat R_t)^2
].
\]

Một số PPO implementations dùng value clipping quanh old value:

\[
V_{clip}=
V_{old}+
\operatorname{clip}(V_\phi-V_{old},-\epsilon_V,\epsilon_V).
\]

Sau đó chọn loss theo implementation cụ thể, ví dụ maximum giữa unclipped và clipped squared errors. Value clipping không phải bắt buộc trong mọi PPO implementation.

### 16.1. Critic coefficient

Tổng loss thường có:

\[
\mathcal L=
\mathcal L_{policy}
+c_V\mathcal L_V
-c_H\mathcal H.
\]

C_V cân bằng critic learning với actor update; c_H điều khiển entropy regularization. Nếu critic loss scale quá lớn, shared encoder có thể bị critic gradients chi phối.

### 16.2. Value target scale

Reward scale và return scale ảnh hưởng critic optimization. Reward normalization hoặc value normalization có thể giúp trong một số tasks, nhưng phải xử lý nhất quán giữa training và evaluation.

## 17. Policy distributions cho action rời rạc

Với action space rời rạc có K actions, actor thường xuất logits:

\[
z_\theta(s)\in\mathbb R^K.
\]

Categorical policy:

\[
\pi_\theta(a=k|s)
=
\operatorname{softmax}(z_\theta(s))_k.
\]

Trong PyTorch, có thể dùng Categorical(logits=logits), lấy sample action, log_prob và entropy.

### 17.1. Không argmax khi thu thập rollout PPO

Nếu luôn chọn argmax, policy trở thành deterministic trong rollout, làm thay đổi sampling distribution và exploration. PPO thường sample từ policy distribution trong training. Evaluation có thể dùng deterministic action nếu protocol yêu cầu, nhưng phải báo rõ.

### 17.2. Action masks

Một số environments có actions không hợp lệ ở từng state. Khi đó cần mask logits trước khi tạo distribution, ví dụ đặt logits của invalid actions thành giá trị rất âm. Mask phải bảo đảm mỗi state có ít nhất một action hợp lệ.

## 18. Policy distributions cho action liên tục

Với continuous actions, actor thường dự đoán mean và log standard deviation của Gaussian:

\[
\pi_\theta(a|s)=
\mathcal N(\mu_\theta(s),\operatorname{diag}(\sigma_\theta^2)).
\]

Có thể dùng state-dependent hoặc global log_std tùy kiến trúc.

### 18.1. Log probability

Với Gaussian độc lập theo dimensions, log_prob của action vector là tổng log densities trên các dimensions. Cần dùng đúng shape/reduction khi tính PPO ratio.

### 18.2. Action bounds và tanh squashing

Nếu environment yêu cầu action trong [-1,1], có thể lấy u từ Gaussian rồi dùng a=tanh(u). Log probability của action sau biến đổi cần hiệu chỉnh Jacobian:

\[
\log\pi(a|s)
=
\log\mathcal N(u;\mu,\sigma)
-\sum_j\log(1-\tanh^2(u_j)+\epsilon).
\]

Nếu chỉ clamp Gaussian samples mà không điều chỉnh log probability, policy density và gradient estimator có thể không còn nhất quán.

### 18.3. Action scaling

Nếu action bounds là [low, high], có thể scale tanh output về range tương ứng. Lưu ý log probability cần tính theo biến đổi đầy đủ nếu dùng likelihood của action đã scale.

## 19. Termination và truncation trong rollout

Environment có thể báo:
- terminated: episode kết thúc do trạng thái terminal theo task.
- truncated: episode dừng do time limit hoặc giới hạn bên ngoài.

Hai trường hợp này ảnh hưởng bootstrap khác nhau.

### 19.1. True termination

Khi transition đi tới terminal state, không bootstrap value qua terminal:

\[
\delta_t=r_t-V(s_t)
\]

theo dạng target một bước, nếu không có terminal continuation.

### 19.2. Time-limit truncation

Nếu episode dừng vì time limit nhưng state cuối không terminal theo MDP, thường vẫn bootstrap từ final observation:

\[
\delta_t=
r_t+\gamma V(s_{final})-V(s_t).
\]

Tuy nhiên, GAE recursion không được nối sang episode mới đã reset. Vì vậy cần hai masks:
- Bootstrap mask: tắt chỉ với true termination.
- Recursion/episode-continuation mask: tắt khi terminated hoặc truncated.

### 19.3. Vector environments

Một số vector environments tự động reset và trả observation của episode mới ngay sau done. Với truncation, bootstrap phải dùng final_observation của episode vừa kết thúc, không dùng observation reset. Nếu dùng nhầm, critic target bị nối qua hai episode khác nhau.

## 20. PyTorch: actor-critic cho action rời rạc

Ví dụ dùng shared MLP encoder, categorical actor và scalar value critic.

```python
import torch
import torch.nn as nn
from torch.distributions import Categorical

class ActorCritic(nn.Module):
    def __init__(self, obs_dim, num_actions, hidden_dim=128):
        super().__init__()

        self.encoder = nn.Sequential(
            nn.Linear(obs_dim, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.Tanh(),
        )
        self.policy_head = nn.Linear(hidden_dim, num_actions)
        self.value_head = nn.Linear(hidden_dim, 1)

    def forward(self, observations):
        features = self.encoder(observations)
        logits = self.policy_head(features)
        values = self.value_head(features).squeeze(-1)
        return logits, values

    def act(self, observations):
        logits, values = self(observations)
        distribution = Categorical(logits=logits)
        actions = distribution.sample()
        log_probs = distribution.log_prob(actions)
        entropy = distribution.entropy()
        return actions, log_probs, entropy, values

    def evaluate_actions(self, observations, actions):
        logits, values = self(observations)
        distribution = Categorical(logits=logits)
        log_probs = distribution.log_prob(actions)
        entropy = distribution.entropy()
        return log_probs, entropy, values
```

Mạng nhận observations dạng tensor (B, obs_dim). Với ảnh, thay encoder bằng CNN/ViT và giữ policy/value heads. Với action liên tục, thay Categorical bằng Gaussian distribution phù hợp.

## 21. PyTorch: tính GAE có xử lý episode boundaries

Hàm sau giả định rollout tensors có shape (T,N): T timesteps và N environments. terminated đánh dấu true terminal; episode_ends đánh dấu terminated hoặc truncated. next_values[t] phải là V của observation kế tiếp đúng với transition, bao gồm final observation ở truncation.

```python
def compute_gae(
    rewards,
    values,
    next_values,
    terminated,
    episode_ends,
    gamma=0.99,
    gae_lambda=0.95,
):
    advantages = torch.zeros_like(rewards)
    gae = torch.zeros_like(rewards[0])

    for t in reversed(range(rewards.shape[0])):
        bootstrap_mask = 1.0 - terminated[t].float()
        continuation_mask = 1.0 - episode_ends[t].float()

        delta = (
            rewards[t]
            + gamma * next_values[t] * bootstrap_mask
            - values[t]
        )

        gae = (
            delta
            + gamma * gae_lambda * continuation_mask * gae
        )
        advantages[t] = gae

    returns = advantages + values
    return advantages, returns
```

Ở true termination, bootstrap mask bằng 0. Ở truncation, bootstrap mask bằng 1 nhưng continuation mask bằng 0. Khi vector environment auto-reset, caller phải tính next_values từ final observation trước khi nó bị thay bằng reset observation.

### 21.1. Tạo next_values đúng

Khi rollout thu thập transitions, có thể đánh giá critic trên next observation của từng transition. Với truncation, thay next observation bằng final observation từ info dictionary nếu environment cung cấp. Cần đọc đúng API/version của environment wrapper đang dùng.

## 22. PyTorch: PPO clipped objective

Hàm dưới đây nhận minibatch đã flatten từ rollout. old_log_probs, advantages, returns và old_values được lưu khi rollout được thu thập/tính toán và không được gradient cập nhật ngược về policy cũ.

```python
def ppo_loss(
    model,
    observations,
    actions,
    old_log_probs,
    advantages,
    returns,
    old_values,
    clip_coef=0.2,
    value_clip_coef=None,
    value_coef=0.5,
    entropy_coef=0.01,
):
    new_log_probs, entropy, new_values = model.evaluate_actions(
        observations,
        actions,
    )

    log_ratio = new_log_probs - old_log_probs
    ratio = log_ratio.exp()

    unclipped = ratio * advantages
    clipped = torch.clamp(
        ratio,
        1.0 - clip_coef,
        1.0 + clip_coef,
    ) * advantages

    policy_loss = -torch.minimum(unclipped, clipped).mean()
    if value_clip_coef is None:
        value_loss = 0.5 * (new_values - returns).pow(2).mean()
    else:
        clipped_values = old_values + torch.clamp(
            new_values - old_values,
            -value_clip_coef,
            value_clip_coef,
        )
        value_error = (new_values - returns).pow(2)
        clipped_value_error = (clipped_values - returns).pow(2)
        value_loss = 0.5 * torch.maximum(
            value_error,
            clipped_value_error,
        ).mean()
    entropy_mean = entropy.mean()

    total_loss = (
        policy_loss
        + value_coef * value_loss
        - entropy_coef * entropy_mean
    )

    approx_kl = ((ratio - 1.0) - log_ratio).mean()
    clip_fraction = (
        (torch.abs(ratio - 1.0) > clip_coef)
        .float()
        .mean()
    )

    metrics = {
        "policy_loss": policy_loss.detach(),
        "value_loss": value_loss.detach(),
        "entropy": entropy_mean.detach(),
        "approx_kl": approx_kl.detach(),
        "clip_fraction": clip_fraction.detach(),
    }
    return total_loss, metrics
```

Value clipping là tùy chọn: khi value_clip_coef=None, critic dùng squared-error loss cơ bản; khi có hệ số, prediction mới được giới hạn quanh old value và loss lấy maximum giữa hai squared errors. Hệ số value clip có thể khác policy clip coefficient. Approximate KL và clip fraction là diagnostics, không phải bảo đảm tuyệt đối về policy distance.

## 23. PPO training update

Sau khi thu thập rollout, flatten T×N transitions, chuẩn hóa advantages và lặp qua minibatches trong một số epochs.

```python
def ppo_update(
    model,
    optimizer,
    batch,
    epochs=4,
    minibatch_size=256,
    clip_coef=0.2,
    value_clip_coef=None,
    value_coef=0.5,
    entropy_coef=0.01,
    max_grad_norm=0.5,
    target_kl=None,
):
    observations = batch["observations"]
    actions = batch["actions"]
    old_log_probs = batch["old_log_probs"].detach()
    advantages = batch["advantages"].detach()
    returns = batch["returns"].detach()
    old_values = batch["old_values"].detach()

    advantages = (
        (advantages - advantages.mean())
        / (advantages.std(unbiased=False) + 1e-8)
    )

    size = observations.shape[0]
    metrics_history = []

    for epoch in range(epochs):
        permutation = torch.randperm(size, device=observations.device)
        stop_early = False

        for start in range(0, size, minibatch_size):
            indices = permutation[start:start + minibatch_size]

            loss, metrics = ppo_loss(
                model,
                observations[indices],
                actions[indices],
                old_log_probs[indices],
                advantages[indices],
                returns[indices],
                old_values[indices],
                clip_coef=clip_coef,
                value_clip_coef=value_clip_coef,
                value_coef=value_coef,
                entropy_coef=entropy_coef,
            )

            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(
                model.parameters(),
                max_grad_norm,
            )
            optimizer.step()

            metrics_history.append(metrics)

            if target_kl is not None:
                if metrics["approx_kl"].item() > target_kl:
                    stop_early = True
                    break

        if stop_early:
            break

    return metrics_history
```

Đây là phần update, không phải toàn bộ RL training script. Cần có rollout collector, environment reset/step adapter, tính next_values và GAE, lưu old log probabilities, rồi mới gọi ppo_update. Mỗi rollout phải được thu thập bởi policy snapshot tương ứng với old_log_probs.

## 24. Rollout collection và dữ liệu cần lưu

Một PPO rollout thường lưu cho mỗi transition:
- Observation.
- Action đã sample.
- Reward.
- terminated và truncated.
- Old log probability.
- Old value prediction.
- Next value hoặc next observation để bootstrap.
- Action mask/condition nếu policy cần.

### 24.1. Không tính lại old log-prob bằng policy mới

Old log-probs phải được lưu lúc action được sample. Nếu tính lại bằng actor sau khi đã update, importance ratio không còn so sánh policy mới với behavior policy cũ.

### 24.2. Rollout horizon

Horizon quá ngắn có thể làm critic bootstrap nhiều và tăng bias nếu critic chưa tốt. Horizon dài tốn memory và có thể làm update chậm. Chọn theo environment, reward delay và compute budget.

### 24.3. Parallel environments

N environments song song có thể tăng throughput và giảm tương quan giữa samples. Tuy nhiên, cần phân biệt transitions từ nhiều environments với batch độc lập hoàn toàn; episodes vẫn có temporal correlation.

## 25. Off-policy actor-critic: DDPG, TD3 và SAC

PPO/A2C thường on-policy. Với continuous control, nhiều thuật toán actor-critic off-policy dùng replay buffer.

### 25.1. DDPG

Deep Deterministic Policy Gradient dùng deterministic actor:

\[
a=\mu_\theta(s),
\]

và critic Q(s,a). Actor được cập nhật theo gradient của critic theo action; critic học Bellman target. DDPG dùng target networks và replay buffer.

### 25.2. TD3

Twin Delayed DDPG cải thiện DDPG bằng:
- Hai critics và target dùng giá trị nhỏ hơn để giảm overestimation.
- Delayed policy updates.
- Target policy smoothing.

TD3 phù hợp nhiều continuous-control tasks nhưng cần tuning noise, target update và replay.

### 25.3. SAC

Soft Actor-Critic tối ưu reward cộng entropy của policy. Nó thường dùng stochastic actor, twin Q critics và entropy temperature. Entropy giúp duy trì exploration và SAC có sample reuse qua replay buffer.

### 25.4. So sánh nhanh

| Thuật toán | Policy | Data | Ý tưởng nổi bật |
|---|---|---|---|
| A2C | Stochastic | On-policy | Advantage actor-critic đồng bộ |
| PPO | Stochastic | On-policy | Clipped policy objective |
| DDPG | Deterministic | Off-policy | Deterministic policy gradient |
| TD3 | Deterministic | Off-policy | Twin critics và delayed updates |
| SAC | Stochastic | Off-policy | Maximum-entropy RL |

Không có thuật toán tốt nhất cho mọi environment. Chọn theo action space, sample budget, reward structure và độ ổn định mong muốn.

## 26. Các yếu tố ảnh hưởng ổn định training

Actor-critic có nhiều thành phần tương tác; một cấu hình không phù hợp có thể làm policy sụp hoặc critic diverge.

### 26.1. Learning rates

Actor và critic có thể dùng learning rates khác nhau. Critic học target value; actor tối ưu policy. Nếu actor quá nhanh, critic không theo kịp policy distribution mới. Nếu critic quá chậm, advantage estimates kém chất lượng.

### 26.2. Reward scale

Reward scale ảnh hưởng value target, critic loss và advantage magnitude. Reward clipping/normalization có thể giúp nhưng làm thay đổi objective nếu không cẩn thận. Ghi rõ mọi reward transforms.

### 26.3. Gradient clipping

Gradient norm clipping có thể giảm các update quá lớn do reward spikes hoặc value errors. Nó không sửa target sai hoặc network architecture không phù hợp.

### 26.4. Entropy collapse

Entropy giảm quá nhanh có thể làm exploration suy yếu. Theo dõi policy entropy, action distribution và success rate; không chỉ theo dõi policy loss.

### 26.5. Critic overfitting hoặc divergence

Critic có thể fit rollout targets quá mức, bootstrap sai hoặc diverge do learning rate cao. Theo dõi value loss, explained variance, predicted values và returns.

### 26.6. Advantage scale

Advantage scale thay đổi qua tasks và training stages. Normalize có thể giúp PPO, nhưng nếu advantages rất lớn do reward outliers, cần tìm nguyên nhân ở reward, termination và critic targets.

## 27. Đánh giá actor-critic agents

Training return dao động mạnh trong RL. Một evaluation protocol tốt cần nhiều episodes và seeds.

### 27.1. Evaluation episodes

Đánh giá trên episodes độc lập với training environments. Báo mean return, median, standard deviation và success rate khi có định nghĩa success.

### 27.2. Deterministic hay stochastic evaluation

Với stochastic policy, evaluation có thể:
- Sample actions để đo expected behavior.
- Dùng mode/argmax hoặc mean action để đo deterministic performance.

Chọn theo cách agent được triển khai và báo rõ. Không so deterministic score của model này với stochastic score của model khác mà không chú thích.

### 27.3. Sample efficiency

Vẽ return theo environment steps hoặc frames, không chỉ theo epochs. Hai thuật toán có thể có số epochs giống nhau nhưng số interactions khác nhau.

### 27.4. Compute efficiency

Báo wall-clock time, environment throughput, GPU/CPU usage và number of updates. Với simulator nặng, environment stepping có thể chiếm phần lớn chi phí.

### 27.5. Uncertainty

Chạy nhiều random seeds. Báo mean và confidence interval; có thể dùng median/interquartile range khi return distributions lệch mạnh. Không chỉ chọn seed tốt nhất.

## 28. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Policy không cải thiện | Log-prob/action mismatch hoặc advantage sai | Kiểm tra stored actions và old log_probs |
| Entropy giảm về gần 0 sớm | Entropy coefficient thấp hoặc reward shortcut | Theo dõi entropy và action histogram |
| Critic loss tăng liên tục | Bootstrap target sai hoặc learning rate cao | Kiểm tra rewards, masks và value scale |
| PPO KL quá lớn | Quá nhiều epochs hoặc learning rate cao | Early stop theo target KL |
| Clip fraction gần 1 | Policy update quá mạnh hoặc ratio lệch | Giảm LR/epochs, kiểm tra old log_probs |
| Return dao động lớn | High variance, exploration hoặc environment stochastic | Chạy nhiều seeds và nhiều eval episodes |
| Value target sai ở truncation | Bootstrap từ reset observation | Dùng final observation cho time-limit truncation |
| GAE nối qua hai episodes | Không dừng recursion tại episode boundary | Tách bootstrap mask và continuation mask |
| Continuous actions saturate | Tanh/log_std hoặc scaling không phù hợp | Kiểm tra action histogram và log-prob correction |
| Critic chi phối shared encoder | Value loss scale lớn | So gradient norms hoặc dùng networks riêng |
| Off-policy critic overestimates | Q target bias | Dùng twin critics/target smoothing như TD3 |
| Training tốt nhưng evaluation kém | Overfitting environment hoặc evaluation protocol khác | Kiểm tra seed, action mode và domain shift |

## 29. Ví dụ thực hành: lựa chọn thuật toán theo bài toán

### 29.1. Discrete navigation

Một agent điều hướng trong lưới có 5 actions. Actor dùng Categorical distribution; critic dự đoán V(s). A2C hoặc PPO là baseline hợp lý. Theo dõi success rate, episode length và entropy.

### 29.2. Continuous robot control

Một robot cần điều khiển torque liên tục. Có thể thử PPO với Gaussian policy nếu cần on-policy baseline; TD3 hoặc SAC nếu cần replay-based sample reuse. Action scaling, safety bounds và simulator fidelity rất quan trọng.

### 29.3. Reward thưa

Nếu reward chỉ xuất hiện khi hoàn thành mục tiêu, entropy và exploration strategy rất quan trọng. Có thể cần reward shaping có kiểm soát, curriculum hoặc exploration methods bổ sung. Critic không thể tạo tín hiệu học hữu ích nếu dữ liệu không chứa bất kỳ thông tin reward nào.

### 29.4. So sánh thực nghiệm

Dùng cùng environment versions, observation/action normalization, reward definitions và evaluation seeds. Báo return theo environment steps và compute budget; không so sánh chỉ theo số epochs.

## 30. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Return

Cho gamma=0.9 và rewards [1, 2, 3] trong một episode kết thúc sau reward thứ ba. Tính return từ đầu episode.

<details>
<summary>Đáp án bài 1</summary>

G_0 = 1 + 0.9×2 + 0.9²×3 = 1 + 1.8 + 2.43 = 5.23.

</details>

### Bài 2 — Advantage

Tại state s, Q(s,a)=8 và V(s)=6. Tính advantage và diễn giải.

<details>
<summary>Đáp án bài 2</summary>

A(s,a)=Q−V=2. Hành động có expected return cao hơn baseline của state 2 đơn vị.

</details>

### Bài 3 — TD error

Cho reward=1, gamma=0.9, V(s_t)=2 và V(s_{t+1})=3, transition không terminal. Tính TD error.

<details>
<summary>Đáp án bài 3</summary>

Delta=1+0.9×3−2=1.7.

</details>

### Bài 4 — PPO ratio

Old log probability là −1.2, new log probability là −1.0. Tính ratio xấp xỉ.

<details>
<summary>Đáp án bài 4</summary>

r=exp(−1.0−(−1.2))=exp(0.2), xấp xỉ 1.221.

</details>

### Bài 5 — PPO clipping

Cho ratio=1.4, epsilon=0.2 và advantage=2. Tính hai surrogate terms và clipped objective contribution.

<details>
<summary>Đáp án bài 5</summary>

Unclipped=1.4×2=2.8. Clipped ratio=1.2 nên clipped term=1.2×2=2.4. PPO lấy min nên contribution=2.4 cho objective maximize.

</details>

### Bài 6 — Entropy

Nếu entropy policy giảm nhanh về gần 0 trong khi success rate còn thấp, điều đó có thể báo hiệu điều gì?

<details>
<summary>Đáp án bài 6</summary>

Policy có thể trở nên gần deterministic quá sớm và exploration suy giảm. Cần kiểm tra entropy coefficient, action distribution, reward và exploration quality.

</details>

### Bài 7 — GAE

Lambda=0 trong GAE tương ứng với loại estimator nào?

<details>
<summary>Đáp án bài 7</summary>

GAE chỉ còn TD error một bước, tương ứng TD(0)-style advantage estimate.

</details>

### Bài 8 — Termination và truncation

Một episode bị dừng vì time limit nhưng state cuối không terminal theo MDP. Có bootstrap value không? GAE recursion có nối sang episode reset tiếp theo không?

<details>
<summary>Đáp án bài 8</summary>

Có thể bootstrap từ final observation vì transition chưa terminal theo MDP. Nhưng GAE recursion phải dừng ở episode boundary và không nối sang episode mới đã reset.

</details>

### Bài 9 — On-policy và off-policy

Vì sao PPO không thể dùng replay buffer cũ tùy ý như SAC?

<details>
<summary>Đáp án bài 9</summary>

PPO là on-policy và clipped ratio được định nghĩa giữa policy mới với behavior policy đã tạo rollout. Replay data cũ có thể lệch policy distribution đáng kể; clipping không tự sửa mọi distribution mismatch. SAC được thiết kế off-policy với replay buffer và cơ chế cập nhật tương ứng.

</details>

### Bài 10 — Thiết kế benchmark

Thiết kế benchmark so PPO và SAC trên một continuous-control task. Nêu các yếu tố cần giữ cố định và metric cần báo.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Dùng cùng environment version, observation/action preprocessing, reward definition, training/evaluation splits hoặc seeds, và compute budget được báo rõ. Vì PPO on-policy và SAC off-policy, so sánh theo environment steps cùng wall-clock/compute, không chỉ epochs. Báo mean/median return, success rate, learning curve, confidence intervals qua seeds, sample efficiency, throughput, memory và action constraints. Mỗi thuật toán được tune bằng validation protocol công bằng, test seeds giữ độc lập.

</details>

## 31. Checklist trước khi huấn luyện actor-critic

- [ ] Đã định nghĩa MDP, reward, discount factor và episode boundaries.
- [ ] Đã chọn stochastic/deterministic policy phù hợp action space.
- [ ] Đã xác định actor và critic outputs.
- [ ] Đã chọn shared hay separate encoders.
- [ ] Đã xác định value targets và advantage estimator.
- [ ] Đã chọn gamma, GAE lambda và rollout horizon.
- [ ] Đã lưu old log probabilities khi thu thập PPO rollout.
- [ ] Đã kiểm tra PPO ratio, clip fraction và approximate KL.
- [ ] Đã chọn entropy coefficient và theo dõi entropy.
- [ ] Đã phân biệt terminated với truncated.
- [ ] Đã bootstrap truncation từ final observation khi phù hợp.
- [ ] Đã dừng GAE recursion tại mọi episode boundary.
- [ ] Đã kiểm tra action distribution, bounds và log-probability.
- [ ] Đã theo dõi critic loss, value predictions và explained variance.
- [ ] Đã kiểm tra reward scaling và observation normalization.
- [ ] Đã đánh giá bằng nhiều episodes và random seeds.
- [ ] Đã báo sample efficiency theo environment steps.
- [ ] Đã ghi wall-clock, throughput và compute budget.
- [ ] Đã giữ evaluation seeds độc lập với training/tuning.
- [ ] Đã lưu model, optimizer, environment config và training logs.

## 32. Ghi nhớ cốt lõi

Actor-critic kết hợp actor học chính sách với critic ước lượng giá trị để tạo tín hiệu advantage. Policy gradient tăng xác suất các hành động có advantage dương và giảm xác suất các hành động có advantage âm. Critic có thể giảm phương sai thông qua baseline, TD learning, n-step targets và GAE; lambda điều khiển trade-off bias–variance của advantage estimates.

PPO là ví dụ on-policy quan trọng: thu thập rollout bằng old policy, lưu old log-probs, tính GAE, rồi tối ưu clipped surrogate objective qua minibatches. Entropy bonus hỗ trợ exploration; critic loss và approximate KL cần được theo dõi. Clipping hạn chế incentive cho policy update quá lớn nhưng không phải hard trust-region guarantee.

Trong triển khai, xử lý đúng action distribution và episode boundaries là thiết yếu. Terminated thường tắt bootstrap, còn time-limit truncated có thể cần bootstrap từ final observation; GAE recursion vẫn phải dừng tại episode boundary. Với **AI_DEEP_LEARNING**, hãy đánh giá actor-critic bằng learning curves, returns, success rate, sample efficiency, uncertainty qua seeds và compute cost. PPO/A2C phù hợp on-policy settings; DDPG/TD3/SAC cung cấp các lựa chọn off-policy, đặc biệt cho continuous control. Chọn thuật toán theo action space, dữ liệu tương tác, reward structure và protocol thực nghiệm.
