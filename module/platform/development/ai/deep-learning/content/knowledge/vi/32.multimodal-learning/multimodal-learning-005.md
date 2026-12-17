# Học tương phản trên các cặp dữ liệu đa phương thức

## 1. Học biểu diễn từ những dữ liệu đi cùng nhau

Học tương phản đa phương thức (multimodal contrastive learning) học cách đặt những dữ liệu mô tả cùng một nội dung gần nhau trong một không gian biểu diễn chung. Một ảnh và caption mô tả ảnh đó là một cặp positive; một đoạn âm thanh và câu mô tả sự kiện âm thanh cũng có thể là một cặp positive. Những cặp không tương ứng được dùng làm negative theo một quy tắc lấy mẫu đã xác định.

Mục tiêu không phải ghép từng pixel với từng từ hoặc từng mẫu âm thanh với từng token. Thay vào đó, mỗi modality có encoder riêng, sau đó projection head đưa feature về cùng một embedding space. Hàm loss khuyến khích embedding của cặp đúng có similarity cao hơn các cặp không khớp trong batch.

CLIP là ví dụ nổi tiếng của cách tiếp cận này: image encoder và text encoder được huấn luyện đối chiếu trên các cặp ảnh-văn bản. Cùng nguyên lý có thể áp dụng cho audio-text, video-text, sensor-text hoặc những modality khác nếu dữ liệu có quan hệ ghép cặp đáng tin cậy.

Chất lượng học phụ thuộc mạnh vào dữ liệu ghép cặp, định nghĩa positive/negative, batch construction, temperature và evaluation protocol. Một caption có thể mô tả đúng ảnh nhưng không nhắc đến mọi đối tượng; hai ảnh khác nhau có thể cùng thể hiện một khái niệm; hai đoạn âm thanh có thể cùng chứa một sự kiện. Vì thế, negative được tạo tự động từ batch đôi khi thực chất là false negative.

Trong chương **Học đa phương thức** của module **AI_DEEP_LEARNING**, bài học này tập trung vào học tương phản trên các cặp dữ liệu đa phương thức. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Học tương phản chỉ học được quan hệ mà dữ liệu và quy tắc ghép cặp cung cấp. Cặp positive sai, negative giả hoặc split bị leakage có thể tạo embedding đẹp trên training metrics nhưng kém hữu ích khi triển khai.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích positive pairs, negative pairs và batch-based contrastive learning.
- Mô tả dual encoders, projection heads và shared embedding space.
- Dẫn xuất InfoNCE và symmetric contrastive loss kiểu CLIP.
- Giải thích vai trò của temperature và in-batch negatives.
- Nhận diện false negatives, duplicate pairs và label granularity mismatch.
- Biết khi nào cần multi-positive objectives hoặc hard-negative mining.
- Xây dựng baseline PyTorch cho image-text contrastive learning.
- Đánh giá bằng retrieval, zero-shot classification và modality-specific metrics.
- Thiết kế split và sampling tránh leakage, đồng thời kiểm tra alignment theo subgroup.

## 2. Thiết lập cặp dữ liệu đa phương thức

### 2.1. Các modality và cặp tương ứng

| Modality A | Modality B | Ví dụ positive pair |
| --- | --- | --- |
| Ảnh | Văn bản | Ảnh sản phẩm và mô tả sản phẩm |
| Âm thanh | Văn bản | Bản ghi tiếng còi xe và caption “tiếng còi xe” |
| Video | Văn bản | Clip ngắn và mô tả hành động |
| Ảnh | Âm thanh | Khung hình và âm thanh đồng bộ của cùng sự kiện |
| Chuỗi thời gian | Văn bản | Đoạn sensor và ghi chú sự kiện đã xảy ra |
| Đồ thị | Văn bản | Subgraph và mô tả quan hệ giữa các node |

“Cùng một file” chưa chắc là positive tốt. Ví dụ, video có nhiều cảnh nhưng caption chỉ nói một cảnh; cửa sổ sensor có thể lệch thời gian so với log sự kiện; mô tả đồ thị có thể chỉ nói một subgraph trong toàn graph. Cần xác định đơn vị ghép cặp: file, clip, frame, cửa sổ thời gian, entity, document hay subgraph.

### 2.2. Định nghĩa cặp positive

Gọi tập dữ liệu có \(N\) cặp đã ghép:

\[
\mathcal D=\{(x_i^{(a)},x_i^{(b)})\}_{i=1}^{N}.
\]

Hai phần tử trong một cặp được xem là positive theo quan hệ đã định nghĩa. Quan hệ đó có thể là cùng nguồn/entity, đồng bộ thời gian/không gian, một modality mô tả modality còn lại, cùng nhãn ngữ nghĩa ở mức chi tiết đã chọn hoặc cùng sự kiện được ghi nhận bằng hai sensor.

Các định nghĩa này không tương đương. “Cùng entity” có thể quá rộng nếu entity có nhiều trạng thái; “cùng lớp” có thể quá rộng nếu cần phân biệt instance; “đồng bộ thời gian” có thể sai nếu timestamp lệch hoặc event có độ trễ.

### 2.3. Positive không nhất thiết là bản sao

Ảnh và caption có thể biểu đạt cùng nội dung bằng các tín hiệu khác nhau. Caption có thể bỏ qua màu nền, góc chụp hoặc đối tượng phụ. Audio-text có thể mô tả sự kiện mà không tái hiện chính xác waveform. Mục tiêu học là tìm các đặc trưng tương ứng về ngữ nghĩa, không buộc hai modality giống nhau ở mọi chi tiết.

### 2.4. Granularity và mức tương ứng

Trước khi huấn luyện, hãy xác định mô hình cần học:

- **Instance-level:** ghép đúng ảnh với đúng caption hoặc đúng recording.
- **Event-level:** các quan sát khác nhau của cùng một sự kiện.
- **Class-level:** các mẫu cùng thuộc một lớp.
- **Temporal-level:** frame/segment tương ứng với một đoạn thời gian.
- **Entity-level:** nhiều modality cùng nói về một entity.

Nếu mục tiêu là instance retrieval, ghép mọi ảnh cùng lớp thành positive có thể làm mất khả năng phân biệt instance. Nếu mục tiêu là class-level zero-shot recognition, nhiều ảnh cùng lớp có thể cần được xem là positive theo class semantics.

## 3. Dual-encoder architecture

### 3.1. Encoder riêng cho từng modality

Với hai modality \(a,b\), dùng hai encoder:

\[
h_i^{(a)}=f_{\theta_a}(x_i^{(a)}),\qquad
h_i^{(b)}=g_{\theta_b}(x_i^{(b)}).
\]

Encoder có thể là CNN/ViT cho ảnh, Transformer hoặc language model cho văn bản, audio CNN/Transformer cho âm thanh, temporal Transformer cho chuỗi thời gian hoặc GNN cho đồ thị.

### 3.2. Projection heads

Hai encoder thường có output dimensions khác nhau. Projection heads ánh xạ chúng về cùng dimension \(d\):

\[
u_i=W_a h_i^{(a)}+b_a,\qquad
v_i=W_b h_i^{(b)}+b_b.
\]

Có thể dùng MLP thay linear projection. Sau đó L2-normalize:

\[
z_i^{(a)}=\frac{u_i}{\|u_i\|_2},\qquad
z_i^{(b)}=\frac{v_i}{\|v_i\|_2}.
\]

Khi embedding đã chuẩn hóa, cosine similarity bằng inner product:

\[
s_{ij}=(z_i^{(a)})^\top z_j^{(b)}.
\]

Projection head giúp encoder giữ representation tổng quát hơn trong khi embedding contrastive được tối ưu cho alignment. Có nên dùng projection output hay encoder pooled feature cho downstream task cần được kiểm tra thực nghiệm.

### 3.3. Shared embedding space

Hai modality không cần cùng kiến trúc hoặc cùng input shape. Chúng chỉ cần được chiếu vào không gian mà similarity có ý nghĩa cho tác vụ đã chọn. Image-to-text retrieval dùng image embedding truy vấn text embeddings và ngược lại; zero-shot classification so image embedding với text embeddings của class prompts.

### 3.4. Pretraining và fine-tuning

Có thể khởi tạo encoder từ random initialization, image pretraining, language-model pretraining, audio self-supervised pretraining hoặc encoder đa phương thức đã được huấn luyện trước.

Fine-tuning cả hai encoder cho phép alignment sâu hơn nhưng tốn compute và có thể làm mất một phần năng lực pretrained. Freeze một encoder giúp ổn định hoặc giảm chi phí, nhưng giới hạn khả năng điều chỉnh hai modality. Nên so sánh frozen, partial fine-tuning và full fine-tuning.

## 4. Positive pairs, negative pairs và in-batch negatives

### 4.1. Ma trận similarity trong batch

Với batch gồm \(B\) cặp đúng, tính embeddings đã chuẩn hóa:

\[
Z^{(a)}\in\mathbb R^{B\times d},\qquad
Z^{(b)}\in\mathbb R^{B\times d}.
\]

Ma trận similarity:

\[
S=Z^{(a)}(Z^{(b)})^\top\in\mathbb R^{B\times B}.
\]

Phần tử \(S_{ij}\) đo similarity giữa modality A của mẫu \(i\) và modality B của mẫu \(j\). Nếu batch là one-to-one và thứ tự hai modality khớp, đường chéo \(S_{ii}\) là positive; phần tử ngoài đường chéo được dùng làm negatives.

### 4.2. In-batch negatives

Trong batch có \(B\) cặp, mỗi anchor ở modality A có một positive tương ứng và \(B-1\) ứng viên negative ở modality B. Tương tự theo chiều B-to-A.

Ưu điểm:

- Không cần lưu một negative dataset riêng.
- Mỗi batch tự tạo nhiều negative candidates.
- Dễ triển khai bằng ma trận similarity và cross-entropy.
- Có thể tận dụng batch lớn để tăng số ứng viên đối chiếu.

Nhược điểm:

- Negative trong batch có thể là positive về ngữ nghĩa.
- Batch nhỏ cung cấp ít negative candidates.
- Batch composition ảnh hưởng mạnh đến độ khó.
- Dữ liệu duplicate hoặc cùng entity có thể làm nhãn đường chéo sai.

### 4.3. False negatives

False negative là cặp bị gán negative dù thực tế có quan hệ tương ứng. Ví dụ, hai ảnh khác nhau đều chụp cùng một loại xe trong khi task muốn học class-level semantics; hai caption khác câu chữ nhưng cùng mô tả một ảnh; hai bản ghi âm cùng chứa tiếng còi xe; hai cửa sổ thời gian khác nhau nhưng cùng phản ánh một operating event; hoặc hai subgraphs khác node IDs nhưng biểu diễn cùng motif/ngữ nghĩa.

False negatives khiến mô hình đẩy những embedding đáng lẽ gần nhau ra xa. Mức độ nghiêm trọng phụ thuộc định nghĩa retrieval/task và granularity của positive.

### 4.4. Duplicate và group-aware batching

Trước khi dùng diagonal labels, kiểm tra duplicate file/hash và near-duplicate; cùng entity, subject, video, session hoặc event; nhiều caption cho cùng một asset; các cặp được tạo từ cửa sổ chồng lấn; và các mẫu có quan hệ ngữ nghĩa theo taxonomy.

Nếu một batch có nhiều positive cho một anchor, không nên ép chỉ một phần tử trên đường chéo là positive. Dùng positive mask hoặc sampler đảm bảo batch không chứa các duplicate gây nhãn sai.

## 5. InfoNCE và contrastive objective

### 5.1. Softmax probability cho một anchor

Với anchor \(z_i^{(a)}\), xác suất chọn đúng paired sample \(z_i^{(b)}\) trong batch:

\[
p(i\mid i)=
\frac{\exp(s_{ii}/\tau)}
{\sum_{j=1}^{B}\exp(s_{ij}/\tau)},
\]

trong đó \(\tau>0\) là temperature.

### 5.2. A-to-B InfoNCE

Cross-entropy theo hàng:

\[
\boxed{
\mathcal L_{a\rightarrow b}
=-\frac1B\sum_{i=1}^{B}
\log
\frac{\exp(s_{ii}/\tau)}
{\sum_{j=1}^{B}\exp(s_{ij}/\tau)}.
}
\]

Loss làm tăng xác suất của positive so với tất cả candidate B trong batch.

### 5.3. B-to-A InfoNCE

Đổi vai trò anchor và candidate:

\[
\boxed{
\mathcal L_{b\rightarrow a}
=-\frac1B\sum_{i=1}^{B}
\log
\frac{\exp(s_{ii}/\tau)}
{\sum_{j=1}^{B}\exp(s_{ji}/\tau)}.
}
\]

### 5.4. Symmetric contrastive loss

CLIP-style objective thường lấy trung bình hai hướng:

\[
\boxed{
\mathcal L_{\mathrm{sym}}
=\frac12\left(
\mathcal L_{a\rightarrow b}
+\mathcal L_{b\rightarrow a}
\right).
}
\]

Tối ưu cả hai hướng giúp embedding của A truy vấn B và embedding của B truy vấn A cùng được giám sát. Với một số tác vụ chỉ cần retrieval một chiều, có thể chọn directional loss; cần ghi rõ lựa chọn.

### 5.5. Logits và target labels

Định nghĩa logits:

\[
L_{ij}=\frac{s_{ij}}{\tau}.
\]

Với batch one-to-one, target index cho cả hai hướng là:

\[
y_i=i,\qquad i=0,\ldots,B-1.
\]

Do đó, có thể dùng cross-entropy với logits \(L\) và \(L^\top\). Đây là lý do CLIP-style loss có thể triển khai ngắn gọn mà vẫn tính đủ hai hướng.

### 5.6. InfoNCE không phải binary classification độc lập

Mỗi anchor được đánh giá bằng một softmax trên candidate set. Xác suất positive phụ thuộc các negatives còn lại trong batch; do đó loss thay đổi theo batch composition và số candidates. Không diễn giải logits như xác suất độc lập của từng cặp nếu chưa có calibration thích hợp.

## 6. Temperature và logit scale

### 6.1. Vai trò của temperature

Temperature \(\tau\) điều chỉnh độ sắc của softmax:

- \(\tau\) nhỏ làm chênh lệch similarity được khuếch đại, phân phối softmax sắc hơn.
- \(\tau\) lớn làm logits mềm hơn, xác suất phân bố đều hơn.

Temperature ảnh hưởng gradient và độ khó tối ưu. Quá thấp có thể khiến một số negatives chi phối gradient và training nhạy với outliers; quá cao có thể làm tín hiệu phân biệt yếu.

### 6.2. Learnable logit scale

Một số mô hình học hệ số scale \(a\):

\[
L_{ij}=a\,s_{ij},\qquad a=\exp(\gamma).
\]

Tương đương temperature hiệu dụng \(\tau=1/a\). Học \(\gamma\) giúp mô hình điều chỉnh độ sắc logits; cần giới hạn scale để tránh tăng không kiểm soát và theo dõi giá trị trong training.

### 6.3. Chuẩn hóa embedding

Nếu không L2-normalize, dot product phụ thuộc cả góc lẫn norm. Mô hình có thể tăng norm để tăng logits mà không cải thiện hướng ngữ nghĩa. Normalization làm similarity gần với cosine và giúp temperature có ý nghĩa dễ kiểm soát hơn.

## 7. Multi-positive contrastive learning

### 7.1. Khi một anchor có nhiều positives

Trong dữ liệu thực, một ảnh có thể có nhiều caption; một caption có thể mô tả nhiều ảnh; một sự kiện có nhiều đoạn audio; một entity có nhiều quan sát. Khi đó positive set của anchor \(i\) là:

\[
\mathcal P(i)=\{j:\;m_{ij}=1\},
\]

với \(m_{ij}\) là positive mask.

### 7.2. Positive-set objective

Một cách tổng quát là tối đa hóa tổng xác suất khối lượng dành cho positive set:

\[
\mathcal L_i=
-\log
\frac{\sum_{j\in\mathcal P(i)}\exp(L_{ij})}
{\sum_{j=1}^{B}\exp(L_{ij})}.
\]

Viết bằng log-sum-exp:

\[
\mathcal L_i=
\operatorname{LSE}_{j}(L_{ij})
-\operatorname{LSE}_{j\in\mathcal P(i)}(L_{ij}).
\]

Objective này khuyến khích tổng probability của các positives tăng. Nó không nhất thiết buộc mọi positive có probability bằng nhau; nếu cần phân bổ đều giữa positives, có thể dùng objective khác như average log-probability trên từng positive.

### 7.3. Symmetric multi-positive loss

Với positive mask \(M\), chiều A-to-B dùng \(M\); chiều B-to-A dùng \(M^\top\). Cần bảo đảm mỗi anchor có ít nhất một positive. Nếu có anchor không có positive, bỏ anchor đó khỏi loss hoặc sửa batch construction.

### 7.4. Chọn positive granularity

Positive theo instance, class, event hoặc entity dẫn đến embedding geometry khác nhau. Hãy chọn theo downstream use: instance retrieval cần positive đúng asset; class retrieval có thể dùng positive theo class; event retrieval cần event ID và cửa sổ đồng bộ; entity search cần positive theo entity nhưng có thể phải giữ thuộc tính riêng.

## 8. Hard negatives và chiến lược lấy mẫu

### 8.1. Easy và hard negatives

- **Easy negatives:** khác biệt rõ, similarity thấp.
- **Hard negatives:** gần positive trong embedding space nhưng không phải positive.
- **Semi-hard negatives:** có similarity cao hơn easy negatives nhưng vẫn thấp hơn positive theo một margin hoặc quy tắc.

Hard negatives có thể giúp mô hình học ranh giới tinh tế, nhưng cũng dễ là false negatives. Ví dụ hai ảnh sản phẩm cùng model nhưng khác màu có thể là negative cho instance retrieval và positive cho product-family retrieval.

### 8.2. In-batch sampling

Random batch đơn giản, nhưng batch được nhóm theo source/entity/class có thể thay đổi tỷ lệ false negatives và độ khó. Nếu tất cả batch chỉ gồm một class, model có thể không có negative phù hợp cho class-level contrastive objective.

### 8.3. Memory bank và queue

Có thể lưu embeddings từ batches trước trong memory bank hoặc queue để tăng số negative candidates mà không cần batch rất lớn. Cần lưu ý embeddings cũ được tính từ encoder parameters cũ; khi encoder thay đổi nhanh, negatives trong queue có thể stale.

Momentum encoders hoặc cập nhật queue theo cách có kiểm soát giúp giảm mismatch, nhưng thêm state và độ phức tạp.

### 8.4. Distributed negatives

Huấn luyện nhiều GPU có thể all-gather embeddings từ các workers để tạo global candidate set. Cần dùng đúng global positive indices/offset; bảo đảm thứ tự embeddings giữa các modality nhất quán; dùng all-gather có gradient khi cần gradient truyền qua embeddings từ worker khác hoặc hiểu rõ biến thể stop-gradient; tránh tính trùng positives/negatives do sampler lặp; và kiểm tra global batch size cùng effective negative count.

## 9. Chất lượng dữ liệu ghép cặp

### 9.1. Pair alignment

Chất lượng cặp thường quan trọng hơn việc tăng batch size. Kiểm tra pair IDs có đúng và duy nhất theo quy tắc không; timestamp, offset và segment boundaries có chính xác không; caption có mô tả đúng asset không; có bản ghi thiếu modality hoặc corrupted không; cặp có đủ thông tin chung để alignment không; và có duplicate hoặc near-duplicate nằm ở nhiều split không.

### 9.2. Nhiễu trong caption và metadata

Văn bản có thể chứa boilerplate, SKU, watermark, filename hoặc metadata shortcut. Mô hình có thể học những tín hiệu đó thay vì nội dung ảnh. Audio transcript có thể bỏ qua âm thanh nền; mô tả video có thể chỉ nói hành động chính; ghi chú sensor có thể chứa site ID.

Kiểm tra bằng ablation: loại metadata, chuẩn hóa template, masking identifiers hoặc đánh giá trên domain/site chưa thấy.

### 9.3. Missing modality

Không nên thay modality thiếu bằng tensor zero rồi coi là mẫu bình thường nếu encoder không được thiết kế cho missingness. Có thể bỏ cặp đó khỏi contrastive batch, dùng modality dropout có chủ đích hoặc thiết kế objective hỗ trợ nhiều modality. Ghi rõ số cặp hợp lệ sau filtering.

### 9.4. Split chống leakage

Chia train/validation/test theo entity, subject, recording, video, session, product hoặc thời gian phù hợp với deployment. Nếu các clip từ cùng video hoặc các cửa sổ từ cùng recording nằm ở cả train và test, retrieval score có thể bị thổi phồng.

## 10. Augmentation theo modality

### 10.1. Nguyên tắc chung

Augmentation nên giữ nguyên nội dung mà task cần align. Một biến đổi có thể hợp lệ cho modality này nhưng phá positive relation với modality kia.

### 10.2. Ảnh

- Random crop/resize, color jitter và horizontal flip khi semantics cho phép.
- Tránh crop bỏ mất đối tượng mà caption đang mô tả.
- Không dùng flip nếu hướng trái/phải mang ý nghĩa nhãn.
- Kiểm soát augmentation mạnh để không làm mất các chi tiết phân biệt cần retrieval.

### 10.3. Văn bản

- Chuẩn hóa whitespace và encoding.
- Có thể dùng dropout/token masking có kiểm soát.
- Tránh paraphrase làm thay đổi thực thể, số lượng, phủ định hoặc quan hệ.
- Giữ nguyên identifiers nếu chúng là thông tin cần học; loại bỏ nếu chỉ là shortcut/leakage.

### 10.4. Âm thanh

- Time shift, gain, background noise hoặc time/frequency masking khi phù hợp.
- Không thay đổi pitch/speed quá mức nếu task phụ thuộc speaker, pitch hoặc nhịp.
- Đồng bộ segment với caption sau khi crop.

### 10.5. Video và chuỗi thời gian

- Temporal crop phải giữ đúng event và caption tương ứng.
- Time warping có thể phá ý nghĩa tốc độ hoặc thứ tự sự kiện.
- Kiểm tra sampling rate, units, missing values và window boundaries.

### 10.6. Đồ thị

- Node/edge dropout chỉ khi không phá relation cần mô tả.
- Subgraph sampling cần giữ context đủ để khớp văn bản.
- Node relabeling có thể hợp lệ nếu graph semantics không phụ thuộc ID.
- Không xóa edge quan trọng rồi giữ caption như thể graph không đổi.

## 11. Quy trình huấn luyện

### Bước 1 — Xác định quan hệ cặp

Định nghĩa positive relation, pair granularity, modalities, timestamp/identity mapping và downstream task.

### Bước 2 — Chuẩn bị dữ liệu

Kiểm tra pair integrity, duplicate, missing modality, group leakage, text quality và distribution theo subgroup.

### Bước 3 — Chọn encoders

Chọn encoder phù hợp từng modality; quyết định freeze hay fine-tune; xác định pooled representation và projection dimension.

### Bước 4 — Xây dựng batch

Tạo batch có các positive pairs khớp index. Kiểm tra false negatives, duplicates và positive mask. Nếu dùng nhiều GPU, định nghĩa global index mapping.

### Bước 5 — Forward và normalize

Tính embeddings từ hai encoder, projection, L2 normalization và similarity logits.

### Bước 6 — Contrastive loss

Tính A-to-B và B-to-A cross-entropy hoặc multi-positive objective phù hợp.

### Bước 7 — Update và monitor

Theo dõi loss hai hướng, temperature/logit scale, embedding norms, positive similarity, negative similarity, gradient norms, learning rate và throughput.

### Bước 8 — Đánh giá retrieval và transfer

Đo retrieval hai chiều, zero-shot hoặc downstream performance trên split độc lập; phân tích theo modality, class, entity và domain.

## 12. PyTorch: dual encoder và symmetric InfoNCE

### 12.1. Projection head

Ví dụ sau dùng encoder minh họa đơn giản để tập trung vào cách ghép embeddings. Trong ứng dụng thực tế, thay encoder bằng backbone phù hợp với dữ liệu.

```python
import math
import torch
import torch.nn as nn
import torch.nn.functional as F


class ProjectionHead(nn.Module):
    def __init__(self, input_dim, projection_dim):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, input_dim),
            nn.GELU(),
            nn.Linear(input_dim, projection_dim),
        )

    def forward(self, features):
        return self.net(features)
```

### 12.2. Encoder minh họa cho ảnh và văn bản

Image encoder dùng CNN với global average pooling. Text encoder dùng embedding và masked mean pooling; đây là baseline tối giản, không thay thế Transformer ngôn ngữ trong bài toán phức tạp.

```python
class SmallImageEncoder(nn.Module):
    def __init__(self, output_dim=256):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 32, kernel_size=3, stride=2, padding=1),
            nn.BatchNorm2d(32),
            nn.GELU(),
            nn.Conv2d(32, 64, kernel_size=3, stride=2, padding=1),
            nn.BatchNorm2d(64),
            nn.GELU(),
            nn.Conv2d(64, 128, kernel_size=3, stride=2, padding=1),
            nn.BatchNorm2d(128),
            nn.GELU(),
            nn.AdaptiveAvgPool2d(1),
        )
        self.output = nn.Linear(128, output_dim)

    def forward(self, images):
        features = self.features(images).flatten(1)
        return self.output(features)


class SmallTextEncoder(nn.Module):
    def __init__(self, vocab_size, embedding_dim=128, output_dim=256):
        super().__init__()
        self.embedding = nn.Embedding(
            vocab_size, embedding_dim, padding_idx=0
        )
        self.output = nn.Linear(embedding_dim, output_dim)

    def forward(self, token_ids, attention_mask):
        token_features = self.embedding(token_ids)
        mask = attention_mask.to(
            device=token_features.device,
            dtype=token_features.dtype,
        ).unsqueeze(-1)
        summed = (token_features * mask).sum(dim=1)
        counts = mask.sum(dim=1).clamp_min(1.0)
        pooled = summed / counts
        return self.output(pooled)
```

Text encoder dùng `attention_mask` để bỏ padding khỏi phép mean. Với production model, cần tokenizer, positional information, contextual encoder và xử lý truncation theo domain.

### 12.3. Dual-encoder model

```python
class DualEncoder(nn.Module):
    def __init__(
        self,
        image_encoder,
        text_encoder,
        image_dim=256,
        text_dim=256,
        projection_dim=128,
        initial_temperature=0.07,
    ):
        super().__init__()
        self.image_encoder = image_encoder
        self.text_encoder = text_encoder
        self.image_projection = ProjectionHead(
            image_dim, projection_dim
        )
        self.text_projection = ProjectionHead(
            text_dim, projection_dim
        )
        self.logit_scale = nn.Parameter(
            torch.tensor(math.log(1.0 / initial_temperature))
        )

    def forward(self, images, token_ids, attention_mask):
        image_features = self.image_encoder(images)
        text_features = self.text_encoder(token_ids, attention_mask)

        image_embeddings = F.normalize(
            self.image_projection(image_features), dim=-1
        )
        text_embeddings = F.normalize(
            self.text_projection(text_features), dim=-1
        )

        scale = self.logit_scale.exp().clamp(max=100.0)
        logits = scale * image_embeddings @ text_embeddings.T
        return logits, image_embeddings, text_embeddings


model = DualEncoder(
    image_encoder=SmallImageEncoder(output_dim=256),
    text_encoder=SmallTextEncoder(
        vocab_size=30000, embedding_dim=128, output_dim=256
    ),
)
```

### 12.4. Symmetric InfoNCE loss

```python
def symmetric_contrastive_loss(logits):
    if logits.ndim != 2 or logits.shape[0] != logits.shape[1]:
        raise ValueError(
            "Diagonal target yêu cầu square logits [B, B]"
        )
    batch_size = logits.shape[0]
    if batch_size < 2:
        raise ValueError("Cần batch size >= 2 để có in-batch negatives")

    labels = torch.arange(batch_size, device=logits.device)
    loss_a_to_b = F.cross_entropy(logits, labels)
    loss_b_to_a = F.cross_entropy(logits.T, labels)
    return 0.5 * (loss_a_to_b + loss_b_to_a), {
        "a_to_b": loss_a_to_b.detach(),
        "b_to_a": loss_b_to_a.detach(),
    }


batch_size = 16
images = torch.randn(batch_size, 3, 128, 128)
token_ids = torch.randint(1, 30000, (batch_size, 24))
attention_mask = torch.ones_like(token_ids)

logits, image_z, text_z = model(images, token_ids, attention_mask)
loss, directional_losses = symmetric_contrastive_loss(logits)
print(loss.item(), {
    key: value.item() for key, value in directional_losses.items()
})
```

Ví dụ giả định mỗi ảnh ghép đúng một caption theo cùng batch index và các off-diagonal pairs có thể dùng làm negatives. Nếu batch có nhiều caption đúng cho một ảnh hoặc duplicate theo entity, dùng positive mask thay vì diagonal labels.

### 12.5. Một bước huấn luyện

```python
optimizer = torch.optim.AdamW(
    model.parameters(), lr=1e-4, weight_decay=0.01
)

model.train()
optimizer.zero_grad(set_to_none=True)
logits, image_z, text_z = model(images, token_ids, attention_mask)
loss, directional_losses = symmetric_contrastive_loss(logits)
loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()

with torch.no_grad():
    model.logit_scale.clamp_(max=math.log(100.0))
```

Đây là bước huấn luyện minh họa. Với pretrained encoders, learning rates cho backbone và projection heads có thể khác nhau. Khi dùng mixed precision, giữ similarity/log-softmax ở độ chính xác đủ ổn định và kiểm tra loss không xuất hiện NaN/Inf.

## 13. PyTorch: multi-positive loss bằng positive mask

Khi một anchor có nhiều positives, dùng boolean mask \(M\) cùng shape với logits. Mỗi hàng phải có ít nhất một positive. Objective dưới đây tối đa hóa tổng xác suất của positive set.

```python
import torch


def positive_set_loss(logits, positive_mask):
    if logits.ndim != 2:
        raise ValueError("logits phải là ma trận [N, M]")
    if positive_mask.shape != logits.shape:
        raise ValueError("positive_mask phải cùng shape với logits")

    positive_mask = positive_mask.to(
        device=logits.device, dtype=torch.bool
    )
    valid_rows = positive_mask.any(dim=1)
    if not valid_rows.all():
        raise ValueError("Mỗi anchor phải có ít nhất một positive")

    positive_logits = logits.masked_fill(~positive_mask, float("-inf"))
    log_all = torch.logsumexp(logits, dim=1)
    log_positive = torch.logsumexp(positive_logits, dim=1)
    return (log_all - log_positive).mean()


def symmetric_multi_positive_loss(logits, positive_mask):
    loss_a_to_b = positive_set_loss(logits, positive_mask)
    loss_b_to_a = positive_set_loss(logits.T, positive_mask.T)
    return 0.5 * (loss_a_to_b + loss_b_to_a)


logits = torch.randn(4, 4)
positive_mask = torch.eye(4, dtype=torch.bool)
positive_mask[0, 1] = True
positive_mask[1, 0] = True
loss = symmetric_multi_positive_loss(logits, positive_mask)
print(loss.item())
```

Positive-set objective xem tổng xác suất trên positives là mục tiêu. Nếu muốn mỗi positive được đối xử cân bằng, cần cân nhắc supervised contrastive hoặc average log-probability variants. Positive mask phải dựa trên metadata/annotation đáng tin cậy; không tự suy positive chỉ vì hai embeddings hiện tại gần nhau.

## 14. Đánh giá mô hình tương phản đa phương thức

### 14.1. Cross-modal retrieval

Đánh giá hai hướng:

- A-to-B: dùng embedding A truy vấn gallery B.
- B-to-A: dùng embedding B truy vấn gallery A.

Metric phổ biến:

- Recall@K: tỷ lệ query có ít nhất một positive trong top K.
- Mean/Median Rank: vị trí của positive được xếp hạng.
- Mean Reciprocal Rank (MRR): nghịch đảo rank của positive đầu tiên.
- mAP: phù hợp khi một query có nhiều relevant items.
- nDCG: đánh giá ranking khi relevance có nhiều mức.

Nếu mỗi query có nhiều positives, Recall@K và mAP phải dùng relevance set đầy đủ. Đánh giá chỉ với một positive được lưu trong diagonal sẽ đánh giá sai retrieval quality.

### 14.2. Zero-shot classification

Với mỗi class \(c\), tạo text prompt hoặc tập prompts \(t_{c,r}\). Encode và normalize text embeddings; có thể lấy trung bình rồi normalize lại. Với image embedding \(z_x\), score:

\[
\operatorname{score}(x,c)
=\frac{1}{R}\sum_{r=1}^{R}
\operatorname{sim}(z_x,z_{c,r}).
\]

Chọn class có score cao nhất. Cần giữ prompt templates, class names, candidate set và preprocessing nhất quán. Prompt engineering có thể thay đổi kết quả đáng kể; báo protocol và không chọn prompt bằng test labels.

### 14.3. Linear probe và fine-tuning

Contrastive embedding có thể dùng cho downstream classification hoặc regression:

- Linear probe: freeze encoder/embedding, train một head tuyến tính.
- k-NN: đo chất lượng neighborhood.
- Fine-tuning: cập nhật encoder trên target labels.
- Few-shot: đo performance với label budget nhỏ.

Không suy ra representation tốt chỉ từ retrieval score; một embedding tốt cho image-text matching có thể chưa tối ưu cho một task chuyên biệt.

### 14.4. Đánh giá theo subgroup và domain

Phân tích theo class, entity, site, device và thời gian; ngôn ngữ, độ dài caption hoặc chất lượng transcript; điều kiện âm thanh, noise level hoặc speaker group phù hợp; loại graph, node/edge relation hoặc graph size; nhóm có ít dữ liệu và các trường hợp out-of-domain.

Embedding alignment trung bình có thể che giấu một modality hoặc subgroup có retrieval rất kém.

### 14.5. Retrieval split và candidate set

Ghi rõ gallery có bao nhiêu items, query/gallery có overlap entity không, có loại bỏ duplicate không, và positives được định nghĩa ở mức nào. Với benchmark nhiều candidate, báo cả candidate count vì Recall@K thay đổi theo kích thước gallery.

## 15. Alignment, uniformity và representation collapse

### 15.1. Alignment

Alignment đo khoảng cách giữa embeddings của positive pairs:

\[
\mathcal L_{\mathrm{align}}
=\mathbb E_{(x,y)\sim p_{\mathrm{pos}}}
\left[\|z_x-z_y\|_2^2\right].
\]

Alignment thấp nghĩa là positive embeddings gần nhau. Nhưng nếu chỉ tối ưu alignment, mô hình có thể đưa mọi mẫu về một vector giống nhau.

### 15.2. Uniformity và vai trò của negatives

Negatives trong contrastive objective tạo áp lực phân biệt các cặp khác nhau, giúp embeddings phân tán hơn trên hypersphere. Một dạng uniformity objective có thể viết:

\[
\mathcal L_{\mathrm{uniform}}
=\log\mathbb E_{x,y}
\left[\exp(-2\|z_x-z_y\|_2^2)\right].
\]

Đây là cách diễn giải hình học bổ sung; InfoNCE thực tế đồng thời phụ thuộc positive scores, candidate distribution, temperature và batch construction.

### 15.3. Collapse và shortcut learning

Dấu hiệu cần theo dõi gồm embeddings có norm hoặc variance bất thường; pairwise cosine giữa nhiều mẫu gần 1; retrieval chỉ dựa vào background, watermark, site ID hoặc template text; training loss giảm nhưng validation retrieval không tăng; một modality có embedding gần hằng hoặc bị encoder còn lại chi phối.

Contrastive negatives giúp chống trivial collapse trong thiết lập phù hợp, nhưng không loại bỏ shortcut learning, modality imbalance hoặc false-negative problems.

## 16. Những failure modes thường gặp

### 16.1. Pair mismatch

Ảnh ghép sai caption hoặc timestamp lệch làm positive supervision nhiễu. Kiểm tra sample pairs trực quan, pair IDs, offset và alignment granularity trước khi tăng model size.

### 16.2. False negatives

Các cặp cùng class/event bị xem là negative. Khắc phục bằng positive masks, group-aware sampling, deduplication hoặc objective phù hợp với multi-positive relation.

### 16.3. Batch quá nhỏ

Ít in-batch negatives làm candidate set nghèo. Có thể tăng global batch, dùng queue/memory bank hoặc hard-negative mining có kiểm soát. Cần cân nhắc compute và false negatives.

### 16.4. Negative quá dễ

Nếu negatives quá khác positive, mô hình có thể học feature thô và không phân biệt được trường hợp gần nhau. Hard-negative mining có thể giúp, nhưng phải kiểm tra nhãn và tránh chọn false negatives.

### 16.5. Modality imbalance

Một encoder có thể học nhanh hơn hoặc có feature scale khác. Theo dõi gradient norms, learning rates, embedding distributions và retrieval theo cả hai chiều. Có thể điều chỉnh learning rate, freeze schedule hoặc projection head capacity.

### 16.6. Text shortcut hoặc metadata leakage

Filename, ID, timestamp hoặc template có thể tiết lộ cặp đúng. Dùng group split, loại identifiers không hợp lệ và kiểm tra model trên dữ liệu có metadata khác.

### 16.7. Temperature không phù hợp

Logit scale quá lớn có thể làm softmax quá sắc; quá nhỏ làm positive-negative separation yếu. Theo dõi temperature, gradient và validation retrieval khi tune.

### 16.8. Overfitting vào benchmark

Chọn prompts, checkpoint hoặc hyperparameters nhiều lần dựa trên test retrieval sẽ làm kết quả lạc quan. Dùng validation set cho lựa chọn và chỉ báo test một lần theo protocol đã khóa.

## 17. Mở rộng sang nhiều modality

### 17.1. Một modality làm anchor

Có thể chọn image làm anchor và align text/audio/video vào image space. Cách này đơn giản nhưng modality anchor có thể trở thành điểm quy chiếu chi phối.

### 17.2. Pairwise alignment

Với \(M\) modalities, có thể tối ưu loss trên các cặp:

\[
\mathcal L_{\mathrm{multi}}
=\sum_{(a,b)\in E_M}
\lambda_{ab}\mathcal L_{a\leftrightarrow b}.
\]

Đồ thị \(E_M\) xác định modality pairs có dữ liệu paired. Không nhất thiết mọi modality đều có cặp trực tiếp; một modality có thể kết nối gián tiếp qua shared space nhưng cần đánh giá alignment bắc cầu.

### 17.3. Missing modality và partial pairing

Khi không phải sample nào cũng có đủ modalities, chỉ tính loss cho cặp hiện diện. Nếu một sample có image-text nhưng không có audio, không tạo audio embedding giả để đưa vào loss. Cần chuẩn hóa loss theo số cặp hợp lệ để batch có nhiều modalities không tự động nhận trọng số lớn hơn.

### 17.4. Modality-specific adapters

Một shared latent space có thể cần adapters hoặc projection heads riêng cho từng modality. Khi modality mới được thêm, có thể freeze phần lớn encoder cũ và huấn luyện adapter, nhưng phải kiểm tra alignment mới không phá quan hệ cũ.

## 18. Bài tập tự kiểm tra

Các con số dưới đây là tình huống luyện tập, không phải kết quả benchmark.

### Bài 1 — Positive pair

Một video có 20 cảnh; caption chỉ mô tả cảnh thứ 12. Nếu ghép toàn bộ video với caption, rủi ro gì có thể xuất hiện? Đề xuất cách xác định pair granularity tốt hơn.

### Bài 2 — In-batch negatives

Batch có \(B=32\) cặp one-to-one. Với mỗi image anchor, có bao nhiêu candidate text và bao nhiêu in-batch negatives theo giả định diagonal-positive?

### Bài 3 — Symmetric InfoNCE

Vì sao CLIP-style objective tính cả A-to-B và B-to-A? Khi nào có thể chỉ dùng một chiều?

### Bài 4 — Temperature

Điều gì xảy ra với softmax khi temperature giảm? Nêu một rủi ro khi temperature quá thấp.

### Bài 5 — False negative

Hai ảnh khác nhau cùng chụp một mẫu sản phẩm nhưng có caption riêng. Khi nào chúng nên là positive với nhau, khi nào có thể là negative? Giải thích theo retrieval granularity.

### Bài 6 — Multi-positive loss

Một image có ba caption đúng trong batch. Vì sao diagonal-only cross-entropy gán hai caption còn lại thành negatives? Positive mask giải quyết vấn đề này như thế nào?

### Bài 7 — Retrieval evaluation

Một query có bốn relevant items trong gallery. Vì sao Recall@K và mAP cần dùng toàn bộ relevance set thay vì chỉ một paired item ban đầu?

### Bài 8 — Leakage

Train/test có các clip khác nhau nhưng cùng được cắt từ một video nguồn. Vì sao random clip split có thể làm retrieval score bị thổi phồng? Đề xuất split phù hợp.

### Đáp án và hướng tự đối chiếu

**Bài 1.** Caption chỉ mô tả một đoạn nên ghép với toàn video tạo positive yếu hoặc nhiễu. Có thể cắt clip quanh timestamp/cảnh thứ 12 và ghép caption với đúng segment; kiểm tra temporal alignment.

**Bài 2.** Có 32 candidate texts, gồm 1 positive và 31 in-batch negatives theo giả định mỗi cặp đường chéo là positive duy nhất. Một số negatives có thể là false negatives nếu batch chứa nội dung trùng/ngữ nghĩa gần.

**Bài 3.** Hai chiều buộc image embedding truy vấn text và text embedding truy vấn image cùng được học. Chỉ một chiều có thể phù hợp nếu ứng dụng chỉ cần một hướng retrieval hoặc có bất đối xứng rõ, nhưng cần đánh giá chiều còn lại riêng.

**Bài 4.** Temperature thấp làm logits tương đối sắc hơn, khiến các candidate similarity cao chi phối softmax và gradient. Quá thấp có thể làm training nhạy với hard/false negatives, outliers và gradient lớn.

**Bài 5.** Nếu task là product-family retrieval, hai ảnh cùng mẫu sản phẩm có thể là positives. Nếu task là instance retrieval và mỗi ảnh đại diện một instance khác, chúng có thể là negatives. Cần định nghĩa rõ relevance trước khi tạo labels.

**Bài 6.** Diagonal-only loss coi mọi off-diagonal entry là negative dù hai caption còn lại mô tả đúng ảnh. Positive mask đánh dấu cả ba caption là positives; positive-set loss tăng tổng xác suất dành cho tập này.

**Bài 7.** Nếu chỉ dùng một paired item, ba relevant items còn lại bị tính như negatives hoặc bị bỏ khỏi relevance ground truth. Recall@K sẽ đánh giá thiếu coverage và mAP không phản ánh thứ tự của tất cả relevant items.

**Bài 8.** Các clip cùng video chia sẻ scene, người, nền và âm thanh nên model có thể nhận diện nguồn video thay vì học khớp ngữ nghĩa tổng quát. Split theo video nguồn hoặc group/entity để toàn bộ clip của một video chỉ nằm trong một split.

## 19. Checklist triển khai multimodal contrastive learning

### Dữ liệu và quan hệ cặp

- [ ] Định nghĩa positive relation và pair granularity.
- [ ] Kiểm tra pair IDs, timestamp/segment alignment và missing modalities.
- [ ] Deduplicate theo file, entity, session và near-duplicate.
- [ ] Xác định multi-positive relationships và false-negative risk.
- [ ] Split theo entity/source/time phù hợp để tránh leakage.

### Kiến trúc và objective

- [ ] Chọn encoder phù hợp từng modality.
- [ ] Xác định pooled feature, projection dimension và normalization.
- [ ] Ghi temperature hoặc learnable logit scale.
- [ ] Chọn directional, symmetric hoặc multi-positive objective.
- [ ] Xác định global batch, in-batch negatives và distributed indexing.

### Huấn luyện

- [ ] Theo dõi loss từng chiều, temperature và gradient norms.
- [ ] Kiểm tra positive/negative similarity distributions.
- [ ] Kiểm tra embedding collapse và shortcut features.
- [ ] Tune batch construction và hard-negative mining có kiểm soát.
- [ ] Ghi optimizer, learning rates, batch size và compute.

### Đánh giá

- [ ] Đo retrieval cả hai chiều nếu cả hai hướng có ý nghĩa.
- [ ] Dùng đầy đủ relevance sets cho Recall@K/mAP.
- [ ] Đánh giá zero-shot prompts theo validation protocol.
- [ ] Đo linear probe/few-shot/downstream tasks khi cần.
- [ ] Báo subgroup, domain và modality-specific performance.
- [ ] Không chọn checkpoint hoặc prompt bằng test labels.

**Ghi nhớ:** Multimodal contrastive learning dùng encoder riêng và projection heads để đưa các modality vào shared embedding space. Positive pairs được kéo gần, negatives được đẩy tương đối xa bằng InfoNCE; CLIP-style training thường kết hợp A-to-B và B-to-A losses. In-batch negatives giúp mở rộng candidate set nhưng có thể chứa false negatives; dữ liệu nhiều caption/ảnh/segment cần positive masks hoặc objective multi-positive. Pair alignment, granularity, temperature, batch construction và split chống leakage quyết định chất lượng. Hãy đánh giá retrieval, zero-shot và downstream transfer theo đúng relevance set, cả hai chiều và từng subgroup trước khi kết luận embedding đã học tốt.
