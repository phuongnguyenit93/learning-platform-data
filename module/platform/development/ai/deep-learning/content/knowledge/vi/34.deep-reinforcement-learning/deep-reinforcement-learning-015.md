# Đánh giá bằng nhiều seed, nhiều episode và ngân sách tương tác

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Học tăng cường sâu  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào protocol đánh giá Deep Reinforcement Learning có kiểm soát ngẫu nhiên, số episode và ngân sách environment interactions.

Một agent reinforcement learning có thể đạt reward rất cao trong một lần chạy nhưng thất bại ở lần chạy khác. Kết quả thay đổi do khởi tạo mạng, exploration, thứ tự minibatch, replay sampling, môi trường ngẫu nhiên và các episode evaluation. Vì vậy, một con số reward từ một seed hoặc một episode không đủ để kết luận thuật toán tốt hơn.

Đánh giá DRL cần tách ba nguồn biến thiên. **Training seed** tạo ra một lần huấn luyện độc lập; **evaluation episode/scenario seed** tạo ra một điều kiện kiểm tra cụ thể cho policy đã huấn luyện; **interaction budget** cho biết agent được phép tương tác với environment bao nhiêu lần trước khi đo hiệu năng. Nhiều episode trên cùng một policy giúp ước lượng độ biến thiên khi đánh giá, nhưng không thay thế nhiều lần huấn luyện độc lập.

Bài học xây dựng protocol từ việc khóa train/validation/test scenarios, thiết lập seed, chọn số training runs và evaluation episodes, định nghĩa environment steps, ghi learning curves, tính confidence intervals và so sánh ở cùng ngân sách. Các ví dụ Python/PyTorch minh họa seeding, evaluation loop, bootstrap interval và area under the learning curve.

Sau bài này, người học có thể:

1. Phân biệt training seed, evaluation seed và episode.
2. Giải thích vì sao cần nhiều lần huấn luyện độc lập và nhiều episode đánh giá.
3. Thiết kế tập evaluation scenarios tách biệt với dữ liệu dùng tuning.
4. Định nghĩa interaction budget và phân biệt environment steps với gradient updates.
5. Tính episode return, success rate, confidence interval và các metric bổ sung.
6. So sánh thuật toán bằng learning curves, fixed-budget score và sample efficiency.
7. Xử lý đúng terminated, truncated và stochastic policies khi đánh giá.
8. Báo cáo kết quả có độ bất định, chi phí và khả năng tái lập.

## 1. Vì sao đánh giá DRL khó?

### 1.1. Kết quả phụ thuộc ngẫu nhiên

Trong supervised learning, một test set cố định giúp so sánh mô hình trên cùng các ví dụ. Trong DRL, một policy tương tác với environment và tạo ra trajectory:

\[
\tau=(s_0,a_0,r_0,s_1,a_1,r_1,\ldots).
\]

Trajectory thay đổi theo:

- Tham số khởi tạo của neural network.
- Randomness trong exploration và action sampling.
- Replay buffer và thứ tự lấy minibatch.
- Randomness của environment: vị trí khởi đầu, vật cản, thời tiết, đối thủ hoặc dynamics.
- Parallel environment scheduling và hardware kernels.

Do đó, cùng một thuật toán và hyperparameters vẫn có thể cho kết quả khác nhau giữa các lần chạy.

### 1.2. Một lần chạy không đại diện cho thuật toán

Một training run tốt có thể là kết quả của seed thuận lợi. Nếu chỉ chọn run tốt nhất, báo cáo sẽ đánh giá quá cao hiệu năng kỳ vọng. Nếu chỉ dùng một run, ta không biết độ ổn định giữa các lần huấn luyện.

### 1.3. Nhiều episode cũng chưa đủ

Giả sử một policy đã được huấn luyện một lần. Chạy 100 evaluation episodes giúp ước lượng hiệu năng của policy đó trên các episode/scenarios được lấy mẫu. Tuy nhiên, 100 episode này vẫn chia sẻ cùng một bộ weights. Chúng không phản ánh đầy đủ biến thiên do training initialization, exploration history và optimization trajectory.

Vì vậy, cần cả:

- Nhiều training seeds để đánh giá biến thiên giữa các policy được huấn luyện độc lập.
- Nhiều evaluation episodes/scenarios cho mỗi policy để đánh giá biến thiên khi policy tương tác với environment.

### 1.4. Ngân sách tương tác ảnh hưởng kết luận

Thuật toán A có thể học nhanh trong 100.000 environment steps nhưng dừng cải thiện sau đó. Thuật toán B có thể học chậm hơn lúc đầu nhưng đạt reward cao hơn ở 2 triệu steps. Kết luận phụ thuộc ngân sách mà ứng dụng cho phép.

Không thể so sánh công bằng nếu một thuật toán được tương tác với environment nhiều hơn đáng kể mà không công bố khác biệt.

## 2. Phân biệt training seed, evaluation seed và episode

### 2.1. Training seed

Training seed điều khiển các nguồn ngẫu nhiên trong một lần huấn luyện, thường gồm:

- Python random.
- NumPy random generator.
- PyTorch CPU và CUDA RNG.
- Environment reset/initial state trong lúc training.
- Action sampling và exploration noise.
- Replay buffer sampling.
- DataLoader hoặc thứ tự xử lý dữ liệu phụ trợ.

Mỗi training seed nên tạo một lần huấn luyện độc lập từ cùng protocol. Không tái sử dụng checkpoint của seed trước rồi gọi đó là một run độc lập.

### 2.2. Evaluation seed

Evaluation seed xác định một episode/scenario kiểm tra. Tùy environment, seed có thể điều khiển:

- Initial state.
- Vị trí hoặc thuộc tính đối tượng.
- Nhiễu cảm biến.
- Dynamics ngẫu nhiên.
- Các sự kiện trong episode.

Nên dùng cùng một danh sách evaluation seeds khi so sánh các thuật toán, nếu environment hỗ trợ tạo điều kiện tương đương. Cách này giảm nhiễu do scenario khó/dễ khác nhau.

### 2.3. Episode

Episode là một lần tương tác từ reset đến khi environment kết thúc hoặc đạt giới hạn thời gian. Một training run có thể trải qua hàng nghìn episode; một policy checkpoint cũng có thể được đánh giá trên nhiều episode.

Số episode không đồng nghĩa số environment steps: episode có độ dài khác nhau. Một policy giải quyết nhiệm vụ nhanh có thể dùng ít steps hơn nhưng có return cao hơn.

### 2.4. Các cấp độ ngẫu nhiên

| Cấp độ | Ví dụ | Nên được kiểm soát thế nào? |
|---|---|---|
| Training run | Initialization, exploration, replay sampling | Nhiều training seeds độc lập |
| Evaluation scenario | Initial state, map, traffic, weather | Tập evaluation seeds cố định |
| Episode randomness | Action sampling, event noise | Nhiều episodes/policy |
| Implementation/hardware | Kernel, parallel scheduling | Ghi phiên bản và cấu hình; kiểm tra reproducibility |

Một số environment không bảo đảm cùng seed tạo chính xác cùng trajectory trên mọi phiên bản hoặc phần cứng. Hãy kiểm tra semantics của simulator thay vì giả định seed luôn tái lập tuyệt đối.

## 3. Thiết kế tập evaluation scenarios

### 3.1. Tách training, validation và test

Một protocol đáng tin cậy có ba nhóm:

- **Training scenarios:** dùng để thu thập experience và cập nhật policy.
- **Validation scenarios:** dùng để chọn checkpoint, hyperparameters, stopping rule hoặc cấu hình policy.
- **Test scenarios:** giữ riêng để đánh giá cuối cùng sau khi đã khóa lựa chọn.

Nếu dùng test score để chọn seed, checkpoint hoặc hyperparameter, test đã trở thành một phần của quá trình tuning và không còn là ước lượng độc lập.

### 3.2. Phân phối evaluation phải phản ánh deployment

Evaluation scenarios nên bao phủ các điều kiện mà agent sẽ gặp:

- Initial states thường gặp.
- Trường hợp khó nhưng hợp lệ.
- Các mức nhiễu hoặc biến thiên dynamics.
- Các nhóm đối tượng hoặc môi trường khác nhau.
- Những tình huống hiếm có ý nghĩa vận hành.

Không chỉ chọn các episode dễ. Cũng không nên chỉ chọn toàn tình huống cực đoan nếu deployment chủ yếu gặp tình huống thông thường.

### 3.3. In-distribution và out-of-distribution

Có thể chia evaluation thành:

- **In-distribution (ID):** cùng phân phối với các scenario huấn luyện, nhưng dùng seeds/instances riêng.
- **Out-of-distribution (OOD):** thay đổi có chủ đích như map mới, dynamics mới, noise mới hoặc cấu hình đối thủ chưa gặp.

Báo riêng ID và OOD. Không gộp hai nhóm thành một con số nếu mục tiêu là phân tích khả năng tổng quát hóa.

### 3.4. Scenario groups

Với môi trường phức tạp, phân tầng evaluation theo nhóm:

- Độ khó.
- Địa điểm hoặc map.
- Mức nhiễu.
- Tải hệ thống.
- Loại đối thủ.
- Điều kiện thời tiết.

Báo mean toàn bộ cùng kết quả từng nhóm. Một agent có thể đạt mean cao nhưng thất bại ở nhóm quan trọng.

### 3.5. Common random numbers

Khi environment cho phép, dùng cùng evaluation seeds/scenarios cho các thuật toán để tạo so sánh paired theo điều kiện. Đây là kỹ thuật common random numbers: biến thiên do scenario được chia sẻ, giúp phân tích chênh lệch dễ hơn.

Tuy nhiên, cùng seed không nhất thiết tạo cùng trạng thái sau những action khác nhau. Policy khác nhau sẽ đi qua trajectory khác nhau; pairing chủ yếu kiểm soát điều kiện reset hoặc nguồn randomness chung, không biến hai trajectory thành giống nhau.

## 4. Chọn số training seeds và evaluation episodes

### 4.1. Không có một con số đúng cho mọi bài toán

Số training runs và evaluation episodes phụ thuộc:

- Mức độ stochastic của environment.
- Variance giữa các training runs.
- Độ lớn chênh lệch cần phát hiện.
- Chi phí mỗi episode và mỗi lần huấn luyện.
- Mức độ rủi ro của quyết định triển khai.

Không nên xem 3, 5 hay 10 seeds là bảo đảm thống kê. Đó chỉ có thể là quy mô khởi đầu trong một số benchmark; báo cáo cần nêu lý do chọn số lần lặp.

### 4.2. Pilot study

Có thể chạy một pilot với một số training seeds và evaluation episodes để ước lượng:

- Variance giữa training runs.
- Variance giữa episodes của cùng policy.
- Chi phí một evaluation episode.
- Thời gian training đến ngân sách mục tiêu.

Sau đó quyết định số lần lặp chính thức dựa trên độ rộng confidence interval mong muốn và chi phí.

### 4.3. Training runs và episodes trả lời câu hỏi khác nhau

| Câu hỏi | Cấp độ lấy mẫu phù hợp |
|---|---|
| Thuật toán có ổn định qua các lần train? | Training seeds |
| Policy này hoạt động thế nào trên nhiều initial states? | Evaluation episodes/scenarios |
| Chênh lệch có phụ thuộc một vài scenario? | Paired scenario seeds và phân tích theo nhóm |
| Kết quả có tái lập trên phần cứng/phiên bản khác? | Repeated implementation runs và environment/version checks |

### 4.4. Quy tắc dừng theo độ chính xác

Có thể định trước mục tiêu độ rộng CI hoặc sai số chuẩn. Nếu dùng sequential evaluation, phải định nghĩa trước stopping rule và cách điều chỉnh việc xem kết quả nhiều lần. Dừng ngay khi thấy kết quả “đẹp” mà không có quy tắc có thể tạo bias.

### 4.5. Tách số episode dùng để tuning và báo cáo

Validation episodes có thể được xem nhiều lần để chọn checkpoint. Test episodes chỉ nên dùng theo protocol cuối đã khóa. Nếu test được dùng lặp đi lặp lại để ra quyết định, cần một tập test mới hoặc báo rõ giới hạn đó.

## 5. Định nghĩa interaction budget

### 5.1. Environment interactions

Một environment interaction thường là một transition:

\[
(s_t,a_t,r_t,s_{t+1}).
\]

Với vectorized environments có \(N\) environment chạy song song, một vector step thường tạo \(N\) transitions. Khi báo tổng interactions, cần nói rõ đang đếm vector calls hay transitions thực tế.

\[
N_{\mathrm{transitions}}
=N_{\mathrm{envs}}\times N_{\mathrm{vector\ steps}}.
\]

### 5.2. Các loại ngân sách khác nhau

| Đại lượng | Ý nghĩa | Có phải environment interaction không? |
|---|---|---|
| Environment transitions | Số state-action transitions thu thập | Có |
| Episodes | Số lần reset đến kết thúc/truncation | Không tương đương steps |
| Gradient updates | Số lần optimizer cập nhật weights | Không |
| Replay samples | Số transition được lấy từ buffer để train | Không phải interaction mới |
| Wall-clock time | Thời gian thực chạy | Không |
| Simulator calls | Số lần gọi API step | Cần quy đổi nếu vectorized |
| Frames | Số frame vật lý trong một số simulator | Có thể khác agent steps khi dùng frame skip |

Một off-policy algorithm có thể dùng lại một transition nhiều lần. Điều đó tăng gradient updates nhưng không tăng số environment interactions mới.

### 5.3. Frame skip và action repeat

Trong môi trường hình ảnh, một action có thể được giữ trong nhiều frames. Nếu agent gọi step một lần nhưng simulator tiến 4 frames, hãy báo cả agent steps và raw frames. Nếu không, hai benchmark dùng frame skip khác nhau có thể bị so sánh sai.

### 5.4. Reset cost và failed episodes

Một số simulator có reset đắt hoặc cần chuẩn bị scenario. Báo số resets, thời gian reset và tỷ lệ episode bị invalid. Không âm thầm loại bỏ episode thất bại nếu thất bại là outcome hợp lệ của policy.

### 5.5. Cùng ngân sách có nghĩa gì?

Để so sánh sample efficiency, cho các thuật toán cùng giới hạn environment transitions hoặc cùng ngân sách đã định. Đồng thời báo gradient updates và wall-clock vì cùng interactions không đồng nghĩa cùng compute.

## 6. Metric đánh giá theo episode

### 6.1. Episode return

Undiscounted episode return:

\[
R_i=\sum_{t=0}^{T_i-1}r_{i,t}.
\]

Đây thường là tổng reward thực nhận trong episode. Nếu objective của thuật toán dùng discounted return, có thể báo thêm discounted return:

\[
G_i=\sum_{t=0}^{T_i-1}\gamma^t r_{i,t}.
\]

Không nhầm episode return không chiết khấu với training return đã discount.

### 6.2. Mean và median return

Với \(M\) evaluation episodes:

\[
\bar R=\frac1M\sum_{i=1}^{M}R_i.
\]

Median return ít nhạy với outlier hơn mean. Nên báo cả hai nếu phân phối return lệch hoặc có một số episode thất bại rất nặng.

### 6.3. Success rate

Nếu episode có tiêu chí thành công rõ ràng:

\[
\widehat p_{\mathrm{success}}
=\frac{\text{số episode thành công}}{M}.
\]

Định nghĩa success phải được xác định trước, chẳng hạn đạt mục tiêu trước time limit và không vi phạm constraint. Không suy success chỉ từ reward nếu reward function có thể thưởng cho hành vi không mong muốn.

### 6.4. Episode length

Độ dài episode:

\[
L_i=T_i.
\]

Episode ngắn có thể biểu thị giải quyết nhiệm vụ nhanh hoặc thất bại sớm. Cần đọc cùng success rate và return.

### 6.5. Constraint violations và chi phí

Tùy bài toán, có thể đo:

- Số lần va chạm hoặc vi phạm giới hạn.
- Năng lượng tiêu thụ.
- Thời gian hoàn thành.
- Control smoothness.
- Số lần cần can thiệp của con người.
- Tỷ lệ trạng thái không an toàn.

Một policy reward cao nhưng vi phạm safety constraints nhiều có thể không đủ điều kiện triển khai.

### 6.6. Phân tích phân phối

Mean có thể che giấu tail failures. Xem histogram, quantiles, lower-tail return, worst-case scenario hợp lệ và success rate theo nhóm. Với ứng dụng nhạy rủi ro, percentile thấp hoặc CVaR có thể quan trọng hơn mean.

CVaR ở mức \(\alpha\) thường tóm tắt return trung bình trong phần đuôi xấu nhất theo quy ước đã chọn. Phải ghi rõ dùng lower-tail return hay loss và định nghĩa percentile.

## 7. Ước lượng độ bất định

### 7.1. Standard deviation và standard error

Với các giá trị \(x_1,\ldots,x_n\), sample standard deviation:

\[
s=\sqrt{\frac{1}{n-1}
\sum_{i=1}^{n}(x_i-\bar x)^2}.
\]

Standard error của mean:

\[
\operatorname{SE}(\bar x)=\frac{s}{\sqrt n}.
\]

Standard deviation mô tả độ phân tán của quan sát; standard error mô tả độ bất định của ước lượng mean dưới giả định lấy mẫu phù hợp. Không thay thế hai đại lượng cho nhau.

### 7.2. Confidence interval

Với mẫu độc lập và giả định phù hợp, t-interval:

\[
\bar x\pm t_{n-1,1-\alpha/2}\frac{s}{\sqrt n}.
\]

Với ít runs và phân phối lệch, khoảng tin cậy bootstrap có thể hữu ích. Cần nêu đơn vị resampling và cấp độ độc lập.

### 7.3. Không coi mọi episode là độc lập giữa training runs

Các episode từ cùng một trained policy chia sẻ weights và lịch sử huấn luyện. Nếu gộp toàn bộ episode của nhiều training runs rồi bootstrap như thể tất cả độc lập, CI có thể quá hẹp.

Một cách đơn giản:

1. Tính mean evaluation return riêng cho từng training run.
2. Xem mỗi run là một đơn vị lấy mẫu độc lập.
3. Ước lượng mean và CI trên các run-level means.

Nếu muốn giữ cả hai nguồn variance, dùng hierarchical bootstrap: resample training runs trước, rồi resample episodes bên trong từng run.

### 7.4. Confidence interval cho success rate

Success/failure là biến Bernoulli. Có thể dùng Wilson interval hoặc bootstrap phù hợp thay cho interval chuẩn đơn giản khi số episode ít hoặc tỷ lệ gần 0/1. Luôn báo số episode thành công trên tổng số episode.

### 7.5. Effect size

Ngoài CI của từng thuật toán, báo chênh lệch:

\[
\Delta=\bar R_A-\bar R_B.
\]

Khi có pairing hợp lệ, tính chênh lệch theo cùng evaluation scenarios. Một chênh lệch nhỏ nhưng CI rộng chưa đủ để kết luận có khác biệt ổn định.

## 8. Paired evaluation và common random numbers

### 8.1. Ghép theo evaluation scenarios

Giả sử mỗi policy được đánh giá trên cùng các scenario seeds \(e_1,\ldots,e_M\). Với scenario \(j\):

\[
\Delta_j=R_{A,j}-R_{B,j}.
\]

Ước lượng chênh lệch bằng mean của \(\Delta_j\). Cách này loại bớt biến thiên do scenario khó/dễ nếu hai thuật toán có cùng điều kiện reset.

### 8.2. Không ghép training seeds một cách tùy tiện

Training seed 1 của thuật toán A không nhất thiết tương ứng một run ghép cặp tự nhiên với training seed 1 của thuật toán B. Initialization, số lượng RNG calls và training dynamics khác nhau. Pairing có ý nghĩa khi protocol thật sự tạo các đơn vị tương ứng, chẳng hạn cùng scenario seeds hoặc cùng data/task order được định nghĩa trước.

### 8.3. Hierarchical paired analysis

Khi mỗi thuật toán có nhiều training runs và mỗi run có nhiều evaluation episodes:

- So sánh episode returns trên cùng scenario seeds trong từng run.
- Tính run-level paired differences nếu có cấu trúc pairing hợp lệ.
- Resample ở cấp training run và scenario để ước lượng CI.

Phải mô tả cấu trúc pairing trong báo cáo.

### 8.4. Khi environment không hỗ trợ common random numbers

Nếu reset seeds không tạo scenario tương ứng, có thể dùng tập scenario được lưu sẵn hoặc benchmark instances cố định. Nếu vẫn không thể ghép, dùng phân tích unpaired và nêu rõ giới hạn.

## 9. Đánh giá theo interaction budget

### 9.1. Learning curve

Gọi \(S(b)\) là performance sau khi đã tiêu thụ ngân sách tương tác \(b\). Learning curve:

\[
(b_0,S_0),(b_1,S_1),\ldots,(b_K,S_K).
\]

Đây là cách quan sát tốc độ học, plateau và mức hiệu năng cuối. Mỗi điểm nên được tính trên cùng evaluation protocol.

### 9.2. Fixed-budget score

Chọn trước một số ngân sách, ví dụ 100k, 500k và 1M transitions. So sánh score ở cùng budget. Các con số chỉ là ví dụ; ngân sách thật cần phù hợp với environment.

### 9.3. Area under the learning curve

Có thể tóm tắt learning curve bằng normalized area:

\[
\operatorname{AUC}=
\frac{1}{b_K-b_0}
\int_{b_0}^{b_K}S(b)\,db.
\]

Với các điểm rời rạc, dùng trapezoidal rule:

\[
\operatorname{AUC}\approx
\frac{1}{b_K-b_0}
\sum_{k=0}^{K-1}
\frac{S_k+S_{k+1}}{2}(b_{k+1}-b_k).
\]

Chỉ so sánh AUC trên cùng khoảng ngân sách và cùng định nghĩa score. Nếu performance scale khác nhau giữa tasks, cân nhắc chuẩn hóa theo benchmark reference và công bố công thức.

### 9.4. Time-to-threshold

Đo số environment steps hoặc wall-clock cần để đạt ngưỡng performance định trước. Nếu một run không đạt ngưỡng trong budget, báo là chưa đạt trong giới hạn quan sát; không tự ngoại suy thời gian.

### 9.5. Sample efficiency và compute efficiency

- Sample efficiency: performance trên mỗi environment interaction hoặc số interactions cần để đạt ngưỡng.
- Compute efficiency: performance theo wall-clock, GPU-hours hoặc energy.

Một thuật toán off-policy có thể tiết kiệm interactions nhưng tốn nhiều gradient updates. Một thuật toán on-policy có thể cần nhiều interactions nhưng parallelize tốt. Cần báo cả hai góc nhìn.

## 10. Đường cong học và cách trình bày

### 10.1. Trục x

Ưu tiên environment transitions khi câu hỏi là sample efficiency. Nếu dùng vector environments, quy đổi về tổng transitions. Có thể dùng log scale khi budget trải nhiều bậc độ lớn.

### 10.2. Trục y

Ghi rõ metric:

- Mean evaluation episode return.
- Success rate.
- Normalized score.
- Constraint violation rate.

Không trộn training reward và evaluation return trong cùng một đường mà không chú thích. Training reward có thể bị ảnh hưởng bởi exploration và reward shaping.

### 10.3. Smoothing

Moving average có thể giúp nhìn xu hướng nhưng làm thay đổi hình dạng đường cong và che biến động. Nếu dùng smoothing:

- Ghi rõ window size hoặc phương pháp.
- Giữ dữ liệu raw để kiểm tra.
- Không dùng smoothing để tính CI như thể các điểm độc lập.
- Báo điểm evaluation thực tế ở các budget cố định.

### 10.4. Error bands

Có thể vẽ mean cùng standard deviation, standard error hoặc confidence interval. Ghi rõ band biểu thị đại lượng nào. Không gọi standard deviation band là confidence interval.

### 10.5. Robust metrics trên nhiều tasks

Khi đánh giá nhiều environment/tasks:

- Interquartile mean (IQM) giảm ảnh hưởng của cực trị so với mean thuần.
- Median biểu diễn trung vị.
- Probability of improvement đo xác suất một thuật toán tốt hơn thuật toán khác theo các đơn vị lấy mẫu phù hợp.
- Performance profiles cho biết tỷ lệ tasks đạt một mức score.

Các metric tổng hợp này hữu ích khi benchmark có nhiều tasks, nhưng vẫn cần báo kết quả theo từng task để tránh che giấu trường hợp thất bại.

## 11. Seed management và tái lập

### 11.1. Seed toàn cục

Ví dụ đặt seed cho Python, NumPy và PyTorch:

~~~python
import random
import numpy as np
import torch

def seed_everything(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
~~~

Hàm này đặt các RNG phổ biến nhưng chưa tự seed mọi environment, action space, worker hoặc thư viện bên ngoài.

### 11.2. Deterministic algorithms

Có thể yêu cầu PyTorch dùng deterministic algorithms khi các operation hỗ trợ:

~~~python
def configure_torch_determinism(enabled=True):
    torch.use_deterministic_algorithms(enabled)
    if torch.backends.cudnn.is_available():
        torch.backends.cudnn.deterministic = enabled
        torch.backends.cudnn.benchmark = not enabled
~~~

Chế độ deterministic có thể chậm hơn hoặc báo lỗi với operation không có deterministic implementation. Nó không bảo đảm kết quả giống hệt giữa mọi GPU, driver, framework version hoặc hệ điều hành.

### 11.3. Seed environment

Với API Gymnasium kiểu đơn:

~~~python
observation, info = env.reset(seed=episode_seed)
if hasattr(env.action_space, "seed"):
    env.action_space.seed(episode_seed)
~~~

Đặt seed khi reset episode đầu tiên hoặc theo từng episode theo protocol. Nếu environment có wrapper, vector workers hoặc RNG nội bộ riêng, cần seed theo API tương ứng.

### 11.4. Seed vectorized environments

Với N environment workers, nên dùng seed khác nhau nhưng tái lập được:

\[
s_i=s_{\mathrm{base}}+i,\qquad i=0,\ldots,N-1.
\]

Đây là ví dụ đơn giản; có thể dùng SeedSequence để sinh streams độc lập hơn. Không gán cùng một seed cho mọi worker nếu mục tiêu là tạo nhiều trajectories khác nhau.

### 11.5. Lưu manifest

Mỗi run nên lưu:

- Algorithm và config.
- Training seed.
- Evaluation seed list.
- Environment/version và wrapper configuration.
- Observation/action normalization state.
- Interaction budget.
- Checkpoint step.
- Framework, hardware, driver và dependency versions.
- Git commit hoặc source revision.

Không chỉ lưu model weights; thiếu environment config và seed list có thể khiến kết quả không tái lập.

## 12. Gymnasium: evaluation loop cho một policy

### 12.1. Nguyên tắc

Evaluation loop cần:

1. Đặt model ở inference/eval mode.
2. Reset environment với seed đã định.
3. Chọn action theo evaluation policy đã công bố.
4. Chạy đến terminated hoặc truncated.
5. Ghi episode return, length và outcome.
6. Không cập nhật weights trong lúc evaluation.

### 12.2. Hàm đánh giá tổng quát

~~~python
import numpy as np

def evaluate_policy(
    env,
    act_fn,
    episode_seeds,
    deterministic=True,
    success_key="is_success",
    policy_generator_factory=None,
):
    if len(episode_seeds) == 0:
        raise ValueError("episode_seeds must not be empty")
    records = []

    for episode_seed in episode_seeds:
        observation, info = env.reset(seed=int(episode_seed))
        if hasattr(env.action_space, "seed"):
            env.action_space.seed(int(episode_seed))
        policy_generator = (
            policy_generator_factory(int(episode_seed))
            if policy_generator_factory is not None
            else None
        )

        episode_return = 0.0
        episode_length = 0
        terminated = False
        truncated = False
        success = None

        while not (terminated or truncated):
            action = act_fn(
                observation,
                deterministic=deterministic,
                generator=policy_generator,
            )
            observation, reward, terminated, truncated, info = (
                env.step(action)
            )
            episode_return += float(reward)
            episode_length += 1

            if success_key in info:
                success = bool(info[success_key])

        records.append({
            "seed": int(episode_seed),
            "return": episode_return,
            "length": episode_length,
            "terminated": bool(terminated),
            "truncated": bool(truncated),
            "success": success,
        })

    return records
~~~

Ví dụ giả định environment tuân theo API Gymnasium 5 giá trị trả về từ step. Với vectorized environments, auto-reset wrappers hoặc nested info dictionaries, cần điều chỉnh cách lấy terminal observation và success flag. Nếu success được ghi ở terminal observation info riêng, hãy đọc theo đúng wrapper contract.

Reset seed của environment không tự seed PyTorch RNG bên trong policy. Với stochastic evaluation, tạo một generator riêng cho mỗi episode rồi truyền generator đó xuyên suốt episode; generator sẽ tiến trạng thái sau mỗi lần sample. Không khởi tạo lại generator ở từng action step vì như vậy có thể lặp lại cùng chuỗi nhiễu. Nếu đánh giá deterministic, generator không ảnh hưởng lựa chọn action.

### 12.3. Thống kê kết quả

~~~python
def summarize_episodes(records):
    if len(records) == 0:
        raise ValueError("records must not be empty")
    returns = np.asarray(
        [item["return"] for item in records],
        dtype=np.float64,
    )
    lengths = np.asarray(
        [item["length"] for item in records],
        dtype=np.float64,
    )
    success_values = [
        item["success"]
        for item in records
        if item["success"] is not None
    ]

    summary = {
        "episodes": len(records),
        "mean_return": float(returns.mean()),
        "std_return": float(returns.std(ddof=1))
        if len(returns) > 1 else 0.0,
        "median_return": float(np.median(returns)),
        "mean_length": float(lengths.mean()),
    }
    if success_values:
        summary["success_rate"] = float(
            np.mean(success_values)
        )
    return summary
~~~

Hàm trên mô tả thống kê trong một evaluation run. Khi có nhiều training seeds, hãy tính summary riêng cho từng trained policy trước khi tổng hợp giữa các runs.

### 12.4. Deterministic hay stochastic evaluation?

Với stochastic policy, có thể:

- Đánh giá bằng cách sample action từ policy.
- Đánh giá bằng mean action hoặc mode action nếu thuật toán/ứng dụng định nghĩa phù hợp.

Phải chọn theo cách policy sẽ được triển khai và ghi rõ trong báo cáo. Nếu deployment dùng stochastic policy nhưng benchmark chỉ dùng mean action, kết quả không phản ánh đúng hành vi thực tế. Ngược lại, nếu production dùng deterministic action, cần đánh giá đúng chế độ đó.

## 13. PyTorch: lấy action trong evaluation

### 13.1. Categorical actor

~~~python
@torch.no_grad()
def categorical_action(
    actor_critic,
    observation,
    device,
    deterministic=True,
    generator=None,
):
    actor_critic.eval()
    state = torch.as_tensor(
        observation,
        dtype=torch.float32,
        device=device,
    ).unsqueeze(0)
    distribution, _ = actor_critic(state)

    if deterministic:
        action = distribution.probs.argmax(dim=-1)
    elif generator is not None:
        action = torch.multinomial(
            distribution.probs,
            num_samples=1,
            generator=generator,
        ).squeeze(-1)
    else:
        action = distribution.sample()
    return int(action.item())
~~~

Deterministic mode chọn action có xác suất lớn nhất. Stochastic mode lấy mẫu từ categorical distribution. Với policy có masking hoặc action constraints, phải áp dụng cùng logic inference như deployment.

### 13.2. Gaussian actor cho action liên tục

Nếu actor trả mean và log standard deviation:

~~~python
@torch.no_grad()
def gaussian_action(
    actor,
    observation,
    device,
    deterministic=True,
    generator=None,
):
    actor.eval()
    state = torch.as_tensor(
        observation,
        dtype=torch.float32,
        device=device,
    ).unsqueeze(0)
    mean, log_std = actor(state)
    std = log_std.exp()

    if deterministic:
        action = mean
    elif generator is not None:
        noise = torch.randn(
            mean.shape,
            dtype=mean.dtype,
            device=mean.device,
            generator=generator,
        )
        action = mean + std * noise
    else:
        action = mean + std * torch.randn_like(std)

    return action.squeeze(0).cpu().numpy()
~~~

Đây là ví dụ Gaussian chưa squashing. Nếu actor dùng tanh-squashed Gaussian như SAC, action phải qua transform và scale về action bounds đúng cách. Không tự clip output trong evaluation nếu deployment pipeline có transform khác.

Có thể tạo generator theo episode bằng factory:

~~~python
def make_episode_generator(seed, device):
    generator = torch.Generator(device=device)
    generator.manual_seed(int(seed))
    return generator

# Khi gọi evaluate_policy:
# policy_generator_factory=lambda seed: make_episode_generator(seed, device)
~~~

## 14. Confidence intervals bằng bootstrap

### 14.1. Bootstrap trên training runs

Giả sử mỗi training run có một evaluation mean. Resample các run-level means có hoàn lại để ước lượng CI của mean:

~~~python
def bootstrap_mean_ci(
    values,
    n_bootstrap=10000,
    confidence=0.95,
    seed=123,
):
    values = np.asarray(values, dtype=np.float64)
    if values.size == 0:
        raise ValueError("values must not be empty")
    if n_bootstrap < 1 or not 0.0 < confidence < 1.0:
        raise ValueError("invalid bootstrap count or confidence level")

    rng = np.random.default_rng(seed)
    indices = rng.integers(
        0, values.size,
        size=(n_bootstrap, values.size),
    )
    bootstrap_means = values[indices].mean(axis=1)
    alpha = 1.0 - confidence
    lower, upper = np.quantile(
        bootstrap_means,
        [alpha / 2, 1.0 - alpha / 2],
    )
    return float(values.mean()), (float(lower), float(upper))
~~~

Đầu vào nên là một giá trị tổng hợp cho mỗi training run, không phải tất cả episodes gộp từ mọi run. Cách này coi training runs là đơn vị độc lập cho mục tiêu suy luận giữa runs.

### 14.2. Hierarchical bootstrap

Nếu muốn thể hiện cả biến thiên giữa training runs và evaluation episodes:

~~~python
def hierarchical_bootstrap_ci(
    run_episode_returns,
    n_bootstrap=5000,
    confidence=0.95,
    seed=123,
):
    arrays = [
        np.asarray(values, dtype=np.float64)
        for values in run_episode_returns
    ]
    if not arrays or any(values.size == 0 for values in arrays):
        raise ValueError("every training run must contain episodes")
    if n_bootstrap < 1 or not 0.0 < confidence < 1.0:
        raise ValueError("invalid bootstrap count or confidence level")

    rng = np.random.default_rng(seed)
    estimates = []

    for _ in range(n_bootstrap):
        sampled_run_ids = rng.integers(
            0, len(arrays), size=len(arrays)
        )
        sampled_run_means = []
        for run_id in sampled_run_ids:
            episodes = arrays[run_id]
            sampled_episode_ids = rng.integers(
                0, len(episodes), size=len(episodes)
            )
            sampled_run_means.append(
                episodes[sampled_episode_ids].mean()
            )
        estimates.append(np.mean(sampled_run_means))

    alpha = 1.0 - confidence
    lower, upper = np.quantile(
        estimates,
        [alpha / 2, 1.0 - alpha / 2],
    )
    overall_mean = np.mean([
        values.mean() for values in arrays
    ])
    return float(overall_mean), (float(lower), float(upper))
~~~

Hierarchical bootstrap minh họa hai tầng lấy mẫu: training run rồi episode trong run. Khi episode seeds được ghép cặp giữa thuật toán, hoặc scenario được phân tầng, bootstrap cần giữ cấu trúc pairing/strata tương ứng; không xáo trộn tùy tiện làm mất thiết kế.

### 14.3. CI không phải xác suất thuật toán tốt hơn

CI 95% của mean mô tả quy trình ước lượng dưới các giả định lấy mẫu. Nó không có nghĩa xác suất 95% tham số thật nằm trong khoảng sau khi đã quan sát dữ liệu. Để so sánh hai thuật toán, nên tính CI cho chênh lệch và báo effect size.

## 15. So sánh nhiều thuật toán bằng paired scenarios

### 15.1. Paired differences

~~~python
def paired_scenario_differences(
    returns_a,
    returns_b,
):
    a = np.asarray(returns_a, dtype=np.float64)
    b = np.asarray(returns_b, dtype=np.float64)
    if a.shape != b.shape:
        raise ValueError("paired arrays must have same shape")
    return a - b
~~~

Hai mảng phải có cùng thứ tự scenario seeds và cùng định nghĩa episode. Hàm chỉ tính differences; cách ước lượng CI vẫn cần tôn trọng nhiều training runs nếu có.

### 15.2. Paired bootstrap trên scenario

Nếu chỉ có một policy checkpoint cho mỗi thuật toán và các scenario seeds được ghép hợp lệ, có thể bootstrap các scenario pairs. Khi có nhiều training runs, cần thêm tầng resampling training run để không giả định mọi episode từ cùng policy độc lập.

### 15.3. Probability of improvement

Có thể báo tỷ lệ scenario pairs mà A có return cao hơn B:

\[
\widehat P(A>B)=
\frac{1}{M}\sum_{j=1}^{M}
\mathbb I[R_{A,j}>R_{B,j}].
\]

Đây là xác suất thực nghiệm trên tập scenario đã chọn, không tự động là xác suất tổng quát trên mọi environment có thể có.

### 15.4. Khi environment không hỗ trợ common random numbers

Nếu reset seeds không tạo scenario tương ứng, có thể dùng tập scenario được lưu sẵn hoặc benchmark instances cố định. Nếu vẫn không thể ghép, dùng phân tích unpaired và nêu rõ giới hạn.

## 16. AUC và fixed-budget analysis bằng Python

### 16.1. Tính normalized AUC

~~~python
import numpy as np

def normalized_learning_curve_auc(budgets, scores):
    budgets = np.asarray(budgets, dtype=np.float64)
    scores = np.asarray(scores, dtype=np.float64)

    if budgets.ndim != 1 or scores.ndim != 1:
        raise ValueError("budgets and scores must be one-dimensional")
    if len(budgets) != len(scores) or len(budgets) < 2:
        raise ValueError("need at least two paired points")
    if np.any(np.diff(budgets) <= 0):
        raise ValueError("budgets must be strictly increasing")

    widths = np.diff(budgets)
    area = np.sum(
        0.5 * (scores[:-1] + scores[1:]) * widths
    )
    return float(area / (budgets[-1] - budgets[0]))
~~~

Kết quả là performance trung bình theo trục ngân sách trên khoảng đã đo. Hai thuật toán chỉ nên so sánh AUC khi dùng cùng budget interval, cùng metric và cùng cách nội suy/đánh giá.

### 16.2. Time-to-threshold

~~~python
def first_budget_reaching_threshold(
    budgets,
    scores,
    threshold,
):
    if len(budgets) != len(scores):
        raise ValueError("budgets and scores must have same length")
    for budget, score in zip(budgets, scores):
        if score >= threshold:
            return float(budget)
    return None
~~~

Giá trị None nghĩa là không đạt threshold trong khoảng quan sát. Khi tổng hợp nhiều seeds, báo tỷ lệ run đạt ngưỡng và phân phối time-to-threshold; không loại bỏ các run không đạt.

### 16.3. Evaluation checkpoints

Chọn các mốc interaction budget trước khi chạy, ví dụ mỗi 100.000 transitions. Nếu đánh giá quá thường xuyên, chi phí evaluation có thể đáng kể; nếu quá thưa, khó xác định thời điểm đạt ngưỡng. Ghi rõ evaluation episodes có được tính vào interaction budget hay không. Thông thường, evaluation interactions được tách khỏi training interactions.

## 17. Terminated, truncated và episode accounting

### 17.1. Hai loại kết thúc

Trong Gymnasium, step thường trả:

\[
(obs,reward,terminated,truncated,info).
\]

- **terminated=True:** environment đạt terminal state theo định nghĩa task.
- **truncated=True:** episode bị dừng do giới hạn bên ngoài như time limit hoặc wrapper.

Trong evaluation, cả hai đều kết thúc episode hiện tại để tính episode return và bắt đầu episode mới.

### 17.2. Không nhầm với bootstrap mask khi training

Khi huấn luyện value-based hoặc actor-critic, terminated thường tắt bootstrap vì không còn future return trong MDP terminal. Truncated có thể vẫn cần bootstrap từ final observation nếu time limit chỉ là giới hạn thu thập. Cần xem semantics của environment và wrapper.

Khi đánh giá return thực tế, ghi episode kết thúc do terminal hay truncation. Không tự coi mọi truncation là thành công hoặc thất bại nếu task chưa định nghĩa như vậy.

### 17.3. Episode bị invalid

Nếu simulator crash hoặc dữ liệu episode không hợp lệ, ghi riêng số episode invalid và lý do. Định nghĩa trước cách xử lý. Không âm thầm bỏ những episode có return thấp chỉ vì chúng làm xấu kết quả.

## 18. Công bằng trong so sánh ngân sách

### 18.1. Cùng interaction budget

So sánh sample efficiency nên dùng cùng số transitions. Với vector environments, tính tổng transitions trên mọi worker. Với frame skip, báo raw frames và agent steps.

### 18.2. Cùng compute budget

Nếu câu hỏi là thuật toán nào hiệu quả về tài nguyên, cần giới hạn hoặc báo:

- Wall-clock.
- GPU/CPU hours.
- Gradient updates.
- Peak memory.
- Environment workers.
- Simulator throughput.

Không thể suy compute efficiency chỉ từ environment steps.

### 18.3. Tuning budget

Một thuật toán được thử 200 cấu hình còn thuật toán khác chỉ thử 5 cấu hình có lợi thế tuning. Báo số trial, search space, validation episodes và quy tắc chọn hyperparameters.

### 18.4. Evaluation overhead

Evaluation không cập nhật weights nhưng vẫn tiêu tốn simulator calls và thời gian. Tách:

- Training interactions.
- Validation interactions.
- Test interactions.
- Total simulator wall-clock.

Điều này đặc biệt quan trọng khi environment đắt hoặc chạy trên robot thật.

### 18.5. Baselines và normalized scores

Khi so sánh nhiều environment có reward scale khác nhau, có thể chuẩn hóa theo random policy và reference policy:

\[
\operatorname{NormalizedScore}=
\frac{R_{\mathrm{agent}}-R_{\mathrm{random}}}
{R_{\mathrm{reference}}-R_{\mathrm{random}}}.
\]

Phải công bố nguồn của hai reference scores và xử lý trường hợp mẫu số bằng 0 hoặc âm. Normalized score không thay thế raw return.

## 19. Báo cáo kết quả và khả năng tái lập

### 19.1. Bảng kết quả tối thiểu

| Thuộc tính | Cần báo cáo |
|---|---|
| Algorithm | Tên và implementation/version |
| Training runs | Số lượng và danh sách seeds |
| Evaluation | Số episodes, scenario seeds, deterministic/stochastic |
| Budget | Environment transitions và mốc checkpoint |
| Return | Mean, median, std hoặc CI |
| Success | Số episode thành công/tổng episode và CI |
| Compute | Wall-clock, hardware, gradient updates |
| Environment | Version, wrappers, time limit, reward definition |
| Selection | Validation protocol và checkpoint selection |
| Test | Scenario set độc lập, số lần đánh giá |

### 19.2. Learning curve

Đường cong nên hiển thị:

- Trục x: environment transitions hoặc wall-clock đã định.
- Trục y: evaluation metric.
- Đường trung tâm: mean hoặc median giữa training runs.
- Error band: nêu rõ std, SE hay CI.
- Mốc evaluation và số training seeds.

Không vẽ một đường duy nhất rồi gọi đó là kết quả trung bình nếu chỉ có một run.

### 19.3. Báo cả mean và phân phối

Một báo cáo tốt có thể gồm:

- Mean và standard deviation.
- Median và interquartile range.
- Confidence interval.
- Success rate.
- Lower-tail performance.
- Per-scenario results.

Chọn thống kê phù hợp với rủi ro của ứng dụng.

### 19.4. Lưu artifacts

Lưu:

- Checkpoints ở các interaction budgets đã định.
- Training logs và evaluation logs.
- Seed lists.
- Environment configuration.
- Hyperparameters và tuning trials.
- Evaluation scripts và metric definitions.
- Hardware/software versions.

Artifact phải liên kết được với đúng training seed và checkpoint step.

## 20. Ví dụ protocol so sánh ba thuật toán

Giả sử cần so sánh DQN, PPO và SAC trên một benchmark gồm nhiều environment. Một protocol minh họa:

### 20.1. Training

- 10 training seeds độc lập cho mỗi thuật toán.
- Cùng tổng ngân sách 1.000.000 environment transitions mỗi run.
- Lưu checkpoint mỗi 100.000 transitions.
- Hyperparameters được chọn trên validation scenarios.
- Ghi gradient updates và wall-clock riêng.

Các con số trên là cấu hình ví dụ, không phải quy tắc bắt buộc. Số seed cần dựa trên variance pilot và precision mong muốn.

### 20.2. Evaluation

- 50 evaluation episodes cho mỗi checkpoint.
- Dùng cùng 50 scenario seeds giữa các thuật toán nếu environment hỗ trợ.
- Đánh giá policy theo đúng chế độ deployment; ghi deterministic hay stochastic.
- Không cập nhật weights hoặc normalization statistics trong evaluation.
- Giữ test scenarios riêng cho đánh giá cuối.

### 20.3. Metrics

- Mean/median episode return.
- Success rate.
- Episode length.
- Constraint violation rate.
- Performance tại 100k, 500k và 1M transitions.
- Normalized AUC trên cùng budget range.
- Wall-clock và peak memory.

### 20.4. Phân tích

1. Tính evaluation mean cho từng training run.
2. Tính mean/CI giữa các training runs.
3. Vẽ learning curve theo transitions.
4. Phân tích chênh lệch trên cùng scenario seeds.
5. Kiểm tra lower-tail return và subgroup performance.
6. So sánh sample efficiency và compute efficiency riêng.

### 20.5. Bảng kết quả cần điền

| Thuật toán | Return @ 100k | Return @ 500k | Return @ 1M | Success rate | AUC |
|---|---:|---:|---:|---:|---:|
| DQN | Đo | Đo | Đo | Đo | Đo |
| PPO | Đo | Đo | Đo | Đo | Đo |
| SAC | Đo | Đo | Đo | Đo | Đo |

Đây là bảng khung cho dữ liệu thực nghiệm. Không điền số liệu minh họa như thể đó là kết quả đo.

## 21. Những lỗi thường gặp khi đánh giá

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ dùng một training seed | Kết quả phụ thuộc run thuận lợi | Chạy nhiều training runs |
| Nhiều episode nhưng chỉ một trained policy | Bỏ qua variance giữa runs | Tách số seeds và số episodes |
| Chọn checkpoint bằng test | Test leakage | Dùng validation để chọn |
| So sánh khác interaction budgets | Kết luận sample efficiency sai | Dùng fixed budgets |
| Đếm vector calls thay transitions | Báo thiếu interactions | Quy đổi theo số environments |
| Không báo frame skip | Budget không tương đương | Báo agent steps và raw frames |
| Gộp episodes như độc lập | CI quá hẹp | Bootstrap theo run/hierarchical |
| Chỉ báo mean | Che giấu tail failures | Báo quantiles/success/subgroups |
| Dùng training reward làm evaluation score | Exploration làm sai diễn giải | Đánh giá policy riêng |
| Không cố định evaluation policy | Kết quả không so sánh được | Ghi deterministic/stochastic |
| Không xử lý truncation rõ ràng | Episode accounting sai | Ghi terminated/truncated |
| Chỉ báo environment steps | Bỏ qua compute | Báo updates và wall-clock |
| Chọn seed tốt nhất | Overestimate hiệu năng | Báo toàn bộ runs theo protocol |
| Smoothing không công bố | Che biến động | Lưu raw curves và mô tả smoothing |

## 22. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Phân biệt seed và episode

Một thuật toán được train một lần rồi đánh giá trên 100 episodes. Vì sao thí nghiệm này chưa đo được đầy đủ variance giữa các training runs?

### Bài 2 — Vectorized interactions

Một agent dùng 8 environments song song và chạy 12.500 vector steps. Có bao nhiêu transitions được thu thập?

### Bài 3 — Episode return

Một episode có rewards [1, 2, -1, 3]. Tính undiscounted episode return. Nếu \(\gamma=0.9\), tính discounted return bắt đầu tại bước đầu.

### Bài 4 — Standard error

Có 16 training runs với sample standard deviation của run-level mean return là 8. Tính standard error của mean.

### Bài 5 — Paired scenarios

Hai thuật toán được đánh giá trên cùng 20 scenario seeds. Vì sao so sánh paired differences có thể giảm nhiễu so với dùng hai tập scenario khác nhau?

### Bài 6 — Budget accounting

Một thuật toán thu thập 500.000 transitions và dùng replay buffer để thực hiện 2 triệu gradient updates. Interaction budget là bao nhiêu? Vì sao?

### Bài 7 — Terminated và truncated

Một episode dừng vì time limit của wrapper, không phải terminal state của MDP. Trong evaluation, episode có kết thúc không? Khi training value target, có nhất thiết tắt bootstrap không?

### Bài 8 — Confidence interval

Bạn gộp 10 episodes của mỗi training run từ 5 runs thành 50 số độc lập rồi bootstrap. Vì sao cách này có thể đánh giá thấp uncertainty? Nêu cách tốt hơn.

### Bài 9 — Fixed budget và AUC

Thuật toán A tốt ở 100k steps nhưng plateau; thuật toán B khởi đầu chậm nhưng vượt A ở 1M steps. Vì sao cần báo cả fixed-budget scores và learning-curve AUC?

### Lời giải tự đối chiếu

**Bài 1.** 100 episodes chỉ đo biến thiên của một policy đã train. Nó không đo được thay đổi do initialization, exploration history, replay sampling và optimization ở các lần huấn luyện độc lập. Cần nhiều training seeds.

**Bài 2.** \(8\times12.500=100.000\) transitions.

**Bài 3.** Undiscounted return \(=1+2-1+3=5\). Discounted return \(=1+0.9(2)+0.9^2(-1)+0.9^3(3)=1+1.8-0.81+2.187=4.177\).

**Bài 4.** \(SE=8/\sqrt{16}=2\).

**Bài 5.** Cùng scenario seeds giúp kiểm soát một phần độ khó của initial conditions hoặc environment randomness. Tính differences theo từng scenario loại bớt biến thiên chung, nếu pairing thực sự có ý nghĩa.

**Bài 6.** Interaction budget là 500.000 transitions. Replay sampling và gradient updates tái sử dụng dữ liệu đã thu thập, không tạo thêm environment interactions.

**Bài 7.** Có. Truncation kết thúc episode evaluation hiện tại. Khi training, có thể vẫn bootstrap từ final observation nếu time limit là giới hạn bên ngoài chứ không phải terminal state; cần theo semantics của environment.

**Bài 8.** Episodes trong cùng run chia sẻ một policy nên không độc lập ở cấp training. Gộp tất cả làm tăng giả tạo sample size. Tính mean mỗi run rồi bootstrap run-level means, hoặc dùng hierarchical bootstrap resample runs và episodes theo tầng.

**Bài 9.** Fixed-budget scores cho biết thuật toán nào tốt tại các mốc ngân sách ứng dụng quan tâm. AUC tóm tắt hiệu năng trên toàn khoảng ngân sách, phản ánh cả tốc độ học và plateau. Hai chỉ số bổ sung nhau và phải dùng cùng budget range.

## 23. Checklist đánh giá DRL

- [ ] Tách training seeds khỏi evaluation episode/scenario seeds.
- [ ] Chạy nhiều training runs độc lập.
- [ ] Chạy nhiều evaluation episodes cho từng trained policy.
- [ ] Tách training, validation và test scenarios.
- [ ] Khóa danh sách test seeds trước khi đánh giá cuối.
- [ ] Ghi rõ policy evaluation là deterministic hay stochastic.
- [ ] Định nghĩa episode return và success criteria trước.
- [ ] Ghi episode length, terminated và truncated.
- [ ] Xác định interaction budget theo transitions.
- [ ] Quy đổi vectorized steps thành tổng transitions.
- [ ] Báo frame skip/action repeat nếu có.
- [ ] Tách environment interactions khỏi gradient updates và replay samples.
- [ ] Đánh giá ở fixed interaction budgets.
- [ ] Vẽ learning curves và ghi rõ error bands.
- [ ] Tính AUC trên cùng budget range nếu sử dụng.
- [ ] Báo mean, median, dispersion và confidence intervals.
- [ ] Tôn trọng cấu trúc training run khi bootstrap.
- [ ] Dùng paired scenarios chỉ khi pairing hợp lệ.
- [ ] Báo success rate và lower-tail/subgroup performance.
- [ ] Đo wall-clock, hardware, memory và evaluation overhead.
- [ ] Dùng validation để chọn checkpoint; test chỉ đánh giá cuối.
- [ ] Lưu seed lists, configs, checkpoints và environment versions.
- [ ] Không chỉ chọn hoặc báo training seed tốt nhất.

**Ghi nhớ:** Đánh giá DRL phải đo cả biến thiên giữa các lần huấn luyện và biến thiên giữa các episode của một policy. Training seeds tạo các policy độc lập; evaluation seeds tạo scenarios kiểm tra; interaction budget giới hạn số transitions agent được thu thập. Hãy khóa test scenarios, dùng nhiều seeds và episodes, báo mean cùng độ bất định, so sánh ở fixed budgets và trình bày learning curves. Phân biệt transitions với gradient updates, deterministic với stochastic evaluation, terminated với truncated. Một kết luận đáng tin cậy cần trả lời **policy tốt đến đâu, ổn định qua các lần train không, học nhanh thế nào và đạt kết quả đó với bao nhiêu tương tác cùng chi phí**.
