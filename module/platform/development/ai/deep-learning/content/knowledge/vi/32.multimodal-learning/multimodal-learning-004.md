# Cross-attention và trao đổi thông tin giữa các phương thức

> **Học phần:** **AI_DEEP_LEARNING** — chương **Học đa phương thức**. Một hệ thống đa phương thức có thể nhận ảnh, văn bản, âm thanh, video hoặc tín hiệu cảm biến cùng lúc. Mỗi phương thức thường được mã hóa thành một chuỗi vector có cấu trúc riêng. Cross-attention cho phép một phương thức dùng biểu diễn của mình làm truy vấn để chọn lọc thông tin từ phương thức khác. Nhờ đó, mô hình có thể liên kết từ ngữ với vùng ảnh, câu hỏi với frame video, transcript với đoạn âm thanh hoặc mô tả vận hành với chuỗi cảm biến. Bài học giải thích cơ chế Query-Key-Value, các kiểu trao đổi một chiều và hai chiều, cách xử lý alignment/mask, lựa chọn kiến trúc fusion, triển khai PyTorch và đánh giá xem trao đổi thông tin có thực sự cải thiện tác vụ hay không.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả cách encoder chuyển từng modality thành token hoặc latent representations.
2. Phân biệt self-attention và cross-attention.
3. Giải thích Query, Key, Value và công thức scaled dot-product attention.
4. Tính và kiểm tra shape của attention tensors trong multi-head cross-attention.
5. Phân biệt cross-attention một chiều, hai chiều và co-attention.
6. Chọn modality làm query theo mục tiêu tác vụ.
7. Xử lý padding mask, attention mask, causal mask và missing modalities.
8. Hiểu vai trò của positional, temporal và modality embeddings.
9. So sánh early fusion, intermediate fusion và late fusion.
10. Thiết kế cross-attention cho vision-language, audio-text, video-audio và sensor-text.
11. Cài đặt cross-attention block và bidirectional fusion bằng PyTorch.
12. Đánh giá alignment, robustness, ablation và chi phí tính toán.
13. Nhận diện các lỗi như lệch timestamp, mask sai, attention collapse và shortcut learning.
14. Diễn giải attention weights thận trọng, không đồng nhất chúng với lời giải thích nhân quả.

## 2. Bài toán trao đổi thông tin giữa các phương thức

### 2.1. Mỗi modality có cấu trúc biểu diễn riêng

Một mẫu đa phương thức có thể gồm:
- ảnh: lưới patch hoặc region features;
- văn bản: token embeddings;
- âm thanh: waveform frames, spectrogram patches hoặc audio tokens;
- video: chuỗi frame/clip tokens;
- chuỗi cảm biến: timestamped feature vectors;
- đồ thị: node hoặc subgraph embeddings.

Gọi biểu diễn của hai phương thức là:

\[
X^{(a)}\in\mathbb R^{L_a\times d_a},
\qquad
X^{(b)}\in\mathbb R^{L_b\times d_b}.
\]

Trong đó:
- \(L_a,L_b\): số token của từng modality;
- \(d_a,d_b\): chiều embedding;
- \(a,b\): tên modality, chẳng hạn text và image.

Độ dài token có thể khác nhau đáng kể. Một câu có vài chục token, ảnh có hàng trăm patch, còn video có thể có hàng nghìn frame/patch tokens. Chiều embedding cũng có thể khác nhau vì mỗi modality dùng encoder riêng.

### 2.2. Vì sao cần trao đổi thông tin?

Nếu chỉ mã hóa riêng từng modality rồi nối vector cuối, mô hình có thể khó học quan hệ chi tiết giữa các phần tử. Ví dụ:
- câu hỏi “Chiếc xe màu gì?” cần tập trung vào vùng xe trong ảnh;
- transcript cần liên kết với đoạn âm thanh tương ứng để xử lý từ đồng âm;
- mô tả “áp suất tăng sau khi van đóng” cần liên hệ với các timestamp trong chuỗi cảm biến;
- frame video cần được đối chiếu với âm thanh xảy ra cùng thời điểm.

Cross-attention tạo cơ chế để token của một modality truy xuất thông tin từ token của modality khác theo nội dung. Một token truy vấn có thể phân bổ trọng số khác nhau lên các token nguồn.

### 2.3. Từ encoder riêng tới fusion

Một kiến trúc phổ biến:

~~~text
Image ----------------> Image encoder ----> image tokens
                                               |
                                               |
Text -----------------> Text encoder -----> text tokens
                                               |
                                       Cross-attention
                                               |
                                      Fused representations
                                               |
                                      Task-specific head
                                               |
                                      Prediction / generation
~~~

Encoder riêng giúp mỗi modality học cấu trúc phù hợp. Cross-attention kết hợp chúng ở mức token. Head cuối thực hiện classification, retrieval, question answering, captioning, speech understanding hoặc dự báo.

Không bắt buộc mọi mô hình đều cần cross-attention. Nếu tác vụ chỉ cần so khớp hai embedding toàn cục, dual encoder và contrastive learning có thể hiệu quả hơn. Cross-attention hữu ích khi cần tương tác chi tiết hoặc conditioning theo từng token.

## 3. Self-attention và cross-attention

### 3.1. Self-attention

Self-attention dùng cùng một chuỗi biểu diễn để tạo Query, Key và Value:

\[
Q=XW_Q,\qquad K=XW_K,\qquad V=XW_V.
\]

Các token trong cùng modality tương tác với nhau. Ví dụ, token “nó” trong câu có thể chú ý tới một danh từ trước đó; patch ảnh có thể kết hợp thông tin từ các patch khác.

### 3.2. Cross-attention

Cross-attention dùng một chuỗi làm Query và chuỗi khác làm Key/Value:

\[
Q=X^{(a)}W_Q,
\]

\[
K=X^{(b)}W_K,\qquad V=X^{(b)}W_V.
\]

Do đó, các token của modality a truy xuất thông tin từ modality b. Ví dụ:
- text queries image: từ trong câu hỏi tìm vùng ảnh liên quan;
- image queries text: patch ảnh tìm token mô tả phù hợp;
- audio queries text: frame âm thanh truy xuất nội dung transcript;
- sensor queries text: timestamp cảm biến truy xuất hướng dẫn hoặc sự kiện liên quan.

### 3.3. Bảng phân biệt

| Thuộc tính | Self-attention | Cross-attention |
| --- | --- | --- |
| Query đến từ | Một chuỗi | Modality/query stream thứ nhất |
| Key đến từ | Cùng chuỗi | Modality/source stream thứ hai |
| Value đến từ | Cùng chuỗi | Modality/source stream thứ hai |
| Tương tác | Trong một modality | Giữa hai chuỗi/modality |
| Output length | Thường bằng query length = input length | Bằng query length |
| Ứng dụng | Modeling nội bộ | Conditioning và multimodal fusion |

Cross-attention không nhất thiết chỉ dùng giữa hai loại modality. Nó cũng có thể truy xuất từ latent queries tới memory tokens, từ decoder tới encoder outputs hoặc giữa hai nhóm token trong cùng modality.

## 4. Cơ chế Query-Key-Value

### 4.1. Chiếu tuyến tính

Với query stream \(X_q\in\mathbb R^{B\times L_q\times d_q}\) và source stream \(X_s\in\mathbb R^{B\times L_s\times d_s}\):

\[
Q=X_qW_Q,\quad K=X_sW_K,\quad V=X_sW_V.
\]

Sau projection, Q và K có cùng chiều \(d_k\); V có chiều \(d_v\). Batch dimension B được giữ nguyên.

### 4.2. Scaled dot-product attention

Attention weights:

\[
A=\operatorname{softmax}
\left(
\frac{QK^\top}{\sqrt{d_k}}+M
\right),
\]

trong đó M là mask/additive bias nếu có. Output:

\[
Z=AV.
\]

Shape thường gặp:

- Q: [B, Lq, dk];
- K: [B, Ls, dk];
- V: [B, Ls, dv];
- QKᵀ: [B, Lq, Ls];
- A: [B, Lq, Ls];
- Z: [B, Lq, dv].

Mỗi query token có một phân phối attention trên các source tokens hợp lệ. Tổng trọng số trên trục source bằng 1 nếu có ít nhất một key hợp lệ.

### 4.3. Vì sao chia cho căn bậc hai dk?

Khi chiều dk lớn, dot product có thể có phương sai lớn. Softmax dễ bão hòa, khiến gradient yếu hoặc tập trung quá mạnh vào một số key. Chia cho \(\sqrt{d_k}\) giúp kiểm soát scale của logits.

### 4.4. Multi-head attention

Multi-head attention chia representation thành H head. Mỗi head học một không gian truy xuất riêng:

\[
head_i=\operatorname{Attention}
(QW_i^Q,KW_i^K,VW_i^V).
\]

Ghép các head:

\[
MultiHead(Q,K,V)=
Concat(head_1,\ldots,head_H)W^O.
\]

Một head có thể tập trung vào quan hệ từ-vùng, head khác vào màu sắc hoặc thuộc tính. Tuy nhiên, không nên gán ý nghĩa cố định cho từng head nếu chưa phân tích thực nghiệm.

### 4.5. Shape với batch và multi-head

Sau khi tách head:

- Q: [B, H, Lq, dk];
- K: [B, H, Ls, dk];
- V: [B, H, Ls, dv];
- attention: [B, H, Lq, Ls];
- output: [B, H, Lq, dv].

Nếu model dimension d chia đều cho H head, thường \(d_k=d_v=d/H\). Trong implementation, projection có thể tạo tensor [B,L,H,dk] rồi transpose sang [B,H,L,dk].

### 4.6. Ví dụ text-to-image

Giả sử:
- text có 12 token;
- image encoder tạo 196 patch tokens;
- batch size 8;
- 8 attention heads;
- mỗi head có dimension 64.

Khi text queries image:
- Q: [8,8,12,64];
- K/V: [8,8,196,64];
- attention weights: [8,8,12,196];
- output: [8,8,12,64], sau khi ghép head có thể trở thành [8,12,512].

Mỗi token văn bản nhận thông tin tổng hợp từ 196 patch. Output giữ 12 query positions, không biến thành 196 positions.

## 5. Cross-attention một chiều, hai chiều và co-attention

### 5.1. Cross-attention một chiều

Một stream làm query, stream còn lại làm key/value:

\[
Z_a=CrossAttn(X_a,X_b).
\]

Ví dụ text queries image:

~~~text
Text tokens (queries) ----\
                           > Cross-attention ---> Text enriched by image
Image patches (keys/values)/
~~~

Output là text representation đã được điều kiện hóa bởi ảnh. Cách này phù hợp khi decoder hoặc task head cần sinh/ra quyết định theo một modality chính, còn modality kia đóng vai trò context.

Ví dụ:
- text decoder truy xuất image features khi sinh caption;
- question tokens truy xuất image patches trong visual question answering;
- sensor tokens truy xuất event description.

### 5.2. Cross-attention hai chiều

Hai hướng được tính riêng:

\[
Z_a=CrossAttn(X_a,X_b),
\]

\[
Z_b=CrossAttn(X_b,X_a).
\]

~~~text
Modality A ---- queries ----> Modality B
     ^                            |
     |                            v
     +------ Cross-attention <----+
        B queries over A
~~~

Hai hướng thường có projection và parameters riêng. Chúng cho phép cả hai modality cập nhật representation bằng ngữ cảnh từ modality kia.

Bidirectional không có nghĩa hai hướng phải dùng chung weights. Dùng chung weights chỉ hợp lý khi có giả định kiến trúc phù hợp về dimension và vai trò hai stream.

### 5.3. Co-attention

Co-attention là họ phương pháp cho nhiều modality trao đổi thông tin qua các attention modules. Một thiết kế có thể:
- cập nhật A từ B;
- cập nhật B từ A;
- lặp nhiều vòng;
- dùng một joint attention map hoặc hai map liên kết;
- thêm self-attention trong mỗi stream giữa các vòng trao đổi.

Tên gọi co-attention không chỉ một cấu trúc code duy nhất. Khi đọc paper hoặc mô tả model, cần kiểm tra chính xác query/key/value và thứ tự cập nhật.

### 5.4. Alternating self-attention và cross-attention

Một decoder có thể lặp:
1. self-attention trên target tokens;
2. cross-attention tới source modality;
3. feed-forward network.

Ví dụ text generation từ ảnh:
- self-attention giúp các từ đã sinh trao đổi ngữ cảnh;
- cross-attention giúp từ hiện tại truy xuất image tokens;
- causal mask ngăn decoder nhìn các token tương lai.

### 5.5. Joint latent queries

Một kiến trúc có thể dùng một tập latent queries học được để đọc nhiều modality. Latents truy xuất thông tin từ ảnh, audio hoặc text qua cross-attention, sau đó latent representations được xử lý nội bộ.

Ưu điểm là số query cố định có thể giảm chi phí khi nguồn có rất nhiều tokens. Hạn chế là latent bottleneck có thể làm mất chi tiết nếu số latent quá ít hoặc task cần alignment dày đặc.

## 6. Chọn modality làm query

### 6.1. Query stream quyết định output positions

Cross-attention output có số vị trí bằng số query tokens. Vì vậy, chọn query stream là một quyết định kiến trúc quan trọng.

- Text queries image: output giữ token positions của text.
- Image queries text: output giữ patch positions của image.
- Audio queries video: output giữ frame/audio positions của query stream.
- Learned queries source: output có số latent slots cố định.

Chọn query theo representation cần được cập nhật hoặc theo stream cần phát sinh output.

### 6.2. Task chính và modality hỗ trợ

Nếu tác vụ yêu cầu trả lời câu hỏi bằng ngôn ngữ, text decoder thường là query stream tự nhiên. Nếu tác vụ yêu cầu gán nhãn từng pixel, image tokens thường cần được cập nhật bằng text context rồi đưa qua decoder segmentation.

Một modality có thể là query ở layer này và source ở layer khác. Không có quy tắc cố định rằng text luôn làm query hoặc image luôn làm key/value.

### 6.3. Query length và compute

Chi phí attention cốt lõi tỷ lệ với:

\[
O(BHL_qL_sd_k)
\]

cho tính logits và weighted sum ở cùng bậc lớn. Nếu source có hàng chục nghìn tokens, việc cho tất cả query tokens truy xuất toàn bộ source có thể tốn memory và compute.

Có thể giảm chi phí bằng:
- pooling hoặc patch merging;
- source token pruning;
- local/windowed cross-attention;
- latent bottleneck;
- hierarchical retrieval;
- top-k hoặc sparse attention;
- giảm số query tokens.

Mỗi cách giảm compute có thể làm mất một số tương tác chi tiết. Đánh giá latency và chất lượng cùng nhau.

## 7. Alignment giữa các modality

### 7.1. Alignment không chỉ là cùng sample ID

Hai modality có thể cùng thuộc một mẫu nhưng không đồng bộ hoàn toàn:
- caption mô tả toàn ảnh chứ không mô tả mọi patch;
- transcript có thể lệch timestamp so với audio;
- video và audio có thể có độ trễ;
- sensor logs có thể được ghi ở tần suất khác nhau;
- văn bản sự kiện có thể tóm tắt cả một khoảng thời gian.

Cross-attention có thể học liên kết mềm, nhưng không tự sửa được mọi lỗi ghép cặp hoặc sai timestamp.

### 7.2. Alignment ở mức global, segment và token

Các mức alignment thường gặp:

| Mức | Đối tượng liên kết | Ví dụ |
| --- | --- | --- |
| Global | Một embedding với một embedding | Ảnh và caption |
| Region/patch | Vùng ảnh với token/span | Từ chỉ vật thể với patch |
| Segment | Đoạn audio/video với câu | Transcript segment và audio chunk |
| Frame/token | Frame với token thời gian | Video frame và subtitle token |
| Timestamp | Quan sát theo thời điểm | Sensor event và event text |

Cần chọn granularity theo downstream task. Global alignment có thể đủ cho retrieval; grounding cần alignment chi tiết hơn.

### 7.3. Positional embeddings

Attention không tự biết thứ tự token nếu không có thông tin vị trí. Có thể thêm:
- learned positional embeddings;
- sinusoidal embeddings;
- relative position bias;
- rotary position embeddings;
- modality-specific spatial/temporal encodings.

Ảnh patch có thể dùng tọa độ hàng/cột hoặc 2D positional encoding. Audio/video có thể dùng timestamp, frame index hoặc relative temporal bias. Văn bản dùng token positions.

### 7.4. Temporal alignment

Với audio/video hoặc sensor/text, thời điểm có thể quan trọng. Nếu audio frame i tương ứng khoảng thời gian khác video frame j, mô hình cần nhận thông tin timestamp hoặc alignment features.

Có thể dùng:
- absolute timestamps;
- relative time difference;
- temporal buckets;
- local time windows;
- alignment supervision;
- dynamic time warping hoặc forced alignment ở pipeline ngoài model.

Nếu chỉ nối token theo thứ tự index mà sampling rates khác nhau, mô hình có thể học quan hệ thời gian sai.

### 7.5. Alignment supervision và weak alignment

Alignment có thể được:
- giám sát bằng bounding boxes, timestamps hoặc word alignment;
- học yếu từ cặp image-caption hoặc audio-transcript;
- học không giám sát qua contrastive objectives;
- hình thành trong quá trình cross-attention.

Weakly paired data không đảm bảo mỗi token có một vùng tương ứng duy nhất. Không ép attention map thành one-to-one alignment nếu ngữ nghĩa thực tế nhiều-nhiều hoặc một-nhiều.

## 8. Attention masks

### 8.1. Padding mask

Các chuỗi có độ dài khác nhau thường được padding về cùng length. Padding tokens không được phép làm nguồn thông tin.

Trong PyTorch MultiheadAttention, key_padding_mask có shape [B,Ls]; giá trị True đánh dấu key position bị bỏ qua.

Cần phân biệt:
- query padding: output tại query padding có thể cần bỏ khỏi loss;
- key/value padding: phải chặn khỏi attention;
- label padding: phải được mask trong loss.

Chỉ mask key/value không tự động bảo đảm output tại query padding không được sử dụng.

### 8.2. Attention mask

Attention mask điều khiển cặp query-key nào được phép tương tác. Có thể là:
- causal mask;
- local window mask;
- block-sparse mask;
- modality constraint mask;
- timestamp-based mask.

Với boolean attention mask trong PyTorch MultiheadAttention, True thường biểu thị vị trí bị cấm. Với float mask, giá trị được cộng vào attention logits; giá trị âm rất lớn có thể loại bỏ vị trí.

Luôn kiểm tra semantics của API đang dùng vì các API attention khác nhau có thể dùng quy ước mask khác nhau.

### 8.3. Causal mask

Trong autoregressive generation, query tại thời điểm t chỉ được truy cập source positions không vượt quá giới hạn thông tin hợp lệ. Nếu cross-attention đọc một memory cố định đã có đầy đủ tại origin, causal mask có thể không cần. Nếu source là stream tương lai hoặc đồng bộ online, cần ràng buộc theo thời điểm.

Không tạo triangular mask chỉ vì tensor có dạng sequence. Hãy xác định chính xác quan hệ timestamp và điều kiện triển khai.

### 8.4. Local temporal mask

Với audio/video đồng bộ, có thể giới hạn mỗi query chỉ nhìn source tokens trong khoảng thời gian gần:

\[
M_{ij}=
\begin{cases}
0,& |t_i-t_j|\le \delta\\
-\infty,& \text{otherwise}.
\end{cases}
\]

Giới hạn delta giúp giảm nhiễu và compute, nhưng có thể bỏ mất quan hệ dài hạn. Có thể dùng nhiều window hoặc thêm global tokens để giữ thông tin xa.

### 8.5. All-masked rows

Nếu một query không có key hợp lệ nào, softmax trên toàn bộ logits bị mask có thể tạo NaN tùy implementation. Cần bảo đảm mỗi query hợp lệ có ít nhất một key được phép, hoặc xử lý riêng trường hợp modality vắng mặt.

## 9. Kiến trúc fusion đa phương thức

### 9.1. Early fusion

Kết hợp feature hoặc token ở sớm, trước phần lớn modeling:

~~~text
Image tokens --\
Text tokens ----+--> Joint token sequence --> Shared transformer
Audio tokens ---/
~~~

Ưu điểm:
- modality tương tác sớm;
- model có thể học joint features từ đầu.

Hạn chế:
- cần căn chỉnh dimension và tokenization;
- sequence dài làm compute lớn;
- modality mạnh có thể lấn át modality yếu;
- khó dùng encoder pretrained độc lập mà không điều chỉnh.

### 9.2. Intermediate fusion

Mỗi modality có encoder riêng, sau đó trao đổi qua cross-attention ở một số layer:

~~~text
Image --> Image encoder ----\
                              Cross-attention blocks --> Joint features
Text ---> Text encoder -----/
~~~

Ưu điểm:
- giữ được inductive bias riêng từng modality;
- dễ dùng pretrained encoders;
- kiểm soát vị trí và mức trao đổi.

Hạn chế:
- tăng độ phức tạp;
- cần chọn layer và chiều trao đổi;
- alignment sai vẫn ảnh hưởng model.

### 9.3. Late fusion

Mỗi modality được mã hóa độc lập tới embedding/logits rồi mới kết hợp:

~~~text
Image --> Encoder --> image embedding --\
                                         +--> Fusion head --> Prediction
Text ---> Encoder --> text embedding ---/
~~~

Ưu điểm:
- đơn giản;
- dễ xử lý modality độc lập;
- phù hợp retrieval hoặc ensemble.

Hạn chế:
- mất tương tác token-level;
- khó grounding chi tiết;
- không dễ conditioning generation trên các vùng nguồn.

### 9.4. Dual encoder và cross-encoder

Dual encoder mã hóa hai modality độc lập thành embeddings rồi tính similarity. Có thể dùng contrastive loss và index một modality để retrieval nhanh.

Cross-encoder cho phép tokens của hai modality tương tác bằng cross-attention trước khi tạo score. Nó thường biểu diễn tương tác chi tiết tốt hơn nhưng phải chạy model cho từng cặp query-candidate, tốn compute hơn.

Một hệ thống retrieval có thể dùng dual encoder để lấy top-k candidates, sau đó cross-encoder rerank.

### 9.5. Bảng chọn fusion

| Thiết kế | Mức tương tác | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Early fusion | Rất sớm | Học joint features sâu | Sequence lớn, alignment khó |
| Intermediate cross-attention | Theo layer | Giữ encoder riêng và trao đổi chọn lọc | Cần thiết kế block/mask |
| Late fusion | Sau encoder | Đơn giản, dễ scale | Thiếu token-level grounding |
| Dual encoder | Embedding-level | Retrieval hiệu quả, cache được | Interaction hạn chế |
| Cross-encoder | Token-level | Modeling quan hệ cặp mạnh | Compute theo từng cặp |
| Latent-query fusion | Qua latent slots | Giảm chiều nguồn lớn | Bottleneck có thể mất chi tiết |

## 10. Mẫu kiến trúc theo tác vụ

### 10.1. Vision-language question answering

Input:
- image patches;
- question tokens.

Thiết kế:
1. image encoder tạo patch tokens;
2. text encoder tạo question tokens;
3. question tokens truy xuất patch tokens bằng cross-attention;
4. pooled question-conditioned representation đưa vào answer head.

Có thể thêm hướng ngược để patch representations nhận question context. Nếu output là bounding box/grounding, giữ patch-level features thay vì chỉ pooling toàn cục.

### 10.2. Image captioning

Image tokens làm memory; text decoder sinh từng token:
1. decoder self-attention trên các từ trước đó;
2. cross-attention tới image tokens;
3. feed-forward;
4. dự đoán token kế tiếp.

Causal mask áp dụng cho decoder self-attention. Cross-attention có thể truy cập toàn bộ image memory nếu ảnh đã có trước khi sinh caption.

### 10.3. Audio-text understanding

Audio encoder tạo frame/chunk tokens; text encoder tạo transcript tokens. Có thể:
- text queries audio để grounding từ với đoạn âm thanh;
- audio queries text để bổ sung semantic context;
- dùng cross-attention để phân loại hoặc dự đoán alignment.

Nếu transcript là target được sinh từ audio, cần tránh đưa transcript ground truth vào input của nhánh inference nếu production không có transcript đó. Điều này là leakage theo tác vụ.

### 10.4. Video-audio event understanding

Video frame tokens và audio segment tokens có thể trao đổi theo timestamp. Temporal masks giới hạn tương tác trong vùng gần nhau, còn global tokens tổng hợp sự kiện dài hơn.

Nếu audio/video có offset, cần hiệu chỉnh timestamp hoặc cung cấp relative time features. Không mặc định frame index trùng audio frame index.

### 10.5. Sensor-text reasoning

Sensor tokens có thể truy xuất text descriptions, maintenance notes hoặc event labels. Ngược lại, text query như “điều gì xảy ra trước khi áp suất giảm?” có thể truy xuất các timestamp sensor liên quan.

Nếu văn bản được tạo sau khi sự kiện xảy ra, phải xác định liệu nó có sẵn tại forecast/decision time hay chỉ dùng cho retrospective analysis.

## 11. Cross-attention block bằng PyTorch

### 11.1. Một block cơ bản

PyTorch MultiheadAttention hỗ trợ query, key và value có chiều đầu vào riêng. Ví dụ dưới đây dùng batch-first tensors:
- query: [B,Lq,Dq];
- source: [B,Ls,Ds];
- output: [B,Lq,Dq].

~~~python
import torch
from torch import nn


class CrossAttentionBlock(nn.Module):
    def __init__(
        self,
        query_dim,
        source_dim,
        model_dim,
        num_heads,
        dropout=0.1,
        ffn_multiplier=4,
    ):
        super().__init__()

        self.query_projection = nn.Linear(query_dim, model_dim)
        self.source_projection = nn.Linear(source_dim, model_dim)

        self.query_norm = nn.LayerNorm(model_dim)
        self.source_norm = nn.LayerNorm(model_dim)

        self.attention = nn.MultiheadAttention(
            embed_dim=model_dim,
            num_heads=num_heads,
            dropout=dropout,
            batch_first=True,
        )

        self.attention_norm = nn.LayerNorm(model_dim)
        self.feed_forward = nn.Sequential(
            nn.Linear(model_dim, ffn_multiplier * model_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(ffn_multiplier * model_dim, model_dim),
        )
        self.dropout = nn.Dropout(dropout)

    def forward(
        self,
        query_tokens,
        source_tokens,
        source_padding_mask=None,
        attention_mask=None,
    ):
        # query_tokens: [B, Lq, query_dim]
        # source_tokens: [B, Ls, source_dim]
        q = self.query_projection(query_tokens)
        kv = self.source_projection(source_tokens)

        q_norm = self.query_norm(q)
        kv_norm = self.source_norm(kv)

        attended, attention_weights = self.attention(
            query=q_norm,
            key=kv_norm,
            value=kv_norm,
            key_padding_mask=source_padding_mask,
            attn_mask=attention_mask,
            need_weights=False,
        )

        hidden = q + self.dropout(attended)
        hidden = hidden + self.dropout(
            self.feed_forward(self.attention_norm(hidden))
        )

        return hidden
~~~

Đây là cấu trúc pre-norm cho attention input và post-residual normalization trước FFN theo cách viết minh họa. Các Transformer block production có nhiều biến thể về vị trí LayerNorm, dropout, stochastic depth và output projection. Cần giữ kiến trúc nhất quán với pretrained checkpoint nếu đang fine-tune.

### 11.2. Kiểm tra shape và padding mask

~~~python
batch_size = 4
query_length = 16
source_length = 196

query_tokens = torch.randn(batch_size, query_length, 256)
image_tokens = torch.randn(batch_size, source_length, 512)

# True đánh dấu source position là padding/không hợp lệ.
source_padding_mask = torch.zeros(
    batch_size,
    source_length,
    dtype=torch.bool,
)
source_padding_mask[0, 180:] = True

block = CrossAttentionBlock(
    query_dim=256,
    source_dim=512,
    model_dim=512,
    num_heads=8,
)

fused_tokens = block(
    query_tokens,
    image_tokens,
    source_padding_mask=source_padding_mask,
)

assert fused_tokens.shape == (batch_size, query_length, 512)
~~~

Output length bằng query length. Source padding được loại khỏi key/value attention. Nếu query cũng có padding, cần mask query outputs khi pooling hoặc tính loss.

### 11.3. Bidirectional cross-attention

Có thể tạo hai block độc lập:

~~~python
class BidirectionalFusion(nn.Module):
    def __init__(self, dim_a, dim_b, model_dim, num_heads):
        super().__init__()

        self.a_from_b = CrossAttentionBlock(
            query_dim=dim_a,
            source_dim=dim_b,
            model_dim=model_dim,
            num_heads=num_heads,
        )
        self.b_from_a = CrossAttentionBlock(
            query_dim=dim_b,
            source_dim=dim_a,
            model_dim=model_dim,
            num_heads=num_heads,
        )

    def forward(
        self,
        tokens_a,
        tokens_b,
        mask_a=None,
        mask_b=None,
    ):
        updated_a = self.a_from_b(
            tokens_a,
            tokens_b,
            source_padding_mask=mask_b,
        )
        updated_b = self.b_from_a(
            tokens_b,
            tokens_a,
            source_padding_mask=mask_a,
        )
        return updated_a, updated_b
~~~

Hai hướng trong ví dụ này được tính từ tokens đầu vào ban đầu, không phải updated_a dùng ngay để cập nhật b. Nếu muốn cập nhật tuần tự, hãy truyền updated_a vào block thứ hai và ghi rõ thứ tự đó. Hai cách tạo computational graph và hành vi khác nhau.

### 11.4. Pooling và task head

~~~python
class ClassificationHead(nn.Module):
    def __init__(self, model_dim, num_classes):
        super().__init__()
        self.norm = nn.LayerNorm(model_dim)
        self.classifier = nn.Linear(model_dim, num_classes)

    def forward(self, tokens, valid_mask=None):
        hidden = self.norm(tokens)

        if valid_mask is None:
            pooled = hidden.mean(dim=1)
        else:
            weights = valid_mask.to(hidden.dtype).unsqueeze(-1)
            pooled = (hidden * weights).sum(dim=1)
            pooled = pooled / weights.sum(dim=1).clamp_min(1.0)

        return self.classifier(pooled)
~~~

Trong ví dụ, valid_mask=True tại token hợp lệ. Cần bảo đảm quy ước này nhất quán với source_padding_mask vốn dùng True cho padding trong MultiheadAttention. Hai mask có thể mang ý nghĩa đảo ngược nhau; đặt tên cụ thể giúp tránh lỗi.

## 12. Masking cho causal và temporal cross-attention

### 12.1. Boolean mask theo timestamp

Giả sử query timestamps có shape [B,Lq] và source timestamps có shape [B,Ls]. Chỉ cho phép query đọc source ở thời điểm không muộn hơn query:

~~~python
def make_causal_cross_mask(query_times, source_times):
    # query_times: [B, Lq]
    # source_times: [B, Ls]
    # MultiheadAttention boolean mask True nghĩa là bị chặn.
    allowed = (
        source_times[:, None, :]
        <= query_times[:, :, None]
    )
    blocked = ~allowed

    # MHA batched mask có thể cần [B * num_heads, Lq, Ls].
    return blocked
~~~

Đoạn này tạo mask theo batch [B,Lq,Ls]. Với MultiheadAttention, nếu dùng attn_mask theo batch/head, cần mở rộng thành [B*num_heads,Lq,Ls] theo API; hoặc nếu cùng mask cho mọi batch, truyền [Lq,Ls]. Cần kiểm tra shape cụ thể theo phiên bản PyTorch.

### 12.2. Local window theo thời gian

~~~python
def make_local_time_mask(query_times, source_times, max_delta):
    delta = (
        query_times[:, :, None]
        - source_times[:, None, :]
    ).abs()

    allowed = delta <= max_delta
    return ~allowed
~~~

Mask này tạo tương tác trong khoảng thời gian gần, không tự bảo đảm causal. Nếu chỉ được nhìn quá khứ, kết hợp điều kiện source_time <= query_time. Với timestamp có đơn vị khác nhau, phải chuyển về cùng timezone và unit trước khi so sánh.

### 12.3. Causal cross-attention trong generation

Nếu text decoder sinh token theo thứ tự, cross-attention tới ảnh tĩnh có thể nhìn toàn bộ ảnh. Causal mask chỉ áp dụng lên decoder self-attention, vì image memory đã tồn tại trước generation.

Nếu source là video stream trực tiếp, query tại thời điểm t chỉ được truy cập frame/audio tokens đã đến trước thời điểm đó. Khi đó cross-attention cần mask theo timestamp và độ trễ thực tế.

## 13. Training objectives khi có cross-attention

### 13.1. Supervised downstream loss

Sau fusion, có thể huấn luyện:
- classification cross-entropy;
- regression loss;
- sequence generation loss;
- segmentation/detection loss;
- retrieval ranking loss.

Cross-attention là module kiến trúc; bản thân nó không quy định loss. Objective phải phản ánh tác vụ đích.

### 13.2. Contrastive alignment

Có thể học global embeddings cho hai modality bằng contrastive loss trước, sau đó dùng cross-attention để fusion chi tiết. Dual encoder thường phù hợp cho retrieval quy mô lớn vì embeddings có thể cache và index.

Cross-attention có thể dùng để rerank các cặp đã retrieve. Hai bước này kết hợp retrieval efficiency với pairwise interaction.

### 13.3. Token/region alignment supervision

Nếu có ground-truth alignment như word timestamps, bounding boxes hoặc region-text pairs, có thể thêm alignment loss. Cần xác định target distribution phù hợp:
- một token tới một region;
- một token tới nhiều regions;
- một segment tới nhiều frame;
- soft alignment với uncertainty.

Không ép attention map one-hot nếu annotation không có độ chính xác tương ứng.

### 13.4. Missing modality training

Có thể random modality dropout trong training để model chịu được một modality vắng mặt. Khi modality missing:
- dùng learned missing token;
- dùng modality mask;
- bỏ qua cross-attention block liên quan;
- hoặc route qua fallback branch.

Không truyền tensor padding toàn bộ mà không xử lý all-masked attention rows. Cần kiểm tra model có học cách dự đoán dựa trên modality còn lại hay chỉ dựa vào missingness pattern.

## 14. Đánh giá cross-attention và multimodal fusion

### 14.1. Downstream metrics

Chọn metric theo tác vụ:
- VQA: accuracy hoặc soft accuracy;
- captioning: metric ngôn ngữ kết hợp human evaluation;
- retrieval: Recall@K, mean reciprocal rank;
- grounding: IoU/pointing accuracy;
- speech/audio: WER/CER hoặc event classification metrics;
- sensor forecasting: MAE/RMSE theo horizon;
- multimodal classification: accuracy, F1, AUROC theo lớp.

Không có một metric chung chứng minh cross-attention tốt cho mọi tác vụ.

### 14.2. Ablation cần thiết

So sánh:
1. modality A riêng;
2. modality B riêng;
3. late fusion;
4. one-way cross-attention;
5. bidirectional cross-attention;
6. cross-attention ở các layer khác nhau;
7. có/không positional-temporal features;
8. có/không alignment supervision;
9. có/không modality dropout.

Giữ encoder, training budget, split và optimizer nhất quán để quy kết cải thiện cho fusion design.

### 14.3. Modality ablation và robustness

Đánh giá khi:
- bỏ image;
- bỏ text;
- audio nhiễu;
- video thiếu frame;
- sensor channel missing;
- modality đến trễ;
- một modality có quality thấp.

Báo metric theo pattern modality available/missing. Model có cross-attention phức tạp vẫn có thể phụ thuộc quá mức vào một modality mạnh.

### 14.4. Alignment diagnostics

Có thể kiểm tra:
- attention mass trên source padding;
- attention entropy;
- phân phối attention theo thời gian;
- alignment với timestamp/region annotations;
- stability khi thay đổi crop hoặc sampling;
- output sensitivity khi shuffle source tokens.

Attention entropy quá thấp có thể là tập trung mạnh; quá cao có thể là phân tán. Cả hai đều không tự động tốt/xấu. Cần liên hệ với downstream task và alignment annotations.

### 14.5. Attention weights không phải lời giải thích đầy đủ

Attention weights cho biết cách module phân phối trọng số trong một phép tính. Chúng không tự chứng minh token/region được chú ý là nguyên nhân của quyết định cuối cùng.

Để phân tích:
- perturb hoặc ablate source tokens;
- so output trước/sau khi che vùng;
- kiểm tra gradient-based attribution;
- so nhiều heads/layers;
- đánh giá trên các ví dụ đối chứng.

Không kết luận “model hiểu vùng này” chỉ từ một heatmap attention.

## 15. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng self-attention thay cross-attention nhưng kỳ vọng modality exchange | Hai modality không trao đổi token-level | Kiểm tra nguồn Q/K/V |
| Đảo query và source không chủ đích | Output ở sai token stream | Chọn query theo output positions cần giữ |
| Giả định hai modality cùng embedding dimension | Shape mismatch hoặc projection sai | Dùng projection riêng |
| Quên positional embeddings | Mất thứ tự/vị trí | Thêm position/spatial/time encoding |
| Padding tokens không được mask | Attention đọc padding | Dùng key padding mask đúng quy ước |
| Mask boolean đảo nghĩa | Chặn token hợp lệ hoặc mở token padding | Kiểm tra True/False semantics |
| Causal mask không theo timestamp | Leakage hoặc mất context | Tạo mask từ availability time |
| All-masked attention row | NaN hoặc output không ổn định | Bảo đảm key hợp lệ hoặc xử lý missing modality |
| Sampling rate khác nhau nhưng ghép theo index | Lệch alignment | Dùng timestamp và resampling phù hợp |
| Cross-attention toàn cục trên sequence rất dài | Tốn memory/latency | Local, sparse hoặc latent-query attention |
| Chỉ dùng một chiều dù task cần cập nhật cả hai | Một modality không nhận context | Thử bidirectional/co-attention |
| Bidirectional weights chia sẻ vô lý | Giới hạn khả năng học hai vai trò | Dùng projection/blocks riêng nếu cần |
| Chỉ đánh giá metric tổng | Che modality failure | Báo theo nhóm và missing-modality |
| Dùng attention map như explanation | Diễn giải quá mức | Perturbation và attribution tests |
| Transcript/metadata tương lai lọt vào input | Leakage | Kiểm tra availability tại inference |
| Fusion làm modality mạnh lấn át | Negative transfer | Modality dropout, gating, normalization |
| Không ablation fusion | Không biết cross-attention có ích không | So unimodal/late/one-way/bidirectional |

## 16. Quy trình thiết kế và kiểm tra

1. **Xác định tác vụ:** cần prediction, generation, retrieval hay grounding?
2. **Xác định modality availability:** mỗi modality có ở thời điểm inference không?
3. **Chọn encoder:** giữ riêng cấu trúc ảnh, text, audio, video hoặc sensor.
4. **Định nghĩa token granularity:** patch, wordpiece, frame, chunk, timestamp hoặc node.
5. **Định nghĩa alignment:** global, segment, region, frame hay timestamp.
6. **Chọn query stream:** modality nào cần nhận context và giữ output positions?
7. **Chọn hướng fusion:** one-way, bidirectional, alternating hay latent queries.
8. **Thêm positional/temporal encoding:** dùng đúng đơn vị và timestamp.
9. **Thiết kế masks:** padding, causal, local, modality availability.
10. **Kiểm tra shape:** Q/K/V, attention weights và output lengths.
11. **Huấn luyện baseline:** unimodal và late fusion trước.
12. **Thêm cross-attention:** bắt đầu với một block và ablation tăng dần.
13. **Đánh giá:** task metrics, alignment, robustness và missing modalities.
14. **Đo chi phí:** memory, latency, throughput và sequence length.
15. **Lưu cấu hình:** encoder versions, projection dims, heads, masks, alignment và seed.

### 16.1. Checklist log thí nghiệm

| Trường | Nội dung |
| --- | --- |
| task | VQA, captioning, retrieval, audio-text, sensor-text... |
| modalities | Danh sách modality và availability |
| encoder versions | Tên/version checkpoint |
| token shapes | Batch, length, dimension mỗi modality |
| query/source direction | Ví dụ text queries image |
| fusion type | One-way, bidirectional, co-attention, latent |
| attention config | Heads, model dimension, dropout |
| position/time encoding | Kiểu và đơn vị timestamp |
| masks | Padding, causal, local, missing modality |
| alignment | Global, region, segment, timestamp |
| objective | Supervised, contrastive, generative |
| metrics | Task metric và alignment diagnostics |
| robustness | Modality dropout/noise/delay tests |
| compute | Parameters, memory, latency |
| seed/data version | Thông tin tái lập |

## 17. Bài tập và tự đối chiếu

### 17.1. Đề bài

1. Một ảnh có 196 patch tokens và câu hỏi có 12 token. Nếu text queries image, output cross-attention có bao nhiêu query positions?
2. Phân biệt self-attention và cross-attention bằng nguồn Q/K/V.
3. Với B=8, H=8, Lq=12, Ls=196, attention weights có shape nào?
4. Vì sao chọn query stream quyết định output length?
5. Nêu một tình huống cross-attention một chiều phù hợp hơn bidirectional.
6. Khi nào nên dùng bidirectional cross-attention?
7. Một source sequence có padding ở 20 vị trí cuối. Trong PyTorch MultiheadAttention, key_padding_mask đánh dấu các vị trí đó bằng True hay False?
8. Vì sao attention weights không tự động là lời giải thích nhân quả?
9. Video có 25 fps và audio có 100 frames mỗi giây. Vì sao không thể ghép hai modality theo cùng index?
10. Nếu text decoder sinh caption từ ảnh tĩnh, cross-attention tới image memory có cần causal mask không? Giải thích.
11. Một modality bị thiếu hoàn toàn trong batch. Vì sao không nên chỉ tạo key_padding_mask toàn True rồi gọi attention bình thường?
12. So sánh dual encoder và cross-encoder trong retrieval.
13. Nêu hai cách giảm chi phí cross-attention khi source có hàng chục nghìn tokens.
14. Vì sao cần modality ablation khi đánh giá fusion?
15. Nêu một ví dụ output cần equivariant/aligned thay vì bất biến khi input biến đổi.

### 17.2. Tự đối chiếu

1. Output có 12 query positions vì text là query stream. Mỗi token text truy xuất từ 196 image patches.
2. Self-attention dùng cùng chuỗi cho Q/K/V; cross-attention dùng query stream cho Q và source stream cho K/V.
3. [8,8,12,196].
4. Attention tạo một output cho mỗi query position; số source positions ảnh hưởng trục được truy xuất nhưng không quyết định output length.
5. Caption generation: text decoder queries image memory; image tokens không cần cập nhật ngược nếu chỉ cần sinh text.
6. Khi cả hai representation cần được cập nhật bằng context modality kia, ví dụ joint reasoning hoặc token-level alignment hai chiều.
7. True đánh dấu key positions bị bỏ qua trong key_padding_mask của MultiheadAttention.
8. Attention là trọng số nội bộ của một phép tính; output còn phụ thuộc value vectors, residual, FFN và các layer khác. Cần perturbation/attribution để kiểm tra ảnh hưởng.
9. Sampling rates khác nhau nên index i đại diện thời điểm khác nhau. Phải dùng timestamp/resampling hoặc temporal alignment.
10. Thường không cần causal mask trên image memory tĩnh vì toàn bộ ảnh đã có trước khi sinh. Causal mask cần cho decoder self-attention trên các token text đã sinh.
11. Một query có thể không còn key hợp lệ, làm softmax trên toàn bộ vị trí bị chặn không ổn định hoặc sinh NaN. Cần branch missing-modality, learned missing token hoặc skip block.
12. Dual encoder tạo embedding độc lập, cache/index nhanh cho retrieval lớn; cross-encoder cho token interaction chi tiết nhưng cần chạy mỗi cặp query-candidate.
13. Local/windowed attention, source pooling/token pruning, latent queries, sparse/top-k attention hoặc hierarchical retrieval.
14. Fusion có thể chỉ dựa vào modality mạnh. Bỏ từng modality giúp xác định đóng góp và khả năng chịu thiếu dữ liệu.
15. Segmentation: khi ảnh được crop/translate, mask output cần được biến đổi tương ứng; hoặc audio-text alignment cần giữ quan hệ timestamp sau time shift.

## 18. Checklist cross-attention và trao đổi thông tin

- [ ] Đã định nghĩa tác vụ và modality cần thiết tại inference.
- [ ] Đã xác định token granularity và shape từng modality.
- [ ] Đã phân biệt self-attention với cross-attention qua nguồn Q/K/V.
- [ ] Đã chọn query stream theo output positions cần giữ.
- [ ] Đã chọn one-way, bidirectional hoặc co-attention theo tác vụ.
- [ ] Đã dùng projection phù hợp khi embedding dimensions khác nhau.
- [ ] Đã thêm positional/spatial/temporal encoding.
- [ ] Đã xác định alignment global, region, segment hoặc timestamp.
- [ ] Đã đồng bộ sampling rates và timestamp.
- [ ] Đã mask padding và missing positions đúng quy ước API.
- [ ] Đã kiểm tra causal/local masks theo availability time.
- [ ] Đã xử lý all-masked rows và missing modalities.
- [ ] Đã kiểm tra Q/K/V, attention và output tensor shapes.
- [ ] Đã so unimodal, late fusion và cross-attention baselines.
- [ ] Đã ablate từng modality và từng hướng fusion.
- [ ] Đã đánh giá alignment, robustness và task metrics.
- [ ] Đã đo memory, latency và throughput.
- [ ] Đã tránh diễn giải attention heatmap như explanation đầy đủ.
- [ ] Đã lưu encoder versions, fusion config, masks, alignment và seed.

**Kết luận:** Cross-attention cho phép một modality dùng Query để truy xuất Key/Value từ modality khác, nhờ đó tạo trao đổi thông tin ở mức token. Chọn query stream quyết định output positions; chọn một chiều hay hai chiều quyết định modality nào được cập nhật; còn positional encoding và masks quyết định mô hình được phép liên kết những phần tử nào. Một thiết kế tốt phải xử lý đúng alignment, timestamp, padding và modality missing, sau đó được so sánh với unimodal và late-fusion baselines. Attention weights là tín hiệu chẩn đoán hữu ích nhưng cần kiểm tra bằng ablation và perturbation trước khi đưa ra kết luận về cách mô hình sử dụng thông tin.
