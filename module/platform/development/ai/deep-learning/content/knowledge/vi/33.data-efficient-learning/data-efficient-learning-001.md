# Xác định giới hạn dữ liệu gán nhãn và lựa chọn chiến lược phù hợp

Khi xây dựng một mô hình học sâu, dữ liệu gán nhãn thường là tài nguyên tốn kém nhất: cần chuyên gia, thời gian rà soát, quy trình bảo mật và kiểm soát chất lượng. Tuy nhiên, “ít dữ liệu” không chỉ là có ít dòng trong tập train. Một bộ dữ liệu có hàng trăm nghìn mẫu vẫn có thể thiếu thông tin cho lớp hiếm, nhóm người dùng mới, điều kiện cảm biến khác biệt hoặc các tình huống quan trọng ở production. Ngược lại, một tập nhỏ nhưng nhãn chính xác, bao phủ đúng miền mục tiêu và có biểu diễn pretrained phù hợp vẫn có thể đủ cho một số nhiệm vụ.

Vì vậy, trước khi chọn kiến trúc hay tăng số epoch, cần xác định **giới hạn thực sự của dữ liệu gán nhãn**: số mẫu độc lập, độ phủ của các lớp và điều kiện, chất lượng nhãn, độ lệch phân phối, mức bất định của metric và khả năng bổ sung dữ liệu. Sau đó mới chọn chiến lược như transfer learning, self-supervised learning, semi-supervised learning, weak supervision, active learning, few-shot methods hoặc augmentation. Mỗi chiến lược giải quyết một dạng thiếu hụt khác nhau; dùng sai chiến lược có thể làm tăng chi phí mà không cải thiện khả năng tổng quát hóa.

Bài học thuộc chương **Học ít dữ liệu** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này xây dựng một quy trình thực tế để định lượng nhu cầu nhãn, đọc learning curves, xác định bottleneck và lựa chọn phương pháp tiết kiệm dữ liệu theo modality cùng điều kiện triển khai.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt số lượng bản ghi, số mẫu độc lập, label coverage và effective sample size.
2. Xác định thiếu dữ liệu do số lượng, độ phủ, chất lượng nhãn, domain shift hay mất cân bằng lớp.
3. Thiết kế learning curves theo các mức label budget và diễn giải xu hướng.
4. Ước lượng label efficiency, uncertainty và lợi ích biên của việc gán nhãn thêm.
5. Chọn transfer learning, self-supervised, semi-supervised, weak supervision, active learning, few-shot hoặc augmentation.
6. Phân biệt unlabeled data, weak labels, pseudo-labels và synthetic data.
7. Xây dựng validation/test splits tránh leakage và phản ánh deployment distribution.
8. Tính chi phí annotation và so sánh hiệu quả theo ngân sách.
9. Thiết kế thí nghiệm để xác định phương pháp tiết kiệm dữ liệu thực sự cải thiện primary metric.
10. Nhận biết khi dữ liệu không còn là bottleneck và cần cải thiện task definition, features hoặc model.

## 2. “Ít dữ liệu” có nhiều dạng khác nhau

Số lượng mẫu thô không đủ để mô tả khả năng học của một dataset. Cần xem xét ít nhất các chiều sau.

### 2.1. Ít mẫu độc lập

Một dataset có thể chứa nhiều crops, windows, frames hoặc augmented copies nhưng chỉ xuất phát từ một số ít nguồn độc lập. Ví dụ, 100.000 video frames trích từ 20 videos không tương đương 100.000 recordings độc lập. Nếu frames gần nhau được chia ngẫu nhiên vào train và test, metric sẽ bị lạc quan do leakage.

Đơn vị độc lập phụ thuộc bài toán:

- Ảnh y tế: bệnh nhân hoặc lần khám, không chỉ ảnh/crop.
- Âm thanh: người nói, phiên ghi âm hoặc thiết bị.
- Văn bản: tác giả, tài liệu hoặc hội thoại.
- Chuỗi thời gian: thiết bị, đối tượng hoặc giai đoạn thời gian.
- Đồ thị: graph, node community hoặc temporal snapshot tùy mục tiêu.

### 2.2. Thiếu độ phủ (coverage)

Tập dữ liệu có thể lớn nhưng không chứa đủ các lớp hiếm hoặc nhóm có chi phí sai lầm cao, góc nhìn/ánh sáng/noise levels/thiết bị khác nhau, ngôn ngữ/dialect/domain, điều kiện vận hành ngoài phạm vi thường gặp và các trường hợp biên/negative examples khó. Thiếu coverage thường không được khắc phục chỉ bằng cách thu thêm nhiều mẫu từ nhóm phổ biến.

### 2.3. Nhãn thiếu hoặc không chính xác

Nhãn có thể bị thiếu, sai, không nhất quán giữa annotators hoặc quá thô so với mục tiêu. Một tập lớn có label noise có thể cung cấp ít thông tin hữu ích hơn một tập nhỏ được rà soát tốt.

### 2.4. Mất cân bằng lớp

Tổng số mẫu có thể đủ nhưng một số class có rất ít examples. Accuracy tổng thể có thể cao trong khi recall của lớp hiếm rất thấp. Cần kiểm tra per-class support, confusion matrix, macro-F1, PR-AUC hoặc metric theo chi phí ứng dụng.

### 2.5. Domain shift

Dữ liệu train có thể không đại diện cho production: khác thiết bị, camera, microphone, người dùng, thời gian, quy trình thu thập hoặc chính sách annotation. Thêm nhiều mẫu cùng source domain có thể không giải quyết được thiếu hụt target domain.

### 2.6. Thiếu dữ liệu có điều kiện

Trong supervised learning, input $x$ có thể dồi dào nhưng target $y$ chỉ được gán cho một phần. Đây là tình huống phù hợp để cân nhắc self-supervised hoặc semi-supervised learning, miễn là unlabeled data có liên quan và không làm rò rỉ test distribution theo cách không hợp lệ.

## 3. Đo lượng dữ liệu có ích

### 3.1. Số lượng thô và số lượng độc lập

Gọi $N_{\mathrm{raw}}$ là số bản ghi sau preprocessing và $N_{\mathrm{ind}}$ là số đơn vị độc lập theo split design. Khi có nhiều correlated samples từ cùng nguồn, $N_{\mathrm{ind}}$ có thể nhỏ hơn rất nhiều $N_{\mathrm{raw}}$.

Không có công thức chung để quy đổi mọi loại correlation thành effective sample size. Cần xác định group structure và split theo đúng đơn vị mà model phải tổng quát hóa.

### 3.2. Label coverage

Với class $c$, support:

$$
n_c=\sum_{i=1}^{N}\mathbf 1[y_i=c].
$$

Tỷ lệ class:

$$
p_c=\frac{n_c}{N}.
$$

Nhưng ngoài class count, nên thống kê coverage theo subgroup/condition như thiết bị, địa điểm, thời gian, mức chất lượng và các thuộc tính quan trọng được phép sử dụng.

### 3.3. Effective label budget

Một nhãn có thể tốn chi phí khác nhau. Gán nhãn một ảnh đơn giản có thể mất vài giây; annotation một video dài, polygon segmentation hoặc chuỗi sự kiện có thể mất hàng chục phút và cần chuyên gia.

Nên ghi số samples đã gán nhãn, số nguồn độc lập, tổng giờ annotation và review, chi phí chuyên gia/annotator, tỷ lệ nhãn bị trả lại hoặc adjudication và thời gian từ thu thập đến label-ready. Budget nên đo cả sample count và annotation effort.

### 3.4. Chất lượng nhãn và độ đồng thuận

Trên một subset được nhiều annotators gán nhãn độc lập, có thể đo agreement bằng Cohen's kappa, Fleiss' kappa, Krippendorff's alpha hoặc agreement phù hợp với loại label. Với regression/temporal boundaries, dùng absolute differences hoặc tolerance-based agreement.

Agreement cao không bảo đảm nhãn đúng nếu guideline cùng sai; agreement thấp có thể phản ánh ambiguity của task thay vì annotator kém. Cần phân tích disagreement và cập nhật annotation guidelines.

### 3.5. Nhãn mơ hồ và label granularity

Nếu hai class khó phân biệt ngay cả với chuyên gia, tăng số labels có thể không cải thiện nhiều. Có thể hợp nhất classes không thể phân biệt đáng tin cậy, dùng hierarchical labels, cho phép nhãn unknown/ambiguous hoặc multi-label, thu thập thêm context, hoặc chuyển sang probabilistic/soft targets nếu phù hợp.

Đừng ép annotator chọn một nhãn chắc chắn khi dữ liệu không hỗ trợ quyết định đó.

## 4. Learning curves: đo nhu cầu nhãn thay vì đoán

Learning curve mô tả hiệu năng validation/test khi tăng số lượng dữ liệu gán nhãn. Nó giúp phân biệt mô hình đang thiếu dữ liệu, đã gần bão hòa hay bị giới hạn bởi model/label quality.

### 4.1. Thiết kế label budgets

Chọn các mức budget theo cấp số nhân hoặc tỷ lệ tăng dần, ví dụ:

$$
n\in\{50,100,200,500,1000,2000,\ldots\}.
$$

Đây là dải minh họa; cần điều chỉnh theo dataset và số nguồn độc lập. Mỗi budget nên được lấy mẫu theo cùng protocol, giữ validation/test cố định và lặp lại với nhiều random seeds/subsamples.

### 4.2. Vẽ learning curve

Gọi $M(n)$ là metric khi train với $n$ labeled examples. Vẽ số labeled examples hoặc annotation hours trên trục x; primary validation metric trên trục y; mỗi điểm là mean qua nhiều seeds/subsamples; error bars hoặc confidence intervals biểu diễn độ bất định của estimate.

Không thay đổi augmentation, architecture, optimizer hoặc training budget giữa các điểm nếu mục tiêu là đo riêng tác động của label count.

### 4.3. Diễn giải hình dạng đường cong

**Metric còn tăng rõ khi thêm nhãn:** dữ liệu gán nhãn vẫn có giá trị; cần kiểm tra nhóm nào mang lại lợi ích lớn nhất.

**Metric tăng nhanh rồi plateau:** có diminishing returns. Có thể cần cải thiện model, feature representation, label quality hoặc domain coverage thay vì chỉ tăng sample count.

**Train metric cao, validation thấp:** có thể overfit, split mismatch, label noise hoặc thiếu coverage.

**Cả train và validation đều thấp:** có thể task/feature/model chưa phù hợp, nhãn không đủ thông tin hoặc optimization chưa tốt; không thể kết luận đơn giản rằng cần thêm labels.

**Validation dao động mạnh giữa seeds:** sample budget quá nhỏ, class distribution không ổn định hoặc test/validation set quá nhỏ.

### 4.4. Power-law approximation

Trong một số regime, error có thể được xấp xỉ theo dạng:

$$
E(n)=E_\infty+An^{-\alpha},
$$

trong đó $E(n)$ là error tại label budget $n$, $E_\infty$ là error floor theo mô hình xấp xỉ, $A>0$ là scale factor và $\alpha>0$ điều khiển tốc độ cải thiện theo dữ liệu.

Đây là mô hình mô tả thực nghiệm, không phải định luật phổ quát. Không nên ngoại suy xa ngoài dải budget đã đo hoặc diễn giải $E_\infty$ là giới hạn không thể vượt qua.

### 4.5. Lợi ích biên của nhãn mới

Có thể tính cải thiện trung bình trên mỗi nhãn bổ sung:

$$
\Delta M=
\frac{M(n_2)-M(n_1)}{n_2-n_1}.
$$

Nếu ngân sách tính theo giờ annotation $H$, dùng:

$$
\Delta M_H=
\frac{M(H_2)-M(H_1)}{H_2-H_1}.
$$

Các giá trị này chỉ so sánh được khi metric, split và protocol nhất quán. Với metric có chiều “thấp hơn tốt hơn” như MAE, đổi dấu hoặc dùng error reduction để diễn giải.

## 5. Xác định bottleneck trước khi chọn phương pháp

Một mô hình kém trên ít nhãn có thể do nhiều nguyên nhân. Cần phân loại bottleneck trước khi chọn giải pháp.

### 5.1. Thiếu số lượng nhãn

Dấu hiệu thường gặp:

- Learning curve còn tăng đều khi thêm labeled examples.
- Train và validation metrics cùng cải thiện khi tăng budget.
- Các nhóm dữ liệu đã được bao phủ tương đối đồng đều.
- Label audit không cho thấy noise nghiêm trọng.

Giải pháp phù hợp có thể là active learning, semi-supervised learning hoặc bổ sung annotation có mục tiêu.

### 5.2. Thiếu coverage

Dấu hiệu:

- Lỗi tập trung ở subgroup hoặc điều kiện ít xuất hiện.
- Learning curve tổng thể plateau nhưng subgroup metric thấp.
- Model dự đoán tốt trên source domain và kém trên domain mới.

Giải pháp phù hợp là thu thập dữ liệu theo strata còn thiếu, domain adaptation, targeted annotation hoặc reweighting có kiểm soát. Chỉ tăng số lượng mẫu phổ biến thường không giải quyết vấn đề.

### 5.3. Nhãn kém chất lượng

Dấu hiệu:

- Annotator disagreement cao.
- Model lỗi trên các ví dụ mà chuyên gia cũng không thống nhất.
- Một số nhãn có lỗi hệ thống hoặc guideline thay đổi theo thời gian.
- Training loss khó giảm hoặc mô hình học shortcut từ artefacts của annotation.

Giải pháp phù hợp là label audit, adjudication, guideline refinement, noise-robust training hoặc thay đổi label taxonomy. Gán thêm nhiều nhãn theo cùng quy trình lỗi có thể làm tình hình tệ hơn.

### 5.4. Representation chưa phù hợp

Dấu hiệu:

- Frozen pretrained features kém dù label quality tốt.
- Target domain khác đáng kể source domain.
- Full/partial fine-tuning cải thiện hơn frozen head.
- Unlabeled target data có nhiều nhưng chưa được khai thác.

Giải pháp có thể là domain-specific self-supervised pretraining, transfer learning, adapters hoặc fine-tuning.

### 5.5. Task definition hoặc metric chưa phù hợp

Nếu labels không phản ánh quyết định thực tế, model có thể tối ưu metric nhưng thất bại trong deployment. Ví dụ, phân loại nhị phân có thể không đủ để biểu diễn mức độ nghiêm trọng hoặc uncertainty. Cần xem lại task granularity, decision threshold, cost matrix và label semantics.

### 5.6. Optimization hoặc model capacity

Nếu train metric thấp và không cải thiện khi thêm labels, kiểm tra preprocessing, architecture, learning rate, batch size, loss implementation, class weighting và model capacity. Không nên mặc định rằng mọi vấn đề dữ liệu đều cần thêm dữ liệu.

## 6. Thiết kế split và ước lượng độ bất định

### 6.1. Giữ validation/test cố định

Khi xây dựng learning curves, validation/test sets phải được giữ cố định giữa các label budgets. Nếu mỗi budget dùng test subset khác nhau, chênh lệch metric trộn lẫn tác động của dữ liệu train với thay đổi độ khó test.

### 6.2. Split theo đơn vị độc lập

Split theo patient, speaker, author, session, device, site, graph hoặc thời gian tùy mục tiêu deployment. Không random split theo crop/window/frame nếu các mẫu cùng nguồn có tương quan mạnh.

### 6.3. Stratification và group constraints

Stratified sampling giúp giữ tỷ lệ class ở mỗi budget, nhưng phải tôn trọng group boundaries. Với class hiếm, một budget nhỏ có thể không chứa đủ số examples độc lập. Nên đặt minimum support cho mỗi class hoặc báo rõ các budget không thể đánh giá đáng tin cậy.

### 6.4. Repeated subsampling

Với mỗi budget $n$, tạo nhiều training subsets độc lập theo protocol cố định. Báo:

$$
\bar M(n)=\frac1R\sum_{r=1}^{R}M_r(n),
$$

và độ lệch chuẩn:

$$
s_M(n)=
\sqrt{\frac{1}{R-1}
\sum_{r=1}^{R}(M_r(n)-\bar M(n))^2}.
$$

Repeated subsampling đo độ nhạy với lựa chọn training examples. Nên phân biệt variation do data subset với variation do model initialization bằng cách thiết kế seeds phù hợp.

### 6.5. Confidence intervals

Confidence intervals có thể được ước lượng bằng bootstrap trên đơn vị độc lập (ví dụ patient hoặc recording), không bootstrap tùy tiện trên các windows tương quan. Khi so sánh hai chiến lược, dùng paired resampling trên cùng test units nếu thích hợp.

### 6.6. Không dùng test set để chọn label budget

Validation được dùng để chọn strategy, hyperparameters và label budget. Test set giữ lại cho đánh giá cuối sau khi quyết định đã khóa. Nếu liên tục xem test để chọn phương pháp, test metric sẽ trở thành một phần của quá trình tuning.

## 7. Bản đồ chiến lược học ít dữ liệu

Không có một phương pháp duy nhất giải quyết mọi dạng thiếu hụt. Có thể dùng bảng sau làm bước sàng lọc.

| Tình trạng dữ liệu | Chiến lược nên xem xét | Điều kiện quan trọng |
| --- | --- | --- |
| Ít nhãn, có pretrained model phù hợp | Transfer learning | Source representation liên quan target |
| Nhiều input không nhãn | Self-supervised learning | Unlabeled data đại diện target distribution |
| Có ít nhãn và nhiều unlabeled samples | Semi-supervised learning | Pseudo-label/consistency assumptions hợp lý |
| Có heuristic, rules hoặc nhiều label sources yếu | Weak supervision | Có cách ước lượng/kiểm soát noise |
| Có thể chọn mẫu để chuyên gia gán nhãn | Active learning | Uncertainty/diversity scores có ích và review capacity giới hạn |
| Mỗi class chỉ có rất ít examples | Few-shot/meta-learning | Task episodes và class structure phù hợp |
| Có biến thiên đầu vào nhưng nhãn giữ nguyên | Data augmentation | Transformations bảo toàn semantics |
| Nhãn đắt nhưng unlabeled inputs rẻ | SSL + targeted annotation | Có thể thu thập unlabeled data hợp pháp và đại diện |
| Nhãn mơ hồ hoặc không nhất quán | Label audit/task redesign | Cần sửa nguồn sai trước khi tăng scale |

Các chiến lược có thể kết hợp, nhưng cần ablation để xác định phần nào tạo ra lợi ích.

## 8. Transfer learning và parameter-efficient adaptation

Transfer learning khởi tạo model từ checkpoint đã học trên source data/task rồi điều chỉnh cho target task.

### 8.1. Frozen feature extractor

Đóng băng backbone và huấn luyện task head:

$$
h=f_{\theta_{\mathrm{pre}}}(x),\qquad
\hat y=g_\phi(h).
$$

Ưu điểm:

- Ít trainable parameters.
- Ít tốn memory cho optimizer state.
- Hữu ích khi target labels rất ít và source/target gần nhau.

Hạn chế:

- Backbone không thích nghi với domain shift.
- Feature representation có thể thiếu tín hiệu target-specific.

### 8.2. Partial/full fine-tuning

Mở khóa một số tầng hoặc toàn bộ backbone với learning rate phù hợp. Thường dùng learning rate nhỏ hơn cho pretrained layers và lớn hơn cho head mới. Theo dõi overfitting và catastrophic forgetting, nhất là khi target set nhỏ.

### 8.3. Adapters và LoRA

Adapters thêm một số parameters nhỏ vào backbone; LoRA biểu diễn cập nhật trọng số bằng tích hai ma trận hạng thấp. Chúng giảm số parameters phải tối ưu và lưu riêng cho mỗi task.

Parameter-efficient fine-tuning không tự động tiết kiệm annotation. Nó tiết kiệm compute/parameters và có thể cải thiện khả năng thích nghi khi dữ liệu nhãn ít, nhưng vẫn cần kiểm tra target performance.

### 8.4. Chọn checkpoint

Checkpoint pretrained cần phù hợp về modality, domain, label semantics và preprocessing. Một model rất lớn nhưng pretrained trên dữ liệu không liên quan có thể kém hơn một backbone nhỏ, gần domain. Nên so sánh ít nhất frozen-head và fine-tuning baselines.

### 8.5. Khi nào transfer learning không đủ?

- Target domain khác biệt mạnh.
- Feature extractor bỏ lỡ tín hiệu cần thiết.
- Pretraining objective không khuyến khích representation hữu ích cho target.
- Target task có label semantics khác hẳn source.

Khi đó có thể cần self-supervised adaptation trên unlabeled target data hoặc thu thập thêm labels từ domain mục tiêu.

## 9. Self-supervised learning: tận dụng dữ liệu không nhãn

Self-supervised learning (SSL) tạo training targets từ chính dữ liệu đầu vào thay vì yêu cầu annotator cung cấp class labels. Model học representation từ lượng lớn unlabeled data; sau đó dùng representation này cho downstream task bằng linear probe, frozen head hoặc fine-tuning.

### 9.1. Contrastive learning

Tạo hai views $v_i^{(1)},v_i^{(2)}$ từ cùng một sample và huấn luyện embeddings gần nhau, trong khi các samples khác đóng vai trò negatives. Một dạng InfoNCE:

$$
\mathcal L_i=
-\log
\frac{\exp(\operatorname{sim}(z_i^{(1)},z_i^{(2)})/\tau)}
{\sum_j\exp(\operatorname{sim}(z_i^{(1)},z_j^{(2)})/\tau)}.
$$

Positive pairs phải giữ semantics của task. Với ảnh y tế, crop có thể loại bỏ tổn thương nhỏ; với audio, augmentation có thể làm thay đổi phonetic content; với time series, time warping có thể phá quan hệ thời gian quan trọng.

### 9.2. Masked modeling

Mask một phần input rồi dự đoán phần bị che:

- Masked image patches.
- Masked audio frames/tokens.
- Masked text tokens.
- Masked time-series segments hoặc sensor channels.

Mục tiêu là học cấu trúc và ngữ cảnh từ unlabeled data. Reconstruction quality không tự động đảm bảo downstream performance; cần đánh giá linear probe/fine-tuning.

### 9.3. Predictive/self-distillation objectives

Một view hoặc context dự đoán embedding của view/context khác; teacher/student có thể dùng stop-gradient hoặc EMA teacher. Các phương pháp này có thể tránh explicit negatives, nhưng vẫn cần kiểm tra representation collapse và downstream utility.

### 9.4. Domain-specific unlabeled data

Unlabeled data từ target domain có thể hữu ích hơn dữ liệu gán nhãn source domain nếu representation cần thích nghi với thiết bị, ngôn ngữ hoặc môi trường mới. Tuy nhiên, nếu unlabeled corpus chứa distribution khác hoặc nhiều dữ liệu không liên quan, SSL có thể tốn compute mà không giúp target.

### 9.5. Khi nào nên chọn SSL?

- Có lượng input không nhãn đủ lớn.
- Annotation đắt hoặc khó mở rộng.
- Input chứa cấu trúc có thể học từ pretext objective.
- Có cách đánh giá downstream representation trên validation labels.

Nếu unlabeled data quá ít hoặc không liên quan, có thể transfer từ checkpoint pretrained tốt sẽ hiệu quả hơn tự pretrain từ đầu.

## 10. Semi-supervised learning

Semi-supervised learning (Semi-SL) kết hợp labeled set $\mathcal D_l$ và unlabeled set $\mathcal D_u$:

$$
\mathcal D_l=\{(x_i,y_i)\}_{i=1}^{N_l},
\qquad
\mathcal D_u=\{u_j\}_{j=1}^{N_u}.
$$

Mục tiêu là dùng unlabeled samples để cải thiện decision boundary hoặc representation, trong khi labels thật neo mô hình vào target semantics.

### 10.1. Pseudo-labeling

Model teacher dự đoán nhãn cho unlabeled samples:

$$
\hat y_j=\arg\max_c p_\theta(c\mid u_j).
$$

Chỉ giữ pseudo-label nếu confidence vượt ngưỡng $\tau$:

$$
\max_c p_\theta(c\mid u_j)\ge\tau.
$$

Student được train với labeled loss và pseudo-label loss:

$$
\mathcal L=
\mathcal L_l+\lambda_u\mathcal L_u.
$$

### 10.2. Confirmation bias

Nếu teacher dự đoán sai nhưng tự tin, pseudo-label sai có thể được dùng để train student và củng cố lỗi. Rủi ro tăng khi:

- Labeled set quá nhỏ hoặc lệch lớp.
- Model calibration kém.
- Unlabeled data khác domain.
- Threshold quá thấp.
- Pseudo-labels không được kiểm tra theo class/subgroup.

Cần theo dõi precision của pseudo-labels trên một audited subset và tỷ lệ giữ mẫu theo từng class.

### 10.3. Consistency regularization

Hai views/augmentations của cùng input nên tạo dự đoán nhất quán:

$$
\mathcal L_{\mathrm{cons}}=
D\left(
p_\theta(y\mid a_1(u)),
p_\theta(y\mid a_2(u))
\right).
$$

$D$ có thể là KL divergence, MSE giữa probabilities hoặc một consistency loss khác. Augmentations phải bảo toàn nhãn; nếu không, consistency objective ép model nhất quán trên một biến đổi sai.

### 10.4. Teacher-student và EMA teacher

Teacher có thể là:

- Model được train ở checkpoint trước.
- Ensemble predictions.
- Exponential moving average (EMA) của student weights.

EMA teacher thường tạo predictions ổn định hơn student tức thời, nhưng không loại bỏ systematic errors. Cần xác định teacher update schedule và pseudo-label refresh cadence.

### 10.5. Class imbalance trong pseudo-labeling

Một class phổ biến có thể chiếm hầu hết pseudo-labels vì teacher thiên lệch. Nên báo:

- Số lượng pseudo-label theo class.
- Confidence distribution theo class.
- Precision trên audited subset.
- Tỷ lệ unlabeled samples được giữ/bỏ theo subgroup.

Class-specific thresholds hoặc balanced sampling có thể giúp, nhưng phải tránh giữ nhiều pseudo-label sai chỉ để cân bằng count.

## 11. Weak supervision và noisy labels

Weak supervision dùng các nguồn nhãn không hoàn hảo nhưng rẻ hơn expert annotation:

- Heuristic rules.
- Keyword matching hoặc regular expressions.
- Knowledge bases.
- Distant supervision từ metadata.
- Crowdsourced labels.
- Model-generated labels.
- Existing business rules hoặc operational outcomes.

### 11.1. Labeling functions

Một labeling function $ \lambda_j(x)$ có thể trả class label, abstain hoặc weak signal. Nhiều labeling functions tạo matrix weak labels:

$$
\Lambda\in\{-1,0,\ldots,C-1\}^{N\times J},
$$

trong đó $-1$ biểu diễn abstain theo quy ước minh họa.

Một label model có thể ước lượng reliability/correlation giữa labeling functions rồi tạo probabilistic labels. Sau đó train discriminative model bằng soft labels hoặc aggregated labels.

### 11.2. Correlated labeling functions

Nếu nhiều rules gần như trùng nhau, số nguồn weak labels không đồng nghĩa với số nguồn bằng chứng độc lập. Label model cần xem xét dependency; nếu giả định độc lập sai, confidence của aggregated labels có thể quá cao.

### 11.3. Noise transition và class-conditional noise

Có thể mô hình hóa xác suất weak label $\tilde y$ thay cho true label $y$ bằng transition matrix:

$$
T_{ij}=P(\tilde y=j\mid y=i).
$$

Ma trận này giúp phân tích loại nhầm lẫn có hệ thống. Tuy nhiên, noise có thể phụ thuộc input/group và không được mô tả đầy đủ bằng một ma trận toàn cục.

### 11.4. Human review

Weak labels nên được kiểm tra trên một subset được expert adjudicate. Ước lượng precision/coverage của từng source, xác định conflict patterns và sửa labeling functions. Không coi majority vote là ground truth nếu các sources cùng dựa trên một lỗi.

### 11.5. Khi nào weak supervision phù hợp?

- Có nhiều rules hoặc metadata có liên quan.
- Expert labels đắt nhưng weak signals rẻ.
- Có thể audit chất lượng weak sources.
- Task có quy tắc hoặc tri thức domain đủ rõ.

Nếu weak sources không có thông tin dự đoán hoặc cùng sai lệch, chúng có thể làm giảm hiệu năng so với training trên một tập nhỏ labels chất lượng cao.

## 12. Active learning: chọn mẫu nào cần gán nhãn tiếp theo?

Active learning (AL) cho phép model đề xuất những samples cần annotator gán nhãn, nhằm tăng hiệu quả sử dụng annotation budget.

### 12.1. Pool-based active learning

Có một pool unlabeled $\mathcal U$. Tại vòng $r$:

1. Train model trên labeled set $\mathcal L_r$.
2. Tính acquisition score cho các mẫu trong $\mathcal U_r$.
3. Chọn batch $B_r$ để annotation.
4. Nhận labels, thêm vào $\mathcal L_{r+1}$.
5. Lặp lại cho tới khi hết budget hoặc đạt mục tiêu.

### 12.2. Uncertainty sampling

Với class probabilities $p(c\mid x)$:

**Least confidence**

$$
u_{\mathrm{LC}}(x)=1-\max_c p(c\mid x).
$$

**Margin**

$$
u_{\mathrm{margin}}(x)=
1-(p_{(1)}-p_{(2)}),
$$

trong đó $p_{(1)},p_{(2)}$ là hai probabilities lớn nhất.

**Entropy**

$$
H(x)=-\sum_c p(c\mid x)\log p(c\mid x).
$$

Uncertainty sampling chọn mẫu model chưa chắc chắn. Tuy nhiên, uncertainty cao có thể đến từ out-of-distribution noise, corrupted input hoặc ambiguity không thể giải quyết bằng annotation.

### 12.3. Diversity sampling

Nếu chỉ chọn mẫu uncertainty cao, batch có thể chứa nhiều near-duplicates. Diversity sampling chọn samples trải rộng trong embedding space hoặc các clusters khác nhau để giảm redundancy.

### 12.4. Expected model change và expected error reduction

Một số acquisition strategies ước lượng mức thay đổi model hoặc giảm validation error kỳ vọng nếu có nhãn của sample. Chúng có thể tốn compute và phụ thuộc model assumptions; cần cân nhắc lợi ích so với uncertainty/diversity baselines đơn giản.

### 12.5. Batch acquisition

Annotator thường gán nhãn theo batches. Có thể kết hợp:

- Một phần uncertainty cao.
- Một phần diversity/cluster coverage.
- Một phần random exploration.
- Quota theo class, domain hoặc subgroup.

Batch selection cần tránh gửi toàn bộ mẫu gần trùng cho annotator.

### 12.6. Cold start và exploration

Khi labeled set quá nhỏ, model uncertainty có thể không đáng tin. Bắt đầu bằng random/stratified seed set hoặc một bộ mẫu đại diện, sau đó mới chuyển dần sang active selection. Duy trì random exploration để phát hiện các vùng dữ liệu mà model chưa biết.

### 12.7. Human-in-the-loop quality

Active learning chỉ có lợi nếu annotator có thể gán nhãn chính xác và throughput không bị nghẽn. Cần đo annotation time, disagreement, abstention rate, rework và label turnaround time; không chỉ đo số mẫu được chọn.

## 13. Few-shot learning và meta-learning

Few-shot learning hướng tới tình huống mỗi class hoặc task chỉ có rất ít labeled examples. Thay vì chỉ tối ưu một classifier trên một dataset cố định, model có thể học cách thích nghi nhanh từ một số support examples.

### 13.1. N-way K-shot episodes

Một episode chọn $N$ classes và $K$ support examples mỗi class. Model dự đoán labels cho query examples:

- Support set: dữ liệu có nhãn dùng để thích nghi.
- Query set: dữ liệu đánh giá trong episode.

Episode training mô phỏng tình huống triển khai với ít examples cho class mới.

### 13.2. Metric-based few-shot learning

Model học embedding $f_\theta(x)$ sao cho examples cùng class gần nhau. Prototypical Networks tạo prototype:

$$
c_k=\frac1{|S_k|}
\sum_{(x_i,y_i)\in S_k}f_\theta(x_i).
$$

Query được phân loại theo khoảng cách tới prototypes, ví dụ:

$$
p(y=k\mid x)=
\frac{\exp(-d(f_\theta(x),c_k))}
{\sum_j\exp(-d(f_\theta(x),c_j))}.
$$

### 13.3. Optimization-based meta-learning

Model được học để thích nghi nhanh bằng một số gradient updates trên support set. MAML là một ví dụ: tối ưu initialization để sau vài bước inner-loop adaptation, query loss của task mới thấp.

### 13.4. Khi nào few-shot phù hợp?

- Có nhiều tasks/classes tương tự để meta-train.
- Mỗi task mới chỉ có ít labels.
- Có cấu trúc metric hoặc adaptation có thể tái sử dụng.
- Support/query split phản ánh đúng cách triển khai.

Few-shot không tự giải quyết domain shift lớn. Nếu task mới hoàn toàn khác meta-training tasks, model có thể không thích nghi tốt.

## 14. Data augmentation: tăng biến thiên mà không tăng nhãn mới

Data augmentation tạo các biến thể từ labeled examples với giả định nhãn không đổi:

$$
(x,y)\rightarrow(T(x),y).
$$

Điều kiện quan trọng là transformation $T$ phải bảo toàn semantics của target task.

### 14.1. Ảnh

- Crop, resize, flip, rotation ở mức phù hợp.
- Color jitter, blur, noise hoặc compression.
- MixUp/CutMix với label mixing tương ứng.
- Random erasing hoặc masking.

Không dùng horizontal flip nếu hướng trái/phải mang ý nghĩa; không crop mất tổn thương hoặc vật thể cần phân loại; không thay màu khi màu là feature chẩn đoán.

### 14.2. Âm thanh

- Time shift, gain perturbation.
- Background noise mixing.
- SpecAugment: time/frequency masking.
- Speed perturbation hoặc pitch shift khi nhãn cho phép.

Không thay đổi pitch/speed nếu nó làm biến đổi identity, emotion hoặc phonetic class mà task cần dự đoán.

### 14.3. Văn bản

- Paraphrasing có kiểm tra.
- Back translation.
- Token/span dropout.
- Thay thế từ đồng nghĩa theo ngữ cảnh.
- Prompt/template variations.

Augmentation văn bản có thể vô tình đổi polarity, negation, entity hoặc mức độ chắc chắn. Cần kiểm tra semantic preservation và tránh dùng LLM-generated labels như ground truth không kiểm chứng.

### 14.4. Chuỗi thời gian

- Jitter/noise, scaling.
- Window slicing hoặc cropping.
- Time warping.
- Channel dropout.
- Mixup giữa chuỗi tương thích.

Không đảo thứ tự thời gian hoặc warp quá mạnh nếu target phụ thuộc causal order, phase, frequency hoặc event duration.

### 14.5. Đồ thị

- Node feature masking.
- Edge dropout.
- Subgraph sampling.
- Attribute masking.

Chỉ dùng transformations bảo toàn quan hệ cần dự đoán. Edge dropout có thể xóa chính đường liên kết quyết định link prediction hoặc làm thay đổi label semantics.

### 14.6. MixUp

Với hai samples:

$$
\tilde x=\lambda x_i+(1-\lambda)x_j,
$$

$$
\tilde y=\lambda y_i+(1-\lambda)y_j,
\qquad \lambda\sim\operatorname{Beta}(\alpha,\alpha).
$$

MixUp tạo regularization bằng cách huấn luyện trên interpolation. Nó phù hợp với một số classification tasks, nhưng cần kiểm tra ý nghĩa của interpolation đối với modality và label; không áp dụng máy móc cho discrete text hoặc structured sequences.

### 14.7. Augmentation policy phải được ablation

So sánh baseline không augmentation, augmentation nhẹ và policy mạnh hơn. Theo dõi metric theo subgroup, calibration và lỗi semantic. Augmentation quá mạnh có thể làm model học invariance sai.

## 15. Synthetic data và generative augmentation

Synthetic data có thể được tạo bằng simulator, rendering engine, rule-based generator hoặc generative model.

### 15.1. Lợi ích tiềm năng

- Tạo thêm examples cho class hiếm.
- Kiểm soát điều kiện và edge cases.
- Tạo variations rẻ hơn annotation thủ công.
- Tạo dữ liệu có ground-truth chính xác trong simulator.
- Bổ sung pretraining hoặc robustness tests.

### 15.2. Rủi ro

- Synthetic distribution không giống production.
- Generator lặp lại artifacts hoặc thiếu variation thực.
- Nhãn tự động gắn cho synthetic samples có thể sai.
- Model học shortcut từ rendering style/watermarks.
- Synthetic examples có thể làm lệch class priors.

### 15.3. Domain gap

Không đánh giá synthetic augmentation chỉ bằng metric trên synthetic validation set. Cần đo trên real held-out data và phân tích performance theo source/target domains. Có thể dùng domain randomization hoặc calibrate synthetic generator để mở rộng variation, nhưng vẫn phải xác minh bằng real labels.

### 15.4. Synthetic labels và human audit

Với generative model tạo ảnh/text/audio, cần kiểm tra consistency giữa sample và label. Một subset nên được expert review; nếu không thể xác minh nhãn, dùng synthetic samples như unlabeled/pretraining data hoặc low-weight auxiliary signals thay vì coi nhãn là ground truth.

### 15.5. Privacy và provenance

Ghi nguồn tạo dữ liệu, model/version, prompt/parameters, seed và quy trình kiểm tra. Đảm bảo synthetic generation không tái tạo dữ liệu nhạy cảm hoặc nội dung có quyền sử dụng hạn chế. Không dùng synthetic data để che giấu nguồn gốc hoặc thay thế consent/permissions.

## 16. Data selection, cleaning và curriculum

### 16.1. Deduplication

Duplicate và near-duplicate samples làm số lượng thô phình lên nhưng không tăng coverage tương ứng. Dùng exact hashes, perceptual hashes, embedding similarity hoặc domain-specific deduplication; kiểm tra false positives để không xóa các ví dụ giống nhau nhưng có nhãn khác hợp lệ.

### 16.2. Remove hoặc retain noisy samples?

Không phải sample khó nào cũng là noise. Trước khi loại:

- Kiểm tra label correctness.
- Kiểm tra input corruption.
- Xác định sample thuộc rare but valid subgroup hay outlier không liên quan.
- Đánh giá ảnh hưởng tới target distribution.

Loại toàn bộ outliers có thể làm model kém robust ở production.

### 16.3. Curriculum learning

Có thể bắt đầu với samples dễ rồi dần đưa samples khó vào training. Curriculum hữu ích khi difficulty score đáng tin và giúp optimization ổn định. Tuy nhiên, nếu chỉ train trên easy examples, model có thể không học rare/hard cases.

### 16.4. Importance sampling

Sampling weights có thể tăng cơ hội chọn class hiếm hoặc vùng dữ liệu có giá trị. Cần phân biệt oversampling với thay đổi target distribution: nếu dùng sampling không đồng đều, có thể cần loss weighting hoặc calibration để dự đoán đúng deployment priors.

### 16.5. Data-centric iteration

Sau mỗi vòng error analysis:

1. Gom lỗi theo class, subgroup, quality và source.
2. Chọn nhóm lỗi có ảnh hưởng lớn nhất.
3. Xác định nguyên nhân là thiếu coverage, label noise, model bias hay task ambiguity.
4. Bổ sung/review dữ liệu có mục tiêu.
5. Train lại với cùng evaluation protocol.

Data-centric improvement cần lưu dataset versions và provenance để biết chính xác thay đổi nào tạo ra kết quả.

## 17. Quy trình lựa chọn chiến lược

Có thể dùng quy trình sau thay cho việc chọn phương pháp theo xu hướng.

### Bước 1 — Xác định primary metric và error cost

Viết rõ model cần dự đoán gì và tại thời điểm nào; ai sử dụng output và quyết định nào được đưa ra; sai positive/negative có chi phí khác nhau không; cần metric tổng thể hay theo class/subgroup; latency, memory, privacy và annotation budget giới hạn ra sao.

Nếu chưa rõ primary objective, không thể xác định auxiliary strategy có ích hay không.

### Bước 2 — Kiểm tra dữ liệu và nhãn

Đo số nguồn độc lập, class support, subgroup coverage, label quality, missingness, duplicates và domain shift. Kiểm tra leakage và split policy trước khi huấn luyện.

### Bước 3 — Lập supervised baselines

Huấn luyện baseline với nhiều label budgets. Dùng model đơn giản và pretrained baseline nếu có. Đo learning curve, train/validation gap và uncertainty qua repeated subsets.

### Bước 4 — Chọn chiến lược theo bottleneck

- Có pretrained checkpoint phù hợp: bắt đầu bằng transfer learning.
- Có nhiều unlabeled target data: thử SSL pretraining/adaptation.
- Có ít labels nhưng nhiều unlabeled examples cùng distribution: thử semi-supervised learning.
- Có rules/metadata/weak sources: thử weak supervision và audit.
- Có pool unlabeled lớn và annotator giới hạn: thử active learning.
- Có nhiều tasks/classes liên quan, mỗi task rất ít examples: cân nhắc few-shot/meta-learning.
- Có transformations bảo toàn semantics: thử augmentation.
- Thiếu subgroup/condition cụ thể: targeted data collection và stratified annotation.
- Nhãn mơ hồ: sửa task definition hoặc annotation guidelines trước.

### Bước 5 — Ước lượng chi phí toàn vòng đời

Tính annotation, review, compute, storage, serving latency, model maintenance và chi phí cập nhật khi data distribution thay đổi. Một phương pháp tăng 1 điểm metric nhưng tăng nhiều lần chi phí annotation có thể không phù hợp.

### Bước 6 — Ablation có kiểm soát

Thêm từng chiến lược một vào baseline. Giữ split, evaluation set và training budget phù hợp. Đo primary metric, subgroup metrics, calibration, robustness và cost.

### Bước 7 — Chọn phương án theo constraint

Không nhất thiết chọn phương pháp có metric cao nhất nếu vượt ngân sách hoặc latency. Chọn phương án nằm trên trade-off frontier giữa quality, annotation cost, compute và robustness.

### Decision matrix

| Dấu hiệu quan sát | Ưu tiên thử | Cần kiểm tra trước |
| --- | --- | --- |
| Ít nhãn, pretrained features tốt | Frozen head / fine-tuning | Source-target similarity |
| Nhiều unlabeled data cùng domain | SSL hoặc Semi-SL | Distribution match và privacy |
| Model không chắc chắn trên pool lớn | Active learning | Uncertainty calibration và duplicate rate |
| Có rules/domain heuristics | Weak supervision | Correlation/noise của labeling functions |
| Một số class/subgroups thiếu examples | Targeted annotation / rebalancing | Class/subgroup definitions |
| Train cao, validation thấp | Audit, augmentation, regularization | Split leakage và label noise |
| Validation thấp trên domain mới | Domain adaptation / targeted collection | Shift type và target labels |
| Metric plateau dù tăng labels | Model/task/feature review | Learning curve và label ceiling |

## 18. Đánh giá label efficiency và annotation economics

### 18.1. Label efficiency

Một phương pháp data-efficient nên đạt cùng quality với ít labeled examples hơn hoặc đạt quality cao hơn trong cùng budget.

Có thể định nghĩa budget cần để đạt ngưỡng metric $M^*$:

$$
n^*=\min\{n:M(n)\ge M^*\}.
$$

Label saving so với baseline:

$$
\operatorname{Saving}=
1-\frac{n^*_{\mathrm{method}}}
{n^*_{\mathrm{baseline}}}.
$$

Nếu method không đạt ngưỡng trong budget khảo sát, báo không đạt thay vì ngoại suy.

### 18.2. Annotation cost

Tổng chi phí nhãn có thể mô hình hóa:

$$
C_{\mathrm{label}}=
N_a c_a+N_r c_r+C_{\mathrm{adjudication}},
$$

trong đó $N_a$ là số annotations, $c_a$ là chi phí trung bình mỗi annotation, $N_r$ là số reviews và $c_r$ là chi phí mỗi review.

Với nhãn nhiều mức độ phức tạp, tính chi phí theo loại task hoặc thời gian thực tế thay vì dùng một mức giá trung bình gây sai lệch.

### 18.3. Total cost of ownership

So sánh:

$$
C_{\mathrm{total}}=
C_{\mathrm{label}}+
C_{\mathrm{compute}}+
C_{\mathrm{storage}}+
C_{\mathrm{serving}}+
C_{\mathrm{maintenance}}.
$$

Đây là mô hình kế toán đơn giản; tùy dự án có thể thêm chi phí compliance, privacy review, data acquisition và human escalation.

### 18.4. Annotation throughput và quality

Active learning có thể giảm số mẫu cần label nhưng làm tăng độ phức tạp giao diện/annotation vì samples được chọn thường khó. Cần đo thời gian mỗi label, disagreement, review rate và annotator fatigue. Một pool random có thể rẻ hơn trên mỗi mẫu nhưng cần nhiều mẫu hơn để đạt cùng quality.

### 18.5. So sánh ở cùng budget và cùng target quality

Nên báo metric tại cùng số labels; metric tại cùng annotation hours/cost; số labels cần để đạt một quality threshold; và total training/serving cost. Chỉ báo metric ở cùng số samples có thể thiên lệch nếu mỗi sample có chi phí annotation rất khác nhau.

## 19. Ví dụ theo modality

### 19.1. Ảnh: phân loại lỗi sản phẩm

Một dây chuyền có nhiều ảnh sản phẩm nhưng chỉ một số ít ảnh lỗi được chuyên gia xác nhận. Bước đầu kiểm tra class support theo loại lỗi, camera/line, ca sản xuất và vật liệu. Nếu pretrained visual encoder hoạt động tốt, thử frozen head và fine-tuning. Nếu có nhiều ảnh chưa gán nhãn từ cùng dây chuyền, thử SSL hoặc semi-supervised learning. Nếu expert review bị giới hạn, active learning có thể chọn ảnh không chắc chắn nhưng cần thêm diversity sampling để tránh gửi nhiều ảnh gần trùng.

Augmentation có thể thay đổi ánh sáng hoặc noise nếu các biến đổi đó giữ nguyên lỗi; không crop mất vùng lỗi hoặc biến dạng hình học làm đổi loại defect.

### 19.2. Âm thanh: phát hiện sự kiện hiếm

Audio recordings có thể dài nhưng sự kiện mục tiêu chỉ xuất hiện vài giây. Đếm số clips là chưa đủ; cần đếm event instances độc lập, người nói, thiết bị và môi trường. Có thể dùng pretrained audio encoder, weak labels từ metadata hoặc event detectors, rồi expert audit các candidates. Active learning nên cân bằng uncertainty với coverage theo thiết bị và môi trường.

Không chia random audio windows từ cùng recording vào train/test. Một đoạn âm thanh lặp lại hoặc gần nhau có thể tạo leakage.

### 19.3. Văn bản: phân loại intent

Một tập nhỏ intent labels có thể kết hợp với pretrained language model. Kiểm tra paraphrases, spelling variants, dialects, short/long utterances và intents mới. Weak supervision có thể dùng rules/keywords nhưng phải audit false positives; active learning chọn câu mơ hồ hoặc gần ranh giới classes.

Text augmentation bằng paraphrase phải giữ nguyên intent, entity và negation. Nếu model pretrained đã có representation tốt, fine-tuning nhẹ có thể hiệu quả hơn tự pretrain từ đầu.

### 19.4. Chuỗi thời gian: dự báo cảm biến

Có thể có nhiều unlabeled sensor streams nhưng target outcomes chỉ được đo ở một số windows. Cần split theo thiết bị/thời gian, kiểm tra missingness và sensor calibration. SSL masked reconstruction hoặc forecasting pretext task có thể học temporal patterns; nhưng phải tránh future leakage và đảm bảo input features có sẵn tại prediction time.

### 19.5. Đồ thị: node classification

Nhiều nodes không đồng nghĩa nhiều independent labels vì nodes chia sẻ edges và community structure. Có thể pretrain graph representations, dùng label propagation hoặc semi-supervised node learning. Split theo temporal graph snapshot hoặc graph entities theo mục tiêu; tránh dùng edges/labels từ tương lai.

## 20. Ví dụ PyTorch: learning curve và uncertainty sampling

Các đoạn code dưới đây minh họa hai công cụ cơ bản. Chúng không thay thế split design, annotation workflow hoặc kiểm định chất lượng labels.

### 20.1. Tạo các label budgets cố định

~~~python
import numpy as np


def make_stratified_budget_indices(labels, budget, rng):
    labels = np.asarray(labels)
    classes, counts = np.unique(labels, return_counts=True)
    total = len(labels)
    if budget > total:
        raise ValueError("budget cannot exceed the labeled pool")

    raw_quota = counts / counts.sum() * budget
    quota = np.floor(raw_quota).astype(int)
    remainder = budget - quota.sum()

    # Allocate remaining slots by largest fractional remainder.
    order = np.argsort(-(raw_quota - quota))
    for index in order[:remainder]:
        quota[index] += 1

    selected = []
    for cls, n_take in zip(classes, quota):
        candidates = np.flatnonzero(labels == cls)
        if n_take:
            selected.extend(rng.choice(candidates, n_take, replace=False))

    return np.asarray(selected, dtype=int)
~~~

Hàm trên giữ class proportions gần với pool. Với grouped data, cần thay sampling để chọn group độc lập trước rồi chọn samples trong group; không dùng stratification theo row nếu rows cùng một subject/session có tương quan.

Nếu budget nhỏ đến mức một class hiếm nhận quota bằng 0, đó là giới hạn thật của budget. Có thể thiết kế minimum support cho mục tiêu đánh giá riêng, nhưng phải báo rõ sampling đã lệch khỏi deployment class proportions.

### 20.2. Chạy repeated learning curve

~~~python
def evaluate_learning_curve(
    train_once,
    evaluate,
    labels,
    budgets,
    repeats=5,
    seed=123,
):
    results = {}

    for budget in budgets:
        scores = []
        for repeat in range(repeats):
            indices = make_stratified_budget_indices(
                labels,
                budget,
                np.random.default_rng(seed + repeat),
            )
            model = train_once(indices)
            scores.append(evaluate(model))

        results[budget] = {
            "mean": float(np.mean(scores)),
            "std": float(np.std(scores, ddof=1)) if len(scores) > 1 else 0.0,
            "scores": scores,
        }

    return results
~~~

train_once phải dùng cùng validation set, preprocessing và training protocol giữa budgets. Nếu mỗi budget được train tới early stopping, ghi lại số optimizer updates; nếu mục tiêu so sánh sample efficiency dưới compute cố định, giữ training budget phù hợp giữa các runs.

### 20.3. Entropy scores cho active learning

~~~python
import torch


@torch.no_grad()
def entropy_acquisition(model, unlabeled_loader, device):
    model.eval()
    all_scores = []
    all_indices = []

    for inputs, sample_ids in unlabeled_loader:
        inputs = inputs.to(device)
        logits = model(inputs)
        probabilities = torch.softmax(logits, dim=-1)
        entropy = -(
            probabilities
            * probabilities.clamp_min(1e-12).log()
        ).sum(dim=-1)

        all_scores.append(entropy.cpu())
        all_indices.extend(sample_ids.tolist())

    scores = torch.cat(all_scores)
    order = torch.argsort(scores, descending=True)
    selected_ids = [all_indices[i] for i in order.tolist()]
    return selected_ids, scores[order]
~~~

Entropy scores chỉ là một acquisition signal. Hàm trả sample IDs và scores theo thứ tự uncertainty giảm dần; caller có thể lấy prefix theo batch annotation budget. Trước khi gửi cho annotators, cần deduplicate, áp dụng subgroup quotas hoặc diversity selection và kiểm tra input quality. Model calibration kém có thể khiến entropy ranking không đáng tin.

### 20.4. Pseudo-labeling với confidence threshold

~~~python
@torch.no_grad()
def make_pseudo_labels(teacher, inputs, threshold=0.95):
    teacher.eval()
    probabilities = torch.softmax(teacher(inputs), dim=-1)
    confidence, pseudo_labels = probabilities.max(dim=-1)
    keep = confidence >= threshold
    return pseudo_labels, confidence, keep
~~~

Threshold 0,95 chỉ là ví dụ. Cần chọn trên validation/audited data, kiểm tra precision theo class và tránh chỉ giữ pseudo-labels của class phổ biến. Không dùng test labels để tune threshold.

## 21. Case study: phân loại lỗi bề mặt với ngân sách nhãn giới hạn

Một nhà máy muốn phân loại ảnh bề mặt sản phẩm thành bốn nhóm: bình thường, trầy xước, nứt và biến dạng. Dây chuyền lưu nhiều ảnh nhưng chỉ một phần nhỏ được chuyên gia xác nhận. Lỗi nứt hiếm và có chi phí bỏ sót cao; ảnh được chụp từ nhiều camera và ca vận hành.

### 21.1. Xác định giới hạn dữ liệu

Không chỉ đếm tổng số ảnh. Cần thống kê:

- Số sản phẩm độc lập và số ảnh mỗi sản phẩm.
- Support từng class theo camera, line và ca.
- Số mẫu lỗi được expert xác nhận.
- Tỷ lệ ảnh mờ, thiếu sáng hoặc bị che.
- Disagreement giữa các chuyên gia về ranh giới nứt/trầy.
- Tỷ lệ ảnh gần trùng từ cùng sản phẩm.

Split theo product ID hoặc batch/line theo mục tiêu generalization, không random split theo ảnh.

### 21.2. Thiết lập baseline

Sử dụng pretrained visual encoder và một classifier head. Tạo learning curve ở các label budgets khác nhau; giữ test set theo camera/line hoặc thời gian để đo generalization. Báo macro-F1, recall của class nứt, precision, calibration và false-negative cost.

### 21.3. Chọn chiến lược

- Nếu frozen features đã tốt: dùng transfer learning và fine-tune một phần backbone.
- Nếu có nhiều ảnh chưa nhãn từ đúng dây chuyền: thử SSL hoặc semi-supervised learning.
- Nếu expert annotation là bottleneck: thử active learning, kết hợp uncertainty và diversity.
- Nếu metadata/rules phát hiện được một số loại defect: thử weak supervision nhưng audit false positives.
- Nếu class nứt quá hiếm: thu thập có mục tiêu và tăng coverage theo camera/line, không chỉ oversample ảnh trầy.
- Nếu annotation disagreement cao: sửa guideline và expert adjudication trước khi mở rộng nhãn.

### 21.4. So sánh dưới cùng budget

Giả sử ngân sách là 20 giờ chuyên gia. So sánh random sampling, uncertainty-only active learning và hybrid uncertainty+diversity. Cùng một số giờ annotation, đo:

- Số ảnh hoàn tất và số ảnh cần adjudication.
- Số sản phẩm độc lập được bao phủ.
- Recall class nứt trên held-out set.
- Macro-F1 và calibration.
- Performance theo camera/line.

Không kết luận active learning tốt hơn nếu chỉ chọn nhiều mẫu khó nhưng chuyên gia mất nhiều thời gian hơn và số nhãn hoàn tất thấp hơn.

### 21.5. Quy tắc quyết định

Nếu learning curve còn tăng mạnh và coverage tốt, tiếp tục thu thêm labels. Nếu tổng metric plateau nhưng recall nứt thấp, tập trung targeted annotation cho nứt. Nếu performance kém riêng trên camera mới, cần target-domain samples hoặc adaptation. Nếu expert disagreement là nguyên nhân chính, cải thiện label definition trước khi thêm data.

## 22. Các lỗi thường gặp

1. **Đếm crops/frames như samples độc lập:** đánh giá quá cao lượng dữ liệu thực.
2. **Chỉ xem tổng sample count:** bỏ sót thiếu coverage ở class/subgroup.
3. **Dùng accuracy cho dataset lệch lớp:** che giấu recall kém của class hiếm.
4. **Random split trước khi group:** gây leakage giữa cùng subject/session/product.
5. **Thay đổi test set theo label budget:** learning curve không còn so sánh trực tiếp.
6. **Chỉ chạy một seed:** không thấy uncertainty do subset hoặc initialization.
7. **Kết luận plateau từ hai điểm:** cần đủ budget points và error bars.
8. **Ngoại suy power law quá xa:** dự báo nhu cầu labels không đáng tin.
9. **Thêm nhiều nhãn nhiễu:** tăng quantity nhưng không tăng information.
10. **Dùng SSL trên unlabeled data sai domain:** representation học không phục vụ target.
11. **Pseudo-label threshold quá thấp:** confirmation bias tích lũy.
12. **Chỉ giữ pseudo-label class phổ biến:** làm lệch thêm class distribution.
13. **Weak labeling functions tương quan:** overestimate confidence của aggregated labels.
14. **Active learning chỉ chọn uncertainty:** batch gần trùng hoặc chứa noise/OOD.
15. **Không có random exploration:** bỏ sót vùng dữ liệu model chưa biết.
16. **Few-shot thiếu task diversity:** meta-training không đại diện task mới.
17. **Augmentation đổi semantics:** nhãn gốc không còn đúng sau transform.
18. **Synthetic data chỉ kiểm tra trên synthetic test:** không phát hiện domain gap với dữ liệu thật.
19. **Loại toàn bộ outliers:** loại luôn rare but valid cases.
20. **Tối ưu metric mà quên chi phí:** phương pháp không khả thi trong annotation/serving budget.
21. **Dùng test set để chọn strategy:** gây selection bias.
22. **Coi “ít dữ liệu” là nguyên nhân mặc định:** bỏ qua task ambiguity, label quality, model mismatch hoặc optimization.

## 23. Bài tập tự luyện

### Bài A — Phân biệt các dạng thiếu hụt

Một dataset có 200.000 ảnh, nhưng 90% đến từ một camera và chỉ có 30 ảnh độc lập thuộc class lỗi nghiêm trọng. Hãy nêu ít nhất ba dạng thiếu dữ liệu đang tồn tại và đề xuất cách đo thêm.

### Bài B — Lợi ích biên

Validation macro-F1 là 0,72 với 500 labels và 0,78 với 1.000 labels. Tính cải thiện trung bình trên mỗi 100 labels bổ sung. Nêu hai điều kiện cần giữ cố định để diễn giải kết quả.

### Bài C — Power law

Một error curve được xấp xỉ $E(n)=0,10+2n^{-0,5}$. Tính error dự kiến tại $n=400$. Vì sao không nên xem 0,10 là lower bound chắc chắn của bài toán?

### Bài D — Chọn chiến lược

Có 2.000 labels chất lượng cao, 500.000 unlabeled samples từ đúng domain và một pretrained model từ domain gần. Đề xuất ba baseline theo thứ tự hợp lý và giải thích mục tiêu của từng baseline.

### Bài E — Active learning

Một batch uncertainty sampling gồm 100 samples nhưng 70 samples gần như duplicate từ cùng một recording. Nêu vấn đề và đề xuất cách sửa acquisition strategy.

### Bài F — Semi-supervised learning

Teacher có confidence cao trên unlabeled data nhưng audited precision của pseudo-label class hiếm thấp. Đề xuất ít nhất ba cách giảm confirmation bias.

### Bài G — Annotation economics

Phương pháp A đạt target metric với 1.000 labels, mỗi label tốn 2 phút. Phương pháp B đạt cùng target với 700 labels, nhưng mỗi label tốn 4 phút và 20% cần expert review thêm 3 phút. Tính tổng phút annotation/review của mỗi phương pháp, giả sử tất cả labels của B đều được tạo và 20% cần review.

### Đáp án tự đối chiếu

**A.** Có thiếu coverage theo camera, thiếu class support độc lập cho lỗi nghiêm trọng và có thể có group correlation/duplicate. Cần đếm unique products/batches, class support theo camera/line, near-duplicate rate và error cost theo class.

**B.** Cải thiện là $0,06/500=0,00012$ macro-F1 mỗi label, tương đương 0,012 điểm macro-F1 trên 100 labels nếu biểu diễn theo thang 0–1 (0,012 tuyệt đối). Cần giữ validation/test split cố định, model/training protocol và metric definition nhất quán; đồng thời lặp nhiều seeds/subsamples.

**C.** $E(400)=0,10+2/\sqrt{400}=0,10+0,10=0,20$. Giá trị 0,10 là asymptote của mô hình xấp xỉ trong regime giả định, không phải lower bound chắc chắn; fit sai hoặc model/data regime thay đổi có thể làm dự báo sai.

**D.** Baseline 1: pretrained model + frozen head để đo chất lượng representation. Baseline 2: fine-tune có kiểm soát để thích nghi target labels. Baseline 3: SSL/domain adaptation trên unlabeled target data rồi fine-tune; so sánh xem unlabeled data có thêm giá trị so với transfer learning thuần không.

**E.** Batch thiếu diversity và lãng phí annotation budget. Thêm deduplication, embedding clustering/diversity sampling, group quotas và random exploration; chọn samples từ nhiều recordings/conditions.

**F.** Dùng class-specific thresholds đã audit, calibrate teacher, oversample/targeted review class hiếm, áp dụng uncertainty-aware soft labels hoặc consistency loss, giới hạn pseudo-label contribution và kiểm tra precision theo subgroup trước khi mở rộng.

**G.** A: $1.000\times2=2.000$ phút. B: annotation $700\times4=2.800$ phút; review $700\times0,2\times3=420$ phút; tổng $3.220$ phút. B dùng ít labels hơn nhưng tốn nhiều thời gian hơn, nên không hiệu quả hơn theo tổng phút.

## 24. Checklist xác định giới hạn dữ liệu và chọn chiến lược

- [ ] Xác định primary task, decision time và metric/error cost.
- [ ] Đếm samples thô và đơn vị độc lập.
- [ ] Thống kê class support và subgroup/condition coverage.
- [ ] Audit label quality, ambiguity và annotator agreement.
- [ ] Kiểm tra missingness, duplicates và domain shift.
- [ ] Thiết kế split theo patient/speaker/session/device/source phù hợp.
- [ ] Giữ validation/test cố định qua label budgets.
- [ ] Xây dựng learning curves với nhiều budgets và repeated subsets.
- [ ] Báo uncertainty/confidence intervals ở cấp đơn vị độc lập.
- [ ] Ước lượng marginal gain và label budget cần đạt target quality.
- [ ] Thiết lập frozen/pretrained và supervised baselines.
- [ ] Chọn SSL/Semi-SL/weak supervision/active learning/few-shot theo bottleneck.
- [ ] Kiểm tra semantic preservation của augmentation.
- [ ] Audit pseudo-labels và weak labels theo class/subgroup.
- [ ] Kết hợp uncertainty với diversity và random exploration trong active learning.
- [ ] Đánh giá synthetic data trên real held-out distribution.
- [ ] Đo annotation hours, review cost, compute và serving cost.
- [ ] Chạy ablation có kiểm soát, nhiều seeds và error analysis.
- [ ] Chọn phương án theo quality, coverage, robustness và total cost.
- [ ] Lưu data provenance, dataset version, split, seeds và protocol.

**Kết luận:** Xác định giới hạn dữ liệu gán nhãn đòi hỏi nhìn vượt ra ngoài tổng sample count để xem số nguồn độc lập, class/subgroup coverage, chất lượng nhãn, domain shift và độ bất định của metric. Learning curves cho biết giá trị biên của labels; error analysis chỉ ra bottleneck; ngân sách annotation xác định chiến lược khả thi. Transfer learning, self-supervised, semi-supervised, weak supervision, active learning, few-shot và augmentation là các công cụ bổ sung nhau nhưng phải được chọn theo loại thiếu hụt cụ thể. Trong **AI_DEEP_LEARNING**, phương pháp data-efficient chỉ được xem là hiệu quả khi cải thiện primary task trên validation/test protocol không leakage, với chi phí và điều kiện triển khai được đo rõ ràng.
