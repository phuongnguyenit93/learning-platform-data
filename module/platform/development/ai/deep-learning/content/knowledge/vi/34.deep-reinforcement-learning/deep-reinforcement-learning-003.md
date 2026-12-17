# Q-learning với mạng nơ-ron và nguyên lý DQN

> **Chương:** Học tăng cường sâu  
> **Mô-đun:** AI_DEEP_LEARNING

Q-learning là thuật toán học tăng cường không mô hình (model-free) tìm cách ước lượng giá trị hành động: nếu agent đang ở trạng thái hiện tại và chọn một hành động, tổng phần thưởng chiết khấu kỳ vọng về sau là bao nhiêu? Với không gian trạng thái nhỏ, có thể lưu giá trị Q trong một bảng. Nhưng khi trạng thái là ảnh, cảm biến nhiều chiều hoặc biểu diễn phức tạp, bảng Q trở nên quá lớn hoặc không thể liệt kê. Deep Q-Network (DQN) giải quyết vấn đề này bằng cách dùng mạng nơ-ron xấp xỉ hàm Q.

DQN kết hợp ba thành phần cốt lõi: **Q-network** dự đoán giá trị cho các hành động, **experience replay** lưu và lấy ngẫu nhiên các chuyển tiếp đã trải nghiệm, và **target network** tạo mục tiêu Bellman chậm thay đổi hơn. Agent chọn hành động bằng chiến lược khám phá như epsilon-greedy, tương tác với môi trường, lưu kinh nghiệm và cập nhật mạng bằng temporal-difference learning.

Bài học này đi từ MDP và Bellman equation tới Q-learning, function approximation và DQN. Phần thực hành xây một DQN cho môi trường có action space rời rạc bằng PyTorch và Gymnasium, giải thích cách xử lý terminal states, target updates, overestimation và đánh giá qua nhiều seed.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả Markov Decision Process (MDP), policy, reward và return.
2. Phân biệt state-value V(s) với action-value Q(s,a).
3. Giải thích Bellman optimality equation và cập nhật Q-learning.
4. Nêu giới hạn của Q-table khi state space lớn hoặc liên tục.
5. Giải thích cách DQN dùng mạng nơ-ron để xấp xỉ Q-values.
6. Trình bày vai trò của experience replay và target network.
7. Viết TD target và Huber loss cho DQN.
8. Triển khai Q-network, replay buffer, epsilon-greedy và training loop.
9. Phân biệt terminated với truncated khi tính bootstrap target.
10. Giải thích Double DQN, Dueling DQN và Prioritized Experience Replay.
11. Đánh giá policy bằng episode returns, nhiều seed và môi trường held-out.
12. Nhận biết các lỗi phổ biến như Q-value divergence, overestimation và thiếu exploration.

## 1. Bài toán học tăng cường và MDP

### 1.1. Agent tương tác với môi trường

Trong reinforcement learning (RL), agent quan sát trạng thái, chọn hành động, nhận reward và chuyển sang trạng thái tiếp theo. Mục tiêu là học policy để tối đa hóa return tích lũy.

```text
        state s_t
Environment ─────────> Agent
     ▲                    │
     │                    │ action a_t
     │                    ▼
     └──── reward r_t, next state s_(t+1)
```

Một vòng tương tác:
1. Agent nhận observation/state hiện tại.
2. Policy chọn action.
3. Environment thực hiện action.
4. Environment trả reward, next observation và cờ kết thúc.
5. Agent lưu transition và tiếp tục.

### 1.2. Markov Decision Process

Một MDP thường được mô tả bởi bộ:

$$
(\mathcal S,\mathcal A,P,R,\gamma),
$$

trong đó:

- $\mathcal S$: tập trạng thái.
- $\mathcal A$: tập hành động.
- $P(s'|s,a)$: xác suất chuyển từ trạng thái $s$ sang $s'$ khi chọn $a$.
- $R(s,a,s')$: reward nhận được khi chuyển trạng thái.
- $\gamma\in[0,1)$: discount factor.

Tính chất Markov nói rằng trạng thái hiện tại chứa đủ thông tin cần thiết để mô tả phân phối trạng thái tiếp theo và reward, không cần toàn bộ lịch sử trước đó. Nếu observation không phải state Markov đầy đủ, bài toán có thể là partially observable; khi đó cần memory, recurrent network hoặc belief-state representation.

### 1.3. Return và discount factor

Return từ thời điểm $t$:

$$
G_t=\sum_{k=0}^{\infty}\gamma^k r_{t+k+1}.
$$

- $\gamma$ gần 0 ưu tiên reward gần.
- $\gamma$ gần 1 coi trọng reward dài hạn hơn.
- Với episodic tasks, episode có thể kết thúc trước vô hạn.
- Với continuing tasks, discount factor giúp return có giá trị hữu hạn trong nhiều thiết lập.

Reward design ảnh hưởng trực tiếp hành vi agent. Reward không phản ánh đúng mục tiêu có thể khiến agent tối ưu một shortcut hoặc hành vi ngoài ý muốn.

### 1.4. Policy

Policy $\pi(a|s)$ mô tả cách agent chọn action khi ở state $s$. Với policy xác định, action là một hàm của state; với policy ngẫu nhiên, policy trả phân phối xác suất trên action.

DQN thường học action-value function và chọn action có Q-value lớn nhất khi đánh giá greedy:

$$
\pi_{\mathrm{greedy}}(s)=\arg\max_{a\in\mathcal A}Q(s,a).
$$

Trong lúc huấn luyện, agent thường không luôn chọn greedy action mà dùng exploration strategy như epsilon-greedy để thu thập dữ liệu đa dạng.

## 2. State-value và action-value functions

### 2.1. State-value function

Với policy $\pi$, state-value là return kỳ vọng khi bắt đầu ở $s$ và tiếp tục theo policy:

$$
V^\pi(s)
=
\mathbb E_\pi[G_t\mid s_t=s].
$$

Nó trả lời: “Ở trạng thái này, policy hiện tại có thể đạt được bao nhiêu return kỳ vọng?”

### 2.2. Action-value function

Action-value:

$$
Q^\pi(s,a)
=
\mathbb E_\pi[G_t\mid s_t=s,a_t=a].
$$

Nó trả lời: “Ở trạng thái $s$, nếu chọn action $a$ trước rồi theo policy $\pi$, return kỳ vọng là bao nhiêu?”

Với action space rời rạc có $|\mathcal A|$ hành động, Q-network thường trả vector:

$$
Q_\theta(s)
=
[Q_\theta(s,a_1),\ldots,Q_\theta(s,a_{|\mathcal A|})].
$$

Từ vector này, agent có thể chọn action bằng argmax mà không cần chạy network riêng cho từng action.

### 2.3. Optimal action-value

Hàm Q tối ưu:

$$
Q^*(s,a)
=
\max_\pi Q^\pi(s,a).
$$

Nếu biết $Q^*$, policy greedy theo $Q^*$ là policy tối ưu trong các giả định MDP tương ứng:

$$
\pi^*(s)=\arg\max_a Q^*(s,a).
$$

DQN tìm cách xấp xỉ $Q^*$ bằng mạng nơ-ron có tham số $\theta$.

## 3. Bellman equation và Q-learning

### 3.1. Bellman expectation equation

Với policy $\pi$, action-value có thể viết đệ quy:

$$
Q^\pi(s,a)
=
\mathbb E_{s',r\sim P(\cdot|s,a)}
\left[
r_{t+1}
+
\gamma
\mathbb E_{a'\sim\pi(\cdot|s')}
Q^\pi(s',a')
\right].
$$

Giá trị hiện tại bằng reward nhận ngay cộng với giá trị tương lai kỳ vọng sau khi chuyển sang trạng thái mới.

### 3.2. Bellman optimality equation

Với policy tối ưu:

$$
\boxed{
Q^*(s,a)
=
\mathbb E_{s',r\sim P(\cdot|s,a)}
\left[
r+\gamma\max_{a'}Q^*(s',a')
\right]
}
$$

Nếu transition kết thúc episode theo terminal state thực sự, không còn future return nên phần bootstrap bằng 0.

Bellman equation là quan hệ tự nhất quán giữa Q-value hiện tại và reward cộng Q-value tốt nhất ở trạng thái tiếp theo.

### 3.3. Q-learning tabular update

Khi có Q-table, cập nhật một transition $(s,a,r,s',d)$:

$$
Q(s,a)\leftarrow Q(s,a)
+
\alpha
\left[
r+\gamma(1-d)\max_{a'}Q(s',a')-Q(s,a)
\right],
$$

trong đó $\alpha$ là learning rate và $d=1$ nếu transition kết thúc ở terminal state thực sự; khi đó không bootstrap từ $s'$.

Đại lượng trong ngoặc vuông:

$$
\delta
=
r+\gamma(1-d)\max_{a'}Q(s',a')-Q(s,a)
$$

được gọi là temporal-difference (TD) error. Nó đo chênh lệch giữa target Bellman và ước lượng hiện tại.

Q-learning là off-policy: target dùng hành động greedy tốt nhất ở trạng thái tiếp theo, dù hành động thực tế được chọn khi thu thập dữ liệu có thể là exploratory action.

### 3.4. Vì sao Q-table không đủ?

Q-table cần lưu một giá trị cho mỗi cặp state-action. Nếu state là ảnh 84×84×3, số trạng thái có thể có là cực lớn. Nếu state là vector liên tục, không thể lập bảng cho mọi giá trị.

Các vấn đề:
- Bộ nhớ tăng theo số state-action.
- Mẫu quan sát thưa, khó tổng quát sang state gần nhau.
- State liên tục cần discretization, dễ mất thông tin.
- Không tận dụng cấu trúc không gian hoặc thời gian của input.

Function approximation thay Q-table bằng hàm tham số hóa:

$$
Q_\theta(s,a)\approx Q^*(s,a).
$$

Với neural network, các trạng thái tương tự có thể chia sẻ biểu diễn và tham số, giúp tổng quát hóa qua những trạng thái chưa gặp chính xác.

## 4. Deep Q-Network

### 4.1. Q-network

DQN dùng mạng nơ-ron nhận state và trả Q-values cho toàn bộ discrete actions:

$$
Q_\theta(s,\cdot)=f_\theta(s)\in\mathbb R^{|\mathcal A|}.
$$

Nếu state là vector, có thể dùng MLP. Nếu state là ảnh, thường dùng CNN để trích feature không gian rồi Linear layer dự đoán Q-values.

Mạng không nhận action làm input trong kiến trúc DQN cơ bản; nó xuất Q-value cho mọi action cùng lúc. Trong training, chọn Q-value tương ứng action đã thực hiện bằng gather/indexing.

### 4.2. TD target của DQN

Dùng target network với tham số $\theta^-$ để tạo target:

$$
\boxed{
y
=
r+
\gamma(1-d)
\max_{a'}Q_{\theta^-}(s',a')
}
$$

trong đó $d=1$ nếu transition kết thúc ở terminal state thực sự, và $d=0$ nếu còn được phép bootstrap.

TD error:

$$
\delta=y-Q_\theta(s,a).
$$

Loss có thể dùng mean squared error:

$$
\mathcal L(\theta)
=
\mathbb E_{\mathcal D}
\left[
(y-Q_\theta(s,a))^2
\right],
$$

với $\mathcal D$ là phân phối transition được lấy từ replay buffer.

### 4.3. Huber loss

DQN thường dùng Huber loss để giảm nhạy với TD errors lớn:

$$
L_\kappa(\delta)=
\begin{cases}
\frac12\delta^2,&|\delta|\leq\kappa,\\
\kappa(|\delta|-\frac12\kappa),&|\delta|>\kappa.
\end{cases}
$$

Khi $\kappa=1$, đây là dạng Smooth L1 thường dùng trong PyTorch. Huber loss là quadratic gần 0 và linear ở vùng error lớn, giúp cập nhật ổn định hơn trong một số tình huống.

### 4.4. Ba thành phần ổn định DQN

**Q-network (online network):** được cập nhật bằng gradient descent để giảm TD loss.

**Target network:** bản sao chậm thay đổi của online network, dùng tạo target. Sau một khoảng bước, có thể hard-copy weights từ online network sang target network. Một số biến thể dùng soft update.

**Experience replay buffer:** lưu transitions rồi lấy mini-batch ngẫu nhiên để huấn luyện. Điều này giảm tương quan tuần tự giữa các mẫu và cho phép tái sử dụng kinh nghiệm.

Ba thành phần không bảo đảm hội tụ trong mọi bài toán function approximation, nhưng là các kỹ thuật nền tảng giúp DQN thực tế hơn.

## 5. Experience replay

### 5.1. Transition buffer

Một transition thường lưu:

$$
(s_t,a_t,r_{t+1},s_{t+1},terminated_t).
$$

Replay buffer có dung lượng hữu hạn. Khi đầy, transition cũ nhất bị thay bằng transition mới. Mỗi lần tối ưu, lấy ngẫu nhiên một batch để tạo TD targets.

### 5.2. Vì sao cần replay?

Dữ liệu RL đến theo chuỗi thời gian, nên các transition liên tiếp thường tương quan mạnh. Nếu cập nhật mạng trên các mẫu liên tiếp:
- Gradient có thể dao động theo một trajectory.
- Mạng dễ quên kinh nghiệm trước đó.
- Phân phối mini-batch không đa dạng.
- Việc tối ưu có thể bất ổn.

Random replay giúp trộn kinh nghiệm từ nhiều thời điểm và giảm tương quan trong batch. Replay cũng tăng sample efficiency vì một transition có thể được dùng nhiều lần.

### 5.3. Replay không làm dữ liệu độc lập hoàn toàn

Các transitions trong buffer vẫn có thể phụ thuộc nhau do cùng environment, policy hoặc episode. Random sampling chỉ giảm tương quan theo thứ tự gần nhau; nó không tạo ra dữ liệu độc lập hoàn toàn.

Cần theo dõi:
- Buffer warm-up trước khi train.
- Tỷ lệ sample reuse.
- Mức độ đa dạng state/action.
- Tỷ lệ terminal transitions.
- Buffer size và phân phối tuổi của transitions.

### 5.4. Uniform replay

Uniform replay lấy mỗi transition với xác suất như nhau. Đây là baseline đơn giản và dễ triển khai.

Một hạn chế là các transition ít thông tin vẫn được lấy thường xuyên, còn transition có TD error lớn có thể không được lấy đủ. Prioritized replay là một mở rộng có thể ưu tiên mẫu theo TD error; nó được trình bày ở phần sau.

## 6. Target network

### 6.1. Vì sao không dùng cùng một mạng cho prediction và target?

Nếu dùng cùng online network để dự đoán $Q_\theta(s,a)$ và tạo target $\max Q_\theta(s',a')$, mỗi lần cập nhật $\theta$ làm thay đổi cả prediction lẫn target. Mục tiêu di chuyển liên tục có thể gây dao động hoặc divergence.

Target network giữ tham số $\theta^-$ cố định trong một khoảng thời gian:

$$
y_t=r+\gamma(1-d)\max_{a'}Q_{\theta^-}(s',a').
$$

### 6.2. Hard update

Sau mỗi $C$ bước tối ưu:

$$
\theta^-\leftarrow\theta.
$$

C là target update interval. Nếu cập nhật quá thường xuyên, target thay đổi nhanh; nếu quá thưa, target có thể lỗi thời. Giá trị phù hợp phụ thuộc environment, optimizer và tốc độ học.

### 6.3. Soft update

Một số thuật toán dùng Polyak averaging:

$$
\theta^-\leftarrow
\tau\theta+(1-\tau)\theta^-,
\qquad 0<\tau\ll1.
$$

Target network cập nhật nhẹ ở mỗi bước. Đây là một lựa chọn thay cho hard update; không nên đồng thời áp dụng cả hai mà không có chủ đích.

### 6.4. Target network không phải frozen feature extractor

Target network không được cập nhật bằng gradient optimizer, nhưng vẫn nhận bản sao hoặc trung bình tham số từ online network theo lịch. Nó là mục tiêu chậm thay đổi, không phải mô hình cố định suốt quá trình huấn luyện.

## 7. Khám phá bằng epsilon-greedy

### 7.1. Nguyên lý

Epsilon-greedy:
- Với xác suất $\epsilon$, chọn action ngẫu nhiên.
- Với xác suất $1-\epsilon$, chọn action có Q-value lớn nhất.

$$
a_t=
\begin{cases}
\text{random action},&u<\epsilon,\\
\arg\max_a Q_\theta(s_t,a),&u\geq\epsilon.
\end{cases}
$$

$\epsilon$ lớn khuyến khích exploration; $\epsilon$ nhỏ tăng exploitation.

### 7.2. Epsilon decay

Một lịch giảm thường dùng:

$$
\epsilon_t
=
\epsilon_{\min}
+
(\epsilon_{\max}-\epsilon_{\min})
\exp(-t/\tau_\epsilon).
$$

Ban đầu agent khám phá nhiều; theo thời gian giảm dần exploration nhưng vẫn giữ một mức tối thiểu.

Nếu epsilon giảm quá nhanh, agent có thể mắc kẹt ở policy kém trước khi khám phá đủ. Nếu giảm quá chậm, agent tiếp tục chọn random actions và hiệu năng đánh giá thấp.

### 7.3. Exploration và evaluation

Khi đánh giá policy, thường đặt epsilon = 0 để đo greedy policy. Không dùng training return có exploration làm kết quả đánh giá cuối.

Có thể đánh giá với một số seed môi trường khác nhau và báo mean/std. Nếu môi trường có randomness đáng kể, một episode đơn lẻ không đủ kết luận.

## 8. DQN training algorithm

Một vòng huấn luyện cơ bản:

1. Khởi tạo online Q-network và target network cùng weights.
2. Khởi tạo replay buffer.
3. Reset environment.
4. Chọn action bằng epsilon-greedy.
5. Thực hiện action và nhận reward, next state, terminated/truncated.
6. Lưu transition vào replay buffer.
7. Khi buffer đủ warm-up và có batch, lấy random mini-batch.
8. Tính online Q(s,a) cho action đã thực hiện.
9. Tính target Bellman bằng target network.
10. Tối ưu Huber/TD loss.
11. Cập nhật target network theo interval.
12. Giảm epsilon theo số environment steps.
13. Lặp đến budget hoặc tiêu chí dừng đã định.

Pseudo-code:

```text
initialize online Qθ
initialize target Qθ- ← Qθ
initialize replay buffer D

for each episode:
    s ← reset environment
    while episode not finished:
        choose a using epsilon-greedy(Qθ, s)
        execute a; observe r, s', terminated, truncated
        store (s, a, r, s', terminated) in D

        if D has enough samples:
            sample minibatch from D
            y ← r + gamma * (1 - terminated) * max Qθ-(s')
            update θ to minimize Huber(y, Qθ(s,a))

        periodically set θ- ← θ
        s ← s'
```

Lưu ý pseudo-code lưu cờ terminated để quyết định bootstrap. Với time-limit truncation, có thể tiếp tục bootstrap từ final observation nếu truncation chỉ do giới hạn thời gian bên ngoài MDP. Nếu giới hạn thời gian là một phần định nghĩa task và trạng thái đó thực sự terminal, hãy xử lý theo semantics của environment.

## 9. Triển khai DQN bằng PyTorch và Gymnasium

Ví dụ dưới đây dùng state vector và action space rời rạc. Nó phù hợp với các môi trường điều khiển đơn giản có observation là vector số. Với ảnh, cần thay MLP bằng CNN và cân nhắc frame stacking, image normalization cùng replay memory tối ưu hơn.

### 9.1. Q-network dạng MLP

```python
import random
from collections import deque, namedtuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

import gymnasium as gym


env = gym.make("CartPole-v1")


class QNetwork(nn.Module):
    def __init__(self, state_dim, num_actions, hidden_dim=128):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_actions),
        )

    def forward(self, states):
        return self.layers(states)
```

Output có shape [batch_size, num_actions]. Mỗi phần tử là Q-value ước lượng cho một action. Không áp dụng softmax vì Q-values không phải xác suất.

### 9.2. Replay buffer

```python
Transition = namedtuple(
    "Transition",
    ["state", "action", "reward", "next_state", "terminated"],
)


class ReplayBuffer:
    def __init__(self, capacity):
        self.memory = deque(maxlen=capacity)

    def push(
        self,
        state,
        action,
        reward,
        next_state,
        terminated,
    ):
        # Copy để tránh observation buffer của environment bị tái sử dụng.
        self.memory.append(
            Transition(
                np.array(state, copy=True),
                int(action),
                float(reward),
                np.array(next_state, copy=True),
                bool(terminated),
            )
        )

    def sample(self, batch_size):
        return random.sample(self.memory, batch_size)

    def __len__(self):
        return len(self.memory)
```

Với observation là ảnh uint8, nên giữ dạng uint8 trong replay buffer để tiết kiệm RAM rồi chuyển float/normalize khi lấy batch. Ví dụ trên giữ generic NumPy arrays và giả định state vector.

### 9.3. Epsilon-greedy action selection

```python
@torch.no_grad()
def select_action(
    state,
    q_network,
    num_actions,
    epsilon,
    device,
):
    if random.random() < epsilon:
        return random.randrange(num_actions)

    state_tensor = torch.as_tensor(
        np.asarray(state),
        dtype=torch.float32,
        device=device,
    ).unsqueeze(0)

    q_values = q_network(state_tensor)
    return int(q_values.argmax(dim=1).item())


def epsilon_by_step(
    step,
    epsilon_start=1.0,
    epsilon_end=0.05,
    decay_steps=50_000,
):
    fraction = np.exp(-step / decay_steps)
    return epsilon_end + (epsilon_start - epsilon_end) * fraction
```

Action space trong ví dụ là Discrete. Với continuous action space, không thể lấy argmax trên một danh sách action hữu hạn một cách trực tiếp; cần thuật toán khác như DDPG, TD3 hoặc SAC.

### 9.4. Một bước tối ưu DQN

```python
def optimize_dqn(
    q_network,
    target_network,
    optimizer,
    replay_buffer,
    batch_size,
    gamma,
    device,
    max_grad_norm=10.0,
):
    if len(replay_buffer) < batch_size:
        return None

    transitions = replay_buffer.sample(batch_size)
    batch = Transition(*zip(*transitions))

    states = torch.as_tensor(
        np.stack(batch.state),
        dtype=torch.float32,
        device=device,
    )
    actions = torch.as_tensor(
        batch.action,
        dtype=torch.long,
        device=device,
    ).unsqueeze(1)
    rewards = torch.as_tensor(
        batch.reward,
        dtype=torch.float32,
        device=device,
    )
    next_states = torch.as_tensor(
        np.stack(batch.next_state),
        dtype=torch.float32,
        device=device,
    )
    terminated = torch.as_tensor(
        batch.terminated,
        dtype=torch.float32,
        device=device,
    )

    # Qθ(s,a): chỉ lấy Q-value của action đã thực hiện.
    current_q = q_network(states).gather(1, actions).squeeze(1)

    # Target không nhận gradient.
    with torch.no_grad():
        next_q = target_network(next_states).max(dim=1).values
        target_q = rewards + gamma * (1.0 - terminated) * next_q

    loss = F.smooth_l1_loss(current_q, target_q)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    nn.utils.clip_grad_norm_(
        q_network.parameters(),
        max_grad_norm,
    )
    optimizer.step()

    return float(loss.detach().item())
```

Đoạn code giả định next_state là observation hợp lệ để bootstrap. Với transition terminated, hệ số bootstrap bằng 0. Với truncated do time limit ngoài MDP, vẫn bootstrap từ final observation. Khi dùng vectorized autoreset environments, phải lấy final_observation từ info thay vì observation đã reset nếu API trả observation mới sau auto-reset.

### 9.5. Khởi tạo mạng và optimizer

```python
device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

# env được tạo ở ví dụ Q-network phía trên.
state_dim = env.observation_space.shape[0]
num_actions = env.action_space.n

q_network = QNetwork(
    state_dim=state_dim,
    num_actions=num_actions,
).to(device)

target_network = QNetwork(
    state_dim=state_dim,
    num_actions=num_actions,
).to(device)

target_network.load_state_dict(q_network.state_dict())
target_network.eval()

for parameter in target_network.parameters():
    parameter.requires_grad = False

optimizer = torch.optim.Adam(
    q_network.parameters(),
    lr=1e-3,
)

replay_buffer = ReplayBuffer(capacity=100_000)
```

Trong ví dụ này, env là một Gymnasium environment đã được tạo trước. Cần kiểm tra observation shape, dtype, scale và action space trước khi khởi tạo network.

### 9.6. Training loop

```python
def train_dqn(
    env,
    q_network,
    target_network,
    optimizer,
    replay_buffer,
    device,
    num_episodes=500,
    batch_size=64,
    gamma=0.99,
    learning_starts=1_000,
    target_update_interval=1_000,
    seed=None,
):
    if target_update_interval < 1:
        raise ValueError("target_update_interval phải lớn hơn 0")

    q_network.train()
    target_network.eval()

    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        env.action_space.seed(seed)

    num_actions = env.action_space.n
    global_step = 0
    episode_returns = []
    recent_losses = []

    for episode in range(num_episodes):
        state, info = env.reset(
            seed=seed if episode == 0 else None
        )
        episode_return = 0.0

        while True:
            epsilon = epsilon_by_step(global_step)
            action = select_action(
                state,
                q_network,
                num_actions,
                epsilon,
                device,
            )

            next_state, reward, terminated, truncated, info = env.step(action)

            replay_buffer.push(
                state,
                action,
                reward,
                next_state,
                terminated,
            )

            state = next_state
            episode_return += float(reward)
            global_step += 1

            if (
                global_step >= learning_starts
                and len(replay_buffer) >= batch_size
            ):
                loss = optimize_dqn(
                    q_network,
                    target_network,
                    optimizer,
                    replay_buffer,
                    batch_size,
                    gamma,
                    device,
                )
                if loss is not None:
                    recent_losses.append(loss)

            if global_step % target_update_interval == 0:
                target_network.load_state_dict(
                    q_network.state_dict()
                )

            if terminated or truncated:
                break

        episode_returns.append(episode_return)

    return {
        "episode_returns": episode_returns,
        "losses": recent_losses,
        "environment_steps": global_step,
    }
```

Để chạy, gọi hàm với env đã tạo ở phần khởi tạo:

```python
result = train_dqn(
    env=env,
    q_network=q_network,
    target_network=target_network,
    optimizer=optimizer,
    replay_buffer=replay_buffer,
    device=device,
    seed=42,
)

env.close()
```

Các giá trị hyperparameters chỉ là điểm khởi đầu minh họa, không phải cấu hình bảo đảm hội tụ. Cần điều chỉnh theo môi trường, reward scale, observation và compute budget. Với một số môi trường, cần nhiều environment steps hơn đáng kể.

Trong ví dụ, target update interval được đếm theo environment steps (`global_step`), không phải số optimizer updates. Khi báo cáo thí nghiệm, cần ghi rõ đơn vị đếm này vì hai cách cập nhật có thể tạo lịch target khác nhau nếu số gradient updates trên mỗi environment step thay đổi.

### 9.7. Evaluation policy

Khi đánh giá, không dùng random exploration. Chạy greedy policy trên các episode độc lập:

```python
@torch.no_grad()
def evaluate_dqn(
    env,
    q_network,
    device,
    num_episodes=10,
    seed=1_000,
):
    q_network.eval()
    returns = []

    for episode in range(num_episodes):
        state, info = env.reset(seed=seed + episode)
        episode_return = 0.0

        while True:
            action = select_action(
                state,
                q_network,
                env.action_space.n,
                epsilon=0.0,
                device=device,
            )
            state, reward, terminated, truncated, info = env.step(action)
            episode_return += float(reward)

            if terminated or truncated:
                break

        returns.append(episode_return)

    return {
        "mean_return": float(np.mean(returns)),
        "std_return": float(np.std(returns)),
        "returns": returns,
    }
```

Tạo evaluation environment riêng:

```python
eval_env = gym.make("CartPole-v1")
evaluation = evaluate_dqn(
    eval_env,
    q_network,
    device,
    num_episodes=20,
)
eval_env.close()
```

Nên dùng seed cố định cho từng evaluation episode và lặp toàn bộ quá trình huấn luyện với nhiều training seeds. Báo mean/std trên nhiều episodes. Không chọn checkpoint hoặc hyperparameters dựa trên test environment nếu test được dùng làm đánh giá cuối.

## 10. Double DQN: giảm overestimation

### 10.1. Vấn đề max operator

DQN target dùng:

$$
\max_{a'}Q_{\theta^-}(s',a').
$$

Nếu các Q estimates có noise, phép max có xu hướng chọn action được ước lượng cao quá mức. Điều này có thể tạo overestimation bias.

### 10.2. Double DQN target

Double DQN tách lựa chọn action và đánh giá action:
- Online network chọn action tốt nhất.
- Target network đánh giá Q-value của action đó.

$$
a^*
=
\arg\max_{a'}Q_\theta(s',a'),
$$

$$
\boxed{
y_{\mathrm{Double}}
=
r+\gamma(1-d)
Q_{\theta^-}(s',a^*)
}
$$

Trong code:

```python
with torch.no_grad():
    next_actions = q_network(next_states).argmax(
        dim=1,
        keepdim=True,
    )
    next_q = target_network(next_states).gather(
        1,
        next_actions,
    ).squeeze(1)

    target_q = rewards + gamma * (1.0 - terminated) * next_q
```

Đây là phần thay thế cho cách lấy max trực tiếp trên target network trong optimize_dqn. Không dùng cả hai target cùng lúc.

Double DQN giảm một nguồn overestimation nhưng không loại bỏ mọi sai số value estimation hoặc vấn đề exploration.

## 11. Dueling DQN và Prioritized Experience Replay

### 11.1. Dueling architecture

Dueling DQN tách Q-value thành:
- State value $V(s)$: mức tốt của trạng thái.
- Advantage $A(s,a)$: lợi thế tương đối của hành động trong trạng thái đó.

Một cách kết hợp:

$$
Q(s,a)
=
V(s)+
A(s,a)
-
\frac{1}{|\mathcal A|}
\sum_{a'}A(s,a').
$$

Trừ trung bình advantage giúp định danh decomposition. Dueling architecture hữu ích khi nhiều action có giá trị tương tự trong một state, nhưng không phải môi trường nào cũng cải thiện.

### 11.2. Prioritized Experience Replay (PER)

PER lấy mẫu transition theo độ lớn TD error. Một xác suất thường dùng:

$$
P(i)
=
\frac{p_i^\alpha}
{\sum_jp_j^\alpha},
\qquad
p_i=|\delta_i|+\varepsilon.
$$

$\alpha$ điều khiển mức độ ưu tiên:
- $\alpha=0$: uniform replay.
- $\alpha$ lớn hơn: transition có priority cao được lấy thường xuyên hơn.

Lấy mẫu không đồng đều gây bias; PER dùng importance-sampling weights:

$$
w_i=
\left(
\frac{1}{N}\frac{1}{P(i)}
\right)^\beta,
$$

thường được chuẩn hóa để ổn định. $\beta$ có thể tăng dần về 1 trong quá trình huấn luyện.

PER có thể tăng sample efficiency nhưng tốn công quản lý priority và có nguy cơ tập trung quá mức vào outliers/noisy transitions. TD error lớn không phải lúc nào cũng có nghĩa mẫu hữu ích.

### 11.3. Các mở rộng khác

Một số cải tiến thường được kết hợp trong Rainbow DQN:
- Double DQN.
- Dueling network.
- Prioritized replay.
- Multi-step returns.
- Distributional value learning.
- Noisy networks cho exploration.

Mỗi thành phần giải quyết một vấn đề khác nhau. Khi ablation, nên thêm từng thành phần để biết cải thiện đến từ đâu thay vì thay đổi tất cả cùng lúc.

## 12. Các giới hạn của DQN

### 12.1. Action space rời rạc

DQN cơ bản cần tính argmax trên tập action hữu hạn. Với continuous action spaces, việc tìm $\arg\max_a Q(s,a)$ thường khó; các thuật toán actor-critic như DDPG, TD3 hoặc SAC phù hợp hơn.

### 12.2. Partial observability

Nếu observation hiện tại không chứa đủ thông tin trạng thái, Q-network feed-forward có thể không phân biệt được hai tình huống có cùng observation nhưng lịch sử khác nhau. Có thể cần frame stacking, recurrent Q-network hoặc belief-state estimator.

### 12.3. Reward hacking và reward sparsity

Reward quá thưa khiến agent khó biết hành động nào dẫn đến thành công. Reward shaping có thể giúp, nhưng nếu không bảo toàn mục tiêu tối ưu, agent có thể học hành vi ngoài ý muốn. Cần đánh giá trajectory và hành vi thực, không chỉ episode return.

### 12.4. Sample efficiency và chi phí tương tác

DQN có thể cần rất nhiều environment steps. Nếu tương tác thật tốn kém hoặc nguy hiểm, cần simulator đáng tin cậy, offline RL hoặc phương pháp khác. Simulator mismatch có thể khiến policy học tốt trong mô phỏng nhưng thất bại ngoài thực tế.

### 12.5. Function approximation instability

Neural network, bootstrapping và off-policy learning kết hợp có thể gây bất ổn:
- Q-values tăng không kiểm soát.
- TD loss dao động hoặc NaN.
- Policy thoái hóa về một action.
- Kết quả rất nhạy với seed.
- Replay buffer chứa dữ liệu từ policy quá cũ.

Target network và replay giúp giảm một phần vấn đề, không bảo đảm hội tụ với mọi cấu hình.

## 13. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Q-values tăng rất lớn | Reward scale, bootstrap hoặc target update không ổn định | Kiểm tra reward, gamma, target và gradient clipping |
| TD loss dao động mạnh | Learning rate cao, replay ít đa dạng | Giảm LR, tăng warm-up và kiểm tra buffer |
| Agent luôn chọn một action | Exploration thấp hoặc Q-values lệch | Kiểm tra epsilon schedule và action mapping |
| Agent không học | Replay chưa đủ mẫu hoặc reward không hữu ích | Kiểm tra buffer, reward và environment interaction |
| Mẫu terminal vẫn bootstrap | Không mask terminal target | Nhân future Q bằng (1 - terminated) |
| Truncation bị coi là terminal | Dùng done gộp cho mọi trường hợp | Phân biệt terminated và truncated theo MDP |
| Target thay đổi quá nhanh | Target network copy quá thường xuyên | Tăng interval hoặc thử soft update |
| Q-value target bị overestimate | Max operator chọn estimate cao nhiễu | Thử Double DQN |
| Evaluation tốt một lần, kém lần khác | Environment stochastic hoặc seed variance | Nhiều episodes và training seeds |
| Loss giảm nhưng reward không tăng | TD objective chưa tạo policy hữu ích | Đánh giá greedy policy và exploration |
| RAM tăng nhanh | Replay lưu ảnh float32 | Lưu uint8, frame compression hoặc memory optimization |
| Kết quả train tốt, deployment kém | Observation/reward mismatch hoặc simulator gap | Kiểm tra domain shift và evaluation environment |

## 14. Thiết kế thí nghiệm và đánh giá DQN

### 14.1. Metrics

Nên báo:
- Episode return trung bình và độ lệch chuẩn.
- Median return và quantiles khi phân phối lệch.
- Success rate hoặc task-specific score.
- Environment steps để đạt ngưỡng hiệu năng.
- Sample efficiency: return theo số transitions đã thu thập.
- Wall-clock training time và inference latency.
- Q-value statistics, TD loss và epsilon theo thời gian.

Training loss không thay thế evaluation return. DQN tối ưu TD consistency; mục tiêu triển khai là hành vi của policy trong environment.

### 14.2. Nhiều seeds

RL thường có variance lớn theo:
- Neural network initialization.
- Environment randomness.
- Replay sampling.
- Exploration trajectory.
- Nondeterministic kernels.

Chạy nhiều independent training seeds, báo mean/median và uncertainty. Không chỉ báo seed tốt nhất. Khi so sánh thuật toán, dùng cùng evaluation protocol và ngân sách environment steps.

### 14.3. Ablation

Có thể so sánh:
- DQN không replay vs replay.
- Không target network vs target network.
- Hard update intervals khác nhau.
- Huber loss vs MSE.
- DQN vs Double DQN.
- Uniform vs prioritized replay.
- MLP vs CNN hoặc Dueling architecture.

Một ablation nên thay đổi một yếu tố có chủ đích, giữ các yếu tố khác cố định để giải thích kết quả.

### 14.4. Đánh giá an toàn

Với môi trường robot, điều khiển hoặc hệ thống có tác động thật:
- Bắt đầu trong simulator hoặc sandbox.
- Xác định giới hạn hành động và điều kiện dừng.
- Đánh giá worst-case episodes và failure modes.
- Có baseline controller hoặc fallback.
- Không đưa policy chưa được kiểm tra trực tiếp vào hệ thống có rủi ro.

## 15. Checklist triển khai

### MDP và environment
- [ ] Xác định observation/state, action space và reward.
- [ ] Kiểm tra action space có rời rạc không.
- [ ] Hiểu semantics của terminated và truncated.
- [ ] Xác định discount factor và episode horizon.
- [ ] Kiểm tra observation shape, dtype và normalization.

### DQN components
- [ ] Q-network trả đúng số Q-values bằng số actions.
- [ ] Replay buffer lưu state, action, reward, next state và terminal flag.
- [ ] Warm-up buffer trước khi optimize.
- [ ] Target network khởi tạo từ online network.
- [ ] Target network không nhận optimizer gradients.
- [ ] Epsilon schedule đủ exploration.
- [ ] TD target mask terminal đúng.

### Optimization
- [ ] Loss và gradient có giá trị hữu hạn.
- [ ] Theo dõi Q-value scale và TD errors.
- [ ] Chọn learning rate, batch size và target interval bằng validation.
- [ ] Lưu checkpoint, config, seed và environment version.
- [ ] Đánh giá greedy policy riêng với training exploration.

### Đánh giá
- [ ] Nhiều training seeds.
- [ ] Nhiều evaluation episodes.
- [ ] Báo return và sample efficiency.
- [ ] So sánh cùng environment steps/compute budget.
- [ ] Kiểm tra failure modes và domain shift.
- [ ] Có baseline và ablation.

## 16. Bài tập tự kiểm tra

### Bài 1 — Q-value và policy

Giải thích khác nhau giữa $V^\pi(s)$ và $Q^\pi(s,a)$. Vì sao DQN dự đoán Q-values cho tất cả discrete actions thay vì chỉ một scalar?

### Bài 2 — Bellman target

Một transition có reward $r=2$, discount $\gamma=0.9$, maximum next-state Q-value bằng 5 và không terminal. Tính target Q-learning. Nếu transition là terminal, target thay đổi thế nào?

### Bài 3 — TD error

Q hiện tại của action đã chọn là 4.3, còn target Bellman là 5.1. Tính TD error. Dấu của TD error nói gì về ước lượng hiện tại?

### Bài 4 — Experience replay

Vì sao lấy mini-batch ngẫu nhiên từ replay buffer thường ổn định hơn cập nhật trên các transition liên tiếp? Nêu một giới hạn của replay.

### Bài 5 — Target network

Nếu online network được dùng đồng thời để tạo prediction và target, điều gì xảy ra với mục tiêu khi weights cập nhật? Target network giảm vấn đề này ra sao?

### Bài 6 — Terminated và truncated

Một episode dừng vì đạt terminal state của task; một episode khác dừng do time limit của wrapper. Vì sao hai trường hợp có thể cần bootstrap mask khác nhau?

### Bài 7 — Double DQN

DQN dùng max Q-value từ target network. Double DQN tách action selection và action evaluation thế nào? Vấn đề nào được giảm?

### Bài 8 — Đọc learning curve

Một agent có TD loss giảm đều nhưng episode return không tăng sau 200.000 environment steps. Nêu ít nhất bốn giả thuyết và các kiểm tra tương ứng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** $V^\pi(s)$ là return kỳ vọng khi bắt đầu từ state và theo policy; $Q^\pi(s,a)$ là return khi chọn action $a$ trước rồi theo policy. DQN cần so sánh các action để chọn argmax nên dự đoán vector Q-values.

**Bài 2:** Non-terminal target là $2+0.9(5)=6.5$. Nếu terminal thật, bootstrap bằng 0 nên target chỉ còn reward 2.

**Bài 3:** $\delta=5.1-4.3=0.8$. TD error dương nghĩa target lớn hơn estimate hiện tại; cập nhật gradient sẽ có xu hướng tăng Q-value cho cặp state-action đó.

**Bài 4:** Random sampling trộn transitions từ nhiều thời điểm, giảm tương quan cục bộ và tái sử dụng kinh nghiệm. Replay không loại bỏ mọi phụ thuộc, có thể chứa dữ liệu cũ hoặc phân phối không còn phù hợp với policy hiện tại.

**Bài 5:** Target thay đổi mỗi khi online weights đổi, tạo moving target và có thể gây dao động. Target network giữ bản sao chậm thay đổi, cập nhật theo interval hoặc soft update.

**Bài 6:** Terminal state thực sự không còn future return nên không bootstrap. Time-limit truncation có thể chỉ là giới hạn bên ngoài MDP; nếu final observation còn thuộc trajectory và task tiếp tục về mặt MDP, nên bootstrap từ nó. Cần theo đúng semantics environment.

**Bài 7:** Online network chọn $a^*=\arg\max_a Q_\theta(s',a)$; target network đánh giá $Q_{\theta^-}(s',a^*)$. Tách lựa chọn và đánh giá giúp giảm overestimation do max operator.

**Bài 8:** Có thể reward mapping sai, action mapping sai, epsilon decay quá nhanh, target mask sai, Q-network output shape sai, replay buffer thiếu đa dạng, reward quá thưa hoặc evaluation chưa đúng. Kiểm tra trajectories, random-policy baseline, Q-value ranges, epsilon, terminal flags, replay samples và greedy action behavior.

</details>

## 17. Tài liệu tham khảo

- [Playing Atari with Deep Reinforcement Learning](https://arxiv.org/abs/1312.5602): công trình DQN đầu tiên kết hợp deep neural networks và Q-learning.
- [Human-level control through deep reinforcement learning](https://www.nature.com/articles/nature14236): DQN với experience replay và target network trên Atari.
- [Deep Reinforcement Learning with Double Q-learning](https://arxiv.org/abs/1509.06461): Double DQN và giảm overestimation.
- [Dueling Network Architectures for Deep Reinforcement Learning](https://arxiv.org/abs/1511.06581): tách state value và action advantage.
- [Prioritized Experience Replay](https://arxiv.org/abs/1511.05952): lấy mẫu replay theo priority và importance weights.
- [Gymnasium Documentation](https://gymnasium.farama.org/): API môi trường, reset, step, terminated và truncated.
- [PyTorch Documentation](https://pytorch.org/docs/stable/index.html): neural networks, autograd và optimization.

## Tổng kết

Q-learning cập nhật action-value theo reward hiện tại cộng giá trị tốt nhất của trạng thái tiếp theo. DQN thay Q-table bằng neural network để xấp xỉ Q-values trên state space lớn, đồng thời dùng experience replay để lấy mini-batches ít tương quan hơn và target network để giữ Bellman targets ổn định trong một khoảng thời gian.

Một DQN thực tế cần phối hợp Q-network, replay buffer, target updates và exploration schedule. Khi triển khai phải mask terminal transitions đúng, phân biệt truncation với termination, theo dõi cả TD loss lẫn episode returns và đánh giá qua nhiều seeds. Double DQN, Dueling DQN và Prioritized Replay là các mở rộng giải quyết những hạn chế khác nhau; cần kiểm tra bằng ablation trên cùng environment và ngân sách.

