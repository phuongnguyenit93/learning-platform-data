# Mô hình hóa trạng thái, hành động, phần thưởng và chính sách

Học tăng cường sâu (deep reinforcement learning, DRL) nghiên cứu cách một tác nhân (agent) học hành vi thông qua tương tác với môi trường (environment). Ở mỗi bước, agent nhận thông tin về tình huống hiện tại, chọn hành động, nhận phần thưởng và quan sát tình huống tiếp theo. Mục tiêu là học một chính sách (policy) giúp tối đa hóa tổng phần thưởng dài hạn.

Bốn khái niệm nền tảng của bài toán là **trạng thái (state)**, **hành động (action)**, **phần thưởng (reward)** và **chính sách (policy)**. Chúng xác định agent biết gì, có thể làm gì, môi trường phản hồi ra sao và agent quyết định như thế nào. Deep learning được dùng để biểu diễn policy, value function hoặc mô hình môi trường khi không gian trạng thái/hành động lớn và khó lập bảng.

Bài học thuộc chương **Học tăng cường sâu** của mô-đun **AI_DEEP_LEARNING**. Nội dung đi từ mô hình Markov Decision Process (MDP), phân biệt state với observation, thiết kế reward và return, đến policy network và ví dụ actor–critic bằng PyTorch.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả vòng tương tác agent–environment.
2. Phân biệt state, observation, action, reward và next state.
3. Biểu diễn bài toán bằng Markov Decision Process.
4. Giải thích khi nào cần mô hình POMDP hoặc lịch sử quan sát.
5. Phân biệt action space rời rạc và liên tục.
6. Diễn giải reward tức thời, return và discount factor.
7. Phân biệt episodic và continuing tasks.
8. Giải thích policy tất định và policy ngẫu nhiên.
9. Mô tả policy network, value function và actor–critic.
10. Thiết kế reward có mục tiêu và tránh một số dạng reward hacking.
11. Thu thập trajectory và xử lý đúng episode termination/truncation.
12. Triển khai một policy và actor–critic cơ bản bằng PyTorch.

## 2. Vòng tương tác agent–environment

### 2.1. Các thành phần

Một bài toán reinforcement learning (RL) có hai phía:

- **Agent:** hệ thống ra quyết định và học từ kinh nghiệm.
- **Environment:** hệ thống mà agent tương tác, phản hồi bằng trạng thái tiếp theo và reward.

Vòng tương tác cơ bản:

~~~text
              State / Observation s_t
                       │
                       ▼
                 ┌─────────┐
                 │  Agent  │
                 │ Policy  │
                 └────┬────┘
                      │
                  Action a_t
                      │
                      ▼
               ┌─────────────┐
               │ Environment │
               └──────┬──────┘
                      │
            ┌─────────┴─────────┐
            ▼                   ▼
       Reward r_(t+1)     Next state s_(t+1)
            │                   │
            └─────────┬─────────┘
                      ▼
                 Agent learns
~~~

Ở thời điểm \(t\), agent nhận state hoặc observation, chọn action \(a_t\), rồi environment chuyển sang tình huống tiếp theo và trả reward \(r_{t+1}\). Agent lặp lại quá trình này để tạo thành một trajectory.

### 2.2. Trajectory

Một trajectory có thể viết:

\[
\tau=(s_0,a_0,r_1,s_1,a_1,r_2,\ldots,s_T).
\]

Nếu agent chỉ quan sát \(o_t\), trajectory thực tế lưu observation:

\[
\tau=(o_0,a_0,r_1,o_1,\ldots,o_T).
\]

Trajectory là chuỗi kinh nghiệm được dùng để đánh giá policy hoặc cập nhật tham số. Trong môi trường episodic, trajectory thường kết thúc khi episode terminal. Trong môi trường continuing, có thể thu thập các đoạn rollout hữu hạn từ quá trình tương tác kéo dài.

### 2.3. Ví dụ thực tế

| Ứng dụng | State/observation | Action | Reward có thể dùng |
|---|---|---|---|
| Robot di chuyển | Vị trí, vận tốc, cảm biến | Góc quay, tốc độ bánh xe | Tiến gần mục tiêu, tránh va chạm |
| Game | Vị trí nhân vật, màn chơi | Di chuyển, nhảy, tương tác | Điểm, hoàn thành nhiệm vụ |
| Điều khiển năng lượng | Nhu cầu, trạng thái pin | Mức sạc/xả | Chi phí thấp, đáp ứng nhu cầu |
| Điều phối giao thông | Mật độ xe, hàng chờ | Thời lượng đèn | Giảm thời gian chờ |
| Khuyến nghị tuần tự | Lịch sử tương tác, ngữ cảnh | Chọn nội dung | Mức độ hữu ích dài hạn |

Reward trong bảng chỉ là ví dụ khái niệm. Khi triển khai, cần xác định đơn vị, thời điểm đo, ràng buộc an toàn và cách đánh đổi giữa các mục tiêu.

## 3. Markov Decision Process (MDP)

### 3.1. Định nghĩa

Một MDP thường được biểu diễn bằng bộ:

\[
\mathcal{M}=(\mathcal{S},\mathcal{A},P,R,\gamma,\rho_0).
\]

Trong đó:

- \(\mathcal{S}\): tập trạng thái.
- \(\mathcal{A}\): tập hành động.
- \(P(s'|s,a)\): xác suất chuyển sang trạng thái \(s'\) khi ở \(s\) và thực hiện \(a\).
- \(R(s,a,s')\) hoặc \(R(s,a)\): hàm reward.
- \(\gamma\in[0,1]\): discount factor.
- \(\rho_0\): phân phối trạng thái ban đầu, nếu bài toán có reset.

Một số tài liệu dùng bộ MDP khác nhau, chẳng hạn gộp reward vào transition distribution hoặc bỏ \(\rho_0\) khỏi định nghĩa. Điều quan trọng là mô tả đủ dynamics, reward và điều kiện khởi tạo để bài toán rõ ràng.

### 3.2. Tính chất Markov

State có tính Markov nếu tương lai độc lập với quá khứ khi đã biết state hiện tại và action:

\[
P(s_{t+1}\mid s_t,a_t,s_{t-1},a_{t-1},\ldots)
=
P(s_{t+1}\mid s_t,a_t).
\]

Điều này không có nghĩa state chỉ chứa một con số hoặc observation hiện tại luôn đủ. State cần giữ đủ thông tin liên quan để dự đoán phân phối tương lai theo mô hình.

Ví dụ, vị trí robot đơn lẻ có thể chưa đủ nếu dynamics phụ thuộc vận tốc. State có thể cần cả vị trí và vận tốc.

### 3.3. State và observation

- **State \(s_t\):** mô tả đầy đủ tình trạng của environment theo mô hình.
- **Observation \(o_t\):** thông tin mà agent thực sự nhận được.

Trong một môi trường fully observable, observation có thể chính là state. Trong môi trường partially observable, observation chỉ phản ánh một phần state.

Ví dụ, robot có state nội tại gồm vị trí, vận tốc và trạng thái động cơ, nhưng camera chỉ cung cấp hình ảnh. Agent không trực tiếp nhìn thấy toàn bộ state.

### 3.4. Partially Observable Markov Decision Process (POMDP)

POMDP mô hình hóa tình huống agent không quan sát đầy đủ state. Một cách biểu diễn phổ biến bổ sung observation model:

\[
O(o_t\mid s_t)
\]

vào mô hình chuyển trạng thái và reward.

Agent có thể dùng lịch sử:

\[
h_t=(o_0,a_0,r_1,\ldots,o_t)
\]

hoặc belief state:

\[
b_t(s)=P(s_t=s\mid h_t)
\]

để tóm tắt niềm tin về state hiện tại. Recurrent networks, Transformer hoặc state estimator có thể giúp xây dựng representation từ lịch sử.

Không nên gọi mọi bài toán có input ảnh là POMDP theo mặc định; điều quyết định là observation có đủ để xác định trạng thái Markov của môi trường hay không.

## 4. State representation

### 4.1. Vector state

Với bài toán có số biến nhỏ, state có thể là vector:

\[
s_t=[x_t,v_t,\theta_t,\omega_t,\ldots].
\]

Ví dụ trong điều khiển con lắc, state có thể chứa góc, vận tốc góc và vị trí xe. Cần chuẩn hóa đơn vị hoặc scale các feature khi chênh lệch biên độ lớn.

### 4.2. Image observation

Trong game hoặc robotics, observation có thể là ảnh:

\[
o_t\in\mathbb{R}^{C\times H\times W}.
\]

CNN hoặc Vision Transformer có thể trích xuất feature từ ảnh. Nếu một frame không đủ thể hiện chuyển động, có thể stack nhiều frame hoặc dùng mô hình tuần tự.

### 4.3. Sequential state

Với chuỗi cảm biến, state representation có thể bao gồm cửa sổ lịch sử:

\[
s_t=[x_{t-L+1},\ldots,x_t].
\]

Temporal CNN, RNN hoặc Transformer có thể học representation từ chuỗi. Cần bảo đảm cửa sổ chỉ dùng dữ liệu đã có tại thời điểm ra quyết định nếu inference là online.

### 4.4. Chuẩn hóa và xử lý state

Các bước thường gặp:

- Kiểm tra giá trị thiếu, NaN và Inf.
- Chuẩn hóa feature liên tục bằng thống kê train.
- Mã hóa biến categorical.
- Giữ mask cho feature thiếu.
- Clip hoặc scale feature có outlier theo quy tắc rõ.
- Không dùng thông tin tương lai để tạo state hiện tại.

Với observation ảnh, có thể chuẩn hóa pixel theo range phù hợp. Với state vector, cần lưu mean/std preprocessing cùng policy checkpoint.

## 5. Action space

### 5.1. Hành động rời rạc

Action space rời rạc:

\[
\mathcal{A}=\{0,1,\ldots,n-1\}.
\]

Ví dụ:

- Game: trái, phải, nhảy, đứng yên.
- Robot: chọn một trong các primitive actions.
- Điều phối: chọn một pha đèn.
- Khuyến nghị: chọn một item từ tập ứng viên.

Policy có thể xuất logits cho từng action rồi dùng categorical distribution.

### 5.2. Hành động liên tục

Action space liên tục có thể là:

\[
a_t\in\mathbb{R}^{d}.
\]

Ví dụ: lực điều khiển, góc lái, vận tốc hoặc mức công suất. Policy có thể dự đoán tham số của Gaussian:

\[
\pi_\theta(a|s)=
\mathcal{N}(\mu_\theta(s),\Sigma_\theta(s)).
\]

Có thể dùng tanh để giới hạn action trong khoảng hợp lệ, nhưng khi tính log-probability phải tính đến biến đổi và hiệu chỉnh Jacobian tương ứng nếu tối ưu policy gradient trên action sau tanh.

### 5.3. Action constraints và action masks

Một số trạng thái chỉ cho phép một tập action hợp lệ. Ví dụ, agent không thể chọn một hành động game nếu chưa mở khóa, hoặc hệ thống điều khiển không thể chọn lệnh vượt giới hạn thiết bị.

Có thể áp dụng action mask trước softmax để các action không hợp lệ có xác suất bằng 0. Cần bảo đảm mỗi state có ít nhất một action hợp lệ; nếu tất cả logits bị mask, softmax sẽ không hợp lệ.

### 5.4. Action và actuator

Action mà policy xuất ra có thể khác lệnh thực tế được actuator thực thi do giới hạn vật lý, saturation, delay hoặc safety controller. Nếu environment nhận action đã clip nhưng log lại lưu action chưa clip, dữ liệu huấn luyện có thể không phản ánh đúng transition. Nên ghi rõ action policy, action sau constraint và action thực thi.

## 6. Reward và mục tiêu dài hạn

### 6.1. Reward tức thời

Reward \(r_{t+1}\) là tín hiệu phản hồi sau hành động. Nó có thể là:

- Scalar dương khi đạt mục tiêu.
- Scalar âm khi vi phạm hoặc tốn chi phí.
- Zero trong phần lớn bước nếu reward sparse.
- Vector nhiều thành phần trước khi được kết hợp thành scalar objective.

Trong MDP chuẩn, agent tối ưu kỳ vọng return được xác định từ reward. Nếu bài toán có nhiều mục tiêu, cách kết hợp reward cần phản ánh rõ ưu tiên và ràng buộc.

### 6.2. Return

Với episodic task có horizon \(T\), discounted return từ thời điểm \(t\):

\[
G_t=
\sum_{k=0}^{T-t-1}\gamma^k r_{t+k+1}.
\]

Nếu task continuing, tổng có thể kéo dài vô hạn:

\[
G_t=
\sum_{k=0}^{\infty}\gamma^k r_{t+k+1}.
\]

Khi \(\gamma<1\) và reward bị chặn, discounted return thường hội tụ.

### 6.3. Discount factor

\[
0\leq\gamma\leq1.
\]

- \(\gamma\) nhỏ: agent ưu tiên reward gần.
- \(\gamma\) lớn: agent quan tâm nhiều hơn đến reward dài hạn.
- \(\gamma=0\): chỉ reward tức thời được tính.
- \(\gamma\) gần 1: cần chú ý variance và horizon hiệu dụng.

Không có một giá trị gamma tối ưu cho mọi bài toán. Lựa chọn phụ thuộc thời gian tác động của action và mục tiêu vận hành.

### 6.4. Episodic và continuing tasks

**Episodic task** có điểm kết thúc tự nhiên, như hoàn thành một màn chơi hoặc một lần robot thực hiện nhiệm vụ.

**Continuing task** không có terminal state tự nhiên, như điều khiển hệ thống vận hành liên tục. Khi huấn luyện, có thể cắt rollout theo độ dài hữu hạn; việc cắt đoạn để thu thập dữ liệu không đồng nghĩa environment đã kết thúc.

### 6.5. Reward shaping

Reward shaping thêm tín hiệu phụ để giúp agent học nhanh hơn, chẳng hạn thưởng tiến gần mục tiêu hoặc phạt tiêu thụ năng lượng.

Một dạng shaping có tính chất bảo toàn optimal policy trong một số giả định MDP là potential-based shaping:

\[
F(s,a,s')=\gamma\Phi(s')-\Phi(s),
\]

và:

\[
R'(s,a,s')=R(s,a,s')+F(s,a,s').
\]

Tính chất bảo toàn phụ thuộc cách định nghĩa potential, discount và điều kiện biên. Reward shaping tùy ý có thể làm thay đổi mục tiêu tối ưu.

### 6.6. Reward hacking

Reward hacking xảy ra khi agent tìm cách đạt reward cao theo công thức nhưng không thực hiện mục tiêu thật. Ví dụ, robot được thưởng khi gần điểm đích có thể học cách đứng sát một vùng mà không hoàn thành thao tác.

Cách giảm rủi ro:

- Thiết kế reward gắn với kết quả thực tế.
- Đưa constraint an toàn vào environment hoặc controller.
- Kiểm tra trajectory, không chỉ tổng reward.
- Đánh giá bằng metric độc lập với reward huấn luyện.
- Thử các tình huống ngoài phân phối train.
- Có human review cho hành vi có rủi ro.

## 7. Policy (chính sách)

### 7.1. Định nghĩa

Policy mô tả cách agent chọn action từ state:

\[
\pi(a|s)=P(a_t=a\mid s_t=s).
\]

Với policy ngẫu nhiên, \(\pi(a|s)\) là phân phối xác suất trên action space. Với policy tất định:

\[
a=\mu(s).
\]

Policy là thành phần quyết định hành vi của agent. Trong DRL, policy thường được biểu diễn bằng neural network có tham số \(\theta\).

### 7.2. Stochastic policy

Với action rời rạc, policy network xuất logits:

\[
z_\theta(s)\in\mathbb{R}^{|\mathcal{A}|},
\]

rồi softmax:

\[
\pi_\theta(a|s)=
\frac{\exp(z_{\theta,a}(s))}
{\sum_{a'}\exp(z_{\theta,a'}(s))}.
\]

Policy ngẫu nhiên cho phép exploration bằng cách lấy mẫu action theo phân phối. Trong quá trình đánh giá, có thể chọn action có xác suất cao nhất nếu protocol yêu cầu deterministic evaluation, nhưng cần báo rõ.

### 7.3. Deterministic policy

Với action liên tục, policy có thể trực tiếp xuất action:

\[
a_t=\mu_\theta(s_t).
\]

Deterministic policy thường cần cơ chế exploration riêng trong training, ví dụ thêm noise vào action. Action cuối phải được giới hạn theo action space và safety constraints.

### 7.4. Policy network

Một policy network vector-input đơn giản:

~~~text
State vector s_t
      │
      ▼
   Linear + ReLU
      │
      ▼
   Linear + ReLU
      │
      ▼
  Action logits
      │
      ▼
 Categorical policy
      │
      ▼
    Sample a_t
~~~

Với ảnh, có thể thay phần Linear đầu bằng CNN encoder. Với chuỗi thời gian, có thể dùng recurrent hoặc attention-based encoder.

### 7.5. Exploration và exploitation

- **Exploration:** thử hành động để thu thập thông tin và tìm hành vi tốt hơn.
- **Exploitation:** chọn hành động hiện được ước lượng là tốt nhất.

Policy stochastic, entropy bonus, epsilon-greedy hoặc noise injection là một số cơ chế hỗ trợ exploration. Exploration quá ít có thể khiến agent mắc kẹt ở chiến lược kém; exploration quá nhiều có thể làm training không ổn định hoặc gây hành vi nguy hiểm trong môi trường thật.

## 8. Value function và quan hệ với policy

### 8.1. State-value function

Value function đánh giá tổng reward kỳ vọng khi bắt đầu ở state và tiếp tục theo policy:

\[
V^\pi(s)
=
\mathbb{E}_\pi[G_t\mid s_t=s].
\]

Nó trả lời câu hỏi: nếu đang ở state này và tiếp tục theo policy hiện tại, agent kỳ vọng nhận được bao nhiêu return?

### 8.2. Action-value function

Action-value function:

\[
Q^\pi(s,a)
=
\mathbb{E}_\pi[G_t\mid s_t=s,a_t=a].
\]

Nó đánh giá giá trị của việc chọn action \(a\) ở state \(s\), rồi tiếp tục theo policy.

### 8.3. Advantage

Advantage đo action tốt hơn hay kém hơn baseline state value:

\[
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s).
\]

Nếu advantage dương, action có return kỳ vọng cao hơn mức trung bình theo policy ở state đó. Advantage thường được dùng để giảm variance trong policy-gradient updates.

### 8.4. Actor–critic

Actor–critic kết hợp:

- **Actor:** policy network \(\pi_\theta(a|s)\), chọn action.
- **Critic:** value network \(V_\phi(s)\) hoặc Q network, ước lượng giá trị.

Actor dùng tín hiệu advantage hoặc TD error để cập nhật policy; critic học dự đoán return/value. Hai mạng có thể dùng encoder chung hoặc tham số riêng.

~~~text
                   State s_t
                       │
              ┌────────┴────────┐
              ▼                 ▼
          Actor πθ           Critic Vφ
              │                 │
          Action a_t        Value V(s_t)
              │                 │
              ▼                 │
          Environment           │
              │                 │
          Reward, next state ────┘
                    │
                    ▼
              Advantage / TD error
                    │
             Update actor + critic
~~~

### 8.5. Bellman expectation equation

Với policy \(\pi\), state-value function thỏa:

\[
V^\pi(s)=
\mathbb{E}_{a\sim\pi,s'\sim P}
\left[
R(s,a,s')+\gamma V^\pi(s')
\right].
\]

Đây là quan hệ đệ quy giữa value hiện tại và reward cộng value tương lai. Nó là nền tảng của temporal-difference learning và nhiều thuật toán actor–critic.

## 9. Cài đặt policy rời rạc bằng PyTorch

### 9.1. Policy network

~~~python
import torch
import torch.nn as nn
from torch.distributions import Categorical


class DiscretePolicy(nn.Module):
    def __init__(self, state_dim, num_actions, hidden_dim=128):
        super().__init__()

        self.network = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_actions),
        )

    def distribution(self, states, action_mask=None):
        logits = self.network(states)

        if action_mask is not None:
            if action_mask.shape != logits.shape:
                raise ValueError("action_mask phải cùng shape với logits")
            action_mask = action_mask.to(device=logits.device, dtype=torch.bool)

            if not action_mask.any(dim=-1).all():
                raise ValueError("Mỗi state phải có ít nhất một action hợp lệ")

            logits = logits.masked_fill(~action_mask, float("-inf"))

        return Categorical(logits=logits)

    def act(self, states, action_mask=None, deterministic=False):
        distribution = self.distribution(states, action_mask)

        if deterministic:
            actions = distribution.logits.argmax(dim=-1)
        else:
            actions = distribution.sample()

        log_prob = distribution.log_prob(actions)
        return actions, log_prob


policy = DiscretePolicy(state_dim=4, num_actions=2)
states = torch.randn(8, 4)

actions, log_probs = policy.act(states)
print(actions.shape, log_probs.shape)
~~~

`Categorical` nhận logits và tự chuẩn hóa bằng softmax khi tính xác suất. Khi có action mask, các action không hợp lệ được gán logit âm vô hạn trước khi tạo distribution.

### 9.2. Tính entropy của policy

Entropy đo mức độ phân tán của phân phối action:

\[
H(\pi(\cdot|s))
=
-\sum_a\pi(a|s)\log\pi(a|s).
\]

Entropy cao thường biểu thị policy còn phân tán; entropy thấp biểu thị policy tập trung vào ít action. Entropy bonus có thể khuyến khích exploration, nhưng entropy cao không đồng nghĩa hành vi tốt.

~~~python
distribution = policy.distribution(states)
entropy = distribution.entropy()
print(entropy.shape)
~~~

## 10. Actor–critic và policy-gradient bằng PyTorch

Ví dụ dưới đây minh họa một actor–critic cho observation vector và action rời rạc. Actor tạo categorical policy; critic dự đoán \(V(s)\). Rollout được thu thập từ một episode và cập nhật bằng Monte Carlo returns.

### 10.1. Mô hình actor–critic

~~~python
import torch
import torch.nn as nn
from torch.distributions import Categorical


class ActorCritic(nn.Module):
    def __init__(self, state_dim, num_actions, hidden_dim=128):
        super().__init__()

        self.encoder = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.Tanh(),
        )

        self.actor = nn.Linear(hidden_dim, num_actions)
        self.critic = nn.Linear(hidden_dim, 1)

    def forward(self, states):
        features = self.encoder(states)
        logits = self.actor(features)
        values = self.critic(features).squeeze(-1)
        return logits, values

    def sample_action(self, state):
        logits, value = self.forward(state)
        distribution = Categorical(logits=logits)
        action = distribution.sample()

        return (
            action,
            distribution.log_prob(action),
            distribution.entropy(),
            value,
        )


model = ActorCritic(state_dim=4, num_actions=2)
~~~

### 10.2. Thu thập một episode bằng Gymnasium

~~~python
import gymnasium as gym
import torch


env = gym.make("CartPole-v1")
state, info = env.reset()

log_probs = []
entropies = []
values = []
rewards = []
terminated_flags = []

done = False

while not done:
    state_tensor = torch.as_tensor(
        state,
        dtype=torch.float32,
    ).unsqueeze(0)

    action, log_prob, entropy, value = model.sample_action(state_tensor)

    next_state, reward, terminated, truncated, info = env.step(
        int(action.item())
    )

    log_probs.append(log_prob.squeeze(0))
    entropies.append(entropy.squeeze(0))
    values.append(value.squeeze(0))
    rewards.append(float(reward))
    terminated_flags.append(bool(terminated))

    state = next_state
    done = terminated or truncated

env.close()
~~~

Gymnasium trả về hai cờ kết thúc:

- `terminated`: episode kết thúc theo điều kiện terminal của task.
- `truncated`: episode bị cắt bởi giới hạn bên ngoài, chẳng hạn time limit.

Hai trường hợp này khác nhau khi bootstrap value. Nếu episode kết thúc tự nhiên (`terminated=True`), return không cộng value sau terminal. Nếu chỉ bị truncation, state tiếp theo vẫn có thể có giá trị tương lai và cần bootstrap nếu dùng value-based target.

### 10.3. Tính discounted returns có bootstrap

~~~python
def discounted_returns(rewards, terminated_flags, bootstrap_value, gamma):
    """
    bootstrap_value: scalar value ở state cuối nếu rollout bị truncation.
                     Dùng 0 nếu episode terminated tự nhiên.
    """
    running_return = bootstrap_value
    returns = []

    for reward, terminated in zip(
        reversed(rewards),
        reversed(terminated_flags),
    ):
        if terminated:
            running_return = 0.0

        running_return = reward + gamma * running_return
        returns.append(running_return)

    returns.reverse()
    return torch.tensor(returns, dtype=torch.float32)


if terminated:
    bootstrap_value = 0.0
else:
    # Trường hợp truncated: bootstrap từ observation cuối.
    final_state_tensor = torch.as_tensor(
        state,
        dtype=torch.float32,
    ).unsqueeze(0)

    with torch.no_grad():
        _, final_value = model(final_state_tensor)

    bootstrap_value = float(final_value.item())


returns = discounted_returns(
    rewards=rewards,
    terminated_flags=terminated_flags,
    bootstrap_value=bootstrap_value,
    gamma=0.99,
)
~~~

Trong ví dụ một episode, nếu `terminated=True`, bootstrap bằng 0. Nếu `truncated=True` mà chưa terminal, dùng critic tại observation cuối. Với rollout cắt giữa một continuing task, cũng cần bootstrap thay vì xem điểm cắt là terminal.

### 10.4. Tính actor và critic losses

~~~python
log_probs_tensor = torch.stack(log_probs)
entropies_tensor = torch.stack(entropies)
values_tensor = torch.stack(values)

returns = returns.to(values_tensor.device)
advantages = returns - values_tensor.detach()

actor_loss = -(log_probs_tensor * advantages).mean()
critic_loss = nn.functional.mse_loss(values_tensor, returns)

entropy_coefficient = 0.01
total_loss = (
    actor_loss
    + 0.5 * critic_loss
    - entropy_coefficient * entropies_tensor.mean()
)

optimizer = torch.optim.Adam(model.parameters(), lr=3e-4)
optimizer.zero_grad(set_to_none=True)
total_loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()
~~~

Actor loss khuyến khích tăng log-probability của các action có advantage dương và giảm log-probability của action có advantage âm. Critic loss huấn luyện value prediction gần return. Entropy bonus giúp policy duy trì mức exploration nhất định.

Ví dụ này dùng Monte Carlo return cho một episode nên gradient có thể có variance lớn. Các thuật toán thực tế thường dùng rollout theo batch, advantage estimation như GAE, value bootstrap và nhiều bước cập nhật.

### 10.5. Giới hạn của ví dụ

- Observation được giả định là vector có kích thước 4.
- Action space là discrete với 2 action.
- Không có action mask.
- Dùng một episode cho một lần cập nhật.
- Chưa có vectorized environments hoặc replay buffer.
- Reward là reward có sẵn từ environment; chưa thiết kế reward shaping.
- Chưa đánh giá nhiều seed hoặc nhiều episode.

Đây là ví dụ để hiểu state, action, reward, policy và value cùng tương tác trong một vòng học, không phải cấu hình benchmark hay lời khẳng định về hiệu quả huấn luyện.

## 11. Thiết kế reward và kiểm tra hành vi

### 11.1. Viết reward từ mục tiêu

Trước khi code reward, mô tả mục tiêu bằng ngôn ngữ vận hành. Ví dụ với robot:

- Hoàn thành mục tiêu trong giới hạn thời gian.
- Không va chạm.
- Tiêu thụ năng lượng thấp.
- Chuyển động mượt.

Một reward tổng hợp có thể là:

\[
r_t=
w_g r_{\mathrm{goal}}
-w_c c_{\mathrm{collision}}
-w_e c_{\mathrm{energy}}
-w_s c_{\mathrm{smoothness}}.
\]

Các trọng số phải phản ánh mức ưu tiên. Nếu collision là vi phạm nghiêm trọng, chỉ phạt nhẹ có thể khiến agent chấp nhận va chạm để đạt reward khác.

### 11.2. Reward scale

Reward quá lớn hoặc quá nhỏ có thể làm optimization khó ổn định. Cần kiểm tra phân phối reward:

- Mean và standard deviation.
- Min/max và quantiles.
- Tỷ lệ reward zero.
- Số lần nhận reward terminal.
- Reward theo episode và theo giai đoạn.

Reward scaling hoặc normalization có thể hỗ trợ tối ưu, nhưng phải ghi rõ vì nó thay đổi scale của return và có thể ảnh hưởng hyperparameters.

### 11.3. Reward delay và sparse reward

Sparse reward chỉ xuất hiện khi đạt một mốc quan trọng. Điều này có thể khiến agent khó biết action nào góp phần tạo kết quả.

Một số hướng xử lý:

- Curriculum learning.
- Demonstrations hoặc imitation warm start.
- Exploration bonus.
- Potential-based reward shaping.
- Goal-conditioned policy.
- Hierarchical RL hoặc subgoals.

Mỗi phương pháp thêm giả định hoặc cơ chế riêng; cần đánh giá xem agent có học đúng hành vi mục tiêu hay chỉ tối ưu proxy.

### 11.4. Kiểm tra reward hacking

Không chỉ xem tổng reward. Cần xem:

- Video/trajectory hoặc log hành động.
- Số lần vi phạm constraint.
- Thành công theo định nghĩa độc lập.
- Hành vi ở edge cases.
- Kết quả khi reward component bị thay đổi.
- Khác biệt giữa training reward và evaluation metric.

Nếu agent đạt reward cao nhưng không đạt mục tiêu thật, cần sửa objective hoặc environment.

## 12. Đánh giá policy

### 12.1. Episode return

Với mỗi episode \(i\), tính:

\[
G^{(i)}=\sum_{t=0}^{T_i-1}\gamma^t r_{t+1}.
\]

Báo cáo mean return và độ biến thiên qua nhiều episode. Với environment stochastic, một episode đơn lẻ không đủ để kết luận.

### 12.2. Success rate

Nếu task có điều kiện thành công rõ, báo cáo:

\[
\operatorname{SuccessRate}
=
\frac{\text{Số episode thành công}}
{\text{Tổng số episode đánh giá}}.
\]

Cần định nghĩa success độc lập với reward nếu reward có thể bị hack.

### 12.3. Safety và constraint metrics

Tùy bài toán, theo dõi:

- Collision rate.
- Constraint violation rate.
- Số lần vượt action bounds.
- Energy consumption.
- Latency và deadline misses.
- Recovery sau perturbation.
- Tỷ lệ episode kết thúc do failure.

### 12.4. Deterministic và stochastic evaluation

Policy stochastic có thể được đánh giá bằng sampling nhiều lần. Một số benchmark dùng deterministic action như argmax hoặc mean action. Cần công bố:

- Có sampling action hay không.
- Seed của environment.
- Số episode.
- Có render hay không.
- Cách xử lý time limit.
- Checkpoint được chọn bằng validation hay test.

### 12.5. Nhiều seed và uncertainty

Nên đánh giá nhiều training seeds để xem độ ổn định giữa các lần khởi tạo. Báo mean và standard deviation hoặc confidence interval theo protocol. Không chọn seed tốt nhất rồi chỉ báo cáo seed đó.

## 13. Các lỗi thường gặp

**Nhầm state với observation.** Observation chỉ là thông tin agent nhận được; state theo MDP cần đủ tính Markov.

**Thiết kế state thiếu biến quan trọng.** Chẳng hạn chỉ dùng vị trí mà bỏ vận tốc khi dynamics phụ thuộc vận tốc.

**Dùng reward chỉ phản ánh proxy.** Agent có thể tối ưu proxy mà không hoàn thành mục tiêu thật.

**Chọn gamma tùy tiện.** Discount factor phải phù hợp horizon và tác động dài hạn.

**Không phân biệt terminal và truncation.** Truncation do time limit không nhất thiết là trạng thái kết thúc tự nhiên; bootstrap có thể cần thiết.

**Coi action policy là action thực thi.** Actuator có thể clip hoặc biến đổi action. Log cả action được chọn và action thực tế.

**Bỏ qua action constraints.** Policy có thể chọn lệnh không hợp lệ nếu không mask hoặc xử lý tại environment.

**Chỉ dùng deterministic action trong training.** Điều này có thể làm exploration yếu đối với policy cần stochastic sampling.

**Tối ưu entropy quá mạnh.** Policy có thể duy trì hành vi ngẫu nhiên quá lâu và không hội tụ vào chiến lược hữu ích.

**Chỉ đánh giá bằng training reward.** Cần success, safety và metric độc lập với reward.

**Đánh giá bằng một episode.** Kết quả có thể phụ thuộc seed và stochasticity của environment.

**Dùng dữ liệu tương lai trong state.** Đây là leakage, đặc biệt với time-series control hoặc forecasting.

## 14. Bài tập thực hành

### Bài 1. Xác định MDP

Một robot di chuyển trên mặt phẳng để đến mục tiêu và tránh chướng ngại vật.

1. Đề xuất state vector.
2. Liệt kê action space rời rạc hoặc liên tục.
3. Đề xuất reward gồm ít nhất hai thành phần.
4. Nêu một điều kiện terminal.
5. Chỉ ra một yếu tố khiến observation không đầy đủ.

### Bài 2. Phân biệt state và observation

Camera robot chỉ cung cấp ảnh hiện tại, trong khi state nội tại của môi trường còn có vận tốc robot và trạng thái động cơ.

1. Đâu là state, đâu là observation?
2. Vì sao ảnh đơn lẻ có thể không thỏa tính Markov?
3. Đề xuất cách đưa lịch sử vào policy.

### Bài 3. Tính return

Một trajectory có reward lần lượt:

\[
r_1=1,\quad r_2=2,\quad r_3=3
\]

với \(\gamma=0.9\).

1. Tính \(G_0\).
2. Tính \(G_1\).
3. Nếu gamma giảm, reward xa trong tương lai ảnh hưởng thế nào?

### Bài 4. Chọn policy representation

Một game có 5 hành động rời rạc. Một robot có 2 action liên tục là lực và góc lái.

1. Policy output phù hợp cho từng bài toán.
2. Với action rời rạc, dùng phân phối nào?
3. Với action liên tục, có thể dùng phân phối nào?
4. Nêu cách xử lý action bounds.

### Bài 5. Phân biệt terminated và truncated

Một environment kết thúc khi robot va chạm, nhưng cũng có time limit 500 bước.

1. Trường hợp va chạm tương ứng cờ nào?
2. Trường hợp chạm time limit nhưng robot chưa va chạm tương ứng cờ nào?
3. Khi tính value target ở truncation, vì sao có thể cần bootstrap từ state cuối?

### Bài 6. Thiết kế đánh giá policy

Thiết kế protocol đánh giá policy cho một môi trường điều khiển. Nêu episode count, seeds, return, success rate, safety metrics, deterministic/stochastic mode và cách chọn checkpoint.

### Gợi ý tự đối chiếu

**Bài 1.**

State có thể gồm vị trí, vận tốc, hướng, vận tốc góc và khoảng cách đến vật cản. Action có thể là lực liên tục hoặc tập lệnh trái/phải/tiến/dừng. Reward có thể thưởng tiến gần mục tiêu và phạt va chạm/tiêu thụ năng lượng. Terminal khi đạt mục tiêu hoặc va chạm. Camera chỉ cung cấp ảnh nên có thể không quan sát trực tiếp vận tốc hay trạng thái động cơ.

**Bài 2.**

State đầy đủ gồm ảnh hoặc trạng thái môi trường cùng vận tốc và động cơ; observation chỉ là ảnh camera. Ảnh đơn lẻ không thể suy ra đầy đủ chuyển động tức thời trong mọi tình huống. Có thể stack frame, dùng RNN/Transformer hoặc state estimator.

**Bài 3.**

\[
G_0=1+0.9(2)+0.9^2(3)=5.23.
\]

\[
G_1=2+0.9(3)=4.7.
\]

Gamma nhỏ làm reward xa trong tương lai giảm ảnh hưởng nhanh hơn.

**Bài 4.**

Game dùng 5 logits và categorical distribution. Robot có thể dùng Gaussian policy với vector mean và standard deviation cho hai chiều action. Có thể dùng tanh squashing hoặc clip action theo bounds; nếu dùng tanh trong policy gradient, phải xử lý log-probability sau biến đổi đúng cách.

**Bài 5.**

Va chạm là `terminated=True`. Hết time limit mà task chưa terminal là `truncated=True`. Ở truncation, môi trường có thể tiếp tục nếu không bị giới hạn ghi episode; bootstrap value từ state cuối giúp không xem điểm cắt kỹ thuật là terminal thật.

**Bài 6.**

Dùng nhiều training seeds và một tập evaluation seeds cố định. Mỗi checkpoint chạy số episode đủ lớn; báo mean/std return, success rate, collision/constraint violations và episode length. Chọn checkpoint bằng validation, khóa cấu hình rồi báo test. Nêu policy sampling hay deterministic và xử lý truncation nhất quán.

## 15. Checklist mô hình hóa RL

- **Xác định agent và environment:** mô tả vòng tương tác và điều kiện reset.
- **Định nghĩa state:** đủ thông tin cho dynamics theo giả định Markov.
- **Xác định observation:** phân biệt thông tin thực sự agent nhìn thấy với state đầy đủ.
- **Chọn action space:** discrete, continuous hoặc hybrid; ghi bounds và constraints.
- **Định nghĩa transition:** mô tả dynamics hoặc simulator.
- **Thiết kế reward:** đơn vị, thời điểm, scale, mục tiêu và constraint.
- **Chọn discount factor:** phù hợp horizon và mức quan tâm reward dài hạn.
- **Xác định terminal semantics:** phân biệt terminated với truncated.
- **Chọn policy:** stochastic/deterministic và cách exploration.
- **Chọn representation:** MLP, CNN, recurrent network hoặc Transformer tùy state.
- **Chọn value estimator:** V(s), Q(s,a) hoặc actor–critic nếu thuật toán cần.
- **Thu thập trajectory:** log state/observation, action, reward, next state và cờ kết thúc.
- **Đánh giá hành vi:** return, success, safety, constraint và robustness.
- **Tái lập:** lưu environment version, state/action schema, reward config, seed và checkpoint.

**Ghi nhớ:** State mô tả tình trạng của environment; observation là phần thông tin agent thực sự nhận được. Action là quyết định được gửi đến environment, reward phản hồi mức độ phù hợp tức thời, còn policy quy định cách chọn action. MDP mô tả transition và reward theo giả định Markov; POMDP cần xử lý thông tin quan sát không đầy đủ. DRL dùng neural networks để biểu diễn policy và value function, thường kết hợp thành actor–critic. Một bài toán tốt cần định nghĩa rõ state, action, reward, discount và terminal semantics, rồi đánh giá policy bằng return, success và safety trên nhiều episode/seeds.

