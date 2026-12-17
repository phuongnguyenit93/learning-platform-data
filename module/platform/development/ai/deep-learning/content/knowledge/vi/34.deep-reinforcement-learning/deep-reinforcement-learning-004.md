# Experience replay, target network và ổn định huấn luyện

Trong Deep Reinforcement Learning (Deep RL), agent học cách chọn hành động bằng cách tương tác với môi trường. Với value-based methods như Deep Q-Network (DQN), mạng nơ-ron ước lượng giá trị hành động \(Q(s,a)\), rồi dùng ước lượng đó để chọn hành động và cập nhật chính sách.

Huấn luyện DQN có thể dao động hoặc mất ổn định vì dữ liệu được sinh liên tiếp theo quỹ đạo của agent, các mẫu gần nhau thường tương quan mạnh, và mục tiêu Bellman lại phụ thuộc vào chính dự đoán của mạng. Khi tham số thay đổi, target cũng thay đổi, khiến mô hình phải đuổi theo một mục tiêu đang dịch chuyển.

Hai thành phần kinh điển giúp giảm các vấn đề này là **experience replay** và **target network**:

- Experience replay lưu các transition đã quan sát vào replay buffer, sau đó lấy minibatch ngẫu nhiên để huấn luyện. Cách này giảm tương quan thời gian giữa các mẫu và cho phép tái sử dụng dữ liệu.
- Target network là một bản sao chậm cập nhật của Q-network online. Mạng này tạo Bellman target ổn định hơn trong một khoảng thời gian, thay vì để target thay đổi theo từng cập nhật của mạng online.

Hai kỹ thuật hỗ trợ nhau nhưng không loại bỏ mọi nguyên nhân gây bất ổn. Kích thước buffer, phân phối sampling, độ trễ target, tỷ lệ cập nhật, reward scale, exploration và cách xử lý episode boundaries đều ảnh hưởng đến kết quả. Bài học dùng DQN để trình bày cơ chế, cách cài đặt và cách chẩn đoán các yếu tố này.

Bài học thuộc chương **Học tăng cường sâu** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả transition và replay buffer trong DQN.
2. Giải thích vì sao sampling ngẫu nhiên giúp giảm tương quan giữa các mẫu liên tiếp.
3. Phân biệt uniform replay và prioritized experience replay.
4. Giải thích importance-sampling weights trong prioritized replay.
5. Viết Bellman target với target network.
6. Phân biệt hard update và soft update của target network.
7. Giải thích Double DQN và cách giảm overestimation.
8. Kết hợp replay, target network, Huber loss và gradient clipping trong một training step.
9. Phân biệt terminated với truncated khi tính bootstrap target.
10. Theo dõi replay ratio, TD error, Q-value, target lag và các chỉ số ổn định.

## 1. Vì sao huấn luyện DQN dễ mất ổn định?

### 1.1. Q-learning và Bellman equation

Trong Markov Decision Process (MDP), agent quan sát state \(s_t\), chọn action \(a_t\), nhận reward \(r_t\) và chuyển sang state tiếp theo \(s_{t+1}\).

Q-learning học action-value function:

\[
Q(s,a)=
\mathbb E\left[
\sum_{k=0}^{\infty}\gamma^k r_{t+k}
\mid s_t=s,a_t=a
\right],
\]

trong đó \(\gamma\in[0,1)\) là discount factor.

Optimal action-value function thỏa mãn Bellman optimality equation:

\[
Q^*(s,a)=
\mathbb E\left[
r+\gamma\max_{a'}Q^*(s',a')
\mid s,a
\right].
\]

DQN thay bảng Q bằng neural network \(Q(s,a;\theta)\), với tham số \(\theta\). Với một transition, target một bước thường được viết:

\[
y=r+\gamma(1-d)\max_{a'}Q(s',a';\theta),
\]

trong đó \(d=1\) nếu transition kết thúc trạng thái terminal thực sự.

Loss TD có dạng:

\[
L(\theta)=
\mathbb E\left[
\left(
y-Q(s,a;\theta)
\right)^2
\right].
\]

Vấn đề là cùng một mạng vừa dự đoán \(Q(s,a;\theta)\), vừa tạo target \(y\). Khi \(\theta\) thay đổi, cả prediction lẫn target cùng thay đổi.

### 1.2. Deadly triad

Một tổ hợp thường liên quan đến bất ổn trong off-policy value learning là:

1. **Function approximation:** dùng mô hình xấp xỉ như neural network.
2. **Bootstrapping:** target phụ thuộc vào ước lượng value hiện tại hoặc ước lượng value ở state kế tiếp.
3. **Off-policy learning:** dữ liệu được thu thập từ behavior policy khác với policy đang được đánh giá hoặc tối ưu.

Tổ hợp này thường được gọi là deadly triad. Nó không có nghĩa mọi thuật toán có đủ ba yếu tố đều chắc chắn phân kỳ, nhưng cảnh báo rằng cập nhật có thể không ổn định nếu thiếu thiết kế phù hợp.

Experience replay và target network là hai biện pháp kinh điển giúp kiểm soát một phần vấn đề.

### 1.3. Tương quan giữa các transition liên tiếp

Agent thường tạo chuỗi:

\[
s_0,a_0,r_0,s_1,\;
s_1,a_1,r_1,s_2,\ldots
\]

Hai transition liên tiếp chia sẻ state và thường có nội dung gần nhau. Nếu lấy các mẫu liên tiếp để tạo minibatch:
- Gradient bị chi phối bởi một đoạn trajectory.
- Các mẫu không đại diện tốt cho kinh nghiệm đã thu thập.
- Cập nhật có thể dao động theo thứ tự episode.
- Một sự kiện hiếm có thể bị học lặp lại quá nhiều trong một khoảng ngắn.

Replay buffer cho phép trộn các transition từ nhiều thời điểm và episode.

## 2. Experience replay là gì?

Experience replay lưu lại kinh nghiệm tương tác của agent. Một transition cơ bản:

\[
e_t=(s_t,a_t,r_t,s_{t+1},d_t).
\]

Trong thực tế, có thể lưu thêm:
- terminated và truncated riêng biệt.
- Action mask nếu môi trường có hành động không hợp lệ.
- Episode ID và timestep.
- Discount hoặc n-step return.
- Log probability/behavior metadata khi thuật toán cần.
- Hidden-state hoặc sequence boundary cho recurrent agents.

Replay buffer có dung lượng giới hạn \(N\). Khi đầy, transition mới ghi đè transition cũ theo cơ chế vòng (circular buffer) hoặc chính sách thay thế khác.

### 2.1. Quy trình hoạt động

~~~mermaid
flowchart TD
    A[Agent quan sát state] --> B[Chọn action]
    B --> C[Environment trả reward và next state]
    C --> D[Lưu transition vào replay buffer]
    D --> E{Đủ warm-up?}
    E -- Chưa --> A
    E -- Rồi --> F[Sample minibatch]
    F --> G[Online Q-network dự đoán Q]
    F --> H[Target network tạo Bellman target]
    G --> I[TD loss và optimizer step]
    H --> I
    I --> J[Cập nhật target theo lịch]
    J --> A
~~~

Quy trình thường gồm:
1. Agent tương tác với môi trường.
2. Lưu transition vào buffer.
3. Chờ buffer có đủ dữ liệu ban đầu (warm-up).
4. Lấy minibatch từ buffer.
5. Tính Q prediction và Bellman target.
6. Cập nhật online network.
7. Cập nhật target network theo lịch.
8. Tiếp tục thu thập và huấn luyện.

### 2.2. Vì sao replay giúp ổn định?

Replay có ba tác dụng chính:

- **Giảm temporal correlation:** minibatch gồm mẫu từ nhiều thời điểm thay vì chỉ lấy một đoạn liên tiếp.
- **Tái sử dụng dữ liệu:** một transition có thể được dùng trong nhiều gradient updates, cải thiện sample efficiency.
- **Làm mượt phân phối huấn luyện:** minibatch phản ánh nhiều trạng thái/hành động hơn trong buffer hiện tại.

Replay không tạo ra dữ liệu độc lập hoàn toàn. Các transition vẫn có thể tương quan theo episode, source hoặc policy; random sampling chỉ giảm một phần tương quan cục bộ.

### 2.3. Replay không phải offline RL

Trong online DQN, agent tiếp tục thu thập dữ liệu mới trong khi lấy mẫu từ buffer. Buffer vì vậy chứa kinh nghiệm của nhiều phiên bản behavior policy.

Offline RL dùng một dataset cố định và không tiếp tục tương tác để thu thập dữ liệu. Các vấn đề distribution shift và extrapolation error trong offline RL cần các biện pháp riêng; không thể xem replay buffer online thông thường là lời giải đầy đủ cho offline RL.

## 3. Uniform experience replay

Uniform replay chọn transition ngẫu nhiên với xác suất bằng nhau:

\[
P(i)=\frac{1}{N},
\]

với \(N\) là số transition hiện có trong buffer.

Nếu batch size là \(B\), ta lấy \(B\) chỉ số ngẫu nhiên rồi tính loss trên các transition tương ứng.

### 3.1. Ưu điểm

- Đơn giản, dễ cài đặt.
- Không cần lưu priority.
- Không thiên lệch trực tiếp về TD error lớn.
- Dễ tái lập và làm baseline cho các phương pháp sampling khác.

### 3.2. Hạn chế

- Transition quan trọng hoặc hiếm có thể ít được lấy.
- Mẫu dễ và mẫu khó có cùng xác suất.
- Một số dữ liệu cũ có thể tiếp tục được lấy dù policy hoặc môi trường đã thay đổi.
- Buffer có thể bị chi phối bởi vùng state phổ biến, khiến các trạng thái hiếm thiếu đại diện.

Uniform replay là baseline tốt, nhưng cần kiểm tra buffer có bao phủ những tình huống quan trọng hay không.

## 4. Kích thước replay buffer và dữ liệu cũ

Kích thước buffer \(N\) quyết định khoảng kinh nghiệm có thể được lấy lại.

### 4.1. Buffer nhỏ

Ưu điểm:
- Dữ liệu gần với policy hiện tại hơn.
- Ít lưu các transition quá cũ.
- Tốn ít memory hơn.
- Có thể thích ứng nhanh hơn khi môi trường thay đổi.

Rủi ro:
- Dữ liệu đa dạng ít hơn.
- Các episode gần đây có thể chi phối sampling.
- Dễ quên những tình huống hiếm.
- Temporal correlation hoặc policy correlation có thể còn đáng kể.

### 4.2. Buffer lớn

Ưu điểm:
- Lưu nhiều trạng thái và hành vi hơn.
- Tăng cơ hội lấy lại tình huống hiếm.
- Giảm việc lặp lại quá nhiều transition gần đây.

Rủi ro:
- Chứa dữ liệu từ behavior policy cũ.
- Dữ liệu có thể không còn đại diện cho môi trường hiện tại nếu dynamics drift.
- Memory và chi phí sampling tăng.
- Các transition cũ có thể ít liên quan đến vùng state mà policy hiện tại truy cập.

Không có kích thước tối ưu chung. Cần chọn theo tốc độ thay đổi môi trường, số state/action, dung lượng lưu trữ và sample efficiency.

### 4.3. FIFO và tuổi dữ liệu

Circular buffer thường dùng FIFO: khi đầy, transition cũ nhất bị ghi đè trước. Nên theo dõi:
- Tuổi trung bình và phân phối tuổi transition được sample.
- Tỷ lệ transition từ policy cũ.
- Tỷ lệ episode/condition trong buffer.
- Tỷ lệ state hiếm.
- Sự thay đổi reward và TD error theo tuổi dữ liệu.

Nếu môi trường không dừng (non-stationary), có thể cân nhắc buffer ngắn hơn, recency weighting hoặc buffer phân tầng theo regime. Nhưng loại bỏ dữ liệu cũ quá nhanh có thể làm mất kinh nghiệm hữu ích.

## 5. Replay warm-up, batch size và replay ratio

### 5.1. Warm-up

Warm-up là giai đoạn thu thập một lượng transition ban đầu trước khi bắt đầu gradient updates. Nếu update ngay từ một vài transition:
- Batch có rất ít đa dạng.
- Mạng dễ overfit vào những mẫu đầu.
- Target có thể bị chi phối bởi một đoạn trajectory ngắn.

Warm-up thường được đặt theo số transition hoặc số environment steps. Giá trị cụ thể phụ thuộc task và capacity buffer.

### 5.2. Batch size

Batch size \(B\) lớn hơn thường làm gradient estimate ít nhiễu hơn, nhưng:
- Tăng memory.
- Có thể giảm số updates trong một compute budget.
- Không bảo đảm minibatch đa dạng nếu buffer có phân phối lệch.
- Tác động đến learning rate và optimizer dynamics.

Cần đánh giá batch size cùng learning rate và update frequency.

### 5.3. Replay ratio / update-to-data ratio

Một cách định nghĩa rõ ràng là:

\[
\rho=
\frac{\text{số gradient updates}}
{\text{số environment transitions mới}}.
\]

Ví dụ \(\rho=1\) nghĩa là trung bình có một optimizer update cho mỗi transition mới thu thập. Một số tài liệu dùng định nghĩa khác, chẳng hạn số sample draws trên mỗi transition; khi báo cáo phải nêu convention.

Replay ratio cao:
- Tái sử dụng dữ liệu nhiều hơn.
- Có thể cải thiện sample efficiency.
- Có thể overfit vào buffer hiện tại.
- Làm dữ liệu cũ ảnh hưởng lâu hơn.
- Tăng compute và có thể làm policy thay đổi nhanh hơn so với tốc độ thu thập dữ liệu.

Replay ratio thấp:
- Dữ liệu mới đi vào nhanh hơn.
- Giảm compute mỗi environment step.
- Có thể chưa khai thác đủ kinh nghiệm đã lưu.

## 6. Prioritized Experience Replay (PER)

Uniform replay lấy mọi transition như nhau. Prioritized Experience Replay tăng xác suất lấy những transition có TD error lớn, với trực giác rằng chúng có thể mang nhiều thông tin học hơn.

### 6.1. Priority từ TD error

TD error:

\[
\delta_i=y_i-Q(s_i,a_i;\theta).
\]

Một priority thường dùng:

\[
p_i=(|\delta_i|+\varepsilon)^\alpha,
\]

trong đó:
- \(\varepsilon>0\) bảo đảm transition có xác suất khác 0.
- \(\alpha\in[0,1]\) điều khiển mức ưu tiên.
- \(\alpha=0\) tương đương uniform sampling.

Xác suất lấy transition:

\[
P(i)=\frac{p_i}{\sum_j p_j}.
\]

### 6.2. Importance-sampling weights

Sampling theo priority làm thay đổi phân phối minibatch so với uniform replay. Để giảm bias, dùng importance-sampling weight:

\[
w_i=
\left(
\frac{1}{N P(i)}
\right)^\beta,
\]

thường được chuẩn hóa bằng cách chia cho weight lớn nhất trong batch hoặc toàn buffer.

\(\beta\) điều khiển mức hiệu chỉnh:
- \(\beta=0\): không hiệu chỉnh.
- \(\beta\) gần 1: hiệu chỉnh mạnh hơn.
- Một lịch thường dùng là tăng \(\beta\) dần trong quá trình training.

Loss có trọng số:

\[
L=
\frac{1}{B}\sum_{i=1}^{B}
w_i\,\ell(\delta_i).
\]

Sau khi cập nhật, priority của transition được lấy lại từ TD error mới.

### 6.3. Ưu điểm và rủi ro của PER

Ưu điểm:
- Lấy lại thường xuyên các transition có TD error lớn.
- Có thể học nhanh hơn từ sự kiện hiếm hoặc bất ngờ.
- Có thể cải thiện sample efficiency trong một số task.

Rủi ro:
- TD error lớn không nhất thiết có nghĩa mẫu hữu ích; có thể là reward noise hoặc outlier.
- Một số transition bị sample lặp quá nhiều.
- Priority cũ trở nên lỗi thời sau khi network thay đổi.
- Cần thêm memory và cấu trúc dữ liệu như sum tree.
- Importance weights không luôn loại bỏ mọi bias trong implementation thực tế.

PER nên được so với uniform replay trên cùng environment steps, compute budget và nhiều seeds.

### 6.4. Priority mới cho transition vừa thêm

Transition mới chưa có TD error đáng tin vì chưa được network đánh giá. Một cách phổ biến là gán priority ban đầu bằng priority lớn nhất hiện tại để transition mới có cơ hội được sample sớm.

Nếu gán priority quá nhỏ, dữ liệu mới có thể bị bỏ qua lâu; nếu quá lớn, batch có thể bị chi phối bởi các transition mới liên tục.

## 7. Target network trong DQN

Target network là bản sao của Q-network online, ký hiệu tham số \(\theta^-\). Online network có tham số \(\theta\) và được cập nhật bởi optimizer.

Bellman target:

\[
\boxed{
y_t=
r_t+
\gamma(1-d_t)
\max_{a'}Q(s_{t+1},a';\theta^-).
}
\]

Loss:

\[
L(\theta)=
\mathbb E_{(s,a,r,s',d)\sim D}
\left[
\ell\left(
y_t-Q(s,a;\theta)
\right)
\right].
\]

Điểm quan trọng:
- Online network tạo prediction \(Q(s,a;\theta)\).
- Target network tạo phần bootstrap của target.
- Target network không được cập nhật bằng optimizer của online network.
- Target thường được tính dưới no-gradient context.

### 7.1. Vì sao target network giúp ổn định?

Nếu dùng online network ở cả hai vế:
- Optimizer cập nhật \(\theta\).
- Prediction thay đổi.
- Target cũng thay đổi ngay vì phụ thuộc cùng \(\theta\).
- Mô hình liên tục đuổi theo một target dịch chuyển nhanh.

Target network tạo một bản tham chiếu chậm hơn. Trong khoảng giữa hai lần cập nhật target, target tương đối cố định; online network có thể học để tiến gần nó.

Target network không làm target đúng tuyệt đối. Nó chỉ giảm tốc độ dịch chuyển của target và giúp quá trình bootstrap dễ kiểm soát hơn.

### 7.2. Khởi tạo target network

Ban đầu cần sao chép weights của online network:

\[
\theta^-_0=\theta_0.
\]

Nếu hai mạng khởi tạo khác nhau, target ban đầu có thể không nhất quán với online prediction, làm TD error lớn không cần thiết.

Target network thường đặt ở eval mode và tắt gradient:
- Không đưa target parameters vào optimizer.
- Không gọi backward qua target calculation.
- Không cập nhật BatchNorm/dropout behavior ngoài quy ước đã chọn.

## 8. Hard update và soft update

Có hai cách cập nhật target network phổ biến.

### 8.1. Hard update

Sau mỗi \(C\) optimizer steps hoặc environment steps:

\[
\theta^-\leftarrow\theta.
\]

Trong khoảng giữa các lần copy, target network giữ nguyên weights.

Ưu điểm:
- Dễ triển khai.
- Có hành vi rõ ràng.
- Phổ biến trong DQN kinh điển.

Nhược điểm:
- Target thay đổi đột ngột tại thời điểm copy.
- Chọn \(C\) quá nhỏ làm target bám sát online.
- Chọn \(C\) quá lớn làm target quá cũ.

Cần ghi rõ \(C\) tính theo environment steps hay gradient updates; hai quy ước có thể tạo lịch đồng bộ rất khác nhau.

### 8.2. Soft update / Polyak averaging

Mỗi lần cập nhật, target được kéo một phần về online weights:

\[
\boxed{
\theta^-
\leftarrow
(1-\tau)\theta^-+\tau\theta,
}
\]

với \(\tau\in(0,1]\).

- \(\tau\) nhỏ: target thay đổi chậm.
- \(\tau\) lớn: target bám online nhanh hơn.
- \(\tau=1\): tương đương copy trực tiếp ở lần cập nhật đó.

Soft update tạo chuyển động mượt hơn, thường gặp trong một số actor-critic algorithms như DDPG/TD3. DQN kinh điển thường dùng hard update; lựa chọn phụ thuộc thuật toán và protocol.

### 8.3. So sánh

| Thuộc tính | Hard update | Soft update |
|---|---|---|
| Công thức | Copy toàn bộ weights | Trung bình lũy tiến |
| Thời điểm | Mỗi C bước | Mỗi update hoặc theo lịch |
| Target thay đổi | Đột ngột theo chu kỳ | Mượt hơn |
| Hyperparameter | Chu kỳ C | Hệ số tau |
| Cần ghi rõ | C tính theo step nào | Tau và tần suất áp dụng |

Không thể so sánh C và tau bằng cách đổi trực tiếp một giá trị sang giá trị kia; hiệu ứng phụ thuộc tần suất update và số gradient steps.

## 9. Double DQN và overestimation bias

DQN dùng:

\[
\max_{a'}Q(s',a';\theta^-)
\]

để chọn và đánh giá action kế tiếp bằng cùng target network. Phép max trên các ước lượng nhiễu có thể tạo overestimation bias.

Double DQN tách hai việc:
1. Online network chọn action có Q-value lớn nhất.
2. Target network đánh giá action đã chọn.

\[
a^*=
\arg\max_{a'}Q(s',a';\theta),
\]

\[
\boxed{
y_t^{\mathrm{Double}}
=
r_t+\gamma(1-d_t)
Q(s_{t+1},a^*;\theta^-).
}
\]

Double DQN không thay thế replay buffer hoặc target network; nó thay cách tạo bootstrap target để giảm một nguồn overestimation.

## 10. TD loss, Huber loss và gradient clipping

### 10.1. TD error

\[
\delta_i=y_i-Q(s_i,a_i;\theta).
\]

TD error đo chênh lệch giữa target và prediction. Dấu và độ lớn của nó hữu ích cho debugging và PER.

TD error lớn có thể xuất hiện do:
- Prediction sai.
- Reward lớn hoặc scale bất thường.
- Transition hiếm.
- Target network thay đổi.
- Dữ liệu nhiễu hoặc transition lỗi.

Không nên xem TD error lớn luôn là mẫu tốt.

### 10.2. Mean squared error

MSE loss:

\[
\ell_{\mathrm{MSE}}(\delta)=\delta^2.
\]

MSE phạt mạnh các residual lớn, nên outlier hoặc reward spike có thể tạo gradient lớn.

### 10.3. Huber / Smooth L1 loss

Huber loss với ngưỡng \(\kappa>0\):

\[
\ell_\kappa(\delta)=
\begin{cases}
\frac{1}{2}\delta^2,
& |\delta|\le\kappa,\\
\kappa(|\delta|-\frac{1}{2}\kappa),
& |\delta|>\kappa.
\end{cases}
\]

Vùng residual nhỏ có dạng quadratic; vùng lớn có dạng linear, giảm ảnh hưởng của outlier. Trong PyTorch, smooth L1 loss là lựa chọn phổ biến cho DQN.

### 10.4. Gradient clipping

Gradient clipping giới hạn norm gradient:

\[
g\leftarrow
g\cdot
\min\left(1,\frac{c}{\|g\|_2+\epsilon}\right),
\]

trong đó \(c\) là max norm.

Clipping giúp tránh update quá lớn trong một số tình huống, nhưng không sửa được target sai, reward scale bất hợp lý hoặc replay distribution kém. Cần log gradient norm trước/sau clipping để biết clipping có xảy ra thường xuyên không.

## 11. Replay và target network phối hợp ra sao?

Replay và target network giải quyết hai khía cạnh khác nhau:

- Replay kiểm soát **phân phối dữ liệu huấn luyện** và mức tương quan giữa các transition.
- Target network kiểm soát **độ biến động của bootstrap target**.

Khi kết hợp:
1. Buffer giữ các transition từ nhiều thời điểm.
2. Minibatch được sample từ buffer.
3. Online network dự đoán Q cho state-action hiện tại.
4. Target network tạo target cho next state.
5. Optimizer cập nhật online network.
6. Target được cập nhật theo hard hoặc soft schedule.

Nếu buffer quá nhỏ, dữ liệu ít đa dạng dù target network chậm. Nếu target update quá nhanh, target vẫn biến động mạnh dù replay tốt. Cần tuning cả hai theo cùng protocol.

### 11.1. Tương tác giữa buffer size và target lag

- Buffer lớn + target lag lớn: dữ liệu đa dạng nhưng có thể cũ, target cũng chậm thích nghi.
- Buffer nhỏ + target lag nhỏ: model thích nghi nhanh nhưng dễ dao động và overfit vào dữ liệu gần đây.
- Buffer lớn + target lag nhỏ: replay đa dạng, nhưng bootstrap target có thể đổi nhanh.
- Buffer nhỏ + target lag lớn: target ổn định hơn nhưng dữ liệu huấn luyện có coverage hẹp.

Đây là trực giác để thiết kế ablation, không phải quy luật hiệu năng tuyệt đối.

## 12. N-step returns và sequence replay

### 12.1. N-step return

Thay vì bootstrap sau một bước, có thể dùng \(n\)-step return:

\[
G_t^{(n)}
=
\sum_{k=0}^{n-1}\gamma^k r_{t+k}
+
\gamma^n(1-d_{t:t+n})
\max_a Q(s_{t+n},a;\theta^-).
\]

N-step return đưa thêm reward quan sát được vào target, có thể truyền tín hiệu nhanh hơn về các state trước đó. Nhưng nó cũng có thể tăng variance và cần xử lý đúng episode boundary. Trong off-policy learning, n-step return còn có thể chịu ảnh hưởng của behavior policy khác target policy; các thuật toán cụ thể có thể cần correction.

### 12.2. Replay cho recurrent agents

Nếu policy hoặc value network dùng RNN để xử lý partial observability, sample từng transition độc lập có thể làm mất ngữ cảnh chuỗi.

Sequence replay thường lưu và sample đoạn liên tiếp:
- Một đoạn burn-in để tái tạo hidden state.
- Một đoạn learning để tính loss.
- Mask cho padding và episode boundaries.
- Không nối sequence qua terminal state như thể episode chưa kết thúc.

Khi dùng recurrent replay, cần xác định hidden state được lưu hay tái tạo; stale hidden states có thể không còn phù hợp sau khi network thay đổi.

## 13. Terminated và truncated trong Gymnasium

Đây là chi tiết quan trọng khi tính bootstrap target.

Gymnasium tách hai cờ:
- terminated: môi trường kết thúc vì trạng thái terminal theo định nghĩa task.
- truncated: episode bị dừng do giới hạn ngoài task, thường là time limit hoặc giới hạn thu thập.

Với terminal thật, không bootstrap từ next state:

\[
y=r.
\]

Với time-limit truncation mà state cuối vẫn có ý nghĩa tiếp tục trong MDP, thường vẫn bootstrap từ final observation:

\[
y=r+\gamma\max_{a'}Q(s_{\mathrm{final}},a';\theta^-).
\]

Vì vậy, mask bootstrap thường dựa trên terminated, không gộp terminated hoặc truncated thành một cờ duy nhất. Tuy nhiên, nếu truncation đại diện cho terminal theo định nghĩa bài toán, semantics cụ thể có thể khác; phải theo task definition.

Một số vectorized environments tự reset và trả observation của episode mới. Khi đó cần lấy final observation của episode vừa kết thúc để bootstrap, không dùng nhầm observation sau reset.

## 14. PyTorch: replay buffer tối giản

Ví dụ dưới đây minh họa uniform replay cho observation dạng vector hoặc tensor có shape cố định. Với ảnh lớn, nên cân nhắc lưu uint8 và chuyển/normalize khi sample để tiết kiệm memory.

~~~python
import numpy as np

class ReplayBuffer:
    def __init__(self, capacity):
        self.capacity = capacity
        self.storage = [None] * capacity
        self.position = 0
        self.size = 0

    def add(self, obs, action, reward, next_obs, terminated, truncated=False):
        self.storage[self.position] = (
            np.asarray(obs, dtype=np.float32),
            int(action),
            float(reward),
            np.asarray(next_obs, dtype=np.float32),
            bool(terminated),
            bool(truncated),
        )
        self.position = (self.position + 1) % self.capacity
        self.size = min(self.size + 1, self.capacity)

    def sample(self, batch_size):
        if self.size < batch_size:
            raise ValueError("not enough transitions in replay buffer")

        indices = np.random.randint(0, self.size, size=batch_size)
        batch = [self.storage[i] for i in indices]

        obs, actions, rewards, next_obs, terminated, truncated = zip(*batch)

        return {
            "obs": np.stack(obs),
            "actions": np.asarray(actions, dtype=np.int64),
            "rewards": np.asarray(rewards, dtype=np.float32),
            "next_obs": np.stack(next_obs),
            "terminated": np.asarray(terminated, dtype=np.float32),
            "truncated": np.asarray(truncated, dtype=np.float32),
        }
~~~

np.random.randint lấy mẫu có hoàn lại. Đây là một lựa chọn đơn giản cho uniform replay. Với observation có shape khác nhau, cần padding hoặc cấu trúc lưu trữ phù hợp; không thể stack trực tiếp các shape không đồng nhất.

## 15. PyTorch: một DQN update với target network

Giả định:
- Online network trả tensor Q-values shape [B, num_actions].
- Target network có cùng kiến trúc.
- Batch chứa terminated riêng, không gộp truncated.
- Optimizer chỉ quản lý tham số online network.

~~~python
import torch
import torch.nn.functional as F

def dqn_update(online_net, target_net, optimizer, batch,
               gamma=0.99, max_grad_norm=10.0, device="cuda"):
    obs = torch.as_tensor(batch["obs"], device=device, dtype=torch.float32)
    actions = torch.as_tensor(batch["actions"], device=device, dtype=torch.long)
    rewards = torch.as_tensor(batch["rewards"], device=device, dtype=torch.float32)
    next_obs = torch.as_tensor(batch["next_obs"], device=device, dtype=torch.float32)
    terminated = torch.as_tensor(
        batch["terminated"], device=device, dtype=torch.float32
    )

    q_all = online_net(obs)
    q_selected = q_all.gather(1, actions.unsqueeze(1)).squeeze(1)

    with torch.no_grad():
        next_q = target_net(next_obs).max(dim=1).values
        targets = rewards + gamma * (1.0 - terminated) * next_q

    td_error = targets - q_selected
    loss = F.smooth_l1_loss(q_selected, targets)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    grad_norm = torch.nn.utils.clip_grad_norm_(
        online_net.parameters(), max_grad_norm
    )
    optimizer.step()

    return {
        "loss": float(loss.detach().cpu()),
        "mean_abs_td": float(td_error.detach().abs().mean().cpu()),
        "grad_norm": float(grad_norm.detach().cpu()),
        "td_error": td_error.detach(),
    }
~~~

Target calculation nằm trong torch.no_grad(), nên gradient không đi qua target network. TD error được trả về để logging hoặc cập nhật priorities nếu dùng PER.

### 15.1. Khởi tạo target network và hard update

~~~python
import copy

target_net = copy.deepcopy(online_net)
target_net.eval()

for parameter in target_net.parameters():
    parameter.requires_grad_(False)

def hard_update_target(online_net, target_net):
    target_net.load_state_dict(online_net.state_dict())
~~~

Gọi hard_update_target sau mỗi chu kỳ \(C\) đã định nghĩa. Cần ghi rõ chu kỳ được tính theo environment steps hay gradient updates.

### 15.2. Soft update

~~~python
@torch.no_grad()
def soft_update_target(online_net, target_net, tau=0.005):
    for target_param, online_param in zip(
        target_net.parameters(), online_net.parameters()
    ):
        target_param.mul_(1.0 - tau)
        target_param.add_(tau * online_param)
~~~

Đoạn code cập nhật parameters. Nếu model có buffers như BatchNorm running statistics, cần quyết định riêng cách đồng bộ buffers; không nên giả định zip(parameters) bao gồm toàn bộ state dict.

## 16. PyTorch: Double DQN target

Trong Double DQN, online network chọn action kế tiếp, còn target network đánh giá Q-value của action đó.

~~~python
with torch.no_grad():
    next_actions = online_net(next_obs).argmax(dim=1, keepdim=True)
    next_q = target_net(next_obs).gather(
        1, next_actions
    ).squeeze(1)

    targets = rewards + gamma * (1.0 - terminated) * next_q
~~~

Chỉ thay cách tạo next-state value; replay buffer và target update schedule vẫn có thể dùng như DQN. Khi benchmark DQN với Double DQN, giữ các yếu tố khác cố định để tách ảnh hưởng của target formulation.

## 17. PER: tính xác suất và importance weights

Một implementation production thường dùng sum tree hoặc segment tree để sample hiệu quả. Công thức tối thiểu:

~~~python
import numpy as np

def priorities_to_probabilities(td_errors, alpha=0.6, eps=1e-6):
    priorities = (np.abs(td_errors) + eps) ** alpha
    probabilities = priorities / priorities.sum()
    return priorities, probabilities

def importance_weights(probabilities, beta=0.4):
    n = len(probabilities)
    weights = (n * probabilities) ** (-beta)
    weights = weights / weights.max()
    return weights.astype(np.float32)
~~~

Trong thực tế, không cần tính lại mọi priority mỗi lần sample. Sum tree hỗ trợ cập nhật một priority và lấy mẫu theo cumulative mass trong thời gian logarithmic. Cần kiểm tra:
- Priority luôn dương và hữu hạn.
- Xử lý duplicate indices trong minibatch.
- Priority ban đầu cho transition mới.
- Beta schedule.
- Weight normalization.
- Cách cập nhật priority sau optimizer step.

### 17.1. PER loss

Với importance weights \(w_i\), loss:

~~~python
td_error = targets - q_selected
per_sample_loss = F.smooth_l1_loss(
    q_selected, targets, reduction="none"
)
loss = (importance_weights * per_sample_loss).mean()
~~~

Sau optimizer step, cập nhật priority theo absolute TD error mới, thường cộng một epsilon nhỏ để tránh xác suất bằng 0.

## 18. Training loop và lịch cập nhật

Một vòng lặp DQN thường có các bước:

1. Khởi tạo online network và target network giống nhau.
2. Khởi tạo replay buffer.
3. Thu thập transition bằng epsilon-greedy policy.
4. Lưu transition cùng terminated/truncated đúng semantics.
5. Khi buffer đủ warm-up, sample minibatch.
6. Tính TD target với target network.
7. Cập nhật online network.
8. Cập nhật target theo hard hoặc soft schedule.
9. Định kỳ đánh giá policy greedy trong môi trường riêng.
10. Lưu checkpoint, replay/config và random seeds nếu cần tái lập.

### 18.1. Epsilon-greedy

Với xác suất \(\epsilon\), chọn action ngẫu nhiên; ngược lại chọn:

\[
a_t=\arg\max_a Q(s_t,a;\theta).
\]

Epsilon thường giảm dần theo environment steps. Nếu giảm quá nhanh, replay buffer thiếu coverage; nếu giữ quá cao, dữ liệu có thể ít phản ánh policy đang cải thiện.

### 18.2. Đánh giá policy

Evaluation nên dùng environment riêng và không thêm transition vào replay buffer trừ khi protocol yêu cầu. Thường dùng policy greedy hoặc exploration level cố định, ghi rõ số episode, seeds và reward statistics.

Không dùng training return đơn lẻ để kết luận ổn định. Training return phụ thuộc exploration và behavior policy; evaluation return phản ánh policy theo protocol đã định.

## 19. Chẩn đoán huấn luyện không ổn định

Loss thấp không đồng nghĩa policy tốt. Cần theo dõi nhiều tín hiệu.

| Chỉ số | Dấu hiệu cần chú ý | Điều nên kiểm tra |
|---|---|---|
| Episode return | Dao động mạnh hoặc giảm dài hạn | Exploration, replay coverage, reward scale |
| TD loss | Tăng vọt, NaN hoặc dao động lớn | Target, reward, optimizer, invalid transitions |
| Mean absolute TD error | Tăng bất thường | Target lag, Q scale, outlier rewards |
| Q-value magnitude | Tăng không kiểm soát | Overestimation, terminal mask, reward scale |
| Gradient norm | Thường xuyên bị clip rất mạnh | Learning rate, target, outlier batch |
| Target-online distance | Tăng hoặc giảm bất thường | Hard/soft update schedule |
| Replay age | Hầu hết samples quá cũ hoặc quá mới | Buffer capacity và non-stationarity |
| Sample diversity | Batch lặp nhiều episode/state tương tự | Sampling strategy và buffer contents |
| Action distribution | Một action chiếm gần hết | Q collapse, exploration, action mapping |
| Evaluation return | Không cải thiện dù loss giảm | Value estimation không chuyển thành policy tốt |

### 19.1. Q-value tăng nhưng reward không tăng

Các nguyên nhân có thể:
- Overestimation bias.
- Terminal mask sai khiến bootstrap qua terminal.
- Reward scale lớn hoặc reward shaping không nhất quán.
- Target network cập nhật sai.
- Action mapping hoặc environment wrapper sai.
- Agent khai thác reward shortcut không phản ánh mục tiêu.

Có thể thử Double DQN, kiểm tra reward/terminal semantics và log predicted Q so với empirical returns.

### 19.2. Loss dao động mạnh

Kiểm tra theo thứ tự:
- NaN/Inf trong observation, reward, Q-value.
- Learning rate và gradient norm.
- Batch composition và replay warm-up.
- Reward clipping/scaling.
- Target update interval.
- PER priorities quá tập trung.
- Môi trường hoặc preprocessing không deterministic.

Không nên thay nhiều hyperparameters cùng lúc; dùng ablation để xác định nguyên nhân.

### 19.3. Buffer có nhiều dữ liệu nhưng policy không tiến bộ

Có thể:
- Behavior policy không khám phá đủ state.
- Buffer bị chi phối bởi một số episode.
- Dữ liệu cũ không còn phù hợp.
- Action/reward được lưu sai.
- Sampling không đại diện.
- Network capacity hoặc state representation không phù hợp.

Tăng buffer capacity không tự động tăng chất lượng dữ liệu.

## 20. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng online network cho cả prediction và target | Target thay đổi nhanh theo optimizer | Dùng target network riêng |
| Không copy weights ban đầu sang target | Target ban đầu lệch lớn | Đồng bộ ngay khi khởi tạo |
| Đưa target parameters vào optimizer | Target không còn chậm cập nhật | Optimizer chỉ chứa online parameters |
| Không dùng no-grad khi tính target | Tốn memory và gradient không mong muốn | Dùng torch.no_grad |
| Gộp terminated và truncated | Có thể tắt bootstrap sai ở time limit | Lưu và xử lý riêng hai cờ |
| Dùng observation sau auto-reset làm next state | Target bootstrap từ sai episode | Lấy final observation của episode kết thúc |
| Sample minibatch liên tiếp | Gradient chịu temporal correlation cao | Random replay hoặc sequence replay đúng thiết kế |
| Buffer quá nhỏ | Thiếu coverage và dễ quên | Tune capacity theo environment |
| Buffer quá cũ trong môi trường drift | Replay distribution lệch hiện tại | Theo dõi tuổi mẫu và recency policy |
| PER không dùng importance weights | Bias do sampling theo priority | Dùng IS weights và beta schedule |
| Priority không được cập nhật | Sampling dùng TD error cũ | Cập nhật sau mỗi learning step |
| Target update quá thường xuyên | Target bám online quá sát | Điều chỉnh C hoặc tau |
| Target update quá thưa | Bootstrap target stale | Đánh giá lại target lag |
| Chỉ theo dõi loss | Bỏ sót policy không cải thiện | Đánh giá episode return và diagnostics |
| So sánh với số seed khác nhau | Kết luận bị nhiễu | Cùng evaluation protocol và nhiều seeds |

## 21. Thiết kế thí nghiệm đánh giá replay và target network

Để biết kỹ thuật nào giúp ổn định, nên dùng ablation có kiểm soát.

### 21.1. Các cấu hình so sánh

| Run | Replay | Target network | Sampling | Mục đích |
|---|---|---|---|---|
| A | Không replay / online updates | Không | Theo dòng dữ liệu | Baseline chẩn đoán, có thể rất bất ổn |
| B | Uniform | Có, hard update | Uniform | DQN baseline |
| C | Uniform | Có, soft update | Uniform | So lịch target |
| D | Prioritized | Có, hard update | PER + IS weights | Đo tác động ưu tiên mẫu |
| E | Uniform | Có, hard update | Buffer nhỏ | Kiểm tra buffer capacity |
| F | Uniform | Có, hard update | Buffer lớn | Kiểm tra coverage/tuổi dữ liệu |
| G | Uniform | Double DQN target | Uniform | Kiểm tra overestimation |

Các cấu hình phải dùng cùng environment, network capacity, reward protocol, training budget và evaluation seeds. Baseline không replay có thể không ổn định; mục tiêu là quan sát ảnh hưởng, không mặc định nó phải là thuật toán triển khai.

### 21.2. Metrics nên báo cáo

- Mean evaluation return và confidence interval.
- Median return hoặc interquartile range.
- Environment steps đến ngưỡng hiệu năng.
- Training wall-clock time.
- Number of gradient updates.
- Replay ratio và batch size.
- TD loss và absolute TD error.
- Q-value magnitude và gradient norm.
- Buffer capacity, warm-up và sample age.
- Số lần target update và hard/soft schedule.
- Peak memory.

### 21.3. Kiểm soát thí nghiệm

- Chạy nhiều random seeds.
- Dùng cùng evaluation episodes/seeds nếu phù hợp.
- Chọn hyperparameters trên validation environments.
- Không chọn checkpoint dựa trên test return.
- Báo cả sample efficiency và compute efficiency.
- Lưu config, code revision, environment version và replay settings.

## 22. Bài tập tự luyện

**Bài 1 — Transition.** Viết cấu trúc một transition DQN cơ bản. Vì sao trong môi trường có time limit nên lưu terminated và truncated riêng?

**Bài 2 — Uniform replay.** Một buffer có 50.000 transition. Với uniform replay, xác suất lấy một transition cụ thể là bao nhiêu? Nếu batch size là 64 và sampling có hoàn lại, vì sao có thể xuất hiện duplicate?

**Bài 3 — Target network.** Viết Bellman target DQN sử dụng target parameters \(\theta^-\). Giải thích tại sao target network không nằm trong optimizer.

**Bài 4 — Hard và soft update.** Online parameter là 2, target parameter hiện tại là 0 và \(\tau=0,1\). Tính target parameter sau một soft update. So sánh với hard update.

**Bài 5 — Double DQN.** Phân biệt network dùng để chọn action kế tiếp và network dùng để đánh giá action đó. Vì sao cách này có thể giảm overestimation?

**Bài 6 — PER.** Có hai transition với absolute TD errors lần lượt là 1 và 4, \(\varepsilon\) bỏ qua, \(\alpha=1\). Tính xác suất sample mỗi transition. Nêu vai trò của \(\beta\).

**Bài 7 — Episode boundary.** Một episode bị cắt vì time limit nhưng state cuối không phải terminal theo MDP. Target có nên bootstrap không? Dữ liệu nào cần lưu để tính target đúng khi environment auto-reset?

**Bài 8 — Thiết kế ablation.** Bạn huấn luyện DQN cho một môi trường có reward hiếm và policy thay đổi nhanh. Hãy thiết kế so sánh uniform/PER, buffer sizes, hard/soft target updates, replay ratios và diagnostics. Nêu cách chọn cấu hình mà không dùng test returns để tuning.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \( (s_t,a_t,r_t,s_{t+1},terminated) \), có thể lưu thêm truncated, episode/timestep và metadata. Hai cờ khác nhau vì terminal thật phải dừng bootstrap, còn time-limit truncation thường vẫn cần bootstrap từ final state.
2. \(P(i)=1/50000=0,00002\). Sampling có hoàn lại cho phép một index được chọn nhiều lần trong cùng minibatch.
3. \(y=r+\gamma(1-d)\max_{a'}Q(s',a';\theta^-)\). Target network là tham chiếu chậm; nếu optimizer cập nhật nó cùng online network thì target lại di chuyển theo từng gradient step.
4. \(\theta^-_{\mathrm{new}}=(1-0,1)\cdot0+0,1\cdot2=0,2\). Hard update sẽ đặt target bằng 2 ngay tại thời điểm copy.
5. Online network chọn \(a^*=\arg\max_a Q(s',a;\theta)\); target network đánh giá \(Q(s',a^*;\theta^-)\). Tách selection và evaluation giảm thiên lệch do lấy max trên các ước lượng nhiễu cùng một mạng.
6. Tổng priority là 5, nên xác suất lần lượt là 0,2 và 0,8. Beta điều khiển mức hiệu chỉnh sampling bias bằng importance-sampling weights.
7. Thường vẫn bootstrap vì time limit không phải terminal của MDP. Cần lưu final observation trước auto-reset, cùng terminated/truncated riêng.
8. Dùng cùng environment/network/seeds và budget; ablate uniform vs PER, buffer capacities, hard interval C vs soft tau, replay ratios; log return, sample efficiency, TD error, Q magnitude, gradient norms, sample age/diversity và compute; chọn bằng validation seeds/environments, test chỉ đánh giá cuối.

</details>

## Ghi nhớ khi áp dụng

- Experience replay lưu transition và sample minibatch để giảm tương quan cục bộ, tái sử dụng dữ liệu và cải thiện sample efficiency.
- Uniform replay là baseline đơn giản; PER ưu tiên transition theo TD error và cần importance-sampling correction.
- Buffer size quyết định diversity và tuổi dữ liệu; buffer lớn không luôn tốt trong môi trường non-stationary.
- Replay ratio phải được định nghĩa rõ theo gradient updates trên environment transitions.
- Target network tạo bootstrap target chậm thay đổi; khởi tạo bằng bản sao online network và không đưa vào optimizer.
- Hard update copy weights theo chu kỳ; soft update dùng Polyak averaging với tau.
- Double DQN tách action selection và action evaluation để giảm overestimation.
- Huber loss và gradient clipping có thể giảm tác động của residual/gradient lớn nhưng không sửa target hoặc data pipeline sai.
- Phân biệt terminated và truncated; time-limit truncation thường vẫn bootstrap từ final observation.
- Theo dõi return, TD error, Q-value, gradient norm, replay age, target lag, sample diversity và compute; không chỉ nhìn training loss.
