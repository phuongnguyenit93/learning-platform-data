# Đánh giá positive transfer và negative transfer theo từng tác vụ

Học đa nhiệm (multi-task learning, MTL) huấn luyện một mô hình giải quyết nhiều tác vụ liên quan bằng cách chia sẻ một phần tham số hoặc biểu diễn. Ví dụ, một backbone thị giác có thể cùng lúc dự đoán loại đối tượng, vị trí, thuộc tính và chất lượng ảnh; một encoder văn bản có thể phân loại chủ đề, cảm xúc và ý định; một mô hình chuỗi thời gian có thể dự báo nhiều biến hoặc nhiều horizon.

Lợi ích kỳ vọng là kiến thức hữu ích từ một tác vụ hỗ trợ các tác vụ khác. Tuy nhiên, chia sẻ tham số cũng có thể tạo xung đột: đặc trưng có ích cho tác vụ này có thể làm giảm khả năng của tác vụ khác. **Positive transfer** xảy ra khi việc học chung cải thiện kết quả của một tác vụ so với baseline chỉ học tác vụ đó. **Negative transfer** xảy ra khi kết quả của tác vụ bị giảm. Hai hiện tượng có thể đồng thời xuất hiện trong cùng một mô hình: một số tác vụ được lợi, một số tác vụ bị hại.

Vì vậy, đánh giá MTL phải đi theo từng tác vụ và từng nhóm dữ liệu. Một điểm trung bình tổng hợp tăng không đủ để kết luận mô hình đa nhiệm tốt hơn: mức tăng lớn ở tác vụ dễ hoặc có nhiều mẫu có thể che giấu suy giảm nghiêm trọng ở tác vụ hiếm hoặc quan trọng.

Bài học thuộc chương **Học đa nhiệm** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung thiết kế protocol để đo positive transfer và negative transfer theo từng tác vụ trong mô hình đa nhiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích shared representation và task-specific heads trong MTL.
2. Định nghĩa positive transfer, no transfer và negative transfer theo từng tác vụ.
3. Xây dựng baseline single-task và multi-task có ngân sách so sánh công bằng.
4. Tạo bảng transfer matrix để đánh giá tác động giữa các cặp tác vụ.
5. Phân biệt metric theo tác vụ và chuẩn hóa chiều tốt/xấu trước khi tổng hợp.
6. Nhận diện task interference qua learning curves, per-task metrics và gradient cosine.
7. Kiểm tra ảnh hưởng của loss scale, task sampling và nhãn bị thiếu.
8. So sánh hard parameter sharing, soft sharing, MMoE và task-specific routing.
9. Dùng ablation để xác định tác vụ phụ nào hỗ trợ hoặc gây hại.
10. Báo cáo uncertainty, subgroup performance và chi phí triển khai.

## 1. Mô hình đa nhiệm và cơ chế chia sẻ

Giả sử có \(K\) tác vụ. Mỗi tác vụ \(i\) có dữ liệu đầu vào \(x_i\), nhãn \(y_i\), loss \(L_i\) và metric đánh giá riêng.

Một mô hình MTL điển hình gồm shared backbone \(f_\theta\) và các task-specific heads \(h_{\phi_i}\):

\[
z=f_\theta(x),\qquad
\hat y_i=h_{\phi_i}(z).
\]

Backbone học biểu diễn dùng chung; mỗi head ánh xạ biểu diễn đó sang không gian đầu ra của một tác vụ.

Objective tổng quát:

\[
\boxed{
L_{\mathrm{MTL}}(\theta,\phi_1,\ldots,\phi_K)
=
\sum_{i=1}^{K}\lambda_i L_i(\theta,\phi_i),
}
\]

trong đó \(\lambda_i\) là trọng số loss. Nếu tác vụ có batch hoặc nhãn không đồng bộ, mỗi \(L_i\) chỉ được tính trên các mẫu có nhãn hợp lệ của tác vụ đó.

### 1.1. Hard parameter sharing

Hard sharing dùng một backbone chung cho tất cả tác vụ và head riêng:

~~~text
Input
  |
Shared backbone
  |
Shared representation
  +---- Head task A
  +---- Head task B
  +---- Head task C
~~~

Ưu điểm:
- Giảm số tham số so với các model độc lập.
- Tạo điều kiện chia sẻ đặc trưng.
- Có thể regularize mô hình khi dữ liệu mỗi tác vụ ít.

Rủi ro:
- Tác vụ khác nhau phải cùng điều chỉnh backbone.
- Gradient conflict có thể khiến cập nhật cho tác vụ này làm hại tác vụ khác.
- Một backbone duy nhất có thể không đủ biểu diễn các yêu cầu khác nhau.

### 1.2. Soft parameter sharing

Soft sharing cho mỗi tác vụ backbone hoặc block riêng, sau đó dùng regularization hoặc cơ chế trao đổi thông tin để khuyến khích các tham số gần nhau.

Ưu điểm:
- Tác vụ giữ được mức chuyên biệt.
- Có thể giảm xung đột trực tiếp trong tham số dùng chung.

Đánh đổi:
- Nhiều tham số và compute hơn.
- Cần chọn cách regularize/trao đổi biểu diễn.
- Không tự động bảo đảm transfer dương.

### 1.3. Mixture-of-Experts và routing

Các kiến trúc như Mixture-of-Experts (MoE), Multi-gate Mixture-of-Experts (MMoE) hoặc Progressive Layered Extraction (PLE) cho phép tác vụ chọn hoặc kết hợp các expert khác nhau.

Trực giác:
- Expert có thể học đặc trưng dùng chung hoặc chuyên biệt.
- Gate của mỗi tác vụ chọn trọng số expert.
- Các tác vụ liên quan có thể dùng chung expert; tác vụ khác biệt có thể dựa nhiều hơn vào expert riêng.

Routing linh hoạt hơn hard sharing nhưng làm tăng độ phức tạp, nguy cơ gate collapse, expert under-utilization và chi phí inference. Cần đo task-wise performance cùng mức sử dụng expert.

## 2. Positive transfer và negative transfer theo từng tác vụ

Không nên định nghĩa transfer bằng tổng loss của mô hình. Mỗi tác vụ có đơn vị và chiều metric riêng. Trước hết chuyển metric về một điểm chất lượng \(Q_i\), trong đó **giá trị cao hơn luôn tốt hơn**.

Với metric gốc \(M_i\):

\[
Q_i=
\begin{cases}
M_i, & \text{nếu metric cao hơn là tốt hơn},\\
-M_i, & \text{nếu metric thấp hơn là tốt hơn}.
\end{cases}
\]

Ví dụ:
- Accuracy, F1, AUROC, IoU: giữ nguyên chiều.
- MAE, RMSE, log loss: đổi dấu để biểu diễn chất lượng.
- Latency hoặc memory nếu được xem là mục tiêu: có thể báo riêng hoặc chuyển thành utility theo một hàm đã định nghĩa trước.

### 2.1. Transfer gain so với single-task baseline

Gọi \(Q_i^{\mathrm{STL}}\) là điểm chất lượng của mô hình chỉ học tác vụ \(i\), và \(Q_i^{\mathrm{MTL}}\) là điểm của tác vụ \(i\) trong mô hình đa nhiệm.

\[
\boxed{
\Delta_i
=
Q_i^{\mathrm{MTL}}-Q_i^{\mathrm{STL}}.
}
\]

Diễn giải:

- \(\Delta_i>0\): positive transfer cho tác vụ \(i\).
- \(\Delta_i\approx0\): chưa có lợi ích hoặc tác hại đo được.
- \(\Delta_i<0\): negative transfer cho tác vụ \(i\).

Ví dụ, nếu macro-F1 của task A tăng từ 0,78 lên 0,82 thì \(\Delta_A=+0,04\). Nếu MAE của task B tăng từ 2,1 lên 2,4 thì sau khi đổi chiều chất lượng, \(\Delta_B=-0,3\); task B bị negative transfer.

Cần báo cả metric gốc lẫn transfer gain đã chuẩn hóa chiều để người đọc hiểu ý nghĩa thực tế.

### 2.2. Relative transfer gain

Khi mẫu số có ý nghĩa và khác 0, có thể báo thêm phần trăm thay đổi:

\[
R_i=
100\cdot
\frac{Q_i^{\mathrm{MTL}}-Q_i^{\mathrm{STL}}}
{|Q_i^{\mathrm{STL}}|+\epsilon}.
\]

Relative gain giúp so sánh mức thay đổi tương đối, nhưng có thể gây hiểu lầm khi baseline gần 0 hoặc metric có thang đo tùy ý. Vì vậy, luôn báo absolute difference và metric gốc; không dùng relative gain làm bằng chứng duy nhất.

### 2.3. No transfer cần được diễn giải thận trọng

Nếu \(\Delta_i\) nhỏ, chưa thể khẳng định hai mô hình tương đương. Có thể:
- Chênh lệch nhỏ hơn noise giữa các seed.
- Khoảng tin cậy chứa 0.
- Baseline chưa được tuning đủ.
- MTL giúp hội tụ nhanh hơn nhưng không cải thiện điểm cuối.
- MTL cải thiện một subgroup và làm hại subgroup khác.

Nên dùng cụm “không quan sát thấy khác biệt rõ ràng trong protocol này” thay vì kết luận tuyệt đối không có transfer.

## 3. Baseline single-task phải được thiết kế đúng

Transfer gain chỉ đáng tin khi so sánh với baseline hợp lý.

### 3.1. Baseline cần có

Với mỗi tác vụ \(i\), huấn luyện một mô hình single-task:

- Cùng target training split và validation split.
- Cùng định nghĩa nhãn và preprocessing.
- Kiến trúc backbone tương đương khi câu hỏi là lợi ích của joint training.
- Head chuyên biệt đúng task.
- Quy tắc chọn checkpoint giống MTL.
- Ngân sách tuning và số seed được báo rõ.

Nếu MTL dùng backbone lớn hơn nhiều hoặc được tuning kỹ hơn, chênh lệch không thể quy riêng cho transfer giữa tác vụ.

### 3.2. Capacity và compute fairness

Có hai câu hỏi benchmark khác nhau:

1. **Transfer effect:** joint training có giúp tác vụ i hơn việc huấn luyện riêng với capacity tương đương không?
2. **Deployment efficiency:** MTL có đạt chất lượng chấp nhận được với ít tham số, ít compute hoặc ít latency hơn nhiều model riêng không?

Không nên trộn hai câu hỏi. Một mô hình MTL có thể kém single-task vài điểm nhưng dùng một backbone thay vì K backbone; đây là trade-off vận hành, không phải positive transfer về metric.

Nên báo:
- Số tham số tổng và số tham số trainable.
- FLOPs hoặc compute estimate.
- Training time và inference latency.
- Peak memory.
- Số model cần triển khai.
- Metric từng tác vụ.

### 3.3. Cùng ngân sách tuning

Single-task và MTL đều cần cơ hội tuning hợp lý. Cần quy định:
- Số cấu hình thử.
- Learning-rate search.
- Batch size.
- Epoch/steps.
- Early stopping.
- Checkpoint selection.
- Random seeds.

Nếu MTL có nhiều trọng số loss hơn, phải dành ngân sách chọn chúng hoặc dùng một phương pháp weighting được định nghĩa trước. Không được chọn hyperparameter bằng test set.

## 4. Ma trận transfer giữa các tác vụ

Một mô hình có nhiều tác vụ có thể được phân tích bằng cách xem tác vụ phụ nào giúp hoặc làm hại tác vụ đích.

Gọi \(S\) là tập tác vụ được huấn luyện chung và \(Q_i(S)\) là điểm chất lượng của tác vụ \(i\) khi mô hình học tập \(S\).

### 4.1. Pairwise transfer matrix

Với tác vụ phụ \(j\) và tác vụ đích \(i\):

\[
\boxed{
T_{j\rightarrow i}
=
Q_i(\{i,j\})-Q_i(\{i\}).
}
\]

Mỗi ô trong ma trận trả lời: khi thêm task \(j\) vào task \(i\), hiệu quả task \(i\) thay đổi thế nào?

Ví dụ minh họa:

| Tác vụ phụ thêm vào | Task A | Task B | Task C |
|---|---:|---:|---:|
| Task A | — | +0,03 | -0,02 |
| Task B | +0,01 | — | +0,04 |
| Task C | -0,03 | +0,02 | — |

Các con số chỉ là ví dụ. Ô \(T_{B\rightarrow C}=+0,04\) nghĩa là task B giúp task C theo metric đã chuẩn hóa; ô \(T_{C\rightarrow A}=-0,03\) biểu thị tác động bất lợi.

Ma trận này có thể không đối xứng: task A giúp task B nhưng task B không nhất thiết giúp task A.

### 4.2. Leave-one-task-out trong mô hình đầy đủ

Nếu mô hình huấn luyện tất cả task, có thể so:

\[
C_{j\rightarrow i}(S)
=
Q_i(S)-Q_i(S\setminus\{j\}).
\]

Đây là marginal contribution của task \(j\) đối với task \(i\) trong bối cảnh các task còn lại. Nếu giá trị âm, việc có task \(j\) trong tập huấn luyện chung làm giảm chất lượng task \(i\) so với mô hình bỏ task đó.

Đây không hoàn toàn giống pairwise transfer. Tác động của task \(j\) có thể thay đổi khi có thêm task \(k\), do tương tác và thay đổi tối ưu. Vì vậy, không nên cộng các pairwise scores để dự đoán chính xác kết quả của mô hình nhiều task.

### 4.3. Task interaction không cộng tuyến

Có thể có trường hợp:
- A hỗ trợ B khi chỉ có hai task.
- A làm hại B khi C cũng tham gia.
- B và C cùng nhau hỗ trợ A dù từng task riêng lẻ không giúp A.

Đây là interaction effect. Với nhiều task, cần thử một số tập con, leave-one-out hoặc thiết kế factorial/fractional factorial tùy ngân sách. Nếu số task lớn, có thể ước lượng contribution qua các tập con được lấy mẫu thay vì huấn luyện mọi tổ hợp.

### 4.4. Ma trận không thay thế phân tích subgroup

Một task có thể có transfer gain dương trung bình nhưng âm trên nhóm hiếm, domain mới hoặc lớp có rủi ro cao. Cần mở rộng kết quả theo:
- Task.
- Class/subgroup.
- Domain/site/device.
- Thời gian hoặc horizon.
- Chất lượng input.
- Mức độ thiếu nhãn.

## 5. Chọn metric cho từng tác vụ

Không nên cộng trực tiếp accuracy, MAE, IoU và Recall@K. Mỗi task cần metric phù hợp với mục tiêu.

| Loại tác vụ | Metric thường dùng | Lưu ý |
|---|---|---|
| Classification | Accuracy, macro-F1, balanced accuracy, AUROC, PR-AUC | Lớp mất cân bằng cần macro/PR metrics |
| Regression | MAE, RMSE, \(R^2\) | Chọn đơn vị và scale có ý nghĩa |
| Multi-label | Macro/micro F1, mAP, AUROC theo nhãn | Phải quy định xử lý nhãn thiếu |
| Detection | mAP, AP theo class, recall tại ngưỡng | Cố định IoU thresholds |
| Segmentation | mIoU, Dice, per-class IoU | Báo class hiếm và vùng nhỏ |
| Retrieval | Recall@K, mAP, NDCG | Ghi candidate pool và relevance |
| Forecasting | MAE/RMSE theo horizon, MASE | Backtest theo thời gian |
| Ranking | NDCG, MAP, MRR | Cần relevance labels đáng tin |

### 5.1. Chọn primary metric trước khi chạy

Mỗi task nên có:
- Primary metric để quyết định checkpoint.
- Secondary metrics để giải thích trade-off.
- Metric theo subgroup nếu có yêu cầu fairness/robustness.
- Ngưỡng tối thiểu có ý nghĩa vận hành nếu task quan trọng.

Nếu sau khi xem kết quả mới chọn metric làm MTL có vẻ tốt hơn, sẽ có selection bias.

### 5.2. Macro và micro aggregation

Macro average cho mỗi class/task weight bằng nhau; micro average gộp các dự đoán hoặc mẫu. Khi các task có số mẫu khác nhau, micro aggregation có thể để task lớn chi phối.

Với MTL, báo ít nhất:
- Metric riêng từng task.
- Macro average qua các task nếu phù hợp.
- Weighted aggregate kèm trọng số.
- Từng subgroup quan trọng.

Aggregate là góc nhìn bổ sung, không thay thế bảng task-wise.

## 6. Loss weighting và task scale

MTL thường tối ưu tổng loss có trọng số:

\[
L_{\mathrm{total}}=\sum_i\lambda_i L_i.
\]

Các loss có thể có scale rất khác nhau. Ví dụ cross-entropy thường ở mức đơn vị, trong khi regression MSE có thể hàng trăm hoặc rất nhỏ tùy đơn vị target. Nếu cộng trực tiếp, task có loss magnitude lớn có thể chi phối gradient.

### 6.1. Loss scale không đồng nghĩa task importance

Một loss lớn không nhất thiết nghĩa tác vụ quan trọng hơn hoặc khó hơn. Scale phụ thuộc:
- Đơn vị target.
- Reduction (sum/mean).
- Số nhãn hợp lệ.
- Class imbalance.
- Số output dimensions.
- Label noise.

Trước khi thay trọng số, kiểm tra định nghĩa loss và normalization.

### 6.2. Các chiến lược weighting

- **Fixed weights:** đặt \(\lambda_i\) thủ công theo validation và yêu cầu nghiệp vụ.
- **Uncertainty weighting:** học trọng số liên quan đến độ bất định/scale của từng task.
- **GradNorm:** điều chỉnh trọng số dựa trên tốc độ học tương đối và gradient norms.
- **Dynamic Weight Averaging:** cập nhật trọng số theo tốc độ thay đổi loss.
- **Task sampling:** thay đổi tần suất batch cho từng task.

Các phương pháp này có thể cân bằng tốc độ học, nhưng không bảo đảm loại bỏ negative transfer. Một task vẫn có thể bị hại do biểu diễn chung hoặc label conflict.

### 6.3. Missing labels và mask đúng cách

Trong dữ liệu đa nhiệm, không phải mỗi mẫu đều có nhãn cho mọi task. Ví dụ một ảnh có nhãn classification nhưng không có bounding boxes; một chuỗi có target ngắn hạn nhưng thiếu target dài hạn.

Loss của task \(i\) chỉ nên tính trên nhãn hợp lệ:

\[
L_i=
\frac{1}{N_i}
\sum_{n=1}^{N}
m_{n,i}\ell_i(\hat y_{n,i},y_{n,i}),
\]

trong đó \(m_{n,i}\in\{0,1\}\) là mask và \(N_i=\sum_n m_{n,i}\). Nếu \(N_i=0\), task đó không đóng góp loss trong batch hiện tại.

Không được thay missing label bằng 0 nếu 0 là giá trị nhãn hợp lệ. Cũng không nên chia loss theo batch size tổng khi số nhãn hợp lệ giữa các task khác nhau mà không chủ đích.

## 7. Dấu hiệu positive transfer và negative transfer

### 7.1. Dấu hiệu positive transfer

- Metric target tăng so với single-task baseline.
- Task hội tụ nhanh hơn với cùng compute budget.
- Ít dữ liệu target hơn vẫn đạt chất lượng tương đương.
- Representation probe tốt hơn hoặc neighborhood purity tăng.
- Cải thiện ổn định qua nhiều seed và subgroup.
- Model đạt quality tương đương với ít tham số/chi phí hơn (lợi ích efficiency, cần phân biệt với transfer gain).

### 7.2. Dấu hiệu negative transfer

- Một hoặc nhiều task giảm primary metric so với single-task.
- Task loss dao động hoặc giảm chậm khi thêm task khác.
- Per-class recall hoặc subgroup performance suy giảm.
- Một task chi phối gradient và làm task khác học kém.
- Feature representation của task bị trộn hoặc mất thông tin cần thiết.
- Tăng task phụ làm task chính giảm ổn định.
- Task-specific head tăng capacity vẫn không khắc phục được do shared representation không phù hợp.

### 7.3. Learning curves

So sánh train và validation curves theo task:
- Train loss giảm nhưng validation metric giảm: overfitting hoặc task interference.
- Một task cải thiện, task khác plateau: có thể do loss imbalance hoặc gradient conflict.
- Thêm task làm convergence chậm trên nhiều task: sampling/optimization có thể không cân bằng.
- Một task chỉ cải thiện khi task khác dừng cập nhật: có thể có cạnh tranh gradient hoặc batch composition.

Không suy ra negative transfer chỉ từ loss scale; phải xem task metric trên validation/test độc lập.

## 8. Gradient conflict và task interference

Các task cùng cập nhật shared parameters. Gradient của từng task có thể cùng hướng hoặc ngược hướng.

Gọi \(g_i=\nabla_{\theta_s}L_i\) là gradient của task \(i\) trên shared parameters. Cosine similarity:

\[
\boxed{
c_{ij}
=
\frac{g_i^\top g_j}
{\|g_i\|_2\|g_j\|_2+\epsilon}.
}
\]

Diễn giải:
- \(c_{ij}>0\): gradient có thành phần đồng thuận.
- \(c_{ij}\approx0\): gần trực giao.
- \(c_{ij}<0\): có xung đột cục bộ theo hướng cập nhật hiện tại.

### 8.1. Gradient conflict không tự chứng minh negative transfer

Gradient cosine thay đổi theo batch, timestep, layer và training stage. Hai task có gradient âm ở một số batch vẫn có thể cùng cải thiện validation metrics. Ngược lại, gradient cosine dương không bảo đảm transfer dương nếu labels hoặc data split có vấn đề.

Cần kết hợp:
- Gradient statistics qua nhiều batches.
- Task-wise validation metrics.
- Ablation thêm/bỏ task.
- Learning curves.
- Per-layer gradient analysis.
- Nhiều seeds.

### 8.2. Gradient norm imbalance

Ngay cả khi gradient cùng hướng, task có gradient norm lớn có thể chi phối cập nhật. Theo dõi:

\[
\|g_i\|_2
\]

theo task và theo shared layer. So sánh gradient norms sau khi loss reduction được chuẩn hóa đúng.

### 8.3. Phương pháp xử lý gradient conflict

Một số hướng:
- **PCGrad:** chiếu gradient của task lên mặt phẳng không xung đột với gradient task khác trong một số trường hợp.
- **CAGrad:** tìm hướng cập nhật cân bằng giữa average loss và worst-case task behavior.
- **GradNorm:** điều chỉnh loss weights theo gradient magnitudes và training rates.
- **Task-specific adapters/experts:** giảm phần tham số phải chia sẻ.
- **Task grouping:** chỉ chia sẻ giữa nhóm task có quan hệ phù hợp.

Các phương pháp có chi phí và giả định khác nhau. Cần so với weighted-sum baseline, báo task-wise results và không chỉ báo gradient conflict giảm.

## 9. Đánh giá kiến trúc chia sẻ

### 9.1. Hard sharing

Phù hợp làm baseline khi task có quan hệ và input representation chung. Nếu một task bị negative transfer, kiểm tra task-specific head, loss weighting và mức độ tương thích của shared features.

### 9.2. Soft sharing

Cho phép mỗi task có parameters riêng và regularize giữa chúng. Có thể hữu ích khi task liên quan nhưng không thể dùng chung toàn bộ representation.

Cần đo thêm số tham số, latency và regularization strength.

### 9.3. MMoE và PLE

MMoE dùng nhiều experts và gate riêng theo task; PLE phân tách shared experts và task-specific experts qua nhiều tầng.

Các dấu hiệu cần kiểm tra:
- Một expert bị tất cả task chọn gần như mọi lúc.
- Một expert không được dùng.
- Gate distribution thay đổi mạnh theo seed.
- Một task dựa quá nhiều vào shared experts và bị task khác lấn át.
- Task performance tăng nhưng inference cost vượt ngân sách.

Báo expert utilization, gate entropy hoặc tỷ lệ chọn expert cùng với metric theo task nếu routing là trọng tâm nghiên cứu.

## 10. PyTorch: mô hình hai task và masked losses

Ví dụ dưới đây có một backbone chung, một classification head và một regression head. Giả định:
- Backbone trả feature vector [B,D].
- Nhãn classification là số nguyên; giá trị âm biểu thị thiếu nhãn.
- Target regression là số thực; NaN biểu thị thiếu nhãn.
- Mỗi loss được lấy mean trên các nhãn hợp lệ của task đó.

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F

class TwoTaskModel(nn.Module):
    def __init__(self, backbone, feature_dim, num_classes):
        super().__init__()
        self.backbone = backbone
        self.class_head = nn.Linear(feature_dim, num_classes)
        self.reg_head = nn.Linear(feature_dim, 1)

    def forward(self, x):
        features = self.backbone(x)
        return {
            "class_logits": self.class_head(features),
            "regression": self.reg_head(features).squeeze(-1),
        }

def masked_multitask_losses(outputs, class_targets, reg_targets):
    class_valid = class_targets >= 0
    reg_valid = torch.isfinite(reg_targets)

    if class_valid.any():
        class_loss = F.cross_entropy(
            outputs["class_logits"][class_valid],
            class_targets[class_valid],
        )
    else:
        class_loss = outputs["class_logits"].sum() * 0.0

    if reg_valid.any():
        reg_loss = F.mse_loss(
            outputs["regression"][reg_valid],
            reg_targets[reg_valid],
        )
    else:
        reg_loss = outputs["regression"].sum() * 0.0

    return class_loss, reg_loss

model = TwoTaskModel(
    backbone=shared_backbone,
    feature_dim=feature_dim,
    num_classes=num_classes,
).to(device)

optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

for images, class_targets, reg_targets in train_loader:
    images = images.to(device)
    class_targets = class_targets.to(device)
    reg_targets = reg_targets.to(device)

    optimizer.zero_grad(set_to_none=True)

    outputs = model(images)
    class_loss, reg_loss = masked_multitask_losses(
        outputs, class_targets, reg_targets
    )

    total_loss = 1.0 * class_loss + 0.2 * reg_loss
    total_loss.backward()
    optimizer.step()
~~~

Các trọng số 1.0 và 0.2 chỉ minh họa. Phải kiểm tra scale loss, valid-label counts và validation metrics trước khi chọn trọng số thực tế.

### 10.1. Theo dõi loss theo task

Không chỉ log total loss. Nên lưu:
- Class loss và regression loss riêng.
- Số nhãn hợp lệ mỗi task.
- Task metric trên validation.
- Gradient norm theo task nếu cần.
- Tỷ lệ batch không có nhãn cho một task.

Nếu một task có rất ít nhãn hợp lệ, mean loss có thể dao động mạnh; cần báo support và cân nhắc sampling.

## 11. PyTorch: đo gradient cosine giữa hai task

Ví dụ sau tính gradient của từng loss trên cùng shared parameters. Chỉ dùng trên một số batch đại diện vì autograd.grad bổ sung chi phí.

~~~python
def flatten_task_gradients(loss, shared_parameters):
    gradients = torch.autograd.grad(
        loss,
        shared_parameters,
        retain_graph=True,
        allow_unused=True,
    )

    pieces = []
    for parameter, gradient in zip(shared_parameters, gradients):
        if gradient is None:
            gradient = torch.zeros_like(parameter)
        pieces.append(gradient.detach().reshape(-1))

    if not pieces:
        return None

    return torch.cat(pieces)

def task_gradient_cosine(loss_a, loss_b, shared_parameters, eps=1e-12):
    grad_a = flatten_task_gradients(loss_a, shared_parameters)
    grad_b = flatten_task_gradients(loss_b, shared_parameters)

    if grad_a is None or grad_b is None:
        return None

    denom = grad_a.norm() * grad_b.norm()
    if denom <= eps:
        return None

    return torch.dot(grad_a, grad_b) / (denom + eps)

shared_parameters = [
    parameter
    for parameter in model.backbone.parameters()
    if parameter.requires_grad
]

# Sau khi tính class_loss và reg_loss:
cosine = task_gradient_cosine(
    class_loss,
    reg_loss,
    shared_parameters,
)
~~~

Hàm trả về None nếu không có shared parameters hoặc gradient norm quá nhỏ. Khi đo trong training loop, giữ computation graph cho backward cuối; chỉ đo định kỳ để giảm overhead. So sánh gradient trên cùng batch để tránh khác biệt do sample composition.

### 11.1. Gradient cosine theo layer

Có thể tính cosine riêng cho từng block thay vì flatten toàn backbone. Một task có thể xung đột ở early layers nhưng đồng thuận ở late layers. Kết quả theo layer giúp cân nhắc partial sharing hoặc task-specific adapters.

## 12. Ablation để tìm task gây hại

Gradient diagnostics gợi ý cơ chế; ablation kiểm tra tác động lên kết quả.

### 12.1. Leave-one-task-out

Huấn luyện:
- MTL đầy đủ với tất cả task.
- MTL bỏ task A.
- MTL bỏ task B.
- MTL bỏ task C.
- Single-task baseline cho từng task.

So sánh metric của mọi task. Nếu bỏ task B làm task A cải thiện rõ rệt, B có thể gây interference cho A trong cấu hình hiện tại.

### 12.2. Pairwise task experiments

Với K task, huấn luyện các cặp task để xây transfer matrix. Nếu K lớn, số cặp tăng theo \(K(K-1)/2\); có thể ưu tiên cặp có quan hệ domain/label gần nhau hoặc cặp nghi ngờ gây conflict.

### 12.3. Task weight ablation

Thử các trọng số loss có kiểm soát:
- Equal weights sau khi loss được chuẩn hóa.
- Một số mức weight tăng/giảm cho từng task.
- Dynamic weighting method.
- Bỏ task hoặc đặt weight bằng 0.

Không chọn trọng số chỉ để tối đa hóa average metric nếu tác vụ quan trọng bị suy giảm dưới ngưỡng chấp nhận.

### 12.4. Architecture ablation

So sánh:
- Hard sharing.
- Shared early layers + task-specific late blocks.
- Soft sharing.
- MMoE/PLE hoặc adapters.
- Independent single-task models.

Giữ dữ liệu, split, metric và tuning budget rõ ràng. Nếu kiến trúc có capacity khác nhau, báo tham số và compute.

## 13. Task sampling và dữ liệu không cân bằng

Trong MTL, số lượng mẫu mỗi task có thể khác nhau đáng kể. Nếu mỗi batch được lấy từ dataset gộp theo số lượng mẫu, task lớn có thể xuất hiện thường xuyên và chi phối shared backbone.

### 13.1. Các chiến lược sampling

- **Proportional sampling:** lấy mẫu theo kích thước dataset.
- **Uniform task sampling:** chọn task đồng đều, rồi lấy batch từ task đó.
- **Temperature sampling:** điều chỉnh xác suất theo \(n_i^\tau\), với \(\tau\) kiểm soát mức ưu tiên task lớn/nhỏ.
- **Round-robin hoặc cyclic:** luân phiên task.
- **Joint batches:** một batch có dữ liệu/labels cho nhiều task.

Không có chiến lược tối ưu chung. Sampling phải phù hợp mục tiêu deployment và label availability.

### 13.2. Missing labels

Nếu một batch chứa nhiều mẫu thiếu label của task A, số lượng gradient hữu hiệu cho A giảm. Cần log số valid labels và số optimizer updates có đóng góp từ từng task.

### 13.3. Data imbalance và task importance

Task hiếm không nhất thiết ít quan trọng. Có thể cần:
- Oversampling theo task hoặc subgroup.
- Class-balanced sampling.
- Task-specific augmentation.
- Loss weighting có căn cứ.
- Separate batch norm/statistics nếu domain khác nhau.
- Expert routing.

Báo tác động đến mọi task sau khi thay sampling.

## 14. Đánh giá theo tác vụ, lớp và nhóm dữ liệu

### 14.1. Per-task report

Bảng kết quả tối thiểu:

| Task | Primary metric | Single-task | Multi-task | Transfer gain | Kết luận |
|---|---:|---:|---:|---:|---|
| Classification | Macro-F1 | ... | ... | ... | Positive / neutral / negative |
| Regression | MAE | ... | ... | ... | Positive / neutral / negative |
| Segmentation | mIoU | ... | ... | ... | Positive / neutral / negative |

Dấu ba chấm phải được thay bằng số đo thực nghiệm; không suy ra từ total loss.

### 14.2. Per-class và subgroup report

Ví dụ classification có thể cải thiện macro-F1 nhưng giảm recall ở lớp hiếm. Regression có thể cải thiện MAE tổng nhưng sai số lớn hơn trên giá trị cực đoan. Segmentation có thể cải thiện vùng lớn nhưng bỏ sót vật thể nhỏ.

Báo:
- Per-class precision/recall/F1.
- Per-domain/site/device.
- Head/tail labels.
- Các nhóm có support thấp.
- Error distribution và calibration.

### 14.3. Multi-task utility theo yêu cầu nghiệp vụ

Một số tác vụ có mức ưu tiên khác nhau. Có thể định nghĩa ngưỡng chấp nhận cho từng task:
- Task an toàn phải đạt recall tối thiểu.
- Task phụ có thể chấp nhận suy giảm nhỏ nếu giảm đáng kể latency.
- Task cần giải thích phải giữ calibration hoặc interpretability.
- Task hiếm phải đạt support/performance tối thiểu.

Các ngưỡng phải được xác định trước khi xem test results.

## 15. Uncertainty và kiểm định chênh lệch

MTL có variance do random initialization, data order, task sampling và optimizer. Chênh lệch nhỏ trên một seed có thể không ổn định.

### 15.1. Multiple seeds

Chạy nhiều seed cho từng cấu hình. Báo:
- Mean và standard deviation.
- Median/range nếu metric lệch.
- Number of seeds.
- Checkpoint selection protocol.
- Training time và compute.

Nếu có thể, dùng paired seeds cho STL và MTL để giảm variation do khởi tạo hoặc data order tương ứng.

### 15.2. Confidence intervals

Có thể bootstrap theo sample hoặc group phù hợp:
- Bootstrap theo ảnh/recording độc lập.
- Bootstrap theo patient/product/session nếu dữ liệu có cluster.
- Bootstrap theo sequence hoặc time block với time series khi phù hợp.

Không bootstrap từng frame độc lập nếu nhiều frame cùng video, vì giả định độc lập bị vi phạm.

### 15.3. Practical significance

Một khác biệt có ý nghĩa thống kê nhỏ chưa chắc có ý nghĩa vận hành. Cần xác định:
- Mức cải thiện tối thiểu có ý nghĩa.
- Mức suy giảm tối đa chấp nhận được cho mỗi task.
- Chi phí compute/latency.
- Tác động lên nhóm rủi ro cao.

## 16. Quy trình đánh giá MTL có thể tái lập

1. Liệt kê task, input, label schema, primary metric và hướng tốt/xấu.
2. Xác định task nào chia sẻ sample IDs và task nào có nhãn thiếu.
3. Chọn split theo entity/session/site/time để tránh leakage.
4. Huấn luyện single-task baselines cho từng task.
5. Huấn luyện hard-sharing MTL baseline.
6. Kiểm tra loss scales, valid-label counts và task sampling.
7. Tính task-wise metrics và transfer gains.
8. Xây pairwise transfer matrix và leave-one-task-out results.
9. Phân tích learning curves, gradient norms và gradient cosine.
10. Đánh giá per-class, per-domain và subgroup.
11. Thử task weights, partial sharing, adapters hoặc expert routing.
12. Chạy nhiều seeds và ước lượng uncertainty.
13. Chọn cấu hình bằng validation theo ngưỡng từng task.
14. Khóa test, chạy đánh giá cuối và lưu model/config/split manifest.
15. Báo trade-off quality, parameters, compute, latency và memory.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ báo average metric | Che giấu task bị negative transfer | Báo kết quả riêng từng task |
| Cộng trực tiếp các metric khác thang đo | Task có scale lớn chi phối tổng hợp | Chuẩn hóa chiều và báo metric gốc |
| So MTL với baseline yếu | Transfer gain bị thổi phồng | Dùng STL được tuning công bằng |
| Dùng loss magnitude làm task importance | Task có scale lớn chi phối gradient | Kiểm tra reduction, units và loss weighting |
| Thay missing labels bằng 0 | Tạo supervision sai | Dùng valid masks và denominator đúng |
| Chỉ chạy một seed | Kết luận phụ thuộc may rủi | Multiple seeds và uncertainty |
| Chỉ đo gradient cosine | Nhầm xung đột cục bộ với negative transfer | Kết hợp ablation và task metrics |
| Bỏ task nhưng thay luôn capacity | Không tách được tác động task và kiến trúc | Kiểm soát architecture/parameters |
| Tuning weight trên test | Test leakage | Chọn bằng validation |
| Dữ liệu trùng giữa task splits | Task có thể truyền nhãn qua leakage | Group split theo entity/source/time |
| Task lớn chi phối sampling | Task nhỏ học không đủ | Theo dõi task frequency và thử sampling |
| MTL tăng score nhưng latency vượt ngân sách | Không phù hợp triển khai | Báo quality-cost trade-off |
| Chỉ đánh giá task chính | Bỏ qua tác vụ phụ bị hại | Định nghĩa ngưỡng cho tất cả task |
| Coi transfer matrix pairwise là cộng tuyến | Bỏ qua interaction giữa nhiều task | Bổ sung task subsets/leave-one-out |

## 18. Ví dụ theo modality

### 18.1. Computer vision

Một backbone đồng thời phân loại loại sản phẩm, dự đoán bounding boxes và segmentation mask. Detection và segmentation có thể hỗ trợ nhau qua đặc trưng không gian; classification có thể tập trung vào ngữ nghĩa toàn ảnh. Nếu classification loss chi phối, feature map có thể mất chi tiết vị trí làm detection/segmentation suy giảm.

Đánh giá:
- Macro-F1 cho classification.
- mAP cho detection.
- mIoU/Dice cho segmentation.
- Per-class AP/IoU, đặc biệt với vật thể nhỏ.
- Ablation bỏ từng task và gradient cosine theo backbone stage.

### 18.2. Audio

Một encoder cùng dự đoán speech content, speaker identity và emotion. Speech content và emotion có thể cần invariance khác nhau; speaker task có thể khuyến khích giữ thông tin identity mà content task muốn loại bỏ.

Đánh giá:
- Word error rate hoặc task metric cho speech.
- Speaker verification EER.
- Macro-F1 cho emotion.
- Theo speaker, microphone, language và recording condition.
- So hard sharing với task-specific adapters.

### 18.3. NLP

Một encoder văn bản cùng phân loại intent, sentiment và extract entities. Nhiệm vụ entity extraction cần token-level detail; intent classification thường cần representation toàn câu. Pooling quá mạnh có thể làm entity task suy giảm.

Đánh giá:
- Macro-F1 cho intent/sentiment.
- Span-level F1 cho entity extraction.
- Per-domain và rare-intent recall.
- So shared encoder với task-specific top layers.

### 18.4. Time series

Một mô hình dự báo nhiều horizon và phát hiện anomaly. Forecasting trung bình có thể ưu tiên smooth trends, trong khi anomaly detection cần giữ spikes và rare events.

Đánh giá:
- MAE/RMSE theo từng horizon.
- Precision/recall hoặc PR-AUC cho anomaly.
- Per-sensor/site và regime.
- Temporal split, backtesting và kiểm tra task sampling.

### 18.5. Graph

Một GNN dự đoán node labels, edge types và graph-level properties. Node classification và link prediction có thể chia sẻ neighborhood information; graph-level task có thể cần pooling làm mất chi tiết node.

Đánh giá:
- Macro-F1 node.
- ROC-AUC/AP link prediction.
- MAE hoặc classification metric graph-level.
- Split theo graph/entity/time và kiểm tra edge leakage.
- Ablation từng head/task và layer-wise gradient conflict.

## 19. Bài tập tự luyện

**Bài 1 — Tính transfer gain.** Task A có macro-F1 STL 0,74 và MTL 0,79. Task B có MAE STL 1,8 và MTL 2,0. Tính transfer gain sau khi chuẩn hóa chiều metric và kết luận cho từng task.

**Bài 2 — Aggregate che giấu negative transfer.** MTL cải thiện Task A từ 0,70 lên 0,90 nhưng làm Task B giảm từ 0,88 xuống 0,80. Vì sao average accuracy có thể tạo kết luận sai? Đề xuất cách báo cáo.

**Bài 3 — Transfer matrix.** Có ba task A, B, C. Khi thêm B vào A, chất lượng A tăng 0,03; khi thêm C vào A, chất lượng A giảm 0,02. Viết hai phần tử transfer matrix và diễn giải.

**Bài 4 — Loss scale.** Classification cross-entropy là 0,6; regression MSE là 120. Vì sao không thể kết luận regression quan trọng hơn? Nêu ba kiểm tra trước khi đặt loss weights.

**Bài 5 — Missing labels.** Trong batch 32 mẫu, chỉ 8 mẫu có segmentation mask. Vì sao cần tính loss trên valid pixels/masks và theo dõi support? Điều gì xảy ra nếu gán các mask thiếu thành mask toàn zero?

**Bài 6 — Gradient conflict.** Gradient cosine giữa task A và B thường âm ở shared early layers nhưng dương ở late layers. Đề xuất hai thay đổi kiến trúc hoặc tối ưu có thể thử và cách đánh giá.

**Bài 7 — Leave-one-task-out.** Mô hình đủ ba task đạt task A 0,81. Bỏ task C, task A đạt 0,85; bỏ task B, task A đạt 0,80. Điều gì có thể suy ra về C và B? Vì sao cần chạy nhiều seed?

**Bài 8 — Thiết kế benchmark.** Bạn xây mô hình vision đa nhiệm gồm classification, detection và segmentation trên dữ liệu mất cân bằng, không phải ảnh nào cũng có đủ ba loại nhãn. Hãy thiết kế STL baselines, MTL baseline, masks, task metrics, transfer matrix, leave-one-out, subgroup analysis và uncertainty protocol.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Task A: \(0,79-0,74=+0,05\), positive transfer. Task B dùng MAE nên đổi chiều: \(Q=-MAE\); transfer gain là \((-2,0)-(-1,8)=-0,2\), negative transfer.
2. Average có thể bị task A kéo lên dù task B giảm đáng kể. Báo metric từng task, transfer gain, macro/weighted aggregate và ngưỡng chấp nhận của từng task.
3. \(T_{B\rightarrow A}=+0,03\); \(T_{C\rightarrow A}=-0,02\). B hỗ trợ A, C làm giảm chất lượng A trong pairwise setup đã thử.
4. MSE scale phụ thuộc đơn vị target và reduction; không phản ánh importance. Kiểm tra units/normalization, valid-label counts và gradient norms sau reduction.
5. Mask đảm bảo loss chỉ tính trên supervision có thật; support ít làm estimate dao động. Mask thiếu thành zero tạo nhãn giả và dạy model dự đoán nền ở nơi không có annotation.
6. Thử shared early + task-specific late blocks, hoặc adapters/soft sharing; cũng có thể thử PCGrad/CAGrad. So task-wise metrics, gradient stats, compute và nhiều seeds.
7. B có thể hỗ trợ A nhẹ (+0,01 khi bỏ B thì giảm), C có thể gây interference (-0,04 khi bỏ C thì A tăng). Đây là kết quả trong cấu hình cụ thể; cần nhiều seed và kiểm soát capacity/compute để xác nhận.
8. Huấn luyện STL riêng cho từng task trên cùng group split; MTL hard-sharing với valid masks theo task; báo macro-F1, mAP/AP, mIoU/Dice; tính task gains và pairwise/leave-one-out; phân tích class/domain/object-size slices; chạy nhiều seeds/bootstrap theo nguồn ảnh; chọn trên validation và khóa test.

</details>

## Ghi nhớ khi áp dụng

- Positive/negative transfer phải được đánh giá **theo từng tác vụ** so với single-task baseline phù hợp.
- Chuẩn hóa chiều metric để điểm chất lượng cao hơn luôn tốt hơn; vẫn báo metric gốc và absolute difference.
- Ma trận pairwise cho biết task phụ nào giúp hoặc làm hại task đích; leave-one-out đo marginal contribution trong mô hình đầy đủ.
- Tác động giữa nhiều task có thể tương tác, không cộng tuyến từ các pairwise scores.
- Average score không thay thế task-wise, per-class và subgroup metrics.
- Kiểm tra loss scale, valid-label masks, task sampling và gradient norms trước khi kết luận task interference.
- Gradient cosine âm là tín hiệu chẩn đoán cục bộ; cần xác nhận bằng ablation và validation metrics.
- Hard sharing, soft sharing, MMoE/PLE, adapters và gradient surgery có các trade-off khác nhau về chất lượng, tham số và latency.
- Dùng cùng split, tuning budget và quy tắc chọn checkpoint cho STL/MTL; không tuning trên test.
- Báo nhiều seeds, uncertainty, support, compute và latency để đánh giá cả transfer lẫn hiệu quả triển khai.
