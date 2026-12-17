# Q-learning và SARSA trên không gian trạng thái nhỏ

Trong học tăng cường (Reinforcement Learning, RL), một tác nhân tương tác với môi trường bằng cách quan sát trạng thái, chọn hành động và nhận phần thưởng. Mục tiêu là học cách chọn hành động để tối đa hóa tổng phần thưởng trong tương lai. Với không gian trạng thái và hành động nhỏ, ta có thể lưu trực tiếp giá trị của từng cặp trạng thái–hành động trong một bảng Q.

**Q-learning** và **SARSA** là hai thuật toán học tăng cường dạng bảng (tabular). Cả hai cập nhật ước lượng \(Q(s,a)\) từ trải nghiệm, nhưng khác nhau ở mục tiêu cập nhật: Q-learning dùng giá trị lớn nhất có thể ở trạng thái kế tiếp; SARSA dùng hành động kế tiếp thực sự được chọn theo chính sách đang chạy. Vì vậy Q-learning là phương pháp off-policy, còn SARSA là on-policy.

Bài học thuộc chương **Học tăng cường** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Q-learning và SARSA là các phương pháp nền tảng để học chính sách trong môi trường rời rạc, có thể kiểm tra từng bước trên một bảng nhỏ.

Sau bài học, bạn có thể:

- Mô hình hóa bài toán nhỏ bằng Markov Decision Process (MDP).
- Giải thích trạng thái, hành động, phần thưởng, chính sách và return.
- Diễn giải bảng giá trị hành động \(Q(s,a)\).
- Viết công thức cập nhật Q-learning và SARSA.
- Phân biệt off-policy và on-policy.
- Dùng epsilon-greedy để cân bằng khám phá và khai thác.
- Tính tay một cập nhật cho mỗi thuật toán.
- Cài đặt Q-learning và SARSA trên môi trường rời rạc nhỏ.
- Chọn learning rate, discount factor và lịch khám phá.
- Đánh giá chính sách đã học và nhận biết các lỗi triển khai thường gặp.

## 1. Bài toán học tăng cường

Một tác nhân (agent) tương tác với môi trường (environment) theo vòng lặp:

1. Nhận trạng thái hiện tại \(S_t\).
2. Chọn hành động \(A_t\).
3. Môi trường chuyển sang trạng thái \(S_{t+1}\) và trả phần thưởng \(R_{t+1}\).
4. Tác nhân dùng trải nghiệm để cập nhật ước lượng và tiếp tục.

Ví dụ, một robot ở trong hành lang có thể chọn đi trái hoặc phải. Nó nhận phần thưởng khi đến đích và có thể bị phạt khi va vào tường hoặc đi vòng. Tác nhân không được cung cấp sẵn nhãn hành động đúng cho từng trạng thái; nó phải học từ tương tác.

### 1.1. Markov Decision Process

Một MDP thường được mô tả bởi:

$$
\mathcal M=(\mathcal S,\mathcal A,P,R,\gamma).
$$

Trong đó:

- \(\mathcal S\): tập trạng thái.
- \(\mathcal A\): tập hành động.
- \(P(s'\mid s,a)\): xác suất chuyển từ s sang s' khi chọn a.
- \(R(s,a,s')\): phần thưởng khi chuyển trạng thái.
- \(\gamma\in[0,1)\): discount factor, điều chỉnh mức coi trọng phần thưởng tương lai.

Giả định Markov có nghĩa phân phối trạng thái kế tiếp chỉ phụ thuộc trạng thái hiện tại và hành động hiện tại theo mô hình:

$$
P(S_{t+1}\mid S_t,A_t,S_{t-1},\ldots)
=P(S_{t+1}\mid S_t,A_t).
$$

Nếu quan sát hiện tại không chứa đủ thông tin để dự đoán tương lai, bài toán thực tế có thể là partially observable MDP (POMDP); bảng Q trên trạng thái quan sát đơn giản có thể không đủ.

### 1.2. Episodic và continuing tasks

- Episodic task có điểm kết thúc rõ ràng, ví dụ trò chơi kết thúc khi thắng hoặc thua.
- Continuing task tiếp diễn lâu dài, ví dụ điều khiển hệ thống vận hành liên tục.

Ở bài học này, ví dụ dùng môi trường episodic với trạng thái đích là terminal state. Khi kết thúc episode, không cộng thêm giá trị tương lai sau trạng thái terminal.

## 2. Return, discount factor và chính sách

Tác nhân quan tâm đến tổng phần thưởng tích lũy:

$$
G_t=R_{t+1}+\gamma R_{t+2}
+\gamma^2R_{t+3}+\cdots.
$$

Nếu episode kết thúc ở thời điểm T:

$$
G_t=\sum_{k=0}^{T-t-1}\gamma^kR_{t+k+1}.
$$

Discount factor \(\gamma\) quyết định mức coi trọng phần thưởng xa:

- \(\gamma\) gần 0: ưu tiên phần thưởng gần.
- \(\gamma\) gần 1: cân nhắc phần thưởng dài hạn nhiều hơn.

Một chính sách (policy) \(\pi(a\mid s)\) mô tả xác suất chọn hành động a khi ở trạng thái s. Chính sách có thể:

- Deterministic: luôn chọn một hành động cho mỗi trạng thái.
- Stochastic: chọn hành động theo phân phối xác suất.

Trong quá trình học, ta thường dùng chính sách khám phá như epsilon-greedy; sau huấn luyện có thể đánh giá chính sách greedy chọn hành động có Q lớn nhất.

## 3. Giá trị trạng thái–hành động Q(s,a)

Giá trị hành động dưới chính sách \(\pi\) là kỳ vọng return nếu ở trạng thái s, thực hiện a rồi tiếp tục theo \(\pi\):

$$
Q^\pi(s,a)=
\mathbb E_\pi[G_t\mid S_t=s,A_t=a].
$$

Nó trả lời câu hỏi: “Nếu đang ở s và chọn a, tổng phần thưởng kỳ vọng về sau là bao nhiêu?”

Với không gian trạng thái và hành động hữu hạn, ta có thể lưu Q trong bảng:

$$
Q\in\mathbb R^{|\mathcal S|\times|\mathcal A|}.
$$

Mỗi hàng là một trạng thái; mỗi cột là một hành động.

Ví dụ hai hành động Left/Right và ba trạng thái:

| Trạng thái | Q(Left) | Q(Right) |
| --- | ---: | ---: |
| S0 | 0,1 | 0,6 |
| S1 | 0,8 | 0,2 |
| Goal | — | — |

Ở S0, hành động Right có Q cao hơn. Ở S1, Left có Q cao hơn. Trạng thái Goal là terminal nên không cần chọn hành động.

Giá trị Q là ước lượng phần thưởng tích lũy kỳ vọng, không phải xác suất thành công. Q âm vẫn có thể là giá trị hợp lý nếu các hành động thường dẫn tới phạt.

## 4. Bellman optimality và mục tiêu học

Hàm giá trị hành động tối ưu:

$$
Q^*(s,a)=
\max_\pi Q^\pi(s,a).
$$

Nó thỏa phương trình Bellman optimality:

$$
Q^*(s,a)=
\mathbb E\left[
R_{t+1}+
\gamma\max_{a'}Q^*(S_{t+1},a')
\mid S_t=s,A_t=a
\right].
$$

Nếu trạng thái kế tiếp là terminal, phần giá trị tương lai bằng 0:

$$
Q^*(s,a)=\mathbb E[R_{t+1}\mid s,a]
\quad\text{khi }S_{t+1}\text{ terminal}.
$$

Q-learning và SARSA đều học từ mẫu tương tác thay vì cần biết trước toàn bộ P và R. Chúng dùng cập nhật từng bước để tiến gần tới giá trị hành động phù hợp với mục tiêu của thuật toán.

## 5. Epsilon-greedy: khám phá và khai thác

Nếu luôn chọn hành động có Q lớn nhất, tác nhân có thể mắc kẹt ở lựa chọn chưa tốt vì chưa thử đủ các hành động khác. Nếu luôn chọn ngẫu nhiên, tác nhân không tận dụng được kinh nghiệm đã học.

Epsilon-greedy cân bằng hai mục tiêu:

- Với xác suất \(\epsilon\), chọn ngẫu nhiên một hành động (exploration).
- Với xác suất \(1-\epsilon\), chọn hành động có Q lớn nhất (exploitation).

Có thể biểu diễn:

$$
A_t=
\begin{cases}
\text{random action}, & \text{với xác suất }\epsilon,\\
\arg\max_a Q(S_t,a), & \text{với xác suất }1-\epsilon.
\end{cases}
$$

Nếu nhiều hành động cùng có Q lớn nhất, nên chọn ngẫu nhiên trong tập hành động đồng hạng để tránh thiên vị hành động đứng đầu trong mảng.

### 5.1. Điều chỉnh epsilon

Một cách đơn giản là giảm epsilon theo episode:

$$
\epsilon_t=\max(\epsilon_{min},
\epsilon_0\cdot d^t),
\qquad 0<d<1.
$$

Ban đầu epsilon cao giúp khám phá; về sau epsilon thấp giúp khai thác chính sách tốt hơn. Tuy nhiên, giảm quá nhanh có thể khiến tác nhân chưa khám phá đủ. Giữ epsilon dương trong huấn luyện cũng có thể hữu ích khi môi trường thay đổi hoặc cần đảm bảo thăm các hành động.

## 6. Q-learning: cập nhật off-policy

Q-learning cập nhật giá trị hành động dựa trên phần thưởng nhận được và giá trị lớn nhất ước lượng ở trạng thái kế tiếp.

Với một trải nghiệm:

$$
(S_t,A_t,R_{t+1},S_{t+1}),
$$

mục tiêu TD (temporal-difference target) là:

$$
y_t^{Q}=
R_{t+1}+
\gamma\max_{a'}Q(S_{t+1},a').
$$

Sai số TD:

$$
\delta_t=
y_t^Q-Q(S_t,A_t).
$$

Cập nhật:

$$
\boxed{
Q(S_t,A_t)\leftarrow
Q(S_t,A_t)+
\alpha\left[
R_{t+1}+
\gamma\max_{a'}Q(S_{t+1},a')
-Q(S_t,A_t)
\right]
}
$$

Trong đó \(\alpha\in(0,1]\) là learning rate.

Nếu trạng thái kế tiếp là terminal, bỏ hạng bootstrap:

$$
y_t^Q=R_{t+1}.
$$

### 6.1. Vì sao gọi là off-policy?

Q-learning có thể dùng một chính sách hành vi để khám phá (ví dụ epsilon-greedy), nhưng mục tiêu cập nhật giả định sẽ chọn hành động tốt nhất ở trạng thái kế tiếp thông qua phép max. Vì vậy, chính sách dùng để tạo dữ liệu có thể khác chính sách đang được đánh giá trong target.

Nói cách khác:

- Behavior policy: quyết định hành động thực sự được thực hiện.
- Target policy: chính sách greedy mà Q-learning hướng tới trong phép cập nhật.

Đó là lý do Q-learning được gọi là off-policy.

## 7. SARSA: cập nhật on-policy

SARSA là viết tắt của State–Action–Reward–State–Action. Một trải nghiệm dùng để cập nhật gồm:

$$
(S_t,A_t,R_{t+1},S_{t+1},A_{t+1}).
$$

Khác với Q-learning, SARSA dùng giá trị của hành động kế tiếp thực sự được chọn theo chính sách đang chạy.

TD target:

$$
y_t^{SARSA}=
R_{t+1}+\gamma Q(S_{t+1},A_{t+1}).
$$

Sai số TD:

$$
\delta_t=
y_t^{SARSA}-Q(S_t,A_t).
$$

Cập nhật:

$$
\boxed{
Q(S_t,A_t)\leftarrow Q(S_t,A_t)+
\alpha\left[
R_{t+1}+
\gamma Q(S_{t+1},A_{t+1})
-Q(S_t,A_t)
\right]
}
$$

Nếu trạng thái kế tiếp là terminal, target chỉ còn phần thưởng:

$$
y_t^{SARSA}=R_{t+1}.
$$

### 7.1. Vì sao gọi là on-policy?

SARSA đánh giá hành động tiếp theo theo chính sách đang dùng để tương tác. Nếu chính sách là epsilon-greedy, hành động tiếp theo có thể là hành động khám phá chứ không nhất thiết là hành động greedy. Chính sách hành vi và chính sách được đánh giá là cùng một chính sách, nên SARSA là on-policy.

## 8. So sánh trực tiếp Q-learning và SARSA

| Tiêu chí | Q-learning | SARSA |
| --- | --- | --- |
| Loại | Off-policy | On-policy |
| TD target không terminal | \(r+\gamma\max_{a'}Q(s',a')\) | \(r+\gamma Q(s',a')\) |
| Hành động kế tiếp trong target | Hành động có Q lớn nhất | Hành động thực sự được chọn |
| Có cần chọn action kế tiếp trước khi cập nhật? | Không | Có |
| Mục tiêu | Hướng tới chính sách greedy tối ưu | Học giá trị theo chính sách hành vi hiện tại |
| Ảnh hưởng của khám phá | Không nằm trong phép max của target | Được phản ánh qua hành động kế tiếp |

Hai thuật toán đều là temporal-difference control, đều có thể dùng epsilon-greedy để chọn hành động trong lúc học và đều có thể dùng bảng Q khi không gian nhỏ.

## 9. Ví dụ số: cùng một trải nghiệm, hai target khác nhau

Xét chuyển tiếp:

$$
S_0\xrightarrow{Right,\ r=0}S_1.
$$

Giả sử tại \(S_1\), các giá trị Q hiện tại là:

| Hành động tại S1 | Giá trị Q |
| --- | ---: |
| Left | 0,8 |
| Right | 0,2 |

Tại \(S_0\), giả sử \(Q(S_0,Right)=0\). Tác nhân đã chọn hành động Right tại S1 do bước khám phá của epsilon-greedy. Dùng:

$$
\alpha=0,5,\qquad \gamma=0,9.
$$

### 9.1. Cập nhật Q-learning

Q-learning dùng hành động có Q lớn nhất tại S1:

$$
\max_a Q(S_1,a)=0,8.
$$

Target:

$$
y^Q=0+0,9\times0,8=0,72.
$$

Cập nhật:

$$
Q(S_0,Right)
=0+0,5(0,72-0)=0,36.
$$

### 9.2. Cập nhật SARSA

SARSA dùng hành động thực sự được chọn là Right:

$$
Q(S_1,Right)=0,2.
$$

Target:

$$
y^{SARSA}=0+0,9\times0,2=0,18.
$$

Cập nhật:

$$
Q(S_0,Right)
=0+0,5(0,18-0)=0,09.
$$

### 9.3. Diễn giải

| Thuật toán | Target | Q(S0, Right) sau cập nhật |
| --- | ---: | ---: |
| Q-learning | 0,72 | 0,36 |
| SARSA | 0,18 | 0,09 |

Q-learning giả định bước tiếp theo sẽ chọn hành động tốt nhất (Left, Q=0,8), dù tác nhân thực tế đã chọn Right. SARSA tính cả lựa chọn thực tế của chính sách khám phá, nên target thấp hơn trong ví dụ này.

Đây là một bước cập nhật minh họa với Q hiện tại đã có sẵn. Nó không có nghĩa Q-learning luôn tạo giá trị lớn hơn SARSA trong mọi trạng thái hoặc mọi môi trường.

## 10. Cài đặt Q-learning trên môi trường nhỏ

Ta dùng một hành lang có ba trạng thái:

~~~text
S0  ——  S1  ——  Goal
~~~

Hai hành động:

- Left: đi sang trái; tại S0, hành động này giữ tác nhân ở S0 và nhận phạt nhỏ.
- Right: đi sang phải; từ S0 tới S1, từ S1 tới Goal.

Phần thưởng:

- Đi vào Goal: +1 và episode kết thúc.
- Đứng yên ở S0 do đi Left: -0,1.
- Các bước đi còn lại: 0.

Đây là MDP xác định (deterministic) nhỏ để dễ quan sát. Trong môi trường ngẫu nhiên, cùng một cặp trạng thái–hành động có thể dẫn tới nhiều trạng thái kế tiếp.

### 10.1. Định nghĩa môi trường và epsilon-greedy

~~~python
import numpy as np

LEFT = 0
RIGHT = 1
N_STATES = 3
N_ACTIONS = 2
GOAL = 2


def step(state, action):
    if action == LEFT:
        next_state = max(0, state - 1)
    else:
        next_state = min(GOAL, state + 1)

    done = next_state == GOAL

    if done:
        reward = 1.0
    elif next_state == state:
        reward = -0.1
    else:
        reward = 0.0

    return next_state, reward, done


def epsilon_greedy(q_values, epsilon, rng):
    if rng.random() < epsilon:
        return int(rng.integers(len(q_values)))

    best_actions = np.flatnonzero(q_values == q_values.max())
    return int(rng.choice(best_actions))
~~~

Hàm epsilon-greedy chọn ngẫu nhiên một trong các hành động tốt nhất nếu có nhiều hành động đồng hạng. Điều này giúp tránh thiên vị Left hoặc Right chỉ vì thứ tự cột trong bảng Q.

### 10.2. Vòng lặp Q-learning

~~~python
def train_q_learning(
    episodes=500,
    alpha=0.1,
    gamma=0.95,
    epsilon=0.1,
    seed=42,
):
    rng = np.random.default_rng(seed)
    Q = np.zeros((N_STATES, N_ACTIONS))

    for _ in range(episodes):
        state = 0

        for _ in range(50):
            action = epsilon_greedy(Q[state], epsilon, rng)
            next_state, reward, done = step(state, action)

            if done:
                target = reward
            else:
                target = reward + gamma * np.max(Q[next_state])

            Q[state, action] += alpha * (
                target - Q[state, action]
            )

            state = next_state
            if done:
                break

    return Q


Q_qlearning = train_q_learning()
print(Q_qlearning)
~~~

Tại mỗi bước, Q-learning cập nhật ngay sau khi quan sát phần thưởng và trạng thái kế tiếp. Không cần chọn hành động kế tiếp để tính target. Nếu trạng thái kế tiếp là Goal, target bằng reward và không bootstrap từ hàng Q của Goal.

## 11. Cài đặt SARSA trên cùng môi trường

SARSA cần chọn hành động kế tiếp trước khi cập nhật giá trị hiện tại, vì hành động đó xuất hiện trong TD target.

### 11.1. Vòng lặp SARSA

~~~python
def train_sarsa(
    episodes=500,
    alpha=0.1,
    gamma=0.95,
    epsilon=0.1,
    seed=42,
):
    rng = np.random.default_rng(seed)
    Q = np.zeros((N_STATES, N_ACTIONS))

    for _ in range(episodes):
        state = 0
        action = epsilon_greedy(Q[state], epsilon, rng)

        for _ in range(50):
            next_state, reward, done = step(state, action)

            if done:
                target = reward
                Q[state, action] += alpha * (
                    target - Q[state, action]
                )
                break

            next_action = epsilon_greedy(
                Q[next_state], epsilon, rng
            )
            target = reward + gamma * Q[next_state, next_action]

            Q[state, action] += alpha * (
                target - Q[state, action]
            )

            state = next_state
            action = next_action

    return Q


Q_sarsa = train_sarsa()
print(Q_sarsa)
~~~

Điểm khác biệt nằm ở hai dòng: chọn next_action theo epsilon-greedy, rồi dùng Q[next_state, next_action] trong target. Khi terminal, không chọn hành động kế tiếp và không cộng giá trị tương lai.

### 11.2. Đọc chính sách greedy sau huấn luyện

~~~python
def show_greedy_policy(Q):
    action_names = ["Left", "Right"]
    for state in range(GOAL):
        best_action = int(np.argmax(Q[state]))
        print(f"State {state}: {action_names[best_action]}")


print("Q-learning policy")
show_greedy_policy(Q_qlearning)

print("SARSA policy")
show_greedy_policy(Q_sarsa)
~~~

Chính sách greedy ở đây luôn chọn hành động có Q lớn nhất. Trong lúc huấn luyện, epsilon có thể khiến tác nhân đôi khi chọn hành động khác. Vì vậy cần phân biệt chính sách khám phá khi học và chính sách greedy khi đánh giá.

## 12. Learning rate, discount factor và khám phá

### 12.1. Learning rate alpha

Learning rate quyết định mức độ cập nhật Q theo sai số TD:

- Alpha quá nhỏ: học chậm, cần nhiều trải nghiệm.
- Alpha quá lớn: giá trị có thể dao động, nhất là trong môi trường ngẫu nhiên.
- Alpha cố định: thường dùng trong thực hành; có thể thích nghi với môi trường thay đổi.
- Alpha giảm dần: cần thiết trong một số điều kiện lý thuyết để bảo đảm hội tụ.

### 12.2. Discount factor gamma

Gamma điều chỉnh tầm nhìn dài hạn. Trong bài toán có phần thưởng đến muộn, gamma quá thấp có thể khiến tác nhân đánh giá thấp hành động cần thiết để đạt mục tiêu. Gamma cao làm tín hiệu phần thưởng lan xa hơn nhưng có thể khiến việc học nhạy hơn với ước lượng tương lai.

### 12.3. Epsilon và mức khám phá

Epsilon cao tạo nhiều hành động ngẫu nhiên, giúp thăm các vùng chưa biết nhưng có thể làm hiệu suất trong lúc học thấp. Epsilon thấp tăng khai thác nhưng có nguy cơ bỏ sót hành động tốt.

Có thể dùng lịch giảm epsilon, nhưng nên kiểm tra:

- Mỗi trạng thái–hành động quan trọng đã được thăm đủ chưa?
- Chính sách có bị hội tụ sớm vào hành động chưa tốt không?
- Hiệu suất đánh giá có ổn định qua nhiều seed không?

### 12.4. Số episode và số bước tối đa

Nhiều episode hơn không tự động bảo đảm chính sách tốt hơn nếu reward, trạng thái hoặc cách cập nhật bị thiết kế sai. Giới hạn số bước có thể ngăn episode lặp vô hạn, nhưng phải xác định rõ đây là terminal horizon của bài toán hay chỉ là timeout của quá trình mô phỏng.

Nếu một episode bị dừng do timeout nhưng trạng thái vẫn tiếp tục được trong MDP thật, không nên tự động coi timeout là terminal khi cập nhật; cần bootstrap theo trạng thái kế tiếp hoặc mô hình hóa horizon rõ ràng.

## 13. Hội tụ, đánh giá và lỗi thường gặp

### 13.1. Điều kiện hội tụ trong tabular setting

Với MDP hữu hạn, phần thưởng bị chặn và \(\gamma<1\), Q-learning tabular hội tụ tới \(Q^*\) dưới các điều kiện chuẩn như mọi cặp trạng thái–hành động được thăm đủ thường xuyên và learning rate thỏa điều kiện Robbins–Monro:

$$
\sum_t\alpha_t(s,a)=\infty,
\qquad
\sum_t\alpha_t(s,a)^2<\infty.
$$

Đây là điều kiện lý thuyết; trong thực hành, dữ liệu hữu hạn, chính sách khám phá, trạng thái không quan sát đủ và alpha cố định có thể khiến ta chỉ đạt một ước lượng gần đúng.

SARSA tabular cũng có các kết quả hội tụ dưới điều kiện phù hợp, thường gắn với chính sách GLIE (Greedy in the Limit with Infinite Exploration) và learning rate giảm dần. Không nên kết luận hội tụ chỉ vì reward của vài episode cuối tăng.

### 13.2. Đánh giá chính sách

Không chỉ xem Q-table. Hãy chạy chính sách đã học trên nhiều episode đánh giá với exploration tắt hoặc được cố định theo giao thức, rồi đo:

- Return trung bình.
- Tỷ lệ đạt Goal/thắng.
- Số bước trung bình tới Goal.
- Tỷ lệ thất bại hoặc vi phạm ràng buộc.
- Độ lệch chuẩn hoặc khoảng tin cậy qua nhiều seed.

Nếu môi trường ngẫu nhiên, cần nhiều episode đánh giá để tránh kết luận từ một lần chạy may mắn.

### 13.3. Các lỗi triển khai thường gặp

- **Bootstrap ở terminal:** cộng \(\gamma\max Q\) hoặc \(\gamma Q(s',a')\) sau khi episode đã kết thúc.
- **Nhầm target:** dùng max trong SARSA hoặc dùng hành động thực tế trong target Q-learning.
- **Quên chọn next_action trong SARSA:** dẫn tới thiếu thành phần thứ năm của tuple.
- **Cập nhật sai thứ tự:** SARSA cần chọn next action theo chính sách trước khi tạo target.
- **Khám phá quá ít:** epsilon giảm quá nhanh hoặc không thăm đủ cặp trạng thái–hành động.
- **Q-table sai kích thước:** thiếu trạng thái hoặc hành động hợp lệ.
- **Reward shaping không nhất quán:** phần thưởng phụ có thể làm thay đổi mục tiêu tối ưu.
- **Đánh giá khi còn khám phá không kiểm soát:** làm lẫn hiệu năng chính sách với tác động của random action.

### 13.4. Khi không gian không còn nhỏ

Bảng Q cần bộ nhớ tỷ lệ với \(|S|\times|A|\). Khi trạng thái lớn hoặc liên tục, không thể lưu mọi cặp trong bảng. Có thể cần discretization, function approximation hoặc deep reinforcement learning. Tuy nhiên, xấp xỉ hàm làm thay đổi tính chất ổn định và điều kiện hội tụ; không thể áp dụng nguyên xi các bảo đảm của tabular Q-learning.

## 14. Quy trình giải bài toán Q-learning/SARSA

1. **Xác định MDP:** trạng thái, hành động, phần thưởng, terminal và discount factor.
2. **Kiểm tra biểu diễn trạng thái:** trạng thái phải đủ thông tin cho giả định Markov trong mức chấp nhận được.
3. **Khởi tạo Q-table:** thường bắt đầu bằng 0 hoặc một giá trị được giải thích rõ.
4. **Chọn chính sách khám phá:** epsilon-greedy hoặc chiến lược phù hợp.
5. **Chọn thuật toán:** Q-learning nếu muốn cập nhật off-policy; SARSA nếu muốn target theo chính sách hành vi.
6. **Huấn luyện:** thu thập trải nghiệm, tính TD target và cập nhật Q.
7. **Xử lý terminal/timeout:** không bootstrap sau terminal thật; định nghĩa rõ cách xử lý truncation.
8. **Theo dõi học:** log return, độ dài episode, tỷ lệ thành công và số lần thăm trạng thái–hành động.
9. **Đánh giá:** chạy chính sách greedy trên episode/seed riêng.
10. **Phân tích sai số:** kiểm tra trạng thái hiếm, hành động ít được thăm, reward và chính sách khám phá.
11. **So sánh:** dùng cùng môi trường, ngân sách tương tác và giao thức đánh giá cho Q-learning và SARSA.

### 14.1. Checklist trước khi kết luận

- Trạng thái có mô tả đủ thông tin cho quyết định không?
- Hành động có hợp lệ ở từng trạng thái?
- Reward có khuyến khích đúng mục tiêu?
- Terminal có được xử lý không bootstrap?
- Q-learning target có dùng max Q ở trạng thái kế tiếp?
- SARSA target có dùng hành động kế tiếp thực tế?
- Epsilon có đủ để khám phá?
- Alpha và gamma có được thử trên validation?
- Hiệu năng có được đo trên nhiều episode và seed?
- So sánh có cùng ngân sách tương tác và cùng điều kiện?

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Return.** Một episode nhận phần thưởng lần lượt 0, 0 và 1. Với \(\gamma=0,9\), return tại bước đầu là bao nhiêu?

**Bài 2 — Q-learning.** Cho \(Q(s,a)=0,4\), reward \(r=1\), \(\gamma=0,9\), \(\max_{a'}Q(s',a')=0,8\), \(\alpha=0,5\). Tính target và Q mới.

**Bài 3 — SARSA.** Dùng dữ kiện bài 2, nhưng hành động kế tiếp thực sự được chọn có \(Q(s',a')=0,3\). Tính target và Q mới.

**Bài 4 — Terminal.** Nếu bước kế tiếp là terminal và reward bằng 1, target của Q-learning và SARSA là bao nhiêu? Vì sao?

**Bài 5 — Off-policy/on-policy.** Giải thích vì sao Q-learning là off-policy còn SARSA là on-policy.

**Bài 6 — Epsilon-greedy.** Với epsilon = 0,2 và hai hành động, mô tả xác suất chọn ngẫu nhiên và chọn greedy theo định nghĩa epsilon-greedy. Nếu hai hành động đồng hạng tốt nhất, nên xử lý thế nào?

**Bài 7 — Tác động khám phá.** Vì sao SARSA có thể học chính sách thận trọng hơn Q-learning trong môi trường có hành động khám phá gây rủi ro? Nêu điều kiện để trực giác này phù hợp.

**Bài 8 — Hội tụ.** Kể tên hai điều kiện quan trọng của Q-learning tabular để có bảo đảm hội tụ về \(Q^*\).

**Bài 9 — Timeout.** Một episode bị dừng vì đạt giới hạn thời gian mô phỏng, nhưng trạng thái chưa phải terminal trong môi trường thật. Có nên luôn đặt target bằng reward như terminal không? Giải thích.

### Tự đối chiếu đáp án

1. \(G_0=0+0,9\times0+0,9^2\times1=0,81\).
2. Target \(=1+0,9\times0,8=1,72\). Q mới \(=0,4+0,5(1,72-0,4)=1,06\).
3. Target \(=1+0,9\times0,3=1,27\). Q mới \(=0,4+0,5(1,27-0,4)=0,835\).
4. Cả hai target bằng reward = 1, vì sau terminal không còn giá trị tương lai để bootstrap.
5. Q-learning dùng max Q ở trạng thái sau, bất kể hành động behavior thực tế; SARSA dùng hành động kế tiếp được chọn theo chính sách đang tương tác.
6. Với xác suất 0,2, chọn hành động ngẫu nhiên; với xác suất 0,8, chọn hành động greedy. Khi nhiều hành động đồng hạng, chọn ngẫu nhiên trong nhóm tốt nhất để tránh thiên vị thứ tự.
7. Nếu epsilon vẫn khác 0, hành động tiếp theo có thể là bước khám phá rủi ro. SARSA đưa giá trị hành động thực tế đó vào target; Q-learning dùng giá trị greedy tối đa. Trực giác này phù hợp khi exploratory actions thực sự có chi phí và chính sách đánh giá vẫn có khám phá.
8. Mọi cặp trạng thái–hành động cần được thăm đủ thường xuyên; learning rate cần thỏa \(\sum\alpha_t=\infty\) và \(\sum\alpha_t^2<\infty\) theo từng cặp. Ngoài ra cần MDP hữu hạn, reward bị chặn và \(\gamma<1\).
9. Không. Nếu timeout chỉ là truncation của mô phỏng, trạng thái chưa terminal nên thường vẫn cần bootstrap từ trạng thái kế tiếp. Chỉ đặt target bằng reward khi episode kết thúc thật theo định nghĩa MDP hoặc horizon hữu hạn đã mô hình hóa.

## Ghi nhớ

Q-learning và SARSA là hai thuật toán TD dạng bảng để học giá trị hành động trong MDP rời rạc. Q-learning cập nhật bằng \(r+\gamma\max_{a'}Q(s',a')\), nên là off-policy. SARSA cập nhật bằng \(r+\gamma Q(s',a')\) với hành động kế tiếp thực sự được chọn, nên là on-policy. Epsilon-greedy tạo cân bằng giữa khám phá và khai thác. Cả hai cần xử lý terminal đúng cách, thăm đủ trạng thái–hành động và chọn learning rate phù hợp. Hãy đánh giá chính sách qua nhiều episode/seed và phân biệt terminal thật với timeout; khi không gian trạng thái lớn, bảng Q có thể không còn phù hợp.
