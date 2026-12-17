# Quản lý catastrophic forgetting khi cập nhật mô hình

Trong **AI_DEEP_LEARNING**, học chuyển giao (*transfer learning*) tận dụng biểu diễn đã học từ một tập dữ liệu hoặc nhiệm vụ để giải quyết nhiệm vụ mới. Khi mô hình được cập nhật liên tục bằng dữ liệu mới, một vấn đề quan trọng có thể xuất hiện: mô hình cải thiện trên dữ liệu mới nhưng suy giảm mạnh trên những nhiệm vụ hoặc nhóm dữ liệu đã học trước đó. Hiện tượng này gọi là **catastrophic forgetting** (quên thảm họa).

Ví dụ, một mô hình phân loại ảnh đã học tốt chó, mèo và chim. Sau khi fine-tune chỉ bằng ảnh xe cộ, mô hình học nhận diện ô tô và xe máy nhưng độ chính xác trên chó, mèo và chim giảm mạnh. Vấn đề không chỉ là mô hình chưa học đủ dữ liệu mới; quá trình cập nhật tham số đã làm mất một phần biểu diễn hữu ích cho dữ liệu cũ.

Quản lý forgetting là bài toán cân bằng giữa **plasticity** (khả năng thích nghi với kiến thức mới) và **stability** (khả năng giữ kiến thức cũ). Có nhiều cách xử lý: trộn lại dữ liệu cũ, regularize các tham số quan trọng, distill kiến thức từ mô hình cũ, hoặc giữ các nhánh tham số riêng cho từng nhiệm vụ. Mỗi cách có chi phí và giả định khác nhau.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích catastrophic forgetting trong transfer learning và continual learning.
2. Phân biệt forgetting với overfitting, domain shift và class imbalance.
3. Thiết kế đánh giá trên cả nhiệm vụ cũ và mới.
4. Tính average accuracy, forgetting measure và backward transfer.
5. Giải thích rehearsal/replay và cách xây dựng memory buffer.
6. Hiểu regularization dựa trên parameter importance như EWC, SI và MAS.
7. Sử dụng knowledge distillation để giữ hành vi của mô hình trước khi cập nhật.
8. So sánh freezing, adapters, LoRA, task-specific heads và parameter isolation.
9. Chọn chiến lược theo quyền truy cập dữ liệu, memory, privacy và yêu cầu inference.
10. Xây dựng quy trình cập nhật, theo dõi và rollback mô hình có kiểm soát.

## 1. Catastrophic forgetting là gì?

Giả sử mô hình có tham số \(\theta\) được huấn luyện lần lượt trên các nhiệm vụ:

\[
\mathcal{T}_1,\mathcal{T}_2,\ldots,\mathcal{T}_K.
\]

Sau khi học \(\mathcal{T}_1\), ta có tham số \(\theta_1\). Khi tiếp tục tối ưu loss của nhiệm vụ mới \(\mathcal{T}_2\), mô hình cập nhật thành \(\theta_2\). Nếu hiệu năng trên \(\mathcal{T}_1\) giảm mạnh, mô hình đã quên một phần kiến thức trước đó.

Ta có thể viết mục tiêu cập nhật đơn giản:

\[
\theta_2=\arg\min_\theta
\mathcal{L}_{\mathcal{T}_2}(\theta).
\]

Mục tiêu này chỉ tối ưu dữ liệu mới. Nếu không có ràng buộc hoặc tín hiệu từ nhiệm vụ cũ, gradient có thể thay đổi những tham số từng quan trọng đối với \(\mathcal{T}_1\).

### 1.1. Vì sao gọi là catastrophic?

Trong một số trường hợp, chỉ vài epoch fine-tuning trên nhiệm vụ mới cũng có thể làm hiệu năng cũ giảm đáng kể. Điều này đặc biệt nghiêm trọng khi:

- Mô hình phục vụ nhiều nhóm người dùng hoặc nhiều loại dữ liệu.
- Dữ liệu cũ không thể thu thập lại.
- Mô hình được cập nhật định kỳ nhưng phải duy trì chức năng trước đó.
- Mỗi phiên bản chỉ được kiểm thử trên dữ liệu mới nên regression không được phát hiện.

Forgetting không phải lúc nào cũng hoàn toàn hoặc đột ngột. Nó có thể xảy ra từ từ, chỉ ảnh hưởng một số lớp, miền dữ liệu hoặc nhóm tác vụ.

### 1.2. Stability và plasticity

- **Stability:** giữ lại các biểu diễn, ranh giới quyết định và hành vi có ích đã học.
- **Plasticity:** thay đổi đủ linh hoạt để học phân phối, lớp hoặc nhiệm vụ mới.

Nếu mô hình quá ổn định, nó có thể không thích nghi được với dữ liệu mới (*under-adaptation*). Nếu quá linh hoạt, nó có thể quên nhiệm vụ cũ. Một chiến lược tốt cần điều chỉnh mức độ bảo vệ kiến thức cũ theo yêu cầu sản phẩm và mức thay đổi của dữ liệu.

## 2. Phân biệt forgetting với các vấn đề liên quan

Không phải mọi suy giảm trên dữ liệu cũ đều là catastrophic forgetting. Trước khi chọn biện pháp, cần xác định nguyên nhân.

| Hiện tượng | Dấu hiệu | Cách phân biệt |
|---|---|---|
| Catastrophic forgetting | Hiệu năng trên tác vụ cũ giảm sau khi cập nhật tác vụ mới | So sánh cùng test set cũ trước và sau cập nhật |
| Overfitting dữ liệu mới | Training metric mới tốt, validation metric mới kém | Kiểm tra train/validation của tác vụ mới |
| Domain shift | Dữ liệu vận hành đổi phân phối so với test set cũ | Đánh giá theo từng domain/time slice |
| Class imbalance | Lớp mới hoặc lớp phổ biến chi phối gradient | Báo metric theo class và phân phối mẫu |
| Label/schema drift | Định nghĩa nhãn hoặc pipeline thay đổi | Kiểm tra taxonomy, annotation và preprocessing |
| Data leakage | Validation/test vô tình lọt vào training | Audit split, IDs và thời điểm thu thập |

Một mô hình có thể giảm accuracy cũ vì nhãn cũ được định nghĩa lại, input normalization thay đổi hoặc test set cũ không còn đại diện. Chỉ gọi đó là forgetting sau khi kiểm tra tính nhất quán của dữ liệu, nhãn và pipeline.

### 2.1. Ví dụ cập nhật bộ phân loại

Giả sử mô hình ban đầu được huấn luyện trên ba lớp \(A,B,C\), sau đó nhóm phát triển bổ sung lớp \(D\). Nếu fine-tune bằng batch chỉ chứa \(D\) và cập nhật classifier head theo cách loại bỏ logits cũ, mô hình có thể đạt recall cao trên \(D\) nhưng không còn dự đoán được \(A,B,C\).

Đây có thể là vấn đề thiết kế output head và nhãn, bên cạnh forgetting ở backbone. Cần xác định bài toán là:

- **Task-incremental:** lúc inference biết task/domain nào đang được xử lý.
- **Domain-incremental:** nhãn giữ nguyên nhưng phân phối input thay đổi theo domain.
- **Class-incremental:** lớp mới xuất hiện và inference thường không được cung cấp task ID.

Ba thiết lập này có yêu cầu đánh giá và chiến lược khác nhau.

## 3. Cơ chế gây forgetting

### 3.1. Gradient interference

Giả sử \(\mathcal{L}_{old}\) là loss trên dữ liệu cũ và \(\mathcal{L}_{new}\) là loss trên dữ liệu mới. Hai gradient:

\[
g_{old}=\nabla_\theta\mathcal{L}_{old},
\qquad
g_{new}=\nabla_\theta\mathcal{L}_{new}.
\]

Nếu cập nhật theo \(g_{new}\) làm tăng loss cũ, hai mục tiêu đang xung đột ở vùng tham số hiện tại. Một thước đo trực giác là cosine similarity:

\[
\cos(g_{old},g_{new})
=\frac{g_{old}^{\top}g_{new}}
{\|g_{old}\|_2\|g_{new}\|_2}.
\]

- Giá trị dương: hai gradient có xu hướng cùng hướng.
- Gần 0: hai gradient gần trực giao.
- Giá trị âm: hai gradient có xu hướng xung đột.

Cosine similarity là phép chẩn đoán cục bộ tại batch và checkpoint đang xét; nó không mô tả đầy đủ mọi tương tác trong quá trình tối ưu.

### 3.2. Tham số dùng chung cho nhiều nhiệm vụ

Backbone thường chia sẻ weights giữa nhiều nhiệm vụ. Khi nhiệm vụ mới cập nhật các weights này, biểu diễn cũ có thể thay đổi. Những layer dùng chung sâu hơn hoặc có gradient lớn từ dữ liệu mới có thể gây ảnh hưởng trên nhiều lớp cũ.

### 3.3. Dữ liệu mới không đại diện cho dữ liệu cũ

Nếu mỗi lần fine-tune chỉ dùng dữ liệu của task/domain mới, mô hình không nhận tín hiệu trực tiếp để duy trì hiệu năng cũ. Vấn đề tăng lên khi:

- Dữ liệu mới có số lượng lớn hơn nhiều.
- Batch sampler chỉ lấy mẫu từ domain mới.
- Learning rate hoặc số epoch fine-tuning quá cao.
- Mô hình có capacity hạn chế so với tổng số nhiệm vụ.
- Các tác vụ có đặc trưng hoặc mục tiêu khác nhau.

### 3.4. Thay đổi pipeline và head

Forgetting có thể bị nhầm với regression do thay đổi preprocessing, tokenizer, label mapping, normalization statistics hoặc classifier head. Cần version hóa cả pipeline và model checkpoint để tìm đúng nguyên nhân.

## 4. Đo lường mức độ forgetting

Không nên đánh giá continual/transfer learning chỉ trên task mới. Cần một ma trận hiệu năng sau mỗi giai đoạn cập nhật.

Gọi \(a_{t,k}\) là metric trên task \(k\) sau khi mô hình đã học đến task \(t\), với \(k\leq t\).

### 4.1. Accuracy matrix

Ví dụ:

| Sau khi học đến task | Task 1 | Task 2 | Task 3 |
|---|---:|---:|---:|
| Task 1 | 92% | — | — |
| Task 2 | 84% | 89% | — |
| Task 3 | 70% | 86% | 91% |

Trong ví dụ này, sau task 3, accuracy task 1 giảm từ 92% xuống 70%. Chỉ nhìn 91% trên task 3 sẽ bỏ sót regression 22 điểm phần trăm ở task 1.

Average accuracy sau task 3 là \((70+86+91)/3=82.33\%\). Forgetting của task 1 là \(92-70=22\) điểm phần trăm; forgetting của task 2 là \(89-86=3\) điểm phần trăm. Average forgetting trên hai task cũ là \((22+3)/2=12.5\) điểm phần trăm. BWT theo công thức bên dưới là \((-22-3)/2=-12.5\) điểm phần trăm.

### 4.2. Average accuracy

Sau khi học đến task \(t\), average accuracy trên các task đã gặp:

\[
A_t=\frac{1}{t}\sum_{k=1}^{t}a_{t,k}.
\]

Chỉ số này tóm tắt hiệu năng tổng thể nhưng có thể che khuất một task suy giảm nghiêm trọng. Nên báo thêm metric theo từng task/class/domain.

### 4.3. Forgetting measure

Với task \(k\), forgetting tại thời điểm cuối \(T\) có thể định nghĩa:

\[
F_k=
\max_{t\in\{k,\ldots,T-1\}}a_{t,k}
-a_{T,k}.
\]

Giá trị lớn hơn cho thấy task \(k\) đã mất nhiều hiệu năng so với mức tốt nhất đạt được sau khi học task đó. Có thể lấy trung bình \(F_k\) trên các task trước task cuối.

Nếu metric là loss hoặc error, cần đảo chiều/định nghĩa tương ứng để diễn giải nhất quán.

### 4.4. Backward transfer

Backward transfer (BWT) đo ảnh hưởng của việc học task mới lên các task đã học:

\[
\operatorname{BWT}
=\frac{1}{T-1}\sum_{k=1}^{T-1}
(a_{T,k}-a_{k,k}).
\]

BWT âm thường biểu thị hiệu năng task cũ giảm; BWT dương biểu thị việc học các task sau có thể giúp cải thiện task trước. Cần nêu rõ quy ước task index và metric sử dụng.

### 4.5. Chỉ số vận hành cần theo dõi

- Accuracy, precision, recall, F1 hoặc task-specific metric trên từng tập cũ/mới.
- Confusion matrix và per-class recall.
- Calibration và confidence distribution nếu quyết định phụ thuộc xác suất.
- Latency, memory và throughput của phiên bản mới.
- Metric theo domain, thời gian, thiết bị hoặc nhóm dữ liệu.
- Tỷ lệ lỗi nghiêm trọng và các trường hợp cần fallback.

Với regression hoặc generation, thay accuracy bằng MAE/RMSE, likelihood, quality metrics hoặc đánh giá chuyên ngành phù hợp.

### 4.6. Đánh giá theo thiết lập continual learning

- Với **task-incremental**, có thể báo metric từng task khi inference được cung cấp task ID hoặc routing metadata.
- Với **domain-incremental**, báo metric trên từng domain và cả tập tổng hợp, vì nhãn giữ nguyên nhưng phân phối input thay đổi.
- Với **class-incremental**, đánh giá trên không gian nhãn hợp nhất và không cung cấp task ID ở inference nếu đó là điều kiện triển khai. Ngoài metric theo task slice, cần kiểm tra confusion giữa lớp cũ và lớp mới.

Khi báo accuracy matrix, hãy ghi rõ mỗi ô được tính trên task-specific head hay trên một classifier global. Hai protocol có thể cho kết quả rất khác nhau.

## 5. Tổng quan các nhóm biện pháp

Các chiến lược quản lý forgetting có thể chia thành năm nhóm:

1. **Rehearsal/replay:** giữ một phần dữ liệu cũ hoặc tạo dữ liệu đại diện để trộn vào training.
2. **Regularization:** phạt những thay đổi lớn ở tham số quan trọng đối với nhiệm vụ cũ.
3. **Knowledge distillation:** yêu cầu mô hình mới giữ hành vi/đầu ra của mô hình trước đó.
4. **Parameter isolation/expansion:** dành một phần tham số riêng cho task/domain mới.
5. **Fine-tuning có kiểm soát:** đóng băng một phần backbone, dùng learning rate nhỏ hoặc cập nhật adapter.

| Nhóm | Cần dữ liệu cũ? | Chi phí chính | Hạn chế chính |
|---|---|---|---|
| Replay | Có, hoặc có generator để replay | Lưu trữ và sampling | Privacy, memory, đại diện buffer |
| EWC/SI/MAS | Thường cần dữ liệu cũ để ước lượng importance ở giai đoạn trước; không nhất thiết giữ raw data sau đó | Lưu importance/anchor weights | Xấp xỉ importance, chọn hệ số |
| LwF distillation | Không cần raw old data nếu còn teacher model | Teacher inference và logits | Teacher có thể không dự đoán tốt trên input mới |
| Adapters/parameter isolation | Không bắt buộc | Thêm tham số và routing | Tăng model size, cần task/domain routing |
| Freeze/partial fine-tune | Không bắt buộc | Giới hạn khả năng cập nhật | Có thể giảm khả năng thích nghi |

Không có một giải pháp tối ưu cho mọi bối cảnh. Lựa chọn phụ thuộc việc có được lưu dữ liệu cũ không, mức độ nhạy cảm của dữ liệu, số lượng task, latency inference và yêu cầu duy trì backward compatibility.

## 6. Rehearsal và replay

### 6.1. Ý tưởng

Rehearsal giữ lại một tập nhỏ mẫu cũ trong memory buffer. Khi học dữ liệu mới, mô hình được huấn luyện trên cả mẫu mới và mẫu cũ:

\[
\mathcal{L}_{total}
=\mathcal{L}_{new}
+\lambda_r\mathcal{L}_{replay}.
\]

Trong đó \(\mathcal{L}_{replay}\) là loss trên buffer. Cách này trực tiếp nhắc mô hình duy trì hành vi trên dữ liệu trước đó.

### 6.2. Xây dựng memory buffer

Các lựa chọn thường gặp:

- **Reservoir sampling:** giữ mẫu ngẫu nhiên với xác suất phù hợp để buffer đại diện luồng dữ liệu đã thấy.
- **Class-balanced buffer:** giới hạn số mẫu mỗi class để class phổ biến không chiếm hết memory.
- **Herding/prototype selection:** chọn mẫu gần với đặc trưng trung bình của class hoặc domain.
- **Diversity selection:** chọn mẫu bao phủ nhiều kiểu dữ liệu, điều kiện hoặc cluster.
- **Hard-example selection:** giữ mẫu mà mô hình hiện tại thường dự đoán sai hoặc có confidence thấp.

Không nên chỉ giữ các mẫu dễ hoặc các mẫu mới nhất. Buffer cần đại diện cho những trường hợp quan trọng của dữ liệu cũ và phù hợp với mục tiêu vận hành.

### 6.3. Replay theo class/domain

Với class-incremental learning, buffer có thể phân bổ dung lượng theo class. Khi class mới xuất hiện, cần quyết định:

- Dung lượng mỗi class có cố định hay giảm theo số class?
- Có giữ ví dụ hiếm hoặc class có rủi ro cao không?
- Có cần lưu cả metadata/domain để đo drift không?
- Có thể lưu embedding thay cho raw input không, và embedding có còn tương thích khi backbone thay đổi không?

Lưu embedding giảm chi phí dữ liệu nhưng có rủi ro: nếu encoder thay đổi, embedding cũ có thể không còn nằm trong cùng không gian biểu diễn. Cần kiểm soát version encoder và cách sử dụng embedding.

### 6.4. Generative replay

Nếu không thể lưu raw examples nhưng có generator phù hợp, có thể tạo pseudo-samples từ phân phối cũ rồi trộn với dữ liệu mới. Đây là generative replay.

Quy trình khái quát:

1. Lưu generator/teacher đại diện cho dữ liệu cũ.
2. Sinh pseudo-samples cho các lớp/domain trước đó.
3. Gán nhãn hoặc giữ condition tương ứng.
4. Trộn pseudo-samples với dữ liệu mới để cập nhật model.
5. Đánh giá độ trung thực và độ đa dạng của replay samples.

Generative replay có thể tích lũy sai số: generator cũ không hoàn hảo, và pseudo-samples có thể bỏ sót các mode quan trọng. Cần theo dõi chất lượng replay thay vì giả định dữ liệu sinh tương đương dữ liệu thật.

### 6.5. Ví dụ loss kết hợp replay

Giả sử batch mới là \((x_n,y_n)\), batch replay là \((x_m,y_m)\). Với classifier:

\[
\mathcal{L}_{new}
=\operatorname{CE}(f_\theta(x_n),y_n),
\]

\[
\mathcal{L}_{replay}
=\operatorname{CE}(f_\theta(x_m),y_m).
\]

Tổng loss:

\[
\mathcal{L}
=\mathcal{L}_{new}+\lambda_r\mathcal{L}_{replay}.
\]

Nếu batch size mới và replay khác nhau, hãy xác định rõ reduction và weighting để nhóm nhiều mẫu hơn không vô tình chi phối gradient.

## 7. Regularization dựa trên độ quan trọng của tham số

Ý tưởng chung là không cho phép tham số quan trọng đối với nhiệm vụ cũ thay đổi quá nhiều. Gọi \(\theta^*\) là tham số sau khi học task cũ và \(\Omega_i\) là importance của tham số thứ \(i\):

\[
\boxed{
\mathcal{L}_{total}
=\mathcal{L}_{new}
+\frac{\lambda}{2}
\sum_i\Omega_i(\theta_i-\theta_i^*)^2.
}
\]

Tham số có \(\Omega_i\) lớn chịu penalty mạnh hơn khi rời khỏi giá trị cũ. Tham số ít quan trọng có thể thích nghi tự do hơn.

### 7.1. Elastic Weight Consolidation (EWC)

EWC ước lượng importance bằng diagonal Fisher information matrix. Với tham số \(\theta_i\), một ước lượng thường dùng:

\[
F_i\approx
\mathbb{E}_{(x,y)\sim\mathcal{D}_{old}}
\left[
\left(
\frac{\partial}{\partial\theta_i}
\log p_\theta(y\mid x)
\right)^2
\right]_{\theta=\theta^*}.
\]

Fisher diagonal đo độ nhạy của log-likelihood theo từng tham số. Tham số có Fisher lớn được xem là quan trọng đối với dự đoán cũ.

EWC thêm penalty:

\[
\mathcal{L}_{EWC}
=\mathcal{L}_{new}
+\frac{\lambda}{2}
\sum_iF_i(\theta_i-\theta_i^*)^2.
\]

**Cách diễn giải:** nếu thay đổi một tham số làm ảnh hưởng mạnh đến likelihood trên dữ liệu cũ, EWC cố giữ tham số đó gần giá trị đã học.

### 7.2. Online EWC

Nếu có nhiều task, lưu riêng một Fisher và anchor cho mỗi task có thể tốn bộ nhớ. Online EWC hợp nhất thông tin importance qua các task, thường bằng cách cập nhật một precision/Fisher tích lũy và một anchor gần nhất.

Một dạng cập nhật minh họa:

\[
F^{(t)}_{\mathrm{online}}
=\gamma F^{(t-1)}_{\mathrm{online}}+F_t,
\]

với \(\gamma\) là hệ số decay. Chi tiết consolidation phụ thuộc biến thể; cần ghi rõ cách ước lượng Fisher, decay và anchor được sử dụng.

### 7.3. Synaptic Intelligence (SI)

SI ước lượng mức quan trọng của tham số từ đóng góp của nó trong suốt quỹ đạo tối ưu. Trực giác là tham số nào tạo ra nhiều cải thiện loss trong quá trình học task cũ thì cần được bảo vệ hơn.

Một cách tính importance cho tham số \(i\) có dạng:

\[
\Omega_i
=\frac{-\sum_t g_i^{(t)}\Delta\theta_i^{(t)}}
{(\theta_i-\theta_i^*)^2+\xi},
\]

trong đó \(g_i^{(t)}\) là gradient theo quy ước SI, \(\Delta\theta_i^{(t)}\) là thay đổi tham số trong bước \(t\), \(\xi\) là hằng số ổn định. Các implementation SI có thể khác nhau về dấu, tích lũy và chuẩn hóa; importance cuối cùng thường được giới hạn để không âm.

### 7.4. Memory Aware Synapses (MAS)

MAS ước lượng importance dựa trên độ nhạy của output model theo tham số, không nhất thiết cần nhãn. Với output \(f_\theta(x)\), importance có thể liên quan đến:

\[
\Omega_i
\propto
\mathbb{E}_{x\sim\mathcal{D}_{old}}
\left[
\left\|
\frac{\partial f_\theta(x)}{\partial\theta_i}
\right\|
\right].
\]

Ý tưởng là bảo vệ tham số mà thay đổi nhỏ có thể làm output trên dữ liệu cũ thay đổi đáng kể.

### 7.5. So sánh EWC, SI và MAS

| Phương pháp | Cách ước lượng importance | Điểm mạnh | Giới hạn |
|---|---|---|---|
| EWC | Fisher information, thường diagonal | Có diễn giải gần Bayesian/Laplace | Xấp xỉ diagonal bỏ qua tương quan tham số |
| SI | Đóng góp tham số trong quá trình tối ưu | Không cần lưu toàn bộ dữ liệu cũ sau khi tính importance | Phụ thuộc quỹ đạo và chi tiết implementation |
| MAS | Độ nhạy output theo tham số | Có thể dùng không cần label | Phụ thuộc output representation và dữ liệu dùng để ước lượng |

Các phương pháp này không tự động bảo đảm không quên. Nếu \(\lambda\) quá nhỏ, forgetting vẫn xảy ra; nếu quá lớn, mô hình không học được task mới.

## 8. Knowledge distillation: Learning without Forgetting

Learning without Forgetting (LwF) dùng mô hình cũ làm teacher để hướng dẫn mô hình mới giữ lại một phần hành vi đã học, ngay cả khi không còn truy cập raw data cũ.

Gọi:

- \(f_{\theta^*}\): teacher trước khi cập nhật.
- \(f_\theta\): student đang được fine-tune.
- \(x\): input có sẵn trong dữ liệu mới.

Teacher và student cùng dự đoán trên input mới. Student được huấn luyện để vừa học nhãn mới vừa giữ phân phối output của teacher trên những output/task cũ.

### 8.1. Distillation loss

Với logits \(z^{old}\) từ teacher và \(z^{new}\) từ student, soft targets ở temperature \(T\):

\[
p^{old}_T=\operatorname{softmax}(z^{old}/T),
\qquad
p^{new}_T=\operatorname{softmax}(z^{new}/T).
\]

Distillation loss:

\[
\mathcal{L}_{KD}
=T^2D_{\mathrm{KL}}
(p^{old}_T\|p^{new}_T).
\]

Hệ số \(T^2\) thường được dùng để cân bằng scale gradient khi thay đổi temperature. Temperature lớn tạo phân phối mềm hơn, thể hiện tương quan giữa các lớp thay vì chỉ nhấn mạnh lớp có xác suất cao nhất.

### 8.2. Kết hợp với loss nhiệm vụ mới

\[
\mathcal{L}_{LwF}
=\mathcal{L}_{new}
+\lambda_{KD}\mathcal{L}_{KD}.
\]

Trong class-incremental learning, distillation thường áp dụng trên logits của các lớp cũ, còn cross-entropy áp dụng trên nhãn mới theo global label mapping. Cần xác định rõ head nào được teacher/student chia sẻ và lớp nào có trong từng output.

### 8.3. Giới hạn của LwF

- Teacher chỉ được đánh giá trên input mới; nó có thể không đại diện tốt cho phân phối dữ liệu cũ.
- Nếu input mới khác xa dữ liệu cũ, teacher output trên input mới có thể không chứa đủ thông tin để bảo vệ task cũ.
- Nếu label space hoặc output head thay đổi, cần ánh xạ logits cũ/mới chính xác.
- Distillation có thể giữ cả sai lầm hoặc bias của teacher.

LwF hữu ích khi dữ liệu cũ không thể lưu hoặc truy cập, nhưng không thay thế hoàn toàn replay khi cần giữ coverage trên các vùng dữ liệu cũ.

## 9. Freeze, adapters và parameter isolation

Thay vì cố bảo vệ mọi tham số dùng chung, có thể giới hạn phần mô hình được phép thay đổi khi học task mới.

### 9.1. Freeze backbone

Đóng băng một phần hoặc toàn bộ backbone, chỉ cập nhật classifier head hoặc một số layer cuối:

- Giảm số tham số có thể thay đổi, từ đó giảm nguy cơ phá vỡ biểu diễn cũ.
- Giảm compute và memory cho optimizer.
- Phù hợp khi feature extractor pretrained đã đủ tổng quát.
- Có thể không thích nghi đủ nếu domain mới rất khác hoặc cần feature mới.

Một lựa chọn trung gian là unfreeze dần các layer cuối khi validation cho thấy head-only tuning chưa đủ.

### 9.2. Discriminative learning rates

Dùng learning rate khác nhau theo layer:

- Layer đầu gần input thường có learning rate thấp hơn vì chứa feature tương đối tổng quát.
- Layer cuối hoặc task head có learning rate cao hơn để thích nghi với nhiệm vụ mới.
- Với backbone rất nhạy, có thể chỉ cập nhật normalization/adapters trước khi mở thêm weights.

Đây là heuristic, không phải quy luật cho mọi kiến trúc. Cần xác nhận bằng validation trên cả old và new tasks.

### 9.3. Adapters và LoRA

Adapter thêm các module nhỏ vào backbone pretrained, chỉ huấn luyện tham số adapter (và có thể head). LoRA biểu diễn cập nhật trọng số dưới dạng low-rank:

\[
W'=W+\Delta W,
\qquad
\Delta W=BA,
\]

trong đó \(A,B\) có rank nhỏ so với kích thước đầy đủ của \(W\). Base weights có thể được giữ cố định, còn mỗi task/domain có adapter hoặc LoRA parameters riêng.

Ưu điểm:

- Giảm số tham số phải cập nhật.
- Dễ lưu phiên bản/task-specific parameters.
- Có thể chuyển đổi adapter theo domain hoặc nhiệm vụ.
- Giảm can thiệp trực tiếp vào backbone dùng chung.

Giới hạn:

- Adapter vẫn có thể gây forgetting nếu được chia sẻ và tiếp tục cập nhật.
- Lưu nhiều adapter làm tăng chi phí quản lý/routing.
- Chọn sai rank hoặc vị trí adapter có thể giảm khả năng thích nghi.
- Inference có thể cần chọn task/domain adapter phù hợp.

### 9.4. Task-specific heads và parameter isolation

Có thể dùng backbone chung nhưng giữ head riêng cho mỗi task, hoặc cấp một tập tham số riêng cho mỗi task. Progressive networks mở rộng kiến trúc theo task và dùng lateral connections từ các cột cũ sang cột mới.

Phương pháp này hạn chế việc task mới ghi đè tham số cũ, nhưng model size có thể tăng theo số task. Trong class-incremental setting, nếu inference không biết task ID, hệ thống vẫn cần cơ chế chọn head hoặc gộp logits phù hợp.

### 9.5. So sánh các mức cập nhật

| Cách cập nhật | Tham số được phép thay đổi | Nguy cơ forgetting | Khả năng thích nghi |
|---|---|---|---|
| Full fine-tuning | Toàn bộ backbone và head | Có thể cao | Cao |
| Partial fine-tuning | Một số layer cuối và head | Trung bình, tùy layer | Trung bình đến cao |
| Linear probing | Chỉ classifier head | Thường thấp hơn ở backbone | Thấp hơn |
| Adapter/LoRA | Tham số bổ sung hoặc low-rank | Thường giảm trên base weights | Trung bình đến cao |
| Separate head/branch | Head/branch riêng | Thấp giữa các head | Cao theo task, tăng model size |

Không thể suy ra mức forgetting chỉ từ số tham số được mở khóa. Một layer nhỏ nhưng rất quan trọng vẫn có thể gây regression lớn nếu bị cập nhật mạnh.

## 10. Cài đặt một số chiến lược bằng PyTorch

Các đoạn code dưới đây là skeleton cho classifier trả logits. Chúng minh họa cách ghép objective và cần điều chỉnh theo model, label mapping, dataset và cách tổ chức buffer thực tế.

### 10.1. Ước lượng diagonal Fisher cho EWC

Ví dụ dùng empirical Fisher: lấy gradient của log-probability tại nhãn thật trên dữ liệu cũ, bình phương gradient rồi lấy trung bình theo mẫu.

```python
import torch
import torch.nn.functional as F

def estimate_diag_fisher(model, old_loader, device):
    model.eval()
    fisher = {
        name: torch.zeros_like(param, device=device)
        for name, param in model.named_parameters()
        if param.requires_grad
    }
    num_samples = 0

    for x, y in old_loader:
        x = x.to(device)
        y = y.to(device)

        # Per-example gradients avoid squaring a batch-summed gradient.
        for index in range(x.size(0)):
            model.zero_grad(set_to_none=True)
            logits = model(x[index:index + 1])
            log_prob = F.log_softmax(logits, dim=-1)[0, y[index]]
            log_prob.backward()

            for name, param in model.named_parameters():
                if name in fisher and param.grad is not None:
                    fisher[name] += param.grad.detach().square()
            num_samples += 1

    for name in fisher:
        fisher[name] /= max(num_samples, 1)

    params_star = {
        name: param.detach().clone()
        for name, param in model.named_parameters()
        if name in fisher
    }
    return fisher, params_star
```

Per-example gradient trong ví dụ rõ ràng nhưng tốn compute. Các implementation thực tế có thể dùng vectorization, sampling hoặc approximation khác. Empirical Fisher trên nhãn thật là một ước lượng; nó không đồng nhất với mọi cách tính Fisher kỳ vọng dưới model distribution.

### 10.2. EWC penalty trong training

```python
def ewc_penalty(model, fisher, params_star):
    penalty = torch.zeros((), device=next(model.parameters()).device)
    for name, param in model.named_parameters():
        if name in fisher:
            penalty = penalty + (
                fisher[name] * (param - params_star[name]).pow(2)
            ).sum()
    return penalty

# During fine-tuning on new data:
logits = model(x_new)
loss_new = F.cross_entropy(logits, y_new)
loss = loss_new + 0.5 * ewc_lambda * ewc_penalty(
    model, fisher, params_star
)

optimizer.zero_grad(set_to_none=True)
loss.backward()
optimizer.step()
```

`fisher` và `params_star` phải tương ứng đúng với phiên bản model sau khi học task cũ. Khi lưu checkpoint, cần lưu cả hai cùng model weights, kiến trúc và phiên bản preprocessing.

### 10.3. Replay loss

Giả sử `memory.sample(batch_size)` trả batch cũ. Có thể tính riêng hai loss:

```python
for x_new, y_new in new_loader:
    x_new, y_new = x_new.to(device), y_new.to(device)
    x_old, y_old = memory.sample(x_new.size(0))
    x_old, y_old = x_old.to(device), y_old.to(device)

    logits_new = model(x_new)
    logits_old = model(x_old)

    loss_new = F.cross_entropy(logits_new, y_new)
    loss_replay = F.cross_entropy(logits_old, y_old)
    loss = loss_new + replay_weight * loss_replay

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
```

Trong class-incremental learning, logits và label của batch replay phải dùng cùng global class mapping như batch mới. Nếu có class weights hoặc sample weights, áp dụng nhất quán và báo rõ.

### 10.4. Distillation loss kiểu LwF

Giả sử teacher chỉ có logits cho các lớp cũ, còn student có logits cho cả lớp cũ và mới; các lớp cũ nằm ở đầu output của student:

```python
import torch.nn.functional as F

temperature = 2.0
lambda_kd = 1.0

teacher.eval()
with torch.no_grad():
    teacher_logits = teacher(x_new)

student_logits = student(x_new)
student_old_logits = student_logits[:, :num_old_classes]

distill_loss = F.kl_div(
    F.log_softmax(student_old_logits / temperature, dim=1),
    F.softmax(teacher_logits / temperature, dim=1),
    reduction="batchmean",
) * (temperature ** 2)

new_task_loss = F.cross_entropy(student_logits, y_global)
loss = new_task_loss + lambda_kd * distill_loss
```

Đây là một cấu hình minh họa. Trong class-incremental learning, target CE và distillation mask phải được thiết kế theo label space thực tế; không mặc định teacher và student luôn có cùng số lớp hoặc cùng thứ tự logits.

## 11. Kết hợp nhiều biện pháp

Trong hệ thống thực tế, thường kết hợp một số kỹ thuật thay vì dựa vào một penalty duy nhất.

### 11.1. Replay + regularization

Replay cung cấp dữ liệu cũ trực tiếp; EWC/SI/MAS bảo vệ tham số quan trọng. Hai cách tác động ở hai mức khác nhau:

\[
\mathcal{L}
=\mathcal{L}_{new}
+\lambda_r\mathcal{L}_{replay}
+\frac{\lambda_e}{2}
\sum_i\Omega_i(\theta_i-\theta_i^*)^2.
\]

Replay giúp mô hình quan sát lại những ví dụ cũ; regularization hạn chế thay đổi một số weights. Cần tune riêng \(\lambda_r\) và \(\lambda_e\), vì cả hai quá mạnh đều có thể làm giảm plasticity.

### 11.2. Replay + distillation

Có thể dùng nhãn thật của memory samples cùng teacher logits trên dữ liệu mới. Cách này vừa giữ khả năng dự đoán trên các ví dụ cũ, vừa duy trì tương quan output mà teacher đã học.

### 11.3. Partial fine-tuning + replay

Với backbone lớn, có thể freeze các layer đầu, fine-tune layer cuối/adapters, và dùng replay để duy trì old-task performance. Cấu hình này thường tiết kiệm compute hơn full fine-tuning trên toàn bộ weights.

### 11.4. Không cộng tất cả kỹ thuật một cách máy móc

Mỗi kỹ thuật thêm một ràng buộc, chi phí hoặc giả định. Bắt đầu bằng baseline, xác định kiểu forgetting, rồi thêm từng biện pháp và đo tác động. Nếu nhiều kỹ thuật được bật cùng lúc, khó biết thành phần nào thực sự hữu ích.

## 12. Chọn chiến lược theo ràng buộc

| Bối cảnh | Chiến lược khởi đầu nên thử | Lý do và lưu ý |
|---|---|---|
| Được phép lưu một ít dữ liệu cũ | Balanced replay | Có tín hiệu trực tiếp từ phân phối cũ; kiểm soát buffer/privacy |
| Không lưu raw data nhưng còn teacher | LwF distillation | Giữ output behavior trên input mới; teacher có thể thiếu coverage |
| Không có old data, muốn giữ backbone | Freeze/partial fine-tuning hoặc adapters | Hạn chế cập nhật weights dùng chung; có thể under-adapt |
| Nhiều task khác biệt và có task ID | Task-specific heads/adapters | Cô lập một phần tham số; tăng chi phí routing/storage |
| Nhiều task liên tục, memory hạn chế | EWC/SI/MAS hoặc online variants | Lưu importance thay cho raw examples; penalty cần tune |
| Domain drift nhẹ, nhãn không đổi | Replay nhỏ + learning rate thấp | Duy trì old domain trong khi thích nghi domain mới |
| Class-incremental, inference không biết task | Replay cân bằng + đánh giá global label space | Cần giải quyết class competition và calibration |
| Dữ liệu cũ nhạy cảm hoặc bị giới hạn pháp lý | Distillation, importance regularization hoặc synthetic replay đã kiểm định | Phải xác minh chính sách lưu trữ và rủi ro memorization |

Đây là các điểm khởi đầu, không phải thứ hạng cố định. Ví dụ, replay không phù hợp nếu policy cấm lưu mẫu, còn adapter không tự giải quyết class-incremental inference nếu hệ thống không biết adapter nào cần dùng.

## 13. Quy trình cập nhật mô hình có kiểm soát

### 13.1. Trước khi cập nhật

1. **Đóng băng baseline:** lưu checkpoint hiện tại, code version, preprocessing, label mapping và metric.
2. **Tạo evaluation suites:** giữ test sets cho các task/domain cũ và tập validation cho dữ liệu mới.
3. **Xác định phạm vi thay đổi:** dữ liệu mới thêm class, đổi domain, đổi nhãn hay đổi nhiệm vụ?
4. **Kiểm tra dữ liệu:** schema, duplicates, leakage, class balance và label quality.
5. **Chọn chiến lược:** replay, EWC, LwF, adapters hoặc kết hợp dựa trên quyền truy cập dữ liệu và ngân sách.

### 13.2. Trong khi cập nhật

- Log loss mới, replay/distillation/regularization losses riêng biệt.
- Theo dõi gradient norms và learning rates theo layer.
- Đánh giá định kỳ trên old/new validation suites.
- Lưu checkpoint theo metric tổng thể và ràng buộc regression.
- Kiểm tra per-class/domain metrics, không chỉ average accuracy.

### 13.3. Sau khi cập nhật

1. So sánh model mới với baseline trên toàn bộ evaluation suites.
2. Tính average accuracy, forgetting và BWT khi có nhiều task.
3. Kiểm tra calibration, latency, memory và compatibility.
4. Kiểm thử các trường hợp cũ có rủi ro cao.
5. Chỉ phát hành nếu các tiêu chí chấp nhận được thỏa mãn.
6. Giữ khả năng rollback về checkpoint trước nếu production metrics suy giảm.

### 13.4. Đặt ngưỡng regression

Một chính sách có thể yêu cầu:

- Metric tổng thể không giảm quá ngưỡng cho phép.
- Không task/class quan trọng nào giảm vượt ngưỡng riêng.
- Metric trên dữ liệu mới đạt mức tối thiểu.
- Latency và memory nằm trong giới hạn triển khai.

Không dùng một ngưỡng accuracy duy nhất cho mọi task. Với task mất cân bằng, recall của lớp hiếm hoặc false-negative rate có thể quan trọng hơn accuracy tổng thể.

## 14. Thiết kế thí nghiệm để kiểm tra forgetting

### 14.1. Các baseline nên có

- **Fine-tune sequential không mitigation:** baseline để đo mức forgetting tự nhiên.
- **Joint training:** huấn luyện trên dữ liệu cũ và mới cùng lúc nếu được phép; đây thường là tham chiếu hữu ích, nhưng có thể không khả thi trong continual learning.
- **Replay:** đánh giá lợi ích của dữ liệu cũ được giữ lại.
- **Regularization/distillation:** so sánh lợi ích khi không dùng raw old data.
- **Adapter/freeze:** đo trade-off giữa stability, plasticity và model size.

### 14.2. Giữ protocol nhất quán

- Dùng cùng model initialization và data order khi so sánh nếu có thể.
- Dùng cùng số update hoặc compute budget.
- Dùng cùng preprocessing, label mapping và evaluation sets.
- Dùng nhiều random seeds khi kết quả nhạy với thứ tự task.
- Báo buffer size, số mẫu/task, EWC coefficient, distillation temperature và adapter rank.
- Không chọn hyperparameters bằng test sets cũ/mới.

### 14.3. Báo cáo kết quả

Một bảng báo cáo tối thiểu:

| Phương pháp | Task 1 | Task 2 | Task 3 | Average accuracy | Avg. forgetting | Model/storage cost |
|---|---:|---:|---:|---:|---:|---|
| Sequential fine-tune | — | — | — | — | — | — |
| Replay | — | — | — | — | — | — |
| EWC | — | — | — | — | — | — |
| LwF | — | — | — | — | — | — |
| Adapter/LoRA | — | — | — | — | — | — |

Các dấu gạch là chỗ điền kết quả thực nghiệm, không phải giá trị giả định. Cần nêu rõ metric là accuracy, F1 hay một chỉ số khác.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ đánh giá task mới | Không phát hiện regression cũ | Duy trì old-task evaluation suite |
| Chỉ nhìn average accuracy | Một lớp/domain quan trọng có thể suy giảm bị che khuất | Báo per-task/per-class metrics |
| Fine-tune chỉ trên dữ liệu mới | Gradient không có tín hiệu giữ kiến thức cũ | Replay, distillation hoặc regularization |
| Replay buffer chỉ chứa mẫu mới nhất | Buffer không đại diện lịch sử | Reservoir, class-balanced hoặc diversity sampling |
| Replay mất cân bằng class | Class phổ biến lấn át lớp cũ hiếm | Giới hạn số mẫu theo class/domain |
| EWC lambda quá lớn | Mô hình không học được nhiệm vụ mới | Tune lambda trên validation và đo plasticity |
| EWC dùng Fisher/anchor sai checkpoint | Penalty bảo vệ tham số không đúng phiên bản | Lưu đồng bộ model, Fisher và anchor |
| Distillation dùng logits sai mapping | Student học target lệch lớp | Kiểm tra class order, mask và head dimensions |
| Teacher yếu trên dữ liệu mới | LwF giữ tín hiệu sai hoặc thiếu thông tin | Đánh giá teacher coverage, bổ sung replay nếu được |
| Freeze quá nhiều layer | Under-adaptation trên domain mới | Mở dần layer hoặc dùng adapters |
| Chỉ dùng adapter nhưng routing sai | Inference chọn nhầm nhánh/task | Kiểm tra task/domain identification |
| Đổi preprocessing cùng lúc fine-tune | Không xác định được nguồn regression | Version hóa pipeline và ablation riêng |
| Không lưu baseline checkpoint | Không thể đo mức suy giảm hoặc rollback | Lưu checkpoint và metric trước cập nhật |
| Chọn model chỉ theo new-task metric | Phát hành model làm hỏng chức năng cũ | Dùng acceptance criteria cho old/new suites |

## 16. Bài tập tự luyện

**Câu 1 — Định nghĩa.** Catastrophic forgetting là gì? Vì sao hiện tượng này thường xuất hiện khi fine-tune tuần tự trên dữ liệu mới?

**Câu 2 — Stability/plasticity.** Giải thích sự đánh đổi giữa stability và plasticity. Nêu một trường hợp quá ổn định và một trường hợp quá linh hoạt.

**Câu 3 — Gradient interference.** Nếu cosine similarity giữa \(g_{old}\) và \(g_{new}\) âm, điều đó gợi ý điều gì?

**Câu 4 — Accuracy matrix.** Sau ba task, accuracy là task 1: 70%, task 2: 86%, task 3: 91%. Tính average accuracy sau task 3.

**Câu 5 — Forgetting.** Task 1 từng đạt 92% và hiện còn 70%; task 2 từng đạt 89% và hiện còn 86%. Tính forgetting trung bình trên hai task cũ.

**Câu 6 — EWC.** Viết EWC penalty và giải thích vai trò của Fisher importance cùng hệ số \(\lambda\).

**Câu 7 — Replay.** Vì sao memory buffer class-balanced có thể tốt hơn buffer chỉ giữ các mẫu mới nhất?

**Câu 8 — LwF.** LwF giữ kiến thức cũ bằng cách nào khi không có raw old data? Nêu một giới hạn quan trọng.

**Câu 9 — Adapters.** Vì sao adapter/LoRA có thể giảm can thiệp vào backbone? Chi phí mới nào có thể phát sinh?

**Câu 10 — Thí nghiệm.** Đề xuất một protocol so sánh sequential fine-tuning, replay và EWC trên ba task.

### Đáp án tự đối chiếu

1. Là suy giảm hiệu năng trên nhiệm vụ đã học sau khi cập nhật cho nhiệm vụ mới. Fine-tuning chỉ tối ưu loss mới nên gradient có thể thay đổi weights quan trọng cho dữ liệu cũ.
2. Stability giữ kiến thức cũ; plasticity học kiến thức mới. Stability quá cao khiến mô hình không thích nghi domain mới; plasticity quá cao có thể làm accuracy task cũ giảm mạnh.
3. Hai gradient có xu hướng xung đột tại batch/checkpoint đang xét: bước giảm loss mới có thể làm tăng loss cũ.
4. \((70+86+91)/3=82.33\%\).
5. Forgetting task 1 là \(92-70=22\) điểm phần trăm; task 2 là \(89-86=3\) điểm phần trăm; trung bình là \(12.5\) điểm phần trăm.
6. \(\mathcal{L}_{EWC}=\mathcal{L}_{new}+\frac{\lambda}{2}\sum_iF_i(\theta_i-\theta_i^*)^2\). Fisher đo importance; \(\lambda\) điều chỉnh mức bảo vệ so với khả năng học task mới.
7. Buffer class-balanced tránh lớp phổ biến chiếm toàn bộ memory và giữ được ví dụ đại diện cho các lớp cũ.
8. Teacher tạo soft targets trên input mới; student học nhãn mới đồng thời khớp output cũ. Giới hạn: teacher có thể không đại diện tốt trên input mới vì không còn thấy phân phối dữ liệu cũ.
9. Adapter/LoRA giữ base weights cố định và chỉ cập nhật tham số bổ sung/low-rank. Chi phí có thể là storage cho nhiều adapters, routing và latency inference.
10. Dùng cùng initialization, task order, data split, preprocessing và compute budget; đánh giá sau từng task trên test sets của tất cả task đã học; báo accuracy matrix, average accuracy, forgetting, BWT, buffer size, EWC lambda và nhiều seeds; chọn hyperparameters bằng validation.

## Ghi nhớ

- Catastrophic forgetting là suy giảm hiệu năng trên nhiệm vụ cũ sau khi cập nhật mô hình bằng nhiệm vụ/dữ liệu mới.
- Cần cân bằng stability (giữ kiến thức) và plasticity (học kiến thức mới).
- Phân biệt forgetting với overfitting, domain shift, class imbalance, label drift và thay đổi preprocessing.
- Đánh giá trên từng task/domain cũ và mới; dùng accuracy matrix, average accuracy, forgetting measure và BWT khi phù hợp.
- Replay đưa dữ liệu cũ vào quá trình cập nhật; buffer cần đại diện và tuân thủ privacy/storage constraints.
- EWC, SI và MAS bảo vệ tham số theo importance; hệ số regularization quá lớn có thể gây under-adaptation.
- LwF distill hành vi teacher trên input mới, nhưng bị giới hạn bởi độ bao phủ của teacher trên input đó.
- Freezing, adapters, LoRA và task-specific heads hạn chế thay đổi backbone nhưng có thể tăng chi phí quản lý/routing.
- Kết hợp kỹ thuật theo ràng buộc; không bật mọi penalty mà không có ablation.
- Mỗi lần cập nhật cần baseline checkpoint, evaluation suites, acceptance criteria và khả năng rollback.

Quản lý catastrophic forgetting là một phần thiết yếu của học chuyển giao khi mô hình phải tiếp tục phục vụ những nhiệm vụ đã học trong lúc thích nghi với dữ liệu mới. Đo lường regression trên các tập cũ, chọn cơ chế giữ kiến thức phù hợp và kiểm soát phát hành giúp mô hình tiến hóa mà vẫn duy trì độ tin cậy trong **AI_DEEP_LEARNING**.
