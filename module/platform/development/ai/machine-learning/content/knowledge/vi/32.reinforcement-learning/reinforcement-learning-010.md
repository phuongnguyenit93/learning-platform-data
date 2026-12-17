# Kiểm tra độ phủ trạng thái hành động và giới hạn lựa chọn chính sách khi log không chứa các hành động cần đánh giá

## Mục tiêu học tập

Trong học tăng cường (reinforcement learning), một chính sách mới có thể chọn những hành động khác với chính sách đã tạo ra dữ liệu log. Khi chỉ có dữ liệu lịch sử và không thể tương tác trực tiếp với môi trường, ta cần đánh giá chính sách từ dữ liệu ngoại tuyến (offline policy evaluation hoặc off-policy evaluation).

Đánh giá từ log chỉ đáng tin khi dữ liệu có đủ độ phủ ở những trạng thái và hành động mà chính sách mục tiêu có thể chọn. Nếu log không có một hành động tại trạng thái liên quan, ta không quan sát được phần thưởng và chuyển trạng thái do hành động đó gây ra. Một thuật toán thống kê không thể khôi phục bằng chứng thực nghiệm còn thiếu chỉ bằng cách tính lại trọng số.

Sau bài học, bạn có thể:

1. Phân biệt behavior policy, target policy, on-policy data và off-policy data.
2. Giải thích state coverage, action coverage và điều kiện positivity/support.
3. Kiểm tra xem các hành động mà target policy chọn có xuất hiện trong log ở những trạng thái phù hợp hay không.
4. Hiểu vì sao số lượt xuất hiện, propensity và chất lượng state representation đều ảnh hưởng đến độ tin cậy.
5. Đọc và kiểm tra log gồm state, action, reward, next state, terminal flag và behavior propensity.
6. Giải thích giới hạn của Importance Sampling, Weighted Importance Sampling, Direct Method, Doubly Robust và Fitted Q Evaluation.
7. Nhận biết khi một chính sách không thể được đánh giá đáng tin từ log hiện có.
8. Giới hạn tập hành động của chính sách mới theo vùng dữ liệu được hỗ trợ và đề xuất cách thu thập thêm dữ liệu an toàn.

Bài thuộc chương **Học tăng cường** trong module **AI_MACHINE_LEARNING**. Học tăng cường nghiên cứu cách một tác nhân chọn hành động để tối đa hóa tổng phần thưởng trong môi trường. Khi đánh giá hoặc cải thiện chính sách bằng dữ liệu đã ghi nhận, cần xem dữ liệu có bao phủ các quyết định mà chính sách mới sẽ đưa ra hay không.

## 1. Bài toán đánh giá chính sách từ dữ liệu log

Một quá trình ra quyết định có thể được mô tả bằng Markov Decision Process (MDP):

\[
\mathcal{M}=(\mathcal{S},\mathcal{A},P,R,\gamma).
\]

Trong đó:

- \(\mathcal{S}\): không gian trạng thái.
- \(\mathcal{A}\): không gian hành động.
- \(P(s'\mid s,a)\): xác suất chuyển từ trạng thái s sang trạng thái s' khi chọn a.
- \(R(s,a)\): phần thưởng kỳ vọng khi chọn hành động a tại trạng thái s.
- \(\gamma\in[0,1)\): hệ số chiết khấu.

Chính sách \(\pi(a\mid s)\) quy định xác suất chọn hành động a tại trạng thái s. Giá trị của chính sách có thể viết:

\[
V^\pi(s)=
\mathbb{E}_{\pi,P}
\left[
\sum_{t=0}^{T-1}\gamma^t r_t
\mid s_0=s
\right].
\]

Mục tiêu đánh giá thường là giá trị kỳ vọng từ phân phối trạng thái ban đầu:

\[
J(\pi)=\mathbb{E}_{s_0\sim d_0}[V^\pi(s_0)].
\]

### 1.1. Behavior policy và target policy

- **Behavior policy** \(\mu(a\mid s)\): chính sách đã tương tác với môi trường và tạo ra dữ liệu log.
- **Target policy** \(\pi(a\mid s)\): chính sách mới mà ta muốn đánh giá.

Ví dụ, một hệ thống đề xuất hành động điều khiển máy móc trước đây dùng chính sách an toàn \(\mu\). Nhóm phát triển tạo chính sách \(\pi\) để cải thiện hiệu suất. Trước khi triển khai \(\pi\), nhóm muốn ước lượng hiệu quả của nó từ các lần vận hành đã ghi log.

Nếu \(\pi=\mu\), dữ liệu là on-policy đối với chính sách đang đánh giá. Nếu \(\pi\ne\mu\), dữ liệu là off-policy và cần phương pháp xử lý khác biệt giữa hai chính sách.

### 1.2. Một trajectory trong log

Một trajectory (quỹ đạo) có dạng:

\[
\tau=(s_0,a_0,r_0,s_1,a_1,r_1,\ldots,s_T).
\]

Một log hữu ích thường cần lưu:

| Trường | Ý nghĩa |
| --- | --- |
| episode_id | Mã quỹ đạo hoặc phiên tương tác |
| step/time | Thứ tự bước và timestamp |
| state | Trạng thái tại thời điểm chọn hành động |
| action | Hành động thực tế đã chọn |
| reward | Phần thưởng quan sát được |
| next_state | Trạng thái tiếp theo |
| terminated | Episode kết thúc tự nhiên hay chưa |
| truncated | Episode bị cắt do giới hạn thời gian/hệ thống |
| behavior_prob | Xác suất behavior policy chọn đúng hành động đã ghi |
| policy_version | Phiên bản chính sách đã tạo hành động |

Trong một số hệ thống còn cần lưu context, constraint, action mask, thông tin cảm biến, phiên bản mô hình và thời điểm dữ liệu thực sự sẵn có. Thiếu các trường này có thể khiến việc tái tạo xác suất hành động hoặc trạng thái trở nên không chính xác.

## 2. State coverage và action coverage

Độ phủ (coverage) mô tả mức độ dữ liệu log đại diện cho các trạng thái và hành động liên quan đến chính sách cần đánh giá.

### 2.1. State coverage

State coverage trả lời câu hỏi: những trạng thái mà target policy có thể gặp có xuất hiện đủ trong dữ liệu log không?

Gọi \(d^\pi(s)\) là phân phối trạng thái khi chạy target policy và \(d^\mu(s)\) là phân phối trạng thái do behavior policy tạo ra. Một điều kiện hỗ trợ cần thiết là:

\[
d^\pi(s)>0 \Rightarrow d^\mu(s)>0.
\]

Nói cách khác, nếu target policy có thể đưa hệ thống đến một vùng trạng thái, dữ liệu behavior cần có quan sát ở vùng đó để đánh giá đáng tin.

Nếu target policy đi vào một vùng trạng thái chưa từng xuất hiện trong log, ta không có cơ sở thực nghiệm trực tiếp để biết phần thưởng và động lực chuyển trạng thái ở vùng đó.

### 2.2. Action coverage

Action coverage trả lời câu hỏi: tại một trạng thái liên quan, behavior policy đã từng chọn các hành động mà target policy có thể chọn chưa?

Với không gian hành động rời rạc, điều kiện support thường được viết:

\[
\boxed{
\pi(a\mid s)>0
\Rightarrow
\mu(a\mid s)>0
}
\]

cho các trạng thái s có liên quan dưới target policy.

Nếu target policy gán xác suất dương cho một hành động nhưng behavior policy có xác suất bằng 0 tại trạng thái đó, log không chứa ví dụ về kết quả của hành động này ở trạng thái tương ứng.

### 2.3. Joint state-action coverage

State coverage và action coverage phải được xem cùng nhau. Chỉ thấy hành động A ở đâu đó trong log không có nghĩa ta có thể đánh giá hành động A ở mọi trạng thái.

Ví dụ:

- Log có hành động tăng tốc ở trạng thái đường trống.
- Target policy muốn tăng tốc ở trạng thái đường trơn.
- Hành động tăng tốc đã xuất hiện, nhưng không xuất hiện trong vùng trạng thái đường trơn.

Độ phủ toàn cục của hành động không chứng minh có độ phủ cho cặp trạng thái-hành động cần đánh giá.

Một cách viết điều kiện support trên phân phối state-action:

\[
d^\pi(s)\pi(a\mid s)>0
\Rightarrow
d^\mu(s)\mu(a\mid s)>0.
\]

Đây là điều kiện hỗ trợ quan trọng cho off-policy evaluation. Trong các quá trình nhiều bước, cần quan tâm cả phân phối trạng thái được tạo ra sau những hành động trước đó, không chỉ kiểm tra từng hành động độc lập.

### 2.4. Positivity và overlap

Positivity (đôi khi gọi là overlap) yêu cầu behavior policy có xác suất dương với các hành động mà target policy cần đánh giá tại những trạng thái liên quan.

Nếu behavior policy có xác suất rất nhỏ nhưng khác 0, về lý thuyết có support; tuy nhiên ước lượng vẫn có thể có phương sai rất lớn vì importance weight trở nên cực đại.

Vì vậy cần phân biệt:

- **Không có support:** xác suất behavior bằng 0; dữ liệu không có hành động cần đánh giá.
- **Support rất yếu:** hành động có xuất hiện nhưng hiếm hoặc propensity rất nhỏ; ước lượng có thể cực kỳ bất ổn.
- **Support tương đối tốt:** có đủ quan sát và propensity không quá nhỏ trong vùng trạng thái liên quan; vẫn cần kiểm tra bias, variance và chất lượng log.

Trong một log hữu hạn, không thấy hành động không tự động chứng minh propensity lý thuyết bằng 0. Có thể behavior policy có xác suất dương rất nhỏ nhưng hành động chưa được lấy mẫu. Dù nguyên nhân nào, log hiện tại vẫn chưa có quan sát trực tiếp cho state-action đó; cần phân biệt “zero theo thiết kế policy” với “zero count trong mẫu”.

## 3. Vì sao log không chứa hành động cần đánh giá là giới hạn căn bản?

Giả sử tại trạng thái s, behavior policy chỉ chọn các hành động A và B:

\[
\mu(A\mid s)=0.7,\qquad
\mu(B\mid s)=0.3,\qquad
\mu(C\mid s)=0.
\]

Target policy mới chọn C:

\[
\pi(C\mid s)=1.
\]

Log không có kết quả quan sát nào cho hành động C tại s. Ta không biết C tạo reward bao nhiêu hoặc đưa hệ thống đến trạng thái nào.

Không thể khắc phục thiếu support bằng cách tăng số lần bootstrap trên cùng log, điều chỉnh threshold confidence hoặc tính importance ratio cho những hành động chưa xuất hiện. Nếu behavior xác suất bằng 0, tỷ số:

\[
\frac{\pi(C\mid s)}{\mu(C\mid s)}
\]

không xác định.

### 3.1. Phân biệt hành động chưa log với hành động không hợp lệ

Một action có thể không xuất hiện vì:

- Behavior policy không bao giờ chọn nó.
- Hành động bị khóa bởi safety constraint tại thời điểm thu thập.
- Hệ thống không ghi log đúng hoặc mất bản ghi.
- Hành động mới chỉ được thêm vào action space sau khi log cũ được tạo.
- Hành động có thể xảy ra nhưng xác suất quá nhỏ nên không được quan sát trong mẫu hữu hạn.

Các trường hợp này khác nhau về nguyên nhân, nhưng đều không cho phép suy ra trực tiếp kết quả hành động từ các bản ghi không chứa nó.

Nếu hành động bị cấm vì an toàn, không nên đưa nó vào tập ứng viên chỉ để tăng coverage. Nếu log thiếu do lỗi ghi nhận, cần khắc phục hệ thống logging trước khi đánh giá.

### 3.2. Không thể đánh giá ngoài support chỉ bằng IPS

Importance Sampling (IS) tái trọng số những hành động đã quan sát theo tỷ lệ xác suất target/behavior. IS không tạo ra mẫu cho một hành động chưa từng được behavior chọn.

Với một trạng thái-hành động có \(\mu(a\mid s)=0\) và \(\pi(a\mid s)>0\), không tồn tại quan sát tương ứng để tính tỷ lệ hữu hạn. Nếu bỏ qua trường hợp này rồi tính trên phần dữ liệu còn lại, ước lượng không còn đại diện đầy đủ cho target policy.

### 3.3. Mô hình học từ log cũng không loại bỏ giới hạn

Một mô hình chuyển trạng thái hoặc reward có thể dự đoán cho hành động chưa thấy. Nhưng đó là ngoại suy (extrapolation), không phải bằng chứng quan sát trực tiếp. Mô hình có thể cho dự đoán tự tin nhưng sai vì chưa từng học vùng đó.

Model-based evaluation, Fitted Q Evaluation hoặc neural Q-function vẫn phụ thuộc vào chất lượng mô hình và coverage. Cần đánh dấu rõ kết quả ngoài support là không chắc chắn, không trình bày như một ước lượng đã được xác minh thực nghiệm.

## 4. Độ phủ trong không gian trạng thái liên tục

Trong nhiều bài toán, trạng thái là vector liên tục như tốc độ, nhiệt độ, vị trí, tải hệ thống hoặc embedding. Hai trạng thái hiếm khi trùng khớp tuyệt đối.

Khi đó, kiểm tra coverage cần dựa trên biểu diễn hoặc vùng lân cận:

- Chia trạng thái thành các bucket có ý nghĩa.
- Chuẩn hóa feature rồi đo khoảng cách tới các mẫu log gần nhất.
- Dùng density estimation hoặc mô hình phân phối trạng thái.
- Dùng embedding đã được kiểm chứng để gom các trạng thái tương tự.
- Kiểm tra coverage theo nhóm/ngữ cảnh quan trọng thay vì chỉ dùng trung bình toàn bộ.

### 4.1. Nearest-neighbor distance

Với trạng thái mới s, có thể tính khoảng cách tới trạng thái gần nhất trong log:

\[
d_{\min}(s)=\min_{s_i\in D}\|z(s)-z(s_i)\|_2,
\]

trong đó z(s) là biểu diễn đã chuẩn hóa.

Khoảng cách lớn có thể là dấu hiệu trạng thái ngoài vùng dữ liệu. Tuy nhiên, ngưỡng phụ thuộc thang đo, số chiều, cấu trúc manifold và cách biểu diễn; khoảng cách nhỏ cũng không bảo đảm các hành động liên quan đã được quan sát.

### 4.2. Kiểm tra coverage theo từng hành động

Ngay cả khi trạng thái gần một trạng thái đã thấy, cần kiểm tra hành động tại vùng đó. Có thể ước lượng số lần hành động xuất hiện trong một neighborhood hoặc bucket trạng thái.

Không nên chỉ đếm số lần hành động xuất hiện toàn cục. Hãy báo coverage theo cặp state-action hoặc theo các nhóm trạng thái có ý nghĩa.

### 4.3. Coverage phụ thuộc representation

Nếu state representation bỏ qua một yếu tố quan trọng, hai trạng thái khác nhau về mặt quyết định có thể bị xem là giống nhau. Ví dụ, hai trạng thái có cùng tốc độ nhưng khác điều kiện mặt đường không nên tự động gộp thành một trạng thái nếu hành động an toàn phụ thuộc vào mặt đường.

Coverage report chỉ có ý nghĩa khi state representation giữ lại những thông tin quyết định hành động và reward.

## 5. Đọc và kiểm tra behavior propensity trong log

### 5.1. Behavior propensity là gì?

Behavior propensity là xác suất behavior policy chọn hành động đã quan sát, có điều kiện theo thông tin mà policy sử dụng:

\[
\mu(a_t\mid s_t).
\]

Ví dụ, nếu tại trạng thái s behavior policy chọn A với xác suất 0,8 và B với xác suất 0,2, khi log ghi action B thì propensity của dòng đó là 0,2.

Đây là xác suất của hành động thực tế đã chọn, không phải xác suất của hành động tốt nhất hoặc confidence của một mô hình phân loại khác.

### 5.2. Vì sao cần propensity?

Importance Sampling cần so sánh xác suất target policy và behavior policy trên hành động đã xảy ra:

\[
\rho_t=
\frac{\pi(a_t\mid s_t)}
{\mu(a_t\mid s_t)}.
\]

Nếu log không lưu behavior propensity, ta không thể tính chính xác IS chỉ từ action đã chọn. Có thể ước lượng behavior policy từ dữ liệu, nhưng khi đó sai số của mô hình propensity trở thành một nguồn bất định bổ sung.

### 5.3. Những vấn đề thường gặp trong logging

- Chỉ lưu action mà không lưu xác suất behavior đã chọn.
- Ghi xác suất của toàn bộ action vector sai thứ tự.
- Dùng policy version khác với phiên bản đã sinh log.
- Propensity được làm tròn về 0 dù xác suất thực dương rất nhỏ.
- Behavior policy có exploration nhưng log chỉ lưu greedy action.
- Có safety override hoặc rule-based filter sau khi policy đề xuất action nhưng không ghi lại.
- State trong log khác state mà policy thực sự dùng khi ra quyết định.

Nếu có safety filter, cần phân biệt action được policy đề xuất và action thực sự gửi đến môi trường. Reward và next_state gắn với action thực thi; propensity phải phản ánh đúng cơ chế sinh action thực thi hoặc cần mô hình hóa riêng bước filter.

### 5.4. Khi không có propensity

Các lựa chọn:

1. Tái dựng propensity từ policy version và cấu hình đã lưu, nếu có thể xác minh.
2. Ước lượng behavior policy từ log và báo rõ bất định do propensity estimation.
3. Thu thập lại dữ liệu với logging ghi đủ xác suất và policy version.
4. Chỉ đánh giá những trường hợp có cơ sở dữ liệu phù hợp, không tuyên bố đã đánh giá toàn bộ target policy.

Không nên gán propensity bằng 1 cho mọi dòng chỉ vì không có trường dữ liệu. Điều đó tương đương giả định behavior policy luôn chọn action đã ghi với xác suất 1, thường sai khi behavior có exploration hoặc stochasticity.

## 6. Đo và báo cáo state-action coverage

Một coverage report cơ bản nên trả lời:

- Có bao nhiêu state bucket xuất hiện trong log?
- Tại mỗi state bucket, những action nào đã được quan sát?
- Target policy phân phối xác suất lên các action nào?
- Bao nhiêu xác suất target nằm trên các action không có support?
- Những action có support chỉ xuất hiện một vài lần hay có số lượng đủ lớn?
- Propensity của behavior có quá nhỏ ở những mẫu quan trọng không?

### 6.1. Ví dụ bảng coverage

Giả sử trạng thái được chia thành các nhóm low-load và high-load:

| State bucket | Action | Số lần trong log | Target probability | Nhận xét |
| --- | --- | ---: | ---: | --- |
| low-load | hold | 120 | 0,20 | Có support |
| low-load | increase | 80 | 0,80 | Có support |
| high-load | hold | 95 | 0,70 | Có support |
| high-load | increase | 0 | 0,30 | Không có support |

Target policy đặt xác suất 0,30 cho increase tại high-load. Dù increase xuất hiện nhiều ở low-load, hành động đó không có support ở high-load. Vì vậy không thể xem target policy được bao phủ đầy đủ.

### 6.2. Support và số lượng mẫu tối thiểu

Một hành động xuất hiện một lần có support về mặt đếm, nhưng không nhất thiết đủ để ước lượng reward hoặc transition đáng tin. Có thể đặt ngưỡng số lượng tối thiểu để đánh dấu vùng dữ liệu yếu, nhưng ngưỡng phải được xem như quy tắc chẩn đoán chứ không phải bảo đảm thống kê.

Nên báo riêng:

- Zero support: không có quan sát.
- Low count: có quan sát nhưng ít.
- Low propensity: behavior hiếm khi chọn action đó.
- Adequate sample count: số quan sát tương đối đủ theo tiêu chí đã định.

## 7. Importance Sampling và các phương pháp off-policy evaluation

Các phương pháp OPE sử dụng log để ước lượng giá trị target policy mà không trực tiếp triển khai policy đó. Chúng có các giả định và giới hạn khác nhau; không phương pháp nào khắc phục được việc thiếu support mà không bổ sung giả định mô hình.

### 7.1. Trajectory Importance Sampling

Với một trajectory, importance weight đến thời điểm T là tích các tỷ số xác suất:

\[
W_T=
\prod_{t=0}^{T-1}
\frac{\pi(a_t\mid s_t)}
{\mu(a_t\mid s_t)}.
\]

Ước lượng trajectory IS:

\[
\hat J_{\mathrm{IS}}(\pi)=
\frac{1}{N}\sum_{i=1}^{N}W_T^{(i)}G^{(i)},
\]

trong đó:

\[
G^{(i)}=\sum_{t=0}^{T_i-1}\gamma^t r_t^{(i)}.
\]

IS tái trọng số các trajectory đã được behavior tạo ra để phản ánh target policy. Điều này dựa vào support và propensity đúng.

### 7.2. Per-decision Importance Sampling

Thay vì dùng một trọng số cuối trajectory cho toàn bộ return, per-decision IS dùng trọng số tích lũy đến từng thời điểm:

\[
\hat J_{\mathrm{PDIS}}(\pi)=
\frac{1}{N}\sum_{i=1}^{N}
\sum_{t=0}^{T_i-1}
\gamma^t W_t^{(i)}r_t^{(i)},
\]

với:

\[
W_t^{(i)}=
\prod_{k=0}^{t}
\frac{\pi(a_k^{(i)}\mid s_k^{(i)})}
{\mu(a_k^{(i)}\mid s_k^{(i)})}.
\]

PDIS có thể giảm một phần phương sai so với trajectory IS vì reward ở thời điểm t chỉ cần trọng số đến t. Tuy nhiên, tích nhiều tỷ số vẫn có thể tạo trọng số rất lớn hoặc rất nhỏ.

### 7.3. Weighted Importance Sampling

Self-normalized hoặc Weighted IS chuẩn hóa trọng số giữa các trajectory:

\[
\hat J_{\mathrm{WIS}}(\pi)=
\frac{\sum_{i=1}^{N}W_T^{(i)}G^{(i)}}
{\sum_{i=1}^{N}W_T^{(i)}}.
\]

WIS thường giảm phương sai trong mẫu hữu hạn nhưng có thể có bias. Nếu tổng trọng số bằng 0, ước lượng không xác định.

### 7.4. Effective Sample Size

Một chỉ số chẩn đoán mức tập trung của trọng số:

\[
\operatorname{ESS}=
\frac{\left(\sum_i W_i\right)^2}
{\sum_i W_i^2}.
\]

ESS thấp nghĩa là phần lớn đóng góp vào ước lượng đến từ một số ít trajectory. Dù log có hàng triệu dòng, ESS có thể rất nhỏ nếu target policy khác behavior policy quá nhiều.

ESS không chứng minh coverage đầy đủ; nó chỉ tóm tắt mức phân tán của trọng số trên những mẫu đã có.

### 7.5. Clipping importance weights

Có thể giới hạn trọng số:

\[
\tilde W_i=\min(W_i,c)
\]

với c là ngưỡng clipping. Điều này giảm phương sai nhưng tạo thêm bias. Clipping không sửa được zero support; một hành động không xuất hiện vẫn không có dữ liệu để tái trọng số.

## 8. Direct Method, Fitted Q Evaluation và Doubly Robust

### 8.1. Direct Method (DM)

Direct Method học mô hình reward/transition hoặc giá trị Q từ log, rồi dùng mô hình đó để ước lượng giá trị target policy:

\[
\hat J_{\mathrm{DM}}(\pi)=
\mathbb{E}_{s_0\sim d_0}
[\hat V^\pi(s_0)].
\]

Ưu điểm là không cần importance ratio cho từng trajectory theo cách IS làm. Hạn chế là mô hình phải dự đoán tốt cả vùng state-action target sử dụng. Nếu target chọn hành động chưa xuất hiện, mô hình đang ngoại suy.

### 8.2. Fitted Q Evaluation (FQE)

FQE ước lượng Q của target policy bằng cách lặp cập nhật hồi quy:

\[
Q_{k+1}(s,a)\approx
r+\gamma\mathbb{E}_{a'\sim\pi(\cdot\mid s')}
[Q_k(s',a')].
\]

Ta dùng các transition trong log để fit Q, rồi tính giá trị policy từ Q đã học. FQE có thể hữu ích khi trajectory IS có phương sai cao, nhưng độ tin cậy vẫn phụ thuộc vào coverage và khả năng khái quát hóa của hàm Q.

Nếu một vùng state-action không có trong dữ liệu, FQE phải dựa vào inductive bias của mô hình để dự đoán vùng đó. Đó là giả định mô hình, không phải quan sát.

### 8.3. Doubly Robust (DR)

Doubly Robust kết hợp mô hình giá trị với importance weighting. Một dạng sequential DR có thể viết:

\[
\hat V_{\mathrm{DR}}=
\frac{1}{N}\sum_{i=1}^{N}
\left[
\hat V(s_0^{(i)})
+\sum_{t=0}^{T_i-1}
\gamma^t W_t^{(i)}
\left(
r_t^{(i)}
+\gamma\hat V(s_{t+1}^{(i)})
-\hat Q(s_t^{(i)},a_t^{(i)})
\right)
\right].
\]

Trong đó \(\hat Q\) và \(\hat V\) là mô hình ước lượng giá trị dưới target policy; \(W_t\) là importance ratio tích lũy.

DR có thể bền vững hơn khi một trong hai thành phần mô hình hoặc propensity được đặc tả tốt theo điều kiện lý thuyết của estimator. Nhưng DR không phải phép màu: thiếu support, confounding, propensity sai hoặc mô hình ngoại suy kém vẫn làm kết quả không đáng tin.

### 8.4. So sánh các phương pháp

| Phương pháp | Dữ liệu/thành phần chính | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| Trajectory IS | Logged action và behavior propensity | Ít phụ thuộc mô hình reward | Phương sai cao, nhạy với support |
| Per-decision IS | Propensity theo từng bước | Trọng số theo thời điểm | Vẫn có thể tích lũy phương sai |
| Weighted IS | IS được chuẩn hóa | Có thể ổn định hơn trong mẫu hữu hạn | Có bias; cần tổng trọng số dương |
| Direct Method | Mô hình reward/transition hoặc Q | Có thể hiệu quả khi mô hình tốt | Ngoại suy ngoài support |
| FQE | Mô hình Q cho target policy | Đánh giá policy nhiều bước từ transition log | Phụ thuộc coverage và function approximation |
| Doubly Robust | Mô hình giá trị và importance ratio | Kết hợp hai nguồn thông tin | Không khắc phục zero support hoặc lỗi chung |

## 9. Ví dụ Python: kiểm tra action coverage theo state

Ví dụ dùng trạng thái rời rạc hoặc state bucket. Bảng target policy có các cột state, action và pi_prob; log có state và action thực tế đã được chọn.

```python
import numpy as np
import pandas as pd


def action_coverage_report(
    log,
    target_policy,
    min_count=20,
):
    required_log = {"state", "action"}
    required_policy = {"state", "action", "pi_prob"}
    if not required_log.issubset(log.columns):
        raise ValueError("Log cần có state và action.")
    if not required_policy.issubset(target_policy.columns):
        raise ValueError("Target policy cần state, action và pi_prob.")

    if not target_policy["pi_prob"].between(0, 1).all():
        raise ValueError("pi_prob phải nằm trong [0, 1].")
    if min_count < 1:
        raise ValueError("min_count phải ít nhất bằng 1.")
    if target_policy.duplicated(["state", "action"]).any():
        raise ValueError("Target policy có state-action bị lặp.")
    probability_sums = target_policy.groupby("state")["pi_prob"].sum()
    if not np.allclose(probability_sums.to_numpy(), 1.0):
        raise ValueError("Xác suất target policy phải cộng thành 1 theo state.")

    counts = (
        log.groupby(["state", "action"])
        .size()
        .rename("logged_count")
        .reset_index()
    )

    report = target_policy.merge(
        counts,
        on=["state", "action"],
        how="left",
    )
    report["logged_count"] = (
        report["logged_count"].fillna(0).astype(int)
    )
    report["has_support"] = report["logged_count"] > 0
    report["adequate_count"] = (
        report["logged_count"] >= min_count
    )
    report["unsupported_target_prob"] = np.where(
        report["has_support"],
        0.0,
        report["pi_prob"],
    )
    report["low_count_target_prob"] = np.where(
        report["adequate_count"],
        0.0,
        report["pi_prob"],
    )

    per_state = (
        report.groupby("state")
        .agg(
            target_action_mass=("pi_prob", "sum"),
            unsupported_mass=("unsupported_target_prob", "sum"),
            low_count_mass=("low_count_target_prob", "sum"),
            target_actions=("action", "count"),
        )
        .reset_index()
    )
    return report, per_state


log = pd.DataFrame({
    "state": ["low", "low", "low", "high", "high"],
    "action": ["hold", "increase", "hold", "hold", "hold"],
})

target_policy = pd.DataFrame({
    "state": ["low", "low", "high", "high"],
    "action": ["hold", "increase", "hold", "increase"],
    "pi_prob": [0.2, 0.8, 0.7, 0.3],
})

detail, summary = action_coverage_report(
    log,
    target_policy,
    min_count=2,
)

print(detail)
print(summary)
```

Trong ví dụ, action increase có mặt trong log ở low nhưng không có ở high. Vì target policy đặt xác suất 0,30 cho increase ở high, state-action đó được đánh dấu zero support. Chỉ số unsupported_mass ở đây là tổng xác suất hành động trong từng state bucket, không phải ước lượng occupancy-weighted trên toàn bộ target trajectory.

Nếu có ước lượng phân phối trạng thái của target policy, có thể tính thêm trọng số theo state visitation. Với trạng thái liên tục, cần định nghĩa bucket hoặc neighborhood trước khi đếm; kết quả phụ thuộc cách biểu diễn và độ phân giải.

## 10. Ví dụ Python: trajectory IS, PDIS, WIS và ESS

Đoạn code sau giả định mỗi dòng log chứa xác suất target policy và behavior policy của chính hành động đã thực thi. Nó chỉ tính trên trajectory có trong log; support phải được kiểm tra riêng trước đó.

```python
import numpy as np
import pandas as pd


def off_policy_estimates(log, gamma=0.99):
    required = {
        "episode_id",
        "step",
        "reward",
        "target_prob",
        "behavior_prob",
    }
    missing = required - set(log.columns)
    if missing:
        raise ValueError(f"Thiếu cột: {sorted(missing)}")
    if not 0 <= gamma <= 1:
        raise ValueError("gamma phải nằm trong [0, 1].")

    if (log["behavior_prob"] <= 0).any():
        raise ValueError(
            "behavior_prob phải dương trên mọi action đã log."
        )
    if not log["behavior_prob"].between(0, 1).all():
        raise ValueError("behavior_prob phải nằm trong [0, 1].")
    if not log["target_prob"].between(0, 1).all():
        raise ValueError("target_prob phải nằm trong [0, 1].")
    if log.empty:
        raise ValueError("Log không có trajectory để đánh giá.")
    if log.duplicated(["episode_id", "step"]).any():
        raise ValueError("Mỗi episode không được lặp step.")
    if not np.isfinite(log["reward"].to_numpy(dtype=float)).all():
        raise ValueError("reward phải là số hữu hạn.")

    trajectory_weights = []
    discounted_returns = []
    pdis_returns = []

    for _, episode in log.sort_values("step").groupby("episode_id"):
        episode = episode.sort_values("step")
        rewards = episode["reward"].to_numpy(dtype=float)
        ratios = (
            episode["target_prob"].to_numpy(dtype=float)
            / episode["behavior_prob"].to_numpy(dtype=float)
        )
        cumulative_weights = np.cumprod(ratios)
        discounts = gamma ** np.arange(len(rewards))

        discounted_return = np.sum(discounts * rewards)
        trajectory_weight = cumulative_weights[-1]
        pdis_return = np.sum(
            discounts * cumulative_weights * rewards
        )

        trajectory_weights.append(trajectory_weight)
        discounted_returns.append(discounted_return)
        pdis_returns.append(pdis_return)

    weights = np.asarray(trajectory_weights, dtype=float)
    returns = np.asarray(discounted_returns, dtype=float)
    pdis_values = np.asarray(pdis_returns, dtype=float)

    if weights.sum() <= 0:
        raise ValueError("Tổng trajectory importance weight bằng 0.")

    trajectory_is = np.mean(weights * returns)
    weighted_is = np.sum(weights * returns) / np.sum(weights)
    per_decision_is = np.mean(pdis_values)
    ess = (weights.sum() ** 2) / np.sum(weights ** 2)

    return {
        "trajectory_is": trajectory_is,
        "weighted_is": weighted_is,
        "per_decision_is": per_decision_is,
        "effective_sample_size": ess,
        "n_episodes": len(weights),
    }


# target_prob và behavior_prob là xác suất của action đã thực thi.
example_log = pd.DataFrame({
    "episode_id": [1, 1, 2, 2],
    "step": [0, 1, 0, 1],
    "reward": [1.0, 2.0, 0.0, 3.0],
    "target_prob": [0.8, 0.6, 0.4, 0.7],
    "behavior_prob": [0.5, 0.5, 0.5, 0.5],
})

print(off_policy_estimates(example_log, gamma=0.9))
```

Trajectory IS dùng tích tỷ số của cả episode; PDIS dùng tích tỷ số đến từng bước. WIS chuẩn hóa trajectory weights và ESS cho biết mức tập trung của trọng số. Ví dụ không kiểm tra được target policy có chọn action ngoài support tại state chưa xuất hiện hay không; đó là lý do coverage report cần được thực hiện trước OPE.

Nếu log bị truncate trước khi episode kết thúc, return quan sát được có thể bị thiếu phần tương lai. Cần xử lý terminal/truncated và bootstrap value nhất quán với mục tiêu đánh giá; không xem episode bị cắt như kết thúc tự nhiên nếu môi trường vẫn tiếp tục.

## 11. Giới hạn lựa chọn chính sách khi log không chứa hành động cần đánh giá

Khi target policy chọn action ngoài support, có một số hướng xử lý, nhưng mỗi hướng có điều kiện và giới hạn riêng.

### 11.1. Giới hạn policy vào vùng được hỗ trợ

Có thể xây dựng policy mới sao cho:

\[
\pi(a\mid s)>0
\Rightarrow
\mu(a\mid s)\ge \epsilon
\]

trên các trạng thái được xét, với \(\epsilon>0\) là ngưỡng propensity tối thiểu đã chọn.

Trong thực tế, điều này có thể thực hiện bằng action mask hoặc tập action khả dụng theo state. Tuy nhiên, propensity tối thiểu không bảo đảm đủ số mẫu; cần kiểm tra cả sample count và phân phối trạng thái.

### 11.2. Conservative policy improvement

Thay vì cho policy mới thay đổi tùy ý trên toàn action space, có thể giới hạn policy mới gần behavior policy hoặc chỉ cải thiện trong các vùng có support:

- Giới hạn KL divergence giữa target policy và behavior policy.
- Phạt các hành động có behavior propensity thấp.
- Chỉ cho phép thay đổi action trong nhóm đã được quan sát đủ.
- Dùng uncertainty penalty hoặc lower confidence bound khi xếp hạng action.

Các ràng buộc này giúp giảm ngoại suy nhưng không bảo đảm tuyệt đối an toàn hoặc cải thiện. Cần kiểm tra bằng validation OPE, mô phỏng và thử nghiệm có kiểm soát khi phù hợp.

### 11.3. Thu thập thêm dữ liệu có exploration

Nếu cần đánh giá một hành động chưa xuất hiện, cách trực tiếp nhất là thu thập dữ liệu mới trong điều kiện an toàn:

1. Xác định vùng trạng thái và hành động còn thiếu.
2. Kiểm tra action có hợp lệ và an toàn trong vùng đó không.
3. Thiết kế exploration có giới hạn, có giám sát hoặc sandbox.
4. Log xác suất chọn action, phiên bản policy, state, reward và next_state.
5. Đánh giá lại coverage trước khi chạy OPE.

Không nên triển khai một action rủi ro chỉ để có dữ liệu. Trong môi trường nguy hiểm, cần simulator đã được kiểm chứng, thử nghiệm có ràng buộc hoặc quy trình phê duyệt chuyên môn.

### 11.4. Dùng simulator hoặc mô hình môi trường

Simulator có thể tạo phản thực cho action chưa xuất hiện trong log. Nhưng chất lượng kết quả phụ thuộc mức độ giống môi trường thật, đặc biệt ở các trạng thái hiếm và hành động mới.

Nên:

- Kiểm định simulator trên vùng state-action có dữ liệu thực.
- Đo sai số reward và transition theo từng vùng.
- Báo riêng kết quả mô phỏng ngoài support.
- Kiểm tra độ nhạy khi thay đổi giả định của simulator.

Không nên gộp kết quả mô phỏng và kết quả OPE từ log thành một con số duy nhất mà không nêu nguồn.

### 11.5. Chỉ đánh giá phần policy được hỗ trợ

Có thể báo cáo giá trị của một phiên bản target policy đã được giới hạn trong support, hoặc chỉ đánh giá cohort trạng thái có overlap. Phải nêu rõ đây là policy/cohort đã thay đổi so với mục tiêu ban đầu.

Không được diễn giải kết quả trên vùng overlap như thể đã đánh giá toàn bộ policy nếu policy còn chọn action ở vùng không có support.

### 11.6. Partial identification và giới hạn kết luận

Khi không có đủ giả định để xác định một giá trị duy nhất, có thể báo khoảng giá trị hoặc bound dựa trên giả định về reward tối thiểu/tối đa. Kết quả khi đó là một khoảng phụ thuộc giả định, không phải điểm ước lượng được quan sát trực tiếp.

Nếu không có bound hợp lý cho reward hoặc dynamics, kết luận phù hợp có thể là “không thể đánh giá từ log hiện tại”. Đây là kết quả kỹ thuật quan trọng, không phải lỗi của thuật toán.

## 12. Checklist trước khi báo cáo OPE

Trước khi công bố giá trị policy, hãy kiểm tra:

1. **Định nghĩa policy:** target và behavior có cùng action space, state representation và constraint không?
2. **State coverage:** các vùng trạng thái target có thể thăm có xuất hiện trong log không?
3. **Action coverage:** tại từng vùng trạng thái, action target chọn có được behavior chọn không?
4. **Propensity:** xác suất behavior của action đã thực thi có được log chính xác không?
5. **Policy version:** có thể tái tạo behavior policy và action mask tại thời điểm thu thập không?
6. **Reward:** reward được ghi nhất quán và không thiếu các thành phần liên quan không?
7. **Trajectory:** episode boundary, terminal và truncation có được xử lý đúng không?
8. **Weights:** có ratio cực lớn, ESS thấp hoặc weight clipping không?
9. **Estimator:** đã so sánh IS/PDIS/WIS với model-based method phù hợp chưa?
10. **Uncertainty:** có confidence interval hoặc phân tích độ nhạy phù hợp không?
11. **Out-of-support:** vùng không được hỗ trợ đã được báo cáo riêng chưa?
12. **Kết luận:** phạm vi kết luận có khớp chính xác với phần dữ liệu được hỗ trợ không?

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra action có xuất hiện ở đâu đó trong log | Bỏ qua việc action có xuất hiện tại đúng state hay không | Kiểm tra coverage theo cặp state-action |
| Xem action không xuất hiện là action có reward bằng 0 | Gán nhầm kết quả chưa quan sát | Đánh dấu zero support, không tự tạo reward |
| Gán behavior propensity bằng 1 khi log thiếu | Importance ratio sai | Tái dựng hoặc ước lượng propensity và báo bất định |
| Dùng target policy khác action space | Xác suất action không tương thích | Chuẩn hóa định nghĩa action và policy version |
| Tính IPS dù behavior probability bằng 0 | Ratio vô hạn/không xác định | Không đánh giá phần policy ngoài support bằng IPS |
| Bỏ qua state coverage | Ngoại suy sang trạng thái chưa thấy | Đánh giá state distribution và neighborhood |
| Chỉ báo số lượng log tổng | Che giấu ESS thấp và action hiếm | Báo count, propensity, weight distribution và ESS |
| Clipping rồi tuyên bố đã sửa zero support | Vẫn thiếu dữ liệu cho action chưa log | Tách rõ variance reduction với coverage |
| Tin hoàn toàn vào FQE hoặc Q-function | Mô hình ngoại suy có thể sai nhưng tự tin | Kiểm tra coverage, uncertainty và holdout vùng có support |
| Đưa action bị safety filter chặn vào target | Đánh giá action không thể thực thi | Log action đề xuất, action thực thi và filter riêng |
| Đánh giá policy trên toàn log dù chỉ overlap một phần | Kết luận vượt quá dữ liệu hỗ trợ | Giới hạn policy/cohort và nêu phạm vi |
| Không xử lý trajectory bị truncate | Return bị thiếu hoặc lệch | Phân biệt terminated và truncated, bootstrap đúng |

## 14. Bài tập thực hành và tự đối chiếu

### Bài 1 — Kiểm tra support

Tại state S1, behavior policy chọn:

- Action A với xác suất 0,8.
- Action B với xác suất 0,2.
- Action C với xác suất 0.

Target policy chọn A với xác suất 0,5 và C với xác suất 0,5.

1. Target policy có được hỗ trợ đầy đủ tại S1 không?
2. Có thể dùng IPS để đánh giá target policy nguyên bản không?
3. Nêu một cách thay đổi policy để nằm trong support.

### Bài 2 — Phân biệt state coverage và action coverage

Log có action increase ở state low-load 500 lần nhưng không có action increase ở state high-load. Target policy muốn increase ở cả hai state.

Giải thích vì sao số lượng action increase toàn cục không đủ chứng minh coverage. Cần báo cáo những thống kê nào?

### Bài 3 — Tính importance ratio

Một trajectory có ba bước với:

| Bước | Target probability | Behavior probability |
| --- | ---: | ---: |
| 0 | 0,8 | 0,4 |
| 1 | 0,5 | 0,5 |
| 2 | 0,3 | 0,6 |

1. Tính từng importance ratio.
2. Tính trajectory weight.
3. Nếu behavior probability ở bước 2 bằng 0 nhưng target probability vẫn dương, điều gì xảy ra?

### Bài 4 — Đọc ESS

Một OPE có 1.000 trajectory nhưng ESS chỉ bằng 12.

1. Điều này nói gì về phân phối importance weights?
2. Vì sao số trajectory lớn không đồng nghĩa ước lượng ổn định?
3. Clipping có thể giúp gì và không thể giúp gì?

### Bài 5 — Thiếu propensity

Một log chỉ lưu state, action và reward, không lưu behavior probability hoặc policy version. Nhóm muốn dùng trajectory IS để đánh giá policy mới.

Nêu những thông tin còn thiếu, cách có thể tái dựng propensity và giới hạn nếu phải ước lượng behavior policy từ log.

### Bài 6 — Chọn hành động an toàn

Target policy chọn một action mới chưa từng xuất hiện ở trạng thái tải cao. Có ba phương án: ngoại suy Q-function, giới hạn policy về action đã có support, hoặc thu thập thêm dữ liệu có kiểm soát.

So sánh giả định và rủi ro của ba phương án. Nêu trường hợp nào cần kết luận chưa thể đánh giá policy nguyên bản.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Không được hỗ trợ đầy đủ vì target policy đặt xác suất 0,5 lên C trong khi behavior probability của C bằng 0. IPS không thể đánh giá phần xác suất target dành cho C. Có thể xây dựng policy chỉ phân phối xác suất trên A và B, nhưng đây là policy đã thay đổi so với bản gốc.

**Bài 2.** Action increase chỉ được quan sát ở low-load; không có support ở high-load. Cần đếm state-action, target probability theo state, behavior propensity, số mẫu và tỷ lệ trạng thái được bao phủ. Coverage toàn cục theo action không phản ánh joint state-action coverage.

**Bài 3.** Các ratio lần lượt là 2, 1 và 0,5; trajectory weight bằng 2×1×0,5=1. Nếu behavior probability bằng 0 trong khi target probability dương, ratio không xác định và trajectory tương ứng không cung cấp support cần thiết.

**Bài 4.** Trọng số tập trung vào rất ít trajectory; nhiều mẫu gần như không đóng góp vào ước lượng. Số dòng lớn nhưng thông tin hữu hiệu thấp. Clipping giảm ảnh hưởng trọng số cực lớn nhưng tạo bias; không tạo dữ liệu cho action chưa từng được chọn.

**Bài 5.** Thiếu behavior propensity, policy version, có thể thiếu action mask/context và thời điểm policy ra quyết định. Có thể tái dựng từ code/config đã lưu nếu tái tạo chính xác behavior policy và state đầu vào. Ước lượng behavior policy từ log thêm sai số mô hình propensity và cần kiểm tra calibration/support; không thể mặc định propensity bằng 1.

**Bài 6.** Ngoại suy Q-function dựa vào giả định mô hình và có thể sai ngoài support. Giới hạn policy về action đã được hỗ trợ làm thay đổi policy nhưng có thể tạo một bài toán đánh giá khả thi hơn. Thu thập thêm dữ liệu có kiểm soát cung cấp quan sát thực nhưng phải bảo đảm an toàn và ghi propensity. Nếu action mới không có support và chưa có simulator/mô hình được kiểm chứng hoặc dữ liệu mới, cần kết luận chưa thể đánh giá policy nguyên bản từ log hiện tại.

</details>

## Tổng kết

- Off-policy evaluation so sánh target policy với behavior policy đã tạo log; độ tin cậy phụ thuộc vào support, propensity và chất lượng trajectory.
- State coverage hỏi trạng thái target có thể gặp có xuất hiện trong log không; action coverage hỏi các hành động target chọn có xuất hiện tại đúng vùng trạng thái không.
- Điều kiện positivity yêu cầu target không đặt xác suất dương lên state-action mà behavior có xác suất bằng 0.
- Hành động xuất hiện ở nơi khác không chứng minh nó có support tại trạng thái cần đánh giá.
- Importance Sampling cần behavior propensity chính xác; thiếu propensity phải được xử lý và báo bất định, không tự gán bằng 1.
- IS, PDIS, WIS, DM, FQE và DR có trade-off bias/variance/model dependence khác nhau; không phương pháp nào tự khắc phục zero support.
- ESS, propensity nhỏ và importance weight cực lớn là dấu hiệu ước lượng yếu dù log có nhiều dòng.
- Có thể giới hạn policy vào vùng được hỗ trợ, dùng simulator đã kiểm định hoặc thu thập thêm dữ liệu an toàn; mỗi lựa chọn có giả định riêng.
- Khi log không chứa các hành động target cần đánh giá, kết luận đúng có thể là chưa đủ dữ liệu để đánh giá policy nguyên bản.

Độ phủ state-action là giới hạn nền tảng của đánh giá chính sách từ log. Trước khi so sánh giá trị của hai chính sách, cần xác nhận rằng dữ liệu lịch sử thực sự chứa thông tin về những quyết định mà chính sách mới có thể đưa ra. Nếu không, con số OPE có thể tạo cảm giác chính xác vượt xa bằng chứng hiện có.
