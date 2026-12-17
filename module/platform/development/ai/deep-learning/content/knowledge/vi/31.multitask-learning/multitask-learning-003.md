# Lựa chọn tác vụ bổ trợ theo mối quan hệ với nhiệm vụ chính

Trong học đa nhiệm (Multi-Task Learning, MTL), một mô hình học đồng thời nhiều mục tiêu bằng cách chia sẻ một phần biểu diễn hoặc tham số. **Nhiệm vụ chính** là mục tiêu mà hệ thống cần tối ưu; **tác vụ bổ trợ** cung cấp thêm tín hiệu giám sát, giúp mô hình học những đặc trưng có ích cho nhiệm vụ chính. Chọn tác vụ bổ trợ vì vậy là một quyết định về dữ liệu, biểu diễn và tối ưu hóa, không chỉ là chọn các nhãn có vẻ liên quan.

Một tác vụ bổ trợ tốt thường chia sẻ thông tin có ích với nhiệm vụ chính, có nhãn đủ tin cậy, có dữ liệu phù hợp và không tạo xung đột gradient quá lớn. Một tác vụ có tương quan thống kê với nhiệm vụ chính vẫn có thể gây hại nếu nó khuyến khích mô hình học shortcut, chi phối representation hoặc làm giảm hiệu năng trên nhóm quan trọng. Ngược lại, một tác vụ không giống nhiệm vụ chính về đầu ra vẫn có thể hữu ích nếu nó buộc backbone học cấu trúc chung cần thiết.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài thuộc chương **Học đa nhiệm**, tập trung vào cách lựa chọn tác vụ bổ trợ theo mối quan hệ với nhiệm vụ chính.

Sau bài học, người học có thể:

- Xác định nhiệm vụ chính, tác vụ bổ trợ và phần tham số được chia sẻ.
- Phân biệt quan hệ ngữ nghĩa, quan hệ dữ liệu và quan hệ gradient giữa các tác vụ.
- Nhận diện positive transfer, negative transfer và task interference.
- Đề xuất tác vụ bổ trợ dựa trên cấu trúc chung, label availability và mục tiêu triển khai.
- Đo task affinity bằng thống kê dữ liệu, representation và gradient diagnostics.
- Xử lý nhãn thiếu, lệch phân phối và chất lượng annotation khác nhau.
- Phân biệt chọn task với chọn loss weight hoặc chọn kiến trúc chia sẻ.
- Thiết kế ablation để xác nhận tác vụ bổ trợ thực sự giúp nhiệm vụ chính.
- Triển khai masked multi-task loss cơ bản bằng PyTorch.

## 1. Nhiệm vụ chính và tác vụ bổ trợ

### 1.1. Định nghĩa

Gọi \(T_0\) là nhiệm vụ chính, còn \(T_1,\ldots,T_K\) là các tác vụ bổ trợ. Mô hình có thể có backbone dùng chung \(f_\theta(x)\) và các task heads riêng:

\[
h=f_\theta(x),\qquad
\hat y_k=g_{\phi_k}(h).
\]

Trong đó \(\theta\) là tham số shared representation; \(\phi_k\) là tham số head của tác vụ \(T_k\). Mỗi tác vụ có loss \(\mathcal L_k\), và objective tổng có dạng:

\[
\mathcal L_{\mathrm{total}}
=\mathcal L_0+\sum_{k=1}^{K}\lambda_k\mathcal L_k.
\]

Nhiệm vụ chính thường có trọng số hoặc tiêu chí chọn checkpoint được ưu tiên. Các tác vụ bổ trợ chỉ có giá trị nếu chúng cải thiện khả năng giải quyết \(T_0\), khả năng tổng quát hóa hoặc một ràng buộc sản phẩm đã xác định.

### 1.2. Ví dụ

Một hệ thống camera cần nhận diện loại phương tiện. Nhiệm vụ chính là phân loại xe hơi, xe máy, xe buýt và xe tải. Các tác vụ bổ trợ có thể là:

- Object localization: dự đoán bounding box.
- Segmentation: phân vùng phương tiện.
- Attribute prediction: dự đoán màu hoặc trạng thái đèn.
- Scene classification: nhận diện đường phố, bãi đỗ hoặc đường cao tốc.
- Rotation prediction hoặc self-supervised feature task.

Localization và segmentation có thể giúp backbone học hình dạng và vùng đối tượng. Scene classification có thể giúp hiểu bối cảnh nhưng cũng có thể khiến classifier dựa vào background thay vì phương tiện. Chọn task cần dựa trên giả thuyết và kiểm chứng.

### 1.3. Mục tiêu không phải tối đa số lượng task

Thêm task làm tăng số nhãn, head, compute và độ phức tạp vận hành. Mỗi task mới có thể:

- Tăng tín hiệu giám sát và cải thiện representation.
- Cải thiện robustness hoặc data efficiency.
- Tạo gradient conflict và negative transfer.
- Làm batch sampling hoặc label pipeline phức tạp hơn.
- Làm model học shortcut liên quan tới nhãn phụ.

Do đó nên bắt đầu từ một main-task baseline, thêm từng task có giả thuyết rõ và giữ lại task có lợi ích đo được.

### 1.4. Sơ đồ kiến trúc

~~~mermaid
flowchart TD
    X["Input x"] --> B["Shared backbone f_theta"]
    B --> H0["Main task head"]
    B --> H1["Auxiliary head 1"]
    B --> H2["Auxiliary head 2"]
    H0 --> L0["Main loss L0"]
    H1 --> L1["Aux loss L1"]
    H2 --> L2["Aux loss L2"]
    L0 --> SUM["Weighted objective"]
    L1 --> SUM
    L2 --> SUM
    SUM --> UP["Update shared and task-specific parameters"]
~~~

Sơ đồ giả định các task dùng chung backbone. Trong thực tế có thể chỉ chia sẻ một số tầng, dùng adapter riêng hoặc tách encoder theo modality. Mức chia sẻ là quyết định kiến trúc riêng với quyết định chọn task.

### 1.5. Ba câu hỏi trước khi thêm task

1. **Thông tin nào được chia sẻ?** Các task có cần cùng visual, temporal, linguistic hoặc relational features không?
2. **Tín hiệu bổ trợ có đáng tin?** Nhãn có chính xác, đầy đủ và đại diện cho deployment không?
3. **Tác động tới main task là gì?** Hiệu năng \(T_0\) có cải thiện trên validation/test độc lập và các subgroup quan trọng không?

Nếu chưa trả lời được ba câu hỏi này, task candidate mới chỉ là một giả thuyết, chưa phải lựa chọn đã được chứng minh.

## 2. Các loại quan hệ giữa tác vụ

### 2.1. Quan hệ ngữ nghĩa (semantic relationship)

Hai task có thể liên quan vì chúng mô tả cùng một đối tượng hoặc hiện tượng. Ví dụ nhận diện vật thể và phân đoạn vật thể cùng liên quan đến hình dạng, biên và thành phần của ảnh. Dự đoán tuổi và nhận diện danh tính cũng có thể cùng dùng đặc trưng khuôn mặt, nhưng mục tiêu và yêu cầu riêng tư khác nhau.

Quan hệ ngữ nghĩa giúp đề xuất candidate, nhưng không bảo đảm transfer tích cực. Một task có thể cần invariant khác task kia; ví dụ identity recognition muốn bỏ qua ánh sáng, còn illumination estimation cần giữ thông tin ánh sáng.

### 2.2. Quan hệ cấu trúc (structural relationship)

Các task có thể chia sẻ cấu trúc của input/output:

- Classification và detection cùng cần feature phân biệt đối tượng.
- Speech recognition và speaker-independent phoneme prediction cùng xử lý cấu trúc âm thanh.
- Forecasting và missing-value imputation cùng cần hiểu dynamics chuỗi thời gian.
- Node classification và link prediction cùng dùng graph topology/neighbor context.

Structural relationship thường là tín hiệu tốt để xem xét chia sẻ backbone hoặc intermediate representations.

### 2.3. Quan hệ nhân quả và thứ bậc

Một task có thể cung cấp thông tin gần với cơ chế tạo ra target chính. Ví dụ trong chẩn đoán ảnh, segmentation vùng tổn thương có thể bổ trợ phân loại bệnh; trong robot, depth estimation có thể bổ trợ obstacle detection.

Tuy nhiên, tương quan không đồng nghĩa quan hệ nhân quả. Nếu segmentation label chỉ được tạo sau khi chuyên gia biết class, task phụ có thể phản ánh cùng annotation decision hơn là một tín hiệu độc lập. Cần hiểu quy trình tạo nhãn trước khi diễn giải transfer.

### 2.4. Quan hệ phân phối dữ liệu

Hai task có thể dùng chung input nhưng khác sample coverage. Một task phụ chỉ được gán nhãn trên ảnh sáng ban ngày có thể làm backbone thiên về daytime, trong khi main task phải hoạt động ban đêm. So sánh:

- Input source và preprocessing.
- Time range, entity và acquisition devices.
- Class/attribute prevalence.
- Missing-label patterns.
- Train/validation/deployment domain.

Task liên quan về semantic nhưng khác domain có thể gây domain bias nếu không kiểm soát sampling.

### 2.5. Quan hệ representation

Hai task có affinity về representation nếu cùng cần một số đặc trưng trung gian. Ví dụ:

- Classification và localization cùng cần object-level features.
- Speech activity detection và speech recognition cùng cần acoustic features.
- Sentiment classification và emotion classification có thể chia sẻ một số lexical/prosodic cues.

Affinity nên được đánh giá trên representation của backbone hoặc bằng thí nghiệm transfer, không chỉ dựa trên tên task.

### 2.6. Quan hệ gradient

Trong shared parameters, gradient từ các task có thể cùng hướng hoặc đối nghịch. Với shared parameters \(\theta\), đặt:

\[
g_i=\nabla_\theta\mathcal L_i.
\]

Cosine similarity:

\[
\operatorname{cos}(g_i,g_j)
=\frac{g_i^\top g_j}
{\|g_i\|_2\|g_j\|_2}.
\]

- Cosine dương: hai gradient có thành phần cùng hướng tại batch/step đó.
- Gần 0: gradient gần trực giao.
- Âm: có thành phần xung đột.

Gradient affinity là diagnostic cục bộ, phụ thuộc batch, checkpoint và layer. Nó không phải bằng chứng nhân quả rằng task luôn hữu ích hoặc có hại.

### 2.7. Positive transfer

Positive transfer xảy ra khi thêm task bổ trợ cải thiện main task so với baseline hợp lý. Lợi ích có thể đến từ:

- Regularization của shared representation.
- Thêm supervision cho feature dùng chung.
- Chia sẻ dữ liệu hoặc tăng effective sample coverage.
- Học invariance hoặc cấu trúc cần thiết cho main task.

Đánh giá phải so với main-only model có ngân sách tuning và compute phù hợp.

### 2.8. Negative transfer

Negative transfer xảy ra khi học chung làm main task kém hơn so với học riêng hoặc baseline thích hợp. Nguyên nhân:

- Task cần representation/invariance khác nhau.
- Gradient conflict kéo dài.
- Task phụ có nhãn nhiễu hoặc thiếu cân bằng.
- Loss/gradient của task phụ chi phối shared layers.
- Task phụ khuyến khích shortcut không hữu ích.
- Sampling ưu tiên domain của task phụ.

### 2.9. Task interference và task competition

Task interference là tác động cạnh tranh giữa các mục tiêu khi chia sẻ tham số. Một task có thể tăng metric riêng nhưng làm giảm hiệu năng main task. Vì vậy không đánh giá MTL bằng tổng loss hoặc average task score đơn giản nếu nhiệm vụ chính có ưu tiên khác.

### 2.10. Correlation không đồng nghĩa task affinity

Hai label có thể tương quan cao vì dataset collection bias, ví dụ ảnh lớp “xe cứu thương” thường có background bệnh viện. Một task phụ dự đoán background có thể đạt accuracy cao và tương quan với main label, nhưng làm model dựa vào context thay vì hình dạng xe. Khi đổi domain, transfer có thể đảo chiều.

## 3. Phân loại candidate auxiliary tasks

### 3.1. Task cùng modality

Candidate cùng modality dùng chung encoder tự nhiên:

- Ảnh: classification, detection, segmentation, depth, keypoint, attributes.
- Âm thanh: speech activity, phoneme, speaker, emotion, acoustic scene.
- Văn bản: language modeling, token tagging, syntactic/semantic labels.
- Chuỗi thời gian: forecasting, imputation, change-point, event classification.
- Đồ thị: node classification, edge prediction, graph property prediction.

Chia sẻ modality không bảo đảm chia sẻ invariance. Ví dụ speaker identity và speech content cùng input audio nhưng cần tách thông tin khác nhau.

### 3.2. Task khác modality

Multi-modal tasks có thể chia sẻ representation qua fusion layers:

- Text và image alignment.
- Audio và video event recognition.
- Sensor streams và maintenance outcome.
- Graph structure và node text attributes.

Không nhất thiết dùng chung toàn bộ encoder. Thường mỗi modality cần encoder riêng rồi mới fusion ở một số tầng để tránh ép các modality có statistics khác nhau vào cùng một feature space quá sớm.

### 3.3. Auxiliary supervised tasks

Task phụ với nhãn người/thiết bị gán như segmentation, attributes hoặc metadata. Ưu điểm là tín hiệu cụ thể, dễ diễn giải. Rủi ro là label noise, annotation bias và chi phí thu thập.

### 3.4. Self-supervised/pretext tasks

Pretext tasks tạo supervision từ chính input, ví dụ:

- Masked region/token reconstruction.
- Contrastive instance discrimination.
- Temporal order prediction.
- Rotation/jigsaw prediction.
- Future latent prediction.

Chúng có thể cải thiện representation khi nhãn main task ít. Nhưng pretext task cần phù hợp với invariance cần cho downstream. Ví dụ rotation prediction có thể không phù hợp nếu hướng ảnh là yếu tố chính của target.

### 3.5. Regularization tasks

Một task phụ có thể áp đặt cấu trúc hoặc ràng buộc:

- Reconstruction để giữ thông tin input.
- Domain prediction/adversarial domain confusion để điều chỉnh domain invariance.
- Consistency giữa augmentations.
- Smoothness hoặc temporal continuity.

Regularization task có thể hữu ích nhưng cũng làm mất thông tin cần thiết nếu ràng buộc quá mạnh. Domain invariance chẳng hạn có thể xóa tín hiệu domain-specific thực sự quan trọng.

### 3.6. Auxiliary task theo giai đoạn

Không phải task bổ trợ nào cũng cần train đồng thời suốt quá trình. Có thể:

- Pretrain backbone bằng self-supervised task rồi fine-tune main task.
- Dùng auxiliary loss ở early layers/early epochs.
- Tắt task phụ sau khi representation đã học được feature cần thiết.
- Dùng teacher/auxiliary head trong training rồi bỏ head khi inference.

Task selection bao gồm cả việc quyết định khi nào task tham gia và khi nào rút khỏi training.

## 4. Tiêu chí lựa chọn tác vụ bổ trợ

### 4.1. Relevance với main task

Candidate nên có giả thuyết rõ về thông tin nó bổ sung cho \(T_0\). Hỏi:

- Hai task có dùng chung input evidence không?
- Task phụ có buộc backbone học feature cần cho main task không?
- Output của task phụ có liên quan tới cấu trúc/thuộc tính main task cần không?
- Task phụ có khuyến khích invariance trái với main task không?

Ví dụ, depth estimation có thể bổ trợ obstacle detection vì cả hai cần hình học không gian. Nhưng nếu main task chỉ cần phân loại loại phương tiện từ ảnh tĩnh, depth có thể thêm compute mà không cải thiện kết quả đáng kể.

### 4.2. Label quality

Task phụ với nhãn sai có thể làm representation lệch. Kiểm tra:

- Inter-annotator agreement.
- Tỷ lệ missing/unknown.
- Consistency của label policy theo thời gian và source.
- Class imbalance và rare labels.
- Label leakage từ main target hoặc metadata.

Nếu nhãn phụ chỉ có ở các sample dễ, mô hình có thể học phân phối nhãn có chọn lọc và gây selection bias. Dùng mask đúng cho missing labels thay vì gán nhãn giả.

### 4.3. Data coverage và alignment

Task phụ cần đủ sample giao với main task để gradient có thể tương tác. Nếu task phụ dùng một tập dữ liệu riêng, cần xác định shared inputs, batch composition và cách xử lý missing modalities. Đừng giả định hai task học chung representation nếu hầu như không có sample/identity/domain overlap.

### 4.4. Expected deployment value

Một task phụ có thể cải thiện validation nhưng không phù hợp deployment. Xem xét:

- Domain shift giữa train và deployment.
- Task phụ có cần output lúc inference không?
- Nếu chỉ dùng lúc training, auxiliary labels có thể thu thập ở giai đoạn nào?
- Có rủi ro phụ thuộc metadata không có trong production?
- Chi phí inference có tăng do phải giữ auxiliary head không?

Nếu task chỉ dùng để regularize lúc train, có thể bỏ head khi inference; cần xác nhận main model vẫn giữ lợi ích.

### 4.5. Cost-benefit

Chi phí không chỉ là FLOPs:

- Annotation time và chuyên gia.
- Data storage, preprocessing và quality control.
- Training compute, memory và experiment count.
- Latency, model size và maintenance.
- Khó khăn version hóa nhiều label schemas.

Chọn task có expected gain đủ lớn so với tổng chi phí và rủi ro vận hành.

### 4.6. Compatibility của invariance

Các task có thể cần giữ/bỏ thông tin khác nhau. Ví dụ:

| Main task | Auxiliary task | Khả năng xung đột |
| --- | --- | --- |
| Speaker identity | Speech content | Identity cần bất biến nội dung; ASR cần giữ nội dung |
| Object classification | Background classification | Main task nên tập trung object; background head có thể khuyến khích shortcut |
| Forecasting | Timestamp prediction | Forecasting cần dynamics; timestamp có thể học seasonality hữu ích hoặc shortcut |
| Disease classification | Scanner/site prediction | Domain awareness có thể hỗ trợ calibration nhưng cũng tăng site bias |
| Face recognition | Age estimation | Tuổi là biến thiên cần bỏ qua một phần cho identity |

Task compatibility cần xét theo layer. Có thể dùng shared low-level features rồi tách branches ở tầng cao hơn.

### 4.7. Task priority

Xác định main task bằng mục tiêu sản phẩm/benchmark, không phải task có label dễ nhất. Viết trước:

- Primary metric và hướng tối ưu.
- Constraints (latency, fairness, calibration, safety).
- Subgroups không được suy giảm.
- Mức cải thiện tối thiểu có ý nghĩa.

Task phụ không nên làm tăng average score trong khi main metric hoặc subgroup quan trọng giảm.

## 5. Đo lường task affinity

### 5.1. Task affinity là gì?

Task affinity là mức độ hai task có thể cùng hưởng lợi từ một số biểu diễn hoặc cập nhật tham số. Không có một scalar duy nhất phản ánh mọi mặt. Nên kết hợp bằng chứng từ dữ liệu, representation, gradient và controlled transfer experiments.

### 5.2. Label co-occurrence

Với hai nhãn categorical \(Y_i,Y_j\), có thể xem contingency table hoặc mutual information:

\[
I(Y_i;Y_j)=
\sum_{y_i,y_j}p(y_i,y_j)
\log\frac{p(y_i,y_j)}
{p(y_i)p(y_j)}.
\]

Mutual information cao cho biết hai labels phụ thuộc thống kê. Nó không chứng minh task share useful features, cũng không chứng minh quan hệ nhân quả. Nếu phụ thuộc do source bias, co-occurrence có thể giảm mạnh ở domain mới.

### 5.3. Conditional relationship

Để hiểu quan hệ khi đã biết main label hoặc domain, xem \(I(Y_i;Y_j\mid S)\), trong đó \(S\) có thể là source, site, identity hoặc context. Điều này giúp phát hiện correlation do confounder. Tuy vậy, conditional mutual information vẫn là thống kê dữ liệu, không thay thế thí nghiệm transfer.

### 5.4. Representation similarity

Train single-task baselines hoặc dùng một backbone chung, rồi so sánh representation:

- CKA (Centered Kernel Alignment).
- SVCCA hoặc PWCCA.
- Linear probe trên frozen features.
- k-NN feature retrieval.
- Feature similarity theo layer.

Similarity cao có thể cho thấy feature overlap; similarity thấp không nhất thiết nghĩa là task không thể bổ trợ vì hai task có thể dùng các feature bổ sung. Cần so với main-task performance.

### 5.5. Gradient cosine similarity

Trên shared parameters, tính gradient theo từng task trên cùng batch hoặc cùng sample set:

\[
c_{ij}=\frac{g_i^\top g_j}
{\|g_i\|_2\|g_j\|_2+\epsilon}.
\]

Theo dõi phân phối \(c_{ij}\) qua steps, layers và seeds. Một cặp task có cosine trung bình dương nhưng thường âm ở tầng cuối vẫn có thể gây interference tại tầng đó. Không chỉ tính trên một batch.

### 5.6. Gradient norm và dominance

Cosine đo hướng, không đo độ lớn. Nếu \(\|g_j\|\) lớn hơn nhiều \(\|g_0\|\), task phụ có thể chi phối update dù cosine dương. Theo dõi cả gradient norm, loss scale và update magnitude theo task.

### 5.7. One-step transfer test

Có thể đo tác động một update từ task phụ lên validation loss của main task:

1. Tính \(g_j\) trên batch của task phụ.
2. Tạo một update nhỏ \(\theta'=\theta-\eta g_j\).
3. Đo \(\mathcal L_0(\theta')-\mathcal L_0(\theta)\) trên main validation batch.

Nếu main loss giảm, update cục bộ có lợi ở điểm hiện tại; nếu tăng, có thể có conflict. Đây chỉ là diagnostic cục bộ, không phản ánh toàn bộ training trajectory.

### 5.8. Transfer matrix

Huấn luyện các baseline và các tổ hợp task theo cùng protocol, lập ma trận:

| Training setup | Main validation metric | Delta so với main-only |
| --- | ---: | ---: |
| Main only | \(M_0\) | 0 |
| Main + Aux A | \(M_A\) | \(M_A-M_0\) |
| Main + Aux B | \(M_B\) | \(M_B-M_0\) |
| Main + Aux A + B | \(M_{AB}\) | \(M_{AB}-M_0\) |

Đây là bằng chứng trực tiếp hơn về ích lợi task, nhưng vẫn cần nhiều seeds và kiểm soát hyperparameter budget.

### 5.9. Ablation theo layer

Nếu task có affinity ở low-level nhưng xung đột ở high-level, thử:

- Share stem, tách upper blocks.
- Share một số residual stages.
- Dùng adapters riêng.
- Dùng cross-stitch hoặc sluice units.
- Tách task-specific normalization.

So sánh với fully shared và fully separate baselines để xác định nơi chia sẻ có ích.

### 5.10. Không chọn task bằng một metric affinity duy nhất

Label correlation, CKA, gradient cosine hoặc one-step transfer đều có giới hạn. Một quyết định vững hơn cần hội tụ bằng chứng:

- Có giả thuyết domain hợp lý.
- Nhãn và dữ liệu đáng tin.
- Representation/gradient không xung đột nghiêm trọng.
- Main-task validation cải thiện.
- Lợi ích ổn định qua seeds, subgroups và domain splits.

## 6. Quy trình chọn tác vụ bổ trợ

### 6.1. Bước 1 — Định nghĩa main task

Ghi rõ input, target, loss, primary metric, deployment distribution và constraints. Không thể chọn task phụ tốt nếu main task còn mơ hồ hoặc metric đánh giá không đại diện.

### 6.2. Bước 2 — Liệt kê task candidates

Tạo danh sách nhỏ từ:

- Cấu trúc chung của input.
- Các intermediate variables liên quan.
- Pretext/self-supervised signals.
- Metadata có chất lượng và sẵn có.
- Failure cases của main model.

Mỗi candidate cần một giả thuyết cụ thể: “Task B giúp main task A vì backbone cần feature C”.

### 6.3. Bước 3 — Kiểm tra data và label

Đối với từng candidate, xác minh:

- Có bao nhiêu sample được gán nhãn?
- Nhãn có cùng thời điểm/identity/source với main target không?
- Missingness có phụ thuộc label/domain không?
- Có leakage từ main label hoặc future information không?
- Annotation quality có đủ tin cậy?

### 6.4. Bước 4 — Đánh giá compatibility

Xem semantic/structural relationship, invariance, label co-occurrence, representation similarity và gradient diagnostics. Dùng những phép đo phù hợp với candidate; không cần tính mọi metric cho mọi task.

### 6.5. Bước 5 — Chạy controlled pilot

Thêm từng auxiliary task vào main-only baseline. Giữ backbone capacity, data split, optimizer budget và tuning budget hợp lý. Nếu model MTL lớn hơn nhiều, thêm baseline main-only có capacity tương đương để phân biệt lợi ích task với lợi ích capacity.

### 6.6. Bước 6 — Đánh giá main task trước

Primary metric quyết định task có được giữ hay không. Sau đó xem:

- Subgroup performance.
- Calibration và robustness.
- Error slices.
- Auxiliary metrics.
- Latency/memory.

Task phụ không được xem là thành công chỉ vì auxiliary head đạt metric cao.

### 6.7. Bước 7 — Điều chỉnh cách chia sẻ và loss

Nếu task có ích nhưng gradient conflict hoặc dominance cao, thử partial sharing, task-specific adapters hoặc loss balancing. Nếu task không cải thiện main task sau tuning hợp lý, loại bỏ hoặc chuyển thành pretraining stage.

### 6.8. Bước 8 — Xác nhận và khóa quyết định

Chạy nhiều seeds, đánh giá trên held-out test sau khi đã khóa task set, architecture và hyperparameters. Ghi lý do giữ/bỏ từng task và điều kiện áp dụng. Không chọn task sau khi xem đi xem lại test set.

### 6.9. Bảng sàng lọc candidate

| Tiêu chí | Câu hỏi | Bằng chứng cần có |
| --- | --- | --- |
| Relevance | Task bổ sung feature nào cho main task? | Giả thuyết domain/feature |
| Data | Có sample và label đủ tốt? | Coverage, missingness, audit |
| Compatibility | Có xung đột invariance/gradient? | Gradient/representation diagnostics |
| Transfer | Main metric có tăng? | Main-only vs MTL ablation |
| Robustness | Lợi ích có giữ qua domain/subgroups? | Group/time split |
| Cost | Lợi ích có đáng chi phí? | Compute, annotation, latency |
| Deployment | Có phụ thuộc input/metadata không sẵn có? | Inference schema audit |

### 6.10. Quy tắc quyết định thực dụng

- **Giữ:** main-task gain ổn định, không vi phạm constraints và chi phí chấp nhận được.
- **Giữ có điều kiện:** gain chỉ xuất hiện ở một domain/subgroup đã xác định; cần giới hạn scope và kiểm tra deployment.
- **Tách nhánh:** task có ích nhưng conflict ở một số layers.
- **Pretrain rồi bỏ head:** task hữu ích ở representation learning nhưng không cần trong joint training/inference.
- **Loại:** không có gain đáng tin, gây negative transfer hoặc nhãn quá nhiễu.

## 7. Chọn task theo modality và lĩnh vực

### 7.1. Computer vision

Với image classification làm main task, candidate thường gặp:

| Main task | Auxiliary candidate | Giả thuyết transfer | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| Image classification | Object localization | Học vị trí và cấu trúc object | Bounding boxes nhiễu hoặc chỉ có ở ảnh dễ |
| Image classification | Segmentation | Học shape và object boundaries | Pixel labels tốn kém, class imbalance lớn |
| Defect classification | Reconstruction | Học cấu trúc normal/texture | Reconstruction có thể xóa defect hiếm |
| Person re-identification | Pose estimation | Học hình dạng/cấu trúc người | Pose có thể không ổn định khi occlusion |
| Road-scene recognition | Depth estimation | Học hình học cảnh | Depth pseudo-label sai ở vùng phản chiếu |

Nên kiểm tra main metric theo object size, lighting, camera và background. Một auxiliary task có thể giúp overall accuracy nhưng làm giảm recall ở object nhỏ.

### 7.2. Speech và audio

Speech recognition có thể dùng speech activity detection, phoneme prediction, speaker-independent acoustic tasks hoặc masked audio modeling làm auxiliary tasks. Speaker identification đôi khi có ích để mô hình hóa variation giữa người nói, nhưng cũng có thể làm ASR phụ thuộc speaker nếu training data không cân bằng.

Với audio event classification, các task phụ như temporal localization, sound source separation hoặc acoustic scene classification có thể cung cấp tín hiệu bổ sung. Cần xác định task chính cần invariance nào đối với noise, microphone, speaker và environment.

### 7.3. NLP và text

Main task sentiment classification có thể kết hợp:

- Named entity recognition để học cấu trúc token.
- Part-of-speech hoặc syntactic tagging.
- Emotion classification.
- Masked language modeling.
- Domain/topic prediction.

Emotion và sentiment liên quan nhưng không đồng nhất; NER có thể cung cấp context nhưng cũng có thể tạo shortcut qua tên riêng. Nếu main task cần generalize sang domain mới, domain prediction có thể làm tăng domain-specific features hoặc dùng adversarial objective để giảm chúng — hai hướng có mục tiêu khác nhau.

### 7.4. Time series

Main task dự đoán lỗi thiết bị có thể được bổ trợ bởi:

- Forecasting giá trị cảm biến.
- Imputation dữ liệu bị thiếu.
- Change-point detection.
- Operating-mode classification.
- Remaining useful life estimation.

Forecasting và imputation cùng học dynamics nhưng có thể dùng context khác nhau. Nếu forecasting target sử dụng tương lai, phải tránh đưa future information vào feature main task ở thời điểm inference.

### 7.5. Graph neural networks

Node classification có thể kết hợp edge prediction, graph contrastive learning, graph reconstruction hoặc graph-level property prediction. Edge prediction có thể giúp học topology, nhưng nếu graph edges có leakage trực tiếp từ label thì main validation/test sẽ quá lạc quan.

Với heterogeneous graph, task phụ trên node/edge type khác có thể cải thiện representation chung nếu có quan hệ thực. Cần kiểm tra degree distribution, node type imbalance và temporal split.

### 7.6. Multi-modal learning

Khi main task dùng ảnh và văn bản, auxiliary alignment loss có thể giúp hai modality chia sẻ semantic space. Nếu auxiliary task chỉ có một modality hoặc nguồn dữ liệu khác, cần tránh để một encoder thống trị fusion. Có thể dùng modality-specific encoders, projection heads và fusion layers riêng.

### 7.7. Không có danh sách task tốt cho mọi dataset

Các ví dụ trên là nguồn tạo giả thuyết. Task tốt nhất phụ thuộc input, target, label quality, domain và deployment. Luôn xác nhận bằng controlled experiments trên đúng distribution mục tiêu.

## 8. Xử lý nhãn thiếu và dữ liệu không đồng nhất

### 8.1. Missing labels

Trong MTL, không phải sample nào cũng có nhãn cho mọi task. Với sample \(i\) và task \(k\), dùng mask:

\[
m_{ik}=
\begin{cases}
1,&\text{nếu nhãn task }k\text{ tồn tại},\\
0,&\text{nếu nhãn bị thiếu}.
\end{cases}
\]

Masked loss:

\[
\mathcal L_k=
\frac{\sum_i m_{ik}\ell_k(\hat y_{ik},y_{ik})}
{\max(1,\sum_i m_{ik})}.
\]

Không tính loss trên target placeholder như 0 hoặc -1 nếu đó là mã missing. Với classification, cần mask trước khi gọi loss hoặc chỉ index valid examples.

### 8.2. Missingness không ngẫu nhiên

Nếu nhãn phụ chỉ có ở sample dễ hoặc domain cụ thể, mask \(m_{ik}\) có thể phụ thuộc input/target. Masking giúp không tính loss sai, nhưng không tự loại selection bias. Báo label coverage theo class/domain và đánh giá main task trên các nhóm có/không có auxiliary labels.

### 8.3. Task-specific dataloaders

Khi task có dataset riêng, có thể dùng:

- Joint batch chứa sample có đủ labels.
- Alternating batches theo task.
- Shared samples với task-specific masks.
- Task-specific encoders rồi fusion.

Mỗi cách tạo phân phối update khác nhau. Ghi rõ số batch/epoch theo task và effective sample weighting.

### 8.4. Loss normalization theo số valid labels

Nếu chia loss theo batch size cố định dù số nhãn hợp lệ thay đổi, magnitude loss phụ thuộc label coverage. Chia theo số valid labels giữ scale gần ổn định hơn:

\[
\mathcal L_k=
\frac{\sum_i m_{ik}\ell_{ik}}
{\sum_i m_{ik}+\epsilon}.
\]

Nếu muốn task ít nhãn đóng góp ít hơn, có thể chủ động điều chỉnh weight hoặc sample frequency; không để tác động này xảy ra ngẫu nhiên qua denominator.

### 8.5. Class imbalance trong từng task

Một auxiliary task có thể có class imbalance khác main task. Cân nhắc class weights, focal loss, balanced sampling hoặc metric learning. Các kỹ thuật này thay đổi gradient distribution; cần đo gradient norm/conflict sau khi áp dụng.

### 8.6. Annotation noise

Task phụ có label noise cao có thể làm hỏng shared representation. Ước lượng noise qua audit, agreement, duplicate annotations hoặc consistency checks. Có thể dùng robust loss, confidence weighting hoặc bỏ những nhãn không chắc chắn; cần báo cách xử lý và không tự động coi low-confidence labels là sai.

### 8.7. Label taxonomy không đồng nhất

Nếu nguồn A gộp “xe van” vào “xe tải” còn nguồn B tách riêng, cùng một class ID có thể mang nghĩa khác nhau. Chuẩn hóa ontology/mapping trước khi MTL. Nếu không thể quy đổi chính xác, giữ task/domain-specific heads hoặc dùng hierarchical labels.

### 8.8. Leakage giữa main và auxiliary targets

Task phụ có thể chứa thông tin tương lai hoặc được suy ra trực tiếp từ main target. Ví dụ dự đoán outcome sau sự kiện để bổ trợ một classifier phải ra quyết định trước sự kiện là leakage. Xác định thời điểm feature/label available tại inference và dựng split theo timeline.

## 9. Cân bằng loss và gradient

### 9.1. Loss scales khác nhau

Cross-entropy có thể ở khoảng đơn vị, regression MSE có thể lớn hàng chục/hàng trăm, segmentation loss có thể có scale khác. Tổng loss không tự cân bằng:

\[
\mathcal L_{\mathrm{total}}
=\sum_{k=0}^{K}\lambda_k\mathcal L_k.
\]

Nếu \(\lambda_k\) bằng nhau, task có gradient lớn hơn vẫn có thể chi phối. Chuẩn hóa target/loss là bước đầu; sau đó xem gradient norms trên shared parameters.

### 9.2. Uncertainty weighting

Một phương pháp học trọng số task dựa trên uncertainty giả định loss có likelihood tương ứng. Dạng khái quát thường có:

\[
\mathcal L=
\sum_k\left(
\frac{1}{2\sigma_k^2}\mathcal L_k
+\log\sigma_k
\right).
\]

Đây không phải công thức phổ quát cho mọi loss. Hệ số và log term phụ thuộc likelihood/variance convention; với classification hoặc loss không có probabilistic interpretation rõ, cần dùng biến thể phù hợp và kiểm tra learned weights.

### 9.3. GradNorm

GradNorm điều chỉnh task weights để cân bằng gradient norms và tốc độ học tương đối giữa task. Mục tiêu là tránh task có gradient quá mạnh hoặc học quá chậm chi phối shared layers. Phương pháp cần theo dõi reference loss và gradient trên shared parameters; nó không đảm bảo tối ưu main task nếu mọi task được coi ngang ưu tiên.

### 9.4. Gradient conflict

Nếu \(g_i^\top g_j<0\), update tổng có thể làm giảm một task trong khi cải thiện task khác. Gradient conflict không phải lúc nào cũng xấu: một số task cần trade-off, và shared representation có thể học cân bằng. Cần xem tác động thực tế lên main validation metric.

### 9.5. PCGrad

PCGrad xử lý một cặp gradient conflict bằng cách chiếu gradient này khỏi thành phần đối nghịch của gradient kia khi tích vô hướng âm:

\[
g_i\leftarrow
g_i-\frac{g_i^\top g_j}{\|g_j\|_2^2}g_j
\quad\text{khi }g_i^\top g_j<0.
\]

Sau đó tổng hợp gradient đã điều chỉnh. PCGrad có thể giảm conflict nhưng không biết task nào là main nếu áp dụng đối xứng. Nếu main task có ưu tiên cao, cần thiết kế quy tắc bảo vệ main gradient hoặc so với các phương pháp khác.

### 9.6. Cách chia sẻ có thể quan trọng hơn loss weight

Nếu task cần invariance đối nghịch, chỉ tune \(\lambda\) có thể không đủ. Thử tách upper layers, adapters hoặc task-specific normalization. Partial sharing cho phép low-level features dùng chung và high-level representations chuyên biệt.

### 9.7. Task scheduling

Có thể thay đổi task weights theo training:

- Warm-up auxiliary tasks ở giai đoạn đầu.
- Giảm dần auxiliary weights khi main task ổn định.
- Chỉ bật task khi có đủ labels.
- Alternating optimization theo task.

Scheduling cần có giả thuyết và validation. Không nên dùng test performance để điều chỉnh lịch.

## 10. Kiến trúc chia sẻ và tách nhánh

### 10.1. Hard parameter sharing

Hard sharing dùng một backbone chung và các heads riêng:

\[
h=f_\theta(x),\qquad
\hat y_k=g_{\phi_k}(h).
\]

Ưu điểm là tiết kiệm tham số, khuyến khích feature chung và dễ triển khai. Rủi ro là task interference ở shared layers. Hard sharing phù hợp khi task có input/domain tương thích và cùng cần phần lớn feature nền.

### 10.2. Soft parameter sharing

Soft sharing cho mỗi task một network riêng nhưng regularize weights hoặc representations để chúng gần nhau:

\[
\mathcal L_{\mathrm{total}}
=\sum_k\mathcal L_k+
\lambda\sum_{i<j}\|\theta_i-\theta_j\|_2^2.
\]

Soft sharing linh hoạt hơn khi task có liên quan nhưng không giống nhau; đổi lại tốn tham số và compute hơn.

### 10.3. Shared stem, task-specific towers

Một lựa chọn trung gian là share các tầng low-level rồi tách task-specific towers ở tầng cao. Ví dụ CNN có thể share early convolution blocks để học edges/textures, sau đó dùng branch riêng cho classification và segmentation.

Điểm tách branch nên được xác định bằng ablation theo layer, gradient diagnostics và domain knowledge. Không có quy tắc cố định rằng mọi task nên tách ở cùng stage.

### 10.4. Cross-stitch và sluice units

Cross-stitch units học hệ số trộn feature maps từ các task streams:

\[
\begin{bmatrix}
\tilde h_1\\
\tilde h_2
\end{bmatrix}
=
\begin{bmatrix}
\alpha_{11}&\alpha_{12}\\
\alpha_{21}&\alpha_{22}
\end{bmatrix}
\begin{bmatrix}
h_1\\
h_2
\end{bmatrix}.
\]

Sluice networks mở rộng ý tưởng bằng cách học chia sẻ ở các subspaces/layers. Các kiến trúc này cho phép model quyết định mức chia sẻ, nhưng tăng độ phức tạp và cần đủ dữ liệu để học mixing weights ổn định.

### 10.5. Adapters và task-specific normalization

Adapters thêm một nhánh nhỏ có tham số riêng cho mỗi task, trong khi backbone chính được chia sẻ. Task-specific BatchNorm/LayerNorm có thể xử lý khác biệt về feature distributions. Cách này hữu ích khi task cùng domain nhưng khác style hoặc source.

### 10.6. Mixture-of-experts

Mixture-of-experts (MoE) có nhiều expert networks và một gating network chọn/trộn expert theo input hoặc task. MoE tăng capacity mà không nhất thiết kích hoạt mọi expert cho mỗi sample. Cần kiểm tra expert load balancing, routing collapse và task specialization; một expert bị quá tải có thể trở thành bottleneck.

### 10.7. Task-specific heads

Mỗi task thường cần head riêng với output/loss phù hợp:

- Classification: logits và cross-entropy.
- Regression: scalar/vector và MSE/Huber.
- Segmentation: per-pixel logits và masked CE/Dice.
- Detection: classification + box regression.
- Sequence labeling: token-wise logits với padding mask.

Không ép mọi task dùng cùng output activation hoặc loss chỉ vì share backbone.

### 10.8. Chọn mức chia sẻ theo affinity

| Bằng chứng | Thiết kế nên thử |
| --- | --- |
| Affinity cao ở nhiều layers | Hard sharing |
| Low-level affinity, high-level conflict | Shared stem + task-specific towers |
| Domain/style shift giữa task | Adapters hoặc task-specific normalization |
| Task có feature spaces khác nhau nhưng cần phối hợp | Cross-stitch/sluice hoặc fusion |
| Capacity thiếu và task specialization hữu ích | Mixture-of-experts |
| Không có positive transfer ổn định | Separate models hoặc pretrain-then-finetune |

Đây là gợi ý thiết kế, không phải quy tắc quyết định tự động. Cần so sánh với baseline đơn giản.

## 11. Ví dụ PyTorch: masked multi-task training

### 11.1. Bài toán

Giả sử cùng một ảnh có:

- Main task: phân loại 5 lớp.
- Auxiliary task A: dự đoán 3 thuộc tính multi-label.
- Auxiliary task B: hồi quy một giá trị continuous.

Không phải ảnh nào cũng có đủ ba nhãn. Ta dùng shared backbone, ba heads và masks để chỉ tính loss trên nhãn hiện có.

### 11.2. Mô hình

~~~python
import torch
from torch import nn
import torch.nn.functional as F


class MultiTaskModel(nn.Module):
    def __init__(self, feature_dim=256, num_classes=5, num_attrs=3):
        super().__init__()
        self.backbone = nn.Sequential(
            nn.Flatten(),
            nn.Linear(3 * 32 * 32, 512),
            nn.ReLU(),
            nn.Linear(512, feature_dim),
            nn.ReLU(),
        )
        self.main_head = nn.Linear(feature_dim, num_classes)
        self.attr_head = nn.Linear(feature_dim, num_attrs)
        self.reg_head = nn.Linear(feature_dim, 1)

    def forward(self, images):
        features = self.backbone(images)
        return {
            "main": self.main_head(features),
            "attrs": self.attr_head(features),
            "reg": self.reg_head(features).squeeze(-1),
        }
~~~

Backbone MLP chỉ để minh họa masking và loss aggregation. Với ảnh thực tế, thay bằng CNN/ViT phù hợp và giữ preprocessing nhất quán.

### 11.3. Masked loss helpers

~~~python
def masked_mean(values, mask):
    mask = mask.to(values.dtype)
    return (values * mask).sum() / mask.sum().clamp_min(1.0)


def multitask_loss(outputs, batch, weights):
    # Main task: all examples have a class label.
    main_per_sample = F.cross_entropy(
        outputs["main"], batch["main_y"], reduction="none"
    )
    main_loss = main_per_sample.mean()

    # Auxiliary A: each sample may have a multi-label target or be missing.
    attr_mask = batch["attr_mask"].bool()
    safe_attr_y = torch.where(
        attr_mask[:, None],
        batch["attr_y"].float(),
        torch.zeros_like(batch["attr_y"], dtype=torch.float32),
    )
    attr_per_sample = F.binary_cross_entropy_with_logits(
        outputs["attrs"], safe_attr_y,
        reduction="none",
    ).mean(dim=1)
    attr_loss = masked_mean(attr_per_sample, attr_mask)

    # Auxiliary B: continuous target may be missing.
    reg_mask = batch["reg_mask"].bool()
    safe_reg_y = torch.where(
        reg_mask,
        batch["reg_y"].float(),
        torch.zeros_like(batch["reg_y"], dtype=torch.float32),
    )
    reg_per_sample = F.smooth_l1_loss(
        outputs["reg"], safe_reg_y,
        reduction="none",
    )
    reg_loss = masked_mean(reg_per_sample, reg_mask)

    total = (
        weights["main"] * main_loss
        + weights["attrs"] * attr_loss
        + weights["reg"] * reg_loss
    )
    return total, {
        "main": main_loss.detach(),
        "attrs": attr_loss.detach(),
        "reg": reg_loss.detach(),
    }
~~~

Ví dụ giả định attr_mask và reg_mask có giá trị 1 nếu target hợp lệ, 0 nếu thiếu. attr_mask là mask theo sample; nếu từng attribute có thể thiếu độc lập, cần mask có shape [batch, num_attrs] và tính masked BCE theo từng phần tử.
Target thiếu được thay bằng giá trị hữu hạn trước khi tính loss; chỉ nhân loss với mask sau đó là chưa đủ nếu target thiếu chứa NaN, vì NaN vẫn có thể lan truyền qua phép nhân với 0.

### 11.4. Training iteration

~~~python
model = MultiTaskModel().to(device)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
weights = {"main": 1.0, "attrs": 0.3, "reg": 0.2}

for batch in train_loader:
    images = batch["images"].to(device)
    batch = {
        key: value.to(device) if torch.is_tensor(value) else value
        for key, value in batch.items()
    }

    optimizer.zero_grad(set_to_none=True)
    outputs = model(images)
    loss, task_losses = multitask_loss(outputs, batch, weights)
    loss.backward()
    optimizer.step()
~~~

Trong code production, cần đảm bảo batch dictionary không chứa string/list cần chuyển device; ví dụ trên giữ nguyên non-tensor values. Theo dõi từng task loss và main validation metric, không chỉ total loss.

### 11.5. Mask theo từng phần tử

Nếu từng nhãn attribute có missingness riêng:

~~~python
attr_mask = batch["attr_mask"].bool()
safe_attr_y = torch.where(
    attr_mask,
    batch["attr_y"].float(),
    torch.zeros_like(batch["attr_y"], dtype=torch.float32),
)
attr_element_loss = F.binary_cross_entropy_with_logits(
    outputs["attrs"], safe_attr_y,
    reduction="none",
)
attr_mask = attr_mask.float()
attr_loss = (
    (attr_element_loss * attr_mask).sum()
    / attr_mask.sum().clamp_min(1.0)
)
~~~

Nếu toàn bộ batch không có nhãn cho một task, masked loss bằng 0 theo định nghĩa trên. Có thể bỏ qua task head/update cho batch đó; cần kiểm tra task weight và gradient không tạo update ngoài ý muốn.

### 11.6. Tránh lỗi target placeholder

Target missing có thể chứa -1 hoặc NaN. Không truyền trực tiếp NaN vào loss rồi nhân mask 0, vì 0 nhân NaN vẫn là NaN. Trước khi tính loss, thay target invalid bằng giá trị an toàn hoặc chỉ index valid elements, sau đó áp mask.

Ví dụ an toàn:

~~~python
valid = batch["reg_mask"].bool()
if valid.any():
    reg_loss = F.smooth_l1_loss(
        outputs["reg"][valid],
        batch["reg_y"][valid].float(),
    )
else:
    reg_loss = outputs["reg"].sum() * 0.0
~~~

### 11.7. Đo gradient affinity

Để đo cosine giữa hai task gradients trên backbone, có thể lấy gradients riêng:

~~~python
shared_params = list(model.backbone.parameters())
# Recompute live losses for diagnostics; the training helper returns detached logs.
main_loss = F.cross_entropy(outputs["main"], batch["main_y"])
valid_attr = batch["attr_mask"].bool()
if valid_attr.any():
    attr_loss = F.binary_cross_entropy_with_logits(
        outputs["attrs"][valid_attr],
        batch["attr_y"][valid_attr].float(),
    )
else:
    attr_loss = outputs["attrs"].sum() * 0.0

g_main = torch.autograd.grad(
    main_loss, shared_params, retain_graph=True,
    allow_unused=True,
)
g_aux = torch.autograd.grad(
    attr_loss, shared_params, retain_graph=True,
    allow_unused=True,
)
~~~

Sau đó flatten các tensor gradient không phải None, tính dot product và norms. Phải xử lý tensor không được dùng, gradient sparse và batch/task masks. Đây là diagnostic; không thay optimizer gradient của training step nếu chưa thiết kế rõ.

### 11.8. Kiểm tra main-only và MTL

Huấn luyện ít nhất hai cấu hình:

- Main-only: chỉ main head/loss cập nhật backbone.
- Main + auxiliary: dùng task phụ với weight đã định.

Giữ split, preprocessing, backbone capacity và tuning budget hợp lý. So primary metric, subgroup metrics, calibration và inference cost. Nếu MTL chỉ tăng auxiliary metrics mà main metric không cải thiện, chưa có bằng chứng task phụ đạt mục tiêu.

### 11.9. Lưu cấu hình task

Checkpoint/config nên lưu:

- Danh sách task và mapping nhãn.
- Head architectures và loss functions.
- Task weights/schedule.
- Label masks và missing-value policy.
- Sampling ratios và dataset versions.
- Primary metric và checkpoint selection rule.

Nếu auxiliary head được bỏ ở inference, vẫn cần ghi rõ checkpoint deployment và cách trích main head.

## 12. Đánh giá thí nghiệm và báo cáo kết quả

### 12.1. Main-only baseline

Main-only baseline là điểm so sánh bắt buộc. Baseline cần được tune hợp lý và dùng cùng:

- Train/validation/test split.
- Input preprocessing và augmentation.
- Backbone capacity hoặc compute budget có thể so sánh.
- Optimizer, training steps và hyperparameter search budget.
- Checkpoint selection rule.

Nếu MTL có thêm tham số/head, nên có main-only model capacity-matched để kiểm tra cải thiện đến từ auxiliary supervision hay chỉ từ model capacity.

### 12.2. Ablation từng task

Với \(K\) candidate tasks, bắt đầu bằng từng task riêng:

| Run | Task set | Mục đích |
| --- | --- | --- |
| R0 | Main only | Baseline |
| R1 | Main + A | Đo transfer của A |
| R2 | Main + B | Đo transfer của B |
| R3 | Main + C | Đo transfer của C |
| R4 | Main + selected tasks | Đo tương tác giữa các task được giữ |

Không nên chỉ thử tất cả tasks cùng lúc vì khi kết quả giảm sẽ khó xác định task nào gây negative transfer.

### 12.3. Tương tác giữa các auxiliary tasks

Hai task có ích riêng lẻ chưa chắc có ích khi kết hợp. Nếu A và B cùng kéo shared representation theo hướng cạnh tranh, MTL với cả hai có thể kém hơn từng task riêng.

Có thể kiểm tra interaction:

\[
\Delta_{AB}
=M_{AB}-M_0,
\]

và so với tổng gain riêng:

\[
\Delta_A+\Delta_B
=(M_A-M_0)+(M_B-M_0).
\]

Đây là phép so sánh mô tả, không phải decomposition nhân quả chính xác; metric có thể phi tuyến và các run có variance khác nhau.

### 12.4. Chọn metric theo nhiệm vụ chính

Classification có thể dùng accuracy, macro-F1, AUROC hoặc PR-AUC; regression có MAE/RMSE; detection có mAP/recall; segmentation có mIoU/Dice. Chọn metric theo class imbalance và cost của lỗi. Nếu main task ưu tiên recall ở lớp hiếm, accuracy tổng không đủ.

### 12.5. Subgroup evaluation

Báo main metric theo:

- Class/label groups.
- Source, device, site hoặc identity.
- Lighting, weather, noise hoặc operating mode.
- Time period/domain.
- Nhóm có/không có auxiliary labels.

MTL có thể cải thiện trung bình nhưng làm giảm hiệu năng một subgroup. Nếu subgroup có ý nghĩa nghiệp vụ, đưa constraint hoặc guardrail vào quyết định giữ task.

### 12.6. Robustness và calibration

Đánh giá main model dưới domain shift, missing input, corruptions hoặc distribution changes phù hợp use case. Nếu output là probability, kiểm tra calibration (ECE, Brier score hoặc reliability diagrams). Auxiliary task có thể cải thiện discrimination nhưng làm confidence calibration xấu đi.

### 12.7. Compute và inference cost

Ghi training time, peak GPU memory, parameter count, FLOPs, inference latency và throughput. Nếu auxiliary heads được bỏ khi inference, báo rõ deployment graph đã bỏ head; nếu phải giữ chúng, tính chi phí đầy đủ.

### 12.8. Statistical uncertainty

Chạy nhiều random seeds khi có thể. Báo mean/std hoặc confidence intervals của main metric và subgroup metrics. Với dataset có sample tương quan theo entity, bootstrap theo entity/source thay vì coi mọi sample độc lập.

### 12.9. Hyperparameter fairness

MTL có thêm task weights và sampling ratios. Nếu tune MTL nhiều hơn baseline, so sánh có thể thiên lệch. Ghi search budget và số trials. Dùng validation để tune, chỉ dùng test sau khi khóa cấu hình.

### 12.10. Báo cáo quyết định giữ/bỏ task

Với mỗi candidate, lưu:

- Giả thuyết transfer.
- Dữ liệu/label coverage và chất lượng.
- Affinity diagnostics.
- Main metric delta và uncertainty.
- Subgroup/robustness impact.
- Compute/annotation/deployment cost.
- Quyết định: giữ, tách nhánh, pretrain hoặc loại.

Quyết định cần truy nguyên được tới bằng chứng, không chỉ một cảm nhận về độ liên quan.

## 13. Failure modes và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Auxiliary loss giảm, main metric giảm | Negative transfer hoặc loss dominance | Main-only ablation, gradient norms/cosines |
| Mọi task loss đều dao động | Learning rate, sampling hoặc batch composition không ổn định | Theo dõi per-task gradients và data schedule |
| Main task tốt overall nhưng subgroup kém | Auxiliary data coverage lệch | Báo metric theo source/class/label coverage |
| Task phụ đạt accuracy cao bất thường | Label leakage hoặc shortcut | Audit feature/metadata và group split |
| Gradient cosine âm kéo dài | Task conflict trên shared layers | Xem theo layer và thử partial sharing |
| Một task chi phối update | Gradient norm/loss scale quá lớn | Normalize targets, reweight hoặc GradNorm |
| Task phụ không học được | Label noise, quá ít nhãn hoặc head không phù hợp | Audit labels, support và task-specific metrics |
| MTL không hơn model lớn hơn | Gain đến từ capacity chứ không phải transfer | Capacity-matched main-only baseline |
| Kết quả thay đổi mạnh giữa seeds | Task interaction/training instability | Nhiều seeds, kiểm tra initialization và sampling |
| Inference chậm dù auxiliary head bỏ rồi | Backbone/fusion phức tạp hơn | Profile deployment graph thực tế |

### 13.1. Main metric giảm sau khi thêm task

Đầu tiên xác minh pipeline, split, labels và loss masks. Sau đó kiểm tra:

1. Auxiliary labels có bị lệch hoặc noisy không?
2. Auxiliary loss/gradient có lớn hơn main task không?
3. Conflict xuất hiện ở layer nào?
4. Batch sampling có làm thay đổi main data distribution không?
5. Model có cần partial sharing hoặc task schedule không?

Không chỉ giảm auxiliary weight ngay lập tức; có thể task candidate không phù hợp hoặc dữ liệu task phụ có vấn đề.

### 13.2. Main metric tăng nhưng subgroup giảm

Kiểm tra subgroup nào bị ảnh hưởng, auxiliary label coverage và sampling ratios. Có thể cần reweight subgroup, tách task-specific branch hoặc loại task ở domain đó. Chỉ giữ MTL nếu trade-off phù hợp constraints đã đặt ra.

### 13.3. Auxiliary task học shortcut

Nếu auxiliary target tương quan với background/source, backbone có thể học feature shortcut. Dùng group split, counterfactual augmentation hoặc audit feature attribution. Một auxiliary task dự đoán metadata dễ dàng không đồng nghĩa nó dạy representation có ích.

### 13.4. Gradient diagnostics không dự đoán được kết quả

Gradient cosine có thể đổi theo checkpoint, batch, layer và loss scaling. Một số conflict cục bộ không nhất thiết làm giảm final main metric; cosine dương cũng không bảo đảm positive transfer. Dùng gradient metrics để tạo giả thuyết và chọn ablation, không dùng làm tiêu chí duy nhất.

### 13.5. Task weights học về 0

Nếu adaptive weighting làm một task weight gần 0, có thể task không hữu ích, loss scale khác biệt hoặc weighting method không phù hợp. Kiểm tra learned weights, gradient contribution và main metric. Không diễn giải weight thấp như bằng chứng task không có thông tin trong mọi cấu hình.

### 13.6. Missing labels tạo bias

Masking xử lý loss invalid nhưng không khắc phục missing-not-at-random. Báo label coverage, kiểm tra missingness theo class/domain và cân nhắc reweighting hoặc annotation bổ sung. Nếu thiếu nhãn tập trung ở nhóm khó, task phụ có thể dạy backbone chủ yếu từ nhóm dễ.

### 13.7. Train-time auxiliary input không có lúc inference

Nếu auxiliary task dùng metadata chỉ có trong training, có thể dùng head chỉ làm supervision nhưng không đưa metadata đó vào main inference path. Nếu backbone vẫn phụ thuộc feature chỉ có ở training, pipeline sẽ không nhất quán. Kiểm tra graph inference độc lập.

## 14. Bài tập thực hành và tự đối chiếu

Các số liệu trong bài tập được tạo để luyện tính toán, không phải kết quả benchmark.

### Bài 1 — Nhận diện positive/negative transfer

Main-only model đạt macro-F1 0.82. Thêm task A đạt 0.85; thêm task B đạt 0.79; thêm cả A và B đạt 0.80.

1. Task nào có bằng chứng positive transfer?
2. Task nào có dấu hiệu negative transfer?
3. Vì sao không nên kết luận A và B luôn tương tác cộng tính?

### Bài 2 — Gradient cosine

Hai task có shared gradients:

\[
g_0=[1,2],\qquad g_1=[2,-1].
\]

Tính cosine similarity và giải thích hướng quan hệ gradient.

### Bài 3 — Loss masking

Một batch có 4 sample, auxiliary labels có mask:

\[
m=[1,0,1,0].
\]

Per-sample losses là \([0.2, 8.0, 0.6, 5.0]\). Tính masked mean loss. Vì sao không được tính mean trên cả 4 sample?

### Bài 4 — Loss scale

Main loss có gradient norm 2.0; auxiliary loss có gradient norm 20.0. Cả hai weight đều bằng 1.

1. Task nào có khả năng chi phối shared update?
2. Nêu ba cách chẩn đoán hoặc xử lý.
3. Vì sao chỉ so scalar loss values có thể chưa đủ?

### Bài 5 — Tương quan và shortcut

Dataset có 95% ảnh xe cứu thương chụp trước bệnh viện, còn 90% ảnh xe thường chụp trên đường. Auxiliary task dự đoán scene/background đạt accuracy cao. Vì sao task này có thể làm main vehicle classifier kém robust? Đề xuất split hoặc thí nghiệm để kiểm tra.

### Bài 6 — Chọn auxiliary task cho ASR

Main task là speech recognition. Candidate A là speaker identification; candidate B là phoneme prediction; candidate C là acoustic scene classification.

Phân tích thông tin mỗi task có thể bổ sung, invariance có thể xung đột và phép thử nên chạy trước khi chọn.

### Bài 7 — Missing labels

Một task phụ chỉ có nhãn ở 30% sample, chủ yếu từ camera ban ngày. Masked loss đã xử lý nhãn thiếu. Vì sao vẫn có nguy cơ selection bias? Nêu ít nhất hai cách đánh giá.

### Bài 8 — Chọn kiến trúc chia sẻ

Classification và segmentation có gradient affinity dương ở stem/early blocks nhưng âm ở final blocks. Đề xuất một kiến trúc MTL để thử và giải thích.

### Bài 9 — Main task và task phụ có metric khác nhau

Main task là phát hiện lỗi hiếm, auxiliary task là dự đoán operating mode phổ biến. Accuracy của auxiliary tăng mạnh nhưng main recall giảm 4 điểm phần trăm. Bạn sẽ quyết định thế nào? Những thông tin nào còn cần?

### Bài 10 — Transfer matrix

Validation metric:

| Setup | Main metric |
| --- | ---: |
| Main only | 0.80 |
| Main + A | 0.83 |
| Main + B | 0.82 |
| Main + A + B | 0.81 |

Tính gain riêng và gain kết hợp. Nêu một giả thuyết về tương tác giữa A và B.

### Bài 11 — Auxiliary task chỉ hữu ích lúc đầu

Task self-supervised cải thiện main validation metric trong 10 epoch đầu, nhưng sau 50 epoch main-only fine-tuning cho kết quả tốt hơn joint training. Đề xuất lịch task phù hợp và cách kiểm chứng.

### Bài 12 — Thiết kế thí nghiệm chọn task

Bạn có ba auxiliary candidates cho main task. Lập protocol gồm baseline, sàng lọc dữ liệu, affinity diagnostics, ablation, subgroup evaluation và tiêu chí giữ/bỏ task.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** A tăng \(0.85-0.82=\boxed{+0.03}\), có bằng chứng positive transfer trong validation setup. B giảm \(0.79-0.82=\boxed{-0.03}\), có dấu hiệu negative transfer. A+B đạt 0.80, thấp hơn A riêng; hai task có thể cạnh tranh hoặc sampling/weighting làm thay đổi training.

**Bài 2.** \(g_0^\top g_1=1(2)+2(-1)=0\). Norm mỗi vector là \(\sqrt5\), nên cosine \(=\boxed{0}\). Hai gradient trực giao tại phép đo này; không có thành phần cùng hướng hoặc đối nghịch theo cosine.

**Bài 3.** Chỉ hai sample hợp lệ: \((0.2+0.6)/2=\boxed{0.4}\). Nếu tính cả 4 sample, loss của missing labels sẽ làm méo objective và có thể tạo gradient sai.

**Bài 4.** Auxiliary gradient norm lớn gấp 10 lần main nên có khả năng chi phối. Có thể kiểm tra gradient contribution sau weighting; chuẩn hóa target/loss; điều chỉnh weights hoặc GradNorm; đo cosine và thử partial sharing. Scalar loss không phản ánh trực tiếp gradient vì đạo hàm còn phụ thuộc model, activation và target scale.

**Bài 5.** Scene label là shortcut tương quan với vehicle class; model có thể học background thay vì đặc trưng xe. Dùng split theo location/camera/background, đánh giá trên ảnh xe cứu thương ở đường phố và xe thường trước bệnh viện, hoặc counterfactual background augmentation.

**Bài 6.** Speaker ID có thể giúp mô hình hóa speaker variation nhưng xung đột với invariance nội dung nếu model dựa vào identity. Phoneme prediction chia sẻ acoustic/phonetic structure và thường là candidate gần hơn với ASR. Scene classification có thể giúp noise/context robustness nhưng cũng có thể học microphone/environment shortcuts. So sánh main-only và từng task, báo WER theo speaker/accent/noise/domain; đo gradient và data coverage.

**Bài 7.** Nhãn phụ chỉ có ở daytime khiến gradient chủ yếu đại diện camera ban ngày; masking không sửa được selection bias. Báo coverage theo day/night và class; đánh giá main metric trên hai nhóm; reweight hoặc thu thêm labels ban đêm; kiểm tra transfer khi train trên balanced sources.

**Bài 8.** Share stem/early blocks rồi tách task-specific towers ở final blocks. Điều này giữ feature nền dùng chung nhưng giảm conflict ở representation cấp cao. So với hard-sharing và separate baselines.

**Bài 9.** Ưu tiên main recall vì đây là lỗi hiếm và main task. Chưa nên giữ task chỉ vì auxiliary accuracy tăng. Cần xem main precision/FPR, subgroup recall, confidence intervals, operating threshold, label coverage và chi phí false negatives. Có thể thử giảm weight, partial sharing hoặc chuyển auxiliary task sang pretraining.

**Bài 10.** Gain A \(=+0.03\); gain B \(=+0.02\); gain A+B \(=+0.01\). A+B thấp hơn từng task riêng, gợi ý task interaction/gradient conflict hoặc loss/sampling không cân bằng. Cần nhiều seeds và ablation theo layer.

**Bài 11.** Dùng self-supervised task trong pretraining/early epochs rồi bỏ auxiliary head, fine-tune main-only. So với joint training kéo dài và main-only from scratch dưới cùng compute budget; chọn schedule bằng validation.

**Bài 12.** Bắt đầu main-only baseline; định nghĩa primary metric/constraints; audit từng candidate về label quality, coverage, leakage và deployment availability; đo affinity bằng representation/gradient nếu hữu ích; chạy từng auxiliary ablation; đánh giá main/subgroups/robustness/cost qua nhiều seeds; chọn task theo main validation, khóa cấu hình và báo test một lần.

</details>

## 15. Checklist lựa chọn tác vụ bổ trợ

- [ ] Main task, primary metric và deployment constraints đã được định nghĩa.
- [ ] Mỗi candidate có giả thuyết transfer cụ thể.
- [ ] Đã phân biệt semantic correlation với representation/gradient affinity.
- [ ] Đã audit label quality, missingness, class imbalance và taxonomy.
- [ ] Đã kiểm tra data coverage, domain/source alignment và leakage.
- [ ] Đã xem xét invariance của main task và auxiliary task.
- [ ] Đã chọn mức chia sẻ phù hợp: hard, soft, partial, adapters hoặc separate.
- [ ] Loss được mask đúng với missing labels và normalize theo valid samples.
- [ ] Loss weights/sampling ratios được ghi rõ và kiểm tra gradient norms.
- [ ] Có main-only và capacity-matched baselines.
- [ ] Đã ablate từng auxiliary task trước khi kết hợp.
- [ ] Main metric là tiêu chí giữ task; auxiliary metric chỉ là thông tin bổ sung.
- [ ] Đã đánh giá subgroup, robustness, calibration và uncertainty.
- [ ] Đã đo training/inference compute, memory và annotation cost.
- [ ] Task hữu ích chỉ ở giai đoạn đầu được cân nhắc chuyển sang pretraining.
- [ ] Checkpoint lưu task set, label mapping, masks, weights và sampling policy.
- [ ] Test set chỉ dùng sau khi đã khóa task selection và hyperparameters.

**Kết luận:** Chọn tác vụ bổ trợ là tìm những mục tiêu cung cấp thông tin hữu ích cho biểu diễn mà nhiệm vụ chính cần, trong khi giữ được dữ liệu, nhãn và gradient ở trạng thái phù hợp. Quan hệ ngữ nghĩa hoặc tương quan nhãn chỉ giúp tạo candidate; quyết định cần thêm bằng chứng về representation, gradient, label quality và quan trọng nhất là kết quả main-task ablation. Nếu task có ích ở một số tầng nhưng xung đột ở tầng khác, hãy điều chỉnh mức chia sẻ; nếu nó chỉ hữu ích ở giai đoạn đầu, hãy dùng như pretraining. Chỉ giữ tác vụ khi cải thiện nhiệm vụ chính ổn định qua seeds, subgroups và domain splits, với chi phí chấp nhận được.
