# Thiết kế pretext task và tạo tín hiệu học từ dữ liệu chưa gán nhãn

> **Chương:** Học tự giám sát  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích self-supervised learning và vai trò của pretext task trong việc tạo tín hiệu huấn luyện từ dữ liệu chưa gán nhãn.
2. Phân biệt masked reconstruction, contrastive learning, predictive learning, transformation prediction, clustering-based learning và redundancy reduction.
3. Thiết kế cặp positive/negative, mask, pseudo-label hoặc target tương lai phù hợp với cấu trúc dữ liệu.
4. Chọn augmentation giữ lại ý nghĩa cần học và tránh tạo shortcut cho mô hình.
5. Viết các objective cơ bản như cross-entropy, reconstruction loss, InfoNCE và prediction loss.
6. Điều chỉnh pretext task cho ảnh, văn bản, âm thanh, chuỗi thời gian và đồ thị.
7. Phát hiện false negatives, data leakage, temporal leakage, representation collapse và các nguồn sai lệch khác.
8. Cài đặt baseline self-supervised bằng PyTorch và tổ chức pipeline tiền huấn luyện.
9. Đánh giá representation bằng linear probing, k-NN, fine-tuning, transfer learning và robustness tests.
10. Thiết kế ablation để xác định pretext task thực sự cải thiện năng lực downstream nào.

## 1. Học tự giám sát là gì?

Trong supervised learning, mỗi mẫu đầu vào x đi kèm nhãn y do con người hoặc một quy trình gán nhãn tạo ra. Mô hình học hàm:

\[
f_\theta(x)\rightarrow y.
\]

Trong **self-supervised learning (SSL)**, dữ liệu đầu vào chưa cần nhãn thủ công. Ta tạo một mục tiêu huấn luyện từ chính dữ liệu hoặc cấu trúc của nó. Mô hình học biểu diễn bằng cách dự đoán phần bị che, nhận ra hai view thuộc cùng một mẫu, dự đoán trạng thái tương lai hoặc khôi phục cấu trúc đã biến đổi.

Gọi dữ liệu chưa gán nhãn là x. Một pipeline tổng quát:

\[
x \xrightarrow{\text{transform}} (\tilde x, y_{\mathrm{pretext}})
\xrightarrow{f_\theta}
z
\xrightarrow{g_\phi}
\hat y_{\mathrm{pretext}}.
\]

Trong đó:
- x: dữ liệu gốc.
- \(\tilde x\): đầu vào đã được biến đổi, che khuất hoặc lấy view.
- \(y_{\mathrm{pretext}}\): mục tiêu tự tạo từ dữ liệu, không cần nhãn downstream do con người cung cấp.
- \(f_\theta\): encoder tạo representation z.
- \(g_\phi\): prediction head hoặc decoder cho pretext task.

Sau khi tiền huấn luyện, thường giữ encoder \(f_\theta\), bỏ hoặc thay prediction head, rồi dùng representation cho tác vụ downstream như phân loại, hồi quy, truy hồi hoặc phát hiện bất thường.

### 1.1. Ví dụ trực quan

- Ảnh: che một số patch rồi yêu cầu mô hình tái tạo patch bị che.
- Văn bản: che một số token rồi dự đoán token gốc.
- Âm thanh: che các đoạn latent audio rồi dự đoán biểu diễn mục tiêu.
- Chuỗi thời gian: dùng quá khứ dự đoán đoạn tương lai hoặc khôi phục điểm bị ẩn.
- Đồ thị: che feature node hoặc edge rồi dự đoán thuộc tính/quan hệ ban đầu.

Trong mỗi ví dụ, nhãn pretext được tạo từ dữ liệu đã có. Mục tiêu cuối cùng vẫn là học representation có ích cho những tác vụ khác.

### 1.2. Self-supervised khác supervised, unsupervised và semi-supervised

| Cách học | Nguồn tín hiệu huấn luyện | Ví dụ |
|---|---|---|
| Supervised | Nhãn mục tiêu do người hoặc quy trình bên ngoài gán | Ảnh và nhãn chó/mèo |
| Unsupervised theo nghĩa rộng | Cấu trúc dữ liệu, không dùng nhãn tác vụ | Phân cụm, density estimation |
| Self-supervised | Target được suy ra từ chính dữ liệu | Masked token prediction, contrastive pairs |
| Semi-supervised | Kết hợp một phần dữ liệu có nhãn và nhiều dữ liệu chưa nhãn | Pseudo-labeling cộng supervised loss |

Self-supervised thường được xem là một nhánh của unsupervised representation learning theo nghĩa rộng. Điểm nổi bật là nó xác định một proxy task rõ ràng để tạo loss có thể tối ưu bằng gradient.

### 1.3. Pretext task không phải downstream task

Pretext task là bài tập trung gian được dùng để học representation. Downstream task là nhiệm vụ thực tế cần giải quyết.

Ví dụ, dự đoán thứ tự hai crop của ảnh là pretext task; phân loại bệnh trên ảnh y tế là downstream task. Pretext accuracy cao không đảm bảo downstream accuracy cao. Một mô hình có thể học cách nhận ra dấu hiệu nhân tạo của phép biến đổi mà không học được đặc trưng cần cho tác vụ thực tế.

## 2. Tư duy thiết kế pretext task

Một pretext task tốt cần tạo ra tín hiệu đủ giàu để encoder học cấu trúc dữ liệu, đồng thời tránh biến mục tiêu thành một bài toán quá dễ hoặc không liên quan.

### 2.1. Tín hiệu phải liên quan đến cấu trúc cần học

Nếu mục tiêu downstream là nhận dạng vật thể, pretext task nên buộc mô hình học hình dạng, bộ phận, quan hệ không gian hoặc ngữ cảnh thị giác.

Nếu downstream là nhận dạng tiếng nói, task nên giữ cấu trúc âm vị, nhịp điệu, ngữ cảnh thời gian và đặc điểm âm học.

Nếu downstream là dự báo chuỗi thời gian, task cần học quan hệ quá khứ–tương lai, chu kỳ, xu hướng và phụ thuộc giữa biến.

Không có một pretext task duy nhất tối ưu cho mọi tác vụ. Tính hữu ích phụ thuộc vào loại dữ liệu, mục tiêu triển khai và phân phối dữ liệu.

### 2.2. Tránh shortcut

Shortcut là dấu hiệu dễ mà mô hình có thể dùng để giải pretext task nhưng không cần học cấu trúc mong muốn.

Ví dụ:
- Positive image crops luôn có màu hoặc độ phân giải giống nhau, negative crops khác màu rõ rệt.
- Hai lớp transformation có viền padding khác nhau.
- Audio positive luôn dài hơn audio negative.
- Timestamp hoặc file ordering vô tình tiết lộ nhãn.
- Graph positive và negative có degree distribution khác nhau do cách sinh mẫu.

Cách kiểm tra:
1. Xây baseline đơn giản chỉ dùng metadata hoặc artifact của augmentation.
2. Hoán đổi nội dung nhưng giữ artifact để xem mô hình có còn dự đoán đúng không.
3. Kiểm tra hiệu năng trên augmentation pipeline khác.
4. Xem attention/feature và các lỗi điển hình, nhưng không coi visualization là bằng chứng duy nhất.
5. Thiết kế split theo nguồn, thời gian hoặc thực thể để tránh shortcut từ provenance.

### 2.3. Cân bằng độ khó

- Quá dễ: mô hình học tín hiệu bề mặt, loss giảm nhanh nhưng representation nghèo.
- Quá khó: target gần như không thể dự đoán, gradient nhiễu và học không ổn định.
- Vừa đủ khó: mô hình phải dùng ngữ cảnh và cấu trúc có ý nghĩa.

Độ khó phụ thuộc cả kiến trúc. Một mask ratio hợp lý với Transformer lớn có thể quá khó với encoder nhỏ. Nên dùng validation proxy, learning curves và downstream pilot để điều chỉnh.

### 2.4. Xác định điều gì phải bất biến và điều gì phải giữ lại

Augmentation thường áp đặt một giả định về invariance: mô hình nên xem hai view là tương đương đối với một số thay đổi.

Ví dụ:
- Với phân loại vật thể, crop hoặc thay đổi độ sáng vừa phải có thể giữ identity.
- Với nhận dạng tiếng nói, thay đổi gain hoặc thêm noise nhẹ có thể giữ nội dung lời nói.
- Với dự báo chuỗi thời gian, time masking nhỏ có thể hữu ích, nhưng đảo thứ tự thời gian có thể phá quan hệ nhân quả.
- Với đồ thị hóa học, hoán vị ID node thường không đổi graph, nhưng xóa một liên kết có thể thay đổi tính chất phân tử.

Phải xác định invariance dựa trên ngữ nghĩa của dữ liệu và tác vụ. Không áp dụng augmentation phổ biến một cách máy móc.

## 3. Quy trình thiết kế từ dữ liệu thô đến loss

Một quy trình thực tế gồm các bước:

1. Xác định downstream tasks và đơn vị dự đoán.
2. Kiểm tra cấu trúc dữ liệu: ảnh, token, waveform, chuỗi theo thời gian hay graph.
3. Chọn phần thông tin muốn encoder giữ lại.
4. Chọn phép biến đổi, mask hoặc cách tạo view.
5. Xây target tự giám sát từ dữ liệu gốc.
6. Chọn encoder, prediction head và loss.
7. Kiểm tra shortcut, leakage và collapse.
8. Tiền huấn luyện trên train corpus.
9. Đánh giá representation trên validation/downstream tasks.
10. Chạy ablation để kiểm tra giả định thiết kế.

~~~mermaid
flowchart TD
    A["Dữ liệu chưa gán nhãn"] --> B["Chọn cấu trúc cần học"]
    B --> C["Augmentation / masking / sampling"]
    C --> D["Tạo pretext target"]
    C --> E["Encoder"]
    E --> F["Representation"]
    F --> G["Prediction head / projector"]
    D --> H["Pretext loss"]
    G --> H
    H --> I["Update encoder và head"]
    I --> J["Đánh giá representation"]
    J --> K["Linear probe / fine-tune / transfer"]
~~~

### 3.1. Chọn đơn vị học

Đơn vị có thể là:
- Toàn bộ mẫu: một ảnh, một câu, một recording, một chuỗi hoặc một graph.
- Patch/crop: vùng ảnh, đoạn waveform, chunk chuỗi.
- Token/frame/node: phần tử nhỏ của dữ liệu.
- Pair hoặc tuple: hai view, hai đoạn thời gian, node và context.
- Trajectory: chuỗi dự báo hoặc nhiều bước liên tiếp.

Đơn vị càng nhỏ, số lượng training examples có thể tăng nhưng nguy cơ mất ngữ cảnh và tạo các mẫu tương quan cũng tăng.

### 3.2. Tạo target không cần nhãn thủ công

Một số cách:
- Lấy phần dữ liệu bị mask làm target.
- Dùng ID của mẫu gốc để xác định positive pair.
- Dùng thứ tự thời gian hoặc vị trí tương đối.
- Dùng feature/latent của teacher làm target.
- Dùng cluster assignment hoặc prototype.
- Dùng cấu trúc graph ban đầu trước augmentation.

Target tự tạo vẫn cần được kiểm định. Nếu quy tắc tạo target sai hoặc không phù hợp downstream task, mô hình có thể học một objective không có giá trị.

## 4. Các họ pretext task chính

| Họ phương pháp | Tín hiệu tự tạo | Loss thường gặp | Ví dụ |
|---|---|---|---|
| Reconstruction/masking | Phần bị che hoặc biến đổi | MSE, L1, cross-entropy | BERT MLM, MAE |
| Contrastive | Cùng mẫu là positive, mẫu khác là negative | InfoNCE/NT-Xent | SimCLR, MoCo |
| Predictive | Trạng thái/latent ở tương lai | Cross-entropy, regression | CPC, predictive coding |
| Transformation prediction | Loại hoặc mức biến đổi | Cross-entropy | Rotation prediction, jigsaw |
| Clustering/prototype | Cluster assignment tự tạo | Cross-entropy, consistency | DeepCluster, SwAV |
| Redundancy reduction | Hai view có biểu diễn nhất quán, ít dư thừa | Cross-correlation/variance-covariance | Barlow Twins, VICReg |
| Graph structural task | Node/edge/graph bị ẩn hoặc context | Classification/regression | Masked graph modeling, DGI-style objectives |

Các họ phương pháp có thể kết hợp. Ví dụ, một mô hình vừa dự đoán token bị mask vừa dùng contrastive objective giữa hai view của cùng tài liệu.

## 5. Masked modeling và reconstruction

### 5.1. Ý tưởng

Chọn một phần dữ liệu và che nó đi. Mô hình nhận phần còn lại rồi dự đoán nội dung bị che.

Gọi mask M là tập vị trí bị che:

\[
\tilde x_i=
\begin{cases}
\text{MASK},&i\in M\\
x_i,&i\notin M.
\end{cases}
\]

Mô hình tạo dự đoán \(\hat x_i\). Loss chỉ tính trên vị trí bị mask hoặc trên các vị trí được chọn theo protocol:

\[
\mathcal L_{\mathrm{mask}}
=\frac{1}{|M|}
\sum_{i\in M}\ell(\hat x_i,x_i).
\]

### 5.2. Dạng target

- Token rời rạc: cross-entropy trên vocabulary.
- Pixel/patch liên tục: MSE hoặc L1.
- Audio latent: regression hoặc quantized classification.
- Feature chuỗi: MSE/Huber hoặc distributional loss.
- Node/edge attributes: classification/regression theo kiểu dữ liệu.

Không nhất thiết phải tái tạo dữ liệu ở pixel/sample level. Nhiều phương pháp dự đoán latent target từ teacher hoặc encoder khác để tập trung vào cấu trúc có ý nghĩa hơn.

### 5.3. Mask ratio và pattern

Mask ratio là tỷ lệ vị trí bị che. Nếu quá thấp, mô hình có thể nội suy cục bộ quá dễ. Nếu quá cao, ngữ cảnh còn lại có thể không đủ.

Pattern cũng quan trọng:
- Random token masking.
- Contiguous span masking.
- Patch masking.
- Block masking.
- Channel masking.
- Temporal segment masking.
- Node/edge masking.

Mask pattern nên mô phỏng thách thức cần giải quyết. Với chuỗi thời gian, mask theo block có thể buộc mô hình dùng ngữ cảnh xa; mask điểm rời rạc có thể chỉ cần nội suy lân cận.

### 5.4. Ví dụ BERT và MAE

BERT dùng masked language modeling: một số token đầu vào bị thay bằng mask hoặc biến thể theo chính sách huấn luyện; mô hình dự đoán token gốc tại các vị trí được chọn.

Masked Autoencoders (MAE) trong thị giác thường che tỷ lệ patch lớn, encoder xử lý các patch còn lại, decoder nhẹ tái tạo patch bị che. Encoder học representation từ ngữ cảnh toàn ảnh.

Hai ví dụ cùng thuộc masked reconstruction nhưng khác đơn vị, kiến trúc, tỷ lệ mask và cách định nghĩa target.

### 5.5. Hạn chế

- Pixel-level reconstruction có thể ưu tiên chi tiết thấp tầng thay vì ngữ nghĩa.
- Mô hình có thể tận dụng tính liên tục cục bộ để đoán dễ.
- Mask quá lớn làm task bất khả thi.
- Mask quá nhỏ làm task quá dễ.
- Decoder quá mạnh có thể giải task mà encoder học representation không tốt.
- Nếu mask không phù hợp modality, nó phá mất thông tin quan trọng.

## 6. Contrastive learning

### 6.1. Positive và negative pairs

Contrastive learning tạo hai view từ cùng một mẫu gốc:

\[
v_i^{(1)}=t_1(x_i),\qquad
v_i^{(2)}=t_2(x_i).
\]

Hai view này là positive pair. Các view từ mẫu khác thường được xem là negative pairs.

Encoder và projector ánh xạ view thành vector:

\[
z_i^{(1)}=g_\phi(f_\theta(v_i^{(1)})),
\quad
z_i^{(2)}=g_\phi(f_\theta(v_i^{(2)})).
\]

Mục tiêu là kéo positive gần nhau trong không gian embedding và tách chúng khỏi negative.

### 6.2. Cosine similarity

Sau khi chuẩn hóa vector L2:

\[
\operatorname{sim}(z_i,z_j)
=\frac{z_i^\top z_j}{\|z_i\|\|z_j\|}.
\]

Temperature \(\tau\) điều chỉnh độ sắc của phân phối similarity trong loss. Temperature thấp làm phân biệt mạnh các similarity gần nhau; temperature cao làm phân phối mềm hơn.

### 6.3. InfoNCE / NT-Xent

Với positive index \(j(i)\), một dạng loss:

\[
\mathcal L_i=
-\log
\frac{\exp(\operatorname{sim}(z_i,z_{j(i)})/\tau)}
{\sum_{k\ne i}\exp(\operatorname{sim}(z_i,z_k)/\tau)}.
\]

Tử số là positive; mẫu số gồm positive và các candidate khác, trừ chính anchor. Loss thường được tính hai chiều cho mỗi cặp view.

### 6.4. Vì sao cần augmentation?

Nếu hai view của cùng mẫu gần như giống hệt nhau, task có thể quá dễ và representation không cần học invariance hữu ích.

Augmentation tạo hai quan sát khác nhau nhưng được giả định giữ lại identity/semantics liên quan. Encoder phải học đặc trưng ổn định qua những thay đổi đó.

### 6.5. False negatives

Một negative pair có thể thực ra cùng lớp hoặc cùng semantic content. Ví dụ:
- Hai ảnh khác nhau nhưng cùng một loài vật.
- Hai câu diễn đạt cùng ý.
- Hai recording cùng người nói hoặc cùng câu.
- Hai node thuộc cùng community hoặc hai graph có cùng scaffold.

Nếu coi chúng là negative, mô hình bị phạt khi đưa các biểu diễn ngữ nghĩa gần nhau. Có thể dùng:
- Multi-positive objective.
- Debiased contrastive loss.
- Negative filtering theo metadata không phải nhãn test.
- Memory bank hoặc queue có kiểm soát.
- Clustering/prototype objective.
- Positive pairs ở cấp semantic khi có nguồn xác nhận phù hợp.

Không loại negative bằng cách dùng nhãn test nếu protocol không cho phép.

### 6.6. Batch size và negative pool

Batch lớn cung cấp nhiều negative nhưng tăng memory và compute. Memory bank/queue cho phép dùng negative từ batch trước nhưng có thể chứa embedding cũ hoặc phân phối lệch. Cần cân nhắc:
- Batch size.
- Queue size.
- Temperature.
- Số augmentation views.
- Hard negative mining.
- False negative rate.
- Distributed training và đồng bộ batch.

Hard negatives quá khó hoặc sai nhãn có thể làm training bất ổn. Không phải cứ tăng số negative là representation luôn tốt hơn.

## 7. Predictive learning và temporal context

Predictive task dùng ngữ cảnh hiện tại để dự đoán target chưa quan sát hoặc trạng thái tương lai.

### 7.1. Predictive coding

Encoder biến các đoạn dữ liệu thành latent:

\[
z_t=f_\theta(x_t).
\]

Context network tổng hợp quá khứ:

\[
c_t=g_\phi(z_{\le t}).
\]

Mô hình dự đoán latent tương lai hoặc phân biệt latent đúng với các candidate:

\[
\hat z_{t+k}=q_k(c_t).
\]

Contrastive Predictive Coding (CPC) dùng objective kiểu contrastive để context dự đoán latent đúng ở tương lai so với negative candidates.

### 7.2. Vì sao task này hữu ích?

Nó buộc mô hình học:
- Phụ thuộc thời gian.
- Cấu trúc dài hạn.
- Ngữ cảnh trước và sau.
- Trạng thái tiềm ẩn có khả năng dự báo.
- Quan hệ giữa các đoạn dữ liệu.

### 7.3. Dự đoán giá trị tương lai và dự đoán latent

Dự đoán raw value có thể bị chi phối bởi noise hoặc chi tiết khó dự đoán. Dự đoán latent target có thể tập trung vào cấu trúc đã được encoder làm mượt hoặc nén.

Tuy nhiên, latent target cũng có nguy cơ collapse hoặc mang bias từ teacher. Cần xác định encoder/target network được cập nhật bằng gradient hay EMA và cách ngăn representation suy biến.

### 7.4. Tránh temporal leakage

Nếu dùng tương lai làm target, đầu vào context chỉ được chứa thông tin có sẵn trước forecast origin. Không cho mô hình truy cập target qua:
- Window overlap không kiểm soát.
- Feature rolling tính từ cả tương lai.
- Normalization dùng toàn chuỗi.
- Timestamp hoặc file naming tiết lộ thứ tự.
- Augmentation lấy mẫu từ cả đoạn trước và sau khi protocol yêu cầu causal.

## 8. Transformation prediction và pretext task hình học

Một cách tạo nhãn tự động là áp dụng biến đổi có kiểm soát rồi yêu cầu mô hình nhận dạng biến đổi hoặc quan hệ giữa các phần.

Ví dụ:
- Dự đoán ảnh đã xoay 0°, 90°, 180° hay 270°.
- Dự đoán thứ tự patch trong jigsaw puzzle.
- Dự đoán hai crop có overlap hay không.
- Dự đoán thứ tự thời gian của hai audio segment.
- Dự đoán chuỗi có bị đảo, dịch hoặc thay đổi tốc độ hay không.

### 8.1. Ưu điểm

- Target rẻ, sinh tự động.
- Không cần nhãn semantic.
- Có thể triển khai với classifier đơn giản.
- Buộc mô hình nhận ra cấu trúc liên quan tới transformation.

### 8.2. Hạn chế và shortcut

Mô hình có thể học artifact của phép biến đổi. Ví dụ, rotation prediction trên ảnh tự nhiên có thể học đường chân trời hoặc vật thể thường hướng lên trên. Điều đó không nhất thiết tạo representation phù hợp cho mọi downstream tasks.

Với audio, thứ tự segment có thể bị đoán bằng âm lượng hoặc noise profile thay vì nội dung. Với chuỗi thời gian, đảo thời gian có thể tạo tín hiệu giả quá rõ và không phản ánh tác vụ dự báo.

Cần kiểm tra bằng augmentation khác, cân bằng metadata và baseline chỉ nhìn artifact.

## 9. Clustering và prototype-based learning

Một số phương pháp tạo pseudo-label bằng cách phân cụm representation.

Quy trình tổng quát:
1. Encoder tạo embedding cho mẫu.
2. Thuật toán clustering gán cluster ID.
3. Cluster assignment được dùng như pseudo-label.
4. Encoder được huấn luyện để dự đoán assignment hoặc nhất quán giữa các view.
5. Lặp lại embedding và clustering.

### 9.1. DeepCluster-style

Mô hình luân phiên giữa clustering embedding và huấn luyện classifier dự đoán cluster assignment. Cluster label không phải nhãn semantic do người gán; nó là pseudo-label được tạo từ representation hiện tại.

### 9.2. Prototype learning

Một tập prototype là các vector đại diện cho nhóm embedding. Mỗi view được gán xác suất vào prototype. Loss khuyến khích hai view của cùng mẫu có assignment nhất quán, đồng thời cân bằng việc sử dụng prototype.

### 9.3. Rủi ro

- Một cluster chiếm gần hết mẫu (collapse).
- Cluster phụ thuộc initialization.
- Pseudo-label nhiễu ở ranh giới cluster.
- Cluster phản ánh nguồn thu thập hoặc thiết bị thay vì semantic content.
- Số cluster không phù hợp cấu trúc dữ liệu.

Cần theo dõi cluster occupancy, entropy, stability qua seed và chất lượng downstream.

## 10. Redundancy reduction và chống collapse

Contrastive learning truyền thống dùng negative samples. Một số phương pháp giảm hoặc bỏ nhu cầu negative bằng cách ràng buộc tương quan giữa representation của hai view.

### 10.1. Invariance

Hai view của cùng mẫu nên tạo embedding tương đồng. Đây là thành phần khuyến khích invariance với augmentation.

### 10.2. Variance constraint

Mỗi chiều embedding cần giữ đủ phương sai trong batch. Nếu mọi mẫu có cùng vector, variance tiến về 0; variance regularization ngăn representation collapse.

### 10.3. Covariance constraint

Giảm tương quan dư thừa giữa các chiều embedding để mỗi chiều chứa thông tin bổ sung thay vì lặp lại cùng một tín hiệu.

### 10.4. Ví dụ phương pháp

- **Barlow Twins:** đưa cross-correlation matrix giữa hai view gần identity; đường chéo khuyến khích invariance, ngoài đường chéo giảm redundancy.
- **VICReg:** kết hợp invariance loss, variance regularization và covariance regularization.

Các phương pháp này không cần negative pairs theo cách InfoNCE truyền thống, nhưng vẫn cần augmentation hợp lý, batch đủ lớn và cấu hình ổn định.

## 11. Thiết kế pretext task cho ảnh

### 11.1. Masked image modeling

Chia ảnh thành patch, che một phần patch và yêu cầu decoder tái tạo pixel hoặc target latent. Ví dụ MAE sử dụng encoder trên visible patches và decoder tái tạo masked patches.

Các quyết định:
- Patch size.
- Mask ratio.
- Random/block masking.
- Pixel target hay normalized patch target.
- Decoder capacity.
- Resolution và multi-scale.

### 11.2. Contrastive image learning

Tạo hai crop/augmentation của cùng ảnh làm positive pair. Augmentation thường gồm:
- Random resized crop.
- Horizontal flip nếu không đổi nhãn.
- Color jitter.
- Blur.
- Solarization trong một số thiết lập.
- Grayscale hoặc thay đổi độ sáng phù hợp.

Cần thận trọng:
- Vertical flip có thể làm thay đổi ngữ nghĩa.
- Crop quá mạnh có thể bỏ vật thể chính.
- Color jitter quá mức có thể phá thông tin y tế hoặc viễn thám.
- Hai ảnh khác nhau có thể chứa cùng một đối tượng hoặc cùng lớp, tạo false negatives.

### 11.3. Local-global consistency

Một view toàn ảnh và các crop cục bộ có thể được huấn luyện để biểu diễn nhất quán ở cấp phù hợp. Cần phân biệt mục tiêu:
- Invariance toàn ảnh.
- Giữ thông tin vị trí.
- Tương quan giữa local patch và global context.

Nếu ép mọi crop phải giống toàn ảnh quá mạnh, mô hình có thể mất thông tin spatial/local.

## 12. Thiết kế pretext task cho văn bản

### 12.1. Masked language modeling

Chọn token positions, thay bằng mask hoặc biến thể corruption, dự đoán token gốc bằng cross-entropy:

\[
\mathcal L_{\mathrm{MLM}}
=-\sum_{i\in M}\log p_\theta(x_i\mid \tilde x).
\]

Mô hình dùng ngữ cảnh hai phía để khôi phục token. Đây là objective tiêu biểu cho encoder ngôn ngữ như BERT.

### 12.2. Causal language modeling

Dự đoán token kế tiếp từ các token trước đó:

\[
\mathcal L_{\mathrm{CLM}}
=-\sum_t\log p_\theta(x_t\mid x_{<t}).
\]

Đây là self-supervised objective autoregressive. Khác MLM, causal LM chỉ dùng ngữ cảnh trước vị trí dự đoán, phù hợp sinh chuỗi.

### 12.3. Sentence/document contrastive learning

Tạo hai view từ cùng câu/tài liệu bằng dropout, crop, span deletion hoặc paraphrase có kiểm soát. Contrastive loss học embedding ổn định.

Cần lưu ý:
- Cắt bỏ từ phủ định có thể đảo nghĩa.
- Xóa entity hoặc con số có thể làm hai view không còn tương đương.
- Hai câu cùng chủ đề không nhất thiết là positive.
- Document chunks từ cùng nguồn có thể tạo false negatives hoặc data leakage nếu split sai.

### 12.4. Denoising objectives

Corrupt văn bản bằng cách xóa, thay thế, hoán vị hoặc mask span rồi yêu cầu decoder khôi phục chuỗi gốc. BART-style denoising là ví dụ kết hợp encoder-decoder.

### 12.5. Tokenization và ngôn ngữ

Pretext task phụ thuộc tokenizer:
- Word-level, subword, byte hoặc character.
- Tỷ lệ mask tính theo token không tương đương tỷ lệ ký tự.
- Tiếng Việt có khoảng trắng giữa âm tiết; không đồng nhất whitespace token với từ vựng.
- Code, số, URL và tên riêng cần corruption policy phù hợp.

Cần giữ tokenizer và normalization giống nhau trong pretraining và downstream evaluation.

## 13. Thiết kế pretext task cho âm thanh

### 13.1. Masked acoustic modeling

Chia waveform hoặc latent sequence thành frame/chunk, mask một số vùng và dự đoán:
- Spectral features.
- Quantized latent targets.
- Teacher representations.
- Contextualized latent units.

wav2vec 2.0 là ví dụ học biểu diễn âm thanh bằng latent masking và contrastive quantized targets. Huấn luyện không cần transcript thủ công, nhưng vẫn có target tự tạo từ dữ liệu.

### 13.2. Contrastive audio learning

Positive pairs có thể là:
- Hai augmentation của cùng recording.
- Hai crop chồng lấn của cùng recording.
- Audio và text caption tương ứng trong multimodal corpus.
- Hai channel của cùng sự kiện nếu semantics được giữ.

Augmentation:
- Gain change.
- Additive noise.
- Reverberation.
- Time masking.
- Frequency masking trên spectrogram.
- Speed perturbation nhỏ nếu nội dung/nhãn vẫn ổn định.

Cần thận trọng khi pitch shift, time stretch hoặc channel mixing làm thay đổi danh tính người nói, âm sắc nhạc cụ hay đặc điểm sự kiện.

### 13.3. Predictive audio tasks

Dùng context của các frame trước để dự đoán latent frame tương lai. Mô hình học phonetic/temporal structure mà không cần transcript.

### 13.4. Kiểm soát recording leakage

Nếu hai crop từ cùng recording được chia qua train và test downstream, model có thể nhận diện speaker, background hoặc thiết bị. Split theo speaker/session/recording trước khi đánh giá transfer; không xem các crop tương quan là mẫu độc lập.

## 14. Thiết kế pretext task cho chuỗi thời gian

### 14.1. Masked time-series modeling

Che một số điểm hoặc block trong chuỗi, dự đoán giá trị bị che. Với multivariate series, có thể mask:
- Điểm rời rạc.
- Đoạn liên tục.
- Toàn bộ channel.
- Một nhóm sensor.
- Một vùng theo thời gian và biến.

Block masking thường buộc mô hình dùng ngữ cảnh xa hơn so với random point masking.

### 14.2. Temporal order và future prediction

Các task:
- Dự đoán đoạn nào xảy ra trước.
- Dự đoán latent ở horizon k.
- Dự đoán trạng thái tiếp theo.
- Phân biệt hai đoạn liền kề với hai đoạn không liên quan.
- Dự đoán chu kỳ hoặc phase khi target được định nghĩa hợp lý.

Không đảo thời gian một cách tùy tiện nếu downstream phụ thuộc hướng nhân quả.

### 14.3. Contrastive learning theo instance và time

Positive pairs có thể là hai crop từ cùng series hoặc cùng chu kỳ. Nhưng nếu hai đoạn cách xa thuộc hai regime khác nhau, coi chúng là positive có thể ép mô hình bỏ qua thay đổi quan trọng.

Có thể tạo positive theo:
- Cùng cửa sổ với augmentation nhỏ.
- Cùng thời điểm ở hai sensor đồng bộ.
- Cùng seasonal phase.
- Hai view của cùng event.

Negative samples nên tránh các đoạn có cùng event hoặc cùng pattern quan trọng nếu mục tiêu cần phân biệt instance với semantic class.

### 14.4. Dữ liệu thiếu và missingness

Masking có thể mô phỏng sensor dropout, nhưng phải phân biệt:
- Giá trị bị che có chủ đích cho pretext.
- Giá trị thực sự bị thiếu trong dữ liệu.
- Giá trị bằng 0 hợp lệ.
- Sensor ngừng hoạt động.

Dùng mask indicator riêng khi missingness mang thông tin. Không để mô hình dự đoán tương lai bằng feature đã được tính từ toàn chuỗi.

## 15. Thiết kế pretext task cho đồ thị

### 15.1. Masked node/edge attributes

Che feature node hoặc edge, yêu cầu GNN khôi phục thuộc tính từ neighborhood. Với thuộc tính rời rạc dùng cross-entropy; với thuộc tính liên tục dùng regression loss.

Ví dụ:
- Dự đoán loại nguyên tử.
- Dự đoán loại quan hệ.
- Khôi phục feature node.
- Dự đoán edge bị ẩn.

### 15.2. Context prediction

Học representation của node hoặc subgraph sao cho phản ánh ngữ cảnh xung quanh. Có thể dùng local-global consistency hoặc phân biệt node-context thật với context được lấy mẫu.

### 15.3. Graph contrastive learning

Tạo hai graph views từ cùng graph bằng:
- Node dropping.
- Edge perturbation.
- Feature masking.
- Subgraph sampling.
- Attribute corruption.

Hai view là positive nếu phép biến đổi giữ lại thuộc tính graph cần học. Xóa một edge quan trọng trong phân tử có thể làm thay đổi tính chất; xóa node trung tâm có thể phá graph semantics.

### 15.4. Structural leakage và identity

Nếu hai graph views vẫn giữ một ID hoặc metadata duy nhất, mô hình có thể ghép cặp bằng ID thay vì cấu trúc. Cần loại bỏ ID leakage hoặc kiểm tra baseline chỉ dùng ID.

Với temporal graph, edge được dùng tạo positive context phải có timestamp trước prediction origin.

## 16. Multimodal self-supervised learning

Khi có nhiều modality đồng bộ, có thể dùng một modality tạo target cho modality khác:
- Image và caption.
- Audio và transcript/caption.
- Video frame và audio segment.
- Sensor streams từ cùng thiết bị/sự kiện.

### 16.1. Cross-modal contrastive alignment

Encoder ảnh tạo \(z_i^{(v)}\), encoder văn bản tạo \(z_i^{(t)}\). Pair cùng mẫu là positive; các pair khác trong batch là candidate negatives.

Mục tiêu là đưa hai modality vào không gian chung. CLIP là ví dụ nổi bật của image-text contrastive pretraining.

### 16.2. Alignment không đồng nghĩa mọi modality có cùng thông tin

Một caption có thể chỉ mô tả một phần ảnh. Transcript có thể bỏ qua tiếng động nền. Sensor streams có thể đồng bộ nhưng đo các hiện tượng khác nhau.

Nếu ép embedding giống nhau hoàn toàn, mô hình có thể mất thông tin đặc thù modality. Có thể dùng shared-private representations hoặc loss kết hợp để giữ phần thông tin riêng.

### 16.3. Pairing noise

Cặp image-text hoặc audio-text có thể ghép sai, mô tả yếu hoặc lệch thời gian. Cần lọc theo quality score, kiểm tra timestamp và đánh giá robustness với noisy pairs.

## 17. Tạo pseudo-label và teacher targets

Ngoài target trực tiếp từ mask hoặc transform, có thể tạo target bằng mô hình teacher hoặc thuật toán không giám sát.

### 17.1. Teacher-student

Teacher tạo target representation hoặc soft pseudo-label; student học dự đoán target đó từ view khác.

Teacher có thể:
- Là bản sao EMA của student.
- Là model pretrained khác.
- Là clustering/prototype model.
- Là ensemble hoặc model lớn hơn.

### 17.2. EMA teacher

Cập nhật teacher parameters bằng exponential moving average:

\[
\theta_{\mathrm{teacher}}
\leftarrow
m\theta_{\mathrm{teacher}}
+(1-m)\theta_{\mathrm{student}}.
\]

EMA làm target thay đổi mượt hơn so với copy trực tiếp mỗi step. Momentum m thường được điều chỉnh theo lịch huấn luyện.

### 17.3. Pseudo-label noise

Teacher có thể sai, đặc biệt trên domain mới hoặc lớp hiếm. Cần:
- Confidence threshold hoặc uncertainty filtering.
- Consistency qua nhiều views.
- Class/cluster balance.
- Human audit trên mẫu đại diện nếu có thể.
- Theo dõi tỷ lệ pseudo-label bị đổi qua epochs.
- Không đánh giá pseudo-label quality bằng test labels trong lúc tuning.

Pseudo-labeling có thể khuếch đại bias ban đầu nếu model tự xác nhận các dự đoán sai.

## 18. Chọn loss và cân bằng nhiều pretext tasks

Một mô hình có thể tối ưu nhiều objective:

\[
\mathcal L_{\mathrm{total}}
=\lambda_1\mathcal L_{\mathrm{mask}}
+\lambda_2\mathcal L_{\mathrm{contrast}}
+\lambda_3\mathcal L_{\mathrm{predict}}
+\lambda_4\mathcal L_{\mathrm{regularize}}.
\]

Các hệ số \(\lambda_i\) điều chỉnh đóng góp từng loss.

### 18.1. Khác thang đo loss

MSE, cross-entropy và contrastive loss có thang giá trị khác nhau. Nếu cộng trực tiếp, một objective có thể chi phối gradient.

Cần kiểm tra:
- Giá trị loss từng thành phần.
- Gradient norm theo encoder.
- Tốc độ hội tụ.
- Downstream validation.
- Tính ổn định qua seed.

### 18.2. Loss weighting

Có thể dùng:
- Fixed weights được chọn trên validation.
- Schedule theo giai đoạn.
- Uncertainty-based weighting.
- Gradient balancing hoặc multi-task optimization.

Không tăng/giảm trọng số chỉ để làm đẹp test score. Xác định mục tiêu và protocol trước khi tuning.

### 18.3. Chọn task bổ sung nhau

Một objective mask có thể học local/context reconstruction; contrastive học invariance giữa views; predictive task học temporal dependency. Kết hợp có thể bổ sung nhưng cũng có thể xung đột.

Chạy ablation từng objective và từng augmentation để biết phần nào tạo cải thiện.

## 19. Thực hành PyTorch: contrastive loss cơ bản

Ví dụ sau minh họa NT-Xent cho batch gồm hai view của cùng B mẫu. Mỗi view của mẫu i là positive của view còn lại; các view khác là negatives.

~~~python
import torch
import torch.nn.functional as F

def nt_xent_loss(z_view_a, z_view_b, temperature=0.2):
    """
    z_view_a, z_view_b: tensors with shape (batch, embedding_dim)
    """
    if z_view_a.shape != z_view_b.shape:
        raise ValueError("Two views must have the same shape")

    batch_size = z_view_a.shape[0]
    if batch_size < 2:
        raise ValueError("Use at least two examples per batch")

    z_a = F.normalize(z_view_a, dim=1)
    z_b = F.normalize(z_view_b, dim=1)
    representations = torch.cat([z_a, z_b], dim=0)

    logits = representations @ representations.T
    logits = logits / temperature

    # Không cho một embedding tự so sánh với chính nó.
    diagonal = torch.eye(
        2 * batch_size,
        device=logits.device,
        dtype=torch.bool,
    )
    logits = logits.masked_fill(diagonal, float("-inf"))

    # Positive của i ở nửa batch còn lại.
    targets = (
        torch.arange(2 * batch_size, device=logits.device)
        + batch_size
    ) % (2 * batch_size)

    return F.cross_entropy(logits, targets)


batch_size = 32
embedding_dim = 128
z1 = torch.randn(batch_size, embedding_dim, requires_grad=True)
z2 = torch.randn(batch_size, embedding_dim, requires_grad=True)

loss = nt_xent_loss(z1, z2, temperature=0.2)
loss.backward()

print("loss:", float(loss))
~~~

Đây là bản minh họa đầy đủ ở mức batch, chưa tối ưu memory cho batch rất lớn và chưa xử lý multi-positive/false-negative filtering. Trong distributed training, cần xác định embeddings từ các worker khác có được gather làm negatives hay không.

### 19.1. Encoder và projector

~~~python
import torch
from torch import nn

class SmallEncoder(nn.Module):
    def __init__(self, input_dim, hidden_dim=256, projection_dim=128):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )
        self.projector = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, projection_dim),
        )

    def forward(self, x):
        features = self.encoder(x)
        projection = self.projector(features)
        return features, projection
~~~

Trong nhiều contrastive pipelines, loss được tính trên projection z, còn downstream tasks dùng representation h từ encoder. Cần báo rõ vector nào được dùng khi đánh giá.

## 20. Thực hành PyTorch: masked feature reconstruction

Ví dụ sau dùng vector feature liên tục để minh họa masking. Nó không phải BERT hay MAE hoàn chỉnh; mục tiêu là thể hiện cách tạo mask, đưa mask indicator vào model và chỉ tính loss ở vị trí bị che.

~~~python
import torch
from torch import nn
import torch.nn.functional as F

class MaskedFeatureModel(nn.Module):
    def __init__(self, feature_dim, hidden_dim=128):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(feature_dim * 2, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, feature_dim),
        )

    def forward(self, values, mask):
        visible = values.masked_fill(mask, 0.0)
        model_input = torch.cat(
            [visible, mask.float()],
            dim=-1,
        )
        return self.network(model_input)


def masked_reconstruction_loss(prediction, target, mask):
    if not mask.any():
        raise ValueError("Mask must select at least one value")
    return F.mse_loss(prediction[mask], target[mask])


batch_size = 16
feature_dim = 40
values = torch.randn(batch_size, feature_dim)

mask = torch.rand(batch_size, feature_dim) < 0.3
model = MaskedFeatureModel(feature_dim)

prediction = model(values, mask)
loss = masked_reconstruction_loss(prediction, values, mask)
loss.backward()

print("masked loss:", float(loss))
~~~

Với feature categorical, dùng mask token và cross-entropy. Với chuỗi thời gian, mask theo block; với ảnh, mask theo patch; với graph, mask node/edge attributes. Cấu trúc mask phải phù hợp modality.

## 21. Đánh giá representation đã học

Pretext loss chỉ cho biết mô hình giải được proxy task đến mức nào. Muốn biết representation có hữu ích hay không, cần đánh giá trên downstream tasks và protocol độc lập.

### 21.1. Linear probing

1. Đóng băng encoder.
2. Trích embedding cho dữ liệu downstream.
3. Huấn luyện một linear classifier/regressor trên embedding.
4. Đánh giá trên test downstream.

Linear probe đo mức độ thông tin của representation có thể được khai thác bằng một head đơn giản. Nó không đo hết tiềm năng khi fine-tune encoder.

### 21.2. k-NN evaluation

Lưu embedding của train samples. Với mỗi test embedding, tìm k hàng xóm gần nhất và dự đoán từ labels của neighbors. Cách này kiểm tra cấu trúc lân cận trong representation space mà không cần huấn luyện classifier phức tạp.

### 21.3. Fine-tuning

Cho phép cập nhật một phần hoặc toàn bộ encoder bằng nhãn downstream. Cần so:
- Linear probe.
- Partial fine-tuning.
- Full fine-tuning.
- Fine-tuning với lượng nhãn khác nhau.

### 21.4. Few-shot và transfer

Đánh giá khi chỉ có ít nhãn hoặc chuyển sang domain/task khác. Representation tốt có thể giảm lượng nhãn cần thiết, nhưng kết quả phụ thuộc similarity giữa pretraining và downstream distributions.

### 21.5. Robustness và calibration

Kiểm tra:
- Domain shift.
- Noise/corruption.
- Missing features.
- OOD samples.
- Calibration và uncertainty.
- Fairness/quality slices phù hợp.

Không kết luận representation tốt chỉ từ một benchmark hoặc một seed.

### 21.6. Không so sánh trực tiếp pretext loss khác loại

MSE trên pixel, cross-entropy token và InfoNCE có thang đo, target và số candidate khác nhau. Giá trị loss nhỏ hơn không có nghĩa representation tốt hơn. So sánh bằng downstream protocol thống nhất, cùng dữ liệu, cùng split và ngân sách tuning.

## 22. Thiết kế thí nghiệm và ablation

Một nghiên cứu pretext task nên kiểm tra từng giả định chính.

### 22.1. Ablation task

So sánh:
- Masked reconstruction.
- Contrastive.
- Predictive.
- Transformation prediction.
- Kết hợp hai hoặc nhiều objective.

### 22.2. Ablation augmentation

Thay đổi từng augmentation:
- Bỏ color jitter/noise/time masking.
- Thay crop size.
- Thay mask ratio.
- Thay số view.
- Thay temporal span.
- Thay graph edge-drop rate.

Mục tiêu là xác định augmentation nào thực sự có ích và augmentation nào tạo shortcut hoặc phá semantics.

### 22.3. Ablation architecture và loss

- Encoder nhỏ/lớn.
- Projector có/không.
- Prediction head capacity.
- Temperature.
- Batch size/queue.
- Loss weighting.
- Teacher EMA momentum.
- Mask ratio và target type.

### 22.4. Kiểm soát ngân sách

Công bố:
- Số mẫu và số epochs/steps.
- Compute/GPU hours.
- Batch size và effective batch size.
- Model parameters.
- Pretraining data volume.
- Số seed.
- Hyperparameter search budget.
- Downstream labels được dùng.

Một phương pháp có nhiều compute hơn không nên được kết luận tốt hơn chỉ dựa vào score mà không công bố ngân sách.

## 23. Data leakage và chất lượng dữ liệu trong SSL

Không có nhãn thủ công không có nghĩa pipeline không thể leakage.

### 23.1. Split trước khi tạo view

Nếu hai augmentation views của cùng một mẫu gốc bị chia qua train và test, representation có thể ghi nhớ nội dung gốc. Hãy split theo source/sample/entity trước rồi mới tạo views.

### 23.2. Temporal leakage

Với chuỗi thời gian hoặc graph động:
- Dùng cutoff theo thời điểm.
- Chỉ tạo feature từ thông tin có tại origin.
- Không dùng target tương lai trong normalization hoặc augmentation.
- Lưu timestamp của dữ liệu và nguồn dự báo.

### 23.3. Near-duplicate và source leakage

Web documents, ảnh, audio clips hoặc graph snapshots có thể là bản sao/biến thể của cùng nguồn. Cần group split theo source hoặc entity khi mục tiêu là generalization sang nguồn mới.

### 23.4. Unlabeled test data

Một số benchmark cho phép transductive unsupervised adaptation trên input test không nhãn; số khác yêu cầu inductive evaluation với test data hoàn toàn chưa được dùng trước. Cần đọc protocol và công bố rõ pretraining corpus có bao gồm test inputs hoặc bản sao của chúng không.

Không âm thầm dùng test inputs để pretrain nếu benchmark không cho phép.

### 23.5. Privacy và dữ liệu nhạy cảm

Dữ liệu chưa gán nhãn vẫn có thể chứa thông tin cá nhân, bí mật doanh nghiệp hoặc nội dung nhạy cảm. Cần kiểm soát quyền sử dụng, retention, access và khả năng ghi nhớ dữ liệu. SSL không tự động loại bỏ privacy risk chỉ vì không có label.

## 24. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Pretext accuracy cao nhưng downstream kém | Task quá dễ hoặc shortcut | Thử linear probe và augmentation khác |
| Contrastive loss không giảm | Positive pairs không nhất quán, temperature/batch chưa phù hợp | Xem similarity positive/negative và gradient |
| Embeddings collapse | Mọi mẫu có representation gần như giống nhau | Theo dõi variance, rank và pairwise similarity |
| False negatives nhiều | Negative có cùng semantics | Multi-positive hoặc lọc candidate hợp lệ |
| Masked loss thấp nhưng feature nghèo | Mask dễ, decoder quá mạnh hoặc local interpolation | Tăng block mask, đánh giá encoder |
| Model học thiết bị thay vì nội dung | Source/device shortcut | Group split theo thiết bị/nguồn |
| Pseudo-label dao động mạnh | Teacher không ổn định hoặc cluster không rõ | Theo dõi assignment consistency |
| Representation không transfer | Pretext objective lệch downstream | Thử task khác và nhiều downstream domains |
| Train tốt, test domain mới kém | Distribution shift | Slice theo source/domain/time |
| SSL score bất thường cao | Test input/near-duplicate đã vào pretraining | Audit corpus và split |
| Multi-task loss bị một nhánh chi phối | Scale/gradient imbalance | Theo dõi loss và gradient norms |
| Audio/time-series task học timestamp | Metadata shortcut | Loại timestamp hoặc kiểm tra baseline metadata-only |

## 25. Bài tập tự kiểm tra

### Bài 1 — Chọn pretext task cho ảnh

Một tập ảnh sản phẩm chưa có nhãn. Downstream task là phân loại loại sản phẩm và phát hiện lỗi bề mặt nhỏ.

1. Đề xuất một masked task và một contrastive task.
2. Nêu augmentation có thể giữ semantics.
3. Nêu một augmentation có nguy cơ xóa lỗi bề mặt cần phát hiện.

### Bài 2 — Positive và false negative

Một batch có hai ảnh khác nhau của cùng một giống chim. Contrastive pipeline xem chúng là negative vì khác image ID.

1. Vì sao đây có thể là false negative?
2. Nó tác động thế nào đến representation?
3. Đề xuất một cách giảm vấn đề khi không có nhãn lớp.

### Bài 3 — Masked language modeling

Một câu được mask token “không” trong câu “sản phẩm này không an toàn”.

1. Vì sao token bị mask có ý nghĩa lớn?
2. MLM tạo target thế nào?
3. Tại sao augmentation xóa ngẫu nhiên từ phủ định có thể phá semantics nếu dùng làm positive view?

### Bài 4 — Predictive learning cho chuỗi thời gian

Một sensor có chu kỳ ngày và tuần. Bạn muốn học representation cho dự báo nhu cầu 24 giờ tới.

1. Đề xuất một temporal pretext task.
2. Chọn mask pattern hoặc future horizon.
3. Nêu một dạng temporal leakage cần tránh.

### Bài 5 — Contrastive loss

Một batch có B=4 mẫu và hai view mỗi mẫu.

1. Có bao nhiêu embedding sau khi ghép hai view?
2. Với mỗi anchor, có bao nhiêu positive được chỉ định trong NT-Xent cơ bản?
3. Có bao nhiêu candidate còn lại ngoài anchor trong denominator?
4. Vì sao batch lớn hơn có thể vừa hữu ích vừa rủi ro?

### Bài 6 — Graph self-supervised

Một graph hóa học được tạo hai view bằng cách drop ngẫu nhiên 30% edge.

1. Vì sao augmentation này có thể phá nhãn/thuộc tính phân tử?
2. Đề xuất một graph augmentation an toàn hơn.
3. Nêu cách kiểm tra graph views còn giữ cấu trúc cần thiết.

### Bài 7 — Đánh giá representation

Một encoder có pretext loss thấp hơn encoder khác nhưng linear probe thấp hơn.

1. Có thể kết luận encoder thứ nhất tốt hơn không?
2. Nên đánh giá thêm những gì?
3. Vì sao pretext loss khác loại không so sánh trực tiếp được?

### Bài 8 — Thiết kế thí nghiệm

Bạn có 10 triệu audio clips chưa gán nhãn và một tập downstream nhỏ có transcript.

Hãy thiết kế protocol gồm:
- Pretext task và augmentation.
- Split theo speaker/recording.
- Cách tiền huấn luyện.
- Linear probe/fine-tuning.
- Ablation và metric.
- Kiểm tra leakage và privacy.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Có thể dùng masked patch reconstruction hoặc teacher-latent prediction; contrastive dùng hai crop/augmentation của cùng ảnh làm positive. Giữ crop đủ vùng, thay đổi ánh sáng vừa phải và flip nếu hướng không mang ý nghĩa. Crop quá mạnh, blur hoặc downsample nặng có thể xóa lỗi bề mặt nhỏ. Cần kiểm tra downstream defect detection riêng.

**Bài 2.** Hai ảnh khác ID nhưng cùng semantic class nên có thể là false negative. Loss đẩy embedding cùng lớp ra xa, làm representation phân mảnh theo instance. Có thể dùng multi-positive từ cluster pseudo-label, debiased contrastive objective hoặc semantic grouping được xác minh; cần theo dõi false-negative rate.

**Bài 3.** “Không” đảo nghĩa câu nên là token quan trọng. MLM thay token theo corruption policy rồi tính cross-entropy dự đoán token gốc tại vị trí mask. Nếu xóa từ phủ định trong positive augmentation, hai view không còn tương đương về ý nghĩa, làm objective ép representation bỏ qua polarity.

**Bài 4.** Có thể mask block thời gian rồi dự đoán latent/giá trị bị che hoặc dùng context quá khứ dự đoán latent 1–24 bước tới. Chọn block đủ dài để cần ngữ cảnh chu kỳ, có thể thêm calendar features nếu biết tại origin. Tránh scaler/rolling features fit trên toàn chuỗi hoặc đưa giá trị sau forecast origin vào input.

**Bài 5.** Có 8 embeddings. Mỗi anchor có một positive được chỉ định trong NT-Xent cơ bản. Sau khi loại anchor, denominator có 7 candidates: một positive và sáu negatives. Batch lớn cung cấp nhiều negatives nhưng tăng memory/compute và có thể tăng false negatives.

**Bài 6.** Một edge có thể là liên kết hóa học quan trọng; drop edge có thể đổi cấu trúc và tính chất. Có thể dùng atom feature masking, bond attribute masking hoặc edge perturbation có điều kiện theo chemistry. Kiểm tra valence, connected components, motif retention và downstream property consistency.

**Bài 7.** Không. Pretext loss khác loại hoặc khác thang đo. Cần linear probe, k-NN, fine-tuning, few-shot transfer, robustness và nhiều seed trên cùng downstream split. Chỉ so trực tiếp pretext loss khi objective, target, normalization và protocol tương đương.

**Bài 8.** Split theo speaker/recording trước khi tạo crop/view; giữ downstream test độc lập và audit duplicate audio. Thử masked latent prediction hoặc contrastive views với gain/noise/reverb/time masking nhẹ. Tiền huấn luyện encoder trên train unlabeled clips, sau đó linear probe và fine-tune trên transcript train. Ablation augmentation, mask ratio, objective và model size; báo WER/CER, performance theo speaker/device/noise, latency và compute. Kiểm tra test audio có trong pretraining corpus không, quyền sử dụng dữ liệu và rủi ro ghi nhớ nội dung.

## 26. Checklist trước khi chạy self-supervised pretraining

- [ ] Downstream tasks và thông tin cần giữ trong representation đã được xác định.
- [ ] Pretext task có target tự tạo rõ ràng từ dữ liệu.
- [ ] Đơn vị học (sample, patch, token, frame, node, graph, pair) được định nghĩa.
- [ ] Augmentation giữ semantics cần thiết cho downstream.
- [ ] Đã kiểm tra shortcut bằng baseline đơn giản hoặc ablation.
- [ ] Mask ratio/pattern hoặc positive/negative construction có lý do.
- [ ] False negatives và pseudo-label noise được xem xét.
- [ ] Encoder, projector, decoder/teacher và loss được mô tả.
- [ ] Loss scales và gradient contributions được theo dõi nếu multi-task.
- [ ] Collapse được kiểm tra bằng variance/representation diagnostics.
- [ ] Train/validation/test split theo source/entity/time trước khi tạo views.
- [ ] Test inputs chỉ được dùng nếu benchmark cho phép transductive pretraining.
- [ ] Normalization, tokenizer và preprocessing fit trên train theo protocol.
- [ ] Dữ liệu đa modality được đồng bộ và pairing quality được kiểm tra.
- [ ] Pretraining corpus có provenance và quyền sử dụng phù hợp.
- [ ] Linear probe, k-NN, fine-tuning và transfer được đánh giá.
- [ ] Metric downstream, robustness và slice metrics được công bố.
- [ ] Có ablation task, augmentation, loss và model size.
- [ ] Compute, data volume, epochs/steps, batch size và seeds được ghi lại.
- [ ] Encoder checkpoint, tokenizer/feature pipeline và config được version hóa.

## Kết luận

Pretext task biến cấu trúc sẵn có trong dữ liệu chưa gán nhãn thành tín hiệu huấn luyện. Masked modeling dự đoán phần bị che; contrastive learning kéo các view cùng mẫu lại gần và phân biệt chúng với candidate khác; predictive learning khai thác quan hệ thời gian; transformation prediction, clustering, prototype và redundancy reduction tạo các dạng supervision tự động khác. Những objective này có thể áp dụng cho ảnh, văn bản, âm thanh, chuỗi thời gian, đồ thị và dữ liệu đa modality.

Chất lượng self-supervised learning phụ thuộc vào cách tạo target và giả định augmentation. Task quá dễ có thể tạo shortcut; task quá khó hoặc false negatives có thể làm tín hiệu nhiễu; mask hoặc transformation sai có thể phá semantics. Vì vậy, cần split dữ liệu đúng trước khi tạo views, kiểm soát leakage, theo dõi collapse và đánh giá encoder bằng downstream tasks như linear probing, k-NN, fine-tuning và transfer. Pretext loss chỉ là tín hiệu trong quá trình học; giá trị của representation phải được xác nhận bằng kết quả trên tác vụ thực tế và protocol có thể tái lập.
