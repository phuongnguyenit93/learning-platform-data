# So sánh biểu diễn có giám sát, tự giám sát và chuyển giao

Một hệ thống deep learning có thể học biểu diễn từ nhãn, từ cấu trúc của dữ liệu chưa gán nhãn, hoặc tái sử dụng biểu diễn đã học ở một nhiệm vụ/miền khác. Ba cách tiếp cận này thường được đặt cạnh nhau, nhưng chúng không hoàn toàn cùng một trục khái niệm: **supervised learning** và **self-supervised learning** mô tả nguồn tín hiệu huấn luyện; **transfer learning** mô tả cách tái sử dụng kiến thức/biểu diễn đã học từ source task/domain cho một nhiệm vụ hoặc miền đích.

Vì vậy, một encoder được huấn luyện có giám sát trên một bộ ảnh tổng quát có thể được chuyển giao sang phân loại ảnh y tế; một encoder tự giám sát bằng contrastive learning cũng có thể được chuyển giao sang phân loại, retrieval hoặc segmentation. Câu hỏi thực nghiệm đúng không chỉ là “phương pháp nào tốt hơn?”, mà còn là: biểu diễn học được có giữ thông tin hữu ích cho nhiệm vụ đích không, cần bao nhiêu nhãn, cần bao nhiêu compute, và kết quả có ổn định khi đổi miền dữ liệu hay không?

Bài học trình bày cơ chế học biểu diễn có giám sát, tự giám sát và chuyển giao; các objective thường gặp; cách đánh giá bằng linear probing, k-nearest neighbors và fine-tuning; thiết kế so sánh công bằng; cùng các rủi ro như data leakage, pretraining contamination và domain shift. Ví dụ tập trung vào PyTorch nhưng nguyên tắc áp dụng cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

Mục tiêu là thiết kế một thí nghiệm có thể phân biệt chất lượng biểu diễn với lợi ích từ fine-tuning, lượng nhãn, kiến trúc và ngân sách tính toán; từ đó xác định phương pháp phù hợp với mục tiêu triển khai.

Bài học thuộc chương **So sánh thực nghiệm** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt supervised learning, self-supervised learning và transfer learning theo đúng trục khái niệm.
2. Mô tả cách encoder tạo embedding và cách objective định hình không gian biểu diễn.
3. So sánh cross-entropy, contrastive learning, masked prediction và các objective tự giám sát khác.
4. Phân biệt pretraining, linear probing, kNN evaluation và fine-tuning.
5. Thiết kế thí nghiệm so sánh representation quality với downstream adaptation.
6. Đánh giá hiệu quả khi thay đổi tỷ lệ nhãn và lượng dữ liệu pretraining.
7. Kiểm soát kiến trúc, initialization, augmentation, compute budget và hyperparameter search.
8. Phát hiện leakage giữa pretraining, train, validation và test.
9. Đánh giá domain shift, label shift và transfer distance.
10. Chọn metric phù hợp cho classification, retrieval, segmentation và các modality khác.
11. Báo cáo uncertainty qua nhiều seeds và phân tích theo subgroup.
12. Xây dựng pipeline PyTorch cho supervised pretraining, contrastive learning, linear probe và fine-tuning.

## 1. Ba khái niệm nằm trên những trục khác nhau

### 1.1. Supervised learning

Supervised learning sử dụng cặp input-target \((x,y)\). Model học tham số để dự đoán target từ input, ví dụ phân loại ảnh theo nhãn, nhận dạng âm thanh theo transcript hoặc dự báo giá trị chuỗi thời gian.

Tín hiệu học đến từ nhãn do con người, quy trình nghiệp vụ, cảm biến hoặc một hệ thống khác tạo ra. Chất lượng biểu diễn phụ thuộc độ đúng, độ phủ và định nghĩa của nhãn.

### 1.2. Self-supervised learning

Self-supervised learning tạo tín hiệu huấn luyện từ chính dữ liệu, thường không cần nhãn thủ công của downstream task. Ví dụ:
- Dự đoán phần bị che trong ảnh hoặc văn bản.
- Ghép hai augmentation của cùng một ảnh thành positive pair.
- Dự đoán đoạn audio tiếp theo hoặc đặc trưng bị che.
- Dự đoán phần tiếp theo của chuỗi thời gian.
- Dự đoán liên kết hoặc cấu trúc bị ẩn trong graph.

Self-supervised vẫn có objective và target; target được tạo từ dữ liệu hoặc biến đổi dữ liệu thay vì nhãn thủ công của task đích.

### 1.3. Transfer learning

Transfer learning tái sử dụng tham số hoặc biểu diễn đã học từ source task/domain cho target task/domain. Các dạng thường gặp:
- Dùng encoder pretrained làm feature extractor.
- Đóng băng encoder và huấn luyện head mới.
- Fine-tune một phần hoặc toàn bộ encoder.
- Transfer từ modality/task liên quan.
- Domain adaptation khi phân phối source và target khác nhau.

Transfer learning có thể bắt đầu từ supervised pretraining hoặc self-supervised pretraining. Nó không phải một objective đối lập với hai phương pháp kia.

### 1.4. Sơ đồ quan hệ

~~~mermaid
flowchart TD
    A[Source data] --> B{Tín hiệu pretraining}
    B --> C[Supervised objective]
    B --> D[Self-supervised objective]
    C --> E[Pretrained encoder]
    D --> E
    E --> F[Transfer sang target task]
    F --> G[Linear probe]
    F --> H[Partial fine-tuning]
    F --> I[Full fine-tuning]
    F --> J[Retrieval hoặc downstream evaluation]
~~~

Sơ đồ cho thấy supervised và self-supervised có thể tạo encoder nguồn; transfer là giai đoạn sử dụng encoder đó trên task đích. Trong thực nghiệm, phải ghi rõ encoder được pretrain bằng dữ liệu và objective nào.

## 2. Biểu diễn là gì?

Một encoder ánh xạ input \(x\) thành vector hoặc tensor biểu diễn:

\[
z=f_\theta(x).
\]

Head downstream sử dụng z để dự đoán:

\[
\hat y=g_\phi(z).
\]

Với classification, g có thể là linear layer + softmax. Với retrieval, z được so sánh bằng cosine similarity hoặc một metric đã chọn. Với segmentation, z có thể là feature maps nhiều độ phân giải thay vì vector toàn cục.

Một biểu diễn hữu ích thường:
- Giữ thông tin cần cho task đích.
- Gom các mẫu có ngữ nghĩa tương tự theo metric phù hợp.
- Phân biệt các lớp cần phân biệt.
- Ít nhạy với biến đổi không quan trọng.
- Tổng quát hóa sang dữ liệu mới.
- Có thể thích nghi khi số nhãn đích hạn chế.

Không có một embedding duy nhất tốt nhất cho mọi task. Objective có thể khuyến khích một số thuộc tính và làm mất thông tin khác.

### 2.1. Invariance và equivariance

Invariance nghĩa là biểu diễn hoặc dự đoán ít thay đổi dưới một biến đổi được xem là không quan trọng. Ví dụ, classifier ảnh thường muốn giữ nhãn khi ảnh thay đổi ánh sáng nhẹ.

Equivariance nghĩa là biểu diễn thay đổi có cấu trúc tương ứng với biến đổi input. Với segmentation, khi ảnh được dịch chuyển, mask dự đoán cũng cần dịch chuyển tương ứng; invariant toàn cục có thể làm mất thông tin vị trí.

Augmentation và objective quyết định biến đổi nào model được khuyến khích bỏ qua. Nếu augmentation xóa mất tín hiệu quan trọng, biểu diễn có thể không phù hợp task đích.

### 2.2. Geometry của embedding space

Các cách đánh giá thường dựa trên:
- Cosine similarity.
- Euclidean distance.
- Dot product.
- Neighborhood consistency.
- Linear separability.
- Cluster structure.

Metric phải phù hợp cách embedding được train và cách ứng dụng sử dụng. Embeddings có norm khác nhau có thể làm dot product ưu tiên magnitude; L2 normalization giúp so sánh hướng nhưng có thể loại bỏ thông tin norm nếu norm có ý nghĩa.

## 3. Biểu diễn học có giám sát

### 3.1. Classification objective

Với logits \(a\) và target class y, cross-entropy:

\[
L_{\mathrm{CE}}
=
-\log
\frac{\exp(a_y)}
{\sum_{k=1}^{K}\exp(a_k)}.
\]

Encoder và classifier được tối ưu cùng nhau để phân biệt các lớp đã gán nhãn.

### 3.2. Ưu điểm

- Tín hiệu trực tiếp gắn với task cần giải quyết.
- Dễ diễn giải metric và mục tiêu tối ưu.
- Có thể học decision boundary tốt khi nhãn đủ chất lượng.
- Là baseline quan trọng cho downstream task có nhãn.
- Có thể cho hiệu quả cao khi source task gần target task.

### 3.3. Hạn chế

- Cần lượng nhãn đủ lớn và đại diện.
- Nhãn nhiễu hoặc định nghĩa không nhất quán làm lệch biểu diễn.
- Encoder có thể tập trung vào shortcut tương quan với label.
- Biểu diễn có thể thiếu thông tin cho task khác.
- Hiệu quả giảm khi source label taxonomy khác target task.

### 3.4. Supervised pretraining không chỉ là classification

Các objective có giám sát còn gồm:
- Regression.
- Metric learning với labels.
- Detection và segmentation losses.
- Sequence-to-sequence prediction.
- Multi-task objectives.
- Ranking và pairwise preference losses.

Khi báo “supervised representation”, cần ghi task, label source, objective, loss weights và dữ liệu được dùng.

## 4. Biểu diễn học tự giám sát

Self-supervised learning thiết kế bài toán phụ từ dữ liệu để encoder học cấu trúc hữu ích. Các objective khác nhau tạo ra bias khác nhau.

### 4.1. Contrastive learning

Contrastive learning kéo gần hai views được xem là cùng một instance và đẩy xa các views của instances khác.

Với anchor i, positive j và tập negatives, một dạng InfoNCE:

\[
L_i
=
-\log
\frac{\exp(\operatorname{sim}(z_i,z_j)/\tau)}
{\sum_{k\ne i}\exp(\operatorname{sim}(z_i,z_k)/\tau)},
\]

trong đó \(\tau\) là temperature và sim thường là cosine similarity hoặc dot product trên embedding đã chuẩn hóa.

Các quyết định quan trọng:
- Positive pair được tạo bằng augmentation nào?
- Negative samples đến từ đâu?
- Batch size và cross-device negatives là bao nhiêu?
- Có false negatives hay không?
- Temperature và projection head được chọn thế nào?

Nếu hai mẫu cùng ngữ nghĩa nhưng được xem là negatives, model có thể học tách chúng không mong muốn.

### 4.2. Masked prediction

Masked prediction che một phần input và yêu cầu model dự đoán nội dung bị che hoặc representation của nó.

Ví dụ:
- Masked language modeling dự đoán token bị che.
- Masked image modeling dự đoán patch hoặc latent target.
- Audio masking dự đoán frame/features bị che.
- Time-series masking dự đoán đoạn bị ẩn.
- Graph masking dự đoán node/edge attributes hoặc cấu trúc.

Mask ratio, target representation và reconstruction loss ảnh hưởng loại thông tin encoder học được. Tái tạo pixel/feature không đồng nghĩa tối ưu trực tiếp cho phân biệt lớp.

### 4.3. Predictive và temporal objectives

Với chuỗi thời gian/audio, model có thể dự đoán tương lai, context hoặc latent state. Objective dự báo buộc representation giữ thông tin dự đoán được, nhưng có thể ưu tiên tín hiệu dễ dự báo hơn tín hiệu quan trọng cho downstream task.

Cần tránh target leakage qua cửa sổ tương lai hoặc preprocessing sử dụng dữ liệu sau thời điểm dự báo.

### 4.4. Clustering và self-distillation

Một số phương pháp tạo pseudo-target bằng clustering hoặc dùng teacher network để cung cấp target representation cho student. Chúng có thể học cấu trúc mà không cần nhãn thủ công, nhưng cần kiểm soát:
- Collapse (mọi input cho representation gần như giống nhau).
- Cluster imbalance.
- Teacher/student update schedule.
- Augmentation views.
- Temperature/sharpening.
- Batch và data distribution.

### 4.5. Ưu điểm và hạn chế

| Khía cạnh | Self-supervised thường có lợi | Hạn chế cần kiểm tra |
|---|---|---|
| Dữ liệu | Dùng nhiều dữ liệu chưa gán nhãn | Dữ liệu lớn vẫn tốn compute/storage |
| Nhãn | Giảm phụ thuộc nhãn thủ công ở pretraining | Downstream evaluation vẫn cần labels |
| Transfer | Có thể học features rộng và reusable | Objective có thể lệch target task |
| Robustness | Augmentation có thể khuyến khích invariance | Augmentation sai làm mất tín hiệu |
| Scale | Có thể tận dụng corpus lớn | Tuning, false negatives và compute cost |
| Domain | Có thể pretrain trên target-domain unlabeled data | Cần công khai transductive setting và overlap |

## 5. Transfer learning từ biểu diễn đã học

### 5.1. Feature extraction

Đóng băng encoder \(f_\theta\), tính embedding z và huấn luyện head \(g_\phi\):

\[
\min_\phi
\sum_{(x,y)\in D_{\mathrm{target}}}
L(g_\phi(f_\theta(x)),y).
\]

Encoder không cập nhật. Đây là cách kiểm tra mức độ thông tin tuyến tính có sẵn trong biểu diễn.

### 5.2. Linear probing

Linear probe là trường hợp head chỉ là một linear classifier. Nếu linear probe tốt, các lớp target có thể được phân tách tương đối tốt trong embedding space bằng decision boundary tuyến tính.

Linear probe không đo toàn bộ khả năng transfer:
- Một representation có thể cần nonlinear head để khai thác thông tin.
- BatchNorm hoặc normalization protocol có thể ảnh hưởng.
- Feature layer được chọn có thể làm kết quả thay đổi.
- Hyperparameter head vẫn cần tune công bằng.

### 5.3. Partial fine-tuning

Chỉ mở một số tầng cuối để cập nhật, giữ các tầng đầu frozen. Cách này cân bằng khả năng thích nghi với nguy cơ overfit khi target labels ít.

### 5.4. Full fine-tuning

Cập nhật toàn bộ encoder và task head. Fine-tuning có thể đạt chất lượng cao khi target data đủ và source-target gần nhau; nhưng có thể overfit hoặc catastrophic forgetting nếu dữ liệu ít, LR quá lớn hoặc domain shift mạnh.

### 5.5. Adapter, LoRA và parameter-efficient transfer

Một số phương pháp chỉ thêm hoặc cập nhật một phần nhỏ tham số:
- Adapter layers.
- Low-Rank Adaptation (LoRA).
- Prompt/prefix tuning.
- Bias-only hoặc normalization-only tuning.

Các phương pháp này giảm số tham số cần cập nhật/lưu, nhưng không đảm bảo latency inference giảm. Adapter/LoRA có thể cần merge weights hoặc runtime hỗ trợ để tránh overhead.

## 6. So sánh supervised, self-supervised và transfer

| Tiêu chí | Supervised pretraining | Self-supervised pretraining | Transfer learning |
|---|---|---|---|
| Trục khái niệm | Nguồn target labels | Tín hiệu tự tạo từ data | Tái sử dụng kiến thức nguồn |
| Dữ liệu pretraining | Input + labels | Input, có thể không cần nhãn task | Encoder/checkpoint nguồn |
| Objective | Task loss có giám sát | Contrastive/masked/predictive... | Downstream loss hoặc probe |
| Cần target labels? | Có nếu train trực tiếp target | Không cho pretraining, có thể cần khi đánh giá | Tùy probe/fine-tune |
| Đầu ra | Encoder phù hợp source task | Encoder học cấu trúc dữ liệu | Encoder thích nghi target |
| Rủi ro | Label noise, shortcut, taxonomy mismatch | Objective mismatch, false negatives, collapse | Negative transfer, domain shift |

Không nên đặt “transfer” thành một đối thủ loại trừ supervised/self-supervised. Cần mô tả rõ nguồn encoder: supervised-pretrained hay self-supervised-pretrained, rồi cách transfer: frozen, partial hay full fine-tuning.

## 7. Các câu hỏi thực nghiệm cần tách riêng

Một nghiên cứu tốt nên tách ít nhất bốn câu hỏi:

1. **Representation quality:** encoder đã học có tổ chức embedding hữu ích không? Dùng linear probe, kNN hoặc retrieval.
2. **Adaptation ability:** encoder có thể thích nghi với target task không? Dùng partial/full fine-tuning.
3. **Label efficiency:** cần bao nhiêu target labels để đạt một mức chất lượng?
4. **Compute efficiency:** chất lượng đạt được trên mỗi GPU-hour, token/sample seen hoặc joule là bao nhiêu?

Một phương pháp có linear probe thấp nhưng fine-tuning tốt vẫn có thể transfer tốt sau adaptation. Một phương pháp có linear probe cao nhưng fine-tuning kém có thể nhạy với LR hoặc quên kiến thức nguồn. Không suy ra tất cả từ một metric.

## 8. Thiết kế protocol so sánh công bằng

### 8.1. Cùng target task và test set

Các phương pháp phải đánh giá trên cùng:
- Target task definition.
- Train/validation/test split.
- Preprocessing và label mapping.
- Metric implementation.
- Test examples.
- Checkpoint selection rule.

Nếu source data khác nhau, phải ghi rõ vì nguồn dữ liệu có thể quyết định kết quả.

### 8.2. Tách hai protocol: label budget và compute budget

**Label-budget comparison** trả lời phương pháp nào tận dụng target labels tốt hơn. Giữ tỷ lệ labels giống nhau, ví dụ 1%, 10%, 100%, với cùng split và sampling policy.

**Compute-budget comparison** trả lời phương pháp nào đạt quality tốt hơn với cùng compute hoặc energy. Cần tính pretraining cost, tuning, fine-tuning và evaluation; không chỉ tính downstream fine-tuning.

Hai protocol trả lời câu hỏi khác nhau. Không thể giữ đồng thời mọi đại lượng cố định nếu quy mô pretraining khác nhau.

### 8.3. Cùng kiến trúc khi muốn cô lập objective

Để so sánh supervised và self-supervised objectives, nên bắt đầu với cùng backbone hoặc kiến trúc có capacity tương đương. Giữ:
- Số layers và width.
- Input resolution/sequence length.
- Embedding dimension.
- Training data exposure nếu câu hỏi yêu cầu.
- Training steps hoặc compute budget.
- Optimizer search budget.

Nếu architecture khác nhau, kết quả phản ánh cả objective lẫn architecture.

### 8.4. Kiểm soát nguồn dữ liệu

Ghi:
- Dataset và version.
- Dữ liệu source pretraining.
- Dữ liệu target train/validation/test.
- Label provenance.
- Deduplication.
- Overlap detection.
- Thời điểm dữ liệu được thu thập.
- License và quyền sử dụng.

Nếu self-supervised pretraining dùng target test inputs không nhãn, đó là transductive setting. Phải công khai và không so trực tiếp với inductive baseline nếu không thiết kế protocol tương ứng.

### 8.5. Hyperparameter tuning công bằng

Tuning budget phải được kiểm soát:
- Số trials hoặc compute/time budget.
- Search space.
- Validation metric.
- Early stopping.
- Số seeds.
- Quy tắc chọn checkpoint.

Không tune kỹ một phương pháp nhưng dùng default cho phương pháp khác rồi kết luận phương pháp đầu tốt hơn.

## 9. Data leakage và pretraining contamination

### 9.1. Leakage giữa các splits

Leakage có thể xảy ra khi:
- Cùng subject xuất hiện ở train và test trong task cần generalize sang subject mới.
- Near-duplicate ảnh/văn bản xuất hiện ở nhiều splits.
- Cửa sổ time series chồng lấn qua ranh giới.
- Cùng speaker hoặc video clip xuất hiện ở train và test.
- Graph nodes/edges tạo đường liên kết giữa các splits không phù hợp protocol.

Split phải phản ánh đúng đơn vị generalization: sample, subject, device, site, time hoặc graph.

### 9.2. Pretraining contamination

Pretrained encoder có thể đã thấy test examples hoặc nội dung gần giống trong source corpus. Điều này đặc biệt quan trọng với web-scale pretraining và benchmark công khai.

Cần:
- Kiểm tra source data và cutoff date khi có thể.
- Deduplicate exact/near-duplicate.
- Ghi dữ liệu công khai có thể overlap.
- Phân biệt transductive và inductive evaluation.
- Thực hiện sensitivity analysis khi contamination không thể loại trừ.

Không thể luôn chứng minh không có overlap trong corpus rất lớn; cần mô tả giới hạn thay vì khẳng định tuyệt đối.

### 9.3. Label leakage qua preprocessing

Tokenizer, normalization statistics, vocabulary, feature selection hoặc imputation có thể vô tình fit trên toàn bộ dataset. Với protocol inductive, fit các tham số preprocessing trên train rồi áp dụng sang validation/test.

## 10. Label efficiency và learning curves

Một mục tiêu quan trọng của self-supervised pretraining và transfer là giảm số target labels cần thiết.

### 10.1. Label fractions

Tạo các tập nhãn con từ train split, ví dụ:
- 1%.
- 5%.
- 10%.
- 25%.
- 50%.
- 100%.

Giữ validation/test cố định. Sampling phải stratified hoặc group-aware theo task; với dữ liệu có subject clusters, tránh lấy nhiều windows từ cùng subject làm đại diện giả.

### 10.2. Learning curve

Vẽ metric downstream theo số labels hoặc số labeled examples. Đường cong cho biết:
- Phương pháp nào tốt khi labels rất ít.
- Phương pháp nào tận dụng thêm labels tốt hơn.
- Có điểm bão hòa hay không.
- Khoảng cách giữa frozen probe và fine-tuning.

Không chỉ báo một tỷ lệ labels nếu mục tiêu là label efficiency.

### 10.3. Label noise và imbalance

Supervised methods có thể nhạy với noisy labels. Self-supervised pretraining giảm phụ thuộc nhãn trong pretraining nhưng downstream fine-tuning vẫn có thể bị label noise/imbalance ảnh hưởng.

Báo:
- Class distribution.
- Sampling/reweighting.
- Label quality review.
- Macro-F1/per-class recall.
- Performance theo nhóm có ít labels.

## 11. Domain shift và negative transfer

### 11.1. Domain shift

Source và target có thể khác nhau về:
- Input distribution.
- Sensor/camera/microphone.
- Geography hoặc population.
- Language/dialect.
- Time period.
- Label taxonomy.
- Acquisition protocol.

Một encoder tốt trên source validation chưa chắc giữ chất lượng trên target.

### 11.2. Negative transfer

Negative transfer xảy ra khi sử dụng kiến thức nguồn làm kết quả target kém hơn một baseline không transfer hoặc một nguồn khác.

Nguyên nhân có thể:
- Source-target semantics không khớp.
- Source representation bỏ mất target cues.
- Fine-tuning LR quá cao/thấp.
- Target data quá ít.
- Pretraining biases.
- Label mapping sai.
- Normalization/preprocessing không tương thích.

Cần luôn có baseline train-from-scratch hoặc một baseline đơn giản trên target để phát hiện negative transfer.

### 11.3. Đánh giá transfer distance

Không có một transfer-distance metric duy nhất phù hợp mọi task. Có thể phân tích:
- Embedding distribution shift.
- Feature covariance.
- Class separability.
- Domain classifier accuracy.
- Performance khi freeze vs fine-tune.
- Per-domain metrics.
- Calibration drift.

Các phép đo này là chẩn đoán; domain classifier phân biệt source-target tốt không tự động chứng minh transfer sẽ thất bại.

## 12. Các phương pháp đánh giá biểu diễn

### 12.1. Linear probe

Đóng băng encoder, chỉ huấn luyện linear head. Nó kiểm tra khả năng phân tách tuyến tính của embedding.

Ưu điểm:
- Tốn ít compute.
- Dễ so sánh representations.
- Giảm ảnh hưởng của fine-tuning.

Giới hạn:
- Phụ thuộc layer/feature được lấy.
- Phụ thuộc normalization và regularization.
- Không đo hết khả năng adaptation.
- Linear probe có thể bất lợi cho representation cần nonlinear readout.

### 12.2. kNN evaluation

Với embedding test, tìm k neighbors trong embedding train và dự đoán theo labels lân cận. kNN không cần huấn luyện head phức tạp.

Cần cố định:
- Embedding normalization.
- Similarity metric.
- k.
- Temperature/weighting.
- Train embedding bank.
- Search implementation.

kNN phản ánh local neighborhood structure, nhưng nhạy với class imbalance, density và dimension.

### 12.3. Retrieval

Đánh giá retrieval bằng Recall@K, mean average precision (mAP), nDCG hoặc metric phù hợp. Phải nêu query/gallery split và cách xử lý cùng identity hoặc near duplicates.

### 12.4. Fine-tuning

Fine-tuning đánh giá khả năng thích nghi với task đích. Cần báo:
- Frozen layers.
- Learning rates cho backbone/head.
- Optimizer và schedule.
- Warmup.
- Weight decay.
- Augmentation.
- Number of steps/epochs.
- Early stopping và checkpoint rule.

### 12.5. So sánh probe và fine-tuning

| Kết quả | Diễn giải có thể |
|---|---|
| Linear probe cao, fine-tune cao | Features dễ đọc và thích nghi tốt |
| Linear probe thấp, fine-tune cao | Cần adaptation phi tuyến hoặc cập nhật encoder |
| Linear probe cao, fine-tune giảm | Có thể overfit, LR hoặc schedule không phù hợp |
| Cả hai thấp | Source data/objective/architecture có thể không phù hợp |
| kNN cao, linear probe thấp | Local neighborhoods tốt nhưng global linear separation yếu |

Các pattern chỉ là gợi ý chẩn đoán; cần kiểm tra tuning và uncertainty trước khi kết luận.

## 13. Metrics theo loại downstream task

| Task | Metric thường dùng | Lưu ý |
|---|---|---|
| Classification | Accuracy, macro-F1, AUROC, AUPRC | Imbalance và threshold |
| Regression | MAE, RMSE, R² | Scale và outliers |
| Retrieval | Recall@K, mAP, nDCG | Query/gallery protocol |
| Detection | mAP, AP theo size | IoU thresholds và class balance |
| Segmentation | mIoU, Dice | Pixel aggregation và class weighting |
| Speech/audio | WER, CER, event F1 | Speaker split và latency |
| Time series | MAE/RMSE, MASE, event metrics | Temporal split và horizon |
| Graph | Accuracy/F1, link prediction metrics | Node/edge/graph split |

Không dùng accuracy đơn lẻ nếu class imbalance hoặc cost của false positives/negatives khác nhau. Báo cả aggregate và subgroup metrics.

## 14. Supervised pretraining bằng PyTorch

Ví dụ minh họa một encoder và classification head được huấn luyện bằng cross-entropy. API model cụ thể phụ thuộc backbone.

~~~python
import torch
import torch.nn as nn

class SupervisedModel(nn.Module):
    def __init__(self, encoder, embedding_dim, num_classes):
        super().__init__()
        self.encoder = encoder
        self.classifier = nn.Linear(embedding_dim, num_classes)

    def forward(self, inputs):
        features = self.encoder(inputs)
        return self.classifier(features)

model = SupervisedModel(
    encoder=build_encoder(),
    embedding_dim=512,
    num_classes=100,
).to(device)

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=3e-4,
    weight_decay=1e-4,
)
criterion = nn.CrossEntropyLoss()

for inputs, labels in train_loader:
    inputs = inputs.to(device)
    labels = labels.to(device)

    optimizer.zero_grad(set_to_none=True)
    logits = model(inputs)
    loss = criterion(logits, labels)
    loss.backward()
    optimizer.step()
~~~

Trong thực nghiệm, lưu encoder weights riêng với classifier head để có thể transfer sang label space khác. Nếu source và target classes khác nhau, không tái sử dụng classifier cuối như thể label mapping giống nhau.

## 15. Contrastive self-supervised objective bằng PyTorch

Ví dụ dưới đây minh họa InfoNCE cho hai views của cùng batch. Mỗi sample trong view thứ nhất là positive của sample tương ứng ở view thứ hai; các sample còn lại trong batch là negatives.

~~~python
import torch
import torch.nn.functional as F

def info_nce_loss(z_view1, z_view2, temperature=0.1):
    batch_size = z_view1.shape[0]

    z1 = F.normalize(z_view1, dim=1)
    z2 = F.normalize(z_view2, dim=1)

    embeddings = torch.cat([z1, z2], dim=0)
    logits = embeddings @ embeddings.T
    logits = logits / temperature

    diagonal = torch.eye(
        2 * batch_size,
        device=logits.device,
        dtype=torch.bool,
    )
    logits = logits.masked_fill(diagonal, float("-inf"))

    targets = torch.cat([
        torch.arange(batch_size, 2 * batch_size),
        torch.arange(0, batch_size),
    ]).to(logits.device)

    return F.cross_entropy(logits, targets)
~~~

Loss này là minh họa cho một batch đơn trên một process. Training recipe thực tế cần:
- Augmentation tạo hai views có semantics phù hợp.
- Projection head.
- Optimizer và learning-rate schedule.
- Batch construction.
- Có thể dùng cross-device negatives trong distributed training.
- Xử lý false negatives và class collision.
- Theo dõi collapse và embedding distribution.

Không áp dụng augmentation chỉ vì phổ biến. Ví dụ, crop mạnh có thể loại bỏ vật thể nhỏ; time masking có thể xóa sự kiện hiếm; audio pitch shift có thể làm thay đổi nhãn trong một số task.

## 16. Trích xuất embedding và linear probe

Ví dụ giả định encoder trả về tensor shape [batch, embedding_dim]. Với CNN trả feature map, cần pooling; với Transformer, cần chọn CLS token, mean pooling hoặc token features theo protocol.

~~~python
import torch
import torch.nn as nn

def extract_features(encoder, loader, device):
    encoder.eval()
    feature_batches = []
    label_batches = []

    with torch.no_grad():
        for inputs, labels in loader:
            inputs = inputs.to(device)
            features = encoder(inputs)

            if features.ndim > 2:
                features = features.flatten(2).mean(dim=-1)

            feature_batches.append(features.cpu())
            label_batches.append(labels.cpu())

    return (
        torch.cat(feature_batches),
        torch.cat(label_batches),
    )

for parameter in encoder.parameters():
    parameter.requires_grad = False

encoder.eval()
linear_head = nn.Linear(embedding_dim, num_classes).to(device)
optimizer = torch.optim.AdamW(
    linear_head.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)

for inputs, labels in train_loader:
    inputs = inputs.to(device)
    labels = labels.to(device)

    with torch.no_grad():
        features = encoder(inputs)

    if features.ndim > 2:
        features = features.flatten(2).mean(dim=-1)

    logits = linear_head(features)
    loss = criterion(logits, labels)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
~~~

Cần dùng cùng feature extraction rule cho tất cả encoder. Nếu encoder có BatchNorm, giữ eval mode để running statistics không thay đổi trong linear probing. Có thể chuẩn hóa embedding nhưng phải áp dụng cùng protocol và chỉ fit normalization parameters trên train split.

## 17. Fine-tuning pretrained encoder

Ví dụ dùng learning rate nhỏ hơn cho backbone và lớn hơn cho task head:

~~~python
for parameter in encoder.parameters():
    parameter.requires_grad = True

model = DownstreamModel(
    encoder=encoder,
    num_classes=num_target_classes,
).to(device)

optimizer = torch.optim.AdamW(
    [
        {"params": model.encoder.parameters(), "lr": 1e-5},
        {"params": model.head.parameters(), "lr": 1e-4},
    ],
    weight_decay=1e-4,
)

for inputs, labels in train_loader:
    inputs = inputs.to(device)
    labels = labels.to(device)

    logits = model(inputs)
    loss = criterion(logits, labels)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
~~~

Đây là full fine-tuning với discriminative learning rates. Partial fine-tuning cần freeze các layers được chọn và chỉ đưa parameters trainable vào optimizer. So sánh phải tune LR cho từng protocol bằng cùng validation budget.

## 18. Thiết kế thí nghiệm label efficiency

Một ma trận thí nghiệm có thể gồm:

| Encoder initialization | 1% labels | 10% labels | 100% labels |
|---|---:|---:|---:|
| Random initialization | Train | Train | Train |
| Supervised pretrained | Probe + fine-tune | Probe + fine-tune | Probe + fine-tune |
| Self-supervised pretrained | Probe + fine-tune | Probe + fine-tune | Probe + fine-tune |

Giữ target test set cố định. Mỗi label fraction nên được tạo từ train split, dùng cùng sampling seed giữa phương pháp nếu có thể để giảm variance do subset khác nhau.

Có thể báo:
- Metric ở từng label fraction.
- Area under learning curve.
- Labels cần để đạt target quality.
- Fine-tuning steps và compute.
- Mean/std qua seeds.

### 18.1. Tách frozen và fine-tuning

Với mỗi pretrained encoder, nên có ít nhất:
- Linear probe.
- Partial fine-tune nếu phù hợp.
- Full fine-tune.

Như vậy có thể phân biệt representation quality có sẵn và khả năng adaptation khi cho phép cập nhật weights.

## 19. Kiểm soát compute và dữ liệu pretraining

### 19.1. Pretraining compute

Self-supervised pretraining có thể dùng corpus lớn và nhiều epochs. Nếu chỉ so downstream fine-tuning cost, sẽ bỏ qua chi phí đã bỏ ra để tạo encoder.

Báo riêng:
- Pretraining accelerator-hours.
- Tuning/pretraining trials.
- Dataset size và tokens/samples seen.
- Fine-tuning accelerator-hours.
- Total campaign cost.
- Inference cost nếu liên quan.

### 19.2. Reuse amortization

Nếu một pretrained encoder được tái sử dụng cho nhiều downstream tasks, có thể báo:
- Upfront pretraining cost.
- Marginal cost cho mỗi downstream task.
- Số task đã reuse.
- Tổng compute đến thời điểm báo cáo.

Không phân bổ pretraining cost cho mỗi task bằng một phép chia tùy tiện nếu chưa nêu giả định reuse horizon.

### 19.3. Source data scale

Ghi rõ:
- Số samples/tokens/audio hours/graphs.
- Số unique entities.
- Thời gian và domain.
- Có labels hay không.
- Data filtering và dedup.
- Public/private sources.
- Potential benchmark overlap.

Một encoder self-supervised trên dữ liệu lớn hơn nhiều không thể được so sánh như thể chỉ khác objective.

## 20. So sánh theo modality

### 20.1. Ảnh

- Supervised: phân loại trên nhãn ảnh.
- Self-supervised: contrastive views, masked image modeling hoặc teacher-student.
- Transfer: encoder ảnh nguồn sang classification, detection hoặc segmentation đích.

Cần giữ preprocessing, resolution, augmentation và object-scale distribution có ý nghĩa. Linear probe trên pooled embedding không thay thế đánh giá detection/segmentation trên feature maps.

### 20.2. Âm thanh

- Supervised: speech recognition, speaker/task labels hoặc event classification.
- Self-supervised: masked acoustic prediction, contrastive context prediction hoặc predictive latent targets.
- Transfer: encoder audio sang ASR, event detection, speaker-independent tasks.

Kiểm soát speaker overlap, recording device, language/dialect và temporal leakage. WER/CER hoặc event F1 thường phù hợp hơn accuracy tổng.

### 20.3. Văn bản

- Supervised: classification, NLI, sequence labeling.
- Self-supervised: masked language modeling, causal language modeling.
- Transfer: pretrained language encoder/model sang task đích bằng probe, head hoặc fine-tuning.

Kiểm tra document overlap, benchmark contamination, tokenizer/vocabulary và prompt/template leakage. Nếu dùng generative model, ghi rõ zero-shot, few-shot hay fine-tuning.

### 20.4. Time series

- Supervised: forecast/regression/classification với target labels.
- Self-supervised: masked segment prediction, temporal contrastive hoặc future latent prediction.
- Transfer: pretrain trên sensor/domain nguồn rồi thích nghi thiết bị, người dùng hoặc giai đoạn mới.

Split theo thời gian và entity. Không để cửa sổ chồng lấn hoặc normalization dùng tương lai làm rò rỉ.

### 20.5. Graph

- Supervised: node/edge/graph labels.
- Self-supervised: masked attributes, link prediction, context/structure objectives.
- Transfer: encoder graph nguồn sang graph/task/domain đích.

Cần định nghĩa transductive hay inductive node split, xử lý node overlap, edge visibility và graph construction. Không so sánh các phương pháp nếu một phương pháp được thấy toàn bộ target graph còn phương pháp khác chỉ thấy train subgraph mà không công khai protocol.

## 21. Statistical analysis và uncertainty

### 21.1. Multiple seeds

Chạy nhiều seeds để đo biến thiên từ initialization, data sampling và stochastic training. Báo:
- Mean và standard deviation.
- Confidence interval nếu phù hợp.
- Số seeds.
- Cùng seed pairing giữa các phương pháp khi khả thi.
- Failed runs và quy tắc loại bỏ.

### 21.2. Paired comparison

Nếu các phương pháp dùng cùng data splits/seeds, có thể so chênh lệch theo từng pair:

\[
\Delta_i = m_i^{(A)}-m_i^{(B)}.
\]

Báo mean và interval của \(\Delta\) có thể rõ hơn so sánh hai mean riêng. Chọn statistical test theo đơn vị độc lập; không coi nhiều windows từ cùng subject là independent observations.

### 21.3. Effect size và practical significance

Một chênh lệch metric nhỏ có thể có ý nghĩa thống kê nhưng không đáng kể về sản phẩm; ngược lại, một cải thiện nhỏ ở subgroup an toàn có thể quan trọng. Báo:
- Absolute difference.
- Relative difference khi phù hợp.
- Confidence interval.
- Practical threshold định trước.
- Compute cost để đạt cải thiện.

## 22. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Xem transfer learning là objective đối lập supervised/SSL | Trộn lẫn hai trục khái niệm | Ghi rõ source objective và adaptation protocol |
| Chỉ báo fine-tuning result | Không biết representation ban đầu tốt đến đâu | Báo linear probe/kNN và fine-tuning |
| So SSL corpus lớn với supervised corpus nhỏ mà bỏ qua scale | Kết luận sai về objective | Báo data scale và compute |
| Chỉ tính downstream compute | Bỏ qua pretraining cost | Báo upfront và marginal costs |
| Dùng test inputs trong SSL pretraining nhưng gọi inductive | Protocol không công bằng | Khai báo transductive setting hoặc loại overlap |
| Không kiểm tra benchmark contamination | Có thể đánh giá quá lạc quan | Dedup, cutoff và sensitivity analysis |
| Tune một phương pháp kỹ hơn | Search budget không cân bằng | Cùng validation/tuning budget |
| Dùng augmentation không phù hợp | Xóa tín hiệu target cần | Validate semantics của từng transform |
| Chỉ báo một seed | Không thấy training variance | Multiple seeds và interval |
| Chỉ dùng accuracy | Bỏ qua imbalance/subgroup | Macro-F1, per-class và calibration |
| Fine-tune LR quá cao | Catastrophic forgetting/overfit | Tune LR và freeze schedule |
| Dùng cùng head cho label spaces khác | Mapping sai | Thay downstream head phù hợp |
| So encoder khác feature layer | Không cô lập representation | Chuẩn hóa feature extraction protocol |
| Split ngẫu nhiên sample khi có entity/time | Leakage và test inflation | Group/time-aware split |
| Kết luận từ linear probe duy nhất | Bỏ qua adaptation ability | Kết hợp probe, kNN và fine-tuning |

## 23. Bài tập tự luyện

**Bài 1 — Phân loại khái niệm.** Một encoder được pretrain bằng contrastive learning trên ảnh không nhãn, sau đó đóng băng và huấn luyện linear classifier trên tập ảnh y tế có nhãn. Xác định giai đoạn self-supervised, transfer và linear probing.

**Bài 2 — Objective.** Giải thích vì sao positive pair và negative samples trong InfoNCE ảnh hưởng embedding geometry. Nêu một trường hợp false negative có thể xuất hiện.

**Bài 3 — Masked prediction.** Một time-series model che các đoạn liên tiếp rồi dự đoán lại. Nêu hai lợi ích và hai rủi ro của objective này với task phát hiện sự kiện ngắn.

**Bài 4 — Probe và fine-tune.** Encoder A có linear probe tốt hơn encoder B, nhưng sau full fine-tuning B tốt hơn A. Hãy nêu các giả thuyết cần kiểm tra trước khi kết luận.

**Bài 5 — Label efficiency.** Thiết kế learning curve với 1%, 5%, 10%, 25%, 50% và 100% labels. Nêu cách giữ split, sampling và validation/test công bằng.

**Bài 6 — Pretraining contamination.** Một SSL encoder được pretrain trên corpus web có thể chứa benchmark test images. Hãy đề xuất cách ghi nhận, kiểm tra overlap và giới hạn tuyên bố.

**Bài 7 — Compute fairness.** Một SSL run dùng 500 GPU-hours pretraining và 2 GPU-hours fine-tuning; supervised baseline dùng 20 GPU-hours tổng cộng. Hãy thiết kế hai cách báo cáo để so sánh label efficiency và compute efficiency.

**Bài 8 — Domain transfer.** Một audio encoder pretrain trên tiếng nói studio được chuyển sang audio ngoài hiện trường. Hãy thiết kế thí nghiệm gồm frozen probe, partial/full fine-tuning, speaker/device-disjoint split, metric và nhiều seeds.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Contrastive pretraining là self-supervised; tái sử dụng encoder y tế là transfer; đóng băng encoder và học linear classifier là linear probing. Linear probe là một protocol đánh giá transfer, không phải objective pretraining.
2. Positive pair kéo hai views của cùng instance lại gần; negatives tạo áp lực phân biệt instances. False negative xảy ra khi hai ảnh khác nhau nhưng cùng semantic class hoặc hai đoạn audio cùng speaker/event bị coi là negatives.
3. Có thể học temporal context và dùng unlabeled data; nhưng mask quá dài có thể làm mất tín hiệu ngắn, còn dự đoán từ tương lai hoặc normalization toàn chuỗi có thể gây leakage. Cần causal protocol và event-level metrics.
4. Kiểm tra LR/schedule, target data size, overfitting, feature layer, normalization, head capacity, seeds và tuning budget. B có thể cần adaptation phi tuyến tốt hơn nhưng representation ban đầu kém linear separability.
5. Giữ validation/test cố định; tạo subsets chỉ từ train, stratified/group-aware; dùng cùng subset seeds cho các phương pháp; báo mean/interval và metric theo từng fraction.
6. Ghi corpus/cutoff/license, dedup exact/near-duplicate, tìm benchmark names/identifiers khi có thể, báo khả năng overlap và chạy sensitivity analysis trên subset sạch nếu có. Không khẳng định không contamination khi không thể xác minh.
7. Label efficiency: so các phương pháp tại cùng label fractions và target protocol. Compute efficiency: cộng pretraining, tuning, fine-tuning và evaluation, hoặc báo upfront cost riêng cùng marginal cost per task; không chỉ tính fine-tuning.
8. So supervised/SSL source encoders nếu có; chạy frozen linear/kNN, partial và full fine-tune; split theo speaker và device/site; báo WER/event F1, latency, label fractions, multiple seeds, source-target data and compute.

</details>

## Ghi nhớ khi áp dụng

- Supervised và self-supervised mô tả nguồn tín hiệu học; transfer mô tả việc tái sử dụng biểu diễn nguồn cho task/miền đích.
- Cả supervised-pretrained và self-supervised-pretrained encoders đều có thể được transfer.
- Linear probe đo khả năng phân tách tuyến tính có sẵn; fine-tuning đo khả năng thích nghi; kNN kiểm tra local neighborhood structure.
- Objective và augmentation định hình invariance; biến đổi sai có thể xóa thông tin quan trọng.
- So sánh công bằng cần cùng target split, metric, preprocessing, checkpoint rule và tuning budget.
- Báo label fractions và learning curves để đánh giá label efficiency.
- Tính cả pretraining, tuning và downstream compute; không chỉ báo chi phí fine-tuning.
- Kiểm tra entity/time leakage, near-duplicates và pretraining contamination; khai báo transductive hay inductive protocol.
- Đánh giá domain shift và negative transfer bằng baseline train-from-scratch, probe và fine-tuning.
- Báo nhiều seeds, uncertainty, subgroup metrics, compute và điều kiện dữ liệu để kết luận có thể kiểm tra.
