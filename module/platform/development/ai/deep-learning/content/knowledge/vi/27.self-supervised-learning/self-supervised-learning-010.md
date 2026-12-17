# Linear probing, fine-tuning và đánh giá khả năng chuyển giao

> **Chương:** Học tự giám sát  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao pretext loss không đủ để kết luận một encoder học được representation hữu ích.
2. Thiết kế linear probe bằng cách đóng băng encoder và chỉ huấn luyện một head tuyến tính.
3. Phân biệt linear probing, k-NN evaluation, partial fine-tuning và full fine-tuning.
4. Chọn protocol downstream có train/validation/test split, label budget và preprocessing không rò rỉ.
5. Đọc kết quả theo nhiều mức dữ liệu gán nhãn, nhiều seed và nhiều domain.
6. Đánh giá transferability theo task, domain, modality, thời gian và mức độ thay đổi phân phối.
7. Phân tích trade-off giữa chất lượng, compute, latency, memory và nguy cơ catastrophic forgetting.
8. Cài đặt baseline PyTorch cho feature extraction, linear probe và fine-tuning.
9. Báo cáo metric phù hợp với classification, regression, ASR, forecasting và graph learning.
10. Thiết kế ablation để xác định lợi ích đến từ pretrained encoder, dữ liệu, augmentation hay quy trình fine-tuning.

## 1. Vì sao phải đánh giá representation sau pretraining?

Self-supervised learning (SSL) tạo tín hiệu huấn luyện từ dữ liệu chưa gán nhãn bằng cách dự đoán phần bị che, phân biệt các view, dự đoán latent tương lai hoặc khôi phục cấu trúc. Encoder học được một hàm biểu diễn:

\[
z=f_\theta(x).
\]

Trong pretraining, mô hình tối ưu một pretext objective:

\[
\mathcal L_{\mathrm{pretext}}(\theta,\phi),
\]

trong đó \(\theta\) là tham số encoder và \(\phi\) là tham số decoder, projector hoặc prediction head.

Nhưng downstream task thường có target khác với pretext target. Ví dụ:
- Encoder ảnh được pretrain bằng masked patch prediction, sau đó dùng phân loại lỗi sản phẩm.
- Encoder âm thanh được pretrain bằng contrastive latent prediction, sau đó dùng nhận dạng tiếng nói.
- Encoder văn bản được pretrain bằng masked language modeling, sau đó dùng phân loại ý định.
- Encoder chuỗi thời gian được pretrain bằng masked reconstruction, sau đó dùng dự báo hoặc phát hiện bất thường.
- Encoder đồ thị được pretrain bằng node/edge prediction, sau đó dùng node classification hoặc link prediction.

Pretext loss giảm không đảm bảo downstream performance tăng. Mô hình có thể học shortcut, ghi nhớ artifact của augmentation, hoặc giữ thông tin không liên quan đến tác vụ cần triển khai.

Do đó, cần đánh giá representation bằng các bài kiểm tra downstream có kiểm soát. Hai protocol nền tảng là **linear probing** và **fine-tuning**.

## 2. Khung đánh giá transferability

Transferability là khả năng sử dụng kiến thức đã học từ dữ liệu hoặc tác vụ nguồn để cải thiện hiệu quả trên một tác vụ, tập dữ liệu hoặc miền đích.

Gọi:
- \(D_s\): dữ liệu nguồn dùng pretraining.
- \(D_t\): dữ liệu đích có nhãn.
- \(f_{\theta}\): encoder đã pretrain.
- \(g_{\phi}\): head downstream.
- \(M\): metric downstream.

Quy trình khái quát:

\[
D_s \xrightarrow{\mathrm{SSL}} f_\theta
\]

\[
D_t \xrightarrow{f_\theta} Z_t
\xrightarrow{\mathrm{probe/adaptation}} \hat y_t
\xrightarrow{\mathrm{evaluation}} M.
\]

Cần phân biệt ba câu hỏi:

1. **Representation quality:** thông tin downstream có sẵn trong embedding ở mức nào?
2. **Adaptability:** encoder có thể điều chỉnh để giải task đích tốt đến đâu?
3. **Generalization:** kết quả có giữ được trên mẫu, người dùng, nguồn hoặc thời điểm chưa thấy không?

Linear probe chủ yếu kiểm tra câu hỏi thứ nhất theo một giả định tuyến tính. Fine-tuning kiểm tra khả năng thích nghi của cả encoder và head. Không protocol đơn lẻ nào trả lời đầy đủ cả ba câu hỏi.

### 2.1. Transfer không chỉ là đổi dataset

Một thử nghiệm transfer có thể thay đổi:
- Task nhưng giữ domain gần giống.
- Domain nhưng giữ task.
- Cả task và domain.
- Tỷ lệ nhãn có sẵn.
- Thời điểm hoặc nguồn dữ liệu.
- Cấu trúc input, ví dụ độ phân giải ảnh, sample rate audio hoặc schema graph.

Phải ghi rõ thay đổi nào đang được kiểm tra. Kết quả transfer từ ảnh tự nhiên sang ảnh sản phẩm khác với transfer từ ảnh tự nhiên sang ảnh y tế.

### 2.2. Baseline train from scratch

Muốn biết pretraining có giúp ích hay không, cần so với mô hình cùng kiến trúc được khởi tạo ngẫu nhiên và train trên dữ liệu đích.

So sánh tối thiểu:
- Pretrained encoder + linear probe.
- Pretrained encoder + fine-tuning.
- Encoder cùng kiến trúc train from scratch.
- Baseline đơn giản phù hợp dữ liệu, nếu có.

Nếu chỉ báo pretrained fine-tuning mà không có scratch baseline, chưa thể định lượng lợi ích thực sự của pretraining.

## 3. Linear probing là gì?

Linear probing đóng băng encoder đã pretrain và chỉ huấn luyện một head tuyến tính trên embedding.

Với embedding:

\[
z=f_\theta(x)\in\mathbb R^d,
\]

linear classifier có dạng:

\[
\hat y=Wz+b,
\]

trong đó \(W\) và \(b\) là tham số duy nhất được tối ưu ở downstream.

Với phân loại nhiều lớp, xác suất dự đoán thường là:

\[
p(y\mid x)=\operatorname{softmax}(Wf_\theta(x)+b).
\]

Loss cross-entropy:

\[
\mathcal L_{\mathrm{probe}}
=-\frac{1}{N}\sum_{i=1}^{N}
\log p(y_i\mid x_i).
\]

Encoder không nhận gradient và không thay đổi trọng số.

### 3.1. Linear probe đo điều gì?

Linear probe kiểm tra liệu các lớp hoặc giá trị downstream có thể được tách bằng một ranh giới tuyến tính trong embedding space hay không.

Nếu linear probe tốt:
- Thông tin cần cho task có thể đã được mã hóa trong embedding.
- Một head đơn giản có thể khai thác thông tin đó.
- Representation có thể hữu ích khi downstream labels ít hoặc compute thích nghi hạn chế.

Nếu linear probe kém:
- Thông tin cần thiết có thể chưa được mã hóa.
- Thông tin có thể tồn tại nhưng nằm trong cấu trúc phi tuyến.
- Preprocessing hoặc pooling có thể không phù hợp.
- Domain đích có thể khác xa pretraining domain.

Linear probe không chứng minh representation chứa mọi thông tin cần thiết, cũng không đo hết tiềm năng sau fine-tuning.

### 3.2. Vì sao head phải tuyến tính?

Nếu dùng MLP nhiều tầng, head có thể tự học một phép biến đổi phi tuyến mạnh. Khi đó kết quả không còn là phép đo tuyến tính thuần túy về embedding.

Một linear probe chuẩn thường chỉ gồm:
- Một lớp Linear cho classification/regression.
- Không có hidden layer phi tuyến.
- Encoder đóng băng.
- Hyperparameter của head chọn trên validation.

Có thể dùng logistic regression với regularization. Với regression, dùng linear regression hoặc ridge regression.

### 3.3. Freeze encoder thật sự

Đóng băng cần bao gồm:
- Không cập nhật parameter gradient.
- Không cập nhật BatchNorm running statistics.
- Không dùng Dropout ở chế độ training trong lúc trích feature cố định.
- Không vô tình gọi optimizer.step trên encoder.

Trong PyTorch, thường dùng cả:

~~~python
encoder.eval()
for parameter in encoder.parameters():
    parameter.requires_grad = False

with torch.no_grad():
    features = encoder(inputs)
~~~

Chỉ đặt requires_grad=False mà để encoder.train() có thể vẫn cập nhật running statistics của BatchNorm hoặc kích hoạt Dropout. Điều này làm embedding thay đổi giữa các batch, khiến phép đo không còn là frozen-feature probe thuần túy.

## 4. Quy trình linear probing

Một protocol có thể thực hiện theo các bước:

1. Nạp checkpoint pretrained.
2. Xác định điểm lấy representation: output encoder, pooled token, CLS token, global average pooling hoặc graph readout.
3. Đóng băng encoder và đặt ở eval mode.
4. Fit preprocessing downstream chỉ trên train split.
5. Trích embedding train/validation/test.
6. Huấn luyện linear head trên embedding train.
7. Chọn regularization, learning rate và checkpoint theo validation.
8. Đánh giá test đúng một lần theo protocol đã khóa.
9. Báo metric, label budget, seed và chi phí.

### 4.1. Chọn embedding nào?

Tùy kiến trúc:
- CNN: global average pooled feature hoặc feature map đã pooling.
- Vision Transformer: CLS token hoặc pooled patch tokens.
- Transformer văn bản: CLS, mean pooling token hợp lệ hoặc task-specific pooling.
- Audio encoder: mean pooling frame embeddings, pooled latent hoặc representation theo chunk.
- Time-series encoder: pooled temporal tokens hoặc representation ở forecast origin.
- GNN: node embedding hoặc graph-level readout.

Phải ghi rõ vị trí trích feature. Thay đổi pooling có thể làm kết quả linear probe khác đáng kể.

### 4.2. Mean pooling và CLS token

Mean pooling thường lấy trung bình các token hợp lệ:

\[
z=\frac{1}{T}\sum_{t=1}^{T}h_t.
\]

CLS pooling dùng hidden state của token đặc biệt được thiết kế để tổng hợp thông tin. Không mặc định một cách luôn tốt hơn. Cần thử trên validation, đặc biệt với sequence length thay đổi hoặc padding.

### 4.3. Normalize embedding

Có thể chuẩn hóa L2:

\[
\bar z=\frac{z}{\|z\|_2+\epsilon}.
\]

Điều này hữu ích khi embedding magnitude không ổn định hoặc khi dùng cosine geometry. Tuy nhiên, chuẩn hóa có thể loại bỏ thông tin về norm nếu norm mang ý nghĩa. Hãy xem đây là một lựa chọn preprocessing cần ablation.

Standardization theo từng chiều cũng có thể hữu ích, nhưng mean/std phải được fit trên embedding train và áp dụng nguyên trạng cho validation/test.

## 5. Linear probe và k-NN evaluation

k-NN evaluation là một phép kiểm tra bổ sung:
1. Trích embedding của các mẫu train.
2. Lưu embedding và nhãn train.
3. Với mẫu test, tìm k embedding gần nhất.
4. Dự đoán bằng voting hoặc weighted voting.

k-NN không cần huấn luyện classifier phức tạp. Nó kiểm tra local neighborhood structure của representation.

| Tiêu chí | Linear probe | k-NN |
|---|---|---|
| Tham số downstream | Một head tuyến tính | Không cần head học tham số |
| Giả định | Ranh giới tuyến tính đủ tốt | Mẫu cùng lớp gần nhau trong metric space |
| Hyperparameter | Regularization, optimizer | k, distance, weighting |
| Nhạy với scale | Có | Rất nhạy với distance và normalization |
| Câu hỏi chính | Tính tuyến tính của thông tin | Cấu trúc lân cận embedding |

Nếu k-NN tốt nhưng linear probe kém, lớp có thể tạo thành cụm phi tuyến. Nếu linear probe tốt nhưng k-NN kém, ranh giới tuyến tính có thể tách lớp dù local neighborhoods chưa sạch.

Không dùng k-NN như thay thế cho fine-tuning; nó chỉ là một phép đo khác.

## 6. Giới hạn của linear probing

Linear probe là protocol dễ tái lập, nhưng có những giới hạn:

- Chỉ đánh giá thông tin có thể khai thác tuyến tính.
- Không cho encoder thích nghi với domain đích.
- Kết quả phụ thuộc pooling và preprocessing.
- Có thể thiên vị representation phù hợp với linear separation.
- Có thể đánh giá thấp encoder cần adaptation nhỏ để trở nên hữu ích.
- Có thể cho kết quả cao nhờ shortcut trong embedding mà không phản ánh robustness.

Vì vậy, nên báo linear probe như một góc nhìn về representation, không gọi nó là thước đo tuyệt đối cho mọi transfer capability.

## 7. Fine-tuning là gì?

Fine-tuning cho phép cập nhật một phần hoặc toàn bộ encoder bằng dữ liệu có nhãn downstream.

\[
z=f_{\theta'}(x),\qquad
\hat y=g_\phi(z).
\]

Tham số \(\theta'\) được điều chỉnh từ checkpoint pretrained \(\theta_0\):

\[
\theta' \leftarrow \operatorname{Optimize}
(\theta_0,\phi;\mathcal L_{\mathrm{downstream}}).
\]

Khác với linear probe, gradient downstream có thể thay đổi representation. Encoder học cách nhấn mạnh thông tin phù hợp hơn với task đích.

### 7.1. Full fine-tuning

Cập nhật toàn bộ encoder và prediction head. Ưu điểm:
- Linh hoạt thích nghi domain/task.
- Có thể cải thiện mạnh khi có đủ nhãn.
- Các tầng có thể phối hợp thay đổi representation.

Hạn chế:
- Tốn memory và compute.
- Dễ overfit khi ít nhãn.
- Có thể làm mất kiến thức pretrained.
- Nhạy với learning rate và training schedule.

### 7.2. Partial fine-tuning

Chỉ mở khóa một phần encoder, ví dụ:
- Chỉ prediction head.
- Head và tầng cuối.
- Một số block Transformer cuối.
- Backbone trừ các tầng đầu.
- Một số module/adapter được chọn.

Partial fine-tuning giảm số tham số trainable và có thể giữ các đặc trưng tổng quát ở tầng thấp.

### 7.3. Gradual unfreezing

Bắt đầu bằng head-only training, sau đó mở khóa dần các block của encoder. Cách này có thể ổn định khi dataset đích nhỏ, nhưng làm quy trình phức tạp và tăng số quyết định cần validation.

Cần ghi rõ block nào mở khóa ở epoch/step nào.

## 8. So sánh linear probe và fine-tuning

| Tiêu chí | Linear probing | Fine-tuning |
|---|---|---|
| Encoder weights | Đóng băng | Một phần hoặc toàn bộ được cập nhật |
| Downstream head | Tuyến tính | Có thể tuyến tính hoặc phi tuyến |
| Compute | Thấp hơn | Thường cao hơn |
| Nhu cầu nhãn | Có thể hoạt động với ít nhãn | Có thể cần nhiều nhãn hơn để tránh overfit |
| Khả năng thích nghi domain | Hạn chế | Mạnh hơn |
| Đo lường | Tính tuyến tính của representation | Khả năng thích nghi và transfer |
| Rủi ro | Đánh giá thấp representation phi tuyến | Catastrophic forgetting, overfit |
| Tính tái lập | Tương đối đơn giản | Nhạy hyperparameter hơn |

Một kết quả thường gặp là fine-tuning cao hơn linear probe. Điều đó không có nghĩa linear probe vô ích; khoảng cách giữa hai kết quả cho biết mức độ encoder cần điều chỉnh để khai thác task đích.

## 9. Chọn chiến lược fine-tuning

### 9.1. Head-only warm-up

Huấn luyện head trong một số epoch khi encoder vẫn đóng băng. Sau đó mở khóa encoder nếu validation cho thấy cần thích nghi.

Lợi ích:
- Head bắt đầu học decision boundary trên feature hiện có.
- Gradient ban đầu không làm encoder thay đổi quá sớm.
- Có thể ổn định fine-tuning với learning rate nhỏ.

### 9.2. Discriminative learning rates

Dùng learning rate khác nhau cho encoder và head:

\[
\eta_{\mathrm{head}}>\eta_{\mathrm{encoder}}.
\]

Head mới thường cần học nhanh; encoder pretrained thường nên cập nhật chậm để tránh phá representation.

### 9.3. Layer-wise learning-rate decay

Các tầng gần input có thể nhận learning rate thấp hơn tầng cuối. Ví dụ:

\[
\eta_l=\eta_{\mathrm{top}}\gamma^{L-l},
\quad 0<\gamma<1.
\]

Cần thử decay rate trên validation; không có một giá trị phù hợp mọi kiến trúc.

### 9.4. Parameter-efficient fine-tuning

Một số cách chỉ thêm hoặc cập nhật ít tham số:
- Adapters.
- LoRA.
- Prompt/prefix tuning trong kiến trúc hỗ trợ.
- Bias-only tuning.
- Selective layer tuning.

Đây là các chiến lược thích nghi tham số hiệu quả. Cần báo số tham số trainable, memory, latency và khả năng triển khai checkpoint.

### 9.5. Chọn theo quy mô dữ liệu

| Tình huống | Chiến lược đáng thử |
|---|---|
| Rất ít nhãn | Linear probe, head-only, regularized partial tuning |
| Nhãn vừa phải | Mở khóa tầng cuối, discriminative LR |
| Nhiều nhãn cùng domain | Full fine-tuning |
| Nhiều domain nhỏ | Adapter/LoRA hoặc shared encoder + domain heads |
| Domain shift lớn | Full/partial tuning và domain-specific validation |
| Compute hạn chế | Linear probe hoặc parameter-efficient tuning |

Bảng này là điểm bắt đầu, không phải quy tắc cứng. Cần chọn dựa trên validation và deployment constraints.

## 10. Catastrophic forgetting và overfitting

Fine-tuning có thể làm encoder thích nghi quá mức với tập nhãn nhỏ, khiến kiến thức tổng quát từ pretraining bị suy giảm. Hiện tượng này thường được gọi là catastrophic forgetting.

Dấu hiệu:
- Downstream train metric tăng nhưng validation/test giảm.
- Performance trên domain nguồn hoặc task cũ suy giảm.
- Embedding drift mạnh so với checkpoint gốc.
- Một số lớp hoặc domain hiếm bị quên.

Biện pháp:
- Giảm encoder learning rate.
- Weight decay hoặc regularization.
- Early stopping trên validation.
- Mix replay data nếu được phép và phù hợp.
- Freeze một phần backbone.
- Dùng adapter thay đổi ít tham số.
- Multi-task/continual objective nếu cần giữ năng lực cũ.

Không đánh giá forgetting chỉ trên train loss. Cần một tập kiểm tra đại diện cho năng lực cần giữ lại, được tách độc lập.

## 11. BatchNorm, Dropout và trạng thái encoder

Các layer có trạng thái hoặc hành vi phụ thuộc train/eval cần được xử lý có chủ đích.

### 11.1. BatchNorm khi linear probe

Trong frozen linear probe, thường đặt encoder ở eval mode để:
- Không cập nhật running mean/variance.
- Không phụ thuộc thống kê của từng mini-batch.
- Tắt dropout.

Nếu dataset đích có domain shift mạnh, có thể thử cập nhật BatchNorm statistics như một protocol riêng, nhưng không còn là frozen encoder hoàn toàn theo nghĩa nghiêm ngặt. Phải ghi rõ.

### 11.2. BatchNorm khi fine-tuning

Có các lựa chọn:
- Freeze running statistics.
- Cập nhật running statistics.
- Freeze toàn bộ BatchNorm parameters.
- Dùng GroupNorm/LayerNorm nếu kiến trúc cho phép.

Batch size nhỏ có thể làm BatchNorm statistics nhiễu. Chọn policy phù hợp với batch size và domain.

### 11.3. Dropout

Trong training fine-tuning, dropout thường bật. Khi validation/test, đặt model.eval() để tắt dropout. Nếu dùng Monte Carlo dropout để ước lượng uncertainty, phải báo như một protocol riêng.

## 12. Thiết kế downstream split và label budget

Một transfer experiment phải phản ánh đúng tình huống triển khai.

### 12.1. Train/validation/test

- Train: cập nhật linear head hoặc encoder.
- Validation: chọn hyperparameters, checkpoint, threshold.
- Test: đánh giá cuối sau khi protocol đã khóa.

Không dùng test score để chọn learning rate, pooling, layer-unfreezing schedule hoặc label subset.

### 12.2. Split theo thực thể độc lập

Nếu nhiều mẫu thuộc cùng người, recording, sản phẩm, session, thiết bị hoặc graph, random split theo hàng có thể làm leakage. Chọn group split theo đơn vị deployment cần tổng quát hóa.

Ví dụ:
- ASR: split theo speaker/recording.
- Ảnh sản phẩm: split theo product/production batch/camera nếu phù hợp.
- Time series: split theo thời gian và forecast origin.
- Graph: split theo node, edge, graph hoặc thời điểm.
- Văn bản: split theo document/source để tránh near-duplicate.

### 12.3. Label budget

Để đo label efficiency, tạo nhiều mức nhãn:

\[
r\in\{1\%,5\%,10\%,25\%,50\%,100\%\}.
\]

Với mỗi mức:
- Lấy subset train labels theo seed.
- Giữ nguyên validation/test.
- Huấn luyện cùng protocol.
- Lặp nhiều lần lấy subset.
- Báo mean và độ phân tán.

Không lấy một subset duy nhất rồi coi kết quả là ổn định.

### 12.4. Stratified và group-aware sampling

Với classification mất cân bằng, subset nên giữ tỷ lệ lớp hợp lý nếu mục tiêu cho phép. Nhưng nếu deployment có phân phối tự nhiên khác, cần báo rõ cách sampling và prevalence.

Nếu có group structure, sampling cần group-aware để không đưa cùng entity vào train và validation/test.

## 13. Đánh giá khả năng chuyển giao

Transferability nên được đánh giá trên nhiều trục thay vì một benchmark đơn lẻ.

### 13.1. Task transfer

Pretrain và downstream có thể cùng modality nhưng khác task. Ví dụ:
- Image SSL → classification, detection, segmentation.
- Audio SSL → ASR, speaker, event classification.
- Text SSL → classification, retrieval, NER.
- Time-series SSL → forecasting, anomaly detection, classification.
- Graph SSL → node classification, link prediction, graph property prediction.

Nếu encoder chỉ tốt ở một downstream task, có thể representation đã chuyên biệt hoặc pretext objective lệch.

### 13.2. Domain transfer

Train/pretrain trên domain nguồn rồi đánh giá domain đích:
- Camera mới.
- Thiết bị thu âm mới.
- Ngôn ngữ/giọng vùng miền khác.
- Sensor/site mới.
- Graph từ nguồn khác.

Báo kết quả in-domain và out-of-domain riêng. Không gộp tất cả thành một metric trung bình nếu domain có quy mô khác nhau.

### 13.3. Temporal transfer

Với dữ liệu thay đổi theo thời gian:
- Pretraining chỉ dùng dữ liệu trước cutoff.
- Downstream train dùng nhãn trong giai đoạn hợp lệ.
- Test ở giai đoạn sau.
- Không dùng dữ liệu tương lai trong normalization hoặc feature construction.

Temporal transfer quan trọng với chuỗi thời gian, graph động, tin tức, sản phẩm và hành vi người dùng.

### 13.4. Cross-modal transfer

Một encoder hoặc shared representation có thể chuyển giữa modality nếu objective đã học alignment. Cần kiểm tra:
- Modality nào được dùng ở inference.
- Có modality bị thiếu không.
- Alignment quality.
- Performance khi một modality nhiễu hoặc không có.
- Chi phí thêm encoder/modality.

## 14. Định lượng lợi ích của pretraining

So sánh pretrained với scratch trên cùng downstream task và label budget.

Với metric càng cao càng tốt:

\[
\Delta_{\mathrm{abs}}=
M_{\mathrm{pretrained}}-M_{\mathrm{scratch}}.
\]

Với metric lỗi càng thấp càng tốt:

\[
\Delta_{\mathrm{error}}=
E_{\mathrm{scratch}}-E_{\mathrm{pretrained}}.
\]

Relative improvement có thể tính:

\[
R=
\frac{M_{\mathrm{pretrained}}-M_{\mathrm{scratch}}}
{|M_{\mathrm{scratch}}|+\epsilon}\times100\%.
\]

Với error metric, thay tử số bằng \(E_{\mathrm{scratch}}-E_{\mathrm{pretrained}}\).

Cần báo cả absolute difference và relative improvement. Relative percentage có thể gây hiểu nhầm khi baseline gần 0 hoặc metric có giới hạn.

### 14.1. Label efficiency

Vẽ performance theo số nhãn downstream. Một pretrained model có thể:
- Tốt hơn ở 1–10% labels nhưng ngang scratch khi có 100%.
- Tốt hơn ở mọi label budget.
- Chỉ tốt khi có đủ labels để fine-tune.
- Tốt ở in-domain nhưng không tốt ở domain mới.

Label-efficiency curve cho biết pretraining giảm nhu cầu annotation đến đâu.

### 14.2. Transfer gap

Có thể báo khoảng cách giữa:
- Linear probe và fine-tuning.
- In-domain và out-of-domain.
- Full labels và few-shot.
- Source task và target task.
- Frozen encoder và scratch baseline.

Các gap này giúp hiểu representation cần thích nghi bao nhiêu và mất bao nhiêu chất lượng khi domain thay đổi.

## 15. Metric theo loại downstream task

### 15.1. Classification

- Accuracy khi lớp cân bằng và chi phí lỗi tương đương.
- Macro-F1 khi lớp hiếm quan trọng.
- Micro-F1 khi cần tổng hợp theo instance.
- AUROC/PR-AUC cho ranking và mất cân bằng.
- Calibration metrics nếu xác suất được dùng để ra quyết định.

Báo confusion matrix và per-class recall khi có lớp hiếm.

### 15.2. Regression

- MAE.
- RMSE.
- R² nếu phù hợp.
- Metric theo scale/series nếu target khác đơn vị.
- Calibration/interval coverage nếu dự báo xác suất.

### 15.3. Speech và audio

- WER/CER cho ASR.
- Accuracy/F1 cho event classification.
- EER/minDCF cho speaker verification theo protocol.
- Metric theo speaker, device, noise và accent khi có metadata phù hợp.

Transcript normalization và speaker-disjoint split phải được mô tả.

### 15.4. Time series

- MAE/RMSE theo từng horizon.
- MASE hoặc sMAPE với công thức được nêu.
- Coverage/interval width cho probabilistic forecast.
- Metric theo series, regime và forecast origin.

### 15.5. Graph

- Node classification: accuracy, macro-F1, AUROC.
- Link prediction: ROC-AUC, AP, MRR, Hits@K theo protocol.
- Graph classification: accuracy/F1 hoặc MAE/RMSE.
- Slice theo degree, graph size, source và cold-start.

Không so sánh trực tiếp điểm số từ benchmark khác split hoặc candidate sampling.

## 16. Robustness, calibration và OOD transfer

Một representation có thể đạt điểm cao trên test cùng phân phối nhưng suy giảm khi gặp noise hoặc domain mới.

### 16.1. Corruption robustness

Đánh giá dưới:
- Noise.
- Blur/occlusion.
- Compression.
- Missing features.
- Time shift.
- Sensor dropout.
- Graph edge perturbation.

Cường độ corruption cần được xác định trước và có ý nghĩa triển khai.

### 16.2. Calibration

Nếu mô hình xuất xác suất, kiểm tra độ tin cậy:
- Expected Calibration Error (ECE).
- Brier score.
- Reliability diagram.
- Calibration theo domain và lớp.

Fine-tuning có thể cải thiện accuracy nhưng làm confidence quá tự tin. Calibration phải được đánh giá trên validation/test độc lập.

### 16.3. OOD detection

Có thể dùng embedding distance, energy score hoặc uncertainty estimate để nhận biết mẫu ngoài phân phối. Tuy nhiên, một representation tốt cho classification không tự động là OOD detector tốt.

Đánh giá OOD cần:
- Định nghĩa in-distribution và OOD rõ.
- Tập OOD độc lập.
- AUROC/AUPR hoặc FPR ở mức TPR quy định.
- Kiểm tra nhiều loại shift, không chỉ một nguồn.

### 16.4. Không đồng nhất robustness với transferability

Robustness đo độ bền trước một số perturbations; transferability đo khả năng sử dụng kiến thức trên task/domain mới. Hai khái niệm có liên quan nhưng không thay thế nhau.

## 17. So sánh công bằng các phương pháp

Một bảng so sánh nên kiểm soát:

| Thành phần | Cần giữ giống hoặc báo rõ |
|---|---|
| Encoder architecture | Cùng kiến trúc nếu muốn cô lập tác động pretraining |
| Pretraining data | Nguồn, quy mô, thời gian, trùng lặp |
| Downstream split | Cùng train/validation/test và group policy |
| Label budget | Cùng số nhãn và cách lấy subset |
| Head | Cùng loại hoặc báo khác biệt |
| Tuning budget | Số trial, thời gian và validation policy |
| Compute | GPU hours, batch size, precision |
| Seeds | Số lần chạy và cách tổng hợp |
| Metrics | Công thức, averaging, threshold |
| Checkpoint selection | Chỉ dùng validation |

### 17.1. Hai câu hỏi so sánh khác nhau

- **Pretraining benefit:** pretrained initialization có giúp hơn scratch không?
- **Adaptation benefit:** fine-tuning có giúp hơn linear probe không?

Để trả lời cả hai, cần ít nhất ba hàng:
1. Scratch + downstream training.
2. Pretrained + linear probe.
3. Pretrained + fine-tuning.

Có thể thêm partial tuning, adapter hoặc k-NN.

### 17.2. Tuning parity

Nếu pretrained model được tuning 100 trial còn scratch chỉ 5 trial, so sánh không công bằng. Cần cân bằng search budget hoặc công bố giới hạn.

### 17.3. Nhiều seed và uncertainty

Báo mean ± standard deviation hoặc confidence interval. Với dữ liệu có nhóm tương quan, bootstrap theo đơn vị độc lập như speaker, patient, product, graph hoặc time block thay vì resample từng row tùy tiện.

## 18. PyTorch: trích xuất frozen features

Ví dụ giả định encoder nhận tensor và trả về một vector embedding cho mỗi mẫu. DataLoader trả về cặp input, label.

~~~python
import torch

def extract_features(encoder, loader, device):
    encoder.eval()
    for parameter in encoder.parameters():
        parameter.requires_grad = False

    feature_batches = []
    label_batches = []

    with torch.no_grad():
        for inputs, labels in loader:
            inputs = inputs.to(device)
            features = encoder(inputs)

            if isinstance(features, (tuple, list)):
                features = features[0]

            if features.ndim > 2:
                features = features.flatten(start_dim=1)

            feature_batches.append(features.cpu())
            label_batches.append(labels.cpu())

    return (
        torch.cat(feature_batches, dim=0),
        torch.cat(label_batches, dim=0),
    )
~~~

Nếu encoder trả feature map, flatten chỉ là lựa chọn minh họa; trong thực tế thường cần global pooling hoặc task-specific pooling. Với Transformer, phải loại padding tokens trước mean pooling. Với GNN, cần xác định output là node-level hay graph-level.

### 18.1. Cache features

Có thể lưu embeddings để thử nhiều linear heads mà không chạy encoder lặp lại. Cache cần gắn với:
- Checkpoint hash/version.
- Preprocessing version.
- Pooling strategy.
- Dataset split manifest.
- Feature normalization.

Không dùng cache của checkpoint khác hoặc pooling khác mà không ghi nhận.

## 19. PyTorch: huấn luyện linear probe

~~~python
import torch
from torch import nn
from torch.utils.data import TensorDataset, DataLoader

class LinearProbe(nn.Module):
    def __init__(self, feature_dim, num_classes):
        super().__init__()
        self.classifier = nn.Linear(feature_dim, num_classes)

    def forward(self, features):
        return self.classifier(features)


def train_linear_probe(
    train_features,
    train_labels,
    val_features,
    val_labels,
    num_classes,
    epochs=100,
    batch_size=128,
    learning_rate=1e-2,
    weight_decay=1e-4,
    device="cpu",
):
    train_dataset = TensorDataset(train_features, train_labels)
    train_loader = DataLoader(
        train_dataset,
        batch_size=batch_size,
        shuffle=True,
    )

    model = LinearProbe(
        feature_dim=train_features.shape[1],
        num_classes=num_classes,
    ).to(device)

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=learning_rate,
        weight_decay=weight_decay,
    )

    best_state = None
    best_val_accuracy = -1.0

    for epoch in range(epochs):
        model.train()
        for features, labels in train_loader:
            features = features.to(device)
            labels = labels.to(device)

            optimizer.zero_grad()
            logits = model(features)
            loss = nn.functional.cross_entropy(logits, labels)
            loss.backward()
            optimizer.step()

        model.eval()
        with torch.no_grad():
            val_logits = model(val_features.to(device))
            val_prediction = val_logits.argmax(dim=1)
            val_accuracy = (
                val_prediction == val_labels.to(device)
            ).float().mean().item()

        if val_accuracy > best_val_accuracy:
            best_val_accuracy = val_accuracy
            best_state = {
                key: value.detach().cpu().clone()
                for key, value in model.state_dict().items()
            }

    if best_state is not None:
        model.load_state_dict(best_state)

    return model, best_val_accuracy
~~~

Đây là baseline classification. Với class imbalance, theo dõi macro-F1 hoặc metric phù hợp trên validation thay vì chỉ accuracy. Với regression, thay LinearProbe output và loss bằng objective hồi quy.

### 19.1. Kiểm soát preprocessing

Nếu chuẩn hóa embedding bằng mean/std:
1. Tính mean/std từ train features.
2. Lưu các thống kê đó.
3. Áp dụng cho validation/test.
4. Không fit lại trên toàn bộ dataset.

Nếu dùng L2 normalization, áp dụng cùng một quy tắc trên mọi split.

## 20. PyTorch: fine-tuning toàn phần

Ví dụ giả định model gồm encoder và head classification. Learning rate của encoder thấp hơn head.

~~~python
import torch
from torch import nn

class DownstreamModel(nn.Module):
    def __init__(self, encoder, feature_dim, num_classes):
        super().__init__()
        self.encoder = encoder
        self.head = nn.Linear(feature_dim, num_classes)

    def forward(self, inputs):
        features = self.encoder(inputs)
        if isinstance(features, (tuple, list)):
            features = features[0]
        if features.ndim > 2:
            features = features.flatten(start_dim=1)
        return self.head(features)


model = DownstreamModel(
    encoder=pretrained_encoder,
    feature_dim=feature_dim,
    num_classes=num_classes,
).to(device)

optimizer = torch.optim.AdamW(
    [
        {"params": model.encoder.parameters(), "lr": 1e-5},
        {"params": model.head.parameters(), "lr": 1e-3},
    ],
    weight_decay=1e-4,
)

for inputs, labels in train_loader:
    model.train()
    inputs = inputs.to(device)
    labels = labels.to(device)

    optimizer.zero_grad()
    logits = model(inputs)
    loss = nn.functional.cross_entropy(logits, labels)
    loss.backward()
    optimizer.step()
~~~

Đây là skeleton training loop, chưa bao gồm validation, scheduler, mixed precision, gradient clipping hoặc early stopping. Các phần đó cần được thêm theo quy mô và độ ổn định của thí nghiệm.

### 20.1. Partial fine-tuning

Ví dụ mở khóa head và một số block cuối. Tên module cụ thể tùy kiến trúc; không dùng đoạn code chung nếu không biết cấu trúc model.

~~~python
for parameter in model.encoder.parameters():
    parameter.requires_grad = False

# Ví dụ: mở khóa block cuối nếu encoder có thuộc tính blocks.
for parameter in model.encoder.blocks[-1].parameters():
    parameter.requires_grad = True

for parameter in model.head.parameters():
    parameter.requires_grad = True

trainable_parameters = [
    parameter
    for parameter in model.parameters()
    if parameter.requires_grad
]

optimizer = torch.optim.AdamW(
    trainable_parameters,
    lr=1e-4,
    weight_decay=1e-4,
)
~~~

Cần kiểm tra danh sách trainable parameters trước khi train và xác minh đúng số tham số được mở khóa.

## 21. Báo cáo transfer và label efficiency

Một bảng báo cáo minh họa:

| Phương pháp | 1% labels | 10% labels | 100% labels | Trainable params |
|---|---:|---:|---:|---:|
| Scratch | 42.0 | 61.5 | 78.0 | 100% |
| Pretrained + linear probe | 55.0 | 68.0 | 73.0 | Head only |
| Pretrained + fine-tuning | 58.0 | 72.5 | 82.0 | Full |
| Pretrained + partial tuning | 57.0 | 71.0 | 80.0 | 18% |

Các số trên chỉ là ví dụ giả định, không phải kết quả benchmark. Chúng minh họa rằng:
- Linear probe có thể rất cạnh tranh khi ít nhãn.
- Fine-tuning có thể phát huy lợi thế khi có đủ nhãn.
- Partial tuning có thể cân bằng compute và quality.
- Scratch có thể bắt kịp hoặc vượt pretrained khi dữ liệu đích đủ lớn hoặc domain rất khác.

### 21.1. Báo absolute và relative gain

Ví dụ accuracy tăng từ 70% lên 75%:
- Absolute gain: 5 điểm phần trăm.
- Relative gain so với 70%: khoảng 7,14%.

Với WER giảm từ 20% xuống 16%:
- Absolute reduction: 4 điểm phần trăm.
- Relative WER reduction: 20%.

Nêu rõ cách tính để tránh nhầm hai cách diễn giải.

### 21.2. Label efficiency curve

Vẽ metric theo số lượng nhãn train. Với mỗi label budget, lấy nhiều subset seeds và báo độ phân tán. Không chỉ chọn subset có kết quả tốt nhất.

### 21.3. Transfer matrix

Có thể lập bảng nguồn–đích:

| Pretraining source | Target A | Target B | Target C |
|---|---:|---:|---:|
| Domain A | In-domain | Cross-domain | Cross-task |
| Domain B | Cross-domain | In-domain | Cross-domain |
| Mixed domains | Transfer | Transfer | Transfer |

Mục tiêu là phát hiện encoder nào chuyển giao tốt trên nhiều domain, thay vì chỉ tối ưu một benchmark.

## 22. Diễn giải các tình huống kết quả

### 22.1. Linear probe cao, fine-tuning cao

Representation đã mã hóa thông tin downstream khá tuyến tính và vẫn có thể cải thiện khi thích nghi. Đây thường là tín hiệu tốt, nhưng cần kiểm tra robustness và domain transfer.

### 22.2. Linear probe thấp, fine-tuning cao

Thông tin có thể tồn tại ở dạng phi tuyến hoặc encoder cần điều chỉnh để khai thác. Pretraining vẫn có thể hữu ích, nhưng cần so với scratch và xem mức compute cần thiết.

### 22.3. Linear probe cao, fine-tuning giảm

Có thể do:
- Learning rate encoder quá cao.
- Overfitting tập nhãn nhỏ.
- BatchNorm policy không phù hợp.
- Regularization yếu.
- Catastrophic forgetting.

Thử head-only, partial tuning, learning rate thấp hơn và early stopping.

### 22.4. Pretrained tốt in-domain, kém out-of-domain

Có thể representation dựa nhiều vào source-specific features. Cần xem source/domain metadata, augmentation, group split và target-domain adaptation.

### 22.5. Pretrained không vượt scratch

Các khả năng:
- Pretraining corpus không liên quan.
- Pretext objective học shortcut.
- Downstream labels đủ nhiều để scratch học tốt.
- Checkpoint hoặc pooling không phù hợp.
- Pretraining data có noise hoặc domain mismatch.
- Tuning budget không công bằng.

Không kết luận pretraining vô ích từ một lần chạy; kiểm tra protocol và nhiều seed.

## 23. Leakage và contamination trong transfer evaluation

### 23.1. Pretraining corpus chứa test examples

Nếu downstream test inputs hoặc near-duplicates đã xuất hiện trong pretraining corpus, kết quả có thể phản ánh memorization hoặc exposure. Một số benchmark cho phép unsupervised use of test inputs; một số yêu cầu test data hoàn toàn độc lập.

Phải công bố:
- Pretraining corpus có chứa test inputs không.
- Deduplication policy.
- Source/time overlap.
- Có dùng test labels không.
- Benchmark có cho phép transductive pretraining không.

### 23.2. Label leakage qua preprocessing

Không fit scaler, vocabulary, feature selection hoặc target statistics trên toàn bộ dữ liệu nếu protocol yêu cầu chỉ train. Với label budget experiments, mỗi subset train phải tuân thủ cùng nguyên tắc.

### 23.3. Near-duplicate leakage

Ảnh gần giống, đoạn văn sao chép, audio crop từ cùng recording, time windows chồng lấn hoặc graph cùng entity có thể xuyên split. Cần group split và duplicate audit theo đơn vị dữ liệu.

### 23.4. Model selection leakage

Không dùng test metric để:
- Chọn pooling.
- Chọn layer.
- Chọn fine-tuning schedule.
- Chọn threshold.
- Chọn label subset.
- Chọn pretraining checkpoint.

Mọi lựa chọn phải dựa trên validation hoặc protocol nested evaluation.

## 24. Reproducibility và chi phí triển khai

Báo cáo cần lưu:
- Pretrained checkpoint và hash/version.
- Pretraining corpus và thời gian dữ liệu.
- Encoder architecture và pooling.
- Downstream dataset version.
- Split manifest.
- Label budget và subset seeds.
- Optimizer, learning rates, scheduler, weight decay.
- Trainable parameter count.
- Batch size, precision, epochs/steps.
- Compute/GPU hours.
- Inference latency và memory.
- Evaluator version và metric definitions.

### 24.1. Chi phí không chỉ là số tham số

Linear probe có encoder frozen nhưng vẫn cần chạy encoder để trích feature. Nếu embeddings được cache, inference head rất rẻ; nhưng cache chiếm storage và cần cập nhật khi input/encoder thay đổi.

Fine-tuning tốn compute huấn luyện và có thể làm checkpoint lớn hơn nếu lưu nhiều adapter hoặc optimizer states. Khi triển khai, đo latency end-to-end thay vì chỉ đo head.

### 24.2. Nhiều seed

Chạy nhiều seed cho:
- Head initialization.
- Label subset sampling.
- Fine-tuning initialization/sampler.
- Data order.

Báo mean và standard deviation hoặc confidence interval. Nếu dữ liệu có nhóm tương quan, bootstrap theo group phù hợp.

## 25. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Linear probe không ổn định | Embedding scale hoặc head tuning | Chuẩn hóa fit trên train, sweep regularization |
| Probe score cao bất thường | Leakage hoặc test contamination | Audit source overlap và preprocessing |
| Fine-tuning giảm so với probe | Learning rate cao hoặc overfit | Giảm LR, partial tuning, early stopping |
| Scratch vượt pretrained | Domain mismatch hoặc pretext lệch | Kiểm tra corpus, objective và nhiều seed |
| In-domain tốt, OOD kém | Source-specific shortcut | Group/domain split và robustness |
| BatchNorm làm kết quả dao động | Running stats không được khóa | Kiểm tra eval/train mode và batch size |
| Label efficiency không tăng | Pretraining không chứa signal hữu ích | So sánh nhiều label budgets |
| Một lớp hiếm rất kém | Class imbalance | Macro-F1, class weights, per-class recall |
| Transfer score thay đổi theo pooling | Representation phân bố theo token khác nhau | Ablation CLS/mean/global pooling |
| Kết quả seed variance cao | Ít nhãn hoặc optimization bất ổn | Nhiều seeds, regularization, CI |
| Test score bị dùng tuning | Model selection leakage | Khóa test, dùng validation |
| Fine-tuning quên domain cũ | Catastrophic forgetting | Đánh giá source retention và giảm update |

## 26. Bài tập tự kiểm tra

### Bài 1 — Phân biệt probe và fine-tuning

Một encoder SSL được dùng cho classification. Nhóm A đóng băng encoder và train một Linear layer; nhóm B cập nhật toàn bộ encoder và head.

1. Mỗi nhóm đang dùng protocol nào?
2. Kết quả nhóm A chủ yếu phản ánh điều gì?
3. Vì sao nhóm B không phải phép đo thuần túy về linear separability?

### Bài 2 — Linear probe kém, fine-tuning tốt

Một encoder đạt accuracy 55% với linear probe và 82% sau fine-tuning.

1. Nêu hai cách diễn giải hợp lý.
2. Cần so sánh với baseline nào?
3. Cần báo thông tin gì để biết pretraining có thực sự giúp?

### Bài 3 — Fine-tuning làm giảm performance

Linear probe đạt macro-F1 0,78; full fine-tuning đạt 0,72 trên validation.

1. Nêu ba nguyên nhân có thể.
2. Đề xuất hai thí nghiệm tiếp theo.
3. Vì sao không nên chọn test checkpoint để quyết định?

### Bài 4 — Label efficiency

Pretrained model đạt accuracy 70% với 10% labels; scratch đạt 60%. Khi dùng 100% labels, pretrained đạt 82%, scratch đạt 81%.

1. Tính absolute gain ở mỗi label budget.
2. Kết quả nói gì về label efficiency?
3. Vì sao cần nhiều subset seeds?

### Bài 5 — Domain transfer

Encoder được pretrain trên ảnh studio và đánh giá trên ảnh ngoài trời. In-domain accuracy là 90%, out-of-domain là 65%.

1. Chênh lệch gợi ý điều gì?
2. Nêu ba slice hoặc audit cần làm.
3. Đề xuất một chiến lược adaptation có thể thử.

### Bài 6 — Leakage

Một tập downstream test chứa audio clips được cắt từ recording đã xuất hiện trong pretraining corpus.

1. Vì sao đây là rủi ro?
2. Cần kiểm tra split ở đơn vị nào?
3. Khi benchmark cho phép test inputs không nhãn trong pretraining, cần công bố điều gì?

### Bài 7 — Chọn metric

Một dataset downstream có 95% mẫu thuộc lớp A và 5% thuộc lớp B. Model đạt accuracy 95% nhưng recall lớp B bằng 0.

1. Accuracy có phản ánh chất lượng phù hợp không?
2. Nêu metric cần báo.
3. Linear probe có thể được cải thiện thế nào mà vẫn giữ protocol?

### Bài 8 — Thiết kế transfer experiment

Bạn có encoder audio SSL, một tập ASR có nhãn nhỏ và một tập audio từ thiết bị mới.

Thiết kế:
- Linear probe hoặc frozen representation baseline.
- Full/partial fine-tuning.
- Scratch baseline.
- Split theo speaker/recording/device.
- Label-efficiency curve.
- WER/CER và slice metrics.
- Leakage audit và compute report.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Nhóm A linear probing; nhóm B full fine-tuning. Nhóm A đo khả năng tách tuyến tính của embedding với head đơn giản. Nhóm B cập nhật encoder nên representation thay đổi, không còn chỉ đo embedding ban đầu.

**Bài 2.** Có thể thông tin downstream nằm trong representation nhưng chưa tuyến tính; hoặc encoder cần thích nghi với domain/task. So sánh scratch cùng kiến trúc và cùng label budget, thêm partial fine-tuning. Báo pretraining data, compute, pooling, label split, tuning budget và nhiều seed để định lượng lợi ích.

**Bài 3.** Có thể learning rate quá cao, overfit, BatchNorm statistics lệch hoặc catastrophic forgetting. Thử giảm encoder LR, mở khóa một phần backbone, head-only warm-up và early stopping. Test chỉ dùng đánh giá cuối; chọn checkpoint bằng validation để tránh selection bias.

**Bài 4.** Với 10% labels, gain là 10 điểm phần trăm; với 100%, gain là 1 điểm phần trăm. Pretraining giúp tiết kiệm nhãn rõ hơn ở label budget nhỏ. Nhiều subset seeds giảm phụ thuộc vào một cách lấy mẫu thuận lợi.

**Bài 5.** Chênh lệch 25 điểm phần trăm gợi ý domain shift hoặc shortcut studio. Audit theo camera/lighting/background, class distribution, object size và source; thử group split, augmentation phù hợp hoặc fine-tuning bằng một lượng nhãn target hợp lệ. Báo in-domain và OOD riêng.

**Bài 6.** Model có thể đã thấy cùng nội dung hoặc gần trùng trong pretraining, làm kết quả lạc quan. Split/audit theo recording và speaker, không chỉ clip ID. Nếu benchmark cho phép test inputs không nhãn, công bố corpus overlap, quy tắc sử dụng test inputs, deduplication và xác nhận không dùng test labels.

**Bài 7.** Accuracy 95% chỉ phản ánh dự đoán lớp đa số, không cho thấy khả năng nhận lớp B. Báo macro-F1, per-class precision/recall, balanced accuracy, PR-AUC và confusion matrix. Có thể dùng class weights hoặc balanced sampling trên train; giữ validation/test phân phối đúng protocol.

**Bài 8.** Tách downstream test theo speaker và recording; giữ thiết bị mới làm domain holdout nếu mục tiêu là device transfer. Trích frozen embeddings, huấn luyện linear head; so full/partial fine-tuning và scratch với cùng label budgets. Vẽ label-efficiency curve; báo WER/CER, speaker/device/noise slices, latency, trainable parameters và GPU hours. Audit pretraining overlap ở recording/speaker, normalization và transcript policy.

## 27. Checklist trước khi công bố transfer evaluation

- [ ] Đã định nghĩa task nguồn, domain nguồn, task đích và domain đích.
- [ ] Đã ghi checkpoint pretrained, corpus, thời gian và quy mô pretraining.
- [ ] Linear probe đóng băng encoder parameters và trạng thái BatchNorm/Dropout.
- [ ] Đã nêu vị trí trích embedding và pooling strategy.
- [ ] Linear head không có hidden layer phi tuyến.
- [ ] Preprocessing/normalization fit trên train split.
- [ ] Fine-tuning nêu rõ full hay partial, layer mở khóa và learning rates.
- [ ] Có scratch baseline cùng kiến trúc và label budget.
- [ ] Có validation riêng để chọn hyperparameters/checkpoint.
- [ ] Test chỉ được dùng đánh giá cuối.
- [ ] Split theo entity/group/time phù hợp deployment.
- [ ] Label-efficiency dùng nhiều subset seeds.
- [ ] Metric phù hợp class balance và downstream task.
- [ ] Có in-domain và out-of-domain results nếu đánh giá transfer domain.
- [ ] Có robustness/calibration/OOD tests khi cần.
- [ ] Pretraining corpus được audit overlap/near-duplicate với downstream test.
- [ ] Có mean/std hoặc confidence interval qua nhiều seed.
- [ ] Báo trainable parameter count, compute, latency và memory.
- [ ] Có ablation pooling, layer-freezing và learning-rate policy.
- [ ] Kết luận phân biệt representation quality, adaptability và generalization.

## Kết luận

Linear probing và fine-tuning trả lời hai câu hỏi khác nhau về representation đã học. Linear probe đóng băng encoder và chỉ huấn luyện head tuyến tính, qua đó kiểm tra thông tin downstream có thể khai thác trực tiếp trong embedding đến đâu. Fine-tuning cập nhật một phần hoặc toàn bộ encoder để thích nghi với task/domain đích, nhưng cần kiểm soát learning rate, label budget, overfitting và catastrophic forgetting.

Đánh giá khả năng chuyển giao cần có scratch baseline, nhiều mức nhãn, split theo thực thể hoặc thời gian phù hợp, metric theo task và kiểm tra domain shift. Linear probe, k-NN, partial/full fine-tuning, few-shot và robustness bổ sung góc nhìn cho nhau. Kết quả đáng tin cậy phải công bố pretraining data, pooling, preprocessing, checkpoint, tuning budget, seed và nguy cơ contamination. Không thể kết luận encoder tốt chỉ từ pretext loss hoặc một điểm test; cần chứng minh representation thực sự cải thiện downstream performance trong protocol độc lập và có thể tái lập.
