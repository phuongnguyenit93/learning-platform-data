# Kết hợp ảnh với văn bản bằng embedding trong cùng không gian

Một hệ thống đa phương thức cần so sánh những dữ liệu có dạng rất khác nhau. Ảnh là tensor pixel hoặc patch features; văn bản là chuỗi token. Nếu muốn tìm ảnh từ một câu mô tả, tìm caption phù hợp với một ảnh, hoặc phân loại ảnh bằng tên lớp viết thành prompt, hệ thống cần một cách biểu diễn để so sánh hai modality trong cùng một không gian.

Một cách tiếp cận phổ biến là dùng hai encoder riêng: **image encoder** biến ảnh thành vector, **text encoder** biến câu thành vector. Hai vector được chiếu vào cùng một embedding space, chuẩn hóa và huấn luyện bằng contrastive learning trên các cặp ảnh–văn bản tương ứng. Mục tiêu là kéo gần embedding của ảnh và caption đúng, đồng thời tách chúng khỏi những caption/ảnh không khớp trong tập candidates.

Kiến trúc này thường được gọi là **dual encoder** hoặc **two-tower image-text model**. Nó cho phép tính trước embedding cho toàn bộ ảnh hoặc văn bản trong catalog, sau đó tìm nearest neighbors bằng cosine similarity hoặc dot product. Một mô hình kiểu CLIP là ví dụ tiêu biểu: học biểu diễn ảnh và văn bản từ lượng lớn cặp dữ liệu để hỗ trợ image-text retrieval và zero-shot classification.

Tuy nhiên, cùng không gian embedding không có nghĩa mọi chi tiết ngữ nghĩa đều được bảo toàn. Model có thể khớp chủ đề chung nhưng bỏ sót số lượng, quan hệ trái/phải, thuộc tính nhỏ hoặc chi tiết hiếm. Chất lượng phụ thuộc mạnh vào độ đúng của cặp ảnh–caption, negative sampling, cách xử lý nhiều caption cho một ảnh, ngôn ngữ của văn bản và protocol đánh giá.

Bài học thuộc chương **Học đa phương thức** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào việc đưa ảnh và văn bản vào cùng embedding space bằng contrastive learning.

Sau bài học, người học có thể:

1. Giải thích dual-encoder image-text architecture và shared embedding space.
2. Thiết kế image encoder, text encoder và projection heads.
3. Chuẩn hóa embeddings và tính cosine similarity.
4. Viết symmetric InfoNCE/CLIP loss với in-batch negatives.
5. Xử lý duplicate pairs, nhiều caption cho một ảnh và false negatives.
6. Chuẩn bị dữ liệu image-text pairs và tránh leakage.
7. Huấn luyện baseline image-text model bằng PyTorch.
8. Đánh giá image-to-text retrieval, text-to-image retrieval và zero-shot classification.

## 1. Bài toán ghép ảnh với văn bản

Giả sử có tập ảnh \(\mathcal I\) và tập văn bản \(\mathcal T\). Mỗi cặp đúng:

\[
(I_i,T_i)
\]

gồm một ảnh \(I_i\) và caption \(T_i\) mô tả ảnh đó. Ta muốn học hai hàm:

\[
f_\theta:\mathcal I\rightarrow\mathbb R^d,
\qquad
g_\phi:\mathcal T\rightarrow\mathbb R^d,
\]

sao cho ảnh và văn bản khớp nhau có similarity cao:

\[
s(I_i,T_i)>s(I_i,T_j),\qquad j\ne i.
\]

Điều này hỗ trợ hai hướng truy hồi:

- **Image-to-text:** nhập một ảnh, tìm caption gần nhất.
- **Text-to-image:** nhập một câu, tìm ảnh phù hợp nhất.

Hai hướng dùng cùng embedding space và cùng similarity function, chỉ khác modality làm query và modality làm candidate.

## 2. Ứng dụng

| Ứng dụng | Query | Candidates |
|---|---|---|
| Tìm ảnh theo mô tả | Văn bản | Ảnh |
| Tạo caption candidates | Ảnh | Văn bản |
| Image search trong catalog | Văn bản hoặc ảnh | Ảnh sản phẩm |
| Zero-shot classification | Ảnh | Prompt mô tả từng lớp |
| Semantic deduplication | Ảnh/văn bản | Embeddings cùng modality hoặc cross-modal |
| Content moderation triage | Ảnh | Text concepts/prompts |
| Dataset curation | Ảnh hoặc caption | Cặp ảnh–văn bản tương ứng |

Embedding similarity là tín hiệu truy hồi/ngữ nghĩa, không phải bằng chứng chắc chắn về sự thật trong ảnh. Với ứng dụng moderation, y tế hoặc quyết định nhạy cảm, cần classifier/task-specific validation và quy trình kiểm tra riêng.

## 3. Kiến trúc dual encoder

Mô hình có hai nhánh:

\[
h_I=f_\theta(I),\qquad
h_T=g_\phi(T).
\]

Encoder đầu ra có thể khác chiều:

\[
h_I\in\mathbb R^{d_I},\qquad
h_T\in\mathbb R^{d_T}.
\]

Projection heads đưa chúng về cùng dimension \(d\):

\[
z_I=W_Ih_I+b_I,\qquad
z_T=W_Th_T+b_T.
\]

Sau đó chuẩn hóa L2:

\[
\hat z_I=\frac{z_I}{\|z_I\|_2},\qquad
\hat z_T=\frac{z_T}{\|z_T\|_2}.
\]

Similarity:

\[
s(I,T)=\hat z_I^\top\hat z_T.
\]

Vì embeddings đã chuẩn hóa, dot product chính là cosine similarity.

~~~mermaid
flowchart LR
    A["Image"] --> B["Image encoder"]
    C["Text / caption"] --> D["Text tokenizer + encoder"]
    B --> E["Image projection"]
    D --> F["Text projection"]
    E --> G["L2 normalized image embedding"]
    F --> H["L2 normalized text embedding"]
    G --> I["Similarity matrix"]
    H --> I
    I --> J["Contrastive loss"]
~~~

Hai encoder không cần dùng chung kiến trúc hoặc weights. Chúng chỉ cần tạo vector có thể so sánh trong cùng không gian sau projection.

## 4. Image encoder

Image encoder chuyển ảnh thành feature vector:

\[
h_I=f_\theta(I).
\]

Các lựa chọn thường gặp:

- CNN như ResNet/ConvNeXt.
- Vision Transformer (ViT).
- Vision backbone pretrained trên image classification hoặc self-supervised image learning.
- Hybrid CNN-Transformer.

### 4.1. CNN

CNN trích xuất đặc trưng qua convolutional stages, pooling và feature aggregation. Global average pooling thường tạo một vector cố định từ feature map.

Ưu điểm:

- Có inductive bias về locality và translation.
- Hiệu quả trên nhiều kích thước ảnh.
- Có nhiều pretrained checkpoints.

Hạn chế:

- Global pooling có thể làm mất chi tiết vị trí.
- Receptive field và độ phân giải feature map ảnh hưởng khả năng giữ quan hệ không gian.

### 4.2. Vision Transformer

ViT chia ảnh thành patches, biến từng patch thành token embedding và xử lý bằng self-attention. Có thể dùng CLS token hoặc pooling trên patch tokens làm global representation.

ViT thuận lợi khi kết hợp với Transformer text encoder và pretrained vision-language backbones, nhưng không bắt buộc hai tower phải cùng họ kiến trúc.

### 4.3. Độ phân giải và crop

Resize/crop ảnh ảnh hưởng thông tin được encoder nhìn thấy. Nếu caption mô tả một vật nhỏ ở góc ảnh nhưng random crop loại vật đó, cặp training trở nên sai. Cần chọn augmentation phù hợp với mục tiêu cross-modal alignment.

## 5. Text encoder

Text encoder chuyển caption thành feature:

\[
h_T=g_\phi(T).
\]

Một Transformer text encoder thường:

1. Tokenize caption.
2. Thêm special tokens theo tokenizer.
3. Pad/truncate tới context length.
4. Tạo token embeddings và positional embeddings.
5. Chạy self-attention layers.
6. Chọn pooled representation để tạo câu vector.

### 5.1. Pooling strategy

Các lựa chọn:

- EOS token representation.
- CLS token representation.
- Mean pooling trên các token hợp lệ.
- Attention pooling.

Phải dùng pooling convention đúng với checkpoint/pretraining. Nếu dùng mean pooling, cần mask padding để PAD tokens không ảnh hưởng embedding:

\[
h_T=
\frac{\sum_{j=1}^{L}m_jH_j}
{\sum_{j=1}^{L}m_j+\epsilon},
\]

trong đó \(m_j=1\) nếu token hợp lệ.

### 5.2. Tokenizer và context length

Tokenizer quyết định cách phân mảnh từ, dấu câu, tiếng Việt có dấu, ký tự đặc biệt và tên riêng. Context length giới hạn số token được xử lý. Nếu caption bị truncate, nội dung quan trọng ở cuối câu có thể mất.

Không thay tokenizer hoặc text encoder của pretrained model một cách tùy tiện: embedding space có thể không còn tương thích.

## 6. Projection heads

Projection head ánh xạ feature của từng modality về shared dimension:

\[
z_I=W_Ih_I,\qquad z_T=W_Th_T.
\]

Có thể dùng linear layer hoặc MLP:

\[
z=\operatorname{MLP}(h).
\]

Projection head cho phép encoder giữ representation tổng quát trong khi projection space thích nghi với contrastive objective. Khi inference, cần dùng đúng projection head đã huấn luyện; không so sánh raw backbone features nếu model được train trên projected embeddings.

### 6.1. Shared dimension

Hai embedding phải có cùng chiều \(d\) để tính dot product. Dimension quá thấp có thể làm mất thông tin; quá cao tăng memory/index size và nguy cơ overfit. Chọn theo validation retrieval metrics và serving constraints.

### 6.2. Bias và normalization

Projection có thể có bias. L2 normalization thường áp dụng sau projection để similarity không bị chi phối bởi vector norm. Nếu bỏ normalization, dot product kết hợp cả norm và angle; cần kiểm soát norm và temperature cẩn thận.

## 7. Shared embedding space

Shared embedding space là không gian vector mà image embeddings và text embeddings có thể so sánh trực tiếp. Huấn luyện trên paired data làm các cặp đúng gần nhau theo similarity đã chọn.

Không gian này không phải từ điển một-một giữa ảnh và câu. Một ảnh có thể khớp nhiều caption; một caption chung có thể mô tả nhiều ảnh. Embedding học cấu trúc ngữ nghĩa thống kê từ dữ liệu và objective, không đảm bảo phân biệt mọi chi tiết.

### 7.1. Alignment

Alignment mô tả việc embeddings của các cặp ảnh–văn bản tương ứng gần nhau. Contrastive loss khuyến khích positive pair có score cao hơn negatives trong batch.

### 7.2. Uniformity và collapse

Nếu mọi embedding co về cùng một vector, similarity giữa mọi cặp gần như giống nhau và retrieval không hữu ích. Negative comparisons và normalization giúp tránh collapse trong contrastive setup. Tuy nhiên, embeddings vẫn có thể phân bố không đồng đều hoặc tập trung theo chủ đề/popularity; cần phân tích retrieval và embedding geometry.

## 8. Contrastive learning cho cặp ảnh–văn bản

Trong batch có \(B\) cặp đúng:

\[
\mathcal B=\{(I_1,T_1),\ldots,(I_B,T_B)\}.
\]

Tính embeddings đã chuẩn hóa:

\[
Z_I=[\hat z_{I_1},\ldots,\hat z_{I_B}]^\top,
\qquad
Z_T=[\hat z_{T_1},\ldots,\hat z_{T_B}]^\top.
\]

Ma trận similarity:

\[
S=Z_IZ_T^\top\in\mathbb R^{B\times B}.
\]

Phần tử \(S_{ij}\) là similarity giữa ảnh \(I_i\) và caption \(T_j\). Nếu batch có mỗi ảnh-caption pair duy nhất, các phần tử đường chéo \(S_{ii}\) là positive pairs; phần tử ngoài đường chéo được dùng làm in-batch negatives.

### 8.1. Image-to-text contrastive loss

Với mỗi ảnh \(I_i\), caption đúng \(T_i\) phải có score cao nhất trong batch:

\[
\mathcal L_{I\rightarrow T}=
-\frac1B\sum_{i=1}^{B}
\log
\frac{\exp(S_{ii}/\tau)}
{\sum_{j=1}^{B}\exp(S_{ij}/\tau)}.
\]

Đây là cross-entropy trên từng hàng của similarity matrix với target index \(i\).

### 8.2. Text-to-image contrastive loss

Theo chiều ngược lại, mỗi caption phải truy hồi ảnh đúng:

\[
\mathcal L_{T\rightarrow I}=
-\frac1B\sum_{i=1}^{B}
\log
\frac{\exp(S_{ii}/\tau)}
{\sum_{j=1}^{B}\exp(S_{ji}/\tau)}.
\]

Đây là cross-entropy trên các cột (tương đương các hàng của \(S^\top\)).

### 8.3. Symmetric CLIP loss

Kết hợp hai chiều:

\[
\mathcal L_{\mathrm{CLIP}}=
\frac12\left(
\mathcal L_{I\rightarrow T}+
\mathcal L_{T\rightarrow I}
\right).
\]

Loss đối xứng giúp cả hai modality học cách truy hồi modality còn lại. Đây là objective cơ bản phổ biến trong CLIP-style dual encoders.

## 9. Temperature và logit scale

Temperature \(\tau>0\) điều chỉnh độ sắc của softmax:

\[
P(T_j\mid I_i)=
\frac{\exp(S_{ij}/\tau)}
{\sum_k\exp(S_{ik}/\tau)}.
\]

- \(\tau\) nhỏ: logits được khuếch đại, softmax sắc hơn và tập trung mạnh vào candidates có score cao.
- \(\tau\) lớn: phân phối mềm hơn, chênh lệch scores ít tác động hơn.

Một số implementation học `logit_scale`:

\[
\alpha=\exp(\gamma),\qquad
S_{\mathrm{logits}}=\alpha Z_IZ_T^\top.
\]

Tương đương \(\alpha=1/\tau\). Nếu học logit scale, có thể giới hạn/clamp theo thiết kế để tránh scale tăng quá mức gây logits quá sắc và training instability.

## 10. In-batch negatives

In-batch negatives tận dụng các cặp khác trong batch làm negative candidates. Với \(B\) cặp đúng, mỗi ảnh có một positive caption và \(B-1\) caption negatives; mỗi caption có một positive image và \(B-1\) image negatives.

Ưu điểm:

- Không cần tạo một negative dataset riêng.
- Tính similarity matrix bằng matrix multiplication hiệu quả trên GPU.
- Batch lớn tăng số negative candidates.

Hạn chế:

- Caption khác trong batch có thể cũng mô tả đúng ảnh hiện tại.
- Ảnh khác có thể cùng chủ đề và hợp lệ với caption hiện tại.
- Duplicate hoặc near-duplicate examples có thể trở thành false negatives.
- Batch nhỏ tạo ít negatives và objective dễ hơn.

In-batch negatives là một giả định huấn luyện; không phải mọi cặp ngoài đường chéo đều chắc chắn sai về ngữ nghĩa.

### 10.1. Batch size bằng một

Nếu \(B=1\), mỗi hàng của similarity matrix chỉ có một candidate. Cross-entropy bằng 0 vì positive là candidate duy nhất; không có negative để học phân biệt. Do đó, contrastive batch cần có nhiều hơn một pair hoặc dùng negative candidates từ nguồn khác (queue, memory bank hay cross-batch gathering).

### 10.2. False negatives

Ví dụ hai ảnh khác nhau đều là ảnh chó trên bãi cỏ. Caption “a dog playing outside” có thể đúng với cả hai ảnh. Nếu batch đặt caption đó làm negative cho ảnh còn lại, loss đẩy xa hai biểu diễn vốn có thể cùng đúng.

Giảm false negatives bằng cách:

- Deduplicate ảnh/caption và near-duplicates.
- Dùng metadata để mask known positive pairs.
- Dùng multi-positive contrastive objective.
- Group các captions của cùng một ảnh khi tạo batch.
- Tránh hard negatives quá gần về ngữ nghĩa nếu chưa xác minh.

## 11. Nhiều caption cho một ảnh

Một ảnh có thể có nhiều caption:

\[
\mathcal P(I_i)=\{T_{i1},T_{i2},\ldots,T_{iM_i}\}.
\]

Nếu chỉ giữ một caption, có thể bỏ mất thông tin về góc nhìn, thuộc tính hoặc hành động khác nhau. Nếu đưa nhiều caption vào batch như các cặp riêng mà vẫn dùng diagonal-only loss, caption của cùng ảnh có thể bị coi là negative lẫn nhau.

### 11.1. Multi-positive loss

Tạo positive mask \(P_{ij}\), bằng 1 khi ảnh \(I_i\) khớp caption \(T_j\). Một dạng loss:

\[
\mathcal L_i=
-\log
\frac{\sum_{j:P_{ij}=1}\exp(S_{ij}/\tau)}
{\sum_{j\in\mathcal C_i}\exp(S_{ij}/\tau)},
\]

trong đó \(\mathcal C_i\) là tập candidates hợp lệ. Có thể dùng average of positive log-probabilities thay vì log-sum-exp positives; hai objective có hành vi khác nhau và cần được mô tả rõ.

### 11.2. Mask known positives

Nếu có nhiều captions hoặc nhiều ảnh cùng một semantic entity, mask các cặp positive đã biết khỏi negative denominator hoặc đưa chúng vào positive numerator. Cần giữ mask nhất quán ở cả image-to-text và text-to-image directions.

## 12. Chuẩn bị dữ liệu image-text pairs

Training set là tập cặp:

\[
\mathcal D=
\{(I_n,T_n)\}_{n=1}^{N}.
\]

Chất lượng cặp quan trọng hơn việc chỉ tăng số lượng. Cặp ảnh–caption sai khiến model học association nhiễu; caption chung chung làm embedding không đủ phân biệt.

### 12.1. Kiểm tra ảnh

- File có mở được và đúng định dạng không?
- Có ảnh trống, hỏng, watermark hoặc duplicate không?
- Resolution có đủ cho đối tượng được mô tả không?
- Ảnh có nhiều nội dung nhạy cảm/không phù hợp mục tiêu không?
- Có near-duplicate từ cùng video/burst/source không?

### 12.2. Kiểm tra văn bản

- Caption có rỗng hoặc chỉ chứa ký tự nhiễu không?
- Caption có mô tả đúng ảnh không?
- Có spam, boilerplate, URL, HTML hoặc metadata không liên quan không?
- Ngôn ngữ và độ dài có tương thích text encoder không?
- Caption có chứa thông tin không xuất hiện trong ảnh không?

### 12.3. Kiểm tra pair alignment

Ảnh và caption phải cùng sample/source. Với dữ liệu crawl, index mismatch có thể khiến ảnh A ghép với caption B. Cần lưu stable pair ID, source ID và provenance để audit.

## 13. Caption quality và mức độ cụ thể

Caption “a photo” quá chung, có thể phù hợp với hàng triệu ảnh. Caption “a red bicycle leaning against a brick wall beside a street sign” cung cấp nhiều tín hiệu hơn nếu đúng với ảnh.

Tuy nhiên, caption dài không luôn tốt:

- Có thể chứa chi tiết không nhìn thấy.
- Có thể mô tả bối cảnh không liên quan.
- Có thể chứa nội dung SEO/boilerplate.
- Có thể ưu tiên một đối tượng và bỏ qua đối tượng khác.

Một tập caption tốt cần cân bằng tính chính xác, tính cụ thể và đa dạng cách diễn đạt. Không tạo caption synthetic bằng model rồi xem như ground truth nếu chưa kiểm tra chất lượng.

## 14. Image preprocessing và augmentation

Image preprocessing cần khớp với pretrained vision encoder:

- Resize/crop đúng resolution.
- Convert color channels đúng.
- Normalize theo mean/std phù hợp.
- Giữ aspect ratio nếu task cần bảo toàn hình dạng.
- Áp dụng augmentation có kiểm soát.

Random crop, flip, color jitter và blur có thể cải thiện robustness, nhưng có thể làm mất đối tượng/thuộc tính mà caption nhắc tới. Với contrastive image-text learning, augmentation phải giữ semantic correspondence.

### 14.1. Crop và caption mismatch

Ảnh gốc có xe đạp và người, caption mô tả cả hai. Nếu random crop chỉ còn người, caption toàn ảnh không còn hoàn toàn đúng với view được đưa vào model. Có thể:

- Giảm crop aggressiveness.
- Dùng multi-crop strategy có caption phù hợp.
- Giữ ảnh resize có letterbox.
- Dùng caption ngắn chỉ mô tả phần nội dung ổn định qua crop.

## 15. Text preprocessing và multilingual data

Text encoder cần tokenizer đúng checkpoint. Với tiếng Việt, cần kiểm tra:

- Dấu tiếng Việt và Unicode normalization.
- Tokenization từ ghép/từ có dấu.
- Truncation với caption dài.
- Code-switching và ngôn ngữ hỗn hợp.
- Chất lượng pretrained multilingual text encoder.

Nếu text encoder chỉ được pretrain chủ yếu trên tiếng Anh, caption tiếng Việt có thể tạo embedding kém phân biệt. Có thể dùng multilingual encoder, fine-tune với paired Vietnamese data hoặc dịch prompt, nhưng bản dịch cũng có thể làm mất sắc thái.

### 15.1. Unicode normalization

Một số chuỗi có thể biểu diễn cùng ký tự bằng Unicode code points khác nhau. Chuẩn hóa Unicode (ví dụ NFC) giúp giảm khác biệt không cần thiết trước tokenization, nhưng cần dùng nhất quán ở train và inference.

### 15.2. Ngôn ngữ và shared space

Nếu model train trên nhiều ngôn ngữ, text encoder có thể học nhiều ngôn ngữ về cùng không gian ảnh. Cần đánh giá retrieval theo từng ngôn ngữ; aggregate metric có thể che giấu chất lượng thấp của ngôn ngữ ít dữ liệu.

## 16. Contrastive batch construction

Mỗi batch cần tạo các cặp positive có thể phân biệt. Một baseline dùng một ảnh và một caption duy nhất cho mỗi row:

\[
\{(I_i,T_i)\}_{i=1}^{B}.
\]

Batch sampler nên:

- Tránh lặp cùng image ID trong batch nếu dùng diagonal labels.
- Tránh lặp caption IDs.
- Giữ phân bố chủ đề/ngôn ngữ đủ đa dạng.
- Không để một source hoặc near-duplicate group chiếm phần lớn batch.
- Ghi nhận pair IDs để có thể tạo positive masks khi cần.

Batch càng lớn thường có nhiều in-batch negatives hơn, nhưng tăng memory và khả năng xuất hiện false negatives. Batch size không phải mục tiêu tự thân; cần so sánh retrieval metrics và training stability.

### 16.1. Hard negatives

Hard negatives là ảnh hoặc caption có similarity cao nhưng không phải cặp đúng. Chúng giúp mô hình phân biệt các nội dung gần nhau, ví dụ “a black dog” và “a black cat”.

Hard negative mining có thể dùng model hiện tại để truy hồi candidates, sau đó chọn những cặp không khớp đã được xác minh. Nếu chỉ lấy top similar pair mà không kiểm tra, nhiều hard negatives thực chất là false negatives hoặc alternate captions đúng.

### 16.2. Negative sampling distribution

Uniform negatives, popularity-based negatives và in-batch negatives tạo ra các candidate distributions khác nhau. Training objective tối ưu phân biệt trong phân phối negatives đã chọn; thay distribution sẽ thay bài toán mà model học. Ghi rõ sampler, số negatives và filtering policy.

## 17. Symmetric loss và batch labels

Với batch có một positive ở diagonal:

\[
y=[0,1,\ldots,B-1].
\]

Code PyTorch tối giản:

~~~python
import torch
import torch.nn.functional as F

def symmetric_clip_loss(image_embeds, text_embeds, logit_scale):
    # Embeddings phải có shape [B, D] và đã L2-normalize.
    if image_embeds.shape != text_embeds.shape:
        raise ValueError("Image/text embeddings phải cùng shape")

    logits_per_image = logit_scale * (
        image_embeds @ text_embeds.T
    )
    logits_per_text = logits_per_image.T
    labels = torch.arange(
        image_embeds.size(0), device=image_embeds.device
    )

    loss_i2t = F.cross_entropy(logits_per_image, labels)
    loss_t2i = F.cross_entropy(logits_per_text, labels)
    return 0.5 * (loss_i2t + loss_t2i)
~~~

Hàm trên giả định mỗi hàng/cột chỉ có đúng một positive ở diagonal. Nếu batch có duplicate images, multiple captions hoặc known semantic positives, cần thay labels bằng multi-positive mask/objective.

## 18. PyTorch: mô hình image-text hai tower

Ví dụ dưới đây dùng ResNet18 làm image encoder và Transformer encoder nhỏ làm text encoder. Đây là mô hình minh họa để hiểu shape và luồng dữ liệu; thực tế thường dùng pretrained vision/text encoders mạnh hơn.

~~~python
import torch
from torch import nn
import torch.nn.functional as F
from torchvision.models import resnet18, ResNet18_Weights

class ImageTower(nn.Module):
    def __init__(self, embed_dim):
        super().__init__()
        backbone = resnet18(weights=ResNet18_Weights.DEFAULT)
        feature_dim = backbone.fc.in_features
        backbone.fc = nn.Identity()
        self.backbone = backbone
        self.projection = nn.Linear(feature_dim, embed_dim)

    def forward(self, images):
        features = self.backbone(images)
        embeds = self.projection(features)
        return F.normalize(embeds, p=2, dim=-1)

class TextTower(nn.Module):
    def __init__(
        self, vocab_size, max_length,
        embed_dim, width=256, heads=4, layers=4
    ):
        super().__init__()
        self.token_embedding = nn.Embedding(vocab_size, width)
        self.position_embedding = nn.Embedding(max_length, width)
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=width,
            nhead=heads,
            batch_first=True,
            norm_first=True,
        )
        self.transformer = nn.TransformerEncoder(
            encoder_layer, num_layers=layers
        )
        self.norm = nn.LayerNorm(width)
        self.projection = nn.Linear(width, embed_dim)

    def forward(self, input_ids, attention_mask):
        batch_size, seq_len = input_ids.shape
        positions = torch.arange(
            seq_len, device=input_ids.device
        ).unsqueeze(0).expand(batch_size, -1)

        x = (
            self.token_embedding(input_ids)
            + self.position_embedding(positions)
        )
        padding_mask = attention_mask.eq(0)
        x = self.transformer(
            x, src_key_padding_mask=padding_mask
        )

        valid = attention_mask.unsqueeze(-1).to(x.dtype)
        pooled = (x * valid).sum(dim=1)
        pooled = pooled / valid.sum(dim=1).clamp_min(1.0)
        pooled = self.norm(pooled)
        embeds = self.projection(pooled)
        return F.normalize(embeds, p=2, dim=-1)

class ImageTextModel(nn.Module):
    def __init__(
        self, vocab_size, max_length, embed_dim=256
    ):
        super().__init__()
        self.image_tower = ImageTower(embed_dim)
        self.text_tower = TextTower(
            vocab_size, max_length, embed_dim
        )
        self.logit_scale = nn.Parameter(
            torch.tensor(2.6592)  # log(1 / 0.07)
        )

    def forward(self, images, input_ids, attention_mask):
        image_embeds = self.image_tower(images)
        text_embeds = self.text_tower(
            input_ids, attention_mask
        )
        scale = self.logit_scale.exp().clamp(max=100)
        return image_embeds, text_embeds, scale
~~~

Text tower dùng mean pooling trên token hợp lệ; tokenizer phải tạo `attention_mask` chính xác. Đây là Transformer hai chiều minh họa, không nhất thiết tương thích với CLIP checkpoint vốn có tokenizer, causal mask, EOS pooling và normalization conventions riêng.

Image tower dùng ResNet18 pretrained nên input phải được resize/normalize theo weights tương ứng. Có thể lấy inference transform:

~~~python
image_weights = ResNet18_Weights.DEFAULT
image_eval_transform = image_weights.transforms()
~~~

Khi train, thêm augmentation phù hợp nhưng giữ normalization và semantic correspondence. Không dùng một transform chung cho mọi checkpoint; resolution, crop và mean/std có thể khác nhau.

## 19. Training loop

Batch từ `DataLoader` cần có:

- `images`: `[B, 3, H, W]`.
- `input_ids`: `[B, L]`.
- `attention_mask`: `[B, L]`.

Training:

~~~python
device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)
model = ImageTextModel(
    vocab_size=vocab_size,
    max_length=max_length,
    embed_dim=256,
).to(device)

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-4,
    weight_decay=1e-4,
)

for batch in train_loader:
    images = batch["images"].to(device)
    input_ids = batch["input_ids"].to(device)
    attention_mask = batch["attention_mask"].to(device)

    model.train()
    optimizer.zero_grad(set_to_none=True)
    image_embeds, text_embeds, scale = model(
        images, input_ids, attention_mask
    )
    loss = symmetric_clip_loss(
        image_embeds, text_embeds, scale
    )
    loss.backward()
    optimizer.step()
~~~

Learning rate ở đây là giá trị minh họa cho mô hình nhỏ. Khi dùng pretrained encoders, thường cần learning rate riêng cho backbone, projection heads và logit scale; có thể freeze encoder một giai đoạn rồi fine-tune với learning rate nhỏ hơn.

## 20. DataLoader và token padding

Ví dụ collate function giả định mỗi sample đã có image tensor và token IDs:

~~~python
import torch
from torch.nn.utils.rnn import pad_sequence

def collate_image_text(samples, pad_token_id):
    images = torch.stack(
        [sample["image"] for sample in samples]
    )
    token_sequences = [
        torch.tensor(sample["input_ids"], dtype=torch.long)
        for sample in samples
    ]
    input_ids = pad_sequence(
        token_sequences,
        batch_first=True,
        padding_value=pad_token_id,
    )
    attention_mask = input_ids.ne(pad_token_id).long()
    return {
        "images": images,
        "input_ids": input_ids,
        "attention_mask": attention_mask,
    }
~~~

Nếu tokenizer dùng một token ID vừa làm PAD vừa làm EOS, không thể tạo attention mask chỉ bằng `input_ids != pad_token_id`; hãy dùng attention mask do tokenizer trả về. Độ dài chuỗi phải giới hạn theo `max_length` và tokenizer/checkpoint tương ứng.

## 21. Pretrained encoders và fine-tuning

Trong thực tế, image-text models thường khởi tạo từ pretrained vision encoder và text encoder, sau đó học projection heads cùng contrastive objective. Có ba lựa chọn:

1. **Frozen encoders:** chỉ train projection heads.
2. **Partial fine-tuning:** mở một số block cuối của một hoặc cả hai towers.
3. **Full fine-tuning:** cập nhật toàn bộ encoders và projection heads.

Frozen encoders là baseline tiết kiệm compute; full fine-tuning tăng khả năng thích nghi nhưng có thể làm mất tri thức pretrained nếu learning rate quá lớn hoặc paired data nhỏ/nhiễu.

### 21.1. Learning rates riêng

Có thể dùng parameter groups:

\[
\eta_{\mathrm{projection}}>
\eta_{\mathrm{image\ encoder}},
\eta_{\mathrm{text\ encoder}}.
\]

Projection heads mới khởi tạo thường cần học nhanh hơn pretrained backbones. Có thể freeze backbones ở warm-up phase rồi mở dần các block cuối với learning rate thấp.

### 21.2. Freeze và BatchNorm

`requires_grad=False` ngăn cập nhật parameters bằng gradient, nhưng BatchNorm running statistics có thể thay đổi ở train mode. Nếu muốn giữ image backbone cố định, đặt backbone ở eval mode sau mỗi lần gọi `model.train()`. Khi unfreeze, chọn rõ BatchNorm policy theo batch size và target distribution.

### 21.3. Projection head và retrieval embedding

Nếu contrastive objective được tối ưu trên projected, normalized embeddings, inference cũng phải dùng đúng projection head và normalization. Không thay bằng raw encoder features khi so sánh similarity; đó là một không gian khác chưa chắc đã được alignment giữa modalities.

## 22. Distributed training và global negatives

Với nhiều GPU, mỗi GPU chỉ thấy local batch. Nếu loss tính trên local embeddings, số in-batch negatives chỉ bằng local batch size. Có thể gather embeddings từ các GPU để tạo global similarity matrix:

\[
S_{\mathrm{global}}=
Z_I^{\mathrm{global}}
(Z_T^{\mathrm{global}})^\top.
\]

Điều này tăng số negatives và thường hữu ích cho contrastive learning quy mô lớn. Tuy nhiên, phải:

- Gather embeddings đúng thứ tự giữa modalities.
- Xây labels theo global sample indices.
- Xử lý batch size không đều ở GPU cuối.
- Dùng gather có gradient nếu cần backprop xuyên qua embeddings của các rank khác.
- Mask duplicate/known positives sau gather.

All-gather không gradient có thể làm gradient flow khác với global-batch objective mong muốn. Hãy dùng implementation distributed contrastive loss đã kiểm tra và đồng bộ cách xử lý gradient giữa ranks.

### 22.1. Global labels

Nếu mỗi rank có local batch \(b\), world size \(W\) và các samples được xếp nối theo rank, target index cho sample local index \(k\) trên rank \(r\) là:

\[
y_{r,k}=rb+k.
\]

Công thức này giả định mỗi rank có đúng \(b\) samples và embeddings được gather theo thứ tự rank. Với batch sizes khác nhau, cần tính offsets từ prefix sums thay vì dùng \(rb\).

## 23. Mixed precision và numerical stability

Image/text encoders thường tốn memory và compute. Mixed precision (FP16/BF16) có thể tăng throughput, nhưng similarity logits và loss nên được tính ở dtype đủ ổn định:

~~~python
with torch.autocast(
    device_type="cuda", dtype=torch.float16
):
    image_embeds, text_embeds, scale = model(
        images, input_ids, attention_mask
    )

logits = (
    scale.float()
    * (image_embeds.float() @ text_embeds.float().T)
)
labels = torch.arange(
    logits.size(0), device=logits.device
)
loss = 0.5 * (
    torch.nn.functional.cross_entropy(logits, labels)
    + torch.nn.functional.cross_entropy(logits.T, labels)
)
~~~

Đoạn mã minh họa tính logits/loss bằng FP32 sau encoder autocast. Với FP16, dùng `GradScaler` theo PyTorch AMP recipe; BF16 thường không cần loss scaling trên hardware hỗ trợ. Không ép toàn bộ model/optimizer state về half precision nếu chưa hiểu tác động numerical stability.

## 24. Image-to-text retrieval

Cho query image \(I_q\), tính embedding \(\hat z_{I_q}\), rồi similarity với tất cả text candidate embeddings:

\[
s_j=\hat z_{I_q}^\top\hat z_{T_j}.
\]

Sắp xếp giảm dần và trả top \(K\) captions:

\[
\operatorname{TopK}_{T}(I_q)=
\operatorname{argsort}_{j}(-s_j)_{1:K}.
\]

Nếu text catalog lớn, tiền tính text embeddings và dùng vector index để truy hồi.

## 25. Text-to-image retrieval

Cho query text \(T_q\), tính \(\hat z_{T_q}\) và similarity với image embeddings:

\[
s_i=\hat z_{T_q}^\top\hat z_{I_i}.
\]

Trả top \(K\) ảnh. Ảnh embeddings thường được tính offline và lưu trong ANN index; text query được encode online.

### 25.1. Cosine similarity và ranking

Khi cả hai vector L2-normalized, dot product là cosine similarity. Giá trị cao hơn nghĩa là hai embedding gần nhau theo geometry đã học, không phải xác suất tuyệt đối rằng caption mô tả đúng ảnh.

## 26. Retrieval metrics

Với mỗi query, có tập relevant candidates \(R_q\) và top-K results.

### 26.1. Recall@K

\[
\operatorname{Recall@K}(q)=
\frac{|R_q\cap\operatorname{TopK}(q)|}
{|R_q|}.
\]

Recall@K đo tỷ lệ relevant candidates được truy hồi. Nếu mỗi query chỉ có một ground-truth pair, Recall@K tương đương Hit Rate@K.

### 26.2. Mean Reciprocal Rank

\[
\operatorname{RR}(q)=
\frac{1}{\operatorname{rank}_q(r_q)},
\]

với \(r_q\) là relevant candidate đầu tiên; nếu không có relevant candidate trong ranking scope, RR bằng 0. MRR là trung bình RR trên queries.

### 26.3. NDCG@K

NDCG đánh giá thứ tự của nhiều relevant candidates, có thể dùng graded relevance:

\[
\operatorname{DCG@K}(q)=
\sum_{r=1}^{K}
\frac{2^{rel_r}-1}{\log_2(r+1)},
\]

\[
\operatorname{NDCG@K}(q)=
\frac{\operatorname{DCG@K}(q)}
{\operatorname{IDCG@K}(q)}.
\]

### 26.4. Report cả hai chiều

Image-to-text và text-to-image có candidate distributions khác nhau. Nên báo riêng:

- Image-to-text Recall@1, Recall@5, Recall@10.
- Text-to-image Recall@1, Recall@5, Recall@10.
- MRR/NDCG nếu có nhiều relevant captions/images.
- Metric theo ngôn ngữ, category, source và độ dài caption.

Không gộp hai chiều thành một con số duy nhất nếu điều đó che giấu chênh lệch.

### 26.5. Recall@K code minh họa

~~~python
def recall_at_k(ranked_ids, relevant_ids, k):
    relevant = set(relevant_ids)
    if not relevant:
        return None
    top_k = set(ranked_ids[:k])
    return len(top_k & relevant) / len(relevant)
~~~

Khi tính metric toàn dataset, chỉ aggregate queries có ground-truth relevant set hợp lệ và báo rõ cách xử lý queries không có positive. Với nhiều captions/images hợp lệ cho một query, `relevant_ids` phải chứa toàn bộ known positives theo benchmark protocol.

## 27. Candidate set và evaluation protocol

Metric retrieval phụ thuộc candidate set. Đánh giá trên 100 random negatives dễ hơn rất nhiều so với toàn bộ catalog. Khi dùng sampled evaluation, cần ghi:

- Số lượng negatives mỗi query.
- Sampling distribution.
- Có loại duplicate/known positives không.
- Candidate catalog snapshot.
- Ground-truth positives được định nghĩa ra sao.

Full-catalog evaluation gần serving hơn nhưng tốn compute. Có thể đánh giá exact retrieval trên subset có kiểm soát và ANN retrieval trên catalog lớn, đồng thời báo recall loss của ANN so với exact nearest neighbors.

### 27.1. Data split và leakage

Không chia ngẫu nhiên từng cặp nếu cùng ảnh, cùng video frame hoặc near-duplicate captions xuất hiện ở cả train và test. Nên split theo source/entity/group; với dữ liệu thay đổi theo thời gian, cân nhắc temporal split.

Nếu cùng một ảnh có nhiều captions, tất cả captions của ảnh đó nên được quản lý cùng group khi tạo split, trừ khi mục tiêu benchmark chủ đích đánh giá caption generalization trên ảnh đã thấy.

## 28. Zero-shot classification

Image-text shared space có thể dùng để phân loại ảnh mà không train classifier head riêng cho target classes. Với mỗi class \(c\), tạo prompt:

\[
p_c=\text{“a photo of a }c\text{”}.
\]

Encode prompt thành normalized text prototype:

\[
z_c=\operatorname{normalize}(g_\phi(p_c)).
\]

Encode ảnh thành \(z_I\), rồi tính logits:

\[
\ell_c=\alpha z_I^\top z_c,
\]

trong đó \(\alpha\) là logit scale. Dự đoán class có similarity cao nhất:

\[
\hat c=\arg\max_c \ell_c.
\]

### 28.1. Prompt templates

Prompt template ảnh hưởng kết quả. Có thể thử:

- “a photo of a {class}”
- “a close-up photo of a {class}”
- “an image of a {class}”
- “a {class} in the wild”

Template phải phù hợp domain. Prompt “a photo of a chest X-ray showing {class}” có thể hợp hơn template ảnh tự nhiên khi làm zero-shot trên X-ray.

### 28.2. Prompt ensembling

Với nhiều prompts cho một class, encode từng prompt, chuẩn hóa và lấy trung bình:

\[
z_c=
\operatorname{normalize}
\left(
\frac1M\sum_{m=1}^{M}z_{c,m}
\right).
\]

Prompt ensembling có thể giảm phụ thuộc vào một câu mẫu nhưng cần chọn templates trên validation; không dùng test labels để tối ưu prompt.

### 28.3. Zero-shot không có nghĩa không cần đánh giá

Zero-shot chỉ nói không fine-tune classifier trên target labels. Vẫn cần kiểm tra class imbalance, calibration, domain shift và performance theo subgroup. Model có thể có bias theo background, style hoặc nguồn dữ liệu.

### 28.4. PyTorch zero-shot logits

Giả sử model có `image_tower` và `text_tower` trả embeddings đã L2-normalize:

~~~python
@torch.no_grad()
def zero_shot_logits(
    model, images, class_input_ids, class_attention_mask
):
    model.eval()
    image_embeds = model.image_tower(images)
    text_embeds = model.text_tower(
        class_input_ids, class_attention_mask
    )
    scale = model.logit_scale.exp().clamp(max=100)
    return scale * (image_embeds @ text_embeds.T)

# class_input_ids: [num_classes, sequence_length]
# output logits: [batch_size, num_classes]
~~~

`class_input_ids` được tạo từ prompt của từng lớp theo đúng tokenizer. Nếu mỗi lớp có nhiều templates, encode tất cả prompts rồi gộp normalized prototypes theo quy tắc đã chọn.

## 29. Inference và vector index

Sau khi huấn luyện:

1. Chọn image/text encoder, projection heads và tokenizer đúng checkpoint.
2. Encode toàn bộ gallery images hoặc caption catalog.
3. L2-normalize embeddings.
4. Lưu vector cùng stable IDs và metadata.
5. Xây exact matrix index hoặc approximate nearest-neighbor (ANN) index.
6. Encode query ở modality còn lại.
7. Truy hồi top K bằng cosine/dot product.
8. Áp dụng business filters và hiển thị kết quả.

### 29.1. Tiền tính embeddings

Ví dụ encode một gallery:

~~~python
@torch.no_grad()
def encode_image_gallery(model, image_loader, device):
    model.eval()
    all_embeddings = []
    all_ids = []

    for batch in image_loader:
        images = batch["images"].to(device)
        embeddings = model.image_tower(images)
        all_embeddings.append(embeddings.cpu())
        all_ids.extend(batch["image_ids"])

    return torch.cat(all_embeddings, dim=0), all_ids
~~~

Gallery loader phải không shuffle nếu IDs được thu thập theo cùng thứ tự batch. Nếu distributed encoding, cần gather cả IDs và embeddings đúng thứ tự trước khi xây index. Khi catalog thay đổi, chỉ recompute/update các vectors bị ảnh hưởng và giữ index version đồng bộ với model version.

### 29.2. Exact top-K

Với gallery embedding matrix \(G\in\mathbb R^{N\times d}\) đã chuẩn hóa và query \(q\in\mathbb R^d\):

\[
s=Gq.
\]

Top-K là các phần tử có score cao nhất. Với gallery nhỏ, exact matrix multiplication đơn giản và dễ kiểm tra; với gallery lớn, ANN giúp giảm latency nhưng có thể mất một phần nearest neighbors.

### 29.3. ANN recall và semantic recall

Hai phép đo cần tách:

- **ANN recall:** tỷ lệ exact nearest neighbors được ANN index tìm lại.
- **Semantic retrieval recall:** tỷ lệ ground-truth relevant images/captions xuất hiện trong top K.

ANN có thể có recall cao so với exact neighbors nhưng exact model neighbors vẫn không phù hợp về ngữ nghĩa. Cần báo cả index approximation quality và relevance metrics.

## 30. Calibration và similarity scores

Cosine similarity không phải xác suất. Score 0.32 không có nghĩa 32% khả năng ảnh khớp caption. Softmax trên một candidate set tạo phân phối tương đối phụ thuộc candidates có mặt; thêm/bớt candidates có thể thay đổi xác suất.

Nếu ứng dụng cần confidence:

- Calibrate trên validation pairs và non-matching pairs theo deployment distribution.
- Xem xét temperature scaling hoặc thresholding.
- Báo false accept/false reject ở các thresholds.
- Đánh giá theo domain, language và candidate density.

Không chuyển similarity thành xác suất bằng sigmoid tùy tiện rồi diễn giải như xác suất đúng.

## 31. Fine-grained alignment và giới hạn của global embeddings

Một global image embedding và một global text embedding nén toàn bộ nội dung thành một vector. Điều này hiệu quả cho retrieval nhưng có thể bỏ qua chi tiết cục bộ:

- Số lượng đối tượng.
- Thuộc tính nhỏ như màu của vật thể phụ.
- Quan hệ trái/phải, trước/sau.
- Văn bản nhỏ trong ảnh.
- Quan hệ giữa nhiều đối tượng.

Nếu task cần alignment chi tiết, có thể dùng:

- Region-level image embeddings và phrase embeddings.
- Token-patch contrastive alignment.
- Cross-attention reranker trên top candidates.
- Late interaction thay vì một vector toàn cục.
- OCR/object detector features bổ sung.

Dual encoder thường phù hợp để candidate retrieval; cross-encoder hoặc reranker có thể đánh giá chi tiết các cặp top candidates với chi phí cao hơn.

## 32. Data bias, privacy và provenance

Image-text corpora thu thập từ web có thể chứa:

- Copyrighted images hoặc nội dung có điều khoản sử dụng khác nhau.
- Dữ liệu cá nhân/nhận dạng được.
- Caption sai, spam, watermark và metadata nhúng.
- Bias về ngôn ngữ, địa lý, văn hóa, giới tính hoặc nghề nghiệp.
- Nội dung nhạy cảm và unsafe associations.

Pipeline cần có provenance, quyền sử dụng, retention policy và quy trình xử lý dữ liệu theo chính sách của dự án. Không nên coi caption web là ground truth khách quan.

### 32.1. Bias trong embedding space

Model có thể liên kết một nghề nghiệp với một giới tính hoặc một địa điểm với một nhóm người do phân phối dữ liệu. Similarity cao có thể phản ánh bias của corpus thay vì quan hệ đúng. Cần đánh giá theo subgroup và tạo counterfactual prompts có kiểm soát.

### 32.2. Privacy leakage

Embeddings không mặc nhiên vô hại hoặc ẩn danh. Chúng có thể giữ thông tin nhận dạng hoặc cho phép truy hồi nội dung nhạy cảm nếu gallery có dữ liệu tương ứng. Kiểm soát access, retention, indexing và query logging.

## 33. Ablation study

Để biết thành phần nào cải thiện image-text alignment, có thể so sánh:

| Experiment | Image encoder | Text encoder | Loss/data setup |
|---|---|---|---|
| A | Frozen pretrained | Frozen pretrained | Train projection heads |
| B | Partial fine-tune | Frozen | Symmetric contrastive |
| C | Partial fine-tune | Partial fine-tune | Symmetric contrastive |
| D | Full fine-tune | Full fine-tune | Symmetric contrastive |
| E | Best encoder setup | Best encoder setup | Multi-positive mask |
| F | Best encoder setup | Best encoder setup | Hard-negative mix |

Giữ cùng data splits, image resolution, tokenizer, batch size, training budget và retrieval candidate protocol. Khi thay batch size hoặc số negatives, ghi rõ vì objective đã thay đổi.

## 34. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Ảnh ghép sai caption | Học alignment nhiễu | Audit pair IDs và provenance |
| Không L2-normalize embeddings | Norm chi phối dot product | Normalize trước similarity |
| Chỉ train một chiều | Modality còn lại truy hồi kém | Dùng symmetric contrastive loss |
| Duplicate pairs trong batch | False negatives trên diagonal objective | Deduplicate hoặc multi-positive mask |
| Batch quá nhỏ | Ít negatives, objective dễ | Tăng batch/global negatives có kiểm soát |
| Hard negatives không xác minh | Positive bị gán nhầm negative | Audit candidates và dùng known-positive masks |
| Caption truncate | Mất chi tiết cuối câu | Theo dõi token length và context limit |
| Crop loại mất subject | Ảnh không còn khớp caption | Giảm crop hoặc đồng bộ caption/view |
| Tokenizer sai checkpoint | Text representation không tương thích | Dùng tokenizer đúng encoder |
| Mean pooling tính cả padding | Embedding bị nhiễu | Mask PAD tokens |
| Split caption ngẫu nhiên | Cùng ảnh/source lọt vào train/test | Group split theo source/image |
| Chỉ đánh giá sampled negatives | Metric lạc quan | Full catalog hoặc protocol được mô tả rõ |
| Gộp hai chiều retrieval | Che giấu chênh lệch | Báo riêng I2T và T2I |
| Xem cosine như xác suất | Confidence sai | Calibration trên validation |
| Chỉ dùng global embedding cho chi tiết nhỏ | Mất quan hệ cục bộ | Region/patch alignment hoặc reranker |
| Index không đồng bộ model | Similarities sai | Version hóa encoder và vector index |

## 35. Quy trình xây dựng image-text shared embedding

1. **Xác định use case:** text-to-image, image-to-text, zero-shot classification hay semantic search.
2. **Kiểm tra cặp dữ liệu:** image-caption alignment, duplicates, provenance và ngôn ngữ.
3. **Chia split theo group/source:** tránh near-duplicate leakage.
4. **Chọn pretrained encoders:** xác minh tokenizer, image transforms và feature dimensions.
5. **Thiết kế projection heads:** cùng embedding dimension.
6. **Chuẩn hóa embeddings:** L2 normalize và kiểm tra norms.
7. **Thiết lập contrastive objective:** symmetric InfoNCE, temperature và in-batch negatives.
8. **Xử lý multiple positives:** duplicate masks hoặc multi-positive loss.
9. **Huấn luyện:** batch sampler, optimizer groups, mixed precision và distributed gathering nếu cần.
10. **Đánh giá retrieval:** I2T/T2I Recall@K, MRR/NDCG và subgroup metrics.
11. **Đánh giá zero-shot:** prompt templates và per-class metrics.
12. **Triển khai:** tiền tính vectors, ANN index, model/index versioning và monitoring.
13. **Audit bias và privacy:** provenance, subgroup performance và access controls.

## 36. Bài tập thực hành

### Bài A — Shared embedding

Image encoder tạo vector 768 chiều; text encoder tạo vector 512 chiều.

1. Vì sao chưa thể trực tiếp tính dot product?
2. Projection heads cần tạo output dimension nào?
3. Vì sao thường L2-normalize sau projection?

### Bài B — Similarity matrix

Batch có 3 cặp đúng. Similarity matrix:

\[
S=
\begin{bmatrix}
0.9&0.1&0.2\\
0.3&0.8&0.4\\
0.2&0.5&0.7
\end{bmatrix}.
\]

1. Positive index của từng ảnh là gì?
2. Với temperature \(\tau=0.5\), logits matrix là gì?
3. Vì sao cần thêm loss text-to-image?

### Bài C — False negatives

Hai ảnh khác nhau cùng mô tả một con mèo đang ngủ. Caption “a sleeping cat” là positive cho cả hai ảnh.

1. Vì sao diagonal-only loss có thể tạo false negative?
2. Đề xuất hai cách xử lý.
3. Khi nào multi-positive mask cần dùng ở cả hai chiều?

### Bài D — Temperature

Một mô hình có cosine similarities `[0.8, 0.5, 0.1]`.

1. Viết logits khi \(\tau=0.2\).
2. Điều gì xảy ra với softmax khi giảm temperature?
3. Vì sao temperature quá nhỏ có thể gây vấn đề?

### Bài E — Data split

Một ảnh sản phẩm có 5 captions và 3 ảnh gần trùng từ cùng một video clip.

1. Vì sao random split theo từng pair có thể leakage?
2. Nên group theo khóa nào?
3. Khi nào có thể chủ đích cho cùng ảnh xuất hiện ở train và test?

### Bài F — Retrieval metrics

Với một text query, có 4 relevant images. Top-5 retrieval tìm thấy 3 ảnh relevant.

1. Recall@5 là bao nhiêu?
2. Nếu relevant đầu tiên ở rank 2, reciprocal rank bằng bao nhiêu?
3. Metric nào phản ánh thêm thứ tự của nhiều relevant images?

### Bài G — Zero-shot classification

Có ba classes: `cat`, `dog`, `horse`. Image embedding đã chuẩn hóa; text prototypes cũng đã chuẩn hóa.

1. Tính logits cần dùng phép toán nào?
2. Dự đoán class bằng cách nào?
3. Vì sao prompt template ảnh hưởng kết quả?

### Bài H — Serving

Catalog có 10 triệu ảnh, mỗi embedding có 512 float32 dimensions.

1. Dung lượng thô của vector matrix xấp xỉ bao nhiêu byte?
2. Vì sao có thể cần ANN thay cho exact search?
3. Cần đo hai loại recall nào khi dùng ANN?

## 37. Tự đối chiếu

**Bài A:** Hai vector khác chiều nên không thể dot product trực tiếp. Hai projection heads cần cùng output dimension, ví dụ 512 hoặc 768. L2 normalization làm dot product thành cosine similarity và loại ảnh hưởng trực tiếp của vector norm.

**Bài B:** Positive indices là `[0, 1, 2]`. Với \(\tau=0.5\), logits:

\[
\frac{S}{0.5}=
\begin{bmatrix}
1.8&0.2&0.4\\
0.6&1.6&0.8\\
0.4&1.0&1.4
\end{bmatrix}.
\]

Loss text-to-image buộc mỗi caption cũng truy hồi ảnh đúng; chỉ tối ưu image-to-text có thể khiến hai hướng không cân bằng.

**Bài C:** Caption của ảnh thứ hai nằm ngoài diagonal của ảnh thứ nhất nhưng vẫn đúng về ngữ nghĩa, nên bị coi là negative. Có thể deduplicate/group samples hoặc dùng multi-positive mask. Nếu nhiều ảnh/caption tương ứng được biết ở cả hai modality, cần xây positive masks nhất quán cho I2T và T2I.

**Bài D:** Logits khi \(\tau=0.2\) là `[4.0, 2.5, 0.5]`. Giảm temperature làm softmax sắc hơn và tăng chênh lệch giữa candidates. Quá nhỏ khiến model tập trung quá mạnh vào một số negatives, gradient nhạy với false negatives và có thể mất ổn định.

**Bài E:** Random pair split có thể đưa captions của cùng ảnh hoặc near-duplicate frames vào train và test, làm metric lạc quan. Group theo canonical image ID và video/source ID; các duplicate groups cần cùng split. Chỉ chủ đích reuse ảnh khi benchmark định nghĩa task là caption generalization trên ảnh đã quan sát, và phải nêu rõ protocol.

**Bài F:** Recall@5 \(=3/4=0.75\). Reciprocal rank của relevant đầu tiên ở rank 2 là \(1/2=0.5\). NDCG@K phản ánh thứ tự của nhiều relevant images.

**Bài G:** Logits là image embedding nhân với ma trận text prototypes chuyển vị, có thể nhân thêm logit scale. Dự đoán bằng `argmax`. Template thay đổi ngữ cảnh từ ngữ mà text encoder nhận, nên ảnh hưởng embedding prototype và similarity.

**Bài H:** Dung lượng thô \(10^7\times512\times4=20.480.000.000\) bytes, khoảng 20.48 GB theo hệ thập phân (xấp xỉ 19.1 GiB). Exact search trên 10 triệu vectors tốn compute/latency; ANN giảm chi phí với trade-off recall. Cần đo ANN recall so với exact nearest neighbors và semantic retrieval recall so với ground-truth relevant items.

## 38. Ghi nhớ

- Dual encoder dùng image tower và text tower, sau projection đưa embeddings về cùng dimension.
- L2 normalization giúp dot product trở thành cosine similarity.
- Symmetric contrastive loss tối ưu cả image-to-text và text-to-image retrieval.
- In-batch negatives hiệu quả nhưng có thể chứa false negatives.
- Một ảnh có thể có nhiều caption; duplicate/known positives cần được mask hoặc dùng multi-positive loss.
- Chất lượng pair alignment, tokenizer, image augmentation và split protocol quyết định chất lượng học.
- Retrieval cần báo riêng I2T và T2I; sampled metrics phụ thuộc candidate set.
- Zero-shot classification so sánh ảnh embedding với text prototypes của class prompts.
- Similarity không phải xác suất; cần calibration nếu ứng dụng yêu cầu confidence.
- ANN index cần đồng bộ với model version và đánh giá riêng ANN recall lẫn semantic recall.

Học ảnh và văn bản trong cùng embedding space tạo nền tảng cho cross-modal retrieval và zero-shot transfer. Một dual encoder hiệu quả cần cặp dữ liệu đáng tin, contrastive objective đúng, xử lý false negatives và evaluation protocol rõ ràng. Khi triển khai, cần giữ nhất quán encoder, projection, normalization và vector index để similarity có ý nghĩa như lúc huấn luyện.
