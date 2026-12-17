# Policy evaluation, policy iteration và value iteration

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả MDP hữu hạn bằng tập trạng thái, hành động, xác suất chuyển trạng thái, phần thưởng và hệ số chiết khấu.
2. Phân biệt policy evaluation, policy improvement và policy optimization.
3. Viết phương trình Bellman expectation để tính giá trị của một policy.
4. Thực hiện iterative policy evaluation và giải thích tiêu chí hội tụ.
5. Thực hiện policy improvement bằng cách chọn hành động có giá trị kỳ vọng cao nhất.
6. Mô tả vòng lặp policy iteration và điều kiện policy ổn định.
7. Viết Bellman optimality equation và thực hiện value iteration.
8. So sánh ưu, nhược điểm, chi phí và điều kiện áp dụng của policy iteration với value iteration.
9. Triển khai các thuật toán cơ bản bằng Python trên một MDP nhỏ và kiểm tra kết quả.

Bài thuộc chương **Học tăng cường** của module **AI_MACHINE_LEARNING**. Trong học tăng cường, agent tương tác với môi trường để tối đa hóa tổng phần thưởng kỳ vọng. Với một MDP hữu hạn đã biết mô hình chuyển trạng thái và phần thưởng, ta có thể dùng quy hoạch động (dynamic programming) để đánh giá một policy hoặc tìm policy tối ưu. Ba thuật toán nền tảng là **policy evaluation**, **policy iteration** và **value iteration**.

## 1. MDP và các thành phần cần có

Một Markov Decision Process (MDP) thường được biểu diễn:

\[
\mathcal M=(\mathcal S,\mathcal A,P,R,\gamma).
\]

Trong đó:

- \(\mathcal S\): tập trạng thái.
- \(\mathcal A(s)\): tập hành động hợp lệ tại trạng thái \(s\).
- \(P(s'\mid s,a)\): xác suất chuyển từ trạng thái \(s\) sang \(s'\) khi chọn hành động \(a\).
- \(R(s,a,s')\): phần thưởng kỳ vọng nhận được khi thực hiện chuyển tiếp đó.
- \(\gamma\in[0,1]\): hệ số chiết khấu phần thưởng tương lai.

Tính Markov có nghĩa phân phối trạng thái kế tiếp và phần thưởng phụ thuộc trạng thái hiện tại cùng hành động, không cần toàn bộ lịch sử nếu trạng thái đã mô tả đầy đủ thông tin cần thiết.

### Ví dụ

Một robot giao hàng có thể ở các trạng thái:

- \(s_1\): tại kho.
- \(s_2\): đang ở điểm giao hàng.
- \(s_3\): đã hoàn tất nhiệm vụ.

Ở mỗi trạng thái, robot chọn hành động di chuyển, chờ hoặc giao hàng. Môi trường quyết định trạng thái kế tiếp và phần thưởng. Mục tiêu là tìm cách hành động để tối đa hóa tổng phần thưởng.

### Trạng thái kết thúc

Với MDP episodic, trạng thái kết thúc (terminal state) không có hành động tiếp theo. Ta thường đặt:

\[
V(s_{\text{terminal}})=0.
\]

Phần thưởng của bước đi vào trạng thái terminal vẫn được tính. Không được bỏ phần thưởng chuyển tiếp chỉ vì trạng thái đích là terminal.

## 2. Policy và return

Policy \(\pi\) mô tả cách agent chọn hành động:

\[
\pi(a\mid s)=P(A_t=a\mid S_t=s).
\]

Với deterministic policy, mỗi trạng thái có một hành động được chọn:

\[
a=\pi(s).
\]

Return từ thời điểm \(t\) là tổng phần thưởng chiết khấu:

\[
G_t=R_{t+1}+\gamma R_{t+2}
+\gamma^2R_{t+3}+\cdots.
\]

Nếu episode kết thúc sau \(T\) bước:

\[
G_t=\sum_{k=0}^{T-t-1}\gamma^kR_{t+k+1}.
\]

Khi \(\gamma\) gần 0, agent ưu tiên phần thưởng gần. Khi \(\gamma\) gần 1, phần thưởng xa trong tương lai có ảnh hưởng lớn hơn.

Với bài toán liên tục hoặc vô hạn bước, thường dùng \(\gamma<1\) để tổng return hội tụ khi phần thưởng bị chặn. Với bài toán episodic có điều kiện kết thúc phù hợp, có thể dùng \(\gamma=1\).

## 3. State-value và action-value

### State-value

Giá trị của trạng thái dưới policy \(\pi\):

\[
\boxed{V^\pi(s)=\mathbb E_\pi[G_t\mid S_t=s].}
\]

Nó trả lời câu hỏi: nếu bắt đầu ở trạng thái \(s\) và tiếp tục làm theo policy \(\pi\), tổng phần thưởng kỳ vọng là bao nhiêu?

### Action-value

Giá trị của hành động \(a\) tại trạng thái \(s\), sau đó tiếp tục theo policy \(\pi\):

\[
\boxed{Q^\pi(s,a)=
\mathbb E_\pi[G_t\mid S_t=s,A_t=a].}
\]

Hai hàm liên hệ với nhau:

\[
V^\pi(s)=\sum_a\pi(a\mid s)Q^\pi(s,a).
\]

Với policy tất định, \(V^\pi(s)=Q^\pi(s,\pi(s))\).

## 4. Phương trình Bellman expectation

Phương trình Bellman expectation phân rã return thành phần thưởng ngay ở bước hiện tại và giá trị tương lai.

Với MDP có mô hình chuyển trạng thái:

\[
\boxed{
V^\pi(s)=
\sum_a\pi(a\mid s)
\sum_{s'}P(s'\mid s,a)
\left[R(s,a,s')+\gamma V^\pi(s')\right].
}
\]

Đây là phương trình đánh giá một policy đã cho. Policy quyết định hành động nào được xét và xác suất chọn hành động đó.

Action-value tương ứng:

\[
Q^\pi(s,a)=
\sum_{s'}P(s'\mid s,a)
\left[
R(s,a,s')+
\gamma\sum_{a'}\pi(a'\mid s')Q^\pi(s',a')
\right].
\]

Nếu trạng thái kế tiếp là terminal, giá trị tương lai bằng 0; phần thưởng của chuyển tiếp vẫn được cộng.

## 5. Policy evaluation là gì?

Policy evaluation (đánh giá policy) là quá trình tính hoặc xấp xỉ \(V^\pi(s)\) cho một policy \(\pi\) cố định.

Đầu vào:

- MDP hoặc mô hình \(P,R\).
- Policy \(\pi\).
- Hệ số chiết khấu \(\gamma\).
- Độ chính xác mong muốn hoặc số vòng lặp tối đa.

Đầu ra:

- Hàm giá trị \(V^\pi\), tức giá trị kỳ vọng của mỗi trạng thái khi tiếp tục tuân theo policy đã cho.

Policy evaluation chưa tìm policy tốt hơn. Nó chỉ trả lời policy hiện tại tốt đến đâu.

## 6. Iterative policy evaluation

Với MDP hữu hạn, có thể tính giá trị bằng lặp Bellman expectation. Khởi tạo \(V_0(s)\) tùy ý, thường bằng 0. Sau đó cập nhật đồng bộ:

\[
\boxed{
V_{k+1}(s)=
\sum_a\pi(a\mid s)
\sum_{s'}P(s'\mid s,a)
\left[R(s,a,s')+\gamma V_k(s')\right].
}
\]

Đồng bộ nghĩa là mọi trạng thái ở vòng \(k+1\) đều dùng giá trị của vòng \(k\), không dùng giá trị vừa cập nhật trong cùng vòng.

### Các bước

1. Khởi tạo \(V(s)=0\) cho mọi trạng thái không terminal.
2. Với từng trạng thái, tính giá trị Bellman theo policy hiện tại.
3. Ghi kết quả vào mảng giá trị mới.
4. Tính độ thay đổi lớn nhất:

\[
\Delta=\max_s|V_{\text{new}}(s)-V_{\text{old}}(s)|.
\]

5. Thay giá trị cũ bằng giá trị mới.
6. Dừng khi \(\Delta<\theta\) hoặc đạt số vòng tối đa.

Trong đó \(\theta\) là tolerance, một ngưỡng sai khác nhỏ do người thiết kế chọn.

### Hội tụ

Với MDP hữu hạn, phần thưởng bị chặn và \(\gamma<1\), Bellman expectation operator là contraction theo chuẩn supremum. Iterative policy evaluation hội tụ đến giá trị duy nhất \(V^\pi\), bất kể khởi tạo hữu hạn.

Với \(\gamma=1\), cần các điều kiện episodic phù hợp, chẳng hạn policy kết thúc episode với xác suất 1 và thời gian kết thúc có kỳ vọng hữu hạn. Không thể mặc định mọi MDP undiscounted đều hội tụ.

## 7. Policy evaluation dưới dạng hệ phương trình

Với policy cố định, có thể tạo:

- \(P^\pi\): ma trận xác suất chuyển trạng thái dưới policy.
- \(r^\pi\): vector phần thưởng kỳ vọng một bước dưới policy.

Bellman expectation trở thành:

\[
V^\pi=r^\pi+\gamma P^\pi V^\pi.
\]

Chuyển vế:

\[
(I-\gamma P^\pi)V^\pi=r^\pi.
\]

Nếu ma trận khả nghịch:

\[
\boxed{V^\pi=(I-\gamma P^\pi)^{-1}r^\pi.}
\]

Đây là nghiệm chính xác theo số học lý tưởng. Với nhiều trạng thái, giải hệ tuyến tính có thể tốn kém về thời gian và bộ nhớ; iterative evaluation thường thuận tiện hơn.

## 8. Policy improvement

Sau khi biết \(V^\pi\), ta có thể kiểm tra xem có hành động nào tốt hơn hành động hiện tại tại từng trạng thái hay không.

Giá trị khi chọn hành động \(a\), rồi từ trạng thái kế tiếp tiếp tục theo policy hiện tại:

\[
Q^\pi(s,a)=
\sum_{s'}P(s'\mid s,a)
\left[R(s,a,s')+\gamma V^\pi(s')\right].
\]

Greedy policy mới chọn hành động có giá trị lớn nhất:

\[
\boxed{
\pi'(s)\in\arg\max_a Q^\pi(s,a).
}
\]

Đây là policy improvement.

### Policy improvement theorem

Nếu \(\pi'\) được tạo bằng cách chọn hành động greedy theo \(Q^\pi\) ở mọi trạng thái, thì:

\[
V^{\pi'}(s)\ge V^\pi(s)
\]

cho mọi trạng thái trong điều kiện MDP phù hợp. Giá trị không giảm khi cải thiện policy theo cách greedy chính xác.

Nếu nhiều hành động có cùng giá trị lớn nhất, có thể chọn một hành động theo tie-breaking nhất quán hoặc giữ policy hiện tại nếu hành động hiện tại vẫn tối ưu. Việc xử lý hòa điểm nhất quán giúp tránh thay policy không cần thiết.

## 9. Policy iteration

Policy iteration lặp hai bước:

1. **Policy evaluation:** tính \(V^\pi\) cho policy hiện tại.
2. **Policy improvement:** tạo policy greedy hơn theo \(V^\pi\).

Lặp đến khi policy không còn thay đổi.

### Thuật toán

1. Khởi tạo policy bất kỳ, ví dụ chọn hành động đầu tiên ở mỗi trạng thái.
2. Đánh giá policy đến khi sai số dưới tolerance.
3. Với từng trạng thái, tính giá trị của mọi hành động theo \(V^\pi\).
4. Chọn hành động có giá trị cao nhất.
5. Nếu policy mới giống policy cũ ở mọi trạng thái, kết thúc.
6. Nếu khác, dùng policy mới và quay lại bước 2.

Với MDP hữu hạn và \(\gamma<1\), policy iteration với policy evaluation chính xác và policy improvement nghiêm ngặt có thể đạt policy tối ưu sau hữu hạn lần cải thiện vì chỉ có hữu hạn deterministic policies. Trong triển khai, policy evaluation thường được xấp xỉ; khi đó cần chọn tolerance và kiểm tra sự ổn định.

### Vì sao gọi là iteration?

Mỗi vòng cải thiện policy dựa trên đánh giá của vòng trước. Policy mới được đánh giá lại vì khi hành động thay đổi, phân phối trạng thái và return kỳ vọng cũng thay đổi.

## 10. Bellman optimality equation

Policy evaluation đánh giá một policy cụ thể. Để tìm policy tối ưu, ta xét giá trị tốt nhất có thể đạt được.

Giá trị tối ưu:

\[
V^*(s)=\max_\pi V^\pi(s).
\]

Bellman optimality equation:

\[
\boxed{
V^*(s)=
\max_a\sum_{s'}P(s'\mid s,a)
\left[R(s,a,s')+\gamma V^*(s')\right].
}
\]

Điểm khác biệt chính:

- Bellman expectation dùng trung bình theo hành động của policy \(\pi\).
- Bellman optimality dùng phép max trên các hành động hợp lệ.

Action-value tối ưu:

\[
Q^*(s,a)=
\sum_{s'}P(s'\mid s,a)
\left[R(s,a,s')+\gamma\max_{a'}Q^*(s',a')\right].
\]

Khi biết \(V^*\), một policy greedy theo \(V^*\) là policy tối ưu:

\[
\pi^*(s)\in\arg\max_a
\sum_{s'}P(s'\mid s,a)
\left[R(s,a,s')+\gamma V^*(s')\right].
\]

## 11. Value iteration

Value iteration kết hợp ý tưởng đánh giá và cải thiện policy trong một cập nhật Bellman optimality.

Khởi tạo \(V_0(s)\) tùy ý, thường bằng 0. Cập nhật:

\[
\boxed{
V_{k+1}(s)=
\max_a\sum_{s'}P(s'\mid s,a)
\left[R(s,a,s')+\gamma V_k(s')\right].
}
\]

Sau mỗi vòng, giá trị trạng thái được cập nhật theo hành động tốt nhất dựa trên giá trị hiện tại của trạng thái kế tiếp.

### Các bước

1. Khởi tạo \(V(s)=0\).
2. Với từng trạng thái không terminal, tính return kỳ vọng cho mỗi hành động.
3. Lấy giá trị lớn nhất.
4. Ghi vào vector giá trị mới.
5. Tính \(\Delta=\max_s|V_{\text{new}}(s)-V_{\text{old}}(s)|\).
6. Lặp đến khi \(\Delta<\theta\) hoặc đạt số vòng tối đa.
7. Trích xuất policy greedy từ vector giá trị cuối.

Value iteration không cần giữ một policy cố định rồi đánh giá đến hội tụ trước mỗi lần cải thiện. Phép max được thực hiện trong từng backup.

### Hội tụ

Với MDP hữu hạn, phần thưởng bị chặn và \(\gamma<1\), Bellman optimality operator là contraction. Value iteration hội tụ đến \(V^*\).

Với \(\gamma=1\), cần điều kiện episodic/proper thích hợp; không nên suy rộng bảo đảm hội tụ của discounted MDP sang mọi bài toán không chiết khấu.

## 12. Trích xuất policy từ value function

Sau khi value iteration hội tụ, chọn hành động greedy:

\[
\boxed{
\pi(s)\in\arg\max_a
\sum_{s'}P(s'\mid s,a)
\left[R(s,a,s')+\gamma V(s')\right].
}
\]

Không nên chỉ chọn trạng thái kế tiếp có \(V(s')\) lớn nhất mà bỏ qua reward tức thời và xác suất chuyển trạng thái. Hành động tốt nhất được xác định bằng toàn bộ kỳ vọng một bước.

Nếu có nhiều hành động đồng hạng, có thể giữ tất cả trong một stochastic policy hoặc chọn một hành động theo quy tắc tie-break nhất quán.

## 13. Ví dụ số: một MDP nhỏ

Xét ba trạng thái:

- \(A\): điểm xuất phát.
- \(B\): điểm trung gian.
- \(T\): trạng thái kết thúc.

Các hành động:

| Trạng thái | Hành động | Trạng thái kế tiếp | Reward |
|---|---|---|---:|
| A | safe | T | 2 |
| A | risky | B | 0 |
| B | finish | T | 5 |
| T | — | — | — |

Các chuyển tiếp là tất định, và hệ số chiết khấu \(\gamma=0,9\). Giá trị terminal \(V(T)=0\).

### Đánh giá policy ban đầu

Giả sử policy \(\pi_0\) chọn safe tại A và finish tại B:

\[
V^{\pi_0}(B)=5+0,9(0)=5.
\]

\[
V^{\pi_0}(A)=2+0,9(0)=2.
\]

Vì policy hiện tại ở A chọn safe nên giá trị của A là 2.

### Cải thiện policy

Giá trị nếu chọn risky tại A rồi tiếp tục theo policy hiện tại:

\[
Q^{\pi_0}(A,\text{risky})=0+0,9(5)=4,5.
\]

Giá trị nếu chọn safe:

\[
Q^{\pi_0}(A,\text{safe})=2.
\]

Vì \(4,5>2\), policy improvement đổi hành động tại A sang risky.

### Đánh giá policy mới

Với \(\pi_1(A)=\text{risky}\):

\[
V^{\pi_1}(A)=0+0,9(5)=4,5,\qquad
V^{\pi_1}(B)=5.
\]

Policy greedy tiếp tục chọn risky tại A vì giá trị 4,5 lớn hơn 2. Policy đã ổn định và là policy tối ưu của MDP nhỏ này.

### Value iteration trên cùng MDP

Khởi tạo \(V_0(A)=V_0(B)=V_0(T)=0\).

Vòng 1:

\[
V_1(A)=\max(2,\ 0+0,9(0))=2,
\]

\[
V_1(B)=5,\qquad V_1(T)=0.
\]

Vòng 2:

\[
V_2(A)=\max(2,\ 0+0,9(5))=4,5,
\]

\[
V_2(B)=5,\qquad V_2(T)=0.
\]

Các giá trị không đổi ở vòng tiếp theo. Policy greedy chọn risky tại A và finish tại B.

## 14. Policy iteration và value iteration khác nhau thế nào?

| Tiêu chí | Policy iteration | Value iteration |
|---|---|---|
| Cập nhật chính | Đánh giá policy rồi cải thiện policy | Bellman optimality backup |
| Policy trong vòng lặp | Giữ cố định khi evaluation | Ngầm chọn hành động tốt nhất ở mỗi backup |
| Evaluation | Có bước riêng, có thể lặp nhiều lần | Không đánh giá một policy cố định đến hội tụ ở mỗi vòng |
| Số vòng ngoài | Có thể ít lần cải thiện | Có thể cần nhiều backup |
| Chi phí mỗi vòng | Có thể cao nếu evaluation kỹ | Thường đơn giản hơn mỗi sweep |
| Kết quả | Policy tối ưu khi hội tụ theo điều kiện | Value tối ưu và policy greedy khi hội tụ |

### Khi nào dùng policy iteration?

- Số trạng thái/hành động vừa phải.
- Policy evaluation có thể giải hiệu quả.
- Muốn cải thiện policy theo các bước rõ ràng.
- Policy sau mỗi vòng có ý nghĩa vận hành hoặc cần kiểm tra.

### Khi nào dùng value iteration?

- Muốn tránh đánh giá policy đến gần hội tụ ở từng vòng.
- Bellman optimality backup dễ tính.
- Cần một thuật toán đơn giản để tìm giá trị tối ưu.
- Có thể chấp nhận nhiều vòng cập nhật giá trị.

Không có quy tắc rằng một thuật toán luôn nhanh hơn. Chi phí phụ thuộc số trạng thái, số hành động, độ thưa của chuyển tiếp, tolerance và cấu trúc MDP.

## 15. Synchronous và asynchronous updates

### Synchronous update

Mọi trạng thái được cập nhật bằng vector giá trị của vòng trước. Cách này dễ hiểu, dễ tái lập và thuận tiện khi vector hóa.

### Asynchronous update

Cập nhật trạng thái lần lượt và có thể dùng ngay giá trị mới của trạng thái vừa cập nhật. Một cách triển khai là Gauss–Seidel-style update.

Ưu điểm:

- Có thể hội tụ nhanh hơn nếu thứ tự cập nhật tốt.
- Có thể ưu tiên trạng thái quan trọng hoặc thường xuyên được truy cập.

Hạn chế:

- Kết quả từng vòng phụ thuộc thứ tự cập nhật.
- Cần bảo đảm mọi trạng thái liên quan được cập nhật đủ thường xuyên theo điều kiện thuật toán.

Hai kiểu cập nhật có thể hội tụ đến cùng nghiệm dưới các điều kiện phù hợp, nhưng số vòng và đường đi đến nghiệm có thể khác.

## 16. Sai số dừng và lựa chọn tolerance

Trong thực thi, ta không thể chờ sai khác bằng 0. Ta dùng:

\[
\Delta_k=\max_s|V_{k+1}(s)-V_k(s)|.
\]

Khi \(\Delta_k<\theta\), có thể dừng cập nhật.

Chọn \(\theta\):

- Quá lớn: dừng sớm, giá trị và policy greedy có thể chưa ổn định.
- Quá nhỏ: tốn thêm thời gian và có thể không cải thiện quyết định thực tế đáng kể.

Với discounted MDP, Bellman operator có hệ số contraction \(\gamma\). Residual nhỏ thường cho phép suy ra giới hạn sai số giá trị. Tuy nhiên, nếu hành động tốt nhất và nhì gần bằng nhau, một sai số giá trị nhỏ vẫn có thể làm thay đổi hành động greedy. Vì vậy, nên kiểm tra cả độ ổn định của policy và khoảng cách giữa các action values.

## 17. Mô hình đã biết và môi trường không biết

Policy evaluation, policy iteration và value iteration trong bài này là các thuật toán dynamic programming dựa trên mô hình:

- Biết hoặc có ước lượng \(P(s'\mid s,a)\).
- Biết hoặc có ước lượng reward kỳ vọng.
- Có thể tính tổng trên các trạng thái kế tiếp.

Nếu môi trường không cung cấp mô hình chuyển trạng thái, không thể trực tiếp thực hiện Bellman backup chính xác. Khi đó, có thể dùng:

- Model-free methods như Monte Carlo hoặc Temporal-Difference learning để ước lượng value từ trải nghiệm.
- Q-learning hoặc SARSA để học action-value.
- Model learning để ước lượng \(P\) và reward rồi lập kế hoạch trên mô hình.

Nếu dùng mô hình ước lượng, sai số của mô hình có thể làm policy tối ưu trên mô hình không tối ưu trong môi trường thật. Cần đánh giá policy bằng tương tác hoặc dữ liệu độc lập.

## 18. Ví dụ Python: khai báo MDP và policy evaluation

Ví dụ dùng MDP ba trạng thái ở phần 13. Mỗi transition được biểu diễn bằng bộ ba xác suất, trạng thái kế tiếp và reward.

~~~python
states = ["A", "B", "T"]
actions = {
    "A": ["safe", "risky"],
    "B": ["finish"],
    "T": [],
}

transitions = {
    ("A", "safe"): [(1.0, "T", 2.0)],
    ("A", "risky"): [(1.0, "B", 0.0)],
    ("B", "finish"): [(1.0, "T", 5.0)],
}

gamma = 0.9
terminal_states = {"T"}


def action_value(state, action, values):
    return sum(
        probability * (
            reward + gamma * values[next_state]
        )
        for probability, next_state, reward
        in transitions[(state, action)]
    )


def policy_evaluation(policy, theta=1e-10, max_iterations=10000):
    values = {state: 0.0 for state in states}

    for iteration in range(max_iterations):
        new_values = values.copy()
        delta = 0.0

        for state in states:
            if state in terminal_states:
                new_values[state] = 0.0
                continue

            action = policy[state]
            updated = action_value(state, action, values)
            delta = max(delta, abs(updated - values[state]))
            new_values[state] = updated

        values = new_values
        if delta < theta:
            return values, iteration + 1

    raise RuntimeError("Policy evaluation did not converge.")


initial_policy = {
    "A": "safe",
    "B": "finish",
}

values, iterations = policy_evaluation(initial_policy)
print("Values:", values)
print("Iterations:", iterations)
~~~

Với MDP tất định nhỏ này, policy evaluation hội tụ ngay sau một vài vòng. Với MDP có vòng lặp, các cập nhật có thể cần nhiều vòng hơn.

## 19. Ví dụ Python: policy iteration

Đoạn mã sau đánh giá policy hiện tại, sau đó cải thiện bằng cách chọn hành động có action-value lớn nhất. Tie-breaking giữ hành động hiện tại nếu nó cũng đạt giá trị tối đa trong tolerance.

~~~python
def policy_improvement(policy, values, tie_tolerance=1e-12):
    improved = policy.copy()
    stable = True

    for state in states:
        if state in terminal_states:
            continue

        action_values = {
            action: action_value(state, action, values)
            for action in actions[state]
        }
        best_value = max(action_values.values())

        current_action = policy[state]
        if action_values[current_action] >= best_value - tie_tolerance:
            best_action = current_action
        else:
            best_action = next(
                action
                for action in actions[state]
                if action_values[action] >= best_value - tie_tolerance
            )

        if best_action != current_action:
            stable = False
            improved[state] = best_action

    return improved, stable


def policy_iteration():
    policy = {
        "A": "safe",
        "B": "finish",
    }

    for outer_iteration in range(100):
        values, evaluation_iterations = policy_evaluation(policy)
        improved_policy, stable = policy_improvement(policy, values)

        print(
            "Policy iteration", outer_iteration + 1,
            "policy=", policy,
            "values=", values,
            "evaluation_sweeps=", evaluation_iterations,
        )

        if stable:
            return policy, values

        policy = improved_policy

    raise RuntimeError("Policy iteration did not stabilize.")


optimal_policy, optimal_values = policy_iteration()
print("Optimal policy:", optimal_policy)
print("Optimal values:", optimal_values)
~~~

Trong MDP này, policy ban đầu chọn safe tại A. Sau policy improvement, hành động tại A chuyển sang risky. Vòng sau policy ổn định.

## 20. Ví dụ Python: value iteration

Value iteration dùng phép max trực tiếp trong Bellman backup. Sau khi hội tụ, ta trích xuất policy greedy.

~~~python
def value_iteration(theta=1e-10, max_iterations=10000):
    values = {state: 0.0 for state in states}

    for iteration in range(max_iterations):
        new_values = values.copy()
        delta = 0.0

        for state in states:
            if state in terminal_states:
                new_values[state] = 0.0
                continue

            best_value = max(
                action_value(state, action, values)
                for action in actions[state]
            )
            delta = max(delta, abs(best_value - values[state]))
            new_values[state] = best_value

        values = new_values
        if delta < theta:
            break
    else:
        raise RuntimeError("Value iteration did not converge.")

    greedy_policy = {}
    for state in states:
        if state in terminal_states:
            continue

        greedy_policy[state] = max(
            actions[state],
            key=lambda action: action_value(state, action, values),
        )

    return values, greedy_policy, iteration + 1


optimal_values_vi, greedy_policy, vi_iterations = value_iteration()
print("Optimal values:", optimal_values_vi)
print("Greedy policy:", greedy_policy)
print("Iterations:", vi_iterations)
~~~

Kết quả kỳ vọng:

- \(V^*(A)=4,5\).
- \(V^*(B)=5\).
- \(V^*(T)=0\).
- Policy chọn risky tại A và finish tại B.

Các giá trị có thể khác rất nhỏ do tolerance và số học dấu phẩy động.

## 21. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Nhầm policy evaluation với policy improvement | Đánh giá policy không tự chọn hành động tốt hơn | Tách hai bước rõ ràng |
| Dùng Bellman expectation thay cho Bellman optimality trong value iteration | Không tối ưu qua các hành động | Dùng phép max trên action values |
| Bỏ reward của bước đi vào terminal | Làm giảm return sai | Cộng reward chuyển tiếp, chỉ đặt terminal value bằng 0 |
| Bỏ xác suất chuyển trạng thái | Tính như môi trường tất định | Lấy tổng kỳ vọng theo \(P(s'\mid s,a)\) |
| Dùng giá trị vừa cập nhật trong synchronous sweep | Thay đổi thuật toán cập nhật mà không chủ ý | Dùng vector cũ để tạo vector mới |
| Dừng chỉ theo số vòng cố định | Có thể dừng quá sớm hoặc chạy thừa | Theo dõi delta và policy stability |
| Chọn hành động chỉ theo \(V(s')\) | Bỏ qua reward tức thời và xác suất | Tính đầy đủ action-value |
| Giả định gamma bằng 1 luôn hội tụ | MDP không episodic có thể có return không hữu hạn | Kiểm tra điều kiện proper/episodic |
| Không xử lý tie nhất quán | Policy có thể thay đổi không cần thiết | Dùng tie-breaking ổn định |
| Dùng dynamic programming khi không có model | Không có xác suất chuyển tiếp để backup | Dùng model-free learning hoặc học model |
| Chỉ kiểm tra giá trị, không kiểm tra policy | Action gần hòa có thể đổi do sai số nhỏ | Theo dõi action-value gap và policy stability |

## 22. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Bellman expectation

Một trạng thái \(s\) có policy chọn hành động \(a_1\) với xác suất 0,7 và \(a_2\) với xác suất 0,3. Mỗi hành động chuyển tất định đến terminal, với reward lần lượt là 4 và 10. Tính \(V^\pi(s)\).

### Bài 2 — Policy improvement

Tại trạng thái \(s\), với giá trị hiện tại \(V^\pi\), hai action values là:

| Hành động | \(Q^\pi(s,a)\) |
|---|---:|
| a1 | 3,2 |
| a2 | 4,1 |

Policy improvement chọn hành động nào? Vì sao?

### Bài 3 — Value iteration

Một trạng thái có hai hành động:

- a1: reward 3 và đi đến terminal.
- a2: reward 1 và đi đến trạng thái \(s'\).

Cho \(\gamma=0,9\) và \(V_0(s')=5\). Tính hai action values trong một Bellman optimality backup và chọn hành động.

### Bài 4 — Policy iteration hay value iteration?

Một MDP có số trạng thái vừa phải, mỗi lần policy evaluation có thể giải hệ tuyến tính nhanh. Bạn sẽ thử thuật toán nào trước? Nếu evaluation trở nên đắt khi số trạng thái tăng, lựa chọn nào đáng thử?

### Bài 5 — Điều kiện hội tụ

Vì sao bảo đảm contraction của discounted MDP yêu cầu \(\gamma<1\)? Nếu \(\gamma=1\), cần kiểm tra điều kiện nào đối với bài toán episodic?

### Bài 6 — Model không biết

Một robot chỉ nhận dữ liệu qua tương tác thật và không biết xác suất chuyển trạng thái. Vì sao value iteration dạng model-based trong bài chưa thể áp dụng trực tiếp? Nêu hai hướng thay thế.

### Gợi ý tự đối chiếu

1. \(V^\pi(s)=0,7(4)+0,3(10)=5,8\), vì cả hai hành động đều chuyển đến terminal nên giá trị tương lai bằng 0.
2. Chọn a2 vì \(4,1>3,2\).
3. \(Q(s,a1)=3\). \(Q(s,a2)=1+0,9(5)=5,5\). Chọn a2.
4. Thử policy iteration vì evaluation giải nhanh; nếu evaluation đắt, value iteration có thể giảm chi phí bằng các backup từng bước mà không đánh giá policy đến hội tụ ở mỗi vòng.
5. Với \(\gamma<1\), Bellman operator là contraction cho phần thưởng bị chặn. Với \(\gamma=1\), cần cấu trúc episodic/proper bảo đảm kết thúc và return hữu hạn, cùng điều kiện phù hợp cho thuật toán.
6. Value iteration cần mô hình chuyển tiếp và reward để tính kỳ vọng. Có thể dùng model-free methods như Monte Carlo/TD hoặc học một mô hình chuyển tiếp từ dữ liệu rồi lập kế hoạch trên mô hình ước lượng.

## 23. Checklist triển khai

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| MDP | Tập trạng thái, hành động và terminal đã được định nghĩa chưa? |
| Transition | Xác suất chuyển trạng thái có hợp lệ và tổng bằng 1 không? |
| Reward | Reward được gắn đúng với chuyển tiếp và mục tiêu chưa? |
| Discount | Gamma có phù hợp với horizon và episodic structure không? |
| Policy | Policy hiện tại có xác định hành động hợp lệ ở mọi trạng thái không? |
| Evaluation | Bellman expectation có dùng đúng policy và transition probabilities không? |
| Improvement | Có tính reward tức thời và giá trị tương lai cho mọi hành động không? |
| Policy iteration | Có lặp evaluation/improvement đến khi policy ổn định không? |
| Value iteration | Có dùng max trong Bellman optimality backup không? |
| Terminal | Giá trị terminal bằng 0 nhưng reward đi vào terminal vẫn được tính chưa? |
| Convergence | Có theo dõi delta, tolerance và số vòng tối đa không? |
| Tie-breaking | Hành động đồng hạng được xử lý nhất quán không? |
| Model validity | Transition/reward model có đại diện cho môi trường thật không? |
| Policy quality | Có đánh giá policy bằng mô phỏng hoặc tương tác độc lập không? |
| Reproducibility | Có lưu MDP, gamma, tolerance, policy khởi tạo và thứ tự cập nhật không? |

**Ghi nhớ:** Policy evaluation tính giá trị của một policy bằng Bellman expectation; policy improvement chọn hành động tốt hơn dựa trên các action values; policy iteration lặp hai bước này đến khi policy ổn định. Value iteration dùng Bellman optimality backup với phép max để tiến thẳng đến giá trị tối ưu rồi trích xuất policy greedy. Cả hai là thuật toán dynamic programming dựa trên mô hình, có bảo đảm hội tụ rõ ràng trong MDP hữu hạn discounted với phần thưởng bị chặn; khi môi trường không biết mô hình, cần phương pháp model-free hoặc học mô hình trước.
