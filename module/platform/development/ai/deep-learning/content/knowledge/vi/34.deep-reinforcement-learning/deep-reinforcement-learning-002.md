# Phân biệt policy-based, value-based và actor-critic

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Học tăng cường sâu  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào ba cách biểu diễn và tối ưu quyết định trong Deep Reinforcement Learning.

Trong Deep Reinforcement Learning (DRL), agent tương tác với environment, nhận reward và học cách chọn action để tối đa hóa tổng reward dài hạn. Có ba cách tiếp cận quan trọng. **Value-based** học giá trị của trạng thái hoặc hành động rồi chọn hành động có giá trị cao. **Policy-based** học trực tiếp một policy ánh xạ trạng thái thành phân phối hành động. **Actor-critic** kết hợp hai thành phần: actor học policy, critic ước lượng value để đánh giá hành động và cung cấp tín hiệu học cho actor.

Ba cách tiếp cận có quan hệ với nhau, không phải ba họ thuật toán hoàn toàn tách biệt. Actor trong actor-critic là policy-based; critic là value-based. Sự khác biệt nằm ở cách value được dùng: value-based thường suy ra action bằng cách tối đa hóa Q-value, còn actor-critic dùng value hoặc advantage để cập nhật một policy được tham số hóa trực tiếp.

Lựa chọn phương pháp phụ thuộc vào action space (rời rạc hay liên tục), độ nhiễu của reward, khả năng mô phỏng environment, chi phí lấy mẫu, yêu cầu ổn định và khả năng đánh giá policy. Bài học bắt đầu từ MDP và return, sau đó suy ra value function, policy gradient và actor-critic update; cuối cùng so sánh DQN, REINFORCE, PPO, A2C, DDPG, TD3 và SAC bằng ví dụ cùng các tiêu chí thực nghiệm.

Sau bài này, người học có thể:

1. Mô tả MDP, policy, reward, return, value và action-value.
2. Giải thích cách value-based chọn hành động từ Q-value.
3. Giải thích policy-based tối ưu trực tiếp policy bằng policy gradient.
4. Phân biệt actor và critic trong actor-critic.
5. So sánh DQN, REINFORCE, PPO, A2C, DDPG, TD3 và SAC.
6. Chọn phương pháp theo action space và loại dữ liệu huấn luyện.
7. Triển khai các loss cơ bản bằng PyTorch.
8. Đánh giá hiệu năng, độ ổn định, sample efficiency và chi phí tương tác.

## 1. Nền tảng: MDP, policy và return

### 1.1. Markov Decision Process

Một bài toán reinforcement learning thường được mô hình hóa bằng Markov Decision Process (MDP):

\[
\mathcal M=(\mathcal S,\mathcal A,P,R,\gamma).
\]

Trong đó:

- \(\mathcal S\): tập trạng thái.
- \(\mathcal A\): tập hành động.
- \(P(s'\mid s,a)\): xác suất chuyển sang trạng thái \(s'\) khi thực hiện \(a\) ở \(s\).
- \(R(s,a)\) hoặc \(R(s,a,s')\): reward.
- \(\gamma\in[0,1)\): discount factor.

Agent quan sát state \(s_t\), chọn action \(a_t\), nhận reward \(r_t\) và state tiếp theo \(s_{t+1}\). Quá trình này lặp lại cho đến terminal state hoặc hết horizon.

### 1.2. Policy

Policy mô tả cách agent chọn hành động:

\[
\pi(a\mid s)=P(a_t=a\mid s_t=s).
\]

Với policy tất định, có thể viết \(a=\mu(s)\). Với policy ngẫu nhiên, policy trả phân phối xác suất trên các hành động.

Policy có thể được biểu diễn bằng mạng nơ-ron với tham số \(\theta\):

\[
\pi_\theta(a\mid s).
\]

### 1.3. Return

Return tại thời điểm \(t\) là tổng reward chiết khấu trong tương lai:

\[
G_t=\sum_{k=0}^{\infty}\gamma^k r_{t+k}.
\]

Với episodic task có horizon hữu hạn, tổng dừng ở terminal step. Discount factor làm reward gần hiện tại có trọng số lớn hơn reward xa trong tương lai.

Mục tiêu phổ biến là tối đa hóa expected return:

\[
J(\theta)=
\mathbb E_{\tau\sim\pi_\theta}
\left[\sum_{t=0}^{T}\gamma^t r_t\right],
\]

trong đó \(\tau\) là trajectory được sinh bởi policy và environment.

### 1.4. Value function và action-value

State-value của policy:

\[
V^\pi(s)=
\mathbb E_\pi[G_t\mid s_t=s].
\]

Action-value:

\[
Q^\pi(s,a)=
\mathbb E_\pi[G_t\mid s_t=s,a_t=a].
\]

Advantage:

\[
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s).
\]

Advantage cho biết hành động \(a\) tốt hơn hay kém hơn mức kỳ vọng thông thường tại state \(s\). Đây là tín hiệu quan trọng trong actor-critic.

## 2. Value-based learning

### 2.1. Ý tưởng chính

Value-based learning học một hàm value, thường là action-value \(Q_\theta(s,a)\). Khi cần hành động, agent chọn action có Q-value cao nhất:

\[
a^*=\arg\max_{a\in\mathcal A}Q_\theta(s,a).
\]

Mạng không nhất thiết xuất ra xác suất hành động. Nó đánh giá mức return kỳ vọng của từng action rồi dùng quy tắc chọn hành động, thường là greedy hoặc epsilon-greedy.

### 2.2. Bellman optimality equation

Optimal action-value thỏa:

\[
Q^*(s,a)=
\mathbb E\left[
r+\gamma\max_{a'}Q^*(s',a')
\mid s,a
\right].
\]

Phương trình Bellman thể hiện quan hệ giữa giá trị hiện tại và reward tức thời cộng giá trị tốt nhất có thể đạt ở trạng thái tiếp theo.

### 2.3. Temporal-difference target

Với một transition \((s,a,r,s')\), Q-learning dùng target:

\[
y=r+\gamma(1-d) \max_{a'}Q_{\theta^-}(s',a'),
\]

trong đó \(d=1\) nếu transition kết thúc episode thực sự; \(\theta^-\) là tham số của target network.

Loss:

\[
\mathcal L_{\mathrm{DQN}}(\theta)=
\mathbb E_{(s,a,r,s',d)\sim\mathcal D}
\left[
\left(Q_\theta(s,a)-y\right)^2
\right].
\]

Target network được cập nhật chậm hoặc sao chép theo chu kỳ để giảm dao động do target thay đổi cùng lúc với online network.

### 2.4. Deep Q-Network

DQN dùng neural network để xấp xỉ Q-value. Với action space rời rạc có \(K\) hành động, network thường trả tensor \(Q(s,\cdot)\) có K phần tử.

Các thành phần thường gặp:

- Experience replay: lấy transition ngẫu nhiên từ replay buffer để giảm tương quan giữa các cập nhật liên tiếp.
- Target network: tạo target ổn định hơn.
- Epsilon-greedy: exploration bằng hành động ngẫu nhiên với xác suất \(\epsilon\).
- TD loss: đưa Q-value dự đoán gần target Bellman.

### 2.5. Ưu điểm và giới hạn

Ưu điểm:

- Phù hợp action space rời rạc, kích thước vừa phải.
- Có thể học off-policy từ replay buffer.
- Không cần lấy gradient trực tiếp qua thao tác chọn action.
- Dễ diễn giải hành động greedy qua Q-values.

Giới hạn:

- DQN chuẩn không phù hợp trực tiếp với action space liên tục hoặc có vô số hành động.
- Max operator có thể gây overestimation.
- Kết quả nhạy với reward scale, exploration, replay distribution và target update.
- Giá trị Q có thể khó ổn định khi function approximation và bootstrapping kết hợp.

### 2.6. Các biến thể DQN

- **Double DQN:** dùng online network chọn action kế tiếp và target network đánh giá action đó, giảm overestimation do max operator.
- **Dueling DQN:** tách state value \(V(s)\) và advantage \(A(s,a)\), sau đó kết hợp thành Q-value.
- **Prioritized Experience Replay:** ưu tiên transition có TD error lớn, thường kèm importance-sampling weights để hiệu chỉnh bias.
- **Distributional RL:** học phân phối return thay vì chỉ kỳ vọng Q-value.
- **Noisy Networks:** dùng tham số nhiễu học được để hỗ trợ exploration.

Các biến thể cải thiện một khía cạnh cụ thể, không bảo đảm luôn thắng baseline trong mọi environment.

## 3. Policy-based learning

### 3.1. Ý tưởng chính

Policy-based learning biểu diễn policy trực tiếp bằng mạng:

\[
\pi_\theta(a\mid s).
\]

Thay vì học Q-value cho mọi action rồi chọn argmax, mô hình điều chỉnh tham số để tăng xác suất của các hành động tạo return tốt.

Mục tiêu:

\[
\max_\theta J(\theta).
\]

### 3.2. Policy gradient theorem

Một dạng policy gradient:

\[
\nabla_\theta J(\theta)=
\mathbb E_{\tau\sim\pi_\theta}
\left[
\sum_t \gamma^t
\nabla_\theta\log\pi_\theta(a_t\mid s_t)
\,G_t
\right].
\]

Gradient log-probability làm tăng xác suất những hành động có return cao và giảm xác suất những hành động có return thấp tương đối.

### 3.3. REINFORCE

REINFORCE là thuật toán Monte Carlo policy gradient cơ bản. Sau khi thu thập episode, tính return \(G_t\) cho từng bước rồi tối ưu:

\[
\mathcal L_{\mathrm{policy}}
=-\sum_t
\gamma^t\log\pi_\theta(a_t\mid s_t)G_t.
\]

Dấu âm được dùng vì optimizer thường minimize loss, trong khi mục tiêu RL là maximize return.

### 3.4. Baseline giảm variance

Có thể trừ một baseline \(b(s_t)\) không phụ thuộc action được lấy mẫu:

\[
\nabla_\theta J(\theta)=
\mathbb E\left[
\gamma^t\nabla_\theta\log\pi_\theta(a_t\mid s_t)
(G_t-b(s_t))
\right].
\]

Việc trừ baseline phù hợp không làm thay đổi kỳ vọng của policy gradient nhưng có thể giảm variance. Chọn \(b(s)=V(s)\) dẫn tới advantage.

### 3.5. Ưu điểm và giới hạn

Ưu điểm:

- Học trực tiếp stochastic policy.
- Tự nhiên với action space liên tục bằng phân phối như Gaussian.
- Có thể biểu diễn policy đa mode hoặc hành vi ngẫu nhiên.
- Có thể tối ưu mục tiêu có entropy/exploration.

Giới hạn:

- REINFORCE có variance gradient cao.
- Thường cần trajectory mới từ policy hiện tại.
- Return trễ làm khó gán công cho từng action.
- Policy có thể sụp vào một hành động nếu exploration không được duy trì.

### 3.6. Stochastic policy cho action liên tục

Với action liên tục, actor có thể dự đoán mean và standard deviation của Gaussian:

\[
\pi_\theta(a\mid s)=
\mathcal N(\mu_\theta(s),\operatorname{diag}(\sigma_\theta^2(s))).
\]

Khi environment giới hạn action trong khoảng hữu hạn, thường dùng tanh-squashing hoặc transform phù hợp và phải hiệu chỉnh log-probability theo Jacobian của phép biến đổi. Không nên đơn giản clip action mà bỏ qua thay đổi phân phối khi tính policy gradient.

## 4. Actor-critic learning

### 4.1. Hai thành phần

Actor-critic kết hợp policy và value:

- **Actor:** policy \(\pi_\theta(a\mid s)\), quyết định hành động.
- **Critic:** ước lượng \(V_w(s)\) hoặc \(Q_w(s,a)\), đánh giá trạng thái/hành động.

Actor được cập nhật theo tín hiệu advantage hoặc TD error từ critic. Critic được huấn luyện để ước lượng return hoặc Bellman target.

### 4.2. TD error và advantage

Với critic state-value, one-step TD target:

\[
y_t=r_t+\gamma(1-d_t)V_w(s_{t+1}).
\]

TD error:

\[
\delta_t=y_t-V_w(s_t).
\]

\(\delta_t\) là ước lượng one-step advantage. Nếu dương, kết quả tốt hơn dự đoán của critic; nếu âm, kết quả kém hơn.

### 4.3. Actor loss và critic loss

Một actor loss đơn giản:

\[
\mathcal L_{\mathrm{actor}}
=-\log\pi_\theta(a_t\mid s_t)
\operatorname{stopgrad}(\hat A_t).
\]

Critic loss:

\[
\mathcal L_{\mathrm{critic}}
=\left(V_w(s_t)-\hat R_t\right)^2.
\]

Thường thêm entropy bonus để duy trì exploration:

\[
\mathcal L=
\mathcal L_{\mathrm{actor}}
+c_v\mathcal L_{\mathrm{critic}}
-c_e H(\pi_\theta(\cdot\mid s)).
\]

Hệ số \(c_v,c_e\) điều chỉnh tương quan giữa actor, critic và exploration.

### 4.4. Vì sao actor-critic hữu ích?

REINFORCE dùng return Monte Carlo có thể có variance cao. Critic cung cấp baseline hoặc advantage ước lượng, giúp cập nhật actor ít nhiễu hơn và có thể học theo TD bootstrapping mà không cần chờ toàn bộ episode kết thúc.

Critic không phải oracle. Nếu critic ước lượng sai hoặc bias lớn, actor có thể bị dẫn theo hướng không tốt. Cần theo dõi cả policy performance và value loss.

### 4.5. Actor-critic không phải nhóm loại trừ

Actor là policy-based vì nó học trực tiếp policy. Critic là value-based vì nó học \(V\) hoặc \(Q\). Vì vậy, actor-critic là kiến trúc kết hợp hai ý tưởng. Một số thuật toán actor-critic là on-policy (A2C, PPO), một số là off-policy (DDPG, TD3, SAC).

## 5. So sánh các thuật toán tiêu biểu

| Thuật toán | Họ phương pháp | Action space điển hình | Dữ liệu | Điểm nổi bật |
|---|---|---|---|---|
| DQN | Value-based | Rời rạc | Off-policy | Q-network, replay, target network |
| Double/Dueling DQN | Value-based | Rời rạc | Off-policy | Giảm overestimation hoặc tách value/advantage |
| REINFORCE | Policy-based | Rời rạc/liên tục | On-policy | Policy gradient Monte Carlo |
| A2C/A3C | Actor-critic | Rời rạc/liên tục | On-policy | Actor với critic TD/advantage |
| PPO | Actor-critic | Rời rạc/liên tục | On-policy | Clipped policy update |
| DDPG | Actor-critic deterministic | Liên tục | Off-policy | Deterministic actor, Q critic |
| TD3 | Actor-critic deterministic | Liên tục | Off-policy | Twin critics, delayed actor, target smoothing |
| SAC | Actor-critic stochastic | Liên tục, có biến thể rời rạc | Off-policy | Entropy-regularized objective |

Các thuật toán có nhiều biến thể và implementation khác nhau. Bảng tóm tắt cấu hình phổ biến, không phải định nghĩa duy nhất.

## 6. On-policy và off-policy

### 6.1. On-policy

On-policy học từ dữ liệu được sinh bởi policy hiện tại hoặc policy gần nhất theo quy tắc thuật toán. Sau khi policy thay đổi, dữ liệu cũ có thể không còn phù hợp để dùng nhiều lần.

Ví dụ:

- REINFORCE.
- A2C/A3C.
- PPO (dùng rollout từ behavior policy cũ trong một số epoch giới hạn, với importance ratio và clipping).

Ưu điểm là mục tiêu gradient gắn gần với policy đang tối ưu. Hạn chế là thường cần tương tác mới và sample reuse bị giới hạn.

### 6.2. Off-policy

Off-policy có thể học từ dữ liệu do policy khác tạo ra, thường dùng replay buffer. Điều này cho phép tái sử dụng transition nhiều lần.

Ví dụ:

- DQN.
- DDPG.
- TD3.
- SAC.

Off-policy có thể tiết kiệm environment interactions, nhưng phân phối replay có thể lệch policy hiện tại. Cần kiểm soát exploration, stale data và các vấn đề ổn định do bootstrapping.

### 6.3. Phân biệt hai trục

Value-based/policy-based/actor-critic mô tả cách mô hình hóa và tối ưu quyết định. On-policy/off-policy mô tả quan hệ giữa policy tạo dữ liệu và policy đang học. Đây là hai trục khác nhau; không nên dùng chúng thay thế cho nhau.

## 7. PPO, A2C và các biến thể actor-critic

### 7.1. Advantage Actor-Critic

A2C dùng actor và critic đồng bộ. Sau khi thu thập rollout, tính advantage bằng TD hoặc Generalized Advantage Estimation (GAE), rồi cập nhật actor và critic.

GAE:

\[
\hat A_t^{\mathrm{GAE}(\gamma,\lambda)}
=\sum_{l=0}^{\infty}
(\gamma\lambda)^l\delta_{t+l}.
\]

\(\lambda\) điều chỉnh trade-off giữa bias và variance. \(\lambda=0\) gần one-step TD; \(\lambda\) gần 1 tiến gần return Monte Carlo trong điều kiện phù hợp.

### 7.2. Asynchronous Advantage Actor-Critic

A3C dùng nhiều worker tương tác với environment song song và cập nhật tham số chung bất đồng bộ. Parallel actors tạo đa dạng trajectory và có thể tăng tốc thu thập dữ liệu. A2C là phiên bản đồng bộ, thường gom rollout từ nhiều environment trước khi cập nhật.

### 7.3. Proximal Policy Optimization

PPO giới hạn mức thay đổi policy qua clipped surrogate objective. Gọi:

\[
r_t(\theta)=
\frac{\pi_\theta(a_t\mid s_t)}
{\pi_{\theta_{\mathrm{old}}}(a_t\mid s_t)}.
\]

Objective:

\[
\mathcal L_{\mathrm{clip}}=
\mathbb E_t\left[
\min\left(
r_t(\theta)\hat A_t,
\operatorname{clip}(r_t(\theta),1-\epsilon,1+\epsilon)
\hat A_t
\right)
\right].
\]

Đây là surrogate objective cần maximize; implementation dùng optimizer minimize thường lấy dấu âm. Clipping làm giảm lợi ích của những cập nhật đẩy xác suất action đi quá xa theo hướng có lợi trong surrogate objective. PPO thường kết hợp value loss và entropy bonus. Clipping không bảo đảm policy update luôn nhỏ theo mọi metric, nhưng là cơ chế thực dụng giúp ổn định huấn luyện.

### 7.4. Deterministic policy gradient: DDPG và TD3

DDPG dùng deterministic actor:

\[
a=\mu_\theta(s),
\]

và critic \(Q_w(s,a)\). Actor được cập nhật theo gradient của Q theo action:

\[
\nabla_\theta J\approx
\mathbb E_s[
\nabla_a Q_w(s,a)|_{a=\mu_\theta(s)}
\nabla_\theta\mu_\theta(s)].
\]

DDPG là off-policy và thường dùng replay buffer cùng target networks. Nó phù hợp với action liên tục nhưng nhạy với hyperparameters và overestimation.

TD3 cải thiện DDPG bằng:

- Hai critic và dùng giá trị nhỏ hơn trong target để giảm overestimation.
- Delayed policy updates.
- Target policy smoothing.

### 7.5. Soft Actor-Critic

SAC tối ưu reward đồng thời khuyến khích entropy của policy:

\[
J(\pi)=
\mathbb E\left[
\sum_t r(s_t,a_t)
+\alpha H(\pi(\cdot\mid s_t))
\right].
\]

\(\alpha\) điều chỉnh mức exploration. SAC thường là off-policy stochastic actor-critic, dùng replay buffer và twin Q critics. Entropy giúp policy duy trì đa dạng hành động, đặc biệt hữu ích trong continuous control.

## 8. Action space quyết định lựa chọn

### 8.1. Action rời rạc

Ví dụ:

- Chọn một trong các hướng di chuyển.
- Chọn một hành động điều khiển có số lựa chọn hữu hạn.
- Chọn một lệnh trong menu hoặc workflow.

DQN phù hợp khi số action vừa phải. REINFORCE, A2C hoặc PPO cũng có thể dùng categorical policy.

### 8.2. Action liên tục

Ví dụ:

- Góc quay hoặc lực điều khiển robot.
- Tốc độ động cơ.
- Tham số điều khiển hệ thống.

Policy Gaussian của actor-critic (PPO, SAC) hoặc deterministic actor (DDPG, TD3) thường phù hợp. DQN chuẩn khó áp dụng trực tiếp vì phải tối đa hóa Q trên một không gian hành động liên tục.

### 8.3. Hybrid action

Một số environment có cả quyết định rời rạc và tham số liên tục, ví dụ chọn chế độ vận hành rồi chọn cường độ. Cần thiết kế policy phân cấp hoặc nhiều head để mô hình hóa cả hai phần. Không nên ép action liên tục thành lưới rời rạc quá thô nếu điều đó làm mất độ phân giải điều khiển.

## 9. PyTorch: value-based với DQN

### 9.1. Q-network

Ví dụ dùng state vector và action rời rạc:

~~~python
import torch
from torch import nn
import torch.nn.functional as F

class QNetwork(nn.Module):
    def __init__(self, state_dim, action_dim, hidden_dim=128):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, action_dim),
        )

    def forward(self, states):
        return self.layers(states)
~~~

Output có shape [batch, action_dim], mỗi cột là Q-value cho một action.

### 9.2. DQN update

~~~python
def dqn_update(
    online_net,
    target_net,
    optimizer,
    batch,
    gamma=0.99,
):
    states, actions, rewards, next_states, terminated = batch

    q_values = online_net(states)
    chosen_q = q_values.gather(
        1, actions.long().view(-1, 1)
    ).squeeze(1)

    with torch.no_grad():
        next_q = target_net(next_states).max(dim=1).values
        target = rewards + gamma * (
            1.0 - terminated.float()
        ) * next_q

    loss = F.smooth_l1_loss(chosen_q, target)
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    nn.utils.clip_grad_norm_(
        online_net.parameters(), max_norm=10.0
    )
    optimizer.step()
    return loss.detach()
~~~

Batch trong ví dụ lưu cờ terminated cho terminal state thật. Nếu episode dừng do time-limit truncation nhưng state vẫn có thể bootstrap, không nên tự động coi truncation là terminal. Cần lưu riêng terminated và truncated theo semantics của environment.

### 9.3. Epsilon-greedy

~~~python
import random

@torch.no_grad()
def epsilon_greedy_action(q_network, state, action_dim, epsilon):
    if random.random() < epsilon:
        return random.randrange(action_dim)
    q_values = q_network(state.unsqueeze(0))
    return int(q_values.argmax(dim=1).item())
~~~

Epsilon thường giảm dần theo thời gian nhưng cần giữ exploration đủ lâu. Nếu giảm quá nhanh, agent có thể mắc kẹt ở policy kém.

## 10. PyTorch: policy-based với REINFORCE

### 10.1. Categorical policy

~~~python
class CategoricalPolicy(nn.Module):
    def __init__(self, state_dim, action_dim, hidden_dim=128):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, action_dim),
        )

    def forward(self, states):
        logits = self.network(states)
        return torch.distributions.Categorical(logits=logits)
~~~

Mạng trả logits, còn Categorical tạo phân phối xác suất đã chuẩn hóa. Khi lấy mẫu action, cần giữ log-probability của action đã chọn để tính policy gradient.

### 10.2. Tính discounted returns

~~~python
def discounted_returns(rewards, gamma):
    returns = []
    running_return = 0.0
    for reward in reversed(rewards):
        running_return = reward + gamma * running_return
        returns.append(running_return)
    returns.reverse()
    return torch.tensor(returns, dtype=torch.float32)
~~~

Hàm giả định rewards thuộc một episode đã kết thúc. Với rollout bị cắt giữa episode, cần bootstrap từ value của state cuối thay vì giả định return còn lại bằng 0.

### 10.3. REINFORCE update

~~~python
def reinforce_update(
    policy,
    optimizer,
    states,
    actions,
    returns,
    gamma=0.99,
):
    distribution = policy(states)
    log_probs = distribution.log_prob(actions.long())

    normalized_returns = (
        returns - returns.mean()
    ) / (returns.std(unbiased=False) + 1e-8)
    time_weights = gamma ** torch.arange(
        len(returns),
        device=returns.device,
        dtype=returns.dtype,
    )

    loss = -(
        time_weights
        * log_probs
        * normalized_returns.detach()
    ).mean()
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
    return loss.detach()
~~~

Đây là REINFORCE với chuẩn hóa return như một thủ thuật giảm độ nhạy scale. Một baseline phụ thuộc state là cách giảm variance có cơ sở rõ ràng hơn; chuẩn hóa batch không thay thế critic và có thể thay đổi gradient estimator hữu hiệu trong batch nhỏ.

## 11. PyTorch: actor-critic với advantage một bước

### 11.1. Mạng actor-critic

~~~python
class ActorCritic(nn.Module):
    def __init__(self, state_dim, action_dim, hidden_dim=128):
        super().__init__()
        self.shared = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.ReLU(),
        )
        self.policy_head = nn.Linear(hidden_dim, action_dim)
        self.value_head = nn.Linear(hidden_dim, 1)

    def forward(self, states):
        features = self.shared(states)
        logits = self.policy_head(features)
        values = self.value_head(features).squeeze(-1)
        distribution = torch.distributions.Categorical(
            logits=logits
        )
        return distribution, values
~~~

### 11.2. Actor-critic update

~~~python
def actor_critic_update(
    model,
    optimizer,
    states,
    actions,
    rewards,
    next_states,
    terminated,
    gamma=0.99,
    value_coef=0.5,
    entropy_coef=0.01,
):
    distribution, values = model(states)
    with torch.no_grad():
        _, next_values = model(next_states)
        targets = rewards + gamma * (
            1.0 - terminated.float()
        ) * next_values

    advantages = targets - values
    log_probs = distribution.log_prob(actions.long())
    policy_loss = -(
        log_probs * advantages.detach()
    ).mean()
    value_loss = F.mse_loss(values, targets)
    entropy_bonus = distribution.entropy().mean()

    loss = (
        policy_loss
        + value_coef * value_loss
        - entropy_coef * entropy_bonus
    )

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    nn.utils.clip_grad_norm_(model.parameters(), 0.5)
    optimizer.step()

    return {
        "loss": loss.detach(),
        "policy_loss": policy_loss.detach(),
        "value_loss": value_loss.detach(),
        "entropy": entropy_bonus.detach(),
    }
~~~

Đây là one-step actor-critic minh họa, không phải implementation hoàn chỉnh của A2C hoặc PPO. Batch phải chứa transition đúng thứ tự và next_states tương ứng. Với terminal state, bootstrap bị tắt; với time-limit truncation, quyết định bootstrap phải theo semantics của task. Dùng rollout nhiều bước và GAE thường cho advantage ổn định hơn trong A2C/PPO.

## 12. So sánh loss và tín hiệu học

| Phương pháp | Đại lượng mạng học | Tín hiệu cập nhật chính | Điểm cần kiểm soát |
|---|---|---|---|
| DQN | \(Q(s,a)\) | TD target và TD error | Replay, target network, exploration |
| REINFORCE | \(\pi(a\mid s)\) | Return Monte Carlo | Gradient variance, exploration |
| Actor-critic | Policy và \(V/Q\) | Advantage/TD error | Critic bias, actor-critic balance |
| PPO | Policy, value | Clipped ratio và advantage | Clip range, rollout freshness |
| DDPG/TD3 | Deterministic actor và Q critics | Critic gradient theo action | Overestimation, target smoothing |
| SAC | Stochastic actor và soft Q | Reward + entropy objective | Entropy temperature, twin critics |

## 13. Exploration và entropy

### 13.1. Exploration trong value-based

DQN thường dùng epsilon-greedy:

- Với xác suất \(\epsilon\), chọn action ngẫu nhiên.
- Với xác suất \(1-\epsilon\), chọn action có Q-value lớn nhất.

Có thể dùng noisy networks hoặc các phương pháp exploration sâu hơn. Nếu exploration yếu, agent có thể không phát hiện hành động tốt.

### 13.2. Exploration trong policy-based

Stochastic policy tự tạo exploration bằng cách lấy mẫu từ phân phối action. Entropy:

\[
H(\pi(\cdot\mid s))=
-\sum_a\pi(a\mid s)\log\pi(a\mid s)
\]

đo độ phân tán của policy. Entropy bonus khuyến khích policy không quá sớm trở nên tất định.

### 13.3. Exploration trong continuous control

SAC dùng entropy regularization trực tiếp trong objective. DDPG/TD3 thường thêm noise vào action khi thu thập dữ liệu, trong khi target policy smoothing của TD3 là cơ chế riêng dùng trong target calculation. Không nhầm exploration noise với target smoothing.

### 13.4. Exploration quá nhiều

Entropy cao không phải lúc nào cũng tốt. Nếu duy trì exploration quá mạnh, policy có thể không hội tụ vào hành động hiệu quả. Cần theo dõi reward, entropy, action distribution và success rate cùng nhau.

## 14. Ưu nhược điểm và cách chọn

### 14.1. Bảng quyết định

| Điều kiện bài toán | Hướng nên thử | Lý do |
|---|---|---|
| Action rời rạc, số lượng nhỏ/vừa | DQN hoặc Double DQN | Học Q cho từng action |
| Action rời rạc, muốn policy stochastic | PPO hoặc A2C | Trực tiếp học categorical policy |
| Cần baseline policy gradient đơn giản | REINFORCE | Dễ hiểu, dễ triển khai |
| Action liên tục, điều khiển ổn định | SAC hoặc TD3 | Actor-critic off-policy |
| Muốn stochastic continuous policy | SAC hoặc PPO Gaussian | Biểu diễn phân phối action |
| Môi trường lấy mẫu đắt | Thử off-policy | Tái sử dụng replay data |
| Muốn quy trình rollout đơn giản, ổn định | PPO | Clipped update và advantage |
| Có simulator song song | A2C/PPO hoặc off-policy vectorized | Tận dụng nhiều environment |

Đây là danh sách baseline hợp lý để thử, không phải thứ hạng tuyệt đối. Cần chạy trên environment đích.

### 14.2. Khi nào value-based phù hợp?

- Action space rời rạc và không quá lớn.
- Có thể ước lượng Q-value ổn định.
- Muốn tận dụng replay buffer.
- Greedy action selection phù hợp với yêu cầu.

### 14.3. Khi nào policy-based phù hợp?

- Muốn tối ưu trực tiếp stochastic policy.
- Action liên tục hoặc phân phối action có cấu trúc.
- Cần biểu diễn nhiều hành động khả dĩ trong cùng state.
- Có thể thu thập trajectory từ policy hiện tại.

### 14.4. Khi nào actor-critic phù hợp?

- Policy gradient thuần có variance quá cao.
- Cần critic để ước lượng advantage.
- Action liên tục cần actor sinh action và critic đánh giá.
- Muốn chọn giữa on-policy (A2C/PPO) và off-policy (DDPG/TD3/SAC) theo chi phí dữ liệu.

## 15. Đánh giá và so sánh thực nghiệm

### 15.1. Episode return

Tổng reward trong một episode:

\[
R_{\mathrm{episode}}=\sum_{t=0}^{T}r_t.
\]

Nên báo mean và dispersion trên nhiều evaluation episodes. Nếu reward scale khác nhau giữa environment, không so sánh trực tiếp giá trị tuyệt đối mà không chuẩn hóa hoặc nêu rõ benchmark.

### 15.2. Success rate và task-specific metrics

Ngoài return, có thể dùng:

- Success rate.
- Episode length.
- Constraint violations.
- Energy hoặc tài nguyên tiêu thụ.
- Control smoothness.
- Safety incidents.
- Latency và throughput.

Một agent reward cao nhưng vi phạm constraint nhiều có thể không phù hợp triển khai.

### 15.3. Sample efficiency

Đo số environment steps hoặc episodes cần để đạt một mức performance. Off-policy thường tái sử dụng transition nhiều lần, nhưng chi phí compute trên mỗi step có thể cao hơn.

### 15.4. Stability across seeds

DRL nhạy với random seed, initialization, environment stochasticity và hyperparameters. Chạy nhiều seeds, báo mean/std hoặc confidence intervals và đường learning curve. Không chỉ chọn seed tốt nhất.

### 15.5. Wall-clock và compute

Ghi:

- Environment steps.
- Gradient updates.
- Wall-clock time.
- Số environment workers.
- GPU/CPU và memory.
- Inference latency.
- Số lần reset và chi phí simulator.

PPO có thể dùng ít update reuse hơn DQN/SAC nhưng mỗi rollout có cấu trúc khác. So sánh theo cả environment interactions lẫn wall-clock.

### 15.6. Evaluation policy

Đánh giá trên environment seeds hoặc scenarios không dùng để tuning. Với stochastic policy, báo rõ đánh giá bằng sampling hay mean action. Với epsilon-greedy DQN, thường tắt exploration khi đánh giá nhưng cần công bố quy tắc. Không cập nhật model bằng evaluation episodes.

## 16. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| DQN reward không tăng | Exploration, target hoặc replay sai | Kiểm tra epsilon, TD target, action indexing |
| Q-value tăng rất lớn | Bootstrapping instability hoặc reward scale | Theo dõi Q, target và gradient norm |
| REINFORCE variance cao | Return dài, reward sparse | Thêm baseline, advantage hoặc GAE |
| Actor-critic policy collapse | Entropy thấp, critic sai hoặc learning rate cao | Theo dõi entropy, value loss và action distribution |
| Critic loss thấp nhưng reward thấp | Value prediction không đảm bảo policy tốt | Đánh giá return và advantage calibration |
| PPO update không ổn định | Clip range, KL hoặc advantage scale không phù hợp | Theo dõi approximate KL và clip fraction |
| DDPG/TD3 Q overestimate | Critic bias | Dùng twin critics/target smoothing |
| SAC entropy quá cao/thấp | Temperature không phù hợp | Theo dõi alpha và policy entropy |
| Agent học tốt train scenario nhưng kém test | Overfit environment seeds | Đánh giá nhiều scenario chưa thấy |
| Kết quả dao động mạnh | Ít seeds hoặc environment stochastic | Tăng seeds, báo uncertainty |
| Continuous action bị dồn biên | Tanh saturation hoặc reward scale | Kiểm tra action distribution |
| Episode truncation bị coi là terminal | Mask bootstrap sai | Tách terminated và truncated |

## 17. Ví dụ thiết kế thí nghiệm

Giả sử cần điều khiển một agent trong simulator. Environment có state vector 24 chiều, 6 hành động rời rạc, reward theo mỗi bước và terminal khi hoàn thành hoặc thất bại.

### 17.1. Baselines

1. DQN với replay buffer và target network.
2. REINFORCE với categorical policy.
3. A2C với actor-critic.
4. PPO với categorical policy.

Đây là action space rời rạc, vì vậy không cần ép DDPG/TD3/SAC continuous-control baseline vào thí nghiệm này.

### 17.2. Kiểm soát

- Cùng environment version và reward function.
- Cùng train/evaluation scenario sets.
- Cùng giới hạn environment steps.
- Tuning budget được công bố cho từng thuật toán.
- Cùng số random seeds nếu có thể.
- Tắt exploration theo protocol đã định khi evaluation.

### 17.3. Kết quả cần thu thập

| Chỉ số | DQN | REINFORCE | A2C | PPO |
|---|---|---|---|---|
| Mean episode return | Đo | Đo | Đo | Đo |
| Success rate | Đo | Đo | Đo | Đo |
| Environment steps đến ngưỡng | Đo | Đo | Đo | Đo |
| Wall-clock time | Đo | Đo | Đo | Đo |
| Peak memory | Đo | Đo | Đo | Đo |
| Mean/std qua seeds | Đo | Đo | Đo | Đo |

Các ô là số liệu cần đo, không phải kết quả giả định.

### 17.4. Cách diễn giải

- DQN có thể tận dụng replay nhưng cần theo dõi Q stability.
- REINFORCE là baseline đơn giản nhưng thường có variance cao.
- A2C dùng critic để giảm variance và cập nhật đồng bộ.
- PPO giới hạn policy update bằng clipping, thường là baseline on-policy mạnh.
- Nếu reward cao nhưng success rate thấp, reward function có thể chưa phản ánh đúng mục tiêu.

## 18. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Value-based action

Một DQN dự đoán \(Q(s,\cdot)=[1.2,0.4,2.1]\). Agent greedy chọn action nào?

### Bài 2 — TD target

Cho reward \(r=2\), discount \(\gamma=0.9\), max target Q ở state tiếp theo bằng 5 và transition chưa terminal. Tính DQN target.

### Bài 3 — Terminal mask

Với cùng dữ kiện bài 2 nhưng transition là terminal, target bằng bao nhiêu?

### Bài 4 — Policy gradient

Vì sao loss REINFORCE có dấu âm trước log-probability nhân return khi dùng optimizer minimize?

### Bài 5 — Baseline và advantage

Một state có \(V(s)=4\), action được chọn có \(Q(s,a)=6\). Tính advantage và giải thích dấu của nó.

### Bài 6 — Actor và critic

Trong actor-critic, thành phần nào sinh action? Thành phần nào ước lượng value? Vì sao actor-critic vừa có yếu tố policy-based vừa có yếu tố value-based?

### Bài 7 — On-policy và off-policy

Phân loại DQN, PPO và SAC theo cách dùng dữ liệu phổ biến. Nêu một hệ quả thực tế của khác biệt này.

### Bài 8 — Action space

Một robot cần chọn lực điều khiển liên tục trong khoảng hữu hạn. Vì sao DQN chuẩn không phải lựa chọn trực tiếp thuận tiện? Nêu hai thuật toán có thể thử.

### Bài 9 — Đánh giá

Một thuật toán đạt reward trung bình cao nhất trong một seed nhưng dao động rất lớn ở các seed khác. Vì sao không nên kết luận nó tốt nhất? Cần báo thêm những gì?

### Lời giải tự đối chiếu

**Bài 1.** Chọn action thứ ba vì \(2.1\) là Q-value lớn nhất.

**Bài 2.** \(y=2+0.9\times5=6.5\).

**Bài 3.** Transition terminal không bootstrap: \(y=2\).

**Bài 4.** Policy gradient muốn maximize expected return. Optimizer chuẩn minimize loss, nên dùng dấu âm để biến bài toán maximize thành minimize.

**Bài 5.** \(A(s,a)=Q(s,a)-V(s)=6-4=2\). Advantage dương nghĩa là action có return kỳ vọng tốt hơn baseline state-value.

**Bài 6.** Actor sinh/chọn action theo policy; critic ước lượng \(V\) hoặc \(Q\). Actor học policy trực tiếp nên là policy-based; critic học value nên là value-based.

**Bài 7.** DQN thường off-policy; PPO thường on-policy với rollout từ policy cũ được dùng trong một số epoch giới hạn; SAC off-policy. Off-policy thường tái sử dụng replay data, còn on-policy cần rollout mới thường xuyên hơn.

**Bài 8.** DQN chuẩn cần tính Q cho từng action hữu hạn rồi lấy argmax; action liên tục có vô số lựa chọn nên việc tối đa hóa trực tiếp khó. Có thể thử SAC hoặc TD3/DDPG.

**Bài 9.** Một seed không phản ánh variance do initialization và environment stochasticity. Cần nhiều seeds, mean/std hoặc confidence interval, learning curves, success rate và compute.

## 19. Checklist lựa chọn và đánh giá thuật toán DRL

- [ ] MDP, state, action, reward và terminal condition được định nghĩa rõ.
- [ ] Action space là discrete, continuous hay hybrid.
- [ ] Xác định mục tiêu episode return và metric vận hành.
- [ ] Chọn value-based, policy-based hoặc actor-critic phù hợp.
- [ ] Phân biệt on-policy và off-policy để thiết kế data collection.
- [ ] Với DQN, kiểm tra replay buffer, target network và epsilon schedule.
- [ ] Với policy gradient, kiểm tra log-probability, return và baseline.
- [ ] Với actor-critic, theo dõi actor loss, critic loss, advantage và entropy.
- [ ] Với PPO, theo dõi clip fraction và approximate KL.
- [ ] Với DDPG/TD3/SAC, kiểm tra critic targets và exploration policy.
- [ ] Tách terminated khỏi truncated khi tính bootstrap mask.
- [ ] Đánh giá trên scenario/seeds chưa dùng để tuning.
- [ ] Báo episode return, success rate và task-specific constraints.
- [ ] Đo environment steps, gradient updates, wall-clock và memory.
- [ ] Chạy nhiều random seeds và báo mean/std hoặc confidence interval.
- [ ] Không chọn thuật toán chỉ theo một seed tốt nhất.
- [ ] Ghi rõ framework, hyperparameters, environment version và evaluation policy.

**Ghi nhớ:** Value-based học \(Q(s,a)\) rồi chọn action có giá trị cao, phù hợp tự nhiên với action rời rạc như DQN. Policy-based học trực tiếp \(\pi_\theta(a\mid s)\) bằng policy gradient, như REINFORCE. Actor-critic kết hợp actor học policy và critic học value/advantage; A2C/PPO thường on-policy, DDPG/TD3/SAC thường off-policy. Hãy chọn theo action space, chi phí environment interactions, độ ổn định và mục tiêu exploration; đánh giá bằng nhiều seeds, return, success rate, sample efficiency và wall-clock. Điều quan trọng là **hiểu đại lượng mô hình học và cách đại lượng đó tạo ra hành động**, rồi mới chọn thuật toán cho environment cụ thể.
