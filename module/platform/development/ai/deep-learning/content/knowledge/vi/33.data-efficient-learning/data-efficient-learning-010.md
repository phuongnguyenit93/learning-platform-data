# So sánh tăng dữ liệu, tiền huấn luyện và thay đổi kiến trúc

## 1. Ba đòn bẩy khi dữ liệu huấn luyện khan hiếm

Khi chỉ có ít dữ liệu gán nhãn, mô hình dễ ghi nhớ training examples nhưng không tổng quát hóa tốt sang dữ liệu mới. Có ba hướng can thiệp phổ biến:

- **Tăng dữ liệu (data augmentation):** tạo các biến thể hợp lý từ dữ liệu hiện có để mô hình nhìn thấy nhiều điều kiện hơn.
- **Tiền huấn luyện (pretraining):** học biểu diễn hoặc tham số ban đầu từ một tập dữ liệu/task lớn hơn, sau đó chuyển sang target task.
- **Thay đổi kiến trúc (architecture changes):** chọn hoặc điều chỉnh cấu trúc mạng để đưa vào inductive bias phù hợp, kiểm soát capacity và giảm số mẫu cần thiết để học.

Ba hướng này tác động vào những phần khác nhau của bài toán. Augmentation thay đổi phân phối mẫu mà mô hình được huấn luyện; pretraining thay đổi điểm khởi tạo và kiến thức biểu diễn; architecture changes thay đổi hypothesis class và inductive bias của mô hình. Chúng có thể kết hợp, nhưng không thể thay thế lẫn nhau trong mọi trường hợp.

Ví dụ, một tập ảnh y tế nhỏ có thể hưởng lợi từ augmentation bảo toàn cấu trúc giải phẫu, backbone pretrained trên ảnh phù hợp và kiến trúc CNN có inductive bias không gian. Nhưng augmentation quá mạnh có thể làm biến dạng tổn thương; pretraining trên ảnh tự nhiên có thể có domain gap; kiến trúc quá nhỏ có thể không biểu diễn đủ chi tiết cần thiết.

Trong chương **Học ít dữ liệu** của module **AI_DEEP_LEARNING**, bài học này so sánh tăng dữ liệu, tiền huấn luyện và thay đổi kiến trúc. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Chọn can thiệp dựa trên nguyên nhân thiếu dữ liệu: thiếu biến thiên quan sát, thiếu biểu diễn tốt hay mô hình có inductive bias/capacity chưa phù hợp. Đánh giá trên cùng target split và label budget để biết biện pháp nào thực sự giúp.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích cơ chế và giả định của data augmentation, pretraining và architecture changes.
- Phân biệt augmentation bảo toàn nhãn với augmentation làm đổi semantics.
- Chọn giữa supervised, self-supervised và domain-specific pretraining.
- Quyết định freeze, linear probing, partial fine-tuning hay full fine-tuning.
- Hiểu ảnh hưởng của inductive bias, model capacity và regularization.
- So sánh ba hướng theo hiệu quả, chi phí, rủi ro và khả năng triển khai.
- Thiết kế ablation tách riêng đóng góp của từng biện pháp và các tổ hợp.
- Xây dựng baseline PyTorch cho augmentation, transfer initialization và kiến trúc gọn.
- Đánh giá theo nhiều label budgets, seeds và subgroup mà không rò rỉ test data.

## 2. Mô hình hóa bài toán ít dữ liệu

### 2.1. Target risk

Mục tiêu cuối cùng là giảm lỗi trên phân phối target:

\[
\mathcal R_t(\theta)
=\mathbb E_{(x,y)\sim P_t(X,Y)}
[\ell(f_\theta(x),y)].
\]

Ta chỉ có một tập gán nhãn nhỏ:

\[
\mathcal D_t=\{(x_i,y_i)\}_{i=1}^{n},
\qquad n\ \text{nhỏ}.
\]

Nếu mô hình có nhiều tham số so với lượng thông tin độc lập trong dữ liệu, nó có thể đạt training loss thấp nhưng validation/test risk cao. Tuy nhiên, số tham số lớn không tự động gây overfitting; kiến trúc, pretraining, regularization, dữ liệu và optimizer cùng quyết định hiệu quả.

### 2.2. Ba nơi có thể đưa thêm prior

| Hướng | Thay đổi chính | Prior/kiến thức được đưa vào |
| --- | --- | --- |
| Augmentation | Tập mẫu và phân phối huấn luyện | Các biến đổi nào được xem là hợp lệ |
| Pretraining | Initialization/representation | Cấu trúc đã học từ source data/tasks |
| Architecture | Không gian hàm và inductive bias | Cấu trúc nào được giả định hữu ích |

Ba hướng đều có thể giảm nhu cầu nhãn target, nhưng thông qua cơ chế khác nhau. Một phép đo augmentation tốt không chứng minh pretraining tốt; một backbone pretrained tốt cũng không bảo đảm kiến trúc/heads phù hợp target task.

### 2.3. Phân biệt dữ liệu, nhãn và kiến thức

- **Thiếu dữ liệu thô:** có ít observations hoặc ít điều kiện môi trường. Augmentation có thể tạo biến thể, nhưng không tạo ra mọi trường hợp mới có thật.
- **Thiếu nhãn:** có nhiều dữ liệu chưa gán nhãn. Self-supervised pretraining hoặc semi-supervised learning có thể tận dụng chúng.
- **Thiếu biểu diễn:** target labels ít nhưng có source data liên quan. Pretraining có thể cung cấp feature hữu ích.
- **Sai inductive bias/capacity:** mô hình quá lớn, quá nhỏ hoặc cấu trúc không phản ánh quan hệ dữ liệu. Thay đổi kiến trúc có thể giúp.

Trước khi chọn biện pháp, hãy xác định chính xác nút thắt thuộc nhóm nào và dữ liệu nào thực sự có thể sử dụng.

## 3. Tăng dữ liệu (data augmentation)

### 3.1. Ý tưởng

Augmentation áp dụng một phép biến đổi ngẫu nhiên \(T\) lên input và điều chỉnh target nếu cần:

\[
(x',y')=(T(x),g_T(y)).
\]

Với classification bất biến theo phép biến đổi, thường có \(g_T(y)=y\). Với tác vụ cần equivariance, nhãn phải được biến đổi tương ứng. Ví dụ, khi xoay ảnh cho segmentation, mask phải được xoay cùng góc; khi đảo chuỗi thời gian, nhãn phụ thuộc hướng thời gian có thể phải thay đổi hoặc phép biến đổi đó không hợp lệ.

Augmentation mô phỏng những biến thiên có thể gặp trong deployment: góc nhìn, ánh sáng, noise, crop, tốc độ, cách diễn đạt hoặc missingness. Nó giúp mô hình không phụ thuộc quá mức vào một cách quan sát duy nhất.

### 3.2. Invariance và equivariance

Một mô hình invariant với biến đổi \(T\) nếu:

\[
f(T(x))\approx f(x).
\]

Điều này phù hợp khi biến đổi không làm đổi nhãn, ví dụ thay đổi độ sáng nhẹ trong một số bài toán phân loại ảnh.

Một mô hình equivariant nếu biến đổi input dẫn đến biến đổi output theo quy tắc tương ứng:

\[
f(T(x))\approx T'(f(x)).
\]

Ví dụ, dịch ảnh làm bounding box hoặc segmentation mask dịch theo. Ép output bất biến trong trường hợp cần equivariance sẽ làm mất thông tin vị trí.

### 3.3. Augmentation phải bảo toàn semantics

Không phải biến đổi nào cũng giữ nhãn. Cần tự hỏi:

- Sau biến đổi, đối tượng/sự kiện/quan hệ còn giữ ý nghĩa ban đầu không?
- Nhãn có cần biến đổi theo input không?
- Biến đổi có tạo ra điều kiện thực tế trong deployment không?
- Có làm mất tín hiệu nhỏ nhưng quyết định nhãn không?

Ví dụ, horizontal flip thường hợp lý cho ảnh động vật, nhưng có thể sai với biển báo có chữ, ảnh y tế có định hướng trái/phải hoặc tác vụ nhận dạng hướng. Time reversal có thể hợp lý cho một số tín hiệu nhưng phá quan hệ nhân quả trong forecasting.

### 3.4. Các nhóm augmentation

| Nhóm | Ví dụ | Mục tiêu | Rủi ro |
| --- | --- | --- | --- |
| Hình học | Crop, resize, rotate, translate, flip | Thay đổi góc nhìn/vị trí | Cắt mất đối tượng hoặc đổi hướng |
| Màu/ánh sáng | Brightness, contrast, saturation | Thay đổi điều kiện chụp | Làm mất dấu hiệu màu quan trọng |
| Nhiễu | Gaussian noise, blur, compression | Tăng robustness | Noise không giống deployment |
| Che khuất | Cutout, random erasing | Giảm phụ thuộc một vùng | Che mất vùng chứa nhãn |
| Trộn mẫu | MixUp, CutMix | Regularize decision boundary | Nhãn trộn không phù hợp semantics |
| Văn bản | Token dropout, span masking, paraphrase | Tăng biến thể ngôn ngữ | Đổi phủ định/thực thể/ý định |
| Âm thanh | Time shift, gain, noise, masking | Robustness với môi trường thu | Đổi pitch/speaker/event cues |
| Chuỗi thời gian | Jitter, scaling, window crop | Biến thiên sensor/độ lớn | Phá xu hướng, thứ tự hoặc đơn vị |
| Đồ thị | Node/edge dropout, subgraph sampling | Robustness cấu trúc | Xóa quan hệ quyết định nhãn |

### 3.5. MixUp

MixUp tạo mẫu tổng hợp bằng nội suy hai inputs và labels:

\[
\tilde x=\lambda x_i+(1-\lambda)x_j,
\qquad
\tilde y=\lambda y_i+(1-\lambda)y_j,
\]

với \(\lambda\sim\operatorname{Beta}(\alpha,\alpha)\).

MixUp khuyến khích dự đoán biến thiên mượt giữa các mẫu. Với classification, loss thường là tổng có trọng số của hai label losses. Với dữ liệu có semantics không tuyến tính theo phép trộn, mẫu tổng hợp có thể không tương ứng với một quan sát hợp lệ.

### 3.6. CutMix

CutMix thay một vùng của ảnh \(x_i\) bằng vùng tương ứng từ \(x_j\). Label được trộn theo tỷ lệ diện tích thực tế còn lại của từng ảnh:

\[
\tilde y=\lambda y_i+(1-\lambda)y_j.
\]

CutMix có thể giúp mô hình chú ý nhiều vùng của ảnh, nhưng vùng cắt cần được xử lý phù hợp với detection/segmentation labels. Nếu nhãn phụ thuộc một vùng rất nhỏ, tỷ lệ diện tích có thể không phản ánh đúng mức thông tin còn lại.

### 3.7. Augmentation online và offline

- **Online augmentation:** biến đổi được lấy mẫu khi đọc batch. Tạo nhiều biến thể qua các epoch, tiết kiệm dung lượng lưu trữ nhưng tốn CPU/GPU trong training.
- **Offline augmentation:** tạo trước các bản biến đổi và lưu lại. Dễ tái sử dụng, nhưng tốn storage và có thể làm dataset phình to với số biến thể cố định.

Online augmentation thường linh hoạt hơn; offline phù hợp khi phép biến đổi tốn thời gian hoặc cần tái lập chính xác. Cần cố định seed/config nếu muốn so sánh công bằng.

## 4. Tiền huấn luyện (pretraining)

### 4.1. Ý tưởng

Pretraining học tham số hoặc representation từ một source dataset/task trước khi dùng cho target task:

\[
\theta_0=\operatorname{Pretrain}(\mathcal D_s,\mathcal T_s),
\]

\[
\theta_t=\operatorname{Adapt}(\theta_0,\mathcal D_t).
\]

Source data có thể lớn hơn target, có nhiều nhãn hơn, hoặc có dữ liệu chưa gán nhãn. Mục tiêu là học feature tổng quát, cấu trúc ngữ nghĩa hoặc initialization giúp target task cần ít labels hơn.

### 4.2. Supervised pretraining

Mô hình học từ source labels bằng classification, detection, language modeling hoặc task giám sát khác. Ưu điểm là tín hiệu học rõ ràng; hạn chế là representation có thể thiên về source label taxonomy hoặc shortcut của source dataset.

### 4.3. Self-supervised pretraining

Mô hình tạo supervision từ chính dữ liệu, không cần nhãn thủ công cho từng sample. Ví dụ:

- Masked prediction: dự đoán phần input bị che.
- Contrastive learning: phân biệt views/cặp tương ứng với negatives.
- Next-token prediction: dự đoán token tiếp theo.
- Temporal prediction: dự đoán đoạn tương lai hoặc quan hệ thời gian.
- Graph pretext tasks: dự đoán cấu trúc/thuộc tính bị ẩn.

Self-supervised learning có thể tận dụng nguồn dữ liệu target-domain chưa gán nhãn. Tuy vậy, pretext task không bảo đảm representation tối ưu cho downstream task; vẫn cần evaluation trên target labels độc lập.

### 4.4. Domain-specific pretraining

Pretraining trên dữ liệu gần target có thể hiệu quả hơn pretraining tổng quát khi modality, sensor, vocabulary hoặc semantics đặc thù. Ví dụ:

- Ảnh y tế từ cùng loại thiết bị.
- Âm thanh từ cùng môi trường công nghiệp.
- Văn bản chuyên ngành với thuật ngữ tương ứng.
- Chuỗi thời gian từ cùng loại sensor/operating regime.
- Graph có node/edge semantics tương tự.

Domain-specific data cần được kiểm tra chất lượng, provenance, license và khả năng overlap với validation/test.

### 4.5. Freeze, linear probe và fine-tuning

Ba chiến lược phổ biến:

1. **Linear probing:** freeze encoder, chỉ huấn luyện linear head. Dùng để đo feature có sẵn hữu ích đến đâu.
2. **Partial fine-tuning:** mở một số tầng cuối hoặc adapters để thích nghi có kiểm soát.
3. **Full fine-tuning:** cập nhật toàn bộ encoder và task head. Linh hoạt nhất nhưng dễ overfit khi labels rất ít.

Có thể dùng learning rate nhỏ hơn cho backbone pretrained và lớn hơn cho head mới. Cần chọn checkpoint theo validation, không theo test.

### 4.6. Domain gap và negative transfer

Pretraining không tự động có lợi. Nếu source và target khác nhau về semantics, acquisition process hoặc label function, representation có thể không phù hợp. Dấu hiệu:

- Linear probe thấp dù source accuracy cao.
- Fine-tuning nhanh overfit target training set.
- Một số target classes/subgroups giảm mạnh.
- Frozen features chứa shortcut không có ở deployment.

So sánh pretrained initialization với random initialization dưới cùng target data, compute và tuning budget. Có thể thử pretraining domain-specific hoặc chỉ fine-tune các phần phù hợp.

## 5. Thay đổi kiến trúc (architecture changes)

### 5.1. Inductive bias

Kiến trúc quy định cách mô hình biểu diễn quan hệ trong dữ liệu. Một inductive bias phù hợp có thể giảm số ví dụ cần thiết để học:

- CNN tận dụng local connectivity và weight sharing cho dữ liệu dạng lưới như ảnh.
- Transformer dùng attention để mô hình hóa quan hệ giữa tokens/patches, nhưng có thể cần dữ liệu hoặc pretraining đáng kể.
- RNN/temporal convolution/temporal Transformer mô hình hóa thứ tự và phụ thuộc thời gian.
- GNN tận dụng cấu trúc node-edge và message passing.

Chọn kiến trúc phù hợp modality và task giúp mô hình không phải học lại mọi cấu trúc từ dữ liệu nhỏ.

### 5.2. Điều chỉnh capacity

Với ít labels, có thể thử giảm số layers hoặc hidden dimensions; giảm số channels/heads; dùng bottleneck layers; chia sẻ weights giữa các vị trí hoặc thời điểm khi giả định phù hợp; dùng global pooling thay fully connected head quá lớn.

Giảm capacity có thể giảm overfitting và memory/compute, nhưng mô hình quá nhỏ sẽ underfit. Không chọn kiến trúc chỉ theo số parameters; khả năng biểu diễn và inductive bias cũng quan trọng.

### 5.3. Kiến trúc chuyên biệt theo modality

| Modality | Inductive bias/kiến trúc có thể thử | Khi cần thận trọng |
| --- | --- | --- |
| Ảnh | CNN, lightweight CNN, ViT pretrained, multi-scale features | Độ phân giải và chi tiết nhỏ |
| Âm thanh | 1D CNN, spectrogram CNN, audio Transformer | Sampling rate, pitch, thời lượng |
| Văn bản | Transformer encoder, compact language model | Tokenizer coverage và domain vocabulary |
| Chuỗi thời gian | TCN, RNN, temporal Transformer, state-space models | Causal order, seasonality, horizon |
| Đồ thị | GCN, GraphSAGE, GAT, graph Transformer | Heterogeneous relations và graph size |

Kiến trúc phải phù hợp với cách dữ liệu được thu thập và deployment. Một mô hình có inductive bias mạnh nhưng sai giả định có thể gây bias lớn hơn lợi ích từ ít dữ liệu.

### 5.4. Normalization và batch size

BatchNorm ước lượng running statistics từ mini-batches; khi batch rất nhỏ hoặc domain thay đổi, estimates có thể nhiễu hoặc không phù hợp. Có thể thử GroupNorm, LayerNorm hoặc freeze BatchNorm statistics khi fine-tune. Lựa chọn phụ thuộc kiến trúc và dữ liệu; không có normalization thay thế tốt nhất cho mọi trường hợp.

### 5.5. Regularization trong kiến trúc

Các thành phần có thể giúp kiểm soát overfitting:

- Dropout hoặc stochastic depth.
- Weight decay.
- Label smoothing cho classification khi giả định phù hợp.
- Bottleneck/adapters để giới hạn số tham số cập nhật.
- Early stopping theo validation.
- Weight sharing hoặc parameter-efficient fine-tuning.

Đây là các lựa chọn bổ trợ; chúng không thay thế kiểm tra label quality và split.

### 5.6. Adapters và parameter-efficient tuning

Khi backbone pretrained lớn nhưng target data nhỏ, có thể giữ phần lớn weights cố định và thêm adapters hoặc low-rank updates (LoRA). Cách này giảm số tham số trainable, có thể hạn chế overfitting và giúp lưu nhiều task-specific variants. Nhưng adapters vẫn cần tuning và có thể thiếu capacity nếu domain gap lớn.

## 6. So sánh trực tiếp ba hướng

| Tiêu chí | Tăng dữ liệu | Tiền huấn luyện | Thay đổi kiến trúc |
| --- | --- | --- | --- |
| Can thiệp | Input/target distribution | Initialization/representation | Hypothesis class/inductive bias |
| Nguồn kiến thức | Giả định biến đổi hợp lệ | Source data/tasks | Cấu trúc dữ liệu và domain knowledge |
| Cần dữ liệu ngoài? | Không nhất thiết | Thường có source corpus/checkpoint | Không nhất thiết |
| Lợi ích chính | Robustness với biến thiên quan sát | Giảm nhu cầu labels target | Học hiệu quả nhờ cấu trúc/capacity phù hợp |
| Rủi ro chính | Label corruption/augmentation gap | Domain gap/negative transfer/leakage | Underfitting hoặc bias sai |
| Chi phí | Tăng training compute hoặc storage | Chi phí pretraining/fine-tuning | Search/engineering; inference có thể đổi |
| Khi hữu ích | Target variation biết trước | Có source data/representation liên quan | Có prior cấu trúc rõ hoặc model quá lớn/không phù hợp |
| Đánh giá | Augmentation ablation | Frozen/partial/full fine-tuning | Capacity/split-point/architecture ablation |

### 6.1. Khác biệt về giả định

- Augmentation giả định ta biết những biến đổi nào không làm đổi nhãn hoặc biết cách biến đổi nhãn.
- Pretraining giả định source data chứa feature/quy luật có thể chuyển sang target.
- Architecture changes giả định cấu trúc được mã hóa trong mạng phù hợp với target task.

Nếu giả định sai, mỗi phương pháp đều có thể làm kết quả xấu đi.

### 6.2. Khác biệt về lợi ích khi số labels tăng

Augmentation có thể cải thiện robustness ở nhiều label budgets nhưng hiệu quả phụ thuộc biến đổi. Pretraining thường có lợi rõ khi labels rất ít; khi target data tăng, khoảng cách so với training from scratch có thể thu hẹp. Kiến trúc phù hợp có thể cải thiện sample efficiency trên toàn bộ label budgets, nhưng capacity quá nhỏ sẽ tạo trần performance.

Đây là xu hướng có thể kiểm tra, không phải quy luật bảo đảm cho mọi dataset.

## 7. Kết hợp ba hướng

### 7.1. Augmentation + pretraining

Dùng augmentation hợp lệ trong giai đoạn fine-tuning để giảm overfitting trên target labels. Cần phân biệt augmentation đã dùng trong source pretraining, augmentation dùng trong target fine-tuning và augmentation dùng ở validation/test (thường chỉ khi đánh giá test-time augmentation có chủ đích).

Không nên áp dụng cùng cường độ cho mọi giai đoạn. Fine-tuning với labels ít có thể cần augmentation nhẹ hơn hoặc khác với pretraining.

### 7.2. Pretraining + kiến trúc gọn

Có thể dùng pretrained backbone rồi thay head lớn bằng head nhỏ; hoặc dùng adapters/LoRA để cập nhật ít tham số. Đây là cách kết hợp representation đã học với số tham số target trainable thấp.

### 7.3. Augmentation + kiến trúc có inductive bias

CNN kết hợp crop/flip/color jitter có thể phù hợp với ảnh tự nhiên. TCN kết hợp jitter/scaling hợp lý có thể phù hợp một số chuỗi sensor. Tuy nhiên, augmentation cần bảo toàn quan hệ mà kiến trúc được thiết kế để học.

### 7.4. Không mặc định càng nhiều càng tốt

Kết hợp nhiều biện pháp có thể tăng chi phí và làm khó xác định nguyên nhân cải thiện. Một pipeline có augmentation quá mạnh, pretraining lệch domain và model quá nhỏ có thể kém hơn một baseline đơn giản. Thực hiện ablation từng thành phần trước khi thêm tất cả.

## 8. Chọn biện pháp theo tình huống

| Quan sát | Biện pháp nên thử trước | Điều cần xác minh |
| --- | --- | --- |
| Ít ảnh, nhưng biến thiên ánh sáng/góc chụp rõ | Augmentation bảo toàn nhãn | Các biến đổi có phản ánh deployment không? |
| Ít labels nhưng có nhiều dữ liệu chưa gán nhãn cùng domain | Self-supervised pretraining | Pretext representation có giúp target task không? |
| Ít labels và có checkpoint source liên quan | Linear probe rồi fine-tune | Domain gap và negative transfer |
| Model quá lớn so với dữ liệu và latency budget | Giảm capacity/adapters | Có underfit hoặc mất chi tiết không? |
| Dữ liệu có cấu trúc thời gian/đồ thị rõ | Temporal model/GNN phù hợp | Split có bảo toàn causal/entity boundaries? |
| Batch rất nhỏ | GroupNorm/LayerNorm hoặc freeze BatchNorm | Statistics có ổn định trên validation không? |
| Augmentation làm metric giảm | Giảm cường độ/loại biến đổi | Có biến đổi làm đổi nhãn không? |
| Pretraining kém random baseline | Thử nguồn khác hoặc partial tuning | Source-target mismatch nằm ở đâu? |

### 8.1. Quy trình quyết định

1. Thiết lập baseline đơn giản trên target train/validation.
2. Kiểm tra chất lượng nhãn, split và distribution shift.
3. Nếu biến thiên quan sát là nguyên nhân rõ, thử augmentation nhỏ và có kiểm soát.
4. Nếu có source data/checkpoint liên quan, đo linear probe trước rồi thử fine-tuning.
5. Nếu kiến trúc chưa phù hợp hoặc capacity quá lớn, thử inductive bias/capacity khác.
6. Chạy ablation kết hợp để đo tương tác giữa các biện pháp.
7. Chọn theo target validation performance, uncertainty, compute và deployment constraints.

## 9. Ví dụ theo modality

### 9.1. Ảnh

**Augmentation:** crop, resize, flip, color jitter, blur, MixUp/CutMix khi label semantics cho phép.

**Pretraining:** supervised ImageNet/domain-specific checkpoint hoặc self-supervised image encoder.

**Architecture:** CNN, lightweight CNN, ViT pretrained, multi-scale features hoặc head gọn.

Kiểm tra lớp hiếm, kích thước vật thể, orientation, color cues và ảnh từ camera/site mới.

### 9.2. Âm thanh

**Augmentation:** gain, background noise, time shift, time/frequency masking, reverb trong giới hạn phù hợp.

**Pretraining:** audio self-supervised encoder, speech/audio event checkpoint hoặc dữ liệu cùng môi trường.

**Architecture:** 1D CNN, spectrogram CNN, audio Transformer hoặc temporal pooling.

Kiểm tra sample rate, microphone, speaker leakage, pitch và event duration.

### 9.3. Văn bản

**Augmentation:** token/span dropout, paraphrase có kiểm soát, back-translation nếu semantics ổn định.

**Pretraining:** language model đa dụng hoặc domain-specific language model.

**Architecture:** Transformer encoder, compact model, adapter/LoRA, pooling/head phù hợp.

Kiểm tra phủ định, số liệu, thực thể, ngôn ngữ, tokenizer coverage và label definitions.

### 9.4. Chuỗi thời gian

**Augmentation:** jitter, scaling, magnitude warping hoặc window crop nếu giữ cấu trúc cần dự báo.

**Pretraining:** masked time-series modeling, forecasting pretraining hoặc dữ liệu từ sensor cùng loại.

**Architecture:** TCN, RNN, temporal Transformer hoặc state-space model.

Không dùng future information trong augmentation hoặc normalization; chia theo thời gian và entity trước khi tạo overlapping windows.

### 9.5. Đồ thị

**Augmentation:** node/edge dropout, subgraph sampling, feature masking khi không phá semantics.

**Pretraining:** masked node/edge prediction, contrastive graph learning hoặc checkpoint trên graph domain gần.

**Architecture:** GCN, GraphSAGE, GAT hoặc graph Transformer.

Kiểm tra graph split, node identity leakage, temporal edges và relation types.

## 10. PyTorch: augmentation cho ảnh

### 10.1. Train transform và validation transform

Ví dụ dùng torchvision transforms. Chỉ áp dụng random augmentation trên training set; validation/test dùng preprocessing xác định để kết quả so sánh ổn định.

```python
from torchvision import transforms


train_transform = transforms.Compose([
    transforms.RandomResizedCrop(
        224, scale=(0.75, 1.0), ratio=(0.9, 1.1)
    ),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.ColorJitter(
        brightness=0.15, contrast=0.15, saturation=0.1, hue=0.02
    ),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=(0.485, 0.456, 0.406),
        std=(0.229, 0.224, 0.225),
    ),
])

eval_transform = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=(0.485, 0.456, 0.406),
        std=(0.229, 0.224, 0.225),
    ),
])
```

Horizontal flip chỉ hợp lệ nếu hướng trái/phải không mang thông tin nhãn. Mean/std trong ví dụ là normalization thường dùng với một số pretrained image models; cần dùng đúng preprocessing mà checkpoint yêu cầu.

### 10.2. MixUp batch

```python
import torch


def mixup_batch(images, labels, alpha=0.2):
    if alpha <= 0:
        raise ValueError("alpha phải dương")
    beta = torch.distributions.Beta(alpha, alpha)
    lam = beta.sample().to(device=images.device, dtype=images.dtype)
    permutation = torch.randperm(images.shape[0], device=images.device)

    mixed_images = (
        lam * images + (1.0 - lam) * images[permutation]
    )
    labels_a = labels
    labels_b = labels[permutation]
    return mixed_images, labels_a, labels_b, lam


def mixup_loss(logits, labels_a, labels_b, lam):
    import torch.nn.functional as F
    return (
        lam * F.cross_entropy(logits, labels_a)
        + (1.0 - lam) * F.cross_entropy(logits, labels_b)
    )
```

MixUp ở đây minh họa cho multiclass classification với class-index labels. Với multilabel, regression, detection hoặc segmentation, cần định nghĩa target/loss mixing phù hợp task.

## 11. PyTorch: dùng pretrained model và fine-tuning

### 11.1. Linear probe

Ví dụ dùng ResNet-18 pretrained từ torchvision. Tên weights và preprocessing cần khớp phiên bản torchvision/checkpoint đang dùng.

```python
import torch
import torch.nn as nn
from torchvision.models import resnet18, ResNet18_Weights


num_classes = 5
weights = ResNet18_Weights.DEFAULT
model = resnet18(weights=weights)
input_features = model.fc.in_features
model.fc = nn.Linear(input_features, num_classes)

# Freeze pretrained feature extractor.
for parameter in model.parameters():
    parameter.requires_grad_(False)
for parameter in model.fc.parameters():
    parameter.requires_grad_(True)

optimizer = torch.optim.AdamW(
    model.fc.parameters(), lr=1e-3, weight_decay=1e-4
)
```

Linear probing kiểm tra representation pretrained có tách target classes được không. Trong ví dụ, **model.fc** là linear head; nếu muốn dùng MLP head, kết quả không còn là linear probe thuần túy.

### 11.2. Partial fine-tuning

```python
# Unfreeze the last residual stage and the task head.
for parameter in model.layer4.parameters():
    parameter.requires_grad_(True)

optimizer = torch.optim.AdamW([
    {"params": model.layer4.parameters(), "lr": 1e-5},
    {"params": model.fc.parameters(), "lr": 5e-4},
], weight_decay=1e-4)
```

Learning rate nhỏ cho pretrained backbone giúp hạn chế phá vỡ feature đã học; head mới có thể cần learning rate lớn hơn. Đây là điểm bắt đầu để tune, không phải giá trị tối ưu phổ quát.

### 11.3. Full fine-tuning

```python
for parameter in model.parameters():
    parameter.requires_grad_(True)

optimizer = torch.optim.AdamW([
    {"params": model.layer1.parameters(), "lr": 1e-5},
    {"params": model.layer2.parameters(), "lr": 1e-5},
    {"params": model.layer3.parameters(), "lr": 2e-5},
    {"params": model.layer4.parameters(), "lr": 2e-5},
    {"params": model.fc.parameters(), "lr": 5e-4},
], weight_decay=1e-4)
```

Trong thực nghiệm, so sánh linear probe, partial và full fine-tuning với cùng target splits và label budgets. Có thể freeze/unfreeze theo schedule và kiểm tra BatchNorm statistics khi batch nhỏ.

## 12. PyTorch: một kiến trúc gọn cho dữ liệu ít

Ví dụ dưới đây minh họa CNN nhỏ có GroupNorm và global average pooling. GroupNorm không phụ thuộc running batch statistics như BatchNorm; đây có thể là lựa chọn đáng thử khi batch nhỏ. Kiến trúc gọn giảm capacity nhưng có thể underfit nếu task cần feature phức tạp.

```python
import torch
import torch.nn as nn


class ConvBlock(nn.Module):
    def __init__(self, in_channels, out_channels, stride=1):
        super().__init__()
        self.block = nn.Sequential(
            nn.Conv2d(
                in_channels, out_channels,
                kernel_size=3, stride=stride, padding=1, bias=False
            ),
            nn.GroupNorm(num_groups=8, num_channels=out_channels),
            nn.GELU(),
        )

    def forward(self, x):
        return self.block(x)


class SmallImageClassifier(nn.Module):
    def __init__(self, num_classes):
        super().__init__()
        self.features = nn.Sequential(
            ConvBlock(3, 32, stride=2),
            ConvBlock(32, 64, stride=2),
            ConvBlock(64, 96, stride=2),
            ConvBlock(96, 128, stride=2),
            nn.AdaptiveAvgPool2d(1),
        )
        self.classifier = nn.Linear(128, num_classes)

    def forward(self, images):
        features = self.features(images).flatten(1)
        return self.classifier(features)


small_model = SmallImageClassifier(num_classes=5)
trainable_parameters = sum(
    p.numel() for p in small_model.parameters() if p.requires_grad
)
print("trainable parameters:", trainable_parameters)
```

Số parameters chỉ là một phần của capacity. Receptive field, depth, feature resolution, augmentation, optimizer và dữ liệu đều ảnh hưởng đến hiệu quả. Cần so sánh với một kiến trúc lớn hơn và pretrained baseline thay vì mặc định mô hình nhỏ sẽ tốt hơn.

## 13. Thiết kế thí nghiệm công bằng

### 13.1. Baseline và ablation

Một bảng ablation cơ bản:

| Thí nghiệm | Augmentation | Pretraining | Architecture |
| --- | --- | --- | --- |
| A — Baseline | Nhẹ/chuẩn | Random init | Model cơ sở |
| B — Aug only | Mạnh hơn nhưng hợp lệ | Random init | Model cơ sở |
| C — Pretrain only | Chuẩn | Pretrained | Model cơ sở |
| D — Architecture only | Chuẩn | Random init | Kiến trúc thay đổi |
| E — Aug + pretrain | Hợp lệ | Pretrained | Model cơ sở |
| F — Pretrain + architecture | Chuẩn | Pretrained | Kiến trúc thay đổi |
| G — Combined | Hợp lệ | Pretrained | Kiến trúc thay đổi |

Đây là ma trận tham khảo. Không nhất thiết chạy mọi tổ hợp nếu compute hạn chế; ưu tiên thí nghiệm phân biệt được các giả thuyết chính.

### 13.2. Label budgets

Đánh giá ở nhiều lượng target labels, chẳng hạn 1%, 5%, 10%, 25% và 100%, hoặc các mức phù hợp với dữ liệu. Lấy subset có phân tầng theo class/entity khi phù hợp; lặp nhiều cách lấy subset để kết luận không phụ thuộc một split may mắn.

### 13.3. Giữ protocol cố định

- Cùng train/validation/test splits.
- Cùng label budgets và preprocessing.
- Cùng optimizer/tuning budget hợp lý.
- Cùng số seeds hoặc số lần lặp.
- Cùng quy tắc chọn checkpoint.
- Test set chỉ dùng báo cáo cuối, không tune augmentation, prompt hay architecture.

### 13.4. Tính cả chi phí

Ghi số parameters tổng và trainable; GPU/CPU hours cho pretraining và fine-tuning; training throughput và peak memory; inference latency và storage; chi phí tạo/lưu augmentation; nguồn checkpoint, dữ liệu pretraining và license.

Một mô hình đạt thêm một ít điểm nhưng cần pretraining rất tốn kém có thể không phù hợp với ràng buộc triển khai.

### 13.5. Metric và uncertainty

Classification có thể báo accuracy, macro-F1, AUROC và calibration; detection/segmentation dùng mAP/IoU/Dice; forecasting dùng MAE/RMSE/MASE hoặc metric phù hợp horizon; retrieval dùng Recall@K/mAP; graph tasks dùng metric theo split/domain.

Báo mean và độ bất định qua seeds/splits. Với class imbalance, không chỉ báo accuracy; phân tích per-class và subgroup.

## 14. Lỗi thường gặp và cách khắc phục

### 14.1. Augmentation không bảo toàn nhãn

Biến đổi quá mạnh có thể làm mất đối tượng, thay đổi hướng, phá timestamp hoặc đổi nghĩa câu. Kiểm tra trực quan các augmented samples và đối chiếu nhãn sau biến đổi.

### 14.2. Augmentation không giống deployment

Thêm noise tổng hợp không đại diện cho noise thực có thể không giúp robustness. Ưu tiên thống kê và điều kiện thu thập target thực tế.

### 14.3. Pretraining leakage

Source pretraining corpus có thể chứa target test examples, near-duplicates hoặc benchmark labels. Cần kiểm tra provenance, overlap và chính sách benchmark trước khi kết luận generalization.

### 14.4. Domain gap bị bỏ qua

Checkpoint source có thể không phù hợp target. Chạy linear probe và so random-init baseline; thử domain-specific pretraining hoặc partial tuning nếu có căn cứ.

### 14.5. Fine-tuning quá mạnh với ít labels

Full fine-tuning có thể overfit nhanh. Thử learning rate nhỏ hơn, freeze nhiều tầng hơn, adapters, weight decay và early stopping theo validation.

### 14.6. Model quá nhỏ hoặc quá lớn

Model nhỏ có thể không biểu diễn đủ đặc trưng; model lớn có thể overfit hoặc tốn compute. Dùng learning curves, train-validation gap và ablation capacity để xác định.

### 14.7. So sánh không công bằng

Một phương án có thể được tune nhiều hơn hoặc dùng compute/pretraining data lớn hơn. Báo rõ budget và so sánh trong các điều kiện tương đương; có thể báo thêm kết quả theo compute budget thực tế.

### 14.8. Leakage do tạo cửa sổ hoặc augmentation trước khi split

Với chuỗi thời gian, tạo overlapping windows trước khi chia train/test có thể đặt những đoạn gần như trùng nhau vào cả hai split. Hãy split theo thời gian/entity trước, sau đó mới tạo windows. Với ảnh/audio/video, deduplicate và group split trước khi augmentation.

## 15. Ví dụ lựa chọn trong một bài toán

Giả sử cần phân loại lỗi bề mặt kim loại nhưng chỉ có 600 ảnh gán nhãn từ một dây chuyền.

**Bước 1 — Baseline:** dùng train/validation/test split theo thời gian hoặc batch sản xuất; đo per-class macro-F1 và confusion matrix.

**Bước 2 — Augmentation:** thử crop/resize, brightness/contrast nhẹ và noise phù hợp camera. Không flip nếu hướng vết nứt hoặc vị trí lỗi có ý nghĩa.

**Bước 3 — Pretraining:** so random initialization, backbone pretrained tổng quát và checkpoint ảnh công nghiệp nếu có. Đo linear probe trước rồi partial/full fine-tuning.

**Bước 4 — Architecture:** so backbone cơ sở với CNN gọn/multi-scale head; giữ độ phân giải đủ để không mất vết lỗi nhỏ.

**Bước 5 — Ablation:** so augmentation-only, pretraining-only, architecture-only và tổ hợp tốt nhất trên cùng label budgets.

**Bước 6 — Kiểm tra deployment:** đánh giá trên batch sản xuất hoặc camera chưa thấy, báo false negatives theo từng loại lỗi và inference latency.

Trong ví dụ này, pretraining có thể giúp vì feature ảnh nền tảng hữu ích; augmentation có thể giúp camera/ánh sáng thay đổi; kiến trúc multi-scale có thể cần thiết để giữ lỗi nhỏ. Kết quả thực nghiệm quyết định mức đóng góp của từng hướng.

## 16. Bài tập tự kiểm tra

Các con số dưới đây là tình huống luyện tập, không phải benchmark.

### Bài 1 — Chọn augmentation

Một tác vụ phân loại biển báo giao thông có nhãn phụ thuộc hướng và chữ trên biển. Vì sao horizontal flip có thể gây hại? Đề xuất hai augmentation khác.

### Bài 2 — Invariance và equivariance

Trong object detection, ảnh được dịch sang phải. Bounding boxes nên được xử lý như thế nào? Đây là invariance hay equivariance?

### Bài 3 — Pretraining

Một encoder pretrained trên ảnh tự nhiên có source accuracy cao nhưng linear-probe target accuracy thấp. Nêu hai giả thuyết và hai bước kiểm tra.

### Bài 4 — Freeze hay fine-tune

Target chỉ có 50 labels nhưng có checkpoint cùng domain. Nên thử chiến lược nào trước? Vì sao vẫn cần so sánh với full fine-tuning?

### Bài 5 — Architecture

Một model lớn overfit trên 200 ảnh, còn model nhỏ có train và validation scores đều thấp. Giải thích hai trường hợp và đề xuất hướng tiếp theo.

### Bài 6 — Kết hợp biện pháp

Vì sao cần chạy augmentation-only và pretraining-only trước khi đánh giá augmentation + pretraining?

### Bài 7 — Leakage

Một chuỗi thời gian được chia thành cửa sổ chồng lấn, sau đó random split theo cửa sổ. Vì sao validation có thể lạc quan? Nên split theo đơn vị nào?

### Bài 8 — So sánh công bằng

Phương án A dùng random initialization và 2 GPU-hours; phương án B dùng checkpoint pretrained tốn 500 GPU-hours nhưng fine-tuning 1 GPU-hour. Cần báo những gì để so sánh hữu ích?

### Đáp án và hướng tự đối chiếu

**Bài 1.** Flip có thể đảo chữ và hướng, làm thay đổi class semantics. Có thể thử brightness/contrast nhẹ, crop/resize bảo toàn toàn bộ biển, blur/noise phù hợp camera hoặc perspective transform có kiểm soát.

**Bài 2.** Bounding boxes phải dịch theo cùng phép biến đổi ảnh. Đây là equivariance: output thay đổi theo quy tắc tương ứng với input.

**Bài 3.** Có thể có domain gap hoặc source representation học feature không phù hợp target semantics; cũng có thể preprocessing/normalization sai. Kiểm tra checkpoint preprocessing và label mapping; thử domain-specific features, target linear probe nhiều layers hoặc partial fine-tuning.

**Bài 4.** Bắt đầu với linear probe hoặc freeze backbone và train head; sau đó thử unfreeze một số tầng cuối với learning rate nhỏ. Full fine-tuning cần được so sánh vì domain gap có thể đòi hỏi điều chỉnh sâu hơn, dù 50 labels làm nguy cơ overfit cao.

**Bài 5.** Model lớn có train score cao nhưng validation thấp là dấu hiệu overfitting; model nhỏ có cả hai score thấp là dấu hiệu underfitting hoặc optimization chưa đủ. Thử regularization/augmentation hoặc pretrained initialization cho model lớn; tăng capacity hoặc chọn inductive bias tốt hơn cho model nhỏ.

**Bài 6.** Hai biện pháp có thể tương tác. Nếu chỉ chạy kết hợp, không biết lợi ích đến từ augmentation, pretraining hay synergy; cũng không phát hiện một thành phần làm giảm hiệu quả.

**Bài 7.** Các cửa sổ lân cận chia sẻ phần lớn observations nên train và validation gần như trùng dữ liệu. Split theo chronological blocks, series/entity hoặc recording trước khi tạo windows.

**Bài 8.** Báo tổng pretraining compute, nguồn/dữ liệu/license, fine-tuning compute, target label budget, inference cost, metric và uncertainty. Có thể trình bày cả hiệu quả theo target compute và tổng lifecycle compute; không chỉ so một con số GPU-hours fine-tuning.

## 17. Checklist lựa chọn và đánh giá

### Xác định vấn đề

- [ ] Xác định thiếu observations, thiếu labels, thiếu representation hay inductive bias chưa phù hợp.
- [ ] Định nghĩa target distribution và deployment conditions.
- [ ] Kiểm tra chất lượng nhãn, duplicate, group và temporal leakage.

### Tăng dữ liệu

- [ ] Mỗi augmentation có giả định label-preserving/equivariant rõ.
- [ ] Kiểm tra sample sau biến đổi và điều chỉnh target nếu cần.
- [ ] Chỉ augment training data; validation/test preprocessing ổn định.
- [ ] So augmentation types/intensity bằng ablation.

### Tiền huấn luyện

- [ ] Ghi source dataset, objective, checkpoint và preprocessing.
- [ ] Kiểm tra domain gap, provenance, license và overlap với evaluation data.
- [ ] So linear probe, partial fine-tuning và full fine-tuning.
- [ ] Dùng learning rates phù hợp cho backbone và head.

### Kiến trúc

- [ ] Chọn inductive bias phù hợp modality/task.
- [ ] So sánh capacity để phát hiện underfitting/overfitting.
- [ ] Kiểm tra normalization với batch size và domain shift.
- [ ] Cân nhắc adapters/LoRA khi cần giảm trainable parameters.

### Thí nghiệm và quyết định

- [ ] Có baseline và ablation từng biện pháp.
- [ ] So sánh ở nhiều target label budgets và seeds.
- [ ] Giữ split, tuning budget và checkpoint selection công bằng.
- [ ] Báo per-class/subgroup metrics và uncertainty.
- [ ] Báo training/pretraining/inference compute và storage.
- [ ] Chọn phương án theo validation và deployment constraints, không theo test.

**Ghi nhớ:** Data augmentation đưa vào giả định về những biến đổi hợp lệ của input/label; pretraining chuyển kiến thức biểu diễn từ source data/tasks; architecture changes đưa inductive bias và điều chỉnh capacity. Augmentation có thể tạo robustness nhưng dễ làm hỏng semantics; pretraining giảm nhu cầu labels nhưng có domain gap và nguy cơ leakage; kiến trúc phù hợp tăng sample efficiency nhưng có thể underfit nếu quá nhỏ hoặc bias sai. Hãy đo từng thành phần riêng, thử các tổ hợp có lý do, giữ target label budgets và evaluation splits cố định, rồi so sánh cả chất lượng, độ bất định và chi phí triển khai.
