# Phân biệt kết thúc tự nhiên với cắt ngắn tập do giới hạn thời gian và xử lý bootstrap giá trị cho đúng

## 1. Vì sao phải phân biệt hai kiểu kết thúc episode?

Trong học tăng cường (Reinforcement Learning — RL), agent tương tác với môi trường theo từng bước:

1. Agent quan sát trạng thái.
2. Agent chọn hành động.
3. Môi trường trả về phần thưởng và trạng thái tiếp theo.
4. Agent cập nhật chính sách hoặc ước lượng giá trị.
5. Quá trình tiếp tục cho đến khi episode kết thúc hoặc quá trình thu thập dữ liệu dừng lại.

Một episode có thể dừng vì nhiệm vụ đã thật sự kết thúc, ví dụ agent đạt mục tiêu, hết mạng sống hoặc đi vào trạng thái thất bại cuối cùng. Episode cũng có thể dừng vì một giới hạn bên ngoài, ví dụ wrapper chỉ cho phép mô phỏng chạy tối đa 500 bước.

Hai trường hợp này trông giống nhau ở vòng lặp thu thập dữ liệu: đều cần reset môi trường để bắt đầu episode mới. Nhưng chúng khác nhau về mặt toán học khi cập nhật giá trị.

- **Termination**: quá trình đã đi đến trạng thái kết thúc theo định nghĩa của bài toán Markov Decision Process (MDP). Không còn giá trị tương lai cần bootstrap sau trạng thái kết thúc.
- **Truncation**: episode bị dừng vì một điều kiện bên ngoài hoặc giới hạn thu thập dữ liệu, trong khi trạng thái tiếp theo vẫn là trạng thái hợp lệ của MDP. Nếu trạng thái cuối cùng có thể quan sát được, ta thường vẫn phải bootstrap từ giá trị của nó.

Nếu coi mọi lần dừng là termination, agent có thể đánh giá thấp những trạng thái có giá trị cao chỉ vì bộ mô phỏng hết thời gian. Ngược lại, nếu bootstrap từ quan sát đầu episode mới sau khi reset, target sẽ dùng nhầm trạng thái và làm sai quá trình học.

Trong mô-đun **AI_MACHINE_LEARNING**, đây là một chi tiết quan trọng của quá trình huấn luyện và đánh giá mô hình học tăng cường: cần phân biệt kết thúc nhiệm vụ với kết thúc một đoạn thu thập dữ liệu, lưu đúng thông tin chuyển tiếp và cập nhật giá trị theo đúng ngữ nghĩa của môi trường.

Sau bài học, bạn có thể:

- Giải thích episode, MDP terminal state, termination và truncation.
- Phân biệt kết thúc tự nhiên với giới hạn thời gian do wrapper hoặc bộ thu thập dữ liệu áp đặt.
- Xác định khi nào target TD, Q-learning hoặc SARSA phải bootstrap.
- Dùng hai mặt nạ riêng cho bootstrap và truy hồi GAE.
- Hiểu cách Gymnasium trả về terminated và truncated.
- Xử lý đúng final observation khi vector environment tự động reset.
- Phân biệt time limit bên ngoài với nhiệm vụ hữu hạn có deadline thực sự.
- Nhận diện time-limit bias và lỗi nối dữ liệu qua episode.
- Kiểm tra bằng ví dụ số và quy tắc triển khai.

## 2. Episode và MDP

### 2.1. Mô hình Markov Decision Process

Một MDP thường được biểu diễn bằng:

\[
\mathcal{M}=(\mathcal{S},\mathcal{A},P,R,\gamma).
\]

Trong đó:

- \(\mathcal{S}\): tập trạng thái.
- \(\mathcal{A}\): tập hành động.
- \(P(s'|s,a)\): xác suất chuyển từ trạng thái \(s\) sang \(s'\) khi chọn hành động \(a\).
- \(R(s,a,s')\): phần thưởng khi thực hiện chuyển tiếp.
- \(\gamma\in[0,1]\): hệ số chiết khấu phần thưởng tương lai.

Agent học cách chọn hành động để tối đa hóa tổng phần thưởng kỳ vọng.

Một episode là một đoạn tương tác được xem như một lượt chạy của nhiệm vụ. Episode có thể kết thúc khi đạt điều kiện terminal hoặc khi bị cắt bởi giới hạn bên ngoài.

### 2.2. Trạng thái kết thúc của MDP

Một terminal state là trạng thái mà nhiệm vụ đã kết thúc theo định nghĩa của MDP. Ví dụ:

- Robot đã đến đích và nhiệm vụ hoàn tất.
- Nhân vật trong trò chơi đã hết mạng.
- Một quy trình đã được hoàn tất hoặc bị từ chối vĩnh viễn.
- Agent rơi vào trạng thái thất bại mà không còn hành động tiếp theo trong nhiệm vụ.

Khi đã vào terminal state, không có phần thưởng tương lai trong episode hiện tại. Ta quy ước giá trị tiếp tục sau terminal bằng 0:

\[
V(s_{\text{terminal}})=0.
\]

Phần thưởng nhận được ở bước chuyển vào terminal vẫn được giữ nguyên. Chỉ phần bootstrap từ trạng thái sau đó mới bị loại.

### 2.3. Episode không nhất thiết kết thúc vì MDP đã kết thúc

Một bộ mô phỏng có thể đặt giới hạn số bước để:

- Giới hạn chi phí tính toán.
- Tránh một episode chạy vô hạn.
- Tạo các đoạn rollout có độ dài cố định.
- Đáp ứng giới hạn thời gian của benchmark.
- Đảm bảo mỗi lượt thu thập dữ liệu có thể reset và phân phối lại.

Nếu giới hạn đó chỉ là cơ chế vận hành, trạng thái tại thời điểm bị cắt vẫn có thể tiếp tục hợp lệ nếu ta cho môi trường chạy tiếp. Đây là truncation.

Điểm cốt lõi: **episode kết thúc trong bộ thu thập dữ liệu không đồng nghĩa MDP đã đi vào terminal state**.

## 3. Termination và truncation

### 3.1. Termination — kết thúc theo nhiệm vụ

Termination xảy ra khi điều kiện kết thúc thuộc về chính nhiệm vụ hoặc MDP.

Ví dụ:

- Agent đạt mục tiêu và trò chơi báo hoàn tất.
- Agent thua và trạng thái thất bại là cuối cùng.
- Quy trình nghiệp vụ chuyển đến trạng thái hoàn tất không thể tiếp tục trong episode.
- Một tác vụ được định nghĩa là kết thúc khi đạt số bước tối đa thực sự của nhiệm vụ, nếu thời hạn đó là một phần của bài toán.

Khi termination xảy ra:

- Episode phải dừng.
- Môi trường được reset trước episode tiếp theo.
- Không bootstrap từ trạng thái sau terminal.
- Phần thưởng terminal vẫn được dùng trong target.

### 3.2. Truncation — cắt ngắn episode

Truncation xảy ra khi episode dừng vì điều kiện bên ngoài, không phải vì nhiệm vụ MDP đã kết thúc.

Ví dụ:

- TimeLimit wrapper dừng episode sau 500 bước.
- Collector chủ động đóng episode và reset khi đạt giới hạn bước của một lượt thu thập. Nếu chỉ kết thúc batch mà môi trường vẫn tiếp tục cùng episode, đó là rollout boundary chứ không phải truncation.
- Mô phỏng bị ngắt theo ngân sách thời gian, trong khi trạng thái hiện tại vẫn là trạng thái hợp lệ.
- Hệ thống đánh giá dừng một lượt chạy để giới hạn chi phí.

Khi truncation xảy ra:

- Episode hiện tại trong bộ thu thập dữ liệu dừng và thường cần reset.
- Trạng thái cuối cùng trước reset vẫn có ý nghĩa trong MDP.
- Nếu có final observation hợp lệ, target giá trị thường phải bootstrap từ trạng thái đó.
- Không được dùng observation của episode mới thay cho final observation của episode vừa bị cắt.

### 3.3. So sánh

| Tiêu chí | Termination | Truncation |
| --- | --- | --- |
| Nguyên nhân | Điều kiện kết thúc của MDP/nhiệm vụ | Giới hạn bên ngoài hoặc cơ chế thu thập dữ liệu |
| Nhiệm vụ đã kết thúc? | Có | Chưa nhất thiết |
| Episode trong collector dừng? | Có | Có |
| Có reset môi trường? | Có | Thường có |
| Bootstrap từ trạng thái sau chuyển tiếp? | Không | Có, nếu final observation hợp lệ |
| Giá trị tiếp tục | Bằng 0 ở terminal | Ước lượng từ final observation |
| Ví dụ | Đạt đích, thất bại cuối cùng | Time limit wrapper |

### 3.4. Ví dụ trong trò chơi

Một agent đang chơi trò chơi có thể tiếp tục đi lại sau 500 bước. Wrapper đặt giới hạn 500 bước để mỗi lượt chạy có độ dài hữu hạn.

Nếu bước thứ 500 kết thúc mà agent chưa thắng hoặc thua:

- Bộ thu thập dữ liệu báo truncation.
- Trạng thái cuối cùng vẫn có giá trị tiếp tục.
- Target TD nên dùng ước lượng giá trị ở trạng thái cuối đó.

Nếu agent thua ở bước 300:

- Môi trường báo termination.
- Giá trị tiếp tục bằng 0.
- Không cần bootstrap từ trạng thái thất bại.

## 4. Cách Gymnasium biểu diễn kết thúc

### 4.1. API step

Gymnasium tách tín hiệu kết thúc thành hai giá trị:

~~~python
observation, reward, terminated, truncated, info = env.step(action)
~~~

Ý nghĩa:

- observation: quan sát sau hành động.
- reward: phần thưởng nhận được.
- terminated: MDP đã kết thúc theo điều kiện nhiệm vụ.
- truncated: episode bị cắt bởi điều kiện bên ngoài.
- info: thông tin bổ sung từ môi trường hoặc wrapper.

Vòng lặp có thể xác định episode đã dừng bằng:

~~~python
episode_end = terminated or truncated
~~~

Nhưng không được dùng episode_end làm mặt nạ bootstrap trong mọi thuật toán. Cần giữ riêng hai cờ.

### 4.2. Reset sau khi episode dừng

Ví dụ khung tương tác:

~~~python
observation, info = env.reset()

while training:
    action = agent.act(observation)

    next_observation, reward, terminated, truncated, info = (
        env.step(action)
    )

    episode_end = terminated or truncated

    # Lưu riêng cả hai cờ trong replay/rollout buffer.
    replay_buffer.add(
        observation=observation,
        action=action,
        reward=reward,
        next_observation=next_observation,
        terminated=terminated,
        truncated=truncated,
    )

    if episode_end:
        observation, info = env.reset()
    else:
        observation = next_observation
~~~

Đây là khung minh họa cho môi trường không tự động reset trong step. Với vector environment có autoreset, observation trả về sau khi episode kết thúc có thể đã là observation đầu episode mới; cần lấy final observation từ thông tin phụ mà phiên bản API cung cấp.

### 4.3. Không gộp hai cờ quá sớm

Có thể dùng:

\[
done=terminated\lor truncated
\]

để quyết định khi nào dừng vòng lặp episode hoặc reset môi trường.

Nhưng khi tính target:

\[
bootstrapMask=1-terminated.
\]

Hai mục đích khác nhau:

- episode_end quyết định collector có tiếp tục cùng episode hay reset.
- bootstrapMask quyết định có cộng giá trị tiếp tục vào target hay không.

Nếu gộp thành một cờ done rồi dùng \(1-done\) cho mọi mục tiêu TD, truncation sẽ bị xem nhầm là terminal.

### 4.4. API cũ chỉ trả về done

Một số API Gym đời cũ trả về:

~~~python
observation, reward, done, info = env.step(action)
~~~

Trong API này, done gộp cả termination và truncation. Chỉ nhìn vào done không thể biết MDP đã kết thúc hay episode chỉ bị cắt. Một số wrapper cũ cung cấp metadata trong info để nhận diện time limit, nhưng tên trường và cách hoạt động phụ thuộc phiên bản.

Nếu phải làm việc với API cũ, hãy kiểm tra tài liệu của môi trường và wrapper để khôi phục đúng nguyên nhân kết thúc. Nếu không có metadata đáng tin cậy, không thể suy ra bootstrap mask chính xác chỉ từ done; nên nâng cấp hoặc sửa wrapper để lưu riêng hai tín hiệu.

## 5. Bootstrap trong Temporal-Difference learning

### 5.1. Ý tưởng bootstrap

Bootstrap là dùng ước lượng giá trị hiện tại để ước lượng phần thưởng tương lai chưa quan sát đầy đủ.

Với hàm giá trị trạng thái:

\[
V^\pi(s)=
\mathbb{E}_\pi
\left[
\sum_{k=0}^{\infty}\gamma^k r_{t+k+1}
\mid s_t=s
\right].
\]

Một target TD một bước cho trạng thái không terminal:

\[
y_t=r_{t+1}+\gamma V(s_{t+1}).
\]

Thay vì chờ đến cuối toàn bộ tương lai, thuật toán dùng phần thưởng vừa nhận và giá trị ước lượng ở trạng thái tiếp theo.

### 5.2. Target khi có termination

Nếu chuyển tiếp kết thúc MDP:

\[
\boxed{y_t=r_{t+1}}
\]

Không cộng giá trị tiếp tục vì không còn tương lai trong episode đó.

Có thể viết tổng quát:

\[
\boxed{
y_t=r_{t+1}
+\gamma(1-\mathbb{1}_{terminated})V(s_{t+1})
}
\]

Trong đó indicator bằng 1 khi terminated, bằng 0 khi không terminated.

### 5.3. Target khi có truncation

Nếu episode bị truncation nhưng trạng thái cuối còn hợp lệ:

\[
\boxed{
y_t=r_{t+1}+\gamma V(s_{t+1}^{final})
}
\]

Ta vẫn bootstrap từ final observation vì MDP chưa kết thúc. Việc collector reset sau đó không thay đổi ý nghĩa của trạng thái cuối trong chuyển tiếp vừa lưu.

### 5.4. Hai trường hợp trong cùng một công thức

Đặt:

\[
m_t^{boot}=1-\mathbb{1}_{terminated_t}.
\]

Khi đó:

\[
\boxed{
y_t=r_{t+1}+\gamma m_t^{boot}V(s_{t+1})
}
\]

- Termination: \(m_t^{boot}=0\).
- Truncation: \(m_t^{boot}=1\), nếu có final observation hợp lệ.
- Chuyển tiếp bình thường: \(m_t^{boot}=1\).

Không dùng \(1-(terminated\lor truncated)\) cho bootstrap nếu truncation chỉ là cắt episode bên ngoài.

## 6. Ví dụ số: target bị sai nếu nhầm truncation

Giả sử:

- Phần thưởng vừa nhận \(r=2\).
- Hệ số chiết khấu \(\gamma=0.9\).
- Giá trị ước lượng của final observation là \(V(s')=10\).

### 6.1. Nếu chuyển tiếp là termination

\[
y=2+0.9\times0=2.
\]

Nhiệm vụ đã kết thúc nên không có phần giá trị tương lai.

### 6.2. Nếu chuyển tiếp là truncation

\[
y=2+0.9\times10=11.
\]

Collector dừng episode, nhưng trạng thái cuối vẫn có thể tiếp tục trong MDP. Do đó phải bootstrap.

### 6.3. Nếu nhầm truncation thành termination

Nếu dùng cờ done đã gộp:

\[
y_{wrong}=2+0.9\times0=2.
\]

Target bị thấp hơn 9 đơn vị so với target có bootstrap đúng.

### 6.4. Nếu bootstrap từ observation sau reset

Giả sử observation đầu episode mới có giá trị 100. Nếu dùng nhầm nó:

\[
y_{wrong}=2+0.9\times100=92.
\]

Đây cũng là sai, vì observation đó thuộc episode khác. Trạng thái cần dùng là final observation của episode vừa bị cắt.

## 7. Áp dụng cho Q-learning và DQN

### 7.1. Q-learning một bước

Q-learning cập nhật giá trị hành động theo target:

\[
y_t=
r_{t+1}
+\gamma
\max_a Q(s_{t+1},a)
\]

nếu chuyển tiếp không terminal.

Khi có termination/truncation:

\[
\boxed{
y_t=
r_{t+1}
+\gamma(1-terminated_t)
\max_a Q(s_{t+1},a)
}
\]

Ở truncation, dùng Q-value của final observation. Ở termination, bootstrap mask bằng 0.

### 7.2. DQN target

Với mạng target:

\[
y_t=
r_{t+1}
+\gamma(1-terminated_t)
\max_{a'}Q_{\theta^-}(s_{t+1},a').
\]

Mạng target \(\theta^-\) được dùng để tạo target ổn định hơn. Cờ termination vẫn quyết định có bootstrap hay không.

Ví dụ mã giả:

~~~python
with torch.no_grad():
    bootstrap_mask = 1.0 - terminated.float()

    next_q = target_network(next_observation).max(
        dim=1
    ).values

    target = reward + gamma * bootstrap_mask * next_q
~~~

Ở đây:

- terminated là tensor boolean lưu theo từng transition.
- truncated vẫn được lưu để biết episode đã kết thúc và cần reset.
- next_observation phải là final observation nếu transition bị truncation.
- Không dùng reset observation làm next_observation cho transition trước.

### 7.3. Double DQN

Double DQN chọn hành động bằng online network và đánh giá hành động đó bằng target network:

\[
a^*=\arg\max_a Q_\theta(s',a)
\]

\[
y=r+\gamma(1-terminated)Q_{\theta^-}(s',a^*).
\]

Cờ termination được xử lý giống DQN thông thường. Truncation vẫn bootstrap từ final observation.

### 7.4. Replay buffer cần lưu gì?

Một transition nên lưu tối thiểu:

\[
(s_t,a_t,r_{t+1},s_{t+1},terminated,truncated).
\]

Nếu cần, lưu thêm episode ID, timestep hoặc metadata về final observation.

Lưu riêng hai cờ giúp:

- Tạo target đúng.
- Xác định ranh giới episode.
- Không lấy mẫu n-step xuyên qua reset.
- Phân tích tỷ lệ termination và truncation.
- Debug lỗi môi trường hoặc wrapper.

## 8. SARSA và các phương pháp TD khác

### 8.1. SARSA

SARSA dùng hành động tiếp theo được chọn theo chính sách:

\[
y_t=r_{t+1}+\gamma Q(s_{t+1},a_{t+1})
\]

với chuyển tiếp không terminal.

Khi có termination:

\[
y_t=r_{t+1}.
\]

Khi truncation:

\[
y_t=r_{t+1}+\gamma Q(s_{t+1}^{final},a_{t+1})
\]

nếu có thể xác định hành động tiếp theo theo chính sách tại final observation.

Nếu episode bị cắt để reset collector, không nên dùng hành động đầu episode mới làm \(a_{t+1}\) của transition trước.

### 8.2. Expected SARSA

Expected SARSA dùng kỳ vọng theo chính sách:

\[
y_t=
r_{t+1}
+\gamma\sum_a\pi(a|s_{t+1})Q(s_{t+1},a)
\]

với chuyển tiếp không terminal. Cờ termination vẫn tắt bootstrap; truncation vẫn giữ bootstrap từ final observation.

### 8.3. Một quy tắc chung

Với các phương pháp TD dựa trên bootstrap, hãy xác định:

1. MDP đã kết thúc thật chưa?
2. Trạng thái tiếp theo có hợp lệ và có thể đánh giá không?
3. Nếu episode dừng vì collector hoặc time limit, final observation nào thuộc transition vừa xảy ra?
4. Thuật toán có cần dừng truy hồi chuỗi ở ranh giới episode không?

Câu trả lời cho câu hỏi thứ nhất quyết định bootstrap mask. Ranh giới episode quyết định việc nối các transition trong rollout hoặc return nhiều bước.

## 9. N-step return và episode bị cắt

### 9.1. N-step target

N-step return dùng nhiều phần thưởng thực tế trước khi bootstrap:

\[
G_t^{(n)}
=
\sum_{k=0}^{n-1}\gamma^k r_{t+k+1}
+\gamma^n V(s_{t+n})
\]

nếu chưa gặp terminal trong đoạn đó.

Nếu terminal xuất hiện sau \(m\leq n\) bước, return dừng tại phần thưởng terminal:

\[
G_t=
\sum_{k=0}^{m-1}\gamma^k r_{t+k+1}.
\]

Không cộng bootstrap sau terminal.

### 9.2. Truncation trước khi đủ n bước

Giả sử collector bị truncation sau \(m<n\) bước. Nếu final observation hợp lệ và không có termination:

\[
G_t=
\sum_{k=0}^{m-1}\gamma^k r_{t+k+1}
+\gamma^m V(s_{t+m}^{final}).
\]

Số mũ phải là số bước thực tế đã đi qua, không phải n nếu đoạn bị cắt sớm.

Không được nối phần thưởng của episode mới vào n-step return của episode cũ. Việc reset tạo một trajectory khác.

### 9.3. Bảng xử lý

| Tình huống trong n-step segment | Phần thưởng | Bootstrap |
| --- | --- | --- |
| Đủ n bước, không terminal | n phần thưởng | Từ trạng thái sau n bước |
| Gặp termination sau m bước | m phần thưởng, gồm phần thưởng terminal | Không |
| Gặp truncation sau m bước | m phần thưởng trước ranh giới | Có, từ final observation với hệ số \(\gamma^m\) |
| Reset và bắt đầu episode mới | Không cộng phần thưởng episode mới vào return cũ | Không dùng reset observation cho transition cũ |

## 10. GAE trong PPO và actor-critic

### 10.1. TD residual

Generalized Advantage Estimation (GAE) dùng TD residual:

\[
\delta_t=
r_{t+1}+\gamma V(s_{t+1})-V(s_t)
\]

cho chuyển tiếp không terminal.

Khi có termination:

\[
\delta_t=
r_{t+1}-V(s_t).
\]

Có thể viết với bootstrap mask:

\[
\boxed{
\delta_t=
r_{t+1}
+\gamma(1-terminated_t)V(s_{t+1})
-V(s_t)
}
\]

Ở truncation, \(V(s_{t+1})\) phải là giá trị của final observation, nên TD residual vẫn bootstrap.

### 10.2. GAE recursion cần một mặt nạ khác

GAE được tính ngược:

\[
\hat A_t=
\delta_t+\gamma\lambda\hat A_{t+1}.
\]

Nhưng không được nối advantage qua ranh giới episode. Nếu episode kết thúc do termination hoặc truncation và môi trường reset, transition kế tiếp thuộc episode mới.

Đặt:

\[
m_t^{trace}
=
1-\mathbb{1}_{terminated_t\lor truncated_t}.
\]

Khi đó:

\[
\boxed{
\hat A_t=
\delta_t+\gamma\lambda m_t^{trace}\hat A_{t+1}
}
\]

Hai mặt nạ có mục đích khác nhau:

- Bootstrap mask: \(1-terminated\).
- Trace mask: \(1-(terminated\lor truncated)\).

Ở truncation, TD residual dùng giá trị final observation nhưng GAE recursion dừng tại ranh giới episode.

### 10.3. Ví dụ mã giả GAE

~~~python
bootstrap_mask = 1.0 - terminated.float()
trace_mask = 1.0 - (terminated | truncated).float()

delta = (
    reward
    + gamma * bootstrap_mask * next_value
    - value
)

advantage = (
    delta
    + gamma * gae_lambda * trace_mask * next_advantage
)
~~~

Trong đoạn mã này:

- next_value tại truncation phải được tính từ final observation.
- next_advantage không được lấy từ episode mới sau reset.
- terminated và truncated được lưu riêng.
- Nếu cả hai cờ cùng đúng, termination vẫn tắt bootstrap.

### 10.4. Ranh giới rollout khác ranh giới episode

PPO thường thu thập rollout có độ dài cố định. Hết rollout không nhất thiết có nghĩa episode đã kết thúc.

Nếu rollout buffer dừng giữa episode:

- Có thể bootstrap từ observation cuối rollout.
- Không reset môi trường chỉ vì buffer đầy.
- GAE recursion trong buffer dừng ở biên buffer vì không có advantage tiếp theo trong batch, nhưng value bootstrap vẫn được dùng.

Nếu episode kết thúc do truncation:

- Dùng final observation để tính next_value.
- Dừng trace tại ranh giới episode.
- Reset môi trường cho episode kế tiếp.

Cần phân biệt rollout boundary, episode boundary và MDP terminal boundary.

## 11. Time limit bên ngoài và nhiệm vụ hữu hạn thực sự

### 11.1. Time limit chỉ là giới hạn vận hành

Giả sử nhiệm vụ của robot là đi đến đích, không có deadline trong định nghĩa bài toán. Để tránh mô phỏng chạy mãi, wrapper dừng mỗi episode sau 200 bước.

Nếu robot chưa đến đích ở bước 200:

- MDP chưa terminal.
- Episode bị cắt bởi wrapper.
- Đây là truncation.
- Bootstrap từ final observation nếu trạng thái hợp lệ.

### 11.2. Deadline là một phần của nhiệm vụ

Một bài toán khác yêu cầu robot phải đến đích trong tối đa 200 bước. Nếu hết 200 bước mà chưa đến đích, nhiệm vụ được xem là thất bại.

Khi đó thời hạn là một phần của MDP hữu hạn. Để trạng thái thỏa tính Markov, cần đưa thời gian còn lại vào state:

\[
s_t'=(s_t, H-t)
\]

với H là horizon của nhiệm vụ.

Khi hết thời gian, nhiệm vụ thực sự kết thúc. Trạng thái cuối là terminal theo định nghĩa bài toán và không bootstrap sau deadline.

Nếu bỏ thời gian còn lại khỏi state, cùng một trạng thái vật lý có thể có giá trị khác nhau tùy còn 100 hay 1 bước. Khi đó biểu diễn state không còn đầy đủ để mô tả giá trị trong finite-horizon task.

### 11.3. Cách quyết định

Hãy hỏi:

- Nếu bỏ giới hạn của collector, môi trường có thể tiếp tục từ trạng thái cuối không?
- Việc hết thời gian có làm nhiệm vụ thất bại theo định nghĩa bài toán không?
- Agent có biết thời gian còn lại và thời gian có ảnh hưởng đến chiến lược không?
- Final observation có hợp lệ và có thể đánh giá giá trị tiếp tục không?

Nếu môi trường có thể tiếp tục và giới hạn chỉ do collector áp đặt, thường là truncation. Nếu deadline là một phần của mục tiêu và hết hạn kết thúc nhiệm vụ, đó là termination.

## 12. Final observation và autoreset

### 12.1. Vì sao final observation quan trọng?

Khi episode bị truncation, ta cần bootstrap từ trạng thái cuối trước khi reset:

\[
V(s_{final}).
\]

Observation đầu episode mới không phải trạng thái kế tiếp của transition cũ. Nếu dùng nhầm nó, target sẽ nối hai episode độc lập.

### 12.2. Vector environments

Vector environment chạy nhiều môi trường song song. Một số chế độ autoreset có thể reset môi trường ngay khi episode kết thúc.

Trong trường hợp đó, observation trả về cho slot vừa kết thúc có thể là observation đầu episode mới. Final observation của episode cũ được lưu riêng trong info theo quy ước của phiên bản Gymnasium hoặc wrapper đang dùng.

Khi lưu transition:

- Lấy final observation làm next observation của transition kết thúc bằng truncation.
- Giữ observation sau reset để bắt đầu episode mới.
- Không thay thế final observation bằng reset observation.
- Kiểm tra tên khóa và chế độ autoreset theo phiên bản API đang sử dụng.

### 12.3. Không phải truncation nào cũng bootstrap được

Bootstrap cần một trạng thái cuối hợp lệ. Nếu collector dừng vì lỗi simulator và không có final observation đáng tin cậy, không thể tự tạo một trạng thái giả để bootstrap.

Cần phân biệt:

- Truncation có final observation hợp lệ: bootstrap bình thường.
- Truncation nhưng thiếu final observation: ghi nhận dữ liệu không đầy đủ và xử lý theo chính sách rõ ràng.
- Lỗi dữ liệu hoặc simulator: loại transition hỏng hoặc xử lý riêng, không âm thầm coi reset observation là final state.

## 13. Lỗi thường gặp và hậu quả

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gộp terminated và truncated thành done rồi dùng làm bootstrap mask | Coi truncation là terminal, làm target thấp | Lưu hai cờ riêng; bootstrap chỉ bị tắt bởi termination |
| Bootstrap sau terminal | Gán giá trị tương lai cho trạng thái đã kết thúc | Đặt bootstrap mask bằng 0 |
| Bootstrap từ observation sau reset | Nối nhầm hai episode | Dùng final observation của episode trước |
| Không bootstrap khi TimeLimit wrapper cắt episode | Tạo time-limit bias | Bootstrap từ final observation |
| Nối n-step return qua reset | Trộn phần thưởng của hai episode | Dừng return ở episode boundary |
| Nối GAE trace qua truncation | Advantage của episode mới ảnh hưởng episode cũ | Dùng trace mask theo terminated OR truncated |
| Dùng một mask cho cả TD và GAE | Một trong hai phép tính bị sai | Tách bootstrap mask và trace mask |
| Coi mọi giới hạn thời gian là truncation | Có thể sai nếu deadline là mục tiêu thật | Xác định deadline có thuộc MDP không |
| Không đưa thời gian còn lại vào finite-horizon state | State không đủ Markov, giá trị bị trộn | Bổ sung remaining time |
| Không lưu final observation ở autoreset | Không thể bootstrap đúng transition bị cắt | Lấy final observation từ info theo API |
| Chỉ lưu done trong replay buffer | Mất thông tin để phân biệt hai nguyên nhân kết thúc | Lưu terminated và truncated riêng |
| Đánh giá episode length mà không xem nguyên nhân | Nhầm episode ngắn do terminal với episode bị cắt | Báo cáo riêng tỷ lệ termination và truncation |

## 14. Quy trình kiểm tra và triển khai

1. **Đọc định nghĩa nhiệm vụ:** xác định trạng thái terminal thật và điều kiện hoàn tất.
2. **Kiểm tra time limit:** xác định giới hạn do nhiệm vụ hay do wrapper/collector.
3. **Xác định state:** nếu nhiệm vụ hữu hạn, kiểm tra có cần thêm thời gian còn lại vào state không.
4. **Đọc API môi trường:** xác nhận cách nhận terminated, truncated và final observation.
5. **Lưu transition:** giữ riêng hai cờ và trạng thái cuối trước reset.
6. **Tạo bootstrap mask:** bằng 0 khi terminated, bằng 1 khi không terminated và final state hợp lệ.
7. **Tạo trace mask:** bằng 0 khi terminated hoặc truncated làm episode dừng.
8. **Cập nhật TD/Q-learning:** chỉ tắt bootstrap ở terminal.
9. **Cập nhật n-step:** dừng tại episode boundary và bootstrap từ final observation nếu bị truncation.
10. **Cập nhật GAE:** dùng bootstrap mask trong TD residual, trace mask trong truy hồi advantage.
11. **Kiểm tra autoreset:** không nhầm final observation với reset observation.
12. **Đánh giá:** so sánh target, return và hiệu suất khi xử lý termination/truncation đúng.
13. **Theo dõi:** báo cáo số episode terminal, số episode truncated và lý do cắt.

## 15. Bài tập tự luyện

### Bài 1 — Phân loại nguyên nhân kết thúc

Một agent điều khiển robot. Môi trường có các sự kiện:

1. Robot đến vị trí đích.
2. Robot va chạm và bị xác định là thất bại.
3. Wrapper dừng sau 300 bước dù robot vẫn có thể tiếp tục.
4. Bộ thu thập rollout kết thúc batch sau 128 bước, episode vẫn đang chạy.

Với từng sự kiện, hãy xác định:
- Có phải MDP termination không?
- Có phải episode/rollout boundary không?
- Có cần bootstrap không?

### Bài 2 — Tính TD target

Cho:

\[
r=3,\qquad \gamma=0.9,\qquad V(s')=8.
\]

Tính target trong hai trường hợp:
1. Transition là termination.
2. Transition là truncation và final observation hợp lệ.

Giải thích chênh lệch.

### Bài 3 — Hai mặt nạ trong GAE

Một transition có:
- terminated = False
- truncated = True
- reward = 2
- gamma = 0.9
- next_value = 10
- value = 4
- lambda = 0.95

Tính:
1. Bootstrap mask.
2. Trace mask.
3. TD residual.
4. Thành phần GAE kế tiếp có được cộng vào không?

### Bài 4 — Deadline hữu hạn

Một trò chơi yêu cầu agent đạt đích trong tối đa 50 bước. Nếu không đạt đích trước bước 50 thì nhiệm vụ thất bại.

1. Hết 50 bước là termination hay truncation theo định nghĩa nhiệm vụ?
2. Vì sao cần đưa số bước còn lại vào state?
3. Target giá trị có bootstrap sau khi hết hạn không?

### Bài 5 — Autoreset

Một vector environment tự động reset sau truncation. Observation trả về trong slot đó là trạng thái bắt đầu episode mới, còn final observation được lưu trong info.

1. Observation nào phải dùng để bootstrap transition cũ?
2. Observation nào được dùng để bắt đầu episode mới?
3. Hậu quả nếu dùng reset observation cho target TD là gì?

### Đáp án tự đối chiếu

**Bài 1:**

1. Đến đích: termination; episode kết thúc; không bootstrap.
2. Va chạm dẫn đến thất bại cuối cùng: termination; episode kết thúc; không bootstrap.
3. Wrapper giới hạn 300 bước nhưng nhiệm vụ chưa kết thúc: truncation; episode collector kết thúc; bootstrap từ final observation.
4. Batch rollout dừng giữa episode: đây là rollout boundary, không nhất thiết là episode end; bootstrap từ observation cuối batch nếu cần tính return, nhưng không reset môi trường chỉ vì batch đầy.

**Bài 2:**

Termination:

\[
y=3.
\]

Truncation:

\[
y=3+0.9\times8=10.2.
\]

Khác biệt là giá trị tiếp tục vẫn tồn tại ở trạng thái cuối khi episode chỉ bị cắt bởi giới hạn bên ngoài.

**Bài 3:**

\[
m^{boot}=1-0=1.
\]

\[
m^{trace}=1-(0\lor1)=0.
\]

\[
\delta=2+0.9\times10-4=7.
\]

Trace mask bằng 0 nên không cộng advantage của episode sau. TD residual vẫn bootstrap từ final observation.

**Bài 4:** Hết 50 bước là termination vì deadline là một phần của mục tiêu. Số bước còn lại phải nằm trong state để cùng trạng thái vật lý nhưng thời gian còn lại khác nhau có thể có giá trị khác nhau. Sau khi hết hạn, không bootstrap.

**Bài 5:** Dùng final observation trong info để bootstrap transition cũ. Dùng reset observation để bắt đầu episode mới. Nếu dùng reset observation, target TD sẽ gán giá trị của một episode độc lập vào transition trước, làm sai target.

## 16. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Episode** | Một lượt tương tác của agent với môi trường. |
| **Terminal state** | Trạng thái kết thúc theo định nghĩa MDP. |
| **Terminated** | Cờ cho biết MDP đã kết thúc. |
| **Truncated** | Cờ cho biết episode bị cắt bởi điều kiện bên ngoài. |
| **Bootstrap** | Dùng giá trị ước lượng ở trạng thái tiếp theo để tính target. |
| **Bootstrap mask** | Bằng 0 khi terminated; bằng 1 khi không terminal và final state hợp lệ. |
| **Trace mask** | Dừng truy hồi GAE khi episode kết thúc do terminated hoặc truncated. |
| **Final observation** | Quan sát cuối của episode cũ trước khi reset. |
| **Autoreset** | Vector environment tự reset slot sau khi episode kết thúc. |
| **Time-limit bias** | Sai lệch giá trị khi nhầm truncation do giới hạn thời gian thành termination. |
| **Finite-horizon MDP** | Nhiệm vụ có thời hạn thực sự; thời gian còn lại thường phải thuộc state. |
| **n-step return** | Tổng nhiều phần thưởng trước khi bootstrap hoặc dừng tại terminal. |
| **GAE** | Ước lượng advantage bằng TD residual và truy hồi có hệ số lambda. |
| **Rollout boundary** | Ranh giới batch thu thập dữ liệu; không nhất thiết là episode boundary. |

**Kết luận:** Termination cho biết MDP đã kết thúc nên target không bootstrap. Truncation cho biết episode bị cắt bởi giới hạn bên ngoài trong khi trạng thái cuối vẫn có thể tiếp tục, vì vậy cần bootstrap từ final observation. Trong TD và Q-learning, bootstrap mask chỉ phụ thuộc termination; trong GAE, trace mask phải dừng khi episode kết thúc do termination hoặc truncation. Cần lưu riêng hai cờ, xử lý final observation đúng khi autoreset và xác định rõ time limit là giới hạn vận hành hay deadline thực sự của nhiệm vụ.
