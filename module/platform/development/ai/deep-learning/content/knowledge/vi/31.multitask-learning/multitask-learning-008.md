# So sánh một mô hình đa nhiệm với nhiều mô hình chuyên biệt

Trong nhiều hệ thống học sâu, một tập dữ liệu có thể cần giải quyết nhiều nhiệm vụ liên quan. Ví dụ, một hệ thống thị giác có thể vừa phân loại ảnh, vừa phát hiện đối tượng, vừa ước lượng độ sâu; một hệ thống công nghiệp có thể dự đoán trạng thái máy, mức tiêu thụ năng lượng và thời điểm bảo trì. Có hai cách tổ chức phổ biến: huấn luyện **một mô hình đa nhiệm (multi-task model)** dùng chung một phần tham số cho nhiều nhiệm vụ, hoặc huấn luyện **nhiều mô hình chuyên biệt (specialist models)**, mỗi mô hình tối ưu cho một nhiệm vụ.

Mô hình đa nhiệm có thể tiết kiệm tham số, chia sẻ biểu diễn và tận dụng tín hiệu bổ trợ giữa các nhiệm vụ. Tuy nhiên, các nhiệm vụ có thể cạnh tranh gradient, khác thang đo loss hoặc cần đặc trưng khác nhau. Khi đó, chia sẻ quá nhiều gây **negative transfer**: một nhiệm vụ được cải thiện nhưng nhiệm vụ khác suy giảm. Các mô hình chuyên biệt tốn tài nguyên hơn, nhưng có thể tối ưu kiến trúc, dữ liệu, lịch huấn luyện và vòng đời triển khai riêng cho từng nhiệm vụ.

Không có lựa chọn luôn tốt hơn. Quyết định cần dựa trên mức độ liên quan giữa nhiệm vụ, lượng dữ liệu, mục tiêu chất lượng, ngân sách tính toán, độ trễ, khả năng bảo trì và mức độ chấp nhận đánh đổi giữa các nhiệm vụ. Bài học này xây dựng khung so sánh bằng lý thuyết, ví dụ PyTorch và protocol thí nghiệm.

Bài học thuộc chương **Học đa nhiệm** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc quyết định:** Chỉ chia sẻ những biểu diễn có ích cho nhiều nhiệm vụ. Đánh giá từng nhiệm vụ riêng, đo chi phí toàn hệ thống và kiểm tra negative transfer trước khi kết luận một mô hình đa nhiệm tốt hơn nhiều mô hình chuyên biệt.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa multi-task learning (MTL), task-specific head và shared representation.
2. Phân biệt hard parameter sharing, soft parameter sharing và các kiến trúc chia sẻ một phần.
3. Giải thích khi nào các nhiệm vụ có thể bổ trợ hoặc cạnh tranh nhau.
4. Viết objective tổng hợp từ nhiều task losses.
5. Nhận diện loss-scale imbalance, gradient conflict và negative transfer.
6. Xử lý batch có nhãn thiếu cho một số nhiệm vụ.
7. So sánh static weighting, uncertainty weighting, GradNorm và gradient surgery.
8. Chọn shared backbone, task-specific layers, adapters hoặc mixture-of-experts.
9. So sánh chi phí tham số, FLOPs, memory, latency và vận hành.
10. Thiết kế baseline nhiều specialist có ngân sách công bằng.
11. Đánh giá chất lượng, calibration và robustness theo từng nhiệm vụ.
12. Xây dựng một multi-head model và training loop PyTorch.
13. Xác định Pareto trade-off giữa các nhiệm vụ.
14. Thiết kế ablation và protocol tránh data leakage.

## 2. Bài toán học đa nhiệm

Giả sử có K nhiệm vụ:

\[
\mathcal T=\{T_1,T_2,\ldots,T_K\}.
\]

Mỗi nhiệm vụ có dữ liệu, nhãn và loss riêng. Ví dụ:

- \(T_1\): phân loại ảnh;
- \(T_2\): dự đoán giá trị liên tục;
- \(T_3\): phân đoạn pixel;
- \(T_4\): dự đoán chuỗi thời gian.

Một mô hình đa nhiệm thường có encoder/shared backbone tạo biểu diễn:

\[
h=f_{\theta_s}(x),
\]

sau đó task head thứ k tạo dự đoán:

\[
\hat y_k=g_{\theta_k}(h).
\]

Tham số \(\theta_s\) được dùng chung; \(\theta_k\) dành riêng cho nhiệm vụ k.

### 2.1. Objective đa nhiệm

Mỗi nhiệm vụ có loss:

\[
\mathcal L_k(\theta_s,\theta_k).
\]

Objective tổng quát:

\[
\boxed{
\mathcal L_{\mathrm{MTL}}
=
\sum_{k=1}^{K}\lambda_k\mathcal L_k
}
\]

với \(\lambda_k\ge0\) là trọng số nhiệm vụ. Huấn luyện tối thiểu hóa objective tổng hợp này để cập nhật shared parameters và các task heads.

### 2.2. Nhiều mô hình chuyên biệt

Với specialist model cho từng nhiệm vụ:

\[
\hat y_k=g_{\psi_k}(f_{\omega_k}(x)).
\]

Mỗi mô hình có backbone, head, optimizer state và checkpoint riêng. Objective là:

\[
\min_{\omega_k,\psi_k}\mathcal L_k(\omega_k,\psi_k)
\]

cho từng k, không có gradient trực tiếp từ nhiệm vụ khác đi vào mô hình này.

### 2.3. Khác biệt cốt lõi

MTL buộc các nhiệm vụ chia sẻ một phần năng lực biểu diễn. Specialist cho phép từng nhiệm vụ học biểu diễn riêng. Sự chia sẻ có thể tạo regularization và tiết kiệm tài nguyên, nhưng cũng tạo phụ thuộc giữa các mục tiêu.

## 3. Một ví dụ trực quan

Giả sử đầu vào là ảnh từ camera nhà máy và cần ba đầu ra:

1. Phân loại ảnh có lỗi hay không;
2. Phân đoạn vùng lỗi;
3. Ước lượng mức độ nghiêm trọng.

Các nhiệm vụ có liên quan: cả ba đều cần phát hiện đặc trưng bất thường. Một encoder CNN có thể học texture, biên và hình dạng dùng chung; ba head chuyên biệt tạo class logits, mask và score.

Tuy nhiên, phân loại có thể cần thông tin toàn ảnh, segmentation cần chi tiết không gian, còn severity regression có thể cần kết hợp vùng lỗi với metadata. Chia sẻ toàn bộ tầng có thể không đủ linh hoạt. Một thiết kế hợp lý có thể dùng encoder chung, decoder riêng cho segmentation, pooling head cho classification và fusion head cho regression.

Nếu một task specialist được cải thiện nhưng hai task còn lại giảm, cần xem lại cách chia sẻ, loss weights và độ liên quan thực tế của các nhiệm vụ.

## 4. Nhiều mô hình chuyên biệt: điểm mạnh và giới hạn

### 4.1. Tối ưu độc lập

Mỗi specialist có thể dùng:

- Kiến trúc riêng;
- Input preprocessing riêng;
- Loss và metric riêng;
- Batch size và optimizer riêng;
- Augmentation riêng;
- Learning rate schedule riêng;
- Checkpoint và lịch cập nhật riêng.

Điều này hữu ích khi các nhiệm vụ khác nhau đáng kể, ví dụ nhận dạng ảnh và dự báo chuỗi thời gian cần inductive bias khác nhau.

### 4.2. Không có gradient conflict xuyên nhiệm vụ

Vì mỗi mô hình tối ưu một objective riêng, gradient của task A không trực tiếp làm giảm hiệu năng task B. Specialist vẫn có thể overfit hoặc tối ưu sai, nhưng không gặp xung đột do shared parameters giữa các task.

### 4.3. Dễ thay đổi và triển khai riêng

Có thể cập nhật một specialist mà không cần huấn luyện lại các mô hình khác. Một task có thể chạy trên phần cứng khác, có quantization khác hoặc có SLA riêng.

### 4.4. Chi phí

Nếu mỗi mô hình có backbone tương tự, tổng tham số, bộ nhớ checkpoint và chi phí huấn luyện có thể lớn. Khi một request cần nhiều task outputs, hệ thống phải chạy nhiều backbone; độ trễ và throughput có thể kém hơn một backbone dùng chung.

### 4.5. Hạn chế về chia sẻ dữ liệu

Các specialist không trực tiếp tận dụng gradient bổ trợ từ nhãn task khác. Một task ít dữ liệu có thể không đủ mẫu để học representation tốt, dù task khác có nhiều dữ liệu liên quan.

## 5. Một mô hình đa nhiệm: hard parameter sharing

### 5.1. Cấu trúc

Hard sharing dùng chung một backbone và có các head riêng:

\[
h=f_{\theta_s}(x),\qquad
\hat y_k=g_{\theta_k}(h).
\]

Shared parameters nhận tổng gradient từ các task losses:

\[
\nabla_{\theta_s}\mathcal L_{\mathrm{MTL}}
=
\sum_k\lambda_k\nabla_{\theta_s}\mathcal L_k.
\]

Task head k chỉ nhận gradient từ loss tương ứng của nó, trừ khi kiến trúc có kết nối chéo.

### 5.2. Ưu điểm

- Chia sẻ low-level hoặc mid-level features;
- Giảm số backbone cần lưu và chạy;
- Có thể regularize task ít dữ liệu bằng tín hiệu task liên quan;
- Một lần forward backbone có thể tạo nhiều outputs;
- Có thể tạo representation chung hữu ích cho downstream tasks.

### 5.3. Rủi ro

- Nhiệm vụ cạnh tranh trong shared layers;
- Task có loss hoặc gradient lớn chi phối cập nhật;
- Một task có thể cần đặc trưng bị task khác loại bỏ;
- Shared backbone trở thành bottleneck;
- Thay đổi task set có thể ảnh hưởng mọi nhiệm vụ.

### 5.4. Chia sẻ toàn bộ hay một phần?

Không bắt buộc mọi tầng đều dùng chung. Có thể chia sẻ stem và các tầng đầu, sau đó tách branch. Các tầng gần output thường đặc thù task hơn, nhất là khi output structures khác nhau.

## 6. Soft parameter sharing

### 6.1. Ý tưởng

Soft sharing giữ một mạng riêng cho từng task nhưng khuyến khích các tham số hoặc biểu diễn gần nhau:

\[
\mathcal L=
\sum_k\mathcal L_k(\theta_k)
+
\lambda\sum_{i<j}\|\theta_i-\theta_j\|_2^2.
\]

Mỗi task có thể điều chỉnh riêng, nhưng regularization tạo áp lực chia sẻ kiến thức.

### 6.2. Ưu điểm

- Giữ tính linh hoạt của specialist;
- Có thể giảm khác biệt giữa các task liên quan;
- Giảm gradient interference trực tiếp trong một shared trunk;
- Cho phép một số tầng hoặc tham số khác nhau theo task.

### 6.3. Hạn chế

- Lưu nhiều bộ tham số;
- Tốn compute vì mỗi task chạy network riêng;
- Chọn layer/regularization để chia sẻ không đơn giản;
- Regularization quá mạnh lại tạo negative transfer; quá yếu thì gần như specialist độc lập.

### 6.4. Parameter distance không phải cách chia sẻ duy nhất

Có thể regularize outputs, feature maps, attention maps hoặc prediction consistency thay vì ép toàn bộ weights gần nhau. Chọn đối tượng regularization theo cấu trúc nhiệm vụ.

## 7. Các kiến trúc chia sẻ một phần

| Kiến trúc | Cách tổ chức | Khi hữu ích |
|---|---|---|
| Shared stem + task branches | Chia sẻ tầng đầu, tách nhánh sau | Có low-level features chung nhưng high-level semantics khác |
| Cross-stitch network | Học cách trộn activation giữa các task streams | Mức độ chia sẻ cần được học |
| Sluice network | Học chia sẻ theo subspace/layer | Task relation phức tạp |
| Task-specific adapters | Backbone chung, adapter riêng | Cần thích nghi nhẹ cho từng task |
| Mixture-of-experts (MoE) | Router chọn expert theo input/task | Nhiệm vụ cần năng lực chuyên biệt nhưng có thể chia sẻ expert |
| Attention-based feature routing | Task attention chọn feature phù hợp | Mỗi task dùng các vùng/scale khác nhau |
| Shared encoder + decoders | Encoder chung, decoder riêng | Nhiều output structure từ cùng input |

Không có kiến trúc phức tạp nào tự động tốt hơn hard sharing. Hãy bắt đầu bằng baseline dễ kiểm tra, sau đó dùng ablation để xác định nơi cần tách hoặc chia sẻ.

## 8. Khi nào các nhiệm vụ liên quan?

### 8.1. Quan hệ ngữ nghĩa

Hai task có thể liên quan vì chúng phụ thuộc vào cùng yếu tố tiềm ẩn. Ví dụ, nhận dạng vật thể và segmentation đều cần hiểu hình dạng và vị trí; dự đoán nhiệt độ và mức tiêu thụ năng lượng có thể cùng phụ thuộc trạng thái máy.

### 8.2. Quan hệ thống kê

Có thể đo tương quan giữa targets, similarity giữa gradients, similarity giữa embeddings hoặc mức cải thiện khi thêm task phụ. Tương quan target cao không chứng minh hai task cần cùng representation; tương quan có thể do confounder hoặc dataset bias.

### 8.3. Quan hệ theo tầng

Các task có thể chia sẻ low-level features nhưng khác high-level decision boundaries. Ví dụ, nhiều task thị giác dùng chung edge/texture, nhưng object classification và optical flow cần tầng sâu khác nhau.

### 8.4. Task phụ và auxiliary learning

Một task phụ có thể giúp backbone học feature hữu ích ngay cả khi output phụ không được triển khai. Tuy nhiên, auxiliary task chỉ nên giữ nếu có cải thiện tổng quát hóa ổn định trên validation/test và không tạo chi phí không cần thiết.

## 9. Positive transfer và negative transfer

### 9.1. Positive transfer

Positive transfer xảy ra khi học đồng thời task A và B giúp một hoặc cả hai task tốt hơn so với baseline độc lập tương ứng, trong điều kiện so sánh công bằng.

Một task có nhiều dữ liệu có thể giúp task ít dữ liệu học feature chung. Auxiliary task có thể cung cấp regularization hoặc tín hiệu giám sát bổ sung.

### 9.2. Negative transfer

Negative transfer xảy ra khi việc chia sẻ làm một task kém đi so với baseline phù hợp. Ví dụ, thêm segmentation task làm classification accuracy giảm; hoặc thêm task regression khiến backbone không còn giữ feature cần cho detection.

### 9.3. Nguyên nhân

- Task không liên quan hoặc có mục tiêu đối nghịch;
- Label ontology hoặc data preprocessing không nhất quán;
- Loss scales khác nhau;
- Gradient directions xung đột;
- Shared capacity quá nhỏ;
- Task sampling mất cân bằng;
- Một task noisy hoặc có label quality thấp;
- Task-specific normalization không phù hợp.

### 9.4. Không chỉ nhìn average score

Nếu average metric tăng nhưng một task quan trọng giảm mạnh, MTL có thể không phù hợp. Báo từng task và xác định trước mức suy giảm tối đa được chấp nhận.

## 10. Cân bằng loss giữa các nhiệm vụ

### 10.1. Vì sao loss scales khác nhau?

Classification cross-entropy, regression MSE và segmentation loss có scale khác nhau. MSE phụ thuộc đơn vị target; segmentation loss có thể sum/mean theo pixel; detection có nhiều positive/negative anchors. Nếu cộng trực tiếp, task có trị số lớn có thể chi phối objective.

### 10.2. Static weighting

\[
\mathcal L_{\mathrm{MTL}}=\sum_k\lambda_k\mathcal L_k.
\]

Chọn \(\lambda_k\) bằng validation hoặc dựa trên scale/độ quan trọng của task. Đây là baseline cần có vì dễ diễn giải và tái lập.

### 10.3. Chuẩn hóa target và loss

Với regression, chuẩn hóa target bằng mean/std tính trên train split có thể giúp MSE có scale dễ so sánh. Với segmentation/classification, chọn reduction nhất quán và tính loss theo valid labels/pixels.

Chuẩn hóa loss không thay thế việc xác định task importance. Một task có thể quan trọng hơn vì yêu cầu sản phẩm, không phải vì loss lớn hơn.

### 10.4. Không cộng loss không cùng ý nghĩa một cách máy móc

Ví dụ, CE mean trên samples và pixel-wise BCE sum trên toàn ảnh có scale khác nhau theo batch và resolution. Cần ghi rõ reduction, mask và số lượng phần tử hợp lệ.

## 11. Dynamic task weighting

### 11.1. Uncertainty weighting

Một cách học trọng số là dùng tham số uncertainty theo task. Với regression Gaussian, dạng đơn giản:

\[
\mathcal L_k^{\mathrm{weighted}}
=
\frac{1}{2\sigma_k^2}\mathcal L_k
+\log\sigma_k.
\]

Mô hình học \(\sigma_k\), qua đó điều chỉnh mức đóng góp của task. Với classification, công thức có dạng xấp xỉ phụ thuộc likelihood và cách parameterize; không nên áp dụng nguyên công thức regression mà không điều chỉnh.

Uncertainty weighting không biết task nào quan trọng về mặt sản phẩm; nó điều chỉnh theo objective/model uncertainty, không thay thế business priorities.

### 11.2. GradNorm

GradNorm điều chỉnh task weights để cân bằng gradient magnitudes trên shared parameters. Ý tưởng:

\[
G_k=\|\nabla_{\theta_s}(w_k\mathcal L_k)\|_2.
\]

So sánh \(G_k\) với gradient target được xác định từ tốc độ học tương đối của task. Task học chậm có thể được tăng trọng số tương đối; task học nhanh có thể được giảm.

GradNorm cần chọn shared layer dùng để đo gradient và hyperparameter điều khiển mức cân bằng.

### 11.3. Dynamic Weight Average

DWA điều chỉnh task weights theo tỷ lệ tốc độ giảm loss trong một số epoch gần đây. Task có loss giảm chậm có thể được tăng trọng số. Phương pháp đơn giản nhưng nhạy với nhiễu loss và schedule.

### 11.4. So sánh

| Phương pháp | Tín hiệu dùng để cân bằng | Điểm cần lưu ý |
|---|---|---|
| Static weights | Chọn thủ công/validation | Đơn giản, dễ tái lập |
| Uncertainty weighting | Học tham số uncertainty | Phụ thuộc likelihood và parameterization |
| GradNorm | Gradient magnitude và relative training rate | Cần đo gradient shared layer |
| DWA | Tốc độ giảm loss | Có thể phản ứng với nhiễu |
| Task sampling weights | Tần suất lấy batch task | Không đồng nhất với loss weighting |

Trước khi dùng dynamic weighting, cần kiểm tra data pipeline và loss reduction. Nếu loss được tính sai, thuật toán cân bằng chỉ che lỗi.

## 12. Gradient conflict giữa các nhiệm vụ

### 12.1. Gradient cosine similarity

Với gradient của hai task trên shared parameters:

\[
g_i=\nabla_{\theta_s}\mathcal L_i,\qquad
g_j=\nabla_{\theta_s}\mathcal L_j.
\]

Cosine similarity:

\[
\cos(g_i,g_j)=
\frac{g_i^\top g_j}{\|g_i\|_2\|g_j\|_2}.
\]

- Dương: hai gradient có xu hướng cùng hướng;
- Gần 0: ít liên hệ tuyến tính;
- Âm: có xung đột theo góc nhìn cập nhật cục bộ.

Gradient cosine thay đổi theo batch, epoch và layer; một giá trị âm không tự động chứng minh task nên tách.

### 12.2. Gradient cancellation

Nếu hai gradient có hướng đối nghịch và độ lớn gần nhau, tổng gradient có thể nhỏ. Một task có thể bị đình trệ dù từng loss riêng còn cao.

### 12.3. PCGrad

PCGrad chiếu gradient của task i khỏi thành phần gây xung đột với gradient task j khi tích vô hướng âm:

\[
g_i\leftarrow
g_i-
\frac{g_i^\top g_j}{\|g_j\|_2^2}g_j
\quad\text{nếu }g_i^\top g_j<0.
\]

Sau đó tổng hợp các gradient đã điều chỉnh. PCGrad giảm một số xung đột cục bộ nhưng không bảo đảm mọi task cùng cải thiện; kết quả phụ thuộc thứ tự chiếu và task sampling.

### 12.4. Các phương pháp multi-objective khác

- **MGDA:** tìm tổ hợp gradient nhằm giảm norm của tổ hợp trong convex hull;
- **CAGrad:** cân bằng average objective với worst-case local improvement;
- **Nash-MTL:** dùng góc nhìn cân bằng trò chơi giữa các task;
- **GradVac:** điều chỉnh tương quan gradient theo mục tiêu;
- **Task routing/MoE:** giảm chia sẻ khi gradient conflict phản ánh task-specific features.

Các phương pháp này tăng độ phức tạp. Chỉ thêm khi đã có bằng chứng conflict và baseline static weighting không đủ.

## 13. Capacity và mức độ chia sẻ

### 13.1. Shared backbone quá nhỏ

Nếu nhiều task cùng dùng một encoder nhỏ, nó có thể không đủ capacity để giữ tất cả thông tin. Mở rộng backbone có thể cải thiện nhưng làm giảm lợi ích về tham số/compute.

### 13.2. Shared backbone quá lớn

Backbone lớn có thể giảm bottleneck nhưng tăng memory và latency. Nhiều task-specific branches có thể khiến tổng model gần bằng hoặc vượt các specialist models.

### 13.3. Chia sẻ theo tầng

Một cách thiết kế là:

- Tầng đầu: low-level features chung;
- Tầng giữa: chia sẻ có điều kiện hoặc adapter;
- Tầng cuối: branch/head riêng.

Có thể dùng ablation theo điểm tách để tìm trade-off.

### 13.4. Mixture-of-experts

Router chọn expert cho mỗi input/task. MoE cho phép năng lực chuyên biệt mà không cần mọi sample đi qua mọi expert. Tuy nhiên, routing imbalance, expert collapse, communication cost và serving complexity là các vấn đề cần theo dõi.

## 14. Task-specific normalization và adapters

### 14.1. BatchNorm

Nếu mỗi task/domain có batch statistics khác nhau, shared BatchNorm running statistics có thể gây lệch. Có thể dùng domain/task-specific BatchNorm hoặc GroupNorm/LayerNorm tùy kiến trúc.

### 14.2. Adapters

Adapter là module nhỏ chèn vào backbone chung, riêng cho từng task. Cách này giảm tham số so với full specialist, đồng thời cho phép điều chỉnh biểu diễn theo task.

### 14.3. LoRA và parameter-efficient adaptation

Với linear/attention layers, LoRA thêm low-rank updates cho từng task. Backbone có thể được đóng băng; task-specific low-rank matrices được lưu riêng. Điều này phù hợp khi nhiều task cần dùng một pretrained model nhưng chỉ cần điều chỉnh nhẹ.

### 14.4. Lựa chọn normalization

Không nên giả định shared normalization luôn tốt. Đo per-task activation statistics và validation performance theo từng domain/task.

## 15. Dữ liệu đa nhiệm và nhãn thiếu

### 15.1. Không phải mọi sample đều có mọi nhãn

Trong dữ liệu thực, một ảnh có thể có class label nhưng không có segmentation mask; một thiết bị có sensor reading nhưng thiếu maintenance label. MTL có thể tận dụng các sample này bằng loss mask theo task.

### 15.2. Masked task loss

Với task k, đặt \(m_{ik}=1\) nếu sample i có nhãn hợp lệ:

\[
\mathcal L_k=
\frac{\sum_i m_{ik}\ell_k(\hat y_{ik},y_{ik})}
{\sum_i m_{ik}+\epsilon}.
\]

Chỉ các nhãn hợp lệ đóng góp vào loss. Không thay nhãn thiếu bằng class 0 hoặc target regression 0 vì mô hình sẽ học chúng như nhãn thật.

### 15.3. Missingness mechanism

Nếu nhãn thiếu ngẫu nhiên, masked loss có thể cho ước lượng phù hợp dưới một số giả định. Nếu nhãn chỉ được gán cho các trường hợp khó hoặc nghi ngờ, missingness phụ thuộc dữ liệu/nhãn và có thể gây selection bias.

### 15.4. Task sampling

Có thể lấy batch từ dataset/task riêng rồi cập nhật shared backbone, hoặc tạo batch hợp nhất. Cách lấy mẫu quyết định task nào xuất hiện thường xuyên; cần phân biệt sampling frequency với loss weight.

### 15.5. Label ontology

Các task phải có định nghĩa target nhất quán. Ví dụ, segmentation class “lỗi” có thể không trùng với classification class “sản phẩm lỗi” nếu classification tính cả lỗi ẩn. Sai lệch ontology khiến shared training học mâu thuẫn.

## 16. Một mô hình đa nhiệm hay nhiều specialist: so sánh trực tiếp

| Tiêu chí | Một mô hình đa nhiệm | Nhiều mô hình chuyên biệt |
|---|---|---|
| Tham số | Có thể thấp hơn nhờ shared backbone | Thường tăng theo số task |
| Compute khi cần mọi task | Có thể dùng chung backbone một lần | Thường chạy nhiều backbone |
| Chất lượng từng task | Có thể hưởng positive transfer hoặc bị negative transfer | Tối ưu độc lập cho task |
| Dữ liệu ít cho một task | Có thể tận dụng representation từ task khác | Dễ thiếu dữ liệu để học tốt |
| Task rất khác nhau | Chia sẻ có thể gây interference | Dễ chọn kiến trúc riêng |
| Khả năng cập nhật một task | Có thể ảnh hưởng task khác | Cập nhật độc lập |
| Debugging | Cần theo dõi tương tác task | Ranh giới lỗi rõ hơn |
| Serving | Một artifact, nhiều outputs; có thể chạy một backbone | Nhiều artifact và endpoint |
| Độ trễ một task | Có thể phải chạy shared backbone và head | Có thể dùng specialist nhỏ/nhanh riêng |
| Quyền riêng tư/data governance | Một model có thể trộn dữ liệu nhiều task | Có thể tách dữ liệu và model |
| Versioning | Cần tương thích giữa nhiều heads | Version từng task độc lập |
| Failure isolation | Lỗi shared backbone ảnh hưởng nhiều task | Lỗi thường giới hạn trong một specialist |

Bảng này mô tả xu hướng. Một MTL có backbone lớn, nhiều decoder hoặc routing phức tạp có thể không tiết kiệm tham số. Một specialist có thể dùng backbone nhỏ hơn hoặc chỉ chạy khi cần.

## 17. Ước lượng tham số và compute

### 17.1. Parameter count

Giả sử K specialist dùng cùng backbone có P_b tham số và head k có P_k tham số:

\[
P_{\mathrm{specialists}}
=
K P_b+\sum_{k=1}^{K}P_k.
\]

Một hard-sharing model có:

\[
P_{\mathrm{MTL}}
=
P_b+\sum_{k=1}^{K}P_k.
\]

Nếu backbone giống nhau, số tham số tiết kiệm lý thuyết là:

\[
(K-1)P_b.
\]

Đây là ước lượng kiến trúc, chưa tính optimizer states, EMA weights, adapters, task-specific buffers và các thành phần triển khai.

### 17.2. Compute khi chạy một task

Nếu request chỉ cần task k, MTL có thể chạy shared backbone và một head. Specialist cũng chỉ chạy model k. Specialist có thể nhỏ hơn và được tối ưu riêng, nên latency chưa chắc MTL thấp hơn.

### 17.3. Compute khi chạy mọi task

Nếu tất cả task cần cùng một input, MTL có thể tính backbone một lần rồi chạy heads. Với specialists, backbone có thể bị lặp K lần. Tuy nhiên, batching, parallel inference và phần cứng khác nhau có thể thay đổi kết quả.

### 17.4. Training cost

MTL thường cần một training loop điều phối nhiều task, loss và batch sources. Specialist có thể huấn luyện độc lập/parallel nhưng tổng số backbone updates và data passes có thể lớn. So sánh phải báo GPU-hours hoặc FLOPs, không chỉ số epoch.

### 17.5. Memory

MTL lưu một shared backbone và heads, nhưng activation graph có thể giữ nhiều nhánh trong một step. Specialist có thể huấn luyện lần lượt để giảm peak memory, dù tổng storage cao hơn. Đo peak memory thực tế.

## 18. Pareto trade-off giữa các nhiệm vụ

MTL là bài toán multi-objective. Một nghiệm có thể tốt hơn task A nhưng kém task B. Không phải mọi trade-off đều có thể quy về một scalar score có ý nghĩa.

### 18.1. Pareto dominance

Một cấu hình a Pareto-dominates b nếu a không tệ hơn b trên mọi task và tốt hơn ít nhất một task. Các nghiệm không bị nghiệm khác dominate tạo thành Pareto frontier.

### 18.2. Weighted sum

Tối ưu \(\sum_k\lambda_kL_k\) chọn một điểm trên trade-off surface tùy weights. Thay weights có thể đổi nghiệm; nếu frontier không lồi, weighted sum không tìm được mọi Pareto-optimal solutions.

### 18.3. Product priorities

Nếu task A có SLA/quality requirement bắt buộc, hãy dùng constraint hoặc threshold thay vì chỉ average score. Ví dụ, tối ưu task B nhưng yêu cầu recall task A không thấp hơn một ngưỡng.

### 18.4. Báo cáo Pareto

Báo metric từng task, aggregate theo quy tắc đã định và các điểm trade-off. Không chỉ báo một con số trung bình nếu nó che một task suy giảm.

## 19. Đánh giá công bằng: MTL so với specialists

### 19.1. Cùng dữ liệu và split

Dùng cùng train/validation/test split theo entity/time/source. Nếu một task có label set riêng, giữ nguyên protocol cho cả MTL và specialist.

### 19.2. Cùng thông tin được phép

Không để MTL dùng target labels hoặc metadata mà specialist không được phép dùng. Ghi rõ task nào có nhãn trên sample nào.

### 19.3. Baseline specialist đúng nghĩa

Huấn luyện một model độc lập cho mỗi task với tuning hợp lý. Không dùng một specialist baseline quá yếu để làm MTL có vẻ tốt hơn.

### 19.4. So sánh nhiều ngân sách

Nên báo ít nhất hai góc nhìn:

- **Quality-matched:** mỗi phương pháp được tune để đạt chất lượng tốt nhất trong budget hợp lý;
- **Compute/parameter-matched:** so sánh ở cùng ngân sách tham số hoặc compute để đo hiệu quả tài nguyên.

### 19.5. Nhiều seeds

MTL có thể nhạy với task sampling, initialization và loss weights. Chạy nhiều seeds và báo mean/std hoặc confidence intervals.

## 20. Metrics theo từng nhiệm vụ

Mỗi task cần metric phù hợp:

| Loại task | Metrics ví dụ | Phân tích bổ sung |
|---|---|---|
| Classification | Accuracy, macro-F1, AUROC, AUPRC | Per-class recall, calibration |
| Regression | MAE, RMSE, R² | Residuals, error theo range |
| Segmentation | mIoU, Dice | Per-class IoU, boundary F-score |
| Detection | mAP, AP50/AP75 | AP theo kích thước/class |
| Forecasting | MAE, RMSE, MASE, sMAPE | Horizon-wise error, interval coverage |
| Representation | Retrieval score, linear probe | Robustness, embedding geometry |

Không gộp trực tiếp metrics có hướng/scale khác nhau. Nếu cần aggregate, chuẩn hóa theo baseline hoặc dùng utility function đã được xác định trước.

### 20.1. Relative improvement

Với metric càng cao càng tốt:

\[
\Delta_k=\frac{M_k^{MTL}-M_k^{STL}}{|M_k^{STL}|+\epsilon}.
\]

Với metric càng thấp càng tốt, đảo chiều:

\[
\Delta_k=\frac{M_k^{STL}-M_k^{MTL}}{|M_k^{STL}|+\epsilon}.
\]

Dương nghĩa là MTL tốt hơn specialist theo quy ước này. Khi baseline gần zero hoặc metric không có ratio interpretation, dùng absolute difference thay vì relative score.

### 20.2. Calibration và uncertainty

Nếu model tạo xác suất, đo ECE, Brier score và NLL theo từng task/domain. Một shared representation có thể cải thiện accuracy nhưng làm confidence miscalibrated.

### 20.3. Robustness

Đánh giá từng task dưới noise, corruption, domain shift và subgroup slices. MTL có thể chia sẻ robustness benefit hoặc truyền lỗi giữa tasks.

## 21. PyTorch — xây dựng shared backbone và task heads

Ví dụ dùng vector input với một classification task và một regression task. Cùng pattern có thể mở rộng sang nhiều head có output shape khác nhau.

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F


class MultiTaskModel(nn.Module):
    def __init__(self, input_dim, num_classes, hidden_dim=256):
        super().__init__()

        self.shared = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )

        self.heads = nn.ModuleDict({
            "class": nn.Linear(hidden_dim, num_classes),
            "score": nn.Linear(hidden_dim, 1),
        })

    def forward(self, x):
        features = self.shared(x)
        return {
            name: head(features)
            for name, head in self.heads.items()
        }


model = MultiTaskModel(
    input_dim=64,
    num_classes=5,
    hidden_dim=128,
)
~~~

Với ảnh, thay MLP bằng CNN/ViT backbone. Với segmentation, head có thể là decoder giữ spatial resolution; với forecasting, head có thể dự đoán nhiều horizon; với graph tasks, shared encoder có thể là GNN.

## 22. PyTorch — loss cho batch có nhãn thiếu

Giả sử class label dùng -1 để biểu thị thiếu; regression target dùng NaN để biểu thị thiếu. Mỗi task loss được tính trên phần tử hợp lệ của task đó.

~~~python
def multitask_losses(outputs, labels):
    losses = {}

    class_targets = labels["class"]
    valid_class = class_targets >= 0
    if valid_class.any():
        losses["class"] = F.cross_entropy(
            outputs["class"][valid_class],
            class_targets[valid_class],
        )

    score_targets = labels["score"]
    valid_score = torch.isfinite(score_targets)
    if valid_score.any():
        predictions = outputs["score"].squeeze(-1)
        losses["score"] = F.mse_loss(
            predictions[valid_score],
            score_targets[valid_score],
        )

    return losses
~~~

Không tính loss cho task nếu batch không có nhãn hợp lệ của task đó. Trong pipeline thực tế, cần ghi số labels hợp lệ theo task; nếu một task thường xuyên vắng mặt, shared backbone có thể nhận gradient quá ít từ task đó.

### 22.1. Tổng hợp loss

~~~python
def combine_task_losses(losses, task_weights):
    active = [
        task_weights[name] * loss
        for name, loss in losses.items()
    ]
    if not active:
        return None
    return torch.stack(active).sum()
~~~

Task weights phải được định nghĩa cho mọi task có thể xuất hiện. Khi task vắng mặt trong batch, chỉ cộng các loss hiện có. Không tự động chia tổng loss cho số task đang hoạt động nếu điều đó làm thay đổi objective theo batch; nếu dùng cách chuẩn hóa đó, cần mô tả và đánh giá rõ.

## 23. PyTorch — training loop đa nhiệm

~~~python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = model.to(device)

task_weights = {
    "class": 1.0,
    "score": 0.5,
}

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)

for epoch in range(num_epochs):
    model.train()

    running = {
        "total": 0.0,
        "class": 0.0,
        "score": 0.0,
    }
    counts = {
        "total": 0,
        "class": 0,
        "score": 0,
    }

    for batch in train_loader:
        x = batch["x"].to(device)
        labels = {
            "class": batch["class"].to(device),
            "score": batch["score"].to(device),
        }

        outputs = model(x)
        losses = multitask_losses(outputs, labels)
        total_loss = combine_task_losses(losses, task_weights)

        if total_loss is None:
            continue

        optimizer.zero_grad(set_to_none=True)
        total_loss.backward()
        torch.nn.utils.clip_grad_norm_(
            model.parameters(), max_norm=5.0
        )
        optimizer.step()

        running["total"] += total_loss.detach().item()
        counts["total"] += 1

        for name, value in losses.items():
            running[name] += value.detach().item()
            counts[name] += 1

    epoch_metrics = {
        name: running[name] / max(counts[name], 1)
        for name in running
    }
    print(epoch, epoch_metrics)
~~~

Đây là skeleton minh họa. Trong pipeline thực tế, nên tích lũy loss theo số sample/valid labels thay vì trung bình các batch không đồng đều; log số mẫu hợp lệ và từng task loss riêng. Nếu một task có nhiều dataset hoặc sampling schedule riêng, training loop cần thể hiện rõ task batch selection.

## 24. Specialist baseline bằng PyTorch

Một specialist có cùng kiểu encoder và chỉ một head. Có thể dùng chung định nghĩa backbone nhưng khởi tạo và tối ưu model riêng cho mỗi task.

~~~python
class SpecialistModel(nn.Module):
    def __init__(self, input_dim, output_dim, hidden_dim=256):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )
        self.head = nn.Linear(hidden_dim, output_dim)

    def forward(self, x):
        return self.head(self.encoder(x))
~~~

Huấn luyện một specialist cho classification và một specialist cho regression bằng dataset/loss tương ứng. Khi so sánh, cần tune mỗi specialist với ngân sách hợp lý và cùng train/validation/test splits.

### 24.1. So sánh parameter count

~~~python
def count_parameters(model):
    return sum(
        parameter.numel()
        for parameter in model.parameters()
        if parameter.requires_grad
    )


print("MTL parameters:", count_parameters(model))
~~~

Tổng tham số của specialists là tổng count của từng model. Báo cả số tham số trainable và tổng số tham số; nếu dùng shared frozen pretrained backbone, hai con số này có thể khác đáng kể.

## 25. Theo dõi tương tác giữa các task

Trong training, log:

- Loss từng task;
- Metric validation từng task;
- Gradient norm trên shared backbone theo task;
- Gradient cosine similarity theo cặp task;
- Số sample/label hợp lệ mỗi task;
- Learning rate và task sampling frequency;
- Activation statistics theo task/domain;
- Thời gian forward/backward và peak memory.

Nếu task A giảm loss nhưng task B tăng validation error, cần xem gradient conflict, task weights, label noise và shared capacity. Không nên chỉ xem tổng loss.

### 25.1. Kiểm tra gradient cosine

Có thể tính gradient riêng cho từng task trên cùng batch để đo xung đột. Việc này tốn compute vì cần backward/retain graph riêng; dùng trên các batch diagnostic hoặc một số checkpoint thay vì mọi step.

### 25.2. Task ablation

Huấn luyện MTL với tất cả tasks, sau đó bỏ từng task khỏi objective. Nếu bỏ task k làm task j giảm rõ rệt, task k có thể cung cấp tín hiệu bổ trợ cho j. Nếu bỏ task k cải thiện j, task k có thể gây interference. Phải so sánh nhiều seeds và giữ compute/training budget hợp lý.

### 25.3. Head ablation

Giữ backbone và dữ liệu cố định, thay head/decoder để xác định vấn đề đến từ shared representation hay task head. Một head quá nhỏ có thể tạo impression rằng task sharing thất bại.

## 26. Deployment: một model hay nhiều service?

### 26.1. Một artifact đa nhiệm

Ưu điểm là một checkpoint backbone và nhiều heads. Khi một input cần mọi output, shared feature extraction có thể giảm compute. Tuy nhiên, versioning head và shared backbone cần đồng bộ.

### 26.2. Nhiều specialist endpoints

Có thể scale độc lập theo traffic và SLA. Một task hiếm không cần giữ toàn bộ MTL stack chạy thường trực. Nhược điểm là nhiều artifacts, dependencies và model-serving processes.

### 26.3. Shared backbone service

Một thiết kế trung gian là chạy shared encoder như service, sau đó các task heads được triển khai riêng. Cách này chia sẻ compute nhưng tăng network/serialization overhead và tạo điểm phụ thuộc chung.

### 26.4. Failure isolation

Nếu shared backbone lỗi hoặc thay đổi gây regression, nhiều task cùng bị ảnh hưởng. Specialist models có thể giới hạn phạm vi sự cố. Cần canary rollout và theo dõi metrics theo task.

### 26.5. Privacy và governance

MTL có thể trộn dữ liệu từ nhiều nguồn/task vào cùng weights. Nếu các task có quyền truy cập, retention hoặc governance khác nhau, cần xem xét khả năng tách model, kiểm soát training data và quy trình xóa/refresh. Tách specialist cũng không tự động giải quyết mọi rủi ro memorization, nhưng tạo ranh giới quản lý rõ hơn.

## 27. Quy trình chọn kiến trúc

Một quy trình thực tế:

1. Xác định các task, target labels, output structures và SLA;
2. Đo baseline specialist cho từng task;
3. Kiểm tra quan hệ task bằng dữ liệu, gradient hoặc ablation;
4. Xây hard-sharing baseline đơn giản;
5. Đo per-task positive/negative transfer;
6. Điều chỉnh loss scales và sampling;
7. Nếu conflict tồn tại, thử tách tầng, adapters, task-specific normalization hoặc gradient surgery;
8. Nếu task rất khác nhau, giữ specialist hoặc nhóm task thành nhiều MTL clusters;
9. So sánh quality, compute và operational cost;
10. Chốt kiến trúc bằng validation, đánh giá test một lần theo protocol.

### 27.1. Nhóm task thay vì ép tất cả vào một model

Nếu có nhiều task, có thể tạo các nhóm có liên quan: nhóm vision, nhóm audio, nhóm forecasting; hoặc nhóm task dùng chung low-level encoder. Đây là lựa chọn trung gian giữa một model cho mọi task và một model riêng cho từng task.

### 27.2. Khi nào ưu tiên MTL?

- Các task có input modality/representation chung;
- Có bằng chứng positive transfer;
- Cần nhiều outputs trên cùng input;
- Backbone là phần lớn chi phí;
- Muốn tận dụng task có nhiều nhãn cho task ít nhãn;
- Có thể chấp nhận coupling giữa task lifecycles.

### 27.3. Khi nào ưu tiên specialists?

- Task có kiến trúc hoặc input khác biệt lớn;
- Một task cần tối ưu cực sâu theo metric/SLA riêng;
- Có gradient conflict hoặc negative transfer kéo dài;
- Task cần update/version độc lập;
- Dữ liệu, quyền truy cập hoặc governance cần tách;
- Chỉ một task được gọi thường xuyên và specialist có thể nhỏ hơn nhiều.

## 28. Các lỗi thường gặp

1. **Chỉ báo tổng loss:** che task bị suy giảm.
2. **Cộng loss khác scale:** một task chi phối gradient.
3. **Không chuẩn hóa regression targets:** MSE lớn do đơn vị.
4. **Chia sẻ toàn bộ layers mặc định:** có thể gây interference.
5. **Dùng chung BatchNorm không kiểm tra:** statistics khác nhau giữa task/domain.
6. **Bỏ qua missing labels:** nhãn placeholder bị coi là ground truth.
7. **Sampling task mất cân bằng:** task hiếm gần như không cập nhật shared backbone.
8. **Dùng uncertainty weighting như task priority:** uncertainty không đại diện business value.
9. **Dùng PCGrad trước khi đo conflict:** tăng complexity không cần thiết.
10. **So sánh MTL với specialist yếu:** kết luận thiên lệch.
11. **Không giữ compute budget công bằng:** số epoch không phản ánh cùng chi phí.
12. **Không có source/task-specific baseline:** không phát hiện negative transfer.
13. **Chỉ nhìn average metric:** một task quan trọng có thể giảm mạnh.
14. **Không kiểm tra calibration:** confidence có thể sai theo task.
15. **Không kiểm tra label ontology:** tasks có thể dùng định nghĩa khác nhau.
16. **Không đo latency theo request pattern:** MTL không luôn nhanh hơn khi chỉ cần một task.
17. **Không version hóa shared backbone và heads:** deploy không tương thích.
18. **Dùng target test để chọn weights/checkpoint:** làm sai kết quả cuối.

## 29. Bài tập thực hành

### Bài 1 — So sánh objective

Một MTL có ba task losses \(\mathcal L_1,\mathcal L_2,\mathcal L_3\).

1. Viết objective tổng hợp với weights \(\lambda_k\).
2. Shared backbone nhận gradient như thế nào?
3. Vì sao task heads không nhất thiết nhận gradient từ mọi task?

### Bài 2 — Ước lượng tham số

Có 4 tasks. Mỗi specialist dùng backbone 12 triệu tham số và head 0,5 triệu tham số. Một MTL dùng chung backbone 12 triệu và có 4 heads giống nhau.

1. Tính tổng parameters của 4 specialists.
2. Tính parameters của MTL.
3. Tỷ lệ giảm tham số là bao nhiêu?
4. Vì sao con số này chưa đủ để kết luận MTL rẻ hơn khi huấn luyện?

### Bài 3 — Negative transfer

Sau khi thêm segmentation task vào classification model, classification accuracy giảm từ 94% xuống 90%, còn segmentation mIoU đạt 78%.

1. Có thể kết luận MTL thất bại không?
2. Cần so sánh với baseline nào?
3. Nêu ba nguyên nhân và hai can thiệp cần thử.

### Bài 4 — Loss balancing

Classification CE trung bình là 0,4; regression MSE là 120; segmentation loss là 0,8.

1. Vì sao cộng trực tiếp có thể không hợp lý?
2. Nêu ba cách cân bằng task weights.
3. Vì sao task weight không chỉ dựa vào trị số loss?

### Bài 5 — Gradient conflict

Hai task có gradient shared parameters là \(g_1,g_2\), với \(g_1^\top g_2<0\).

1. Điều này biểu thị gì?
2. Viết phép chiếu PCGrad cho \(g_1\) theo \(g_2\).
3. Vì sao gradient conflict không tự động có nghĩa phải tách hai model?

### Bài 6 — Nhãn thiếu

Trong batch có 64 samples, task A có 64 labels, task B có 18 labels hợp lệ.

1. Viết masked loss cho task B.
2. Vì sao không điền 0 cho 46 labels thiếu?
3. Cần log thông tin gì để phát hiện task B thiếu giám sát kéo dài?

### Bài 7 — Chọn deployment

Một request thường chỉ cần classification; segmentation chỉ được gọi 2% thời gian. So sánh MTL với specialist models về compute, latency, memory và serving. Đề xuất kiến trúc phù hợp và nêu điều kiện cần đo.

### Bài 8 — Thiết kế thí nghiệm

Thiết kế so sánh một MTL hard-sharing model với ba specialists cho classification, segmentation và regression trên cùng ảnh. Nêu split, kiến trúc, loss weighting, seeds, metrics, compute budget, checkpoint selection và cách phát hiện negative transfer.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.**
\[
\mathcal L=\lambda_1\mathcal L_1+\lambda_2\mathcal L_2+\lambda_3\mathcal L_3.
\]
Shared backbone nhận tổng có trọng số của gradients từ các task losses. Head k thường chỉ nối với output/loss task k nên nhận gradient tương ứng; nếu có cross-task connections, phạm vi gradient sẽ khác.

**Bài 2.** Specialists: \(4(12+0.5)=50\) triệu parameters. MTL: \(12+4(0.5)=14\) triệu. Giảm \(36/50=72\%\). Chưa thể kết luận training rẻ hơn vì activation memory, task heads, số steps, data passes, optimizer states và gradient computation có thể khác.

**Bài 3.** Chưa thể kết luận nếu chưa so segmentation specialist và classification specialist được tune công bằng. Cần so per-task quality, compute và validation uncertainty. Nguyên nhân có thể là gradient conflict, loss scale, shared capacity nhỏ, task sampling hoặc label noise. Thử loss balancing, tách branch/adapter, tăng capacity hoặc PCGrad sau khi xác nhận conflict.

**Bài 4.** MSE lớn hơn nhiều do scale/đơn vị nên có thể chi phối tổng loss. Có thể chuẩn hóa target, static weighting theo validation, uncertainty weighting, GradNorm hoặc DWA. Task importance phản ánh yêu cầu ứng dụng và metric, không chỉ numerical loss.

**Bài 5.** Gradient âm cosine biểu thị hai task có hướng cập nhật đối nghịch cục bộ. PCGrad:
\[
g_1\leftarrow g_1-\frac{g_1^\top g_2}{\|g_2\|^2}g_2.
\]
Conflict phụ thuộc batch/layer/training phase; có thể chỉ cần tách một số tầng hoặc điều chỉnh weights, không nhất thiết tách toàn bộ models.

**Bài 6.**
\[
\mathcal L_B=\frac{\sum_i m_i\ell_B(\hat y_i,y_i)}{\sum_i m_i+\epsilon}.
\]
Điền 0 khiến mô hình học placeholder như nhãn thật. Log số labels hợp lệ, task sampling frequency, loss/metric theo task, class distribution và gradient contribution.

**Bài 7.** MTL có thể chia sẻ backbone nhưng nếu chỉ classification thường xuyên, segmentation decoder vẫn có thể làm tăng memory/complexity; specialist classification nhỏ có thể nhanh hơn. Có thể dùng shared encoder service với head segmentation on-demand, hoặc specialist classification + segmentation riêng. Đo latency theo request mix, throughput, peak memory, warm/cold start và total GPU utilization.

**Bài 8.** Dùng cùng split theo ảnh/nguồn và cùng label availability. MTL dùng shared backbone + 3 heads; specialists có backbone/head riêng. Tune loss weights trên validation; chạy nhiều seeds. Báo accuracy/macro-F1, mIoU/Dice, MAE/RMSE, calibration, per-class/per-region metrics, parameters, FLOPs, training GPU-hours, latency và peak memory. Chọn checkpoint bằng per-task validation constraints/Pareto rule; so từng task với specialist để phát hiện negative transfer. Test chỉ dùng sau khi protocol chốt.

</details>

## 30. Checklist triển khai và so sánh

**Thiết kế task**

- [ ] Định nghĩa task inputs, outputs, labels và ontology.
- [ ] Kiểm tra quan hệ task bằng dữ liệu và kiến thức miền.
- [ ] Xác định task nào cần cùng input và task nào có SLA riêng.
- [ ] Ghi cơ chế nhãn thiếu và sampling frequency.

**Kiến trúc và objective**

- [ ] Có specialist baseline cho từng task.
- [ ] Có hard-sharing baseline trước khi dùng kiến trúc phức tạp.
- [ ] Xác định layer chia sẻ và task-specific heads/branches.
- [ ] Chuẩn hóa target và loss reduction.
- [ ] Chọn task weights có lý do và tune bằng validation.
- [ ] Theo dõi gradient norms/conflict trước khi dùng gradient surgery.
- [ ] Kiểm tra task-specific normalization/adapters nếu cần.

**Đánh giá**

- [ ] Báo metric từng task, không chỉ aggregate.
- [ ] So sánh với specialist được tune công bằng.
- [ ] Báo positive/negative transfer theo task.
- [ ] Đo calibration, robustness và subgroup performance.
- [ ] So sánh Pareto trade-off khi tasks cạnh tranh.
- [ ] Đo parameters, FLOPs, GPU-hours, memory và latency.

**Vận hành và tái lập**

- [ ] Ghi rõ request pattern: một task hay nhiều task cùng lúc.
- [ ] Version hóa backbone, heads và task configuration.
- [ ] Kiểm tra failure isolation và rollback.
- [ ] Split theo entity/time/source để tránh leakage.
- [ ] Chọn checkpoint trên validation; giữ test độc lập.
- [ ] Báo nhiều seeds và confidence intervals khi có thể.

Một mô hình đa nhiệm phù hợp khi các task có biểu diễn chung hữu ích và lợi ích chia sẻ lớn hơn chi phí interference. Nhiều mô hình chuyên biệt phù hợp khi nhiệm vụ khác biệt, cần tối ưu độc lập hoặc có yêu cầu vận hành riêng. Cách quyết định đáng tin cậy là xây baseline cho cả hai, đo từng task, kiểm tra gradient và negative transfer, rồi so sánh quality với chi phí thực tế thay vì chỉ nhìn tổng loss hoặc số tham số. Đây là nền tảng để thiết kế, huấn luyện và đánh giá mô hình đa nhiệm trong **AI_DEEP_LEARNING**.

