# Cân bằng exploration với exploitation

Trong học tăng cường (reinforcement learning, RL), agent liên tục phải lựa chọn giữa **exploration** và **exploitation**. Exploration là thử những hành động hoặc vùng trạng thái chưa được hiểu rõ để thu thập thông tin. Exploitation là sử dụng kiến thức hiện có để chọn hành động được dự đoán mang lại reward tốt. Nếu chỉ khai thác, agent có thể mắc kẹt ở một lựa chọn chưa tối ưu; nếu chỉ khám phá, agent tiêu tốn thời gian vào những hành động chưa tạo ra kết quả tốt.

Cân bằng hai mục tiêu này là vấn đề cốt lõi của học từ tương tác. Trong multi-armed bandit, agent chọn giữa các lựa chọn có reward chưa biết. Trong deep RL, agent còn phải khám phá theo trạng thái, xử lý các chuỗi hành động dài hạn và học từ dữ liệu do chính policy tạo ra. Vì vậy, một chiến lược exploration phù hợp cần xét mức độ không chắc chắn, chi phí thử nghiệm, độ an toàn và tốc độ thay đổi của môi trường.

Bài học thuộc chương **Học tăng cường sâu** của mô-đun **AI_DEEP_LEARNING**. Nội dung đi từ multi-armed bandit đến epsilon-greedy, softmax, UCB, Thompson sampling, intrinsic motivation và entropy regularization; sau đó triển khai các phương pháp cơ bản bằng PyTorch và thiết kế thí nghiệm đánh giá.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích exploration, exploitation và regret.
2. Phân biệt multi-armed bandit với sequential reinforcement learning.
3. Diễn giải action-value estimates và uncertainty.
4. Triển khai epsilon-greedy và epsilon decay.
5. Điều chỉnh temperature trong softmax/Boltzmann exploration.
6. Giải thích optimism in the face of uncertainty và Upper Confidence Bound.
7. Mô tả Thompson sampling qua posterior distribution.
8. Phân biệt policy entropy với epistemic uncertainty.
9. Giải thích entropy bonus, intrinsic reward và curiosity-driven exploration.
10. Chọn chiến lược exploration cho action space rời rạc hoặc liên tục.
11. Nhận diện non-stationarity, reward hacking và rủi ro exploration.
12. Đánh giá exploration bằng regret, coverage, learning curves và safety metrics.
13. Thiết kế thí nghiệm so sánh các chiến lược exploration bằng PyTorch.

## 2. Exploration và exploitation

### 2.1. Hai mục tiêu cạnh tranh

Giả sử agent có một số hành động. Với mỗi hành động, agent chưa biết chính xác reward kỳ vọng.

- **Exploration:** thử một hành động để thu thập thêm bằng chứng về reward hoặc dynamics.
- **Exploitation:** chọn hành động hiện có ước lượng reward cao nhất.

Ví dụ, một hệ thống gợi ý có thể chọn nội dung đã biết là phù hợp với người dùng (exploitation), hoặc thử một nội dung ít được hiển thị để tìm hiểu sở thích mới (exploration).

Một robot có thể chọn tuyến đường đã hoạt động tốt, hoặc thử một lối đi chưa được quan sát đủ. Một hệ thống điều khiển năng lượng có thể duy trì cấu hình tiết kiệm đã biết, hoặc thử cấu hình khác để khám phá mức tiết kiệm dài hạn.

### 2.2. Vì sao không thể chỉ exploit?

Nếu agent luôn chọn hành động có estimated value lớn nhất, nó có thể bỏ lỡ hành động tốt hơn nhưng chưa được thử đủ. Ước lượng ban đầu có thể sai do:

- Số lần quan sát quá ít.
- Reward ngẫu nhiên.
- Dữ liệu train chưa đại diện.
- Môi trường thay đổi theo thời gian.
- Một hành động tốt chỉ trong một số trạng thái.

Greedy policy có thể khai thác một lựa chọn tạm thời dẫn đầu và không bao giờ thu thập dữ liệu để sửa nhận định đó.

### 2.3. Vì sao không thể chỉ explore?

Thử mọi hành động với tần suất cao làm chậm việc đạt mục tiêu. Trong môi trường thực, exploration còn có thể tốn tiền, thời gian, năng lượng hoặc gây rủi ro an toàn.

Do đó, mục tiêu không phải là khám phá càng nhiều càng tốt. Agent cần chọn lúc nào thông tin mới đủ giá trị để biện minh cho chi phí thử nghiệm.

### 2.4. Exploration phụ thuộc thời gian và ngữ cảnh

Một hành động có thể tốt ở state này nhưng kém ở state khác. Trong RL tuần tự, exploration không chỉ là chọn action ít được thử; agent có thể cần đi qua một trạng thái trung gian có reward thấp để đến vùng có reward cao hơn sau đó.

Vì vậy, chiến lược exploration phải xét cả:

- Uncertainty về reward hoặc transition.
- Giá trị tương lai của trạng thái được khám phá.
- Horizon còn lại.
- Chi phí và rủi ro của hành động.
- Thông tin đã thu thập trong lịch sử.

## 3. Multi-armed bandit: mô hình cơ bản

### 3.1. Bài toán K-armed bandit

Giả sử có \(K\) hành động (arms):

\[
\mathcal{A}=\{1,2,\ldots,K\}.
\]

Mỗi lần chọn arm \(a_t\), agent nhận reward \(r_t\) từ một phân phối chưa biết. Trong mô hình stationary đơn giản, reward kỳ vọng của arm \(a\) là:

\[
q_*(a)=\mathbb{E}[r_t\mid a_t=a].
\]

Agent muốn tìm arm có reward kỳ vọng cao nhất:

\[
a^*=\arg\max_a q_*(a).
\]

Khác với MDP, bandit cơ bản không có state transition phụ thuộc action. Mỗi lượt chọn tạo reward và cập nhật thông tin về arm được chọn.

### 3.2. Ước lượng action value

Nếu đã chọn arm \(a\) tổng cộng \(N_t(a)\) lần, sample-average estimate là:

\[
Q_t(a)=
\frac{1}{N_t(a)}
\sum_{i=1}^{N_t}
\mathbb{1}[a_i=a]r_i.
\]

Khi có reward mới \(r_t\) từ arm \(a_t\), cập nhật incremental:

\[
Q_{t+1}(a_t)
=
Q_t(a_t)+
\frac{1}{N_{t+1}(a_t)}
\left(r_t-Q_t(a_t)\right).
\]

Các arm không được chọn giữ nguyên estimate.

### 3.3. Greedy action selection

Greedy luôn chọn:

\[
a_t=\arg\max_a Q_t(a).
\]

Nếu nhiều arm có cùng estimate, có thể chọn ngẫu nhiên giữa các arm đồng hạng. Greedy không chủ động thử các arm có estimate thấp hơn, vì thế phụ thuộc mạnh vào initialization và dữ liệu ban đầu.

### 3.4. Regret

Regret đo phần reward kỳ vọng bị mất do agent không luôn chọn hành động tối ưu.

Với stationary bandit và arm tối ưu \(a^*\), expected cumulative regret sau \(T\) lượt:

\[
\mathcal{R}(T)
=
Tq_*(a^*)-
\mathbb{E}\left[
\sum_{t=1}^{T}r_t
\right].
\]

Có thể viết tương đương theo số lần chọn từng arm:

\[
\mathcal{R}(T)
=
\sum_{a:q_*(a)<q_*(a^*)}
\Delta_a\,\mathbb{E}[N_T(a)],
\]

trong đó:

\[
\Delta_a=q_*(a^*)-q_*(a).
\]

Regret thấp nghĩa là agent đã hạn chế thời gian chọn các arm kém hơn, xét theo reward kỳ vọng. Trong thí nghiệm mô phỏng, nếu biết reward means thật, có thể tính pseudo-regret trực tiếp từ số lượt chọn mỗi arm.

### 3.5. Bandit và RL tuần tự

| Đặc điểm | Multi-armed bandit | Sequential RL |
|---|---|---|
| State | Thường không có state | Có state/observation |
| Action | Chọn một arm | Chọn action ảnh hưởng state tiếp theo |
| Reward | Nhận sau mỗi lượt | Có thể tức thời hoặc trễ |
| Tác động dài hạn | Thường không có transition | Action ảnh hưởng cơ hội tương lai |
| Exploration | Học reward của arm | Học reward, transition và trạng thái |
| Thuật toán ví dụ | Epsilon-greedy, UCB, Thompson | Entropy bonus, count-based, RND, Bootstrapped DQN |

Bandit là mô hình đơn giản hữu ích để hiểu exploration, nhưng không thể đại diện toàn bộ thách thức exploration trong RL có state transition.

## 4. Epsilon-greedy

### 4.1. Quy tắc chọn hành động

Epsilon-greedy chọn ngẫu nhiên với xác suất \(\epsilon\), và chọn greedy action với xác suất \(1-\epsilon\):

\[
a_t=
\begin{cases}
\text{random action},&\text{với xác suất }\epsilon,\\
\arg\max_a Q_t(a),&\text{với xác suất }1-\epsilon.
\end{cases}
\]

Trong đó:

\[
0\leq\epsilon\leq1.
\]

- \(\epsilon=0\): luôn exploit.
- \(\epsilon=1\): luôn chọn ngẫu nhiên.
- \(0<\epsilon<1\): kết hợp exploration và exploitation.

Nếu có nhiều greedy actions đồng hạng, nên chọn ngẫu nhiên trong nhóm đó để tránh thiên lệch do thứ tự index.

### 4.2. Epsilon cố định

Epsilon cố định dễ triển khai và bảo đảm agent tiếp tục exploration trong suốt quá trình học.

Hạn chế là exploration không giảm khi estimate đã ổn định. Với bài toán stationary, agent có thể tiếp tục dành một phần đáng kể thời gian chọn các arm kém.

### 4.3. Epsilon decay

Một lịch giảm theo thời gian thường dùng:

\[
\epsilon_t=
\epsilon_{\min}
+
(\epsilon_{\max}-\epsilon_{\min})
\exp(-t/\tau).
\]

Trong đó:

- \(\epsilon_{\max}\): mức exploration ban đầu.
- \(\epsilon_{\min}\): mức exploration tối thiểu.
- \(\tau\): tốc độ giảm.

Có thể dùng lịch tuyến tính:

\[
\epsilon_t=
\max\left(
\epsilon_{\min},
\epsilon_{\max}
-
\frac{t}{T_{\mathrm{decay}}}
(\epsilon_{\max}-\epsilon_{\min})
\right).
\]

Epsilon decay phù hợp khi agent cần khám phá nhiều lúc đầu rồi khai thác nhiều hơn sau đó. Tuy nhiên, giảm quá nhanh có thể khiến agent commit vào một lựa chọn sai trước khi thu thập đủ dữ liệu.

### 4.4. Exploration floor

Đặt \(\epsilon_{\min}>0\) duy trì một mức thử nghiệm nhỏ. Điều này có thể hữu ích khi:

- Môi trường có thể thay đổi.
- Cần phát hiện hành động từng tốt nhưng nay đã suy giảm.
- Có yêu cầu duy trì coverage.
- Chi phí thử nghiệm thấp.

Với môi trường stationary và horizon hữu hạn, exploration floor lớn có thể làm giảm reward cuối kỳ. Cần chọn dựa trên mục tiêu và đặc tính môi trường.

### 4.5. Ưu và nhược điểm

Ưu điểm:

- Dễ hiểu và dễ cài đặt.
- Chi phí tính toán thấp.
- Không cần ước lượng uncertainty.
- Có thể áp dụng cho action space rời rạc.

Hạn chế:

- Random exploration không tận dụng thông tin về độ không chắc chắn.
- Mọi action không greedy có xác suất gần như giống nhau.
- Không phân biệt action kém rõ ràng với action có tiềm năng nhưng chưa được thử.
- Với action space liên tục, chọn ngẫu nhiên đồng đều có thể kém hiệu quả.

## 5. Softmax / Boltzmann exploration

### 5.1. Chọn action theo phân phối

Thay vì chọn ngẫu nhiên đồng đều ngoài greedy action, softmax biến các action values thành xác suất:

\[
P(a\mid s)=
\frac{\exp(Q(s,a)/\tau)}
{\sum_{a'}\exp(Q(s,a')/\tau)}.
\]

Trong bandit không có state, có thể viết \(Q(a)\).

Temperature \(\tau>0\) điều chỉnh độ phân tán:

- \(\tau\) nhỏ: xác suất tập trung vào action có value cao.
- \(\tau\) lớn: xác suất gần đồng đều hơn.
- \(\tau\) tiến về 0: hành vi tiến gần greedy, nếu có một action tốt nhất duy nhất.
- \(\tau\) rất lớn: khác biệt giữa các Q values ít ảnh hưởng đến xác suất.

### 5.2. Khác biệt với epsilon-greedy

Epsilon-greedy phân bổ exploration ngẫu nhiên khá đều giữa các action không greedy. Softmax cho action có Q estimate cao hơn xác suất được chọn cao hơn, ngay cả khi chưa phải action tốt nhất.

Softmax vẫn không tự mô hình hóa epistemic uncertainty. Nó chỉ phản ánh chênh lệch giữa các estimated values.

### 5.3. Temperature schedule

Có thể giảm temperature theo thời gian, tương tự epsilon decay. Temperature quá thấp từ sớm khiến policy trở nên gần greedy; temperature quá cao quá lâu khiến agent khai thác chậm.

Cần chọn schedule theo learning curve và kiểm tra độ nhạy với nhiều giá trị khởi đầu.

### 5.4. Ổn định số học

Khi Q values lớn, phép exponential trực tiếp có thể overflow. Dùng softmax ổn định bằng cách trừ maximum logit:

\[
p(a)=
\operatorname{softmax}
\left(
\frac{Q(a)-\max_{a'}Q(a')}{\tau}
\right).
\]

Các thư viện như PyTorch đã thực hiện xử lý ổn định trong hàm softmax.

## 6. Optimism và Upper Confidence Bound (UCB)

### 6.1. Optimism in the face of uncertainty

Ý tưởng optimism là xem một action chưa được quan sát đủ như có thể tốt hơn estimate hiện tại của nó. Agent chọn action dựa trên cả:

- Giá trị reward ước lượng.
- Mức độ chưa chắc chắn của estimate.

Một action ít được thử có uncertainty lớn, do đó được cộng thêm exploration bonus.

### 6.2. UCB1

Với stationary bandit có reward bị chặn trong khoảng [0,1], một công thức UCB1 phổ biến là:

\[
UCB_t(a)=
Q_t(a)+
c\sqrt{\frac{\ln t}{N_t(a)}}.
\]

Trong đó:

- \(Q_t(a)\): sample mean của arm.
- \(N_t(a)\): số lần arm được chọn.
- \(t\): tổng số lượt đã quan sát.
- \(c\): hệ số điều chỉnh exploration bonus.

Agent chọn:

\[
a_t=\arg\max_a UCB_t(a).
\]

Arm chưa được chọn có \(N_t(a)=0\); cách triển khai phổ biến là ưu tiên chọn mỗi arm ít nhất một lần trước khi áp dụng công thức.

Hằng số \(c\) lớn làm exploration mạnh hơn; \(c\) nhỏ ưu tiên exploitation hơn. Công thức và hệ số lý thuyết phụ thuộc giả định reward và biến thể UCB, nên không nên dùng một giá trị cứng cho mọi bài toán.

### 6.3. Diễn giải bonus

\[
b_t(a)=c\sqrt{\frac{\ln t}{N_t(a)}}.
\]

- \(N_t(a)\) nhỏ: bonus lớn.
- \(N_t(a)\) lớn: bonus giảm.
- \(t\) tăng: logarithm tăng chậm, tạo áp lực duy trì exploration ở các arm chưa được quan sát tương xứng.

UCB không chọn action chỉ vì chưa được thử; nó cân bằng upper confidence estimate giữa các arm.

### 6.4. Giả định và giới hạn

UCB1 cơ bản phù hợp với bandit stationary, reward bounded và các lượt reward độc lập theo arm trong mô hình chuẩn. Khi reward distribution thay đổi theo thời gian, sample mean tích lũy có thể phản ứng quá chậm.

Các biến thể cho non-stationary bandits có thể dùng sliding window, discounting hoặc exploration bonus thích ứng. Với contextual bandits, estimate còn phụ thuộc context; với deep RL, state transition khiến bài toán phức tạp hơn nhiều.

## 7. Thompson sampling

### 7.1. Ý tưởng Bayesian

Thompson sampling duy trì posterior distribution về tham số chưa biết. Mỗi lượt, agent lấy mẫu một giả thuyết từ posterior rồi chọn action tốt nhất theo giả thuyết đó.

Quy trình:

1. Duy trì posterior cho mỗi arm.
2. Lấy một mẫu tham số từ posterior.
3. Tính reward kỳ vọng theo mẫu vừa lấy.
4. Chọn arm có giá trị lấy mẫu cao nhất.
5. Quan sát reward và cập nhật posterior.

Thompson sampling vừa khai thác estimate tốt, vừa khám phá những arm có posterior uncertainty lớn.

### 7.2. Bernoulli bandit với Beta prior

Giả sử reward của arm \(a\) là Bernoulli với xác suất thành công \(\theta_a\):

\[
r\sim\operatorname{Bernoulli}(\theta_a).
\]

Chọn prior:

\[
\theta_a\sim\operatorname{Beta}(\alpha_a,\beta_a).
\]

Sau khi quan sát một success:

\[
\alpha_a\leftarrow\alpha_a+1.
\]

Sau một failure:

\[
\beta_a\leftarrow\beta_a+1.
\]

Posterior vẫn là Beta:

\[
p(\theta_a\mid\mathcal{D})
=
\operatorname{Beta}(\alpha_a,\beta_a).
\]

Thompson sampling lấy mẫu:

\[
\tilde{\theta}_a\sim
\operatorname{Beta}(\alpha_a,\beta_a)
\]

cho mỗi arm rồi chọn:

\[
a_t=\arg\max_a\tilde{\theta}_a.
\]

### 7.3. Vì sao phương pháp này tự cân bằng?

Một arm có mean posterior cao thường được chọn nhiều nhờ exploitation. Một arm có uncertainty lớn có cơ hội tạo ra sample cao, nên thỉnh thoảng được chọn để khám phá. Khi có thêm dữ liệu, posterior thu hẹp và lựa chọn trở nên ổn định hơn nếu môi trường stationary.

### 7.4. Prior và model mismatch

Posterior phụ thuộc likelihood và prior. Nếu mô hình reward sai hoặc prior không phù hợp, uncertainty ước lượng có thể không phản ánh thực tế. Thompson sampling không tự động bảo đảm exploration tốt trong mọi bài toán.

Với reward Gaussian, có thể dùng Gaussian posterior hoặc mô hình Bayesian phù hợp. Với reward phức tạp, cần chọn likelihood và cách xấp xỉ posterior tương ứng.

## 8. So sánh các chiến lược bandit

| Chiến lược | Cơ chế exploration | Thông tin cần có | Điểm mạnh | Giới hạn chính |
|---|---|---|---|---|
| Greedy | Không chủ động | Q estimates | Đơn giản | Dễ mắc kẹt |
| Epsilon-greedy | Random action với xác suất epsilon | Q estimates | Dễ triển khai | Random không theo uncertainty |
| Softmax | Lấy mẫu theo value distribution | Q estimates, temperature | Ưu tiên action có estimate tốt | Không trực tiếp mô hình hóa uncertainty |
| UCB | Optimistic confidence bonus | Mean, count và giả định uncertainty | Có cấu trúc exploration rõ | Nhạy với giả định stationary/bounded |
| Thompson sampling | Posterior sampling | Prior và posterior | Kết hợp value với uncertainty | Cần mô hình xác suất phù hợp |

Không có một thuật toán tốt nhất cho mọi môi trường. Với bandit nhỏ, có thể thử epsilon-greedy, UCB và Thompson sampling làm baselines. Với RL có state và transition phức tạp, cần cân nhắc thêm exploration dựa trên policy entropy, uncertainty hoặc intrinsic reward.

## 9. Exploration trong deep reinforcement learning

### 9.1. Từ bandit sang MDP

Trong MDP, action ảnh hưởng trạng thái tiếp theo. Một hành động có reward tức thời thấp vẫn có thể dẫn agent tới vùng trạng thái giàu reward trong tương lai.

Ví dụ, robot có thể phải đi qua một hành lang chưa biết để tìm lối tắt. Chỉ chọn action có reward tức thời cao sẽ bỏ qua lợi ích dài hạn.

Exploration trong deep RL cần khám phá:

- Action trong một state.
- Các state chưa được thăm.
- Các chuỗi action mở ra vùng trạng thái mới.
- Dynamics chưa được mô hình hóa tốt.
- Các chiến lược dài hạn có reward trễ.

### 9.2. Stochastic policy

Với policy rời rạc:

\[
\pi_\theta(a\mid s)
=
\operatorname{softmax}(z_\theta(s))_a.
\]

Lấy mẫu action theo phân phối policy tạo exploration. Khi policy học, xác suất có thể tập trung dần vào những action tốt hơn.

Stochastic policy là nguồn exploration mang tính ngẫu nhiên có điều kiện theo state. Nó không đồng nghĩa agent biết action nào chưa chắc chắn nhất.

### 9.3. Entropy regularization

Entropy của policy tại state \(s\):

\[
H(\pi(\cdot\mid s))
=
-\sum_a\pi(a\mid s)\log\pi(a\mid s).
\]

Có thể thêm entropy bonus vào objective tối đa hóa:

\[
J(\theta)
=
\mathbb{E}[G_t]
+
\beta
\mathbb{E}[H(\pi_\theta(\cdot\mid s_t))].
\]

Trong loss cần minimize, dấu tương ứng là trừ entropy bonus:

\[
\mathcal{L}_{\mathrm{actor}}
=
-\mathbb{E}[\log\pi_\theta(a_t\mid s_t)\hat{A}_t]
-\beta H(\pi_\theta).
\]

\(\beta\) lớn khuyến khích policy phân tán hơn; \(\beta\) nhỏ ưu tiên exploitation. Nếu quá lớn, policy có thể duy trì entropy cao dù đã có hành động tốt.

Entropy đo độ ngẫu nhiên của policy (thường gọi là aleatoric uncertainty), không trực tiếp đo mức độ thiếu hiểu biết của agent về environment (epistemic uncertainty).

### 9.4. Epsilon-greedy trong value-based deep RL

Với DQN, mạng dự đoán:

\[
Q_\theta(s,a).
\]

Epsilon-greedy chọn random action với xác suất epsilon và chọn argmax Q với xác suất còn lại. Đây là cách phổ biến để tạo exploration trong DQN.

Khi dùng replay buffer, cần lưu action thực sự đã được chọn cùng transition. Epsilon thường giảm theo số environment steps, không nhất thiết theo số optimizer updates.

### 9.5. Exploration trong continuous action spaces

Với action liên tục, không thể đơn giản chọn một action index ngẫu nhiên. Một số cách:

- Stochastic Gaussian policy, lấy mẫu quanh mean.
- Additive action noise cho deterministic actor.
- Ornstein–Uhlenbeck noise trong một số bài toán điều khiển có tương quan theo thời gian.
- Parameter-space noise, perturb network parameters để tạo hành vi nhất quán theo trajectory.

Nếu policy dùng tanh để giới hạn action, log-probability cần hiệu chỉnh theo biến đổi khi dùng policy-gradient objective.

### 9.6. State coverage

Một policy có thể tạo nhiều action khác nhau nhưng vẫn chỉ ghé thăm một vùng state hẹp. Với deep RL, cần quan tâm cả action diversity và state visitation coverage.

Có thể theo dõi:

- Số state bins hoặc clusters được thăm.
- Tần suất thăm từng region.
- Số environment transitions mới.
- Mức đa dạng của trajectory.
- Khả năng đạt các goal states khác nhau.

Trong state space liên tục hoặc rất lớn, coverage là khái niệm phụ thuộc cách discretize, embedding hoặc density estimate; cần công bố cách đo.

## 10. Intrinsic motivation và curiosity

### 10.1. Extrinsic và intrinsic reward

Extrinsic reward đến từ task/environment. Intrinsic reward là tín hiệu bổ sung để khuyến khích khám phá.

Reward tổng hợp:

\[
r'_t=r_t^{\mathrm{ext}}+\eta r_t^{\mathrm{int}},
\]

trong đó \(\eta\) điều chỉnh mức ảnh hưởng của intrinsic reward.

Mục tiêu là khiến agent khám phá những trạng thái hoặc chuyển tiếp mang thông tin mới, đặc biệt khi extrinsic reward thưa.

### 10.2. Count-based exploration

Trong state space rời rạc, có thể thưởng trạng thái ít được thăm:

\[
r^{\mathrm{int}}(s)=\frac{\beta}{\sqrt{N(s)+1}},
\]

với \(N(s)\) là số lần state đã được thăm.

State ít được thăm có bonus lớn hơn. Khi số lượt thăm tăng, bonus giảm.

Trong state space liên tục, đếm chính xác thường không khả thi. Có thể dùng state aggregation, hashing, density model hoặc learned representation để ước lượng novelty.

### 10.3. Prediction-error curiosity

Một mô hình dự đoán state tiếp theo hoặc feature tiếp theo. Sai số dự đoán có thể dùng làm intrinsic reward:

\[
r_t^{\mathrm{int}}
=
\| \hat{\phi}(s_{t+1})-\phi(s_{t+1}) \|^2.
\]

Nếu state mới khó dự đoán, agent nhận bonus lớn hơn. Ý tưởng này có thể khuyến khích khám phá dynamics chưa biết.

Hạn chế: môi trường có yếu tố ngẫu nhiên không thể dự đoán (aleatoric noise) có thể tạo prediction error cao liên tục dù không cung cấp thông tin hữu ích. Agent có thể theo đuổi noise thay vì khám phá có giá trị.

### 10.4. Random Network Distillation (RND)

RND dùng một target network cố định và một predictor network học bắt chước output của target trên các state đã thấy.

\[
r^{\mathrm{int}}(s)
=
\|f_{\mathrm{target}}(s)-f_{\mathrm{predictor}}(s)\|^2.
\]

State mới hoặc ít được predictor học sẽ có prediction error lớn hơn. RND là một cách xây dựng novelty signal trong state space lớn.

Cần chuẩn hóa intrinsic reward và theo dõi predictor loss. Nếu scale intrinsic reward quá lớn, agent có thể ưu tiên novelty hơn task objective.

### 10.5. Intrinsic reward và reward hacking

Agent tối ưu tổng reward, nên intrinsic reward cũng có thể bị khai thác theo cách ngoài mong muốn. Ví dụ, nếu một vùng nhiễu tạo prediction error liên tục, agent có thể ở lại đó.

Cần kiểm tra:

- Intrinsic reward theo thời gian.
- Tỷ lệ extrinsic/intrinsic return.
- State coverage thực tế.
- Task success.
- Hành vi ở vùng noise hoặc outlier.
- Tính ổn định khi thay hệ số \(\eta\).

## 11. Parameter-space exploration và Bootstrapped methods

### 11.1. Parameter-space noise

Thay vì thêm noise độc lập vào mỗi action, có thể perturb tham số policy:

\[
\tilde{\theta}=\theta+\epsilon,
\qquad
\epsilon\sim\mathcal{N}(0,\sigma^2I).
\]

Policy perturbed tạo hành vi có tính nhất quán qua nhiều bước, có thể hữu ích khi action noise độc lập làm trajectory quá giật.

Cần chọn noise scale và có thể điều chỉnh theo khoảng cách giữa hành vi perturbed và policy gốc.

### 11.2. Noisy Networks

Noisy Networks đưa tham số ngẫu nhiên có thể học được vào các layer. Mức noise được tối ưu cùng mạng, cho phép agent học cách sử dụng exploration theo state và training phase.

Khác với epsilon-greedy, NoisyNet không chỉ random chọn action; noise tác động trực tiếp đến function approximator.

### 11.3. Bootstrapped DQN

Bootstrapped DQN dùng nhiều Q-value heads hoặc ensemble members. Mỗi episode có thể chọn một head để điều khiển, tạo exploration có cấu trúc dựa trên sự khác biệt giữa các giả thuyết Q.

Nếu các heads bất đồng ở một state, agent có thể đang thiếu dữ liệu hoặc mô hình hóa chưa chắc chắn. Cách chọn head theo episode giúp duy trì một chiến lược khám phá nhất quán trong trajectory.

## 12. Safe exploration

### 12.1. Exploration có chi phí và rủi ro

Trong simulator game, thử action mới có thể ít tốn kém. Trong robot thật, hệ thống năng lượng hoặc y tế, một hành động khám phá có thể gây thiệt hại.

Không nên xem reward trung bình là tiêu chí duy nhất. Cần xác định constraint an toàn, vùng action hợp lệ và giới hạn rủi ro trước khi cho agent thử nghiệm.

### 12.2. Các cơ chế cơ bản

- Action masking để loại action không hợp lệ.
- Safety shield hoặc rule-based controller kiểm tra action trước khi thực thi.
- Constrained optimization với giới hạn cost.
- Safe set hoặc viability constraints.
- Offline simulation và staged deployment.
- Human approval hoặc emergency stop trong môi trường thật.

Các cơ chế này cần được tích hợp với environment và actuator; chỉ phạt reward khi vi phạm không bảo đảm agent sẽ không thử hành động nguy hiểm.

### 12.3. Reward và cost riêng biệt

Có thể mô hình hóa reward và safety cost riêng:

\[
\max_\pi\ \mathbb{E}_\pi[G^{\mathrm{reward}}],
\]

với ràng buộc:

\[
\mathbb{E}_\pi[G^{\mathrm{cost}}]\leq d.
\]

Cách này làm rõ trade-off giữa hiệu quả và giới hạn an toàn. Trong một số ứng dụng, cần giới hạn xác suất vi phạm hoặc worst-case risk thay vì chỉ giới hạn cost trung bình.

## 13. Non-stationary environments

### 13.1. Khi reward thay đổi

Trong non-stationary bandit, reward means có thể thay đổi theo thời gian. Sample average tích lũy mọi quan sát với trọng số bằng nhau, nên phản ứng chậm với thay đổi gần đây.

Có thể dùng constant step-size update:

\[
Q_{t+1}(a_t)
=
Q_t(a_t)+\alpha(r_t-Q_t(a_t)),
\]

với \(\alpha\) cố định. Các quan sát gần đây có ảnh hưởng lớn hơn các quan sát cũ.

### 13.2. Discounted counts và sliding window

Một số chiến lược chỉ dùng các quan sát gần đây hoặc giảm trọng số quan sát cũ. Điều này giúp thích nghi với môi trường thay đổi, nhưng làm tăng variance nếu dữ liệu gần đây ít.

### 13.3. Exploration để phát hiện thay đổi

Khi policy gần greedy, agent có thể không phát hiện arm từng tốt nay đã kém. Một mức exploration floor hoặc change detector có thể giúp phát hiện drift.

Cần phân biệt exploration để học ban đầu với exploration để duy trì khả năng thích nghi. Hai mục tiêu này có thể cần schedule khác nhau.

## 14. Triển khai các chiến lược bandit bằng PyTorch

Ví dụ dưới đây dùng K-armed Bernoulli bandit. Mỗi arm trả reward 0 hoặc 1 với xác suất thành công riêng. Đây là môi trường mô phỏng stationary để so sánh các quy tắc chọn action.

### 14.1. Môi trường Bernoulli bandit

~~~python
import torch


class BernoulliBandit:
    def __init__(self, probabilities, seed=0):
        self.probabilities = torch.as_tensor(
            probabilities,
            dtype=torch.float32,
        )
        self.generator = torch.Generator().manual_seed(seed)

    @property
    def num_arms(self):
        return self.probabilities.numel()

    def step(self, action):
        probability = self.probabilities[action]
        sample = torch.rand((), generator=self.generator)
        return float(sample < probability)


probabilities = [0.15, 0.35, 0.55, 0.45, 0.25]
env = BernoulliBandit(probabilities, seed=7)
~~~

### 14.2. Epsilon-greedy agent

~~~python
import torch


class EpsilonGreedy:
    def __init__(self, num_arms, epsilon=0.1):
        self.values = torch.zeros(num_arms, dtype=torch.float32)
        self.counts = torch.zeros(num_arms, dtype=torch.long)
        self.epsilon = epsilon

    def select_action(self):
        if torch.rand(()) < self.epsilon:
            return int(torch.randint(len(self.values), (1,)).item())

        best_value = self.values.max()
        candidates = torch.where(self.values == best_value)[0]
        index = torch.randint(len(candidates), (1,))
        return int(candidates[index].item())

    def update(self, action, reward):
        self.counts[action] += 1
        step_size = 1.0 / self.counts[action].item()
        self.values[action] += step_size * (
            reward - self.values[action]
        )


agent = EpsilonGreedy(num_arms=5, epsilon=0.1)
~~~

### 14.3. Epsilon decay

~~~python
import math


def epsilon_schedule(step, epsilon_start=1.0, epsilon_end=0.05, decay=500):
    fraction = math.exp(-step / decay)
    return epsilon_end + (epsilon_start - epsilon_end) * fraction


for step in range(5):
    print(step, epsilon_schedule(step))
~~~

Trong training loop, cập nhật agent.epsilon theo số environment steps. Không nên giảm epsilon theo số optimizer updates nếu số environment interactions mỗi update thay đổi mà không hiệu chỉnh lịch.

### 14.4. Softmax action selection

~~~python
import torch
from torch.distributions import Categorical


def softmax_action(values, temperature=0.2):
    if temperature <= 0:
        raise ValueError("temperature phải dương")

    logits = values / temperature
    distribution = Categorical(logits=logits)
    return int(distribution.sample().item())


values = torch.tensor([0.1, 0.4, 0.8, 0.5, 0.2])
action = softmax_action(values, temperature=0.3)
print(action)
~~~

PyTorch Categorical xử lý logits bằng log-softmax ổn định. Khi temperature nhỏ, cần kiểm tra phân phối có bị tập trung quá sớm hay không.

### 14.5. UCB1 agent

~~~python
import math
import torch


class UCB1:
    def __init__(self, num_arms, coefficient=math.sqrt(2.0)):
        self.values = torch.zeros(num_arms, dtype=torch.float32)
        self.counts = torch.zeros(num_arms, dtype=torch.long)
        self.total_steps = 0
        self.coefficient = coefficient

    def select_action(self):
        untried = torch.where(self.counts == 0)[0]
        if len(untried) > 0:
            return int(untried[0].item())

        bonus = self.coefficient * torch.sqrt(
            math.log(self.total_steps) / self.counts.float()
        )
        upper_bounds = self.values + bonus
        return int(torch.argmax(upper_bounds).item())

    def update(self, action, reward):
        self.total_steps += 1
        self.counts[action] += 1

        count = self.counts[action].item()
        self.values[action] += (
            reward - self.values[action]
        ) / count


ucb_agent = UCB1(num_arms=5, coefficient=math.sqrt(2.0))
~~~

Code khởi tạo bằng cách thử mỗi arm ít nhất một lần, rồi áp dụng UCB1. Hệ số coefficient là hyperparameter cần đánh giá; công thức cổ điển có các hệ số lý thuyết cụ thể theo giả định reward [0,1].

### 14.6. Thompson sampling với Beta posterior

~~~python
import torch
from torch.distributions import Beta


class BetaThompsonSampling:
    def __init__(self, num_arms, prior_alpha=1.0, prior_beta=1.0):
        self.alpha = torch.full(
            (num_arms,),
            float(prior_alpha),
        )
        self.beta = torch.full(
            (num_arms,),
            float(prior_beta),
        )

    def select_action(self):
        samples = Beta(self.alpha, self.beta).sample()
        return int(torch.argmax(samples).item())

    def update(self, action, reward):
        if reward not in (0, 1, 0.0, 1.0):
            raise ValueError("Bernoulli reward phải bằng 0 hoặc 1")

        if reward == 1:
            self.alpha[action] += 1.0
        else:
            self.beta[action] += 1.0


thompson_agent = BetaThompsonSampling(num_arms=5)
~~~

Mô hình Beta-Bernoulli chỉ phù hợp khi reward là nhị phân theo likelihood giả định. Với reward liên tục hoặc có cấu trúc khác, cần chọn posterior model phù hợp.

### 14.7. Chạy một thí nghiệm bandit

~~~python
import torch


def run_bandit(env, agent, steps=2000):
    rewards = []
    actions = []

    for _ in range(steps):
        action = agent.select_action()
        reward = env.step(action)
        agent.update(action, reward)

        rewards.append(reward)
        actions.append(action)

    return (
        torch.tensor(rewards, dtype=torch.float32),
        torch.tensor(actions, dtype=torch.long),
    )


probabilities = [0.15, 0.35, 0.55, 0.45, 0.25]
env = BernoulliBandit(probabilities, seed=7)
agent = EpsilonGreedy(num_arms=len(probabilities), epsilon=0.1)

rewards, actions = run_bandit(env, agent, steps=2000)
print("mean reward:", rewards.mean().item())
print("arm counts:", torch.bincount(actions, minlength=len(probabilities)))
~~~

Để so sánh công bằng, tạo environment với cùng reward probabilities và seed protocol cho từng agent. Trong đánh giá nhiều lần, dùng nhiều seeds và báo mean/std thay vì chỉ một run. Có thể tính pseudo-regret vì reward means thật đã biết trong simulator.

## 15. Intrinsic reward và entropy trong PyTorch

### 15.1. Count-based bonus đơn giản

~~~python
import math


def count_based_bonus(state_count, coefficient=0.1):
    return coefficient / math.sqrt(state_count + 1.0)


for count in (0, 1, 4, 25, 100):
    print(count, count_based_bonus(count))
~~~

Đây là minh họa cho state đã được rời rạc hóa hoặc gom nhóm. Với continuous state, cần định nghĩa cách ánh xạ state vào bins hoặc representation trước khi đếm.

### 15.2. Entropy bonus cho categorical policy

~~~python
import torch
import torch.nn.functional as F
from torch.distributions import Categorical


def actor_loss_with_entropy(logits, actions, advantages, entropy_coefficient=0.01):
    distribution = Categorical(logits=logits)
    log_prob = distribution.log_prob(actions)
    entropy = distribution.entropy()

    policy_loss = -(log_prob * advantages.detach()).mean()
    entropy_bonus = entropy.mean()

    loss = policy_loss - entropy_coefficient * entropy_bonus

    return loss, {
        "policy_loss": policy_loss.detach(),
        "entropy": entropy_bonus.detach(),
    }


logits = torch.randn(32, 4)
actions = Categorical(logits=logits).sample()
advantages = torch.randn(32)

loss, metrics = actor_loss_with_entropy(
    logits,
    actions,
    advantages,
    entropy_coefficient=0.01,
)
~~~

Nếu dùng logits đã qua softmax, cần tránh truyền nhầm vào tham số logits của Categorical; Categorical(logits=...) nhận raw logits, còn Categorical(probs=...) nhận xác suất hợp lệ.

## 16. Thiết kế thí nghiệm so sánh exploration

### 16.1. Baselines

Với bandit, tối thiểu có thể so sánh:

1. Greedy với initialization được mô tả rõ.
2. Epsilon-greedy cố định.
3. Epsilon decay.
4. Softmax với temperature schedule.
5. UCB1.
6. Thompson sampling.

Với deep RL, thêm baseline theo thuật toán phù hợp:

- DQN epsilon-greedy.
- Actor–critic có entropy bonus.
- Gaussian action noise cho deterministic policy.
- Intrinsic reward như count-based hoặc RND.
- Bootstrapped/ensemble exploration nếu phù hợp.

### 16.2. Giữ điều kiện so sánh nhất quán

- Cùng environment và reward distributions.
- Cùng số environment interactions.
- Cùng quy tắc reset và terminal.
- Cùng ngân sách compute khi có thể.
- Nhiều random seeds.
- Chọn hyperparameters trên validation hoặc tuning environments.
- Không chọn cấu hình theo test result.

Trong RL, số environment steps là thước đo quan trọng. Hai thuật toán có cùng số optimizer updates nhưng số interactions khác nhau không nhất thiết có ngân sách dữ liệu tương đương.

### 16.3. Metric

**Cumulative reward:** tổng reward thu được theo thời gian.

**Average reward:** reward trung bình theo lượt hoặc episode.

**Cumulative regret:** chênh lệch giữa reward tối ưu kỳ vọng và reward agent thu được trong bandit có oracle means.

**Simple regret:** chênh lệch giữa reward tối ưu và reward của action được agent chọn làm tốt nhất sau giai đoạn exploration.

**Time to threshold:** số bước cần để đạt một mức performance định trước.

**Coverage:** số arm, state bins, regions hoặc goals được khám phá.

**Safety metrics:** số lần vi phạm constraint, collision hoặc hành động không hợp lệ.

### 16.4. Learning curves và uncertainty

Vẽ cumulative reward hoặc episode return theo environment steps. Tổng hợp qua nhiều seeds và hiển thị mean cùng confidence interval hoặc standard deviation.

Không chỉ so kết quả cuối cùng. Một phương pháp có thể học nhanh hơn lúc đầu nhưng đạt plateau thấp hơn; phương pháp khác có thể học chậm nhưng tốt hơn về cuối.

### 16.5. Ablation

Có thể thay từng thành phần:

- Epsilon start, epsilon end và decay duration.
- Softmax temperature.
- UCB coefficient.
- Thompson prior.
- Entropy coefficient.
- Intrinsic reward coefficient.
- Noise scale.
- State representation hoặc novelty estimator.

Thay một nhóm thành phần có kiểm soát giúp xác định yếu tố nào tạo cải thiện.

## 17. Các lỗi thường gặp

**Chỉ exploit từ đầu.** Greedy có thể mắc kẹt vì estimate ban đầu sai. Dùng exploration strategy và kiểm tra độ nhạy với initialization.

**Explore ngẫu nhiên quá lâu.** Agent tiếp tục chọn action kém dù đã có đủ dữ liệu. Dùng schedule hoặc uncertainty-aware exploration phù hợp.

**Giảm epsilon quá nhanh.** Agent có thể khóa vào action chưa tối ưu. Kiểm tra learning curve và regret, không chỉ reward ngắn hạn.

**Nhầm softmax temperature với reward scale.** Temperature tác động độ sắc của phân phối; scale Q values cũng ảnh hưởng tương tự. Cần giữ cách scale nhất quán.

**Dùng UCB khi giả định không phù hợp.** UCB1 cơ bản dựa trên bandit stationary và reward bounded. Non-stationary hoặc contextual setting cần biến thể phù hợp.

**Dùng Thompson sampling với likelihood sai.** Beta-Bernoulli không phù hợp với reward liên tục tùy ý. Chọn posterior theo mô hình dữ liệu.

**Nhầm entropy với epistemic uncertainty.** Policy entropy đo độ ngẫu nhiên của action distribution; nó không cho biết trực tiếp model uncertainty.

**Intrinsic reward chi phối task reward.** Agent có thể khám phá noise hoặc trạng thái vô ích. Theo dõi tỷ lệ reward và task success.

**Đánh giá chỉ bằng cumulative reward.** Cần thêm regret, coverage, time-to-threshold và safety metrics tùy bài toán.

**Bỏ qua non-stationarity.** Estimate tích lũy có thể lỗi thời khi môi trường thay đổi. Dùng recency weighting, change detection hoặc exploration floor.

**Không tính chi phí exploration.** Thử action nguy hiểm hoặc đắt đỏ có thể không chấp nhận được. Thiết kế safe exploration và fallback.

**So sánh bằng một seed.** Kết quả phụ thuộc stochasticity. Dùng nhiều seeds và báo độ biến thiên.

## 18. Bài tập thực hành

### Bài 1. Phân biệt exploration và exploitation

Một hệ thống gợi ý có ba nội dung với reward kỳ vọng chưa biết. Nội dung A có nhiều lượt xem và reward trung bình cao nhất hiện tại; nội dung B ít lượt xem nhưng estimate còn không chắc chắn.

1. Nêu một quyết định exploitation.
2. Nêu một quyết định exploration.
3. Vì sao luôn chọn A có thể không tối ưu dài hạn?
4. Nêu một chi phí có thể phát sinh khi exploration quá mạnh.

### Bài 2. Epsilon-greedy

Có ba action với estimates:

\[
Q=[0.2,\ 0.7,\ 0.5]
\]

và \(\epsilon=0.2\).

1. Xác suất chọn greedy action theo epsilon-greedy là bao nhiêu nếu greedy action duy nhất?
2. Xác suất mỗi action nhận được từ nhánh random là bao nhiêu?
3. Tính xác suất tổng chọn từng action.
4. Điều gì thay đổi nếu epsilon bằng 0?

### Bài 3. Softmax temperature

Cho:

\[
Q=[1,\ 2,\ 3].
\]

1. Viết công thức xác suất softmax theo temperature \(\tau\).
2. Mô tả phân phối khi \(\tau\) rất nhỏ.
3. Mô tả phân phối khi \(\tau\) rất lớn.
4. Vì sao cần kiểm tra temperature cùng reward/Q scale?

### Bài 4. UCB

Có hai arm:

- Arm A: estimate 0.6, được chọn 100 lần.
- Arm B: estimate 0.5, được chọn 4 lần.

Với tổng số lượt \(t=104\) và \(c=1\):

1. Viết UCB score cho từng arm.
2. Giải thích vì sao arm B có thể được chọn dù estimate thấp hơn.
3. Điều gì xảy ra với exploration bonus khi số lần chọn arm tăng?

### Bài 5. Thompson sampling

Một arm có Beta posterior:

\[
\operatorname{Beta}(\alpha=4,\beta=6).
\]

1. Viết posterior mean.
2. Nếu quan sát thêm một success, posterior mới là gì?
3. Nếu quan sát thêm một failure, posterior mới là gì?
4. Vì sao Thompson sampling không chỉ chọn arm có posterior mean cao nhất?

### Bài 6. Thiết kế thí nghiệm

Thiết kế thí nghiệm so sánh epsilon-greedy, UCB và Thompson sampling trên Bernoulli bandit. Nêu số arms, reward probabilities, số steps, seeds, metrics và cách bảo đảm so sánh công bằng.

### Gợi ý tự đối chiếu

**Bài 1.**

Luôn chọn A là exploitation. Thử B để thu thập thêm reward là exploration. B có thể có reward kỳ vọng thật cao nhưng estimate chưa đủ dữ liệu. Exploration quá mạnh có thể làm giảm reward hiện tại, tăng chi phí hoặc tạo rủi ro.

**Bài 2.**

Greedy action là action 2. Nhánh exploit đóng góp xác suất 0.8 cho action 2; nhánh random đóng góp \(0.2/3\) cho mỗi action. Tổng xác suất:

\[
P(a_1)=0.0667,\quad
P(a_2)=0.8667,\quad
P(a_3)=0.0667.
\]

Khi epsilon bằng 0, action 2 luôn được chọn.

**Bài 3.**

\[
P(a_i)=\frac{\exp(Q_i/\tau)}
{\sum_j\exp(Q_j/\tau)}.
\]

Temperature rất nhỏ làm xác suất tập trung vào action có Q lớn nhất. Temperature rất lớn làm xác suất gần đồng đều. Nếu Q scale tăng nhưng temperature giữ nguyên, phân phối có thể sắc hơn; cần chọn cả hai nhất quán.

**Bài 4.**

\[
UCB(A)=0.6+\sqrt{\frac{\ln104}{100}},
\]

\[
UCB(B)=0.5+\sqrt{\frac{\ln104}{4}}.
\]

Arm B có bonus lớn hơn nhiều vì mới được thử ít lần, nên upper confidence estimate có thể vượt arm A. Khi count tăng, bonus giảm.

**Bài 5.**

Posterior mean là \(4/(4+6)=0.4\). Sau success: Beta(5,6). Sau failure: Beta(4,7). Thompson sampling lấy mẫu từ posterior thay vì chỉ chọn posterior mean lớn nhất, nhờ đó uncertainty vẫn ảnh hưởng quyết định.

**Bài 6.**

Dùng cùng một danh sách reward probabilities cố định, chẳng hạn 5 arms; mỗi thuật toán chạy cùng số steps trên nhiều seeds. Ghi cumulative reward, pseudo-regret, arm counts và learning curves. Epsilon schedule, UCB coefficient và prior được chọn trên validation hoặc cấu hình trước. Báo mean/std qua seeds, cùng quy tắc khởi tạo và số interactions.

## 19. Checklist cân bằng exploration và exploitation

- **Xác định bài toán:** bandit hay sequential MDP; stationary hay non-stationary.
- **Định nghĩa reward:** scale, variance, delay và chi phí thử nghiệm.
- **Khởi tạo estimates:** ghi rõ prior hoặc initialization.
- **Chọn baseline:** greedy, epsilon-greedy, softmax, UCB hoặc Thompson.
- **Thiết kế schedule:** epsilon, temperature, bonus hoặc noise scale.
- **Đo uncertainty:** phân biệt uncertainty của model với policy entropy.
- **Chọn intrinsic reward:** chỉ khi extrinsic reward chưa đủ hướng dẫn exploration.
- **Kiểm soát an toàn:** action mask, safety shield, constraints và fallback.
- **Theo dõi coverage:** action, state, trajectory hoặc goal coverage.
- **Đánh giá regret:** dùng oracle reward means khi có thể.
- **Đánh giá learning curve:** cùng environment steps và nhiều seeds.
- **Kiểm tra non-stationarity:** xem estimate có thích nghi với drift không.
- **Phân tích lỗi:** reward hacking, false novelty, noise chasing và premature convergence.
- **Tái lập:** lưu seed, environment, reward distribution, exploration schedule và checkpoint.

**Ghi nhớ:** Exploration thu thập thông tin; exploitation sử dụng kiến thức hiện có để tối đa hóa reward. Epsilon-greedy và softmax là các cách đơn giản điều khiển ngẫu nhiên hành động; UCB cộng bonus lạc quan cho estimate chưa chắc chắn; Thompson sampling chọn action qua posterior sampling. Trong deep RL, exploration còn cần khám phá state space và chuỗi hành động dài hạn. Policy entropy, intrinsic reward, parameter noise và ensemble uncertainty là các công cụ bổ sung với giả định và giới hạn khác nhau. Hãy đánh giá bằng reward, regret, coverage, tốc độ học và safety, trên nhiều seeds và cùng ngân sách environment interactions.

