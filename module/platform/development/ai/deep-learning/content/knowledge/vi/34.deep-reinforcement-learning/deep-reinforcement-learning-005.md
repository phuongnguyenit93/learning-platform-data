# Policy gradient và ước lượng lợi ích của hành động

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả policy gradient và mục tiêu tối đa hóa expected return của policy.
2. Dẫn giải REINFORCE từ log-derivative trick và triển khai Monte Carlo policy gradient.
3. Giải thích vì sao baseline không phụ thuộc action có thể giảm variance mà không làm lệch policy gradient.
4. Phân biệt return, state value, action value và advantage.
5. Mô tả actor-critic, vai trò của critic và các nguồn sai số khi ước lượng advantage.
6. Dẫn xuất TD residual và Generalized Advantage Estimation (GAE).
7. Xử lý đúng terminal states, time-limit truncation và bootstrap value.
8. Triển khai policy gradient/actor-critic bằng PyTorch cho action space rời rạc.
9. Đánh giá độ ổn định qua nhiều seeds, reward curves, policy entropy và value errors.

Bài thuộc chương **Học tăng cường sâu** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Trong deep reinforcement learning, policy thường được biểu diễn bằng mạng nơ-ron. Policy gradient cung cấp cách tối ưu trực tiếp tham số policy theo expected return; advantage estimation giúp xác định hành động nào tốt hơn mức kỳ vọng tại trạng thái đó, đồng thời kiểm soát variance của gradient.

> **Ý chính:** Policy gradient cập nhật policy theo hướng tăng xác suất của hành động có return/advantage tốt. REINFORCE dùng return Monte Carlo và không cần critic nhưng có variance cao. Actor-critic học thêm state-value function để tạo baseline và ước lượng advantage; GAE kết hợp nhiều TD residual để điều chỉnh trade-off bias–variance.

## 1. Bài toán tối ưu policy

Một môi trường reinforcement learning có thể mô tả bằng Markov decision process (MDP):

\[
(\mathcal S,\mathcal A,P,r,\gamma),
\]

trong đó \(\mathcal S\) là state space, \(\mathcal A\) là action space, \(P(s'\mid s,a)\) là transition dynamics, \(r(s,a)\) là reward và \(\gamma\in[0,1)\) là discount factor.

Policy tham số hóa bởi mạng nơ-ron:

\[
\pi_\theta(a\mid s).
\]

Policy có thể là phân phối xác suất trên discrete actions hoặc phân phối liên tục trên vector actions.

Mục tiêu episodic thường là tối đa hóa expected discounted return:

\[
\boxed{
J(\theta)=
\mathbb E_{\tau\sim\pi_\theta}
\left[\sum_{t=0}^{T-1}\gamma^t r_t\right].
}
\]

Trajectory \(\tau=(s_0,a_0,r_0,\ldots,s_T)\) được sinh bởi policy và dynamics của môi trường. Với continuing tasks, return có thể được định nghĩa theo discounted infinite horizon hoặc average reward; estimator cần khớp với objective được chọn.

### 1.1. Value functions

State-value function:

\[
V^\pi(s)=
\mathbb E_\pi\left[
\sum_{k=0}^{\infty}\gamma^k r_{t+k}
\mid s_t=s
\right].
\]

Action-value function:

\[
Q^\pi(s,a)=
\mathbb E_\pi\left[
\sum_{k=0}^{\infty}\gamma^k r_{t+k}
\mid s_t=s,a_t=a
\right].
\]

Advantage function:

\[
\boxed{A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s).}
\]

Advantage đo giá trị tương đối của việc chọn action \(a\) so với hành động trung bình mà policy có thể chọn tại state \(s\). Nếu advantage dương, action có expected return cao hơn baseline \(V^\pi(s)\); nếu âm, thấp hơn baseline.

## 2. Từ log-derivative trick đến policy gradient

Xét xác suất một trajectory dưới policy:

\[
p_\theta(\tau)=
p(s_0)\prod_{t=0}^{T-1}
\pi_\theta(a_t\mid s_t)
P(s_{t+1}\mid s_t,a_t).
\]

Giả sử dynamics và initial-state distribution không phụ thuộc trực tiếp vào \(\theta\). Khi đó:

\[
\nabla_\theta\log p_\theta(\tau)
=\sum_{t=0}^{T-1}
\nabla_\theta\log\pi_\theta(a_t\mid s_t).
\]

Với objective \(J(\theta)=\mathbb E_{\tau\sim p_\theta}[R(\tau)]\), log-derivative trick cho:

\[
\begin{aligned}
\nabla_\theta J(\theta)
&=\nabla_\theta\int p_\theta(\tau)R(\tau)d\tau\\
&=\int p_\theta(\tau)R(\tau)
\nabla_\theta\log p_\theta(\tau)d\tau\\
&=\mathbb E_{\tau\sim\pi_\theta}
\left[
R(\tau)\sum_t
\nabla_\theta\log\pi_\theta(a_t\mid s_t)
\right].
\end{aligned}
\]

Với discounted episodic objective, sau khi loại các reward trước thời điểm \(t\), dạng reward-to-go chính xác có trọng số discount:

\[
\boxed{
\nabla_\theta J(\theta)=
\mathbb E\left[
\sum_t\gamma^t
\nabla_\theta\log\pi_\theta(a_t\mid s_t)G_t
\right],
}
\]

trong đó:

\[
G_t=\sum_{k=t}^{T-1}\gamma^{k-t}r_k.
\]

Một số thuật toán trình bày policy gradient dưới discounted state-visitation distribution; khi đó discount weighting được gộp vào cách lấy mẫu trạng thái. Cần ghi rõ convention khi triển khai và so sánh.

## 3. REINFORCE

REINFORCE là Monte Carlo policy-gradient algorithm:

1. Chạy policy để thu thập một hoặc nhiều trajectories.
2. Tính reward-to-go \(G_t\) cho từng timestep.
3. Tính log probability của action đã chọn.
4. Tăng log probability của action có return tốt.
5. Cập nhật policy bằng gradient descent trên negative objective.

Với discounted episodic objective, loss có thể viết:

\[
\boxed{
\mathcal L_{\mathrm{PG}}(\theta)=
-\frac{1}{B}\sum_{t=0}^{B-1}
\gamma^t\log\pi_\theta(a_t\mid s_t)\hat G_t.
}
\]

Ở đây \(B\) là số transitions được đưa vào update. Trong thực hành, một số implementation dùng discounted state-visitation sampling hoặc average-over-rollout convention và không đặt thêm \(\gamma^t\) tường minh. Không trộn các convention khi đối chiếu công thức và code.

### 3.1. Ưu điểm và hạn chế

Ưu điểm:

- Công thức đơn giản.
- Không cần học critic/value function.
- Return Monte Carlo không cần bootstrap từ value estimate.

Hạn chế:

- Return có variance cao, đặc biệt với delayed rewards và episode dài.
- Chỉ cập nhật sau khi có return/episode segment.
- Reward scale lớn có thể làm gradient không ổn định.
- Learning có thể dao động mạnh giữa seeds.

### 3.2. Reward-to-go giảm variance

Reward-to-go chỉ dùng rewards từ thời điểm action trở đi. Reward xảy ra trước \(a_t\) không do action hiện tại gây ra; phần đó có kỳ vọng score-gradient bằng zero khi điều kiện trên state phù hợp. Bỏ phần reward quá khứ thường giảm variance so với gán cùng total episode return cho mọi timestep.

## 4. Baseline giảm variance

Ta có thể trừ một baseline \(b(s_t)\) khỏi return:

\[
\boxed{
\nabla_\theta J(\theta)=
\mathbb E\left[
\sum_t\gamma^t
\nabla_\theta\log\pi_\theta(a_t\mid s_t)
(G_t-b(s_t))
\right].
}
\]

Vì baseline chỉ phụ thuộc state, không phụ thuộc action được lấy mẫu, kỳ vọng của phần gradient bị trừ bằng zero:

\[
\begin{aligned}
\mathbb E_{a\sim\pi_\theta(\cdot\mid s)}
[\nabla_\theta\log\pi_\theta(a\mid s)b(s)]
&=b(s)\sum_a\pi_\theta(a\mid s)
\nabla_\theta\log\pi_\theta(a\mid s)\\
&=b(s)\sum_a\nabla_\theta\pi_\theta(a\mid s)\\
&=b(s)\nabla_\theta 1=0.
\end{aligned}
\]

Do đó baseline không làm thay đổi kỳ vọng policy gradient, nhưng có thể giảm variance nếu tương quan tốt với return.

### 4.1. Vì sao không trừ baseline phụ thuộc action tùy ý?

Nếu baseline \(b(s,a)\) phụ thuộc action, chứng minh kỳ vọng bằng zero ở trên không còn đúng nói chung. Khi đó gradient có thể bị bias nếu không có hiệu chỉnh thích hợp.

### 4.2. State-value baseline

Lựa chọn phổ biến:

\[
b(s)=V_\phi(s).
\]

Critic \(V_\phi\) học dự đoán expected return từ state. Advantage estimate:

\[
\hat A_t=G_t-V_\phi(s_t).
\]

Critic tốt có thể loại bỏ biến thiên do state dễ/khó, để actor tập trung vào việc action được chọn tốt hơn hay kém hơn kỳ vọng tại state đó.

## 5. Actor-critic

Actor-critic dùng hai thành phần:

- **Actor:** policy \(\pi_\theta(a\mid s)\), chọn action.
- **Critic:** value function \(V_\phi(s)\) hoặc action-value \(Q_\phi(s,a)\), đánh giá state/action.

Actor cập nhật theo advantage, với kỳ vọng thường được hiểu dưới discounted state-visitation distribution:

\[
\nabla_\theta J(\theta)\approx
\mathbb E_{s\sim d^\pi_\gamma,\ a\sim\pi_\theta}
[
\nabla_\theta\log\pi_\theta(a_t\mid s_t)\hat A_t
].
\]

Critic học bằng regression đến target return hoặc TD target. Với Monte Carlo target:

\[
\mathcal L_V(\phi)=
\frac12\mathbb E[(V_\phi(s_t)-G_t)^2].
\]

Với one-step TD target:

\[
y_t=r_t+\gamma V_\phi(s_{t+1}),
\]

và critic loss:

\[
\mathcal L_V(\phi)=
\frac12\mathbb E[(V_\phi(s_t)-y_t)^2].
\]

Target của critic thường được detach khỏi gradient actor/critic target để tránh tối ưu ngược qua target ngoài ý muốn.

### 5.1. Bias và variance trong actor-critic

Critic là một ước lượng. Nếu \(V_\phi\) chưa chính xác, advantage có thể bias. Tuy vậy, bootstrap từ critic thường giảm variance và cho phép cập nhật thường xuyên hơn Monte Carlo.

Trade-off:

- Monte Carlo return: ít phụ thuộc value approximation nhưng variance cao.
- TD/bootstrapped target: variance thấp hơn nhưng có bias do critic estimate.
- GAE: kết hợp nhiều TD residual với hệ số \(\lambda\) để điều chỉnh trade-off.

## 6. TD residual và advantage một bước

TD residual (TD error) một bước:

\[
\boxed{
\delta_t=r_t+\gamma V_\phi(s_{t+1})-V_\phi(s_t).
}
\]

Với terminal state thật, không bootstrap qua terminal:

\[
\delta_t=r_t-V_\phi(s_t).
\]

Nếu value function chính xác, kỳ vọng của TD residual có liên hệ với advantage. Trong thực tế, \(\delta_t\) là estimator một bước, phụ thuộc độ chính xác của critic và cách xử lý episode boundaries.

### 6.1. K-step advantage

Cộng nhiều TD residual:

\[
\hat A_t^{(K)}
=\sum_{l=0}^{K-1}\gamma^l\delta_{t+l}.
\]

K nhỏ dựa nhiều vào bootstrap; K lớn đưa thêm reward thực tế vào estimate. Với terminal-aware masks và value estimates phù hợp, tổng residual liên hệ với return n-step trừ state value hiện tại.

## 7. Generalized Advantage Estimation (GAE)

GAE kết hợp TD residual theo tổng có trọng số giảm dần:

\[
\boxed{
\hat A_t^{\mathrm{GAE}(\gamma,\lambda)}
=\sum_{l=0}^{\infty}
(\gamma\lambda)^l\delta_{t+l}.
}
\]

Trong episode hữu hạn, tổng dừng ở boundary hợp lệ. \(\lambda\in[0,1]\) điều chỉnh mức kết hợp:

- \(\lambda=0\): chỉ dùng TD residual một bước.
- \(\lambda\) gần 1: dùng nhiều residual hơn, gần Monte Carlo advantage khi trajectory kết thúc terminal và value bootstrap phù hợp.

### 7.1. Dạng truy hồi

GAE có thể tính ngược từ cuối rollout:

\[
\boxed{
\hat A_t=\delta_t+
\gamma\lambda m_t\hat A_{t+1},
}
\]

trong đó \(m_t=0\) nếu trajectory kết thúc tại bước \(t\), và bằng 1 nếu còn tiếp diễn trong cùng trajectory.

### 7.2. Bias–variance trade-off

| \(\lambda\) | Đặc điểm | Rủi ro |
|---:|---|---|
| 0 | TD(0), phụ thuộc bootstrap value | Bias cao nếu critic sai |
| Trung gian | Kết hợp reward thực và bootstrap | Cần tune trên validation |
| Gần 1 | Dựa nhiều vào rewards đã quan sát | Variance cao hơn |

GAE không bảo đảm advantage chính xác. Đây là estimator hữu ích khi rollout đủ dài và value critic được huấn luyện ổn định.

## 8. Terminal state và time-limit truncation

Hai loại episode boundary cần phân biệt:

- **Terminated:** MDP kết thúc thật, không còn future reward theo task.
- **Truncated:** rollout dừng do giới hạn thời gian/step cap hoặc điều kiện thu thập, nhưng state có thể tiếp tục trong MDP.

Với true termination, TD target không bootstrap:

\[
y_t=r_t.
\]

Với time-limit truncation, nếu observation cuối vẫn là state hợp lệ của MDP, có thể bootstrap:

\[
y_t=r_t+\gamma V_\phi(s_{t+1}^{\mathrm{final}}).
\]

Tuy nhiên, GAE recurrence phải dừng tại boundary để không nối advantage sang episode mới. Do đó cần hai masks:

- **Bootstrap mask:** bằng 0 khi terminated, bằng 1 khi chưa terminated (bao gồm truncation nếu có final observation hợp lệ).
- **Trace mask:** bằng 0 khi terminated hoặc truncated, bằng 1 khi transition tiếp tục cùng trajectory.

Nếu vectorized environment tự reset ngay khi done, phải lấy final observation từ thông tin terminal/truncation của environment; không dùng observation đầu episode kế tiếp làm bootstrap state.

## 9. PyTorch: actor-critic cho discrete actions

Mạng ví dụ dùng shared MLP body và hai heads: policy head trả logits cho categorical distribution; value head trả scalar \(V(s)\).

~~~python
import torch
from torch import nn
from torch.distributions import Categorical


class ActorCritic(nn.Module):
    def __init__(self, obs_dim, hidden_dim, num_actions):
        super().__init__()
        self.body = nn.Sequential(
            nn.Linear(obs_dim, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.Tanh(),
        )
        self.policy_head = nn.Linear(hidden_dim, num_actions)
        self.value_head = nn.Linear(hidden_dim, 1)

    def forward(self, observations):
        features = self.body(observations)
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
        return (
            distribution.log_prob(actions),
            distribution.entropy(),
            values,
        )
~~~

Với batch observations có shape [B, obs_dim], actions có shape [B]. Nếu action space có mask hợp lệ, cần mask logits trước khi tạo Categorical để policy không lấy action bị cấm.

## 10. PyTorch: discounted returns cho REINFORCE

Hàm sau tính reward-to-go cho một episode đã kết thúc terminal. Với rollout bị truncation hoặc rollout tiếp tục qua nhiều đoạn, cần bootstrap từ value của final observation thay vì coi đoạn cuối là terminal.

~~~python
import torch


def discounted_returns(rewards, gamma, device=None):
    if not 0.0 <= gamma <= 1.0:
        raise ValueError("gamma phải thuộc [0, 1]")
    returns = []
    running_return = torch.zeros((), dtype=torch.float32, device=device)
    for reward in reversed(rewards):
        reward = torch.as_tensor(
            reward, dtype=torch.float32, device=device
        )
        running_return = reward + gamma * running_return
        returns.append(running_return)
    return torch.stack(list(reversed(returns)))
~~~

REINFORCE update cho batch transitions:

~~~python
from torch.distributions import Categorical


def reinforce_loss(
    policy,
    observations,
    actions,
    returns,
    discount_weights=None,
):
    # policy phải là module chỉ trả logits [B, num_actions].
    logits = policy(observations)
    distribution = Categorical(logits=logits)
    log_probs = distribution.log_prob(actions)
    weights = (
        torch.ones_like(returns)
        if discount_weights is None else discount_weights
    )
    loss = -(weights * log_probs * returns.detach()).mean()
    return loss
~~~

Với objective discounted từ initial state, discount_weights tương ứng \(\gamma^t\) cho mỗi timestep. Nếu thuật toán dùng discounted state-visitation sampling hoặc average-over-rollout convention, weighting có thể được gộp vào sampler/objective. Return normalization có thể giúp scale gradient nhưng nên áp dụng nhất quán và theo batch đủ lớn; batch rất nhỏ có thể tạo thống kê chuẩn hóa không ổn định.

## 11. PyTorch: tính GAE với hai loại masks

Đầu vào là các vector cùng độ dài T:

- rewards[t]: reward ở transition t.
- values[t]: \(V(s_t)\).
- next_values[t]: \(V(s_{t+1})\); với truncation phải dùng final observation trước reset.
- terminated[t]: MDP kết thúc thật tại transition t.
- truncated[t]: rollout/episode boundary do time limit hoặc collector.

~~~python
import torch


def compute_gae(
    rewards,
    values,
    next_values,
    terminated,
    truncated,
    gamma=0.99,
    gae_lambda=0.95,
):
    if not 0.0 <= gamma <= 1.0:
        raise ValueError("gamma phải thuộc [0, 1]")
    if not 0.0 <= gae_lambda <= 1.0:
        raise ValueError("gae_lambda phải thuộc [0, 1]")

    rewards = torch.as_tensor(rewards, dtype=torch.float32)
    values = torch.as_tensor(values, dtype=torch.float32)
    next_values = torch.as_tensor(next_values, dtype=torch.float32)
    terminated = torch.as_tensor(terminated, dtype=torch.bool)
    truncated = torch.as_tensor(truncated, dtype=torch.bool)

    tensors = [values, next_values, terminated, truncated]
    if any(t.shape != rewards.shape for t in tensors):
        raise ValueError("mọi rollout tensors phải có cùng shape [T]")
    if rewards.ndim != 1 or rewards.numel() == 0:
        raise ValueError("rollout phải là vector [T] không rỗng")

    advantages = torch.zeros_like(rewards)
    last_gae = torch.zeros((), dtype=rewards.dtype)

    for t in reversed(range(rewards.numel())):
        # Truncation vẫn bootstrap nếu next_values[t] là final-state value.
        bootstrap_mask = (~terminated[t]).to(rewards.dtype)
        # Không nối trace qua termination hoặc truncation sang episode khác.
        trace_mask = (~(terminated[t] | truncated[t])).to(rewards.dtype)

        delta = (
            rewards[t]
            + gamma * bootstrap_mask * next_values[t]
            - values[t]
        )
        last_gae = (
            delta
            + gamma * gae_lambda * trace_mask * last_gae
        )
        advantages[t] = last_gae

    returns = advantages + values
    return advantages, returns
~~~

Nếu rollout chỉ là một đoạn giữa episode và collector tiếp tục cùng trajectory ở batch kế tiếp, không đánh dấu truncated tại ranh giới batch; hãy truyền bootstrap value ở cuối đoạn và nối GAE theo thiết kế collector. Nếu episode thực sự bị reset ở ranh giới, đặt terminated hoặc truncated phù hợp. Hàm minh họa xử lý một chuỗi có boundary flags, chưa tự lấy final observation từ API của môi trường.

## 12. Actor-critic loss

Actor dùng advantage đã detach:

\[
\mathcal L_{\mathrm{actor}}=
-\mathbb E[
\log\pi_\theta(a_t\mid s_t)\operatorname{stopgrad}(\hat A_t)
].
\]

Critic fit return target:

\[
\mathcal L_{\mathrm{critic}}=
\mathbb E[(V_\phi(s_t)-\operatorname{stopgrad}(\hat R_t))^2].
\]

Entropy bonus khuyến khích policy duy trì exploration:

\[
\mathcal L_{\mathrm{total}}=
\mathcal L_{\mathrm{actor}}
+c_v\mathcal L_{\mathrm{critic}}
-c_e\mathbb E[\mathcal H(\pi_\theta(\cdot\mid s_t))].
\]

Trong đó \(c_v\) và \(c_e\) là hệ số value loss và entropy bonus. Nếu entropy coefficient quá lớn, policy có thể giữ ngẫu nhiên quá lâu; nếu quá nhỏ, policy có thể collapse sớm vào hành động chưa tối ưu.

### 12.1. PyTorch update

~~~python
import torch
import torch.nn.functional as F


def actor_critic_update(
    model,
    optimizer,
    observations,
    actions,
    advantages,
    returns,
    value_coef=0.5,
    entropy_coef=0.01,
    max_grad_norm=0.5,
):
    log_probs, entropy, values = model.evaluate_actions(
        observations, actions
    )

    policy_loss = -(
        log_probs * advantages.detach()
    ).mean()
    value_loss = F.mse_loss(values, returns.detach())
    entropy_mean = entropy.mean()
    total_loss = (
        policy_loss
        + value_coef * value_loss
        - entropy_coef * entropy_mean
    )

    optimizer.zero_grad(set_to_none=True)
    total_loss.backward()
    torch.nn.utils.clip_grad_norm_(
        model.parameters(), max_grad_norm
    )
    optimizer.step()

    return {
        "total_loss": float(total_loss.detach()),
        "policy_loss": float(policy_loss.detach()),
        "value_loss": float(value_loss.detach()),
        "entropy": float(entropy_mean.detach()),
        "mean_value": float(values.detach().mean()),
    }
~~~

Nếu actor và critic dùng chung backbone, tổng loss cập nhật shared parameters từ cả policy và value objectives. Cần theo dõi value loss và policy metrics để phát hiện một nhánh lấn át nhánh còn lại.

## 13. Action space liên tục

Với continuous control, policy thường xuất Gaussian parameters:

\[
\pi_\theta(a\mid s)=
\mathcal N(\mu_\theta(s),
\operatorname{diag}(\sigma_\theta^2(s))).
\]

Có thể học mean từ network và dùng log standard deviation là tham số học được. Log probability của vector action phải cộng qua các dimensions:

\[
\log\pi_\theta(a\mid s)=
\sum_{j=1}^{d_a}
\log\mathcal N(a_j;\mu_j,\sigma_j^2).
\]

Nếu action bị giới hạn trong khoảng hữu hạn, một lựa chọn là sample Gaussian rồi squash qua tanh. Khi tính log probability, phải hiệu chỉnh change of variables:

\[
\log\pi(a\mid s)=
\log\mathcal N(u;\mu,\sigma)
-\sum_j\log(1-\tanh^2(u_j)),
\]

với \(a=\tanh(u)\), có thể cần thêm scale correction nếu map sang bounds khác [-1,1]. Bỏ correction sẽ làm log probability sai và policy gradient bị lệch.

## 14. Chuẩn hóa advantage và ổn định thực nghiệm

Một thực hành phổ biến là chuẩn hóa advantage trong rollout/minibatch:

\[
\tilde A_t=
\frac{\hat A_t-\operatorname{mean}(\hat A)}
{\operatorname{std}(\hat A)+\epsilon}.
\]

Điều này thay đổi scale của gradient và thường giúp optimization ổn định hơn, nhưng không sửa được critic bias hoặc rollout leakage. Cần báo có/không chuẩn hóa và phạm vi tính mean/std.

Các kỹ thuật khác:

- Gradient clipping để hạn chế update quá lớn.
- Reward scaling/normalization, với thống kê chỉ cập nhật từ training interactions.
- Learning rate phù hợp cho actor và critic.
- Entropy regularization để duy trì exploration.
- Advantage/value diagnostics và kiểm tra NaN/Inf.

Không nên tùy tiện normalize reward ở evaluation hoặc thay reward function giữa các phương pháp.

## 15. Đánh giá policy gradient và advantage estimator

Các chỉ số nên theo dõi:

- Episode return trung bình và độ phân tán.
- Success rate hoặc task-specific score.
- Policy entropy và action distribution.
- Value loss và explained variance của critic.
- Advantage mean/std và tỷ lệ advantage cực trị.
- Số environment steps, wall-clock time và sample efficiency.
- Robustness trên nhiều seeds và initial states.

### 15.1. Explained variance

Một phép kiểm tra critic:

\[
\operatorname{EV}=1-
\frac{\operatorname{Var}(R-\hat V)}
{\operatorname{Var}(R)+\epsilon}.
\]

EV gần 1 cho thấy value prediction giải thích tốt biến thiên của target returns; EV gần 0 cho thấy không tốt hơn dự đoán hằng số theo variance; EV âm nghĩa là kém hơn baseline hằng số theo cách đo này. Cần cẩn thận khi target returns có variance gần zero.

### 15.2. So sánh GAE lambda

Để đánh giá \(\lambda\), giữ cố định environment/reward definition, actor/critic architecture, optimizer và rollout budget, number of environment steps, seeds và evaluation episodes. Thử một số giá trị \(\lambda\) trên validation, sau đó đánh giá final configuration trên test seeds. Không chọn lambda dựa trên test return.

## 16. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng total episode return cho mọi timestep | Tăng variance, gán credit kém | Dùng reward-to-go |
| Baseline phụ thuộc action tùy ý | Policy gradient có thể bias | Dùng state-only baseline hoặc estimator có hiệu chỉnh |
| Critic target không detach | Gradient đi qua target ngoài ý muốn | Detach return/TD targets |
| Bootstrap qua true terminal | Value target bị phóng đại | Termination mask bằng 0 |
| Không bootstrap time-limit truncation | Value target bị thấp ở đoạn bị cắt | Bootstrap từ final observation hợp lệ |
| Nối GAE qua episode reset | Advantage rò sang episode kế | Trace mask bằng 0 tại boundary |
| Dùng reset observation làm final observation | Bootstrap sai state | Lấy terminal/final observation từ environment info |
| Advantage scale quá lớn | Update policy không ổn định | Normalize/clip có kiểm soát và theo dõi stats |
| Entropy coefficient quá cao | Policy khám phá ngẫu nhiên quá lâu | Tune trên validation |
| Critic không học được | Advantage estimate nhiễu hoặc bias | Kiểm tra value targets, capacity và learning rate |
| Chỉ báo một seed | Che khuất độ biến động | Chạy nhiều seeds |
| So sánh khác environment steps | Compute budget không tương đương | Báo sample budget và wall-clock |

## 17. Bài tập tự kiểm tra

### Bài 1 — Policy gradient

1. Mục tiêu \(J(\theta)\) tối đa hóa đại lượng nào?
2. Vì sao log-derivative trick cho phép đưa gradient vào log policy?
3. Vai trò của \(\nabla_\theta\log\pi_\theta(a_t\mid s_t)\) là gì?

### Bài 2 — Reward-to-go

Một trajectory có rewards \(r_0=1,r_1=2,r_2=3\), discount \(\gamma=0,9\).

1. Tính \(G_0,G_1,G_2\).
2. Vì sao dùng \(G_t\) phù hợp hơn total return cho mọi timestep?

### Bài 3 — Baseline

1. Vì sao trừ \(b(s)\) không làm thay đổi kỳ vọng policy gradient?
2. Điều kiện quan trọng nào baseline phải thỏa?
3. State-value baseline giúp giảm loại variance nào?

### Bài 4 — Advantage

Ở state s, \(Q(s,a_1)=8\), \(Q(s,a_2)=3\), \(V(s)=5\).

1. Tính advantage của hai action.
2. Policy gradient sẽ tăng hay giảm log probability của mỗi action theo dấu advantage?
3. Giải thích ý nghĩa tương đối của advantage.

### Bài 5 — GAE

Cho \(\gamma=0,9\), \(\lambda=0,8\), \(\delta_0=1\), \(\delta_1=2\), \(\delta_2=3\), trajectory kết thúc sau bước 2.

1. Tính \(\hat A_2\).
2. Tính \(\hat A_1\).
3. Tính \(\hat A_0\).
4. Nếu giảm lambda về 0, estimator còn gì?

### Bài 6 — Termination và truncation

Một episode bị dừng do time limit, nhưng final observation vẫn hợp lệ và MDP có thể tiếp tục.

1. TD target có bootstrap không?
2. GAE trace có nối qua episode reset tiếp theo không?
3. Cần hai masks nào để xử lý đúng?

### Bài 7 — Actor-critic loss

1. Vì sao advantage cần detach trong policy loss?
2. Entropy bonus tác động đến exploration ra sao?
3. Nếu value loss giảm nhưng return không tăng, cần kiểm tra gì?

### Bài 8 — Thiết kế thí nghiệm

Bạn so sánh REINFORCE, actor-critic với TD(0) và actor-critic với GAE trên cùng môi trường.

1. Những điều kiện nào cần giữ cố định?
2. Nên báo những metrics nào ngoài episode return?
3. Làm sao so sánh sample efficiency và wall-clock efficiency?
4. Làm sao chọn lambda mà không leakage test?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** \(J(\theta)\) tối đa hóa expected return. Log-derivative identity \(\nabla p=p\nabla\log p\) cho phép viết gradient thành kỳ vọng dưới trajectory distribution. Score function cho biết action log probability thay đổi thế nào theo parameters.

**Bài 2.** \(G_2=3\); \(G_1=2+0,9(3)=4,7\); \(G_0=1+0,9(2)+0,9^2(3)=5,23\). Reward-to-go bỏ rewards xảy ra trước action hiện tại, giúp giảm variance do những reward không phụ thuộc action đó.

**Bài 3.** Kỳ vọng score function theo policy bằng zero, nên nhân với state-only baseline vẫn có kỳ vọng zero. Baseline không phụ thuộc action đã sample. Nó loại bớt biến thiên do state có expected return khác nhau.

**Bài 4.** \(A(s,a_1)=8-5=3\); \(A(s,a_2)=3-5=-2\). Advantage dương làm tăng log probability action trong gradient ascent; advantage âm làm giảm. Advantage đo tốt/xấu tương đối so với value của state.

**Bài 5.** \(\hat A_2=3\); \(\hat A_1=2+0,9(0,8)(3)=4,16\); \(\hat A_0=1+0,72(4,16)=3,9952\). Với lambda 0, mỗi estimate chỉ còn TD residual tại timestep đó.

**Bài 6.** Bootstrap từ value của final observation vì time limit không nhất thiết là terminal của MDP. Không nối trace qua episode reset. Dùng bootstrap mask theo terminated và trace mask theo terminated-or-truncated.

**Bài 7.** Detach để actor update không backprop vào estimator advantage qua đường target ngoài ý muốn. Entropy bonus khuyến khích policy phân phối rộng hơn. Nếu value loss giảm nhưng return không tăng, xem policy loss/entropy, advantage distribution, critic calibration, reward scale và exploration.

**Bài 8.** Giữ environment, reward, architecture/capacity, seeds, optimizer tuning budget và environment-step budget. Báo return, success rate, entropy, value loss/EV, sample efficiency, wall-clock và variance. So sánh learning curves theo environment steps và thời gian. Chọn lambda trên validation seeds rồi chỉ báo final test một lần.

</details>

## 18. Checklist trước khi kết luận

- [ ] Objective expected return, discount factor và episode semantics được xác định rõ.
- [ ] Policy distribution và log-probability được tính đúng cho action space.
- [ ] REINFORCE dùng reward-to-go phù hợp.
- [ ] Baseline chỉ phụ thuộc state nếu dùng chứng minh unbiased chuẩn.
- [ ] Actor advantage được detach trong policy loss.
- [ ] Critic target và value loss được định nghĩa rõ.
- [ ] GAE gamma/lambda và TD residual được ghi rõ.
- [ ] True termination và time-limit truncation được phân biệt.
- [ ] Bootstrap dùng final observation hợp lệ, không dùng reset observation.
- [ ] GAE trace dừng tại episode boundary.
- [ ] Có theo dõi entropy, value loss và advantage statistics.
- [ ] So sánh cùng environment-step budget và báo wall-clock.
- [ ] Có nhiều seeds và uncertainty intervals.
- [ ] Hyperparameters được chọn trên validation, không trên test.

**Kết luận:** Policy gradient tối ưu trực tiếp policy bằng score function nhân với return hoặc advantage. REINFORCE là estimator Monte Carlo đơn giản nhưng có variance cao; baseline state-value giúp giảm variance mà vẫn giữ kỳ vọng gradient; actor-critic học critic để ước lượng advantage. GAE kết hợp nhiều TD residual bằng hệ số \(\lambda\), cho phép điều chỉnh bias–variance. Triển khai đáng tin cậy cần xử lý đúng terminal/truncation, tách bootstrap mask khỏi trace mask và đánh giá qua nhiều seeds cùng sample budgets.
