# Huấn luyện nhiều tác tử trong môi trường hợp tác hoặc cạnh tranh và phân tích tính không dừng khi các chính sách cùng thay đổi

Trong học tăng cường nhiều tác tử (multi-agent reinforcement learning, MARL), nhiều agent cùng hành động trong một môi trường. Mỗi agent có thể quan sát một phần trạng thái, chọn hành động theo chính sách riêng và nhận phần thưởng chung hoặc phần thưởng riêng. Các agent có thể phối hợp để hoàn thành một mục tiêu, cạnh tranh tài nguyên, đối đầu trực tiếp hoặc tham gia một trò chơi có lợi ích đan xen.

Điểm khó cốt lõi là **môi trường mà một agent học được thay đổi khi chính sách của các agent khác thay đổi**. Ngay cả khi luật vật lý và quy tắc chuyển trạng thái của trò chơi không đổi, phân phối hành động của đối thủ/đồng đội vẫn thay đổi trong quá trình huấn luyện. Vì thế, dữ liệu mà agent thu thập ở giai đoạn trước có thể không còn đại diện cho tương tác hiện tại. Đây là nguồn gốc quan trọng của tính không dừng (non-stationarity) trong MARL.

Trong môi trường hợp tác, thách thức thường nằm ở phối hợp, credit assignment và học biểu diễn giá trị chung. Trong môi trường cạnh tranh, agent cần thích nghi với chiến lược của đối thủ, tránh khai thác quá mức một đối thủ cố định và đánh giá khả năng chống lại các chính sách chưa từng gặp. Với trò chơi tổng quát (general-sum), một hành động có thể có lợi cho agent này nhưng gây thiệt hại cho agent khác mà không tạo thành đối kháng zero-sum.

Bài học này xây dựng nền tảng mô hình hóa trò chơi nhiều tác tử, giải thích vì sao các chính sách cùng thay đổi khiến quá trình học mất tính dừng, trình bày các kiến trúc centralized training with decentralized execution, value factorization, policy optimization và self-play, sau đó đưa ra cách đánh giá hợp tác/cạnh tranh bằng thí nghiệm có thể tái lập.

Bài học thuộc chương **Học tăng cường sâu** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc cốt lõi:** Khi một agent cập nhật chính sách, môi trường hiệu dụng mà các agent còn lại quan sát cũng thay đổi. Muốn học ổn định và đánh giá đáng tin cậy, cần mô hình hóa joint policy, theo dõi độ trễ của dữ liệu, huấn luyện trên nhiều tình huống tương tác và kiểm tra chính sách với các đối thủ/đồng đội đã được đóng băng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa agent, joint action, joint policy, Markov game và Dec-POMDP.
2. Phân biệt môi trường hợp tác, cạnh tranh zero-sum và trò chơi general-sum.
3. Giải thích non-stationarity do các chính sách khác cùng thay đổi.
4. Phân tích tác động của policy drift lên transition/reward distributions và replay buffer.
5. Phân biệt independent learning với centralized training and decentralized execution (CTDE).
6. Mô tả centralized critic, decentralized actor và parameter sharing.
7. Giải thích credit assignment trong cooperative MARL.
8. Phân biệt VDN, QMIX, MADDPG và MAPPO ở mức ý tưởng.
9. Thiết kế self-play, opponent sampling và population-based training.
10. Hiểu Nash equilibrium, best response, exploitability và NashConv.
11. Nhận diện cycling, overfitting đối thủ và non-transitive strategies.
12. Viết skeleton PyTorch cho actor-critic nhiều tác tử kiểu MAPPO.
13. Đánh giá team performance, per-agent performance, cross-play và robustness.
14. Thiết kế protocol huấn luyện/đánh giá tránh leakage và báo cáo compute hợp lý.

## 2. Mô hình hóa môi trường nhiều tác tử

### 2.1. Từ MDP sang Markov game

Trong MDP đơn tác tử, agent chọn hành động a trong trạng thái s, môi trường chuyển sang trạng thái mới và trả reward. Với N agent, hành động của môi trường là joint action:

\[
\mathbf a_t=(a_t^1,a_t^2,\ldots,a_t^N).
\]

Một Markov game có thể được mô tả bởi:

\[
\mathcal G=
(\mathcal N,\mathcal S,\{\mathcal A_i\}_{i=1}^N,
P,\{r_i\}_{i=1}^N,\gamma),
\]

trong đó:

- \(\mathcal N\): tập agent;
- \(\mathcal S\): không gian trạng thái toàn cục;
- \(\mathcal A_i\): không gian hành động của agent i;
- \(P(s'\mid s,\mathbf a)\): transition kernel theo joint action;
- \(r_i(s,\mathbf a,s')\): reward của agent i;
- \(\gamma\): discount factor.

Trong cooperative game, reward có thể giống nhau cho mọi agent. Trong competitive game, reward có thể đối nghịch. Trong general-sum game, mỗi agent có reward riêng và không nhất thiết tổng reward bằng zero.

### 2.2. Joint policy

Mỗi agent có chính sách:

\[
\pi_i(a_i\mid o_i)
\]

hoặc với thông tin lịch sử:

\[
\pi_i(a_i\mid h_i),
\]

trong đó \(o_i\) là observation hiện tại và \(h_i\) là chuỗi observation/action mà agent đã thấy. Nếu các agent hành động độc lập có điều kiện theo quan sát riêng, joint policy thường được factorize:

\[
\boldsymbol\pi(\mathbf a\mid\mathbf o)
=
\prod_{i=1}^{N}\pi_i(a_i\mid o_i).
\]

Nếu có communication hoặc shared latent variable, joint policy có thể chứa phụ thuộc phức tạp hơn.

### 2.3. Observation và partial observability

Trong nhiều môi trường, agent i không nhìn thấy trạng thái toàn cục s. Agent chỉ nhận:

\[
o_i\sim O_i(o_i\mid s).
\]

Ví dụ, robot chỉ biết cảm biến cục bộ; người chơi không biết vị trí đối thủ ngoài tầm nhìn; mỗi node trong mạng phân tán chỉ thấy neighbor states. Partial observability làm việc suy luận trạng thái và phối hợp khó hơn.

### 2.4. Return của từng agent

Return chiết khấu:

\[
G_t^i=\sum_{k=0}^{T-t-1}\gamma^k r_{t+k}^i.
\]

Giá trị của joint policy có thể viết:

\[
J_i(\boldsymbol\pi)
=
\mathbb E_{\boldsymbol\pi,P}
\left[\sum_{t=0}^{T-1}\gamma^t r_t^i\right].
\]

Trong cooperative setting, thường tối ưu tổng/team return. Trong competitive setting, agent i tối đa hóa \(J_i\) trong khi đối thủ tối đa hóa objective của họ.

## 3. Ba loại quan hệ giữa các tác tử

### 3.1. Hợp tác

Các agent cùng hướng tới một mục tiêu, thường nhận shared reward:

\[
r_1=r_2=\cdots=r_N=r_{\mathrm{team}}.
\]

Ví dụ:

- Nhiều robot cùng nâng và di chuyển một vật;
- Nhiều xe tự hành phối hợp tránh tắc nghẽn;
- Nhiều agent trong game cùng hoàn thành nhiệm vụ;
- Các node phân tán phối hợp phân bổ tài nguyên.

Thành công phụ thuộc vào coordination: mỗi agent có thể phải thực hiện hành động khác nhau để tạo ra kết quả chung.

### 3.2. Cạnh tranh zero-sum

Trong hai-player zero-sum game:

\[
r_1=-r_2.
\]

Lợi ích của một bên là tổn thất của bên kia. Ví dụ, trò chơi đối kháng có một bên thắng và một bên thua với tổng payoff cố định.

Mục tiêu lý thuyết thường gắn với minimax và Nash equilibrium. Tuy nhiên, huấn luyện deep RL không tự động hội tụ đến equilibrium.

### 3.3. General-sum game

Trong general-sum game:

\[
r_i\ne r_j,\qquad
\sum_i r_i \text{ không nhất thiết bằng }0.
\]

Ví dụ, nhiều công ty cùng cạnh tranh nhưng có thể cùng hưởng lợi từ thị trường mở rộng; các phương tiện có mục tiêu riêng nhưng vẫn cần tránh va chạm; nhiều dịch vụ cùng chia sẻ hạ tầng.

Một hành động có thể tăng reward của cả hai agent, tăng reward của một bên và giảm của bên kia, hoặc làm cả hai cùng thiệt hại. Vì vậy, không thể dùng một scalar team reward để mô tả mọi mục tiêu.

### 3.4. So sánh

| Đặc điểm | Hợp tác | Zero-sum | General-sum |
|---|---|---|---|
| Reward | Thường chung | Đối nghịch | Riêng, có thể liên hệ |
| Mục tiêu | Tối ưu team outcome | Tối đa hóa payoff trước đối thủ | Tìm chiến lược cân bằng lợi ích |
| Khó khăn chính | Coordination, credit assignment | Strategic response, exploitability | Trade-off, equilibrium selection |
| Đánh giá | Team return, success, fairness | Win rate, exploitability | Reward vector, welfare, equilibrium diagnostics |
| Thuật toán thường gặp | VDN, QMIX, MAPPO | Self-play, minimax methods, PSRO | Multi-objective/game-theoretic MARL |

## 4. Dec-POMDP và cooperative MARL

Một Decentralized Partially Observable Markov Decision Process (Dec-POMDP) thường mô tả bài toán hợp tác có nhiều agent, partial observations và shared reward.

Một mô hình điển hình:

\[
\mathcal M=
(\mathcal N,\mathcal S,\{\mathcal A_i\},
P,\{O_i\},R,\gamma).
\]

Các agent cùng tối đa hóa team return:

\[
J(\boldsymbol\pi)=
\mathbb E_{\boldsymbol\pi}
\left[\sum_t\gamma^tR(s_t,\mathbf a_t)\right].
\]

### 4.1. Decentralized execution

Mỗi agent chỉ dùng thông tin cục bộ khi hành động. Đây là yêu cầu quan trọng trong hệ thống phân tán hoặc môi trường agent không thể chia sẻ trạng thái toàn cục khi triển khai.

### 4.2. Coordination

Để phối hợp, agent cần học khi nào nên chia vai trò, nhường đường, chia sẻ tài nguyên hoặc đồng bộ thời điểm hành động. Shared reward đơn thuần có thể không nói rõ agent nào đã đóng góp như thế nào.

### 4.3. Communication

Có thể thêm communication channel cho phép agent trao đổi messages. Communication giúp phối hợp khi thông tin cục bộ không đủ, nhưng tạo thêm chi phí bandwidth, latency, message reliability và attack surface. Nếu môi trường yêu cầu decentralized execution không có communication, policy không được dựa vào message lúc inference.

## 5. Non-stationarity: vì sao môi trường hiệu dụng thay đổi?

### 5.1. Transition hiệu dụng của một agent

Xét agent i. Nếu các agent khác dùng joint policy \(\boldsymbol\pi_{-i}\), agent i có thể xem phần còn lại của hệ thống như một môi trường hiệu dụng:

\[
P_i^{\boldsymbol\pi_{-i}}(s'\mid s,a_i)
=
\sum_{\mathbf a_{-i}}
P(s'\mid s,a_i,\mathbf a_{-i})
\boldsymbol\pi_{-i}(\mathbf a_{-i}\mid \mathbf o_{-i}).
\]

Công thức là dạng rút gọn khi joint observations/histories đã được điều kiện hóa. Với partial observability, cần lấy kỳ vọng thêm trên phân phối observation/history do trạng thái và dynamics tạo ra. Điểm quan trọng là phân phối hành động của các agent còn lại phụ thuộc policy của họ.

Khi các chính sách \(\boldsymbol\pi_{-i}\) thay đổi, transition kernel hiệu dụng này cũng thay đổi dù luật chuyển trạng thái gốc P không đổi.

Reward kỳ vọng hiệu dụng cũng thay đổi:

\[
r_i^{\boldsymbol\pi_{-i}}(s,a_i)
=
\mathbb E_{\mathbf a_{-i}\sim\boldsymbol\pi_{-i}}
[r_i(s,a_i,\mathbf a_{-i})].
\]

### 5.2. Phân phối dữ liệu thay đổi

Policy drift làm thay đổi state visitation distribution:

\[
d^{\boldsymbol\pi_t}(s)
\ne
d^{\boldsymbol\pi_{t+1}}(s).
\]

Agent có thể gặp trạng thái, hành động của đối thủ và kết quả tương tác khác với dữ liệu thu thập trước đó.

### 5.3. Vì sao replay buffer trở nên stale?

Replay buffer lưu transition được thu thập dưới các chính sách cũ. Khi đồng đội/đối thủ thay đổi, các transition cũ có thể không đại diện cho joint behavior hiện tại. Agent học từ dữ liệu lịch sử có thể ước lượng sai Q-values hoặc policy gradients.

### 5.4. Ví dụ đơn giản

Hai robot cùng đi qua một hành lang hẹp. Robot A học chính sách “luôn đi trước”; robot B ban đầu thường nhường đường. Sau đó B cập nhật chính sách và cũng tiến lên. Hành động “đi thẳng” của A trước đây thường dẫn đến tiến triển an toàn, nhưng nay có thể gây va chạm. Luật vật lý không đổi; chính sách B thay đổi làm kết quả hành động A thay đổi.

### 5.5. Non-stationarity không chỉ là noise

Nó có cấu trúc và phụ thuộc vào learning dynamics của các agent. Thay đổi có thể nhanh, chậm, tuần hoàn hoặc đột ngột; một đối thủ có thể đổi chiến lược sau khi phát hiện exploit. Do đó, tăng dữ liệu hoặc tăng model size không tự giải quyết được.

## 6. Các nguồn gây non-stationarity

1. **Simultaneous policy updates:** nhiều agent cùng cập nhật trong một giai đoạn, khiến mỗi agent liên tục học trước một target đang dịch chuyển.
2. **Changing exploration:** entropy/noise schedules làm phân phối hành động của agent thay đổi.
3. **Replay staleness:** dữ liệu cũ được thu thập dưới policy khác.
4. **Opponent adaptation:** đối thủ quan sát và phản ứng với chiến lược hiện tại.
5. **Team coordination changes:** một agent thay đổi hành vi khiến vai trò của các agent khác phải thay đổi.
6. **Population changes:** tập đối thủ/đồng đội được sampling thay đổi theo thời gian.
7. **Environment curriculum:** độ khó, map, spawn hoặc task distribution thay đổi.
8. **Partial observability:** agent không phân biệt được môi trường thay đổi do trạng thái ẩn hay do policy khác drift.

Cần tách non-stationarity do các agent học với thay đổi ngoại sinh của môi trường, vì cách chẩn đoán và biện pháp khắc phục có thể khác nhau.

## 7. Independent learning và vấn đề của Q-learning độc lập

### 7.1. Independent Q-learning

Mỗi agent học như thể các agent khác là một phần của environment. Agent i cập nhật:

\[
Q_i(o_i,a_i)\leftarrow
Q_i(o_i,a_i)+
\alpha\left[
r_i+\gamma\max_{a_i'}Q_i(o_i',a_i')
-Q_i(o_i,a_i)
\right].
\]

Cách này đơn giản, dễ phân tán và không cần centralized critic. Nhưng transition/reward hiệu dụng thay đổi khi các agent khác cập nhật policy.

### 7.2. Moving target

Q-learning giả định dữ liệu đủ đại diện cho một MDP ổn định trong các điều kiện hội tụ cổ điển. Trong MARL, target \(r+\gamma\max Q\) thay đổi theo policy của agent khác, nên các điều kiện đó thường không còn đúng.

### 7.3. Khi nào independent learning vẫn hữu ích?

- Môi trường nhỏ, ít agent;
- Tác tử khác dùng policy cố định hoặc thay đổi chậm;
- Agent cần triển khai hoàn toàn độc lập;
- Là baseline để đo lợi ích của CTDE;
- Hệ thống có cơ chế làm chậm/cố định đối thủ trong từng giai đoạn.

### 7.4. Hạn chế khi đánh giá

Một independent learner có thể đạt reward cao trước đối thủ hiện tại nhưng thất bại trước đối thủ có chiến lược khác. Đánh giá chỉ với một population snapshot dễ tạo kết luận quá lạc quan.

## 8. Centralized Training with Decentralized Execution (CTDE)

CTDE là một nguyên tắc thiết kế phổ biến trong MARL:

- Trong training, critic hoặc learner có thể dùng global state, joint observations và joint actions;
- Khi execution, mỗi actor chỉ nhận thông tin cục bộ được phép và tự chọn hành động.

### 8.1. Centralized critic

Một centralized critic có thể ước lượng:

\[
V_i(s)
\quad\text{hoặc}\quad
Q_i(s,a_1,\ldots,a_N).
\]

Vì critic quan sát hành vi joint, nó có thể mô hình hóa tương tác giữa các agent tốt hơn critic chỉ nhìn observation riêng.

### 8.2. Decentralized actor

Actor của agent i:

\[
a_i\sim\pi_{\theta_i}(a_i\mid o_i).
\]

Actor không cần truy cập global state lúc deployment. Nhờ vậy, policy có thể triển khai trên robot/agent riêng.

### 8.3. Lợi ích

- Critic có thêm thông tin để giảm variance hoặc hiểu tương tác;
- Actor vẫn đáp ứng ràng buộc thông tin cục bộ;
- Có thể dùng shared reward hoặc reward riêng;
- Hỗ trợ nhiều thuật toán actor-critic.

### 8.4. Giới hạn

Centralized critic cần dữ liệu joint và có thể tăng memory/communication trong training. Nếu global state chứa thông tin không thể thu thập hoặc không đồng bộ được trong thực tế, critic có thể học một giá trị khó tổng quát hóa. CTDE cũng không loại bỏ mọi non-stationarity; nó giúp mô hình hóa tương tác rõ hơn.

## 9. Parameter sharing và agent identity

### 9.1. Shared policy

Nếu agents có cùng action/observation structure và vai trò tương tự, có thể dùng chung actor:

\[
\pi_\theta(a_i\mid o_i).
\]

Cách này giảm số tham số, tăng số samples dùng để học chung và có thể khuyến khích symmetry.

### 9.2. Agent identity

Nếu agents có vai trò khác nhau, thêm identity embedding hoặc role encoding:

\[
\pi_\theta(a_i\mid o_i,e_i).
\]

Ví dụ, robot vận chuyển và robot kiểm tra cần hành vi khác nhau dù dùng chung encoder.

### 9.3. Khi không nên share?

- Observation/action spaces khác nhau;
- Vai trò hoặc dynamics khác biệt mạnh;
- Agent cần chiến lược chuyên biệt;
- Sharing làm các agent hội tụ về cùng hành vi trong khi cần specialization.

Có thể share low-level encoder nhưng dùng task/agent-specific heads.

## 10. Credit assignment trong cooperative MARL

### 10.1. Shared reward khó quy trách nhiệm

Nếu cả đội nhận một reward chung, agent khó biết hành động nào đã đóng góp vào kết quả. Một agent có thể nhận reward thấp do hành động sai của đồng đội hoặc ngược lại.

### 10.2. Difference reward

Một ý tưởng là so sánh team reward thực tế với reward counterfactual nếu agent i không đóng góp hành động hiện tại:

\[
D_i=R(\mathbf a)-R(a_i^{\mathrm{baseline}},\mathbf a_{-i}).
\]

Difference reward cố gắng ước lượng đóng góp cục bộ của agent i. Cần định nghĩa baseline hợp lý và có thể tốn compute nếu phải mô phỏng counterfactual.

### 10.3. Counterfactual baseline

COMA dùng centralized critic để ước lượng Q theo joint action và baseline lấy trung bình trên hành động của agent i, giữ hành động các agent khác cố định. Advantage counterfactual giúp đo tác động riêng của agent i.

### 10.4. Reward shaping

Có thể thêm reward phụ để khuyến khích subgoals hoặc tiến trình phối hợp. Shaping cần được thiết kế cẩn thận; reward phụ không phù hợp có thể khiến agent tối ưu proxy thay vì mục tiêu team. Potential-based shaping có điều kiện bảo toàn optimal policy trong một số MDP, nhưng không nên giả định mọi shaping tùy ý đều có tính chất đó trong multi-agent games.

## 11. Value factorization: VDN và QMIX

Các phương pháp value factorization thường dùng trong cooperative MARL với centralized training và decentralized action selection.

### 11.1. Value Decomposition Networks (VDN)

VDN giả định team action-value có thể phân rã thành tổng local utilities:

\[
Q_{\mathrm{tot}}(\boldsymbol\tau,\mathbf a)
=
\sum_{i=1}^{N}Q_i(\tau_i,a_i).
\]

Ở execution, mỗi agent chọn hành động tối đa hóa local Q_i. Do phép tổng phân rã, việc chọn greedy local actions nhất quán với greedy joint action theo giả định mô hình.

### 11.2. Ưu điểm và giới hạn VDN

VDN đơn giản, có tính phân tán và phù hợp khi team value gần additive. Nhưng nó khó biểu diễn tương tác phi tuyến phức tạp giữa các hành động, ví dụ hai agent phải cùng nhấn hai nút đúng thời điểm.

### 11.3. QMIX

QMIX dùng mixing network để tạo \(Q_{\mathrm{tot}}\) từ các local utilities, với ràng buộc monotonic:

\[
\frac{\partial Q_{\mathrm{tot}}}{\partial Q_i}\ge0.
\]

Ràng buộc này bảo đảm argmax decentralized theo từng \(Q_i\) tương thích với argmax joint \(Q_{\mathrm{tot}}\) trong thiết lập tương ứng.

### 11.4. Monotonicity là giả định

QMIX biểu diễn phong phú hơn VDN nhưng không biểu diễn được mọi joint action-value function. Nếu lợi ích của một agent phụ thuộc theo cách phi đơn điệu vào utility của agent khác, monotonic factorization có thể không đủ.

### 11.5. Khi nào dùng?

VDN/QMIX phù hợp với cooperative discrete-action tasks có centralized state/critic trong training và decentralized greedy execution. Với continuous actions hoặc reward riêng general-sum, cần cân nhắc actor-critic hoặc phương pháp khác.

## 12. MADDPG: centralized critic cho continuous/mixed multi-agent control

MADDPG mở rộng actor-critic kiểu DDPG cho nhiều agent.

### 12.1. Actor và critic

Mỗi agent i có actor:

\[
a_i=\mu_{\theta_i}(o_i).
\]

Critic có thể dùng global information và joint action:

\[
Q_i(x,a_1,\ldots,a_N).
\]

### 12.2. Critic update

Một target điển hình:

\[
y_i=r_i+\gamma Q_i'(x',a_1',\ldots,a_N').
\]

Critic tối thiểu hóa:

\[
\mathcal L_i=
\mathbb E[(Q_i(x,\mathbf a)-y_i)^2].
\]

Target actors/critic được cập nhật chậm để giảm dao động.

### 12.3. Actor gradient

Actor i cập nhật theo gradient của critic đối với action của chính agent i:

\[
\nabla_{\theta_i}J_i
\approx
\mathbb E[
\nabla_{\theta_i}\mu_i(o_i)
\nabla_{a_i}Q_i(x,\mathbf a)
].
\]

Các action khác được đưa vào critic như thông tin điều kiện, không nhất thiết cập nhật qua actor i.

### 12.4. Ưu và nhược

MADDPG có thể mô hình hóa joint interaction cho continuous actions và reward riêng. Hạn chế gồm replay non-stationarity, critic input lớn khi N tăng, sensitivity với hyperparameters và khó mở rộng lên nhiều agent.

## 13. MAPPO: multi-agent PPO với centralized value function

MAPPO áp dụng PPO trong MARL, thường dùng centralized critic và decentralized/shared actors.

### 13.1. PPO clipped objective

Với advantage \(A_t\), probability ratio:

\[
\rho_t(\theta)=
\frac{\pi_\theta(a_t\mid o_t)}
{\pi_{\theta_{\mathrm{old}}}(a_t\mid o_t)}.
\]

Objective:

\[
\mathcal L_{\mathrm{clip}}
=
\mathbb E[
\min(
\rho_tA_t,
\operatorname{clip}(\rho_t,1-\epsilon,1+\epsilon)A_t
)
].
\]

### 13.2. Centralized value

Critic có thể nhận global state:

\[
V_\phi(s_t).
\]

Ước lượng advantage bằng GAE hoặc phương pháp tương tự. Với team reward, có thể dùng shared team value/advantage; với reward riêng, dùng value head riêng theo agent.

### 13.3. Lợi ích

- On-policy rollout giảm một phần vấn đề stale replay;
- PPO clipped updates hạn chế policy change quá lớn trong mỗi iteration;
- Centralized critic có thêm thông tin về tương tác;
- Actor vẫn dùng local observation khi execution.

### 13.4. Giới hạn

On-policy training tốn sample hơn off-policy replay methods; policy updates vẫn làm non-stationarity thay đổi theo iteration; PPO clipping không đảm bảo equilibrium hay coordination tối ưu. Phải đánh giá trên nhiều seeds và policy snapshots.

## 14. So sánh một số họ thuật toán

| Phương pháp | Họ phương pháp | Thông tin dùng khi training | Hợp với |
|---|---|---|---|
| Independent Q-learning | Value-based | Local observation/action | Baseline, môi trường nhỏ |
| VDN | Value factorization | Joint team data, local utilities | Cooperative discrete actions |
| QMIX | Monotonic value mixing | Global state + local utilities | Cooperative discrete coordination |
| MADDPG | Off-policy actor-critic | Centralized joint-action critics | Continuous/mixed multi-agent control |
| MAPPO | On-policy actor-critic | Centralized value, decentralized actors | Cooperative/general-sum tasks |
| COMA | Counterfactual actor-critic | Centralized Q critic | Cooperative credit assignment |
| Self-play/PSRO | Population/game-theoretic | Opponent policies and payoff estimates | Competitive or general-sum games |

Không có thuật toán nào thống trị mọi loại game. Chọn dựa trên action space, partial observability, reward structure, số agent, compute budget và yêu cầu execution.

## 15. Replay buffer và dữ liệu từ chính sách cũ

### 15.1. Vì sao replay có thể gây sai lệch?

Trong off-policy learning, replay buffer trộn transitions từ nhiều thời điểm. Nhưng transition của agent i được tạo dưới policy của các agent khác tại thời điểm đó. Khi opponent/team policies drift, cùng một observation-action pair có thể dẫn đến outcome khác.

### 15.2. Giới hạn của importance sampling

Có thể dùng policy ratios để điều chỉnh một số mismatch giữa behavior và target policy. Tuy nhiên, trong MARL cần xét joint action likelihood hoặc policy của các agent liên quan; ratio có thể có variance lớn và khó tính nếu policies/observations không được lưu đầy đủ.

### 15.3. Giảm độ stale

Một số chiến lược:

- Dùng replay window gần đây hoặc giới hạn tuổi dữ liệu;
- Lưu policy version/fingerprint cùng transition;
- Sampling theo policy age;
- Refresh rollout với policy hiện tại;
- Dùng opponent snapshots cố định trong từng episode/phase;
- Giảm tốc độ cập nhật đồng thời hoặc luân phiên cập nhật agent;
- Dùng on-policy methods khi replay mismatch quá lớn.

Mỗi biện pháp có trade-off sample efficiency, diversity và compute. Buffer quá mới có thể làm mất trải nghiệm hiếm; buffer quá cũ làm mismatch tăng.

### 15.4. Policy fingerprint

Lưu metadata như training iteration, policy ID, exploration rate hoặc embedding version giúp learner nhận biết transition đến từ policy regime nào. Fingerprint là tín hiệu phụ, không bảo đảm loại bỏ non-stationarity.

## 16. Self-play trong môi trường cạnh tranh

### 16.1. Ý tưởng

Agent chơi với bản sao của chính nó hoặc các snapshot của policy trước đó. Khi agent cải thiện, đối thủ cũng mạnh lên, tạo curriculum tự nhiên.

### 16.2. Lợi ích

- Không cần thiết kế đối thủ thủ công cho mọi trình độ;
- Tạo đối thủ phù hợp với năng lực hiện tại;
- Có thể phát hiện chiến lược mới;
- Cho phép học phản ứng với counter-strategies.

### 16.3. Self-play quá hẹp

Nếu luôn đấu với chính snapshot gần nhất, agent có thể overfit một phong cách. Nó có thể khai thác một lỗi của đối thủ hiện tại nhưng yếu trước chiến lược khác.

### 16.4. Cycling và non-transitivity

Trong trò chơi non-transitive, A thắng B, B thắng C, nhưng C thắng A. Cải thiện trước đối thủ hiện tại không có nghĩa policy mới tốt hơn mọi policy trước. Self-play có thể dao động giữa các chiến lược thay vì hội tụ tới một policy duy nhất.

### 16.5. Đánh giá cross-play

Đánh giá policy mới với một population snapshot, không chỉ với chính nó hoặc đối thủ cuối cùng. Lập payoff matrix để nhìn thấy chiến lược nào thắng/thua chiến lược nào.

## 17. Population-based training và opponent sampling

### 17.1. Policy population

Duy trì tập policy:

\[
\Pi=\{\pi^{(1)},\pi^{(2)},\ldots,\pi^{(M)}\}.
\]

Khi train, sampling đối thủ từ population giúp tránh học chống một đối thủ duy nhất.

### 17.2. Sampling theo độ khó

Có thể tăng xác suất lấy đối thủ gây khó cho agent, hoặc lấy một mixture gồm yếu, ngang sức và mạnh hơn. Nếu chỉ lấy đối thủ mạnh nhất, agent có thể nhận tín hiệu quá khó; nếu chỉ lấy đối thủ yếu, policy không tiến bộ.

### 17.3. Policy snapshots

Lưu checkpoint định kỳ với seed/config/version. Các snapshot giúp tái lập evaluation và tạo đối thủ lịch sử.

### 17.4. Population-based training

PBT có thể thay đổi hyperparameters và thay thế các thành viên yếu bằng bản sao từ thành viên mạnh kèm perturbation. Cần phân biệt PBT (tối ưu population/hyperparameters) với PSRO (mở rộng tập chiến lược bằng best responses và giải meta-game).

## 18. PSRO và meta-game

Policy-Space Response Oracles (PSRO) là một framework xây dựng population chiến lược theo vòng:

1. Duy trì policy set cho từng player;
2. Đánh giá payoff matrix giữa các policy combinations;
3. Tính meta-strategy trên payoff matrix;
4. Huấn luyện best response hoặc approximate best response trước mixture đối thủ;
5. Thêm policy mới vào population;
6. Lặp lại.

### 18.1. Meta-strategy

Trong hai-player zero-sum game, có thể giải minimax trên payoff matrix:

\[
\max_{\sigma_1}\min_{\sigma_2}
\sigma_1^\top M\sigma_2.
\]

Trong general-sum game, meta-strategy có thể tìm Nash equilibrium hoặc dùng các quy tắc khác như regret minimization.

### 18.2. Lợi ích

PSRO lưu giữ nhiều chiến lược, giảm nguy cơ overfit một đối thủ và giúp phân tích cấu trúc chiến lược của trò chơi.

### 18.3. Chi phí

Payoff matrix cần nhiều trận đấu/evaluation; best-response training có thể tốn kém; số policy tăng khiến meta-game lớn. Có thể cần pruning hoặc approximate response.

## 19. Equilibrium, best response và exploitability

### 19.1. Best response

Best response của agent i trước chính sách các agent còn lại:

\[
BR_i(\boldsymbol\pi_{-i})
\in
\arg\max_{\pi_i'}J_i(\pi_i',\boldsymbol\pi_{-i}).
\]

Một agent có thể cải thiện reward bằng cách đơn phương đổi policy nếu policy hiện tại chưa phải best response.

### 19.2. Nash equilibrium

Một joint policy \(\boldsymbol\pi^*\) là Nash equilibrium nếu không agent nào có thể tăng reward bằng cách đơn phương đổi policy:

\[
J_i(\pi_i^*,\boldsymbol\pi_{-i}^*)
\ge
J_i(\pi_i',\boldsymbol\pi_{-i}^*)
\]

với mọi agent i và policy thay thế \(\pi_i'\).

### 19.3. Zero-sum minimax

Trong two-player zero-sum game, equilibrium có thể diễn giải bằng minimax: mỗi bên chọn chiến lược tối ưu hóa payoff trong trường hợp đối thủ phản ứng tốt nhất. Với game hữu hạn, equilibrium trong mixed strategies tồn tại theo định lý minimax.

### 19.4. NashConv

Một diagnostic cho general-sum games:

\[
\operatorname{NashConv}(\boldsymbol\pi)
=
\sum_i
\left[
\max_{\pi_i'}J_i(\pi_i',\boldsymbol\pi_{-i})
-J_i(\boldsymbol\pi)
\right].
\]

NashConv đo tổng lợi ích best-response còn có thể đạt được bằng unilateral deviation. Giá trị 0 tương ứng Nash equilibrium chính xác nếu best responses được giải chính xác; trong deep RL, thường chỉ có approximate best response nên đây là ước lượng.

### 19.5. Exploitability

Exploitability đo mức độ một policy có thể bị khai thác bởi đối thủ best response. Với two-player zero-sum games, cách định nghĩa/chuẩn hóa có thể khác giữa tài liệu, ví dụ exploitability bằng tổng hoặc trung bình exploitability của hai phía. Khi báo cáo, phải nêu rõ quy ước và cách ước lượng best response.

### 19.6. Giới hạn thực tế

Không thể chứng minh một neural policy là Nash chỉ bằng win rate trước vài đối thủ. Cần đánh giá trên tập đối thủ đa dạng, best-response training có compute đủ lớn và báo rõ sai số ước lượng.

## 20. Coordination conventions và equilibrium selection

Trong cooperative games, nhiều joint policies có thể đạt team reward tương đương nhưng cần conventions khác nhau. Ví dụ, hai robot có thể chọn “robot trái nhường” hoặc “robot phải nhường”; cả hai quy tắc đều hiệu quả nếu nhất quán.

Nếu agents học độc lập, chúng có thể hội tụ vào conventions khác nhau và thất bại khi ghép policy từ các lần huấn luyện khác nhau. Đây là coordination failure dù mỗi policy riêng lẻ có vẻ tốt khi đánh giá trong team đồng huấn luyện.

Có thể giảm vấn đề bằng shared policy/parameter sharing khi vai trò tương đồng, agent IDs hoặc role embeddings, communication hoặc explicit coordination signals, population cross-play giữa policies từ các seeds, training trên teammate snapshots đa dạng và reward/observation design giúp convention được nhận diện.

## 21. Non-stationarity và cách ổn định huấn luyện

| Biện pháp | Cơ chế | Trade-off |
|---|---|---|
| CTDE | Critic thấy joint interaction | Cần global training data |
| Policy snapshots | Giữ đối thủ cố định theo phase | Snapshot có thể lỗi thời |
| Opponent population | Tăng diversity của tương tác | Tốn rollout/evaluation |
| Replay recency | Giảm dữ liệu stale | Mất rare experiences |
| Fingerprints | Cho biết policy regime | Metadata không loại bỏ drift |
| Alternating updates | Giảm cập nhật đồng thời | Có thể chậm và phụ thuộc thứ tự |
| Smaller policy updates | Giảm tốc độ drift | Học chậm hơn |
| On-policy rollout | Dữ liệu gần policy hiện tại | Sample efficiency thấp hơn |
| Recurrent policies | Dùng history để suy luận | Khó train/evaluate hơn |
| Robust objectives | Tối ưu trước nhiều opponents | Có thể bảo thủ, tốn compute |

Không có biện pháp đơn lẻ giải quyết mọi nguồn non-stationarity. Cần đo mức policy drift, replay age, đối thủ được sampling và sự ổn định qua nhiều seed.

## 22. PyTorch — decentralized actor và centralized critic

Ví dụ dưới đây minh họa một actor dùng local observation và centralized critic dùng global state. Actor có thể được share giữa agents có cùng observation/action spaces; nếu task/role khác nhau, thêm agent embedding hoặc tạo actor riêng.

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.distributions import Categorical


class DecentralizedActor(nn.Module):
    def __init__(self, obs_dim, action_dim, hidden_dim=128):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(obs_dim, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, action_dim),
        )

    def forward(self, local_obs, action_mask=None):
        logits = self.net(local_obs)
        if action_mask is not None:
            # At least one action must be valid for each sample.
            logits = logits.masked_fill(~action_mask.bool(), -1e9)
        return Categorical(logits=logits)


class CentralizedCritic(nn.Module):
    def __init__(self, state_dim, hidden_dim=128):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, 1),
        )

    def forward(self, global_state):
        return self.net(global_state).squeeze(-1)
~~~

Actor chỉ cần local observation lúc execution. Centralized critic dùng global state trong training để ước lượng team value. Nếu critic được dùng để ước lượng value riêng, có thể thêm agent ID hoặc một value head cho mỗi agent.

## 23. PyTorch — GAE và PPO loss cho actor nhiều tác tử

Với team reward và shared actor, rollout có thể lưu local observations theo từng agent, global state, actions, old log probabilities, rewards và dones. Advantage team có thể broadcast tới các agent nếu objective là shared return.

### 23.1. Generalized Advantage Estimation

~~~python
def compute_gae(
    rewards,
    terminated,
    episode_ends,
    values,
    next_values,
    gamma=0.99,
    lam=0.95,
):
    """
    All tensors are shaped (T, B).
    next_values[t] must be evaluated on the true next observation,
    including the final observation when an episode is truncated.
    """
    advantages = torch.zeros_like(rewards)
    gae = torch.zeros_like(rewards[0])

    for t in reversed(range(rewards.size(0))):
        bootstrap_mask = 1.0 - terminated[t].float()
        trace_mask = 1.0 - episode_ends[t].float()
        delta = (
            rewards[t]
            + gamma * next_values[t] * bootstrap_mask
            - values[t]
        )
        gae = delta + gamma * lam * trace_mask * gae
        advantages[t] = gae

    returns = advantages + values
    return advantages, returns
~~~

terminated chỉ đánh dấu trạng thái kết thúc thật sự và chặn bootstrap; episode_ends đánh dấu cả termination lẫn time-limit truncation để ngắt GAE trace qua episode mới. next_values tại truncation phải được tính từ final observation, không phải observation đầu episode kế tiếp. Với vectorized environments, mỗi batch index tương ứng một environment/team rollout. Nếu có agent termination riêng, cần mask theo agent thay vì chỉ dùng một mask chung.

### 23.2. PPO clipped actor loss

~~~python
def mappo_actor_loss(
    actor,
    local_obs,
    actions,
    old_log_probs,
    advantages,
    clip_eps=0.2,
    entropy_coef=0.01,
    action_mask=None,
):
    """
    local_obs: flattened observations from all agents and timesteps.
    actions, old_log_probs, advantages: matching flattened tensors.
    """
    distribution = actor(local_obs, action_mask=action_mask)
    new_log_probs = distribution.log_prob(actions)
    entropy = distribution.entropy().mean()

    ratio = torch.exp(new_log_probs - old_log_probs)
    unclipped = ratio * advantages
    clipped = torch.clamp(
        ratio, 1.0 - clip_eps, 1.0 + clip_eps
    ) * advantages

    policy_objective = torch.minimum(unclipped, clipped).mean()
    return -policy_objective - entropy_coef * entropy
~~~

Nếu dùng shared team advantage, cần chuẩn hóa advantage có cân nhắc cấu trúc batch/agent. Nếu agents có reward riêng, tính advantage riêng hoặc dùng critic/value head phù hợp. Không trộn các trajectories khác agent mà bỏ mất agent identity khi observation/action semantics khác nhau.

### 23.3. Centralized value loss

~~~python
def centralized_value_loss(critic, global_states, returns):
    values = critic(global_states)
    return F.mse_loss(values, returns)
~~~

Một training iteration MAPPO thường kết hợp actor loss và value loss, thực hiện nhiều minibatch epochs trên rollout hiện tại, sau đó thu thập rollout mới từ joint policies vừa cập nhật. Cần lưu old log probabilities trước khi update và không dùng dữ liệu rollout quá cũ như thể on-policy.

## 24. Pseudocode: vòng huấn luyện cooperative CTDE

~~~text
Khởi tạo decentralized actors và centralized critic
Lặp theo iteration:
    Thu thập rollout từ joint policy hiện tại
        Mỗi agent nhận local observation
        Mỗi actor chọn action
        Môi trường áp dụng joint action
        Lưu global state, local observations, actions, rewards, dones
    Dùng centralized critic ước lượng values
    Tính returns và advantages (ví dụ GAE)
    Cập nhật actor(s) bằng PPO clipped objective
    Cập nhật centralized critic bằng value loss
    Cập nhật target/EMA components nếu thuật toán yêu cầu
    Đánh giá trên environment seeds và teammate snapshots cố định
    Lưu checkpoint cùng policy ID và cấu hình
Kết thúc khi đạt tiêu chí validation hoặc ngân sách


## 25. Huấn luyện cạnh tranh: self-play và opponent sampling

### 25.1. Đóng băng đối thủ theo episode

Một cách giảm non-stationarity là chọn đối thủ từ policy population ở đầu episode và giữ cố định trong episode đó. Agent vẫn thích nghi giữa các episode, nhưng đối thủ không thay đổi giữa chừng trong cùng một rollout. Điều này giúp episode có semantics nhất quán và dễ tái lập.

### 25.2. Mixture opponents

Thay vì luôn đấu với policy mới nhất, lấy đối thủ theo mixture:

\[
\pi_{\mathrm{opp}}\sim
\sum_{j=1}^{M}q_j\delta_{\pi^{(j)}},
\qquad \sum_jq_j=1.
\]

Phân phối q có thể cân bằng giữa snapshot cũ, policy hiện tại, heuristic và đối thủ ngẫu nhiên. Cần ghi q theo iteration để hiểu training distribution.

### 25.3. Curriculum đối thủ

Có thể bắt đầu với heuristic đơn giản, sau đó tăng tỷ lệ đối thủ mạnh hoặc đa dạng. Curriculum quá dễ khiến agent học thói quen khai thác lỗi cơ bản; curriculum quá khó làm reward quá sparse. Theo dõi win rate theo từng opponent tier để điều chỉnh.

### 25.4. Pseudocode self-play có population

~~~text
Khởi tạo learner policy và opponent population
Mỗi iteration:
    Chọn opponent snapshot theo sampling distribution q
    Đóng băng opponent trong rollout hiện tại
    Thu thập trận đấu và cập nhật learner
    Đánh giá learner với toàn bộ opponent validation pool
    Nếu đạt tiêu chí snapshot:
        Thêm learner checkpoint vào population
        Cập nhật sampling distribution
    Giữ lại một số policy đa dạng, không chỉ policy có win rate cao nhất
Định kỳ:
    Tính payoff matrix giữa các snapshot
    Phân tích cycling, exploitability và cross-play
~~~

### 25.5. Tránh population collapse

Nếu chỉ giữ policy thắng nhiều nhất trước population hiện tại, các chiến lược khác biệt có thể bị loại bỏ dù chúng là counter-strategy quan trọng. Có thể duy trì diversity dựa trên payoff profile, behavior embedding hoặc khoảng cách chiến lược, đồng thời giữ các policy có giá trị đối kháng khác nhau.

## 26. Metrics cho hợp tác, cạnh tranh và general-sum

### 26.1. Cooperative metrics

- **Mean team return:** reward trung bình của toàn đội qua episodes;
- **Task success rate:** tỷ lệ episode hoàn thành mục tiêu;
- **Completion time:** thời gian hoặc số bước để hoàn thành;
- **Collision/failure rate:** tỷ lệ va chạm, deadlock hoặc vi phạm constraint;
- **Per-agent contribution:** mức đóng góp hoặc reward theo từng agent;
- **Fairness/load balance:** mức cân bằng công việc hoặc tài nguyên;
- **Coordination robustness:** hiệu quả khi ghép agent từ checkpoint/seed khác nhau.

Team reward cao có thể che việc một agent gánh gần hết công việc hoặc một agent thường xuyên thất bại. Báo per-agent metrics nếu ứng dụng yêu cầu công bằng hoặc cân bằng tải.

### 26.2. Competitive metrics

- Win rate/draw rate/loss rate;
- Average score difference;
- Elo hoặc rating tương đương;
- Cross-play matrix với opponent snapshots;
- Best-response value và exploitability;
- Robustness trước heuristic, scripted và learned opponents;
- Performance theo side/seat/map/initialization.

Win rate chỉ có ý nghĩa khi xác định opponent pool, side assignment, game seeds và số trận. Nếu game có lợi thế đi trước, phải cân bằng lượt/side.

### 26.3. General-sum metrics

Báo vector reward:

\[
\mathbf J(\boldsymbol\pi)=
(J_1(\boldsymbol\pi),\ldots,J_N(\boldsymbol\pi)).
\]

Có thể bổ sung social welfare \(\sum_iJ_i\), minimum agent utility, fairness hoặc Pareto frontier. Không chỉ báo tổng reward nếu trade-off giữa agent là trọng tâm.

### 26.4. Non-stationarity diagnostics

Theo dõi thêm:

- Policy KL/divergence giữa các snapshot liên tiếp;
- Entropy và action distribution theo agent;
- Replay age và tỷ lệ transition theo policy version;
- Win rate theo từng opponent snapshot;
- Payoff matrix qua các iteration;
- Reward variance và learning curve theo seed;
- Thời điểm coordination convention thay đổi.

Các diagnostic này giúp phát hiện policy drift hoặc cycling trước khi chỉ số cuối cùng suy giảm.

## 27. Protocol đánh giá MARL đáng tin cậy

### 27.1. Tách training và evaluation opponents

Không đánh giá chỉ với cùng population mà agent đã tối ưu trực tiếp. Giữ một opponent validation pool và một test pool độc lập, gồm snapshot, heuristic và policy được huấn luyện bằng seed/config khác nếu có.

### 27.2. Cross-play matrix

Với M policy snapshots, chạy mỗi policy với các policy còn lại và ghi payoff:

\[
M_{ij}=J(\pi^{(i)}\text{ vs }\pi^{(j)}).
\]

Trong cooperative tasks, cross-play giữa teammate snapshots cho biết các policies có cùng convention hay không. Trong competitive tasks, payoff matrix cho thấy non-transitivity và các exploitable matchups.

### 27.3. Seed control

Dùng nhiều environment seeds và training seeds. Với competitive games, đổi side/seat cân bằng; với cooperative games, thay đổi spawn, map, initial states và agent ordering nếu phù hợp.

### 27.4. Confidence intervals

Báo mean và confidence interval/standard error trên episode outcomes. Episodes trong cùng một training run có thể tương quan; khi có thể, phân tích theo independent training seeds để tránh xem hàng nghìn episodes từ một checkpoint như hàng nghìn lần huấn luyện độc lập.

### 27.5. Frozen-policy evaluation

Đóng băng mọi policy trong evaluation. Không cho agents tiếp tục học hoặc cập nhật exploration state giữa các trận nếu protocol yêu cầu so sánh policy tĩnh. Nếu đánh giá adaptation online, mô tả riêng adaptation budget và thông tin được phép sử dụng.

### 27.6. Generalization

Đánh giá trên:

- Maps/initial states chưa thấy;
- Số lượng agent khác nhau nếu mục tiêu cần scale;
- Opponent styles và teammate policies mới;
- Observation noise, latency hoặc missing messages;
- Dynamics/reward perturbations;
- Agent dropout hoặc communication failure.

### 27.7. Báo compute đầy đủ

Ghi environment frames, gradient updates, number of parallel environments, wall-clock time, accelerator-hours, replay capacity, number of opponent policies, evaluation games và policy snapshot storage. Số episodes đơn lẻ không đủ để so sample efficiency.

## 28. Các lỗi thường gặp

1. **Xem các agent khác là environment cố định:** bỏ qua policy drift và moving targets.
2. **Dùng replay buffer quá cũ:** critic học từ joint behavior không còn đại diện.
3. **Chỉ train self-play với snapshot mới nhất:** overfit một phong cách đối thủ.
4. **Đánh giá bằng self-play mirror duy nhất:** không đo khả năng cross-play hoặc exploitability.
5. **Nhầm win rate cao với equilibrium:** policy có thể khai thác một opponent cụ thể.
6. **Dùng shared reward mà không đo contribution:** credit assignment bị che khuất.
7. **Ép parameter sharing cho agents khác vai trò:** mất specialization.
8. **Centralized critic dùng thông tin không có lúc execution:** tạo train-deployment mismatch.
9. **Không lưu policy version trong replay:** khó chẩn đoán dữ liệu stale.
10. **Không cân bằng side/seat:** kết quả bị ảnh hưởng bởi lợi thế khởi đầu.
11. **Chỉ báo team reward:** bỏ qua agent yếu, fairness hoặc tải công việc.
12. **Dùng NashConv nhưng không mô tả best-response budget:** metric không thể diễn giải.
13. **Bỏ qua non-transitivity:** policy tốt trước A có thể yếu trước B.
14. **Tăng opponent difficulty quá nhanh:** learning signal trở nên quá khó.
15. **Giữ duy nhất policy có reward cao nhất:** mất diversity và counter-strategies.
16. **Đánh giá policies vẫn đang cập nhật:** kết quả không tái lập được.
17. **Bỏ qua environment seeds và training seeds:** learning curves có thể do may rủi.
18. **Cho critic thấy global state không đồng bộ hoặc không khả dụng:** critic có thể học tín hiệu không triển khai được.

## 29. Ví dụ thiết kế: hai robot hợp tác và hai người chơi cạnh tranh

### 29.1. Hai robot trong kho

Hai robot cần đưa kiện hàng đến đích qua hành lang chung. Mỗi robot nhận local observation gồm vị trí tương đối, cảm biến vật cản và trạng thái hàng hóa. Global state trong training gồm vị trí hai robot, bản đồ và trạng thái nhiệm vụ. Reward team thưởng khi giao hàng đúng hạn, phạt va chạm và deadlock.

Một baseline là independent PPO cho từng robot. Một phương án CTDE dùng shared actor với robot ID và centralized critic. Có thể so sánh MAPPO với VDN/QMIX nếu action space rời rạc. Đánh giá trên nhiều map, spawn points và cross-play giữa teammate snapshots. Báo success rate, collision rate, completion time, per-agent distance/workload và robustness khi một robot chậm hơn.

### 29.2. Hai agent trong trò chơi đối kháng

Hai agent có reward đối nghịch và quan sát cục bộ. Có thể huấn luyện self-play với population snapshots. Giữ một tập heuristic và policy snapshots làm validation opponents; đánh giá side-balanced cross-play matrix. Báo win/draw/loss, score difference, rating, best-response estimate và performance trên maps chưa thấy.

### 29.3. Hai trường hợp không dùng cùng một tiêu chí

Trong bài toán robot hợp tác, chỉ tối đa hóa reward trung bình có thể tạo policy hy sinh một robot hoặc bỏ qua fairness. Trong game đối kháng, win rate trước một opponent duy nhất có thể phản ánh overfitting. Chỉ số phải phản ánh đúng cấu trúc lợi ích và điều kiện deployment.

## 30. Bài tập thực hành

### Bài 1 — Markov game

Một môi trường có 3 agents, mỗi agent có action space riêng và reward riêng.

1. Viết joint action.
2. Viết thành phần chính của Markov game.
3. Giải thích vì sao transition hiệu dụng của agent 1 phụ thuộc policy của agent 2 và 3.

### Bài 2 — Non-stationarity

Hai robot cùng di chuyển qua cửa hẹp. Ban đầu robot B nhường đường; sau vài nghìn updates, B học cách đi trước.

1. Vì sao action “tiến lên” của A có thể đổi outcome dù dynamics vật lý không đổi?
2. Replay buffer cũ có thể gây vấn đề gì?
3. Đề xuất ba cách giảm tác động của dữ liệu stale.

### Bài 3 — CTDE

1. Actor decentralized nhận input nào lúc execution?
2. Centralized critic có thể nhận thêm thông tin gì lúc training?
3. Vì sao critic không được yêu cầu global state nếu state đó không có trong rollout hoặc không tương thích với execution constraints?

### Bài 4 — Cooperative value factorization

1. Viết công thức VDN.
2. Điều kiện monotonic của QMIX là gì?
3. Nêu một kiểu coordination mà additive value factorization có thể khó biểu diễn.

### Bài 5 — Self-play và non-transitivity

Ba policies A, B, C có quan hệ: A thắng B, B thắng C, C thắng A.

1. Vì sao chỉ tối ưu trước policy hiện tại có thể tạo cycling?
2. Population opponent sampling giúp gì?
3. Vì sao cần payoff matrix cross-play?

### Bài 6 — Equilibrium và exploitability

1. Định nghĩa best response.
2. Viết NashConv cho N agents.
3. Vì sao NashConv ước lượng bằng approximate best response không chứng minh equilibrium chính xác?

### Bài 7 — Chọn thuật toán

Chọn hướng baseline cho các trường hợp:

1. Ba robot hợp tác, action rời rạc, shared reward;
2. Hai agent điều khiển liên tục với reward riêng;
3. Hai player zero-sum có thể lưu snapshot đối thủ;
4. Nhiều agent có observation/action spaces khác nhau.

Giải thích giả định và giới hạn của lựa chọn.

### Bài 8 — Thiết kế evaluation

Thiết kế protocol so sánh independent PPO với MAPPO trong cooperative navigation. Nêu training seeds, environment seeds, opponent/teammate snapshots, cross-play, success/collision metrics, per-agent fairness, compute budget và cách giữ test maps độc lập.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Joint action \(\mathbf a=(a_1,a_2,a_3)\). Markov game gồm agent set, global states, action spaces, transition kernel, reward functions và discount. Transition hiệu dụng của agent 1 là tổng transition gốc theo phân phối joint actions của agents 2/3; đổi policy của họ làm phân phối này thay đổi.

**Bài 2.** Hành động tiến lên trước đây thường gặp B đang nhường, nay gặp B cũng tiến nên có thể va chạm. Replay cũ chứa kết quả theo policy B cũ, làm critic/learner học quan hệ đã lỗi thời. Có thể giới hạn replay age, lưu policy fingerprint, dùng snapshots cố định, thu rollout mới/on-policy hoặc giảm tốc độ update.

**Bài 3.** Actor chỉ nhận local observation và các input hợp lệ lúc deployment. Critic có thể nhận global state, joint observations/actions và agent identity. Nếu critic dùng thông tin không được thu thập/không đồng bộ hoặc không đại diện điều kiện thật, training target bị lệch và policy có thể không tổng quát hóa.

**Bài 4.** VDN: \(Q_{\mathrm{tot}}=\sum_iQ_i(\tau_i,a_i)\). QMIX yêu cầu \(\partial Q_{\mathrm{tot}}/\partial Q_i\ge0\). Coordination cần tương tác phi đơn điệu hoặc phụ thuộc hành động kết hợp có thể khó biểu diễn bằng additive/monotonic factorization.

**Bài 5.** Policy mới có thể thắng snapshot hiện tại nhưng bị policy thứ ba khai thác; phản ứng liên tục tạo chu kỳ. Population sampling buộc learner gặp nhiều chiến lược. Payoff matrix hiển thị quan hệ thắng/thua không bắc cầu và hỗ trợ phân tích meta-strategy.

**Bài 6.** Best response tối đa hóa return của một agent khi policies khác cố định. NashConv là tổng unilateral improvement:
\[
\sum_i[\max_{\pi_i'}J_i(\pi_i',\pi_{-i})-J_i(\pi)].
\]
Nếu best response chỉ là approximate do model/compute hạn chế, NashConv là estimate và có thể thấp hơn exploitability thật.

**Bài 7.** (1) VDN/QMIX hoặc MAPPO-CTDE làm baseline; (2) MADDPG hoặc MAPPO với centralized critics; (3) self-play population/PSRO hoặc minimax-oriented training; (4) actor riêng hoặc shared encoders với task-specific heads, centralized critic nhận joint features phù hợp. Không có lựa chọn nào được bảo đảm tốt nhất; cần benchmark cùng budget.

**Bài 8.** Dùng cùng training/evaluation map distributions nhưng tách test maps; nhiều training seeds và environment seeds; giữ teammate snapshots cố định cho cross-play. Báo team success, collision/deadlock, completion time, per-agent distance/load, return variance và performance theo map. So sánh environment frames, updates, accelerator-hours và inference latency. Frozen evaluation, không update policy trong test; báo mean/CI theo independent seeds.

</details>

## 31. Checklist triển khai MARL

**Mô hình hóa**

- [ ] Định nghĩa agent set, state, local observations, action spaces và reward riêng.
- [ ] Xác định cooperative, zero-sum hay general-sum.
- [ ] Ghi rõ joint policy và communication assumptions.
- [ ] Tách non-stationarity do policy learning khỏi environment drift.

**Huấn luyện**

- [ ] Có independent-learning baseline.
- [ ] Chọn CTDE khi global information chỉ dùng trong training.
- [ ] Kiểm tra parameter sharing và agent identity.
- [ ] Theo dõi credit assignment và per-agent contribution.
- [ ] Lưu policy version/fingerprint trong replay nếu dùng off-policy.
- [ ] Giới hạn replay staleness hoặc đánh giá policy age.
- [ ] Với self-play, duy trì opponent/teammate diversity.
- [ ] Theo dõi policy drift, entropy và action distributions.

**Đánh giá**

- [ ] Đóng băng policies trong evaluation.
- [ ] Dùng nhiều training seeds và environment seeds.
- [ ] Cân bằng side/seat và initial conditions.
- [ ] Đánh giá cross-play với snapshots và policies chưa thấy.
- [ ] Báo team return cùng per-agent outcomes.
- [ ] Với cạnh tranh, báo payoff matrix và exploitability/NashConv nếu có thể.
- [ ] Với general-sum, báo reward vector và trade-offs.
- [ ] Đánh giá robustness với map, opponent, teammate và dynamics mới.

**Tái lập và vận hành**

- [ ] Lưu checkpoint, opponent pool, policy IDs và sampling distribution.
- [ ] Ghi environment frames, updates, wall-clock và accelerator-hours.
- [ ] Giữ test opponents/maps độc lập với tuning.
- [ ] Ghi rõ approximate best-response budget khi báo equilibrium metrics.
- [ ] Kiểm tra inference chỉ dùng observation/communication được phép.
- [ ] Theo dõi latency, communication cost và failure modes khi triển khai.

Huấn luyện nhiều tác tử đòi hỏi nhìn toàn bộ hệ thống tương tác thay vì xem từng agent như một learner độc lập trong môi trường cố định. Trong cooperative MARL, CTDE, value factorization và credit assignment giúp học phối hợp; trong competitive/general-sum MARL, self-play, opponent populations, cross-play và game-theoretic diagnostics giúp tránh overfitting một đối thủ. Non-stationarity xuất hiện vì các joint policies và state distributions cùng thay đổi, khiến dữ liệu cũ có thể trở nên stale. Một kết quả đáng tin cậy cần đánh giá policies đã đóng băng trên nhiều seeds, teammate/opponent styles và điều kiện chưa thấy, đồng thời báo rõ chất lượng từng agent, chi phí tính toán và giới hạn của các ước lượng equilibrium trong **AI_DEEP_LEARNING**.


