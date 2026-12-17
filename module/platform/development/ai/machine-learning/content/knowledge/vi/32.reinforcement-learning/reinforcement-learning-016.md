# Đánh giá theo số lần tương tác, tổng phần thưởng và nhiều seed

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt episodic return, success rate, số bước tương tác và thời gian chạy.
2. Thiết kế phép đánh giá policy tách biệt với quá trình agent đang học và khám phá.
3. Đo sample efficiency bằng đường học theo số environment interactions, fixed interaction budget và time-to-threshold.
4. Phân biệt seed huấn luyện, seed môi trường và seed episode đánh giá.
5. Tổng hợp kết quả qua nhiều lần huấn luyện độc lập bằng mean, standard deviation và confidence interval.
6. Tránh xem nhiều episode của cùng một policy là nhiều lần huấn luyện độc lập.
7. So sánh thuật toán trên cùng ngân sách tương tác và cùng giao thức đánh giá.
8. Đánh giá độ ổn định, khả năng tổng quát hóa và các ràng buộc an toàn bên cạnh phần thưởng trung bình.
9. Xây dựng quy trình đánh giá bằng Gymnasium và Python có thể tái lập.

Bài thuộc chương **Học tăng cường** của module **AI_MACHINE_LEARNING**. Một agent có thể đạt phần thưởng cao trong vài episode nhưng thất bại ở những lần chạy khác do khởi tạo, khám phá và tính ngẫu nhiên của môi trường. Vì vậy, đánh giá reinforcement learning (RL) cần trả lời đồng thời ba câu hỏi: agent nhận được tổng phần thưởng bao nhiêu, cần bao nhiêu tương tác để học được policy tốt, và kết quả có ổn định qua nhiều lần huấn luyện độc lập hay không.

## 1. Vì sao đánh giá RL khó hơn đánh giá supervised learning?

Trong supervised learning, tập test thường cố định và mô hình dự đoán trên các mẫu đã có. Trong RL, agent tương tác với môi trường:

1. Agent quan sát trạng thái.
2. Agent chọn hành động.
3. Môi trường chuyển sang trạng thái mới và trả reward.
4. Agent nhận dữ liệu mới từ chính policy của mình.
5. Policy thay đổi theo dữ liệu vừa thu được.

Do đó, kết quả đánh giá chịu ảnh hưởng bởi nhiều nguồn ngẫu nhiên:

- Khởi tạo trọng số hoặc trạng thái bộ nhớ của agent.
- Thứ tự minibatch, replay buffer và thuật toán tối ưu.
- Hành động khám phá hoặc lấy mẫu từ policy ngẫu nhiên.
- Seed của môi trường và trạng thái khởi tạo.
- Episode length, điều kiện kết thúc và các sự kiện ngẫu nhiên.

Một lần chạy có kết quả tốt chưa đủ để kết luận thuật toán tốt. Cần lặp lại quá trình huấn luyện với nhiều seed và đánh giá các policy trên một giao thức nhất quán.

## 2. Phân biệt training return và evaluation return

**Training return** là tổng reward trong các episode khi agent đang học. Nó thường chịu ảnh hưởng của exploration, cập nhật policy, replay và các cơ chế huấn luyện khác.

**Evaluation return** là tổng reward khi đánh giá một policy tại một checkpoint cụ thể, trong điều kiện đã định nghĩa trước. Thông thường không cập nhật trọng số trong lúc đánh giá.

Hai loại return trả lời câu hỏi khác nhau:

- Training return cho biết agent trải nghiệm như thế nào trong quá trình học.
- Evaluation return cho biết policy tại checkpoint hoạt động ra sao khi được đem ra kiểm tra.

Không nên dùng training return làm kết quả cuối cùng nếu policy còn khám phá hoặc còn cập nhật trong các episode đó.

### Episodic return

Với episode \(e\) có \(T_e\) bước, episodic return là:

\[
\boxed{G_e=\sum_{t=0}^{T_e-1}r_{e,t+1}.}
\]

Nếu mục tiêu dùng discounted return, có thể tính:

\[
G_e^\gamma=\sum_{t=0}^{T_e-1}\gamma^t r_{e,t+1}.
\]

Phải ghi rõ đang báo cáo tổng reward không chiết khấu hay discounted return. Hai số đo có thể khác đáng kể, nhất là khi episode dài.

### Mean episodic return

Với \(N\) episode đánh giá:

\[
\bar G=\frac{1}{N}\sum_{e=1}^{N}G_e.
\]

Mean return dễ so sánh nhưng có thể che giấu biến động lớn giữa các episode. Nên báo thêm độ lệch chuẩn, phân vị hoặc khoảng tin cậy.

## 3. Các metric nên theo dõi

Không nên chỉ nhìn một con số reward. Metric phù hợp phụ thuộc mục tiêu môi trường và hành vi cần đạt.

| Metric | Ý nghĩa | Khi hữu ích |
|---|---|---|
| Mean episodic return | Tổng reward trung bình mỗi episode | Chất lượng policy tổng thể |
| Median return | Return ở giữa phân phối | Giảm ảnh hưởng của episode cực đoan |
| Return standard deviation | Mức biến động giữa episode | Độ ổn định trong cùng policy |
| Success rate | Tỷ lệ episode hoàn thành mục tiêu | Nhiệm vụ có điều kiện thành công rõ |
| Episode length | Số bước đến khi kết thúc | Tốc độ hoàn thành hoặc mức kéo dài |
| Failure rate | Tỷ lệ episode thất bại | Robot, điều khiển hoặc hệ thống có lỗi nghiêm trọng |
| Constraint violations | Số lần vi phạm giới hạn | An toàn, tài nguyên và quy tắc vận hành |
| Environment interactions | Số bước agent tương tác với môi trường | Sample efficiency |
| Wall-clock time | Thời gian thực để huấn luyện/đánh giá | Chi phí triển khai và vận hành |

### Reward không phải lúc nào cũng đủ

Một agent có thể đạt reward cao bằng cách khai thác một lỗ hổng trong reward function. Ví dụ, robot có thể di chuyển rất nhanh để nhận điểm nhưng va chạm nhiều; hệ thống phân bổ tài nguyên có thể tối đa hóa throughput nhưng vi phạm giới hạn công bằng.

Vì vậy, hãy báo metric nhiệm vụ và guardrail như va chạm, số lần vi phạm, tỷ lệ bỏ cuộc, độ trễ hoặc mức tiêu thụ tài nguyên.

## 4. Success rate

Nếu môi trường có định nghĩa thành công rõ ràng, success rate là:

\[
\boxed{
SuccessRate=\frac{\text{số episode thành công}}
{\text{tổng số episode đánh giá}}.
}
\]

Ví dụ, agent hoàn thành mục tiêu trong 84 trên 100 episode:

\[
SuccessRate=84/100=0,84=84\%.
\]

Success rate bổ sung cho return:

- Return cao nhưng success rate thấp có thể cho thấy agent nhận reward trung gian nhưng ít hoàn thành nhiệm vụ.
- Success rate cao nhưng return thấp có thể cho thấy agent hoàn thành chậm hoặc tốn tài nguyên.

Phải định nghĩa success trước khi đánh giá. Không nên suy ra success chỉ từ reward nếu reward function không mã hóa mục tiêu đó một cách rõ ràng.

## 5. Episode length và điều kiện kết thúc

Gymnasium trả về hai cờ kết thúc:

- **terminated:** episode kết thúc theo trạng thái terminal của bài toán.
- **truncated:** episode bị dừng do giới hạn thời gian hoặc điều kiện bên ngoài môi trường.

Trong đánh giá, cả hai đều kết thúc episode hiện tại. Tuy nhiên, cần ghi riêng lý do:

- Một nhiệm vụ hoàn tất tự nhiên.
- Agent thất bại.
- Đạt time limit.
- Bị dừng do giới hạn tài nguyên hoặc điều kiện đánh giá.

Nếu time limit chỉ là giới hạn kỹ thuật của wrapper, không nên diễn giải nó như agent đã hoàn thành hoặc thất bại. Khi huấn luyện value function, sự khác nhau giữa terminal thật và truncation còn ảnh hưởng cách bootstrap target.

## 6. Environment interactions và sample efficiency

Trong RL, dữ liệu thường được tạo ra bằng tương tác. Một environment interaction thường là một transition:

\[
(s_t,a_t,r_{t+1},s_{t+1},done).
\]

Số interactions là tổng số transition agent thu thập được. Với vectorized environments chạy song song, cần đếm tổng transition từ tất cả môi trường, không chỉ số lần gọi vector step.

### Sample efficiency

Sample efficiency mô tả lượng dữ liệu tương tác cần để đạt một mức hiệu suất nhất định.

Ví dụ:

- Agent A đạt success rate 80% sau 200.000 interactions.
- Agent B đạt success rate 80% sau 800.000 interactions.

Nếu các điều kiện đánh giá giống nhau, A sample-efficient hơn đối với ngưỡng mục tiêu đó.

### Learning curve

Learning curve biểu diễn evaluation performance theo số environment interactions:

\[
\text{Performance}=f(\text{Environment interactions}).
\]

Đường học giúp xem:

- Agent học nhanh hay chậm.
- Có plateau hay không.
- Có dao động hoặc suy giảm sau khi đạt đỉnh không.
- Cần bao nhiêu dữ liệu để đạt ngưỡng sản phẩm.

Nên đánh giá tại các checkpoint theo ngân sách tương tác cố định, ví dụ mỗi 50.000 hoặc 100.000 transitions, tùy quy mô bài toán.

## 7. Fixed interaction budget

So sánh hai thuật toán sau cùng số episode có thể không công bằng nếu độ dài episode khác nhau. Một thuật toán có thể thu thập nhiều transition hơn đáng kể.

Fixed interaction budget yêu cầu mỗi thuật toán được cấp cùng số environment transitions:

\[
B=\text{tổng số environment interactions}.
\]

Ví dụ, so sánh A và B tại các ngân sách:

- 100.000 interactions.
- 250.000 interactions.
- 500.000 interactions.
- 1.000.000 interactions.

Ở mỗi ngân sách, đánh giá policy trên cùng giao thức episode. Cách này cho biết thuật toán nào học tốt hơn với cùng lượng dữ liệu tương tác.

### Khi nào cần thêm wall-clock budget?

Hai thuật toán có thể dùng cùng số interactions nhưng thời gian chạy rất khác nhau do:

- Số bước tính toán trên mỗi transition.
- Chi phí cập nhật gradient.
- Số môi trường chạy song song.
- Chi phí mô phỏng hoặc tiền xử lý.

Nếu chi phí thực tế quan trọng, hãy báo cả hiệu suất theo interactions và theo wall-clock time. Không thay thế một chỉ số bằng chỉ số kia vì chúng đo hai khía cạnh khác nhau.

## 8. Time-to-threshold và area under learning curve

### Time-to-threshold

Chọn một ngưỡng hiệu suất \(g\), chẳng hạn success rate ít nhất 80%. Time-to-threshold là số interactions cần để agent đạt và duy trì ngưỡng đó theo quy tắc đã định.

Nên yêu cầu ngưỡng được duy trì ở nhiều checkpoint liên tiếp hoặc xác nhận bằng evaluation đủ episode. Một checkpoint đơn lẻ có thể đạt ngưỡng do may mắn.

Nếu agent không đạt ngưỡng trong ngân sách, ghi rõ là chưa đạt thay vì gán một giá trị tùy tiện.

### Area under learning curve

Có thể tổng hợp hiệu suất qua ngân sách bằng diện tích dưới learning curve:

\[
AUC=\int_0^B g(n)\,dn,
\]

trong đó \(g(n)\) là evaluation score tại \(n\) interactions và \(B\) là ngân sách tối đa.

Với checkpoint rời rạc, dùng quy tắc hình thang:

\[
AUC\approx
\sum_{k=1}^{K-1}
\frac{g(n_k)+g(n_{k+1})}{2}
(n_{k+1}-n_k).
\]

Nếu so sánh các ngân sách khác nhau, có thể chuẩn hóa theo \(B\) để được diện tích trung bình. Phải dùng cùng miền ngân sách và cùng cách lấy checkpoint cho mọi thuật toán.

## 9. Ba loại seed cần phân biệt

Từ seed thường được dùng chung nhưng có thể điều khiển các nguồn ngẫu nhiên khác nhau.

### Training seed

Seed huấn luyện có thể ảnh hưởng:

- Khởi tạo neural network.
- Thứ tự minibatch.
- Sampling trong replay buffer.
- Exploration noise.
- Các phép lấy mẫu trong thuật toán.

Mỗi training seed tạo ra một lần huấn luyện độc lập và có thể cho một policy khác nhau.

### Environment seed

Seed môi trường ảnh hưởng:

- Trạng thái ban đầu.
- Nhiễu chuyển trạng thái.
- Sự kiện ngẫu nhiên trong episode.
- Các tham số môi trường được lấy mẫu.

Hai lần đánh giá cùng một policy trên environment seeds khác nhau giúp kiểm tra policy có hoạt động ổn định qua các tình huống không.

### Evaluation episode seed

Evaluation seed xác định episode cụ thể dùng để kiểm tra policy. Có thể dùng cùng bộ evaluation seeds cho các thuật toán để giảm nhiễu do độ khó khác nhau của episode, nhưng nên giữ một bộ test seeds riêng chưa dùng để chọn checkpoint hoặc hyperparameter.

### Không gộp mọi seed thành một con số

Nên lưu riêng:

- training_seed.
- evaluation_seed hoặc episode_seed.
- Số interactions tại checkpoint.
- Phiên bản môi trường và cấu hình.

Nhờ đó có thể xác định biến động đến từ quá trình học hay từ tình huống đánh giá.

## 10. Vì sao cần nhiều training seeds?

Một lần huấn luyện RL có thể thành công hoặc thất bại do ngẫu nhiên. Nếu chỉ chạy một seed, ta không biết kết quả có lặp lại được hay không.

Giả sử có năm training runs với mean evaluation return:

\[
[120,\ 115,\ 128,\ 42,\ 122].
\]

Mean có thể vẫn tương đối cao, nhưng run có return 42 cho thấy một lần huấn luyện thất bại hoặc không ổn định. Chỉ báo mean sẽ che mất rủi ro này.

Vì vậy, nên báo:

- Mean qua các training seeds.
- Standard deviation qua các training seeds.
- Median và các quantile nếu phân phối lệch.
- Tỷ lệ runs đạt ngưỡng mục tiêu.
- Confidence interval khi có đủ runs và phương pháp ước lượng phù hợp.

Không có một số training seeds tối thiểu đúng cho mọi bài toán. Số lần chạy cần cân bằng chi phí tính toán, độ biến động quan sát được và mức chính xác cần cho quyết định. Hãy báo rõ số runs thay vì chỉ đưa biểu đồ đã làm mượt.

## 11. Tính mean và standard deviation đúng đơn vị

Với \(M\) training runs độc lập, trước tiên tính evaluation mean của từng run:

\[
\bar G_j=\frac{1}{N}\sum_{e=1}^{N}G_{j,e},
\quad j=1,\ldots,M.
\]

Sau đó tổng hợp qua các runs:

\[
\boxed{
\mu=\frac{1}{M}\sum_{j=1}^{M}\bar G_j.
}
\]

Sample standard deviation giữa các runs:

\[
s=\sqrt{
\frac{1}{M-1}\sum_{j=1}^{M}(\bar G_j-\mu)^2
}.
\]

Đây là cách báo độ biến động giữa các policy đã được huấn luyện độc lập.

### Episode variability và run variability khác nhau

- Episode variability: cùng một policy nhưng return thay đổi theo episode.
- Run variability: policy khác nhau do quá trình huấn luyện với training seed khác nhau.

Hai nguồn biến động này không giống nhau. Nếu mục tiêu là biết thuật toán có đáng tin qua các lần huấn luyện hay không, cần tổng hợp ở cấp training run.

Không nên coi 100 episode của một policy là 100 lần huấn luyện độc lập. Làm vậy sẽ đánh giá thấp độ bất định giữa các lần train.

## 12. Confidence interval

Confidence interval (CI) mô tả độ bất định của ước lượng thống kê, không phải khoảng chứa mọi kết quả episode.

Nếu có \(M\) training runs độc lập, một CI t đơn giản cho mean là:

\[
\mu\pm t_{1-\alpha/2,M-1}\frac{s}{\sqrt M}.
\]

Với CI 95%, \(\alpha=0,05\). Công thức dựa trên giả định phù hợp về các run độc lập và phân phối của mean; khi số run rất nhỏ hoặc phân phối return lệch mạnh, CI có thể không ổn định.

### Bootstrap

Bootstrap có thể lấy mẫu lại các training-run means để ước lượng phân phối của mean:

1. Có vector gồm một mean cho mỗi training seed.
2. Lấy mẫu có hoàn lại \(M\) phần tử từ vector đó.
3. Tính mean của mẫu bootstrap.
4. Lặp nhiều lần.
5. Lấy các quantile ở hai đầu phân phối bootstrap làm khoảng ước lượng.

Bootstrap ở cấp run giữ đúng đơn vị độc lập khi mục tiêu là bất định giữa các lần huấn luyện. Nếu muốn mô tả cả episode variability và run variability, cần thiết kế bootstrap phân cấp: lấy mẫu training runs trước, sau đó lấy mẫu episodes bên trong mỗi run.

### Mean ± standard deviation không phải confidence interval

- Mean ± SD mô tả độ phân tán giữa các runs.
- CI của mean mô tả độ bất định của trung bình ước lượng.

Khi báo cáo, ghi rõ đang dùng đại lượng nào.

## 13. So sánh hai thuật toán bằng thiết kế công bằng

Để so sánh A và B:

1. Dùng cùng benchmark environment và phiên bản.
2. Cố định ngân sách interactions.
3. Cố định cách tính transitions, kể cả khi dùng vectorized environments.
4. Dùng cùng tần suất evaluation checkpoints.
5. Dùng cùng số evaluation episodes và cùng protocol.
6. Chọn hyperparameters bằng validation budget.
7. Giữ test scenarios riêng cho đánh giá cuối.
8. Báo kết quả qua nhiều training seeds.

### Matched evaluation scenarios

Nếu có thể, đánh giá A và B trên cùng các episode seeds. Điều này giúp giảm nhiễu do một thuật toán tình cờ nhận episode dễ hơn.

Tuy nhiên, dùng cùng seed không bảo đảm hai thuật toán trải nghiệm đúng cùng trajectory vì policy khác nhau sẽ tạo trạng thái khác nhau. Seed matching chỉ kiểm soát một phần nguồn ngẫu nhiên của môi trường.

### Không tối ưu trên test seeds

Nếu liên tục xem test performance để chọn checkpoint, threshold, reward shaping hoặc hyperparameter, test đã trở thành validation. Cần một bộ validation scenarios cho quá trình phát triển và một bộ test holdout chỉ dùng sau khi khóa lựa chọn.

## 14. Evaluation mode: có nên tắt exploration?

Điều này phụ thuộc policy cần đánh giá là policy nào.

### Đánh giá greedy/deterministic policy

Nếu sản phẩm triển khai hành động greedy theo policy đã học:

- Dùng hành động có xác suất cao nhất hoặc action mean theo định nghĩa thuật toán.
- Tắt epsilon exploration nếu đánh giá greedy policy.
- Không cập nhật tham số trong evaluation.

### Đánh giá stochastic policy

Nếu policy triển khai thực tế vẫn lấy mẫu hành động:

- Giữ nguyên phân phối hành động khi evaluation.
- Tắt cập nhật gradient nhưng vẫn lấy mẫu theo policy.
- Đánh giá qua đủ episode để ước lượng biến động do sampling.

Không nên luôn đặt deterministic mode cho mọi thuật toán. Cần đánh giá đúng hành vi sẽ được triển khai.

### Các trạng thái cần đóng băng

Trong evaluation:

- Không cập nhật trọng số.
- Không cập nhật running statistics của observation/reward normalizer nếu mục tiêu là đánh giá policy đã khóa.
- Không thêm dữ liệu evaluation vào replay buffer dùng để train.
- Reset recurrent hidden state ở đầu episode theo đúng protocol.
- Giữ preprocessing và action scaling nhất quán.

## 15. Chọn checkpoint

Một agent có thể đạt hiệu suất cao nhất ở checkpoint giữa quá trình học rồi suy giảm về sau.

Quy trình:

1. Lưu checkpoint tại các interaction budgets đã định.
2. Đánh giá trên validation scenarios.
3. Chọn checkpoint theo metric chính và guardrails đã định trước.
4. Khóa checkpoint.
5. Đánh giá một lần theo protocol test holdout.

Không chọn checkpoint dựa trên episode training return nếu mục tiêu là policy evaluation. Cũng không nên chọn checkpoint tốt nhất trong hàng trăm lần xem test.

Nếu sản phẩm cần policy ổn định, có thể yêu cầu đạt ngưỡng trong nhiều checkpoint liên tiếp hoặc đánh giá lại checkpoint được chọn trên một bộ episode độc lập.

## 16. Robustness và generalization

Một policy có thể hoạt động tốt trên seed môi trường đã thấy nhưng kém khi điều kiện thay đổi.

Có thể kiểm tra:

- Initial states mới.
- Nhiễu môi trường ở mức khác.
- Tham số vật lý thay đổi trong miền hợp lý.
- Mục tiêu hoặc cấu hình nhiệm vụ khác.
- Episode dài/ngắn khác nhau.
- Observation bị nhiễu hoặc thiếu trong phạm vi đã định nghĩa.

### In-distribution và out-of-distribution

- In-distribution evaluation: kiểm tra trên các tình huống thuộc phân phối môi trường mục tiêu.
- Out-of-distribution evaluation: kiểm tra trên tình huống có thay đổi so với phân phối train.

Không gộp hai kết quả thành một mean duy nhất. Báo riêng để thấy policy tổng quát hóa đến đâu và ở điều kiện nào bắt đầu thất bại.

### Worst-case và tail performance

Mean return cao vẫn có thể đi kèm một số episode thất bại nghiêm trọng. Có thể báo:

- 10th percentile return.
- Worst-k episodes hoặc CVaR theo định nghĩa đã nêu.
- Tỷ lệ vi phạm constraint.
- Success rate theo từng scenario group.

Các chỉ số tail giúp đánh giá rủi ro mà mean không thể hiện.

## 17. Learning curve và smoothing

Training return thường dao động mạnh. Có thể dùng moving average hoặc exponential smoothing để giúp quan sát xu hướng:

\[
\tilde G_t=\alpha G_t+(1-\alpha)\tilde G_{t-1}.
\]

Nhưng đường làm mượt không thay thế dữ liệu gốc:

- Smoothing làm giảm độ nhiễu thị giác, không làm tăng số runs độc lập.
- Cần ghi rõ cửa sổ hoặc hệ số smoothing.
- Không dùng đường làm mượt để che giấu run thất bại hoặc độ biến động lớn.
- Nên hiển thị vùng bất định qua nhiều seeds cùng với đường trung bình.

Đối với learning curve, có thể tổng hợp evaluation return tại mỗi interaction checkpoint qua training seeds, sau đó tính mean và vùng biến động giữa runs ở từng checkpoint.

## 18. Ví dụ Python: đánh giá policy trên nhiều episode seeds

Ví dụ sau dùng API kiểu Gymnasium. Hàm nhận callback chọn hành động để không phụ thuộc một thư viện agent cụ thể. Callback cần trả về action hợp lệ với environment.

~~~python
import numpy as np

def evaluate_policy(
    env,
    select_action,
    episode_seeds,
    deterministic=True,
):
    episode_results = []

    for episode_seed in episode_seeds:
        observation, info = env.reset(seed=int(episode_seed))
        terminated = False
        truncated = False
        total_reward = 0.0
        episode_length = 0
        success = False

        while not (terminated or truncated):
            action = select_action(
                observation,
                deterministic=deterministic,
            )
            (
                next_observation,
                reward,
                terminated,
                truncated,
                info,
            ) = env.step(action)

            total_reward += float(reward)
            episode_length += 1
            success = success or bool(info.get("is_success", False))
            observation = next_observation

        episode_results.append({
            "seed": int(episode_seed),
            "return": total_reward,
            "length": episode_length,
            "success": success,
            "terminated": bool(terminated),
            "truncated": bool(truncated),
        })

    returns = np.asarray(
        [row["return"] for row in episode_results],
        dtype=float,
    )
    successes = np.asarray(
        [row["success"] for row in episode_results],
        dtype=float,
    )

    summary = {
        "episodes": len(episode_results),
        "mean_return": float(returns.mean()),
        "std_return": float(returns.std(ddof=1))
            if len(returns) > 1 else 0.0,
        "median_return": float(np.median(returns)),
        "success_rate": float(successes.mean()),
    }
    return episode_results, summary
~~~

Lưu ý:

- Dùng một bộ episode seeds xác định để so sánh các policy trong validation.
- Giữ bộ test seeds khác để đánh giá cuối.
- Nếu môi trường không cung cấp trường is_success, cần định nghĩa success bằng điều kiện trạng thái hoặc metric riêng.
- Hàm kết thúc episode khi terminated hoặc truncated; báo riêng hai cờ để phân tích.
- Nếu đánh giá stochastic policy, callback phải lấy mẫu hành động theo đúng phân phối triển khai.

## 19. Ví dụ Python: tổng hợp nhiều training seeds và bootstrap CI

Giả sử sau mỗi lần train, ta đã tính mean evaluation return trên cùng số episode. Mỗi phần tử trong run_means là một training run độc lập.

~~~python
import numpy as np

def summarize_training_runs(
    run_means,
    n_bootstrap=10000,
    confidence=0.95,
    random_state=0,
):
    values = np.asarray(run_means, dtype=float)
    if values.ndim != 1 or len(values) < 2:
        raise ValueError("Need at least two independent training runs.")
    if not np.isfinite(values).all():
        raise ValueError("Run means must be finite.")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1.")

    rng = np.random.default_rng(random_state)
    n_runs = len(values)
    bootstrap_means = np.empty(n_bootstrap, dtype=float)

    for index in range(n_bootstrap):
        sample = rng.choice(values, size=n_runs, replace=True)
        bootstrap_means[index] = sample.mean()

    alpha = 1.0 - confidence
    lower, upper = np.quantile(
        bootstrap_means,
        [alpha / 2, 1 - alpha / 2],
    )

    return {
        "n_training_runs": n_runs,
        "mean": float(values.mean()),
        "std_between_runs": float(values.std(ddof=1)),
        "median": float(np.median(values)),
        "ci_lower": float(lower),
        "ci_upper": float(upper),
        "confidence": confidence,
    }


run_means = [120.0, 115.0, 128.0, 42.0, 122.0]
print(summarize_training_runs(run_means))
~~~

Bootstrap trong ví dụ lấy mẫu ở cấp training run, phù hợp khi mỗi phần tử là một mean đã tính từ policy của một run. Với số runs rất ít, khoảng bootstrap có thể không ổn định; cần báo số runs và xem từng run, không chỉ dựa vào CI.

## 20. Ví dụ Python: learning curve theo interaction budget

Giả sử đã lưu kết quả đánh giá ở mỗi checkpoint, với các cột training_seed, env_interactions và eval_return. Mỗi run phải dùng cùng lịch checkpoint hoặc được nội suy theo một quy tắc đã định trước.

~~~python
import pandas as pd

# records là DataFrame thu thập từ nhiều lần huấn luyện.
# Mỗi dòng là mean evaluation return của một training run
# tại một interaction checkpoint.

curve = (
    records.groupby("env_interactions")["eval_return"]
    .agg(["mean", "std", "count"])
    .reset_index()
)

curve["sem"] = curve["std"] / curve["count"] ** 0.5
curve["ci_approx_lower"] = curve["mean"] - 1.96 * curve["sem"]
curve["ci_approx_upper"] = curve["mean"] + 1.96 * curve["sem"]

print(curve)
~~~

Khoảng mean ± 1.96 × SEM chỉ là xấp xỉ dựa trên điều kiện phù hợp và số runs đủ lớn. Với ít training seeds, nên dùng CI t hoặc bootstrap và luôn hiển thị số runs tại từng checkpoint. Nếu một run dừng sớm, cần xử lý missing checkpoint có chủ đích; không âm thầm bỏ run mà không ghi rõ.

## 21. Thiết kế một benchmark RL có thể tái lập

Một protocol thực tế có thể gồm:

1. Xác định environment, phiên bản, observation/action spaces và reward definition.
2. Xác định training interaction budget.
3. Chọn tập training seeds độc lập.
4. Chọn validation episode seeds để theo dõi checkpoint và chọn hyperparameter.
5. Chọn test episode seeds riêng, không dùng trong tuning.
6. Chốt deterministic hay stochastic evaluation.
7. Chốt số episode cho mỗi checkpoint.
8. Ghi episodic return, success, length, termination reason và constraint violations.
9. Tổng hợp mean/std/CI ở cấp training run.
10. Báo learning curve theo interactions và wall-clock nếu cần.

### Ví dụ cấu hình benchmark

| Thành phần | Cấu hình minh họa |
|---|---|
| Training seeds | 10 seed độc lập |
| Interaction budget | 1.000.000 transitions/run |
| Evaluation checkpoints | Mỗi 100.000 transitions |
| Validation episodes | 20 episodes/checkpoint |
| Test episodes | 100 episodes/checkpoint cuối |
| Primary metric | Mean episodic return |
| Secondary metrics | Success rate, episode length |
| Guardrails | Failure rate, constraint violations |

Các con số chỉ là ví dụ. Quy mô thật cần dựa vào chi phí môi trường, độ biến động và độ chính xác mong muốn.

## 22. Các lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Báo training return như evaluation return | Training còn exploration và update | Đánh giá policy đã khóa riêng |
| Chỉ chạy một training seed | Không đo được độ biến động giữa lần train | Chạy nhiều seed độc lập |
| Xem episode là training run độc lập | Đánh giá thấp uncertainty giữa policies | Tổng hợp trước theo run rồi qua seeds |
| So sánh theo số episode | Episode length có thể khác nhau | Dùng environment interactions |
| Chỉ báo mean return | Che giấu run thất bại và tail risk | Báo SD, median, quantile và success |
| Dùng cùng test seeds để chọn checkpoint | Test bị overfit qua quyết định lặp | Dùng validation seeds và test holdout |
| Tắt stochasticity không đúng mục tiêu | Đánh giá policy khác với policy triển khai | Chọn deterministic/stochastic đúng use case |
| Không phân biệt terminated và truncated | Diễn giải sai kết quả episode | Lưu lý do kết thúc riêng |
| Smoothing đường học quá mạnh | Che giấu dao động hoặc run thất bại | Ghi rõ smoothing và giữ số liệu gốc |
| Đếm vector step thay vì transitions | Sai ngân sách tương tác | Đếm tổng transitions của mọi env |
| Chỉ so sample efficiency | Bỏ qua chi phí tính toán | Báo thêm wall-clock và tài nguyên |
| Không kiểm tra constraint violations | Reward cao nhưng hành vi không an toàn | Báo guardrails riêng |
| Gộp OOD với in-distribution | Che giấu khả năng tổng quát hóa | Báo riêng từng scenario group |

## 23. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Episodic return

Một episode nhận các reward [1, 2, -1, 4].

1. Tổng episodic return không chiết khấu là bao nhiêu?
2. Nếu \(\gamma=0,9\), discounted return là bao nhiêu?
3. Vì sao phải ghi rõ loại return đang báo cáo?

### Bài 2 — Sample efficiency

Agent A đạt success rate 80% sau 300.000 environment interactions. Agent B đạt cùng ngưỡng sau 900.000 interactions. Điều kiện đánh giá giống nhau.

1. Agent nào sample-efficient hơn đối với ngưỡng này?
2. Cần kiểm tra gì để chắc rằng kết luận không đến từ một training seed may mắn?

### Bài 3 — Seed và đơn vị độc lập

Một nhóm huấn luyện một policy rồi đánh giá trên 200 episodes. Nhóm báo cáo n=200 để thể hiện số lần chạy độc lập.

Vấn đề là gì? Nếu muốn đánh giá độ ổn định của thuật toán qua quá trình huấn luyện, cần thiết kế lại thế nào?

### Bài 4 — Mean và median

Năm training runs có mean evaluation return:

\[
[120, 115, 128, 42, 122].
\]

1. Tính mean và median.
2. Vì sao cần xem từng run hoặc phân vị thấp?
3. Mean cao có đủ để kết luận thuật toán đáng tin không?

### Bài 5 — Fixed interaction budget

Thuật toán A có episode trung bình 100 bước, thuật toán B có episode trung bình 500 bước. Cả hai được chạy 1.000 episodes.

Vì sao đây có thể là phép so sánh không công bằng về sample efficiency? Nên so sánh bằng ngân sách nào?

### Bài 6 — Evaluation protocol

Một nhóm dùng test episode seeds để chọn checkpoint tốt nhất sau mỗi 50.000 interactions, rồi báo kết quả tốt nhất trên chính test seeds đó.

Sai sót là gì? Hãy đề xuất cách tách validation và test.

### Gợi ý tự đối chiếu

1. Tổng không chiết khấu là \(1+2-1+4=6\). Discounted return là \(1+0,9(2)+0,9^2(-1)+0,9^3(4)=4,906\). Cần ghi rõ vì discounted return giảm trọng số reward xa.
2. A đạt ngưỡng với ít interactions hơn. Cần chạy nhiều training seeds độc lập, đánh giá trên cùng protocol và báo độ biến động/CI.
3. 200 episodes là các lần đánh giá của cùng một policy, không phải 200 lần huấn luyện độc lập. Cần train nhiều policies với training seeds khác nhau; mỗi policy được đánh giá trên nhiều evaluation episodes.
4. Mean \(=(120+115+128+42+122)/5=105,4\). Median là 120. Run 42 cho thấy một lần thất bại rõ rệt; cần báo SD, quantile thấp và tỷ lệ runs đạt ngưỡng.
5. Cùng số episodes nhưng số transitions có thể khác nhau nhiều. Dùng fixed environment interaction budget; báo thêm wall-clock nếu chi phí tính toán quan trọng.
6. Test đã được dùng để chọn checkpoint nên không còn độc lập. Dùng validation seeds cho checkpoint selection; khóa checkpoint rồi đánh giá cuối trên test seeds chưa dùng.

## 24. Checklist trước khi báo cáo kết quả RL

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Return | Đã ghi rõ episodic hay discounted return chưa? |
| Evaluation | Policy có được đánh giá riêng, không cập nhật trong episode không? |
| Policy mode | Deterministic hay stochastic có khớp policy triển khai không? |
| Success | Điều kiện thành công có được định nghĩa trước không? |
| Termination | Có phân biệt terminated và truncated không? |
| Interactions | Đã đếm tổng transitions, kể cả vectorized envs chưa? |
| Budget | Các thuật toán có cùng interaction budget không? |
| Seeds | Training seeds, environment seeds và evaluation seeds có được lưu riêng không? |
| Replicates | Có đủ training runs để đánh giá biến động không? |
| Statistics | Có mean, SD, median/quantile và CI phù hợp không? |
| Independence | Có tránh coi episodes của cùng policy là training runs độc lập không? |
| Learning curve | Có biểu diễn evaluation return theo interactions không? |
| Checkpoint | Checkpoint được chọn trên validation, không phải test chưa? |
| Robustness | Có đánh giá scenario mới và tail performance không? |
| Guardrails | Có báo failure, constraint violations và chi phí không? |
| Reproducibility | Có lưu version, config, seeds, budget và evaluation protocol không? |

**Ghi nhớ:** Episodic return đo tổng phần thưởng của một episode; environment interactions cho biết lượng dữ liệu agent đã trải nghiệm; nhiều training seeds cho biết kết quả có lặp lại qua các lần học độc lập hay không. Đánh giá policy riêng với quá trình train, so sánh bằng cùng interaction budget, giữ validation và test scenarios tách biệt, rồi báo mean cùng độ biến động và khoảng bất định. Một kết quả RL đáng tin cần thể hiện cả chất lượng trung bình, sample efficiency, độ ổn định và các rủi ro ở những episode khó.
