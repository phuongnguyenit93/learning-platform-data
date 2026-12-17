# Exploration-exploitation với epsilon-greedy

## 1. Vì sao học tăng cường phải cân bằng khám phá và khai thác?

Trong học tăng cường, tác nhân (agent) tương tác với môi trường bằng cách chọn hành động và nhận phần thưởng. Tác nhân cần học hành động nào đem lại kết quả tốt. Tuy nhiên, phần thưởng của một hành động thường chưa biết trước và có thể chỉ được quan sát sau khi hành động đã thực hiện.

Điều này tạo ra hai nhu cầu cạnh tranh:

- **Khai thác (exploitation):** chọn hành động đang được ước lượng là tốt nhất để thu phần thưởng cao ở hiện tại.
- **Khám phá (exploration):** thử những hành động khác để thu thập thêm dữ liệu, vì một hành động hiện được đánh giá thấp vẫn có thể tốt hơn khi được thử đủ lần.

Nếu chỉ khai thác, tác nhân có thể sớm chọn nhầm một hành động do vài phần thưởng ban đầu thuận lợi rồi tiếp tục chọn nó, không có cơ hội phát hiện lựa chọn tốt hơn. Nếu chỉ khám phá, tác nhân dành quá nhiều lượt cho các lựa chọn kém và bỏ lỡ phần thưởng có thể đạt được từ tri thức đã học.

**Epsilon-greedy** là một chính sách đơn giản để điều chỉnh hai nhu cầu này. Với xác suất \(1-\varepsilon\), tác nhân chọn hành động tham lam theo ước lượng hiện tại; với xác suất \(\varepsilon\), tác nhân chọn ngẫu nhiên một hành động để khám phá. Tham số \(\varepsilon\) quyết định mức độ khám phá.

Trong mô-đun **AI_MACHINE_LEARNING**, kỹ thuật này minh họa cách chuyển một mục tiêu ra quyết định tuần tự thành quy tắc chọn hành động có thể triển khai, đo lường và cải tiến. Sau bài học, bạn có thể:

- Giải thích sự đánh đổi giữa khám phá và khai thác.
- Mô tả chính sách epsilon-greedy và xác suất chọn từng hành động.
- Cập nhật ước lượng giá trị hành động từ phần thưởng quan sát được.
- Chọn epsilon cố định hoặc lịch giảm epsilon theo mục tiêu huấn luyện.
- Áp dụng epsilon-greedy cho bài toán bandit và cho chính sách dựa trên hàm giá trị \(Q(s,a)\).
- Đánh giá chính sách bằng nhiều lần chạy, phần thưởng trung bình và tỷ lệ chọn hành động tối ưu.
- Nhận biết các lỗi thường gặp khi triển khai và kiểm thử.

## 2. Bài toán bandit nhiều tay

### 2.1. Mô hình cơ bản

Bandit nhiều tay (multi-armed bandit) là mô hình đơn giản để nghiên cứu khám phá và khai thác. Hãy tưởng tượng có \(K\) máy, mỗi máy tương ứng một hành động. Mỗi lần chọn máy \(a\), tác nhân nhận một phần thưởng ngẫu nhiên \(R_t\) từ phân phối phần thưởng của máy đó.

Giá trị thật của hành động \(a\) là phần thưởng kỳ vọng:

\[
q_*(a)=\mathbb{E}[R_t\mid A_t=a].
\]

Tác nhân không biết trước \(q_*(a)\). Nó chỉ quan sát phần thưởng sau khi chọn hành động. Mục tiêu là tích lũy phần thưởng cao qua nhiều lượt tương tác.

Bandit cơ bản không có trạng thái môi trường thay đổi theo hành động và không có chuỗi phần thưởng tương lai cần quy về hiện tại. Mỗi lượt là một quyết định nhận phần thưởng. Vì vậy, bandit giúp tập trung nghiên cứu việc chọn hành động khi giá trị của các lựa chọn chưa rõ.

### 2.2. Ước lượng giá trị hành động

Ký hiệu \(Q_t(a)\) là ước lượng phần thưởng kỳ vọng của hành động \(a\) trước lượt \(t\). Một cách đơn giản là lấy trung bình các phần thưởng đã nhận khi chọn hành động đó:

\[
Q_t(a)=\frac{\sum_{i=1}^{t-1}R_i\,\mathbb{1}(A_i=a)}{N_t(a)},
\]

trong đó \(N_t(a)\) là số lần hành động \(a\) đã được chọn trước lượt \(t\), còn \(\mathbb{1}(\cdot)\) là hàm chỉ báo. Nếu hành động chưa từng được chọn, mẫu số bằng 0 và cần một quy ước khởi tạo riêng, chẳng hạn đặt mọi ước lượng ban đầu bằng 0 hoặc dùng giá trị khởi tạo lạc quan.

Sau khi chọn hành động \(A_t\) và nhận phần thưởng \(R_t\), chỉ ước lượng của hành động vừa chọn được cập nhật. Với trung bình mẫu, công thức cập nhật gia tăng là:

\[
Q_{t+1}(A_t)=Q_t(A_t)+\frac{1}{N_{t+1}(A_t)}\big(R_t-Q_t(A_t)\big).
\]

Các hành động không được chọn giữ nguyên ước lượng ở lượt đó. Công thức gia tăng tương đương với việc tính lại trung bình từ toàn bộ phần thưởng đã quan sát, nhưng không cần lưu toàn bộ lịch sử.

## 3. Chính sách epsilon-greedy

### 3.1. Quy tắc chọn hành động

Gọi \(\mathcal{A}\) là tập gồm \(K\) hành động hợp lệ. Tại lượt \(t\), chính sách epsilon-greedy thực hiện:

1. Sinh một số ngẫu nhiên \(U\) phân bố đều trên \([0,1)\).
2. Nếu \(U<\varepsilon\), chọn ngẫu nhiên một hành động trong \(\mathcal{A}\).
3. Nếu \(U\geq\varepsilon\), chọn hành động có ước lượng giá trị lớn nhất:

\[
A_t\in\arg\max_{a\in\mathcal{A}}Q_t(a).
\]

Do đó, xác suất của nhánh khám phá là \(\varepsilon\), còn xác suất của nhánh khai thác là \(1-\varepsilon\). Tham số phải thỏa:

\[
0\leq\varepsilon\leq 1.
\]

Khi có nhiều hành động cùng đạt giá trị lớn nhất, nên chọn ngẫu nhiên giữa các hành động đồng hạng. Cách này tránh thiên lệch do thứ tự lưu hành động, chẳng hạn luôn ưu tiên phần tử đầu tiên trong mảng.

### 3.2. Xác suất chọn từng hành động

Trong biến thể phổ biến, khi nhánh khám phá được kích hoạt, tác nhân chọn đều trên **toàn bộ** \(K\) hành động, kể cả hành động đang đứng đầu. Giả sử chỉ có một hành động tham lam \(a_g\), xác suất chọn nó là:

\[
P(A_t=a_g)=(1-\varepsilon)+\frac{\varepsilon}{K}.
\]

Với mỗi hành động không tham lam \(a\), xác suất chọn là:

\[
P(A_t=a)=\frac{\varepsilon}{K}.
\]

Vì vậy, \(\varepsilon\) là xác suất đi vào nhánh chọn ngẫu nhiên, không nhất thiết là xác suất cuối cùng chọn một hành động không tham lam. Hành động tham lam vẫn có thể được chọn trong nhánh khám phá.

Một biến thể khác chọn đều **chỉ trong các hành động không tham lam** ở nhánh khám phá. Khi đó tổng xác suất chọn hành động không tham lam đúng bằng \(\varepsilon\). Hai cách định nghĩa không giống nhau; khi đọc tài liệu hoặc so sánh kết quả thực nghiệm, cần nói rõ cách lấy mẫu được sử dụng.

### 3.3. Ví dụ tính xác suất

Giả sử tác nhân có ba hành động A, B và C với các ước lượng hiện tại:

| Hành động | Ước lượng \(Q(a)\) |
| --- | ---: |
| A | 4,2 |
| B | 3,8 |
| C | 2,5 |

Hành động A đang tham lam. Chọn \(\varepsilon=0,15\), và ở nhánh khám phá chọn đều trên cả ba hành động. Khi đó:

- Xác suất khai thác là \(1-0,15=0,85\).
- Xác suất mỗi hành động được chọn ở nhánh khám phá là \(0,15/3=0,05\).
- Xác suất chọn A là \(0,85+0,05=0,90\).
- Xác suất chọn B là \(0,05\).
- Xác suất chọn C là \(0,05\).

Tổng xác suất bằng 1. Mặc dù A có xác suất được chọn cao nhất, B và C vẫn có cơ hội được thử. Nếu dữ liệu mới khiến ước lượng của B tăng lên cao hơn A, chính sách có thể chuyển sang khai thác B ở các lượt sau.

## 4. Vai trò của epsilon

### 4.1. Epsilon bằng 0: chính sách tham lam

Khi \(\varepsilon=0\), tác nhân luôn chọn hành động có ước lượng cao nhất. Chính sách không chủ động thử các hành động khác.

Ưu điểm là không dành lượt cho lựa chọn ngẫu nhiên. Nhược điểm là dễ mắc kẹt với đánh giá ban đầu sai. Ví dụ, nếu hành động A nhận phần thưởng tốt bất thường ở lần thử đầu và hành động B chưa từng được thử, tác nhân tham lam có thể tiếp tục chọn A mà không phát hiện B có giá trị kỳ vọng cao hơn.

### 4.2. Epsilon bằng 1: khám phá hoàn toàn

Khi \(\varepsilon=1\), tác nhân luôn chọn ngẫu nhiên. Trong biến thể chọn đều trên toàn bộ hành động, mỗi hành động có xác suất \(1/K\).

Chính sách thu thập dữ liệu từ nhiều hành động nhưng không tận dụng ước lượng đã học để ưu tiên lựa chọn tốt. Nó có thể phù hợp làm mốc ngẫu nhiên khi đánh giá, nhưng thường không phải chính sách triển khai tốt nếu phần thưởng của các hành động khác nhau rõ rệt.

### 4.3. Epsilon ở giữa 0 và 1

Với \(0<\varepsilon<1\), tác nhân kết hợp hai hành vi. Epsilon lớn làm tăng tần suất thử nghiệm và có thể giúp phát hiện lựa chọn tốt sớm hơn, nhưng cũng khiến tác nhân tiếp tục chọn các hành động kém thường xuyên hơn. Epsilon nhỏ giúp khai thác nhiều hơn, nhưng có nguy cơ thiếu dữ liệu để sửa một ước lượng sai.

Không có một giá trị epsilon tối ưu cho mọi bài toán. Giá trị phù hợp phụ thuộc vào:

- Số lượng hành động và mức chênh lệch phần thưởng giữa chúng.
- Độ nhiễu của phần thưởng và số lượt tương tác có thể thực hiện.
- Mức độ thay đổi của môi trường theo thời gian.
- Chi phí của việc thử một hành động chưa biết.
- Mục tiêu là tối đa hóa phần thưởng trong lúc học hay tối đa hóa chất lượng chính sách sau huấn luyện.

## 5. Chọn epsilon cố định hay giảm dần?

### 5.1. Epsilon cố định

Với epsilon cố định, tác nhân duy trì một tỷ lệ khám phá tương đối ổn định trong suốt quá trình tương tác. Cách này đơn giản và hữu ích khi môi trường có thể thay đổi, vì tác nhân vẫn thỉnh thoảng thử lại các hành động khác.

Trong môi trường dừng (stationary), epsilon cố định lớn hơn 0 cũng có nghĩa tác nhân tiếp tục dành một phần lượt cho hành động ngẫu nhiên ngay cả khi các ước lượng đã khá chính xác. Vì thế, phần thưởng trung bình của chính sách đang chạy thường thấp hơn chính sách chỉ chọn hành động tốt nhất đã học.

### 5.2. Epsilon giảm dần

Một cách tiếp cận phổ biến là bắt đầu với epsilon tương đối lớn rồi giảm dần khi tác nhân có thêm dữ liệu. Ví dụ, lịch giảm theo cấp số nhân:

\[
\varepsilon_t=\max(\varepsilon_{\min},\varepsilon_0\lambda^t),
\qquad 0<\lambda<1.
\]

Trong đó:

- \(\varepsilon_0\) là mức khám phá ban đầu.
- \(\lambda\) quyết định tốc độ giảm.
- \(\varepsilon_{\min}\) là mức khám phá tối thiểu.

Một lịch khác giảm chậm hơn:

\[
\varepsilon_t=\frac{\varepsilon_0}{\sqrt{t+1}}.
\]

Nếu đặt \(\varepsilon_{\min}>0\), chính sách vẫn tiếp tục khám phá ở mức tối thiểu. Nếu đặt mức sàn bằng 0, epsilon có thể tiến dần về 0 và chính sách ngày càng thiên về khai thác.

### 5.3. Infinite exploration, greedy in the limit

Trong một số bài toán dừng, mục tiêu lý thuyết là dùng chính sách **greedy in the limit with infinite exploration (GLIE)**:

- Mỗi hành động cần được khám phá vô hạn lần theo giới hạn thời gian, để ước lượng có cơ hội hội tụ.
- Xác suất chọn hành động tham lam tiến tới 1 khi thời gian tăng.

Điều này đòi hỏi lịch epsilon được chọn phù hợp với số lượt và giả định của bài toán. Một lịch giảm quá nhanh có thể khiến vài hành động gần như không còn được thử; một mức sàn dương cố định thì không làm chính sách trở nên tham lam trong giới hạn. Không nên mặc định mọi lịch giảm epsilon đều bảo đảm GLIE.

### 5.4. Chọn lịch theo đặc tính môi trường

| Đặc tính môi trường | Hướng cân nhắc |
| --- | --- |
| Phần thưởng tương đối ổn định, số lượt hữu hạn | Bắt đầu khám phá đủ rộng, sau đó giảm epsilon theo validation hoặc ngân sách tương tác |
| Môi trường thay đổi theo thời gian | Duy trì mức khám phá tối thiểu để phát hiện thay đổi |
| Thử hành động có chi phí cao | Giảm khám phá có kiểm soát; cân nhắc giới hạn hành động rủi ro |
| Có rất ít dữ liệu ban đầu | Tránh epsilon quá thấp ngay từ đầu |
| Số hành động lớn | Cân nhắc cách khám phá có định hướng hoặc phương pháp khác ngoài chọn ngẫu nhiên đều |

## 6. Cập nhật giá trị hành động

Chính sách epsilon-greedy cần một cách ước lượng giá trị hành động. Trong bandit dừng, trung bình mẫu là lựa chọn tự nhiên:

\[
Q_{n+1}(a)=Q_n(a)+\frac{1}{n+1}\big(R_{n+1}-Q_n(a)\big),
\]

với \(n\) là số phần thưởng đã quan sát của riêng hành động \(a\) trước lần cập nhật này.

Có thể viết tổng quát hơn bằng tốc độ học \(\alpha\):

\[
Q(a)\leftarrow Q(a)+\alpha\big(R-Q(a)\big).
\]

Nếu dùng \(\alpha=1/N(a)\) tại lần cập nhật thứ \(N(a)\), công thức trở thành trung bình mẫu. Nếu dùng \(\alpha\) cố định trong khoảng \((0,1]\), các phần thưởng gần đây có trọng số lớn hơn và ước lượng có thể thích nghi nhanh hơn khi môi trường không dừng. Đổi lại, ước lượng thường dao động hơn và không còn là trung bình của toàn bộ lịch sử.

**Phân biệt hai vai trò:** epsilon-greedy quyết định hành động nào được chọn; công thức cập nhật quyết định cách học giá trị từ phần thưởng nhận được. Có thể giữ nguyên chính sách chọn hành động nhưng thay đổi quy tắc cập nhật, hoặc ngược lại.

## 7. Pseudocode của epsilon-greedy cho bandit

```text
Khởi tạo Q(a) cho mọi hành động a
Khởi tạo N(a) = 0 cho mọi hành động a

Với mỗi lượt t:
    Chọn epsilon_t theo lịch đã định

    Nếu số ngẫu nhiên U < epsilon_t:
        Chọn ngẫu nhiên một hành động hợp lệ A_t
    Ngược lại:
        G = tập các hành động có Q(a) lớn nhất
        Chọn ngẫu nhiên một hành động trong G làm A_t

    Thực hiện A_t và quan sát phần thưởng R_t
    N(A_t) = N(A_t) + 1
    Q(A_t) = Q(A_t) + (R_t - Q(A_t)) / N(A_t)
```

Trong triển khai, việc chọn ngẫu nhiên giữa các hành động đồng hạng nên được thực hiện cả ở nhánh khai thác. Nếu hành động có điều kiện hợp lệ thay đổi theo thời điểm, tập chọn ngẫu nhiên và tập tìm cực đại đều phải giới hạn trong các hành động hợp lệ tại thời điểm đó.

## 8. Triển khai Python cho bài toán bandit

Ví dụ sau minh họa một tác nhân epsilon-greedy với ước lượng trung bình mẫu. Môi trường giả lập có bốn hành động, mỗi hành động trả phần thưởng theo phân phối chuẩn với trung bình khác nhau.

~~~python
import numpy as np


class EpsilonGreedy:
    def __init__(self, n_actions, epsilon=0.1, initial_value=0.0, seed=None):
        if n_actions <= 0:
            raise ValueError("n_actions phải lớn hơn 0")
        if not 0.0 <= epsilon <= 1.0:
            raise ValueError("epsilon phải nằm trong [0, 1]")

        self.n_actions = n_actions
        self.epsilon = epsilon
        self.q = np.full(n_actions, initial_value, dtype=float)
        self.counts = np.zeros(n_actions, dtype=int)
        self.rng = np.random.default_rng(seed)

    def select_action(self):
        # Nhánh khám phá: chọn đều trên toàn bộ hành động.
        if self.rng.random() < self.epsilon:
            return int(self.rng.integers(self.n_actions))

        # Nhánh khai thác: phá hòa ngẫu nhiên giữa các hành động tốt nhất.
        best_value = np.max(self.q)
        best_actions = np.flatnonzero(np.isclose(self.q, best_value))
        return int(self.rng.choice(best_actions))

    def update(self, action, reward):
        self.counts[action] += 1
        n = self.counts[action]
        self.q[action] += (reward - self.q[action]) / n


true_means = np.array([1.0, 1.5, 2.0, 0.5])
noise_rng = np.random.default_rng(2026)
agent = EpsilonGreedy(
    n_actions=len(true_means),
    epsilon=0.1,
    initial_value=0.0,
    seed=7,
)

n_steps = 5_000
rewards = np.empty(n_steps)
optimal_choices = np.zeros(n_steps, dtype=int)
optimal_action = int(np.argmax(true_means))

for t in range(n_steps):
    action = agent.select_action()
    reward = noise_rng.normal(loc=true_means[action], scale=1.0)

    agent.update(action, reward)
    rewards[t] = reward
    optimal_choices[t] = int(action == optimal_action)

print("Ước lượng Q:", np.round(agent.q, 3))
print("Số lần chọn:", agent.counts)
print("Phần thưởng trung bình:", round(rewards.mean(), 3))
print("Tỷ lệ chọn hành động tối ưu:", round(optimal_choices.mean(), 3))
~~~

### 8.1. Đọc kết quả

- `true_means` là giá trị kỳ vọng mà môi trường giả lập sử dụng. Tác nhân không truy cập mảng này khi chọn hành động.
- `agent.q` lưu ước lượng giá trị cho từng hành động.
- `agent.counts` lưu số lần mỗi hành động được chọn.
- `select_action()` thực hiện nhánh khám phá hoặc khai thác.
- `update()` chỉ cập nhật hành động vừa được chọn bằng trung bình mẫu.
- `optimal_choices` dùng giá trị thật của môi trường giả lập để đo tỷ lệ chọn hành động tối ưu; trong bài toán thực tế, giá trị thật thường không được biết.

Phần thưởng quan sát được có nhiễu nên kết quả một lần chạy có thể khác nhau. Cần chạy nhiều seed để đánh giá độ ổn định, thay vì kết luận từ một lần chạy duy nhất.

### 8.2. Đánh giá chính sách đã học

Trong ví dụ, phần thưởng và tỷ lệ chọn tối ưu được đo khi tác nhân vẫn sử dụng epsilon bằng 0,1. Các chỉ số này phản ánh chính sách đang khám phá và khai thác cùng lúc. Nếu mục tiêu là đo chất lượng chính sách tham lam sau huấn luyện, hãy đánh giá riêng bằng cách chọn ngẫu nhiên giữa các hành động có \(Q(a)\) lớn nhất mà không đi vào nhánh khám phá.

Ví dụ, sau khi huấn luyện có thể lấy hành động tham lam bằng:

~~~python
best_value = np.max(agent.q)
best_actions = np.flatnonzero(np.isclose(agent.q, best_value))
greedy_action = int(agent.rng.choice(best_actions))
print("Hành động tham lam đã học:", greedy_action)
~~~

Trong một môi trường thực, cần đánh giá trên giai đoạn hoặc tập tương tác riêng phù hợp với quy trình vận hành. Không nên dùng phần thưởng trên dữ liệu huấn luyện làm bằng chứng duy nhất rằng chính sách sẽ hoạt động tốt ngoài mẫu.

## 9. Epsilon-greedy trong bài toán có trạng thái

Bandit chỉ có lựa chọn hành động và phần thưởng tức thời. Trong bài toán học tăng cường tổng quát, tác nhân quan sát trạng thái \(s_t\), chọn hành động \(a_t\), nhận phần thưởng \(r_{t+1}\) và chuyển sang trạng thái mới \(s_{t+1}\).

Nếu đã có hàm giá trị hành động \(Q(s,a)\), chính sách epsilon-greedy tại trạng thái hiện tại được viết:

\[
\pi(a\mid s)=
\begin{cases}
\text{chọn ngẫu nhiên một hành động hợp lệ}, & \text{với xác suất }\varepsilon,\\
\text{chọn }a\in\arg\max_{a'}Q(s,a'), & \text{với xác suất }1-\varepsilon.
\end{cases}
\]

Tập hành động hợp lệ có thể phụ thuộc vào trạng thái. Ví dụ, trong một trò chơi, một số nước đi không hợp lệ ở trạng thái hiện tại và không được đưa vào nhánh khám phá. Nếu không loại chúng ra, tác nhân có thể liên tục chọn hành động không thể thực hiện.

Trong Q-learning dạng bảng, epsilon-greedy thường được dùng để chọn \(a_t\), còn cập nhật giá trị dùng mục tiêu TD:

\[
Q(s_t,a_t)\leftarrow Q(s_t,a_t)+\alpha\left[
r_{t+1}+\gamma\max_{a'}Q(s_{t+1},a')-Q(s_t,a_t)
\right].
\]

Ở đây, epsilon-greedy là chính sách hành vi để thu thập trải nghiệm; công thức Q-learning là quy tắc cập nhật giá trị. Trong các thuật toán dùng mạng nơ-ron để xấp xỉ \(Q(s,a)\), nguyên tắc chọn hành động tương tự: thỉnh thoảng chọn ngẫu nhiên một hành động hợp lệ, còn lại chọn hành động có Q-value dự đoán lớn nhất.

## 10. Đánh giá và so sánh epsilon

### 10.1. Chỉ số cần theo dõi

Không nên chỉ nhìn vào một chỉ số. Tùy bài toán, có thể theo dõi:

- **Phần thưởng trung bình:** phần thưởng trung bình trên một lượt hoặc trên một cửa sổ lượt gần nhất.
- **Tổng phần thưởng:** tổng phần thưởng tích lũy trong một ngân sách tương tác xác định.
- **Tỷ lệ chọn hành động tối ưu:** dùng được trong môi trường giả lập khi biết giá trị thật của các hành động.
- **Regret tích lũy:** chênh lệch giữa phần thưởng kỳ vọng nếu luôn chọn hành động tối ưu và phần thưởng kỳ vọng của tác nhân.
- **Số lượt thử từng hành động:** giúp phát hiện hành động chưa được khám phá đủ.
- **Độ biến thiên giữa các seed:** cho biết kết quả có phụ thuộc mạnh vào khởi tạo ngẫu nhiên hay không.

Với bandit dừng, nếu biết hành động tối ưu có giá trị \(q_*^{\max}=\max_a q_*(a)\), regret kỳ vọng tích lũy sau \(T\) lượt có thể biểu diễn:

\[
\mathcal{R}(T)=\sum_{t=1}^{T}\left(q_*^{\max}-q_*(A_t)\right).
\]

Regret càng thấp càng tốt. Trong môi trường thực không biết giá trị thật, không thể tính trực tiếp công thức này; khi đó cần dùng chỉ số vận hành hoặc môi trường đánh giá có kiểm soát.

### 10.2. So sánh nhiều mức epsilon

Để so sánh công bằng, nên:

1. Giữ nguyên môi trường, số lượt tương tác, cách khởi tạo và quy tắc cập nhật.
2. Thử một dải epsilon phù hợp, chẳng hạn 0; 0,01; 0,05; 0,1; 0,2 và 0,5.
3. Chạy mỗi cấu hình trên nhiều seed độc lập.
4. Báo cáo trung bình và độ phân tán, không chỉ kết quả tốt nhất.
5. So sánh cả phần thưởng trong lúc huấn luyện và chất lượng chính sách khi đánh giá.

Một cấu hình epsilon có thể đạt phần thưởng huấn luyện thấp hơn do khám phá nhiều, nhưng học được lựa chọn tốt hơn. Vì vậy, cần xác định rõ mục tiêu đánh giá trước khi chọn cấu hình.

### 10.3. Ví dụ khung thí nghiệm nhiều seed

Đoạn mã sau minh họa cách tổng hợp kết quả qua nhiều lần chạy. Mỗi lần chạy tạo bộ sinh số ngẫu nhiên riêng để giảm sự phụ thuộc giữa các lần thử.

~~~python
def run_bandit_experiment(epsilon, seed, true_means, n_steps=5_000):
    reward_rng = np.random.default_rng(seed)
    agent = EpsilonGreedy(
        n_actions=len(true_means),
        epsilon=epsilon,
        seed=seed + 10_000,
    )

    rewards = np.empty(n_steps)
    optimal_action = int(np.argmax(true_means))
    optimal = np.zeros(n_steps, dtype=int)

    for t in range(n_steps):
        action = agent.select_action()
        reward = reward_rng.normal(true_means[action], 1.0)
        agent.update(action, reward)
        rewards[t] = reward
        optimal[t] = int(action == optimal_action)

    return rewards, optimal, agent.q.copy()


for epsilon in [0.0, 0.01, 0.05, 0.1, 0.2, 0.5]:
    run_rewards = []
    run_optimal_rates = []

    for seed in range(30):
        rewards, optimal, estimates = run_bandit_experiment(
            epsilon=epsilon,
            seed=seed,
            true_means=true_means,
        )
        run_rewards.append(rewards.mean())
        run_optimal_rates.append(optimal[-1_000:].mean())

    print(
        f"epsilon={epsilon:.2f} | "
        f"reward={np.mean(run_rewards):.3f} "
        f"(+/- {np.std(run_rewards, ddof=1):.3f}) | "
        f"optimal_rate_last_1000={np.mean(run_optimal_rates):.3f}"
    )
~~~

Đây là khung thí nghiệm trên môi trường giả lập có giá trị thật đã biết. Khi áp dụng cho môi trường khác, cần thay bộ sinh phần thưởng bằng giao diện môi trường tương ứng và giữ cách chia tập đánh giá phù hợp.

## 11. Những giới hạn của epsilon-greedy

Epsilon-greedy dễ triển khai nhưng cách khám phá của nó khá thô. Ở nhánh khám phá, mọi hành động hợp lệ có xác suất như nhau, dù một hành động có thể rõ ràng kém hơn hoặc có chi phí thử cao hơn các hành động khác.

Một số giới hạn cần lưu ý:

- Không sử dụng độ bất định của ước lượng để quyết định hành động nào cần thử.
- Có thể lãng phí lượt khám phá vào hành động đã được chứng minh là kém.
- Một epsilon cố định tạo ra các lượt khám phá ngay cả khi ước lượng đã ổn định.
- Epsilon giảm quá nhanh có thể khiến tác nhân dừng khám phá trước khi tìm được hành động tốt.
- Trong không gian hành động rất lớn, xác suất chọn một hành động cụ thể ở nhánh ngẫu nhiên có thể rất nhỏ.
- Nếu môi trường không dừng, trung bình mẫu tích lũy toàn bộ lịch sử có thể phản ứng chậm với thay đổi.

Một số phương pháp khác có thể phù hợp hơn tùy bài toán:

| Phương pháp | Ý tưởng chính | Điểm cần cân nhắc |
| --- | --- | --- |
| Greedy | Luôn chọn hành động có ước lượng cao nhất | Không chủ động khám phá |
| Epsilon-greedy | Thỉnh thoảng chọn ngẫu nhiên | Đơn giản, nhưng không xét độ bất định |
| Softmax / Boltzmann | Chọn theo phân phối xác suất phụ thuộc giá trị ước lượng và nhiệt độ | Cần điều chỉnh nhiệt độ; hành động giá trị thấp vẫn có thể có xác suất rất nhỏ |
| Upper Confidence Bound (UCB) | Ưu tiên hành động có giá trị ước lượng cao hoặc còn nhiều bất định | Cần định nghĩa chỉ số bất định và giả định phù hợp |
| Thompson Sampling | Lấy mẫu từ phân phối hậu nghiệm của giá trị hành động | Cần mô hình xác suất và cách cập nhật hậu nghiệm |

Không có phương pháp nào luôn tốt nhất. Việc lựa chọn nên dựa trên giả định về môi trường, chi phí tương tác, quy mô hành động và kết quả thực nghiệm.

## 12. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Đặt epsilon ngoài khoảng \([0,1]\) | Xác suất chọn hành động không hợp lệ | Kiểm tra tham số khi khởi tạo |
| Hiểu epsilon là xác suất cuối cùng chọn hành động không tham lam | Tính sai xác suất chính sách | Nêu rõ nhánh khám phá lấy mẫu trên toàn bộ hành động hay chỉ hành động không tham lam |
| Luôn chọn phần tử đầu khi các Q-value bằng nhau | Tạo thiên lệch do thứ tự lưu trữ | Phá hòa ngẫu nhiên giữa các hành động đồng hạng |
| Cập nhật Q-value của mọi hành động sau một phần thưởng | Làm nhiễm thông tin giữa các hành động | Chỉ cập nhật hành động vừa được thực hiện |
| Dùng số lượt tổng thay cho số lượt riêng của hành động | Tính sai trung bình mẫu | Duy trì bộ đếm riêng cho từng hành động |
| Giảm epsilon quá nhanh | Một số hành động không được thử đủ | Theo dõi số lượt từng hành động và kiểm tra lịch giảm |
| Giữ epsilon cao trong mọi giai đoạn dù mục tiêu là chính sách khai thác | Phần thưởng vận hành bị giảm do khám phá liên tục | Đánh giá riêng chính sách cuối với mức khám phá phù hợp |
| Dùng trung bình mẫu trong môi trường thay đổi nhanh | Ước lượng phản ứng chậm | Cân nhắc tốc độ học cố định và cửa sổ lịch sử |
| Chọn ngẫu nhiên cả hành động không hợp lệ | Mất lượt hoặc gây lỗi môi trường | Áp dụng action mask trước khi lấy mẫu |
| Kết luận từ một lần chạy | Kết quả phụ thuộc seed | Lặp lại nhiều seed và báo cáo độ phân tán |
| Đánh giá bằng cùng dữ liệu tương tác dùng để tinh chỉnh quá nhiều cấu hình | Đánh giá có thể lạc quan | Dùng môi trường hoặc giai đoạn đánh giá riêng |

## 13. Quy trình thực hành đề xuất

1. **Mô tả quyết định:** liệt kê các hành động, phần thưởng và thời điểm nhận phần thưởng.
2. **Xác định giả định môi trường:** phần thưởng có dừng hay thay đổi theo thời gian; hành động nào hợp lệ tại mỗi thời điểm.
3. **Tạo baseline:** bắt đầu bằng chính sách ngẫu nhiên và chính sách tham lam nếu có thể.
4. **Chọn cách ước lượng:** trung bình mẫu cho bandit dừng hoặc tốc độ học cố định khi cần thích nghi.
5. **Định nghĩa epsilon:** chọn giá trị ban đầu, lịch giảm và mức sàn dựa trên ngân sách tương tác.
6. **Triển khai chọn hành động:** tách rõ nhánh khám phá, nhánh khai thác và xử lý hòa.
7. **Cập nhật sau quan sát:** chỉ cập nhật hành động đã thực hiện bằng phần thưởng thực tế.
8. **Ghi log:** lưu trạng thái ước lượng, số lượt từng hành động, epsilon, phần thưởng và seed.
9. **Đánh giá nhiều lần:** so sánh nhiều epsilon trên cùng điều kiện và nhiều seed.
10. **Đánh giá chính sách cuối:** tách chỉ số trong huấn luyện khỏi chỉ số khi triển khai chính sách khai thác.
11. **Kiểm tra rủi ro:** giới hạn hành động không hợp lệ hoặc hành động có chi phí thử nghiệm cao.
12. **Theo dõi khi vận hành:** quan sát thay đổi phần thưởng và phân phối hành động để điều chỉnh mức khám phá.

## 14. Bài tập tự luyện

### Bài 1 — Xác suất chọn hành động

Một bandit có 4 hành động với ước lượng \(Q=[2,5; 3,1; 4,0; 3,1]\). Tác nhân dùng epsilon-greedy với \(\varepsilon=0,2\), nhánh khám phá chọn đều trên toàn bộ hành động.

1. Hành động nào đang tham lam?
2. Xác suất chọn hành động tham lam là bao nhiêu?
3. Xác suất chọn mỗi hành động còn lại là bao nhiêu?
4. Nếu epsilon tăng lên 0,4, xác suất chọn hành động tham lam thay đổi thế nào?

### Bài 2 — Cập nhật trung bình mẫu

Hành động B có ước lượng hiện tại \(Q(B)=3,0\) sau 4 lần được chọn. Lượt tiếp theo tác nhân chọn B và nhận phần thưởng 5,0.

1. Bộ đếm của B sau cập nhật là bao nhiêu?
2. Tính ước lượng mới theo trung bình mẫu.
3. Nếu dùng tốc độ học cố định \(\alpha=0,2\), ước lượng mới là bao nhiêu?
4. So sánh ý nghĩa của hai cách cập nhật.

### Bài 3 — Chọn lịch epsilon

Một hệ thống gợi ý có 5 hành động. Phần thưởng tương đối ổn định và ngân sách tương tác có giới hạn.

1. Vì sao không nên bắt đầu ngay với epsilon bằng 0?
2. Đề xuất một lịch epsilon giảm dần và giải thích các tham số.
3. Cần theo dõi những chỉ số nào để biết epsilon giảm quá nhanh?
4. Vì sao nên đánh giá chính sách cuối với một cấu hình khám phá riêng?

### Bài 4 — Phân biệt chính sách và quy tắc học

Một tác nhân dùng epsilon-greedy để chọn hành động và dùng Q-learning để cập nhật \(Q(s,a)\).

1. Thành phần nào quyết định hành động tiếp theo?
2. Thành phần nào sử dụng phần thưởng và trạng thái kế tiếp để cập nhật giá trị?
3. Có thể giữ nguyên epsilon-greedy nhưng thay đổi tốc độ học \(\alpha\) không? Giải thích.

### Bài 5 — Thiết kế đánh giá

Hai cấu hình epsilon đạt phần thưởng trung bình trong huấn luyện lần lượt là 2,8 và 2,6. Cấu hình thứ hai có tỷ lệ chọn hành động tối ưu ở 1.000 lượt cuối cao hơn.

1. Vì sao chưa thể kết luận cấu hình thứ nhất tốt hơn chỉ dựa trên phần thưởng trung bình?
2. Cần chạy thêm những thí nghiệm nào?
3. Nên tách những chỉ số nào giữa giai đoạn huấn luyện và đánh giá chính sách cuối?

### Đáp án tự đối chiếu

**Bài 1:** Hành động thứ ba có Q-value lớn nhất. Với \(K=4\), xác suất chọn hành động tham lam là \(1-0,2+0,2/4=0,85\). Mỗi hành động còn lại có xác suất \(0,2/4=0,05\). Khi epsilon bằng 0,4, xác suất chọn hành động tham lam là \(0,6+0,1=0,7\); mỗi hành động còn lại có xác suất 0,1.

**Bài 2:** Bộ đếm mới là 5. Trung bình mẫu mới bằng \(3+(5-3)/5=3,4\). Với \(\alpha=0,2\), giá trị mới là \(3+0,2(5-3)=3,4\) trong ví dụ này. Hai cách tình cờ cho cùng kết quả vì \(1/5=0,2\); ở các lượt sau, tốc độ học cố định không giảm theo số lần quan sát như trung bình mẫu.

**Bài 3:** Epsilon bằng 0 không cho tác nhân cơ hội phát hiện hành động tốt hơn nếu ước lượng ban đầu sai. Có thể bắt đầu bằng một epsilon dương rồi giảm theo cấp số nhân hoặc theo căn bậc hai, chọn tốc độ giảm bằng thí nghiệm trên validation. Theo dõi số lượt mỗi hành động, phần thưởng theo cửa sổ, tỷ lệ chọn hành động tốt nhất trong môi trường mô phỏng và độ ổn định giữa seed. Khi đánh giá chính sách cuối, cần đo chất lượng khai thác mà không để các lượt khám phá làm lẫn kết quả.

**Bài 4:** Epsilon-greedy là chính sách chọn hành động. Q-learning là quy tắc cập nhật giá trị từ phần thưởng, trạng thái hiện tại, hành động và trạng thái kế tiếp. Có thể giữ chính sách và thay đổi \(\alpha\), vì hai thành phần đảm nhiệm hai vai trò khác nhau.

**Bài 5:** Phần thưởng huấn luyện của cấu hình thứ nhất có thể cao hơn vì nó khai thác nhiều hơn trong lúc tương tác, trong khi cấu hình thứ hai có thể học được lựa chọn tốt hơn. Cần lặp lại trên nhiều seed, so sánh tổng phần thưởng và regret nếu biết giá trị thật, đánh giá chính sách cuối trên giai đoạn riêng, đồng thời xem độ phân tán. Báo cáo riêng phần thưởng khi còn khám phá và chất lượng khi chạy chính sách tham lam.

## 15. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Exploration | Thử hành động để thu thập thông tin mới |
| Exploitation | Chọn hành động đang được ước lượng là tốt nhất |
| Epsilon-greedy | Khám phá với xác suất \(\varepsilon\), khai thác với xác suất \(1-\varepsilon\) |
| \(Q(a)\) | Ước lượng phần thưởng kỳ vọng của hành động trong bandit |
| \(N(a)\) | Số lần hành động đã được chọn |
| Sample average | Ước lượng bằng trung bình các phần thưởng đã quan sát |
| Constant step-size | Cập nhật với tốc độ học cố định để thích nghi với dữ liệu mới |
| Greedy action | Hành động có Q-value ước lượng lớn nhất |
| Tie-breaking | Quy tắc chọn giữa nhiều hành động đồng hạng |
| Epsilon schedule | Lịch thay đổi mức khám phá theo thời gian hoặc số lượt |
| GLIE | Chính sách ngày càng tham lam nhưng vẫn khám phá mỗi hành động vô hạn lần trong giới hạn lý thuyết phù hợp |
| Regret | Phần thưởng kỳ vọng bị mất so với luôn chọn hành động tối ưu |
| Action mask | Tập hoặc mặt nạ loại bỏ hành động không hợp lệ ở trạng thái hiện tại |

**Kết luận:** Epsilon-greedy cân bằng khám phá và khai thác bằng một quy tắc xác suất dễ hiểu: phần lớn thời gian chọn hành động có ước lượng tốt nhất, đôi khi thử một hành động ngẫu nhiên. Hiệu quả của chính sách phụ thuộc vào chất lượng ước lượng, cách cập nhật, lịch epsilon và đặc tính môi trường. Muốn đánh giá đúng, cần theo dõi phần thưởng, số lượt khám phá, độ ổn định giữa nhiều lần chạy và chất lượng của chính sách sau huấn luyện.
