# Value function, action-value function và phương trình Bellman

## Mục tiêu học tập

Trong chương **Học tăng cường** của module **AI_MACHINE_LEARNING**, một tác tử học cách chọn hành động bằng cách tương tác với môi trường và nhận phần thưởng. Để đánh giá một trạng thái hoặc một hành động, ta cần xét phần thưởng hiện tại cùng những phần thưởng có thể nhận được trong tương lai. **Value function** và **action-value function** biểu diễn kỳ vọng return; **phương trình Bellman** mô tả quan hệ đệ quy giữa giá trị hiện tại và giá trị ở các trạng thái kế tiếp.

Sau bài học, bạn có thể:

1. Phân biệt reward, return, state value và action value.
2. Giải thích vai trò của policy, transition dynamics và discount factor trong việc xác định giá trị.
3. Định nghĩa state-value function \(V^\pi(s)\) và action-value function \(Q^\pi(s,a)\).
4. Viết Bellman expectation equations cho một policy cố định.
5. Viết Bellman optimality equations cho giá trị tối ưu.
6. Phân biệt phép lấy kỳ vọng theo policy với phép lấy max theo hành động.
7. Tính giá trị trong MDP hữu hạn và MDP có chuyển trạng thái ngẫu nhiên.
8. Hiểu Bellman operator, fixed point, contraction và Bellman residual.
9. Dùng iterative policy evaluation, policy improvement và value iteration.
10. Liên hệ value functions với Monte Carlo, TD learning và Q-learning.
11. Cài đặt các phép tính cơ bản bằng NumPy và kiểm tra kết quả.

**Ý tưởng cốt lõi:** \(V^\pi(s)\) trả lời “nếu bắt đầu ở trạng thái này và tiếp tục theo policy \(\pi\), tổng phần thưởng chiết khấu kỳ vọng là bao nhiêu?”. \(Q^\pi(s,a)\) trả lời “nếu bắt đầu ở trạng thái này, thực hiện hành động này trước, rồi tiếp tục theo policy \(\pi\), giá trị kỳ vọng là bao nhiêu?”. Bellman equation diễn đạt hai đại lượng đó bằng reward hiện tại và giá trị của tương lai.

## 1. Từ reward đến return

### 1.1. Reward là tín hiệu tức thời

Trong một Markov Decision Process (MDP), tại thời điểm \(t\):

- Tác tử quan sát trạng thái \(S_t\).
- Tác tử chọn hành động \(A_t\).
- Môi trường chuyển sang trạng thái \(S_{t+1}\).
- Tác tử nhận reward \(R_{t+1}\).

Reward là tín hiệu phản hồi tức thời do môi trường cung cấp. Nó có thể là số dương, số âm hoặc bằng 0.

Ví dụ trong bài toán điều khiển robot:

- Tiến gần mục tiêu: reward dương.
- Va chạm: reward âm lớn.
- Mỗi bước di chuyển: reward âm nhỏ để khuyến khích đường đi ngắn.
- Hoàn thành nhiệm vụ: reward dương.

Reward không nhất thiết phản ánh toàn bộ chất lượng của một hành động nếu chỉ nhìn tại một thời điểm. Một hành động có thể nhận reward thấp ngay lúc đầu nhưng đưa tác tử đến một trạng thái có cơ hội nhận nhiều reward về sau.

### 1.2. Return là tổng reward trong tương lai

Return là tổng reward mà tác tử nhận từ thời điểm hiện tại trở đi. Với discount factor \(\gamma\):

\[
G_t=R_{t+1}+\gamma R_{t+2}+\gamma^2R_{t+3}+\cdots.
\]

Nếu episode kết thúc tại thời điểm \(T\), return là:

\[
G_t=\sum_{k=0}^{T-t-1}\gamma^kR_{t+k+1}.
\]

Trong đó:

- \(R_{t+1}\) là reward ngay sau hành động hiện tại.
- \(0\le\gamma\le1\) là discount factor.
- Reward ở tương lai xa được nhân với lũy thừa cao hơn của \(\gamma\).

### 1.3. Vì sao cần discount factor?

Discount factor biểu diễn mức độ coi trọng reward tương lai và giúp tổng return hữu hạn trong nhiều MDP continuing.

- \(\gamma=0\): chỉ quan tâm reward ngay bước kế tiếp.
- \(\gamma\) gần 1: coi trọng reward dài hạn hơn.
- \(\gamma=1\): không chiết khấu reward; thường phù hợp với episodic task có điều kiện kết thúc thích hợp hoặc return hữu hạn.

Với một MDP continuing có reward dương trung bình và không có cơ chế kết thúc, chọn \(\gamma=1\) có thể làm return vô hạn. Vì vậy, không thể tùy ý bỏ discounting trong mọi bài toán.

### 1.4. Ví dụ tính return

Một tác tử nhận reward lần lượt là 2, 3 và 5. Với \(\gamma=0.9\):

\[
G_0=2+0.9(3)+0.9^2(5)=8.75.
\]

Reward đầu tiên được tính đầy đủ; reward thứ hai được nhân 0,9; reward thứ ba được nhân 0,81.

### 1.5. Reward tức thời khác return

Một hành động có reward tức thời bằng 1 vẫn có thể có action value thấp nếu nó dẫn đến trạng thái xấu. Ngược lại, một hành động có reward tức thời bằng -1 có thể có action value cao nếu nó mở ra con đường đạt reward lớn về sau.

Đây là lý do học tăng cường đánh giá hành động bằng return kỳ vọng, không chỉ bằng reward của bước hiện tại.

## 2. MDP và policy

### 2.1. Thành phần của MDP

Một MDP thường được mô tả bằng bộ:

\[
(\mathcal S,\mathcal A,P,R,\gamma).
\]

Trong đó:

- \(\mathcal S\): tập trạng thái.
- \(\mathcal A\): tập hành động.
- \(P(s'\mid s,a)\): xác suất chuyển từ \(s\) sang \(s'\) khi thực hiện \(a\).
- \(R(s,a,s')\): reward nhận được khi chuyển từ \(s\) sang \(s'\).
- \(\gamma\): discount factor.

Nếu reward ngẫu nhiên độc lập có điều kiện theo transition, có thể mô tả trực tiếp phân phối:

\[
p(s',r\mid s,a).
\]

Cách viết này thuận tiện khi một cặp trạng thái-hành động có nhiều reward hoặc kết quả chuyển tiếp có thể xảy ra.

### 2.2. Policy là quy tắc chọn hành động

Policy \(\pi\) quy định cách tác tử chọn hành động:

\[
\pi(a\mid s)=P(A_t=a\mid S_t=s).
\]

Policy có thể:

- **Deterministic:** mỗi trạng thái chọn một hành động xác định.
- **Stochastic:** mỗi trạng thái có phân phối xác suất trên nhiều hành động.

Ví dụ, ở trạng thái \(s\), policy có thể chọn đi trái với xác suất 0,7 và đi phải với xác suất 0,3.

### 2.3. Value phụ thuộc policy

Cùng một trạng thái có thể có giá trị khác nhau dưới hai policy khác nhau.

Ví dụ, trong một mê cung, trạng thái gần đích có thể có giá trị cao nếu policy biết đi đúng hướng. Nếu policy thường xuyên chọn hành động sai, cùng trạng thái đó có thể có giá trị thấp hơn.

Do đó, state value cần ghi rõ policy đang được đánh giá: \(V^\pi(s)\).

### 2.4. Hai câu hỏi khác nhau

- **Policy evaluation:** nếu tiếp tục làm theo policy hiện tại, trạng thái/hành động có giá trị bao nhiêu?
- **Control / optimization:** có thể chọn policy nào để tối đa hóa return?

Bellman expectation equations trả lời câu hỏi thứ nhất. Bellman optimality equations biểu diễn câu hỏi thứ hai.

## 3. State-value function

### 3.1. Định nghĩa

State-value function của policy \(\pi\) là return kỳ vọng khi bắt đầu ở trạng thái \(s\) và sau đó tuân theo policy \(\pi\):

\[
V^\pi(s)=\mathbb E_\pi[G_t\mid S_t=s].
\]

Kỳ vọng được lấy theo:

- Hành động do policy chọn.
- Kết quả chuyển trạng thái của môi trường.
- Reward nhận được trong tương lai.

Nếu một trạng thái thường dẫn đến reward lớn và policy biết khai thác cơ hội đó, giá trị của trạng thái có thể cao.

### 3.2. Diễn giải

\(V^\pi(s)\) không phải reward tức thời của trạng thái. Nó là kỳ vọng tổng reward chiết khấu trong tương lai khi tuân theo policy.

Ví dụ:

- Trạng thái A có reward ngay lập tức bằng 0 nhưng dẫn đến một khu vực nhiều phần thưởng.
- Trạng thái B có reward ngay lập tức bằng 3 nhưng sau đó episode kết thúc.

Nếu \(\gamma\) và cấu trúc môi trường phù hợp, A có thể có value cao hơn B.

### 3.3. Terminal state

Terminal state là trạng thái kết thúc episode. Sau khi episode kết thúc, không còn reward tương lai trong episode đó. Theo quy ước episodic:

\[
V^\pi(s_{\mathrm{terminal}})=0.
\]

Reward của transition đi vào terminal state vẫn được tính. Chỉ phần bootstrap sau terminal mới bằng 0.

Cần phân biệt terminal state với trạng thái bị timeout hoặc trạng thái mà dữ liệu bị cắt do giới hạn ghi nhận. Trong trường hợp bị cắt nhưng MDP vẫn tiếp tục, có thể cần bootstrap từ value của trạng thái cuối thay vì đặt value bằng 0.

### 3.4. State value trong policy deterministic và stochastic

Với policy deterministic \(\pi(s)\), giá trị là kỳ vọng khi luôn chọn hành động \(\pi(s)\) ở trạng thái đó.

Với policy stochastic, giá trị còn lấy trung bình theo xác suất chọn hành động:

\[
V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a).
\]

Công thức này sẽ được xây dựng rõ hơn sau khi định nghĩa action-value function.

## 4. Action-value function

### 4.1. Định nghĩa

Action-value function của policy \(\pi\) là return kỳ vọng khi bắt đầu ở trạng thái \(s\), thực hiện hành động \(a\) trước, rồi từ bước tiếp theo tuân theo policy \(\pi\):

\[
Q^\pi(s,a)=
\mathbb E_\pi[G_t\mid S_t=s,A_t=a].
\]

\(Q^\pi(s,a)\) đánh giá một cặp trạng thái-hành động.

### 4.2. Khác biệt giữa V và Q

| Đại lượng | Đánh giá | Câu hỏi |
| --- | --- | --- |
| \(V^\pi(s)\) | Trạng thái dưới policy \(\pi\) | Bắt đầu ở trạng thái này rồi làm theo policy thì tốt đến đâu? |
| \(Q^\pi(s,a)\) | Hành động cụ thể tại trạng thái dưới policy \(\pi\) | Nếu chọn hành động này trước rồi làm theo policy thì tốt đến đâu? |

Một trạng thái có thể có value cao nhưng một hành động cụ thể tại trạng thái đó có Q thấp. Ví dụ, trạng thái có nhiều lựa chọn tốt nhưng tác tử lại chọn một hành động dẫn đến kết quả xấu.

### 4.3. Quan hệ giữa V và Q

Với policy stochastic:

\[
V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a).
\]

Với policy deterministic:

\[
V^\pi(s)=Q^\pi(s,\pi(s)).
\]

State value là trung bình action value theo cách policy chọn hành động.

### 4.4. Ví dụ

Tại trạng thái \(s\), policy chọn:
- Hành động trái với xác suất 0,75, có \(Q^\pi(s,\text{trái})=8\).
- Hành động phải với xác suất 0,25, có \(Q^\pi(s,\text{phải})=4\).

Khi đó:

\[
V^\pi(s)=0.75(8)+0.25(4)=7.
\]

Giá trị trạng thái là trung bình có trọng số theo policy, không phải giá trị lớn nhất trong các hành động.

## 5. Bellman expectation equation cho state value

### 5.1. Phân rã return

Return có thể tách thành reward bước kế tiếp và phần return sau đó:

\[
G_t=R_{t+1}+\gamma G_{t+1}.
\]

Lấy kỳ vọng khi bắt đầu ở trạng thái \(s\) và tuân theo policy \(\pi\):

\[
V^\pi(s)
=
\mathbb E_\pi[R_{t+1}+\gamma G_{t+1}\mid S_t=s].
\]

Sau transition, kỳ vọng của return còn lại chính là state value tại trạng thái kế tiếp. Vì vậy:

\[
V^\pi(s)
=
\mathbb E_\pi[R_{t+1}+\gamma V^\pi(S_{t+1})\mid S_t=s].
\]

Đây là dạng Bellman expectation equation cho state value.

### 5.2. Viết theo xác suất chuyển và reward

Với MDP có phân phối transition-reward:

\[
V^\pi(s)=
\sum_a\pi(a\mid s)
\sum_{s',r}
p(s',r\mid s,a)
\left[r+\gamma V^\pi(s')\right].
\]

Công thức có hai phép lấy trung bình:

1. Trung bình theo hành động mà policy chọn.
2. Trung bình theo kết quả ngẫu nhiên của môi trường.

Nếu transition kết thúc episode, đặt phần continuation value bằng 0 cho kết quả terminal đó.

### 5.3. Trường hợp reward kỳ vọng theo transition

Nếu dùng \(P(s'\mid s,a)\) và reward kỳ vọng \(R(s,a,s')\):

\[
V^\pi(s)=
\sum_a\pi(a\mid s)
\sum_{s'}P(s'\mid s,a)
\left[R(s,a,s')+\gamma V^\pi(s')\right].
\]

Hai cách viết tương đương khi reward được xử lý nhất quán với transition.

### 5.4. Trực giác Bellman

Value của trạng thái hiện tại bằng:

- Reward kỳ vọng nhận ngay.
- Cộng discount factor nhân với value kỳ vọng của trạng thái tiếp theo.

Bellman equation là một quan hệ đệ quy. Nó không nói rằng ta chỉ nhìn một bước rồi bỏ qua tương lai; value của trạng thái tiếp theo đã tóm tắt toàn bộ tương lai sau đó.

## 6. Bellman expectation equation cho action value

### 6.1. Phân rã Q

Sau khi bắt đầu ở \((s,a)\), môi trường tạo reward và trạng thái kế tiếp. Từ trạng thái kế tiếp, policy \(\pi\) chọn hành động tiếp theo.

Do đó:

\[
Q^\pi(s,a)
=
\mathbb E_\pi[
R_{t+1}+\gamma Q^\pi(S_{t+1},A_{t+1})
\mid S_t=s,A_t=a
].
\]

### 6.2. Viết theo transition và policy

\[
Q^\pi(s,a)=
\sum_{s',r}p(s',r\mid s,a)
\left[
r+\gamma\sum_{a'}\pi(a'\mid s')Q^\pi(s',a')
\right].
\]

Công thức này dùng action value ở trạng thái kế tiếp, sau đó lấy kỳ vọng theo hành động tiếp theo mà policy chọn.

### 6.3. Quan hệ giữa Q và V

Có thể viết Bellman expectation equation cho Q bằng state value:

\[
Q^\pi(s,a)=
\sum_{s',r}p(s',r\mid s,a)
[r+\gamma V^\pi(s')].
\]

Vì:

\[
V^\pi(s')=\sum_{a'}\pi(a'\mid s')Q^\pi(s',a').
\]

Hai cách viết tương đương.

### 6.4. Vì sao Q hữu ích cho control?

Nếu đã có Q cho mọi hành động tại trạng thái \(s\), tác tử có thể so sánh các hành động trực tiếp. Một policy greedy theo Q chọn:

\[
\pi(s)\in\arg\max_a Q(s,a).
\]

Q-learning có thể học action value mà không cần biết transition model đầy đủ. Tuy nhiên, việc có Q chính xác dưới một policy chưa tự động có nghĩa policy đó tối ưu; cần đánh giá hoặc cải thiện policy.

## 7. Bellman optimality equations

### 7.1. Value tối ưu

State-value function tối ưu là giá trị lớn nhất có thể đạt được khi chọn policy tốt nhất:

\[
V^*(s)=\max_\pi V^\pi(s).
\]

Tương tự, action-value function tối ưu:

\[
Q^*(s,a)=\max_\pi Q^\pi(s,a),
\]

với ý nghĩa hành động đầu tiên được cố định là \(a\), sau đó policy tốt nhất được dùng ở các bước tiếp theo.

### 7.2. Bellman optimality equation cho V

\[
V^*(s)=
\max_a
\sum_{s',r}p(s',r\mid s,a)
\left[r+\gamma V^*(s')\right].
\]

Khác với Bellman expectation equation, phép lấy trung bình theo policy được thay bằng phép chọn hành động tốt nhất.

### 7.3. Bellman optimality equation cho Q

\[
Q^*(s,a)=
\sum_{s',r}p(s',r\mid s,a)
\left[r+\gamma\max_{a'}Q^*(s',a')\right].
\]

Hành động hiện tại \(a\) được cố định. Sau khi đến trạng thái tiếp theo, giá trị tương lai được lấy theo hành động tốt nhất tại trạng thái đó.

### 7.4. Quan hệ giữa V tối ưu và Q tối ưu

\[
V^*(s)=\max_a Q^*(s,a).
\]

Một policy greedy theo \(Q^*\) là policy tối ưu:

\[
\pi^*(s)\in\arg\max_a Q^*(s,a).
\]

Nếu có nhiều hành động cùng đạt max, có thể chọn bất kỳ hành động tối ưu nào hoặc phân phối xác suất trên các hành động đồng hạng.

### 7.5. Expectation và optimality khác nhau

| Thành phần | Bellman expectation | Bellman optimality |
| --- | --- | --- |
| Mục tiêu | Đánh giá một policy đã cho | Tìm giá trị tối ưu |
| Hành động | Lấy trung bình theo \(\pi(a\mid s)\) | Lấy max theo hành động |
| State equation | \(V^\pi\) | \(V^*\) |
| Action equation | \(Q^\pi\) | \(Q^*\) |
| Thuật toán liên quan | Policy evaluation | Value iteration, optimal control |

Không thay phép tổng có trọng số theo policy bằng phép max nếu đang đánh giá một policy stochastic cụ thể. Đó là hai bài toán khác nhau.

## 8. Bellman operator và fixed point

### 8.1. Bellman expectation operator

Với một policy cố định, định nghĩa toán tử:

\[
(\mathcal T^\pi V)(s)
=
\sum_a\pi(a\mid s)
\sum_{s',r}p(s',r\mid s,a)
[r+\gamma V(s')].
\]

Bellman expectation equation có thể viết:

\[
V^\pi=\mathcal T^\pi V^\pi.
\]

Nghĩa là \(V^\pi\) là fixed point của toán tử \(\mathcal T^\pi\).

### 8.2. Bellman optimality operator

Định nghĩa:

\[
(\mathcal T^*V)(s)
=
\max_a\sum_{s',r}p(s',r\mid s,a)
[r+\gamma V(s')].
\]

Value tối ưu thỏa:

\[
V^*=\mathcal T^*V^*.
\]

### 8.3. Vì sao fixed point quan trọng?

Bellman equation không chỉ là một công thức để tính một bước. Nó xác định một hệ phương trình mà value function phải thỏa.

Nếu biết transition model, có thể giải hệ này bằng phương pháp trực tiếp trong một số MDP nhỏ, hoặc lặp Bellman operator để tiến gần fixed point.

### 8.4. Contraction với discount factor nhỏ hơn 1

Với MDP hữu hạn và \(0\le\gamma<1\), Bellman expectation operator và Bellman optimality operator là contraction theo supremum norm:

\[
\|\mathcal TV-\mathcal TW\|_\infty
\le
\gamma\|V-W\|_\infty.
\]

Hệ quả:
- Có fixed point duy nhất cho mỗi operator trong setting discounted hữu hạn.
- Lặp operator từ một vector value ban đầu hội tụ đến fixed point.
- Sai khác ban đầu được co lại qua các vòng lặp.

Khi \(\gamma=1\), không còn bảo đảm contraction tổng quát này. Với episodic MDP có proper termination, vẫn có thể có điều kiện hội tụ khác; cần xét cấu trúc cụ thể.

### 8.5. Bellman residual

Với một ước lượng \(\hat V\), Bellman residual là độ lệch khỏi phương trình Bellman:

\[
\delta(s)=(\mathcal T\hat V)(s)-\hat V(s).
\]

Nếu residual bằng 0 ở mọi trạng thái, \(\hat V\) là fixed point của operator tương ứng. Residual nhỏ cho biết mức tự nhất quán theo Bellman, nhưng không thay thế việc kiểm tra mô hình, dữ liệu hoặc chất lượng policy.

## 9. Policy evaluation: tính V cho policy cố định

### 9.1. Phương trình tuyến tính

Với MDP hữu hạn, policy cố định và reward kỳ vọng, có thể viết:

\[
V^\pi=r^\pi+\gamma P^\pi V^\pi.
\]

Trong đó:
- \(P^\pi\) là ma trận chuyển trạng thái dưới policy.
- \(r^\pi\) là vector reward kỳ vọng dưới policy.

Sắp xếp:

\[
(I-\gamma P^\pi)V^\pi=r^\pi.
\]

Với \(\gamma<1\), nghiệm có thể được tính bằng giải hệ tuyến tính:

\[
V^\pi=(I-\gamma P^\pi)^{-1}r^\pi.
\]

Trong thực tế nên dùng linear solver thay vì tính nghịch đảo ma trận tường minh.

### 9.2. Iterative policy evaluation

Một cách khác là lặp:

\[
V_{k+1}(s)=
\sum_a\pi(a\mid s)
\sum_{s',r}p(s',r\mid s,a)
[r+\gamma V_k(s')].
\]

Bắt đầu với \(V_0\) bất kỳ, ví dụ toàn số 0, rồi cập nhật cho đến khi thay đổi nhỏ.

### 9.3. Synchronous và in-place updates

- **Synchronous update:** mọi trạng thái ở vòng mới dùng value của vòng trước.
- **In-place update:** cập nhật lần lượt và có thể dùng ngay giá trị vừa cập nhật của trạng thái khác.

Cả hai có thể hội tụ trong setting phù hợp, nhưng thứ tự cập nhật và tốc độ có thể khác nhau. Khi minh họa thuật toán, cần nói rõ đang dùng cách nào.

### 9.4. Khi nào policy evaluation hữu ích?

- So sánh hai policy điều khiển.
- Đo hiệu quả của policy hiện tại.
- Tính giá trị trước bước policy improvement.
- Kiểm tra một policy đã đạt mức hiệu quả yêu cầu chưa.

Policy evaluation không tự thay đổi hành động mà policy chọn.

## 10. Policy improvement và generalized policy iteration

### 10.1. Policy improvement

Sau khi ước lượng \(V^\pi\), có thể cải thiện policy bằng cách chọn hành động có expected one-step return lớn nhất:

\[
\pi'(s)\in
\arg\max_a
\sum_{s',r}p(s',r\mid s,a)
[r+\gamma V^\pi(s')].
\]

Đây là policy greedy theo value của policy hiện tại.

### 10.2. Policy improvement theorem

Trong setting MDP discounted thích hợp, policy greedy được tạo từ \(V^\pi\) không kém hơn policy \(\pi\) về value ở mọi trạng thái. Nếu có cải thiện thực sự ở ít nhất một trạng thái có liên quan, policy mới có thể tốt hơn.

### 10.3. Policy iteration

Policy iteration lặp:

1. Khởi tạo policy.
2. Policy evaluation: tính \(V^\pi\).
3. Policy improvement: tạo policy greedy mới.
4. Nếu policy không đổi, dừng; nếu còn đổi, quay lại bước 2.

Với MDP hữu hạn và các điều kiện chuẩn, policy iteration hội tụ đến policy tối ưu sau hữu hạn lần cải thiện policy.

### 10.4. Generalized policy iteration

Trong thực tế, không cần evaluation phải hội tụ hoàn toàn trước mỗi lần cải thiện policy. Có thể:
- Cập nhật value một số vòng.
- Cải thiện policy.
- Tiếp tục cập nhật value.
- Lặp hai quá trình tương tác.

Sự tương tác giữa policy evaluation và policy improvement được gọi là generalized policy iteration.

## 11. Value iteration

### 11.1. Ý tưởng

Value iteration kết hợp evaluation và improvement trong một cập nhật Bellman optimality:

\[
V_{k+1}(s)=
\max_a\sum_{s',r}p(s',r\mid s,a)
[r+\gamma V_k(s')].
\]

Mỗi vòng:
- Ước lượng value một bước dựa trên value hiện tại.
- Chọn hành động có kết quả tốt nhất.
- Cập nhật value mới.

### 11.2. Dừng theo sai số

Có thể dừng khi:

\[
\max_s|V_{k+1}(s)-V_k(s)|<\varepsilon.
\]

Với \(\gamma<1\), đây là cách thực hành phổ biến để xác định value đã ổn định đủ theo tolerance.

### 11.3. Trích xuất policy

Sau khi value hội tụ, policy greedy là:

\[
\pi^*(s)\in
\arg\max_a\sum_{s',r}p(s',r\mid s,a)
[r+\gamma V^*(s')].
\]

Nếu chỉ cần một hành động tốt nhất, không cần lưu riêng một Q table; có thể tính lại các action values từ V.

### 11.4. Value iteration và policy iteration

| Tiêu chí | Policy iteration | Value iteration |
| --- | --- | --- |
| Evaluation | Thường đánh giá policy tương đối kỹ | Chỉ cập nhật value một bước mỗi vòng |
| Improvement | Sau evaluation | Kết hợp trong phép max |
| Vòng lặp | Có thể ít vòng policy nhưng evaluation tốn hơn | Có thể nhiều vòng value nhưng mỗi vòng đơn giản |
| Kết quả | Policy và value | Value tối ưu, sau đó trích policy |
| Phù hợp | MDP nhỏ/vừa có thể evaluation tốt | Khi muốn cập nhật trực tiếp Bellman optimality |

Không có thuật toán nào luôn nhanh hơn. Chi phí phụ thuộc số trạng thái, số hành động, cấu trúc transition, độ chính xác yêu cầu và cách triển khai.

## 12. Finite-horizon và continuing tasks

### 12.1. Finite-horizon

Nếu bài toán có số bước còn lại hữu hạn, value phụ thuộc cả trạng thái và thời gian còn lại:

\[
V_t^\pi(s).
\]

Bellman recursion:

\[
V_t^\pi(s)=
\sum_a\pi_t(a\mid s)
\sum_{s',r}p(s',r\mid s,a)
[r+V_{t+1}^\pi(s')].
\]

Ở đây có thể không cần discount factor nếu mục tiêu là tổng reward đến hết horizon; nếu có discounting, nhân continuation term với \(\gamma\).

Terminal boundary:

\[
V_T^\pi(s)=0
\]

nếu không còn reward sau bước cuối theo quy ước target.

Policy tối ưu có thể thay đổi theo thời gian còn lại, ngay cả khi trạng thái vật lý giống nhau.

### 12.2. Continuing tasks

Continuing task không có terminal state tự nhiên. Discounted return với \(\gamma<1\) giúp tổng return hữu hạn khi reward bị chặn.

Một số bài toán dùng average reward thay vì discounted return. Khi đó, Bellman equation và định nghĩa value thường dùng differential value và average reward rate; không áp dụng nguyên xi mọi công thức discounted trong setting đó.

### 12.3. Episodic không đồng nghĩa luôn discount bằng 1

Episodic task có điểm kết thúc, nhưng vẫn có thể chọn \(\gamma<1\) để ưu tiên reward gần hơn. Ngược lại, \(\gamma=1\) chỉ phù hợp khi return kỳ vọng hữu hạn và các điều kiện kết thúc thích hợp được thỏa.

## 13. Advantage function

### 13.1. Định nghĩa

Advantage function đo một hành động tốt hơn hay kém hơn mức trung bình của policy tại trạng thái đó bao nhiêu:

\[
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s).
\]

- \(A^\pi(s,a)>0\): hành động có value cao hơn mức trung bình theo policy.
- \(A^\pi(s,a)<0\): hành động có value thấp hơn mức trung bình.
- \(A^\pi(s,a)=0\): hành động bằng mức trung bình.

### 13.2. Kỳ vọng advantage dưới policy

\[
\sum_a\pi(a\mid s)A^\pi(s,a)=0.
\]

Điều này xuất phát từ \(V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a)\).

### 13.3. Vai trò trong policy gradient

Advantage thường được dùng làm tín hiệu đánh giá hành động trong policy gradient. Thay vì nhân gradient với return thô, có thể dùng advantage để giảm variance bằng cách trừ baseline state value.

Trong policy gradient, baseline chỉ cần không phụ thuộc vào hành động được lấy mẫu tại trạng thái đó để giữ tính không chệch của gradient theo các điều kiện chuẩn. State value là một baseline thường dùng.

## 14. Từ Bellman equation đến TD learning

### 14.1. Bellman target

Nếu biết model, Bellman equation lấy kỳ vọng trên mọi kết quả chuyển tiếp. Nếu chỉ có một transition mẫu \((s,a,r,s')\), ta có thể tạo một target mẫu:

\[
Y_t=r+\gamma V(s').
\]

Với terminal transition, đặt continuation term bằng 0.

### 14.2. Temporal-difference error

TD error cho state value:

\[
\delta_t=r+\gamma V(S_{t+1})-V(S_t).
\]

Một cập nhật TD(0):

\[
V(S_t)\leftarrow V(S_t)+\alpha\delta_t.
\]

TD learning dùng transition mẫu để cập nhật value mà không cần biết đầy đủ xác suất chuyển của môi trường.

### 14.3. Q-learning

Q-learning cập nhật action value theo target greedy:

\[
Q(S_t,A_t)\leftarrow Q(S_t,A_t)
+\alpha[
R_{t+1}
+\gamma\max_{a'}Q(S_{t+1},a')
-Q(S_t,A_t)
].
\]

Đây là cập nhật mẫu hướng tới Bellman optimality equation cho Q. Q-learning là off-policy: hành động được dùng để thu thập dữ liệu có thể khác hành động greedy được dùng trong target.

### 14.4. SARSA

SARSA dùng hành động tiếp theo thực sự được chọn theo policy:

\[
Q(S_t,A_t)\leftarrow Q(S_t,A_t)
+\alpha[
R_{t+1}+\gamma Q(S_{t+1},A_{t+1})
-Q(S_t,A_t)
].
\]

Target này tương ứng với policy đang hành động, nên SARSA là phương pháp on-policy trong setting thông thường.

### 14.5. Model-based và model-free

- Model-based planning có thể dùng \(P\) và \(R\) để tính Bellman expectation/optimality trực tiếp.
- Model-free learning ước lượng value từ dữ liệu tương tác mà không cần biết đầy đủ \(P\) và \(R\).

Cả hai đều dựa trên cùng quan hệ reward hiện tại cộng value tương lai.

## 15. Ví dụ tính tay: một MDP nhỏ

Xét ba trạng thái:

- A: trạng thái bắt đầu.
- B: trạng thái trung gian.
- T: terminal.

Tại A có hai hành động:

- **safe:** nhận reward 2 và kết thúc ở T.
- **explore:** với xác suất 0,7 nhận reward 0 và đến B; với xác suất 0,3 nhận reward 1 và đến T.

Tại B có hai hành động:

- **finish:** nhận reward 5 và đến T.
- **wait:** nhận reward 0,4 và ở lại B.

Chọn \(\gamma=0.9\), và \(V(T)=0\).

### 15.1. Giá trị ở trạng thái B

Nếu chọn finish:

\[
Q(B,\text{finish})=5+0.9(0)=5.
\]

Nếu chọn wait và giả sử tiếp tục wait:

\[
V(B)=0.4+0.9V(B).
\]

Giải phương trình:

\[
0.1V(B)=0.4
\quad\Rightarrow\quad
V(B)=4.
\]

Vì 5 lớn hơn 4, hành động tối ưu tại B là finish và:

\[
V^*(B)=5.
\]

### 15.2. Giá trị hành động explore tại A

\[
Q(A,\text{explore})
=
0.7[0+0.9V^*(B)]
+
0.3[1+0.9V^*(T)].
\]

Thay \(V^*(B)=5\) và \(V^*(T)=0\):

\[
Q(A,\text{explore})=0.7(4.5)+0.3(1)=3.45.
\]

### 15.3. So sánh với safe

\[
Q(A,\text{safe})=2.
\]

Do \(3.45>2\), hành động tối ưu tại A là explore:

\[
V^*(A)=3.45.
\]

Ví dụ cho thấy hành động explore có reward tức thời kỳ vọng chỉ 0,3 nhưng có Q cao hơn vì nó có cơ hội dẫn đến trạng thái B có giá trị lớn.

## 16. Cài đặt MDP và value iteration bằng NumPy

Ta biểu diễn mỗi kết quả transition bằng bộ gồm xác suất, trạng thái kế tiếp, reward và cờ terminal. MDP có các trạng thái A, B, T như ví dụ tính tay.

### 16.1. Khai báo transition model

~~~python
import numpy as np

TERMINAL = "T"

mdp = {
    "A": {
        "safe": [
            (1.0, TERMINAL, 2.0, True),
        ],
        "explore": [
            (0.7, "B", 0.0, False),
            (0.3, TERMINAL, 1.0, True),
        ],
    },
    "B": {
        "finish": [
            (1.0, TERMINAL, 5.0, True),
        ],
        "wait": [
            (1.0, "B", 0.4, False),
        ],
    },
    "T": {},
}

states = ["A", "B", "T"]
gamma = 0.9
~~~

Mỗi transition có dạng:

- Xác suất kết quả.
- Trạng thái kế tiếp.
- Reward nhận được.
- Kết quả có kết thúc episode hay không.

Cờ terminal giúp phân biệt một transition đi vào terminal với một transition quay về trạng thái không terminal. Khi terminal là trạng thái kết thúc thật, continuation value bằng 0.

### 16.2. Hàm tính action value từ V

~~~python
def q_from_v(mdp, state, action, values, gamma):
    total = 0.0

    for probability, next_state, reward, done in mdp[state][action]:
        continuation = 0.0 if done else values[next_state]
        total += probability * (
            reward + gamma * continuation
        )

    return total
~~~

Hàm tính tổng kỳ vọng trên các kết quả transition của một hành động. Nó dùng value của trạng thái kế tiếp nếu transition chưa terminal.

### 16.3. Value iteration

~~~python
def value_iteration(mdp, states, gamma=0.9, tolerance=1e-10, max_iter=10000):
    values = {state: 0.0 for state in states}

    for iteration in range(max_iter):
        new_values = values.copy()
        delta = 0.0

        for state in states:
            actions = mdp[state]

            if not actions:
                new_values[state] = 0.0
                continue

            action_values = [
                q_from_v(mdp, state, action, values, gamma)
                for action in actions
            ]

            new_values[state] = max(action_values)
            delta = max(
                delta,
                abs(new_values[state] - values[state]),
            )

        values = new_values

        if delta < tolerance:
            return values, iteration + 1

    return values, max_iter


optimal_values, n_iterations = value_iteration(
    mdp,
    states,
    gamma=gamma,
)

print("Optimal values:", optimal_values)
print("Iterations:", n_iterations)
~~~

Cập nhật trong ví dụ là synchronous: mọi trạng thái ở vòng mới dùng dictionary value của vòng trước. Terminal state luôn được đặt value bằng 0.

### 16.4. Trích xuất greedy policy và Q values

~~~python
def extract_greedy_policy(mdp, states, values, gamma):
    policy = {}
    q_table = {}

    for state in states:
        actions = mdp[state]

        if not actions:
            continue

        q_table[state] = {}

        for action in actions:
            q_table[state][action] = q_from_v(
                mdp,
                state,
                action,
                values,
                gamma,
            )

        policy[state] = max(
            q_table[state],
            key=q_table[state].get,
        )

    return policy, q_table


optimal_policy, optimal_q = extract_greedy_policy(
    mdp,
    states,
    optimal_values,
    gamma,
)

print("Optimal policy:", optimal_policy)
print("Optimal Q values:", optimal_q)
~~~

Kết quả kỳ vọng gần:

- \(V^*(B)=5\).
- \(V^*(A)=3.45\).
- Policy tại A chọn explore.
- Policy tại B chọn finish.

Thứ tự từ điển có thể quyết định hành động được trả về nếu hai hành động đồng hạng. Trong bài toán có tie, nên định nghĩa rõ cách xử lý thay vì phụ thuộc thứ tự dictionary.

## 17. Cài đặt iterative policy evaluation

Để đánh giá một policy cố định, thay phép max bằng kỳ vọng theo phân phối hành động của policy.

~~~python
def policy_evaluation(
    mdp,
    states,
    policy,
    gamma=0.9,
    tolerance=1e-10,
    max_iter=10000,
):
    values = {state: 0.0 for state in states}

    for iteration in range(max_iter):
        new_values = values.copy()
        delta = 0.0

        for state in states:
            actions = mdp[state]

            if not actions:
                new_values[state] = 0.0
                continue

            expected_value = 0.0

            # policy[state] is a mapping: action -> probability.
            for action, action_probability in policy[state].items():
                expected_value += action_probability * q_from_v(
                    mdp,
                    state,
                    action,
                    values,
                    gamma,
                )

            new_values[state] = expected_value
            delta = max(
                delta,
                abs(new_values[state] - values[state]),
            )

        values = new_values

        if delta < tolerance:
            return values, iteration + 1

    return values, max_iter
~~~

Ví dụ policy cố định:

~~~python
fixed_policy = {
    "A": {
        "safe": 0.5,
        "explore": 0.5,
    },
    "B": {
        "finish": 0.5,
        "wait": 0.5,
    },
}

fixed_values, evaluation_iterations = policy_evaluation(
    mdp,
    states,
    fixed_policy,
    gamma=gamma,
)

print("Values under fixed policy:", fixed_values)
print("Evaluation iterations:", evaluation_iterations)
~~~

Policy evaluation lấy trung bình action value theo xác suất của policy. Nó không tự chọn hành động tốt hơn.

## 18. Kiểm tra Bellman residual

Sau khi có một value estimate, có thể tính residual của Bellman optimality operator:

~~~python
def bellman_optimality_residual(mdp, states, values, gamma):
    residuals = {}

    for state in states:
        actions = mdp[state]

        if not actions:
            residuals[state] = 0.0
            continue

        bellman_value = max(
            q_from_v(mdp, state, action, values, gamma)
            for action in actions
        )

        residuals[state] = bellman_value - values[state]

    return residuals


residuals = bellman_optimality_residual(
    mdp,
    states,
    optimal_values,
    gamma,
)

print("Bellman residuals:", residuals)
print(
    "Maximum absolute residual:",
    max(abs(value) for value in residuals.values()),
)
~~~

Residual gần 0 cho biết value estimate gần thỏa Bellman optimality equation của MDP đã khai báo. Nếu residual lớn, có thể thuật toán chưa hội tụ, tolerance quá lỏng hoặc transition/reward model được cài đặt sai.

## 19. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm reward với return | Đánh giá hành động chỉ theo reward hiện tại | Dùng tổng reward tương lai có discount |
| Nhầm \(V^\pi\) với \(V^*\) | Coi policy hiện tại là tối ưu | Ghi rõ value đang đánh giá policy nào |
| Nhầm \(Q^\pi\) với \(Q^*\) | Dùng action value sai policy trong quyết định | Phân biệt continuation policy và greedy optimality |
| Lấy max khi đánh giá policy stochastic | Tính value của policy greedy thay vì policy đã cho | Lấy kỳ vọng theo \(\pi(a\mid s)\) |
| Lấy trung bình theo policy trong optimality equation | Không thực hiện phép tối ưu | Dùng max trên các hành động hợp lệ |
| Quên kỳ vọng transition stochastic | Chỉ tính một kết quả có thể xảy ra | Cộng theo xác suất mọi outcome |
| Quên reward của transition terminal | Mất reward cuối episode | Giữ reward transition, chỉ đặt continuation value bằng 0 |
| Bootstrap qua terminal state | Cộng thêm value không tồn tại sau episode | Dùng cờ terminal để đặt target continuation bằng 0 |
| Dùng \(\gamma=1\) cho continuing task không điều kiện | Return có thể vô hạn, mất contraction | Chọn setting discounted hoặc average-reward phù hợp |
| Cập nhật value bằng value mới lẫn cũ không chủ ý | Khó tái lập tốc độ và kết quả lặp | Ghi rõ synchronous hay in-place update |
| Chọn hành động không hợp lệ | Policy có thể không thể thực thi | Chỉ lấy max trên action set hợp lệ tại trạng thái |
| Dừng theo số vòng cố định mà không đo residual | Có thể dừng khi value chưa ổn định | Theo dõi delta và Bellman residual |
| Nhầm Bellman residual nhỏ với policy tốt ngoài thực tế | Bỏ qua sai mô hình hoặc reward design | Kiểm tra model, reward và đánh giá rollout |
| Bỏ qua horizon trong finite-horizon task | Value không phản ánh số bước còn lại | Dùng \(V_t(s)\) và policy phụ thuộc thời gian khi cần |

## 20. Bài tập tự kiểm tra

### Bài 1. Reward và return

Một episode có reward 2, 3, 5 và discount factor 0,9.

**Câu hỏi:** Return từ đầu episode bằng bao nhiêu?

**Tự đối chiếu:**

\[
G_0=2+0.9(3)+0.9^2(5)=8.75.
\]

### Bài 2. State value và action value

**Câu hỏi:** \(V^\pi(s)\) và \(Q^\pi(s,a)\) khác nhau ở điểm nào?

**Tự đối chiếu:** V đánh giá trạng thái khi tuân theo policy; Q cố định hành động đầu tiên rồi từ bước sau tiếp tục theo policy.

### Bài 3. Value của policy stochastic

Tại trạng thái s, policy chọn A với xác suất 0,6 và B với xác suất 0,4. Hai action values lần lượt là 10 và 5.

**Câu hỏi:** State value là bao nhiêu?

**Tự đối chiếu:**

\[
V^\pi(s)=0.6(10)+0.4(5)=8.
\]

### Bài 4. Terminal transition

Một hành động nhận reward 7 rồi chuyển vào terminal state.

**Câu hỏi:** Action value của hành động đó là bao nhiêu nếu terminal value bằng 0?

**Tự đối chiếu:** \(Q(s,a)=7+\gamma(0)=7\). Reward cuối vẫn được tính.

### Bài 5. Bellman expectation hay optimality?

**Câu hỏi:** Nếu đang đánh giá một policy chọn trái 70% và phải 30%, dùng phép max hay weighted average?

**Tự đối chiếu:** Dùng weighted average theo policy. Phép max thuộc Bellman optimality equation.

### Bài 6. Bellman optimality

Tại trạng thái s, hai hành động có expected return lần lượt là 4 và 6.

**Câu hỏi:** \(V^*(s)\) bằng bao nhiêu?

**Tự đối chiếu:** 6, là giá trị lớn nhất trên các hành động hợp lệ.

### Bài 7. Tính Q từ V

Một hành động có reward 2 và chuyển chắc chắn đến trạng thái có value 10. Discount factor là 0,9.

**Câu hỏi:** Action value là bao nhiêu?

**Tự đối chiếu:**

\[
Q(s,a)=2+0.9(10)=11.
\]

### Bài 8. Stochastic transition

Một hành động có hai kết quả:
- Xác suất 0,5: reward 2, đến trạng thái có value 4.
- Xác suất 0,5: reward 0, đến trạng thái có value 8.

Với \(\gamma=0.9\), Q bằng bao nhiêu?

**Tự đối chiếu:**

\[
Q=0.5[2+0.9(4)]+0.5[0+0.9(8)]=6.4.
\]

### Bài 9. Advantage

Tại trạng thái s, \(V^\pi(s)=7\) và \(Q^\pi(s,a)=9\).

**Câu hỏi:** Advantage của hành động là bao nhiêu và diễn giải thế nào?

**Tự đối chiếu:** \(A^\pi(s,a)=9-7=2\). Hành động có value cao hơn mức trung bình của policy tại trạng thái đó 2 đơn vị.

### Bài 10. Discount factor và contraction

**Câu hỏi:** Vì sao điều kiện \(\gamma<1\) quan trọng với contraction trong discounted MDP?

**Tự đối chiếu:** Nó làm Bellman operator co khoảng cách theo supremum norm với hệ số không vượt quá \(\gamma\), hỗ trợ fixed point duy nhất và hội tụ lặp trong setting hữu hạn chuẩn.

### Bài 11. Value iteration và policy evaluation

**Câu hỏi:** Điểm khác nhau cốt lõi giữa hai thuật toán là gì?

**Tự đối chiếu:** Policy evaluation lấy kỳ vọng theo một policy cố định; value iteration dùng phép max trên hành động để cập nhật hướng tới value tối ưu.

## 21. Checklist khi dùng value functions và Bellman equations

- [ ] Xác định state, action, transition và reward của MDP.
- [ ] Định nghĩa return và discount factor phù hợp task.
- [ ] Xác định episode terminal thật và trạng thái chỉ bị truncated.
- [ ] Ghi rõ policy đang được đánh giá hay đang tìm policy tối ưu.
- [ ] Phân biệt state value \(V\) với action value \(Q\).
- [ ] Dùng kỳ vọng theo policy trong Bellman expectation equation.
- [ ] Dùng phép max trong Bellman optimality equation.
- [ ] Lấy kỳ vọng trên toàn bộ transition stochastic.
- [ ] Giữ reward đi vào terminal nhưng không bootstrap sau terminal.
- [ ] Chỉ tối ưu trên các hành động hợp lệ.
- [ ] Chọn iterative policy evaluation, policy iteration hoặc value iteration phù hợp.
- [ ] Theo dõi delta và Bellman residual.
- [ ] Xem xét điều kiện \(\gamma<1\) và giả định hội tụ.
- [ ] Dùng time-dependent value cho finite-horizon nếu cần.
- [ ] Đánh giá policy bằng rollout hoặc dữ liệu tương tác ngoài phương trình nội bộ.
- [ ] Kiểm tra reward design và transition model có phản ánh mục tiêu thực tế.

## Ghi nhớ

State-value function \(V^\pi(s)\) là return kỳ vọng khi bắt đầu ở trạng thái s rồi tuân theo policy \(\pi\). Action-value function \(Q^\pi(s,a)\) là return kỳ vọng khi thực hiện hành động a đầu tiên rồi tiếp tục theo policy. State value bằng trung bình action value theo xác suất hành động của policy.

Bellman expectation equations đánh giá policy cố định bằng reward hiện tại cộng value kỳ vọng của tương lai. Bellman optimality equations thay phép lấy trung bình theo policy bằng phép max trên các hành động để biểu diễn giá trị tối ưu. Bellman operator có fixed point; trong discounted MDP hữu hạn với \(\gamma<1\), contraction hỗ trợ tính duy nhất và hội tụ của các phép lặp.

Policy evaluation, policy iteration và value iteration khai thác các quan hệ này khi biết model. Monte Carlo, TD learning, SARSA và Q-learning dùng return hoặc Bellman targets từ dữ liệu tương tác để ước lượng value khi không biết đầy đủ môi trường. Luôn xử lý đúng transition stochastic, terminal reward, hành động hợp lệ và discount factor để phương trình phản ánh đúng bài toán.

