# Multi-armed bandit với UCB và Thompson sampling

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Trong học tăng cường (reinforcement learning), multi-armed bandit là mô hình đơn giản để nghiên cứu cách chọn hành động khi phần thưởng của từng lựa chọn chưa biết.

Một hệ thống đề xuất có thể chọn một trong nhiều nội dung để hiển thị; một website có thể thử nhiều phiên bản nút bấm; một chiến dịch có thể phân bổ lượt hiển thị giữa nhiều mẫu quảng cáo. Sau mỗi lần chọn, hệ thống chỉ quan sát kết quả của lựa chọn đó. Nó phải cân bằng giữa khai thác lựa chọn đang có vẻ tốt nhất và khám phá lựa chọn còn nhiều bất định.

Bài học này giới thiệu multi-armed bandit, regret, UCB1 và Thompson sampling. Ta sẽ xây dựng mô phỏng phần thưởng Bernoulli, so sánh hai thuật toán trên cùng môi trường và hiểu các giới hạn khi đưa bandit vào hệ thống thực tế.

Sau bài học, bạn có thể:

1. Mô hình hóa bài toán chọn một trong K hành động với phần thưởng chưa biết.
2. Giải thích exploration, exploitation và trade-off giữa hai mục tiêu.
3. Tính cumulative reward và regret để đánh giá một policy.
4. Giải thích nguyên tắc upper confidence bound của UCB1.
5. Cập nhật posterior Beta-Bernoulli và chọn hành động bằng Thompson sampling.
6. So sánh hai thuật toán bằng mô phỏng công bằng qua nhiều seed.
7. Nhận diện các giả định của stochastic bandit và giới hạn khi phần thưởng thay đổi theo thời gian hoặc ngữ cảnh.

## 1. Bài toán multi-armed bandit

### 1.1. Hình dung các cánh tay máy đánh bạc

Hãy tưởng tượng có K máy đánh bạc, mỗi máy có xác suất trả thưởng khác nhau nhưng ta chưa biết xác suất đó. Mỗi lượt, ta chọn một máy và chỉ nhận được kết quả của máy đã chọn.

Trong một ứng dụng:

- Mỗi máy (arm) là một hành động hoặc lựa chọn.
- Phần thưởng (reward) là kết quả đo được sau khi chọn.
- Policy là quy tắc quyết định nên chọn arm nào tiếp theo.
- Horizon T là tổng số lượt ra quyết định.

Ví dụ chọn một trong năm mẫu nội dung để hiển thị. Reward có thể là 1 nếu người dùng nhấp và 0 nếu không nhấp. Mục tiêu là tối đa hóa tổng số lượt nhấp trong một khoảng thời gian.

### 1.2. Mô hình toán học

Gọi tập hành động:

\[
\mathcal{A}=\{1,2,\ldots,K\}.
\]

Ở lượt t, policy chọn:

\[
A_t\in\mathcal{A}.
\]

Sau đó hệ thống quan sát reward:

\[
R_t\sim P(\cdot\mid A_t).
\]

Trong stochastic multi-armed bandit cơ bản, mỗi arm i có phân phối phần thưởng cố định theo thời gian, với kỳ vọng:

\[
\mu_i=\mathbb{E}[R_t\mid A_t=i].
\]

Mục tiêu là tối đa hóa tổng reward kỳ vọng:

\[
\max_\pi\mathbb{E}_\pi\left[\sum_{t=1}^{T}R_t\right],
\]

trong đó \(\pi\) là policy lựa chọn hành động.

Điểm quan trọng là tại lượt t, policy chỉ nhận reward của arm đã chọn. Reward mà các arm khác có thể đã tạo ra trong lượt đó là phản thực (counterfactual), không quan sát được trong tương tác thực.

### 1.3. Exploration và exploitation

- **Exploitation (khai thác):** chọn arm hiện được ước lượng có reward cao nhất để thu lợi ngay.
- **Exploration (khám phá):** thử arm chưa được quan sát đủ để giảm bất định và có thể phát hiện lựa chọn tốt hơn.

Nếu chỉ exploitation từ rất sớm, một arm tình cờ có kết quả tốt ban đầu có thể được chọn mãi dù không phải arm tốt nhất. Nếu exploration quá nhiều, hệ thống lãng phí lượt vào những lựa chọn kém.

Bandit policy cần cân bằng hai mục tiêu trong cùng một quá trình ra quyết định.

### 1.4. Bandit khác supervised learning như thế nào?

Trong supervised learning thông thường, ta có thể có nhãn cho mọi mẫu trong tập huấn luyện. Với bandit, hệ thống chỉ quan sát reward của hành động đã chọn. Nó không biết reward của các hành động không được chọn ở cùng thời điểm.

Đây là phản hồi một phần (partial feedback). Cách chọn hành động ảnh hưởng đến dữ liệu mà hệ thống thu thập tiếp theo, nên dữ liệu quan sát phụ thuộc vào policy trước đó.

## 2. Reward, regret và mục tiêu đánh giá

### 2.1. Reward tích lũy

Reward tích lũy sau T lượt:

\[
G_T=\sum_{t=1}^{T}R_t.
\]

Với bài toán tối đa hóa, reward tích lũy càng cao thường càng tốt. Tuy nhiên, reward quan sát có nhiễu nên một lần chạy có thể chưa phản ánh ổn định chất lượng policy.

### 2.2. Arm tối ưu và pseudo-regret

Nếu biết kỳ vọng reward thật của mỗi arm, ta có thể xác định:

\[
\mu^*=\max_{i\in\mathcal{A}}\mu_i.
\]

Pseudo-regret tích lũy:

\[
\mathcal{R}_T
=T\mu^*-\sum_{t=1}^{T}\mu_{A_t}
=\sum_{t=1}^{T}(\mu^*-\mu_{A_t}).
\]

Regret đo phần reward kỳ vọng bị bỏ lỡ so với policy luôn chọn arm tốt nhất. Đại lượng này hữu ích trong mô phỏng vì ta biết \(\mu_i\), nhưng trong ứng dụng thực tế thường không biết reward kỳ vọng thật.

### 2.3. Realized regret và reward quan sát

Một đại lượng khác là chênh lệch giữa tổng reward kỳ vọng của arm tối ưu và reward thực tế đã nhận:

\[
T\mu^*-\sum_{t=1}^{T}R_t.
\]

Đại lượng này chịu cả sai số ngẫu nhiên của phần thưởng. Nó có thể âm trong một lần chạy nếu các kết quả may mắn vượt kỳ vọng. Vì vậy, khi phân tích thuật toán, cần phân biệt pseudo-regret với chênh lệch reward thực tế.

Trong dữ liệu thật, \(\mu^*\) thường không biết. Ta có thể theo dõi reward, tỷ lệ chuyển đổi, chi phí, tỷ lệ chọn arm và ước lượng hiệu quả bằng thiết kế đánh giá phù hợp.

### 2.4. Regret theo từng arm

Đặt:

\[
\Delta_i=\mu^*-\mu_i.
\]

\(\Delta_i\) là khoảng cách giữa arm i và arm tốt nhất. Arm có \(\Delta_i\) lớn gây thiệt hại nhiều hơn mỗi khi được chọn. Một policy tốt cần nhanh chóng giảm số lần chọn các arm kém, đồng thời vẫn thu thập đủ thông tin để không bỏ lỡ arm tốt.

## 3. Stochastic bandit với phần thưởng Bernoulli

### 3.1. Phân phối Bernoulli

Với reward nhị phân:

\[
R_t\mid A_t=i\sim Bernoulli(\mu_i),
\qquad 0\le\mu_i\le1.
\]

Reward bằng 1 với xác suất \(\mu_i\), và bằng 0 với xác suất \(1-\mu_i\). Ví dụ \(\mu_i=0.2\) có nghĩa arm i tạo reward 1 trung bình khoảng 20% số lần được chọn trong điều kiện phân phối ổn định.

### 3.2. Ước lượng trung bình của arm

Sau khi chọn arm i tổng cộng \(N_i(t)\) lần và quan sát tổng reward \(S_i(t)\), ước lượng trung bình mẫu là:

\[
\hat\mu_i(t)=\frac{S_i(t)}{N_i(t)}.
\]

Nếu arm chưa được chọn lần nào, ước lượng này chưa xác định. Các thuật toán cần quy tắc khởi tạo hoặc prior để xử lý.

### 3.3. Giả định cơ bản

Stochastic bandit cơ bản thường giả định:

- Phân phối reward của mỗi arm ổn định theo thời gian.
- Reward được lấy mẫu độc lập có điều kiện theo arm, hoặc thỏa các giả định tập trung phù hợp.
- Tập arm không đổi trong horizon.
- Reward bị chặn, thường trong [0,1], hoặc thuộc một họ phân phối đã mô hình hóa.

Các giả định này là mô hình hóa. Nếu người dùng, thị trường hoặc hệ thống thay đổi theo thời gian, bandit dừng (stationary) có thể không còn phù hợp.

## 4. UCB: chọn theo cận tin cậy trên

### 4.1. Ý tưởng của Upper Confidence Bound

UCB (Upper Confidence Bound) đánh giá mỗi arm bằng tổng của:

1. Trung bình reward đã quan sát.
2. Phần thưởng khuyến khích khám phá, lớn hơn khi arm có ít quan sát.

Vì vậy, một arm có trung bình thấp nhưng chưa được thử đủ vẫn có thể được chọn nếu độ bất định của nó lớn.

### 4.2. Công thức UCB1

Với reward trong [0,1], chỉ số UCB1 tại lượt t có thể viết:

\[
UCB_i(t)=\hat\mu_i(t-1)
+\sqrt{\frac{2\ln t}{N_i(t-1)}}.
\]

Policy chọn:

\[
A_t=\arg\max_i UCB_i(t).
\]

Trong đó:

- \(\hat\mu_i(t-1)\): reward trung bình đã quan sát của arm i.
- \(N_i(t-1)\): số lần arm i được chọn trước lượt t.
- \(\ln t\): số lượt quan sát làm độ rộng cận thay đổi theo thời gian.
- Thành phần căn bậc hai: bonus khám phá.

Khi số lần chọn arm tăng, bonus giảm. Khi thời gian tăng, thuật toán vẫn dành một phần cơ hội để kiểm tra những arm ít được chọn.

### 4.3. Khởi tạo và quy trình

UCB1 không thể tính chỉ số cho arm chưa được chọn vì mẫu số \(N_i=0\). Một cách triển khai chuẩn là chọn mỗi arm ít nhất một lần trước khi dùng công thức UCB:

1. Lượt 1 đến K: lần lượt chọn từng arm.
2. Cập nhật số lần chọn và tổng reward.
3. Từ lượt K+1: tính UCB cho mọi arm.
4. Chọn arm có UCB cao nhất.
5. Quan sát reward, cập nhật thống kê và lặp lại.

Nếu có nhiều arm cùng chỉ số lớn nhất, có thể chọn ngẫu nhiên trong nhóm đồng hạng để tránh thiên lệch thứ tự cố định.

### 4.4. Diễn giải trực giác

Giả sử hai arm có trung bình quan sát gần nhau. Arm A đã được chọn 100 lần, arm B mới được chọn 4 lần. Bonus của B lớn hơn nhiều, vì vậy UCB có thể tiếp tục thử B để xác định liệu trung bình thấp hiện tại chỉ do ít dữ liệu hay không.

Khi đã có đủ quan sát và cận trên của B thấp hơn lựa chọn tốt nhất, B sẽ ít được chọn hơn.

### 4.5. Hệ số khám phá và biến thể

Một số tài liệu hoặc thư viện dùng dạng tổng quát:

\[
UCB_i(t)=\hat\mu_i+
c\sqrt{\frac{\ln t}{N_i}},
\]

trong đó c điều khiển mức khám phá. Công thức UCB1 cổ điển có một lựa chọn hệ số cụ thể dựa trên chặn Hoeffding. Khi so sánh kết quả, cần ghi rõ biến thể và hệ số, không gọi mọi công thức bonus là cùng một cấu hình UCB1.

## 5. Thompson sampling: chọn bằng lấy mẫu hậu nghiệm

### 5.1. Ý tưởng Bayesian

Thompson sampling duy trì một phân phối xác suất cho reward kỳ vọng của từng arm. Mỗi lượt, thuật toán lấy một mẫu từ mỗi phân phối hậu nghiệm rồi chọn arm có giá trị lấy mẫu lớn nhất.

Arm có posterior mean cao thường được chọn nhiều; arm còn bất định có thể thỉnh thoảng tạo mẫu lớn và được khám phá. Mức exploration vì vậy phát sinh từ độ bất định trong posterior.

### 5.2. Prior Beta cho reward Bernoulli

Với reward Bernoulli, ta đặt prior:

\[
\mu_i\sim Beta(\alpha_{0,i},\beta_{0,i}).
\]

Nếu quan sát arm i:

- \(s_i\) lần reward bằng 1.
- \(f_i\) lần reward bằng 0.

Posterior là:

\[
\mu_i\mid D_i\sim
Beta(\alpha_{0,i}+s_i,\beta_{0,i}+f_i).
\]

Trong đó \(\alpha_{0,i},\beta_{0,i}\) là tham số prior ban đầu. Prior đồng đều Beta(1,1) là một lựa chọn khởi đầu phổ biến khi chưa có thông tin trước.

### 5.3. Quy trình Thompson sampling

Ở mỗi lượt:

1. Với từng arm i, lấy \(\tilde\mu_i\) từ posterior Beta hiện tại.
2. Chọn \(A_t=\arg\max_i\tilde\mu_i\).
3. Quan sát reward \(R_t\).
4. Nếu reward bằng 1, tăng tham số alpha của arm được chọn.
5. Nếu reward bằng 0, tăng tham số beta.
6. Lặp lại.

Chỉ posterior của arm được chọn được cập nhật vì chỉ reward của arm đó được quan sát.

### 5.4. Ví dụ cập nhật posterior

Giả sử prior của một arm là Beta(1,1). Sau 8 lần chọn, ta nhận 5 reward thành công và 3 thất bại. Posterior:

\[
Beta(1+5,1+3)=Beta(6,4).
\]

Posterior mean:

\[
\mathbb{E}[\mu\mid D]=\frac{6}{6+4}=0.6.
\]

Posterior còn thể hiện độ bất định, không chỉ một con số trung bình. Khi dữ liệu tăng, phân phối thường tập trung hơn nếu giả định Bernoulli phù hợp.

### 5.5. Prior ảnh hưởng ra sao?

Prior mạnh có thể ảnh hưởng đáng kể khi dữ liệu còn ít. Nếu có kiến thức trước đáng tin cậy, prior có thể giúp khởi đầu tốt hơn; nếu prior sai hoặc quá tự tin, thuật toán có thể khám phá chưa đủ.

Khi so sánh nhiều thuật toán, cần công bố prior và kiểm tra độ nhạy với lựa chọn prior. Beta(1,1) là baseline minh bạch, không phải prior tối ưu cho mọi bài toán.

## 6. So sánh UCB1 và Thompson sampling

| Khía cạnh | UCB1 | Thompson sampling |
|---|---|---|
| Cơ chế | Trung bình mẫu + bonus tin cậy | Lấy mẫu từ posterior |
| Cách khám phá | Ưu tiên arm có cận trên cao | Ưu tiên arm có khả năng lấy mẫu vượt các arm khác |
| Trạng thái lưu | Số lần chọn và tổng reward | Tham số posterior của từng arm |
| Khởi tạo | Cần chọn mỗi arm ít nhất một lần hoặc xử lý count=0 | Cần chọn prior |
| Tính ngẫu nhiên | Có thể gần như xác định nếu quy tắc hòa cố định | Có ngẫu nhiên từ posterior sampling |
| Giả định | Cần chặn reward và cận tin cậy phù hợp | Phụ thuộc mô hình likelihood và prior |

Không có thuật toán thắng trong mọi môi trường. UCB1 có chỉ số dễ diễn giải và thường là baseline mạnh trong stochastic bandit; Thompson sampling có cách khám phá dựa trên xác suất và thường hoạt động tốt khi posterior được mô hình hóa phù hợp.

## 7. Đánh giá bằng reward và regret

### 7.1. Cumulative reward

Vẽ tổng reward theo lượt:

\[
G_t=\sum_{\tau=1}^{t}R_\tau.
\]

Đường cong càng cao thường càng tốt trong bài toán tối đa hóa. Nhưng khi so sánh qua nhiều lần chạy, nên dùng trung bình và khoảng bất định thay vì một đường duy nhất.

### 7.2. Cumulative pseudo-regret

Trong simulator, ta biết reward kỳ vọng của mỗi arm nên tính được:

\[
\mathcal{R}_t=\sum_{\tau=1}^{t}
(\mu^*-\mu_{A_\tau}).
\]

Regret thấp hơn nghĩa là policy dành ít lượt hơn cho arm kém. Cumulative regret thường không giảm vì mỗi số hạng không âm; tốc độ tăng chậm hơn là dấu hiệu tốt.

### 7.3. Tỷ lệ chọn arm

Theo dõi số lần hoặc tỷ lệ mỗi arm được chọn giúp hiểu policy:

- Một arm tốt dần chiếm nhiều lượt sau giai đoạn khám phá.
- Arm kém được chọn ít dần.
- Nếu một arm không bao giờ được thử, có thể khởi tạo hoặc triển khai có vấn đề.

Tỷ lệ chọn arm không phải metric chất lượng duy nhất. Một policy có thể khám phá nhiều hơn lúc đầu nhưng đạt reward cao hơn về sau.

### 7.4. Đánh giá qua nhiều seed

Kết quả phụ thuộc vào chuỗi reward ngẫu nhiên và, với Thompson sampling, cả quá trình lấy mẫu posterior. Hãy chạy nhiều seed độc lập và báo cáo:

- Mean cumulative reward.
- Mean cumulative pseudo-regret trong mô phỏng.
- Độ lệch chuẩn hoặc khoảng tin cậy.
- Số lần chọn từng arm.
- Thời gian hoặc số lượt để tập trung vào arm tốt.

Không chọn riêng seed đẹp nhất để báo cáo.

## 8. Thực hành Python: mô phỏng UCB1 và Thompson sampling

### 8.1. Tạo môi trường Bernoulli

Ta tạo năm arm với xác suất reward khác nhau. Môi trường được giữ cố định trong toàn bộ horizon:

```python
import numpy as np

probabilities = np.array([0.10, 0.13, 0.18, 0.24, 0.30])
best_mean = probabilities.max()
n_arms = len(probabilities)
horizon = 5000

# Bảng reward tiềm năng dùng chung cho hai policy trong mô phỏng.
environment_rng = np.random.default_rng(2026)
reward_table = environment_rng.binomial(
    n=1,
    p=probabilities,
    size=(horizon, n_arms),
)
```

Mỗi hàng là một lượt và mỗi cột là một arm. Đây là kỹ thuật mô phỏng để hai policy gặp cùng một tập reward tiềm năng tại từng lượt. Trong quá trình chạy, mỗi policy chỉ được đọc reward của arm mà chính nó đã chọn; không được dùng các cột còn lại để ra quyết định.

### 8.2. Cài đặt UCB1

```python
def run_ucb1(reward_table):
    horizon, n_arms = reward_table.shape
    counts = np.zeros(n_arms, dtype=int)
    reward_sums = np.zeros(n_arms, dtype=float)
    chosen_arms = []
    observed_rewards = []

    for t in range(horizon):
        # Khởi tạo: thử mỗi arm một lần.
        if t < n_arms:
            arm = t
        else:
            empirical_means = reward_sums / counts
            bonus = np.sqrt(
                2.0 * np.log(t + 1) / counts
            )
            arm = int(np.argmax(empirical_means + bonus))

        reward = int(reward_table[t, arm])
        counts[arm] += 1
        reward_sums[arm] += reward
        chosen_arms.append(arm)
        observed_rewards.append(reward)

    return (
        np.asarray(chosen_arms),
        np.asarray(observed_rewards),
        counts,
    )
```

UCB1 ở đây dùng công thức bonus cổ điển cho reward trong [0,1]. Việc khởi tạo bảo đảm mọi count đều lớn hơn 0 trước khi tính chỉ số.

### 8.3. Cài đặt Thompson sampling

```python
def run_thompson(reward_table, seed=7):
    horizon, n_arms = reward_table.shape
    rng = np.random.default_rng(seed)

    alpha = np.ones(n_arms, dtype=float)
    beta = np.ones(n_arms, dtype=float)
    chosen_arms = []
    observed_rewards = []

    for t in range(horizon):
        sampled_means = rng.beta(alpha, beta)
        arm = int(np.argmax(sampled_means))

        reward = int(reward_table[t, arm])
        alpha[arm] += reward
        beta[arm] += 1 - reward
        chosen_arms.append(arm)
        observed_rewards.append(reward)

    return (
        np.asarray(chosen_arms),
        np.asarray(observed_rewards),
        alpha,
        beta,
    )
```

Prior Beta(1,1) được dùng cho mỗi arm. Nếu reward bằng 1, alpha tăng một; nếu reward bằng 0, beta tăng một.

### 8.4. So sánh reward, regret và số lần chọn

```python
ucb_arms, ucb_rewards, ucb_counts = run_ucb1(reward_table)
ts_arms, ts_rewards, ts_alpha, ts_beta = run_thompson(
    reward_table,
    seed=99,
)

ucb_cumulative_reward = np.cumsum(ucb_rewards)
ts_cumulative_reward = np.cumsum(ts_rewards)

ucb_regret = np.cumsum(
    best_mean - probabilities[ucb_arms]
)
ts_regret = np.cumsum(
    best_mean - probabilities[ts_arms]
)

print("UCB1 total reward:", int(ucb_rewards.sum()))
print("Thompson total reward:", int(ts_rewards.sum()))
print("UCB1 final pseudo-regret:", round(ucb_regret[-1], 2))
print("Thompson final pseudo-regret:", round(ts_regret[-1], 2))
print("UCB1 arm counts:", ucb_counts)
print("Thompson arm counts:", np.bincount(ts_arms, minlength=n_arms))
```

Pseudo-regret được tính bằng xác suất reward thật đã khai báo trong simulator, không phải bằng reward ngẫu nhiên vừa quan sát. Trong ứng dụng thật, xác suất reward thật không biết nên không thể tính trực tiếp pseudo-regret như vậy.

### 8.5. Diễn giải kết quả

Không nên kỳ vọng một thuật toán luôn thắng ở mọi seed. Trong một lần chạy, UCB1 hoặc Thompson sampling có thể nhận nhiều reward hơn do ngẫu nhiên. Điều cần xem là xu hướng trung bình qua nhiều seed, regret theo thời gian và mức độ tập trung vào arm tốt.

## 9. Thiết kế thí nghiệm công bằng

### 9.1. Giữ cùng môi trường

Khi so sánh policy:

- Cùng số arm và phân phối reward.
- Cùng horizon.
- Cùng điều kiện khởi tạo hoặc quy tắc khởi tạo được công bố.
- Cùng cách tính reward và regret.
- Lặp nhiều seed.

Có thể dùng common random numbers trong mô phỏng để giảm một phần biến động do môi trường ngẫu nhiên. Tuy nhiên, cần bảo đảm policy chỉ quan sát reward của arm được chọn.

### 9.2. Chọn horizon phù hợp

Một thuật toán có thể khám phá nhiều trong giai đoạn đầu nhưng khai thác tốt hơn ở giai đoạn dài. Nếu horizon quá ngắn, chi phí khám phá ban đầu có thể chiếm phần lớn kết quả.

Nên báo cáo reward/regret theo các mốc thời gian, không chỉ giá trị cuối cùng.

### 9.3. Thay đổi độ khó môi trường

Thử nhiều cấu hình:

- Khoảng cách giữa arm tốt nhất và arm thứ hai lớn hoặc nhỏ.
- Số arm ít hoặc nhiều.
- Reward trung bình cao hoặc thấp.
- Horizon ngắn hoặc dài.

Khi hai arm gần tương đương, cần nhiều quan sát hơn để phân biệt. Khi một arm vượt trội rõ ràng, policy tốt có thể tập trung nhanh hơn.

### 9.4. Báo cáo bất định

Với M seed, tính trung bình reward cuối:

\[
\bar G_T=\frac{1}{M}\sum_{m=1}^{M}G_T^{(m)}.
\]

Độ lệch chuẩn:

\[
SD(G_T)=
\sqrt{\frac{1}{M-1}\sum_{m=1}^{M}
(G_T^{(m)}-\bar G_T)^2}.
\]

Có thể dùng khoảng tin cậy hoặc bootstrap trên các lần chạy độc lập. Nêu rõ đơn vị lặp là seed, môi trường hay cả hai.

## 10. Khi nào cần mô hình bandit khác?

### 10.1. Reward liên tục hoặc bị chặn

UCB1 cổ điển thường được trình bày với reward bị chặn trong [0,1]. Nếu reward có miền khác, có thể chuẩn hóa nếu phép biến đổi có ý nghĩa hoặc dùng cận tin cậy phù hợp với giả định phân phối.

Thompson sampling cần likelihood và prior phù hợp. Beta-Bernoulli chỉ dành cho reward nhị phân; với reward liên tục, có thể dùng mô hình Gaussian hoặc mô hình xác suất khác.

### 10.2. Non-stationary bandit

Trong thực tế, hiệu quả arm có thể đổi:

- Người dùng mệt mỏi với một mẫu nội dung.
- Mùa vụ làm tỷ lệ chuyển đổi thay đổi.
- Giá hoặc đối thủ thay đổi.
- Một phiên bản sản phẩm được cập nhật.

Khi đó, thống kê tích lũy từ rất lâu trước đây có thể không còn đại diện cho hiện tại. Có thể dùng sliding-window UCB, discounting, change detection hoặc policy thích nghi theo thời gian.

### 10.3. Contextual bandit

Nếu lựa chọn tốt phụ thuộc ngữ cảnh, ví dụ thiết bị, thời điểm, nhóm người dùng hoặc lịch sử tương tác, bài toán là contextual bandit. Mô hình nhận context \(x_t\) trước khi chọn arm:

\[
A_t=\pi(x_t,\text{lịch sử tương tác}).
\]

Một arm tốt cho nhóm này có thể không tốt cho nhóm khác. UCB hoặc Thompson sampling có thể mở rộng sang dạng contextual với mô hình tuyến tính hoặc mô hình xác suất, nhưng cần thêm giả định về cách context liên hệ với reward.

### 10.4. Nhiều mục tiêu và ràng buộc

Một ứng dụng có thể cần cân bằng reward, chi phí, độ trễ hoặc rủi ro. Khi đó, chỉ tối đa hóa click rate có thể không đủ. Cần định nghĩa reward tổng hợp hoặc mô hình hóa ràng buộc rõ ràng; tránh gộp nhiều mục tiêu bằng trọng số tùy tiện mà không nêu lý do.

## 11. Triển khai và đánh giá trên dữ liệu thực

### 11.1. Logging là bắt buộc

Mỗi lượt ra quyết định nên ghi:

- Thời điểm và định danh phiên/người dùng theo chính sách riêng tư.
- Tập arm đủ điều kiện tại thời điểm đó.
- Arm đã chọn.
- Xác suất policy chọn arm đó (propensity).
- Phiên bản policy và tham số.
- Reward quan sát được và thời điểm reward hoàn tất.
- Context đã dùng để chọn.

Nếu không lưu propensity và tập hành động khả dụng, việc đánh giá offline các policy khác về sau sẽ khó hoặc không thể thực hiện đáng tin cậy.

### 11.2. Online evaluation

A/B test hoặc thử nghiệm online có kiểm soát có thể đo hiệu quả policy mới so với baseline. Cần xác định trước metric chính, thời lượng, đơn vị ngẫu nhiên hóa và các guardrail như tỷ lệ lỗi, độ trễ hoặc trải nghiệm người dùng.

Không nên thay policy liên tục theo kết quả tức thời mà không có quy tắc thử nghiệm; việc đó làm thay đổi phân phối dữ liệu và khiến kết quả khó diễn giải.

### 11.3. Offline evaluation với logged bandit feedback

Khi chỉ có log từ policy cũ, ta không quan sát reward của hành động mà policy mới có thể đã chọn. Một số phương pháp đánh giá off-policy cần propensity của policy logging và điều kiện overlap/support.

Inverse Propensity Scoring (IPS) ước lượng reward của policy mới bằng cách trọng số các mẫu mà hành động log trùng với hành động policy mới:

\[
\hat V_{IPS}(\pi)=\frac{1}{N}\sum_{t=1}^{N}
\frac{\mathbb{1}[A_t=\pi(x_t)]R_t}
{p_0(A_t\mid x_t)},
\]

với \(p_0\) là xác suất policy logging chọn hành động đã quan sát. Trọng số lớn có thể làm estimator phương sai cao; SNIPS chuẩn hóa tổng trọng số, còn doubly robust kết hợp mô hình reward với propensity weighting.

Nếu policy logging không bao giờ chọn một số hành động trong một ngữ cảnh, không có đủ support để đánh giá đáng tin cậy policy mới chọn các hành động đó. Không thể khắc phục thiếu support chỉ bằng cách tính thêm metric.

### 11.4. An toàn khi triển khai

Trong ứng dụng thực tế, có thể bắt đầu bằng một phần traffic nhỏ, giới hạn tập arm, đặt guardrail và có cơ chế quay về baseline. Các ràng buộc về quyền riêng tư, công bằng, nội dung an toàn và chi phí cần được xem là điều kiện của bài toán, không chỉ là metric phụ.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ chọn arm có mean cao nhất ngay từ đầu | Không khám phá đủ, dễ mắc kẹt | Dùng policy có exploration |
| Khám phá ngẫu nhiên quá lâu | Tốn reward vào arm kém | Giảm khám phá theo bất định hoặc dữ liệu |
| Tính UCB khi count bằng 0 | Chia cho 0 | Thử mỗi arm ít nhất một lần hoặc định nghĩa bonus vô hạn |
| Cập nhật posterior cho arm không chọn | Dùng reward không quan sát được | Chỉ cập nhật arm được chọn |
| Dùng Beta-Bernoulli cho reward liên tục | Likelihood sai | Chọn prior/likelihood phù hợp |
| So sánh trên các môi trường khác nhau | Chênh lệch do simulator | Dùng cùng cấu hình reward và horizon |
| Báo một seed duy nhất | Kết quả phụ thuộc may rủi | Lặp nhiều seed và báo bất định |
| Gọi realized reward gap là pseudo-regret | Diễn giải sai nhiễu reward | Phân biệt hai đại lượng |
| Bỏ qua thay đổi theo thời gian | Policy bám vào dữ liệu cũ | Dùng non-stationary bandit |
| Không lưu propensity | Khó đánh giá off-policy | Logging xác suất chọn và tập arm khả dụng |
| Đánh giá policy mới khi thiếu support | Ước lượng không đáng tin | Thiết kế exploration/logging có support |

## 13. Bài tập tự luyện

**Bài 1 — Mô hình hóa.** Một website có bốn mẫu tiêu đề. Mỗi lượt chỉ hiển thị một mẫu và ghi nhận có nhấp hay không. Hãy xác định arm, reward, horizon và policy.

**Bài 2 — Exploration và exploitation.** Vì sao chọn arm có trung bình mẫu cao nhất ở mọi lượt có thể dẫn đến quyết định kém?

**Bài 3 — Regret.** Ba arm có kỳ vọng reward lần lượt là 0,2; 0,5; 0,4. Nếu policy chọn arm 1 hai lượt, arm 2 ba lượt và arm 3 một lượt, hãy tính pseudo-regret.

**Bài 4 — UCB1.** Hai arm có cùng trung bình mẫu. Arm A được chọn 100 lần, arm B được chọn 4 lần. Arm nào có bonus khám phá lớn hơn? Vì sao?

**Bài 5 — Khởi tạo UCB.** Vì sao cần thử mỗi arm ít nhất một lần trước khi tính UCB1 theo công thức thông thường?

**Bài 6 — Thompson sampling.** Prior Beta(1,1), sau 10 lần chọn có 7 reward thành công và 3 thất bại. Viết posterior và tính posterior mean.

**Bài 7 — Prior.** Một prior quá tập trung nhưng sai có thể ảnh hưởng thế nào đến Thompson sampling ở giai đoạn đầu?

**Bài 8 — Đánh giá.** Vì sao cần báo cáo cả cumulative reward và pseudo-regret trong simulator?

**Bài 9 — Non-stationary.** Một mẫu quảng cáo tốt trong tháng đầu nhưng giảm hiệu quả rõ rệt tháng sau. Stochastic bandit cơ bản gặp hạn chế gì? Nêu một hướng xử lý.

**Bài 10 — Offline evaluation.** Vì sao cần lưu propensity của policy logging khi muốn đánh giá policy mới bằng IPS?

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Mỗi mẫu tiêu đề là một arm; reward là 1 nếu nhấp và 0 nếu không; horizon là số lượt hiển thị; policy quyết định tiêu đề nào được hiển thị ở lượt kế tiếp.
2. Một arm có mean cao ban đầu có thể chỉ do may mắn. Nếu không khám phá arm khác, policy không thu thập đủ bằng chứng để phát hiện lựa chọn tốt hơn.
3. Arm tối ưu có mean 0,5. Regret là \(2(0,5-0,2)+3(0,5-0,5)+1(0,5-0,4)=0,7\).
4. Arm B có bonus lớn hơn vì số lần quan sát nhỏ hơn, nên độ bất định ước lượng cao hơn.
5. Count bằng 0 làm mẫu số của bonus bằng 0 và trung bình mẫu chưa xác định. Thử mỗi arm một lần giải quyết bước khởi tạo.
6. Posterior là Beta(1+7,1+3)=Beta(8,4); posterior mean là 8/12 xấp xỉ 0,667.
7. Posterior ban đầu có thể quá tự tin, khiến arm bị prior đánh giá thấp ít được khám phá dù reward thật tốt.
8. Cumulative reward thể hiện kết quả thực nhận trong lần chạy; pseudo-regret so sánh lựa chọn theo kỳ vọng reward thật đã biết trong simulator, tách phần mất mát do chọn arm kém khỏi nhiễu quan sát.
9. Phân phối reward không còn cố định nên thống kê cũ làm policy phản ứng chậm. Có thể dùng sliding window, discounting hoặc change detection.
10. IPS cần xác suất policy cũ chọn hành động đã quan sát để hiệu chỉnh việc các hành động được log với xác suất khác nhau; thiếu propensity khiến trọng số không xác định hoặc sai.

</details>

## 14. Tổng kết

Multi-armed bandit mô hình hóa bài toán chọn hành động khi chỉ quan sát reward của lựa chọn đã thực hiện. Policy phải cân bằng exploitation để thu reward hiện tại với exploration để học về những arm chưa được quan sát đủ. Cumulative reward đo kết quả thực nhận; pseudo-regret đo phần reward kỳ vọng bỏ lỡ so với arm tốt nhất trong môi trường có kỳ vọng reward đã biết.

UCB1 cộng trung bình mẫu với bonus tin cậy, ưu tiên arm có kết quả tốt hoặc còn ít dữ liệu. Thompson sampling duy trì posterior cho mỗi arm, lấy mẫu từ posterior rồi chọn arm có giá trị mẫu cao nhất. Với reward Bernoulli, Beta prior cho phép cập nhật posterior đơn giản bằng số lần thành công và thất bại.

Đánh giá cần dùng cùng môi trường, horizon và quy tắc khởi tạo, lặp nhiều seed, báo cáo reward, regret và số lần chọn từng arm. Trong triển khai, cần ghi log hành động, context, reward và propensity; nếu reward thay đổi theo thời gian hoặc phụ thuộc context, cần chuyển sang mô hình bandit phù hợp hơn. 
