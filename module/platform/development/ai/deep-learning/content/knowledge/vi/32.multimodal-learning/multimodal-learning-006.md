# Truy hồi chéo phương thức và đánh giá theo thứ hạng kết quả

Truy hồi chéo phương thức (cross-modal retrieval) là bài toán tìm các mục phù hợp trong một phương thức dữ liệu bằng một truy vấn thuộc phương thức khác. Ví dụ, người dùng nhập câu mô tả để tìm ảnh tương ứng (text-to-image retrieval), hoặc đưa một ảnh vào để tìm các câu mô tả liên quan (image-to-text retrieval). Bài toán tương tự xuất hiện khi tìm đoạn âm thanh bằng văn bản, tìm video bằng câu hỏi hoặc truy hồi chuỗi cảm biến bằng mô tả sự kiện.

Một hệ thống thường mã hóa truy vấn và dữ liệu ứng viên bằng các encoder theo phương thức, đưa chúng vào một không gian biểu diễn có thể so sánh, rồi xếp hạng ứng viên theo độ tương đồng. Chất lượng hệ thống cần được đánh giá theo thứ hạng: kết quả đúng có xuất hiện sớm không, có bao nhiêu kết quả đúng nằm trong top K và hệ thống có bao phủ được các kết quả liên quan hay không.

Bài học thuộc chương **Học đa phương thức** của mô-đun **AI_DEEP_LEARNING**, trong phạm vi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Trọng tâm là truy hồi giữa các phương thức, học embedding tương thích và đánh giá bằng các metric xếp hạng trên tập ứng viên được xác định rõ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt cross-modal retrieval với phân loại đa phương thức và matching theo cặp.
2. Xác định query modality, candidate/gallery modality và quan hệ liên quan.
3. Mô tả dual-encoder architecture và không gian embedding chung.
4. Tính cosine similarity, dot-product score và thứ hạng ứng viên.
5. Giải thích contrastive learning và symmetric InfoNCE loss.
6. Nhận diện in-batch negatives, hard negatives và false negatives.
7. Xử lý trường hợp một truy vấn có nhiều kết quả đúng.
8. Tính Recall@K, Success/Hit@K, Precision@K, MRR, MAP và nDCG.
9. Triển khai huấn luyện dual encoder và đánh giá retrieval bằng PyTorch.
10. Phân biệt đánh giá trong mini-batch với đánh giá trên toàn candidate gallery.
11. Thiết kế split dữ liệu tránh leakage giữa các phương thức.
12. So sánh retrieval hai chiều và báo cáo kết quả có thể tái lập.

## 2. Bài toán truy hồi chéo phương thức

### 2.1. Query và candidate gallery

Một bài toán retrieval có hai tập vai trò:

- **Query set:** các mục được dùng làm truy vấn.
- **Candidate gallery:** các mục mà hệ thống cần xếp hạng để tìm kết quả phù hợp.

Trong truy hồi chéo phương thức, query và gallery thuộc hai modality khác nhau. Ví dụ:

| Bài toán | Query | Candidate gallery |
|---|---|---|
| Text-to-image | Câu mô tả | Ảnh |
| Image-to-text | Ảnh | Câu mô tả |
| Text-to-audio | Văn bản | Đoạn âm thanh |
| Audio-to-text | Đoạn âm thanh | Văn bản |
| Text-to-video | Câu mô tả | Video hoặc clip |
| Sensor-to-text | Cửa sổ tín hiệu | Mô tả sự kiện |

Một query có thể có một hoặc nhiều candidate liên quan. Ví dụ, một ảnh có thể có nhiều caption đúng; một câu mô tả có thể phù hợp với nhiều ảnh chụp cùng một cảnh hoặc cùng một sự kiện.

### 2.2. Relevance ground truth

Để đánh giá ranking, cần định nghĩa trước thế nào là một kết quả liên quan. Với query \(q_i\), ký hiệu tập candidate liên quan là:

\[
R_i=\{g_j:\ g_j\text{ liên quan đến }q_i\}.
\]

Relevance có thể được xác định bằng:

- Cặp dữ liệu được thu thập đồng thời hoặc được gán nhãn là cặp tương ứng.
- Cùng image/entity/event ID.
- Nhãn semantic hoặc ontology.
- Đánh giá của con người theo rubric.
- Mức relevance có thứ bậc, ví dụ rất phù hợp, phù hợp một phần, không phù hợp.

Không nên mặc định hai mẫu không có trong tập positive pairs là negative thật. Một cặp chưa được gán nhãn có thể vẫn có liên quan về ngữ nghĩa.

### 2.3. Truy hồi một chiều và hai chiều

Với cặp ảnh-văn bản, có hai hướng đánh giá:

- **Text-to-image:** mỗi câu truy vấn xếp hạng gallery ảnh.
- **Image-to-text:** mỗi ảnh truy vấn xếp hạng gallery caption.

Hai hướng có thể cho kết quả khác nhau vì số lượng query, số positive, kích thước gallery và độ đa dạng của từng modality khác nhau. Cần báo cáo riêng từng hướng; không chỉ gộp thành một con số.

### 2.4. Retrieval khác classification

Classification dự đoán một nhãn từ tập lớp cố định. Retrieval xếp hạng các candidate theo mức độ liên quan với query. Một mô hình classification tốt không nhất thiết có embedding tốt để tìm nearest neighbors.

Retrieval thường cần:

- Một không gian embedding có thể so sánh giữa query và gallery.
- Một score hoặc distance nhất quán.
- Candidate set và relevance labels.
- Metric đánh giá thứ hạng, không chỉ accuracy.

## 3. Dual encoder và không gian embedding chung

### 3.1. Hai encoder theo modality

Một kiến trúc phổ biến là dual encoder:

\[
u=f_{\theta}(x),\qquad
v=g_{\phi}(y),
\]

trong đó \(x\) và \(y\) là dữ liệu từ hai modality, còn \(u,v\in\mathbb{R}^{d}\) là embedding trong cùng không gian \(d\) chiều.

Ví dụ:

- Image encoder: CNN hoặc Vision Transformer.
- Text encoder: Transformer hoặc language encoder.
- Audio encoder: CNN trên spectrogram hoặc audio Transformer.
- Video encoder: encoder theo frame và thời gian.
- Sensor encoder: temporal CNN, RNN hoặc Transformer.

Hai encoder có kiến trúc khác nhau nhưng projection head đưa output về cùng embedding dimension.

~~~text
             Image / modality A
                     │
                     ▼
               Encoder A
                     │
               Projection A
                     │
                 Normalize
                     │
                     ▼
                Embedding u
                     │
                     │ Similarity
                     │
                Embedding v
                     ▲
                     │
                 Normalize
                     │
               Projection B
                     │
                     ▲
                Encoder B
                     ▲
             Text / modality B
~~~

### 3.2. Shared embedding space

Mục tiêu là đưa các cặp tương ứng lại gần nhau trong không gian embedding và đẩy các cặp không tương ứng ra xa theo objective đã chọn.

Với cặp positive \((x_i,y_i)\):

\[
\operatorname{sim}(u_i,v_i)
\]

nên cao. Với cặp negative, score nên thấp hơn.

Không gian chung không có nghĩa hai encoder phải có cùng weights hoặc cùng kiến trúc. Mỗi encoder học cách chuyển modality của mình sang một hệ tọa độ mà similarity có ý nghĩa đối với retrieval.

### 3.3. Chuẩn hóa embedding

Một lựa chọn phổ biến là L2 normalization:

\[
\hat{u}=\frac{u}{\|u\|_2},\qquad
\hat{v}=\frac{v}{\|v\|_2}.
\]

Khi đó cosine similarity trở thành dot product:

\[
\operatorname{cos}(\hat{u},\hat{v})
=
\hat{u}^{\top}\hat{v}.
\]

Chuẩn hóa giúp score tập trung vào góc giữa hai vector, tránh việc norm lớn tự làm similarity tăng. Tuy nhiên, có những hệ thống dùng dot product không chuẩn hóa hoặc học norm có chủ đích; cần đồng bộ cách tính score giữa training và inference.

### 3.4. Cosine similarity và distance

Với embedding đã chuẩn hóa:

\[
s(q,g)=\hat{u}_q^\top\hat{v}_g.
\]

Score càng lớn thì candidate càng được xếp lên trước. Có thể quy đổi sang cosine distance:

\[
d_{\cos}(q,g)=1-s(q,g).
\]

Khi dùng distance, thứ tự sắp xếp phải tăng dần. Một lỗi phổ biến là dùng score nhưng sắp xếp tăng dần, hoặc dùng distance nhưng sắp xếp giảm dần.

### 3.5. Projection head

Projection head thường là một hoặc vài lớp Linear/MLP:

\[
u=W_x f_\theta(x),\qquad
v=W_y g_\phi(y).
\]

Projection head cho phép encoder giữ representation tổng quát trong khi không gian projection được tối ưu riêng cho contrastive objective. Khi triển khai retrieval, cần xác định dùng projection output hay encoder feature làm embedding; không thay đổi tùy tiện sau khi đánh giá.

## 4. Huấn luyện bằng contrastive learning

### 4.1. Positive và negative pairs

Với batch có \(B\) cặp tương ứng:

\[
\{(x_1,y_1),\ldots,(x_B,y_B)\},
\]

các cặp \((x_i,y_i)\) là positive pairs. Trong thiết lập in-batch negatives đơn giản, các cặp \((x_i,y_j)\) với \(i\ne j\) được xem là negative candidates.

Mô hình học tăng similarity của positive pair so với các candidate khác trong batch.

Cần thận trọng: nếu một ảnh có nhiều caption hoặc nhiều ảnh cùng mô tả một khái niệm, một số cặp ngoài đường chéo vẫn có thể là positive. Gán chúng thành negative tạo false-negative supervision.

### 4.2. Similarity matrix

Sau khi mã hóa batch, tính ma trận:

\[
S_{ij}=\frac{\hat{u}_i^\top\hat{v}_j}{\tau},
\]

trong đó \(\tau>0\) là temperature.

- Hàng \(i\): một query modality A so với toàn bộ modality B trong batch.
- Cột \(j\): một query modality B so với toàn bộ modality A.
- Phần tử đường chéo: positive pair trong trường hợp batch ghép một-một.

Temperature nhỏ làm phân phối softmax sắc hơn và nhấn mạnh các score cao; temperature lớn làm phân phối mềm hơn. Temperature ảnh hưởng gradient và cần được chọn hoặc học trên validation.

### 4.3. InfoNCE cho A-to-B

Với query \(x_i\), positive candidate là \(y_i\). Cross-entropy trên hàng \(i\) của similarity matrix là:

\[
\mathcal{L}_{A\rightarrow B}
=
-\frac{1}{B}
\sum_{i=1}^{B}
\log
\frac{\exp(S_{ii})}
{\sum_{j=1}^{B}\exp(S_{ij})}.
\]

Loss khuyến khích positive score lớn hơn các candidate khác trong batch.

### 4.4. InfoNCE cho B-to-A

Có thể đảo vai trò query và candidate:

\[
\mathcal{L}_{B\rightarrow A}
=
-\frac{1}{B}
\sum_{i=1}^{B}
\log
\frac{\exp(S_{ii})}
{\sum_{j=1}^{B}\exp(S_{ji})}.
\]

### 4.5. Symmetric contrastive objective

Một objective phổ biến lấy trung bình hai hướng:

\[
\boxed{
\mathcal{L}_{\mathrm{contrastive}}
=
\frac{1}{2}
\left(
\mathcal{L}_{A\rightarrow B}
+
\mathcal{L}_{B\rightarrow A}
\right)
}
\]

Điều này huấn luyện cả hai encoder để embedding của chúng hỗ trợ truy hồi theo hai chiều.

Không phải hệ thống nào cũng cần objective đối xứng. Nếu sản phẩm chỉ có một hướng truy hồi hoặc modality gallery có vai trò cố định, có thể dùng objective một chiều; quyết định phải phù hợp với inference task.

### 4.6. Temperature và batch size

Trong in-batch contrastive learning, mỗi query có khoảng \(B-1\) negative candidates nếu batch có B cặp và không có positive ngoài đường chéo.

Batch lớn tạo nhiều negatives hơn, có thể cải thiện khả năng phân biệt nhưng tăng bộ nhớ và nguy cơ false negatives. Temperature điều khiển độ sắc của phân phối softmax.

Cần theo dõi:

- Positive similarity.
- Similarity của negative candidates.
- Positive rank trong batch.
- Loss từng chiều.
- Gradient norm và temperature.
- Số lượng false negatives được phát hiện hoặc ước lượng.

## 5. Negative sampling và hard negatives

### 5.1. In-batch negatives

In-batch negatives tận dụng các cặp khác trong batch, không cần tạo negative pairs riêng. Đây là cách đơn giản và hiệu quả về tính toán.

Tuy nhiên, chất lượng negatives phụ thuộc cách lấy batch. Nếu batch chứa nhiều mẫu gần trùng hoặc cùng entity, mô hình có thể bị phạt các cặp thực sự liên quan.

### 5.2. Random negatives

Random negatives được lấy từ gallery và thường dễ phân biệt. Chúng giúp mô hình học ranh giới tổng quát, nhưng có thể không đủ thách thức khi hệ thống đã học được các khác biệt cơ bản.

### 5.3. Hard negatives

Hard negatives là candidate không liên quan nhưng có score cao hoặc gần positive trong embedding space. Chúng buộc mô hình phân biệt những trường hợp khó hơn.

Có thể lấy hard negatives bằng:

- Tìm nearest neighbors từ encoder hiện tại.
- Dùng metadata hoặc nhãn để tìm mẫu cùng nhóm nhưng khác instance.
- Mining offline theo từng epoch hoặc chu kỳ.
- Chọn semi-hard negatives nằm gần positive nhưng vẫn có relevance âm rõ ràng.

Hard negative mining có rủi ro chọn nhầm false negative. Cần kiểm tra relevance, nhất là trong dữ liệu có nhiều caption, ảnh tương tự hoặc sự kiện lặp.

### 5.4. False negatives

Một candidate bị gán nhãn negative nhưng thực tế liên quan là false negative. Hậu quả:

- Mô hình học đẩy hai embedding có ngữ nghĩa gần nhau ra xa.
- Representation bị phân mảnh theo instance ID thay vì semantic relevance.
- Metric trên benchmark cặp một-một có thể không phản ánh đúng mục tiêu truy hồi semantic.

Cách xử lý:

- Xây dựng positive masks cho nhiều positives.
- Gom các mẫu cùng entity hoặc semantic group.
- Bỏ qua những negative không chắc chắn.
- Dùng relevance labels nhiều mức thay vì chỉ positive/negative.
- Kiểm tra hard negatives bằng dữ liệu hoặc đánh giá thủ công.

### 5.5. Multiple positives trong một batch

Nếu query \(i\) có tập positive \(P(i)\), không nên chỉ dùng nhãn đường chéo. Một dạng multi-positive contrastive loss là:

\[
\mathcal{L}_i
=
-\log
\frac{
\sum_{j\in P(i)}\exp(S_{ij})
}{
\sum_{j=1}^{B}\exp(S_{ij})
}.
\]

Công thức này coi tổng xác suất của các positives là mục tiêu. Có thể dùng biến thể khác để trung bình log-probability trên các positives; cần ghi rõ objective được triển khai.

## 6. Ranking và quy trình truy hồi

### 6.1. Từ query đến ranked list

Với một query \(q\), encoder tạo embedding \(u_q\). Với mỗi gallery item \(g_j\), encoder modality tương ứng tạo embedding \(v_j\). Tính score:

\[
s_j=\operatorname{sim}(u_q,v_j).
\]

Sau đó sắp xếp candidate theo score giảm dần:

\[
\pi_q=\operatorname{argsort}_{j}(s_j,\text{descending}).
\]

Danh sách \(\pi_q\) là ranked list mà metric sẽ đánh giá.

### 6.2. Candidate gallery phải được xác định

Metric ranking phụ thuộc gallery. Một query được truy hồi trong gallery 100 candidate thường dễ hơn trong gallery 100.000 candidate.

Báo cáo cần ghi:

- Số query.
- Số candidate gallery.
- Tỷ lệ candidate liên quan.
- Gallery có bao gồm training samples không.
- Candidate được lấy từ toàn test split hay một tập con.
- Cách xử lý duplicate hoặc near-duplicate items.

Không so sánh Recall@K giữa hai thí nghiệm có gallery size hoặc candidate composition khác nhau mà không giải thích.

### 6.3. Exact ranking và approximate nearest neighbors

Với gallery nhỏ hoặc vừa, có thể tính toàn bộ similarity matrix và sắp xếp chính xác. Với gallery lớn, có thể dùng approximate nearest neighbor (ANN) index.

ANN giảm thời gian truy vấn nhưng có thể bỏ sót nearest neighbors. Cần phân biệt:

- Chất lượng embedding model.
- Sai số do approximate index.
- Chất lượng reranking nếu có bước xếp hạng lại.

Khi đánh giá model, exact ranking trên gallery chuẩn giúp cô lập chất lượng embedding. Khi triển khai, báo thêm latency và recall của ANN so với exact search.

### 6.4. Retrieval và reranking

Dual encoder tính embedding độc lập nên có thể precompute gallery embeddings. Một reranker có thể nhận trực tiếp query-candidate pair và tính score chính xác hơn nhưng tốn compute hơn.

Pipeline thường là:

1. Dual encoder lấy top N candidate nhanh.
2. Cross encoder hoặc reranker đánh giá lại top N.
3. Trả top K kết quả cuối.

Nếu đánh giá toàn pipeline, cần báo riêng metric trước và sau reranking, N candidate ban đầu và chi phí bổ sung.

## 7. Metric đánh giá theo thứ hạng

Không có một metric duy nhất mô tả mọi khía cạnh của retrieval. Cần chọn metric phù hợp với số lượng positives, relevance labels và mục tiêu người dùng.

### 7.1. Recall@K

Với query \(q_i\), tập relevant \(R_i\) và top K candidate \(T_i^K\), recall chuẩn cho một query là:

\[
\operatorname{Recall@K}(q_i)
=
\frac{|R_i\cap T_i^K|}{|R_i|}.
\]

Mean Recall@K:

\[
\operatorname{Recall@K}
=
\frac{1}{N_q}
\sum_{i=1}^{N_q}
\operatorname{Recall@K}(q_i).
\]

Recall@K đo tỷ lệ các kết quả liên quan được tìm thấy trong top K. Metric này đặc biệt hữu ích khi mỗi query có nhiều positives.

Trong một số benchmark image-text retrieval, ký hiệu R@K lại dùng quy ước query-level hit: một query được tính đúng nếu **ít nhất một** positive xuất hiện trong top K. Quy ước đó tương đương Success@K ở dưới khi có nhiều positives. Khi báo cáo phải nêu rõ đang dùng fractional Recall@K hay query-level hit R@K.

### 7.2. Success@K / Hit@K

\[
\operatorname{Success@K}(q_i)
=
\mathbb{1}\left[
|R_i\cap T_i^K|>0
\right].
\]

Mean Success@K là tỷ lệ query có ít nhất một kết quả đúng trong top K. Đây là cách diễn giải phổ biến của R@K trong một số benchmark ghép cặp.

Success@K không đo số lượng positives còn lại được tìm thấy. Nếu một query có 10 positives mà top K chứa 1 positive, Success@K bằng 1 nhưng fractional Recall@K chỉ bằng 0.1.

### 7.3. Precision@K

\[
\operatorname{Precision@K}(q_i)
=
\frac{|R_i\cap T_i^K|}{K}.
\]

Precision@K đo tỷ lệ vị trí top K là relevant. Nó hữu ích khi người dùng chỉ xem một số kết quả đầu và muốn ít kết quả sai.

Nếu K lớn hơn gallery size thì cần định nghĩa mẫu số phù hợp; thông thường chọn K không vượt quá số candidate.

### 7.4. Mean Reciprocal Rank (MRR)

Gọi \(r_i\) là vị trí của positive đầu tiên trong ranked list, đánh số từ 1. Nếu không có positive trong gallery, reciprocal rank bằng 0.

\[
RR(q_i)=
\begin{cases}
\frac{1}{r_i},& \text{nếu có positive},\\
0,& \text{nếu không có positive}.
\end{cases}
\]

\[
\boxed{
MRR=\frac{1}{N_q}\sum_{i=1}^{N_q}RR(q_i)
}
\]

MRR ưu tiên việc đưa kết quả đúng đầu tiên lên càng sớm càng tốt. Nó không đo đầy đủ chất lượng của các positives sau kết quả đầu tiên.

### 7.5. Average Precision (AP) và Mean Average Precision (MAP)

Với một query, gọi \(rel_i\) là 1 nếu candidate ở rank i là relevant và 0 nếu không. Precision tại vị trí i:

\[
P@i=\frac{\sum_{j=1}^{i}rel_j}{i}.
\]

Average Precision:

\[
AP(q)=
\frac{1}{|R_q|}
\sum_{i=1}^{N_g}P@i\cdot rel_i.
\]

MAP là trung bình AP qua các query:

\[
MAP=\frac{1}{N_q}\sum_{q=1}^{N_q}AP(q).
\]

AP/MAP thưởng cho việc xếp nhiều positives lên cao, không chỉ positive đầu tiên. Với dữ liệu nhiều positives, metric này cung cấp thông tin phong phú hơn Success@K.

### 7.6. nDCG@K

Nếu relevance có nhiều mức, ví dụ 0 = không liên quan, 1 = liên quan một phần, 2 = rất liên quan, có thể dùng normalized discounted cumulative gain.

\[
DCG@K
=
\sum_{i=1}^{K}
\frac{2^{rel_i}-1}{\log_2(i+1)}.
\]

\[
nDCG@K=
\frac{DCG@K}{IDCG@K},
\]

trong đó IDCG là DCG của thứ tự lý tưởng. nDCG thưởng cho kết quả có relevance cao ở vị trí đầu và giảm điểm dần theo vị trí.

Với relevance nhị phân, gain có thể đơn giản là \(rel_i\). Cần dùng cùng quy ước gain khi tính DCG và IDCG.

### 7.7. Median rank và Mean rank

Rank của positive đầu tiên có thể được tổng hợp bằng median rank hoặc mean rank. Rank càng nhỏ càng tốt. Nếu không tìm thấy positive, phải định nghĩa cách xử lý, ví dụ gán rank bằng gallery size + 1; quy tắc này cần được báo cáo.

### 7.8. Chọn metric theo nhu cầu

| Mục tiêu | Metric phù hợp |
|---|---|
| Có ít nhất một kết quả đúng trong top K | Success@K / Hit@K |
| Bao phủ nhiều positives trong top K | Recall@K |
| Tỷ lệ kết quả đúng trong top K | Precision@K |
| Positive đầu tiên xuất hiện sớm | MRR |
| Xếp hạng nhiều positives tốt | MAP |
| Relevance có nhiều mức | nDCG@K |
| Theo dõi vị trí positive đầu tiên | Median rank / Mean rank |

## 8. Triển khai dual encoder và contrastive loss bằng PyTorch

Ví dụ dưới đây dùng feature vectors đã được trích xuất từ hai modality. Mục tiêu là minh họa projection heads, embedding normalization và symmetric InfoNCE. Trong dự án thực tế, có thể thay các MLP bằng image/text/audio encoders pretrained hoặc train end-to-end.

### 8.1. Projection encoders

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F


class ProjectionEncoder(nn.Module):
    def __init__(self, input_dim, hidden_dim=256, embedding_dim=128):
        super().__init__()

        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, embedding_dim),
        )

    def forward(self, features):
        embedding = self.net(features)
        return F.normalize(embedding, p=2, dim=-1)


class DualEncoder(nn.Module):
    def __init__(
        self,
        modality_a_dim,
        modality_b_dim,
        hidden_dim=256,
        embedding_dim=128,
    ):
        super().__init__()

        self.encoder_a = ProjectionEncoder(
            modality_a_dim, hidden_dim, embedding_dim
        )
        self.encoder_b = ProjectionEncoder(
            modality_b_dim, hidden_dim, embedding_dim
        )

    def forward(self, modality_a, modality_b):
        embedding_a = self.encoder_a(modality_a)
        embedding_b = self.encoder_b(modality_b)
        return embedding_a, embedding_b


model = DualEncoder(
    modality_a_dim=512,
    modality_b_dim=768,
    hidden_dim=256,
    embedding_dim=128,
)
~~~

### 8.2. Symmetric InfoNCE loss

~~~python
def symmetric_info_nce(embedding_a, embedding_b, temperature=0.07):
    if embedding_a.shape != embedding_b.shape:
        raise ValueError("Hai batch embedding phải cùng shape")
    if temperature <= 0:
        raise ValueError("temperature phải dương")

    batch_size = embedding_a.shape[0]
    labels = torch.arange(batch_size, device=embedding_a.device)

    logits = embedding_a @ embedding_b.T
    logits = logits / temperature

    loss_a_to_b = F.cross_entropy(logits, labels)
    loss_b_to_a = F.cross_entropy(logits.T, labels)

    loss = 0.5 * (loss_a_to_b + loss_b_to_a)

    return loss, {
        "loss_a_to_b": loss_a_to_b.detach(),
        "loss_b_to_a": loss_b_to_a.detach(),
        "mean_positive_similarity": logits.diag().mean().detach(),
    }
~~~

Hàm này giả định batch được ghép một-một và chỉ có cặp đường chéo là positive. Nếu batch có nhiều positives cho một query, cần dùng positive mask thay vì xem tất cả phần tử ngoài đường chéo là negative.

### 8.3. Huấn luyện projection heads

~~~python
device = "cuda" if torch.cuda.is_available() else "cpu"
model = model.to(device)

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)

for epoch in range(num_epochs):
    model.train()
    running_loss = 0.0
    num_batches = 0

    for features_a, features_b in train_loader:
        features_a = features_a.to(device).float()
        features_b = features_b.to(device).float()

        optimizer.zero_grad(set_to_none=True)

        embedding_a, embedding_b = model(features_a, features_b)
        loss, parts = symmetric_info_nce(
            embedding_a,
            embedding_b,
            temperature=0.07,
        )

        loss.backward()
        optimizer.step()

        running_loss += loss.item()
        num_batches += 1

    mean_loss = running_loss / max(num_batches, 1)
    print(f"epoch={epoch + 1}, contrastive_loss={mean_loss:.4f}")
~~~

Nếu encoder được khởi tạo từ pretrained image/text models, cần quyết định đóng băng hay fine-tune từng encoder. Optimizer phải chứa đúng các tham số được phép cập nhật. Khi fine-tune, learning rate của backbone thường được chọn riêng với projection head.

### 8.4. Multi-positive contrastive loss

Khi có nhiều positives trong batch, tạo Boolean mask có shape [B,B], trong đó positive_mask[i,j] là True nếu cặp i,j liên quan:

~~~python
def multi_positive_loss(logits, positive_mask):
    if logits.shape != positive_mask.shape:
        raise ValueError("logits và positive_mask phải cùng shape")

    positive_mask = positive_mask.bool()
    positive_count = positive_mask.sum(dim=1)

    valid_queries = positive_count > 0
    if not valid_queries.any():
        raise ValueError("Batch không có query nào với positive")

    log_prob = F.log_softmax(logits, dim=1)
    positive_log_prob = torch.logsumexp(
        log_prob.masked_fill(~positive_mask, float("-inf")),
        dim=1,
    )

    return -positive_log_prob[valid_queries].mean()
~~~

Cách này tối ưu tổng xác suất của các positives cho một hướng A-to-B. Với objective đối xứng, có thể tính cùng hàm cho logits chuyển vị và positive mask chuyển vị, rồi lấy trung bình hai loss. Nếu muốn trung bình đóng góp từng positive riêng, có thể dùng một biến thể objective khác. Quan trọng là positive mask phải phản ánh ground truth và không vô tình bỏ qua false negatives.

## 9. Tính similarity và xếp hạng candidate

### 9.1. Similarity matrix

Sau khi có query embeddings và gallery embeddings đã chuẩn hóa:

\[
S=QG^\top.
\]

Với Q có shape [Nq,D] và G có shape [Ng,D], similarity matrix có shape [Nq,Ng].

### 9.2. Xếp hạng bằng PyTorch

~~~python
import torch.nn.functional as F


@torch.no_grad()
def rank_gallery(query_embeddings, gallery_embeddings):
    query_embeddings = F.normalize(query_embeddings, dim=-1)
    gallery_embeddings = F.normalize(gallery_embeddings, dim=-1)

    similarities = query_embeddings @ gallery_embeddings.T
    rankings = torch.argsort(
        similarities,
        dim=1,
        descending=True,
    )

    return similarities, rankings


similarities, rankings = rank_gallery(
    query_embeddings,
    gallery_embeddings,
)

print(similarities.shape)
print(rankings.shape)
~~~

Với gallery lớn, không nhất thiết lưu toàn bộ similarity matrix cùng lúc. Có thể tính theo từng batch query hoặc dùng ANN index. Dù dùng cách nào, candidate universe và ranking protocol phải nhất quán khi so sánh.

## 10. Cài đặt ranking metrics

Giả sử mỗi query có một tập gallery indices liên quan. Hàm dưới đây tính fractional Recall@K, Success@K, Precision@K, nDCG@K nhị phân, MRR, MAP và median rank.

~~~python
import math
import statistics
import torch


def evaluate_rankings(similarities, relevant_gallery_ids, ks=(1, 5, 10)):
    if similarities.ndim != 2:
        raise ValueError("similarities phải có shape [num_queries, num_gallery]")

    num_queries, num_gallery = similarities.shape
    if len(relevant_gallery_ids) != num_queries:
        raise ValueError("Cần một relevance set cho mỗi query")

    ks = tuple(sorted(set(int(k) for k in ks)))
    if not ks or any(k < 1 or k > num_gallery for k in ks):
        raise ValueError("Mỗi K phải nằm trong [1, num_gallery]")

    rankings = torch.argsort(
        similarities,
        dim=1,
        descending=True,
    ).cpu().tolist()

    valid = []
    skipped_queries = 0

    for query_index, relevant in enumerate(relevant_gallery_ids):
        relevant = set(int(item) for item in relevant)

        if not relevant:
            skipped_queries += 1
            continue

        if min(relevant) < 0 or max(relevant) >= num_gallery:
            raise ValueError("Relevance id nằm ngoài gallery")

        valid.append((query_index, relevant))

    if not valid:
        raise ValueError("Không có query nào có relevant candidate")

    totals = {
        "mrr": 0.0,
        "map": 0.0,
        "median_rank_values": [],
    }

    for k in ks:
        totals[f"recall@{k}"] = 0.0
        totals[f"success@{k}"] = 0.0
        totals[f"precision@{k}"] = 0.0
        totals[f"ndcg@{k}"] = 0.0

    for query_index, relevant in valid:
        ranked = rankings[query_index]
        flags = [int(item in relevant) for item in ranked]

        positive_positions = [
            rank for rank, is_relevant in enumerate(flags, start=1)
            if is_relevant
        ]

        first_rank = positive_positions[0] if positive_positions else None
        reciprocal_rank = 0.0 if first_rank is None else 1.0 / first_rank
        totals["mrr"] += reciprocal_rank
        totals["median_rank_values"].append(
            num_gallery + 1 if first_rank is None else first_rank
        )

        cumulative_hits = 0
        precision_sum = 0.0

        for rank, is_relevant in enumerate(flags, start=1):
            if is_relevant:
                cumulative_hits += 1
                precision_sum += cumulative_hits / rank

        average_precision = precision_sum / len(relevant)
        totals["map"] += average_precision

        for k in ks:
            hits = sum(flags[:k])
            recall = hits / len(relevant)
            precision = hits / k
            success = float(hits > 0)

            dcg = sum(
                1.0 / math.log2(rank + 1)
                for rank in positive_positions
                if rank <= k
            )
            ideal_hits = min(len(relevant), k)
            idcg = sum(
                1.0 / math.log2(rank + 1)
                for rank in range(1, ideal_hits + 1)
            )
            ndcg = dcg / idcg if idcg > 0 else 0.0

            totals[f"recall@{k}"] += recall
            totals[f"success@{k}"] += success
            totals[f"precision@{k}"] += precision
            totals[f"ndcg@{k}"] += ndcg

    count = len(valid)
    metrics = {
        key: value / count
        for key, value in totals.items()
        if key != "median_rank_values"
    }
    metrics["median_rank"] = float(statistics.median(totals["median_rank_values"]))
    metrics["num_evaluated_queries"] = count
    metrics["num_skipped_queries"] = skipped_queries

    return metrics
~~~

Hàm giả định relevance labels đầy đủ trong candidate gallery và relevance là nhị phân. Với graded relevance, cần thay gain trong DCG bằng \(2^{rel}-1\) và sắp xếp IDCG theo mức relevance lý tưởng. MAP trong ví dụ tính trên toàn gallery, không phải MAP@K.

### 10.1. Ví dụ relevance sets

Giả sử gallery có 6 mục và có 3 query:

~~~python
relevant_gallery_ids = [
    {0, 2},   # Query 0 có hai candidate liên quan
    {3},      # Query 1 có một candidate liên quan
    {1, 4, 5} # Query 2 có ba candidate liên quan
]

metrics = evaluate_rankings(
    similarities=similarities,
    relevant_gallery_ids=relevant_gallery_ids,
    ks=(1, 3, 5),
)

for name, value in metrics.items():
    print(name, value)
~~~

Trong thực tế, cần tạo relevance sets từ ground truth của test split, không suy ra từ similarity scores của mô hình.

## 11. Đánh giá hai chiều và nhiều positives

### 11.1. Text-to-image

- Query embeddings: text embeddings.
- Gallery embeddings: image embeddings.
- Relevance set: các ảnh đúng với mỗi caption/query theo ground truth.

Tính similarity matrix và ranking theo từng text query. Báo cáo Recall@K, Success@K, MRR hoặc MAP tùy protocol.

### 11.2. Image-to-text

- Query embeddings: image embeddings.
- Gallery embeddings: text embeddings.
- Relevance set: các caption đúng với mỗi ảnh/query.

Đánh giá lại theo chiều này. Không lấy metric text-to-image làm đại diện cho image-to-text.

### 11.3. Nhiều caption cho một ảnh

Một ảnh có thể có nhiều caption đều đúng. Khi đánh giá image-to-text, tất cả caption hợp lệ cần được xem là positives nếu benchmark định nghĩa như vậy. Khi đánh giá text-to-image, nhiều ảnh có thể cùng liên quan đến một câu mô tả; cần định nghĩa relevance theo entity, scene hoặc annotation.

Nếu chỉ coi một caption là positive còn các caption khác của cùng ảnh là negative, metric và training loss có thể bị sai lệch.

### 11.4. Query không có relevant candidate

Một query có thể không có kết quả đúng trong gallery, nhất là trong open-set retrieval. Cần quy định trước:

- Loại query đó khỏi metric ranking thông thường và báo số lượng bị loại.
- Hoặc đánh giá riêng khả năng abstain/reject.
- Hoặc định nghĩa một nhãn no-match và metric phù hợp.

Không âm thầm loại các query khó sau khi xem kết quả mô hình.

### 11.5. Candidate pool và gallery leakage

Nếu gallery test có chứa bản sao hoặc near-duplicate của training item, metric có thể cao do ghi nhớ. Cần split theo image ID, user, subject, video, event hoặc nguồn dữ liệu tùy bài toán trước khi tạo các cặp modality.

Khi một ảnh có nhiều caption, không nên để caption của cùng ảnh nằm trong train còn chính ảnh đó xuất hiện trong test nếu mục tiêu là tổng quát hóa sang ảnh mới. Cần chọn split theo entity gốc.

## 12. Các lỗi thường gặp và cách chẩn đoán

**Dùng dot product nhưng quên chuẩn hóa.** Norm embedding có thể chi phối score. Nếu mục tiêu là cosine similarity, L2-normalize cả query và gallery.

**Sắp xếp sai chiều.** Similarity lớn hơn thường tốt hơn nên sort descending; distance nhỏ hơn thường tốt hơn nên sort ascending.

**Chỉ đánh giá trong batch.** In-batch retrieval có candidate pool nhỏ và negatives phụ thuộc batch. Đánh giá cuối phải dùng gallery đã quy định, thường là toàn bộ test gallery.

**Gán mọi cặp ngoài đường chéo là negative.** Với nhiều positives hoặc semantic overlap, cần positive mask hoặc lọc false negatives.

**Chỉ báo cáo Recall@1.** Một metric không cho biết toàn bộ thứ hạng. Báo cáo nhiều K và thêm MRR/MAP/nDCG nếu phù hợp.

**Nhầm Success@K với fractional Recall@K.** Với nhiều positives, hai metric khác nhau. Ghi rõ định nghĩa đang dùng.

**Tính MAP sai mẫu số.** AP chuẩn chia cho tổng số relevant của query trong gallery. MAP@K có thể dùng một quy ước mẫu số khác; phải nêu cụ thể.

**Đánh giá hai chiều bằng cùng một relevance mapping.** Image-to-text và text-to-image có query/gallery khác nhau; phải xây relevance sets theo đúng hướng.

**Dùng test set để chọn temperature hoặc hard-negative policy.** Chọn hyperparameters trên validation và giữ test cho đánh giá cuối.

**Leakage qua caption hoặc entity.** Split theo entity gốc trước khi sinh các cặp hoặc biến thể caption.

**So sánh metric với gallery size khác nhau.** Kết quả ranking phụ thuộc candidate pool; cần giữ cùng gallery hoặc giải thích protocol.

**Dùng ANN nhưng không đo sai số truy hồi.** ANN có thể bỏ sót nearest neighbors; so với exact ranking trên một tập kiểm tra để đo recall của index.

## 13. Thiết kế thí nghiệm retrieval

### 13.1. Baselines

Nên so sánh:

1. Random ranking baseline.
2. Similarity baseline từ pretrained encoders không fine-tune.
3. Dual encoder được fine-tune bằng contrastive loss.
4. Một cấu hình có hard-negative mining nếu có lý do.
5. Reranking model nếu sản phẩm cần xếp hạng chính xác hơn.

Baseline giúp xác định cải thiện đến từ embedding, objective, mining hay reranker.

### 13.2. Kiểm soát dữ liệu

- Split theo entity gốc để tránh leakage.
- Không để duplicate hoặc near-duplicate vượt qua train/test.
- Xác định rõ positive và graded relevance.
- Xử lý nhiều caption/ảnh cho cùng một entity.
- Fit preprocessing trên train.
- Giữ validation riêng cho chọn hyperparameters.

### 13.3. Kiểm soát huấn luyện

- Cùng backbone hoặc cùng ngân sách fine-tuning khi so objective.
- Ghi embedding dimension.
- Ghi temperature và cách học temperature.
- Ghi batch size và số in-batch negatives.
- Ghi positive mask và hard-negative policy.
- Ghi số training updates và random seeds.

### 13.4. Báo cáo kết quả

| Nhóm | Nội dung cần báo cáo |
|---|---|
| Retrieval direction | Text-to-image, image-to-text hoặc các hướng khác |
| Candidate pool | Số query, số gallery, cách tạo gallery |
| Ranking metrics | R@K theo định nghĩa, Success@K, P@K, MRR, MAP, nDCG |
| Relevance | Binary hay graded, số positives trung bình |
| Model | Encoder, projection head, embedding dimension |
| Training | Contrastive loss, temperature, batch size, negatives |
| Efficiency | Embedding time, index build time, query latency, memory |
| Reproducibility | Split, seed, preprocessing, checkpoint, metric code |

### 13.5. Phân tích lỗi

Lấy một nhóm query để kiểm tra:

- Query không tìm thấy positive nào trong top K.
- Positive đầu tiên xuất hiện rất thấp.
- Các negative có score cao nhưng gần semantic.
- Query mơ hồ hoặc quá ngắn.
- Một modality có chất lượng dữ liệu thấp.
- Một nhóm entity hoặc domain có metric thấp bất thường.

Phân tích lỗi giúp xác định cần cải thiện encoder, dữ liệu, relevance labels, negative sampling hay ranking pipeline.

## 14. Bài tập thực hành

### Bài 1. Xác định query và gallery

Một hệ thống nhận câu mô tả để tìm video clip.

1. Query modality và gallery modality là gì?
2. Encoder nào tạo query embedding?
3. Encoder nào tạo gallery embeddings?
4. Score lớn hơn hay nhỏ hơn được xếp trước nếu dùng cosine similarity?

### Bài 2. Tính similarity và ranking

Query embedding đã chuẩn hóa là:

\[
q=[1,0].
\]

Ba gallery embeddings:

\[
g_1=[0.8,0.6],\quad
g_2=[0,1],\quad
g_3=[-1,0].
\]

1. Tính cosine similarity của q với từng gallery item.
2. Viết thứ tự ranking giảm dần.
3. Nếu g1 là positive, rank của positive là bao nhiêu?

### Bài 3. Tính Recall@K và Success@K

Một query có 4 relevant candidates trong gallery. Top-5 ranking chứa 2 relevant candidates.

1. Tính fractional Recall@5.
2. Tính Success@5.
3. Giải thích vì sao hai giá trị khác nhau.

### Bài 4. Tính MRR

Có ba query với rank của positive đầu tiên lần lượt là 1, 2 và 4.

1. Tính reciprocal rank của mỗi query.
2. Tính MRR.
3. Nếu query thứ ba không có positive trong gallery, reciprocal rank của query đó bằng bao nhiêu?

### Bài 5. False negatives trong contrastive learning

Một batch có một ảnh và ba caption đều mô tả đúng ảnh đó. Loss đường chéo chỉ coi một caption là positive, hai caption còn lại bị xem là negative.

1. Vì sao đây là false-negative problem?
2. Đề xuất cách tạo positive mask.
3. Nêu một cách xử lý khi relevance labels chưa đầy đủ.

### Bài 6. Thiết kế đánh giá hai chiều

Thiết kế protocol text-to-image và image-to-text retrieval trên một test split. Nêu cách tạo gallery, relevance sets, metric, cách xử lý nhiều caption và biện pháp tránh leakage.

### Gợi ý tự đối chiếu

**Bài 1.**

Query là văn bản mô tả; gallery là video clips. Text encoder tạo query embedding, video encoder tạo gallery embeddings. Với cosine similarity, score lớn hơn được xếp trước.

**Bài 2.**

\[
q^\top g_1=0.8,\quad
q^\top g_2=0,\quad
q^\top g_3=-1.
\]

Ranking là \(g_1,g_2,g_3\). Positive g1 đứng rank 1.

**Bài 3.**

Fractional Recall@5 = 2/4 = 0.5. Success@5 = 1 vì có ít nhất một positive trong top 5. Success@K chỉ kiểm tra có positive hay không, còn Recall@K đo tỷ lệ positives được tìm thấy.

**Bài 4.**

Reciprocal ranks là 1, 1/2 và 1/4. MRR = (1 + 0.5 + 0.25)/3 = 0.5833. Nếu không có positive, reciprocal rank bằng 0.

**Bài 5.**

Hai caption còn lại thực tế liên quan nhưng bị objective xem là negative, nên gradient đẩy embedding đúng ra xa. Tạo Boolean positive mask với ba caption là positives cho query ảnh. Nếu nhãn chưa đầy đủ, có thể lọc các cặp cùng entity, bỏ qua uncertain negatives hoặc dùng relevance labels nhiều mức.

**Bài 6.**

Chia train/validation/test theo image/entity ID trước khi mở rộng captions. Text-to-image dùng text queries và image gallery; image-to-text đảo hai tập. Tạo relevance sets theo annotation của mỗi hướng, tính R@K theo định nghĩa công bố, Success@K, MRR/MAP và nDCG nếu relevance graded. Tất cả caption hợp lệ của một ảnh phải được xử lý là positives theo protocol. Giữ gallery và candidate count cố định giữa các mô hình.

## 15. Checklist xây dựng cross-modal retrieval

- **Xác định retrieval task:** query modality, gallery modality và hướng truy hồi.
- **Định nghĩa relevance:** positive pairs, nhiều positives và graded relevance nếu cần.
- **Chia dữ liệu:** split theo entity gốc, tránh leakage và duplicate.
- **Chọn encoders:** image/text/audio/video/sensor encoders phù hợp.
- **Thiết kế embedding:** projection dimension, normalization và similarity function.
- **Chọn objective:** InfoNCE một chiều hoặc đối xứng, multi-positive loss nếu cần.
- **Thiết kế negatives:** in-batch, random, hard negatives; kiểm tra false negatives.
- **Huấn luyện:** batch size, temperature, optimizer, số updates và seed.
- **Tạo gallery:** candidate pool đầy đủ và cố định cho đánh giá.
- **Xếp hạng:** score/distance và chiều sort phải nhất quán.
- **Đánh giá:** Recall@K, Success@K, Precision@K, MRR, MAP, nDCG phù hợp mục tiêu.
- **Đánh giá hai chiều:** báo cáo riêng từng hướng query-gallery.
- **Đo hiệu quả triển khai:** latency, throughput, index size và ANN recall.
- **Phân tích lỗi:** query khó, false negatives, modality yếu và domain shift.
- **Tái lập:** lưu split, relevance mapping, preprocessing, encoder, checkpoint và metric protocol.

**Ghi nhớ:** Cross-modal retrieval tìm candidate thuộc một modality bằng query ở modality khác. Dual encoder đưa hai modality vào không gian embedding có thể so sánh; contrastive learning kéo positive pairs lại gần và phân biệt chúng với negatives. Chất lượng retrieval được quyết định bởi thứ hạng trên một candidate gallery đã xác định, không chỉ bởi training loss. Recall@K, Success@K, Precision@K, MRR, MAP và nDCG đo các khía cạnh khác nhau; cần định nghĩa relevance, xử lý multiple positives và báo cáo riêng từng hướng truy hồi. Đánh giá công bằng phải tránh leakage, dùng gallery nhất quán và không nhầm kết quả trong mini-batch với kết quả trên toàn test gallery.

