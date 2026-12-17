# Phát hiện bất thường bằng reconstruction error cùng các giới hạn

Autoencoder có thể học cách tái tạo dữ liệu đầu vào từ một biểu diễn nén. Khi huấn luyện chủ yếu trên dữ liệu bình thường, mô hình thường tái tạo tốt những mẫu giống phân phối đã học; một số mẫu bất thường có thể tạo reconstruction error lớn hơn. Ta có thể dùng sai số tái tạo làm **anomaly score**, rồi so sánh với một ngưỡng để gắn cờ mẫu cần kiểm tra.

Ý tưởng này hữu ích trong giám sát thiết bị, phát hiện giao dịch đáng ngờ, kiểm tra chất lượng sản phẩm, theo dõi log và phát hiện dữ liệu cảm biến bất thường. Tuy nhiên, reconstruction error không phải thước đo bất thường hoàn hảo. Autoencoder có thể tái tạo cả mẫu bất thường, hoặc tạo sai số cao cho một mẫu bình thường hiếm gặp. Chất lượng phát hiện phụ thuộc dữ liệu, cách huấn luyện, hàm mất mát, chuẩn hóa, ngưỡng và cách đánh giá.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài thuộc chương **Autoencoder**, tập trung vào phát hiện bất thường bằng reconstruction error và các giới hạn khi áp dụng trong hệ thống thực tế.

Sau bài học, người học có thể:

- Giải thích vì sao reconstruction error có thể dùng làm anomaly score.
- Chọn reconstruction loss phù hợp kiểu dữ liệu và phân phối feature.
- Huấn luyện autoencoder theo normal-only hoặc semi-supervised protocol.
- Hiệu chỉnh ngưỡng từ validation/calibration set theo mục tiêu vận hành.
- Đánh giá bằng ROC-AUC, PR-AUC, precision/recall, FPR và event-level metrics.
- Nhận diện các failure modes như anomaly reconstruction, rare-normal false positives và contamination.
- Thiết kế split chống leakage, xử lý class imbalance và data drift.
- Xây dựng pipeline PyTorch để tính score, chọn threshold và giám sát cảnh báo.

## 1. Bài toán phát hiện bất thường

### 1.1. Anomaly là gì?

Anomaly (bất thường) là quan sát có hành vi hoặc cấu trúc khác đáng kể so với điều được xem là bình thường trong bối cảnh ứng dụng. Một mẫu có thể bất thường về giá trị, quan hệ giữa các feature, thời gian xuất hiện, hoặc chuỗi sự kiện.

Ví dụ:

- Cảm biến rung của máy thường dao động trong một vùng; một mẫu có biên độ hoặc phổ tần bất thường có thể báo hiệu lỗi.
- Giao dịch có số tiền, thời điểm và quan hệ thiết bị khác với hành vi thông thường có thể cần điều tra.
- Ảnh sản phẩm có vết nứt hoặc thiếu linh kiện có thể khác các ảnh đạt chuẩn.
- Một dịch vụ thường có pattern request ổn định; burst latency hoặc lỗi hiếm có thể là dấu hiệu sự cố.

Không có định nghĩa anomaly độc lập với mục tiêu. Một giao dịch lớn có thể hợp lệ với khách hàng doanh nghiệp nhưng bất thường với tài khoản cá nhân. Vì vậy nhãn bất thường cần gắn với domain, thời điểm và chi phí của từng loại lỗi.

### 1.2. Ba thiết lập phổ biến

| Thiết lập | Dữ liệu train | Mục tiêu |
| --- | --- | --- |
| Unsupervised anomaly detection | Không có nhãn hoặc chỉ có dữ liệu chưa gắn nhãn | Tìm mẫu lệch khỏi cấu trúc/phân phối chung |
| One-class / normal-only | Chủ yếu hoặc chỉ có mẫu bình thường | Học vùng hành vi bình thường và phát hiện ngoại lệ |
| Semi-supervised / supervised | Có một phần nhãn anomaly và normal | Học score hoặc classifier tận dụng nhãn hiếm |

Autoencoder reconstruction thường được dùng trong normal-only hoặc unsupervised setting. Nếu có đủ nhãn bất thường đại diện và đáng tin cậy, cần so sánh với supervised classifier hoặc phương pháp kết hợp.

### 1.3. Point, contextual và collective anomalies

- **Point anomaly:** một quan sát riêng lẻ khác thường, ví dụ nhiệt độ vượt giới hạn vật lý.
- **Contextual anomaly:** giá trị chỉ bất thường trong một ngữ cảnh, ví dụ nhiệt độ 30°C bất thường vào ban đêm trong một quy trình cụ thể.
- **Collective anomaly:** một nhóm quan sát tạo thành pattern bất thường, dù từng điểm riêng lẻ không nổi bật, ví dụ chuỗi request có thứ tự hoặc tần suất đáng ngờ.

Autoencoder trên vector độc lập có thể phù hợp point anomalies. Contextual/collective anomalies thường cần đưa context, time window, sequence hoặc graph structure vào input và thiết kế score ở cấp phù hợp.

### 1.4. Vì sao dùng autoencoder?

Autoencoder gồm encoder \(f_\theta\) và decoder \(g_\phi\):

\[
\boldsymbol z=f_\theta(\boldsymbol x),\qquad
\hat{\boldsymbol x}=g_\phi(\boldsymbol z).
\]

Encoder nén input thành latent representation \(\boldsymbol z\); decoder tái tạo \(\hat{\boldsymbol x}\). Mô hình được tối ưu để reconstruction gần input:

\[
\mathcal L_{\mathrm{rec}}(\boldsymbol x,\hat{\boldsymbol x}).
\]

Nếu train chủ yếu trên normal samples, latent space và decoder có thể ưu tiên các pattern thường gặp. Mẫu khác distribution có thể khó tái tạo và nhận error cao. Đây là giả thuyết cần kiểm tra thực nghiệm, không phải bảo đảm toán học rằng anomaly luôn có error cao.

### 1.5. Pipeline tổng quát

~~~mermaid
flowchart TD
    A["Training data: mostly normal"] --> B["Preprocessing fitted on train"]
    B --> C["Train autoencoder"]
    C --> D["Normal validation / calibration"]
    D --> E["Choose threshold and operating point"]
    F["Incoming sample"] --> G["Same preprocessing"]
    G --> H["Encoder + decoder"]
    H --> I["Reconstruction error / anomaly score"]
    E --> J["Decision threshold"]
    I --> J
    J --> K["Flag / review / normal"]
~~~

Threshold selection và model training là hai bước khác nhau. Threshold cần được hiệu chỉnh bằng dữ liệu validation/calibration phù hợp với mục tiêu vận hành.

## 2. Reconstruction error thành anomaly score

### 2.1. Sai số tái tạo cơ bản

Với vector có \(D\) feature, Mean Squared Error (MSE):

\[
\operatorname{MSE}(\boldsymbol x,\hat{\boldsymbol x})
=\frac{1}{D}\sum_{j=1}^{D}(x_j-\hat x_j)^2.
\]

Mean Absolute Error (MAE):

\[
\operatorname{MAE}(\boldsymbol x,\hat{\boldsymbol x})
=\frac{1}{D}\sum_{j=1}^{D}|x_j-\hat x_j|.
\]

Anomaly score càng lớn thì mẫu càng khó được autoencoder tái tạo theo loss đã chọn. MSE phạt residual lớn mạnh hơn MAE; MAE ít nhạy hơn với một vài residual cực lớn.

### 2.2. Tổng hay trung bình?

MSE/MAE trung bình theo feature giúp score ít phụ thuộc số chiều. Tổng sai số:

\[
E_{\mathrm{sum}}(\boldsymbol x)
=\sum_{j=1}^{D}\ell_j(x_j,\hat x_j)
\]

phù hợp khi tổng mức sai lệch trên toàn bộ feature mang ý nghĩa. Với số chiều thay đổi giữa mẫu (ví dụ sequence có độ dài khác nhau), cần quy định rõ normalization theo số feature/time steps.

Không so trực tiếp score giữa hai pipeline nếu một bên dùng sum, bên kia dùng mean, hoặc số chiều và preprocessing khác nhau.

### 2.3. Per-feature residual

Một score tổng duy nhất có thể che mất feature gây bất thường. Nên lưu thêm residual từng feature:

\[
r_j(\boldsymbol x)=\ell_j(x_j,\hat x_j).
\]

Từ đó có thể giải thích vì sao mẫu bị flag: sensor nào lệch, thuộc tính nào không được tái tạo, hay time window nào tạo sai số lớn. Per-feature residual hỗ trợ điều tra nhưng không tự chứng minh quan hệ nhân quả.

### 2.4. Chuẩn hóa residual theo feature

Feature có scale lớn thường chi phối MSE. Có thể chuẩn hóa input bằng mean/std fit trên train:

\[
\tilde x_j=\frac{x_j-\mu_j}{\sigma_j+\epsilon}.
\]

Hoặc chuẩn hóa residual bằng độ biến thiên reconstruction error của feature trên normal calibration:

\[
\tilde r_j=\frac{r_j}{s_j+\epsilon},
\]

với \(s_j\) là scale ước lượng trên normal data. Phải xác định rõ cách xử lý feature có variance gần 0, missing values và outliers trong calibration.

### 2.5. Weighted reconstruction score

Nếu feature có tầm quan trọng khác nhau:

\[
E_w(\boldsymbol x)
=\sum_{j=1}^{D}w_j\ell_j(x_j,\hat x_j),
\qquad w_j\geq0.
\]

Weights có thể phản ánh domain costs hoặc được học trên validation. Nếu tự đặt weights theo kết quả test, sẽ gây test leakage. Weighted score cần được so với baseline không trọng số và kiểm tra độ nhạy theo từng weight.

### 2.6. Reconstruction loss theo loại dữ liệu

| Kiểu feature | Loss thường dùng | Lưu ý |
| --- | --- | --- |
| Continuous, đã chuẩn hóa | MSE / Gaussian NLL | MSE tương đương Gaussian likelihood với variance cố định |
| Continuous, nhiều outlier | MAE / Huber | Ít bị chi phối bởi residual cực lớn |
| Binary | Binary cross-entropy | Decoder output logits; dùng BCEWithLogits |
| Categorical | Cross-entropy theo feature | Mỗi categorical field có head/vocabulary phù hợp |
| Count | Poisson hoặc Negative Binomial NLL | Xem xét overdispersion và zero inflation |
| Image | Pixel MSE, L1, perceptual hoặc likelihood | Pixel loss có thể bỏ qua sai khác ngữ nghĩa |
| Sequence | Masked timestep loss | Không tính padding vào score |

Loss phải phù hợp với likelihood/scale của dữ liệu. Dùng MSE cho mọi kiểu feature có thể khiến score bị sai lệch hoặc không diễn giải được.

### 2.7. Gaussian negative log-likelihood

Nếu decoder dự đoán mean \(\mu_j(\boldsymbol z)\) và variance \(\sigma_j^2(\boldsymbol z)\), reconstruction score có thể dùng Gaussian negative log-likelihood:

\[
E_{\mathrm{NLL}}(\boldsymbol x)
=\frac12\sum_j
\left[
\log(2\pi\sigma_j^2)
+\frac{(x_j-\mu_j)^2}{\sigma_j^2}
\right].
\]

Mô hình variance cao có thể xem residual lớn là ít bất thường hơn; đồng thời log-variance term phạt việc dự đoán variance quá lớn. Cần ràng buộc variance dương và kiểm tra calibration. Nếu decoder variance không ổn định, NLL có thể tạo score khó dùng.

### 2.8. Sequence reconstruction score

Với chuỗi \(X\in\mathbb R^{T\times D}\), có thể tính:

\[
E(X)=\frac{1}{TD}\sum_{t=1}^{T}\sum_{j=1}^{D}
\ell(x_{t,j},\hat x_{t,j}).
\]

Ngoài score toàn chuỗi, có thể dùng window score hoặc timestep score:

\[
e_t=\frac{1}{D}\sum_{j=1}^{D}\ell(x_{t,j},\hat x_{t,j}).
\]

Window/point scoring hữu ích khi anomaly ngắn bị pha loãng trong chuỗi dài. Ngược lại, collective anomaly có thể cần score tổng hợp trên cả đoạn thay vì flag từng timestep độc lập.

## 3. Huấn luyện autoencoder trên dữ liệu bình thường

### 3.1. Normal-only training

Trong thiết lập one-class, train set nên đại diện cho hành vi bình thường. Mục tiêu:

\[
\min_{\theta,\phi}
\mathbb E_{\boldsymbol x\sim P_{\mathrm{normal}}}
\left[
\mathcal L_{\mathrm{rec}}
(\boldsymbol x,g_\phi(f_\theta(\boldsymbol x)))
\right].
\]

Nếu train set chứa anomaly, mô hình có thể học tái tạo một phần các anomaly đó. Đây gọi là contamination. Một số anomaly hiếm vẫn có thể không ảnh hưởng đáng kể, nhưng contamination cao hoặc có pattern lặp lại có thể làm giảm khả năng phát hiện.

### 3.2. Train/validation/calibration/test

Nên tách rõ:

- **Train:** fit autoencoder và preprocessing.
- **Validation:** chọn kiến trúc, latent dimension, regularization, epoch và các hyperparameters.
- **Calibration:** chọn threshold/operating point nếu tách riêng được.
- **Test:** đánh giá cuối cùng sau khi đã cố định model và threshold.

Nếu dữ liệu có thời gian hoặc entity, split theo thời gian/entity để phản ánh triển khai. Không random split các cửa sổ chồng lấp của cùng một recording sang nhiều split.

### 3.3. Contamination trong train data

Train data “không có nhãn” không đồng nghĩa toàn bộ mẫu đều normal. Cần ước lượng contamination qua:

- Audit thủ công các mẫu có score cao.
- Kiểm tra nguồn, thời điểm, thiết bị hoặc nhóm tạo ra các outliers.
- So sánh với rule/physical constraints.
- Kiểm tra cluster hoặc duplicate bất thường.

Có thể lặp quy trình: train baseline, rà soát high-score samples, loại bỏ lỗi dữ liệu đã xác nhận và train lại. Không tự động loại mọi high-score sample vì có thể loại mất rare-normal modes.

### 3.4. Dữ liệu bình thường đa chế độ

Normal behavior có thể gồm nhiều chế độ hợp lệ: máy chạy idle/load, mùa vụ, ngày/đêm, người dùng mới/cũ. Một autoencoder đơn có thể tái tạo tốt mode phổ biến nhưng gắn cờ mode hiếm. Cách xử lý:

- Đưa context/operating mode vào input.
- Train trên dữ liệu normal bao phủ các mode.
- Dùng model/threshold theo nhóm nếu nhóm được xác định trước.
- So sánh mixture/cluster-conditioned model.
- Đánh giá FPR riêng theo mode.

Không được xem mọi rare pattern là anomaly chỉ vì nó ít xuất hiện.

### 3.5. Capacity và bottleneck

Nếu autoencoder quá mạnh (latent dimension lớn, skip connections, decoder nhiều tham số), nó có thể học gần identity mapping và tái tạo cả anomaly. Nếu quá yếu, nó có thể tái tạo kém cả normal samples, làm FPR cao.

Latent bottleneck, denoising, sparsity hoặc regularization có thể khuyến khích học cấu trúc normal, nhưng không đảm bảo anomaly reconstruction error cao. Chọn capacity bằng validation và anomaly examples nếu có.

### 3.6. Undercomplete và overcomplete autoencoder

- **Undercomplete:** latent dimension nhỏ hơn input dimension, buộc mô hình nén thông tin.
- **Overcomplete:** latent dimension bằng/lớn hơn input; cần regularization hoặc objective khác để tránh identity mapping.

Undercomplete không tự động phát hiện anomaly: mạng phi tuyến đủ mạnh vẫn có thể học manifold phức tạp. Overcomplete cũng có thể hoạt động nếu denoising/sparsity/contractive constraint tạo inductive bias phù hợp.

### 3.7. Denoising autoencoder

Denoising AE nhận input bị corrupt \(\tilde{\boldsymbol x}\) nhưng tối ưu tái tạo input sạch \(\boldsymbol x\):

\[
\min_{\theta,\phi}
\mathbb E_{\boldsymbol x,\tilde{\boldsymbol x}}
\mathcal L_{\mathrm{rec}}
(\boldsymbol x,g_\phi(f_\theta(\tilde{\boldsymbol x}))).
\]

Mô hình học khôi phục cấu trúc ổn định thay vì sao chép noise. Tuy nhiên, corruption augmentation phải phản ánh noise bình thường; nếu corruption giống anomaly mục tiêu, mô hình có thể học sửa anomaly và làm score thấp.

### 3.8. Regularization

Các lựa chọn:

- Weight decay.
- Dropout trong encoder/decoder.
- Sparsity penalty trên latent activations.
- Contractive penalty để giảm độ nhạy latent theo input.
- Early stopping theo validation normal reconstruction và/hoặc labeled validation anomaly.

Regularization giúp kiểm soát capacity, nhưng chọn strength chỉ theo reconstruction loss có thể làm giảm khả năng phân biệt anomaly. Cần đo anomaly metrics và FPR trên normal data.

## 4. Chọn threshold và hiệu chỉnh score

### 4.1. Quy tắc quyết định

Với anomaly score \(s(\boldsymbol x)\), quyết định:

\[
\hat y=
\begin{cases}
1,&s(\boldsymbol x)>\tau,\\
0,&s(\boldsymbol x)\leq\tau,
\end{cases}
\]

trong đó 1 là anomaly và \(\tau\) là threshold. Score lớn hơn threshold chỉ tạo cảnh báo; quyết định tự động cần gắn với chi phí false positive/false negative.

### 4.2. Threshold từ normal calibration quantile

Nếu calibration set đại diện normal data, có thể chọn quantile \(q\):

\[
\tau=Q_q(\{s_i^{\mathrm{normal}}\}_{i=1}^{N}).
\]

Ví dụ \(q=0.995\) nhằm đặt khoảng 0.5% normal calibration scores phía trên threshold trong điều kiện mẫu đại diện và phân phối ổn định. Đây là empirical target, không phải bảo đảm FPR triển khai đúng 0.5%.

Quantile phù hợp khi thiếu anomaly labels và có mục tiêu kiểm soát false alarm trên normal data. Nhưng quantile không cho biết recall anomaly; cần đánh giá trên anomaly-labeled validation/test nếu có.

### 4.3. Threshold tối ưu theo validation labels

Nếu có labeled validation set, chọn threshold theo metric hoặc chi phí:

\[
\tau^*=\arg\min_\tau
\left[
C_{\mathrm{FP}}\operatorname{FP}(\tau)
+C_{\mathrm{FN}}\operatorname{FN}(\tau)
\right].
\]

Hoặc tối đa hóa F1, recall dưới giới hạn FPR, precision tại một alert budget. Mục tiêu phải phản ánh tác động thực tế. Ví dụ hệ thống an toàn có thể ưu tiên recall; hệ thống review thủ công có thể giới hạn số alert/ngày.

### 4.4. Không chọn threshold trên test

Threshold là một hyperparameter. Nếu xem test labels để điều chỉnh threshold rồi báo kết quả trên cùng test, metric bị optimistic bias. Chọn threshold trên validation/calibration, đóng băng, rồi chỉ đánh giá một lần trên test.

### 4.5. Threshold toàn cục và threshold theo nhóm

Một threshold chung có thể gây FPR cao ở nhóm có variance lớn và quá thấp ở nhóm khác. Có thể hiệu chỉnh theo:

- Machine/device hoặc sensor.
- Operating mode.
- User/account cohort.
- Season/time-of-day.
- Feature schema/version.

Threshold theo nhóm chỉ hợp lệ nếu nhóm có sẵn tại inference và có đủ normal calibration data. Nếu nhóm rất nhỏ, quantile không ổn định; cần hierarchical calibration hoặc threshold chung có guardrails.

### 4.6. Robust calibration

Mean/std nhạy với outliers. Median và Median Absolute Deviation (MAD):

\[
\operatorname{MAD}=\operatorname{median}_i|s_i-\operatorname{median}(s)|.
\]

Có thể dùng threshold dạng:

\[
\tau=\operatorname{median}(s)+k\cdot1.4826\operatorname{MAD}(s).
\]

Hệ số 1.4826 làm MAD tương đương độ lệch chuẩn dưới Gaussian assumption. Đây là heuristic robust, không tự bảo đảm FPR; cần chọn \(k\) và kiểm tra tail thực nghiệm.

### 4.7. Extreme quantiles cần nhiều mẫu

Ước lượng quantile 99.9% từ vài trăm normal samples không đáng tin. Số mẫu ở tail rất ít, nên threshold có thể thay đổi mạnh theo sample. Báo số lượng calibration samples, quantile, confidence interval/bootstrapping và FPR quan sát được. Nếu cần FPR rất thấp, phải có lượng normal calibration đủ lớn và giám sát sau triển khai.

### 4.8. Score calibration khác probability calibration

Reconstruction error thường là anomaly score có thứ tự, không phải xác suất \(P(\mathrm{anomaly}\mid x)\). Không diễn giải score 12 là “12% bất thường”. Nếu cần xác suất, phải fit calibration mapping trên labeled validation (ví dụ logistic/Platt hoặc isotonic) và kiểm tra calibration trên test độc lập.

## 5. Giới hạn cốt lõi của reconstruction error

### 5.1. Autoencoder có thể tái tạo anomaly

Autoencoder tối ưu reconstruction trên các mẫu train. Nếu anomaly nằm trong vùng mà decoder có thể biểu diễn, hoặc mô hình đủ capacity để tổng quát hóa, nó có thể tái tạo anomaly rất tốt. Khi đó anomaly score thấp và anomaly bị bỏ sót.

Điều này có thể xảy ra khi:

- Anomaly là biến đổi nhỏ theo một hướng mà AE đã học.
- Anomaly nằm gần manifold normal trong feature space.
- Decoder quá mạnh hoặc latent bottleneck không đủ hạn chế.
- Anomaly pattern đã xuất hiện nhiều trong training contamination.

### 5.2. Rare normal bị gắn cờ

Một mẫu bình thường hiếm có thể nằm xa vùng normal phổ biến và khó tái tạo, dẫn đến error cao. Đây là false positive. Ví dụ máy chạy chế độ bảo trì hợp lệ nhưng hiếm, hoặc người dùng có lịch sử giao dịch khác biệt nhưng hợp pháp.

Giảm false positive cần mở rộng coverage normal modes, thêm context, threshold theo mode, hoặc human review. Không nên đơn giản loại các mẫu hiếm khỏi train nếu chúng hợp lệ.

### 5.3. Reconstruction không đồng nghĩa likelihood

MSE nhỏ chỉ nói decoder tái tạo input gần theo metric MSE. Nó không trực tiếp cho biết xác suất mẫu dưới phân phối normal. Với generative model, likelihood cũng không luôn là anomaly detector tốt: mô hình có thể gán likelihood cao cho dữ liệu ngoài phân phối vì đặc điểm của density estimation. Cần phân biệt reconstruction score, likelihood và density ratio.

### 5.4. Pixel-wise loss và perceptual anomaly

Trong ảnh, thay đổi nhỏ ở pixel có thể tạo MSE lớn nhưng không quan trọng về ngữ nghĩa; ngược lại, lỗi nhỏ nhưng nghiêm trọng (ví dụ thiếu một linh kiện nhỏ) có thể bị trung bình trên toàn ảnh và score thấp. Có thể dùng patch-level score, feature-space/perceptual loss hoặc segmentation/feature-specific head. Phải kiểm tra với defect labels và mục tiêu kiểm tra chất lượng.

### 5.5. High-dimensional dilution

Với input có hàng nghìn feature, anomaly cục bộ ở vài chiều có thể bị chia trung bình cho toàn bộ \(D\) feature:

\[
\operatorname{MSE}=\frac{1}{D}\sum_{j=1}^{D}r_j.
\]

Nếu chỉ một số ít feature bất thường, tổng contribution có thể bị pha loãng. Có thể xem top-k residual, feature group scores, max/quantile aggregation hoặc learned weighting. Nhưng max score dễ nhạy với noise và multiple testing; cần calibrate score tổng hợp trên validation.

### 5.6. Correlation và feature dependency

Mẫu có từng feature nằm trong range hợp lệ nhưng quan hệ giữa chúng bất thường có thể khó phát hiện nếu AE không học dependency tốt. Ngược lại, model có thể tái tạo từng feature tốt nhưng không giữ được quan hệ joint. Cần đánh giá anomaly dựa trên correlation, conditional residual hoặc domain constraints; so với methods modeling joint density/feature dependencies.

### 5.7. Data drift

Normal distribution có thể thay đổi theo thời gian do seasonality, thiết bị mới, quy trình mới hoặc hành vi người dùng thay đổi. Khi drift xảy ra, normal scores có thể tăng và tạo alert storm. Theo dõi score distribution, FPR theo cohort/time, missingness và input feature drift. Recalibration chỉ thực hiện sau khi xác nhận dữ liệu mới là normal; nếu tự động cập nhật bằng mọi incoming sample, anomaly có thể bị hấp thụ vào baseline.

### 5.8. Adversarial adaptation

Nếu đối tượng biết detector dùng reconstruction error, họ có thể thay đổi input để giảm score trong khi vẫn đạt mục đích xấu. Autoencoder không nên là lớp bảo vệ duy nhất trong hệ thống adversarial. Kết hợp rule, supervised signals, graph/context features, rate limits và human review theo mức rủi ro.

## 6. Các biến thể autoencoder và anomaly scoring

### 6.1. Dense autoencoder cho dữ liệu tabular

Dense AE phù hợp khi mỗi sample là vector feature cố định. Encoder/decoder dùng linear layers, activation và bottleneck. Trước khi train, xử lý categorical, missing values và scaling; nếu categorical one-hot có hàng nghìn chiều, reconstruction loss có thể bị feature group lớn chi phối.

Một thiết kế có thể:

~~~text
Input D → 256 → 128 → latent 32
latent 32 → 128 → 256 → Output D
~~~

Đây chỉ là kiến trúc khởi đầu. Chọn hidden sizes, latent dimension, activation và regularization bằng validation.

### 6.2. Convolutional autoencoder cho ảnh

Convolutional encoder giảm spatial resolution và tăng channels; decoder upsample/transposed-convolution để tái tạo ảnh. Anomaly score có thể:

- Pixel-level residual map.
- Mean/quantile residual theo patch.
- Feature-space residual ở nhiều tầng.
- Kết hợp pixel score và latent/feature score.

Patch-level map giúp định vị vùng nghi ngờ. Tuy nhiên, pixel error nhạy với alignment, lighting và camera noise; cần normalize acquisition conditions và kiểm tra normal variation.

### 6.3. Sequence autoencoder

Với time series, encoder có thể dùng 1D CNN, LSTM/GRU hoặc Transformer. Decoder tái tạo toàn bộ cửa sổ hoặc dự đoán bước tiếp theo. Reconstruction score có thể tính theo timestep, feature hoặc window.

Nếu window overlap, train/test split phải theo recording/entity/time trước khi tạo windows. Chia ngẫu nhiên windows sau khi tạo có thể đưa các đoạn gần như trùng nhau vào nhiều split.

### 6.4. Variational autoencoder

VAE học phân phối latent:

\[
q_\phi(\boldsymbol z\mid\boldsymbol x)
\]

và decoder:

\[
p_\theta(\boldsymbol x\mid\boldsymbol z).
\]

Loss thường là negative Evidence Lower Bound (ELBO):

\[
\mathcal L_{\mathrm{VAE}}
=-\mathbb E_{q_\phi(z\mid x)}
[\log p_\theta(x\mid z)]
+\beta D_{\mathrm{KL}}
(q_\phi(z\mid x)\Vert p(z)).
\]

Anomaly score có thể dùng reconstruction NLL, KL term hoặc negative ELBO. Các thành phần phản ánh khác nhau: reconstruction mismatch và độ lệch latent posterior khỏi prior. Negative ELBO là lower-bound surrogate, không phải chính xác negative log-likelihood trong mọi trường hợp. Khi \(\beta=1\), objective là negative ELBO chuẩn; \(\beta\ne1\) tạo biến thể \(\beta\)-VAE và thay đổi mức regularization latent. Cần ablation để biết thành phần nào hữu ích.

### 6.5. Sparse và contractive autoencoder

Sparse AE phạt latent activations để chỉ một số units hoạt động mạnh. Contractive AE phạt độ nhạy của encoder theo input, thường thông qua Jacobian norm. Các ràng buộc này tạo inductive bias cho representation nhưng không bảo đảm anomaly có score cao. Cần đánh giá trên anomaly types thực tế.

### 6.6. Forecasting residual

Thay vì tái tạo cùng input, sequence model có thể dự đoán tương lai:

\[
\hat x_{t+1}=f_\theta(x_{1:t}).
\]

Prediction error:

\[
e_{t+1}=\ell(x_{t+1},\hat x_{t+1})
\]

có thể phát hiện thay đổi động lực học mà reconstruction AE bỏ qua. Forecasting và reconstruction trả lời hai câu hỏi khác nhau; có thể kết hợp scores nếu calibration phù hợp.

### 6.7. Kết hợp nhiều anomaly signals

Có thể kết hợp:

- Reconstruction residual.
- Latent distance hoặc density score.
- Prediction/forecasting error.
- Rule-based constraints.
- Classifier score nếu có nhãn.
- Neighbor/graph context score.

Không cộng trực tiếp các score có scale khác nhau. Chuẩn hóa hoặc học fusion model trên validation; báo ablation để chứng minh đóng góp của từng tín hiệu.

## 7. Ví dụ PyTorch: train normal-only và threshold calibration

### 7.1. Chuẩn bị dữ liệu

Giả sử mỗi dòng là một vector continuous đã được làm sạch, và `X_train_normal` chỉ chứa normal samples. Fit scaler trên train normal; áp dụng cùng scaler cho validation/test. Không fit scaler trên test.

~~~python
import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset


class Standardizer:
    def fit(self, x):
        self.mean = x.mean(axis=0, keepdims=True)
        self.scale = x.std(axis=0, keepdims=True)
        self.scale = np.maximum(self.scale, 1e-6)
        return self

    def transform(self, x):
        return (x - self.mean) / self.scale


scaler = Standardizer().fit(X_train_normal)
train_scaled = scaler.transform(X_train_normal).astype("float32")
calibration_scaled = scaler.transform(X_calibration_normal).astype("float32")
test_scaled = scaler.transform(X_test).astype("float32")

train_tensor = torch.from_numpy(train_scaled)
train_loader = DataLoader(
    TensorDataset(train_tensor),
    batch_size=256,
    shuffle=True,
)
~~~

Đoạn code giả định các arrays đã được chia theo protocol chống leakage và chỉ có numeric features. Với categorical/mixed data, cần encoder và loss riêng; không áp dụng StandardScaler trực tiếp lên category IDs.

### 7.2. Định nghĩa autoencoder

~~~python
class DenseAutoencoder(nn.Module):
    def __init__(self, input_dim, latent_dim=16):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, 128),
            nn.ReLU(),
            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Linear(64, latent_dim),
        )
        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, 64),
            nn.ReLU(),
            nn.Linear(64, 128),
            nn.ReLU(),
            nn.Linear(128, input_dim),
        )

    def forward(self, x):
        z = self.encoder(x)
        reconstruction = self.decoder(z)
        return reconstruction


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = DenseAutoencoder(
    input_dim=train_tensor.shape[1],
    latent_dim=16,
).to(device)
optimizer = torch.optim.AdamW(
    model.parameters(), lr=1e-3, weight_decay=1e-5
)
~~~

Output không dùng sigmoid vì input đã chuẩn hóa liên tục, có thể âm hoặc dương. Nếu input thuộc [0,1] và dùng Bernoulli likelihood, thiết kế decoder/loss khác (logits + BCEWithLogits).

### 7.3. Huấn luyện

~~~python
def train_epoch(model, loader, optimizer, device):
    model.train()
    total_loss = 0.0
    total_count = 0

    for (x,) in loader:
        x = x.to(device)
        optimizer.zero_grad(set_to_none=True)
        reconstruction = model(x)
        loss = torch.mean((reconstruction - x) ** 2)
        loss.backward()
        optimizer.step()
        total_loss += float(loss.detach()) * x.size(0)
        total_count += x.size(0)

    return total_loss / max(total_count, 1)


for epoch in range(100):
    train_loss = train_epoch(model, train_loader, optimizer, device)
    if (epoch + 1) % 10 == 0:
        print(f"epoch={epoch + 1}, train_mse={train_loss:.6f}")
~~~

Trong thực tế cần early stopping, checkpointing và validation. Nếu validation chỉ có normal data, theo dõi reconstruction distribution/FPR proxy; nếu có labels, theo dõi anomaly metrics mà không dùng test để chọn model.

### 7.4. Tính anomaly score

~~~python
@torch.no_grad()
def reconstruction_scores(model, x_array, device, batch_size=512):
    model.eval()
    tensor = torch.as_tensor(x_array, dtype=torch.float32)
    loader = DataLoader(TensorDataset(tensor), batch_size=batch_size)
    scores = []

    for (x,) in loader:
        x = x.to(device)
        reconstruction = model(x)
        per_sample = ((reconstruction - x) ** 2).mean(dim=1)
        scores.append(per_sample.cpu().numpy())

    return np.concatenate(scores)


calibration_scores = reconstruction_scores(
    model, calibration_scaled, device
)
test_scores = reconstruction_scores(model, test_scaled, device)
~~~

Mỗi sample có một scalar score là MSE trung bình theo feature. Có thể lưu thêm residual theo feature để điều tra mẫu bị flag.

### 7.5. Chọn threshold theo normal quantile

~~~python
target_fpr = 0.01
threshold = np.quantile(
    calibration_scores, 1.0 - target_fpr
)

test_flags = test_scores > threshold
print("threshold:", float(threshold))
print("flagged:", int(test_flags.sum()))
~~~

Threshold này nhắm tới upper-tail fraction 1% trên calibration normal distribution. Nó không bảo đảm test/production FPR 1%, đặc biệt khi calibration sample nhỏ, contamination hoặc drift. Nếu test có labels, dùng chúng để báo FPR/recall nhưng không quay lại điều chỉnh threshold.

### 7.6. Threshold theo labeled validation

~~~python
from sklearn.metrics import precision_recall_curve

# X_val/y_val: validation có cả normal và anomaly labels.
# Dùng đúng scaler và model đã fit; val_scores phải cùng thứ tự với y_val.
val_scaled = scaler.transform(X_val).astype("float32")
val_scores = reconstruction_scores(model, val_scaled, device)
precision, recall, thresholds = precision_recall_curve(
    y_val, val_scores
)
f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)

# precision_recall_curve trả precision/recall dài hơn thresholds một phần tử.
best_index = np.argmax(f1[:-1])
threshold_labeled = thresholds[best_index]
~~~

Chỉ dùng validation labels để chọn threshold. Nếu mục tiêu là recall tối thiểu với FPR tối đa, hãy tìm threshold thỏa ràng buộc đó thay vì tối đa F1. F1 mặc định coi precision và recall có trọng số hài hòa, có thể không phù hợp chi phí nghiệp vụ.
Đoạn ví dụ giả định validation có cả hai lớp và có ít nhất một threshold khả dụng; nếu validation chỉ có normal data, hãy dùng normal quantile calibration thay cho tối ưu F1.
Nếu chọn protocol labeled validation này, gán `threshold = threshold_labeled` trước bước đánh giá test. Nếu dùng normal quantile, giữ threshold đã chọn ở mục 7.5.

### 7.7. Đánh giá test

~~~python
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_score,
    recall_score,
    roc_auc_score,
)

# y_test: 0=normal, 1=anomaly.
test_predictions = (test_scores > threshold).astype("int64")

print("ROC-AUC:", roc_auc_score(y_test, test_scores))
print("PR-AUC/AP:", average_precision_score(y_test, test_scores))
print("Precision:", precision_score(
    y_test, test_predictions, zero_division=0
))
print("Recall:", recall_score(
    y_test, test_predictions, zero_division=0
))
print("Confusion matrix:\n", confusion_matrix(
    y_test, test_predictions
))
~~~

ROC-AUC/AP đánh giá ranking score; precision/recall và confusion matrix đánh giá threshold đã đóng băng. Không báo riêng một metric mà bỏ qua class prevalence và operating threshold.
`roc_auc_score` và `average_precision_score` cần test labels có cả positive lẫn negative; nếu test chỉ có một lớp, ranking metric tương ứng không xác định và cần báo rõ giới hạn.

## 8. Đánh giá anomaly detector

### 8.1. Confusion matrix

| Thực tế / Dự đoán | Normal | Anomaly |
| --- | ---: | ---: |
| Normal | TN | FP |
| Anomaly | FN | TP |

- True Positive (TP): anomaly được phát hiện.
- False Positive (FP): normal bị cảnh báo.
- False Negative (FN): anomaly bị bỏ sót.
- True Negative (TN): normal được bỏ qua đúng.

Trong anomaly detection, FP thường gây alert fatigue hoặc chi phí review; FN có thể gây hỏng thiết bị, gian lận hoặc sự cố. Chi phí hai loại lỗi phụ thuộc ứng dụng.

### 8.2. Precision và recall

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

Precision trả lời trong các alert có bao nhiêu alert đúng. Recall trả lời trong các anomaly thực có bao nhiêu được phát hiện. Tăng recall thường làm tăng false positives nếu threshold hạ xuống.

### 8.3. False positive rate

\[
\operatorname{FPR}=\frac{FP}{FP+TN}.
\]

FPR quan trọng khi normal data rất lớn. Ví dụ FPR 0.1% nghe nhỏ nhưng trên 10 triệu normal events có thể tạo khoảng 10.000 false alerts. Luôn báo cả số alert tuyệt đối hoặc alert rate theo thời gian.

### 8.4. ROC-AUC

ROC curve vẽ TPR/recall theo FPR trên mọi threshold. ROC-AUC đo khả năng xếp một positive cao hơn một negative. Khi anomaly cực hiếm, ROC-AUC có thể trông tốt dù precision tại operating point thấp.

### 8.5. PR-AUC / Average Precision

Precision–Recall curve thường hữu ích hơn khi anomaly prevalence thấp. Average Precision tổng hợp precision theo recall threshold. Baseline PR-AUC phụ thuộc anomaly prevalence; cần báo prevalence và split.

### 8.6. Precision@K và alert budget

Nếu hệ thống chỉ có thể review \(K\) cảnh báo mỗi ngày, đo Precision@K hoặc recall trong top-K. Đây là metric gần với vận hành hơn threshold cố định. Cần xác định candidate population và khoảng thời gian K.

### 8.7. Event-level metrics

Với time series, một event bất thường có thể kéo dài nhiều timestep. Point-wise metrics có thể đếm một event thành hàng trăm TP hoặc bỏ qua việc alert đến quá muộn. Nên đánh giá:

- Event recall: tỷ lệ anomaly events được phát hiện.
- Detection delay: thời gian từ event start tới alert đầu tiên.
- False alerts per hour/day.
- Event precision hoặc alert episode precision.
- Overlap/tolerance window dùng để ghép alert với event.

Quy tắc ghép event phải được định nghĩa trước, ví dụ alert trong một cửa sổ cho phép tính là phát hiện. Không thay đổi tolerance sau khi xem test.

### 8.8. Threshold-specific metrics và score ranking

ROC-AUC/PR-AUC không phụ thuộc một threshold cụ thể, còn precision/recall/FPR phụ thuộc threshold. Báo cả:

- Score ranking metric.
- Threshold đã chọn và nguồn calibration.
- Precision, recall, FPR tại threshold.
- Số alert trên mỗi đơn vị thời gian.
- Chi phí/latency nếu có.

### 8.9. Đánh giá theo nhóm

Báo metric theo machine, sensor, user cohort, location, operating mode, season và data source. Một score tổng có thể che nhóm có FPR rất cao hoặc recall rất thấp. Nếu nhóm có ít anomaly, báo support và khoảng bất định.

### 8.10. Confidence interval

Anomaly labels thường ít và tập trung theo event/entity. Bootstrap theo sample độc lập có thể đánh giá thấp uncertainty nếu nhiều sample cùng event hoặc thiết bị. Chọn bootstrap unit theo event, machine, account hoặc source phù hợp với deployment unit.

## 9. Thiết kế dữ liệu và đánh giá không leakage

### 9.1. Split theo thời gian hoặc entity

Với time series/monitoring, ưu tiên split theo thời gian: train ở giai đoạn trước, validation/calibration ở giai đoạn kế tiếp và test ở giai đoạn tương lai. Với nhiều máy, user hoặc account, cân nhắc group split để kiểm tra tổng quát hóa sang entity mới.

Random split có thể hợp lệ nếu samples độc lập và mục tiêu là nội suy trong cùng phân phối. Nhưng nếu các mẫu gần trùng, cửa sổ chồng lấp hoặc cùng event xuất hiện ở nhiều split, random split làm metric lạc quan.

### 9.2. Tách cửa sổ time series trước khi tạo window

Giả sử tạo windows độ dài 100, stride 10. Nếu chia random windows, hai windows gần nhau có thể chia sang train và test, chia sẻ 90% dữ liệu gốc. Cách an toàn hơn:

1. Chia raw timeline theo mốc thời gian hoặc recording/entity.
2. Tạo windows độc lập bên trong từng split.
3. Đảm bảo window không vượt qua boundary.
4. Dùng gap/embargo nếu feature hoặc label phụ thuộc vùng lân cận.

### 9.3. Fit preprocessing trên train

Mean/std, imputation, feature selection, PCA và mọi transform có học tham số phải fit trên train. Calibration/test chỉ gọi `transform`. Nếu fit scaler trên toàn bộ dữ liệu, thông tin phân phối test đã ảnh hưởng pipeline.

### 9.4. Normal validation và anomaly-labeled validation

Normal calibration set giúp chọn quantile threshold. Labeled validation set giúp đo precision/recall và chọn operating point. Nếu chỉ có normal labels, không thể suy ra recall anomaly; cần ghi rõ giới hạn này.

Nếu anomaly labels được thu thập qua investigation sau sự cố, chúng có thể thiên lệch về các loại anomaly đã biết. Test nên có cả anomaly families khác hoặc thời gian tương lai để đánh giá generalization.

### 9.5. Contamination và weak labels

Weak labels có thể sai hoặc không đầy đủ. Một sự kiện chưa được điều tra không mặc định là normal. Khi đánh giá:

- Ghi cách tạo labels và độ tin cậy.
- Phân biệt confirmed normal, confirmed anomaly và unknown.
- Không ép unknown thành normal nếu có thể tránh.
- Chạy sensitivity analysis với một số giả định contamination.

### 9.6. Duplicate và near-duplicate samples

Duplicate ảnh, transaction replay hoặc telemetry retransmission có thể làm model nhìn thấy cùng một mẫu ở train và test. Dedup theo exact hash hoặc similarity/domain-specific rule trước khi split, nhưng giữ nguyên temporal semantics nếu duplicate là hành vi cần phát hiện.

### 9.7. Benchmark đại diện

Test cần bao phủ:

- Các normal operating modes và seasonal variation.
- Anomaly types đã biết và anomaly families mới nếu có.
- Missing/corrupt data.
- Device/source/user cohorts khác nhau.
- Các mức độ nghiêm trọng và thời lượng anomaly.

Không chỉ chọn anomaly rõ ràng, dễ phát hiện; cần hard negatives và rare-normal examples.

## 10. Vận hành cảnh báo trong thực tế

### 10.1. Hysteresis và alert episodes

Nếu score dao động quanh threshold, hệ thống có thể bật/tắt alert liên tục. Có thể dùng hai ngưỡng:

- \(\tau_{\mathrm{high}}\): bật alert khi score vượt ngưỡng cao.
- \(\tau_{\mathrm{low}}\): giữ alert cho tới khi score giảm dưới ngưỡng thấp.

Với \(\tau_{\mathrm{low}}<\tau_{\mathrm{high}}\), hysteresis giảm alert flapping. Có thể yêu cầu score vượt ngưỡng trong \(m\) trên \(n\) bước, hoặc gom các điểm gần nhau thành một event. Những quy tắc này thay đổi event-level metric, nên phải tune trên validation.

### 10.2. Alert fatigue

Quá nhiều false alerts làm người vận hành bỏ qua cảnh báo. Theo dõi:

- Alerts per operator/day.
- Fraction of alerts confirmed.
- Time to triage.
- Duplicate alerts per incident.
- Alert suppression rate.

Không chỉ tối ưu recall; cần thiết kế triage, dedup và escalation policy.

### 10.3. Human-in-the-loop

Anomaly detector có thể xếp hạng mẫu để chuyên gia review. Feedback được phân loại thành confirmed anomaly, normal, unknown hoặc needs investigation. Dùng feedback để cải thiện data curation và retraining, nhưng không tự động coi mọi mẫu không bị phản đối là normal.

### 10.4. Model monitoring

Theo dõi:

- Input feature distributions và missingness.
- Reconstruction score distribution theo cohort/time.
- Alert rate và confirmed-alert rate.
- FPR proxy trên audited normal samples.
- Latency, throughput, model errors.
- Tỷ lệ unknown/feedback delay.

Score drift có thể do data drift, model/service change hoặc lỗi pipeline. Cần phân biệt nguyên nhân trước khi recalibrate.

### 10.5. Recalibration và retraining

Recalibrate threshold khi normal score distribution thay đổi nhưng model vẫn mô tả được normal behavior. Retrain khi feature/structure/normal modes thay đổi đáng kể hoặc model không còn tái tạo normal data tốt.

Trước khi cập nhật:

1. Xác minh thay đổi là hợp lệ, không phải anomaly campaign.
2. Thu thập normal calibration set mới đã audit.
3. Đánh giá threshold mới trên holdout.
4. Chạy shadow/canary và so alert rate.
5. Lưu model, scaler, threshold và dataset version.

### 10.6. Versioning

Threshold phụ thuộc model checkpoint, preprocessing, feature schema và calibration dataset. Khi một trong các thành phần đổi, threshold cũ có thể không còn hợp lệ. Lưu toàn bộ bundle cùng version ID; không chỉ lưu weights.

### 10.7. Fallback

Khi feature thiếu, model timeout hoặc schema không tương thích, không nên âm thầm trả score 0 (normal). Cần trạng thái `unknown/error`, retry hoặc fallback rule. Score thiếu dữ liệu không có nghĩa là không bất thường.

## 11. Lỗi thường gặp và chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Normal samples có score cao | Rare-normal modes, scale sai, drift, model underfit | Xem residual theo cohort/mode và input distributions |
| Anomaly có score thấp | AE tái tạo được anomaly, contamination, anomaly gần normal manifold | Phân tích anomaly family và latent/reconstruction examples |
| FPR tăng đột ngột | Drift, sensor/schema change, threshold stale | So score/input distributions theo thời gian và version |
| Score bị một feature chi phối | Feature scale hoặc loss weighting không phù hợp | Xem per-feature residual và scaler |
| Train loss rất thấp nhưng detection kém | Identity mapping, capacity cao, objective không tách anomaly | Kiểm tra bottleneck, denoising, validation anomaly ranking |
| Threshold thay đổi mạnh theo lần lấy mẫu | Calibration set nhỏ hoặc tail quantile không ổn định | Tăng calibration samples và bootstrap threshold |
| Alert storm theo thời điểm | Seasonality/operating mode chưa được mô hình hóa | Stratify theo context và kiểm tra normal modes |
| Test metric rất cao bất thường | Leakage, duplicate windows, threshold tune trên test | Audit split, preprocessing và threshold selection |
| Sequence anomaly bị bỏ sót | Window score trung bình làm pha loãng event ngắn | Dùng timestep/patch score hoặc event aggregation |
| Nhiều false alerts ở một thiết bị | Sensor drift, calibration lệch, device-specific scale | Báo metric theo device và kiểm tra sensor health |

### 11.1. Khi score normal và anomaly chồng lấp

Vẽ histogram/density score theo nhãn trên validation/test để chẩn đoán (test chỉ dùng phân tích sau khi protocol đã cố định). Nếu hai phân phối chồng lấp mạnh, không có threshold nào đồng thời đạt precision và recall cao. Cần xem:

- Anomaly có khác normal trong feature space không?
- Normal training có bao phủ các mode hợp lệ không?
- AE có capacity quá cao hoặc objective quá đơn giản không?
- Input representation có giữ tín hiệu anomaly không?
- Cần context, forecast, supervised labels hoặc domain rules không?

Không nên chỉ dịch threshold để giải quyết vấn đề separability thấp.

### 11.2. Khi anomaly score phụ thuộc độ dài

Nếu score là tổng residual, chuỗi dài thường có score lớn hơn chỉ vì có nhiều timestep. Nếu score là mean, anomaly ngắn có thể bị pha loãng. Có thể:

- Chuẩn hóa theo số valid timesteps/features.
- Dùng sliding windows cố định.
- Dùng top-k timestep residual.
- Dùng event aggregation với duration/tolerance.

Chọn quy tắc dựa trên anomaly duration cần phát hiện và calibration cùng quy tắc.

### 11.3. Khi normal score tail nặng

Normal score distribution có thể lệch, multimodal hoặc heavy-tailed. Mean/std threshold có thể tạo nhiều false alarms. So sánh empirical quantile, robust MAD, per-mode threshold hoặc conformal calibration. Không giả định Gaussian nếu histogram và QQ plot cho thấy tail khác biệt.

### 11.4. Khi feature bị thiếu hoặc corrupt

Missing values cần được xử lý nhất quán. Có thể thêm missingness indicators và train model trên missingness pattern hợp lệ. Không điền 0 một cách tùy tiện nếu 0 là giá trị thực. Nếu tỷ lệ missing vượt mức đã calibration, trả trạng thái data quality issue hoặc unknown thay vì score bình thường.

## 12. Thiết kế thí nghiệm và so sánh baseline

### 12.1. Baseline cần có

- Rule/physical limits: ngưỡng domain đơn giản.
- Z-score hoặc robust MAD theo feature.
- Isolation Forest.
- Local Outlier Factor (LOF) nếu phù hợp batch/offline setting.
- One-Class SVM khi quy mô/feature phù hợp.
- Feature-only supervised classifier nếu có nhãn.
- Forecasting residual hoặc density-based method cho time series.

Autoencoder chỉ có ý nghĩa khi vượt baseline phù hợp về quality–cost trade-off. Baseline đơn giản có thể tốt hơn khi dữ liệu tabular nhỏ hoặc normal distribution tương đối đơn giản.

### 12.2. Ablation theo giả thuyết

| Run | Thay đổi | Câu hỏi |
| --- | --- | --- |
| R0 | Robust per-feature baseline | AE có tạo thêm giá trị không? |
| R1 | Dense AE, MSE | Baseline reconstruction detector đạt mức nào? |
| R2 | Latent dimension nhỏ/lớn | Bottleneck ảnh hưởng separability thế nào? |
| R3 | MSE so với MAE/Huber | Score có nhạy với residual outliers không? |
| R4 | Denoising AE | Corruption phù hợp có cải thiện generalization không? |
| R5 | Global so với per-mode threshold | FPR giữa các chế độ có cân bằng hơn không? |
| R6 | Reconstruction so với forecast score | Anomaly động có được phát hiện tốt hơn không? |

Chỉ thay một yếu tố chính trong mỗi run. Giữ split, preprocessing, calibration policy và compute budget nhất quán. Nếu thay loss, cần chọn threshold riêng trên validation/calibration cho từng model.

### 12.3. Báo cáo model

Ghi rõ:

- Dataset version, source, time range, entity groups.
- Normal/anomaly/unknown counts và contamination assumptions.
- Preprocessing, feature schema và missing-value policy.
- Architecture, latent dimension, loss, optimizer và training epochs.
- Model selection rule và threshold selection rule.
- ROC-AUC, PR-AUC/AP, precision, recall, FPR tại operating point.
- Event-level recall/delay nếu là time series.
- Alert rate, latency, throughput và memory.
- Confidence intervals, seeds và nhóm lỗi.

### 12.4. Calibration uncertainty

Threshold là một thống kê ước lượng từ calibration data. Với quantile cao, chỉ vài samples quyết định tail. Có thể bootstrap calibration set để ước lượng khoảng threshold và kiểm tra FPR; nếu samples có tương quan theo event/entity, bootstrap theo group.

Nếu target FPR là 0.1%, một calibration set vài trăm samples không đủ để đánh giá tail đó. Cần lượng normal data đủ lớn hoặc chấp nhận rằng threshold có uncertainty cao.

### 12.5. Test set và prospective evaluation

Retrospective test có thể không phản ánh alert feedback, data drift hoặc thay đổi quy trình. Khi có thể, chạy prospective/shadow evaluation trên dữ liệu tương lai:

- Tính score mà không can thiệp hệ thống.
- Lưu threshold và version trước khi quan sát kết quả.
- Audit false alerts và missed incidents.
- Đo detection delay và alert volume.
- Đánh giá lại sau một khoảng thời gian đã định.

Prospective evaluation giúp kiểm tra detector trong điều kiện dữ liệu thực và giảm phụ thuộc vào benchmark tĩnh.

## 13. Khi nào reconstruction error không phải lựa chọn phù hợp?

### 13.1. Có nhiều nhãn anomaly đáng tin

Nếu có đủ labels đại diện cho anomaly types, supervised classifier hoặc semi-supervised model có thể tối ưu trực tiếp mục tiêu. Autoencoder vẫn hữu ích làm feature extractor hoặc thêm auxiliary score, nhưng không nên mặc định tốt hơn classifier.

### 13.2. Anomaly là quan hệ, không phải giá trị riêng lẻ

Một giao dịch có amount bình thường nhưng bất thường khi xét quan hệ với tài khoản, thiết bị, merchant hoặc chuỗi giao dịch có thể cần graph/context model. Vector AE không tự thấy cấu trúc quan hệ nếu input không chứa context đó.

### 13.3. Anomaly là chuyển trạng thái hoặc pattern dài hạn

Nếu bất thường nằm ở thứ tự sự kiện, transition hoặc thời gian chờ, sequence model/temporal model có thể phù hợp hơn reconstruction từng window. Cần xác định anomaly unit trước khi chọn model.

### 13.4. Normal behavior thay đổi liên tục

Trong hệ thống có drift nhanh, một threshold cố định trên AE có thể nhanh chóng lỗi thời. Có thể cần online monitoring, adaptive baseline có kiểm soát, change-point detection hoặc retraining định kỳ. Cập nhật online phải có guardrails để không hấp thụ anomaly vào normal model.

### 13.5. Yêu cầu giải thích mạnh

Reconstruction residual chỉ cho biết feature nào khó tái tạo. Nó không giải thích nguyên nhân, quan hệ nhân quả hoặc hành động cần thực hiện. Nếu cần giải thích, kết hợp domain rules, feature attribution, counterfactuals và review chuyên gia; đánh giá độ ổn định của explanation.

## 14. Bài tập thực hành và tự đối chiếu

Các số liệu dưới đây được tạo để luyện tính toán, không phải kết quả benchmark thực tế.

### Bài 1 — Reconstruction MSE

Một sample có input \(\boldsymbol x=[2,4,1]\) và reconstruction \(\hat{\boldsymbol x}=[1,5,1]\).

1. Tính residual từng feature.
2. Tính MSE và MAE.
3. Feature nào đóng góp residual lớn nhất?

### Bài 2 — Threshold từ quantile

Normal calibration scores đã sắp tăng dần là:

`[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]`.

Dùng empirical 90th percentile với linear interpolation của NumPy. Tính threshold và cho biết score 0.95 được flag không.

### Bài 3 — Precision, recall và FPR

Một detector có \(TP=80\), \(FN=20\), \(FP=180\), \(TN=9\,720\).

1. Tính precision.
2. Tính recall.
3. Tính FPR.
4. Diễn giải vì sao recall cao không đồng nghĩa alert hữu ích.

### Bài 4 — Base rate và false alerts

Trong một ngày có 10.000 normal events và 10 anomaly events. Detector đạt recall 80% và FPR 0.5%.

1. Tính số TP kỳ vọng.
2. Tính số FP kỳ vọng.
3. Tính precision xấp xỉ.
4. Vì sao FPR 0.5% vẫn tạo nhiều alert sai?

### Bài 5 — Contamination

Train set được cho là normal nhưng có 3% samples là anomaly. Giải thích contamination có thể ảnh hưởng reconstruction detector thế nào. Đề xuất ít nhất ba cách kiểm tra/giảm ảnh hưởng mà không tự động xóa mọi high-score samples.

### Bài 6 — Rare-normal false positives

Một thiết bị có hai operating modes hợp lệ: mode A chiếm 99% dữ liệu, mode B chiếm 1%. Autoencoder train chủ yếu trên A và gắn cờ gần hết mode B. Đây có nhất thiết là anomaly không? Đề xuất cách cải thiện và metric cần báo.

### Bài 7 — Sequence score

Một chuỗi có 100 timestep, anomaly chỉ kéo dài 2 timestep. Residual trung bình trên toàn chuỗi là 0.03, nhưng mean residual trong hai timestep anomaly là 1.0. Vì sao window mean có thể bỏ sót event? Nêu hai score aggregation thay thế và cách calibrate.

### Bài 8 — Split chồng lấp

Time series được chuyển thành windows dài 100, stride 10 rồi random split train/test. Nêu vấn đề leakage và quy trình split đúng.

### Bài 9 — Chọn loss

Chọn reconstruction loss cho:

1. Feature continuous đã z-score.
2. Feature binary.
3. Count data có overdispersion.
4. Feature continuous có nhiều outliers.

Giải thích ngắn lý do.

### Bài 10 — Threshold theo chi phí

Một hệ thống kiểm tra chất lượng có chi phí false negative gấp 20 lần false positive. Nên chọn threshold theo F1 hay cost-sensitive objective? Nêu cách thực hiện trên validation.

### Bài 11 — Score drift

Sau khi thay sensor, median reconstruction score tăng gấp đôi và alert rate tăng mạnh. Nêu các bước chẩn đoán trước khi recalibrate threshold. Vì sao không nên cập nhật threshold ngay bằng mọi incoming samples?

### Bài 12 — So sánh baseline

Isolation Forest đạt PR-AUC 0.42, autoencoder đạt PR-AUC 0.39; autoencoder có latency gấp ba. Hãy đề xuất kết luận và bước thí nghiệm tiếp theo. Có nên giữ AE chỉ vì nó là deep learning không?

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Residual \(x-\hat x=[1,-1,0]\); absolute residual \([1,1,0]\), squared residual \([1,1,0]\). MSE \(=(1+1+0)/3=\boxed{2/3\approx0.667}\). MAE \(=(1+1+0)/3=\boxed{0.667}\). Feature 1 và 2 cùng đóng góp residual lớn nhất.

**Bài 2.** Với 10 scores, NumPy linear quantile ở \(q=0.9\) dùng vị trí \(0.9(10-1)=8.1\), nội suy giữa 0.9 và 1.0: \(\tau=\boxed{0.91}\). Score 0.95 lớn hơn threshold nên bị flag.

**Bài 3.** Precision \(=80/(80+180)=\boxed{30.77\%}\). Recall \(=80/(80+20)=\boxed{80\%}\). FPR \(=180/(180+9720)=\boxed{1.818\%}\). Detector bắt được phần lớn anomaly nhưng tạo 180 false alerts trên 100 true anomalies; chi phí review có thể cao.

**Bài 4.** TP kỳ vọng \(=10(0.8)=8\). FP kỳ vọng \(=10\,000(0.005)=50\). Precision \(=8/(8+50)=\boxed{13.79\%}\). Anomaly rất hiếm nên một FPR nhỏ vẫn áp dụng trên lượng normal rất lớn.

**Bài 5.** AE có thể học tái tạo một phần anomaly nếu chúng lặp lại hoặc đủ phổ biến, làm score anomaly giảm. Có thể audit top-score samples; kiểm tra nguồn/duplicate/event labels; dùng robust filtering có human review; train model robust/iterative; đánh giá sensitivity theo contamination. Không loại mọi high-score sample vì rare-normal cũng có thể có score cao.

**Bài 6.** Không nhất thiết; mode B là normal hợp lệ nhưng hiếm. Thu thập thêm mode B, đưa mode/context vào feature, dùng threshold theo mode hoặc model có điều kiện. Báo FPR riêng theo mode, overall FPR và support của từng mode.

**Bài 7.** Hai timestep anomaly bị chia cho 100 nên window mean thấp. Có thể dùng max/top-k timestep score, percentile residual hoặc event aggregation; threshold phải calibrate trên normal windows với đúng cùng aggregation và đánh giá event recall/delay.

**Bài 8.** Windows liền kề chia sẻ phần lớn raw samples, khiến train/test gần trùng. Chia raw timeline theo thời gian/entity trước; sau đó tạo windows riêng trong từng split, không cho window vượt boundary và thêm embargo nếu cần.

**Bài 9.** (1) MSE hoặc Gaussian NLL; (2) BCEWithLogits/Categorical Bernoulli loss; (3) Poisson hoặc Negative Binomial NLL tùy overdispersion; (4) MAE hoặc Huber để giảm nhạy với residual cực lớn.

**Bài 10.** Dùng cost-sensitive objective thay vì mặc định F1. Trên validation, tính \(20\cdot FN+FP\) (hoặc chi phí đầy đủ theo số liệu thật) cho từng threshold, chọn threshold có cost nhỏ nhất; báo precision/recall/FPR tại operating point. Giữ test độc lập.

**Bài 11.** Kiểm tra sensor calibration, feature schema, sampling rate, missingness, scaler, operating mode và model/service version. So score theo cohort và audit mẫu mới. Không cập nhật bằng mọi incoming samples vì anomaly có thể bị đưa vào baseline, làm detector dần xem hành vi bất thường là bình thường.

**Bài 12.** Chọn Isolation Forest làm baseline hiện tại vì PR-AUC cao hơn và latency thấp hơn. Kiểm tra split/uncertainty và so theo anomaly groups; thử điều chỉnh AE capacity/loss/features nếu có giả thuyết rõ. Không giữ AE chỉ vì kiến trúc deep learning; quyết định dựa trên chất lượng, chi phí và vận hành.

</details>

## 15. Checklist triển khai reconstruction-based anomaly detection

- [ ] Định nghĩa anomaly theo domain, sample unit và chi phí FP/FN.
- [ ] Chọn đúng thiết lập unsupervised, normal-only, semi-supervised hoặc supervised.
- [ ] Split theo thời gian/entity/recording trước khi tạo windows.
- [ ] Audit normal training data và ước lượng contamination.
- [ ] Fit preprocessing trên train; lưu schema, scaler và missing-value policy.
- [ ] Chọn reconstruction loss phù hợp kiểu dữ liệu và scale.
- [ ] Kiểm tra latent capacity, identity mapping và rare-normal modes.
- [ ] Lưu scalar score cùng per-feature/per-timestep residual để điều tra.
- [ ] Calibration threshold bằng normal holdout hoặc labeled validation phù hợp.
- [ ] Không chọn threshold trên test; ghi rõ quantile/cost/FPR target.
- [ ] Báo ROC-AUC, PR-AUC/AP, precision, recall, FPR và alert volume.
- [ ] Với sequence, báo event recall, detection delay và false alerts/time.
- [ ] So sánh với rule, statistical và non-neural baselines.
- [ ] Đánh giá theo cohort, operating mode, device, time và anomaly family.
- [ ] Theo dõi data drift, score drift, alert fatigue và feedback quality.
- [ ] Version hóa model, preprocessing, threshold, calibration set và code.
- [ ] Có fallback `unknown/error` khi input thiếu hoặc pipeline lỗi.
- [ ] Chạy shadow/prospective evaluation trước khi tự động hóa hành động rủi ro cao.

**Kết luận:** Reconstruction error là một anomaly score đơn giản, dễ triển khai và hữu ích khi dữ liệu bình thường có cấu trúc mà autoencoder học được. Nhưng score cao chỉ có nghĩa mẫu khó tái tạo theo objective đã chọn; nó không chứng minh mẫu là bất thường. Autoencoder có thể tái tạo anomaly, rare-normal có thể bị flag, và threshold có thể mất hiệu lực khi phân phối thay đổi. Một detector đáng tin cậy cần normal data đại diện, split chống leakage, loss phù hợp, calibration độc lập, metric phản ánh class imbalance và chi phí cảnh báo, cùng monitoring theo thời gian. Hãy xem reconstruction error như một tín hiệu trong hệ thống phát hiện, rồi xác nhận giá trị của nó bằng baseline và prospective evaluation.
