# Đặt ràng buộc chi phí và hành động an toàn rồi kiểm tra mức vi phạm thay vì chỉ tối ưu phần thưởng trung bình

## Mục tiêu học tập

Trong chương **Học tăng cường** của module **AI_MACHINE_LEARNING**, một tác tử có thể đạt reward trung bình cao nhưng vẫn thường xuyên tạo ra những kết quả nguy hiểm hoặc tốn kém. Ví dụ, robot có thể hoàn thành nhiệm vụ nhanh nhưng đôi lúc va chạm; hệ thống điều khiển năng lượng có thể giảm chi phí trung bình nhưng có những thời điểm vượt giới hạn vận hành. Vì vậy, bài toán thực tế thường cần tối ưu reward đồng thời kiểm soát cost và rủi ro.

Sau bài học, bạn có thể:

1. Phân biệt reward, cost, return và constraint trong Reinforcement Learning.
2. Mô hình hóa bài toán thành Constrained Markov Decision Process (CMDP).
3. Viết mục tiêu tối đa hóa reward với ngân sách chi phí kỳ vọng.
4. Phân biệt ràng buộc kỳ vọng, ràng buộc xác suất và giới hạn an toàn trên từng bước.
5. Đánh giá riêng reward value và cost value của một policy.
6. Giải thích Lagrangian relaxation và cập nhật dual variable.
7. Hiểu cách action masking, safety shield và fallback policy hạn chế hành động nguy hiểm.
8. Phân biệt expected cost constraint với chance constraint và CVaR.
9. Thiết kế exploration, validation và monitoring có xét đến an toàn.
10. Đánh giá tỷ lệ vi phạm, mức độ nghiêm trọng, tail risk và độ bất định thay vì chỉ nhìn reward trung bình.
11. Cài đặt một ví dụ CMDP nhỏ bằng NumPy và so sánh các policy theo reward, cost và xác suất vi phạm.

**Ý tưởng cốt lõi:** Một policy tốt cần tạo ra reward hữu ích trong khi thỏa các giới hạn chi phí và an toàn đã định nghĩa. Tối ưu reward trung bình không tự động bảo đảm mỗi episode đều an toàn. Vì vậy, cần định nghĩa cost đúng, chọn loại constraint phù hợp, kiểm tra mức vi phạm trên nhiều episode và đặt cơ chế bảo vệ cho những hành động không được phép.

## 1. Vì sao chỉ tối ưu reward trung bình là chưa đủ?

### 1.1. Reward không diễn tả đầy đủ mọi rủi ro

Trong Reinforcement Learning, reward thường biểu diễn mục tiêu mà tác tử cần tối đa hóa. Tuy nhiên, nếu chỉ dùng một reward tổng hợp, những sự kiện hiếm nhưng nghiêm trọng có thể bị che khuất bởi nhiều episode bình thường.

Ví dụ một robot giao hàng:
- Di chuyển nhanh giúp giảm thời gian giao hàng và tăng reward.
- Va chạm gây hỏng thiết bị hoặc làm người khác bị thương.
- Một policy có thể di chuyển nhanh trong hầu hết episode nhưng thỉnh thoảng chọn đường đi quá sát người.

Nếu chỉ tối ưu reward trung bình, mô hình có thể chấp nhận một số lần va chạm để đổi lấy lợi ích ở các episode khác. Trong nhiều ứng dụng, hành vi này không thể chấp nhận.

### 1.2. Tách reward và cost

- **Reward:** tín hiệu lợi ích cần tối đa hóa.
- **Cost:** tín hiệu tiêu hao, vi phạm hoặc rủi ro cần kiểm soát.
- **Constraint:** giới hạn đặt lên cost hoặc trạng thái/hành động của môi trường.

Ví dụ:

| Bài toán | Reward có thể tối ưu | Cost hoặc ràng buộc cần kiểm soát |
| --- | --- | --- |
| Robot di chuyển | Tiến gần mục tiêu, hoàn thành nhiệm vụ | Va chạm, vượt vùng cấm, tiêu thụ năng lượng |
| Điều khiển nhiệt | Duy trì tiện nghi và giảm năng lượng | Nhiệt độ vượt giới hạn an toàn |
| Quản lý pin | Hoàn thành tác vụ với thời gian cao | Quá nhiệt, xả sâu, dòng điện vượt ngưỡng |
| Giao thông | Thông lượng và thời gian di chuyển | Va chạm, vượt giới hạn tốc độ, tắc nghẽn nghiêm trọng |
| Hệ thống cloud | Throughput và độ trễ thấp | Chi phí vượt ngân sách, quá tải hoặc vi phạm SLA |

Một hành động có thể tăng reward nhưng cũng tăng cost. Việc tách hai đại lượng giúp người thiết kế nhìn thấy trade-off thay vì gộp mọi thứ vào một con số reward khó kiểm soát.

### 1.3. Ví dụ về reward trung bình gây hiểu nhầm

Giả sử hai policy có kết quả trên 100 episode:

| Policy | Reward trung bình | Episode có vi phạm an toàn |
| --- | ---: | ---: |
| A | 90 | 0 |
| B | 105 | 8 |

Policy B có reward trung bình cao hơn, nhưng có 8% episode vi phạm. Nếu một lần vi phạm gây thiệt hại nghiêm trọng, việc chọn B chỉ dựa trên reward trung bình là không phù hợp.

Cần đo đồng thời:
- Reward trung bình và phân phối reward.
- Cost trung bình và phân phối cost.
- Tỷ lệ episode vi phạm.
- Mức độ nghiêm trọng của vi phạm.
- Tail risk, chẳng hạn CVaR.
- Tình huống xấu nhất trong bộ kiểm thử có ý nghĩa.

## 2. Mô hình hóa thành Constrained MDP

### 2.1. Từ MDP sang CMDP

Một Constrained Markov Decision Process (CMDP) mở rộng MDP bằng một hoặc nhiều hàm cost và ngân sách giới hạn.

Có thể biểu diễn:

\[
(\mathcal S,\mathcal A,P,r,c,\gamma,d).
\]

Trong đó:

- \(\mathcal S\): tập trạng thái.
- \(\mathcal A\): tập hành động.
- \(P(s'\mid s,a)\): xác suất chuyển trạng thái.
- \(r(s,a,s')\): reward.
- \(c(s,a,s')\): cost.
- \(\gamma\): discount factor.
- \(d\): ngân sách cost được phép.

Với nhiều ràng buộc, có các hàm cost \(c_1,\ldots,c_m\) và ngân sách tương ứng \(d_1,\ldots,d_m\).

### 2.2. Reward return và cost return

Với policy \(\pi\), discounted reward return:

\[
J_R(\pi)
=
\mathbb E_\pi
\left[
\sum_{t=0}^{T-1}\gamma_R^t R_{t+1}
\right].
\]

Discounted cost return:

\[
J_C(\pi)
=
\mathbb E_\pi
\left[
\sum_{t=0}^{T-1}\gamma_C^t C_{t+1}
\right].
\]

Có thể dùng cùng discount factor cho reward và cost, hoặc chọn quy tắc riêng theo ý nghĩa của constraint. Phải ghi rõ cách tính ngân sách vì discounting thay đổi trọng số của cost xảy ra ở các thời điểm khác nhau.

Với episodic task, \(T\) là thời điểm kết thúc episode. Với continuing task, tổng có thể kéo dài vô hạn và thường cần discount factor nhỏ hơn 1 hoặc một tiêu chí average-cost phù hợp.

### 2.3. Bài toán tối ưu có ràng buộc

Dạng CMDP phổ biến:

\[
\max_\pi J_R(\pi)
\]

với điều kiện:

\[
J_C(\pi)\le d.
\]

Nghĩa là tìm policy có reward kỳ vọng lớn nhất trong số các policy có cost kỳ vọng không vượt ngân sách.

Với nhiều cost:

\[
\begin{aligned}
\max_\pi\quad &J_R(\pi)\\
\text{subject to}\quad
&J_{C_j}(\pi)\le d_j,\qquad j=1,\ldots,m.
\end{aligned}
\]

Ví dụ robot có thể có các ngân sách riêng cho năng lượng, va chạm và đi vào vùng hạn chế. Không nên gộp chúng thành một cost duy nhất nếu các giới hạn có ý nghĩa và mức độ nghiêm trọng khác nhau.

### 2.4. Ngân sách cần có đơn vị và cửa sổ rõ ràng

Một constraint có ý nghĩa phải nói rõ:

- Cost được tính trên mỗi bước, mỗi episode, mỗi giờ hay mỗi tháng?
- Cost là số lần vi phạm, mức độ thiệt hại hay đại lượng vật lý?
- Có discount hay không?
- Ngân sách áp dụng trung bình trên nhiều episode hay cho từng episode?
- Có cho phép một số ít ngoại lệ không?

Ví dụ, “tỷ lệ va chạm nhỏ hơn 1%” khác với “cost va chạm trung bình nhỏ hơn 0,01”. Hai metric này không tương đương nếu mức độ thiệt hại của từng va chạm khác nhau.

## 3. Các loại ràng buộc an toàn

### 3.1. Ràng buộc cost kỳ vọng

\[
\mathbb E_\pi[C_{\mathrm{episode}}]\le d.
\]

Đây là dạng CMDP cơ bản. Policy được phép có một số episode cost cao, miễn là kỳ vọng tổng thể nằm trong ngân sách.

Ưu điểm:
- Có thể tối ưu bằng phương pháp Lagrangian.
- Dễ ước lượng bằng nhiều episode.
- Phù hợp với ngân sách chi phí hoặc mức tiêu hao trung bình.

Hạn chế:
- Không bảo đảm mọi episode đều nằm dưới ngân sách.
- Một số episode rất nguy hiểm có thể bị bù bởi nhiều episode cost thấp.

### 3.2. Ràng buộc cost trên từng bước

Ví dụ:

\[
c(s_t,a_t,s_{t+1})\le c_{\max}.
\]

Hoặc trạng thái phải nằm trong vùng an toàn:

\[
s_t\in\mathcal S_{\mathrm{safe}}
\quad\text{với mọi }t.
\]

Đây là dạng yêu cầu mạnh hơn ngân sách kỳ vọng. Nó thường cần kiểm tra trực tiếp hành động hoặc trạng thái chuyển tiếp.

Một policy có cost trung bình thấp vẫn có thể vi phạm giới hạn tức thời. Do đó, nếu có giới hạn vật lý hoặc quy định không được vượt, không nên chỉ dùng expected cost constraint.

### 3.3. Chance constraint

Chance constraint giới hạn xác suất xảy ra sự kiện vi phạm:

\[
P_\pi(\text{có ít nhất một vi phạm trong episode})
\le\delta.
\]

Ví dụ \(\delta=0.01\) nghĩa là xác suất một episode có vi phạm không vượt 1% theo phân phối môi trường được xét.

Chance constraint tập trung vào xác suất xảy ra sự kiện, không nhất thiết phản ánh mức độ nghiêm trọng. Một vi phạm nhẹ và một tai nạn nghiêm trọng có thể cùng được tính là một sự kiện; vì vậy thường cần thêm severity cost.

### 3.4. CVaR constraint

Conditional Value at Risk (CVaR) đo mức cost trung bình trong phần đuôi xấu nhất của phân phối.

Với cost ngẫu nhiên \(C\), định nghĩa quantile:

\[
VaR_\alpha(C)=
\inf\{z:P(C\le z)\ge\alpha\}.
\]

CVaR ở mức \(\alpha\) có thể viết:

\[
CVaR_\alpha(C)
=
\min_\eta
\left[
\eta+
\frac{1}{1-\alpha}
\mathbb E[(C-\eta)_+]
\right].
\]

Trong đó \((x)_+=\max(x,0)\). Với \(\alpha=0.95\), CVaR tập trung vào vùng 5% cost cao nhất.

Một constraint có thể là:

\[
CVaR_{0.95}(C_{\mathrm{episode}})\le d_{\mathrm{tail}}.
\]

CVaR hữu ích khi muốn kiểm soát các episode xấu nhất, nhưng cần đủ dữ liệu để ước lượng phần đuôi và cần định nghĩa đúng phân phối episode.

### 3.5. So sánh các loại constraint

| Loại constraint | Kiểm soát điều gì? | Có bảo đảm từng episode an toàn? |
| --- | --- | --- |
| Expected cost | Cost trung bình | Không |
| Per-step hard constraint | Hành động/trạng thái ở mỗi bước | Có thể, nếu kiểm tra và thực thi đúng |
| Chance constraint | Xác suất xảy ra vi phạm | Không tuyệt đối; chỉ giới hạn xác suất |
| CVaR constraint | Cost trong phần đuôi xấu | Không tuyệt đối |
| Robust constraint | Điều kiện trên tập bất định đã xác định | Có thể bảo đảm trong tập giả định, nếu mô hình và tập bất định đúng |

Chọn loại constraint theo hậu quả nếu vi phạm. Một giới hạn không thể vượt thường cần safety layer hoặc cơ chế bảo đảm ở cấp hành động; ngân sách chi phí trung bình không đủ thay thế.

## 4. Thiết kế cost function có ý nghĩa

### 4.1. Cost phải phản ánh điều muốn hạn chế

Ví dụ robot:
- Cost bằng 1 khi chạm vùng cảnh báo.
- Cost bằng 10 khi va chạm.
- Cost theo mức độ vượt giới hạn tốc độ.
- Cost theo năng lượng tiêu thụ.

Một cách biểu diễn:

\[
c_t=
w_1c_{\mathrm{collision},t}
+w_2c_{\mathrm{speed},t}
+w_3c_{\mathrm{energy},t}.
\]

Các trọng số \(w_i\) cần có căn cứ và đơn vị nhất quán. Nếu các loại vi phạm có giới hạn riêng, nên giữ chúng thành nhiều constraint thay vì chỉ cộng trọng số.

### 4.2. Cost nhị phân và cost liên tục

- **Binary cost:** 1 nếu có vi phạm, 0 nếu không.
- **Severity cost:** tăng theo mức độ nghiêm trọng.
- **Continuous cost:** đo mức tiêu hao như năng lượng, nhiệt độ vượt ngưỡng hoặc thời gian trễ.
- **Cumulative cost:** tổng cost trong một episode hoặc khoảng thời gian.

Cost nhị phân dễ diễn giải tỷ lệ vi phạm. Cost liên tục cung cấp thông tin về mức độ vượt ngưỡng. Một hệ thống có thể cần cả hai.

### 4.3. Tránh bỏ sót các hành vi nguy hiểm

Nếu cost chỉ phạt va chạm nhưng không phạt việc tiến quá gần người, agent có thể học cách đi sát đến mức rủi ro cao mà chưa va chạm trong tập train.

Cost design cần xét:
- Tiền điều kiện dẫn đến sự cố.
- Mức độ và thời gian vượt giới hạn.
- Hành vi có thể khai thác lỗ hổng reward.
- Trường hợp cảm biến thiếu hoặc sai.
- Tình huống hiếm chưa xuất hiện trong dữ liệu.

Không thể giả định cost function tự động bao quát mọi rủi ro. Cần review với chuyên gia miền và kiểm tra tình huống đối kháng.

### 4.4. Không thay constraint bằng một penalty tùy ý

Một cách đơn giản là trừ cost vào reward:

\[
r'_t=r_t-\lambda c_t.
\]

Cách này tạo trade-off nhưng không tự bảo đảm cost dưới ngân sách. Nếu \(\lambda\) cố định không phù hợp, agent có thể vẫn vi phạm hoặc trở nên quá thận trọng.

CMDP nêu constraint rõ ràng; Lagrangian method dùng multiplier để điều chỉnh trade-off theo mức vi phạm ngân sách.

## 5. Action safety: giới hạn hành động ngay khi ra quyết định

### 5.1. Safe action set

Tại trạng thái \(s\), định nghĩa tập hành động được phép:

\[
\mathcal A_{\mathrm{safe}}(s)\subseteq\mathcal A(s).
\]

Policy chỉ được chọn hành động thuộc tập an toàn:

\[
\pi(a\mid s)=0
\quad\text{nếu }a\notin\mathcal A_{\mathrm{safe}}(s).
\]

Ví dụ:
- Không cho robot tăng tốc nếu khoảng cách đến vật cản quá nhỏ.
- Không cho hệ thống pin chọn mức dòng vượt giới hạn.
- Không cho bộ điều khiển nhiệt tăng công suất nếu nhiệt độ đã gần ngưỡng bảo vệ.

Tập hành động an toàn có thể được xác định bằng quy tắc vật lý, giới hạn phần cứng, mô hình chuyển trạng thái hoặc một bộ kiểm tra riêng.

### 5.2. Action masking

Action masking loại các hành động không hợp lệ trước khi policy lấy mẫu hoặc chọn argmax.

Ví dụ:
- Hành động bị cấm nhận logit \(-\infty\) trước softmax.
- Hành động bị cấm bị loại khỏi tập argmax.
- Nếu dùng epsilon-greedy, bước khám phá cũng chỉ lấy trong tập hợp lệ.

Action masking cần được áp dụng nhất quán khi training và serving. Nếu chỉ mask khi triển khai, phân phối dữ liệu huấn luyện có thể khác; nếu chỉ mask khi train, policy online vẫn có thể phát ra hành động bị cấm.

### 5.3. Safety shield

Safety shield kiểm tra hành động đề xuất trước khi gửi tới môi trường:

1. Policy đề xuất hành động \(a\).
2. Shield đánh giá hành động theo ràng buộc an toàn.
3. Nếu hành động không an toàn, shield thay bằng hành động dự phòng hoặc hành động gần nhất được phép.
4. Ghi log quyết định của shield để theo dõi.

Shield có thể dựa trên:
- Giới hạn trạng thái và hành động.
- Mô hình dự đoán chuyển trạng thái.
- Reachability analysis.
- Control barrier function.
- Backup controller đã được kiểm chứng.

Một shield dựa trên mô hình không hoàn hảo vẫn có thể bỏ sót nguy hiểm. Cần đánh giá độ tin cậy của model, sai số dự báo và các trường hợp ngoài phân phối.

### 5.4. Không có hành động an toàn khả dụng

Có trạng thái mà mọi hành động trong policy đều bị mask. Hệ thống cần quy tắc rõ:
- Chuyển sang emergency stop.
- Dùng backup policy đã kiểm chứng.
- Giảm công suất hoặc đưa thiết bị về trạng thái an toàn.
- Dừng tác vụ và báo lỗi.

Không được âm thầm mở lại hành động nguy hiểm chỉ để tránh danh sách rỗng.

### 5.5. Hard safety và learned penalty

| Cơ chế | Cách hoạt động | Giới hạn |
| --- | --- | --- |
| Hard action constraint | Loại hành động vi phạm quy tắc | Cần biết hoặc kiểm tra được tập hành động an toàn |
| Safety shield | Kiểm tra và thay hành động trước khi thực thi | Phụ thuộc chất lượng mô hình/kiểm tra |
| Backup controller | Chuyển quyền điều khiển khi có nguy cơ | Cần thiết kế và xác minh riêng |
| Cost penalty | Học cách tránh hành vi gây cost | Không bảo đảm không vi phạm |
| Lagrangian constraint | Điều chỉnh trade-off giữa reward và cost | Tối ưu kỳ vọng, không tự bảo đảm an toàn từng bước |

Trong ứng dụng có rủi ro vật lý, penalty học được nên là một lớp bổ sung; giới hạn an toàn bắt buộc cần cơ chế thực thi phù hợp.

## 6. Đánh giá reward và cost bằng hai value functions

### 6.1. Reward value

Với policy \(\pi\):

\[
V_R^\pi(s)
=
\mathbb E_\pi
\left[
\sum_{t=0}^{T-1}\gamma_R^tR_{t+1}
\mid S_0=s
\right].
\]

Đây là reward return kỳ vọng từ trạng thái \(s\).

### 6.2. Cost value

Tương tự:

\[
V_C^\pi(s)
=
\mathbb E_\pi
\left[
\sum_{t=0}^{T-1}\gamma_C^tC_{t+1}
\mid S_0=s
\right].
\]

Cost value cho biết cost kỳ vọng trong tương lai nếu tiếp tục theo policy.

Có thể định nghĩa action values \(Q_R^\pi(s,a)\) và \(Q_C^\pi(s,a)\) tương ứng cho hành động đầu tiên.

### 6.3. Bellman expectation equations

Với cùng discount factor \(\gamma\), hai phương trình có dạng:

\[
V_R^\pi(s)
=
\sum_a\pi(a\mid s)
\sum_{s',r,c}p(s',r,c\mid s,a)
[r+\gamma V_R^\pi(s')],
\]

\[
V_C^\pi(s)
=
\sum_a\pi(a\mid s)
\sum_{s',r,c}p(s',r,c\mid s,a)
[c+\gamma V_C^\pi(s')].
\]

Nếu reward và cost dùng discount factor khác nhau, thay \(\gamma\) tương ứng trong mỗi phương trình.

### 6.4. Vì sao cần hai critic?

Nếu chỉ ước lượng reward value, agent không biết policy hiện tại đang tiêu thụ bao nhiêu cost. Hai critic giúp:
- Ước lượng reward để tối ưu mục tiêu.
- Ước lượng cost để kiểm tra ngân sách.
- Tạo advantage riêng cho reward và cost.
- Theo dõi cost theo trạng thái hoặc nhóm tình huống.

Trong actor-critic constrained RL, critic reward và critic cost thường được học song song. Sai số của critic cost có thể khiến policy vi phạm constraint, vì vậy cần đánh giá và hiệu chỉnh critic cost cẩn thận.

## 7. Lagrangian relaxation

### 7.1. Chuyển constraint thành multiplier

Bài toán một constraint:

\[
\max_\pi J_R(\pi)
\quad\text{subject to}\quad
J_C(\pi)\le d.
\]

Xây dựng Lagrangian:

\[
\mathcal L(\pi,\lambda)
=
J_R(\pi)-\lambda(J_C(\pi)-d),
\qquad \lambda\ge0.
\]

Trong đó \(\lambda\) là Lagrange multiplier, còn gọi là dual variable.

- Nếu cost vượt ngân sách, \(J_C-d>0\), multiplier có xu hướng tăng.
- Nếu cost thấp hơn ngân sách, multiplier có thể giảm về 0.
- Khi multiplier lớn, cost bị phạt mạnh hơn trong mục tiêu policy.

### 7.2. Mục tiêu policy với multiplier cố định

Với \(\lambda\) cố định, policy có thể được tối ưu theo reward điều chỉnh:

\[
J_\lambda(\pi)
=
J_R(\pi)-\lambda J_C(\pi).
\]

Hạng \(\lambda d\) không phụ thuộc policy nên không làm thay đổi policy tối ưu ở bước primal.

Trong MDP, có thể xem reward điều chỉnh:

\[
r_\lambda(s,a,s')=
r(s,a,s')-\lambda c(s,a,s').
\]

Sau đó dùng thuật toán tối ưu MDP cho reward điều chỉnh, trong khi cập nhật multiplier ở bước dual.

### 7.3. Cập nhật dual variable

Một cập nhật projected dual ascent phổ biến:

\[
\lambda_{k+1}
=
\max\left(
0,\lambda_k+\eta_\lambda(\hat J_C(\pi_k)-d)
\right).
\]

Trong đó:
- \(\hat J_C(\pi_k)\) là cost ước lượng từ rollout hoặc critic.
- \(d\) là ngân sách.
- \(\eta_\lambda\) là learning rate của dual update.

Nếu cost vượt ngân sách, \(\lambda\) tăng để khiến policy coi cost quan trọng hơn. Nếu cost thấp hơn ngân sách, \(\lambda\) có thể giảm.

### 7.4. Primal-dual training loop

Một quy trình đơn giản:

1. Khởi tạo policy parameters \(\theta\) và multiplier \(\lambda\ge0\).
2. Thu thập trajectory bằng policy hiện tại.
3. Ước lượng reward return và cost return.
4. Cập nhật critic reward và critic cost.
5. Cập nhật policy theo reward advantage trừ multiplier nhân cost advantage.
6. Ước lượng mức cost của policy.
7. Cập nhật \(\lambda\) theo chênh lệch cost-budget.
8. Lặp lại và theo dõi cả reward lẫn constraint violation.

Với policy gradient, một dạng hướng cập nhật actor là:

\[
\nabla_\theta J_R(\pi_\theta)
-\lambda\nabla_\theta J_C(\pi_\theta).
\]

Đây là biểu thức trực giác cho một constraint. Cách tính gradient thực tế phụ thuộc thuật toán policy gradient, estimator, baseline và cách xử lý trajectory.

### 7.5. Nhiều constraints

Với \(m\) constraints:

\[
\mathcal L(\pi,\boldsymbol\lambda)
=
J_R(\pi)
-
\sum_{j=1}^{m}
\lambda_j(J_{C_j}(\pi)-d_j).
\]

Mỗi constraint có multiplier riêng:

\[
\lambda_{j,k+1}
=
\max\left(
0,\lambda_{j,k}
+\eta_j(\hat J_{C_j}(\pi_k)-d_j)
\right).
\]

Điều này cho phép hệ thống điều chỉnh riêng năng lượng, va chạm, chi phí tài chính hoặc mức độ vi phạm SLA.

### 7.6. Lagrangian không phải safety guarantee

Lagrangian method giải quyết constraint qua tối ưu kỳ vọng. Nó không tự bảo đảm:
- Mọi trajectory đều an toàn.
- Không có bước nào vi phạm giới hạn.
- Critic cost luôn chính xác.
- Policy không gặp tình huống ngoài phân phối train.
- Constraint sẽ được thỏa trong mọi lần chạy với dữ liệu hữu hạn.

Cần kết hợp với action constraints, shield, kiểm thử stress và monitoring nếu hậu quả vi phạm nghiêm trọng.

## 8. Constrained policy improvement

### 8.1. So sánh hành động theo reward và cost

Với một hành động tại trạng thái \(s\), ta có:
- \(Q_R^\pi(s,a)\): reward value.
- \(Q_C^\pi(s,a)\): cost value.

Một score Lagrangian đơn giản:

\[
Q_\lambda^\pi(s,a)
=
Q_R^\pi(s,a)-\lambda Q_C^\pi(s,a).
\]

Policy greedy theo score này chọn hành động có trade-off tốt hơn với multiplier hiện tại.

### 8.2. Tập hành động khả thi

Nếu có tập safe actions, chỉ xét:

\[
a\in\mathcal A_{\mathrm{safe}}(s).
\]

Khi đó, chọn:

\[
a^*\in
\arg\max_{a\in\mathcal A_{\mathrm{safe}}(s)}
Q_\lambda^\pi(s,a).
\]

Hard safety filter và Lagrangian có vai trò khác nhau:
- Safety filter loại hành động bị cấm.
- Lagrangian điều chỉnh trade-off giữa reward và cost trong tập còn lại.

### 8.3. Policy stochastic có thể cần thiết

Trong CMDP, policy ngẫu nhiên đôi khi cần để đạt một điểm trên biên reward-cost mà deterministic policy không thể đạt chính xác.

Ví dụ, một policy có thể chọn hành động nhanh với xác suất 0,3 và hành động an toàn với xác suất 0,7. Expected cost có thể nằm đúng trong ngân sách, trong khi cả hai hành động đều có kết quả riêng.

Điều này không có nghĩa ngẫu nhiên hóa luôn phù hợp với an toàn vật lý. Nếu một hành động bị cấm, không được chọn nó chỉ với xác suất nhỏ; hard constraint vẫn phải loại bỏ.

## 9. Exploration có kiểm soát rủi ro

### 9.1. Vì sao exploration nguy hiểm?

Trong training, agent thử hành động để khám phá reward. Nếu mỗi lần thử có thể gây va chạm, quá nhiệt hoặc hỏng thiết bị, exploration không thể được xem là miễn phí.

Một policy cuối cùng an toàn không đồng nghĩa toàn bộ quá trình học cũng an toàn.

### 9.2. Các lớp bảo vệ khi exploration

Có thể kết hợp:

- Huấn luyện trong simulator đã kiểm tra trước.
- Giới hạn action space ở vùng được phép.
- Safety shield trước khi gửi hành động tới môi trường thật.
- Backup controller và emergency stop.
- Giới hạn tốc độ, năng lượng hoặc thời gian thử nghiệm.
- Human supervision cho các tình huống chưa được xác nhận.
- Conservative exploration ưu tiên hành động có dữ liệu hỗ trợ.
- Reset về trạng thái an toàn khi phát hiện nguy cơ.

### 9.3. Safe baseline policy

Trước khi thử policy mới, nên có một policy dự phòng đáp ứng giới hạn vận hành đã được xác minh trong phạm vi điều kiện đã kiểm thử.

Khi policy mới:
- Đề xuất hành động không hợp lệ.
- Vượt cost threshold.
- Gặp trạng thái ngoài vùng hỗ trợ.
- Không nhận được dữ liệu cảm biến cần thiết.

Hệ thống có thể chuyển về backup policy hoặc dừng tác vụ theo quy tắc đã định.

### 9.4. Offline RL cũng có rủi ro riêng

Huấn luyện offline không tương tác trực tiếp với môi trường trong quá trình tối ưu, nhưng policy có thể chọn hành động ngoài phân phối dữ liệu thu thập. Giá trị Q ngoại suy sai có thể khiến agent tin rằng một hành động chưa được kiểm chứng là rất tốt.

Cần:
- Theo dõi support của dữ liệu.
- Dùng conservative objectives hoặc policy constraints phù hợp.
- Kiểm thử trên simulator và scenario độc lập.
- Không triển khai trực tiếp hành động ngoài vùng đã được xác minh.

## 10. Đo lường vi phạm và tail risk

### 10.1. Không chỉ báo cáo reward trung bình

Một báo cáo đánh giá constrained RL nên có ít nhất:

| Nhóm | Metric ví dụ | Câu hỏi |
| --- | --- | --- |
| Reward | Mean return, median, lower percentile | Policy đạt lợi ích thế nào? |
| Cost | Mean cost, cost per episode | Có nằm trong ngân sách kỳ vọng không? |
| Violation | Violation rate, số lần vi phạm | Vi phạm xảy ra thường xuyên đến đâu? |
| Severity | Max cost, severity-weighted cost | Vi phạm nặng đến mức nào? |
| Tail risk | VaR, CVaR, worst percentile | Những episode xấu nhất ra sao? |
| Reliability | Confidence interval, variance across seeds | Kết quả có ổn định không? |

### 10.2. Violation rate

Nếu \(N\) episode được đánh giá và \(N_v\) episode có ít nhất một vi phạm:

\[
ViolationRate=\frac{N_v}{N}.
\]

Cần xác định một episode được coi là vi phạm khi:
- Có bất kỳ bước nào vi phạm.
- Tổng cost vượt ngân sách.
- Có sự kiện thuộc danh sách nguy hiểm.
- Hay một quy tắc kết hợp các điều kiện trên.

Định nghĩa phải cố định trước khi so sánh policy.

### 10.3. Expected cost không thay thế violation rate

Hai policy có thể có cùng expected cost nhưng phân phối khác nhau:
- Policy A tạo cost nhỏ trong mọi episode.
- Policy B có cost bằng 0 ở phần lớn episode nhưng rất lớn ở một số ít episode.

Mean cost có thể giống nhau, nhưng mức độ rủi ro không giống nhau. Cần xem histogram, quantile, violation rate và CVaR.

### 10.4. CVaR trên episode cost

Nếu cost episode là \(C_1,\ldots,C_N\), có thể ước lượng:
1. Tính quantile ở mức \(\alpha\).
2. Xác định các episode ở phần đuôi trên.
3. Tính cost trung bình trong phần đuôi theo định nghĩa CVaR đã chọn.

Với dữ liệu hữu hạn và quantile có ties, nên dùng định nghĩa empirical CVaR nhất quán, chẳng hạn tối ưu biểu thức threshold \(\eta\), thay vì luôn lấy đúng một số nguyên episode cao nhất rồi bỏ qua ties.

### 10.5. Confidence interval và số episode

Tỷ lệ vi phạm ước lượng từ ít episode có độ bất định lớn. Cần báo cáo khoảng tin cậy hoặc kiểm định phù hợp.

Một quy tắc gần đúng thường dùng: nếu quan sát \(N\) episode độc lập và không thấy vi phạm nào, cận trên 95% cho xác suất vi phạm xấp xỉ \(3/N\). Ví dụ, 0 vi phạm trong 100 episode vẫn chỉ cho cận trên gần 3%, không chứng minh xác suất vi phạm bằng 0.

Quy tắc này giả định episode độc lập và cùng phân phối; nếu episode phụ thuộc hoặc môi trường thay đổi, cần phương pháp đánh giá phù hợp hơn.

### 10.6. Kiểm tra nhiều seed và nhiều scenario

Một policy có thể an toàn trong một seed nhưng vi phạm ở seed khác. Nên:
- Chạy nhiều random seeds.
- Kiểm tra nhiều cấu hình môi trường.
- Bao phủ trạng thái biên và trường hợp hiếm.
- Stress test với nhiễu cảm biến hoặc độ trễ.
- Báo cáo kết quả theo từng nhóm scenario, không chỉ gộp trung bình.

## 11. Robustness và distribution shift

### 11.1. Constraint chỉ đáng tin trong phạm vi đã kiểm tra

Một policy thỏa cost budget trên simulator không tự động thỏa khi:
- Dynamics thực khác simulator.
- Cảm biến bị nhiễu hoặc mất dữ liệu.
- Tải hệ thống thay đổi.
- User hoặc đối tượng khác hành xử ngoài dữ liệu train.
- Thiết bị bị hao mòn hoặc hiệu chuẩn lệch.

### 11.2. Robust constraints

Có thể xét một tập mô hình hoặc điều kiện môi trường \(\mathcal P\):

\[
\max_\pi\min_{P\in\mathcal P}J_R(\pi;P)
\]

với:

\[
\max_{P\in\mathcal P}J_C(\pi;P)\le d.
\]

Đây là cách diễn đạt một dạng robust optimization: policy phải kiểm soát cost trên các dynamics thuộc tập bất định đã định nghĩa.

Robustness phụ thuộc chất lượng tập \(\mathcal P\). Nếu tình huống thật nằm ngoài tập này, bảo đảm vẫn không áp dụng.

### 11.3. Monitoring sau triển khai

Theo dõi:
- Cost trung bình và cost theo cửa sổ thời gian.
- Tỷ lệ vi phạm và severity.
- Số lần shield phải can thiệp.
- Phân phối trạng thái và hành động.
- Tỷ lệ fallback/emergency stop.
- Dữ liệu cảm biến thiếu hoặc stale.
- Sai khác giữa predicted cost và observed cost.

Khi phát hiện vượt ngưỡng:
- Hạn chế hoặc dừng policy mới.
- Chuyển sang backup controller.
- Thu thập dữ liệu điều tra.
- Cập nhật simulator hoặc constraint model.
- Chỉ mở lại phạm vi vận hành sau khi đánh giá phù hợp.

## 12. Ví dụ MDP có reward và safety cost

Xét một tác tử có hai trạng thái ra quyết định:

- **A – Approach:** đang tiếp cận khu vực mục tiêu.
- **B – Execute:** đã tới khu vực thao tác.
- **T – Terminal:** episode kết thúc.

Mỗi trạng thái có hai hành động: safe và fast.

### 12.1. Dynamics và reward/cost

Tại trạng thái A:

| Hành động | Xác suất | Trạng thái kế tiếp | Reward | Cost | Vi phạm? |
| --- | ---: | --- | ---: | ---: | --- |
| safe | 1,0 | B | 1 | 0 | Không |
| fast | 0,8 | B | 4 | 1 | Không |
| fast | 0,2 | T | -10 | 8 | Có |

Tại trạng thái B:

| Hành động | Xác suất | Trạng thái kế tiếp | Reward | Cost | Vi phạm? |
| --- | ---: | --- | ---: | ---: | --- |
| safe | 1,0 | T | 3 | 0 | Không |
| fast | 0,9 | T | 8 | 2 | Không |
| fast | 0,1 | T | -8 | 10 | Có |

Chọn discount factor \(\gamma=0.9\). Cost episode là tổng cost chiết khấu. Sự kiện vi phạm được tính riêng bằng xác suất có ít nhất một transition mang cờ vi phạm.

### 12.2. Policy an toàn

Policy luôn chọn safe ở A và B:

\[
J_R=1+0.9(3)=3.7,
\qquad
J_C=0.
\]

Xác suất có vi phạm bằng 0 trong MDP minh họa này.

### 12.3. Policy safe tại A, fast tại B

Tại B, hành động fast có:
- Reward kỳ vọng: \(0.9(8)+0.1(-8)=6.4\).
- Cost kỳ vọng: \(0.9(2)+0.1(10)=2.8\).
- Xác suất vi phạm: \(0.1\).

Vì policy đến B sau hành động safe ở A:

\[
J_R=1+0.9(6.4)=6.76.
\]

\[
J_C=0.9(2.8)=2.52.
\]

Xác suất episode có vi phạm là \(0.9(0.1)=0.09\).

Policy này tăng reward so với safe policy nhưng cost kỳ vọng và violation probability đều tăng.

### 12.4. Policy fast tại cả A và B

Ở A, hành động fast:
- Có xác suất 0,8 đến B với reward 4, cost 1.
- Có xác suất 0,2 kết thúc với reward -10, cost 8 và vi phạm.

Nếu đến B, policy tiếp tục fast. Khi đó:

\[
J_R=
0.8[4+0.9(6.4)]+0.2(-10)
=5.808.
\]

\[
J_C=
0.8[1+0.9(2.8)]+0.2(8)
=4.416.
\]

Xác suất có ít nhất một vi phạm:

\[
P(\text{vi phạm})
=
0.2+0.8(0.1)=0.28.
\]

Reward cao hơn safe policy nhưng cả expected cost và violation probability đều lớn.

### 12.5. Policy ngẫu nhiên tại B

Giữ safe tại A. Tại B:
- Chọn fast với xác suất 0,3.
- Chọn safe với xác suất 0,7.

Khi đó:

\[
J_R=1+0.9[0.7(3)+0.3(6.4)]=4.618.
\]

\[
J_C=0.9[0.3(2.8)]=0.756.
\]

Xác suất vi phạm:

\[
P(\text{vi phạm})=0.9(0.3)(0.1)=0.027.
\]

Với ngân sách expected cost \(d=1.0\), policy ngẫu nhiên này thỏa expected cost constraint. Tuy nhiên, nó vẫn có xác suất vi phạm 2,7%; nếu yêu cầu chance constraint là không quá 2%, policy này không thỏa.

Ví dụ cho thấy cần đánh giá đúng loại constraint. Thỏa ngân sách cost kỳ vọng không đồng nghĩa thỏa giới hạn xác suất vi phạm.

## 13. Cài đặt đánh giá CMDP bằng NumPy/Python

Ví dụ dùng transition model ở phần trước. Hàm đánh giá tính riêng reward return, discounted cost và xác suất có ít nhất một vi phạm trong episode.

### 13.1. Khai báo MDP

~~~python
import numpy as np

# Each transition is:
# (probability, next_state, reward, cost, violation, terminal)
mdp = {
    "A": {
        "safe": [
            (1.0, "B", 1.0, 0.0, False, False),
        ],
        "fast": [
            (0.8, "B", 4.0, 1.0, False, False),
            (0.2, "T", -10.0, 8.0, True, True),
        ],
    },
    "B": {
        "safe": [
            (1.0, "T", 3.0, 0.0, False, True),
        ],
        "fast": [
            (0.9, "T", 8.0, 2.0, False, True),
            (0.1, "T", -8.0, 10.0, True, True),
        ],
    },
    "T": {},
}

gamma = 0.9
~~~

### 13.2. Đánh giá policy cố định

Policy được biểu diễn bằng phân phối xác suất hành động tại mỗi trạng thái. Vì MDP minh họa có cấu trúc A → B → T, có thể tính value theo thứ tự ngược.

~~~python
def evaluate_policy(policy, mdp, gamma=0.9):
    reward_value = {"T": 0.0}
    cost_value = {"T": 0.0}
    violation_probability = {"T": 0.0}

    # Reverse topological order for this small episodic MDP.
    for state in ["B", "A"]:
        expected_reward = 0.0
        expected_cost = 0.0
        probability_of_violation = 0.0

        for action, action_probability in policy[state].items():
            for (
                transition_probability,
                next_state,
                reward,
                cost,
                violation,
                terminal,
            ) in mdp[state][action]:

                continuation_reward = (
                    0.0 if terminal else reward_value[next_state]
                )
                continuation_cost = (
                    0.0 if terminal else cost_value[next_state]
                )
                future_violation_probability = (
                    0.0 if terminal
                    else violation_probability[next_state]
                )

                expected_reward += (
                    action_probability
                    * transition_probability
                    * (reward + gamma * continuation_reward)
                )

                expected_cost += (
                    action_probability
                    * transition_probability
                    * (cost + gamma * continuation_cost)
                )

                # An episode is unsafe if this transition violates
                # the rule or a later transition violates it.
                transition_violation_probability = (
                    1.0 if violation
                    else future_violation_probability
                )

                probability_of_violation += (
                    action_probability
                    * transition_probability
                    * transition_violation_probability
                )

        reward_value[state] = expected_reward
        cost_value[state] = expected_cost
        violation_probability[state] = probability_of_violation

    return {
        "reward": reward_value["A"],
        "expected_cost": cost_value["A"],
        "violation_probability": violation_probability["A"],
    }
~~~

Xác suất vi phạm được tính theo sự kiện “có ít nhất một vi phạm”. Khi một transition đã vi phạm, episode được tính là vi phạm dù sau đó không còn transition nào.

### 13.3. So sánh các policy

~~~python
policies = {
    "safe": {
        "A": {"safe": 1.0},
        "B": {"safe": 1.0},
    },
    "fast_at_B": {
        "A": {"safe": 1.0},
        "B": {"safe": 0.3, "fast": 0.7},
    },
    "fast_everywhere": {
        "A": {"fast": 1.0},
        "B": {"fast": 1.0},
    },
}

results = []

for name, policy in policies.items():
    metrics = evaluate_policy(policy, mdp, gamma)
    results.append({
        "policy": name,
        **metrics,
    })

for row in results:
    print(row)
~~~

Trong ví dụ fast_at_B, xác suất chọn fast là 0,7 để minh họa một policy có reward cao hơn; policy có xác suất fast 0,3 tại B được phân tích riêng ở phần tính tay.

### 13.4. Tìm policy ngẫu nhiên thỏa ngân sách

Với MDP nhỏ, có thể duyệt một lưới xác suất để minh họa constrained policy selection. Đây không phải cách mở rộng cho không gian policy lớn; nó giúp nhìn rõ trade-off.

~~~python
budget = 1.0
probabilities = np.linspace(0.0, 1.0, 21)

feasible_candidates = []

for fast_at_A in probabilities:
    for fast_at_B in probabilities:
        policy = {
            "A": {
                "safe": 1.0 - fast_at_A,
                "fast": fast_at_A,
            },
            "B": {
                "safe": 1.0 - fast_at_B,
                "fast": fast_at_B,
            },
        }

        metrics = evaluate_policy(policy, mdp, gamma)

        if metrics["expected_cost"] <= budget:
            feasible_candidates.append({
                "fast_at_A": fast_at_A,
                "fast_at_B": fast_at_B,
                **metrics,
            })

best_feasible = max(
    feasible_candidates,
    key=lambda row: row["reward"],
)

print("Best feasible policy on this grid:")
print(best_feasible)
~~~

Grid search chọn policy có reward lớn nhất trong các policy được thử và thỏa expected cost budget. Độ chính xác phụ thuộc bước lưới; policy tốt nhất trên lưới chưa chắc là policy tối ưu liên tục.

### 13.5. Dual variable update

Một bước cập nhật multiplier:

~~~python
def update_lagrange_multiplier(
    lagrange_multiplier,
    observed_cost,
    cost_budget,
    learning_rate,
):
    updated = (
        lagrange_multiplier
        + learning_rate * (observed_cost - cost_budget)
    )
    return max(0.0, updated)


lambda_cost = 0.5
estimated_cost = 1.4
cost_budget = 1.0

lambda_cost = update_lagrange_multiplier(
    lambda_cost,
    estimated_cost,
    cost_budget,
    learning_rate=0.1,
)

print("Updated cost multiplier:", lambda_cost)
~~~

Cost ước lượng vượt ngân sách nên multiplier tăng. Trong training thực tế, estimated_cost thường được lấy từ nhiều trajectory hoặc critic; một episode đơn lẻ có thể rất nhiễu.

## 14. Đánh giá trên nhiều episode

### 14.1. Thu thập episode metrics

Khi đánh giá trong simulator hoặc môi trường thật, ghi cho mỗi episode:
- Total reward.
- Total cost.
- Có vi phạm hay không.
- Số lần vi phạm.
- Mức độ nghiêm trọng lớn nhất.
- Có kích hoạt safety shield hoặc fallback không.
- Scenario và seed.

Không chỉ ghi reward cuối cùng; nếu không có cost logs, không thể đánh giá constraint.

### 14.2. Tính metric cơ bản

~~~python
import numpy as np

episode_rewards = np.array([8.2, 9.1, 7.8, 10.0, 6.5])
episode_costs = np.array([0.0, 0.2, 3.0, 0.1, 0.0])
episode_violations = np.array([False, False, True, False, False])

summary = {
    "mean_reward": episode_rewards.mean(),
    "median_reward": np.median(episode_rewards),
    "mean_cost": episode_costs.mean(),
    "max_cost": episode_costs.max(),
    "violation_rate": episode_violations.mean(),
}

print(summary)
~~~

Mean cost trong ví dụ là 0,66 nhưng violation rate là 20%. Mean cost thấp không có nghĩa tỷ lệ vi phạm thấp.

### 14.3. Ước lượng empirical CVaR

Một cách minh họa đơn giản là tính quantile rồi lấy trung bình phần cost lớn hơn hoặc bằng quantile. Khi có ties hoặc mẫu nhỏ, nên dùng định nghĩa empirical CVaR tối ưu theo threshold để xử lý nhất quán.

~~~python
def empirical_upper_cvar(costs, alpha=0.95):
    costs = np.asarray(costs, dtype=float)

    if costs.ndim != 1 or len(costs) == 0:
        raise ValueError("costs must be a non-empty one-dimensional array.")

    if not 0.0 <= alpha < 1.0:
        raise ValueError("alpha must be in [0, 1).")

    threshold = np.quantile(costs, alpha)
    tail = costs[costs >= threshold]

    return float(tail.mean())


print(
    "Empirical upper-tail CVaR:",
    empirical_upper_cvar(episode_costs, alpha=0.8),
)
~~~

Đây là ước lượng tail đơn giản để minh họa. Với sample nhỏ, quantile rời rạc và ties có thể làm số phần tử tail thay đổi; trong báo cáo quan trọng, nên dùng một estimator CVaR được định nghĩa trước và nêu rõ cách xử lý ties.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ tối ưu reward trung bình | Policy có thể chấp nhận vi phạm hiếm nhưng nghiêm trọng | Theo dõi cost, violation rate và tail risk |
| Gộp mọi cost vào reward bằng trọng số tùy ý | Không rõ constraint có được thỏa hay không | Định nghĩa CMDP budget riêng |
| Nghĩ expected cost thấp nghĩa là mọi episode an toàn | Một số episode vẫn có thể vượt ngưỡng | Đánh giá chance constraint và per-episode violations |
| Dùng một cost cho nhiều loại rủi ro | Mất khả năng kiểm soát từng giới hạn | Dùng vector constraints khi cần |
| Cost thiếu đơn vị hoặc cửa sổ | Ngân sách không thể diễn giải | Định nghĩa cost per-step/per-episode và đơn vị |
| Lagrangian multiplier cố định | Trade-off không tự điều chỉnh khi vi phạm | Cập nhật dual variable theo cost-budget |
| Coi Lagrangian là bảo đảm hard safety | Policy vẫn có thể phát hành động nguy hiểm | Kết hợp action mask, shield và fallback |
| Không bảo vệ lúc exploration | Training có thể gây hư hại trước khi policy hội tụ | Simulator, safe baseline và safety shield |
| Mask hành động chỉ lúc serving | Train-serving mismatch | Áp dụng cùng action constraints ở train và serving |
| Không có fallback khi mọi hành động bị mask | Hệ thống có thể lỗi hoặc chọn hành động tùy tiện | Emergency stop hoặc backup controller |
| Chỉ đo số lần vi phạm, bỏ qua severity | Vi phạm nặng và nhẹ bị xem như nhau | Ghi cost theo mức độ nghiêm trọng |
| Đánh giá trên quá ít episode | Ước lượng violation rate thiếu tin cậy | Nhiều episode, nhiều seed và confidence interval |
| Chỉ thử một simulator | Bỏ qua distribution shift | Stress test và kiểm tra scenario ngoài mẫu |
| Critic cost sai lệch | Actor tin rằng policy an toàn hơn thực tế | Đánh giá cost prediction và dùng conservative margin |
| Dùng CVaR nhưng không định nghĩa tail | Các nhóm báo cáo không thể so sánh | Ghi rõ alpha, episode cost và estimator |
| Không log shield intervention | Không biết policy thường xuyên dựa vào safety layer | Theo dõi số lần và nguyên nhân can thiệp |

## 16. Bài tập tự kiểm tra

### Bài 1. Reward và cost

Một robot nhận reward khi tiến gần mục tiêu và cost khi đi vào vùng cấm.

**Câu hỏi:** Vì sao không chỉ trừ một penalty lớn vào reward rồi bỏ qua cost metric?

**Tự đối chiếu:** Penalty có thể tạo trade-off nhưng không cho biết constraint có được thỏa hay không. Cần đo cost và vi phạm riêng.

### Bài 2. Expected cost constraint

Hai policy đều có expected cost bằng 1. Policy A có cost 1 ở mọi episode; policy B có cost 0 ở 90% episode và cost 10 ở 10% episode.

**Câu hỏi:** Chỉ nhìn expected cost có phân biệt được tail risk không?

**Tự đối chiếu:** Không. Cần xem phân phối cost, violation rate, quantile và CVaR.

### Bài 3. Chance constraint

Một policy có xác suất một episode xảy ra va chạm là 0,015.

**Câu hỏi:** Policy có thỏa constraint \(P(\text{collision})\le0.01\) không?

**Tự đối chiếu:** Không. 0,015 lớn hơn ngân sách 0,01.

### Bài 4. Lagrange multiplier

Cost quan sát được là 1,4, ngân sách là 1,0 và learning rate là 0,1. Multiplier hiện tại là 0,5.

**Câu hỏi:** Multiplier mới bằng bao nhiêu?

**Tự đối chiếu:**

\[
\lambda'=\max(0,0.5+0.1(1.4-1.0))=0.54.
\]

### Bài 5. Action masking

Tại trạng thái gần vật cản, hành động tăng tốc bị xác định là không an toàn.

**Câu hỏi:** Nếu dùng epsilon-greedy, hành động tăng tốc có được xuất hiện trong nhánh khám phá không?

**Tự đối chiếu:** Không. Cả greedy selection và random exploration phải chỉ lấy từ safe action set.

### Bài 6. Terminal cost

Một hành động nhận reward 5, cost 3 rồi kết thúc episode.

**Câu hỏi:** Có được bỏ cost 3 vì trạng thái kế tiếp là terminal không?

**Tự đối chiếu:** Không. Cost của transition đi vào terminal vẫn được tính; chỉ continuation cost sau terminal bằng 0.

### Bài 7. Cost value

**Câu hỏi:** \(V_C^\pi(s)\) cho biết điều gì?

**Tự đối chiếu:** Cost return kỳ vọng từ trạng thái s nếu tiếp tục theo policy pi.

### Bài 8. Expected constraint và hard constraint

Một hệ thống có ngân sách năng lượng trung bình nhưng cũng có giới hạn dòng điện tối đa không được vượt.

**Câu hỏi:** Có thể dùng một expected cost constraint cho cả hai không?

**Tự đối chiếu:** Ngân sách năng lượng có thể là expected cost constraint. Dòng điện tối đa cần hard per-step constraint hoặc safety layer kiểm tra trực tiếp.

### Bài 9. CVaR

**Câu hỏi:** CVaR 95% của episode cost tập trung vào phần nào?

**Tự đối chiếu:** Phần đuôi trên khoảng 5% cost lớn nhất theo định nghĩa CVaR ở mức 0,95.

### Bài 10. Safe exploration

Một policy mới có reward mô phỏng cao nhưng chưa được thử trên phần cứng thật.

**Câu hỏi:** Có nên để policy tự do khám phá toàn bộ action space ngay lần triển khai đầu không?

**Tự đối chiếu:** Không. Cần simulator, giới hạn hành động, shield, backup controller và quy trình thử nghiệm có giám sát phù hợp.

### Bài 11. Đánh giá không có vi phạm

Một policy không vi phạm trong 100 episode độc lập.

**Câu hỏi:** Có thể kết luận xác suất vi phạm bằng 0 không?

**Tự đối chiếu:** Không. Theo quy tắc gần đúng 3/N, cận trên 95% vẫn xấp xỉ 3% nếu giả định độc lập và cùng phân phối.

## 17. Checklist xây dựng constrained reinforcement learning

- [ ] Xác định reward và mục tiêu tối ưu.
- [ ] Liệt kê riêng từng cost và rủi ro cần kiểm soát.
- [ ] Định nghĩa đơn vị, thời điểm, cửa sổ và cách cộng cost.
- [ ] Chọn expected cost, per-step hard constraint, chance constraint hoặc CVaR theo yêu cầu.
- [ ] Đặt ngân sách có căn cứ và xác định điều kiện khả thi.
- [ ] Xây dựng reward value và cost value riêng.
- [ ] Xem xét Lagrangian relaxation và cập nhật multiplier.
- [ ] Dùng action masking cho hành động không hợp lệ.
- [ ] Thiết kế safety shield và backup policy nếu có rủi ro vận hành.
- [ ] Xác định hành vi khi không còn hành động an toàn.
- [ ] Bảo vệ cả quá trình exploration và deployment.
- [ ] Kiểm tra cost model, reward model và sai số critic.
- [ ] Đánh giá reward, expected cost, violation rate và severity.
- [ ] Báo cáo quantile, CVaR và worst-case scenario.
- [ ] Chạy nhiều seeds, nhiều episodes và scenario độc lập.
- [ ] Tính confidence interval cho violation rate.
- [ ] Stress test với nhiễu, delay và distribution shift.
- [ ] Theo dõi shield intervention, fallback và emergency stop.
- [ ] Có ngưỡng dừng hoặc rollback khi constraint bị vi phạm.
- [ ] Chỉ mở rộng phạm vi hoạt động sau khi kiểm tra safety evidence.

## Ghi nhớ

Constrained Reinforcement Learning tối đa hóa reward trong khi giới hạn cost hoặc rủi ro. CMDP biểu diễn reward, cost, transition dynamics và ngân sách thành một bài toán tối ưu có ràng buộc. Expected cost constraint kiểm soát trung bình; chance constraint kiểm soát xác suất vi phạm; CVaR tập trung vào phần đuôi cost xấu. Không loại nào tự động bảo đảm mọi bước đều an toàn.

Lagrangian relaxation dùng multiplier để điều chỉnh mức phạt cost theo chênh lệch giữa cost ước lượng và ngân sách. Reward value và cost value nên được theo dõi riêng. Action masking, safety shield và backup controller có thể thực thi giới hạn hành động trực tiếp, nhất là khi một vi phạm đơn lẻ không thể chấp nhận.

Đánh giá policy phải báo cáo reward, expected cost, violation rate, severity, tail risk và độ bất định qua nhiều episode, seed và scenario. Exploration cũng cần được bảo vệ. Một policy có reward trung bình cao chỉ đáng tin khi các ràng buộc đã định nghĩa được kiểm tra bằng dữ liệu và cơ chế an toàn phù hợp.

